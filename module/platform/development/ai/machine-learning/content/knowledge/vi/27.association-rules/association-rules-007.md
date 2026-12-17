# Kiểm tra độ ổn định của luật trên dữ liệu ngoài mẫu

Trong chương **Luật kết hợp** của học phần **AI_MACHINE_LEARNING**, khai phá luật kết hợp tìm những tập mục thường xuất hiện cùng nhau trong dữ liệu giao dịch. Một luật có dạng $X\Rightarrow Y$, trong đó $X$ là vế trái (antecedent), $Y$ là vế phải (consequent) và hai tập mục không giao nhau. Các chỉ số như support, confidence và lift giúp mô tả mức độ phổ biến và mối liên hệ đồng xuất hiện của luật.

Một luật có confidence hoặc lift cao trên dữ liệu đã khai phá chưa chắc còn đúng trên dữ liệu mới. Khi thử rất nhiều tổ hợp mục, một số luật có thể đạt điểm cao chỉ do ngẫu nhiên, do số giao dịch ít hoặc do đặc điểm riêng của mẫu khám phá. Vì vậy, cần kiểm tra luật trên dữ liệu ngoài mẫu (*out-of-sample data*) và đánh giá độ ổn định qua nhiều mẫu, giai đoạn hoặc nhóm dữ liệu.

Bài học này tập trung vào cách giữ cố định một tập luật đã khai phá, tính lại support/confidence/lift trên holdout, lượng hóa độ bất định, kiểm tra luật có được tìm thấy lặp lại hay không và đánh giá thay đổi theo thời gian. Ta cũng phân biệt độ ổn định của chỉ số với độ ổn định của tập luật, đồng thời tránh dùng holdout nhiều lần đến mức biến nó thành dữ liệu huấn luyện.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học kiểm chứng luật kết hợp bằng dữ liệu độc lập, phân tích sai số lấy mẫu và xác định khi nào một luật đủ ổn định để tiếp tục xem xét trong bối cảnh nghiệp vụ.

Sau bài học, bạn có thể:

1. Phân biệt luật được khai phá trên discovery data với luật được đánh giá trên holdout.
2. Tính lại support, confidence, lift, leverage và conviction trên dữ liệu ngoài mẫu.
3. Đánh giá độ bất định của các chỉ số, đặc biệt khi luật có support thấp.
4. Dùng bootstrap hoặc subsampling để kiểm tra độ ổn định của chỉ số và tập luật.
5. So sánh luật qua các giai đoạn thời gian hoặc nhóm giao dịch phù hợp.
6. Nhận biết selection bias, multiple testing, leakage và sự thay đổi phân phối.
7. Thiết kế quy trình discovery–validation–test không tái sử dụng test để tinh chỉnh luật.
8. Dùng Python để khai phá luật, đánh giá tập luật cố định và tổng hợp kết quả.

## 1. Luật kết hợp và các chỉ số cơ bản

Giả sử mỗi giao dịch là một tập các mục (items). Một luật:

$$
X\Rightarrow Y,\qquad X\cap Y=\varnothing
$$

diễn tả rằng những giao dịch chứa tất cả mục trong $X$ thường đồng thời chứa tất cả mục trong $Y$. Luật không khẳng định $X$ gây ra $Y$; nó mô tả quan hệ đồng xuất hiện trong tập giao dịch.

Gọi $N$ là số giao dịch. Đặt:

- $n_X$: số giao dịch chứa toàn bộ các mục trong $X$.
- $n_Y$: số giao dịch chứa toàn bộ các mục trong $Y$.
- $n_{XY}$: số giao dịch chứa cả $X$ và $Y$.

### 1.1. Support

Support của luật là tỷ lệ giao dịch chứa cả vế trái và vế phải:

$$
support(X\Rightarrow Y)=
\frac{n_{XY}}{N}
=P(X\cup Y).
$$

Support cho biết luật xuất hiện trong bao nhiêu phần dữ liệu. Cần báo cả tỷ lệ và số đếm. Support 1% tương ứng 10 giao dịch trong tập 1.000, nhưng là 10.000 giao dịch trong tập 1.000.000.

### 1.2. Confidence

Confidence là tỷ lệ giao dịch chứa $X$ cũng chứa $Y$:

$$
confidence(X\Rightarrow Y)=
\frac{n_{XY}}{n_X}
=P(Y\mid X).
$$

Confidence có thể được hiểu như tỷ lệ đồng xuất hiện có điều kiện trong dữ liệu. Nó không phải xác suất nhân quả rằng mua $X$ sẽ làm khách hàng mua $Y$.

### 1.3. Lift

Lift so sánh confidence với tỷ lệ xuất hiện nền của consequent:

$$
lift(X\Rightarrow Y)=
\frac{confidence(X\Rightarrow Y)}{support(Y)}
=\frac{P(X\cup Y)}{P(X)P(Y)}.
$$

- Lift > 1: $X$ và $Y$ đồng xuất hiện nhiều hơn mức kỳ vọng nếu độc lập theo xác suất biên.
- Lift = 1: mức đồng xuất hiện tương ứng với độc lập.
- Lift < 1: đồng xuất hiện ít hơn mức kỳ vọng theo độc lập.

Lift không tự cho biết mối liên hệ có ý nghĩa thống kê, hữu ích nghiệp vụ hay ổn định ngoài mẫu. Khi support(Y) rất nhỏ, lift có thể lớn dù số giao dịch hỗ trợ luật ít.

### 1.4. Leverage và conviction

Leverage đo chênh lệch giữa support quan sát và support kỳ vọng nếu $X$, $Y$ độc lập:

$$
leverage(X\Rightarrow Y)=
P(X\cup Y)-P(X)P(Y).
$$

Conviction thường được định nghĩa:

$$
conviction(X\Rightarrow Y)=
\frac{1-P(Y)}{1-confidence(X\Rightarrow Y)}.
$$

Conviction lớn có thể phản ánh ít trường hợp $X$ xuất hiện mà không có $Y$. Chỉ số này có thể tiến tới vô hạn khi confidence bằng 1, đặc biệt nguy hiểm khi luật dựa trên rất ít giao dịch. Cần đọc cùng support count và khoảng bất định.

### 1.5. Ví dụ tính chỉ số

Một tập có 1.000 giao dịch:

- 100 giao dịch chứa bánh mì ($X$).
- 200 giao dịch chứa sữa ($Y$).
- 60 giao dịch chứa cả bánh mì và sữa.

Khi đó:

$$
support(X\Rightarrow Y)=\frac{60}{1000}=0.06.
$$

$$
confidence(X\Rightarrow Y)=\frac{60}{100}=0.60.
$$

$$
lift(X\Rightarrow Y)=\frac{0.60}{0.20}=3.
$$

Trong tập này, 6% giao dịch chứa cả hai mục; 60% giao dịch có bánh mì cũng có sữa; mức đồng xuất hiện có điều kiện cao gấp 3 lần tỷ lệ nền của sữa. Đây là mô tả của mẫu quan sát, chưa phải bằng chứng luật sẽ giữ nguyên trên giao dịch tương lai.

## 2. Vì sao phải đánh giá ngoài mẫu?

Khi khai phá luật, thuật toán có thể xét hàng nghìn hoặc hàng triệu tổ hợp itemset. Ngay cả khi các mục độc lập trong quần thể, một số tổ hợp vẫn có thể đạt support/confidence/lift cao do dao động lấy mẫu.

### 2.1. Luật có thể khớp quá mức với discovery data

Một luật có thể được chọn vì:

- Tình cờ xuất hiện nhiều trong mẫu khám phá.
- Vế trái chỉ có vài giao dịch nên confidence dao động mạnh.
- Có rất nhiều luật được thử và chỉ giữ luật có lift cao nhất.
- Các mục có quan hệ với một chiến dịch hoặc mùa vụ chỉ xuất hiện trong mẫu khám phá.
- Dữ liệu có lỗi, trùng lặp hoặc leakage.

Hiện tượng chọn luật dựa trên điểm tốt nhất trong số rất nhiều ứng viên tạo ra thiên lệch lựa chọn (*selection bias* hoặc winner's curse). Điểm trên discovery thường lạc quan hơn khi đánh giá lại trên dữ liệu độc lập.

### 2.2. Out-of-sample là phép thử khả năng khái quát hóa

Quy trình đúng:

1. Khai phá và chọn luật trên discovery set.
2. Đóng băng danh sách luật cùng itemset, hướng luật và điều kiện lọc.
3. Tính lại chỉ số trên validation/holdout mà không khai phá lại luật.
4. Phân tích khoảng bất định và mức thay đổi.
5. Chỉ mở test cuối cùng sau khi quy trình lựa chọn đã chốt.

Nếu khai phá lại luật trên holdout rồi báo cáo các luật mới như thể đã được kiểm chứng, holdout đã trở thành dữ liệu khám phá. Khi đó phép thử không còn độc lập với việc lựa chọn.

### 2.3. Phân biệt hai loại độ ổn định

**Metric stability:** cùng một luật đã cố định có support, confidence, lift tương đối ổn định trên các mẫu hoặc giai đoạn khác nhau không?

**Rule-selection stability:** khi lấy mẫu lại và chạy lại thuật toán khai phá, những luật nào tiếp tục được chọn? Tập luật có thay đổi mạnh không?

Một luật có thể có metric ổn định khi được cố định, nhưng không thường xuyên được khai phá lại vì nó cạnh tranh với nhiều luật tương tự. Ngược lại, một luật có thể được chọn thường xuyên nhưng confidence dao động lớn. Cần đánh giá cả hai khía cạnh.

### 2.4. Độ ổn định không đồng nghĩa tính hữu ích

Một luật có thể lặp lại ổn định nhưng không tạo ra giá trị hành động. Ví dụ, các mặt hàng thiết yếu thường xuất hiện cùng nhau ở mọi mẫu, nhưng thông tin đó không nhất thiết giúp quyết định trưng bày hay khuyến mãi.

Ngược lại, một luật chỉ xuất hiện ở một mùa vụ có thể hữu ích nếu mục tiêu là lập kế hoạch cho đúng mùa đó. Cần xác định bối cảnh sử dụng trước khi kết luận luật có đủ ổn định hay không.

## 3. Thiết kế discovery, validation và test

Tách dữ liệu phải mô phỏng cách luật sẽ được dùng. Với giao dịch IID, có thể chia ngẫu nhiên theo giao dịch; với khách hàng lặp lại hoặc dữ liệu thời gian, chia ngẫu nhiên theo hàng có thể làm kết quả quá lạc quan.

### 3.1. Vai trò của từng tập

| Tập | Vai trò | Việc được phép thực hiện |
| --- | --- | --- |
| Discovery/train | Khai phá ứng viên | Tìm frequent itemsets, sinh luật, chọn luật theo ngưỡng đã định. |
| Validation | Chọn cấu hình/quy tắc | Chọn min_support, min_confidence, ngưỡng lift hoặc cách lọc nếu quy trình cần. |
| Test cuối | Đánh giá độc lập | Đánh giá danh sách luật và quy trình đã khóa; không dùng để chỉnh sửa. |

Nếu dữ liệu đủ lớn, nên giữ test riêng ngay từ đầu. Nếu phải dùng validation để chọn luật và ngưỡng nhiều lần, kết quả validation cũng có thể bị overfit theo quá trình lựa chọn.

### 3.2. Chia ngẫu nhiên theo giao dịch

Nếu mỗi giao dịch độc lập và cùng phân phối, có thể chia transaction rows thành discovery và holdout. Phải giữ toàn bộ item trong cùng một giao dịch ở cùng một tập; không tách item của một giao dịch sang hai tập.

Ví dụ, một giỏ hàng gồm bánh mì, sữa và trứng là một đơn vị. Nếu tách từng item riêng, ta phá vỡ cấu trúc đồng xuất hiện cần đo.

### 3.3. Chia theo khách hàng hoặc thực thể

Nếu một khách hàng có nhiều giao dịch, giao dịch của cùng khách hàng có thể tương quan. Nếu mục tiêu là kiểm tra luật trên khách hàng mới, hãy chia theo customer ID để một khách hàng không xuất hiện ở cả discovery và holdout.

Nếu mục tiêu là dự đoán giao dịch tiếp theo của khách hàng hiện hữu, chia theo thời gian trong từng khách hàng hoặc theo mốc triển khai phù hợp. Không có một kiểu split đúng cho mọi câu hỏi.

### 3.4. Chia theo thời gian

Nếu luật được dùng trong tương lai, đánh giá bằng holdout thời gian:

~~~text
Thời gian  ------------------------------------------------->
[ Discovery ]          [ Validation ]          [ Test ]
Khai phá luật          Chọn quy trình          Đánh giá cuối
~~~

Ví dụ, dùng giao dịch tháng 1–6 để khai phá, tháng 7 để kiểm tra và tháng 8–9 làm test cuối. Cần bảo đảm định nghĩa sản phẩm, mã hàng, cách ghi nhận và cửa sổ giao dịch nhất quán giữa các giai đoạn.

### 3.5. Định nghĩa transaction phải nhất quán

Trước khi split, xác định:

- Một transaction là một đơn hàng, một hóa đơn, một phiên hay một cửa sổ thời gian?
- Item có được tính theo sự hiện diện hay số lượng?
- Các dòng trùng trong một hóa đơn có được gộp thành một item không?
- Hủy đơn, hoàn trả và giao dịch lỗi được xử lý thế nào?
- Item hiếm, item mới hoặc mã sản phẩm đổi tên được ánh xạ ra sao?

Nếu discovery và holdout dùng cách tạo transaction khác nhau, metric thay đổi có thể do pipeline chứ không phải luật mất ổn định.

## 4. Đánh giá một luật cố định trên holdout

Sau khi đã chọn luật trên discovery, hãy giữ nguyên antecedent và consequent rồi đếm lại số giao dịch trên holdout. Không chạy lại Apriori/FP-Growth để thay luật trong bước này.

### 4.1. Đếm lại các tập mục

Với luật $X\Rightarrow Y$ trên holdout gồm $N_h$ giao dịch:

$$
n_X^{(h)}=\#\{t:X\subseteq t\},
$$

$$
n_Y^{(h)}=\#\{t:Y\subseteq t\},
$$

$$
n_{XY}^{(h)}=\#\{t:X\cup Y\subseteq t\}.
$$

Sau đó tính:

$$
support_h=\frac{n_{XY}^{(h)}}{N_h},
\qquad
confidence_h=\frac{n_{XY}^{(h)}}{n_X^{(h)}},
$$

$$
lift_h=
\frac{confidence_h}{n_Y^{(h)}/N_h}.
$$

Nếu $n_X^{(h)}=0$, confidence không xác định. Nếu $n_Y^{(h)}=0$, lift không xác định. Không thay các giá trị này bằng 0 hoặc vô hạn rồi xếp hạng như thể chúng là metric quan sát được; hãy báo rõ số đếm không đủ.

### 4.2. Ví dụ so sánh discovery và holdout

Giả sử luật **Bánh mì → Sữa** có kết quả:

| Chỉ số | Discovery (1.000 giao dịch) | Holdout (500 giao dịch) |
| --- | ---: | ---: |
| $n_X$ | 100 | 45 |
| $n_Y$ | 200 | 95 |
| $n_{XY}$ | 60 | 18 |
| Support | 6,0% | 3,6% |
| Confidence | 60,0% | 40,0% |
| Lift | 3,00 | 2,11 |

Luật vẫn có lift lớn hơn 1 trên holdout, nhưng confidence và support đã giảm. Đây là dấu hiệu cần xem xét; chưa thể kết luận luật thất bại nếu khoảng bất định còn rộng hoặc hai tập có phân phối khác nhau.

Nếu luật có lift cao ở discovery nhưng lift gần 1 hoặc thấp hơn 1 trên holdout, bằng chứng đồng xuất hiện vượt mức nền không tái hiện tốt ở mẫu giữ lại.

### 4.3. So sánh chênh lệch và tỷ lệ

Có thể báo:

$$
\Delta confidence=confidence_h-confidence_d,
$$

$$
\Delta lift=lift_h-lift_d,
$$

hoặc tỷ lệ:

$$
R_{lift}=\frac{lift_h}{lift_d}.
$$

Chênh lệch tuyệt đối dễ đọc khi chỉ số ở thang gần nhau. Tỷ lệ lift hữu ích để mô tả mức suy giảm tương đối, nhưng không ổn định nếu lift discovery gần 0. Với lift dương, có thể so sánh log-lift:

$$
\Delta\log(lift)=\log(lift_h)-\log(lift_d).
$$

Không nên chỉ đặt một ngưỡng giảm phần trăm áp dụng cho mọi luật. Mức suy giảm chấp nhận được phụ thuộc support, số mẫu, chi phí và mục đích dùng luật.

### 4.4. Giữ cùng định nghĩa và hướng luật

Luật $X\Rightarrow Y$ và $Y\Rightarrow X$ là hai luật khác nhau vì confidence có mẫu số khác nhau. Không được đảo chiều luật trên holdout để tìm chiều có điểm tốt hơn rồi báo cáo đó là cùng luật đã kiểm tra.

Tương tự, nếu luật gốc là $\{A,B\}\Rightarrow\{C\}$, không được rút gọn thành $\{A\}\Rightarrow\{C\}$ sau khi xem holdout mà vẫn gọi đó là đánh giá ngoài mẫu của luật ban đầu. Luật mới phải được xem là một ứng viên mới và cần quy trình xác nhận riêng.

## 5. Độ bất định của support và confidence

Một tỷ lệ được tính trên ít giao dịch có thể dao động mạnh. Chỉ báo một con số như confidence = 100% mà không báo mẫu số dễ tạo cảm giác chắc chắn sai.

### 5.1. Luôn báo số đếm cùng tỷ lệ

So sánh:

- Luật A: 5/5 giao dịch chứa $X$ cũng chứa $Y$ → confidence 100%.
- Luật B: 900/1.000 giao dịch chứa $X$ cũng chứa $Y$ → confidence 90%.

Luật A có confidence quan sát cao hơn, nhưng chỉ dựa trên 5 giao dịch. Một quan sát mới không thỏa luật sẽ làm confidence giảm từ 100% xuống 83,3%. Luật B có nhiều bằng chứng hơn và thường có ước lượng ổn định hơn.

Vì vậy, báo cáo nên có tối thiểu $N_h$, $n_X^{(h)}$, $n_Y^{(h)}$, $n_{XY}^{(h)}$ cùng support, confidence và lift.

### 5.2. Khoảng tin cậy Wilson cho một tỷ lệ

Support có thể xem là tỷ lệ $k/N_h$, trong đó $k=n_{XY}^{(h)}$. Confidence có thể xem là tỷ lệ $k/n_X^{(h)}$, trong đó $k=n_{XY}^{(h)}$.

Với tỷ lệ mẫu $\hat p=k/n$, khoảng Wilson mức tin cậy xấp xỉ 95% có dạng:

$$
Center=
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
$$

$$
HalfWidth=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}},
$$

trong đó $z\approx1.96$ cho mức 95%. Khoảng là $Center\pm HalfWidth$.

Áp dụng:

- Support: $k=n_{XY}^{(h)}$, $n=N_h$.
- Confidence: $k=n_{XY}^{(h)}$, $n=n_X^{(h)}$.

Wilson thường có tính chất tốt hơn xấp xỉ Wald đơn giản, đặc biệt khi tỷ lệ gần 0 hoặc 1 và mẫu không lớn. Tuy nhiên, nó vẫn dựa trên giả định các đơn vị đếm phù hợp với mô hình tỷ lệ; nếu giao dịch phụ thuộc theo khách hàng hoặc thời gian, cần bootstrap theo nhóm/khối thay vì xem mọi giao dịch độc lập.

### 5.3. Lift cần đánh giá bất định cẩn thận

Lift là tỷ số của các tỷ lệ ước lượng:

$$
lift=\frac{P(X\cup Y)}{P(X)P(Y)}.
$$

Các thành phần có quan hệ phụ thuộc vì được tính từ cùng giao dịch. Không nên lấy khoảng tin cậy riêng cho từng tỷ lệ rồi chia hai đầu mút một cách tùy tiện.

Một cách thực hành linh hoạt là bootstrap giao dịch (hoặc bootstrap theo khách hàng/khối thời gian nếu có phụ thuộc), tính lại toàn bộ support, confidence và lift ở mỗi mẫu bootstrap, rồi lấy phân vị của phân phối bootstrap làm khoảng bất định.

Nếu lift holdout gần 1 và khoảng bootstrap bao gồm 1, bằng chứng về mức đồng xuất hiện vượt mức độc lập chưa rõ ràng. Điều này không đồng nghĩa chắc chắn không có liên hệ; có thể holdout chưa đủ lớn.

### 5.4. Độ bất định không phải độ ổn định theo thời gian

Khoảng tin cậy mô tả sai số lấy mẫu dưới các giả định của phương pháp. Nó không tự bao quát drift, thay đổi định nghĩa item, thay đổi hành vi hoặc lỗi pipeline. Một khoảng hẹp trên holdout của tháng trước không bảo đảm luật vẫn đúng trong mùa sau.

## 6. Bootstrap để kiểm tra độ ổn định của chỉ số

Bootstrap lấy mẫu lại các đơn vị quan sát có hoàn lại từ một tập dữ liệu, tính lại metric nhiều lần và xem phân phối của các ước lượng. Với luật đã cố định, bootstrap giúp xem support, confidence và lift nhạy đến đâu với việc lấy mẫu.

### 6.1. Bootstrap cho luật cố định

Quy trình:

1. Giữ nguyên tập luật đã chọn trên discovery.
2. Lấy ngẫu nhiên $N_h$ giao dịch từ holdout có hoàn lại.
3. Đếm lại $n_X$, $n_Y$, $n_{XY}$ trong mẫu bootstrap.
4. Tính support, confidence và lift nếu các mẫu số hợp lệ.
5. Lặp lại nhiều lần, ví dụ 1.000–2.000 lần.
6. Tóm tắt median, phân vị 2,5% và 97,5% hoặc khoảng percentile phù hợp.

Đây là khoảng bất định lấy mẫu cho metric của luật cố định, không phải xác suất luật đúng hay sai.

### 6.2. Bootstrap theo đúng đơn vị độc lập

Không phải lúc nào cũng nên bootstrap từng giao dịch:

- Nếu mỗi khách hàng có nhiều giỏ hàng, lấy mẫu theo khách hàng để giữ cấu trúc phụ thuộc.
- Nếu dữ liệu có thứ tự thời gian và tự tương quan, dùng block bootstrap hoặc resampling theo giai đoạn phù hợp.
- Nếu dữ liệu phân tầng theo cửa hàng/khu vực, cân nhắc resampling trong từng tầng hoặc theo đơn vị cụm.

Bootstrap sai đơn vị có thể làm khoảng bất định quá hẹp vì giả định độc lập bị vi phạm.

### 6.3. Số lần bootstrap và mẫu không hợp lệ

Nếu trong một mẫu bootstrap không có giao dịch chứa $X$, confidence không xác định; nếu không có giao dịch chứa $Y$, lift không xác định. Ghi lại tỷ lệ mẫu bootstrap không hợp lệ.

Nếu tỷ lệ không hợp lệ cao, luật có antecedent/consequent quá hiếm trong holdout. Đây là dấu hiệu dữ liệu chưa đủ để ước lượng ổn định, không nên chỉ loại bỏ các lần bootstrap xấu rồi báo một khoảng hẹp.

### 6.4. Khoảng percentile và giới hạn

Khoảng percentile lấy hai phân vị của phân phối bootstrap. Cách này dễ triển khai nhưng có thể chưa tối ưu khi phân phối metric lệch mạnh, mẫu nhỏ hoặc lift có đuôi dài.

Với luật hiếm, nên ưu tiên báo số đếm, tỷ lệ mẫu bootstrap không xác định và độ nhạy của kết quả. Một khoảng số học đẹp không bù được việc chỉ có rất ít giao dịch hỗ trợ luật.

## 7. Độ ổn định của tập luật qua resampling

Metric stability hỏi một luật cố định có giữ được chỉ số không. Rule-selection stability hỏi nếu khai phá lại trên các mẫu khác nhau, luật đó có tiếp tục được chọn không.

### 7.1. Lặp lại khai phá trên nhiều mẫu

Quy trình:

1. Chọn một tập discovery dùng cho phân tích ổn định.
2. Lấy nhiều mẫu con hoặc bootstrap sample từ discovery.
3. Chạy lại cùng thuật toán khai phá và cùng preprocessing.
4. Dùng cùng quy tắc lọc luật (min_support, min_confidence, lift hoặc điều kiện khác).
5. Ghi nhận mỗi luật xuất hiện trong bao nhiêu lần chạy.

Nếu luật $r$ xuất hiện trong $B_r$ trên tổng $B$ lần chạy, tần suất chọn:

$$
SelectionFrequency(r)=\frac{B_r}{B}.
$$

Ví dụ, luật xuất hiện trong 85/100 lần chạy có selection frequency 0,85. Đây là chỉ số ổn định theo quy trình resampling cụ thể, không phải xác suất luật đúng trong thế giới thực.

### 7.2. Định danh luật để so sánh

Một luật cần được định danh bằng cặp có hướng:

$$
RuleID=(Antecedent,\ Consequent).
$$

Ví dụ, $\{A,B\}\Rightarrow\{C\}$ khác với $\{A\}\Rightarrow\{B,C\}$ và khác với $\{C\}\Rightarrow\{A,B\}$. Khi so sánh các lần chạy, cần chuẩn hóa thứ tự item trong mỗi tập nhưng giữ nguyên ranh giới và hướng luật.

Không dùng tên hiển thị đã sắp xếp tùy ý làm khóa nếu nó có thể nhập nhằng giữa các tập mục.

### 7.3. Jaccard similarity giữa các tập luật

Với hai lần chạy có tập luật $R_a$ và $R_b$:

$$
J(R_a,R_b)=
\frac{|R_a\cap R_b|}{|R_a\cup R_b|}.
$$

Jaccard gần 1 nghĩa là hai lần chạy chọn nhiều luật giống nhau; gần 0 nghĩa là tập luật khác biệt nhiều. Nếu cả hai tập rỗng, cần quy ước riêng thay vì chia cho 0.

Có thể tính Jaccard cho từng cặp lần chạy rồi báo trung vị, phân vị và độ phân tán. Ngoài ra, có thể tính selection frequency từng luật để tìm các luật thường xuyên xuất hiện.

### 7.4. Luật tương đương hoặc gần giống

Hai lần khai phá có thể tạo các luật gần giống nhưng khác một item:

- $\{A,B\}\Rightarrow\{C\}$
- $\{A,B,D\}\Rightarrow\{C\}$

Exact matching xem đây là hai luật khác nhau. Nếu muốn đánh giá nhóm luật tương tự, cần định nghĩa trước tiêu chí tương đương (ví dụ Jaccard trên antecedent/consequent riêng, hoặc cùng consequent và độ giống vế trái). Không thay tiêu chí sau khi đã xem kết quả để làm stability trông cao hơn.

### 7.5. Stability phụ thuộc cấu hình khai phá

Kết quả selection frequency phụ thuộc:

- Thuật toán Apriori, FP-Growth hoặc Eclat.
- min_support và min_confidence.
- Cách xử lý item hiếm và transaction rỗng.
- Số lần resampling và tỷ lệ lấy mẫu.
- Cách split theo khách hàng hoặc thời gian.

Để so sánh công bằng, giữ cố định pipeline và ngưỡng trong các lần chạy. Nếu muốn kiểm tra độ nhạy hyperparameter, đó là một phân tích riêng và cần báo rõ.

## 8. Đánh giá luật qua các giai đoạn thời gian

Một luật có thể ổn định trong cùng một giai đoạn nhưng thay đổi khi hành vi, danh mục sản phẩm hoặc chính sách thay đổi. Với ứng dụng vận hành, cần kiểm tra temporal stability.

### 8.1. Chia các cửa sổ thời gian

Ví dụ:

| Giai đoạn | Vai trò |
| --- | --- |
| Tháng 1–3 | Khai phá luật |
| Tháng 4 | Holdout ban đầu |
| Tháng 5–6 | Theo dõi ngoài mẫu |
| Tháng 7–9 | Đánh giá drift sau triển khai |

Giữ cố định tập luật được khai phá ở giai đoạn đầu khi tính metric ở các giai đoạn sau. Nếu mỗi giai đoạn khai phá lại một tập luật mới, đó là kiểm tra độ ổn định của quá trình lựa chọn, không phải đánh giá cùng luật cố định.

### 8.2. So sánh theo từng giai đoạn

Với mỗi luật, lập bảng:

- Số giao dịch.
- $n_X$, $n_Y$, $n_{XY}$.
- Support, confidence và lift.
- Khoảng bất định nếu đủ dữ liệu.
- Tỷ lệ thay đổi so với discovery hoặc giai đoạn trước.

Không gộp các giai đoạn có quy mô rất khác nhau thành một con số duy nhất mà không xem từng giai đoạn. Một luật có thể mạnh trong mùa cao điểm nhưng yếu vào mùa thấp điểm; mức trung bình toàn kỳ có thể che khuất điều này.

### 8.3. Phân biệt drift và mùa vụ

Nếu luật thay đổi theo mùa, đó có thể là pattern có tính chu kỳ chứ không phải luật mất hiệu lực. So sánh cùng mùa hoặc cùng giai đoạn hoạt động qua các năm nếu dữ liệu đủ.

Drift thật có thể đến từ:

- Sản phẩm mới hoặc ngừng bán.
- Thay đổi giá, khuyến mãi hoặc cách trưng bày.
- Thay đổi khách hàng hoặc kênh giao dịch.
- Thay đổi định nghĩa transaction.
- Thay đổi hệ thống ghi nhận.

Ghi lại sự kiện vận hành để diễn giải biến động, tránh quy mọi thay đổi metric cho thuật toán.

### 8.4. Luật có vòng đời

Một luật có thể được gán trạng thái:

- Candidate: mới được khai phá, chưa xác nhận.
- Validated: vượt qua đánh giá ngoài mẫu theo tiêu chí định trước.
- Monitoring: đang theo dõi theo thời gian.
- Degraded: metric suy giảm hoặc không còn đủ support.
- Retired: không còn phù hợp với mục tiêu hoặc dữ liệu hiện tại.

Trạng thái này giúp người dùng không coi luật đã xác nhận ở quá khứ là luôn đúng.

## 9. Multiple testing và thiên lệch lựa chọn

Khai phá luật kết hợp thường kiểm tra rất nhiều tập mục và hướng luật. Khi số ứng viên lớn, một số luật có metric cao chỉ do ngẫu nhiên. Đây là lý do kết quả tốt trên discovery cần được xác nhận độc lập.

### 9.1. Vì sao nhiều luật làm tăng rủi ro?

Giả sử ta kiểm tra hàng nghìn luật. Mỗi luật có một ước lượng confidence/lift dao động theo mẫu. Ngay cả khi không có quan hệ thật đáng kể, vẫn có thể có một vài luật đạt lift rất cao.

Nếu chỉ báo cáo top 10 luật theo lift trên chính tập đã dùng để khai phá, ta đang chọn các giá trị cực đại trong rất nhiều phép thử. Điểm của nhóm luật được chọn có xu hướng lạc quan.

### 9.2. Holdout giúp giảm selection bias

Khi luật được chọn chỉ trên discovery và đánh giá một lần trên holdout độc lập, dao động ngẫu nhiên khiến luật nổi bật trên discovery thường bộc lộ ở holdout.

Tuy nhiên, nếu ta xem holdout, chỉnh min_support, thay itemset, đổi hướng luật rồi lại đánh giá trên cùng holdout, ta đã dùng holdout để lựa chọn. Cần một test cuối chưa được dùng trong vòng điều chỉnh.

### 9.3. Kiểm định thống kê và hiệu chỉnh nhiều phép thử

Với một luật cố định, có thể lập bảng 2×2:

| | Có Y | Không có Y |
| --- | ---: | ---: |
| Có X | $n_{XY}$ | $n_X-n_{XY}$ |
| Không có X | $n_Y-n_{XY}$ | $N-n_X-n_Y+n_{XY}$ |

Fisher exact test hoặc kiểm định phù hợp có thể đánh giá giả thuyết độc lập giữa X và Y trong một tập dữ liệu. Nhưng khi kiểm tra hàng nghìn luật, p-value thô sẽ tạo nhiều phát hiện dương tính giả.

Có thể xem xét điều chỉnh multiple testing như Benjamini–Hochberg để kiểm soát false discovery rate trong một họ kiểm định được xác định trước. Dù vậy:

- Kiểm định không thay thế holdout.
- p-value nhỏ không chứng minh ý nghĩa nghiệp vụ.
- Hiệu chỉnh không sửa được leakage hoặc split sai.
- Các luật phụ thuộc mạnh do chia sẻ itemset; cần diễn giải phạm vi kiểm định cẩn thận.

### 9.4. Đặt ngưỡng khai phá không đồng nghĩa xác nhận luật

min_support và min_confidence thường được dùng để giảm số ứng viên trên discovery. Chúng là điều kiện lọc trong quá trình khai phá, không phải bằng chứng luật đã tổng quát hóa.

Một luật có thể vượt min_support ở discovery nhưng không đủ support trên holdout. Ngược lại, luật có support thấp hơn ngưỡng khai phá có thể không được phát hiện dù nó hữu ích trong một nhóm nhỏ. Cần xác định mục tiêu, kích thước dữ liệu và quy tắc chọn trước khi xem test.

## 10. Đánh giá độ ổn định theo nhóm và phân khúc

Một luật có thể giữ được metric chung nhưng chỉ hoạt động trong một nhóm hoặc che khuất khác biệt giữa các nhóm. Nếu hệ thống có cửa hàng, khu vực, kênh bán hoặc loại khách hàng khác nhau, nên kiểm tra độ ổn định theo nhóm phù hợp.

### 10.1. So sánh metric theo nhóm

Với mỗi nhóm $g$, tính:

$$
support_g,\qquad confidence_g,\qquad lift_g
$$

cùng các số đếm $N_g$, $n_{X,g}$, $n_{Y,g}$ và $n_{XY,g}$.

Không chỉ so sánh tỷ lệ. Nhóm có 20 giao dịch và nhóm có 20.000 giao dịch có độ bất định rất khác nhau.

### 10.2. Simpson's paradox

Một luật có thể có confidence chung cao nhưng confidence trong từng nhóm thấp hơn, hoặc ngược lại. Nguyên nhân có thể do tỷ trọng nhóm và tỷ lệ nền khác nhau.

Ví dụ, nhóm cửa hàng lớn có tỷ lệ mua sản phẩm Y cao và cũng chiếm phần lớn giao dịch chứa X. Gộp toàn bộ cửa hàng có thể làm confidence chung cao dù trong từng loại cửa hàng mối liên hệ yếu hơn.

Khi phát hiện khác biệt, hãy kiểm tra phân tầng, tỷ lệ nền, kích thước mẫu và cách chọn nhóm. Không kết luận nhóm nào có hành vi khác chỉ từ một tỷ lệ gộp.

### 10.3. Nhóm nhỏ và privacy

Không nên báo cáo hoặc triển khai luật quá chi tiết nếu antecedent/consequent chỉ xuất hiện ở vài cá nhân hoặc nhóm rất nhỏ. Ngoài bất ổn thống kê, các tổ hợp item hiếm có thể làm lộ thông tin nhạy cảm khi kết hợp với dữ liệu khác.

Đặt ngưỡng số giao dịch tối thiểu, giới hạn mức chi tiết và tuân thủ quy tắc bảo vệ dữ liệu của tổ chức.

### 10.4. Không chia nhóm tùy tiện sau khi xem kết quả

Nếu thử nhiều cách phân nhóm rồi chỉ báo nhóm có lift cao nhất, ta lại tạo multiple testing. Định nghĩa nhóm nên dựa trên câu hỏi nghiệp vụ và được xác định trước, hoặc phải có một tập đánh giá mới cho phân tích khám phá tiếp theo.

## 11. Thực hành Python: khai phá trên discovery, đánh giá trên holdout

Ví dụ dùng pandas, scikit-learn và mlxtend. Biến transactions là danh sách giao dịch; mỗi giao dịch là danh sách mã item. Để đơn giản, ví dụ chia ngẫu nhiên theo giao dịch và giả định các giao dịch đủ gần độc lập. Nếu cùng khách hàng có nhiều giao dịch hoặc dữ liệu có thứ tự thời gian, thay split bằng group/time split phù hợp.

~~~python
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

# Tao du lieu giao dich gia lap co quan he dong xuat hien.
rng = np.random.default_rng(42)
transactions = []
for _ in range(2000):
    items = set()
    has_bread = rng.random() < 0.42
    if has_bread:
        items.add("bread")
        if rng.random() < 0.68:
            items.add("milk")
    elif rng.random() < 0.12:
        items.add("milk")

    if rng.random() < 0.30:
        items.add("eggs")
    if rng.random() < 0.18:
        items.add("butter")
    if items:
        transactions.append(items)

discovery_tx, holdout_tx = train_test_split(
    transactions,
    test_size=0.30,
    random_state=42,
)

# Chi fit TransactionEncoder va khai pha tren discovery.
encoder = TransactionEncoder()
discovery_array = encoder.fit(discovery_tx).transform(discovery_tx)
discovery_df = pd.DataFrame(
    discovery_array,
    columns=encoder.columns_,
)

frequent = apriori(
    discovery_df,
    min_support=0.05,
    use_colnames=True,
)
rules = association_rules(
    frequent,
    metric="confidence",
    min_threshold=0.30,
)

# Chon va dong bang danh sach ung vien tren discovery.
selected = (
    rules.loc[
        (rules["lift"] >= 1.10)
        & (rules["support"] >= 0.05)
    ]
    .sort_values(
        ["lift", "support"],
        ascending=False,
    )
    .head(10)
    .copy()
)

def evaluate_fixed_rule(transaction_list, antecedent, consequent):
    n_total = len(transaction_list)
    n_x = sum(antecedent.issubset(t) for t in transaction_list)
    n_y = sum(consequent.issubset(t) for t in transaction_list)
    n_xy = sum(
        (antecedent | consequent).issubset(t)
        for t in transaction_list
    )

    support = n_xy / n_total if n_total else np.nan
    confidence = n_xy / n_x if n_x else np.nan
    support_y = n_y / n_total if n_total else np.nan
    lift = (
        confidence / support_y
        if n_x and n_y and support_y > 0
        else np.nan
    )

    return {
        "n_transactions": n_total,
        "n_antecedent": n_x,
        "n_consequent": n_y,
        "n_joint": n_xy,
        "support": support,
        "confidence": confidence,
        "lift": lift,
    }

rows = []
for _, rule in selected.iterrows():
    antecedent = frozenset(rule["antecedents"])
    consequent = frozenset(rule["consequents"])

    discovery_metrics = evaluate_fixed_rule(
        discovery_tx, antecedent, consequent
    )
    holdout_metrics = evaluate_fixed_rule(
        holdout_tx, antecedent, consequent
    )

    rows.append({
        "antecedent": tuple(sorted(antecedent)),
        "consequent": tuple(sorted(consequent)),
        "discovery_support": discovery_metrics["support"],
        "discovery_confidence": discovery_metrics["confidence"],
        "discovery_lift": discovery_metrics["lift"],
        "holdout_n_x": holdout_metrics["n_antecedent"],
        "holdout_n_xy": holdout_metrics["n_joint"],
        "holdout_support": holdout_metrics["support"],
        "holdout_confidence": holdout_metrics["confidence"],
        "holdout_lift": holdout_metrics["lift"],
    })

report = pd.DataFrame(rows)
print(report)
~~~

### 11.1. Ý nghĩa của quy trình

- TransactionEncoder được fit trên discovery; danh sách luật được tạo và chọn trên discovery.
- Hàm evaluate_fixed_rule nhận đúng antecedent/consequent đã khóa rồi đếm trên holdout.
- Holdout không được dùng để sinh luật mới hoặc thay item trong luật.
- Báo n_x và n_xy để người đọc biết confidence dựa trên bao nhiêu giao dịch.
- Nếu luật không có antecedent hoặc consequent trong holdout, metric tương ứng là NaN thay vì tự gán 0.

Ví dụ dữ liệu được sinh ngẫu nhiên chỉ để minh họa cú pháp và có một quan hệ đồng xuất hiện được cài đặt; không dùng kết quả từ dữ liệu giả lập để suy ra mức ổn định thực tế.

## 12. Thực hành Python: bootstrap metric và selection stability

### 12.1. Bootstrap một luật đã cố định trên holdout

Đoạn code sau nhận antecedent/consequent của một luật đã chọn từ discovery, sau đó lấy mẫu lại giao dịch holdout có hoàn lại. Nó không khai phá hoặc thay đổi luật trong quá trình bootstrap.

~~~python
import numpy as np
import pandas as pd

def rule_metrics(transactions, antecedent, consequent):
    n = len(transactions)
    nx = sum(antecedent.issubset(t) for t in transactions)
    ny = sum(consequent.issubset(t) for t in transactions)
    nxy = sum(
        (antecedent | consequent).issubset(t)
        for t in transactions
    )

    if n == 0 or nx == 0 or ny == 0:
        return None

    support = nxy / n
    confidence = nxy / nx
    lift = confidence / (ny / n)
    return {
        "support": support,
        "confidence": confidence,
        "lift": lift,
        "n_x": nx,
        "n_y": ny,
        "n_xy": nxy,
    }

def bootstrap_rule(
    transactions,
    antecedent,
    consequent,
    n_boot=1000,
    random_state=42,
):
    rng = np.random.default_rng(random_state)
    n = len(transactions)
    values = []
    invalid = 0

    for _ in range(n_boot):
        indices = rng.integers(0, n, size=n)
        sample = [transactions[i] for i in indices]
        metrics = rule_metrics(
            sample, antecedent, consequent
        )
        if metrics is None:
            invalid += 1
            continue
        values.append({
            "support": metrics["support"],
            "confidence": metrics["confidence"],
            "lift": metrics["lift"],
        })

    bootstrap_df = pd.DataFrame(values)
    summary = bootstrap_df.quantile([0.025, 0.50, 0.975])
    return summary, invalid / n_boot

# Chon mot luat cu the tu danh sach rules da khai pha tren discovery.
candidate = rules.loc[
    rules["antecedents"].apply(
        lambda items: items == frozenset({"bread"})
    )
    & rules["consequents"].apply(
        lambda items: items == frozenset({"milk"})
    )
]
if candidate.empty:
    raise ValueError("The example rule was not mined on discovery.")

fixed_antecedent = frozenset(candidate.iloc[0]["antecedents"])
fixed_consequent = frozenset(candidate.iloc[0]["consequents"])

summary, invalid_fraction = bootstrap_rule(
    holdout_tx,
    fixed_antecedent,
    fixed_consequent,
    n_boot=1000,
    random_state=7,
)

print("Bootstrap quantiles:")
print(summary)
print("Invalid bootstrap fraction:", invalid_fraction)
~~~

Nếu bootstrap theo khách hàng hoặc theo khối thời gian, thay bước lấy indices bằng cách lấy mẫu các nhóm/khối rồi ghép lại giao dịch. Không dùng bootstrap từng hàng khi các giao dịch trong cùng khách hàng hoặc chuỗi thời gian phụ thuộc mạnh.

### 12.2. Đo tần suất một luật được khai phá lại

Ví dụ tiếp theo lặp lại khai phá trên các mẫu con lấy từ discovery. Tập luật ở mỗi lần chạy được định danh bằng antecedent và consequent đã sắp xếp; hướng luật được giữ nguyên.

~~~python
from collections import Counter
import numpy as np
import pandas as pd
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

rng = np.random.default_rng(123)
selection_counts = Counter()
rule_sets = []
successful_runs = 0
n_runs = 100
sample_size = int(0.80 * len(discovery_tx))

for _ in range(n_runs):
    indices = rng.choice(
        len(discovery_tx),
        size=sample_size,
        replace=False,
    )
    sample_tx = [discovery_tx[i] for i in indices]

    encoder = TransactionEncoder()
    encoded = encoder.fit(sample_tx).transform(sample_tx)
    sample_df = pd.DataFrame(
        encoded,
        columns=encoder.columns_,
    )

    itemsets = apriori(
        sample_df,
        min_support=0.05,
        use_colnames=True,
    )
    if itemsets.empty or not any(
        len(items) > 1 for items in itemsets["itemsets"]
    ):
        rule_sets.append(set())
        successful_runs += 1
        continue

    sample_rules = association_rules(
        itemsets,
        metric="confidence",
        min_threshold=0.30,
    )
    sample_rules = sample_rules.loc[
        (sample_rules["lift"] >= 1.10)
        & (sample_rules["support"] >= 0.05)
    ]

    current_set = set()
    for _, row in sample_rules.iterrows():
        key = (
            tuple(sorted(row["antecedents"])),
            tuple(sorted(row["consequents"])),
        )
        current_set.add(key)
        selection_counts[key] += 1

    rule_sets.append(current_set)
    successful_runs += 1

if successful_runs:
    frequency = pd.DataFrame([
        {
            "antecedent": key[0],
            "consequent": key[1],
            "selection_frequency": count / successful_runs,
        }
        for key, count in selection_counts.items()
    ]).sort_values(
        "selection_frequency",
        ascending=False,
    )
    print(frequency.head(20))

    jaccard_values = []
    for i in range(len(rule_sets)):
        for j in range(i + 1, len(rule_sets)):
            union = rule_sets[i] | rule_sets[j]
            if not union:
                continue
            intersection = rule_sets[i] & rule_sets[j]
            jaccard_values.append(
                len(intersection) / len(union)
            )

    print(
        "Median pairwise Jaccard:",
        np.median(jaccard_values) if jaccard_values else np.nan,
    )
else:
    print("No successful mining runs.")
~~~

Trong ví dụ, mọi lần khai phá dùng cùng min_support, min_confidence và điều kiện lift. Nếu thay các ngưỡng giữa các lần chạy, selection frequency sẽ trộn lẫn độ ổn định do lấy mẫu với độ nhạy do thay cấu hình.

### 12.3. Diễn giải kết quả bootstrap và selection

- Khoảng bootstrap hẹp cho thấy metric của luật cố định ít biến động do lấy mẫu theo cách resampling đã chọn.
- Khoảng rộng hoặc nhiều lần bootstrap không hợp lệ cho thấy bằng chứng yếu hoặc luật quá hiếm.
- Selection frequency cao cho thấy luật thường được khai phá lại dưới pipeline và tỷ lệ subsampling đã chọn.
- Jaccard cao cho thấy các lần chạy tạo tập luật giống nhau hơn.
- Không chỉ số nào chứng minh quan hệ nhân quả hoặc bảo đảm luật hữu ích trong mọi giai đoạn tương lai.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Khai phá lại luật trên holdout rồi báo cáo như kiểm chứng | Holdout bị dùng để lựa chọn luật. | Khóa antecedent/consequent trước khi tính metric holdout. |
| Chỉ báo confidence mà không báo số đếm | Luật 5/5 trông chắc chắn như luật 900/1.000. | Báo $n_X$, $n_{XY}$, support và khoảng bất định. |
| Chọn top lift trên discovery và tin điểm đó | Winner's curse do nhiều luật được thử. | Xác nhận trên holdout độc lập và cân nhắc multiple testing. |
| Đảo chiều luật trên holdout | Thực chất đã thay đổi giả thuyết. | Giữ nguyên hướng $X\Rightarrow Y$. |
| Chỉnh luật sau khi xem test | Test không còn độc lập. | Dùng validation cho lựa chọn, test cuối cho đánh giá một lần. |
| Bootstrap từng giao dịch dù có khách hàng lặp | Khoảng bất định quá hẹp do bỏ qua phụ thuộc. | Bootstrap theo khách hàng, nhóm hoặc khối thời gian. |
| Bỏ các lần bootstrap không hợp lệ mà không báo | Khoảng kết quả có thể lạc quan. | Báo tỷ lệ không hợp lệ và lý do. |
| So sánh cluster/rule ID dạng chuỗi tùy ý | Không nhận ra itemset giống nhưng ID khác. | Chuẩn hóa tập item và giữ hướng luật. |
| Tính Jaccard sau khi gộp luật gần giống tùy ý | Làm stability cao giả tạo. | Định nghĩa exact/approximate matching trước phân tích. |
| Chỉ kiểm tra metric trung bình toàn kỳ | Che khuất drift hoặc mùa vụ. | Báo metric theo cửa sổ và nhóm phù hợp. |
| Gộp các giao dịch có định nghĩa khác nhau | Support/confidence không còn so sánh được. | Cố định transaction definition và pipeline. |
| Xem lift > 1 là quan hệ có ý nghĩa | Lift không tự thể hiện bất định hay giá trị nghiệp vụ. | Xem số đếm, khoảng bất định, kiểm định và bối cảnh. |
| Xem luật kết hợp là quan hệ nhân quả | Có thể dẫn đến hành động sai. | Dùng luật để tạo giả thuyết; thử nghiệm riêng để đánh giá tác động. |

## 14. Bài tập tự luyện

### Bài 1 — Tính lại luật trên holdout

Một luật $X\Rightarrow Y$ có kết quả trên holdout 800 giao dịch:

- $n_X=120$.
- $n_Y=200$.
- $n_{XY}=48$.

a. Tính support.

b. Tính confidence.

c. Tính lift.

d. Diễn giải luật theo dữ liệu, không dùng ngôn ngữ nhân quả.

### Bài 2 — So sánh discovery và holdout

Một luật có confidence 0,80 và lift 2,5 trên discovery. Trên holdout, confidence là 0,50 và lift là 1,4.

a. Tính chênh lệch confidence và lift.

b. Luật có còn thể hiện đồng xuất hiện cao hơn mức nền không?

c. Nêu hai thông tin cần xem trước khi kết luận luật đã mất ổn định.

### Bài 3 — Số đếm và độ bất định

Hai luật có confidence:

- Luật A: 10/10.
- Luật B: 800/1.000.

a. Luật nào có confidence mẫu cao hơn?

b. Vì sao chưa thể nói A ổn định hơn B?

c. Nêu một phương pháp lượng hóa độ bất định của confidence.

### Bài 4 — Chia dữ liệu

Một khách hàng có 40 giao dịch trong 6 tháng. Mục tiêu là đánh giá luật trên khách hàng mới.

a. Vì sao chia ngẫu nhiên theo giao dịch có thể gây rò rỉ?

b. Nên chia theo đơn vị nào?

c. Nếu mục tiêu là dự đoán giao dịch tương lai của khách hàng hiện hữu, cách chia nào phù hợp hơn?

### Bài 5 — Bootstrap

Trong 1.000 lần bootstrap, 920 lần tính được lift; 80 lần không có giao dịch chứa consequent.

a. Tỷ lệ bootstrap không hợp lệ là bao nhiêu?

b. Điều này gợi ý gì về độ phổ biến của consequent trong holdout?

c. Có nên âm thầm loại 80 lần này và chỉ báo khoảng lift của 920 lần còn lại không?

### Bài 6 — Selection stability

Một luật xuất hiện trong 72 trên 100 lần khai phá lại bằng các mẫu con.

a. Tính selection frequency.

b. Con số này có nghĩa là xác suất luật đúng bằng 72% không?

c. Nêu hai yếu tố cần giữ cố định để so sánh công bằng.

### Bài 7 — Jaccard

Hai lần khai phá cho tập luật $R_A$ và $R_B$:

$$
R_A=\{r_1,r_2,r_3,r_4\},
\qquad
R_B=\{r_2,r_3,r_5\}.
$$

a. Tính Jaccard similarity.

b. Diễn giải kết quả.

c. Nếu hai luật khác itemset một mục nhưng gần tương đương nghiệp vụ, cần làm gì trước khi tính approximate matching?

### Bài 8 — Multiple testing

Một nhóm phân tích khai phá 50.000 luật rồi chọn 20 luật có lift cao nhất trên discovery.

a. Vì sao điểm lift của 20 luật có thể lạc quan?

b. Holdout được dùng như thế nào để giảm thiên lệch này?

c. Vì sao vẫn cần cẩn thận nếu liên tục điều chỉnh luật sau mỗi lần xem holdout?

### Bài 9 — Temporal stability

Một luật có lift 2,2 ở quý 1, 2,0 ở quý 2, 1,1 ở quý 3 và 2,1 ở quý 4.

a. Có thể kết luận luật suy giảm vĩnh viễn không?

b. Nêu hai giả thuyết có thể giải thích quý 3 khác biệt.

c. Đề xuất cách kiểm tra.

### Gợi ý tự đối chiếu

1. (a) Support = 48/800 = 0,06. (b) Confidence = 48/120 = 0,40. (c) Support(Y) = 200/800 = 0,25; lift = 0,40/0,25 = 1,6. (d) Trong holdout, 6% giao dịch chứa cả X và Y; 40% giao dịch có X cũng có Y; mức đồng xuất hiện cao gấp 1,6 lần tỷ lệ nền của Y.
2. (a) Delta confidence = −0,30; delta lift = −1,1. (b) Có, lift 1,4 vẫn lớn hơn 1 trong mẫu holdout. (c) Xem số đếm/CI, kích thước holdout, drift, định nghĩa transaction và tỷ lệ nền của Y.
3. (a) A có confidence mẫu 100%, B là 80%. (b) A chỉ có 10 giao dịch antecedent nên ước lượng dễ dao động. (c) Wilson interval hoặc bootstrap phù hợp đơn vị độc lập.
4. (a) Giao dịch của cùng khách hàng có thể tương quan và xuất hiện ở cả hai tập. (b) Chia theo customer ID. (c) Chia theo thời gian, giữ các giao dịch cũ trong discovery và các giao dịch sau mốc trong holdout.
5. (a) 80/1.000 = 8%. (b) Consequent có thể hiếm hoặc không xuất hiện trong nhiều mẫu bootstrap. (c) Không; phải báo tỷ lệ không hợp lệ và thận trọng với lift.
6. (a) 72/100 = 0,72. (b) Không; đây là tần suất được chọn dưới quy trình resampling cụ thể. (c) Giữ cố định preprocessing, thuật toán, ngưỡng khai phá và tỷ lệ subsampling.
7. (a) Giao có 2 luật, hợp có 5 luật nên Jaccard = 2/5 = 0,4. (b) Hai tập chia sẻ 40% luật theo exact matching. (c) Định nghĩa trước tiêu chí gần giống và cách ghép luật, rồi mới phân tích.
8. (a) Chọn cực đại trong 50.000 ứng viên tạo winner's curse. (b) Khóa 20 luật rồi tính lại trên holdout chưa dùng để lựa chọn. (c) Việc chỉnh sửa liên tục biến holdout thành validation; cần test cuối riêng.
9. (a) Không; quý 4 phục hồi và có thể có mùa vụ. (b) Khuyến mãi, thay đổi cơ cấu sản phẩm, thay đổi khách hàng hoặc pipeline. (c) So sánh cùng mùa, xem số đếm và tỷ lệ nền, kiểm tra sự kiện vận hành và khoảng bất định.

## 15. Checklist kiểm tra độ ổn định của luật

- [ ] Đã xác định rõ đơn vị transaction và cách tạo item?
- [ ] Đã chọn discovery/validation/test theo khách hàng hoặc thời gian phù hợp?
- [ ] Danh sách luật, antecedent, consequent và hướng luật đã được khóa trước holdout?
- [ ] Đã tính lại support, confidence và lift từ số đếm holdout?
- [ ] Đã báo cả $N$, $n_X$, $n_Y$ và $n_{XY}$?
- [ ] Đã xử lý mẫu số bằng 0 hoặc luật quá hiếm?
- [ ] Đã lượng hóa bất định bằng Wilson/bootstrap phù hợp?
- [ ] Bootstrap dùng đúng đơn vị độc lập hoặc block?
- [ ] Đã phân biệt metric stability và rule-selection stability?
- [ ] Đã kiểm tra selection frequency và Jaccard khi cần?
- [ ] Đã giữ cố định pipeline/ngưỡng trong các lần resampling?
- [ ] Đã kiểm tra temporal stability và mùa vụ?
- [ ] Đã xem khác biệt theo nhóm và rủi ro Simpson's paradox?
- [ ] Đã xem multiple testing và selection bias?
- [ ] Test cuối chưa bị dùng để tinh chỉnh luật?
- [ ] Đã lưu phiên bản dữ liệu, transaction definition, luật và metric?
- [ ] Đã xác định tiêu chí theo dõi, suy giảm và ngừng sử dụng luật?

## 16. Tổng kết

Luật kết hợp có support, confidence hoặc lift cao trên discovery chưa chắc ổn định trên dữ liệu mới. Cần đóng băng antecedent/consequent và tính lại số đếm cùng các chỉ số trên holdout. Luôn báo số giao dịch hỗ trợ luật vì confidence 100% trên 5 giao dịch không có cùng độ tin cậy với 90% trên 1.000 giao dịch.

Wilson có thể lượng hóa bất định của support/confidence dưới giả định phù hợp; bootstrap giúp đánh giá đồng thời các chỉ số như lift và phải resample đúng đơn vị độc lập. Lặp lại khai phá trên các mẫu con cho biết luật được chọn thường xuyên đến đâu; selection frequency và Jaccard mô tả độ ổn định của tập luật theo một pipeline cụ thể.

Đánh giá theo thời gian và nhóm giúp phát hiện drift, mùa vụ và khác biệt bị che khuất khi gộp dữ liệu. Multiple testing, leakage và việc tái sử dụng holdout có thể làm kết quả lạc quan. Vì vậy cần tách discovery, validation và test, xác định tiêu chí trước, giữ test độc lập và lưu phiên bản luật.

**Một luật đáng tin cậy hơn khi các chỉ số và số đếm được tái hiện trên dữ liệu độc lập, độ bất định được báo rõ và phạm vi áp dụng được xác định — không chỉ vì luật có điểm cao trong lần khai phá đầu tiên.**
