# So sánh công bằng giữa các cách cài đặt và cùng tiêu chí kết quả

Một benchmark chỉ có ý nghĩa khi các cách cài đặt giải cùng một bài toán, trên cùng điều kiện đầu vào và theo cùng tiêu chí đánh giá. Nếu một chương trình xử lý ít dữ liệu hơn, trả kết quả kém chính xác hơn, chạy trên phần cứng khác hoặc được đo trong trạng thái cache thuận lợi hơn, thời gian ngắn hơn chưa chứng minh thuật toán hay hơn.

So sánh thực nghiệm cần bắt đầu từ tính tương đương của kết quả. Hai implementation phải thực hiện cùng semantics, thỏa cùng ràng buộc đúng đắn và đạt cùng mức chất lượng. Sau đó mới thiết kế workload, chọn metric, cố định môi trường, kiểm soát nhiễu, lặp phép đo và phân tích độ không chắc chắn.

Ví dụ, một thuật toán xấp xỉ có thể chạy nhanh hơn thuật toán chính xác, nhưng so sánh trực tiếp thời gian của chúng mà không báo sai số là không công bằng. Một implementation đa luồng có thể giảm thời gian tường (wall-clock time) nhưng dùng nhiều CPU hơn; nếu mục tiêu là thời gian phản hồi, đây có thể là cải thiện, còn nếu mục tiêu là chi phí tính toán thì cần thêm CPU time và mức sử dụng tài nguyên.

Bài học này xây dựng một quy trình so sánh có thể tái lập: xác định bài toán và hợp đồng đầu ra, tạo bộ dữ liệu đại diện, kiểm tra chất lượng, chọn metric cùng đơn vị, cố định môi trường, chạy warm-up và nhiều lần lặp, dùng thiết kế paired hoặc thứ tự ngẫu nhiên, báo cáo phân phối và khoảng bất định, rồi diễn giải speedup cùng chi phí phụ. Mục tiêu là đưa ra kết luận có căn cứ về trade-off giữa thời gian, bộ nhớ, I/O, chất lượng và tài nguyên.

Bài học thuộc chương **Phân tích thực nghiệm** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, benchmark cần kết hợp đo hiệu năng với xác minh kết quả và mô tả quy mô đầu vào. Không có ghi chú bổ sung cho bài học này.

## 1. Mục tiêu của một phép so sánh

Giả sử có hai cách cài đặt \(A\) và \(B\) cho cùng một tác vụ. Ta muốn biết cách nào phù hợp hơn trong điều kiện sử dụng đã xác định.

Một so sánh đáng tin cần trả lời bốn câu hỏi:

1. Hai cách cài đặt có thực hiện cùng một chức năng và trả kết quả tương đương không?
2. Chúng được chạy trên cùng workload và điều kiện đo không?
3. Metric có phản ánh mục tiêu cần tối ưu không?
4. Chênh lệch quan sát được có lớn và ổn định hơn nhiễu đo không?

Nếu chưa trả lời được câu hỏi thứ nhất, so sánh tốc độ có thể vô nghĩa. Nếu chưa trả lời được câu hỏi thứ hai, khác biệt có thể đến từ dữ liệu hoặc môi trường. Nếu metric không phù hợp, kết luận có thể tối ưu sai mục tiêu. Nếu chưa xét nhiễu, một lần chạy nhanh hơn có thể chỉ là may mắn.

### 1.1. Tách câu hỏi thuật toán và câu hỏi triển khai

Có hai loại so sánh thường gặp:

- **So sánh thuật toán:** hai thuật toán khác nhau giải cùng bài toán, chẳng hạn Merge Sort và Heap Sort.
- **So sánh implementation:** cùng thuật toán nhưng khác cấu trúc dữ liệu, ngôn ngữ, compiler, cách quản lý bộ nhớ hoặc mức song song.

Có thể so sánh đồng thời cả thuật toán và implementation, nhưng phải mô tả rõ yếu tố nào thay đổi. Nếu A dùng thuật toán khác, ngôn ngữ khác và phần cứng khác B, ta không thể quy toàn bộ chênh lệch cho một nguyên nhân.

### 1.2. Định nghĩa giả thuyết trước khi đo

Một giả thuyết cụ thể giúp chọn phép đo đúng.

Ví dụ:

- B dùng ít thời gian tường hơn A trên mảng lớn.
- B giảm bộ nhớ đỉnh nhưng không làm tăng số lỗi.
- B tăng throughput dưới tải đồng thời mà vẫn giữ p99 latency trong ngưỡng.
- B dùng ít I/O hơn khi dữ liệu vượt bộ nhớ chính.

Không nên đặt giả thuyết mơ hồ như “B tốt hơn”. Một implementation có thể nhanh hơn nhưng tốn bộ nhớ hơn, hoặc tiết kiệm CPU nhưng tăng độ trễ đuôi.

## 2. Xác định cùng bài toán và cùng semantics

Trước khi benchmark, hãy viết hợp đồng chức năng (functional contract) cho tác vụ.

Hợp đồng cần mô tả:

- Kiểu và miền giá trị đầu vào.
- Định dạng đầu ra.
- Điều kiện hợp lệ và hành vi với đầu vào biên.
- Quy tắc xử lý lỗi.
- Thứ tự kết quả nếu thứ tự có ý nghĩa.
- Độ chính xác số học được yêu cầu.
- Các ràng buộc về bộ nhớ, thời gian hoặc trạng thái.
- Những tác dụng phụ được phép.

### 2.1. Cùng đầu ra về mặt ngữ nghĩa

Hai implementation không nhất thiết phải tạo ra byte giống hệt nhau nếu hợp đồng cho phép nhiều biểu diễn tương đương. Ví dụ, hai tập kết quả có thể được trả theo thứ tự khác nhau nếu API quy định thứ tự không quan trọng.

Ngược lại, nếu thứ tự là một phần của hợp đồng, chỉ so sánh tập phần tử là chưa đủ.

Nên xác định phép kiểm tra tương đương rõ ràng:

- So sánh chính xác cho số nguyên hoặc kết quả rời rạc.
- So sánh cấu trúc sau chuẩn hóa khi thứ tự không quan trọng.
- So sánh số thực theo sai số tuyệt đối/tương đối nếu hợp đồng cho phép.
- So sánh tập nghiệm hoặc giá trị mục tiêu khi có nhiều nghiệm hợp lệ.

### 2.2. Cùng xử lý trường hợp biên

Bộ kiểm thử phải bao gồm:

- Đầu vào rỗng.
- Một phần tử.
- Giá trị nhỏ nhất và lớn nhất được phép.
- Phần tử trùng lặp.
- Dữ liệu đã sắp xếp hoặc đảo ngược.
- Giá trị âm, số 0 hoặc giá trị đặc biệt nếu miền cho phép.
- Kích thước sát ngưỡng chuyển nhánh.
- Đầu vào lỗi hoặc thiếu trường.

Một implementation chạy nhanh vì bỏ qua kiểm tra đầu vào hoặc xử lý sai trường hợp biên không phải là implementation tốt hơn.

### 2.3. Tách kiểm tra đúng đắn khỏi đo thời gian

Một harness benchmark nên có hai giai đoạn:

1. Chạy kiểm tra tính đúng trên các đầu vào kiểm thử và xác nhận kết quả tương đương.
2. Chạy đo hiệu năng trên workload đã chọn, với cùng hợp đồng.

Không nên tính thời gian của phép so sánh kết quả vào một implementation nhưng bỏ qua ở implementation kia. Nếu chi phí xác minh là một phần của sản phẩm thực, hãy đo riêng hoặc tính vào cả hai theo cùng quy tắc.

## 3. Cùng mức chất lượng đối với thuật toán xấp xỉ

Không phải mọi thuật toán đều trả cùng một kết quả chính xác. Một thuật toán xấp xỉ có thể nhanh hơn vì chấp nhận sai số lớn hơn.

Khi đó, điều kiện công bằng là cùng mức chất lượng hoặc cùng ngân sách sai số.

### 3.1. Chất lượng phải được lượng hóa

Ví dụ:

| Bài toán | Tiêu chí chất lượng |
|---|---|
| Tối ưu hóa | Giá trị mục tiêu hoặc tỷ lệ gần tối ưu |
| Tìm kiếm gần đúng | Recall, precision, tỷ lệ tìm đúng |
| Ước lượng số | Sai số tuyệt đối/tương đối |
| Nén dữ liệu | Tỷ lệ nén và sai số khôi phục |
| Học máy | Metric trên cùng tập test |
| Đồ thị | Tính hợp lệ của đường đi, matching hoặc cut |
| Hệ thống dịch vụ | Tỷ lệ lỗi và SLO latency |

### 3.2. So sánh theo cùng ngưỡng chất lượng

Giả sử A có sai số 0,1% và B có sai số 2%. Nếu chỉ so thời gian, B có thể trông nhanh hơn vì làm ít công việc hơn.

Có hai cách trình bày phù hợp:

- Cố định ngưỡng sai số, điều chỉnh tham số để mỗi implementation đạt cùng chất lượng rồi so chi phí.
- Vẽ đường trade-off giữa thời gian và chất lượng, thay vì chọn một điểm duy nhất.

Với thuật toán xấp xỉ, cần ghi cả chất lượng thực nghiệm và bảo đảm lý thuyết nếu có.

### 3.3. Chất lượng theo phân phối đầu vào

Một thuật toán có thể đạt chất lượng tốt trên dữ liệu phổ biến nhưng kém ở nhóm hiếm. Vì vậy, ngoài metric tổng hợp, nên kiểm tra chất lượng theo nhóm:

- Kích thước đầu vào.
- Loại dữ liệu.
- Nhóm người dùng.
- Mức độ khó.
- Tần suất hoặc độ lệch.
- Các trường hợp biên.

Nếu chỉ báo cáo trung bình, một nhóm có kết quả rất kém có thể bị che khuất.

## 4. Cùng workload và bộ dữ liệu

Workload là tập hợp đầu vào cùng cách chúng xuất hiện trong quá trình sử dụng. Dùng cùng một bộ dữ liệu là điều kiện cơ bản để giảm biến thiên giữa A và B.

### 4.1. Chia lớp kích thước

Không nên chỉ đo một kích thước \(n\). Hãy chọn nhiều mức đại diện cho quy mô sử dụng:

- Nhỏ: kiểm tra chi phí khởi tạo và overhead.
- Trung bình: đại diện tác vụ thường gặp.
- Lớn: thể hiện xu hướng tăng trưởng.
- Rất lớn: tìm giới hạn bộ nhớ, I/O hoặc khả năng mở rộng.

Ghi rõ kích thước theo đơn vị có ý nghĩa: số phần tử, số cạnh, số truy vấn, byte, số bản ghi hoặc số tác vụ.

### 4.2. Bao phủ nhiều hình dạng đầu vào

Hai đầu vào cùng kích thước có thể tạo chi phí khác nhau. Ví dụ với sắp xếp:

- Đã tăng dần.
- Giảm dần.
- Ngẫu nhiên.
- Nhiều phần tử trùng.
- Gần như đã sắp xếp.
- Phân phối lệch.

Với đồ thị, cần phân biệt đồ thị thưa/dày, có cấu trúc cộng đồng, đường dài, hub lớn hoặc thành phần liên thông nhỏ.

### 4.3. Dùng cùng một bộ dữ liệu

Tạo dataset một lần, lưu lại hoặc cố định seed, sau đó đưa cùng dữ liệu cho A và B.

Không nên tạo dữ liệu mới ngẫu nhiên cho từng implementation nếu mục tiêu là so sánh paired trên cùng đầu vào. Nếu cần đánh giá độ nhạy với nhiều bộ dữ liệu, hãy tạo một tập seed cố định và chạy cả A lẫn B trên từng seed.

### 4.4. Workload tổng hợp và workload thực

- **Workload tổng hợp:** cho phép điều khiển kích thước, phân phối và trường hợp biên.
- **Trace thực:** phản ánh cấu trúc dữ liệu đã quan sát trong vận hành.

Hai loại bổ sung cho nhau. Workload tổng hợp giúp kiểm soát biến; trace thực giúp đánh giá tính đại diện. Cần mô tả cách tạo hoặc thu thập dữ liệu và tránh dùng tập test đã được tối ưu riêng cho một implementation.

## 5. Chọn metric và đơn vị đo

Metric phải phù hợp mục tiêu. Một benchmark tốt có thể đo nhiều khía cạnh nhưng phải xác định metric chính trước.

### 5.1. Thời gian tường (wall-clock time)

Đo thời gian từ lúc tác vụ bắt đầu đến lúc hoàn tất, bao gồm chờ đợi và các phần chi phí nằm trong phạm vi đo.

Phù hợp khi quan tâm thời gian người dùng phải chờ hoặc thời gian hoàn thành một pipeline.

### 5.2. CPU time

Đo tổng thời gian CPU được dùng. Với chương trình song song, CPU time có thể lớn hơn wall-clock time vì nhiều lõi hoạt động đồng thời.

Phù hợp khi quan tâm lượng công việc CPU hoặc chi phí tính toán.

### 5.3. Throughput

Throughput là số đơn vị công việc hoàn thành trong một đơn vị thời gian, ví dụ:

\[
Throughput=\frac{\text{số yêu cầu hoàn thành}}{\text{thời gian đo}}.
\]

Phải định nghĩa rõ đơn vị công việc và chỉ tính yêu cầu hoàn thành hợp lệ.

### 5.4. Latency và phân vị

Latency đo thời gian của một yêu cầu. Với hệ thống nhiều yêu cầu, cần báo:

- Median (p50).
- p90 hoặc p95.
- p99 hoặc p99.9 khi tail latency quan trọng.
- Tỷ lệ timeout và lỗi.

Trung bình không mô tả đầy đủ phân phối. Một số ít request rất chậm có thể không ảnh hưởng nhiều tới mean nhưng làm p99 tăng đáng kể.

### 5.5. Bộ nhớ

Có thể đo:

- Peak resident memory (RSS).
- Heap allocation.
- Tổng số byte cấp phát.
- Số lần cấp phát.
- Bộ nhớ tạm thời.
- Dung lượng dữ liệu được giữ lâu dài.

Cần thống nhất cách đo và phân biệt bộ nhớ tiến trình với bộ nhớ của toàn hệ thống.

### 5.6. I/O và lưu lượng

Đối với thuật toán xử lý dữ liệu lớn, đo thêm:

- Byte đọc/ghi.
- Số lần truy cập đĩa.
- Số page fault.
- Số network round trip.
- Băng thông sử dụng.
- Số lần cache miss nếu công cụ đo đáng tin.

### 5.7. Năng lượng và chi phí

Nếu mục tiêu liên quan đến vận hành, có thể đo năng lượng, CPU-hours, chi phí cloud hoặc chi phí trên mỗi yêu cầu. Phải ghi cách quy đổi và phạm vi tính.

### 5.8. Bảng chọn metric

| Mục tiêu | Metric chính | Metric bổ sung |
|---|---|---|
| Một tác vụ đơn | Wall time | CPU time, peak memory |
| Dịch vụ tương tác | p95/p99 latency | Throughput, error rate |
| Batch processing | Total wall time | CPU time, I/O |
| Tối ưu tài nguyên | CPU-hours hoặc memory peak | Throughput |
| Thuật toán xấp xỉ | Time tại cùng error bound | Error distribution |
| Thuật toán song song | Speedup, efficiency | Work, CPU time, memory |

Không nên chọn metric sau khi đã xem kết quả rồi chỉ giữ metric khiến implementation ưa thích trông tốt hơn.

## 6. Cố định môi trường đo

Phần cứng và phần mềm ảnh hưởng trực tiếp tới kết quả.

### 6.1. Phần cứng

Ghi lại:

- CPU model và số lõi.
- RAM và cấu hình NUMA.
- Loại ổ đĩa.
- GPU nếu có.
- Kiến trúc và tập lệnh.
- Tần số CPU hoặc chính sách điều chỉnh tần số.
- Hệ điều hành và kernel.
- Các giới hạn tài nguyên của container hoặc VM.

Nếu A chạy trên máy mạnh hơn B, kết quả không thể dùng để kết luận riêng về code.

### 6.2. Phần mềm

Ghi lại:

- Phiên bản compiler hoặc runtime.
- Cờ tối ưu hóa.
- Phiên bản thư viện.
- Cấu hình build.
- Phiên bản hệ điều hành.
- Cấu hình thread.
- Garbage collector hoặc JIT settings nếu liên quan.

Không nên build A ở chế độ release và B ở chế độ debug rồi so thời gian.

### 6.3. Tải nền

Tác vụ khác trên máy có thể tranh CPU, RAM, cache và I/O. Khi có thể:

- Dùng máy hoặc môi trường benchmark riêng.
- Tắt tác vụ nền không cần thiết.
- Giữ cùng mức tải nền giữa A và B.
- Theo dõi CPU utilization và I/O wait.
- Ghi nhận lần chạy bị nhiễu thay vì âm thầm loại bỏ.

Nếu mục tiêu là hiệu năng trong môi trường đa nhiệm thực, hãy mô tả tải nền như một phần workload thay vì cố loại bỏ nó.

### 6.4. Cùng giới hạn tài nguyên

So sánh phải dùng cùng số lõi, memory limit, CPU quota, thread count và timeout. Nếu một implementation được phép dùng GPU hoặc nhiều máy hơn, cần trình bày đó là một cấu hình khác và tính cả chi phí tài nguyên.

## 7. Warm-up, JIT và trạng thái cache

Lần chạy đầu tiên có thể bao gồm chi phí khởi tạo không xuất hiện ở các lần sau.

### 7.1. Warm-up

Warm-up là chạy một số vòng trước khi đo để:

- Nạp thư viện.
- Khởi tạo runtime.
- Làm nóng JIT compiler.
- Tạo cache và cấu trúc dữ liệu.
- Hoàn tất lazy initialization.

Nếu workload thực tế chủ yếu là một lần chạy ngắn, chi phí khởi tạo là một phần sản phẩm và không nên loại bỏ. Hãy đo cả cold-start và steady-state khi cả hai đều quan trọng.

### 7.2. Cache nóng và cache lạnh

Cache nóng có thể làm lần chạy sau nhanh hơn. Cần quyết định đang đo:

- Cold-cache: bắt đầu với trạng thái cache được làm lạnh theo quy trình xác định.
- Warm-cache: đo trong điều kiện dữ liệu đã được cache.
- Mixed workload: mô phỏng tỷ lệ truy cập nóng/lạnh trong vận hành.

Không được làm lạnh cache cho A nhưng giữ cache nóng cho B.

### 7.3. JIT và garbage collection

Với runtime có JIT hoặc garbage collector:

- Tách thời gian khởi động và thời gian ổn định.
- Chạy warm-up theo cùng quy tắc.
- Ghi lại GC pause và allocation.
- Không xóa bỏ các lần GC nếu chúng thực sự xảy ra trong workload sản phẩm.
- Nếu muốn đo kernel thuần, ghi rõ phạm vi đã loại trừ.

### 7.4. Khởi tạo và tiền xử lý

Nếu một implementation cần tiền xử lý dữ liệu, còn implementation kia không cần, phải xác định mục tiêu:

- Nếu mỗi dataset được truy vấn nhiều lần, đo cả chi phí setup và chi phí mỗi truy vấn.
- Nếu chỉ xử lý một lần, tính setup vào tổng thời gian.
- Nếu muốn đo riêng kernel, báo cả kernel time và end-to-end time.

## 8. Lặp phép đo và kiểm soát thứ tự

Một lần chạy không đủ để kết luận vì hệ thống có nhiễu.

### 8.1. Chạy nhiều lần

Thực hiện nhiều lần lặp độc lập hoặc theo thiết kế đã định. Số lần lặp phụ thuộc độ biến động và mức chênh lệch cần phát hiện.

Không có một con số cố định phù hợp mọi benchmark. Có thể bắt đầu bằng một đợt thí điểm, ước lượng độ biến động, rồi xác định số lần lặp cho mục tiêu báo cáo.

### 8.2. Ngẫu nhiên hóa thứ tự

Nếu luôn chạy A trước rồi B, B có thể hưởng lợi từ cache nóng hoặc bị bất lợi do nhiệt độ CPU và tải nền.

Có thể ngẫu nhiên hóa thứ tự A/B theo từng block:

- Block 1: B rồi A.
- Block 2: A rồi B.
- Block 3: chọn ngẫu nhiên.
- Tiếp tục theo lịch đã lưu.

Mục tiêu là tránh gắn một implementation cố định với một trạng thái máy thuận lợi.

### 8.3. Paired experiment

Trong thiết kế paired, A và B được chạy trên cùng input hoặc cùng block workload. Với mỗi cặp \(i\), ghi:

\[
d_i=t_{A,i}-t_{B,i}.
\]

Phân tích các chênh lệch \(d_i\) thường loại bớt biến thiên do độ khó khác nhau giữa các input.

Thiết kế paired đặc biệt hữu ích khi thời gian phụ thuộc mạnh vào dữ liệu.

### 8.4. Dùng cùng seed

Với thuật toán ngẫu nhiên, có thể dùng các seed đã định trước để tạo các cặp phép thử tương ứng. Tuy nhiên, cùng seed không luôn tạo ra cùng chuỗi ngẫu nhiên hiệu dụng nếu hai implementation tiêu thụ số lượng random value khác nhau.

Cần phân biệt:

- Cùng seed để tái lập.
- Cùng đầu vào ngẫu nhiên để so sánh paired.
- Cùng luồng random value, nếu thuật toán có thể chia sẻ luồng đó mà không làm thay đổi semantics.

Không nên cho rằng chỉ đặt cùng seed là đã kiểm soát hoàn toàn randomness.

## 9. Thiết kế benchmark có thể tái lập

Một benchmark cần lưu lại đủ thông tin để người khác chạy lại.

### 9.1. Ghi nhận đầu vào

Lưu hoặc mô tả:

- Dataset và checksum.
- Kích thước.
- Cách sinh dữ liệu.
- Seed.
- Phân phối.
- Phiên bản trace.
- Tiền xử lý đã thực hiện.

### 9.2. Ghi nhận môi trường

Lưu cấu hình máy, hệ điều hành, compiler, flags, thư viện, số thread, CPU affinity và memory limit.

### 9.3. Ghi nhận lệnh chạy

Một benchmark script nên chứa lệnh build, tham số, thứ tự chạy, warm-up, số lần lặp và cách lưu kết quả.

Ví dụ cấu trúc:

~~~text
benchmark/
  datasets/
  build/
  scripts/
    run_all.sh
  results/
    raw.csv
    summary.csv
  environment.txt
  README.md
~~~

Đây là cấu trúc minh họa. Tên thư mục có thể khác, nhưng dữ liệu thô và thông tin môi trường cần được lưu cùng kết quả.

### 9.4. Lưu dữ liệu thô

Không chỉ lưu mean hoặc một con số speedup. Cần giữ từng lần đo để có thể:

- Kiểm tra ngoại lệ.
- Vẽ phân phối.
- Tính lại thống kê.
- Phát hiện drift theo thứ tự chạy.
- So sánh các phương pháp tổng hợp khác nhau.

## 10. Harness benchmark và kiểm tra đầu ra

Một harness nên áp dụng cùng trình tự cho từng implementation.

~~~text
BENCHMARK(implementations, datasets, repetitions):
    for dataset in datasets:
        reference = trusted_result(dataset)

        for impl in implementations:
            output = run_correctness_check(impl, dataset)

            if not equivalent(output, reference):
                mark_invalid(impl, dataset)
                continue

    schedule = randomized_paired_schedule(
        implementations,
        datasets,
        repetitions
    )

    for run in schedule:
        warm_up_if_required(run.implementation, run.dataset)

        result = execute_and_measure(
            run.implementation,
            run.dataset
        )

        save_raw_measurement(
            implementation = run.implementation,
            dataset = run.dataset,
            order = run.order,
            seed = run.seed,
            metrics = result.metrics,
            output_digest = digest(result.output)
        )

    summarize_by_metric_and_dataset()
~~~

### 10.1. Oracle tham chiếu

Nếu có một implementation đơn giản nhưng đáng tin, có thể dùng nó làm oracle để kiểm tra kết quả. Oracle không nhất thiết phải nhanh vì không nằm trong phần đo hiệu năng.

Nếu không có oracle, có thể dùng:

- Property-based checks.
- Invariant của bài toán.
- Kiểm tra feasibility.
- So sánh nhiều implementation độc lập.
- Bộ test chuẩn đã được xác minh.

### 10.2. Kiểm tra ngoài vùng đo

Thời gian kiểm tra output có thể lớn hoặc khác nhau. Một cách là kiểm tra riêng trên các lần chạy correctness và lưu digest trong benchmark. Tuy nhiên, nếu sản phẩm phải serialize hoặc validate output ở mỗi lần chạy, hãy đo end-to-end với chi phí đó cho cả A và B.

### 10.3. Không benchmark kết quả sai

Một implementation trả sai phải được đánh dấu không hợp lệ cho workload đó. Không đưa thời gian của nó vào bảng xếp hạng như thể đã giải xong cùng bài toán.

Với thuật toán xấp xỉ, thay kiểm tra chính xác bằng kiểm tra quality constraint đã định trước.

## 11. Phân tích thống kê kết quả

Sau khi đo, không nên chỉ lấy trung bình rồi kết luận.

### 11.1. Mean

Mean là:

\[
\overline t=\frac1r\sum_{i=1}^{r}t_i.
\]

Nó hữu ích khi tổng chi phí qua nhiều lần chạy là mục tiêu, nhưng nhạy với ngoại lệ lớn.

### 11.2. Median

Median là trung vị. Nó ít nhạy với một số lần chạy rất chậm và thường hữu ích khi phân phối thời gian lệch.

Median không thay thế p99 nếu tail latency là mục tiêu.

### 11.3. Phân vị

p90, p95, p99 cho biết các ngưỡng latency ở phần đuôi. Cần đủ số mẫu để ước lượng phân vị cao ổn định. Ví dụ, 100 lần đo không cung cấp nhiều thông tin về p99.

### 11.4. Độ phân tán

Có thể báo:

- Standard deviation.
- Interquartile range (IQR).
- Median absolute deviation (MAD).
- Min/max như thông tin bổ sung, không phải tóm tắt duy nhất.

### 11.5. Khoảng tin cậy

Khoảng tin cậy cho mean hoặc chênh lệch paired giúp thể hiện độ không chắc chắn. Phương pháp cần phù hợp với phân phối và thiết kế:

- t-interval khi điều kiện xấp xỉ phù hợp.
- Bootstrap khi đơn vị lấy mẫu và cấu trúc phụ thuộc được xử lý đúng.
- Phương pháp phi tham số cho dữ liệu paired hoặc phân phối lệch.
- Confidence interval cho tỷ lệ hoặc phân vị bằng phương pháp chuyên biệt.

Không nên áp dụng công thức t đơn giản cho các phép đo phụ thuộc hoặc có cấu trúc cụm mà không điều chỉnh.

### 11.6. Ý nghĩa thống kê và ý nghĩa thực tiễn

Một chênh lệch có thể đạt ý nghĩa thống kê nhưng quá nhỏ để có giá trị vận hành. Ngược lại, chênh lệch có ý nghĩa thực tiễn lớn nhưng dữ liệu quá ít để kết luận chắc chắn.

Cần báo cả:

- Ước lượng chênh lệch.
- Khoảng bất định.
- Kích thước hiệu ứng.
- Ngưỡng cải thiện có ý nghĩa với sản phẩm.

## 12. Tính speedup và hiệu suất

Với thời gian A là \(T_A\), B là \(T_B\), speedup của B so với A là:

\[
S=\frac{T_A}{T_B}.
\]

- \(S>1\): B nhanh hơn A.
- \(S=1\): thời gian bằng nhau.
- \(S<1\): B chậm hơn A.

Nếu A mất 10 giây và B mất 8 giây:

\[
S=\frac{10}{8}=1{,}25.
\]

B nhanh hơn theo tỷ lệ thời gian 1,25 lần, tương ứng giảm 20% thời gian so với A.

### 12.1. Phần trăm cải thiện

Phần trăm giảm thời gian:

\[
Improvement=
\frac{T_A-T_B}{T_A}\times100\%.
\]

Với ví dụ trên:

\[
\frac{10-8}{10}\times100\%=20\%.
\]

Không nên gọi 1,25 lần là “nhanh hơn 125%” nếu muốn nói mức giảm thời gian. Hãy nêu rõ speedup và phần trăm giảm riêng.

### 12.2. Tổng hợp speedup qua nhiều workload

Nếu có nhiều dataset, không nên cộng các speedup rồi chia tùy tiện. Speedup là tỷ số; trung bình hình học thường phù hợp khi tổng hợp các tỷ số dương:

\[
G=
\left(\prod_{i=1}^{k}S_i\right)^{1/k}.
\]

Trung bình hình học đối xử cân bằng với các tỷ số nghịch đảo: cải thiện 2 lần và chậm đi 2 lần có trung bình hình học bằng 1.

Cần báo cả speedup theo từng workload vì một giá trị tổng hợp có thể che giấu hồi quy lớn ở một nhóm.

### 12.3. Trọng số theo workload

Nếu workload thực có tần suất khác nhau, có thể tính thời gian kỳ vọng theo tỷ trọng:

\[
E[T_A]=\sum_i w_iT_{A,i},
\qquad
\sum_iw_i=1.
\]

Sau đó so:

\[
S_{\mathrm{weighted}}
=
\frac{\sum_iw_iT_{A,i}}
{\sum_iw_iT_{B,i}}.
\]

Trọng số phải lấy từ workload mục tiêu và công bố trước. Không chọn trọng số sau khi thấy implementation nào có lợi.

## 13. So sánh nhiều tiêu chí

Một implementation hiếm khi tốt nhất trên mọi metric.

Ví dụ:

| Metric | A | B | C |
|---|---:|---:|---:|
| Wall time | 10 s | 8 s | 9 s |
| CPU time | 8 s | 14 s | 7 s |
| Peak memory | 2 GB | 3 GB | 1 GB |
| Output error | 0 | 0 | 0,5% |
| I/O đọc | 5 GB | 2 GB | 7 GB |

B nhanh nhất theo wall time nhưng dùng CPU và bộ nhớ nhiều hơn. C ít CPU và bộ nhớ hơn nhưng có sai số. Không thể tuyên bố một lựa chọn tốt nhất nếu chưa biết ràng buộc sản phẩm.

### 13.1. Ràng buộc cứng và mục tiêu tối ưu

Có thể định nghĩa:

- Ràng buộc cứng: output đúng, error không quá ngưỡng, memory dưới giới hạn.
- Mục tiêu: giảm wall time hoặc chi phí.
- Metric phụ: CPU, I/O, energy, tail latency.

Đầu tiên loại các phương án vi phạm ràng buộc; sau đó so mục tiêu trong nhóm hợp lệ.

### 13.2. Pareto frontier

Một phương án bị trội (dominated) nếu có phương án khác không kém ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Các phương án không bị trội tạo thành Pareto frontier. Người thiết kế chọn trên frontier dựa theo yêu cầu ứng dụng.

### 13.3. Chuẩn hóa metric

Nếu tổng hợp nhiều metric có đơn vị khác nhau, cần chuẩn hóa và nêu trọng số. Ví dụ, giây, byte và joule không thể cộng trực tiếp.

Một điểm tổng hợp duy nhất có thể hữu ích cho quyết định cụ thể, nhưng phải giữ bảng metric gốc để người đọc kiểm tra trade-off.

## 14. Benchmark thuật toán song song

So sánh implementation tuần tự và song song cần làm rõ số worker, số lõi và loại speedup.

### 14.1. Speedup theo số processor

Với thời gian tuần tự \(T_1\) và thời gian trên \(P\) processor \(T_P\):

\[
S_P=\frac{T_1}{T_P}.
\]

Hiệu suất song song:

\[
E_P=\frac{S_P}{P}.
\]

Nếu \(S_P=6\) trên 8 lõi:

\[
E_P=0{,}75.
\]

Hiệu suất 75% cho biết speedup đạt được bằng 75% mức tuyến tính lý tưởng theo định nghĩa này.

### 14.2. So sánh cùng tài nguyên

Cần ghi số lõi thực sự được phép sử dụng, CPU quota, thread count và affinity. Một chương trình chạy 16 thread trên máy 16 lõi không thể so trực tiếp với chương trình chỉ được cấp 4 lõi nếu mục tiêu là so implementation.

### 14.3. Work và span

Một thuật toán song song có thể có tổng work lớn hơn nhưng span nhỏ hơn. Wall time có thể giảm trong khi CPU time tăng.

Do đó, nên báo:

- Wall time.
- CPU time hoặc total work proxy.
- Số worker.
- Speedup và efficiency.
- Memory và communication overhead.

### 14.4. Oversubscription

Tạo nhiều thread hơn số lõi có thể làm tăng context switching, contention và memory pressure. Hãy đo số thread như một biến thí nghiệm, không mặc định nhiều thread luôn tốt.

## 15. Benchmark I/O và thuật toán ngoài bộ nhớ

Khi dữ liệu lớn hơn RAM, thời gian có thể bị chi phối bởi I/O.

### 15.1. Cùng trạng thái dữ liệu

Một implementation đọc dữ liệu từ cache của hệ điều hành còn implementation kia đọc từ đĩa sẽ có lợi thế không công bằng.

Cần định nghĩa rõ cold-cache, warm-cache hoặc mixed-cache và áp dụng cùng quy trình.

### 15.2. Cùng định dạng và tiền xử lý

Nếu A phải parse JSON còn B nhận dữ liệu nhị phân đã parse, benchmark end-to-end không cùng phạm vi.

Có thể đo riêng:

- Parse/deserialize.
- Tiền xử lý.
- Kernel.
- Serialize/ghi kết quả.
- End-to-end.

### 15.3. Đếm byte và thao tác I/O

Ngoài thời gian, đo byte đọc/ghi, số request, page fault và số lần truy cập đĩa. Một thuật toán có wall time thấp trong cache nóng có thể rất tốn I/O khi chạy trên dataset lớn.

## 16. Những nguồn sai lệch thường gặp

- **Đầu vào khác nhau:** mỗi implementation nhận dataset hoặc seed khác.
- **Chất lượng khác nhau:** một phương án trả kết quả gần đúng hơn nhưng được so như kết quả chính xác.
- **Build không tương đương:** khác debug/release hoặc compiler flags.
- **Phạm vi đo khác nhau:** một bên tính setup, bên kia chỉ tính kernel.
- **Thứ tự cố định:** implementation chạy sau hưởng lợi cache hoặc bị ảnh hưởng nhiệt.
- **Warm-up không đều:** JIT hoặc lazy initialization chỉ được xử lý ở một bên.
- **Tải nền thay đổi:** CPU, RAM hoặc I/O bị tác vụ khác chiếm dụng.
- **Chọn lọc lần chạy:** loại các lần chậm của phương án mình thích mà không có quy tắc định trước.
- **Chỉ báo cáo best time:** thời gian tốt nhất thường không đại diện hiệu năng ổn định.
- **Đo quá ngắn:** overhead của timer và scheduler chiếm tỷ trọng lớn.
- **Quá ít lần lặp:** phân vị và khoảng tin cậy không ổn định.
- **Sai đơn vị:** trộn ms với s, MB với MiB hoặc byte với phần tử.
- **Không kiểm tra kết quả:** benchmark nhanh nhưng trả sai.
- **Không ghi phiên bản:** không tái lập được compiler, thư viện hoặc dataset.
- **Tối ưu riêng cho benchmark:** code nhận diện input benchmark và đi theo đường đặc biệt không đại diện sản phẩm.
- **Chỉ chọn workload thuận lợi:** bỏ các nhóm đầu vào khiến implementation kém.
- **Gộp metric không có trọng số hợp lý:** một điểm tổng hợp che mất trade-off.

## 17. Quy trình benchmark công bằng

Một quy trình thực hành có thể dùng cho cả thuật toán và implementation:

1. Viết hợp đồng chức năng và điều kiện đúng.
2. Xác định các implementation cần so sánh.
3. Chốt metric chính, metric phụ và ngưỡng chất lượng.
4. Chọn dataset và workload đại diện.
5. Bao phủ kích thước, phân phối và trường hợp biên.
6. Tạo dữ liệu cố định hoặc lưu seed và checksum.
7. Xác nhận mọi implementation trả kết quả hợp lệ.
8. Cố định phần cứng, phần mềm và giới hạn tài nguyên.
9. Quyết định đo cold-start, warm-state hay cả hai.
10. Xác định warm-up và số lần lặp trước khi xem kết quả.
11. Dùng thứ tự ngẫu nhiên hoặc paired blocks.
12. Lưu từng phép đo thô cùng metadata.
13. Tính mean, median, phân vị và độ phân tán phù hợp.
14. Ước lượng khoảng bất định cho chênh lệch.
15. Tính speedup theo từng workload và cách tổng hợp đã định trước.
16. Kiểm tra CPU, memory, I/O và chất lượng để giải thích trade-off.
17. Phân tích trường hợp hồi quy hoặc ngoại lệ.
18. Lưu script, dataset, cấu hình và kết quả để tái lập.
19. Viết kết luận có điều kiện theo workload và metric.

### 17.1. Checklist trước khi chạy

| Câu hỏi | Điều kiện đạt |
|---|---|
| Cùng bài toán? | Hợp đồng chức năng giống nhau |
| Cùng chất lượng? | Cùng ngưỡng đúng/sai hoặc sai số |
| Cùng input? | Dataset, seed và thứ tự yêu cầu được kiểm soát |
| Cùng môi trường? | Phần cứng, build và giới hạn tương đương |
| Cùng phạm vi đo? | Setup, I/O, kernel được tính nhất quán |
| Có lặp? | Số lần lặp được xác định trước |
| Có kiểm soát thứ tự? | Randomized hoặc paired schedule |
| Có dữ liệu thô? | Lưu từng phép đo và metadata |
| Có bất định? | Báo phân phối/khoảng tin cậy phù hợp |
| Có tái lập? | Lưu script, phiên bản, cấu hình và seed |

## 18. Ví dụ: so sánh hai thuật toán sắp xếp

Giả sử so sánh Quick Sort và Merge Sort trên cùng kiểu mảng số nguyên.

### 18.1. Hợp đồng

Cả hai phải:

- Nhận cùng mảng đầu vào.
- Trả mảng chứa đúng các phần tử ban đầu.
- Sắp xếp theo thứ tự tăng dần.
- Không làm mất hoặc nhân đôi phần tử.
- Xử lý phần tử trùng lặp.
- Tuân thủ cùng quy tắc về sửa đổi mảng đầu vào.

### 18.2. Workload

Dùng cùng bộ dataset cho cả hai:

- Mảng ngẫu nhiên.
- Mảng tăng dần.
- Mảng giảm dần.
- Mảng nhiều giá trị trùng.
- Mảng gần như đã sắp xếp.
- Kích thước nhỏ, vừa và lớn.

Ghi seed, kích thước và checksum của từng dataset.

### 18.3. Metric

Đo:

- Wall time.
- Peak memory.
- Số phép so sánh nếu instrumentation không làm méo phép đo.
- Số lần ghi hoặc di chuyển phần tử nếu cần phân tích.
- Thời gian end-to-end nếu API có copy input.

Instrumentation làm tăng overhead, nên có thể chạy riêng để phân tích hành vi và chạy bản không instrumentation để đo hiệu năng.

### 18.4. Diễn giải

Nếu Quick Sort nhanh hơn trên mảng ngẫu nhiên nhưng chậm hơn nhiều trên mảng đã sắp xếp do chọn pivot kém, kết luận phải nêu phụ thuộc workload. Không nên chỉ lấy mảng ngẫu nhiên rồi tuyên bố Quick Sort luôn nhanh hơn.

## 19. Ví dụ: so sánh hai bộ ước lượng gần đúng

Giả sử A và B ước lượng số phần tử phân biệt trong luồng dữ liệu.

A dùng bộ nhớ lớn và sai số nhỏ; B dùng bộ nhớ nhỏ hơn nhưng sai số cao hơn.

### 19.1. Cùng tiêu chí chất lượng

Chọn một ngưỡng sai số tương đối, ví dụ:

\[
P\left(
\frac{|\widehat N-N|}{N}\le\varepsilon
\right)\ge1-\delta.
\]

Cả hai phải được đánh giá với cùng \(\varepsilon,\delta\), hoặc phải trình bày đường trade-off error–memory–time.

### 19.2. Nhiều seed và workload

Với mỗi dataset, chạy nhiều seed độc lập. Đo:

- Sai số tuyệt đối và tương đối.
- Tỷ lệ lần vượt ngưỡng.
- Thời gian cập nhật mỗi phần tử.
- Bộ nhớ đỉnh.
- Chi phí tổng hợp hoặc merge sketch nếu phân tán.

### 19.3. Không chỉ so sai số trung bình

Một bộ ước lượng có thể có sai số trung bình nhỏ nhưng một số seed cho sai số rất lớn. Cần xem phân vị, xác suất vượt ngưỡng và cận lý thuyết nếu có.

## 20. Diễn giải kết quả và giới hạn kết luận

Một benchmark chỉ hỗ trợ kết luận trong phạm vi workload, môi trường và metric đã đo.

### 20.1. Kết luận có điều kiện

Thay vì nói “B nhanh hơn A”, hãy viết:

“Trên các workload X, Y và Z, với cấu hình máy M và ngưỡng chất lượng Q, B có median wall time thấp hơn A khoảng r%; p95 latency và peak memory thay đổi như sau...”

Cách viết này giúp người đọc biết kết luận áp dụng ở đâu.

### 20.2. Không suy rộng quá mức

Một kết quả trên \(n=10^5\) không tự dự báo chính xác hành vi ở \(n=10^9\). Cần nhiều kích thước và xem xu hướng.

Benchmark cũng không thay thế phân tích tiệm cận. Phân tích lý thuyết giải thích tăng trưởng khi \(n\) lớn; đo thực nghiệm cho biết hằng số, cache, compiler và overhead trong môi trường cụ thể.

### 20.3. Hiệu năng không đồng nghĩa chất lượng tổng thể

Một implementation có thể nhanh hơn nhưng khó bảo trì, tiêu thụ nhiều năng lượng, tăng rủi ro lỗi hoặc vi phạm ràng buộc tài nguyên. Các yếu tố đó cần được đưa vào quyết định nếu chúng thuộc mục tiêu hệ thống.

## 21. Bài tập tự kiểm tra

1. Vì sao hai implementation phải có cùng hợp đồng chức năng trước khi so tốc độ?
2. Phân biệt so sánh thuật toán và so sánh implementation.
3. Nêu bốn thành phần nên có trong hợp đồng chức năng.
4. Vì sao một thuật toán xấp xỉ phải được so ở cùng mức chất lượng?
5. Nêu các loại workload nên có khi benchmark thuật toán sắp xếp.
6. Phân biệt wall-clock time và CPU time.
7. Khi nào throughput phù hợp hơn latency?
8. Vì sao mean có thể che giấu tail latency?
9. Warm-up có tác dụng gì và khi nào không nên loại chi phí cold-start?
10. Vì sao phải kiểm soát trạng thái cache?
11. Paired experiment giảm loại biến thiên nào?
12. Tại sao dùng cùng seed chưa chắc tạo ra cùng chuỗi random value?
13. Vì sao cần ngẫu nhiên hóa thứ tự chạy A/B?
14. Nêu các thông tin môi trường cần lưu để tái lập benchmark.
15. Định nghĩa speedup và phần trăm giảm thời gian.
16. Vì sao trung bình hình học phù hợp để tổng hợp các speedup dương?
17. Khi nào cần báo CPU time, memory và I/O cùng wall time?
18. Một implementation có wall time thấp nhưng trả kết quả sai có được xem là tốt hơn không?
19. Vì sao benchmark trên một kích thước duy nhất không đủ để suy rộng?
20. Viết một kết luận benchmark có điều kiện theo workload, metric và cấu hình.

**Đáp án gợi ý**

1. Nếu chức năng khác nhau, thời gian đo không đại diện cùng lượng công việc.
2. So sánh thuật toán thay đổi phương pháp giải; so sánh implementation thay đổi cách hiện thực hoặc cấu hình.
3. Miền input, định dạng output, trường hợp biên, quy tắc lỗi, thứ tự, độ chính xác và ràng buộc.
4. Phương án có thể nhanh hơn chỉ vì trả kết quả kém chính xác hơn.
5. Ngẫu nhiên, đã sắp xếp, đảo ngược, nhiều phần tử trùng, gần sắp xếp và nhiều kích thước.
6. Wall time là thời gian tường; CPU time là tổng thời gian CPU sử dụng.
7. Throughput khi mục tiêu là số đơn vị hoàn thành trong một khoảng thời gian; latency khi quan tâm thời gian của từng yêu cầu.
8. Một số ít yêu cầu rất chậm có thể bị mean che khuất.
9. Warm-up khởi tạo runtime, JIT, thư viện và cache; cold-start vẫn phải đo nếu sản phẩm cần phản ánh lần chạy đầu.
10. Cache nóng/lạnh làm thay đổi thời gian truy cập dữ liệu.
11. Khác biệt độ khó input hoặc block workload giữa các lần chạy.
12. Hai implementation có thể tiêu thụ số lượng random value khác nhau.
13. Tránh gắn implementation với một trạng thái máy thuận lợi hoặc bất lợi.
14. CPU, RAM, OS, compiler, flags, thư viện, thread count, quota, dataset và seed.
15. \(S=T_A/T_B\); phần trăm giảm thời gian là \((T_A-T_B)/T_A\times100\%\).
16. Nó tổng hợp các tỷ số và xử lý đối xứng các tỷ số nghịch đảo.
17. Khi mục tiêu gồm chi phí tài nguyên, khả năng mở rộng hoặc hiệu năng ngoài bộ nhớ.
18. Không; kết quả phải hợp lệ theo cùng hợp đồng và ngưỡng chất lượng.
19. Hằng số, cache, phân phối và giới hạn tài nguyên có thể thay đổi theo kích thước.
20. Nêu workload, phần cứng/phần mềm, metric, cách lặp, chênh lệch, độ bất định và giới hạn suy rộng.

## 22. Ghi nhớ

So sánh công bằng bắt đầu từ cùng bài toán, cùng semantics, cùng mức chất lượng và cùng workload. Sau đó mới có ý nghĩa khi so thời gian, bộ nhớ, throughput, latency, CPU, I/O hoặc năng lượng.

Một benchmark đáng tin cần cố định và ghi lại môi trường, kiểm soát warm-up và cache, lặp đủ số lần, ngẫu nhiên hóa thứ tự hoặc dùng paired design, lưu dữ liệu thô và báo độ không chắc chắn. Speedup phải được tính theo định nghĩa rõ ràng; khi tổng hợp nhiều workload, phải công bố cách gán trọng số.

Kết luận cuối cùng luôn có điều kiện: implementation nào tốt hơn, trên workload nào, theo metric nào, ở mức chất lượng nào và trong cấu hình nào. Phân tích tiệm cận giải thích xu hướng tăng trưởng; thực nghiệm đo chi phí thực tế. Dùng cả hai giúp tránh nhầm một lần chạy nhanh thành bằng chứng tổng quát.
