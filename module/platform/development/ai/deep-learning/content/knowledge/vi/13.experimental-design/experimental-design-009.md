# Thiết kế ablation một yếu tố và xem xét tương tác giữa các yếu tố

Một mô hình học sâu thường gồm nhiều thành phần: kiến trúc backbone, attention, residual connection, normalization, augmentation, loss function, optimizer và các quy tắc huấn luyện. Khi kết quả thay đổi, câu hỏi quan trọng không chỉ là **mô hình mới có tốt hơn không**, mà còn là **thành phần nào tạo ra cải thiện và các thành phần có hỗ trợ hoặc cản trở lẫn nhau không**.

**Ablation study** là cách kiểm tra vai trò của từng thành phần bằng cách loại bỏ hoặc thay đổi có kiểm soát một yếu tố trong mô hình. Thiết kế **một yếu tố tại một thời điểm** giúp trả lời câu hỏi cục bộ dễ hiểu; nhưng khi các yếu tố tương tác, cần mở rộng sang thiết kế thực nghiệm có nhiều tổ hợp, chẳng hạn **factorial design**. Nếu chỉ thay từng yếu tố riêng rẽ, ta có thể bỏ lỡ trường hợp một thành phần chỉ có ích khi đi cùng một thành phần khác.

Bài học thuộc chương **Thiết kế thực nghiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này hướng dẫn cách thiết kế ablation, đo hiệu ứng chính, phát hiện tương tác và báo cáo kết luận có giới hạn rõ ràng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ablation một yếu tố**, **one-factor-at-a-time (OFAT)** và **factorial experiment**.
2. Xác định baseline đầy đủ, yếu tố cần kiểm tra, các mức của yếu tố và biến đáp ứng.
3. Tính chênh lệch hiệu ứng khi loại bỏ một thành phần khỏi mô hình.
4. Giải thích vì sao ablation một yếu tố không đủ để kết luận về tương tác giữa hai thành phần.
5. Thiết kế thí nghiệm \(2^2\) hoặc \(2^k\), tính main effect và interaction effect.
6. Kiểm soát seed, dữ liệu, tuning budget, ngân sách huấn luyện và độ bất định khi so sánh.
7. Chọn thiết kế phù hợp cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
8. Phân tích kết quả và viết báo cáo ablation tránh kết luận quá mức.

## 1. Vì sao cần ablation study?

Giả sử một mô hình phân loại ảnh có ba thay đổi so với baseline:

- Thêm attention để kết hợp thông tin không gian.
- Thêm residual scaling để điều chỉnh độ lớn nhánh residual.
- Dùng augmentation mạnh hơn để tăng đa dạng dữ liệu.

Mô hình đầy đủ có metric validation cao hơn baseline. Nhưng kết quả đó chưa cho biết:

- Attention có thật sự đóng góp hay chỉ augmentation tạo ra cải thiện?
- Residual scaling có ích độc lập hay chỉ hoạt động tốt khi có attention?
- Augmentation mạnh có giúp mô hình học attention tốt hơn không?
- Có thành phần nào không cần thiết hoặc làm giảm chất lượng?
- Mức tăng có đáng với chi phí tham số, FLOPs, latency và bộ nhớ không?

Ablation tạo ra các phiên bản có kiểm soát để trả lời từng câu hỏi. Một phép so sánh tốt cần xác định **đúng yếu tố thay đổi**, **những điều kiện được giữ cố định** và **phạm vi kết luận mà phép so sánh cho phép**.

### 1.1. Ablation khác gì so sánh baseline?

| Thiết kế | Câu hỏi chính | Ví dụ |
|---|---|---|
| So sánh baseline | Mô hình đề xuất có cạnh tranh với phương pháp tham chiếu không? | CNN mới so với ResNet chuẩn. |
| Ablation thành phần | Thành phần nào đóng góp vào mô hình đầy đủ? | Bỏ attention khỏi CNN mới. |
| OFAT | Thay một yếu tố trong khi giữ các yếu tố khác ở mức cố định thì kết quả đổi ra sao? | Thử ba learning rate, cố định optimizer và batch size. |
| Factorial design | Các yếu tố có hiệu ứng chính và tương tác như thế nào trên các tổ hợp mức? | Thử cả bốn tổ hợp attention bật/tắt và augmentation bật/tắt. |
| Ablation chi phí | Thành phần cải thiện chất lượng có đáng với chi phí không? | So mô hình có/không có nhánh phụ về F1, FLOPs và latency. |

**Ablation một yếu tố** thường là một dạng OFAT trong đó yếu tố được bỏ hoặc thay thành phần. Tuy nhiên, OFAT còn được dùng để tuning hyperparameter, trong khi ablation thường tập trung vào vai trò cấu trúc hoặc thành phần của phương pháp.

### 1.2. Ablation không phải xóa tùy tiện

Khi bỏ một thành phần, phải xác định rõ cách thay thế:

- Bỏ attention thì nhánh đó được xóa, thay bằng identity hay một phép trộn đơn giản?
- Bỏ residual scaling thì hệ số được đặt bằng 1 hay bỏ hẳn nhánh?
- Bỏ augmentation thì dùng ảnh gốc hay vẫn giữ preprocessing bắt buộc?
- Bỏ loss phụ thì tổng loss còn lại có được chuẩn hóa lại không?

Các lựa chọn này có thể tạo ra mô hình khác nhau. Hãy mô tả chính xác biến thể ablation, vì cụm từ “no attention” hoặc “no augmentation” đôi khi chưa đủ để tái lập.

## 2. Xác định baseline và yếu tố thí nghiệm

Trước khi chạy ablation, cần có một **baseline đầy đủ và đã được kiểm tra**. Đây là cấu hình mà ta sẽ thay đổi có chủ đích.

Một mô tả thực nghiệm nên bao gồm:

- Dataset version và split.
- Kiến trúc đầy đủ, các thành phần và vị trí của chúng.
- Loss, optimizer, scheduler và weight decay.
- Batch size hiệu dụng, số optimizer step, số epoch hoặc ngân sách compute.
- Seed và quy tắc chọn checkpoint.
- Metric chính, metric phụ và cách tính.
- Mã nguồn/config revision.

### 2.1. Yếu tố và mức (factor and level)

Một **yếu tố** là biến ta chủ động thay đổi. **Mức** là giá trị hoặc trạng thái được thử của yếu tố đó.

Ví dụ:

| Yếu tố | Mức thấp / trạng thái 0 | Mức cao / trạng thái 1 |
|---|---|---|
| Attention (A) | Tắt attention, dùng phép trộn thay thế đã định nghĩa | Bật attention |
| Augmentation (B) | Không dùng augmentation ngẫu nhiên bổ sung | Dùng augmentation đã định nghĩa |
| Residual scaling (C) | Hệ số residual cố định bằng 1 | Hệ số residual học được |
| DropPath (D) | \(p_{\max}=0\) | \(p_{\max}=0.1\) |
| Loss phụ (E) | Hệ số loss phụ bằng 0 | Hệ số loss phụ bằng giá trị đã định trước |

Với yếu tố có nhiều hơn hai mức, chẳng hạn learning rate \(10^{-4},10^{-3},10^{-2}\), cần chọn thiết kế có khả năng mô tả xu hướng hoặc phi tuyến; không nên ép mọi yếu tố thành “bật/tắt” nếu bản chất không phải vậy.

### 2.2. Biến đáp ứng (response)

Biến đáp ứng là kết quả đo sau mỗi run. Có thể gồm:

- Metric chính: macro-F1, accuracy, IoU, WER, MAE, recall@k hoặc metric phù hợp.
- Metric phụ: loss validation, per-class metric, calibration.
- Chi phí: số tham số, FLOPs, latency, throughput, bộ nhớ đỉnh.
- Độ ổn định: độ biến thiên giữa seed, tỷ lệ NaN/Inf, thời gian đạt ngưỡng.

Chọn **một metric chính** phù hợp giả thuyết để tránh sau khi thấy kết quả mới chọn metric thuận lợi. Các metric còn lại cung cấp bối cảnh và phân tích trade-off.

## 3. Ablation một yếu tố tại một thời điểm

Cách đơn giản nhất là lấy cấu hình đầy đủ làm mốc, sau đó lần lượt loại bỏ từng thành phần.

Giả sử mô hình đầy đủ gồm A, B và C:

| Run | A | B | C | Mục đích |
|---|---:|---:|---:|---|
| Full | 1 | 1 | 1 | Mốc mô hình đầy đủ |
| No-A | 0 | 1 | 1 | Kiểm tra A trong bối cảnh B và C đang bật |
| No-B | 1 | 0 | 1 | Kiểm tra B trong bối cảnh A và C đang bật |
| No-C | 1 | 1 | 0 | Kiểm tra C trong bối cảnh A và B đang bật |

Nếu metric chính là macro-F1, hiệu ứng của A trong bối cảnh B=C=1 có thể biểu diễn:

\[
\boxed{
\Delta_A^{(B=1,C=1)}
=Y(1,1,1)-Y(0,1,1).
}
\]

Tương tự:

\[
\Delta_B^{(A=1,C=1)}
=Y(1,1,1)-Y(1,0,1).
\]

Nếu \(\Delta_A>0\), việc bật A có liên hệ với metric tốt hơn **khi B và C đang ở mức 1**. Không được diễn giải ngay rằng A luôn có hiệu ứng dương ở mọi cấu hình.

### 3.1. Ví dụ ablation ba thành phần

Giả sử kết quả macro-F1 giả định:

| Run | Cấu hình | Macro-F1 |
|---|---|---:|
| Full | A+B+C | 0.86 |
| No-A | B+C | 0.82 |
| No-B | A+C | 0.84 |
| No-C | A+B | 0.85 |

Chênh lệch so với Full:

- A: \(0.86-0.82=0.04\), tức 4 điểm phần trăm.
- B: \(0.86-0.84=0.02\), tức 2 điểm phần trăm.
- C: \(0.86-0.85=0.01\), tức 1 điểm phần trăm.

Trong ví dụ, bỏ A gây giảm lớn nhất trong bối cảnh hai thành phần còn lại bật. Nhưng số liệu này **chưa đủ để nói A có hiệu ứng chính lớn nhất trên mọi tổ hợp**, vì chưa quan sát các cấu hình khác.

### 3.2. Ưu điểm của ablation một yếu tố

- Ít run hơn factorial khi số yếu tố lớn.
- Dễ giải thích cho người đọc và người triển khai.
- Hữu ích để kiểm tra nhanh một thành phần trong mô hình đầy đủ.
- Có thể xác định thành phần không cần thiết hoặc có dấu hiệu gây hại ở cấu hình hiện tại.
- Dễ liên kết với phân tích chi phí: bỏ thành phần làm metric giảm bao nhiêu và tiết kiệm bao nhiêu tài nguyên.

### 3.3. Giới hạn: chỉ đo hiệu ứng có điều kiện

Ablation một yếu tố trả lời câu hỏi: **“Nếu giữ mọi thứ khác ở cấu hình hiện tại và bỏ thành phần này, kết quả đổi bao nhiêu?”**

Nó không trả lời đầy đủ:

- A có ích khi B tắt không?
- B có chỉ hữu ích khi A bật không?
- A và B có bù trừ hoặc khuếch đại nhau không?
- Cấu hình tối ưu có phải bật tất cả thành phần không?

Để trả lời, cần chạy các tổ hợp khác nhau của A và B. Đây là lý do cần xem xét **tương tác giữa các yếu tố**.

## 4. OFAT và tương tác: vì sao thay từng yếu tố có thể bỏ sót?

OFAT thường giữ các yếu tố khác ở một mức tham chiếu và thay một yếu tố qua nhiều mức. Cách này có thể hữu ích để kiểm tra xu hướng cục bộ, nhưng nếu hiệu ứng của A phụ thuộc vào B, kết quả OFAT chỉ cho thấy hiệu ứng A tại đúng mức B đang được giữ cố định.

Ví dụ, một loss phụ có thể không cải thiện mô hình khi không có attention, nhưng lại giúp attention học biểu diễn tốt hơn. Nếu chỉ thử loss phụ trong cấu hình không attention, ta có thể kết luận sai rằng loss phụ không hữu ích.

### 4.1. Ví dụ trực giác với hai yếu tố

Giả sử:

- A: attention tắt/bật.
- B: augmentation tắt/bật.

Kết quả giả định:

| | B tắt | B bật |
|---|---:|---:|
| A tắt | 0.80 | 0.81 |
| A bật | 0.82 | 0.87 |

Khi B tắt, bật A tăng \(0.02\). Khi B bật, bật A tăng \(0.06\). Hiệu ứng A phụ thuộc vào mức của B.

Tương tự, khi A tắt, bật B tăng \(0.01\); khi A bật, bật B tăng \(0.05\). Hai yếu tố có vẻ **hỗ trợ nhau** trên thang đo macro-F1 trong ví dụ này.

Nếu chỉ so Full (A bật, B bật) với No-A (A tắt, B bật), ta thấy A tăng \(0.06\). Nhưng đó là hiệu ứng của A **khi B bật**, không phải hiệu ứng trung bình của A qua mọi điều kiện.

## 5. Thiết kế factorial \(2^2\): đo main effect và interaction

Với hai yếu tố A và B, mỗi yếu tố có hai mức 0 và 1, **full factorial \(2^2\)** gồm đủ bốn tổ hợp:

| Run | A | B | Ký hiệu kết quả |
|---|---:|---:|---|
| 1 | 0 | 0 | \(Y_{00}\) |
| 2 | 1 | 0 | \(Y_{10}\) |
| 3 | 0 | 1 | \(Y_{01}\) |
| 4 | 1 | 1 | \(Y_{11}\) |

Tất cả bốn cấu hình cần được huấn luyện và đánh giá theo protocol đã định. Khi có ngẫu nhiên huấn luyện, mỗi cấu hình nên được lặp qua nhiều seed.

### 5.1. Main effect của A

Hiệu ứng A khi B=0:

\[
\Delta_A\mid B=0=Y_{10}-Y_{00}.
\]

Hiệu ứng A khi B=1:

\[
\Delta_A\mid B=1=Y_{11}-Y_{01}.
\]

**Main effect trung bình** của A trong thiết kế cân bằng:

\[
\boxed{
E_A=
\frac{Y_{10}+Y_{11}}2
-\frac{Y_{00}+Y_{01}}2.
}
\]

Đây là trung bình hiệu ứng A qua hai mức của B. Main effect của B tương tự:

\[
\boxed{
E_B=
\frac{Y_{01}+Y_{11}}2
-\frac{Y_{00}+Y_{10}}2.
}
\]

### 5.2. Interaction effect giữa A và B

Tương tác được đo bằng **sự khác nhau giữa các hiệu ứng có điều kiện**:

\[
\boxed{
E_{AB}
=(Y_{11}-Y_{01})-(Y_{10}-Y_{00}).
}
\]

Có thể viết tương đương:

\[
E_{AB}=Y_{11}-Y_{10}-Y_{01}+Y_{00}.
\]

- Nếu \(E_{AB}>0\), hiệu ứng của A lớn hơn khi B bật so với khi B tắt trên thang đo đang dùng.
- Nếu \(E_{AB}<0\), hiệu ứng của A nhỏ hơn khi B bật.
- Nếu \(E_{AB}\approx0\), chưa thấy tương tác đáng kể theo thang đo đó.

Tương tác không tự nói nguyên nhân cơ chế. Nó cho biết **hiệu ứng kết hợp không bằng tổng các hiệu ứng riêng** theo cách định nghĩa response và mức yếu tố đã chọn.

### 5.3. Ví dụ tính tay đầy đủ

Dùng kết quả giả định ở mục 4.1:

\[
Y_{00}=0.80,\quad
Y_{10}=0.82,\quad
Y_{01}=0.81,\quad
Y_{11}=0.87.
\]

Main effect A:

\[
\begin{aligned}
E_A
&=\frac{0.82+0.87}{2}
-\frac{0.80+0.81}{2}\\
&=0.845-0.805
=\boxed{0.04}.
\end{aligned}
\]

Main effect B:

\[
\begin{aligned}
E_B
&=\frac{0.81+0.87}{2}
-\frac{0.80+0.82}{2}\\
&=0.84-0.81
=\boxed{0.03}.
\end{aligned}
\]

Interaction:

\[
\begin{aligned}
E_{AB}
&=(0.87-0.81)-(0.82-0.80)\\
&=0.06-0.02
=\boxed{0.04}.
\end{aligned}
\]

Diễn giải:

- Trung bình qua các mức B, bật A tăng 0.04 macro-F1.
- Trung bình qua các mức A, bật B tăng 0.03.
- Hiệu ứng A khi B bật là 0.06, lớn hơn 0.02 khi B tắt; chênh lệch hiệu ứng là 0.04.
- Kết quả gợi ý attention và augmentation có tương tác dương trên thang macro-F1 trong ví dụ giả định.

**Chú ý hệ số:** Trong mô hình hồi quy dùng biến mã hóa \(x_A,x_B\in\{-1,+1\}\), hệ số \(\beta_{AB}\) bằng \(E_{AB}/2\) theo định nghĩa interaction difference-in-differences ở trên. Đừng nhầm hệ số hồi quy với interaction effect.

## 6. Mô hình thống kê cho factorial design

Với hai yếu tố được mã hóa \(x_A,x_B\in\{-1,+1\}\), mô hình tuyến tính cơ bản là:

\[
\boxed{
Y=\beta_0+\beta_Ax_A+\beta_Bx_B+
\beta_{AB}x_Ax_B+\epsilon.
}
\]

Trong thiết kế cân bằng \(2^2\):

- \(\beta_0\): trung bình chung của bốn tổ hợp.
- \(2\beta_A\): main effect A.
- \(2\beta_B\): main effect B.
- \(2\beta_{AB}\): interaction effect theo công thức difference-in-differences.
- \(\epsilon\): biến thiên chưa được mô hình giải thích.

Nếu có nhiều seed, có thể mô tả thêm hiệu ứng seed như một block hoặc random effect:

\[
Y_{s,a,b}
=\beta_0+\beta_Ax_A+\beta_Bx_B+
\beta_{AB}x_Ax_B+u_s+\epsilon_{s,a,b}.
\]

Trong đó \(u_s\) biểu diễn khác biệt chung liên quan seed \(s\). Việc dùng mô hình hiệu ứng cố định hay ngẫu nhiên phụ thuộc thiết kế, số seed và mục tiêu suy luận; không nên chọn chỉ vì một công thức có sẵn.

### 6.1. Vì sao cần lặp lại mỗi tổ hợp?

Nếu chỉ chạy một lần cho mỗi ô factorial, ta có bốn số đo nhưng không có ước lượng trực tiếp về biến thiên huấn luyện trong từng tổ hợp. Một chênh lệch có thể do:

- Seed hoặc khởi tạo.
- Thứ tự minibatch và augmentation.
- Kernel không quyết định hoặc sai số số học.
- Tải phần cứng và môi trường chạy.
- Khác biệt dữ liệu do sampling.

Nên chạy nhiều seed cho **mỗi tổ hợp**, giữ split và protocol giống nhau. Khi có thể, ghép các run theo cùng seed giữa các cấu hình để giảm biến thiên chung; nhưng cần nhớ việc thay kiến trúc có thể làm luồng gọi số ngẫu nhiên khác nhau, nên “cùng seed” không đảm bảo mọi phép ngẫu nhiên bên trong hoàn toàn tương ứng.

### 6.2. Interaction phụ thuộc thang đo

Tương tác được tính trên thang đo của biến đáp ứng:

- Trên **accuracy** dạng tỷ lệ, interaction là difference-in-differences của accuracy.
- Trên **log loss**, interaction được tính trên log loss.
- Trên **log latency**, tương tác có ý nghĩa theo thang log, gần với so sánh tỷ lệ nhân.
- Trên các metric bị chặn như F1, mức thay đổi có thể phụ thuộc điểm xuất phát.

Do đó, cần xác định trước response chính và thang diễn giải. Một interaction gần 0 trên thang accuracy không chứng minh không có tương tác trên mọi thước đo khác.

### 6.3. Đọc hiệu ứng cùng độ bất định

Báo cáo nên có:

- Mean và SD qua seed cho mỗi tổ hợp.
- Main effect và interaction effect.
- CI cho các hiệu ứng khi thiết kế và số run cho phép.
- Biểu đồ tương tác (interaction plot) với trục x là mức A, các đường tương ứng mức B.
- Chênh lệch metric thực tế và chi phí đi kèm.

Không nên kết luận “không có tương tác” chỉ vì kiểm định không đạt ngưỡng p-value. Có thể dữ liệu chưa đủ sức phát hiện hiệu ứng nhỏ; hãy xem CI và mức tương tác có ý nghĩa thực tế hay không.

## 7. Mở rộng lên ba hoặc nhiều yếu tố

Với \(k\) yếu tố hai mức, full factorial có:

\[
\boxed{N_{\mathrm{runs}}=2^k}
\]

tổ hợp cấu hình **trước khi nhân số seed hoặc số lần lặp**.

| Số yếu tố \(k\) | Tổ hợp full factorial |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |
| 8 | 256 |

Nếu mỗi tổ hợp chạy 5 seed, thiết kế 6 yếu tố đã cần 320 run. Vì vậy cần cân nhắc thiết kế tuần tự hoặc sàng lọc yếu tố.

### 7.1. Hiệu ứng chính và tương tác bậc cao

Với ba yếu tố A, B, C, mô hình có thể gồm:

\[
\begin{aligned}
Y={}&\beta_0+\beta_Ax_A+\beta_Bx_B+\beta_Cx_C\\
&+\beta_{AB}x_Ax_B+\beta_{AC}x_Ax_C
+\beta_{BC}x_Bx_C\\
&+\beta_{ABC}x_Ax_Bx_C+\epsilon.
\end{aligned}
\]

- Hiệu ứng chính: A, B, C.
- Tương tác bậc hai: AB, AC, BC.
- Tương tác bậc ba: ABC.

Tương tác bậc cao có thể khó giải thích và cần nhiều dữ liệu. Không nên đưa mọi tương tác vào mô hình chỉ vì có thể tính; hãy chọn trước các tương tác có cơ sở kiến trúc hoặc giả thuyết khoa học.

### 7.2. Fractional factorial và screening

Khi có nhiều yếu tố, **fractional factorial design** chỉ chạy một phần các tổ hợp để giảm chi phí. Đổi lại, một số hiệu ứng có thể bị **alias/confounded** với nhau: dữ liệu không đủ phân biệt hiệu ứng A với một tương tác nào đó.

Một thiết kế screening có thể hữu ích để tìm yếu tố đáng quan tâm, sau đó thực hiện full factorial hoặc thiết kế tập trung cho nhóm yếu tố đã chọn. Khi báo cáo fractional factorial, phải nêu rõ:

- Những tổ hợp nào đã chạy.
- Cấu trúc alias hoặc hiệu ứng nào không thể tách biệt.
- Giả định rằng một số tương tác bậc cao nhỏ hoặc không quan trọng.
- Các bước follow-up để xác nhận yếu tố.

Không được trình bày kết quả screening như thể đã đo riêng mọi hiệu ứng và tương tác.

### 7.3. Yếu tố liên tục có nhiều mức

Với learning rate, weight decay, dropout rate hoặc số head, có thể thử ba mức hoặc thiết kế response surface. Nếu quan hệ phi tuyến, chỉ đo hai đầu mút có thể bỏ qua điểm tối ưu ở giữa.

Ví dụ learning rate \(10^{-4},10^{-3},10^{-2}\) nên được xem trên thang log; khoảng cách giữa các mức không đồng đều trên thang số học nhưng có ý nghĩa theo tỷ lệ. Khi dùng nhiều yếu tố liên tục, cần định nghĩa vùng tìm kiếm và thiết kế lấy mẫu rõ ràng.

## 8. Thiết kế ablation có kiểm soát trong học sâu

Ablation có những thách thức riêng vì thay thành phần có thể làm thay đổi số tham số, FLOPs, đường gradient hoặc cách tối ưu.

### 8.1. Giữ cố định điều kiện nào?

| Điều kiện | Cách kiểm soát |
|---|---|
| Dataset | Cùng dataset version, nhãn và chính sách lọc. |
| Split | Cùng train/validation/test split và quy tắc group/time. |
| Preprocessing | Cùng phiên bản chuẩn hóa, tokenizer, sample rate, image resize hoặc graph construction nếu không phải yếu tố nghiên cứu. |
| Initialization | Dùng cùng seed; khi shape tương thích, có thể khởi tạo chung phần tham số dùng chung. |
| Optimizer | Cùng loại và cấu hình nếu không phải yếu tố nghiên cứu; nếu thay optimizer thì thiết kế riêng. |
| Training budget | Cùng số mẫu/token, optimizer steps hoặc compute theo câu hỏi. |
| Checkpoint | Cùng metric validation, tần suất đánh giá và quy tắc chọn. |
| Metric | Cùng code, threshold, mask, aggregation và tập đánh giá. |
| Hardware | Ghi thiết bị, phần mềm, precision và điều kiện đo runtime. |

Nếu một yếu tố ablation làm thay đổi kích thước mô hình, không phải lúc nào cũng có thể giữ số tham số bằng nhau. Hãy báo số tham số/FLOPs và nếu cần, thêm comparator có compute gần tương đương để tách câu hỏi “thành phần có ích không?” khỏi câu hỏi “mô hình có hiệu quả compute hơn không?”.

### 8.2. Tuning hyperparameter có cần giống nhau?

Không nhất thiết mọi biến thể phải dùng cùng một learning rate nếu việc bỏ thành phần làm thay đổi scale gradient. Nhưng nếu tuning riêng, cần:

- Cùng không gian tìm kiếm hợp lý hoặc quy tắc lựa chọn tương đương.
- Cùng ngân sách trial/compute được công bố.
- Chỉ chọn trên validation.
- Báo số trial và chi phí.
- Không tuning một biến thể kỹ hơn nhiều rồi gọi chênh lệch là tác động riêng của thành phần.

Có thể chạy hai lớp thí nghiệm:

1. **Controlled ablation:** giữ hyperparameter cố định để xem tác động trực tiếp trong cấu hình hiện tại.
2. **Best-tuned comparison:** tuning mỗi biến thể trong ngân sách tương đương để so năng lực tốt nhất có thể đạt.

Hai câu hỏi này khác nhau; nên ghi rõ đang thực hiện loại nào.

### 8.3. Tách yếu tố mô hình và yếu tố huấn luyện

Một nghiên cứu có thể thay kiến trúc cùng lúc với augmentation, optimizer hoặc scheduler. Nếu kết quả tốt hơn, không thể quy nguyên nhân cho kiến trúc.

Có thể chia thí nghiệm thành từng giai đoạn:

- Giai đoạn A: ablation kiến trúc với recipe huấn luyện cố định.
- Giai đoạn B: kiểm tra tương tác giữa kiến trúc và augmentation/loss/optimizer.
- Giai đoạn C: tuning recipe cho cấu hình đã chọn.
- Giai đoạn D: đánh giá robustness và chi phí.

Cách chia này không bắt buộc, nhưng giúp giảm số tổ hợp và làm kết luận dễ kiểm chứng.

## 9. Ví dụ thực hành: attention và augmentation

Giả sử một mô hình phân loại ảnh có hai yếu tố:

- A — Attention: 0 = tắt, 1 = bật.
- B — Augmentation hình học: 0 = chỉ preprocessing chuẩn, 1 = thêm random crop/flip theo policy đã định.

Metric chính là macro-F1 trên cùng validation set. Mỗi cấu hình chạy 4 seed, với cùng split, batch size hiệu dụng, số optimizer steps và quy tắc chọn checkpoint.

### 9.1. Ma trận thí nghiệm

| Run | Attention A | Augmentation B | Số seed |
|---|---:|---:|---:|
| A0B0 | 0 | 0 | 4 |
| A1B0 | 1 | 0 | 4 |
| A0B1 | 0 | 1 | 4 |
| A1B1 | 1 | 1 | 4 |

Tổng cộng \(4\times4=16\) lần huấn luyện. Cần lưu metric từng seed, không chỉ lưu mean.

### 9.2. Dữ liệu minh họa

Giả sử mean macro-F1 qua 4 seed là:

| Cấu hình | Mean macro-F1 | SD qua seed |
|---|---:|---:|
| A0B0 | 0.800 | 0.010 |
| A1B0 | 0.820 | 0.012 |
| A0B1 | 0.810 | 0.011 |
| A1B1 | 0.870 | 0.009 |

Các số liệu này **hoàn toàn giả định** để minh họa phép tính, không phải kết quả chạy thật.

Từ mean:

\[
E_A=\frac{0.820+0.870}{2}
-\frac{0.800+0.810}{2}
=\boxed{0.040}.
\]

\[
E_B=\frac{0.810+0.870}{2}
-\frac{0.800+0.820}{2}
=\boxed{0.030}.
\]

\[
E_{AB}=(0.870-0.810)-(0.820-0.800)
=\boxed{0.040}.
\]

Có thể nói hiệu ứng attention lớn hơn khi augmentation bật trong bộ số liệu giả định. Tuy nhiên, để khẳng định bằng chứng thống kê, cần phân tích các run/seed, CI và độ biến thiên; bốn mean chưa cung cấp đầy đủ dữ liệu ghép cặp.

### 9.3. Phân tích thêm chi phí

Giả sử attention làm tăng 12% FLOPs và 8% latency, còn augmentation làm tăng thời gian đọc/tiền xử lý dữ liệu. Nên báo cả chất lượng lẫn chi phí để trả lời:

- Có cần bật attention nếu chỉ chạy với augmentation tắt?
- Augmentation có tạo phần lớn cải thiện khi không có attention không?
- Kết hợp hai yếu tố có tạo cải thiện đủ lớn để bù chi phí không?
- Có nhóm ảnh hoặc điều kiện chụp nào bị giảm metric?

Không được chỉ dựa vào interaction dương để kết luận hai thành phần phải luôn được bật; quyết định triển khai còn phụ thuộc chi phí và mục tiêu ứng dụng.

## 10. Phân tích thống kê và báo cáo độ bất định

### 10.1. Seed là đơn vị lặp của quá trình huấn luyện

Nếu mỗi seed tạo ra một run hoàn chỉnh, metric qua seed phản ánh biến thiên do quá trình huấn luyện. Với \(n\) run của một cấu hình:

\[
\bar y=\frac1n\sum_{i=1}^{n}y_i,
\]

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(y_i-\bar y)^2}.
\]

Báo cáo \(\bar y\pm s\) với chú thích \(s\) là độ lệch chuẩn giữa run. Không gọi đây là confidence interval.

### 10.2. Ghép cặp seed khi so sánh cấu hình

Nếu tất cả tổ hợp dùng cùng tập seed ID, có thể tính chênh lệch ghép cặp. Với hai cấu hình P và Q:

\[
d_i=y_i^{(P)}-y_i^{(Q)}.
\]

Từ \(d_i\), tính mean, SD và khoảng tin cậy của chênh lệch. Cách ghép cặp có ích khi seed tạo ra biến thiên chung giữa các cấu hình. Tuy nhiên, nếu cấu trúc mô hình khác nhau làm số lượng phép ngẫu nhiên thay đổi, cùng seed không có nghĩa mọi random draw được ghép một-một.

### 10.3. Kiểm tra interaction bằng mô hình

Với hai yếu tố và nhiều seed, có thể dùng mô hình:

\[
y_{s,a,b}=\beta_0+\beta_Ax_A+\beta_Bx_B+
\beta_{AB}x_Ax_B+u_s+\epsilon_{s,a,b}.
\]

Ước lượng \(\beta_{AB}\) cùng CI giúp đánh giá mức tương tác và độ bất định. Tùy thiết kế, có thể dùng ANOVA factorial, linear model hoặc mixed-effects model. Cần kiểm tra giả định phù hợp, cấu trúc phụ thuộc, phương sai và số run; không tự động áp ANOVA cho mọi metric hoặc mọi dữ liệu.

### 10.4. Multiple comparisons

Khi thử nhiều yếu tố, nhiều mức, nhiều metric và nhiều nhóm dữ liệu, xác suất phát hiện một khác biệt ngẫu nhiên tăng lên. Nên:

- Định trước metric chính và một số tương tác quan trọng.
- Ghi rõ phân tích nào là exploratory.
- Dùng hiệu chỉnh multiple comparisons khi thực hiện nhiều kiểm định xác nhận.
- Báo effect size và CI, không chỉ p-value.
- Thực hiện thí nghiệm xác nhận trên seed/dataset/split độc lập khi kết luận quan trọng.

### 10.5. Tách seed variability khỏi test sampling variability

SD qua seed và CI bootstrap trên test examples không cùng một nguồn bất định. Có thể báo cả hai nếu cần:

- Seed variability: mô hình huấn luyện có ổn định không?
- Test sampling variability: metric của checkpoint thay đổi thế nào nếu lấy mẫu test khác?
- Domain variability: kết quả có giữ được trên thiết bị, nhóm người dùng hoặc giai đoạn khác không?

Với dữ liệu có cấu trúc nhóm hoặc thời gian, bootstrap cần lấy mẫu theo đơn vị độc lập phù hợp; không mặc định mỗi hàng dữ liệu độc lập.

## 11. Chọn ablation và tương tác theo từng miền dữ liệu

### 11.1. Ảnh và video

| Câu hỏi | Yếu tố A | Yếu tố B | Tương tác có thể quan tâm |
|---|---|---|---|
| Attention có ích không? | Attention bật/tắt | Độ phân giải thấp/cao | Attention có cần độ phân giải cao để cải thiện? |
| Augmentation có hỗ trợ backbone? | Augmentation nhẹ/mạnh | CNN/Transformer | Kiến trúc nào tận dụng augmentation tốt hơn? |
| Residual scaling có ổn định mạng sâu? | Scaling bật/tắt | Độ sâu mạng | Scaling có lợi nhiều hơn ở mạng sâu? |
| Loss phân đoạn có cải thiện lớp hiếm? | BCE/CE/Dice hoặc tổ hợp | Class weighting | Loss nào tương thích với trọng số lớp? |

Cần kiểm soát split theo bệnh nhân/cảnh/thiết bị nếu mục tiêu tổng quát hóa; giữ resolution, preprocessing và cách tính IoU/Dice nhất quán.

### 11.2. Âm thanh

| Câu hỏi | Yếu tố A | Yếu tố B | Tương tác |
|---|---|---|---|
| Spectrogram có cần augmentation? | Time/frequency masking | CNN/Transformer | Augmentation nào phù hợp kiến trúc? |
| Encoder pretrained có giúp? | Frozen/fine-tuned | Ít/nhiều dữ liệu | Fine-tuning có chỉ có ích khi đủ dữ liệu? |
| Loss CTC có cần language model? | Có/không language model | Môi trường sạch/nhiễu | Language model hỗ trợ mạnh hơn trong điều kiện nào? |

Giữ sample rate, channel, segmentation và transcript normalization; split theo người nói hoặc phiên ghi nếu cần đánh giá người nói mới. Metric như WER/CER phải có quy tắc chuẩn hóa văn bản nhất quán.

### 11.3. Văn bản và ngôn ngữ

| Câu hỏi | Yếu tố A | Yếu tố B | Tương tác |
|---|---|---|---|
| Tokenizer mới có ích? | Tokenizer cũ/mới | Ngôn ngữ phổ biến/ít tài nguyên | Tokenizer có lợi không đồng đều giữa ngôn ngữ? |
| Long context có cần thiết? | Context ngắn/dài | Tài liệu ngắn/dài | Context dài có ích chủ yếu với tài liệu dài? |
| Retrieval có cần reranker? | Reranker tắt/bật | BM25/dense retrieval | Reranker có tác dụng khác nhau theo retriever? |
| Loss phụ có hỗ trợ representation? | Loss phụ tắt/bật | Pretrained/frozen encoder | Loss phụ có lợi khi encoder được fine-tune? |

Kiểm soát trùng lặp tài liệu, nguồn dữ liệu, tokenizer version, độ dài context và metric như macro-F1, MRR, nDCG hoặc recall@k.

### 11.4. Chuỗi thời gian

| Câu hỏi | Yếu tố A | Yếu tố B | Tương tác |
|---|---|---|---|
| Covariates có ích? | Có/không covariates | Horizon ngắn/dài | Covariates có ích nhiều hơn ở horizon nào? |
| Seasonal component có cần? | Có/không seasonal block | Có/không mùa vụ rõ | Thành phần mùa vụ có lợi khi dữ liệu thật sự có chu kỳ? |
| Normalization nào phù hợp? | Global/local normalization | Stable/drifting regime | Chuẩn hóa nào bền hơn khi phân phối đổi? |

Dùng temporal split hoặc rolling-origin validation, không xáo trộn ngẫu nhiên. Tính metric theo horizon và bảo đảm covariates chỉ chứa thông tin có sẵn tại thời điểm dự báo.

### 11.5. Đồ thị

| Câu hỏi | Yếu tố A | Yếu tố B | Tương tác |
|---|---|---|---|
| Message passing có ích? | GNN/MLP | Đồ thị thưa/dày | GNN có lợi hơn khi cấu trúc cạnh giàu thông tin? |
| Attention cạnh có ích? | Attention bật/tắt | Homophily thấp/cao | Attention có hữu ích hơn khi hàng xóm đa dạng? |
| Temporal encoding có ích? | Có/không temporal encoding | Snapshot tĩnh/động | Encoding thời gian có lợi khi cạnh thay đổi? |
| Negative sampling ảnh hưởng link prediction? | Sampling uniform/hard | Đồ thị thưa/dày | Chiến lược sampling nào hợp với cấu trúc graph? |

Cần định nghĩa node/edge split, negative sampling và transductive/inductive setting. Nếu ablation thay cách tạo graph, cần xác nhận không vô tình đưa cạnh hoặc nhãn tương lai vào train.

## 12. Vẽ và đọc interaction plot

Interaction plot giúp nhận ra tương tác trực quan. Trục x là các mức của A; mỗi đường là một mức của B; trục y là metric.

- Các đường gần song song: hiệu ứng A tương đối giống nhau giữa các mức B.
- Các đường có độ dốc khác nhau: có dấu hiệu interaction.
- Các đường cắt nhau: có thể có tương tác đổi chiều (crossover interaction).
- Khoảng cách giữa các đường không đổi: tác động của B có thể gần như ổn định theo A.

Sơ đồ minh họa dữ liệu giả định ở mục 5.3:

~~~mermaid
xychart-beta
    title "Interaction minh họa: attention và augmentation"
    x-axis ["Attention tắt", "Attention bật"]
    y-axis "Macro-F1" 0.78 --> 0.89
    line [0.80, 0.82]
    line [0.81, 0.87]
~~~

Đường thứ nhất biểu diễn B tắt, đường thứ hai B bật. Hai đường không song song: hiệu ứng attention lớn hơn khi augmentation bật. Biểu đồ chỉ là cách nhìn trực quan; kết luận thống kê cần dữ liệu lặp và độ bất định.

Không phải mọi đường cắt nhau đều có ý nghĩa thống kê hoặc ý nghĩa ứng dụng. Cần kiểm tra CI, số run và mức thay đổi thực tế.

## 13. Quy trình thực hiện một ablation study

Có thể áp dụng quy trình sau cho một dự án học sâu:

1. **Viết giả thuyết:** nêu thành phần, tác động kỳ vọng, metric và điều kiện.
2. **Chốt baseline:** cấu hình đầy đủ, dữ liệu, split, preprocessing, loss, optimizer và checkpoint rule.
3. **Liệt kê yếu tố và mức:** ghi rõ thao tác bật/tắt/thay thế; xác định các tương tác có cơ sở.
4. **Chọn thiết kế:** one-factor ablation để đo hiệu ứng có điều kiện; factorial để đo tương tác; screening nếu quá nhiều yếu tố.
5. **Tính ngân sách:** số tổ hợp × số seed × số trial tuning; xác định giới hạn compute.
6. **Ngẫu nhiên hóa và block:** xáo trộn thứ tự chạy; ghi thiết bị, seed, ngày chạy; tránh để một cấu hình luôn chạy trên máy hoặc thời điểm thuận lợi.
7. **Chạy và lưu artifact:** config, log, checkpoint, metric từng seed, phiên bản dữ liệu và mã nguồn.
8. **Phân tích:** main effects, interactions, CI/SD, chi phí và lỗi theo nhóm.
9. **Xác nhận:** chạy lại các hiệu ứng quan trọng trên seed hoặc split độc lập khi cần.
10. **Báo cáo:** mô tả thiết kế, các tổ hợp đã chạy, yếu tố cố định, kết quả, giới hạn và kết luận có điều kiện.

### 13.1. Bảng kiểm trước khi chạy

| Câu hỏi | Đạt khi |
|---|---|
| Cấu hình baseline có được mô tả đầy đủ? | Có config, code revision và dataset version. |
| Mỗi yếu tố có mức rõ ràng? | Bật/tắt hoặc giá trị cụ thể, không dùng mô tả mơ hồ. |
| Biến đáp ứng chính đã định trước? | Metric, chiều tốt hơn và cách tính rõ ràng. |
| Comparator thay đúng một yếu tố? | Các khác biệt ngoài yếu tố nghiên cứu đã được ghi. |
| Có xét tương tác quan trọng? | Có factorial hoặc nêu giới hạn OFAT. |
| Ngân sách có cân bằng? | Số run, seed, tuning và compute được công bố. |
| Checkpoint selection có thống nhất? | Cùng metric validation và quy tắc chọn. |
| Có đủ dữ liệu để ước lượng bất định? | Có lặp hoặc giải thích giới hạn khi không thể lặp. |
| Có kiểm soát leakage? | Split và preprocessing phù hợp mục tiêu. |
| Có ghi chi phí? | Params/FLOPs/latency/memory nếu liên quan. |

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ chạy Full và từng No-A, No-B | Không đo được tương tác A×B | Chạy đủ bốn tổ hợp nếu cần ước lượng interaction. |
| Diễn giải ablation có điều kiện thành hiệu ứng phổ quát | Kết luận vượt quá dữ liệu | Ghi rõ các yếu tố còn lại đang ở mức nào. |
| Bỏ nhiều thành phần cùng lúc | Không biết thành phần nào gây thay đổi | Tách yếu tố hoặc thiết kế factorial. |
| Bỏ một thành phần làm thay đổi shape nhưng không xử lý shortcut | Comparator lỗi hoặc không cùng chức năng | Định nghĩa phép thay thế tương thích và mô tả rõ. |
| Không kiểm soát tham số/FLOPs | Cải thiện có thể do tăng capacity | Báo chi phí và thêm comparator compute-matched khi cần. |
| Tuning riêng một cấu hình nhiều hơn hẳn | So sánh thiên lệch do tuning budget | Cân bằng ngân sách và công bố search space. |
| Chạy một seed rồi kết luận | Không biết kết quả có ổn định | Lặp seed và báo SD/CI phù hợp. |
| Nhầm SD với CI | Diễn giải sai độ bất định | Nêu rõ đơn vị ước lượng và phương pháp tính. |
| Không tính mẫu số hoặc reduction nhất quán | Metric giữa các cấu hình không cùng nghĩa | Dùng cùng code đánh giá, mask và aggregation. |
| Thay đổi split hoặc preprocessing | Khác biệt có thể đến từ dữ liệu | Cố định version, split và pipeline. |
| Chọn metric sau khi thấy kết quả | Tăng nguy cơ chọn kết quả thuận lợi | Định trước metric chính; đánh dấu exploratory analyses. |
| Dùng test để chọn cấu hình | Test bị rò rỉ vào quá trình lựa chọn | Chọn trên validation, dùng test sau khi chốt. |
| Fractional factorial nhưng bỏ qua aliasing | Gán nhầm hiệu ứng cho yếu tố | Báo cấu trúc alias và xác nhận bằng thí nghiệm bổ sung. |
| Tuyên bố không có tương tác vì p-value lớn | Có thể thiếu power hoặc CI rộng | Báo effect size, CI và giới hạn số run. |
| Chỉ báo metric mà không báo chi phí | Không biết trade-off triển khai | Ghi latency, throughput, memory và compute. |

## 15. Mẫu báo cáo ablation

Mẫu dưới đây có thể dùng để ghi một thí nghiệm. Các trường phải được điền bằng dữ liệu thực tế.

~~~text
Research question:
Hypothesis:
Dataset ID / version:
Split and leakage controls:
Model baseline:
Factors and levels:
Primary response:
Secondary responses:
Ablation variants:
Factorial combinations:
Fixed conditions:
Hyperparameter search space:
Tuning budget per configuration:
Training budget (steps / samples / tokens / time):
Seeds / repetitions:
Checkpoint selection rule:
Main effects:
Interaction effects:
Uncertainty method (SD / CI / bootstrap / model):
Parameter count / FLOPs:
Latency / throughput / peak memory:
Error analysis by subgroup:
Known limitations:
Conclusion and follow-up experiment:
~~~

Một đoạn kết luận tốt nên có dạng:

“Trong điều kiện dataset X, split Y, ngân sách Z, bật A làm macro-F1 thay đổi trung bình ... khi B tắt và ... khi B bật. Interaction difference-in-differences là ... với CI ... . Kết quả gợi ý A và B có tương tác trên thang macro-F1; cần xác nhận thêm trên ... .”

Cách viết này làm rõ **điều kiện** và **độ bất định**, tránh tuyên bố một thành phần luôn hữu ích.

## 16. Bài tập tự luyện

**Bài 1 — Ablation có điều kiện.** Một mô hình đầy đủ A+B+C đạt macro-F1 0.88. Khi bỏ A, B hoặc C, kết quả lần lượt là 0.83, 0.86 và 0.87. Tính mức giảm khi bỏ từng thành phần. Có thể kết luận A luôn là thành phần quan trọng nhất trong mọi cấu hình không?

**Bài 2 — Thiết kế \(2^2\).** Hai yếu tố A và B có kết quả:
\(Y_{00}=0.70,\ Y_{10}=0.74,\ Y_{01}=0.72,\ Y_{11}=0.80\).
Tính main effect A, main effect B và interaction effect. Diễn giải bằng lời.

**Bài 3 — Nhận diện OFAT.** Một nhóm cố định augmentation ở mức bật, rồi thử attention tắt/bật. Nhóm kết luận attention tăng 5 điểm phần trăm. Kết luận này mô tả hiệu ứng nào? Cần thêm cấu hình nào để biết hiệu ứng attention khi augmentation tắt?

**Bài 4 — Số run.** Có 5 yếu tố hai mức trong full factorial. Cần bao nhiêu tổ hợp? Nếu mỗi tổ hợp chạy 4 seed và 2 lần tuning trial độc lập, tổng số run huấn luyện là bao nhiêu nếu mỗi trial tương ứng một cấu hình được chạy cho cả 4 seed?

**Bài 5 — Tương tác đổi chiều.** Khi B tắt, bật A làm metric tăng 0.03; khi B bật, bật A làm metric giảm 0.02. Tính interaction effect theo định nghĩa “hiệu ứng A khi B bật trừ hiệu ứng A khi B tắt”. Dấu âm nói lên điều gì?

**Bài 6 — Ngân sách tuning.** Full model được tuning 50 trial, còn mỗi ablation chỉ chạy default một lần. Vì sao kết quả không tách được tác động của thành phần khỏi tác động tuning? Đề xuất hai kiểu thí nghiệm để trả lời câu hỏi trực tiếp và câu hỏi best-tuned.

**Bài 7 — Phân tích seed.** Bốn seed cho cấu hình A và B lần lượt có metric:
- A: 0.80, 0.82, 0.81, 0.79.
- B: 0.78, 0.81, 0.80, 0.78.
Tính chênh lệch ghép cặp A–B theo từng seed và mean chênh lệch. Vì sao không nên chỉ so hai giá trị mean mà bỏ các cặp?

**Bài 8 — Chọn thiết kế theo miền.** Với (a) dự báo chuỗi có mùa vụ, (b) phân loại văn bản nhiều ngôn ngữ, (c) GNN cho node classification, hãy đề xuất một cặp yếu tố có khả năng tương tác và cách kiểm soát dữ liệu/split cho từng trường hợp.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Mức giảm: bỏ A là \(0.88-0.83=0.05\); bỏ B là \(0.02\); bỏ C là \(0.01\). Chỉ có thể nói A có đóng góp lớn nhất **trong bối cảnh B và C đang bật** theo kết quả đó. Chưa biết hiệu ứng A khi B/C tắt.
2. \(E_A=(0.74+0.80)/2-(0.70+0.72)/2=0.77-0.71=0.06\). \(E_B=(0.72+0.80)/2-(0.70+0.74)/2=0.76-0.72=0.04\). Interaction \(=(0.80-0.72)-(0.74-0.70)=0.08-0.04=0.04\). Hiệu ứng A tăng từ 0.04 khi B tắt lên 0.08 khi B bật.
3. Đây là hiệu ứng attention **có điều kiện khi augmentation bật**. Cần thêm cấu hình A=0/B=0 và A=1/B=0 để tính hiệu ứng A khi augmentation tắt; đủ bốn tổ hợp để ước lượng interaction.
4. Full factorial \(2^5=32\) tổ hợp. Mỗi tổ hợp có 2 trial tuning, mỗi trial chạy 4 seed: \(32\times2\times4=\boxed{256}\) lần huấn luyện.
5. Interaction \(=-0.02-0.03=\boxed{-0.05}\). Hiệu ứng A kém hơn 0.05 khi B bật so với khi B tắt; có thể B làm giảm hoặc đảo chiều tác dụng của A.
6. Full model có cơ hội chọn cấu hình tốt hơn nên chênh lệch trộn lẫn tác động thành phần và mức tuning. Controlled ablation: giữ recipe cố định để đo tác động trực tiếp; best-tuned comparison: tuning từng biến thể với cùng search space/budget trên validation rồi so.
7. Chênh lệch từng seed: \(0.02,0.01,0.01,0.01\); mean \(=0.0125\). Ghép cặp giữ thông tin về biến thiên chung của seed; chỉ so hai mean bỏ qua độ phân tán của các chênh lệch.
8. (a) Seasonal block bật/tắt × horizon ngắn/dài; dùng rolling-origin split và chỉ feature có sẵn tại thời điểm dự báo. (b) Tokenizer × ngôn ngữ phổ biến/ít tài nguyên hoặc augmentation × ngôn ngữ; split theo tài liệu/nguồn, tránh tài liệu trùng. (c) Attention cạnh × homophily thấp/cao hoặc message passing × graph density; xác định inductive/transductive, node/edge split và không dùng cạnh/nhãn tương lai ngoài thiết lập.

</details>

## Ghi nhớ khi áp dụng

- **Ablation một yếu tố** đo tác động có điều kiện của thành phần khi các yếu tố khác giữ nguyên ở mức đã chọn.
- **OFAT không đo đầy đủ tương tác**; muốn đánh giá hai yếu tố A và B, cần đủ bốn tổ hợp trong full factorial \(2^2\).
- **Main effect** mô tả mức thay đổi trung bình qua các mức của yếu tố khác; **interaction effect** mô tả hiệu ứng của một yếu tố thay đổi ra sao theo yếu tố còn lại.
- **Nhiều seed và độ bất định** cần thiết để phân biệt tác động thật với biến thiên huấn luyện.
- **Tuning budget, split, preprocessing, metric, checkpoint rule và training budget** phải được kiểm soát hoặc công bố.
- Với nhiều yếu tố, **full factorial** tăng theo \(2^k\); screening/fractional factorial giảm số run nhưng có thể tạo aliasing và cần thí nghiệm xác nhận.
- Kết luận ablation phải nêu **mức yếu tố, bối cảnh, thang metric, chi phí và giới hạn**, không khái quát vượt quá những tổ hợp đã thực sự chạy.
