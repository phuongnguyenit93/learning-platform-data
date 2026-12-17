# Warmup, batching động và xử lý kích thước đầu vào thay đổi

> **Chương:** Triển khai suy luận  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình đã huấn luyện có thể dự đoán chính xác trong notebook nhưng hoạt động kém khi đưa vào production. Request đầu tiên có thể chậm vì runtime phải khởi tạo CUDA context, cấp phát bộ nhớ hoặc biên dịch kernel. Khi nhiều request đến cùng lúc, xử lý từng request riêng lẻ làm GPU không được tận dụng hết. Khi input có độ dài hoặc kích thước khác nhau, batching trực tiếp có thể thất bại vì tensor không cùng shape hoặc lãng phí compute do padding quá nhiều.

Ba kỹ thuật thường được dùng để xử lý các vấn đề này là **warmup**, **dynamic batching** và **shape bucketing/padding**:

- Warmup chạy trước một số lượt suy luận đại diện để chuẩn bị runtime và các kernel thường dùng trước khi nhận traffic thật.
- Dynamic batching gom nhiều request tương thích thành một batch trong giới hạn thời gian chờ và kích thước batch.
- Shape bucketing phân nhóm input theo kích thước gần nhau; padding hoặc truncation tạo tensor batch có shape hợp lệ trong từng nhóm.

Các kỹ thuật phải được thiết kế cùng nhau. Warmup cần bao phủ những shape và batch size sẽ xuất hiện trong serving. Dynamic batching chỉ ghép những request có cùng semantics và tương thích về model, dtype, device và shape. Shape bucketing giúp giảm padding nhưng có thể tạo nhiều queue; mỗi queue riêng lại làm request chờ lâu hơn nếu traffic thấp.

Bài học này giải thích cách thiết kế các thành phần trên cho hệ thống suy luận ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Ví dụ dùng PyTorch để warmup model, tạo batch có sequence lengths khác nhau và xây dựng một dynamic batching scheduler bất đồng bộ ở mức minh họa. Phần cuối trình bày cách đo latency/throughput và chọn cấu hình theo SLO.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cold-start latency với steady-state inference latency.
2. Giải thích mục đích và cách thiết kế warmup theo shape, batch size và dtype.
3. Mô tả dynamic batching, maximum batch size, queue delay và preferred batch sizes.
4. Phân tích đánh đổi giữa batching throughput, queueing delay và tail latency.
5. Xử lý variable-length sequences bằng padding, masks, truncation và bucketing.
6. Chọn chiến lược batching cho ảnh, âm thanh, chuỗi thời gian và đồ thị.
7. Thiết kế queue/scheduler để gom request mà vẫn giữ đúng kết quả cho từng caller.
8. Xác định điều kiện tương thích trước khi ghép request vào cùng batch.
9. Đo latency p50/p95/p99, throughput và batch-size distribution.
10. Thiết kế readiness, backpressure, timeout và fallback cho inference service.

## 1. Đường đi của một inference request

### 1.1. Các giai đoạn

Một request serving thường đi qua các bước:

1. Nhận request và xác thực.
2. Decode/parse payload.
3. Tiền xử lý và chuẩn hóa input.
4. Đưa request vào queue.
5. Chờ dynamic batcher gom các request tương thích.
6. Chạy forward trên CPU/GPU/NPU.
7. Hậu xử lý output.
8. Serialize và trả response.

End-to-end latency có thể phân rã:

$$
T_{\mathrm{request}}
=
T_{\mathrm{queue}}
+
T_{\mathrm{preprocess}}
+
T_{\mathrm{batch\ wait}}
+
T_{\mathrm{inference}}
+
T_{\mathrm{postprocess}}
+
T_{\mathrm{serialization}}.
$$

Trong một số hệ thống, batch wait nằm trong queue time; khi đo cần định nghĩa rõ để không cộng hai lần. Nếu request đi qua nhiều service, tổng latency còn gồm network và downstream calls.

### 1.2. Latency và throughput

- **Latency:** thời gian từ khi request đến hệ thống tới khi response được trả về.
- **Throughput:** số request hoặc sample xử lý trong một đơn vị thời gian.
- **Batch size:** số request/samples được xử lý trong một lần forward.
- **Concurrency:** số request đang được xử lý hoặc chờ đồng thời.
- **Queueing delay:** thời gian request chờ trước khi được xử lý.
- **Tail latency:** phần đuôi của phân phối latency, thường theo dõi p95 và p99.

Batch lớn thường tăng throughput vì amortize kernel launch và tận dụng GPU tốt hơn. Tuy nhiên, batch lớn có thể làm request đầu tiên chờ lâu hơn và tăng thời gian hoàn thành của từng request. Mục tiêu production thường là đạt throughput cần thiết trong khi vẫn giữ p95/p99 dưới SLO.

### 1.3. Cold start và steady state

Cold start có thể bao gồm:
- Khởi tạo process và runtime.
- Tạo CUDA context.
- Load checkpoint và allocate weights.
- Khởi tạo memory pools.
- Chọn/tối ưu kernel cho shape.
- Biên dịch graph hoặc kernel nếu dùng compiler.
- Nạp tokenizer, vocabulary, preprocessing assets hoặc engine.

Steady state là trạng thái sau khi các bước khởi tạo quan trọng đã hoàn tất và hệ thống xử lý traffic liên tục. Không nên trộn cold-start latency với steady-state latency khi báo cáo; cả hai đều quan trọng nhưng phục vụ mục tiêu vận hành khác nhau.

## 2. Warmup là gì và vì sao cần?

### 2.1. Khái niệm warmup

Warmup là chạy một số lượt forward đại diện trước khi service nhận traffic production hoặc trước khi bắt đầu benchmark. Mục tiêu là kích hoạt các đường chạy thường dùng và giảm chi phí khởi tạo phát sinh ở request đầu tiên.

Warmup có thể giúp:
- Khởi tạo CUDA context và runtime state.
- Kích hoạt kernel path và memory allocation.
- Cho backend autotuning chọn thuật toán phù hợp với shape.
- Trigger compilation/cache khi dùng torch.compile hoặc runtime có compilation.
- Phát hiện lỗi shape, dtype, device hoặc memory sớm.

Warmup không làm model học thêm và không thay đổi weights nếu model ở evaluation mode. Nó cũng không bảo đảm mọi request sau đó có latency giống nhau: cache miss, contention, shape mới, GPU clock/power state hoặc tải hệ thống vẫn có thể làm latency biến động.

### 2.2. Warmup phải dùng đúng execution path

Warmup nên tương đồng với production về:
- Model checkpoint và phiên bản.
- Device và precision/dtype.
- Batch sizes thường gặp.
- Input shapes hoặc shape buckets.
- Preprocessing và model wrapper.
- Runtime/compiler configuration.

Nếu production dùng batch 1 và batch 8, chỉ warmup batch 1 chưa chắc chuẩn bị đầy đủ kernel/memory behavior cho batch 8. Với model nhận ảnh nhiều kích thước, cần warmup những resolution/bucket thường xuất hiện hoặc các shape profile được hỗ trợ.

### 2.3. Evaluation mode và inference mode

Với PyTorch, thường dùng:

- `model.eval()` để tắt behavior huấn luyện như Dropout và dùng running statistics của BatchNorm.
- `torch.inference_mode()` để chạy forward không xây autograd graph, giảm overhead và memory.

`eval()` và `inference_mode()` có vai trò khác nhau; dùng cả hai khi serving inference thông thường. Nếu quên `eval()`, warmup có thể cập nhật BatchNorm running statistics hoặc tạo output stochastic do Dropout, làm thay đổi behavior của model.

### 2.4. Ví dụ warmup cho CNN

Ví dụ sau giả định model nhận tensor ảnh NCHW:

```python
import torch


def warmup_image_model(
    model,
    device,
    input_specs,
    dtype=torch.float32,
    warmup_steps=10,
):
    """input_specs gồm các tuple (batch_size, height, width)."""
    model.eval()

    with torch.inference_mode():
        for batch_size, height, width in input_specs:
            dummy = torch.zeros(
                batch_size,
                3,
                height,
                width,
                device=device,
                dtype=dtype,
            )

            for _ in range(warmup_steps):
                _ = model(dummy)

    if device.type == "cuda":
        torch.cuda.synchronize(device)
```

Ví dụ gọi:

```python
device = torch.device("cuda:0")
model = model.to(device)

warmup_image_model(
    model,
    device,
    input_specs=[
        (1, 224, 224),
        (4, 224, 224),
        (8, 224, 224),
        (1, 384, 384),
    ],
    dtype=torch.float32,
    warmup_steps=10,
)
```

Model phải hỗ trợ dtype đã chọn; nếu dùng autocast, warmup cần dùng cùng autocast context như production. Không nên tạo một tensor FP16 rồi giả định model FP32 sẽ tự hoạt động đúng trong mọi kiến trúc.

### 2.5. Warmup với autocast

Nếu serving sử dụng AMP, warmup nên phản ánh precision path đó:

```python
def warmup_with_amp(model, sample_batches, device):
    model.eval()

    with torch.inference_mode():
        for sample in sample_batches:
            sample = sample.to(device, non_blocking=True)

            with torch.autocast(
                device_type=device.type,
                dtype=torch.float16,
                enabled=(device.type == "cuda"),
            ):
                _ = model(sample)

    if device.type == "cuda":
        torch.cuda.synchronize(device)
```

Với BF16, thay dtype tương ứng nếu phần cứng và model hỗ trợ. Một số model cần nhiều input tensors hoặc attention masks; warmup wrapper phải tạo đủ arguments giống đường inference thật.

### 2.6. Warmup khi dùng torch.compile

`torch.compile` có thể biên dịch graph trong các lần gọi đầu tiên. Warmup cần chạy sau khi model được compile và bao phủ các shape/dtype/batch profiles cần dùng. Một số compiler có thể tạo nhiều graph cho các shape khác nhau hoặc fallback khi shape thay đổi.

Không nên giả định một lượt warmup duy nhất đại diện cho tất cả input shapes. Cũng cần đo riêng thời gian compile/startup nếu cold-start là một yêu cầu production quan trọng.

### 2.7. Warmup và autotuning

Một số backend có thể benchmark nhiều kernel để chọn thuật toán. Ví dụ `torch.backends.cudnn.benchmark=True` có thể cải thiện performance cho các convolution shapes lặp lại, nhưng có chi phí tìm kiếm và có thể phát sinh cho từng shape mới. Với input shapes biến thiên liên tục, autotuning có thể tăng startup cost hoặc tạo nhiều lựa chọn kernel.

Cần cân nhắc:
- Shape có lặp lại thường xuyên không?
- Có thể giới hạn vào một số shape buckets không?
- Startup budget có cho phép autotuning không?
- Cần deterministic behavior hay không?
- Có thể dùng engine/profile cố định không?

### 2.8. Warmup không phải benchmark

Warmup iterations không nên đưa vào phép đo steady-state latency. Benchmark nên:
1. Load model và cấu hình runtime.
2. Warmup theo shape/batch profiles.
3. Synchronize device.
4. Reset hoặc ghi nhận trạng thái đo.
5. Chạy workload đo độc lập.
6. Báo phân phối latency và throughput.

Ngoài steady-state benchmark, nên đo cold-start time từ process start đến readiness để biết service mất bao lâu trước khi nhận traffic.

## 3. Dynamic batching

### 3.1. Static batching và dynamic batching

**Static batching:** caller hoặc upstream tạo sẵn batch có kích thước cố định. Cách này đơn giản nhưng không phù hợp nếu request đến rời rạc hoặc traffic thay đổi.

**Dynamic batching:** server nhận request độc lập, đưa vào queue rồi tự gom nhiều request thành batch khi:
- Batch đạt `max_batch_size`.
- Thời gian chờ đạt `max_queue_delay`.
- Một preferred batch size phù hợp đã đạt.
- Request sắp hết deadline/SLO.
- Scheduler quyết định dispatch để tránh chờ thêm.

Dynamic batching hữu ích khi nhiều client gửi request nhỏ và model có throughput tốt hơn trên batch lớn.

### 3.2. Các tham số chính

| Tham số | Ý nghĩa | Tác động |
| --- | --- | --- |
| `max_batch_size` | Số request tối đa trong batch | Giới hạn memory và thời gian forward |
| `max_queue_delay` | Thời gian tối đa chờ để gom batch | Đánh đổi latency lấy throughput |
| Preferred batch sizes | Các kích thước batch muốn dispatch ưu tiên | Có thể phù hợp kernel/runtime tối ưu |
| Queue capacity | Số request tối đa chờ | Giới hạn memory và backpressure |
| Request deadline | Thời điểm response cần hoàn tất | Giúp scheduler quyết định dispatch hoặc reject |
| Model/shape key | Nhóm request tương thích | Tránh ghép input không cùng execution path |

Không có một bộ tham số tốt cho mọi model. Cần đo bằng traffic pattern thực tế hoặc load test có phân phối tương tự production.

### 3.3. Cách scheduler gom batch

Một scheduler đơn giản có thể hoạt động như sau:

1. Request đến, được xác thực và preprocess.
2. Tính batch key từ model version, dtype, shape bucket và các điều kiện tương thích.
3. Đưa request vào queue tương ứng.
4. Worker lấy request đầu tiên, bắt đầu một cửa sổ chờ.
5. Tiếp tục lấy request tương thích cho đến khi đạt max batch size hoặc hết queue delay.
6. Dispatch batch tới model.
7. Tách output theo đúng thứ tự request và trả về từng caller.

Mỗi request cần giữ future/callback riêng để nhận đúng output. Không được chỉ trả một batch tensor cho caller đầu tiên.

### 3.4. Maximum queue delay

Nếu max queue delay quá nhỏ:
- Nhiều batch chỉ có một hoặc hai request.
- Throughput thấp.
- GPU có thể chưa được tận dụng tốt.

Nếu max queue delay quá lớn:
- Queueing latency tăng.
- p95/p99 có thể vượt SLO.
- Request timeout hoặc client retry có thể làm tải tăng thêm.

Một quy tắc vận hành là dispatch khi batch đủ lớn hoặc khi request đầu tiên đã chờ gần hết giới hạn. Deadline của từng request có thể ngắn hơn queue delay mặc định; scheduler nên ưu tiên dispatch sớm hoặc reject request không còn đủ thời gian hoàn thành.

### 3.5. Preferred batch sizes

Một số runtime có thể tối ưu cho batch size như 4, 8 hoặc 16. Preferred sizes cho phép scheduler cố gắng đạt các mốc này, nhưng không nên đợi vô hạn để đạt một batch size đẹp.

Ví dụ:
- Nếu queue đạt 8 requests, dispatch ngay.
- Nếu chỉ có 5 requests và queue delay hết, dispatch batch 5 nếu model hỗ trợ.
- Nếu request deadline sắp tới, dispatch batch nhỏ hơn.

### 3.6. Dynamic batching và queueing theory

Khi arrival rate tăng, queueing delay có thể tăng nhanh nếu service rate gần chạm capacity. Batch lớn có thể tăng service throughput, nhưng cũng làm thời gian phục vụ một batch dài hơn và có thể gây head-of-line blocking.

Cần theo dõi:
- Request arrival rate.
- Queue depth và queue wait time.
- Batch size distribution.
- Batch inference time.
- GPU utilization.
- Timeout/rejection rate.
- p50/p95/p99 end-to-end latency.

Nếu queue liên tục tăng, chỉ tăng max queue delay không giải quyết overload. Cần scale replicas, tăng throughput, giới hạn admission hoặc giảm request cost.

## 4. Điều kiện tương thích để ghép request

### 4.1. Không phải request nào cũng ghép được

Trước khi batch, cần kiểm tra:
- Cùng model/checkpoint/version.
- Cùng task hoặc output semantics.
- Cùng dtype và precision path.
- Cùng device hoặc execution engine.
- Cùng input rank và tensor layout.
- Shape tương thích hoặc cùng bucket.
- Cùng preprocessing/normalization.
- Cùng decoding/generation settings nếu output phụ thuộc cấu hình.

Với multi-tenant serving, có thể cần tách queue theo tenant hoặc security context nếu batching chung có nguy cơ trộn trạng thái, adapter hoặc policy riêng.

### 4.2. Batch key

Một batch key có thể chứa:

```python
def make_batch_key(request):
    return (
        request.model_version,
        request.dtype,
        request.device,
        request.shape_bucket,
        request.task_name,
        request.adapter_id,
    )
```

Đây chỉ là ví dụ. Chỉ đưa trường thực sự ảnh hưởng đến compatibility vào key; quá nhiều key làm queue bị phân mảnh, quá ít key có thể ghép những request không tương thích.

### 4.3. Preserve request ordering

Khi gom request A, B, C thành một batch, output sau forward phải được ánh xạ lại:
- Output index 0 trả về A.
- Output index 1 trả về B.
- Output index 2 trả về C.

Không giả định request completion order luôn bằng arrival order nếu có nhiều workers hoặc queues. Dùng request ID/future để gắn output chính xác.

## 5. Xử lý variable-length input bằng padding và masks

### 5.1. Vì sao tensor batch cần cùng shape?

Một tensor batch dense thường có shape:

$$
X\in\mathbb R^{B\times L\times D},
$$

trong đó:
- $B$ là batch size.
- $L$ là sequence length.
- $D$ là feature dimension.

Nếu mỗi request có sequence length khác nhau, không thể stack trực tiếp các tensors có chiều $L$ khác nhau. Padding thêm phần tử giả để tạo chiều dài chung; mask cho model biết vị trí nào là padding.

### 5.2. Padding và attention mask

Với token sequences:
- `input_ids` có thể pad bằng `pad_token_id`.
- `attention_mask=1` cho token thật.
- `attention_mask=0` cho padding.
- Model phải thực sự sử dụng mask; chỉ thêm zeros không bảo đảm model bỏ qua padding.

Với regression/time-series:
- Padding có thể dùng zero hoặc giá trị trung tính sau normalization.
- Cần valid mask để loss và pooling không tính phần padding.
- Không để padded timesteps ảnh hưởng vào target hoặc metric.

### 5.3. Truncation

Nếu input dài hơn giới hạn:
- Truncate đầu, cuối hoặc giữ vùng quan trọng theo task.
- Chunk thành nhiều cửa sổ nếu cần giữ toàn bộ thông tin.
- Từ chối request nếu vượt giới hạn an toàn.
- Báo rõ truncation trong metadata/log nếu nó ảnh hưởng kết quả.

Truncation là thay đổi thông tin đầu vào, không chỉ là thao tác kỹ thuật. Cần xác định chính sách theo semantics của bài toán.

### 5.4. PyTorch collate cho token sequences

```python
import torch


def collate_token_sequences(
    sequences,
    pad_token_id=0,
    max_length=512,
):
    if not sequences:
        raise ValueError("Batch không được rỗng")

    lengths = [min(len(seq), max_length) for seq in sequences]
    if any(length == 0 for length in lengths):
        raise ValueError("Sequence rỗng cần được xử lý trước batching")

    batch_length = max(lengths)

    input_ids = torch.full(
        (len(sequences), batch_length),
        fill_value=pad_token_id,
        dtype=torch.long,
    )
    attention_mask = torch.zeros(
        (len(sequences), batch_length),
        dtype=torch.long,
    )

    for index, sequence in enumerate(sequences):
        tokens = torch.as_tensor(
            sequence[:max_length],
            dtype=torch.long,
        )
        length = tokens.numel()
        input_ids[index, :length] = tokens
        attention_mask[index, :length] = 1

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "lengths": torch.tensor(lengths, dtype=torch.long),
    }
```

Code pad theo độ dài lớn nhất trong batch sau khi truncate tại `max_length`. Trong serving, có thể pad lên bucket boundary để tái sử dụng kernel/compiled graph; khi đó batch tensor có thể dài hơn `batch_length` một chút.

### 5.5. Shape bucketing cho sequences

Bucketing nhóm sequences theo độ dài gần nhau. Ví dụ buckets 64, 128, 256 và 512 tokens:
- Sequence dài 45 vào bucket 64.
- Sequence dài 100 vào bucket 128.
- Sequence dài 190 vào bucket 256.
- Sequence dài 420 vào bucket 512.

```python
def choose_length_bucket(length, boundaries=(64, 128, 256, 512)):
    for boundary in boundaries:
        if length <= boundary:
            return boundary
    raise ValueError("Sequence vượt giới hạn hỗ trợ")


def collate_bucketed_sequences(
    sequences,
    pad_token_id=0,
    boundaries=(64, 128, 256, 512),
):
    if not sequences or any(len(sequence) == 0 for sequence in sequences):
        raise ValueError("Cần batch gồm các sequence không rỗng")

    lengths = [len(sequence) for sequence in sequences]
    bucket_length = choose_length_bucket(
        max(lengths),
        boundaries,
    )

    input_ids = torch.full(
        (len(sequences), bucket_length),
        pad_token_id,
        dtype=torch.long,
    )
    attention_mask = torch.zeros_like(input_ids)

    for index, sequence in enumerate(sequences):
        tokens = torch.as_tensor(sequence, dtype=torch.long)
        input_ids[index, :len(tokens)] = tokens
        attention_mask[index, :len(tokens)] = 1

    return input_ids, attention_mask, bucket_length
```

Hàm giả định mọi sequence đã được kiểm tra giới hạn và không dài hơn bucket tối đa. Trong production cần quy định truncation/chunking/rejection trước khi gọi collate. Bucketing giảm padding trung bình nhưng tạo nhiều queue; nếu traffic ở mỗi bucket thấp, queue delay có thể tăng.

### 5.6. Padding efficiency

Có thể ước lượng tỷ lệ token hữu ích:

$$
\eta_{\mathrm{padding}}
=
\frac{\sum_{i=1}^{B}L_i}
{B\cdot L_{\max}}.
$$

Nếu một batch có lengths 20, 25, 28 và 120, padding lên 120 tạo hiệu suất token hữu ích thấp. Shape bucketing có thể gom sequence gần độ dài để tăng hiệu suất.

Đây là chỉ số đơn giản theo số token, chưa phản ánh chính xác FLOPs của mọi kiến trúc. Với self-attention dense, chi phí theo sequence length có thể tăng gần bậc hai, nên padding dư thừa có thể còn đắt hơn tỷ lệ token cho thấy.

## 6. Xử lý input size thay đổi theo modality

### 6.1. Ảnh

Các ảnh có thể khác:
- Height/width.
- Aspect ratio.
- Số channels.
- Resolution hoặc crop policy.

Chiến lược:
- Resize/crop về một resolution cố định nếu task cho phép.
- Pad ảnh về kích thước chung trong batch và tạo valid mask nếu model hỗ trợ.
- Bucket theo resolution/aspect ratio.
- Dùng model/runtime hỗ trợ dynamic shapes.
- Giới hạn maximum pixels để tránh memory exhaustion.

Với object detection/segmentation, resize và padding có thể ảnh hưởng geometry, boxes và masks; cần cập nhật tọa độ đúng. Nếu model nhận list ảnh riêng lẻ (như một số detection models), không nhất thiết phải stack thành một tensor dense duy nhất.

### 6.2. Âm thanh

Input audio thay đổi theo:
- Sample rate.
- Số channels.
- Duration.
- Frame count sau STFT/log-mel.
- Chunk/streaming state.

Cần chuẩn hóa sample rate/channel policy trước batching. Có thể bucket theo số frames hoặc duration, pad waveform/spectrogram và truyền lengths/masks. Với streaming ASR, state của từng stream phải được giữ riêng; không trộn state giữa users khi batch.

### 6.3. Văn bản

Input text thay đổi theo:
- Token count sau tokenizer.
- Padding side.
- Special tokens.
- Generation parameters.
- Cache length khi autoregressive decoding.

Có thể bucket theo token length, dùng attention masks và tách prefill với decode nếu runtime có scheduler hỗ trợ. Request có model version, adapter, decoding settings hoặc cache semantics khác nhau có thể cần batch key khác.

### 6.4. Chuỗi thời gian

Chuỗi thời gian thay đổi theo:
- Window length.
- Sampling frequency.
- Số sensors/features.
- Missing values.
- Forecast horizon.

Cần resample hoặc chuẩn hóa time grid theo quy tắc rõ ràng; pad/mask nếu model hỗ trợ; tránh dùng dữ liệu tương lai khi tạo cửa sổ. Batch key cần xét feature schema và sampling interval nếu chúng làm thay đổi semantics.

### 6.5. Đồ thị

Graph batches thường có số nodes/edges khác nhau. Thay vì pad toàn bộ adjacency matrices tới cùng kích thước, graph framework có thể ghép disjoint graphs thành một graph lớn và giữ batch vector để nhận biết node thuộc graph nào. Cần bảo đảm:
- Không tạo edges nối giữa các graph độc lập.
- Batch vector và node offsets đúng.
- Giới hạn tổng nodes/edges trong một batch.
- Tách queue theo graph schema/model configuration khi cần.

Với graph neural networks, batch size theo số graphs có thể gây mất cân bằng compute; nên theo dõi tổng nodes/edges hoặc estimated FLOPs, không chỉ số graphs.

## 7. Dynamic batching scheduler: ví dụ bất đồng bộ

### 7.1. Request queue và future

Mỗi request cần một future để caller nhận output tương ứng. Queue được tách theo batch key để worker chỉ gom những request tương thích.

Đoạn code sau là skeleton minh họa. `infer_batch` được cung cấp dưới dạng hàm async để phần chạy model có thể được chuyển tới inference worker/thread chuyên dụng; không nên chạy một forward GPU blocking dài trực tiếp trên event loop xử lý request.

```python
import asyncio
from dataclasses import dataclass


@dataclass
class PendingRequest:
    payload: object
    future: asyncio.Future
    enqueued_at: float


class AsyncDynamicBatcher:
    def __init__(
        self,
        infer_batch,
        batch_key,
        max_batch_size=16,
        max_queue_delay_ms=5,
        max_queue_size=1024,
    ):
        self.infer_batch = infer_batch
        self.batch_key = batch_key
        self.max_batch_size = max_batch_size
        self.max_queue_delay_s = max_queue_delay_ms / 1000.0
        self.max_queue_size = max_queue_size
        self.queues = {}
        self.workers = {}

    async def submit(self, payload):
        loop = asyncio.get_running_loop()
        key = self.batch_key(payload)

        if key not in self.queues:
            queue = asyncio.Queue(maxsize=self.max_queue_size)
            self.queues[key] = queue
            self.workers[key] = asyncio.create_task(
                self._serve_queue(queue)
            )

        future = loop.create_future()
        request = PendingRequest(
            payload=payload,
            future=future,
            enqueued_at=loop.time(),
        )

        try:
            self.queues[key].put_nowait(request)
        except asyncio.QueueFull:
            raise RuntimeError("Inference queue is full")

        return await future

    async def _serve_queue(self, queue):
        loop = asyncio.get_running_loop()

        while True:
            first = await queue.get()
            batch = [first]
            deadline = first.enqueued_at + self.max_queue_delay_s

            while len(batch) < self.max_batch_size:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    break

                try:
                    request = await asyncio.wait_for(
                        queue.get(),
                        timeout=remaining,
                    )
                except asyncio.TimeoutError:
                    break

                batch.append(request)

            active = [
                request for request in batch
                if not request.future.cancelled()
            ]

            try:
                if active:
                    outputs = await self.infer_batch(
                        [request.payload for request in active]
                    )
                    if len(outputs) != len(active):
                        raise RuntimeError(
                            "infer_batch trả sai số lượng outputs"
                        )

                    for request, output in zip(active, outputs):
                        if not request.future.done():
                            request.future.set_result(output)

            except Exception as error:
                for request in active:
                    if not request.future.done():
                        request.future.set_exception(error)

            finally:
                for _ in batch:
                    queue.task_done()
```

### 7.2. Cách sử dụng

`batch_key` phải trả về một key hashable mô tả compatibility. Ví dụ:

```python
def request_batch_key(request):
    return (
        request.model_version,
        request.dtype,
        request.device,
        request.shape_bucket,
        request.task_name,
        request.adapter_id,
    )
```

`infer_batch(payloads)` cần trả một danh sách outputs cùng thứ tự với payloads. Batcher giữ liên kết request/future để mỗi caller nhận đúng output. Nếu tenant, session state hoặc decoding configuration làm thay đổi semantics hay quyền truy cập, chúng cũng phải được xét trong compatibility key hoặc tách queue riêng.

### 7.3. Giới hạn của skeleton

Đây không phải một server production hoàn chỉnh. Khi triển khai thật cần bổ sung:
- Graceful shutdown và hủy worker tasks.
- Request deadline, cancellation và timeout.
- Queue admission control và backpressure.
- Metrics queue depth, batch size, wait time và inference time.
- Giới hạn số bucket/queues.
- Điều phối GPU trung tâm để nhiều bucket workers không tranh GPU thiếu kiểm soát.
- Xử lý lỗi model/runtime và retry policy.
- Bảo vệ tenant/session context và dữ liệu nhạy cảm.
- Giám sát memory, overload và autoscaling.

Một worker riêng cho mỗi bucket có thể tạo nhiều forward đồng thời. Nếu model/runtime không an toàn với concurrency hoặc GPU đã bão hòa, nên dùng một GPU scheduler có giới hạn concurrency hoặc gom nhiều queues vào cùng một dispatch loop.

## 8. Batching và autoregressive generation

### 8.1. Prefill và decode

Trong language model serving:
- **Prefill:** xử lý prompt tokens để tạo KV cache.
- **Decode:** sinh token từng bước dựa trên KV cache.

Hai giai đoạn có đặc tính compute/memory khác nhau. Dynamic batching cho decode có thể ghép sequences đang ở các bước sinh khác nhau, thường gọi là continuous batching hoặc iteration-level batching trong các serving engines chuyên dụng.

### 8.2. Vì sao batch generation phức tạp hơn?

Mỗi sequence có thể:
- Có prompt length khác nhau.
- Sinh số token khác nhau.
- Kết thúc ở thời điểm khác nhau.
- Có decoding parameters khác nhau.
- Sử dụng KV cache với kích thước khác nhau.

Scheduler phải quản lý sequence lifecycle, cache allocation, finished requests và token budget. Một batch cố định từ đầu đến cuối dễ lãng phí compute khi các sequences kết thúc không đồng thời.

### 8.3. Continuous batching

Continuous batching cho phép thêm request mới vào các iteration tiếp theo và loại request đã hoàn tất khỏi batch đang chạy, tùy runtime. Nó cải thiện utilization trong generation workloads nhưng cần quản lý cache, fairness và deadlines cẩn thận.

Không nên nhầm dynamic batching thông thường ở request-level với continuous batching ở token-iteration level; hai cơ chế có đơn vị lập lịch khác nhau.

## 9. Warmup và dynamic batching phối hợp thế nào?

### 9.1. Warmup theo batch profiles

Nếu scheduler tạo batch sizes 1, 2, 4, 8 và 16, warmup có thể chuẩn bị các batch sizes thường gặp. Với variable input, kết hợp batch size và shape buckets.

Ví dụ profile:

| Modality | Shape buckets | Batch sizes có thể warmup |
| --- | --- | --- |
| Ảnh | 224², 320², 384² | 1, 4, 8 |
| Văn bản | 64, 128, 256, 512 tokens | 1, 4, 8 |
| Âm thanh | 2, 5, 10 giây hoặc frame buckets | 1, 2, 4 |
| Chuỗi thời gian | 64, 128, 256 steps | 1, 8, 16 |
| Đồ thị | Buckets theo nodes/edges | Theo memory budget |

Không cần warmup mọi tổ hợp có thể có. Chọn profiles phổ biến và quan trọng theo traffic; những shape hiếm có thể dùng fallback path hoặc được warmup theo cơ chế có kiểm soát.

### 9.2. Shape explosion

Nếu mỗi input shape khác nhau đều tạo một compilation/autotuning profile riêng, số variants có thể tăng rất lớn:
- Cache phình to.
- Startup warmup kéo dài.
- Memory fragmentation hoặc memory pressure.
- Kernel selection/compilation overhead.
- Khó kiểm soát latency.

Shape bucketing giới hạn số variants bằng cách ánh xạ nhiều shapes vào một số bucket cố định. Bucket quá thô làm padding lãng phí; bucket quá mịn làm queue phân mảnh và tăng số profiles.

### 9.3. Readiness gate

Service chỉ nên nhận traffic khi:
- Model và dependencies load thành công.
- Device/runtime đã khởi tạo.
- Warmup profiles bắt buộc đã chạy.
- Output sanity checks đạt.
- Health/readiness checks thành công.

Liveness và readiness khác nhau: process có thể còn sống nhưng model chưa sẵn sàng nhận traffic. Với rollout nhiều replicas, readiness gate tránh gửi request vào worker đang load/warmup.

## 10. Đo lường latency, throughput và hiệu quả batching

### 10.1. Đo end-to-end latency

Latency của request nên đo từ lúc server nhận request đến khi response sẵn sàng, bao gồm queue wait và batch wait. Nếu chỉ đo thời gian model forward, bạn có thể thấy inference rất nhanh trong khi người dùng vẫn chờ lâu.

Nên báo:
- p50: latency trung vị.
- p90/p95: tail latency phổ biến.
- p99: tail latency nghiêm trọng.
- Max/timeout rate trong một cửa sổ đủ lớn.
- Queue wait và batch wait riêng.
- Inference time riêng.

### 10.2. Throughput và batch statistics

Ghi:
- Requests/sec và samples/sec.
- Average/median batch size.
- Batch size distribution.
- Queue depth.
- Batch dispatch reason (full, timeout, deadline).
- GPU utilization và memory.
- Error, rejection và timeout rates.

Average batch size cao không nhất thiết tốt nếu p99 latency vượt SLO hoặc một số requests bị starvation.

### 10.3. Benchmark GPU đúng cách

CUDA operations bất đồng bộ. Khi đo wall-clock time, cần đồng bộ trước khi kết thúc phép đo:

```python
import time
import torch


@torch.inference_mode()
def measure_batch_latency(model, inputs, warmup=20, repeats=100):
    model.eval()

    for _ in range(warmup):
        _ = model(inputs)

    if inputs.is_cuda:
        torch.cuda.synchronize(inputs.device)

    start = time.perf_counter()
    for _ in range(repeats):
        _ = model(inputs)

    if inputs.is_cuda:
        torch.cuda.synchronize(inputs.device)

    return (time.perf_counter() - start) / repeats
```

Hàm này đo average forward time cho batch input cố định, không đo queueing hoặc request-level latency. Không nên gọi `torch.cuda.synchronize()` sau từng request trong production vì có thể làm mất overlap giữa CPU và GPU; dùng synchronization có kiểm soát trong benchmark.

### 10.4. Load test

Một load test có ích cần mô phỏng:
- Request arrival rate và burstiness.
- Phân phối input sizes/sequence lengths.
- Model versions/adapters nếu có.
- Payload preprocessing.
- Client timeouts/retries.
- Concurrency thực tế.
- Warmup và cold-start behavior.

Tăng tải dần cho đến khi queue depth hoặc tail latency vượt giới hạn để tìm capacity thực tế. Không chỉ đo một batch size trong một script offline.

## 11. Chọn max batch size và queue delay

### 11.1. Quy trình tuning

1. Đo latency/throughput baseline khi batch size = 1.
2. Benchmark offline các batch sizes khả thi theo memory budget.
3. Chọn một số preferred batch sizes dựa trên throughput curve.
4. Chạy load test với nhiều arrival rates.
5. Thử queue delays tăng dần.
6. Theo dõi p95/p99, queue depth và timeout.
7. Chọn cấu hình đạt throughput mục tiêu trong SLO.
8. Lặp lại cho từng shape bucket quan trọng.

### 11.2. Ví dụ trade-off

Giả sử model có:
- Batch 1: 4 ms inference.
- Batch 4: 7 ms inference.
- Batch 8: 11 ms inference.

Throughput lý thuyết theo inference time:
- Batch 1: 250 samples/s.
- Batch 4: khoảng 571 samples/s.
- Batch 8: khoảng 727 samples/s.

Đây chỉ là phép tính minh họa, chưa tính queueing, preprocessing, memory contention hoặc scheduling overhead. Batch 8 có throughput cao hơn nhưng từng request nằm trong batch phải chờ dispatch và chia sẻ thời gian forward 11 ms. Phải đo end-to-end latency trước khi chọn.

### 11.3. Deadline-aware dispatch

Nếu mỗi request có deadline $d_i$, scheduler có thể ước lượng thời gian inference/postprocess còn lại và dispatch trước khi request đầu tiên hết budget. Request không thể hoàn thành trong deadline có thể bị reject sớm hoặc chuyển fallback thay vì giữ trong queue làm tăng tail latency cho các request khác.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Request đầu tiên rất chậm | CUDA context, compile hoặc autotuning chưa warmup | Warmup trước readiness và đo cold start riêng |
| Warmup xong vẫn chậm ở shape mới | Chưa warmup shape/batch profile đó | Shape buckets và warmup profiles phổ biến |
| Throughput thấp dù GPU còn rảnh | Batch size nhỏ hoặc queue không gom đủ request | Tuning queue delay, max batch và traffic distribution |
| p99 tăng mạnh khi tăng queue delay | Request chờ gom batch quá lâu | Giảm delay, deadline-aware dispatch |
| OOM khi batch lớn | Batch memory vượt budget | Giảm max batch, giới hạn input size hoặc split/chunk |
| Batching lỗi với input khác shape | Không pad/bucket hoặc key chưa phân nhóm đúng | Shape bucketing và compatibility checks |
| Padding lãng phí compute | Ghép sequences có lengths chênh lệch lớn | Bucketing, cap length và mask đúng |
| Model dự đoán sai sau padding | Model không nhận/use attention or valid mask | Truyền mask và kiểm tra pooling/loss semantics |
| Queue tăng liên tục | Arrival rate vượt service capacity | Backpressure, scale replicas hoặc tối ưu model |
| Output trả nhầm caller | Mất mapping giữa request và batch index | Giữ request ID/future theo từng phần tử |
| Một bucket starvation | Traffic thấp hoặc quá nhiều queues | Gộp buckets hợp lý, timeout dispatch và fairness |
| Warmup làm thay đổi output | Model còn ở train mode hoặc stateful layer cập nhật | `eval()` và `inference_mode()` |
| Benchmark GPU không ổn định | Không warmup/synchronize hoặc tải nền thay đổi | Đồng bộ đúng chỗ, lặp nhiều lượt và kiểm soát tải |
| Nhiều graph/compile variants | Input shapes không được giới hạn | Shape bucketing và profile cap |
| Dynamic batching làm lẫn config | Batch key thiếu model/adapter/precision fields | Định nghĩa compatibility key đầy đủ |

## 13. Quy trình triển khai

### Bước 1 — Đặc tả traffic và SLO

Ghi:
- Request rate trung bình và burst.
- Payload size/shape distribution.
- p95/p99 latency target.
- Throughput target.
- Timeout/deadline.
- Batch size và concurrency giới hạn.
- Model versions, adapters và precision paths.

### Bước 2 — Chuẩn hóa input

Xây preprocessing rõ ràng:
- Decode và validate payload.
- Chuẩn hóa dtype/layout/sample rate/tokenization.
- Truncation/chunking policy.
- Shape buckets và masks.
- Giới hạn kích thước để chống memory exhaustion.

### Bước 3 — Chuẩn bị model/runtime

- Load checkpoint.
- Đặt model ở evaluation mode.
- Chọn device và precision.
- Khởi tạo compiler/engine.
- Warmup shape/batch profiles.
- Chạy sanity checks và readiness gate.

### Bước 4 — Xây dynamic batcher

- Định nghĩa batch key.
- Chọn max batch size và max queue delay.
- Tạo bounded queues và backpressure.
- Giữ request IDs/futures.
- Thêm timeout, cancellation và error handling.
- Giới hạn concurrency trên GPU.

### Bước 5 — Load test và tuning

- Mô phỏng traffic distribution.
- Đo end-to-end latency và throughput.
- Quan sát queue/batch statistics.
- Tuning từng bucket.
- Thử overload, timeout và cold-start.
- Kiểm tra fairness giữa request classes.

### Bước 6 — Vận hành

- Theo dõi p50/p95/p99.
- Theo dõi queue depth, batch sizes và rejection rate.
- Monitor GPU memory/utilization.
- Quản lý model rollout và warmup từng replica.
- Có graceful shutdown và draining queue.
- Ghi version/config để tái lập benchmark.

## 14. Checklist triển khai

### Warmup và readiness
- [ ] Load đúng model/checkpoint.
- [ ] Đặt `model.eval()`.
- [ ] Dùng `torch.inference_mode()` cho warmup.
- [ ] Warmup shape/batch/dtype profiles phổ biến.
- [ ] Synchronize device sau warmup.
- [ ] Tách cold-start khỏi steady-state benchmark.
- [ ] Chỉ bật readiness sau sanity checks.

### Dynamic batching
- [ ] Đặt max batch size theo memory budget.
- [ ] Đặt max queue delay theo latency SLO.
- [ ] Định nghĩa batch key đầy đủ.
- [ ] Giữ mapping request/output.
- [ ] Có bounded queue và backpressure.
- [ ] Có timeout, cancellation và error handling.
- [ ] Tránh queue fragmentation và starvation.

### Variable input
- [ ] Xác định max input dimensions/length.
- [ ] Chọn resize, padding, truncation hoặc chunking theo task.
- [ ] Truyền attention/valid masks đúng.
- [ ] Chọn shape buckets theo traffic.
- [ ] Kiểm tra padding efficiency.
- [ ] Tôn trọng semantics của từng modality.

### Benchmark và operations
- [ ] Đo request-level p50/p95/p99.
- [ ] Đo queue wait, batch wait và inference time riêng.
- [ ] Đo throughput và batch-size distribution.
- [ ] Test overload, burst và cold start.
- [ ] Monitor memory, GPU utilization và error rates.
- [ ] Lưu model/runtime/config versions.

## 15. Bài tập tự kiểm tra

### Bài 1 — Cold start và warmup

Một model có request đầu tiên mất 900 ms, sau warmup các request mất khoảng 35 ms. Nêu các thành phần có thể tạo chênh lệch và cách đo riêng cold-start với steady-state.

### Bài 2 — Chọn queue delay

Traffic có 100 requests/sec và model xử lý batch 8 nhanh hơn rõ rệt so với batch 1. Vì sao đặt queue delay 50 ms có thể tăng throughput nhưng vi phạm p95 latency? Cần theo dõi metric nào?

### Bài 3 — Batch compatibility

Hai requests cùng model nhưng một request dùng FP16, một request dùng FP32; một request có adapter A và request kia adapter B. Có nên ghép vào cùng batch không? Nêu các trường cần có trong batch key.

### Bài 4 — Padding efficiency

Một batch có sequence lengths 32, 40, 48 và 200. Tính padding efficiency theo công thức trong bài. Nếu tách thành buckets gần độ dài, hiệu suất có thể thay đổi thế nào?

### Bài 5 — Truncation policy

Một request văn bản có 2.000 tokens trong khi model hỗ trợ tối đa 512. Nêu ba chiến lược xử lý và rủi ro thông tin của mỗi cách.

### Bài 6 — Variable image sizes

Một batch gồm ảnh 224×224, 256×320 và 512×512. Vì sao stack trực tiếp không được? Nêu ba chiến lược để tạo batch và điều kiện chọn từng chiến lược.

### Bài 7 — Queue overload

Queue depth tăng liên tục dù max batch size đã đạt thường xuyên. Nêu các nguyên nhân có thể và biện pháp admission control/backpressure.

### Bài 8 — Đọc benchmark

Batch 1 có inference time 4 ms; batch 4 có 7 ms; batch 8 có 11 ms. Tính throughput lý thuyết theo samples/sec. Vì sao chưa thể chọn batch 8 chỉ dựa vào throughput?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chênh lệch có thể đến từ process/runtime startup, CUDA context, model loading, memory allocation, autotuning hoặc compilation. Đo process start-to-readiness riêng; sau warmup đo nhiều request steady-state với queue/preprocessing được kiểm soát.

**Bài 2:** Queue delay 50 ms có thể làm request chờ lâu trước khi forward; p95 end-to-end latency tăng dù batch throughput cao. Theo dõi p50/p95/p99, queue wait, batch wait, batch size distribution, timeout và arrival/service rates.

**Bài 3:** Không nên ghép nếu precision path hoặc adapter làm thay đổi computation. Batch key cần có model version, dtype/precision, adapter ID, shape bucket và task/config ảnh hưởng output semantics.

**Bài 4:** Tổng token thật là 320; padded slots là $4\times200=800$. Efficiency là $320/800=40\\%$. Bucketing các sequence gần nhau làm giảm padding slots và tăng efficiency.

**Bài 5:** Có thể truncate (nhanh nhưng mất context), chunk thành nhiều cửa sổ (giữ coverage nhưng cần tổng hợp output), hoặc reject/yêu cầu rút gọn (giữ giới hạn rõ nhưng giảm tiện ích). Chọn theo task và ghi nhận truncation.

**Bài 6:** Tensor dense cần cùng H/W để stack. Có thể resize/crop nếu task cho phép, pad kèm valid mask nếu model hỗ trợ, hoặc bucket theo resolution/aspect ratio để chỉ batch các ảnh tương thích.

**Bài 7:** Arrival rate có thể vượt service capacity; queue delay, preprocessing, GPU contention hoặc một shape bucket quá tải cũng có thể là nguyên nhân. Dùng bounded queues, reject/429 hoặc shed load, autoscale, giới hạn concurrency và tối ưu inference.

**Bài 8:** Batch 1: $1/0.004=250$ samples/s. Batch 4: $4/0.007\\approx571$ samples/s. Batch 8: $8/0.011\\approx727$ samples/s. Chưa tính queue wait, preprocessing, postprocessing và p95/p99; batch 8 có thể vi phạm latency SLO.

</details>

## 16. Tài liệu tham khảo

- [PyTorch Inference Mode](https://pytorch.org/docs/stable/generated/torch.autograd.grad_mode.inference_mode.html): giảm overhead autograd khi inference.
- [PyTorch CUDA Semantics](https://pytorch.org/docs/stable/notes/cuda.html): asynchronous execution, synchronization và timing.
- [PyTorch torch.compile](https://pytorch.org/docs/stable/generated/torch.compile.html): compilation và graph specialization.
- [PyTorch pad_sequence](https://pytorch.org/docs/stable/generated/torch.nn.utils.rnn.pad_sequence.html): padding variable-length sequences.
- [NVIDIA Triton Dynamic Batching](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/batcher.html): dynamic batching configuration và queue delay.
- [NVIDIA Triton Model Configuration](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/model_configuration.html): model input/output shapes và batching configuration.

## Tổng kết

Warmup chuẩn bị runtime cho những execution paths quan trọng trước khi nhận traffic; dynamic batching gom request tương thích để tăng throughput trong giới hạn queue delay; shape bucketing, padding và masks giúp xử lý input có kích thước khác nhau. Mỗi kỹ thuật có chi phí: warmup tăng startup time, batching tăng queue wait, bucketing có thể phân mảnh queues và padding tiêu tốn compute.

Một inference service tốt phải tối ưu cả request-level latency lẫn throughput. Hãy xác định SLO, chuẩn hóa input, warmup đúng profiles, định nghĩa batch compatibility rõ ràng, giới hạn queue và đo p50/p95/p99 dưới traffic thực tế. Không chọn cấu hình chỉ từ forward time hoặc average batch size; cần tính cả queueing, preprocessing, memory, timeout và hành vi khi hệ thống quá tải.

