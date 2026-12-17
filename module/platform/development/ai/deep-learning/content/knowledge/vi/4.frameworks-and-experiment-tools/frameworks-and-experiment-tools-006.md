# So sánh eager execution, graph execution và cơ chế biên dịch

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Công cụ thực hành  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; kiểm chứng cách thực thi mô hình và lựa chọn công cụ bằng kết quả thực nghiệm.

Khi viết mô hình học sâu, cùng một công thức toán học có thể chạy dưới nhiều cơ chế thực thi. Ta có thể cho từng phép toán chạy ngay khi dòng lệnh được gọi (*eager execution*), ghi lại các phép toán thành một đồ thị để thực thi có kế hoạch (*graph execution*), hoặc đưa chương trình qua một cơ chế biên dịch để tối ưu và tạo mã cho phần cứng (*compilation*). Những cơ chế này ảnh hưởng đến khả năng gỡ lỗi, tính linh hoạt, thời gian khởi động, bộ nhớ và hiệu năng huấn luyện/suy luận.

Điều quan trọng là **eager, graph và compilation không phải ba nhãn loại trừ nhau**. Một framework có thể chạy eager khi phát triển, trích xuất graph từ mã eager, rồi biên dịch các vùng graph đủ điều kiện. Graph có thể được thực thi bằng một runtime thông dịch hoặc bằng mã đã biên dịch; biên dịch cũng có thể diễn ra từng phần.

Sau bài này, người học có thể:

1. Phân biệt thời điểm xác định luồng thực thi, thời điểm chạy phép toán và thời điểm trả chi phí biên dịch.
2. Giải thích vì sao biểu diễn graph cho phép fusion, tái sử dụng bộ nhớ và lập lịch tối ưu nhưng có các ràng buộc về điều khiển động và tác dụng phụ.
3. Sử dụng ví dụ tối thiểu của **PyTorch eager / `torch.compile`**, **TensorFlow eager / `tf.function`** và **JAX / `jax.jit`**.
4. Thiết kế phép benchmark tách **thời gian biên dịch/khởi động** khỏi **thời gian chạy ổn định**, đồng thời so sánh tính đúng của output và gradient.
5. Chọn phương án thực thi phù hợp với kiến trúc, kích thước batch, shape biến đổi, phần cứng và mục tiêu triển khai.

## 1. Các khái niệm cốt lõi

### 1.1. Eager execution: gọi đến đâu, tính đến đó

Trong eager mode, từng phép toán được dispatch khi chương trình đi qua lời gọi tương ứng. Ví dụ:

~~~python
import torch

x = torch.tensor([1., 2., 3.])
y = x * 2
z = torch.relu(y - 3)

print(z)  # tensor([0., 1., 3.])
~~~

Khi thực hiện phép nhân, PyTorch đã tạo ra `y`; sau đó phép trừ và ReLU tạo ra `z`. Ta có thể quan sát tensor trung gian, đặt breakpoint và dùng các điều kiện Python thông thường. Eager thường đem lại trải nghiệm sửa lỗi trực tiếp, đặc biệt khi mô hình còn đang thay đổi.

**Không đồng nhất eager với chạy tuần tự trên CPU.** Khi tensor nằm trên GPU, lệnh được dispatch từ Python có thể xếp vào hàng đợi và GPU thực thi bất đồng bộ. “Eager” mô tả cách phép toán được gửi để chạy, không khẳng định mọi kernel đều hoàn thành trước khi Python đi sang dòng kế tiếp.

### 1.2. Graph execution: mô tả quan hệ giữa các phép toán

Trong graph execution, các phép toán và phụ thuộc dữ liệu của chúng được biểu diễn bằng đồ thị tính toán:

~~~mermaid
flowchart LR
    X["x"] --> MM["MatMul"]
    W["w"] --> MM
    MM --> ADD["Add bias"]
    B["bias"] --> ADD
    ADD --> RELU["ReLU"]
    RELU --> Y["y"]
~~~

Đồ thị biểu diễn rằng `MatMul` phải chạy trước `Add` và `ReLU`. Runtime hoặc compiler có thể phân tích đồ thị để lập lịch, loại bỏ một số thao tác không cần thiết, hợp nhất phép toán, lập kế hoạch vùng nhớ và phân bố công việc lên thiết bị. Những tối ưu cụ thể còn phụ thuộc framework, backend, cấu hình, loại tensor và phần cứng.

Có nhiều cách tạo graph:

- **Xây graph rõ ràng:** chương trình tạo các nút/phép toán rồi runtime chạy graph.
- **Tracing:** chạy/quan sát một hàm với đầu vào đại diện để ghi lại chuỗi phép toán; các nhánh chỉ được quan sát trong lần trace có thể gây hạn chế nếu cơ chế tracing không biểu diễn được điều kiện động.
- **Chuyển đổi mã nguồn / capture:** phân tích Python và trích xuất các vùng có thể biểu diễn bằng graph, đôi khi thêm điều kiện bảo vệ (*guards*) hoặc phân tách thành nhiều graph.
- **Biểu diễn điều khiển trong graph:** vòng lặp và nhánh được chuyển thành các toán tử điều khiển chuyên dụng, nếu backend hỗ trợ.

Graph không nhất thiết cố định mọi kích thước tensor: một số hệ thống hỗ trợ **dynamic shapes**, nhưng tính linh hoạt đó có thể làm tăng độ phức tạp, chi phí kiểm tra điều kiện hoặc hạn chế tối ưu.

### 1.3. Compilation: chuyển biểu diễn thành kế hoạch hoặc mã thực thi

Biên dịch trong học sâu có thể gồm nhiều pha:

~~~mermaid
flowchart LR
    A["Mã mô hình"] --> B["Capture / tracing"]
    B --> C["Biểu diễn trung gian (IR)"]
    C --> D["Tối ưu: fusion,<br/>loại bỏ biểu thức dư,<br/>lập lịch bộ nhớ"]
    D --> E["Lowering theo backend"]
    E --> F["Kernel / executable<br/>cho CPU, GPU hoặc accelerator"]
    F --> G["Chạy trên dữ liệu thực"]
~~~

Các framework khác nhau có thể bỏ qua, ghép hoặc lặp một số pha. Không phải lời gọi “compile” nào cũng tạo ra tệp nhị phân độc lập; có hệ thống biên dịch *just in time* (JIT) khi gặp một cấu hình đầu vào, lưu cache kết quả rồi tái sử dụng.

Một số thuật ngữ dễ nhầm:

| Thuật ngữ | Ý nghĩa | Điểm phân biệt |
|---|---|---|
| **Execution mode** | Cách phép toán được dispatch/thực thi | Eager và graph là hai mô hình thao tác phổ biến |
| **Graph capture/tracing** | Thu thập phép toán để tạo graph | Chưa bảo đảm graph đã được tối ưu/biên dịch |
| **Compiler/optimizer** | Phân tích graph/IR và sinh kế hoạch hoặc mã tốt hơn | Có thể chỉ biên dịch một vùng, không phải toàn bộ chương trình |
| **JIT compilation** | Biên dịch khi chạy với một cấu hình đầu vào | Có chi phí lần đầu và thường có cache |
| **AOT compilation** | Biên dịch trước giai đoạn phục vụ chính | Không có nghĩa là mọi shape hoặc nhánh động đều được hỗ trợ |
| **Autograd graph** | Ghi quan hệ khả vi phục vụ tính gradient | Đồ thị autograd động trong PyTorch eager **khác** với graph tối ưu hóa được compiler capture |
| **CUDA Graphs** | Ghi lại và phát lại chuỗi thao tác GPU phù hợp | Cơ chế giảm overhead launch; không đồng nghĩa chung với graph execution của mọi framework |

**Điểm kiểm tra:** Trích xuất graph, tối ưu graph, biên dịch kernel và thực thi kernel là những bước liên quan nhưng khác nhau. Khi đọc tài liệu hoặc benchmark, phải biết chính xác bước nào đang được đo.

## 2. So sánh trực tiếp ba khía cạnh

| Tiêu chí | Chạy eager | Thực thi theo graph | Vùng đã biên dịch |
|---|---|---|---|
| **Tính linh hoạt** | Thuận tiện với logic Python và hình dạng thay đổi | Phụ thuộc khả năng biểu diễn nhánh/vòng lặp/shape động của graph | Phụ thuộc compiler, guard và backend |
| **Khả năng gỡ lỗi** | Dễ xem từng giá trị, traceback gắn với Python | Cần công cụ xem graph, node và ánh xạ nguồn | Stack trace/kernel tối ưu có thể khó diễn giải |
| **Thời gian trước lần chạy đầu** | Thường ít chi phí capture/compile | Có thể mất thời gian tạo graph | Có thể thêm thời gian tracing, tối ưu và biên dịch đáng kể |
| **Hiệu năng chạy lặp** | Có thể tốn overhead dispatch/kernel launch | Có thể lập lịch và tái dùng thông tin cấu trúc | Có thể nhanh hơn nhờ fusion và tối ưu cho backend |
| **Bộ nhớ** | Tensor trung gian tồn tại theo từng phép | Có cơ hội phân tích vòng đời tensor | Có thể tối ưu bộ nhớ trung gian; đôi khi compiler cũng dùng thêm bộ nhớ |
| **Điều khiển phụ thuộc dữ liệu** | Nhánh Python linh hoạt | Cần nhánh được biểu diễn đúng trong graph | Có thể graph-break, fallback, chuyên biệt hóa hoặc lỗi |
| **Tái sử dụng trên shape mới** | Thường chạy ngay nếu phép toán hợp lệ | Phụ thuộc đặc tả shape của graph | Có thể dùng lại cache hoặc phải biên dịch lại |
| **Tính di động** | Phụ thuộc runtime và các toán tử sẵn có | Graph có thể hỗ trợ xuất/chuyển đổi | Mã máy thường gắn với backend/phần cứng mục tiêu |

Không có cột nào luôn “tốt nhất”. Ví dụ, một convolution lớn có thể vốn đã được thư viện GPU tối ưu cao; compiler không nhất thiết làm nó nhanh hơn. Trái lại, chuỗi hàng chục phép toán theo phần tử trên các tensor nhỏ có thể hưởng lợi đáng kể khi được gộp thành ít kernel.

## 3. Vì sao compiler có thể giúp mạng nơ-ron chạy nhanh hơn?

### 3.1. Hợp nhất kernel (operator fusion)

Trong eager, biểu thức:

\[
y=\operatorname{ReLU}(\,x\cdot a+b\,)
\]

có thể được thực hiện qua nhiều kernel: nhân từng phần tử → cộng từng phần tử → ReLU. Mỗi kernel có overhead launch và có thể đọc/ghi tensor trung gian từ bộ nhớ thiết bị.

Nếu compiler hỗ trợ, ba phép toán có thể được **fusion** thành một kernel tính trực tiếp `y`. Kết quả có thể là:

- Giảm số lần launch.
- Giảm truy cập bộ nhớ đối với tensor trung gian.
- Tối ưu chuỗi thao tác cho hình dạng, layout và phần cứng cụ thể.

**Giới hạn:** Fusion không phải lúc nào cũng khả thi hoặc có lợi. Sự khác nhau về dtype, layout, cấu trúc điều khiển, phép reduction, ràng buộc bộ nhớ và yêu cầu tính đúng có thể ngăn gộp kernel. Chi phí register hoặc áp lực tài nguyên GPU cũng có thể khiến một kernel quá lớn chạy chậm hơn.

### 3.2. Giảm overhead Python và chọn chiến lược backend

Một vòng huấn luyện có nhiều thao tác nhỏ có thể dành phần đáng kể thời gian cho việc chuyển từ Python sang backend. Graph capture cho phép runtime chạy đoạn đã biết mà giảm số lần dispatch. Compiler cũng có thể chuyên biệt hóa cho shape, dtype, stride, device hoặc giá trị cấu hình, tạo kế hoạch tối ưu hơn.

Đổi lại, chuyên biệt hóa làm xuất hiện **guards**: hệ thống phải kiểm tra đầu vào có còn đáp ứng giả định của graph đã biên dịch không. Nếu không, có thể chọn graph khác, biên dịch mới, quay về eager hoặc báo lỗi tùy hệ thống.

### 3.3. Tối ưu forward và backward không giống nhau

Trong huấn luyện, thời gian mỗi bước thường gồm: đọc/chuẩn bị batch → forward → loss → backward → cập nhật tham số. Một số hệ thống biên dịch được forward lẫn backward hoặc một phần optimizer, nhưng mức bao phủ tùy framework, mô hình và backend.

Không được lấy kết quả cải thiện **inference latency** để kết luận tốc độ **training step** tăng tương ứng. Huấn luyện còn chịu chi phí lưu activation, tính gradient, truyền dữ liệu, đồng bộ nhiều GPU và optimizer.

## 4. PyTorch: từ eager sang `torch.compile`

PyTorch thông dụng cho nghiên cứu nhờ khả năng diễn đạt mô hình bằng mã Python và quan sát tensor dễ dàng. Trong những bản PyTorch hỗ trợ `torch.compile`, ta có thể giữ mô hình ở dạng quen thuộc và yêu cầu hệ thống trích xuất/biên dịch các vùng có thể tối ưu.

### 4.1. Ví dụ đối chiếu output

~~~python
import torch
import torch.nn.functional as F

# Hàm chứa nhiều phép toán theo phần tử, không có tác dụng phụ.
def block(x, weight, bias):
    h = x @ weight + bias
    return F.gelu(h) * torch.sigmoid(h)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.manual_seed(7)
x = torch.randn(32, 128, device=device)
weight = torch.randn(128, 64, device=device)
bias = torch.randn(64, device=device)

# Mặc định block chạy theo cơ chế eager.
eager_out = block(x, weight, bias)

# Cần phiên bản PyTorch và backend tương thích với thiết bị.
compiled_block = torch.compile(block)
compiled_out = compiled_block(x, weight, bias)  # Có thể tốn thời gian biên dịch lần đầu.

torch.testing.assert_close(
    compiled_out, eager_out, rtol=1e-4, atol=1e-5
)
print(eager_out.shape)  # torch.Size([32, 64])
~~~

Đoạn mã trên mô tả cách sử dụng; không có bảo đảm compiler sẽ giảm thời gian với một ma trận nhỏ như ví dụ. Việc cấp phát, warmup, khả năng tương thích thiết bị và mức sai khác số học cần được xem xét trong phép thử thực tế.

### 4.2. Điều gì diễn ra phía sau?

Ở một triển khai PyTorch 2.x thông dụng, các thành phần quan trọng gồm:

1. **TorchDynamo** quan sát bytecode Python để capture những vùng phù hợp thành graph; vùng không capture được có thể gây **graph break**.
2. Đồ thị được chuyển sang biểu diễn trung gian, thường liên quan đến **FX graph** và các bước tối ưu/thực thi tương ứng.
3. Với tác vụ cần gradient, đường biên dịch có thể dùng **AOTAutograd** để xử lý các phần forward/backward cho tối ưu.
4. Backend mặc định phổ biến là **TorchInductor**, tạo các kernel hoặc mã phù hợp thiết bị; backend cụ thể và hành vi có thể thay đổi theo phiên bản/cấu hình.
5. Trên lần chạy sau, hệ thống kiểm tra **guards** để chọn graph đã biên dịch phù hợp; thay đổi shape/kiểu/trạng thái có thể dẫn đến recompilation.

Không nên xem các thành phần trên như một giao diện bất biến. Khi đánh giá kết quả, ghi **phiên bản PyTorch, backend, cấu hình compiler và phần cứng** thay vì khẳng định tất cả môi trường dùng cùng một đường biên dịch.

### 4.3. Kiểm tra cả gradient, không chỉ output

Hai triển khai tạo output gần nhau chưa chắc có gradient giống nhau nếu có sai khác trong thao tác khả vi hoặc precision. Có thể kiểm tra trên một hàm có trọng số yêu cầu gradient:

~~~python
import torch
import torch.nn.functional as F

def network(x, w, b):
    return F.gelu(x @ w + b)

compiled_network = torch.compile(network)

x = torch.randn(8, 16)
w = torch.randn(16, 4, requires_grad=True)
b = torch.randn(4, requires_grad=True)

eager_value = network(x, w, b)
compiled_value = compiled_network(x, w, b)

grad_eager = torch.autograd.grad(eager_value.sum(), (w, b))
grad_compiled = torch.autograd.grad(compiled_value.sum(), (w, b))

torch.testing.assert_close(eager_value, compiled_value,
                           rtol=1e-4, atol=1e-5)
for left, right in zip(grad_eager, grad_compiled):
    torch.testing.assert_close(left, right,
                               rtol=1e-4, atol=1e-5)
~~~

Tùy phép toán và thiết bị, cần dùng mức dung sai số học thích hợp. Khi có số học dấu phẩy động, thay đổi thứ tự phép cộng, fusion hoặc lựa chọn kernel có thể tạo ra sai khác nhỏ; sai khác có thể lớn hơn với mixed precision. Việc so sánh nên bao gồm kết quả nghiệp vụ (ví dụ recall/F1/MAE) nếu có thể.

### 4.4. Graph break và nhánh phụ thuộc dữ liệu

Một hàm Python có thể phụ thuộc trực tiếp vào giá trị tensor:

~~~python
def dynamic_branch(x):
    if x.sum().item() > 0:
        return x * 2
    return x - 2
~~~

Khi chạy eager, Python đọc scalar và chọn nhánh tại mỗi lần gọi. Với compiler, việc lấy giá trị tensor ra Python bằng `.item()` có thể dẫn tới **graph break** hoặc cơ chế đặc biệt phụ thuộc cấu hình; không được mặc định toàn bộ hàm sẽ thành một graph duy nhất. Những thành phần như in log, I/O, tương tác thư viện ngoài, cập nhật cấu trúc Python hoặc thay đổi hình dạng theo dữ liệu cũng có thể làm graph khó capture.

Các hướng xử lý:

- Đưa I/O và logging ra **ngoài** đoạn tính toán thường xuyên cần biên dịch.
- Dùng toán tử tensor tương đương như `torch.where` cho **lựa chọn theo phần tử** nếu ngữ nghĩa cho phép; chú ý hai nhánh có thể đều được tính, không tương đương với việc chỉ thực thi một nhánh đắt đỏ.
- Với điều khiển thực sự phụ thuộc dữ liệu, xem xét toán tử điều khiển graph chuyên dụng được framework hỗ trợ, hoặc chấp nhận graph break khi hợp lý.
- Đo lại hiệu năng sau khi xử lý graph break; việc cố ép toàn bộ chương trình vào một graph đôi khi khiến mã khó bảo trì hơn lợi ích nhận được.

**Không nhầm `fullgraph=True` với tăng tốc tự động.** Tùy cấu hình và phiên bản, lựa chọn này yêu cầu capture được toàn bộ vùng theo quy định và có thể báo lỗi khi không đáp ứng; hữu ích cho chẩn đoán chứ không phải giải pháp cho mọi nhánh động.

## 5. TensorFlow: eager, `tf.function` và XLA

TensorFlow 2 thường cho phép lập trình eager trực tiếp, sau đó dùng `tf.function` để chuyển một hàm thành graph có thể thực thi hiệu quả. Điều cần phân biệt là **`tf.function` tạo/chạy TensorFlow graph**; nó **không mặc nhiên có nghĩa toàn bộ graph đã được XLA biên dịch**.

~~~python
import tensorflow as tf

def eager_layer(x, w, b):
    return tf.nn.relu(tf.matmul(x, w) + b)

@tf.function
def graph_layer(x, w, b):
    return tf.nn.relu(tf.matmul(x, w) + b)

# Yêu cầu biên dịch bằng XLA cho hàm khi có hỗ trợ.
@tf.function(jit_compile=True)
def xla_layer(x, w, b):
    return tf.nn.relu(tf.matmul(x, w) + b)

x = tf.random.normal((32, 128))
w = tf.random.normal((128, 64))
b = tf.zeros((64,))

a = eager_layer(x, w, b)
g = graph_layer(x, w, b)
tf.debugging.assert_near(a, g)

# Chạy xla_layer(x, w, b) sau khi xác nhận phần cứng
# và các toán tử trong hàm tương thích với XLA.
~~~

Một số điểm thực hành:

- `tf.function` có thể **trace** lại khi chữ ký đầu vào thay đổi; cơ chế dùng `input_signature` hoặc tùy chọn giảm retracing có thể giúp hạn chế số graph được tạo.
- Các thao tác Python có tác dụng phụ trong lúc trace không nhất thiết được thực hiện lại mỗi lần graph chạy. Khi cần hành vi chạy theo graph, dùng API TensorFlow tương ứng.
- **AutoGraph** có thể chuyển một số cấu trúc điều khiển Python thành toán tử TensorFlow, nhưng mức hỗ trợ phụ thuộc mã nguồn, ngữ cảnh trace và kiểu điều kiện. Nhánh dữ liệu động có thể được viết tường minh bằng `tf.cond`.
- `jit_compile=True` yêu cầu đường biên dịch XLA phù hợp; nếu graph chứa toán tử/thiết bị chưa được hỗ trợ, hàm có thể báo lỗi thay vì tự tối ưu thành công.

Nên kiểm chứng riêng tính đúng của eager ↔ graph và graph ↔ XLA, đo riêng compilation/tracing, rồi mới so sánh độ trễ ổn định.

## 6. JAX: lập trình hàm và `jax.jit`

JAX cung cấp phép toán mảng quen thuộc trong phong cách hàm; `jax.jit` biên dịch hàm số để chạy hiệu quả trên backend phù hợp. JAX thường khuyến khích các hàm **thuần**: output xác định bởi input; tránh phụ thuộc tác dụng phụ Python trong phần được trace.

~~~python
import jax
import jax.numpy as jnp

def layer(x, w, b):
    return jax.nn.gelu(x @ w + b)

jitted_layer = jax.jit(layer)

x = jnp.ones((32, 128), dtype=jnp.float32)
w = jnp.ones((128, 64), dtype=jnp.float32)
b = jnp.zeros((64,), dtype=jnp.float32)

out_eager = layer(x, w, b)
out_jit = jitted_layer(x, w, b)

# Chờ phép tính bất đồng bộ hoàn thành trước khi kiểm tra/đo giờ.
out_jit.block_until_ready()
assert jnp.allclose(out_eager, out_jit, atol=1e-5, rtol=1e-4)
~~~

Một số giới hạn đáng chú ý:

- Chương trình được **trace** với thông tin trừu tượng về shape/dtype của đầu vào; thay đổi cấu hình có thể dẫn đến trace/compile mới.
- Nhiều điều kiện Python phụ thuộc **giá trị mảng đang trace** không thể chuyển thành bool Python bình thường. Dùng `jax.lax.cond`, `jax.lax.scan`, `jax.lax.while_loop` hoặc toán tử phù hợp khi muốn điều khiển nằm trong graph.
- Vòng lặp Python có thể được trải rộng khi trace hoặc gặp giới hạn với số vòng động. Với chuỗi thời gian dài, `lax.scan` thường là công cụ đáng cân nhắc.
- Đối với biến cấu hình điều khiển cấu trúc chương trình, có thể dùng đối số tĩnh theo API JAX; các giá trị tĩnh khác nhau có thể tạo executable riêng.
- `jax.grad` và `jax.jit` có thể được kết hợp nhưng cần thiết kế hàm theo quy ước của JAX (ví dụ cập nhật tham số và trạng thái dưới dạng dữ liệu được truyền qua hàm).

**Lưu ý benchmark:** JAX có thể dispatch bất đồng bộ; phép đo chỉ thời gian gọi Python trả về một mảng chưa xong không phản ánh thời gian kernel thực thi. Cần gọi `block_until_ready()` ở nơi thích hợp.

## 7. So sánh cách tiếp cận giữa các framework

| Góc nhìn | PyTorch | TensorFlow | JAX |
|---|---|---|---|
| Điểm xuất phát phổ biến | Mã mô hình eager, autograd động | Eager, có thể đóng gói graph bằng `tf.function` | Hàm thao tác mảng, kết hợp transformations |
| Kích hoạt biên dịch | `torch.compile(model_or_fn)` | `tf.function` cho graph; `jit_compile=True` khi yêu cầu XLA | `jax.jit(fn)` |
| Trích xuất/chuyển đổi | Capture vùng mã Python, có thể graph break | Trace và cơ chế AutoGraph cho cấu trúc được hỗ trợ | Trace hàm thành biểu diễn có thể hạ xuống compiler |
| Ràng buộc khi có nhánh động | Graph break, guards hoặc toán tử điều khiển phù hợp | Điều khiển graph/AutoGraph; cần lưu ý trace | Các toán tử `lax.cond`/`lax.scan` và giới hạn giá trị khi trace |
| Gradient | `torch.autograd`; đường compile có thể xử lý backward | `tf.GradientTape` | `jax.grad` và các phép biến đổi hàm |
| Rủi ro cần đo | Recompilation, vùng không capture, chi phí backend | Retracing, toán tử không hỗ trợ XLA, side effects | Recompile theo shape/static args, hạn chế điều khiển Python |

Đây là so sánh **cơ chế**, không phải xếp hạng framework. Khả năng compiler, tích hợp graph, hỗ trợ thiết bị và tốc độ thay đổi theo phiên bản. Thí nghiệm phải nêu rõ phiên bản thư viện, backend và phần cứng được đo.

## 8. Hiểu chính xác chi phí chạy lần đầu và lợi ích khi chạy lặp

### 8.1. Mô hình chi phí đơn giản

Với một cấu hình đầu vào ổn định, giả sử:

- `T_e` là thời gian trung bình của một lần chạy eager.
- `T_c` là thời gian capture + biên dịch ban đầu (phần chi phí tăng thêm).
- `T_g` là thời gian chạy một lần với graph/executable đã biên dịch.
- `N` là số lần chạy cùng cấu hình đủ điều kiện tái dùng graph.

Ta có xấp xỉ:

\[
T_{\text{eager,total}} \approx N T_e,\qquad
T_{\text{compiled,total}} \approx T_c + N T_g.
\]

Biên dịch chỉ có lợi về **tổng thời gian** trong mô hình đơn giản này khi:

\[
T_e > T_g
\quad\text{và}\quad
N > \frac{T_c}{T_e-T_g}.
\]

Ví dụ giả định: `T_e=12 ms`, `T_g=8 ms` và `T_c=2\,000 ms`. Mỗi lần chạy sau biên dịch tiết kiệm khoảng `4 ms`, nên cần **hơn 500 lần chạy** để bù chi phí compile. Nếu chỉ chạy 100 bước, tổng thời gian gồm biên dịch sẽ **lâu hơn** mặc dù `T_g<T_e`.

Mô hình còn đơn giản hóa nhiều yếu tố: thêm chi phí load dữ liệu, warmup, graph capture, đồng bộ GPU, bộ nhớ, cache và recompilation. Khi đổi shape, dtype, thiết bị hoặc trạng thái làm xuất hiện graph mới, tổng chi phí cần cộng thêm những lần biên dịch đó.

### 8.2. Ba con số phải báo cáo

**1. Cold-start / first-call latency:** Từ lúc yêu cầu đầu tiên đến khi có output. Có thể chứa tracing, compile và khởi tạo backend; đặc biệt quan trọng với serverless, batch chạy ngắn hoặc dịch vụ khởi động thường xuyên.

**2. Steady-state latency hoặc throughput:** Thời gian sau warmup, khi không còn compile. Phù hợp với hệ thống chạy liên tục, nhiều batch cùng hình dạng.

**3. End-to-end job time:** Tổng thời gian thực tế cho mục tiêu học tập/vận hành, gồm tải dữ liệu, tiền xử lý, huấn luyện, đánh giá, lưu checkpoint, compile và suy luận nếu có. Đây mới là đại lượng quyết định chi phí của một thí nghiệm hoàn chỉnh.

Chỉ báo cáo “nhanh hơn 2×” mà không nói **đo đại lượng nào** thường gây hiểu nhầm.

## 9. Thiết kế benchmark công bằng và có thể tái lập

### 9.1. Chọn kịch bản đo

Một thí nghiệm hợp lệ giữ nguyên:

1. **Cùng hàm/model**, bộ trọng số, dữ liệu và shape đầu vào; so sánh đúng những bước tương ứng.
2. **Cùng thiết bị và precision** (CPU/GPU/accelerator, float32, bfloat16 hoặc float16), cùng trạng thái train/eval.
3. **Cùng điều kiện batch:** batch size, chiều ảnh, độ dài chuỗi, số nút/cạnh đồ thị, cách padding.
4. **Cùng quy trình đồng bộ GPU** trước và sau đo; tránh lấy thời gian của việc xếp lệnh thay cho thời gian thực thi.
5. **Cùng quy tắc warmup**, số lần lặp và số lần đo; ghi trung vị và độ dao động thay vì chọn lần chạy đẹp nhất.
6. **Cùng phép xác minh kết quả:** output, gradient (nếu train) và metric nghiệp vụ trong sai số cho phép.

Để tránh ưu ái một phương án, có thể chạy nhiều phiên độc lập và đảo thứ tự đo sau warmup. Giữ tải hệ thống ổn định; nếu đo GPU chia sẻ, ghi lại việc có tiến trình khác sử dụng GPU không.

### 9.2. Khung benchmark inference PyTorch

Đây là khung **minh họa** để đo theo `latency per call` trên cùng một thiết bị. Chương trình cần môi trường có PyTorch tương thích với `torch.compile`; kết quả cụ thể tùy phần cứng.

~~~python
import statistics
import time
import torch
import torch.nn.functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.manual_seed(123)

def block(x, w, b):
    h = x @ w + b
    return F.gelu(h) * torch.sigmoid(h)

x = torch.randn(256, 512, device=device)
w = torch.randn(512, 512, device=device)
b = torch.randn(512, device=device)

eager = lambda: block(x, w, b)
compiled_fn = torch.compile(block)
compiled = lambda: compiled_fn(x, w, b)

with torch.no_grad():
    torch.testing.assert_close(eager(), compiled(),
                               rtol=1e-4, atol=1e-5)

def synchronize():
    if device.type == "cuda":
        torch.cuda.synchronize(device)

@torch.no_grad()
def measure_ms(fn, loops=100):
    synchronize()
    start = time.perf_counter()
    for _ in range(loops):
        result = fn()
    synchronize()
    elapsed = time.perf_counter() - start
    return elapsed * 1000 / loops

# Đo thời gian cuộc gọi đầu tiên riêng nếu đó là tiêu chí.
# Tại đây, phép assert_close ở trên đã kích hoạt compilation.
with torch.no_grad():
    for _ in range(10):
        eager()
        compiled()
synchronize()

eager_samples = [measure_ms(eager) for _ in range(7)]
compiled_samples = [measure_ms(compiled) for _ in range(7)]

print("eager median (ms):", statistics.median(eager_samples))
print("compile median (ms):", statistics.median(compiled_samples))
~~~

Hạn chế của khung này:

- `measure_ms` trả về **trung bình mỗi lần gọi trong một lượt 100 vòng**, rồi lấy trung vị của bảy lượt; đó không phải p95 độ trễ từng yêu cầu.
- Biên dịch có thể đã xảy ra ở lời gọi đầu của `compiled()` trong phần so sánh tính đúng; phải dùng thí nghiệm cold-start độc lập nếu muốn đo thời gian biên dịch.
- Phép benchmark tính riêng block, chưa tính DataLoader, tiền/hậu xử lý hoặc truyền dữ liệu CPU↔GPU. Khi cần đánh giá triển khai, phải đo pipeline thực.
- Với GPU, thời gian của từng kernel có thể bị chênh bởi clock, warmup, contention và đồng bộ. Không khẳng định số đo là benchmark ổn định khi mới chạy một lần.
- Compiler có thể không tối ưu hơn cho kích thước và phần cứng đang thử. Kết quả **bằng hoặc chậm hơn eager** vẫn là kết quả có giá trị.

### 9.3. Kiểm tra tốc độ và độ chính xác khi huấn luyện

Nếu mục tiêu là tối ưu training, cần đo **full training step** với cùng dữ liệu và trạng thái:

~~~python
# Pseudocode cho định nghĩa phần cần benchmark.
# Mỗi biến thể phải có model, optimizer, seed và dữ liệu tương ứng.
def train_step(model, optimizer, x, y):
    model.train()
    optimizer.zero_grad(set_to_none=True)
    logits = model(x)
    loss = torch.nn.functional.cross_entropy(logits, y)
    loss.backward()
    optimizer.step()
    return loss
~~~

Không dùng cùng một optimizer/model đã cập nhật liên tục để đo eager rồi compiled và coi hai lượt là đồng nhất. Nên khởi tạo lại từ **cùng checkpoint/optimizer state**, dùng batch giống nhau và giữ toàn bộ quy trình đo tương đương. Các lần kiểm chứng đầu tiên nên so sánh một bước forward, loss và gradient **trước khi** đo nhiều bước huấn luyện vì sai khác sau nhiều bước có thể tích lũy.

Trong GPU distributed training, còn cần quan sát thời gian đồng bộ gradient, giao tiếp liên GPU và tính tương thích của compiler với các bước collectives.

## 10. Shape động, điều khiển dữ liệu và chi phí biên dịch lại

Hệ thống deep learning ít khi chỉ gặp một shape:

- Ảnh từ nhiều camera có độ phân giải khác nhau.
- Văn bản có 16, 128 hoặc 2.048 token.
- Âm thanh dài vài giây đến vài phút.
- Chuỗi thời gian có cửa sổ quan sát thay đổi theo nhiệm vụ.
- GNN có số nút và số cạnh biến thiên giữa các đồ thị.

### 10.1. Khi nào cần chuyên biệt hóa lại?

Giả sử một hàm đã biên dịch với tensor `[B=32,L=128,D=768]`. Batch tiếp theo có `[B=8,L=512,D=768]`. Tùy compiler và các điều kiện bảo vệ, hệ thống có thể:

1. Chạy lại cùng graph nhờ các chiều động được hỗ trợ.
2. Chọn một executable đã cache cho shape mới.
3. Trích xuất/biên dịch một bản mới.
4. Chỉ chạy eager cho vùng không capture được hoặc báo lỗi tương thích.

Không thể suy ra hành vi chỉ từ tên API. Cần quan sát số lần trace/compile, tỷ lệ cache hit và hiệu năng thực.

### 10.2. Ba chiến lược kiểm soát shape

| Chiến lược | Ví dụ | Đánh đổi |
|---|---|---|
| **Padding về kích thước cố định** | Văn bản luôn `L=512`, thêm attention mask | Ít biến thể shape nhưng tăng tính toán ở token padding |
| **Bucketing** | Gom chuỗi vào các nhóm độ dài 64/128/256/512 | Giảm padding và số phiên bản graph; cần bộ gom batch |
| **Dynamic shapes** | Cho phép `B` hoặc `L` linh hoạt nếu compiler hỗ trợ | Có thể giảm recompile nhưng hạn chế một số tối ưu hoặc tăng overhead |

Chọn theo phân phối độ dài thực tế. Với văn bản thường xuyên có 20 token, ép mọi câu về 2.048 token có thể khiến chi phí attention tăng lớn hơn lợi ích hạn chế số graph. Với đồ thị, gộp đồ thị theo tổng số nút/cạnh của batch và dùng cấu trúc sparse có thể phù hợp hơn padding mọi graph lên một kích thước cố định rất lớn.

### 10.3. Những yếu tố ngoài shape

Compiler cũng có thể chuyên biệt hóa theo dtype, device, stride/layout, trạng thái train/eval, cờ cấu hình, giá trị hằng hoặc các giả định về hàm Python. Chẳng hạn, chuyển từ `float32` sang `bfloat16` hoặc từ `model.eval()` sang `model.train()` có thể thay đổi graph được dùng.

Trong bài toán có yêu cầu độ trễ chặt, hãy **warmup các cấu hình dự kiến** sau khi khởi tạo; đồng thời tính cả bộ nhớ cache và số lượng biến thể. Một hệ thống có vô số shape/nhánh khác nhau có thể không nhận được nhiều lợi ích từ biên dịch.

## 11. Áp dụng theo loại mô hình và dữ liệu

| Bối cảnh học sâu | Cơ hội khi dùng graph/compile | Điểm cần quan sát |
|---|---|---|
| **CNN xử lý ảnh** | Fusion activation, normalization, chuỗi toán tử theo phần tử; giảm overhead | Kích thước ảnh, layout NCHW/NHWC, convolution vốn đã tối ưu |
| **Transformer văn bản** | Tối ưu các đoạn attention/MLP, giảm overhead nhiều kernel nhỏ | Chiều dài chuỗi động, mask, KV-cache, bước giải mã autoregressive |
| **Âm thanh** | Lặp phép lọc/biến đổi phổ, inference theo đoạn | Độ dài clip, streaming chunk, trạng thái liên phiên |
| **Chuỗi thời gian** | Graph chạy lặp trên cửa sổ cố định, tối ưu reduction | Nhánh điều khiển theo tín hiệu, cửa sổ động và online update |
| **GNN** | Tối ưu các phép trên đặc trưng nút/cạnh, reduction phù hợp | Số nút/cạnh biến đổi, scatter/gather, sparse ops và backend |
| **Huấn luyện đa GPU** | Tối ưu phần tính toán trong mỗi thiết bị | Overhead truyền dữ liệu, all-reduce, memory, tính tương thích |

Với mô hình autoregressive, một bước sinh token thường nhỏ hơn bước xử lý toàn bộ prompt; benchmark cần tách **prefill** và **decode**. Compiler có thể hoạt động khác nhau giữa hai chế độ. Với GNN, phần đáng kể thời gian có thể ở gather/scatter hoặc tải đồ thị; fusion các phép theo phần tử không bảo đảm giải quyết nút thắt chính.

## 12. Những lỗi nhận định thường gặp

### “Graph luôn nhanh hơn eager”

**Không đúng.** Tối ưu chỉ có tác dụng khi giảm được nút thắt thực. Với model rất nhỏ, dữ liệu thay đổi shape liên tục hoặc số lần chạy ít, chi phí capture/compile/guard có thể vượt phần tiết kiệm. Với phép toán đã dùng thư viện kernel tối ưu, khả năng cải thiện có thể thấp.

### “Gọi `torch.compile` là toàn bộ mô hình đã được biên dịch”

**Không đủ bằng chứng.** Một số vùng có thể chạy qua graph, một số vùng graph break hoặc fallback. Cần quan sát công cụ chẩn đoán/compiler logs và so sánh hiệu năng đúng đoạn mong đợi.

### “`tf.function` và XLA là cùng một thứ”

**Không đúng.** `tf.function` tạo/chạy TensorFlow graph; `jit_compile=True` yêu cầu đường biên dịch XLA. Việc có graph không tự động bảo đảm kernel đã được compiler tối ưu theo cách cụ thể.

### “Eager PyTorch không có graph vì chạy từng lệnh”

**Không đúng trong bài toán gradient.** Trong eager, PyTorch autograd vẫn xây dựng cấu trúc phụ thuộc khả vi khi thực hiện các phép toán trên tensor yêu cầu gradient. Điều khác biệt là graph autograd phục vụ backward **không đồng nghĩa** vùng graph đã được capture và biên dịch để tối ưu thực thi.

### “Output gần giống nhau nghĩa là mô hình tương đương”

**Chưa đủ.** Khi huấn luyện cần kiểm chứng gradient, cập nhật tham số, ổn định số học và metric cuối cùng; khi triển khai cần kiểm tra latency, lỗi đầu vào, precision/dtype, memory và trường hợp biên. Với mô hình có yếu tố ngẫu nhiên như dropout, cần kiểm soát trạng thái train/eval và seed, đồng thời hiểu rằng chuỗi số ngẫu nhiên giữa hai execution mode không nhất thiết giống từng phần tử.

### “Đo một lần gọi API là đủ”

**Không đúng.** Lần gọi đầu có thể gồm compilation, các phép GPU có thể bất đồng bộ, còn các lần lặp sau có cache. Phải tách cold-start, steady-state và end-to-end.

## 13. Tình huống thực hành: chọn cơ chế cho dịch vụ phân loại văn bản

Một nhóm xây bộ phân loại ý định văn bản dùng Transformer, với ba chế độ đầu vào sau (dữ kiện giả định để luyện phân tích):

| Nhóm yêu cầu | Tỷ trọng | Độ dài token trước padding | Đặc điểm |
|---|---:|---:|---|
| A | 60% | 1–64 | Yêu cầu ngắn, đến thường xuyên |
| B | 30% | 65–256 | Yêu cầu vừa |
| C | 10% | 257–1.024 | Yêu cầu dài, biến thiên cao |

Yêu cầu vận hành minh họa: trả lời trong **p95 ≤ 150 ms** tính từ lúc nhận yêu cầu, có giới hạn bộ nhớ GPU 12 GB và dịch vụ xử lý nhiều nghìn yêu cầu mỗi giờ. Nhóm có thể bắt đầu ở eager để kiểm chứng tính đúng, sau đó thử compiler trên **cùng mô hình đã khóa**.

### 13.1. Phương án cần kiểm chứng

1. **Eager:** một baseline có tiền xử lý, batching, mask và đo đầy đủ latency.
2. **Compile với một kích thước tối đa `L=1\,024`:** dễ tái dùng graph nhưng phần lớn token trong nhóm A/B là padding, có thể gây lãng phí.
3. **Compile kết hợp bucket `L∈{64,256,1024}`:** giảm padding; tốn quản lý ba loại batch và có thể cần warmup từng bucket.
4. **Compile với khả năng hỗ trợ dynamic shape:** ít phiên bản hơn trong trường hợp tốt, nhưng cần kiểm tra mức tái sử dụng graph và hiệu năng tại từng độ dài.

Mỗi phương án phải giữ nguyên logic mask, output và metric. Một phương án có throughput cao nhưng p95 end-to-end vượt 150 ms hoặc thiếu bộ nhớ ở nhóm C **không đạt tiêu chí đã đặt**.

### 13.2. Bảng ghi thí nghiệm

Bảng sau chỉ là **mẫu ghi nhận**, không chứa số liệu thực nghiệm:

| Trường đo | Eager | Compile cố định | Compile bucket | Compile dynamic |
|---|---|---|---|---|
| Phiên bản framework/backend | Điền | Điền | Điền | Điền |
| Thời gian first-call (ms) | Đo | Đo | Đo từng biến thể | Đo |
| Thời gian steady-state p50/p95 (ms) | Đo | Đo | Đo theo bucket | Đo theo độ dài |
| End-to-end p95 (ms) | Đo | Đo | Đo | Đo |
| Throughput (yêu cầu/giây) | Đo | Đo | Đo | Đo |
| GPU memory peak (GB) | Đo | Đo | Đo | Đo |
| Số lần tracing/compilation lại | Ghi nếu có | Đo | Đo | Đo |
| Sai khác output/metric so với baseline | Mốc | Kiểm tra | Kiểm tra | Kiểm tra |
| Đạt p95 ≤ 150 ms và RAM GPU ≤ 12 GB? | Kết luận | Kết luận | Kết luận | Kết luận |

Ngoài độ dài chuỗi, phải giữ tương đồng loại GPU, batch size, phân phối traffic, tokenizer, precision và chính sách xếp hàng. Nếu một phương án cho kết quả tốt hơn, nhóm cần xác định nguyên nhân thuộc **compile**, **padding**, **batching** hay cách đo; không được gom mọi cải thiện vào nhãn “graph execution”.

## 14. Bài tập và lời giải tự đối chiếu

### Bài tập 1: nhận diện khái niệm

Cho ba nhận định:

- A. “Framework ghi phép toán thành graph, nhưng dùng runtime thực thi từng nút mà chưa tối ưu thành kernel mới.”
- B. “Hàm Python được gọi trực tiếp, có thể xem tensor sau mỗi phép.”
- C. “Compiler trích xuất graph rồi fusion một chuỗi phép cộng, nhân và activation.”

Hãy xác định nhận định nào minh họa graph execution, eager execution, và biên dịch tối ưu. Có trường hợp nào chứa nhiều hơn một khái niệm không?

### Bài tập 2: tính điểm hòa vốn

Một mô hình có `T_e = 20 ms`, `T_g = 12 ms` và `T_c = 1\,600 ms`; giả định không có recompile và không có chi phí khác. Sau ít nhất bao nhiêu **lần chạy nguyên** thì compiled có **tổng thời gian nhỏ hơn** eager?

### Bài tập 3: phân tích lỗi benchmark

Một người đo:

~~~python
start = time.perf_counter()
for _ in range(100):
    model(x_cuda)
elapsed = time.perf_counter() - start
~~~

Người đó kết luận “GPU xử lý xong 100 batch trong `elapsed` giây”. Hãy chỉ ra ít nhất hai vấn đề có thể khiến kết luận chưa chính xác.

### Bài tập 4: chọn phương án với shape biến thiên

Một bộ phân tích âm thanh nhận đoạn dài 1, 5 và 30 giây. Hãy nêu cách đo để so sánh: eager, compile theo bucket độ dài, compile với dynamic shape. Những chỉ số nào giúp phát hiện hiện tượng biên dịch lại thường xuyên?

### Gợi ý lời giải

**Bài 1:** A là graph execution nhưng không nhất thiết có compiler sinh kernel tối ưu; B là eager; C là graph capture **kết hợp** compilation. Các cơ chế có thể liên kết trong cùng một hệ thống.

**Bài 2:** Tiết kiệm mỗi lần chạy là `20−12=8 ms`. Điểm hòa vốn là `1\,600/8=200` lần; tại 200 lần, tổng thời gian **bằng nhau**. Để compiled **nhanh hơn** về tổng thời gian, cần **ít nhất 201 lần chạy**.

**Bài 3:** (1) GPU có thể thực thi bất đồng bộ nên thiếu đồng bộ trước/sau đoạn đo; (2) không tách warmup và compilation hoặc lần chạy đầu; (3) không ghi phân phối độ trễ qua nhiều lượt đo, độ trễ truyền dữ liệu và tải phần cứng; (4) nếu muốn đo độ trễ thật của toàn pipeline, chỉ đo `model(x_cuda)` là chưa đủ.

**Bài 4:** Dựng ba tập đại diện 1/5/30 giây, kiểm tra output giữa các chế độ rồi đo cold-start, steady-state, end-to-end p50/p95, throughput, memory peak và số lần trace/compile/cached executable. Với bucket, ghi riêng compilation và latency từng bucket; với dynamic shape, thay đổi độ dài liên tục rồi quan sát có phát sinh thêm compiler work hay không. Giữ phần cứng, batch size, dtype và tiền xử lý nhất quán.

## 15. Checklist khi chọn cơ chế thực thi trong một dự án học sâu

| Câu hỏi | Việc cần kiểm tra trước khi quyết định |
|---|---|
| Có cần gỡ lỗi và thay đổi mô hình liên tục? | Ưu tiên khả năng quan sát, kiểm tra correctness trên eager |
| Đầu vào có shape ổn định hay biến thiên? | Đo lại khi đổi batch size, độ dài chuỗi, số nút/cạnh |
| Có nhánh Python và thao tác I/O trong forward? | Kiểm tra khả năng graph capture, graph break và side effects |
| Nút thắt là CPU dispatch, memory bandwidth hay phép tính lớn? | Profiling trước khi chọn compiler; không dự đoán từ tên API |
| Compiler có thực sự biên dịch vùng mong muốn? | Xem logs/graph diagnostics và số lần recompilation |
| Có tiết kiệm đủ để bù thời gian biên dịch? | Tính cả cold-start, số lần chạy và cache theo cấu hình |
| Huấn luyện có ổn định? | So sánh loss, gradient, metric và chi phí full training step |
| Suy luận có đạt SLA? | Đo p95/p99 end-to-end, throughput và memory peak trên thiết bị đích |
| Kết quả có tái lập được? | Lưu phiên bản framework/backend, commit, shape/dtype, phần cứng và phương pháp benchmark |

**Ý chính cần nhớ:** eager execution thuận tiện để phát triển và quan sát; graph execution biểu diễn phụ thuộc giữa các phép toán để runtime lập kế hoạch; compilation có thể tối ưu graph và tạo mã phù hợp phần cứng. Một framework có thể kết hợp cả ba. Lựa chọn tốt phụ thuộc vào **tính đúng, cấu trúc mô hình, shape thực tế, tần suất chạy và kết quả benchmark có tính cả chi phí biên dịch**, chứ không phụ thuộc vào tên chế độ thực thi.
