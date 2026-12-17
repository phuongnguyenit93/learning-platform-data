# Thay lớp feed-forward dạng dense bằng Mixture of Experts (MoE) và định tuyến từng token tới top-k chuyên gia

> **Chương:** Attention và Transformer  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vị trí của Mixture of Experts (MoE) trong Transformer và phân biệt MoE với một ensemble chạy toàn bộ mô hình.
2. Mô tả router, expert, gating score và quy trình chọn top-k chuyên gia cho từng token.
3. Tính số tham số tổng, số tham số được kích hoạt trên mỗi token và chi phí xấp xỉ của dense FFN so với MoE.
4. Phân tích load balancing, auxiliary loss, router z-loss, expert capacity và token overflow.
5. Hiểu các lựa chọn token-choice, expert-choice, top-1 và top-2 routing.
6. Nhận diện chi phí truyền token giữa thiết bị trong expert parallelism và lý do MoE không luôn nhanh hơn dense FFN.
7. Cài đặt một MoE top-k đơn giản bằng PyTorch và tích hợp auxiliary loss vào quá trình huấn luyện.
8. Thiết kế benchmark công bằng về chất lượng, throughput, latency, memory và mức sử dụng expert.

## 1. Vì sao thay dense FFN bằng Mixture of Experts?

Một Transformer block tiêu chuẩn thường gồm hai phần lớn:

- **Self-attention:** trộn thông tin giữa các token trong chuỗi.
- **Feed-forward network (FFN):** biến đổi biểu diễn của từng token qua các tầng tuyến tính và phi tuyến.

Với biểu diễn đầu vào \(x_t\) của token \(t\), FFN dense áp dụng cùng một hàm cho mọi token:

\[
\operatorname{FFN}(x_t)=W_2\,\phi(W_1x_t+b_1)+b_2.
\]

Mỗi token đều đi qua cùng ma trận \(W_1,W_2\). Khi tăng kích thước FFN, số tham số và lượng phép tính tăng theo, dù không phải mọi token đều cần cùng một kiểu biến đổi.

**Mixture of Experts (MoE)** thay một FFN dense bằng nhiều FFN con gọi là **experts** và một **router**. Router xem biểu diễn của từng token rồi chọn một số expert phù hợp. Với top-k routing, mỗi token chỉ được gửi tới tối đa \(k\) expert thay vì chạy qua tất cả \(E\) expert.

Điểm hấp dẫn của MoE là có thể tăng mạnh số tham số lưu trữ trong khi giữ số expert được kích hoạt cho mỗi token ở mức nhỏ. Đây là cách tăng capacity của mô hình với mức tính toán trên mỗi token thấp hơn so với việc chạy tất cả expert.

Tuy nhiên, MoE không phải phép tăng tốc miễn phí:

- Toàn bộ trọng số expert vẫn phải được lưu ở đâu đó.
- Router phải tính điểm và phân phối token.
- Expert có thể nằm trên thiết bị khác, cần truyền dữ liệu qua mạng.
- Phân phối token không đều làm một số expert quá tải, một số expert nhàn rỗi.
- Token vượt capacity có thể bị bỏ, chuyển tuyến hoặc xử lý theo chính sách khác.
- Việc huấn luyện router và cân bằng tải làm hệ thống phức tạp hơn.

MoE phù hợp khi mục tiêu là tăng capacity và chất lượng trong một ngân sách tính toán/token có kiểm soát, đồng thời hạ tầng đủ khả năng xử lý routing và trao đổi dữ liệu.

### 1.1. MoE khác ensemble như thế nào?

| Đặc điểm | Ensemble truyền thống | Sparse MoE |
|---|---|---|
| Thành phần con | Nhiều mô hình độc lập | Nhiều expert nằm trong một mạng |
| Mô hình nào chạy | Thường chạy nhiều/toàn bộ mô hình | Router chọn top-k expert cho mỗi token |
| Kết hợp kết quả | Trung bình/voting hoặc stacking | Gating score kết hợp output expert |
| Huấn luyện | Có thể huấn luyện riêng từng mô hình | Router và expert thường học cùng nhau |
| Chi phí suy luận | Thường tăng theo số mô hình được chạy | Phụ thuộc k, routing và dispatch |
| Mục tiêu thường gặp | Giảm phương sai, tăng độ bền | Tăng capacity với kích hoạt thưa |

MoE không đảm bảo mỗi expert tự hình thành một chuyên môn có tên gọi rõ ràng. Các expert có thể chuyên hóa theo pattern, token, miền dữ liệu hoặc vai trò ẩn; muốn khẳng định điều đó cần phân tích routing và hành vi thực tế.

### 1.2. Dense FFN và sparse FFN

Trong dense FFN, mọi token dùng cùng tham số:

\[
y_t=\operatorname{FFN}(x_t).
\]

Trong MoE, token \(t\) có tập expert được chọn \(\mathcal S_t\):

\[
y_t=\sum_{e\in\mathcal S_t}g_{t,e}E_e(x_t),
\qquad |\mathcal S_t|=k.
\]

Ở đây:

- \(E_e\): expert thứ \(e\), thường có kiến trúc FFN.
- \(g_{t,e}\): trọng số gating của expert \(e\) cho token \(t\).
- \(\mathcal S_t\): tập chỉ số expert được router chọn.
- \(k\): số expert tối đa được kích hoạt cho mỗi token.
- \(E\): tổng số expert trong layer.

Nếu \(k\ll E\), mỗi token chỉ sử dụng một phần nhỏ tổng capacity.

## 2. MoE nằm ở đâu trong Transformer?

MoE thường thay **FFN sublayer** trong một số Transformer blocks. Self-attention vẫn hoạt động trên toàn bộ token theo kiến trúc đã chọn. Residual connection và normalization cũng thường được giữ lại.

Một block Pre-Norm minh họa:

~~~mermaid
flowchart TD
    A["Input tokens X"] --> B["LayerNorm"]
    B --> C["Multi-head self-attention"]
    C --> D["Residual add"]
    A --> D
    D --> E["LayerNorm"]
    E --> F["Router: score từng token"]
    F --> G["Top-k expert selection"]
    G --> H["Dispatch token tới expert"]
    H --> I["Expert FFN"]
    I --> J["Combine theo gating weights"]
    J --> K["Residual add"]
    D --> K
    K --> L["Output tokens"]
~~~

Ở block dense, bước router/dispatch/expert/combine được thay bằng một FFN chung.

### 2.1. Không nhất thiết mọi Transformer layer đều là MoE

Một mô hình có thể:

- Giữ một số layer đầu dense để xử lý biểu diễn ban đầu.
- Thay FFN ở các layer giữa hoặc sâu bằng MoE.
- Xen kẽ dense FFN và MoE layer.
- Dùng dense layer ở output hoặc các thành phần đặc biệt.

Việc chọn layer nào thành MoE là quyết định kiến trúc. MoE layer ở nhiều vị trí có thể tăng capacity, nhưng cũng làm tăng routing và communication overhead.

### 2.2. Attention và MoE xử lý hai khía cạnh khác nhau

Self-attention cho phép token trao đổi thông tin với token khác. Expert FFN biến đổi từng token theo một nhánh chuyên biệt được router chọn.

MoE routing thường được thực hiện độc lập theo token sau khi token đã có contextual representation từ attention. Vì vậy, router có thể dựa vào ngữ cảnh toàn chuỗi đã được attention tổng hợp, dù bản thân phép routing là token-wise.

### 2.3. Padding token cần được xử lý riêng

Trong batch có chuỗi độ dài khác nhau, một số vị trí là padding. Không nên để padding token tham gia thống kê load balancing như token thật nếu mục tiêu là cân bằng tải trên nội dung có ý nghĩa.

Production implementation thường truyền attention mask hoặc valid-token mask tới MoE layer để:

- Không dispatch padding token tới expert.
- Không tính padding vào importance/load.
- Khôi phục output padding theo quy ước của model.
- Bảo đảm các phép combine giữ đúng thứ tự token.

Ví dụ PyTorch ở bài này minh họa routing trên tensor không có padding mask để tập trung vào cơ chế cốt lõi.

## 3. FFN dense làm mốc tham chiếu

Một FFN hai tầng thường có dạng:

\[
\operatorname{FFN}(x)=W_2\,\operatorname{GELU}(W_1x+b_1)+b_2.
\]

Với:

- \(d\): model dimension.
- \(d_{\mathrm{ff}}\): hidden dimension bên trong FFN.
- \(W_1\in\mathbb R^{d_{\mathrm{ff}}\times d}\).
- \(W_2\in\mathbb R^{d\times d_{\mathrm{ff}}}\).

Nếu có bias ở cả hai linear layers, số tham số:

\[
\boxed{
P_{\mathrm{dense}}
=dd_{\mathrm{ff}}+d_{\mathrm{ff}}
+d_{\mathrm{ff}}d+d
=2dd_{\mathrm{ff}}+d_{\mathrm{ff}}+d.
}
\]

Nếu bỏ bias, số tham số là \(2dd_{\mathrm{ff}}\).

### 3.1. Ví dụ

Cho \(d=512\), \(d_{\mathrm{ff}}=2048\), bias bật:

\[
P_{\mathrm{dense}}
=2(512)(2048)+2048+512
=2.099.712.
\]

Đây là số tham số của một FFN dense, chưa tính attention, embedding, normalization hay các phần khác của Transformer block.

### 3.2. FFN kiểu SwiGLU

Một số Transformer dùng gated FFN như SwiGLU, có ba phép chiếu tuyến tính chính:

\[
\operatorname{SwiGLU}(x)
=W_2\left(\operatorname{SiLU}(W_1x)\odot W_3x\right).
\]

Nếu cả ba phép chiếu có kích thước tương ứng \(d\leftrightarrow d_{\mathrm{ff}}\), số trọng số xấp xỉ \(3dd_{\mathrm{ff}}\), cộng bias nếu bật. Vì vậy, khi tính MoE cho mô hình SwiGLU, phải dùng đúng số tham số của expert SwiGLU, không áp công thức FFN hai tầng một cách máy móc.

Trong bài này, các phép tính ví dụ dùng FFN hai tầng để dễ đối chiếu.

## 4. Router và gating score

Router là một phép chiếu tuyến tính từ biểu diễn token sang \(E\) điểm expert:

\[
s_t=W_r x_t+b_r,
\]

với \(W_r\in\mathbb R^{E\times d}\), \(b_r\in\mathbb R^E\).

Sau đó chuyển điểm thành xác suất:

\[
p_{t,e}=
\frac{\exp(s_{t,e})}
{\sum_{j=1}^{E}\exp(s_{t,j})}.
\]

Mỗi token có một phân phối routing trên E expert. Router chọn expert có điểm cao nhất hoặc top-k điểm cao nhất.

### 4.1. Router học gì?

Router được tối ưu cùng mô hình để phân phối token đến expert sao cho task loss giảm, thường kèm các loss phụ để tránh tải lệch. Nó không nhận nhãn chuyên môn kiểu “expert 1 xử lý danh từ” nếu ta không thiết kế thêm supervision như vậy.

Trong huấn luyện, router học một phép phân chia token dựa trên biểu diễn và tín hiệu gradient từ output expert cùng auxiliary losses.

### 4.2. Top-k selection

Tập expert được chọn:

\[
\mathcal S_t=\operatorname{TopK}(p_t,k).
\]

Có thể dùng điểm \(s_t\) hoặc xác suất \(p_t\) để lấy top-k vì softmax giữ nguyên thứ tự.

Một cách định nghĩa gating:

\[
g_{t,e}=
\begin{cases}
p_{t,e},& e\in\mathcal S_t\\
0,& e\notin\mathcal S_t.
\end{cases}
\]

Output MoE:

\[
\boxed{
\operatorname{MoE}(x_t)=
\sum_{e=1}^{E}g_{t,e}E_e(x_t).
}
\]

Chỉ expert được chọn mới cần tính \(E_e(x_t)\). Những expert khác không xử lý token đó.

Một số triển khai chuẩn hóa lại top-k weights để tổng bằng 1; một số giữ nguyên xác suất từ softmax trên toàn bộ E expert. Hai lựa chọn làm thay đổi scale output và gradient của router. Phải ghi rõ quy ước khi tái lập.

### 4.3. Top-1 và top-2

- **Top-1:** mỗi token được gửi tới một expert. Chi phí expert thấp, routing thưa rõ rệt, nhưng phụ thuộc mạnh vào expert được chọn.
- **Top-2:** mỗi token được gửi tới hai expert và kết hợp output. Tăng chi phí tính toán/communication, nhưng có thể tăng tính linh hoạt và giảm rủi ro một expert đơn lẻ xử lý không tốt.
- **Top-k lớn hơn:** tăng số expert tham gia, tiến gần dense mixture hơn về compute; chi phí tăng theo k.

Không có giá trị k tối ưu chung. Cần cân bằng chất lượng, tải, memory, communication và latency.

## 5. Ví dụ top-k bằng tay

Giả sử router có \(E=4\) expert. Một token có xác suất:

\[
p_t=[0{,}10,\ 0{,}55,\ 0{,}25,\ 0{,}10].
\]

Với \(k=2\), router chọn expert 2 và expert 3 (đánh số từ 1), có gating weights 0,55 và 0,25 nếu giữ xác suất softmax ban đầu.

Output:

\[
y_t=0{,}55E_2(x_t)+0{,}25E_3(x_t).
\]

Expert 1 và 4 không xử lý token này.

Nếu chuẩn hóa lại hai gating weights:

\[
\tilde g_{t,2}=\frac{0{,}55}{0{,}80}=0{,}6875,
\qquad
\tilde g_{t,3}=\frac{0{,}25}{0{,}80}=0{,}3125.
\]

Khi đó:

\[
y_t=0{,}6875E_2(x_t)+0{,}3125E_3(x_t).
\]

Cả hai quy ước đều có thể xuất hiện trong implementation. Quy ước thứ nhất giữ lại độ tin cậy tuyệt đối của top-k so với toàn bộ expert; quy ước thứ hai chỉ biểu diễn tỷ trọng tương đối giữa các expert được chọn.

### 5.1. Vì sao không chạy tất cả expert rồi nhân xác suất?

Nếu tính output của toàn bộ E expert rồi nhân các expert không được chọn với 0, ta vẫn phải trả chi phí forward của mọi expert. Khi đó mô hình không còn sparse compute thực sự.

Để đạt lợi ích MoE, cần dispatch token chỉ tới expert được chọn, chạy expert trên nhóm token của nó rồi combine kết quả. Đây là lý do routing/dispatch là phần quan trọng của hệ thống, không chỉ là một phép nhân gating.

## 6. Số tham số tổng và tham số được kích hoạt

Giả sử mỗi expert là một FFN hai tầng giống nhau, có \(P_{\mathrm{expert}}\) tham số. Có \(E\) expert và router có:

\[
P_{\mathrm{router}}=dE+E
\]

nếu router là Linear có bias.

Tổng tham số của một MoE layer:

\[
\boxed{
P_{\mathrm{total}}
=E\,P_{\mathrm{expert}}+P_{\mathrm{router}}.
}
\]

Với top-k, số tham số expert được kích hoạt cho một token xấp xỉ:

\[
P_{\mathrm{active/token}}
\approx kP_{\mathrm{expert}}+P_{\mathrm{router}}.
\]

Đây là cách đếm theo tham số của nhánh được thực thi cho token; router xử lý mọi token. Nó không có nghĩa chỉ lưu các tham số active đó trong bộ nhớ. Mô hình vẫn phải lưu hoặc truy cập tất cả E expert.

### 6.1. Ví dụ so sánh dense với MoE

Dùng \(d=512\), \(d_{\mathrm{ff}}=2048\), bias bật, nên mỗi expert có:

\[
P_{\mathrm{expert}}=2.099.712.
\]

Giả sử \(E=8\), \(k=2\), router có:

\[
P_{\mathrm{router}}=512\times8+8=4.104.
\]

Tổng tham số MoE:

\[
P_{\mathrm{total}}
=8\times2.099.712+4.104
=16.801.800.
\]

Số tham số expert được kích hoạt trên mỗi token:

\[
P_{\mathrm{active/token}}
\approx2\times2.099.712+4.104
=4.203.528.
\]

So với dense FFN 2.099.712 tham số, MoE lưu khoảng 8 lần số tham số expert nhưng mỗi token chỉ kích hoạt khoảng 2 expert. Phần active expert compute gần gấp đôi dense FFN trong ví dụ top-2 này, không phải bằng 1/8 dense. Lợi ích là capacity tổng lớn hơn đáng kể so với mức compute tăng.

### 6.2. Bảng phân biệt các đại lượng

| Đại lượng | Dense FFN | MoE với E experts, top-k |
|---|---:|---:|
| Tham số expert lưu trữ | \(P\) | \(E P\) |
| Router parameters | 0 | \(dE+E\) |
| Expert được chạy/token | 1 FFN chung | k expert |
| Active expert parameters/token | \(P\) | \(kP\) |
| Total expert capacity | \(P\) | \(EP\) |
| Communication dispatch | Không cần routing expert | Có thể cần all-to-all |

### 6.3. FLOPs xấp xỉ

Với FFN hai tầng, một token thực hiện hai matrix multiplications. Nếu tính một multiply-add là 2 FLOPs, dense FFN có xấp xỉ:

\[
F_{\mathrm{dense}}\approx4dd_{\mathrm{ff}}.
\]

MoE top-k có xấp xỉ:

\[
F_{\mathrm{MoE/token}}
\approx4kdd_{\mathrm{ff}}+F_{\mathrm{router}},
\]

với router projection có chi phí cỡ \(2dE\) FLOPs theo cùng quy ước.

Đây là phép tính lý tưởng cho expert compute. Nó chưa bao gồm dispatch, gather, all-to-all communication, padding đến capacity, kernel launch và chi phí load balancing. FLOPs thấp hơn không bảo đảm latency thấp hơn.

## 7. Cân bằng tải giữa các expert

Nếu router liên tục gửi phần lớn token đến một vài expert, các expert đó trở thành nút thắt trong khi expert còn lại ít được huấn luyện hoặc không được sử dụng. Đây là **routing collapse** hoặc load imbalance.

Ví dụ E=4, batch có 1.000 token, top-1:

| Expert | Số token nhận |
|---|---:|
| 1 | 850 |
| 2 | 100 |
| 3 | 40 |
| 4 | 10 |

Expert 1 quá tải; expert 4 gần như không học được đủ dữ liệu. Khi chạy phân tán, thiết bị chứa expert 1 phải xử lý nhiều token hơn, làm giảm throughput toàn hệ thống.

### 7.1. Importance và load

Một cách đo:

- **Importance** \(P_e\): tổng xác suất router gán cho expert e, trung bình theo token.
- **Load** \(f_e\): tỷ lệ assignment thực tế được gửi đến expert e.

Với N token và top-k:

\[
P_e=\frac1N\sum_{t=1}^{N}p_{t,e},
\]

\[
f_e=\frac{1}{Nk}
\sum_{t=1}^{N}\sum_{j=1}^{k}
\mathbf 1[e_{t,j}=e].
\]

Nếu routing cân bằng, cả hai phân phối gần \(1/E\).

### 7.2. Auxiliary load-balancing loss

Một dạng loss thường dùng là:

\[
\boxed{
L_{\mathrm{balance}}
=E\sum_{e=1}^{E}f_eP_e.
}
\]

Trong đó \(f_e\) phụ thuộc assignment top-k rời rạc, còn \(P_e\) phụ thuộc xác suất softmax của router và có gradient. Hệ số E giúp giá trị xấp xỉ 1 khi cả importance và load đều phân phối đều.

Loss tổng:

\[
L=L_{\mathrm{task}}+\lambda_{\mathrm{balance}}L_{\mathrm{balance}}.
\]

\(\lambda_{\mathrm{balance}}\) cần được chọn theo quy mô task loss và cách tính auxiliary loss. Nếu quá lớn, router có thể cân bằng tải nhưng làm giảm khả năng chọn expert phù hợp với nội dung token. Nếu quá nhỏ, routing có thể mất cân bằng.

Một số mô hình dùng biến thể load balancing loss, sequence-level auxiliary loss hoặc loss khác; cần theo đúng paper/implementation đang tái lập.

### 7.3. Router z-loss

Router logits có thể tăng biên độ quá lớn, gây softmax bão hòa và bất ổn số học/gradient. Một regularizer được dùng trong một số hệ thống là z-loss:

\[
L_z=\frac1N\sum_{t=1}^{N}
\left(\log\sum_{e=1}^{E}\exp(s_{t,e})\right)^2.
\]

Loss tổng có thể là:

\[
L=L_{\mathrm{task}}
+\lambda_{\mathrm{balance}}L_{\mathrm{balance}}
+\lambda_zL_z.
\]

Z-loss không thay thế load balancing: một loss kiểm soát độ lớn logits, loss còn lại khuyến khích phân phối tải phù hợp. Không phải mọi MoE implementation đều dùng cùng regularizer.

### 7.4. Theo dõi router trong huấn luyện

Nên log:

- Số token mỗi expert nhận.
- Tỷ lệ token theo expert và theo layer.
- Mean/max routing probability.
- Entropy của phân phối router.
- Tỷ lệ token overflow/dropped.
- Auxiliary loss và task loss.
- Tỷ lệ expert không nhận token.
- Throughput và latency theo batch.

Chỉ nhìn task loss có thể bỏ qua router collapse đang tiến triển.

## 8. Expert capacity và token overflow

Trong một batch có N token hợp lệ, mỗi token gửi tới k expert, tổng số assignment là \(Nk\). Nếu chia đều cho E expert, số assignment trung bình mỗi expert là:

\[
\frac{Nk}{E}.
\]

Để giới hạn bộ nhớ và workload, nhiều MoE đặt **capacity** tối đa cho mỗi expert:

\[
\boxed{
C=\left\lceil
\alpha\frac{Nk}{E}
\right\rceil
}
\]

với \(\alpha\) là capacity factor. Công thức này là cách ước lượng phổ biến cho một nhóm token được xét; hệ thống thực tế có thể định nghĩa capacity theo batch, sequence group, device group hoặc cách dispatch riêng.

- \(\alpha>1\): chừa headroom để giảm overflow, nhưng có thể tăng padding/compute.
- \(\alpha\approx1\): tiết kiệm capacity hơn nhưng dễ overflow khi routing lệch.
- \(\alpha<1\): tiết kiệm tài nguyên nhưng tăng nguy cơ assignment bị loại hoặc phải xử lý fallback.

### 8.1. Ví dụ capacity

Giả sử:

- \(N=1.024\) token.
- \(E=8\) expert.
- \(k=2\).
- \(\alpha=1{,}25\).

Số assignment trung bình:

\[
\frac{1.024\times2}{8}=256.
\]

Capacity:

\[
C=\lceil1{,}25\times256\rceil=320.
\]

Mỗi expert có thể nhận tối đa 320 assignment trong nhóm token này theo quy ước capacity đã nêu.

### 8.2. Khi expert vượt capacity

Các lựa chọn phổ biến:

- **Drop token:** assignment vượt capacity không được expert xử lý; output có thể theo fallback hoặc bằng 0 cho nhánh đó tùy thiết kế.
- **Reroute:** thử expert tiếp theo trong danh sách candidate nếu có.
- **Residual/fallback path:** xử lý phần token overflow bằng nhánh dense hoặc cơ chế dự phòng.
- **Tăng capacity:** giảm drop nhưng tăng memory và padding.
- **Expert-choice routing:** để expert chọn token theo capacity thay vì mỗi token tự chọn expert.

Mỗi chính sách ảnh hưởng chất lượng và chi phí. Báo cáo cần có token drop/overflow rate, không chỉ top-k và số expert.

### 8.3. Capacity và batch size

Batch lớn thường giúp router nhìn thấy nhiều token hơn và phân phối assignment ổn định hơn. Batch nhỏ làm số token mỗi expert ít, tải dao động và có thể tăng padding/overflow. Tuy nhiên, batch lớn cũng làm tăng memory và communication.

Khi benchmark MoE, batch size và cách gom token có ảnh hưởng trực tiếp đến hiệu quả expert utilization.

## 9. Các chiến lược routing

### 9.1. Token-choice routing

Mỗi token chọn top-k expert dựa trên router score. Đây là dạng được dùng trong ví dụ chính của bài.

Ưu điểm:
- Quyết định phù hợp với từng token.
- Dễ định nghĩa top-1/top-2.
- Có thể tính auxiliary load loss.

Hạn chế:
- Nhiều token có thể chọn cùng một expert.
- Có thể xảy ra capacity overflow.
- Router có thể tập trung quá mức vào một số expert.

### 9.2. Expert-choice routing

Thay vì token chọn expert, mỗi expert chọn một số token có score cao nhất trong batch. Điều này giúp kiểm soát số token nhận bởi expert, nhưng một token có thể được chọn bởi nhiều expert hoặc không expert nào tùy biến thể.

Cách này thay đổi semantics của routing và không thể coi là tương đương token-choice top-k. Khi dùng, cần mô tả cách đảm bảo token coverage và combine output.

### 9.3. Noisy routing và router jitter

Một số phương pháp thêm noise vào router logits trong huấn luyện để khám phá expert và tránh routing quá sớm vào một số nhánh. Noise có thể giúp exploration nhưng cũng làm assignment biến động.

Router jitter thường là một cơ chế regularization/khám phá, không phải điều kiện bắt buộc. Phải ghi cách thêm noise, mức độ, thời điểm áp dụng và có tắt khi inference hay không.

### 9.4. Top-1 so với top-2

| Tiêu chí | Top-1 | Top-2 |
|---|---|---|
| Expert/token | 1 | 2 |
| Expert compute | Thấp hơn | Cao hơn |
| Communication | Ít assignment hơn | Nhiều assignment hơn |
| Khả năng kết hợp | Một expert | Hai expert |
| Rủi ro phụ thuộc một expert | Cao hơn | Có thể giảm |
| Capacity cần thiết | Thấp hơn | Cao hơn |
| Chi phí dispatch | Thường thấp hơn | Thường cao hơn |

Không kết luận top-2 tốt hơn chỉ vì có nhiều expert hơn. Nếu top-2 làm tăng compute/communication vượt ngân sách hoặc hai expert học biểu diễn trùng nhau, lợi ích có thể nhỏ.

## 10. Expert specialization và cách kiểm tra

MoE thường được kỳ vọng rằng các expert sẽ chuyên hóa. Tuy nhiên, specialization không tự động xuất hiện theo cách dễ diễn giải.

Có thể kiểm tra:

- Tần suất token của từng loại/nhóm được gửi đến mỗi expert.
- Phân phối ngôn ngữ, miền dữ liệu hoặc vị trí token theo expert.
- Mức trùng lặp giữa tập token mà hai expert nhận.
- Chất lượng khi ablate một expert hoặc thay output bằng fallback.
- Sự ổn định của routing qua seed và checkpoint.
- Chất lượng theo nhóm dữ liệu khi một expert nhận ít hoặc nhiều token.

Nếu expert 1 nhận nhiều token số, điều đó chưa chứng minh nó “hiểu số học”; có thể token số xuất hiện trong một miền dữ liệu cụ thể hoặc router đang học shortcut. Cần thiết kế thí nghiệm can thiệp để xác nhận cơ chế.

### 10.1. Expert utilization

Tỷ lệ utilization có thể được mô tả qua load \(f_e\), nhưng load cân bằng không đồng nghĩa expert chuyên môn hóa tốt. Nếu mọi expert nhận token cân bằng nhưng học cùng một hàm, MoE có thể không tận dụng capacity hiệu quả.

Ngược lại, một mức chênh lệch load nhỏ có thể hợp lý nếu phân phối dữ liệu không đồng đều. Mục tiêu không nhất thiết là mỗi expert có số token bằng nhau tuyệt đối; cần tránh expert chết/quá tải mà không phá routing hữu ích.

### 10.2. Entropy của router

Entropy trung bình:

\[
H(p_t)=-\sum_{e=1}^{E}p_{t,e}\log(p_{t,e}+\epsilon).
\]

- Entropy thấp: router tự tin, phân phối tập trung.
- Entropy cao: xác suất trải đều hơn.

Entropy không phải metric chất lượng. Router entropy thấp có thể thể hiện chuyên môn hóa hoặc collapse; cần đọc cùng load, task metrics và hiệu năng từng expert.

## 11. Expert parallelism và chi phí truyền token

Khi số expert lớn, một thiết bị có thể không đủ bộ nhớ chứa toàn bộ expert. **Expert parallelism** phân bố expert trên nhiều GPU/accelerator.

Một bước MoE phân tán thường gồm:

1. Router tính top-k expert cho token.
2. Xác định thiết bị sở hữu expert được chọn.
3. Gom token theo expert và thiết bị đích.
4. Truyền token qua all-to-all communication.
5. Expert xử lý token tại thiết bị sở hữu.
6. Truyền output trở lại thiết bị nguồn.
7. Combine output theo gating weights.

~~~mermaid
flowchart TD
    A["Tokens trên GPU nguồn"] --> B["Router + top-k"]
    B --> C["Pack theo expert/device"]
    C --> D["All-to-all dispatch"]
    D --> E["Expert FFN trên các GPU"]
    E --> F["All-to-all combine"]
    F --> G["Weighted sum theo gate"]
    G --> H["Output tokens"]
~~~

### 11.1. Communication có thể trở thành nút thắt

Nếu expert nằm trên thiết bị khác, token embedding phải được truyền qua mạng. Khi \(d\) lớn, batch nhiều token và top-k cao, lượng dữ liệu trao đổi tăng.

Một MoE có FLOPs/token thấp nhưng all-to-all chậm có thể có latency cao hơn dense FFN trên một GPU mạnh. Vì vậy, cần đo end-to-end throughput và communication time.

### 11.2. Data parallelism và expert parallelism

- **Data parallelism:** mỗi replica xử lý batch khác nhau, thường có bản sao tham số hoặc shard tùy chiến lược.
- **Expert parallelism:** các expert khác nhau được đặt trên các thiết bị khác nhau.
- **Tensor parallelism:** chia phép toán ma trận của một layer trên nhiều thiết bị.
- **Pipeline parallelism:** chia các tầng của mô hình thành các stage.

Các phương pháp có thể kết hợp. Báo cáo một MoE cần nêu cách phân bố expert, số thiết bị, số expert mỗi thiết bị và communication topology.

### 11.3. Token dropping và batch không đều

Khi một expert nhận quá nhiều token, capacity có thể buộc drop hoặc reroute. Khi expert nhận quá ít token, một số compute slot có thể bị lãng phí do padding. Cả hai làm giảm hiệu quả.

Load balancing loss, capacity factor, batch size và routing strategy tác động cùng nhau; không nên tuning từng tham số độc lập mà bỏ qua throughput toàn hệ thống.

## 12. Cài đặt MoE top-k đơn giản bằng PyTorch

Ví dụ dưới đây tạo một layer MoE với:

- Input shape \((B,T,d)\).
- E expert FFN hai tầng.
- Router Linear từ d sang E.
- Mỗi token chọn top-k expert.
- Output là tổng có trọng số của expert outputs.
- Auxiliary loss khuyến khích phân phối assignment cân bằng.

Implementation này dùng vòng lặp Python qua expert để dễ hiểu. Nó **không** triển khai capacity limit, token dropping, distributed all-to-all, fused dispatch hoặc padding mask. Không dùng nó làm benchmark production.

### 12.1. Định nghĩa expert và router

~~~python
import torch
from torch import nn
from torch.nn import functional as F

class FeedForwardExpert(nn.Module):
    def __init__(self, d_model, d_ff):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Linear(d_ff, d_model),
        )

    def forward(self, x):
        return self.net(x)


class TopKMoE(nn.Module):
    def __init__(self, d_model, d_ff, num_experts=4, top_k=2):
        super().__init__()
        if not 1 <= top_k <= num_experts:
            raise ValueError("top_k must be between 1 and num_experts")

        self.num_experts = num_experts
        self.top_k = top_k
        self.router = nn.Linear(d_model, num_experts)
        self.experts = nn.ModuleList([
            FeedForwardExpert(d_model, d_ff)
            for _ in range(num_experts)
        ])

    def forward(self, x):
        # x: (batch, sequence, d_model)
        original_shape = x.shape
        tokens = x.reshape(-1, original_shape[-1])

        # Router scores/probabilities for every token.
        router_logits = self.router(tokens)
        router_probs = torch.softmax(router_logits, dim=-1)

        # Select top-k experts per token.
        topk_probs, topk_indices = torch.topk(
            router_probs,
            k=self.top_k,
            dim=-1,
        )

        # Keep the original softmax probability mass.
        # This avoids making top-1 gate weight identically equal to 1.
        output = torch.zeros_like(tokens)

        for expert_id, expert in enumerate(self.experts):
            token_indices, slots = torch.where(
                topk_indices == expert_id
            )
            if token_indices.numel() == 0:
                continue

            expert_inputs = tokens.index_select(0, token_indices)
            expert_outputs = expert(expert_inputs)

            gate_weights = topk_probs[
                token_indices, slots
            ].unsqueeze(-1)

            weighted_outputs = expert_outputs * gate_weights
            output = output.index_add(
                0,
                token_indices,
                weighted_outputs,
            )

        # Assignment frequency f_e over all token-expert assignments.
        assignments = F.one_hot(
            topk_indices,
            num_classes=self.num_experts,
        ).to(router_probs.dtype)

        load = assignments.sum(dim=(0, 1))
        load = load / (tokens.shape[0] * self.top_k)

        # Mean router probability P_e.
        importance = router_probs.mean(dim=0)

        # Generalized top-k load-balancing auxiliary loss.
        balance_loss = self.num_experts * torch.sum(
            load * importance
        )

        return output.reshape(original_shape), balance_loss
~~~

Ở đây, top-k weights giữ xác suất softmax ban đầu và không chuẩn hóa lại tổng top-k thành 1. Đây là lựa chọn thiết kế có chủ đích; một số implementation chuẩn hóa lại top-k weights. Nếu đổi quy ước, cần kiểm tra scale output và loss.

### 12.2. Dùng trong Transformer block

Một Pre-Norm block đơn giản có thể tích hợp MoE như sau:

~~~python
class TransformerBlockWithMoE(nn.Module):
    def __init__(
        self,
        d_model,
        num_heads,
        d_ff,
        num_experts=4,
        top_k=2,
    ):
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.attention = nn.MultiheadAttention(
            d_model,
            num_heads,
            batch_first=True,
        )
        self.norm2 = nn.LayerNorm(d_model)
        self.moe = TopKMoE(
            d_model,
            d_ff,
            num_experts=num_experts,
            top_k=top_k,
        )

    def forward(self, x, key_padding_mask=None):
        normalized = self.norm1(x)
        attended, _ = self.attention(
            normalized,
            normalized,
            normalized,
            key_padding_mask=key_padding_mask,
            need_weights=False,
        )
        x = x + attended

        moe_output, balance_loss = self.moe(self.norm2(x))
        x = x + moe_output
        return x, balance_loss
~~~

Đây là ví dụ minh họa kiến trúc. Để dùng với batch có padding, cần sửa MoE layer để nhận valid-token mask và loại padding khỏi routing/load statistics. Attention mask không tự động ngăn MoE xử lý padding token.

### 12.3. Tích hợp auxiliary loss khi train

~~~python
model = TransformerBlockWithMoE(
    d_model=128,
    num_heads=4,
    d_ff=256,
    num_experts=4,
    top_k=2,
)

optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
x = torch.randn(8, 64, 128)
targets = torch.randn_like(x)

optimizer.zero_grad(set_to_none=True)
output, balance_loss = model(x)

task_loss = F.mse_loss(output, targets)
lambda_balance = 0.01
loss = task_loss + lambda_balance * balance_loss

loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()

print({
    "task_loss": task_loss.item(),
    "balance_loss": balance_loss.item(),
    "total_loss": loss.item(),
})
~~~

Trong bài toán ngôn ngữ, task loss thường là cross-entropy trên token targets; ví dụ MSE ở đây chỉ nhằm minh họa cách cộng auxiliary loss. Hệ số \(\lambda_{\mathrm{balance}}\) cần được kiểm tra trên validation và log riêng task loss/auxiliary loss.

### 12.4. Đếm tham số và kiểm tra shape

~~~python
def count_parameters(module):
    return sum(
        parameter.numel()
        for parameter in module.parameters()
        if parameter.requires_grad
    )

moe = TopKMoE(
    d_model=128,
    d_ff=512,
    num_experts=8,
    top_k=2,
)

x = torch.randn(4, 32, 128)
y, aux_loss = moe(x)

print("output shape:", tuple(y.shape))
print("auxiliary loss:", float(aux_loss.detach()))
print("total parameters:", count_parameters(moe))
~~~

Output phải có cùng shape với input \((B,T,d)\), để có thể cộng residual. Số tham số in ra bao gồm router và tất cả expert, không phải chỉ expert được kích hoạt cho một token.

### 12.5. Giới hạn của implementation minh họa

- Vòng lặp Python qua expert không tối ưu cho GPU.
- Không giới hạn capacity mỗi expert.
- Không có distributed expert parallelism/all-to-all.
- Không có padding mask.
- Không log token overflow vì không có capacity.
- Không xử lý router jitter/noisy gating.
- Không dùng fused kernels hoặc grouped GEMM.
- Không mô tả đầy đủ các chi tiết numerical/dispatch của một framework production.

Dùng code để hiểu semantics và kiểm tra shape/gradient ở quy mô nhỏ. Khi cần benchmark, dùng implementation MoE tối ưu và ghi rõ framework/version.

## 13. Đánh giá chất lượng MoE

Không nên chỉ đánh giá task metric tổng thể. MoE cần thêm chỉ số phản ánh routing và sử dụng expert.

### 13.1. Task metrics

Chọn theo nhiệm vụ:

| Tác vụ | Metric chính có thể dùng | Phân tích bổ sung |
|---|---|---|
| Language modeling | Cross-entropy, perplexity | Theo miền, độ dài và nhóm token |
| Phân loại văn bản | Macro-F1, accuracy, AUROC/PR-AUC | Theo lớp, nguồn và độ dài |
| Nhận dạng tiếng nói | WER, CER | Theo speaker, recording, noise |
| Dự báo chuỗi | MAE, RMSE theo horizon | Theo series, mùa vụ, độ dài |
| Multimodal | Metric của tác vụ đích | Theo modality availability/quality |

So sánh dense và MoE trên cùng test units, cùng tokenizer/preprocessing và quy tắc chọn checkpoint. Với language modeling, perplexity chỉ so sánh trực tiếp được khi tokenizer, vocabulary và cách tính loss tương thích.

### 13.2. Routing metrics

Các chỉ số cần theo dõi:

- **Expert load:** số token/assignment mỗi expert.
- **Load coefficient of variation:** độ lệch chuẩn load chia mean load.
- **Expert utilization:** tỷ lệ expert thực sự nhận token.
- **Router entropy:** mức phân tán xác suất router.
- **Overflow/drop rate:** tỷ lệ assignment không được xử lý do capacity.
- **Top-k overlap:** mức trùng expert giữa các token hoặc giữa các layer.
- **Expert specialization:** khác biệt phân phối token/miền qua expert, cần phân tích cẩn trọng.

Một mô hình có task score cao nhưng 90% token đi vào một expert có thể không tận dụng được tổng capacity và có nút thắt throughput.

### 13.3. Đánh giá theo nhóm token/dữ liệu

Có thể phân tích routing và chất lượng theo:

- Token phổ biến/hiếm.
- Ngôn ngữ hoặc miền văn bản.
- Độ dài sequence.
- Loại dữ liệu đầu vào.
- Chất lượng modality.
- Nhóm người dùng/nguồn dữ liệu phù hợp với mục tiêu.

Không suy diễn rằng expert có tên gọi ngữ nghĩa chỉ từ tần suất token. Phân tích routing là bằng chứng mô tả; cần kiểm tra can thiệp hoặc ablation nếu muốn khẳng định expert đóng vai trò nhân quả.

## 14. Benchmark MoE với dense FFN công bằng

MoE và dense FFN có hai loại capacity khác nhau: total parameters và active parameters/token. Vì vậy, cần thiết kế nhiều góc so sánh thay vì chỉ đặt hai mô hình cạnh nhau.

### 14.1. So sánh A: cùng active compute

Điều chỉnh hidden size, top-k hoặc FFN width sao cho số phép tính expert/token gần nhau. Câu hỏi: với cùng ngân sách compute, MoE có tận dụng nhiều tham số tổng để tăng chất lượng không?

Cần báo:
- Active parameters/token.
- FLOPs/MACs/token theo cùng quy ước.
- Router overhead.
- Communication cost.
- Total stored parameters.

### 14.2. So sánh B: cùng total parameters

Điều chỉnh số expert/width để tổng tham số gần bằng dense model. Câu hỏi: với cùng dung lượng lưu trữ, sparse routing có cải thiện chất lượng hay không?

Trong phép so sánh này, active compute của MoE có thể thấp hơn hoặc khác dense; cần đo trực tiếp.

### 14.3. So sánh C: cùng latency/throughput

Tối ưu cấu hình cho cùng yêu cầu serving:

- Cùng phần cứng và topology.
- Cùng batch/sequence length.
- Cùng dtype và precision.
- Cùng concurrency.
- Cùng thời gian warm-up và cách đo.
- Cùng latency target hoặc throughput target.

Câu hỏi: trong một SLA cụ thể, kiến trúc nào đạt chất lượng tốt hơn?

### 14.4. Những biến phải kiểm soát

| Biến | Cần giữ hoặc báo cáo |
|---|---|
| Data/tokenizer | Cùng dữ liệu, thứ tự, tokenizer và sequence packing |
| Model depth | Cùng số block hoặc nêu rõ khác biệt |
| Attention | Cùng cấu hình attention nếu chỉ so FFN |
| Training tokens | Cùng số token đã thấy |
| Optimizer | Cùng loại hoặc tuning budget tương đương |
| Learning rate | Lịch LR và warmup được mô tả |
| Batch | Global batch và gradient accumulation |
| Seeds | Nhiều seed, quy tắc chọn checkpoint |
| Compute | FLOPs, GPU-hours hoặc wall-clock |
| MoE routing | E, k, capacity factor, auxiliary loss, overflow |
| Parallelism | Expert/data/tensor parallel layout |
| Inference | Batch, concurrency, prefill/decode và KV cache nếu có |

Nếu MoE được train nhiều token hơn hoặc có nhiều GPU-hours hơn dense model, không thể quy toàn bộ chênh lệch chất lượng cho kiến trúc.

### 14.5. Đo latency và throughput

Đối với autoregressive decoding, cần đo latency mỗi token ở giai đoạn decode và throughput token/second. Với batch lớn, đo cả prefill throughput. Routing communication có thể chiếm tỷ trọng khác nhau giữa prefill và decode.

Đối với tác vụ sequence khác, đo end-to-end latency từ input đến output, không chỉ thời gian expert kernel. Nếu router dispatch cần all-to-all, đưa thời gian truyền dữ liệu vào benchmark.

## 15. Trade-off triển khai

### 15.1. Khi MoE có thể phù hợp

- Cần tăng capacity mô hình mà active compute/token bị giới hạn.
- Hạ tầng có nhiều accelerator và mạng liên kết đủ nhanh.
- Batch/token count đủ để phân phối expert hiệu quả.
- Có thể theo dõi và điều chỉnh routing/capacity.
- Task quality thực sự cải thiện so với dense baseline trong cùng ngân sách.

### 15.2. Khi dense FFN có thể hợp lý hơn

- Mô hình nhỏ hoặc batch nhỏ, dispatch overhead lớn.
- Serving yêu cầu latency thấp và ổn định trên một thiết bị.
- Hệ thống không hỗ trợ efficient all-to-all.
- Expert utilization thấp hoặc router thường xuyên overflow.
- Số tham số lưu trữ lớn gây áp lực memory.
- Dense model đã đáp ứng chất lượng và SLA.

### 15.3. Total parameters không bằng memory hoạt động

Dù mỗi token chỉ kích hoạt k expert, các expert khác vẫn cần được lưu hoặc tải từ nơi khác. Nếu expert phân tán trên nhiều GPU, mỗi GPU có thể chỉ lưu một phần nhưng tổng hệ thống vẫn cần đủ bộ nhớ cho toàn bộ model.

Ngoài weights còn có:
- Optimizer states trong training.
- Gradient buffers.
- Expert activations.
- Router logits/probabilities và dispatch metadata.
- Communication buffers.
- Padding do capacity.

Vì vậy, báo cáo “active parameters” mà không báo total parameters và memory có thể gây hiểu nhầm.

## 16. Lỗi thường gặp khi thiết kế và huấn luyện MoE

| Lỗi | Hệ quả | Cách kiểm tra |
|---|---|---|
| Gọi MoE nhưng chạy tất cả expert | Không còn sparse compute | Đếm token/expert thực sự được dispatch |
| Chỉ báo total params | Không thể biết compute/token | Báo active experts và active parameters/token |
| Bỏ load balancing | Expert collapse hoặc tải lệch | Log load/importance/entropy |
| Auxiliary loss quá lớn | Router cân bằng nhưng task quality giảm | Theo dõi task loss và balance loss riêng |
| Capacity quá nhỏ | Token overflow/drop cao | Log overflow theo layer và batch |
| Capacity quá lớn | Padding/memory lãng phí | Đo utilization và peak memory |
| Chỉ đo expert GEMM | Bỏ qua dispatch/all-to-all | Benchmark end-to-end |
| Bỏ qua padding mask | Padding làm sai load statistics | Exclude invalid tokens |
| So sánh batch khác nhau | Throughput/latency không công bằng | Cố định global batch và sequence shape |
| Giả định expert có ý nghĩa ngữ nghĩa | Diễn giải quá mức routing | Phân tích token distribution và ablation |
| Chọn router theo test | Test leakage | Chọn trên validation, khóa test |
| Không kiểm tra gradient router | Router không học hoặc học lệch | Kiểm tra grad norm và routing metrics |

### 16.1. Router collapse

Dấu hiệu:
- Một expert nhận phần lớn token.
- Một số expert gần như không nhận token.
- Load variance tăng theo training.
- Auxiliary loss bất thường hoặc router logits tăng mạnh.
- Throughput giảm do expert hot spot.

Hướng điều tra:
- Kiểm tra scale auxiliary loss.
- Kiểm tra router initialization và learning rate.
- Xem router logits/entropy.
- Xem capacity và overflow.
- Kiểm tra dữ liệu có lệch miền hoặc token distribution không.
- Thử router noise/jitter theo protocol có kiểm soát.

Không nên tăng auxiliary loss vô hạn để buộc load đều; mục tiêu là cân bằng đủ để hệ thống học và chạy ổn định.

### 16.2. Expert không chuyên hóa

Nếu các expert nhận phân phối token giống nhau và output tương tự, tổng capacity lớn chưa chắc đem lại lợi ích. Có thể:
- Giảm hoặc tăng E/k có kiểm soát.
- Thử auxiliary objective khác.
- Kiểm tra router entropy và expert co-activation.
- So với dense FFN và expert ablation.
- Đánh giá chất lượng theo miền dữ liệu.

Không ép expert chuyên môn hóa bằng cách đặt nhãn thủ công trừ khi đó là mục tiêu kiến trúc được định nghĩa riêng.

## 17. Bài tập tự kiểm tra

### Bài 1 — Tính output top-k

Router có 4 expert và xác suất cho một token là:

\[
p=[0{,}10,\ 0{,}55,\ 0{,}25,\ 0{,}10].
\]

Với top-2:
1. Chọn expert nào?
2. Viết output nếu giữ nguyên softmax probability.
3. Tính gating weights nếu chuẩn hóa lại top-2.

### Bài 2 — Tính tham số MoE

Một expert FFN có \(d=256\), \(d_{\mathrm{ff}}=1024\), hai linear layers có bias.

1. Tính số tham số một expert.
2. Với E=8, tính total expert parameters.
3. Nếu router có bias, tính router parameters.
4. Với top-2, tính active expert parameters/token (chưa tính router).

### Bài 3 — Tính capacity

Có N=2.048 token, E=16 expert, top-k=2 và capacity factor \(\alpha=1{,}25\).

1. Tính số assignment trung bình/expert nếu routing đều.
2. Tính capacity theo công thức trong bài.
3. Nếu expert nhận 400 assignment, bao nhiêu assignment vượt capacity?

### Bài 4 — Load balancing

Có 4 expert với load:

\[
f=[0{,}70,\ 0{,}20,\ 0{,}08,\ 0{,}02]
\]

và importance:

\[
P=[0{,}55,\ 0{,}25,\ 0{,}15,\ 0{,}05].
\]

Tính \(L_{\mathrm{balance}}=E\sum_e f_eP_e\). Vì sao cần theo dõi cả load và importance?

### Bài 5 — Active và total parameters

Một MoE có 16 expert, mỗi expert 5 triệu tham số, top-2 và router 100 nghìn tham số.

1. Total parameters của MoE là bao nhiêu?
2. Active parameters/token xấp xỉ bao nhiêu?
3. Vì sao không thể kết luận GPU chỉ cần bộ nhớ cho 2 expert?

### Bài 6 — Chọn benchmark

Một nhóm báo MoE có perplexity thấp hơn dense FFN nhưng dùng gấp đôi GPU-hours, batch lớn hơn và tokenizer khác.

Hãy nêu ít nhất bốn lý do chưa thể kết luận MoE tốt hơn về kiến trúc, và đề xuất protocol so sánh công bằng.

### Bài 7 — Phân tích routing collapse

Trong quá trình train, expert 1 nhận 75% assignments, expert 2 nhận 20%, sáu expert còn lại chia nhau 5%. Auxiliary loss thấp bất thường nhưng task loss không cải thiện.

Nêu các giả thuyết cần kiểm tra và ít nhất ba metric/log nên xem trước khi đổi kiến trúc.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Top-2 là expert 2 và 3 (đánh số từ 1), với xác suất 0,55 và 0,25. Output:

\[
y=0{,}55E_2(x)+0{,}25E_3(x).
\]

Nếu chuẩn hóa lại, tổng là 0,80; weights lần lượt 0,6875 và 0,3125.

**Bài 2.** Một expert:

\[
P=2(256)(1024)+1024+256
=525.568.
\]

Tám expert có \(8\times525.568=4.204.544\) tham số. Router có \(256\times8+8=2.056\) tham số. Active expert parameters/token với top-2 là \(2\times525.568=1.051.136\), chưa tính router.

**Bài 3.** Assignment trung bình/expert:

\[
\frac{2.048\times2}{16}=256.
\]

Capacity:

\[
C=\lceil1{,}25\times256\rceil=320.
\]

Nếu expert nhận 400 assignment, 80 assignment vượt capacity; chính sách xử lý phụ thuộc implementation.

**Bài 4.**

\[
\sum_e f_eP_e
=0{,}70(0{,}55)+0{,}20(0{,}25)
+0{,}08(0{,}15)+0{,}02(0{,}05)
=0{,}442.
\]

Do E=4:

\[
L_{\mathrm{balance}}=4(0{,}442)=1{,}768.
\]

Load đo assignment thực tế, importance đo xác suất router phân bổ. Hai phân phối có thể khác nhau; theo dõi cả hai giúp hiểu router muốn gửi token đi đâu và token thực sự được dispatch thế nào.

**Bài 5.** Total expert parameters \(=16\times5=80\) triệu; cộng router 0,1 triệu thành 80,1 triệu. Active parameters/token xấp xỉ \(2\times5+0,1=10,1\) triệu. GPU có thể cần lưu toàn bộ expert hoặc phân bố chúng trên nhiều thiết bị; active parameters không phải total stored weights.

**Bài 6.** Tokenizer khác làm perplexity không so trực tiếp; batch và GPU-hours khác khiến ngân sách không công bằng; số token train có thể khác; checkpoint selection/tuning có thể khác; MoE routing overhead chưa được đo. Protocol nên dùng cùng tokenizer/dữ liệu/token budget, split, metric, tuning budget, seed và báo cả active/total params, GPU-hours, throughput, latency, memory, E/k/capacity/overflow.

**Bài 7.** Có thể router collapse, importance/load metric tính sai, auxiliary loss scale không phù hợp, router logits bão hòa, capacity/drop làm méo assignment, hoặc dữ liệu rất lệch. Cần xem load theo expert, importance theo expert, router entropy/logit norm, overflow/drop rate, gradient norm router và task/auxiliary losses riêng trước khi đổi kiến trúc.

## 18. Checklist trước khi dùng MoE

- [ ] Đã xác định FFN nào trong Transformer được thay bằng MoE.
- [ ] Đã mô tả số expert E, top-k, kiến trúc expert và router.
- [ ] Đã phân biệt total parameters với active parameters/token.
- [ ] Đã tính router parameters và expert parameters đúng theo bias/SwiGLU.
- [ ] Đã xác định gating weights có/không chuẩn hóa lại top-k.
- [ ] Đã có load-balancing objective hoặc lý do rõ ràng nếu không dùng.
- [ ] Đã theo dõi importance, load, entropy và expert utilization.
- [ ] Đã chọn capacity factor và chính sách overflow/drop/reroute.
- [ ] Padding token không làm sai load statistics.
- [ ] Đã đo dispatch, all-to-all và expert compute trong end-to-end benchmark.
- [ ] Đã ghi expert/data/tensor parallel layout và phần cứng.
- [ ] Đã kiểm tra router gradient, expert utilization và token drop rate.
- [ ] So sánh dense/MoE trên cùng dữ liệu, tokenizer, token budget và test protocol.
- [ ] Đã báo cáo task metrics cùng throughput, latency, memory và GPU-hours.
- [ ] Đã phân tích chất lượng theo lớp/miền/độ dài chuỗi nếu phù hợp.
- [ ] Không diễn giải expert specialization quá mức chỉ từ tần suất routing.
- [ ] Checkpoint được chọn bằng validation; test không tham gia tuning.

## Kết luận

Mixture of Experts thay một FFN dense dùng chung bằng nhiều expert và router chọn top-k expert cho từng token. Cách này tăng **tổng capacity tham số** trong khi chỉ kích hoạt một phần expert cho mỗi token. Trong Transformer, MoE thường thay FFN sublayer; attention và residual path vẫn giữ vai trò riêng.

Lợi ích của MoE phụ thuộc nhiều hơn số lượng expert: router phải phân phối token hợp lý, load balancing phải hạn chế expert quá tải, capacity phải kiểm soát overflow, và hạ tầng phải xử lý dispatch/communication hiệu quả. Total parameters, active parameters, FLOPs, memory và latency là các đại lượng khác nhau; không thể dùng một đại lượng thay cho tất cả.

Một đánh giá đáng tin cậy cần so sánh MoE với dense FFN theo nhiều ngân sách, đo task quality cùng routing metrics và chi phí end-to-end. Khi hiểu top-k gating, auxiliary loss, capacity và expert parallelism, người học có thể thiết kế MoE phù hợp cho Transformer xử lý văn bản, âm thanh, chuỗi thời gian và các biểu diễn đa phương thức.
