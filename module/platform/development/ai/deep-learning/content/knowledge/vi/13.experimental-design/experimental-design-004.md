# Chọn ngân sách theo số bước, số epoch, thời gian hoặc chi phí tính toán

Một thí nghiệm học sâu không chỉ cần câu trả lời “mô hình nào có metric tốt hơn?”. Cần biết **mô hình đạt kết quả ấy sau bao nhiêu lần cập nhật, đã xử lý bao nhiêu dữ liệu, mất bao lâu và tiêu tốn bao nhiêu tài nguyên**. Nếu một mạng đạt độ chính xác cao sau 200 epoch nhưng cần nhiều giờ GPU, trong khi mạng khác đạt kết quả gần tương đương trong vài phút, lựa chọn phù hợp còn phụ thuộc ngân sách triển khai và mục tiêu nghiên cứu.

Bài học thuộc chương **Thiết kế thực nghiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này giúp xác định và phân bổ ngân sách huấn luyện theo **số bước cập nhật (steps), số epoch, thời gian thực (wall-clock) hoặc chi phí tính toán**, để so sánh có ý nghĩa và tái lập được.

Sau bài học, người học có thể:

1. Phân biệt **optimizer step, mini-batch, epoch, số mẫu/token đã xử lý, wall-clock và FLOPs**.
2. Quy đổi ngân sách giữa số epoch và số bước trong điều kiện đã biết, đồng thời nhận ra khi nào phép quy đổi không còn tương đương.
3. Thiết kế so sánh công bằng khi mô hình khác kích thước, batch size, độ dài chuỗi, số tham số hoặc phần cứng.
4. Phân bổ ngân sách cho **tìm kiếm siêu tham số**, huấn luyện chính thức, validation và test.
5. Đo throughput/thời gian/chi phí trong PyTorch, ghi lại đường chất lượng theo ngân sách và chọn cấu hình theo ràng buộc thực tế.

## 1. Ngân sách huấn luyện là gì?

**Ngân sách (budget)** là giới hạn nguồn lực mà ta cho phép một thí nghiệm hoặc một nhóm thí nghiệm sử dụng. Có nhiều loại ngân sách:

| Loại ngân sách | Đơn vị | Câu hỏi trả lời |
|---|---|---|
| **Optimizer steps** | Số lần `optimizer.step()` | Mô hình được cập nhật bao nhiêu lần? |
| **Epochs** | Số lượt đi qua tập train | Mô hình đã lặp lại dữ liệu bao nhiêu lượt? |
| **Samples/examples processed** | Số mẫu được đưa qua forward (có thể tính theo lượt) | Mô hình đã tiếp xúc với bao nhiêu ví dụ? |
| **Tokens/frames/pixels/nodes/edges** | Đơn vị dữ liệu theo miền | Mô hình đã xử lý bao nhiêu đơn vị thông tin? |
| **Wall-clock time** | Giây, phút, giờ | Mất bao lâu trên hệ thống thực tế? |
| **Compute** | FLOPs/FLOP, GPU-hours hoặc đơn vị tương đương | Cần bao nhiêu phép tính hoặc tài nguyên phần cứng? |
| **Monetary cost** | Tiền tệ | Thí nghiệm tiêu tốn bao nhiêu chi phí? |
| **Energy** | Wh/kWh hoặc joule | Hệ thống tiêu thụ bao nhiêu năng lượng? |

Không có một đơn vị duy nhất phù hợp với mọi mục đích. **Epoch** thuận tiện khi dữ liệu và batch size tương tự; **step** phù hợp để theo dõi số lần cập nhật; **wall-clock** phù hợp khi có deadline; **compute/cost** hữu ích khi so mô hình có kích thước và chi phí vận hành khác nhau.

Ví dụ, một nhóm nghiên cứu ảnh muốn so CNN với Vision Transformer. Nếu mỗi mô hình được chạy 100 epoch, điều đó chưa chắc công bằng: thời gian mỗi epoch, số phép tính, kích thước batch tối đa và thời gian validation có thể khác đáng kể. Nếu câu hỏi là “mô hình nào đạt chất lượng cao nhất trong 2 giờ GPU?”, cần đặt ngân sách theo **thời gian**, đồng thời báo số bước và lượng dữ liệu đã xử lý để giải thích kết quả.

## 2. Phân biệt step, batch và epoch

### 2.1. Mini-batch và optimizer step

Một **mini-batch** là nhóm mẫu được đưa qua mô hình trong một lượt forward/backward. Một **optimizer step** là một lần optimizer dùng gradient để cập nhật tham số. Trong trường hợp thông thường, một mini-batch tương ứng một lần cập nhật:

~~~text
Lấy mini-batch -> forward -> tính loss -> backward -> optimizer.step()
                                                      |
                                                một optimizer step
~~~

Nhưng khi dùng **gradient accumulation**, có thể xử lý nhiều micro-batch, cộng dồn gradient rồi mới gọi `optimizer.step()` một lần. Vì vậy:

- Số **micro-batch forward/backward** không nhất thiết bằng số optimizer steps.
- Một **optimizer step** có thể tương ứng với nhiều micro-batch và nhiều mẫu hơn.
- Lịch learning rate được gọi theo step hay theo epoch phải được ghi rõ.

### 2.2. Một epoch là gì?

Một **epoch** thường là một lượt sử dụng hết tập train một lần, theo cách lấy mẫu đã định nghĩa. Nếu tập có \(N\) ví dụ và batch size \(B\):

- Khi giữ batch cuối có thể không đủ \(B\) (`drop_last=False`):

\[
S_{\mathrm{epoch}}=\left\lceil\frac{N}{B}\right\rceil.
\]

- Khi bỏ batch cuối (`drop_last=True`):

\[
S_{\mathrm{epoch}}=\left\lfloor\frac{N}{B}\right\rfloor.
\]

Trong trường hợp **một batch = một optimizer step**, tổng số bước sau \(E\) epoch là:

\[
S_{\mathrm{total}}=E\cdot S_{\mathrm{epoch}}.
\]

Ví dụ, train có \(N=100.000\) ảnh, batch size \(B=256\), giữ batch cuối:

\[
S_{\mathrm{epoch}}=\left\lceil\frac{100.000}{256}\right\rceil=391.
\]

Chạy 100 epoch tương ứng **39.100 optimizer steps** nếu mỗi batch tạo một lần cập nhật. Nếu batch cuối bị bỏ, số bước mỗi epoch là 390 và 100 epoch tương ứng 39.000 steps.

### 2.3. Epoch không phải số mẫu duy nhất đã nhìn thấy

Khi dữ liệu được xáo trộn, augmentation ngẫu nhiên hoặc sampling có thay thế, một mẫu gốc có thể được biến đổi hoặc xuất hiện nhiều lần. **100 epoch** thường nghĩa là 100 lượt lấy mẫu theo sampler, không nhất thiết 100 lần mỗi mẫu độc lập và nguyên trạng.

Với oversampling, `num_samples` của sampler có thể khác kích thước dataset. Khi đó “một epoch” được định nghĩa bởi **độ dài sampler/dataloader**, không phải luôn là \(N\) mẫu gốc. Với streaming dataset hoặc dữ liệu vô hạn, khái niệm epoch có thể không tự nhiên; ngân sách theo step, token hoặc thời gian thường rõ hơn.

## 3. Quy đổi ngân sách khi có gradient accumulation và phân tán

Giả sử mỗi GPU xử lý micro-batch \(B_\mu\), tích lũy gradient \(A\) micro-batch trước một lần cập nhật, và có \(W\) worker/GPU đồng bộ dữ liệu kiểu Distributed Data Parallel. Batch hiệu dụng gần đúng là:

\[
B_{\mathrm{effective}}=B_\mu\times A\times W.
\]

Ví dụ, micro-batch 8, accumulation 4 và 2 GPU:

\[
B_{\mathrm{effective}}=8\times4\times2=64.
\]

Nếu không có batch cuối bị bỏ và mỗi lần cập nhật dùng đúng 64 mẫu, một tập 10.000 mẫu tạo khoảng \(\lceil10.000/64\rceil=157\) optimizer steps mỗi epoch. Trong triển khai thực, phải xét cách chia sampler giữa các GPU, padding/drop-last và cách xử lý batch cuối.

**Không được nhầm**:

- **Batch size vật lý**: số mẫu trong một forward trên một thiết bị.
- **Batch hiệu dụng**: số mẫu góp gradient cho một optimizer step.
- **Số bước optimizer**: số lần tham số thực sự được cập nhật.
- **Số lần forward/backward**: có thể nhiều hơn số bước khi accumulation.

Nếu so hai mô hình ở cùng 10.000 optimizer steps nhưng batch hiệu dụng lần lượt là 32 và 256, lượng mẫu đã xử lý rất khác. So sánh step-only lúc đó không trả lời cùng một câu hỏi.

### Công thức tổng quát cần ghi rõ

Nếu một epoch có \(M\) micro-batch và tích lũy \(A\) micro-batch cho mỗi update, số optimizer steps thường xấp xỉ:

\[
S_{\mathrm{epoch}}=\left\lceil\frac{M}{A}\right\rceil
\]

với xử lý phần tích lũy cuối được xác định rõ. Nếu bỏ phần cuối chưa đủ \(A\), dùng floor thay vì ceil. Một số training loop điều chỉnh loss/gradient ở accumulation cuối; một số khác bỏ phần dư. Cách làm ảnh hưởng số mẫu góp gradient và phải được báo cáo.

## 4. Ngân sách theo số bước: khi nào hữu ích?

Giới hạn theo **optimizer steps** thường phù hợp khi:

- Dataset có kích thước cố định và muốn kiểm soát số lần cập nhật.
- So sánh các optimizer hoặc lịch learning rate theo cùng số update.
- Huấn luyện trên streaming data, không có epoch rõ ràng.
- Dùng nhiều fidelity trong hyperparameter search, cần dừng một trial sau một số bước định trước.

Nhưng số bước không tự bảo đảm công bằng. Cần báo thêm:

1. Batch hiệu dụng và số mẫu/token được xử lý.
2. Learning rate tại các bước tương ứng.
3. Số micro-batch/forward/backward nếu accumulation.
4. Chi phí mỗi bước của kiến trúc.
5. Cách xử lý bước cuối và scheduler.

Ví dụ, 10.000 steps với batch hiệu dụng 32 tương ứng 320.000 lượt mẫu; 10.000 steps với batch 256 tương ứng 2.560.000 lượt mẫu. Nếu các mô hình khác batch, cùng số step không đồng nghĩa cùng dữ liệu hoặc cùng compute.

## 5. Ngân sách theo epoch: thuận tiện nhưng dễ gây hiểu nhầm

Epoch phù hợp khi muốn nói mô hình đã lặp qua dữ liệu bao nhiêu lượt, đặc biệt trong bài toán supervised với tập train hữu hạn và sampler rõ ràng.

**Ưu điểm:**

- Dễ diễn giải cho người đọc và nhóm vận hành dữ liệu.
- Dễ gắn với lịch augmentation hoặc đánh giá theo từng lượt dữ liệu.
- Có thể so sánh trong cùng một pipeline khi dataset, sampler và batch size không đổi.

**Hạn chế:**

- Dataset lớn/nhỏ tạo số bước mỗi epoch khác nhau.
- Batch size khác nhau làm số bước và số mẫu trên mỗi update khác nhau.
- Mô hình lớn/nhỏ có thời gian mỗi bước khác nhau.
- Với sampling có thay thế, một epoch có thể không phải lượt đi qua từng mẫu đúng một lần.
- Với chuỗi, ảnh độ phân giải lớn hoặc văn bản dài ngắn khác nhau, số đơn vị tính toán mỗi mẫu có thể chênh lệch mạnh.

**Ví dụ:** mô hình A huấn luyện trên 20.000 ảnh, mô hình B trên 200.000 ảnh. Cùng 50 epoch nghĩa là A có khoảng một triệu lượt ảnh, còn B có khoảng mười triệu lượt ảnh. Không thể gọi đây là cùng lượng dữ liệu đã xử lý.

## 6. Ngân sách theo wall-clock time

**Wall-clock time** là thời gian trôi qua thực tế từ mốc bắt đầu tới mốc kết thúc của một tác vụ. Nó có thể bao gồm:

- Khởi tạo tiến trình, nạp checkpoint và biên dịch model.
- Đọc dữ liệu, giải mã ảnh/âm thanh, tokenization, augmentation.
- Forward, backward, optimizer step và truyền dữ liệu giữa thiết bị.
- Validation, lưu checkpoint, log, đồng bộ nhiều GPU.
- Thời gian chờ tài nguyên, khởi động lại hoặc lỗi (tùy cách định nghĩa ngân sách).

Nếu mục tiêu là “đạt metric tốt nhất trong 30 phút”, cần xác định **30 phút được tính từ lúc nào đến lúc nào**. Có thể báo hai loại:

1. **Training compute time:** chỉ thời gian thực hiện các bước train.
2. **End-to-end experiment time:** gồm preprocessing, train, validation, checkpoint và các overhead cần thiết.

Đối với người dùng sản phẩm, end-to-end thường phản ánh tốt hơn thời gian cần để có một model khả dụng. Đối với benchmark kernel hoặc optimizer, training-only có thể hữu ích, nhưng phải báo riêng và không giấu overhead quan trọng.

### Throughput và thời gian ước lượng

Nếu throughput ổn định là \(r\) mẫu/giây và cần xử lý \(M\) lượt mẫu, thời gian train gần đúng:

\[
T_{\mathrm{train}}\approx\frac{M}{r}.
\]

Nếu có \(S\) optimizer steps và thời gian trung bình một step \(t_s\):

\[
T_{\mathrm{train}}\approx S\,t_s.
\]

Đây là ước lượng đơn giản. Thời gian thực còn gồm validation, data loading, checkpoint, warm-up và dao động throughput. Với GPU bất đồng bộ, đo bằng đồng hồ CPU mà không đồng bộ thiết bị có thể **đánh giá thiếu thời gian**.

### Đo thời gian GPU trong PyTorch

~~~python
import time
import torch

def benchmark_steps(model, optimizer, x, y, warmup=20, steps=100):
    model.train()

    def one_step():
        optimizer.zero_grad(set_to_none=True)
        prediction = model(x)
        loss = torch.nn.functional.mse_loss(prediction, y)
        loss.backward()
        optimizer.step()

    # Warm-up để giảm ảnh hưởng khởi động kernel/allocator.
    for _ in range(warmup):
        one_step()

    if x.is_cuda:
        torch.cuda.synchronize(x.device)
    start = time.perf_counter()

    for _ in range(steps):
        one_step()

    if x.is_cuda:
        torch.cuda.synchronize(x.device)
    elapsed = time.perf_counter() - start

    return {
        "seconds": elapsed,
        "seconds_per_step": elapsed / steps,
        "steps_per_second": steps / elapsed,
    }
~~~

Hàm trên đo **vòng train cơ bản** trên một tensor đã nằm ở thiết bị. Nó không tính data loader, preprocessing, validation hay checkpoint; nếu benchmark end-to-end, cần đặt bộ đo bao quanh cả pipeline. Nó cũng **làm thay đổi trọng số mô hình** trong warm-up và các bước đo; dùng một bản sao model/optimizer hoặc benchmark trên run riêng, không dùng model đang cần báo cáo kết quả.

Để đo nhiều GPU, cần xác định đo thời gian **mỗi rank**, thời gian của rank chậm nhất hay thời gian toàn job. Trong DDP, đồng bộ collective có thể làm một rank chờ rank khác; chỉ đo một GPU mà bỏ qua giao tiếp sẽ không phản ánh thời gian huấn luyện phân tán.

## 7. Ngân sách theo FLOPs và chi phí tính toán

### 7.1. FLOPs là gì?

**FLOP** (floating-point operation) là một phép toán dấu phẩy động; **FLOPs** thường được dùng để chỉ tổng số phép toán hoặc thông lượng, tùy ngữ cảnh. Khi báo cáo, phải ghi rõ đang nói **tổng FLOPs** hay **FLOP/s**.

Một phép nhân cộng tích lũy (multiply–accumulate, MAC) đôi khi được đếm là **một MAC**, đôi khi là **hai FLOPs** (một phép nhân và một phép cộng). Vì thế các con số FLOPs giữa công cụ có thể khác nếu quy ước đếm khác nhau.

Với lớp Linear \(y=xW\), kích thước batch \(B\), chiều vào \(d_{\mathrm{in}}\), chiều ra \(d_{\mathrm{out}}\), số phép tính forward gần đúng:

\[
\mathrm{FLOPs}_{\mathrm{forward}}
\approx 2B\,d_{\mathrm{in}}d_{\mathrm{out}},
\]

nếu một MAC tính là hai FLOPs và bỏ qua bias/activation. Backward cần tính gradient theo input và weight, nên chi phí train của lớp thường vào khoảng **vài lần chi phí forward**; hệ số chính xác phụ thuộc phép tính, kernel và cách đếm.

Với CNN, số phép tính convolution phụ thuộc kích thước ảnh, số channel, kernel, stride và số feature map. Với Transformer, attention thường có thành phần tỷ lệ theo **\(T^2\)** với độ dài chuỗi \(T\), bên cạnh các phép chiếu tuyến tính tỷ lệ gần \(T d^2\). Vì vậy, hai tập có cùng số ví dụ nhưng khác độ phân giải ảnh hoặc độ dài token có thể có compute rất khác.

### 7.2. Vì sao cùng số epoch không phải cùng compute?

| Miền | Đơn vị dữ liệu cần ghi | Yếu tố làm compute thay đổi |
|---|---|---|
| **Ảnh** | Ảnh, số pixel/độ phân giải | H×W, số crop, số view augment, backbone |
| **Âm thanh** | Giây audio, sample, frame spectrogram | Sample rate, độ dài clip, hop length, số kênh |
| **Văn bản** | Token thực tế sau tokenizer | Độ dài chuỗi, padding, attention mask, context length |
| **Chuỗi thời gian** | Timestamp/cửa sổ và số biến | Lookback, horizon, tần suất lấy mẫu, số channel |
| **Đồ thị** | Node, edge, neighbor được lấy mẫu | Bậc nút, số neighbor, kích thước subgraph, negative sampling |

Ví dụ, hai Transformer cùng chạy 10.000 optimizer steps, batch size 16, nhưng mô hình A có 128 token/sequence còn mô hình B có 2.048 token/sequence. Nếu attention đầy đủ, phần tính toán attention của B có thể lớn hơn rất nhiều; **số steps bằng nhau không có nghĩa cùng FLOPs**.

### 7.3. FLOPs là ước lượng, không phải thời gian thực

Tổng FLOPs không tính đầy đủ:

- Hiệu quả kernel và khả năng sử dụng phần cứng.
- Bộ nhớ, bandwidth, cache và chi phí truyền dữ liệu.
- Padding, các nhánh điều kiện, dynamic shapes.
- Data loading, giải mã ảnh/audio, tokenization.
- Giao tiếp giữa GPU và mức độ song song hóa.

Một mô hình có ít FLOPs hơn vẫn có thể chạy chậm hơn nếu kernel không được tối ưu hoặc workload không tận dụng phần cứng. Do đó, **FLOPs phù hợp để mô tả quy mô tính toán**, còn wall-clock và throughput phản ánh tốc độ thực trên một hệ thống cụ thể.

### 7.4. Chi phí tiền tệ

Nếu tài nguyên được tính theo giá thuê phần cứng mỗi giờ, chi phí compute cơ bản:

\[
C_{\mathrm{compute}}=
\sum_{r=1}^{R} h_r\,p_r,
\]

trong đó \(h_r\) là số giờ sử dụng loại tài nguyên \(r\), \(p_r\) là đơn giá theo giờ. Tổng chi phí thí nghiệm có thể gồm:

\[
C_{\mathrm{total}}=
C_{\mathrm{compute}}+C_{\mathrm{storage}}
+C_{\mathrm{network}}+C_{\mathrm{preprocess}}+\cdots.
\]

Ví dụ giả định một thí nghiệm dùng 2 GPU trong 3 giờ, đơn giá 2 USD/GPU-hour:

\[
C_{\mathrm{GPU}}=2\times3\times2=12\ \mathrm{USD}.
\]

Đây chỉ là phép tính minh họa; chưa bao gồm CPU, lưu trữ, truyền dữ liệu, thuế hoặc phí dịch vụ. Nếu máy được cấp phát nhưng GPU chỉ bận 30% thời gian, **chi phí thuê** vẫn có thể tính theo toàn bộ thời gian cấp phát, không phải chỉ thời gian kernel chạy.

Với nghiên cứu hiệu quả năng lượng, có thể ghi thêm điện năng đo được hoặc ước lượng theo công suất và thời gian, nhưng phải nói rõ **phương pháp đo, phạm vi thiết bị và phần tải được tính**. Không quy đổi tùy tiện GPU-hours giữa các thế hệ phần cứng thành lượng điện hoặc chi phí tương đương.

## 8. Chọn đơn vị ngân sách theo câu hỏi nghiên cứu

| Câu hỏi cần trả lời | Đơn vị ngân sách nên ưu tiên | Báo cáo bổ sung |
|---|---|---|
| Optimizer nào cập nhật hiệu quả hơn sau cùng số lần update? | Optimizer steps | Batch hiệu dụng, LR, số mẫu đã xử lý |
| Mô hình học được gì sau mỗi lượt dữ liệu? | Epochs | Kích thước dataset, sampler, batch size |
| Deadline 45 phút, mô hình nào đạt metric tốt nhất? | Wall-clock | Warm-up, validation, checkpoint, throughput |
| Kiến trúc nào tiết kiệm tính toán hơn? | FLOPs/compute | Độ dài/độ phân giải, quy ước đếm, thời gian thực |
| Dịch vụ có ngân sách thuê máy cố định? | Monetary cost / GPU-hours | Phần cứng, đơn giá, utilization, overhead |
| Mô hình xử lý chuỗi dài so với chuỗi ngắn? | Tokens hoặc sequence-length-weighted compute | Số token thực, padding, attention configuration |
| So sánh mô hình trên dữ liệu đồ thị lớn? | Node/edge/neighbor samples và compute | Sampling strategy, số cạnh ứng viên, graph split |

**Không cần ép mọi thí nghiệm vào cùng một ngân sách duy nhất.** Một báo cáo tốt có thể trình bày nhiều góc nhìn: metric sau cùng số epoch, metric theo optimizer steps, và metric tại cùng wall-clock. Khi thứ hạng thay đổi giữa các góc nhìn, đó là thông tin quan trọng về hiệu quả và chi phí.

### Ngân sách cố định và chất lượng tối đa

Có hai dạng câu hỏi khác nhau:

- **Fixed budget:** “Trong tối đa 2 GPU-hours, cấu hình nào đạt metric cao nhất?” Tất cả phương án bị giới hạn cùng tài nguyên.
- **Target quality:** “Cần bao lâu/bao nhiêu chi phí để đạt AP 0.8?” Mỗi phương án được đo thời gian/compute cần để đạt một ngưỡng đã định.

Nếu một mô hình không đạt ngưỡng trong ngân sách, ghi **không đạt trong giới hạn** thay vì ngoại suy như thể đã đạt. Nếu đường học dao động, nên định nghĩa tiêu chí đạt ngưỡng (ví dụ validation metric vượt ngưỡng trong một số lần đánh giá liên tiếp) để tránh kết luận do một điểm nhiễu.

## 9. Ngân sách tìm kiếm siêu tham số khác ngân sách huấn luyện cuối

Trong một nghiên cứu có nhiều trial, cần tách:

1. **Tuning budget:** tài nguyên dành để thử learning rate, batch size, weight decay, kiến trúc, scheduler, augmentation, v.v.
2. **Final training budget:** tài nguyên dành để huấn luyện cấu hình đã chọn và tạo checkpoint cuối.
3. **Evaluation budget:** tài nguyên dành cho validation, test, benchmark tốc độ và phân tích lỗi.

Nếu tổng ngân sách là \(B_{\mathrm{total}}\), có \(K\) trial, mỗi trial có ngân sách \(B_{\mathrm{trial}}\), và phần đánh giá/overhead là \(B_{\mathrm{overhead}}\), thì:

\[
B_{\mathrm{total}}
\approx K B_{\mathrm{trial}}+B_{\mathrm{overhead}}.
\]

Đây là cách phân bổ đơn giản; trong thực tế trial có thể dừng sớm hoặc dùng ngân sách khác nhau. Khi so sánh optimizer/kiến trúc, cần quyết định câu hỏi là:

- **Cùng ngân sách mỗi trial:** xem phương án nào tốt hơn khi mỗi cấu hình được train cùng mức tài nguyên.
- **Cùng ngân sách tìm kiếm tổng:** xem phương pháp nào tìm được cấu hình tốt nhất trong cùng chi phí nghiên cứu.
- **Cùng ngân sách tune và final fit:** xem toàn bộ quy trình từ bắt đầu tìm kiếm tới model cuối có hiệu quả ra sao.

Không so mô hình A có 50 lần thử với mô hình B chỉ một lần thử rồi kết luận khác biệt là do kiến trúc.

## 10. Multi-fidelity và dừng sớm trial

**Multi-fidelity optimization** dùng các mức ngân sách khác nhau để sàng lọc cấu hình. Thay vì train mọi trial đến hết 100 epoch, có thể:

1. Cho nhiều cấu hình chạy ngân sách nhỏ (ví dụ 5 epoch hoặc 1.000 steps).
2. Đánh giá bằng validation.
3. Giữ lại một phần cấu hình tốt và cấp thêm ngân sách.
4. Lặp cho tới khi còn ít cấu hình được train gần đầy đủ.

Các phương pháp như **Successive Halving**, **Hyperband** và biến thể bất đồng bộ như **ASHA** thực hiện ý tưởng phân bổ ngân sách tăng dần này.

~~~mermaid
flowchart TD
    A["Nhiều cấu hình ban đầu"] --> B["Ngân sách nhỏ"]
    B --> C["Đánh giá validation"]
    C --> D["Loại trial yếu theo quy tắc"]
    D --> E["Cấp thêm ngân sách cho trial còn lại"]
    E --> F{"Đủ ngân sách cuối?"}
    F -->|Chưa| C
    F -->|Rồi| G["Chọn cấu hình bằng validation"]
    G --> H["Final training / test độc lập"]
~~~

### 10.1. Chọn fidelity nào?

Fidelity có thể là:

- **Epochs**: đơn giản nếu dataset/sampler giống nhau.
- **Optimizer steps**: phù hợp khi muốn giới hạn số update.
- **Samples/tokens processed**: phù hợp khi batch hoặc độ dài chuỗi khác.
- **Wall-clock/compute**: phù hợp khi chi phí mỗi bước rất khác nhau.

Điều kiện quan trọng là metric ở fidelity nhỏ phải **có khả năng dự báo tương đối** kết quả khi cấp ngân sách lớn. Một cấu hình khởi đầu chậm nhưng về sau tốt có thể bị loại nhầm nếu dừng quá sớm.

### 10.2. Early stopping có thể thiên vị ai?

Một số cấu hình cần warm-up dài, scheduler có giai đoạn tăng/giảm LR, hoặc biểu diễn chỉ học được sau nhiều bước. Nếu đánh giá tất cả ở epoch 2, có thể thiên vị mô hình hội tụ nhanh ban đầu. Ngược lại, nếu một cấu hình overfit sớm, cấp ngân sách vô hạn cũng lãng phí.

Để giảm rủi ro:

- Xác định **mức ngân sách tối thiểu** đủ để mọi cấu hình biểu hiện xu hướng học.
- So sánh cùng fidelity và cùng cách tính metric.
- Ghi learning curve của các trial bị dừng, không chỉ trial thắng.
- Dùng một số trial chạy đầy đủ để kiểm tra liệu kết quả ở fidelity nhỏ có dự báo đúng không.
- Không dùng test để quyết định trial nào được cấp thêm ngân sách.

### 10.3. Dừng sớm theo validation

Early stopping thường theo dõi metric validation và dừng nếu không cải thiện sau một số lần đánh giá (`patience`). Phải ghi:

- Metric được theo dõi và hướng tốt hơn (min/max).
- Tần suất đánh giá (mỗi epoch hay mỗi số step).
- `patience`, `min_delta` và ngân sách tối đa.
- Có khôi phục **best checkpoint** hay giữ checkpoint cuối.
- Validation có đủ đại diện và không bị dùng quá mức trong nhiều vòng tuning hay không.

Early stopping tiết kiệm compute nhưng không tự tạo một benchmark công bằng nếu các mô hình được đánh giá với tần suất, patience hoặc mức ngân sách khác nhau.

## 11. Đọc đường chất lượng theo ngân sách

Một kết quả cuối cùng chỉ cho biết mô hình ở **một mốc**. Đường học (learning curve) cho biết chất lượng thay đổi thế nào theo tài nguyên:

- Metric theo **optimizer steps** cho biết tốc độ cải thiện trên mỗi lần cập nhật.
- Metric theo **epoch** cho biết mức học sau mỗi lượt dữ liệu.
- Metric theo **wall-clock** cho biết người dùng nhận được chất lượng nào sau một khoảng thời gian.
- Metric theo **compute/cost** cho biết hiệu quả sử dụng nguồn lực.

Ví dụ giả định:

| Wall-clock | CNN validation AP | Transformer validation AP |
|---:|---:|---:|
| 15 phút | 0.62 | 0.55 |
| 30 phút | 0.70 | 0.68 |
| 60 phút | 0.74 | 0.76 |
| 90 phút | 0.75 | 0.78 |

Trong ví dụ này, CNN tốt hơn trong giai đoạn ngắn; Transformer vượt lên sau khoảng 60 phút. Nếu deadline chỉ 30 phút, chọn theo kết quả tại 30 phút có thể hợp lý. Nếu có thể train 90 phút, kết luận có thể khác. **Đây là dữ liệu minh họa**, không phải kết quả của một benchmark cụ thể.

### 11.1. AUC của learning curve

Để tóm tắt chất lượng trong suốt quá trình huấn luyện, có thể tính diện tích dưới learning curve theo ngân sách \(b\):

\[
\operatorname{AULC}=\int_{b_{\min}}^{b_{\max}} q(b)\,db,
\]

với \(q(b)\) là metric đã quy ước chiều tốt hơn. Nếu so sánh giữa các khoảng ngân sách khác nhau, cần **chuẩn hóa miền tích phân** (ví dụ chia cho \(b_{\max}-b_{\min}\)) hoặc báo rõ khoảng dùng tính.

AULC có thể hữu ích khi quan tâm cả **chất lượng sớm và chất lượng cuối**, nhưng không thay thế metric tại ngân sách triển khai cụ thể. Cần xác định cách nội suy giữa các lần đánh giá, cách xử lý điểm đầu và cuối, và hướng metric (AP cao tốt, loss thấp tốt). Với loss, có thể đổi dấu hoặc dùng một định nghĩa diện tích khác, nhưng phải công bố.

### 11.2. Pareto front giữa chất lượng và chi phí

Một mô hình có thể có **quality cao nhưng cost lớn**, mô hình khác có **quality thấp hơn một chút nhưng latency/cost nhỏ hơn nhiều**. Không phải lúc nào cũng có một mô hình thắng ở mọi chiều.

~~~mermaid
flowchart LR
    A["Mô hình A\nchất lượng cao, cost cao"] --- P["Tập phương án Pareto"]
    B["Mô hình B\nchất lượng gần cao, cost thấp"] --- P
    C["Mô hình C\nchất lượng thấp, cost cao"] -. "Bị trội" .-> P
~~~

Một phương án bị **trội (dominated)** nếu tồn tại phương án khác có chất lượng ít nhất bằng và chi phí không cao hơn, đồng thời tốt hơn nghiêm ngặt ở ít nhất một chiều. Các phương án không bị trội tạo thành **Pareto frontier**. Người ra quyết định có thể chọn điểm phù hợp với giới hạn ngân sách, latency hoặc năng lượng.

Không nên gộp metric và cost thành một điểm số tùy ý khi chưa có trọng số được nghiệp vụ xác nhận. Có thể báo riêng hai trục và chỉ chuyển thành hàm tiện ích tổng hợp khi có lý do rõ.

## 12. Ngân sách trong từng miền dữ liệu học sâu

Đơn vị “một mẫu” không đồng nhất giữa các miền. Cần báo số lượng và độ dài thực tế của đơn vị dữ liệu.

| Miền | Đơn vị dữ liệu hữu ích để báo | Ngân sách có thể phù hợp | Rủi ro khi chỉ báo epoch |
|---|---|---|---|
| **Ảnh** | Số ảnh, số crop/view, tổng pixel đã xử lý | Epoch, images processed, GPU-hours | Ảnh độ phân giải khác nhau có compute rất khác |
| **Âm thanh** | Số clip, tổng giây audio, số frame spectrogram | Audio-hours, frames, steps, wall-clock | Clip dài ngắn khác nhau; augmentation/feature extraction tốn thời gian |
| **Văn bản** | Số ví dụ và số token thực tế (không chỉ token padding) | Tokens processed, steps, GPU-hours | Cùng số batch nhưng độ dài chuỗi khác nhau làm compute attention khác |
| **Chuỗi thời gian** | Số cửa sổ, timestamp, chiều dài lookback/horizon | Windows/steps/time | Cửa sổ chồng lấn có thể lặp phần lớn dữ liệu |
| **Đồ thị** | Nodes/edges, neighbor samples, subgraphs, negative candidates | Sampled edges/nodes, steps, compute | Kích thước subgraph và bậc nút biến thiên lớn |
| **Đa phương thức** | Ví dụ ghép hợp lệ và đơn vị từng modality | Samples/tokens/frames hoặc wall-clock | Một ví dụ có thể chứa nhiều modality với chi phí không đều |

### 12.1. Văn bản: token budget khác example budget

Giả sử batch có 16 câu. Một batch chứa 16×32 = 512 token thực, batch khác chứa 16×1.024 = 16.384 token. Cùng một optimizer step nhưng lượng token xử lý chênh lệch 32 lần. Với self-attention đầy đủ, chi phí attention có thể tăng gần theo bình phương độ dài chuỗi; do đó cần báo:

- Tổng token **không padding** đã xử lý.
- Context length và cách đóng gói (packing).
- Tỷ lệ padding và masking.
- Số optimizer steps, batch hiệu dụng và wall-clock.

### 12.2. Ảnh: crop và độ phân giải

Một ảnh gốc có thể tạo nhiều crop hoặc view trong augmentation. Nếu một mô hình dùng một crop 224×224 còn mô hình khác dùng nhiều crop hoặc 448×448, cùng số ảnh/epoch không phải cùng compute. Hãy ghi **số view trên mỗi ảnh**, kích thước đầu vào và tổng pixel xử lý.

### 12.3. Chuỗi thời gian: cửa sổ chồng lấn

Một chuỗi dài 10.000 timestamp có thể tạo hàng nghìn cửa sổ lookback. Nếu stride bằng 1, các cửa sổ liền nhau gần như trùng dữ liệu; “một triệu cửa sổ” không tương đương một triệu quan sát độc lập. Ngân sách nên ghi cả **số cửa sổ được xử lý** và **số thực thể/sự kiện độc lập**, đồng thời chia tập theo thời gian/thực thể để tránh leakage.

### 12.4. Đồ thị: số node/edge không cố định

Trong GNN với neighbor sampling, mỗi seed node có thể kéo theo số neighbor khác nhau. Cùng số optimizer steps, mô hình có thể xử lý số node/edge rất khác. Cần báo fanout, số hop, số node/edge trung bình và phân bố subgraph, negative sampling, cùng compute/time. Chỉ báo “50 epoch trên graph” có thể không đủ để tái lập.

## 13. Lập kế hoạch ngân sách trước khi chạy

Một kế hoạch thực nghiệm cần có **ngân sách cho mỗi trial** và **ngân sách toàn bộ nghiên cứu**.

Ví dụ giả định tổng ngân sách là 20 GPU-hours:

| Hạng mục | Tỷ lệ dự kiến | Ngân sách | Mục đích |
|---|---:|---:|---|
| Smoke test / kiểm tra pipeline | 5% | 1 GPU-hour | Phát hiện lỗi dữ liệu, shape, gradient, checkpoint |
| Tuning thô / multi-fidelity | 35% | 7 GPU-hours | Sàng lọc LR, batch, optimizer, kiến trúc |
| Tuning xác nhận | 25% | 5 GPU-hours | Chạy trial triển vọng với fidelity lớn hơn |
| Final training / nhiều seed | 25% | 5 GPU-hours | Huấn luyện cấu hình đã chọn và đo biến thiên |
| Benchmark / dự phòng | 10% | 2 GPU-hours | Đo thời gian, bộ nhớ, chạy lại lỗi hợp lệ |

Các tỷ lệ trên chỉ là **một cách phân bổ minh họa**, không phải chuẩn chung. Nếu dữ liệu mới hoặc pipeline chưa ổn định, tăng phần smoke test có thể tiết kiệm nhiều compute hơn việc khởi chạy hàng chục trial lỗi.

### 13.1. Dành ngân sách cho dữ liệu và kiểm thử pipeline

Trước khi chạy dài, cần xác nhận:

- Một batch có thể forward/backward và cập nhật trọng số.
- Loss có hữu hạn, gradient không NaN/Inf.
- Metric được tính đúng chiều, đúng đơn vị và đúng masking.
- Checkpoint lưu/khôi phục được model, optimizer, scheduler, scaler AMP và trạng thái RNG nếu cần resume chính xác.
- Train/validation/test không bị trộn, preprocessing chỉ fit trên train.
- Tốc độ xử lý và bộ nhớ đủ để ước lượng ngân sách.

Một smoke test ngắn thường có giá trị cao vì giúp phát hiện lỗi có thể làm lãng phí toàn bộ ngân sách huấn luyện.

### 13.2. Ngân sách final fit không nhất thiết bằng ngân sách trial tốt nhất

Nếu trial dùng 20 epoch để sàng lọc và chọn được cấu hình, final fit có thể được chạy lâu hơn theo một quy tắc đã định (ví dụ ngân sách tối đa 100 epoch hoặc số bước được lựa chọn bằng validation). Tuy nhiên, nếu tăng ngân sách final fit, cần ghi rõ **quy trình chọn checkpoint** và không tái sử dụng test để quyết định lúc dừng.

Một số nhóm có thể kết hợp train + validation sau khi đã chọn siêu tham số rồi huấn luyện lại trước khi test. Nếu làm vậy, phải định nghĩa cách chọn số bước cuối (ví dụ theo trung vị/best epoch của các fold) và bảo đảm test vẫn chưa được sử dụng để điều chỉnh.

## 14. Ghi log để biết ngân sách đã được tiêu thụ ở đâu

Một log hữu ích tối thiểu có:

| Trường | Ý nghĩa |
|---|---|
| `global_step` | Số optimizer updates đã thực hiện |
| `epoch` | Lượt dữ liệu hiện tại theo định nghĩa sampler |
| `samples_seen` / `tokens_seen` | Tổng lượng dữ liệu đã xử lý |
| `train_loss` | Loss train theo cách reduction đã công bố |
| `val_metric` | Metric validation và hướng tốt hơn |
| `elapsed_seconds` | Thời gian từ mốc được định nghĩa |
| `learning_rate` | LR thực tế của từng parameter group |
| `peak_memory_bytes` | Bộ nhớ đỉnh, nếu có công cụ đo |
| `checkpoint_id` | Mốc lưu và trạng thái model |
| `seed`, `config_id` | Nhận diện lần chạy và cấu hình |

Ví dụ cấu trúc log:

~~~python
import time

start_time = time.perf_counter()
global_step = 0
samples_seen = 0

for epoch in range(num_epochs):
    model.train()
    for batch in train_loader:
        x, y = batch
        batch_size = x.shape[0]

        optimizer.zero_grad(set_to_none=True)
        prediction = model(x)
        loss = loss_fn(prediction, y)
        loss.backward()
        optimizer.step()

        global_step += 1
        samples_seen += batch_size

        if global_step % log_every_steps == 0:
            elapsed = time.perf_counter() - start_time
            current_lr = [g["lr"] for g in optimizer.param_groups]
            print({
                "epoch": epoch + 1,
                "global_step": global_step,
                "samples_seen": samples_seen,
                "train_loss": float(loss.detach()),
                "elapsed_seconds": elapsed,
                "learning_rates": current_lr,
            })
~~~

Đây là **vòng lặp tối giản**: với dữ liệu GPU, cần chuyển batch và model lên cùng device; với gradient accumulation cần tăng `global_step` chỉ sau optimizer update, đồng thời theo dõi riêng `micro_step`; với AMP cần có scaler và thứ tự unscale/clip phù hợp. `samples_seen` trong ví dụ đếm số hàng của batch; với NLP nên bổ sung `tokens_seen` bằng số token hợp lệ theo attention mask.

Nếu scheduler chạy mỗi optimizer step, gọi nó ở vị trí được thiết kế sau `optimizer.step()`; nếu chạy theo epoch, gọi sau khi hoàn tất epoch. **Không đổi đơn vị scheduler** giữa các thí nghiệm mà không ghi rõ, vì cùng `num_epochs` nhưng số bước mỗi epoch có thể khác.

## 15. Quy trình chọn ngân sách và báo cáo kết quả

Một quy trình có thể tái lập:

1. **Viết câu hỏi nghiên cứu:** so sánh ở cùng số bước, cùng lượng dữ liệu, cùng thời gian hay cùng chi phí?
2. **Xác định đơn vị dữ liệu:** ảnh, clip, giây audio, token, cửa sổ, node/edge; ghi rõ sampler và padding.
3. **Ước lượng chi phí:** smoke test để đo throughput, bộ nhớ, thời gian validation và checkpoint.
4. **Chốt ngân sách trial:** steps/epochs/time/compute, mức tối thiểu và tối đa.
5. **Phân bổ tuning:** cùng ngân sách tìm kiếm, dùng multi-fidelity nếu số cấu hình lớn.
6. **Chọn bằng validation:** metric, tần suất đánh giá, patience, quy tắc checkpoint được xác định trước.
7. **Chạy final training:** nhiều seed hoặc nhiều fold khi phù hợp; lưu trạng thái đủ để tái lập.
8. **Đánh giá test độc lập:** chỉ sau khi cấu hình và chính sách lựa chọn đã chốt.
9. **Báo cáo đường chất lượng theo ngân sách:** steps, data processed, wall-clock, compute/cost.
10. **Nêu giới hạn:** phần cứng, phiên bản phần mềm, đơn vị tính FLOPs, số seed, sai số và overhead chưa tính.

### Mẫu bảng kết quả

| Model/config | Budget type | Budget used | Samples/tokens | Wall-clock | GPU-hours / cost | Validation | Test (sau chốt) |
|---|---|---:|---:|---:|---:|---:|---:|
| Baseline | Steps | Ghi số thực | Ghi số thực | Ghi số thực | Ghi số thực | Đo thực tế | Chỉ sau chọn |
| Model A | Epochs | Ghi số thực | Ghi số thực | Ghi số thực | Ghi số thực | Đo thực tế | Chỉ sau chọn |
| Model B | Time | Ghi số thực | Ghi số thực | Ghi số thực | Ghi số thực | Đo thực tế | Chỉ sau chọn |

Không để trống đơn vị khi báo số. Ví dụ “đạt 0.84 sau 20” là thiếu thông tin: 20 **epoch, nghìn steps, phút hay GPU-hours**? Đồng thời ghi **metric gì**, split nào, số seed và tỷ lệ dữ liệu.

## 16. Những sai lầm thường gặp

| Sai lầm | Vì sao không đúng | Cách khắc phục |
|---|---|---|
| So mọi mô hình cùng số epoch rồi kết luận công bằng | Số mẫu, batch, compute và thời gian có thể khác | Báo thêm steps, data processed, wall-clock và compute |
| So cùng steps nhưng batch size khác | Lượng dữ liệu đã xử lý khác nhau | Báo batch hiệu dụng và samples/tokens seen |
| Bỏ qua gradient accumulation | Micro-batch và optimizer step bị nhầm | Log cả micro-step và global optimizer step |
| Đo GPU time mà không đồng bộ | GPU thực thi bất đồng bộ với CPU | Warm-up và `torch.cuda.synchronize()` khi đo |
| Không tính validation/checkpoint vào deadline | Thời gian có model cuối bị đánh giá thiếu | Báo training-only và end-to-end |
| Đếm epoch sai với oversampling | Độ dài sampler khác số mẫu dataset | Ghi `num_samples`, replacement, drop_last |
| Chọn trial theo test | Test trở thành dữ liệu điều chỉnh | Chọn bằng validation, khóa test |
| Dừng trial quá sớm | Cấu hình khởi đầu chậm bị loại | Fidelity tối thiểu, learning curve, warm-up |
| Chỉ báo FLOPs | FLOPs không phản ánh kernel/memory/data overhead | Báo cả wall-clock, throughput và phần cứng |
| GPU-hours coi như tương đương giữa GPU khác nhau | Năng lực, giá và hiệu suất khác | Ghi model GPU, số GPU, đơn giá và utilization |
| Không tính tuning vào tổng ngân sách | Chi phí tìm model bị che khuất | Tách tuning, final fit, evaluation |
| Báo một seed duy nhất | Kết quả có thể do khởi tạo/ngẫu nhiên | Nhiều seed, trung bình và độ phân tán |
| Dùng cùng ngân sách nhưng LR schedule khác đơn vị | Lịch học có thể kết thúc ở pha khác | Xác định schedule theo step/epoch/time và ghi rõ |

## 17. Bài tập thực hành

### Bài A — Quy đổi epoch sang optimizer steps

Một tập train có **50.000 ảnh**, batch size **128**, giữ batch cuối (`drop_last=False`). Mỗi batch tạo một optimizer step. Mô hình chạy **30 epoch**.

1. Tính số optimizer steps trong một epoch.
2. Tính tổng optimizer steps.
3. Nếu chạy 10 epoch với batch size 256, tổng số steps là bao nhiêu?
4. Vì sao không thể nói hai lần chạy đã có cùng số lần cập nhật chỉ vì cùng số ảnh gốc?

### Bài B — Gradient accumulation

Một mô hình xử lý micro-batch **8 mẫu**, tích lũy gradient **4 micro-batch** rồi cập nhật. Có **2 GPU** DDP. Tập train có **10.000 mẫu**, sampler chia đều và bỏ phần dư để mỗi optimizer step đủ batch hiệu dụng.

1. Tính batch hiệu dụng.
2. Tính số optimizer steps xấp xỉ mỗi epoch khi chỉ tính các batch hiệu dụng đầy đủ.
3. Phân biệt số forward/backward micro-batch và số optimizer steps.

### Bài C — Ngân sách theo thời gian

Mô hình A xử lý 200 optimizer steps trong **40 giây**, mô hình B xử lý 200 steps trong **100 giây** trên cùng điều kiện đo. Mục tiêu là có kết quả tốt nhất trong **10 phút**. Không xét validation overhead trong câu đầu:

1. Tính steps/giây của mỗi mô hình.
2. Ước lượng số steps tối đa trong 10 phút nếu throughput giữ nguyên.
3. Nêu ít nhất ba lý do khiến ước lượng tuyến tính có thể sai trong chạy thực.

### Bài D — Ngân sách tìm kiếm

Nhóm có **12 GPU-hours**. Họ dự kiến chạy 8 trial, mỗi trial 1 GPU-hour, sau đó còn cần 2 GPU-hours để đánh giá và benchmark.

1. Cách phân bổ này có vượt ngân sách không?
2. Nếu muốn dành 3 GPU-hours cho final training, còn bao nhiêu GPU-hours cho tuning?
3. Nêu một cách sử dụng multi-fidelity để sàng lọc 8 trial.

### Bài E — So sánh theo modality

Hai Transformer cùng chạy 5.000 optimizer steps, batch size 16. Mô hình A xử lý 128 token/sequence; mô hình B xử lý 1.024 token/sequence. Cả hai dùng full self-attention.

1. Tổng token tối đa đã xử lý của mỗi mô hình (bỏ qua padding và batch cuối).
2. Tỷ lệ số token.
3. Vì sao compute attention không tăng tuyến tính theo tỷ lệ token trong trường hợp độ dài chuỗi thay đổi?
4. Những trường nào cần báo thêm để so sánh công bằng?

### Bài F — Chọn phương án theo ràng buộc

Một hệ thống cần AP tối thiểu **0.80** và ngân sách tối đa **2 GPU-hours**. Ba cấu hình có kết quả giả định:

| Cấu hình | AP validation | AP test (chỉ để minh họa kết quả sau khi đã chốt) | GPU-hours |
|---|---:|---:|---:|
| A | 0.82 | 0.81 | 1.8 |
| B | 0.85 | 0.84 | 3.0 |
| C | 0.80 | 0.79 | 1.2 |

Nếu **chỉ dùng validation để chọn** và phải tuân thủ ngân sách 2 GPU-hours, cấu hình nào khả thi và phù hợp nhất? Giải thích vì sao B không đáp ứng giới hạn dù AP validation cao hơn.

## 18. Tự đối chiếu

**Bài A:** mỗi epoch có \(\lceil50.000/128\rceil=\lceil390.625\rceil=391\) steps. 30 epoch có \(30\times391=11.730\) steps. Với batch 256: \(\lceil50.000/256\rceil=196\) steps/epoch; 10 epoch có 1.960 steps. Hai lần chạy có số epoch hoặc số ảnh gốc tương tự nhưng số lần cập nhật khác do batch size khác.

**Bài B:** batch hiệu dụng \(8\times4\times2=64\). Với sampler chia đều và chỉ dùng batch hiệu dụng đầy đủ, số steps là \(\lfloor10.000/64\rfloor=156\) mỗi epoch, dùng 9.984 lượt mẫu; 16 mẫu dư bị bỏ theo giả định. Mỗi step có 4 micro-batch trên mỗi GPU; tổng forward/backward micro-batch trên 2 GPU là \(4\times2=8\) cho một optimizer update. DDP đồng bộ gradient theo các bước backward tương ứng; chi tiết giao tiếp phụ thuộc cách triển khai accumulation/no_sync.

**Bài C:** A đạt \(200/40=5\) steps/s; B đạt \(200/100=2\) steps/s. 10 phút = 600 giây, nên ước lượng A 3.000 steps, B 1.200 steps. Ước lượng có thể sai do warm-up/compile, data loader, validation/checkpoint, tốc độ thay đổi theo độ dài batch, GPU contention, đồng bộ hoặc nhiệt độ/giới hạn công suất. Nếu deadline là end-to-end, phải trừ overhead khỏi 600 giây.

**Bài D:** 8 trial × 1 GPU-hour + 2 GPU-hours đánh giá = 10 GPU-hours, chưa vượt 12; còn 2 GPU-hours dự phòng. Nếu dành 3 GPU-hours final training và vẫn giữ 2 GPU-hours evaluation, tuning còn \(12-3-2=7\) GPU-hours. Multi-fidelity: cho cả 8 trial chạy 0.25 GPU-hour để sàng lọc, giữ 4 trial cấp thêm 0.5 GPU-hour, sau đó chọn 2 trial tốt để cấp phần còn lại; phải định nghĩa rõ metric validation và mức tối thiểu để không loại cấu hình học chậm.

**Bài E:** A xử lý \(5.000\times16\times128=10.240.000\) token; B xử lý \(5.000\times16\times1.024=81.920.000\) token; tỷ lệ là 8 lần. Thành phần attention full self-attention có quy mô theo \(T^2\), nên tăng độ dài 8 lần có thể làm phần tính attention tăng gần 64 lần cho cùng số sequence, bỏ qua các thành phần khác. Cần báo context length, token thực/padding, hidden dimension, số layer/head, attention implementation, precision, batch hiệu dụng, throughput, FLOPs và phần cứng.

**Bài F:** B vượt ngân sách 2 GPU-hours nên không khả thi theo ràng buộc, dù AP validation cao. A có AP validation 0.82 đạt ngưỡng 0.80 trong 1.8 GPU-hours, nên là phương án phù hợp nhất trong các cấu hình khả thi. C không đạt ngưỡng validation 0.80? C bằng đúng 0.80, do đó đạt nếu điều kiện là **tối thiểu 0.80**; tuy nhiên A có AP validation cao hơn trong ngân sách và vẫn khả thi. AP test chỉ được báo sau khi chọn, không được dùng để quyết định giữa A và C.

## 19. Ghi nhớ

- **Epoch, optimizer step, sample/token processed, wall-clock, FLOPs, GPU-hours và tiền tệ** là các đơn vị ngân sách khác nhau; luôn ghi rõ đơn vị.
- **Cùng epoch** không bảo đảm cùng số bước, lượng dữ liệu hoặc compute. **Cùng step** không bảo đảm cùng batch hiệu dụng, token, FLOPs hay thời gian.
- **Gradient accumulation và DDP** làm thay đổi quan hệ giữa micro-batch, batch hiệu dụng và optimizer step; phải ghi rõ cách xử lý batch cuối.
- **Wall-clock** cần xác định phạm vi đo, warm-up, validation, checkpoint, data loading và đồng bộ phần cứng. FLOPs không thay thế thời gian thực.
- **Tuning, final training và evaluation** cần ngân sách riêng; multi-fidelity có thể tiết kiệm nhưng phải tránh dừng nhầm cấu hình khởi đầu chậm.
- **Learning curve và Pareto frontier** cho thấy chất lượng theo tài nguyên, giúp chọn mô hình phù hợp deadline, chi phí và mục tiêu.
- **Validation chọn cấu hình; test đánh giá sau khi chốt.** Báo nhiều seed, phần cứng, dữ liệu đã xử lý, thời gian và chi phí để kết quả có thể tái lập.

Một thiết kế thực nghiệm tốt không chỉ hỏi **“mô hình đạt được metric nào?”**, mà còn trả lời **“đạt metric đó sau bao nhiêu dữ liệu, bước cập nhật, thời gian và chi phí?”**. Chọn đơn vị ngân sách đúng giúp so sánh công bằng hơn giữa CNN, Transformer, mô hình âm thanh, chuỗi thời gian và GNN, đồng thời biến kết quả nghiên cứu thành quyết định kỹ thuật có thể triển khai.
