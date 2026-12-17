# Khám phá quan hệ giữa đặc trưng với nhãn và giữa các đặc trưng

Một đặc trưng có tương quan cao với nhãn chưa chắc là tín hiệu đáng tin cậy; hai đặc trưng có tương quan mạnh chưa chắc phải loại bỏ một; và một biểu đồ đẹp chưa chứng minh rằng quan hệ quan sát được sẽ còn tồn tại ở dữ liệu tương lai. **Khám phá dữ liệu (Exploratory Data Analysis – EDA)** giúp đặt những câu hỏi này trước khi xây dựng mô hình: đặc trưng thay đổi thế nào theo nhãn, các đặc trưng liên hệ với nhau ra sao, nhóm nào có hành vi khác biệt và có dấu hiệu rò rỉ dữ liệu hay không.

Bài học thuộc chương **Khám phá dữ liệu** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, EDA giúp hiểu dữ liệu, kiểm tra giả thuyết, chuẩn bị đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa. Mọi bảng số và dữ liệu trong ví dụ bên dưới đều là **dữ liệu giả lập phục vụ học tập**, không đại diện cho khách hàng hoặc doanh nghiệp thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định câu hỏi EDA dựa trên nhãn, kiểu biến và đơn vị quan sát của bài toán.
2. Khám phá quan hệ giữa đặc trưng số/phân loại với nhãn phân loại hoặc nhãn hồi quy bằng biểu đồ và thống kê mô tả.
3. Phân biệt Pearson, Spearman và các thước đo liên hệ cho biến phân loại; hiểu giới hạn của từng thước đo.
4. Nhận biết tương quan giữa đặc trưng, đa cộng tuyến, tương tác và nghịch lý Simpson.
5. Phát hiện dấu hiệu rò rỉ nhãn, sai lệch thời gian, nhóm dữ liệu bị thiếu và khác biệt giữa các phân khúc.
6. Thực hiện EDA trên tập phát triển một cách có kiểm soát, tránh dùng tập test để lựa chọn đặc trưng hoặc điều chỉnh mô hình.
7. Chuyển quan sát thành giả thuyết có thể kiểm chứng và đề xuất bước tiếp theo cho mô hình.

## 1. Xác định đúng câu hỏi trước khi vẽ

### 1.1. EDA cần biết mỗi dòng đại diện cho điều gì

Giả sử mục tiêu là dự đoán tài khoản có ngừng sử dụng dịch vụ trong 30 ngày tiếp theo hay không. Một dòng có thể đại diện cho:

- **Một tài khoản tại một thời điểm dự đoán**: khóa quan sát là `(account_id, as_of_at)`.
- **Một tài khoản duy nhất**: phù hợp nếu chỉ dự đoán một lần và nhãn được định nghĩa cho một giai đoạn cố định.
- **Một sự kiện hoặc giao dịch**: phù hợp với phát hiện giao dịch bất thường hoặc phân loại từng sự kiện.

Nếu một tài khoản có nhiều snapshot, các dòng có liên hệ với nhau. Một biểu đồ đếm 10.000 dòng không đồng nghĩa có 10.000 tài khoản độc lập. Khi so sánh theo nhóm hoặc ước lượng độ bất định, cần hiểu số thực thể duy nhất và cấu trúc lặp.

### 1.2. Định nghĩa nhãn và thời điểm dự đoán

Ví dụ:

| Thành phần | Định nghĩa |
| --- | --- |
| Đối tượng | Tài khoản đang hoạt động. |
| Thời điểm dự đoán | `as_of_at`, chẳng hạn 00:00 UTC ngày đầu tháng. |
| Nhãn | `churn_30d = 1` nếu tài khoản có sự kiện đóng hiệu lực trong 30 ngày sau thời điểm dự đoán; ngược lại là 0 khi kỳ theo dõi đã đầy đủ. |
| Đặc trưng | Số lượt truy cập, phiếu hỗ trợ, thời gian sử dụng và thông tin khác đã được biết trước hoặc tại `as_of_at`. |

Định nghĩa nhãn ảnh hưởng cách đọc mọi biểu đồ. Nếu một cột ghi lý do đóng tài khoản được cập nhật sau khi tài khoản đã đóng, việc thấy cột này phân tách nhãn gần như hoàn hảo là dấu hiệu **rò rỉ dữ liệu** (*target leakage*), không phải phát hiện đặc trưng tuyệt vời.

### 1.3. Chọn câu hỏi theo loại nhãn

| Loại bài toán | Câu hỏi quan hệ đặc trưng–nhãn |
| --- | --- |
| Phân loại nhị phân | Phân phối của đặc trưng khác nhau thế nào giữa nhãn 0 và 1? Tỷ lệ nhãn dương thay đổi theo nhóm đặc trưng ra sao? |
| Phân loại nhiều lớp | Đặc trưng nào giúp phân biệt từng lớp? Có lớp nào bị chồng lấn mạnh? |
| Hồi quy | Đặc trưng có xu hướng tăng/giảm cùng mục tiêu không? Quan hệ tuyến tính hay phi tuyến? Sai số có thay đổi theo vùng giá trị? |
| Dự báo theo thời gian | Quan hệ có ổn định theo thời kỳ không? Đặc trưng có sẵn trước thời điểm cần dự báo không? |
| Phân cụm/chưa có nhãn | Các đặc trưng tạo nhóm nào, nhóm có ổn định và hữu ích không? Không có nhãn thì không thể dùng biểu đồ theo nhãn như một phép kiểm tra giám sát. |

Không có một biểu đồ hoặc hệ số tương quan duy nhất đủ để quyết định đặc trưng nào “tốt”. Nên kết hợp **kiểu biến, phân phối, quan hệ theo nhóm, thời điểm có dữ liệu và ý nghĩa nghiệp vụ**.

## 2. Chuẩn bị dữ liệu và giữ tập đánh giá độc lập

EDA có thể dẫn đến quyết định chọn đặc trưng, biến đổi dữ liệu, đặt ngưỡng hoặc loại ngoại lệ. Vì vậy, ngay từ đầu cần phân biệt:

- **Train/development:** tập dùng để hiểu dữ liệu, tạo giả thuyết và phát triển pipeline.
- **Validation:** tập dùng để so sánh lựa chọn, đặc trưng và siêu tham số theo quy trình đã định.
- **Test:** tập giữ độc lập để đánh giá cuối sau khi các quyết định đã được chốt.

Trong ví dụ phân loại, có thể chia có phân tầng theo nhãn (*stratified split*) để tỷ lệ lớp gần tương tự giữa các phần. Nếu dữ liệu có thời gian, thường phải chia theo thời gian; nếu có nhiều dòng trên cùng khách hàng và mục tiêu là tổng quát sang khách mới, cần chia theo nhóm thực thể.

**Không dùng test để liên tục tìm đặc trưng tương quan cao, chọn cách mã hóa hoặc thử nhiều biểu đồ rồi điều chỉnh mô hình.** Khi kết quả test đã tác động đến quyết định phát triển, test không còn là đánh giá độc lập nữa.

Các phép biến đổi học tham số từ dữ liệu như điền giá trị thiếu, chuẩn hóa, chọn đặc trưng, PCA, target encoding hoặc chọn ngưỡng phải được `fit` trên train (hoặc train fold trong cross-validation), rồi áp dụng nhất quán lên validation/test.

## 3. Khám phá quan hệ giữa đặc trưng và nhãn

### 3.1. Xem phân phối nhãn trước

Trước khi tìm mối liên hệ, hãy xem:

- Có bao nhiêu mẫu trong mỗi lớp hoặc phạm vi giá trị nhãn?
- Nhãn có bị mất hoặc chưa trưởng thành không?
- Tỷ lệ lớp có thay đổi theo thời gian hoặc nguồn dữ liệu không?
- Một vài mẫu có chi phối toàn bộ kết quả không?

Với phân loại lệch lớp, accuracy có thể gây hiểu lầm. Nếu 95% mẫu thuộc lớp 0, một mô hình luôn dự đoán 0 đạt 95% accuracy nhưng recall của lớp 1 bằng 0. Khi EDA, nên ghi cả **số đếm và tỷ lệ**, đồng thời xem tỷ lệ lớp theo nhóm/thời gian.

### 3.2. Đặc trưng số với nhãn phân loại

Với nhãn nhị phân \(Y\in\{0,1\}\) và đặc trưng số \(X\), các câu hỏi thường gặp:

- Trung vị, tứ phân vị và đuôi phân phối của X có khác nhau giữa hai lớp không?
- Có vùng giá trị mà tỷ lệ lớp dương tăng rõ không?
- Hai lớp có chồng lấn mạnh hay gần như tách biệt?
- Mối liên hệ có do một vài ngoại lệ hoặc một nhóm nhỏ tạo ra không?

Biểu đồ hữu ích:

| Biểu đồ | Dùng để xem | Lưu ý |
| --- | --- | --- |
| Histogram theo lớp | Hình dạng phân phối và vùng chồng lấn. | Chuẩn hóa theo từng lớp nếu muốn so hình dạng; không suy số lượng từ mật độ. |
| ECDF theo lớp | Tỷ lệ tích lũy đến từng giá trị. | Có thể so phân vị mà không phải chọn bin. |
| Boxplot/violin | Trung vị, tứ phân vị, phân tán giữa các lớp. | Điểm ngoài râu không tự động là dữ liệu lỗi. |
| Tỷ lệ nhãn theo bin | Tỷ lệ lớp dương theo khoảng giá trị của X. | Số mẫu mỗi bin và cách chọn bin ảnh hưởng độ ổn định. |
| Scatterplot hai đặc trưng, màu theo nhãn | Nhìn nhóm và tương tác giữa hai biến. | Điểm chồng lấn có thể che mật độ; màu không chứng minh nguyên nhân. |

Với đặc trưng liên tục, có thể chia thành các khoảng để mô tả tỷ lệ nhãn:

\[
\widehat P(Y=1\mid X\in B_j)
=\frac{\text{số mẫu có }Y=1\text{ trong bin }B_j}
{\text{tổng số mẫu trong }B_j}.
\]

Đây là tỷ lệ **quan sát trong bin**, không phải quy luật chắc chắn cho từng đối tượng. Chia quá nhiều bin làm số mẫu mỗi bin ít và tỷ lệ dao động; chia quá ít có thể che quan hệ phi tuyến.

### 3.3. Đặc trưng phân loại với nhãn phân loại

Ví dụ đặc trưng `channel` có các giá trị `web`, `mobile`, `partner`. Có thể tính:

\[
\widehat P(Y=1\mid channel=c)
=\frac{\text{số mẫu lớp 1 ở kênh }c}
{\text{tổng số mẫu ở kênh }c}.
\]

Nên hiển thị đồng thời:

1. **Số mẫu** trong mỗi nhóm.
2. **Tỷ lệ nhãn dương** trong mỗi nhóm.
3. Khi cần, khoảng tin cậy hoặc sai số ước lượng để tránh diễn giải quá mức nhóm nhỏ.

Ví dụ một kênh có tỷ lệ rời dịch vụ 60% trên 5 mẫu chưa đủ cơ sở kết luận kênh đó rủi ro cao hơn kênh có 30% trên 2.000 mẫu. Tỷ lệ nhóm nhỏ dễ thay đổi khi thêm vài quan sát.

### 3.4. Đặc trưng số với nhãn hồi quy

Nếu \(Y\) là giá trị liên tục, có thể dùng:

- **Scatterplot** giữa X và Y để nhìn xu hướng, phi tuyến, vùng mật độ cao và ngoại lệ.
- **Hexbin/2D histogram** khi nhiều điểm trùng hoặc dữ liệu lớn.
- **Đường làm trơn** như LOWESS để gợi ý xu hướng; đây là công cụ khám phá, không tự động là mô hình dự đoán đã được kiểm chứng.
- **Tóm tắt Y theo bin của X** bằng trung vị/trung bình và khoảng phân vị; kèm số mẫu mỗi bin.

Pearson có thể thấp dù quan hệ phi tuyến mạnh, chẳng hạn dạng chữ U. Vì vậy, đừng chỉ dùng một hệ số tuyến tính để bác bỏ đặc trưng. Hãy xem biểu đồ và cân nhắc biến đổi hoặc đặc trưng phi tuyến dựa trên train.

### 3.5. Đặc trưng phân loại với nhãn hồi quy

Với `region`, `plan_type` hoặc `device_type`, so sánh phân phối mục tiêu giữa các nhóm bằng boxplot/violin, trung vị, trung bình, độ phân tán và số mẫu. Nếu một nhóm có mục tiêu trung bình cao hơn, hãy kiểm tra liệu khác biệt đó còn tồn tại khi phân tầng theo thời gian, quy mô khách hàng hoặc đặc trưng liên quan.

Không nên chỉ so sánh trung bình khi phân phối lệch mạnh hoặc có ngoại lệ. Trung vị, phân vị và biểu đồ phân phối có thể mô tả tốt hơn; nếu sử dụng kiểm định thống kê, phải xét giả định, cỡ mẫu, nhiều phép thử và ý nghĩa thực tế của chênh lệch.

## 4. Khám phá quan hệ giữa các đặc trưng

### 4.1. Hai đặc trưng số: Pearson và Spearman

**Pearson** đo mức độ liên hệ tuyến tính giữa hai biến số:

\[
r_{XY}=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_i(x_i-\bar x)^2\sum_i(y_i-\bar y)^2}}.
\]

Giá trị nằm trong \([-1,1]\): gần 1 là đồng biến tuyến tính, gần -1 là nghịch biến tuyến tính, gần 0 là ít liên hệ tuyến tính. Pearson nhạy với ngoại lệ và không phát hiện tốt mọi dạng phi tuyến.

**Spearman** tính tương quan Pearson trên thứ hạng của hai biến. Nó hữu ích khi quan hệ đơn điệu nhưng không tuyến tính hoặc khi muốn giảm ảnh hưởng của thang đo. Spearman vẫn có thể thấp với quan hệ không đơn điệu dạng chữ U.

| Tình huống | Cách đọc phù hợp |
| --- | --- |
| Pearson cao dương và scatter gần đường thẳng | Có liên hệ tuyến tính dương trong mẫu. |
| Pearson gần 0, Spearman cao | Có thể có quan hệ đơn điệu nhưng không tuyến tính. |
| Cả hai thấp nhưng scatter có dạng chữ U | Có thể tồn tại quan hệ phi tuyến không đơn điệu. |
| Pearson thay đổi mạnh khi bỏ một điểm | Ngoại lệ đang ảnh hưởng lớn; phải điều tra điểm đó và nguồn dữ liệu. |

**Tương quan không chứng minh nhân quả.** Hai biến có thể cùng thay đổi do mùa vụ, phân khúc hoặc biến thứ ba. Tương quan cao cũng không tự động có nghĩa một đặc trưng là bản sao hoàn toàn của đặc trưng kia.

### 4.2. Biến phân loại với biến phân loại

Với hai biến phân loại, dùng bảng chéo (*contingency table*) để xem số đếm và tỷ lệ. Có thể đo mức liên hệ bằng **Cramér's V**:

\[
V=\sqrt{\frac{\chi^2}{n\cdot\min(r-1,c-1)}},
\]

trong đó \(\chi^2\) là thống kê chi bình phương của bảng chéo, \(n\) là tổng số quan sát, \(r,c\) là số hàng/cột có ý nghĩa. V nằm trong khoảng \([0,1]\) với bảng không suy biến; giá trị lớn hơn biểu thị liên hệ mạnh hơn theo thước đo này.

Cramér's V không cho biết hướng liên hệ, không chứng minh nhân quả và có thể khó diễn giải khi nhiều nhóm rất hiếm. Trước khi gộp nhóm, cần xem ý nghĩa nghiệp vụ và ghi lại quy tắc gộp; không gộp chỉ để làm biểu đồ đẹp.

### 4.3. Biến số với biến phân loại

Với `tenure_months` và `region`, có thể xem phân phối thời gian sử dụng theo vùng bằng boxplot/violin hoặc ECDF phân lớp. Nếu mục tiêu là mô tả sự khác biệt trung tâm, cần xem đồng thời:

- Số mẫu từng nhóm.
- Trung vị/trung bình và phân vị.
- Độ phân tán và ngoại lệ.
- Thời gian thu thập và nguồn dữ liệu của mỗi nhóm.

ANOVA có thể kiểm tra khác biệt trung bình dưới các giả định thích hợp; Kruskal–Wallis là lựa chọn phi tham số thường dùng cho so sánh phân phối/thứ hạng giữa nhiều nhóm, nhưng không phải phép thử “trung vị” trong mọi tình huống. EDA nên ưu tiên mô tả trước, kiểm định sau khi đã định nghĩa giả thuyết.

### 4.4. Ma trận tương quan và đa cộng tuyến

Heatmap Pearson hoặc Spearman giúp quét nhanh quan hệ giữa các đặc trưng số. Nếu hai biến gần như đo cùng một đại lượng, chúng có thể tạo **đa cộng tuyến** trong hồi quy tuyến tính: hệ số ước lượng trở nên nhạy với dữ liệu, dấu/độ lớn hệ số khó diễn giải và sai số chuẩn có thể tăng.

Tuy vậy:

- Tương quan cao không luôn có nghĩa phải xóa một cột; hai biến có thể bổ sung ý nghĩa nghiệp vụ hoặc khác nhau về thời điểm.
- Mô hình cây thường ít nhạy với đa cộng tuyến theo cách hệ số hồi quy tuyến tính nhạy, nhưng các đặc trưng thay thế nhau có thể làm độ quan trọng bị chia sẻ hoặc không ổn định.
- Tương quan thấp theo cặp không bảo đảm không có phụ thuộc đa biến.
- Không chọn/bỏ biến chỉ dựa trên ngưỡng \(|r|>0{,}8\) một cách máy móc; phải xét mục tiêu, mô hình, độ ổn định và tính sẵn có khi triển khai.

### 4.5. Tương tác giữa đặc trưng

Một đặc trưng có thể ít liên hệ với nhãn khi xem riêng nhưng hữu ích khi kết hợp với đặc trưng khác. Ví dụ:

- Giảm hoạt động chỉ báo rủi ro cao ở tài khoản lâu năm, nhưng không rõ ở tài khoản mới.
- Mức phí cao có thể không liên hệ với rời dịch vụ nói chung, nhưng có liên hệ trong một loại gói nhất định.
- Số phiếu hỗ trợ chỉ quan trọng khi đi cùng thời gian xử lý dài.

Scatterplot màu theo nhóm, facet plot hoặc biểu đồ tỷ lệ nhãn trong các ô hai chiều giúp tìm tương tác. Tuy nhiên, càng chia nhiều chiều thì số mẫu trong từng ô càng nhỏ; phải báo cỡ mẫu và kiểm chứng giả thuyết trên validation.

## 5. Những bẫy khi diễn giải quan hệ

### 5.1. Tương quan không phải quan hệ nhân quả

Nếu khách có nhiều phiếu hỗ trợ thường rời dịch vụ nhiều hơn, có thể vì trải nghiệm hỗ trợ kém, vì khách gặp vấn đề phức tạp hơn, hoặc vì những khách đã định rời đi chủ động liên hệ nhiều hơn. EDA quan sát được **mối liên hệ trong dữ liệu**, chưa trả lời việc tăng/giảm số phiếu hỗ trợ có làm thay đổi tỷ lệ rời dịch vụ hay không.

Muốn trả lời câu hỏi can thiệp, cần thiết kế thử nghiệm hoặc phương pháp suy luận nhân quả với giả định được nêu rõ. Không nên viết “X gây ra Y” chỉ vì hệ số tương quan cao hoặc p-value nhỏ.

### 5.2. Nghịch lý Simpson và biến gây nhiễu

Một xu hướng tổng thể có thể đổi chiều khi chia theo nhóm. Ví dụ giả định, tỷ lệ thành công của kênh B cao hơn trong **từng nhóm độ khó**, nhưng kênh B nhận phần lớn tác vụ khó:

| Nhóm | Kênh A: thành công / tổng | Tỷ lệ A | Kênh B: thành công / tổng | Tỷ lệ B |
| --- | ---: | ---: | ---: | ---: |
| Tác vụ dễ | 90 / 100 | 90% | 19 / 20 | 95% |
| Tác vụ khó | 1 / 10 | 10% | 18 / 80 | 22,5% |
| **Tổng** | **91 / 110** | **82,7%** | **37 / 100** | **37%** |

Tỷ lệ B cao hơn trong từng nhóm, nhưng tổng thể B thấp hơn vì B nhận phần lớn tác vụ khó. Đây là dạng **nghịch lý Simpson**: tỷ lệ tổng hợp chịu ảnh hưởng bởi phân bổ kích thước nhóm. Những số liệu đều giả định; chúng minh họa vì sao cần phân tầng, không chứng minh một kênh có tác động nhân quả tốt hơn.

### 5.3. Nhãn mất cân bằng và nhóm nhỏ

Tỷ lệ nhãn dương cao trong một nhóm có thể xuất hiện chỉ vì nhóm rất nhỏ. Luôn kèm số mẫu, số dương, số âm và khoảng bất định phù hợp. Với nhiều nhóm hoặc nhiều đặc trưng, thử hàng trăm phép so sánh rồi chỉ báo những kết quả nổi bật làm tăng nguy cơ phát hiện ngẫu nhiên (*multiple comparisons*).

### 5.4. Rò rỉ nhãn và đặc trưng sau thời điểm dự đoán

Dấu hiệu cảnh báo:

- Một cột gần như mã hóa trực tiếp nhãn.
- Đặc trưng chỉ được tạo sau sự kiện mục tiêu.
- Cột trạng thái hiện tại được ghép vào snapshot quá khứ mà không có lịch sử phiên bản.
- Một mã quy trình chỉ xuất hiện khi nhân viên đã biết kết quả.
- Điểm đánh giá cao bất thường rồi giảm mạnh khi triển khai hoặc khi chia theo thời gian.

Một đặc trưng liên hệ cực mạnh với nhãn **không mặc nhiên xấu**; có thể nó thật sự có sẵn và hữu ích. Cần kiểm tra định nghĩa, nguồn, thời gian phát sinh và quy trình cập nhật trước khi kết luận.

### 5.5. Sai lệch chọn mẫu và dữ liệu thiếu

Nếu chỉ có phiếu hỗ trợ của khách đã liên hệ, phân tích trên bảng phiếu hỗ trợ không đại diện cho toàn bộ tài khoản. Tương tự, dùng `INNER JOIN` có thể loại những đối tượng không có sự kiện. Một tỷ lệ khác biệt có thể phản ánh **ai được đưa vào dữ liệu**, chứ không phải quan hệ thực trong quần thể mục tiêu.

Hãy xem tỷ lệ thiếu theo nhãn, nhóm, nguồn và thời gian. “Không có sự kiện” chỉ được chuyển thành 0 khi nguồn dữ liệu đầy đủ và định nghĩa nghiệp vụ cho phép; nếu nguồn chưa tích hợp hoặc bị gián đoạn, đó có thể là thiếu dữ liệu.

## 6. Ví dụ thực hành: khám phá dữ liệu khách hàng giả lập

Ta tạo 1.200 quan sát giả lập với bốn đặc trưng:

| Cột | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `tenure_months` | Số nguyên | Số tháng sử dụng dịch vụ. |
| `visits_7d` | Số đếm | Lượt truy cập trong 7 ngày trước thời điểm dự đoán. |
| `tickets_30d` | Số đếm | Phiếu hỗ trợ trong 30 ngày trước thời điểm dự đoán. |
| `monthly_fee_kvnd` | Số | Phí tháng, đơn vị nghìn đồng. |
| `region` | Phân loại | Vùng giả lập: Bắc, Trung hoặc Nam. |
| `channel` | Phân loại | Kênh giả lập: web, mobile hoặc partner. |
| `churn_30d` | Nhị phân | Có ngừng sử dụng trong 30 ngày tiếp theo hay không. |

Các biến được tạo có quan hệ giả định để minh họa; không thể dùng kết quả này làm kết luận về hành vi khách hàng thật.

### 6.1. Tạo dữ liệu và tách tập

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n = 1200

tenure = rng.integers(1, 49, size=n)
visits = rng.poisson(lam=np.maximum(1.0, 10 - 0.12 * tenure))
tickets = rng.poisson(lam=0.45 + 0.025 * (48 - tenure))
fee = rng.choice([99, 149, 199, 299], size=n,
                 p=[0.20, 0.35, 0.30, 0.15])
region = rng.choice(["Bac", "Trung", "Nam"], size=n,
                    p=[0.35, 0.25, 0.40])
channel = rng.choice(["web", "mobile", "partner"], size=n,
                     p=[0.30, 0.55, 0.15])

# Công thức chỉ tạo nhãn giả lập để có quan hệ dễ quan sát.
region_effect = pd.Series(region).map(
    {"Bac": 0.10, "Trung": 0.0, "Nam": -0.08}
).to_numpy()
z = (
    -0.45 - 0.025 * tenure - 0.07 * visits
    + 0.55 * tickets + 0.0015 * (fee - 149)
    + region_effect
)
p_churn = 1 / (1 + np.exp(-z))
y = rng.binomial(1, p_churn)

df = pd.DataFrame({
    "tenure_months": tenure,
    "visits_7d": visits,
    "tickets_30d": tickets,
    "monthly_fee_kvnd": fee,
    "region": region,
    "channel": channel,
    "churn_30d": y,
})

# Giữ test riêng trước khi quyết định đặc trưng.
train, test = train_test_split(
    df, test_size=0.25, stratify=df["churn_30d"], random_state=42
)
train = train.copy()
test = test.copy()

print("Train:", train.shape, "Test:", test.shape)
print("Tỷ lệ nhãn dương trong train:",
      train["churn_30d"].mean().round(3))
print("Số tài khoản giả lập:", len(df))
```

Đây là phép chia ngẫu nhiên vì dữ liệu giả lập có một dòng độc lập cho mỗi đối tượng. Với dữ liệu thật có snapshot lặp hoặc dự đoán tương lai, thay bằng cách chia theo **thời gian** hoặc **nhóm** thích hợp. Tất cả lựa chọn EDA trong các phần sau được thực hiện trên `train`.

### 6.2. Xem tỷ lệ nhãn và phân phối đặc trưng theo nhãn

```python
fig, axes = plt.subplots(1, 2, figsize=(11, 4))

counts = train["churn_30d"].value_counts().reindex([0, 1], fill_value=0)
axes[0].bar(["Ở lại (0)", "Rời (1)"], counts.to_numpy())
axes[0].set(
    title="Phân bố nhãn trên train",
    ylabel="Số quan sát"
)
for i, value in enumerate(counts):
    axes[0].text(i, value, f"{value} ({value / len(train):.1%})",
                 ha="center", va="bottom")

sns.histplot(
    data=train, x="visits_7d", hue="churn_30d",
    stat="density", common_norm=False, discrete=True,
    element="step", ax=axes[1]
)
axes[1].set(
    title="Lượt truy cập theo nhãn (train)",
    xlabel="Lượt truy cập / 7 ngày",
    ylabel="Mật độ trong mỗi nhóm"
)
plt.tight_layout()
plt.show()

print(train.groupby("churn_30d")["visits_7d"].agg(
    ["count", "mean", "median", "std"]
))
```

Vì `common_norm=False`, histogram chuẩn hóa từng nhóm riêng. Nó giúp so hình dạng phân phối nhưng **không thể dùng chiều cao để suy ra nhóm nào đông hơn**. Số đếm trong biểu đồ trái và bảng thống kê bổ sung thông tin về kích thước nhóm.

### 6.3. Đặc trưng số và nhãn: boxplot cùng tỷ lệ theo bin

```python
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
sns.boxplot(data=train, x="churn_30d", y="tenure_months", ax=axes[0])
axes[0].set(
    title="Thời gian sử dụng theo nhãn",
    xlabel="Rời trong 30 ngày? (0: không, 1: có)",
    ylabel="Thời gian sử dụng (tháng)"
)

tmp = train[["visits_7d", "churn_30d"]].copy()
tmp["visit_bin"] = pd.cut(
    tmp["visits_7d"], bins=[-1, 2, 5, 8, 100],
    labels=["0–2", "3–5", "6–8", "9+"]
)
rate = tmp.groupby("visit_bin", observed=True).agg(
    n=("churn_30d", "size"),
    churn_rate=("churn_30d", "mean")
)
axes[1].bar(rate.index.astype(str), rate["churn_rate"])
axes[1].set(
    title="Tỷ lệ rời theo khoảng lượt truy cập",
    xlabel="Lượt truy cập / 7 ngày",
    ylabel="Tỷ lệ nhãn dương",
    ylim=(0, 1)
)
for i, row in enumerate(rate.itertuples()):
    axes[1].text(i, row.churn_rate, f"n={row.n}",
                 ha="center", va="bottom")
plt.tight_layout()
plt.show()
print(rate)
```

Các bin có thể tạo ra xu hướng dễ đọc, nhưng ranh giới 2, 5, 8 là lựa chọn minh họa. Hãy thử độ nhạy với cách chia khác hợp lý; đừng chọn bin chỉ vì làm tỷ lệ tăng/giảm đẹp. Nếu một bin ít mẫu, không nên kết luận chắc chắn từ tỷ lệ của nó.

### 6.4. Đặc trưng phân loại và nhãn

```python
for col in ["region", "channel"]:
    summary = train.groupby(col, observed=True)["churn_30d"].agg(
        n="size", churn_rate="mean"
    ).sort_values("churn_rate", ascending=False)
    print(f"{col}:")
    print(summary)

    ax = summary["churn_rate"].plot(kind="bar", figsize=(6, 3.5))
    ax.set(
        title=f"Tỷ lệ rời theo {col} (train)",
        xlabel=col,
        ylabel="Tỷ lệ nhãn dương",
        ylim=(0, 1)
    )
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.show()
```

Tỷ lệ nhóm phải được đọc cùng `n`. Nếu một nhóm rất nhỏ, nên xem thêm khoảng tin cậy và tránh gộp nhóm chỉ để tạo ra tỷ lệ ổn định hơn mà không có lý do nghiệp vụ.

### 6.5. Quan hệ giữa các đặc trưng số

```python
numeric_features = [
    "tenure_months", "visits_7d", "tickets_30d", "monthly_fee_kvnd"
]

corr_pearson = train[numeric_features].corr(method="pearson")
corr_spearman = train[numeric_features].corr(method="spearman")
corr_with_label = train[numeric_features].corrwith(
    train["churn_30d"]
).sort_values(ascending=False)
print("Point-biserial với nhãn nhị phân:")
print(corr_with_label)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
sns.heatmap(
    corr_pearson, annot=True, fmt=".2f",
    vmin=-1, vmax=1, center=0, cmap="coolwarm",
    square=True, ax=axes[0]
)
axes[0].set_title("Pearson giữa đặc trưng số")
sns.heatmap(
    corr_spearman, annot=True, fmt=".2f",
    vmin=-1, vmax=1, center=0, cmap="coolwarm",
    square=True, ax=axes[1]
)
axes[1].set_title("Spearman giữa đặc trưng số")
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(6, 4.5))
sns.scatterplot(
    data=train, x="tenure_months", y="visits_7d",
    hue="churn_30d", alpha=0.45, ax=ax
)
ax.set(
    title="Thời gian sử dụng và lượt truy cập (train)",
    xlabel="Thời gian sử dụng (tháng)",
    ylabel="Lượt truy cập / 7 ngày"
)
plt.tight_layout()
plt.show()
```

Heatmap chỉ bao gồm đặc trưng số, không gồm nhãn ở đây để tập trung xem quan hệ giữa các đầu vào. Nếu tính Pearson giữa một đặc trưng số và nhãn nhị phân mã hóa 0/1, hệ số đó chính là tương quan point-biserial; nó vẫn chỉ đo liên hệ tuyến tính và không thay thế biểu đồ theo nhóm.

### 6.6. Tóm tắt phát hiện thành giả thuyết

Sau khi xem các hình, nên ghi theo mẫu:

| Quan sát | Giả thuyết có thể kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| Nhóm rời có trung vị lượt truy cập thấp hơn. | Mức hoạt động có thể chứa tín hiệu dự đoán. | So sánh baseline, xem phân phối theo thời gian và đánh giá trên validation. |
| Số phiếu hỗ trợ và thời gian sử dụng có liên hệ. | Một phần tín hiệu có thể trùng lặp hoặc phụ thuộc vòng đời khách. | Kiểm tra mô hình có/không từng đặc trưng; phân tích hệ số và sai số. |
| Tỷ lệ nhãn khác nhau giữa các vùng. | Phân bố khách hoặc quy trình ghi nhận nhãn có thể khác theo vùng. | Kiểm tra số mẫu, nguồn, thời gian và biến gây nhiễu trước khi diễn giải. |
| Một cột gần như tách hoàn toàn nhãn. | Có thể là tín hiệu mạnh hoặc rò rỉ nhãn. | Kiểm tra thời điểm phát sinh và quy trình tạo cột. |

Không chuyển trực tiếp mọi phát hiện EDA thành quyết định loại/giữ cột. Một đặc trưng có thể hữu ích trong mô hình dù tương quan đơn biến thấp; một đặc trưng có tương quan cao có thể không sử dụng được vì chưa sẵn có khi dự đoán.

## 7. Đo liên hệ bổ sung: mutual information và kiểm định thống kê

### 7.1. Mutual information

**Mutual information (MI)** đo lượng thông tin thống kê mà một biến cung cấp về biến khác. Với hai biến rời rạc:

\[
I(X;Y)=\sum_{x,y}p(x,y)
\log\frac{p(x,y)}{p(x)p(y)}.
\]

MI bằng 0 khi X và Y độc lập theo phân phối được xét; giá trị lớn hơn thể hiện phụ thuộc mạnh hơn theo thước đo này. Khác Pearson, MI có thể phát hiện một số quan hệ phi tuyến. Tuy nhiên:

- MI không có dấu dương/âm, không nói quan hệ tăng hay giảm.
- Ước lượng MI từ mẫu hữu hạn có sai số và phụ thuộc cách ước lượng.
- Đặc trưng phân loại có nhiều giá trị hiếm cần cẩn trọng vì MI có thể bị ảnh hưởng bởi số mức và cỡ mẫu.
- MI cao không chứng minh nhân quả và không bảo đảm đặc trưng có sẵn đúng thời điểm.

Trong scikit-learn, `mutual_info_classif` và `mutual_info_regression` có thể dùng để sàng lọc đơn biến trên tập train. Kết quả là gợi ý, không phải bảng xếp hạng cuối cùng cho mọi mô hình.

### 7.2. Khi nào cần kiểm định thống kê?

EDA thường bắt đầu bằng mô tả. Nếu cần kiểm định giả thuyết, hãy định nghĩa trước:

- Giả thuyết không và giả thuyết thay thế.
- Đơn vị độc lập và cách lấy mẫu.
- Thước đo hiệu ứng cần quan tâm, không chỉ p-value.
- Số phép kiểm định đã thực hiện và cách kiểm soát nhiều so sánh.
- Ý nghĩa thực tế của chênh lệch.

Một p-value nhỏ không đo độ lớn tác động, không phải xác suất giả thuyết không đúng và không chứng minh nhân quả. Với mẫu rất lớn, khác biệt rất nhỏ cũng có thể có p-value nhỏ; với mẫu nhỏ, khác biệt quan trọng có thể chưa đủ bằng chứng thống kê.

## 8. Từ EDA đến xây dựng đặc trưng và so sánh mô hình

### 8.1. Tạo đặc trưng có giả thuyết

Nếu biểu đồ gợi ý quan hệ phi tuyến, có thể thử:

- Biến đổi log cho biến dương lệch phải, nếu phù hợp với ý nghĩa và xử lý giá trị 0/âm rõ ràng.
- Nhóm khoảng theo miền nghiệp vụ, tránh chia bin quá chi tiết.
- Đặc trưng tương tác như `tenure_months × visits_7d`, nếu có lý do rằng tác động của lượt truy cập phụ thuộc thời gian sử dụng.
- Tỷ lệ hoặc tốc độ thay đổi, với cửa sổ thời gian xác định và không dùng thông tin tương lai.
- Mã hóa biến phân loại bằng one-hot hoặc cách phù hợp với mô hình.

Mọi lựa chọn được gợi ý từ EDA cần được đánh giá bằng validation/cross-validation. Một mô hình cây có thể tự học một số ngưỡng và tương tác; hồi quy tuyến tính/logistic thường cần biểu diễn đặc trưng thích hợp hơn để mô tả quan hệ phi tuyến.

### 8.2. Kiểm tra đặc trưng bằng mô hình baseline

Một quy trình gọn:

1. Chốt grain, nhãn và thời điểm sẵn có của dữ liệu.
2. Chia train/validation/test phù hợp theo thời gian hoặc nhóm.
3. EDA trên train để hình thành giả thuyết.
4. Xây pipeline tiền xử lý và baseline đơn giản.
5. So sánh từng thay đổi đặc trưng bằng cùng split và metric.
6. Phân tích sai số theo nhóm/thời gian, kiểm tra calibration hoặc lỗi dự đoán khi cần.
7. Chốt mô hình, rồi đánh giá test một lần theo kế hoạch.

Không nên chọn đặc trưng chỉ vì nó có hệ số tương quan lớn nhất với nhãn. Mô hình đa biến có thể cần tổ hợp đặc trưng, trong khi một biến đơn lẻ có thể mang tín hiệu giả do biến gây nhiễu.

### 8.3. Phân tích sai số quay lại EDA

Sau huấn luyện, hãy khám phá:

- False positive và false negative có tập trung ở nhóm hoặc thời kỳ nào?
- Sai số hồi quy có tăng theo mức dự đoán hoặc theo phân khúc không?
- Tỷ lệ thiếu của đặc trưng ở mẫu dự đoán mới có khác train không?
- Quan hệ đặc trưng–nhãn có thay đổi theo thời gian không?
- Mô hình có dựa quá nhiều vào một biến nhạy cảm với quy trình thu thập không?

EDA không kết thúc sau khi huấn luyện; nó trở thành công cụ chẩn đoán dữ liệu và hành vi mô hình. Tuy nhiên, nếu dùng tập test để liên tục sửa mô hình, cần một tập đánh giá mới độc lập cho lần đánh giá cuối tiếp theo.

## 9. Các lỗi diễn giải và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ xem Pearson | Bỏ sót quan hệ phi tuyến hoặc theo nhóm. | Kết hợp scatter, Spearman, phân nhóm và MI khi phù hợp. |
| Tương quan cao = nhân quả | Đưa ra giải thích hoặc can thiệp không có căn cứ. | Dùng ngôn ngữ “liên hệ”, thiết kế nghiên cứu nhân quả khi cần. |
| Tỷ lệ nhóm nhỏ được xem như sự thật chắc chắn | Đánh giá quá mức một phân khúc ít mẫu. | Báo số lượng, độ bất định và theo dõi thêm dữ liệu. |
| Gộp nhiều bảng trước khi kiểm tra grain | Nhân dòng, làm sai tỷ lệ và số đếm. | Tổng hợp về cùng grain trước JOIN; kiểm tra khóa và số dòng. |
| Dùng giá trị hiện tại cho snapshot quá khứ | Rò rỉ thông tin tương lai. | Dùng lịch sử theo thời gian hiệu lực và thời gian ghi nhận. |
| Chọn đặc trưng dựa trên test | Test bị nhiễm quyết định phát triển. | Dùng train/validation; giữ test khóa đến cuối. |
| Thử quá nhiều quan hệ rồi chỉ báo kết quả đẹp | Tăng nguy cơ phát hiện ngẫu nhiên. | Ghi giả thuyết trước, báo cả phép thử, kiểm soát multiple comparisons. |
| Tự động xóa ngoại lệ | Mất các tình huống hiếm nhưng quan trọng. | Kiểm tra nguồn và ý nghĩa nghiệp vụ trước khi xử lý. |
| Nhầm giá trị thiếu với số 0 | Sai ý nghĩa đặc trưng và tỷ lệ. | Xác định lý do thiếu; mã hóa missing riêng nếu cần. |
| Xem EDA là bằng chứng mô hình chắc chắn tốt | Kết quả không tái lập ở dữ liệu mới. | Xác nhận bằng validation/test và theo dõi sau triển khai. |

## 10. Bài tập tự luyện

### Đề bài

**Bài 1 — Đọc histogram.** Nhóm nhãn 1 có histogram lượt truy cập tập trung ở giá trị thấp hơn nhóm nhãn 0. Hãy nêu một kết luận mô tả hợp lệ và hai kết luận không thể khẳng định chỉ từ hình này.

**Bài 2 — Chọn thước đo.** Hai đặc trưng số có Pearson gần 0 nhưng scatterplot có dạng chữ U. Vì sao Pearson không phản ánh tốt quan hệ này? Nên xem thêm gì?

**Bài 3 — Biến phân loại.** Một kênh có 60% nhãn dương trên 5 mẫu; kênh khác có 35% trên 1.000 mẫu. Có thể kết luận kênh đầu rủi ro hơn không? Cần thêm thông tin nào?

**Bài 4 — Đọc tương quan giữa đặc trưng.** Hai cột đo gần như cùng một đại lượng có Pearson 0,98. Hãy nêu một rủi ro với hồi quy tuyến tính và một lý do chưa nên xóa ngay một cột.

**Bài 5 — Rò rỉ nhãn.** Mô hình đạt điểm rất cao khi dùng cột `closure_reason`, nhưng cột này chỉ được ghi sau khi tài khoản đóng. Có nên giữ cột không? Vì sao?

**Bài 6 — Nghịch lý Simpson.** Một kênh có tỷ lệ thành công cao hơn trong từng nhóm độ khó nhưng tỷ lệ tổng thể thấp hơn. Hãy giải thích vai trò của phân bổ số mẫu giữa các nhóm.

**Bài 7 — Chia tập dữ liệu.** Mỗi tài khoản có 12 snapshot tháng. Mục tiêu là dự đoán cho các tháng tương lai. Vì sao chia ngẫu nhiên từng dòng có thể lạc quan? Nêu cách chia phù hợp.

**Bài 8 — Từ EDA đến mô hình.** EDA gợi ý số phiếu hỗ trợ liên hệ phi tuyến với nhãn. Hãy đề xuất hai cách biểu diễn đặc trưng và cách kiểm tra chúng có cải thiện mô hình thật hay không.

### Gợi ý đối chiếu

1. Có thể nói “trong mẫu đang xét, phân phối lượt truy cập của nhóm nhãn 1 tập trung ở mức thấp hơn”. Không thể kết luận lượt truy cập thấp **gây ra** rời dịch vụ; cũng không thể nói mọi khách truy cập ít đều sẽ rời.
2. Pearson đo tuyến tính nên các nhánh tăng/giảm của chữ U có thể triệt tiêu nhau. Xem scatter, Spearman (nếu quan hệ đơn điệu ở miền con), bin theo miền và thử đặc trưng phi tuyến trên train.
3. Chưa đủ. Nhóm 5 mẫu rất nhỏ; cần số dương/âm, khoảng bất định, cách lấy mẫu, phân bố thời gian và kiểm tra trên dữ liệu mới.
4. Hệ số hồi quy có thể không ổn định, sai số chuẩn tăng và khó diễn giải riêng từng biến. Nhưng hai cột có thể khác về thời điểm, chất lượng, ý nghĩa nghiệp vụ hoặc độ sẵn có; cần hiểu nguồn và thử ablation trên validation trước khi bỏ.
5. Không dùng nếu mục tiêu là dự đoán trước khi tài khoản đóng, vì đây là thông tin tương lai/được tạo sau sự kiện và gây leakage. Chỉ có thể dùng cho nhiệm vụ khác nếu thời điểm dự đoán thực sự sau khi cột đã có.
6. Nhóm có trọng số khác nhau trong tổng hợp. Kênh nhận nhiều trường hợp khó có thể có tỷ lệ tổng thấp dù trong mỗi nhóm nó tốt hơn; cần báo kết quả theo tầng và mô tả phân bổ mẫu, không chỉ tỷ lệ chung.
7. Snapshot của cùng tài khoản tương quan và có thể xuất hiện ở cả train/test; nhãn 30 ngày chồng lấn. Chia theo mốc thời gian, bảo đảm nhãn train đã trưởng thành và cân nhắc gap/embargo phù hợp.
8. Có thể thử `log1p(tickets_30d)`, spline/bin theo ngưỡng nghiệp vụ hoặc đặc trưng tương tác với thời gian sử dụng. So sánh từng thay đổi trong pipeline trên cùng validation/cross-validation, cùng metric và baseline; chỉ đánh giá test sau khi chốt.

## Ghi nhớ

- **Quan hệ đặc trưng–nhãn** phải được xem theo loại nhãn, kiểu biến, phân phối, cỡ mẫu và thời điểm dữ liệu có sẵn.
- **Quan hệ giữa đặc trưng** có thể là tuyến tính, đơn điệu, phi tuyến, phân loại hoặc tương tác; Pearson không mô tả hết mọi dạng.
- **Tương quan không chứng minh nhân quả**; phân tầng và kiểm tra biến gây nhiễu giúp tránh kết luận sai như nghịch lý Simpson.
- **Tín hiệu mạnh có thể là rò rỉ** nếu đặc trưng xuất hiện sau thời điểm dự đoán. Đúng grain và point-in-time correctness quan trọng hơn một heatmap đẹp.
- EDA tạo giả thuyết; **validation/cross-validation kiểm chứng lựa chọn**, test giữ độc lập cho đánh giá cuối. Phân tích sai số và dữ liệu mới giúp đánh giá khả năng khái quát hóa.
