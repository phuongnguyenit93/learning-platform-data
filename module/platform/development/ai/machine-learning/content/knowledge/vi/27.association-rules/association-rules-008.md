# Phân biệt luật kết hợp với bằng chứng nhân quả

Luật kết hợp (association rules) giúp phát hiện những sự kiện thường xuất hiện cùng nhau trong dữ liệu. Ví dụ, người học mở video hướng dẫn cũng thường nộp bài tập; khách hàng mua sản phẩm A cũng thường mua sản phẩm B. Những quy luật này hữu ích để khám phá hành vi, gợi ý sản phẩm, thiết kế nội dung và tạo giả thuyết.

Tuy nhiên, một luật có support, confidence hoặc lift cao **không chứng minh rằng vế trái gây ra vế phải**. Hai sự kiện có thể cùng xuất hiện vì một nguyên nhân thứ ba, vì chiều tác động ngược lại, vì cách chọn mẫu hoặc vì trùng hợp trong một tập dữ liệu lớn. Muốn kết luận nhân quả, ta cần một câu hỏi nhân quả rõ ràng, thiết kế nghiên cứu phù hợp và các giả định có thể bảo vệ.

Trong module **AI_MACHINE_LEARNING**, luật kết hợp là công cụ tìm cấu trúc trong dữ liệu. Bài học này đặt ranh giới giữa khám phá liên hệ và ước lượng tác động: đọc đúng các chỉ số luật kết hợp, nhận diện yếu tố gây nhiễu (confounding), hiểu nghịch lý Simpson, xác định đại lượng nhân quả và lựa chọn thiết kế thực nghiệm hoặc quan sát.

Sau bài học, bạn có thể:

- Giải thích support, confidence, lift và vì sao chúng chỉ mô tả liên hệ.
- Phân biệt \(P(Y\mid X)\) với \(P(Y\mid do(X))\).
- Nhận diện confounding, reverse causality, selection bias và collider bias.
- Giải thích nghịch lý Simpson bằng bảng số liệu.
- Mô tả vai trò của thử nghiệm ngẫu nhiên và các phương pháp suy luận nhân quả trên dữ liệu quan sát.
- Đọc kết quả nghiên cứu cùng giả định, khoảng bất định và giới hạn.
- Dùng luật kết hợp để tạo giả thuyết mà không biến tương quan thành khuyến nghị can thiệp.

## 1. Luật kết hợp mô tả điều gì?

Một luật kết hợp có dạng:

\[
X\Rightarrow Y,
\]

trong đó \(X\) là tiền đề (antecedent), \(Y\) là hệ quả trong luật (consequent), thường là hai tập mục không giao nhau. Ví dụ:

\[
\{\text{xem video hướng dẫn}\}
\Rightarrow
\{\text{nộp bài đúng hạn}\}.
\]

Ký hiệu mũi tên ở đây diễn tả hướng điều kiện của luật: ta đo mức thường xuyên nộp bài trong nhóm đã xem video. Nó không tự khẳng định video xảy ra trước, càng không nói video làm tăng khả năng nộp bài.

### 1.1. Ba chỉ số phổ biến

Gọi \(X\) và \(Y\) là hai sự kiện trong một tập gồm \(N\) giao dịch/quan sát.

**Support** đo tỷ lệ quan sát chứa đồng thời cả \(X\) và \(Y\):

\[
\operatorname{support}(X\Rightarrow Y)
=P(X\cap Y).
\]

Support cho biết luật xuất hiện phổ biến đến đâu trong toàn bộ dữ liệu.

**Confidence** đo tỷ lệ quan sát có \(Y\) trong số các quan sát có \(X\):

\[
\operatorname{confidence}(X\Rightarrow Y)
=P(Y\mid X)
=\frac{P(X\cap Y)}{P(X)}.
\]

Confidence là xác suất có điều kiện theo dữ liệu quan sát. Nó có thể cao đơn giản vì \(Y\) vốn rất phổ biến.

**Lift** so sánh confidence với tỷ lệ nền của \(Y\):

\[
\operatorname{lift}(X\Rightarrow Y)
=
\frac{P(Y\mid X)}{P(Y)}
=
\frac{P(X\cap Y)}{P(X)P(Y)}.
\]

- Lift \(=1\): \(X\) và \(Y\) độc lập theo phân phối quan sát.
- Lift \(>1\): \(Y\) xuất hiện thường xuyên hơn trong nhóm có \(X\) so với tỷ lệ nền.
- Lift \(<1\): \(Y\) xuất hiện ít thường xuyên hơn trong nhóm có \(X\).

Lift lớn cho thấy liên hệ dương mạnh hơn so với nền, nhưng vẫn không phải tác động nhân quả.

### 1.2. Leverage và conviction

Một số chỉ số khác giúp mô tả luật:

\[
\operatorname{leverage}(X\Rightarrow Y)
=P(X\cap Y)-P(X)P(Y).
\]

Leverage là chênh lệch giữa xác suất đồng xuất hiện thực tế và xác suất kỳ vọng nếu hai sự kiện độc lập. Giá trị dương cho thấy đồng xuất hiện nhiều hơn mức độc lập dự đoán.

\[
\operatorname{conviction}(X\Rightarrow Y)
=
\frac{1-P(Y)}{1-\operatorname{confidence}(X\Rightarrow Y)}.
\]

Conviction so sánh mức vi phạm luật với mức kỳ vọng dưới độc lập. Nếu confidence bằng 1 và \(P(Y)<1\), conviction tiến tới vô hạn. Điều đó vẫn không chứng minh nhân quả; một luật hoàn hảo trong dữ liệu có thể do quy tắc ghi nhận, chọn mẫu hoặc một biến nền quyết định.

### 1.3. Chiều của luật không phải chiều nhân quả

Support và lift đối xứng:

\[
P(X\cap Y)=P(Y\cap X),
\qquad
\operatorname{lift}(X\Rightarrow Y)
=
\operatorname{lift}(Y\Rightarrow X).
\]

Confidence thì không đối xứng:

\[
P(Y\mid X)\ne P(X\mid Y)
\]

trong hầu hết trường hợp. Vì vậy, hai luật \(X\Rightarrow Y\) và \(Y\Rightarrow X\) có thể có confidence rất khác nhau dù support và lift giống nhau.

Ví dụ, nếu 80% người xem video nộp bài, nhưng chỉ 20% người nộp bài có xem video, hai confidence rất khác nhau. Không có nghĩa video "đi trước" việc nộp bài; dữ liệu giao dịch có thể chỉ ghi nhận hai hành vi trong cùng một cửa sổ thời gian.

## 2. Ví dụ: luật có lift cao nhưng chưa có kết luận nhân quả

Giả sử một nền tảng học tập ghi nhận 1.000 học viên. Ta quan sát hai biến:

- \(X=1\): học viên đã xem video hướng dẫn.
- \(Y=1\): học viên hoàn thành khóa học.

Từ dữ liệu tổng hợp:

| | Hoàn thành | Chưa hoàn thành | Tổng |
| --- | ---: | ---: | ---: |
| Đã xem video | 260 | 140 | 400 |
| Chưa xem video | 240 | 360 | 600 |
| **Tổng** | **500** | **500** | **1.000** |

Ta tính:

\[
\operatorname{support}(X\Rightarrow Y)=\frac{260}{1000}=0{,}26.
\]

\[
\operatorname{confidence}(X\Rightarrow Y)
=\frac{260}{400}=0{,}65.
\]

\[
P(Y)=\frac{500}{1000}=0{,}50,
\qquad
\operatorname{lift}=\frac{0{,}65}{0{,}50}=1{,}30.
\]

Cách diễn giải đúng: 26% toàn bộ học viên vừa xem video vừa hoàn thành khóa; trong nhóm xem video, tỷ lệ hoàn thành là 65%, cao gấp 1,3 lần tỷ lệ hoàn thành chung.

Cách diễn giải **không được hỗ trợ**: "Xem video làm tăng xác suất hoàn thành 30%" hoặc "nếu buộc học viên xem video thì tỷ lệ hoàn thành sẽ tăng từ 50% lên 65%". Lift là tỷ số giữa các xác suất quan sát; nó không phải phần trăm tác động của can thiệp.

## 3. Vì sao liên hệ không đồng nghĩa nhân quả?

Một liên hệ quan sát có thể xuất hiện qua nhiều cơ chế. Cần phân biệt ít nhất bốn khả năng.

### 3.1. Confounding: biến gây nhiễu

Một biến \(Z\) là yếu tố gây nhiễu khi nó là nguyên nhân chung của việc tiếp xúc \(X\) và kết quả \(Y\), theo cấu trúc nhân quả phù hợp. Ví dụ, mức độ chủ động học tập có thể làm học viên xem video nhiều hơn và đồng thời hoàn thành khóa học nhiều hơn.

Sơ đồ giả định:

```mermaid
flowchart LR
    E[Mức độ chủ động] --> X[Xem video]
    E --> Y[Hoàn thành khóa học]
    X -. tác động có thể có .-> Y
```

Nếu bỏ qua \(E\), liên hệ giữa \(X\) và \(Y\) trộn lẫn hai nguồn:

- Liên hệ do người chủ động thường vừa xem video vừa hoàn thành khóa.
- Tác động (nếu có) của việc xem video lên hoàn thành khóa.

Lift cao có thể chủ yếu phản ánh khác biệt về mức độ chủ động. Một số biến gây nhiễu khác trong bài toán học tập là kiến thức nền, thời gian rảnh, mức hỗ trợ, độ khó khóa học, thiết bị truy cập và động lực.

### 3.2. Reverse causality: nhân quả ngược

Có thể kết quả hoặc trạng thái gần với kết quả làm thay đổi hành vi được xem là nguyên nhân. Ví dụ, học viên đã hoàn thành bài tập có thể quay lại xem video để ôn tập; khi đó việc hoàn thành xảy ra trước một phần hành vi xem video.

Nếu chỉ gom tất cả sự kiện trong một tháng, luật kết hợp không thể xác định thứ tự thời gian. Ngay cả khi \(X\) được ghi trước \(Y\), thứ tự thời gian một mình vẫn chưa loại bỏ confounding.

### 3.3. Selection bias và collider bias

Dữ liệu được quan sát có thể chỉ bao gồm những người đã đăng ký, đã đăng nhập hoặc đã hoàn thành một giai đoạn. Nếu điều kiện chọn mẫu là kết quả chung của hai biến, việc điều kiện hóa trên biến đó có thể tạo ra một liên hệ giả.

Ví dụ giả định: động lực học tập và khả năng tiếp cận thiết bị đều làm tăng khả năng đăng ký. Nếu chỉ phân tích học viên đã đăng ký, hai nguyên nhân này có thể trở nên liên hệ với nhau trong mẫu đã chọn dù độc lập ở quần thể ban đầu. Biến đăng ký là một collider trong sơ đồ:

```mermaid
flowchart LR
    M[Động lực] --> S[Đã đăng ký]
    A[Khả năng tiếp cận] --> S
    M --> Y[Kết quả học tập]
    A --> X[Xem video]
```

Chọn mẫu theo \(S\) có thể mở đường liên hệ giữa \(M\) và \(A\), từ đó làm sai lệch liên hệ giữa xem video và kết quả. Không phải mọi điều kiện lọc đều tạo collider bias; cần hiểu cơ chế tạo dữ liệu trước khi điều chỉnh.

### 3.4. Trùng hợp, nhiều phép thử và thiên lệch chọn luật

Khai phá luật trên hàng nghìn hoặc hàng triệu tập mục tạo ra rất nhiều ứng viên. Một số luật sẽ có lift cao chỉ do ngẫu nhiên, đặc biệt khi support rất thấp.

Các rủi ro thường gặp:

- Chỉ báo cáo những luật đẹp nhất sau khi thử rất nhiều tổ hợp.
- Dùng cùng dữ liệu để khám phá, chọn luật và tuyên bố luật ổn định.
- Không kiểm tra luật trên giai đoạn thời gian hoặc tập dữ liệu độc lập.
- Không xem số quan sát đứng sau một confidence cao.
- Bỏ qua dữ liệu thiếu, lỗi ghi nhận hoặc cửa sổ quan sát khác nhau.

Cần xem support và số đếm tuyệt đối, đặt ngưỡng tối thiểu hợp lý, điều chỉnh vấn đề nhiều phép thử khi thực hiện kiểm định suy luận và xác nhận trên dữ liệu mới. Những bước này giúp đánh giá độ bền của liên hệ, nhưng vẫn không tự biến nó thành quan hệ nhân quả.

## 4. Nghịch lý Simpson: liên hệ có thể đảo chiều khi phân tầng

Bảng tổng hợp ở phần 2 cho thấy nhóm xem video có tỷ lệ hoàn thành cao hơn (65% so với 40%). Nhưng hãy phân tầng theo mức độ chủ động học tập.

| Mức độ chủ động | Xem video | Hoàn thành | Tỷ lệ hoàn thành |
| --- | ---: | ---: | ---: |
| Cao | Có | 240/300 | 80% |
| Cao | Không | 90/100 | 90% |
| Thấp | Có | 20/100 | 20% |
| Thấp | Không | 150/500 | 30% |

Trong từng tầng:

- Nhóm chủ động cao: 80% ở nhóm xem video, 90% ở nhóm không xem.
- Nhóm chủ động thấp: 20% ở nhóm xem video, 30% ở nhóm không xem.

Liên hệ tổng thể dương nhưng trong từng tầng lại âm. Đây là một dạng nghịch lý Simpson: khi gộp các nhóm có tỷ trọng khác nhau, kết quả tổng hợp có thể đảo so với kết quả trong từng nhóm.

Ở ví dụ này, học viên chủ động cao chiếm tỷ lệ lớn hơn trong nhóm xem video (300/400) so với nhóm không xem (100/600). Cơ cấu hai nhóm khác nhau làm tỷ lệ tổng hợp dễ gây hiểu nhầm.

**Điểm cần nhớ:** phân tầng theo một biến không tự động tạo ra ước lượng nhân quả. Ta cần xác định biến đó có thực sự là confounder trước điều trị hay không, có đo đủ tốt không và có còn confounder khác chưa quan sát hay không. Điều chỉnh nhầm mediator hoặc collider có thể làm sai lệch thêm.

## 5. Câu hỏi nhân quả khác câu hỏi kết hợp ở đâu?

Câu hỏi kết hợp là:

> Trong dữ liệu quan sát, học viên xem video có hoàn thành khóa học thường xuyên hơn không?

Câu hỏi nhân quả là:

> Nếu can thiệp để cùng một quần thể học viên được xem video thay vì không được xem, tỷ lệ hoàn thành trung bình sẽ thay đổi bao nhiêu?

Câu hỏi thứ hai so sánh các kết quả tiềm năng dưới hai trạng thái can thiệp.

### 5.1. Potential outcomes

Với mỗi đơn vị \(i\), định nghĩa:

- \(Y_i(1)\): kết quả nếu đơn vị được can thiệp \(X=1\).
- \(Y_i(0)\): kết quả nếu đơn vị không được can thiệp \(X=0\).

Tác động nhân quả cá thể là:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Tác động trung bình trong quần thể (Average Treatment Effect, ATE):

\[
ATE=\mathbb{E}[Y(1)-Y(0)].
\]

Ta không thể đồng thời quan sát cả \(Y_i(1)\) và \(Y_i(0)\) của cùng một người trong cùng điều kiện. Đây là vấn đề kết quả phản thực (counterfactual): ta chỉ quan sát một trạng thái thực tế cho mỗi đơn vị.

Với kết quả nhị phân, ATE có thể được biểu diễn như chênh lệch xác suất hoàn thành giữa hai trạng thái can thiệp. Nó không đồng nghĩa với confidence hoặc lift.

### 5.2. Quan sát và can thiệp

\[
P(Y=1\mid X=1)
\]

là xác suất quan sát kết quả \(Y=1\) trong nhóm có \(X=1\).

\[
P(Y=1\mid do(X=1))
\]

là xác suất kết quả khi ta chủ động đặt \(X=1\) bằng một can thiệp được định nghĩa rõ. Ký hiệu \(do(\cdot)\) thể hiện thao tác can thiệp trong mô hình nhân quả.

Hai đại lượng chỉ bằng nhau dưới các điều kiện nhận dạng phù hợp, chẳng hạn treatment được ngẫu nhiên hóa hoặc ta đã kiểm soát đủ các confounder theo một tập điều chỉnh hợp lệ. Luật kết hợp không tự kiểm tra được những điều kiện này.

### 5.3. Cần định nghĩa can thiệp cụ thể

"Xem video" có thể có nhiều phiên bản: video dài hay ngắn, xem toàn bộ hay một phần, xem trước hay sau bài tập, có phụ đề hay không. Nếu các phiên bản có tác động khác nhau, biến \(X\) quá mơ hồ.

Trước khi ước lượng nhân quả, cần định nghĩa:

- Đơn vị được can thiệp: học viên, lớp học hay khóa học.
- Treatment: được cung cấp video, được nhắc xem, hay thực sự xem đủ video.
- Đối chứng: không cung cấp video hay trải nghiệm học tập thông thường.
- Kết quả: hoàn thành khóa trong 30 ngày, điểm thi hay nộp bài đúng hạn.
- Thời điểm bắt đầu và cửa sổ theo dõi.
- Quần thể mục tiêu và các tiêu chí loại trừ.

Định nghĩa không rõ khiến hai nghiên cứu tưởng như cùng câu hỏi nhưng thực tế ước lượng hai tác động khác nhau.

## 6. Thử nghiệm ngẫu nhiên: bằng chứng trực tiếp hơn cho tác động

Randomized Controlled Trial (RCT, thử nghiệm đối chứng ngẫu nhiên) phân bổ đơn vị vào nhóm can thiệp hoặc đối chứng bằng cơ chế ngẫu nhiên.

Ví dụ, nền tảng muốn biết liệu **đề xuất video hướng dẫn ở đầu tuần** có làm tăng tỷ lệ hoàn thành bài tập trong tuần hay không.

1. Xác định học viên đủ điều kiện trước khi phân nhóm.
2. Ngẫu nhiên hóa học viên vào nhóm được đề xuất video và nhóm trải nghiệm hiện tại.
3. Giữ các điều kiện khác giống nhau trong khả năng có thể.
4. Theo dõi cùng một kết quả và cửa sổ thời gian cho cả hai nhóm.
5. Phân tích theo nhóm được phân bổ ban đầu (intention-to-treat).
6. Báo cáo chênh lệch, khoảng tin cậy và các vấn đề tuân thủ/thiếu dữ liệu.

### 6.1. Vì sao ngẫu nhiên hóa có ích?

Ngẫu nhiên hóa làm treatment độc lập với các kết quả tiềm năng và yếu tố nền **theo kỳ vọng của cơ chế phân bổ**. Vì vậy, các confounder đã đo và chưa đo được cân bằng trung bình qua nhiều lần phân bổ; trong một thử nghiệm cụ thể vẫn có thể xuất hiện mất cân bằng ngẫu nhiên.

Khi phân bổ đúng và theo dõi hợp lệ, chênh lệch trung bình giữa hai nhóm có thể ước lượng tác động của việc được phân bổ can thiệp.

### 6.2. Intention-to-treat và treatment thực nhận

Một số học viên được đề xuất video nhưng không xem; một số người ở nhóm đối chứng có thể tự tìm video. Nếu chỉ so sánh người thực sự xem với người không xem, ta quay lại so sánh quan sát và có thể tái xuất hiện confounding.

Phân tích intention-to-treat (ITT) giữ mỗi học viên ở nhóm phân bổ ban đầu. ITT ước lượng tác động của **việc được đề xuất/cung cấp can thiệp** theo thiết kế.

Tác động của việc thực sự xem video là câu hỏi khác. Ước lượng treatment-on-treated hoặc complier average causal effect cần giả định và phương pháp bổ sung; không thể chỉ lọc những người tuân thủ rồi gọi chênh lệch là nhân quả.

### 6.3. Các điều kiện cần bảo vệ trong RCT

- Phân bổ ngẫu nhiên được thực hiện đúng và không bị thay đổi sau khi biết nhóm.
- Kết quả được đo theo cùng quy tắc ở cả hai nhóm.
- Mất theo dõi không khác biệt theo cách làm sai lệch kết quả, hoặc có phân tích phù hợp.
- Không có can thiệp chéo đáng kể giữa các đơn vị, hoặc đơn vị ngẫu nhiên hóa được chọn ở cấp nhóm khi có spillover.
- Cỡ mẫu đủ để phát hiện mức tác động có ý nghĩa thực tế.
- Kết quả chính, cửa sổ theo dõi và phân tích được xác định trước khi xem dữ liệu.

Ngẫu nhiên hóa không tự sửa lỗi đo lường, attrition, noncompliance, interference hoặc việc thử quá nhiều outcome rồi chỉ báo cáo kết quả có lợi.

## 7. Khi không thể thử nghiệm: suy luận nhân quả từ dữ liệu quan sát

Dữ liệu quan sát không có phân bổ treatment ngẫu nhiên. Ta cần dùng kiến thức miền và giả định để tái tạo một so sánh công bằng hơn. Không có phương pháp nào tự loại bỏ mọi confounding chưa đo.

### 7.1. Điều chỉnh theo tập confounder hợp lệ (backdoor adjustment)

Nếu biết một tập biến \(Z\) chặn mọi đường backdoor từ treatment \(X\) đến outcome \(Y\), đồng thời không điều chỉnh nhầm mediator/collider, ta có thể viết:

\[
P(Y\mid do(X=x))
=
\sum_z P(Y\mid X=x,Z=z)P(Z=z).
\]

Công thức này cần các điều kiện nhận dạng: consistency (treatment được định nghĩa đủ rõ), conditional exchangeability \(Y(x)\perp X\mid Z\) (không còn confounding chưa đo sau khi điều kiện hóa trên \(Z\)) và positivity (mỗi tầng \(Z\) có xác suất nhận các mức treatment đang so sánh lớn hơn 0). DAG giúp lập luận về tập điều chỉnh, nhưng không thể chứng minh chỉ từ dữ liệu rằng mọi confounder đã được đo.

Với biến liên tục, tổng được thay bằng tích phân. Ý tưởng là so sánh treatment và control bên trong các tầng confounder, rồi chuẩn hóa về cùng phân phối \(Z\).

Tập \(Z\) phải được xác định từ hiểu biết nhân quả và thời điểm đo. Chọn tất cả biến có tương quan cao với outcome không phải chiến lược an toàn: một biến sau treatment có thể là mediator, còn collider có thể mở ra đường sai lệch.

### 7.2. Propensity score

Propensity score là xác suất nhận treatment theo các covariate trước treatment:

\[
e(Z)=P(X=1\mid Z).
\]

Có thể dùng propensity score để matching, stratification hoặc weighting. Mục tiêu là cân bằng các confounder đã quan sát giữa nhóm treatment và control.

Một số kiểm tra quan trọng:

- Covariate balance trước và sau matching/weighting (ví dụ standardized mean difference).
- Positivity/overlap: mọi kiểu covariate trong quần thể mục tiêu có xác suất nhận cả hai treatment đủ lớn.
- Trọng số cực đoan và effective sample size.
- Chỉ dùng covariate đo trước treatment để ước lượng propensity; với mô hình linh hoạt, cân nhắc cross-fitting và kiểm tra độ nhạy.
- Sensitivity với đặc tả và tập covariate khác nhau.

Propensity score chỉ cân bằng biến đã đo và đưa vào mô hình. Nó không tự xử lý confounder chưa đo, đo sai hoặc lựa chọn sai tập điều chỉnh.

### 7.3. Regression adjustment và matching

Có thể hồi quy outcome theo treatment và các confounder trước treatment, hoặc ghép các đơn vị có covariate tương tự. Các phương pháp này cần giả định không còn confounding chưa đo sau điều chỉnh, positivity và đặc tả đủ phù hợp.

Đặc biệt, hệ số treatment trong hồi quy logistic là conditional odds ratio; nó không tự động bằng ATE hay risk difference. Cần chọn estimand và cách chuẩn hóa dự đoán phù hợp thay vì diễn giải mọi hệ số hồi quy là tác động nhân quả.

### 7.4. Difference-in-Differences (DiD)

DiD so sánh thay đổi theo thời gian ở nhóm được can thiệp với thay đổi cùng kỳ ở nhóm đối chứng:

\[
\widehat{\tau}_{DiD}
=
(\bar Y_{T,after}-\bar Y_{T,before})
-
(\bar Y_{C,after}-\bar Y_{C,before}).
\]

Giả định trung tâm là **parallel trends**: nếu không có can thiệp, xu hướng kết quả trung bình của hai nhóm sẽ song song. Cần xem xu hướng trước can thiệp, thay đổi thành phần mẫu, tác động đồng thời khác biệt và khả năng đơn vị dự đoán trước can thiệp. Có nhiều thời điểm/nhóm treatment cần dùng phương pháp DiD phù hợp với cấu trúc treatment thay đổi theo thời gian; không áp dụng máy móc một hồi quy hai chiều cho mọi thiết kế.

### 7.5. Instrumental Variables (IV)

Biến công cụ \(Z\) tạo biến thiên trong treatment \(X\) nhưng không ảnh hưởng outcome \(Y\) qua con đường nào khác ngoài treatment, theo giả định loại trừ. Một công cụ hợp lệ thường cần:

- **Relevance:** \(Z\) có liên hệ đủ mạnh với \(X\).
- **Independence:** \(Z\) độc lập với các nguyên nhân chưa đo của outcome theo thiết kế.
- **Exclusion restriction:** \(Z\) không tác động trực tiếp lên \(Y\), ngoài đường qua \(X\).
- Thường cần giả định monotonicity để diễn giải LATE trong thiết kế IV nhị phân.

IV có thể ước lượng tác động cho nhóm tuân thủ (compliers), không nhất thiết là ATE của toàn quần thể. Một biến tương quan với treatment chưa đủ để trở thành công cụ hợp lệ.

### 7.6. Regression Discontinuity (RD)

Nếu treatment được gán theo một ngưỡng rõ ràng, RD so sánh đơn vị ngay trên và ngay dưới ngưỡng. Thiết kế này có thể nhận dạng tác động cục bộ gần ngưỡng nếu outcome tiềm năng biến thiên liên tục tại ngưỡng và đơn vị không thể thao túng chính xác biến chạy để chọn phía.

RD không tự trả lời tác động cho mọi đối tượng xa ngưỡng. Cần kiểm tra mật độ quanh ngưỡng, covariate continuity, lựa chọn bandwidth và độ nhạy đặc tả.

## 8. Phân biệt mục tiêu: khám phá, dự đoán và can thiệp

| Mục tiêu | Câu hỏi | Công cụ phù hợp | Kết luận có thể đưa ra |
| --- | --- | --- | --- |
| Khám phá | Sự kiện nào thường xuất hiện cùng nhau? | Apriori, FP-Growth, support/confidence/lift | Các liên hệ trong dữ liệu |
| Dự đoán | Với các feature hiện có, ai có khả năng hoàn thành? | Classification, ranking, calibration | Khả năng dự đoán trên dữ liệu ngoài mẫu |
| Nhân quả | Nếu thay đổi treatment, outcome thay đổi thế nào? | RCT hoặc thiết kế nhân quả có giả định | Ước lượng tác động theo estimand và giả định |

Một luật kết hợp có thể gợi ý feature hoặc phân khúc cho mô hình dự đoán. Nhưng mô hình dự đoán tốt cũng không tự chứng minh rằng can thiệp vào feature sẽ thay đổi outcome. Dự đoán "ai có nguy cơ bỏ học" khác với câu hỏi "gửi thông báo cho ai sẽ giảm bỏ học".

## 9. Thực hành tính luật và nhận diện confounding

### 9.1. Tính support, confidence và lift

Ví dụ dùng bảng 1.000 học viên ở phần 2:

```python
n = 1000

n_tutorial = 400
n_completed = 500
n_both = 260

support = n_both / n
confidence = n_both / n_tutorial
baseline = n_completed / n
lift = confidence / baseline
leverage = support - (n_tutorial / n) * baseline

print(f"Support: {support:.2f}")
print(f"Confidence: {confidence:.2f}")
print(f"Baseline completion: {baseline:.2f}")
print(f"Lift: {lift:.2f}")
print(f"Leverage: {leverage:.3f}")
```

Kết quả lần lượt là support 0,26; confidence 0,65; baseline 0,50; lift 1,30 và leverage 0,06. Đây là mô tả liên hệ của mẫu. Chưa có thông tin về phân bổ can thiệp, biến gây nhiễu hoặc kết quả phản thực.

### 9.2. Xem liên hệ sau khi phân tầng

Dùng số liệu đã cho:

```python
strata = {
    "high_engagement": {
        "watched_completed": 240,
        "watched_total": 300,
        "not_watched_completed": 90,
        "not_watched_total": 100,
    },
    "low_engagement": {
        "watched_completed": 20,
        "watched_total": 100,
        "not_watched_completed": 150,
        "not_watched_total": 500,
    },
}

for name, values in strata.items():
    watched_rate = (
        values["watched_completed"] / values["watched_total"]
    )
    not_watched_rate = (
        values["not_watched_completed"] / values["not_watched_total"]
    )
    print(
        name,
        "watched =", round(watched_rate, 3),
        "not_watched =", round(not_watched_rate, 3),
        "difference =", round(watched_rate - not_watched_rate, 3),
    )
```

Kết quả cho thấy chênh lệch quan sát trong nhóm chủ động cao là \(-0,10\), trong nhóm chủ động thấp cũng là \(-0,10\), trong khi chênh lệch tổng thể là \(+0,25\). Đây là minh họa nghịch lý Simpson. Không được tự động gọi các chênh lệch trong tầng là tác động nhân quả: vẫn cần kiểm tra liệu các biến nền khác đã được kiểm soát đủ hay chưa.

### 9.3. Mô phỏng một thử nghiệm ngẫu nhiên

Đoạn code sau tạo một thử nghiệm giả lập, trong đó assignment được ngẫu nhiên hóa và xác suất kết quả được đặt là 0,40 ở nhóm đối chứng, 0,46 ở nhóm can thiệp. Đây là dữ liệu mô phỏng để minh họa cách tính ITT, không phải kết quả thực nghiệm.

```python
import numpy as np

rng = np.random.default_rng(42)
n = 2000

# 0 = control, 1 = được phân bổ can thiệp
assignment = rng.integers(0, 2, size=n)
probability = np.where(assignment == 1, 0.46, 0.40)
outcome = rng.binomial(1, probability)

control = outcome[assignment == 0]
treatment = outcome[assignment == 1]

risk_control = control.mean()
risk_treatment = treatment.mean()
itt_risk_difference = risk_treatment - risk_control

se = np.sqrt(
    risk_treatment * (1 - risk_treatment) / len(treatment)
    + risk_control * (1 - risk_control) / len(control)
)

ci_low = itt_risk_difference - 1.96 * se
ci_high = itt_risk_difference + 1.96 * se

print("Control risk:", round(risk_control, 3))
print("Treatment risk:", round(risk_treatment, 3))
print("ITT risk difference:", round(itt_risk_difference, 3))
print("Approx. 95% CI:", (round(ci_low, 3), round(ci_high, 3)))
```

Trong thử nghiệm thật, phân tích theo nhóm phân bổ ban đầu để ước lượng ITT. Khoảng tin cậy Wald trong ví dụ chỉ là xấp xỉ; với mẫu nhỏ, outcome hiếm, phân bổ theo cụm hoặc thiết kế phức tạp, cần phương pháp suy luận phù hợp với thiết kế và đơn vị ngẫu nhiên hóa. Nếu treatment được ngẫu nhiên hóa theo lớp, sai số chuẩn phải phản ánh clustering ở cấp lớp.

## 10. Những lỗi thường gặp khi diễn giải

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Lift > 1 nên kết luận X gây ra Y | Lift chỉ so sánh tần suất quan sát với nền | Xem luật là giả thuyết; thiết kế nghiên cứu nhân quả |
| Confidence cao nên kết luận tác động lớn | Confidence là \(P(Y\mid X)\), phụ thuộc tỷ lệ nền | Xác định estimand và so sánh phản thực |
| Đảo chiều mũi tên để suy ra thứ tự | Confidence có hướng nhưng không chứa thời gian | Định nghĩa cửa sổ và timestamp |
| Chỉ dùng dữ liệu đã đăng ký/đã hoạt động | Có thể tạo selection/collider bias | Xác định quần thể đích và cơ chế chọn mẫu |
| Điều chỉnh mọi feature có sẵn | Có thể điều chỉnh mediator/collider | Dùng DAG và thời điểm đo để chọn tập điều chỉnh |
| Dùng p-value nhỏ như bằng chứng nhân quả | Có thể có confounding và sai lệch thiết kế | Báo cáo thiết kế, giả định, độ lớn và CI |
| Chọn luật từ hàng nghìn ứng viên rồi báo cáo trên cùng dữ liệu | Winner's curse và multiple testing | Xác nhận trên mẫu/giai đoạn độc lập |
| Dùng propensity score và cho rằng hết confounding | Chỉ cân bằng covariate đã đo | Phân tích độ nhạy với confounder chưa đo |
| Thấy kết quả RCT nhưng bỏ qua noncompliance/attrition | Ước lượng có thể lệch hoặc khác estimand | Báo cáo ITT, tuân thủ và mất theo dõi |
| Xem metric dự đoán tốt là bằng chứng can thiệp hiệu quả | Prediction và intervention là mục tiêu khác nhau | Đánh giá riêng dự đoán và tác động nhân quả |

## 11. Quy trình từ luật kết hợp đến nghiên cứu nhân quả

Khi một luật có ý nghĩa nghiệp vụ, có thể đi theo các bước:

1. **Khám phá:** tìm luật với support, confidence, lift và số đếm đủ tin cậy.
2. **Xác nhận liên hệ:** kiểm tra trên holdout hoặc giai đoạn khác, đánh giá multiple testing và độ ổn định.
3. **Đặt câu hỏi:** xác định treatment, outcome, quần thể, thời điểm và cửa sổ theo dõi.
4. **Vẽ cấu trúc nhân quả:** liệt kê confounder, mediator, collider và cơ chế chọn mẫu bằng DAG.
5. **Chọn thiết kế:** ưu tiên randomization nếu khả thi; nếu không, chọn phương pháp quan sát/quasi-experiment phù hợp với giả định.
6. **Xác định estimand:** ATE, ATT, ITT hoặc LATE; không dùng lẫn các đại lượng.
7. **Phân tích:** báo cáo estimate, khoảng tin cậy, balance, overlap, kiểm tra giả định và phân tích độ nhạy.
8. **Diễn giải:** giới hạn kết luận trong quần thể, treatment, thời gian và giả định của nghiên cứu.

Một luật kết hợp có thể khởi đầu quy trình này, nhưng không thay thế các bước nhận dạng nhân quả.

## 12. Bài tập thực hành

### Bài 1 — Đọc đúng lift

Một luật có support 0,08, confidence 0,72 và tỷ lệ nền của consequent là 0,60.

**Yêu cầu:**

1. Tính lift.
2. Diễn giải confidence và lift bằng lời.
3. Vì sao không thể nói antecedent làm consequent tăng 20%?

### Bài 2 — Confounding

Một nhóm học viên xem nhiều video hướng dẫn có tỷ lệ hoàn thành cao hơn. Mức độ chủ động học tập vừa làm tăng khả năng xem video, vừa làm tăng khả năng hoàn thành.

**Yêu cầu:**

1. Vẽ DAG với biến gây nhiễu.
2. Vì sao confidence/lift không tách được hai cơ chế?
3. Cần đo những biến nền nào trước khi xem video?

### Bài 3 — Nghịch lý Simpson

Dùng bảng sau:

| Mức độ chủ động | Xem video | Hoàn thành | Tổng |
| --- | --- | ---: | ---: |
| Cao | Có | 240 | 300 |
| Cao | Không | 90 | 100 |
| Thấp | Có | 20 | 100 |
| Thấp | Không | 150 | 500 |

**Yêu cầu:**

1. Tính tỷ lệ hoàn thành tổng thể cho nhóm xem và không xem.
2. Tính tỷ lệ trong từng tầng.
3. Giải thích vì sao kết luận tổng thể đảo chiều.
4. Nêu lý do chưa thể gọi chênh lệch theo tầng là tác động nhân quả.

### Bài 4 — Chọn thiết kế nghiên cứu

Nền tảng muốn biết liệu gửi lời nhắc xem video có làm tăng tỷ lệ nộp bài trong 7 ngày hay không. Có thể ngẫu nhiên hóa học viên theo tài khoản.

**Yêu cầu:**

1. Xác định treatment, control, outcome và cửa sổ theo dõi.
2. Nêu cách phân bổ và phân tích ITT.
3. Nếu một số học viên không mở lời nhắc, vì sao không nên loại họ khỏi nhóm can thiệp?
4. Những yếu tố vận hành nào có thể làm sai lệch kết quả?

### Bài 5 — Đọc kết quả quan sát

Một phân tích matching dựa trên propensity score cho thấy nhóm xem video có tỷ lệ hoàn thành cao hơn 4 điểm phần trăm sau matching.

**Yêu cầu:**

1. Có thể kết luận video gây tăng hoàn thành 4 điểm phần trăm không?
2. Cần kiểm tra balance, overlap và trọng số như thế nào?
3. Còn giả định nào về confounder chưa đo?
4. Kết quả này khác gì với ATE từ một RCT?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

1. \(lift=0,72/0,60=1,2\).
2. Trong nhóm có antecedent, consequent xuất hiện ở 72%; tỷ lệ này cao gấp 1,2 lần tỷ lệ nền 60%.
3. 20% là mức tăng tương đối của liên hệ so với tỷ lệ nền trong dữ liệu quan sát, không phải tác động can thiệp. Confounding, reverse causality và selection bias vẫn có thể tồn tại.

**Bài 2:** DAG cơ bản là \(Engagement\rightarrow Video\) và \(Engagement\rightarrow Completion\), có thể thêm mũi tên \(Video\rightarrow Completion\) như một giả thuyết cần kiểm tra. Confidence/lift gộp liên hệ do engagement với tác động có thể có của video. Cần đo engagement trước treatment, kiến thức nền, lịch sử hoàn thành, độ khó, thời gian học và các yếu tố truy cập liên quan.

**Bài 3:**

1. Nhóm xem: \(260/400=65\%\). Nhóm không xem: \(240/600=40\%\).
2. Mức chủ động cao: 80% và 90%; mức thấp: 20% và 30%.
3. Nhóm xem có tỷ trọng học viên chủ động cao lớn hơn nhiều, làm tỷ lệ gộp tăng dù trong mỗi tầng tỷ lệ quan sát thấp hơn.
4. Vẫn có thể còn confounder chưa đo, đo sai hoặc lựa chọn mẫu; phân tầng một biến không bảo đảm exchangeability.

**Bài 4:** Treatment là được phân bổ nhận lời nhắc; control là không nhận lời nhắc theo thiết kế; outcome là nộp bài trong 7 ngày. Ngẫu nhiên hóa trước khi gửi và phân tích theo assignment ban đầu để ước lượng ITT. Không loại người không mở lời nhắc vì việc mở là hành vi sau phân bổ và có thể liên quan đến động lực. Cần kiểm tra gửi thành công, thông báo chéo, spillover, outcome missing, thời gian theo dõi và can thiệp đồng thời.

**Bài 5:** Chưa thể kết luận nhân quả chỉ từ chênh lệch 4 điểm phần trăm. Cần xem standardized mean differences sau matching, overlap, đơn vị bị loại, cỡ mẫu hiệu dụng và độ nhạy với lựa chọn propensity model. Phương pháp vẫn cần giả định không có confounding chưa đo, consistency và positivity. RCT tạo treatment bằng phân bổ ngẫu nhiên và có thể nhận dạng ITT/ATE theo thiết kế; matching quan sát chỉ nhận dạng tác động nếu các giả định điều chỉnh là hợp lý.

</details>

## 13. Bảng kiểm trước khi đưa ra kết luận nhân quả

- [ ] Đã phân biệt rõ câu hỏi khám phá, dự đoán và nhân quả.
- [ ] Đã báo cáo support, confidence, lift cùng tỷ lệ nền và số đếm.
- [ ] Đã xác nhận luật trên dữ liệu/giai đoạn độc lập khi có nhiều luật được khám phá.
- [ ] Đã xác định treatment, outcome, quần thể và cửa sổ thời gian cụ thể.
- [ ] Đã vẽ DAG hoặc giải thích cấu trúc nguyên nhân giả định.
- [ ] Đã xem xét confounding, reverse causality, selection bias và collider bias.
- [ ] Đã chọn estimand như ATE, ATT, ITT hoặc LATE phù hợp.
- [ ] Nếu dùng RCT, đã kiểm tra randomization, noncompliance, attrition và spillover.
- [ ] Nếu dùng dữ liệu quan sát, đã giải thích tập confounder và giả định nhận dạng.
- [ ] Đã kiểm tra positivity/overlap và covariate balance khi phù hợp.
- [ ] Đã xem xét confounder chưa đo và phân tích độ nhạy.
- [ ] Đã báo cáo độ lớn tác động cùng khoảng tin cậy, không chỉ p-value.
- [ ] Kết luận chỉ áp dụng trong quần thể, treatment và thời gian mà thiết kế hỗ trợ.
- [ ] Không biến luật kết hợp hoặc metric dự đoán thành khuyến nghị can thiệp nếu chưa có bằng chứng nhân quả.

**Ghi nhớ:** Support, confidence và lift cho biết các sự kiện thường xuất hiện cùng nhau; chúng không cho biết điều gì sẽ xảy ra nếu ta chủ động thay đổi một sự kiện. Muốn kết luận nhân quả, phải xác định treatment, outcome, estimand và thiết kế nhận dạng. RCT cung cấp phân bổ ngẫu nhiên; phương pháp quan sát cần giả định rõ về confounder, overlap và cấu trúc dữ liệu. Hãy dùng luật kết hợp để đặt câu hỏi, rồi kiểm tra câu hỏi đó bằng bằng chứng phù hợp.

