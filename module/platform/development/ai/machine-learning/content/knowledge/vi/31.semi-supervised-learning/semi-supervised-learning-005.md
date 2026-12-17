# Nhận diện lỗi pseudo-label tự khuếch đại

Trong học bán giám sát (semi-supervised learning), dữ liệu có nhãn thường ít hơn nhiều so với dữ liệu chưa có nhãn. Một cách tận dụng dữ liệu chưa gán nhãn là **self-training**: huấn luyện mô hình ban đầu trên tập có nhãn, dùng mô hình dự đoán nhãn cho các mẫu chưa gán nhãn, chọn những dự đoán đủ tin cậy rồi đưa chúng trở lại tập huấn luyện dưới dạng **pseudo-label**.

Cách làm này có thể cải thiện khả năng khái quát hóa khi pseudo-label đúng và đại diện cho vùng dữ liệu mà mô hình chưa quan sát đủ. Nhưng nếu mô hình tự tin sai, nhãn sai sẽ được dùng như sự thật trong vòng huấn luyện tiếp theo. Mô hình mới có thể học lại chính sai lầm của mình, làm ranh giới quyết định lệch thêm và tạo ra nhiều pseudo-label sai hơn. Hiện tượng đó gọi là **confirmation bias** hoặc **pseudo-label error amplification**.

Trong module AI_MACHINE_LEARNING, bài học này tập trung nhận diện và kiểm soát lỗi tự khuếch đại trong quy trình học bán giám sát. Ta sẽ xem cách lỗi lan qua các vòng self-training, vì sao mất cân bằng lớp và xác suất chưa hiệu chuẩn làm vấn đề nghiêm trọng hơn, cách đặt ngưỡng theo lớp, sàng lọc dữ liệu ngoài phân phối, dùng teacher/student và consistency regularization, đồng thời giữ validation/test độc lập.

Sau bài học, người học có thể:

1. Mô tả vòng lặp self-training và cơ chế confirmation bias.
2. Giải thích cách pseudo-label sai làm khuếch đại lỗi qua nhiều vòng.
3. Phân tích ảnh hưởng của mất cân bằng lớp và độ tin cậy theo từng lớp.
4. Phân biệt confidence cao với xác suất đã hiệu chuẩn và với bằng chứng dữ liệu thuộc phân phối.
5. Chọn ngưỡng pseudo-label theo lớp dựa trên validation có nhãn.
6. Nhận diện pseudo-label nhiễu, mẫu mơ hồ và dữ liệu ngoài phân phối (OOD).
7. Áp dụng quota, giới hạn số lượng, human review và các biện pháp teacher/student phù hợp.
8. Thiết kế validation/test hygiene để tránh rò rỉ nhãn và thông tin tương lai.
9. Theo dõi chất lượng pseudo-label, đặt điều kiện dừng và rollback.
10. Xây dựng workflow Python/scikit-learn để chọn pseudo-label có kiểm soát.

## 1. Pseudo-label và self-training

### 1.1. Dữ liệu có nhãn và chưa có nhãn

Giả sử bài toán phân loại có:

- Tập có nhãn \(L=\{(x_i,y_i)\}\), trong đó nhãn do con người hoặc quy trình đáng tin cậy cung cấp.
- Tập chưa có nhãn \(U=\{u_j\}\), chỉ có đặc trưng đầu vào.
- Bộ phân loại ban đầu \(f_\theta\), được huấn luyện trên L.

Mô hình dự đoán xác suất lớp cho mỗi mẫu chưa có nhãn:

\[
p_\theta(y=c\mid u).
\]

Nhãn dự đoán có xác suất lớn nhất có thể được dùng làm pseudo-label:

\[
\tilde y=\arg\max_c p_\theta(y=c\mid u).
\]

Nếu confidence vượt qua tiêu chí chọn, mẫu được đưa vào tập huấn luyện mở rộng:

\[
L'=L\cup\{(u,\tilde y)\}.
\]

Mô hình được huấn luyện lại trên L'. Quá trình có thể lặp nhiều vòng.

### 1.2. Vòng lặp self-training

```mermaid
flowchart TD
    A["Tập có nhãn L và tập chưa nhãn U"] --> B["Huấn luyện mô hình ban đầu"]
    B --> C["Dự đoán xác suất trên U"]
    C --> D["Kiểm tra confidence, lớp và OOD"]
    D --> E{"Mẫu đủ điều kiện?"}
    E -->|Không| F["Giữ lại trong U"]
    E -->|Có| G["Tạo pseudo-label"]
    G --> H["Audit hoặc human review theo chính sách"]
    H --> I["Bổ sung pseudo-label được chấp nhận vào L"]
    I --> J["Huấn luyện vòng tiếp theo"]
    J --> C
    F --> C
```

Pseudo-label không phải nhãn thật. Nó là dự đoán của một mô hình được dùng như tín hiệu huấn luyện tạm thời. Cần lưu nguồn gốc, confidence, phiên bản mô hình, vòng tạo nhãn và quyết định chấp nhận để có thể kiểm tra hoặc thu hồi.

### 1.3. Hard label và soft label

- **Hard pseudo-label:** gán một lớp cụ thể, ví dụ \(\tilde y=1\).
- **Soft pseudo-label:** dùng cả vector xác suất, ví dụ \((0,08;0,92)\), làm mục tiêu mềm.
- **Confidence-weighted loss:** giảm trọng số của mẫu có confidence thấp.

Soft label hoặc trọng số confidence có thể làm giảm ảnh hưởng của mẫu không chắc chắn, nhưng không tự sửa được xác suất sai hoặc mô hình quá tự tin. Một vector xác suất sai vẫn có thể hướng mô hình theo chiều sai.

## 2. Confirmation bias và lỗi tự khuếch đại

### 2.1. Confirmation bias trong self-training

Confirmation bias xảy ra khi mô hình ưu tiên các dự đoán phù hợp với ranh giới mà nó đã học, rồi dùng chính những dự đoán đó làm bằng chứng củng cố ranh giới. Nếu một vùng dữ liệu bị phân loại sai nhưng confidence cao, mẫu từ vùng đó có thể được thêm vào tập huấn luyện với nhãn sai.

Ở vòng sau, mô hình nhìn thấy nhiều ví dụ mang cùng nhãn sai. Nó có thể dịch chuyển ranh giới quyết định theo hướng củng cố lỗi ban đầu, sau đó gán nhãn sai cho thêm nhiều mẫu lân cận.

### 2.2. Chuỗi khuếch đại lỗi

Một chuỗi điển hình:

1. Tập có nhãn ban đầu nhỏ hoặc không đại diện cho một nhóm dữ liệu.
2. Mô hình dự đoán sai một số mẫu chưa gán nhãn nhưng confidence cao.
3. Các mẫu sai được chấp nhận làm pseudo-label.
4. Mô hình mới học những nhãn sai như dữ liệu huấn luyện.
5. Ranh giới quyết định dịch chuyển hoặc confidence tăng ở vùng sai.
6. Vòng tiếp theo thu nhận thêm mẫu sai, khiến lỗi tích lũy.

```mermaid
flowchart LR
    A["Thiếu dữ liệu có nhãn"] --> B["Dự đoán sai nhưng tự tin"]
    B --> C["Pseudo-label sai được chấp nhận"]
    C --> D["Mô hình học từ nhãn sai"]
    D --> E["Ranh giới và confidence bị lệch"]
    E --> F["Thêm pseudo-label sai"]
    F --> D
```

### 2.3. Vì sao confidence cao không bảo đảm đúng?

Confidence là mức độ mô hình tin vào dự đoán theo phân phối mà nó học được. Nó không phải bằng chứng độc lập rằng nhãn đúng. Mô hình có thể rất tự tin khi:

- Dữ liệu đầu vào nằm ngoài phân phối huấn luyện.
- Một lớp chiếm ưu thế làm mô hình thiên về lớp đó.
- Đặc trưng bị thay đổi hoặc có lỗi tiền xử lý.
- Mô hình bị overfit hoặc xác suất chưa hiệu chuẩn.
- Một vùng quyết định sai được củng cố qua các vòng pseudo-label.

Do đó, lọc theo một ngưỡng confidence duy nhất chỉ là bước sàng lọc ban đầu, không phải bảo đảm chất lượng.

### 2.4. Error amplification khác với nhiễu ngẫu nhiên

Nhãn sai ngẫu nhiên có thể làm tăng variance và giảm chất lượng học. Confirmation bias có thêm cơ chế phản hồi: mô hình tạo ra nhãn sai, rồi dùng nhãn đó để điều chỉnh chính mô hình. Lỗi có thể trở nên có hệ thống và tăng theo vòng lặp thay vì chỉ dao động quanh một mức nhiễu cố định.

## 3. Mất cân bằng lớp và confidence theo lớp

### 3.1. Lớp đa số dễ chiếm pseudo-label pool

Giả sử tập dữ liệu thực có 90% lớp A và 10% lớp B. Một mô hình thiên về A có thể dự đoán phần lớn mẫu chưa gán nhãn thành A. Nếu chọn pseudo-label theo một ngưỡng chung, tập huấn luyện mở rộng có thể chứa rất nhiều A và rất ít B.

Khi mô hình được fit lại, prior lớp và ranh giới quyết định có thể càng nghiêng về A. Lớp B ít được đại diện hơn, khiến recall của B tiếp tục giảm.

### 3.2. Cùng confidence nhưng precision khác nhau

Confidence 0,92 ở lớp A không nhất thiết có cùng xác suất đúng với confidence 0,92 ở lớp B. Khác biệt có thể đến từ:

- Số mẫu có nhãn của mỗi lớp.
- Mức độ chồng lấn giữa các lớp.
- Chất lượng đặc trưng và độ khó của lớp.
- Calibration khác nhau giữa các lớp.
- Tỷ lệ lớp trong tập chưa gán nhãn khác với tập validation.

Vì vậy, cần kiểm tra precision của pseudo-label theo từng lớp, không chỉ precision tổng thể.

### 3.3. Theo dõi phân phối pseudo-label

Ở mỗi vòng, ghi lại:

- Số lượng mẫu được chọn theo từng lớp.
- Tỷ lệ pseudo-label trên toàn bộ pool.
- Confidence trung vị và các phân vị theo lớp.
- Precision được audit theo lớp.
- Số mẫu bị loại vì OOD hoặc không đủ confidence.
- Số mẫu được chọn lặp lại hoặc đổi nhãn qua các vòng.

Một tổng số pseudo-label tăng nhanh không đồng nghĩa mô hình tốt hơn. Nếu gần như tất cả mẫu mới đều thuộc lớp đa số, coverage có thể tăng trong khi lớp thiểu số bị bỏ lại.

## 4. Ngưỡng theo lớp và quota

### 4.1. Ngưỡng confidence chung

Quy tắc đơn giản:

\[
\max_c p_\theta(y=c\mid u)\ge\tau.
\]

Nếu \(\tau=0,95\), chỉ chọn mẫu có xác suất lớp lớn nhất ít nhất 0,95. Quy tắc này dễ triển khai nhưng giả định confidence có ý nghĩa tương tự giữa các lớp.

### 4.2. Ngưỡng riêng cho từng lớp

Có thể đặt \(\tau_c\) theo lớp dự đoán:

\[
\hat c=\arg\max_c p_\theta(c\mid u),
\qquad
p_\theta(\hat c\mid u)\ge\tau_{\hat c}.
\]

Ngưỡng được chọn bằng dữ liệu validation có nhãn, dựa trên mục tiêu precision hoặc chi phí lỗi của từng lớp. Lớp khó hoặc có calibration kém có thể cần ngưỡng cao hơn. Không có quy tắc rằng lớp thiểu số luôn phải dùng ngưỡng thấp hơn; hạ ngưỡng chỉ để tăng số lượng có thể đưa thêm nhiều nhãn sai.

### 4.3. Quota và giới hạn số lượng

Quota có thể giới hạn số pseudo-label được thêm trong một vòng:

- Giới hạn tối đa theo lớp để lớp đa số không lấn át.
- Giới hạn tổng số mẫu mỗi vòng để tránh thay đổi tập huấn luyện quá đột ngột.
- Chỉ thêm một phần nhỏ các mẫu có confidence cao nhất.
- Giữ cân bằng tương đối giữa lớp khi có bằng chứng validation hỗ trợ.

Quota là giới hạn, không phải mục tiêu phải lấp đầy. Nếu một lớp không có mẫu nào đạt ngưỡng chất lượng, không nên hạ ngưỡng hoặc tự tạo pseudo-label chỉ để đạt quota.

### 4.4. Không ép cân bằng giả tạo

Nếu phân phối thực tế vốn mất cân bằng, ép số pseudo-label mỗi lớp bằng nhau có thể làm sai prior. Cần phân biệt:

- **Quota tối đa:** ngăn lớp đa số chiếm toàn bộ batch.
- **Quota tối thiểu:** buộc phải lấy đủ số mẫu, có thể nguy hiểm nếu mẫu không đáng tin.
- **Sampling có trọng số:** điều chỉnh ảnh hưởng trong loss mà không khẳng định thêm nhãn sai là đúng.

Ưu tiên quota tối đa và theo dõi class-wise precision; chỉ dùng mục tiêu tối thiểu khi có đủ bằng chứng rằng các mẫu được chọn đạt chất lượng.

## 5. Calibration: confidence có phản ánh xác suất đúng không?

### 5.1. Khái niệm calibration

Một mô hình được hiệu chuẩn tốt nếu trong nhóm dự đoán có confidence khoảng 0,8, tỷ lệ dự đoán đúng xấp xỉ 80%. Calibration không giống accuracy: mô hình có thể phân loại đúng nhiều mẫu nhưng xác suất vẫn quá tự tin hoặc quá dè dặt.

Ví dụ, nếu 100 dự đoán có confidence quanh 0,95 nhưng chỉ 75 dự đoán đúng, mô hình đang quá tự tin trong vùng đó. Ngưỡng 0,95 sẽ tạo cảm giác an toàn giả.

### 5.2. Phương pháp hiệu chuẩn

Các phương pháp phổ biến:

- **Platt scaling / sigmoid:** học phép biến đổi logistic trên score của mô hình.
- **Isotonic regression:** học ánh xạ đơn điệu linh hoạt hơn, nhưng dễ overfit khi tập calibration nhỏ.
- **Temperature scaling:** điều chỉnh độ sắc của logits bằng một nhiệt độ, thường dùng cho mạng neural.
- **Class-wise calibration:** kiểm tra calibration riêng theo lớp khi dữ liệu và số mẫu đủ lớn.

Calibration phải được fit bằng nhãn đáng tin cậy, tách khỏi tập dùng để huấn luyện pseudo-label nếu có thể. Không dùng pseudo-label của chính mô hình làm ground truth để chứng minh confidence đã hiệu chuẩn.

### 5.3. Đánh giá calibration

Có thể dùng:

- Reliability diagram: so sánh confidence trung bình với accuracy thực nghiệm theo bin.
- Brier score: đo sai số bình phương của xác suất dự đoán.
- Expected Calibration Error (ECE): tổng hợp chênh lệch confidence và accuracy theo bin.
- Calibration theo lớp: xem riêng từng lớp, đặc biệt lớp thiểu số.

ECE phụ thuộc cách chia bin và có thể che khuất sai lệch cục bộ. Nên kết hợp biểu đồ, Brier score và class-wise audit thay vì chỉ dựa vào một con số.

### 5.4. Calibration bị thay đổi sau mỗi vòng

Khi mô hình được huấn luyện lại với pseudo-label, phân phối score có thể thay đổi. Calibration của phiên bản trước không mặc nhiên còn đúng. Cần đánh giá lại trên tập calibration có nhãn sau mỗi lần cập nhật đáng kể, hoặc ít nhất kiểm tra định kỳ trước khi dùng confidence để mở rộng pseudo-label pool.

## 6. Chọn threshold theo mục tiêu chất lượng

### 6.1. Chọn theo precision tối thiểu

Một chính sách có thể đặt mục tiêu precision tối thiểu cho mỗi lớp, ví dụ:

\[
Precision_c(\tau_c)\ge P_{\min,c}.
\]

Với từng lớp c, thử các threshold trên validation và chọn threshold thấp nhất vẫn đạt precision mục tiêu cùng số mẫu tối thiểu. Nếu không có threshold nào đạt yêu cầu, tạm thời không tự động nhận pseudo-label cho lớp đó.

### 6.2. Chọn theo chi phí

Nếu false positive gây hậu quả lớn hơn false negative, cần threshold bảo thủ hơn. Ví dụ, pseudo-label một giao dịch gian lận sai có thể làm mô hình học sai mẫu bình thường; trong bài toán kiểm duyệt, nhãn sai có thể ảnh hưởng người dùng. Chi phí theo lớp có thể khác nhau nên threshold cũng có thể khác.

### 6.3. Độ bất định của precision ước lượng

Precision trên 8 mẫu không đáng tin như precision trên 800 mẫu. Khi chọn threshold, cần đặt min_support, báo cáo khoảng tin cậy hoặc dùng cận dưới tin cậy thay vì chỉ nhìn precision điểm. Nếu validation ít dữ liệu, nên giữ ngưỡng bảo thủ, audit thủ công và thu thập thêm nhãn.

### 6.4. Không chọn threshold trên test

Validation được dùng để chọn threshold, quota, calibration và chính sách pseudo-label. Test chỉ dùng cho đánh giá cuối. Nếu liên tục điều chỉnh threshold sau khi xem test, test đã trở thành một phần của quy trình chọn mô hình và kết quả không còn là đánh giá độc lập.

## 7. Pseudo-label nhiễu, mẫu mơ hồ và dữ liệu OOD

### 7.1. Mẫu gần ranh giới

Một mẫu có xác suất lớp cao nhất 0,51 trong bài toán hai lớp có thể nằm gần ranh giới. Nếu vẫn gán hard label, mô hình có thể học một quyết định mong manh. Những mẫu có entropy cao hoặc margin nhỏ giữa hai lớp nên được giữ lại hoặc chuyển sang review.

Entropy:

\[
H(p)=-\sum_c p_c\log p_c.
\]

Margin có thể đo chênh lệch giữa xác suất lớn nhất và lớn thứ hai. Confidence cao và margin lớn thường là tín hiệu thuận lợi hơn, nhưng vẫn cần calibration và kiểm tra phân phối.

### 7.2. Out-of-distribution (OOD)

Mẫu OOD đến từ phân phối khác với dữ liệu mà mô hình được huấn luyện. Softmax hoặc predict_proba có thể vẫn trả về một lớp với confidence rất cao cho mẫu OOD. Vì thế, confidence threshold không phải bộ phát hiện OOD.

Có thể bổ sung các kiểm tra:
- Ràng buộc nghiệp vụ và kiểm tra schema.
- Khoảng cách trong embedding space tới dữ liệu tham chiếu.
- Mô hình phát hiện outlier hoặc density score.
- Kiểm tra domain/classifier giữa tập nguồn và tập đích.
- Quy tắc loại mẫu có đặc trưng ngoài phạm vi hợp lý.

Các phương pháp OOD cũng có false positive/false negative. Cần đánh giá riêng trên các nhóm OOD đại diện và không xem một detector đơn lẻ là bảo đảm tuyệt đối.

### 7.3. Nhãn nguồn và provenance

Mỗi pseudo-label nên lưu:
- ID mẫu và phiên bản dữ liệu.
- Nhãn dự đoán và vector xác suất.
- Confidence, margin và OOD score nếu có.
- Phiên bản teacher/model và vòng tạo nhãn.
- Threshold, quota và quy tắc chọn.
- Trạng thái audit: tự động chấp nhận, người kiểm tra chấp nhận, từ chối hoặc chưa xem.

Provenance giúp truy ngược một nhóm lỗi về đúng vòng và mô hình đã tạo nhãn.

## 8. Drift và feedback loop

### 8.1. Data drift

Phân phối đặc trưng đầu vào có thể thay đổi theo thời gian, kênh, địa lý, thiết bị hoặc quy trình thu thập. Một threshold đã đạt precision tốt trên validation cũ có thể không còn đáng tin khi dữ liệu mới thay đổi.

### 8.2. Concept drift

Quan hệ giữa đặc trưng và nhãn có thể thay đổi. Ví dụ, một hành vi từng là tín hiệu của lớp B có thể trở nên phổ biến ở lớp A sau khi sản phẩm hoặc chính sách thay đổi. Pseudo-label dựa trên quan hệ cũ có thể sai có hệ thống.

### 8.3. Feedback loop do mô hình tác động dữ liệu

Trong hệ thống gợi ý hoặc kiểm duyệt, mô hình quyết định nội dung nào được hiển thị hoặc sự kiện nào được con người xem xét. Những gì được quan sát về sau chịu ảnh hưởng của chính quyết định đó. Nếu chỉ học từ các mẫu mà mô hình đã chọn, hệ thống có thể bỏ qua vùng dữ liệu ít được hiển thị và tự củng cố thiên lệch.

Cần lưu lại exposure/selection policy, lấy mẫu audit ngẫu nhiên ngoài vùng mô hình ưu tiên và theo dõi nhóm không được chọn. Nếu không, dữ liệu phản hồi có thể không đại diện cho toàn bộ phân phối.

### 8.4. Theo dõi drift

Theo dõi theo thời gian và theo lớp:
- Phân phối feature và embedding.
- Tỷ lệ mẫu được chọn làm pseudo-label.
- Class distribution của pseudo-label.
- Confidence, entropy và margin.
- Tỷ lệ OOD.
- Precision từ mẫu pseudo-label được audit.
- Tỷ lệ đổi nhãn giữa các vòng.
- Metric trên validation có nhãn mới nhất.

## 9. Biện pháp giảm confirmation bias

Không có một biện pháp đơn lẻ loại bỏ hoàn toàn lỗi tự khuếch đại. Nên kết hợp các lớp bảo vệ.

### 9.1. High-confidence threshold

Chỉ chọn mẫu có confidence vượt ngưỡng được kiểm tra trên validation. Dùng ngưỡng theo lớp nếu calibration và precision khác nhau. Tăng ngưỡng thường giảm coverage nhưng có thể tăng precision; cần đo cả hai.

### 9.2. Per-class quota và giới hạn batch

Giới hạn số mẫu mỗi lớp và số mẫu được thêm trong một vòng. Tránh để lớp đa số chiếm gần hết pseudo-label pool. Không ép đủ quota bằng cách lấy mẫu confidence thấp.

### 9.3. Teacher/student

Teacher tạo pseudo-label, student học trên dữ liệu có nhãn và pseudo-label. Có thể dùng hai mô hình có khởi tạo hoặc góc nhìn khác nhau để giảm phụ thuộc vào một dự đoán duy nhất. Tuy nhiên, nếu hai mô hình có cùng dữ liệu, kiến trúc và thiên lệch, chúng có thể cùng sai.

### 9.4. Exponential Moving Average (EMA) teacher

Trong Mean Teacher, teacher thường là trung bình mũ của trọng số student qua thời gian:

\[
\theta_{teacher}\leftarrow
\alpha\theta_{teacher}+(1-\alpha)\theta_{student},
\]

với \(0\le\alpha<1\). EMA làm dự đoán teacher ổn định hơn trước thay đổi nhanh của student. Nó giảm dao động nhưng không tự sửa một bias có hệ thống trong dữ liệu hoặc nhãn.

### 9.5. Augmentation và consistency regularization

Với một mẫu chưa có nhãn, tạo hai phiên bản biến đổi hợp lệ và khuyến khích dự đoán nhất quán. FixMatch là ví dụ kết hợp weak augmentation để tạo pseudo-label và strong augmentation để huấn luyện dự đoán nhất quán.

Augmentation phải bảo toàn nhãn:
- Ảnh: crop, flip hoặc thay đổi màu chỉ khi không làm đổi lớp.
- Văn bản: biến đổi không được đổi ý nghĩa hoặc sắc thái nhãn.
- Dữ liệu bảng: nhiễu nhỏ chỉ phù hợp với biến liên tục có miền giá trị hợp lệ; không làm hỏng mã phân loại hay ràng buộc nghiệp vụ.

Consistency có thể củng cố dự đoán sai nếu teacher sai tự tin. Vì vậy vẫn cần threshold, calibration và OOD gate.

### 9.6. Human review

Ưu tiên review:
- Mẫu confidence cao nhưng thuộc lớp hiếm hoặc vùng OOD đáng ngờ.
- Mẫu có bất đồng giữa teacher và student.
- Mẫu gần ranh giới hoặc có tác động nghiệp vụ lớn.
- Mẫu audit ngẫu nhiên từ từng lớp, kể cả nhóm mô hình không chọn.

Chỉ review các mẫu confidence thấp sẽ không phát hiện được lỗi tự tin sai. Cần audit cả pseudo-label đã được tự động chấp nhận để ước lượng precision thực.

### 9.7. Giữ một tập nhãn sạch

Không đưa validation/calibration/test vào pseudo-label pool. Tập nhãn sạch là điểm tựa để đo calibration, chọn threshold, kiểm tra drift và quyết định rollback. Khi có thể, duy trì một tập audit mới được con người gán nhãn độc lập.

## 10. Validation/test hygiene

### 10.1. Tách vai trò dữ liệu

Một protocol có thể chia dữ liệu có nhãn thành:
- **L_train:** huấn luyện mô hình seed và cập nhật student.
- **L_cal:** hiệu chuẩn xác suất trên nhãn đáng tin cậy.
- **L_val:** chọn threshold, quota, số vòng và chính sách dừng.
- **L_test:** đánh giá cuối cùng, giữ kín cho đến khi khóa quy trình.
- **U_train:** tập chưa gán nhãn được phép dùng trong quá trình self-training.

Các tập này phải được tách theo thời gian, người dùng, nhóm hoặc nguồn dữ liệu phù hợp với cách triển khai để tránh các bản ghi gần trùng lặp lọt qua nhiều partition.

### 10.2. Test không tham gia vòng lặp

Không dùng test để:
- Tạo hoặc chọn pseudo-label.
- Fit calibration.
- Chọn threshold hay quota.
- Chọn OOD cutoff.
- Chọn số vòng hoặc điều kiện dừng.
- Chọn đặc trưng hoặc siêu tham số.

Nếu benchmark có protocol transductive cho phép xem đặc trưng test không nhãn, phải tuyên bố trước, không dùng nhãn test và so sánh với baseline cùng điều kiện. Trong protocol inductive thông thường, giữ cả đặc trưng test ngoài vòng self-training.

### 10.3. Tránh leakage từ preprocessing

Imputer, scaler, feature selection, dimensionality reduction và encoder có tham số học được phải fit trên phần dữ liệu được phép của từng fold. Không tính mean/variance hoặc vocabulary bằng cách âm thầm gộp validation/test nếu protocol không cho phép.

### 10.4. Đánh giá theo lớp

Không chỉ báo cáo accuracy tổng. Cần xem:
- Precision, recall và F1 theo lớp.
- Balanced accuracy và confusion matrix.
- PR AUC cho lớp hiếm khi phù hợp.
- Calibration và Brier score.
- Pseudo-label precision theo lớp từ audit.
- Coverage: tỷ lệ pool được gán nhãn.
- Tỷ lệ OOD bị chấp nhận.

Một mô hình có accuracy cao vẫn có thể làm lớp thiểu số suy giảm mạnh.

## 11. Ví dụ số: ngưỡng chung che giấu lỗi lớp thiểu số

Giả sử dữ liệu có hai lớp A và B, trong đó lớp A chiếm khoảng 90% và B chiếm 10%. Mô hình dự đoán trên một pool gồm 1.000 mẫu chưa gán nhãn. Sau khi audit một tập đại diện, ta quan sát kết quả minh họa sau với ngưỡng confidence chung 0,90:

| Lớp dự đoán | Pseudo-label được chọn | Nhãn đúng khi audit | Nhãn sai | Precision audit |
| --- | ---: | ---: | ---: | ---: |
| A | 180 | 171 | 9 | 95,0% |
| B | 20 | 12 | 8 | 60,0% |
| Tổng | 200 | 183 | 17 | 91,5% |

Precision tổng 91,5% trông khá tốt, nhưng 40% pseudo-label lớp B bị sai. Nếu chỉ xem metric tổng, lỗi lớp thiểu số dễ bị bỏ qua. Khi 8 nhãn B sai được thêm vào train, student có thể học nhầm các đặc trưng của B thành A hoặc ngược lại, tùy chiều sai. Vòng sau có thể củng cố lỗi này.

Giả sử validation có nhãn cho thấy chính sách theo lớp phù hợp hơn:

| Lớp dự đoán | Threshold | Số mẫu được chọn | Nhãn đúng khi audit | Nhãn sai | Precision audit |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 0,92 | 150 | 144 | 6 | 96,0% |
| B | 0,98 | 10 | 9 | 1 | 90,0% |
| Tổng | Theo lớp | 160 | 153 | 7 | 95,6% |

Chính sách thứ hai chọn ít mẫu hơn (160 thay vì 200), nhưng số nhãn sai giảm từ 17 xuống 7 và precision của lớp B tăng từ 60% lên 90%. Đây chỉ là ví dụ minh họa; threshold thật phải được chọn từ validation và precision audit có đủ cỡ mẫu, không lấy các con số này làm ngưỡng mặc định.

Bài học là coverage cao không đồng nghĩa chất lượng cao. Một chính sách pseudo-label nên tối ưu sự cân bằng giữa precision, coverage và rủi ro theo lớp.

## 12. Workflow với scikit-learn SelfTrainingClassifier

scikit-learn cung cấp SelfTrainingClassifier cho quy trình self-training cơ bản. Estimator nền cần hỗ trợ predict_proba. Các mẫu chưa gán nhãn được đánh dấu bằng -1 trong mảng nhãn.

### 12.1. Chuẩn bị dữ liệu

Ví dụ giả định các tập đã được chia đúng protocol trước khi chạy:

- X_labeled_train, y_labeled_train: dữ liệu có nhãn dùng để học.
- X_unlabeled_train: pool chưa có nhãn được phép dùng.
- X_cal, y_cal: tập nhãn sạch cho calibration và kiểm tra.
- X_val, y_val: validation cho lựa chọn chính sách.
- X_test, y_test: test độc lập, chỉ dùng đánh giá cuối.

### 12.2. Huấn luyện self-training với ngưỡng chung

```python
import numpy as np

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.semi_supervised import SelfTrainingClassifier

X_pool = np.vstack([
    X_labeled_train,
    X_unlabeled_train,
])
y_pool = np.concatenate([
    y_labeled_train,
    np.full(len(X_unlabeled_train), -1, dtype=int),
])

base_estimator = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

self_training = SelfTrainingClassifier(
    estimator=base_estimator,
    criterion="threshold",
    threshold=0.95,
    max_iter=10,
    verbose=True,
)

self_training.fit(X_pool, y_pool)

print("Iterations:", self_training.n_iter_)
print("Unlabeled remaining:", np.sum(self_training.transduction_ == -1))
```

Trong ví dụ này, nhãn lớp được mã hóa thành số nguyên và -1 được dành riêng làm dấu hiệu chưa có nhãn theo quy ước của estimator.

Đây là baseline dễ triển khai nhưng dùng một threshold chung. Nó không tự cung cấp quota theo lớp, calibration riêng theo lớp, OOD gate hay human review. Cần kiểm tra phiên bản scikit-learn đang dùng vì tên tham số API có thể khác giữa các phiên bản cũ và mới.

### 12.3. Kiểm tra nhãn đã được gán

SelfTrainingClassifier lưu nhãn chuyển đổi trong transduction_ và vòng mà mẫu được gán trong labeled_iter_. Có thể thống kê số mẫu được thêm theo lớp và vòng, nhưng các thống kê này chỉ mô tả quyết định của mô hình; chúng không chứng minh pseudo-label đúng. Muốn ước lượng precision phải đối chiếu một mẫu audit có nhãn thật độc lập.

## 13. Workflow Python với threshold theo lớp

Khi cần chính sách theo lớp, có thể triển khai vòng lặp có kiểm soát. Ví dụ sau dùng xác suất đã được calibration trên L_cal, threshold được chọn trên L_val và một mặt nạ in-domain do bộ kiểm tra OOD độc lập tạo ra.

### 13.1. Hiệu chuẩn một mô hình đã fit

Ví dụ dưới dùng FrozenEstimator trong scikit-learn phiên bản 1.6 trở lên. Tập calibration phải là nhãn thật và không được dùng để fit student:

```python
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

def calibrate_fitted_model(fitted_model, X_cal, y_cal):
    calibrator = CalibratedClassifierCV(
        estimator=FrozenEstimator(fitted_model),
        method="sigmoid",
    )
    return calibrator.fit(X_cal, y_cal)
```

Nếu dùng phiên bản khác, cần theo tài liệu phiên bản đó để cấu hình calibration cho estimator đã fit. Không fit calibrator bằng pseudo-label rồi diễn giải calibration đó như độ đúng được xác minh độc lập.

### 13.2. Chọn threshold theo precision mục tiêu

Hàm sau chọn threshold thấp nhất đạt precision tối thiểu trên validation, với số mẫu tối thiểu. Nếu một lớp không đạt điều kiện, threshold được đặt ngoài khoảng xác suất hợp lệ để tạm thời không tự động chọn lớp đó:

```python
def choose_class_thresholds(
    probabilities,
    y_true,
    classes,
    min_precision=0.95,
    min_support=20,
):
    y_true = np.asarray(y_true)
    predicted = classes[np.argmax(probabilities, axis=1)]
    thresholds = {}

    for column, class_label in enumerate(classes):
        class_candidates = probabilities[
            predicted == class_label,
            column,
        ]
        candidates = np.sort(np.unique(class_candidates))
        selected_threshold = 1.01

        for threshold in candidates:
            accepted = (
                (predicted == class_label)
                & (probabilities[:, column] >= threshold)
            )
            count = int(accepted.sum())

            if count < min_support:
                continue

            precision = np.mean(y_true[accepted] == class_label)
            if precision >= min_precision:
                selected_threshold = float(threshold)
                break

        thresholds[class_label] = selected_threshold

    return thresholds
```

Đây là quy tắc chọn threshold minh họa. Với validation nhỏ, nên dùng cận dưới khoảng tin cậy cho precision hoặc gộp nhiều temporal folds. Nếu threshold thay đổi mạnh giữa các fold, chính sách chưa ổn định.

### 13.3. Chọn pseudo-label với quota và OOD gate

```python
def select_pseudo_labels(
    probabilities,
    classes,
    thresholds,
    max_per_class,
    in_domain_mask,
):
    predicted = classes[np.argmax(probabilities, axis=1)]
    confidence = np.max(probabilities, axis=1)
    selected = []

    for class_label in classes:
        eligible = (
            (predicted == class_label)
            & (confidence >= thresholds[class_label])
            & in_domain_mask
        )
        indices = np.flatnonzero(eligible)
        order = np.argsort(confidence[indices])[::-1]
        indices = indices[order]

        limit = max_per_class.get(class_label, len(indices))
        selected.extend(indices[:limit])

    selected = np.asarray(sorted(selected), dtype=int)
    return selected, predicted[selected], confidence[selected]
```

in_domain_mask phải đến từ một quy trình kiểm tra OOD riêng, được đánh giá trên dữ liệu phù hợp. Không đặt toàn bộ giá trị True chỉ để làm cho code chạy trong khi hệ thống có nguy cơ nhận dữ liệu ngoài miền.

### 13.4. Vòng lặp cập nhật student

```python
from sklearn.base import clone

student = clone(base_estimator).fit(
    X_labeled_train,
    y_labeled_train,
)

X_labeled_current = np.asarray(X_labeled_train).copy()
y_labeled_current = np.asarray(y_labeled_train).copy()
remaining = np.arange(len(X_unlabeled_train))

for iteration in range(8):
    if len(remaining) == 0:
        print("Stop: unlabeled pool exhausted.")
        break

    calibrated = calibrate_fitted_model(
        student,
        X_cal,
        y_cal,
    )

    validation_probabilities = calibrated.predict_proba(X_val)
    thresholds = choose_class_thresholds(
        validation_probabilities,
        y_val,
        calibrated.classes_,
        min_precision=0.95,
        min_support=20,
    )

    pool_probabilities = calibrated.predict_proba(
        X_unlabeled_train[remaining]
    )

    selected_local, pseudo_y, confidence = select_pseudo_labels(
        pool_probabilities,
        calibrated.classes_,
        thresholds,
        max_per_class={0: 150, 1: 40},
        in_domain_mask=in_domain_mask[remaining],
    )

    if len(selected_local) == 0:
        print("Stop: no candidate passed the selection policy.")
        break

    selected_global = remaining[selected_local]

    X_labeled_current = np.vstack([
        X_labeled_current,
        X_unlabeled_train[selected_global],
    ])
    y_labeled_current = np.concatenate([
        y_labeled_current,
        pseudo_y,
    ])

    remaining = np.setdiff1d(remaining, selected_global)

    student = clone(base_estimator).fit(
        X_labeled_current,
        y_labeled_current,
    )

    print(
        "iteration=", iteration + 1,
        "accepted=", len(selected_global),
        "remaining=", len(remaining),
    )
```

Đây là khung workflow để minh họa cơ chế. Trước khi đưa pseudo-label vào tập huấn luyện thật, có thể chèn bước human review hoặc audit theo lớp và loại các mẫu bị từ chối. Cần lưu pseudo-label cùng provenance, không ghi đè nhãn gốc. Validation được dùng lặp lại để chọn threshold nên cần giới hạn số lần thử hoặc dùng nhiều fold để tránh overfit validation. Test vẫn phải được giữ ngoài toàn bộ vòng lặp.

## 14. Monitoring, stopping và rollback

### 14.1. Theo dõi mỗi vòng

Tạo bảng theo dõi cho từng iteration:

| Nhóm theo dõi | Chỉ số |
| --- | --- |
| Coverage | Số và tỷ lệ mẫu được pseudo-label |
| Class balance | Số pseudo-label từng lớp và tỷ lệ từng lớp |
| Confidence | Median, percentile và histogram theo lớp |
| Quality | Precision audit theo lớp, tỷ lệ nhãn sai |
| Stability | Tỷ lệ đổi nhãn giữa các vòng |
| OOD | Số mẫu OOD bị loại và tỷ lệ OOD lọt qua audit |
| Generalization | Macro F1, balanced accuracy, PR AUC trên validation |
| Calibration | Brier score, ECE và reliability theo lớp |

### 14.2. Điều kiện dừng

Có thể dừng khi:
- Không còn mẫu nào vượt threshold và OOD gate.
- Số mẫu mới quá ít để đáng thêm một vòng.
- Metric validation không cải thiện sau một số vòng đã định trước.
- Precision audit của một lớp giảm dưới mức tối thiểu.
- Tỷ lệ pseudo-label sai hoặc label flip tăng.
- Phân phối pseudo-label lệch quá xa phân phối hợp lý.
- Drift hoặc OOD tăng vượt giới hạn vận hành.

Không nên tiếp tục chỉ vì mỗi vòng vẫn tìm được thêm mẫu. Thêm nhiều nhãn hơn có thể làm chất lượng giảm.

### 14.3. Rollback

Giữ checkpoint của mô hình tốt nhất theo tiêu chí validation đã định trước. Nếu vòng mới làm giảm metric chính, vi phạm precision theo lớp hoặc gây drift bất thường, quay lại checkpoint trước đó và dừng thu nhận pseudo-label theo chính sách hiện tại.

Rollback cần khôi phục đồng bộ:
- Trọng số mô hình.
- Phiên bản calibrator.
- Threshold và quota.
- Tập pseudo-label đã được chấp nhận.
- Feature schema và phiên bản preprocessing.

Không chỉ rollback trọng số trong khi vẫn giữ pseudo-label sai của vòng lỗi cho lần huấn luyện sau.

### 14.4. Audit sau triển khai

Khi nhãn thật đến trễ, lấy mẫu ngẫu nhiên và lấy mẫu phân tầng theo lớp, confidence, OOD score và nguồn dữ liệu. So sánh dự đoán với nhãn thật mới, cập nhật calibration và đánh giá lại threshold. Không chỉ audit các mẫu mà mô hình đã tự tin nhất hoặc những mẫu con người đã chọn theo cảm tính.

## 15. Đánh giá mô hình và chất lượng pseudo-label

### 15.1. Metric phân loại

Báo cáo trên validation/test có nhãn thật:
- Precision, recall và F1 theo lớp.
- Macro F1 để mỗi lớp có trọng số ngang nhau.
- Balanced accuracy khi mất cân bằng lớp.
- Confusion matrix để thấy hướng nhầm lẫn.
- PR AUC cho lớp hiếm khi phù hợp.

Accuracy tổng thể không đủ để phát hiện mô hình bỏ qua lớp thiểu số.

### 15.2. Metric pseudo-label

Trên một mẫu audit được gán nhãn thật, tính:
- Precision của pseudo-label theo lớp.
- Coverage theo lớp.
- Số lượng pseudo-label sai.
- Precision theo dải confidence.
- Precision theo nguồn, thời gian và nhóm OOD.

Không thể tính precision thật trên toàn bộ pool chưa gán nhãn nếu không có nhãn tham chiếu. Hãy lấy mẫu audit đại diện và báo rõ cách lấy mẫu.

### 15.3. Đánh giá calibration

Kiểm tra reliability diagram, Brier score và ECE trên dữ liệu có nhãn độc lập. Đánh giá theo lớp vì calibration tổng thể có thể che khuất xác suất quá tự tin ở lớp thiểu số.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chấp nhận mọi dự đoán confidence cao | Nhãn sai tự tin được đưa vào train | Calibration, threshold theo lớp và audit |
| Dùng một threshold cho mọi lớp | Lớp có calibration kém bị nhận nhiều nhãn sai | Chọn threshold theo lớp trên validation |
| Ép quota tối thiểu cho mọi lớp | Phải nhận cả mẫu không đủ tin cậy | Dùng quota tối đa, không bắt buộc lấp đầy |
| Chỉ nhìn precision tổng | Lỗi lớp thiểu số bị che khuất | Audit và báo cáo precision theo lớp |
| Coi softmax confidence là xác suất đúng | Overconfidence bị nhầm với độ tin cậy | Calibration trên nhãn thật |
| Dùng pseudo-label để fit calibrator | Tự xác nhận nhãn do chính mô hình tạo | Dùng tập calibration sạch, độc lập |
| Bỏ qua OOD | Mẫu ngoài miền có thể được gán lớp rất tự tin | OOD gate độc lập và kiểm tra domain |
| Thêm quá nhiều mẫu trong một vòng | Phân phối train thay đổi đột ngột | Giới hạn batch, quota và theo dõi theo vòng |
| Dùng augmentation đổi nghĩa nhãn | Consistency ép hai nhãn khác nhau thành một | Chỉ dùng biến đổi bảo toàn nhãn |
| Chỉ review mẫu confidence thấp | Bỏ qua lỗi tự tin sai | Audit ngẫu nhiên cả mẫu đã được chọn |
| Dùng test để chọn threshold hoặc dừng | Đánh giá cuối bị leakage | Dùng validation; giữ test độc lập |
| Bỏ qua drift và feedback loop | Chính sách cũ củng cố thiên lệch mới | Theo dõi phân phối, audit và rollback |
| Không lưu provenance | Không truy được nguồn nhãn sai | Lưu model version, confidence, vòng và quyết định |
| Tiếp tục thêm nhãn dù validation giảm | Mô hình suy giảm qua các vòng | Early stopping và checkpoint rollback |

## 17. Bài tập thực hành

### Bài tập 1 — Nhận diện chuỗi confirmation bias

Một mô hình ban đầu có recall thấp với lớp B. Trong vòng đầu, nó dự đoán nhiều mẫu B thành A với confidence 0,97. Các mẫu này được thêm vào train dưới nhãn A.

1. Vì sao confidence 0,97 không chứng minh nhãn A đúng?
2. Điều gì có thể xảy ra với ranh giới quyết định sau khi fit lại?
3. Nêu hai chỉ số theo lớp cần theo dõi.

### Bài tập 2 — Phân tích ngưỡng chung

Một pool có 1.000 mẫu chưa nhãn. Với threshold 0,90, mô hình chọn 180 mẫu lớp A, trong đó 171 đúng; chọn 20 mẫu lớp B, trong đó 12 đúng.

1. Tính precision của A và B.
2. Tính precision tổng.
3. Vì sao precision tổng có thể tạo cảm giác an toàn giả?

### Bài tập 3 — Chọn threshold theo lớp

Validation cho thấy:
- Threshold 0,92 của lớp A chọn 150 mẫu, 144 đúng.
- Threshold 0,98 của lớp B chọn 10 mẫu, 9 đúng.

1. Tính precision của từng lớp.
2. So với chính sách chung ở bài 2, số pseudo-label sai thay đổi thế nào?
3. Đánh đổi chính của chính sách theo lớp là gì?

### Bài tập 4 — Calibration và OOD

Một mẫu có predict_proba = (0,01; 0,99), nhưng embedding nằm rất xa vùng dữ liệu huấn luyện.

1. Vì sao không nên tự động chấp nhận pseudo-label?
2. Calibration có thay thế được OOD detection không?
3. Nêu hai kiểm tra bổ sung phù hợp.

### Bài tập 5 — Validation/test hygiene

Một nhóm dùng test để chọn threshold, chọn số vòng self-training và quyết định dừng vì test F1 bắt đầu giảm.

1. Vì sao đây là leakage?
2. Tập nào nên dùng để chọn threshold và số vòng?
3. Vai trò của test sau khi khóa quy trình là gì?

### Bài tập 6 — Chọn biện pháp bảo vệ

Một lớp thiểu số có ít pseudo-label, precision audit thấp và dữ liệu mới có dấu hiệu drift.

1. Có nên hạ threshold để tăng coverage ngay không?
2. Nêu ba biện pháp nên thực hiện trước vòng tiếp theo.
3. Khi nào cần rollback?

## 18. Đáp án tự đối chiếu

**Bài 1:** Confidence chỉ phản ánh mức tin của mô hình, không chứng minh nhãn đúng. Sau khi fit lại, các mẫu B bị gán nhầm A có thể làm mô hình nghiêng thêm về A và tiếp tục dự đoán sai vùng lân cận. Theo dõi precision/recall theo lớp, confusion matrix, số pseudo-label từng lớp và label flip.

**Bài 2:** Precision A = 171/180 = 95%; precision B = 12/20 = 60%. Precision tổng = 183/200 = 91,5%. Vì lớp A có nhiều mẫu hơn, precision tốt của A che khuất việc 40% pseudo-label B bị sai.

**Bài 3:** Precision A = 144/150 = 96%; precision B = 9/10 = 90%. Chính sách theo lớp có 6 lỗi A và 1 lỗi B, tổng 7 lỗi; chính sách chung có 9 lỗi A và 8 lỗi B, tổng 17 lỗi. Đổi lại, số mẫu được chọn giảm từ 200 xuống 160; coverage thấp hơn nhưng chất lượng theo lớp tốt hơn trong ví dụ.

**Bài 4:** Mẫu có thể là OOD và mô hình vẫn rất tự tin do overconfidence. Calibration chỉ đánh giá độ khớp giữa confidence và accuracy trên phân phối tham chiếu; nó không tự xác định mẫu có thuộc miền dữ liệu hay không. Có thể kiểm tra khoảng cách embedding, detector OOD, domain classifier, schema và ràng buộc nghiệp vụ.

**Bài 5:** Test đã tham gia lựa chọn mô hình nên không còn là đánh giá độc lập. Dùng validation hoặc temporal validation folds để chọn threshold, số vòng và điều kiện dừng. Test chỉ được dùng sau khi khóa toàn bộ chính sách để ước lượng chất lượng cuối cùng.

**Bài 6:** Không nên hạ threshold chỉ để tăng coverage khi precision audit thấp và drift đang xuất hiện. Trước hết kiểm tra dữ liệu và drift, hiệu chuẩn lại bằng nhãn thật mới, tăng threshold hoặc tạm dừng lớp có rủi ro, audit thêm và giới hạn quota. Rollback khi metric validation hoặc precision audit vi phạm ngưỡng, pseudo-label sai tăng hoặc phân phối thay đổi vượt giới hạn.

## 19. Ghi nhớ

Pseudo-label giúp tận dụng dữ liệu chưa gán nhãn, nhưng có thể tự khuếch đại lỗi nếu mô hình tự tin sai và dùng dự đoán của chính mình làm nhãn huấn luyện:

1. **Confirmation bias:** dự đoán sai được đưa vào train và củng cố ranh giới sai.
2. **Class imbalance:** lớp đa số có thể chiếm phần lớn pseudo-label, che khuất lỗi lớp thiểu số.
3. **Class-wise confidence:** cần audit precision và calibration riêng theo lớp.
4. **Threshold và quota:** chọn theo validation, dùng quota tối đa và không ép lấp đầy.
5. **OOD:** confidence cao không chứng minh mẫu thuộc phân phối huấn luyện.
6. **Teacher/student và EMA:** có thể làm quá trình ổn định hơn nhưng không loại bỏ bias có hệ thống.
7. **Consistency augmentation:** chỉ dùng biến đổi bảo toàn nhãn.
8. **Human review:** audit cả mẫu được tự động chấp nhận và mẫu bị từ chối.
9. **Validation/test hygiene:** không dùng test để chọn pseudo-label, calibration, threshold hoặc điều kiện dừng.
10. **Monitoring và rollback:** theo dõi chất lượng theo lớp, drift, provenance và dừng khi chất lượng suy giảm.

Mục tiêu của self-training không phải gán nhãn cho càng nhiều mẫu càng tốt. Mục tiêu là bổ sung những pseudo-label đủ đáng tin để cải thiện mô hình mà vẫn giữ được khả năng kiểm chứng, phát hiện lỗi và quay lại phiên bản an toàn khi cần.

