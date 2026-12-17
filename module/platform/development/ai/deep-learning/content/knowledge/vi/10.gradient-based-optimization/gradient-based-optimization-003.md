# Adagrad, RMSProp và trực giác về learning rate thích nghi

Một mạng nơ-ron thường có hàng triệu tham số, nhưng các tham số không nhận gradient có độ lớn hay tần suất giống nhau. Trọng số của một đặc trưng xuất hiện liên tục có thể nhận gradient ở gần như mọi bước huấn luyện; trong khi một embedding của từ hiếm chỉ được cập nhật thỉnh thoảng. Nếu dùng cùng một learning rate cho tất cả tọa độ, bước cập nhật có thể quá lớn với tham số này nhưng quá nhỏ với tham số khác.

**Adagrad** và **RMSProp** là hai thuật toán tối ưu dựa trên gradient nhằm điều chỉnh **độ lớn bước cập nhật theo từng tọa độ tham số**. Adagrad tích lũy bình phương gradient từ đầu quá trình; RMSProp theo dõi một trung bình trượt có trọng số mũ của bình phương gradient. Cả hai đều giúp hiểu trực giác về *adaptive learning rate* trước khi nghiên cứu các thuật toán kết hợp momentum và điều chỉnh theo thống kê gradient.

Bài thuộc chương **Tối ưu hóa** của module **AI_DEEP_LEARNING**. Những nguyên tắc này liên quan trực tiếp đến việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, cũng như so sánh phương pháp tối ưu trên cùng một giao thức thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một learning rate duy nhất đôi khi không phù hợp với mọi tham số.
2. Viết công thức cập nhật **SGD**, **Adagrad** và **RMSProp**, nhận diện vai trò của bộ nhớ gradient và hằng số ổn định \(\varepsilon\).
3. Tính tay hai hoặc ba bước cập nhật trên một vector tham số, phân biệt tốc độ học danh nghĩa với tốc độ học hiệu dụng.
4. Giải thích vì sao learning rate hiệu dụng của Adagrad có xu hướng giảm và vì sao RMSProp có thể duy trì bước cập nhật trong môi trường gradient thay đổi.
5. Cài đặt các công thức cơ bản bằng tensor và so sánh với optimizer PyTorch ở cấu hình tương ứng.
6. Phân biệt thay đổi optimizer với thay đổi loss, learning-rate schedule, momentum, weight decay, batch size và gradient clipping.
7. Thiết kế thí nghiệm công bằng và nhận biết những lỗi thường gặp khi đánh giá optimizer.

## 1. Từ SGD đến nhu cầu learning rate theo tọa độ

Giả sử tập tham số được gom thành vector:

\[
\boldsymbol{\theta}=(\theta_1,\ldots,\theta_d)\in\mathbb R^d.
\]

Tại bước \(t\), ta ước lượng gradient của loss minibatch:

\[
\mathbf g_t=\nabla_{\boldsymbol\theta}L_t(\boldsymbol\theta_{t-1}).
\]

**SGD không momentum** cập nhật:

\[
\boxed{
\boldsymbol\theta_t
=\boldsymbol\theta_{t-1}-\eta\,\mathbf g_t,
}
\]

với \(\eta>0\) là learning rate chung cho mọi tọa độ.

Từng tọa độ:

\[
\theta_{t,i}=\theta_{t-1,i}-\eta g_{t,i}.
\]

Nếu \(g_{t,1}=10\) và \(g_{t,2}=0.01\), với \(\eta=0.1\), bước cập nhật hai tọa độ lần lượt là \(-1\) và \(-0.001\). Sự khác biệt có thể phản ánh cấu trúc thực của bài toán, nhưng cũng có thể do **độ lớn đặc trưng**, **độ cong của loss**, **tần suất xuất hiện đặc trưng** hoặc cách chuẩn hóa dữ liệu.

### 1.1. Một cảnh quan loss có độ cong không đồng đều

Xét hàm bậc hai:

\[
L(x,y)=\frac12(100x^2+y^2).
\]

Gradient là:

\[
\nabla L=(100x,y).
\]

Hướng \(x\) có độ cong lớn hơn nhiều so với hướng \(y\). SGD với một bước \(\eta\) quá lớn có thể dao động hoặc phân kỳ theo \(x\), dù hướng \(y\) còn tiến rất chậm.

Các thuật toán thích nghi cố gắng **điều chỉnh thang cập nhật theo từng tọa độ** dựa trên lịch sử gradient. Tuy nhiên, chúng chỉ sử dụng thông tin theo tọa độ, không tự động xử lý mọi tương tác ngoài đường chéo của ma trận Hessian.

### 1.2. Nhìn như một phép điều kiện hóa đường chéo

Có thể viết một lớp lớn các optimizer thích nghi dưới dạng:

\[
\boldsymbol\theta_t
=\boldsymbol\theta_{t-1}
-\eta\,D_t^{-1}\mathbf g_t,
\]

trong đó \(D_t\) là ma trận đường chéo dương, được tạo từ thống kê gradient. Nếu \(D_t\) có phần tử lớn ở một tọa độ, cập nhật theo tọa độ đó được thu nhỏ.

Đây là **diagonal preconditioning**: biến đổi hướng và kích thước bước cập nhật bằng các hệ số theo tọa độ. Nó khác với việc chỉ giảm một learning rate toàn cục cho tất cả tham số.

## 2. Trực giác của learning rate thích nghi

Đối với tham số \(\theta_i\), nếu liên tục gặp gradient có độ lớn lớn, ta thường muốn **thận trọng hơn** khi cập nhật tọa độ đó. Nếu gradient của một tọa độ có độ lớn nhỏ hoặc hiếm xuất hiện, ta có thể muốn một bước hiệu dụng tương đối lớn hơn để tọa độ ấy không bị bỏ quên.

Công thức tổng quát đơn giản là:

\[
\boxed{
\theta_{t,i}
=\theta_{t-1,i}
-\frac{\eta}{\sqrt{s_{t,i}}+\varepsilon}\,g_{t,i},
}
\]

trong đó \(s_{t,i}\ge0\) là thống kê từ các bình phương gradient và \(\varepsilon>0\) tránh mẫu số bằng 0.

Ta có thể gọi:

\[
\eta_{t,i}^{\mathrm{eff}}
=\frac{\eta}{\sqrt{s_{t,i}}+\varepsilon}
\]

là **learning rate hiệu dụng** theo tọa độ tại bước \(t\). Đây là hệ số nhân trực tiếp với gradient trong công thức trên, **không phải** learning rate chung đã truyền cho optimizer.

Sự khác biệt chủ yếu giữa các thuật toán nằm ở **cách cập nhật \(s_t\)**:

| Thuật toán | Thống kê sử dụng | “Ký ức” về quá khứ |
|---|---|---|
| SGD | Không dùng \(s_t\) | Không nhớ thống kê bình phương gradient. |
| Adagrad | Tổng bình phương gradient từ trước đến nay | Tích lũy dài hạn, không quên. |
| RMSProp | Trung bình trượt mũ của bình phương gradient | Ưu tiên gradient gần đây; thông tin cũ giảm dần. |

Một lưu ý quan trọng: learning rate hiệu dụng lớn **không có nghĩa bước cập nhật thực luôn lớn**; độ lớn cập nhật còn phụ thuộc \(g_{t,i}\). Khi gradient bằng 0, bước cập nhật theo công thức không momentum cũng bằng 0, dù hệ số \(\eta^\mathrm{eff}\) lớn.

## 3. Adagrad: tích lũy bình phương gradient

**Adagrad** (*Adaptive Gradient*) duy trì một bộ tích lũy không âm cho từng tham số:

\[
\boxed{
s_{t,i}=s_{t-1,i}+g_{t,i}^2,
\quad s_{0,i}=0.
}
\]

Từ đó cập nhật:

\[
\boxed{
\theta_{t,i}
=\theta_{t-1,i}
-\eta\frac{g_{t,i}}{\sqrt{s_{t,i}}+\varepsilon}.
}
\]

Viết vector hóa:

\[
\boxed{
\mathbf s_t=\mathbf s_{t-1}+\mathbf g_t\odot\mathbf g_t,
\qquad
\boldsymbol\theta_t
=\boldsymbol\theta_{t-1}
-\eta\,\frac{\mathbf g_t}{\sqrt{\mathbf s_t}+\varepsilon}.
}
\]

Các phép nhân, chia và căn bậc hai trong biểu thức vector được hiểu là **từng phần tử**.

> Có nhiều cách đặt \(\varepsilon\) trong các tài liệu và thư viện, chẳng hạn \(\sqrt{s_t}+\varepsilon\) hoặc \(\sqrt{s_t+\varepsilon}\). Hai công thức không giống hệt nhau ở những giá trị rất nhỏ. Bài sử dụng \(\sqrt{s_t}+\varepsilon\) khi mô tả và đối chiếu với cấu hình PyTorch cơ bản.

### 3.1. Vì sao bước học Adagrad nhỏ dần?

Vì \(g_{t,i}^2\ge0\):

\[
s_{t,i}\ge s_{t-1,i}.
\]

Nếu giữ \(\eta\) và \(\varepsilon\) cố định, mẫu số không giảm; do đó:

\[
\eta_{t,i}^{\mathrm{eff}}
=\frac{\eta}{\sqrt{s_{t,i}}+\varepsilon}
\]

**không tăng** theo thời gian đối với cùng một tọa độ.

Đặc biệt, nếu gradient ở tọa độ \(i\) có độ lớn không đổi \(g\ne0\) qua mọi bước, thì:

\[
s_{t,i}=t g^2,
\qquad
\eta_{t,i}^{\mathrm{eff}}
=\frac{\eta}{|g|\sqrt{t}+\varepsilon}.
\]

Bỏ qua \(\varepsilon\) khi \(t\) đủ lớn, hệ số hiệu dụng giảm xấp xỉ \(1/\sqrt t\). Bản thân bước cập nhật có độ lớn xấp xỉ \(\eta/\sqrt t\) ở trường hợp gradient có dấu và độ lớn không đổi.

Đây là một **ưu điểm và cũng là giới hạn**. Adagrad tự giảm bước với những tọa độ được cập nhật nhiều, nhưng về lâu dài có thể giảm quá mạnh, khiến việc thích ứng với cấu trúc loss mới hoặc phân phối dữ liệu thay đổi trở nên chậm.

### 3.2. Vì sao Adagrad hữu ích với đặc trưng thưa?

Xét một bộ embedding văn bản. Những token rất phổ biến có gradient ở nhiều bước; những token hiếm có thể chỉ nhận gradient trong vài minibatch. Bộ tích lũy \(s_t\) của token phổ biến thường lớn hơn, làm hệ số hiệu dụng giảm; token hiếm có thể giữ hệ số tương đối lớn hơn.

Trực giác này là một lý do Adagrad thường được cân nhắc cho các bài toán có **đặc trưng hoặc gradient thưa**. Tuy nhiên, còn phải xét độ lớn gradient, cách chuẩn hóa loss, tần suất xuất hiện và việc framework có hỗ trợ gradient thưa cho optimizer cụ thể hay không. Không nên coi “dữ liệu văn bản” đồng nghĩa “Adagrad luôn tốt hơn”.

### 3.3. Ví dụ tính tay Adagrad theo hai tọa độ

Cho \(\eta=0.1\), \(s_0=(0,0)\), giả sử đặt \(\varepsilon=0\) **chỉ để tính tay** vì mọi mẫu số trong ví dụ đều dương. Gradient của ba bước được cho trước:

\[
\mathbf g_1=(2,\;0.5),\qquad
\mathbf g_2=(2,\;0.1),\qquad
\mathbf g_3=(2,\;0.1).
\]

| Bước | Gradient \(\mathbf g_t\) | Tổng bình phương \(\mathbf s_t\) | Learning rate hiệu dụng \(\eta/\sqrt{s_t}\) | Độ lớn bước cập nhật \(|\Delta\theta_t|\) |
|---|---|---|---|---|
| 1 | \((2,\;0.5)\) | \((4,\;0.25)\) | \((0.0500,\;0.2000)\) | \((0.1000,\;0.1000)\) |
| 2 | \((2,\;0.1)\) | \((8,\;0.26)\) | \((0.0354,\;0.1961)\) | \((0.0707,\;0.0196)\) |
| 3 | \((2,\;0.1)\) | \((12,\;0.27)\) | \((0.0289,\;0.1925)\) | \((0.0577,\;0.0192)\) |

Tọa độ thứ nhất luôn có gradient 2 nên bộ tích lũy tăng nhanh: \(4,8,12\). Tọa độ thứ hai tăng chậm hơn sau bước đầu: \(0.25,0.26,0.27\).

Nếu \(\theta_0=(1,1)\), cập nhật \(\theta_t=\theta_{t-1}-\Delta_t\) với các gradient dương trên cho:

\[
\theta_1=(0.9,\;0.9),
\]

\[
\theta_2\approx(0.8293,\;0.8804),
\]

\[
\theta_3\approx(0.7716,\;0.8612).
\]

Những gradient trên là **dữ liệu giả định để so sánh quy tắc optimizer**, không nhất thiết được tạo từ cùng một hàm loss sau mỗi cập nhật.

## 4. RMSProp: trung bình trượt mũ của bình phương gradient

RMSProp thay phép cộng dồn vĩnh viễn bằng **exponentially weighted moving average**:

\[
\boxed{
s_{t,i}=\rho s_{t-1,i}+(1-\rho)g_{t,i}^2,
\quad 0\le\rho<1.
}
\]

Cập nhật tham số:

\[
\boxed{
\theta_{t,i}
=\theta_{t-1,i}
-\eta\frac{g_{t,i}}{\sqrt{s_{t,i}}+\varepsilon}.
}
\]

Ở đây:

- \(\eta\): learning rate danh nghĩa;
- \(\rho\): hệ số duy trì bộ nhớ, thường ký hiệu \(\alpha\) trong API PyTorch RMSprop;
- \(s_t\): ước lượng bình phương gradient trong một khoảng lịch sử gần;
- \(\varepsilon\): hằng số ổn định số.

RMSProp không giữ tổng gradient bình phương vô hạn như Adagrad. Nó **giảm trọng số của quan sát cũ** khi có dữ liệu gradient mới, giúp mức điều chỉnh theo tọa độ có khả năng phản ứng khi độ lớn gradient thay đổi.

### 4.1. Khai triển trung bình trượt

Với \(s_0=0\):

\[
s_t=(1-\rho)\sum_{k=1}^t\rho^{t-k}g_k^2
\]

cho một tọa độ.

Bình phương gradient gần nhất \(g_t^2\) có trọng số \(1-\rho\), trước đó một bước có trọng số \((1-\rho)\rho\), rồi \((1-\rho)\rho^2\), v.v. Với \(0<\rho<1\), ảnh hưởng của gradient rất cũ giảm theo cấp số nhân.

Một trực giác về độ dài ký ức là **cỡ cửa sổ hiệu dụng khoảng \(1/(1-\rho)\)**:

- \(\rho=0.9\): khoảng 10 bước gần đây có ảnh hưởng đáng kể.
- \(\rho=0.99\): bộ nhớ dài hơn, khoảng 100 bước.

Đây là trực giác, **không phải cửa sổ cắt cứng** và không đồng nghĩa đúng 10 hoặc 100 gradient có trọng số bằng nhau.

### 4.2. RMSProp có loại bỏ hoàn toàn giảm learning rate không?

Không. Hệ số hiệu dụng:

\[
\eta_{t,i}^{\mathrm{eff}}
=\frac{\eta}{\sqrt{s_{t,i}}+\varepsilon}
\]

vẫn thay đổi theo lịch sử. Khác với Adagrad, \(s_{t,i}\) của RMSProp **có thể tăng hoặc giảm** khi độ lớn bình phương gradient mới khác mức đang nhớ. Vì vậy tốc độ học hiệu dụng cũng có thể tăng hoặc giảm.

Nếu gradient một tọa độ có độ lớn không đổi \(g\ne0\) và \(s_0=0\), ta có:

\[
s_t=g^2(1-\rho^t).
\]

Do đó:

\[
\eta_{t}^{\mathrm{eff}}
=\frac{\eta}{|g|\sqrt{1-\rho^t}+\varepsilon}.
\]

Khi \(t\to\infty\), bộ tích lũy hội tụ đến \(g^2\), thay vì tăng vô hạn. Với \(\varepsilon\) nhỏ, độ lớn bước cập nhật trong ví dụ gradient có độ lớn không đổi tiến về khoảng \(\eta\). Điều này giải thích vì sao RMSProp không phải tự động co bước theo kiểu \(1/\sqrt t\) như Adagrad trong ví dụ tương ứng.

### 4.3. Ví dụ tính tay RMSProp

Dùng lại ba vector gradient từ mục 3.3, chọn \(\eta=0.1\), \(\rho=0.9\), \(s_0=(0,0)\); đặt \(\varepsilon=0\) chỉ trong bảng toán học vì mẫu số khác 0.

Bước 1:

\[
s_1=0.9(0,0)+0.1(4,0.25)=(0.4,0.025).
\]

Bước 2:

\[
s_2=0.9(0.4,0.025)+0.1(4,0.01)
=(0.76,\;0.0235).
\]

Bước 3:

\[
s_3=0.9(0.76,0.0235)+0.1(4,0.01)
=(1.084,\;0.02215).
\]

| Bước | \(s_t\) | Learning rate hiệu dụng (xấp xỉ) | Độ lớn bước cập nhật (xấp xỉ) |
|---|---|---|---|
| 1 | \((0.4,\;0.025)\) | \((0.1581,\;0.6325)\) | \((0.3162,\;0.3162)\) |
| 2 | \((0.76,\;0.0235)\) | \((0.1147,\;0.6523)\) | \((0.2294,\;0.0652)\) |
| 3 | \((1.084,\;0.02215)\) | \((0.0960,\;0.6720)\) | \((0.1921,\;0.0672)\) |

Quan sát tọa độ thứ hai: khi gradient giảm từ \(0.5\) xuống \(0.1\), \(s_t\) giảm nhẹ qua những bước tiếp theo, nên learning rate hiệu dụng **tăng**, dù gradient thực nhỏ hơn.

**Điểm cần chú ý:** bước đầu tiên của RMSProp trong bảng khoảng \(0.3162\), lớn hơn learning rate danh nghĩa \(0.1\). Lý do là \(s_0=0\) và \(\rho=0.9\), khiến \(s_1\) chỉ bằng \(0.1g_1^2\). Trong triển khai thực tế luôn chọn \(\varepsilon>0\), cân nhắc learning rate thích hợp và không lấy bước tính tay với \(\varepsilon=0\) làm cấu hình khuyến nghị.

### 4.4. Khởi tạo bằng 0 và bias ở đầu chuỗi

Khi \(s_0=0\), trung bình trượt mũ ở những bước đầu có xu hướng thấp hơn mức bình phương gradient dài hạn vì tổng trọng số mới chỉ bằng \(1-\rho^t\).

Một số phương pháp hoặc biến thể có thể dùng:

\[
\hat s_t=\frac{s_t}{1-\rho^t}
\]

để hiệu chỉnh thiên lệch khởi tạo. Tuy nhiên, **không nên mặc định mọi RMSProp đều có bước bias correction này**. Công thức RMSProp cơ bản trong bài và cấu hình phổ biến của `torch.optim.RMSprop` không tự thêm hiệu chỉnh này như một bước bắt buộc.

Đây cũng là một điểm khác biệt đáng chú ý khi đọc các biến thể optimizer; không chỉ tên thuật toán mà cả **quy tắc khởi tạo, epsilon, momentum và weight decay** cũng quan trọng.

## 5. So sánh Adagrad, RMSProp và SGD

| Tiêu chí | SGD | Adagrad | RMSProp |
|---|---|---|---|
| Thống kê gradient quá khứ | Không lưu bình phương gradient | Tổng bình phương gradient từ đầu đến bước hiện tại | Trung bình trượt mũ của bình phương gradient |
| Learning rate hiệu dụng theo tọa độ | Bằng \(\eta\), nếu không có schedule | \(\eta/(\sqrt{\sum_{k=1}^t g_k^2}+\varepsilon)\) | \(\eta/(\sqrt{s_t}+\varepsilon)\) |
| Có “quên” gradient cũ không? | Không dùng loại thống kê này | Không | Có, qua hệ số \(\rho\) |
| Mức độ nhạy với gradient xuất hiện thường xuyên | Không tự điều chỉnh | Tích lũy và co bước dần | Điều chỉnh theo bình phương gradient gần đây |
| Dạng bài toán thường cân nhắc | Baseline rộng, thường kết hợp momentum | Đặc trưng thưa, tối ưu online, embedding | Mạng sâu với thang gradient thay đổi |
| Giới hạn điển hình | Một \(\eta\) chung khó phù hợp mọi tọa độ | Bộ tích lũy có thể làm bước quá nhỏ về lâu dài | Nhạy với \(\eta,\rho,\varepsilon\); không bảo đảm tốt hơn ở mọi bài toán |
| Bộ nhớ phụ ngoài tham số | Không đáng kể khi không momentum | Một tensor thống kê cùng shape tham số | Một tensor thống kê cùng shape tham số; có thể thêm buffer momentum |

Những gợi ý “thường cân nhắc” trong bảng **không phải xếp hạng phổ quát**. Hiệu quả cuối cùng phụ thuộc mô hình, dữ liệu, lịch learning rate, ngân sách huấn luyện, khởi tạo và cách đánh giá.

### 5.1. Sơ đồ cập nhật

~~~mermaid
flowchart TD
    G["Gradient minibatch g_t"] --> S["SGD: bước -eta × g_t"]
    G --> A["Adagrad: s_t = s_(t-1) + g_t²"]
    G --> R["RMSProp: s_t = rho × s_(t-1) + (1-rho) × g_t²"]
    A --> U["Chuẩn hóa g_t bởi sqrt(s_t) + eps"]
    R --> U
    U --> T["Cập nhật từng tọa độ tham số"]
    S --> T
~~~

### 5.2. “Gradient lớn” không đồng nghĩa “tham số quan trọng”

Bình phương gradient phản ánh **độ lớn gradient được quan sát** dưới loss và dữ liệu hiện tại, không phải độ quan trọng tuyệt đối của tham số. Một tham số có gradient lớn có thể do thang đo dữ liệu, lỗi gán nhãn hoặc một minibatch bất thường. Vì thế, Adagrad và RMSProp **không thay thế** kiểm tra dữ liệu, chuẩn hóa đầu vào, theo dõi loss và điều chỉnh learning rate.

## 6. Vai trò của epsilon, learning rate và scale gradient

Hằng số \(\varepsilon>0\) được thêm vào mẫu số:

\[
\Delta\theta_{t,i}
=-\eta\frac{g_{t,i}}{\sqrt{s_{t,i}}+\varepsilon}.
\]

Mục đích chính là **ổn định số**, tránh phép chia cho 0 hoặc giá trị quá nhỏ. \(\varepsilon\) cũng ảnh hưởng thực sự đến bước cập nhật khi \(\sqrt{s_{t,i}}\) có độ lớn tương đương hoặc nhỏ hơn \(\varepsilon\).

### 6.1. Epsilon quá nhỏ hay quá lớn

- Nếu \(\varepsilon\) quá nhỏ đối với độ chính xác số và thang gradient, phép chia có thể không ổn định hoặc tạo bước cập nhật quá lớn trong một số trường hợp.
- Nếu \(\varepsilon\) quá lớn so với \(\sqrt{s_{t,i}}\), mẫu số gần như bị chi phối bởi \(\varepsilon\); thuật toán ít còn khác biệt giữa các tọa độ.
- Cấu hình phù hợp phụ thuộc dtype (`float32`, `float16`, `bfloat16`), scale loss/gradient và cách triển khai của optimizer.

Không thể chọn epsilon chỉ dựa vào một số mặc định mà bỏ qua kiểu số và môi trường tính toán. Khi so sánh các thư viện hoặc công thức tự viết, cần kiểm tra epsilon được đặt **trong hay ngoài căn**.

### 6.2. Thay đổi scale loss ảnh hưởng ra sao?

Giả sử ta nhân loss với hằng số \(c>0\), gradient thành \(c\mathbf g\). Ở bước đầu với \(s_0=0\), nếu bỏ qua \(\varepsilon\):

- Adagrad có bộ tích lũy bình phương tỉ lệ \(c^2\); trong cùng một chuỗi gradient đã được nhân \(c\), tử số và mẫu số cùng tỉ lệ \(c\), nên tỷ lệ cập nhật cơ bản có thể không đổi.
- RMSProp với cùng \(\rho\) cũng có sự triệt tiêu tương tự nếu toàn bộ chuỗi gradient được nhân đều \(c\).

Tuy vậy, **tính bất biến này chỉ đúng trong điều kiện lý tưởng của công thức đơn giản**. Epsilon, trạng thái đã lưu, weight decay, gradient clipping, mixed precision và việc thay đổi không đồng đều scale giữa các bước có thể khiến kết quả khác. Không nên coi loss normalization là tùy ý chỉ vì optimizer thích nghi có khả năng điều chỉnh scale.

### 6.3. Learning rate danh nghĩa vẫn rất quan trọng

Một hiểu lầm là “Adagrad/RMSProp tự chỉnh learning rate nên không cần chọn \(\eta\)”. Thực tế, cả hai vẫn nhân trực tiếp với \(\eta\). Nếu \(\eta\) quá lớn, mô hình có thể dao động, phân kỳ hoặc phát sinh NaN/Inf; nếu quá nhỏ, hội tụ chậm.

Vì vậy cần **tuning learning rate** trên validation trong ngân sách công bằng, thường kiểm tra theo thang log (ví dụ các bậc \(10^{-1},10^{-2},10^{-3},10^{-4}\)) và tinh chỉnh quanh khoảng có triển vọng. Những giá trị này chỉ là **dải thử nghiệm minh họa**, không phải thông số tối ưu sẵn cho mọi mô hình.

## 7. Cài đặt Adagrad và RMSProp bằng PyTorch

PyTorch cung cấp optimizer chuẩn để tránh phải viết thủ công toàn bộ quản lý trạng thái. Tuy nhiên, cài đặt công thức giản lược sẽ giúp hiểu bộ nhớ thống kê và bước cập nhật.

### 7.1. Cài đặt một bước Adagrad bằng tensor

~~~python
import torch

@torch.no_grad()
def adagrad_step(theta, grad, accumulator, lr=0.1, eps=1e-10):
    # theta, grad và accumulator cùng shape; accumulator đã khởi tạo >= 0.
    accumulator.add_(grad.square())
    theta.addcdiv_(grad, accumulator.sqrt().add(eps), value=-lr)

theta = torch.tensor([1.0, 1.0], dtype=torch.float64)
accumulator = torch.zeros_like(theta)
grads = [
    torch.tensor([2.0, 0.5], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
]

for grad in grads:
    adagrad_step(theta, grad, accumulator, lr=0.1)

print(theta)        # xấp xỉ tensor([0.7716, 0.8612], dtype=torch.float64)
print(accumulator)  # tensor([12.0000, 0.2700], dtype=torch.float64)
~~~

Mục đích của `torch.no_grad()` là thực hiện cập nhật tham số/đệm trạng thái mà không tạo thêm đồ thị autograd cho phép tối ưu thủ công. Đoạn mã trên **không xử lý** learning-rate decay, weight decay, gradient thưa hoặc các tùy chọn khác của optimizer thư viện.

### 7.2. Cài đặt một bước RMSProp cơ bản

~~~python
import torch

@torch.no_grad()
def rmsprop_step(theta, grad, square_avg,
                 lr=0.1, rho=0.9, eps=1e-8):
    # square_avg = rho * square_avg + (1-rho) * grad^2
    square_avg.mul_(rho).addcmul_(grad, grad, value=1.0-rho)
    theta.addcdiv_(grad, square_avg.sqrt().add(eps), value=-lr)

theta = torch.tensor([1.0, 1.0], dtype=torch.float64)
square_avg = torch.zeros_like(theta)
grads = [
    torch.tensor([2.0, 0.5], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
]

for grad in grads:
    rmsprop_step(theta, grad, square_avg, lr=0.1, rho=0.9)

print(theta)       # xấp xỉ tensor([0.2623, 0.5514], dtype=torch.float64)
print(square_avg)  # tensor([1.0840, 0.0221], dtype=torch.float64)
~~~

Ví dụ này mô phỏng **RMSProp không momentum, không centered mode, không weight decay**. Các optimizer thực tế còn có lựa chọn backend, state và quy tắc cập nhật khác; muốn đối chiếu chính xác phải đặt cùng toàn bộ tham số.

### 7.3. Dùng optimizer PyTorch chuẩn

~~~python
import torch

model = torch.nn.Sequential(
    torch.nn.Linear(12, 32),
    torch.nn.ReLU(),
    torch.nn.Linear(32, 2),
)

# Chọn một trong hai optimizer cho mỗi run, không cập nhật cùng model bằng cả hai.
optimizer_adagrad = torch.optim.Adagrad(
    model.parameters(),
    lr=0.01,
    lr_decay=0.0,
    weight_decay=0.0,
    initial_accumulator_value=0.0,
    eps=1e-10,
)

# Khi thử RMSProp, nên tạo model/run mới cùng khởi tạo để so sánh công bằng.
optimizer_rmsprop = torch.optim.RMSprop(
    model.parameters(),
    lr=0.001,
    alpha=0.99,     # alpha trong API là rho của công thức EMA
    eps=1e-8,
    momentum=0.0,
    centered=False,
    weight_decay=0.0,
)
~~~

Đoạn trên chỉ minh họa **cách khởi tạo API**, không phải một vòng lặp huấn luyện đồng thời cả hai optimizer. Các giá trị learning rate là cấu hình thử nghiệm, chưa được tối ưu; nếu muốn so sánh thực tế hãy chạy **hai model riêng** có tham số khởi tạo giống nhau.

### 7.4. So khớp từng bước với implementation thư viện

Khi muốn tự kiểm tra công thức, có thể dùng một tham số vector nhỏ và đưa gradient được chỉ định vào optimizer thay vì chạy mô hình lớn:

~~~python
import torch

gradients = [
    torch.tensor([2.0, 0.5], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
    torch.tensor([2.0, 0.1], dtype=torch.float64),
]

# --- Adagrad: so công thức thủ công với optimizer PyTorch ---
p = torch.nn.Parameter(torch.tensor([1.0, 1.0], dtype=torch.float64))
opt = torch.optim.Adagrad(
    [p], lr=0.1, lr_decay=0.0, weight_decay=0.0,
    initial_accumulator_value=0.0, eps=1e-10,
)
manual = p.detach().clone()
s = torch.zeros_like(manual)

for g in gradients:
    p.grad = g.clone()
    s += g.square()
    manual -= 0.1 * g / (s.sqrt() + 1e-10)
    opt.step()

torch.testing.assert_close(p.detach(), manual, rtol=1e-12, atol=1e-12)

# --- RMSProp: không momentum, không centered, không weight decay ---
q = torch.nn.Parameter(torch.tensor([1.0, 1.0], dtype=torch.float64))
rms = torch.optim.RMSprop(
    [q], lr=0.1, alpha=0.9, eps=1e-8,
    momentum=0.0, centered=False, weight_decay=0.0,
)
manual_rms = q.detach().clone()
v = torch.zeros_like(manual_rms)

for g in gradients:
    q.grad = g.clone()
    v = 0.9 * v + 0.1 * g.square()
    manual_rms -= 0.1 * g / (v.sqrt() + 1e-8)
    rms.step()

torch.testing.assert_close(q.detach(), manual_rms, rtol=1e-12, atol=1e-12)
print("Cả hai chuỗi cập nhật khớp công thức giản lược.")
~~~

Đoạn mã trên là ví dụ **kiểm thử công thức**: gradient đã được cho sẵn. Trong huấn luyện thật, gradient được tạo bởi `loss.backward()`, và optimizer chỉ cập nhật sau khi gradient đã được tính.

## 8. Gắn optimizer vào vòng lặp huấn luyện

Một vòng lặp huấn luyện cơ bản với dữ liệu phân loại nhị phân tổng hợp:

~~~python
import copy
import torch
import torch.nn.functional as F
from torch import nn

torch.manual_seed(17)

# Dữ liệu tổng hợp, 12 đặc trưng; nhãn phụ thuộc tổ hợp tuyến tính có nhiễu.
features = torch.randn(384, 12)
true_w = torch.randn(12)
scores = features @ true_w + 0.2 * torch.randn(384)
targets = (scores > 0).float().unsqueeze(1)

train_x, val_x = features[:256], features[256:]
train_y, val_y = targets[:256], targets[256:]

base_model = nn.Sequential(
    nn.Linear(12, 24),
    nn.ReLU(),
    nn.Linear(24, 1),
)

def train_one_run(name, optimizer_factory, epochs=12):
    model = copy.deepcopy(base_model)  # Cùng tham số ban đầu cho các run.
    optimizer = optimizer_factory(model.parameters())
    order_generator = torch.Generator().manual_seed(2026)
    history = []

    for epoch in range(1, epochs + 1):
        model.train()
        indices = torch.randperm(
            len(train_y), generator=order_generator
        )

        total_loss = 0.0
        for batch_ids in indices.split(32):
            batch_x, batch_y = train_x[batch_ids], train_y[batch_ids]

            optimizer.zero_grad(set_to_none=True)
            logits = model(batch_x)
            loss = F.binary_cross_entropy_with_logits(logits, batch_y)
            loss.backward()
            optimizer.step()

            # Trung bình loss epoch theo số mẫu.
            total_loss += loss.detach().item() * len(batch_ids)

        model.eval()
        with torch.inference_mode():
            val_logits = model(val_x)
            val_loss = F.binary_cross_entropy_with_logits(
                val_logits, val_y
            ).item()
            val_accuracy = (
                (val_logits >= 0).float() == val_y
            ).float().mean().item()

        record = {
            "epoch": epoch,
            "train_loss": total_loss / len(train_y),
            "val_loss": val_loss,
            "val_accuracy": val_accuracy,
        }
        history.append(record)

    print(name, history[-1])
    return history

history_adagrad = train_one_run(
    "Adagrad",
    lambda p: torch.optim.Adagrad(p, lr=0.03),
)
history_rmsprop = train_one_run(
    "RMSProp",
    lambda p: torch.optim.RMSprop(p, lr=0.003, alpha=0.99),
)
~~~

Đây là thí nghiệm **minh họa**, không phải bằng chứng một optimizer tốt hơn. Hai learning rate được chọn khác nhau để tránh coi chúng như cùng một thang hiệu dụng. Muốn kết luận, phải chạy nhiều learning rate cho **mỗi optimizer**, nhiều seed, cùng ngân sách và đánh giá trên tập phù hợp.

**Quy tắc thực thi:** không tái sử dụng trạng thái optimizer từ run này cho run khác. `copy.deepcopy(base_model)` tạo bản sao khởi tạo giống nhau; mỗi `optimizer_factory` được gọi sau khi tạo model mới.

### 8.1. Theo dõi gì trong mỗi run?

Ít nhất nên lưu:

- Loss train/validation theo **bước cập nhật** hoặc epoch có cùng định nghĩa.
- Learning rate danh nghĩa và learning-rate schedule.
- Gradient norm, phân phối gradient và các giá trị NaN/Inf nếu có.
- Một số thống kê trạng thái \(s_t\) hoặc learning rate hiệu dụng ở lớp đại diện.
- Accuracy/F1 hoặc metric phù hợp với nhiệm vụ trên tập validation.
- Seed, batch size, dữ liệu và cách chia, kiến trúc, số bước, checkpoint, phiên bản thư viện.

Adagrad có thể đạt loss thấp rất sớm rồi tiến chậm; RMSProp có thể phản ứng nhanh hơn khi gradient đổi thang. Đó chỉ là **giả thuyết để kiểm tra bằng đường cong và metric**, không phải kết luận sẵn cho mọi mô hình.

## 9. RMSProp có momentum và centered RMSProp

Các công thức trước mô tả **RMSProp cơ bản**. Trong thực tế, tùy chọn momentum hoặc centered mode có thể khiến quy tắc cập nhật khác.

### 9.1. Momentum trong RMSProp

Một biến thể duy trì buffer \(m_t\):

\[
m_t=\beta m_{t-1}+
\frac{g_t}{\sqrt{s_t}+\varepsilon},
\]

\[
\theta_t=\theta_{t-1}-\eta m_t.
\]

Với \(\beta\in[0,1)\), buffer giữ một phần hướng cập nhật trước đó, có thể làm mượt dao động và tăng quán tính theo những hướng nhất quán. Công thức này là một cách thường dùng để mô tả **RMSProp với momentum** theo quy tắc mà learning rate được nhân ở bước cuối; cần kiểm tra tài liệu của đúng framework khi so sánh các biến thể.

Momentum không chỉ làm thay đổi bước học hiệu dụng của từng tọa độ; nó còn thay đổi **động lực theo thời gian**, vì cập nhật phụ thuộc hướng của gradient đã chuẩn hóa ở các bước trước.

### 9.2. Centered RMSProp

Một biến thể theo dõi cả trung bình gradient:

\[
\mu_t=\rho\mu_{t-1}+(1-\rho)g_t,
\]

và dùng đại lượng xấp xỉ phương sai:

\[
v_t=s_t-\mu_t^2.
\]

Cập nhật theo hướng:

\[
\theta_t=\theta_{t-1}-
\eta\frac{g_t}{\sqrt{v_t}+\varepsilon}.
\]

Ý tưởng là chuẩn hóa theo **độ biến thiên quanh trung bình**, thay vì chỉ theo bình phương gradient. Centered mode cần thêm trạng thái, có chi phí bộ nhớ và tính toán hơn RMSProp cơ bản. Trong thực tế, thuật toán dùng cơ chế ổn định số phù hợp khi ước lượng phương sai gần 0.

Trong PyTorch, tham số `centered=True` bật biến thể này; `centered=False` là cấu hình cơ bản thường được dùng khi học công thức.

### 9.3. Weight decay và regularization

Một số optimizer thực hiện **weight decay dạng cộng vào gradient**:

\[
\tilde{\mathbf g}_t
=\mathbf g_t+\lambda\boldsymbol\theta_{t-1}.
\]

Trong cách này, thống kê \(s_t\) có thể được cập nhật từ **gradient đã cộng thành phần regularization**, chứ không chỉ gradient data loss. Nó khác với **decoupled weight decay**, nơi bước thu nhỏ tham số được tách khỏi bước gradient đã chuẩn hóa.

Khi nói “RMSProp dùng weight decay” hoặc “Adagrad có weight decay”, cần ghi rõ triển khai và giá trị tham số. So sánh optimizer với các lựa chọn weight decay khác nhau có thể làm sai câu trả lời về tác dụng riêng của cơ chế learning rate thích nghi.

## 10. Tương tác với clipping, mixed precision và learning-rate schedule

### 10.1. Gradient clipping

Gradient clipping có thể hạn chế norm của gradient trước khi cập nhật:

\[
\mathbf g_t^{\mathrm{clip}}=
\mathbf g_t\min\left(1,\frac{c}{\|\mathbf g_t\|_2}\right),
\]

với \(c>0\) và \(\|\mathbf g_t\|_2>0\); khi gradient bằng 0 ta giữ nguyên 0.

Nếu clipping được thực hiện trước optimizer step, Adagrad/RMSProp dùng **gradient đã clip** để cập nhật cả tham số và trạng thái \(s_t\). Vì vậy clipping có thể thay đổi lịch sử mà optimizer ghi nhớ, không chỉ cắt một bước quá lớn.

Ví dụ PyTorch:

~~~python
optimizer.zero_grad(set_to_none=True)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Đoạn mã này giả định `model`, `loss` và `optimizer` tồn tại trong vòng lặp. Không cần clipping cho mọi mô hình; nên đánh giá qua dấu hiệu gradient exploding hoặc bất ổn.

### 10.2. Mixed precision

Với số học độ chính xác thấp, gradient hoặc bộ tích lũy có thể gặp underflow/overflow nếu thang giá trị không phù hợp. Khi dùng mixed precision và gradient scaling, cần **unscale gradient trước clipping** và xử lý các bước optimizer theo đúng API mixed-precision đang dùng.

Một số hệ thống giữ trạng thái optimizer ở độ chính xác cao hơn tính toán forward để ổn định. Không nên giả định mọi dtype hay backend có độ ổn định tương đương.

### 10.3. Schedule vẫn có thể cần thiết

Adaptive learning rate theo tọa độ **không thay thế** một schedule của learning rate toàn cục.

Giả sử scheduler giảm \(\eta_t\) theo thời gian:

\[
\theta_{t,i}=
\theta_{t-1,i}
-\frac{\eta_t}{\sqrt{s_{t,i}}+\varepsilon}g_{t,i}.
\]

Khi đó tốc độ học hiệu dụng phụ thuộc **cả \(\eta_t\) lẫn \(s_{t,i}\)**. Một optimizer thích nghi vẫn có thể hưởng lợi từ warmup, giảm learning rate hoặc lịch khác, tùy kiến trúc và nhiệm vụ. Nếu so sánh Adagrad với RMSProp, nên ghi rõ có dùng schedule hay không.

## 11. Ứng dụng theo loại dữ liệu và mạng nơ-ron

Cơ chế tối ưu giống nhau ở mức tensor tham số, nhưng phân phối gradient có thể khác theo kiến trúc và đặc trưng dữ liệu:

| Bài toán | Vì sao gradient có thể không đồng đều? | Điều cần kiểm tra khi dùng adaptive optimizer |
|---|---|---|
| **Ảnh / CNN** | Nhiều tầng tích chập có thang activation, gradient và tần suất cập nhật khác nhau. | Loss, gradient norm theo tầng, tác động của chuẩn hóa, batch size và augmentation. |
| **Âm thanh** | Độ dài tín hiệu, biên độ đầu vào, miền tần số và padding ảnh hưởng gradient. | Chuẩn hóa đặc trưng, masking, gradient qua encoder và lịch học. |
| **Văn bản / embedding** | Token hiếm và phổ biến có tần suất xuất hiện rất khác nhau. | Hỗ trợ sparse gradients, thống kê cập nhật embedding, chất lượng trên token hiếm. |
| **Transformer / attention** | Các projection, embedding, layer normalization và head có thống kê gradient khác nhau. | Khả năng ổn định, warmup, memory và các baseline optimizer khác. |
| **Chuỗi thời gian** | Mùa vụ và thay đổi độ biến thiên theo thời gian có thể làm gradient đổi thang. | Drift dữ liệu, loss theo horizon, gradient clipping và chính sách cập nhật. |
| **Đồ thị / GNN** | Phân phối bậc nút và tần suất xuất hiện nút/cạnh không đều. | Gradient theo embedding và tầng message passing; đánh giá theo loại nút/cạnh. |

Không nên chuyển nguyên cấu hình từ một loại dữ liệu sang loại khác chỉ vì cùng dùng RMSProp hoặc Adagrad. Cần kiểm tra **định nghĩa loss**, cách lấy minibatch, độ dài chuỗi, số phần tử hợp lệ và phân phối tham số được cập nhật.

### 11.1. Gradient thưa và trạng thái optimizer

Khi một tham số có gradient bằng 0 ở nhiều bước, Adagrad vẫn giữ tổng bình phương cũ của tọa độ ấy; RMSProp tiếp tục làm thống kê bình phương giảm theo hệ số \(\rho\) nếu xử lý các bước gradient bằng 0.

Tuy nhiên, cần phân biệt:

- **Gradient bằng 0** được biểu diễn trong một tensor dense.
- **Gradient `None`** vì tham số không được dùng hoặc chưa backward.
- **Gradient tensor sparse** do một số phép tra cứu embedding tạo ra.

Các dạng này có thể được xử lý khác nhau bởi từng optimizer và backend. Trước khi dùng embedding rất lớn, nên kiểm tra optimizer có hỗ trợ gradient sparse hay không, đồng thời đánh giá chi phí bộ nhớ của trạng thái theo từng tham số.

### 11.2. Đổi dữ liệu, đổi mô hình và tiếp tục từ checkpoint

Nếu tiếp tục huấn luyện từ checkpoint, việc **khôi phục cả optimizer state** có thể quan trọng như khôi phục trọng số mô hình. Trạng thái \(s_t\) phản ánh lịch sử gradient đã thấy, ảnh hưởng đến bước cập nhật kế tiếp.

Nếu chỉ tải trọng số nhưng khởi tạo optimizer mới, Adagrad sẽ mất bộ tích lũy quá khứ, còn RMSProp bắt đầu lại trung bình trượt. Kết quả cập nhật có thể khác ngay cả khi learning rate và dữ liệu hiện tại không đổi.

Không nên xóa trạng thái optimizer tùy tiện để “làm mới tốc độ học” mà không xem đó là **thay đổi cấu hình thực nghiệm**.

## 12. Thiết kế thí nghiệm so sánh optimizer công bằng

Một kết luận như “RMSProp tốt hơn Adagrad” chỉ có ý nghĩa trong điều kiện đo đã xác định. Ví dụ trên một mạng phân loại ảnh, ta có thể so sánh:

- Chất lượng trên validation (accuracy, macro-F1, CE hoặc metric phù hợp).
- Tốc độ hội tụ tính theo **bước optimizer** và **thời gian thực**.
- Tính ổn định qua nhiều seed, số lần NaN/Inf và độ biến thiên giữa run.
- Bộ nhớ dùng cho optimizer state và throughput.
- Khả năng tổng quát hóa khi test trên dữ liệu có cùng quy tắc xử lý.

### 12.1. Giao thức tối thiểu

1. **Cố định dữ liệu và chia tập.** Cùng dataset version, preprocessing, train/validation/test split và định nghĩa metric.
2. **Cố định kiến trúc cơ sở.** Cùng số lớp, trọng số khởi tạo ban đầu, loss và batch size trong thử nghiệm đối chiếu.
3. **Tuning mỗi optimizer riêng.** Mỗi optimizer có thang learning rate khác nhau, nên chạy một dải \(\eta\) tương ứng; với RMSProp có thể thử thêm \(\rho\) nếu ngân sách cho phép.
4. **Ghi chi phí tuning.** Nếu một optimizer được thử nhiều cấu hình hơn, cần nêu rõ để tránh kết luận thiếu công bằng.
5. **Dùng cùng ngân sách.** Cùng số bước hoặc số mẫu/token đã xử lý; khi so tốc độ, thêm thời gian và phần cứng.
6. **Chạy nhiều seed.** Báo trung bình và độ phân tán của metric, không chỉ run tốt nhất.
7. **Chọn checkpoint trên validation**, sau đó đánh giá test theo quy tắc đã chốt; không sử dụng test để liên tục chọn hyperparameter.

### 12.2. Nên đọc đường cong nào?

| Đồ thị | Câu hỏi |
|---|---|
| Train loss theo bước | Optimizer giảm objective nhanh đến đâu? Có dao động mạnh không? |
| Validation loss và metric | Hội tụ nhanh có chuyển thành tổng quát hóa tốt không? |
| Gradient norm | Có gradient exploding, tiêu biến hoặc bước dữ liệu bất thường? |
| Learning rate danh nghĩa | Schedule có khiến kết quả khác nhau không? |
| Histogram/statistic của \(s_t\) | Trạng thái thích nghi của một số lớp đại diện đang tăng hay thay đổi ra sao? |
| Throughput, bộ nhớ | Chi phí đổi lấy hiệu năng của optimizer và trạng thái là bao nhiêu? |

Với Adagrad, bộ tích lũy lớn lên không nhất thiết là lỗi. Với RMSProp, thống kê giảm ở một số tọa độ không nhất thiết là “mất ký ức có hại”. Cần diễn giải cùng gradient, loss và chất lượng trên dữ liệu đánh giá.

## 13. Những sai lầm thường gặp

| Sai lầm / hiện tượng | Hậu quả | Cách kiểm tra và sửa |
|---|---|---|
| Nhầm learning rate danh nghĩa với hiệu dụng | Đọc sai độ lớn cập nhật theo từng tham số | Xem \(\eta/(\sqrt{s_t}+\varepsilon)\) và gradient thực. |
| Cho rằng Adagrad và RMSProp đều tích lũy mãi | Không giải thích được khi RMSProp tăng hệ số hiệu dụng | Phân biệt tổng bình phương với EMA. |
| Bỏ \(\varepsilon\) trong code thực tế | Dễ chia 0 hoặc bước cập nhật bất ổn | Dùng epsilon phù hợp với optimizer, dtype và thang gradient. |
| Dùng công thức epsilon khác thư viện | Kết quả đối chiếu lệch ở những gradient nhỏ | Kiểm tra đặt epsilon trong/ngoài căn. |
| Dùng cùng learning rate để so mọi optimizer và kết luận ngay | Thử nghiệm thiên lệch, có thể phân kỳ chỉ vì thang \(\eta\) | Tuning mỗi optimizer trên validation với ngân sách tương đương. |
| Quên `zero_grad()` | Gradient bị tích lũy ngoài ý muốn, làm thay đổi \(s_t\) | Xóa gradient trước lần cập nhật mới, trừ khi chủ động accumulation. |
| Dùng `optimizer.step()` trước `backward()` | Không có gradient hiện tại để cập nhật | Thứ tự chuẩn: zero_grad → forward → backward → step. |
| So code thủ công với optimizer có momentum/weight decay mặc định khác | Công thức không khớp | Đặt tất cả tùy chọn cùng giá trị khi kiểm thử. |
| Quên lưu optimizer state trong checkpoint | Bước cập nhật sau khi resume khác dự kiến | Lưu và tải `optimizer.state_dict()` cùng checkpoint và metadata. |
| Lấy gradient norm của một tham số để kết luận toàn mạng | Bỏ sót sự cố tại các lớp khác | Ghi gradient theo layer và toàn mô hình ở tần suất phù hợp. |
| Gradient rất lớn nhưng chỉ giảm epsilon | Có thể che dấu nguyên nhân vấn đề | Kiểm tra scale dữ liệu, loss, learning rate, clipping và NaN/Inf. |
| Chỉ xem train loss | Không biết mô hình tổng quát hóa ra sao | Theo dõi validation metric, overfitting và nhiều seed. |
| So biểu đồ theo epoch khi batch size khác | Một epoch có số bước và chi phí khác | Thêm số optimizer step, số mẫu/token và thời gian thực. |

## 14. Bài tập thực hành

**Bài 1 — SGD và Adagrad một chiều.** Cho \(\theta_0=1\), gradient giả định liên tục là \(g_1=g_2=g_3=2\), learning rate \(\eta=0.1\). Tính \(\theta_1,\theta_2,\theta_3\) với SGD không momentum và Adagrad. Trong Adagrad, dùng \(s_0=0,\varepsilon=0\) chỉ để tính tay vì các mẫu số đều dương. So sánh độ lớn bước cập nhật.

**Bài 2 — Adagrad hai tọa độ.** Cho \(s_0=(0,0)\), \(\eta=0.2\), \(\varepsilon=0\), gradient \(\mathbf g_1=(3,1)\) và \(\mathbf g_2=(0,1)\). Tính \(s_1,s_2\) và vector cập nhật ở từng bước. Vì sao tọa độ đầu tiên không đổi tại bước 2?

**Bài 3 — RMSProp một chiều.** Cho \(g_1=2,g_2=0\), \(\rho=0.5\), \(s_0=0\), \(\eta=0.1\), \(\varepsilon=0\) khi mẫu số dương. Tính \(s_1,s_2\), các hệ số hiệu dụng và bước cập nhật. Tại bước có gradient 0, tham số có thay đổi không nếu không dùng momentum?

**Bài 4 — So sánh ký ức.** Nếu một gradient có độ lớn 5 chỉ xuất hiện ở bước 1 rồi bằng 0 trong nhiều bước tiếp theo, trạng thái \(s_t\) của Adagrad và RMSProp thay đổi thế nào? Thuật toán nào có thể “quên” tác động của gradient lớn ở bước đầu?

**Bài 5 — Epsilon.** Với gradient \(g=10^{-6}\), \(s=10^{-12}\), \(\eta=0.01\), hãy tính xấp xỉ độ lớn cập nhật khi \(\varepsilon=10^{-8}\) và \(\varepsilon=10^{-3}\) trong công thức \(\eta g/(\sqrt s+\varepsilon)\). Vì sao cùng một \(\eta\) nhưng epsilon thay đổi có thể tác động rõ?

**Bài 6 — Chọn optimizer.** Một mô hình embedding văn bản có phần lớn token hiếm, còn một mạng dự báo chuỗi thời gian hoạt động khi dữ liệu thay đổi theo mùa. Từ trực giác Adagrad/RMSProp, bạn sẽ đưa ra giả thuyết thử nghiệm nào cho mỗi trường hợp? Cần những chỉ số và điều kiện nào để kiểm tra giả thuyết?

**Bài 7 — Kiểm tra code.** Đoạn mã sau có gì sai nếu mục tiêu là RMSProp với \(\rho=0.9\) và không momentum?

~~~python
state = 0.9 * state + gradient.square()
parameter -= lr * gradient / (state.sqrt() + eps)
~~~

Hãy sửa quy tắc cập nhật state và giải thích tác động của lỗi.

**Bài 8 — So sánh optimizer công bằng.** Hai run dùng cùng CNN và dữ liệu ảnh. Run A dùng Adagrad với \(\eta=0.01\), train 10 epoch; run B dùng RMSProp với \(\eta=0.01\), train 30 epoch, chọn checkpoint tốt nhất từ validation. Có thể kết luận RMSProp tốt hơn nếu val accuracy của B cao hơn không? Hãy đề xuất giao thức tối thiểu.

<details>
<summary>Gợi ý đáp án và đối chiếu</summary>

1. SGD: \(\theta_1=0.8,\theta_2=0.6,\theta_3=0.4\). Adagrad có các tổng bình phương \(4,8,12\); bước giảm lần lượt \(0.1,0.1/\sqrt2\approx0.07071,0.1/\sqrt3\approx0.05774\). Vì vậy \(\theta_1=0.9,\theta_2\approx0.82929,\theta_3\approx0.77155\). Adagrad giảm độ lớn bước dù gradient giữ nguyên.
2. \(s_1=(9,1)\), \(s_2=(9,2)\). Bước 1 cập nhật \(\Delta\theta_1=(-0.2,-0.2)\); bước 2 \(\Delta\theta_2=(0,-0.2/\sqrt2)\approx(0,-0.14142)\). Tọa độ thứ nhất không đổi tại bước 2 vì \(g_{2,1}=0\), dù bộ tích lũy cũ vẫn bằng 9.
3. \(s_1=0.5\cdot0+0.5\cdot4=2\), \(s_2=0.5\cdot2+0.5\cdot0=1\). Learning rate hiệu dụng \(0.1/\sqrt2\approx0.07071\) ở bước 1 và \(0.1\) ở bước 2; cập nhật \(-0.14142\) rồi \(0\) vì gradient bước 2 bằng 0. Không momentum thì tham số không đổi ở bước 2.
4. Với Adagrad, \(s_1=25\), và nếu tất cả gradient sau bằng 0 thì \(s_t\) tiếp tục bằng 25. RMSProp có \(s_1=(1-\rho)25\), sau đó \(s_t=\rho^{t-1}s_1\), tiến về 0. RMSProp quên dần gradient cũ; Adagrad không.
5. Vì \(\sqrt s=10^{-6}\), với \(\varepsilon=10^{-8}\), độ lớn cập nhật khoảng \(0.01\times10^{-6}/(1.01\times10^{-6})\approx0.009901\). Với \(\varepsilon=10^{-3}\), cập nhật khoảng \(0.01\times10^{-6}/0.001001\approx9.99\times10^{-6}\). Epsilon có thể chi phối khi lớn hơn căn của thống kê gradient.
6. Có thể giả thuyết Adagrad phù hợp với embedding gradient thưa và RMSProp thích ứng nhanh hơn khi thang gradient thay đổi. Tuy nhiên cần kiểm tra hỗ trợ sparse gradient, validation metric theo nhóm hiếm/mùa, thời gian hội tụ, bộ nhớ, learning rate đã tuning và nhiều seed. Không thể kết luận chỉ từ loại dữ liệu.
7. Phần bình phương gradient bị thiếu hệ số \(1-\rho=0.1\). Quy tắc đúng là `state = 0.9 * state + 0.1 * gradient.square()`. Thiếu hệ số làm state lớn hơn trong cùng điều kiện và thường thu nhỏ bước cập nhật so với RMSProp được định nghĩa.
8. Chưa thể kết luận vì ngân sách 10 so với 30 epoch khác nhau và một learning rate chung không bảo đảm công bằng. Cần cùng split, khởi tạo/seed, ngân sách tính toán hoặc bước cập nhật, tuning learning rate riêng cho từng optimizer, cùng chính sách chọn checkpoint, nhiều seed và kiểm tra trên test sau khi đã chốt cấu hình.

</details>

## Tổng kết kiến thức cần nhớ

- **SGD** dùng một hệ số học chung, còn **Adagrad/RMSProp** chuẩn hóa gradient theo thống kê bình phương gradient của từng tọa độ.
- **Adagrad** cộng dồn \(g_t^2\) từ đầu, nên learning rate hiệu dụng theo tọa độ không tăng khi giữ \(\eta,\varepsilon\) cố định; hữu ích để cân nhắc với đặc trưng thưa nhưng có thể giảm bước quá mạnh.
- **RMSProp** dùng trung bình trượt mũ \(s_t=\rho s_{t-1}+(1-\rho)g_t^2\), có thể phản ứng với thay đổi gần đây và không bị tích lũy vĩnh viễn theo công thức Adagrad.
- **Epsilon, momentum, centered mode, weight decay, clipping và learning-rate schedule** ảnh hưởng công thức thực tế. Không so sánh hai optimizer nếu các lựa chọn triển khai khác nhau mà không ghi nhận.
- **PyTorch** giúp huấn luyện với `torch.optim.Adagrad` và `torch.optim.RMSprop`; vẫn cần hiểu state, thứ tự `zero_grad → backward → step` và cách lưu checkpoint.
- Kết luận một optimizer tốt hơn phải dựa trên **validation, ngân sách huấn luyện, tuning, nhiều seed và metric nhiệm vụ**, không chỉ dựa vào tên thuật toán hoặc một đường train loss.
