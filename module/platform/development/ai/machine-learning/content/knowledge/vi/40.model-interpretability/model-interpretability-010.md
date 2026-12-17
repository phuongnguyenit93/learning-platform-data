# Truyền đạt giải thích mà không suy diễn thành kết luận nhân quả

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt giải thích dự đoán của mô hình với kết luận về quan hệ nhân quả.
2. Nhận diện phạm vi mà global explanation và local explanation có thể hỗ trợ.
3. Diễn giải feature importance, permutation importance, SHAP và LIME đúng giới hạn.
4. Giải thích vì sao PDP, ICE và counterfactual không tự chứng minh tác động nhân quả.
5. Nhận diện confounding, correlation, multicollinearity và các vấn đề dữ liệu quan sát.
6. Phân biệt câu hỏi dự đoán với câu hỏi can thiệp hoặc chính sách.
7. Đánh giá độ ổn định, tính trung thực và độ bất định của lời giải thích.
8. Truyền đạt kết quả theo đối tượng mà không phóng đại mức độ chắc chắn.
9. Nêu rõ baseline, population, thời điểm, phiên bản mô hình và giới hạn của explanation.
10. Biết khi nào cần một thiết kế nghiên cứu nhân quả riêng trước khi khuyến nghị hành động.

Bài thuộc chương **Giải thích mô hình** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm của bài là truyền đạt điều mô hình đã học và cách nó tạo ra dự đoán mà không biến một mối liên hệ thống kê thành tuyên bố nguyên nhân-kết quả. Một explanation có thể hữu ích để kiểm tra mô hình, phát hiện pattern hoặc hỗ trợ quyết định; bản thân nó không cho biết điều gì sẽ xảy ra nếu ta chủ động thay đổi một yếu tố trong thế giới thực.

## 1. Vì sao cách diễn đạt explanation rất quan trọng?

Giả sử một mô hình dự đoán khách hàng có nguy cơ rời bỏ dịch vụ trong 30 ngày tới. Explanation cho một khách hàng cho thấy số lần liên hệ hỗ trợ gần đây và số ngày không đăng nhập có đóng góp lớn vào điểm rủi ro.

Có hai cách truyền đạt:

- **Diễn đạt phù hợp:** “Trong mô hình hiện tại, số ngày không đăng nhập và số lần liên hệ hỗ trợ gần đây góp phần làm điểm rủi ro dự đoán của khách hàng này cao hơn.”
- **Diễn đạt suy diễn nhân quả:** “Không đăng nhập khiến khách hàng rời bỏ; nếu giảm số ngày không đăng nhập thì chắc chắn khách hàng sẽ ở lại.”

Câu thứ hai đi xa hơn bằng chứng. Mô hình dự đoán có thể sử dụng dữ liệu quan sát, trong đó các yếu tố liên quan với nhau. Explanation mô tả cách mô hình kết hợp tín hiệu để tạo dự đoán; nó không tự chứng minh tác động của một can thiệp.

Diễn đạt quá mức có thể dẫn tới quyết định sai: đầu tư vào một hành động không có tác dụng, gây bất lợi cho một nhóm người, hoặc tạo cảm giác chắc chắn giả tạo cho người dùng.

## 2. Phân biệt ba loại câu hỏi

| Câu hỏi | Mục tiêu | Ví dụ |
|---|---|---|
| Dự đoán (prediction) | Ước lượng outcome chưa biết | Khách hàng nào có nguy cơ rời bỏ? |
| Giải thích mô hình (model explanation) | Mô tả vì sao mô hình đưa ra dự đoán | Những feature nào làm score của khách hàng tăng? |
| Nhân quả (causal inference) | Ước lượng outcome thay đổi thế nào dưới can thiệp | Nếu cung cấp ưu đãi, xác suất rời bỏ có giảm không? |

Ba câu hỏi có thể liên quan nhưng không thay thế nhau. Một feature rất hữu ích để dự đoán chưa chắc là đòn bẩy có thể can thiệp. Ngược lại, một yếu tố có tác động nhân quả nhưng ít biến thiên trong dữ liệu có thể không đứng đầu bảng feature importance.

## 3. Explanation mô tả điều gì?

Một explanation luôn gắn với một đối tượng cụ thể:

- Mô hình và phiên bản nào?
- Dữ liệu hoặc quan sát nào?
- Đầu ra nào đang được giải thích: class, score, log-odds hay xác suất?
- Baseline hoặc background dataset nào?
- Phương pháp giải thích và tham số nào?
- Phạm vi dữ liệu nào được dùng để tính explanation?

Ví dụ, SHAP value của feature có thể biểu diễn đóng góp của feature đó vào chênh lệch giữa dự đoán hiện tại và giá trị nền theo một cách phân bổ cụ thể. Nó không mặc định biểu diễn thay đổi của outcome khi can thiệp feature.

Không báo “feature X làm outcome tăng 0,2” nếu kết quả thực tế chỉ là “feature X đóng góp +0,2 vào score theo thang của mô hình”. Hãy ghi rõ đơn vị và thang đầu ra.

## 4. Global explanation và local explanation

### 4.1. Global explanation

Global explanation mô tả hành vi mô hình trên một tập dữ liệu hoặc population:

- Feature nào thường có ảnh hưởng lớn đến dự đoán?
- Mô hình phản ứng ra sao khi một feature thay đổi?
- Có pattern hoặc tương tác nào nổi bật?

Global explanation có thể che giấu khác biệt giữa các nhóm. Một feature có importance thấp toàn cục vẫn có thể rất quan trọng cho một segment nhỏ.

### 4.2. Local explanation

Local explanation giải thích một dự đoán hoặc một nhóm quan sát cụ thể:

- Vì sao mô hình đưa ra score này cho bản ghi A?
- Những feature nào đẩy dự đoán lên hoặc xuống so với baseline?
- Những thay đổi đầu vào nào làm mô hình đổi quyết định?

Local explanation không tự động đại diện cho toàn bộ population. Không suy rộng kết quả của một khách hàng thành quy luật cho mọi khách hàng.

## 5. Feature importance: hữu ích nhưng không phải tác động nhân quả

Feature importance là nhóm phương pháp xếp hạng feature theo một định nghĩa đóng góp hoặc mức độ liên quan với dự đoán.

Các loại phổ biến:

- Importance nội tại của cây, như impurity-based importance.
- Permutation importance dựa trên mức suy giảm metric khi xáo trộn một feature.
- Attribution theo một baseline, như SHAP.
- Hệ số mô hình tuyến tính sau khi đã xem xét scale và regularization.

Mỗi phương pháp trả lời một câu hỏi khác nhau. Thứ hạng có thể thay đổi theo metric, dataset, background, feature correlation và cách xử lý các feature tương quan.

Không viết “feature quan trọng nhất là nguyên nhân chính của outcome”. Cách diễn đạt an toàn hơn: “Theo phương pháp permutation importance trên tập validation này, việc xáo trộn feature X làm metric giảm nhiều nhất.”

## 6. Permutation importance

Permutation importance đo mức thay đổi hiệu năng khi hoán vị giá trị của một feature trên tập đánh giá:

\[
I_j = S(f,X,y)-S(f,X_{\pi(j)},y),
\]

trong đó \(S\) là score (càng cao càng tốt), \(X_{\pi(j)}\) là dữ liệu có cột \(j\) được xáo trộn.

Nếu metric là loss càng thấp càng tốt, cần định nghĩa dấu tương ứng để importance dương biểu thị loss tăng khi feature bị xáo trộn.

### 6.1. Ưu điểm

- Có thể dùng với nhiều loại estimator.
- Đo ảnh hưởng lên metric đã chọn.
- Có thể tính trên validation/test độc lập.
- Dễ giải thích hơn một số attribution phức tạp.

### 6.2. Hạn chế

- Nếu feature tương quan mạnh, thông tin của feature bị xáo trộn có thể vẫn được feature khác giữ lại; importance riêng lẻ có thể thấp.
- Hoán vị phá vỡ cấu trúc phân phối hoặc quan hệ giữa các cột, tạo bản ghi không thực tế.
- Kết quả phụ thuộc metric, tập đánh giá và random seed.
- Importance thấp không chứng minh feature không liên quan đến outcome.

Nếu nhiều feature tạo thành một nhóm tương quan, cân nhắc permutation theo nhóm, ablation hoặc phân tích có điều kiện phù hợp với câu hỏi.

## 7. SHAP: phân bổ đóng góp vào dự đoán

SHAP dựa trên ý tưởng Shapley values trong lý thuyết trò chơi để phân bổ chênh lệch giữa dự đoán và giá trị nền cho các feature.

Một dạng biểu diễn:

\[
f(x)=\phi_0+\sum_{j=1}^{p}\phi_j,
\]

trong đó:

- \(f(x)\): đầu ra mô hình trên quan sát \(x\), theo thang mà explainer đang giải thích.
- \(\phi_0\): giá trị nền.
- \(\phi_j\): attribution của feature \(j\).

### 7.1. Cách diễn giải

Nếu \(\phi_j>0\), feature j đẩy đầu ra mô hình lên so với baseline theo quy ước của explainer. Nếu \(\phi_j<0\), nó kéo đầu ra xuống.

Phải ghi rõ đang giải thích raw score, log-odds hay probability. SHAP value trong log-odds không thể đọc trực tiếp như số điểm phần trăm xác suất.

### 7.2. Global SHAP summary

Có thể tổng hợp trị tuyệt đối SHAP qua nhiều quan sát để mô tả feature nào thường có attribution lớn. Summary này mô tả hành vi mô hình trên tập quan sát được chọn; nó không phải thứ hạng tác động nhân quả trong population.

### 7.3. Giới hạn với feature tương quan

Khi feature tương quan, cách phân bổ attribution phụ thuộc vào định nghĩa value function và giả định về feature bị thiếu/được quan sát. Các biến có thể chia sẻ hoặc thay phiên nhận attribution. Không xem một SHAP value như phần tác động riêng biệt có thể can thiệp.

## 8. LIME: mô hình thay thế cục bộ

LIME giải thích một dự đoán bằng cách tạo các biến thể quanh một quan sát, hỏi mô hình gốc dự đoán trên các biến thể đó, rồi fit một mô hình đơn giản có trọng số theo độ gần.

Quy trình khái quát:

1. Chọn một quan sát cần giải thích.
2. Tạo perturbations quanh quan sát.
3. Tính dự đoán của mô hình gốc trên perturbations.
4. Gán trọng số lớn hơn cho điểm gần quan sát gốc.
5. Fit surrogate đơn giản để xấp xỉ hành vi mô hình trong vùng cục bộ.

LIME trả lời: “Một mô hình đơn giản có thể xấp xỉ mô hình gốc quanh điểm này bằng feature nào?”.

### 8.1. Giới hạn

- Kết quả có thể thay đổi theo random seed và cách sinh perturbations.
- Perturbations có thể tạo tổ hợp feature không thực tế.
- Surrogate chỉ xấp xỉ mô hình trong một vùng cục bộ.
- Chất lượng explanation phụ thuộc kernel width và cách biểu diễn dữ liệu.

Không trình bày hệ số LIME như tác động của feature lên outcome ngoài đời thực.

## 9. PDP và ICE: mô tả phản ứng của mô hình

### 9.1. Partial Dependence Plot (PDP)

PDP mô tả dự đoán trung bình của mô hình khi đặt một hoặc một nhóm feature ở các giá trị khác nhau, trong khi lấy trung bình trên các feature còn lại:

\[
PD(z)=\mathbb{E}_{X_{-j}}[f(z,X_{-j})].
\]

Đây là trung bình dự đoán của mô hình dưới phép thay thế đầu vào. Nó không phải outcome trung bình dưới một can thiệp thực tế.

### 9.2. Individual Conditional Expectation (ICE)

ICE vẽ đường dự đoán riêng cho từng quan sát khi thay đổi một feature. Nó giúp thấy các cá thể có phản ứng dự đoán khác nhau, trong khi PDP lấy trung bình các đường đó.

### 9.3. Vấn đề tương quan và extrapolation

Nếu feature có tương quan mạnh, PDP có thể kết hợp giá trị feature không tương thích với các feature còn lại. Mô hình bị hỏi dự đoán tại các điểm nằm ngoài vùng dữ liệu thực tế; đường PDP khi đó có thể khó diễn giải.

ICE cũng là phép thay đầu vào trong mô hình, không phải quan sát cùng một cá thể sau can thiệp trong thế giới thực.

## 10. Counterfactual explanation và recourse

Counterfactual explanation tìm một đầu vào gần với quan sát hiện tại nhưng khiến mô hình thay đổi đầu ra hoặc quyết định.

Ví dụ: “Nếu số ngày quá hạn giảm dưới ngưỡng X và các feature khác giữ nguyên, mô hình sẽ chuyển dự đoán từ rủi ro cao sang thấp.”

Đây là mô tả điều kiện đầu vào làm mô hình đổi dự đoán. Nó chưa chứng minh:

- Người dùng có thể thực sự thay đổi feature đó.
- Thay đổi feature sẽ làm outcome thật thay đổi.
- Các feature khác có thể giữ nguyên khi một feature thay đổi.
- Hành động được đề xuất là hợp pháp, công bằng hoặc khả thi.

Recourse tốt cần thêm ràng buộc khả thi, chi phí, thời gian, tính công bằng và quyền kiểm soát của người bị ảnh hưởng. Không khuyến nghị thay đổi một thuộc tính nhạy cảm hoặc bất biến.

## 11. Correlation không phải causation

Hai biến tương quan khi chúng biến thiên cùng nhau theo một dạng thống kê. Tương quan có thể xuất hiện do:

- A gây ra B.
- B gây ra A.
- Một biến thứ ba gây ra cả A và B.
- Quan hệ chọn mẫu hoặc collider bias.
- Xu hướng thời gian hoặc mùa vụ chung.
- Trùng hợp trong mẫu nhỏ.

Ví dụ doanh số kem và số ca say nắng có thể cùng tăng vào mùa nóng. Không thể kết luận ăn kem gây say nắng; nhiệt độ có thể là biến chung liên quan đến cả hai.

Model explanation thường mô tả sự phụ thuộc mà mô hình tận dụng để dự đoán. Nếu dữ liệu quan sát có confounding, attribution có thể gắn với biến proxy thay vì nguyên nhân có thể can thiệp.

## 12. Confounding và biến proxy

Confounder là biến liên quan đến cả treatment/exposure và outcome, có thể tạo hoặc làm sai lệch mối liên hệ quan sát nếu không được xử lý phù hợp.

Ví dụ:

- Người dùng gói dịch vụ cao cấp có tỷ lệ giữ chân cao.
- Nhưng nhóm này cũng có thể có thu nhập, mức sử dụng hoặc lịch sử tương tác khác.
- Mô hình có thể dùng loại gói làm feature dự đoán retention.

Từ feature importance không thể kết luận nâng cấp gói sẽ làm retention tăng. Người dùng tự chọn gói; khác biệt nền giữa nhóm có thể giải thích một phần quan hệ.

Biến proxy cũng cần chú ý. Một feature không trực tiếp chứa thuộc tính nhạy cảm vẫn có thể phản ánh nó qua vị trí, thiết bị, lịch sử hoặc hành vi. Giải thích mô hình cần được xem xét cùng fairness và governance.

## 13. Vì sao attribution không phải causal effect?

Attribution thường phân rã đầu ra của một hàm dự đoán theo một baseline hoặc một quy tắc phân bổ. Causal effect so sánh outcome tiềm năng dưới các treatment/intervention khác nhau.

Hai đại lượng có định nghĩa khác nhau:

- **Attribution:** feature đóng góp bao nhiêu vào dự đoán của mô hình theo phương pháp đã chọn?
- **Causal effect:** outcome thay đổi bao nhiêu nếu can thiệp treatment từ mức này sang mức khác, dưới một estimand và giả định xác định?

Một feature có attribution cao có thể chỉ là proxy của nguyên nhân thật. Một feature có causal effect nhưng không có nhiều biến thiên trong dữ liệu có thể có attribution thấp.

Không thể chuyển SHAP, LIME, permutation importance hoặc PDP thành causal effect chỉ bằng cách đổi nhãn biểu đồ.

## 14. Cần gì để đưa ra kết luận nhân quả?

Phân tích nhân quả cần xác định rõ:

1. **Treatment/intervention:** chính xác ta thay đổi điều gì?
2. **Outcome:** kết quả cần đo là gì?
3. **Estimand:** ATE, ATT, CATE hay đại lượng nào?
4. **Population:** kết luận áp dụng cho nhóm nào?
5. **Thời điểm:** treatment và outcome xảy ra khi nào?
6. **Causal assumptions:** consistency, exchangeability, positivity và các giả định phù hợp.
7. **Identification strategy:** randomized experiment, natural experiment, matching/weighting, instrumental variables, regression discontinuity, difference-in-differences hoặc phương pháp phù hợp khác.
8. **Sensitivity analysis:** kết quả thay đổi thế nào nếu giả định không hoàn toàn đúng hoặc còn unmeasured confounding?

Các phương pháp này có giả định riêng; tên phương pháp không tự bảo đảm nhận diện nhân quả. Nếu không thể randomize, cần nêu rõ thiết kế quan sát và giới hạn nhận diện.

## 15. DAG hỗ trợ suy nghĩ về nhân quả

Directed acyclic graph (DAG) biểu diễn giả thuyết về hướng quan hệ nhân quả giữa các biến. DAG có thể giúp:

- Nêu giả thuyết về confounder.
- Phân biệt mediator, collider và biến nền.
- Xác định tập biến cần điều chỉnh theo giả định.
- Tránh điều chỉnh nhầm collider hoặc biến sau treatment.

Ví dụ, trong một câu hỏi ưu đãi và retention:

```mermaid
flowchart LR
    A["Khả năng chi trả"] --> B["Nhận ưu đãi"]
    A --> C["Retention"]
    D["Mức độ gắn bó"] --> B
    D --> C
    B --> C
```

Khả năng chi trả và mức độ gắn bó có thể liên quan đến cả việc nhận ưu đãi và retention. Nếu không xử lý confounding phù hợp, so sánh trực tiếp nhóm nhận và không nhận ưu đãi có thể không phản ánh tác động của ưu đãi.

DAG là cách ghi lại giả định, không phải thứ tự nhân quả được dữ liệu tự động chứng minh.

## 16. Đánh giá chất lượng explanation

Không có một metric duy nhất chứng minh explanation “đúng”. Một số tiêu chí hữu ích:

- **Faithfulness:** explanation phản ánh hành vi thực của mô hình ở phạm vi được tuyên bố.
- **Stability:** các đầu vào gần nhau hoặc thay đổi nhỏ có làm explanation thay đổi bất thường không?
- **Consistency:** cùng mô hình, cùng dữ liệu và cùng thiết lập có cho kết quả tương đương không?
- **Sparsity/simplicity:** explanation có đủ gọn để người đọc hiểu không?
- **Coverage:** explanation có đại diện cho nhóm quan sát cần truyền đạt không?
- **Actionability:** nếu có đề xuất hành động, hành động có khả thi và nằm trong quyền kiểm soát không?
- **Human usefulness:** người dùng có hiểu đúng và ra quyết định tốt hơn không?

Một explanation dễ đọc vẫn có thể không faithful. Một explanation faithful theo định nghĩa kỹ thuật vẫn có thể không phù hợp để đưa ra quyết định chính sách.

## 17. Độ bất định và độ ổn định

Explanation có thể biến thiên theo:

- Mẫu background/reference.
- Random seed và cách perturbation.
- Cách xử lý feature tương quan.
- Phiên bản dữ liệu và mô hình.
- Segment được phân tích.
- Metric hoặc thang đầu ra.

Nên kiểm tra explanation qua nhiều mẫu hoặc nhiều lần chạy khi phương pháp có tính ngẫu nhiên. Với feature importance, có thể báo khoảng biến thiên qua bootstrap/split hoặc nhiều seed. Với local explanation, kiểm tra các quan sát lân cận và perturbations hợp lý.

Không báo một thứ hạng feature như sự thật cố định nếu thứ hạng thay đổi mạnh theo split hoặc background. Hãy ghi mức độ ổn định và điều kiện tạo ra kết quả.

## 18. Feature correlation và multicollinearity

Khi nhiều feature tương quan, attribution riêng lẻ khó diễn giải:

- Một feature có thể thay thế thông tin của feature khác.
- Permutation một feature có thể không làm metric giảm vì feature tương quan vẫn giữ tín hiệu.
- SHAP có thể chia attribution theo quy ước của explainer.
- Hệ số linear model có thể thay đổi mạnh khi dữ liệu hoặc regularization thay đổi.

Nên:

- Kiểm tra correlation và feature groups.
- So sánh importance theo nhóm.
- Thử ablation có kiểm soát.
- Báo rằng attribution riêng lẻ phụ thuộc cấu trúc feature.
- Tránh kết luận biến nào là nguyên nhân chỉ từ hệ số hoặc attribution.

## 19. Truyền đạt theo đối tượng

### 19.1. Người dùng cuối

Nêu yếu tố đầu vào nào liên quan đến dự đoán hiện tại, phạm vi giải thích và bước tiếp theo mà người dùng có thể thực hiện. Không yêu cầu họ thay đổi thuộc tính không thể kiểm soát.

### 19.2. Chuyên gia nghiệp vụ

Trình bày metric, segment, ví dụ đại diện, trade-off và giới hạn dữ liệu. Phân biệt rõ insight dự đoán với khuyến nghị chính sách.

### 19.3. Nhà khoa học dữ liệu

Ghi model version, output scale, background, explainer, feature preprocessing, split, seed và độ ổn định. Báo các giả định về correlation và cách xử lý missing features.

### 19.4. Lãnh đạo hoặc người ra quyết định

Tóm tắt điều mô hình có thể hỗ trợ, mức tin cậy, rủi ro và quyết định nào cần bằng chứng bổ sung. Không biến một biểu đồ attribution thành lời khẳng định nguyên nhân.

## 20. Ngôn ngữ nên dùng và nên tránh

| Tránh nói | Nên nói |
|---|---|
| “X gây ra Y.” | “X liên quan đến dự đoán Y trong mô hình/dữ liệu này.” |
| “Tăng X sẽ làm Y tăng.” | “Mô hình dự đoán Y cao hơn ở các quan sát có X cao hơn, trong phạm vi dữ liệu đã đánh giá.” |
| “SHAP chứng minh X là nguyên nhân.” | “SHAP phân bổ phần đóng góp của X vào đầu ra mô hình theo baseline và thiết lập đã chọn.” |
| “Khách hàng sẽ ở lại nếu dùng ưu đãi.” | “Mô hình dự đoán rủi ro thấp hơn cho các hồ sơ có pattern tương tự; tác động của ưu đãi cần được kiểm định riêng.” |
| “Đây là yếu tố quan trọng nhất.” | “X có attribution/importance lớn nhất theo phương pháp, metric và tập dữ liệu được báo cáo.” |
| “Thay X sẽ đổi quyết định.” | “Counterfactual cho thấy thay đổi X trong đầu vào mô hình đủ làm đổi dự đoán; tính khả thi và tác động thực tế chưa được xác nhận.” |

Từ “ảnh hưởng” có thể mang nghĩa thống kê hoặc nhân quả tùy ngữ cảnh. Khi có thể gây hiểu lầm, hãy dùng “đóng góp vào score”, “liên quan với dự đoán” hoặc “mô hình phản ứng với feature”.

## 21. Cấu trúc một báo cáo explanation

Một báo cáo rõ ràng nên gồm:

1. **Mục đích:** giải thích dự đoán, kiểm tra mô hình hay hỗ trợ quyết định nào?
2. **Đối tượng:** population, segment hoặc một bản ghi.
3. **Mô hình:** loại, phiên bản, thời điểm fit và dữ liệu dùng.
4. **Đầu ra:** class/score/probability và thang giải thích.
5. **Phương pháp:** permutation, SHAP, LIME, PDP, ICE hoặc counterfactual.
6. **Baseline/background:** cách chọn và ảnh hưởng của lựa chọn này.
7. **Kết quả:** pattern và attribution có ý nghĩa.
8. **Độ ổn định:** thay đổi theo split, seed hoặc segment.
9. **Giới hạn:** correlation, missing features, extrapolation, uncertainty.
10. **Diễn giải nhân quả:** nêu rõ explanation không nhận diện causal effect nếu không có thiết kế nhân quả.
11. **Hành động:** việc gì có thể làm ngay và việc gì cần thí nghiệm riêng.

## 22. Ví dụ Python: permutation importance trên validation

Ví dụ dùng validation giữ riêng để đo mức suy giảm score khi hoán vị từng feature. Giả sử model đã được fit trên train và X_valid là DataFrame.

~~~python
import pandas as pd
from sklearn.inspection import permutation_importance

result = permutation_importance(
    model,
    X_valid,
    y_valid,
    scoring="f1_macro",
    n_repeats=20,
    random_state=42,
    n_jobs=-1,
)

importance = pd.DataFrame({
    "feature": X_valid.columns,
    "mean_importance": result.importances_mean,
    "std_importance": result.importances_std,
}).sort_values("mean_importance", ascending=False)

print(importance)
~~~

Diễn giải: nếu hoán vị một feature làm macro-F1 giảm, mô hình đang dựa vào thông tin trong feature đó để đạt score trên validation. Đây là mức phụ thuộc dự đoán theo phép thử permutation, không phải causal effect. Với feature tương quan, nên kiểm tra importance theo nhóm và sự ổn định qua split.

## 23. Ví dụ Python: SHAP cho giải thích cục bộ

Ví dụ minh họa với một estimator đã fit và X_background là một tập DataFrame lấy từ train. SHAP API có thể khác nhau theo phiên bản và loại estimator; cần kiểm tra shape và output scale thực tế trước khi diễn giải.

~~~python
import shap

# X_background lấy từ train; X_explain là một tập validation cần giải thích.
explainer = shap.Explainer(model, X_background)
shap_values = explainer(X_explain)

# Hiển thị một quan sát; chọn index sau khi kiểm tra output shape.
shap.plots.waterfall(shap_values[0])
~~~

Waterfall plot phân rã output của mô hình cho một quan sát thành baseline và các attribution. Cần ghi rõ output đang được giải thích, cách chọn background và phiên bản explainer. SHAP values không phải tác động của việc can thiệp feature ngoài đời thực.

## 24. Ví dụ Python: PDP và ICE

PDP/ICE mô tả cách dự đoán của mô hình thay đổi khi thay giá trị đầu vào. Ví dụ dưới đây giả định estimator đã fit, X_valid là DataFrame và cột usage_7d tồn tại trong dữ liệu đầu vào.

~~~python
import matplotlib.pyplot as plt
from sklearn.inspection import PartialDependenceDisplay

features_to_plot = ["usage_7d"]

PartialDependenceDisplay.from_estimator(
    model,
    X_valid,
    features=features_to_plot,
    kind="both",
    subsample=100,
    random_state=42,
)
plt.tight_layout()
plt.show()
~~~

Đường PDP là trung bình dự đoán của mô hình khi thay feature; các đường ICE là dự đoán riêng theo từng quan sát. Nếu usage_7d tương quan với feature khác, một số tổ hợp được tạo ra có thể nằm ngoài phân phối thực. Đồ thị không chứng minh rằng can thiệp tăng usage_7d sẽ làm outcome thay đổi theo đường cong đó.

## 25. Những lỗi thường gặp khi truyền đạt explanation

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi feature importance là nguyên nhân | Suy diễn causal không có căn cứ | Dùng ngôn ngữ mô tả dự đoán |
| Không nêu output scale | Đọc SHAP/log-odds như xác suất | Ghi rõ class, score, log-odds hoặc probability |
| Không nêu baseline/background | Attribution khó tái lập | Ghi cách chọn baseline |
| Suy rộng local explanation ra toàn bộ population | Khái quát quá mức | Báo phạm vi quan sát |
| Bỏ qua feature correlation | Attribution riêng lẻ gây hiểu nhầm | Kiểm tra nhóm tương quan và ablation |
| Xem PDP là can thiệp | Kết luận nhân quả sai | Nêu rõ đây là phản ứng của mô hình |
| Xem counterfactual là lời khuyên chắc chắn | Hứa hẹn outcome ngoài đời thực | Kiểm tra khả thi và tác động thực tế |
| Chỉ báo một seed/background | Che giấu độ bất ổn | Kiểm tra stability |
| Dùng perturbation không thực tế | Surrogate giải thích vùng không có dữ liệu | Ràng buộc perturbations và kiểm tra support |
| Chọn explanation sau khi thấy kết quả thuận lợi | Cherry-picking | Xác định phương pháp và phạm vi trước |
| Không nêu giới hạn causal | Người đọc hiểu nhầm liên hệ thành nguyên nhân | Thêm mục giới hạn và thiết kế cần có |

## 26. Quy trình truyền đạt explanation

1. Xác định câu hỏi là prediction, model explanation hay causal inference.
2. Xác định đối tượng và phạm vi population/segment.
3. Chọn phương pháp explanation phù hợp câu hỏi.
4. Ghi model version, output scale, baseline/background và dữ liệu đánh giá.
5. Kiểm tra feature correlation, missingness và extrapolation.
6. Đánh giá faithfulness, stability và độ bất định.
7. Chọn ví dụ đại diện; không chỉ chọn trường hợp explanation đẹp.
8. Diễn giải attribution như đóng góp vào dự đoán.
9. Nêu rõ điều explanation không thể kết luận.
10. Tách khuyến nghị dự đoán khỏi đề xuất can thiệp nhân quả.
11. Nếu cần tuyên bố tác động, xác định estimand và thiết kế nghiên cứu nhân quả.
12. Lưu explanation cùng phiên bản mô hình, dữ liệu và thiết lập để kiểm toán.

## 27. Bài tập thực hành

### Bài tập 1 — Sửa câu diễn giải

Một báo cáo viết: “SHAP cho thấy số lần liên hệ hỗ trợ gây ra việc khách hàng rời bỏ. Giảm số lần liên hệ sẽ làm retention tăng.”

1. Chỉ ra hai bước suy diễn vượt quá bằng chứng.
2. Viết lại câu theo ngôn ngữ mô tả mô hình.
3. Nếu muốn biết tác động của chương trình giảm nhu cầu liên hệ hỗ trợ, cần thiết kế nghiên cứu nào?

### Bài tập 2 — Global và local

Global permutation importance xếp feature A cao nhất. Với một khách hàng cụ thể, SHAP waterfall cho thấy feature B có attribution lớn nhất.

1. Hai kết quả có mâu thuẫn không?
2. Vì sao global và local explanation có thể khác nhau?
3. Cần ghi điều gì khi truyền đạt cho người dùng?

### Bài tập 3 — Feature tương quan

Hai feature là số lần đăng nhập 7 ngày và số phút sử dụng 7 ngày có tương quan rất cao. Khi hoán vị từng feature, permutation importance của cả hai đều thấp.

1. Vì sao importance riêng lẻ có thể thấp?
2. Đề xuất hai phép kiểm tra bổ sung.
3. Vì sao không thể kết luận cả hai feature đều không hữu ích?

### Bài tập 4 — PDP và ICE

PDP cho thấy xác suất dự đoán tăng khi số lần tương tác tăng. Nhưng số lần tương tác tương quan với thời gian sử dụng.

1. PDP đang mô tả đại lượng nào?
2. Những tổ hợp đầu vào không thực tế có thể xuất hiện ra sao?
3. Viết một câu diễn giải không mang nghĩa nhân quả.

### Bài tập 5 — Counterfactual và recourse

Counterfactual cho thấy nếu thu nhập đầu vào tăng 20% thì mô hình đổi quyết định từ từ chối sang chấp thuận.

1. Vì sao đây chưa phải lời khuyên rằng tăng thu nhập sẽ bảo đảm được chấp thuận?
2. Nêu các ràng buộc cần kiểm tra trước khi đưa ra recourse.
3. Có thuộc tính nào không nên đề xuất thay đổi không?

### Bài tập 6 — Từ prediction sang causal question

Mô hình dự đoán người nhận ưu đãi có retention cao hơn. Nhóm muốn quyết định có nên triển khai ưu đãi cho toàn bộ khách hàng.

1. Nêu một nguồn confounding có thể xảy ra.
2. Xác định treatment và outcome.
3. Đề xuất một thiết kế đánh giá tác động và nêu giới hạn cần theo dõi.

## 28. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

SHAP phân bổ đóng góp vào đầu ra mô hình, không chứng minh số lần liên hệ gây ra churn. Giảm số lần liên hệ có thể không khả thi hoặc làm giảm hỗ trợ, khiến outcome xấu hơn. Có thể viết: “Trong mô hình và dữ liệu này, số lần liên hệ hỗ trợ gần đây góp phần làm score churn dự đoán cao hơn.” Để đánh giá chương trình, xác định treatment là chính sách hỗ trợ mới, outcome là retention trong một khoảng thời gian, rồi thiết kế randomized controlled trial nếu khả thi hoặc một thiết kế quan sát/quasi-experiment có giả định nhận diện rõ.

### Đáp án Bài tập 2

Không mâu thuẫn. Global importance tổng hợp trên nhiều quan sát; local SHAP giải thích một dự đoán cụ thể so với baseline. Feature B có thể đặc biệt quan trọng với khách hàng đó dù không phải feature quan trọng nhất toàn cục. Cần ghi rõ phạm vi, baseline, phương pháp và không suy rộng local result cho mọi khách hàng.

### Đáp án Bài tập 3

Khi hoán vị một feature, feature tương quan còn lại vẫn mang phần lớn tín hiệu nên score giảm ít. Có thể hoán vị cả nhóm feature cùng lúc, thực hiện group ablation hoặc conditional permutation phù hợp. Importance thấp riêng lẻ không chứng minh feature vô dụng vì thông tin có thể được chia sẻ hoặc thay thế giữa các feature.

### Đáp án Bài tập 4

PDP mô tả dự đoán trung bình của mô hình khi đặt feature ở các mức khác nhau và lấy trung bình trên các feature còn lại. Nếu số lần tương tác tăng nhưng thời gian sử dụng vẫn giữ ở mức thấp, tổ hợp đó có thể ít hoặc không xuất hiện trong dữ liệu. Có thể viết: “Mô hình dự đoán score cao hơn ở các mức tương tác lớn trong miền dữ liệu được khảo sát; đồ thị không xác định tác động của việc chủ động tăng tương tác.”

### Đáp án Bài tập 5

Counterfactual thay đổi đầu vào mô hình, không mô phỏng đầy đủ quá trình thực tế và các yếu tố liên quan. Cần kiểm tra thu nhập có thể thay đổi không, cách xác minh, thời gian, chi phí, các feature phụ thuộc, ràng buộc chính sách và tính công bằng. Không đề xuất thay đổi thuộc tính nhạy cảm, bất biến hoặc ngoài quyền kiểm soát của người dùng.

### Đáp án Bài tập 6

Người tự chọn nhận ưu đãi có thể vốn đã gắn bó hơn hoặc có mức độ sử dụng cao hơn, tạo confounding. Treatment là được phân bổ/đề nghị ưu đãi theo một chính sách xác định; outcome là retention trong khoảng thời gian định trước. Có thể randomize đủ điều kiện vào nhóm được mời và nhóm đối chứng, phân tích theo intention-to-treat; theo dõi contamination, non-compliance, spillover và tính đại diện của population. Nếu dùng dữ liệu quan sát, phải nêu rõ giả định và sensitivity analysis.

## 29. Checklist trước khi công bố explanation

- [ ] Đã xác định đây là prediction, model explanation hay causal inference.
- [ ] Đã ghi population, segment hoặc quan sát được giải thích.
- [ ] Đã ghi model version, dữ liệu và thời điểm.
- [ ] Đã ghi output scale và baseline/background.
- [ ] Đã nêu phương pháp explanation và cấu hình.
- [ ] Đã kiểm tra feature correlation và multicollinearity.
- [ ] Đã xem xét missing features, extrapolation và perturbations không thực tế.
- [ ] Đã kiểm tra faithfulness và stability ở mức phù hợp.
- [ ] Đã báo độ bất định và các giới hạn quan trọng.
- [ ] Đã phân biệt global với local explanation.
- [ ] Đã dùng ngôn ngữ “đóng góp vào dự đoán/liên quan với score” khi phù hợp.
- [ ] Không gọi attribution hoặc PDP là causal effect.
- [ ] Đã kiểm tra tính khả thi và công bằng nếu trình bày counterfactual/recourse.
- [ ] Đã tách khuyến nghị dự đoán khỏi quyết định can thiệp.
- [ ] Nếu tuyên bố nhân quả, đã xác định estimand, giả định và thiết kế nhận diện.
- [ ] Đã lưu thiết lập để có thể tái lập và kiểm toán.

**Giải thích mô hình cho biết mô hình sử dụng tín hiệu nào để tạo dự đoán; phân tích nhân quả hỏi điều gì sẽ xảy ra nếu ta can thiệp vào thế giới thực.** Hãy nêu rõ baseline, phạm vi, output scale và giới hạn của phương pháp. Attribution, PDP, ICE hay counterfactual có thể hỗ trợ hiểu hành vi mô hình, nhưng không tự chứng minh nguyên nhân hoặc bảo đảm một hành động sẽ tạo ra outcome mong muốn. Khi quyết định cần dựa trên tác động, hãy thiết kế nghiên cứu nhân quả phù hợp và truyền đạt cả giả định lẫn độ bất định.
