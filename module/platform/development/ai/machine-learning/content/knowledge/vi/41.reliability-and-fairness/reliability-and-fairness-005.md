# Đo độ phủ, độ rộng khoảng và kích thước tập nhãn rồi kiểm tra ảnh hưởng khi dữ liệu vi phạm giả định hoán đổi được

## 1. Vì sao cần đo đồng thời độ phủ và độ rộng?

Một hệ thống dự báo thời gian giao hàng đưa ra khoảng dự đoán từ 2 đến 5 ngày. Khoảng này chứa thời gian giao hàng thực tế của 94% đơn hàng trong tập đánh giá. Nếu mục tiêu coverage là 90%, kết quả có vẻ tốt. Nhưng nếu khoảng dự đoán rộng từ 2 đến 20 ngày thì coverage cao không còn hữu ích cho việc lập kế hoạch.

Trong phân loại, một hệ thống có thể trả về tập nhãn gồm nhiều lớp có thể xảy ra. Nếu tập nhãn chứa gần như tất cả lớp, coverage dễ cao nhưng người dùng khó ra quyết định. Một tập nhãn nhỏ hơn hữu ích hơn, miễn là vẫn chứa nhãn đúng với tần suất mục tiêu.

Đây là bài toán cốt lõi của **conformal prediction**: tạo khoảng dự đoán hoặc tập nhãn có một mức bảo đảm coverage dưới các giả định xác định, đồng thời giữ khoảng/tập đủ hẹp để có giá trị sử dụng.

Ba đại lượng cần được đọc cùng nhau:

- **Coverage (độ phủ):** tỷ lệ kết quả thực tế nằm trong khoảng hoặc tập dự đoán.
- **Interval width (độ rộng khoảng):** mức rộng trung bình của khoảng dự đoán trong regression.
- **Prediction set size (kích thước tập nhãn dự đoán):** số nhãn trung bình được trả về cho mỗi quan sát trong classification.

Coverage cao nhưng khoảng quá rộng hoặc tập nhãn quá lớn có thể không hữu ích. Ngược lại, khoảng hẹp và tập nhãn nhỏ nhưng coverage thấp có thể tạo cảm giác chắc chắn sai. Vì vậy, đánh giá cần xem trade-off giữa độ tin cậy và mức độ thông tin.

Conformal prediction thường dựa trên giả định **exchangeability (hoán đổi được)** giữa các điểm calibration và điểm tương lai. Khi dữ liệu có drift, phụ thuộc thời gian, thay đổi cơ cấu nhóm hoặc cơ chế chọn mẫu, giả định này có thể bị vi phạm. Khi đó, coverage được bảo đảm trong điều kiện chuẩn không còn tự động áp dụng cho dữ liệu production.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này nối đánh giá mô hình với độ tin cậy và công bằng: đo coverage, độ rộng/kích thước dự đoán, kiểm tra theo nhóm và nhận diện ảnh hưởng khi dữ liệu không còn hoán đổi được.

Sau bài học, người học có thể:

1. Giải thích conformal prediction, calibration set và giả định exchangeability.
2. Phân biệt prediction interval trong regression với prediction set trong classification.
3. Tính empirical coverage, average interval width và average prediction set size.
4. Hiểu công thức quantile hữu hạn mẫu và vai trò của kích thước calibration set.
5. Phân biệt marginal coverage với conditional và group-wise coverage.
6. Phân tích trade-off giữa coverage và độ rộng/kích thước dự đoán.
7. Đánh giá coverage và kích thước dự đoán theo nhóm để tìm khoảng cách hiệu năng.
8. Nhận diện covariate shift, label shift, concept drift, temporal dependence và selection bias.
9. Chẩn đoán dấu hiệu exchangeability bị vi phạm qua dữ liệu và kết quả theo thời gian.
10. Chọn cách phản ứng phù hợp, hiểu giới hạn của weighted, block và adaptive conformal.
11. Triển khai split conformal cho regression và classification bằng Python.
12. Báo cáo kết quả cùng giả định, kích thước mẫu và giới hạn bảo đảm.

## 2. Conformal prediction là gì?

### 2.1. Dự đoán một giá trị và dự đoán một tập giá trị

Một mô hình regression thông thường trả về một giá trị:

**ŷ = f(x)**.

Một mô hình classification thông thường trả về một nhãn:

**ŷ = argmaxₖ p̂(y=k | x)**.

Conformal prediction mở rộng đầu ra thành một tập có khả năng chứa kết quả thực tế:

- Regression: khoảng dự đoán **C(x) = [L(x), U(x)]**.
- Classification: tập nhãn dự đoán **C(x) ⊆ {1, 2, …, K}**.

Đầu ra không chỉ trả lời “giá trị nào có vẻ đúng?” mà còn “những giá trị nào vẫn cần được xem là có thể xảy ra để đạt mức coverage mục tiêu?”.

### 2.2. Mức miscoverage và coverage mục tiêu

Gọi α là mức miscoverage được chọn trước, với 0 < α < 1.

Coverage mục tiêu:

**1 − α**.

Ví dụ:
- α = 0,10 tương ứng coverage mục tiêu 90%.
- α = 0,05 tương ứng coverage mục tiêu 95%.
- α = 0,01 tương ứng coverage mục tiêu 99%.

α nhỏ hơn thường tạo khoảng rộng hơn hoặc tập nhãn lớn hơn. Không thể yêu cầu coverage cao hơn mà luôn giữ nguyên độ rộng/kích thước trong mọi bài toán.

### 2.3. Marginal coverage

Dưới giả định exchangeability và quy trình conformal phù hợp, bảo đảm chuẩn có dạng:

**P(Y_new ∈ C(X_new)) ≥ 1 − α**.

Đây là **marginal coverage**: xác suất được tính trên phân phối chung của các quan sát, feature và outcome.

Bảo đảm này không nói rằng:
- Mọi cá nhân đều có coverage ít nhất 90%.
- Mọi nhóm dân số đều có coverage ít nhất 90%.
- Mọi vùng feature space đều có coverage giống nhau.
- Coverage sẽ tiếp tục đúng khi phân phối dữ liệu thay đổi.

Cần phân biệt rõ bảo đảm trung bình trên population với bảo đảm có điều kiện cho từng nhóm hoặc từng giá trị X.

Trong split conformal cơ bản, khi cố định proper training set, calibration observations và điểm tương lai cần exchangeable. Bảo đảm xác suất lấy trung bình theo tính ngẫu nhiên của calibration set và điểm tương lai. Nó không bảo đảm rằng mọi calibration set đã quan sát đều cho coverage chính xác, cũng không bảo đảm cho từng giá trị x cố định.

### 2.4. Conformal prediction không phải confidence interval của tham số

Confidence interval thường mô tả bất định của một tham số hoặc đại lượng tổng hợp, ví dụ trung bình population. Prediction interval hoặc prediction set của conformal mô tả vùng có khả năng chứa một outcome tương lai riêng lẻ.

Hai khái niệm trả lời câu hỏi khác nhau. Không nên gọi prediction interval cho một quan sát là confidence interval của trung bình.

## 3. Quy trình Split Conformal

### 3.1. Chia dữ liệu thành ba phần

Split conformal sử dụng ba phần dữ liệu:

1. **Training set:** huấn luyện mô hình dự đoán.
2. **Calibration set:** tính nonconformity scores và chọn quantile.
3. **Test set:** đánh giá coverage, width hoặc set size trên dữ liệu chưa dùng trong hai bước trước.

Sơ đồ:

<pre>
Toàn bộ dữ liệu
      |
      +-------------------+--------------------+
      |                   |                    |
   Training            Calibration             Test
      |                   |                    |
 Fit model            Tính scores           Dự đoán outcome
      |                   |                    |
      |              Chọn quantile q            |
      |                   |                    |
      +------------ Tạo khoảng/tập ------------+
                          |
                  Đo coverage và size
</pre>

Mô hình phải được fit trước khi tính calibration scores. Không dùng calibration set để huấn luyện lại mô hình trong split conformal cơ bản.

### 3.2. Vì sao cần calibration set riêng?

Calibration set cung cấp phân phối thực nghiệm của mức sai lệch giữa dự đoán và outcome. Quantile từ tập này được dùng để mở rộng dự đoán của mô hình thành khoảng hoặc tập nhãn.

Nếu mô hình được fit trên calibration set, điểm calibration không còn đóng vai trò như các điểm tương lai exchangeable độc lập với mô hình đã cố định theo cách mà lập luận split conformal yêu cầu.

### 3.3. Test set có vai trò gì?

Test set dùng để kiểm tra:
- Coverage thực nghiệm.
- Độ rộng khoảng trung bình và phân phối độ rộng.
- Kích thước tập nhãn trung bình.
- Coverage theo nhóm.
- Tỷ lệ khoảng/tập không hữu ích.
- Mức thay đổi theo thời gian.

Không dùng test để điều chỉnh quantile, chọn model, chọn feature hoặc liên tục thử alpha rồi báo kết quả tốt nhất. Nếu làm vậy, test trở thành dữ liệu phát triển.

### 3.4. Tỷ lệ chia dữ liệu

Không có một tỷ lệ duy nhất. Một cách chia minh họa:
- 60% training.
- 20% calibration.
- 20% test.

Với dataset nhỏ, calibration set quá nhỏ làm quantile thô và khoảng có thể rất rộng. Cần cân bằng giữa dữ liệu dùng fit mô hình và dữ liệu dùng hiệu chỉnh coverage.

## 4. Nonconformity score và quantile

### 4.1. Nonconformity score

Nonconformity score đo mức độ một quan sát không phù hợp với mô hình hoặc quy tắc dự đoán.

Score càng lớn thường biểu thị quan sát càng khó được mô hình giải thích hoặc dự đoán chính xác.

Cách định nghĩa score phụ thuộc task:
- Regression: trị tuyệt đối residual.
- Classification: 1 trừ xác suất mô hình gán cho nhãn thật.
- Một số phương pháp dùng normalized residual hoặc score thích nghi khác.

### 4.2. Calibration scores

Giả sử calibration set có n quan sát. Sau khi mô hình đã fit, tính score:

**sᵢ = A(xᵢ, yᵢ), i = 1, …, n**.

Sắp xếp scores tăng dần:

**s₍₁₎ ≤ s₍₂₎ ≤ … ≤ s₍ₙ₎**.

Với mức miscoverage α, chỉ số quantile hữu hạn mẫu:

**k = ceil((n + 1)(1 − α))**.

Quantile conformal:

**q = s₍ₖ₎**, nếu k ≤ n.

Nếu k > n, quy ước q = +∞ để giữ bảo đảm hữu hạn mẫu. Trong trường hợp này, khoảng hoặc tập dự đoán có thể trở nên rất rộng hoặc chứa mọi nhãn; đây là dấu hiệu calibration set quá nhỏ so với mức coverage yêu cầu.

### 4.3. Vì sao dùng n + 1?

Calibration scores có n giá trị, nhưng ta cần bảo đảm cho một điểm mới thứ n+1. Dưới exchangeability, thứ hạng của score điểm mới trong n+1 scores là đối xứng. Việc dùng chỉ số ceil((n+1)(1−α)) tạo một quantile bảo thủ để xác suất score mới không vượt quantile đạt ít nhất 1−α.

Đây là nguồn gốc của bảo đảm coverage hữu hạn mẫu trong split conformal cơ bản.

### 4.4. Kích thước calibration set giới hạn độ phân giải

Quantile chỉ có thể chọn giữa các order statistics quan sát được. Bước phân giải xấp xỉ 1/(n+1).

Với α = 0,10:
- n = 9: k = ceil(10×0,9) = 9, quantile là score lớn nhất.
- n = 8: k = ceil(9×0,9) = 9 > 8, nên q = +∞ theo quy tắc bảo đảm.

Vì vậy, nếu muốn coverage cao hoặc calibration theo từng nhóm nhỏ, cần đủ dữ liệu calibration. Không thể tạo độ phân giải thống kê chỉ bằng cách nhân bản các dòng.

### 4.5. Ties và quy ước quantile

Khi nhiều scores bằng nhau, quy tắc order statistic bảo thủ vẫn giữ coverage tối thiểu. Một số triển khai có thể dùng randomized tie-breaking để đạt mức coverage gần chính xác hơn, nhưng phải ghi rõ phương pháp. Không nên thay công thức conformal bằng một quantile mặc định của NumPy mà bỏ qua hiệu chỉnh n+1.

## 5. Đo coverage cho regression

### 5.1. Absolute residual score

Với mô hình dự đoán điểm f̂(x), calibration score:

**sᵢ = |yᵢ − f̂(xᵢ)|**.

Sau khi tính quantile q, khoảng dự đoán conformal:

**C(x) = [f̂(x) − q, f̂(x) + q]**.

Khoảng này mở rộng dự đoán điểm bằng một biên sai số lấy từ calibration residuals.

### 5.2. Empirical coverage

Với m quan sát test:

**Coverage = (1/m) Σᵢ 1{L(xᵢ) ≤ yᵢ ≤ U(xᵢ)}**.

Trong đó 1{·} bằng 1 nếu outcome nằm trong khoảng, ngược lại bằng 0.

Ví dụ 920 trong 1.000 outcome nằm trong khoảng:

**Coverage = 920/1.000 = 92%**.

Nếu target coverage là 90%, empirical coverage trên mẫu test là 92%. Kết quả này phù hợp với mục tiêu trong lần đánh giá, nhưng không có nghĩa mọi test set tương lai đều phải đạt ít nhất 90%.

### 5.3. Average interval width

Độ rộng khoảng của quan sát i:

**Wᵢ = U(xᵢ) − L(xᵢ)**.

Độ rộng trung bình:

**Average Width = (1/m) Σᵢ Wᵢ**.

Nên báo thêm:
- Median width.
- Phân vị 90% hoặc 95% của width.
- Width theo nhóm.
- Width theo vùng giá trị dự đoán.
- Tỷ lệ khoảng rộng vượt ngưỡng sử dụng.

Average width thấp hơn thường hữu ích hơn nếu coverage tương đương. Tuy nhiên, so sánh width giữa các target có đơn vị khác nhau cần chuẩn hóa hoặc giải thích scale.

### 5.4. Coverage và width phải được đọc cùng nhau

| Mô hình | Coverage mục tiêu | Coverage test | Average width |
| --- | ---: | ---: | ---: |
| A | 90% | 91% | 4,2 ngày |
| B | 90% | 98% | 12,5 ngày |
| C | 90% | 82% | 2,1 ngày |

- A đạt coverage gần mục tiêu với khoảng tương đối hẹp.
- B phủ nhiều hơn nhưng khoảng có thể quá rộng cho vận hành.
- C có khoảng hẹp nhưng bỏ sót quá nhiều outcome.

Không nên chọn mô hình chỉ vì coverage cao nhất hoặc width thấp nhất.

### 5.5. Hạn chế của symmetric interval

Khoảng f̂(x) ± q có cùng độ rộng ở mọi x. Nếu sai số tăng theo mức dự đoán hoặc một số vùng feature khó hơn, khoảng này có thể:
- Quá rộng ở vùng dễ.
- Quá hẹp ở vùng khó.
- Đạt marginal coverage nhưng coverage cục bộ kém.

Có thể dùng normalized scores, quantile regression hoặc conformalized quantile regression để tạo khoảng thích nghi theo x. Các phương pháp này vẫn cần calibration hợp lệ và không tự động bảo đảm conditional coverage chính xác cho mọi x.

## 6. Đo coverage và kích thước tập nhãn cho classification

### 6.1. Nonconformity score theo xác suất nhãn thật

Với classifier tạo xác suất p̂(y=k|x), một score đơn giản:

**sᵢ = 1 − p̂(yᵢ | xᵢ)**.

Nếu mô hình gán xác suất cao cho nhãn thật, score nhỏ. Nếu mô hình gán xác suất thấp cho nhãn thật, score lớn.

Tính quantile q trên calibration scores. Tập nhãn cho một x mới:

**C(x) = {k : 1 − p̂(k|x) ≤ q}**.

Tập nhãn có thể chứa một hoặc nhiều class. Nếu score của mọi class đều vượt q, tập có thể rỗng; cần theo dõi tỷ lệ empty set và quy tắc xử lý trong sản phẩm.

### 6.2. Empirical set coverage

Với test gồm m quan sát:

**Coverage = (1/m) Σᵢ 1{yᵢ ∈ C(xᵢ)}**.

Ví dụ 940 trong 1.000 nhãn thật nằm trong prediction set:

**Coverage = 94%**.

### 6.3. Average prediction set size

Kích thước tập nhãn cho quan sát i:

**Kᵢ = |C(xᵢ)|**.

Kích thước trung bình:

**Average Set Size = (1/m) Σᵢ |C(xᵢ)|**.

Nếu có 4 lớp:
- Set size = 1: mô hình đưa ra một nhãn duy nhất.
- Set size = 2: còn hai nhãn có thể.
- Set size = 4: mô hình chưa loại được lớp nào.

Average set size thấp thường hữu ích hơn khi coverage tương đương.

### 6.4. Các tỷ lệ cần báo thêm

Bên cạnh average set size, nên đo:
- **Singleton rate:** tỷ lệ tập có đúng một nhãn.
- **Empty-set rate:** tỷ lệ tập rỗng.
- **Full-set rate:** tỷ lệ tập chứa toàn bộ lớp.
- Median và quantile của set size.
- Coverage theo từng class.
- Set size theo từng nhóm hoặc segment.

Một average set size bằng 1,4 có thể che giấu việc một nhóm có gần như toàn bộ singleton còn nhóm khác thường nhận tập chứa tất cả class.

### 6.5. Coverage không đồng nghĩa top-1 accuracy

Classifier top-1 luôn trả về một nhãn. Conformal classifier trả về một tập nhãn và được đánh giá xem nhãn thật có nằm trong tập hay không.

Một prediction set có coverage 90% không có nghĩa top-1 accuracy là 90%. Tập nhãn có thể chứa nhiều class, giúp coverage cao hơn nhưng giảm độ cụ thể.

## 7. Marginal coverage, conditional coverage và group coverage

### 7.1. Marginal coverage

Bảo đảm conformal chuẩn là coverage trung bình trên phân phối joint của X và Y:

**P(Y ∈ C(X)) ≥ 1 − α**.

Mức coverage có thể đạt được bằng cách bù trừ giữa các vùng:
- Nhóm A có coverage 98%.
- Nhóm B có coverage 82%.
- Toàn bộ population vẫn đạt 90%.

Điều này có thể che giấu một nhóm thường xuyên nhận dự đoán sai.

### 7.2. Conditional coverage

Conditional coverage mong muốn:

**P(Y ∈ C(X) | X = x) ≥ 1 − α**

cho mọi x.

Trong bài toán tổng quát, không thể đồng thời có bảo đảm distribution-free hữu ích cho mọi x và khoảng/tập luôn ngắn. Đây là giới hạn cơ bản, không phải một lỗi riêng của thư viện conformal.

### 7.3. Group-wise coverage

Với nhóm G=g:

**Coverage_g = P(Y ∈ C(X) | G = g)**.

Đo theo nhóm có thể phát hiện:
- Một nhóm có coverage thấp hơn đáng kể.
- Một nhóm nhận khoảng rộng hơn.
- Một nhóm thường nhận prediction set lớn.
- Một nhóm có nhiều empty set hoặc full set.

Nên báo cả coverage và độ rộng/kích thước theo nhóm. Coverage tương đương nhưng một nhóm phải nhận khoảng rộng hơn nhiều vẫn có thể tạo trải nghiệm hoặc chi phí khác biệt.

### 7.4. Coverage gap

Có thể định nghĩa khoảng cách giữa nhóm:

**Coverage Gap = max_g Coverage_g − min_g Coverage_g**.

Gap lớn là tín hiệu cần điều tra. Cần báo số lượng quan sát của mỗi nhóm và bất định thống kê; một nhóm rất nhỏ có thể có coverage thực nghiệm dao động mạnh.

### 7.5. Mondrian hoặc group-conditional conformal

Một cách tiếp cận là phân nhóm trước, sau đó tính calibration quantile riêng cho từng nhóm. Nếu calibration observations và future observations exchangeable trong từng nhóm, cách này có thể tạo marginal coverage riêng theo nhóm.

Đổi lại:
- Mỗi nhóm cần đủ calibration samples.
- Quantile nhóm nhỏ rất thô hoặc có thể vô hạn.
- Khoảng/tập giữa các nhóm có thể có kích thước khác nhau.
- Chọn nhóm quá chi tiết làm giảm dữ liệu calibration.

Không nên tuyên bố công bằng chỉ vì coverage trung bình toàn bộ đạt mục tiêu. Cần xác định fairness criterion phù hợp và xem trade-off.

## 8. Đo độ tin cậy theo thời gian và nhóm

### 8.1. Rolling coverage

Trong production, tính coverage theo cửa sổ thời gian:
- Theo ngày.
- Theo tuần.
- Theo tháng.
- Theo cohort thời điểm đăng ký.
- Theo thời điểm phát sinh outcome.

Rolling coverage giúp phát hiện coverage giảm sau một lần thay đổi dữ liệu hoặc quy trình.

### 8.2. Delayed labels

Nhiều outcome chỉ được biết sau một khoảng thời gian:
- Default có thể cần nhiều tháng.
- Churn cần thời gian quan sát.
- Return/refund xuất hiện sau mua hàng.
- Chất lượng chẩn đoán có thể cần xác nhận sau.

Không được coi outcome chưa trưởng thành là một nhãn âm tính hoặc xem coverage trên những mẫu thiếu nhãn như coverage thật. Cần xác định label maturity và báo tỷ lệ mẫu đã có nhãn.

### 8.3. Coverage và width theo segment

Một báo cáo hữu ích có thể bao gồm:

| Segment | Số mẫu | Coverage | Avg width / set size |
| --- | ---: | ---: | ---: |
| Nhóm A | 1.200 | 93% | 4,1 |
| Nhóm B | 850 | 88% | 5,7 |
| Nhóm C | 90 | 79% | 8,2 |

Ví dụ này chỉ minh họa cách báo cáo. Với nhóm C nhỏ, cần khoảng tin cậy hoặc kiểm định phù hợp trước khi kết luận khoảng cách có tính hệ thống.

### 8.4. Không chỉ nhìn giá trị trung bình

Nên kiểm tra phân phối:
- Width p50/p90/p95.
- Set size 1, 2, …, K.
- Coverage theo decile của prediction score.
- Coverage theo mức độ khó hoặc vùng feature.
- Coverage theo nguồn dữ liệu và thời gian.

Mean có thể che giấu một nhóm nhỏ nhận dự đoán rất rộng hoặc coverage thấp.

## 9. Giả định Exchangeability

### 9.1. Định nghĩa trực giác

Một dãy biến ngẫu nhiên là exchangeable nếu phân phối chung không thay đổi khi hoán vị thứ tự các quan sát.

Nói đơn giản, trước khi quan sát dữ liệu, việc gọi một mẫu là “mẫu thứ nhất” hay “mẫu thứ mười” không làm thay đổi phân phối chung của dãy.

Các mẫu i.i.d. cùng phân phối là một trường hợp đủ để có exchangeability, nhưng exchangeability rộng hơn độc lập cùng phân phối.

### 9.2. Vai trò trong conformal prediction

Trong split conformal cơ bản:
- Mô hình được fit trên proper training set.
- Calibration scores được tính từ các quan sát calibration.
- Score của quan sát tương lai cần exchangeable với calibration scores khi mô hình đã cố định.

Nhờ tính đối xứng của thứ hạng, quantile calibration tạo bảo đảm marginal coverage hữu hạn mẫu.

### 9.3. Exchangeability không có nghĩa mọi feature giống nhau

Các quan sát có thể có feature rất khác nhau mà vẫn exchangeable. Điều quan trọng là quy trình sinh các cặp (X,Y) có đối xứng theo thứ tự.

Ngược lại, dữ liệu có vẻ tương tự về thống kê tổng thể nhưng nếu thứ tự thời gian hoặc cơ chế chọn mẫu tạo ra phụ thuộc có hệ thống, exchangeability có thể không còn phù hợp.

### 9.4. Điều kiện này không được kiểm chứng tuyệt đối bằng một phép test

Không có một kiểm định đơn giản nào chứng minh exchangeability đúng cho mọi dữ liệu. Có thể tìm dấu hiệu vi phạm:
- Drift trong feature.
- Drift trong label hoặc residual.
- Autocorrelation.
- Thay đổi tỷ lệ nhóm.
- Khác biệt calibration/test.
- Cơ chế lấy mẫu khác nhau.

Các kiểm tra này giúp đánh giá rủi ro, không chứng minh giả định đã được xác nhận.

## 10. Những cách dữ liệu có thể vi phạm Exchangeability

### 10.1. Covariate shift

Phân phối feature thay đổi:

**P_cal(X) ≠ P_test(X)**,

nhưng quan hệ outcome có điều kiện được giả định giữ nguyên:

**P_cal(Y|X) = P_test(Y|X)**.

Ví dụ mô hình dự báo nhu cầu được calibration trong mùa thấp điểm, nhưng production chuyển sang mùa cao điểm với nhiều giá trị feature chưa từng thấy.

### 10.2. Label shift

Phân phối nhãn thay đổi:

**P_cal(Y) ≠ P_test(Y)**,

trong khi giả định P(X|Y) giữ nguyên.

Ví dụ tỷ lệ giao dịch gian lận tăng theo một chiến dịch tấn công mới. Tỷ lệ positive thay đổi có thể ảnh hưởng coverage và kích thước tập nhãn.

### 10.3. Concept drift

Quan hệ giữa feature và outcome thay đổi:

**P_cal(Y|X) ≠ P_test(Y|X)**.

Ví dụ hành vi khách hàng thay đổi sau một chính sách giá mới; cùng một mẫu feature trước đây có thể dẫn đến outcome khác.

Concept drift thường làm hỏng các giả định mạnh hơn covariate shift. Reweighting chỉ theo X không thể tự sửa nếu quan hệ Y|X đã đổi.

### 10.4. Temporal dependence

Dữ liệu thời gian thường có:
- Autocorrelation.
- Seasonality.
- Trend.
- Sự kiện chung tác động đến nhiều quan sát.
- Cụm outcome theo ngày hoặc tuần.

Một calibration set ở quá khứ có thể không exchangeable với các điểm tương lai nếu có cấu trúc thời gian.

### 10.5. Group dependence

Nhiều dòng có thể đến từ cùng:
- Khách hàng.
- Bệnh nhân.
- Thiết bị.
- Cửa hàng.
- Bệnh viện.
- Vùng địa lý.

Các quan sát cùng group có thể phụ thuộc. Chia ngẫu nhiên từng dòng có thể đưa cùng một group vào calibration và test, làm đánh giá quá lạc quan cho mục tiêu dự đoán group mới.

### 10.6. Selection bias và missing labels

Calibration set có thể chỉ chứa các mẫu được chọn để gán nhãn. Ví dụ chỉ các giao dịch bị cảnh báo mới được điều tra, còn giao dịch không cảnh báo không có nhãn xác nhận.

Khi cơ chế có nhãn phụ thuộc vào model score hoặc hành động xử lý, tập calibration có thể không đại diện population cần dự đoán.

### 10.7. Delayed feedback và intervention

Mô hình có thể thay đổi hành động:
- Giao dịch bị chặn nên không quan sát được outcome nếu không chặn.
- Khách hàng nhận can thiệp nên hành vi thay đổi.
- Nhân viên review sửa kết quả trước khi outcome được ghi.
- Một số trường hợp được kiểm tra kỹ hơn các trường hợp khác.

Dữ liệu outcome sau can thiệp không nhất thiết phản ánh cùng cơ chế sinh dữ liệu trước đó. Cần mô tả rõ prediction target là outcome dưới policy nào.

## 11. Chẩn đoán Exchangeability bị vi phạm

### 11.1. So sánh feature distributions

So sánh calibration với production theo:
- Mean, median và quantile.
- Histogram/density.
- Tỷ lệ missing.
- Category frequencies.
- Population Stability Index (PSI).
- Kolmogorov–Smirnov statistic cho biến liên tục.
- Wasserstein distance.
- Classifier two-sample test.

Các chỉ số drift có thể báo thay đổi feature nhưng không trực tiếp cho biết coverage đã mất.

### 11.2. Theo dõi label và residual distributions

Khi nhãn đã trưởng thành, theo dõi:
- Prevalence.
- Residual mean và quantiles.
- Nonconformity score distribution.
- Tỷ lệ score vượt calibration quantile.
- Coverage rolling.
- Width/set size rolling.

Đây là những tín hiệu gần với conformal guarantee hơn feature drift đơn thuần.

### 11.3. Kiểm tra theo nhóm và thời gian

Báo coverage và size theo:
- Nhóm dân số có liên quan.
- Khu vực.
- Thiết bị.
- Nguồn dữ liệu.
- Cohort.
- Tuần/tháng.
- Prediction confidence hoặc risk band.

Một metric trung bình ổn định có thể che giấu coverage giảm trong nhóm mới hoặc thời kỳ gần đây.

### 11.4. Autocorrelation và block behavior

Với dữ liệu thời gian, kiểm tra:
- ACF/PACF của residual hoặc score.
- Run length của các lần miss liên tiếp.
- Coverage theo block thời gian.
- Sự thay đổi quanh sự kiện hoặc policy change.

Các quan sát sai liên tiếp có thể tạo rủi ro lớn hơn cùng một tỷ lệ miss phân tán ngẫu nhiên.

### 11.5. Không diễn giải drift test quá mức

- Không phát hiện drift không chứng minh exchangeability.
- Phát hiện drift không tự động chứng minh coverage đã hỏng.
- Drift có thể xảy ra ở feature không ảnh hưởng đến model.
- Label drift có thể chưa quan sát được do delayed labels.

Cần kết hợp distribution diagnostics, outcome monitoring và hiểu biết về quy trình tạo dữ liệu.

## 12. Ảnh hưởng của vi phạm giả định đến Coverage và Width

### 12.1. Coverage có thể thấp hơn mục tiêu

Nếu calibration scores không còn đại diện cho score của điểm tương lai, quantile q có thể quá thấp. Khi đó, nhiều outcome tương lai vượt khỏi khoảng hoặc nhãn thật nằm ngoài prediction set.

Ví dụ residuals tăng sau một thay đổi hệ thống nhưng q vẫn được lấy từ residuals cũ. Khoảng dự đoán không mở rộng kịp và coverage giảm.

### 12.2. Coverage có thể cao nhưng width cũng tăng

Một quy trình có thể phản ứng với drift bằng cách mở rộng khoảng hoặc tăng kích thước prediction set. Coverage được cải thiện nhưng thông tin đầu ra giảm.

Cần báo cả:
- Coverage.
- Average width/set size.
- Quantiles của width/set size.
- Tỷ lệ full set hoặc khoảng vượt giới hạn vận hành.

### 12.3. Marginal coverage có thể che giấu subgroup failure

Population thay đổi cơ cấu nhóm có thể làm coverage trung bình vẫn đạt mục tiêu trong khi một nhóm cụ thể có coverage thấp.

Ví dụ nhóm chiếm tỷ trọng lớn có coverage cao bù cho nhóm nhỏ có coverage thấp. Khi tỷ trọng nhóm thay đổi, coverage toàn cục có thể giảm.

### 12.4. Width có thể thay đổi theo phân phối

Ngay cả khi coverage giữ được, width có thể tăng vì population mới khó dự đoán hơn. Đó không nhất thiết là lỗi conformal; đó có thể là mức bất định thực tế cao hơn.

Cần phân biệt:
- Coverage calibration bị lệch.
- Độ khó của population tăng.
- Feature space thay đổi.
- Mô hình dự đoán điểm suy giảm.
- Calibration quantile không còn phù hợp.

### 12.5. Kết quả test cũ không bảo đảm tương lai

Một test set exchangeable với calibration có thể cho coverage tốt tại thời điểm đánh giá. Điều đó không bảo đảm coverage trong tháng sau nếu có drift, can thiệp hoặc thay đổi nguồn dữ liệu.

Coverage cần được giám sát liên tục khi hệ thống vận hành.

## 13. Kích thước Calibration Set và độ tin cậy thống kê

### 13.1. Calibration set nhỏ làm quantile thô

Với n calibration points, quantile chỉ có n order statistics. Khi n nhỏ:
- Mỗi điểm có ảnh hưởng lớn.
- Quantile có bước nhảy lớn.
- Khoảng có thể rất rộng.
- Prediction set có thể chứa nhiều nhãn.
- Coverage theo nhóm rất khó ước lượng.

### 13.2. Coverage thực nghiệm có bất định

Nếu test có m quan sát độc lập và coverage thật là p, empirical coverage là một tỷ lệ mẫu. Sai số chuẩn xấp xỉ:

**SE ≈ sqrt(p(1−p)/m)**.

Với m nhỏ, coverage 88% có thể chỉ khác 90% do biến động mẫu. Nên báo confidence interval cho coverage nếu cần so sánh nghiêm túc.

Nếu quan sát phụ thuộc theo group/time, công thức nhị thức độc lập này không phù hợp trực tiếp; cần bootstrap theo cluster/block hoặc phương pháp tương ứng.

### 13.3. Group calibration cần đủ mẫu

Khi tính quantile riêng cho từng nhóm, số calibration samples của mỗi nhóm giảm. Nhóm nhỏ có thể nhận quantile rất lớn hoặc vô hạn theo quy tắc finite-sample.

Không nên chia quá nhiều nhóm mà không kiểm tra support. Có thể:
- Gộp nhóm có ý nghĩa nghiệp vụ nếu hợp lệ.
- Thu thập thêm dữ liệu.
- Dùng hierarchical hoặc pooled calibration với giả định rõ.
- Báo coverage theo nhóm cùng kích thước mẫu và độ bất định.

### 13.4. Kích thước calibration không sửa được drift

Tăng n chỉ giúp quantile ước lượng ổn định hơn khi dữ liệu đại diện và exchangeable. Nếu calibration set lớn nhưng lỗi thời, quantile vẫn có thể không phù hợp với production hiện tại.

Dữ liệu mới, đại diện và được lấy theo quy trình phù hợp quan trọng hơn chỉ tăng số lượng.

## 14. Các phương pháp ứng phó khi Exchangeability không còn phù hợp

### 14.1. Recalibration bằng dữ liệu gần đây

Khi drift được phát hiện và có nhãn mới:
1. Thu thập calibration data gần thời điểm production.
2. Xác minh label maturity và chất lượng nhãn.
3. Chọn cửa sổ dữ liệu đại diện cho mục tiêu triển khai.
4. Tính lại nonconformity quantile.
5. Đánh giá trên một holdout mới.
6. Theo dõi coverage và width sau cập nhật.

Cần tránh dùng cùng một dữ liệu để vừa tính quantile vừa báo coverage cuối.

### 14.2. Sliding window

Dùng một cửa sổ calibration gần đây giúp thích nghi với drift dần dần. Tuy nhiên:
- Cửa sổ ngắn làm sample size nhỏ.
- Cửa sổ dài giữ dữ liệu cũ không còn đại diện.
- Chọn cửa sổ sau khi xem test có thể tạo selection bias.
- Drift đột ngột có thể khiến coverage giảm trước khi cửa sổ cập nhật.

Cần xác định cadence và quy tắc cập nhật trước.

### 14.3. Weighted conformal dưới covariate shift

Nếu giả định P(Y|X) không đổi nhưng P(X) thay đổi, có thể dùng density ratio:

**w(x) = p_test(x) / p_cal(x)**.

Các calibration observations được gán trọng số theo mức độ đại diện cho test population. Weighted conformal có thể khôi phục bảo đảm phù hợp trong điều kiện covariate shift và trọng số đúng.

Giới hạn:
- Density ratio cần được ước lượng đáng tin.
- Cần overlap/support: vùng test phải có đại diện trong calibration.
- Trọng số cực lớn làm effective sample size nhỏ.
- Nếu P(Y|X) thay đổi, reweighting theo X không giải quyết được concept drift.
- Trọng số ước lượng tạo thêm sai số và bảo đảm có thể chỉ còn xấp xỉ.

### 14.4. Effective sample size

Với trọng số wᵢ, một ước lượng kích thước mẫu hiệu dụng:

**ESS = (Σᵢ wᵢ)² / Σᵢ wᵢ²**.

Nếu một vài điểm có trọng số rất lớn, ESS có thể thấp hơn nhiều so với số dòng calibration. Vì vậy cần báo cả số dòng và ESS khi dùng weighted calibration.

### 14.5. Block conformal cho dữ liệu phụ thuộc

Với time series hoặc dữ liệu theo cụm, có thể xây dựng calibration theo block:
- Chia dữ liệu thành block phù hợp.
- Giữ cấu trúc phụ thuộc bên trong block.
- Tính score hoặc residual ở cấp block.
- Dùng phương pháp quantile phù hợp với block-level observations.

Block conformal cần giả định về tính ổn định hoặc phụ thuộc yếu giữa các block. Không tự động khôi phục finite-sample exchangeability nếu các block vẫn có drift mạnh.

### 14.6. Adaptive/online conformal

Một số phương pháp cập nhật mức hiệu chỉnh theo feedback mới:
- Adaptive conformal inference.
- Online conformal prediction.
- EnbPI và các biến thể cho time series.

Các phương pháp này có thể kiểm soát long-run/average miscoverage dưới giả định riêng, nhưng không đồng nghĩa mỗi thời điểm hoặc mỗi cá nhân đều có coverage hữu hạn mẫu như split conformal exchangeable.

Cần đọc rõ:
- Mức bảo đảm là marginal, long-run hay theo block.
- Giả định về feedback và label delay.
- Cách xử lý drift.
- Cơ chế cập nhật score.
- Hành vi khi có thay đổi đột ngột.

## 15. Độ tin cậy và công bằng

### 15.1. Vì sao cần audit theo nhóm?

Một hệ thống có coverage toàn cục 90% vẫn có thể chỉ đạt 75% trên một nhóm dân số. Nhóm đó nhận khoảng/tập không đủ bao phủ outcome, trong khi nhóm khác được bảo vệ tốt hơn.

Trong ứng dụng ảnh hưởng đến con người, coverage gap có thể dẫn đến:
- Một nhóm nhận dự báo quá tự tin.
- Một nhóm phải chịu khoảng rộng hơn.
- Một nhóm thường xuyên nhận tập nhãn mơ hồ.
- Một nhóm có tỷ lệ dự đoán sai ngoài khoảng cao.

### 15.2. Các chỉ số fairness cần xem

Theo từng nhóm:
- Coverage.
- Coverage gap.
- Average interval width.
- Average prediction set size.
- Singleton/full/empty set rates.
- Sample size.
- Confidence interval hoặc uncertainty của metric.

Với regression, nên xem width theo đơn vị có ý nghĩa và có thể chuẩn hóa theo scale. Với classification, set size có giới hạn từ 0 đến K nên dễ so sánh hơn, nhưng vẫn phải xem class composition.

### 15.3. Coverage parity không phải fairness toàn diện

Coverage ngang nhau không bảo đảm:
- Sai số point prediction ngang nhau.
- Chi phí downstream ngang nhau.
- Quyết định dựa trên prediction công bằng.
- Chất lượng nhãn và cơ hội được gán nhãn ngang nhau.
- Tập dự đoán có mức hữu ích giống nhau.

Cần xác định fairness criterion theo bối cảnh, người chịu tác động và quyết định downstream.

### 15.4. Trade-off khi hiệu chỉnh theo nhóm

Calibration riêng theo nhóm có thể cải thiện group coverage, nhưng:
- Nhóm nhỏ có quantile không ổn định.
- Width/set size có thể khác nhau.
- Việc dùng group attribute có thể bị hạn chế bởi chính sách hoặc pháp lý.
- Tối ưu coverage parity có thể ảnh hưởng utility tổng thể.

Cần báo trade-off minh bạch và không che giấu nhóm có sample size nhỏ.

## 16. Thiết kế bảng báo cáo Coverage–Size

### 16.1. Báo cáo regression

Một báo cáo regression conformal nên có:

| Metric | Ý nghĩa |
| --- | --- |
| Target coverage | Mức 1−α đã chọn |
| Empirical coverage | Tỷ lệ y nằm trong interval |
| Average width | Độ rộng trung bình |
| Median width | Độ rộng trung vị |
| Width p90/p95 | Đuôi khoảng rộng |
| Coverage by group | Coverage theo nhóm |
| Width by group | Độ rộng theo nhóm |
| Test sample size | Số outcome đánh giá |
| Calibration size | Số residual dùng tạo quantile |

### 16.2. Báo cáo classification

| Metric | Ý nghĩa |
| --- | --- |
| Target coverage | Mức 1−α |
| Empirical set coverage | Tỷ lệ nhãn thật nằm trong set |
| Average set size | Số nhãn trung bình |
| Singleton rate | Tỷ lệ set chỉ có một nhãn |
| Empty-set rate | Tỷ lệ set rỗng |
| Full-set rate | Tỷ lệ set chứa toàn bộ lớp |
| Coverage by class | Coverage theo nhãn thật |
| Set size by group | Kích thước set theo nhóm |
| Calibration size | Số điểm calibration |

### 16.3. Báo cáo giả định và protocol

Mỗi báo cáo cần ghi:
- Cách chia train/calibration/test.
- Thời gian và population của từng tập.
- Splitter và đơn vị sampling.
- Nonconformity score.
- α và quantile rule.
- Kích thước calibration.
- Mô hình và phiên bản.
- Metric, group definitions và label maturity.
- Các dấu hiệu drift/exchangeability concern.
- Giới hạn diễn giải.

## 17. Python: Split Conformal Regression

Ví dụ tạo dữ liệu regression i.i.d., fit mô hình trên training set, tính absolute residual trên calibration set và tạo prediction interval cho test.

~~~python
import math
import numpy as np

from sklearn.datasets import make_regression
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split


def conformal_quantile(scores, alpha):
    scores = np.asarray(scores, dtype=float)
    n = len(scores)

    if n == 0:
        raise ValueError("Calibration set must not be empty")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")

    k = math.ceil((n + 1) * (1 - alpha))

    if k > n:
        return float("inf")

    return float(np.partition(scores, k - 1)[k - 1])


# Generate exchangeable synthetic regression observations.
X, y = make_regression(
    n_samples=5000,
    n_features=12,
    n_informative=8,
    noise=25.0,
    random_state=42,
)

# Split into proper training, calibration and test sets.
X_train, X_temp, y_train, y_temp = train_test_split(
    X,
    y,
    test_size=0.4,
    random_state=42,
)

X_cal, X_test, y_cal, y_test = train_test_split(
    X_temp,
    y_temp,
    test_size=0.5,
    random_state=43,
)

model = RandomForestRegressor(
    n_estimators=250,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
model.fit(X_train, y_train)

# Calibration nonconformity scores.
cal_prediction = model.predict(X_cal)
cal_scores = np.abs(y_cal - cal_prediction)

alpha = 0.10
q = conformal_quantile(cal_scores, alpha)

# Prediction intervals for the untouched test set.
test_prediction = model.predict(X_test)
lower = test_prediction - q
upper = test_prediction + q

covered = (y_test >= lower) & (y_test <= upper)
coverage = np.mean(covered)
average_width = np.mean(upper - lower)
median_width = np.median(upper - lower)

print("Target coverage:", 1 - alpha)
print("Calibration size:", len(y_cal))
print("Conformal quantile:", q)
print("Test coverage:", coverage)
print("Average interval width:", average_width)
print("Median interval width:", median_width)
~~~

### 17.1. Đọc kết quả

- Mô hình chỉ fit trên X_train, y_train.
- Calibration scores được tính trên X_cal, y_cal.
- Quantile dùng chỉ số ceil((n+1)(1−alpha)).
- Test không tham gia fit mô hình hoặc chọn quantile.
- Coverage là tỷ lệ y_test nằm trong [lower, upper].
- Average width và median width mô tả độ rộng của khoảng.
- Nếu q vô hạn, calibration set quá nhỏ cho mức alpha đã chọn theo quy tắc hữu hạn mẫu.

### 17.2. Giới hạn ví dụ

Ví dụ dùng absolute residual nên tạo khoảng đối xứng và có cùng độ rộng cho mọi x. Nó minh họa marginal coverage dưới exchangeability, không bảo đảm conditional coverage cho mọi vùng feature. Dữ liệu thực có heteroscedasticity hoặc drift có thể cần score thích nghi hoặc phương pháp conformal khác.

## 18. Python: Split Conformal Classification

Ví dụ sử dụng nonconformity score bằng 1 trừ xác suất của nhãn thật. Mỗi dự đoán trả về tập class có score không vượt quantile calibration.

~~~python
import math
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split


def conformal_quantile(scores, alpha):
    scores = np.asarray(scores, dtype=float)
    n = len(scores)

    if n == 0:
        raise ValueError("Calibration set must not be empty")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")

    k = math.ceil((n + 1) * (1 - alpha))

    if k > n:
        return float("inf")

    return float(np.partition(scores, k - 1)[k - 1])


X, y = make_classification(
    n_samples=6000,
    n_features=16,
    n_informative=8,
    n_redundant=3,
    weights=[0.85, 0.15],
    class_sep=0.9,
    random_state=42,
)

X_train, X_temp, y_train, y_temp = train_test_split(
    X,
    y,
    test_size=0.4,
    stratify=y,
    random_state=42,
)

X_cal, X_test, y_cal, y_test = train_test_split(
    X_temp,
    y_temp,
    test_size=0.5,
    stratify=y_temp,
    random_state=43,
)

model = LogisticRegression(max_iter=2000)
model.fit(X_train, y_train)

classes = model.classes_
class_to_column = {label: index for index, label in enumerate(classes)}

cal_probabilities = model.predict_proba(X_cal)
cal_true_columns = np.array([
    class_to_column[label] for label in y_cal
])

cal_scores = 1.0 - cal_probabilities[
    np.arange(len(y_cal)),
    cal_true_columns,
]

alpha = 0.10
q = conformal_quantile(cal_scores, alpha)

test_probabilities = model.predict_proba(X_test)
prediction_sets = (1.0 - test_probabilities) <= q

test_true_columns = np.array([
    class_to_column[label] for label in y_test
])

covered = prediction_sets[
    np.arange(len(y_test)),
    test_true_columns,
]

set_sizes = prediction_sets.sum(axis=1)

print("Target coverage:", 1 - alpha)
print("Calibration size:", len(y_cal))
print("Conformal quantile:", q)
print("Test set coverage:", covered.mean())
print("Average set size:", set_sizes.mean())
print("Singleton rate:", np.mean(set_sizes == 1))
print("Empty-set rate:", np.mean(set_sizes == 0))
print("Full-set rate:", np.mean(set_sizes == len(classes)))
~~~

### 18.1. Đọc kết quả

- Mỗi calibration score dùng xác suất mô hình gán cho nhãn thật.
- Prediction set chứa các class có 1−probability không vượt q.
- Coverage đo nhãn thật có nằm trong tập dự đoán không.
- Average set size đo số nhãn trung bình được giữ lại.
- Singleton rate cho biết tỷ lệ trường hợp tập chỉ có một nhãn.
- Empty/full set rate giúp nhận ra đầu ra quá cụ thể hoặc quá rộng.
- Validation/test không được dùng để fit classifier hoặc tính calibration quantile.

### 18.2. Diễn giải khi coverage cao

Nếu coverage đạt 95% nhưng average set size gần bằng số class, mô hình có thể đang trả về tập quá rộng. Nếu set size trung bình nhỏ nhưng coverage thấp hơn mục tiêu, dự đoán quá tự tin hoặc giả định calibration không còn phù hợp.

Không đánh giá chất lượng conformal classifier chỉ bằng coverage.

## 19. Python: Audit coverage và width theo nhóm

Ví dụ sau minh họa cách tổng hợp metric theo group sau khi đã tạo prediction intervals hoặc prediction sets. Biến group_test phải được giữ đúng thứ tự với test rows và không được dùng để điều chỉnh test sau khi xem kết quả.

~~~python
import numpy as np
import pandas as pd


def regression_group_report(
    y_true,
    lower,
    upper,
    groups,
):
    y_true = np.asarray(y_true)
    lower = np.asarray(lower)
    upper = np.asarray(upper)
    groups = np.asarray(groups)

    rows = []

    for group in np.unique(groups):
        mask = groups == group
        coverage = np.mean(
            (y_true[mask] >= lower[mask])
            & (y_true[mask] <= upper[mask])
        )
        width = upper[mask] - lower[mask]

        rows.append({
            "group": group,
            "n": int(mask.sum()),
            "coverage": float(coverage),
            "average_width": float(width.mean()),
            "median_width": float(np.median(width)),
        })

    return pd.DataFrame(rows)


# Example:
# report = regression_group_report(
#     y_test, lower, upper, group_test
# )
# print(report.to_string(index=False))
~~~

Với classification, có thể dùng cùng nguyên tắc:
- Tính mask theo group.
- Đo tỷ lệ nhãn thật nằm trong prediction set.
- Đo average set size.
- Đo singleton, empty và full-set rate.
- Báo số mẫu từng group.

Không nên kết luận fairness chỉ từ coverage point estimate. Cần xem sample size, khoảng bất định và tác động downstream.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng training residual làm calibration score | Quantile quá lạc quan vì mô hình đã fit trên các điểm đó | Giữ calibration set riêng |
| Dùng quantile mặc định bỏ qua n+1 | Mất bảo đảm hữu hạn mẫu | Dùng order statistic conformal |
| Calibration set quá nhỏ | Quantile thô hoặc vô hạn | Tăng dữ liệu calibration hoặc điều chỉnh mục tiêu |
| Chỉ báo coverage | Không biết khoảng/tập có quá rộng không | Báo width hoặc set size cùng coverage |
| Chỉ báo average width | Bỏ qua coverage thấp | Báo cả coverage và phân phối width |
| Đánh giá classification bằng top-1 accuracy | Bỏ qua đặc tính set-valued | Đo set coverage và set size |
| Chỉ xem marginal coverage | Che giấu subgroup failure | Audit group-wise và temporal coverage |
| Chia ngẫu nhiên dữ liệu thời gian | Calibration/test có thể không đại diện tương lai | Dùng temporal split và kiểm tra dependence |
| Dùng cùng group ở calibration và test khi mục tiêu là group mới | Đánh giá quá lạc quan | Group-aware split |
| Dùng test để chọn alpha hoặc score | Test trở thành validation | Chọn protocol trên development data |
| Coi drift test không phát hiện là exchangeability đúng | Tự tin quá mức vào bảo đảm | Kết hợp domain knowledge và outcome monitoring |
| Dùng covariate reweighting khi concept drift | Không sửa được thay đổi P(Y|X) | Phân tích nguyên nhân drift và cập nhật mô hình/calibration |
| Calibration riêng nhóm quá nhỏ | Quantile không ổn định hoặc vô hạn | Báo support, gộp nhóm hợp lý hoặc thu thập thêm dữ liệu |
| Xem coverage parity là fairness toàn diện | Bỏ qua width, utility và downstream harm | Đo nhiều tiêu chí công bằng và tác động |
| Không theo dõi delayed labels | Coverage được tính trên mẫu chưa trưởng thành | Theo dõi label maturity và censoring |

## 21. Checklist trước khi triển khai Conformal Prediction

- [ ] Đã xác định regression interval hay classification prediction set.
- [ ] Đã chọn mức alpha và coverage mục tiêu.
- [ ] Đã xác định nonconformity score.
- [ ] Training, calibration và test được tách đúng.
- [ ] Mô hình không fit trên calibration/test trong split conformal cơ bản.
- [ ] Quantile dùng quy tắc hữu hạn mẫu n+1.
- [ ] Calibration set có đủ số mẫu cho alpha đã chọn.
- [ ] Đã báo empirical coverage trên test.
- [ ] Regression có average/median/quantile interval width.
- [ ] Classification có average set size, singleton/empty/full rates.
- [ ] Đã đánh giá theo group, class và thời gian.
- [ ] Đã xem kích thước mẫu và bất định của từng subgroup.
- [ ] Đã kiểm tra covariate, label và concept drift.
- [ ] Đã xem temporal/group dependence và selection bias.
- [ ] Có quy trình label maturity và rolling monitoring.
- [ ] Nếu dùng weighted/adaptive/block conformal, đã ghi rõ giả định và loại bảo đảm.
- [ ] Có kế hoạch recalibration khi dữ liệu mới xuất hiện.
- [ ] Đã ghi model version, split date, calibration size, alpha và quantile.

## 22. Bài tập tự luyện

### Bài 1 — Tính conformal quantile

Calibration set có n = 99 scores, chọn α = 0,10.

1. Tính k = ceil((n+1)(1−α)).
2. Quantile lấy ở order statistic thứ mấy?
3. Nếu n = 8 với cùng α, điều gì xảy ra?
4. Vì sao không dùng percentile 90% mặc định mà bỏ qua n+1?

### Bài 2 — Coverage và interval width

Một mô hình có 1.000 test observations, trong đó 930 outcome nằm trong khoảng dự đoán. Average interval width là 6,2 ngày.

1. Tính empirical coverage.
2. Nếu target coverage là 90%, kết quả test nói lên điều gì?
3. Vì sao cần xem median và p90 width?
4. Một mô hình khác có coverage 98% và width 18 ngày có chắc tốt hơn không?

### Bài 3 — Classification prediction set

Có 500 test cases. Nhãn thật nằm trong prediction set ở 460 cases. Tổng số nhãn được trả về trên tất cả cases là 720. Có 40 singleton sets và 5 empty sets.

1. Tính empirical set coverage.
2. Tính average set size.
3. Tính singleton rate.
4. Tính empty-set rate.
5. Vì sao coverage không đủ để so sánh hai classifier?

### Bài 4 — Marginal và group coverage

Toàn bộ test có coverage 92%. Nhóm A có 96% trên 900 mẫu, nhóm B có 56% trên 100 mẫu.

1. Coverage trung bình toàn bộ có che giấu vấn đề không?
2. Tính coverage gap.
3. Vì sao cần báo support và bất định của nhóm B?
4. Group-specific calibration có thể giúp gì và có giới hạn nào?

### Bài 5 — Exchangeability bị vi phạm

Calibration data lấy từ quý trước. Production hiện tại có tỷ lệ positive tăng gấp ba và quan hệ giữa feature với outcome cũng thay đổi.

1. Đây có thể là những dạng shift nào?
2. Covariate weighting có đủ không?
3. Cần thu thập dữ liệu gì để recalibrate?
4. Vì sao coverage cũ không bảo đảm cho production hiện tại?

### Bài 6 — Time series và dependence

Một mô hình dự báo nhu cầu dùng residuals của 100 ngày liên tiếp để calibration. Residuals có autocorrelation mạnh và có mùa vụ.

1. Vì sao 100 residuals không nhất thiết tương đương 100 quan sát exchangeable?
2. Random split có thể gây vấn đề gì?
3. Nêu hai cách tiếp cận tôn trọng cấu trúc thời gian.
4. Cần theo dõi metric nào sau triển khai?

### Bài 7 — Trade-off coverage và usefulness

Hai classifier có kết quả:
- Model A: coverage 90%, average set size 1,3.
- Model B: coverage 97%, average set size 3,8 trên bài toán 4 lớp.

1. Model nào có coverage cao hơn?
2. Model nào cho đầu ra cụ thể hơn?
3. Nếu yêu cầu bắt buộc coverage ít nhất 95%, lựa chọn nào đáp ứng?
4. Cần xem thêm metric và guardrail nào trước khi quyết định?

---

## 23. Đáp án tự đối chiếu

**Bài 1.**

- k = ceil(100×0,9) = **90**.
- Quantile là order statistic thứ 90 trong 99 calibration scores.
- Với n=8: k = ceil(9×0,9) = 9 > 8, nên q = +∞ theo quy tắc hữu hạn mẫu.
- Percentile mặc định thường dùng quy ước nội suy khác; bỏ n+1 có thể làm mất bảo đảm finite-sample conformal.

**Bài 2.**

- Coverage = 930/1.000 = **93%**.
- Kết quả test vượt target 90% trong mẫu này; vẫn cần xem kích thước test và bất định, không bảo đảm mọi population tương lai đều đạt.
- Median/p90 cho biết phân phối width, phát hiện một nhóm có khoảng rất rộng dù mean không quá lớn.
- Không. Model B có coverage cao hơn nhưng khoảng rộng gần như vô dụng; cần so sánh utility và yêu cầu nghiệp vụ.

**Bài 3.**

- Coverage = 460/500 = **92%**.
- Average set size = 720/500 = **1,44 nhãn**.
- Singleton rate = 40/500 = **8%**.
- Empty-set rate = 5/500 = **1%**.
- Hai model có thể cùng coverage nhưng khác set size, singleton/full/empty rates và utility.

**Bài 4.**

- Có. Marginal 92% che giấu coverage thấp 56% ở nhóm B.
- Coverage gap = 96%−56% = **40 percentage points**.
- Nhóm B chỉ có 100 mẫu; coverage point estimate có bất định đáng kể. Cần báo confidence interval hoặc phương pháp phù hợp.
- Calibration riêng nhóm có thể cải thiện group-wise marginal coverage nếu exchangeability trong từng nhóm phù hợp, nhưng nhóm nhỏ làm quantile thô/rộng và không bảo đảm conditional coverage từng cá nhân.

**Bài 5.**

- Tỷ lệ positive tăng có thể là label shift hoặc thay đổi cơ cấu; quan hệ X→Y thay đổi là concept drift.
- Covariate weighting không đủ nếu P(Y|X) thay đổi.
- Cần dữ liệu gần đây có nhãn đã trưởng thành, đại diện production và ghi nhận đúng thời điểm prediction.
- Calibration quantile cũ được xây từ score distribution cũ; exchangeability giữa calibration và future scores không còn được bảo đảm.

**Bài 6.**

- Residuals liên tiếp phụ thuộc do autocorrelation và seasonality, nên thứ hạng không còn đối xứng như các scores exchangeable độc lập.
- Random split trộn thời gian và có thể để thông tin từ cùng chu kỳ xuất hiện ở cả calibration/test.
- Có thể dùng block conformal hoặc time-series/adaptive conformal với giả định phù hợp; cũng có thể dùng rolling-origin calibration trên cửa sổ gần đây.
- Theo dõi rolling coverage, interval width, residual/score distribution, coverage theo mùa và drift feature/outcome.

**Bài 7.**

- Model B có coverage cao hơn: 97%.
- Model A cụ thể hơn với average set size 1,3 so với 3,8.
- Nếu yêu cầu tối thiểu 95%, chỉ Model B đáp ứng trong kết quả đã cho.
- Cần xem độ ổn định coverage, group/class coverage, full/empty/singleton rate, latency, calibration freshness và chi phí xử lý tập nhãn nhiều class.

## 24. Quy trình vận hành và giám sát

1. **Định nghĩa outcome:** xác định dự đoán cá nhân, khoảng regression hay tập nhãn classification.
2. **Chọn alpha:** xác định mức miscoverage phù hợp rủi ro.
3. **Chọn score:** absolute residual, class probability score hoặc score thích nghi.
4. **Thiết kế split:** bảo đảm training, calibration và test phù hợp với mục tiêu triển khai.
5. **Kiểm tra exchangeability:** xem thời gian, group, selection và phân phối.
6. **Fit model:** chỉ dùng proper training set.
7. **Calibrate:** tính score và finite-sample quantile trên calibration set.
8. **Evaluate:** đo coverage cùng width/set size trên test độc lập.
9. **Audit fairness:** đo theo nhóm, class và cohort.
10. **Kiểm tra bất định:** báo sample size và khoảng tin cậy thích hợp.
11. **Deploy:** lưu model version, calibration quantile, alpha và thời điểm calibration.
12. **Monitor:** theo dõi rolling coverage, width/set size, drift và label maturity.
13. **Recalibrate:** cập nhật khi có dữ liệu mới phù hợp và đánh giá trên holdout mới.
14. **Escalate:** nếu coverage giảm hoặc width/set size vượt ngưỡng, giới hạn quyết định tự động và chuyển review phù hợp.
15. **Document:** lưu giả định, split, score, metric, nhóm và các giới hạn bảo đảm.

## 25. Ghi nhớ

- Conformal prediction tạo prediction interval hoặc prediction set có coverage mục tiêu dưới giả định exchangeability.
- Split conformal cần proper training set, calibration set riêng và test set độc lập.
- Quantile hữu hạn mẫu dùng k = ceil((n+1)(1−α)); nếu k > n, quantile là vô hạn theo quy tắc bảo thủ.
- Regression phải báo coverage cùng average/median/quantile interval width.
- Classification phải báo set coverage cùng average set size, singleton, empty và full-set rates.
- Marginal coverage không bảo đảm conditional coverage cho từng cá nhân hoặc group.
- Group-wise coverage và width giúp phát hiện khoảng cách độ tin cậy giữa các nhóm.
- Calibration set nhỏ làm quantile thô; group calibration càng cần đủ support.
- Covariate shift, label shift, concept drift, temporal/group dependence và selection bias có thể làm exchangeability không còn phù hợp.
- Weighted, block và adaptive conformal có thể hỗ trợ trong những điều kiện riêng; không phương pháp nào tự động khôi phục mọi bảo đảm.
- Theo dõi rolling coverage, width/set size, drift và label maturity sau triển khai.
- Không đánh đổi coverage lấy khoảng/tập quá rộng mà không xem utility, chi phí và người chịu tác động.

Một hệ thống conformal đáng tin không chỉ cần đạt coverage trên một test set. Nó cần tạo khoảng hoặc tập nhãn đủ hữu ích, hoạt động ổn định trên các nhóm quan trọng và được giám sát khi dữ liệu thay đổi. Khi exchangeability không còn phù hợp, phải xem lại bảo đảm coverage, cập nhật calibration hoặc dùng phương pháp thích ứng có giả định rõ ràng thay vì tiếp tục dựa vào quantile cũ.
