# Đo mức độ cân bằng tải giữa các chuyên gia và xử lý token vượt sức chứa trong mô hình MoE

Mixture of Experts (MoE) mở rộng năng lực của Transformer bằng cách thay một số lớp feed-forward dày đặc bằng nhiều **expert** và một **router** chọn expert cho từng token. Nhờ chỉ kích hoạt một phần expert ở mỗi token, MoE có thể tăng số tham số mà không làm FLOPs tăng theo cùng tỷ lệ như một mạng dense có số tham số tương đương. Nhưng điều này tạo ra một bài toán vận hành quan trọng: router có thể gửi quá nhiều token tới một vài expert, trong khi các expert khác gần như không được dùng.

Khi số token gửi tới một expert vượt quá **capacity** (sức chứa được cấp trong một nhóm xử lý), các token dư trở thành **overflow tokens**. Nếu không có chính sách xử lý rõ ràng, chúng có thể bị loại khỏi nhánh expert, chuyển sang expert khác, đi qua shared expert hoặc được xử lý theo cơ chế không giới hạn capacity. Mỗi lựa chọn tác động đến chất lượng mô hình, cân bằng tải, bộ nhớ, truyền thông và độ ổn định huấn luyện.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc và phương pháp tối ưu bằng kết quả thực nghiệm. Bài thuộc chương **Attention và Transformer**, tập trung vào cách đo load balancing trong MoE và cách xử lý token vượt sức chứa ở cả góc nhìn thuật toán lẫn triển khai.

Sau bài học, người học có thể:

- Mô tả top-1/top-k routing, expert capacity và token overflow.
- Tính capacity từ số token, số expert, top-k và capacity factor.
- Phân biệt load, importance, router probability, routing entropy và overflow rate.
- Giải thích auxiliary load-balancing loss trong Switch Transformer và các biến thể top-k.
- Phân tích token dropping, rerouting, residual/shared-expert fallback và dropless MoE.
- Thiết kế metric, logging và thí nghiệm để phát hiện expert collapse hoặc routing không ổn định.
- Hiểu tác động của expert parallelism, all-to-all communication và batch/microbatch size.
- Xây ví dụ PyTorch nhỏ để đo tải, tính auxiliary loss và xử lý capacity cho top-1 routing.

## 1. MoE và bài toán phân phối token

### 1.1. Một lớp MoE gồm những thành phần nào?

Một MoE layer thường có:

- **Router/gate:** tính điểm hoặc xác suất gửi mỗi token tới các expert.
- **Experts:** các mạng con (thường là FFN) có tham số riêng.
- **Dispatch:** gom token theo expert để thực hiện tính toán.
- **Combine:** đưa kết quả expert về vị trí token ban đầu và kết hợp theo gate weights.
- **Capacity policy:** quyết định số token tối đa mỗi expert nhận trong một nhóm xử lý và cách xử lý phần vượt.

Giả sử đầu vào có \(T\) token, \(E\) expert và mỗi expert có hàm \(F_e(\cdot)\). Router sinh logits:

\[
\boldsymbol{z}_t=W_r\boldsymbol{x}_t
\in\mathbb{R}^{E},
\]

và xác suất:

\[
p_{t,e}=\operatorname{softmax}(\boldsymbol{z}_t)_e.
\]

Với top-1 routing, expert được chọn:

\[
e_t=\arg\max_e p_{t,e}.
\]

Với top-k routing, token chọn tập \(S_t\) gồm \(k\) expert có score cao nhất. Kết quả có thể là tổng có trọng số:

\[
\operatorname{MoE}(\boldsymbol{x}_t)
=\sum_{e\in S_t}g_{t,e}F_e(\boldsymbol{x}_t),
\]

trong đó \(g_{t,e}\) là gate weight được định nghĩa theo thuật toán; thường lấy xác suất router của expert được chọn và có thể chuẩn hóa lại trên top-k.

### 1.2. Vì sao cần cân bằng tải?

Nếu router liên tục chọn một số ít expert:

- Các expert đó nhận quá nhiều token, dễ chạm capacity.
- Token overflow có thể bị drop hoặc phải reroute.
- Một số expert khác ít được cập nhật, gây lãng phí tham số.
- Tính toán giữa GPU/worker mất cân đối, làm tăng thời gian chờ.
- Trong expert parallelism, một rank chứa expert nóng có thể trở thành nút nghẽn.

Load balancing không có nghĩa mỗi expert phải nhận đúng số token bằng nhau ở mọi batch. Phân phối token tự nhiên có thể lệch theo nội dung; mục tiêu là tránh **mất cân bằng bệnh lý kéo dài** khiến hệ thống kém hiệu quả hoặc chất lượng giảm.

### 1.3. Top-1 và top-k routing

| Đặc điểm | Top-1 | Top-k |
| --- | --- | --- |
| Số expert/token | 1 | \(k\) |
| Số assignment cho \(T\) token | \(T\) | Tối đa \(Tk\) |
| Chi phí expert compute | Thấp hơn | Thường cao hơn theo \(k\) |
| Kết hợp output | Một expert | Tổng/chuẩn hóa nhiều expert |
| Capacity trung bình/expert | \(T/E\) | \(Tk/E\) |
| Overflow | Khi số token tới expert vượt capacity | Khi số assignment tới expert vượt capacity |

Top-k có thể cải thiện độ đa dạng expert đóng góp nhưng tăng dispatch, communication và memory. Khi tính capacity, cần dùng **số assignment**, không chỉ số token gốc, nếu mỗi token gửi đến nhiều expert.

## 2. Capacity và overflow

### 2.1. Capacity factor

Với một routing group có \(T\) token, \(E\) expert và top-k, số assignment kỳ vọng trung bình trên mỗi expert là:

\[
\bar n=\frac{Tk}{E}.
\]

Capacity factor \(c_f\) điều chỉnh mức đệm trên số assignment trung bình. Một định nghĩa capacity phổ biến:

\[
\boxed{
C=\left\lceil c_f\frac{Tk}{E}\right\rceil
}.
\]

Với top-1, \(k=1\). Ví dụ \(T=1024\), \(E=8\), \(k=1\), \(c_f=1.25\):

\[
C=\lceil1.25\cdot1024/8\rceil
=\boxed{160}.
\]

Mỗi expert có slot tối đa 160 token trong routing group này. Tổng slot là \(8\cdot160=1280\), nhiều hơn 1024 token vì capacity factor tạo khoảng đệm.

Đây là một quy ước phổ biến, không phải công thức duy nhất cho mọi framework. Một số implementation làm tròn, chia group, cấp capacity theo sequence hoặc thêm padding theo block size. Khi đọc code, phải xác định chính xác \(T\) là số token toàn batch, mỗi microbatch hay mỗi expert-parallel group.

### 2.2. Ví dụ top-k

Giả sử \(T=1200\), \(E=12\), \(k=2\), \(c_f=1.1\):

\[
C=\left\lceil1.1\frac{1200\cdot2}{12}\right\rceil
=\lceil220\rceil=\boxed{220}.
\]

Mỗi expert có capacity 220 assignment. Tổng slot \(12\cdot220=2640\), trong khi có \(2400\) assignment top-2; phần chênh lệch là khoảng đệm cho độ lệch phân phối.

### 2.3. Token overflow là gì?

Với expert \(e\), gọi \(n_e\) là số assignment thực tế được router gửi tới. Số assignment vượt capacity:

\[
o_e=\max(0,n_e-C).
\]

Tổng overflow:

\[
O=\sum_{e=1}^{E}o_e.
\]

Nếu đếm assignment, overflow rate:

\[
r_{\mathrm{overflow}}
=\frac{O}{Tk}.
\]

Với top-k, một token có thể có một assignment được nhận và một assignment bị overflow. Vì vậy cần phân biệt:

- **Overflow assignment rate:** tỷ lệ assignment không có slot.
- **Partially overflowed token rate:** tỷ lệ token mất ít nhất một expert trong top-k.
- **Fully dropped token rate:** tỷ lệ token không nhận được bất kỳ expert output nào.

Ba đại lượng này không đồng nhất.

### 2.4. Capacity theo group

Nhiều hệ thống chia token thành routing groups để giới hạn buffer và communication. Capacity được tính riêng cho từng group:

\[
C_g=\left\lceil c_f\frac{T_gk}{E}\right\rceil.
\]

Nếu một expert nhận ít token trong group này nhưng rất nhiều ở group khác, capacity không thể tự mượn giữa hai group trừ khi implementation hỗ trợ. Vì vậy batch nhỏ hoặc group nhỏ có thể overflow dù tổng token toàn batch phân phối khá đều.

Trong distributed training, capacity có thể được xác định theo local batch hoặc toàn bộ expert-parallel group. Cần ghi rõ đơn vị tính, vì hai implementation với cùng \(c_f\) có thể có số slot và overflow khác nhau.

### 2.5. Capacity factor cao hay thấp?

| Capacity factor | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Thấp | Ít padding, memory và communication thấp hơn | Overflow/drop tăng, có thể mất tín hiệu học |
| Vừa phải | Cân bằng giữa throughput và token retention | Cần tune theo phân phối routing |
| Cao | Giảm overflow | Buffer lớn, padding/communication tốn kém, throughput có thể giảm |

Tăng capacity factor không sửa router mất cân bằng. Nó chỉ cấp thêm slot, có thể che dấu expert hot trong một thời gian nhưng làm tăng chi phí. Cần xem đồng thời load distribution, overflow, latency và memory.

## 3. Đo mức độ cân bằng tải

### 3.1. Load: số assignment thực tế

Load của expert \(e\):

\[
L_e=\sum_{t=1}^{T}\mathbb{1}[e\in S_t].
\]

Với top-1, \(\sum_e L_e=T\); với top-k không bị drop, \(\sum_e L_e=Tk\). Đây là số assignment **sau khi chọn expert**, trước hoặc sau capacity tùy báo cáo; nên ghi rõ.

Tỷ lệ load:

\[
f_e=\frac{L_e}{\sum_jL_j}.
\]

Nếu phân phối đều, \(f_e\approx1/E\). Load đo số lượng token/assignment thực sự được gửi tới expert, không đo mức độ tự tin của router.

### 3.2. Importance: tổng xác suất router

Importance của expert:

\[
I_e=\sum_{t=1}^{T}p_{t,e}.
\]

Tỷ lệ importance chuẩn hóa:

\[
q_e=\frac{I_e}{\sum_j I_j}.
\]

Importance đo mức router phân bổ xác suất cho expert, còn load đo lựa chọn rời rạc sau top-k. Một expert có importance cao nhưng load thấp có thể thường xuyên đứng gần top-k nhưng ít khi được chọn; ngược lại load cao mà importance không quá nổi bật có thể phản ánh nhiều lựa chọn sát ranh giới hoặc cách tie-breaking.

### 3.3. Coefficient of variation (CV)

Để tóm tắt độ phân tán giữa expert, có thể dùng coefficient of variation:

\[
\operatorname{CV}(L)=\frac{\sigma(L)}{\mu(L)+\epsilon}.
\]

CV gần 0 biểu thị load tương đối đều; CV cao biểu thị tải phân tán mạnh. Nên báo thêm min/median/max và histogram, vì cùng CV có thể xuất phát từ nhiều dạng phân phối khác nhau.

Nếu \(\mu=0\) (không có assignment) thì CV không có ý nghĩa; không nên báo 0 như thể cân bằng hoàn hảo.

### 3.4. Max-to-mean ratio

\[
\operatorname{MMR}(L)=
\frac{\max_e L_e}{\operatorname{mean}_e L_e+\epsilon}.
\]

MMR bằng 1 khi tất cả expert có cùng load dương. MMR lớn cho biết expert nóng nhất nhận nhiều assignment hơn trung bình bao nhiêu lần. Metric này hữu ích với hệ thống phân tán vì step time thường bị chi phối bởi expert/rank có nhiều token nhất.

### 3.5. Entropy của phân phối routing

Chuẩn hóa load thành \(f_e\), entropy:

\[
H(f)=-\sum_{e=1}^{E}f_e\log(f_e+\epsilon).
\]

Entropy cực đại \(\log E\) khi phân phối đều. Entropy chuẩn hóa:

\[
H_{\mathrm{norm}}(f)=\frac{H(f)}{\log E}
\in[0,1].
\]

Với \(E=1\), mẫu số bằng 0 nên normalized entropy không được định nghĩa; code minh họa bên dưới trả 0 theo quy ước cho trường hợp chỉ có một expert. Với \(E>1\), entropy cao thường phản ánh phân phối assignment rộng hơn, nhưng không có nghĩa expert chuyên môn hóa tốt hoặc token được route đúng. Một router có thể chia đều ngẫu nhiên cho tất cả expert và entropy cao nhưng chất lượng thấp.

### 3.6. Overflow metrics

Nên log:

- Số assignment được nhận và bị overflow theo expert.
- Overflow assignment rate theo batch/group.
- Tỷ lệ token bị drop hoàn toàn và bị drop một phần.
- Số expert có load chạm capacity.
- Gate weight của assignment bị drop.
- Overflow theo class/domain/sequence length nếu có metadata phù hợp.

Nếu chỉ log tổng số token được xử lý, ta có thể bỏ qua việc một số expert thường xuyên bị đầy trong khi expert khác còn slot trống.

### 3.7. Một bảng metric đầy đủ

| Metric | Đơn vị | Câu hỏi |
| --- | --- | --- |
| Load \(L_e\) | assignment/expert | Expert nhận bao nhiêu token? |
| Importance \(I_e\) | tổng xác suất | Router muốn phân bổ xác suất về đâu? |
| CV / MMR | không thứ nguyên | Mức lệch giữa các expert lớn đến đâu? |
| Routing entropy | nat hoặc chuẩn hóa | Phân phối lựa chọn rộng hay tập trung? |
| Overflow rate | % assignment | Bao nhiêu assignment không có slot? |
| Dropped-token rate | % token | Bao nhiêu token mất toàn bộ expert path? |
| Expert utilization | % capacity | Slot được dùng bao nhiêu? |
| Step time / rank time | thời gian | Mất cân bằng có tạo nút nghẽn thực tế không? |

Không nên tối ưu một metric đơn lẻ. Cân bằng load rất cao nhưng model loss/quality xấu có thể là router quá đều; overflow thấp nhưng utilization quá thấp có thể là capacity cấp quá dư.

## 4. Auxiliary loss để cân bằng router

### 4.1. Vì sao task loss chưa đủ?

Router thường được học gián tiếp qua task loss của mô hình. Nếu một expert ban đầu nhận nhiều token và tạo loss giảm tốt hơn, gradient có thể khiến router tiếp tục gửi nhiều token tới expert đó. Expert nóng nhận thêm cập nhật, expert lạnh ít được huấn luyện, làm mất cân bằng tăng dần. Hiện tượng này thường được gọi là **expert collapse** hoặc routing collapse.

Auxiliary load-balancing loss bổ sung tín hiệu khuyến khích phân phối token rộng hơn. Nó không thay thế task loss và cũng không yêu cầu mọi token phải được gửi tới expert giống nhau; nó chỉ điều chỉnh xu hướng phân bổ tổng thể trong một routing group.

### 4.2. Switch Transformer load-balancing loss (top-1)

Với \(T\) token và \(E\) expert, định nghĩa:

\[
f_e=\frac{1}{T}\sum_{t=1}^{T}
\mathbb{1}[\arg\max_jp_{t,j}=e],
\]

\[
P_e=\frac{1}{T}\sum_{t=1}^{T}p_{t,e}.
\]

Trong đó \(f_e\) là fraction token được **chọn thực tế** cho expert \(e\), còn \(P_e\) là router probability trung bình dành cho expert đó. Switch-style auxiliary loss:

\[
\boxed{
\mathcal{L}_{\mathrm{balance}}
=\alpha E\sum_{e=1}^{E}f_eP_e
}
\]

với \(\alpha\) là hệ số auxiliary loss.

Khi router phân phối đều, \(f_e\approx1/E\) và \(P_e\approx1/E\), nên \(E\sum_e f_eP_e\approx1\). Nếu load tập trung vào một expert và xác suất cũng tập trung, giá trị có thể tăng mạnh. Vì \(f_e\) dựa trên argmax rời rạc nên không truyền gradient trực tiếp qua phép chọn; \(P_e\) giữ nhánh khả vi để router nhận tín hiệu điều chỉnh.

### 4.3. Mở rộng trực giác cho top-k

Với top-k, có thể định nghĩa:

\[
f_e=\frac{1}{Tk}\sum_{t=1}^{T}
\mathbb{1}[e\in S_t],
\qquad
P_e=\frac{1}{T}\sum_{t=1}^{T}p_{t,e}.
\]

Một số implementation dùng dạng auxiliary loss tương tự:

\[
\mathcal{L}_{\mathrm{balance}}^{(k)}
=\alpha E\sum_e f_eP_e.
\]

Đây là một dạng tổng quát hóa thường dùng để giải thích, không phải công thức duy nhất cho mọi top-k router. Một số phương pháp tính load trên top-k gate weights, normalize theo assignment hoặc dùng objective khác. Khi tái lập paper/framework, cần dùng đúng định nghĩa của thuật toán.

### 4.4. Ví dụ mất cân bằng

Giả sử \(E=4\), \(T=100\), top-1:

| Expert | Load fraction \(f_e\) | Mean probability \(P_e\) |
| --- | ---: | ---: |
| 1 | 0.70 | 0.65 |
| 2 | 0.15 | 0.18 |
| 3 | 0.10 | 0.12 |
| 4 | 0.05 | 0.05 |

Ta có:

\[
E\sum_e f_eP_e
=4(0.70\cdot0.65+0.15\cdot0.18
+0.10\cdot0.12+0.05\cdot0.05)
=\boxed{1.986}.
\]

Phân phối đều lý tưởng cho giá trị xấp xỉ 1. Ví dụ cho thấy router đang tập trung vào expert 1. Auxiliary loss có thể thúc đẩy router mở rộng lựa chọn, nhưng nếu \(\alpha\) quá lớn, router có thể phân phối đều bất chấp nội dung token, làm giảm chuyên môn hóa và task quality.

### 4.5. Router z-loss

Ngoài load-balancing loss, một số mô hình dùng router z-loss để hạn chế logits router có độ lớn quá cao:

\[
\boxed{
\mathcal{L}_{z}
=\frac{1}{T}\sum_{t=1}^{T}
\left(\log\sum_{e=1}^{E}e^{z_{t,e}}\right)^2
}.
\]

Z-loss tác động đến độ lớn log-partition của router logits, hỗ trợ ổn định số học và giảm xu hướng logits tăng không kiểm soát. Nó **không phải** load-balancing loss: logits có thể ổn định về scale nhưng expert distribution vẫn lệch.

### 4.6. Tổng loss huấn luyện

Một objective tổng quát:

\[
\mathcal{L}_{\mathrm{total}}
=\mathcal{L}_{\mathrm{task}}
+\lambda_{\mathrm{bal}}\mathcal{L}_{\mathrm{balance}}
+\lambda_z\mathcal{L}_{z}
+\lambda_{\mathrm{other}}\mathcal{L}_{\mathrm{other}}.
\]

Các hệ số \(\lambda\) phải được ghi rõ. Nếu auxiliary loss quá yếu, router có thể collapse; nếu quá mạnh, router mất khả năng chuyên môn hóa. Theo dõi đồng thời task validation metric, load distribution, overflow và router entropy qua training steps.

### 4.7. Loss cân bằng không thay thế capacity management

Auxiliary loss chỉ tác động lên hành vi router theo thống kê của nhóm token; nó không bảo đảm mọi expert luôn dưới capacity ở từng batch. Với phân phối token thay đổi nhanh, một batch cụ thể vẫn có thể overflow dù load trung bình toàn epoch khá đều.

Vì vậy hệ thống cần cả:

1. **Learning objective:** khuyến khích router phân phối hợp lý.
2. **Capacity policy:** quy định số slot và cách xử lý token dư.
3. **Runtime monitoring:** phát hiện expert hot, communication bottleneck và overflow theo group/rank.

## 5. Các cách cân bằng routing ngoài auxiliary loss

### 5.1. Router noise và jitter

Thêm noise nhỏ vào router logits trong training có thể giúp khám phá expert, giảm việc một vài expert thắng liên tục do khác biệt khởi tạo ban đầu. Ví dụ:

\[
\tilde z_{t,e}=z_{t,e}+\epsilon_{t,e},
\]

với \(\epsilon\) lấy từ phân phối đã định nghĩa. Noise cần được tắt hoặc dùng theo chính sách rõ ràng ở inference. Noise quá lớn làm lựa chọn expert không ổn định và tăng variance của kết quả.

### 5.2. Random routing / tie-breaking

Khi nhiều expert có score gần bằng nhau, tie-breaking ngẫu nhiên hoặc random routing trong warm-up có thể giúp nhiều expert được thử. Tuy nhiên, routing ngẫu nhiên không phải giải pháp dài hạn nếu không có tín hiệu học chuyên môn hóa. Cần giữ seed và xác định rõ hành vi train/eval.

### 5.3. Expert capacity và token admission

Một cách điều chỉnh là cấp capacity theo load quan sát hoặc dùng quota động cho expert. Cách này có thể giảm drop nhưng làm shape/buffer biến động, gây khó cho compiler và distributed communication. Nếu capacity động được sử dụng, cần giới hạn tổng memory và ghi rõ quy tắc cấp slot.

### 5.4. Router regularization theo importance/load

Ngoài Switch loss, có thể phạt variance hoặc coefficient of variation của importance/load:

\[
\mathcal{L}_{\mathrm{CV}}
=\operatorname{CV}(I)^2
\quad\text{hoặc}\quad
\operatorname{CV}(L)^2.
\]

Nếu \(L\) lấy từ argmax/count thì thành phần này không khả vi trực tiếp theo router; dùng importance \(I\) hoặc surrogate differentiable để tạo gradient. Một số phương pháp dùng entropy regularization, Sinkhorn/balanced assignment hoặc constrained routing.

Không nên thêm tất cả regularizer cùng lúc. Chúng có thể đo những khía cạnh gần nhau nhưng gradient và mục tiêu khác nhau; hãy bắt đầu với baseline đơn giản, thêm từng loss và đo ablation.

### 5.5. Expert specialization là mục tiêu song song

Một MoE hữu ích cần cả **load đủ cân bằng** và **expert học được vai trò khác nhau**. Nếu ép mọi token phân phối đều theo cách cứng nhắc, router có thể mất khả năng chọn expert phù hợp. Ngược lại, nếu để router tự do hoàn toàn, một số expert có thể chết hoặc bị quá tải.

Do đó, mục tiêu thực tế là cân bằng trong giới hạn hiệu quả: không expert nào liên tục bị quá tải hoặc bỏ đói, nhưng token vẫn có thể được route theo nội dung. Cần đánh giá task quality và throughput, không tối ưu entropy bằng mọi giá.

## 6. Các chính sách xử lý token overflow

### 6.1. Drop token / drop assignment

Khi expert đã đủ \(C\) slot, assignment mới có thể bị loại khỏi expert path. Với top-1, token bị drop không nhận output từ expert. Với top-k, một token có thể còn một expert path khác dù một assignment bị drop.

Ưu điểm:

- Giữ kích thước buffer cố định, thuận lợi cho kernel và all-to-all.
- Giới hạn compute/memory theo capacity.
- Cách triển khai tương đối đơn giản.

Nhược điểm:

- Mất tín hiệu biến đổi từ expert cho token bị drop.
- Nếu overflow tập trung ở lớp hiếm hoặc domain cụ thể, chất lượng nhóm đó có thể giảm.
- Nếu drop nhiều, tăng capacity hoặc load-balancing loss có thể chỉ che triệu chứng.

Trong block Transformer có residual path, token vẫn có thể đi qua nhánh identity khi expert output bị bỏ, tùy thiết kế. Không nên nhầm điều này với việc expert đã xử lý token thành công.

### 6.2. Giữ assignment theo thứ tự ưu tiên

Khi expert có hơn \(C\) token, cần quy tắc chọn assignment nào được giữ:

- Thứ tự token trong batch.
- Gate weight cao nhất.
- Priority score có xét uncertainty hoặc token position.
- Quy tắc ngẫu nhiên có seed.

Giữ token có gate weight cao nhất thường bảo toàn các assignment router tự tin hơn, nhưng có thể thiên lệch về token dễ hoặc nhóm phổ biến. Giữ theo thứ tự batch có thể tạo thiên lệch vị trí nếu dữ liệu được sắp xếp theo sequence/domain. Cần ghi rõ quy tắc và kiểm tra phân phối token bị drop.

### 6.3. Reroute sang expert lựa chọn tiếp theo

Với top-k hoặc routing có danh sách candidate, khi expert ưu tiên đầy có thể thử expert tiếp theo trong thứ tự score. Ví dụ:

1. Tạo ranking expert theo logits cho mỗi token.
2. Thử expert đứng đầu.
3. Nếu expert đầy, chuyển assignment sang lựa chọn kế tiếp còn slot.
4. Dừng khi token được nhận đủ số expert mong muốn hoặc hết candidate.

Rerouting giảm drop nhưng làm tăng logic dispatch, có thể tăng số communication rounds hoặc khiến token đến expert có score thấp hơn. Cần xác định gate weight sau reroute: dùng score gốc rồi normalize các expert được nhận, hay tính lại phân phối trên các lựa chọn còn slot. Hai cách tạo output khác nhau.

### 6.4. Top-k partial routing và renormalization

Giả sử token chọn top-2 với gate weights \(g_1,g_2\), nhưng expert thứ hai overflow. Có thể:

- Giữ \(g_1F_1(x)\) và bỏ nhánh thứ hai.
- Chuẩn hóa lại trọng số nhánh còn sống thành 1, thành \(F_1(x)\).
- Reroute nhánh thứ hai tới expert kế tiếp.
- Đưa phần còn thiếu sang shared expert/residual path.

Nếu không renormalize, tổng trọng số expert output giảm khi một nhánh bị drop; nếu renormalize, nhánh còn lại nhận trọng số lớn hơn và thay đổi phân phối output. Đây là lựa chọn thuật toán, không phải chi tiết triển khai vô hại. Phải ghi rõ trong cấu hình và đánh giá.

### 6.5. Residual fallback

Một Transformer block thường có residual connection:

\[
y=x+\operatorname{MoE}(\operatorname{Norm}(x)).
\]

Nếu token không được expert nào nhận, implementation có thể đặt MoE contribution bằng 0 để output là \(y=x\) (hoặc residual sau các sublayer khác). Cách này bảo đảm token không biến mất khỏi luồng sequence, nhưng token đó **không được biến đổi bởi expert FFN** ở layer MoE.

Residual fallback dễ tích hợp nhưng nếu overflow rate cao, nhiều token đi qua nhiều MoE layer mà không nhận expert computation. Cần log tỷ lệ token thực sự được expert xử lý.

### 6.6. Shared expert hoặc always-on expert

Một shared expert nhận mọi token hoặc một nhánh dense luôn hoạt động có thể cung cấp năng lực nền, trong khi routed experts chuyên môn hóa phần còn lại:

\[
y_t=F_{\mathrm{shared}}(x_t)
+\sum_{e\in S_t}g_{t,e}F_e(x_t).
\]

Nếu routed assignments overflow, shared branch vẫn xử lý token. Điều này giảm phụ thuộc vào việc token có được routed expert nhận hay không, nhưng shared expert tạo compute cố định và có thể trở thành bottleneck riêng. Cần tách metric utilization của shared expert khỏi routed experts.

### 6.7. Dropless MoE

Dropless MoE không loại token chỉ vì expert vượt một capacity cố định; hệ thống thực thi số assignment thực tế bằng buffer động, grouped GEMM, block-sparse kernels hoặc cơ chế tương tự.

Ưu điểm:

- Không mất assignment do capacity clipping.
- Tránh bias do token bị drop ở expert nóng.
- Hữu ích khi muốn giữ đầy đủ top-k routing.

Đánh đổi:

- Kích thước expert batch biến động, khó tối ưu kernel.
- Expert nóng có thể tạo workload và memory spike.
- Communication/all-to-all vẫn chịu ảnh hưởng mất cân bằng.
- Cần runtime/kernels hỗ trợ hiệu quả; dropless không đồng nghĩa compute cân bằng.

Dropless giải quyết vấn đề **drop do capacity**, không tự giải quyết load imbalance hoặc expert collapse.

### 6.8. So sánh các overflow policy

| Policy | Giữ đủ expert assignments? | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- | --- |
| Drop overflow | Không | Buffer cố định, đơn giản | Mất expert signal |
| Top-k partial + renormalize | Một phần | Token vẫn có expert output | Output distribution đổi |
| Reroute | Có thể | Tận dụng slot còn trống | Routing phức tạp, expert phụ có score thấp |
| Residual fallback | Không thêm expert path | Token vẫn đi tiếp trong block | Không có FFN transform cho token bị drop |
| Shared expert | Có nhánh nền | Tăng coverage cho mọi token | Dense compute và bottleneck |
| Dropless | Có | Không drop vì capacity | Buffer/communication/compute biến động |

Không có policy tốt nhất cho mọi workload. Chọn theo chất lượng, throughput, latency tail, bộ nhớ, mức độ phân tán và khả năng triển khai.

## 7. Các chiến lược routing và hệ quả cân bằng

### 7.1. Token-choice routing

Token-choice là dạng phổ biến: mỗi token chọn top-1/top-k expert theo router scores. Ưu điểm là quyết định dựa trên nội dung token. Nhược điểm là nhiều token có thể đồng thời chọn cùng một expert, gây overload.

Capacity clipping và auxiliary loss thường được dùng để quản lý vấn đề này.

### 7.2. Expert-choice routing

Trong expert-choice, mỗi expert chọn một số token có score cao nhất từ tập token thay vì mỗi token tự chọn expert. Điều này đặt quota theo expert và có thể cân bằng số token nhận được tự nhiên hơn. Nhưng:

- Một token có thể được nhiều expert chọn hoặc không được expert nào chọn.
- Cần xử lý token không được chọn và token được chọn nhiều lần.
- Có thể thay đổi inductive bias và routing semantics.
- Việc chọn top tokens theo expert có chi phí/communication riêng.

Expert-choice không tương đương token-choice top-k với capacity cố định; khi so sánh phải giữ đúng định nghĩa số assignment và cách combine.

### 7.3. Hash routing và routing cố định

Hash routing ánh xạ token tới expert bằng một quy tắc cố định/deterministic (có thể dựa trên token ID hoặc đặc trưng rời rạc). Nó giảm chi phí router hoặc cung cấp phân phối ổn định, nhưng khả năng thích nghi theo nội dung thấp hơn learned gating. Hash có thể tạo cân bằng thống kê nếu thiết kế phù hợp, nhưng không bảo đảm token được gửi tới expert phù hợp về ngữ nghĩa.

### 7.4. Routing theo sequence/group

Một số mô hình định tuyến theo token, sequence, group hoặc block. Nếu nhiều token trong cùng sequence có nội dung tương tự, routing theo group có thể cải thiện locality/communication nhưng làm tải phụ thuộc phân phối sequence. Khi đo load, cần xác định đơn vị token/sequence/block và routing group.

## 8. Expert parallelism và bottleneck phân tán

### 8.1. Expert parallelism

Trong expert parallelism, các expert được phân bố trên nhiều GPU/rank. Router có thể nằm trên mỗi rank hoặc được replicated; token cần được gửi tới rank chứa expert đích. Một bước MoE thường có:

1. Router tính expert indices và gate weights.
2. Dispatch token activations tới rank sở hữu expert.
3. Expert FFN xử lý các token đã nhận.
4. Combine/gather output về rank chứa token gốc.
5. Cộng weighted expert output vào residual stream.

### 8.2. All-to-all communication

All-to-all trao đổi token giữa các rank: mỗi rank gửi các phần tensor tới các rank khác theo expert ownership. Khi số token mỗi expert lệch mạnh, một số rank nhận nhiều dữ liệu hơn và trở thành nút nghẽn; các rank khác phải chờ.

Chi phí step không chỉ là tổng FLOPs:

\[
T_{\mathrm{step}}\approx
T_{\mathrm{router}}+
T_{\mathrm{dispatch}}+
T_{\mathrm{expert}}+
T_{\mathrm{combine}}+
T_{\mathrm{other}},
\]

trong đó các giai đoạn có thể chồng lấp tùy implementation. Đây là mô hình phân tích khái quát, không phải tổng thời gian tuần tự chính xác.

### 8.3. Rank imbalance và expert imbalance

Nếu mỗi rank sở hữu nhiều expert, load cân bằng giữa expert chưa chắc đồng nghĩa cân bằng giữa rank; ngược lại, mỗi rank có tổng load tương đương nhưng một expert cụ thể có thể quá tải. Cần log:

- Token/assignment gửi tới từng expert.
- Tổng token/bytes gửi tới từng rank.
- Max/mean rank load và expert load.
- All-to-all send/receive bytes.
- Thời gian dispatch, expert compute và combine.
- Peak memory từng rank.

### 8.4. Microbatch và routing group

Batch nhỏ làm số token mỗi expert ít, phân phối load có variance cao hơn. Batch lớn thường làm load trung bình ổn định hơn nhưng tốn memory và có thể làm thay đổi training dynamics. Nếu capacity được tính riêng cho từng microbatch, overflow có thể cao hơn so với gom token của nhiều microbatch, nhưng gom lại có thể tăng latency/buffer.

Hãy so sánh cùng số token/optimizer step và ghi rõ capacity group. Không dùng số token toàn global batch để tính capacity nếu code thực tế cấp slot riêng theo microbatch/rank.

### 8.5. Topology và placement

Đặt các expert thường trao đổi token trên cùng node hoặc GPU gần nhau có thể giảm communication. Tuy nhiên, routing distribution thay đổi trong training; placement tối ưu ở một checkpoint có thể không còn tối ưu sau đó. Nếu dùng expert placement động, cần tính chi phí migration, đồng bộ và ổn định.

## 9. Thực hành PyTorch: đo load và xử lý top-1 capacity

Phần này xây một MoE tối giản để minh họa router, expert counts, auxiliary load-balancing loss và capacity clipping. Code chạy trên tensor PyTorch, không phụ thuộc thư viện MoE phân tán. Nó phù hợp để học cách tính và kiểm tra logic, **không phải implementation hiệu năng cao**: vòng lặp Python qua expert và phép gather/scatter không thay thế grouped GEMM hay all-to-all production.

### 9.1. Tính load, importance và overflow

~~~python
import math
import torch
import torch.nn.functional as F


def routing_statistics(router_logits, top_k=1, capacity_factor=1.25):
    # router_logits: [T, E]
    if router_logits.ndim != 2:
        raise ValueError("router_logits phải có shape [T, E].")
    tokens, experts = router_logits.shape
    if tokens == 0 or experts == 0:
        raise ValueError("Cần ít nhất một token và một expert.")
    if not 1 <= top_k <= experts:
        raise ValueError("top_k phải thuộc [1, E].")

    probabilities = F.softmax(router_logits.float(), dim=-1)
    top_values, top_indices = probabilities.topk(top_k, dim=-1)
    assignment_counts = torch.bincount(
        top_indices.reshape(-1), minlength=experts
    )

    total_assignments = tokens * top_k
    capacity = max(
        1,
        math.ceil(capacity_factor * total_assignments / experts),
    )
    overflow_per_expert = (assignment_counts - capacity).clamp_min(0)
    overflow_assignments = int(overflow_per_expert.sum().item())

    load_fraction = assignment_counts.float() / total_assignments
    importance_fraction = probabilities.mean(dim=0)
    mean_load = assignment_counts.float().mean()
    load_cv = (
        assignment_counts.float().std(unbiased=False)
        / mean_load.clamp_min(1e-8)
    )
    max_to_mean = (
        assignment_counts.float().max() / mean_load.clamp_min(1e-8)
    )
    entropy = -(
        load_fraction
        * load_fraction.clamp_min(1e-8).log()
    ).sum()
    normalized_entropy = entropy / math.log(experts) if experts > 1 else 0.0

    return {
        "probabilities": probabilities,
        "top_values": top_values,
        "top_indices": top_indices,
        "assignment_counts": assignment_counts,
        "capacity": capacity,
        "overflow_per_expert": overflow_per_expert,
        "overflow_rate": overflow_assignments / total_assignments,
        "load_fraction": load_fraction,
        "importance_fraction": importance_fraction,
        "load_cv": load_cv,
        "max_to_mean": max_to_mean,
        "normalized_entropy": normalized_entropy,
    }
~~~

Hàm dùng top-k assignments để tính counts và capacity. Nó **chưa dispatch** token hoặc áp dụng drop/reroute. Trong một implementation thực tế, cần thống nhất liệu `assignment_counts` được đo trước capacity hay sau capacity; ở đây đo trước capacity để thấy nhu cầu thực tế của router.

### 9.2. Auxiliary loss cho top-1

~~~python
def switch_load_balancing_loss(router_logits):
    # Switch-style top-1 auxiliary loss, chưa nhân hệ số alpha.
    # router_logits: [T, E]
    tokens, experts = router_logits.shape
    probabilities = F.softmax(router_logits.float(), dim=-1)
    selected = probabilities.argmax(dim=-1)
    load_fraction = F.one_hot(
        selected, num_classes=experts
    ).float().mean(dim=0)
    importance_fraction = probabilities.mean(dim=0)

    # Load là rời rạc; gradient đi qua mean router probabilities.
    loss = experts * torch.sum(
        load_fraction.detach() * importance_fraction
    )
    return loss


def router_z_loss(router_logits):
    log_partition = torch.logsumexp(
        router_logits.float(), dim=-1
    )
    return log_partition.square().mean()
~~~

Khi huấn luyện, tổng loss có thể là `task_loss + alpha * balance_loss + z_coef * z_loss`. Hệ số `alpha` và `z_coef` phụ thuộc mô hình, scale loss và số expert; cần tune trên validation, không lấy một giá trị mặc định làm chuẩn phổ quát.

### 9.3. MoE top-1 với capacity và drop policy

Implementation minh họa dưới đây giữ tối đa \(C\) token cho mỗi expert. Nếu expert nhận quá nhiều token, ưu tiên token có gate probability cao hơn. Token overflow nhận MoE contribution bằng 0; residual path bên ngoài vẫn truyền hidden state.

~~~python
from torch import nn


class FeedForwardExpert(nn.Module):
    def __init__(self, d_model, d_hidden):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model, d_hidden),
            nn.GELU(),
            nn.Linear(d_hidden, d_model),
        )

    def forward(self, x):
        return self.net(x)


class Top1CapacityMoE(nn.Module):
    def __init__(
        self, d_model, d_hidden, num_experts,
        capacity_factor=1.25,
    ):
        super().__init__()
        if num_experts < 1:
            raise ValueError("num_experts phải >= 1.")
        if capacity_factor <= 0:
            raise ValueError("capacity_factor phải dương.")
        self.router = nn.Linear(d_model, num_experts, bias=False)
        self.experts = nn.ModuleList([
            FeedForwardExpert(d_model, d_hidden)
            for _ in range(num_experts)
        ])
        self.num_experts = num_experts
        self.capacity_factor = capacity_factor

    def forward(self, hidden_states):
        # hidden_states: [B, S, D]
        batch, sequence, width = hidden_states.shape
        flat = hidden_states.reshape(-1, width)
        token_count = flat.shape[0]
        expert_count = self.num_experts
        if token_count == 0:
            raise ValueError("Không hỗ trợ batch rỗng.")

        router_logits = self.router(flat)
        router_probs = F.softmax(router_logits.float(), dim=-1)
        gate_weights, expert_indices = router_probs.max(dim=-1)
        capacity = max(
            1,
            math.ceil(
                self.capacity_factor * token_count / expert_count
            ),
        )

        # Zero output cho token bị overflow; residual stream xử lý bên ngoài.
        moe_output = torch.zeros_like(flat)
        accepted = torch.zeros(
            token_count, dtype=torch.bool, device=flat.device
        )
        counts = torch.bincount(
            expert_indices, minlength=expert_count
        )

        for expert_id, expert in enumerate(self.experts):
            candidates = torch.nonzero(
                expert_indices == expert_id, as_tuple=False
            ).flatten()
            if candidates.numel() == 0:
                continue

            # Giữ capacity assignment có gate score cao nhất.
            candidate_scores = gate_weights.index_select(0, candidates)
            keep_count = min(capacity, candidates.numel())
            keep_positions = torch.topk(
                candidate_scores, k=keep_count, largest=True
            ).indices
            token_ids = candidates.index_select(0, keep_positions)

            expert_input = flat.index_select(0, token_ids)
            expert_output = expert(expert_input)
            selected_gates = gate_weights.index_select(0, token_ids)
            weighted_output = (
                expert_output
                * selected_gates.to(dtype=expert_output.dtype).unsqueeze(-1)
            ).to(dtype=flat.dtype)
            moe_output = moe_output.index_copy(
                0, token_ids, weighted_output
            )
            accepted[token_ids] = True

        balance_loss = switch_load_balancing_loss(router_logits)
        z_loss = router_z_loss(router_logits)
        overflow_rate = 1.0 - accepted.float().mean()

        stats = {
            "capacity": capacity,
            "pre_capacity_counts": counts.detach(),
            "accepted_tokens": int(accepted.sum().item()),
            "dropped_tokens": int((~accepted).sum().item()),
            "dropped_token_rate": float(overflow_rate.detach().item()),
            "balance_loss": balance_loss,
            "z_loss": z_loss,
        }
        return moe_output.reshape(batch, sequence, width), stats
~~~

Ví dụ sử dụng:

~~~python
torch.manual_seed(7)
moe = Top1CapacityMoE(
    d_model=64,
    d_hidden=128,
    num_experts=4,
    capacity_factor=1.25,
)
hidden = torch.randn(2, 32, 64)
expert_branch, stats = moe(hidden)

# Residual fallback: token overflow vẫn giữ hidden state gốc.
block_output = hidden + expert_branch
task_loss = block_output.square().mean()
total_loss = (
    task_loss
    + 0.01 * stats["balance_loss"]
    + 1e-3 * stats["z_loss"]
)
total_loss.backward()

print("Output:", tuple(block_output.shape))
print("Capacity:", stats["capacity"])
print("Pre-capacity counts:", stats["pre_capacity_counts"].tolist())
print("Dropped token rate:", stats["dropped_token_rate"])
~~~

Đây là ví dụ top-1 với **drop policy** và residual fallback. Nó ưu tiên gate score cao nhất trong từng expert; không reroute sang expert thứ hai. `pre_capacity_counts` phản ánh router trước clipping; `dropped_token_rate` là tỷ lệ token không được expert nào nhận. Trong top-1, hai cách đếm assignment overflow và dropped token trùng nhau; với top-k thì không.

### 9.4. Các kiểm tra cần thêm trong một hệ thống thật

Trước khi dùng implementation MoE cho mô hình lớn, cần bổ sung:

- Mask/padding token để token padding không chiếm capacity.
- Routing groups và capacity theo microbatch/expert-parallel group.
- Distributed dispatch/combine và gradient qua all-to-all.
- Xử lý expert không có token, expert output dtype và mixed precision.
- Chính sách overflow rõ ràng, bao gồm partial top-k/rerouting nếu có.
- Logging load trước/sau capacity, per-rank latency và peak memory.
- Unit tests cho zero token, một expert, capacity nhỏ, expert không được chọn và tất cả token vào cùng một expert.

Vòng lặp Python và `index_copy` trong ví dụ ưu tiên khả năng đọc. Với production, nên dùng implementation MoE đã tối ưu và đã kiểm chứng đúng semantics của routing/capacity.

## 10. Top-k overflow và các biến thể xử lý

### 10.1. Tính overflow assignment cho top-k

Với top-k, mỗi token tạo \(k\) assignment. Capacity được tính theo tổng assignment \(Tk\), và một token có thể giữ một số nhánh nhưng mất các nhánh còn lại:

~~~python
def topk_capacity_summary(router_logits, top_k, capacity_factor):
    stats = routing_statistics(
        router_logits,
        top_k=top_k,
        capacity_factor=capacity_factor,
    )
    indices = stats["top_indices"]       # [T, k]
    values = stats["top_values"]         # [T, k]
    experts = router_logits.shape[-1]
    capacity = stats["capacity"]

    # Đếm số assignment trước capacity.
    counts = torch.bincount(indices.reshape(-1), minlength=experts)
    overflow_by_expert = (counts - capacity).clamp_min(0)
    assignment_overflow_rate = (
        overflow_by_expert.sum().float() / (indices.numel())
    )

    # Tỷ lệ token có ít nhất một assignment bị overflow không thể suy ra
    # chỉ từ counts; cần biết assignment cụ thể nào được giữ.
    return {
        "capacity": capacity,
        "counts": counts,
        "overflow_by_expert": overflow_by_expert,
        "assignment_overflow_rate": assignment_overflow_rate,
        "top_indices": indices,
        "top_values": values,
    }
~~~

Đoạn code trên tóm tắt nhu cầu theo expert, chưa chọn assignment được giữ. Để tính partial-overflow token rate chính xác, phải tạo một mask accepted shape \([T,k]\) sau khi áp dụng capacity cho từng expert, rồi:

\[
r_{\mathrm{partial-token}}
=\frac{1}{T}\sum_t
\mathbb{1}\left[\sum_{j=1}^{k}a_{t,j}<k\right],
\]

trong đó \(a_{t,j}=1\) nếu assignment thứ \(j\) của token \(t\) được nhận.

### 10.2. Reroute top-k theo candidate ranking

Một cách reroute đơn giản là duyệt expert theo thứ tự score giảm dần của từng token, chỉ nhận assignment khi expert còn slot. Với mỗi token, dừng khi đã được nhận đủ \(k\) expert hoặc đã thử hết expert. Đây là một thuật toán tham khảo; trong hệ thống lớn, cần vector hóa và đồng bộ quota để tránh dispatch tuần tự.

Pseudocode:

~~~python
# logits: [T, E]; capacity: số slot/expert; top_k: số expert/token
scores = logits.softmax(dim=-1)
ranked_experts = scores.argsort(dim=-1, descending=True)
remaining = [capacity] * num_experts
accepted = [[] for _ in range(num_tokens)]

for token_id in range(num_tokens):
    for expert_id in ranked_experts[token_id]:
        expert_id = int(expert_id)
        if remaining[expert_id] > 0:
            accepted[token_id].append(expert_id)
            remaining[expert_id] -= 1
        if len(accepted[token_id]) == top_k:
            break
~~~

Nếu token không nhận đủ \(k\) expert sau khi thử hết candidate, nó có partial routing. Khi đó cần quy định có dùng ít expert hơn, fallback hay drop token. Nếu combine dùng gate weights ban đầu, tổng trọng số có thể nhỏ hơn 1; nếu normalize lại, phải chia cho tổng weights của expert được nhận và xử lý trường hợp tổng bằng 0.

### 10.3. Top-k gate normalization

Với xác suất softmax toàn bộ \(E\) expert, tổng xác suất top-k nói chung nhỏ hơn 1:

\[
\sum_{e\in S_t}p_{t,e}\leq1.
\]

Hai lựa chọn thường gặp:

- Giữ nguyên \(g_{t,e}=p_{t,e}\): tổng expert contribution có thể nhỏ hơn 1.
- Chuẩn hóa \(g_{t,e}=p_{t,e}/\sum_{j\in S_t}p_{t,j}\): các expert được chọn có trọng số tổng bằng 1.

Khi overflow làm một số assignment bị loại, có thể normalize trên các expert còn sống hoặc giữ nguyên gate weight. Đây là khác biệt quan trọng khi tái lập mô hình; không nên chỉ ghi “top-2 routing” mà bỏ qua cách normalize.

### 10.4. Token-choice và expert-choice: so sánh vận hành

| Câu hỏi | Token-choice | Expert-choice |
| --- | --- | --- |
| Ai khởi tạo lựa chọn? | Token chọn expert | Expert chọn token |
| Số expert/token | Thường top-k cố định trước overflow | Có thể thay đổi theo số expert chọn token |
| Quota mỗi expert | Cần capacity hoặc policy khác | Thường được giới hạn trực tiếp theo quota |
| Token không được chọn | Có thể bị drop khi capacity không đủ | Có thể không được expert nào chọn |
| Token được nhiều expert chọn | Tối đa \(k\) | Có thể nhiều expert cùng chọn |
| Đặc điểm | Quyết định trực tiếp theo token | Dễ kiểm soát expert load nhưng semantics khác |

Để so sánh hai chiến lược, cần giữ cùng backbone, dữ liệu, số expert/compute budget, optimizer schedule và cách xử lý token không được chọn. Cần báo phân phối số expert thực nhận trên mỗi token, không chỉ capacity.

## 11. Theo dõi router trong quá trình huấn luyện

### 11.1. Theo dõi theo step và theo epoch

Load trung bình toàn epoch có thể che giấu batch overflow. Nên lưu:

- Per-step/per-group counts và overflow rate.
- Mean, p50, p95, max load của expert.
- CV/MMR và routing entropy.
- Mean gate probability/importance mỗi expert.
- Tỷ lệ token bị drop hoàn toàn và partial overflow.
- Task loss, auxiliary loss, z-loss.
- Step time, all-to-all time, rank idle time và peak memory.

Ở cuối epoch, tổng hợp mean và percentile của các metric step-level, không chỉ tính load trên tất cả token gộp lại. Hai mô hình có cùng tổng load epoch có thể có peak overload rất khác nhau.

### 11.2. Expert starvation và expert collapse

Một expert có load bằng 0 trong một batch không nhất thiết là vấn đề; số token có thể ít và nội dung batch không cần expert đó. Nhưng nếu expert không nhận token trong nhiều step/epoch:

- Tham số expert gần như không được cập nhật.
- Router không nhận đủ tín hiệu để học lựa chọn expert đó.
- Effective model capacity thấp hơn số tham số khai báo.
- Các expert còn lại bị nóng hơn và overflow nhiều hơn.

Nên đo số step liên tiếp expert không được sử dụng, số token/epoch và gradient norm của expert. Nếu một expert không có token, gradient của expert đó có thể là `None`; optimizer weight decay hoặc distributed synchronization có thể xử lý khác nhau tùy framework.

### 11.3. Router entropy cần được đọc cùng load

Router probability entropy theo token:

\[
H_t=-\sum_e p_{t,e}\log(p_{t,e}+\epsilon).
\]

Mean token entropy cho biết router phân phối xác suất của từng token tập trung hay phân tán. Routing load entropy lại đo phân phối expert được chọn trên nhiều token. Hai metric trả lời câu hỏi khác nhau:

- Token entropy thấp nhưng load đều: mỗi token tự tin chọn một expert, nhưng các token khác nhau chọn các expert khác nhau.
- Token entropy cao nhưng load lệch: router chưa chắc chắn trên từng token nhưng argmax vẫn tập trung vào một số expert.
- Cả hai cao: xác suất rộng và assignments trải trên nhiều expert; chưa chứng minh task quality tốt.

Không nên dùng entropy làm đại diện duy nhất cho load balancing.

### 11.4. Capacity utilization

Utilization theo expert:

\[
u_e=\frac{\min(L_e,C)}{C}.
\]

Nếu tính sau capacity, \(u_e\in[0,1]\). Utilization trung bình:

\[
\bar u=\frac{1}{E}\sum_eu_e.
\]

Utilization thấp có thể do capacity factor quá cao hoặc load chưa tận dụng đều. Utilization cao ở mọi expert không nhất thiết tốt nếu overflow rate cũng cao; cần log cả pre-capacity load và số assignment bị drop.

### 11.5. Dashboard chẩn đoán

Một dashboard MoE hữu ích nên có ít nhất bốn nhóm:

1. **Routing:** heatmap expert × step, load histogram, importance, entropy.
2. **Capacity:** capacity/expert, utilization, overflow/drop theo expert và theo lớp.
3. **Quality:** task loss, validation metric, rare-token/sequence/domain metric.
4. **Systems:** per-rank tokens/bytes, all-to-all latency, expert compute time, peak memory.

Khi expert 3 có load cao và rank chứa expert 3 chậm, có thể xác định nút nghẽn hệ thống. Khi load đều nhưng validation giảm, cần xem router đang bị regularize quá mạnh hoặc chuyên môn hóa bị suy yếu.

## 12. Thiết kế thí nghiệm và điều chỉnh capacity

### 12.1. Bắt đầu bằng baseline có thể tái lập

Trước khi tune load balancing, lưu một baseline MoE với:

- Số expert \(E\), top-k, router type và cách normalize gate weights.
- Capacity factor, capacity group và overflow policy.
- Auxiliary loss coefficients và z-loss coefficient.
- Batch/microbatch size, sequence length và số token hợp lệ.
- Expert placement, expert-parallel degree và communication backend.
- Optimizer, learning rate, warm-up, scheduler, seed và precision.

Ghi cả task validation metric và systems metrics. Nếu chỉ lưu model loss, không thể xác định mô hình chậm vì router mất cân bằng, capacity thấp hay all-to-all communication.

### 12.2. Sweep capacity factor

Có thể bắt đầu thử một dải capacity factor như 1.0, 1.1, 1.25, 1.5 và 2.0, nhưng giá trị phù hợp phụ thuộc \(T,E,k\), routing distribution và implementation. Với mỗi cấu hình, đo:

- Assignment overflow rate và fully dropped-token rate.
- Mean/max expert utilization.
- Padding/unused capacity.
- Peak memory và bytes communicated.
- Step time, throughput và p95 latency.
- Task validation loss/quality.

Nếu capacity tăng làm overflow gần 0 nhưng throughput giảm mạnh và task metric không đổi, capacity có thể đang cấp quá nhiều buffer. Nếu capacity thấp làm drop tăng và validation xấu, tăng capacity hoặc cải thiện router có thể cần thiết.

### 12.3. Sweep hệ số auxiliary loss

Thử một dải \(\lambda_{\mathrm{bal}}\) từ nhỏ đến vừa phải, theo log scale nếu phù hợp. Giữ nguyên capacity và các điều kiện khác để cô lập tác động. Theo dõi:

- Load CV/MMR có giảm không?
- Router entropy thay đổi thế nào?
- Expert starvation có giảm không?
- Task quality và convergence có suy giảm không?
- Overflow giảm do load cân bằng hơn hay chỉ do gate behavior thay đổi?

Không chọn hệ số chỉ theo mức cân bằng tốt nhất. Một router phân phối hoàn toàn đều nhưng không còn chuyên môn hóa có thể làm task loss xấu hơn.

### 12.4. Tách tác động của routing và capacity policy

Một bảng ablation tối thiểu:

| Run | Auxiliary balance loss | Capacity factor | Overflow policy | Mục tiêu |
| --- | --- | ---: | --- | --- |
| R0 | Tắt | 1.25 | Drop | Baseline |
| R1 | Bật mức thấp | 1.25 | Drop | Đo tác động load-balancing |
| R2 | Bật mức vừa | 1.25 | Drop | Kiểm tra trade-off quality/balance |
| R3 | Như R1 | 1.0 | Drop | Kiểm tra capacity thấp |
| R4 | Như R1 | 1.5 | Drop | Kiểm tra capacity cao |
| R5 | Như R1 | 1.25 | Reroute | Đo tác động overflow policy |

Các run phải dùng cùng data order/split, seed protocol, số token huấn luyện và budget optimizer steps. Nếu thay policy làm compute thực tế khác, báo cả wall-clock và token/expert FLOPs để người đọc hiểu ngân sách.

### 12.5. Nhiều seed và phân phối token

Router có thể nhạy với initialization và thứ tự batch. Chạy nhiều seed hoặc ít nhất lặp các cấu hình cuối, báo mean/std của:

- Task metric.
- Load CV/MMR.
- Overflow/drop rate.
- Throughput và p95 step time.

Nếu dữ liệu có sequence length khác nhau, báo số token hợp lệ sau padding mask; không tính padding tokens như token thực trong load/capacity. Nếu có nhiều domain, đo load theo domain để phát hiện router chỉ cân bằng tổng thể nhưng bỏ đói một nhóm.

### 12.6. Chọn metric chính theo mục tiêu

Nếu mục tiêu là chất lượng ngôn ngữ, chọn task metric phù hợp (validation loss/perplexity hoặc metric downstream) làm tiêu chí chính, rồi dùng load/overflow để giải thích hiệu năng hệ thống. Nếu mục tiêu là throughput, chọn tokens/second hoặc latency dưới một ràng buộc quality tối thiểu. Nếu mục tiêu là triển khai edge/giới hạn bộ nhớ, peak memory và p95 latency có thể quan trọng hơn mean throughput.

Không có một “load balance score” duy nhất đại diện toàn bộ MoE. Cần định nghĩa tiêu chí lựa chọn trước khi xem test.

## 13. Lỗi thường gặp và cách chẩn đoán

| Lỗi/hiểu nhầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tính capacity theo \(T/E\) trong top-k | Thiếu slot vì có \(Tk\) assignments | Dùng \(C=\lceil c_fTk/E\rceil\) nếu capacity tính theo assignment |
| Dùng số token padded | Capacity bị cấp quá mức và load metric sai | Mask padding trước routing và thống kê |
| Chỉ đo load sau clipping | Không thấy nhu cầu router ban đầu | Log pre-capacity và post-capacity counts |
| Coi importance là load | Nhầm xác suất với lựa chọn rời rạc | Báo cả \(I_e\) và \(L_e\) |
| Chỉ log trung bình epoch | Batch overflow bị che giấu | Lưu step/group distributions và percentiles |
| Tăng capacity factor để che router collapse | Memory/communication tăng nhưng expert hot còn tồn tại | Theo dõi CV/MMR và auxiliary objective |
| Auxiliary loss quá mạnh | Router đều nhưng chuyên môn hóa/task quality suy giảm | Sweep hệ số, đo quality và entropy cùng load |
| Dùng entropy làm metric cân bằng duy nhất | Entropy cao có thể đi cùng router không hiệu quả | Báo load counts, importance, CV/MMR, overflow |
| Drop token mà không log | Không biết token nào mất expert computation | Log dropped/partial tokens theo expert/class/domain |
| Reroute nhưng không normalize gate weights rõ ràng | Scale output thay đổi khó tái lập | Ghi quy tắc giữ/chuẩn hóa gate weights |
| Expert không nhận token trong thời gian dài | Expert starvation, tham số không được học | Theo dõi zero-load steps và expert gradients |
| Coi residual fallback là expert xử lý thành công | Đánh giá thấp tỷ lệ token bị drop khỏi MoE | Báo tỷ lệ token có expert output riêng |
| Đánh giá token-choice và expert-choice bằng cùng công thức không kiểm tra | So sánh sai semantics | Định nghĩa assignment/token count theo từng router |
| Coi dropless là load-balanced | Expert nóng vẫn tạo bottleneck | Đo max expert/rank load và tail latency |
| Chỉ đo expert load, bỏ qua rank load | All-to-all và rank placement có thể nghẽn | Log per-rank bytes, compute time và idle time |
| Capacity toàn batch nhưng code dùng microbatch | Slot thực tế không khớp, overflow bất ngờ | Xác định chính xác routing group |
| Tune capacity/threshold trên test | Test mất tính độc lập | Dùng validation và đóng băng policy trước test |

### 13.1. Cây chẩn đoán nhanh

~~~mermaid
flowchart TD
    A["MoE chậm hoặc quality giảm"] --> B{"Overflow cao?"}
    B -->|Có| C{"Load CV/MMR cao?"}
    C -->|Có| D["Kiểm tra router loss, top-k và expert starvation"]
    C -->|Không| E["Kiểm tra capacity factor, group size và padding"]
    B -->|Không| F{"Rank latency lệch?"}
    F -->|Có| G["Kiểm tra expert placement và all-to-all"]
    F -->|Không| H["Kiểm tra expert compute, kernel và task objective"]
    D --> I["Ablation + validation"]
    E --> I
    G --> I
    H --> I
~~~

## 14. Bài tập thực hành và tự đối chiếu

Hãy giải từng bài độc lập trước khi mở đáp án. Các số liệu dưới đây là giả định để luyện tính toán, không phải kết quả benchmark.

### Bài 1 — Capacity top-1

Một routing group có \(T=1536\) token, \(E=12\) expert, top-1 và capacity factor \(c_f=1.25\). Tính capacity mỗi expert và tổng số slot. Nếu load thực tế lớn nhất là 210 assignment, expert đó overflow bao nhiêu token?

### Bài 2 — Capacity top-2

Có \(T=2048\), \(E=16\), top-2, \(c_f=1.1\). Tính tổng assignment, capacity mỗi expert và tổng capacity. Giải thích vì sao capacity phải tính theo assignment thay vì số token.

### Bài 3 — Overflow rate

Với 4 expert, capacity mỗi expert là 100. Pre-capacity counts lần lượt là 120, 90, 110, 80. Tính overflow assignment từng expert, tổng overflow và overflow rate nếu top-1 có \(T=400\) token.

### Bài 4 — CV và max-to-mean

Load của 4 expert là \([100,100,100,100]\). Sau đó một batch khác có load \([250,50,50,50]\). Tính mean, population standard deviation, CV và max-to-mean cho hai batch. So sánh mức mất cân bằng.

### Bài 5 — Switch auxiliary loss

Với \(E=4\), load fractions \(f=[0.25,0.25,0.25,0.25]\), importance \(P=[0.25,0.25,0.25,0.25]\). Tính \(E\sum_e f_eP_e\). Sau đó dùng \(f=[0.7,0.1,0.1,0.1]\) và \(P=[0.65,0.15,0.1,0.1]\), tính giá trị mới. Chưa nhân hệ số \(\alpha\).

### Bài 6 — Top-k partial overflow

Một token có top-2 experts A và B với gate weights 0.7 và 0.2 (softmax trên toàn bộ experts). Expert B overflow, A còn slot.

1. Nếu giữ nguyên gate weights, tổng trọng số expert output còn lại là bao nhiêu?
2. Nếu normalize lại trên nhánh còn sống, gate weight của A là bao nhiêu?
3. Hai policy có thể tạo khác biệt gì trong scale output?

### Bài 7 — Phân biệt importance và load

Hai expert A và B có importance fraction lần lượt 0.45 và 0.35, nhưng load fraction là 0.20 và 0.60. Nêu ít nhất hai lý do có thể tạo ra khác biệt này và một metric cần xem thêm.

### Bài 8 — Drop và residual fallback

Một batch có 1.000 token, trong đó 80 token bị drop khỏi expert path. Block dùng residual fallback \(y=x+\operatorname{MoE}(x)\), và MoE contribution của token bị drop bằng 0.

1. Dropped-token rate là bao nhiêu?
2. Token bị drop có biến mất khỏi sequence không?
3. Vì sao không được báo rằng 100% token đã được expert xử lý?

### Bài 9 — Chẩn đoán hệ thống phân tán

Load CV giữa expert thấp, overflow gần 0, nhưng p95 step time cao và một rank chậm hơn các rank khác. Nêu ba nguyên nhân có thể xảy ra và các số đo cần thu thập.

### Bài 10 — Thiết kế ablation

Bạn muốn kiểm tra liệu auxiliary load-balancing loss có cải thiện throughput mà không làm giảm task quality. Hãy thiết kế tối thiểu ba run, nêu các yếu tố giữ cố định, metric chính/phụ và cách dùng validation/test.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** \(C=\lceil1.25\cdot1536/12\rceil=\lceil160\rceil=\boxed{160}\). Tổng slot \(12\cdot160=\boxed{1920}\). Expert load 210 overflow \(210-160=\boxed{50}\) token.

**Bài 2.** Tổng assignment \(2048\cdot2=\boxed{4096}\). Capacity \(C=\lceil1.1\cdot4096/16\rceil=\lceil281.6\rceil=\boxed{282}\). Tổng capacity \(16\cdot282=\boxed{4512}\). Top-2 tạo hai assignment/token, nên dùng \(Tk\); dùng \(T\) sẽ cấp thiếu slot theo đúng định nghĩa capacity này.

**Bài 3.** Overflow lần lượt \([20,0,10,0]\), tổng \(O=30\). Overflow rate \(30/400=\boxed{0.075=7.5\%}\).

**Bài 4.** Batch 1: mean \(100\), population std \(0\), CV \(0\), MMR \(1\). Batch 2: mean \(100\), population std \(=\sqrt{(150^2+3\cdot50^2)/4}=\sqrt{7500}\approx86.60\), CV \(\approx\boxed{0.866}\), MMR \(250/100=\boxed{2.5}\). Batch 2 mất cân bằng lớn hơn.

**Bài 5.** Phân phối đều: \(4\cdot4(0.25\cdot0.25)=\boxed{1.0}\). Phân phối lệch: \(4(0.7\cdot0.65+0.1\cdot0.15+0.1\cdot0.1+0.1\cdot0.1)=4(0.49)=\boxed{1.96}\).

**Bài 6.** Giữ nguyên gate weight thì tổng còn \(0.7\). Normalize trên nhánh còn sống thì A nhận \(0.7/0.7=\boxed{1.0}\). Policy normalize làm nhánh A đóng góp mạnh hơn; giữ nguyên làm tổng expert contribution nhỏ hơn và có thể thay đổi scale so với token không overflow.

**Bài 7.** Importance cao nhưng load thấp có thể vì expert thường đứng gần top-k nhưng ít khi đứng trong top-k; xác suất được phân bổ mềm nhưng lựa chọn rời rạc nghiêng về expert khác; hoặc top-k/capacity clipping làm load thực nhận khác. Cần xem router score rank, pre/post-capacity counts, gate probability histogram và overflow.

**Bài 8.** Drop rate \(80/1000=\boxed{8\%}\). Token không biến mất khỏi sequence vì residual trả \(y=x\) cho token đó (giả định các sublayer khác vẫn hoạt động). Chỉ 920 token nhận expert branch; không thể nói 100% được expert xử lý.

**Bài 9.** Có thể do expert placement khiến rank đó nhận nhiều bytes dù số expert load tương đương; all-to-all/network contention; GPU/rank phần cứng hoặc kernel chậm; sequence/token padding khác; hoặc synchronization/straggler. Cần log per-rank send/receive bytes, all-to-all time, expert compute time, GPU utilization, peak memory, token counts theo rank và communication overlap.

**Bài 10.** R0 tắt auxiliary loss; R1 dùng hệ số nhỏ; R2 dùng hệ số vừa. Giữ E, top-k, capacity factor, overflow policy, data order, seed protocol, token budget, optimizer và precision. Metric chính là task validation quality và throughput/step time; phụ gồm load CV/MMR, overflow/drop, entropy, peak memory và per-rank latency. Chọn hệ số trên validation, đóng băng rồi chỉ đánh giá test cuối một lần.

</details>

## 15. Checklist trước khi phát hành MoE

- [ ] Ghi rõ router type, top-k, gate normalization và routing group.
- [ ] Tính capacity từ số assignment \(Tk\), số expert \(E\) và capacity factor.
- [ ] Mask padding/invalid tokens trước routing và load statistics.
- [ ] Định nghĩa rõ token-choice/expert-choice và cách tính load.
- [ ] Log pre-capacity load, post-capacity accepted counts và overflow.
- [ ] Phân biệt assignment overflow, partial-overflow token và fully dropped token.
- [ ] Theo dõi load, importance, CV, MMR, entropy và utilization cùng nhau.
- [ ] Xác định auxiliary load-balancing loss, z-loss và hệ số tương ứng.
- [ ] Chọn overflow policy: drop, reroute, partial top-k, fallback, shared expert hoặc dropless.
- [ ] Ghi quy tắc giữ token và normalize gate weights sau overflow.
- [ ] Đo per-rank bytes, all-to-all time, expert compute time và peak memory.
- [ ] Kiểm tra expert starvation và router collapse qua nhiều step/epoch.
- [ ] Ablation capacity factor và balance-loss coefficient trên validation.
- [ ] Chạy nhiều seed hoặc báo biến thiên nếu kết quả nhạy với routing.
- [ ] Đánh giá task quality và throughput; không tối ưu cân bằng tải đơn lẻ.
- [ ] Giữ test độc lập cho đánh giá cuối và lưu cấu hình để tái lập.

**Kết luận:** Trong MoE, cân bằng tải quyết định cách token được phân phối giữa expert, còn capacity quyết định số assignment mỗi expert có thể xử lý trong một routing group. Cần đo cả load rời rạc, importance xác suất, CV/MMR, entropy, utilization và overflow để hiểu router đang hoạt động thế nào. Auxiliary load-balancing loss giúp tránh expert collapse nhưng không thay thế capacity policy. Token dropping, rerouting, residual/shared-expert fallback và dropless MoE đều có trade-off về chất lượng, compute, memory và communication. Một hệ thống MoE tốt phải cân bằng **task quality, expert specialization, throughput và độ ổn định phân tán**, được chứng minh bằng thí nghiệm có kiểm soát.
