# Graph attention và trọng số đóng góp từ hàng xóm

**Graph Attention Network (GAT)** là một kiến trúc mạng nơ-ron đồ thị dùng cơ chế attention để xác định mức độ đóng góp tương đối của các nút lân cận khi cập nhật biểu diễn cho một nút. Thay vì tổng hợp thông tin từ mọi hàng xóm với cùng một quy tắc cố định, GAT học điểm tương thích giữa nút đích và từng nút nguồn, chuẩn hóa các điểm đó trong neighborhood rồi dùng chúng làm trọng số cho message passing.

Trong một lớp GAT, nút $i$ nhận thông điệp từ các nút $j$ thuộc neighborhood của nó. Attention coefficient $\alpha_{ij}$ biểu thị tỷ trọng mà thông điệp từ $j$ đóng góp vào cập nhật của $i$ ở một head cụ thể. Các trọng số này phụ thuộc vào biểu diễn nút, cấu trúc cạnh và cách thiết kế attention; chúng là trọng số tổng hợp tương đối trong neighborhood, không tự động chứng minh quan hệ nhân quả hay tầm quan trọng toàn cục của một nút.

Bài học thuộc chương **Mạng đồ thị** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này đi sâu vào graph attention, cách đọc trọng số hàng xóm, các biến thể attention có xét cạnh và cách triển khai, đánh giá GAT trên dữ liệu đồ thị thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao graph attention phù hợp với neighborhood có mức độ liên quan không đồng đều.
2. Viết công thức attention logit, softmax normalization và message aggregation của GAT.
3. Phân biệt hướng cạnh, self-loop, incoming neighborhood và outgoing neighborhood.
4. Giải thích multi-head attention và cách kết hợp các head ở tầng ẩn/tầng đầu ra.
5. Tính attention coefficients cho một neighborhood nhỏ bằng softmax.
6. Mô tả cách đưa edge attributes hoặc edge weights vào attention.
7. Phân biệt GAT gốc với GATv2 và hiểu giới hạn của attention ranking tĩnh.
8. Triển khai GAT cho node classification bằng PyTorch Geometric.
9. Đánh giá mô hình bằng split phù hợp, metric theo lớp và kiểm tra leakage.
10. Diễn giải attention weights thận trọng và kiểm chứng bằng perturbation hoặc ablation.

## 2. Vì sao cần attention trên đồ thị?

Đồ thị được biểu diễn bởi:

$$
G=(V,E),
$$

trong đó $V$ là tập nút và $E$ là tập cạnh. Mỗi nút $i$ có feature vector $x_i\in\mathbb R^F$. Một lớp message passing tổng quát cập nhật nút bằng cách tổng hợp thông tin từ các hàng xóm:

$$
h_i'=\phi\left(h_i,\operatorname{AGG}
\{m_{j\rightarrow i}:j\in\mathcal N(i)\}\right).
$$

Với mean aggregation, mọi hàng xóm thường có trọng số như nhau sau khi chia cho bậc nút. Với sum aggregation, hàng xóm đóng góp trực tiếp vào tổng. Với normalized graph convolution, trọng số có thể được xác định từ degree của các nút và cấu trúc đồ thị.

Các quy tắc cố định này hữu ích và hiệu quả, nhưng trong nhiều bài toán, hàng xóm không có mức độ liên quan ngang nhau. Ví dụ:

- Trong mạng trích dẫn, một bài báo có thể liên quan mạnh tới một số bài cùng chủ đề hơn các bài chỉ chia sẻ từ khóa chung.
- Trong mạng giao dịch, một số đối tác có hành vi tương tự nút đích hơn các đối tác còn lại.
- Trong mạng xã hội, tương tác gần đây hoặc quan hệ cùng nhóm có thể cung cấp tín hiệu khác nhau.
- Trong đồ thị tri thức, một cạnh thuộc quan hệ cụ thể có thể mang ý nghĩa khác với một quan hệ khác.

Graph attention học trọng số phụ thuộc vào biểu diễn của nút đích và hàng xóm, cho phép mô hình điều chỉnh việc tổng hợp thông tin theo từng nút.

### Neighborhood là gì?

Với đồ thị có hướng, cần định nghĩa rõ neighborhood đang dùng:

- Incoming neighbors của $i$: các nút $j$ có cạnh $j\rightarrow i$.
- Outgoing neighbors của $i$: các nút $j$ mà $i\rightarrow j$.
- Undirected neighbors: các nút kề với $i$ khi cạnh được xem là hai chiều.

Trong các công thức GAT thường dùng, $\mathcal N(i)$ là tập nút gửi message tới $i$. Nếu lưu cạnh theo cặp source-target, một edge $(j,i)$ nghĩa là thông điệp đi từ $j$ đến $i$. Đảo quy ước này sẽ đảo ý nghĩa attention coefficients.

### Thêm self-loop

GAT thường đưa chính nút $i$ vào neighborhood:

$$
\mathcal N^+(i)=\mathcal N(i)\cup\{i\}.
$$

Self-loop cho phép biểu diễn hiện tại của nút tham gia cập nhật cùng với hàng xóm. Nếu bỏ self-loop, thông tin riêng của nút có thể bị mất sau nhiều lớp, trừ khi kiến trúc có residual/skip connection hoặc một nhánh riêng giữ lại nó.

Self-loop không phải hàng xóm dữ liệu mới; nó là lựa chọn kiến trúc. Cần kiểm tra thư viện có tự thêm self-loop hay không để tránh thêm trùng.

## 3. Công thức Graph Attention Network

GAT gốc được mô tả bằng ba bước: biến đổi feature, tính attention score và tổng hợp thông điệp có trọng số.

### 3.1. Linear transformation

Với feature đầu vào $h_i\in\mathbb R^F$, áp dụng phép biến đổi tuyến tính dùng chung cho các nút:

$$
z_i=Wh_i,\qquad W\in\mathbb R^{F'\times F}.
$$

Vector $z_i$ là biểu diễn đã chiếu của nút $i$. Dùng chung $W$ giúp các nút ở cùng một loại node space được so sánh trong một không gian biểu diễn.

### 3.2. Attention logit

Với một cạnh từ nút nguồn $j$ tới nút đích $i$, GAT gốc tính:

$$
e_{ij}=
\operatorname{LeakyReLU}
\left(
a^\top[z_i\Vert z_j]
\right),
$$

trong đó:

- $a$ là vector tham số attention.
- $\Vert$ biểu thị phép nối vector.
- $z_i$ là biểu diễn của nút nhận message.
- $z_j$ là biểu diễn của nút gửi message.

Logit $e_{ij}$ là điểm tương thích chưa chuẩn hóa. Nó không phải xác suất và có thể âm hoặc dương.

### 3.3. Neighborhood softmax

Chuẩn hóa logits trên tất cả nguồn gửi message tới cùng nút đích $i$:

$$
\alpha_{ij}=
\frac{\exp(e_{ij})}
{\sum_{k\in\mathcal N^+(i)}\exp(e_{ik})}.
$$

Với mỗi nút đích $i$:

$$
\sum_{j\in\mathcal N^+(i)}\alpha_{ij}=1,
\qquad \alpha_{ij}\geq 0.
$$

Điểm quan trọng là softmax được thực hiện **riêng cho từng neighborhood của nút đích**, không phải trên toàn bộ đồ thị. Vì thế, $\alpha_{ij}$ cho biết tỷ trọng tương đối giữa các message cùng gửi tới $i$.

### 3.4. Weighted aggregation

Biểu diễn đầu ra của nút $i$:

$$
h_i'=
\sigma\left(
\sum_{j\in\mathcal N^+(i)}
\alpha_{ij}z_j
\right),
$$

trong đó $\sigma$ là activation function như ELU hoặc ReLU.

Tóm lại, mỗi hàng xóm đóng góp vector $z_j$ đã được nhân với attention coefficient $\alpha_{ij}$. Mô hình học đồng thời phép chiếu feature và cách phân bổ trọng số trong neighborhood.

### Ý nghĩa các chỉ số

Trong $\alpha_{ij}$, chỉ số thứ nhất $i$ là **nút nhận message**, chỉ số thứ hai $j$ là **nút gửi message**. Đây là quy ước được dùng xuyên suốt bài. Khi xem attention weights từ thư viện, cần đối chiếu quy ước source/target của edge index trước khi diễn giải.

## 4. Ví dụ tính attention bằng tay

Giả sử nút đích $i$ nhận message từ ba nguồn gồm chính nó và hai hàng xóm $j_1,j_2$. Sau phép biến đổi feature và attention scoring, ta thu được:

| Nguồn gửi | Attention logit |
| --- | ---: |
| Self-loop $i$ | 0,0 |
| Hàng xóm $j_1$ | 1,0 |
| Hàng xóm $j_2$ | -0,5 |

Áp dụng softmax:

$$
\alpha_{ij_1}=
\frac{e^1}{e^0+e^1+e^{-0.5}}
\approx 0,629,
$$

$$
\alpha_{ii}\approx 0,231,\qquad
\alpha_{ij_2}\approx 0,140.
$$

| Nguồn gửi | Attention coefficient | Tỷ trọng |
| --- | ---: | ---: |
| Self-loop $i$ | 0,231 | 23,1% |
| Hàng xóm $j_1$ | 0,629 | 62,9% |
| Hàng xóm $j_2$ | 0,140 | 14,0% |
| **Tổng** | **1,000** | **100%** |

Trong ví dụ này, message từ $j_1$ có trọng số lớn nhất trong neighborhood của $i$. Tuy nhiên, coefficient lớn không có nghĩa feature vector của $j_1$ có norm lớn nhất hoặc nút $j_1$ quan trọng nhất trên toàn graph. Nó chỉ nói rằng attention head đang ưu tiên message đó tương đối với các message cạnh tranh cùng đích $i$.

Nếu các vector đã biến đổi là $z_i,z_{j_1},z_{j_2}$, tổng trước activation:

$$
m_i=0,231z_i+0,629z_{j_1}+0,140z_{j_2}.
$$

Đầu ra là $h_i'=\sigma(m_i)$. Không thể tính vector cụ thể nếu chưa biết các $z$.

### Attention thay đổi theo nút đích

Một nút $j$ có thể nhận trọng số cao khi gửi message tới $i_1$, nhưng trọng số thấp khi gửi message tới $i_2$. Attention là quan hệ có điều kiện theo destination node và neighborhood của destination đó:

$$
\alpha_{i_1j}\ne\alpha_{i_2j}
$$

trong trường hợp thông thường. Vì vậy không nên gán cho một nút một “điểm attention toàn cục” chỉ bằng cách lấy một hệ số bất kỳ từ một cạnh.

## 5. Multi-head graph attention

Một head attention có thể không đủ để nắm bắt nhiều kiểu quan hệ giữa các hàng xóm. GAT dùng nhiều head song song; mỗi head có phép chiếu và attention parameters riêng.

Với head $r$:

$$
z_i^{(r)}=W^{(r)}h_i,
$$

$$
e_{ij}^{(r)}=
\operatorname{LeakyReLU}
\left(
(a^{(r)})^\top
[z_i^{(r)}\Vert z_j^{(r)}]
\right),
$$

$$
\alpha_{ij}^{(r)}
=\operatorname{softmax}_{j\in\mathcal N^+(i)}
(e_{ij}^{(r)}).
$$

Mỗi head tạo một biểu diễn:

$$
h_i^{(r)}=
\sigma\left(
\sum_{j\in\mathcal N^+(i)}
\alpha_{ij}^{(r)}z_j^{(r)}
\right).
$$

### Concatenation

Ở tầng ẩn, các head thường được nối:

$$
h_i'=
h_i^{(1)}\Vert h_i^{(2)}\Vert\cdots\Vert h_i^{(K)}.
$$

Nếu mỗi head tạo $F'$ chiều thì đầu ra có $KF'$ chiều. Lớp tiếp theo phải được cấu hình nhận đúng số chiều này.

### Averaging

Ở tầng cuối hoặc khi cần giữ số chiều cố định, các head có thể được lấy trung bình:

$$
h_i'=
\sigma\left(
\frac{1}{K}\sum_{r=1}^{K}h_i^{(r)}
\right).
$$

Một số implementation bỏ activation sau phép average cuối; cần theo đúng kiến trúc và thư viện được sử dụng.

### Vì sao các head có thể khác nhau?

Các head được học độc lập nên có thể chú ý tới các tín hiệu khác nhau, chẳng hạn:

- Một head ưu tiên hàng xóm có feature tương đồng.
- Một head ưu tiên hàng xóm có vai trò cấu trúc cụ thể.
- Một head tập trung vào self-loop hoặc cạnh có tín hiệu yếu nhưng bổ sung.

Đây là khả năng mô hình học được, không phải ý nghĩa được bảo đảm trước. Muốn khẳng định một head học loại quan hệ nào, cần phân tích attention và kiểm chứng bằng thực nghiệm.

### Dropout trên attention

GAT thường áp dụng dropout lên attention coefficients trong training:

$$
\tilde\alpha_{ij}^{(r)}
=\operatorname{Dropout}(\alpha_{ij}^{(r)}).
$$

Dropout giúp giảm phụ thuộc quá mức vào một số cạnh. Sau dropout, tổng các coefficient đang hoạt động trong một lần training forward có thể không còn bằng 1 vì các phần tử bị zero và scaling được áp dụng theo quy tắc dropout. Ở evaluation mode, dropout tắt và softmax coefficients trước dropout có tổng bằng 1.

## 6. Edge-aware attention và đồ thị có trọng số

GAT cơ bản tính attention từ feature của hai đầu nút. Nhưng nhiều đồ thị có edge attributes như loại quan hệ, khoảng cách, thời gian, độ tin cậy hoặc trọng số giao dịch. Nếu bỏ qua chúng, mô hình có thể mất thông tin quan trọng.

### Đưa edge feature vào attention logit

Gọi $r_{ij}$ là vector thuộc tính cạnh từ $j$ tới $i$. Một dạng edge-aware attention:

$$
e_{ij}=
\operatorname{LeakyReLU}
\left(
a^\top[
W_qh_i\Vert W_kh_j\Vert U r_{ij}
]
\right).
$$

Trong đó $U$ chiếu edge features vào không gian phù hợp. Sau đó vẫn dùng neighborhood softmax và weighted aggregation. Có thể đưa edge embedding vào message vector:

$$
m_{j\rightarrow i}=W_vh_j+U_vr_{ij},
$$

$$
h_i'=\sigma\left(
\sum_{j\in\mathcal N^+(i)}
\alpha_{ij}m_{j\rightarrow i}
\right).
$$

Hai thiết kế giải quyết hai vai trò khác nhau: edge feature có thể ảnh hưởng mức độ ưu tiên message qua attention logit, hoặc thay đổi chính nội dung message, hoặc làm cả hai.

### Edge weight là một feature hay prior?

Giả sử cạnh có trọng số dương $w_{ij}$ biểu thị độ mạnh quan hệ. Có nhiều cách dùng:

1. Đưa $w_{ij}$ vào edge feature rồi để mạng học cách sử dụng.
2. Dùng $\log(w_{ij}+\epsilon)$ như một bias cộng vào attention logit nếu muốn trọng số cạnh đóng vai trò prior nhân xác suất.
3. Nhân message với $w_{ij}$ sau attention nếu semantics của cạnh yêu cầu điều chỉnh độ lớn message.

Không nên mặc định nhân edge weight vào attention rồi vẫn gọi đó là cùng một GAT chuẩn. Mỗi lựa chọn tạo inductive bias khác nhau; cần xác định semantics, scale, zero/negative values và đánh giá ablation.

### Đồ thị có hướng và quan hệ nhiều loại

Với đồ thị có hướng, incoming và outgoing edges có thể mang ý nghĩa khác nhau. Có thể:

- Dùng hai attention channels riêng cho incoming/outgoing neighbors.
- Dùng tham số projection riêng theo edge direction.
- Đưa direction hoặc relation type thành edge embedding.

Với heterogeneous graph có nhiều node/edge types, cần phân biệt type-specific transformations và attention normalization theo relation phù hợp. Nếu gộp mọi relation vào một neighborhood nhưng không cung cấp relation type, mô hình khó phân biệt ý nghĩa cạnh.

### Self-loop trong edge-aware graph

Nếu dùng self-loop, cần quy định edge attributes của self-loop (ví dụ một relation type riêng hoặc vector zero cộng embedding self). Không nên tự ý gán edge weight bằng 1 nếu 1 không có ý nghĩa trong schema dữ liệu.

## 7. GATv2 và attention ranking tĩnh

Trong GAT gốc, attention logit được tính từ phép nối hai biểu diễn sau linear projection:

$$
e_{ij}=\operatorname{LeakyReLU}
\left(a^\top[Wh_i\Vert Wh_j]\right).
$$

Với dạng additive này, thứ tự ưu tiên hàng xóm có thể bị giới hạn bởi cấu trúc tham số: trong một head, ranking giữa các ứng viên $j$ có thể không thay đổi linh hoạt theo query node $i$ như mong muốn. Hạn chế này thường được gọi là **static attention**.

GATv2 thay đổi thứ tự áp dụng phép chiếu, cộng và nonlinearity:

$$
e_{ij}=
a^\top\operatorname{LeakyReLU}
(W_qh_i+W_kh_j).
$$

Nonlinearity được áp dụng trước phép chiếu cuối bởi $a$, cho phép thứ tự attention giữa các hàng xóm phụ thuộc linh hoạt hơn vào nút đích. Đây là một cách tăng năng lực biểu diễn attention; nó không đảm bảo GATv2 luôn tốt hơn trên mọi graph.

### Khi nào cân nhắc GATv2?

- Khi hàng xóm phù hợp phụ thuộc mạnh vào ngữ cảnh của nút đích.
- Khi GAT gốc có dấu hiệu không phân biệt được các quan hệ theo query node.
- Khi benchmark cho thấy tăng năng lực attention đem lại cải thiện đáng kể.

So sánh công bằng cần giữ dataset split, hidden dimensions, số head, optimizer, training budget và tuning protocol tương đương. Vì GATv2 có thể khác về tham số/compute, nên báo thêm số tham số và latency.

## 8. Đọc và diễn giải attention coefficients

Attention coefficients hữu ích để quan sát cách một head phân bổ trọng số trong neighborhood. Tuy nhiên, muốn diễn giải đúng cần hiểu chúng được chuẩn hóa ở đâu, thuộc head/layer nào và message nào thực sự được tổng hợp.

### Attention là trọng số tương đối trong một neighborhood

Với một destination node $i$ và head $r$:

$$
\sum_{j\in\mathcal N^+(i)}\alpha_{ij}^{(r)}=1.
$$

Điều đó có nghĩa:

- Coefficient 0,7 cho một cạnh là 70% tổng trọng số attention trước dropout trong neighborhood của destination node đó ở head tương ứng.
- Nó không có nghĩa nút nguồn đóng góp 70% vào toàn bộ output embedding theo mọi chiều; vector message có thể có norm và hướng khác nhau.
- Coefficient của hai cạnh thuộc hai destination nodes khác nhau không nằm trên cùng một phân phối softmax.
- Coefficient giữa các head hoặc các layer cũng không mặc nhiên so sánh trực tiếp được.

Một nút bậc thấp có thể có attention cao cho một hàng xóm chỉ vì có ít ứng viên cạnh tranh. Vì vậy, khi phân tích nên hiển thị cả neighborhood, degree, self-loop và head index.

### Attention không phải giải thích nhân quả

Một attention weight lớn cho biết mô hình đang đặt trọng số lớn hơn lên một message trong phép tổng hợp hiện tại. Nó không chứng minh:

- Hàng xóm đó là nguyên nhân tạo ra dự đoán.
- Nếu xóa cạnh thì dự đoán chắc chắn thay đổi nhiều.
- Nút nguồn có tầm quan trọng cao trên toàn graph.
- Mô hình đã học đúng quan hệ ngữ nghĩa mà người phân tích gán cho cạnh.

Để kiểm tra giải thích, có thể dùng:

1. **Edge ablation:** xóa một cạnh hoặc nhóm cạnh rồi đo thay đổi logits/prediction.
2. **Feature perturbation:** thay đổi feature của nút nguồn trong giới hạn hợp lý.
3. **Counterfactual graph:** thêm/bớt một quan hệ có ý nghĩa và so sánh output.
4. **Attention randomization:** thay hoặc xáo trộn attention weights để kiểm tra mức phụ thuộc của dự đoán vào chúng.
5. **Stability analysis:** xem trọng số có ổn định qua seed, checkpoint và perturbation nhỏ không.

Nếu mục tiêu là giải thích đáng tin cậy, cần kết hợp attention visualization với các kiểm tra can thiệp và metric faithfulness.

### Cách gom trọng số nhiều head

Nếu cần một bản tóm tắt cho một cạnh, có thể báo từng head hoặc dùng trung bình:

$$
\bar\alpha_{ij}=\frac{1}{K}
\sum_{r=1}^{K}\alpha_{ij}^{(r)}.
$$

Nhưng trung bình có thể che khuất việc các head học chiến lược khác nhau. Nên giữ kết quả theo head trong phân tích gốc, và chỉ dùng aggregate như một góc nhìn bổ sung.

### Attention qua nhiều lớp

Ở layer sau, node representation đã chứa thông tin tổng hợp từ neighborhood của layer trước. Vì vậy, attention ở layer thứ hai không còn chỉ mô tả quan hệ trực tiếp trên raw input features. Muốn phân tích ảnh hưởng nhiều hop cần xem cả đường truyền thông tin qua nhiều lớp, không chỉ một ma trận attention riêng lẻ.

## 9. Các tác vụ dùng graph attention

### Node classification

Mỗi nút cần dự đoán một nhãn, ví dụ chủ đề bài báo, nhóm người dùng hoặc loại thực thể. GAT cập nhật node embeddings qua một hoặc nhiều lớp rồi áp dụng classification head:

$$
\hat y_i=\operatorname{softmax}(W_ch_i^{(L)}+b_c).
$$

Loss thường chỉ tính trên tập node có nhãn trong training split. Với transductive learning, có thể dùng topology và features của toàn graph nếu protocol cho phép, nhưng không được dùng nhãn validation/test để tối ưu.

### Link prediction

Mục tiêu là dự đoán một cạnh có tồn tại hoặc có quan hệ nào giữa hai nút. GAT tạo embedding cho nút; decoder tính score cho cặp $(i,j)$, ví dụ:

$$
s_{ij}=h_i^\top h_j
$$

hoặc dùng MLP trên $[h_i\Vert h_j]$. Cạnh validation/test phải được tách khỏi message-passing graph theo protocol để tránh mô hình nhìn thấy chính cạnh cần dự đoán.

### Graph classification

Khi mỗi mẫu là một graph, GAT cập nhật node embeddings rồi dùng graph pooling:

$$
g_G=\operatorname{POOL}\{h_i^{(L)}:i\in V_G\}
$$

để dự đoán nhãn graph. Pooling có thể là mean, sum, max hoặc attention pooling. Cần chia train/validation/test theo graph IDs để không đưa các bản sao hoặc biến thể của cùng graph sang nhiều split.

### Heterogeneous graph

Nếu có nhiều loại node/edge, cần mô hình hóa type-specific transformations hoặc relation-aware attention. Một attention score duy nhất trên mọi relation có thể trộn các semantics không tương thích. Nên xác định rõ normalization được thực hiện trong từng relation, giữa các relation hay theo một cơ chế phân cấp.

## 10. Triển khai GAT bằng PyTorch Geometric

Ví dụ dưới đây xây dựng GAT hai lớp cho node classification. Giả sử dữ liệu đã được biểu diễn bằng node features, edge index và label IDs; các mask chỉ ra node thuộc train/validation/test.

### Cấu trúc dữ liệu

Trong PyTorch Geometric (PyG), một graph thường có:

- `x`: tensor node features có shape $[N,F]$.
- `edge_index`: tensor long có shape $[2,E]$; hàng đầu là source indices, hàng sau là target indices.
- `y`: node labels.
- `train_mask`, `val_mask`, `test_mask`: boolean masks.

Một cột `edge_index[:, e] = [j, i]` biểu diễn message từ source $j$ tới target $i$ theo quy ước source-target thường dùng của PyG. Với graph vô hướng, thường lưu cả hai chiều cạnh. Kiểm tra dữ liệu đầu vào để biết self-loop đã có hay chưa.

### Model hai lớp

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GATConv


class NodeGAT(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.gat1 = GATConv(
            in_channels,
            hidden_channels,
            heads=4,
            concat=True,
            dropout=0.2,
            add_self_loops=True,
        )
        self.gat2 = GATConv(
            hidden_channels * 4,
            num_classes,
            heads=1,
            concat=False,
            dropout=0.2,
            add_self_loops=True,
        )

    def forward(self, x, edge_index):
        x = F.dropout(x, p=0.5, training=self.training)
        x = F.elu(self.gat1(x, edge_index))
        x = F.dropout(x, p=0.5, training=self.training)
        return self.gat2(x, edge_index)
~~~

Lớp đầu có bốn head, mỗi head tạo `hidden_channels` chiều và được concatenate nên đầu ra có $4\times hidden\_channels$ chiều. Lớp cuối dùng một head và `concat=False` để tạo logits có số chiều bằng số lớp.

Trong ví dụ, GATConv tự thêm self-loops. Nếu dữ liệu đã có self-loops, cần kiểm tra cách layer xử lý để tránh thêm trùng. Dropout trong GATConv thường áp dụng lên attention coefficients; dropout ngoài model áp dụng lên node features.

### Training loop cho transductive node classification

~~~python
model = NodeGAT(
    in_channels=data.num_node_features,
    hidden_channels=32,
    # Assumes class IDs are contiguous integers starting at zero.
    num_classes=int(data.y.max()) + 1,
)
optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.005,
    weight_decay=5e-4,
)

for epoch in range(1, 201):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = model(data.x, data.edge_index)
    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )
    loss.backward()
    optimizer.step()

    model.eval()
    with torch.no_grad():
        val_logits = model(data.x, data.edge_index)
        val_pred = val_logits[data.val_mask].argmax(dim=-1)
        val_acc = (
            val_pred == data.y[data.val_mask]
        ).float().mean().item()

    if epoch % 20 == 0:
        print(epoch, float(loss.detach()), val_acc)
~~~

Đây là ví dụ full-batch cho graph vừa với bộ nhớ. Dòng tính `num_classes` giả định label IDs liên tục từ 0; nếu nhãn là chuỗi, bị thiếu ID hoặc dùng multi-label targets, cần tạo mapping/schema riêng. Validation mask chỉ dùng để chọn checkpoint/hyperparameters; không dùng test mask để dừng sớm hoặc điều chỉnh mô hình. Cần lưu checkpoint có validation metric tốt nhất rồi chỉ đánh giá test một lần theo protocol.

### Lấy attention weights

PyG GATConv có thể trả về edge index và attention coefficients:

~~~python
model.eval()
with torch.no_grad():
    hidden = F.elu(model.gat1(data.x, data.edge_index))
    out, (returned_edge_index, alpha) = model.gat2(
        hidden,
        data.edge_index,
        return_attention_weights=True,
    )

print(returned_edge_index.shape)
print(alpha.shape)
~~~

Với multi-head layer, alpha thường có dạng $[E',K]$, trong đó $E'$ có thể bao gồm self-loops được layer thêm vào và $K$ là số head. Luôn dùng `returned_edge_index` tương ứng với `alpha` khi ánh xạ trọng số về cạnh; không giả định thứ tự/cạnh trong input luôn giống hệt sau transform.

### GAT có edge attributes

Với GATConv hỗ trợ edge features, cấu hình `edge_dim` và truyền `edge_attr` cùng edge_index:

~~~python
edge_gat = GATConv(
    in_channels=64,
    out_channels=32,
    heads=4,
    concat=True,
    edge_dim=edge_feature_dim,
)

node_out = edge_gat(
    x,
    edge_index,
    edge_attr=edge_attr,
)
~~~

API và cách xử lý self-loop edge attributes phụ thuộc phiên bản PyG. Kiểm tra documentation của phiên bản dự án đang pin, đặc biệt khi tự thêm self-loops hoặc dùng heterogeneous graph.

## 11. Huấn luyện, validation và chống leakage

### Chia dữ liệu theo bài toán

- **Node classification transductive:** graph topology/features có thể chứa cả node test theo protocol; chỉ nhãn train được dùng trong loss. Cần ghi rõ đây là transductive setting.
- **Node classification inductive:** node/graph mới không xuất hiện trong training graph hoặc test graph được giữ tách theo thiết kế; không dùng thông tin của node held-out nếu protocol yêu cầu unseen.
- **Link prediction:** chia positive edges thành train/validation/test; loại held-out edges khỏi message-passing graph theo quy tắc benchmark, và tạo negative samples phù hợp. Với graph vô hướng được lưu hai chiều, phải loại cả hai chiều của cạnh held-out để không rò rỉ quan hệ qua reverse edge.
- **Graph classification:** chia theo graph IDs; kiểm tra graph gần trùng hoặc cùng nguồn không rơi vào nhiều split.

Không thể nói một cách chia duy nhất đúng cho mọi tác vụ. Split phải phản ánh mục tiêu triển khai: dự đoán node mới, cạnh mới, graph mới hay nhãn node trong một graph đã biết.

### Metric

Với node classification:

- Accuracy khi class distribution tương đối cân bằng.
- Macro-F1 khi các lớp có mức độ quan trọng ngang nhau hoặc dữ liệu lệch lớp.
- Per-class precision/recall/F1 để tìm lớp bị bỏ sót.
- ROC-AUC/PR-AUC nếu bài toán là binary hoặc multi-label và metric phù hợp.

Với link prediction, có thể dùng ROC-AUC, average precision hoặc ranking metrics như MRR/Hits@K. Với graph classification, báo accuracy, macro-F1 và confusion matrix theo yêu cầu dataset.

### Regularization và lựa chọn hyperparameters

Các yếu tố nên kiểm soát:

- Số GAT layers, hidden channels và số attention heads.
- Concatenation hay averaging ở từng layer.
- Feature dropout và attention dropout.
- LeakyReLU negative slope và activation function.
- Self-loop policy và edge feature policy.
- Optimizer, learning rate, weight decay, scheduler và early stopping.
- Neighbor sampling strategy nếu graph lớn.
- Random seeds và số lần chạy lặp.

Không nên tăng số lớp chỉ vì graph sâu hơn có vẻ mạnh hơn. Nhiều lớp message passing có thể làm node embeddings trở nên quá giống nhau (oversmoothing), trong khi thông tin từ xa cũng có thể khó truyền qua nhiều bước (over-squashing).

## 12. Chi phí tính toán và mở rộng lên graph lớn

GAT không cần tính attention giữa mọi cặp node trong graph nếu chỉ dùng neighborhood edges. Với sparse edge list, mô hình chỉ tính score cho các cạnh đang có trong graph.

Giả sử:

- $N$ là số node.
- $E$ là số cạnh có hướng được dùng trong message passing.
- $K$ là số attention heads.
- $F$ là số feature đầu vào.
- $F'$ là số chiều mỗi head.

Phép chiếu node features có chi phí xấp xỉ:

$$
O(NKFF').
$$

Attention scoring và aggregation trên cạnh có chi phí xấp xỉ:

$$
O(EKF').
$$

Nếu materialize attention coefficients, bộ nhớ attention tỉ lệ với $O(EK)$, ngoài node embeddings và intermediate activations. Đây là ước lượng bậc lớn; implementation, hidden dimensions, sparse kernels và backward pass quyết định chi phí thực tế.

### Full-batch training

Full-batch phù hợp với graph nhỏ/vừa khi toàn bộ node features, edges và intermediate activations vừa GPU/CPU memory. Một forward pass xử lý toàn graph; validation/test có thể dùng cùng graph topology trong transductive setting nếu benchmark cho phép.

Ưu điểm là neighborhood đầy đủ cho softmax attention và không cần lấy mẫu hàng xóm. Nhược điểm là memory tăng theo số node, cạnh và số head; một graph lớn có thể không fit.

### Neighbor sampling

Với graph lớn, có thể lấy mẫu một số hàng xóm cho mỗi node seed ở từng layer. Ví dụ, lấy tối đa 15 hàng xóm ở layer gần output và 10 ở layer trước đó. Cách này giới hạn fanout và tạo subgraph cho mini-batch.

Tuy nhiên, sampling thay đổi neighborhood được dùng trong softmax. Attention coefficients trên sampled subgraph được chuẩn hóa trên các hàng xóm được lấy mẫu, nên không nhất thiết bằng coefficients khi dùng toàn bộ neighborhood. Cần ghi sampling fanout, sampling policy và đánh giá chất lượng trên cùng inference protocol.

### Cluster/partition-based training

Có thể chia graph thành các partition hoặc cluster, rồi train trên các subgraphs. Cách này tận dụng locality và giảm memory mỗi bước. Nhưng partition boundary có thể cắt cạnh và thay đổi neighborhood; cần đo ảnh hưởng của boundary và giữ inference procedure nhất quán.

### Hub nodes và neighborhood lớn

Một số node có degree rất cao. Chúng tạo nhiều cạnh attention, tăng compute và có thể nhận message từ nhiều nguồn nhiễu. Có thể cân nhắc:

- Sampling có kiểm soát hoặc degree-aware sampling.
- Edge filtering theo quy tắc dữ liệu có thể giải thích.
- Relation-specific attention để tách loại cạnh.
- Mini-batch/partition training và sparse kernels.

Không nên loại hàng xóm chỉ dựa trên degree nếu cạnh đó mang tín hiệu hiếm nhưng quan trọng. Mọi cách cắt neighborhood cần được kiểm tra bằng validation.

## 13. Các lỗi thường gặp và cách chẩn đoán

1. **Đảo chiều edge index:** hiểu nhầm source/target khiến attention được diễn giải ngược hướng message passing.
2. **Softmax trên toàn graph:** GAT chuẩn hóa trong từng destination neighborhood, không chuẩn hóa một lần trên tất cả cạnh.
3. **Bỏ self-loop ngoài ý muốn:** node update có thể mất đường giữ thông tin của chính nó.
4. **Thêm self-loop hai lần:** có thể tạo cạnh trùng hoặc hành vi phụ thuộc implementation.
5. **Nhầm logit với coefficient:** $e_{ij}$ là điểm chưa chuẩn hóa; $\alpha_{ij}$ mới là trọng số softmax.
6. **So sánh attention giữa destination nodes:** các coefficient thuộc các softmax khác nhau, không cùng một thang phân phối.
7. **Gọi attention là causal importance:** coefficient chỉ mô tả trọng số message trong một phép cập nhật, cần intervention để kiểm chứng.
8. **Gộp nhiều head quá sớm:** trung bình có thể che mất chiến lược khác nhau giữa các head.
9. **Bỏ qua edge attributes:** loại quan hệ, thời gian hoặc trọng số cạnh có thể là tín hiệu quan trọng.
10. **Đưa edge weight vào sai vị trí:** nhân message, thêm vào logit và dùng làm edge feature tạo inductive bias khác nhau.
11. **Sai chiều đầu ra multi-head:** concatenate $K$ head làm output channels tăng thành $K F'$.
12. **Dropout khiến tổng alpha không còn bằng 1 trong training:** kiểm tra softmax trước dropout hoặc evaluation mode.
13. **Quá nhiều GAT layers:** có thể dẫn tới oversmoothing, over-squashing và tăng chi phí.
14. **Graph sampling không nhất quán:** attention được chuẩn hóa trên sampled neighborhood nhưng lại diễn giải như full neighborhood.
15. **Leakage ở link prediction:** cạnh validation/test còn nằm trong message-passing graph.
16. **Leakage giữa graph samples:** graph trùng hoặc cùng nguồn lọt vào nhiều split.
17. **Dùng test để chọn số head/layer:** làm kết quả test lạc quan.
18. **Chỉ báo cáo accuracy:** có thể che giấu hiệu năng thấp trên lớp hiếm.
19. **Không kiểm tra degree distribution:** hiệu năng có thể khác mạnh giữa node degree thấp và hub nodes.
20. **Không cố định seed/protocol:** khó phân biệt cải thiện thật với biến động ngẫu nhiên.

## 14. Case study: phân loại chủ đề bài báo trong citation graph

Giả sử mỗi node là một bài báo khoa học, cạnh có hướng $j\rightarrow i$ biểu thị bài $i$ trích dẫn bài $j$. Mỗi node có feature vector tạo từ tiêu đề/tóm tắt hoặc bag-of-words; nhãn là chủ đề của bài báo.

Mục tiêu là dự đoán chủ đề của các node có nhãn trong một citation graph.

### Thiết kế pipeline

1. Chuẩn hóa text và tạo node features bằng một vocabulary cố định.
2. Xây dựng directed citation edges, xác định message direction và chính sách thêm reverse edges nếu muốn dùng thông tin trích dẫn theo cả hai chiều.
3. Chia node labels thành train/validation/test theo protocol đã chọn; giữ rõ đây là transductive hay inductive.
4. Huấn luyện baseline MLP chỉ dùng node features, GCN/GraphSAGE dùng neighborhood aggregation và GAT dùng attention.
5. Thử số head, hidden dimension, dropout và self-loop policy trên validation.
6. Đánh giá accuracy, macro-F1, per-class recall và kết quả theo node degree.
7. Phân tích attention weights theo head trên một số node đại diện, sau đó kiểm tra edge ablation để xác định dự đoán có thực sự phụ thuộc vào các cạnh được chú ý hay không.

### Câu hỏi phân tích

- GAT có cải thiện so với MLP không? Điều đó cho biết thông tin graph có hữu ích hay không.
- GAT có cải thiện so với GCN/GraphSAGE không? Điều đó cho biết adaptive neighbor weighting có thêm giá trị trong benchmark này hay không.
- Các head có tập trung vào những nhóm hàng xóm khác nhau không?
- Các node degree thấp có bị ảnh hưởng bởi self-loop quá lớn không?
- Nếu bỏ cạnh có attention cao, logits hoặc dự đoán thay đổi bao nhiêu?
- Kết quả có ổn định theo random seeds và split không?

### So sánh thực nghiệm

| Model | Thông tin sử dụng | Câu hỏi kiểm chứng |
| --- | --- | --- |
| MLP | Node features | Chỉ feature riêng đã dự đoán được tới đâu? |
| GCN | Node features + cấu trúc graph với aggregation chuẩn hóa | Neighborhood có ích không? |
| GraphSAGE | Node features + sampled neighborhood aggregation | Sampling có giữ được tín hiệu không? |
| GAT | Node features + attention theo neighborhood | Trọng số học được có cải thiện metric không? |
| GATv2 | Attention linh hoạt hơn theo destination context | Dynamic ranking có đem lại lợi ích không? |

Không giả định GAT luôn vượt GCN hoặc GraphSAGE. Nếu citation edges nhiễu, graph homophily thấp hoặc feature node đã rất mạnh, attention có thể không cải thiện kết quả và còn tăng chi phí.

## 15. Bài tập tự luyện

### Bài A — Tính neighborhood softmax

Một node $i$ có ba nguồn gửi message gồm self-loop và hai hàng xóm. Attention logits lần lượt là $0$, $1$ và $-0,5$. Tính ba attention coefficients và kiểm tra tổng bằng 1.

### Bài B — Đọc một attention coefficient

Với một head, node $i$ có bốn incoming neighbors (kể cả self-loop). Một cạnh $j\rightarrow i$ có coefficient 0,7. Hãy giải thích chính xác ý nghĩa của 0,7 và nêu hai kết luận không thể suy ra chỉ từ con số này.

### Bài C — Multi-head dimensions

Một GAT layer nhận input 32 chiều, có 4 heads, mỗi head tạo 16 chiều và dùng concatenation. Đầu ra có bao nhiêu chiều? Lớp tiếp theo phải nhận bao nhiêu input channels?

### Bài D — Edge features

Một mạng giao dịch có edge attributes gồm thời gian kể từ giao dịch gần nhất và tổng giá trị giao dịch. Nêu hai vị trí trong kiến trúc GAT có thể đưa các edge features này vào và sự khác nhau giữa hai cách.

### Bài E — GAT và GATv2

Mô tả khác biệt chính trong thứ tự linear transformation, nonlinearity và attention vector giữa GAT gốc và GATv2. Vì sao thay đổi đó giúp attention phụ thuộc linh hoạt hơn vào node đích?

### Bài F — Diễn giải attention

Một head cho cạnh $j\rightarrow i$ coefficient 0,8. Một người kết luận “node $j$ là nguyên nhân chính khiến node $i$ được dự đoán thuộc lớp A”. Hãy chỉ ra điểm chưa đủ căn cứ và đề xuất hai kiểm tra thực nghiệm.

### Bài G — Leakage trong link prediction

Một nhóm chia positive edges thành train/test nhưng vẫn giữ toàn bộ edges trong graph đầu vào cho GAT. Vì sao đánh giá có thể bị leakage? Đề xuất cách chuẩn bị message-passing graph và negative samples.

### Đáp án tự đối chiếu

**A.** Tổng exponential là $e^0+e^1+e^{-0,5}\approx 1+2,718+0,607=4,325$. Coefficients lần lượt xấp xỉ $0,231$, $0,629$ và $0,140$; tổng xấp xỉ 1.

**B.** Trong neighborhood của destination node $i$ và head đang xét, message từ $j$ nhận 70% tổng attention mass trước dropout. Không thể kết luận $j$ có 70% ảnh hưởng lên mọi chiều embedding hoặc là node quan trọng nhất toàn graph; cũng không thể kết luận cạnh đó có quan hệ nhân quả.

**C.** Đầu ra là $4\times16=64$ chiều. Lớp tiếp theo phải nhận 64 input channels.

**D.** Có thể chiếu edge attributes thành edge embedding rồi nối vào attention logit để ảnh hưởng trọng số ưu tiên; hoặc cộng edge embedding vào message vector để thay đổi nội dung được truyền. Có thể dùng cả hai. Cần chuẩn hóa giá trị và kiểm tra semantics của thời gian/giá trị.

**E.** GAT gốc áp dụng attention vector lên phép nối hai node representations rồi mới qua LeakyReLU. GATv2 cộng các phép chiếu của query/key, áp dụng nonlinearity, rồi mới chiếu bằng attention vector. Thứ tự mới tránh giới hạn ranking hàng xóm tĩnh của additive attention gốc và cho phép thứ tự ưu tiên phụ thuộc linh hoạt hơn vào node đích.

**F.** 0,8 chỉ là trọng số tương đối trong neighborhood của $i$ ở head đó; nó không chứng minh nguyên nhân hay tác động lên output. Có thể xóa cạnh $j\rightarrow i$ rồi đo thay đổi logits, và perturb feature của $j$ hoặc so sánh counterfactual graph. Nên lặp lại qua seeds/heads để kiểm tra độ ổn định.

**G.** Nếu cạnh test còn trong message-passing graph, mô hình đã nhìn thấy quan hệ cần dự đoán khi tính node embeddings, làm metric lạc quan. Cần loại held-out positive edges khỏi graph dùng để message passing theo benchmark protocol; tạo negative edges không tồn tại, kiểm tra không trùng positive edges và dùng cùng quy tắc cho validation/test.

## 16. Checklist triển khai graph attention

- [ ] Xác định graph directed/undirected, source-target convention và ý nghĩa neighborhood.
- [ ] Kiểm tra edge_index, duplicate edges và self-loop policy.
- [ ] Xác định node feature schema, edge attributes và cách chuẩn hóa.
- [ ] Chọn GAT, GATv2 hoặc edge-aware variant dựa trên giả thuyết thực nghiệm.
- [ ] Chọn số layers, heads, hidden channels và concat/average policy.
- [ ] Kiểm tra output dimensions sau multi-head concatenation.
- [ ] Chuẩn hóa attention riêng trong neighborhood của từng destination node.
- [ ] Xác minh edge attributes được đưa vào logit/message đúng semantics.
- [ ] Chọn full-batch, neighbor sampling hoặc partition training theo kích thước graph.
- [ ] Ghi fanout và hiểu sampling làm thay đổi neighborhood softmax như thế nào.
- [ ] Chia dữ liệu đúng theo node, edge hoặc graph IDs; tránh leakage.
- [ ] Chọn metric phù hợp class balance và mục tiêu dự đoán.
- [ ] Chọn checkpoint bằng validation, không điều chỉnh bằng test.
- [ ] Báo per-class metrics và hiệu năng theo node degree khi phù hợp.
- [ ] Kiểm tra attention coefficients theo head và destination neighborhood.
- [ ] Không diễn giải attention như bằng chứng nhân quả.
- [ ] Dùng edge ablation/perturbation/counterfactual để kiểm tra faithfulness.
- [ ] So sánh với MLP, GCN hoặc GraphSAGE để xác định lợi ích từ graph và attention.
- [ ] Ghi random seeds, framework version, parameter count, runtime và memory.

**Kết luận:** Graph attention học cách phân bổ trọng số tương đối giữa các message gửi tới cùng một nút. GAT thực hiện điều đó bằng attention logits trên cặp nút, neighborhood softmax và weighted aggregation; multi-head attention cho phép học nhiều phép tổng hợp song song. Edge-aware attention có thể khai thác thuộc tính cạnh, còn GATv2 tăng tính linh hoạt của attention ranking theo nút đích. Khi triển khai, cần kiểm soát hướng cạnh, self-loop, multi-head dimensions, sampling và data leakage. Attention coefficients là tín hiệu hữu ích để kiểm tra hành vi mô hình, nhưng muốn dùng chúng như lời giải thích cần kiểm chứng bằng can thiệp và đánh giá độ ổn định. Trong **AI_DEEP_LEARNING**, so sánh GAT với các baseline graph models bằng metric, compute và protocol nhất quán để xác định khi nào attention thực sự đem lại giá trị.
