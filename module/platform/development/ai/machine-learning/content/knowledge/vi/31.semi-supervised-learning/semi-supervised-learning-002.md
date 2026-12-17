# Self-training với pseudo-label và ngưỡng độ tin cậy

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích self-training và vai trò của pseudo-label trong học bán giám sát.
2. Mô tả vòng lặp huấn luyện, dự đoán nhãn giả, chọn mẫu đủ tin cậy và huấn luyện lại.
3. Phân biệt hard pseudo-label và soft pseudo-label.
4. Chọn ngưỡng confidence toàn cục, theo lớp và theo margin giữa hai lớp có xác suất cao nhất.
5. Hiểu ảnh hưởng của calibration, mất cân bằng lớp và phân phối dữ liệu chưa gán nhãn.
6. Nhận biết confirmation bias, pseudo-label noise và hiện tượng mô hình tự củng cố sai lầm.
7. Thiết kế validation, audit và stopping criteria để kiểm soát vòng lặp self-training.
8. Dùng SelfTrainingClassifier của scikit-learn và xây dựng quy trình pseudo-label theo ngưỡng riêng cho từng lớp.

Bài thuộc chương **Học bán giám sát** của module **AI_MACHINE_LEARNING**. Trong nhiều bài toán thực tế, dữ liệu chưa có nhãn nhiều hơn dữ liệu đã gán nhãn vì việc xác minh tốn thời gian hoặc cần chuyên gia. Self-training tận dụng các dự đoán có độ tin cậy cao trên tập chưa gán nhãn để tạo pseudo-label, sau đó bổ sung chúng vào tập huấn luyện. Phương pháp này có thể cải thiện mô hình khi giả định dữ liệu và dự đoán đủ phù hợp, nhưng cũng có thể khuếch đại lỗi nếu chọn nhãn giả thiếu kiểm soát.

## 1. Bài toán học bán giám sát

Giả sử ta có tập có nhãn:

\[
\mathcal D_L=\{(x_i,y_i)\}_{i=1}^{n_L}
\]

và tập chưa gán nhãn:

\[
\mathcal D_U=\{x_j\}_{j=1}^{n_U}.
\]

Thông thường \(n_U\gg n_L\). Mục tiêu là học bộ phân loại từ ít nhãn thật, đồng thời khai thác cấu trúc của dữ liệu chưa gán nhãn.

Ví dụ:

- Một nền tảng học trực tuyến có hàng triệu lượt xem bài học nhưng chỉ một phần nhỏ được chuyên gia gắn nhãn chủ đề.
- Hệ thống phân loại lỗi sản phẩm có ít ảnh lỗi đã xác nhận và nhiều ảnh chưa kiểm tra.
- Bộ lọc thư rác có ít nhãn do người dùng báo cáo, nhưng có lượng lớn email chưa được xem xét.

Không phải cứ có nhiều dữ liệu chưa nhãn là self-training sẽ tốt. Dữ liệu chưa nhãn cần có liên hệ với phân phối mà mô hình sẽ dự đoán, và các dự đoán ban đầu phải đủ hữu ích để chọn ra một phần đáng tin.

## 2. Self-training là gì?

Self-training là quy trình trong đó một mô hình được huấn luyện bằng dữ liệu có nhãn, sau đó tự dự đoán nhãn cho dữ liệu chưa gán nhãn. Những dự đoán vượt qua điều kiện tin cậy được dùng như nhãn giả để huấn luyện lại mô hình.

Một vòng lặp cơ bản:

1. Huấn luyện mô hình ban đầu trên tập có nhãn.
2. Dự đoán xác suất lớp cho các mẫu chưa gán nhãn.
3. Chọn các mẫu có confidence đủ cao.
4. Gán pseudo-label bằng lớp dự đoán.
5. Chuyển các mẫu đã chọn sang tập huấn luyện mở rộng.
6. Huấn luyện lại mô hình.
7. Lặp đến khi đạt điều kiện dừng.

~~~text
Tập có nhãn L          Tập chưa gán nhãn U
      |                         |
      v                         v
      +------ Huấn luyện mô hình ban đầu
                         |
                         v
                Dự đoán xác suất lớp
                         |
                         v
                Lọc theo confidence
                         |
              +----------+----------+
              |                     |
        Đủ tin cậy              Chưa đủ tin cậy
              |                     |
              v                     v
       Gán pseudo-label         Giữ lại trong U
              |
              v
       Mở rộng tập L và huấn luyện lại
              |
              +------ Lặp đến điều kiện dừng
~~~

Self-training còn được gọi là pseudo-labeling trong nhiều tài liệu và thư viện. Một số tài liệu dùng tên pseudo-labeling cho biến thể cụ thể, nhưng ý tưởng chung là dùng dự đoán của mô hình làm giám sát bổ sung.

## 3. Pseudo-label

Với bộ phân loại \(f_\theta\), xác suất dự đoán cho mẫu chưa nhãn \(x\) là:

\[
p_\theta(y=c\mid x),\quad c\in\{1,\ldots,C\}.
\]

Lớp dự đoán:

\[
\hat y(x)=\arg\max_c p_\theta(y=c\mid x).
\]

Confidence thường được định nghĩa là xác suất lớn nhất:

\[
\boxed{q(x)=\max_c p_\theta(y=c\mid x).}
\]

Nếu \(q(x)\) đủ cao, mô hình tạm xem \(\hat y(x)\) là pseudo-label của \(x\).

Ví dụ:

| Lớp | Xác suất |
|---|---:|
| Bình thường | 0,04 |
| Lỗi giao diện | 0,91 |
| Lỗi dữ liệu | 0,05 |

Mô hình dự đoán Lỗi giao diện với confidence 0,91. Nếu ngưỡng là 0,90, mẫu được nhận vào tập pseudo-labeled.

Đây vẫn là nhãn do mô hình suy ra, không phải nhãn thật đã được xác minh. Confidence cao không bảo đảm dự đoán đúng.

## 4. Hard pseudo-label và soft pseudo-label

### Hard pseudo-label

Hard pseudo-label thay phân phối xác suất bằng một nhãn lớp duy nhất:

\[
\tilde y(x)=\arg\max_c p_\theta(y=c\mid x).
\]

Ví dụ xác suất [0,04; 0,91; 0,05] được chuyển thành nhãn Lỗi giao diện.

Ưu điểm:

- Dễ hiểu và dễ tích hợp vào bộ huấn luyện phân loại thông thường.
- Tương thích với nhiều estimator chỉ nhận nhãn rời rạc.
- Dễ kiểm soát số lượng mẫu được nhận bằng confidence threshold.

Hạn chế:

- Bỏ qua mức độ không chắc chắn giữa các lớp còn lại.
- Một dự đoán sai được chuyển thành nhãn cứng có thể tác động mạnh đến mô hình.
- Không biểu diễn được sự mơ hồ vốn có của mẫu.

### Soft pseudo-label

Soft pseudo-label giữ lại toàn bộ phân phối xác suất:

\[
\tilde{\mathbf y}(x)=
[p_\theta(y=1\mid x),\ldots,p_\theta(y=C\mid x)].
\]

Mô hình mới có thể được huấn luyện bằng soft target, thường với cross-entropy hoặc một hàm loss hỗ trợ phân phối mục tiêu.

Ví dụ:

\[
\tilde{\mathbf y}(x)=[0,04;\ 0,91;\ 0,05].
\]

Ưu điểm:

- Giữ thông tin về mức độ bất định giữa các lớp.
- Có thể tránh việc biến mọi dự đoán thành nhãn chắc chắn tuyệt đối.

Hạn chế:

- Cần mô hình hoặc loss hỗ trợ soft target.
- Phân phối xác suất sai lệch vẫn có thể truyền sai lệch sang mô hình sau.
- Cần cân nhắc cách làm mềm phân phối và trọng số của pseudo-label.

SelfTrainingClassifier của scikit-learn dùng pseudo-label dạng hard class label. Soft pseudo-label cần quy trình huấn luyện hỗ trợ xác suất mục tiêu hoặc một framework phù hợp.

## 5. Ngưỡng confidence toàn cục

Quy tắc đơn giản nhất là nhận mẫu nếu:

\[
\boxed{q(x)\ge\tau}
\]

Trong đó \(\tau\) là ngưỡng confidence.

Ví dụ:

- \(\tau=0,60\): nhận nhiều mẫu hơn, nhưng có thể có nhiều pseudo-label sai.
- \(\tau=0,80\): chỉ nhận mẫu có xác suất dự đoán cao hơn.
- \(\tau=0,95\): nhận ít mẫu hơn, kỳ vọng độ chính xác cao hơn nếu confidence có calibration tốt.

### Trade-off giữa precision và coverage

Khi tăng ngưỡng:

- Số mẫu được nhận thường giảm.
- Tỷ lệ pseudo-label đúng có thể tăng.
- Tập dữ liệu mở rộng có thể nhỏ và thiếu đại diện.

Khi giảm ngưỡng:

- Mô hình có thêm nhiều mẫu để học.
- Coverage tăng.
- Rủi ro đưa nhãn sai vào tập huấn luyện tăng.

Không có ngưỡng tối ưu chung cho mọi bài toán. Cần đo cả chất lượng pseudo-label trên mẫu được audit và mức độ bao phủ của tập chưa nhãn.

### Ngưỡng không phải bảo đảm xác suất đúng

Nếu mô hình không calibration, dự đoán confidence 0,95 không có nghĩa 95% mẫu trong nhóm đó chắc chắn đúng. Ngưỡng chỉ là quy tắc chọn mẫu dựa trên score. Cần kiểm tra calibration và xác minh một mẫu đại diện.

## 6. Chọn ngưỡng theo lớp

Ngưỡng toàn cục có thể không phù hợp khi lớp có độ khó hoặc phân phối confidence khác nhau. Ta có thể đặt ngưỡng riêng:

\[
\boxed{
\text{accept}(x)=
\mathbb 1[p_\theta(y=\hat y(x)\mid x)\ge\tau_{\hat y(x)}].
}
\]

Trong đó \(\tau_c\) là ngưỡng của lớp \(c\).

Ví dụ:

| Lớp dự đoán | Ngưỡng |
|---|---:|
| Bình thường | 0,92 |
| Lỗi giao diện | 0,88 |
| Lỗi dữ liệu | 0,95 |

Các giá trị chỉ minh họa. Ngưỡng riêng có thể hữu ích khi một lớp khó phân biệt hoặc hậu quả dự đoán sai của lớp đó cao hơn.

### Không tự động hạ ngưỡng cho lớp hiếm

Lớp hiếm thường có ít ví dụ nhãn thật và calibration kém ổn định. Hạ ngưỡng chỉ để thu được nhiều pseudo-label có thể làm tăng nhiễu. Ngưỡng cần dựa trên:

- Precision mục tiêu của pseudo-label theo lớp.
- Số mẫu được chấp nhận.
- Chi phí sai nhãn của từng lớp.
- Độ bất định của ước lượng trên validation/audit.

Nếu lớp hiếm không có đủ bằng chứng, có thể giữ ngưỡng cao, lấy mẫu chuyên gia hoặc giới hạn số pseudo-label được thêm ở mỗi vòng.

## 7. Margin giữa hai lớp có xác suất cao nhất

Confidence lớn nhất đôi khi chưa đủ để thể hiện mức độ phân biệt. Ví dụ:

- Mẫu A: [0,51; 0,49] có confidence 0,51.
- Mẫu B: [0,90; 0,10] có confidence 0,90.

Có thể dùng margin:

\[
\boxed{m(x)=p_{(1)}(x)-p_{(2)}(x)}
\]

Trong đó \(p_{(1)}\) và \(p_{(2)}\) là xác suất lớn nhất và lớn thứ hai.

Quy tắc kết hợp:

\[
q(x)\ge\tau_{\hat y(x)}
\quad\text{và}\quad
m(x)\ge\delta.
\]

Điều kiện thứ hai loại bớt mẫu mà hai lớp đầu có xác suất gần nhau. Tuy nhiên, margin cao không khắc phục được mô hình tự tin sai do domain shift hoặc calibration kém.

## 8. Entropy như một thước đo bất định

Một cách khác để đo mức không chắc chắn là entropy:

\[
H(p)=-\sum_{c=1}^{C}p_c\log p_c.
\]

Entropy thấp nghĩa là phân phối xác suất tập trung vào một số lớp; entropy cao nghĩa là xác suất phân tán hơn.

Có thể dùng entropy chuẩn hóa:

\[
H_{norm}(p)=\frac{H(p)}{\log C},
\]

với \(C>1\). Giá trị nằm trong [0,1] nếu dùng log tự nhiên hoặc log cùng cơ số ở tử và mẫu.

Một quy tắc chọn mẫu có thể yêu cầu \(H_{norm}(p)\le\eta\). Dù vậy, entropy thấp cũng không bảo đảm đúng nếu mô hình quá tự tin. Nên kết hợp với validation và audit.

## 9. Calibration của confidence

Calibration đo mức độ phù hợp giữa xác suất dự đoán và tần suất đúng thực tế. Một mô hình calibration tốt có tính chất gần đúng:

\[
P(Y=\hat Y\mid q(X)\approx r)\approx r.
\]

Ví dụ, trong nhóm dự đoán confidence khoảng 0,8, gần 80% dự đoán nên đúng nếu calibration tốt.

### Kiểm tra calibration

- Reliability diagram: chia dự đoán thành các bin confidence và so confidence trung bình với accuracy thực tế.
- Brier score: đo sai số bình phương của xác suất dự đoán.
- Expected Calibration Error (ECE): tổng hợp chênh lệch giữa confidence và accuracy theo bin.

Với dữ liệu nhiều lớp, cần định nghĩa cách tính calibration (top-label hoặc class-wise) rõ ràng.

### Hiệu chỉnh xác suất

Temperature scaling hoặc các phương pháp calibration khác có thể điều chỉnh xác suất dự đoán. Việc fit calibrator cần dùng tập validation có nhãn thật, tách khỏi test và không dùng pseudo-label làm ground truth.

Nếu tập validation quá nhỏ hoặc thiếu đại diện cho phân phối triển khai, calibration cũng có thể không ổn định.

## 10. Quy trình self-training theo vòng lặp

Gọi \(\mathcal D_L^{(0)}\) là tập có nhãn ban đầu và \(\mathcal D_U^{(0)}\) là tập chưa gán nhãn.

Ở vòng \(t\):

1. Huấn luyện mô hình \(f_t\) trên tập hiện có \(\mathcal D_L^{(t)}\).
2. Tính \(p_t(y\mid x)\) cho mọi \(x\in\mathcal D_U^{(t)}\).
3. Chọn tập mẫu đủ tin cậy:

\[
\mathcal P_t=
\{(x,\hat y_t(x)):q_t(x)\ge\tau_{\hat y_t(x)}\}.
\]

4. Mở rộng tập huấn luyện:

\[
\mathcal D_L^{(t+1)}
=\mathcal D_L^{(t)}\cup\mathcal P_t.
\]

5. Loại các mẫu đã nhận khỏi tập chưa nhãn:

\[
\mathcal D_U^{(t+1)}
=\mathcal D_U^{(t)}\setminus
\{x:(x,\hat y_t(x))\in\mathcal P_t\}.
\]

6. Lặp lại cho đến khi không còn mẫu được nhận, đạt số vòng tối đa hoặc validation không còn cải thiện.

Trong thực tế, có thể giới hạn số mẫu được thêm ở mỗi vòng, giới hạn số pseudo-label theo lớp hoặc lấy một batch confidence cao thay vì thêm tất cả cùng lúc.

## 11. Điều kiện dừng

Không nên lặp vô hạn hoặc tiếp tục chỉ vì còn mẫu chưa gán nhãn. Một số điều kiện dừng:

- Không có mẫu nào vượt ngưỡng trong vòng hiện tại.
- Đạt max_iter.
- Validation metric không cải thiện sau một số vòng.
- Chất lượng pseudo-label audit giảm dưới mức cho phép.
- Số lượng pseudo-label mới quá nhỏ so với chi phí huấn luyện.
- Phân phối pseudo-label bắt đầu lệch mạnh so với prior hợp lý.

Nên lưu lịch sử từng vòng:

- Số mẫu được nhận.
- Số pseudo-label theo lớp.
- Confidence trung bình và phân vị.
- Tỷ lệ mẫu chưa nhãn còn lại.
- Metric validation.
- Kết quả audit pseudo-label.

Validation phải dùng nhãn thật chưa tham gia pseudo-labeling. Không dùng test để quyết định số vòng hoặc ngưỡng.

## 12. Confirmation bias và lỗi tự củng cố

Rủi ro lớn nhất của self-training là confirmation bias: mô hình dùng dự đoán của chính nó làm nhãn, sau đó huấn luyện lại để củng cố những dự đoán đó.

Ví dụ:

1. Mô hình ban đầu nhầm một số ảnh lớp A thành lớp B.
2. Những ảnh nhầm có confidence cao được chọn làm pseudo-label B.
3. Mô hình mới học các ảnh đó như ví dụ đúng của B.
4. Ranh giới phân loại dịch theo hướng củng cố lỗi ban đầu.
5. Các vòng sau tiếp tục thêm mẫu sai tương tự.

### Dấu hiệu cảnh báo

- Validation metric giảm dù số pseudo-label tăng.
- Một lớp nhận phần lớn pseudo-label bất thường.
- Confidence tăng nhanh nhưng audit accuracy không tăng.
- Mô hình bỏ qua các vùng dữ liệu hoặc nhóm hiếm.
- Dự đoán thay đổi mạnh giữa các seed hoặc vòng lặp.

### Cách giảm rủi ro

- Dùng ngưỡng đủ cao và kiểm tra calibration.
- Thêm pseudo-label theo batch nhỏ.
- Giới hạn số lượng theo lớp.
- Giữ validation độc lập và theo dõi từng vòng.
- Audit ngẫu nhiên pseudo-label, không chỉ audit nhóm confidence cao nhất.
- Dùng nhiều mô hình/augmentation hoặc consistency regularization trong các phương pháp mở rộng.
- Dừng sớm khi validation hoặc audit xấu đi.

## 13. Mất cân bằng lớp và pseudo-label distribution

Nếu dữ liệu mất cân bằng, mô hình có thể dự đoán lớp phổ biến cho phần lớn dữ liệu chưa nhãn. Khi đó, pseudo-label pool tiếp tục mất cân bằng hơn.

Ví dụ, dữ liệu thật có 90% lớp 0 và 10% lớp 1. Nếu mô hình ban đầu có thiên lệch về lớp 0, nó có thể nhận nhiều pseudo-label lớp 0, làm mô hình mới ngày càng ít học được lớp 1.

### Kiểm soát theo lớp

- Theo dõi số pseudo-label mỗi lớp sau từng vòng.
- Đặt ngưỡng riêng theo lớp dựa trên validation.
- Đặt giới hạn số mẫu nhận mỗi lớp trong một vòng.
- Kiểm tra precision pseudo-label theo lớp qua audit.
- Giữ dữ liệu có nhãn thật đủ đại diện và có thể dùng class weighting.

Giới hạn số mẫu theo lớp giúp tránh một lớp áp đảo, nhưng không nên ép đủ quota nếu các mẫu lớp đó có confidence thấp. Chất lượng pseudo-label quan trọng hơn việc làm cho histogram đẹp.

### Prior shift

Phân phối lớp trong tập chưa nhãn có thể khác tập có nhãn. Nếu tập có nhãn được lấy từ một nguồn hoặc thời điểm khác, mô hình có thể dùng sai prior. Cần kiểm tra nguồn dữ liệu, thời gian, nhóm người dùng và quy trình lấy mẫu trước khi diễn giải pseudo-label distribution.

## 14. Dữ liệu ngoài phân phối (out-of-distribution)

Confidence cao không đảm bảo mẫu thuộc phân phối đã học. Một mô hình phân loại softmax có thể tự tin gán một mẫu rất khác dữ liệu train vào một lớp quen thuộc.

Ví dụ, bộ phân loại ảnh sản phẩm có thể nhận ảnh y tế hoặc ảnh chụp mờ và vẫn trả xác suất cao cho một loại sản phẩm.

Trước khi nhận pseudo-label, có thể kiểm tra:

- Khoảng cách embedding đến dữ liệu train.
- OOD score hoặc density estimate.
- Quy tắc chất lượng dữ liệu.
- Metadata và nguồn thu thập.
- Nhóm dữ liệu mới xuất hiện sau thời điểm train.

Không nên tự động pseudo-label các mẫu OOD chỉ vì confidence vượt ngưỡng. Có thể giữ chúng trong vùng review hoặc loại khỏi vòng lặp.

## 15. Trọng số cho pseudo-label

Không nhất thiết mọi pseudo-label có cùng trọng số trong loss. Có thể dùng trọng số phụ thuộc confidence:

\[
w(x)=g(q(x)),
\]

với \(g\) là hàm không giảm, chẳng hạn \(g(q)=q^\gamma\), \(\gamma>0\).

Loss tổng quát:

\[
\mathcal L=
\sum_{(x,y)\in\mathcal D_L}
\ell(f_\theta(x),y)
+\lambda_u
\sum_{(x,\tilde y)\in\mathcal P}
w(x)\ell(f_\theta(x),\tilde y).
\]

Trong đó \(\lambda_u\) điều khiển mức đóng góp của dữ liệu pseudo-labeled so với nhãn thật.

Một số nguyên tắc:

- Nhãn thật nên có trọng số đáng tin cậy cao hơn pseudo-label.
- Không dùng confidence như trọng số tuyệt đối nếu model chưa calibration.
- Giới hạn tổng trọng số pseudo-label để chúng không lấn át tập nhãn thật.
- Thử nhiều mức \(\lambda_u\) trên validation.

SelfTrainingClassifier tiêu chuẩn của scikit-learn không cung cấp trực tiếp quy trình confidence-weighted pseudo-label theo công thức này; cần tự xây dựng vòng lặp hoặc dùng framework hỗ trợ sample weight.

## 16. SelfTrainingClassifier trong scikit-learn

Scikit-learn cung cấp SelfTrainingClassifier trong module sklearn.semi_supervised.

Các thành phần quan trọng:

| Tham số | Ý nghĩa |
|---|---|
| estimator | Bộ phân loại cơ sở; cần hỗ trợ predict_proba |
| threshold | Ngưỡng xác suất để nhận pseudo-label khi dùng criterion threshold |
| criterion | Cách chọn mẫu: threshold hoặc k_best |
| k_best | Số mẫu confidence cao nhất được thêm mỗi vòng khi dùng k_best |
| max_iter | Số vòng pseudo-label tối đa |
| verbose | In thông tin quá trình lặp |

Trong y, nhãn -1 biểu thị mẫu chưa gán nhãn; các nhãn còn lại là lớp thật đã biết.

### Threshold và k_best

- criterion="threshold" chỉ nhận các mẫu có xác suất lớn nhất vượt threshold.
- criterion="k_best" nhận một số lượng mẫu có confidence cao nhất ở mỗi vòng.

k_best có thể chọn mẫu dù confidence tuyệt đối thấp nếu mọi mẫu đều không chắc chắn. Vì vậy, nếu mục tiêu là chỉ nhận mẫu vượt một mức tin cậy tối thiểu, threshold criterion dễ diễn giải hơn.

### Phiên bản scikit-learn

Trong các phiên bản mới, tham số estimator được dùng thay cho tên cũ base_estimator. Nếu môi trường dùng phiên bản cũ, cần đối chiếu API của phiên bản đó. Bài ví dụ dùng tên estimator.

## 17. Ví dụ Python: SelfTrainingClassifier với threshold

Ví dụ tạo dữ liệu phân loại mất cân bằng, giữ một phần nhãn cho train, đánh dấu phần còn lại bằng -1 và so sánh supervised baseline với self-training. Test được giữ riêng với nhãn thật đầy đủ.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.semi_supervised import SelfTrainingClassifier
from sklearn.metrics import (
    balanced_accuracy_score,
    f1_score,
    classification_report,
)

X, y = make_classification(
    n_samples=5000,
    n_features=20,
    n_informative=10,
    n_redundant=4,
    weights=[0.85, 0.15],
    class_sep=1.0,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

# Chỉ một phần train có nhãn thật.
all_indices = np.arange(len(y_train))
labeled_indices, unlabeled_indices = train_test_split(
    all_indices,
    train_size=0.15,
    stratify=y_train,
    random_state=7,
)

y_semi = np.full(len(y_train), -1, dtype=int)
y_semi[labeled_indices] = y_train[labeled_indices]

base_estimator = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

# Baseline supervised chỉ dùng phần train có nhãn thật.
supervised = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
supervised.fit(X_train[labeled_indices], y_train[labeled_indices])
supervised_pred = supervised.predict(X_test)

# Ngưỡng 0.90 chỉ là giá trị minh họa.
# Trong dự án thật, chọn threshold bằng validation có nhãn thật.
self_training = SelfTrainingClassifier(
    estimator=base_estimator,
    criterion="threshold",
    threshold=0.90,
    max_iter=10,
    verbose=True,
)
self_training.fit(X_train, y_semi)
self_training_pred = self_training.predict(X_test)

print("Supervised balanced accuracy:",
      balanced_accuracy_score(y_test, supervised_pred))
print("Self-training balanced accuracy:",
      balanced_accuracy_score(y_test, self_training_pred))
print("Supervised macro F1:",
      f1_score(y_test, supervised_pred, average="macro"))
print("Self-training macro F1:",
      f1_score(y_test, self_training_pred, average="macro"))

pseudo_count = int(np.sum(self_training.labeled_iter_ > 0))
remaining_unlabeled = int(np.sum(self_training.labeled_iter_ == -1))
print("Pseudo-labeled samples:", pseudo_count)
print("Still unlabeled:", remaining_unlabeled)
print(classification_report(y_test, self_training_pred))
~~~

Trong ví dụ:

- Test không được đưa vào vòng pseudo-label.
- Baseline và self-training dùng cùng phần nhãn thật ban đầu.
- threshold=0.90 chỉ để minh họa API, không phải ngưỡng khuyến nghị chung.
- So sánh macro F1 và balanced accuracy giúp nhìn rõ hơn lớp thiểu số so với accuracy đơn thuần.

Kết quả tốt hơn hay kém hơn phụ thuộc dữ liệu và mô hình. Không được giả định self-training luôn cải thiện.

## 18. Ví dụ Python: pseudo-label theo ngưỡng riêng từng lớp và margin

SelfTrainingClassifier dùng một threshold chung. Nếu cần ngưỡng riêng từng lớp hoặc thêm điều kiện margin, có thể tự xây dựng vòng lặp.

~~~python
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

# X_labeled, y_labeled: tập huấn luyện có nhãn thật.
# X_unlabeled: pool chưa nhãn thuộc training pool.
# Không đưa validation/test vào X_unlabeled.

threshold_by_class = {
    0: 0.90,
    1: 0.85,
}
min_margin = 0.15
max_iterations = 10

X_fit = np.asarray(X_labeled).copy()
y_fit = np.asarray(y_labeled).copy()
X_pool = np.asarray(X_unlabeled).copy()

for iteration in range(max_iterations):
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000),
    )
    model.fit(X_fit, y_fit)

    if len(X_pool) == 0:
        break

    probabilities = model.predict_proba(X_pool)
    classes = model.classes_

    order = np.argsort(probabilities, axis=1)
    best_index = order[:, -1]
    second_index = order[:, -2]

    predicted_class = classes[best_index]
    row_index = np.arange(len(X_pool))
    confidence = probabilities[row_index, best_index]
    second_probability = probabilities[row_index, second_index]
    margin = confidence - second_probability

    class_threshold = np.asarray([
        threshold_by_class[label]
        for label in predicted_class
    ])

    accepted = (
        (confidence >= class_threshold)
        & (margin >= min_margin)
    )

    print(
        f"Iteration {iteration + 1}: "
        f"accepted={int(accepted.sum())}, "
        f"pool={len(X_pool)}"
    )

    if not accepted.any():
        break

    # Chỉ thêm pseudo-label đã vượt cả hai điều kiện.
    X_fit = np.vstack([X_fit, X_pool[accepted]])
    y_fit = np.concatenate([y_fit, predicted_class[accepted]])
    X_pool = X_pool[~accepted]

# Huấn luyện lại để mô hình cuối cùng bao gồm batch pseudo-label cuối.
final_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
final_model.fit(X_fit, y_fit)
print("Final training size:", len(y_fit))
print("Unlabeled pool remaining:", len(X_pool))
~~~

Các ngưỡng 0,90 và 0,85 chỉ minh họa. Chúng phải được chọn bằng validation và kiểm tra precision pseudo-label theo lớp. Trong sản phẩm, nên theo dõi số mẫu mỗi lớp được nhận; có thể thêm giới hạn theo lớp để ngăn một lớp chiếm gần hết batch, nhưng không ép nhận mẫu dưới ngưỡng chất lượng.

## 19. Audit chất lượng pseudo-label

Không thể biết toàn bộ pseudo-label đúng hay sai nếu chưa có nhãn thật. Có thể lấy một mẫu pseudo-label để chuyên gia xác minh.

Nên audit:

- Ngẫu nhiên trong toàn bộ pseudo-label đã nhận.
- Theo từng lớp dự đoán.
- Theo dải confidence.
- Theo nguồn dữ liệu hoặc phân khúc.
- Cả các mẫu gần ngưỡng, không chỉ nhóm confidence rất cao.

Các số đo hữu ích:

- **Pseudo-label precision:** tỷ lệ pseudo-label đúng trong mẫu audit.
- **Coverage:** tỷ lệ dữ liệu chưa nhãn được nhận.
- **Class-wise precision:** độ chính xác pseudo-label theo lớp.
- **Acceptance rate:** tỷ lệ mẫu được nhận ở mỗi vòng.
- **Disagreement rate:** tỷ lệ bất đồng giữa mô hình, seed hoặc chuyên gia.

Nếu audit có lấy mẫu không đồng đều giữa các lớp hoặc dải confidence, cần ghi xác suất chọn mẫu và dùng trọng số phù hợp khi ước lượng chất lượng tổng thể.

## 20. Chọn threshold trên validation

Một quy trình lựa chọn ngưỡng:

1. Chia dữ liệu có nhãn thành train và validation trước khi pseudo-label.
2. Huấn luyện mô hình ban đầu trên phần nhãn train.
3. Đánh giá confidence và correctness trên validation.
4. Chọn threshold theo precision mục tiêu, coverage hoặc chi phí sai nhãn.
5. Nếu cần, chọn threshold riêng từng lớp.
6. Khóa threshold và quy trình.
7. Chạy self-training trên training pool.
8. Chỉ đánh giá cuối cùng trên test độc lập.

Ví dụ, nếu mục tiêu là pseudo-label có precision ít nhất 95%, có thể tìm ngưỡng mà nhóm dự đoán vượt ngưỡng đạt precision validation phù hợp. Khi số mẫu validation nhỏ, nên xem khoảng tin cậy; một ước lượng 100% đúng từ 5 mẫu không phải bằng chứng mạnh.

### Precision–coverage curve

Với nhiều threshold \(\tau\), đo:

- Coverage: tỷ lệ mẫu được nhận.
- Precision: tỷ lệ pseudo-label đúng trong nhóm được nhận.

Đồ thị này giúp thấy mức đánh đổi. Chọn ngưỡng theo yêu cầu chất lượng và lượng dữ liệu cần bổ sung, không chọn chỉ vì số pseudo-label nhiều.

## 21. So sánh self-training với baseline có giám sát

Để xác định pseudo-label có tạo thêm giá trị:

- Huấn luyện supervised baseline chỉ bằng tập nhãn thật ban đầu.
- Huấn luyện self-training bằng cùng tập nhãn thật cộng pseudo-label từ training pool.
- Dùng cùng preprocessing, estimator hoặc ngân sách tuning tương đương.
- Đánh giá trên cùng validation/test có nhãn thật.
- Báo metric tổng và metric theo lớp.
- Lặp với nhiều seed nếu dữ liệu nhỏ hoặc quy trình nhạy với cách chọn nhãn.

Không so self-training với baseline đã được cấp nhiều nhãn hơn. Nếu số lượng nhãn thật khác nhau, phải ghi rõ điều kiện so sánh.

## 22. Khi self-training phù hợp và khi cần thận trọng

### Điều kiện thuận lợi

- Tập chưa nhãn có phân phối gần với dữ liệu mục tiêu.
- Mô hình ban đầu có chất lượng đủ tốt.
- Confidence có liên hệ với xác suất đúng.
- Các lớp có vùng phân tách tương đối rõ.
- Dữ liệu chưa nhãn chứa cấu trúc bổ sung cho dữ liệu có nhãn.

Một trực giác thường dùng là cluster assumption: các điểm gần nhau trong không gian đặc trưng có xu hướng thuộc cùng lớp, và ranh giới phân loại nên nằm ở vùng mật độ thấp. Self-training có thể khai thác trực giác này khi mô hình ban đầu đã đặt ranh giới tương đối đúng.

### Trường hợp rủi ro

- Dữ liệu chưa nhãn đến từ domain khác.
- Mô hình ban đầu yếu hoặc bị lệch lớp.
- Các lớp chồng lấp mạnh.
- Nhãn thật ban đầu không đại diện.
- Confidence chưa calibration.
- Có nhiều mẫu OOD hoặc dữ liệu nhiễu.
- Mô hình quá tự tin với lỗi hệ thống.

Nếu các điều kiện này xuất hiện, cần cải thiện dữ liệu nhãn, representation hoặc mô hình ban đầu trước khi tăng số vòng self-training.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chọn threshold quá thấp | Pseudo-label sai có thể lan rộng | Dùng validation và precision–coverage |
| Chọn threshold quá cao | Coverage quá thấp, thiếu lớp hoặc vùng dữ liệu | Đo số mẫu được nhận và điều chỉnh có kiểm soát |
| Tin confidence như xác suất đúng | Model có thể overconfident | Kiểm tra calibration và audit |
| Chỉ dùng một threshold cho mọi lớp | Lớp khó/hiếm có thể bị nhận sai hoặc bị bỏ qua | Thử class-wise threshold |
| Hạ ngưỡng tự động cho lớp hiếm | Tăng pseudo-label noise | Dựa trên precision validation và chi phí sai nhãn |
| Nhận mọi mẫu top-k dù confidence thấp | k_best có thể ép nhận mẫu không đáng tin | Dùng threshold hoặc kết hợp điều kiện confidence |
| Thêm quá nhiều pseudo-label cùng lúc | Một vòng sai có thể chi phối mô hình mới | Thêm theo batch nhỏ và theo dõi từng vòng |
| Không giữ tập validation độc lập | Không phát hiện được suy giảm | Dùng nhãn thật riêng để chọn threshold/stopping |
| Đưa test vào pool chưa nhãn | Làm thay đổi quy trình đánh giá holdout | Giữ test ngoài vòng pseudo-label |
| Bỏ qua class distribution | Một lớp có thể áp đảo tập mở rộng | Theo dõi và giới hạn theo lớp |
| Không kiểm tra OOD | Mô hình tự tin gán lớp sai cho domain mới | Thêm kiểm tra nguồn, embedding hoặc OOD score |
| Không audit pseudo-label | Không biết tỷ lệ lỗi thực tế | Audit có thiết kế theo lớp và confidence |
| Lặp đến max_iter bất kể validation | Có thể tiếp tục khuếch đại sai lầm | Dừng khi không cải thiện hoặc audit xấu |
| Gộp nhãn thật và nhãn giả không phân biệt | Khó truy vết và kiểm soát trọng số | Lưu nguồn nhãn và iteration được gán |

## 24. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Chọn pseudo-label

Một mẫu có xác suất lớp [0,07; 0,88; 0,05], threshold toàn cục là 0,85.

1. Mẫu được nhận không?
2. Pseudo-label là lớp nào?
3. Vì sao không thể khẳng định mẫu chắc chắn đúng?

### Bài 2 — Ngưỡng theo lớp

Hai lớp có threshold lần lượt là 0,90 và 0,80. Một mẫu được dự đoán lớp 1 với xác suất 0,84; lớp còn lại có xác suất 0,16.

1. Nếu lớp dự đoán có threshold 0,80, mẫu có vượt ngưỡng không?
2. Nếu margin tối thiểu là 0,70, mẫu có được nhận không?
3. Vai trò của điều kiện margin là gì?

### Bài 3 — Confirmation bias

Một mô hình ban đầu thường nhầm ảnh lớp hiếm thành lớp phổ biến. Sau 3 vòng self-training, pseudo-label của lớp phổ biến tăng rất mạnh và macro F1 validation giảm.

Hãy giải thích cơ chế và nêu ít nhất ba cách xử lý.

### Bài 4 — Confidence calibration

Trong nhóm dự đoán confidence 0,95, audit cho thấy chỉ 75% mẫu đúng. Điều này nói gì về confidence? Có nên tiếp tục dùng threshold 0,95 như bảo đảm chất lượng không?

### Bài 5 — Lựa chọn threshold

| Threshold | Coverage | Pseudo-label precision trên validation |
|---:|---:|---:|
| 0,70 | 80% | 86% |
| 0,85 | 45% | 94% |
| 0,95 | 12% | 98% |

Nếu yêu cầu precision tối thiểu 95%, chọn ngưỡng nào trong bảng? Cần kiểm tra thêm điều gì trước khi triển khai?

### Bài 6 — Chia tập dữ liệu

Một nhóm đưa cả train và test chưa gán nhãn vào pool pseudo-label, sau đó báo accuracy trên test có nhãn thật. Vì sao cách làm này làm thay đổi ý nghĩa đánh giá? Đề xuất quy trình holdout phù hợp.

### Gợi ý tự đối chiếu

1. Confidence là 0,88 nên mẫu vượt 0,85; pseudo-label là lớp thứ hai. Đây là dự đoán của mô hình, chưa được xác minh nên vẫn có khả năng sai.
2. Confidence 0,84 vượt threshold 0,80. Margin là \(0,84-0,16=0,68\), thấp hơn 0,70 nên mẫu bị loại nếu phải thỏa cả hai điều kiện. Margin đo khoảng cách giữa hai lớp đứng đầu.
3. Mô hình tạo nhãn giả theo thiên lệch ban đầu; các nhãn sai lớp hiếm được thêm vào tập huấn luyện và củng cố thiên lệch. Có thể nâng/ngưỡng riêng theo lớp, giới hạn pseudo-label lớp phổ biến, audit lớp hiếm, cải thiện tập nhãn thật và dừng khi validation giảm.
4. Mô hình overconfident hoặc chưa calibration ở vùng đó. Threshold 0,95 không bảo đảm precision 95%; cần calibration, audit đại diện và xem khoảng tin cậy.
5. Chọn 0,95 theo số liệu minh họa vì precision validation đạt 98%. Cần kiểm tra số mẫu được audit, precision theo lớp, khoảng tin cậy, domain representativeness và coverage 12% có đủ hữu ích không.
6. Test đã tham gia quá trình học pseudo-label nên không còn là holdout hoàn toàn độc lập. Giữ test ngoài pool; chia train/validation/test trước, chỉ pseudo-label trên training pool và dùng validation để chọn ngưỡng/stopping.

## 25. Checklist triển khai self-training

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Dữ liệu | Tập chưa nhãn có cùng domain và thời điểm mục tiêu không? |
| Split | Train, validation và test đã được tách trước pseudo-label chưa? |
| Baseline | Có supervised baseline chỉ dùng nhãn thật không? |
| Estimator | Mô hình có cung cấp xác suất hoặc confidence phù hợp không? |
| Calibration | Confidence đã được kiểm tra trên validation chưa? |
| Threshold | Ngưỡng toàn cục hay theo lớp được chọn bằng tiêu chí nào? |
| Margin | Có cần loại mẫu mà hai lớp đầu quá gần nhau không? |
| Class balance | Số pseudo-label từng lớp có được theo dõi không? |
| OOD | Có lọc dữ liệu ngoài phân phối hoặc dữ liệu lỗi không? |
| Iterations | Có max_iter, điều kiện dừng và lịch sử từng vòng không? |
| Audit | Có xác minh mẫu pseudo-label ngẫu nhiên theo lớp/score không? |
| Label provenance | Có lưu nhãn nào là thật, nhãn nào là giả và vòng được gán không? |
| Validation | Có theo dõi macro F1, balanced accuracy và metric theo lớp không? |
| Test | Test có được giữ ngoài mọi quyết định threshold và stopping không? |
| Reproducibility | Có lưu seed, threshold, model, iteration và phiên bản dữ liệu không? |

**Ghi nhớ:** Self-training lặp lại quá trình huấn luyện, dự đoán trên dữ liệu chưa nhãn, chọn mẫu đủ tin cậy và thêm pseudo-label vào tập huấn luyện. Ngưỡng cao thường giảm coverage nhưng có thể tăng độ chính xác pseudo-label; ngưỡng theo lớp và margin giúp kiểm soát trường hợp khó, nhưng cần calibration và validation. Theo dõi confirmation bias, mất cân bằng lớp, OOD và chất lượng audit qua từng vòng; giữ test độc lập và dừng khi chất lượng không còn cải thiện.
