# Phân biệt lỗi do nhiễu nhãn, thiếu đặc trưng và giới hạn thuật toán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi dự đoán do nhiễu nhãn, thiếu thông tin đặc trưng và giới hạn của thuật toán.
2. Nhận diện khác biệt giữa nhãn sai, nhãn mơ hồ, thiếu feature và giá trị feature bị thiếu.
3. Phân tích lỗi trên tập validation/test và chia lỗi thành các nhóm có ý nghĩa.
4. Thiết kế kiểm toán nhãn để xác minh lỗi gán nhãn và mức độ bất đồng giữa người đánh giá.
5. Dùng error slices, confusion matrix, residual và kiểm tra theo nhóm để tìm pattern.
6. Kiểm tra giả thuyết thiếu đặc trưng bằng feature audit, ablation và dữ liệu bổ sung.
7. Nhận diện giới hạn do biểu diễn mô hình, inductive bias, tối ưu hóa hoặc objective không phù hợp.
8. Dùng learning curves và so sánh họ mô hình để phân biệt underfitting với thiếu dữ liệu.
9. Thiết kế thử nghiệm có kiểm soát để xác nhận nguyên nhân thay vì suy luận chỉ từ tương quan.
10. Ưu tiên biện pháp sửa lỗi theo tác động, chi phí và rủi ro triển khai.

Bài thuộc chương **Phân tích sai số** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm là xác định vì sao mô hình dự đoán sai để chọn hành động sửa phù hợp. Một lỗi quan sát được có thể đến từ nhiều nguồn cùng lúc: nhãn không chính xác, dữ liệu không chứa đủ tín hiệu, hoặc mô hình không biểu diễn/học được quy luật cần thiết. Không nên vội đổi thuật toán trước khi kiểm tra chất lượng nhãn và dữ liệu.

## 1. Vì sao phải phân tích nguồn gốc lỗi?

Giả sử mô hình phát hiện sản phẩm lỗi có recall 78%. Nhóm phát triển có thể nghĩ rằng cần dùng một mô hình phức tạp hơn. Nhưng khi kiểm tra các false negative, họ nhận ra:

- Một số ảnh bị người gán nhãn đánh dấu sai.
- Một số ảnh chụp không thể hiện góc có vết nứt.
- Một số vết nứt rất nhỏ, vượt quá khả năng phân giải của camera.
- Mô hình hiện tại chỉ học texture cục bộ và chưa nắm được cấu trúc toàn ảnh.

Bốn nguyên nhân này cần bốn hướng xử lý khác nhau. Huấn luyện lại mô hình lớn hơn không sửa được nhãn sai hoặc ảnh không chứa thông tin cần thiết.

Phân tích sai số giúp chuyển câu hỏi từ “mô hình sai bao nhiêu?” sang “mô hình sai trong điều kiện nào, do cơ chế nào, và can thiệp nào có thể cải thiện?”.

## 2. Ba nhóm nguyên nhân chính

| Nguồn lỗi | Bản chất | Ví dụ | Hướng kiểm tra |
|---|---|---|---|
| Nhiễu nhãn (label noise) | Target quan sát không đúng hoặc không nhất quán với định nghĩa mục tiêu | Ảnh lỗi bị gán nhãn bình thường | Audit nhãn, adjudication, đo agreement |
| Thiếu đặc trưng (missing/inadequate features) | Dữ liệu đầu vào không chứa hoặc không biểu diễn đủ tín hiệu cần dự đoán | Không có ảnh góc cạnh, thiếu lịch sử trước thời điểm dự báo | Feature audit, thêm nguồn dữ liệu, ablation |
| Giới hạn thuật toán (algorithmic limitations) | Mô hình/thuật toán không biểu diễn hoặc tối ưu tốt quy luật có trong dữ liệu | Linear model không học được tương tác phi tuyến | Learning curve, model family comparison, optimization checks |

Ba nhóm không loại trừ nhau. Nhãn sai có thể tập trung ở những trường hợp feature khó quan sát; mô hình quá đơn giản có thể thất bại nhiều nhất ở nhóm thiếu feature. Cần dùng bằng chứng để xác định mức đóng góp tương đối, không gán mọi lỗi vào một nhãn duy nhất.

## 3. Phân biệt nhiễu nhãn với trường hợp vốn khó

Một dự đoán sai không đồng nghĩa nhãn sai. Có ít nhất bốn tình huống:

1. **Nhãn sai:** dữ liệu ghi nhãn khác với sự thật theo định nghĩa đã thống nhất.
2. **Nhãn mơ hồ:** ngay cả chuyên gia cũng có thể bất đồng vì quy tắc chưa rõ hoặc trường hợp nằm sát ranh giới.
3. **Trường hợp khó nhưng nhãn đúng:** tín hiệu yếu, quan sát thiếu hoặc ví dụ hiếm khiến mô hình khó dự đoán.
4. **Sai số không thể loại bỏ hoàn toàn:** target có tính ngẫu nhiên hoặc phụ thuộc yếu tố không quan sát được tại thời điểm dự đoán.

Ví dụ, hai chuyên gia có thể bất đồng về việc một tổn thương có thuộc nhóm “nghiêm trọng” hay không. Nếu rubric chưa định nghĩa rõ, đây có thể là vấn đề của hướng dẫn gán nhãn hơn là một nhãn sai đơn giản.

Trước khi sửa nhãn, cần xác định ground truth là gì, ai có quyền phân xử và thông tin nào được phép dùng để xác định nhãn.

## 4. Các dạng nhiễu nhãn

### 4.1. Nhiễu ngẫu nhiên (random label noise)

Một tỷ lệ nhãn bị đảo hoặc gán sai mà không phụ thuộc rõ vào feature hay lớp. Ví dụ người gán nhãn bấm nhầm trong một số ít hồ sơ.

### 4.2. Nhiễu phụ thuộc lớp (class-conditional noise)

Xác suất nhãn bị sai phụ thuộc vào lớp thật. Ví dụ một loại lỗi hiếm thường bị nhầm thành loại lỗi phổ biến.

### 4.3. Nhiễu phụ thuộc feature (instance-dependent noise)

Một số vùng dữ liệu khó quan sát có xác suất bị gán sai cao hơn. Ví dụ ảnh mờ, văn bản thiếu ngữ cảnh hoặc âm thanh có tiếng nền.

### 4.4. Nhiễu do định nghĩa nhãn

Rubric không rõ, phiên bản hướng dẫn thay đổi hoặc nhiều nhóm gán nhãn dùng tiêu chuẩn khác nhau. Đây có thể là vấn đề hệ thống, không phải lỗi ngẫu nhiên.

### 4.5. Nhiễu do quy trình thu thập

Nhãn được tạo từ proxy, quy trình nghiệp vụ hoặc dữ liệu đến trễ. Ví dụ “khách hàng rời bỏ” được gán dựa trên việc không đăng nhập 30 ngày, nhưng định nghĩa đó không tương đương với ý định rời bỏ thực tế.

## 5. Kiểm toán nhãn (label audit)

Label audit là quá trình chọn một tập mẫu để kiểm tra lại nhãn theo rubric rõ ràng, có thể dùng chuyên gia hoặc người gán nhãn độc lập.

Một quy trình cơ bản:

1. Chọn mẫu ngẫu nhiên để ước lượng chất lượng nhãn tổng thể.
2. Chọn thêm mẫu có bất đồng cao hoặc mô hình thường dự đoán sai để điều tra trường hợp khó.
3. Ẩn dự đoán mô hình nếu cần tránh thiên kiến xác nhận của người kiểm tra.
4. Dùng ít nhất hai người đánh giá độc lập khi nhãn có tính chủ quan.
5. Phân xử bất đồng theo quy tắc đã định trước.
6. Ghi lại nhãn cũ, nhãn mới, lý do, người duyệt và phiên bản rubric.
7. Cập nhật tập dữ liệu theo quy trình có thể kiểm toán.

Không chỉ audit các mẫu mô hình dự đoán sai. Nếu chỉ chọn những trường hợp đó, ta có thể ước lượng sai tỷ lệ nhãn lỗi trong toàn bộ dữ liệu. Nên tách mẫu audit ngẫu nhiên và mẫu audit có chủ đích.

## 6. Đo mức độ đồng thuận giữa người gán nhãn

Với nhãn phân loại, có thể đo agreement bằng tỷ lệ đồng thuận thô hoặc thống kê có hiệu chỉnh theo đồng thuận ngẫu nhiên.

- **Percent agreement:** tỷ lệ các trường hợp người đánh giá cho cùng nhãn.
- **Cohen's kappa:** thường dùng cho hai người đánh giá trên cùng các mẫu phân loại.
- **Fleiss' kappa:** có thể dùng khi có nhiều người đánh giá.
- **Krippendorff's alpha:** hỗ trợ nhiều dạng thang đo và thiết kế thiếu đánh giá, tùy cách cấu hình.

Không có một ngưỡng agreement phổ quát cho mọi lĩnh vực. Kappa có thể thấp khi prevalence của một lớp rất nhỏ dù percent agreement cao; cần xem confusion giữa annotator, tỷ lệ lớp và loại bất đồng.

Agreement cao cũng không chứng minh nhãn đúng: nhiều người có thể cùng hiểu sai rubric. Cần đối chiếu với chuyên gia, bằng chứng độc lập hoặc kết quả thực tế nếu có.

## 7. Thiếu đặc trưng không giống thiếu giá trị (missing value)

Hai khái niệm cần phân biệt:

- **Missing value:** một cột đã có trong schema nhưng một số dòng bị thiếu giá trị, ví dụ tuổi không được ghi.
- **Thiếu đặc trưng/tín hiệu:** schema hoặc dữ liệu hiện tại không chứa thông tin cần thiết, ví dụ không có lịch sử hành vi trước khi dự đoán.

Imputation có thể xử lý missing value theo một số giả định. Nó không thể tự tạo ra tín hiệu chưa từng được thu thập.

Ví dụ mô hình dự đoán khả năng giao hàng trễ chỉ dùng địa chỉ và khoảng cách, nhưng không có thời tiết, tình trạng giao thông hay tải của kho tại thời điểm tạo dự đoán. Điền giá trị trung bình vào một cột “thời tiết” chưa tồn tại không giải quyết được thiếu đặc trưng.

## 8. Dấu hiệu thiếu đặc trưng

Một số dấu hiệu thường gặp:

- Lỗi tập trung ở các tình huống mà feature hiện tại không mô tả đủ ngữ cảnh.
- Chuyên gia có thể phân biệt trường hợp đúng/sai bằng thông tin mà dataset không lưu.
- Mô hình khác nhau đều thất bại trên cùng nhóm mẫu.
- Thêm dữ liệu cùng loại nhưng không bổ sung tín hiệu không cải thiện nhiều.
- Một nguồn dữ liệu bổ sung có thể cung cấp thông tin trước thời điểm dự đoán.

Ví dụ dự đoán khách hàng rời bỏ chỉ dựa trên thông tin hồ sơ tĩnh. Mô hình có thể thiếu lịch sử giảm tần suất sử dụng, lỗi thanh toán hoặc thay đổi mức độ tương tác.

Tuy nhiên, một nhóm lỗi chung không tự chứng minh thiếu feature. Có thể nhóm đó có nhãn nhiễu, phân phối khác hoặc đơn giản là quá ít mẫu. Cần thử nghiệm xác nhận.

## 9. Kiểm tra feature có sẵn tại đúng thời điểm

Trước khi thêm feature, cần xác định thời điểm dự đoán (prediction time) và thông tin nào đã có tại thời điểm đó.

Ví dụ dự đoán khách hàng có rời bỏ trong 30 ngày tới:

- Số lần đăng nhập trong 7 ngày trước thời điểm dự đoán: có thể hợp lệ.
- Số lần đăng nhập sau thời điểm dự đoán: leakage.
- Trạng thái đóng tài khoản được ghi sau 30 ngày: target leakage.

Một feature có tương quan rất mạnh với target nhưng chỉ xuất hiện sau outcome không phải feature tốt; nó làm validation lạc quan giả tạo và không dùng được khi triển khai.

Mỗi feature mới nên có:

- Định nghĩa và đơn vị.
- Nguồn dữ liệu.
- Timestamp/availability.
- Quy tắc xử lý missing.
- Rủi ro leakage và quyền truy cập.
- Chi phí thu thập, độ trễ và độ ổn định.

## 10. Feature audit và ablation

Feature audit kiểm tra chất lượng, ý nghĩa và khả năng sử dụng của từng nhóm feature. Có thể xem:

- Tỷ lệ missing và cách missing thay đổi theo segment.
- Đơn vị, miền giá trị và ngoại lệ.
- Thời điểm dữ liệu được tạo/cập nhật.
- Tính ổn định qua thời gian và nguồn.
- Feature có bị trùng lặp hoặc là proxy của target không.

Ablation là thử nghiệm bỏ một nhóm feature khỏi pipeline để đo mức đóng góp của nhóm đó. Nếu bỏ một nhóm mà hiệu năng không giảm, nhóm đó có thể không đóng góp thêm trong thiết kế hiện tại. Nhưng điều này không chứng minh feature vô dụng trong mọi mô hình hoặc segment.

Ngược lại, thêm feature mới chỉ có ý nghĩa nếu cải thiện trên validation/test độc lập, không phải chỉ cải thiện train score.

## 11. Giới hạn thuật toán: biểu diễn và inductive bias

Thuật toán có thể không biểu diễn được quy luật dù dữ liệu và nhãn tương đối tốt.

Ví dụ:

- Linear model không mô tả tương tác hoặc ranh giới phi tuyến nếu không tạo feature phù hợp.
- Cây quá nông không mô tả quan hệ cần nhiều phép chia.
- KNN suy giảm trong không gian nhiều chiều khi khoảng cách kém phân biệt.
- Mô hình tuyến tính cho chuỗi thời gian có thể bỏ lỡ mùa vụ và cấu trúc phụ thuộc.
- Mô hình phân loại một nhãn duy nhất có thể không phù hợp khi một mẫu có nhiều nhãn.

Inductive bias là giả định mà thuật toán đưa vào về dạng quy luật có thể học. Một thuật toán có bias không phù hợp với bài toán có thể thất bại ngay cả khi có đủ dữ liệu.

## 12. Phân biệt giới hạn biểu diễn với giới hạn tối ưu hóa

Một mô hình có thể đủ năng lực biểu diễn nhưng quá trình học không tìm được nghiệm tốt.

### Giới hạn biểu diễn (capacity/representation)

- Mô hình quá đơn giản.
- Kiến trúc không phù hợp cấu trúc dữ liệu.
- Feature representation không hỗ trợ ranh giới cần học.

### Giới hạn tối ưu hóa (optimization)

- Learning rate không phù hợp.
- Số vòng huấn luyện chưa đủ hoặc quá nhiều.
- Solver không hội tụ.
- Khởi tạo và stochastic training tạo kết quả không ổn định.
- Regularization hoặc batch size không phù hợp.

Không nên kết luận “thuật toán không đủ mạnh” chỉ vì một lần fit có score thấp. Trước hết kiểm tra convergence, warning, loss curve và độ nhạy với seed/hyperparameter.

## 13. Learning curves giúp phân biệt thiếu dữ liệu và giới hạn mô hình

Learning curve theo số lượng mẫu có thể cung cấp manh mối:

- Train và validation đều kém, gap nhỏ: có thể underfitting, feature chưa đủ thông tin hoặc objective không phù hợp.
- Train tốt, validation kém, gap lớn: có thể overfitting, dữ liệu ít hoặc nhiễu.
- Validation tiếp tục cải thiện khi tăng số mẫu: thêm dữ liệu có thể hữu ích.
- Cả hai đã bão hòa ở mức kém: có thể cần feature tốt hơn, mô hình khác hoặc nhãn đáng tin hơn.

Learning curve không tự phân biệt được nguyên nhân. Nếu dữ liệu bổ sung đến từ nhóm hoặc giai đoạn khác, cải thiện có thể do thay đổi phân phối chứ không chỉ do tăng số lượng.

## 14. Dùng nhiều mô hình làm phép thử chẩn đoán

So sánh các họ mô hình có inductive bias khác nhau trên cùng split và pipeline phù hợp:

- Baseline đơn giản.
- Linear/logistic model.
- Tree-based model.
- Kernel model hoặc nearest neighbors.
- Mô hình có capacity lớn hơn nếu dữ liệu và ngân sách cho phép.

Diễn giải:

- Nếu mọi mô hình đều sai trên cùng mẫu, kiểm tra nhãn, feature và trường hợp không thể dự đoán.
- Nếu mô hình phi tuyến cải thiện rõ so với linear, có thể dữ liệu chứa quan hệ phi tuyến hoặc tương tác.
- Nếu mô hình lớn chỉ cải thiện train score, có thể đang overfit.
- Nếu một mô hình chỉ cải thiện một segment, kiểm tra feature và phân phối của segment đó.

Đây là bằng chứng gợi ý chứ không phải phép chứng minh. Các mô hình có thể cùng chia sẻ một giới hạn do feature hoặc nhãn.

## 15. Error slices: phân tích lỗi theo nhóm

Error slice là tập con được định nghĩa bởi một điều kiện có ý nghĩa, ví dụ:

- Khu vực, loại sản phẩm hoặc nhóm khách hàng.
- Khoảng thời gian hoặc phiên bản nguồn dữ liệu.
- Nhóm giá trị feature.
- Nhóm có/không có một loại thông tin.
- Độ dài văn bản hoặc chất lượng ảnh.

Với mỗi slice, báo:

- Số lượng mẫu.
- Tỷ lệ lớp/target.
- Metric và uncertainty phù hợp.
- Loại lỗi thường gặp.
- So sánh với toàn bộ dữ liệu và các slice khác.

Không kết luận một nhóm có vấn đề chỉ vì metric thấp trên vài mẫu. Cần xem sample size và khoảng bất định; nếu slice được tìm sau khi thử rất nhiều điều kiện, kết quả có thể là phát hiện ngẫu nhiên và cần xác nhận trên dữ liệu khác.

## 16. Quy trình phân tích một nhóm lỗi

Với mỗi slice có lỗi cao:

1. Xác định điều kiện tạo slice và số mẫu.
2. Kiểm tra tỷ lệ nhãn và metric theo lớp.
3. Lấy mẫu các false positive/false negative để kiểm tra thủ công.
4. Kiểm tra nhãn có đúng theo rubric không.
5. Kiểm tra feature có đủ, đúng thời điểm và đáng tin không.
6. So sánh hiệu năng của baseline và các họ mô hình.
7. Thiết kế một can thiệp đơn lẻ để kiểm tra giả thuyết.
8. Đánh giá lại trên validation/test không dùng để thiết kế can thiệp.
9. Ghi kết luận, độ tin cậy và giới hạn.

Một error slice có thể vừa có nhãn nhiễu vừa thiếu feature. Hãy ghi nhận nhiều giả thuyết nếu bằng chứng chưa phân biệt được.

## 17. Ma trận giả thuyết và thử nghiệm

| Giả thuyết | Bằng chứng cần tìm | Thử nghiệm xác nhận | Hành động có thể |
|---|---|---|---|
| Nhãn bị gán sai | Audit độc lập bất đồng với nhãn hiện tại | Review mù theo rubric, adjudication | Sửa nhãn, cải thiện hướng dẫn |
| Nhãn mơ hồ | Agreement thấp ở một loại trường hợp | Phân tích confusion giữa annotator | Làm rõ định nghĩa, thêm nhãn “không chắc chắn” |
| Thiếu feature | Chuyên gia dùng tín hiệu không có trong dữ liệu | Thêm nguồn feature hợp lệ tại prediction time | Thu thập/thiết kế feature |
| Feature kém chất lượng | Missing, sai đơn vị, stale hoặc drift | Kiểm tra lineage và chất lượng theo slice | Sửa pipeline/nguồn dữ liệu |
| Mô hình thiếu capacity | Train và validation cùng kém; mô hình khác biểu diễn tốt hơn | So sánh họ mô hình/feature interactions | Thử kiến trúc hoặc biểu diễn khác |
| Tối ưu hóa chưa tốt | Warning, loss chưa hội tụ, nhạy seed | Kiểm tra convergence và tuning | Điều chỉnh solver, learning rate, budget |
| Metric/objective sai | Metric tốt nhưng chi phí nghiệp vụ cao | Đối chiếu cost matrix và metric thay thế | Đổi objective/threshold |

Không thực hiện nhiều thay đổi cùng lúc nếu muốn biết nguyên nhân cải thiện. Thay đổi đồng thời nhãn, feature, thuật toán và threshold khiến khó xác định yếu tố nào tạo ra kết quả.

## 18. Ưu tiên xử lý theo tác động và chi phí

Một thứ tự thường hữu ích:

1. Sửa lỗi dữ liệu và nhãn đã xác nhận.
2. Bảo đảm split và metric phản ánh đúng mục tiêu.
3. Bổ sung hoặc cải thiện feature có tín hiệu và sẵn có khi dự đoán.
4. Kiểm tra baseline, preprocessing và optimization.
5. Thử mô hình/biểu diễn khác nếu bằng chứng cho thấy giới hạn thuật toán.
6. Đánh giá lại trade-off, chi phí và rủi ro triển khai.

Đây không phải thứ tự cứng. Nếu nhãn có độ tin cậy cao và thử nghiệm chứng minh linear model không đủ biểu diễn, việc thử họ mô hình khác có thể hợp lý sớm hơn. Chọn bước theo bằng chứng và chi phí.

## 19. Ví dụ Python: tạo error slices

Ví dụ classification nhị phân. Giả sử dự đoán đã được tạo trên validation/test giữ nguyên phân phối, và dataframe có các cột segment để phân tích.

~~~python
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

error_data = pd.DataFrame({
    "y_true": y_valid,
    "y_pred": y_pred,
    "region": region_valid,
    "channel": channel_valid,
})

error_data["is_error"] = error_data["y_true"] != error_data["y_pred"]

def summarize_slice(group):
    return pd.Series({
        "n": len(group),
        "error_rate": group["is_error"].mean(),
        "precision": precision_score(
            group["y_true"], group["y_pred"],
            zero_division=0,
        ),
        "recall": recall_score(
            group["y_true"], group["y_pred"],
            zero_division=0,
        ),
        "f1": f1_score(
            group["y_true"], group["y_pred"],
            zero_division=0,
        ),
    })

by_region = error_data.groupby("region").apply(summarize_slice)
by_channel = error_data.groupby("channel").apply(summarize_slice)

print(by_region.sort_values("error_rate", ascending=False))
print(by_channel.sort_values("error_rate", ascending=False))
~~~

Metric trong slice nhỏ có thể rất không ổn định. Nên đặt ngưỡng số mẫu tối thiểu, báo sample size và kiểm tra các trường hợp điển hình trước khi kết luận. Nếu slice không có positive examples hoặc predicted positives, precision/recall cần được diễn giải cùng zero-division rule.

## 20. Ví dụ Python: ưu tiên mẫu để audit nhãn

Ví dụ dưới đây lấy một nhóm mẫu mà nhãn gốc và dự đoán bất đồng để con người xem xét. Đây là danh sách ưu tiên kiểm tra, không phải bằng chứng tự động rằng nhãn gốc sai.

~~~python
import pandas as pd

audit_candidates = pd.DataFrame({
    "record_id": record_ids,
    "y_observed": y_valid,
    "y_predicted": y_pred,
    "confidence": prediction_confidence,
})

audit_candidates["disagreement"] = (
    audit_candidates["y_observed"]
    != audit_candidates["y_predicted"]
)

review_queue = (
    audit_candidates[audit_candidates["disagreement"]]
    .sort_values("confidence", ascending=False)
    .head(100)
)

# Gửi reviewer danh sách ID; không để lộ nhãn/prediction/confidence.
review_queue[["record_id"]].to_csv(
    "label_audit_candidates.csv",
    index=False,
)
~~~

Nên bổ sung mẫu ngẫu nhiên từ toàn bộ validation vào audit để ước lượng chất lượng nhãn tổng thể. Người đánh giá chỉ nhận record ID cùng nội dung gốc cần xem và rubric; không để lộ nhãn hiện tại, dự đoán hoặc confidence để giảm thiên kiến xác nhận. Giữ bảng liên kết prediction/confidence riêng cho người phân tích, rồi ghi kết quả adjudication sau khi reviewer hoàn tất.

## 21. Ví dụ Python: kiểm tra giá trị của một nhóm feature

Ví dụ giả định X_train là pandas DataFrame có các cột đã nêu. Dùng cross-validation trên train để so sánh pipeline đầy đủ với pipeline bỏ một nhóm feature. Mọi preprocessing phải nằm trong pipeline; danh sách cột phải được xác định từ schema/giả thuyết trước khi xem kết quả validation cuối.

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = ["age", "usage_7d", "failed_payments_30d"]
categorical_features = ["region", "plan_type"]

def make_pipeline(numeric_cols, categorical_cols):
    preprocess = ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric_cols),
        ("cat", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical_cols),
    ])
    return Pipeline([
        ("preprocess", preprocess),
        ("model", LogisticRegression(max_iter=2000)),
    ])

full_model = make_pipeline(
    numeric_features,
    categorical_features,
)
without_usage = make_pipeline(
    ["age", "failed_payments_30d"],
    categorical_features,
)

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
for name, estimator in {
    "full": full_model,
    "without_usage": without_usage,
}.items():
    scores = cross_validate(
        estimator,
        X_train,
        y_train,
        cv=cv,
        scoring="f1_macro",
        n_jobs=-1,
    )
    print(name, scores["test_score"].mean(), scores["test_score"].std())
~~~

Nếu bỏ nhóm feature mà score hầu như không đổi, nhóm đó có thể không đóng góp thêm trong pipeline hiện tại. Nếu score giảm, nhóm feature có thể chứa tín hiệu hữu ích. Cần kiểm tra độ ổn định qua fold, segment và test độc lập; ablation không chứng minh quan hệ nhân quả.

## 22. Những lỗi thường gặp khi phân tích sai số

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Xem mọi dự đoán sai là nhãn sai | Sửa nhãn đúng thành nhãn sai | Audit theo rubric độc lập |
| Chỉ audit mẫu mô hình dự đoán sai | Ước lượng sai tỷ lệ noise tổng thể | Kết hợp mẫu ngẫu nhiên và mẫu có chủ đích |
| Nhầm missing value với thiếu feature | Dùng imputation cho tín hiệu chưa được thu thập | Audit schema và nguồn dữ liệu |
| Thêm feature sau prediction time | Data leakage | Kiểm tra timestamp/availability |
| Đổi thuật toán trước khi kiểm tra nhãn | Tốn compute, không sửa nguyên nhân | Xác minh nhãn và dữ liệu trước |
| Kết luận từ một error slice nhỏ | False discovery | Báo sample size và xác nhận lại |
| Thay nhiều thành phần cùng lúc | Không biết can thiệp nào có tác dụng | Thử nghiệm có kiểm soát |
| Chỉ xem metric tổng | Che giấu nhóm thất bại | Error slices và per-group metrics |
| Coi agreement cao là nhãn đúng | Bỏ qua sai lệch chung của annotator | Đối chiếu rubric/chuyên gia |
| Chỉ tăng model capacity | Có thể overfit hoặc tăng chi phí | Kiểm tra learning curve và feature signal |
| Bỏ qua optimization warning | Gán lỗi hội tụ cho thuật toán | Kiểm tra convergence, seed và loss curve |
| Chọn feature theo test errors | Overfit test | Phân tích/tuning trên train-validation, test cuối giữ riêng |

## 23. Quy trình phân tích sai số

1. Khóa metric, split và baseline trước khi xem kết quả.
2. Tạo dự đoán out-of-sample trên validation/test phù hợp.
3. Lập confusion matrix hoặc residual summary.
4. Tạo error slices theo nhóm, thời gian, feature và nguồn dữ liệu.
5. Kiểm tra sample size và uncertainty của từng slice.
6. Audit nhãn cho mẫu ngẫu nhiên và mẫu lỗi điển hình.
7. Kiểm tra feature availability, chất lượng và khả năng biểu diễn.
8. So sánh baseline và họ mô hình khác trên cùng split.
9. Dùng learning curves/ablation để kiểm tra giả thuyết.
10. Thay đổi từng yếu tố và đo tác động trên validation.
11. Xác nhận lựa chọn cuối trên test độc lập.
12. Ghi nguyên nhân, bằng chứng, can thiệp, kết quả và giới hạn.

## 24. Bài tập thực hành

### Bài tập 1 — Phân loại nguồn lỗi

Một mô hình phân loại ảnh sản phẩm có 200 false negative. Khi xem xét:

- 40 ảnh có nhãn lỗi nhưng chuyên gia xác nhận sản phẩm bình thường.
- 70 ảnh chụp không thấy vị trí hư hỏng.
- 50 ảnh có vết hỏng nhỏ nhưng mô hình linear trên feature thủ công không nhận ra.
- 40 ảnh còn lại chưa rõ nguyên nhân.

1. Phân loại ba nhóm đầu theo nguồn lỗi chính.
2. Đề xuất hành động cho từng nhóm.
3. Vì sao 40 ảnh cuối chưa nên gán nguyên nhân?

### Bài tập 2 — Thiết kế label audit

Một tập dữ liệu có 20.000 nhãn do 6 người gán. Nhóm nghi ngờ một số người dùng rubric khác nhau.

1. Thiết kế cách lấy mẫu audit.
2. Đề xuất cách đo agreement.
3. Cần lưu những trường thông tin nào sau adjudication?

### Bài tập 3 — Thiếu feature hay missing value?

Mô hình dự đoán giao hàng trễ có cột thời tiết nhưng 15% dòng bị thiếu. Ngoài ra, dataset không có tải kho tại thời điểm tạo đơn.

1. Phân biệt hai vấn đề.
2. Imputation có thể giải quyết phần nào?
3. Thiết kế thử nghiệm để xác định tải kho có cải thiện dự đoán không.

### Bài tập 4 — Giới hạn biểu diễn hay tối ưu hóa?

Một mạng nơ-ron có train loss vẫn giảm ở epoch cuối, validation loss gần như không đổi. Một linear model có cả train và validation loss cao.

1. Có thể rút ra điều gì và điều gì chưa thể kết luận?
2. Cần kiểm tra learning rate, convergence và capacity ra sao?
3. Đề xuất một thử nghiệm để so sánh.

### Bài tập 5 — Phân tích error slice

Metric tổng macro-F1 là 0,84. Một vùng địa lý có macro-F1 0,61 trên 18 mẫu; vùng khác có macro-F1 0,83 trên 2.000 mẫu.

1. Vì sao chưa thể kết luận vùng thứ nhất có chất lượng kém ổn định?
2. Cần bổ sung bằng chứng gì?
3. Có thể lấy thêm dữ liệu theo cách nào?

### Bài tập 6 — Kiểm tra giá trị feature mới

Một feature mới là số lần liên hệ hỗ trợ trong 7 ngày trước khi dự đoán. Feature làm validation F1 tăng 0,03 nhưng được tạo từ bảng sự kiện cập nhật trễ 2 ngày.

1. Vì sao cần kiểm tra availability?
2. Nếu một số sự kiện chỉ đến sau prediction time, rủi ro gì xuất hiện?
3. Thiết kế lại feature và đánh giá thế nào?

## 25. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

40 trường hợp đầu là lỗi nhãn có bằng chứng từ chuyên gia; cần adjudication và sửa nhãn theo quy trình. 70 ảnh thiếu góc quan sát là thiếu thông tin đầu vào; cần cải thiện quy trình chụp hoặc bổ sung góc ảnh. 50 ảnh có tín hiệu nhỏ mà linear model không nhận ra gợi ý giới hạn biểu diễn hoặc feature thủ công chưa phù hợp; thử feature/representation và họ mô hình khác. 40 ảnh chưa rõ phải tiếp tục kiểm tra, không gán nguyên nhân khi chưa có bằng chứng.

### Đáp án Bài tập 2

Lấy mẫu ngẫu nhiên phân tầng theo người gán nhãn, lớp và thời gian để ước lượng chất lượng tổng thể; lấy thêm mẫu có chủ đích ở vùng bất đồng để điều tra. Dùng percent agreement và kappa/alpha phù hợp số annotator, đồng thời xem confusion giữa người gán nhãn. Lưu record ID, nhãn cũ, từng nhãn độc lập, rubric version, người phân xử, nhãn cuối, lý do và thời điểm.

### Đáp án Bài tập 3

Thời tiết bị thiếu là missing value trong một feature đã có; tải kho là feature chưa được thu thập. Imputation có thể xử lý thời tiết theo cơ chế missing phù hợp nhưng không tạo tải kho. Xây dựng feature tải kho chỉ từ sự kiện có trước prediction time, đưa vào pipeline và so sánh ablation trên cùng CV/split, sau đó xác nhận test độc lập.

### Đáp án Bài tập 4

Train loss còn giảm trong khi validation không cải thiện có thể là overfitting đang tăng, nhưng cần xem đường cong đầy đủ và metric mục tiêu. Linear model có cả hai loss cao có thể underfit hoặc feature chưa đủ. Kiểm tra warning/convergence, learning rate, seed, regularization và dữ liệu. Thử một kiến trúc có capacity vừa phải trên cùng split, so train/validation curve và giữ preprocessing như nhau.

### Đáp án Bài tập 5

18 mẫu là ít nên macro-F1 có độ bất định lớn; một vài dự đoán thay đổi có thể làm metric biến động mạnh. Cần xem confusion matrix, số mẫu từng lớp, khoảng bất định và lỗi cụ thể; thu thập thêm mẫu đại diện theo thời gian/nhóm, sau đó xác nhận trên một tập mới. Không kết luận dựa trên 0,61 đơn lẻ.

### Đáp án Bài tập 6

Bảng sự kiện cập nhật trễ 2 ngày có thể chứa thông tin chưa có khi dự đoán, làm validation tăng giả tạo. Xây dựng feature snapshot as-of prediction time, chỉ dùng sự kiện có timestamp đến trước cutoff và kiểm tra độ trễ ingestion. Chạy lại split theo thời gian, so sánh có/không có feature trên cùng pipeline và test tương lai.

## 26. Checklist trước khi đề xuất biện pháp sửa lỗi

- [ ] Đã xác định metric, baseline và split phù hợp.
- [ ] Đã tạo dự đoán out-of-sample để phân tích.
- [ ] Đã chia lỗi thành các slice có ý nghĩa và ghi sample size.
- [ ] Đã phân biệt nhãn sai, nhãn mơ hồ và trường hợp khó.
- [ ] Đã audit cả mẫu ngẫu nhiên lẫn mẫu được chọn có chủ đích.
- [ ] Đã kiểm tra agreement và phiên bản rubric khi có nhiều annotator.
- [ ] Đã phân biệt missing value với thiếu tín hiệu/feature.
- [ ] Đã kiểm tra feature có sẵn tại prediction time và không leakage.
- [ ] Đã kiểm tra chất lượng, lineage và drift của feature.
- [ ] Đã dùng ablation hoặc dữ liệu bổ sung để kiểm tra feature hypothesis.
- [ ] Đã kiểm tra learning curve, convergence và capacity.
- [ ] Đã so sánh họ mô hình trên cùng split.
- [ ] Đã kiểm tra sample size và độ bất định của error slices.
- [ ] Đã thay đổi từng yếu tố khi cần xác định nguyên nhân.
- [ ] Đã xác nhận cải thiện trên validation/test độc lập phù hợp.
- [ ] Đã ghi lại giả thuyết, bằng chứng, can thiệp và giới hạn.

**Nhiễu nhãn, thiếu đặc trưng và giới hạn thuật toán có thể tạo ra cùng một biểu hiện là dự đoán sai, nhưng cần những cách xử lý khác nhau.** Hãy bắt đầu từ các lỗi out-of-sample, kiểm tra theo slice, xác minh nhãn, rà soát feature tại đúng thời điểm và thử nghiệm các mô hình có inductive bias khác nhau. Chỉ kết luận nguyên nhân khi có bằng chứng và một can thiệp được đánh giá độc lập cho thấy cải thiện; nếu chưa phân biệt được, hãy ghi nhận sự không chắc chắn thay vì đoán.
