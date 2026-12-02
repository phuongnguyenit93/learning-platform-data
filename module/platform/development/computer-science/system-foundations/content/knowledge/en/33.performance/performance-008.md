# Phép đo lặp lại, nhiễu, độ biến thiên và so sánh có căn cứ

Một chương trình chạy nhanh hơn trong một lần đo chưa đủ để kết luận nó nhanh hơn. Lần chạy đó có thể được hưởng lợi từ cache nóng, CPU đang ở turbo, dữ liệu đã nằm trong RAM hoặc máy ít tiến trình nền. Ở lần tiếp theo, scheduler, garbage collector, I/O hay một luồng khác có thể làm thời gian tăng lên. Nếu chỉ chọn con số đẹp nhất, phép đo sẽ dễ tạo ra kết luận sai.

Đánh giá hiệu năng cần một quy trình có thể lặp lại: xác định câu hỏi và workload, giữ điều kiện so sánh tương đương, chạy nhiều lần, ghi lại phân phối kết quả, lượng hóa độ biến thiên và đánh giá mức cải thiện có ý nghĩa thực tế hay không. **Benchmark tốt là một phép đo có thể giải thích và tái tạo**, chứ không chỉ là một con số.

Bài này thuộc chương **Hiệu năng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ thiết kế phép đo, nhận diện nguồn nhiễu, phân biệt latency với throughput, chọn thống kê phù hợp, đọc khoảng tin cậy, so sánh các lần chạy có ghép cặp và lập báo cáo đủ thông tin để người khác kiểm chứng.

## 1. Bắt đầu bằng câu hỏi cần đo

Trước khi chạy benchmark, hãy viết câu hỏi thành một mệnh đề có thể kiểm chứng:

- Bản build B có giảm thời gian xử lý một request so với bản A không?
- Thay đổi cấu trúc dữ liệu có tăng throughput khi tải cố định không?
- Cấu hình NUMA local có giảm p95 latency so với cấu hình mặc định không?
- Phiên bản mới có dùng ít CPU hơn cho cùng một lượng công việc không?

Mỗi câu hỏi cần xác định:

1. **Đối tượng so sánh:** phiên bản, thuật toán, cấu hình hoặc phần cứng nào.
2. **Workload:** dữ liệu đầu vào, kích thước, phân bố và đường đi thực thi.
3. **Metric:** wall-clock latency, throughput, CPU time, cycles, memory footprint hay một chỉ số khác.
4. **Điều kiện:** máy, hệ điều hành, compiler, tải nền, số thread và chính sách CPU/memory.
5. **Tiêu chí kết luận:** cải thiện bao nhiêu thì đáng quan tâm và giới hạn chấp nhận là gì.

Nếu câu hỏi và metric không rõ, nhiều lần chạy hơn cũng không cứu được phép đo. Có thể đo rất chính xác một đại lượng không trả lời đúng vấn đề cần giải quyết.

## 2. Xác định workload đại diện

Workload là công việc cụ thể được đưa vào hệ thống. Nó có thể là một request, một truy vấn, một file, một tập dữ liệu, một luồng sự kiện hoặc một chuỗi thao tác.

Một workload nên mô tả ít nhất:

- Kích thước đầu vào và số lượng phần tử.
- Phân bố dữ liệu: đồng đều, lệch, nóng/lạnh, ngẫu nhiên hay tuần tự.
- Tỷ lệ đọc/ghi và loại thao tác.
- Số client, số thread và mức đồng thời.
- Tình trạng cache: cold, warm hay trạng thái vận hành bình thường.
- Thời lượng hoặc số lượng công việc hoàn tất.

Ví dụ, benchmark tìm kiếm trong mảng 1.000 phần tử không đại diện cho hệ thống xử lý 100 triệu bản ghi. Benchmark chỉ đọc dữ liệu cache nóng cũng không đại diện cho workload thường xuyên bị cache miss.

Workload tổng hợp (synthetic) có ích để cô lập một đặc tính, nhưng cần đối chiếu với workload thực tế. Một microbenchmark có thể đo chính xác một phép toán mà ứng dụng chỉ thực hiện rất ít lần.

## 3. Chọn metric phù hợp

Không có một metric duy nhất mô tả mọi khía cạnh hiệu năng:

| Metric | Đo điều gì | Câu hỏi phù hợp |
|---|---|---|
| Latency | Thời gian hoàn tất một thao tác | Một request mất bao lâu? |
| Throughput | Số thao tác hoàn tất trong một đơn vị thời gian | Hệ thống xử lý được bao nhiêu request/giây? |
| CPU time | Thời gian CPU tiêu thụ | Công việc dùng bao nhiêu thời gian xử lý? |
| CPU cycles/instructions | Bộ đếm phần cứng | Có thay đổi về số chu kỳ hoặc số lệnh không? |
| Memory footprint | RAM đang dùng hoặc đỉnh RAM | Tốn bao nhiêu bộ nhớ? |
| Energy/power | Năng lượng hoặc công suất | Hiệu năng trên mỗi joule ra sao? |
| Error rate | Tỷ lệ lỗi hoặc timeout | Hệ thống có giữ được chất lượng khi tải tăng không? |

Một thay đổi có thể tăng throughput nhưng làm latency tăng. Ví dụ batching gom nhiều request để giảm overhead, nhưng request đầu tiên phải chờ đủ batch. Vì vậy, hãy đo metric chính và các metric bảo vệ (guardrail) như p99 latency, error rate và memory usage.

## 4. Latency và throughput không thể thay thế cho nhau

**Latency** đo thời gian của một thao tác. **Throughput** đo tốc độ hoàn thành công việc của cả hệ thống. Hai đại lượng có liên hệ nhưng không đồng nghĩa.

Ví dụ:

- Hệ thống A hoàn thành một request trong 10 ms khi chỉ có một client.
- Hệ thống B hoàn thành một request trong 15 ms ở cùng điều kiện đơn lẻ.
- Khi có 100 client đồng thời, B có thể xử lý 8.000 request/giây còn A chỉ xử lý 3.000 request/giây.

B có latency đơn lẻ cao hơn nhưng throughput dưới tải đồng thời cao hơn. Không thể dùng một phép đo để kết luận B tốt hơn trong mọi tình huống.

~~~mermaid
flowchart TD
    Q["Câu hỏi hiệu năng"] --> L["Latency: thời gian mỗi thao tác"]
    Q --> T["Throughput: công việc mỗi giây"]
    Q --> R["Reliability: lỗi và timeout"]
    L --> P["Phân phối và percentile"]
    T --> LOAD["Tải, concurrency và saturation"]
    R --> ERR["Error rate và deadline"]
~~~

## 5. Đơn vị và phạm vi thời gian

Đơn vị phải rõ ràng và nhất quán:

- Thời gian: ns, µs, ms, s.
- Throughput: requests/s, operations/s, MB/s hoặc records/s.
- CPU: CPU-seconds, cycles, instructions.
- Bộ nhớ: bytes, KiB, MiB, GiB.
- Năng lượng: joule; công suất: watt.

Phân biệt thời gian của một request với thời gian cả batch. Nếu 1.000 thao tác mất 2 giây, thời gian trung bình theo batch là 2 ms/thao tác, nhưng không có nghĩa từng thao tác đều có latency 2 ms. Muốn đo latency từng thao tác, cần timestamp ở từng ranh giới request/response.

## 6. Repetition — vì sao phải đo nhiều lần?

Một lần chạy chỉ cho một quan sát. Lần chạy đó có thể chịu ảnh hưởng ngẫu nhiên của:

- Scheduler chuyển thread sang core khác.
- Tiến trình nền sử dụng CPU hoặc I/O.
- CPU thay đổi tần số theo tải và nhiệt độ.
- Cache, TLB hoặc page cache ở trạng thái khác.
- Garbage collection hoặc JIT compilation.
- Page fault, memory reclaim hoặc hoạt động lưu trữ.

Chạy lặp lại tạo một tập mẫu để quan sát mức ổn định và độ biến thiên. Tuy nhiên, 100 lần đo liên tiếp trong cùng một trạng thái nhiệt hoặc cache không nhất thiết tương đương 100 thí nghiệm độc lập. Cần cân nhắc cả số lần lặp lẫn cách tổ chức lần chạy.

## 7. Warm-up và cold-start

Một số hệ thống cần thời gian khởi động trước khi đạt trạng thái đại diện:

- JVM/.NET hoặc runtime JIT cần biên dịch nóng.
- Cache cần được lấp đầy.
- Connection pool cần tạo kết nối.
- Database cần nạp metadata hoặc page cache.
- Allocator và thread pool cần khởi tạo cấu trúc nội bộ.

**Warm-up** chạy một số vòng trước khi thu mẫu để loại phần khởi tạo nếu câu hỏi nhắm tới hiệu năng steady-state. Nhưng nếu người dùng thật thường gọi chương trình một lần rồi thoát, cold-start lại chính là metric cần đo.

Không loại bỏ startup cost một cách máy móc. Hãy quyết định đo cold-start hay steady-state theo mục tiêu, rồi ghi rõ trong báo cáo.

## 8. Nhiễu (noise) trong phép đo

Noise là biến động không thuộc thay đổi mà ta muốn nghiên cứu, hoặc không được kiểm soát trong thiết kế đo. Nhiễu có thể làm mẫu phân tán, lệch hoặc tạo khác biệt giả.

Nguồn nhiễu thường gặp:

- CPU frequency scaling, turbo boost và thermal throttling.
- Context switch, interrupt và tiến trình nền.
- Cache state, TLB miss và memory placement.
- I/O queue, page cache và hoạt động filesystem.
- Network congestion, retransmission và route variation.
- GC, JIT, allocator và runtime background thread.
- Hypervisor scheduling, noisy neighbor và CPU steal time.
- Nhiệt độ phòng, nguồn điện và giới hạn công suất.

~~~mermaid
flowchart LR
    W["Workload cố định"] --> M["Phép đo"]
    S["Scheduler / background load"] --> M
    F["CPU frequency / nhiệt độ"] --> M
    C["Cache / TLB / memory"] --> M
    I["I/O / network"] --> M
    V["Virtualization / noisy neighbor"] --> M
    M --> O["Kết quả quan sát"]
~~~

Không phải mọi biến động đều là noise cần xóa. Nếu hệ thống thực tế thường xuyên chịu tải nền hoặc thay đổi nhiệt, đó có thể là một phần của môi trường vận hành cần được mô hình hóa.

## 9. Kiểm soát biến và giữ điều kiện tương đương

Khi so sánh A với B, chỉ nên thay đổi yếu tố đang nghiên cứu. Các yếu tố khác cần giữ giống nhau hoặc được ghi nhận:

- Cùng máy, cùng CPU affinity và NUMA policy.
- Cùng hệ điều hành, kernel, driver và firmware.
- Cùng compiler, flags, thư viện và kiểu build nếu không phải yếu tố thử nghiệm.
- Cùng input, dữ liệu và số lần lặp.
- Cùng mức concurrency và thời lượng warm-up.
- Cùng trạng thái cache hoặc cùng quy trình tạo trạng thái cache.
- Không chạy một workload nền khác nhau giữa hai phiên bản.

Nếu A chạy trên máy nhàn rỗi còn B chạy khi máy đang build dự án, phép so sánh không có căn cứ. Nếu không thể kiểm soát hoàn toàn, hãy ghi nhận biến đó và lặp đủ để hiểu mức ảnh hưởng.

## 10. Randomization — ngẫu nhiên hóa thứ tự chạy

Nếu luôn chạy A trước rồi B, kết quả có thể bị ảnh hưởng bởi xu hướng thời gian:

- Máy nóng dần khiến B bị giảm xung.
- Cache được làm nóng khiến B có lợi thế.
- Tải nền tăng dần hoặc giảm dần.
- Một dịch vụ ngoài thay đổi tải theo thời gian.

Ngẫu nhiên hóa thứ tự A/B giúp phân tán ảnh hưởng của các xu hướng này. Một cách thực tế là tạo các cặp đo và chọn ngẫu nhiên A→B hoặc B→A cho từng cặp.

~~~mermaid
flowchart TD
    START["Bắt đầu phép đo"] --> PAIR["Tạo cặp đo"]
    PAIR --> ORDER{"Chọn thứ tự ngẫu nhiên"}
    ORDER -->|"A rồi B"| AB["Đo A, sau đó đo B"]
    ORDER -->|"B rồi A"| BA["Đo B, sau đó đo A"]
    AB --> RECORD["Lưu cả hai mẫu cùng cặp"]
    BA --> RECORD
    RECORD --> NEXT{"Đủ số cặp?"}
    NEXT -->|"Chưa"| PAIR
    NEXT -->|"Đủ"| ANALYZE["Phân tích chênh lệch theo cặp"]
~~~

Randomization không loại mọi noise, nhưng giảm nguy cơ một phiên bản luôn được đo trong điều kiện thuận lợi hơn phiên bản kia.

## 11. Paired measurement — so sánh có ghép cặp

Khi A và B được đo trong điều kiện gần nhau, có thể ghép hai quan sát thành một cặp. Với cặp thứ \(i\):

\[
d_i=T_{B,i}-T_{A,i}
\]

Nếu \(d_i<0\), B nhanh hơn A trong cặp đó. Phân tích các chênh lệch theo cặp thường loại bớt ảnh hưởng của biến động chung giữa các cặp, chẳng hạn máy nóng/lạnh hoặc tải nền thay đổi.

Có thể so sánh tỷ số:

\[
r_i=\frac{T_{B,i}}{T_{A,i}}
\]

Tỷ số nhỏ hơn 1 nghĩa là B mất ít thời gian hơn A trong cặp đó. Khi hiệu năng thường được so sánh theo tỷ lệ phần trăm, phân tích log-ratio \(\ln(r_i)\) có thể thuận tiện vì cải thiện 10% và suy giảm 10% được biểu diễn cân đối hơn trên thang log.

Paired design chỉ hợp lý khi hai mẫu trong cặp có cùng workload và điều kiện đủ tương đồng. Nếu A và B dùng input khác nhau hoặc trạng thái hệ thống khác hẳn, ghép cặp không sửa được thiết kế sai.

## 12. Phân phối kết quả quan trọng hơn một con số

Sau nhiều lần chạy, kết quả tạo thành một phân phối. Phân phối có thể:

- Tập trung quanh một vùng hẹp.
- Lệch phải với một số lần chạy rất chậm.
- Có nhiều đỉnh do CPU ở các trạng thái tần số khác nhau.
- Có đuôi dài do GC, page fault hoặc I/O.
- Có các cụm riêng do cold-start và steady-state bị trộn lẫn.

~~~mermaid
flowchart TD
    S["Các lần đo"] --> DIST["Phân phối kết quả"]
    DIST --> CENTER["Vị trí trung tâm"]
    DIST --> SPREAD["Độ phân tán"]
    DIST --> TAIL["Đuôi phân phối"]
    CENTER --> REPORT["Báo cáo mean / median"]
    SPREAD --> REPORT2["Báo cáo SD / IQR / CV"]
    TAIL --> REPORT3["Báo cáo p95 / p99"]
~~~

Hai phiên bản có cùng median nhưng một phiên bản có p99 cao hơn nhiều có thể tạo trải nghiệm người dùng rất khác. Vì vậy, hãy xem phân phối và tail latency nếu metric liên quan tới request hoặc thời gian phản hồi.

## 13. Mean — trung bình cộng

Với \(n\) mẫu \(x_1,\ldots,x_n\), mean là:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Mean dùng mọi quan sát và thuận tiện cho các đại lượng cộng được. Nhưng nó nhạy với outlier. Một lần chạy bị dừng do hệ thống cập nhật có thể kéo mean lên đáng kể.

Ví dụ thời gian 5 lần chạy là 10, 11, 10, 12 và 27 ms:

\[
\bar{x}=\frac{10+11+10+12+27}{5}=14\text{ ms}
\]

Mean 14 ms cao hơn phần lớn quan sát. Khi phân phối lệch phải, nên báo cáo median và percentile cùng mean thay vì chỉ một con số.

## 14. Median — trung vị

Median là giá trị ở giữa sau khi sắp xếp mẫu. Nếu số mẫu chẵn, median thường là trung bình của hai giá trị giữa.

Với mẫu 10, 11, 10, 12, 27 ms, sắp xếp được 10, 10, 11, 12, 27; median là 11 ms.

Median ít bị ảnh hưởng bởi một outlier đơn lẻ hơn mean. Nó mô tả điểm giữa của phân phối, nhưng không thể hiện đầy đủ độ phân tán hoặc đuôi chậm. Vì vậy, median không thay thế p95/p99 khi tail latency quan trọng.

## 15. Min, max và range

- **Minimum:** quan sát nhỏ nhất.
- **Maximum:** quan sát lớn nhất.
- **Range:** max trừ min.

Range dễ tính nhưng phụ thuộc mạnh vào hai mẫu cực trị. Khi tăng số lần chạy, xác suất gặp một giá trị cực đoan thường tăng, nên range có thể lớn lên dù hệ thống không thay đổi.

Không nên dùng minimum làm đại diện cho hiệu năng. Minimum thường phản ánh điều kiện thuận lợi nhất, không phải trải nghiệm thông thường. Nó có thể hữu ích như một dấu hiệu về mức sàn trong môi trường ít nhiễu, nhưng không phải kết luận duy nhất.

## 16. Variance và standard deviation

Variance đo mức phân tán bình phương quanh mean. Với mẫu, sample variance:

\[
s^2=\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}
\]

Standard deviation (SD) là căn bậc hai:

\[
s=\sqrt{s^2}
\]

SD có cùng đơn vị với dữ liệu. SD nhỏ nghĩa là các quan sát thường nằm gần mean hơn; SD lớn nghĩa là kết quả phân tán rộng hơn. SD không nói phân phối có chuẩn hay không và cũng không mô tả đầy đủ tail.

Khi tính SD từ dữ liệu mẫu, dùng mẫu số \(n-1\) là cách ước lượng không chệch của variance tổng thể dưới các giả định lấy mẫu độc lập, cùng phân phối.

## 17. IQR và robust statistics

Interquartile range (IQR) là:

\[
IQR=Q_3-Q_1
\]

Trong đó \(Q_1\) là percentile 25 và \(Q_3\) là percentile 75. IQR mô tả độ rộng của 50% dữ liệu ở giữa và ít nhạy với outlier hơn range.

Median và IQR thường hữu ích khi dữ liệu lệch hoặc có đuôi dài. Một báo cáo có thể ghi:

**median = 11 ms; IQR = 10–12 ms**

Quy ước nội suy percentile có thể khác giữa các công cụ, nhất là với mẫu nhỏ. Khi cần so sánh chính xác, hãy dùng cùng công cụ và ghi rõ phương pháp tính percentile.

## 18. Coefficient of variation

Coefficient of variation (CV) chuẩn hóa SD theo mean:

\[
CV=\frac{s}{\bar{x}}\times100\%
\]

CV biểu diễn mức biến thiên tương đối, hữu ích khi so sánh các phép đo có quy mô hoặc đơn vị khác nhau. Ví dụ SD 2 ms có thể lớn nếu mean là 5 ms, nhưng nhỏ nếu mean là 500 ms.

CV không phù hợp khi mean gần 0, có thể âm hoặc không có ý nghĩa tỷ lệ. Với latency luôn dương và mean đủ xa 0, CV có thể giúp so sánh độ ổn định tương đối.

## 19. Percentile và tail latency

Percentile \(p\) là giá trị mà khoảng \(p\%\) quan sát nằm ở hoặc dưới nó theo quy ước tính percentile:

- p50 là median.
- p90 là ngưỡng mà khoảng 90% request hoàn tất không chậm hơn.
- p95 mô tả phần đuôi chậm hơn 5%.
- p99 mô tả phần đuôi chậm hơn 1%.

Ví dụ p99 = 250 ms nghĩa là khoảng 99% mẫu latency không vượt 250 ms theo cách tính percentile được dùng. Nó không có nghĩa mọi request đều hoàn tất trong 250 ms.

Percentile cao cần nhiều mẫu để ước lượng ổn định. Nếu chỉ có 100 request, p99 phụ thuộc gần như vào một quan sát ở cuối phân phối và rất không ổn định. Đo p99 thường cần hàng nghìn hoặc hàng chục nghìn mẫu, tùy độ chính xác mong muốn và độ hiếm của sự kiện đuôi.

Khi cần khoảng bất định cho p95/p99, có thể bootstrap: lấy mẫu lại có hoàn lại từ các đơn vị quan sát phù hợp, tính percentile ở mỗi lần bootstrap rồi lấy các quantile của phân phối bootstrap làm CI. Nếu các request trong cùng một batch/run có tương quan, nên lấy mẫu lại theo batch hoặc block thay vì giả định từng request là độc lập.

## 20. Outlier — quan sát bất thường

Outlier là mẫu khác biệt đáng kể so với phần còn lại. Nó có thể do:

- Một tiến trình nền chiếm CPU.
- Page fault hoặc I/O bất thường.
- GC pause.
- CPU throttling.
- Lỗi đo hoặc clock jump.
- Một request có input đặc biệt nhưng vẫn hợp lệ.

Không xóa outlier chỉ vì nó làm kết quả xấu. Trước khi loại bỏ, cần xác định nguyên nhân và quy tắc loại bỏ đã định trước. Nếu sự kiện có thể xảy ra trong production, nó có thể là một phần quan trọng của hiệu năng thực tế.

Nên lưu raw samples và metadata để có thể kiểm tra lại. Nếu loại mẫu do một sự cố môi trường đã xác định, báo cáo cần nêu số mẫu bị loại, lý do và kết quả có/không có chúng.

## 21. Confidence interval — khoảng tin cậy

Một mean đo được từ mẫu không nhất thiết bằng mean của toàn bộ các lần chạy có thể xảy ra. Confidence interval (CI) biểu diễn độ bất định của ước lượng.

Với các mẫu độc lập gần phân phối chuẩn hoặc đủ điều kiện dùng xấp xỉ phù hợp, khoảng tin cậy t cho mean:

\[
\bar{x}\pm t_{n-1,\,1-\alpha/2}\frac{s}{\sqrt{n}}
\]

Trong đó:

- \(\bar{x}\) là sample mean.
- \(s\) là sample standard deviation.
- \(n\) là số mẫu độc lập.
- \(t_{n-1,\,1-\alpha/2}\) là quantile của phân phối t với \(n-1\) bậc tự do.

CI 95% không có nghĩa 95% request nằm trong khoảng đó. Nó cũng không có nghĩa xác suất mean cố định nằm trong khoảng đã tính là 95% theo diễn giải frequentist. Ý nghĩa là nếu lặp lại quy trình lấy mẫu và dựng CI rất nhiều lần, khoảng 95% các khoảng được tạo theo phương pháp này sẽ bao phủ tham số thật, dưới các giả định của mô hình.

Với dữ liệu lệch mạnh, phụ thuộc theo thời gian hoặc có outlier, CI t cho mean có thể không phù hợp. Có thể dùng bootstrap hoặc mô hình thống kê khác, nhưng phải bảo đảm cách lấy mẫu phản ánh đúng cấu trúc dữ liệu.

Ví dụ minh họa với 8 lần đo độc lập (ms): 98, 100, 101, 99, 102, 100, 99, 101. Mean bằng 100 ms; tổng bình phương độ lệch là 12, nên sample SD:

\[
s=\sqrt{\frac{12}{7}}\approx1.309\text{ ms}
\]

Sai số chuẩn:

\[
SE=\frac{1.309}{\sqrt{8}}\approx0.463\text{ ms}
\]

Với 7 bậc tự do, quantile t hai phía 95% xấp xỉ 2.365:

\[
CI_{95\%}=100\pm2.365\times0.463
\approx[98.9,101.1]\text{ ms}
\]

Ví dụ này giả định các lần đo độc lập và phân phối sai số đủ gần chuẩn. Với latency lệch mạnh, hãy kiểm tra phân phối và cân nhắc bootstrap hoặc thống kê robust thay vì áp dụng công thức t một cách máy móc.

## 22. Standard error khác standard deviation

Standard deviation (SD) mô tả độ phân tán của các quan sát. Standard error (SE) mô tả độ bất định của một ước lượng như mean:

\[
SE_{\bar{x}}=\frac{s}{\sqrt{n}}
\]

Khi tăng số mẫu độc lập, SE thường giảm theo căn bậc hai của \(n\), dù SD của hệ thống không đổi. Đo nhiều lần giúp ước lượng mean chính xác hơn, nhưng không làm hệ thống tự nhiên ổn định hơn.

Nếu các mẫu có tương quan mạnh, công thức \(s/\sqrt{n}\) có thể đánh giá thấp SE vì số mẫu hiệu dụng nhỏ hơn số quan sát ghi nhận.

## 23. So sánh A và B bằng khoảng tin cậy

Không nên chỉ nhìn hai CI riêng biệt rồi kết luận có khác biệt hay không. Câu hỏi cần kiểm tra là **chênh lệch hoặc tỷ số giữa B và A**.

Với phép đo ghép cặp, tính chênh lệch \(d_i=B_i-A_i\) cho từng cặp rồi lập CI cho mean difference. Nếu CI của chênh lệch nằm hoàn toàn dưới 0, dữ liệu hỗ trợ rằng B có thời gian thấp hơn A trong điều kiện và mô hình đã đo.

Nếu quan tâm cải thiện theo tỷ lệ, có thể phân tích log-ratio:

\[
z_i=\ln\left(\frac{T_{B,i}}{T_{A,i}}\right)
\]

Sau đó tính mean và CI trên \(z_i\), rồi chuyển ngược bằng hàm mũ để diễn giải tỷ số hình học. Cách này phù hợp khi sai khác mang tính nhân (ví dụ nhanh hơn 5% hoặc chậm hơn 5%) và các giả định của mô hình log hợp lý.

## 24. Statistical significance và practical significance

Một khác biệt có thể có ý nghĩa thống kê nhưng không đáng kể về vận hành. Ví dụ B nhanh hơn A 0,2% với CI rất hẹp nhờ hàng triệu phép đo; nếu độ nhiễu vận hành thường là 5%, cải thiện đó có thể không đáng chi phí triển khai.

Ngược lại, một cải thiện 20% có thể rất đáng quan tâm nhưng mẫu quá ít khiến CI rộng và chưa đủ bằng chứng.

Trước khi đo, nên đặt **ngưỡng cải thiện tối thiểu có ý nghĩa** (minimum practically important difference), ví dụ giảm p95 ít nhất 10% mà không làm error rate tăng. Sau đó đánh giá cả:

- Hướng và độ lớn của hiệu ứng.
- Khoảng tin cậy.
- Độ ổn định qua workload và lần chạy.
- Tác động lên latency tail, throughput, CPU, RAM và lỗi.
- Chi phí, độ phức tạp và rủi ro triển khai.

Không dùng p-value đơn lẻ làm thước đo chất lượng cải thiện.

## 25. Cỡ mẫu và số lần lặp

Không có một con số lần chạy đúng cho mọi benchmark. Số mẫu cần phụ thuộc:

- Mức biến thiên của phép đo.
- Kích thước cải thiện cần phát hiện.
- Mức tin cậy và power mong muốn.
- Tính độc lập của mẫu.
- Chi phí một lần chạy.
- Độ ổn định của percentile cần ước lượng.

Nếu đo mean với độ lệch chuẩn \(s\), sai số chuẩn giảm gần theo \(1/\sqrt{n}\). Muốn giảm SE một nửa, cần khoảng bốn lần số mẫu độc lập. Nhưng tăng số lần lặp không khắc phục bias do A luôn được đo lúc máy lạnh còn B luôn được đo lúc máy nóng.

Với latency p99, cỡ mẫu phải đủ lớn để có nhiều quan sát ở phần 1% đuôi. Chọn số mẫu theo câu hỏi và độ chính xác cần thiết, không dừng ngay khi có một con số đẹp.

## 26. Tránh đo nhiều lần nhưng không độc lập

Các lần lặp có thể phụ thuộc nhau:

- Cache và page cache giữ trạng thái từ lần trước.
- CPU nhiệt lên dần qua các vòng.
- JIT thay đổi code sau mỗi lần chạy.
- Database cache tích lũy dữ liệu.
- Một tiến trình nền tạo chu kỳ tải.

Nếu coi mọi vòng lặp bên trong một process là mẫu độc lập, độ bất định có thể bị đánh giá thấp. Có thể chia thành nhiều batch/process độc lập, xen kẽ thứ tự A/B và ghi metadata cho từng batch.

Đơn vị lấy mẫu phải phù hợp với câu hỏi. Nếu người dùng triển khai một binary mới, đơn vị độc lập có thể là lần chạy process hoặc lần deploy, không nhất thiết là từng request trong cùng một process.

## 27. Coordinated omission trong đo latency

Một load generator kiểu closed-loop gửi request mới chỉ sau khi request trước hoàn tất. Khi server bị chậm, generator cũng gửi ít request hơn đúng vào khoảng server đang chậm. Các request lẽ ra phải được gửi trong thời gian đó không được tạo ra, khiến histogram latency có thể đánh giá thấp tail.

Hiện tượng này thường được gọi là **coordinated omission**. Nó đặc biệt quan trọng khi đo hệ thống phục vụ request theo thời gian thực.

Để tránh:

- Chọn mô hình tải phù hợp: open-loop hoặc arrival rate được kiểm soát khi cần mô phỏng request đến độc lập.
- Ghi nhận thời điểm request dự kiến được gửi, không chỉ thời điểm generator thực sự gửi.
- Dùng công cụ/histogram có hỗ trợ hiệu chỉnh coordinated omission khi thích hợp.
- Báo cáo offered load, achieved throughput, dropped requests và queueing.

Không phải lúc nào open-loop cũng đúng; nó có thể tạo queue vô hạn nếu offered load vượt khả năng hệ thống. Cần đặt giới hạn và đo cả request bị từ chối hoặc bỏ.

## 28. Độ chính xác của clock và cách đo thời gian

Đo duration cần clock đơn điệu (monotonic), không dùng wall clock có thể nhảy do đồng bộ giờ. Trong Python, hàm perf_counter_ns() phù hợp để đo khoảng thời gian ngắn ở mức ứng dụng.

Nguyên tắc:

- Đo đúng ranh giới thao tác cần quan tâm.
- Dùng cùng clock cho thời điểm bắt đầu và kết thúc.
- Tránh định dạng hoặc ghi log nặng bên trong vùng đo.
- Dùng độ phân giải phù hợp; nanosecond API không đồng nghĩa độ chính xác tuyệt đối nanosecond.
- Ghi lại overhead của harness nếu nó đáng kể so với thao tác.

Với thao tác chỉ mất vài chục nanosecond, chi phí gọi clock và vòng lặp đo có thể cùng bậc với công việc. Khi đó cần đo batch đủ lớn, trừ overhead có căn cứ hoặc dùng hardware counter phù hợp.

## 29. Instrumentation overhead và observer effect

Việc đo có thể làm thay đổi hệ thống:

- Logging mỗi request tạo thêm I/O và lock contention.
- Tracing/metrics có thể thêm allocation và CPU work.
- Debug build làm thay đổi code generation.
- Profiler sampling có thể tạo overhead.
- Packet capture làm tăng CPU và memory bandwidth.

Đây là observer effect: công cụ quan sát tác động lên đối tượng được quan sát. Hãy dùng instrumentation tối thiểu cho benchmark chính; sau đó chạy profiling riêng để tìm nguyên nhân. Không so sánh một phiên bản chạy có profiler với phiên bản khác không có profiler.

## 30. CPU, cache và trạng thái hệ thống

Đối với benchmark CPU:

- Ghi CPU model, số core/logical CPU và microcode nếu có.
- Ghi governor, turbo/frequency behavior và nhiệt độ khi liên quan.
- Giữ affinity nhất quán nếu mục tiêu là so sánh cùng core.
- Ghi NUMA policy và memory placement với workload nhạy NUMA.
- Chạy đủ warm-up nếu đo steady-state.
- Theo dõi context switch, migrations, page fault và cache miss khi cần giải thích kết quả.

Không nhất thiết phải khóa tần số CPU trong mọi phép đo. Nếu mục tiêu là hiệu năng người dùng thực tế, DVFS/turbo là một phần của hệ thống. Nếu mục tiêu là cô lập một thay đổi vi kiến trúc, có thể cần kiểm soát tần số và nhiệt chặt hơn. Điều quan trọng là nêu rõ điều kiện.

## 31. I/O, filesystem và network noise

Benchmark I/O có thể bị chi phối bởi cache:

- Đọc lần đầu có thể phải lấy dữ liệu từ thiết bị.
- Lần sau dữ liệu có thể nằm trong page cache.
- Write có thể chỉ ghi vào cache rồi flush sau đó.
- Filesystem journal, TRIM, background compaction và queue thiết bị làm latency thay đổi.

Benchmark network chịu ảnh hưởng của:

- RTT, packet loss, retransmission và queueing.
- Route, Wi-Fi, congestion và tải của peer.
- TLS handshake, connection reuse và DNS.
- Socket buffer và scheduling ở hai endpoint.

Hãy quyết định đo cold I/O, warm-cache I/O, durable write hay buffered write. Với network, tách thời gian DNS/connect/TLS khỏi thời gian request nếu câu hỏi chỉ nhắm tới xử lý ứng dụng.

## 32. So sánh phiên bản phần mềm công bằng

Khi so sánh hai phiên bản:

1. Dùng cùng compiler/runtime và dependency nếu không phải yếu tố thử nghiệm.
2. Ghi commit/build ID và flags.
3. Dùng cùng dữ liệu và cấu hình.
4. Warm-up tương đương.
5. Xen kẽ hoặc ngẫu nhiên hóa thứ tự A/B.
6. Đo nhiều batch độc lập.
7. Lưu raw samples và metadata.
8. So sánh cả metric chính lẫn guardrail.
9. Chạy lại trong workload đại diện khác nếu kết luận cần khái quát rộng.

Nếu B được build bằng compiler mới hơn còn A dùng compiler cũ, kết quả đo là tác động tổng hợp của code và toolchain. Không được quy toàn bộ khác biệt cho một thay đổi trong source code.

## 33. Công cụ benchmark trên Linux

Một số công cụ hữu ích:

| Công cụ | Mục đích |
|---|---|
| hyperfine | Chạy lặp command, warm-up và tóm tắt thời gian |
| /usr/bin/time | Đo elapsed time, user CPU và system CPU của command |
| perf stat | Đo cycles, instructions, cache events và một số counter khác |
| taskset | Giới hạn CPU affinity |
| numactl | Điều khiển CPU/memory NUMA policy |
| vmstat, iostat | Quan sát tải hệ thống và I/O |
| ss, sar | Quan sát socket/network và thống kê hệ thống |

Ví dụ chạy command lặp bằng hyperfine:

~~~bash
hyperfine --warmup 5 --runs 30 './program --input data.bin'
~~~

So sánh hai phiên bản:

~~~bash
hyperfine --warmup 5 --runs 30 \
  './version-a --input data.bin' \
  './version-b --input data.bin'
~~~

hyperfine đo thời gian chạy command ở mức process, bao gồm chi phí khởi động process. Nếu cần đo một hàm trong process đã khởi động hoặc latency từng request, cần benchmark harness phù hợp hơn.

## 34. Dùng perf stat để tìm thay đổi về CPU

perf stat có thể chạy workload nhiều lần và thu thập counter:

~~~bash
perf stat -r 10 -e cycles,instructions,branches,branch-misses,cache-misses ./program
~~~

Một số tỷ lệ có thể tính:

\[
CPI=\frac{cycles}{instructions}
\]

\[
IPC=\frac{instructions}{cycles}
\]

Counter tổng quát có thể được ánh xạ khác nhau theo CPU và kernel; một số event không hỗ trợ hoặc bị multiplex. Đọc cảnh báo và tỷ lệ thời gian counter thực sự được enable. perf stat giúp giải thích CPU behavior nhưng không thay thế wall-clock latency hoặc throughput.

## 35. Ví dụ Python đo lặp và ghép cặp

Ví dụ dưới đây đo thời gian của hai command A/B theo cặp, warm-up trước, ngẫu nhiên hóa thứ tự và giữ raw samples. Nó dùng time.perf_counter_ns() để đo elapsed time của mỗi process:

~~~python
import csv
import random
import statistics
import subprocess
import time

COMMANDS = {
    "A": ["./version-a", "--input", "data.bin"],
    "B": ["./version-b", "--input", "data.bin"],
}

def run_once(command):
    start = time.perf_counter_ns()
    subprocess.run(command, check=True)
    end = time.perf_counter_ns()
    return (end - start) / 1_000_000  # milliseconds

# Warm-up tương đương; ngẫu nhiên hóa thứ tự để tránh ưu tiên cố định.
rng = random.Random(2026)
warmup_order = ["A", "B"]
rng.shuffle(warmup_order)
for name in warmup_order:
    run_once(COMMANDS[name])

samples = {"A": [], "B": []}
paired_ratios = []
pair_rows = []

for pair_index in range(30):
    order = ["A", "B"]
    rng.shuffle(order)
    pair = {}
    for name in order:
        pair[name] = run_once(COMMANDS[name])
        samples[name].append(pair[name])
    paired_ratios.append(pair["B"] / pair["A"])
    pair_rows.append({
        "pair": pair_index + 1,
        "order": "->".join(order),
        "A_ms": pair["A"],
        "B_ms": pair["B"],
        "B_over_A": pair["B"] / pair["A"],
    })

with open("benchmark_samples.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=pair_rows[0].keys())
    writer.writeheader()
    writer.writerows(pair_rows)

for name in ("A", "B"):
    values = samples[name]
    print(
        name,
        "n=", len(values),
        "mean_ms=", statistics.mean(values),
        "median_ms=", statistics.median(values),
        "sd_ms=", statistics.stdev(values),
    )

print("median paired B/A ratio=", statistics.median(paired_ratios))
~~~

Đây là ví dụ học tập, không phải harness thống kê hoàn chỉnh. Nó đo cả process startup và output của command; nếu command tạo output lớn, phần I/O đó cũng nằm trong thời gian. File benchmark_samples.csv lưu từng cặp, thứ tự chạy và tỷ số B/A để có thể phân tích lại. Các cặp chạy liên tiếp có thể vẫn tương quan; 30 cặp không bảo đảm đủ để ước lượng p99 hoặc phát hiện cải thiện nhỏ. Cần kiểm tra phân phối, tăng số batch nếu cần và xác nhận bằng workload đại diện.

## 36. Cách đọc một báo cáo benchmark

Một báo cáo có thể trình bày:

| Metric | Phiên bản A | Phiên bản B | Thay đổi |
|---|---:|---:|---:|
| Median latency | 20 ms | 18 ms | giảm 10% |
| p95 latency | 45 ms | 39 ms | giảm 13,3% |
| p99 latency | 90 ms | 110 ms | tăng 22,2% |
| Throughput | 4.000 req/s | 4.300 req/s | tăng 7,5% |
| Error rate | 0,01% | 0,20% | tăng |

Trong ví dụ, B có median và throughput tốt hơn nhưng p99 và error rate xấu hơn. Nếu yêu cầu dịch vụ đặt p99 hoặc error rate làm SLO, không thể tuyên bố B cải thiện tổng thể chỉ dựa trên median.

Phần kết luận nên nêu:

- Metric chính và guardrail.
- Kích thước, nguồn và số mẫu.
- Thống kê trung tâm và độ phân tán.
- Hiệu ứng A/B cùng khoảng bất định nếu có.
- Điều kiện benchmark và giới hạn khái quát.

## 37. Reproducibility — để người khác tái tạo phép đo

Một phép đo có thể tái tạo cần lưu:

- Source revision, binary hash hoặc build ID.
- Compiler, runtime, dependency và flags.
- CPU, RAM, storage, network và hệ điều hành/kernel.
- Workload, input hash, kích thước và cách sinh dữ liệu.
- Warm-up, số lần chạy, thứ tự chạy và thời gian nghỉ.
- CPU affinity, NUMA policy, governor và trạng thái tải nếu liên quan.
- Raw samples, timestamp, log và phiên bản công cụ đo.
- Quy tắc loại mẫu và phương pháp thống kê.

Chỉ lưu bảng mean cuối cùng sẽ khiến người khác không thể kiểm tra outlier, phân phối hoặc tính toán lại CI. Giữ raw data ở định dạng có cấu trúc và ghi rõ đơn vị.

## 38. Quy trình benchmark có căn cứ

~~~mermaid
flowchart TD
    Q["Định nghĩa câu hỏi và metric"] --> W["Chọn workload đại diện"]
    W --> E["Cố định môi trường và điều kiện"]
    E --> H["Warm-up hoặc chuẩn bị cold-start"]
    H --> R["Chạy lặp, randomize và lưu raw samples"]
    R --> D["Kiểm tra phân phối và nguồn nhiễu"]
    D --> S["Tính mean/median/SD/percentile/CI"]
    S --> C["So sánh hiệu ứng và ý nghĩa thực tế"]
    C --> P["Lưu cấu hình và báo cáo để tái tạo"]
~~~

Các bước cụ thể:

1. Xác định câu hỏi, workload, metric và ngưỡng cải thiện có ý nghĩa.
2. Chọn môi trường đại diện và ghi cấu hình.
3. Quyết định cold-start hay steady-state.
4. Thiết kế warm-up, số lần chạy, batch và thứ tự A/B.
5. Thu raw samples cùng metadata.
6. Kiểm tra lỗi, outlier, phân phối và tính phụ thuộc giữa mẫu.
7. Chọn thống kê phù hợp: mean/CI, median/IQR, percentile hoặc paired difference.
8. Đánh giá effect size, độ bất định và guardrail.
9. Lặp lại ở workload hoặc môi trường quan trọng khác.
10. Lưu script, dữ liệu và báo cáo.

## 39. Những nhầm lẫn thường gặp

1. **Chọn lần chạy nhanh nhất:** minimum thường phản ánh điều kiện thuận lợi, không phải hiệu năng điển hình.
2. **Chỉ báo cáo mean:** mean có thể che phân phối lệch và tail latency.
3. **Median đủ mô tả mọi thứ:** median không cho biết độ phân tán hay p99.
4. **Nhiều vòng lặp đồng nghĩa nhiều mẫu độc lập:** cache, nhiệt và JIT tạo tương quan.
5. **Warm-up luôn phải bỏ:** cold-start có thể là metric cần đo.
6. **A luôn chạy trước B không ảnh hưởng:** drift theo thời gian có thể tạo bias.
7. **CI 95% nghĩa 95% request nằm trong khoảng:** CI cho tham số ước lượng, không phải percentile request.
8. **SD giảm khi tăng số mẫu:** SD mô tả biến động; SE của mean mới giảm theo căn bậc hai số mẫu dưới giả định phù hợp.
9. **Outlier luôn là dữ liệu xấu:** outlier có thể phản ánh sự kiện production quan trọng.
10. **P-value nhỏ nghĩa cải thiện đáng kể:** cần xét effect size và ý nghĩa thực tế.
11. **Throughput cao luôn tốt hơn:** latency tail và error rate có thể xấu đi.
12. **Benchmark command đo riêng phần xử lý:** thời gian có thể gồm startup, I/O và setup.
13. **Profiler không ảnh hưởng kết quả:** instrumentation có thể làm thay đổi workload.
14. **Một máy nhàn rỗi đại diện production:** môi trường thật có contention và biến động.
15. **Một workload đủ đại diện:** cần chọn nhiều workload nếu ứng dụng có nhiều đường đi và kiểu tải.

## 40. Bài tập tự kiểm tra

**Bài 1.** Năm lần đo có thời gian 10, 11, 10, 12 và 27 ms. Tính mean và median. Vì sao hai giá trị khác nhau?

**Bài 2.** Một benchmark có mean 100 ms và SD 5 ms. Tính CV.

**Bài 3.** Một phép đo có p50 = 20 ms và p99 = 200 ms. Điều đó cho biết gì về đuôi phân phối?

**Bài 4.** Vì sao chạy A 30 lần rồi chạy B 30 lần có thể kém công bằng hơn ghép cặp với thứ tự ngẫu nhiên?

**Bài 5.** Phiên bản B tăng throughput 15% nhưng p99 latency tăng 40% và error rate tăng từ 0,01% lên 0,5%. Có thể kết luận B tốt hơn không? Nêu metric cần xem theo SLO.

**Bài 6.** Một load generator chỉ gửi request mới sau khi request cũ hoàn tất. Vì sao cách đo này có thể đánh giá thấp tail latency khi server bị pause?

### Đáp án gợi ý

1. Mean = 14 ms; median = 11 ms. Giá trị 27 ms kéo mean lên nhưng ít ảnh hưởng median.
2. \(CV=(5/100)\times100\%=5\%\).
3. Khoảng 1% request chậm hơn ngưỡng p99 theo quy ước percentile; đuôi phân phối rộng hơn nhiều so với phần giữa.
4. A và B có thể được đo ở hai trạng thái nhiệt, cache hoặc tải nền khác nhau. Ghép cặp và randomize phân tán drift theo thời gian.
5. Chưa thể kết luận B tốt hơn nếu SLO giới hạn p99/error rate. Cần đánh giá cả throughput, tail latency, error rate và mục tiêu dịch vụ.
6. Khi server pause, generator cũng chờ nên không phát các request lẽ ra đến trong khoảng pause; mẫu latency thiếu các request bị trì hoãn, tạo coordinated omission.

## 41. Ghi nhớ

Phép đo hiệu năng cần bắt đầu bằng câu hỏi, workload, metric và điều kiện so sánh rõ ràng. Chạy lặp, warm-up phù hợp, kiểm soát biến và ngẫu nhiên hóa thứ tự giúp giảm bias. Hãy lưu raw samples và metadata, vì một con số mean hoặc minimum không thể mô tả toàn bộ phân phối.

Mean và SD hữu ích khi giả định thống kê phù hợp; median và IQR bền vững hơn với outlier; p95/p99 mô tả tail latency; confidence interval thể hiện độ bất định của ước lượng. Paired measurement giúp so sánh trong điều kiện gần nhau. Statistical significance cần được xem cùng effect size, practical significance, latency tail, throughput và error rate.

**Một kết luận hiệu năng đáng tin cậy phải nêu rõ đã đo điều gì, đo trong điều kiện nào, kết quả biến thiên ra sao và mức cải thiện có ý nghĩa gì đối với workload thực tế.**
