# Thiết kế multilayer perceptron theo độ sâu và độ rộng

**Multilayer perceptron (MLP)** là mạng nơ-ron truyền thẳng gồm nhiều phép biến đổi tuyến tính xen kẽ hàm kích hoạt phi tuyến. MLP có thể làm mô hình chính trên dữ liệu đặc trưng dạng vector, hoặc làm tầng dự đoán (*head*) sau bộ mã hóa ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

Một quyết định thiết kế quan trọng là chọn **độ sâu** (*depth*: bao nhiêu tầng ẩn?) và **độ rộng** (*width*: mỗi tầng có bao nhiêu nơ-ron?). Cả hai ảnh hưởng đến năng lực biểu diễn, số tham số, chi phí suy luận, mức độ dễ tối ưu và khả năng khái quát hóa. Mạng lớn hơn không mặc nhiên tốt hơn: kiến trúc phải được so sánh bằng thí nghiệm có kiểm soát.

Bài thuộc chương **Mạng truyền thẳng** của module **AI_DEEP_LEARNING**, tập trung vào việc thiết kế, huấn luyện và đánh giá mạng nơ-ron. Sau bài này, người học có thể:

- Vẽ cấu trúc MLP và tính kích thước tensor sau từng tầng.
- Tính số tham số của mạng, nhận diện tác động riêng của tăng độ sâu và tăng độ rộng.
- Giải thích tác động của hàm kích hoạt, khởi tạo, chuẩn hóa, residual connection và regularization.
- Xây dựng MLP có độ sâu/độ rộng cấu hình được bằng PyTorch.
- Lựa chọn kiến trúc dựa trên loss, metric validation, độ ổn định qua seed và chi phí tài nguyên.

## 1. MLP biến đổi dữ liệu như thế nào?

Với đầu vào `x\in\mathbb{R}^{d}`, một tầng kết nối đầy đủ (*fully connected* hoặc *dense*) có dạng:

$$
z^{(\ell)} = W^{(\ell)}h^{(\ell-1)} + b^{(\ell)},\qquad
h^{(\ell)}=\phi\big(z^{(\ell)}\big),
$$

trong đó:

- `h^{(0)}=x` là vector đầu vào.
- `W^{(\ell)}\in\mathbb{R}^{n_\ell\times n_{\ell-1}}` là ma trận trọng số.
- `b^{(\ell)}\in\mathbb{R}^{n_\ell}` là vector độ lệch.
- `n_\ell` là số nơ-ron của tầng `\ell`.
- `\phi` là hàm kích hoạt phi tuyến như ReLU, GELU, SiLU hoặc Tanh.

Một MLP dùng để phân loại `C` lớp có thể tạo vector logit `z_{\text{out}}\in\mathbb{R}^{C}` ở tầng cuối. Nếu sử dụng `CrossEntropyLoss` của PyTorch thì **đưa logit trực tiếp vào loss**, không cần thêm `softmax` ở cuối mạng khi huấn luyện. Với hồi quy, tầng cuối thường tạo một hay nhiều số thực; cách biến đổi đầu ra tùy thuộc miền giá trị cần dự đoán.

Ví dụ:

```text
Đầu vào                  Các tầng ẩn                 Đầu ra
x ∈ R^20           h1 ∈ R^64 → h2 ∈ R^32           z ∈ R^3
 [20]  ── Linear ── ReLU ── Linear ── ReLU ── Linear ── [3]
           20→64                64→32                 32→3
```

Với batch gồm `B` ví dụ, shape đi qua mạng lần lượt là `[B,20]\to[B,64]\to[B,32]\to[B,3]`. Mạng chỉ hiểu phép tính trên tensor; **ý nghĩa** của ba phần tử đầu ra do bài toán và hàm mất mát quyết định.

### 1.1. Vì sao phải có phi tuyến?

Nếu xếp chồng các phép biến đổi tuyến tính mà không có hàm kích hoạt giữa chúng:

$$
W_3(W_2(W_1x+b_1)+b_2)+b_3 = W'x+b',
$$

thì toàn bộ mạng vẫn chỉ là **một phép biến đổi affine**. Tăng số tầng tuyến tính không làm xuất hiện khả năng biểu diễn quan hệ phi tuyến. Các hàm kích hoạt giúp MLP mô hình hóa tương tác phức tạp giữa đặc trưng, ví dụ hai tín hiệu phải cùng xuất hiện mới làm tăng xác suất một sự kiện.

## 2. Độ sâu và độ rộng được định nghĩa thế nào?

- **Độ sâu theo số tầng ẩn (`L`):** số tầng `Linear` có kích hoạt nằm **trước** tầng đầu ra. Một số tài liệu đếm luôn tầng đầu ra; khi so sánh cần nêu rõ quy ước.
- **Độ rộng tầng `\ell` (`n_\ell`):** số đơn vị đầu ra của tầng đó. Các tầng có thể cùng độ rộng hoặc dùng cấu hình thay đổi như `[128,64,32]`.
- **Chiều đầu vào (`d`)** và **chiều đầu ra (`C`)** do dữ liệu/nhiệm vụ định hướng; chúng **không** nên bị thay đổi tùy tiện chỉ để so sánh độ sâu/độ rộng.

| Cấu hình | Số tầng ẩn theo quy ước này | Độ rộng từng tầng ẩn | Nhận xét |
|---|---:|---|---|
| `20 → 2` | 0 | Không có | Baseline tuyến tính |
| `20 → 32 → 2` | 1 | `[32]` | MLP nông |
| `20 → 32 → 32 → 2` | 2 | `[32,32]` | Tăng độ sâu, giữ width 32 |
| `20 → 32 → 32 → 32 → 32 → 2` | 4 | `[32,32,32,32]` | MLP sâu hơn với width cố định |
| `20 → 128 → 128 → 2` | 2 | `[128,128]` | Rộng hơn tại cùng độ sâu hai tầng ẩn |
| `20 → 128 → 64 → 32 → 2` | 3 | `[128,64,32]` | Kiểu giảm dần độ rộng (*tapered*) |

Một kiến trúc sâu nhưng rất hẹp có thể tạo **nút thắt biểu diễn** ở tầng trung gian. Một kiến trúc rất rộng có thể tốn nhiều tham số mà không cải thiện metric. Do đó cần đặt giả thuyết thực nghiệm: nhiệm vụ cần biểu diễn theo nhiều bước phi tuyến hơn, hay cần chứa nhiều kiểu đặc trưng song song hơn?

### 2.1. Tăng độ sâu thường mang lại điều gì?

Nhiều tầng cho phép ghép các phép biến đổi phi tuyến thành các mức biểu diễn liên tiếp. Chẳng hạn, sau khi một bộ mã hóa âm thanh tạo embedding, các tầng MLP có thể kết hợp lần lượt các tín hiệu về ngữ âm, điều kiện ghi và đặc trưng ngữ cảnh để dự đoán nhãn. Ở cùng độ rộng, thêm tầng làm tăng số phép biến đổi có thể học.

Với hàm mục tiêu thích hợp, mạng sâu đôi khi biểu diễn một số quan hệ hiệu quả hơn mạng nông. Tuy nhiên:

- **Độ sâu không bảo đảm chính xác hơn.** Kiến trúc sâu có thể khó tối ưu, nhạy với khởi tạo và regularization.
- Gradient truyền qua nhiều phép toán có thể giảm hoặc tăng biên độ quá mức.
- Độ trễ suy luận có thể tăng vì nhiều tầng phải được tính theo thứ tự.
- Nếu dữ liệu ít hoặc nhiễu, thêm tầng có thể làm tăng khả năng học cả nhiễu của train.

### 2.2. Tăng độ rộng thường mang lại điều gì?

Tầng rộng hơn có nhiều chiều biểu diễn trung gian, giúp mô hình học thêm kiểu tương tác đặc trưng trong cùng một tầng. MLP một tầng ẩn đủ rộng với một số hàm kích hoạt phi tuyến có tính chất **xấp xỉ phổ quát** cho lớp hàm liên tục trên miền compact, theo các điều kiện toán học phù hợp.

Định lý xấp xỉ phổ quát **không** nói một mạng hữu hạn sẽ tự học được mọi hàm từ dữ liệu có sẵn, không nói cần bao nhiêu nơ-ron, và không bảo đảm quá trình tối ưu tìm được nghiệm tốt. Mạng rộng hơn thường làm tăng kích thước ma trận và bộ nhớ tham số, nhưng GPU đôi khi thực thi phép nhân ma trận rộng hiệu quả hơn nhiều tầng nhỏ nối tiếp. Phải đo tốc độ thật trên phần cứng mục tiêu.

## 3. Tính số tham số trước khi huấn luyện

Một tầng `Linear(n_{\text{in}},n_{\text{out}})` có:

$$
P_{\text{linear}}
=n_{\text{in}}n_{\text{out}}+n_{\text{out}}
=(n_{\text{in}}+1)n_{\text{out}},
$$

trong đó phần đầu là trọng số và phần sau là bias. Với MLP có `L\ge1` tầng ẩn cùng width `h`, `d` đầu vào, `C` đầu ra:

$$
P=(dh+h)+(L-1)(h^2+h)+(hC+C).
$$

Hàm kích hoạt ReLU/GELU tự thân thường không có tham số học được. Nếu chèn `LayerNorm`, `BatchNorm` hoặc các thành phần khác có tham số, phải **cộng thêm** phần đó vào tổng.

**Ví dụ tính tay:** xét MLP phân loại hai lớp với `d=20`, `C=2`, chỉ dùng `Linear` và ReLU, mọi tầng ẩn có cùng width:

| Tầng ẩn `L` | Width `h` | Sơ đồ | Tham số có thể học |
|---:|---:|---|---:|
| 0 | — | `20→2` | `20\times2+2=42` |
| 1 | 32 | `20→32→2` | `672+66=738` |
| 2 | 32 | `20→32→32→2` | `672+1056+66=1.794` |
| 4 | 32 | `20→32→32→32→32→2` | `672+3\times1056+66=3.906` |
| 2 | 128 | `20→128→128→2` | `2.688+16.512+258=19.458` |

Tại cùng độ sâu hai tầng ẩn, tăng width từ 32 lên 128 tức tăng gấp bốn mỗi chiều ẩn nhưng số tham số tăng từ **1.794 lên 19.458**, hơn 10 lần. Nguyên nhân là tầng ẩn–ẩn có `h^2` trọng số. Với mạng nhiều tầng ẩn rộng, phần bậc hai này thường chiếm ưu thế.

### 3.1. Chi phí tính toán và bộ nhớ

Với batch size `B`, chi phí phép nhân ma trận của các tầng dense xấp xỉ tỷ lệ:

$$
\text{Compute}\propto B\sum_{\ell}n_{\ell-1}n_{\ell}.
$$

Bộ nhớ dành riêng cho **tham số** tỷ lệ với `\sum_\ell n_{\ell-1}n_\ell`; bộ nhớ **activation** trong huấn luyện còn tăng theo `B\sum_\ell n_\ell` và các tensor mà autograd cần lưu. Optimizer như AdamW cần thêm trạng thái cho tham số, nên không thể ước lượng toàn bộ VRAM chỉ bằng cách lấy số tham số nhân kích thước một số float.

Tăng **độ rộng** làm tăng đáng kể chi phí các ma trận ẩn–ẩn; tăng **độ sâu** làm tăng số tầng và thường tăng chi phí theo số tầng ở cùng width. Độ sâu cũng ảnh hưởng đến phần tính toán bắt buộc nối tiếp, trong khi một số phép tính trong tầng rộng có thể song song hóa tốt. Kết quả latency phụ thuộc batch, thiết bị, kiểu số, thư viện và kích thước ma trận thực tế.

## 4. Chọn hình dạng các tầng ẩn

Không có công thức duy nhất để suy ra cấu hình tối ưu từ số dòng dữ liệu. Có thể bắt đầu bằng các họ kiến trúc rõ ràng rồi đánh giá:

| Họ kiến trúc | Ví dụ | Khi nào đáng thử | Điều cần quan sát |
|---|---|---|---|
| Width không đổi | `[64,64,64]` | Baseline dễ so sánh tác động độ sâu | Loss theo epoch, chi phí và độ ổn định |
| Giảm dần | `[256,128,64]` | Muốn nén dần biểu diễn trước tầng ra | Tầng hẹp có làm mất thông tin cần thiết không |
| Tăng rồi giảm | `[64,256,64]` | Muốn có biểu diễn trung gian giàu chiều | Số tham số và hiện tượng quá khớp |
| Rộng nông | `[256]` | Tập đặc trưng đã tốt, tương tác không quá phức tạp | So với mô hình tuyến tính và MLP sâu |
| Sâu có residual | Nhiều block width 128 và cộng skip | Khi tăng chiều sâu khiến tối ưu khó | Tốc độ hội tụ, gradient, latency |

Một thiết kế **giảm dần** thường gặp khi đầu vào là embedding kích thước lớn và cần dự đoán ít nhãn. Nhưng “giảm dần luôn tốt hơn” là khẳng định không có cơ sở chung. Nếu tầng hẹp đóng vai trò *bottleneck* quá sớm, mô hình có thể bỏ mất đặc trưng hữu ích trước khi học được tương tác cần thiết.

Nếu dữ liệu đầu vào được tạo bởi encoder pretrained, nên hỏi: encoder đã học được đặc trưng phù hợp đến mức nào? Với embedding rất tốt, một **linear probe** hoặc MLP một tầng ẩn đôi khi đã đủ; tăng head quá sâu có thể thêm độ phức tạp mà không cải thiện khả năng khái quát hóa.

## 5. Các thành phần hỗ trợ tối ưu MLP

### 5.1. Hàm kích hoạt

| Hàm | Trực giác | Lưu ý thực hành |
|---|---|---|
| ReLU: `\max(0,z)` | Đơn giản, tạo phi tuyến và hoạt động thưa | Nơ-ron có thể bị “chết” nếu đầu ra trước kích hoạt liên tục âm |
| GELU | Biến đổi mượt theo giá trị đầu vào | Phổ biến trong nhiều kiến trúc Transformer, chi phí có thể lớn hơn ReLU |
| SiLU/Swish: `z\sigma(z)` | Phi tuyến mượt, cho tín hiệu cả vùng âm | Nên đo thực nghiệm với cùng cấu hình huấn luyện |
| Tanh | Đầu ra trong `[-1,1]` | Có thể bão hòa ở biên, làm gradient nhỏ |
| Sigmoid | Ánh xạ về `[0,1]` | Hữu ích cho đầu ra xác suất nhị phân; ít dùng làm kích hoạt ẩn của MLP sâu vì dễ bão hòa |

Đối với **đầu ra phân loại đa lớp**, nên trả logit rồi để `CrossEntropyLoss` xử lý. Với **đa nhãn/nhị phân một logit**, thường dùng `BCEWithLogitsLoss`. Với **hồi quy**, đầu ra tuyến tính và loss MAE/MSE/Huber có thể phù hợp; không dùng `softmax` để ép mọi số thực thành phân phối lớp.

### 5.2. Khởi tạo trọng số

Tín hiệu đi qua nhiều tầng có thể thay đổi phương sai; khởi tạo không phù hợp góp phần gây gradient mất dần hoặc bùng nổ. Khởi tạo kiểu **Kaiming/He** thường kết hợp với ReLU và các biến thể gần đó; **Xavier/Glorot** thường được cân nhắc với Tanh hoặc các tầng có đặc tính tương tự. PyTorch `nn.Linear` có khởi tạo mặc định sử dụng được cho baseline; chỉ nên thay đổi có chủ đích và đánh giá ảnh hưởng của nó.

Nếu tự khởi tạo, cần quan sát phân phối activation/gradient, loss các epoch đầu và tỷ lệ nơ-ron ReLU bị bất hoạt. Dùng seed cố định hỗ trợ tái lập, nhưng so sánh kết quả cần lặp nhiều seed khi chi phí cho phép.

### 5.3. Chuẩn hóa tầng và kết nối tắt

- **BatchNorm:** dùng thống kê minibatch khi huấn luyện; hành vi có thể nhạy với batch quá nhỏ hoặc phân phối batch không ổn định. Khi đánh giá, cần gọi `model.eval()` để dùng hành vi inference thích hợp.
- **LayerNorm:** chuẩn hóa theo các chiều đặc trưng của từng mẫu, ít phụ thuộc kích thước batch; đáng thử trong MLP với batch nhỏ hoặc nhánh residual.
- **Residual connection:** với input và output cùng kích thước, tính `h_{\mathrm{out}}=h_{\mathrm{in}}+F(h_{\mathrm{in}})`. Đường cộng trực tiếp giúp truyền tín hiệu/gradient qua nhiều block, có thể làm mạng sâu dễ tối ưu hơn.

Không nên lắp BatchNorm, LayerNorm và residual vào mọi mô hình ngay từ đầu. Mỗi thành phần thay đổi phép tính, tham số, chi phí và trạng thái đánh giá; thêm từng thành phần theo giả thuyết có thể kiểm chứng sẽ dễ biết đâu là nguyên nhân cải thiện.

### 5.4. Regularization để tránh học thuộc

MLP sâu/rộng thường có nhiều tham số; khi dữ liệu huấn luyện ít hoặc nhãn nhiễu, các biện pháp sau đáng cân nhắc:

- **Weight decay:** phạt/điều chỉnh độ lớn trọng số; với AdamW, weight decay được áp dụng theo cách tách khỏi cập nhật gradient thích ứng.
- **Dropout:** ngẫu nhiên bỏ một phần activation trong huấn luyện; khi suy luận qua `model.eval()`, dropout ngừng bỏ ngẫu nhiên.
- **Early stopping:** chọn checkpoint theo metric validation, tránh tiếp tục huấn luyện sau khi kết quả ngoài mẫu không cải thiện.
- **Giảm độ rộng/độ sâu:** trực tiếp giảm khả năng chứa nhiễu, chi phí và đôi khi cải thiện khái quát hóa.
- **Tăng dữ liệu có kiểm soát:** thu thập thêm mẫu đa dạng hoặc augmentation phù hợp với loại dữ liệu, đảm bảo chia nguồn trước khi tạo bản biến đổi.

Dropout quá lớn có thể khiến mô hình thiếu khớp; weight decay quá mạnh cũng làm tăng lỗi cả train lẫn validation. Cần so sánh bằng dữ liệu, không có một tỷ lệ dropout hay learning rate đúng cho mọi kiến trúc.

## 6. Ví dụ PyTorch: viết MLP với độ sâu và độ rộng tùy chọn

Lớp sau tạo MLP có `depth` tầng ẩn, mỗi tầng gồm `Linear → ReLU → Dropout`. Tầng ra xuất logit cho bài toán phân loại nhiều lớp. Khi `depth=0`, mô hình trở thành một tầng tuyến tính:

```python
import torch
from torch import nn

class MLP(nn.Module):
    def __init__(
        self,
        input_dim: int,
        num_classes: int,
        depth: int,
        width: int,
        dropout: float = 0.0,
    ):
        super().__init__()
        if input_dim <= 0 or num_classes <= 0:
            raise ValueError("input_dim và num_classes phải dương")
        if depth < 0 or (depth > 0 and width <= 0):
            raise ValueError("depth >= 0 và width > 0 nếu có tầng ẩn")
        if not 0.0 <= dropout < 1.0:
            raise ValueError("dropout phải nằm trong [0, 1)")

        layers = []
        last_dim = input_dim
        for _ in range(depth):
            layers.append(nn.Linear(last_dim, width))
            layers.append(nn.ReLU())
            if dropout > 0.0:
                layers.append(nn.Dropout(dropout))
            last_dim = width

        layers.append(nn.Linear(last_dim, num_classes))
        self.network = nn.Sequential(*layers)

    def forward(self, x):
        return self.network(x)

def count_parameters(model):
    return sum(p.numel() for p in model.parameters()
               if p.requires_grad)

x = torch.randn(8, 20)  # Batch gồm 8 mẫu, mỗi mẫu có 20 đặc trưng.

for depth, width in [(0, 32), (1, 32), (2, 32),
                     (4, 32), (2, 128)]:
    model = MLP(
        input_dim=20,
        num_classes=2,
        depth=depth,
        width=width,
    )
    logits = model(x)
    print(depth, width, count_parameters(model), tuple(logits.shape))
```

Số tham số dự kiến theo thứ tự trên: **42, 738, 1.794, 3.906, 19.458**. Shape đầu ra của tất cả các mô hình là `(8,2)`; chỉ **năng lực mô hình và chi phí bên trong** thay đổi.

Trong ví dụ trên, tên `width` ở cấu hình `depth=0` không ảnh hưởng mạng vì không có tầng ẩn. Khi viết chương trình tìm kiếm siêu tham số, nên loại các cấu hình trùng nhau để tránh đánh giá lặp vô ích.

### 6.1. Khi đầu vào chưa phải vector

MLP nhận tensor có chiều cuối bằng `input_dim`. Nếu đầu vào có cấu trúc thời gian, không gian hoặc quan hệ, cần cân nhắc cách tạo vector phù hợp:

| Dữ liệu | Cách dùng MLP | Giới hạn cần nhớ |
|---|---|---|
| Bảng số liệu | Trực tiếp dùng vector sau chuẩn hóa | Học tương tác đặc trưng; không chắc tốt hơn cây tăng cường gradient |
| Ảnh | MLP trên ảnh flatten hoặc embedding CNN/ViT | Flatten ảnh lớn gây bùng nổ tham số và không tận dụng cục bộ không gian |
| Âm thanh | MLP trên embedding audio encoder hoặc thống kê đặc trưng | Pooling có thể mất thứ tự thời gian nếu nhiệm vụ cần định vị sự kiện |
| Văn bản | MLP head trên embedding văn bản hoặc token | MLP độc lập không tự thay thế cơ chế mô hình hóa quan hệ giữa token |
| Chuỗi thời gian | MLP trên cửa sổ lịch sử đã định nghĩa hoặc embedding chuỗi | Cần chống rò rỉ dữ liệu tương lai; số chiều tăng theo lookback |
| Đồ thị | MLP trên node/graph embedding từ GNN hoặc feature thủ công | MLP trên từng node không tự học cấu trúc cạnh nếu không được cung cấp |

Ví dụ ảnh RGB `224\times224` có `150.528` số đầu vào khi flatten. Chỉ một tầng từ số đầu vào này sang 512 nơ-ron đã có:

$$
150\,528\times512+512=77\,070\,848
$$

tham số. Vì vậy, CNN/ViT làm encoder rồi thêm head MLP nhỏ thường hợp lý hơn so với MLP dense trực tiếp trên pixel, tùy dữ liệu và mục tiêu.

## 7. Ví dụ thí nghiệm đầy đủ: chọn độ sâu/độ rộng bằng validation

Thí nghiệm sau tạo **dữ liệu phân loại nhị phân tổng hợp** với 20 đặc trưng; nhãn có quan hệ phi tuyến, nên một mô hình tuyến tính có thể bỏ sót một phần tín hiệu. Dữ liệu được tách **train/validation/test** trước khi chuẩn hóa. Chỉ thống kê train được dùng để biến đổi các tập còn lại.

Trong ví dụ, ta thử một số độ sâu/độ rộng với cùng ngân sách epoch, optimizer và tiêu chí dừng. Cấu hình được chọn theo **validation loss**; test chỉ được chấm **một lần sau khi đã chốt** cấu hình. Kết quả chính xác tùy seed, phiên bản thư viện và phần cứng; đây là mã minh họa quy trình, không cung cấp trước một số accuracy cố định.

```python
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

# Sử dụng định nghĩa class MLP và count_parameters ở mục 6.
data_gen = torch.Generator().manual_seed(2026)
n, d = 2400, 20
x_raw = torch.randn(n, d, generator=data_gen)
noise = 0.3 * torch.randn(n, generator=data_gen)

# Đích tổng hợp phụ thuộc tương tác phi tuyến x0*x1, sin và x3^2.
score = (
    1.3 * x_raw[:, 0] * x_raw[:, 1]
    + 0.7 * torch.sin(2 * x_raw[:, 2])
    - 0.3 * x_raw[:, 3].square()
    + 0.2 * x_raw[:, 4]
    + noise
)
y = (score > 0.0).long()

# Chia theo từng mẫu độc lập trong ví dụ tổng hợp này.
indices = torch.randperm(n, generator=data_gen)
train_idx, val_idx, test_idx = (
    indices[:1600],
    indices[1600:2000],
    indices[2000:],
)

# Fit phép chuẩn hóa chỉ trên TRAIN.
train_mean = x_raw[train_idx].mean(dim=0)
train_std = x_raw[train_idx].std(dim=0, unbiased=False).clamp_min(1e-6)
x = (x_raw - train_mean) / train_std

x_train, y_train = x[train_idx], y[train_idx]
x_val, y_val = x[val_idx], y[val_idx]
x_test, y_test = x[test_idx], y[test_idx]

def train_one_config(depth, width, seed=7):
    torch.manual_seed(seed)
    model = MLP(d, 2, depth=depth, width=width, dropout=0.10)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3, weight_decay=1e-3
    )
    loader = DataLoader(
        TensorDataset(x_train, y_train),
        batch_size=128, shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )

    best_val_loss = float("inf")
    best_state = None
    bad_epochs = 0
    patience = 12

    for epoch in range(100):
        model.train()
        for xb, yb in loader:
            optimizer.zero_grad(set_to_none=True)
            logits = model(xb)
            loss = F.cross_entropy(logits, yb)
            loss.backward()
            optimizer.step()

        # Validation chỉ để chọn epoch và cấu hình.
        model.eval()
        with torch.no_grad():
            val_loss = F.cross_entropy(model(x_val), y_val).item()

        if val_loss < best_val_loss - 1e-4:
            best_val_loss = val_loss
            # Clone để không bị thay đổi ở các epoch tiếp theo.
            best_state = {
                k: v.detach().clone()
                for k, v in model.state_dict().items()
            }
            bad_epochs = 0
        else:
            bad_epochs += 1
            if bad_epochs >= patience:
                break

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        val_accuracy = (
            model(x_val).argmax(dim=1) == y_val
        ).float().mean().item()
    return model, best_val_loss, val_accuracy

configs = [(0, 32), (1, 32), (2, 32), (4, 32), (2, 128)]
results = []

for depth, width in configs:
    model, val_loss, val_accuracy = train_one_config(
        depth, width, seed=7
    )
    results.append({
        "depth": depth,
        "width": width,
        "params": count_parameters(model),
        "val_loss": val_loss,
        "val_accuracy": val_accuracy,
        "model": model,
    })

for row in results:
    print(
        f"depth={row['depth']}, width={row['width']}, "
        f"params={row['params']}, "
        f"val_loss={row['val_loss']:.4f}, "
        f"val_accuracy={row['val_accuracy']:.3f}"
    )

# Chọn bằng validation loss; ưu tiên ít tham số nếu val_loss bằng nhau.
selected = min(
    results,
    key=lambda row: (row["val_loss"], row["params"]),
)
selected_model = selected["model"]

# Chỉ sử dụng TEST sau khi kiến trúc và checkpoint đã được chốt.
with torch.no_grad():
    test_accuracy = (
        selected_model(x_test).argmax(dim=1) == y_test
    ).float().mean().item()

print("Selected depth/width:", selected["depth"], selected["width"])
print(f"Final test accuracy: {test_accuracy:.3f}")
```

Thí nghiệm này dùng **một seed huấn luyện** để giữ mã gọn. Khi báo cáo nghiên cứu hoặc so sánh hai kiến trúc nghiêm túc, cần lặp những seed được định trước, ghi trung bình/độ lệch chuẩn và đánh giá thêm độ bất định phù hợp; tránh chỉ chọn seed có điểm cao nhất. Mẫu tổng hợp được tạo độc lập theo hàng nên chia ngẫu nhiên chấp nhận được ở đây. Với dữ liệu thật có nhiều ảnh cùng người, đoạn âm cùng người nói, các cửa sổ thời gian chồng lấn hoặc các nút cùng đồ thị, phải chia theo **nhóm/thời gian** tương ứng.

### 7.1. Đọc kết quả để biết nên tăng depth hay width

Quan sát cả **train loss**, **validation loss** và metric thực sự quan trọng:

| Hiện tượng | Cách giải thích có thể | Bước thử tiếp theo |
|---|---|---|
| Train loss cao và validation loss cao | Mô hình thiếu khả năng biểu diễn, đặc trưng chưa tốt hoặc tối ưu chưa đủ | Thử tăng width/depth, cải thiện đầu vào, kiểm tra learning rate và số epoch |
| Train loss giảm mạnh nhưng validation loss tăng | Có dấu hiệu quá khớp | Early stopping, giảm số tham số, tăng dữ liệu, thêm weight decay/dropout phù hợp |
| Mạng sâu train loss không giảm dù mạng nông giảm | Có thể có khó khăn tối ưu hoặc gradient | Kiểm tra khởi tạo, learning rate, normalization, residual |
| Hai kiến trúc đạt validation tương tự nhau | Độ phức tạp tăng có thể chưa mang lại lợi ích | Ưu tiên mô hình ít chi phí hơn, rồi lặp seed để kiểm tra |
| Validation tốt nhưng test ở miền mới thấp | Split hoặc phân phối validation không đại diện triển khai | Xem lại thiết kế tập đánh giá theo miền/nhóm/thời gian |

Năng lực biểu diễn và khả năng tối ưu có liên quan nhưng không giống nhau. Khi mạng sâu học kém mạng nông, không thể ngay lập tức suy ra “mạng sâu có năng lực biểu diễn kém hơn”; có thể optimizer, khởi tạo, kiến trúc residual hoặc ngân sách huấn luyện chưa phù hợp.

## 8. Residual MLP khi cần thử độ sâu lớn

Khi tăng số tầng ẩn đáng kể, có thể thử các **block residual** có cùng chiều rộng:

$$
h_{\text{next}} = h + F_{\theta}(h).
$$

Một ví dụ dùng **pre-normalization**:

```python
import torch
from torch import nn

class ResidualMLPBlock(nn.Module):
    def __init__(self, width, dropout=0.1):
        super().__init__()
        self.norm = nn.LayerNorm(width)
        self.branch = nn.Sequential(
            nn.Linear(width, width),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(width, width),
        )

    def forward(self, x):
        return x + self.branch(self.norm(x))

class ResidualMLP(nn.Module):
    def __init__(self, input_dim, width, blocks, output_dim):
        super().__init__()
        self.project = nn.Linear(input_dim, width)
        self.blocks = nn.Sequential(
            *(ResidualMLPBlock(width) for _ in range(blocks))
        )
        self.head = nn.Linear(width, output_dim)

    def forward(self, x):
        x = self.project(x)
        x = self.blocks(x)
        return self.head(x)

model = ResidualMLP(input_dim=20, width=64, blocks=4, output_dim=2)
print(model(torch.randn(5, 20)).shape)  # torch.Size([5, 2])
```

Mỗi block giữ shape `[B,64]` để phép cộng `x + branch(x)` hợp lệ. Nếu chiều đầu vào và đầu ra khác nhau, cần một phép chiếu phù hợp ở nhánh tắt hoặc thay đổi thiết kế. Cấu hình residual tăng số phép tính và có thể tăng số tham số; khi so sánh, phải báo cả số block lẫn tổng số tầng `Linear`.

Residual không tự động khắc phục mọi vấn đề. Việc chèn LayerNorm, dropout hoặc GELU cũng tạo thay đổi độc lập. Muốn biết cải thiện do **độ sâu** hay **residual**, cần thí nghiệm loại bỏ từng thành phần (*ablation*) trong điều kiện đánh giá tương đồng.

## 9. Thiết kế thí nghiệm so sánh công bằng

Muốn kết luận “tăng độ sâu tốt hơn tăng độ rộng” cần xác định **đang giữ cố định ngân sách nào**. Có ba dạng so sánh:

1. **Giữ cùng width, thay độ sâu** để đo ảnh hưởng khi thêm tầng. Số tham số và chi phí sẽ tăng theo depth, nên không thể quy mọi cải thiện riêng cho “hiệu quả dùng tham số”.
2. **Giữ cùng depth, thay width** để đo ảnh hưởng khi nới rộng biểu diễn. Số tham số tăng phi tuyến theo width ở các tầng ẩn–ẩn.
3. **So ở mức tham số, FLOPs hoặc latency gần nhau** để khảo sát hiệu quả tương đối của những cách phân bổ ngân sách khác nhau. Cần đo thực tế thay vì giả định có số tham số bằng nhau thì tốc độ bằng nhau.

Để làm được điều đó:

- **Chốt trước dữ liệu** và quy tắc chia train/validation/test; không dùng test để chọn cấu hình. Tất cả kiến trúc dùng cùng cách tiền xử lý, và phép chuẩn hóa phải fit trên train.
- **Đặt baseline** gồm mô hình tuyến tính và một MLP nông; đưa thêm các cấu hình depth/width có chủ đích.
- **Giữ tương đồng ngân sách huấn luyện:** cùng tiêu chí dừng, tập validation và phép đo; đồng thời báo số epoch thực chạy, thời gian và tổng bước cập nhật. Equal epochs và equal wall-clock là hai ràng buộc khác nhau.
- **Tối ưu siêu tham số công bằng:** các kiến trúc có thể cần learning rate/weight decay khác nhau; nếu cho phép tuning, phân bổ ngân sách tìm kiếm hợp lý và công bố quy trình.
- **Lặp seed** khi cần phân biệt lợi ích nhất quán với dao động ngẫu nhiên. Ghép seed hoặc cùng split giúp so sánh dễ hơn, nhưng không thay thế việc kiểm tra dữ liệu đánh giá.
- **Báo nhiều trục hiệu quả:** metric (accuracy, macro-F1, MAE...), số tham số, latency ở batch đích, bộ nhớ và mức biến thiên qua seed.

Ví dụ, một mô hình có thêm 0,2 điểm phần trăm macro-F1 nhưng chiếm gấp bốn bộ nhớ và trễ gấp ba khi suy luận có thể không phù hợp sản phẩm. Nếu yêu cầu phục vụ trên thiết bị biên, chọn kiến trúc phải dựa trên **đường đánh đổi chất lượng–chi phí** chứ không chỉ điểm validation cao nhất.

### 9.1. Ma trận thí nghiệm gợi ý

Với đầu vào vector 20 chiều, bài toán phân loại hai lớp và cùng pipeline:

| Mã thử | Hidden layers | Hidden width | Mục tiêu |
|---|---:|---:|---|
| A0 | 0 | — | Kiểm tra khả năng baseline tuyến tính |
| A1 | 1 | 32 | MLP nông, ít tham số |
| A2 | 2 | 32 | Tăng depth khi giữ width |
| A3 | 4 | 32 | Kiểm tra tối ưu khi sâu hơn |
| A4 | 2 | 128 | Tăng width khi giữ depth |
| A5 | 4 block residual | 64 | Kiểm tra residual và biểu diễn sâu |

Thử nghiệm A5 dùng **block** residual, mỗi block trong ví dụ có hai tầng `Linear` ở nhánh chính, nên **không được coi là cùng độ sâu với A3** chỉ vì cùng số 4. Phải ghi rõ tổng tầng, tham số và cấu trúc để tránh so sánh nhầm.

## 10. Những sai lầm thường gặp

| Lỗi | Vì sao không ổn | Cách khắc phục |
|---|---|---|
| Cứ tăng tầng đến khi validation tốt hơn | Có thể dần chọn theo nhiễu của validation | Giới hạn không gian tìm kiếm, lặp seed, giữ test độc lập |
| So MLP rộng với MLP sâu mà chỉ ghi số lớp | Bỏ qua số tham số và chi phí thực | Ghi cấu trúc đầy đủ, số tham số, FLOPs và latency |
| Chồng nhiều `Linear` mà không có activation | Phần mạng vẫn tương đương biến đổi affine | Bố trí phi tuyến ở các tầng ẩn thích hợp |
| Thêm `softmax` trước `CrossEntropyLoss` | Loss mong đợi logit, dễ làm gradient sai ý đồ | Truyền logit trực tiếp vào loss |
| Flatten ảnh lớn rồi tăng width vô hạn | Kích thước ma trận đầu vào khổng lồ | Dùng CNN/ViT hoặc encoder thích hợp trước head MLP |
| Dùng `Dropout` nhưng quên `model.eval()` | Suy luận vẫn có dropout ngẫu nhiên | Chuyển model sang eval khi đo validation/test |
| Chuẩn hóa toàn bộ dữ liệu trước khi chia | Thống kê validation/test lọt vào train | Fit transform trên train và áp dụng lại cho các tập khác |
| Kết luận mạng sâu yếu chỉ từ một seed | Kết quả nhạy với optimizer, seed và huấn luyện | So nhiều seed, đường loss và tiêu chí dừng hợp lý |
| Chỉ xem train accuracy | Không biết mô hình có khái quát hóa hay không | Theo dõi validation và đánh giá cuối bằng test |
| Dùng số tham số làm đại diện duy nhất cho tốc độ | Phần cứng và khả năng song song hóa khác nhau | Benchmark trên thiết bị, batch size và kiểu số triển khai |

## 11. Bài tập tự kiểm tra

Trước khi mở gợi ý, hãy ghi **công thức, giả định và cách kiểm tra bằng dữ liệu**.

1. MLP có đầu vào 10 chiều, tầng ẩn 16 và 8 nơ-ron, đầu ra 3 logit: tính tổng số tham số của các tầng `Linear` có bias.
2. Với `d=20`, `C=2`, width 32: so số tham số giữa mạng có 1 và 3 tầng ẩn. Tại sao số tham số tăng theo depth?
3. Nếu bỏ ReLU giữa hai tầng `Linear`, một MLP 20→64→32→2 có thể trở thành tương đương phép biến đổi loại nào?
4. Một mạng sâu có train loss cao hơn mạng nông, còn validation đều kém. Có thể khẳng định độ sâu quá lớn là nguyên nhân không? Cần kiểm tra gì?
5. Hai mô hình có số tham số gần nhau nhưng một mô hình sâu nhiều tầng nhỏ, mô hình còn lại nông với ít tầng rộng. Có thể kết luận mô hình nào suy luận nhanh hơn chỉ từ số tham số không?
6. Một MLP nhận embedding văn bản 768 chiều, head `768→256→3`. Tính số tham số của head và nêu tại sao nên thử baseline `768→3`.
7. Trong ví dụ thí nghiệm, vì sao chọn cấu hình trên validation loss rồi mới báo test accuracy? Điều gì xảy ra nếu nhìn test sau mỗi lần thử một depth mới?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `(10+1)\times16+(16+1)\times8+(8+1)\times3=176+136+27=339` tham số.
2. Một tầng ẩn: `(20+1)\times32+(32+1)\times2=738`. Ba tầng ẩn: `672+2\times1056+66=2850`. Mỗi tầng ẩn bổ sung `(32+1)\times32=1056` tham số.
3. Vẫn là **một phép biến đổi affine** nếu tất cả tầng chỉ là tuyến tính và bias, dù có nhiều ma trận liên tiếp.
4. **Chưa thể khẳng định.** Cần xem loss theo epoch, learning rate, khởi tạo, gradient, normalization, số bước cập nhật, điều kiện dữ liệu và độ ổn định qua seed. Mạng sâu có thể khó tối ưu dù năng lực biểu diễn cao.
5. **Không.** Phải đo latency thật: số tầng tính nối tiếp, batch size, cách dùng GPU/CPU, phép toán và overhead đều ảnh hưởng.
6. `(768+1)\times256+(256+1)\times3=196\,864+771=197\,635` tham số. Head tuyến tính chỉ có `(768+1)\times3=2307` tham số; nếu embedding đã phân tách tốt ba lớp, baseline đơn giản có thể gần bằng mô hình phức tạp.
7. Validation dùng để chọn cấu hình/checkpoint; test đo hiệu quả sau khi quyết định đã chốt. Nhìn test liên tục biến nó thành công cụ chọn mô hình, làm kết quả cuối có thể lạc quan do chọn lọc.

</details>

**Ghi nhớ:** Thiết kế MLP theo độ sâu và độ rộng là lựa chọn **cấu trúc biểu diễn và ngân sách tính toán**. Hãy bắt đầu từ baseline nhỏ, tính số tham số, quan sát train/validation, rồi thử tăng depth hoặc width theo một giả thuyết cụ thể. Chọn mô hình đáp ứng chất lượng và chi phí triển khai bằng kết quả thực nghiệm có thể tái lập.
