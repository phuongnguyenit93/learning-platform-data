# Thiết lập baseline và tiêu chí chấp nhận trước khi tối ưu

Một thay đổi được xem là tối ưu khi nó cải thiện một kết quả có thể đo được mà vẫn giữ dịch vụ trong giới hạn chất lượng và tài nguyên đã thống nhất. Nếu không có số liệu trước thay đổi, nhóm kỹ thuật khó biết mức cải thiện đến từ code, dữ liệu, tải, cấu hình hay môi trường. Nếu không có tiêu chí chấp nhận từ đầu, một thay đổi có thể giảm CPU nhưng làm p99 tăng, giữ heap lâu hơn hoặc khiến connection pool thường xuyên cạn.

Trong quản lý **RUNTIME_RESOURCE_MANAGEMENT**, baseline là bộ số liệu tham chiếu mô tả hành vi của dịch vụ dưới một workload và môi trường xác định. Baseline giúp trả lời dịch vụ hiện tiêu thụ bao nhiêu CPU, heap và off-heap, thread, file, socket, connection pool và buffer; các chỉ số thay đổi thế nào theo tải; và giới hạn nào phải được giữ khi tối ưu.

Bài học này trình bày cách xây dựng baseline có thể lặp lại, đặt tiêu chí chấp nhận cho hiệu năng và tài nguyên, so sánh trước/sau tối ưu và lưu bằng chứng để các lần thay đổi sau có thể kiểm chứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt baseline, mục tiêu tối ưu, ngân sách tài nguyên và ngưỡng bảo vệ.
- Chuẩn hóa môi trường, dữ liệu và workload để các lần đo có thể so sánh.
- Chọn chỉ số đại diện cho CPU, heap, off-heap, GC, thread, file, socket, pool và queue.
- Thiết kế lần chạy đo có warm-up, cửa sổ ổn định, lặp lại và kiểm tra chất lượng dữ liệu.
- Viết tiêu chí chấp nhận có điều kiện tải, ngưỡng cải thiện và giới hạn hồi quy.
- Đọc kết quả trước/sau tối ưu, phân biệt thay đổi thật với nhiễu đo.
- Lưu baseline cùng cấu hình, phiên bản và bằng chứng để phục vụ vận hành lâu dài.

## 1. Baseline là gì và dùng để làm gì?

**Baseline** là tập hợp chỉ số và bối cảnh đo được ghi nhận khi dịch vụ chạy trong một điều kiện xác định. Một con số CPU 60% đứng riêng lẻ chưa phải baseline hữu ích. Muốn diễn giải nó, cần biết phiên bản ứng dụng, số instance, giới hạn CPU, loại container, workload, tốc độ đến, cơ cấu công việc, thời gian đo và trạng thái hệ thống.

Một baseline tốt có thể được tái tạo và trả lời được:

1. Dịch vụ đang xử lý loại công việc nào, với tốc độ và mức đồng thời bao nhiêu?
2. Trong điều kiện đó, mỗi đơn vị công việc tiêu thụ bao nhiêu tài nguyên?
3. Độ trễ, tỷ lệ lỗi và backlog có đáp ứng mục tiêu dịch vụ không?
4. Tài nguyên còn dư bao nhiêu trước khi chạm giới hạn hoặc bắt đầu suy giảm?
5. Sau một thay đổi, kết quả nào cải thiện, kết quả nào xấu đi và sai khác có đủ lớn để tin cậy không?

Baseline không phải một con số vĩnh viễn. Nó có thể thay đổi khi workload, dữ liệu, JVM, phần cứng, giới hạn container, phụ thuộc ngoài hoặc mục tiêu dịch vụ thay đổi. Khi bối cảnh thay đổi đáng kể, cần tạo baseline mới và lưu quan hệ với baseline cũ.

### 1.1. Phân biệt bốn loại mốc

Các khái niệm sau thường được dùng cùng nhau nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Baseline | Số liệu quan sát trong điều kiện đã ghi nhận | 180 yêu cầu/giây, p95 140 ms, CPU 1,8 core |
| Mục tiêu (target) | Kết quả muốn đạt được | p95 dưới 120 ms tại 180 yêu cầu/giây |
| Ngân sách (budget) | Phần tài nguyên hoặc độ trễ được phép sử dụng | CPU trung bình không vượt 2,5 core trong bài tải chuẩn |
| Ngưỡng bảo vệ (guardrail) | Giới hạn mà thay đổi không được vi phạm | Không có OOM, timeout tăng, queue tăng liên tục hoặc pool cạn |

Baseline mô tả hiện trạng; target mô tả hướng cải thiện; budget phân bổ giới hạn; guardrail bảo vệ các thuộc tính quan trọng. Không nên dùng một giá trị làm đại diện cho cả bốn vai trò.

### 1.2. Baseline phải gắn với điều kiện

Một bản ghi baseline cần tối thiểu có:

- Tên dịch vụ, môi trường, khu vực và phạm vi instance được đo.
- Commit, phiên bản artifact, cấu hình ứng dụng và phiên bản runtime.
- Loại máy hoặc node, số vCPU, RAM, giới hạn và request của container.
- Cấu hình JVM quan trọng: heap min/max, collector, số processor mà JVM nhìn thấy và tùy chọn runtime liên quan.
- Số replica, số worker, thread pool, connection pool, queue và giới hạn đồng thời.
- Phiên bản và cấu hình của các phụ thuộc chính nếu chúng ảnh hưởng đáng kể đến kết quả.
- Dataset, kích thước dữ liệu và trạng thái cache.
- Workload, tốc độ đến, tỷ trọng loại công việc, concurrency, payload và thời lượng.
- Thời điểm đo, warm-up, cửa sổ lấy mẫu, số lần lặp và điều kiện loại bỏ lần chạy.
- Chỉ số kết quả, đơn vị, nguồn thu thập và ghi chú về sai lệch.

Nếu hai lần chạy khác số replica, CPU limit hoặc tỷ trọng công việc, không thể kết luận mức tiêu thụ giảm là do tối ưu code. Hãy ghi nhận khác biệt và chỉ so sánh trực tiếp khi điều kiện tương đương hoặc đã chuẩn hóa rõ ràng.

## 2. Chọn chỉ số cho baseline tài nguyên runtime

Chỉ số nên phản ánh cả **chi phí xử lý**, **tài nguyên đang giữ**, **mức độ bão hòa** và **chất lượng dịch vụ**. Mỗi chỉ số phải có định nghĩa, đơn vị, phạm vi và cách tổng hợp nhất quán.

### 2.1. CPU

Nên thu thập:

- CPU time hoặc CPU-seconds theo nhóm công việc và trên mỗi đơn vị hoàn tất.
- Mức sử dụng CPU theo instance/container, tính theo phần trăm hoặc số core.
- CPU throttling và thời gian bị giới hạn bởi quota container.
- Run queue hoặc dấu hiệu chờ CPU nếu hệ điều hành và nền tảng cung cấp.
- Thông lượng, độ trễ và lỗi trong cùng cửa sổ đo.

CPU utilization thấp không luôn có nghĩa ứng dụng hiệu quả. Dịch vụ có thể đang chờ DB, bị giới hạn bởi lock, pool hoặc I/O. Ngược lại, CPU cao có thể chấp nhận được nếu throughput đạt mục tiêu, latency nằm trong SLO và còn headroom theo chính sách.

Khi so sánh tối ưu, CPU time trên mỗi đơn vị công việc thường có ý nghĩa hơn phần trăm CPU đơn lẻ. Ví dụ, CPU giảm 20% nhưng throughput cũng giảm 30% thì chi phí CPU trên mỗi công việc có thể đã tăng.

### 2.2. Heap và garbage collection

Với JVM, cần phân biệt:

- Heap đã cấp phát và heap đang sử dụng.
- Heap sau GC (post-GC), nhất là xu hướng sau các chu kỳ thu gom tương đương.
- Tốc độ cấp phát đối tượng (allocation rate).
- Kích thước và xu hướng của tập đối tượng sống (live set).
- Số lần GC, thời gian dừng, tổng thời gian dừng và phân bố pause.
- Tỷ lệ thời gian ứng dụng dành cho GC, nếu có số liệu đáng tin cậy.

Heap used tại một thời điểm phụ thuộc vào pha cấp phát và GC. Khi so sánh baseline, hãy lấy nhiều chu kỳ và đối chiếu heap sau GC cùng workload. Nếu heap sau GC tăng đều qua các chu kỳ hoặc qua thời gian chạy dài, cần điều tra khả năng giữ tham chiếu quá mức hoặc rò rỉ.

Allocation rate có thể giảm sau tối ưu nhưng heap tối đa vẫn phải đủ cho live set, burst và biến động workload. Không lấy tổng byte đã cấp phát trong một khoảng thời gian làm dung lượng heap cần thiết.

### 2.3. Off-heap và bộ nhớ native

Theo dõi các nguồn ngoài heap nếu ứng dụng sử dụng:

- Direct buffer đang dùng, tổng dung lượng direct buffer và số lần cấp phát.
- Native memory theo nhóm nếu có công cụ theo dõi phù hợp.
- Metaspace, code cache và các vùng native của JVM.
- Bộ nhớ resident/working set của tiến trình và container.
- Bộ nhớ container so với memory limit, bao gồm phần không nằm trong Java heap.

Heap còn thấp không đảm bảo container an toàn. Thread stack, direct buffer, metaspace, thư viện native, memory-mapped file và các tiến trình phụ có thể làm tổng bộ nhớ vượt giới hạn container. Vì vậy, baseline phải có cả heap và bộ nhớ ở cấp tiến trình/container.

### 2.4. Thread và tác vụ đồng thời

Ghi nhận:

- Tổng số thread, số thread đang hoạt động và xu hướng theo thời gian.
- Số task đang chạy, task đang chờ và queue depth của executor.
- Thời gian chờ, thời gian chạy và thời gian giữ thread theo loại công việc.
- Thread bị block, trạng thái chờ lock và deadlock nếu có.
- Tỷ lệ từ chối task khi executor hoặc queue đạt giới hạn.

Thread count ổn định nhưng queue tăng liên tục vẫn là dấu hiệu thiếu năng lực xử lý. Thread count tăng không kiểm soát có thể làm tăng stack memory, context switching và áp lực lên scheduler. Cần đo cả số thread lẫn công việc đang chờ.

### 2.5. File, socket và connection pool

Đối với file và socket, theo dõi số descriptor đang mở, mức cao nhất, lỗi mở mới, thời gian sống và số kết nối đang hoạt động. Với network, ghi nhận byte vào/ra, số kết nối, lỗi, retransmission hoặc timeout nếu nền tảng có dữ liệu.

Với connection pool, nên đo:

- Số kết nối đang sử dụng, đang rảnh và tổng số kết nối.
- Số lần mượn kết nối, thời gian chờ lấy kết nối và thời gian giữ kết nối.
- Số lần timeout, từ chối hoặc thất bại khi lấy kết nối.
- Tỷ lệ pool đạt mức tối đa và thời gian ở trạng thái đó.

Một pool có thể chưa cạn nhưng thời gian chờ đã tăng. Do đó, chỉ nhìn số kết nối hiện tại là chưa đủ để đánh giá.

### 2.6. Buffer và queue

Ghi nhận số phần tử, số byte, tuổi phần tử cũ nhất, tốc độ enqueue/dequeue, thời gian chờ và số lần từ chối. Nếu queue tăng trong khi throughput không tăng tương ứng, dịch vụ đang tích lũy công việc. Điều này có thể dẫn tới tăng heap, độ trễ và thời gian phục hồi sau burst.

Queue có giới hạn cần đo cả số lần chạm giới hạn và hành vi khi đầy: block, backpressure, từ chối, drop hay chuyển sang dead-letter queue. Hành vi đó là một phần của tiêu chí chấp nhận.

### 2.7. Chỉ số chất lượng dịch vụ

Không đánh giá tài nguyên tách rời chất lượng. Tối thiểu cần có:

- Tốc độ đến, throughput hoàn tất và tỷ trọng từng nhóm công việc.
- Latency p50, p95, p99 theo endpoint hoặc loại công việc.
- Tỷ lệ lỗi, timeout, retry, từ chối và hủy.
- Queue depth, thời gian chờ queue và tuổi công việc.
- SLO hoặc chỉ số nghiệp vụ liên quan.

Chỉ số tổng hợp toàn service có thể che khuất một endpoint bị suy giảm. Hãy phân nhóm khi các loại công việc có chi phí hoặc SLO khác nhau.

## 3. Chuẩn hóa workload và môi trường đo

So sánh trước/sau chỉ có ý nghĩa khi biết tải đã tạo ra kết quả. Workload phải đại diện cho hành vi thật và được mô tả đủ chi tiết để chạy lại.

### 3.1. Xác định workload chuẩn

Với mỗi nhóm công việc, ghi rõ:

- Đơn vị công việc và ranh giới bắt đầu/kết thúc.
- Tốc độ đến hoặc số worker/client đồng thời.
- Tỷ trọng nhóm trong tổng tải.
- Kích thước đầu vào, đầu ra và phân bố payload.
- Tỷ lệ cache hit/miss hoặc trạng thái cache.
- Tần suất gọi phụ thuộc ngoài và đặc tính phản hồi của chúng.
- Timeout, retry, transaction, batch size và chính sách backpressure.

Hãy dùng cùng một workload chuẩn cho các lần so sánh. Nếu muốn đánh giá khả năng chịu tải, tạo thêm các mức tải nền, tải đỉnh, burst và tải kéo dài. Đừng gộp các kết quả khác điều kiện thành một baseline duy nhất.

### 3.2. Kiểm soát môi trường

Trước khi chạy, xác nhận:

1. Cùng loại máy hoặc node pool, số vCPU, RAM và giới hạn container.
2. Cùng số replica và cùng cấu hình tài nguyên cho mỗi replica.
3. Cùng phiên bản JVM, collector và các tham số runtime quan trọng.
4. Cùng dataset hoặc dataset tương đương về kích thước, phân bố và trạng thái.
5. Cùng trạng thái cache, hoặc chủ động đo riêng cold-cache và warm-cache.
6. Không có batch, backup, deployment hoặc tác vụ nền bất thường cạnh tranh tài nguyên.
7. Các phụ thuộc ngoài có tình trạng ổn định và được quan sát trong cùng thời điểm.
8. Đồng hồ hệ thống và timestamp của các nguồn metric đủ đồng bộ để đối chiếu.

Nếu môi trường dùng chung, ghi nhận các workload khác đang chạy. Nhiễu từ dịch vụ lân cận có thể làm CPU, I/O hoặc network tăng mà không liên quan đến thay đổi đang thử nghiệm.

### 3.3. Phân biệt kiểm thử tải và đo production

**Kiểm thử có kiểm soát** giúp lặp lại workload, cô lập biến số và thử đến giới hạn. Nó phù hợp để so sánh hai phiên bản hoặc xác định capacity.

**Quan sát production** cho biết workload thực tế, phân bố dữ liệu và hành vi phụ thuộc ngoài. Nó hữu ích để kiểm chứng baseline phòng lab có đại diện cho hoạt động thật không.

Hai nguồn bổ sung cho nhau. Không nên lấy một lần chạy benchmark tổng hợp làm đại diện cho mọi điều kiện production; cũng không nên so sánh hai cửa sổ production có traffic mix khác nhau như một phép thử A/B có kiểm soát.

## 4. Thiết kế quy trình đo lặp lại

Một lần chạy đo chuẩn cần có các pha được xác định trước. Mục tiêu là để kết quả phản ánh trạng thái vận hành cần đánh giá, thay vì phản ánh quá trình khởi động hoặc một đợt nhiễu ngẫu nhiên.

### 4.1. Kiểm tra trước khi chạy

Trước mỗi lần đo:

- Xác nhận đúng artifact, commit và cấu hình cần thử.
- Xác nhận workload generator phát đúng tốc độ và tỷ trọng.
- Kiểm tra exporter, profiler và dashboard đang thu thập dữ liệu.
- Kiểm tra log lỗi, health check và các phụ thuộc ngoài.
- Ghi lại trạng thái ban đầu của CPU, heap, native memory, thread, pool và queue.
- Đặt trước điều kiện dừng khi có OOM, lỗi tăng đột biến hoặc giới hạn an toàn bị chạm.

Không bắt đầu bài đo nếu công cụ tạo tải hoặc hệ thống giám sát đang lỗi. Thiếu dữ liệu ở giữa lần chạy khiến kết quả khó sử dụng, ngay cả khi ứng dụng vẫn trả response.

### 4.2. Warm-up

Warm-up cho phép JVM biên dịch JIT, cache được lấp đầy, pool được khởi tạo và đường đi xử lý đạt trạng thái gần với vận hành bình thường. Thời gian warm-up phải dựa trên hành vi quan sát được, không chọn tùy tiện một con số giống nhau cho mọi dịch vụ.

Có thể xem hệ thống đã đủ ấm khi các chỉ số chính như throughput, latency, CPU time trên mỗi công việc và allocation rate không còn xu hướng thay đổi lớn do khởi động. Nếu mục tiêu là đo cold start, hãy thiết kế một bài đo riêng và không loại bỏ pha khởi động.

### 4.3. Cửa sổ đo ổn định

Sau warm-up, chạy workload trong một cửa sổ đủ dài để thu được nhiều mẫu và chu kỳ GC phù hợp. Cửa sổ cần dài hơn dao động ngắn của ứng dụng, đồng thời không quá dài đến mức điều kiện môi trường thay đổi ngoài kiểm soát.

Ghi lại:

- Thời điểm bắt đầu và kết thúc.
- Tốc độ đến và throughput thực tế trong cửa sổ.
- Số mẫu metric và độ phân giải lấy mẫu.
- Số chu kỳ GC quan sát được.
- Các sự kiện bất thường, deployment hoặc biến động phụ thuộc ngoài.

Với batch hoặc tác vụ dài, một cửa sổ có thể phải bao phủ trọn một số lô hoặc phiên xử lý để tránh so sánh hai pha công việc khác nhau.

### 4.4. Lặp lại

Chạy nhiều lần độc lập trong điều kiện tương đương. Thứ tự phiên bản có thể được xen kẽ (A-B-B-A hoặc thứ tự ngẫu nhiên) để giảm ảnh hưởng của thay đổi nhiệt, cache, tải nền hoặc thời gian trong ngày.

Không chọn lần chạy đẹp nhất. Hãy báo cáo số lần chạy, giá trị trung vị hoặc thống kê phù hợp, độ phân tán và mọi lần bị loại cùng lý do. Nếu độ phân tán lớn, tìm nguyên nhân trước khi đưa ra kết luận.

Số lần lặp cần đủ để nhận diện mức biến động của phép đo. Với hệ thống có tải nền không ổn định hoặc metric phân tán rộng, cần nhiều lần lặp hơn và có thể phải dùng cửa sổ dài hơn. Không có một số lần chạy cố định phù hợp cho mọi workload.

## 5. Tính chỉ số chuẩn hóa để so sánh

Giá trị tổng thể cho biết quy mô, còn giá trị trên mỗi đơn vị công việc giúp so sánh hiệu quả khi throughput khác nhau. Chỉ chuẩn hóa các đại lượng có ranh giới và đơn vị tương thích.

### 5.1. CPU trên mỗi đơn vị công việc

Nếu một cửa sổ có tổng CPU time là C CPU-seconds và hoàn tất N đơn vị công việc, chi phí CPU trung bình là:

**CPU time/work = C / N**

Ví dụ, trong 10 phút, service dùng 900 CPU-seconds và hoàn tất 150.000 yêu cầu:

900 / 150.000 = **0,006 CPU-second**, tức **6 ms CPU trên mỗi yêu cầu**.

Khi so sánh, phải dùng cùng cách tính CPU time, cùng nhóm công việc và chỉ tính số đơn vị hoàn tất trong phạm vi tương ứng. Nếu có retry, nên báo cáo cả chi phí trên mỗi công việc logic và trên mỗi lượt thực thi.

### 5.2. Bộ nhớ và allocation

Với heap, ghi nhận ít nhất:

- Heap sau GC trong trạng thái ổn định.
- Mức cao nhất trong cửa sổ đo.
- Allocation bytes trên mỗi đơn vị công việc.
- Live set và xu hướng sau nhiều chu kỳ GC.

Allocation trên mỗi đơn vị:

**Allocation/work = tổng byte cấp phát / số đơn vị công việc**

Với off-heap và bộ nhớ container, ghi nhận mức nền, mức đỉnh và xu hướng theo concurrency. Có thể chuẩn hóa bộ nhớ tăng thêm theo số công việc đồng thời hoặc theo payload, nhưng phải nêu rõ công thức và ranh giới.

### 5.3. Độ đồng thời và thời gian giữ tài nguyên

Định luật Little, L = λ × W, giúp liên hệ số lượng tài nguyên đang bị giữ trung bình với tốc độ sử dụng và thời gian giữ. Ví dụ, 40 lần mượn kết nối mỗi giây, thời gian giữ trung bình 50 ms cho mức sử dụng trung bình khoảng 2 kết nối.

Để đánh giá pool, ngoài mức trung bình cần đo p95/p99 thời gian giữ, số kết nối đồng thời cao nhất, thời gian chờ và số lần chạm max pool. Giá trị trung bình không phải cấu hình pool size.

### 5.4. Thay đổi phần trăm

Với chỉ số mà giá trị thấp hơn là tốt hơn, mức thay đổi tương đối có thể tính:

**Thay đổi (%) = (Sau − Trước) / Trước × 100%**

Ví dụ, CPU time mỗi yêu cầu giảm từ 8 ms xuống 6 ms:

(6 − 8) / 8 × 100% = **−25%**.

Dấu âm thể hiện mức giảm. Với chỉ số mà cao hơn là tốt hơn, chẳng hạn throughput ở cùng mức tài nguyên và cùng điều kiện chất lượng, cần định nghĩa rõ chiều cải thiện. Không dùng cùng một cách diễn giải cho mọi metric.

## 6. Thiết lập tiêu chí chấp nhận

Tiêu chí chấp nhận nên được viết trước khi chạy phép đo. Một tiêu chí tốt nêu rõ điều kiện workload, chỉ số, ngưỡng, cửa sổ đánh giá, số lần lặp và điều kiện hồi quy. Câu “nhanh hơn và ít tốn tài nguyên hơn” không đủ để quyết định.

### 6.1. Ba lớp tiêu chí

Nên kết hợp ba lớp:

**Điều kiện chất lượng dịch vụ**

- Throughput tối thiểu phải duy trì tại tốc độ đến đã định.
- p95/p99 phải nằm trong SLO hoặc ngưỡng được chấp thuận.
- Tỷ lệ lỗi, timeout, retry và từ chối không vượt giới hạn.
- Queue không tăng liên tục và có thể trở về mức nền sau burst.

**Điều kiện ngân sách tài nguyên**

- CPU time trên mỗi đơn vị hoặc CPU cores không vượt ngân sách.
- Heap sau GC, live set và bộ nhớ container còn trong headroom.
- GC pause và thời gian dành cho GC không vượt ngưỡng.
- Off-heap/native memory, thread, file descriptor, socket và pool không tiến gần giới hạn ngoài chính sách.
- Không có xu hướng tích lũy tài nguyên theo thời gian.

**Điều kiện cải thiện**

- Chỉ số mục tiêu cải thiện ít nhất mức tối thiểu đã thống nhất.
- Mức cải thiện lớn hơn nhiễu đo thông thường.
- Các chỉ số bảo vệ không suy giảm quá giới hạn cho phép.
- Kết quả lặp lại được ở các lần chạy độc lập và workload đại diện.

### 6.2. Viết tiêu chí có thể kiểm chứng

Ví dụ về một tiêu chí đầy đủ:

> Với workload chuẩn gồm 70% tra cứu và 30% ghi, tốc độ đến 180 yêu cầu/giây, payload và cấu hình container đã khóa theo hồ sơ benchmark, thay đổi phải giảm ít nhất 15% CPU time trên mỗi yêu cầu hoàn tất so với baseline. Trong các lần chạy hợp lệ, throughput không thấp hơn 180 yêu cầu/giây; p95 và p99 không vượt SLO; tỷ lệ lỗi không tăng quá 0,1 điểm phần trăm; heap sau GC và bộ nhớ container không tăng quá ngân sách; không có OOM, timeout pool hoặc queue tăng liên tục.

Các con số trong ví dụ chỉ minh họa cách viết. Mức giảm 15%, tốc độ 180 yêu cầu/giây và biên lỗi phải được thay bằng mục tiêu thực tế của dịch vụ.

Một bảng tiêu chí có thể dùng:

| Nhóm | Chỉ số | Điều kiện đánh giá | Tiêu chí chấp nhận |
|---|---|---|---|
| Workload | Arrival rate và mix | Cửa sổ đo chuẩn | Đạt tốc độ và tỷ trọng đã định |
| Throughput | Công việc hoàn tất/giây | Cùng phạm vi với arrival rate | Không thấp hơn mức yêu cầu |
| Latency | p95, p99 theo nhóm | Trong cửa sổ ổn định | Nằm trong SLO |
| CPU | CPU time/work hoặc core | Cùng loại công việc | Đạt mức cải thiện tối thiểu |
| Heap | Post-GC live set, heap peak | Qua nhiều chu kỳ GC | Trong ngân sách và không có xu hướng tăng |
| Native/container | RSS, working set, direct memory | Cùng memory limit | Có headroom theo chính sách |
| GC | Pause và tổng thời gian GC | Cùng collector và workload | Không vượt guardrail |
| Thread/pool | Queue wait, pool wait, concurrency | Cùng giới hạn pool/worker | Không có cạn pool hoặc backlog kéo dài |
| Ổn định | OOM, leak, queue growth, lỗi | Tải kéo dài | Không xuất hiện sự cố hoặc xu hướng tích lũy |

### 6.3. Đặt ngưỡng theo mục tiêu dịch vụ

Không có ngưỡng CPU, heap hay GC chung đúng cho mọi ứng dụng. Mức chấp nhận phụ thuộc vào SLO, khả năng mở rộng, đặc tính workload, giới hạn nền tảng và thời gian phục hồi.

Ví dụ, CPU 85% có thể chấp nhận trong một tác vụ batch chạy theo lịch nếu hoàn thành trước deadline, không ảnh hưởng workload tương tác và có headroom ở các thời điểm cần thiết. Cùng mức CPU đó có thể không phù hợp với API có burst khó dự báo và yêu cầu latency nghiêm ngặt.

Với bộ nhớ, không chỉ đặt ngưỡng phần trăm heap. Cần xét live set, allocation rate, thời gian GC, memory limit container và phần native. Với pool, cần xét thời gian chờ và khả năng chịu burst, không chỉ số lượng kết nối tối đa.

### 6.4. Phân biệt ngưỡng cảnh báo và ngưỡng dừng

**Ngưỡng cảnh báo** báo hiệu tài nguyên đang tiến gần ngân sách hoặc một chỉ số bắt đầu lệch. Nó cho phép điều tra trước khi ảnh hưởng người dùng.

**Ngưỡng dừng** là điều kiện phải dừng bài thử hoặc rollback vì rủi ro vận hành, ví dụ OOM, lỗi tăng vượt giới hạn, pool timeout diện rộng, queue tăng không kiểm soát hoặc latency vi phạm nghiêm trọng.

Hai ngưỡng cần được định nghĩa theo cùng cửa sổ thời gian và có hành động cụ thể. Một cảnh báo dựa trên một mẫu CPU tăng đột biến có thể gây nhiễu; ngược lại, chờ quá lâu khi memory tiến sát limit có thể khiến tiến trình bị kill trước khi người vận hành phản ứng.

## 7. Ví dụ: so sánh baseline trước và sau tối ưu

Giả sử nhóm kỹ thuật tối ưu đường xử lý JSON của một API. Workload chuẩn có 100 yêu cầu/giây, cùng payload và cùng cấu hình container. Sau warm-up, mỗi phiên chạy có cửa sổ đo 10 phút và được lặp lại nhiều lần.

| Chỉ số | Trước tối ưu | Sau tối ưu | Diễn giải |
|---|---:|---:|---|
| Throughput hoàn tất | 100 yêu cầu/giây | 100 yêu cầu/giây | Tải được duy trì tương đương |
| CPU time mỗi yêu cầu | 8 ms | 6 ms | Giảm 25% |
| p95 latency | 120 ms | 112 ms | Cải thiện |
| p99 latency | 260 ms | 255 ms | Cải thiện nhẹ |
| Allocation mỗi yêu cầu | 42 KB | 30 KB | Giảm khoảng 28,6% |
| Heap sau GC | 620 MB | 610 MB | Gần tương đương |
| Container working set | 1,1 GB | 1,08 GB | Không tăng |
| Tỷ lệ lỗi | 0,02% | 0,02% | Không đổi |

Các số liệu trên là ví dụ giả định. Nếu các lần chạy độc lập cho kết quả ổn định và sai khác lớn hơn nhiễu đo, có thể kết luận thay đổi cải thiện CPU và allocation trong workload đã thử, đồng thời giữ các chỉ số bảo vệ.

Giả sử một thử nghiệm khác cho CPU time giảm từ 8 ms xuống 5 ms nhưng p99 tăng từ 260 ms lên 420 ms, timeout pool tăng và queue wait kéo dài. Không nên chấp nhận chỉ dựa vào mức giảm CPU. Có thể tối ưu đã làm tăng thời gian giữ kết nối, tạo tranh chấp hoặc chuyển chi phí sang một tài nguyên khác.

### 7.1. Đọc kết quả trong bối cảnh

Khi kết quả khác baseline, hãy lần lượt kiểm tra:

1. Arrival rate và workload mix có thực sự tương đương không?
2. Throughput hoàn tất có bằng hoặc gần tốc độ đến trong trạng thái ổn định không?
3. Latency thay đổi ở nhóm công việc nào và ở phân vị nào?
4. CPU time/work thay đổi hay chỉ CPU utilization thay đổi?
5. Heap sau GC, allocation rate và live set thay đổi ra sao?
6. Có tài nguyên khác trở thành nút thắt: native memory, thread, pool, socket, I/O hay queue?
7. Kết quả có lặp lại được qua các lần chạy không?

Nếu CPU giảm nhưng throughput cũng giảm, hãy tính lại CPU time trên mỗi đơn vị hoàn tất. Nếu heap giảm nhưng container memory tăng, kiểm tra off-heap, thread stack và native allocation. Nếu latency tăng nhưng CPU thấp, điều tra thời gian chờ phụ thuộc ngoài hoặc pool.

## 8. Phân biệt cải thiện thật với nhiễu đo

Mọi phép đo đều có biến động. Nhiệt độ CPU, tác vụ nền, JIT, GC, cache, network, DB và bộ tạo tải đều có thể làm kết quả thay đổi.

### 8.1. Dùng phân bố thay vì một mẫu

Với mỗi lần chạy, lưu các mẫu theo thời gian và thống kê phù hợp: trung vị, p95/p99, min/max khi có ý nghĩa, độ lệch hoặc khoảng biến động giữa các lần chạy. Không gộp tất cả mẫu của nhiều phiên nếu cách gộp làm mất khác biệt giữa phiên hoặc giữa giai đoạn.

Với latency, cần giữ histogram hoặc dữ liệu phân vị được tổng hợp đúng cách. Không lấy trung bình các giá trị p95 của từng instance rồi xem đó là p95 toàn service. Nên dùng histogram có bucket tương thích hoặc dữ liệu thô phù hợp để tổng hợp phân vị.

### 8.2. Đặt mức cải thiện lớn hơn nhiễu

Nếu CPU time/work dao động khoảng 3% giữa các lần chạy, mức giảm 1% chưa đủ để kết luận tối ưu. Cần tăng số lần lặp, kiểm soát môi trường tốt hơn hoặc chọn chỉ số ít nhiễu hơn.

Có thể đặt ngưỡng cải thiện tối thiểu dựa trên độ biến động đã quan sát của baseline. Với phép đo quan trọng, nhóm có thể dùng khoảng tin cậy hoặc kiểm định thống kê phù hợp. Không cần dùng thống kê phức tạp cho mọi chỉ số, nhưng phải thể hiện được mức độ không chắc chắn của kết quả.

### 8.3. Không loại bỏ lần chạy bất lợi tùy tiện

Chỉ loại một lần chạy khi có nguyên nhân hợp lệ đã định trước hoặc được ghi lại rõ ràng, ví dụ workload generator mất kết nối, node bị thay thế, metric bị thiếu hoặc có tác vụ ngoài kế hoạch chiếm CPU. Nếu một lần chạy cho thấy OOM, timeout hoặc queue tăng do chính thay đổi đang thử nghiệm, đó là bằng chứng cần giữ lại, không phải outlier để xóa.

### 8.4. So sánh theo cặp khi có thể

Nếu môi trường thay đổi theo thời gian, chạy baseline và candidate gần nhau, luân phiên thứ tự và dùng cùng dataset. Cách này giảm ảnh hưởng của thời điểm trong ngày, cache và tải nền. Nếu chạy trên hai nhóm instance song song, xác nhận hai nhóm tương đương về node, quota, phiên bản phụ thuộc và traffic.

## 9. Baseline cho tải kéo dài và khả năng ổn định

Một lần chạy ngắn có thể bỏ qua rò rỉ, tích lũy queue hoặc tăng trưởng tài nguyên theo thời gian. Với dịch vụ chạy lâu, cần có bài đo soak test hoặc quan sát production đủ dài để kiểm tra xu hướng.

Trong tải kéo dài, theo dõi:

- Heap sau GC và live set qua nhiều chu kỳ.
- Direct/native memory và container working set.
- Số thread, file descriptor và socket đang mở.
- Connection pool lease, thời gian giữ và timeout.
- Queue depth, tuổi phần tử cũ nhất và thời gian xả backlog.
- GC pause, throughput và latency theo các cửa sổ thời gian.

Một hệ thống ổn định có thể dao động quanh một mức nền. Điều cần chú ý là xu hướng tăng kéo dài mà không trở về mức cũ sau khi workload giảm. Khi kết thúc burst, ghi lại thời gian phục hồi: queue có về mức nền không, pool có trả kết nối không, heap sau GC có ổn định không và latency có trở lại SLO không.

Đối với leak, không chỉ dựa vào việc heap tăng trong một cửa sổ. Cần so sánh live set sau các chu kỳ GC tương đương và điều tra đối tượng được giữ. Với native leak, heap có thể ổn định trong khi RSS hoặc container memory tăng; cần thêm số liệu native phù hợp.

## 10. Quy trình thiết lập và duy trì baseline

Có thể áp dụng quy trình sau cho mỗi dịch vụ hoặc nhóm workload:

**1. Xác định quyết định cần hỗ trợ.** Làm rõ baseline sẽ dùng để tối ưu CPU, giảm heap, tăng throughput, bảo vệ p99 hay lập capacity. Chọn chỉ số chính và guardrail tương ứng.

**2. Chốt đơn vị công việc và workload.** Dùng định nghĩa nhất quán về công việc logic, lượt thử, trạng thái hoàn tất, tốc độ đến, mix, payload và concurrency.

**3. Khóa bối cảnh đo.** Ghi phiên bản ứng dụng, runtime, cấu hình JVM, node/container, replica, pool, dataset và trạng thái phụ thuộc ngoài.

**4. Chọn bộ chỉ số.** Bao phủ chất lượng dịch vụ và các tài nguyên có liên quan. Mỗi metric phải có đơn vị, phạm vi, nguồn và cách tổng hợp.

**5. Viết tiêu chí trước khi chạy.** Đặt target, budget, guardrail, ngưỡng cải thiện tối thiểu, cửa sổ đo và điều kiện dừng.

**6. Chạy và kiểm tra chất lượng dữ liệu.** Warm-up, đo ổn định, lặp lại; xác nhận tải thực tế, metric đầy đủ và không có sự kiện ngoài kế hoạch.

**7. Tính chỉ số chuẩn hóa.** Tính CPU/work, allocation/work, throughput, latency phân vị, mức sử dụng tài nguyên và xu hướng tích lũy.

**8. Đánh giá trước/sau.** Kiểm tra workload tương đương, độ biến động, mức cải thiện và mọi guardrail. Phân tích tài nguyên có thể đã trở thành nút thắt mới.

**9. Lưu hồ sơ baseline.** Lưu cấu hình, script workload, phiên bản, kết quả từng lần chạy, thống kê tổng hợp, dashboard và quyết định chấp nhận.

**10. Cập nhật khi bối cảnh đổi.** Tạo baseline mới khi thay đổi phần cứng, runtime, kiến trúc, workload mix hoặc SLO làm mất tính so sánh của baseline cũ.

## 11. Mẫu hồ sơ baseline và kết quả tối ưu

Một hồ sơ ngắn gọn có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Dịch vụ/phạm vi | Tên service, endpoint hoặc nhóm tác vụ, môi trường |
| Mục tiêu đo | Câu hỏi kỹ thuật và quyết định cần hỗ trợ |
| Phiên bản | Commit, artifact, JVM và cấu hình |
| Hạ tầng | Node type, vCPU, RAM, CPU/memory limit, replica |
| Workload | Đơn vị, tốc độ, mix, concurrency, payload, dataset |
| Quy trình | Warm-up, cửa sổ đo, số lần lặp, điều kiện dừng |
| Baseline | Throughput, latency, lỗi, CPU, heap, native, GC, thread, pool, queue |
| Tiêu chí | Target, budget, guardrail, mức cải thiện tối thiểu |
| Kết quả candidate | Cùng bộ chỉ số và điều kiện như baseline |
| Đánh giá | PASS/FAIL, sai khác, độ biến động, giới hạn và rủi ro |
| Bằng chứng | Dashboard, log, profiler, script và thời điểm chạy |

Ví dụ định dạng kết luận:

> **PASS trong workload đã định nghĩa:** CPU time trên mỗi yêu cầu giảm 18%, vượt mục tiêu 12%; throughput giữ nguyên; p95 và p99 nằm trong SLO; heap sau GC, native memory và tỷ lệ lỗi nằm trong guardrail. Kết quả được lặp lại trong ba phiên hợp lệ. Phạm vi kết luận chỉ áp dụng cho workload và cấu hình đã ghi trong hồ sơ.

Nếu một guardrail bị vi phạm, kết quả phải là FAIL hoặc cần điều tra bổ sung theo quy tắc đã thống nhất. Không đổi tiêu chí sau khi nhìn thấy kết quả chỉ để hợp thức hóa thay đổi.

## 12. Những sai lầm thường gặp

- **Ghi mỗi CPU và RAM:** bỏ qua latency, throughput, GC, native memory, pool và queue.
- **Không ghi workload:** so sánh hai lần chạy có tốc độ hoặc cơ cấu công việc khác nhau.
- **Dùng phần trăm CPU làm chỉ số hiệu quả duy nhất:** bỏ qua throughput và CPU time trên mỗi đơn vị.
- **Đo quá sớm sau khi khởi động:** JIT, cache và pool chưa ổn định.
- **Chọn một lần chạy tốt nhất:** che khuất biến động và làm kết luận thiếu tin cậy.
- **Dùng heap used tức thời:** nhầm pha cấp phát với live set sau GC.
- **Bỏ qua container memory:** heap thấp nhưng native memory hoặc thread stack làm container vượt limit.
- **Chỉ đặt ngưỡng trung bình:** p99, burst hoặc thời gian chờ pool có thể suy giảm mạnh.
- **Không kiểm tra tải kéo dài:** bỏ sót leak, queue tích lũy và tài nguyên không được thu hồi.
- **Không lưu cấu hình và script:** baseline không thể tái tạo sau vài tuần hoặc vài tháng.
- **Đổi tiêu chí sau khi chạy:** tạo ra kết luận thiên lệch và khó kiểm toán.

## 13. Checklist trước khi chấp nhận một tối ưu

- [ ] Baseline có phiên bản ứng dụng, cấu hình runtime và hạ tầng rõ ràng.
- [ ] Đơn vị công việc, workload mix, tốc độ đến, concurrency và payload đã được ghi.
- [ ] Môi trường và dataset tương đương giữa baseline và candidate.
- [ ] Có warm-up và cửa sổ đo ổn định phù hợp.
- [ ] Có đủ lần chạy lặp và ghi nhận độ biến động.
- [ ] Throughput, latency phân vị, lỗi và retry được đo cùng chỉ số tài nguyên.
- [ ] CPU được đánh giá theo cả mức tổng thể và chi phí trên mỗi đơn vị.
- [ ] Heap sau GC, allocation, live set, native memory và container memory được xem xét.
- [ ] Thread, file, socket, connection pool, buffer và queue liên quan được theo dõi.
- [ ] Target, budget, guardrail và ngưỡng dừng được thống nhất trước phép đo.
- [ ] Mức cải thiện lớn hơn nhiễu đo và lặp lại được.
- [ ] Không có hồi quy vượt giới hạn ở latency, lỗi, memory, pool hoặc khả năng phục hồi.
- [ ] Hồ sơ, script, dashboard và kết quả từng lần chạy được lưu để tái sử dụng.

Baseline và tiêu chí chấp nhận tạo ra một điểm tham chiếu chung cho nhóm phát triển và vận hành. Khi workload, môi trường và cách đo được kiểm soát, nhóm có thể xác định thay đổi nào thực sự giảm chi phí runtime, thay đổi nào chỉ chuyển áp lực sang tài nguyên khác, và khi nào một cải thiện đủ an toàn để đưa vào vận hành.
