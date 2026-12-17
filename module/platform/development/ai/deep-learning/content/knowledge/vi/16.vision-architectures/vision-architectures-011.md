# Phân tích đánh đổi giữa độ chính xác, latency và bộ nhớ trên thiết bị đích

> **Học phần:** **AI_DEEP_LEARNING** — chương **Kiến trúc thị giác**. Một mô hình thị giác tốt không chỉ có accuracy cao trên máy huấn luyện. Khi triển khai lên điện thoại, camera thông minh, máy tính biên hoặc máy chủ GPU, mô hình phải đáp ứng đồng thời chất lượng dự đoán, thời gian phản hồi và giới hạn bộ nhớ của thiết bị. Bài học xây dựng cách **phân tích đánh đổi giữa độ chính xác, latency và bộ nhớ trên thiết bị đích**, từ xác định ràng buộc, đo benchmark đúng workload đến lựa chọn điểm cân bằng bằng Pareto frontier và thực nghiệm có kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển yêu cầu triển khai thành các ngưỡng đo được về chất lượng, latency, bộ nhớ, throughput và năng lượng.
2. Phân biệt model size, số tham số, FLOPs/MACs, latency, throughput, peak memory và footprint của tiến trình.
3. Giải thích vì sao mô hình ít tham số hoặc FLOPs thấp chưa chắc chạy nhanh hơn trên thiết bị cụ thể.
4. Đo latency p50/p95/p99 và peak memory trên đúng thiết bị, input shape, batch size, precision và runtime dự kiến.
5. Phân tích ảnh hưởng của resolution, width/depth, quantization, pruning, distillation và operator optimization.
6. Dùng Pareto frontier và ràng buộc SLA để chọn mô hình phù hợp thay vì chỉ xếp hạng theo một metric.
7. Thiết kế thí nghiệm so sánh công bằng, kiểm tra chất lượng sau tối ưu và báo cáo các giới hạn triển khai.
8. Xây dựng một benchmark PyTorch có thể tái lập cho batch=1 và batch lớn.

## 2. Bài toán triển khai: chất lượng phải đi cùng giới hạn thiết bị

Trong huấn luyện, ta thường tập trung vào loss và metric trên validation. Trong triển khai, một mô hình còn phải thỏa các giới hạn như:

- **Chất lượng:** accuracy, macro-F1, recall lớp quan trọng, mAP, Dice/IoU hoặc metric phù hợp nhiệm vụ.
- **Latency:** thời gian phản hồi của một ảnh hoặc request, thường quan tâm p50 và p95/p99.
- **Bộ nhớ:** model weights, activation, workspace, input/output và runtime phải nằm trong RAM/VRAM khả dụng.
- **Throughput:** số ảnh hoặc request xử lý mỗi giây ở batch/concurrency dự kiến.
- **Năng lượng và nhiệt:** công suất, năng lượng mỗi inference, throttling khi chạy lâu.
- **Kích thước artifact:** dung lượng file model, chi phí tải xuống, lưu trữ và cập nhật.
- **Độ tin cậy:** tỷ lệ lỗi, timeout, fallback CPU, sai lệch đầu ra giữa các runtime và độ ổn định theo thời gian.

Một cấu hình chỉ có ý nghĩa khi được đánh giá trong điều kiện thiết bị và workload cụ thể. Model nhanh trên GPU server có thể chậm trên CPU điện thoại; một mô hình nhỏ theo số tham số có thể dùng operator không được NPU hỗ trợ và phải fallback về CPU.

### 2.1. Biến yêu cầu sản phẩm thành ràng buộc

Ví dụ một camera edge cần phân loại ảnh:

| Thuộc tính | Ràng buộc giả định |
| --- | --- |
| Input | RGB 224×224 |
| Batch | 1, xử lý từng frame |
| Chất lượng | Macro-F1 validation tối thiểu 0,90 |
| Latency | p95 không quá 35 ms |
| Bộ nhớ tăng thêm | Không quá 300 MiB |
| Artifact | Không quá 40 MiB |
| Runtime | CPU hoặc NPU trên thiết bị đích |
| Hoạt động | Liên tục trong môi trường có giới hạn nhiệt |

Các con số trên chỉ minh họa cách viết yêu cầu, không phải tiêu chuẩn chung. Một hệ thống offline có thể ưu tiên throughput và chấp nhận latency cao; một ứng dụng tương tác có thể ưu tiên p95/p99; thiết bị pin cần xem năng lượng trên mỗi ảnh.

### 2.2. Hard constraints và soft objectives

**Hard constraint** là điều kiện bắt buộc: ví dụ p95 latency phải nhỏ hơn 35 ms, peak memory phải dưới 300 MiB, recall lớp nguy hiểm phải trên 0,95. Mô hình vi phạm một ràng buộc cứng không thể được chọn chỉ vì accuracy trung bình cao.

**Soft objective** là đại lượng muốn cải thiện sau khi đã đáp ứng ràng buộc: ví dụ giảm thêm latency, tăng chất lượng, giảm năng lượng hoặc artifact size.

Quy trình thực tế nên:

1. Loại các phương án vi phạm yêu cầu bắt buộc.
2. So sánh các phương án còn khả thi trên nhiều mục tiêu.
3. Xem xét chi phí vận hành và độ ổn định.
4. Chọn một cấu hình và xác nhận trên test độc lập theo protocol đã khóa.

Không gộp mọi đại lượng thành một điểm số duy nhất ngay từ đầu nếu một ngưỡng chất lượng hoặc an toàn là bắt buộc.

## 3. Phân biệt các đại lượng hiệu năng

| Đại lượng | Đo điều gì? | Không đại diện trực tiếp cho |
| --- | --- | --- |
| Accuracy/F1/mAP/Dice | Chất lượng dự đoán | Tốc độ hoặc bộ nhớ |
| Parameter count | Số phần tử tham số | Tổng artifact hoặc peak RAM |
| Model file size | Dung lượng file được lưu | Bộ nhớ runtime |
| MACs/FLOPs | Lượng phép tính ước lượng | Latency thực trên mọi phần cứng |
| Latency | Thời gian hoàn thành một đơn vị request/batch | Throughput ở concurrency khác |
| Throughput | Số đơn vị xử lý trong một giây | Latency của từng request |
| Peak memory | Mức bộ nhớ cao nhất theo protocol | Bộ nhớ model-only nếu gồm runtime/workspace |
| Energy/inference | Năng lượng cho một đơn vị công việc | Công suất tức thời hoặc nhiệt độ đơn lẻ |

### 3.1. Số tham số và kích thước weights

Nếu model có \(P\) tham số và mỗi phần tử chiếm \(b\) byte:

\[
S_{\mathrm{weights}}\approx P\cdot b.
\]

Ví dụ 10 triệu tham số FP32 cần xấp xỉ 40 MB theo đơn vị thập phân, tương đương khoảng 38,1 MiB. Nếu lưu FP16, raw weights xấp xỉ một nửa.

Nhưng file model còn có thể chứa buffers, metadata, scale/zero-point khi quantization và cấu trúc serialization. Model runtime có thể nạp thêm context, kernel workspace và activation. Vì vậy cần đo cả **artifact size** và **memory khi chạy**.

### 3.2. MACs/FLOPs và latency

Một convolution có MACs gần bằng:

\[
\mathrm{MACs}=H_oW_oC_oK_hK_wC_i
\]

với convolution chuẩn, bỏ qua bias. Nếu quy ước một MAC gồm một phép nhân và một phép cộng thì FLOPs thường được ước lượng bằng \(2\times\mathrm{MACs}\). Công cụ khác nhau có thể báo MACs hoặc FLOPs, vì vậy phải ghi quy ước.

MACs thấp có thể giúp giảm lượng tính toán, nhưng latency còn phụ thuộc:

- kernel có được tối ưu cho CPU/GPU/NPU không;
- memory access và cache;
- operator fusion và tensor layout;
- batch size, concurrency và input shape;
- runtime, driver và compiler;
- overhead gọi operator và chuyển dữ liệu giữa CPU/accelerator.

Một mạng có nhiều phép toán nhỏ, rời rạc có thể chậm hơn mạng có nhiều phép toán lớn nhưng được accelerator tối ưu tốt.

### 3.3. Bộ nhớ activation

Với một feature map có shape \(B\times C\times H\times W\), dtype chiếm \(b\) byte/phần tử, dung lượng tensor xấp xỉ:

\[
M_{\mathrm{activation}}=BCHWb.
\]

Ví dụ activation \(1\times64\times112\times112\) FP16 cần:

\[
1\times64\times112\times112\times2
=1\,605\,632\ \text{bytes}\approx1,53\ \text{MiB}.
\]

Một mạng có nhiều feature maps đồng thời hoặc cần workspace có thể dùng nhiều memory hơn raw weights. Batch size và input resolution làm activation tăng nhanh; với ảnh, tăng cả chiều cao và chiều rộng gấp đôi làm số phần tử không gian tăng khoảng bốn lần.

## 4. Latency và throughput phải đo theo workload thật

### 4.1. Latency của một ảnh

Với ứng dụng camera hoặc mobile, batch=1 thường là trường hợp quan trọng. Nên đo latency cho từng request hoặc từng ảnh với:

- input shape và preprocessing đúng;
- model ở eval mode;
- inference không xây autograd graph;
- warmup trước đo steady-state;
- đồng bộ accelerator đúng ranh giới;
- đủ số lần lặp để ước lượng p50/p95/p99.

Latency có thể bao gồm nhiều thành phần:

\[
T_{\mathrm{end-to-end}}=
T_{\mathrm{decode}}+
T_{\mathrm{preprocess}}+
T_{\mathrm{transfer}}+
T_{\mathrm{model}}+
T_{\mathrm{postprocess}}+
T_{\mathrm{queue}}.
\]

Nếu chỉ tối ưu forward nhưng preprocessing chiếm phần lớn tổng thời gian, lợi ích người dùng nhận được sẽ nhỏ.

### 4.2. Throughput và batching

Với batch \(B\) hoàn thành trong thời gian \(t_B\):

\[
\mathrm{throughput}=\frac{B}{t_B}.
\]

Batch lớn thường cải thiện khả năng sử dụng accelerator và throughput, nhưng latency của batch tăng và memory cao hơn. Với online inference, request đầu tiên có thể phải chờ batch đầy hoặc hết thời gian gom batch. Vì vậy phải báo latency theo request, không lấy batch latency chia B rồi gọi đó là request latency.

### 4.3. Tail latency

Mean latency có thể che khuất những request rất chậm. Nên báo:

- p50: latency điển hình;
- p95: latency mà khoảng 95% request không vượt quá trong mẫu đo;
- p99: tail latency;
- số request đo, thời lượng, concurrency và tỷ lệ timeout/error.

Nếu yêu cầu sản phẩm đặt p95 dưới một ngưỡng, không chọn model chỉ vì mean đạt yêu cầu. Cần benchmark ở tải đại diện và bao gồm queueing.

### 4.4. Cold start và steady state

Cold start bao gồm khởi tạo process, load model, tạo runtime context, compile hoặc nạp engine. Steady-state đo sau warmup khi hệ thống đã sẵn sàng.

Ứng dụng mở liên tục có thể quan tâm steady-state nhiều hơn; ứng dụng mobile khởi chạy thường xuyên, serverless hoặc camera vừa bật cần quan tâm cold-start. Báo riêng hai số thay vì trộn chúng vào một trung bình.

## 5. Bộ nhớ: weights chỉ là một phần

### 5.1. Tổng footprint inference

Bộ nhớ thực tế có thể gồm:

1. Weights và buffers của model.
2. Activation và tensor trung gian.
3. Input/output buffers.
4. Workspace của convolution, attention hoặc backend library.
5. Runtime/context của framework hoặc NPU delegate.
6. Bộ nhớ cho preprocessing/postprocessing.
7. Memory allocator, cache và vùng reserved.
8. Các model hoặc service khác đang chạy cùng tiến trình.

Vì thế, model file 30 MiB không có nghĩa thiết bị chỉ cần 30 MiB RAM.

### 5.2. CPU RAM và GPU memory

Với PyTorch CPU, RSS của tiến trình là một chỉ số hữu ích nhưng bao gồm cả framework, thư viện và dữ liệu khác. Với CUDA, cần phân biệt:

- allocated: bộ nhớ tensor đang dùng qua allocator của PyTorch;
- reserved: vùng allocator đã lấy từ CUDA để tái sử dụng;
- peak allocated/reserved: mức cao nhất kể từ lần reset peak;
- tổng VRAM theo hệ thống: có thể bao gồm allocation ngoài PyTorch và tiến trình khác.

Khi báo memory, ghi rõ model đã nạp trước hay sau khi reset peak, input/batch nào được dùng và workload có bao gồm preprocessing hay không.

### 5.3. Memory theo resolution và batch

Với CNN, activation thường phụ thuộc trực tiếp vào \(B,C,H,W\). Tăng resolution từ 224×224 lên 448×448 giữ nguyên số tham số nhưng tăng diện tích không gian lên bốn lần ở cùng số channels. Điều đó có thể làm peak activation và compute tăng đáng kể.

Do đó, một backbone phù hợp ở 224×224 có thể vượt giới hạn memory ở 448×448. Đừng chỉ báo bộ nhớ khi chạy dummy input nhỏ hơn workload production.

## 6. Đường biên Pareto: chọn phương án không bị trội

Giả sử mỗi cấu hình có ba mục tiêu:

- maximize quality \(Q\);
- minimize latency \(L\);
- minimize memory \(M\).

Một cấu hình A **trội Pareto** cấu hình B nếu A không kém B ở tất cả mục tiêu và tốt hơn B ít nhất một mục tiêu:

\[
Q_A\ge Q_B,\quad L_A\le L_B,\quad M_A\le M_B
\]

và ít nhất một bất đẳng thức là nghiêm. Cấu hình không bị cấu hình khác trội được gọi là **Pareto-optimal** trong tập ứng viên đã đo.

### 6.1. Ví dụ bảng Pareto giả định

Các số sau chỉ minh họa. Quality là macro-F1, latency là p95 batch=1 trên cùng thiết bị, memory là peak RAM/accelerator theo cùng protocol.

| Model | Macro-F1 ↑ | p95 latency (ms) ↓ | Peak memory (MiB) ↓ |
| --- | ---: | ---: | ---: |
| A | 0,94 | 42 | 410 |
| B | 0,92 | 24 | 260 |
| C | 0,90 | 18 | 180 |
| D | 0,91 | 30 | 320 |
| E | 0,93 | 45 | 450 |

- D bị B trội: B có F1 cao hơn, latency thấp hơn và memory thấp hơn.
- E bị A trội: A có F1 cao hơn, latency thấp hơn và memory thấp hơn.
- A, B và C thể hiện các điểm cân bằng khác nhau; không có một cấu hình thắng cả ba mục tiêu.
- Nếu yêu cầu p95 ≤ 30 ms và memory ≤ 300 MiB, chỉ B và C khả thi trong bảng giả định. Nếu quality tối thiểu là 0,91, B được chọn trong hai phương án này.

Pareto frontier phụ thuộc tập cấu hình đã khảo sát. Một điểm Pareto-optimal trong bảng nhỏ chưa chắc tối ưu toàn cục; có thể còn cấu hình chưa thử tốt hơn.

### 6.2. Vẽ và đọc Pareto frontier

Với hai mục tiêu, có thể vẽ quality theo latency, dùng màu hoặc kích thước điểm để biểu diễn memory. Với ba mục tiêu, có thể dùng biểu đồ 3D hoặc các biểu đồ cặp. Khi nhiều điểm, bảng có thể dễ kiểm tra hơn.

Điểm quan trọng không phải hình vẽ đẹp mà là phát hiện:
- phương án nào bị trội;
- phần quality phải đánh đổi để giảm latency;
- chi phí memory tăng thêm có mang lại chất lượng đủ đáng kể;
- vùng nào thỏa ràng buộc sản phẩm.

### 6.3. Weighted score có thể hữu ích nhưng phải cẩn thận

Có thể chuẩn hóa mục tiêu và tạo score tổng:

\[
S=w_Q\widetilde Q-w_L\widetilde L-w_M\widetilde M,
\]

trong đó các trọng số phản ánh ưu tiên. Tuy nhiên, kết quả phụ thuộc cách chuẩn hóa và trọng số. Một score cao không nên cho phép vi phạm hard constraints như memory vượt dung lượng thiết bị hoặc recall lớp nguy hiểm thấp hơn ngưỡng.

Thực hành an toàn hơn là **lọc khả thi trước**, rồi dùng Pareto hoặc weighted score để chọn trong tập khả thi.

## 7. Những cách làm mô hình nhẹ và nhanh

Không có kỹ thuật tối ưu duy nhất. Mỗi kỹ thuật thay đổi một phần của hệ thống và có thể tác động khác nhau tới chất lượng, latency, memory, artifact và năng lượng.

### 7.1. Chọn kiến trúc phù hợp thiết bị

Các họ kiến trúc thị giác có định hướng khác nhau:

| Họ kiến trúc | Ý tưởng | Tradeoff cần kiểm tra |
| --- | --- | --- |
| CNN truyền thống như VGG | Conv dày đặc, feature hierarchy đơn giản | Dễ hiểu nhưng có thể nhiều tham số/compute |
| Residual CNN như ResNet | Skip connection hỗ trợ mạng sâu | Hiệu quả chất lượng tốt, latency phụ thuộc depth/width |
| MobileNet | Depthwise separable convolution | Giảm MACs, nhưng tốc độ phụ thuộc kernel hỗ trợ trên thiết bị |
| ShuffleNet | Grouped/depthwise convolution và channel shuffle | Nhẹ về tính toán, operator support và memory access quan trọng |
| EfficientNet family | Cân bằng depth, width và resolution | Compound scaling có ích nhưng phải benchmark đúng variant |
| Vision Transformer | Attention và patch/token representation | Compute/memory phụ thuộc token count và attention implementation |

Tên gọi “mobile” hoặc “efficient” không bảo đảm nhanh trên mọi thiết bị. Cần benchmark model đã export bằng runtime thực tế, vì operator fallback hoặc layout conversion có thể làm mất lợi thế thiết kế.

### 7.2. Giảm resolution

Giảm input resolution thường giảm compute và activation memory mạnh, nhưng có thể làm mất chi tiết nhỏ. Ví dụ 224×224 xuống 160×160 giảm số pixel còn:

\[
\frac{160^2}{224^2}\approx0{,}51.
\]

Số pixel giảm gần một nửa, nhưng latency không nhất thiết giảm đúng 49% vì overhead cố định, operator và memory bandwidth. Chất lượng có thể giảm nhiều hơn nếu nhãn phụ thuộc vật thể nhỏ hoặc biên mảnh.

Cần đánh giá theo kích thước đối tượng, nhóm lớp và điều kiện ánh sáng; không chỉ nhìn metric trung bình.

### 7.3. Giảm width hoặc depth

- Giảm channels làm giảm tham số và MACs của convolution, đặc biệt khi giảm cả input/output channels.
- Giảm số block/tầng có thể giảm compute và memory, nhưng làm mất biểu diễn.
- Dùng classifier head nhỏ hoặc global average pooling có thể giảm mạnh parameter count nếu head fully connected lớn.
- Pruning block/channel cần fine-tune hoặc retraining tùy phương pháp.

Thay đổi kiến trúc nên được so sánh với pretrained initialization nếu điều kiện cho phép, đồng thời ghi rõ model được huấn luyện lại hay fine-tune.

### 7.4. Quantization

Quantization biểu diễn weights và/hoặc activation bằng số bit thấp hơn, ví dụ INT8 thay FP32. Lợi ích tiềm năng:

- giảm artifact size và memory weights;
- tăng tốc trên CPU/NPU có hỗ trợ integer kernels;
- giảm băng thông memory và năng lượng.

Tradeoff:
- sai số lượng tử hóa có thể làm giảm quality;
- một số operator hoặc shape không được backend hỗ trợ, dẫn tới fallback;
- activation quantization cần calibration hoặc QAT;
- một số layer nhạy số học có thể cần giữ precision cao hơn;
- runtime có thể cần scale/zero-point và packing metadata.

**Post-training quantization (PTQ)** dùng dữ liệu calibration đại diện để xác định scale/range sau khi huấn luyện. **Quantization-aware training (QAT)** mô phỏng hiệu ứng lượng tử hóa trong training để model thích nghi. Chọn phương pháp theo quality loss và khả năng triển khai của backend.

Không mặc định dynamic quantization tăng tốc Conv2d; hỗ trợ phụ thuộc operator/backend. Với CNN, cần kiểm tra static quantization hoặc QAT theo runtime mục tiêu.

### 7.5. Pruning

- **Unstructured pruning:** đặt một số trọng số riêng lẻ về 0. Có thể giảm số nonzero nhưng nếu phần cứng/runtime không hỗ trợ sparse kernel hiệu quả, latency không giảm.
- **Structured pruning:** loại channel, filter, head hoặc block. Tensor nhỏ hơn và thường dễ tận dụng kernel dense chuẩn, nhưng có thể giảm quality nhiều hơn nếu pruning không tốt.
- **Iterative pruning + fine-tuning:** loại dần, fine-tune để phục hồi chất lượng.

Sparsity phần trăm cao không tự động đồng nghĩa tốc độ cao. Cần kiểm tra định dạng sparse, pattern hỗ trợ và runtime thực.

### 7.6. Knowledge distillation

Một teacher lớn tạo soft targets hoặc feature guidance để student nhỏ học. Distillation có thể giúp student giữ quality tốt hơn so với train từ đầu cùng kích thước.

Một mục tiêu tổng quát:

\[
L_{\mathrm{student}}
=\alpha L_{\mathrm{task}}
+(1-\alpha)T^2
D_{\mathrm{KL}}\big(
p_{\mathrm{teacher}}^{(T)}
\Vert p_{\mathrm{student}}^{(T)}
\big),
\]

trong đó \(T\) là temperature và \(\alpha\) cân bằng loss nhãn với loss distillation. Công thức cụ thể phụ thuộc cách định nghĩa logits/probabilities và reduction. Teacher không cần chạy ở inference nếu chỉ dùng trong huấn luyện; sản phẩm cuối chỉ triển khai student.

### 7.7. Mixed precision và operator optimization

FP16/BF16 có thể giảm memory và tăng tốc trên phần cứng hỗ trợ. INT8/INT4 có thể giảm thêm kích thước weights, nhưng yêu cầu runtime phù hợp. Operator fusion, channels-last, compilation và kernel tuning cũng có thể tăng tốc mà không đổi kiến trúc hoặc quality, nhưng hiệu quả phụ thuộc model/device.

Đo lại sau mỗi bước tối ưu; không cộng dồn giả định rằng mọi kỹ thuật đều cho speedup độc lập. Một tối ưu có thể làm bottleneck chuyển từ compute sang memory hoặc preprocessing.

## 8. Chẩn đoán bottleneck trước khi tối ưu

### 8.1. Compute-bound và memory-bound

Một workload **compute-bound** bị giới hạn chủ yếu bởi tốc độ thực hiện phép toán. Một workload **memory-bound** bị giới hạn bởi băng thông hoặc truy cập bộ nhớ. Một số workload còn bị giới hạn bởi CPU launch overhead, I/O, preprocessing hoặc đồng bộ.

Dấu hiệu tham khảo:

| Dấu hiệu | Giả thuyết |
| --- | --- |
| GPU utilization cao, throughput tăng theo compute | Có thể compute-bound |
| GPU chờ CPU/DataLoader, utilization thấp | Có thể input pipeline/launch overhead |
| Model ít FLOPs nhưng latency vẫn cao | Memory access, operator overhead hoặc fallback |
| Batch tăng làm throughput tăng mạnh | Batch nhỏ chưa tận dụng thiết bị |
| Batch tăng làm OOM | Activation/workspace chi phối memory |
| CPU/NPU chuyển đổi liên tục | Transfer/layout/fallback overhead |

Các dấu hiệu không phải kết luận chắc chắn; dùng profiler và runtime trace để xác định.

### 8.2. Định luật Amdahl

Nếu một phần chiếm tỷ lệ \(p\) của tổng thời gian được tăng tốc \(s\) lần, speedup tổng tối đa:

\[
S=\frac{1}{(1-p)+p/s}.
\]

Nếu model forward chiếm 70% pipeline và được tăng tốc 2 lần:

\[
S=\frac{1}{0{,}3+0{,}7/2}\approx1{,}54.
\]

Tổng pipeline nhanh hơn khoảng 1,54 lần, không phải 2 lần. Nếu preprocessing chiếm 70%, tối ưu convolution chỉ tác động 30% còn lại và speedup tổng sẽ nhỏ hơn nhiều.

### 8.3. Tối ưu đúng bottleneck

- Data decode chậm: xem codec, worker, caching và preprocessing.
- Host-to-device transfer chậm: xem pinned memory, batching và vị trí preprocessing.
- Operator không được NPU hỗ trợ: đổi graph/ops hoặc runtime delegate nếu có thể.
- Memory peak cao: giảm resolution/batch, activation, workspace hoặc chọn kiến trúc khác.
- Latency tail cao: xem queueing, dynamic batching, thermal throttling và contention.
- Model forward chậm: profile từng operator, kiểm tra fusion/layout/precision và kernel backend.

Không chọn quantization chỉ vì file nhỏ nếu bottleneck thực tế là decode ảnh hoặc network.

## 9. Đo benchmark trên thiết bị đích

### 9.1. Cố định điều kiện

Mỗi phép đo phải ghi:
- tên thiết bị, CPU/GPU/NPU và RAM/VRAM;
- hệ điều hành, driver, framework/runtime và phiên bản;
- model artifact, dtype/quantization và input preprocessing;
- resolution, batch, concurrency, thread count;
- warmup, số lần đo, p50/p95/p99;
- model-only hay end-to-end;
- thiết bị đang ở trạng thái pin/nguồn, nhiệt độ và workload nền nếu liên quan.

Nếu sản phẩm chạy trên NPU thông qua delegate, benchmark phải chạy bằng delegate đó. Đo trên CUDA rồi suy luận thời gian NPU là không hợp lệ.

### 9.2. Warmup và synchronization

GPU/CUDA chạy bất đồng bộ; cần warmup và đồng bộ ở ranh giới đo. CPU benchmark cũng cần warmup để ổn định cache/runtime. Với mobile/edge, cần chạy đủ lâu để phát hiện thermal throttling: hiệu năng 30 giây đầu có thể khác sau 10 phút.

### 9.3. Đo batch=1 và batch mục tiêu

Nếu ứng dụng tương tác, batch=1 là phép đo quan trọng. Nếu hệ thống offline, đo batch thực tế. Nếu có dynamic batching, đo cả queueing delay và service p95 theo request.

Không lấy throughput batch=64 để khẳng định latency batch=1 tốt.

### 9.4. Bộ nhớ baseline và peak

Nạp runtime/model trước, ghi baseline, chạy warmup, reset peak counter nếu backend hỗ trợ, rồi chạy workload đại diện. Ghi current memory, peak memory và phần tăng thêm. Nếu hệ thống có nhiều process, đo tổng memory của thiết bị và memory của tiến trình theo công cụ OS.

### 9.5. Năng lượng và thermal

Trên thiết bị pin, nên đo:
- joules/inference hoặc mWh cho một workload định trước;
- công suất trung bình và peak;
- nhiệt độ hoặc trạng thái thermal;
- throughput/latency khi thiết bị chạy liên tục.

Công suất thấp không nhất thiết năng lượng mỗi ảnh thấp nếu thời gian chạy dài. Năng lượng gần bằng công suất trung bình nhân thời gian:

\[
E\approx P_{\mathrm{avg}}\cdot t.
\]

Phải ghi điều kiện màn hình, radio, nền và trạng thái pin nếu đo trên điện thoại; nếu không, nhiễu hệ thống có thể lớn hơn chênh lệch giữa model.

## 10. Ví dụ PyTorch: benchmark latency, throughput và peak memory

Ví dụ sau đo một model đã được khởi tạo và đưa lên thiết bị. Nó phục vụ benchmark model-only; không bao gồm decode ảnh, DataLoader hay API. Code hỗ trợ CPU và CUDA.

~~~python
import time
import numpy as np
import torch


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def benchmark_latency(
    model,
    sample,
    device,
    warmup=50,
    iterations=300,
):
    model.eval()
    sample = sample.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(sample)

        sync(device)
        durations_ms = []

        for _ in range(iterations):
            sync(device)
            start = time.perf_counter()
            _ = model(sample)
            sync(device)
            durations_ms.append(
                (time.perf_counter() - start) * 1000
            )

    values = np.asarray(durations_ms, dtype=np.float64)
    return {
        "iterations": iterations,
        "batch_size": int(sample.shape[0]),
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
    }


def benchmark_throughput(
    model,
    sample,
    device,
    warmup=20,
    iterations=200,
):
    model.eval()
    sample = sample.to(device)

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(sample)

        sync(device)
        start = time.perf_counter()

        for _ in range(iterations):
            _ = model(sample)

        sync(device)
        elapsed = time.perf_counter() - start

    total_samples = int(sample.shape[0]) * iterations
    return {
        "elapsed_seconds": elapsed,
        "samples": total_samples,
        "samples_per_second": total_samples / elapsed,
    }


def benchmark_peak_cuda_memory(model, sample, device, iterations=100):
    if device.type != "cuda":
        return {"supported": False}

    model.eval()
    sample = sample.to(device)

    with torch.inference_mode():
        for _ in range(20):
            _ = model(sample)

        sync(device)
        baseline = torch.cuda.memory_allocated(device)
        torch.cuda.reset_peak_memory_stats(device)

        for _ in range(iterations):
            _ = model(sample)

        sync(device)
        peak = torch.cuda.max_memory_allocated(device)
        current = torch.cuda.memory_allocated(device)

    mib = 1024 ** 2
    return {
        "baseline_allocated_mib": baseline / mib,
        "peak_allocated_mib": peak / mib,
        "incremental_peak_mib": max(0, peak - baseline) / mib,
        "current_allocated_mib": current / mib,
        "reserved_mib": torch.cuda.memory_reserved(device) / mib,
    }


# Giả định model đã được định nghĩa và nạp weights.
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device).eval()

# Input shape phải đại diện workload triển khai.
sample = torch.randn(1, 3, 224, 224)

latency = benchmark_latency(model, sample, device)
throughput = benchmark_throughput(model, sample, device)
memory = benchmark_peak_cuda_memory(model, sample, device)

print("latency:", latency)
print("throughput:", throughput)
print("memory:", memory)
~~~

### 10.1. Cách đọc benchmark

- Hàm latency đồng bộ CUDA mỗi iteration để đo thời gian hoàn tất từng forward; điều này thêm overhead đồng bộ. Không dùng số này để đại diện throughput tối đa.
- Hàm throughput chạy nhiều forward liên tiếp và đồng bộ ở ranh giới vùng đo; nó đo input đã nằm trên device.
- Hàm memory ghi baseline trước workload và peak sau workload; incremental peak là hiệu giữa peak và baseline, còn peak tuyệt đối vẫn phải báo.
- Nếu chạy CPU, memory cần được đo thêm bằng RSS/process metrics hoặc công cụ hệ điều hành.
- Thực hiện nhiều process/run độc lập khi cần so sánh chặt chẽ; ghi phiên bản runtime và trạng thái thiết bị.

### 10.2. So sánh nhiều ứng viên

Một vòng benchmark có thể lặp qua các model đã nạp:

~~~python
candidates = {
    "baseline": baseline_model,
    "small": small_model,
    "quantized": quantized_model,
}

results = {}

for name, candidate in candidates.items():
    candidate = candidate.to(device).eval()
    results[name] = {
        "latency": benchmark_latency(candidate, sample, device),
        "throughput": benchmark_throughput(candidate, sample, device),
        "memory": benchmark_peak_cuda_memory(candidate, sample, device),
    }

for name, metrics in results.items():
    print(name, metrics)
~~~

Trong một dự án thật, không nhất thiết mọi model đều có cùng API hoặc dtype. Cần chuẩn hóa adapter, input/output contract và preprocessing; nếu model quantized chạy trên CPU còn baseline chạy CUDA, phải ghi rõ đây là so sánh trên hai backend khác nhau. Tốt nhất đo từng ứng viên trên đúng thiết bị/runtime mà sản phẩm sẽ dùng.

## 11. Thiết kế thí nghiệm so sánh công bằng

### 11.1. Baseline và một thay đổi có kiểm soát

Bắt đầu với baseline đang dùng. Mỗi thí nghiệm thay đổi một nhóm yếu tố:
- backbone hoặc width/depth;
- resolution;
- precision/quantization;
- pruning;
- distillation;
- preprocessing hoặc operator fusion.

Giữ các yếu tố khác ổn định khi mục tiêu là quy nguyên nhân. Nếu thay nhiều yếu tố cùng lúc, cần factorial/ablation design thay vì gán toàn bộ cải thiện cho một kỹ thuật.

### 11.2. Chất lượng phải đo cùng protocol

Dùng cùng train/validation/test split, preprocessing, metric, class mapping và threshold. Nếu quantization làm đổi output scale, threshold cần được hiệu chỉnh trên validation theo protocol chung, không chọn threshold bằng test.

Với dữ liệu mất cân bằng, accuracy có thể che giảm recall lớp hiếm. Nên ghi macro-F1, per-class recall, confusion matrix và metric trọng yếu theo yêu cầu sản phẩm.

### 11.3. Đo trên đúng thiết bị, không suy luận từ FLOPs

- Cùng thiết bị, runtime, driver và chế độ nguồn.
- Cùng input shape, batch, dtype và concurrency.
- Cùng warmup và số lần lặp.
- Ghi p50/p95/p99, throughput, peak memory và artifact size.
- Chạy đủ lâu để kiểm tra throttling và memory leak.
- Lặp lại benchmark để ước lượng biến thiên.

Nếu thiết bị NPU không hỗ trợ một operator, runtime có thể fallback CPU hoặc chuyển tensor qua lại. FLOPs của graph không thể phản ánh đầy đủ chi phí đó.

### 11.4. Xác nhận nhiều seed và test độc lập

Chọn phương án bằng validation, xác nhận độ ổn định qua nhiều seed khi huấn luyện có ngẫu nhiên, rồi chỉ dùng test sau khi đã khóa model/policy. Nếu liên tục điều chỉnh quantization calibration, threshold hoặc resolution dựa trên test, test không còn độc lập.

## 12. Đọc tradeoff và chọn mô hình

### 12.1. Bảng quyết định minh họa

Giả sử yêu cầu sản phẩm:
- macro-F1 ≥ 0,90;
- p95 batch=1 ≤ 35 ms;
- peak memory ≤ 300 MiB.

| Model | Macro-F1 | p95 (ms) | Peak memory (MiB) | Khả thi? |
| --- | ---: | ---: | ---: | --- |
| A | 0,94 | 42 | 410 | Không: latency và memory |
| B | 0,92 | 24 | 260 | Có |
| C | 0,90 | 18 | 180 | Có |
| D | 0,91 | 30 | 320 | Không: memory |
| E | 0,93 | 38 | 450 | Không: latency và memory |

Trong ví dụ này B đáp ứng các ngưỡng và có quality cao hơn C, nhưng C nhanh hơn và dùng ít memory hơn. Nếu thiết bị có biên an toàn memory thấp hoặc yêu cầu p95 chặt hơn, C có thể phù hợp hơn. Nếu quality quan trọng và B có đủ headroom, B là lựa chọn hợp lý. Quyết định cần xét **margin** so với ngưỡng: cấu hình sát ngưỡng có thể thất bại khi input dài hơn hoặc thiết bị nóng lên.

### 12.2. Margin và độ biến thiên

Không nên chọn model có p95 đo được 34,9 ms khi giới hạn là 35 ms nếu benchmark chỉ chạy một lần và chưa kiểm tra nhiệt. Cần headroom để chịu biến thiên do:
- input shape khác;
- runtime/OS version;
- tải nền;
- nhiệt độ và power state;
- batch/concurrency;
- memory fragmentation.

Tương tự, model có peak memory 298 MiB với giới hạn 300 MiB có nguy cơ OOM khi service chạy cùng tiến trình khác. Dùng margin an toàn theo yêu cầu hệ thống và đo dưới tải đại diện.

### 12.3. Chọn theo use case

| Use case | Ưu tiên thường gặp | Cách đánh giá |
| --- | --- | --- |
| Camera thời gian thực | p95 latency, frame rate, thermal, quality | Batch=1, chạy liên tục, kiểm tra dropped frames |
| Mobile app | cold start, artifact, RAM, energy, quality | Đo thiết bị thật và vòng đời app |
| Edge gateway | throughput, concurrent streams, memory | Load test nhiều camera và queue |
| Server GPU offline | throughput, cost per image, quality | Batch lớn, utilization, total compute |
| Medical/industrial alert | recall lớp quan trọng, latency bound, reliability | Per-class metrics, failure mode và safety margin |

## 13. Các lỗi thường gặp khi phân tích đánh đổi

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chọn model chỉ theo accuracy | Bỏ qua latency/memory và giới hạn thiết bị | Đặt hard constraints và Pareto |
| Dùng parameter count thay cho runtime memory | Không tính activation/workspace/runtime | Đo peak workload thật |
| Dùng FLOPs thay cho latency | Operator/backend và memory access khác nhau | Benchmark trên target device |
| Benchmark batch lớn cho ứng dụng batch=1 | Không đại diện request latency | Đo batch=1 và concurrency thực |
| Báo mean latency duy nhất | Che tail latency | Báo p50/p95/p99 và timeout |
| Không warmup hoặc synchronize | Đo sai trạng thái runtime hoặc enqueue time | Warmup và đồng bộ đúng |
| Quantization nhưng không đo quality | Có thể giảm recall/lỗi nhóm hiếm | Đo task metrics sau quantization |
| Pruning unstructured rồi kỳ vọng tăng tốc | Runtime có thể không khai thác sparsity | Dùng sparse kernel phù hợp hoặc structured pruning |
| Giảm resolution quá mạnh | Mất vật thể nhỏ/chi tiết biên | Đánh giá theo kích thước đối tượng |
| Đo trên GPU khác target | Kết quả không chuyển trực tiếp sang CPU/NPU | Dùng thiết bị và runtime đích |
| Chỉ đo thời gian ngắn | Không thấy thermal throttling hoặc memory growth | Chạy soak test đủ dài |
| Bỏ request timeout khỏi thống kê | p95/p99 đẹp giả | Báo errors, timeouts và arrival rate |
| Chọn theo một seed | Có thể thắng do may rủi | Lặp seed/split và báo bất định |
| Dùng test để chọn precision/threshold | Rò rỉ vào quá trình tuning | Chọn bằng validation, test cuối |

## 14. Bài tập và tự đối chiếu

### 14.1. Đề bài

1. Một CNN có 10 triệu tham số FP32. Ước lượng raw weight size theo MB và MiB. Vì sao đây chưa phải peak memory?
2. Feature map có shape [1, 128, 112, 112] FP16. Tính dung lượng tensor theo MiB.
3. Input tăng từ 224×224 lên 448×448, giữ channels và batch. Diện tích không gian tăng bao nhiêu lần? Tác động nào có thể xảy ra với MACs và activation?
4. Model A có macro-F1 0,94, p95 42 ms, peak memory 410 MiB. Model B có 0,92, 24 ms, 260 MiB. Với giới hạn p95 ≤ 35 ms và memory ≤ 300 MiB, model nào khả thi?
5. Trong bảng Pareto mục 6, vì sao D bị B trội? Nêu ba bất đẳng thức.
6. Một model có MACs thấp hơn 30% nhưng latency trên NPU cao hơn. Nêu ít nhất bốn nguyên nhân có thể.
7. Quantization INT8 giảm artifact size nhưng macro-F1 giảm 2 điểm phần trăm. Cần kiểm tra gì trước khi chấp nhận?
8. Vì sao unstructured pruning có thể giảm số nonzero mà không giảm latency?
9. Một ứng dụng camera cần 30 FPS. Thời gian end-to-end trung bình là 25 ms nhưng p95 là 48 ms. Có thể kết luận đáp ứng realtime không?
10. Nếu model forward chiếm 80% pipeline và tăng tốc 2 lần, speedup tổng theo Amdahl là bao nhiêu?
11. Một model chạy tốt 30 giây đầu nhưng chậm sau 10 phút trên điện thoại. Cần đo thêm điều gì?
12. Vì sao phải đo batch=1 và batch lớn riêng khi cùng một model dùng cho camera online và xử lý ảnh offline?

### 14.2. Tự đối chiếu

1. \(10.000.000\times4=40.000.000\) bytes = 40 MB ≈ 38,1 MiB. Peak memory còn có activation, workspace, input/output, runtime và allocator.
2. \(1\times128\times112\times112\times2=3.211.264\) bytes ≈ 3,0625 MiB.
3. Mỗi chiều tăng 2 lần, diện tích tăng \(2^2=4\) lần. MACs của các convolution ở cùng số channels thường tăng gần 4 lần; activation cùng shape cũng tăng 4 lần, chưa kể workspace.
4. B khả thi: F1 0,92 ≥ 0,90; p95 24 ≤ 35; memory 260 ≤ 300. A vi phạm latency và memory.
5. B có quality 0,92 > 0,91 của D, latency 24 < 30 ms và memory 260 < 320 MiB. B tốt hơn D ở cả ba mục tiêu.
6. Operator không được NPU tối ưu, fallback CPU, memory access không liên tục, kernel launch overhead, layout conversion, batch/shape không phù hợp, compiler/runtime khác hoặc băng thông memory là bottleneck.
7. Per-class recall/confusion matrix, calibration set đại diện, layer nhạy, backend thật, latency p95/p99, memory, nhiều seed và ngưỡng quality tối thiểu. Chỉ chấp nhận nếu tradeoff phù hợp yêu cầu sản phẩm.
8. Sparse weights có thể vẫn được lưu/tính bằng dense kernel; overhead index và memory access còn tăng. Cần runtime/kernel khai thác sparse pattern hoặc structured pruning để tensor nhỏ hơn.
9. Chưa đủ. 30 FPS tương ứng khoảng 33,3 ms/frame nếu xử lý tuần tự, nhưng p95 48 ms cho thấy nhiều frame vượt deadline. Cần xem dropped frames, buffering, concurrency và định nghĩa latency.
10. \(S=1/((1-0,8)+0,8/2)=1/0,6\approx1,67\) lần.
11. Nhiệt độ, thermal throttling, power state, pin, clock frequency, p95 latency và throughput theo thời gian, RAM/VRAM tăng, tải nền. Cần soak test dài.
12. Batch=1 phản ánh latency online; batch lớn phản ánh throughput offline và memory. Batching thay đổi cách sử dụng accelerator và thời gian chờ của request.

## 15. Checklist lựa chọn mô hình trên thiết bị đích

- [ ] Đã mô tả thiết bị, runtime, input shape, batch/concurrency và điều kiện nguồn/nhiệt.
- [ ] Đã xác định metric chất lượng chính và ngưỡng cho lớp/nhóm quan trọng.
- [ ] Đã đặt hard constraints cho p95/p99 latency, memory, artifact và năng lượng khi cần.
- [ ] Đã phân biệt parameter count, file size, FLOPs/MACs và runtime footprint.
- [ ] Đo batch=1 nếu ứng dụng online; đo batch/concurrency thực tế nếu xử lý song song.
- [ ] Có warmup, synchronization, số lần lặp và percentile latency.
- [ ] Đo baseline/peak memory với workload đại diện và nêu rõ thời điểm reset.
- [ ] Đã kiểm tra operator support, fallback, layout conversion và runtime đích.
- [ ] Đã đánh giá chất lượng sau giảm resolution, quantization, pruning hoặc distillation.
- [ ] Đã dùng Pareto frontier hoặc lọc hard constraints trước khi chọn.
- [ ] Có margin an toàn cho latency/memory và kiểm tra thermal throttling.
- [ ] Đã lặp benchmark, kiểm tra seed/split và giữ test độc lập.
- [ ] Báo cáo đồng thời quality, latency, throughput, memory, artifact và điều kiện đo.

**Kết luận:** Phân tích kiến trúc thị giác trên thiết bị đích là bài toán cân bằng nhiều mục tiêu. Số tham số và FLOPs giúp hiểu cấu trúc mô hình, nhưng không thay thế benchmark latency, memory và năng lượng trên đúng runtime. Một quyết định triển khai đáng tin cậy bắt đầu từ **ràng buộc sản phẩm**, đo chất lượng và chi phí bằng cùng protocol, loại phương án vi phạm giới hạn, rồi chọn điểm Pareto phù hợp với use case và có đủ margin vận hành.
