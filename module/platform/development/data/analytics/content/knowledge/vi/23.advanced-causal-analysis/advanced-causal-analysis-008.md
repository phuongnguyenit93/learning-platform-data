# Phân tích độ nhạy và giới hạn áp dụng kết quả cho nhóm khác

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **độ bất định thống kê**, **độ bất định do giả định nhận diện nhân quả** và **độ bất định khi áp dụng kết quả từ quần thể nghiên cứu sang quần thể đích**.
2. Phát biểu đúng **ATE ở quần thể nghiên cứu**, **ATE ở quần thể đích**, **tác động theo nhóm (CATE)** và các câu hỏi ra quyết định tương ứng.
3. Xác định **effect modifier** và giải thích vì sao một tác động trung bình có thể thay đổi khi tỷ trọng các nhóm trong quần thể thay đổi.
4. Dùng **standardization/transport formula** và **importance weighting** để chuyển một ước lượng tác động từ mẫu thử nghiệm sang quần thể đích, khi các giả định phù hợp.
5. Kiểm tra **overlap/positivity, consistency, measurement invariance, selection và khả năng thay đổi cơ chế tác động**, nhận diện trường hợp **không thể suy rộng đáng tin**.
6. Xây dựng phân tích độ nhạy định lượng cho **unmeasured confounding** bằng một mô hình bias đơn giản, và cho **effect shift** khi áp dụng sang môi trường khác.
7. Diễn giải đúng **E-value, negative controls, placebo checks, Rosenbaum bounds** và các kiểm tra độ nhạy theo thiết kế như DiD/RDD, mà không coi chúng là bằng chứng tuyệt đối.
8. Viết mã **Python và R** tái lập phép tính; báo cáo kết quả cùng giả định, kiểm tra chất lượng dữ liệu, giới hạn và hành động tiếp theo.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng **Python hoặc R** để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Phân tích nhân quả nâng cao**, câu hỏi không dừng ở **“ước lượng tác động là bao nhiêu?”** mà phải hỏi tiếp **“nó phụ thuộc vào giả định nào, và có còn áp dụng được khi khách hàng, thời gian, sản phẩm hoặc thị trường thay đổi?”**

**Ý chính:** Một ước lượng có CI hẹp vẫn có thể sai nếu bỏ sót biến gây nhiễu; một tác động được nhận diện tốt trong thử nghiệm vẫn có thể **không vận chuyển được** sang nhóm khách hàng khác. Phân tích độ nhạy biến những lo ngại này thành **các kịch bản, ngưỡng và giới hạn minh bạch** thay vì che chúng sau một con số trung bình.

## 1. Ba loại câu hỏi khác nhau trước khi ra quyết định

Giả sử một nền tảng đặt dịch vụ **giả định** thử tính năng **nhắc đặt hàng** (A=1) so với không nhắc (A=0). Kết quả Y=1 khi người dùng đặt ít nhất một đơn trong **7 ngày** từ thời điểm phân nhóm.

Ba câu hỏi dễ bị đánh đồng:

| Câu hỏi | Đối tượng | Cần kiểm chứng |
| --- | --- | --- |
| **Quan sát** | Trong dữ liệu, tỷ lệ đặt hàng nhóm A=1 khác A=0 bao nhiêu? | Grain, mẫu số, kết quả và sự chọn nhóm. |
| **Nhân quả nội bộ** | Nếu **can thiệp** A=1 thay vì A=0 trên **quần thể nghiên cứu**, xác suất đặt hàng thay đổi bao nhiêu? | Thiết kế phân bổ và các giả định nhận diện. |
| **Áp dụng ra ngoài** | Nếu triển khai tính năng cho **quần thể đích khác**, tác động trung bình sẽ là bao nhiêu? | Hiệu ứng theo nhóm, tỷ trọng quần thể đích, khả năng vận chuyển và overlap. |

Một mô hình có khả năng **dự báo Y tốt** không tự trả lời câu hỏi nhân quả thứ hai. Một thử nghiệm ngẫu nhiên làm tốt câu hỏi thứ hai chưa chắc đủ cho câu hỏi thứ ba.

### 1.1. Đơn vị đo và định nghĩa can thiệp

Trong toàn bộ tình huống thử nghiệm chính:

- **Grain:** một người dùng đủ điều kiện; mỗi user_id được phân bổ một lần.
- **A:** được **gán** gửi lời nhắc đặt hàng theo một phiên bản, thời điểm và kênh gửi xác định. Để minh họa, giả định gán và thực hiện treatment nhất quán, không có noncompliance.
- **Y:** có ít nhất một đơn hợp lệ trong **7 ngày sau phân bổ**, nhận giá trị 0/1.
- **X:** nhóm khách **mới** hoặc **quay lại**, được xác định **trước** treatment.
- **S:** ký hiệu thuộc **mẫu thử nghiệm nguồn** (S=1) hoặc **quần thể triển khai đích** (S=0).
- **Quần thể nguồn:** người dùng tham gia thử nghiệm trong một giai đoạn và phạm vi cụ thể.
- **Quần thể đích:** nhóm khách hàng mà doanh nghiệp muốn triển khai tính năng ở giai đoạn tiếp theo.

Nếu có nhiều phiên truy cập của một người dùng, **không coi các phiên là các đơn vị độc lập mới** khi estimand là tỷ lệ người dùng đặt hàng. Người mới được phân bổ hôm qua **chưa đủ cửa sổ 7 ngày** để xem là không chuyển đổi cuối cùng.

### 1.2. Potential outcomes và estimand

Với người dùng i:

\[
Y_i(1)=\text{kết quả nếu người dùng i được gán A=1},
\]

\[
Y_i(0)=\text{kết quả nếu người dùng i được gán A=0}.
\]

Mỗi người chỉ quan sát một trạng thái tại một thời điểm. Ta quan tâm:

\[
\tau_{\mathrm{source}}
=E[Y(1)-Y(0)\mid S=1],
\]

\[
\boxed{
\tau_{\mathrm{target}}
=E[Y(1)-Y(0)\mid S=0].
}
\]

Với Y nhị phân, hai đại lượng là **chênh lệch nguy cơ/xác suất**, thường báo bằng **điểm phần trăm (percentage points, pp)**.

Nếu phân khúc X được xem xét:

\[
\tau(x)
=E[Y(1)-Y(0)\mid X=x].
\]

Đại lượng này là **conditional average treatment effect (CATE)**. Khi xác định ở **nguồn**, viết:

\[
\tau_{\mathrm{source}}(x)
=E[Y(1)-Y(0)\mid X=x,S=1].
\]

Không mặc định \(\tau_{\mathrm{source}}=\tau_{\mathrm{target}}\). Ngay cả khi \(\tau_{\mathrm{source}}(x)=\tau_{\mathrm{target}}(x)\) ở từng x, **tỷ trọng X khác nhau** vẫn có thể làm ATE tổng thể khác.

### 1.3. Total effect khác effect của người tuân thủ

Nếu A được **gán** gửi lời nhắc nhưng một số người không nhận được vì lỗi kỹ thuật, tác động của **assignment** (intention-to-treat, ITT) khác tác động của **thực nhận**. Không thay biến được gán bằng biến thực nhận rồi mặc định kết quả vẫn có giá trị ngẫu nhiên hóa; noncompliance có thể đòi phân tích riêng.

Trong ví dụ chính, ta cố ý **giả định assignment nhất quán với treatment được nghiên cứu** để tập trung vào **sensitivity và transportability**.

## 2. Bất định thống kê không phải toàn bộ bất định nhân quả

| Nguồn bất định/sai lệch | Ví dụ | CI thông thường có tự xử lý không? |
| --- | --- | --- |
| **Sampling variability** | Chỉ quan sát 50 người dùng mỗi nhóm điều trị trong một tầng. | CI/SE phù hợp có thể mô tả phần này dưới thiết kế. |
| **Unmeasured confounding** | Ý định mua U ảnh hưởng cả việc được gửi thông báo lẫn đặt hàng trong nghiên cứu quan sát. | **Không.** CI quanh ước lượng biased vẫn có thể hẹp. |
| **Selection bias** | Chỉ có outcome của người trả lời khảo sát, mà trả lời bị ảnh hưởng bởi A và Y. | **Không tự động.** Cần mô hình selection/thiết kế phù hợp. |
| **Measurement bias** | Kênh A ghi nhận đơn trễ hơn kênh B. | **Không.** Cần đối soát logging/cửa sổ. |
| **Model misspecification** | Mô hình bỏ tương tác A×X khi hiệu quả khác rõ theo X. | CI từ mô hình sai không bảo đảm đúng estimand. |
| **Transportability** | Tỷ trọng khách mới tăng mạnh ở môi trường triển khai. | CI chỉ tính từ nguồn **không tự mô tả sai lệch suy rộng**. |
| **Time drift/implementation** | Nội dung thông báo thay đổi, chính sách ưu đãi hoặc nguồn khách khác. | Cần giả định/kịch bản mới, không chỉ tăng n nguồn. |

**Phân tích độ nhạy (sensitivity analysis)** không phải một kiểm định kiểm tra xem giả định đúng hay sai. Nó hỏi:

> “Nếu giả định bị vi phạm ở **mức độ hợp lý nào đó**, kết quả và quyết định sẽ đổi ra sao?”

Phân tích tốt cần nêu **tham số nhạy cảm**, phạm vi có lý do, estimand giữ cố định hay thay đổi và điểm mà **kết luận đảo chiều**.

## 3. Tình huống A: thử nghiệm nguồn và quần thể đích

Đây là **bộ dữ liệu giả định thứ nhất**. Nhóm nguồn làm thử nghiệm ngẫu nhiên hóa **trong từng tầng X**: khách **mới** và **quay lại**, mỗi tầng 100 người, phân đều 50 người A=1 và 50 người A=0. Mỗi người có kết quả Y nhị phân sau đủ 7 ngày.

### 3.1. Bảng số liệu thử nghiệm nguồn

| X trước treatment | A | Người dùng n | Đặt hàng x | Không đặt n − x | Tỷ lệ x/n |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Khách mới** | 0 | **50** | **5** | **45** | **10%** |
| **Khách mới** | 1 | **50** | **10** | **40** | **20%** |
| **Khách quay lại** | 0 | **50** | **20** | **30** | **40%** |
| **Khách quay lại** | 1 | **50** | **35** | **15** | **70%** |
| **Tổng** | — | **200** | **70** | **130** | **35%** |

Đối soát:

- Nguồn có **100 khách mới và 100 khách quay lại**.
- Nhóm **A=1:** 100 người, **45 chuyển đổi**.
- Nhóm **A=0:** 100 người, **25 chuyển đổi**.
- Tổng **70 chuyển đổi** trên 200 người; 130 không chuyển đổi.
- Định nghĩa conversion, thời điểm phân bổ và cửa sổ 7 ngày **giống nhau** giữa các ô.

Để tập trung vào suy rộng, tạm giả định randomization triển khai đúng, không có interference, không có mất kết quả theo nhóm và dữ liệu đủ kỳ. Các **ước lượng theo ô vẫn chịu sampling variability**; con số đẹp không biến chúng thành tham số quần thể được biết chắc.

### 3.2. Kết quả trong quần thể nguồn

Theo nhóm khách mới:

\[
\widehat\tau_{\mathrm{new}}
=\frac{10}{50}-\frac{5}{50}
=0{,}20-0{,}10
=\boxed{+0{,}10=+10\ \text{pp}}.
\]

Theo nhóm quay lại:

\[
\widehat\tau_{\mathrm{returning}}
=\frac{35}{50}-\frac{20}{50}
=0{,}70-0{,}40
=\boxed{+0{,}30=+30\ \text{pp}}.
\]

Chênh lệch điểm ước lượng giữa CATE hai tầng là **20 pp**. Điều này gợi ý **effect heterogeneity**, nhưng cần nhớ **hai CATE đều có sai số lấy mẫu**; một chênh lệch quan sát không tự chứng minh tương tác treatment×segment trong quần thể.

Trong mẫu nguồn, tỷ trọng X là:

\[
P_{\mathrm{source}}(X=\text{new})=0{,}5,
\qquad
P_{\mathrm{source}}(X=\text{returning})=0{,}5.
\]

ATE nguồn ước lượng:

\[
\begin{aligned}
\widehat\tau_{\mathrm{source}}
&=0{,}5(0{,}10)+0{,}5(0{,}30)\\
&=\boxed{0{,}20=+20\ \text{pp}}.
\end{aligned}
\]

Đối chiếu trực tiếp:

\[
\frac{45}{100}-\frac{25}{100}
=45\%-25\%=\boxed{+20\ \text{pp}}.
\]

Trong bộ dữ liệu thiết kế cân bằng này, **chênh lệch tỷ lệ chung trùng với chuẩn hóa theo cơ cấu nguồn 50/50**.

### 3.3. Môi trường triển khai có cơ cấu khác

Giả sử đợt triển khai tới dự kiến **1.000 người dùng đủ điều kiện**, gồm:

| Nhóm X | Nguồn thử nghiệm | Quần thể đích |
| --- | ---: | ---: |
| **Khách mới** | **50%** (100/200) | **80%** (800/1.000) |
| **Khách quay lại** | **50%** (100/200) | **20%** (200/1.000) |
| **Tổng** | **100%** | **100%** |

Tình huống này **không thêm 1.000 kết quả Y thực tế**. Ta chỉ biết hoặc dự kiến **cơ cấu X của quần thể đích**; các tỷ lệ chuyển đổi dưới A=1/A=0 ở đích **chưa quan sát được**.

Nếu tác động theo nhóm không thay đổi giữa nguồn và đích:

\[
\boxed{
\tau_{\mathrm{target}}(x)
=\tau_{\mathrm{source}}(x)
},
\]

thì có thể **chuẩn hóa** CATE của nguồn theo phân bố X ở đích.

### 3.4. ATE đích bằng standardization

\[
\widehat\mu_{\mathrm{target}}(1)
=0{,}8(0{,}20)+0{,}2(0{,}70)
=0{,}16+0{,}14
=\boxed{0{,}30=30\%}.
\]

\[
\widehat\mu_{\mathrm{target}}(0)
=0{,}8(0{,}10)+0{,}2(0{,}40)
=0{,}08+0{,}08
=\boxed{0{,}16=16\%}.
\]

Chênh lệch trên quần thể đích:

\[
\begin{aligned}
\widehat\tau_{\mathrm{target}}
&=0{,}30-0{,}16\\
&=0{,}8(0{,}10)+0{,}2(0{,}30)\\
&=\boxed{0{,}14=+14\ \text{pp}}.
\end{aligned}
\]

**Điểm học trọng tâm:** ATE nguồn **+20 pp**, còn ATE áp dụng theo cơ cấu đích **+14 pp**, dù **CATE theo từng nhóm được giả định không đổi**. Ta không nên lấy một con số +20 pp từ thử nghiệm nguồn và áp thẳng cho môi trường có **80% khách mới** nếu nhóm mới hưởng lợi ít hơn.

### 3.5. Diễn giải cho 1.000 người dùng — không quên giới hạn

Nếu triển khai cho đúng 1.000 người đủ điều kiện, tỷ lệ nền theo chuẩn hóa là **16%**, và tỷ lệ nếu điều trị toàn bộ là **30%**:

\[
\begin{aligned}
\text{Số chuyển đổi kỳ vọng nếu A=0}&=1.000(0{,}16)=160,\\
\text{Số chuyển đổi kỳ vọng nếu A=1}&=1.000(0{,}30)=300,\\
\text{Chuyển đổi tăng thêm kỳ vọng}&=300-160
=\boxed{140}.
\end{aligned}
\]

**140 là kỳ vọng chênh lệch, không phải chắc chắn sẽ có đúng 140 đơn tăng thêm.** Nó phụ thuộc vào việc cơ cấu khách là 80/20, treatment và outcome giữ nghĩa cũ, không có spillover và **tác động theo X có thể vận chuyển**. Không được mô tả 140 như số chuyển đổi **đã quan sát** ở đích.

## 4. DAG và cơ chế chọn vào quần thể nghiên cứu

### 4.1. Ký hiệu S cho nguồn và đích

Trong một nghiên cứu thử nghiệm nguồn:

- **S=1**: người tham gia nghiên cứu nguồn.
- **S=0**: người thuộc quần thể đích cần suy rộng.
- **X**: các biến baseline có thể liên quan cả khả năng thuộc nguồn lẫn kết quả/tác động.
- **A**: treatment được phân bổ ngẫu nhiên **trong S=1**, theo giả định thiết kế.
- **Y**: outcome.

~~~mermaid
flowchart LR
    X["X: Nhóm khách trước treatment"] --> S["S: Thuộc thử nghiệm nguồn"]
    X --> Y["Y: Đặt hàng"]
    A["A: Nhận nhắc đặt"] --> Y
~~~

Đây là sơ đồ **đơn giản hóa** để nhắc rằng **thành phần X của nguồn và đích có thể khác**. Sơ đồ không vẽ một đường X→A trong thử nghiệm nguồn vì A được **ngẫu nhiên hóa trong từng tầng X**. Tương tác A×X trong hiệu ứng có thể hiện diện **mà chỉ nhìn một DAG các cạnh đơn giản không thấy độ mạnh của tác động**; DAG nói về cấu trúc, không mã hóa các trị số CATE.

### 4.2. Selection vào thử nghiệm khác selection theo outcome

Có nhiều cơ chế chọn mẫu:

1. **S phụ thuộc X trước treatment:** ví dụ thử nghiệm tuyển nhiều khách quay lại hơn môi trường triển khai. Có thể điều chỉnh khác biệt thành phần nếu X là effect modifier liên quan và đủ overlap.
2. **S phụ thuộc Y hoặc khả năng có Y:** ví dụ chỉ có số liệu của người hoàn tất khảo sát sau đặt hàng. Khi chọn theo collider/outcome, phân tích nguồn và suy rộng có thể sai phức tạp hơn điều chỉnh X.
3. **S phụ thuộc U chưa đo:** người dễ tiếp cận thử nghiệm có ý định mua cao, và U còn làm treatment có tác động khác. Chuẩn hóa theo X đã đo có thể chưa đủ.
4. **S phụ thuộc triển khai:** nguồn gửi thông báo bằng công nghệ khác, đích có tỷ lệ giao thông báo thấp. Đây có thể là **khác treatment thực tế**, không chỉ khác cơ cấu khách.

**Đừng dùng từ “representative” chung chung.** Hãy hỏi nguồn khác đích ở **biến nào liên quan đến hiệu ứng**, biến đó có được đo **nhất quán** không và dữ liệu có bao phủ các mức X của đích không.

## 5. Điều kiện để vận chuyển tác động từ nguồn sang đích

### 5.1. Nhận diện nhân quả trong nguồn

Với thử nghiệm ngẫu nhiên hóa trong từng tầng X, điều kiện lý tưởng:

\[
(Y(0),Y(1))\perp A
\mid X,S=1.
\]

Điều này gắn với thiết kế **randomization trong nguồn**; còn cần consistency, outcome được đo đầy đủ, treatment positivity và những điều kiện khác của estimand.

Khi phù hợp:

\[
\tau_{\mathrm{source}}(x)
=E[Y\mid A=1,X=x,S=1]
-E[Y\mid A=0,X=x,S=1].
\]

Trong nghiên cứu quan sát thay vì thử nghiệm, điều kiện trao đổi có điều kiện này còn cần giải quyết **confounding**, không tự có chỉ vì đưa X vào mô hình.

### 5.2. Giả định ổn định tác động có điều kiện giữa hai môi trường

Để vận chuyển **ATE**, điều kiện trọng tâm có thể viết:

\[
\boxed{
E[Y(1)-Y(0)\mid X=x,S=0]
=
E[Y(1)-Y(0)\mid X=x,S=1].
}
\]

Nghĩa là **sau khi phân nhóm theo X**, tác động trung bình không đổi giữa nguồn và đích.

Đây là **mean effect transportability**. Điều kiện mạnh hơn:

\[
E[Y(a)\mid X=x,S=0]
=E[Y(a)\mid X=x,S=1],
\quad a\in\{0,1\},
\]

cho phép vận chuyển **riêng tỷ lệ dưới mỗi treatment** như 30% và 16% ở mục 3.4.

**Phân biệt rất quan trọng:** để suy rộng **chênh lệch ATE**, chỉ cần giả định thích hợp về **chênh lệch tác động theo X** cùng các điều kiện nhận diện khác; để diễn giải riêng **mức 30% và 16%**, phải biện minh sự ổn định của **hai mean potential outcome theo X**, hoặc có thông tin đích hỗ trợ việc ước lượng mức nền.

Nếu **baseline risk** ở đích thay đổi nhưng **risk difference theo X** giữ nguyên, ATE có thể vẫn vận chuyển được, trong khi **tỷ lệ tuyệt đối nếu A=0/A=1 ở đích không nhất thiết bằng 16%/30%**. Những số 160 và 300 chuyển đổi riêng rẽ trong mục 3.5 vì thế dựa trên **giả định mạnh hơn**; **chênh lệch tăng thêm 140** chỉ cần giả định phù hợp về effect difference.

### 5.3. Positivity/overlap nguồn–đích

Nếu một nhóm X có xác suất dương trong đích, cần có dữ liệu nguồn đủ để nhận diện hiệu ứng ở nhóm ấy:

\[
P(S=1\mid X=x)>0
\quad\text{cho mọi x trong support của target}.
\]

Trong một thử nghiệm phân tầng, cũng cần:

\[
0<P(A=1\mid X=x,S=1)<1.
\]

Trong ví dụ, có 50 người điều trị và 50 đối chứng ở **mỗi segment**, nên **overlap thực nghiệm theo X** tồn tại. Nhưng mỗi ô chỉ có **50 người**; positivity không bảo đảm **ước lượng chính xác** và không loại trừ thiếu overlap nếu còn effect modifier chưa đo.

**Nếu đích gồm một phân khúc “doanh nghiệp” không xuất hiện trong nguồn**, công thức chuẩn hóa theo nhóm mới/quay lại **không tự ước lượng được tác động của phân khúc doanh nghiệp**. Mọi kết quả trong nhóm vắng mặt là **ngoại suy dựa trên mô hình**; cần công bố hoặc thu thập dữ liệu mới.

### 5.4. Consistency, phiên bản treatment và interference

Để gọi A là một can thiệp đủ rõ, phải giữ được:

- Nội dung thông báo, ưu đãi, kênh, tần suất, thời điểm và điều kiện nhận.
- Định nghĩa đơn thành công, thời hạn 7 ngày, chính sách hoàn/hủy.
- Hệ thống gửi thông báo thực tế đủ giống nhau.

Nếu trong nguồn thông báo chỉ nhắc đặt mà ở đích có thêm mã giảm giá lớn, **đó có thể là treatment khác**. Không thể gọi chênh lệch hiệu quả là thất bại của phương pháp cân trọng số.

Nếu chương trình nhắc đặt làm **hết hàng hoặc quá tải**, kết quả của một người có thể phụ thuộc số người khác cũng nhận nhắc; đó là **interference**. Khi quy mô từ 200 lên 1.000 người, tình trạng này có thể khác. Mô hình potential outcomes cá thể đơn giản cần được đánh giá lại.

### 5.5. Target population được định nghĩa thế nào?

“Áp dụng cho nhóm khác” phải trả lời:

1. Nhóm khác theo **phân khúc, sản phẩm, khu vực, thời điểm hay chính sách**?
2. Người dùng có đủ điều kiện giống trong thử nghiệm không?
3. Quần thể đích có bao gồm người không thể nhận thông báo hoặc người đã mua trước thời điểm phân nhóm không?
4. Tỷ trọng X của đích là số **đã xác minh** hay chỉ là **dự báo**?
5. Cửa sổ đo và cơ chế tracking có giống không?

Nếu quần thể đích thay đổi giữa các câu hỏi, **ATE đích cũng đổi estimand**. Phải ghi mốc thời gian, tiêu chí eligibility và nguồn phân bố X thay vì chỉ ghi “ATE mới”.

## 6. Standardization và importance weighting

### 6.1. Công thức transport theo effect modifier X

Với các tầng rời rạc X:

\[
\boxed{
\tau_{\mathrm{target}}
=\sum_x
\tau_{\mathrm{source}}(x)\,
P_{\mathrm{target}}(X=x)
}
\]

nếu điều kiện nhận diện trong nguồn, tính ổn định tác động có điều kiện và overlap thỏa. Với X liên tục, thay tổng bằng **tích phân theo phân phối X ở đích**.

Trong ví dụ:

\[
\underbrace{0{,}8}_{\text{target new}}
\times
\underbrace{0{,}10}_{\text{source effect new}}
+
\underbrace{0{,}2}_{\text{target returning}}
\times
\underbrace{0{,}30}_{\text{source effect returning}}
=0{,}14.
\]

### 6.2. Importance weights theo sự khác biệt phân phối X

Đặt:

\[
p_s(x)=P(X=x\mid S=1),\qquad
p_t(x)=P(X=x\mid S=0).
\]

Nếu \(p_s(x)>0\) ở mọi x có \(p_t(x)>0\), trọng số thay đổi phân bố là:

\[
\boxed{w(x)=\frac{p_t(x)}{p_s(x)}}.
\]

Trong dữ liệu chính:

| X | p_source | p_target | \(w=p_t/p_s\) |
| --- | ---: | ---: | ---: |
| Khách mới | 0,50 | 0,80 | **1,60** |
| Khách quay lại | 0,50 | 0,20 | **0,40** |

Ta tăng trọng số khách mới vì họ **chiếm nhiều hơn ở đích** và giảm trọng số khách quay lại.

Với thiết kế thử nghiệm nguồn cân bằng 50 treatment/50 control trong mỗi tầng, có thể tính **weighted rate** theo từng arm:

\[
\widehat\mu_{t,1}
=\frac{10(1{,}6)+35(0{,}4)}
{50(1{,}6)+50(0{,}4)}
=\frac{30}{100}=0{,}30.
\]

\[
\widehat\mu_{t,0}
=\frac{5(1{,}6)+20(0{,}4)}
{50(1{,}6)+50(0{,}4)}
=\frac{16}{100}=0{,}16.
\]

Chênh lệch **0,14** đúng bằng standardization.

**Điều kiện thiết kế:** Công thức dùng đúng ở đây vì cả hai arm trong nguồn có phân bố X **50/50**, và xác suất phân bổ treatment **bằng nhau trong mỗi tầng**. Nếu xác suất treatment khác nhau theo X hoặc nguồn không cân bằng, cần tính trọng số kết hợp đúng **cơ chế treatment và sampling** hoặc chuẩn hóa theo mô hình; không áp hệ số \(p_t/p_s\) rồi mặc định weighted mean từng arm luôn nhận diện được target effect.

### 6.3. Trọng số không làm xuất hiện thông tin mới

Mỗi arm trong nguồn có 50 khách mới, 50 khách quay lại. Với trọng số 1,6 và 0,4:

\[
\sum_i w_i=50(1{,}6)+50(0{,}4)=100.
\]

\[
\sum_i w_i^2=50(1{,}6)^2+50(0{,}4)^2=136.
\]

**Effective sample size (ESS) kiểu Kish**, một chỉ số mô tả mức tập trung trọng số:

\[
\boxed{
ESS=\frac{(\sum_iw_i)^2}{\sum_iw_i^2}
=\frac{100^2}{136}
\approx73{,}53
}.
\]

Mỗi arm có **100 người thật**, nhưng ESS theo trọng số chỉ khoảng **73,5**. Đây **không phải cỡ mẫu thực tăng/giảm chính xác trong mọi thiết kế**, mà là **chẩn đoán mất hiệu quả do phân bố trọng số**. ESS cao không tự chứng minh exchangeability hoặc external validity.

### 6.4. Standardization và weighting khác dự đoán ngoại suy

**Standardization:** tính effect/risk theo những mức X đã quan sát trong nguồn rồi lấy trung bình theo target.

**Weighting:** khiến phân phối X của dữ liệu nguồn có trọng số gần với target.

**Extrapolation:** dự đoán effect ở các mức X mà nguồn gần như không có dữ liệu.

Hai cách đầu vẫn cần giả định; cách thứ ba cần **giả định mô hình mạnh hơn**. Nếu target chỉ có nhóm **không hiện diện** trong nguồn, không thể cho weight hữu hạn để tạo thông tin cho nhóm đó.

### 6.5. Ước lượng doubly robust khi X có nhiều biến

Trong bài toán thực tế, X có thể gồm độ tuổi tài khoản, lịch sử mua, khu vực, thiết bị, thời điểm và nguồn khách. Khi đó:

- **Outcome model** ước lượng \(m_a(x)=E[Y\mid A=a,X=x,S=1]\) trong nguồn, rồi chuẩn hóa dự đoán theo phân bố X ở đích.
- **Selection model** ước lượng cơ chế thuộc nguồn/đích, từ đó xây trọng số để phân phối X ở nguồn đại diện cho đích.
- Một số **augmented inverse probability weighting (AIPW)** hoặc **targeted maximum likelihood estimation (TMLE)** trong bài toán transport kết hợp hai mô hình trên cùng thiết kế treatment trong nguồn.

Trong những điều kiện đều đặn phù hợp, các estimator **doubly robust** có thể nhất quán nếu **ít nhất một trong hai mô hình nuisance về outcome hoặc selection được chỉ định đúng**, đồng thời treatment assignment và các điều kiện nhận diện được xử lý đúng. Với mô hình học máy linh hoạt, có thể cần **sample splitting/cross-fitting** để hạn chế overfitting và xây suy luận phù hợp.

**Tính doubly robust chỉ nói về lỗi mô hình nuisance trong lớp điều kiện đó.** Nó **không** sửa được effect modifier chưa đo gây vi phạm transportability, thiếu overlap, treatment đổi phiên bản, interference hay lỗi outcome. Vì vậy AIPW/TMLE nên là **cách ước lượng**, không phải một phép thay thế cho **sensitivity analysis về giả định nhân quả**.

## 7. Bất định thống kê khi suy rộng

Không chỉ báo \(\widehat\tau_{\mathrm{target}}=14\) pp rồi quên cỡ mẫu các tầng. Đầu vào chỉ có **50 người một arm trong mỗi tầng**, nên mỗi tỷ lệ chịu sampling variability.

### 7.1. Sai số chuẩn minh họa dưới những giả định rõ

Với hai tỷ lệ Bernoulli **độc lập trong cùng tầng**:

\[
\widehat{\operatorname{Var}}(\widehat\tau_x)
\approx
\frac{\widehat p_{1x}(1-\widehat p_{1x})}{n_{1x}}
+
\frac{\widehat p_{0x}(1-\widehat p_{0x})}{n_{0x}}.
\]

**Nhóm mới:**

\[
\widehat{\operatorname{Var}}(\widehat\tau_{\mathrm{new}})
\approx
\frac{0{,}20(0{,}80)}{50}
+
\frac{0{,}10(0{,}90)}{50}
=\boxed{0{,}005}.
\]

**Nhóm quay lại:**

\[
\widehat{\operatorname{Var}}(\widehat\tau_{\mathrm{returning}})
\approx
\frac{0{,}70(0{,}30)}{50}
+
\frac{0{,}40(0{,}60)}{50}
=\boxed{0{,}009}.
\]

Giả sử các ước lượng tầng độc lập và tỷ trọng target **0,8/0,2 được xem là cố định/biết chính xác**:

\[
\begin{aligned}
\widehat{\operatorname{Var}}
(\widehat\tau_{\mathrm{target}})
&\approx
0{,}8^2(0{,}005)+0{,}2^2(0{,}009)\\
&=0{,}0032+0{,}00036\\
&=\boxed{0{,}00356}.
\end{aligned}
\]

\[
\widehat{SE}(\widehat\tau_{\mathrm{target}})
\approx\sqrt{0{,}00356}
\approx\boxed{0{,}0597=5{,}97\ \text{pp}}.
\]

Một **khoảng kiểu chuẩn minh họa**:

\[
0{,}14\pm1{,}96(0{,}0597)
\approx
\boxed{[0{,}023;\ 0{,}257]}.
\]

Tức khoảng khoảng **+2,3 đến +25,7 điểm phần trăm** sau làm tròn.

**Cảnh báo quan trọng:** đây chỉ là **xấp xỉ Wald plug-in để dạy phép tính**, giả định các outcome Bernoulli độc lập, phân bổ tầng như đã mô tả, tỷ trọng target đã biết và **không tính bất định về việc tác động có vận chuyển được hay không**. Nó **không phải CI đã được kiểm chứng độ bao phủ** cho một nghiên cứu thật; nếu có clustering, randomization phức tạp, target mix được ước lượng hay n nhỏ, phải dùng suy luận theo thiết kế/estimator thích hợp.

### 7.2. Có thêm bất định của cơ cấu target

Tỷ trọng **80% khách mới** có thể là:

- Một tỷ trọng đã biết từ **toàn bộ quần thể triển khai**.
- Một ước lượng từ **mẫu khảo sát target**.
- Một dự báo **cho quý tiếp theo**, phụ thuộc kế hoạch marketing.

Hai trường hợp sau có **độ bất định riêng**. Khi xây SE/CI cho target ATE, cần cân nhắc nguồn sai số của **\(\widehat P_{\mathrm{target}}(X)\)**, cách chọn mẫu target và tương quan với dữ liệu nguồn (nếu có).

**CI chỉ tính từ nguồn có thể quá hẹp** nếu target composition cũng không chắc.

### 7.3. Khoảng thống kê không bao phủ sai giả định vận chuyển

Kể cả khoảng +2,3 đến +25,7 pp ở trên có được tính đúng thống kê, nó vẫn là khoảng **có điều kiện trên giả định effect transportability**. Nếu tác động ở đích yếu hơn nguồn vì công nghệ, khách hàng hoặc thời điểm khác, toàn bộ khoảng có thể **dịch chuyển**.

Vì vậy cần hai báo cáo song song:

1. **Statistical uncertainty**: biến động do số người quan sát, chọn mẫu, ước lượng tỷ trọng, v.v.
2. **Sensitivity to transport assumptions**: tác động trong mỗi tầng sẽ đổi bao nhiêu nếu điều kiện hoạt động ở target khác source?

Không cộng hai con số tùy tiện vào nhau rồi gọi “CI 95% tổng”. Phải nêu mô hình/tập giả định cho từng loại bất định.

## 8. Phân tích độ nhạy với effect shift khi chuyển nhóm

### 8.1. Viết sai khác giữa source và target

Đặt:

\[
d_x=\tau_{\mathrm{target}}(x)-\tau_{\mathrm{source}}(x).
\]

Nếu \(d_x=0\), tác động trong tầng X được vận chuyển nguyên vẹn. Nếu \(d_x\ne0\), có **effect shift** (thay đổi tác động theo môi trường) chưa được giải thích hết bởi X.

Với tỷ trọng target 80% mới/20% quay lại:

\[
\begin{aligned}
\tau_{\mathrm{target}}
&=0{,}8(\tau_{\mathrm{source,new}}+d_{\mathrm{new}})
+0{,}2(\tau_{\mathrm{source,returning}}+d_{\mathrm{returning}})\\
&=\boxed{
0{,}14
+0{,}8d_{\mathrm{new}}
+0{,}2d_{\mathrm{returning}}
}.
\end{aligned}
\]

Trong bài này \(d_x\) là **tham số kịch bản**, không được ước lượng từ bảng thử nghiệm nguồn. Phân tích độ nhạy đặt ra các mức có cơ sở để hiểu **kết luận phụ thuộc giả định đến đâu**.

### 8.2. Bốn kịch bản tác động ở đích

| Kịch bản | \(d_{\mathrm{new}}\) | \(d_{\mathrm{returning}}\) | ATE đích từ công thức |
| --- | ---: | ---: | ---: |
| **Không shift** | **0 pp** | **0 pp** | **+14 pp** |
| **Cả hai giảm 5 pp** | **−5 pp** | **−5 pp** | **+9 pp** |
| **Chỉ nhóm mới giảm 10 pp** | **−10 pp** | **0 pp** | **+6 pp** |
| **Nhóm mới giảm 20 pp** | **−20 pp** | **0 pp** | **−2 pp** |

Kiểm tra bằng đại số:

\[
0{,}14+0{,}8(-0{,}05)+0{,}2(-0{,}05)
=0{,}09,
\]

\[
0{,}14+0{,}8(-0{,}10)+0{,}2(0)
=0{,}06,
\]

\[
0{,}14+0{,}8(-0{,}20)+0{,}2(0)
=-0{,}02.
\]

**Đây là stress scenarios, không phải dự báo đã được chứng minh.** Kịch bản giảm 20 pp trong nhóm mới đưa CATE nhóm mới từ +10 pp xuống **−10 pp**; với baseline new 10% trong ví dụ, một risk under treatment new bằng 0% là **khả thi về mặt miền giá trị**, nhưng không có nghĩa đó là kịch bản được dữ liệu nguồn ủng hộ.

### 8.3. Tipping point cho quyết định

Giả sử sản phẩm chỉ nên triển khai khi **tăng tối thiểu 10 pp** trong quần thể đích theo một tiêu chí đã định trước. Khi đó:

\[
0{,}14+0{,}8d_{\mathrm{new}}
+0{,}2d_{\mathrm{returning}}
\ge0{,}10.
\]

Ranh giới:

\[
\boxed{
0{,}8d_{\mathrm{new}}+0{,}2d_{\mathrm{returning}}
\ge-0{,}04.
}
\]

Nếu giả sử \(d_{\mathrm{returning}}=0\), điều kiện:

\[
d_{\mathrm{new}}\ge-\frac{0{,}04}{0{,}8}
=\boxed{-0{,}05=-5\ \text{pp}}.
\]

Nghĩa là **chỉ cần tác động trong nhóm khách mới tại đích yếu hơn nguồn hơn 5 pp**, điểm ước lượng ATE đích sẽ **không đạt ngưỡng 10 pp**. Đây là một **ngưỡng độ nhạy rõ ràng** để thảo luận cùng đội triển khai.

**Không nên** ra quyết định chỉ theo điểm ước lượng ở ranh giới, vì uncertainty của CATE và các chi phí/rủi ro khác vẫn còn. Tipping point là phân tích kịch bản, không phải xác suất xác nhận.

### 8.4. Tìm cơ chế cho effect shift

Cần hỏi:

- Target có **khách mới** đến từ kênh quảng cáo khác, với ý định thấp hơn không?
- Tỷ lệ **giao thông báo thành công** có giảm khi tăng quy mô không?
- Nội dung lời nhắc, thời điểm gửi hay chính sách ưu đãi có đổi không?
- Năng lực hỗ trợ/kho hàng có giới hạn khi nhiều người mua cùng lúc không?
- Có nhóm khách **chưa từng được thử nghiệm** hay khác vùng X trước treatment?
- Target nằm ở **mùa vụ khác**, thời điểm có chương trình khuyến mãi đối thủ?

Những yếu tố này có thể là **effect modifiers chưa đo** hoặc thay đổi treatment/measurement. Hãy ưu tiên thu thập biến và làm **thử nghiệm pilot ở target** nếu tác động kinh doanh lớn, thay vì chỉ tinh chỉnh mô hình source.

## 9. Tình huống B: phân tích độ nhạy với confounder chưa đo

Đây là **tình huống độc lập** với thử nghiệm 200 người ở trên. **Không cộng số liệu hay coi các kịch bản bias là kết quả quan sát của thử nghiệm**.

Giả sử một **nghiên cứu quan sát** về chương trình ưu đãi báo **chênh lệch tỷ lệ chuyển đổi đã điều chỉnh những biến đo được là +12 pp**. Nhưng còn một biến nền U nhị phân là **ý định mua cao** chưa đo.

Ta muốn hỏi:

> “Nếu U phổ biến khác nhau giữa nhóm được và không được gửi thông báo, U phải ảnh hưởng Y mạnh đến mức nào để giải thích một phần hoặc toàn bộ +12 pp?”

### 9.1. DAG của nguy cơ còn sót

~~~mermaid
flowchart LR
    C["C: Confounders đã đo"] --> A["A: Được gửi ưu đãi"]
    C --> Y["Y: Đặt hàng"]
    U["U: Ý định mua chưa đo"] --> A
    U --> Y
    A --> Y
~~~

Điều chỉnh C có thể chặn \(A\leftarrow C\rightarrow Y\), nhưng **không tự chặn**:

\[
\boxed{A\leftarrow U\rightarrow Y}.
\]

Do đó **+12 pp sau điều chỉnh C** vẫn có thể chứa **residual confounding**.

### 9.2. Mô hình bias đơn giản trên thang risk difference

Giả sử, **chỉ để làm sensitivity**, rằng:

- U xảy ra **trước treatment** và có hai mức 0/1.
- \(q_1=P(U=1\mid A=1)\), \(q_0=P(U=1\mid A=0)\) là mức phổ biến U ở hai nhóm, sau xử lý phù hợp các biến C đã đo.
- Trên **thang xác suất**, tác động của U lên Y có thể xấp xỉ bởi chênh lệch hằng \(\gamma\), giống nhau theo A và C trong mô hình cộng đơn giản; không có tương tác A×U cần mô hình khác.
- Các rủi ro dự báo giữ trong đoạn 0–1, treatment được định nghĩa nhất quán, và không có những nguồn bias khác chưa xử lý trong phép minh họa.

Trong các giả định này, một **bias approximation** dễ kiểm tra:

\[
\boxed{
\operatorname{Bias}_{RD}
\approx(q_1-q_0)\gamma.
}
\]

Ước lượng chênh lệch đã trừ bias:

\[
\boxed{
RD_{\mathrm{corrected}}
\approx RD_{\mathrm{reported}}-(q_1-q_0)\gamma.
}
\]

**Không được coi đây là công thức chính xác phổ quát.** Với hiệu ứng U không đồng nhất, tương tác, covariates C hoặc cách chọn mẫu phức tạp, công thức cần được suy ra/điều chỉnh theo mô hình bias tương ứng. Đặc biệt, **bias correction không làm mất sampling uncertainty** của ước lượng ban đầu.

### 9.3. Tính kịch bản có thể diễn giải bằng nghiệp vụ

Giả sử \(q_1=0{,}60\), \(q_0=0{,}30\). Khi đó nhóm treatment có thêm **30 điểm phần trăm người ý định mua cao**:

\[
q_1-q_0=0{,}60-0{,}30=0{,}30.
\]

Nếu U liên quan xác suất mua cao hơn **20 pp**, tức \(\gamma=0{,}20\):

\[
\operatorname{Bias}_{RD}\approx0{,}30(0{,}20)=0{,}06.
\]

\[
RD_{\mathrm{corrected}}
\approx0{,}12-0{,}06
=\boxed{0{,}06=+6\ \text{pp}}.
\]

Nếu \(\gamma=0{,}40\), độ lệch xấp xỉ \(0,30\times0,40=0,12\), đủ để **đưa điểm ước lượng về 0**.

| Chênh lệch tỷ trọng U \(q_1-q_0\) | Mức liên hệ U–Y \(\gamma\) | Bias xấp xỉ | RD sau trừ bias |
| --- | ---: | ---: | ---: |
| **0,30** | **0 pp** | **0 pp** | **+12 pp** |
| **0,30** | **10 pp** | **+3 pp** | **+9 pp** |
| **0,30** | **20 pp** | **+6 pp** | **+6 pp** |
| **0,30** | **30 pp** | **+9 pp** | **+3 pp** |
| **0,30** | **40 pp** | **+12 pp** | **0 pp** |

Con số \(q_1\), \(q_0\), \(\gamma\) **không được biết từ dữ liệu bài**. Chúng là **tham số nhạy cảm cần được biện minh** bằng các quan sát lịch sử, proxy, hiểu biết về cơ chế nhắm ưu đãi hoặc dữ liệu bổ sung. Nếu không biết gì về chúng, chỉ báo một kịch bản “đẹp” không làm suy luận đáng tin.

### 9.4. Tipping point của confounding

Với RD quan sát đã điều chỉnh = 0,12, bias cần đạt 0,12 để đưa hiệu ứng điểm về 0:

\[
(q_1-q_0)\gamma=0{,}12.
\]

Nếu \(q_1-q_0=0{,}30\):

\[
\boxed{\gamma=0{,}40=40\ \text{pp}}.
\]

Nếu \(\gamma=0{,}20\), chênh lệch phổ biến U cần là:

\[
q_1-q_0=\frac{0{,}12}{0{,}20}=0{,}60.
\]

**Cách diễn giải đúng:** theo **mô hình bias cộng** đã công bố, nếu U mạnh và mất cân bằng đến các mức trên, nó **có thể** giải thích toàn bộ chênh lệch. Đây **không phải bằng chứng U thực sự tồn tại với đúng mức ấy**, cũng không phải “tác động sau điều chỉnh đã chắc chắn bằng 6 pp”.

### 9.5. Phân biệt sensitivity confounding với sensitivity transport

| Vấn đề | Kịch bản quan sát B | Kịch bản thử nghiệm A |
| --- | --- | --- |
| Nguồn sai lệch giả định | **U trước A** gây nhiễu quan hệ A–Y. | **Tác động theo nhóm thay đổi** giữa nguồn và đích. |
| Câu hỏi | Kết quả +12 pp có thể bị giải thích bởi U đến mức nào? | ATE +14 pp ở target có còn giữ khi CATE tại target đổi? |
| Tham số nhạy cảm | \(q_1-q_0,\gamma\). | \(d_{\mathrm{new}},d_{\mathrm{returning}}\). |
| Khắc phục tốt hơn nếu khả thi | Đo U, thiết kế randomization hoặc nhận diện nhân quả tốt hơn. | Thu effect modifiers, nâng overlap, pilot/randomization ở target. |
| Sai lầm phổ biến | Coi bias-corrected value là hiệu ứng “đã biết”. | Coi target weights sửa được thay đổi treatment/context không đo. |

Hai loại sensitivity đều có thể cần trong **một dự án quan sát định áp dụng sang target**, nhưng không được dùng **hai phép trừ tùy ý** để tạo một con số “đã sửa hết sai lệch”.

## 10. E-value: mức độ mạnh của unmeasured confounding trên thang tỷ số

### 10.1. E-value dùng để hỏi gì?

Một **E-value** là công cụ phân tích độ nhạy, thường dùng với **risk ratio (RR)** và các giả định cụ thể, nhằm lượng hóa **độ mạnh tối thiểu trên thang RR** mà một confounder chưa đo cần có trong quan hệ với treatment và outcome (theo nghĩa ràng buộc phù hợp) để giải thích hết một association đã quan sát.

Với **RR đã điều chỉnh lớn hơn 1**:

\[
\boxed{
E\text{-value}
=RR+\sqrt{RR(RR-1)}.
}
\]

Nếu ví dụ **độc lập với bảng RD ở phần 9** cho một RR đã điều chỉnh là **1,50**:

\[
E\text{-value}
=1{,}50+\sqrt{1{,}50(0{,}50)}
\approx\boxed{2{,}37}.
\]

Diễn giải thận trọng: một unmeasured confounder cần có những liên hệ đủ mạnh với **cả treatment và outcome** (theo thang tỷ số và khung giả định của E-value), sau khi xét biến đo được, để giải thích hết RR=1,50; giá trị 2,37 biểu diễn một **ngưỡng tóm tắt** trong tình huống cân bằng độ mạnh. Nó **không phải xác suất confounding vắng mặt**.

### 10.2. Giới hạn quan trọng của E-value

- **E-value của điểm ước lượng** khác E-value của **ranh giới CI gần null**. Phân tích robustness của suy luận thống kê nên xem cả ranh giới CI phù hợp, không chỉ điểm.
- Không áp công thức RR trực tiếp lên **risk difference** +12 pp rồi báo một E-value; phải chọn chuyển đổi/mô hình hợp lệ.
- **Odds ratio** không phải RR nói chung, đặc biệt khi outcome phổ biến. Không mặc định dùng OR như RR mà không xem phương pháp/giả định chuyển đổi.
- E-value không xử lý **selection bias, measurement bias, treatment versions, interference hoặc transportability** nếu chúng không được đặt vào khung sensitivity phù hợp.
- Một E-value lớn không chứng minh causal effect thật. Nó là công cụ **định lượng mức độ nhạy cảm với một lớp giả định**.

**Nên dùng khi nào?** Khi effect measure là RR hoặc tương đương theo hướng dẫn phương pháp, đã xác định estimand và câu hỏi là **unmeasured confounding trong nghiên cứu quan sát**. Không cần cố dùng E-value cho mọi A/B test ngẫu nhiên hóa.

## 11. Các loại sensitivity analysis theo thiết kế nghiên cứu

### 11.1. Negative control và placebo

**Negative control outcome:** một kết quả được giả định **không thể bị A ảnh hưởng**, nhưng có thể chịu confounding tương tự outcome chính. Ví dụ dữ liệu đặt hàng **trước thời điểm gửi thông báo** không thể bị ảnh hưởng bởi thông báo tương lai trong mô hình không có tiên đoán/ảnh hưởng ngược thời gian.

Nếu một phân tích quan sát ước lượng A “gây tăng” đặt hàng **trước khi A xảy ra**, cần xem lại confounding, selection, leakage hoặc mốc thời gian.

**Negative control exposure:** một “treatment” giả định không thể gây Y theo cơ chế được nêu nhưng có thể chia sẻ các nguyên nhân gây nhiễu. Nếu vẫn thấy association lớn, đây là cảnh báo.

**Không suy luận quá mức:** placebo null **không chứng minh** mọi confounder đã biến mất; negative control có tác động thật ngoài dự đoán cũng có thể làm chẩn đoán khó giải thích.

### 11.2. Difference-in-differences (DiD)

Nếu nghiên cứu dựa trên DiD, một giả định nhận diện trung tâm là **parallel trends của potential outcomes không điều trị** giữa các nhóm theo thiết kế cụ thể.

Sensitivity phù hợp có thể gồm:

- Vẽ kết quả **nhiều kỳ trước can thiệp** thay vì một điểm duy nhất.
- Thử các kịch bản **vi phạm parallel trends** ở mức nhỏ/vừa.
- Kiểm tra **anticipation effects**, compositional changes và can thiệp đồng thời.
- Với adoption so le, xem estimator có tránh các vấn đề của **TWFE** trong bối cảnh hiệu ứng khác nhau theo nhóm/thời gian không.

**Không có pre-trend khác biệt có ý nghĩa thống kê** không chứng minh parallel trends sẽ đúng sau treatment. Nguồn bất định nhận diện của DiD **không được chữa bằng cách chỉ thêm HC3**.

### 11.3. Regression discontinuity design (RDD)

Nếu treatment được phân theo ngưỡng (ví dụ điểm đủ điều kiện):

- Thử nhiều **bandwidth** có căn cứ quanh cutoff.
- So sánh các **bậc đa thức cục bộ** phù hợp, tránh đa thức toàn cục bậc cao tùy tiện.
- Kiểm tra **sorting/manipulation** gần cutoff, tính liên tục covariates trước treatment.
- Đánh giá độ nhạy với donut RDD hoặc các quy tắc loại trừ **đã công bố** nếu có lý do.

RDD thường nhận diện **tác động cục bộ gần cutoff**, không tự áp dụng cho **mọi khách hàng xa ngưỡng**. Đó là một giới hạn external validity cần ghi rõ, ngay cả khi thiết kế nội bộ đáng tin.

### 11.4. Instrumental variables (IV)

Nếu dùng IV, cần xem các giả định:

- **Relevance:** instrument ảnh hưởng treatment.
- **Independence:** instrument không liên quan các yếu tố nhiễu theo mô hình.
- **Exclusion restriction:** instrument không ảnh hưởng Y qua đường ngoài A.
- **Monotonicity** và định nghĩa compliance types nếu diễn giải **LATE** theo mô hình IV kinh điển.

Sensitivity có thể xét vi phạm nhỏ của **exclusion restriction**, weak instruments hoặc heterogeneity. **LATE cho compliers** không tự bằng **ATE trên toàn bộ khách hàng**, và càng không tự bằng ATE ở thị trường khác.

### 11.5. Rosenbaum bounds trong nghiên cứu ghép cặp

Với matched observational study, **Rosenbaum sensitivity analysis** có thể dùng tham số **\(\Gamma\)** để biểu diễn mức chênh odds nhận treatment giữa hai người có cùng covariates quan sát, do yếu tố ẩn.

- \(\Gamma=1\): không có hidden bias về odds treatment trong khung giả định của phân tích ghép cặp.
- \(\Gamma>1\): cho phép hai cá thể có cùng X quan sát có odds treatment khác nhau tối đa theo hệ số \(\Gamma\) do U.
- Theo dõi **ngưỡng \(\Gamma\)** khiến kết luận kiểm định/CI theo phương pháp tương ứng không còn giữ.

**Không đồng nhất \(\Gamma\) với E-value**: hai phương pháp dùng thang, đối tượng và điều kiện suy luận khác nhau.

### 11.6. Bounds khi không đủ nhận diện

Nếu có unmeasured confounding quá lớn hoặc không overlap, dữ liệu có thể chỉ nhận diện **một khoảng giới hạn (bounds)** cho tác động dưới các giả định tối thiểu, không phải một ATE điểm duy nhất. Với Y nhị phân, có thể dùng **partial identification** và giả định phụ có biện minh (monotonicity, restrictions, selection bounds, v.v.).

**Một khoảng bounds rộng nhưng trung thực** thường hữu ích hơn một con số điểm rất chính xác được tạo từ ngoại suy không kiểm chứng.

## 12. Thực hành Python: tính ATE nguồn và chuyển sang quần thể đích

Mã dưới đây tạo đúng **bốn ô của thử nghiệm nguồn** và cơ cấu target đã nêu. Cần **NumPy và pandas**, riêng biểu đồ là tùy chọn Matplotlib. Không tải dữ liệu bên ngoài.

### 12.1. Dữ liệu nguồn và kiểm tra phép tính

~~~python
import numpy as np
import pandas as pd

# Tình huống A: thử nghiệm nguồn, 50 người mỗi arm trong mỗi tầng.
source = pd.DataFrame({
    "segment": ["new", "new", "returning", "returning"],
    "treated": [0, 1, 0, 1],
    "n": [50, 50, 50, 50],
    "successes": [5, 10, 20, 35],
})
source["failures"] = source["n"] - source["successes"]
source["rate"] = source["successes"] / source["n"]

assert len(source) == 4
assert source[["segment", "treated"]].duplicated().sum() == 0
assert (source["successes"] >= 0).all()
assert (source["failures"] >= 0).all()
assert (source["successes"] <= source["n"]).all()
assert source["n"].sum() == 200
assert source["successes"].sum() == 70

by_arm = source.groupby("treated")[["n", "successes"]].sum()
by_arm["rate"] = by_arm["successes"] / by_arm["n"]
assert by_arm.loc[1, "successes"] == 45
assert by_arm.loc[0, "successes"] == 25
assert np.isclose(by_arm.loc[1, "rate"], 0.45)
assert np.isclose(by_arm.loc[0, "rate"], 0.25)

rates = source.pivot(
    index="segment", columns="treated", values="rate"
)
cate = rates[1] - rates[0]
assert np.isclose(cate.loc["new"], 0.10)
assert np.isclose(cate.loc["returning"], 0.30)

print("Source by arm:\n", by_arm)
print("CATE by segment:\n", cate)
~~~

### 12.2. Source mix, target mix và standardization

~~~python
source_segment_n = source.groupby("segment")["n"].sum()
source_mix = source_segment_n / source_segment_n.sum()

# Đây là tỷ trọng ĐÍCH được cung cấp theo tình huống giả định.
target_mix = pd.Series(
    {"new": 0.80, "returning": 0.20},
    dtype=float
)

assert np.isclose(source_mix.sum(), 1)
assert np.isclose(target_mix.sum(), 1)
assert (source_mix > 0).all()
assert (target_mix >= 0).all()
assert set(target_mix.index) == set(source_mix.index)

source_ate = float(
    (cate * source_mix.reindex(cate.index)).sum()
)
target_mu0 = float(
    (rates[0] * target_mix.reindex(rates.index)).sum()
)
target_mu1 = float(
    (rates[1] * target_mix.reindex(rates.index)).sum()
)
target_ate = float(
    (cate * target_mix.reindex(cate.index)).sum()
)

assert np.isclose(source_ate, 0.20)
assert np.isclose(target_mu0, 0.16)
assert np.isclose(target_mu1, 0.30)
assert np.isclose(target_ate, 0.14)
assert np.isclose(target_mu1 - target_mu0, target_ate)

target_users = 1000
expected_incremental_orders = target_users * target_ate
assert np.isclose(expected_incremental_orders, 140)

print("Source ATE:", source_ate)
print("Target ATE:", target_ate)
print("Target predicted mu0 / mu1:", target_mu0, target_mu1)
print("Expected incremental orders:", expected_incremental_orders)
~~~

**Lưu ý:** Bảng nguồn chỉ có n và x, không cần tạo user_id giả để tính các tỷ lệ theo ô. Nếu dữ liệu thực ở cấp người, phải xác minh grain và duy trì đúng thiết kế randomization; **không coi bốn hàng tổng hợp là bốn người độc lập**.

### 12.3. Importance weighting và ESS

~~~python
importance = (
    target_mix / source_mix.reindex(target_mix.index)
)
source["importance_weight"] = (
    source["segment"].map(importance)
)

def weighted_rate(arm):
    subset = source.loc[source["treated"].eq(arm)]
    weighted_success = (
        subset["successes"] * subset["importance_weight"]
    ).sum()
    weighted_n = (
        subset["n"] * subset["importance_weight"]
    ).sum()
    return weighted_success / weighted_n

weighted_mu1 = weighted_rate(1)
weighted_mu0 = weighted_rate(0)
weighted_ate = weighted_mu1 - weighted_mu0

assert np.isclose(importance.loc["new"], 1.6)
assert np.isclose(importance.loc["returning"], 0.4)
assert np.isclose(weighted_mu1, 0.30)
assert np.isclose(weighted_mu0, 0.16)
assert np.isclose(weighted_ate, target_ate)

treated_rows = source.loc[source["treated"].eq(1)]
sum_w = (
    treated_rows["n"] * treated_rows["importance_weight"]
).sum()
sum_w_squared = (
    treated_rows["n"] * treated_rows["importance_weight"] ** 2
).sum()
ess_treated = sum_w ** 2 / sum_w_squared

assert np.isclose(sum_w, 100)
assert np.isclose(sum_w_squared, 136)
assert np.isclose(ess_treated, 10000 / 136)

print("Importance weights:\n", importance)
print("Weighted treated/control:", weighted_mu1, weighted_mu0)
print("Weighted ATE:", weighted_ate)
print("Kish ESS within treated arm:", ess_treated)
~~~

Trọng số \(1,6\) và \(0,4\) **không phải propensity treatment**. Đây là trọng số **thay đổi phân phối X từ source sang target**. Nếu nguồn không ngẫu nhiên hóa cân bằng trong X, không được áp nguyên xi weighted rate từng arm như thể đã xử lý mọi cơ chế selection và treatment.

### 12.4. Sai số chuẩn minh họa cho target ATE

~~~python
# Wald plug-in approximation; ước lượng các tỷ trọng target
# được giả định đã biết chính xác và các ô độc lập.
stratum_n = source.pivot(
    index="segment", columns="treated", values="n"
)

var_by_segment = (
    rates[1] * (1 - rates[1]) / stratum_n[1]
    + rates[0] * (1 - rates[0]) / stratum_n[0]
)
q = target_mix.reindex(var_by_segment.index)
target_ate_var = float(((q ** 2) * var_by_segment).sum())
target_ate_se = np.sqrt(target_ate_var)
normal_95 = np.array([
    target_ate - 1.96 * target_ate_se,
    target_ate + 1.96 * target_ate_se,
])

assert np.isclose(var_by_segment.loc["new"], 0.005)
assert np.isclose(var_by_segment.loc["returning"], 0.009)
assert np.isclose(target_ate_var, 0.00356)
assert np.isclose(target_ate_se, np.sqrt(0.00356))

print(f"Target ATE = {target_ate:.4f}")
print(f"Approximate SE = {target_ate_se:.4f}")
print("Illustrative normal 95% interval:", normal_95)
~~~

**Đừng biến phép tính này thành bảo đảm coverage 95%.** Nó chỉ xét một số nguồn sai số thống kê theo giả định. Khi target mix là **ước lượng từ mẫu**, cần ước lượng variance phù hợp; khi có cụm, outcome phụ thuộc hay effect drift, cần phương pháp và sensitivity khác.

### 12.5. Tipping point của effect shift

~~~python
scenarios = pd.DataFrame([
    {
        "name": "no_shift",
        "shift_new": 0.00,
        "shift_returning": 0.00,
    },
    {
        "name": "both_minus_5pp",
        "shift_new": -0.05,
        "shift_returning": -0.05,
    },
    {
        "name": "new_minus_10pp",
        "shift_new": -0.10,
        "shift_returning": 0.00,
    },
    {
        "name": "new_minus_20pp",
        "shift_new": -0.20,
        "shift_returning": 0.00,
    },
])

scenarios["target_ate"] = (
    target_ate
    + target_mix["new"] * scenarios["shift_new"]
    + target_mix["returning"] * scenarios["shift_returning"]
)
scenarios["passes_10pp"] = scenarios["target_ate"] >= 0.10

print(scenarios)
assert np.allclose(
    scenarios["target_ate"].to_numpy(),
    [0.14, 0.09, 0.06, -0.02]
)

# Giữ effect returning không đổi, tìm mức yếu đi tối đa
# của effect trong nhóm new để còn đạt 10 pp.
threshold = 0.10
shift_new_break_even = (
    threshold - target_ate
) / target_mix["new"]
assert np.isclose(shift_new_break_even, -0.05)

print("Tipping shift new:", shift_new_break_even)
~~~

Kịch bản giả định **không được đọc từ dữ liệu**. Người phân tích phải ghi rõ nguồn và mức tin tưởng của mỗi giả định d_new/d_returning, thay vì gán xác suất chủ quan mà không có cơ sở.

## 13. Thực hành Python: sensitivity confounding của tình huống B

Phần này **hoàn toàn độc lập với 200 người nguồn**. Chỉ sử dụng **RD đã điều chỉnh = 0,12** và ba tham số sensitivity.

~~~python
import numpy as np
import pandas as pd

observational_adjusted_rd = 0.12
q1 = 0.60
q0 = 0.30
prevalence_imbalance = q1 - q0

gamma_values = [0.00, 0.10, 0.20, 0.30, 0.40]
confounding = pd.DataFrame({
    "gamma": gamma_values
})
confounding["bias"] = (
    prevalence_imbalance * confounding["gamma"]
)
confounding["corrected_rd"] = (
    observational_adjusted_rd - confounding["bias"]
)

assert np.isclose(prevalence_imbalance, 0.30)
assert np.allclose(
    confounding["corrected_rd"].to_numpy(),
    [0.12, 0.09, 0.06, 0.03, 0.00]
)
print(confounding)

gamma_tipping_zero = (
    observational_adjusted_rd / prevalence_imbalance
)
print("Gamma U-Y needed to move estimate to zero:",
      gamma_tipping_zero)
assert np.isclose(gamma_tipping_zero, 0.40)
~~~

**Một lỗi báo cáo nghiêm trọng:** đọc corrected RD = +6 pp là “kết quả đã được giải confounding” khi q1, q0 và gamma chỉ là **giả định**. Kết quả đúng phải là: **“Nếu các tham số nhạy cảm nhận các giá trị cụ thể đã nêu và mô hình bias cộng phù hợp, ước lượng sẽ đổi từ +12 pp sang khoảng +6 pp.”**

### 13.1. E-value tham khảo bằng Python

~~~python
import numpy as np

# Tình huống RR riêng, không thay cho sensitivity RD ở trên.
adjusted_rr = 1.50
if adjusted_rr < 1:
    raise ValueError(
        "Ví dụ này chỉ minh họa công thức cho RR >= 1"
    )
e_value = adjusted_rr + np.sqrt(
    adjusted_rr * (adjusted_rr - 1)
)

print("RR:", adjusted_rr)
print("E-value of point estimate:", e_value)
assert np.isclose(e_value, 2.3660254037844384)
~~~

E-value \(\approx2,37\) không kiểm tra được bản thân treatment có được đo đúng không, không tính hiệu quả trong nhóm target mới và không thể tự loại **selection bias**. Muốn tính E-value cho **CI bound** hoặc effect measure khác, phải dùng **công thức và giả định dành cho effect measure đó**.

## 14. Thực hành R: standardization, weighting và sensitivity

Các đoạn dưới chỉ dùng **base R**, không cần tải dữ liệu. Để so sánh số liệu, phần A dùng lại đúng bốn ô của thử nghiệm nguồn; phần B là **nghiên cứu quan sát độc lập**.

### 14.1. Bảng dữ liệu nguồn và CATE

~~~r
source <- data.frame(
  segment = c("new", "new", "returning", "returning"),
  treated = c(0L, 1L, 0L, 1L),
  n = c(50L, 50L, 50L, 50L),
  successes = c(5L, 10L, 20L, 35L),
  stringsAsFactors = FALSE
)
source$rate <- source$successes / source$n

stopifnot(
  nrow(source) == 4L,
  sum(source$n) == 200L,
  sum(source$successes) == 70L,
  !anyNA(source),
  all(source$successes >= 0),
  all(source$successes <= source$n)
)
print(source)

new_effect <- source$rate[2] - source$rate[1]
returning_effect <- source$rate[4] - source$rate[3]
source_ate <- (new_effect + returning_effect) / 2

stopifnot(isTRUE(all.equal(new_effect, 0.10)))
stopifnot(isTRUE(all.equal(returning_effect, 0.30)))
stopifnot(isTRUE(all.equal(source_ate, 0.20)))
print(c(
  CATE_new = new_effect,
  CATE_returning = returning_effect,
  ATE_source = source_ate
))
~~~

### 14.2. Standardization cho target 80/20

~~~r
target_share <- c(new = 0.80, returning = 0.20)
source_share <- c(new = 0.50, returning = 0.50)

mu1_target <- (
  target_share[["new"]] * source$rate[2] +
  target_share[["returning"]] * source$rate[4]
)
mu0_target <- (
  target_share[["new"]] * source$rate[1] +
  target_share[["returning"]] * source$rate[3]
)
ate_target <- mu1_target - mu0_target

stopifnot(isTRUE(all.equal(mu1_target, 0.30)))
stopifnot(isTRUE(all.equal(mu0_target, 0.16)))
stopifnot(isTRUE(all.equal(ate_target, 0.14)))
stopifnot(isTRUE(all.equal(1000 * ate_target, 140)))

print(c(
  mu1_target = mu1_target,
  mu0_target = mu0_target,
  ATE_target = ate_target,
  expected_incremental_orders = 1000 * ate_target
))
~~~

### 14.3. Trọng số và ESS trong R

~~~r
importance <- target_share / source_share
source$w <- as.numeric(
  importance[source$segment]
)

weighted_rate <- function(arm) {
  subset <- source[source$treated == arm, ]
  sum(subset$successes * subset$w) /
    sum(subset$n * subset$w)
}

weighted_mu1 <- weighted_rate(1L)
weighted_mu0 <- weighted_rate(0L)
weighted_ate <- weighted_mu1 - weighted_mu0

arm1 <- source[source$treated == 1L, ]
sum_w <- sum(arm1$n * arm1$w)
sum_w2 <- sum(arm1$n * arm1$w^2)
ess_arm1 <- sum_w^2 / sum_w2

stopifnot(isTRUE(all.equal(weighted_mu1, 0.30)))
stopifnot(isTRUE(all.equal(weighted_mu0, 0.16)))
stopifnot(isTRUE(all.equal(weighted_ate, 0.14)))
stopifnot(isTRUE(all.equal(ess_arm1, 10000 / 136)))

print(c(
  w_new = importance[["new"]],
  w_returning = importance[["returning"]],
  weighted_ate = weighted_ate,
  ESS_arm1 = ess_arm1
))
~~~

**Cẩn thận khi dữ liệu đã gộp:** mỗi hàng ở source có **n=50**, nên các phép tổng trọng số phải nhân với **n** hoặc **successes** tương ứng; không lấy mean của bốn ô như thể có bốn cá thể.

### 14.4. Xấp xỉ SE và hiệu ứng kịch bản trong R

~~~r
var_new <- (
  0.20 * 0.80 / 50 + 0.10 * 0.90 / 50
)
var_returning <- (
  0.70 * 0.30 / 50 + 0.40 * 0.60 / 50
)
var_target <- (
  0.80^2 * var_new + 0.20^2 * var_returning
)
se_target <- sqrt(var_target)
illustrative_95 <- ate_target + c(-1, 1) * 1.96 * se_target

stopifnot(isTRUE(all.equal(var_new, 0.005)))
stopifnot(isTRUE(all.equal(var_returning, 0.009)))
stopifnot(isTRUE(all.equal(var_target, 0.00356)))
print(c(SE = se_target, CI_low = illustrative_95[1],
        CI_high = illustrative_95[2]))

shift_new <- c(0.00, -0.05, -0.10, -0.20)
shift_returning <- c(0.00, -0.05, 0.00, 0.00)
scenario_ate <- (
  ate_target +
  0.80 * shift_new +
  0.20 * shift_returning
)
print(scenario_ate)
stopifnot(isTRUE(all.equal(
  scenario_ate, c(0.14, 0.09, 0.06, -0.02)
)))
~~~

### 14.5. Unmeasured confounding — dữ liệu tình huống B độc lập

~~~r
# Tình huống B, KHÔNG lấy từ thử nghiệm 200 người bên trên.
reported_rd <- 0.12
q1 <- 0.60
q0 <- 0.30
gamma <- c(0.00, 0.10, 0.20, 0.30, 0.40)

bias <- (q1 - q0) * gamma
corrected_rd <- reported_rd - bias

print(data.frame(
  gamma = gamma,
  bias = bias,
  corrected_rd = corrected_rd
))
stopifnot(isTRUE(all.equal(
  corrected_rd, c(0.12, 0.09, 0.06, 0.03, 0.00)
)))

rr <- 1.50
e_value <- rr + sqrt(rr * (rr - 1))
stopifnot(isTRUE(all.equal(e_value, 2.3660254037844384)))
print(e_value)
~~~

Đoạn R tạo ra **các con số kiểm tra**, không phải bằng chứng rằng U có đúng độ phổ biến hoặc mức liên hệ đã chọn. Nếu kết quả nghiên cứu thật biến đổi mạnh theo các kịch bản U có cơ sở, nhà phân tích nên kiến nghị **thu thêm confounder, đổi thiết kế hoặc giới hạn kết luận**.

## 15. Kiểm tra chẩn đoán khi mang kết quả sang nhóm khác

### 15.1. Data contract

| Phần cần đối soát | Câu hỏi tối thiểu |
| --- | --- |
| **Grain** | Có đúng một dòng/người không? Có người thuộc cả source và target bị đếm lặp? |
| **Eligibility** | Quy tắc đủ điều kiện nguồn và đích có giống nhau không? |
| **Time zero** | Mốc phân treatment và bắt đầu cửa sổ 7 ngày có nhất quán không? |
| **Outcome** | Đơn hàng hoàn tất có cùng quy tắc hoàn/hủy và attribution không? |
| **Treatment** | Thông báo, tần suất, ưu đãi, hệ thống giao nhận có giống không? |
| **Effect modifiers** | Các biến X có thể làm thay đổi tác động đã được đo trước treatment chưa? |
| **Source selection** | Ai được tham gia thử nghiệm và vì sao? |
| **Target distribution** | Tỷ trọng 80/20 là toàn bộ đích hay mẫu/dự báo? |
| **Overlap** | Target có nhóm nào không xuất hiện ở nguồn hoặc có xác suất treatment gần 0 không? |
| **Interference** | Triển khai lớn có làm thay đổi kho hàng, giá, phục vụ khách không? |
| **Missing** | Outcome chưa đủ kỳ hoặc tracking mất có khác theo A, X, S không? |

### 15.2. Diagnosing covariate balance và overlap

Khi có nhiều biến X, trước khi reweight cần:

1. So sánh **phân bố X nguồn và đích** (tỷ trọng, phân vị, hạng mục).
2. Vẽ **propensity tham gia nghiên cứu/selection score** hoặc chẩn đoán khác phù hợp nếu ước lượng từ nhiều covariates; tránh trọng số quá cực đoan.
3. Kiểm tra **standardized mean differences** và phân bố X **sau weighting**.
4. Đánh giá **ESS**, nhóm hiếm, sự chồng lắp và tính ổn định khi thay đổi mô hình trọng số.
5. Thừa nhận **unmeasured effect modifiers** không thể được kiểm tra cân bằng bằng dữ liệu chỉ chứa những biến X đã đo.

**Cân bằng X không tự chứng minh hiệu ứng được vận chuyển**. Nếu hiệu quả thông báo còn phụ thuộc **mùa vụ hoặc quy trình vận hành** không có trong X, reweight đúng các nhóm đã đo vẫn có thể dự báo tác động sai.

### 15.3. Positivity không phải chỉ là một warning của phần mềm

Từ một nhóm chưa có trong nguồn, mô hình có thể vẫn xuất ra xác suất dự báo vì nó **ngoại suy** từ nhóm khác. Phần mềm **không báo lỗi** không phải bằng chứng nhận diện hợp lệ.

Các lựa chọn minh bạch:

- **Giới hạn target** vào nhóm có support chung (và ghi estimand đã đổi).
- Thu thập thêm dữ liệu nguồn ở nhóm hiếm, có thể bằng **pilot**.
- Dùng mô hình ngoại suy với giả định rõ và **stress-test mức sai lệch**, không gọi là kết quả đã xác nhận.
- Khi thiếu nhiều dữ liệu và tác động quyết định lớn, từ chối kết luận điểm cho quần thể đích đầy đủ.

### 15.4. Khi cần mô hình phân cấp và partial pooling

Nếu X có hàng trăm phân khúc rất nhỏ, CATE theo từng ô có thể ồn. Có thể cân nhắc mô hình **hierarchical/partial pooling** để chia sẻ thông tin giữa nhóm, nhưng:

- Shrinkage không bảo đảm các nhóm có **cơ chế causal giống nhau**.
- Mô hình phân cấp cần mô tả nguồn biến thiên và giả định trao đổi giữa nhóm.
- Khi có target nhóm **ngoài support** hoặc treatment khác, partial pooling vẫn là **ngoại suy theo prior/cấu trúc mô hình**.
- Kết quả cần kiểm tra độ nhạy với prior và mô hình tương tác.

Mục tiêu vẫn là **ATE đích theo estimand được định nghĩa**, không phải tối ưu hóa điểm dự báo trên mẫu nguồn bằng mọi giá.

## 16. Nguyên tắc báo cáo khi đánh giá quyết định kinh doanh

### 16.1. Không trộn lẫn mức độ chắc chắn khác nhau

Một báo cáo nên có ít nhất ba phần:

**(1) Kết quả nhận diện trong nguồn**

> “Trong thử nghiệm nguồn giả định gồm 200 người dùng, chênh lệch tỷ lệ đặt hàng A=1 trừ A=0 là **+20 pp**; theo nhóm mới là **+10 pp**, quay lại là **+30 pp**. Đây là ước lượng từ thiết kế randomization được giả định hợp lệ.”

**(2) Kết quả chuẩn hóa sang target**

> “Khi target dự kiến có **80% khách mới, 20% khách quay lại**, standardization cho ATE đích **+14 pp**, nếu tác động trong mỗi nhóm có thể vận chuyển. Chênh lệch tăng thêm kỳ vọng cho 1.000 người là **140 chuyển đổi** theo giả định hiệu quả được giữ, không phải số thực tế đã phát sinh.”

**(3) Bất định và phân tích độ nhạy**

> “Một SE kiểu Wald plug-in minh họa cho target ATE là khoảng **5,97 pp** khi tỷ trọng target được xem đã biết; khoảng kiểu chuẩn 95% khoảng **+2,3 đến +25,7 pp**, **không bao gồm transport bias**. Nếu tác động nhóm khách mới tại đích thấp hơn nguồn **5 pp** và nhóm quay lại không đổi, điểm ước lượng target sẽ còn **+10 pp**, sát ngưỡng hiệu quả tối thiểu giả định.”

Ba phần này thể hiện **ước lượng**, **giả định áp dụng** và **độ nhạy của quyết định**. Không gộp vào câu “chúng ta chắc chắn tăng 14%” hoặc “95% cơ hội sẽ tăng ít nhất 2,3 pp” theo diễn giải Bayesian không có mô hình hậu nghiệm.

### 16.2. Bối cảnh chi phí/nguồn lực

Nếu mỗi chuyển đổi tăng thêm mang một mức lợi ích kinh tế, việc quyết định triển khai cần cân nhắc:

- **Ngưỡng lợi ích thực tiễn**, không chỉ mức ý nghĩa thống kê.
- Chi phí gửi/ưu đãi, khả năng quá tải, hoàn/hủy và ảnh hưởng dài hạn.
- **Rủi ro downside** nếu tác động ở target kém nguồn.
- Độ chắc chắn của target mix và treatment implementation.
- Chi phí/giá trị của **pilot tại target** để giảm uncertainty.

Trong ví dụ, đặt ngưỡng **10 pp** chỉ để minh họa tipping point. Đây không phải ngưỡng chung cho mọi doanh nghiệp. Một tổ chức nên định nghĩa ngưỡng từ **unit economics và rủi ro** của chính quyết định.

### 16.3. Khi nào không nên đưa ra một ATE đích duy nhất?

Nên báo **không đủ cơ sở để suy rộng điểm** khi:

- Target có phân khúc lớn **vắng hoàn toàn** trong source.
- Treatment ở target **khác phiên bản** source hoặc measurement không nhất quán.
- Có thể có **effect modifiers trọng yếu không đo được** và các kịch bản hợp lý đảo chiều quyết định.
- Target mix quá không chắc, dữ liệu mẫu nhỏ, weights cực đoan.
- Nghiên cứu source không có thiết kế nhận diện đáng tin và unmeasured confounding có thể giải thích hết tác động.
- Có interference hoặc spillover khi mở rộng quy mô.

Thay thế phù hợp có thể là **khoảng kịch bản rõ điều kiện, partial identification, pilot ở đích**, hoặc đề xuất thu dữ liệu trước khi quyết định lớn.

## 17. Các lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| **Lấy ATE thử nghiệm nguồn áp thẳng target** | Khác cơ cấu effect modifiers làm ATE đổi. | Tính CATE và chuẩn hóa theo phân bố X đích khi đủ điều kiện. |
| **Coi CI hẹp là chứng minh nhân quả** | CI đo sampling uncertainty theo mô hình; không tự xử lý confounding/selection. | Phân biệt statistical và identification uncertainty. |
| **Đo hiệu ứng trong một nhóm rất nhỏ rồi tin chắc heterogeneity** | CATE mẫu chịu variance lớn. | Báo SE/CI, kiểm tra tương tác, không chọn phân nhóm hậu nghiệm tùy tiện. |
| **Cân X xong khẳng định vận chuyển được** | U/context/treatment khác vẫn có thể làm effect shift. | Nêu conditional effect transportability và stress scenarios. |
| **Đặt trọng số cho nhóm không có source support** | Không có dữ liệu để ước lượng effect của nhóm ấy. | Đổi target/thu dữ liệu/ghi rõ ngoại suy. |
| **Coi expected incremental orders là đơn đã có** | 140 là kỳ vọng dưới giả định; không phải dữ liệu quan sát. | Tách forecast/causal estimate khỏi actual. |
| **Nhầm IPW điều trị với selection importance weights** | Chúng giải quyết hai cơ chế khác nhau và phụ thuộc thiết kế. | Ghi propensity nào, mẫu số nào và estimand nào. |
| **Giảm treatment effect đích theo kịch bản rồi gọi là ước lượng từ dữ liệu** | d_new/d_returning chưa quan sát. | Ghi đây là tham số sensitivity, nguồn và tipping point. |
| **Dùng E-value của RR cho risk difference** | Sai thang/giả định. | Dùng phương pháp tương ứng effect measure. |
| **Thêm confounder giả định rồi khẳng định đã sửa bias** | U chưa được đo; bias correction là giả định. | Báo các kịch bản q1,q0,gamma cùng giới hạn. |
| **Pre-trends không ý nghĩa nghĩa là DiD chắc đúng** | Power yếu và không kiểm định được phản thực sau can thiệp. | Stress-test parallel trends và cơ chế đồng thời. |
| **RDD near cutoff suy rộng mọi người** | RDD thường nhận diện tác động cục bộ. | Xác định quần thể đích/ngoại suy. |
| **IV LATE áp thẳng ATE** | Compliers có thể khác nhóm khác. | Nêu estimand IV và khả năng suy rộng riêng. |
| **Dùng 1.000 mô phỏng thành 1.000 người mới** | Mô phỏng không tăng dữ liệu độc lập. | Báo cỡ mẫu gốc, số lần Monte Carlo riêng. |
| **Khách chưa đủ 7 ngày bị tính là thất bại** | Outcome bị measurement/censoring bias. | Hoàn tất cửa sổ đo hoặc dùng time-to-event thích hợp. |

## 18. Checklist thực hành trước khi áp dụng cho nhóm khác

1. **Quyết định:** cần biết ATE của source hay target, cho hành động nào, trong kỳ nào?
2. **Đơn vị và treatment:** một user hay một phiên, assignment hay received, treatment version có giống không?
3. **Outcome:** định nghĩa 7 ngày, tracking, refund và người chưa đủ cửa sổ đã xử lý đúng chưa?
4. **Thiết kế nguồn:** randomization/observational, confounding, adherence, interference và attrition?
5. **Effect modifiers:** giả thuyết cơ chế X nào làm tác động khác, được đo trước A chưa?
6. **Target:** xác định population, mix X, nguồn số liệu và độ bất định của mix?
7. **Overlap:** target có nhóm không có trong source hay weights cực đoan không?
8. **Ước lượng:** tính source ATE, CATE, target standardization/weighting và ESS?
9. **Sampling uncertainty:** SE/CI phù hợp với phân tầng, thiết kế, target sample và clustering?
10. **Sensitivity identification:** có U chưa đo, selection, lỗi đo hoặc treatment version khác không?
11. **Sensitivity transport:** d_x dao động bao nhiêu thì quyết định vượt/ngã ngưỡng?
12. **Negative controls/thiết kế thay thế:** placebo, DiD/RDD/IV assumptions có kiểm tra phù hợp không?
13. **Reporting:** tách kết quả dữ liệu, giả định, kịch bản và giới hạn; không phóng đại độ chắc chắn.
14. **Hành động:** triển khai, pilot, thu thêm dữ liệu, hoặc không suy rộng khi không đủ nhận diện?

## 19. Bài tập thực hành

Các bài **A–C** dùng **tình huống thử nghiệm nguồn A** tại mục 3: 200 người, 50 ở mỗi ô treatment×segment, và target mix **80% khách mới/20% quay lại**. Bài **D** dùng **tình huống quan sát B** độc lập ở mục 9. Bài **E** là các câu hỏi phản biện phương pháp. **Không gộp số liệu hai tình huống.**

### Bài A — Tính CATE, source ATE và target ATE

Dữ liệu nguồn:

| Segment | Control Y=1/n | Treated Y=1/n |
| --- | --- | --- |
| **New** | **5/50** | **10/50** |
| **Returning** | **20/50** | **35/50** |

1. Tính CATE quan sát của từng segment bằng **điểm phần trăm**.
2. Tính source ATE với source mix 50/50 và đối chiếu với chênh lệch tổng \(45/100-25/100\).
3. Tính target ATE khi mix new/returning là 80/20.
4. Tính hai tỷ lệ dự báo tại target nếu **mạnh hơn giả định effect-only transport**, cả hai potential-outcome mean đều ổn định theo X.
5. Với 1.000 người target, tính chênh lệch chuyển đổi kỳ vọng. Vì sao số này không phải đơn hàng đã quan sát?

### Bài B — Importance weights, ESS và bất định thống kê

1. Tính \(p_s(\text{new})\), \(p_t(\text{new})\), và hai trọng số \(w(x)=p_t(x)/p_s(x)\).
2. Dùng trọng số để tính tỷ lệ điều trị và đối chứng ở target. Đối chiếu standardization.
3. Với mỗi arm có 50 new + 50 returning, tính \(\sum w_i,\sum w_i^2\) và ESS kiểu Kish.
4. Tính variance gần đúng cho CATE new, CATE returning và target ATE theo công thức plug-in mục 7.
5. Vì sao CI từ phép tính ấy **chưa bao gồm** uncertainty do effect shift hoặc tỷ trọng target dự báo?

### Bài C — Sensitivity vận chuyển và tipping point

Với công thức:

\[
\tau_t=0{,}14+0{,}8d_{\mathrm{new}}
+0{,}2d_{\mathrm{returning}},
\]

hãy:

1. Tính target ATE nếu cả hai CATE tại target giảm **5 pp** so với nguồn.
2. Tính target ATE nếu chỉ nhóm new giảm **10 pp**.
3. Tính target ATE nếu chỉ nhóm new giảm **20 pp**.
4. Với ngưỡng tối thiểu **+10 pp**, giả sử returning không đổi, nhóm new được phép giảm **tối đa bao nhiêu pp** trước khi điểm ước lượng không còn đạt ngưỡng?
5. Nêu **ba cơ chế thực tế** có thể khiến effect trong target khác source dù target mix đã được chuẩn hóa đúng.

### Bài D — Sensitivity với unmeasured confounding

Nghiên cứu quan sát **khác** báo RD đã điều chỉnh **+12 pp**. Giả sử \(q_1=60\%\), \(q_0=30\%\) về độ phổ biến U=1:

1. Tính \(q_1-q_0\).
2. Nếu \(\gamma=20\) pp, tính bias xấp xỉ và RD đã trừ bias theo mô hình cộng.
3. Nếu \(\gamma=40\) pp, kết quả còn bao nhiêu?
4. Nếu \(\gamma=20\) pp, chênh lệch \(q_1-q_0\) phải bao nhiêu để đưa RD điểm về 0?
5. Vì sao không được gọi kết quả đã trừ bias là “tác động nhân quả đã xác nhận”?

### Bài E — Chọn đúng loại sensitivity

Chọn công cụ/kiểm tra phù hợp và nêu ít nhất một giới hạn:

1. Nghiên cứu quan sát có confounder nền **chưa đo**, effect measure là RR.
2. Thử nghiệm đúng nội bộ, nhưng target có nhiều khách mới hơn nguồn.
3. DiD với nhóm điều trị và đối chứng có xu hướng trước can thiệp không hoàn toàn song song.
4. RDD chỉ quan sát đối tượng sát một cutoff, nhưng doanh nghiệp muốn triển khai toàn bộ thị trường.
5. Matched observational study có lo ngại hidden bias về odds treatment.
6. Target có một segment lớn **không xuất hiện trong source**.
7. Mô hình dự báo rất tốt nhưng không đo được một effect modifier quan trọng cho suy rộng.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** New \(10/50-5/50=20\%-10\%=+10\) pp; returning \(35/50-20/50=70\%-40\%=+30\) pp. Source ATE \(0,5(0,10)+0,5(0,30)=0,20=+20\) pp, đúng bằng \(45\%-25\%\). Target ATE \(0,8(0,10)+0,2(0,30)=0,14=+14\) pp. Nếu **mỗi potential-outcome mean** vận chuyển: target treated \(0,8(0,20)+0,2(0,70)=0,30=30\%\); target control \(0,8(0,10)+0,2(0,40)=0,16=16\%\). Với 1.000 người, **chênh lệch kỳ vọng 140 chuyển đổi**, không phải actual; đòi target mix, effect stability và treatment/measurement tương thích.

**Bài B:** Source mix mỗi nhóm \(0,5\). Target mix new \(0,8\), returning \(0,2\). Trọng số new \(0,8/0,5=1,6\), returning \(0,2/0,5=0,4\). Tỷ lệ weighted treated \((10\times1,6+35\times0,4)/(50\times1,6+50\times0,4)=30/100=30\%\); control \((5\times1,6+20\times0,4)/100=16\%\). Mỗi arm \(\sum w=100,\sum w^2=50(1,6^2)+50(0,4^2)=136\), ESS \(10000/136\approx73,53\). Variance new \(0,2(0,8)/50+0,1(0,9)/50=0,005\); returning \(0,7(0,3)/50+0,4(0,6)/50=0,009\); target variance \(0,8^2(0,005)+0,2^2(0,009)=0,00356\); SE \(\approx0,0597\), Wald interval minh họa \(0,14\pm1,96(0,0597)\approx[0,023;0,257]\). Chưa tính uncertainty của target mix và sai giả định transportability.

**Bài C:** Cả hai giảm 5 pp: \(0,14-0,05=0,09=+9\) pp. Chỉ new giảm 10 pp: \(0,14-0,8(0,10)=0,06=+6\) pp. Chỉ new giảm 20 pp: \(0,14-0,8(0,20)=-0,02=-2\) pp. Nếu returning giữ nguyên, để ATE target còn ít nhất +10 pp cần \(0,14+0,8d_{\mathrm{new}}\ge0,10\), tức \(d_{\mathrm{new}}\ge-0,05=-5\) pp. Cơ chế: khác kênh/intent trong nhóm new, thông báo không giao được ở scale lớn, khác phiên bản ưu đãi/mùa vụ, interference hoặc thay đổi chính sách kết quả.

**Bài D:** \(q_1-q_0=0,60-0,30=0,30\). Với \(\gamma=0,20\), bias \(\approx0,30\times0,20=0,06=6\) pp, RD sau trừ bias \(\approx0,12-0,06=0,06=+6\) pp. Với \(\gamma=0,40\), bias 12 pp, RD còn 0 pp. Với \(\gamma=0,20\), cần \(q_1-q_0=0,12/0,20=0,60\), tức **60 pp mất cân bằng prevalence U**. Các giá trị U là kịch bản, không được đo; mô hình bias cộng có điều kiện và không tự sửa selection, sampling uncertainty hoặc những confounder khác.

**Bài E:** (1) Unmeasured confounding với RR: **E-value** hoặc bias analysis theo RR, dùng đúng effect measure và xem cả CI; không chứng minh causal. (2) Source–target mix: **CATE standardization/transport weighting** và effect-shift scenarios; cần conditional transportability/overlap. (3) DiD: **pre-trends, placebo, kịch bản vi phạm parallel trends**; không kết luận parallel trends từ một p-value pre-trend. (4) RDD: **bandwidth/continuity checks, external validity**; near-cutoff effect không tự thành ATE toàn thị trường. (5) Matched study: **Rosenbaum sensitivity với \(\Gamma\)** theo phương pháp phù hợp; không là E-value. (6) Target group không có source: **positivity/support failure**; thu thêm dữ liệu/pilot hoặc giới hạn target, không báo một ATE điểm chắc chắn. (7) Dự báo tốt nhưng modifier thiếu: đo modifier, stress effect heterogeneity, pilot target; AUC cao không bảo đảm khả năng vận chuyển tác động.

</details>

## Ghi nhớ

- **Internal validity** hỏi tác động có được nhận diện tốt ở nguồn không; **external validity/transportability** hỏi tác động đó còn áp dụng được ở đích không.
- **Source ATE ≠ target ATE** khi quần thể có tỷ trọng effect modifiers khác nhau: ví dụ giả định **+20 pp nguồn**, **+14 pp target**.
- **Standardization/importance weighting** đổi phân bố X, **không sửa** effect drift, treatment khác phiên bản, unmeasured effect modifiers hoặc lack of overlap.
- **Statistical CI** mô tả sampling uncertainty theo mô hình; **không tự bao phủ** unmeasured confounding, selection bias hay transport assumption failures.
- **Sensitivity với effect shift** kiểm tra kịch bản \(\tau_t=0,14+0,8d_{\mathrm{new}}+0,2d_{\mathrm{returning}}\), xác định **ngưỡng đảo quyết định**.
- **Sensitivity với U chưa đo** có thể dùng mô hình bias cộng minh họa \((q_1-q_0)\gamma\); đó là **giả định**, không phải phép chữa confounding đã được chứng minh.
- **E-value, Rosenbaum bounds, placebo/pre-trends, RDD/IV checks** trả lời **những loại giả định khác nhau**, không thay thế cho thiết kế phù hợp.
- **Overlap, consistency, cách đo outcome, cỡ mẫu từng tầng, target mix và treatment implementation** phải được đối soát trước khi khuyến nghị triển khai.
- Khi không có điều kiện nhận diện/overlap đủ tin cậy, **báo giới hạn và đề xuất pilot/thu dữ liệu** tốt hơn một ATE điểm thiếu cơ sở.

Trước khi mang một kết quả nhân quả sang nhóm khác, hãy hỏi: **“Nhóm đích khác nguồn ở những biến nào có thể sửa đổi hiệu ứng, và những giả định nào nếu thay đổi ở mức hợp lý sẽ khiến quyết định của chúng ta đảo chiều?”**
