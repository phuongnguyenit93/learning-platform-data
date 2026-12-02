# Đo chuẩn: chọn tải, dữ liệu, thời gian làm nóng và trạng thái cache

Một kết quả benchmark chỉ có ý nghĩa khi nó phản ánh đúng điều kiện mà hệ thống cần phục vụ. Cùng một chương trình có thể đạt thông lượng rất cao với dữ liệu nhỏ nằm hoàn toàn trong RAM, nhưng chậm hơn nhiều khi working set lớn hơn cache, dữ liệu có phân bố lệch hoặc nhiều client gửi request đồng thời. Một bài đo quá ngắn có thể chỉ đo thời gian khởi động; một bài đo quá dài nhưng không kiểm soát trạng thái cache có thể trộn nhiều điều kiện khác nhau vào cùng một con số.

**Đo chuẩn** (*benchmarking*) là quá trình chạy một workload có kiểm soát, thu thập số liệu và so sánh kết quả để trả lời một câu hỏi hiệu năng cụ thể. Trước khi chạy, cần xác định tải đại diện, dữ liệu phù hợp, thời gian làm nóng và trạng thái cache. Các lựa chọn này quyết định hệ thống đang được đo trong trạng thái nào và kết quả có thể áp dụng cho tình huống thực tế đến đâu.

Bài học thuộc chương **Hiệu năng** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối CPU, bộ nhớ, cache, hệ điều hành, lưu trữ và mạng để xây dựng một quy trình benchmark có thể lặp lại. Người học sẽ biết cách tách thời gian khởi động khỏi thời gian đo, mô tả tải bằng mô hình phù hợp, chuẩn bị dữ liệu thực tế và diễn giải kết quả cùng độ trễ, throughput và tài nguyên.

Sau bài này, bạn có thể:

- Xác định câu hỏi và chỉ số cần đo trước khi chạy benchmark.
- Chọn workload đại diện theo loại request, tốc độ đến, concurrency và phân bố thao tác.
- Phân biệt open-loop và closed-loop load generation.
- Chuẩn bị dữ liệu có kích thước, phân bố và working set phù hợp.
- Giải thích warm-up, steady state và cold-start measurement.
- Phân biệt trạng thái cold cache, warm cache và mixed cache.
- Chọn thời lượng chạy, số lần lặp và cách tổng hợp kết quả.
- Nhận diện coordinated omission, benchmark quá ngắn và các nguồn nhiễu.
- Ghi lại môi trường, cấu hình và công cụ để kết quả có thể tái lập.
- Thiết kế một benchmark có kiểm soát và đánh giá kết quả một cách thận trọng.

## 1. Benchmark đo điều gì?

Benchmark là một phép thử có mục tiêu. Nó có thể đo một hàm, một dịch vụ, một hệ thống lưu trữ, một kết nối mạng hoặc toàn bộ ứng dụng. Phạm vi đo càng rõ, kết quả càng dễ diễn giải.

### 1.1. Microbenchmark và end-to-end benchmark

- **Microbenchmark** đo một thao tác nhỏ, ví dụ thời gian một phép hash, một lần cấp phát bộ nhớ hoặc một system call. Nó giúp so sánh các cách triển khai trong điều kiện hẹp.
- **Component benchmark** đo một thành phần như database, cache server, filesystem hoặc network stack.
- **End-to-end benchmark** đo luồng công việc từ client qua các thành phần tới kết quả cuối cùng, bao gồm network, queue, application, storage và các dependency.

Microbenchmark hữu ích để tìm chi phí cục bộ, nhưng không tự dự đoán hiệu năng của toàn ứng dụng. Một thao tác nhanh hơn 20% có thể không tạo khác biệt nếu nó chỉ chiếm 1% thời gian request.

### 1.2. Benchmark khác monitoring

Monitoring quan sát hệ thống đang chạy trong môi trường thực tế. Benchmark tạo hoặc phát lại một tải được kiểm soát để đo hành vi trong điều kiện xác định.

Hai hoạt động bổ trợ nhau:

- Monitoring giúp tìm workload, giờ cao điểm, phân bố request và giới hạn thật.
- Benchmark kiểm tra giả thuyết và so sánh cấu hình trong điều kiện lặp lại được.
- Production telemetry giúp xác nhận kết quả benchmark có phản ánh hệ thống thực hay không.

### 1.3. Bắt đầu bằng một câu hỏi đo cụ thể

Một câu hỏi tốt mô tả hệ thống, tải, chỉ số và điều kiện:

- “Với 70% lượt đọc, 25% lượt ghi và 5% truy vấn tìm kiếm, dịch vụ đạt throughput nào khi p99 dưới 100 ms?”
- “Khi working set tăng từ 2 GB lên 20 GB, tỷ lệ cache hit và thời gian truy vấn thay đổi ra sao?”
- “Một phiên bản mới có giảm CPU time trên mỗi request mà vẫn giữ p95 và error rate trong giới hạn không?”

Câu hỏi “máy chạy nhanh hơn bao nhiêu?” quá mơ hồ nếu chưa xác định workload và thước đo.

## 2. Chọn chỉ số trước khi chọn tải

Không có một chỉ số đơn lẻ đại diện cho mọi khía cạnh hiệu năng. Chọn chỉ số theo mục tiêu của hệ thống.

### 2.1. Latency

**Latency** là thời gian một đơn vị công việc đi từ điểm bắt đầu được xác định tới khi hoàn tất. Với request/response, latency thường được đo từ lúc client phát request tới lúc nhận response hoàn chỉnh.

Nên báo cáo phân bố latency thay vì chỉ một giá trị trung bình:

- p50: 50% request hoàn tất trong thời gian này hoặc nhanh hơn.
- p90/p95: phản ánh phần lớn request nhưng vẫn nhìn thấy đuôi chậm.
- p99/p99.9: thể hiện tail latency, nhạy với queueing, pause và contention.
- Maximum: hữu ích để tìm sự kiện cực đoan nhưng rất nhạy với outlier và số mẫu.

Trung bình có thể che giấu một nhóm nhỏ request rất chậm. Ví dụ p50 là 8 ms nhưng p99 là 800 ms; trải nghiệm người dùng có thể vẫn kém dù average thấp.

### 2.2. Throughput

**Throughput** là số đơn vị công việc hoàn tất trong một đơn vị thời gian, ví dụ request/s, transaction/s, record/s hoặc MB/s. Phải phân biệt offered load (tốc độ gửi vào) với achieved throughput (tốc độ hoàn tất).

Khi hệ thống quá tải, offered load có thể tiếp tục tăng nhưng achieved throughput không tăng tương ứng; queue và latency tăng, error rate có thể tăng.

### 2.3. Tài nguyên và hiệu quả

Các chỉ số tài nguyên giúp giải thích nguyên nhân:

| Nhóm | Chỉ số ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| CPU | CPU utilization, cycles, instructions, IPC | CPU có phải nút thắt? |
| Memory | RSS, heap, allocation rate, page faults | Working set có vượt RAM? |
| Cache | Hit rate, miss rate, eviction | Dữ liệu có được tái sử dụng hiệu quả? |
| Storage | IOPS, bandwidth, queue depth, I/O latency | Thiết bị hoặc queue I/O có bão hòa? |
| Network | Throughput, RTT, retransmission, packet loss | Đường truyền có giới hạn hoặc mất gói? |
| Runtime | GC pause, thread count, context switches | Runtime hoặc scheduler có gây pause? |
| Service | Error rate, timeout, queue age | Hệ thống có đang từ chối hoặc trì hoãn công việc? |

Một metric cần có đơn vị, phạm vi và khoảng thời gian đo. Ví dụ CPU 80% trên một core khác với CPU 80% trên toàn máy 32 core.

### 2.4. Đặt SLO và tiêu chí thành công

Trước khi chạy, định nghĩa giới hạn cần đạt:

- Throughput tối thiểu.
- p95/p99 latency tối đa.
- Error rate tối đa.
- CPU và memory không vượt ngân sách.
- Thời gian hoàn tất batch hoặc job không vượt deadline.

Nếu benchmark không có tiêu chí thành công, rất dễ chọn cấu hình có throughput cao nhất dù latency hoặc lỗi không thể chấp nhận.

## 3. Chọn workload đại diện

Workload là mô tả công việc hệ thống phải thực hiện. Một workload tốt tái hiện không chỉ tổng số request mà còn cả loại thao tác, kích thước dữ liệu, thứ tự, tốc độ đến và mức độ đồng thời.

### 3.1. Phân bố loại thao tác

Ví dụ một API có workload:

| Loại request | Tỷ lệ giả định | Đặc điểm |
| --- | ---: | --- |
| Đọc theo ID | 70% | Payload nhỏ, thường truy cập dữ liệu đã có |
| Cập nhật record | 20% | Có ghi storage và cập nhật index |
| Tìm kiếm | 8% | Có thể quét hoặc truy vấn index |
| Tạo mới | 2% | Cấp ID, validate và ghi metadata |

Nếu benchmark chỉ dùng thao tác đọc, nó có thể bỏ qua lock, write amplification, WAL, replication và cache invalidation. Tỷ lệ thao tác cần lấy từ telemetry hoặc yêu cầu nghiệp vụ; con số giả định phải được ghi rõ.

### 3.2. Kích thước request và response

Không nên chỉ dùng payload có cùng kích thước nếu production có phân bố khác. Cần mô tả:

- Payload nhỏ, trung bình và lớn.
- Phân vị kích thước như p50/p95/p99.
- Tỷ lệ request không có body, có body nhỏ hoặc chứa file/blob.
- Mức độ nén được của dữ liệu.
- Kích thước response và số phần tử trả về.

Payload lớn ảnh hưởng copy, allocation, serialization, network segmentation và memory bandwidth. Payload dễ nén có thể làm benchmark nén khác xa payload ngẫu nhiên khó nén.

### 3.3. Read/write mix và locality

Tỷ lệ đọc/ghi ảnh hưởng cache, storage và lock. Cũng cần xác định truy cập có locality hay không:

- **Uniform:** các key có xác suất truy cập gần như nhau.
- **Zipfian/skewed:** một số key nóng được truy cập thường xuyên hơn.
- **Sequential:** truy cập theo thứ tự gần liên tục.
- **Random:** vị trí truy cập phân tán.
- **Temporal locality:** dữ liệu vừa truy cập có khả năng được truy cập lại.

Hai workload có cùng 80% read và 20% write vẫn có thể tạo tải rất khác nếu một workload tập trung vào một nhóm key nóng còn workload kia truy cập ngẫu nhiên trên toàn bộ dữ liệu.

### 3.4. Concurrency và tốc độ request đến

Ghi rõ số client, số thread, số kết nối và tốc độ request đến. “100 client” không nhất thiết tương đương 1.000 request/s: mỗi client có thể gửi tuần tự, chờ response hoặc phát request song song.

Nên mô tả cả:

- Concurrency mục tiêu.
- Offered arrival rate (request/s).
- Think time giữa các thao tác.
- Số kết nối và cách tái sử dụng kết nối.
- Mức burst và thời gian nghỉ giữa các burst.

### 3.5. Workload theo vết thực tế

Trace replay có thể tái tạo thứ tự và khoảng cách thời gian giữa các thao tác từ hệ thống thật. Khi dùng trace, cần loại bỏ thông tin nhạy cảm, thay định danh, kiểm soát kích thước và bảo đảm dữ liệu được phép sử dụng.

Trace cũng có giới hạn: nó phản ánh một giai đoạn và môi trường cụ thể; replay nguyên trạng có thể không tái hiện đúng hành vi client khi latency hoặc lỗi thay đổi.

## 4. Mô hình tạo tải: closed-loop và open-loop

Cách load generator tạo request có ảnh hưởng lớn tới kết quả. Hai mô hình phổ biến là closed-loop và open-loop.

### 4.1. Closed-loop load

Trong mô hình **closed-loop**, mỗi client gửi một request rồi chờ response trước khi gửi request tiếp theo. Nếu có N client, số request đang chờ thường bị giới hạn bởi N.

```text
Client 1: gửi A -> chờ response -> gửi B -> chờ
Client 2: gửi C -> chờ response -> gửi D -> chờ
Client 3: gửi E -> chờ response -> gửi F -> chờ
```

Closed-loop phù hợp khi hành vi client thực sự phụ thuộc response trước, ví dụ một người dùng hoàn tất thao tác rồi mới bấm tiếp. Tuy nhiên, khi server chậm, client cũng gửi ít request hơn. Offered load giảm theo tốc độ phản hồi, có thể che giấu mức quá tải.

### 4.2. Open-loop load

Trong mô hình **open-loop**, generator lên lịch request theo arrival rate độc lập tương đối với thời gian response. Ví dụ phát 1.000 request mỗi giây ngay cả khi server bắt đầu chậm.

```text
Clock / arrival schedule
  t=0 ms     gửi request A
  t=1 ms     gửi request B
  t=2 ms     gửi request C
  ...
  response đến theo thời điểm riêng
```

Open-loop hữu ích để kiểm tra hệ thống dưới một tốc độ đến xác định, đặc biệt khi muốn tìm điểm bão hòa. Generator phải có đủ năng lực phát tải; nếu chính generator bị nghẽn, kết quả sẽ không còn đại diện cho arrival rate đã định.

### 4.3. Coordinated omission

**Coordinated omission** xảy ra khi load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất, khiến thời gian hệ thống bị chậm không được phản ánh đầy đủ trong số liệu latency.

Ví dụ, lịch dự kiến là một request mỗi 10 ms. Server bị treo 1 giây. Generator closed-loop chỉ có một request đang chờ và sau khi nhận response mới gửi tiếp; hàng loạt request lẽ ra phải đến trong một giây đó không được tạo ra. Histogram có thể bỏ sót phần thời gian mà client thật sẽ phải chờ.

Để hạn chế:

- Dùng mô hình open-loop khi mục tiêu là giữ arrival rate cố định.
- Ghi nhận cả thời điểm dự kiến gửi và thời điểm thực sự gửi.
- Đo queueing delay và request bị trễ lịch.
- Dùng load generator có cơ chế hiệu chỉnh coordinated omission và hiểu rõ cách công cụ tính latency.

Open-loop cũng cần giới hạn backlog và có chính sách khi generator không theo kịp; nếu không, chính load generator có thể tạo một queue vô hạn.

### 4.4. Chọn mô hình theo câu hỏi

| Câu hỏi | Mô hình thường phù hợp |
| --- | --- |
| Một số người dùng đồng thời thao tác theo vòng request/response | Closed-loop |
| Dịch vụ nhận traffic đến theo tốc độ độc lập | Open-loop |
| Tìm điểm bão hòa theo arrival rate | Open-loop có kiểm soát |
| Đo trải nghiệm một phiên người dùng | Closed-loop hoặc trace mô phỏng hành vi |
| Kiểm tra queue khi burst | Open-loop với profile burst xác định |

Có thể chạy cả hai mô hình để hiểu hệ thống ở hai góc nhìn khác nhau, nhưng không nên so sánh kết quả của chúng như thể điều kiện tải giống nhau.

## 5. Chuẩn bị dữ liệu benchmark

Dữ liệu là một phần của workload. Dataset quá nhỏ hoặc quá đơn giản có thể làm hệ thống trông nhanh hơn nhiều so với khi chạy thật.

### 5.1. Kích thước dataset và working set

**Dataset size** là tổng lượng dữ liệu được benchmark sử dụng. **Working set** là phần dữ liệu thực sự được truy cập thường xuyên trong khoảng thời gian đo.

Nên chọn kích thước dữ liệu theo câu hỏi:

- Dataset nằm trong L1/L2/L3 cache: phù hợp đo đường xử lý rất nóng hoặc microbenchmark.
- Dataset lớn hơn LLC nhưng nằm trong RAM: nhấn mạnh DRAM access và memory locality.
- Dataset lớn hơn RAM hoặc có truy cập file lớn: có thể kích hoạt page fault và storage I/O.
- Dataset có index lớn: kiểm tra cache index, page table và metadata.

Các ranh giới này không tuyệt đối; cache dùng chung, NUMA, compression, memory mapping và hệ thống lưu trữ có thể làm working set hiệu dụng khác kích thước file.

### 5.2. Phân bố dữ liệu

Dataset nên giữ các đặc tính có ảnh hưởng đến thuật toán:

- Độ dài chuỗi, kích thước record và tỷ lệ trường null.
- Cardinality của key và mức độ trùng lặp.
- Phân bố giá trị và độ lệch (skew).
- Tỷ lệ dữ liệu nén được.
- Tỷ lệ bản ghi mới so với bản ghi được cập nhật.
- Mức độ phân mảnh và thứ tự vật lý nếu benchmark storage.

Ví dụ, index trên cột có 10 giá trị khác nhau có hành vi khác index trên cột có hàng triệu giá trị duy nhất. Dữ liệu ngẫu nhiên cũng có thể làm compression và cache hit rate thay đổi.

### 5.3. Dữ liệu tổng hợp và dữ liệu production

**Synthetic data** dễ tạo, dễ lặp lại và có thể kiểm soát chính xác kích thước. Nhưng dữ liệu tổng hợp có thể thiếu tương quan, skew và đặc điểm phân bố của production.

**Production-derived data** có tính đại diện cao hơn nếu được làm sạch và ẩn danh đúng cách. Cần loại bỏ thông tin cá nhân/nhạy cảm, bí mật, token, định danh thật và nội dung không được phép đưa vào môi trường benchmark.

Một cách thực tế là tạo dữ liệu tổng hợp dựa trên thống kê production: kích thước, phân bố, cardinality, skew và tần suất truy cập, thay vì sao chép trực tiếp dữ liệu thật.

### 5.4. Tránh đo nhầm chi phí tạo dữ liệu

Nếu mục tiêu là đo truy vấn, không nên để thời gian sinh dataset, nạp dữ liệu hoặc tạo kết nối lẫn vào thời gian đo truy vấn. Tách các giai đoạn:

1. Tạo và nạp dữ liệu.
2. Xây index hoặc chuẩn bị cấu trúc cần thiết.
3. Xác minh dữ liệu.
4. Làm nóng nếu benchmark warm state.
5. Bắt đầu cửa sổ đo.

Nếu mục tiêu là đo thời gian import hoặc ingest, khi đó chi phí tạo/nạp dữ liệu chính là một phần workload và cần được tính vào.

### 5.5. Tái sử dụng dữ liệu và tính lặp lại

Ghi lại seed của bộ sinh dữ liệu, phiên bản generator, số record, kích thước byte và checksum nếu cần. Nếu mỗi lần chạy dùng dữ liệu khác nhau, khác biệt kết quả có thể đến từ dữ liệu thay vì thay đổi phần mềm.

Với workload ghi, cần quyết định reset dataset giữa các lần chạy hay tiếp tục trên cùng trạng thái. Ghi lặp vào cùng key có thể tạo cache nóng và index khác với ghi vào key mới liên tục.

## 6. Thời gian làm nóng và steady state

Một chương trình không nhất thiết đạt trạng thái hiệu năng ổn định ngay sau khi khởi động. Các thành phần cần thời gian để nạp mã, tạo kết nối, cấp phát bộ nhớ, xây cache và đạt trạng thái tải ổn định.

### 6.1. Những gì diễn ra trong warm-up

Warm-up có thể bao gồm:

- Runtime/JIT biên dịch các đoạn mã nóng.
- Loader nạp shared library và page vào memory.
- CPU instruction cache và data cache dần chứa working set.
- Database buffer pool nạp page/index.
- Connection pool tạo và tái sử dụng kết nối.
- DNS, TLS session, TCP congestion window và route/neighbor cache được thiết lập.
- Storage controller, filesystem và thiết bị đi vào trạng thái hoạt động ổn định.
- Garbage collector, allocator và thread pool đạt nhịp làm việc thông thường.

Không phải workload nào cũng có tất cả các yếu tố này. Cần hiểu stack đang đo để xác định warm-up bao gồm những gì.

### 6.2. Warm-up không phải là một con số cố định

Chạy warm-up 30 giây không tự bảo đảm hệ thống đã ổn định. Một database lớn có thể cần nhiều phút để buffer pool đạt trạng thái đại diện; một microbenchmark có thể chỉ cần vài nghìn vòng lặp để JIT tối ưu.

Có thể xác định warm-up bằng điều kiện:

- Throughput và latency không còn xu hướng tăng/giảm lớn qua các cửa sổ liên tiếp.
- CPU utilization, allocation rate và GC pause đạt nhịp ổn định.
- Cache hit rate hoặc page fault rate ổn định theo workload.
- Queue depth và số kết nối không còn tăng liên tục.

Các ngưỡng ổn định phải được định nghĩa trước hoặc ghi rõ trong báo cáo. Không nên bỏ những khoảng thời gian xấu chỉ vì chúng làm kết quả kém đẹp.

### 6.3. Tách warm-up khỏi measurement

Một quy trình thường dùng:

1. Khởi động ứng dụng và dependency.
2. Chạy warm-up workload theo profile đã chọn.
3. Chờ tới khi điều kiện steady state đạt yêu cầu.
4. Reset bộ đếm measurement hoặc mở cửa sổ ghi số liệu mới.
5. Chạy measurement trong thời lượng định trước.
6. Dừng tải và lưu kết quả.

Warm-up nên có cùng phân bố thao tác và dữ liệu với giai đoạn đo nếu mục tiêu là warm steady state. Nếu warm-up dùng dữ liệu hoàn toàn khác, cache được làm nóng có thể không đại diện cho measurement.

### 6.4. Cold-start là một bài đo riêng

Nếu câu hỏi là “một request đầu tiên sau khi khởi động mất bao lâu?”, cần đo cold start. Khi đó không được loại bỏ thời gian khởi động hoặc làm nóng trước request đầu tiên.

Nên tách kết quả:

- Startup time: từ lúc bắt đầu tiến trình tới khi service sẵn sàng.
- First-request latency: latency của request đầu tiên.
- Warm steady-state latency: latency sau khi hệ thống đã ổn định.

Trộn ba loại thời gian này vào một trung bình làm kết quả khó diễn giải.

## 7. Trạng thái cache: cold, warm và mixed

Cache có ở nhiều tầng. “Cache lạnh” phải được định nghĩa rõ tầng nào đang lạnh; xóa page cache của hệ điều hành không đồng nghĩa xóa CPU cache, database cache, cache thiết bị hoặc cache ở proxy.

### 7.1. Các tầng cache thường gặp

| Tầng | Nội dung được cache | Tác động khi cold |
| --- | --- | --- |
| CPU L1/L2/L3 | Instruction và data cache line | Cache miss, truy cập tầng cache/RAM chậm hơn |
| TLB | Virtual-to-physical translation | TLB miss và page-table walk |
| OS page cache | Nội dung file và page của filesystem | Có thể phát sinh storage read |
| Database buffer pool | Data/index page | Truy vấn phải đọc từ storage nhiều hơn |
| Application cache | Kết quả, object hoặc metadata | Cache miss và truy vấn downstream |
| Proxy/CDN cache | Response hoặc nội dung tĩnh | Request phải tới origin |
| Device/controller cache | Block và lệnh I/O gần đây | Latency có thể tăng khi không có cache hit |

### 7.2. Cold-cache benchmark

Cold-cache benchmark đo hành vi khi dữ liệu chưa có trong cache mục tiêu. Nó hữu ích để hiểu chi phí truy cập lần đầu hoặc workload có working set lớn và locality thấp.

Để mô tả một cold run, phải ghi rõ:

- Tầng cache nào được làm lạnh hoặc reset.
- Dataset và working set có thay đổi không.
- Cache thiết bị và cache ứng dụng có được giữ lại không.
- Có reboot hoặc restart service giữa các lần chạy không.
- Lần đọc đầu tiên có tính thời gian khởi động thiết bị không.

Không nên dùng thao tác xóa cache toàn hệ thống trên máy production chỉ để tạo cold benchmark. Việc đó ảnh hưởng workload khác và có thể gây gián đoạn. Dùng máy thử nghiệm cô lập hoặc cơ chế kiểm soát trong môi trường test.

### 7.3. Warm-cache benchmark

Warm-cache benchmark đo khi dữ liệu thường dùng đã nằm trong cache mục tiêu. Nó phản ánh workload có locality cao hoặc dịch vụ sau khi hoạt động ổn định.

Để đạt warm state, cần chạy trước cùng một phân bố truy cập, không chỉ đọc tuần tự một file bất kỳ. Nếu dataset lớn hơn cache, không thể giả định mọi dữ liệu đều nóng; cần mô tả working set và hit rate thực tế.

### 7.4. Mixed-cache benchmark

Production thường ở trạng thái hỗn hợp: một phần dữ liệu nóng, phần còn lại lạnh hoặc ít được dùng. Mixed-cache benchmark có thể tái hiện bằng cách:

- Tạo tập key nóng với tỷ lệ truy cập xác định.
- Giữ working set nóng trong một phần cache.
- Thỉnh thoảng truy cập key lạnh hoặc dữ liệu mới.
- Mô phỏng skew và locality theo trace.

Ví dụ, 80% request truy cập 20% key nóng, 20% request truy cập phần dữ liệu còn lại. Đây chỉ là profile giả định; nên lấy phân bố thật từ telemetry khi có thể.

### 7.5. Đừng nhầm cache hit với tốc độ ứng dụng

Hit rate cao không bảo đảm latency thấp nếu cache lookup có lock contention, serialization hoặc network hop. Hit rate thấp cũng không nhất thiết làm ứng dụng chậm nếu dữ liệu miss vẫn nằm trong RAM hoặc storage nhanh.

Luôn đo cả hit rate, latency và throughput ở tầng người dùng quan tâm.

## 8. Chọn thời lượng và số lần lặp

Một benchmark cần đủ dài để loại bỏ nhiễu khởi động và quan sát hành vi ổn định, nhưng không nhất thiết càng dài càng tốt.

### 8.1. Vì sao chạy quá ngắn dễ sai?

Chạy quá ngắn có thể:

- Đo chủ yếu startup, JIT hoặc tạo kết nối.
- Chưa đủ request để ước lượng p95/p99.
- Bị ảnh hưởng bởi một burst hoặc scheduling event.
- Chưa quan sát được GC, compaction, checkpoint hoặc flush định kỳ.
- Không đủ thời gian để queue và cache đạt trạng thái đại diện.

### 8.2. Vì sao cần nhiều lần lặp?

Một lần chạy có thể bị ảnh hưởng bởi background task, CPU frequency, thermal throttling, network jitter hoặc hoạt động storage. Lặp lại giúp ước lượng biến thiên.

Nên:

- Chạy một số lần lặp độc lập với cùng cấu hình.
- Giữ hoặc reset trạng thái giữa các lần theo protocol đã chọn.
- Báo cáo median và độ phân tán giữa các lần chạy.
- Ghi rõ số lần lặp và các lần bị loại cùng lý do.

Không có số lần lặp cố định phù hợp mọi benchmark. Microbenchmark ổn định có thể cần ít thời gian hơn; benchmark phân tán hoặc tail latency cần nhiều mẫu hơn.

### 8.3. Đủ mẫu cho percentile

p99 là percentile 99, nên cần nhiều quan sát để ước lượng phần đuôi. Nếu chỉ có 100 request, p99 gần như phụ thuộc một vài quan sát cuối và rất không ổn định. Muốn phân tích p99 đáng tin cậy hơn, thường cần hàng chục nghìn hoặc nhiều hơn tùy độ biến thiên và mức tin cậy mong muốn.

Percentile từ một histogram gộp có thể khác cách lấy trung bình percentile của từng cửa sổ. Cần ghi cách tổng hợp, số mẫu và công cụ histogram.

### 8.4. Khoảng tin cậy và outlier

Kết quả nên thể hiện độ biến thiên thay vì chỉ một số. Có thể dùng confidence interval hoặc bootstrap cho metric phù hợp, đặc biệt khi so sánh hai phiên bản.

Không tự ý loại outlier chỉ vì chúng chậm. Trước hết xác định outlier là:

- Sự kiện thật trong workload (GC pause, I/O stall, queue burst).
- Nhiễu môi trường ngoài ý muốn.
- Lỗi của load generator hoặc instrumentation.

Nếu loại một mẫu, phải ghi tiêu chí và lý do; nếu không, có nguy cơ loại đúng các sự cố mà người dùng thực tế sẽ gặp.

### 8.5. Chọn thời lượng theo chu kỳ hệ thống

Nếu hệ thống có checkpoint mỗi 5 phút, compaction mỗi 10 phút hoặc autoscaling theo cửa sổ 1 phút, benchmark chỉ chạy 20 giây sẽ không quan sát được các hoạt động đó. Thời lượng nên đủ để bao phủ chu kỳ liên quan hoặc đo riêng giai đoạn đó.

## 9. Kiểm soát môi trường đo

Benchmark chỉ so sánh công bằng khi các yếu tố ngoài biến thử nghiệm được giữ ổn định hoặc được ghi lại.

### 9.1. Phần cứng và hệ điều hành

Ghi lại:

- Model CPU, số core/SMT, cache và memory capacity.
- NUMA topology và CPU affinity nếu có.
- Loại RAM, storage, network interface và tốc độ liên kết.
- Hệ điều hành, kernel, driver và firmware.
- CPU governor, turbo, power limit và trạng thái nhiệt.

CPU có thể thay đổi frequency theo tải và nhiệt độ. Nếu một lần chạy bắt đầu ở trạng thái turbo còn lần khác bị thermal throttling, thời gian thực thi sẽ không thể so sánh trực tiếp.

### 9.2. Phần mềm và cấu hình

Ghi phiên bản compiler/runtime, build flags, dependency, database, kernel parameter, connection pool, thread count, cache size và cấu hình service.

Một thay đổi nhỏ như bật debug logging, thay allocator hoặc đổi GC policy có thể làm kết quả khác đáng kể.

### 9.3. Máy chạy load generator

Load generator cũng là một hệ thống cần kiểm soát. Nó có thể bị giới hạn bởi CPU, network, file descriptor hoặc memory. Nếu generator bão hòa trước server, achieved throughput của server sẽ bị đánh giá thấp.

Với benchmark mạng, nên kiểm tra:

- Generator có đủ CPU và NIC capacity không.
- NIC có bị bão hòa không.
- RTT và packet loss giữa generator và server.
- TLS, DNS và connection reuse có giống tình huống cần đo không.
- Có nhiều generator cần thiết để tạo tải mục tiêu không.

### 9.4. Nhiễu từ workload khác

Background backup, antivirus scan, log rotation, compaction, cron job và người dùng khác có thể cạnh tranh CPU, memory, storage hoặc network.

Có thể dùng máy cô lập cho benchmark kiểm soát, nhưng nếu mục tiêu là capacity của một host chia sẻ, cần đo cả mức cạnh tranh thực tế. Dù chọn cách nào, phải ghi rõ.

### 9.5. Virtualization và container

Container chia sẻ kernel host; CPU quota, memory limit, cgroup, noisy neighbor và storage driver có thể ảnh hưởng kết quả. VM còn có hypervisor scheduling, virtual NIC và virtual storage layer.

Ghi lại CPU/memory limit, request, quota, host contention, loại volume và cấu hình runtime. Không so sánh bare metal với VM hoặc container như thể môi trường giống hệt nhau.

## 10. Instrumentation và overhead của phép đo

Đo lường cũng tiêu tốn tài nguyên. Logging từng request, tracing toàn bộ span hoặc lấy stack profile liên tục có thể làm thay đổi chính workload đang được đo.

### 10.1. Chọn mức instrumentation phù hợp

- Counter và histogram nhẹ phù hợp đo dài hạn.
- Sampling profiler phù hợp tìm nơi CPU tiêu tốn.
- Tracing hữu ích để phân rã latency qua nhiều service nhưng cần kiểm soát sampling.
- Packet capture và syscall tracing có thể tạo overhead đáng kể ở tải cao.

Nếu bật instrumentation cho một lần chạy mà tắt ở lần khác, hai kết quả không còn cùng điều kiện.

### 10.2. Đồng bộ thời gian

Khi đo qua nhiều máy, đồng hồ cần đồng bộ đủ tốt để ghép sự kiện. Tuy nhiên, wall clock có thể nhảy do điều chỉnh thời gian; đo duration trong một tiến trình nên dùng monotonic clock để tránh sai số do đồng hồ hệ thống thay đổi.

Ghi rõ metric được đo ở client hay server. Client latency gồm network và thời gian chờ; server processing time có thể không gồm thời gian client chờ trước khi request tới server.

### 10.3. Tránh chính load generator trở thành nút thắt

Theo dõi CPU, memory, network và queue của generator. Nếu generator không phát đủ tốc độ dự kiến, hãy tăng số máy phát tải hoặc giảm chi phí tạo request; không được kết luận server đạt giới hạn khi generator đã bão hòa.

### 10.4. Chọn công cụ theo loại phép đo

| Mục tiêu | Công cụ thường gặp | Điều cần ghi rõ |
| --- | --- | --- |
| HTTP request/response | `wrk`, `wrk2`, công cụ replay trace | Mô hình tải, số kết nối, arrival rate, TLS và cách tính latency |
| Network throughput | `iperf3` | TCP/UDP, số stream, thời lượng, hướng truyền và RTT |
| Storage I/O | `fio` | Block size, read/write mix, queue depth, direct I/O, working set và cache |
| CPU counters | `perf stat` | Event được đếm, CPU được chọn, quyền truy cập và thời gian đo |
| System resource | `vmstat`, `iostat`, `pidstat`, `sar` | Khoảng lấy mẫu và phạm vi process/host |

Không so sánh trực tiếp số liệu từ hai công cụ nếu chúng đo khác điểm bắt đầu/kết thúc hoặc dùng mô hình tải khác nhau. Ví dụ, một HTTP tool closed-loop và một tool phát request theo tốc độ cố định có thể cho latency/throughput khác nhau dù server giống nhau.

## 11. Quy trình benchmark có thể tái lập

Một protocol rõ ràng giúp người khác chạy lại và hiểu vì sao kết quả khác.

### 11.1. Trước khi chạy

1. Viết câu hỏi benchmark và tiêu chí thành công.
2. Chọn workload, arrival model, concurrency và request mix.
3. Chuẩn bị dataset, seed, working set và trạng thái dữ liệu.
4. Chọn cache state: cold, warm hay mixed.
5. Định nghĩa warm-up và tiêu chí steady state.
6. Chọn thời lượng measurement, số lần lặp và cooldown/reset.
7. Kiểm tra môi trường, cấu hình và năng lực load generator.
8. Xác định metric, histogram và cách tổng hợp kết quả.

### 11.2. Trong khi chạy

- Giữ nguyên profile tải và ghi lại offered load.
- Đánh dấu chính xác thời điểm warm-up kết thúc và measurement bắt đầu.
- Thu thập latency distribution, throughput, error rate và resource metrics.
- Theo dõi queue depth, cache hit, GC, I/O và network.
- Ghi nhận mọi thay đổi cấu hình, restart hoặc sự kiện bất thường.
- Dừng hoặc đánh dấu run nếu generator hay hệ thống thử nghiệm không còn đáp ứng điều kiện.

### 11.3. Sau khi chạy

- Lưu raw result và metadata.
- Xác nhận số request gửi, hoàn tất, lỗi và timeout khớp logic.
- Kiểm tra dataset có bị thay đổi ngoài dự kiến không.
- Tổng hợp percentile và độ biến thiên giữa các lần lặp.
- So sánh với baseline cùng điều kiện.
- Ghi rõ giới hạn và những yếu tố chưa được kiểm soát.

### 11.4. Mẫu mô tả một benchmark

```text
Mục tiêu:
  So sánh latency và throughput của API trước/sau thay đổi.

Workload:
  70% read, 20% update, 10% search
  Open-loop, 2.000 request/s, burst tối đa 3.000 request/s
  Payload p50 1 KB, p95 8 KB

Dataset:
  5 triệu record, working set nóng khoảng 20%
  Seed cố định, dữ liệu tổng hợp theo phân bố production

Cache:
  Warm application cache và database buffer pool
  Page cache không reset giữa các request trong một run

Warm-up:
  Chạy cùng workload đến khi throughput và p99 ổn định

Measurement:
  10 phút, 5 lần lặp độc lập
  p50/p95/p99, throughput, error rate, CPU, memory, I/O

Điều kiện:
  Cùng máy, kernel, build, cấu hình và load generator
```

Các con số trong mẫu là ví dụ, không phải khuyến nghị chung. Mỗi benchmark cần chọn giá trị phù hợp với hệ thống và mục tiêu.

### 11.5. Lưu manifest cùng kết quả

Mỗi lần chạy nên có một manifest đi kèm raw result:

```yaml
benchmark:
  name: api-read-mixed-cache
  build: "commit-or-build-id"
  host: "test-host-id"
  workload:
    model: open-loop
    arrival_rate_rps: 1000
    read_ratio: 0.8
    write_ratio: 0.2
  data:
    record_count: 5000000
    generator_seed: 42
    working_set: "20-percent-hot-keys"
  cache:
    state: warm
    warmup_profile: "same-as-measurement"
  measurement:
    warmup_seconds: 120
    duration_seconds: 600
    repetitions: 5
```

Đây là schema minh họa để ghi lại điều kiện; tên field có thể điều chỉnh theo hệ thống. Không đưa token, password, dữ liệu cá nhân hoặc bí mật vào manifest. Lưu cả cấu hình, phiên bản công cụ và raw histogram để có thể kiểm tra lại cách tổng hợp.

## 12. Ví dụ: đo một dịch vụ đọc dữ liệu

Giả sử một dịch vụ API đọc record từ database và trả JSON. Cần biết liệu phiên bản mới cải thiện latency trong workload production hay chỉ nhanh hơn khi cache nóng.

### 12.1. Hai câu hỏi tách biệt

- Warm-cache: khi nhóm key phổ biến đã nằm trong cache, p95 và throughput thay đổi thế nào?
- Mixed/cold access: khi có request tới key ít được truy cập và working set lớn, storage read và tail latency thay đổi ra sao?

Không gộp hai câu hỏi thành một bài đo duy nhất vì trạng thái cache và bottleneck khác nhau.

### 12.2. Workload

Chọn 80% read theo phân bố Zipfian và 20% read theo key ngẫu nhiên. Dùng open-loop ở các mức 500, 1.000, 1.500 và 2.000 request/s để tìm điểm bắt đầu tăng mạnh của p99.

Giữ payload và response size theo phân bố đã quan sát. Nếu chưa có telemetry, dùng profile giả định và ghi rõ để không nhầm nó với production trace.

### 12.3. Dataset và cache

Tạo 10 triệu record, index và working set nóng chiếm 20% key. Chạy warm-up bằng đúng phân bố truy cập trước measurement. Sau đó chạy một profile riêng với cache mục tiêu được reset trong môi trường thử nghiệm để đo cold access.

Không giả định reset page cache làm lạnh database buffer pool, CPU cache và device cache. Mỗi tầng phải được mô tả và kiểm tra riêng.

### 12.4. Kết quả minh họa

| Profile | Offered load | Achieved throughput | p50 | p95 | p99 | Error rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Warm, mức 1 | 1.000 req/s | 1.000 req/s | 7 ms | 15 ms | 28 ms | 0% |
| Warm, mức 2 | 2.000 req/s | 1.850 req/s | 12 ms | 70 ms | 210 ms | 0,2% |
| Mixed, mức 1 | 1.000 req/s | 960 req/s | 10 ms | 45 ms | 130 ms | 0,1% |
| Mixed, mức 2 | 2.000 req/s | 1.300 req/s | 35 ms | 240 ms | 800 ms | 2,0% |

Đây là số liệu giả định để minh họa cách đọc kết quả. Ở profile warm mức 2, throughput không theo kịp offered load và tail latency tăng mạnh, gợi ý hệ thống bắt đầu quá tải. Profile mixed kém hơn có thể do cache miss và storage I/O, nhưng cần xác nhận bằng cache hit, IOPS, queue depth và I/O latency trước khi kết luận.

## 13. So sánh phiên bản và tránh kết luận sai

### 13.1. Chỉ thay đổi một yếu tố chính

Khi so sánh hai phiên bản, giữ workload, dataset, cache state, thời lượng, máy và instrumentation giống nhau. Nếu đồng thời thay code, CPU quota, database index và cache size, không thể biết yếu tố nào tạo ra khác biệt.

### 13.2. Dùng baseline và chạy xen kẽ khi có drift

Nếu môi trường thay đổi theo thời gian, chạy A rồi B có thể khiến B được đo trong điều kiện nhiệt độ hoặc tải nền khác. Có thể xen kẽ A/B hoặc chạy lại baseline ở cuối để phát hiện drift.

### 13.3. So sánh cả mức tuyệt đối và tỷ lệ

Ví dụ p99 giảm từ 100 ms xuống 80 ms là giảm 20 ms hay 20%. Throughput tăng từ 1.000 lên 1.200 req/s là tăng 20%. Báo cáo cả giá trị tuyệt đối lẫn phần trăm giúp người đọc hiểu tác động thực tế.

### 13.4. Không nhầm tương quan với nguyên nhân

CPU utilization giảm cùng lúc latency giảm chưa chứng minh thay đổi code đã làm cả hai. Có thể offered load cũng giảm hoặc cache hit rate tăng. Dùng metric bổ trợ và controlled experiment để xác định nguyên nhân.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dataset quá nhỏ | Toàn bộ dữ liệu nằm trong cache, kết quả quá lạc quan | Chọn working set đại diện |
| Chỉ đo request nhỏ | Bỏ qua serialization, copy và network payload lớn | Dùng phân bố payload thực tế |
| Không có warm-up | Trộn startup/JIT/cache cold vào steady-state | Tách warm-up và measurement |
| Gọi một run là kết luận | Dễ bị nhiễu bởi background task hoặc thermal state | Lặp lại và báo độ biến thiên |
| Chỉ báo average latency | Che giấu tail latency | Báo p50/p95/p99 và histogram |
| Dùng closed-loop cho mọi mục tiêu | Khi server chậm, offered load tự giảm | Chọn open-loop nếu cần arrival rate cố định |
| Bỏ qua coordinated omission | Đánh giá thấp thời gian chậm trong overload | Ghi lịch gửi và dùng load model phù hợp |
| Không kiểm tra load generator | Nhầm giới hạn generator với giới hạn server | Theo dõi và scale generator |
| Không ghi cache state | Hai lần chạy có điều kiện khác nhau | Định nghĩa cold/warm/mixed theo từng tầng |
| Xóa cache không kiểm soát | Làm thay đổi nhiều tầng và ảnh hưởng hệ thống khác | Dùng môi trường test cô lập, ghi rõ thao tác |
| Bật profiler nặng ở một run | Instrumentation làm lệch phép so sánh | Giữ instrumentation nhất quán |
| Loại outlier tùy ý | Che giấu pause hoặc sự cố thật | Định nghĩa tiêu chí trước và lưu raw data |
| Thay nhiều biến cùng lúc | Không xác định được nguyên nhân | Thử nghiệm có kiểm soát |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao phải xác định câu hỏi benchmark trước khi chọn workload?

**Trả lời:** Vì mục tiêu quyết định loại tải, chỉ số, trạng thái cache và thời lượng cần đo. Nếu câu hỏi mơ hồ, kết quả có thể chính xác về số học nhưng không trả lời vấn đề thực tế.

**Câu 2.** Phân biệt offered load và achieved throughput.

**Trả lời:** Offered load là tốc độ request được đưa vào; achieved throughput là tốc độ công việc thực sự hoàn tất. Khi quá tải, hai giá trị có thể khác xa nhau.

**Câu 3.** Closed-loop có thể che giấu overload như thế nào?

**Trả lời:** Client chờ response trước khi gửi request tiếp theo. Khi server chậm, tốc độ request tự giảm nên generator không duy trì được arrival rate ban đầu.

**Câu 4.** Coordinated omission là gì?

**Trả lời:** Là hiện tượng load generator bỏ qua các request lẽ ra phải đến trong thời gian hệ thống chậm, khiến histogram latency đánh giá thấp tail latency.

**Câu 5.** Vì sao dataset cần có working set đại diện?

**Trả lời:** Vì cache hit, memory access và storage I/O phụ thuộc phần dữ liệu thực sự được truy cập. Dataset quá nhỏ có thể làm mọi truy vấn trở thành cache hit và không đại diện cho production.

**Câu 6.** Warm-up có thể bao gồm những hoạt động nào?

**Trả lời:** JIT, nạp code/page, làm nóng cache, tạo connection pool, nạp database buffer pool và đưa queue/runtime vào trạng thái ổn định.

**Câu 7.** Cold cache và warm cache cần được mô tả ra sao?

**Trả lời:** Phải nói rõ tầng cache nào được làm lạnh hoặc làm nóng, dataset/working set nào được dùng và cache nào vẫn được giữ lại.

**Câu 8.** Vì sao p99 cần nhiều mẫu hơn p50?

**Trả lời:** p99 đại diện cho phần đuôi rất nhỏ của phân bố; với ít request, số quan sát ở vùng đuôi quá ít nên ước lượng không ổn định.

**Câu 9.** Tại sao phải kiểm tra load generator?

**Trả lời:** Nếu generator bị giới hạn CPU, NIC hoặc memory, nó không tạo đủ tải và có thể làm benchmark đánh giá thấp năng lực server.

**Câu 10.** Nếu throughput tăng nhưng p99 vượt SLO, có thể kết luận phiên bản mới tốt hơn không?

**Trả lời:** Không thể kết luận chỉ từ throughput. Cần đánh giá cả latency, error rate, tài nguyên và tiêu chí thành công đã đặt ra.

## Ghi nhớ

Benchmark đáng tin cậy bắt đầu từ một câu hỏi rõ và một workload đại diện. Cần mô tả loại request, payload, locality, concurrency, arrival rate và dữ liệu; chọn open-loop hay closed-loop theo hành vi cần mô phỏng; kiểm soát working set và trạng thái cache; tách warm-up khỏi measurement; chạy đủ lâu và lặp lại để quan sát biến thiên.

Hãy báo cáo latency distribution cùng throughput, error rate và tài nguyên. Ghi lại phần cứng, phần mềm, cấu hình, load generator, instrumentation và mọi thao tác reset. Tránh dataset quá nhỏ, benchmark quá ngắn, coordinated omission và việc loại outlier tùy ý. Một kết quả chỉ có thể áp dụng cho workload và trạng thái đã mô tả; muốn suy rộng sang production cần đối chiếu với telemetry và xác nhận bằng thử nghiệm có kiểm soát.
