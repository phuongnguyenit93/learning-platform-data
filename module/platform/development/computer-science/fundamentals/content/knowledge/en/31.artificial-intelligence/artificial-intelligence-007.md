# Khái quát hóa, quá khớp và sai khác phân phối dữ liệu

Một mô hình học máy có thể đạt độ chính xác rất cao trên dữ liệu đã dùng để huấn luyện nhưng lại dự đoán sai khi gặp người dùng mới, thời điểm mới hoặc thiết bị mới. Nguyên nhân có thể xuất phát từ **quá khớp**: mô hình đã học quá sát các ví dụ trong tập huấn luyện. Tuy nhiên, ngay cả một mô hình được đánh giá đúng cách lúc phát triển vẫn có thể giảm chất lượng sau triển khai vì **phân phối dữ liệu thực tế đã thay đổi**.

Ba khái niệm cần phân biệt:

- **Khái quát hóa (generalization):** khả năng áp dụng quy luật học được cho các trường hợp chưa từng thấy, trong điều kiện đánh giá được xác định rõ.
- **Quá khớp (overfitting):** mô hình phù hợp quá mức với đặc điểm riêng, nhiễu hoặc sự trùng lặp của dữ liệu huấn luyện, nên sai số ngoài tập huấn luyện lớn hơn kỳ vọng.
- **Sai khác phân phối dữ liệu (distribution shift):** dữ liệu tại nơi hoặc thời điểm sử dụng có phân phối khác dữ liệu dùng để phát triển hay đánh giá mô hình.

Đây là chủ đề trung tâm của **trí tuệ nhân tạo**, đồng thời gắn với tư duy tính toán, biểu diễn thông tin, xác suất, thuật toán tối ưu, độ phức tạp, cơ sở dữ liệu và cách vận hành một chương trình trong môi trường thực.

**Sau bài học, bạn có thể:**

1. Định nghĩa rõ hiệu năng trên tập huấn luyện, tập đánh giá và phân phối triển khai.
2. Phân biệt học thiếu, học phù hợp và quá khớp; đọc được dấu hiệu từ đường cong học.
3. Chia dữ liệu và thiết kế quy trình huấn luyện để tránh rò rỉ thông tin.
4. Phân biệt thay đổi dữ liệu đầu vào, tỷ lệ nhãn và quan hệ giữa đầu vào với nhãn.
5. Đề xuất cách phát hiện, phân tích nguyên nhân và phản ứng khi mô hình giảm chất lượng sau triển khai.

## 1. Khái quát hóa: từ các ví dụ đã thấy đến trường hợp chưa thấy

### 1.1. Mô hình học điều gì?

Xét mô hình phân loại email thành `spam` và `không spam`. Mỗi email được biến thành một vector đặc trưng `x` (ví dụ: tần suất một số từ, thông tin tiêu đề, số đường liên kết), kèm nhãn đúng `y`. Tập huấn luyện là:

\[
D_{\text{train}}=\{(x_1,y_1),\ldots,(x_n,y_n)\}.
\]

Thuật toán học máy chọn tham số `\theta` để tạo hàm dự đoán `f_\theta(x)`. Một cách thông dụng là giảm **rủi ro thực nghiệm**, tức trung bình hàm mất mát trên dữ liệu đã thu thập:

\[
\widehat{R}_{\text{train}}(\theta)
=\frac{1}{n}\sum_{i=1}^{n}\ell(f_\theta(x_i),y_i).
\]

Hàm mất mát `\ell` đo mức sai của một dự đoán. Với hồi quy có thể dùng bình phương sai số, còn với phân loại xác suất thường dùng cross-entropy. Việc giảm hàm mất mát là **bài toán tối ưu**; thuật toán như gradient descent chỉ tìm tham số trên dữ liệu được cung cấp, không tự bảo đảm dự đoán đúng với thế giới bên ngoài.

Điều ta thực sự cần là hiệu năng trên **phân phối mục tiêu** `P_{\text{target}}(X,Y)`:

\[
R_{\text{target}}(\theta)
=\mathbb{E}_{(X,Y)\sim P_{\text{target}}}
\left[\ell(f_\theta(X),Y)\right].
\]

Trong thực tế không biết chính xác kỳ vọng này, nên phải **ước lượng bằng dữ liệu độc lập, đại diện cho mục đích sử dụng**. Nói rằng mô hình “khái quát tốt” luôn gắn với một phạm vi: loại người dùng nào, thiết bị nào, giai đoạn nào và điều kiện nào.

### 1.2. Khoảng cách khái quát hóa

Khi tập kiểm tra độc lập và đến từ cùng một phân phối như tập huấn luyện, ta có thể quan sát một đại lượng mô tả:

\[
\text{Generalization gap}
\approx \widehat{R}_{\text{test}}-\widehat{R}_{\text{train}}.
\]

Nếu dùng **hàm mất mát** (càng thấp càng tốt), khoảng cách dương lớn có thể là dấu hiệu quá khớp. Nếu dùng **độ chính xác** (càng cao càng tốt), người ta thường so sánh theo chiều ngược lại: `Accuracy_{\text{train}}-Accuracy_{\text{test}}`.

Đây chỉ là **ước lượng**, không phải đại lượng bất biến: nó phụ thuộc cách chọn mẫu, kích thước tập, nhiễu nhãn và phép đo. Một lần đo với vài chục ví dụ có thể dao động mạnh. Hơn nữa, khoảng cách nhỏ không nhất thiết có nghĩa mô hình tốt: nếu cả huấn luyện và kiểm tra đều rất kém, mô hình có thể đang **học thiếu**.

### 1.3. Ba tập dữ liệu có vai trò khác nhau

| Tập | Mục đích | Có dùng để cập nhật mô hình hoặc chọn cấu hình? |
|---|---|---|
| **Train** | Học tham số mô hình, thống kê tiền xử lý và cách biểu diễn đặc trưng | Có |
| **Validation** | Chọn siêu tham số, kiến trúc, ngưỡng quyết định và thời điểm dừng | Có thể dùng để **chọn**, nhưng tránh coi đó là đánh giá cuối cùng |
| **Test** | Ước lượng chất lượng cuối cùng của quy trình đã được chốt | Không dùng để tiếp tục điều chỉnh mô hình |

Một lỗi thường gặp là thử hàng chục biến thể trên test rồi báo cáo kết quả cao nhất. Khi đó test đã trở thành một tập dùng để **lựa chọn**, khiến ước lượng bị lạc quan. Nếu tiếp tục tinh chỉnh nhiều lần theo test, cần một tập kiểm tra cuối cùng thực sự độc lập hoặc quy trình đánh giá mới.

**Giả định cùng phân phối (IID)** thường xuất hiện trong lý thuyết học máy: các ví dụ được lấy độc lập và cùng phân phối. Tuy nhiên, dữ liệu từ một người dùng, một thiết bị, một doanh nghiệp hay nhiều thời điểm liên tiếp có thể liên quan với nhau, vi phạm giả định độc lập. Khi đó việc chia ngẫu nhiên theo từng dòng có thể làm kết quả trở nên quá lạc quan.

## 2. Học thiếu, học phù hợp và quá khớp

Ví dụ: dự đoán mức tiêu thụ điện của tòa nhà theo nhiệt độ, số người và thời điểm.

- **Học thiếu (underfitting):** mô hình chỉ dùng một giá trị trung bình, bỏ qua quy luật quan trọng; sai số cao ngay cả trên train.
- **Học phù hợp:** mô hình nắm được quan hệ có ích giữa nhiệt độ, mức sử dụng tòa nhà và điện năng; sai số trên train và dữ liệu mới đều hợp lý.
- **Quá khớp:** mô hình ghi nhớ các ngày bất thường, mã thiết bị riêng hoặc nhiễu đo; điểm train rất đẹp nhưng sai số trên ngày mới lớn.

| Tình huống minh họa | Accuracy trên train | Accuracy trên validation | Cách diễn giải ban đầu |
|---|---:|---:|---|
| Mô hình A | 63% | 61% | Có thể học thiếu nếu bài toán có thể đạt tốt hơn |
| Mô hình B | 91% | 88% | Khoảng cách tương đối nhỏ, chất lượng khá |
| Mô hình C | 99% | 70% | Dấu hiệu quá khớp hoặc lỗi trong thiết kế đánh giá |
| Mô hình D | 98% | 97% | Rất tốt trên phép chia hiện tại, **chưa** bảo đảm sẽ tốt sau triển khai |

Các con số chỉ minh họa. Muốn kết luận, còn phải biết dữ liệu có cân bằng nhãn không, validation có đại diện không, có rò rỉ dữ liệu không và mức bất định của phép đo.

### 2.1. Đường cong học gợi ý điều gì?

Một cách phân tích là theo dõi loss trên train và validation qua các epoch:

| Giai đoạn | Training loss | Validation loss | Diễn giải |
|---|---:|---:|---|
| Đầu | 0,90 | 0,94 | Mô hình còn học kém |
| Giữa | 0,48 | 0,52 | Cả hai cùng giảm |
| Gần tốt nhất | 0,32 | 0,40 | Validation đang tốt |
| Về sau | 0,18 | 0,58 | Train tiếp tục cải thiện nhưng validation xấu đi |

Khi train loss tiếp tục giảm còn validation loss bắt đầu tăng một cách nhất quán, đó là **dấu hiệu quá khớp theo thời gian huấn luyện**. Có thể dùng **early stopping**: chọn checkpoint ở thời điểm validation tốt nhất, với một chính sách dừng được định trước.

Không nên phán đoán chỉ từ một epoch nhiễu; cần nhìn xu hướng, kích thước tập validation và độ ổn định giữa các lần chạy. Cũng không nên nhầm **loss** với **accuracy**: loss đo cả độ tự tin của dự đoán, còn accuracy chỉ xét nhãn cuối cùng.

### 2.2. Vì sao mô hình quá khớp?

Một số nguồn gốc phổ biến:

1. **Mô hình quá linh hoạt so với dữ liệu hiện có.** Cây quyết định sâu có thể chia đến những nhóm chỉ chứa một vài mẫu; mạng lớn có nhiều khả năng ghi nhớ.
2. **Dữ liệu ít, nhiều nhiễu hoặc nhãn sai.** Mô hình học cả những chi tiết ngẫu nhiên.
3. **Đặc trưng không ổn định.** Ví dụ ID của chiến dịch tương quan với nhãn trong quá khứ nhưng không phản ánh cơ chế cần dự đoán.
4. **Huấn luyện quá lâu** mà không kiểm soát kết quả trên validation.
5. **Chọn thử quá nhiều mô hình trên cùng validation.** Các quyết định lặp lại có thể phù hợp quá mức với chính tập validation.
6. **Rò rỉ dữ liệu.** Thông tin không được phép xuất hiện tại thời điểm dự đoán lọt vào mô hình, tạo điểm số cao giả tạo.

**Năng lực mô hình lớn không tự động đồng nghĩa quá khớp.** Hiện tượng phụ thuộc kiến trúc, thuật toán tối ưu, regularization, lượng và chất dữ liệu. Vì vậy nên kiểm chứng bằng dữ liệu độc lập thay vì quyết định dựa vào số tham số của mô hình.

### 2.3. Bias–variance: cách nhìn hữu ích, nhưng có giới hạn

Trong hồi quy bình phương sai số dưới các giả định cổ điển, sai số kỳ vọng có thể phân tích thành các phần liên quan đến:

\[
\text{Expected error}
=\text{Bias}^2+\text{Variance}+\text{Irreducible noise}.
\]

- **Bias cao:** mô hình có xu hướng dự đoán lệch có hệ thống vì giả định quá đơn giản.
- **Variance cao:** dự đoán nhạy mạnh với thay đổi trong tập huấn luyện.
- **Nhiễu không thể loại bỏ:** thông tin quan sát được không xác định hoàn toàn kết quả.

Mô hình thiếu linh hoạt thường liên quan bias cao; mô hình quá khớp có thể liên quan variance cao. Tuy nhiên, đây là cách diễn giải **dưới các giả định cụ thể**, không phải một phương trình áp dụng nguyên xi cho mọi mô hình, mọi hàm mất mát hay mọi chế độ huấn luyện hiện đại.

## 3. Cách cải thiện khả năng khái quát hóa

Một giải pháp tốt cần phù hợp nguyên nhân. Ví dụ, tăng độ phức tạp có thể giúp học thiếu nhưng làm tình trạng quá khớp nặng thêm; thêm regularization có thể giúp quá khớp nhưng gây học thiếu.

| Biện pháp | Ý tưởng | Điều cần thận trọng |
|---|---|---|
| Thu thập thêm dữ liệu **đúng đối tượng** | Giảm phụ thuộc vào các ví dụ riêng lẻ | Nhiều bản ghi trùng lặp không tương đương nhiều thông tin độc lập |
| Regularization như L2/L1 | Phạt hoặc hạn chế một số dạng độ phức tạp của tham số | Phải chọn hệ số bằng validation; quá mạnh có thể học thiếu |
| Early stopping | Ngừng huấn luyện khi validation không còn cải thiện | Validation phải độc lập và theo dõi nhất quán |
| Giảm độ sâu cây, giảm số đặc trưng không cần thiết | Hạn chế sự phù hợp với nhiễu | Có thể làm mất tín hiệu có ích |
| Data augmentation | Tạo biến thể bảo toàn nhãn theo giả định của miền | Biến đổi sai có thể làm nhãn trở nên không còn đúng |
| Cross-validation phù hợp | Ước lượng độ ổn định trên nhiều phép chia | Phải giữ nhóm/thời gian; CV không tự sửa sai khác với môi trường triển khai |
| Dọn nhãn, kiểm tra dữ liệu | Loại lỗi nhãn và lỗi xử lý | Không được “dọn” chỉ dựa vào nhãn test để nâng điểm |
| Điều chỉnh mô hình và mục tiêu | Chọn loss/metric đúng với bài toán | Accuracy cao chưa chắc tốt với lớp hiếm hoặc chi phí lỗi bất đối xứng |

Ví dụ với phân loại gian lận chỉ có `1%` giao dịch gian lận: mô hình luôn dự đoán “không gian lận” đạt **99% accuracy** nhưng bỏ sót toàn bộ giao dịch gian lận. Cần xem thêm **precision, recall, F1, PR-AUC**, ma trận nhầm lẫn và chi phí của false positive/false negative. Nếu dùng xác suất để ra quyết định, có thể cần kiểm tra **calibration**: trong nhóm dự đoán xác suất `0,8`, sự kiện có thực sự xảy ra gần `80%` hay không.

## 4. Rò rỉ dữ liệu: một nguồn kết quả tốt giả tạo

**Data leakage** xảy ra khi quá trình học hoặc đánh giá được tiếp cận thông tin không hợp lệ với nhiệm vụ dự đoán thực tế.

Có ít nhất ba dạng rất thường gặp:

**Rò rỉ từ tương lai.** Dự đoán khách hàng có hủy dịch vụ trong 30 ngày tới nhưng dùng đặc trưng “ngày hoàn tất hủy”, chỉ tồn tại sau khi sự kiện diễn ra. Mô hình có thể đoán rất đúng trong tập dữ liệu lịch sử, nhưng không thể sử dụng đặc trưng đó ở thời điểm dự đoán.

**Rò rỉ giữa các tập dữ liệu.** Các bản sao gần giống của cùng một ảnh hoặc nhiều bản ghi của cùng bệnh nhân xuất hiện cả train và test. Điểm test lúc này có thể phản ánh khả năng nhận ra đối tượng quen thuộc thay vì khái quát sang đối tượng mới.

**Rò rỉ trong tiền xử lý.** Tính trung bình và độ lệch chuẩn để chuẩn hóa **trên toàn bộ dữ liệu** trước khi chia train/test, hoặc chọn đặc trưng dựa vào tương quan với nhãn trên toàn bộ tập. Như vậy, thông tin của test đã ảnh hưởng quy trình học.

Ví dụ cần tránh:

~~~python
# SAI: scaler đã học thống kê cả từ tập sẽ dùng để kiểm tra.
X_scaled = scaler.fit_transform(X_all)
X_train, X_test = split(X_scaled)

# ĐÚNG VỀ NGUYÊN TẮC: tách trước, chỉ fit trên train.
X_train, X_test = split(X_all)
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)
~~~

Đoạn trên là **mã giả**: `split` và `scaler` phải được định nghĩa khi triển khai. Trong Python thực tế, nên dùng `Pipeline` để các bước tiền xử lý được fit **bên trong từng lần huấn luyện hoặc từng fold**. Với các phép biến đổi có dùng nhãn (ví dụ target encoding), phải thiết kế cẩn thận để không sử dụng nhãn của chính hàng đang cần dự đoán.

Rò rỉ dữ liệu có thể làm kết quả trông giống quá khớp hoặc thậm chí che giấu quá khớp bằng một điểm test rất cao. Trước khi tối ưu mô hình, hãy xác minh **điều gì có thể biết ở thời điểm dự đoán**.

## 5. Sai khác phân phối: khi môi trường sử dụng không còn giống dữ liệu phát triển

Giả sử mô hình đã được đánh giá đúng, các tập tách độc lập và kết quả kiểm tra rất tốt. Khi hệ thống triển khai cho khu vực khác hoặc sau vài tháng, dữ liệu có thể thay đổi.

Ta phân biệt:

- `P_{\text{train}}(X,Y)`: phân phối sinh ra dữ liệu huấn luyện.
- `P_{\text{test}}(X,Y)`: phân phối của tập kiểm tra được dùng để đánh giá.
- `P_{\text{target}}(X,Y)`: phân phối của tình huống thực tế cần phục vụ.

**Sai khác phân phối** là khi `P_{\text{target}}(X,Y)` khác đáng kể `P_{\text{train}}(X,Y)` ở khía cạnh ảnh hưởng nhiệm vụ. Lưu ý: ngay cả nếu `P_{\text{train}}` và `P_{\text{test}}` giống nhau, điều đó không chứng minh chúng giống `P_{\text{target}}`.

Hai cách phân tích một phân phối chung là:

\[
P(X,Y)=P(Y\mid X)P(X)=P(X\mid Y)P(Y).
\]

Từ đó nhận diện các dạng thay đổi:

| Dạng | Thành phần thay đổi | Ví dụ | Giải thích quan trọng |
|---|---|---|---|
| **Covariate shift** | `P(X)` thay đổi, giả định `P(Y\mid X)` giữ nguyên | Tỷ lệ người dùng điện thoại tăng, nhưng quan hệ giữa từng đặc trưng và nhãn vẫn giữ | Cùng một mô hình có thể gặp nhiều dữ liệu thuộc các vùng đặc trưng khác trước |
| **Label/prior shift** | `P(Y)` thay đổi, thường giả định `P(X\mid Y)` giữ nguyên | Tỷ lệ email spam tăng trong khi đặc trưng của từng lớp tương đối ổn định | Cần xem lại tỷ lệ lớp, calibration và ngưỡng quyết định |
| **Concept shift/drift** | `P(Y\mid X)` thay đổi | Hành vi lừa đảo thay đổi: cùng một mẫu hành vi giờ có nguy cơ khác | Quan hệ mà mô hình đã học có thể không còn đúng |
| **Out-of-distribution (OOD)** | Đầu vào nằm ngoài hoặc rất ít được đại diện trong dữ liệu học | Hệ thống đọc ảnh từ loại cảm biến hoàn toàn mới | Có thể thiếu cơ sở để suy luận hoặc ước lượng rủi ro |

Các nhãn phân loại trên mô tả những **giả định cụ thể**, không phải nhóm luôn tách biệt. Thực tế `P(X)`, `P(Y)` và `P(Y\mid X)` có thể cùng thay đổi. “Data drift” thường là cách nói rộng về thay đổi thống kê đầu vào; “concept drift” nhấn mạnh thay đổi quan hệ dự đoán. Không nên mặc định bất cứ thay đổi của `P(X)` nào cũng làm accuracy giảm, hoặc mọi giảm accuracy đều do distribution shift.

### 5.1. Ví dụ số: cùng hiệu năng từng nhóm, hiệu năng tổng thể vẫn giảm

Một mô hình phân loại hoạt động trên **máy tính để bàn** và **điện thoại**. Giả sử accuracy trên mỗi nhóm giữ nguyên ở hai giai đoạn:

- Máy tính để bàn: `95%`.
- Điện thoại: `70%`.

Nhưng tỷ lệ người dùng theo thiết bị thay đổi:

| Giai đoạn | Tỷ lệ máy tính | Tỷ lệ điện thoại | Accuracy chung |
|---|---:|---:|---:|
| Lúc đánh giá | 90% | 10% | `0,9 × 95% + 0,1 × 70% = 92,5%` |
| Sau triển khai | 40% | 60% | `0,4 × 95% + 0,6 × 70% = 80,0%` |

Hiệu năng từng nhóm **không đổi** trong ví dụ này, nhưng accuracy chung giảm từ **92,5% xuống 80,0%** vì tỷ lệ các nhóm thay đổi. Điều này cho thấy vì sao báo cáo một con số tổng hợp có thể bỏ qua vấn đề: mô hình vốn yếu trên điện thoại và tác động của điểm yếu ấy tăng lên khi nhóm này chiếm tỷ trọng lớn.

Đây là ví dụ về **thay đổi thành phần quần thể**. Chỉ từ bảng trên, chưa đủ để kết luận `P(Y\mid X)` có giữ nguyên với *mọi đặc trưng* hay không; để khẳng định covariate shift theo định nghĩa đầy đủ, cần kiểm tra giả định đó. Sự phân rã theo nhóm giúp **định vị vấn đề**, không tự nhận diện được toàn bộ cơ chế phân phối.

### 5.2. Sai khác phân phối khác quá khớp như thế nào?

| Câu hỏi | Quá khớp | Sai khác phân phối |
|---|---|---|
| Dấu hiệu điển hình | Train tốt, validation/test độc lập cùng bối cảnh kém | Test thời điểm phát triển tốt, chất lượng trên bối cảnh triển khai có thể giảm |
| Nguyên nhân trực tiếp | Mô hình học cả nhiễu và chi tiết riêng của dữ liệu phát triển | Dữ liệu hoặc mối quan hệ sinh nhãn của môi trường mới thay đổi |
| Cách phát hiện | So sánh train/validation, learning curve, phân tích rò rỉ | So sánh các giai đoạn, phân nhóm và theo dõi hiệu năng có nhãn |
| Hướng xử lý | Thêm dữ liệu phù hợp, regularization, đơn giản hóa, đánh giá đúng | Cập nhật dữ liệu đại diện, hiệu chỉnh, tái huấn luyện hoặc thay đổi chính sách |

Hai vấn đề có thể xuất hiện **đồng thời**. Chẳng hạn mô hình ghi nhớ các mã chiến dịch trong train và còn gặp các loại chiến dịch hoàn toàn mới khi triển khai.

## 6. Thiết kế đánh giá phản ánh nơi mô hình sẽ hoạt động

### 6.1. Chọn phép chia theo bản chất bài toán

| Tình huống triển khai | Cách chia dữ liệu phù hợp | Điều phải phòng tránh |
|---|---|---|
| Phân loại các mẫu độc lập trong cùng quần thể | Chia ngẫu nhiên, có thể stratify theo nhãn | Trùng lặp, lệch nhóm hiếm |
| Dự đoán tương lai từ lịch sử | Chia **theo thời gian**, train ở quá khứ, test ở tương lai | Để dữ liệu tương lai lọt vào tính đặc trưng quá khứ |
| Dự đoán cho **người dùng/bệnh nhân mới** | Chia theo **nhóm đối tượng**, một nhóm không xuất hiện ở cả train và test | Nhiều bản ghi một đối tượng rơi sang các tập khác nhau |
| Nhận diện thiết bị hay địa điểm chưa gặp | Giữ lại một số thiết bị/địa điểm làm test | Chỉ đánh giá trên những thiết bị quen thuộc |
| Dữ liệu rất ít, cần chọn siêu tham số | Cross-validation với cách nhóm/chia thời gian hợp lý; có thể nested CV | Tối ưu nhiều lần trên cùng fold rồi báo cáo như test độc lập |

Phép chia dữ liệu là một **mô hình thu nhỏ của tình huống triển khai**. Nếu ngày mai sẽ dự đoán trên người dùng cũ thì đánh giá theo người dùng mới có thể đo một năng lực khác; nếu mục tiêu là người dùng mới, chia ngẫu nhiên từng bản ghi là sai trọng tâm.

### 6.2. Pipeline Python: tách theo thời gian trước khi chuẩn hóa

Ví dụ dưới đây tạo dữ liệu giả lập theo thứ tự thời gian, có thay đổi phân phối đặc trưng về giai đoạn sau. `Pipeline` bảo đảm `StandardScaler` chỉ được fit trên tập huấn luyện trong quá trình `fit`. Thư viện cần có: `numpy` và `scikit-learn`.

~~~python
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score

rng = np.random.default_rng(42)
n = 600
time_index = np.arange(n)

# 2 đặc trưng; phân phối X thay đổi từ thời điểm 400.
X = rng.normal(size=(n, 2))
X[time_index >= 400, 0] += 1.0

# Quy luật tạo nhãn trong mô phỏng này được giữ nguyên.
score = 1.5 * X[:, 0] - 1.0 * X[:, 1] - 0.3
probability = 1 / (1 + np.exp(-score))
y = rng.binomial(1, probability)

# Dữ liệu đã theo thứ tự thời gian: 350 train, 125 val, 125 test.
train_end, val_end = 350, 475
X_train, y_train = X[:train_end], y[:train_end]
X_val, y_val = X[train_end:val_end], y[train_end:val_end]
X_test, y_test = X[val_end:], y[val_end:]

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=1000, random_state=42),
)
model.fit(X_train, y_train)

val_prediction = model.predict(X_val)
test_prediction = model.predict(X_test)

print(
    "Validation balanced accuracy:",
    round(balanced_accuracy_score(y_val, val_prediction), 3),
)
print(
    "Test balanced accuracy:",
    round(balanced_accuracy_score(y_test, test_prediction), 3),
)
~~~

**Điểm cần hiểu trong ví dụ:**

- Mô hình học trên các dòng `0–349`, đánh giá phát triển trên `350–474`, rồi kiểm tra trên `475–599`. Không dùng dữ liệu tương lai để fit bộ chuẩn hóa.
- Từ thời điểm `400`, đặc trưng thứ nhất thay đổi phân phối. Quy luật sinh nhãn `P(Y\mid X)` trong mô phỏng được giữ nguyên, nhưng các điểm sau đó xuất hiện ở vùng đặc trưng khác trước.
- `Balanced accuracy` lấy trung bình recall trên các lớp, hữu ích khi tỷ lệ nhãn có thể thay đổi. Chỉ số này không thay thế việc phân tích precision, recall, tỷ lệ lớp và chi phí lỗi.
- Ví dụ giữ nguyên cấu hình để minh họa tách dữ liệu. Trong dự án thực, các lựa chọn về mô hình và ngưỡng chỉ nên thực hiện trên train/validation; **test cuối cùng được dùng sau khi đã chốt**.
- Một lần chia thời gian đơn lẻ chỉ cho một ước lượng. **Rolling/forward validation** trên nhiều cửa sổ thời gian giúp kiểm tra tính ổn định hơn; cần tránh chồng lấn giữa cửa sổ đặc trưng và nhãn tương lai nếu nhãn có độ trễ.

Mã mô phỏng giúp hiểu phương pháp, không phải bằng chứng rằng mỗi lần thay đổi `P(X)` chắc chắn dẫn đến giảm độ chính xác.

### 6.3. Đánh giá nhiều chiều, kể cả độ bất định

Khi so sánh mô hình, cần chọn chỉ số theo nhiệm vụ:

- **Phân loại:** precision, recall, F1, ROC-AUC hoặc PR-AUC; các chỉ số không hoàn toàn thay thế nhau.
- **Hồi quy:** MAE, RMSE hoặc hàm mất mát đặc thù cho bài toán.
- **Dự đoán xác suất:** log loss, Brier score và biểu đồ calibration.
- **Hệ thống sử dụng thật:** chi phí sai dự đoán, độ trễ, bộ nhớ, tỷ lệ phản hồi thành công và chất lượng theo nhóm đối tượng.

Báo cáo nên có **kích thước mẫu** và mức bất định, ví dụ khoảng tin cậy nếu phương pháp ước lượng phù hợp. Accuracy `95%` trên `20` ví dụ có ý nghĩa khác hẳn `95%` trên `200.000` ví dụ. Với dữ liệu theo nhóm hoặc thời gian, cách tính khoảng tin cậy phải xét sự phụ thuộc; bootstrap ngẫu nhiên từng hàng có thể đánh giá quá thấp độ bất định.

## 7. Theo dõi sai khác phân phối sau triển khai

Trong hệ thống thực, đầu vào đi qua nhiều thành phần: trình duyệt hoặc thiết bị gửi dữ liệu qua mạng, dịch vụ xử lý đặc trưng, cơ sở dữ liệu lưu lịch sử, mô hình dự đoán và chương trình ra quyết định. Một thay đổi kỹ thuật ở bất kỳ bước nào cũng có thể làm chất lượng giảm.

### 7.1. Theo dõi nhiều lớp tín hiệu

| Lớp theo dõi | Tín hiệu ví dụ | Ý nghĩa và giới hạn |
|---|---|---|
| **Chất lượng dữ liệu** | Kiểu dữ liệu, schema, tỷ lệ null, giá trị ngoài miền, bản ghi trùng | Bắt lỗi pipeline trước khi phân tích mô hình |
| **Thống kê đầu vào** | Tỷ lệ thiết bị, trung bình, phân vị, phân phối biến phân loại | Phát hiện thay đổi `P(X)` quan sát được |
| **Đầu ra mô hình** | Tỷ lệ các nhãn dự đoán, phân phối điểm số, độ tự tin | Cho tín hiệu sớm nhưng **không** chứng minh chất lượng thực |
| **Chất lượng có nhãn** | Recall, false positive rate, MAE, calibration theo thời gian/nhóm | Cần nhãn thực đáng tin, có thể đến muộn |
| **Vận hành** | Độ trễ, lỗi dịch vụ, phiên bản mô hình/đặc trưng, loại thiết bị | Loại trừ nguyên nhân kỹ thuật không thuộc học máy |

Có thể đo khác biệt phân phối bằng những phép kiểm tra như **Kolmogorov–Smirnov** cho biến số, **chi-square** cho bảng tần suất phù hợp hoặc chỉ số **Population Stability Index (PSI)** trên các khoảng giá trị. Các thước đo như **Jensen–Shannon divergence** hay **Wasserstein distance** cũng có thể hữu ích tùy kiểu dữ liệu.

Không có ngưỡng chung kiểu “PSI trên một mức cố định thì chắc chắn phải tái huấn luyện” áp dụng được cho mọi lĩnh vực. Độ nhạy của phép đo còn phụ thuộc cỡ mẫu, cách chia bins, tương quan giữa đặc trưng, mức nhiễu, nhiều phép kiểm định và hậu quả của sự thay đổi. Một thay đổi lớn ở đặc trưng vô ích có thể không làm giảm chất lượng, trong khi thay đổi nhỏ ở đặc trưng quyết định có thể rất quan trọng.

### 7.2. Nhãn có thể đến muộn

Với dự đoán khách hàng có rời dịch vụ trong 30 ngày, **hôm nay chưa biết nhãn đúng** của dự đoán mới. Vì vậy có hai nhịp theo dõi:

1. **Ngay khi dự đoán:** quan sát độ đầy đủ của dữ liệu, phiên bản pipeline, phân phối đặc trưng/điểm số và lỗi kỹ thuật.
2. **Khi nhãn đến hạn:** đo chất lượng thực tế trên các dự đoán đã đủ thời gian quan sát, tách theo thời điểm đưa ra dự đoán, nhóm người dùng và phiên bản mô hình.

Nếu chỉ nhìn tỷ lệ dự đoán “rời dịch vụ” rồi suy ra mô hình đang đúng hoặc sai, ta đã nhầm **phân phối đầu ra dự đoán** với **độ chính xác được kiểm chứng**.

### 7.3. Quy trình điều tra khi hiệu năng giảm

~~~mermaid
flowchart TD
    A[Phát hiện chất lượng hoặc dữ liệu bất thường] --> B{Có lỗi dữ liệu hay pipeline?}
    B -->|Có| C[Sửa nguồn dữ liệu, schema, thời gian và phiên bản]
    B -->|Không| D[Đánh giá trên dữ liệu có nhãn hợp lệ]
    C --> D
    D --> E{Chất lượng giảm thật và có ý nghĩa?}
    E -->|Chưa rõ| F[Thu thập thêm bằng chứng, phân tích độ bất định]
    E -->|Có| G[Phân tích theo thời gian, nhóm và đặc trưng]
    G --> H{Nguyên nhân chủ đạo?}
    H -->|Thay đổi tỷ lệ nhóm| I[Đánh giá lại mẫu, trọng số, ngưỡng]
    H -->|Quan hệ X-Y thay đổi| J[Thu thập nhãn mới và cập nhật mô hình]
    H -->|Thiếu vùng dữ liệu| K[Bổ sung dữ liệu đại diện hoặc cơ chế từ chối]
    I --> L[Kiểm tra độc lập trước khi triển khai]
    J --> L
    K --> L
    L --> M[Triển khai có giám sát và khả năng quay lại]
~~~

**Tái huấn luyện không phải phản ứng mặc định.** Nếu lỗi là đơn vị nhiệt độ bị chuyển từ °C sang °F, cần sửa và kiểm tra pipeline. Nếu chất lượng giảm chỉ vì tỷ trọng người dùng điện thoại tăng, có thể cần thêm dữ liệu di động hoặc sửa thiết kế sản phẩm. Nếu cơ chế gian lận thực sự thay đổi, việc học lại từ các trường hợp mới có nhãn có thể là bước quan trọng.

Khi quyết định triển khai mô hình mới, cần so sánh bằng **tập kiểm tra độc lập gần với môi trường hiện tại**, đánh giá theo nhóm, xem độ trễ và cơ chế quay lại phiên bản trước. Nếu thích hợp, dùng **shadow deployment** (mô hình chạy thử nhưng không điều khiển quyết định) hoặc phát hành cho một tỷ lệ nhỏ lưu lượng để kiểm tra an toàn vận hành.

## 8. Các kỹ thuật đối phó với sai khác phân phối

Tùy dạng thay đổi, có thể áp dụng những hướng sau:

**Tái lấy mẫu hoặc đặt trọng số.** Nếu giả định covariate shift đúng, hỗ trợ giữa hai phân phối có đủ chồng lấn và có thể ước lượng tỉ số mật độ, một cách điều chỉnh mục tiêu train là:

\[
w(x)=\frac{p_{\text{target}}(x)}{p_{\text{train}}(x)},
\quad
\widehat{R}_{w}=
\frac{1}{n}\sum_{i=1}^{n}
w(x_i)\ell(f_\theta(x_i),y_i).
\]

Ý tưởng là cho các ví dụ xuất hiện nhiều trong môi trường mục tiêu trọng số lớn hơn. Tuy nhiên, nếu `p_{\text{train}}(x)` gần bằng `0` ở vùng `p_{\text{target}}(x)` đáng kể, trọng số có thể rất lớn hoặc không xác định. Kỹ thuật này dễ bị **variance cao** và không tự sửa được việc `P(Y\mid X)` đã thay đổi.

**Cập nhật tỷ lệ lớp hoặc ngưỡng quyết định.** Nếu có bằng chứng về label shift với những giả định thích hợp, hệ thống có thể cần điều chỉnh prior, xác suất dự đoán hoặc ngưỡng ra quyết định. Việc chọn ngưỡng phải xét chi phí lỗi và dữ liệu có nhãn; không nên chỉ hiệu chỉnh cho tỷ lệ lớp cũ.

**Bổ sung dữ liệu đại diện và tái huấn luyện.** Khi hành vi thực sự đổi, cần dữ liệu mới có nhãn phản ánh bối cảnh cần phục vụ. Nên giữ dữ liệu kiểm tra độc lập sau cập nhật và giám sát việc mô hình mới làm giảm chất lượng trên nhóm cũ.

**Domain adaptation và học bền vững.** Có thể tìm đặc trưng ít nhạy với miền, huấn luyện trên nhiều miền hoặc dùng kỹ thuật thích ứng với miền mục tiêu. Tuy nhiên, thuật toán không thể bù đắp hoàn toàn cho thiếu thông tin hoặc các quy luật mâu thuẫn; cần đánh giá trực tiếp trên miền sẽ sử dụng.

**Phát hiện OOD và từ chối dự đoán.** Với đầu vào quá khác dữ liệu học, một hệ thống có thể yêu cầu kiểm tra thủ công, chuyển sang quy trình an toàn hoặc báo chưa đủ tin cậy. Điểm softmax cao không tự chứng minh đầu vào nằm trong phân phối quen thuộc, nên cơ chế phát hiện OOD phải được kiểm tra riêng.

Các cách trên là lựa chọn kỹ thuật phụ thuộc bằng chứng. Hiệu quả thực tế được xác nhận bằng phép đánh giá phù hợp, không chỉ bằng việc một thuật toán có tên “chống drift”.

## 9. Tình huống tổng hợp: dự đoán đơn hàng giao chậm

Một nền tảng thương mại điện tử huấn luyện mô hình dự đoán một đơn có đến trễ hay không. Tập lịch sử chủ yếu gồm đơn giao trong nội thành vào ngày thường.

**Giai đoạn phát triển:** Mô hình đạt `98%` trên train và `84%` trên validation chia theo thời gian. Chênh lệch này gợi ý quá khớp hoặc thay đổi giữa hai giai đoạn, nhưng chỉ từ hai con số không thể kết luận nguyên nhân. Cần kiểm tra đặc trưng được dùng, dữ liệu có trùng lặp, độ khó của từng giai đoạn và sai số theo nhóm.

**Sau triển khai:** Nền tảng mở rộng sang huyện ngoại thành và thời điểm cao điểm mua sắm. Tỷ lệ đơn ở khoảng cách xa và số lượng đơn trong ngày cùng tăng. Đây là tín hiệu `P(X)` thay đổi. Nếu quan hệ giữa khoảng cách, tải đơn và khả năng trễ cũng thay đổi do nhà vận chuyển quá tải, `P(Y\mid X)` có thể đã đổi.

**Kiểm tra rò rỉ:** Mô hình có được sử dụng trường `actual_delivery_time` (thời gian giao thực tế) khi dự đoán trước lúc giao không? Nếu có, đây là một đặc trưng biết **sau sự kiện**, phải loại khỏi dữ liệu huấn luyện và thiết kế lại phép đánh giá.

**Hành động có cơ sở:** Tách train/validation/test theo thời gian; loại các đặc trưng hậu nghiệm; đánh giá riêng nội thành, ngoại thành, ngày thường và cao điểm; thu thập thêm đơn có nhãn ở vùng mới; kiểm tra calibration và recall với lớp “trễ”; so sánh mô hình sửa đổi trên một giai đoạn tương lai được giữ độc lập. Sau triển khai, theo dõi dữ liệu ngay và đo chất lượng khi nhãn “đến trễ” đã xác định.

Ví dụ này thể hiện ba vấn đề có thể chồng lên nhau: **khả năng khái quát hóa của mô hình ban đầu**, **rò rỉ trong quy trình tạo đặc trưng** và **phân phối của đơn hàng thay đổi**. Quy trình điều tra đúng giúp chọn biện pháp sửa phù hợp.

## 10. Liên hệ với các nền tảng khoa học máy tính

| Nền tảng | Liên hệ với bài học |
|---|---|
| **Tư duy tính toán** | Phân rã vấn đề thành nguồn dữ liệu, đặc trưng, nhãn, tiêu chí tối ưu và điều kiện triển khai; kiểm tra các giả định |
| **Biểu diễn thông tin** | Cách mã hóa ảnh, văn bản, thời gian, người dùng và giá trị thiếu quyết định tín hiệu mô hình có thể học |
| **Xác suất và thống kê** | Dùng phân phối `P(X,Y)`, kỳ vọng mất mát, ước lượng và khoảng tin cậy để giải thích khác biệt giữa train và môi trường mục tiêu |
| **Thuật toán và tối ưu** | Giảm training loss không tương đương giảm rủi ro mục tiêu; regularization, early stopping và lựa chọn siêu tham số kiểm soát quy trình học |
| **Cấu trúc dữ liệu và độ phức tạp** | Số đặc trưng, kích thước tập, batch, bộ nhớ và thuật toán tìm tham số ảnh hưởng khả năng huấn luyện và đánh giá |
| **Cơ sở dữ liệu** | Quản lý nguồn gốc bản ghi, thời gian phát sinh, thời gian có thể sử dụng, phiên bản đặc trưng và nhãn; truy vấn sai dễ tạo leakage |
| **Hệ điều hành** | Hạn chế CPU, GPU, RAM và thời gian phản hồi buộc chọn mô hình đáp ứng chi phí tài nguyên thực tế |
| **Mạng và hệ thống phân tán** | Thời điểm dữ liệu đến khác thời điểm sự kiện xảy ra, độ trễ, mất gói và thay đổi giao thức có thể làm dữ liệu đầu vào sai hoặc thiếu |

Một quy trình có thể được hình dung:

~~~mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[Kiểm tra schema và thời gian]
    B --> C[Tách train / validation / test]
    C --> D[Pipeline tiền xử lý và huấn luyện]
    D --> E[Đánh giá độc lập và phân nhóm]
    E --> F[Triển khai mô hình đã chốt]
    F --> G[Theo dõi dữ liệu và hiệu năng]
    G -->|Bằng chứng thay đổi| A
~~~

**Lưu ý:** Trong hoạt động triển khai, tập test cuối cùng phải được quản lý độc lập để tránh vòng lặp `G → A` khiến việc học lại vô tình sử dụng nhãn test cũ làm dữ liệu huấn luyện. Sơ đồ mô tả chu kỳ cải tiến tổng thể; mỗi chu kỳ cần xác định rõ dữ liệu và mục đích của từng tập.

Cũng cần lưu **phiên bản của mô hình, mã tiền xử lý, bộ đặc trưng, tập huấn luyện và giao thức đánh giá**. Nếu một ngày accuracy giảm, thông tin này giúp phân biệt mô hình thay đổi, dữ liệu thay đổi hay lỗi vận hành. Đó là nơi những kỹ thuật quản lý cấu hình, kiểm thử và quan sát hệ thống kết nối trực tiếp với học máy.

## 11. Một quy trình thực hành có thể áp dụng

Khi nhận nhiệm vụ xây dựng hoặc kiểm tra một mô hình học máy, có thể đi theo trình tự sau:

1. **Xác định bối cảnh sử dụng:** dự đoán cho ai, lúc nào, nhãn có nghĩa gì và hậu quả của từng loại lỗi.
2. **Xác định đơn vị độc lập:** một đơn hàng, một khách hàng hay một thiết bị; nhận diện các nhóm và các mốc thời gian liên quan.
3. **Thiết kế chia dữ liệu trước khi mô hình hóa:** nếu dự đoán tương lai, đánh giá ở giai đoạn sau; nếu dự đoán cho đối tượng mới, giữ riêng nhóm đối tượng.
4. **Làm sạch và biến đổi dữ liệu đúng thời điểm:** loại thông tin hậu nghiệm; fit tiền xử lý chỉ trên train và tái hiện quy trình bằng pipeline.
5. **Chọn mô hình và điều chỉnh cấu hình trên validation:** theo dõi cả chỉ số chung, từng nhóm, learning curve và mức bất định.
6. **Đánh giá cuối bằng test độc lập:** báo cáo phạm vi mà kết quả có thể khái quát, không chỉ con số tốt nhất.
7. **Theo dõi sau triển khai:** kiểm tra chất lượng dữ liệu, tỷ lệ nhóm, đầu ra, nhãn trễ và độ ổn định của hệ thống.
8. **Điều tra nguyên nhân khi có thay đổi:** lỗi pipeline, quá khớp, mẫu không đại diện hay quan hệ `P(Y\mid X)` thay đổi; chỉ sau đó mới chọn cách xử lý.

**Kết luận:** Học máy không chỉ là tối thiểu hóa sai số trên một bảng dữ liệu. Cần bảo đảm cách lấy mẫu, biểu diễn, huấn luyện và đánh giá phản ánh nhiệm vụ mà mô hình sẽ phục vụ. **Khái quát hóa** nói về khả năng hoạt động trên trường hợp mới; **quá khớp** phản ánh việc học quá sát dữ liệu phát triển; còn **sai khác phân phối** cảnh báo rằng ngay cả quy luật từng hữu ích cũng có thể được kiểm tra trong một bối cảnh khác. Khi kết hợp cách chia dữ liệu đúng, đánh giá độc lập, phát hiện rò rỉ và giám sát sau triển khai, chúng ta mới có cơ sở để tin vào chất lượng của một hệ thống AI.
