# Vai trò của dữ liệu, kiến trúc, hàm mất mát và tối ưu hóa

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò riêng và mối liên hệ của **dữ liệu**, **kiến trúc mạng**, **hàm mất mát** và **thuật toán tối ưu** trong một hệ thống học sâu.
2. Chọn cách chia và xử lý dữ liệu phù hợp để tránh rò rỉ dữ liệu, nhất là với ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
3. Phân biệt **đại lượng được tối ưu trong huấn luyện** với **chỉ số dùng để đánh giá chất lượng**; nhận biết những lựa chọn mất mát thông dụng.
4. Mô tả cách lan truyền ngược và bộ tối ưu cập nhật tham số, cũng như ảnh hưởng của tốc độ học, kích thước lô và điều chuẩn.
5. Thiết kế một thử nghiệm có kiểm soát, đọc kết quả trên tập xác thực và lý giải khi mô hình không tổng quát hóa tốt.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Bốn thành phần trong tiêu đề là nền tảng để thực hiện mọi công việc đó.

## 1. Bức tranh tổng thể: mô hình học cái gì và bằng cách nào?

Giả sử có tập dữ liệu huấn luyện \(D_{\mathrm{train}}=\{(x_i,y_i)\}_{i=1}^{N}\), trong đó \(x_i\) là đầu vào và \(y_i\) là nhãn hoặc mục tiêu cần dự đoán. Mạng nơ-ron \(f_\theta\) dùng các tham số \(\theta\) để tạo dự đoán \(\hat y_i=f_\theta(x_i)\). Một dạng bài toán huấn luyện điển hình là:

\[
\theta^* \approx \underset{\theta}{\operatorname{argmin}}\;
\underbrace{\frac{1}{N}\sum_{i=1}^{N}
\ell(f_\theta(T(x_i)),y_i)}_{\text{mất mát thực nghiệm trên tập huấn luyện}}
+\underbrace{\lambda\Omega(\theta)}_{\text{điều chuẩn, nếu có}}.
\]

Ở đây, \(T\) là phép biến đổi đầu vào, chẳng hạn chuẩn hóa ảnh hoặc tách văn bản thành token; \(\ell\) là hàm mất mát cho một mẫu; \(\Omega\) là hạng điều chuẩn tùy chọn. Công thức này kết nối bốn quyết định:

| Thành phần | Câu hỏi cần trả lời | Nó quyết định điều gì? |
|---|---|---|
| **Dữ liệu** | Ta có những ví dụ nào; nhãn có đáng tin; phân phối có đại diện cho thực tế? | Mô hình được nhìn thấy tín hiệu nào, học được sự khác biệt nào và có thể tổng quát hóa đến đâu. |
| **Kiến trúc** | Dùng CNN, Transformer, RNN, GNN hay cấu trúc khác; số lớp và số chiều bao nhiêu? | Cách biểu diễn thông tin, khả năng mô hình hóa quan hệ và số lượng tham số cần học. |
| **Hàm mất mát** | Sai lầm nào bị phạt, phạt mạnh đến mức nào? | Tín hiệu mục tiêu và hướng gradient mà mô hình cố gắng cải thiện. |
| **Tối ưu hóa** | Cập nhật tham số bằng SGD, AdamW... với tốc độ học và lịch học ra sao? | Cách tìm tham số có mất mát thấp, mức ổn định và chi phí huấn luyện. |

~~~mermaid
flowchart LR
    A["Dữ liệu và nhãn"] --> B["Chia tập, tiền xử lý"]
    B --> C["Đầu vào mô hình"]
    C --> D["Kiến trúc fθ"]
    D --> E["Dự đoán"]
    E --> F["Hàm mất mát"]
    F --> G["Gradient + bộ tối ưu"]
    G -->|"Cập nhật θ"| D
    B --> H["Tập validation / test"]
    D --> I["Đánh giá ngoài tập train"]
    H --> I
~~~

Sơ đồ mô tả vòng cập nhật tham số **chỉ sử dụng dữ liệu huấn luyện**. Tập xác thực (validation) giúp chọn cấu hình và thời điểm dừng; tập kiểm tra (test) dành để đánh giá phương án cuối cùng. Dữ liệu xác thực và kiểm tra không được trực tiếp tham gia cập nhật gradient trong quy trình học có giám sát thông thường.

> **Nguyên tắc xuyên suốt:** Một bộ tối ưu mạnh không thể khôi phục nhãn sai; kiến trúc lớn không tự giải quyết rò rỉ dữ liệu; hàm mất mát thấp trên tập train không bảo đảm chất lượng trên dữ liệu mới. Cần xem bốn thành phần như một hệ thống.

## 2. Dữ liệu: nguồn tín hiệu và giới hạn của những gì có thể học

### 2.1. Chất lượng, độ bao phủ và phân phối dữ liệu

Mạng nơ-ron không tự biết đâu là thông tin có ý nghĩa. Nó nhận các ví dụ và điều chỉnh tham số theo tín hiệu được cung cấp. Ba vấn đề cần tách bạch:

- **Chất lượng:** Nhãn có đúng không, ảnh có bị hỏng không, âm thanh có bị cắt mất đoạn quan trọng không, chuỗi thời gian có thiếu mốc đo không?
- **Độ bao phủ:** Dữ liệu có đủ lớp, thiết bị, vùng địa lý, điều kiện ánh sáng, giọng nói, giai đoạn thời gian và tình huống hiếm quan trọng không?
- **Tính đại diện:** Tập train có tương đồng với môi trường triển khai không? Mô hình học từ ảnh chụp trong phòng thí nghiệm có thể giảm chất lượng khi gặp ảnh ngoài nhà máy.

Thêm nhiều dữ liệu chỉ hữu ích nếu dữ liệu bổ sung có chất lượng và bổ sung tín hiệu cần thiết. Một tập lớn nhưng chứa nhiều bản sao gần giống nhau có thể đem lại ít lợi ích hơn một tập nhỏ hơn nhưng đa dạng và gán nhãn tốt.

Về mặt thống kê, ta mong mô hình có mất mát kỳ vọng thấp trên phân phối triển khai \(P_{\mathrm{deploy}}(x,y)\):

\[
R_{\mathrm{deploy}}(\theta)=
\mathbb{E}_{(x,y)\sim P_{\mathrm{deploy}}}
\left[\ell(f_\theta(x),y)\right].
\]

Huấn luyện chỉ trực tiếp tối ưu ước lượng trên mẫu đã quan sát. Nếu dữ liệu huấn luyện khác xa dữ liệu triển khai (**distribution shift**), mất mát train thấp có thể không chuyển thành hiệu quả thực tế.

### 2.2. Chia train, validation và test

| Tập | Được sử dụng để làm gì? | Tránh sử dụng để làm gì? |
|---|---|---|
| **Train** | Học tham số, ước lượng thống kê tiền xử lý, tạo dữ liệu tăng cường. | Xem điểm train như bằng chứng duy nhất về khả năng tổng quát hóa. |
| **Validation** | Chọn kiến trúc, tốc độ học, ngưỡng phân loại, lịch huấn luyện và thời điểm dừng. | Trực tiếp cập nhật trọng số bằng gradient trong bài toán có giám sát chuẩn. |
| **Test** | Báo cáo đánh giá cuối cùng sau khi đã chốt lựa chọn. | Thử liên tục nhiều phương án rồi chọn theo điểm test. |

Ví dụ, với 10.000 ảnh có nhãn, có thể tách 8.000/1.000/1.000 ảnh cho train/validation/test, **nếu** điều này phù hợp bài toán và cách thu thập. Tỷ lệ chia không phải quy tắc cố định; tính độc lập giữa các tập quan trọng hơn tỷ lệ.

Các lỗi thường gặp:

1. **Rò rỉ qua tiền xử lý:** Tính trung bình và độ lệch chuẩn bằng toàn bộ dữ liệu rồi mới chia tập; chuẩn hóa bằng thống kê của cả test đã đưa thông tin của test vào pipeline.
2. **Rò rỉ qua mẫu liên quan:** Các khung hình kề nhau của cùng video, ảnh của cùng bệnh nhân hoặc ghi âm cùng một người nằm đồng thời trong train và test. Điểm test khi đó có thể quá lạc quan.
3. **Rò rỉ theo thời gian:** Dùng quan sát tháng 12 để dự đoán tháng 10 trong một bài toán dự báo. Cần chia theo thứ tự thời gian và chỉ dùng biến có sẵn tại thời điểm dự đoán.
4. **Rò rỉ qua đồ thị:** Trong dự đoán liên kết, để các cạnh mục tiêu ở tập test xuất hiện trong cấu trúc đầu vào train có thể làm lộ đáp án; giao thức chia phải phù hợp mục tiêu node-level, edge-level hay graph-level.

Nếu các mẫu độc lập và phân loại nhiều lớp, **stratified split** có thể giữ tỷ lệ nhãn giữa các tập. Nếu quan sát liên quan theo người, máy hoặc phiên thu thập, ưu tiên **group split**. Nếu dự đoán tương lai, ưu tiên **temporal split** hay backtesting. Không áp dụng chia ngẫu nhiên một cách máy móc.

### 2.3. Tiền xử lý và tăng cường dữ liệu theo từng loại đầu vào

| Dữ liệu | Biểu diễn và xử lý thường gặp | Điểm cần kiểm soát |
|---|---|---|
| **Ảnh** | Đổi kích thước, chuẩn hóa kênh màu, crop, lật hoặc xoay phù hợp. | Không dùng phép tăng cường làm đổi nhãn; phép lật có thể sai với chữ hoặc ký hiệu chỉ hướng. |
| **Âm thanh** | Chuẩn hóa sample rate, cắt khung, waveform hoặc phổ log-Mel. | Giữ thông tin thời gian; không để đoạn cùng bản ghi xuất hiện ở nhiều tập. |
| **Văn bản** | Tokenization, tạo từ vựng, padding, mask, biểu diễn chuỗi. | Không làm lộ văn bản đích vào đầu vào; xử lý tài liệu trùng và gần trùng. |
| **Chuỗi thời gian** | Cửa sổ quá khứ, biến trễ, chuẩn hóa theo train, đánh dấu thời điểm. | Không đưa giá trị tương lai vào đặc trưng; tránh cửa sổ train/test chồng lấn gây rò rỉ. |
| **Đồ thị** | Ma trận cạnh, đặc trưng nút/cạnh, tiểu đồ thị, sampling hàng xóm. | Cần xác định rõ cạnh nào được biết tại thời điểm suy luận và cách chia cạnh/nút/đồ thị. |

**Tăng cường dữ liệu (augmentation)** nhằm đưa vào những biến đổi có khả năng xuất hiện trong thực tế mà vẫn giữ nguyên ý nghĩa nhãn. Augmentation thường chỉ áp dụng cho train. Với lớp hiếm, có thể cân nhắc lấy mẫu, tăng cường hoặc trọng số mất mát, nhưng phải đánh giá thêm độ chính xác trên lớp quan trọng thay vì chỉ theo accuracy tổng thể.

## 3. Kiến trúc: cách mạng học biểu diễn từ đầu vào

Kiến trúc xác định chuỗi phép toán tạo nên \(f_\theta\): các lớp tuyến tính, phép tích chập, attention, hàm kích hoạt, kết nối tắt, gom thông tin và cơ chế truyền thông điệp. Mô hình học biểu diễn trung gian \(h_\theta(x)\) rồi dùng biểu diễn đó để dự đoán:

\[
h_\theta(x)=\operatorname{Encoder}_\theta(x),
\qquad
\hat y=\operatorname{Head}_\theta(h_\theta(x)).
\]

Một số **thiên lệch quy nạp (inductive bias)** hữu ích:

- **CNN:** Khai thác tính cục bộ và chia sẻ trọng số; thường là điểm khởi đầu hợp lý với ảnh và đặc trưng không gian.
- **Transformer:** Dùng attention để học quan hệ giữa các vị trí trong chuỗi hoặc các patch ảnh; phù hợp văn bản và nhiều bài toán đa phương thức, nhưng chi phí phụ thuộc cách tổ chức đầu vào.
- **RNN/LSTM/GRU và temporal CNN:** Mô hình hóa trật tự thời gian; có thể thích hợp với chuỗi hoặc tín hiệu có phụ thuộc tuần tự.
- **GNN:** Tổng hợp thông tin từ nút lân cận qua các cạnh; thích hợp khi quan hệ đồ thị có ý nghĩa đối với nhãn.

Không có kiến trúc tốt nhất cho mọi dữ liệu. Một Transformer lớn không nhất thiết thắng CNN nhỏ trên bộ ảnh ít nhãn; GNN chỉ hợp lý khi quan hệ đồ thị có ích và hợp lệ tại thời điểm dự đoán. Bên cạnh khả năng học, cần cân nhắc độ trễ suy luận, bộ nhớ, kích thước mô hình, lượng dữ liệu và khả năng triển khai.

**Phân biệt tham số và siêu tham số:** Trọng số và bias trong mạng là **tham số** được bộ tối ưu cập nhật. Số lớp, số chiều ẩn, kernel size, dropout, tốc độ học, batch size và lựa chọn bộ tối ưu là **siêu tham số** được người thiết kế/thuật toán tìm kiếm lựa chọn, thường dựa trên validation.

### Khi nào tăng độ phức tạp kiến trúc?

Nên bắt đầu từ mô hình đủ đơn giản để huấn luyện và kiểm chứng pipeline. Nếu cả điểm train và validation đều kém dù dữ liệu và tối ưu hóa đã được kiểm tra, khả năng biểu diễn có thể chưa đủ (**underfitting**). Khi train rất tốt nhưng validation kém, tăng độ lớn mô hình thường làm nguy cơ **overfitting** cao hơn; khi ấy cần xem lại độ đại diện dữ liệu, điều chuẩn và cách đánh giá.

## 4. Hàm mất mát: biến sai lệch thành tín hiệu học

**Hàm mất mát (loss)** là đại lượng có thể tối ưu bằng gradient để cập nhật tham số. **Chỉ số đánh giá (metric)** là cách đo chất lượng phục vụ quyết định sản phẩm. Chúng có liên quan nhưng không đồng nhất: mô hình phân loại thường tối ưu cross-entropy, còn người dùng quan tâm F1, recall, PR-AUC hoặc số trường hợp bỏ sót.

### 4.1. Các lựa chọn thông dụng

**Phân loại nhiều lớp (mỗi mẫu thuộc đúng một lớp).** Với nhãn đúng \(y\) và xác suất dự đoán \(p_k\) cho lớp \(k\):

\[
\ell_{\mathrm{CE}}=-\log p_y.
\]

Nếu dự đoán xác suất lớp đúng là \(0{,}8\), mất mát khoảng \(0{,}223\). Nếu xác suất lớp đúng chỉ \(0{,}2\), mất mát tăng lên khoảng \(1{,}609\). Cross-entropy phạt mạnh các dự đoán tự tin nhưng sai. Triển khai thực tế thường truyền **logits** trực tiếp cho một hàm cross-entropy có tính toán ổn định số; không cần tự áp dụng softmax trước.

**Phân loại nhị phân hoặc đa nhãn.** Binary cross-entropy (BCE) dùng cho nhãn \(y\in\{0,1\}\):

\[
\ell_{\mathrm{BCE}}(p,y)=
-\big[y\log p+(1-y)\log(1-p)\big].
\]

Trong bài toán đa nhãn, mỗi nhãn có thể đúng hoặc sai độc lập về đầu ra (ví dụ một đoạn âm thanh đồng thời có tiếng xe và tiếng mưa); BCE được tính cho từng nhãn. Trong PyTorch, lựa chọn thường dùng là **BCEWithLogitsLoss** để tránh mất ổn định số khi tính sigmoid và log riêng rẽ.

**Hồi quy.** Với sai số \(e=\hat y-y\):

\[
\ell_{\mathrm{MSE}}=e^2,\qquad
\ell_{\mathrm{MAE}}=|e|.
\]

MSE làm sai số lớn có ảnh hưởng mạnh hơn; MAE ít nhạy hơn với giá trị ngoại lai. **Huber loss** kết hợp phần bình phương ở gần 0 với phần tuyến tính ở sai số lớn. Việc chọn loss cần phản ánh chi phí sai số thực tế và đặc điểm nhiễu nhãn.

**Bài toán có cấu trúc hoặc học biểu diễn.** Nhận dạng lời nói khi chưa biết vị trí khớp giữa từng khung âm thanh và ký tự có thể dùng **CTC loss**; mô hình sinh văn bản thường tối ưu cross-entropy theo token; học biểu diễn tương phản có thể dùng **contrastive loss**. Loss phải tương thích với dạng nhãn và đầu ra, không chọn chỉ vì phổ biến.

### 4.2. Mất cân bằng nhãn và chi phí sai lầm

Nếu 95% ảnh là sản phẩm tốt, mô hình luôn dự đoán "tốt" vẫn đạt **95% accuracy** nhưng phát hiện **0%** sản phẩm lỗi. Cần theo dõi precision, recall, F1, confusion matrix và, khi lớp dương hiếm, thường cân nhắc PR-AUC.

Có thể thử **weighted cross-entropy**, focal loss, lấy mẫu hoặc điều chỉnh ngưỡng quyết định trên validation. Đây là các can thiệp khác nhau:

- **Trọng số loss** thay đổi mức phạt khi huấn luyện.
- **Lấy mẫu** thay đổi phân phối ví dụ mà mô hình gặp trong train.
- **Ngưỡng quyết định** thay đổi cách chuyển xác suất dự đoán thành nhãn sau khi huấn luyện.

Mọi lựa chọn đều có đánh đổi. Tăng recall có thể tăng false positive; thay đổi trọng số loss cũng có thể ảnh hưởng hiệu chuẩn xác suất. Cần đánh giá theo chi phí sai lầm và tỷ lệ lớp trong môi trường triển khai.

## 5. Tối ưu hóa: cập nhật tham số bằng gradient

Sau khi có dự đoán và tính loss trên một mini-batch \(B_t\), **lan truyền ngược (backpropagation)** dùng quy tắc đạo hàm dây chuyền để tính gradient theo tham số. Ví dụ với SGD:

\[
g_t=\nabla_\theta\left[
\frac{1}{|B_t|}\sum_{i\in B_t}
\ell(f_{\theta_t}(x_i),y_i)
\right],
\qquad
\theta_{t+1}=\theta_t-\eta_t g_t.
\]

\(\eta_t\) là **learning rate**. **Batch size** là số mẫu sử dụng trong một lần ước lượng gradient; **epoch** là một lượt đi qua toàn bộ tập train (theo cách tổ chức dữ liệu đang dùng).

**Ví dụ tính tay:** Giả sử chỉ có một tham số \(\theta=2\), loss \(L(\theta)=(\theta-1)^2\), learning rate \(\eta=0{,}1\). Đạo hàm là \(L'(\theta)=2(\theta-1)=2\). Một bước SGD cho \(\theta_{\mathrm{mới}}=2-0{,}1\times2=1{,}8\). Loss giảm từ \(1\) xuống \(0{,}64\). Với mạng thực tế, gradient được tính đồng thời cho hàng nghìn đến hàng tỷ tham số và bề mặt loss phức tạp hơn rất nhiều.

### 5.1. Bộ tối ưu và siêu tham số

| Lựa chọn | Cơ chế/ý nghĩa | Điều cần theo dõi |
|---|---|---|
| **SGD** | Bước theo hướng âm gradient của mini-batch. | Learning rate và lịch giảm tốc độ học có ảnh hưởng lớn. |
| **SGD + momentum** | Tích lũy hướng cập nhật, thường giúp giảm dao động. | Momentum và learning rate cần phối hợp. |
| **Adam** | Điều chỉnh bước cập nhật bằng ước lượng trung bình và bình phương gradient. | Thuận tiện làm baseline nhưng vẫn cần chọn learning rate hợp lý. |
| **AdamW** | Biến thể Adam với weight decay tách khỏi cập nhật gradient của loss. | Dùng rộng rãi cho nhiều kiến trúc; cần kiểm tra cả learning rate và weight decay. |
| **Learning-rate schedule** | Thay đổi learning rate trong quá trình học: warm-up, cosine decay, giảm khi chững lại... | Đặt lịch theo số bước/epoch và ngân sách huấn luyện. |

Một số vấn đề thực hành:

- Learning rate **quá lớn** có thể làm loss dao động mạnh, tăng vọt hoặc xuất hiện NaN; **quá nhỏ** khiến học chậm, chưa hội tụ trong ngân sách.
- Batch size ảnh hưởng nhiễu gradient, tốc độ huấn luyện và bộ nhớ. Cần điều chỉnh learning rate khi thay đổi đáng kể batch size thay vì mặc định kết quả tương đương.
- **Weight decay**, dropout, tăng cường dữ liệu và early stopping giúp kiểm soát overfitting bằng những cơ chế khác nhau.
- **Gradient clipping** hữu ích khi gradient đột biến, nhất là ở một số mô hình chuỗi; nó không thay thế việc sửa dữ liệu hay chọn learning rate phù hợp.
- **Early stopping** nên dựa vào chỉ số validation có ý nghĩa. Giữ lại checkpoint tốt nhất thay vì mặc định epoch cuối là tốt nhất.

### 5.2. Ví dụ một vòng huấn luyện bằng PyTorch

Ví dụ tối giản dưới đây phân loại ảnh xám \(28\times28\) thành 10 lớp. Giả định **train_loader** đã cung cấp tensor ảnh kiểu float có kích thước \([B,1,28,28]\), được tiền xử lý bằng thống kê từ tập train, và nhãn nguyên từ 0 đến 9. Mục đích của đoạn mã là chỉ ra mối liên hệ giữa **kiến trúc**, **loss** và **optimizer**:

~~~python
import torch
from torch import nn

# Kiến trúc: ảnh -> biểu diễn 128 chiều -> 10 logits.
model = nn.Sequential(
    nn.Flatten(),
    nn.Linear(28 * 28, 128),
    nn.ReLU(),
    nn.Linear(128, 10),
)

# Loss nhận logits thô và nhãn lớp nguyên, không softmax trước.
loss_fn = nn.CrossEntropyLoss()
optimizer = torch.optim.AdamW(
    model.parameters(), lr=1e-3, weight_decay=1e-4
)

model.train()
for images, labels in train_loader:
    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = loss_fn(logits, labels.long())
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
    optimizer.step()

# Validation: chỉ dự đoán và đo chất lượng, không cập nhật tham số.
model.eval()
with torch.no_grad():
    for images, labels in validation_loader:
        logits = model(images)
        predicted_classes = logits.argmax(dim=1)
        # Tích lũy predicted_classes và labels để tính metric.
~~~

Mã này minh họa vòng train/validation, không phải pipeline đầy đủ: khi chạy thực tế cần chuẩn bị DataLoader, cố định seed theo yêu cầu tái lập, xử lý thiết bị CPU/GPU, lưu checkpoint và tính metric trên toàn tập. Đặc biệt, cách chọn kiến trúc và loss phải thay đổi tương ứng nếu đầu vào là âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.

## 6. Ghép bốn thành phần vào một bài toán thực tế

**Tình huống minh họa (số liệu giả định, không phải kết quả thực nghiệm):** Một dây chuyền có 10.000 ảnh sản phẩm, trong đó khoảng 5% là sản phẩm lỗi. Mục tiêu là phát hiện ảnh lỗi để người vận hành kiểm tra lại.

**Bước 1 — Dữ liệu.** Kiểm tra chất lượng nhãn, định nghĩa rõ "lỗi" và nhóm ảnh theo máy, lô sản xuất hoặc phiên chụp nếu chúng có quan hệ chặt chẽ. Giả sử có thể chia hợp lệ thành 8.000 train, 1.000 validation và 1.000 test. Chỉ dùng train để ước lượng thống kê chuẩn hóa và tạo augmentation. Nếu mục tiêu là dự đoán lô sản xuất mới, cách chia phải mô phỏng lô mới.

**Bước 2 — Kiến trúc.** Bắt đầu với một CNN vừa phải làm baseline; thử kiến trúc mạnh hơn như CNN sâu hoặc Vision Transformer khi có đủ dữ liệu, tiền huấn luyện và ngân sách. Đầu ra cho phân loại hai lớp có thể là hai logits (dùng cross-entropy) hoặc một logit (dùng BCEWithLogitsLoss); cần nhất quán cách mã hóa nhãn.

**Bước 3 — Loss.** Dùng cross-entropy trước, theo dõi riêng recall lớp lỗi. Nếu số trường hợp bỏ sót quá lớn, thử trọng số lớp hoặc ngưỡng quyết định mới; lựa chọn dựa trên validation, kiểm soát false positive.

**Bước 4 — Tối ưu hóa.** Dùng AdamW làm điểm khởi đầu, thử một vài learning rate hợp lý, ghi nhận learning curve, lưu checkpoint theo validation. Nếu loss mất ổn định, kiểm tra learning rate, gradient, dữ liệu và batch.

**Bước 5 — Đánh giá.** Giả sử trên 1.000 ảnh test có 50 ảnh lỗi; mô hình dự đoán:

| | Thực tế lỗi | Thực tế tốt |
|---|---:|---:|
| **Dự đoán lỗi** | TP = 38 | FP = 12 |
| **Dự đoán tốt** | FN = 12 | TN = 938 |

Khi đó:

\[
\begin{aligned}
\mathrm{Accuracy} &= \frac{38+938}{1000}=97{,}6\%,\\
\mathrm{Precision}_{\mathrm{lỗi}} &= \frac{38}{38+12}=76\%,\\
\mathrm{Recall}_{\mathrm{lỗi}} &= \frac{38}{38+12}=76\%,\\
F1_{\mathrm{lỗi}} &= \frac{2\cdot0{,}76\cdot0{,}76}
{0{,}76+0{,}76}=76\%.
\end{aligned}
\]

Hệ thống luôn dự đoán "tốt" đạt 95% accuracy trên cùng tập nhưng có recall lớp lỗi bằng 0. Vì vậy, cần báo cáo **cả confusion matrix và metric gắn với mục tiêu**, đồng thời quyết định xem 12 sản phẩm lỗi bị bỏ sót trong ví dụ có chấp nhận được không.

Mặc dù ví dụ diễn đạt dưới dạng ảnh, logic tương tự áp dụng khi dự đoán lỗi từ tín hiệu máy, phân tích ý kiến văn bản, nhận dạng âm thanh hay dự đoán sự cố trên đồ thị thiết bị.

## 7. Điều chỉnh thiết kế theo loại dữ liệu

| Loại tác vụ | Dữ liệu và cách chia cần chú ý | Kiến trúc thường thử | Loss thường thử | Metric nên xét |
|---|---|---|---|---|
| Phân loại ảnh | Điều kiện chụp; ảnh gần trùng; chia theo đối tượng/phiên khi cần. | CNN, Vision Transformer. | Cross-entropy, weighted CE. | Accuracy, macro-F1, recall lớp quan trọng. |
| Nhận dạng tiếng nói | Sample rate, chất lượng phiên âm; tách theo người nói/phiên. | Encoder âm thanh CNN/Transformer. | CTC hoặc cross-entropy theo cách căn chỉnh chuỗi. | WER, CER. |
| Phân loại văn bản | Tokenization, trùng tài liệu, thay đổi ngôn ngữ/chủ đề. | Transformer encoder, mô hình chuỗi. | Cross-entropy hoặc BCE cho đa nhãn. | Macro-F1, precision/recall theo lớp. |
| Dự báo chuỗi thời gian | Trật tự thời gian, cửa sổ quá khứ, biến có sẵn khi dự đoán. | Temporal CNN, LSTM/GRU, Transformer. | MAE, MSE, Huber. | MAE/RMSE trên giai đoạn tương lai, theo horizon. |
| Phân loại nút/cạnh đồ thị | Quan hệ có sẵn lúc suy luận; chia node/edge/graph theo mục tiêu. | GNN với message passing, graph Transformer. | Cross-entropy, BCE hoặc loss cho liên kết. | F1, ROC-AUC/PR-AUC tùy cân bằng nhãn. |

Đây là **những điểm khởi đầu để thử nghiệm**, không phải bảng quy tắc bắt buộc. Chẳng hạn ảnh có thể được đưa qua một Transformer đã tiền huấn luyện; chuỗi thời gian có thể cần mô hình đơn giản hơn nếu ít dữ liệu; hiệu quả chỉ được xác nhận qua đánh giá đúng giao thức.

## 8. So sánh thực nghiệm và tìm nguyên nhân khi mô hình kém

### 8.1. Thiết kế phép so sánh có kiểm soát

Khi muốn biết một thành phần có đóng góp thực sự hay không, nên tạo **baseline** rồi thay đổi có chủ đích một yếu tố. Với bài toán phân loại ảnh ở mục 6, có thể lập kế hoạch:

| Thí nghiệm | Dữ liệu | Kiến trúc | Loss | Bộ tối ưu | Câu hỏi kiểm chứng |
|---|---|---|---|---|---|
| **E0 — baseline** | Chia cố định, tiền xử lý cơ bản. | CNN nhỏ. | CE. | AdamW, lr \(10^{-3}\). | Mức hiệu quả ban đầu là bao nhiêu? |
| **E1 — augmentation** | Như E0 nhưng thêm augmentation hợp lệ cho train. | CNN nhỏ. | CE. | Như E0. | Đa dạng dữ liệu có giúp validation/test? |
| **E2 — kiến trúc** | Như E0. | CNN lớn hơn. | CE. | Như E0. | Tăng khả năng biểu diễn có ích không? |
| **E3 — trọng số loss** | Như E0. | CNN nhỏ. | Weighted CE. | Như E0. | Recall lớp lỗi có cải thiện và false positive tăng bao nhiêu? |
| **E4 — learning rate** | Như E0. | CNN nhỏ. | CE. | AdamW, lr \(10^{-4}\). | Độ ổn định/hội tụ thay đổi ra sao? |

Giữ cố định split, định nghĩa nhãn, cách tính metric và ngân sách huấn luyện khi có thể. Chỉ so sánh số epoch nếu mỗi cấu hình nhận ngân sách tính toán tương đương hoặc đã giải thích khác biệt. Với các mô hình ngẫu nhiên, nên thử nhiều seed và báo trung bình/độ biến động. Nếu có tiền huấn luyện, phải ghi rõ nguồn và mức truy cập dữ liệu của mô hình.

**Quy trình chọn mô hình:** Theo dõi train và validation trong quá trình thử nghiệm → chọn checkpoint, kiến trúc và ngưỡng bằng validation → chốt toàn bộ quyết định → đánh giá test → báo cáo metric cùng số mẫu, độ trễ suy luận, thời gian train và tài nguyên. Nếu dùng test để thử đi thử lại, test đã trở thành một dạng validation và cần có đánh giá độc lập mới.

### 8.2. Đọc tín hiệu từ kết quả

| Quan sát | Giả thuyết cần kiểm tra | Hướng xử lý ưu tiên |
|---|---|---|
| Train loss cao và validation loss cũng cao. | Underfitting; đặc trưng yếu; tối ưu chưa hội tụ; nhãn nhiễu. | Kiểm tra pipeline và nhãn, thử learning rate, sau đó cân nhắc tăng khả năng biểu diễn. |
| Train loss thấp, validation loss cao hoặc tăng. | Overfitting, phân phối khác nhau, tập validation khó hơn. | Kiểm tra split, augmentation, điều chuẩn, early stopping và độ đại diện dữ liệu. |
| Train loss dao động lớn, NaN hoặc gradient bùng nổ. | Learning rate quá cao; giá trị đầu vào bất thường; vấn đề ổn định số. | Kiểm tra batch lỗi, chuẩn hóa, loss/logits, giảm learning rate và thử gradient clipping. |
| Accuracy cao nhưng recall lớp hiếm thấp. | Mất cân bằng nhãn, ngưỡng chưa phù hợp, loss không phản ánh chi phí bỏ sót. | Phân tích confusion matrix, PR curve, thử weighted loss hoặc điều chỉnh ngưỡng trên validation. |
| Validation rất tốt một cách bất thường. | Rò rỉ qua bản sao, người dùng/máy/phiên, thống kê tiền xử lý hoặc nhãn tương lai. | Rà soát toàn bộ ranh giới train/validation/test và tách lại theo nhóm/thời gian khi cần. |
| Điểm offline tốt nhưng hiệu quả sau triển khai giảm. | Dịch chuyển phân phối, thay đổi thiết bị/quy trình hoặc nhãn thực tế. | Thu thập và đánh giá dữ liệu mới đại diện, kiểm tra drift và cân nhắc cập nhật mô hình. |

Một thí nghiệm tốt luôn ghi lại **thay đổi được thực hiện**, **giả thuyết**, **bộ dữ liệu/split**, **seed**, **loss train/validation**, **metric theo tác vụ** và **chi phí tài nguyên**. Chỉ nhìn một con số accuracy cao rất dễ dẫn đến kết luận sai.

## 9. Bài tập tự kiểm tra

**Bài 1 — Xác định bốn thành phần.** Một nhóm dùng bản ghi tiếng máy để phân loại "bình thường/bất thường". Họ chuẩn hóa tín hiệu, chuyển sang phổ log-Mel, huấn luyện CNN bằng BCEWithLogitsLoss và AdamW. Hãy xác định dữ liệu/tiền xử lý, kiến trúc, loss và tối ưu hóa. Nếu các đoạn từ cùng một bản ghi xuất hiện ở cả train và test, điều gì có thể xảy ra?

**Bài 2 — Loss hay metric?** Một mô hình dự đoán lỗi đạt train loss liên tục giảm nhưng recall trên validation từ 80% giảm xuống 60% khi huấn luyện lâu hơn. Có thể kết luận bộ tối ưu đã thất bại không? Nên chọn checkpoint dựa trên điều gì?

**Bài 3 — Tính tay một bước cập nhật.** Với \(L(w)=(w-3)^2\), \(w_0=5\), learning rate \(0{,}25\), hãy tính gradient, \(w_1\) và loss sau một bước SGD.

**Bài 4 — Thiết kế thử nghiệm.** Với dữ liệu dự báo nhiệt độ theo giờ, hãy nêu cách chia train/validation/test, loss và metric phù hợp, cùng một điều kiện phải giữ nguyên khi so sánh LSTM với Transformer.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dữ liệu là bản ghi tiếng máy và nhãn, xử lý bằng chuẩn hóa và log-Mel; CNN là kiến trúc; BCEWithLogitsLoss là loss; AdamW là bộ tối ưu. Các đoạn cùng bản ghi ở cả hai tập gây phụ thuộc, khiến ước lượng trên test có thể quá lạc quan.
2. Chưa thể kết luận bộ tối ưu thất bại: giảm loss trên train là điều được kỳ vọng, nhưng mô hình có thể overfit hoặc ngưỡng phân loại chưa phù hợp. Chọn checkpoint theo metric validation phản ánh chi phí bỏ sót, kèm precision/false positive; không lựa chọn theo train loss duy nhất.
3. \(L'(w)=2(w-3)\), tại \(w_0=5\) gradient bằng \(4\). Do đó \(w_1=5-0{,}25\times4=4\), loss giảm từ \(4\) xuống \(1\).
4. Chia theo thời gian, giữ validation/test ở các giai đoạn sau train; fit bộ chuẩn hóa chỉ trên train. Có thể huấn luyện bằng MAE hoặc MSE, báo MAE/RMSE theo từng chân trời dự báo. Giữ nguyên các cửa sổ đầu vào, tập chia, định nghĩa mục tiêu, cách đánh giá và ngân sách so sánh.

</details>

## 10. Những điều cần ghi nhớ

- **Dữ liệu** xác định tín hiệu có thể học và tính đại diện của phép đánh giá; split sai có thể vô hiệu hóa cả thí nghiệm.
- **Kiến trúc** quyết định khả năng biểu diễn và chi phí tính toán; chọn theo đặc điểm tác vụ và kiểm chứng bằng thực nghiệm.
- **Hàm mất mát** tạo tín hiệu gradient, còn **metric** phản ánh chất lượng cần ra quyết định; hai đại lượng không nhất thiết trùng nhau.
- **Tối ưu hóa** quyết định cách cập nhật tham số; hội tụ tốt trên train không đồng nghĩa tổng quát hóa tốt.
- Khi thay đổi một yếu tố, cần giữ các điều kiện còn lại đủ nhất quán, báo cả chất lượng lẫn chi phí, và dùng **validation để lựa chọn, test để kiểm chứng cuối cùng**.

Bốn thành phần tạo thành một vòng thiết kế có kiểm chứng: **hiểu dữ liệu → chọn biểu diễn/kiến trúc → định nghĩa lỗi cần giảm → tối ưu tham số → đánh giá trên dữ liệu chưa thấy → điều chỉnh giả thuyết**. Tư duy này có thể tái sử dụng khi chuyển từ ảnh sang âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.
