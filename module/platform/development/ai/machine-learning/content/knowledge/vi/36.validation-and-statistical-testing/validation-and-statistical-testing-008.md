# Nhận diện phụ thuộc giữa các fold khi diễn giải phép kiểm định

## 1. Vì sao các fold không phải lúc nào cũng là các quan sát độc lập?

Cross-validation thường chia dữ liệu thành nhiều fold, lần lượt dùng một fold để đánh giá và các fold còn lại để huấn luyện. Sau mỗi lượt, ta thu được một điểm số. Một cách làm phổ biến là tính trung bình, độ lệch chuẩn rồi dùng phép kiểm định t trên các điểm số giữa hai mô hình.

Vấn đề nằm ở giả định độc lập. Trong K-fold cross-validation, các tập test của các fold trong cùng một lần chia thường không trùng nhau, nhưng các tập train lại chồng lấp rất lớn. Mô hình ở fold thứ nhất và mô hình ở fold thứ hai được huấn luyện trên phần lớn cùng một dữ liệu. Vì vậy, hai điểm số không thể mặc nhiên được xem là hai quan sát độc lập.

Nếu coi các fold là độc lập rồi dùng sai số chuẩn \(s/\sqrt{K}\), độ bất định của chênh lệch có thể bị đánh giá thấp. Khi đó trị thống kê t dễ lớn hơn thực tế và p-value có thể nhỏ giả tạo, làm tăng nguy cơ kết luận có khác biệt trong khi bằng chứng chưa đủ.

Trong mô-đun **AI_MACHINE_LEARNING**, việc nhận diện phụ thuộc giữa các fold là bước quan trọng khi đánh giá và so sánh mô hình. Mục tiêu của bài học là hiểu đơn vị quan sát thực sự, nhận biết nguồn phụ thuộc do cách chia dữ liệu, chọn phép kiểm định phù hợp và trình bày kết luận trong giới hạn của thiết kế thí nghiệm.

Sau bài học, bạn có thể:

- Giải thích vì sao điểm số từ các fold có thể phụ thuộc dù tập test trong một lượt K-fold không giao nhau.
- Phân biệt biến thiên giữa fold với biến thiên giữa các lần huấn luyện độc lập.
- Nhận biết vì sao paired t-test thông thường trên K điểm fold có thể không hợp lệ.
- Chọn cách so sánh phù hợp cho một tập test độc lập hoặc cho cross-validation.
- Mô tả corrected resampled t-test và giới hạn của nó.
- Nhận biết thiết kế 5x2 cross-validation và khi nào có thể cân nhắc.
- Tránh xem nhiều fold hoặc nhiều lần lặp trên cùng dữ liệu là nhiều bộ dữ liệu độc lập.
- Báo cáo kích thước hiệu ứng, khoảng tin cậy, p-value và giới hạn một cách thận trọng.

## 2. Đơn vị quan sát và giả định độc lập

### 2.1. Đơn vị quan sát là gì?

Đơn vị quan sát là đối tượng độc lập mà từ đó dữ liệu được lấy mẫu hoặc trên đó kết luận thống kê được đưa ra. Đơn vị này có thể là một khách hàng, bệnh nhân, thiết bị, cửa hàng, phiên giao dịch, ngày hoặc một bộ dữ liệu độc lập, tùy câu hỏi nghiên cứu.

Không nên xác định đơn vị quan sát chỉ bằng cách nhìn số hàng trong bảng dữ liệu. Nếu một khách hàng có 100 giao dịch, 100 hàng đó có thể chứa thông tin tương quan và không tương đương 100 khách hàng độc lập.

Khi so sánh mô hình, cần hỏi:

- Kết luận muốn khái quát tới mẫu mới, người dùng mới, giai đoạn thời gian mới hay bộ dữ liệu mới?
- Mỗi điểm số được tính từ những quan sát nào?
- Các điểm số dùng chung mẫu huấn luyện, mẫu đánh giá hay cả hai?
- Việc lấy mẫu hoặc chia fold có tạo ra các cặp, nhóm hoặc chuỗi phụ thuộc không?

### 2.2. Độc lập thống kê không có nghĩa là các con số khác nhau

Hai biến ngẫu nhiên độc lập nếu biết giá trị của biến này không cung cấp thông tin về phân phối của biến kia. Hai điểm số khác nhau không có nghĩa là độc lập. Ngược lại, hai tập test không giao nhau cũng chưa đủ để bảo đảm các điểm số cross-validation độc lập, bởi mô hình tạo ra các dự đoán đó được huấn luyện trên những tập dữ liệu chồng lấp.

Các phép kiểm định thường dựa trên giả định về cách sinh dữ liệu. Nếu đơn vị phân tích hoặc cấu trúc phụ thuộc được mô tả sai, công thức p-value và khoảng tin cậy có thể không còn hiệu lực.

## 3. Phụ thuộc xuất hiện như thế nào trong K-fold cross-validation?

Giả sử có \(N\) mẫu và dùng K-fold cross-validation. Mỗi lượt dùng khoảng \((K-1)N/K\) mẫu để huấn luyện và \(N/K\) mẫu để đánh giá.

Với hai fold khác nhau \(i\) và \(j\):

- Fold test \(i\) và fold test \(j\) thường không giao nhau trong cùng một lần chia.
- Tập train của fold \(i\) chứa fold test \(j\), còn tập train của fold \(j\) chứa fold test \(i\).
- Hai tập train cùng chứa phần lớn các fold còn lại.
- Các mô hình được huấn luyện trên những tập dữ liệu rất giống nhau.

Do đó, điểm số của hai fold có thể liên hệ thông qua dữ liệu huấn luyện chung, đặc tính khó dễ của từng fold và cấu trúc của toàn bộ tập dữ liệu.

### 3.1. Minh họa K-fold

Với 5 fold, mỗi mô hình được huấn luyện trên 4 fold và đánh giá trên fold còn lại:

| Lượt | Tập huấn luyện | Tập đánh giá |
| --- | --- | --- |
| 1 | F2, F3, F4, F5 | F1 |
| 2 | F1, F3, F4, F5 | F2 |
| 3 | F1, F2, F4, F5 | F3 |
| 4 | F1, F2, F3, F5 | F4 |
| 5 | F1, F2, F3, F4 | F5 |

Hai lượt bất kỳ dùng chung 3 trong 4 fold huấn luyện. Với dữ liệu lớn, tỷ lệ chồng lấp còn rất cao. Việc tập đánh giá đổi theo lượt không xóa bỏ phụ thuộc do tập huấn luyện chung.

### 3.2. Sơ đồ quan hệ dữ liệu

```mermaid
flowchart TD
    D[Toàn bộ dữ liệu] --> F[Chia thành K fold]
    F --> A[Lượt 1: train F2..FK, test F1]
    F --> B[Lượt 2: train F1,F3..FK, test F2]
    A --> SA[Điểm số fold 1]
    B --> SB[Điểm số fold 2]
    SA -. "Tập train chồng lấp" .- SB
```

### 3.3. Phụ thuộc giữa các fold khác với phụ thuộc giữa các mẫu

Có hai tầng cần phân biệt:

1. **Phụ thuộc giữa các mẫu:** nhiều bản ghi thuộc cùng người dùng, bệnh nhân, thiết bị hoặc chuỗi thời gian. Nếu chia ngẫu nhiên theo hàng, các mẫu liên quan có thể lọt vào cả train và test.
2. **Phụ thuộc giữa các điểm số fold:** ngay cả khi các mẫu ban đầu độc lập và được chia đúng, các mô hình ở các lượt K-fold vẫn dùng phần lớn cùng dữ liệu huấn luyện.

Group split hoặc time split xử lý cấu trúc phụ thuộc giữa các mẫu theo thiết kế. Chúng không tự động làm cho các điểm số fold trở thành độc lập.

## 4. Vì sao paired t-test thông thường có thể sai?

Giả sử hai mô hình A và B được đánh giá trên cùng K fold. Ta tính chênh lệch ở fold \(i\):

\[
d_i=s_{A,i}-s_{B,i}.
\]

Paired t-test thông thường tính trung bình chênh lệch:

\[
\bar d=\frac{1}{K}\sum_{i=1}^{K}d_i,
\]

độ lệch chuẩn mẫu:

\[
s_d=\sqrt{\frac{1}{K-1}\sum_{i=1}^{K}(d_i-\bar d)^2},
\]

và sai số chuẩn:

\[
SE_{naive}=\frac{s_d}{\sqrt K}.
\]

Thống kê kiểm định là:

\[
t=\frac{\bar d}{s_d/\sqrt K}.
\]

Công thức này dựa trên giả định các chênh lệch \(d_i\) là các quan sát độc lập (cùng những điều kiện phân phối phù hợp của t-test). Nhưng các chênh lệch lấy từ K-fold có thể phụ thuộc vì các tập train chồng lấp.

Hệ quả thường gặp là sai số chuẩn bị đánh giá thấp, khoảng tin cậy quá hẹp và p-value quá nhỏ. Vì vậy, không nên áp dụng paired t-test thông thường lên K điểm chênh lệch fold rồi diễn giải p-value như thể có K thí nghiệm độc lập.

### 4.1. Paired vẫn quan trọng

Ghép cặp A và B trên cùng fold là tốt vì loại bớt biến thiên do fold dễ hoặc khó. Tuy nhiên, ghép cặp không tự giải quyết phụ thuộc giữa các cặp fold.

Nói cách khác:

- **Paired** xử lý việc hai mô hình được đo trên cùng đơn vị đánh giá.
- **Independence** là giả định về quan hệ giữa các đơn vị chênh lệch khác nhau.

Một phép kiểm định có thể ghép cặp đúng nhưng vẫn sai nếu coi các cặp không độc lập.

### 4.2. Không dùng số fold làm số mẫu độc lập

Nếu dùng 10-fold CV một lần, ta có 10 điểm số fold, nhưng không có nghĩa đã thực hiện 10 thí nghiệm độc lập. Nếu lặp 10 lần 10-fold CV, ta có 100 điểm số, nhưng cũng không có nghĩa có 100 bộ dữ liệu độc lập. Các lần lặp tiếp tục tái sử dụng cùng tập dữ liệu gốc.

Tăng số lần lặp giúp quan sát độ nhạy với cách chia, nhưng không tự động tăng số đơn vị độc lập của quần thể theo tỷ lệ tương ứng.

## 5. Cần xác định câu hỏi kiểm định trước

Trước khi chọn phép kiểm định, hãy xác định điều muốn kết luận:

| Câu hỏi | Đơn vị bằng chứng phù hợp | Hướng phân tích có thể cân nhắc |
| --- | --- | --- |
| Hai mô hình khác nhau thế nào trên một tập test cố định? | Các mẫu test ghép cặp | McNemar cho accuracy phân loại; paired bootstrap cho metric tổng quát |
| Chênh lệch hiệu năng khi thay đổi tập train/test là bao nhiêu? | Các lần chia lại dữ liệu, có phụ thuộc | Corrected resampled test hoặc thiết kế CV chuyên biệt |
| Mô hình nào tốt hơn trên nhiều bộ dữ liệu độc lập? | Bộ dữ liệu là đơn vị so sánh | Wilcoxon signed-rank cho hai mô hình; Friedman và hậu kiểm cho nhiều mô hình |
| Mô hình có ổn định qua seed không? | Các lần chạy với seed khác nhau trong một quy trình xác định | Báo cáo phân phối/độ biến thiên; chỉ dùng kiểm định nếu thiết kế tạo được đơn vị độc lập phù hợp |
| Mô hình có tốt hơn trên giai đoạn tương lai không? | Các cửa sổ thời gian hoặc giai đoạn triển khai | Backtesting theo thời gian, phân tích theo block hoặc giai đoạn độc lập |

Không có một phép kiểm định duy nhất phù hợp với mọi kiểu so sánh. Đầu tiên xác định quần thể cần khái quát hóa và đơn vị lấy mẫu, sau đó mới chọn thống kê.

## 6. So sánh trên một tập test độc lập

Nếu có một tập test độc lập được giữ riêng sau khi lựa chọn mô hình, ta có thể so sánh dự đoán của hai mô hình trên cùng các mẫu test. Khi đó đơn vị ghép cặp thường là mẫu test, với giả định các mẫu test độc lập hoặc đã được xử lý theo đúng cấu trúc nhóm/thời gian.

### 6.1. McNemar cho accuracy của hai bộ phân loại

McNemar phù hợp khi so sánh tỷ lệ lỗi của hai bộ phân loại trên cùng các mẫu. Phép kiểm định tập trung vào những mẫu mà hai mô hình bất đồng về đúng/sai.

Gọi:

- \(b\): số mẫu A đúng, B sai.
- \(c\): số mẫu A sai, B đúng.

Các mẫu cả hai cùng đúng hoặc cùng sai không đóng góp vào thống kê bất đồng. Dạng có hiệu chỉnh liên tục thường được viết:

\[
\chi^2=\frac{(|b-c|-1)^2}{b+c}.
\]

Với số cặp bất đồng nhỏ, nên dùng kiểm định nhị thức chính xác thay cho xấp xỉ chi-bình phương. McNemar kiểm tra tính đối xứng của hai loại bất đồng; nó không trực tiếp so sánh mọi metric như AUC hoặc F1.

### 6.2. Paired bootstrap cho metric tổng quát

Đối với F1, MAE, RMSE hoặc metric không có phép kiểm định ghép cặp đơn giản, có thể dùng paired bootstrap trên các mẫu test:

1. Lấy mẫu lại các chỉ số test có hoàn lại.
2. Dùng cùng chỉ số cho nhãn thật và dự đoán của cả A và B.
3. Tính metric A, metric B và chênh lệch trên mẫu bootstrap.
4. Lặp nhiều lần và lấy phân vị của phân phối chênh lệch.

Nếu dữ liệu có nhóm, hãy lấy mẫu theo nhóm; nếu là chuỗi thời gian, cân nhắc block bootstrap hoặc thiết kế theo thời gian. Bootstrap từng hàng độc lập có thể đánh giá thấp độ bất định khi các hàng phụ thuộc.

### 6.3. Điều kiện quan trọng

Tập test phải độc lập với quá trình huấn luyện và lựa chọn mô hình. Nếu đã dùng test để chọn siêu tham số, ngưỡng hoặc kiến trúc, việc dùng lại test để kiểm định không còn là đánh giá cuối độc lập. Cần một tập đánh giá mới hoặc một thiết kế nested phù hợp.

## 7. Corrected resampled t-test

Một cách điều chỉnh thường được thảo luận cho so sánh hai thuật toán qua repeated random train/test splits là corrected resampled t-test của Nadeau và Bengio. Ý tưởng là hiệu chỉnh sai số chuẩn để phản ánh một phần phụ thuộc do các tập huấn luyện chồng lấp.

Giả sử có \(m\) lần chia, mỗi lần thu được chênh lệch điểm số \(d_i\). Tính trung bình \(\bar d\) và phương sai mẫu \(s_d^2\). Một dạng xấp xỉ của sai số chuẩn đã hiệu chỉnh là:

\[
SE_{corr}=\sqrt{\left(\frac{1}{m}+\frac{n_{test}}{n_{train}}\right)s_d^2}.
\]

Thống kê:

\[
t_{corr}=\frac{\bar d}{SE_{corr}},
\]

thường được so sánh với phân phối t có \(m-1\) bậc tự do trong cách áp dụng xấp xỉ này.

So với sai số chuẩn ngây thơ \(s_d/\sqrt m\), thành phần \(n_{test}/n_{train}\) làm sai số chuẩn lớn hơn, phản ánh rằng các lần chia không cung cấp đầy đủ lượng thông tin như \(m\) phép thử độc lập.

### 7.1. Ví dụ cách tính

Giả sử có 10 lần chia ngẫu nhiên, mỗi lần dùng 80% dữ liệu để train và 20% để test. Khi đó:

\[
m=10,\qquad \frac{n_{test}}{n_{train}}=\frac{0.2}{0.8}=0.25.
\]

Hệ số trong căn là:

\[
\frac{1}{10}+0.25=0.35.
\]

Sai số chuẩn hiệu chỉnh là \(\sqrt{0.35s_d^2}\), lớn hơn sai số chuẩn ngây thơ \(\sqrt{0.1s_d^2}\). Điều này minh họa cách hiệu chỉnh làm giảm mức tự tin nếu các phép chia tái sử dụng dữ liệu.

### 7.2. Giới hạn của corrected resampled t-test

Đây là một xấp xỉ dựa trên mô hình hóa cấu trúc tương quan, không phải công thức chính xác cho mọi dạng cross-validation. Cần nêu rõ:

- Cách tạo các lần chia và tỷ lệ train/test.
- Số lần lặp.
- Metric và cách tính chênh lệch.
- Giả định về đơn vị lấy mẫu.
- Phương pháp hiệu chỉnh và bậc tự do được dùng.

Không nên tự động áp dụng công thức này cho mọi loại splitter, đặc biệt khi dữ liệu có nhóm hoặc thời gian, các fold có kích thước khác nhau đáng kể, hoặc quy trình chia không tương ứng với thiết kế repeated random holdout. Khi dùng K-fold, tỷ lệ \(n_{test}/n_{train}\) có thể được thay bằng tỷ lệ thực tế của từng fold trong một cách xấp xỉ, nhưng cần mô tả rõ phương pháp và giới hạn.

## 8. 5x2 cross-validation

5x2 cross-validation là một thiết kế được đề xuất để so sánh hai thuật toán, thường gắn với kiểm định 5x2cv của Dietterich.

Thiết kế thực hiện 5 lần chia ngẫu nhiên thành hai phần gần bằng nhau. Trong mỗi lần lặp:

1. Huấn luyện trên phần A, đánh giá trên phần B.
2. Đảo vai trò: huấn luyện trên phần B, đánh giá trên phần A.

Mỗi lần lặp tạo hai chênh lệch ghép cặp giữa hai mô hình. Việc đảo vai trò làm thay đổi tập huấn luyện, giúp quan sát ảnh hưởng của cách chia dữ liệu. Các thống kê trong cùng cặp vẫn có quan hệ phụ thuộc và phép kiểm định 5x2 được thiết kế để tính đến cấu trúc này.

### 8.1. Khi nào cân nhắc?

- Cần so sánh hai thuật toán trên một bộ dữ liệu.
- Có đủ dữ liệu để thực hiện nhiều lần huấn luyện trên hai nửa.
- Muốn dùng một thiết kế được xây dựng riêng cho việc so sánh thuật toán thay vì coi mọi fold là độc lập.

### 8.2. Giới hạn

5x2cv có thể có phương sai lớn do mỗi mô hình chỉ được huấn luyện trên một nửa dữ liệu ở mỗi lượt. Kết quả có thể không phản ánh đúng quy trình triển khai nếu mô hình cuối được huấn luyện trên toàn bộ tập train. Nó cũng không giải quyết rò rỉ do nhóm hoặc thời gian nếu cách chia hai nửa không tôn trọng cấu trúc dữ liệu.

Không nên chọn 5x2cv chỉ vì nó tạo ra một p-value. Hãy cân nhắc mục tiêu khái quát hóa, kích thước dữ liệu, chi phí huấn luyện và cách dữ liệu được sinh ra.

## 9. Nhiều bộ dữ liệu độc lập: đơn vị so sánh là dataset

Khi nghiên cứu nhiều thuật toán trên nhiều bộ dữ liệu độc lập, có thể xem mỗi bộ dữ liệu là một đơn vị so sánh. Mỗi thuật toán được đánh giá theo cùng quy trình trên từng bộ dữ liệu, sau đó so sánh chênh lệch hoặc thứ hạng giữa các bộ.

Với hai thuật toán và nhiều bộ dữ liệu độc lập, Wilcoxon signed-rank có thể được cân nhắc trên các chênh lệch theo dataset nếu giả định của phép kiểm định phù hợp. Với nhiều hơn hai thuật toán, Friedman test thường được dùng trên thứ hạng theo dataset, sau đó cần kiểm định hậu nghiệm có điều chỉnh để xác định cặp khác biệt.

Điểm quan trọng là không thay số bộ dữ liệu độc lập bằng số fold. Mười fold của cùng một dataset không tương đương mười dataset độc lập. Nếu các dataset có chung nguồn, cùng đối tượng hoặc được tạo từ cùng một kho dữ liệu, chúng cũng có thể phụ thuộc và cần xem xét ở cấp cao hơn.

## 10. Nhiều phép kiểm định và nguy cơ dương tính giả

Nếu kiểm định rất nhiều cặp mô hình, metric hoặc nhóm dữ liệu, xác suất xuất hiện ít nhất một kết quả có p-value nhỏ do ngẫu nhiên sẽ tăng.

Ví dụ, nếu thực hiện 20 phép kiểm định độc lập ở mức \(\alpha=0.05\), xác suất có ít nhất một kết quả dương tính giả là:

\[
1-(1-0.05)^{20}\approx0.642.
\]

Trong thực tế các phép kiểm định có thể phụ thuộc, nhưng ví dụ cho thấy vấn đề của việc kiểm định nhiều lần.

Các cách xử lý gồm:

- **Holm correction:** kiểm soát family-wise error rate, thường ít bảo thủ hơn Bonferroni đơn giản.
- **Bonferroni:** dùng ngưỡng \(\alpha/m\) cho \(m\) phép kiểm định; đơn giản nhưng có thể bảo thủ.
- **Benjamini-Hochberg:** kiểm soát false discovery rate trong một số thiết kế phù hợp.
- **Định trước giả thuyết chính:** xác định metric chính và phép so sánh quan trọng trước khi xem kết quả.

Điều chỉnh đa kiểm định không sửa được việc chọn sai đơn vị quan sát hoặc bỏ qua phụ thuộc giữa fold. Trước hết phải dùng mô hình thống kê phù hợp, sau đó mới xử lý số lượng giả thuyết.

## 11. Báo cáo kết quả kiểm định một cách đầy đủ

Một báo cáo so sánh mô hình nên bao gồm:

1. Tên và phiên bản hai mô hình, baseline và quy trình tiền xử lý.
2. Dữ liệu đánh giá, số mẫu và đơn vị lấy mẫu.
3. Cách chia dữ liệu, số fold, số lần lặp và tỷ lệ train/test.
4. Metric chính, chiều tốt hơn và cách xử lý ngưỡng.
5. Điểm ước lượng của từng mô hình và chênh lệch ghép cặp.
6. Khoảng tin cậy của metric hoặc chênh lệch, kèm phương pháp tính.
7. Tên phép kiểm định, thống kê, bậc tự do nếu có, p-value và điều chỉnh đa kiểm định.
8. Giới hạn của giả định độc lập và phạm vi khái quát hóa.

Không chỉ báo cáo p-value. Một p-value nhỏ không cho biết mức cải thiện lớn hay có ý nghĩa thực tế. Một p-value lớn cũng không chứng minh hai mô hình tương đương.

### 11.1. Ví dụ cách diễn giải

> Trên 10 lần repeated 5-fold cross-validation, mô hình A có macro-F1 trung bình cao hơn mô hình B 0,018. Vì các điểm chênh lệch giữa fold không độc lập do tập huấn luyện chồng lấp, chúng tôi không dùng paired t-test thông thường trên 50 điểm fold. Phân tích độ bất định sử dụng [phương pháp đã chọn] với [giả định và đơn vị lấy mẫu]. Kết quả cho thấy [ước lượng và khoảng tin cậy]. Mức cải thiện cần được xem cùng chi phí suy luận và hiệu năng trên các nhóm dữ liệu.

Thay nội dung trong ngoặc bằng phương pháp và kết quả thực tế. Không ghi một phương pháp đã dùng nếu thí nghiệm chưa thực hiện nó.

## 12. Quy trình ra quyết định

Khi chuẩn bị kiểm định so sánh mô hình, thực hiện theo trình tự:

1. **Xác định mục tiêu khái quát hóa:** mẫu mới, người dùng mới, thời gian mới hay dataset mới.
2. **Xác định đơn vị lấy mẫu:** hàng dữ liệu, nhóm, block thời gian hoặc dataset.
3. **Kiểm tra cấu trúc phụ thuộc:** quan sát có chung đối tượng, nguồn, thời gian hoặc tập train không.
4. **Chọn thiết kế đánh giá:** independent test, K-fold, repeated CV, group/time split hoặc nhiều dataset.
5. **Khóa metric và baseline:** chọn trước khi mở kết quả đánh giá cuối.
6. **Tạo dự đoán ghép cặp khi phù hợp:** bảo đảm hai mô hình được đo trên cùng mẫu hoặc cùng split.
7. **Chọn phép phân tích:** McNemar/paired bootstrap cho test độc lập; phương pháp có hiệu chỉnh hoặc thiết kế chuyên biệt cho CV phụ thuộc.
8. **Đánh giá hiệu ứng:** tính chênh lệch metric và khoảng tin cậy, không chỉ p-value.
9. **Xử lý nhiều giả thuyết:** xác định kiểm định chính và điều chỉnh các kiểm định bổ sung.
10. **Báo cáo giới hạn:** nêu rõ giả định, cấu trúc phụ thuộc và phạm vi kết luận.

## 13. Ví dụ Python: tạo chênh lệch trên cùng các fold và hiệu chỉnh sai số chuẩn

Ví dụ sau dùng `RepeatedStratifiedKFold` để tạo các lần chia giống nhau cho hai mô hình. Mã lưu chênh lệch accuracy theo từng split rồi tính corrected resampled t-test ở dạng xấp xỉ. Đây là minh họa cho repeated random train/test splits có tỷ lệ gần cố định; không phải phép kiểm định phổ quát cho mọi thiết kế CV.

~~~python
import numpy as np
from scipy.stats import t as student_t
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.metrics import accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC


def corrected_resampled_t_test(differences, test_train_ratio):
    """Nadeau-Bengio corrected resampled t approximation.

    differences: score_A - score_B for each paired split.
    test_train_ratio: n_test / n_train for the resampling design.
    """
    differences = np.asarray(differences, dtype=float)
    m = len(differences)
    if m < 2:
        raise ValueError("Cần ít nhất hai lần chia")
    if test_train_ratio <= 0:
        raise ValueError("test_train_ratio phải dương")

    mean_difference = differences.mean()
    variance = differences.var(ddof=1)
    corrected_se = np.sqrt((1.0 / m + test_train_ratio) * variance)

    if corrected_se == 0:
        if mean_difference == 0:
            return mean_difference, 0.0, 1.0, (0.0, 0.0)
        raise ValueError("Sai số chuẩn bằng 0 nhưng chênh lệch trung bình khác 0")

    statistic = mean_difference / corrected_se
    df = m - 1
    p_value = 2.0 * student_t.sf(abs(statistic), df=df)
    critical = student_t.ppf(0.975, df=df)
    ci = (
        mean_difference - critical * corrected_se,
        mean_difference + critical * corrected_se,
    )
    return mean_difference, statistic, p_value, ci


# X, y là dữ liệu phân loại; phải bảo đảm các mẫu độc lập hoặc
# splitter được thay bằng thiết kế group/time phù hợp với dữ liệu.
cv = RepeatedStratifiedKFold(
    n_splits=5,
    n_repeats=3,
    random_state=42,
)
splits = list(cv.split(X, y))

def take_rows(data, indices):
    # Hỗ trợ cả pandas DataFrame/Series và mảng NumPy.
    return data.iloc[indices] if hasattr(data, "iloc") else data[indices]

model_a = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
model_b = make_pipeline(
    StandardScaler(),
    SVC(kernel="rbf", C=1.0, gamma="scale"),
)

differences = []
ratios = []

for train_index, test_index in splits:
    X_fold_train = take_rows(X, train_index)
    X_fold_test = take_rows(X, test_index)
    y_fold_train = take_rows(y, train_index)
    y_fold_test = take_rows(y, test_index)

    fitted_a = clone(model_a).fit(X_fold_train, y_fold_train)
    fitted_b = clone(model_b).fit(X_fold_train, y_fold_train)

    pred_a = fitted_a.predict(X_fold_test)
    pred_b = fitted_b.predict(X_fold_test)

    score_a = accuracy_score(y_fold_test, pred_a)
    score_b = accuracy_score(y_fold_test, pred_b)
    differences.append(score_a - score_b)
    ratios.append(len(test_index) / len(train_index))

mean_delta, t_stat, p_value, ci = corrected_resampled_t_test(
    differences=differences,
    test_train_ratio=float(np.mean(ratios)),
)

print(f"Mean paired accuracy difference (A - B): {mean_delta:.4f}")
print(f"Corrected t statistic: {t_stat:.3f}")
print(f"Approximate two-sided p-value: {p_value:.4f}")
print(f"Approximate 95% CI: [{ci[0]:.4f}, {ci[1]:.4f}]")
~~~

### 13.1. Cách đọc ví dụ

- Hai mô hình dùng đúng cùng các chỉ số train/test ở mỗi split.
- `differences` lưu accuracy của A trừ accuracy của B, vì vậy số dương nghiêng về A.
- `test_train_ratio` là tỷ lệ số mẫu test trên số mẫu train của một split.
- Hệ số hiệu chỉnh làm sai số chuẩn lớn hơn sai số chuẩn ngây thơ trong trường hợp tỷ lệ test/train dương.
- p-value và CI là kết quả của một xấp xỉ corrected resampled t-test; cần báo cáo thiết kế và không xem chúng là kết luận chính xác cho mọi kiểu CV.

Với dữ liệu có nhóm, không dùng `RepeatedStratifiedKFold` ngẫu nhiên theo hàng. Hãy tạo split theo nhóm và kiểm tra xem giả định của phương pháp hiệu chỉnh còn phù hợp không. Với dữ liệu thời gian, cần thiết kế các cửa sổ đánh giá theo thời gian và phương pháp suy luận tương ứng.

## 14. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xem K fold là K thí nghiệm độc lập | Sai số chuẩn có thể quá nhỏ, p-value quá lạc quan | Nhận diện tập train chồng lấp và dùng phương pháp phù hợp |
| Dùng paired t-test thông thường trên điểm K-fold | Bỏ qua phụ thuộc giữa chênh lệch fold | Chọn corrected test hoặc thiết kế so sánh khác |
| Nghĩ tập test fold không giao nhau nghĩa là độc lập | Bỏ qua phụ thuộc do tập huấn luyện chung | Phân tích cả train set và test set của từng lượt |
| Tăng số lần lặp rồi xem tất cả điểm là độc lập | Phóng đại số đơn vị bằng chứng | Báo cáo số lần lặp nhưng không giả định chúng độc lập |
| So sánh hai mô hình trên các split khác nhau | Chênh lệch bị lẫn với độ khó của split | Dùng cùng danh sách split khi so sánh ghép cặp |
| Dùng McNemar cho mọi metric | Phép kiểm định không khớp thống kê mục tiêu | Dùng McNemar cho bất đồng đúng/sai; dùng phương pháp phù hợp cho metric khác |
| Bootstrap từng hàng trong dữ liệu nhóm | Bỏ qua tương quan trong nhóm | Bootstrap theo nhóm hoặc cụm |
| Dùng CV ngẫu nhiên cho chuỗi thời gian | Rò rỉ thông tin tương lai | Chia theo thời gian và đánh giá theo cửa sổ |
| Xem p-value nhỏ là cải thiện quan trọng | Bỏ qua độ lớn hiệu ứng và chi phí | Báo cáo delta, CI và ngưỡng ý nghĩa thực tế |
| Xem p-value lớn là hai mô hình tương đương | Kết luận vượt quá bằng chứng | Dùng thiết kế equivalence/non-inferiority nếu cần |
| Kiểm định nhiều cặp mà không điều chỉnh | Tăng nguy cơ dương tính giả | Định trước giả thuyết chính và điều chỉnh đa kiểm định |

## 15. Bài tập tự luyện

### Bài 1 — Nhận diện phụ thuộc

Một nhóm dùng 10-fold cross-validation trên một tập dữ liệu gồm 10.000 mẫu độc lập. Nhóm thu được 10 accuracy và dùng paired t-test để so sánh hai mô hình.

1. Vì sao 10 accuracy không mặc nhiên là 10 quan sát độc lập?
2. Hai fold có tập test không giao nhau có còn phụ thuộc không? Giải thích.
3. Paired giúp kiểm soát yếu tố nào và chưa giải quyết yếu tố nào?
4. Vì sao không nên chỉ tăng số fold để có nhiều điểm số hơn?

### Bài 2 — Tính hệ số hiệu chỉnh

Một thiết kế repeated random train/test có 20 lần chia, mỗi lần dùng 75% dữ liệu để train và 25% để test.

1. Tính \(m\).
2. Tính tỷ lệ \(n_{test}/n_{train}\).
3. Tính hệ số trong căn của corrected resampled standard error.
4. So sánh với hệ số trong sai số chuẩn ngây thơ.

### Bài 3 — Chọn phép kiểm định

Bạn so sánh hai bộ phân loại trên một tập test độc lập gồm cùng các mẫu. Câu hỏi là tỷ lệ accuracy của hai bộ phân loại có khác nhau không.

1. Vì sao dữ liệu dự đoán là ghép cặp?
2. Những mẫu nào đóng góp vào thống kê McNemar?
3. Khi số cặp bất đồng nhỏ, nên cân nhắc cách tính nào?
4. McNemar có trực tiếp kiểm định chênh lệch ROC AUC không?

### Bài 4 — Nhiều bộ dữ liệu

Một nghiên cứu so sánh ba thuật toán trên 12 bộ dữ liệu độc lập. Mỗi thuật toán được đánh giá bằng cùng quy trình cross-validation trong từng bộ dữ liệu.

1. Đơn vị so sánh ở cấp nghiên cứu này là gì?
2. Vì sao không dùng 12 nhân số fold làm cỡ mẫu độc lập?
3. Có thể cân nhắc phép kiểm định tổng thể nào cho ba thuật toán?
4. Sau kiểm định tổng thể, cần lưu ý gì khi so sánh từng cặp?

### Bài 5 — Diễn giải kết quả

Mô hình A có accuracy cao hơn B trung bình 0,012 qua repeated CV. Một kiểm định đã hiệu chỉnh cho p-value 0,03 và CI của chênh lệch là [0,001; 0,023]. Chi phí suy luận của A cao gấp ba lần B.

1. Bằng chứng thống kê hỗ trợ kết luận nào?
2. Vì sao chưa thể kết luận A chắc chắn là lựa chọn tốt hơn để triển khai?
3. Những yếu tố thực tế nào cần được cân nhắc?
4. Cần ghi rõ thông tin gì về phép kiểm định trong báo cáo?

### Đáp án tự đối chiếu

**Bài 1:** Các mô hình ở những fold khác nhau dùng phần lớn cùng dữ liệu huấn luyện, nên điểm số có thể tương quan. Test fold không giao nhau không xóa phụ thuộc do train set chung. Paired giúp kiểm soát khác biệt độ khó của cùng fold giữa A và B, nhưng không làm các chênh lệch giữa fold độc lập. Tăng số fold không tạo thêm dữ liệu độc lập và có thể làm tập train chồng lấp mạnh hơn.

**Bài 2:** \(m=20\). Tỷ lệ test/train là \(0,25/0,75=1/3\). Hệ số hiệu chỉnh là \(1/20+1/3\approx0,3833\). Hệ số ngây thơ là \(1/20=0,05\). Phần hiệu chỉnh làm sai số chuẩn lớn hơn, phản ánh mức thông tin thấp hơn so với giả định độc lập.

**Bài 3:** Hai bộ phân loại dự đoán trên cùng mẫu nên kết quả đúng/sai của chúng được ghép theo mẫu. Chỉ các mẫu A đúng/B sai và A sai/B đúng đóng góp vào thống kê bất đồng. Khi số cặp bất đồng nhỏ, dùng kiểm định nhị thức chính xác. McNemar không trực tiếp kiểm định ROC AUC; có thể cân nhắc DeLong cho hai ROC AUC tương quan hoặc paired bootstrap phù hợp.

**Bài 4:** Đơn vị so sánh là 12 bộ dữ liệu, nếu chúng thực sự độc lập. Không nhân số dataset với số fold vì các fold trong một dataset phụ thuộc. Friedman test có thể được cân nhắc để so sánh thứ hạng của ba thuật toán. Nếu kết quả tổng thể có ý nghĩa, dùng hậu kiểm và điều chỉnh đa kiểm định cho các cặp, đồng thời báo cáo hiệu ứng và độ bất định.

**Bài 5:** Theo kiểm định và giả định đã nêu, dữ liệu hỗ trợ chênh lệch accuracy dương nhỏ của A so với B; CI không chứa 0 theo phương pháp đó. Tuy nhiên, mức tăng 0,012 có thể không bù chi phí suy luận gấp ba lần hoặc các rủi ro vận hành. Cần cân nhắc độ trễ, thông lượng, chi phí phần cứng, năng lượng, mức lỗi theo nhóm và giá trị của cải thiện. Báo cáo cần nêu thiết kế repeated CV, số lần chia, tỷ lệ train/test, cách tính corrected test, bậc tự do, metric, CI và giới hạn của xấp xỉ.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Đơn vị quan sát | Đối tượng độc lập mà kết luận thống kê hướng tới |
| Fold dependence | Điểm số fold có thể phụ thuộc do tập train chồng lấp |
| Paired comparison | So sánh hai mô hình trên cùng đơn vị đánh giá |
| Paired t-test | Kiểm định trung bình chênh lệch, cần các chênh lệch độc lập |
| Corrected resampled t-test | Hiệu chỉnh sai số chuẩn để phản ánh một phần phụ thuộc giữa các lần chia |
| 5x2 CV | Thiết kế năm lần chia đôi, đảo vai trò train/test trong từng lần |
| McNemar | So sánh lỗi đúng/sai của hai bộ phân loại trên cùng mẫu |
| Paired bootstrap | Lấy mẫu lại cùng chỉ số cho hai mô hình để ước lượng chênh lệch |
| Dataset-level comparison | Xem bộ dữ liệu độc lập là đơn vị khi so sánh nhiều dataset |
| Multiple testing | Nhiều phép kiểm định làm tăng nguy cơ dương tính giả |
| Practical significance | Đánh giá mức cải thiện có đủ giá trị so với chi phí và rủi ro |

**Kết luận:** Các fold trong cross-validation không mặc nhiên là những quan sát độc lập. Dù các fold test trong một lần K-fold không giao nhau, các tập huấn luyện vẫn chồng lấp và tạo phụ thuộc giữa điểm số. Vì vậy, paired t-test thông thường trên các điểm fold có thể đánh giá thấp sai số chuẩn. Hãy xác định đúng đơn vị quan sát, thiết kế đánh giá và cấu trúc phụ thuộc trước khi chọn phép kiểm định. Khi báo cáo, trình bày chênh lệch, độ bất định, giả định và giới hạn, đồng thời xem ý nghĩa thực tế cùng với p-value.
