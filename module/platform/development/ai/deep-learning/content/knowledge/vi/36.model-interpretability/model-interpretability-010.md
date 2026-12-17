# Trình bày kết quả giải thích theo mức hiểu biết của người sử dụng

Trong module **AI_DEEP_LEARNING**, giải thích mô hình (model interpretability/explainability) giúp người dùng hiểu một dự đoán được tạo ra như thế nào, bằng chứng nào có liên quan và khi nào cần thận trọng. Nhưng một kết quả giải thích chỉ hữu ích khi người nhận hiểu được nó và biết cách dùng nó trong công việc. Một kỹ sư học máy có thể cần tên phương pháp, baseline, giá trị attribution và metric fidelity; người vận hành có thể chỉ cần biết vùng ảnh nào cần kiểm tra, dấu hiệu nào đáng chú ý và bước tiếp theo là gì.

**Trình bày kết quả giải thích theo mức hiểu biết của người sử dụng** là quá trình chuyển đầu ra kỹ thuật của phương pháp giải thích thành thông tin phù hợp với kiến thức, vai trò, nhiệm vụ và quyền hành động của từng nhóm người dùng. Mục tiêu là giữ nguyên ý nghĩa và giới hạn của bằng chứng, đồng thời thay đổi cách diễn đạt, mức chi tiết, biểu đồ và hành động được đề xuất. Một lời giải thích dễ đọc nhưng làm sai lệch ý nghĩa attribution sẽ gây hại; một lời giải thích chính xác về mặt kỹ thuật nhưng người dùng không hiểu cũng khó hỗ trợ quyết định.

Bài học thuộc chương **Giải thích mô hình** trình bày cách xác định người nhận và quyết định cần hỗ trợ; thiết kế nhiều tầng giải thích; chuyển feature attribution, heatmap, counterfactual và example-based explanation thành nội dung dễ hiểu; lựa chọn hình thức theo ảnh, văn bản, âm thanh, chuỗi thời gian và đồ thị; trình bày uncertainty, caveats và provenance; đánh giá comprehension, usefulness và decision quality. Các ví dụ minh họa dùng một hệ thống kiểm tra chất lượng sản phẩm để cho thấy cùng một dự đoán có thể được trình bày khác nhau cho người sử dụng, người vận hành, chuyên gia nghiệp vụ và kỹ sư mô hình.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cách trình bày là một phần của hệ thống explainability.
2. Xác định vai trò, kiến thức nền, nhiệm vụ và quyền hành động của người nhận.
3. Phân biệt người dùng cuối, người vận hành, chuyên gia nghiệp vụ, kỹ sư ML và kiểm toán viên.
4. Thiết kế progressive disclosure để cung cấp nhiều mức chi tiết.
5. Phân biệt prediction, confidence, explanation score và explanation reliability.
6. Chuyển local feature attribution thành mô tả dễ hiểu mà không gán quan hệ nhân quả sai.
7. Trình bày global feature importance và giới hạn của nó.
8. Diễn giải SHAP, LIME, Integrated Gradients và Grad-CAM đúng phạm vi.
9. Trình bày counterfactual và ví dụ tương tự với các điều kiện khả thi.
10. Chọn biểu đồ phù hợp với từng modality.
11. Giải thích uncertainty, dữ liệu tham chiếu và giới hạn của phương pháp.
12. Thiết kế thông điệp hành động phù hợp với quy trình của người nhận.
13. Tránh ngôn ngữ phóng đại, gây hiểu nhầm hoặc tạo cảm giác chắc chắn giả.
14. Bảo vệ dữ liệu nhạy cảm khi trình bày bằng chứng.
15. Đánh giá comprehension, usefulness, fidelity và decision quality.
16. Xây dựng schema lưu kết quả giải thích có provenance.
17. Thiết kế báo cáo nhiều tầng và giao diện có thể truy xuất chi tiết.
18. Kiểm tra tính nhất quán giữa bản trình bày thân thiện và dữ liệu kỹ thuật gốc.

## 2. Vì sao cách trình bày là một phần của explainability?

Một phương pháp có thể tạo ra attribution vector, heatmap hoặc danh sách features. Những đầu ra này chưa phải lời giải thích hoàn chỉnh cho mọi người dùng. Người nhận cần hiểu:
- Mô hình đã dự đoán điều gì?
- Phần nào của input được phương pháp đánh dấu?
- Điểm hoặc màu sắc có ý nghĩa gì?
- Kết quả đang so sánh với baseline nào?
- Điều gì có thể kết luận và điều gì chưa thể kết luận?
- Người nhận có thể làm gì tiếp theo?

Nếu bỏ qua các câu hỏi này, người dùng dễ diễn giải attribution thành quan hệ nhân quả, nhầm confidence với xác suất đúng, hoặc xem heatmap như bằng chứng rằng vùng được tô là nguyên nhân của dự đoán.

### 2.1. Cùng một dữ liệu, nhiều cách dùng

Một mô hình phát hiện bề mặt sản phẩm có dấu hiệu bất thường có thể phục vụ:
- Người yêu cầu kết quả: cần biết mẫu được chấp nhận hay cần xem xét.
- Nhân viên vận hành: cần biết vị trí nào cần kiểm tra lại.
- Chuyên gia chất lượng: cần biết dấu hiệu nào phù hợp với tiêu chuẩn kiểm định.
- Kỹ sư ML: cần biết score, feature attribution, preprocessing và model version.
- Kiểm toán viên: cần biết bằng chứng, giới hạn, dữ liệu tham chiếu và lịch sử thay đổi.

Không có một biểu đồ duy nhất tối ưu cho tất cả các nhóm.

### 2.2. Trình bày không được thay đổi ý nghĩa

Có thể rút gọn thuật ngữ, đổi đơn vị hoặc nhóm các feature thành khái niệm nghiệp vụ nếu mapping đã được xác minh. Không được đổi dấu attribution, bỏ caveat quan trọng hoặc chuyển một tương quan thành kết luận nhân quả chỉ để câu trả lời nghe đơn giản hơn.

## 3. Xác định người nhận và quyết định cần hỗ trợ

Trước khi chọn biểu đồ hoặc viết câu giải thích, hãy xác định người nhận sẽ dùng kết quả để làm gì. Vai trò chức danh chỉ là một tín hiệu; kinh nghiệm thực tế, quyền hành động và hậu quả của quyết định cũng quan trọng.

Một hồ sơ người nhận nên mô tả:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Vai trò | Người nhận chịu trách nhiệm phần nào của quy trình? |
| Kiến thức nền | Họ hiểu thuật ngữ ML, dữ liệu và domain đến mức nào? |
| Mục tiêu | Họ cần hiểu, kiểm tra, phê duyệt hay khắc phục điều gì? |
| Quyền hành động | Họ có thể chấp nhận, từ chối, sửa dữ liệu hay chuyển cấp? |
| Mức rủi ro | Sai quyết định gây hậu quả gì? |
| Thời gian | Họ có vài giây, vài phút hay cần báo cáo chuyên sâu? |
| Thiết bị | Kết quả được xem trên điện thoại, dashboard hay báo cáo? |

### 3.1. Không suy đoán kiến thức từ chức danh

Hai nhân viên vận hành có thể có mức kinh nghiệm rất khác nhau. Một chuyên gia nghiệp vụ có thể hiểu sâu về quy trình nhưng không quen với SHAP. Hãy kiểm tra hiểu biết qua nghiên cứu người dùng, phỏng vấn hoặc thử nghiệm giao diện thay vì dựa vào giả định.

### 3.2. Xác định quyết định trước khi chọn explanation

Nếu người dùng chỉ cần quyết định có chuyển mẫu sang kiểm tra thủ công hay không, một báo cáo nhiều trang về gradient attribution có thể không hữu ích. Nếu người dùng cần audit model behavior, một câu tóm tắt lại không đủ. Mỗi thành phần giải thích cần hỗ trợ một câu hỏi hoặc hành động xác định.

## 4. Các mức trình bày thường dùng

Có thể tổ chức nội dung thành bốn mức. Đây là khung thiết kế, không phải phân loại cố định mọi người dùng.

| Mức | Người nhận điển hình | Nội dung chính |
|---|---|---|
| 1. Tóm tắt | Người dùng cuối/người yêu cầu | Kết quả, ý nghĩa thực tế, bước tiếp theo |
| 2. Vận hành | Nhân viên xử lý | Dấu hiệu, vị trí, mức ưu tiên, cách xác minh |
| 3. Chuyên môn | Chuyên gia nghiệp vụ/analyst | Bằng chứng, ngữ cảnh, điều kiện và ngoại lệ |
| 4. Kỹ thuật/audit | Kỹ sư ML, reviewer, auditor | Phương pháp, baseline, scores, fidelity, provenance, version |

Một người có thể cần nhiều mức trong các thời điểm khác nhau. Ví dụ chuyên gia nghiệp vụ có thể xem bản tóm tắt khi xử lý nhanh và mở bản kỹ thuật khi điều tra trường hợp bất thường.

### 4.1. Mức 1: tóm tắt dễ hiểu

Trả lời ngắn gọn:
- Kết quả là gì?
- Kết quả có ý nghĩa gì đối với tác vụ?
- Có cần hành động hoặc kiểm tra thêm không?

Hạn chế thuật ngữ kỹ thuật. Nếu dùng một từ chuyên môn, giải thích ngay bằng ngôn ngữ quen thuộc.

### 4.2. Mức 2: hỗ trợ vận hành

Nêu dấu hiệu cần chú ý, vị trí hoặc khoảng thời gian liên quan, cách kiểm tra lại và điều kiện chuyển cấp. Người vận hành cần thông tin có thể thực hiện được, không cần một danh sách dài các hidden units.

### 4.3. Mức 3: phân tích nghiệp vụ

Cung cấp feature contributions, ngữ cảnh dữ liệu, so sánh với baseline, ví dụ tương tự, ngoại lệ và giới hạn. Dùng thuật ngữ domain đã được chuẩn hóa.

### 4.4. Mức 4: kỹ thuật và audit

Cung cấp model/checkpoint version, explainer, target output, baseline/background dataset, feature mapping, score scale, preprocessing, stability/fidelity tests, timestamp và reproducibility metadata.

## 5. Hợp đồng nội dung cho một lời giải thích

Một lời giải thích hữu ích nên có cấu trúc ổn định. Tùy người dùng, mỗi trường có thể được rút gọn hoặc mở rộng:

1. **Prediction:** kết quả dự đoán và lớp/giá trị được chọn.
2. **Decision context:** tác vụ và phạm vi áp dụng.
3. **Evidence:** feature, vùng ảnh, đoạn âm thanh hoặc khoảng thời gian liên quan.
4. **Direction:** evidence làm score tăng hay giảm, nếu phương pháp hỗ trợ diễn giải đó.
5. **Reference:** baseline hoặc nhóm tham chiếu mà explanation sử dụng.
6. **Method:** phương pháp tạo explanation.
7. **Uncertainty:** độ tin cậy của prediction và độ ổn định/giới hạn của explanation.
8. **Limitations:** điều không thể kết luận.
9. **Next step:** hành động phù hợp với quyền của người nhận.
10. **Provenance:** model, data, explainer version và thời điểm tạo.

Không phải người dùng nào cũng cần thấy đủ mười trường ở màn hình đầu tiên. Tuy nhiên, hệ thống nên lưu đủ metadata để các tầng chi tiết dùng chung một nguồn dữ liệu.

## 6. Progressive disclosure: từ tóm tắt đến bằng chứng

Progressive disclosure cung cấp thông tin theo lớp: phần quan trọng xuất hiện trước, chi tiết kỹ thuật được mở khi người dùng cần.

Sơ đồ:

```mermaid
flowchart TD
    A["Model output and explanation artifact"] --> B["Level 1: result and plain-language meaning"]
    B --> C["Level 2: evidence and recommended verification"]
    C --> D["Level 3: domain context and alternatives"]
    D --> E["Level 4: method, scores, provenance and validation"]
    B --> F["User can stop when question is answered"]
    C --> F
    D --> F
```

### 6.1. Phần đầu phải tự đứng độc lập

Không yêu cầu người dùng mở tab kỹ thuật mới hiểu dự đoán cơ bản. Phần đầu nên nêu kết quả, ý nghĩa, hành động tiếp theo và một giới hạn quan trọng nếu có.

### 6.2. Chi tiết phải mở rộng đúng nội dung

Nút “Xem thêm” nên mở baseline, phương pháp hoặc bảng contribution liên quan. Không nên đưa người dùng tới một trang kỹ thuật chung không gắn với prediction đang xem.

### 6.3. Không giấu thông tin quan trọng

Progressive disclosure không phải cách che giấu rủi ro. Nếu prediction không chắc chắn, explanation không ổn định hoặc input nằm ngoài phạm vi hỗ trợ, thông tin đó phải xuất hiện ở mức đầu phù hợp với mức độ rủi ro.

## 7. Phân biệt các loại kết quả giải thích

Trước khi diễn giải, xác định loại artifact:

- **Feature attribution:** phân bổ mức đóng góp của input features vào output theo một phương pháp.
- **Saliency/localization:** đánh dấu vùng hoặc phần input ảnh hưởng tới một score theo cách tính của phương pháp.
- **Counterfactual:** mô tả thay đổi input giả định có thể làm prediction đổi theo model.
- **Example-based:** đưa ra các mẫu tham chiếu tương tự hoặc đại diện.
- **Global explanation:** mô tả hành vi tổng thể trên một tập dữ liệu.
- **Concept-based:** liên hệ output với khái niệm mà con người có thể hiểu.
- **Uncertainty estimate:** biểu thị một dạng bất định hoặc độ phân tán; không tự động là explanation về nguyên nhân.

Các loại này không thể thay thế cho nhau. Ví dụ, heatmap không phải counterfactual; feature importance toàn cục không giải thích trực tiếp một prediction cụ thể.

## 8. Trình bày local feature attribution

Local attribution gán điểm cho các input features đối với một prediction hoặc output cụ thể. Với các phương pháp additive như một số SHAP explainers, có thể có quan hệ:

\[
f(x)\approx \phi_0+\sum_{j=1}^{d}\phi_j,
\]

trong đó \(\phi_0\) là base value và \(\phi_j\) là contribution của feature j trong output space được giải thích.

### 8.1. Cách trình bày cho người không chuyên

Thay vì chỉ hiển thị một bảng số:
- Nêu 2–4 yếu tố nổi bật nhất.
- Dùng nhãn feature có ý nghĩa nghiệp vụ.
- Giải thích yếu tố làm score tăng hay giảm.
- Nêu rõ điểm so sánh/baseline.
- Ghi đơn vị nếu feature có đơn vị.
- Tránh khẳng định feature là nguyên nhân.

Ví dụ: “Trong lần đánh giá này, độ lệch kích thước và vùng bề mặt có kết cấu khác thường là hai tín hiệu làm điểm bất thường tăng. Đây là các tín hiệu mô hình sử dụng, cần đối chiếu với tiêu chuẩn kiểm tra.”

### 8.2. Dấu attribution

Màu hoặc dấu phải có legend. Contribution dương có thể làm tăng output đang giải thích; contribution âm làm giảm output đó. Nó không mặc định có nghĩa “tốt/xấu” hoặc “có lợi/có hại”. Ý nghĩa phụ thuộc target output và cách định nghĩa score.

### 8.3. Baseline và output scale

SHAP values có thể được biểu diễn trên logit, probability hoặc output scale khác tùy explainer. Base value phụ thuộc background/reference distribution. Báo cáo cần ghi rõ scale và baseline; không cộng contribution từ các output scales khác nhau.

### 8.4. Correlated features

Khi các features tương quan, attribution có thể được chia sẻ hoặc thay đổi theo cách xử lý dependence của explainer. Một feature có contribution nhỏ không nhất thiết không chứa thông tin; thông tin của nó có thể được feature tương quan thay thế.

## 9. Trình bày global feature importance

Global importance tổng hợp hành vi giải thích trên nhiều samples, ví dụ mean absolute SHAP value hoặc permutation importance.

Nên trình bày:
- Tập dữ liệu và nhóm samples được tổng hợp.
- Số samples.
- Cách aggregate.
- Feature names và units.
- Độ phân tán hoặc khoảng biến thiên.
- Khác biệt giữa các subgroup nếu có.

### 9.1. Global không giải thích mọi sample

Feature quan trọng trung bình có thể không quan trọng với một trường hợp cụ thể. Một feature có thể ảnh hưởng theo hướng khác nhau ở các subgroup hoặc vùng input khác nhau.

### 9.2. Permutation importance

Permutation importance đo mức metric suy giảm khi tráo một feature trên tập đánh giá. Với features tương quan, tráo riêng một feature có thể tạo input không thực tế hoặc làm importance có vẻ nhỏ vì feature khác thay thế được.

### 9.3. Không gọi importance là nguyên nhân

Feature importance phản ánh hành vi model theo phương pháp và dữ liệu đã chọn. Nó không chứng minh thay đổi feature trong thế giới thực sẽ gây ra thay đổi outcome tương ứng.

## 10. Diễn giải SHAP, LIME và Integrated Gradients

### 10.1. SHAP

SHAP dùng ý tưởng Shapley values để phân bổ output difference giữa các features theo một background/reference distribution. Một số variants có tính chất additive phù hợp với model/explainer assumptions.

Khi trình bày, ghi:
- Explainer variant.
- Background data.
- Output/class được giải thích.
- Output scale.
- Feature dependence assumptions.
- Local accuracy hoặc approximation diagnostics nếu có.

### 10.2. LIME

LIME tạo các perturbations quanh mẫu cần giải thích và fit một surrogate model cục bộ để xấp xỉ model gốc trong vùng lân cận. Hãy trình bày feature/segment nổi bật cùng fidelity của surrogate trong neighborhood.

Không diễn giải surrogate như một quy luật toàn cục. Kết quả phụ thuộc perturbation distribution, kernel width, feature representation và random seed.

### 10.3. Integrated Gradients

Integrated Gradients tích phân gradients dọc đường từ baseline tới input. Kết quả phụ thuộc baseline và cách định nghĩa input/output. Với người dùng, có thể trình bày vùng/feature được gán attribution và giải thích baseline được chọn là gì.

### 10.4. Không xếp hạng phương pháp bằng một biểu đồ đẹp

Một explanation trực quan chưa chắc faithful. So sánh phương pháp bằng fidelity, stability, sensitivity, compute cost và usefulness trong tác vụ cụ thể.

## 11. Trình bày counterfactual explanations

Counterfactual mô tả một thay đổi giả định của input có thể làm model prediction thay đổi. Ví dụ: “Nếu độ lệch kích thước thấp hơn ngưỡng X trong khi các yếu tố khác giữ như hiện tại, model có thể chuyển sang nhãn bình thường.”

### 11.1. Điều kiện của counterfactual tốt

- Gần với input hiện tại theo metric có ý nghĩa.
- Thay đổi khả thi trong thực tế.
- Tôn trọng ràng buộc nghiệp vụ.
- Không thay đổi các biến bất khả thi hoặc bất biến.
- Được kiểm tra lại bằng model.
- Nêu rõ đây là mô phỏng theo model.

### 11.2. Không biến counterfactual thành lời khuyên nhân quả

Một counterfactual của model không chứng minh hành động đó ngoài đời sẽ tạo ra kết quả tương tự. Nếu thay đổi một feature không thể thực hiện độc lập hoặc có quan hệ nhân quả phức tạp, cần nói rõ.

### 11.3. Trình bày nhiều phương án

Nếu có nhiều counterfactual khả thi, nhóm theo loại hành động và chi phí. Không chỉ chọn phương án có khoảng cách số học nhỏ nhất nếu nó không thể thực hiện trong quy trình thực tế.

## 12. Trình bày example-based explanations

Example-based explanations dùng các mẫu tương tự, prototypes hoặc representative examples để giúp người dùng đối chiếu.

### 12.1. Mẫu tương tự

Hiển thị:
- Mẫu tham chiếu.
- Nhãn hoặc outcome đã xác minh.
- Tiêu chí tương tự.
- Khoảng cách hoặc similarity score.
- Những khác biệt quan trọng.

Không gọi hai mẫu là tương tự nếu chỉ dùng một embedding không được kiểm chứng cho domain đó.

### 12.2. Prototype và counterexample

Prototype đại diện cho một vùng/lớp theo cách xây dựng cụ thể. Counterexample là trường hợp gần nhưng có outcome khác. Chúng có thể hỗ trợ người dùng hiểu ranh giới, nhưng cần kiểm tra tính đại diện và nhãn.

### 12.3. Rủi ro

Một ví dụ nổi bật có thể không đại diện cho toàn bộ lớp. Cần tránh cherry-pick và ghi số lượng/nguồn tham chiếu khi phù hợp.

## 13. Trình bày giải thích cho ảnh

Với ảnh, các artifact thường gặp gồm saliency map, Grad-CAM, Integrated Gradients, occlusion sensitivity và segmentation masks.

### 13.1. Heatmap

Heatmap cần:
- Overlay trên ảnh gốc.
- Thang màu và chú giải.
- Mức opacity phù hợp.
- Tên output/class được giải thích.
- Ghi rõ phương pháp.
- Cho phép xem ảnh gốc cạnh ảnh overlay.

Không chỉ hiển thị heatmap riêng vì người dùng khó biết vị trí tương ứng.

### 13.2. Grad-CAM

Grad-CAM dùng gradients của target score đối với feature maps của một convolutional layer để tạo localization map. Nó cho biết vùng activation có liên quan tới score theo phương pháp, không chứng minh pixel trong vùng là nguyên nhân duy nhất.

### 13.3. Occlusion

Occlusion sensitivity che từng vùng input và đo output thay đổi. Kích thước patch, cách điền vùng che và stride ảnh hưởng kết quả. Nên ghi các lựa chọn này trong phần kỹ thuật.

### 13.4. Ngôn ngữ cho người vận hành

Có thể nói: “Vùng được đánh dấu là nơi model tập trung nhiều khi dự đoán lỗi bề mặt. Hãy kiểm tra vùng này trên ảnh gốc.” Tránh nói: “Model chứng minh lỗi nằm chính xác tại vùng này” nếu phương pháp chỉ tạo saliency map.

## 14. Trình bày giải thích cho văn bản

Với văn bản, explanation có thể đánh dấu tokens, spans, câu hoặc cụm từ có attribution cao.

### 14.1. Hiển thị theo span

Tô sáng các đoạn liên quan trực tiếp trên văn bản gốc. Cần có legend cho contribution tăng/giảm score và tránh dùng quá nhiều màu.

### 14.2. Tokenization

Attribution theo token có thể chia từ thành subword pieces. Với người dùng nghiệp vụ, nên gộp lại thành từ/cụm từ nhưng giữ mapping để truy xuất về token gốc.

### 14.3. Không suy diễn ý định

Nếu một cụm từ làm tăng score của lớp “spam”, điều đó không chứng minh người viết có ý định spam. Nó chỉ biểu thị tín hiệu model sử dụng theo phương pháp giải thích.

### 14.4. Ngôn ngữ đa nghĩa

Từ ngữ phụ thuộc ngữ cảnh, phủ định và mỉa mai. Attribution đơn lẻ trên token có thể bỏ lỡ quan hệ câu. Nên hiển thị cả câu và ngữ cảnh lân cận khi cần.

## 15. Trình bày giải thích cho âm thanh và video

### 15.1. Âm thanh

Các hình thức thường dùng:
- Waveform với vùng thời gian được đánh dấu.
- Spectrogram với vùng thời gian/tần số.
- Phân đoạn âm thanh và nhãn sự kiện.
- So sánh score khi che hoặc làm nhiễu đoạn âm thanh.

Ghi rõ trục thời gian, đơn vị tần số, window/hop size và cách chuẩn hóa nếu hiển thị spectrogram cho chuyên gia.

### 15.2. Video

Kết hợp timeline với key frames. Nếu explanation thay đổi theo thời gian, đánh dấu frame/segment và cho phép phát lại đoạn liên quan. Không chỉ đưa một frame đại diện nếu model dùng temporal context.

### 15.3. Đồng bộ đa phương thức

Nếu giải thích kết hợp audio và video, hiển thị timestamps chung. Nếu text transcript được align với audio, cho phép truy xuất đoạn âm thanh tương ứng. Sai lệch thời gian có thể khiến người dùng hiểu nhầm evidence.

## 16. Trình bày giải thích cho chuỗi thời gian

Với time series, explanation thường gắn với feature channels và khoảng thời gian.

Có thể hiển thị:
- Đường tín hiệu gốc.
- Khoảng thời gian attribution cao.
- Kênh cảm biến liên quan.
- Ngưỡng hoặc baseline.
- Các event/maintenance markers.
- Output score trước/sau một intervention được định nghĩa.

### 16.1. Temporal attribution

Một khoảng thời gian có attribution cao cho biết đoạn đó đóng góp vào output theo phương pháp, không chứng minh sự kiện trong đoạn là nguyên nhân. Cần nêu cửa sổ thời gian và cách tổng hợp attribution.

### 16.2. Lag và context window

Model có thể dùng thông tin trễ hoặc cửa sổ dài. Khi trình bày cho người vận hành, cần cho biết mốc thời gian và độ dài context để họ đối chiếu với nhật ký thiết bị.

### 16.3. Thiếu dữ liệu

Nếu có missing sensor values, cần phân biệt vùng thiếu dữ liệu với vùng model đánh giá quan trọng. Dùng pattern/legend riêng, không dùng cùng màu.

## 17. Trình bày giải thích cho đồ thị

Graph neural networks có thể dự đoán trên node, edge hoặc toàn graph. Explanation có thể làm nổi bật:
- Node quan trọng.
- Edge hoặc quan hệ quan trọng.
- Subgraph được chọn.
- Feature của node/edge.
- Neighbor context.

### 17.1. Giữ cấu trúc dễ đọc

Với graph lớn, hiển thị subgraph liên quan và cho phép mở rộng neighbors. Nêu tiêu chí chọn subgraph, số hops và threshold.

### 17.2. Không nhầm centrality với explanation

Một node có centrality cao không nhất thiết là node đóng góp nhiều cho prediction. Structural statistics và model attribution là hai khái niệm khác nhau.

### 17.3. Quan hệ và ngữ nghĩa

Đổi node IDs thành tên nghiệp vụ chỉ khi mapping hợp lệ. Không lộ dữ liệu cá nhân hoặc quan hệ riêng tư khi hiển thị graph.

## 18. Trình bày uncertainty và độ tin cậy của explanation

Cần phân biệt ít nhất ba điều:
1. **Prediction confidence/uncertainty:** mô hình chắc chắn tới mức nào về output theo một score.
2. **Explanation reliability:** explanation có ổn định và faithful tới mức nào theo kiểm tra.
3. **Data support:** input có nằm trong phạm vi dữ liệu/điều kiện mà model đã được đánh giá hay không.

Một model có thể confidence cao nhưng explanation không ổn định. Ngược lại, explanation có thể ổn định nhưng model vẫn dự đoán sai.

### 18.1. Confidence không phải xác suất đúng tuyệt đối

Nếu hiển thị confidence 0.92, cần cho biết score được calibration thế nào và trên dữ liệu nào. Không tự đổi confidence thành “92% chắc chắn đúng” nếu calibration chưa được kiểm chứng.

### 18.2. Explanation stability

Có thể kiểm tra explanation khi input thay đổi rất nhỏ, seed khác nhau hoặc explainer parameters thay đổi. Nếu ranking/heatmap thay đổi mạnh, cần thông báo giới hạn hoặc chọn cách trình bày ít khẳng định hơn.

### 18.3. Fidelity

Fidelity đo mức explanation phản ánh model behavior theo một định nghĩa và tập đánh giá cụ thể. Với LIME, có thể đo surrogate fidelity trong neighborhood; với feature attribution, có thể dùng perturbation tests phù hợp. Không có một fidelity metric chung cho mọi modality.

### 18.4. Hiển thị trạng thái dễ hiểu

Có thể dùng các nhãn:
- “Đã kiểm tra trên điều kiện tương tự.”
- “Kết quả giải thích thay đổi khi input thay đổi nhẹ.”
- “Mẫu nằm ngoài phạm vi dữ liệu đã đánh giá.”
- “Cần người có chuyên môn xem xét.”

Mỗi nhãn phải gắn với rule/metric cụ thể, không dùng như badge trang trí.

## 19. Giải thích phương pháp và baseline

Khi người dùng mở phần kỹ thuật, cần cho biết explanation được tạo ra như thế nào.

Các trường nên có:
- Method name và version.
- Target class/output.
- Baseline/reference sample hoặc background distribution.
- Feature representation và preprocessing.
- Parameters (ví dụ layer, number of samples, perturbation size).
- Random seed nếu có stochastic sampling.
- Output scale.
- Approximation/fidelity diagnostics.
- Ngày tạo và model version.

### 19.1. Baseline làm thay đổi cách diễn giải

Attribution thường trả lời câu hỏi “đóng góp so với baseline nào?”. Nếu baseline là mean training embedding, kết quả khác baseline là một sample điển hình hoặc zero input. Người đọc cần biết mốc so sánh.

### 19.2. Phương pháp xấp xỉ

LIME, sampling-based SHAP và một số perturbation explainers có yếu tố xấp xỉ/ngẫu nhiên. Có thể hiển thị số perturbations, seed và stability interval nếu cần.

### 19.3. Không giấu method mismatch

Không được gọi mọi heatmap là Grad-CAM hoặc mọi feature ranking là SHAP. Tên phương pháp phải khớp pipeline thực tế.

## 20. Thiết kế biểu đồ và visual hierarchy

Một màn hình giải thích tốt có thứ bậc thị giác rõ:
1. Kết quả chính.
2. Bằng chứng quan trọng nhất.
3. Mức uncertainty/giới hạn.
4. Hành động tiếp theo.
5. Chi tiết kỹ thuật có thể mở rộng.

### 20.1. Bar và waterfall charts

Bar chart phù hợp xếp hạng contributions; waterfall chart hữu ích khi giải thích cách contributions cộng từ base value tới output. Luôn hiển thị units, baseline, output scale và dấu.

### 20.2. Heatmaps

Dùng cùng colormap và legend giữa các mẫu nếu muốn so sánh. Không tự động chuẩn hóa mỗi heatmap độc lập rồi so độ đậm giữa samples, vì thang màu khác nhau có thể gây hiểu nhầm.

### 20.3. Màu sắc và hình dạng

Không chỉ dùng đỏ/xanh để truyền đạt ý nghĩa; hỗ trợ labels, patterns hoặc symbols cho người mù màu. Tránh gán đỏ luôn là xấu nếu dấu attribution chỉ biểu thị tăng output.

### 20.4. Tránh quá tải

Chỉ đưa các evidence liên quan nhất lên màn hình đầu. Các features ít quan trọng, metadata và diagnostics có thể đặt ở bảng chi tiết. Không hiển thị quá nhiều decimal places.

## 21. Ngôn ngữ, thuật ngữ và khả năng tiếp cận

### 21.1. Dùng từ theo ngữ cảnh

Thay “positive SHAP contribution” bằng “yếu tố này làm điểm của lớp đang xem tăng” nếu phù hợp. Nếu thuật ngữ kỹ thuật cần thiết, ghi thuật ngữ gốc trong phần chi tiết.

### 21.2. Câu ngắn và cụ thể

Ưu tiên:
- “Model đánh dấu đoạn 12–15 giây.”
- “Độ rung tăng là tín hiệu làm score bất thường cao hơn.”
- “Hãy kiểm tra lại cảm biến trước khi xác nhận.”

Tránh:
- “Mạng đã hiểu rằng thiết bị sắp hỏng.”
- “Đây chắc chắn là nguyên nhân.”
- “Model tin tưởng 99%” khi chỉ có raw softmax score.

### 21.3. Đơn vị và định dạng

Hiển thị đơn vị, múi giờ, decimal separator và ngày tháng theo ngữ cảnh địa phương. Với dữ liệu chuỗi thời gian, ghi rõ timezone và khoảng thời gian.

### 21.4. Accessibility

Cung cấp mô tả văn bản cho biểu đồ, keyboard navigation, contrast đủ cao, font dễ đọc và không phụ thuộc duy nhất vào màu. Heatmap nên có bản tóm tắt textual; audio explanation nên có timestamps và transcript khi phù hợp.

## 22. Chuyển explanation thành hành động

Explanation nên giúp người nhận xác định bước tiếp theo, nhưng hành động phải nằm trong quyền và quy trình của họ.

Ví dụ:
- Người dùng cuối: xem lại thông tin đầu vào hoặc yêu cầu hỗ trợ.
- Người vận hành: chụp lại ảnh, kiểm tra vùng được đánh dấu hoặc đo lại cảm biến.
- Chuyên gia: đối chiếu tiêu chuẩn, xem dữ liệu tham chiếu và quyết định trường hợp ngoại lệ.
- Kỹ sư ML: kiểm tra preprocessing, feature drift, explainer stability và model version.
- Auditor: truy xuất bằng chứng, xác nhận quy trình và lưu quyết định.

### 22.1. Phân biệt gợi ý và lệnh

Dùng ngôn ngữ “có thể kiểm tra”, “nên đối chiếu” khi evidence chỉ hỗ trợ kiểm tra thêm. Không biến attribution thành chỉ thị bắt buộc hoặc tự động thay thế quy trình phê duyệt.

### 22.2. Đưa ra hành động có thể xác minh

Một hành động tốt có đối tượng, vị trí/thời gian, cách kiểm tra và điều kiện hoàn tất. “Kiểm tra lại” quá chung; “chụp lại vùng cạnh trái dưới trong điều kiện đủ sáng” cụ thể hơn nếu đó thực sự là thao tác hợp lệ.

### 22.3. Khi không có hành động an toàn

Nếu explanation không ổn định hoặc mẫu ngoài phạm vi, hiển thị rằng cần chuyên gia xem xét. Không tự tạo khuyến nghị dựa trên evidence không đủ.

## 23. Những cách trình bày dễ gây hiểu nhầm

Tránh các lỗi sau:

- Gọi attribution là nguyên nhân.
- Gọi softmax score là xác suất đúng đã được kiểm chứng.
- Hiển thị heatmap mà không có ảnh gốc, target class hoặc legend.
- So sánh heatmaps được chuẩn hóa độc lập như thể cùng thang đo.
- Chỉ trình bày top features mà bỏ baseline và output scale.
- Chuyển score kỹ thuật thành nhãn “cao/thấp” không có threshold định nghĩa.
- Dùng một explanation local để kết luận về toàn bộ population.
- Dùng global importance để giải thích một cá nhân/mẫu cụ thể.
- Trình bày counterfactual không khả thi.
- Chỉ chọn examples thuận lợi và bỏ các trường hợp model thất bại.
- Dùng attention weights như bằng chứng giải thích đầy đủ.
- Ẩn uncertainty hoặc model limitations ở phần người dùng không thể truy cập.

## 24. Quyền riêng tư và dữ liệu nhạy cảm

Explanation có thể làm lộ thông tin mà prediction thông thường không hiển thị:
- Từ khóa hoặc đoạn văn bản riêng tư.
- Khuôn mặt, biển số hoặc vị trí.
- Node/edge trong graph thể hiện quan hệ cá nhân.
- Feature nhạy cảm hoặc proxy của chúng.
- Mẫu tham chiếu thuộc người dùng khác.

Chỉ hiển thị evidence cần thiết cho nhiệm vụ và quyền của người nhận. Cần masking/redaction, access control và audit logs khi phù hợp. Không dùng explanation như lý do để tiết lộ raw training examples hoặc dữ liệu của người khác.

## 25. Đánh giá chất lượng trình bày

Một explanation interface cần được đánh giá ở cả cấp kỹ thuật và cấp người dùng.

### 25.1. Technical quality

- Fidelity với model behavior.
- Stability dưới perturbations hợp lý.
- Sensitivity khi thay đổi feature quan trọng.
- Completeness/additivity khi phương pháp có thuộc tính đó.
- Runtime và memory cost.
- Reproducibility.

### 25.2. User comprehension

Kiểm tra người dùng có thể:
- Nêu đúng prediction.
- Giải thích đúng ý nghĩa legend/score.
- Nhận biết điều gì explanation không chứng minh.
- Xác định baseline hoặc nhóm tham chiếu.
- Phân biệt uncertainty của model với độ tin cậy của explanation.

### 25.3. Usefulness và decision quality

Đo:
- Thời gian hoàn thành tác vụ.
- Tỷ lệ phát hiện lỗi model.
- Chất lượng quyết định sau khi xem explanation.
- Tỷ lệ hành động phù hợp.
- Mức phụ thuộc quá mức hoặc bỏ qua model.
- Tỷ lệ escalation/review.
- Mức tự tin của người dùng so với độ chính xác thực tế.

### 25.4. Không chỉ hỏi “người dùng có thích không?”

Một giao diện dễ nhìn có thể làm người dùng quá tin vào model. Đánh giá cần kiểm tra hiểu đúng và quyết định tốt hơn, không chỉ preference hoặc satisfaction.

## 26. Quy trình thiết kế trình bày explanation

Một quy trình có thể áp dụng:

1. Xác định quyết định và người nhận.
2. Xác định prediction output và explanation artifact.
3. Kiểm tra method assumptions, baseline và reliability.
4. Chọn evidence phù hợp với modality và tác vụ.
5. Viết bản tóm tắt bằng ngôn ngữ của người nhận.
6. Bổ sung limitation, uncertainty và next step.
7. Thiết kế phần chi tiết kỹ thuật.
8. Kiểm tra consistency giữa summary và raw explanation.
9. Thử nghiệm với người dùng đại diện.
10. Đo comprehension, decision quality và failure modes.
11. Điều chỉnh giao diện, wording và threshold.
12. Lưu version và audit metadata.

### 26.1. Kiểm tra nhất quán

Nếu phần tóm tắt nói feature A làm score tăng, raw attribution phải có dấu và scale phù hợp. Nếu heatmap được mô tả là vùng quan trọng, cần ghi đúng target score mà heatmap giải thích.

### 26.2. Kiểm tra ngược

Cho người dùng đọc explanation rồi yêu cầu họ mô tả lại ý nghĩa. Nếu họ kết luận “A là nguyên nhân chắc chắn”, câu chữ hoặc visual design có thể đang gây hiểu nhầm.

## 27. Mẫu trình bày theo từng nhóm người dùng

| Người nhận | Nội dung nên hiển thị trước | Chi tiết mở rộng |
|---|---|---|
| Người dùng cuối | Kết quả, ý nghĩa đơn giản, bước tiếp theo | Cách liên hệ/hỗ trợ, giới hạn |
| Người vận hành | Evidence, vị trí/thời gian, thao tác xác minh | Score, threshold, lịch sử mẫu |
| Chuyên gia nghiệp vụ | Top factors, baseline, context, alternatives | Attribution values, cohort comparisons |
| Kỹ sư ML | Model output, method, scores, preprocessing | Raw tensors, configs, fidelity/stability |
| Auditor/reviewer | Kết luận, evidence, scope, provenance | Version history, validation, access logs |

### 27.1. Mẫu tóm tắt cho người dùng cuối

“Model đánh dấu mẫu này cần được xem xét thêm. Dấu hiệu nổi bật nằm ở vùng bề mặt phía dưới. Hãy đối chiếu ảnh gốc trước khi xác nhận kết quả.”

### 27.2. Mẫu cho người vận hành

“Kết quả: cần kiểm tra lại. Evidence: vùng cạnh dưới có attribution cao cho lớp ‘bất thường’. Thao tác: chụp lại vùng này với ánh sáng chuẩn và so sánh với tiêu chuẩn kiểm tra. Heatmap là tín hiệu hỗ trợ, không thay thế kiểm định.”

### 27.3. Mẫu cho chuyên gia

“Prediction: anomaly. Explainer: Grad-CAM trên target logit của lớp anomaly. Vùng activation tập trung ở cạnh dưới và bề mặt có kết cấu không đồng nhất. Kết quả cần được đối chiếu với ảnh gốc, các mẫu tham chiếu và điều kiện thu nhận.”

### 27.4. Mẫu cho kỹ sư/auditor

“Model version, preprocessing, target output, explainer method/version, baseline/background, raw score, feature/region attribution, calibration/OOD flags, stability/fidelity metrics, timestamp và data lineage được lưu kèm artifact.”

## 28. Ví dụ xuyên suốt: hệ thống kiểm tra bề mặt sản phẩm

Giả sử model nhận ảnh sản phẩm và dự đoán hai lớp: bình thường hoặc cần kiểm tra. Explanation method tạo Grad-CAM overlay cho target logit của lớp “cần kiểm tra”.

Kết quả kỹ thuật:
- Prediction: cần kiểm tra.
- Target: logit lớp “cần kiểm tra”.
- Heatmap: activation tập trung ở vùng cạnh dưới.
- Input: ảnh camera dây chuyền.
- Model: phiên bản đã được kiểm định trên một nhóm camera và điều kiện chiếu sáng xác định.

### 28.1. Người dùng cuối

“Ảnh này được đánh dấu cần xem xét. Vui lòng gửi mẫu tới bước kiểm tra tiếp theo.” Không cần trình bày gradient hoặc feature map.

### 28.2. Người vận hành

“Vùng cạnh dưới được model đánh dấu nổi bật. Kiểm tra lại vùng này trên ảnh gốc; nếu ảnh bị lóa hoặc thiếu sáng, chụp lại theo quy trình chuẩn.”

### 28.3. Chuyên gia chất lượng

Hiển thị ảnh gốc và overlay cạnh nhau, kèm vùng được đánh dấu, các mẫu tham chiếu cùng loại và điều kiện camera. Nêu rằng heatmap cho biết vùng liên quan tới target logit theo Grad-CAM, không xác nhận nguyên nhân lỗi.

### 28.4. Kỹ sư ML

Hiển thị model checkpoint, target layer, target class, input preprocessing, normalization, heatmap parameters, inference score, validation scope và stability tests. Có thể so sánh với occlusion sensitivity nếu cần kiểm tra robustness của localization.

### 28.5. Bài học từ ví dụ

Cả bốn bản trình bày dùng chung một prediction và một explanation artifact. Chỉ cách diễn đạt, mức chi tiết và hành động thay đổi. Điều này giúp tránh việc các nhóm nhận được những “lý do” mâu thuẫn nhau.

## 29. PyTorch: lưu kết quả giải thích có cấu trúc

Nên tách dữ liệu explanation khỏi lớp giao diện. Schema lưu method, target, baseline, evidence, uncertainty và provenance; renderer chọn trường cần thiết theo audience.

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class EvidenceItem:
    name: str
    value: Any
    contribution: float | None = None
    unit: str | None = None
    direction: str | None = None
    location: str | None = None

@dataclass
class ExplanationRecord:
    prediction: str
    output_name: str
    output_value: float
    output_scale: str
    method: str
    target: str
    baseline_description: str
    evidence: list[EvidenceItem] = field(default_factory=list)
    prediction_confidence: float | None = None
    explanation_stability: float | None = None
    limitations: list[str] = field(default_factory=list)
    next_step: str | None = None
    model_version: str = "unknown"
    explainer_version: str = "unknown"
```

Các trường confidence và stability là riêng biệt. Nếu không có metric stability đã được định nghĩa, để None thay vì tự tạo một con số. Output scale phải ghi rõ logit, probability, regression units hoặc score khác.

## 30. Python: tạo bản trình bày theo audience

Ví dụ sau tạo một view đơn giản cho từng nhóm. Trong ứng dụng thực tế, cần kiểm soát quyền truy cập và kiểm tra nội dung trước khi hiển thị.

```python
def render_explanation(record, audience, top_k=3):
    ranked = sorted(
        record.evidence,
        key=lambda item: abs(item.contribution or 0.0),
        reverse=True,
    )

    if audience == "end_user":
        return {
            "result": record.prediction,
            "meaning": record.output_name,
            "next_step": record.next_step,
            "important_limit": (
                record.limitations[0]
                if record.limitations else None
            ),
        }

    if audience == "operator":
        return {
            "result": record.prediction,
            "evidence": [
                {
                    "name": item.name,
                    "location": item.location,
                    "direction": item.direction,
                    "unit": item.unit,
                }
                for item in ranked[:top_k]
            ],
            "next_step": record.next_step,
            "limitations": record.limitations,
        }

    if audience in {"domain_expert", "ml_engineer", "auditor"}:
        return {
            "prediction": record.prediction,
            "output": {
                "name": record.output_name,
                "value": record.output_value,
                "scale": record.output_scale,
            },
            "method": record.method,
            "target": record.target,
            "baseline": record.baseline_description,
            "evidence": [
                item.__dict__ for item in ranked
            ],
            "prediction_confidence": record.prediction_confidence,
            "explanation_stability": record.explanation_stability,
            "limitations": record.limitations,
            "model_version": record.model_version,
            "explainer_version": record.explainer_version,
        }

    raise ValueError(f"Unsupported audience: {audience}")
```

Đây là minh họa cho progressive disclosure, không phải policy engine hoàn chỉnh. Auditor hoặc ML engineer có thể cần access control riêng và raw artifacts được lưu bất biến; không nên dùng audience string đơn thuần để quyết định quyền truy cập.

## 31. Python: kiểm tra consistency và giới hạn dữ liệu

Một renderer không nên tạo lời giải thích từ những trường thiếu hoặc tự gán ý nghĩa cho score. Có thể kiểm tra các trường tối thiểu trước khi trình bày:

```python
def validate_explanation_record(record):
    errors = []

    if not record.prediction:
        errors.append("missing prediction")

    if not record.method:
        errors.append("missing explanation method")

    if not record.target:
        errors.append("missing target output")

    if not record.output_scale:
        errors.append("missing output scale")

    if record.explanation_stability is not None:
        if not 0.0 <= record.explanation_stability <= 1.0:
            errors.append("stability must be in [0, 1]")

    for item in record.evidence:
        if item.contribution is not None:
            if not isinstance(item.contribution, (int, float)):
                errors.append(f"invalid contribution: {item.name}")

    return errors
```

Kiểm tra kiểu dữ liệu không chứng minh explanation faithful hoặc đúng. Nó chỉ ngăn một số lỗi schema. Fidelity, stability và domain validity cần được đánh giá bằng các kiểm thử riêng.

## 32. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người dùng nghĩ attribution là nguyên nhân | Wording quá mạnh | Dùng “liên quan tới score” và nêu giới hạn |
| Người dùng không hiểu heatmap | Thiếu ảnh gốc/legend/target | Hiển thị overlay cạnh ảnh gốc và mô tả văn bản |
| Chuyên gia không tái lập được kết quả | Thiếu baseline, method version hoặc config | Lưu provenance và explainer parameters |
| Người vận hành không biết làm gì | Explanation chỉ có scores | Thêm bước xác minh phù hợp quy trình |
| Người dùng quá tin model | Confidence bị gọi là xác suất đúng | Nêu calibration scope và uncertainty |
| Top features thay đổi giữa lần chạy | Explanation instability | Đo stability và báo caveat |
| Các nhóm nhận lý do khác nhau | Renderer thay đổi ý nghĩa hoặc target | Dùng chung artifact, kiểm tra consistency |
| Global importance bị dùng cho mẫu cá nhân | Nhầm global với local | Gắn scope và sample ID rõ ràng |
| Counterfactual không khả thi | Không có domain constraints | Thêm feasibility checks và expert review |
| Heatmaps khó so sánh | Mỗi ảnh tự scale màu | Dùng scale chung khi so sánh |
| Văn bản bị tô token khó đọc | Subword fragmentation | Gộp span và giữ mapping về tokens |
| Audio/video không đồng bộ | Timestamp/alignment sai | Kiểm tra timebase và hiển thị timestamps |
| Graph explanation quá rối | Hiển thị toàn graph | Dùng subgraph và mở rộng theo nhu cầu |
| Giao diện đẹp nhưng quyết định kém | Chỉ đo satisfaction | Đo comprehension và decision quality |
| Lộ dữ liệu tham chiếu | Thiếu access control/redaction | Giới hạn quyền và ẩn thông tin nhạy cảm |

## 33. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Chọn mức giải thích

Một nhân viên vận hành cần quyết định có chụp lại ảnh sản phẩm hay chuyển mẫu sang chuyên gia. Họ không biết SHAP hoặc Grad-CAM. Nên hiển thị những gì trước?

<details>
<summary>Đáp án bài 1</summary>

Hiển thị kết quả, vùng ảnh cần chú ý trên ảnh gốc, lý do ở ngôn ngữ nghiệp vụ, bước xác minh cụ thể và giới hạn rằng heatmap chỉ là tín hiệu hỗ trợ. Có thể mở chi tiết phương pháp khi họ cần.

</details>

### Bài 2 — Confidence và explanation stability

Model confidence là 0.97 nhưng heatmap thay đổi mạnh khi ảnh dịch chuyển vài pixel. Có nên trình bày kết quả như một explanation đáng tin cậy không?

<details>
<summary>Đáp án bài 2</summary>

Không nên. Confidence của prediction và stability của explanation là hai thuộc tính khác nhau. Cần kiểm tra lại prediction, đo stability và thông báo rằng vùng giải thích chưa ổn định.

</details>

### Bài 3 — Attribution direction

Một feature có SHAP value âm cho logit lớp “bất thường”. Có thể nói feature này “tốt” không?

<details>
<summary>Đáp án bài 3</summary>

Không thể kết luận chung như vậy. Dấu âm chỉ cho biết feature làm giảm output của target class so với baseline theo cách giải thích đang dùng. Nó không tự động mang ý nghĩa tốt/xấu hoặc quan hệ nhân quả.

</details>

### Bài 4 — Baseline

Vì sao báo cáo SHAP cần ghi background/baseline data?

<details>
<summary>Đáp án bài 4</summary>

Attribution được diễn giải tương đối với reference distribution. Thay baseline có thể làm base value và contributions thay đổi. Người đọc cần biết mốc so sánh để diễn giải đúng.

</details>

### Bài 5 — Global và local

Global feature importance cho thấy nhiệt độ là feature quan trọng nhất. Có thể kết luận nhiệt độ là yếu tố quan trọng nhất cho một mẫu cụ thể không?

<details>
<summary>Đáp án bài 5</summary>

Không. Global importance tổng hợp trên tập mẫu. Với một mẫu cụ thể cần local explanation và vẫn phải ghi phương pháp, baseline cùng giới hạn.

</details>

### Bài 6 — Counterfactual

Model cho biết nếu giảm giá trị cảm biến A thì score lỗi giảm. Có thể yêu cầu kỹ thuật viên điều chỉnh cảm biến A ngay không?

<details>
<summary>Đáp án bài 6</summary>

Không nên chỉ dựa vào counterfactual. Nó mô tả thay đổi input giả định đối với model, không chứng minh điều chỉnh cảm biến ngoài đời sẽ cải thiện thiết bị. Cần kiểm tra tính khả thi, quan hệ vật lý và quy trình domain.

</details>

### Bài 7 — Chọn biểu đồ theo modality

Bạn cần trình bày explanation cho audio event detector và time-series anomaly detector. Hãy đề xuất một cách hiển thị cho mỗi loại.

<details>
<summary>Đáp án bài 7</summary>

Audio: waveform hoặc spectrogram với đoạn thời gian/tần số được đánh dấu, legend và timestamp. Time series: tín hiệu gốc theo thời gian, vùng attribution, kênh cảm biến, đơn vị và event markers. Cần phân biệt vùng thiếu dữ liệu với vùng được model đánh dấu.

</details>

### Bài 8 — Fidelity và usefulness

Một heatmap được người dùng đánh giá rất dễ hiểu nhưng perturbation test cho thấy nó không phản ánh model behavior. Có nên triển khai không?

<details>
<summary>Đáp án bài 8</summary>

Chưa nên xem heatmap đó là bằng chứng đáng tin. Dễ hiểu không thay thế fidelity. Cần chọn/hiệu chỉnh phương pháp, kiểm tra stability và thử nghiệm usefulness sau khi technical validity đạt yêu cầu.

</details>

### Bài 9 — Audience privacy

Một kỹ sư có quyền xem raw text và training examples, còn nhân viên vận hành chỉ cần biết vùng dữ liệu liên quan. Làm sao thiết kế hai view?

<details>
<summary>Đáp án bài 9</summary>

Dùng chung explanation record nhưng renderer và access control khác nhau. View vận hành chỉ hiển thị span đã được redaction hoặc feature summary cần thiết; view kỹ thuật mở raw artifact cho người có quyền. Không để audience level thay thế authorization.

</details>

### Bài 10 — Đánh giá giao diện

Nêu bốn phép đo để đánh giá một giao diện giải thích mô hình ngoài việc hỏi người dùng có thích giao diện không.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Có thể đo comprehension accuracy, thời gian hoàn thành tác vụ, decision quality/error rate, khả năng phát hiện model failure, tỷ lệ escalation phù hợp, mức over-reliance và consistency khi input thay đổi. Cần thử với người dùng đại diện và tác vụ thực tế.

</details>

## 34. Checklist trước khi phát hành giao diện giải thích

- [ ] Đã xác định người nhận, nhiệm vụ và quyền hành động.
- [ ] Đã xác định prediction và output đang được giải thích.
- [ ] Đã phân biệt local, global, counterfactual, example-based và uncertainty artifacts.
- [ ] Đã chọn mức chi tiết phù hợp và progressive disclosure.
- [ ] Đã giữ nguyên dấu, scale và baseline của attribution.
- [ ] Đã ghi method, version, target output và reference data.
- [ ] Đã phân biệt prediction confidence với explanation reliability.
- [ ] Đã kiểm tra fidelity và stability theo modality.
- [ ] Đã dùng visual legend, units, timestamps và labels rõ ràng.
- [ ] Đã cung cấp text alternative cho hình ảnh/biểu đồ.
- [ ] Đã tránh ngôn ngữ nhân quả khi chỉ có attribution.
- [ ] Đã kiểm tra feasibility của counterfactuals.
- [ ] Đã xác minh examples và prototypes có tính đại diện.
- [ ] Đã có caveats và OOD/uncertainty flags phù hợp.
- [ ] Đã gắn hành động tiếp theo với quy trình và quyền người dùng.
- [ ] Đã bảo vệ raw inputs và reference examples.
- [ ] Đã thử nghiệm comprehension với người dùng đại diện.
- [ ] Đã đo decision quality và nguy cơ over-reliance.
- [ ] Đã kiểm tra consistency giữa các audience views.
- [ ] Đã lưu provenance, version và audit metadata.

## 35. Ghi nhớ cốt lõi

Một kết quả giải thích chỉ có ích khi người nhận hiểu đúng ý nghĩa, biết giới hạn và có thể dùng nó trong nhiệm vụ của mình. Hãy bắt đầu từ người dùng và quyết định cần hỗ trợ, sau đó chọn mức chi tiết, thuật ngữ, biểu đồ và hành động. Progressive disclosure giúp cùng một explanation artifact phục vụ người dùng cuối, người vận hành, chuyên gia, kỹ sư và auditor mà không làm thay đổi ý nghĩa của bằng chứng.

Feature attribution, heatmap, counterfactual, example-based và global importance trả lời các câu hỏi khác nhau. Cần ghi rõ target, baseline, output scale và method. Không diễn giải attribution thành nguyên nhân; không nhầm confidence với độ tin cậy của explanation; không xem một heatmap đẹp là bằng chứng faithful. Mỗi modality cần cách trình bày phù hợp với cấu trúc dữ liệu và có chú giải rõ.

Với **AI_DEEP_LEARNING**, giao diện giải thích cần cân bằng tính dễ hiểu, fidelity, uncertainty, privacy và khả năng hành động. Đánh giá bằng comprehension, decision quality, failure detection và over-reliance, không chỉ mức độ hài lòng. Lưu provenance để người có chuyên môn có thể truy xuất kết quả gốc và tái lập khi cần.
