# Đối chiếu năng lực được kiểm chứng với chi phí và mục tiêu dịch vụ

Một cụm máy chủ có thể đạt throughput rất cao trong một bài benchmark nhưng vẫn không đủ năng lực phục vụ production. Benchmark có thể dùng dữ liệu nhỏ, chỉ chạy một luồng request, không tính thời gian gọi database hoặc không phản ánh tải cao điểm. Ngược lại, một hệ thống có thể được cấp dư tài nguyên để đạt SLO nhưng chi phí tăng nhanh vì nhiều instance nhàn rỗi, database quá lớn hoặc dữ liệu truyền qua mạng không được tối ưu.

Đánh giá năng lực cần kết nối ba câu hỏi: hệ thống đã chứng minh có thể xử lý bao nhiêu tải trong điều kiện thực tế; mức năng lực đó đáp ứng mục tiêu dịch vụ và dự báo nhu cầu đến đâu; và tổ chức phải trả bao nhiêu để duy trì năng lực cùng mức độ tin cậy đó.

**Năng lực được kiểm chứng (verified capacity)** là mức tải mà dịch vụ đã chứng minh có thể xử lý ổn định trong điều kiện, cấu hình và thời gian thử nghiệm xác định, đồng thời đáp ứng các mục tiêu về độ trễ, tỷ lệ lỗi, tính toàn vẹn dữ liệu và khả năng phục hồi. **Đối chiếu chi phí và mục tiêu dịch vụ** là việc so sánh năng lực này với nhu cầu dự báo, SLI/SLO, yêu cầu phục hồi và tổng chi phí để chọn cấu hình có hiệu quả kinh tế mà vẫn nằm trong giới hạn rủi ro đã chấp nhận.

Trong module DevOps Reliability Operations, kết quả đối chiếu là bằng chứng quan trọng của Operational Readiness Review (ORR). ORR cần xác nhận dịch vụ có đủ năng lực cho tải dự kiến, còn headroom khi tăng trưởng hoặc mất một phần hạ tầng, đạt mục tiêu chất lượng và có chi phí được hiểu rõ. Một con số throughput đơn lẻ không thể thay thế đánh giá này.

## 1. Năng lực được kiểm chứng khác gì công suất danh nghĩa?

Công suất danh nghĩa thường được suy ra từ thông số nhà cung cấp, số lượng CPU, bộ nhớ, số connection tối đa hoặc kết quả benchmark riêng lẻ. Nó có ích khi lập giả thuyết ban đầu nhưng chưa chứng minh dịch vụ thực tế có thể phục vụ người dùng ở mức đó.

Năng lực được kiểm chứng phải gắn với một workload, một cấu hình và một tập tiêu chí đạt cụ thể. Ví dụ, tuyên bố API xử lý 2.000 request mỗi giây chưa đủ nếu không biết:

- Request có kích thước và phân bố nghiệp vụ như thế nào?
- Tỷ lệ đọc/ghi, cache hit, truy vấn database và gọi phụ thuộc là bao nhiêu?
- Độ trễ p95 và p99 có nằm trong SLO không?
- Tỷ lệ lỗi, timeout, retry và request bị từ chối là bao nhiêu?
- CPU, bộ nhớ, connection pool, queue và storage có còn headroom không?
- Hệ thống duy trì được tải đó trong bao lâu?
- Kết quả có còn đạt khi một instance hoặc một zone bị mất không?
- Dữ liệu có được xử lý đúng, không mất hoặc tạo giao dịch trùng không?

### Năng lực phải gắn với điều kiện thử nghiệm

Một báo cáo capacity test nên ghi rõ:

| Thuộc tính | Nội dung cần lưu |
|---|---|
| Phiên bản | Build, commit, container image và dependency versions |
| Cấu hình | Số instance, CPU, memory, autoscaling, pool, cache và database tier |
| Môi trường | Mức tương đồng với production, zone, network và quota |
| Workload | Request mix, payload size, dữ liệu, tenant, tỷ lệ đọc/ghi và concurrency |
| Tải | Arrival rate, throughput mục tiêu, ramp-up, burst và thời gian giữ tải |
| Phụ thuộc | Database, queue, identity, provider ngoài và các giới hạn liên quan |
| Chất lượng | Latency percentiles, error rate, availability và kết quả nghiệp vụ |
| Tài nguyên | CPU, memory, I/O, connection, queue depth, network và storage |
| Sự cố mô phỏng | Mất instance, zone, phụ thuộc hoặc thay đổi độ trễ |
| Kết luận | Mức tải đạt, điều kiện giới hạn, bottleneck và phạm vi không được kiểm chứng |

Nếu cấu hình production khác cấu hình thử nghiệm, cần giải thích khác biệt và đánh giá ảnh hưởng. Không nên áp dụng kết quả của một môi trường nhỏ hơn hoặc khác loại database như thể đó là năng lực production đã được chứng minh.

### Định nghĩa mức tải bền vững

**Sustainable capacity** là mức tải hệ thống có thể duy trì trong một khoảng thời gian đủ dài mà vẫn đáp ứng các tiêu chí chất lượng và vận hành đã đặt. Nó khác với peak throughput đạt được trong vài giây.

Khi tăng tải, throughput có thể tăng gần tuyến tính ở vùng đầu. Khi một tài nguyên bắt đầu bão hòa, latency thường tăng nhanh, queue dài hơn và error rate tăng. Điểm tải cao nhất trước khi vi phạm tiêu chí dịch vụ là căn cứ thực tế hơn để lập capacity plan.

Một kết quả capacity nên mô tả ít nhất:

- Mức tải đã đạt liên tục trong thời gian thử.
- Mức tải bắt đầu làm latency hoặc error rate vượt ngưỡng.
- Tài nguyên hoặc phụ thuộc trở thành bottleneck.
- Hành vi khi tải giảm sau giai đoạn quá tải.
- Mức tải có thể duy trì khi mất một phần năng lực.
- Điều kiện cần giữ để kết quả còn đúng, như cache warm, số replica hoặc quota.

## 2. Bắt đầu từ mục tiêu dịch vụ và nhu cầu tải

Không thể quyết định năng lực cần mua chỉ từ thông số kỹ thuật. Trước tiên cần xác định dịch vụ phải làm gì, chất lượng nào người dùng mong đợi và tải có thể thay đổi ra sao.

### Chuyển kỳ vọng thành SLI và SLO

SLI đo một khía cạnh chất lượng dịch vụ; SLO đặt mục tiêu cho SLI trong một cửa sổ thời gian. Các chỉ số thường liên quan đến năng lực gồm:

- **Latency:** thời gian người dùng chờ một thao tác hoàn tất.
- **Throughput:** số request, giao dịch hoặc tác vụ hoàn tất trong một đơn vị thời gian.
- **Error rate:** tỷ lệ thao tác thất bại theo định nghĩa đã thống nhất.
- **Availability:** tỷ lệ thời gian hoặc request mà dịch vụ đáp ứng tiêu chí sẵn sàng.
- **Freshness:** độ mới của dữ liệu nếu dịch vụ cung cấp dữ liệu cập nhật.
- **Queue age:** tuổi của công việc chờ xử lý, đặc biệt với luồng bất đồng bộ.

Ví dụ, SLO của API đặt hàng có thể quy định 99,9% request hợp lệ thành công trong cửa sổ tháng và p95 latency không vượt 300 ms trong giờ cao điểm. Đây là ví dụ minh họa; mục tiêu thực tế phải xuất phát từ nhu cầu kinh doanh và cam kết với người dùng.

SLO cần có định nghĩa đo rõ ràng. Nếu chỉ tính request trả HTTP 200 mà không xác nhận đơn đã được ghi bền vững, metric có thể báo tốt trong khi giao dịch thực tế bị mất. Nếu latency chỉ đo ở ứng dụng nhưng bỏ qua gateway hoặc client, nó có thể không phản ánh thời gian người dùng trải nghiệm.

### Phân biệt mục tiêu chất lượng và giới hạn năng lực

SLO mô tả chất lượng cần duy trì. Capacity limit mô tả giới hạn tải trong điều kiện đã xác minh. Hai khái niệm liên quan nhưng không giống nhau.

Một API có thể có SLO p95 dưới 300 ms và đạt mục tiêu ở 500 request/s. Khi tăng lên 800 request/s, p95 có thể tăng lên 450 ms dù hệ thống chưa crash. Khi đó hệ thống vẫn đang chạy nhưng đã không đáp ứng SLO. Capacity plan cần xác định mức tải tối đa còn đạt chất lượng, không chờ đến khi CPU 100% hoặc toàn bộ request thất bại.

### Dự báo workload

Nên phân tích nhiều kiểu tải:

| Kiểu tải | Đặc điểm | Câu hỏi cần trả lời |
|---|---|---|
| Bình thường | Mức sử dụng thường gặp | Chi phí nền và năng lực thường trực là bao nhiêu? |
| Cao điểm định kỳ | Theo giờ, ngày, mùa hoặc kỳ nghiệp vụ | Hệ thống có đủ capacity vào thời điểm đó không? |
| Burst | Tăng đột ngột trong thời gian ngắn | Queue, autoscaling và rate limit có hấp thụ được không? |
| Tăng trưởng | Số người dùng, giao dịch hoặc dữ liệu tăng theo tháng/quý | Khi nào cần mở rộng tài nguyên? |
| Thay đổi mix | Tỷ lệ thao tác nặng, ghi hoặc báo cáo tăng | Workload mới có làm thay đổi bottleneck không? |
| Sự kiện bất thường | Chiến dịch, đối soát, import hoặc sự cố phụ thuộc | Có kế hoạch capacity riêng cho tình huống này không? |
| N-1 / degraded | Mất một instance, node hoặc zone | Năng lực còn lại có đáp ứng tải thiết yếu không? |

Dự báo nên dựa trên dữ liệu lịch sử, kế hoạch kinh doanh, lịch sự kiện và các giả định có người xác nhận. Nếu dịch vụ mới chưa có lịch sử, cần dùng workload tương tự, ước lượng số người dùng và thử nghiệm có biên an toàn; các giả định phải được đánh dấu để cập nhật sau khi production có dữ liệu.

## 3. Xác định năng lực từ kết quả thử nghiệm

Một quy trình thử tải cần tìm ra vùng vận hành ổn định và điểm bắt đầu vi phạm mục tiêu dịch vụ.

### Các loại kiểm thử năng lực

| Loại kiểm thử | Mục tiêu | Kết quả cần quan sát |
|---|---|---|
| Smoke test | Xác nhận môi trường và luồng chính hoạt động ở tải nhỏ | Request thành công, metric và telemetry có dữ liệu |
| Load test | Đánh giá tải dự kiến trong điều kiện bình thường | Throughput, latency, error rate và tài nguyên |
| Stress test | Tăng tải vượt dự kiến để tìm giới hạn và hành vi khi quá tải | Điểm bão hòa, lỗi, queue và khả năng phục hồi |
| Spike test | Tạo burst tăng/giảm tải nhanh | Autoscaling, queue, rate limit và latency sau burst |
| Soak test | Duy trì tải trong thời gian dài | Memory leak, connection leak, queue drift và suy giảm hiệu năng |
| Scalability test | Tăng tài nguyên để xem capacity tăng như thế nào | Hiệu quả scale-out/scale-up và chi phí biên |
| Failover / N-1 test | Mất một phần năng lực trong khi còn tải | Năng lực còn lại, failover time và SLO |
| Recovery test | Giảm tải hoặc phục hồi phụ thuộc sau quá tải | Queue drain, dữ liệu, retry và thời gian trở về bình thường |

Load test phải dùng request mix đủ gần thực tế. Một bài test chỉ gọi endpoint đọc cache có thể cho throughput cao nhưng không đại diện cho luồng tạo đơn cần ghi database, giữ hàng và xác nhận thanh toán.

### Tăng tải có kiểm soát

Một kịch bản phổ biến là tăng arrival rate theo từng bậc, giữ mỗi bậc đủ lâu để hệ thống ổn định rồi mới tăng tiếp. Ở mỗi bậc, thu thập:

- Offered load: số request được tạo ra.
- Accepted load: số request được hệ thống tiếp nhận.
- Completed throughput: số request hoàn tất thành công hoặc thất bại.
- Latency distribution: p50, p90, p95, p99 và max có ngữ cảnh.
- Error và timeout rate.
- Queue depth, queue age và pending requests.
- CPU, memory, GC, disk I/O, network và connection pool.
- Database query latency, lock wait, connection use và replication lag.
- Chi phí tài nguyên theo thời gian nếu có thể đo.

Cần phân biệt offered load với completed throughput. Khi hệ thống từ chối hoặc bỏ request, completed throughput có thể thấp hơn nhiều so với lượng tải được gửi vào. Nếu chỉ báo cáo số request được xử lý mà không báo số request bị loại, kết quả có thể gây hiểu nhầm.

### Xác định điểm bão hòa

Điểm bão hòa xuất hiện khi tăng tải thêm không còn làm throughput tăng tương ứng, trong khi latency, queue hoặc error rate tăng nhanh. Bottleneck có thể nằm ở CPU, database, lock, connection pool, storage, network, quota hoặc một phụ thuộc bên ngoài.

Không phải lúc nào CPU 100% cũng là dấu hiệu duy nhất. Một ứng dụng có CPU 30% vẫn có thể bão hòa do thread chờ database, connection pool đầy hoặc giới hạn concurrency. Phân tích cần kết hợp telemetry ở các lớp và trace của luồng nghiệp vụ.

### Ghi rõ phạm vi năng lực

Kết luận nên có dạng cụ thể:

- Với cấu hình A, workload B duy trì được C request/s trong D phút.
- p95 và p99 latency nằm trong giới hạn nào.
- Error rate và business success rate đạt bao nhiêu.
- Tài nguyên lớn nhất ở mức nào và bottleneck nào xuất hiện đầu tiên.
- Khi mất một instance hoặc zone, capacity còn lại là bao nhiêu.
- Những điều kiện nào chưa được thử hoặc chưa được chứng minh.

Không nên ghi “hệ thống chịu tải tốt” hoặc “đủ cho production” nếu không có tiêu chí và bằng chứng định lượng.

## 4. Đối chiếu capacity với tải dự báo và headroom

Sau khi có mức tải bền vững đã kiểm chứng, cần so sánh với nhu cầu hiện tại, dự báo tăng trưởng và tình huống suy giảm.

### Headroom là gì?

Headroom là phần năng lực còn lại so với nhu cầu dự kiến hoặc ngưỡng vận hành. Headroom giúp hấp thụ biến động, tăng trưởng và sự cố mà không vi phạm SLO.

Một cách tính đơn giản:

\[
\text{Headroom} =
\frac{\text{Verified Capacity} - \text{Forecast Peak Load}}
{\text{Forecast Peak Load}} \times 100\%
\]

Ví dụ, nếu năng lực đã kiểm chứng là 1.000 request/s và peak forecast là 800 request/s:

\[
\text{Headroom} = \frac{1000 - 800}{800} \times 100\% = 25\%
\]

Công thức này chỉ có ý nghĩa khi capacity và forecast dùng cùng loại workload, cùng đơn vị và cùng tiêu chí chất lượng. Nếu verified capacity đo request đọc đơn giản còn forecast gồm nhiều giao dịch ghi, không thể so sánh trực tiếp.

### Headroom bình thường và headroom khi mất một phần hạ tầng

Với dịch vụ quan trọng, cần tính năng lực trong kịch bản N-1 hoặc mất một zone. Một cụm có thể xử lý 1.000 request/s khi mọi zone hoạt động nhưng chỉ còn 600 request/s khi một zone mất. Nếu peak forecast là 700 request/s, hệ thống có thể đáp ứng ở trạng thái bình thường nhưng không đủ capacity trong tình huống failover.

Nên so sánh ít nhất:

- Capacity bình thường với peak forecast.
- Capacity sau khi mất một instance hoặc node.
- Capacity sau khi mất một zone nếu kiến trúc yêu cầu.
- Capacity khi một phụ thuộc chậm hoặc chuyển sang chế độ suy giảm.
- Capacity trong thời gian autoscaling chưa hoàn tất.
- Capacity khi chạy rolling deployment hoặc tác vụ bảo trì.

### Xác định headroom theo mức độ quan trọng

Không có một tỷ lệ headroom chung cho mọi dịch vụ. Mức cần thiết phụ thuộc vào:

- Mức biến động và độ khó dự báo của tải.
- Thời gian autoscaling hoặc cấp phát tài nguyên.
- Mức độ quan trọng và blast radius.
- SLO, RTO/RPO và yêu cầu N-1.
- Thời gian cần để phát hiện, quyết định và mở rộng.
- Giới hạn quota hoặc tốc độ cấp phát từ nhà cung cấp.

Dịch vụ có tải ổn định và autoscaling nhanh có thể cần cách dự phòng khác dịch vụ có burst lớn hoặc phụ thuộc vào quota cấp phát chậm. Headroom nên được ghi cùng lý do và điều kiện xem xét lại.

### Dự báo theo thời gian

Capacity plan cần chỉ ra khi nào tải dự kiến vượt năng lực. Có thể dùng kịch bản thấp, cơ sở và cao:

| Kịch bản | Giả định | Cách sử dụng |
|---|---|---|
| Thấp | Tăng trưởng chậm, ít sự kiện lớn | Xác định mức tài nguyên tối thiểu |
| Cơ sở | Theo kế hoạch kinh doanh và xu hướng hiện tại | Lập ngân sách và capacity thường kỳ |
| Cao | Tăng trưởng nhanh, chiến dịch lớn hoặc biến động bất lợi | Xác định trigger mở rộng và phương án dự phòng |

Dự báo cần nêu nguồn dữ liệu, khoảng thời gian, giả định và độ tin cậy. Nếu tăng trưởng thực tế vượt kịch bản cao, owner cần kích hoạt rà soát thay vì tiếp tục dựa trên dự báo cũ.

## 5. Đo chi phí ở cùng đơn vị với giá trị dịch vụ

Tổng hóa đơn hạ tầng không cho biết một dịch vụ có hiệu quả kinh tế hay không. Chi phí cần được phân bổ theo dịch vụ, môi trường, workload hoặc đơn vị nghiệp vụ để có thể so sánh.

### Các nhóm chi phí

| Nhóm chi phí | Thành phần có thể tính |
|---|---|
| Compute | VM, container nodes, CPU, memory, accelerator và autoscaling headroom |
| Storage | Database storage, object storage, snapshot, backup và IOPS |
| Network | Egress, inter-zone/inter-region traffic, load balancer, NAT và CDN |
| Managed services | Database managed, cache, queue, search, identity và observability |
| Licensing | Phí theo instance, core, user, request hoặc dung lượng |
| Resilience | Replica, standby region, backup retention và DR capacity |
| Non-production | Development, test, staging, performance test và temporary environments |
| Operations | Monitoring, logging, on-call tooling, support plan và công sức vận hành |
| Migration / change | Chuyển dữ liệu, chạy song song, dual-write và giai đoạn chuyển đổi |

Chi phí nên được phân loại thành:

- **Fixed / baseline cost:** khoản phải trả để duy trì dịch vụ ngay cả khi tải thấp.
- **Variable cost:** thay đổi theo request, transaction, data volume hoặc thời gian sử dụng.
- **Step cost:** tăng theo từng bậc khi cần thêm node, tier hoặc license.
- **One-time cost:** migration, thiết lập, kiểm thử hoặc mua sắm ban đầu.

Chi phí DR và headroom thường bị bỏ sót nếu chỉ tính cấu hình chạy bình thường. Một dịch vụ cần dự phòng đa vùng phải tính cả tài nguyên standby, replication và kiểm thử phục hồi.

### Chọn đơn vị chi phí phù hợp

Một số đơn vị hữu ích:

- Cost per successful request.
- Cost per completed transaction hoặc order.
- Cost per active user hoặc tenant.
- Cost per 1.000 API calls.
- Cost per GB lưu trữ hoặc truyền dữ liệu.
- Cost per batch, report hoặc job hoàn tất.
- Cost per unit of capacity được duy trì trong SLO.

Ví dụ, chi phí trên mỗi giao dịch thành công:

\[
\text{Cost per successful transaction} =
\frac{\text{Total service cost in period}}
{\text{Successful transactions in period}}
\]

Phải dùng số giao dịch thành công theo định nghĩa nghiệp vụ. Nếu lấy tổng request gồm cả retry và lỗi làm mẫu số, chi phí đơn vị có thể trông thấp hơn thực tế. Nếu tính chi phí của một dịch vụ dùng chung, cần quy tắc phân bổ rõ ràng để tránh tính trùng hoặc bỏ sót.

### Ví dụ tính unit cost

Giả sử trong một tháng, dịch vụ có tổng chi phí hạ tầng và nền tảng là 48.000 đơn vị tiền tệ, hoàn tất 16 triệu giao dịch thành công:

\[
\text{Unit cost} = \frac{48,000}{16,000,000}
= 0.003 \text{ per transaction}
\]

Đây là số minh họa. Báo cáo thực tế cần ghi rõ tiền tệ, cửa sổ thời gian, thành phần chi phí bao gồm và cách phân bổ shared services.

## 6. So sánh chi phí với SLO và năng lực đã chứng minh

Cấu hình rẻ nhất không phải lúc nào cũng là cấu hình có hiệu quả kinh tế tốt nhất. Nếu tiết kiệm compute làm latency vượt SLO hoặc làm tăng lỗi giao dịch, chi phí trên mỗi kết quả thành công có thể tăng do retry, hỗ trợ khách hàng và công việc khắc phục.

Cần so sánh từng phương án theo ít nhất bốn chiều:

1. Năng lực đã kiểm chứng trong workload đại diện.
2. Mức đáp ứng SLI/SLO và headroom.
3. Khả năng phục hồi trong kịch bản lỗi phù hợp.
4. Tổng chi phí và chi phí trên đơn vị giá trị hoàn tất.

### Bảng so sánh cấu hình

| Phương án | Verified capacity | SLO | N-1 / degraded capacity | Chi phí kỳ dự báo | Nhận định |
|---|---:|---|---:|---:|---|
| A – Baseline | Đo bằng load test | Đạt ở tải dự kiến | Đạt hoặc không tùy kết quả thử | Cơ sở so sánh | Phương án hiện tại |
| B – Rightsized | Phải đo lại sau khi giảm tài nguyên | Có thể giảm headroom | Có thể không đạt N-1 | Thấp hơn | Chỉ chọn nếu vẫn đáp ứng mọi tiêu chí |
| C – Optimized | Đo sau tối ưu cache/query/concurrency | Cần xác minh | Cần xác minh | Có thể giảm mà giữ capacity | Ưu tiên đánh giá nếu có bằng chứng |
| D – Resilient | Có thêm standby hoặc replica | Có thể cải thiện | Mục tiêu N-1 rõ hơn | Cao hơn | Phù hợp khi tác động gián đoạn lớn |

Không nên điền số năng lực hoặc kết luận đạt dựa trên cấu hình lý thuyết. Mỗi phương án cần được thử trên cấu hình tương ứng hoặc có mô hình đã được hiệu chỉnh bằng dữ liệu thực nghiệm.

### Cost-performance curve

Khi tăng tài nguyên, throughput thường tăng đến một điểm, sau đó lợi ích biên giảm. Khi giảm tài nguyên, chi phí có thể giảm nhưng latency và lỗi có thể tăng nhanh gần vùng bão hòa.

Có thể biểu diễn các phương án bằng đồ thị chi phí theo năng lực:

~~~mermaid
xychart-beta
    title "Minh họa quan hệ chi phí và năng lực"
    x-axis ["A", "B", "C", "D"]
    y-axis "Chi phí tương đối" 0 --> 100
    bar [55, 38, 45, 78]
~~~

Đồ thị chỉ minh họa cách so sánh. Khi phân tích thực tế, cần thể hiện thêm SLO, headroom và năng lực N-1; hai phương án có cùng chi phí có thể khác nhau đáng kể về rủi ro.

### Tối ưu chi phí mà vẫn giữ SLO

Các biện pháp nên được ưu tiên theo khả năng giảm lãng phí mà không làm giảm chất lượng:

- Tối ưu query, index và transaction để giảm thời gian giữ connection.
- Cache dữ liệu phù hợp với freshness requirement.
- Điều chỉnh request/response payload và giảm truyền dữ liệu không cần thiết.
- Dùng autoscaling theo tín hiệu phù hợp, có min capacity và scale-up lead time.
- Rightsize CPU/memory dựa trên đo lường thay vì mức cấp phát dư lâu dài.
- Tách workload batch khỏi luồng tương tác.
- Dùng storage tier và retention phù hợp với yêu cầu dữ liệu.
- Giảm log trùng lặp, sampling trace có kiểm soát và giữ metric thiết yếu.
- Tối ưu lịch chạy job và tắt tài nguyên non-production khi không cần.
- Đánh giá managed service tier theo throughput, latency và failover thực tế.

Không nên giảm replica, backup, monitoring hoặc capacity dự phòng chỉ vì chúng ít được sử dụng trong ngày bình thường. Các tài nguyên đó có thể đang cung cấp khả năng chịu lỗi cần thiết.

## 7. Tính chi phí của headroom và độ tin cậy

Headroom có chi phí, nhưng thiếu headroom cũng có chi phí. Khi hệ thống gần bão hòa, một đợt burst nhỏ có thể làm latency tăng, request timeout, retry nhiều hơn và gây vi phạm SLO. Sự cố có thể kéo theo mất doanh thu, hoàn tiền, hỗ trợ khách hàng hoặc khôi phục thủ công.

Cần so sánh:

- Chi phí giữ năng lực dự phòng.
- Xác suất và tác động của tình huống vượt tải.
- Chi phí vi phạm SLO hoặc SLA.
- Thời gian cần để mở rộng tài nguyên khi tải tăng.
- Khả năng giảm tải bằng rate limit, queue hoặc degraded mode.
- Chi phí vận hành và kiểm thử phương án dự phòng.

### Headroom không phải tài nguyên nhàn rỗi vô ích

Một phần capacity chưa được sử dụng trong điều kiện bình thường có thể là năng lực cần thiết để hấp thụ burst, failover hoặc tăng trưởng ngắn hạn. Cần đánh giá nó theo kịch bản mà nó bảo vệ.

Ví dụ, nếu một dịch vụ thanh toán phải tiếp tục phục vụ khi mất một zone, capacity dư trong trạng thái bình thường có thể là phần dự phòng để zone còn lại nhận tải. Giảm replica ở mỗi zone có thể tiết kiệm chi phí nhưng khiến cấu hình N-1 không còn đạt.

### Chi phí của autoscaling

Autoscaling có thể giảm chi phí khi tải thấp, nhưng cần tính:

- Thời gian phát hiện tín hiệu và khởi tạo instance mới.
- Startup time, image pull, warm-up và cache warm.
- Quota và capacity có sẵn ở region/zone.
- Chi phí burst khi scale-out.
- Scale-in delay và nguy cơ đóng instance đang xử lý.
- Minimum replica để đáp ứng tải nền và failover.
- Metric trigger có thể dao động hoặc phản ứng quá muộn không.

Autoscaling không thay thế capacity planning. Nếu burst xảy ra nhanh hơn thời gian cấp phát, hệ thống vẫn cần headroom hoặc cơ chế admission control.

### Đánh giá tổng chi phí sở hữu

Khi so sánh kiến trúc hoặc nhà cung cấp, nên tính TCO trong cùng một khoảng thời gian:

\[
TCO = C_{\text{compute}} + C_{\text{storage}} +
C_{\text{network}} + C_{\text{license}} +
C_{\text{operations}} + C_{\text{resilience}}
\]

TCO có thể bao gồm chi phí thiết lập hoặc migration được phân bổ theo thời gian. Cần ghi rõ khoản nào đã tính và khoản nào chưa có dữ liệu. Một phương án có hóa đơn cloud thấp hơn nhưng cần nhiều giờ vận hành thủ công hoặc license bổ sung có thể không rẻ hơn khi xét toàn bộ vòng đời.

## 8. Đánh giá chi phí trong các kịch bản tải và sự cố

Một cấu hình chỉ tối ưu ở tải trung bình có thể không phù hợp với peak hoặc khi một phần hệ thống ngừng hoạt động. Nên lập bảng kịch bản để so sánh capacity, SLO và cost.

| Kịch bản | Nhu cầu | Năng lực cần kiểm chứng | Chi phí cần xem |
|---|---|---|---|
| Normal | Tải thường ngày | Capacity nền và latency | Baseline compute, database, storage |
| Peak | Cao điểm dự báo | Throughput và headroom tại peak | Scale-out, database tier và network |
| Burst | Tăng nhanh trong thời gian ngắn | Queue, admission control, autoscaling delay | Tài nguyên tạm thời và chi phí xử lý backlog |
| Growth | Tăng trưởng theo tháng/quý | Ngày dự kiến chạm capacity threshold | Chi phí mở rộng theo từng bậc |
| N-1 | Mất một instance hoặc zone | Capacity còn lại và SLO | Standby, replica và cross-zone traffic |
| Dependency degradation | Database/provider chậm | Degraded throughput và queue limits | Retry, extra compute và vận hành sự cố |
| Recovery | Hệ thống phục hồi sau quá tải | Tốc độ drain queue và tránh burst | Tài nguyên tạm thời để xử lý backlog |

### Dùng scenario để chọn ngưỡng mở rộng

Một capacity plan có thể đặt trigger khi:

- Forecast peak trong kỳ tới tiến gần ngưỡng capacity đã kiểm chứng.
- Headroom N-1 xuống dưới mức được phê duyệt.
- Queue age hoặc latency tăng liên tục dù throughput chưa tăng.
- Autoscaling thường xuyên chạm max replica.
- Database connection, storage IOPS hoặc network egress gần giới hạn.
- Unit cost tăng bất thường do retry, query hoặc truyền dữ liệu.
- Tốc độ tăng tải vượt giả định của forecast.

Ngưỡng phải gắn với owner, hành động và thời gian phản hồi. Cảnh báo capacity không có người nhận hoặc không có quy trình mở rộng sẽ không giúp ngăn sự cố.

## 9. Phân tích trade-off giữa chi phí, hiệu năng và độ tin cậy

Các quyết định capacity thường có đánh đổi. Mục tiêu không phải tối thiểu hóa mọi chi phí mà là đạt mức dịch vụ cần thiết với tổng chi phí và rủi ro hợp lý.

### Các lựa chọn thường gặp

**Scale up** tăng CPU, memory hoặc tier của một thành phần. Cách này có thể đơn giản nhưng bị giới hạn bởi kích thước lớn nhất, có thể tạo điểm lỗi tập trung và chi phí tăng theo bậc.

**Scale out** thêm instance hoặc worker. Cách này tăng khả năng song song và phân tán tải, nhưng cần kiểm tra state sharing, database capacity, network, license và overhead điều phối.

**Caching** giảm truy vấn hoặc tính toán lặp lại. Cần cân bằng freshness, invalidation, memory cost và hành vi khi cache lỗi.

**Asynchronous processing** giúp tách luồng tiếp nhận khỏi xử lý nặng. Cần tính chi phí broker, storage, consumer lag, retry và đối soát.

**Multi-zone / multi-region** tăng khả năng chịu lỗi. Chi phí có thể tăng do replica, replication, network và kiểm thử DR; cần gắn với criticality và RTO/RPO.

**Rate limiting / admission control** giới hạn tải để bảo vệ chức năng thiết yếu. Có thể từ chối một số request nhưng giữ SLO cho nhóm chức năng ưu tiên.

### So sánh lợi ích biên

Khi tăng thêm một đơn vị tài nguyên, cần hỏi:

- Throughput tăng thêm bao nhiêu?
- Latency và error rate thay đổi ra sao?
- Có chuyển bottleneck sang database hoặc network không?
- Chi phí tăng theo tuyến tính hay theo bậc?
- Năng lực tăng thêm có hữu ích trong kịch bản thực tế nào?
- Có cách tối ưu code hoặc query rẻ hơn không?

Khi giảm tài nguyên, cần hỏi:

- Mức tải nào sẽ bắt đầu vi phạm SLO?
- N-1 capacity có còn đủ không?
- Thời gian scale-out có đáp ứng burst không?
- Chi phí của việc giảm headroom có được chấp nhận không?
- Có thể giới hạn chức năng không thiết yếu thay vì giảm năng lực toàn hệ thống không?

Một thay đổi chỉ nên được chấp nhận khi đã đo tác động và xác định điều kiện rollback. Rightsizing không nên dựa vào CPU trung bình thấp nếu p99 latency, queue hoặc failover capacity cho thấy tài nguyên đang cần thiết ở các thời điểm quan trọng.

## 10. Ví dụ: đối chiếu năng lực và chi phí của API đặt hàng

Giả sử một dịch vụ API đặt hàng có peak forecast 700 request/s trong quý tới. Mục tiêu dịch vụ minh họa:

- p95 latency không quá 300 ms cho luồng tạo đơn.
- Business success rate ít nhất 99,9% với request hợp lệ.
- Khi mất một zone, dịch vụ vẫn xử lý được tải thiết yếu.
- Không tạo đơn trùng hoặc xác nhận giao dịch khi trạng thái thanh toán chưa rõ.

Đội thử nghiệm một cấu hình có ba zone, database managed và queue cho các tác vụ thông báo. Sau load test 60 phút ở 1.000 request/s, kết quả ghi nhận:

| Chỉ số | Kết quả thử nghiệm | Tiêu chí |
|---|---:|---|
| Throughput hoàn tất | 1.000 request/s | Đạt tải mục tiêu của test |
| p95 latency | 240 ms | Không quá 300 ms |
| Error rate kỹ thuật | 0,04% | Trong ngưỡng test đã đặt |
| Business success rate | 99,96% | Ít nhất 99,9% |
| CPU peak | 68% | Còn headroom |
| Memory peak | 72% | Không có xu hướng tăng liên tục |
| Database connection usage | 65% ngân sách | Không chạm giới hạn |
| Queue age | 1,8 giây ở p95 | Trong giới hạn nghiệp vụ của tác vụ bất đồng bộ |

Trong thử nghiệm mất một zone, capacity bền vững còn lại được đo là 850 request/s với p95 270 ms và business success rate 99,93%. So với peak forecast 700 request/s, headroom N-1 là:

\[
\frac{850 - 700}{700} \times 100\% \approx 21.4\%
\]

Kết quả này cho thấy cấu hình có thể đáp ứng tải dự báo trong kịch bản N-1 đã thử, với các điều kiện và giới hạn ghi trong báo cáo.

### So sánh các phương án chi phí

Giả sử đội đánh giá ba phương án theo cùng workload và cùng kỳ ngân sách. Các con số sau chỉ là minh họa:

| Phương án | Chi phí/tháng | Capacity bình thường | Capacity N-1 | SLO tại peak forecast | Nhận định |
|---|---:|---:|---:|---|---|
| A – Cấu hình hiện tại | 48.000 | 1.000 req/s | 850 req/s | Đạt | Có headroom N-1 |
| B – Giảm replica và database tier | 39.000 | 820 req/s | 620 req/s | Có thể đạt bình thường, không đạt N-1 ở 700 req/s | Tiết kiệm nhưng rủi ro thiếu capacity khi mất zone |
| C – Tối ưu query và cache, giữ topology dự phòng | 43.500 | 1.080 req/s | 900 req/s | Đạt | Chi phí thấp hơn A và capacity đã kiểm chứng cao hơn |

Phương án B giảm chi phí 18,75% so với A nhưng capacity N-1 thấp hơn peak forecast. Nếu yêu cầu dịch vụ phải tiếp tục phục vụ tải thiết yếu khi mất zone, B chưa đáp ứng điều kiện. Phương án C có chi phí thấp hơn A khoảng 9,4% và kết quả capacity tốt hơn trong ví dụ; tuy nhiên vẫn cần xác minh cấu hình, cache freshness, invalidation và hành vi khi cache lỗi.

### Unit cost

Giả sử trong kỳ, dịch vụ hoàn tất 16 triệu đơn thành công. Nếu dùng chi phí hàng tháng nêu trên:

| Phương án | Chi phí/tháng | Đơn thành công | Chi phí/đơn |
|---|---:|---:|---:|
| A | 48.000 | 16.000.000 | 0,00300 |
| B | 39.000 | 15.200.000 | 0,00257 |
| C | 43.500 | 16.000.000 | 0,00272 |

Phương án B có unit cost thấp hơn trong ví dụ nhưng không đáp ứng N-1 capacity ở tải dự báo. Nếu một sự cố làm giảm tỷ lệ giao dịch thành công, chi phí trên mỗi kết quả thành công có thể tăng và phần tiết kiệm danh nghĩa không còn phản ánh đầy đủ giá trị. Quyết định cần dựa trên điều kiện dịch vụ bắt buộc, không chỉ xếp hạng theo hóa đơn.

## 11. Độ tin cậy của bằng chứng và giới hạn kết luận

Bằng chứng capacity chỉ có giá trị trong phạm vi điều kiện đã thử. Người xem ORR cần biết kết quả nào đã được đo, kết quả nào là mô hình dự báo và điều gì chưa được xác minh.

### Đánh giá chất lượng bằng chứng

Một bộ bằng chứng đáng tin cậy nên:

- Dùng workload đại diện và dữ liệu có kích thước phù hợp.
- Ghi phiên bản phần mềm, cấu hình và giới hạn môi trường.
- Có đủ thời gian để phát hiện vấn đề tích lũy như leak hoặc queue drift.
- Đo cả latency, throughput, error, business outcome và tài nguyên.
- Thử kịch bản N-1 hoặc degraded mode nếu yêu cầu dịch vụ cần.
- Có thể tái lập hoặc giải thích sai khác giữa các lần chạy.
- Lưu raw metrics, dashboard, trace, log và báo cáo.
- Nêu rõ giới hạn của test, ví dụ chưa thử multi-region failover hoặc tải mùa vụ.

### Phân biệt đo lường và dự báo

- **Measured:** trực tiếp quan sát trong thử nghiệm hoặc production.
- **Derived:** tính từ số liệu đo bằng công thức được nêu.
- **Forecast:** dự báo từ xu hướng hoặc kế hoạch kinh doanh.
- **Assumption:** giả định chưa có bằng chứng.
- **Target:** mục tiêu được phê duyệt nhưng chưa chắc đã đạt.
- **Unknown:** chưa có dữ liệu đủ để kết luận.

Không trình bày forecast như measured capacity. Nếu dự báo peak là 700 request/s nhưng chưa có load test tương ứng, cần ghi rõ năng lực đã chứng minh và khoảng cách còn lại.

### Tránh ngoại suy benchmark quá mức

Benchmark một hàm hoặc một database query không đại diện toàn bộ hệ thống. Khi ghép nhiều thành phần, overhead mạng, serialization, transaction, lock, retry và queue có thể làm thay đổi kết quả. Nếu dùng benchmark thành phần để dự báo toàn dịch vụ, cần mô tả mô hình và hiệu chỉnh bằng test tích hợp hoặc dữ liệu production.

## 12. Quy trình đối chiếu năng lực, chi phí và mục tiêu dịch vụ

Có thể tổ chức thành chín bước:

1. **Xác định dịch vụ và kết quả cần bảo vệ.** Chọn luồng nghiệp vụ, người dùng, mức criticality và phạm vi môi trường.
2. **Định nghĩa SLI/SLO và yêu cầu phục hồi.** Ghi latency, success rate, availability, freshness, RTO/RPO và các điều kiện bắt buộc.
3. **Lập workload profile và forecast.** Xác định tải bình thường, peak, burst, tăng trưởng và N-1; ghi nguồn và độ tin cậy.
4. **Thiết kế capacity test.** Chọn request mix, dữ liệu, cấu hình, thời gian và tiêu chí đạt.
5. **Đo sustainable capacity.** Tìm vùng tải duy trì được SLO, điểm bão hòa và bottleneck.
6. **Tính headroom.** So sánh capacity bình thường và degraded/N-1 với forecast; kiểm tra thời gian autoscaling.
7. **Tính TCO và unit cost.** Bao gồm compute, storage, network, license, observability, resilience và vận hành.
8. **So sánh phương án và trade-off.** Đánh giá capacity, SLO, rủi ro, chi phí và khả năng mở rộng trên cùng workload.
9. **Ghi quyết định và trigger review.** Chọn phương án, owner, ngân sách, ngưỡng mở rộng, điều kiện rollback và thời điểm đo lại.

~~~mermaid
flowchart TD
    A["Xác định luồng nghiệp vụ và SLO"] --> B["Lập workload profile và forecast"]
    B --> C["Thiết kế và chạy capacity test"]
    C --> D["Xác định sustainable capacity"]
    D --> E["Tính headroom thường và N-1"]
    E --> F["Tính TCO và unit cost"]
    F --> G["So sánh các phương án"]
    G --> H{"Đáp ứng SLO và rủi ro?"}
    H -->|"Có"| I["Ghi quyết định và đưa vào ORR"]
    H -->|"Không"| J["Tối ưu, tăng capacity hoặc giới hạn tải"]
    J --> C
    I --> K["Theo dõi forecast, cost và trigger mở rộng"]
~~~

### Hồ sơ quyết định cần lưu

Một quyết định capacity nên ghi:

- Phương án được chọn và các phương án đã xem xét.
- Workload và forecast dùng để đánh giá.
- Verified capacity bình thường và N-1.
- SLI/SLO, headroom và các giới hạn đã xác minh.
- Tổng chi phí, đơn vị tiền tệ, kỳ tính và unit cost.
- Rủi ro còn lại và điều kiện chấp nhận.
- Owner dịch vụ, owner capacity và người phê duyệt ngân sách.
- Trigger mở rộng hoặc tối ưu lại.
- Ngày đo lại và liên kết đến báo cáo thử nghiệm.

## 13. Đưa kết quả vào Operational Readiness Review

ORR cần xem xét năng lực cùng với ownership, kiến trúc, phụ thuộc, observability, cảnh báo, runbook và incident response. Một dịch vụ đạt capacity test nhưng không có người theo dõi hoặc không có quy trình mở rộng vẫn chưa sẵn sàng vận hành.

Các câu hỏi cần trả lời:

- SLO có phản ánh trải nghiệm người dùng và quy trình kinh doanh quan trọng không?
- Workload test có đại diện cho request mix và dữ liệu production không?
- Sustainable capacity đã được đo trong khoảng thời gian phù hợp chưa?
- Có xác định bottleneck và điểm bắt đầu vi phạm SLO không?
- Capacity bình thường và N-1 có đáp ứng peak forecast không?
- Headroom có lý do, owner và trigger rà soát không?
- Autoscaling có đủ nhanh và quota có được xác nhận không?
- TCO có bao gồm resilience, network, observability và vận hành không?
- Unit cost có dùng số kết quả nghiệp vụ thành công không?
- Các phương án tiết kiệm có giữ SLO, RTO/RPO và tính toàn vẹn dữ liệu không?
- Dashboard và alert có phát hiện sớm saturation, queue growth và cost anomaly không?
- Runbook có nêu cách giảm tải, rate limit, mở rộng, rollback và xác nhận phục hồi không?

Có thể dùng ba kết quả ORR:

| Trạng thái | Diễn giải |
|---|---|
| **Ready** | Năng lực được kiểm chứng đáp ứng forecast và SLO; headroom phù hợp; chi phí được hiểu rõ và có kế hoạch theo dõi |
| **Ready with actions** | Còn khoảng trống trong giới hạn chấp nhận, có biện pháp bù, owner, thời hạn và người phê duyệt |
| **Not ready** | Chưa chứng minh đủ capacity cho tải thiết yếu, SLO không đạt, N-1 thiếu năng lực bắt buộc hoặc chưa có kế hoạch xử lý bottleneck |

Chi phí cao không tự động làm dịch vụ Not ready, nhưng có thể cần quyết định ngân sách. Chi phí thấp cũng không tự động chứng minh phương án tốt nếu nó đạt được bằng cách bỏ yêu cầu độ tin cậy hoặc tạo rủi ro vượt ngưỡng.

## 14. Duy trì capacity và cost sau khi phát hành

Nhu cầu, giá dịch vụ nền tảng, kiến trúc và workload có thể thay đổi. Capacity plan cần được cập nhật theo dữ liệu production và kế hoạch kinh doanh.

Nên rà soát khi:

- Tải hoặc request mix thay đổi đáng kể.
- p95/p99 latency, error rate hoặc queue age có xu hướng xấu đi.
- Autoscaling thường xuyên chạm giới hạn.
- Database, network, storage hoặc provider gần saturation.
- Unit cost tăng dù số giao dịch thành công không tăng tương ứng.
- Thêm tenant, khu vực hoặc chức năng mới.
- Thay đổi SLO, RTO/RPO hoặc mức criticality.
- Giá, quota hoặc tier của nhà cung cấp thay đổi.
- Sau incident, load test hoặc failover test cho kết quả khác giả định.

### Dashboard capacity và cost

Một dashboard hữu ích nên kết hợp:

- Forecast load và measured throughput.
- Verified capacity và headroom theo từng failure scenario.
- Latency percentile, error rate và business success.
- CPU, memory, database, storage, network và queue saturation.
- Autoscaling events, max replica và quota.
- Tổng chi phí, cost per successful transaction và xu hướng unit cost.
- Cost anomaly và resource idle.
- Trigger mở rộng, owner và ngày review tiếp theo.

Tránh tối ưu theo một metric đơn lẻ. CPU thấp không có nghĩa hệ thống dư capacity nếu database đang bão hòa; cost giảm không có nghĩa hiệu quả hơn nếu success rate giảm; throughput tăng không có nghĩa tốt hơn nếu latency hoặc dữ liệu sai.

## 15. Những sai lầm thường gặp

**Dùng benchmark làm bằng chứng production.** Benchmark không phản ánh request mix, phụ thuộc, dữ liệu và topology thực tế. Cần test tích hợp và ghi rõ giới hạn.

**Chỉ nhìn peak throughput.** Peak ngắn hạn không chứng minh khả năng duy trì SLO. Cần đo sustainable capacity và soak behavior.

**Dùng forecast làm measured capacity.** Dự báo là nhu cầu, không phải năng lực đã chứng minh. Cần so sánh hai đại lượng riêng biệt.

**Bỏ qua N-1 và degraded mode.** Capacity bình thường có thể đủ nhưng không đủ khi mất zone hoặc một phụ thuộc suy giảm.

**Chỉ so sánh hóa đơn tháng.** Tổng chi phí không cho biết hiệu quả trên mỗi giao dịch thành công hoặc chi phí resilience.

**Rightsize dựa trên CPU trung bình.** Bottleneck có thể nằm ở database, lock, queue, network hoặc connection pool. Cần quan sát toàn bộ đường xử lý.

**Cắt giảm tài nguyên dự phòng mà không kiểm thử.** Headroom có thể đang bảo vệ SLO trong burst hoặc failover. Cần đo capacity còn lại sau khi giảm.

**Không tính chi phí dùng chung.** Network egress, logging, license, backup và support có thể bị bỏ ngoài báo cáo khiến so sánh sai.

**Không gắn quyết định với owner và trigger.** Một capacity plan không có người theo dõi và ngưỡng mở rộng sẽ nhanh chóng lỗi thời.

**Không đo lại sau tối ưu.** Thay đổi cache, query, instance type hoặc autoscaling có thể tạo bottleneck mới. Mỗi phương án cần bằng chứng tương ứng.

## Kết luận

Đối chiếu năng lực được kiểm chứng với chi phí và mục tiêu dịch vụ đòi hỏi ba loại thông tin phải dùng chung một bối cảnh: workload đại diện, tiêu chí chất lượng đã xác định và chi phí được phân bổ minh bạch. Sustainable capacity cần được đo bằng load, stress, soak và failover test phù hợp; headroom cần so sánh với forecast trong cả trạng thái bình thường và suy giảm; chi phí cần tính cả năng lực dự phòng, vận hành và đơn vị giá trị hoàn tất.

Quyết định tốt là phương án có bằng chứng đáp ứng SLO và yêu cầu phục hồi, còn đủ headroom cho biến động dự kiến, có unit economics được hiểu rõ và có owner cùng trigger để rà soát lại. Những dữ liệu này giúp ORR đánh giá dịch vụ có thể vận hành bền vững trong production với mức chi phí và rủi ro được chấp nhận hay chưa.

