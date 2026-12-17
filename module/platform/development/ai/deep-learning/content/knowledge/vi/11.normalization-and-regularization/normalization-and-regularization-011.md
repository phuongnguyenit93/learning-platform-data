# Thiết kế ablation study cho các kỹ thuật điều chuẩn

## 1. Ablation study là gì và tại sao cần thực hiện?

**Ablation study** (nghiên cứu loại bỏ hoặc thay đổi thành phần) là phương pháp thực nghiệm có kiểm soát nhằm xác định đóng góp của từng kỹ thuật trong một hệ thống học máy. Khi một mô hình sử dụng đồng thời **weight decay, dropout, data augmentation, label smoothing, early stopping** và các phép chuẩn hóa, việc mô hình đạt điểm cao chưa cho biết thành phần nào thật sự hữu ích, thành phần nào thừa, hoặc những thành phần nào chỉ hiệu quả **khi kết hợp với nhau**.

Ví dụ, một nhóm báo cáo mô hình phân loại ảnh với dropout, AdamW weight decay và augmentation đạt macro-F1 bằng 0,86. Kết quả đó chưa trả lời được:

- Dropout có cải thiện macro-F1 so với **cùng mô hình không dropout** không?
- Weight decay có còn hữu ích nếu đã dùng augmentation?
- Nếu bỏ augmentation, dropout có trở nên quan trọng hơn không?
- Khác biệt 0,01 điểm có lớn hơn độ biến thiên do seed hay cách chia dữ liệu không?
- Chi phí huấn luyện hoặc suy luận tăng bao nhiêu để đổi lấy cải thiện này?

Ablation giúp kiểm tra những câu hỏi đó bằng thí nghiệm thay đổi có chủ đích, thay vì suy đoán từ tên kỹ thuật.

Trong chương **Chuẩn hóa và điều chuẩn** của module **AI_DEEP_LEARNING**, bài này áp dụng cho việc thiết kế, huấn luyện và đánh giá mạng nơ-ron xử lý **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Mục tiêu không chỉ chọn regularizer cho mô hình, mà còn biết cách **so sánh kiến trúc, biểu diễn và phương pháp tối ưu bằng bằng chứng thực nghiệm có thể tái lập**.

> **Nguyên tắc:** Muốn quy một khác biệt hiệu năng cho một kỹ thuật, hãy giữ những yếu tố liên quan khác tương đương, dùng dữ liệu đánh giá độc lập, đo độ biến thiên giữa các lần huấn luyện và kiểm tra cả tương tác giữa các kỹ thuật.

Ablation thường cho **bằng chứng nhân quả trong phạm vi thiết lập đã kiểm soát**: “khi thay đổi thành phần X trong cấu hình Y trên dữ liệu Z, metric thay đổi như thế này”. Nó **không tự chứng minh** rằng X sẽ luôn tốt hơn trên mọi bộ dữ liệu, kiến trúc hoặc ngân sách huấn luyện.

### 1.1. Phân biệt ablation, benchmark và hyperparameter search

| Hoạt động | Câu hỏi chính | Cách làm | Rủi ro cần tránh |
| --- | --- | --- | --- |
| **Benchmark** | Hệ thống A hay B đạt kết quả tốt hơn theo giao thức chung? | So sánh các cấu hình hoàn chỉnh | Các khác biệt về tài nguyên, preprocessing hoặc test bị bỏ qua |
| **Ablation** | Thành phần nào tạo ra khác biệt trong cấu hình đang xét? | Bật/tắt hoặc thay một biến, có đối chứng | Đổi nhiều biến mà vẫn quy kết cho một biến |
| **Tuning** | Giá trị siêu tham số nào hoạt động tốt nhất? | Thử các giá trị trên validation | Dùng test để chọn tham số, hoặc so ngân sách tuning không công bằng |
| **Sensitivity analysis** | Kết quả nhạy đến mức nào khi thay giá trị? | Quét một vùng giá trị và xem xu hướng | Chỉ báo điểm tốt nhất mà che giấu độ nhạy |

Một ablation tốt có thể chứa bước tuning có kiểm soát và phân tích độ nhạy, nhưng cần báo cáo rõ **đã điều chỉnh những gì** và **theo tiêu chí nào**.

## 2. Xác định chính xác các kỹ thuật được so sánh

Thuật ngữ **điều chuẩn (regularization)** thường chỉ các biện pháp nhằm hạn chế overfitting hoặc khuyến khích mô hình học quy luật có khả năng khái quát. **Normalization** chủ yếu thay đổi thang đo hoặc phân phối của biểu diễn, giúp quá trình tối ưu ổn định trong một số kiến trúc; nó có thể có *hiệu ứng điều chuẩn* nhưng **không đồng nghĩa** với regularization.

| Thành phần | Thay đổi điều gì? | Điểm cần cố định khi làm ablation |
| --- | --- | --- |
| **L2 penalty** | Thêm \(\lambda\|\theta\|_2^2\) hoặc hệ số tương ứng vào mục tiêu | Quy ước hệ số, tập tham số được phạt, optimizer |
| **Weight decay (AdamW/SGD)** | Làm co tham số khi cập nhật, theo quy tắc của optimizer | Decoupled hay coupled, hệ số, tham số được áp dụng |
| **Dropout** | Ngẫu nhiên loại một phần activation khi training | Xác suất \(p\), vị trí, thứ tự với normalization, chế độ eval |
| **Data augmentation** | Tạo biến thể huấn luyện bảo toàn thông tin cần dự đoán | Phân phối biến đổi, xác suất, độ mạnh, chỉ dùng train |
| **Label smoothing** | Làm mềm phân phối nhãn đích khi tính loss | Công thức smoothing, \(\varepsilon\), số lớp, metric |
| **Early stopping** | Chọn thời điểm ngừng/khôi phục checkpoint theo validation | Metric, patience, min_delta, ngân sách tối đa |
| **Mixup/CutMix** | Kết hợp mẫu và thường kết hợp nhãn | Phân phối trộn, điều kiện nhãn, phạm vi áp dụng |
| **Stochastic depth / DropPath** | Bỏ ngẫu nhiên nhánh/block khi training | Tỷ lệ theo độ sâu, điều kiện kiến trúc |
| **BatchNorm/LayerNorm/GroupNorm** | Chuẩn hóa activation theo chiều/quy ước khác nhau | Vị trí, affine parameters, thống kê train/eval |

Không nhất thiết đưa tất cả vào một nghiên cứu. Chọn **ít kỹ thuật nhưng có giả thuyết rõ và đủ số lần lặp** tốt hơn một bảng rất lớn chỉ chạy mỗi cấu hình một lần.

### 2.1. L2 penalty và weight decay: không phải lúc nào cũng tương đương

Một dạng L2 penalty:

\[
\boxed{\mathcal L_{\mathrm{total}}(\theta)
=\mathcal L_{\mathrm{task}}(\theta)
+\frac{\lambda}{2}\|\theta\|_2^2.}
\]

Đạo hàm của phần phạt là \(\lambda\theta\). Với SGD gradient descent thông thường:

\[
\begin{aligned}
\theta_{t+1}
&=\theta_t-\eta_t(\nabla\mathcal L_{\mathrm{task}}+\lambda\theta_t)\\
&=(1-\eta_t\lambda)\theta_t
-\eta_t\nabla\mathcal L_{\mathrm{task}}.
\end{aligned}
\]

Vì vậy, với **SGD cơ bản**, L2 penalty theo quy ước trên tương đương một dạng weight decay nhân \((1-\eta_t\lambda)\). Nhưng với **Adam**, nếu cộng \(\lambda\theta\) vào gradient rồi đưa qua thống kê moment thích nghi, cập nhật **không giống** weight decay được tách khỏi gradient của **AdamW**.

Một dạng cập nhật khái niệm của AdamW là:

\[
\boxed{\theta_{t+1}
=(1-\eta_t\lambda)\theta_t
-\eta_t\,u_t,}
\]

trong đó \(u_t\) là hướng cập nhật thích nghi tính từ gradient loss nhiệm vụ theo các quy tắc Adam. Vì vậy:

- Ghi rõ `Adam` hay `AdamW`, không chỉ ghi “L2 = 0,01”.
- Giữ nhất quán tham số nào nhận weight decay. Thông thường có thể **loại bias và tham số scale/shift của normalization** khỏi decay, nhưng cần công bố rõ quy tắc và kiểm chứng.
- Đặt `weight_decay=0` trong AdamW là đối chứng sạch nếu các thiết lập còn lại được giữ nguyên; không nên đổi cả optimizer để “tắt weight decay”.

### 2.2. Dropout

Với inverted dropout, trên training:

\[
\boxed{\tilde h=\frac{m\odot h}{1-p},
\quad m_j\sim\operatorname{Bernoulli}(1-p),}
\]

trong đó \(0\le p<1\) là xác suất loại, \(m\) là mask. Khi đánh giá bằng `model.eval()`, dropout tiêu chuẩn **không tiếp tục lấy mask ngẫu nhiên**; đầu ra giữ nguyên \(h\) theo quy ước inverted dropout.

Khi ablation, phải thống nhất:

- Dropout đặt **ở đâu** (sau activation, trước/sau residual, trên attention hay trên đặc trưng)?
- Dùng **một hay nhiều** dropout layer?
- \(p=0\) có thật sự là phiên bản chỉ tắt dropout, không thay kiến trúc hay số tham số?
- Có bật `model.eval()` khi đo validation/test hay không?

Dropout quá mạnh có thể gây **underfitting**, nhất là khi dữ liệu nhỏ, mô hình hẹp hoặc đã có augmentation rất mạnh. Nếu xác suất thấp vẫn cải thiện nhưng \(p\) lớn làm giảm metric, kết quả ablation nên phản ánh cả **độ nhạy theo \(p\)** chứ không chỉ một điểm.

### 2.3. Label smoothing

Với \(K\) lớp và nhãn đúng \(y\), một quy tắc smoothing phổ biến:

\[
\boxed{q_k=(1-\varepsilon)\mathbf 1[k=y]
+\frac{\varepsilon}{K},\quad 0\le\varepsilon<1.}
\]

Do đó nhãn đúng nhận \(1-\varepsilon+\varepsilon/K\), mỗi lớp khác nhận \(\varepsilon/K\). Ví dụ \(K=4\), \(\varepsilon=0{,}1\), nhãn lớp 2 có mục tiêu:

\[
q=(0{,}025,\ 0{,}025,\ 0{,}925,\ 0{,}025).
\]

Label smoothing có thể giảm sự tự tin quá mức trong một số thiết lập, nhưng không đảm bảo calibration tốt hoặc accuracy tăng; tác động lên ranking, distillation hoặc khả năng phát hiện mẫu ngoài phân phối cần được kiểm chứng. Khi so sánh, dùng **cùng kiến trúc output logits, cùng train split và cùng loss cơ sở**, chỉ thay \(\varepsilon\).

### 2.4. Data augmentation và normalization

Augmentation dùng một phân phối biến đổi \(T\) để tối ưu gần đúng:

\[
\boxed{\mathcal L_{\mathrm{aug}}(\theta)
=\mathbb E_{(x,y)\sim D_{\mathrm{train}}}
\mathbb E_{T\sim\mathcal A}
\left[\ell(f_\theta(T(x)),y)\right].}
\]

Biểu thức giả định phép biến đổi **giữ nguyên nhãn mục tiêu**. Với mixup hoặc các biến đổi làm nhãn thay đổi, công thức cần thay bằng mục tiêu tương thích với nhãn đã trộn.

Ví dụ, đảo ngang ảnh có thể phù hợp cho nhận diện một số vật thể nhưng sai với nhận dạng chữ hoặc phân biệt trái/phải. Thêm tiếng ồn có thể giữ danh tính người nói nhưng làm sai nhãn trong bài toán phát hiện tiếng ồn bất thường. Time shift có thể hợp lệ cho phân loại trạng thái nhưng không phù hợp với một số bài toán dự báo theo mốc thời gian cố định.

**Normalization** như `BatchNorm` và `LayerNorm` thay đổi cả cách tính, tính ổn định và tương tác với dropout/weight decay. Nếu muốn nghiên cứu “hiệu ứng regularization của normalization”, cần coi đây là **một biến can thiệp riêng**, nêu rõ số tham số, phép tính và trạng thái train/eval có thể thay đổi, không suy diễn mọi khác biệt là do giảm overfitting.

## 3. Đặt câu hỏi, giả thuyết và tiêu chí thành công

Một ablation study nên bắt đầu **trước khi nhìn kết quả** bằng các câu hỏi có thể kiểm chứng:

| Câu hỏi | Giả thuyết cần kiểm tra | Thước đo và dấu hiệu hỗ trợ |
| --- | --- | --- |
| Dropout có ích không? | Giảm chênh lệch train–validation mà không làm metric validation tệ đi | Macro-F1/val loss, khoảng cách train–val, độ biến thiên seed |
| Weight decay có ích không? | Cải thiện khái quát với chi phí gần tương đương | Validation/test metric, chuẩn trọng số, hiệu quả qua \(\lambda\) |
| Augmentation có ích không? | Tăng độ bền với biến đổi hợp lệ của dữ liệu | Metric trên nhóm điều kiện mới và tập validation bình thường |
| Label smoothing có ích không? | Giảm độ tự tin sai trên dữ liệu chưa thấy | Negative log-likelihood, Brier score, ECE kèm cách ước lượng |
| Kết hợp các kỹ thuật có bổ trợ nhau? | Hiệu ứng của A thay đổi khi bật B | Tương tác trong thiết kế factorial |
| Chi phí có hợp lý? | Lợi ích chất lượng đáng để tăng thời gian/VRAM | Throughput, peak memory, latency, ngân sách tuning |

**Chỉ số chính (primary metric)** cần được xác định trước. Ví dụ với tập phân loại rất mất cân bằng, macro-F1 hoặc PR-AUC có thể phù hợp hơn accuracy; với dự báo chuỗi thời gian dùng MAE/RMSE/MASE tùy mục tiêu; với retrieval xem Recall@k hoặc mAP. Chọn metric sau khi thấy cấu hình nào đạt cao nhất dễ tạo thiên lệch lựa chọn.

Metric thứ cấp nên gồm **train loss, validation loss, độ ổn định, hiệu chuẩn xác suất, số epoch/step tới checkpoint tốt nhất, thời gian và bộ nhớ**. Một regularizer giúp validation tốt hơn nhưng tăng gấp đôi thời gian huấn luyện có thể không phù hợp với ngân sách sản phẩm.

### 3.1. Chỉ số chênh lệch train–validation không phải bằng chứng duy nhất

Với cùng loại loss được đo nhất quán trên hai tập, có thể quan sát:

\[
\Delta_{\mathrm{gap}}
=\mathcal L_{\mathrm{val}}-\mathcal L_{\mathrm{train}}.
\]

Khoảng cách lớn đôi khi gợi ý overfitting, nhưng không thể diễn giải độc lập:

- Nếu train dùng augmentation và dropout còn validation thì không, **train loss đang đo trên phân phối/quy tắc khác**.
- Nếu label smoothing chỉ dùng khi train còn validation loss dùng nhãn hard, hai loss có thể **khác mục tiêu**.
- Nếu batch nhỏ với BatchNorm, chế độ train/eval làm phân phối output khác nhau.

Để so công bằng hơn, có thể báo thêm **train-set evaluation loss** tính trên train ở chế độ `eval()`, **không augmentation**, với cùng cách tính loss như validation. Tuy nhiên, training vẫn phải dùng regularizer theo đúng cấu hình. Tránh kết luận “overfitting đã hết” chỉ vì khoảng cách loss biến mất do train objective khó hơn.

## 4. Thiết kế baseline đáng tin cậy

### 4.1. Baseline là một cấu hình cụ thể, không phải tên gọi

Một **baseline tối thiểu** thường gồm cùng encoder/head, cùng dữ liệu train, optimizer, lịch learning rate và ngân sách huấn luyện, nhưng **tắt những kỹ thuật regularization đang được khảo sát**. Tuy nhiên, vẫn phải giữ các bước **tiền xử lý bắt buộc** như đổi shape, đưa dữ liệu vào miền hợp lệ hoặc chuẩn hóa theo yêu cầu kỹ thuật; tắt mọi preprocessing có thể tạo đối chứng không có ý nghĩa.

Ví dụ khi khảo sát weight decay, dropout, augmentation và label smoothing:

| Yếu tố | Baseline |
| --- | --- |
| Kiến trúc | MLP 2 tầng ẩn, chiều rộng cố định |
| Optimizer | AdamW với `weight_decay=0` |
| Learning rate/schedule | Một giá trị/lịch cố định |
| Dropout | \(p=0\) |
| Augmentation đang nghiên cứu | Tắt; giữ quy tắc tiền xử lý bắt buộc |
| Label smoothing | \(\varepsilon=0\) |
| Checkpoint | Chọn bằng cùng metric validation và quy tắc chung |
| Test | Không sử dụng trong tuning/ablation |

**Lưu ý:** AdamW với `weight_decay=0` vẫn là AdamW; việc thay sang SGD sẽ thay đổi nhiều yếu tố. Với mô hình tiền huấn luyện, dropout hoặc norm có thể là phần mặc định đã gắn vào kiến trúc; cần ghi chính xác **bật/tắt có làm thay đổi công thức forward và các tham số khác không**.

### 4.2. Full configuration và leave-one-out

Nếu hệ thống cuối có các regularizer \(A,B,C\), hai câu hỏi khác nhau:

1. **Thêm một kỹ thuật vào baseline:** Baseline so với Baseline+\(A\), Baseline+\(B\), Baseline+\(C\). Cách này đo hiệu ứng đơn lẻ trong điều kiện ít regularization.
2. **Loại một kỹ thuật khỏi cấu hình đầy đủ:** Full \((A+B+C)\) so với Full\(-A\), Full\(-B\), Full\(-C\). Cách này đo đóng góp **có điều kiện** trong hệ thống cuối.

Hai kết luận có thể khác nhau vì tương tác: một kỹ thuật riêng lẻ không cải thiện baseline nhưng vẫn hữu ích khi phối hợp với một thành phần khác, hoặc ngược lại.

```mermaid
flowchart TD
    Q["Câu hỏi nghiên cứu + primary metric"] --> D["Split train / validation / test"]
    D --> B["Cố định baseline và full config"]
    B --> O["One-factor-at-a-time:\nBaseline, +A, +B, +C"]
    B --> L["Leave-one-out:\nFull, -A, -B, -C"]
    B --> F["Factorial nếu cần:\nKiểm tra tương tác A×B"]
    O --> R["Chạy nhiều seed; ghi metric và chi phí"]
    L --> R
    F --> R
    R --> V["Phân tích validation, độ bất định"]
    V --> S["Chọn cấu hình và khóa pipeline"]
    S --> T["Đánh giá test độc lập"]
```

## 5. Ba thiết kế ablation thường dùng

### 5.1. One-factor-at-a-time (OFAT)

Giữ tất cả các biến khác cố định và thay **một** kỹ thuật. Với baseline \(B\), hiệu ứng thêm dropout \(D\):

\[
\boxed{\Delta_D
=M(B+D)-M(B),}
\]

trong đó \(M\) là metric **càng cao càng tốt**, ví dụ validation macro-F1 tính theo điểm phần trăm. Nếu metric là loss càng thấp càng tốt, cần đổi dấu khi trình bày lợi ích hoặc ghi rõ hiệu ứng dương/âm.

Ưu điểm: dễ triển khai, dễ diễn giải. Hạn chế: **không đo được tương tác** giữa các thành phần. Ví dụ, dropout có thể giúp khi không dùng augmentation nhưng làm giảm hiệu năng khi augmentation đã mạnh.

### 5.2. Leave-one-out từ cấu hình đầy đủ

Cho cấu hình đầy đủ \(F\) có \(A,B,C\). Hiệu ứng của việc giữ \(A\) khi các thành phần khác đã bật:

\[
\boxed{\Delta_{A\mid B,C}
=M(F)-M(F-A).}
\]

Nếu giá trị dương, trong điều kiện \(B,C\) đang sử dụng, cấu hình có \(A\) cho metric cao hơn cấu hình bỏ \(A\) trên dữ liệu và quy trình đã đo.

Không nên diễn giải \(\Delta_{A\mid B,C}\) là đóng góp “thuần túy, độc lập và có thể cộng” của \(A\), bởi các hiệu ứng có thể phụ thuộc nhau. Đặc biệt khi một thành phần quan trọng bị bỏ, các siêu tham số tối ưu của các thành phần còn lại cũng có thể đổi.

### 5.3. Factorial design và hiệu ứng tương tác

Với hai yếu tố nhị phân \(A\) và \(B\), thiết kế \(2^2\) có **bốn** cấu hình:

| Cấu hình | A | B | Metric \(M\) (ví dụ giả định, điểm %) |
| --- | --- | --- | ---: |
| Baseline | Tắt | Tắt | 78,0 |
| Chỉ A | Bật | Tắt | 80,0 |
| Chỉ B | Tắt | Bật | 79,0 |
| A + B | Bật | Bật | 80,5 |

Giả sử \(A=\) dropout, \(B=\) weight decay. Hiệu ứng thêm dropout **khi không có weight decay**:

\[
\Delta_{A\mid\neg B}=80{,}0-78{,}0=\boxed{+2{,}0}.
\]

Hiệu ứng thêm dropout **khi đã có weight decay**:

\[
\Delta_{A\mid B}=80{,}5-79{,}0=\boxed{+1{,}5}.
\]

Với metric tính bằng **điểm phần trăm**, tương tác theo quy ước **hiệu số của hai hiệu số** là:

\[
\boxed{
I_{AB}
=M(A+B)-M(A)-M(B)+M(\varnothing)
=80{,}5-80{,}0-79{,}0+78{,}0
=-0{,}5\text{ điểm}.
}
\]

Diễn giải: trong ví dụ giả định, lợi ích của dropout khi bật weight decay **thấp hơn 0,5 điểm** so với khi tắt weight decay. **Tương tác âm không đồng nghĩa kết hợp là xấu**: tổ hợp A+B vẫn đạt 80,5, cao nhất trong bốn giá trị này. Nó chỉ nói lợi ích kết hợp **ít hơn** tổng hai hiệu ứng tính từ baseline theo thang metric đã chọn.

Với hai yếu tố có nhiều mức, có thể dùng thiết kế factorial lớn hơn hoặc chọn vài mức có ý nghĩa. Số cấu hình tăng nhanh: \(k\) kỹ thuật nhị phân cần \(2^k\) cấu hình nếu muốn duyệt đầy đủ. Khi ngân sách hạn chế, chọn các cặp tương tác có cơ sở lý thuyết, dùng thiết kế phân số hoặc thí nghiệm tuần tự, nhưng phải nêu rõ tương tác nào **không được ước lượng**.

## 6. Tách hiệu ứng của regularizer khỏi hiệu ứng của tuning

Một bẫy phương pháp phổ biến là so:

- Baseline dùng learning rate, epochs và scheduler mặc định, **chưa tuning**.
- Mô hình có dropout được tìm learning rate, \(p\), weight decay, batch size và early stopping qua hàng chục lần thử.

Nếu mô hình thứ hai tốt hơn, **không thể quy toàn bộ chênh lệch cho dropout**. Cần định nghĩa rõ chế độ ablation:

| Chế độ | Cách làm | Câu hỏi trả lời được |
| --- | --- | --- |
| **Fixed-hyperparameter ablation** | Giữ LR, optimizer, schedule, batch, architecture và ngân sách cố định; chỉ thay biến nghiên cứu | Hiệu ứng khi can thiệp kỹ thuật trong cấu hình tham chiếu |
| **Re-tuned ablation** | Mỗi cấu hình được tuning trong không gian và ngân sách được quy định công bằng | Khả năng tốt nhất của từng cấu hình dưới ngân sách tuning đó |

Cả hai chế độ có thể hữu ích, nhưng **trả lời những câu hỏi khác nhau**. Nếu công bố “dropout giúp +1,5 điểm”, phải nói rõ đây là hiệu ứng **tại cùng siêu tham số** hay hiệu ứng **sau khi mỗi phương án được tuning lại**.

### 6.1. Giữ công bằng về số bước và thời gian

Trong các ablation về regularization:

- Cố định số **optimizer updates tối đa** giúp so chất lượng khi đã cấp cùng ngân sách cập nhật.
- Cố định **thời gian huấn luyện** giúp so khả năng sử dụng tài nguyên thực tế; các augmentation có chi phí CPU/GPU khác nhau có thể hoàn tất số cập nhật khác nhau.
- Cố định **số epoch** dễ làm nhưng chưa đủ khi sampling/gradient accumulation hoặc kích thước dữ liệu hiệu dụng khác nhau.
- Nếu **early stopping** là một biến đang nghiên cứu, phải báo cả số epoch/updates thực tế; nếu early stopping là quy trình chọn checkpoint chung, áp dụng nhất quán cho mọi cấu hình.

Nên có một so sánh **quality-at-equal-updates** và, nếu chi phí triển khai quan trọng, thêm **quality-at-equal-time**. Không thể giữ đồng thời hai điều kiện bằng nhau trong mọi thiết lập; cần báo cáo trung thực điều kiện đã chọn.

### 6.2. Early stopping là thành phần cần ablate cẩn thận

Khi bật early stopping, mô hình có thể dừng sớm hơn và dùng ít tài nguyên hơn. So sánh với cấu hình luôn chạy hết ngân sách nhưng lại **không được chọn checkpoint tốt nhất theo validation** là không công bằng nếu câu hỏi chính là chất lượng khái quát.

Để nghiên cứu early stopping, có thể dùng cùng số epoch tối đa, cùng lịch validation, rồi so:

1. Lấy mô hình **ở epoch cuối**.
2. Chọn **checkpoint validation tốt nhất** trong cùng ngân sách.
3. Dừng sớm theo **patience/min_delta** đã chọn, với khôi phục checkpoint theo quy tắc định trước.

Những cấu hình này tách tương đối rõ vai trò của **checkpoint selection**, **early termination** và **tiết kiệm tài nguyên**. Nếu dùng ReduceLROnPlateau, patience dừng sớm phải cho scheduler đủ cơ hội giảm LR và cải thiện; cần công bố quy tắc phối hợp.

## 7. Chia dữ liệu và kiểm soát data leakage

Các kỹ thuật điều chuẩn thường dùng augmentation, normalization và validation để ra quyết định, nên rất dễ gây **rò rỉ dữ liệu** nếu triển khai sai.

### 7.1. Chia tập trước khi tiền xử lý có học tham số

1. Xác định **đơn vị độc lập** khi triển khai: người, sản phẩm, phiên ghi, tài liệu, máy, thời điểm hay đồ thị.
2. Chia train/validation/test theo đúng đơn vị đó, trước khi tạo các biến thể tăng cường hoặc cửa sổ chồng lặp.
3. Fit các phép cần học thống kê (imputer, scaler, vocabulary, PCA, chuẩn hóa dựa trên phân phối dữ liệu) **chỉ trên train**.
4. Dùng chính tham số train để transform validation/test, không `fit_transform` lại hai tập này.
5. Chỉ thực hiện **training augmentation** trong tập train. Validation/test dùng phép xử lý cố định, trừ khi test-time augmentation là phương pháp chủ đích đã được định nghĩa trước.
6. Chọn regularizer, cường độ, checkpoint và ngưỡng theo validation; giữ test để đánh giá cuối.

**BatchNorm là trường hợp đặc biệt cần quan sát:** trong training, lớp dùng thống kê minibatch và có thể cập nhật running statistics; trong eval, lớp thường dùng các running statistics đã học từ **train**. Phải gọi `model.eval()` và dùng `torch.inference_mode()` hoặc `torch.no_grad()` khi đánh giá. `no_grad()` **không tự chuyển BatchNorm sang eval**.

### 7.2. Các loại split theo miền

| Miền | Ranh giới nên cân nhắc | Lỗi làm ablation không đáng tin |
| --- | --- | --- |
| **Ảnh** | Người/bệnh nhân, sản phẩm, camera, phiên chụp | Crop/augmentation của cùng ảnh gốc xuất hiện ở train và test |
| **Âm thanh** | Người nói, bản ghi gốc, thiết bị thu | Các đoạn cắt cùng bản thu ở nhiều tập |
| **Văn bản** | Tài liệu gốc, hội thoại, người dùng, thời điểm | Đoạn gần trùng xuất hiện trong train và validation |
| **Chuỗi thời gian** | Thời gian và chân trời dự báo, thiết bị/nhóm | Thống kê dùng dữ liệu tương lai, cửa sổ chồng lặp làm lộ mục tiêu |
| **Đồ thị** | Thời điểm cạnh, nút/đồ thị mới, giao thức transductive/inductive | Dùng nhãn/cạnh test hoặc cạnh tương lai để fit đặc trưng |

Nếu mô hình triển khai dự đoán **máy mới**, group split theo máy là hợp lý; nếu dự báo tương lai của **cùng máy đã biết**, temporal split theo thời điểm quan sát là quan trọng. Không có một kiểu split đúng cho mọi mục tiêu.

### 7.3. Validation dùng nhiều lần cũng có thể bị overfit

Validation được phép dùng để chọn siêu tham số và ablation, nhưng nếu thử hàng trăm cấu hình rồi chỉ công bố cấu hình có điểm validation cao nhất, kết quả validation có thể bị **winner's curse**. Với ngân sách thử nghiệm lớn, có thể dùng nested cross-validation (khi phù hợp), tập validation thứ hai, hoặc một tập holdout độc lập để kiểm tra lựa chọn.

**Tuyệt đối không dùng test để quyết định bỏ hay giữ regularizer** rồi tiếp tục báo test như một phép đo độc lập. Khi test đã tham gia lựa chọn, cần một tập test mới độc lập nếu muốn đánh giá khách quan.

## 8. Chạy nhiều seed và báo cáo độ bất định

### 8.1. Vì sao một seed không đủ?

Kết quả huấn luyện có thể thay đổi theo khởi tạo trọng số, thứ tự minibatch, augmentation, dropout masks và các toán tử không hoàn toàn quyết định. Một điểm số đơn lẻ không cho biết cải thiện nhỏ là **hiệu ứng ổn định** hay ngẫu nhiên.

Giả sử chạy ba seed và thu được bảng giả định sau (đơn vị **điểm macro-F1 theo %**, số liệu minh họa, **không phải thực nghiệm đã chạy**):

| Cấu hình | Seed 11 | Seed 22 | Seed 33 | Trung bình | Độ lệch chuẩn mẫu |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 77,8 | 78,0 | 78,2 | 78,0 | 0,2 |
| Chỉ dropout | 79,8 | 80,0 | 80,2 | 80,0 | 0,2 |
| Chỉ weight decay | 78,8 | 79,0 | 79,2 | 79,0 | 0,2 |
| Dropout + weight decay | 80,3 | 80,5 | 80,7 | 80,5 | 0,2 |

Với \(n\) lần lặp có giá trị \(m_1,\ldots,m_n\), trung bình:

\[
\boxed{\bar m=\frac{1}{n}\sum_{i=1}^n m_i.}
\]

Độ lệch chuẩn mẫu:

\[
\boxed{s=\sqrt{\frac{1}{n-1}
\sum_{i=1}^n(m_i-\bar m)^2},\qquad n\ge2.}
\]

Ví dụ baseline có \(\bar m=78{,}0\), \(s=0{,}2\). Bảng minh họa được dựng đối xứng để dễ tính, **không thể dùng để tuyên bố ý nghĩa thống kê** của bất kỳ kỹ thuật nào.

### 8.2. So sánh theo cặp seed

Nếu mỗi cấu hình chạy với **cùng tập seed và cùng split**, có thể tính chênh lệch **theo cặp**:

\[
d_i=m_i^{(A)}-m_i^{(B)},\qquad
\boxed{\bar d=\frac{1}{n}\sum_i d_i}.
\]

Ví dụ trong bảng trên, \(d_i\) của “dropout + weight decay” trừ baseline đều bằng \(2{,}5\) điểm theo cách **dựng số**, nên \(\bar d=+2{,}5\). Tính độ biến thiên của \(d_i\) thường hữu ích hơn việc chỉ nhìn hai độ lệch chuẩn riêng lẻ, nhưng **dùng cùng số seed không tự bảo đảm biến thiên bị triệt tiêu** vì các kỹ thuật có thể sử dụng ngẫu nhiên khác nhau trong huấn luyện.

Nếu số lần lặp đủ và các giả định thích hợp, có thể ước lượng **khoảng tin cậy** cho chênh lệch theo cặp hoặc dùng bootstrap ở đơn vị độc lập phù hợp. Với chỉ 3 seed, mọi ước lượng độ bất định thường rất thô; không nên dựa vào một khoảng tin cậy quá hẹp hoặc một p-value đơn lẻ để khẳng định tính phổ quát.

### 8.3. Đơn vị lặp phải phù hợp với kết luận

- Nếu muốn nói về **độ ổn định tối ưu hóa**, lặp nhiều seed trên **cùng split** là phù hợp.
- Nếu muốn khái quát sang **những cách lấy mẫu dữ liệu khác**, cần nhiều split độc lập hoặc cross-validation có cấu trúc thích hợp.
- Nếu dữ liệu có nhiều bản ghi cùng người/thiết bị, không xem mỗi frame, pixel hay hàng tương quan là một quan sát độc lập để tạo khoảng tin cậy.
- Nếu dùng test theo thời gian, các cửa sổ chồng lặp có tương quan; bootstrap mẫu độc lập tùy tiện có thể đánh giá thấp độ bất định.

Khi đánh giá hai mô hình trên **cùng tập test**, có thể làm paired analysis hoặc bootstrap theo **đơn vị độc lập** như người, sản phẩm hoặc phiên ghi; cần giải thích cách lấy mẫu và giới hạn của phép suy luận.

### 8.4. Ngăn thiên lệch khi chọn cấu hình tốt nhất

Hãy định nghĩa **trước** cách chọn:

\[
\text{winner}
=\underset{c\in\mathcal C}{\arg\max}\;
\overline{M_{\mathrm{validation}}(c)},
\]

với \(\mathcal C\) là các cấu hình đã định trước. Có thể thêm ràng buộc bộ nhớ, latency hoặc mức cải thiện tối thiểu có ý nghĩa thực tế. Một số metric có thể cần **tối thiểu hóa**, khi đó dùng \(\arg\min\).

Chỉ sau khi chọn cấu hình và quy tắc checkpoint bằng validation mới đánh giá trên **test độc lập**. Nếu một cấu hình thắng validation chỉ vài phần mười điểm nhưng chạy tốn gấp nhiều lần, quyết định cuối nên xét cả **mức cải thiện có ý nghĩa thực tế**, không chỉ so số thập phân.

## 9. Ví dụ PyTorch: ablation có kiểm soát trên dữ liệu giả lập

Ví dụ dưới đây xây **một bài toán phân loại số giả lập**, cố định dữ liệu và kiến trúc, rồi khảo sát bốn biến:

- `weight_decay` trong AdamW;
- `dropout` trong MLP;
- Gaussian noise augmentation trên **đặc trưng train đã chuẩn hóa**;
- `label_smoothing` trong cross-entropy.

Chương trình so sánh **baseline**, từng kỹ thuật riêng lẻ, **full config** và các cấu hình **loại một thành phần khỏi full**. Mỗi cấu hình chạy với ba seed; mô hình tốt nhất của mỗi run được chọn bằng **validation accuracy**, rồi chọn một cấu hình dựa trên **trung bình validation accuracy**. **Test chỉ được đo sau khi đã chọn cấu hình**.

> Đây là ví dụ **minh họa mã và thiết kế ablation**, không phải thí nghiệm có kết quả thực tế. Gaussian noise giữ nhãn của dữ liệu giả lập theo giả định thiết kế, nhưng không phải augmentation hợp lệ cho mọi bài toán thực tế.

### 9.1. Tạo dữ liệu và chia tập một lần

```python
import copy
import statistics
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

# Ví dụ chạy CPU để dễ lặp trên máy không có CUDA.
device = torch.device("cpu")
generator = torch.Generator().manual_seed(2026)

# 1200 mẫu độc lập giả lập, 12 biến, 3 lớp.
X = torch.randn(1200, 12, generator=generator)
projection = torch.tensor([
    [1.2,  0.0, -0.8],
    [-0.6, 1.3,  0.3],
    [0.5, -0.4,  1.0],
], dtype=torch.float32)
score = X[:, :3] @ projection
score += 0.30 * torch.randn(1200, 3, generator=generator)
y = score.argmax(dim=1).long()

# Một phép chia ngẫu nhiên hợp lệ cho dữ liệu độc lập giả lập.
indices = torch.randperm(len(X), generator=generator)
train_idx, val_idx, test_idx = (
    indices[:800], indices[800:1000], indices[1000:],
)
X_train_raw, y_train = X[train_idx], y[train_idx]
X_val_raw, y_val = X[val_idx], y[val_idx]
X_test_raw, y_test = X[test_idx], y[test_idx]

# Mọi thống kê tiền xử lý học CHỈ trên TRAIN.
mu = X_train_raw.mean(dim=0)
std = X_train_raw.std(dim=0, unbiased=False).clamp_min(1e-6)
X_train = (X_train_raw - mu) / std
X_val = (X_val_raw - mu) / std
X_test = (X_test_raw - mu) / std
```

Ở dữ liệu thật, cách chia phải dựa vào nhóm, thời gian hoặc ranh giới thích hợp. Chương trình cố tình dùng mô hình/biểu diễn nhỏ để tập trung vào cơ chế ablation, không ngụ ý một MLP 12 đặc trưng là lựa chọn tối ưu cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị.

### 9.2. Định nghĩa mô hình, optimizer và hàm huấn luyện

```python
def build_model(dropout_p: float) -> nn.Module:
    return nn.Sequential(
        nn.Linear(12, 64),
        nn.ReLU(),
        nn.Dropout(p=dropout_p),
        nn.Linear(64, 32),
        nn.ReLU(),
        nn.Linear(32, 3),
    ).to(device)


@torch.inference_mode()
def evaluate_accuracy(model, features, labels) -> float:
    model.eval()  # Tắt dropout khi đánh giá.
    logits = model(features.to(device))
    prediction = logits.argmax(dim=1)
    return float((prediction == labels.to(device)).float().mean().item())


def train_run(config: dict, seed: int, epochs: int = 12):
    # Cùng seed sẽ tạo cùng khởi tạo tham số ở những model cùng shape.
    torch.manual_seed(seed)
    model = build_model(config["dropout"])
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-3,
        weight_decay=config["weight_decay"],
    )

    # Seed riêng cho shuffle để thứ tự train nhất quán giữa
    # các cấu hình của cùng seed, không phụ thuộc dropout/noise.
    loader = DataLoader(
        TensorDataset(X_train, y_train),
        batch_size=64, shuffle=True,
        generator=torch.Generator().manual_seed(1000 + seed),
        num_workers=0,
    )

    best_val = -float("inf")
    best_state = None
    best_epoch = 0

    for epoch in range(epochs):
        model.train()
        for features, labels in loader:
            features, labels = features.to(device), labels.to(device)
            if config["noise_std"] > 0:
                features = features + (
                    config["noise_std"] * torch.randn_like(features)
                )
            logits = model(features)
            loss = F.cross_entropy(
                logits, labels,
                label_smoothing=config["label_smoothing"],
            )
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()

        val_acc = evaluate_accuracy(model, X_val, y_val)
        if val_acc > best_val:
            best_val = val_acc
            best_epoch = epoch + 1
            best_state = copy.deepcopy(model.state_dict())

    # Lưu checkpoint đã chọn theo validation, KHÔNG theo test.
    return {
        "val_accuracy": best_val,
        "best_epoch": best_epoch,
        "state_dict": best_state,
    }
```

Trong thí nghiệm này **số epoch tối đa, learning rate, kiến trúc, batch size và cách chọn checkpoint** đều cố định. AdamW dùng chung cho mọi cấu hình; chỉ tham số `weight_decay` thay đổi, không đổi sang optimizer khác. `Dropout(p=0)` vẫn giữ nguyên hình dạng và số tham số; `model.eval()` ngăn dropout tác động đến validation.

**Giới hạn của mã minh họa:** chưa dùng group/time split, chưa tuning công bằng từng regularizer, chưa kiểm tra dữ liệu ngoài phân phối và chưa đo thời gian/VRAM. Kết quả chạy một lần không thay thế nghiên cứu thực nghiệm đầy đủ. Không dùng accuracy nếu bài toán thật đòi hỏi metric khác.

### 9.3. Tạo cấu hình đơn lẻ và leave-one-out

```python
baseline = {
    "dropout": 0.0,
    "weight_decay": 0.0,
    "noise_std": 0.0,
    "label_smoothing": 0.0,
}
full = {
    "dropout": 0.20,
    "weight_decay": 0.01,
    "noise_std": 0.05,
    "label_smoothing": 0.05,
}

configs = {"baseline": baseline}
for name, value in full.items():
    configs[f"only_{name}"] = {**baseline, name: value}
configs["full"] = full
for name in full:
    configs[f"minus_{name}"] = {**full, name: baseline[name]}

seeds = [11, 22, 33]
results = {}
for name, config in configs.items():
    results[name] = [train_run(config, seed) for seed in seeds]
    values = [r["val_accuracy"] for r in results[name]]
    mean = statistics.mean(values)
    std = statistics.stdev(values)
    print(f"{name:23s}: validation = {mean:.4f} +/- {std:.4f}")
```

Bảng in ra giúp so cả *thêm một yếu tố* lẫn *loại một yếu tố*. Vì mô hình có thể gặp các tương tác phức tạp, kết quả `only_dropout` không bắt buộc dự đoán được kết quả `minus_dropout` từ full.

### 9.4. Chọn cấu hình bằng validation, test sau cùng

```python
# Chỉ sử dụng kết quả VALIDATION để chọn cấu hình.
winner = max(
    configs,
    key=lambda name: statistics.mean(
        r["val_accuracy"] for r in results[name]
    ),
)
print("Chosen via validation:", winner)

# Chỉ SAU khi đã chọn winner, đo TEST của các seed được định trước.
test_values = []
for record in results[winner]:
    model = build_model(configs[winner]["dropout"])
    model.load_state_dict(record["state_dict"])
    test_values.append(evaluate_accuracy(model, X_test, y_test))

print(
    "Held-out test accuracy (chosen configuration):",
    statistics.mean(test_values),
    "+/-",
    statistics.stdev(test_values),
)
```

**Không dùng các kết quả test vừa in để tiếp tục điều chỉnh** dropout, noise, smoothing, weight decay, LR hoặc cách chọn checkpoint. Trong bài báo thực nghiệm, cần lặp nhiều seed/split hơn nếu kết luận cần độ tin cậy cao, công bố chi tiết cách chọn cấu hình và tính chi phí.

### 9.5. Những lưu ý khi mở rộng ví dụ

- **Weight decay theo param groups:** nhiều thực nghiệm lớn loại bias/norm parameters khỏi weight decay. Nếu cần, áp dụng **cùng quy tắc nhóm tham số** cho tất cả cấu hình (kể cả khi hệ số bằng 0).
- **BatchNorm/LayerNorm:** thêm lớp này thay đổi graph và có thể số tham số; nên là một ablation riêng nếu muốn kiểm tra hiệu ứng normalization.
- **Early stopping:** đoạn mã chỉ **chọn checkpoint tốt nhất từ 12 epoch**, không dừng sớm. Để nghiên cứu early stopping, thêm biến `patience` và đo số optimizer steps thực.
- **Augmentation ngẫu nhiên:** `noise_std=0.05` là biến đổi giả định hợp lệ cho dữ liệu số tổng hợp, không thể áp dụng nguyên xi cho token ID hoặc nhãn rời rạc.
- **Loss/metric:** label smoothing dùng cho training cross-entropy; evaluation accuracy dùng argmax. Nếu nghiên cứu calibration, đánh giá thêm NLL, Brier score/ECE với quy tắc nhất quán.
- **Chỉ số và công bằng:** ví dụ dùng cùng LR cho mọi cấu hình để đo hiệu ứng ở **fixed-hyperparameter setting**; có thể làm thêm vòng **re-tuned setting** với ngân sách tuning bằng nhau.

## 10. Kiểm tra tương tác bằng bảng và đồ thị

### 10.1. Bảng kết quả có ý nghĩa hơn một cột “best accuracy”

Một bảng ablation có thể ghi:

| Config ID | Weight decay | Dropout | Augment | Label smoothing | Val metric (mean ± std) | Train steps | Time | Peak VRAM |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 | Tắt | Tắt | Tắt | Tắt | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| B1 | Bật | Tắt | Tắt | Tắt | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| B2 | Tắt | Bật | Tắt | Tắt | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| B3 | Bật | Bật | Tắt | Tắt | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| F | Bật | Bật | Bật | Bật | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| F−Dropout | Bật | Tắt | Bật | Bật | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

**Không tự điền số tưởng tượng** vào cột kết quả thực nghiệm. Ví dụ giả định trong mục 5 chỉ dùng để tập tính hiệu ứng và tương tác; bảng báo cáo thật phải lấy từ kết quả chạy.

### 10.2. Phân tích tương tác theo nhiều mức

Giả sử với \(p\in\{0,0{,}1,0{,}3\}\) và weight decay \(\lambda\in\{0,0{,}01\}\), ta có sáu cấu hình. Vẽ:

- Trục ngang: xác suất dropout \(p\).
- Trục dọc: validation metric, có thanh sai số qua nhiều seed.
- Hai đường: \(\lambda=0\) và \(\lambda=0{,}01\).

Nếu hai đường không song song, đây là dấu hiệu **hiệu ứng của dropout phụ thuộc vào weight decay** trong phạm vi thiết lập. Để kết luận chắc chắn cần xét độ bất định, số seed/split, chất lượng đo và các yếu tố đang được giữ cố định.

### 10.3. Lựa chọn biểu đồ

| Biểu đồ | Nên dùng để xem |
| --- | --- |
| Validation metric theo epoch/update | Mô hình hội tụ nhanh hay chậm, regularizer làm underfit hay ổn định |
| Train-eval loss và validation loss theo epoch | Gap khi **cùng chế độ đo** |
| Paired difference theo seed | Cải thiện có nhất quán giữa các lần chạy không |
| Interaction plot | Hai kỹ thuật có bổ trợ hay chồng lấn nhau |
| Accuracy–latency / quality–VRAM scatter | Đánh đổi chất lượng và chi phí thực |
| Reliability diagram và ECE | Tác động lên độ hiệu chuẩn của dự đoán |

Tùy bài toán, biểu đồ độ bền theo domain shift, mức nhiễu, nhóm thiết bị hoặc thời điểm có thể quan trọng hơn một đường accuracy tổng.

## 11. Tình huống thực tế theo năm miền dữ liệu

### 11.1. Ảnh: dropout, augmentation, mixup và weight decay

**Tình huống:** phân loại lỗi bề mặt sản phẩm từ ảnh camera. Một kiến trúc CNN/ViT dùng augmentation, label smoothing, weight decay và có thể dropout.

- **Đơn vị split:** sản phẩm hoặc lô/phiên chụp theo yêu cầu triển khai, không phải các crop cùng ảnh.
- **Biến nghiên cứu:** augmentation màu/sáng, \(p\) dropout, \(\lambda\) weight decay, \(\varepsilon\) smoothing.
- **Metric:** macro-F1/recall của lớp lỗi hiếm, accuracy, NLL, lỗi theo camera.
- **Tương tác đáng thử:** augmentation mạnh có thể làm dropout thêm trở nên dư thừa hoặc gây underfit; weight decay có thể tương tác với số mẫu gán nhãn.

Nếu dùng ViT tiền huấn luyện, việc freeze/unfreeze backbone, learning rate backbone/head và augmentation input resolution là **các biến khác** cần cố định. Không thể quy kết tác dụng của weight decay nếu đồng thời đổi kiến trúc hoặc trạng thái pretrained weights.

### 11.2. Âm thanh: SpecAugment, dropout và mức nhiễu

**Tình huống:** phân loại sự kiện âm thanh hoặc nhận dạng tiếng nói.

- **Đơn vị split:** người nói, bản thu hoặc môi trường, tùy mục tiêu triển khai.
- **Regularizers:** time/frequency masking trong SpecAugment, thêm nhiễu môi trường, dropout ở encoder.
- **Metric:** WER/CER cho ASR hoặc macro-F1/mAP cho phân loại; phân tích theo micro/người nói.
- **Ablation:** bật/tắt mỗi biến đổi, cường độ che mặt nạ, dropout và tương tác.

**Lưu ý về nhãn:** cắt hoặc masking quá mạnh có thể loại mất âm tiết/sự kiện cần phân loại. Một augmentation làm test metric kém đi có thể do **không bảo toàn thông tin nhãn**, chứ không phải vì regularization nói chung vô ích.

### 11.3. Văn bản: dropout, label smoothing và weight decay khi fine-tuning

**Tình huống:** phân loại chủ đề, cảm xúc hoặc intent từ văn bản với encoder Transformer tiền huấn luyện.

- **Đơn vị split:** tài liệu gốc/hội thoại/khách hàng; tránh câu gần trùng.
- **Biến:** dropout của head hoặc attention, AdamW weight decay, label smoothing.
- **Giữ cố định:** tokenizer, chiều dài tối đa, learning rate schedule, số bước update, phạm vi freeze.
- **Metric:** macro-F1, log loss, calibration và hiệu năng theo độ dài câu.

Không nên áp dụng trực tiếp “thêm nhiễu Gaussian” lên **token ID nguyên**. Nếu muốn augmentation văn bản, dùng phép biến đổi bảo toàn ngữ nghĩa có kiểm chứng hoặc nghiên cứu perturbation trong không gian embedding như một kỹ thuật riêng.

### 11.4. Chuỗi thời gian: early stopping, weight decay và augmentation theo thời gian

**Tình huống:** dự báo nhu cầu điện theo giờ từ dữ liệu nhiều thiết bị.

- **Split:** theo thời gian, có thể theo cả thiết bị nếu dự báo thiết bị mới; cẩn thận với cửa sổ chồng lặp.
- **Biến:** weight decay, dropout trong temporal encoder, early stopping, jitter/warping có điều kiện.
- **Metric:** MAE/RMSE/MASE theo chân trời dự báo, thiết bị, mùa và nhóm giờ.
- **Kiểm tra:** mọi thống kê chuẩn hóa từ train và dữ liệu lịch sử hợp lệ; augmentation không dùng tương lai hay phá vỡ hướng thời gian.

Nếu mô hình dùng recurrent dropout hoặc teacher forcing, cần giữ nguyên chế độ huấn luyện và xác định rõ biến nào đang được ablate. Early stopping có thể tác động lớn tới ngân sách; báo cả **best epoch**, **updates**, **wall time**.

### 11.5. Đồ thị: DropEdge, feature dropout và weight decay

**Tình huống:** phân loại nút hoặc dự đoán liên kết bằng Graph Neural Network (GNN).

- **Giao thức:** transductive hay inductive, edge/nodes nào được phép có mặt, mốc thời gian cạnh xuất hiện.
- **Biến:** feature dropout, edge dropout/DropEdge, weight decay, normalization của thông điệp.
- **Metric:** ROC-AUC/AP/Recall@k/F1 tùy nhãn và mức mất cân bằng.
- **Tương tác:** giảm cạnh có thể giúp chống overfitting hoặc làm mất thông tin thiết yếu ở đồ thị thưa; độ sâu GNN và sampling quyết định hiệu ứng.

Trong link prediction, “negative edge” thường là cạnh **chưa quan sát**, không đảm bảo là quan hệ thực sự âm. Phải cố định chiến lược lấy negative và tránh dùng cạnh tương lai để xây đồ thị train. Nếu thay DropEdge, đồng thời đổi bộ sampler lân cận hoặc giới hạn số cạnh, đó là **nhiều thay đổi** cần được tách.

## 12. Chẩn đoán khi ablation cho kết quả khó hiểu

| Hiện tượng | Khả năng giải thích | Cách kiểm tra |
| --- | --- | --- |
| Tắt dropout lại tốt hơn | Dropout quá mạnh, mô hình underfit, augmentation đã đủ | Quét \(p\), xem train-eval loss và val metric |
| Weight decay giúp seed này nhưng hại seed khác | Hiệu ứng nhỏ so với biến thiên, LR/optimizer tương tác | Paired seeds, tăng số lần lặp, quét \(\lambda\) |
| Full config thấp hơn từng regularizer | Tương tác âm, tổng regularization quá mạnh | Factorial theo vài mức, kiểm tra train/validation |
| Tắt BatchNorm làm huấn luyện phân kỳ | Normalization ảnh hưởng tối ưu, không chỉ regularization | Điều chỉnh LR có kiểm soát, đo activation/gradient |
| Label smoothing giảm accuracy nhưng tăng NLL | Đánh đổi giữa độ sắc nhãn và hiệu chuẩn/khái quát | So metric chính và NLL/calibration theo chuẩn cố định |
| Một augmentation tăng validation nhưng giảm test | Validation không đại diện, rò rỉ, nhãn không được bảo toàn | Kiểm tra split/nhóm, phân tích lỗi, khóa test cho thử nghiệm mới |
| Early stopping tốt hơn vì ít epoch | Chọn checkpoint và tiết kiệm ngân sách bị trộn | So checkpoint selection, training cuối, thời gian |
| Cùng cấu hình nhưng chạy lại khác rất nhiều | Seed, thứ tự batch, nondeterministic ops, data pipeline | Ghi seed, môi trường, training logs và sai số |
| Tên loss/optimizer giống nhau nhưng kết quả khác | Quy ước reduction, tham số bị decay, scheduler khác | Ghi state/hyperparams từng layer và optimizer group |

**Không vội giải thích bằng một nguyên nhân duy nhất.** Khi ablation thất bại, đầu tiên phải xác minh thí nghiệm thật sự chỉ thay biến định nghiên cứu, sau đó kiểm tra loss, gradient, dữ liệu, metric và độ biến thiên qua seed.

## 13. Cách báo cáo kết quả minh bạch

Một báo cáo ablation chất lượng nên có tối thiểu:

1. **Bài toán và protocol:** dữ liệu, định nghĩa target, cách chia train/validation/test, nhóm/thời gian, số mẫu.
2. **Kiến trúc:** encoder/head, phiên bản weights tiền huấn luyện, số tham số, dtype/precision.
3. **Baseline và full config:** kỹ thuật nào bật/tắt, vị trí, tham số \(p,\lambda,\varepsilon\), chính sách augmentation.
4. **Optimizer và lịch học:** AdamW/SGD, learning rates theo param group, batch, gradient accumulation, LR schedule, epochs/updates.
5. **Thiết kế ablation:** OFAT, leave-one-out, factorial; chế độ fixed-hyperparameter hay re-tuned; ngân sách tuning.
6. **Các phép đo:** primary validation metric, metric thứ cấp, tính toán và bộ nhớ; công thức metric nếu dễ nhầm.
7. **Tính lặp:** seed, số run, mean ± std hoặc khoảng bất định, cách tính paired differences, phạm vi kết luận.
8. **Test cuối:** kết quả trên tập độc lập chỉ sau khi chọn; không dùng test để đổi cấu hình.
9. **Phân tích lỗi:** nhóm mẫu khó, phân phối lệch, ngoại lai, trường hợp augmentation không giữ nhãn.
10. **Giới hạn:** các tương tác chưa thử, tập dữ liệu chưa bao phủ, ngân sách còn hạn chế.

Một câu kết luận được diễn đạt thận trọng:

> “Trên tập dữ liệu và split đã nêu, với cùng kiến trúc, optimizer và ngân sách cập nhật, bật dropout \(p=0{,}2\) cho mean validation macro-F1 cao hơn baseline ở các seed được kiểm tra. Kết quả này chưa tự chứng minh dropout hữu ích cho mọi cấu hình hoặc mọi miền dữ liệu.”

Điều nên tránh là viết “dropout luôn cải thiện mạng học sâu” khi mới thử một lần huấn luyện trên một dataset.

## 14. Bài tập và câu hỏi thực hành

Hãy giải trước khi xem phần đáp án. Mọi bảng số liệu trong phần bài tập chỉ là **số giả định để luyện tư duy thiết kế thí nghiệm**, không phải kết quả chạy thực tế.

### Bài 1 — Tính hiệu ứng đơn lẻ và tương tác

Một metric càng lớn càng tốt cho bốn cấu hình:

| A (dropout) | B (weight decay) | Metric |
| --- | --- | ---: |
| Tắt | Tắt | 78,0 |
| Bật | Tắt | 80,0 |
| Tắt | Bật | 79,0 |
| Bật | Bật | 80,5 |

Tính (a) hiệu ứng thêm dropout khi không có weight decay, (b) khi đã có weight decay, (c) hiệu ứng tương tác \(I_{AB}\). Tương tác âm có nghĩa tổ hợp A+B nhất thiết kém baseline không?

### Bài 2 — Tính mean và sample standard deviation

Ba lần chạy với cùng một cấu hình cho validation macro-F1 theo điểm phần trăm: \([77{,}8,\ 78{,}0,\ 78{,}2]\). Hãy tính trung bình và độ lệch chuẩn mẫu. Số seed bằng 3 có đủ kết luận cải thiện 0,1 điểm là ổn định không?

### Bài 3 — Phân biệt regularization với normalization

Một nhóm so “không BatchNorm” với “có BatchNorm”, rồi kết luận mọi khác biệt phải do regularization. Hãy nêu ít nhất ba yếu tố ngoài regularization có thể thay đổi; đề xuất cách báo cáo kết quả hợp lý.

### Bài 4 — Thiết kế leave-one-out

Một mô hình đầy đủ dùng dropout (D), weight decay (W), augmentation (A), label smoothing (S). Hãy lập danh sách cấu hình tối thiểu để thực hiện leave-one-out và giải thích câu hỏi nghiên cứu mà thiết kế đó **không trả lời đầy đủ**.

### Bài 5 — Chọn metric và chia dữ liệu

Bạn xây mạng phát hiện sự cố máy móc từ cửa sổ chuỗi thời gian. Các cửa sổ lân cận có thể chồng lặp và sự cố hiếm. Chia ngẫu nhiên cửa sổ rồi đo accuracy có hai rủi ro gì? Hãy đề xuất cách chia và metric chính thay thế.

### Bài 6 — Công bằng ngân sách tuning

Baseline chạy một learning rate duy nhất; cấu hình có dropout được thử 40 cặp \((\eta,p)\), lấy điểm validation tốt nhất. Có thể kết luận cải thiện do dropout không? Hãy đề xuất hai cách ablation trả lời được những câu hỏi khác nhau.

### Bài 7 — Label smoothing

Với \(K=4\), \(\varepsilon=0{,}1\), nhãn đúng là lớp thứ ba (chỉ số 2 nếu đếm từ 0). Hãy tính mục tiêu smoothed one-hot theo quy tắc mục 2.3. Việc bật smoothing có bảo đảm calibration tốt hơn không?

### Bài 8 — Early stopping

Mô hình có learning rate scheduler giảm LR khi validation chững lại, patience bằng 5. Early stopping đang đặt patience bằng 2. Nguy cơ là gì? Muốn ablate early stopping công bằng, bạn phải báo ít nhất những đại lượng nào?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Hiệu ứng dropout khi không có weight decay: \(80{,}0-78{,}0=+2{,}0\) điểm. Khi đã có weight decay: \(80{,}5-79{,}0=+1{,}5\) điểm. Tương tác \(I_{AB}=80{,}5-80{,}0-79{,}0+78{,}0=-0{,}5\) điểm. Dù tương tác âm, A+B vẫn có metric 80,5, **cao hơn baseline 78,0** trong ví dụ.

**Bài 2.** Trung bình:

\[
\bar m=(77{,}8+78{,}0+78{,}2)/3=78{,}0.
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{\frac{(-0{,}2)^2+0^2+(0{,}2)^2}{3-1}}
=\sqrt{0{,}04}=0{,}2.
\]

Ba seed quá ít để khẳng định một hiệu ứng rất nhỏ là ổn định trong nhiều thiết lập; cần xét paired differences, thêm số lần chạy/split và giới hạn kết luận.

**Bài 3.** BatchNorm có thể làm thay đổi phân phối activation, độ ổn định tối ưu, hiệu quả learning rate, train/eval behavior, sự phụ thuộc vào kích thước batch và số tham số affine/running buffers. Kết quả chỉ chứng minh **tác động của việc bật/tắt BatchNorm trong cấu hình đã thử**, không thể tách riêng đóng góp do regularization nếu không có thêm thí nghiệm.

**Bài 4.** Cần **Full (D+W+A+S)** và bốn cấu hình: **Full−D, Full−W, Full−A, Full−S**, tổng năm cấu hình (trước khi tính các seed). Thiết kế đo hiệu ứng bỏ từng thành phần **khi ba thành phần còn lại đang bật**, nhưng không cung cấp đầy đủ hiệu ứng đơn lẻ từ baseline hoặc mọi tương tác giữa các thành phần.

**Bài 5.** Chia ngẫu nhiên cửa sổ dễ làm train và test chia sẻ nhiều quan sát, dẫn đến leakage; accuracy có thể che giấu khả năng phát hiện lớp sự cố hiếm. Nên chia theo **thời gian** và, khi cần đánh giá máy mới, thêm **group split theo máy**; kiểm soát các cửa sổ ở ranh giới và dữ liệu tương lai. Chọn **PR-AUC, recall ở mức false positive rate phù hợp hoặc macro-F1** theo mục tiêu vận hành, báo thêm sai số theo thiết bị/mốc thời gian.

**Bài 6.** Không thể quy chênh lệch hoàn toàn cho dropout vì cấu hình đó được tuning nhiều hơn. (1) **Fixed-hyperparameter:** giữ cùng LR và ngân sách, chỉ bật/tắt dropout. (2) **Re-tuned:** cho cả hai phương án cùng không gian tuning hợp lý và cùng ngân sách tìm kiếm, chọn bằng validation. Hai phương án trả lời hai câu hỏi khác nhau.

**Bài 7.** Nhãn smoothed là \((0{,}025,\ 0{,}025,\ 0{,}925,\ 0{,}025)\). Label smoothing không bảo đảm calibration tốt hơn; phải đo NLL, Brier score, ECE hoặc metric phù hợp trên validation/test độc lập với quy tắc nhất quán.

**Bài 8.** Early stopping patience 2 có thể **dừng trước** khi scheduler patience 5 giảm LR và giúp mô hình cải thiện; cần thiết kế thời gian chờ, cooldown và thứ tự cập nhật rõ ràng. Khi ablate, báo metric validation/test theo quy tắc, **best epoch, số optimizer updates, wall time, checkpoint được chọn**, và giữ cùng giới hạn ngân sách tối đa.

## 15. Checklist cuối cùng

Trước khi công bố một ablation study cho điều chuẩn, hãy tự xác nhận:

1. **Mục tiêu:** đã phát biểu giả thuyết, primary metric và mức cải thiện có ý nghĩa thực tế?
2. **Can thiệp:** mỗi so sánh đang bật/tắt chính xác thành phần nào; có thay đổi kiến trúc, optimizer hoặc LR vô tình không?
3. **Baseline:** đã có cấu hình không dùng những regularizer đang khảo sát và một full configuration rõ ràng?
4. **Tương tác:** OFAT có đủ cho câu hỏi hay cần leave-one-out/factorial để đo tương tác?
5. **Tuning:** fixed-hyperparameter hay re-tuned, ngân sách tìm kiếm có công bằng?
6. **Data leakage:** split theo đúng đơn vị độc lập, fit preprocessing từ train, chỉ augment train?
7. **Train/eval:** dropout, BatchNorm, loss và các chế độ đánh giá đã được dùng chính xác?
8. **Lặp và sai số:** số seed/split, mean ± std, paired differences và đơn vị độc lập có được báo cáo?
9. **Chi phí:** số steps, wall time, throughput, peak memory và độ trễ có được tính khi cần?
10. **Test:** chỉ đánh giá sau khi đã cố định cấu hình, không dùng test để loại/bổ sung kỹ thuật?
11. **Tái lập:** seed, phiên bản, tham số, checkpoint, dữ liệu và cấu hình tiền xử lý có được lưu?
12. **Diễn giải:** kết luận có giới hạn đúng trong dữ liệu, kiến trúc và ngân sách đã thử?

**Ghi nhớ:** Ablation study không chỉ là bảng “bật/tắt kỹ thuật”, mà là **thiết kế thí nghiệm có đối chứng**. Với regularization, cần tách hiệu ứng **riêng lẻ, có điều kiện và tương tác**, phân biệt **tối ưu hóa với khả năng khái quát**, và kiểm soát **độ biến thiên, ngân sách tuning, dữ liệu đánh giá cùng chi phí hệ thống**. Chỉ khi đó mới có thể kết luận một kỹ thuật điều chuẩn thực sự đóng góp gì cho bài toán học sâu đang triển khai.
