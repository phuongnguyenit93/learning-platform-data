# Giải thích phản thực và giới hạn về tính khả thi của thay đổi

## 1. Giải thích phản thực là gì?

Một mô hình dự đoán có thể cho biết một hồ sơ bị từ chối, một giao dịch bị gắn cờ hoặc một khách hàng có nguy cơ rời bỏ. Người dùng thường muốn biết thêm: **Nếu một số yếu tố đầu vào khác đi, kết quả có thay đổi không?** Giải thích phản thực (counterfactual explanation) trả lời câu hỏi này bằng cách tìm một phiên bản giả định của đầu vào khiến dự đoán của mô hình đạt kết quả mong muốn.

Gọi đầu vào hiện tại là \(x\), mô hình là \(f\), và đầu vào phản thực là \(x'\). Với một dự đoán phân loại hiện tại không đạt mục tiêu, ta tìm \(x'\) sao cho:

\[
f(x')\in\mathcal{Y}_{target},
\]

đồng thời \(x'\) gần với \(x\) và thỏa các ràng buộc hợp lệ. Ví dụ, một hồ sơ vay bị mô hình đánh giá chưa đủ điều kiện. Một phản thực có thể cho thấy rằng, theo mô hình hiện tại, nếu tỷ lệ nợ trên thu nhập thấp hơn và khoản tiết kiệm cao hơn thì dự đoán sẽ chuyển sang nhóm được chấp thuận.

Phản thực là câu trả lời cho một câu hỏi “nếu như” về hành vi của mô hình. Nó không tự động chứng minh rằng thay đổi được đề xuất có thể thực hiện, sẽ gây ra kết quả đó trong thế giới thực, hoặc bảo đảm một quyết định nghiệp vụ cụ thể.

Trong mô-đun **AI_MACHINE_LEARNING**, giải thích phản thực giúp mô tả hành vi mô hình bằng những thay đổi đầu vào cụ thể. Tuy nhiên, một giải thích chỉ hữu ích khi các thay đổi hợp lệ, có thể hành động, phù hợp với bối cảnh và không tạo ra lời khuyên gây hiểu nhầm.

Sau bài học, bạn có thể:

- Phân biệt giải thích phản thực với feature importance và giải thích cục bộ khác.
- Viết bài toán tìm phản thực dưới dạng tối ưu hóa có ràng buộc.
- Phân biệt tính hợp lệ của dự đoán với tính khả thi của thay đổi.
- Nhận diện thuộc tính bất biến, có thể hành động và chỉ thay đổi theo thời gian.
- Đưa ràng buộc miền, quan hệ giữa đặc trưng và chi phí hành động vào quá trình tìm kiếm.
- Hiểu giới hạn của giải thích phản thực khi mô hình không phải mô hình nhân quả.
- Đánh giá phản thực bằng validity, proximity, sparsity, plausibility, diversity và stability.
- Triển khai một tìm kiếm phản thực đơn giản cho dữ liệu bảng bằng Python.

## 2. Phản thực trả lời câu hỏi nào?

Giải thích phản thực thường có dạng:

> Dự đoán hiện tại là A. Nếu một số thuộc tính đầu vào thay đổi theo cách cụ thể, mô hình sẽ đưa ra dự đoán B.

Ví dụ:

- Hồ sơ hiện tại được dự đoán có nguy cơ vỡ nợ cao. Một phản thực cho thấy giảm tỷ lệ sử dụng tín dụng và tăng thời gian lịch sử thanh toán có thể làm điểm dự đoán xuống dưới ngưỡng.
- Một khách hàng được dự đoán có khả năng rời bỏ. Một phản thực cho thấy nếu thời gian phản hồi hỗ trợ ngắn hơn và số sự cố chưa xử lý giảm, dự đoán có thể chuyển sang nhóm ít nguy cơ hơn.
- Một sản phẩm bị phân loại lỗi. Một phản thực cho thấy nếu một số phép đo nằm trong giới hạn cho phép, mô hình sẽ phân loại sản phẩm là đạt.

Phản thực tập trung vào **thay đổi đầu vào tối thiểu hoặc có chi phí thấp để đạt kết quả mục tiêu**. Nó không nhất thiết giải thích toàn bộ cơ chế bên trong mô hình, và cũng không nhất thiết tìm ra nguyên nhân thật của kết quả.

### 2.1. Phân biệt với feature importance

Feature importance thường trả lời đặc trưng nào đóng góp nhiều vào dự đoán trên toàn cục hoặc tại một mẫu. Giải thích phản thực trả lời cần thay đổi đầu vào như thế nào để dự đoán đạt một trạng thái khác.

| Phương pháp | Câu hỏi chính | Đầu ra thường gặp |
| --- | --- | --- |
| Global feature importance | Đặc trưng nào quan trọng với mô hình trên tập dữ liệu? | Thứ hạng hoặc mức đóng góp trung bình |
| Local feature attribution | Đặc trưng nào đóng góp vào dự đoán của mẫu này? | Đóng góp dương/âm theo đặc trưng |
| Partial dependence / ICE | Dự đoán thay đổi thế nào khi thay một đặc trưng? | Đường đáp ứng theo giá trị đặc trưng |
| Counterfactual explanation | Thay đổi đầu vào nào có thể làm dự đoán đạt mục tiêu? | Một hoặc nhiều đầu vào thay thế cụ thể |

Các phương pháp bổ sung cho nhau. Một đặc trưng có attribution lớn không nhất thiết là đặc trưng có thể thay đổi. Ngược lại, phản thực có thể đề xuất thay đổi một đặc trưng có attribution cục bộ nhỏ nếu thay đổi đó đủ để vượt ngưỡng quyết định.

## 3. Phản thực cho mô hình không đồng nghĩa với phản thực nhân quả

Đây là phân biệt quan trọng nhất khi diễn giải hành động đề xuất.

### 3.1. Phản thực theo mô hình

Một phản thực theo mô hình chỉ cần thỏa:

\[
f(x')\in\mathcal{Y}_{target}.
\]

Nó cho biết mô hình sẽ dự đoán gì nếu được cung cấp đầu vào \(x'\). Mô hình không cần mô tả đúng cách thế giới thực thay đổi khi một người chủ động can thiệp.

### 3.2. Phản thực nhân quả

Một phản thực nhân quả đặt câu hỏi về kết quả dưới một can thiệp cụ thể trong một mô hình nhân quả. Nếu \(A\) là hành động và \(Y\) là kết quả, câu hỏi có thể là:

\[
Y_{do(A=a')},
\]

tức kết quả sẽ ra sao nếu can thiệp đặt \(A\) thành \(a'\), trong khi các quan hệ nhân quả khác được mô hình hóa phù hợp.

Một bộ phân loại thông thường chỉ học quan hệ dự đoán từ dữ liệu quan sát. Nó không tự cung cấp cấu trúc nhân quả cần thiết để suy ra tác động của can thiệp.

### 3.3. Ví dụ về tương quan không phải quan hệ can thiệp

Giả sử mô hình chấm điểm tín dụng dự đoán rủi ro dựa trên thu nhập, nghề nghiệp và thời gian làm việc. Một thuật toán tìm phản thực có thể thay đổi thu nhập trong khi giữ các đặc trưng khác cố định và tìm thấy một mức thu nhập khiến dự đoán đổi lớp.

Nhưng trong thực tế, tăng thu nhập có thể đi cùng thay đổi nghề nghiệp, thời gian làm việc, chi phí sinh hoạt hoặc lịch sử tín dụng. Các đặc trưng có thể phụ thuộc nhau. Đầu vào phản thực giữ nguyên mọi yếu tố khác có thể không đại diện cho một trạng thái có thể xảy ra.

Vì vậy cần dùng ngôn ngữ chính xác:

- Có thể nói: “Theo mô hình hiện tại, đầu vào giả định này làm dự đoán chuyển lớp.”
- Không nên tự suy ra: “Nếu người dùng thực hiện hành động này, kết quả thực tế chắc chắn sẽ thay đổi.”

Muốn đưa ra khuyến nghị nhân quả cần dữ liệu, giả định và phương pháp nhân quả riêng, chẳng hạn causal graph, thiết kế thực nghiệm hoặc phương pháp ước lượng tác động can thiệp phù hợp.

## 4. Bài toán tối ưu tìm phản thực

Một cách xây dựng phổ biến là tìm đầu vào phản thực gần đầu vào hiện tại nhất:

\[
\min_{x'}\quad d(x,x')
\]

với điều kiện:

\[
f(x')\in\mathcal{Y}_{target},\qquad x'\in\mathcal{F}(x).
\]

Trong đó:

- \(d(x,x')\) đo mức thay đổi giữa đầu vào hiện tại và phản thực.
- \(\mathcal{Y}_{target}\) là kết quả dự đoán mong muốn.
- \(\mathcal{F}(x)\) là tập các đầu vào khả thi theo ràng buộc nghiệp vụ, miền dữ liệu và khả năng hành động.

Với phân loại nhị phân có xác suất \(p(y=1\mid x')\), có thể đặt mục tiêu:

\[
p(y=1\mid x')\geq\tau,
\]

trong đó \(\tau\) là ngưỡng đã được xác định trước. Nếu mục tiêu là chuyển từ dương sang âm, điều kiện có thể là xác suất nhỏ hơn ngưỡng tương ứng.

### 4.1. Kết hợp khoảng cách, độ thưa và chi phí hành động

Trong thực tế, khoảng cách đơn thuần chưa đủ. Một hàm mục tiêu mở rộng có thể là:

\[
\min_{x'}\quad
\lambda_d d(x,x')
+\lambda_s\|x'-x\|_0
+\lambda_c C(x,x')
\]

với:

- \(d(x,x')\): mức thay đổi có chuẩn hóa.
- \(\|x'-x\|_0\): số đặc trưng bị thay đổi, khuyến khích phản thực đơn giản.
- \(C(x,x')\): chi phí hoặc độ khó của hành động.
- \(\lambda_d,\lambda_s,\lambda_c\): trọng số điều khiển đánh đổi.

Một số phương pháp đưa điều kiện dự đoán vào hàm phạt thay vì ràng buộc cứng. Khi đó cần kiểm tra đầu ra cuối cùng có thực sự đạt mục tiêu hay không.

### 4.2. Khoảng cách phải phù hợp với loại đặc trưng

Khoảng cách Euclid có thể không phù hợp với dữ liệu bảng hỗn hợp:

- Đặc trưng có đơn vị khác nhau, ví dụ thu nhập và tỷ lệ nợ.
- Biến phân loại không có thứ tự tự nhiên.
- Một số thay đổi rất tốn kém dù độ lớn số học nhỏ.
- Một số đặc trưng không thể thay đổi.

Có thể dùng khoảng cách có trọng số:

\[
d(x,x')=\sum_{j=1}^{p}w_j\frac{|x_j-x'_j|}{s_j},
\]

với \(s_j\) là thang đo hoặc khoảng biến thiên hợp lý và \(w_j\) là trọng số chi phí. Với biến phân loại, có thể dùng phạt 0/1 khi giá trị thay đổi, hoặc định nghĩa chi phí riêng theo miền.

Không nên chọn \(s_j\) chỉ từ min/max của toàn bộ dữ liệu nếu các giá trị ngoại lệ làm thang đo mất ý nghĩa. Có thể dùng độ lệch chuẩn, IQR, khoảng nghiệp vụ hoặc chi phí chuẩn hóa đã được xác định trước.

## 5. Phân loại đặc trưng theo khả năng thay đổi

Một phản thực khả thi cần phân biệt rõ loại đặc trưng.

### 5.1. Đặc trưng bất biến (immutable)

Đây là thuộc tính không thể thay đổi bằng hành động của người dùng trong bối cảnh quyết định:

- Ngày sinh hoặc tuổi tại thời điểm hồ sơ được đánh giá.
- Lịch sử giao dịch đã xảy ra.
- Quốc gia sinh hoặc một thuộc tính lịch sử cố định.
- Sự kiện đã hoàn tất trong quá khứ.

Các đặc trưng này thường phải được giữ nguyên trong phản thực. Việc thay đổi chúng có thể tạo ra lời khuyên vô nghĩa hoặc không công bằng.

### 5.2. Đặc trưng có thể hành động (actionable)

Đây là thuộc tính mà đối tượng có thể thay đổi thông qua hành động thực tế, trong một khoảng thời gian và với nguồn lực nhất định:

- Thanh toán một phần dư nợ.
- Bổ sung giấy tờ còn thiếu.
- Hoàn thành một khóa đào tạo.
- Cập nhật thông tin liên hệ.
- Giảm số yêu cầu hỗ trợ chưa xử lý thông qua cải thiện quy trình.

Actionable không có nghĩa là thay đổi dễ dàng, miễn phí hoặc có thể thực hiện ngay. Cần mô tả thời gian, chi phí, điều kiện và rủi ro.

### 5.3. Đặc trưng chỉ thay đổi theo thời gian hoặc phụ thuộc tác nhân khác

Một số thuộc tính có thể thay đổi nhưng không thể tùy ý điều chỉnh:

- Tuổi chỉ tăng theo thời gian.
- Thời gian làm việc tăng khi thời gian trôi qua và quan hệ lao động được duy trì.
- Lịch sử tín dụng tích lũy qua hành vi thanh toán.
- Kết quả xét duyệt của một tổ chức khác không nằm trong quyền kiểm soát của người dùng.

Những đặc trưng này cần ràng buộc hướng thay đổi hoặc thời gian tối thiểu. Không nên tạo phản thực yêu cầu giảm tuổi, thay đổi sự kiện quá khứ hoặc tăng thời gian làm việc ngay lập tức.

### 5.4. Bảng phân loại ví dụ

| Đặc trưng | Phân loại gợi ý | Ràng buộc cần xem xét |
| --- | --- | --- |
| Tuổi tại ngày đánh giá | Bất biến trong quyết định hiện tại | Giữ nguyên |
| Thu nhập | Có thể thay đổi nhưng tốn thời gian và phụ thuộc hoàn cảnh | Giới hạn mức tăng, thời gian và bằng chứng |
| Tỷ lệ sử dụng tín dụng | Có thể hành động một phần | Không âm; có thể giảm bằng trả nợ hoặc tăng hạn mức hợp lệ |
| Số lần trễ hạn trong quá khứ | Bất biến | Giữ nguyên; không được xóa lịch sử |
| Thời gian làm việc | Thay đổi theo thời gian | Không giảm; chỉ tăng theo thời gian hợp lý |
| Số giấy tờ đã nộp | Có thể hành động | Chỉ tăng đến số giấy tờ hợp lệ cần thiết |
| Khu vực sinh sống | Có thể thay đổi nhưng chi phí cao và không phù hợp để mặc định khuyến nghị | Chỉ dùng nếu bối cảnh cho phép, có ràng buộc và cân nhắc công bằng |

Phân loại phụ thuộc bài toán, quy định và quyền kiểm soát thực tế. Không có danh sách thuộc tính actionable phổ quát cho mọi hệ thống.

## 6. Các ràng buộc về tính khả thi

Một đầu vào có thể làm mô hình đổi dự đoán nhưng vẫn không phải phản thực hữu ích. Tập khả thi cần phản ánh nhiều lớp ràng buộc.

### 6.1. Ràng buộc miền giá trị

Đảm bảo giá trị nằm trong miền hợp lệ:

- Thu nhập không âm.
- Tỷ lệ nằm trong khoảng cho phép.
- Số lượng là số nguyên không âm.
- Ngày tháng đúng thứ tự.
- Mã phân loại thuộc danh mục hợp lệ.

### 6.2. Ràng buộc bất biến

Với tập chỉ số đặc trưng bất biến \(I\):

\[
x'_j=x_j,\qquad j\in I.
\]

Ví dụ, tuổi tại thời điểm ra quyết định và lịch sử quá khứ phải giữ nguyên.

### 6.3. Ràng buộc đơn điệu hoặc hướng thay đổi

Một số thuộc tính chỉ có thể thay đổi theo một hướng trong khoảng thời gian đang xét:

- Số khoản nợ đã tất toán trong lịch sử có thể tăng nhưng không giảm.
- Tuổi không thể giảm.
- Số giấy tờ đã nộp có thể tăng tới mức hoàn tất nhưng không vượt số cần thiết.
- Số lỗi đã ghi nhận trong quá khứ không thể bị xóa bằng một hành động hiện tại.

Ràng buộc hướng thay đổi giúp loại bỏ các phản thực số học nhưng không thể thực hiện.

### 6.4. Ràng buộc phụ thuộc giữa đặc trưng

Các thuộc tính thường liên hệ với nhau. Ví dụ:

- Dư nợ và tỷ lệ sử dụng tín dụng phụ thuộc hạn mức.
- Thu nhập ròng phụ thuộc thu nhập và chi phí.
- Tổng thời gian làm việc không thể lớn hơn thời gian kể từ khi bắt đầu đi làm.
- Tổng tỷ trọng các nhóm phải bằng 1.
- Ngày kết thúc không thể trước ngày bắt đầu.

Thay đổi một đặc trưng có thể buộc phải cập nhật đặc trưng liên quan. Nếu giữ tất cả đặc trưng khác cố định tạo ra một hàng dữ liệu không hợp lệ, phản thực đó phải bị loại.

### 6.5. Ràng buộc thời gian và nguồn lực

Một phản thực có thể hợp lệ về mặt số học nhưng không thể đạt trong thời gian yêu cầu. Ví dụ, tăng thu nhập 40% trong một tuần hoặc tích lũy nhiều năm lịch sử tín dụng ngay lập tức là không thực tế.

Có thể đưa vào:

- Thời gian tối thiểu để thực hiện hành động.
- Ngân sách hoặc giới hạn tài chính.
- Số hành động tối đa.
- Thứ tự hành động và quan hệ phụ thuộc.
- Giới hạn năng lực xử lý của tổ chức.

## 7. Tính khả thi khác với tính hợp lý theo phân phối dữ liệu

Một phản thực thỏa ràng buộc miền vẫn có thể nằm ở vùng dữ liệu gần như chưa từng xuất hiện. Ví dụ, thu nhập cao, tỷ lệ nợ thấp và thời gian làm việc rất ngắn có thể là một tổ hợp hiếm hoặc không phù hợp với dữ liệu quan sát.

### 7.1. Plausibility

Plausibility mô tả mức độ đầu vào phản thực phù hợp với các mẫu có khả năng xuất hiện trong quần thể. Một phản thực gần theo khoảng cách có thể kém plausible nếu nó nằm ngoài phân phối hoặc phá vỡ quan hệ giữa các đặc trưng.

Một số cách đánh giá:

- Khoảng cách tới các láng giềng gần nhất trong dữ liệu huấn luyện.
- Mật độ ước lượng hoặc mức độ bất thường.
- Kiểm tra ràng buộc nghiệp vụ và quan hệ giữa đặc trưng.
- So sánh với các mẫu thực tế tương tự.
- Mô hình sinh hoặc manifold học từ dữ liệu, nếu giả định và giới hạn được đánh giá rõ.

Không một điểm plausibility duy nhất nào chứng minh một thay đổi có thể thực hiện. Mật độ dữ liệu cũng có thể phản ánh thiên lệch thu thập; vùng ít dữ liệu không nhất thiết là vùng không hợp lệ.

### 7.2. Ràng buộc theo dữ liệu thực

Có thể yêu cầu phản thực nằm gần vùng hỗ trợ của dữ liệu huấn luyện hoặc một tập tham chiếu đại diện. Tuy nhiên, nếu tập tham chiếu thiếu các nhóm ít gặp, ràng buộc này có thể loại bỏ các trường hợp hợp lệ của nhóm đó.

Do vậy, cần kết hợp kiểm tra phân phối với chuyên môn miền và đánh giá riêng theo nhóm. Không dùng mật độ thấp như lý do duy nhất để từ chối một phản thực.

## 8. Quan hệ nhân quả và các đặc trưng phụ thuộc nhau

Ràng buộc độc lập theo từng cột thường không đủ cho dữ liệu có cấu trúc. Một mô hình nhân quả có thể biểu diễn quan hệ giữa các biến bằng đồ thị có hướng không chu trình (DAG).

Ví dụ minh họa:

```mermaid
flowchart TD
    E[Trình độ / kinh nghiệm] --> I[Thu nhập]
    E --> J[Loại công việc]
    J --> I
    I --> D[Khả năng trả nợ]
    C[Chi phí sinh hoạt] --> D
    D --> R[Rủi ro tài chính]
```

Nếu can thiệp vào kinh nghiệm hoặc loại công việc, thu nhập và khả năng trả nợ có thể thay đổi theo cấu trúc nhân quả. Chỉ sửa thu nhập trong khi giữ mọi biến hậu quả cố định có thể tạo một phản thực không nhất quán.

### 8.1. Structural causal model

Một mô hình cấu trúc nhân quả có thể biểu diễn mỗi biến bằng một phương trình phụ thuộc các biến cha và nhiễu ngoại sinh:

\[
X_j=g_j(Pa(X_j),U_j).
\]

Khi can thiệp vào một biến, ta thay phương trình của biến đó bằng giá trị can thiệp và tính lại các biến hậu duệ theo mô hình. Đây là cơ sở để tạo phản thực nhân quả, nhưng cần cấu trúc nhân quả và giả định được hỗ trợ bởi dữ liệu hoặc kiến thức miền.

### 8.2. Không suy ra nhân quả từ SHAP hoặc bộ phân loại

Feature attribution, permutation importance và counterfactual search trên một mô hình dự đoán không tự xác định được tác động nhân quả. Chúng mô tả quan hệ mà mô hình đã học. Nếu dùng chúng để khuyến nghị hành động, cần nói rõ phạm vi và kiểm chứng tác động bằng phương pháp phù hợp.

## 9. Nhiều phản thực thay vì một lời khuyên duy nhất

Một mẫu có thể có nhiều cách đạt kết quả dự đoán mong muốn. Ví dụ, giảm dư nợ hoặc bổ sung tài sản bảo đảm có thể cùng làm thay đổi điểm số theo mô hình. Hai phương án có chi phí, thời gian và mức rủi ro khác nhau.

### 9.1. Diversity

Diversity đo mức khác biệt giữa các phản thực được tạo ra. Nhiều phản thực đa dạng giúp người dùng có lựa chọn thay thế thay vì nhận một phương án duy nhất.

Tuy nhiên, tăng diversity không có nghĩa tạo ra nhiều thay đổi tùy tiện. Mỗi phương án vẫn phải đạt mục tiêu, thỏa ràng buộc và có thể diễn giải.

### 9.2. Pareto trade-off

Các mục tiêu có thể xung đột:

- Khoảng cách nhỏ.
- Ít đặc trưng bị thay đổi.
- Chi phí hành động thấp.
- Plausibility cao.
- Độ bền vững trước nhiễu cao.

Một phản thực bị trội (dominated) nếu có một phản thực khác không kém ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí. Tập Pareto gồm các phương án không bị trội. Có thể trình bày một vài phương án Pareto để người dùng cân nhắc theo bối cảnh.

### 9.3. Không biến lựa chọn thành áp lực

Giải thích phản thực nên mô tả tác động theo mô hình và giới hạn. Không nên trình bày các thay đổi khó kiểm soát như nghĩa vụ của người dùng, hoặc ngụ ý rằng người dùng chắc chắn đạt kết quả nếu làm theo.

## 10. Độ ổn định và độ bền vững của phản thực

Một phản thực có thể đạt ngưỡng chỉ nhờ thay đổi rất nhỏ. Nếu dự đoán dao động mạnh theo nhiễu nhỏ, giải thích có thể không đáng tin.

### 10.1. Stability

Stability xem phản thực có thay đổi quá nhiều khi:

- Đổi seed hoặc cách khởi tạo thuật toán tìm kiếm.
- Thay đổi nhỏ đầu vào ban đầu.
- Dùng mô hình gần tương đương được huấn luyện lại.
- Thay đổi nhẹ dữ liệu hoặc siêu tham số.

Nếu các lần chạy đưa ra những hành động hoàn toàn khác nhau, cần báo cáo sự bất ổn hoặc đưa ra nhiều phương án thay vì chọn một kết quả duy nhất.

### 10.2. Robustness

Robustness xem phản thực có tiếp tục đạt mục tiêu khi có nhiễu hoặc sai số nhỏ hay không. Một phản thực chỉ vượt ngưỡng một lượng rất nhỏ có thể thất bại khi xác suất thay đổi nhẹ.

Có thể đặt biên an toàn:

\[
p(y=1\mid x')\geq\tau+\delta,
\]

với \(\delta>0\) là khoảng đệm được chọn dựa trên độ bất định của mô hình và yêu cầu ứng dụng. Không nên chọn \(\delta\) tùy tiện; cần kiểm tra trên dữ liệu validation và mô hình thay thế hoặc bootstrap nếu phù hợp.

### 10.3. Độ bền vững không thay thế xác thực ngoài mẫu

Một phản thực bền vững với nhiễu số học vẫn có thể không khả thi trong thực tế. Cần đánh giá riêng validity, feasibility, plausibility và robustness.

## 11. Tiêu chí đánh giá chất lượng phản thực

Không có một metric duy nhất đủ để đánh giá phản thực. Nên báo cáo một tập tiêu chí bổ sung nhau.

| Tiêu chí | Câu hỏi | Ví dụ cách đo |
| --- | --- | --- |
| Validity | Đầu vào phản thực có đạt mục tiêu dự đoán không? | Tỷ lệ phản thực đạt ngưỡng hoặc đổi lớp |
| Proximity | Thay đổi có gần đầu vào ban đầu không? | Khoảng cách chuẩn hóa có trọng số |
| Sparsity | Có ít đặc trưng bị thay đổi không? | Số cột thay đổi |
| Plausibility | Đầu vào có phù hợp với dữ liệu và miền nghiệp vụ không? | Láng giềng gần nhất, mật độ, rule validation |
| Actionability | Người dùng có quyền và khả năng thực hiện thay đổi không? | Tỷ lệ hành động hợp lệ theo chuyên gia/đơn vị vận hành |
| Diversity | Các phương án có cung cấp lựa chọn khác nhau không? | Khoảng cách giữa các phản thực |
| Stability | Kết quả có nhất quán qua lần chạy không? | Mức trùng lặp đặc trưng/hành động qua seed |
| Robustness | Phản thực có giữ mục tiêu dưới nhiễu nhỏ không? | Tỷ lệ đạt mục tiêu sau perturbation |
| Cost | Chi phí thực hiện ước tính là bao nhiêu? | Điểm chi phí theo thời gian, tiền hoặc nguồn lực |

Một báo cáo tốt cần nêu rõ cách tính từng tiêu chí, tập dữ liệu tham chiếu và ràng buộc được dùng. Tỷ lệ validity cao nhưng actionability thấp không phải kết quả tốt cho người dùng.

## 12. Quy trình tạo giải thích phản thực

Một quy trình có thể áp dụng cho mô hình dữ liệu bảng:

1. **Xác định quyết định:** mô hình dự đoán gì, nhãn mục tiêu là gì và ngưỡng nào đang được dùng?
2. **Chọn mẫu cần giải thích:** lưu đầu vào gốc, dự đoán, xác suất và phiên bản mô hình.
3. **Phân loại đặc trưng:** immutable, actionable, thay đổi theo thời gian, biến phụ thuộc và biến nhạy cảm.
4. **Định nghĩa miền khả thi:** giới hạn, danh mục, quan hệ logic, hướng thay đổi, chi phí và thời gian.
5. **Chọn hàm khoảng cách:** chuẩn hóa theo đơn vị và chi phí hành động.
6. **Tìm ứng viên:** dùng tìm kiếm lưới, tối ưu hóa, thuật toán sinh phản thực hoặc phương pháp chuyên biệt.
7. **Kiểm tra validity:** chạy lại mô hình trên ứng viên và xác nhận mục tiêu.
8. **Kiểm tra feasibility và plausibility:** xác minh ràng buộc, dữ liệu tham chiếu và quan hệ giữa đặc trưng.
9. **Đánh giá nhiều tiêu chí:** proximity, sparsity, diversity, stability, robustness và cost.
10. **Xác nhận với chuyên gia miền:** kiểm tra hành động có thực hiện được và có phù hợp quy trình không.
11. **Trình bày có giới hạn:** nêu rõ đây là thay đổi theo mô hình, không phải bảo đảm nhân quả.
12. **Theo dõi phiên bản:** nếu mô hình, ngưỡng hoặc phân phối dữ liệu đổi, phản thực cũ cần được đánh giá lại.

## 13. Ví dụ Python: tìm phản thực với các lựa chọn thay đổi có giới hạn

Ví dụ sau minh họa tìm kiếm lưới cho một bộ phân loại nhị phân đã huấn luyện. Mô hình nhận một `pandas.Series` có cùng tên cột với dữ liệu train. Chỉ các đặc trưng được liệt kê trong `change_options` mới được phép thay đổi; đặc trưng không có trong danh sách được giữ nguyên.

Phương pháp này phù hợp để học cách áp dụng ràng buộc cho một không gian nhỏ. Nó không phải thuật toán tối ưu tổng quát và số tổ hợp tăng theo tích số lựa chọn của từng đặc trưng.

~~~python
from itertools import product
from math import prod

import numpy as np
import pandas as pd


def same_value(a, b):
    if isinstance(a, (int, float, np.number)) and isinstance(
        b, (int, float, np.number)
    ):
        return bool(np.isclose(a, b))
    return a == b


def find_counterfactual(
    model,
    x,
    change_options,
    scales,
    weights=None,
    positive_label=1,
    target_probability=0.70,
    sparsity_penalty=0.05,
    feasible_fn=None,
    max_candidates=10000,
):
    """Tìm phản thực tối thiểu trên lưới các thay đổi số học.

    `model` phải có predict_proba và classes_.
    `x` là pandas Series với đúng feature names/order của model.
    `change_options` ánh xạ tên feature tới các giá trị được phép thử.
    `scales` là thang chuẩn hóa dương cho từng feature có thể thay đổi.
    `feasible_fn(candidate, original)` kiểm tra ràng buộc nghiệp vụ bổ sung.

    Không đưa feature bất biến vào change_options.
    Ví dụ này chỉ xử lý feature số; biến phân loại cần cost/encoding riêng.
    """
    if not isinstance(x, pd.Series):
        raise TypeError("x phải là pandas Series")
    if not hasattr(model, "predict_proba") or not hasattr(model, "classes_"):
        raise TypeError("model cần có predict_proba và classes_")
    if not 0.0 < target_probability < 1.0:
        raise ValueError("target_probability phải nằm trong (0, 1)")
    if not change_options:
        raise ValueError("Cần ít nhất một feature có thể thay đổi")

    classes = list(model.classes_)
    if positive_label not in classes:
        raise ValueError("positive_label không có trong model.classes_")
    positive_index = classes.index(positive_label)

    weights = weights or {}
    option_names = list(change_options)
    option_values = []

    for name in option_names:
        if name not in x.index:
            raise ValueError(f"Feature không có trong x: {name}")
        if name not in scales or scales[name] <= 0:
            raise ValueError(f"Scale phải dương cho feature: {name}")
        if weights.get(name, 1.0) < 0:
            raise ValueError(f"Weight không được âm: {name}")

        values = [x[name]]
        for value in change_options[name]:
            if not any(same_value(value, existing) for existing in values):
                values.append(value)
        option_values.append(values)

    candidate_count = prod(len(values) for values in option_values)
    if candidate_count > max_candidates:
        raise ValueError(
            f"Lưới có {candidate_count} ứng viên, vượt max_candidates="
            f"{max_candidates}; hãy thu hẹp lưới hoặc dùng thuật toán tìm kiếm khác."
        )

    def positive_probability(candidate):
        frame = pd.DataFrame([candidate], columns=x.index)
        return float(model.predict_proba(frame)[0, positive_index])

    original_probability = positive_probability(x)
    if original_probability >= target_probability:
        return {
            "candidate": x.copy(),
            "probability": original_probability,
            "changed_features": [],
            "distance": 0.0,
            "score": 0.0,
        }

    best = None
    for values in product(*option_values):
        candidate = x.copy()
        for name, value in zip(option_names, values):
            candidate[name] = value

        if feasible_fn is not None and not feasible_fn(candidate, x):
            continue

        probability = positive_probability(candidate)
        if probability < target_probability:
            continue

        changed = [
            name for name in option_names
            if not same_value(candidate[name], x[name])
        ]
        distance = sum(
            weights.get(name, 1.0)
            * abs(float(candidate[name]) - float(x[name]))
            / scales[name]
            for name in changed
        )
        score = distance + sparsity_penalty * len(changed)

        if best is None or score < best["score"]:
            best = {
                "candidate": candidate,
                "probability": probability,
                "changed_features": changed,
                "distance": distance,
                "score": score,
            }

    return best
~~~

### 13.1. Khai báo thay đổi có thể hành động

Giả sử hồ sơ vay có các đặc trưng số. Tuổi và số lần trễ hạn lịch sử là bất biến trong quyết định hiện tại nên không đưa vào `change_options`. Các giá trị dưới đây chỉ là lưới minh họa, không phải lời khuyên tài chính hay tiêu chuẩn xét duyệt.

~~~python
# x là một pandas Series đã được tạo từ một hàng trong tập dữ liệu.
# model là pipeline phân loại nhị phân đã fit.

change_options = {
    "annual_income": [45000, 50000, 55000, 60000],
    "debt_ratio": [0.40, 0.35, 0.30, 0.25],
    "savings": [5000, 7000, 10000],
    "employment_years": [2, 3, 4],
}

scales = {
    "annual_income": 20000,
    "debt_ratio": 0.50,
    "savings": 10000,
    "employment_years": 5,
}

weights = {
    "annual_income": 2.0,  # Tăng thu nhập có thể cần thời gian/công sức.
    "debt_ratio": 1.0,
    "savings": 1.5,
    "employment_years": 2.0,
}


def feasible_loan_profile(candidate, original):
    # Ví dụ ràng buộc đơn giản: không tăng tỷ lệ nợ,
    # không giảm tiết kiệm/thời gian làm việc và giới hạn miền giá trị.
    return (
        0.0 <= candidate["debt_ratio"] <= original["debt_ratio"]
        and candidate["annual_income"] >= original["annual_income"]
        and candidate["savings"] >= original["savings"]
        and candidate["employment_years"] >= original["employment_years"]
        and candidate["annual_income"] <= 100000
        and candidate["savings"] <= 100000
    )


result = find_counterfactual(
    model=model,
    x=x,
    change_options=change_options,
    scales=scales,
    weights=weights,
    positive_label=1,
    target_probability=0.70,
    sparsity_penalty=0.05,
    feasible_fn=feasible_loan_profile,
)

if result is None:
    print("Không tìm thấy phản thực trong lưới và các ràng buộc đã cho.")
else:
    print("Xác suất ban đầu:", model.predict_proba(pd.DataFrame([x]))[0, 1])
    print("Xác suất phản thực:", result["probability"])
    print("Đặc trưng thay đổi:", result["changed_features"])
    print(result["candidate"])
~~~

### 13.2. Giới hạn của ví dụ

- Tìm kiếm chỉ xét các giá trị rời rạc đã khai báo; phản thực tốt hơn có thể nằm giữa các điểm lưới.
- Số tổ hợp tăng theo tích số lựa chọn của từng đặc trưng.
- Hàm chi phí minh họa dùng khoảng cách số học chuẩn hóa và trọng số do người thiết kế đặt.
- Ràng buộc `feasible_loan_profile` chỉ là ví dụ kỹ thuật, chưa mô hình hóa đầy đủ quan hệ nhân quả, thời gian hay quy định nghiệp vụ.
- Việc mô hình dự đoán xác suất trên ngưỡng không bảo đảm hồ sơ sẽ được chấp thuận trong thực tế.
- Với biến phân loại, cần định nghĩa danh mục hợp lệ và chi phí chuyển đổi riêng; không dùng phép trừ số học tùy tiện.

Với bài toán lớn hơn, có thể cân nhắc DiCE, optimization-based counterfactuals, genetic search hoặc phương pháp sinh phản thực chuyên biệt. Dù dùng thư viện nào, các ràng buộc về tính khả thi và cách diễn giải vẫn cần được thiết kế rõ.

## 14. Các phương pháp tạo phản thực

| Nhóm phương pháp | Ý tưởng | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Grid / random search | Thử các tổ hợp thay đổi trong miền cho phép | Dễ hiểu, dễ áp dụng ràng buộc | Không mở rộng tốt khi số chiều lớn |
| Gradient-based optimization | Tối ưu đầu vào theo gradient của mô hình | Hiệu quả với mô hình khả vi và đặc trưng liên tục | Khó xử lý biến rời rạc, ràng buộc phức tạp và vùng không khả vi |
| Genetic / evolutionary search | Dùng quần thể ứng viên và phép biến đổi | Hỗ trợ hàm mục tiêu phức tạp, biến hỗn hợp | Có thể tốn nhiều lần đánh giá và phụ thuộc seed |
| Prototype-based | Tìm mẫu thực gần nhất có kết quả mong muốn | Thường dễ kiểm tra vì dựa trên mẫu quan sát | Có thể không tìm được hành động tối thiểu hoặc phương án phù hợp cá nhân |
| Generative methods | Sinh ứng viên từ phân phối học được | Có thể tạo mẫu nằm gần manifold dữ liệu | Phụ thuộc chất lượng mô hình sinh và có thể kế thừa thiên lệch |
| Causal recourse | Mô hình hóa can thiệp và hệ quả theo cấu trúc nhân quả | Có thể diễn giải hành động theo cơ chế giả định | Cần giả định nhân quả mạnh và dữ liệu phù hợp |

Không có phương pháp nào tự động giải quyết mọi vấn đề về khả thi. Việc kiểm tra đầu ra theo ràng buộc miền vẫn là bước bắt buộc.

## 15. Công bằng, quyền riêng tư và rủi ro khi đưa khuyến nghị

Giải thích phản thực có thể ảnh hưởng đến quyết định quan trọng như tín dụng, tuyển dụng, bảo hiểm hoặc phân bổ dịch vụ. Vì vậy cần đánh giá thêm:

- **Tính công bằng:** có nhóm nào thường xuyên nhận được phản thực khó thực hiện hơn hoặc có chi phí cao hơn không?
- **Thuộc tính nhạy cảm:** có đang đề xuất thay đổi hoặc dùng trực tiếp thuộc tính nhạy cảm hay thuộc tính đại diện cho chúng không?
- **Khả năng tiếp cận:** hai người có tình huống tương tự có nhận được hành động khả thi tương đương không?
- **Quyền riêng tư:** phản thực có làm lộ thông tin về người khác hoặc dữ liệu huấn luyện không?
- **Tính minh bạch:** người dùng có hiểu đây là kết quả theo mô hình và có biết giới hạn của nó không?
- **Khả năng khiếu nại:** có quy trình để yêu cầu xem xét bởi con người khi quyết định ảnh hưởng đáng kể không?

Một phản thực có thể hợp lệ về mặt toán học nhưng vẫn bất công nếu nó yêu cầu một nhóm người thay đổi thuộc tính khó kiểm soát hơn nhóm khác. Cần đánh giá phân phối chi phí hành động theo nhóm và không dùng “actionable” như một nhãn mặc định nếu chưa hỏi ý kiến người chịu tác động.

## 16. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xem mọi đặc trưng là có thể thay đổi | Đề xuất thay đổi tuổi hoặc lịch sử quá khứ | Phân loại immutable/actionable/temporal trước khi tìm kiếm |
| Chỉ tối thiểu hóa khoảng cách Euclid | Tạo thay đổi nhỏ về số học nhưng rất tốn kém hoặc vô nghĩa | Dùng khoảng cách có trọng số theo đơn vị và chi phí |
| Chỉ kiểm tra mô hình đổi nhãn | Phản thực có thể vi phạm nghiệp vụ hoặc không hợp lý | Kiểm tra miền, quan hệ đặc trưng, plausibility và actionability |
| Diễn giải phản thực mô hình như tác động nhân quả | Hứa hẹn sai rằng hành động sẽ làm thay đổi kết quả thực tế | Phân biệt dự đoán với can thiệp nhân quả |
| Thay một biến nhưng bỏ qua biến phụ thuộc | Tạo hàng dữ liệu không nhất quán | Dùng ràng buộc quan hệ hoặc mô hình nhân quả khi có cơ sở |
| Đưa biến nhạy cảm vào lời khuyên | Có thể tạo khuyến nghị bất công hoặc không phù hợp | Kiểm tra chính sách, fairness và thuộc tính đại diện |
| Chọn phản thực vừa vượt ngưỡng rất nhỏ | Dễ thất bại khi mô hình hoặc dữ liệu dao động | Dùng biên an toàn và kiểm tra robustness |
| Chỉ trả về một phương án | Bỏ qua các lựa chọn có chi phí và đánh đổi khác nhau | Tìm nhiều phản thực đa dạng và trình bày trade-off |
| Dùng mật độ thấp để kết luận bất khả thi | Có thể loại bỏ nhóm ít được đại diện trong dữ liệu | Kết hợp chuyên môn miền và kiểm tra theo nhóm |
| Không đánh giá độ ổn định | Giải thích thay đổi hoàn toàn giữa các lần chạy | Lặp lại tìm kiếm với seed và nhiễu hợp lý |
| Dùng phản thực cũ sau khi mô hình thay đổi | Giải thích không còn đúng với phiên bản hiện tại | Gắn phiên bản mô hình, dữ liệu và ngưỡng vào kết quả |

## 17. Bài tập tự luyện

### Bài 1 — Phân biệt phản thực và nhân quả

Một mô hình dự đoán khả năng được duyệt hồ sơ dựa trên thu nhập, tuổi, thời gian làm việc và tỷ lệ nợ. Thuật toán tìm phản thực bằng cách tăng thu nhập từ 30 triệu lên 45 triệu mỗi tháng, giữ nguyên mọi đặc trưng khác và làm xác suất dự đoán vượt ngưỡng.

1. Kết quả này chứng minh điều gì về mô hình?
2. Vì sao chưa thể kết luận tăng thu nhập sẽ gây ra việc hồ sơ được duyệt?
3. Nêu hai biến có thể liên hệ với thu nhập trong thực tế.
4. Cần loại hoặc ràng buộc đặc trưng nào nếu không thể thay đổi tại thời điểm quyết định?

### Bài 2 — Phân loại khả năng thay đổi

Với một hồ sơ được đánh giá hôm nay, hãy phân loại các đặc trưng sau thành bất biến, actionable hoặc thay đổi theo thời gian: tuổi, số lần trễ hạn đã xảy ra, số giấy tờ đã nộp, số dư nợ hiện tại và số năm làm việc.

1. Đặc trưng nào phải giữ nguyên trong phản thực tại thời điểm hiện tại?
2. Đặc trưng nào có thể thay đổi bằng hành động nhưng cần ràng buộc?
3. Vì sao số năm làm việc không thể tăng tùy ý trong một khoảng thời gian ngắn?

### Bài 3 — Kiểm tra tính khả thi

Một phản thực đề xuất đồng thời: giảm tuổi từ 42 xuống 35, xóa một lần trễ hạn trong quá khứ và giảm tỷ lệ nợ từ 0,6 xuống 0,3.

1. Những thay đổi nào không khả thi tại thời điểm hiện tại?
2. Thay đổi nào có thể là actionable tùy bối cảnh?
3. Cần thêm ràng buộc hoặc thông tin nào để đánh giá thay đổi tỷ lệ nợ?
4. Vì sao phản thực có thể đạt mục tiêu mô hình nhưng vẫn phải bị loại?

### Bài 4 — Đánh đổi giữa proximity và sparsity

Có hai phản thực đều đạt ngưỡng dự đoán:

| Phản thực | Số đặc trưng thay đổi | Khoảng cách chuẩn hóa | Chi phí hành động ước tính |
| --- | ---: | ---: | ---: |
| A | 1 | 0,40 | 8 |
| B | 3 | 0,25 | 3 |

1. Phản thực nào thưa hơn?
2. Phản thực nào gần hơn theo khoảng cách đã cho?
3. Nếu chi phí hành động là tiêu chí quan trọng nhất, nên xem xét phương án nào?
4. Vì sao không thể chọn chỉ dựa vào một tiêu chí?

### Bài 5 — Thiết kế đánh giá

Một nhóm xây dựng hệ thống phản thực cho mô hình phân loại rủi ro. Nhóm chỉ báo cáo tỷ lệ ứng viên làm mô hình đổi nhãn.

1. Metric này đo tiêu chí nào?
2. Nêu ít nhất bốn tiêu chí bổ sung cần đánh giá.
3. Làm thế nào để kiểm tra độ ổn định và độ bền vững?
4. Cần nói rõ điều gì với người dùng về giới hạn nhân quả?

### Đáp án tự đối chiếu

**Bài 1:** Kết quả chứng minh rằng đầu vào giả định sau thay đổi làm mô hình hiện tại dự đoán vượt ngưỡng. Nó không chứng minh can thiệp tăng thu nhập sẽ tạo ra kết quả thực tế đó. Thu nhập có thể liên hệ với nghề nghiệp, kinh nghiệm, số giờ làm việc hoặc chi phí sinh hoạt. Tuổi và lịch sử trễ hạn đã xảy ra thường phải giữ nguyên.

**Bài 2:** Tuổi và số lần trễ hạn trong quá khứ là bất biến tại thời điểm quyết định. Số giấy tờ đã nộp và dư nợ hiện tại có thể thay đổi bằng hành động phù hợp nhưng phải tuân theo quy trình và giới hạn. Số năm làm việc chỉ tăng theo thời gian và quan hệ lao động thực tế, không thể tùy ý tăng ngay.

**Bài 3:** Giảm tuổi và xóa lịch sử trễ hạn là không khả thi. Giảm tỷ lệ nợ có thể actionable nếu người dùng trả bớt dư nợ hoặc thay đổi hạn mức theo điều kiện thực tế. Cần biết dư nợ, hạn mức, cách tính tỷ lệ, chi phí trả nợ và thời gian cập nhật dữ liệu. Một phản thực vi phạm thuộc tính bất biến hoặc quy tắc miền phải bị loại dù mô hình đổi nhãn.

**Bài 4:** A thưa hơn vì chỉ đổi một đặc trưng. B gần hơn theo khoảng cách 0,25. B có chi phí hành động thấp hơn theo số liệu giả định. Nếu ưu tiên một đặc trưng duy nhất, A có thể hấp dẫn; nếu ưu tiên chi phí và khoảng cách, B có thể tốt hơn. Cần xác định mục tiêu và trọng số theo bối cảnh, đồng thời kiểm tra tính khả thi của cả hai.

**Bài 5:** Tỷ lệ ứng viên làm mô hình đổi nhãn đo validity. Cần thêm proximity, sparsity, plausibility, actionability, diversity, stability, robustness và chi phí. Có thể lặp lại tìm kiếm qua nhiều seed, nhiễu nhỏ đầu vào hoặc mô hình được huấn luyện lại để kiểm tra ổn định; kiểm tra tỷ lệ ứng viên vẫn đạt ngưỡng sau perturbation để đánh giá robustness. Cần nói rõ phản thực mô tả hành vi của mô hình, không bảo đảm hành động sẽ gây ra kết quả thực tế; kết luận nhân quả cần bằng chứng và giả định riêng.

## 18. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Counterfactual explanation | Đầu vào giả định gần đầu vào hiện tại làm mô hình đạt kết quả mục tiêu |
| Model counterfactual | Mô tả dự đoán của mô hình trên đầu vào thay thế |
| Causal counterfactual | Mô tả kết quả dưới một can thiệp theo mô hình nhân quả |
| Validity | Phản thực có đạt mục tiêu dự đoán không |
| Proximity | Phản thực gần đầu vào gốc đến mức nào |
| Sparsity | Có bao nhiêu đặc trưng bị thay đổi |
| Actionability | Thay đổi có thể được thực hiện bởi tác nhân liên quan không |
| Plausibility | Đầu vào có hợp lý theo miền và dữ liệu không |
| Immutable feature | Đặc trưng phải giữ nguyên trong bối cảnh quyết định |
| Diversity | Các phản thực có đưa ra lựa chọn khác nhau không |
| Stability | Phản thực có nhất quán qua lần chạy hoặc thay đổi nhỏ không |
| Robustness | Phản thực có giữ mục tiêu khi có nhiễu nhỏ không |
| Recourse | Hành động khả thi mà người dùng có thể thực hiện để cải thiện kết quả |
| Pareto front | Tập phương án không bị trội khi có nhiều mục tiêu đánh đổi |

**Kết luận:** Giải thích phản thực cho biết những thay đổi đầu vào nào có thể làm mô hình đưa ra dự đoán mong muốn. Một phản thực tốt phải đạt mục tiêu dự đoán, gần đầu vào ban đầu, ít thay đổi, hợp lý theo dữ liệu và khả thi trong bối cảnh thực tế. Cần giữ nguyên đặc trưng bất biến, áp dụng ràng buộc miền và quan hệ giữa các biến, đồng thời xem xét chi phí, thời gian, tính công bằng và độ ổn định. Quan trọng nhất, phản thực của mô hình chỉ mô tả hành vi dự đoán; nó không tự chứng minh rằng hành động được đề xuất sẽ gây ra kết quả đó trong thế giới thực.
