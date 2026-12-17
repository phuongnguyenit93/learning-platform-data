# Group cross-validation khi nhiều mẫu thuộc cùng một thực thể

Trong nhiều bộ dữ liệu, mỗi dòng không đại diện cho một đối tượng độc lập. Một bệnh nhân có thể có nhiều lần khám; một khách hàng có nhiều giao dịch; một thiết bị tạo ra hàng nghìn phép đo; một người dùng có nhiều phiên truy cập hoặc một sản phẩm có nhiều ảnh. Nếu chia ngẫu nhiên theo dòng, các mẫu của cùng một thực thể có thể xuất hiện đồng thời trong tập huấn luyện và tập kiểm tra. Mô hình khi đó có thể nhận ra đặc điểm riêng của thực thể đã gặp thay vì học quy luật có thể áp dụng cho thực thể mới.

**Group cross-validation** giải quyết vấn đề này bằng cách chia dữ liệu theo nhóm thực thể. Mọi mẫu thuộc cùng một nhóm được giữ trong cùng một fold; một nhóm không xuất hiện đồng thời ở train và validation của cùng lượt chia. Cách chia này giúp ước lượng khả năng tổng quát hóa sang những thực thể chưa từng xuất hiện trong quá trình huấn luyện.

Bài học thuộc chương **Kiểm định và chia tập** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Vì vậy, chọn đúng đơn vị nhóm và chiến lược chia tập là điều kiện để kết quả đánh giá phản ánh đúng môi trường triển khai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao chia ngẫu nhiên theo dòng gây leakage khi nhiều mẫu thuộc cùng thực thể.
2. Phân biệt đơn vị quan sát, đơn vị nhóm và đơn vị cần tổng quát hóa.
3. Chọn group identifier phù hợp với câu hỏi triển khai.
4. Sử dụng GroupKFold, StratifiedGroupKFold, GroupShuffleSplit và LeaveOneGroupOut.
5. Kiểm tra điều kiện không giao nhau giữa group ở train và validation.
6. Hiểu giới hạn khi kích thước nhóm và tỷ lệ lớp mất cân bằng.
7. Phân biệt metric theo mẫu với metric theo thực thể.
8. Kết hợp ràng buộc nhóm với thứ tự thời gian khi dự đoán dữ liệu tương lai.
9. Đặt preprocessing và feature engineering bên trong pipeline để tránh leakage.
10. Dùng cross-validation có nhóm trong scikit-learn và diễn giải kết quả đúng cách.

## 2. Đơn vị quan sát và đơn vị tổng quát hóa

Trước khi chọn thuật toán chia tập, cần xác định ba khái niệm:

- **Đơn vị quan sát (observation):** một hàng dữ liệu mà mô hình nhận làm đầu vào, chẳng hạn một giao dịch hoặc một lần đo.
- **Đơn vị nhóm (group/entity):** thực thể tạo ra nhiều quan sát, chẳng hạn khách hàng, bệnh nhân, thiết bị hoặc tài khoản.
- **Đơn vị tổng quát hóa (deployment unit):** đối tượng mà hệ thống cần dự đoán khi triển khai, chẳng hạn khách hàng mới, lần khám tiếp theo của bệnh nhân cũ hoặc thiết bị chưa từng thấy.

Ví dụ, bảng dữ liệu có 100.000 giao dịch từ 8.000 khách hàng. Observation là giao dịch; group là khách hàng. Nếu sản phẩm cần phát hiện gian lận cho khách hàng mới, khách hàng là đơn vị cần giữ tách biệt giữa train và validation.

Nếu mục tiêu là dự đoán giao dịch tiếp theo của chính khách hàng đã có lịch sử, một phép chia theo khách hàng có thể quá khắt khe và không phản ánh triển khai. Khi đó, cần chia theo thời gian trong từng khách hàng hoặc mô phỏng đúng cách hệ thống sẽ nhìn thấy lịch sử.

## 3. Vì sao random split theo dòng có thể sai?

Giả sử một bệnh nhân có 12 ảnh y khoa. Nếu 9 ảnh được đưa vào train và 3 ảnh vào test, mô hình có thể học đặc điểm riêng của bệnh nhân từ 9 ảnh đầu rồi nhận ra 3 ảnh còn lại. Điểm test cao khi đó không nhất thiết phản ánh khả năng dự đoán cho bệnh nhân mới.

Các nguồn phụ thuộc thường gặp:

- Nhiều bản ghi từ cùng khách hàng, bệnh nhân, người dùng hoặc tài khoản.
- Nhiều ảnh, đoạn âm thanh hoặc video từ cùng người hoặc cùng phiên ghi nhận.
- Các phép đo lặp từ cùng thiết bị, lô sản xuất hoặc địa điểm.
- Các hàng dữ liệu được tạo từ cùng một sự kiện gốc.
- Bản sao, phiên bản chỉnh sửa hoặc cửa sổ thời gian chồng lấp của cùng một mẫu.

Random row split không luôn sai. Nó có thể phù hợp nếu mục tiêu là dự đoán mẫu mới từ cùng quần thể thực thể đã biết và các quan sát thực sự độc lập theo thiết kế. Nhưng khi các mẫu trong cùng nhóm có tương quan hoặc chia sẻ dấu hiệu nhận dạng, cần kiểm tra group split.

## 4. Group leakage là gì?

**Group leakage** xảy ra khi thông tin liên quan đến cùng một thực thể hoặc nguồn tạo dữ liệu rò rỉ từ train sang validation/test. Leakage có thể trực tiếp, như cùng một ảnh gốc bị crop thành nhiều phiên bản; hoặc gián tiếp, như các mẫu cùng bệnh nhân có đặc điểm sinh học rất riêng.

Ví dụ:

| Dữ liệu | Nhóm cần giữ cùng fold | Rủi ro nếu chia theo dòng |
| --- | --- | --- |
| Ảnh y khoa | Bệnh nhân | Mô hình nhận ra bệnh nhân thay vì bệnh |
| Giao dịch | Khách hàng hoặc tài khoản | Học dấu vết hành vi riêng |
| Âm thanh | Người nói hoặc phiên ghi âm | Nhận dạng giọng nói thay vì nội dung cần phân loại |
| Dữ liệu cảm biến | Thiết bị hoặc đợt đo | Học đặc tính riêng của cảm biến |
| Đánh giá sản phẩm | Người dùng hoặc sản phẩm | Ghi nhớ phong cách người dùng/sản phẩm |

Group split xử lý một dạng leakage do nhóm. Nó không tự ngăn mọi leakage: feature tương lai, nhãn được suy ra từ dữ liệu sau thời điểm dự đoán, preprocessing fit trên toàn bộ dữ liệu hoặc duplicate giữa các nhóm vẫn cần được kiểm soát riêng.

## 5. Xác định group identifier đúng

Group identifier phải đại diện cho đơn vị mà ta muốn giữ độc lập. Không nên chọn một cột chỉ vì nó có sẵn.

Hãy tự hỏi:

1. Khi triển khai, mô hình sẽ gặp thực thể mới hay thực thể đã biết?
2. Những mẫu nào chia sẻ thông tin có thể giúp mô hình ghi nhớ?
3. Có nhiều ID cấp thấp cùng thuộc một thực thể cấp cao hơn không?
4. Một thực thể có thể xuất hiện dưới nhiều ID do thay đổi hệ thống hoặc nguồn dữ liệu không?
5. ID có được tạo từ thông tin tương lai hoặc sau khi target xảy ra không?

Ví dụ, nếu một người dùng có nhiều tài khoản, nhóm theo account_id có thể chưa đủ để ngăn leakage ở cấp người dùng. Nếu một bệnh nhân được ghi nhận tại nhiều cơ sở, group theo visit_id hoặc hospital_id có thể không giữ được toàn bộ dữ liệu của bệnh nhân. Cần chọn khóa có ý nghĩa theo rủi ro leakage và mục tiêu triển khai.

Không dùng target làm group ID. Không dùng một mã được sinh từ nhãn hoặc từ quá trình hậu xử lý nếu mã đó làm lộ thông tin mục tiêu.

## 6. Cấu trúc dữ liệu cho group cross-validation

Giả sử:

- \(X\in\mathbb{R}^{N\times d}\): ma trận đặc trưng của N quan sát và d feature.
- \(y\): nhãn hoặc giá trị mục tiêu của từng quan sát.
- \(g\): vector group identifier có N phần tử.

Phần tử thứ i của g cho biết quan sát thứ i thuộc thực thể nào. Khi gọi splitter, phải truyền X, y và groups cùng thứ tự hàng.

Ví dụ:

| row_id | customer_id (group) | feature_1 | label |
| --- | --- | ---: | --- |
| 0 | C01 | 1.2 | 0 |
| 1 | C01 | 1.8 | 0 |
| 2 | C02 | 0.4 | 1 |
| 3 | C03 | 2.1 | 0 |
| 4 | C03 | 1.9 | 0 |
| 5 | C04 | 0.2 | 1 |

Hai dòng C01 phải luôn ở cùng một fold; hai dòng C03 cũng vậy. Các nhóm khác có thể được phân bổ vào những fold khác nhau.

Group ID chỉ dùng cho chia tập, trừ khi ID đó là một feature có ý nghĩa và hợp lệ ở thời điểm dự đoán. Thông thường, không đưa raw identifier vào mô hình vì nó có thể khiến mô hình ghi nhớ thực thể.

## 7. Nguyên tắc của group-aware split

Với mỗi fold:

- Tập group của train và validation không được giao nhau.
- Tất cả mẫu của một group phải đi cùng nhau.
- Mỗi quan sát phải được phân bổ đúng theo quy tắc splitter.
- Phân phối lớp và số lượng mẫu cần được kiểm tra sau khi chia.
- Không được chỉnh tay fold dựa trên kết quả test cuối cùng.

Điều kiện cốt lõi:

\[
G_{\text{train}}\cap G_{\text{valid}}=\varnothing.
\]

Trong đó \(G_{\text{train}}\) và \(G_{\text{valid}}\) là tập group identifier của hai partition. Đây là điều kiện kiểm tra đơn giản nhưng quan trọng nhất.

## 8. GroupKFold

**GroupKFold** chia dữ liệu thành K fold sao cho một group chỉ xuất hiện trong tập validation của một fold và không bao giờ nằm đồng thời ở train và validation trong cùng fold.

Đặc điểm:

- Các group được giữ nguyên, không bị chia nhỏ.
- Mỗi group được dùng làm validation đúng một lần trong toàn bộ K fold.
- Mỗi fold dùng các group còn lại để huấn luyện.
- Số mẫu giữa các fold có thể không bằng nhau vì group không thể bị chia cắt.

GroupKFold phù hợp khi:

- Cần đánh giá trên các thực thể chưa thấy.
- Có đủ số group để tạo nhiều fold.
- Không nhất thiết phải cân bằng tỷ lệ lớp bằng stratification.

GroupKFold thường cố gắng cân bằng số lượng mẫu giữa các fold trong giới hạn không tách group. Tuy nhiên, nếu kích thước group chênh lệch lớn, các fold vẫn có thể rất khác nhau.

## 9. StratifiedGroupKFold

**StratifiedGroupKFold** kết hợp hai yêu cầu:

1. Không chia một group qua nhiều fold.
2. Cố gắng giữ tỷ lệ lớp giữa các fold gần với tỷ lệ của toàn bộ dữ liệu.

Đây là lựa chọn hữu ích cho phân loại khi nhãn mất cân bằng và mỗi group có thể chứa các nhãn khác nhau. Tuy nhiên, stratification chỉ là mục tiêu gần đúng vì các group phải được giữ nguyên.

Giới hạn:

- Không đảm bảo mọi fold có đúng cùng tỷ lệ lớp.
- Một số group lớn có thể khiến phân phối lớp giữa fold lệch đáng kể.
- Nếu positive chỉ xuất hiện ở rất ít group, không thể tạo nhiều fold validation đều có positive.
- Splitter này hỗ trợ bài toán phân loại nhị phân hoặc đa lớp theo API của scikit-learn; không mặc định giải quyết mọi cấu trúc multi-label.

StratifiedGroupKFold được bổ sung trong scikit-learn 1.1. Nếu môi trường dùng phiên bản cũ hơn, cần nâng cấp hoặc chọn phương án group-aware khác; không thay bằng StratifiedKFold thông thường vì nó không giữ group độc lập.

Nếu số group chứa positive nhỏ hơn số fold mong muốn, hãy giảm số fold, bổ sung dữ liệu hoặc thiết kế chiến lược đánh giá khác. Không nên tạo ra các fold không có positive rồi diễn giải ROC-AUC hoặc recall như thể chúng đều có ý nghĩa.

## 10. GroupShuffleSplit

**GroupShuffleSplit** tạo nhiều lần chia ngẫu nhiên theo group. Mỗi lần, một tập group được giữ lại làm test/validation và phần còn lại dùng train.

Điểm cần nhớ:

- Tham số test_size và train_size được tính theo số group, không phải số dòng.
- Một group có thể xuất hiện trong tập test của nhiều lần split khác nhau.
- Không bảo đảm mỗi group được test đúng một lần.
- Kích thước theo số dòng có thể chênh lệch mạnh nếu group không đều.

GroupShuffleSplit phù hợp khi muốn lặp lại nhiều phép holdout độc lập hoặc cần chọn tỷ lệ group giữ lại. Nó không thay thế GroupKFold nếu yêu cầu mỗi group được đánh giá đúng một lần trong K fold.

## 11. LeaveOneGroupOut

**LeaveOneGroupOut** giữ lại một group làm validation trong mỗi lượt, còn mọi group khác làm train.

Nếu có M group, phương pháp tạo M lượt chia. Nó hữu ích khi:

- Số group không quá lớn.
- Muốn xem hiệu năng trên từng thực thể hoặc từng site riêng.
- Mục tiêu triển khai là tổng quát hóa sang một group mới.

Hạn chế:

- Chi phí huấn luyện tăng theo số group.
- Một group có thể rất nhỏ hoặc có phân phối lớp đặc biệt.
- Kết quả có thể biến động mạnh giữa các group.

Ví dụ, đánh giá mô hình y khoa trên từng bệnh viện bằng LeaveOneGroupOut có thể cho biết khả năng chuyển miền giữa các bệnh viện. Nhưng nếu một bệnh viện chỉ có một lớp, một số metric không thể tính hoặc không ổn định.

## 12. So sánh các splitter

| Splitter | Giữ group độc lập | Stratify nhãn | Mỗi group test đúng một lần | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| GroupKFold | Có | Không | Có | Group split chuẩn |
| StratifiedGroupKFold | Có | Cố gắng | Có | Phân loại, cần cân bằng lớp |
| GroupShuffleSplit | Có | Không | Không | Nhiều lần holdout ngẫu nhiên |
| LeaveOneGroupOut | Có | Không | Có, mỗi lượt giữ một group | Đánh giá theo từng group |

Không có splitter nào tốt nhất cho mọi dữ liệu. Hãy chọn theo đơn vị tổng quát hóa, số group, phân phối nhãn, kích thước group và yêu cầu thời gian.

## 13. Đếm group và kiểm tra khả năng chia

Trước khi chọn K, cần thống kê:

- Tổng số dòng.
- Tổng số group duy nhất.
- Số dòng trong mỗi group.
- Min, median, max và phân vị kích thước group.
- Số group có positive và negative.
- Phân phối lớp trong từng group.

Nếu chỉ có 4 group, không thể dùng GroupKFold với 5 fold. Nếu có 30 group nhưng positive chỉ xuất hiện ở 2 group, StratifiedGroupKFold với 5 fold khó tạo validation có positive ở tất cả fold.

Nên kiểm tra cả số lượng group và số lượng mẫu. Một tập có 100.000 dòng nhưng chỉ 12 khách hàng độc lập không cung cấp 100.000 đơn vị bằng chứng độc lập về khả năng tổng quát hóa sang khách hàng mới.

## 14. Kích thước group không đồng đều

Group size imbalance có thể làm kết quả đánh giá khó diễn giải. Ví dụ, một khách hàng có 10.000 giao dịch trong khi nhiều khách hàng khác chỉ có 2–3 giao dịch.

Hệ quả:

- Fold chứa một group rất lớn có thể chiếm phần lớn số mẫu validation.
- Metric theo dòng bị chi phối bởi các group có nhiều quan sát.
- Các fold có độ khó và tỷ lệ lớp khác nhau.
- Một vài group có thể quyết định phần lớn độ lệch chuẩn giữa fold.

Các cách xử lý:

- Báo số group và số dòng của từng fold.
- Báo phân phối kích thước group.
- Dùng metric theo group nếu mục tiêu là hiệu năng trên thực thể trung bình.
- Cân nhắc GroupShuffleSplit hoặc chiến lược phân tầng theo group nếu cần kiểm soát tỷ lệ nhóm.
- Không tách group lớn ra chỉ để làm fold cân bằng hơn nếu điều đó tạo leakage.

## 15. Metric theo mẫu và metric theo thực thể

Khi một thực thể có nhiều mẫu, cần xác định cách tính metric phù hợp.

**Metric theo mẫu (row-level)** xem mỗi quan sát là một đơn vị đánh giá. Ví dụ, mỗi giao dịch có một nhãn và một dự đoán. Nếu mục tiêu là phân loại giao dịch, row-level metric có thể đúng.

**Metric theo thực thể (group-level)** tổng hợp dự đoán của nhiều mẫu trong cùng group rồi đánh giá một lần cho mỗi thực thể. Ví dụ, hệ thống cần xếp hạng khách hàng theo nguy cơ gian lận trong tháng.

Các cách tổng hợp có thể gồm:

- Mean probability: trung bình xác suất của các mẫu trong group.
- Max probability: lấy xác suất lớn nhất nếu một sự kiện nguy hiểm đủ để cảnh báo.
- Last observation: dùng dự đoán mới nhất nếu quyết định dựa trên trạng thái hiện tại.
- Voting hoặc rule nghiệp vụ: tổng hợp dự đoán theo chính sách đã xác định trước.

Không chọn phép tổng hợp sau khi xem test để tối đa hóa metric. Phải xác định từ yêu cầu sản phẩm và điều chỉnh bằng validation.

Ví dụ, nếu nhãn ở cấp khách hàng có nghĩa là khách hàng có ít nhất một giao dịch gian lận trong kỳ, có thể tổng hợp nhãn bằng max và điểm bằng max hoặc một quy tắc đã được nghiệp vụ xác nhận. Nếu nhãn được định nghĩa theo một giao dịch cụ thể, không được tự ý gộp thành nhãn khách hàng.

~~~python
import pandas as pd
from sklearn.metrics import roc_auc_score

# Các mảng này là dự đoán out-of-fold của từng dòng validation.
row_results = pd.DataFrame({
    "group_id": groups_valid,
    "y_true": y_valid,
    "probability": probabilities_valid,
})

# Chỉ đúng khi target cấp group được định nghĩa là "có ít nhất một positive".
group_results = row_results.groupby("group_id", as_index=False).agg(
    y_true=("y_true", "max"),
    probability=("probability", "max"),
)
group_auc = roc_auc_score(
    group_results["y_true"],
    group_results["probability"],
)
~~~

Trong ví dụ này, max aggregation là một định nghĩa nghiệp vụ cụ thể chứ không phải lựa chọn mặc định. Nếu một group chỉ có một lớp hoặc số group quá ít, ROC-AUC có thể không xác định hoặc có độ bất định lớn.

## 16. Tổng hợp kết quả qua các fold

Có hai cách báo cáo thường gặp:

1. **Mean/std của metric từng fold:** mỗi fold có trọng số ngang nhau; hữu ích khi quan tâm hiệu năng trung bình giữa các fold.
2. **Metric trên out-of-fold predictions:** ghép dự đoán validation của mọi fold rồi tính metric trên toàn bộ quan sát; mỗi quan sát được dự đoán bởi mô hình không huấn luyện trên group của nó.

Hai kết quả có thể khác nhau khi fold có kích thước không đều. Nên báo cả hai khi cần, cùng số group và số dòng từng fold.

Nếu mục tiêu là hiệu năng trung bình trên một thực thể được chọn ngẫu nhiên, cân nhắc tính metric theo group hoặc bootstrap ở cấp group. Bootstrap từng dòng có thể đánh giá thấp độ bất định vì các dòng cùng group không độc lập.

## 17. Kết hợp group split với thời gian

GroupKFold không tự bảo đảm train chỉ chứa dữ liệu quá khứ và validation chỉ chứa dữ liệu tương lai. Nó chỉ bảo đảm nhóm không bị chia giữa hai phần trong một fold.

Có hai câu hỏi khác nhau:

- **Generalize to unseen entities:** dự đoán cho thực thể chưa từng xuất hiện. Group split là trọng tâm.
- **Predict future observations:** dự đoán tương lai từ dữ liệu quá khứ, có thể cho thực thể đã biết. Temporal split là trọng tâm.

Nếu cần cả hai, phải thiết kế split đồng thời giữ group và thời gian. Ví dụ, chọn các group chưa thấy trong một khoảng thời gian tương lai làm validation; hoặc đánh giá theo từng mốc thời gian và loại khỏi train những group thuộc validation theo quy tắc triển khai.

Không dùng GroupKFold rồi tuyên bố đã đánh giá dự báo tương lai. Cần kiểm tra event time, label time và thời điểm feature thực sự có sẵn.

## 18. Group theo nhiều cấp và dữ liệu lồng nhau

Một bộ dữ liệu có thể có cấu trúc phân cấp:

- Nhiều lần khám thuộc một bệnh nhân.
- Nhiều bệnh nhân thuộc một bệnh viện.
- Nhiều thiết bị thuộc một nhà máy.
- Nhiều phiên thuộc một người dùng.

Chọn group cấp nào tùy câu hỏi:

| Mục tiêu triển khai | Group nên cân nhắc |
| --- | --- |
| Bệnh nhân mới tại các bệnh viện đã biết | patient_id |
| Bệnh viện hoàn toàn mới | hospital_id |
| Nhà máy mới | factory_id |
| Người dùng mới, có nhiều tài khoản | person_id nếu có liên kết đáng tin |

Nếu group lồng nhau, giữ theo cấp cao hơn thường cũng giữ được cấp thấp hơn. Nhưng điều này làm số group độc lập ít đi và bài toán đánh giá khó hơn. Cần nêu rõ phạm vi tổng quát hóa mà kết quả đang đại diện.

## 19. Preprocessing và feature engineering không được rò rỉ

Mọi bước học tham số từ dữ liệu phải được fit chỉ trên train fold:

- Imputation.
- Standardization hoặc normalization.
- Feature selection.
- PCA hoặc dimensionality reduction.
- Target encoding.
- Vocabulary learning.
- Resampling hoặc oversampling.

Dùng Pipeline giúp mỗi fold fit các bước này trên train rồi transform validation. Nếu chuẩn hóa toàn bộ X trước khi chia fold, thống kê validation đã đi vào preprocessing của train.

Đặc biệt cẩn thận với feature tổng hợp theo group. Nếu tính trung bình lịch sử của một khách hàng bằng cả các dòng nằm trong validation hoặc tương lai, feature có thể chứa thông tin không có ở thời điểm dự đoán. Phải tạo feature theo as-of time và chỉ dùng dữ liệu quá khứ phù hợp.

## 20. Hyperparameter tuning và nested group cross-validation

Nếu dùng cross-validation để chọn hyperparameter rồi báo cáo chính metric tốt nhất trên cùng các fold, kết quả có thể lạc quan do quá trình lựa chọn đã thích nghi với validation.

Nested cross-validation tách hai vai trò:

- **Outer CV:** ước lượng hiệu năng tổng quát hóa.
- **Inner CV:** chọn hyperparameter bên trong phần outer train.

Cả inner và outer split đều phải tôn trọng group nếu mục tiêu là tổng quát hóa sang group mới. Khi gọi GridSearchCV với GroupKFold, truyền groups của phần train vào phương thức fit để splitter bên trong nhận đúng group identifier.

Nested CV tốn chi phí tính toán hơn. Với dữ liệu lớn, có thể dùng một group-aware validation set để chọn cấu hình và giữ một group-aware test set độc lập để đánh giá cuối.

## 21. Thực hành Python: kiểm tra và chạy GroupKFold

Ví dụ dùng dữ liệu giả lập với nhiều giao dịch thuộc cùng khách hàng. Mục tiêu là dự đoán giao dịch của khách hàng chưa xuất hiện trong train.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import GroupKFold, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

rng = np.random.default_rng(42)
n_groups = 120
rows_per_group = rng.integers(2, 12, size=n_groups)
groups = np.repeat(np.arange(n_groups), rows_per_group)

X, y = make_classification(
    n_samples=len(groups),
    n_features=12,
    n_informative=7,
    n_redundant=2,
    weights=[0.8, 0.2],
    random_state=42,
)

# Thêm một hiệu ứng chung theo group để các quan sát cùng khách hàng
# có feature tương quan ở mức thực thể.
group_offsets = rng.normal(0.0, 0.35, size=(n_groups, X.shape[1]))
X = X + group_offsets[groups]

cv = GroupKFold(n_splits=5)
model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)

# X, y và groups phải có cùng thứ tự hàng.
for fold, (train_idx, valid_idx) in enumerate(cv.split(X, y, groups)):
    train_groups = set(groups[train_idx])
    valid_groups = set(groups[valid_idx])
    assert train_groups.isdisjoint(valid_groups)
    print(
        fold,
        len(train_idx),
        len(valid_idx),
        len(train_groups),
        len(valid_groups),
    )

scores = cross_validate(
    model,
    X,
    y,
    groups=groups,
    cv=cv,
    scoring={
        "accuracy": "accuracy",
        "balanced_accuracy": "balanced_accuracy",
        "f1": "f1",
        "roc_auc": "roc_auc",
    },
    return_train_score=True,
)

for name in ("accuracy", "balanced_accuracy", "f1", "roc_auc"):
    values = scores[f"test_{name}"]
    print(name, values.mean(), values.std())
~~~

Trong ví dụ, số dòng mỗi group khác nhau. Vì vậy, số dòng validation của các fold không nhất thiết bằng nhau dù số group được phân bổ tương đối cân bằng. Đây là đặc điểm cần ghi nhận khi diễn giải metric.

Ví dụ dùng GroupKFold trong cross_validate truyền groups trực tiếp theo API phổ biến khi metadata routing chưa được bật. Ở các phiên bản scikit-learn có bật metadata routing, cần truyền metadata groups theo cơ chế params được phiên bản đó quy định.

## 22. Thực hành Python: StratifiedGroupKFold và kiểm tra phân phối

Với phân loại mất cân bằng, có thể thử StratifiedGroupKFold. Splitter cố gắng giữ tỷ lệ lớp trong khi không chia một group qua nhiều fold.

~~~python
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

# X, y và groups được giả định đã có cùng thứ tự hàng.
cv = StratifiedGroupKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

for fold, (train_idx, valid_idx) in enumerate(cv.split(X, y, groups)):
    train_groups = set(groups[train_idx])
    valid_groups = set(groups[valid_idx])
    assert train_groups.isdisjoint(valid_groups)

    train_rate = y[train_idx].mean()
    valid_rate = y[valid_idx].mean()
    print(
        f"fold={fold}",
        f"train_rows={len(train_idx)}",
        f"valid_rows={len(valid_idx)}",
        f"train_positive_rate={train_rate:.3f}",
        f"valid_positive_rate={valid_rate:.3f}",
    )
~~~

Tỷ lệ lớp giữa các fold có thể khác nhau vì group không thể bị tách. Nếu một số group chứa hầu hết positive, không có thuật toán stratification nào có thể tạo ra các fold hoàn toàn cân bằng mà vẫn giữ nguyên group.

## 23. Thực hành Python: GroupShuffleSplit và GridSearchCV

GroupShuffleSplit tạo nhiều lần holdout theo group. Trong ví dụ, test_size=0.2 có nghĩa khoảng 20% số group được giữ lại ở mỗi split, không phải 20% số dòng.

~~~python
from sklearn.model_selection import GroupShuffleSplit, GridSearchCV, GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

holdout = GroupShuffleSplit(
    n_splits=4,
    test_size=0.2,
    random_state=7,
)

for train_idx, valid_idx in holdout.split(X, y, groups):
    assert set(groups[train_idx]).isdisjoint(set(groups[valid_idx]))

# Ví dụ tuning trên một tập train đã được tách theo group từ outer split.
outer = GroupKFold(n_splits=5)
train_idx, test_idx = next(outer.split(X, y, groups))

X_train, y_train = X[train_idx], y[train_idx]
groups_train = groups[train_idx]
X_test, y_test = X[test_idx], y[test_idx]

pipeline = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=2000),
)
search = GridSearchCV(
    pipeline,
    param_grid={"logisticregression__C": [0.01, 0.1, 1.0, 10.0]},
    cv=GroupKFold(n_splits=4),
    scoring="roc_auc",
)
search.fit(X_train, y_train, groups=groups_train)

print("Best parameters:", search.best_params_)
print("Outer test score:", search.score(X_test, y_test))
~~~

Đây là minh họa cấu trúc tuning: inner folds nhận groups_train, còn outer test chỉ được dùng sau khi chọn cấu hình. Trong một nghiên cứu hoàn chỉnh, cần lặp qua tất cả outer folds thay vì chỉ lấy fold đầu tiên như đoạn mã rút gọn này.

Nếu bật metadata routing trong scikit-learn, cách chuyển groups vào splitter có thể thay đổi theo phiên bản; hãy dùng tham số params theo tài liệu API tương ứng thay vì giả định cú pháp truyền groups trực tiếp luôn được chấp nhận.

## 24. Lỗi thường gặp và quy trình đánh giá

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng random split theo dòng khi cần group holdout | Cùng thực thể xuất hiện ở train và test | Chọn group-aware splitter |
| Group ID không đại diện thực thể thật | Leakage vẫn còn qua ID khác | Kiểm tra cấu trúc phân cấp và liên kết ID |
| Chia group sau khi tạo feature từ toàn bộ dữ liệu | Feature có thể chứa thông tin validation | Tạo feature theo fold và as-of time |
| Chỉ nhìn số dòng, không đếm group | Đánh giá sai số đơn vị độc lập | Báo cả row count và group count |
| Dùng quá nhiều fold khi ít positive group | Một số fold không có lớp cần đánh giá | Giảm K hoặc thiết kế đánh giá khác |
| Nghĩ StratifiedGroupKFold cân bằng tuyệt đối | Diễn giải quá mức tỷ lệ lớp | Kiểm tra phân phối từng fold |
| Dùng GroupShuffleSplit như K-fold | Group có thể test nhiều lần hoặc không lần nào | Chọn splitter theo mục đích |
| Không xét thời gian | Train có thể chứa dữ liệu tương lai | Kết hợp group constraint và temporal split |
| Chỉ báo row-level metric | Group lớn chi phối kết quả | Báo thêm group-level metric khi phù hợp |
| Tuning và báo cáo trên cùng CV | Ước lượng lạc quan | Dùng nested CV hoặc test độc lập |

Quy trình thực tế:

1. Xác định câu hỏi triển khai và đơn vị tổng quát hóa.
2. Chọn group ID có ý nghĩa, xử lý ID trùng hoặc phân cấp.
3. Thống kê số group, group size và phân phối nhãn.
4. Chọn GroupKFold, StratifiedGroupKFold, GroupShuffleSplit hoặc LeaveOneGroupOut.
5. Kiểm tra group disjoint ở mọi fold.
6. Đặt preprocessing và feature learning trong pipeline.
7. Chọn metric theo đơn vị quyết định: mẫu hay thực thể.
8. Tuning bằng inner group CV nếu cần.
9. Đánh giá trên outer fold hoặc group-aware test độc lập.
10. Báo cáo số group, số dòng, phân phối lớp, metric và độ biến động.

## 25. Bài tập, đáp án và checklist

Các số liệu sau là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Phát hiện leakage

Một bộ dữ liệu có 4.000 ảnh từ 200 bệnh nhân. Nhóm chia ngẫu nhiên theo ảnh thành 80% train và 20% test.

1. Vì sao điểm test có thể lạc quan?
2. Group identifier nào phù hợp?
3. Nêu một tình huống mà chia theo bệnh nhân có thể không phản ánh đúng mục tiêu triển khai.

### Bài B — Chọn splitter

Một bộ dữ liệu có 80 khách hàng, nhãn gian lận mất cân bằng và mỗi khách hàng có nhiều giao dịch.

1. Splitter nào có thể giữ khách hàng độc lập và cố gắng stratify nhãn?
2. Vì sao tỷ lệ positive giữa các fold vẫn có thể khác nhau?
3. Cần kiểm tra gì trước khi chọn 5 fold?

### Bài C — Group size không đều

Có 1.000 group. Một group có 20.000 dòng, các group còn lại có 2–5 dòng.

1. Vì sao số dòng giữa các fold có thể lệch?
2. Vì sao không nên chia nhỏ group lớn để cân bằng?
3. Nên báo cáo thêm thông tin gì ngoài metric trung bình?

### Bài D — Kết hợp thời gian

Một nền tảng cần dự đoán hành vi trong tháng tới cho người dùng mới. Mỗi người dùng có nhiều phiên trong lịch sử.

1. Vì sao chỉ dùng GroupKFold có thể chưa đủ?
2. Cần thêm ràng buộc nào?
3. Feature phải tuân theo nguyên tắc thời điểm nào?

### Bài E — Metric theo thực thể

Một khách hàng có 100 giao dịch, khách hàng khác chỉ có 2 giao dịch. Mục tiêu sản phẩm là xếp hạng rủi ro của từng khách hàng.

1. Row-level metric có thể bị chi phối bởi điều gì?
2. Có thể tổng hợp dự đoán theo group bằng cách nào?
3. Ai cần quyết định quy tắc tổng hợp và vào thời điểm nào?

### Gợi ý đáp án

**Bài A.**

1. Ảnh của cùng bệnh nhân có thể xuất hiện ở cả train và test; mô hình có thể ghi nhớ đặc điểm riêng của bệnh nhân.
2. patient_id.
3. Nếu mục tiêu là dự đoán ảnh tiếp theo của bệnh nhân đã biết và hệ thống có lịch sử của bệnh nhân, temporal split trong từng bệnh nhân có thể phù hợp hơn.

**Bài B.**

1. StratifiedGroupKFold.
2. Group không thể chia nhỏ; nếu positive tập trung ở một số khách hàng, các fold không thể cân bằng hoàn toàn.
3. Đếm số group, số group có positive, kích thước group và phân phối lớp theo group.

**Bài C.**

1. Group lớn phải được giữ nguyên nên nó có thể chiếm phần lớn một fold.
2. Chia nhỏ sẽ đưa mẫu cùng thực thể sang train và validation, tái tạo leakage.
3. Báo số dòng và số group từng fold, kích thước group, metric theo group và biến động giữa fold.

**Bài D.**

1. GroupKFold giữ người dùng tách biệt nhưng không bảo đảm train chỉ có dữ liệu trước validation.
2. Thêm temporal cutoff để validation thuộc khoảng tương lai và group validation chưa xuất hiện trong train nếu mục tiêu là người dùng mới.
3. Chỉ dùng feature có sẵn tại thời điểm dự đoán; không dùng sự kiện hoặc thống kê phát sinh sau cutoff.

**Bài E.**

1. Row-level metric có thể bị khách hàng nhiều giao dịch chi phối.
2. Có thể dùng mean/max/last probability hoặc quy tắc nghiệp vụ được xác định trước.
3. Chủ sở hữu bài toán và nhóm sản phẩm cần xác định theo quyết định thực tế, trước khi xem kết quả test.

### Checklist

**Thiết kế split**

- [ ] Đã xác định observation, group và deployment unit.
- [ ] Group ID phản ánh thực thể cần giữ độc lập.
- [ ] Đã kiểm tra group lồng nhau, ID trùng và các bản ghi liên quan.
- [ ] Đã thống kê số group, group size và phân phối nhãn.
- [ ] Splitter phù hợp với mục tiêu và số group.

**Kiểm soát leakage**

- [ ] Không có group giao nhau giữa train và validation/test.
- [ ] Preprocessing được fit bên trong từng fold.
- [ ] Feature chỉ dùng thông tin có sẵn tại prediction time.
- [ ] Đã xem xét duplicate, cửa sổ chồng lấp và dữ liệu theo thời gian.
- [ ] Inner và outer CV đều giữ group khi cần nested evaluation.

**Đánh giá**

- [ ] Đã chọn row-level hoặc group-level metric theo mục tiêu.
- [ ] Đã báo số group và số dòng trong mỗi fold.
- [ ] Đã kiểm tra fold thiếu lớp hoặc có phân phối lệch.
- [ ] Đã báo mean/std hoặc out-of-fold metric phù hợp.
- [ ] Test cuối không được dùng để chọn splitter, threshold hay hyperparameter.

Ghi nhớ:

- Khi nhiều mẫu thuộc cùng thực thể, random split theo dòng có thể làm rò rỉ thông tin giữa train và validation.
- Group cross-validation giữ toàn bộ mẫu của một group ở cùng một fold.
- GroupKFold, StratifiedGroupKFold, GroupShuffleSplit và LeaveOneGroupOut có mục đích và cách phân bổ khác nhau.
- Stratification theo group là nỗ lực cân bằng, không bảo đảm tỷ lệ lớp giống hệt giữa các fold.
- Chọn group ID theo đơn vị cần tổng quát hóa khi triển khai.
- Group split không tự xử lý temporal leakage hoặc preprocessing leakage.
- Metric theo mẫu và metric theo thực thể trả lời hai câu hỏi khác nhau.
- Báo cáo số group, kích thước group, phân phối lớp và biến động giữa fold để người đọc hiểu giới hạn của kết quả.

Trong module **AI_MACHINE_LEARNING**, group cross-validation giúp kiểm tra mô hình trên những thực thể độc lập với dữ liệu huấn luyện. Khi chiến lược chia tập khớp với cách mô hình sẽ được sử dụng, metric validation mới cung cấp bằng chứng đáng tin cậy về khả năng khái quát hóa.
