# Giảm bộ nhớ bằng activation checkpointing

Huấn luyện mạng nơ-ron sâu thường cần nhiều bộ nhớ GPU hơn kích thước weights của mô hình. Trong forward pass, framework phải giữ lại các activation trung gian để tính gradient ở backward pass. Với mạng nhiều tầng, batch lớn, ảnh độ phân giải cao hoặc chuỗi dài, lượng activation được lưu có thể trở thành phần chiếm bộ nhớ lớn nhất và khiến training hết GPU memory (CUDA out of memory).

**Activation checkpointing** là kỹ thuật giảm bộ nhớ bằng cách chỉ lưu một số activation tại các điểm được chọn (checkpoints), rồi tính lại các activation trung gian trong backward pass khi cần. Kỹ thuật này đổi thêm compute và thời gian huấn luyện để giảm bộ nhớ đỉnh. Nó đặc biệt hữu ích với Transformer, Vision Transformer, CNN sâu và các mô hình có nhiều block lặp lại.

Bài học này giải thích vì sao backward cần activation, cách checkpointing thay đổi lịch lưu/tính toán, cách chọn vùng checkpoint và cách triển khai bằng PyTorch. Bài cũng phân tích tương tác với dropout, random number generator, mixed precision, gradient accumulation, distributed training và các kỹ thuật tối ưu bộ nhớ khác. Cuối cùng, ta thiết kế benchmark để xác định liệu phần bộ nhớ tiết kiệm có đáng với chi phí recomputation.

Bài học thuộc chương **Tối ưu tài nguyên** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Activation checkpointing là một kỹ thuật tối ưu quá trình huấn luyện, giúp sử dụng GPU memory hiệu quả hơn khi xây dựng và thử nghiệm các kiến trúc này.

Sau bài học, người học có thể:

1. Giải thích activation memory và vì sao autograd phải giữ intermediate tensors.
2. Phân biệt activation checkpointing với lưu model checkpoints.
3. Mô tả cơ chế lưu boundary activations và recomputation.
4. Ước lượng ảnh hưởng của batch size, sequence length, hidden dimension và số layers lên memory.
5. Dùng PyTorch checkpoint API với non-reentrant mode.
6. Chọn block/segment phù hợp để checkpoint.
7. Xử lý dropout, RNG, autocast và side effects.
8. Đo peak GPU memory, runtime và throughput để đánh giá trade-off.
9. Kết hợp checkpointing với AMP, gradient accumulation và các kỹ thuật tối ưu khác.

## 1. Bộ nhớ trong quá trình huấn luyện

Một training step điển hình có các giai đoạn:

1. Đọc batch và chuyển dữ liệu lên accelerator.
2. Forward pass để tính predictions và loss.
3. Backward pass để tính gradients.
4. Optimizer step để cập nhật parameters.

Bộ nhớ GPU có thể được chia khái quát thành:

| Thành phần | Nội dung | Activation checkpointing tác động? |
|---|---|---|
| Parameters | Weights của model | Không trực tiếp |
| Gradients | Gradient tương ứng với parameters | Không trực tiếp |
| Optimizer states | Momentum, variance, master weights... | Không trực tiếp |
| Activations | Intermediate tensors cần cho backward | Có, đây là mục tiêu chính |
| Temporary/workspace | Buffer của kernels và toán tử | Có thể gián tiếp |
| Inputs/batch | Dữ liệu đầu vào và labels | Không trực tiếp |
| Allocator/cache | Bộ nhớ framework giữ để tái sử dụng | Không trực tiếp |

Checkpointing chủ yếu giảm phần activations được giữ từ forward đến backward. Nó không tự giải quyết trường hợp GPU memory chủ yếu bị chiếm bởi optimizer states hoặc parameters. Khi weights/optimizer states là bottleneck, cần cân nhắc mixed precision, optimizer phù hợp, sharding hoặc offloading.

## 2. Activation là gì?

Activation là tensor trung gian được tạo ra trong forward pass. Với một block:
\[
h_{l+1}=F_l(h_l;\theta_l),
\]
trong đó \(h_l\) là input activation của block thứ \(l\), \(F_l\) là phép biến đổi và \(\theta_l\) là parameters.

Ví dụ với MLP:
\[
h_1=\sigma(W_1x+b_1),
\]
\[
h_2=\sigma(W_2h_1+b_2).
\]

Để tính gradient theo \(W_2\), autograd cần \(h_1\). Để tính gradient qua activation function hoặc \(W_1\), nó cần những intermediate values liên quan. Framework thường lưu các tensors cần thiết thay vì tính lại toàn bộ forward graph.

Với Transformer, activation có thể gồm:
- Hidden states của từng layer.
- Query, key và value projections.
- Attention probabilities hoặc các intermediate của attention kernel.
- MLP expansion activations.
- Residual và normalization intermediates.

Không phải mọi tensor forward đều được lưu nguyên vẹn; autograd chỉ giữ các tensors cần cho backward của các operators đã chạy. Nhưng tổng số tensors cần lưu tăng theo độ sâu và kích thước batch/sequence.

## 3. Vì sao activation memory tăng nhanh?

Với activation có shape:
\[
[B,L,D],
\]
trong đó \(B\) là batch size, \(L\) là sequence length hoặc số tokens/patches và \(D\) là hidden dimension, số phần tử là:
\[
N_{\mathrm{elem}}=BLD.
\]

Nếu mỗi phần tử chiếm \(s\) bytes, kích thước một tensor:
\[
M_{\mathrm{tensor}}=BLDs.
\]

Ví dụ minh họa: \(B=8\), \(L=2048\), \(D=4096\), mỗi phần tử 2 bytes:
\[
M=8\times2048\times4096\times2
=134{,}217{,}728\text{ bytes}
\approx128\text{ MiB}.
\]

Đây chỉ là một tensor. Một block có nhiều intermediate tensors và mô hình có nhiều blocks, nên activation memory tổng thể có thể lớn hơn đáng kể.

## 4. Các yếu tố chi phối activation memory

| Yếu tố | Khi tăng | Ảnh hưởng thường gặp |
|---|---|---|
| Batch size \(B\) | Nhiều samples hơn | Activation tăng gần tuyến tính |
| Sequence length \(L\) | Nhiều tokens hơn | Hidden activations tăng tuyến tính; attention tùy kernel có thể có thành phần gần \(L^2\) |
| Hidden dimension \(D\) | Vector rộng hơn | Hidden/MLP activations tăng theo \(D\), một số tensor theo \(D^2\) |
| Số layers \(N\) | Network sâu hơn | Số activation cần giữ thường tăng theo độ sâu |
| Image resolution | Nhiều patches/pixels | Token count và feature maps tăng |
| Audio duration | Nhiều frames | Sequence activations tăng |
| Dtype | Bytes/element thay đổi | FP16/BF16 activations thường nhỏ hơn FP32 |
| Architecture | Số nhánh/expansion khác nhau | Số intermediate tensors và peak memory thay đổi |

Trong self-attention truyền thống, attention score tensor có shape gần \([B,H,L,L]\), với \(H\) là số heads. Tensor này có thể rất lớn. Các attention kernels tối ưu như memory-efficient attention hoặc FlashAttention tránh materialize toàn bộ attention matrix theo cách thông thường; checkpointing và efficient attention giải quyết các phần khác nhau của memory cost.

## 5. Backward cần những gì?

Autograd xây dựng computation graph trong forward. Khi backward, mỗi operator dùng input hoặc intermediate đã lưu để áp dụng chain rule.

Ví dụ:
\[
y=f(x),\qquad \mathcal L=\ell(y).
\]
Backward cần tính:
\[
\frac{\partial\mathcal L}{\partial x}
=
\frac{\partial\mathcal L}{\partial y}
\frac{\partial f(x)}{\partial x}.
\]

Để tính \(\partial f(x)/\partial x\), operator có thể cần \(x\), output hoặc một số intermediate. Framework giữ những tensors đó đến khi backward tiêu thụ chúng.

Nếu không lưu một intermediate, có thể tính lại từ các inputs đã lưu. Activation checkpointing chủ động sử dụng chiến lược này ở cấp một function/block.

## 6. Activation checkpointing là gì?

Thay vì lưu tất cả intermediate activations của một vùng tính toán, checkpointing chỉ giữ inputs hoặc boundary tensors của vùng đó. Khi backward cần gradient qua vùng, framework chạy lại forward của vùng để tái tạo intermediates rồi tính backward.

Sơ đồ đơn giản:

~~~mermaid
flowchart TD
    A["Input activation h0"] --> B["Checkpoint boundary"]
    B --> C["Block 1"]
    C --> D["Block 2"]
    D --> E["Block 3"]
    E --> F["Saved output / next boundary"]
    F --> G["Backward reaches checkpoint"]
    G --> H["Recompute Block 1-3 forward"]
    H --> I["Backward through recomputed graph"]
~~~

Trong forward đầu tiên, các intermediate bên trong vùng checkpoint có thể được giải phóng sau khi function hoàn tất. Khi backward đến vùng đó, function được chạy lại từ saved boundary input.

### 6.1. Saved activations và recomputation

Không checkpoint:
- Forward chạy một lần.
- Nhiều intermediate được lưu để backward.
- Backward dùng các tensors đã lưu.

Có checkpoint:
- Forward chạy một lần nhưng chỉ giữ các điểm checkpoint.
- Backward chạy lại forward của các vùng đã checkpoint.
- Backward tính gradients trên graph vừa được tái tạo.

Vì vậy checkpointing giảm memory nhưng thêm compute. Nó không làm giảm số phép tính cần thiết cho forward ban đầu; nó bổ sung một phần phép tính trong backward.

## 7. Checkpointing không phải model checkpoint

Hai thuật ngữ dễ bị nhầm:

| Thuật ngữ | Mục đích | Nội dung |
|---|---|---|
| Activation checkpointing | Giảm memory trong forward/backward | Saved boundary tensors và recomputation |
| Model/training checkpoint | Lưu trạng thái để resume hoặc inference | Model weights, optimizer state, scheduler, RNG, training step... |

Model checkpoint thường được ghi ra disk. Activation checkpointing là kỹ thuật quản lý computation graph trong một training step. Hai kỹ thuật có thể cùng được dùng trong một dự án.

## 8. Checkpoint boundaries

Một vùng checkpoint được xác định bởi function nhận tensors đầu vào và trả tensors đầu ra. Những tensors đi qua ranh giới cần được giữ lại để recompute vùng bên trong.

Ví dụ network có 12 Transformer blocks. Có thể:
- Checkpoint từng block.
- Checkpoint theo nhóm 2, 3 hoặc 4 blocks.
- Checkpoint một số blocks có activation lớn.
- Không checkpoint embedding hoặc head nhỏ nếu lợi ích thấp.

Boundary càng thưa có thể giảm số saved activations nhưng vùng phải recompute mỗi lần càng lớn. Boundary càng dày có thể tăng saved tensors nhưng giảm kích thước vùng recompute tại một thời điểm. Thực tế cần benchmark theo kiến trúc và memory budget.

## 9. Ước lượng memory khi checkpoint theo segment

Giả sử có chuỗi \(N\) layers, mỗi layer tạo lượng activation tương đương \(A\), và checkpoint theo segment dài \(k\) layers.

Một trực giác đơn giản:
- Saved segment boundaries có số lượng xấp xỉ \(N/k\).
- Khi backward recompute một segment, cần lưu intermediates của segment đó, quy mô xấp xỉ \(k\).
- Tổng activation footprint có dạng gần:
\[
M_{\mathrm{act}}\propto A\left(\frac Nk+k\right).
\]

Trong mô hình lý tưởng của chuỗi layers đồng nhất, chọn \(k\) gần \(\sqrt N\) cân bằng hai thành phần và cho footprint gần \(O(\sqrt N)\) theo số layers. Đây là mô hình trực giác, không phải công thức peak memory chính xác cho mọi framework/architecture. Skip connections, multiple inputs/outputs, attention workspace, kernel fusion và scheduling làm thay đổi kết quả.

## 10. Chi phí recomputation

Checkpointing thêm forward computation trong backward. Tổng thời gian training step có thể tăng, nhưng mức tăng phụ thuộc:
- Tỷ lệ FLOPs của vùng được checkpoint.
- Memory bandwidth và kernel efficiency.
- Kích thước segment.
- Attention/MLP ratio.
- Batch size và sequence length.
- Overlap giữa compute và communication.
- Kernel implementations và compilation.

Không nên giả định một tỷ lệ overhead cố định. Cần đo wall-clock step time, samples/tokens per second và thời gian hội tụ đến cùng quality. Một cấu hình step time chậm hơn vẫn có thể cải thiện throughput hữu ích nếu nó cho phép batch hoặc sequence lớn hơn.

## 11. Khi nào nên dùng activation checkpointing?

Checkpointing hữu ích khi:
- Training bị giới hạn bởi activation memory.
- Muốn tăng sequence length hoặc image resolution.
- Muốn tăng batch size nhưng không đủ VRAM.
- Mô hình có nhiều blocks lặp lại.
- Đang fine-tune một backbone sâu và activation memory chiếm phần đáng kể.

Checkpointing ít hữu ích hơn khi:
- Memory chủ yếu bị chiếm bởi parameters/optimizer states.
- Model nhỏ và memory còn dư nhiều.
- Recomputation làm training chậm quá mức.
- Vùng được checkpoint có side effects hoặc không thể tái tạo output nhất quán.

Trước khi bật, đo memory breakdown hoặc ít nhất peak allocated memory để xác định bottleneck.

## 12. PyTorch checkpoint API

PyTorch cung cấp:
\[
\texttt{torch.utils.checkpoint.checkpoint}.
\]

Ví dụ cơ bản:

~~~python
import torch
from torch.utils.checkpoint import checkpoint

def block_fn(x, block):
    return block(x)

for block in transformer_blocks:
    x = checkpoint(
        block_fn,
        x,
        block,
        use_reentrant=False,
        preserve_rng_state=True,
    )
~~~

Ví dụ này minh họa cách gọi function với tensor input và module block. Trong một số phiên bản/thiết kế, module có thể được đóng trong callable để chỉ truyền tensor arguments. Non-reentrant checkpointing là lựa chọn thường được khuyến nghị cho code mới; cần kiểm tra API của phiên bản PyTorch đang dùng.

## 13. Non-reentrant và reentrant checkpointing

PyTorch có hai implementation chính:

| Đặc điểm | Reentrant | Non-reentrant |
|---|---|---|
| Forward ban đầu | Chạy dưới no-grad | Ghi autograd graph |
| Recomputation | Tái chạy function theo cách reentrant | Có thể dừng sớm khi đã tái tạo đủ tensors cần thiết |
| Inputs/outputs | Có các ràng buộc về requires-grad | Linh hoạt hơn với cấu trúc inputs/outputs |
| Autograd APIs | Hạn chế hơn | Hỗ trợ nhiều kiểu backward/grad hơn |
| Khuyến nghị cho code mới | Chỉ dùng khi có lý do tương thích cụ thể | Thường nên chọn |

Với code mới, hãy truyền rõ `use_reentrant=False`. Việc chỉ định rõ cũng tránh phụ thuộc vào default thay đổi giữa các phiên bản PyTorch. Nếu duy trì code cũ dùng reentrant mode, cần đọc tài liệu đúng phiên bản và kiểm tra các điều kiện về input/output gradients.

## 14. Checkpoint một module trong forward

Với block nhận một tensor và trả một tensor, cách đơn giản nhất:

~~~python
import torch
import torch.nn as nn
from torch.utils.checkpoint import checkpoint

class CheckpointedStack(nn.Module):
    def __init__(self, blocks):
        super().__init__()
        self.blocks = nn.ModuleList(blocks)

    def forward(self, x):
        for block in self.blocks:
            if self.training:
                x = checkpoint(
                    block,
                    x,
                    use_reentrant=False,
                    preserve_rng_state=True,
                )
            else:
                x = block(x)
        return x
~~~

Ở evaluation/inference không cần activation checkpointing vì không tính backward. Tắt checkpointing trong eval giúp tránh recomputation logic không cần thiết và giữ đường inference đơn giản.

### 14.1. Chỉ checkpoint vùng tốn activation

Không nhất thiết checkpoint mọi module. Ví dụ trong Transformer:
- Embedding có thể nhỏ so với stack blocks.
- MLP expansion có thể tạo activation lớn.
- Attention có thể tốn nhiều memory tùy kernel.
- Output head có thể nhỏ hoặc lớn tùy task.

Có thể checkpoint block lặp lại trước, sau đó benchmark và chọn vùng mang lại memory savings tốt nhất trên mỗi đơn vị compute overhead.

## 15. Dùng checkpoint_sequential

Với một chuỗi modules tuần tự, PyTorch có helper:

~~~python
from torch.utils.checkpoint import checkpoint_sequential

layers = nn.Sequential(
    block_a,
    block_b,
    block_c,
    block_d,
    block_e,
    block_f,
)

x = checkpoint_sequential(
    layers,
    segments=3,
    input=x,
    use_reentrant=False,
)
~~~

Helper chia chuỗi modules thành số segments đã chọn. Nó hữu ích với feed-forward stacks hoặc mạng có cấu trúc tuần tự rõ ràng. Với kiến trúc có skip connections phức tạp, multiple inputs/outputs hoặc nhánh điều kiện, checkpoint từng block/function rõ ràng thường dễ kiểm soát hơn.

`segments` là số đoạn, không phải độ dài mỗi đoạn. Cần đọc signature của PyTorch version đang dùng nếu API thay đổi.

Theo semantics của helper, các segments trước segment cuối được checkpoint; segment cuối chạy như một đoạn thông thường để backward giữ activations của nó. Vì vậy, số segments bằng tổng số đoạn được chia, không có nghĩa mọi đoạn đều được checkpoint theo cùng một cách.

## 16. Checkpoint trong Transformer block

Transformer block thường có attention và MLP:
\[
u=x+\operatorname{Attention}(\operatorname{Norm}_1(x)),
\]
\[
y=u+\operatorname{MLP}(\operatorname{Norm}_2(u)).
\]

Có thể checkpoint toàn block:

~~~python
class TransformerStack(nn.Module):
    def __init__(self, blocks):
        super().__init__()
        self.blocks = nn.ModuleList(blocks)

    def forward(self, x):
        for block in self.blocks:
            if self.training:
                x = checkpoint(
                    block,
                    x,
                    use_reentrant=False,
                    preserve_rng_state=True,
                )
            else:
                x = block(x)
        return x
~~~

Checkpoint toàn block giúp giải phóng nhiều intermediate bên trong attention và MLP. Nếu chỉ checkpoint MLP, attention activations vẫn được giữ; nếu chỉ checkpoint attention, MLP activations vẫn được giữ. Chọn phạm vi dựa trên memory profile, không chỉ dựa vào tên module.

## 17. Checkpoint với nhiều tensor inputs

Một block có thể nhận hidden states cùng mask hoặc conditioning:

~~~python
def forward(self, hidden_states, attention_mask, condition):
    return checkpoint(
        self.block,
        hidden_states,
        attention_mask,
        condition,
        use_reentrant=False,
        preserve_rng_state=True,
    )
~~~

Non-reentrant implementation hỗ trợ nhiều tensor arguments và cấu trúc dữ liệu linh hoạt hơn reentrant. Tuy nhiên, cần đảm bảo function được checkpoint có thể chạy lại với cùng inputs và trạng thái cần thiết. Với custom objects hoặc keyword arguments, xác minh API version và viết test forward/backward cho trường hợp thực tế.

## 18. Dropout và random number generator

Dropout tạo mask ngẫu nhiên trong training. Khi checkpoint recompute forward trong backward, mask phải nhất quán với forward ban đầu để gradient tương ứng với cùng phép tính.

PyTorch checkpoint mặc định bảo toàn RNG state (`preserve_rng_state=True`) cho các thiết bị được hỗ trợ. Khi recompute, framework khôi phục trạng thái RNG để tạo lại các random operations tương ứng.

Nếu tắt bảo toàn RNG:
- Dropout mask có thể khác ở recomputation.
- Một số stochastic operations có thể tạo graph khác với forward gốc.
- Gradient có thể không còn tương ứng với cùng sampled computation.

Bảo toàn RNG có overhead nhỏ tùy workload, nhưng thường là lựa chọn an toàn. Chỉ tắt sau khi xác minh function không phụ thuộc randomness hoặc đã có cơ chế tương đương.

## 19. Nhiều thiết bị và randomness

RNG preservation có giới hạn khi function di chuyển tensors sang thiết bị mới bên trong vùng checkpoint. Framework không thể luôn suy ra trước mọi device sẽ được dùng trong recomputation. Tránh chuyển device ẩn bên trong checkpointed function; đưa tensors đến đúng device trước khi gọi function.

Việc lưu RNG state tập trung vào CPU và một loại accelerator/device được suy ra từ inputs. Nếu function dùng nhiều loại device hoặc khởi tạo tensors trên device mới bên trong vùng checkpoint, không nên giả định mọi RNG streams đều được khôi phục. Hãy giữ device placement rõ ràng và kiểm tra hành vi stochastic trên cấu hình thật.

Với distributed training, mỗi process thường có RNG state riêng. Cần kiểm tra tính nhất quán giữa forward/recompute trong từng rank và không giả định checkpoint tự đồng bộ randomness giữa các workers.

## 20. Side effects và function phải tái lập

Function được checkpoint có thể chạy nhiều lần. Vì vậy, tránh side effects như:
- Tăng counter hoặc thay đổi global state.
- Ghi log/tệp hoặc gọi external service.
- Cập nhật cache không idempotent.
- Thay đổi buffer/module state mỗi lần forward.
- Cập nhật running statistics theo cách tạo khác biệt giữa forward và recompute.

Một ví dụ đáng chú ý là BatchNorm cập nhật running mean/variance trong training forward. Nếu vùng có BatchNorm bị recompute, running statistics có thể bị cập nhật thêm lần nữa, làm thay đổi behavior. Cân nhắc dùng normalization không có running statistics, đặt boundary phù hợp hoặc xác minh behavior bằng test. LayerNorm thường không có vấn đề cập nhật running statistics như BatchNorm.

Checkpointed function nên gần với pure function: cùng inputs và cùng RNG state tạo ra kết quả tương đương, không thay đổi trạng thái bên ngoài.

## 21. Autocast và mixed precision

Mixed precision dùng dtype như FP16 hoặc BF16 để giảm memory và tăng throughput trên hardware hỗ trợ. Activation checkpointing có thể kết hợp với autocast: forward và recomputation cần dùng precision context nhất quán.

Ví dụ training:

~~~python
optimizer.zero_grad(set_to_none=True)

with torch.autocast("cuda", dtype=torch.bfloat16):
    output = model(inputs)
    loss = loss_fn(output, targets)

loss.backward()
optimizer.step()
~~~

Nếu checkpoint function được gọi bên trong autocast region, PyTorch non-reentrant checkpoint có cơ chế quản lý autocast context cho recomputation theo API hiện hành. Với custom context hoặc phiên bản cũ, cần kiểm tra tài liệu và cân nhắc `context_fn` để cung cấp context managers cho forward/recompute.

Không tự ý để forward chạy BF16 còn recompute chạy FP32 hoặc ngược lại nếu chưa kiểm tra numerical behavior; khác precision có thể làm output/gradient khác nhau.

## 22. Gradient accumulation và microbatching

Gradient accumulation chia batch lớn thành nhiều microbatches:
\[
B_{\mathrm{effective}}=
B_{\mathrm{micro}}\times K,
\]
với \(K\) là số accumulation steps (nếu không tính distributed workers).

Checkpointing và accumulation giải quyết hai khía cạnh khác nhau:
- Accumulation giảm activation memory bằng cách giảm microbatch size.
- Checkpointing giảm activation memory của từng microbatch bằng recomputation.

Có thể kết hợp cả hai khi một microbatch vẫn quá lớn. Cần scale loss đúng để gradient tương đương batch effective mong muốn:

~~~python
optimizer.zero_grad(set_to_none=True)

for micro_inputs, micro_targets in microbatches:
    with torch.autocast("cuda", dtype=torch.bfloat16):
        logits = model(micro_inputs)
        loss = loss_fn(logits, micro_targets)
        loss = loss / accumulation_steps

    loss.backward()

optimizer.step()
~~~

Nếu dùng distributed data parallel, cần cân nhắc `no_sync()` cho các microsteps chưa phải bước cuối để tránh all-reduce gradients nhiều lần. Checkpointing không thay đổi nguyên tắc scale loss của gradient accumulation.

Ví dụ trên giả định microbatches có cùng số samples và loss reduction là mean. Nếu microbatch cuối nhỏ hơn hoặc số token hợp lệ khác nhau do padding/masking, cần scale theo số samples/tokens thực tế để gradient tương đương với effective batch mục tiêu.

## 23. Distributed Data Parallel (DDP)

Trong DDP, mỗi rank giữ một replica model và xử lý một phần batch. Activation checkpointing áp dụng trong từng rank; nó giảm activation memory cục bộ của rank đó nhưng không trực tiếp giảm model parameters hoặc optimizer states được replica.

Một số lưu ý:
- Dùng checkpoint function tương thích với DDP và autograd hooks.
- Đảm bảo mọi rank thực hiện cùng cấu trúc forward/recompute.
- Kiểm tra gradient synchronization và unused parameters.
- Đo peak memory trên từng rank; rank có sequence/shape lớn nhất có thể là bottleneck.
- Xác minh interaction với DDP static graph hoặc activation checkpoint wrapping theo PyTorch version.

Non-reentrant checkpointing thường tương thích hơn với các autograd use cases hiện đại. Dù vậy, hãy chạy một training step nhiều rank và kiểm tra gradients/loss trước khi scale workload.

## 24. Checkpointing và torch.compile

`torch.compile` có thể tối ưu graph và kernel execution. Checkpointing cũng thay đổi graph bằng cách yêu cầu recomputation trong backward. Kết hợp hai kỹ thuật có thể đem lại lợi ích, nhưng compile overhead, graph breaks và partitioning có thể làm kết quả khác nhau giữa model.

Quy trình thực nghiệm:
1. Benchmark eager mode không checkpoint.
2. Benchmark eager mode có checkpoint.
3. Benchmark compiled mode không checkpoint.
4. Benchmark compiled mode có checkpoint.
5. So sánh peak memory, compile time, steady-state step time và numerical stability.

Không kết luận dựa trên iteration đầu tiên nếu compilation/warm-up chưa hoàn tất. Cần đo steady-state sau warm-up và dùng cùng shapes để tránh recompilation ngoài ý muốn.

## 25. Checkpointing và attention kernels tiết kiệm bộ nhớ

FlashAttention/memory-efficient attention giảm memory trung gian của attention bằng cách tính theo tiles hoặc kernel strategy khác, tránh lưu toàn bộ attention matrix theo cách naive. Activation checkpointing giảm số intermediate được giữ qua forward để phục vụ backward.

Hai kỹ thuật có thể bổ sung:
- Efficient attention giảm memory bên trong attention operator.
- Checkpointing giảm memory của các activations giữa nhiều operations/layers.

Nếu đã dùng FlashAttention, checkpointing vẫn có thể có lợi ở MLP, residual blocks hoặc các layers khác. Lợi ích thực tế phụ thuộc activation profile sau khi attention đã được tối ưu.

## 26. Checkpointing trong Vision Transformer và CNN

**Vision Transformer (ViT):**
- Token count phụ thuộc image resolution và patch size.
- Transformer blocks lặp lại nên dễ checkpoint theo block/segment.
- MLP expansion và hidden states có thể chiếm activation memory đáng kể.

**CNN:**
- Feature maps có shape gần \([B,C,H,W]\).
- Các tầng đầu có spatial resolution lớn nên activation tensors có thể lớn dù channel count chưa cao.
- Residual connections cần boundary tensors của các nhánh.
- Có thể checkpoint từng residual stage hoặc nhóm blocks.

Trong CNN có nhiều skip connections, không nên giả định mỗi block chỉ có một tensor đầu vào/đầu ra. Function checkpoint phải nhận đủ tensors cần thiết để tái tạo graph.

## 27. Checkpointing cho mô hình audio và sequence

Với audio models, activation memory phụ thuộc số frames, channel dimensions và số encoder layers. Sequence dài có thể làm hidden states và attention activations tăng mạnh.

Với time-series models, temporal windows dài hoặc multivariate channels lớn cũng tạo intermediate tensors đáng kể. Có thể checkpoint temporal blocks, recurrent stacks hoặc transformer encoder blocks.

Trong RNN có state được truyền qua time steps, checkpointing có thể áp dụng theo chunks/time segments. Cần giữ hidden state boundary và đảm bảo backward semantics tương ứng với truncated backpropagation through time (TBPTT) nếu đang dùng kỹ thuật đó. Checkpointing không tự thay đổi độ dài gradient horizon của TBPTT.

## 28. Chọn segment size

Segment size là số layers hoặc operations nằm trong một vùng checkpoint. Chọn size là bài toán trade-off:

| Segment | Saved boundaries | Recomputation | Đặc điểm |
|---|---|---|---|
| Rất nhỏ | Nhiều | Mỗi vùng ngắn | Ít recompute mỗi vùng nhưng savings có thể hạn chế |
| Trung bình | Vừa phải | Vừa phải | Điểm cân bằng thường cần benchmark |
| Rất lớn | Ít | Vùng dài | Có thể giảm saved boundaries nhưng recompute nhiều và peak memory trong vùng có thể tăng |

Không có một segment size tối ưu cho mọi model. Bắt đầu bằng checkpoint theo block lặp lại, đo memory/time, sau đó thử group nhiều blocks thành segment nếu cần.

## 29. Chọn nơi đặt checkpoint bằng profiling

Để quyết định vùng nào đáng checkpoint:
1. Đo peak memory của baseline.
2. Xác định module tạo activation lớn hoặc lặp nhiều lần.
3. Checkpoint một vùng tại một thời điểm.
4. Đo lại peak memory và step time.
5. Tính memory savings trên mỗi phần trăm thời gian tăng thêm.
6. Kết hợp các vùng có lợi nhất trong memory budget.

Có thể dùng PyTorch profiler và CUDA memory snapshot để phân tích sâu hơn. Đừng chỉ dựa vào parameter count: module ít parameters vẫn có thể tạo activation lớn nếu output tensor rộng.

## 30. Benchmark peak GPU memory

Ví dụ helper đo một training step:

~~~python
import torch
import time

def train_step(model, optimizer, inputs, targets, loss_fn):
    optimizer.zero_grad(set_to_none=True)
    with torch.autocast("cuda", dtype=torch.bfloat16):
        outputs = model(inputs)
        loss = loss_fn(outputs, targets)
    loss.backward()
    optimizer.step()
    return loss.detach()

def measure_training_step(
    model, optimizer, inputs, targets, loss_fn, warmup=3
):
    for _ in range(warmup):
        train_step(model, optimizer, inputs, targets, loss_fn)

    optimizer.zero_grad(set_to_none=True)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()

    start = time.perf_counter()
    loss = train_step(model, optimizer, inputs, targets, loss_fn)
    torch.cuda.synchronize()

    elapsed = time.perf_counter() - start
    peak_allocated = torch.cuda.max_memory_allocated()
    peak_reserved = torch.cuda.max_memory_reserved()

    return {
        "step_seconds": elapsed,
        "peak_allocated_gib": peak_allocated / (1024 ** 3),
        "peak_reserved_gib": peak_reserved / (1024 ** 3),
        "loss": float(loss),
    }
~~~

Đây là khung benchmark cho CUDA và BF16; chỉ dùng khi hardware hỗ trợ. Khởi tạo model, optimizer states và batch trước khi đo để không trộn chi phí khởi tạo vào training step. Chạy warm-up trước khi lấy số liệu; reset peak stats sau warm-up và synchronize trước/sau vùng đo.

`max_memory_allocated` đo bộ nhớ tensor đang được allocator cấp phát; `max_memory_reserved` gồm cả cache/reserved blocks của caching allocator. Hai số trả lời các câu hỏi khác nhau, nên báo rõ metric nào đang dùng.

Khi so sánh hai cấu hình, mỗi cấu hình nên bắt đầu từ cùng weights và optimizer state tương đương. Warm-up làm thay đổi weights nên cần clone/khởi tạo lại trạng thái cho từng lần benchmark; nếu không, phép đo có thể không còn cùng điều kiện.

## 31. So sánh baseline và checkpointed model

Một benchmark hợp lệ cần:
- Cùng model weights ban đầu.
- Cùng batch, sequence length và dtype.
- Cùng optimizer, loss và training step.
- Cùng warm-up policy và số iterations.
- Cùng hardware, driver và PyTorch version.
- Tách compile/warm-up time khỏi steady-state time.
- Đo peak allocated/reserved và wall-clock step time.
- Xác minh loss/gradients gần tương đương.

Nếu chạy hai cấu hình liên tiếp trong cùng process, optimizer state và allocator cache có thể ảnh hưởng số đo. Nên chạy cấu hình trong process sạch hoặc reset trạng thái có kiểm soát và báo phương pháp benchmark.

## 32. Đánh giá numerical equivalence

Checkpointing đúng phải tái tạo phép tính tương ứng để gradients hợp lệ. Tuy nhiên, floating-point kernels có thể không deterministic tuyệt đối; một số operations có thứ tự cộng khác hoặc nondeterministic behavior.

So sánh:
- Forward outputs giữa baseline và checkpoint.
- Loss values.
- Parameter gradients trên một batch nhỏ.
- Một optimizer step với seed cố định.
- Training curves qua nhiều seeds.

Với dropout, RNG preservation cần được giữ nếu muốn cùng stochastic mask. So sánh numerical không nhất thiết bitwise equal trên mọi accelerator, nhưng sai lệch phải nằm trong tolerance phù hợp với dtype/kernel.

## 33. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Checkpoint toàn model mà không profile | Tăng compute nhưng savings không đáng | Checkpoint vùng activation lớn |
| Dùng reentrant mode không phù hợp | Gradient bị thiếu hoặc autograd behavior hạn chế | Ưu tiên non-reentrant cho code mới |
| Tắt RNG preservation khi có dropout | Forward/recompute dùng mask khác | Giữ preserve_rng_state hoặc kiểm soát RNG |
| Function có side effects | State bị cập nhật nhiều lần | Dùng function tái lập, không side effects |
| BatchNorm cập nhật running stats khi recompute | Running statistics bị cập nhật lặp | Đổi boundary/normalization hoặc xác minh behavior |
| Recompute dùng autocast context khác | Output/gradient lệch | Giữ precision context nhất quán |
| Checkpoint trong eval | Tốn logic không cần thiết | Chỉ bật khi training |
| Không đo peak memory | Không biết bottleneck có được giải quyết | Đo allocated/reserved và runtime |
| So sánh sau compile warm-up không đồng đều | Benchmark thiên lệch | Đo steady-state cùng policy |
| Nhầm activation checkpoint với model checkpoint | Chọn sai kỹ thuật | Phân biệt memory trong step và resume state |
| Kỳ vọng giảm optimizer state | Memory vẫn gần như không đổi | Dùng optimizer/sharding/offload phù hợp |
| Chọn segment quá lớn | Recomputation dài, peak vùng tăng | Thử segment nhỏ hơn |
| Không test DDP | Lỗi hooks/synchronization | Chạy test nhiều rank |

## 34. Kết hợp với các kỹ thuật tối ưu bộ nhớ khác

Activation checkpointing thường được kết hợp với:
- **AMP/BF16/FP16:** giảm bytes per activation và tăng throughput khi hardware hỗ trợ.
- **Gradient accumulation:** giảm microbatch size trong khi giữ effective batch.
- **FlashAttention/memory-efficient attention:** giảm attention intermediate memory.
- **Optimizer state sharding:** phân tán optimizer states/parameters/grads giữa devices.
- **CPU/NVMe offloading:** chuyển một số state/tensors khỏi GPU, đổi lại transfer overhead.
- **Parameter-efficient fine-tuning:** giảm số parameters cần optimizer states/gradients.
- **Sequence packing/padding reduction:** tránh tính toán trên padding không cần thiết.

Các kỹ thuật tác động lên các thành phần memory khác nhau. Chọn theo bottleneck đã đo, không bật tất cả một cách máy móc.

## 35. Quy trình áp dụng trong dự án

1. **Đo baseline:** peak memory, step time, throughput và loss.
2. **Xác định bottleneck:** activation, parameters, gradients, optimizer states hay workspace.
3. **Chọn vùng checkpoint:** block/segment có activation lớn.
4. **Bật non-reentrant mode:** dùng `use_reentrant=False`.
5. **Giữ RNG/precision nhất quán:** đặc biệt khi có dropout và autocast.
6. **Kiểm tra function purity:** tránh side effects và mutable state.
7. **Kiểm tra gradients:** so sánh với baseline trên batch nhỏ.
8. **Benchmark:** peak allocated/reserved, step time và throughput sau warm-up.
9. **Tune segment size:** tìm điểm cân bằng memory/compute.
10. **Thử cấu hình thực tế:** DDP, accumulation, compile hoặc efficient attention nếu có.
11. **Theo dõi training quality:** loss, convergence và stability.
12. **Ghi cấu hình:** model version, checkpoint boundaries, dtype, hardware và PyTorch version.

## 36. Bài tập thực hành

### Bài A — Tính activation size

Một activation có shape \([B,L,D]=[4,1024,2048]\), dtype BF16 (2 bytes/element).

1. Tính số bytes của một tensor.
2. Đổi sang MiB (1 MiB = \(2^{20}\) bytes).
3. Nếu một block cần lưu 8 tensors có kích thước tương đương, tổng kích thước lý tưởng là bao nhiêu?

### Bài B — Scaling theo sequence length

Một model Transformer giữ batch và hidden dimension cố định, tăng sequence length từ 1.024 lên 2.048 tokens.

1. Hidden-state activation size thay đổi theo hệ số nào?
2. Với attention score tensor dạng \([B,H,L,L]\), kích thước thay đổi theo hệ số nào nếu materialize đầy đủ?
3. Vì sao FlashAttention và activation checkpointing giải quyết các vấn đề khác nhau?

### Bài C — Segment size

Một chuỗi có \(N=64\) layers. Dùng mô hình trực giác:
\[
M(k)\propto \frac{N}{k}+k.
\]

1. Tính biểu thức tỷ lệ tại \(k=4,8,16\).
2. Giá trị nào nhỏ nhất trong ba lựa chọn?
3. Vì sao kết quả này không xác định segment size tối ưu cho model thực tế?

### Bài D — Compute overhead

Baseline training step mất 0.80 giây. Sau checkpointing, step mất 1.04 giây.

1. Tính phần trăm overhead.
2. Nếu peak memory giảm từ 22 GiB xuống 14 GiB, tiết kiệm bao nhiêu GiB và bao nhiêu phần trăm?
3. Nêu một lý do cấu hình mới vẫn có thể hữu ích.

### Bài E — Dropout và RNG

Một Transformer block dùng dropout. Khi checkpoint, người học đặt `preserve_rng_state=False`.

1. Điều gì có thể xảy ra với dropout mask trong recomputation?
2. Vì sao điều đó có thể ảnh hưởng gradients?
3. Cấu hình mặc định an toàn hơn là gì?

### Bài F — Function side effects

Một checkpointed block có BatchNorm ở training mode và một counter tăng mỗi lần forward.

1. Vì sao recomputation có thể làm running statistics/counter thay đổi khác baseline?
2. Nêu hai cách thiết kế lại block.
3. Vì sao pure function là nguyên tắc hữu ích?

### Bài G — Chọn kỹ thuật theo bottleneck

Một model hết VRAM chủ yếu vì Adam optimizer states và parameters; activation memory chỉ chiếm phần nhỏ.

1. Activation checkpointing có giải quyết bottleneck chính không?
2. Nêu hai kỹ thuật có thể phù hợp hơn.
3. Khi nào checkpointing vẫn có thể có ích?

### Bài H — Thiết kế benchmark

Bạn cần so sánh baseline và checkpointed Transformer trên cùng GPU.

1. Nêu tối thiểu năm điều kiện phải giữ giống nhau.
2. Cần đo những memory/time metrics nào?
3. Vì sao cần warm-up và kiểm tra gradients?

## 37. Tự đối chiếu

**Bài A:** Số phần tử \(=4\times1024\times2048=8.388.608\). Bytes \(=8.388.608\times2=16.777.216\), tương đương 16 MiB. Tám tensors tương đương 128 MiB (chưa tính metadata/workspace).

**Bài B:** Hidden-state activations tăng gấp 2 vì tỷ lệ theo \(L\). Attention score tensor đầy đủ tăng gấp 4 vì tỷ lệ theo \(L^2\). FlashAttention giảm attention intermediate bằng tiled/memory-efficient computation; checkpointing giảm các activations được giữ qua forward/backward và tái tính khi cần.

**Bài C:** \(k=4\): \(64/4+4=20\). \(k=8\): \(64/8+8=16\). \(k=16\): \(64/16+16=20\). Trong ba lựa chọn, \(k=8\) nhỏ nhất. Công thức chỉ là mô hình trực giác; kiến trúc, skip connections, tensor sizes, kernel workspace và scheduling làm thay đổi peak memory.

**Bài D:** Overhead \(=(1.04-0.80)/0.80=30\%\). Memory giảm \(22-14=8\) GiB, tương đương \(8/22\approx36.36\%\). Cấu hình mới có thể cho phép tăng sequence length/batch size hoặc tránh OOM, cải thiện throughput hữu ích trên toàn workload.

**Bài E:** Recompute có thể tạo dropout masks khác forward ban đầu. Gradient khi đó dựa trên một stochastic computation khác, không còn khớp phép tính forward gốc. Giữ `preserve_rng_state=True` (mặc định) khi dùng dropout/stochastic operations, trừ khi đã kiểm soát randomness khác.

**Bài F:** Recomputation gọi forward thêm lần nữa, có thể cập nhật BatchNorm running statistics và counter lần nữa. Có thể đặt BatchNorm ngoài checkpointed region/đổi normalization không có running state; bỏ side effects/counter khỏi function hoặc chỉ cập nhật ở nơi không bị recompute. Pure function giúp cùng inputs và RNG state tạo kết quả nhất quán mà không làm thay đổi trạng thái ngoài ý muốn.

**Bài G:** Không, checkpointing chủ yếu giảm activation memory. Có thể dùng optimizer state sharding/ZeRO hoặc CPU offloading; giảm/đổi optimizer states hoặc dùng parameter-efficient fine-tuning cũng có thể phù hợp. Checkpointing vẫn hữu ích nếu sau khi xử lý parameters/optimizer, activation trở thành bottleneck hoặc cần tăng sequence/batch.

**Bài H:** Giữ cùng weights khởi tạo, data batch, dtype, optimizer/loss, hardware/software versions, warm-up và số iterations. Đo peak allocated/reserved memory, step time, throughput và loss. Warm-up loại ảnh hưởng khởi tạo/kernel compilation/cache; gradient comparison xác minh checkpoint không làm thay đổi computation ngoài tolerance dự kiến.

## 38. Ghi nhớ

- Activation memory đến từ intermediate tensors mà autograd cần cho backward.
- Activation checkpointing lưu một số boundary activations và recompute các intermediate trong backward.
- Kỹ thuật giảm activation memory bằng cách tăng compute/time; không trực tiếp giảm parameters, gradients hoặc optimizer states.
- Memory phụ thuộc batch size, sequence length, hidden dimension, số layers, dtype và architecture.
- PyTorch code mới thường nên chỉ định `use_reentrant=False`.
- Dropout cần RNG preservation để forward/recompute dùng cùng stochastic choices.
- Checkpointed functions nên tái lập và tránh side effects; chú ý BatchNorm running statistics.
- Autocast/precision context phải nhất quán giữa forward và recomputation.
- Checkpointing có thể kết hợp với AMP, gradient accumulation, DDP và FlashAttention.
- Đo peak allocated/reserved memory, step time, throughput và numerical behavior trước khi quyết định.
- Chọn checkpoint boundaries/segment size theo profiling và memory budget thực tế.

Activation checkpointing là một phép đánh đổi có kiểm soát giữa bộ nhớ và tính toán. Khi activation là bottleneck, lưu ít intermediate hơn và tính lại đúng lúc có thể giúp huấn luyện mô hình sâu hoặc chuỗi dài trên phần cứng giới hạn. Hiệu quả cần được xác nhận bằng benchmark cùng điều kiện, kiểm tra gradients và theo dõi chất lượng hội tụ.




