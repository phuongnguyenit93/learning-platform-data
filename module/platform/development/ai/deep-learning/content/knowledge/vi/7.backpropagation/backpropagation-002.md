# Áp dụng quy tắc dây chuyền theo đồ thị tính toán

**Lan truyền ngược** (*backpropagation*) là cách áp dụng quy tắc dây chuyền có tổ chức trên **đồ thị tính toán** để thu được gradient của hàm mất mát theo tất cả tham số cần học. Thay vì khai triển một biểu thức dài rồi tự lấy đạo hàm từ đầu, ta phân tách phép tính thành những nút nhỏ, lưu thông tin cần thiết khi tính xuôi, sau đó truyền các đạo hàm từ đầu ra về đầu vào.

Bài học thuộc chương **Lan truyền ngược** của mô-đun **AI_DEEP_LEARNING**. Hiểu đúng cơ chế này giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời giải thích vì sao kiến trúc, cách học biểu diễn và phương pháp tối ưu có thể tạo ra kết quả thực nghiệm khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển một biểu thức toán học thành đồ thị tính toán có hướng, nhận diện biến đầu vào, tham số, nút trung gian và loss.
2. Phân biệt **giá trị tính xuôi** với **gradient truyền ngược**; xác định đạo hàm cục bộ ở từng nút.
3. Áp dụng quy tắc dây chuyền cho một đường đi và **cộng gradient từ nhiều đường đi** khi biến được tái sử dụng.
4. Giải thích lan truyền ngược như phép nhân **vector–Jacobian product (VJP)** trong mô hình tensor.
5. Tự suy ra gradient cho tầng tuyến tính, hàm kích hoạt và một mạng hai tầng.
6. Đối chiếu kết quả tính tay với `torch.autograd` mà không nhầm việc kiểm tra đạo hàm với việc đánh giá chất lượng mô hình.
7. Nhận diện các nguyên nhân gây sai gradient hoặc gradient rất nhỏ/rất lớn khi đi qua đồ thị sâu.

## 2. Đồ thị tính toán là gì?

**Đồ thị tính toán** biểu diễn phép tính bằng các **nút** và **cạnh**:

- **Nút đầu vào:** dữ liệu \(x\), nhãn \(y\) hoặc các tham số \(w,b\).
- **Nút phép toán:** nhân, cộng, nhân ma trận, ReLU, chuẩn hóa, loss,...
- **Nút trung gian:** kết quả tạm \(u,v,h\) do các phép toán tạo ra.
- **Cạnh:** quan hệ phụ thuộc: để tính một nút, phải biết kết quả ở các nút cha của nó.

Trong một lần tính xuôi thông thường, đồ thị là **đồ thị có hướng không chu trình** (*directed acyclic graph*, DAG). Một tensor có thể được nhiều phép toán phía sau sử dụng; vì thế DAG có thể **phân nhánh và nhập nhánh**, không chỉ là chuỗi tuyến tính.

Ví dụ:

\[
u=wx,\qquad v=u+b,\qquad r=v-y,\qquad \mathcal L=\tfrac12r^2.
\]

Có thể hình dung:

```text
x ─────┐
       ▼
      (×) ◄──── w
       │
       u
       │
      (+) ◄──── b
       │
       v ──────┐
               ▼
             (−) ◄──── y
               │
               r
               │
          (square / 2)
               │
              loss
```

**Tính xuôi (*forward pass*):** đi theo hướng phụ thuộc từ đầu vào đến loss để tính giá trị của mọi nút.

**Tính ngược (*backward pass*):** bắt đầu từ đạo hàm của loss theo chính nó, rồi truyền tác động của loss ngược về những nút đã tạo ra nó.

> Mấu chốt: mỗi nút chỉ cần biết **đạo hàm cục bộ** của phép toán nó thực hiện. Quy tắc dây chuyền ghép các đạo hàm cục bộ thành gradient của toàn bộ hàm.

### 2.1. Hai loại thông tin tại một nút

Xét \(z=f(a,b)\). Ta cần tách biệt:

| Thông tin | Ký hiệu | Được xác định khi nào? |
|---|---|---|
| Giá trị của nút | \(z=f(a,b)\) | Forward |
| Đạo hàm cục bộ | \(\partial z/\partial a,\ \partial z/\partial b\) | Từ quy tắc đạo hàm của \(f\), có thể cần giá trị forward |
| Gradient từ các nút sau | \(\bar z=\partial\mathcal L/\partial z\) | Backward, sau khi các nhánh phụ thuộc đã đóng góp đủ |
| Gradient truyền về các nút trước | \(\bar a,\bar b\) | Backward, bằng đạo hàm cục bộ nhân gradient nhận được |

Với **nút vô hướng** và một đường đi:

\[
\bar a \mathrel{+}=\bar z\,\frac{\partial z}{\partial a},
\qquad
\bar b \mathrel{+}=\bar z\,\frac{\partial z}{\partial b}.
\]

Ký hiệu \(\mathrel{+}=\) là điểm rất quan trọng: một biến có thể nhận đóng góp từ **nhiều nhánh phía sau**, nên cần **cộng dồn**, không ghi đè kết quả cũ.

## 3. Quy tắc dây chuyền trên một đường đi

Giả sử:

\[
u=f(x),\qquad v=g(u),\qquad \mathcal L=h(v).
\]

Khi các hàm khả vi tại các điểm đang xét:

\[
\frac{d\mathcal L}{dx}
=
\frac{d\mathcal L}{dv}
\cdot
\frac{dv}{du}
\cdot
\frac{du}{dx}.
\]

Trong backward, tính theo trình tự ngược:

1. Khởi tạo \(\bar{\mathcal L}=\partial\mathcal L/\partial\mathcal L=1\).
2. Truyền từ \(\mathcal L\) đến \(v\): \(\bar v=\partial\mathcal L/\partial v\).
3. Truyền từ \(v\) đến \(u\): \(\bar u=\bar v\,\partial v/\partial u\).
4. Truyền từ \(u\) đến \(x\): \(\bar x=\bar u\,\partial u/\partial x\).

Ví dụ với \(u=3x\), \(v=u+2\), \(\mathcal L=v^2\), khi \(x=1\):

\[
u=3,\quad v=5,\quad \mathcal L=25.
\]

Các đạo hàm cục bộ:

\[
\frac{d\mathcal L}{dv}=2v=10,\quad
\frac{dv}{du}=1,\quad
\frac{du}{dx}=3.
\]

Do đó:

\[
\frac{d\mathcal L}{dx}=10\times1\times3=30.
\]

Thứ tự truyền từ loss về đầu vào giúp ta chỉ cần xử lý từng phép toán, dù đồ thị lớn đến đâu.

## 4. Ví dụ quan trọng: một biến xuất hiện trên hai đường đi

Trong mạng nơ-ron, một tensor có thể được sử dụng nhiều lần: một đặc trưng đầu vào tham gia nhiều nhánh, một trọng số được chia sẻ ở nhiều thời điểm, hoặc một nhánh skip connection cộng trở lại nhánh chính. Khi ấy, **gradient toàn phần là tổng các đóng góp của mọi đường đi**.

Xét:

\[
\begin{aligned}
u&=ax,\\
v&=u+b,\\
s&=x^2,\\
z&=vs,\\
\mathcal L&=\tfrac12(z-t)^2.
\end{aligned}
\]

Lấy \(x=2,\ a=3,\ b=-1,\ t=10\).

### 4.1. Vẽ đồ thị phân nhánh

```text
                   a
                   │
                   ▼
          x ──────(×)──────────► u
          │                       │
          │                       ▼
          │                      (+) ◄── b
          │                       │
          │                       v
          │                       │
          ▼                       │
       square                     │
          │                       │
          s ─────────► (×) ◄─────┘
                       │
                       z
                       │
                    (z - t)
                       │
                      r
                       │
                     ½r²
                       │
                      loss
```

Ở đây \(x\) có **hai đường ảnh hưởng đến loss**:

- Đường \(x\to u\to v\to z\to\mathcal L\).
- Đường \(x\to s\to z\to\mathcal L\).

Nếu chỉ tính một đường, gradient theo \(x\) sẽ sai.

### 4.2. Tính xuôi từng nút

| Nút | Phép tính | Giá trị |
|---|---|---:|
| \(u\) | \(ax=3\times2\) | \(6\) |
| \(v\) | \(u+b=6-1\) | \(5\) |
| \(s\) | \(x^2=2^2\) | \(4\) |
| \(z\) | \(vs=5\times4\) | \(20\) |
| \(r\) | \(z-t=20-10\) | \(10\) |
| \(\mathcal L\) | \(\tfrac12r^2\) | \(50\) |

### 4.3. Lan truyền ngược qua từng nút

Bắt đầu từ loss:

\[
\bar{\mathcal L}=1,\qquad
\bar z=\frac{\partial\mathcal L}{\partial z}=z-t=10.
\]

Nút nhân \(z=vs\) truyền gradient đến **cả hai** đầu vào:

\[
\bar v=\bar z\cdot s=10\times4=40,
\]

\[
\bar s=\bar z\cdot v=10\times5=50.
\]

Nút cộng \(v=u+b\) cho:

\[
\bar u=\bar v\times1=40,\qquad
\bar b=\bar v\times1=40.
\]

Nút nhân \(u=ax\) cho:

\[
\bar a=\bar u\cdot x=40\times2=80,\qquad
\bar x_{\text{qua }u}=\bar u\cdot a=40\times3=120.
\]

Nút bình phương \(s=x^2\) cho:

\[
\bar x_{\text{qua }s}=\bar s\cdot2x=50\times4=200.
\]

**Cộng hai đường tới \(x\):**

\[
\boxed{\frac{\partial\mathcal L}{\partial x}=120+200=320}.
\]

Các gradient cuối cùng:

| Biến | Gradient |
|---|---:|
| \(a\) | \(80\) |
| \(b\) | \(40\) |
| \(x\) | \(320\) |

Có thể kiểm tra độc lập bằng cách khai triển:

\[
z=(ax+b)x^2,
\]

\[
\frac{\partial z}{\partial x}
=ax^2+2x(ax+b)
=3\cdot4+4\cdot5=32,
\]

\[
\frac{\partial\mathcal L}{\partial x}
=(z-t)\frac{\partial z}{\partial x}
=10\cdot32=320.
\]

Kết quả trùng nhau chứng minh phép cộng gradient theo hai nhánh được thực hiện đúng tại điểm đã chọn.

### 4.4. Kiểm tra bằng PyTorch

```python
import torch

dtype = torch.float64
x = torch.tensor(2.0, dtype=dtype, requires_grad=True)
a = torch.tensor(3.0, dtype=dtype, requires_grad=True)
b = torch.tensor(-1.0, dtype=dtype, requires_grad=True)
target = torch.tensor(10.0, dtype=dtype)

u = a * x
v = u + b
s = x.square()
z = v * s
loss = 0.5 * (z - target).square()

# Tensor trung gian không tự lưu .grad; giữ lại để quan sát.
for node in (u, v, s, z):
    node.retain_grad()

loss.backward()

print("forward:", {
    "u": u.item(), "v": v.item(),
    "s": s.item(), "z": z.item(), "loss": loss.item(),
})
print("dL/dz:", z.grad.item())  # 10
print("dL/dv:", v.grad.item())  # 40
print("dL/ds:", s.grad.item())  # 50
print("dL/du:", u.grad.item())  # 40
print("dL/da:", a.grad.item())  # 80
print("dL/db:", b.grad.item())  # 40
print("dL/dx:", x.grad.item())  # 320 = 120 + 200

assert torch.allclose(
    torch.stack([a.grad, b.grad, x.grad]),
    torch.tensor([80.0, 40.0, 320.0], dtype=dtype),
)
```

**Vì sao có thể cần gradient theo đầu vào?** Trong huấn luyện thông thường, đầu vào không nhất thiết có `requires_grad=True`. Nhưng đạo hàm theo \(x\) rất hữu ích cho saliency map trên ảnh, phân tích sensitivity của chuỗi thời gian, tối ưu đầu vào hoặc kiểm tra các nhánh của mô hình. Để cập nhật trọng số, ta quan tâm chủ yếu đến gradient theo **tham số học được**.

## 5. Những quy tắc cục bộ được sử dụng nhiều nhất

Với các biến vô hướng và gradient đi từ \(\mathcal L\), bảng sau dùng ký hiệu \(\bar z=\partial\mathcal L/\partial z\).

| Nút forward | Gradient truyền tới đầu vào |
|---|---|
| \(z=u+v\) | \(\bar u\mathrel{+}=\bar z,\ \bar v\mathrel{+}=\bar z\) |
| \(z=u-v\) | \(\bar u\mathrel{+}=\bar z,\ \bar v\mathrel{+}=-\bar z\) |
| \(z=uv\) | \(\bar u\mathrel{+}=\bar z\,v,\ \bar v\mathrel{+}=\bar z\,u\) |
| \(z=u/v\), \(v\neq0\) | \(\bar u\mathrel{+}=\bar z/v,\ \bar v\mathrel{+}=-\bar z\,u/v^2\) |
| \(z=u^2\) | \(\bar u\mathrel{+}=2u\,\bar z\) |
| \(z=e^u\) | \(\bar u\mathrel{+}=e^u\bar z=z\bar z\) |
| \(z=\log u\), \(u>0\) | \(\bar u\mathrel{+}=\bar z/u\) |
| \(z=\sigma(u)\) (sigmoid) | \(\bar u\mathrel{+}=\bar z\,\sigma(u)(1-\sigma(u))\) |
| \(z=\tanh u\) | \(\bar u\mathrel{+}=\bar z(1-\tanh^2u)\) |
| \(z=\max(0,u)\) (ReLU) | \(\bar u\mathrel{+}=\bar z\,\mathbf1_{u>0}\) với \(u\neq0\) |

Tại \(u=0\), ReLU **không khả vi theo nghĩa cổ điển**. Nhiều framework chọn một **subgradient**; PyTorch thường chọn giá trị 0 tại đúng điểm gãy. Do đó, cần hiểu chính sách của phép toán khi kiểm tra gradient ở điểm không trơn.

Đối với một biến được dùng hai lần trong **chính một phép toán**, quy tắc cộng vẫn đúng. Ví dụ \(z=u\cdot u\) tạo hai đóng góp bằng \(u\bar z\), tổng là \(2u\bar z\). Nếu chỉ giữ một đóng góp, đạo hàm sẽ thiếu một nửa.

### 5.1. Phép tổng và trung bình

Với \(z=\sum_{i=1}^{N}x_i\):

\[
\frac{\partial\mathcal L}{\partial x_i}=\bar z.
\]

Với \(z=\frac1N\sum_{i=1}^{N}x_i\):

\[
\frac{\partial\mathcal L}{\partial x_i}=\frac{\bar z}{N}.
\]

Khi triển khai loss cho batch, thiếu hệ số \(1/N\) gây ra gradient khác độ lớn dự tính. Phải xác định rõ loss dùng `sum()`, `mean()` hay reduction có trọng số; chúng có thể tương đương về nghiệm tối ưu trong vài tình huống nhưng **không** tương đương về kích thước bước gradient ở cùng learning rate.

## 6. Từ vô hướng sang tensor: Jacobian và VJP

Mạng nơ-ron thực tế xử lý véc-tơ/ma trận. Xét hàm \(f:\mathbb R^n\to\mathbb R^m\) với \(\mathbf y=f(\mathbf x)\). **Jacobian** là ma trận:

\[
J_f(\mathbf x)_{ij}
=
\frac{\partial y_i}{\partial x_j},
\qquad
J_f\in\mathbb R^{m\times n}.
\]

Nếu loss \(\mathcal L\) là vô hướng và \(\mathbf y\) là nút trung gian, quy tắc dây chuyền cho:

\[
\boxed{
\nabla_{\mathbf x}\mathcal L
=
J_f(\mathbf x)^\top\nabla_{\mathbf y}\mathcal L
}.
\]

Đây là **vector–Jacobian product (VJP)** dưới quy ước gradient là véc-tơ cột. Trong thực tế, reverse-mode autograd thường tính **tích** đó trực tiếp theo từng phép toán, không cần tạo toàn bộ ma trận Jacobian.

Với một chuỗi biến đổi \(\mathbf h_1=f_1(\mathbf x)\), \(\mathbf h_2=f_2(\mathbf h_1)\), \(\mathcal L=g(\mathbf h_2)\):

\[
\nabla_{\mathbf x}\mathcal L
=
J_{f_1}(\mathbf x)^\top
J_{f_2}(\mathbf h_1)^\top
\nabla_{\mathbf h_2}\mathcal L.
\]

**Lợi ích của reverse-mode:** khi có nhiều tham số đầu vào nhưng chỉ một loss vô hướng, một lần backward giúp tính gradient theo nhiều tham số hiệu quả hơn nhiều so với việc lấy đạo hàm riêng bằng sai phân hữu hạn cho từng phần tử.

### 6.1. Nút tuyến tính và broadcasting

Với batch \(X\in\mathbb R^{N\times D}\), trọng số \(W\in\mathbb R^{D\times H}\), bias \(b\in\mathbb R^{H}\):

\[
Z=XW+\mathbf1 b^\top,\qquad Z\in\mathbb R^{N\times H}.
\]

Giả sử đã biết gradient từ loss tới \(Z\):

\[
G=\frac{\partial\mathcal L}{\partial Z}
\in\mathbb R^{N\times H}.
\]

Dùng quy tắc dây chuyền theo từng phần tử rồi gom lại:

\[
\boxed{
\frac{\partial\mathcal L}{\partial W}=X^\top G
},
\quad
\boxed{
\frac{\partial\mathcal L}{\partial b}=\sum_{i=1}^{N}G_{i,:}
},
\quad
\boxed{
\frac{\partial\mathcal L}{\partial X}=GW^\top
}.
\]

Kiểm tra kích thước:

| Gradient | Shape |
|---|---|
| \(\partial\mathcal L/\partial W\) | \((D,H)\) |
| \(\partial\mathcal L/\partial b\) | \((H,)\) |
| \(\partial\mathcal L/\partial X\) | \((N,D)\) |

Vì bias \(b\) được **broadcast qua \(N\) mẫu**, gradient theo bias phải **cộng qua trục batch**. Nếu loss đã lấy trung bình theo batch, \(G\) đã chứa hệ số trung bình phù hợp: **không chia thêm lần nữa** khi tính \(\partial\mathcal L/\partial b\).

### 6.2. Nút kích hoạt theo phần tử

Với \(A=\phi(Z)\), gradient từ các nút sau là \(G_A=\partial\mathcal L/\partial A\), ta có:

\[
G_Z=G_A\odot\phi'(Z),
\]

trong đó \(\odot\) là nhân theo từng phần tử. Với ReLU và các phần tử \(Z_{ij}\neq0\):

\[
G_Z=G_A\odot\mathbf1_{Z>0}.
\]

Từ đó thấy được điểm quan trọng: **gradient đi qua ReLU phụ thuộc vào những phần tử đang được kích hoạt trong forward**. Dữ liệu đầu vào khác nhau có thể tạo vùng kích hoạt khác nhau và làm gradient đi qua các đường khác nhau trong mạng.

## 7. Áp dụng cho mạng hai tầng có loss MSE

Xét một mạng với batch \(N\) mẫu:

\[
\begin{aligned}
H &= XW_1+\mathbf1 b_1^\top,\\
A &= \operatorname{ReLU}(H),\\
Q &= AW_2+\mathbf1 b_2^\top,\\
\mathcal L&=\frac{1}{2N}\sum_{i=1}^{N}
       \sum_{k=1}^{C}(Q_{ik}-Y_{ik})^2.
\end{aligned}
\]

Các kích thước:

- \(X\): \((N,D)\).
- \(W_1\): \((D,H_d)\), \(b_1\): \((H_d,)\).
- \(H,A\): \((N,H_d)\); \(H_d\) là số đơn vị ẩn, tránh nhầm với tensor \(H\).
- \(W_2\): \((H_d,C)\), \(b_2\): \((C,)\).
- \(Q,Y\): \((N,C)\).
- \(\mathcal L\): một scalar.

### 7.1. Lan truyền ngược qua từng tầng

**Bắt đầu từ loss:**

\[
G_Q=\frac{\partial\mathcal L}{\partial Q}
=\frac{Q-Y}{N}.
\]

Đạo hàm này đúng vì loss có hệ số \(1/(2N)\): đạo hàm bình phương tạo hệ số 2, triệt tiêu \(1/2\). Ta **không** chia thêm theo \(C\) trong định nghĩa loss này.

**Qua tầng ra \(Q=AW_2+b_2\):**

\[
\nabla_{W_2}\mathcal L=A^\top G_Q,
\qquad
\nabla_{b_2}\mathcal L=\sum_{i=1}^{N}(G_Q)_{i,:},
\]

\[
G_A=G_QW_2^\top.
\]

**Qua ReLU \(A=\operatorname{ReLU}(H)\):**

\[
G_H=G_A\odot\mathbf1_{H>0},
\]

với quy ước tại \(H=0\) cần xử lý theo framework.

**Qua tầng đầu \(H=XW_1+b_1\):**

\[
\boxed{
\nabla_{W_1}\mathcal L=X^\top G_H
},
\quad
\boxed{
\nabla_{b_1}\mathcal L=\sum_{i=1}^{N}(G_H)_{i,:}
}.
\]

Nếu cần gradient theo dữ liệu:

\[
\nabla_X\mathcal L=G_HW_1^\top.
\]

Đây là **toàn bộ backpropagation** của mạng hai tầng. Mỗi phép toán tương ứng một nút/tầng; gradient của tầng trước phụ thuộc gradient của tầng sau nhân với đạo hàm cục bộ.

### 7.2. Sơ đồ lần xuôi và lần ngược

```text
FORWARD:
X ── Linear(W1,b1) ──► H ── ReLU ──► A ── Linear(W2,b2) ──► Q
                                                                │
                                                                ▼
                                                        loss(Q, Y)
BACKWARD:
X ◄── GH @ W1ᵀ ◄──── GH ◄─ GA ⊙ 1[H>0] ◄─ GA ◄─ GQ @ W2ᵀ ◄── GQ
        │                  │                        │
        ├─ dW1 = Xᵀ @ GH  ├─ db1 = sum(GH,0)      ├─ dW2 = Aᵀ @ GQ
        │                  │                        └─ db2 = sum(GQ,0)
        ▼                  ▼
       grad W1            grad b1
```

Sơ đồ giúp theo dõi **các đối tượng phải giữ từ forward**: chẳng hạn \(X,A,H,W_1,W_2\) hoặc những thông tin đủ để tính lại đạo hàm cục bộ. Đó là lý do backpropagation thường có chi phí bộ nhớ cho activations và saved tensors.

### 7.3. Đối chiếu công thức bằng PyTorch

Đoạn mã dưới đây tự xây hai tầng và so sánh gradient viết theo công thức với `torch.autograd.grad`. Dùng `float64` để giảm sai lệch do số học dấu phẩy động.

```python
import torch

DTYPE = torch.float64

X = torch.tensor(
    [[1.2, -0.7],
     [0.3,  1.1],
     [-0.9, 0.8]],
    dtype=DTYPE,
)
Y = torch.tensor(
    [[0.5, -0.1],
     [0.0,  0.7],
     [1.0, -0.2]],
    dtype=DTYPE,
)

W1 = torch.tensor(
    [[0.4, -0.8, 0.6],
     [-0.5, 0.9, 0.3]],
    dtype=DTYPE,
    requires_grad=True,
)
b1 = torch.tensor(
    [0.2, -0.1, 0.35],
    dtype=DTYPE,
    requires_grad=True,
)
W2 = torch.tensor(
    [[0.7, -0.3],
     [-0.4, 0.2],
     [0.5,  0.9]],
    dtype=DTYPE,
    requires_grad=True,
)
b2 = torch.tensor(
    [0.1, -0.2],
    dtype=DTYPE,
    requires_grad=True,
)

# ---------- FORWARD ----------
H = X @ W1 + b1
A = torch.relu(H)
Q = A @ W2 + b2
N = X.shape[0]
loss = 0.5 * (Q - Y).square().sum() / N

# ---------- BACKWARD TÍNH TAY THEO CÔNG THỨC ----------
with torch.no_grad():
    GQ = (Q - Y) / N
    grad_W2_manual = A.T @ GQ
    grad_b2_manual = GQ.sum(dim=0)
    GA = GQ @ W2.T
    GH = GA * (H > 0).to(DTYPE)
    grad_W1_manual = X.T @ GH
    grad_b1_manual = GH.sum(dim=0)

# ---------- BACKWARD AUTOGRAD ----------
grads = torch.autograd.grad(loss, (W1, b1, W2, b2))
names = ("W1", "b1", "W2", "b2")
manual_grads = (
    grad_W1_manual,
    grad_b1_manual,
    grad_W2_manual,
    grad_b2_manual,
)

print("Loss:", loss.item())
print("H (pre-activation):")
print(H.detach())
assert torch.all(H.detach() != 0)  # Tránh điểm gãy của ReLU.

for name, autograd_value, manual_value in zip(names, grads, manual_grads):
    error = (autograd_value - manual_value).abs().max().item()
    print(name, "shape:", tuple(autograd_value.shape),
          "max_abs_error:", error)
    assert torch.allclose(
        autograd_value, manual_value,
        atol=1e-12, rtol=1e-10,
    )

print("Các gradient khớp công thức quy tắc dây chuyền.")
```

Ở đây tensor đầu vào và tham số được chọn để các phần tử \(H\) **khác 0**, tránh vấn đề không khả vi của ReLU tại điểm 0. Không cần nạp dữ liệu hay sử dụng GPU cho ví dụ.

**Lưu ý:** đoạn mã minh họa cách suy ra và kiểm tra gradient cục bộ. Nó chưa tạo quy trình train/validation/test hoặc đánh giá khả năng khái quát của mô hình; việc chọn loss phải dựa trên nhiệm vụ thật.

## 8. Quy tắc dây chuyền khi đồ thị có nhiều nhánh

Đồ thị mạng thực tế thường có nhánh song song, phép cộng residual hoặc tham số dùng chung. Quy tắc chung là:

\[
\boxed{
\frac{\partial\mathcal L}{\partial u}
=
\sum_{k:\ u\to z_k}
\frac{\partial\mathcal L}{\partial z_k}
\frac{\partial z_k}{\partial u}
}
\]

với các đầu ra trực tiếp \(z_k\) của nút \(u\) trong trường hợp vô hướng. Ở dạng tensor, thay mỗi phép nhân bằng VJP tương ứng và **cộng các tensor gradient có cùng shape**.

### 8.1. Nhánh residual

Cho:

\[
y=F(x)+x.
\]

Nếu gradient đi vào nút \(y\) là \(g_y=\nabla_y\mathcal L\), thì:

\[
\boxed{
g_x=J_F(x)^\top g_y+g_y
}.
\]

Nhánh đi qua \(F\) đóng góp \(J_F^\top g_y\); nhánh skip trực tiếp đóng góp \(g_y\). Đây là một lý do **residual connection** có thể giúp tín hiệu gradient truyền ngược qua mạng sâu hơn: ngoài đường qua \(F\), còn đường đồng nhất. Tuy vậy, skip connection **không bảo đảm** mọi gradient đều không bị mất hoặc không bị bùng nổ trong mọi tình huống.

### 8.2. Tham số được dùng chung

Cho hai vị trí dùng cùng tham số \(w\):

\[
u_1=wx_1,\quad u_2=wx_2,\quad
\mathcal L=\ell_1(u_1)+\ell_2(u_2).
\]

Gradient theo \(w\) là:

\[
\frac{\partial\mathcal L}{\partial w}
=
\frac{\partial\ell_1}{\partial u_1}x_1
+
\frac{\partial\ell_2}{\partial u_2}x_2.
\]

Sự cộng dồn này xuất hiện trong **CNN** (kernel dùng lại ở nhiều vị trí), **RNN** (trọng số dùng qua nhiều mốc thời gian), **Transformer** (tham số được dùng ở nhiều vị trí token) và **GNN** (hàm biến đổi chia sẻ giữa nhiều nút/cạnh).

### 8.3. Đồ thị động và nhánh điều kiện

Ở framework autograd dạng *define-by-run* như PyTorch, đồ thị được tạo từ **những phép toán thực sự chạy** trong lần forward. Nếu code có điều kiện và một nhánh không được thực thi, loss không có đường phụ thuộc qua nhánh ấy trong lần chạy đó. Tham số không tham gia loss có thể nhận `.grad=None`.

Đừng nhầm **không có gradient vì không có đường phụ thuộc** với **gradient bằng 0 do đạo hàm cục bộ bằng 0**. Hai tình huống khác nhau và có thể cần cách chẩn đoán khác nhau.

## 9. Liên hệ với các hàm mất mát thường gặp

Ở cuối đồ thị, cách định nghĩa loss quyết định gradient khởi đầu của backward.

### 9.1. Bình phương sai số

Với một mẫu và một đầu ra:

\[
\mathcal L=\tfrac12(\hat y-y)^2
\quad\Rightarrow\quad
\frac{\partial\mathcal L}{\partial\hat y}=\hat y-y.
\]

Với loss `mean()` trên tất cả \(N\times C\) phần tử, gradient theo từng dự đoán là:

\[
\frac{2(\hat y_{ik}-y_{ik})}{NC}.
\]

Cần đọc chính xác định nghĩa loss để không làm sai hệ số.

### 9.2. Sigmoid kết hợp binary cross-entropy

Cho một logit \(z\), \(p=\sigma(z)\) và nhãn \(y\in\{0,1\}\):

\[
\mathcal L=-y\log p-(1-y)\log(1-p).
\]

Ở miền xác suất nội \(0<p<1\), quy tắc dây chuyền cho:

\[
\frac{\partial\mathcal L}{\partial z}
=
\frac{\partial\mathcal L}{\partial p}
\frac{\partial p}{\partial z}
=
\left(-\frac{y}{p}+\frac{1-y}{1-p}\right)p(1-p)
=\boxed{p-y}.
\]

Kết quả rút gọn này là lý do gradient theo logit có dạng đơn giản. Khi lập trình PyTorch, dùng `torch.nn.functional.binary_cross_entropy_with_logits` thay vì tự sigmoid rồi lấy log, để có cách tính ổn định số.

### 9.3. Softmax kết hợp categorical cross-entropy

Với \(K\) logit \(z_k\), \(p_k=e^{z_k}/\sum_j e^{z_j}\) và vector nhãn one-hot \(y_k\):

\[
\mathcal L=-\sum_{k=1}^{K}y_k\log p_k.
\]

Dù softmax khiến các xác suất phụ thuộc nhau, áp dụng quy tắc dây chuyền qua Jacobian của softmax rồi rút gọn cho:

\[
\boxed{\frac{\partial\mathcal L}{\partial z_k}=p_k-y_k}.
\]

Đây là gradient theo logit cho **một mẫu**. Nếu loss trung bình theo \(N\) mẫu, đóng góp tương ứng được chia cho \(N\).

Trong thư viện, hàm như `torch.nn.CrossEntropyLoss` nhận logits, thực hiện kết hợp log-softmax và NLL ổn định số. Không đưa softmax hai lần vào pipeline tính loss.

## 10. Vì sao lan truyền ngược hiệu quả và tốn bộ nhớ?

Backpropagation là một ứng dụng của **phân biệt tự động chế độ ngược** (*reverse-mode automatic differentiation*). Nó:

1. Tính xuôi để tạo loss và lưu những giá trị/tensor cần cho backward.
2. Khởi tạo gradient ở loss.
3. Duyệt các phép toán theo **thứ tự tô-pô ngược**, xử lý nút sau trước nút phụ thuộc đầu vào.
4. Áp dụng đạo hàm cục bộ và cộng đóng góp về những biến được chia sẻ.
5. Thu gradient theo tham số mà optimizer sử dụng.

Một đồ thị có rất nhiều tham số nhưng chỉ một loss vô hướng phù hợp với reverse-mode: tính một lần backward thường cho gradient của **tất cả tham số liên quan** mà không phải tính lại toàn bộ forward riêng cho từng tham số. Độ phức tạp chính xác phụ thuộc loại phép toán, hình dạng tensor và cách triển khai kernel; không nên suy luận rằng mọi backward luôn có đúng chi phí bằng forward.

### 10.1. Phải giữ thông tin gì từ forward?

Để lấy đạo hàm của \(z=uv\), backward cần \(u,v\). Với ReLU, cần biết vùng đầu vào nào dương. Với nhân ma trận, cần tensor đầu vào và trọng số (hoặc thông tin có thể khôi phục tương đương).

Vì vậy, lưu các **activation** có thể chiếm lượng lớn RAM/VRAM. Một số kỹ thuật giảm bộ nhớ:

- **Activation checkpointing:** lưu ít activation hơn, tính lại một số forward khi backward; đánh đổi thêm tính toán để giảm bộ nhớ.
- **Micro-batch / gradient accumulation:** giảm kích thước batch đang nằm trong bộ nhớ rồi cộng gradient nhiều lượt; phải chuẩn hóa loss phù hợp.
- **Mixed precision:** dùng dạng số có độ chính xác thấp hơn khi phù hợp, nhưng cần kiểm soát lỗi tràn và thiếu độ chính xác.
- **Không giữ tham chiếu đồ thị không cần thiết:** tránh tích lũy tensor loss còn gắn `grad_fn` vào danh sách log qua nhiều bước.

**Lưu ý:** `retain_graph=True` giữ đồ thị để backward thêm lần nữa, nên làm tăng vòng đời bộ nhớ; chỉ dùng khi có nhu cầu cụ thể. Không sử dụng tùy tiện để “chữa” các lỗi tổ chức vòng lặp huấn luyện.

### 10.2. Gradient biến mất và bùng nổ

Khi đồ thị sâu, gradient chứa tích nhiều Jacobian. Nếu nhiều hệ số có độ lớn nhỏ hơn 1, chuẩn gradient có thể giảm mạnh (**vanishing gradient**); nếu các hệ số lớn, có thể tăng mạnh (**exploding gradient**).

Điều này ảnh hưởng đến tối ưu mạng nơ-ron sâu, RNN xử lý chuỗi dài và các mạng GNN nhiều tầng. Một số biện pháp thường được nghiên cứu:

- Khởi tạo trọng số phù hợp với hàm kích hoạt và kiến trúc.
- Residual/skip connection để bổ sung đường truyền gradient.
- Các cơ chế normalization và kiến trúc giúp ổn định tín hiệu.
- **Gradient clipping** để giới hạn chuẩn gradient lớn trước bước optimizer; nó **không sửa** nguyên nhân toán học của gradient biến mất.
- Theo dõi chuẩn gradient theo tầng khi thực nghiệm, thay vì chỉ nhìn một loss tổng.

Không phải mọi mạng sâu đều gặp vấn đề như nhau; mức độ phụ thuộc dữ liệu, loss, kiến trúc, độ sâu và siêu tham số.

## 11. Các lỗi thường gặp khi viết phép tính có gradient

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Gradient theo biến dùng chung nhỏ hoặc sai | Quên **cộng** đóng góp từ nhiều nhánh | Vẽ từng đường \(u\to \mathcal L\), đối chiếu tổng VJP |
| Gradient đúng hình dạng nhưng sai hệ số | Nhầm `sum` với `mean` hoặc chia thêm số mẫu | Viết loss đầy đủ cùng hệ số trước khi lấy đạo hàm |
| Bias gradient sai kích thước | Bỏ qua broadcasting qua trục batch/vị trí | Kiểm tra phép cộng dồn theo trục broadcast |
| `.grad=None` | Tensor không tham gia đồ thị; bị `detach()` hoặc `item()`; hoặc là tensor không lá | Kiểm tra `requires_grad`, `grad_fn`, đường phụ thuộc và leaf tensor |
| Gradient toàn 0 | ReLU bị tắt, mask nhầm, thao tác không khả vi, loss không phụ thuộc tham số | Kiểm tra activation/mask và gradient từng nút |
| Gradient rất lớn hoặc chứa NaN | Tích Jacobian lớn, chia gần 0, log 0, overflow | Kiểm tra giá trị forward, gradient theo tầng và ổn định số |
| Gradient tăng sau nhiều lần backward | `.grad` cộng dồn giữa các bước | Dùng `optimizer.zero_grad(set_to_none=True)` khi phù hợp |
| Sai khi sửa tensor tại chỗ | Giá trị lưu từ forward bị thay trước backward | Tránh chỉnh trực tiếp tensor tham gia đồ thị |
| Sai phân hữu hạn khác ở điểm gãy | ReLU, max, abs không khả vi tại điểm đó | Dời điểm kiểm tra khỏi ranh giới không trơn |
| Gradient của logit bất thường | Tự tính sigmoid/softmax + log không ổn định | Dùng hàm loss nhận logit trực tiếp |

### 11.1. Phân biệt ba cách lấy đạo hàm

- **Đạo hàm giải tích:** tự áp dụng công thức và quy tắc dây chuyền; dễ hiểu nhưng dài khi đồ thị lớn.
- **Automatic differentiation (autograd):** áp dụng những quy tắc đạo hàm đã biết cho **các phép toán thực sự thực thi**, độ chính xác chỉ chịu ảnh hưởng của số học máy và tính đúng của phép toán.
- **Sai phân hữu hạn:** xấp xỉ đạo hàm bằng \(\big[f(\theta+h)-f(\theta-h)\big]/(2h)\); phù hợp để **kiểm tra độc lập một số thành phần** chứ không phải phương pháp huấn luyện thường dùng cho mạng lớn.

Nếu cần kiểm tra một hàm trơn, chọn `float64`, cố định ngẫu nhiên và thử nhiều bước \(h\) phù hợp. Không kỳ vọng kết quả trùng tuyệt đối ở điểm không khả vi hoặc phép toán không có forward xác định.

## 12. Ví dụ ứng dụng theo từng kiểu dữ liệu

| Miền | Đường tính toán tiêu biểu | Điểm đáng chú ý khi backward |
|---|---|---|
| **Ảnh** | Conv → activation → pooling → classifier → loss | Kernel dùng chung qua nhiều vị trí; gradient cộng qua vị trí ảnh |
| **Âm thanh** | Tín hiệu → biến đổi phổ/encoder → dự đoán → loss | Gradient qua phép biến đổi tín hiệu; chú ý số phức/biên độ và phép không trơn |
| **Văn bản** | Embedding → attention/FFN → logits token → cross-entropy | Mask và broadcasting phải chính xác; gradient theo embedding và tham số chia sẻ |
| **Chuỗi thời gian** | Encoder tuần tự/RNN → nhiều thời điểm → loss | Trọng số dùng lại qua thời gian, gradient tổng hợp qua các mốc |
| **Đồ thị** | Message passing → tổng hợp láng giềng → dự đoán nút/cạnh → loss | Gradient cộng qua các cạnh và nút dùng chung; cơ chế lấy mẫu ảnh hưởng đường đi |
| **Mô hình nhiều nhánh** | Nhánh chính + residual → loss | Gradient về nút chung là tổng gradient của mọi nhánh |

Đối với một mạng CNN, cùng kernel được dùng tại hàng nghìn vị trí ảnh; backward phải cộng đóng góp từ những vị trí đó. Với attention, một tensor có thể ảnh hưởng nhiều trọng số attention và nhiều token, nên chỉ theo dõi một đường đi thường không đủ. Với đồ thị, nhiều nút đích có thể nhận thông tin từ cùng nút nguồn và gửi nhiều đóng góp gradient trở lại.

**Điểm chung:** loại dữ liệu và kiến trúc làm thay đổi hình dạng cũng như quy tắc đạo hàm cục bộ, nhưng nguyên lý truyền VJP và cộng dồn gradient trên đồ thị vẫn giữ nguyên.

## 13. Bài tập thực hành

### Bài 1. Tính tay một đồ thị hai nhánh

Cho:

\[
p=wx,\qquad q=x^2,\qquad z=p+q,\qquad
\mathcal L=\tfrac12(z-y)^2,
\]

với \(w=2\), \(x=3\), \(y=10\).

1. Vẽ DAG và tính \(p,q,z,\mathcal L\).
2. Tính \(\partial\mathcal L/\partial w\) và \(\partial\mathcal L/\partial x\).
3. Chỉ ra hai đường đóng góp vào gradient của \(x\).

### Bài 2. Nhân và cộng qua batch

Cho \(X\in\mathbb R^{5\times3}\), \(W\in\mathbb R^{3\times2}\), \(b\in\mathbb R^2\), \(Z=XW+b\) và:

\[
\mathcal L=\tfrac1{10}\sum_{i=1}^{5}\sum_{j=1}^{2}Z_{ij}^{2}.
\]

Tính công thức \(G=\partial\mathcal L/\partial Z\), \(\partial\mathcal L/\partial W\), \(\partial\mathcal L/\partial b\) và cho biết shape của mỗi gradient.

### Bài 3. Residual và tham số chia sẻ

Cho \(y=F(x)+x\) và \(\mathcal L=\frac12\|y-t\|_2^2\).

1. Viết gradient \(\nabla_x\mathcal L\) bằng Jacobian của \(F\).
2. Nếu \(F(x)=Wx\), hãy viết gradient theo \(W\) khi \(x\) là véc-tơ.
3. Giải thích tại sao đường skip tạo thêm một đóng góp gradient về \(x\).

### Bài 4. Đối chiếu autograd

Thay hàm ReLU trong mã hai tầng ở mục 7 bằng `tanh`. Hãy:

1. Đổi công thức \(G_H\) thành \(G_A\odot(1-\tanh^2 H)\).
2. Thay tensor activation trong forward.
3. Chạy lại so sánh gradient và nhận xét.

### Bài 5. Phát hiện lỗi định nghĩa loss

Hai đoạn code dùng chung logits và target:

```python
loss_sum = (logits - target).square().sum()
loss_mean = (logits - target).square().mean()
```

Nếu tensor có shape \((8,4)\), gradient của `loss_sum` lớn gấp mấy lần gradient của `loss_mean` tại cùng giá trị đầu vào? Giải thích bằng quy tắc dây chuyền.

### Gợi ý tự đối chiếu

**Bài 1.** \(p=6\), \(q=9\), \(z=15\), \(\mathcal L=12.5\), \(\bar z=z-y=5\). Gradient theo \(w\): \(\bar w=5x=15\). Gradient theo \(x\): đường \(p\) đóng góp \(5w=10\), đường \(q\) đóng góp \(5\cdot2x=30\); tổng \(\boxed{40}\).

**Bài 2.** Vì \(\mathcal L=\frac1{10}\sum Z_{ij}^2\), \(G=\frac15Z\) có shape \((5,2)\). \(\nabla_W\mathcal L=X^\top G\) có shape \((3,2)\); \(\nabla_b\mathcal L=\sum_i G_{i,:}\) có shape \((2,)\).

**Bài 3.** Đặt \(g_y=y-t\). Khi đó \(\nabla_x\mathcal L=J_F(x)^\top g_y+g_y\). Với \(F(x)=Wx\), \(\nabla_W\mathcal L=g_y x^\top\) (ma trận cùng shape \(W\)). Nhánh \(+x\) đóng góp gradient trực tiếp \(g_y\) về \(x\).

**Bài 4.** Dùng `A=torch.tanh(H)` và `GH=GA*(1-A.square())`. Nếu công thức và code thống nhất, gradient tính tay và gradient autograd sẽ gần nhau trong dung sai số học.

**Bài 5.** Có \(8\times4=32\) phần tử; tổng lớn hơn trung bình hệ số **32**, nên gradient của `loss_sum` bằng **32 lần** gradient của `loss_mean` khi xét cùng điểm và các phép toán khả vi.

## 14. Ghi nhớ

- Đồ thị tính toán tách phép tính lớn thành những **nút có đạo hàm cục bộ**.
- Forward tính **giá trị**; backward truyền **gradient của loss** ngược qua các phép toán.
- Trên một đường đi, **nhân** đạo hàm theo quy tắc dây chuyền.
- Khi một biến có nhiều đường đi tới loss, **cộng** tất cả đóng góp gradient.
- Với tensor, backward dùng **VJP** thay vì tạo Jacobian đầy đủ cho mọi tầng.
- Broadcasting, reduction và tham số chia sẻ quyết định cách cộng gradient và các hệ số chuẩn hóa.
- Autograd hỗ trợ tự động hóa; đối chiếu công thức, shape và kiểm tra số học giúp phát hiện lỗi.

Khi cần giải thích một gradient bất kỳ, hãy đi từ loss về tham số và trả lời ba câu hỏi tại từng nút: **gradient nhận vào là gì, đạo hàm cục bộ là gì, và cần cộng đóng góp này vào những biến nào?** Nếu làm được như vậy, người học có thể suy ra quy tắc lan truyền ngược cho nhiều kiến trúc mạng, thay vì ghi nhớ các công thức rời rạc.

