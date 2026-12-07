# Đồ thị tính toán trong học máy và vi phân tự động

## 1. Vì sao học máy sử dụng đồ thị tính toán?

Một mô hình học máy thực hiện nhiều phép toán liên tiếp trên tensor: nhân ma trận, cộng bias, activation, chuẩn hóa, attention, loss và cập nhật tham số. Những phép toán này phụ thuộc lẫn nhau. Kết quả của phép toán trước trở thành đầu vào của phép toán sau, tạo thành một mạng lưới quan hệ dữ liệu.

**Đồ thị tính toán (computational graph)** biểu diễn mạng lưới đó bằng các node và edge. Node có thể đại diện cho dữ liệu, tham số hoặc phép toán; edge biểu diễn dữ liệu được truyền giữa các phép toán. Runtime có thể dựa trên đồ thị để thực thi theo thứ tự phụ thuộc, lưu giá trị trung gian, tối ưu phép toán và tính gradient.

**Vi phân tự động (automatic differentiation, autodiff)** tính đạo hàm của chương trình bằng cách áp dụng quy tắc đạo hàm cho từng phép toán trong đồ thị. Trong deep learning, reverse-mode autodiff thường được dùng để tính gradient của một scalar loss theo hàng triệu tham số.

Các ý tưởng này liên hệ trực tiếp với DATAFLOW_PROGRAMMING: quan hệ phụ thuộc tạo thành đồ thị, node chỉ có thể chạy khi input cần thiết đã sẵn sàng, và những nhánh độc lập có thể được lập lịch song song.

```mermaid
flowchart LR
    X["Input x"] --> M["Linear: W x + b"]
    W["Parameters W, b"] --> M
    M --> A["Activation"]
    A --> L["Loss"]
    Y["Target y"] --> L
    L --> B["Backward / autodiff"]
    B --> GW["Gradient dL/dW"]
    B --> GB["Gradient dL/db"]
```

Bài học thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này mở rộng tư duy đồ thị sang hệ sinh thái học máy: cách framework ghi nhận phép toán tensor, tính gradient, tối ưu và thực thi graph.

Sau bài học, bạn có thể:

- Đọc một computational graph và xác định node, edge, input, parameter, output.
- Hiểu forward evaluation và reverse-mode autodiff.
- Phân biệt forward-mode với reverse-mode và biết khi nào dùng mỗi loại.
- Giải thích chain rule, gradient accumulation và vector-Jacobian product.
- Phân biệt eager/dynamic graph với static/compiled graph.
- Nhận diện vai trò của PyTorch, TensorFlow, JAX, ONNX, XLA và MLIR.
- Kiểm tra gradient, phát hiện graph break, memory bottleneck và lỗi shape.
- Hiểu graph partitioning, gradient synchronization và data parallel training.

## 2. Thành phần của computational graph

Một computational graph thường có:

- **Node:** biến tensor, tham số, hằng số hoặc phép toán.
- **Edge:** quan hệ truyền dữ liệu từ node này sang node khác.
- **Input:** dữ liệu đầu vào của mô hình.
- **Parameter:** giá trị được học, thường được optimizer cập nhật.
- **Output:** dự đoán hoặc kết quả trung gian.
- **Loss:** đại lượng scalar dùng để đánh giá sai lệch giữa dự đoán và mục tiêu.

Đối với mô hình feed-forward không có vòng lặp, graph thường là một DAG (directed acyclic graph). Các node được thực thi theo thứ tự topo: node chỉ chạy khi tất cả input phụ thuộc đã sẵn sàng.

### 2.1. Ví dụ một phép tính nhỏ

Xét:

```text
u = w * x
z = u + b
a = relu(z)
loss = (a - y) ** 2
```

Đồ thị có các cạnh:

```mermaid
flowchart LR
    X["x"] --> U["multiply"]
    W["w"] --> U
    U --> Z["add"]
    B["b"] --> Z
    Z --> R["ReLU"]
    R --> L["square loss"]
    Y["y"] --> L
```

Forward pass tính lần lượt u, z, a và loss. Backward pass bắt đầu từ loss rồi truyền gradient ngược qua các phép toán tới w, b và những input được yêu cầu tính đạo hàm.

### 2.2. Graph không chỉ là sơ đồ layer

Một neural network thường được vẽ bằng các layer, nhưng computational graph chi tiết hơn:

- một layer có thể chứa nhiều phép toán;
- một tensor có thể được dùng bởi nhiều node;
- hai nhánh có thể hội tụ tại phép cộng hoặc concatenate;
- weight sharing làm nhiều node dùng chung một parameter;
- residual connection tạo edge vòng qua một hoặc nhiều layer;
- control flow có thể biểu diễn bằng node điều kiện, loop hoặc graph con.

Vì vậy, graph phản ánh dependency thực tế của phép tính, không chỉ thứ tự các layer trong bản mô tả mô hình.

### 2.3. DAG và vòng lặp

Forward pass của một batch thường có thể biểu diễn thành DAG sau khi các vòng lặp đã được unroll hoặc đóng gói thành control-flow operation. RNN, while loop và dynamic control flow có thể được framework biểu diễn bằng loop node, graph con hoặc một chuỗi phép toán được tạo khi chạy.

Không nên giả định mọi chương trình học máy đều là một DAG tĩnh có kích thước cố định. Dynamic shape, nhánh điều kiện và vòng lặp có thể làm graph thay đổi giữa các lần thực thi hoặc làm compiler phải xử lý nhiều graph variant.

## 3. Tensor, shape và semantics của phép toán

Computational graph làm việc trên tensor. Shape, dtype, device và layout của tensor ảnh hưởng cả tính đúng đắn lẫn hiệu năng.

Ví dụ:

| Tensor | Shape | Ý nghĩa |
|---|---|---|
| x | [batch, features] | Batch dữ liệu đầu vào |
| W | [features, hidden] | Ma trận trọng số |
| b | [hidden] | Bias |
| h | [batch, hidden] | Hidden representation |
| y | [batch, classes] | Logits hoặc dự đoán |

Phép nhân ma trận:

\[
H=XW+b
\]

chỉ hợp lệ khi chiều cuối của X khớp chiều đầu của W và broadcasting của b phù hợp. Một graph có thể đúng về thứ tự node nhưng vẫn lỗi vì shape hoặc dtype không tương thích.

### 3.1. Shape inference

Framework/compiler có thể suy luận shape đầu ra từ shape đầu vào và semantics của operator. Shape inference hỗ trợ:

- phát hiện lỗi dimension trước khi chạy kernel;
- chọn kernel phù hợp;
- cấp phát memory;
- lập kế hoạch layout;
- tối ưu hoặc specialize graph theo shape.

Với dynamic shape, compiler có thể giữ symbolic dimension, tạo guard hoặc compile nhiều phiên bản. Một số graph không thể tối ưu mạnh nếu shape thay đổi tùy ý.

### 3.2. Dtype và mixed precision

FP32, FP16, BF16 và các kiểu integer có phạm vi, độ chính xác và chi phí khác nhau. Mixed precision có thể tăng throughput và giảm memory, nhưng gradient/loss có thể cần kỹ thuật ổn định số như loss scaling hoặc giữ một số phép tính ở độ chính xác cao hơn.

### 3.3. Layout và device

Tensor có thể nằm trên CPU, GPU hoặc accelerator khác. Layout và memory format ảnh hưởng cách kernel đọc/ghi dữ liệu. Một phép toán nhỏ có thể tốn nhiều thời gian nếu phải copy tensor giữa device hoặc đổi layout.

## 4. Forward evaluation: chạy graph theo dependency

Forward pass thực thi các node theo quan hệ phụ thuộc để tính output và loss. Runtime có thể:

- thực thi tuần tự theo thứ tự topo;
- chạy các node độc lập song song;
- kết hợp nhiều operator thành một kernel;
- chuyển dữ liệu giữa CPU và accelerator;
- lưu activation cần cho backward pass.

Ví dụ mô hình tuyến tính:

\[
\hat{y}=XW+b
\]

Với mean squared error:

\[
L(W,b)=\frac{1}{N}\sum_{i=1}^{N}(\hat{y}_i-y_i)^2
\]

Forward pass cần tính dự đoán và loss. Để tính gradient sau đó, framework thường lưu hoặc có khả năng tái tạo các giá trị trung gian cần thiết.

### 4.1. Dependency quyết định thứ tự

Hai node không phụ thuộc nhau có thể chạy song song nếu runtime có tài nguyên. Node cộng hai nhánh phải chờ cả hai input. Điều này giống scheduler trong dataflow graph: dependency quyết định khi nào node sẵn sàng.

### 4.2. Activation và memory

Activation là giá trị trung gian được tạo trong forward pass. Reverse-mode autodiff thường cần một phần activation để tính gradient. Mô hình sâu, batch lớn hoặc tensor lớn có thể làm memory activation chiếm phần đáng kể GPU memory.

### 4.3. Recompute thay vì giữ toàn bộ

Một số framework hỗ trợ activation checkpointing/rematerialization: chỉ giữ một số activation, còn lại tính lại trong backward pass. Cách này giảm memory nhưng tăng compute. Đây là một trade-off giữa lưu trữ và tính toán, tương tự việc chọn buffer hay recompute trong một dataflow pipeline.

## 5. Chain rule là nền tảng của autodiff

Giả sử:

\[
u=g(x),\qquad z=f(u)
\]

Theo chain rule:

\[
\frac{dz}{dx}=\frac{dz}{du}\frac{du}{dx}
\]

Nếu một graph có nhiều node liên tiếp, đạo hàm được truyền qua từng node bằng cách nhân/ghép các đạo hàm cục bộ theo đúng quy tắc của phép toán.

### 5.1. Ví dụ số học

Cho:

\[
u=wx,\qquad z=u+b,\qquad L=z^2
\]

Ta có:

\[
\frac{\partial L}{\partial z}=2z
,\qquad
\frac{\partial z}{\partial u}=1
,\qquad
\frac{\partial u}{\partial w}=x
\]

Do đó:

\[
\frac{\partial L}{\partial w}=2z\cdot1\cdot x=2x(wx+b)
\]

và:

\[
\frac{\partial L}{\partial b}=2z=2(wx+b)
\]

Autodiff áp dụng các quy tắc cục bộ này tự động theo graph đã thực thi.

### 5.2. Autodiff khác finite differences

Autodiff không ước lượng đạo hàm bằng cách thay đổi input một lượng rất nhỏ rồi lấy hiệu số. Nó áp dụng đạo hàm của các primitive operation theo chain rule. Kết quả vẫn chịu sai số floating-point và semantics của từng operator, nhưng không có sai số bước perturbation như finite differences.

Finite differences vẫn hữu ích để kiểm tra gradient trên tensor nhỏ bằng gradient checking, không phải cách huấn luyện chính cho mô hình lớn.

## 6. Forward-mode và reverse-mode autodiff

Autodiff có hai hướng lan truyền derivative phổ biến:

- **Forward mode:** truyền tangent/đạo hàm theo một hướng input từ đầu graph tới output.
- **Reverse mode:** truyền adjoint/gradient từ output ngược về các input cần đạo hàm.

### 6.1. Forward mode

Forward mode theo dõi đồng thời giá trị và đạo hàm theo một hướng đã chọn. Nếu đầu vào có rất ít biến nhưng output có nhiều thành phần, forward mode có thể hiệu quả.

### 6.2. Reverse mode

Reverse mode chạy forward để tính giá trị trung gian, sau đó chạy backward để truyền gradient từ output về nhiều input. Với một scalar loss và rất nhiều parameter, reverse mode thường phù hợp vì một backward pass có thể tính gradient cho toàn bộ parameter.

### 6.3. So sánh

| Tiêu chí | Forward mode | Reverse mode |
|---|---|---|
| Hướng truyền derivative | Input → output | Output → input |
| Giá trị khởi tạo | Tangent theo hướng input | Adjoint tại output |
| Phù hợp | Ít input, nhiều output | Nhiều input, ít output |
| Deep learning training | Ít phổ biến hơn cho gradient toàn bộ parameter | Phổ biến với scalar loss |
| Bộ nhớ | Thường ít cần lưu activation cho backward | Có thể cần lưu/tái tạo activation |
| Kết quả cơ bản | JVP | VJP |

Không có mode tốt nhất cho mọi bài toán. Một số hệ thống kết hợp cả hai để tính Jacobian hoặc đạo hàm của hàm có cấu trúc đặc biệt.

## 7. Reverse-mode: tape, adjoint và vector-Jacobian product

Trong reverse-mode, framework ghi nhận phép toán đã thực thi và thông tin cần thiết để tính gradient. Cấu trúc lưu lại này thường được gọi là tape hoặc autograd graph.

Với node:

\[
y=f(x)
\]

Nếu upstream đã có gradient:

\[
\bar{y}=\frac{\partial L}{\partial y}
\]

thì gradient truyền về x là:

\[
\bar{x}=\bar{y}\frac{\partial y}{\partial x}
\]

Với tensor, biểu thức tổng quát thường được thực hiện dưới dạng vector-Jacobian product (VJP), tránh tạo toàn bộ Jacobian nếu không cần.

### 7.1. Vì sao không tạo full Jacobian?

Nếu output có M phần tử và input có N phần tử, Jacobian có thể có M×N phần tử. Với tensor lớn, materialize toàn bộ ma trận này rất tốn memory và compute. Nếu chỉ cần gradient của scalar loss, VJP tính phép nhân Jacobian-transpose với vector upstream hiệu quả hơn.

### 7.2. Backward qua node nhiều input

Nếu một node có nhiều input, backward rule trả gradient cho từng input có yêu cầu gradient. Ví dụ:

\[
z=x+y
\]

thì:

\[
\frac{\partial z}{\partial x}=1,\qquad
\frac{\partial z}{\partial y}=1
\]

Gradient từ z được truyền về cả x và y.

### 7.3. Graph lifetime

Một số framework giải phóng graph/tape sau backward để tiết kiệm memory. Muốn tính nhiều lần gradient trên cùng graph có thể cần giữ graph hoặc tạo lại forward computation. Giữ graph lâu hơn làm tăng memory và có thể giữ tham chiếu tới tensor không cần thiết.

## 8. Gradient accumulation tại nhánh hội tụ

Nếu một tensor được dùng bởi nhiều nhánh, gradient từ tất cả nhánh phải được cộng lại tại tensor chung.

Ví dụ:

\[
a=f(x),\qquad b=g(x),\qquad L=h(a,b)
\]

Gradient tổng theo x:

\[
\frac{dL}{dx}=
\frac{\partial L}{\partial a}\frac{da}{dx}
+
\frac{\partial L}{\partial b}\frac{db}{dx}
\]

Đây là lý do backward engine phải tích lũy gradient từ nhiều consumer trước khi tiếp tục truyền về producer.

### 8.1. Parameter sharing

Một embedding hoặc weight matrix có thể được dùng ở nhiều vị trí trong graph. Gradient của parameter là tổng đóng góp từ tất cả lần sử dụng. Việc dùng chung parameter không có nghĩa mỗi vị trí có bản sao gradient riêng cần optimizer cập nhật độc lập.

### 8.2. Gradient accumulation qua nhiều mini-batch

Trong training, một số framework/runtime, tiêu biểu là PyTorch, tích lũy gradient vào buffer của parameter qua các lần backward cho tới khi optimizer step. Vì vậy, cần xóa gradient trước chu kỳ mới nếu muốn bắt đầu từ 0. Nếu không, gradient từ batch trước có thể cộng vào batch sau ngoài ý muốn. Framework khác có thể trả gradient như một giá trị riêng để caller chuyển cho optimizer, thay vì tự cộng vào buffer parameter.

Gradient accumulation qua nhiều mini-batch cũng được dùng có chủ đích để mô phỏng batch lớn khi memory hạn chế. Khi đó cần chia loss đúng cách để scale gradient phù hợp với batch tổng.

## 9. Eager, dynamic graph và static/compiled graph

Framework có thể xây dựng hoặc thực thi graph theo nhiều cách.

### 9.1. Eager execution

Eager mode thực hiện phép toán ngay khi chương trình gọi nó. Graph/tape có thể được ghi nhận đồng thời để autodiff. Cách này thuận tiện cho debug, dùng control flow của ngôn ngữ và quan sát tensor trung gian.

### 9.2. Dynamic graph

Dynamic graph được tạo theo các phép toán thực sự chạy trong lần thực thi. Nhánh if/loop có thể làm graph khác nhau giữa các input. Đây là cách tiếp cận quen thuộc của PyTorch eager autograd.

### 9.3. Static graph

Static graph được trace/build trước rồi runtime tối ưu và thực thi. Compiler có thể phân tích toàn graph, constant-fold, fusion và lập kế hoạch memory. Đổi lại, Python side effect hoặc control flow động cần được capture đúng semantics.

### 9.4. Graph compilation

Một số framework cho phép người dùng viết code eager nhưng compile một phần hoặc toàn bộ graph. Runtime có thể specialize theo shape/dtype, biên dịch kernel và tái sử dụng executable. Lần chạy đầu có thể chậm do tracing/compilation; các lần sau có thể nhanh hơn nếu graph được cache và input phù hợp.

| Cách chạy | Điểm mạnh | Điểm cần chú ý |
|---|---|---|
| Eager/dynamic | Debug trực tiếp, control flow linh hoạt | Overhead dispatch, tối ưu toàn graph hạn chế hơn |
| Static graph | Phân tích và tối ưu graph rộng hơn | Trace/capture và debugging phức tạp |
| Eager + compile | Kết hợp trải nghiệm viết code với compiler | Graph break, compile latency, specialization |

## 10. Các framework và ecosystem chính

| Hệ sinh thái | Graph/autodiff | Điểm nổi bật |
|---|---|---|
| PyTorch | Dynamic autograd, torch.compile và các graph representation | Trải nghiệm Python linh hoạt, hệ sinh thái model lớn |
| TensorFlow | Eager, GradientTape, tf.function graph | Graph execution, deployment và tooling tích hợp |
| JAX | Functional transformations như grad, jit, vmap | Composable transformations và compiler-oriented workflow |
| ONNX | Định dạng graph interchange | Trao đổi model giữa một số framework/runtime |
| XLA | Compiler cho linear algebra/tensor programs | Fusion, layout và code generation cho accelerator |
| MLIR | Hạ tầng compiler nhiều tầng | Biểu diễn và biến đổi graph/tensor ở nhiều abstraction level |

Các hệ sinh thái có thể thay đổi theo phiên bản. Khi chọn công cụ, cần kiểm tra operator coverage, accelerator, export path, deployment target, license và khả năng debug của phiên bản đang dùng.

### 10.1. PyTorch

PyTorch ghi nhận operation trên tensor cần gradient và xây autograd graph khi chạy. Người dùng gọi backward để tính gradient. torch.compile có thể capture và compile graph để tối ưu một số workload; graph break có thể làm một phần code chạy ngoài compiled region.

### 10.2. TensorFlow

TensorFlow hỗ trợ eager execution và GradientTape để ghi phép toán cần đạo hàm. tf.function có thể trace Python function thành graph để tối ưu/thực thi. TensorFlow ecosystem cũng có công cụ visualization, profiling và serving.

### 10.3. JAX

JAX dựa trên functional transformations như grad, jit và vmap. Hàm thường được viết theo phong cách functional, tránh mutable side effect để tracing/compilation có semantics dễ dự đoán. XLA thường tham gia compile computation cho accelerator.

### 10.4. ONNX và interchange

ONNX mô tả model bằng graph và operator set để trao đổi giữa công cụ/framework/runtime tương thích. Export không bảo đảm mọi operator, dynamic shape hoặc custom op được hỗ trợ giống hệt ở mọi runtime. Cần kiểm tra opset, dtype, layout và numerical parity sau export.

## 11. Ví dụ PyTorch: forward và backward

Ví dụ dưới đây tính loss của một mô hình tuyến tính nhỏ và dùng autograd lấy gradient của w và b:

```python
import torch

x = torch.tensor([1.0, 2.0, 3.0])
target = torch.tensor([2.0, 4.0, 6.0])

w = torch.tensor(0.5, requires_grad=True)
b = torch.tensor(0.0, requires_grad=True)

prediction = w * x + b
loss = ((prediction - target) ** 2).mean()

loss.backward()

print("loss:", loss.item())
print("dw:", w.grad.item())
print("db:", b.grad.item())
```

Khi tính loss, PyTorch ghi lại các operation có liên quan tới tensor yêu cầu gradient. backward() truyền gradient từ loss về w và b.

### 11.1. Gradient được tích lũy

Trong PyTorch, .grad của leaf tensor được tích lũy qua các lần backward. Training loop thường xóa gradient trước mỗi optimizer step:

```python
optimizer.zero_grad(set_to_none=True)
loss = model(inputs, targets)
loss.backward()
optimizer.step()
```

Nếu muốn tích lũy gradient qua nhiều micro-batch, chỉ zero_grad tại đầu chu kỳ accumulation và scale loss theo batch tổng.

### 11.2. Detach và no_grad

detach() tạo tensor không nối gradient history với graph trước đó. torch.no_grad() tắt ghi graph trong block; inference_mode có semantics tối ưu hơn cho inference và có một số ràng buộc bổ sung. Dùng nhầm các cơ chế này trong training có thể làm gradient không tới parameter mong muốn.

## 12. Ví dụ TensorFlow: GradientTape và tf.function

GradientTape ghi lại các phép toán được thực hiện trong context để tính gradient:

```python
import tensorflow as tf

w = tf.Variable(0.5)
b = tf.Variable(0.0)
x = tf.constant([1.0, 2.0, 3.0])
target = tf.constant([2.0, 4.0, 6.0])

with tf.GradientTape() as tape:
    prediction = w * x + b
    loss = tf.reduce_mean(tf.square(prediction - target))

dw, db = tape.gradient(loss, [w, b])
print(loss.numpy(), dw.numpy(), db.numpy())
```

GradientTape mặc định theo dõi các trainable variable được truy cập trong context. Với tensor thường, có thể cần tape.watch(tensor). Tape không persistent chỉ dùng một lần cho phép tính gradient; persistent tape cho phép nhiều lần gradient nhưng giữ thêm tài nguyên và cần được giải phóng.

### 12.1. Trace bằng tf.function

```python
@tf.function
def train_step(x, target):
    with tf.GradientTape() as tape:
        prediction = model(x, training=True)
        loss = loss_fn(target, prediction)
    gradients = tape.gradient(loss, model.trainable_variables)
    optimizer.apply_gradients(
        zip(gradients, model.trainable_variables)
    )
    return loss
```

tf.function trace function thành graph khi cần. Thay đổi shape, dtype hoặc Python argument có thể gây retracing. Nên dùng input signature khi shape contract phù hợp và tránh Python side effect phụ thuộc vào số lần trace.

## 13. Ví dụ JAX: grad, jit và vmap

JAX biến đổi hàm thuần để tính đạo hàm. jax.grad thường áp dụng cho hàm có scalar output:

```python
import jax
import jax.numpy as jnp

def loss_fn(params, x, target):
    w, b = params
    prediction = w * x + b
    return jnp.mean((prediction - target) ** 2)

params = (jnp.array(0.5), jnp.array(0.0))
x = jnp.array([1.0, 2.0, 3.0])
target = jnp.array([2.0, 4.0, 6.0])

loss_and_grad = jax.value_and_grad(loss_fn)
loss, gradients = loss_and_grad(params, x, target)
print(loss, gradients)
```

### 13.1. JIT compilation

```python
compiled_loss_and_grad = jax.jit(jax.value_and_grad(loss_fn))
loss, gradients = compiled_loss_and_grad(params, x, target)
```

jit trace/compile computation để tái sử dụng executable. Input shape/dtype hoặc static argument thay đổi có thể tạo compilation mới. Vì vậy, cần quan sát compile count/time và tránh vô tình tạo nhiều graph variant.

### 13.2. Vectorization

vmap biến đổi một hàm xử lý một phần tử thành phép tính trên batch mà không cần viết vòng lặp Python cho từng phần tử:

```python
def predict_one(params, x):
    w, b = params
    return w * x + b

predict_batch = jax.vmap(predict_one, in_axes=(None, 0))
predictions = predict_batch(params, x)
```

grad, jit và vmap có thể kết hợp, nhưng thứ tự transformation và shape semantics cần được hiểu rõ. Không phải mọi Python side effect đều tương thích với tracing.

## 14. Tối ưu computational graph

Compiler và runtime có thể biến đổi graph để giảm compute, memory hoặc data movement.

| Kỹ thuật | Tác dụng |
|---|---|
| Constant folding | Tính trước biểu thức chỉ phụ thuộc hằng số |
| Dead code elimination | Bỏ node không ảnh hưởng output |
| Common subexpression elimination | Dùng lại kết quả phép toán lặp |
| Operator/kernel fusion | Gộp nhiều phép toán để giảm launch và memory traffic |
| Layout optimization | Chọn layout phù hợp với accelerator/kernel |
| Precision lowering | Dùng dtype thấp hơn khi phù hợp |
| Memory planning | Tái sử dụng buffer có lifetime không chồng nhau |
| Rematerialization | Tính lại activation để giảm memory |
| Algebraic simplification | Rút gọn biểu thức theo quy tắc an toàn |

### 14.1. Operator fusion

Nếu graph có:

```text
y = relu(x * scale + bias)
```

Runtime có thể fuse multiply, add và ReLU thành một kernel. Điều này giảm số kernel launch và số lần đọc/ghi tensor trung gian. Với workload GPU, giảm memory traffic có thể quan trọng hơn giảm số phép tính.

### 14.2. Fusion không luôn nhanh hơn

Kernel quá lớn có thể tăng register pressure, giảm occupancy hoặc làm compilation lâu. Một số phép toán có thể cần materialize intermediate để tái sử dụng ở nhiều nhánh. Compiler phải cân bằng fusion với memory, parallelism và khả năng tái sử dụng dữ liệu.

### 14.3. Floating-point semantics

Biến đổi thứ tự phép cộng/nhân có thể làm kết quả floating-point khác một lượng nhỏ do phép toán không kết hợp tuyệt đối trong số học hữu hạn. Mixed precision và fusion có thể thay đổi sai số. Kiểm tra numerical tolerance thay vì đòi mọi bit output giống hệt.

## 15. Giới hạn của autodiff và các lỗi thường gặp

Autodiff tính derivative của các phép toán đã thực thi theo quy tắc mà framework cung cấp. Không phải mọi thao tác đều khả vi hoặc có gradient hữu ích.

### 15.1. Discrete operation

Các phép so sánh, argmax, lấy chỉ số nguyên hoặc sampling rời rạc thường không có gradient hữu ích theo cách trực tiếp. Một số mô hình dùng surrogate gradient, reparameterization trick hoặc estimator khác để huấn luyện qua biến rời rạc.

### 15.2. Nondifferentiable point

ReLU không khả vi tại 0 theo nghĩa cổ điển. Framework thường chọn một quy ước subgradient tại điểm đó. Với piecewise operation, cần hiểu gradient rule của implementation.

### 15.3. Detach/stop-gradient

Detach hoặc stop_gradient cắt đường gradient qua một node. Đây có thể là chủ đích trong target network, reinforcement learning hoặc tách nhánh loss; cũng có thể là lỗi nếu vô tình ngăn parameter được cập nhật.

### 15.4. In-place mutation và aliasing

Thay đổi tensor tại chỗ có thể xung đột với giá trị mà backward cần lưu. Framework có thể phát hiện version mismatch hoặc yêu cầu tránh mutation trên tensor tham gia graph. Dùng phép toán out-of-place khi semantics và autograd yêu cầu.

### 15.5. Vanishing/exploding gradients

Gradient có thể giảm dần hoặc tăng rất lớn khi nhân qua nhiều Jacobian. Theo dõi gradient norm, activation range và loss. Các kỹ thuật như initialization phù hợp, normalization, residual connection, gradient clipping và kiến trúc phù hợp có thể giúp.

### 15.6. NaN và Inf

NaN/Inf có thể xuất hiện do overflow, log/sqrt ngoài miền, chia cho zero, learning rate quá lớn hoặc mixed precision không ổn định. Kiểm tra loss, activation và gradient ở từng stage để tìm node đầu tiên tạo giá trị không hữu hạn.

## 16. Distributed training và graph partitioning

Khi mô hình hoặc batch lớn, graph có thể được thực thi trên nhiều device hoặc worker. Runtime cần phân chia computation và trao đổi tensor/gradient qua network.

### 16.1. Data parallelism

Mỗi worker giữ bản sao model và xử lý một shard dữ liệu. Sau backward, gradient được đồng bộ, thường bằng all-reduce hoặc cơ chế tương đương, rồi các worker cập nhật parameter nhất quán.

```mermaid
flowchart TD
    D["Global batch"] --> S["Shard batches"]
    S --> W1["Worker 1: forward/backward"]
    S --> W2["Worker 2: forward/backward"]
    S --> W3["Worker 3: forward/backward"]
    W1 --> A["All-reduce gradients"]
    W2 --> A
    W3 --> A
    A --> U["Optimizer update"]
```

### 16.2. Model/tensor parallelism

Model parallelism chia layer hoặc parameter giữa nhiều device. Tensor parallelism chia một phép toán lớn, ví dụ matrix multiplication, thành các phần trên nhiều device. Các chiến lược này thêm communication node vào graph và cần cân bằng compute với network transfer.

### 16.3. Pipeline parallelism

Pipeline parallelism chia model thành stage trên các worker/device khác nhau. Micro-batch đi qua các stage theo pipeline. Nếu stage có năng lực không cân bằng, worker có thể idle và activation phải được truyền qua network.

### 16.4. Communication là một phần của graph

All-reduce, all-gather, reduce-scatter và send/receive có thể xuất hiện như operation trong distributed execution graph. Một graph compute nhanh vẫn có thể chậm nếu communication, synchronization hoặc straggler chiếm phần lớn thời gian.

### 16.5. Determinism và reproducibility

Thứ tự reduction, asynchronous update, random seed và nondeterministic kernel có thể làm kết quả khác nhau giữa các lần chạy. Nếu cần reproducibility, hãy ghi version framework, compiler, hardware, seed, data order và precision mode.

## 17. Quan sát, debug, profiling và trao đổi graph

Chọn công cụ theo câu hỏi cần trả lời:

| Công cụ/khả năng | Dùng để |
|---|---|
| PyTorch autograd inspection / torchviz | Quan sát graph và quan hệ gradient ở phạm vi phù hợp |
| PyTorch Profiler | Đo operator, kernel, CPU/GPU time và memory |
| TensorBoard graph/profiler | Xem graph, trace và performance trong TensorFlow ecosystem |
| JAX make_jaxpr | Xem biểu diễn phép toán được trace |
| JAX profiler | Phân tích compile và runtime execution |
| ONNX checker/visualizer | Kiểm tra và xem graph đã export |
| Compiler IR tools | Kiểm tra graph trước/sau các pass tối ưu |

### 17.1. Debug shape và dtype

Kiểm tra shape, dtype, device và broadcasting ở các điểm nối quan trọng. Một lỗi shape có thể chỉ xuất hiện ở batch cuối hoặc sequence length khác thường. Dùng test với shape biên và dynamic dimension.

### 17.2. Debug gradient

- kiểm tra parameter có requires_grad/trainable hay không;
- xác minh loss phụ thuộc vào parameter;
- tìm nơi detach/stop-gradient;
- kiểm tra gradient None, zero, NaN hoặc Inf;
- so sánh với finite-difference trên tensor nhỏ;
- kiểm tra gradient scale và loss reduction.

### 17.3. Profile trước khi tối ưu

Đo thời gian forward, backward, optimizer, data loading và communication riêng. Quan sát GPU utilization, kernel launch, memory bandwidth, peak memory, compile time và synchronization. Đừng tối ưu graph chỉ dựa trên số node hoặc hình dạng sơ đồ.

### 17.4. Export và interoperability

ONNX có thể giúp chuyển model sang runtime khác, nhưng cần xác minh operator support, opset, dynamic axes, custom operator, preprocessing và numerical parity. Một graph export thành công về cú pháp chưa chứng minh output production tương đương.

## 18. Quy trình làm việc với computational graph

Một quy trình thực tế:

1. Viết model và xác định input/parameter/output/loss.
2. Kiểm tra shape, dtype, device và semantics của từng operator.
3. Chạy một batch nhỏ ở eager mode để kiểm tra output.
4. Kiểm tra gradient và xác nhận parameter nhận gradient mong muốn.
5. Profile forward/backward để tìm bottleneck compute, memory hoặc input pipeline.
6. Thử compile/fusion/mixed precision từng thay đổi một.
7. So sánh output và gradient theo tolerance đã định.
8. Kiểm tra nhiều shape, batch size và nhánh control flow.
9. Nếu distributed, đo communication và kiểm tra consistency giữa worker.
10. Export/deploy rồi chạy parity test trên runtime đích.

### 18.1. Tiêu chí chấp nhận

- loss và gradient hữu hạn;
- gradient không bị ngắt ngoài chủ đích;
- shape/dtype/device đúng;
- kết quả sau tối ưu nằm trong numerical tolerance;
- peak memory nằm trong ngân sách;
- throughput/latency cải thiện trên workload đại diện;
- distributed result và checkpoint đáp ứng yêu cầu;
- exported graph được runtime đích hỗ trợ.

## 19. Bài tập tự thực hành

**Bài 1 — Đọc graph.** Với công thức `u = w*x`, `z = u+b`, `loss = (z-y)^2`, hãy liệt kê node, edge, input và parameter. Node nào phải chạy trước loss?

**Bài 2 — Chain rule.** Tính `d(loss)/dw` và `d(loss)/db` cho graph ở Bài 1.

**Bài 3 — Chọn autodiff mode.** Một hàm có 3 input scalar và 10.000 output; bài toán cần Jacobian-vector product theo một hướng input. Mode nào thường phù hợp hơn? Giải thích.

**Bài 4 — Scalar loss và nhiều parameter.** Một mô hình có 50 triệu parameter và một scalar loss. Vì sao reverse-mode thường là lựa chọn phù hợp để lấy gradient?

**Bài 5 — Gradient accumulation.** Trong PyTorch, gọi backward hai lần mà không zero_grad có thể xảy ra điều gì? Khi nào tích lũy gradient là chủ đích?

**Bài 6 — Dynamic và static graph.** Nêu một lợi ích của eager/dynamic graph và một lợi ích của static/compiled graph. Graph break hoặc retracing ảnh hưởng ra sao?

**Bài 7 — Stop-gradient.** Nếu vô tình detach tensor giữa encoder và loss, biểu hiện nào có thể xuất hiện ở gradient của encoder?

**Bài 8 — Distributed training.** Data parallel worker tính gradient trên các shard khác nhau. Vì sao cần đồng bộ gradient trước optimizer update trong synchronous data parallel?

**Bài 9 — Export.** Model export ONNX thành công nhưng output khác framework gốc. Hãy nêu ít nhất bốn nguyên nhân cần kiểm tra.

**Bài 10 — Profiling.** GPU utilization thấp, CPU cao và profiler cho thấy nhiều phép toán tensor nhỏ. Những hướng tối ưu graph nào đáng thử?

### Gợi ý đáp án

- **Bài 1:** Node gồm x, w, multiply, b, add, y và square loss. Edge đi từ x/w tới multiply, multiply/b tới add, add/y tới loss. Multiply và add phải hoàn tất trước loss.
- **Bài 2:** `z = wx+b`; do đó `d(loss)/dw = 2(z-y)x` và `d(loss)/db = 2(z-y)`.
- **Bài 3:** Forward mode thường phù hợp vì chỉ cần một hướng input để tính JVP và số input nhỏ so với output.
- **Bài 4:** Reverse-mode tính gradient của một scalar output theo nhiều input/parameter bằng một backward traversal, thường hiệu quả hơn chạy forward derivative riêng cho từng parameter.
- **Bài 5:** .grad được cộng dồn qua backward calls. Đây là chủ đích khi gradient accumulation qua micro-batch; nếu không chủ đích, zero_grad trước chu kỳ mới.
- **Bài 6:** Eager/dynamic dễ debug và xử lý control flow linh hoạt; static/compiled cho phép phân tích/fusion và tối ưu rộng hơn. Graph break làm mất một phần vùng compile; retracing tăng compile overhead và có thể tạo nhiều graph variant.
- **Bài 7:** Gradient không truyền qua tensor đã detach; parameter phía encoder có thể nhận grad None/zero hoặc không được cập nhật từ loss đó.
- **Bài 8:** Đồng bộ để các worker cập nhật theo gradient tổng hợp của global batch; nếu mỗi worker tự cập nhật độc lập, model replicas có thể lệch nhau.
- **Bài 9:** Kiểm tra opset/operator semantics, preprocessing, dtype/precision, dynamic shape, layout, custom op, broadcasting và khác biệt numerical kernel.
- **Bài 10:** Thử operator fusion/torch.compile hoặc graph compilation, batch phép toán nhỏ, giảm Python dispatch, tối ưu data pipeline và profile kernel launch/memory transfer trước khi thay đổi.

## 20. Tổng kết

Computational graph biểu diễn dependency giữa tensor, parameter và phép toán. Forward pass tính output theo thứ tự phụ thuộc; autodiff áp dụng chain rule để truyền derivative. Reverse-mode đặc biệt phù hợp với deep learning vì một scalar loss cần gradient theo rất nhiều parameter. Tại các nhánh hội tụ, gradient được cộng dồn; activation và graph lifetime tạo trade-off giữa memory và recomputation.

Trong **DATAFLOW_PROGRAMMING**, tư duy graph giúp hiểu cách framework học máy lập lịch, tối ưu và phân phối phép toán. PyTorch, TensorFlow và JAX có cách xây dựng/biến đổi graph khác nhau; ONNX hỗ trợ trao đổi model, còn XLA/MLIR tham gia compiler ecosystem. Hãy kiểm tra shape, dtype, gradient, graph break, memory và communication bằng profiler trước khi tối ưu. Một graph chỉ thực sự tốt khi vừa đúng về toán học, vừa đáp ứng yêu cầu hiệu năng, độ ổn định và khả năng triển khai.
