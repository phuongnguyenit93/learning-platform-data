# Phân biệt khả năng diễn giải nội tại với giải thích hậu nghiệm

Khi một mô hình đưa ra dự đoán, người dùng có thể cần biết vì sao mô hình chọn kết quả đó, yếu tố nào ảnh hưởng đến dự đoán và mức độ tin cậy của lời giải thích. Đây là nhu cầu về khả năng diễn giải mô hình (model interpretability) và giải thích mô hình (model explainability).

Hai hướng tiếp cận quan trọng là **khả năng diễn giải nội tại (intrinsic interpretability)** và **giải thích hậu nghiệm (post-hoc explanation)**. Với hướng nội tại, bản thân cấu trúc mô hình đủ đơn giản hoặc đủ minh bạch để con người kiểm tra trực tiếp. Với hướng hậu nghiệm, ta huấn luyện mô hình trước rồi dùng một phương pháp bổ sung để giải thích hành vi của mô hình đó. Hai hướng có thể hỗ trợ nhau, nhưng lời giải thích hậu nghiệm không biến một mô hình phức tạp thành mô hình minh bạch hoàn toàn.

Bài học thuộc chương **Giải thích mô hình** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Hiểu đúng hai hướng diễn giải giúp chọn mô hình phù hợp với yêu cầu kiểm toán, vận hành và ra quyết định, đồng thời tránh trình bày một lời giải thích như thể đó là bằng chứng nhân quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt khả năng diễn giải nội tại với giải thích hậu nghiệm.
2. Nhận diện các mô hình thường có cấu trúc dễ kiểm tra như mô hình tuyến tính, cây nông và mô hình luật.
3. Giải thích vì sao một mô hình đơn giản vẫn có thể khó hiểu khi feature phức tạp hoặc tương quan mạnh.
4. Phân biệt giải thích toàn cục và giải thích cục bộ.
5. Phân biệt phương pháp model-specific và model-agnostic.
6. Diễn giải hệ số, permutation importance, PDP/ICE, LIME và SHAP.
7. Hiểu mục đích và giới hạn của giải thích đối chứng (counterfactual).
8. Đánh giá độ trung thực, độ ổn định và tính hữu ích của lời giải thích.
9. Nhận biết khác biệt giữa giải thích mô hình, quan hệ tương quan và kết luận nhân quả.
10. Chọn phương pháp diễn giải phù hợp với người dùng, rủi ro và bối cảnh triển khai.

## 2. Khái niệm: interpretability và explainability

Trong thực tế, hai thuật ngữ interpretability và explainability đôi khi được dùng thay thế nhau. Có thể dùng cách phân biệt làm việc sau:

- **Interpretability** nhấn mạnh mức độ con người có thể hiểu cách mô hình biến đầu vào thành đầu ra.
- **Explainability** nhấn mạnh việc cung cấp thông tin hoặc lời giải thích giúp người dùng hiểu một dự đoán hay hành vi của mô hình.

Khả năng diễn giải thường gắn với cấu trúc mô hình và cách biểu diễn feature. Giải thích có thể đến từ chính mô hình hoặc từ một công cụ bên ngoài. Vì thuật ngữ chưa có một ranh giới thống nhất trong mọi tài liệu, khi viết báo cáo cần nêu rõ đang nói về tính minh bạch của mô hình hay một kỹ thuật giải thích cụ thể.

Một mô hình có thể dự đoán chính xác nhưng khó diễn giải. Ngược lại, mô hình dễ hiểu chưa chắc dự đoán tốt. Lựa chọn phù hợp phụ thuộc vào cả chất lượng dự đoán lẫn yêu cầu hiểu, kiểm soát và kiểm toán.

## 3. Khả năng diễn giải nội tại là gì?

Một mô hình có khả năng diễn giải nội tại khi người dùng có thể kiểm tra trực tiếp cấu trúc và quy tắc dự đoán của nó mà không cần huấn luyện thêm một mô hình giải thích khác.

Ví dụ:

- Mô hình hồi quy tuyến tính biểu diễn dự đoán bằng tổng có trọng số của các feature.
- Logistic Regression biểu diễn log-odds bằng tổ hợp tuyến tính của feature.
- Cây quyết định nông biểu diễn quyết định qua một số phép kiểm tra theo nhánh.
- Rule list biểu diễn dự đoán bằng danh sách quy tắc theo thứ tự.
- Generalized Additive Model (GAM) biểu diễn điểm dự đoán bằng tổng các hàm đóng góp theo từng feature; các đường hàm có thể được vẽ để kiểm tra.

Tính nội tại không chỉ là tên thuật toán. Số lượng feature, cách tạo feature, số nhánh, số quy tắc, tương tác và kiến thức của người đọc đều ảnh hưởng đến mức độ hiểu được mô hình.

## 4. Những họ mô hình thường dễ diễn giải

### 4.1. Hồi quy tuyến tính

Với hồi quy tuyến tính:

\[
\hat y=\beta_0+\sum_{j=1}^{p}\beta_jx_j.
\]

Hệ số \(\beta_j\) cho biết mức thay đổi dự đoán khi \(x_j\) tăng một đơn vị và các feature còn lại được giữ cố định trong mô hình. Cách diễn giải này phụ thuộc đơn vị đo và giả định dạng tuyến tính.

### 4.2. Logistic Regression

Với phân loại nhị phân:

\[
\log\frac{P(y=1\mid x)}{1-P(y=1\mid x)}
=\beta_0+\sum_{j=1}^{p}\beta_jx_j.
\]

Hệ số tác động tuyến tính lên log-odds. Khi \(x_j\) tăng một đơn vị, odds được nhân với \(e^{\beta_j}\), nếu giữ các feature khác cố định. Không nên diễn giải trực tiếp \(\beta_j\) là mức tăng xác suất cố định, vì quan hệ giữa log-odds và xác suất là phi tuyến.

### 4.3. Cây quyết định nông

Cây quyết định có thể được đọc từ gốc đến lá. Mỗi nút kiểm tra một điều kiện trên feature; đường đi đến lá tạo thành một quy tắc.

Cây sâu với hàng trăm nút sẽ khó hiểu dù thuật toán có cấu trúc minh bạch. Giới hạn độ sâu, số lá và số feature là một phần của thiết kế khả năng diễn giải.

### 4.4. Mô hình luật và mô hình cộng

Rule list hoặc rule set có thể thể hiện các điều kiện theo ngôn ngữ gần với quy trình nghiệp vụ. GAM cho phép quan sát đường đóng góp của từng feature. Những mô hình này có thể cân bằng tính linh hoạt và khả năng kiểm tra, nhưng vẫn cần đánh giá độ phức tạp, tương tác và độ ổn định.

## 5. Minh bạch không đồng nghĩa với dễ hiểu

Một mô hình có công thức công khai chưa chắc dễ diễn giải trong bối cảnh cụ thể:

- Hồi quy có hàng nghìn feature sau one-hot encoding có thể tạo bảng hệ số rất dài.
- Hệ số phụ thuộc đơn vị đo; một hệ số lớn không nhất thiết biểu thị feature quan trọng hơn.
- Feature tương quan mạnh có thể làm hệ số thay đổi đáng kể giữa các mẫu huấn luyện.
- Feature được tạo từ hàng chục phép biến đổi có thể khó liên hệ với khái niệm nghiệp vụ.
- Cây quá sâu có nhiều đường đi và ngoại lệ khó kiểm tra.
- Mô hình cộng có tương tác phức tạp có thể khó giải thích như một tổng đơn giản.

Do đó, cần đánh giá tính dễ hiểu của toàn bộ hệ thống: dữ liệu, feature, mô hình, ngưỡng quyết định và cách trình bày kết quả.

## 6. Giải thích hậu nghiệm là gì?

Giải thích hậu nghiệm được tạo sau khi mô hình dự đoán đã được huấn luyện. Phương pháp giải thích quan sát đầu vào, đầu ra hoặc hành vi của mô hình rồi tạo một biểu diễn dễ hiểu hơn.

Ví dụ:

- Tính mức giảm hiệu năng khi xáo trộn từng feature.
- Dùng SHAP để phân bổ chênh lệch giữa dự đoán và giá trị nền cho các feature.
- Dùng LIME để khớp một mô hình đơn giản quanh một quan sát cụ thể.
- Dùng PDP hoặc ICE để khảo sát cách dự đoán thay đổi khi thay đổi feature.
- Tìm một thay đổi đầu vào nhỏ làm dự đoán chuyển sang lớp khác.

Giải thích hậu nghiệm có thể áp dụng cho mô hình phức tạp mà không cần thay đổi mô hình đó. Tuy nhiên, kết quả là một phép xấp xỉ hoặc một phép đo hành vi; nó không nhất thiết mô tả toàn bộ cơ chế bên trong mô hình.

## 7. Phân loại phương pháp giải thích hậu nghiệm

Có thể phân loại theo hai trục:

| Trục | Nhóm | Ý nghĩa |
| --- | --- | --- |
| Phạm vi | Toàn cục (global) | Tóm tắt hành vi trên một tập dữ liệu hoặc quần thể |
| Phạm vi | Cục bộ (local) | Giải thích một dự đoán hoặc một vùng nhỏ |
| Phụ thuộc mô hình | Model-specific | Khai thác cấu trúc riêng của một họ mô hình |
| Phụ thuộc mô hình | Model-agnostic | Chỉ cần truy cập đầu vào và đầu ra của mô hình |

Một phương pháp có thể nằm ở nhiều vị trí trên hai trục. Ví dụ, SHAP có các bộ giải thích chuyên biệt cho cây và cũng có cách tiếp cận tổng quát; SHAP values có thể được tổng hợp toàn cục hoặc dùng cho một quan sát.

## 8. Giải thích toàn cục và giải thích cục bộ

**Giải thích toàn cục** trả lời các câu hỏi như:

- Feature nào thường ảnh hưởng nhiều đến dự đoán?
- Mô hình có xu hướng tăng điểm khi một feature tăng hay không?
- Mô hình có hành vi khác nhau giữa các nhóm dữ liệu không?

**Giải thích cục bộ** trả lời:

- Vì sao quan sát này được dự đoán là positive?
- Những feature nào đẩy dự đoán lên hoặc kéo dự đoán xuống?
- Thay đổi nào có thể làm quyết định đổi chiều?

Giải thích cục bộ không tự động suy ra hành vi toàn cục. Một mô hình có thể dùng các quy tắc khác nhau ở những vùng dữ liệu khác nhau. Ngược lại, feature có tầm quan trọng trung bình cao không nhất thiết ảnh hưởng mạnh đến mọi quan sát.

## 9. Diễn giải hệ số của mô hình tuyến tính

Với mô hình tuyến tính, dấu của hệ số cho biết hướng liên hệ trong mô hình khi giữ các feature khác cố định. Độ lớn phụ thuộc thang đo:

- Nếu feature đo bằng đồng, hệ số biểu diễn tác động theo một đồng.
- Nếu feature được chuẩn hóa, hệ số biểu diễn tác động theo một độ lệch chuẩn.
- Nếu feature được log-transform, hệ số tương ứng với thay đổi trên thang log.
- Nếu feature categorical được one-hot encode, hệ số so sánh một nhóm với nhóm tham chiếu theo cách mã hóa.

Không so sánh trực tiếp độ lớn hệ số của feature ở đơn vị khác nhau. Cũng không diễn giải hệ số như quan hệ nhân quả. Khi feature tương quan mạnh, hệ số riêng lẻ có thể không ổn định hoặc đổi dấu dù dự đoán tổng thể tương đối ổn định.

## 10. Permutation feature importance

Permutation importance đo mức thay đổi hiệu năng khi xáo trộn giá trị của một feature trên tập đánh giá:

1. Tính metric gốc trên tập validation hoặc test.
2. Xáo trộn một feature, giữ các feature khác.
3. Tính lại metric.
4. Lặp lại nhiều lần và lấy trung bình, độ lệch chuẩn của mức giảm metric.

Nếu xáo trộn feature làm metric giảm mạnh, mô hình đang phụ thuộc vào thông tin của feature đó trên tập đánh giá.

Ưu điểm:

- Có thể dùng với nhiều loại mô hình.
- Đo mức đóng góp theo một metric cụ thể.
- Có thể thực hiện trên dữ liệu giữ ngoài quá trình fit.

Giới hạn:

- Feature tương quan có thể thay thế thông tin cho nhau, khiến importance riêng lẻ thấp.
- Xáo trộn có thể tạo tổ hợp feature không thực tế.
- Kết quả phụ thuộc tập đánh giá, metric và số lần lặp.
- Importance không cho biết quan hệ dương/âm hoặc tác động nhân quả.

## 11. Partial Dependence Plot và Individual Conditional Expectation

Partial Dependence Plot (PDP) ước lượng dự đoán trung bình khi đặt một hoặc một vài feature vào các giá trị quan tâm, đồng thời lấy trung bình trên các feature còn lại.

PDP hữu ích để nhìn xu hướng toàn cục, nhưng khi feature có tương quan mạnh, phép thay giá trị có thể tạo ra điểm dữ liệu nằm ngoài phân phối thực tế.

Individual Conditional Expectation (ICE) vẽ đường dự đoán cho từng quan sát khi thay đổi một feature. Các đường ICE cho thấy hiệu ứng không đồng nhất giữa các quan sát mà đường trung bình PDP có thể che khuất.

Accumulated Local Effects (ALE) là một lựa chọn khi feature tương quan: nó tổng hợp thay đổi dự đoán cục bộ trong các khoảng dữ liệu quan sát được, giúp giảm một số vấn đề ngoại suy của PDP. ALE vẫn là mô tả hành vi mô hình, không phải hiệu ứng nhân quả.

## 12. LIME: mô hình thay thế cục bộ

LIME (Local Interpretable Model-agnostic Explanations) giải thích một dự đoán bằng cách:

1. Chọn quan sát cần giải thích.
2. Tạo các điểm lân cận bằng cách perturb feature.
3. Hỏi mô hình gốc dự đoán cho các điểm đó.
4. Gán trọng số cao hơn cho điểm gần quan sát cần giải thích.
5. Fit một mô hình đơn giản, thường là tuyến tính thưa, trên vùng lân cận.
6. Dùng hệ số của mô hình thay thế làm lời giải thích cục bộ.

LIME dễ trình bày vì có thể cho biết các feature nào ủng hộ hoặc chống lại dự đoán quanh một điểm.

Giới hạn:

- Kết quả phụ thuộc cách lấy mẫu lân cận và kernel distance.
- Perturbation có thể tạo quan sát không hợp lệ hoặc không thực tế.
- Các lần chạy khác nhau có thể tạo lời giải thích khác nhau.
- Mô hình thay thế chỉ cần gần đúng cục bộ; nó có thể không phản ánh hành vi ngoài vùng đó.

Khi dùng LIME, cần ghi rõ phạm vi cục bộ, cách tạo perturbation, seed và độ trung thực của mô hình thay thế quanh quan sát.

## 13. SHAP: phân bổ đóng góp theo Shapley values

SHAP dựa trên Shapley values trong lý thuyết trò chơi hợp tác. Ý tưởng là phân bổ chênh lệch giữa dự đoán của một quan sát và giá trị nền cho các feature theo cách thỏa một số tính chất toán học dưới định nghĩa trò chơi đã chọn.

Dạng biểu diễn cộng thường được viết:

\[
f(x)=\phi_0+\sum_{j=1}^{p}\phi_j,
\]

trong đó:

- \(f(x)\) là đầu ra mô hình trên quan sát.
- \(\phi_0\) là giá trị nền.
- \(\phi_j\) là đóng góp được gán cho feature j.

SHAP có thể giải thích một dự đoán riêng lẻ bằng cách cho thấy feature nào làm đầu ra cao hơn hoặc thấp hơn giá trị nền. Tổng hợp trị tuyệt đối SHAP trên nhiều quan sát tạo một cách xem tầm quan trọng toàn cục.

Các bộ giải thích có thể khai thác cấu trúc của cây, mô hình tuyến tính hoặc dùng cách tiếp cận tổng quát. Lựa chọn background data, cách xử lý feature phụ thuộc và loại đầu ra (raw score, log-odds hay probability) ảnh hưởng đến diễn giải.

SHAP không chứng minh feature là nguyên nhân. Khi feature tương quan, cách phân bổ đóng góp phụ thuộc giả định về cách kết hợp hoặc điều kiện hóa feature.

## 14. Giải thích đối chứng (counterfactual explanation)

Counterfactual trả lời câu hỏi: “Một thay đổi nhỏ nào trên đầu vào có thể làm dự đoán chuyển sang kết quả khác?”

Ví dụ, một hồ sơ vay bị từ chối có thể được minh họa bằng một kịch bản giả định trong đó thu nhập tăng hoặc tỷ lệ nợ giảm đủ để mô hình dự đoán sang nhóm chấp thuận.

Một counterfactual hữu ích cần:

- **Gần:** thay đổi ít so với hồ sơ gốc theo một thước đo có ý nghĩa.
- **Hợp lệ:** tuân thủ miền giá trị và ràng buộc dữ liệu.
- **Khả thi:** không yêu cầu thay đổi không thể thực hiện.
- **Đa dạng:** có thể đưa ra nhiều phương án nếu tồn tại nhiều hướng.
- **Nhất quán:** không dựa vào feature bất biến hoặc không thể tác động.

Counterfactual là một kịch bản thay đổi đầu vào khiến mô hình đổi dự đoán. Nó không chứng minh rằng thực hiện thay đổi đó ngoài đời sẽ tạo ra kết quả mong muốn, vì quan hệ nhân quả và các yếu tố không quan sát có thể khác với mô hình.

## 15. Mô hình thay thế toàn cục và giới hạn của chúng

Surrogate model là mô hình đơn giản được huấn luyện để bắt chước dự đoán của mô hình gốc:

1. Chọn dữ liệu đại diện cho vùng cần mô tả.
2. Dùng mô hình gốc tạo nhãn hoặc score.
3. Huấn luyện mô hình dễ hiểu để dự đoán đầu ra của mô hình gốc.
4. Đo độ trung thực (fidelity) giữa surrogate và mô hình gốc.

Surrogate có thể là cây nông, mô hình tuyến tính hoặc rule list. Nếu fidelity thấp, không nên trình bày surrogate như một mô tả đáng tin cậy của mô hình gốc. Nếu fidelity cao trên tập mẫu nhưng thấp ở vùng quan trọng khác, phạm vi kết luận phải được giới hạn.

Surrogate giải thích mô hình gốc, không phải ground truth. Nó có thể học lại sai lệch hoặc hành vi không mong muốn của mô hình gốc.

## 16. So sánh hai hướng tiếp cận

| Tiêu chí | Diễn giải nội tại | Giải thích hậu nghiệm |
| --- | --- | --- |
| Nguồn giải thích | Cấu trúc của mô hình | Phương pháp phân tích bên ngoài |
| Thời điểm | Có sẵn khi thiết kế và huấn luyện | Thường áp dụng sau khi mô hình đã fit |
| Phạm vi | Quy tắc/quan hệ của mô hình | Có thể toàn cục hoặc cục bộ |
| Mô hình | Thường là mô hình đơn giản hoặc cấu trúc minh bạch | Có thể áp dụng cho mô hình phức tạp |
| Rủi ro | Cấu trúc vẫn có thể quá lớn hoặc feature khó hiểu | Lời giải thích có thể xấp xỉ, không ổn định hoặc sai phạm vi |
| Kiểm chứng | Kiểm tra cấu trúc, hệ số, quy tắc và giả định | Kiểm tra fidelity, faithfulness, stability và perturbation |
| Câu hỏi phù hợp | Mô hình tự hoạt động như thế nào? | Vì sao mô hình này đưa ra dự đoán đó? |

Không có một phương pháp giải thích hậu nghiệm nào biến mọi mô hình thành mô hình có thể kiểm tra đầy đủ. Nếu yêu cầu minh bạch là bắt buộc, cần xem xét mô hình nội tại ngay từ thiết kế.

## 17. Ví dụ lựa chọn trong bài toán thực tế

Giả sử một ngân hàng dự đoán nguy cơ khách hàng trễ hạn:

- Nếu cần một chính sách dễ kiểm toán, số feature ít và quan hệ tương đối đơn giản, Logistic Regression hoặc cây nông có thể là baseline minh bạch.
- Nếu mô hình phức tạp cải thiện đáng kể hiệu năng, có thể dùng SHAP hoặc permutation importance để phân tích hành vi, nhưng cần kiểm tra độ trung thực và giới hạn của lời giải thích.
- Nếu khách hàng cần hiểu yếu tố liên quan đến quyết định cá nhân, một giải thích cục bộ có thể hữu ích, nhưng phải tránh trình bày tương quan như nguyên nhân.
- Nếu cần đưa ra hành động có thể thực hiện, counterfactual phải tuân thủ ràng buộc nghiệp vụ, pháp lý và khả năng thay đổi thực tế.

Trong mọi trường hợp, cần đánh giá hiệu năng, độ ổn định, fairness, chất lượng dữ liệu và khả năng giám sát sau triển khai.

## 18. Thực hành Python: diễn giải mô hình Logistic Regression

Ví dụ dùng dữ liệu ung thư vú có sẵn trong scikit-learn. Mục tiêu là xem cách mô hình tuyến tính biểu diễn hệ số và cách chuẩn hóa feature giúp các hệ số dễ so sánh hơn về đơn vị. Trong dataset này, nhãn 0 là malignant và nhãn 1 là benign; cần đọc mapping nhãn trước khi diễn giải dấu hệ số.

~~~python
import numpy as np
import pandas as pd
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, classification_report

data = load_breast_cancer()
X = pd.DataFrame(data.data, columns=data.feature_names)
y = data.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=5000),
)
model.fit(X_train, y_train)

probability = model.predict_proba(X_test)[:, 1]
prediction = model.predict(X_test)
print("ROC-AUC:", roc_auc_score(y_test, probability))
print(classification_report(y_test, prediction, target_names=data.target_names))

classifier = model.named_steps["logisticregression"]
coefficients = pd.Series(
    classifier.coef_[0],
    index=data.feature_names,
).sort_values(key=np.abs, ascending=False)

print("Intercept:", classifier.intercept_[0])
print("Largest standardized coefficients:")
print(coefficients.head(10))
~~~

Do feature đã được chuẩn hóa, hệ số mô tả thay đổi log-odds khi feature tăng một độ lệch chuẩn, giữ các feature khác cố định. Hệ số dương làm tăng log-odds của lớp 1 (benign), hệ số âm làm giảm log-odds của lớp 1. Các feature trong dữ liệu có thể tương quan mạnh, vì vậy hệ số riêng lẻ không phải bằng chứng về nguyên nhân và có thể không ổn định giữa các mẫu train.

## 19. Thực hành Python: giải thích hậu nghiệm bằng permutation importance

Ví dụ tiếp tục dùng một random forest. Permutation importance được tính trên test set chưa dùng để fit; metric là ROC-AUC. Giá trị giảm metric càng lớn thì mô hình càng phụ thuộc vào feature đó theo phép đo này.

~~~python
import pandas as pd
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score

data = load_breast_cancer()
X = pd.DataFrame(data.data, columns=data.feature_names)
y = data.target

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

model = RandomForestClassifier(
    n_estimators=400,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

probability = model.predict_proba(X_test)[:, 1]
print("Test ROC-AUC:", roc_auc_score(y_test, probability))

result = permutation_importance(
    model,
    X_test,
    y_test,
    scoring="roc_auc",
    n_repeats=20,
    random_state=42,
    n_jobs=-1,
)

importance = pd.DataFrame({
    "feature": X.columns,
    "importance_mean": result.importances_mean,
    "importance_std": result.importances_std,
}).sort_values("importance_mean", ascending=False)

print(importance.head(10))
~~~

Permutation importance là giải thích toàn cục theo tập test và metric đã chọn. Khi các feature tương quan, xáo trộn một feature có thể không làm giảm metric nhiều vì feature khác giữ thông tin tương tự. Hãy xem cả nhóm feature tương quan và độ lệch chuẩn qua các lần hoán vị.

## 20. Thực hành Python: PDP và ICE

PDP/ICE có thể dùng để xem dự đoán thay đổi ra sao khi thay đổi một feature. Ví dụ dưới đây tạo PDP và các đường ICE cho một vài feature của random forest:

~~~python
import matplotlib.pyplot as plt
from sklearn.inspection import PartialDependenceDisplay

features_to_plot = ["mean radius", "mean texture"]
PartialDependenceDisplay.from_estimator(
    model,
    X_test,
    features=features_to_plot,
    kind="both",
    subsample=100,
    random_state=42,
)
plt.tight_layout()
plt.show()
~~~

Đường PDP là xu hướng trung bình; các đường ICE là phản ứng của từng quan sát được lấy mẫu. Nếu các đường ICE khác nhau nhiều, tác động của feature không đồng nhất. Trước khi kết luận, cần kiểm tra phân phối feature và mối tương quan vì PDP có thể đánh giá mô hình tại các tổ hợp feature ít hoặc không xuất hiện trong dữ liệu thật.

## 21. Đánh giá chất lượng lời giải thích

Không nên đánh giá lời giải thích chỉ bằng việc nó trông hợp lý. Một số tiêu chí quan trọng:

- **Faithfulness:** lời giải thích phản ánh hành vi thực của mô hình đến mức nào.
- **Fidelity:** mô hình thay thế bắt chước mô hình gốc tốt đến đâu trong phạm vi đã chọn.
- **Stability:** lời giải thích có thay đổi quá nhiều khi đầu vào thay đổi rất nhỏ hoặc khi chạy lại hay không.
- **Consistency:** các trường hợp tương tự có nhận lời giải thích tương tự trong điều kiện phù hợp hay không.
- **Sparsity:** lời giải thích có tập trung vào số lượng feature vừa đủ để người đọc hiểu không.
- **Completeness:** lời giải thích có bỏ sót yếu tố quan trọng đối với quyết định không.
- **Actionability:** người nhận có thể dùng thông tin đó để kiểm tra hoặc hành động phù hợp không.

Các tiêu chí có thể xung đột. Lời giải thích rất ngắn có thể dễ hiểu nhưng bỏ sót tương tác; lời giải thích chi tiết có thể trung thực hơn nhưng quá khó đọc. Cần nêu rõ mục đích và người dùng mục tiêu.

## 22. Kiểm tra độ trung thực và độ ổn định

Một số phép kiểm tra thực tế:

1. **Perturbation test:** thay đổi feature được cho là quan trọng và kiểm tra dự đoán có thay đổi theo hướng giải thích không.
2. **Feature removal:** loại bỏ hoặc làm nhiễu feature quan trọng rồi đo thay đổi metric.
3. **Seed stability:** chạy phương pháp giải thích với nhiều seed và so sánh thứ hạng/đóng góp.
4. **Local fidelity:** với LIME hoặc surrogate, đo sai số của mô hình thay thế trên vùng lân cận.
5. **Subgroup analysis:** kiểm tra lời giải thích trên các nhóm có đặc điểm khác nhau.
6. **Sanity checks:** kiểm tra xem lời giải thích có thay đổi khi trọng số mô hình hoặc nhãn bị xáo trộn theo phép thử phù hợp hay không.

Không có một kiểm tra đơn lẻ chứng minh lời giải thích hoàn hảo. Cần kết hợp phép đo định lượng, đánh giá chuyên gia và kiểm tra tính hợp lệ theo miền nghiệp vụ.

## 23. Giới hạn: giải thích không phải nhân quả

Một lời giải thích có thể cho biết mô hình dựa vào feature nào, nhưng không tự trả lời điều gì sẽ xảy ra nếu con người can thiệp vào feature đó.

Ví dụ, SHAP cho thấy thu nhập có đóng góp lớn trong dự đoán rủi ro tín dụng. Điều này không chứng minh tăng thu nhập một lượng nhất định sẽ làm xác suất vỡ nợ giảm đúng theo đóng góp SHAP. Quan hệ có thể bị ảnh hưởng bởi tuổi, nghề nghiệp, lịch sử tín dụng, cách thu thập dữ liệu và các biến không quan sát.

Muốn kết luận nhân quả cần thiết kế nghiên cứu phù hợp như thí nghiệm, quasi-experiment hoặc causal inference với giả định được nêu rõ. Công cụ giải thích mô hình thông thường không thay thế các phương pháp đó.

## 24. Rủi ro và quy trình lựa chọn phương pháp

### 24.1. Rủi ro thường gặp

| Rủi ro | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Xem SHAP/LIME như nguyên nhân | Nhầm đóng góp dự đoán với tác động can thiệp | Nêu rõ giải thích chỉ mô tả mô hình |
| Dùng hệ số để xếp hạng feature khác đơn vị | Độ lớn phụ thuộc scale | Chuẩn hóa phù hợp và nêu đơn vị |
| Bỏ qua feature tương quan | Importance/hệ số có thể bị chia sẻ hoặc bất ổn | Phân tích nhóm feature và độ ổn định |
| Tin một lời giải thích cục bộ cho toàn bộ mô hình | Một vùng không đại diện toàn cục | Ghi rõ phạm vi và phân tích nhiều vùng |
| Dùng perturbation không thực tế | Giải thích dựa trên điểm ngoài phân phối | Thiết kế perturbation có ràng buộc |
| Chỉ chọn ví dụ giải thích thuận mắt | Che giấu trường hợp thất bại | Lấy mẫu đại diện và phân tích subgroup |
| Không kiểm tra fidelity | Surrogate có thể không bắt chước mô hình gốc | Báo cáo sai số/fidelity |
| Dùng feature nhạy cảm hoặc proxy thiếu kiểm soát | Có thể che giấu phân biệt đối xử | Audit fairness và feature lineage |
| Giải thích thay đổi theo phiên bản | Khó kiểm toán và tái lập | Version hóa mô hình, dữ liệu, explainer và seed |

### 24.2. Quy trình lựa chọn

1. Xác định ai cần lời giải thích: nhà phát triển, chuyên gia nghiệp vụ, kiểm toán viên hay người chịu tác động.
2. Xác định câu hỏi: hiểu toàn cục, một dự đoán, thứ hạng feature hay phương án thay đổi.
3. Đánh giá yêu cầu minh bạch có bắt buộc từ đầu hay có thể dùng giải thích hậu nghiệm.
4. Tạo baseline nội tại như Logistic Regression, cây nông hoặc mô hình cộng.
5. So sánh hiệu năng và chi phí của baseline với mô hình phức tạp hơn.
6. Nếu dùng post-hoc, chọn phương pháp phù hợp với mô hình và phạm vi.
7. Kiểm tra faithfulness, fidelity, stability, dữ liệu nền và các nhóm con.
8. Ghi rõ giới hạn, đơn vị, phạm vi áp dụng và giả định.
9. Theo dõi lời giải thích khi dữ liệu, mô hình hoặc quy trình nghiệp vụ thay đổi.

## 25. Bài tập, đáp án và checklist

Các tình huống và số liệu dưới đây là **giả định để luyện tập**, không phải kết quả của một hệ thống thực tế.

### Bài A — Chọn hướng diễn giải

Một tổ chức cần mô hình chấm điểm rủi ro. Kiểm toán viên yêu cầu có thể kiểm tra quy tắc dự đoán trực tiếp.

1. Vì sao Logistic Regression hoặc cây nông là baseline phù hợp?
2. Vì sao SHAP trên một mô hình phức tạp không hoàn toàn thay thế yêu cầu minh bạch nội tại?
3. Những yếu tố nào có thể làm một mô hình tuyến tính khó diễn giải?

### Bài B — Toàn cục hay cục bộ

Một chuyên viên muốn biết vì sao một hồ sơ cụ thể bị từ chối. Nhóm phát triển muốn biết feature nào ảnh hưởng nhiều nhất trên toàn bộ tập dữ liệu.

1. Câu hỏi thứ nhất cần giải thích local hay global?
2. Câu hỏi thứ hai cần loại giải thích nào?
3. Vì sao không thể dùng một giải thích cục bộ để kết luận về toàn bộ mô hình?

### Bài C — Chọn phương pháp

Một mô hình random forest cần được phân tích. Nhóm muốn đo mức giảm ROC-AUC khi xáo trộn từng feature và xem xu hướng dự đoán theo một feature liên tục.

1. Phương pháp nào phù hợp cho câu hỏi thứ nhất?
2. Phương pháp nào phù hợp cho câu hỏi thứ hai?
3. Cần lưu ý gì khi các feature có tương quan mạnh?

### Bài D — SHAP và nhân quả

SHAP cho thấy một feature có đóng góp dương lớn vào dự đoán nguy cơ bệnh.

1. Có thể kết luận feature đó gây ra bệnh không?
2. SHAP đang mô tả điều gì?
3. Cần loại bằng chứng nào để nghiên cứu quan hệ nhân quả?

### Bài E — Kiểm tra lời giải thích

LIME đưa ra danh sách feature khác nhau đáng kể khi chạy lại trên cùng một quan sát với seed khác nhau.

1. Đây là vấn đề liên quan đến tiêu chí nào?
2. Nên kiểm tra những thành phần nào của LIME?
3. Làm thế nào báo cáo kết quả có trách nhiệm?

### Gợi ý đáp án

**Bài A.**

1. Hai mô hình có cấu trúc có thể kiểm tra trực tiếp, phù hợp để làm baseline minh bạch.
2. SHAP là phương pháp hậu nghiệm, phụ thuộc dữ liệu nền và giả định phân bổ đóng góp; nó không làm cấu trúc mô hình gốc trở nên đơn giản.
3. Quá nhiều feature, one-hot encoding lớn, biến đổi khó hiểu, đa cộng tuyến và hệ số phụ thuộc scale.

**Bài B.**

1. Local.
2. Global.
3. Hành vi mô hình có thể khác nhau giữa các vùng dữ liệu; một quan sát không đại diện cho toàn bộ phân phối.

**Bài C.**

1. Permutation importance.
2. PDP, ICE hoặc ALE.
3. Feature tương quan có thể thay thế thông tin cho nhau; permutation có thể đánh giá thấp importance riêng lẻ và PDP có thể tạo tổ hợp ngoài phân phối.

**Bài D.**

1. Không.
2. SHAP phân bổ đóng góp của feature vào đầu ra mô hình theo một định nghĩa nền và giả định nhất định.
3. Cần thiết kế nghiên cứu nhân quả, thí nghiệm hoặc phương pháp causal inference với giả định rõ.

**Bài E.**

1. Stability.
2. Cách perturbation, phân phối lân cận, kernel width, feature selection, seed và local fidelity.
3. Báo cáo biến động qua nhiều lần chạy, giới hạn vùng giải thích và không chọn một kết quả thuận mắt làm kết luận duy nhất.

### Checklist

**Chọn mô hình và hướng diễn giải**

- [ ] Đã xác định người nhận và câu hỏi cần giải thích.
- [ ] Đã phân biệt interpretability với explainability.
- [ ] Đã đánh giá baseline nội tại trước khi chọn mô hình phức tạp.
- [ ] Đã xem xét độ phức tạp của feature, tương quan và cách mã hóa.
- [ ] Đã phân biệt global/local và model-specific/model-agnostic.

**Tạo và kiểm chứng lời giải thích**

- [ ] Đã chọn phương pháp phù hợp: hệ số, permutation, PDP/ICE/ALE, LIME, SHAP hoặc counterfactual.
- [ ] Đã ghi rõ tập dữ liệu nền, metric, seed, phiên bản và phạm vi.
- [ ] Đã đánh giá faithfulness/fidelity và stability.
- [ ] Đã kiểm tra feature tương quan và subgroup.
- [ ] Đã kiểm tra tính hợp lệ, khả thi của perturbation/counterfactual.
- [ ] Đã tránh diễn giải đóng góp dự đoán thành quan hệ nhân quả.

**Báo cáo và vận hành**

- [ ] Đã nêu giới hạn và giả định của phương pháp.
- [ ] Đã phân biệt score, xác suất và quyết định theo threshold.
- [ ] Đã kiểm tra rủi ro fairness và feature proxy.
- [ ] Đã version hóa mô hình và quy trình giải thích.
- [ ] Đã có kế hoạch theo dõi khi dữ liệu hoặc mô hình thay đổi.

Ghi nhớ:

- Diễn giải nội tại dựa trên cấu trúc mô hình; giải thích hậu nghiệm phân tích mô hình sau khi đã huấn luyện.
- Mô hình đơn giản không tự động dễ hiểu nếu feature quá phức tạp, nhiều hoặc tương quan mạnh.
- Giải thích toàn cục mô tả xu hướng chung; giải thích cục bộ tập trung vào một dự đoán hoặc vùng nhỏ.
- Hệ số, permutation importance, PDP/ICE/ALE, LIME, SHAP và counterfactual trả lời các câu hỏi khác nhau.
- Lời giải thích cần được kiểm tra về faithfulness, fidelity, stability và tính hợp lệ theo miền dữ liệu.
- Giải thích mô hình mô tả hành vi dự đoán, không tự chứng minh quan hệ nhân quả.
- Nếu yêu cầu kiểm toán đòi hỏi minh bạch trực tiếp, cần xem xét khả năng diễn giải nội tại từ giai đoạn thiết kế mô hình.

Trong module **AI_MACHINE_LEARNING**, phân biệt khả năng diễn giải nội tại với giải thích hậu nghiệm giúp lựa chọn đúng công cụ cho từng câu hỏi, cân bằng chất lượng dự đoán với yêu cầu minh bạch và truyền đạt kết quả một cách có trách nhiệm. Một lời giải thích chỉ hữu ích khi phạm vi, giả định và giới hạn của nó được trình bày rõ ràng.
