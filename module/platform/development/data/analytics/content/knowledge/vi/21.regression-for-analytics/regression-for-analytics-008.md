# Giới thiệu mô hình đếm khi kết quả là số lần sự kiện

Trong **Data Analytics**, không phải mọi chỉ số đều là doanh thu liên tục hay kết quả Có/Không. Doanh nghiệp thường cần giải thích **số lần xảy ra một sự kiện**: số ticket hỗ trợ, số giao dịch lỗi, số lần khách quay lại, số sự cố vận hành hoặc số yêu cầu phát sinh trên một khoảng thời gian. Những kết quả này là **dữ liệu đếm (*count data*)**: nhận giá trị nguyên không âm, có thể bằng 0, có thể phân bố lệch phải và thường phụ thuộc vào **thời gian hoặc quy mô được quan sát**.

Ví dụ, trong dữ liệu giả định, quy trình cũ có **120 ticket trên 6.000 account-days**, còn quy trình mới có **112 ticket trên 8.000 account-days**. Số ticket thô chỉ giảm **8**, nhưng khi tính theo quy mô quan sát, tỷ suất giảm từ **20 xuống 14 ticket trên 1.000 account-days**, tương đương **giảm 30% về tỷ suất**. Một mô hình hồi quy đếm với **offset cho mức phơi nhiễm (*exposure*)** giúp so sánh trên cùng thang đo, thay vì chỉ nhìn tổng số sự kiện.

Bài thuộc chương **Hồi quy cho phân tích** này giới thiệu hồi quy **Poisson**, mô hình **Negative Binomial** cho tình huống quá phân tán, các trường hợp có nhiều số 0, cách đọc **incidence rate ratio (IRR)**, kiểm tra giả định và dùng **Python/statsmodels** để phân tích. Mục tiêu là biến câu hỏi kinh doanh thành mô hình phù hợp và khuyến nghị có căn cứ; **hồi quy trên dữ liệu quan sát không tự chứng minh quan hệ nhân quả**.

> **Dữ liệu học tập:** toàn bộ số ticket, account-days, chính sách chi phí và các ví dụ trong bài là **giả định**, không phải dữ liệu nội bộ của doanh nghiệp. Một `account-day` là một tài khoản đủ điều kiện được theo dõi trọn một ngày; một tài khoản có thể phát sinh **nhiều ticket** trong một ngày. Các ví dụ bổ sung về phân phối quá phân tán hoặc nhiều số 0 là **tình huống độc lập**, không được cộng vào bảng chính.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biến đếm**, **biến nhị phân**, **tỷ suất sự kiện** và **một giá trị liên tục**, để chọn họ mô hình đúng với đại lượng cần giải thích.
2. Giải thích cơ chế của **Poisson GLM**: phân phối đếm, **log link**, mức kỳ vọng có điều kiện và tham số hồi quy.
3. Dùng **offset \(\log(e_i)\)** khi các quan sát có **exposure** khác nhau; phân biệt offset với một biến giải thích có hệ số cần ước lượng.
4. Tính và diễn giải **IRR**, chênh lệch tỷ suất tuyệt đối, số sự kiện kỳ vọng khi triển khai trên cùng mức exposure.
5. Kiểm tra các dạng sai lệch thường gặp: **overdispersion**, **underdispersion**, **số 0 nhiều**, **phụ thuộc cụm/thời gian**, thiếu dữ liệu và sai mẫu số.
6. Hiểu khi nào cân nhắc **Negative Binomial**, **zero-inflated** hoặc **hurdle model**, thay vì mặc định tất cả dữ liệu đếm phải dùng Poisson.
7. Viết phân tích tự chứa với pandas, NumPy và statsmodels, đồng thời báo cáo **ước lượng, bất định, giới hạn và hành động kiểm chứng tiếp theo**.

## 2. Khi nào đầu ra là “số lần sự kiện”?

Một biến đếm \(Y\) mô tả **số sự kiện hợp lệ trong một cửa sổ quan sát được xác định**:

\[
Y\in\{0,1,2,3,\ldots\}.
\]

Ví dụ:

| Bài toán | Biến đích | Đơn vị/hạt dữ liệu | Cần đo exposure? |
| --- | --- | --- | --- |
| Số ticket hỗ trợ | Ticket phát sinh | Tài khoản–ngày hoặc nhóm–tuần | Thường cần **account-days** hoặc tài khoản đang hoạt động × thời gian. |
| Số lỗi hệ thống | Lỗi phát sinh | Máy chủ–giờ | Thường cần **server-hours** nếu máy chủ được theo dõi khác thời lượng. |
| Số lần sử dụng tính năng | Lượt dùng | Người dùng–tuần | Cần quy tắc **tuần đủ ngày**, hoặc thời gian được phép sử dụng. |
| Số đơn mỗi khách | Đơn trong 30 ngày | Khách–30 ngày | Nếu mỗi khách đều theo dõi đúng 30 ngày, exposure bằng nhau; nếu không, cần điều chỉnh. |
| Có phát sinh lỗi hay không | **0 hoặc 1** | Một request | **Biến nhị phân**; logistic/binomial có thể phù hợp hơn. |
| Giá trị giao dịch | Số tiền | Một giao dịch | **Liên tục**, không phải số lần sự kiện. |

Không phải mọi số nguyên đều là một biến đếm cần Poisson. Điểm đánh giá từ 1 đến 5 là **thang thứ bậc có giới hạn**, không giống số lần phát sinh sự kiện. Số lần thử đến khi thành công có thể cần một cơ chế phân phối khác. Nếu kết quả là **số lần thành công trên \(n\) lần thử** và có giới hạn \(0\le Y\le n\), mô hình **binomial** có thể phù hợp hơn Poisson.

### 2.1. Count và rate trả lời hai câu hỏi khác nhau

Gọi \(Y_i\) là số sự kiện ở quan sát \(i\), \(e_i>0\) là exposure tính bằng account-days:

\[
\text{Rate}_i=\frac{Y_i}{e_i}.
\]

Nếu muốn trình bày trên 1.000 account-days:

\[
\text{Rate}_{i,\;1000}
=\frac{Y_i}{e_i}\times1000.
\]

**Count** cho biết tổng khối lượng công việc; **rate** cho biết tần suất sự kiện **trên cùng cơ hội phát sinh**. Một nhóm có nhiều ticket hơn vì theo dõi gấp đôi số account-days chưa chắc có tỷ suất ticket cao hơn.

Chọn exposure phải có lý do nghiệp vụ. `account-days` phù hợp khi mỗi tài khoản hoạt động mỗi ngày tạo cơ hội phát sinh ticket; với số lỗi tính theo server, `server-hours` thường có nghĩa hơn. **Không dùng mẫu số có sẵn nhưng không phản ánh cơ hội xảy ra sự kiện** chỉ để làm tỷ lệ đẹp hơn.

## 3. Bộ dữ liệu xuyên suốt: hai quy trình, exposure khác nhau

Giả sử hai quy trình hỗ trợ được quan sát trong sáu kỳ. Mỗi kỳ–quy trình là một dòng, số ticket là **sự kiện mới phát sinh trong kỳ**, không phải số ticket đang mở cuối kỳ. `account_days` được đối soát từ danh sách tài khoản đủ điều kiện và thời lượng theo dõi.

| Kỳ | Account-days cũ | Ticket cũ | Account-days mới | Ticket mới |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1.000 | 19 | 1.000 | 16 |
| 2 | 1.200 | 28 | 1.500 | 25 |
| 3 | 800 | 12 | 1.000 | 10 |
| 4 | 1.000 | 25 | 1.500 | 18 |
| 5 | 1.500 | 27 | 2.000 | 28 |
| 6 | 500 | 9 | 1.000 | 15 |
| **Tổng** | **6.000** | **120** | **8.000** | **112** |

Các phép cộng quan trọng:

\[
e_C=1000+1200+800+1000+1500+500=\boxed{6000},
\]

\[
y_C=19+28+12+25+27+9=\boxed{120}.
\]

\[
e_T=1000+1500+1000+1500+2000+1000=\boxed{8000},
\]

\[
y_T=16+25+10+18+28+15=\boxed{112}.
\]

Tỷ suất tổng hợp được tính **từ tổng tử số chia tổng exposure**, không lấy trung bình đơn giản các tỷ suất theo kỳ nếu exposure khác nhau:

\[
\hat r_C=\frac{120}{6000}\times1000
=\boxed{20\text{ ticket/1.000 account-days}},
\]

\[
\hat r_T=\frac{112}{8000}\times1000
=\boxed{14\text{ ticket/1.000 account-days}}.
\]

Hai thước đo:

\[
\text{Rate difference}=14-20
=\boxed{-6\text{ ticket/1.000 account-days}},
\]

\[
\text{Rate ratio}=\frac{14}{20}
=\boxed{0{,}70}.
\]

Nói theo phần trăm tương đối: \((0{,}70-1)\times100\%=\boxed{-30\%}\). Đây là **giảm 30% tỷ suất**, không phải “giảm 30 ticket” hoặc “giảm 30 điểm phần trăm”.

### 3.1. Vì sao so tổng số ticket có thể đánh lạc hướng?

Số ticket thô chỉ giảm từ **120 xuống 112** (giảm **6,67%**) nhưng số account-days được theo dõi **tăng từ 6.000 lên 8.000**, tức tăng **33,33%**. Nếu hai quy trình có cùng tỷ suất 20 ticket/1.000 account-days, nhóm mới với 8.000 account-days sẽ có kỳ vọng **160 ticket**, không phải 120. Quan sát **112 ticket** cho thấy tỷ suất thấp hơn mức tham chiếu này.

**Chưa thể nói “quy trình mới làm giảm ticket 30%” theo nghĩa nhân quả.** Sáu kỳ của hai quy trình có thể khác nhau về loại khách, mức độ phức tạp, mùa vụ, kênh hỗ trợ và điều kiện vận hành. Bảng là dữ liệu mô tả và hồi quy minh họa; muốn suy nhân quả cần thiết kế phân bổ hoặc chiến lược điều chỉnh phù hợp.

### 3.2. Điều kiện dữ liệu trước khi hồi quy

Trong tình huống minh họa, giả định:

- Hai nhóm có **định nghĩa ticket** như nhau, đã loại ticket trùng và phân loại cùng quy tắc.
- Mỗi dòng là **một kỳ × một quy trình**; không có kỳ bị thiếu hoặc chồng lấn.
- Mọi `account_days` đều **dương**, cùng đơn vị; tổng exposure bằng số tài khoản đủ điều kiện nhân thời gian thực sự được theo dõi.
- Ticket phát sinh trong kỳ đều được ghi nhận, không nhầm **ticket tạo mới** với **ticket còn tồn**.
- Không có dòng `NULL` bị đổi thành 0 mà không kiểm tra nguồn.

Những điều kiện này là **giả định học tập**, không phải sự thật suy ra từ 12 con số. Với dữ liệu nguồn, phải đối chiếu hệ thống giao dịch/ticket và lịch job.

## 4. Hồi quy Poisson: mô hình hóa số sự kiện có điều kiện

Với một số sự kiện không âm \(Y_i\), mô hình Poisson cơ bản giả định:

\[
Y_i\mid X_i,e_i\sim\operatorname{Poisson}(\mu_i),
\qquad \mu_i>0.
\]

Hàm khối xác suất:

\[
P(Y_i=y\mid\mu_i)
=\frac{e^{-\mu_i}\mu_i^y}{y!},
\quad y=0,1,2,\ldots
\]

Hai đặc điểm của Poisson:

\[
E[Y_i\mid X_i,e_i]=\mu_i,
\qquad
\operatorname{Var}(Y_i\mid X_i,e_i)=\mu_i.
\]

Điều kiện **mean = variance** là đặc điểm của phân phối Poisson **có điều kiện theo các biến đã mô hình hóa**, không phải mệnh đề rằng mean và variance của **mọi số đếm trong toàn bảng** phải bằng nhau. Trộn các nhóm có mức kỳ vọng khác nhau sẽ làm phân phối gộp có phương sai lớn hơn dù từng nhóm có thể phù hợp với Poisson.

### 4.1. Vì sao dùng log link?

Hồi quy tuyến tính thường viết \(E[Y\mid X]=\beta_0+\beta_1X\). Công thức này có thể dự đoán số ticket âm nếu đầu vào nằm ngoài vùng quan sát. Với Poisson GLM dùng **hàm liên kết log**:

\[
\boxed{
\log(\mu_i)=\beta_0+\beta_1X_{i1}+\cdots+\beta_pX_{ip}
}.
\]

Suy ra:

\[
\mu_i=\exp(\beta_0+\beta_1X_{i1}+\cdots+\beta_pX_{ip})>0.
\]

Hàm mũ cho kỳ vọng dương và cho phép hiệu ứng **nhân** theo hệ số. Poisson vẫn có thể quan sát \(Y_i=0\); **log link tác động lên kỳ vọng \(\mu_i\), không yêu cầu lấy \(\log(Y_i)\)**. Vì thế Poisson GLM không gặp lỗi \(\log 0\) khi có dòng đếm bằng 0.

### 4.2. Poisson là một mô hình xác suất, không phải mọi giả định đều dễ đạt

Mô hình cần kiểm tra mức kỳ vọng có điều kiện, cấu trúc phụ thuộc giữa quan sát, độ phân tán và chất lượng exposure. Nếu số ticket có thể tương quan trong cùng một khách hàng/đội hoặc theo thời gian, việc coi mọi kỳ là **độc lập** sẽ cho SE sai. Nếu một vài khách phát sinh nhiều ticket, mô hình có thể cần **hiệu ứng theo khách, cụm hoặc phân phối Negative Binomial**, chứ không chỉ tăng số dòng.

## 5. Offset: so sánh số sự kiện theo cùng mức phơi nhiễm

Khi mỗi dòng có thời gian/quy mô theo dõi khác nhau, mô hình hóa **tỷ suất** bằng Poisson với **offset exposure**:

\[
\mu_i=e_i\,r_i,
\]

trong đó \(e_i\) là exposure và \(r_i\) là tỷ suất kỳ vọng trên **một đơn vị exposure**.

Lấy log:

\[
\boxed{
\log(\mu_i)=\log(e_i)+\beta_0+\beta_1X_i.
}
\]

**Offset \(\log(e_i)\) có hệ số cố định bằng 1.** Nó nói rằng, khi các yếu tố khác giữ nguyên, nhân exposure lên \(k\) lần thì số sự kiện kỳ vọng cũng nhân \(k\) lần. Không ước lượng hệ số offset như một hệ số bình thường.

### 5.1. Chọn đơn vị để hệ số chặn dễ đọc

Trong bảng chính, đặt:

\[
e_i=\frac{\mathrm{account\_days}_i}{1000}.
\]

Như vậy \(e_i\) là số **nghìn account-days**, và mô hình hai nhóm là:

\[
\boxed{
\log(\mu_i)=\log(e_i)+\beta_0
+\beta_1\mathrm{new}_i,
}
\]

với \(\mathrm{new}_i=0\) cho quy trình cũ và \(1\) cho quy trình mới.

Khi `new=0`:

\[
\mu_i=e_i\,e^{\beta_0}.
\]

Với dữ liệu tổng hợp trên, ước lượng tỷ suất cũ là 20 ticket/1.000 account-days:

\[
\widehat{\beta}_0=\log(20)\approx\boxed{2{,}996}.
\]

Khi `new=1`:

\[
\mu_i=e_i\,e^{\beta_0+\beta_1},
\]

và hệ số của nhóm mới:

\[
\widehat{\beta}_1
=\log(14/20)
=\log(0{,}70)
\approx\boxed{-0{,}3567}.
\]

Mô hình có hai hệ số này **tái tạo đúng tỷ suất gộp của hai nhóm** nếu chỉ có biến nhóm và offset, vì ước lượng Poisson MLE khi đó tương đương tổng count chia tổng exposure từng nhóm.

### 5.2. Không nhầm offset với predictor

| Cách đưa exposure vào mô hình | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `offset=log(exposure)` | Hệ số của log exposure **cố định 1**, mô hình hóa count theo rate. | Cần exposure **dương**, cùng định nghĩa/đơn vị. |
| `exposure=exposure` trong API có hỗ trợ | Phần mềm tự lấy log exposure làm offset. | **Không truyền đồng thời exposure và offset** cho cùng lượng để tránh tính hai lần. |
| Thêm `log(exposure)` như một biến dự báo | Hệ số **được ước lượng** từ dữ liệu. | Giả định khác; có thể dùng khi cần kiểm tra quy luật mở rộng không tỷ lệ, nhưng không tương đương offset. |
| Tính trước `Y/exposure`, rồi OLS trên rate | Mô hình hóa rate như liên tục bằng phép chia trước. | Dễ có sai số không đồng nhất phương sai, dự đoán rate âm và xử lý số 0 kém. |

Với dòng exposure **bằng 0**, \(\log(0)\) không xác định. Nếu count bằng 0 do không hề có cơ hội phát sinh sự kiện, cần xử lý riêng theo hợp đồng dữ liệu. Nếu **count > 0 mà exposure = 0**, có khả năng sai định nghĩa, đo thiếu hoặc gán nhầm kỳ; không được thay exposure bằng một số rất nhỏ để làm cho mô hình chạy.

## 6. Diễn giải hệ số: incidence rate ratio (IRR)

Trong mô hình log link:

\[
\log(\mu_i)=\log(e_i)+\beta_0+\beta_1\mathrm{new}_i,
\]

so cùng exposure:

\[
\frac{E[Y_i\mid \mathrm{new}=1,e_i]}
{E[Y_i\mid \mathrm{new}=0,e_i]}
=\boxed{\exp(\beta_1)}.
\]

Đại lượng \(\exp(\beta_1)\) được gọi là **incidence rate ratio**, ký hiệu IRR.

Với dữ liệu minh họa:

\[
\widehat{\mathrm{IRR}}=\exp(-0{,}3567)
\approx\boxed{0{,}70}.
\]

Diễn giải: **ở cùng mức account-days**, tỷ suất ticket kỳ vọng của nhóm mới bằng **70%** của nhóm cũ, tức **thấp hơn 30% tương đối**, theo mô hình không điều chỉnh thêm.

**IRR không phải odds ratio**. Với một người có thể tạo nhiều ticket, tỷ suất số ticket/đơn vị thời gian không bị giới hạn ở 100%, còn odds của sự kiện nhị phân có định nghĩa khác. Đừng nói “xác suất mỗi người tạo ticket giảm 30%” khi estimand là **tỷ suất ticket trên account-days**.

### 6.1. Biến liên tục và tương tác

Nếu bổ sung một predictor liên tục \(x\) vào mô hình:

\[
\log(\mu_i)=\log(e_i)+\beta_0+\beta_1\mathrm{new}_i+\beta_2x_i,
\]

thì tăng \(x\) **một đơn vị**, giữ các biến khác không đổi, làm tỷ suất kỳ vọng nhân với \(\exp(\beta_2)\). Nếu \(x\) là phần trăm nhập trên thang 0–100, một đơn vị là **một điểm phần trăm**; nếu \(x\) nhập trên thang 0–1, một đơn vị là **100 điểm phần trăm**. Không diễn giải hệ số khi chưa biết thang đo.

Nếu thêm tương tác giữa `new` và loại khách:

\[
\log(\mu_i)=\log(e_i)+\beta_0+\beta_1\mathrm{new}_i
+\beta_2\mathrm{VIP}_i+\beta_3(\mathrm{new}_i\mathrm{VIP}_i),
\]

IRR của quy trình mới trong nhóm không VIP là \(\exp(\beta_1)\); trong VIP là \(\exp(\beta_1+\beta_3)\). Không dùng riêng \(\exp(\beta_1)\) làm “tác động chung” nếu mô hình có tương tác.

## 7. Dự báo count theo cùng exposure và tác động quy mô

Giả sử muốn dự báo số ticket trong một kỳ có **2.000 account-days** với cơ cấu/điều kiện tương tự dữ liệu học tập:

\[
E[Y_C\mid e=2000]=20\times\frac{2000}{1000}
=\boxed{40\text{ ticket}},
\]

\[
E[Y_T\mid e=2000]=14\times\frac{2000}{1000}
=\boxed{28\text{ ticket}}.
\]

Chênh lệch count kỳ vọng:

\[
28-40=\boxed{-12\text{ ticket trên 2.000 account-days}}.
\]

Nếu triển khai trên **50.000 account-days** có cùng đặc điểm như mẫu:

| Phương án | Tỷ suất ước lượng | Count kỳ vọng trên 50.000 account-days |
| --- | ---: | ---: |
| Cũ | 20/1.000 | **1.000 ticket** |
| Mới | 14/1.000 | **700 ticket** |
| **Mới − cũ** | −6/1.000 | **−300 ticket** |

**Đây là chênh lệch kỳ vọng theo mô hình**, không phải cam kết triển khai thực tế tiết kiệm đúng 300 ticket. Count thật còn dao động, và khách hàng/điều kiện vận hành tương lai có thể khác những kỳ đã quan sát.

Nếu muốn biến chênh ticket thành tiền, phải xác định **chi phí biên mỗi ticket**, năng lực vận hành và việc quy trình mới có làm tăng chi phí hoặc ảnh hưởng chất lượng hỗ trợ không. Chỉ lấy 300 nhân chi phí trung bình kế toán có thể phóng đại lợi ích nếu chi phí đó không thay đổi cùng số ticket.

## 8. Khoảng bất định cho IRR và rate difference

Trong mô hình đơn giản gồm hai nhóm độc lập theo Poisson với tỷ suất không đổi trong từng nhóm, ta có thể dùng xấp xỉ cho log rate ratio dựa trên **tổng sự kiện**:

\[
\widehat{\operatorname{SE}}(\log\widehat{\mathrm{IRR}})
\approx\sqrt{\frac1{y_T}+\frac1{y_C}}.
\]

Ở đây:

\[
\widehat{\operatorname{SE}}
=\sqrt{\frac1{112}+\frac1{120}}
\approx\boxed{0{,}1314}.
\]

Với \(\log(\widehat{\mathrm{IRR}})=\log(0{,}70)\approx-0{,}3567\), khoảng Wald 95% trên thang log:

\[
-0{,}3567\pm1{,}96(0{,}1314).
\]

Lấy hàm mũ hai đầu:

\[
\boxed{
CI_{95\%}(\mathrm{IRR})\approx[0{,}54;\ 0{,}91].
}
\]

Diễn giải **dưới giả định Poisson độc lập và phương pháp Wald này**: IRR ước lượng 0,70; khoảng tương ứng với mức tỷ suất thấp hơn khoảng **9% đến 46%** (làm tròn theo cận IRR). **Không diễn giải** khoảng tin cậy frequentist là “có 95% xác suất tham số thật nằm trong khoảng đã thấy”.

### 8.1. Vì sao một khoảng nhỏ chưa đủ để kết luận nhân quả?

Khoảng trên **chưa tính**:

- Phụ thuộc giữa các kỳ trong cùng quy trình hoặc khách hàng lặp lại.
- Khác biệt loại khách, tuần, mùa vụ hay mức độ phức tạp ticket.
- Sai số do `account_days` được đo không chính xác.
- Quá phân tán so với Poisson.
- Thiên lệch chọn quy trình và thay đổi định nghĩa ticket.

Nếu có những vấn đề trên, SE có thể lớn hơn (hoặc đôi khi khác theo hướng khác), khoảng tin cậy có thể rộng hơn và kết luận thay đổi. **Một CI không chứa 1** theo mô hình Poisson đơn giản không tự xác nhận hiệu quả can thiệp.

### 8.2. Khoảng của tỷ suất và count tương lai khác nhau

Khoảng tin cậy cho **IRR tham số** trả lời sự bất định về **tỷ số tỷ suất ước lượng**. Khoảng dự đoán cho **số ticket trong một kỳ tương lai** phải cộng dao động count, thường lớn hơn khoảng chỉ phản ánh bất định tham số. Không lấy hai đầu CI của IRR nhân count dự báo rồi gọi ngay là khoảng dự đoán count thực tế.

## 9. Độ phân tán: khi nào Poisson không phù hợp?

Theo mô hình Poisson có điều kiện:

\[
\operatorname{Var}(Y_i\mid X_i,e_i)=E[Y_i\mid X_i,e_i]=\mu_i.
\]

**Overdispersion** xảy ra khi phương sai có điều kiện lớn hơn mức Poisson mô tả; **underdispersion** là phương sai nhỏ hơn. Không kiểm tra điều đó bằng cách lấy phương sai thô của toàn bảng rồi so với trung bình thô khi các dòng có exposure và nhóm khác nhau.

### 9.1. Dấu hiệu kiểm tra sau khi fit

Một chỉ báo mô tả thường dùng là **Pearson dispersion**:

\[
\widehat\phi
=\frac{\sum_i (y_i-\hat\mu_i)^2/\hat\mu_i}
{n-p},
\]

trong đó \(p\) là số tham số hồi quy đã ước lượng, bao gồm intercept; dùng số bậc tự do phần dư phù hợp. Giá trị **lớn hơn 1 đáng kể** có thể báo hiệu overdispersion; giá trị dưới 1 có thể gợi ý underdispersion. Đây là **công cụ chẩn đoán**, không phải kiểm định tuyệt đối hay ngưỡng vạn năng, đặc biệt với số dòng ít.

Với đúng 12 dòng của ví dụ chính, mô hình chỉ có intercept và biến `new`, nên \(n-p=12-2=10\). Tỷ suất fitted lần lượt 20 và 14 trên mỗi 1.000 account-days. Với các count đã cho, Pearson dispersion xấp xỉ **0,61**, **không cho thấy overdispersion trong bảng rất nhỏ này**. Không nên viện dẫn bảng này như bằng chứng phải dùng Negative Binomial; mục tiêu chính là minh họa **exposure/offset và IRR**.

### 9.2. Ví dụ riêng có variance lớn hơn mean

Xét **10 đơn vị quan sát độc lập giả định với cùng exposure**, số lần sự kiện:

\[
[0,0,0,1,1,2,2,3,3,8].
\]

Tổng bằng 20, nên mean là:

\[
\bar y=20/10=\boxed{2}.
\]

Tổng bình phương sai lệch so mean là:

\[
\sum_i(y_i-2)^2=\boxed{52}.
\]

Phương sai mẫu:

\[
s^2=\frac{52}{10-1}\approx\boxed{5{,}78}.
\]

Ở ví dụ riêng này, phương sai mẫu **lớn hơn mean 2**. Nó là **tín hiệu thô** để xem xét overdispersion, nhưng vẫn cần kiểm tra mô hình có điều kiện, cỡ mẫu, phụ thuộc và heterogeneity. Một ngoại lệ 8 sự kiện có thể là **biến cố thật** chứ không phải lỗi cần xóa.

### 9.3. Nguyên nhân thường gặp của overdispersion

- Các khách/cửa hàng có **mức rủi ro cơ bản khác nhau** chưa được giải thích bởi predictor.
- Cụm người dùng/tài khoản, thời gian, địa lý làm các sự kiện **phụ thuộc**.
- Sự cố tập trung thành **đợt bùng phát**, thay vì phát sinh gần độc lập.
- Thiếu biến quan trọng như mùa vụ, loại ticket, loại khách hoặc lưu lượng.
- Số 0 nhiều hơn dự đoán do nhiều đối tượng thực chất không có khả năng phát sinh sự kiện.
- Sai chuẩn hóa exposure hoặc thay đổi quy tắc đếm.

Đừng mặc định “overdispersion → Negative Binomial và kết thúc”. Nếu vấn đề gốc là **nhân bản dòng, bỏ sót biến mùa vụ hoặc tương quan theo người**, chuyển phân phối có thể không giải quyết nguyên nhân.

## 10. Negative Binomial: mở rộng khi count quá phân tán

Một dạng phổ biến của hồi quy Negative Binomial là **NB2**:

\[
E[Y_i\mid X_i,e_i]=\mu_i,
\]

\[
\boxed{
\operatorname{Var}(Y_i\mid X_i,e_i)
=\mu_i+\alpha\mu_i^2,\qquad \alpha\ge0.
}
\]

Khi \(\alpha=0\) theo giới hạn, phương sai tiến về \(\mu_i\) như Poisson. Với \(\alpha>0\), phương sai tăng nhanh hơn mean, hữu ích khi có heterogeneity chưa giải thích khiến count dao động lớn.

Phần mô hình trung bình có thể **giữ cùng log link và exposure offset**:

\[
\log(\mu_i)=\log(e_i)+\beta_0+\beta_1\mathrm{new}_i+\cdots.
\]

Khi đó \(\exp(\beta_1)\) vẫn được diễn giải là **tỷ số tỷ suất kỳ vọng có điều kiện**, nếu mô hình và covariate được định nghĩa phù hợp. Negative Binomial không tự đổi mục tiêu thành “xác suất có ít nhất một ticket”.

### 10.1. Phân biệt hai kiểu sử dụng trong statsmodels

- `GLM(..., family=sm.families.NegativeBinomial(alpha=...))` dùng một **giá trị alpha truyền vào**, không tự ước lượng alpha qua cú pháp GLM đó.
- `statsmodels.discrete.discrete_model.NegativeBinomial(..., loglike_method="nb2")` có thể **ước lượng alpha** từ dữ liệu bằng likelihood, với điều kiện mô hình có thể nhận dạng và hội tụ.

Không ghi “đã ước lượng overdispersion” nếu thực ra chỉ đặt `alpha=1` mặc định rồi fit GLM. Với mẫu ít, alpha có thể ước lượng thiếu ổn định và mô hình phức tạp dễ overfit.

### 10.2. Quasi-Poisson và robust SE là câu trả lời khác

Nếu **công thức mean-rate Poisson** có vẻ phù hợp nhưng phương sai không đúng, một giải pháp có thể là **quasi-Poisson/SE điều chỉnh** hoặc **sandwich robust SE** để làm suy luận bền hơn với một số vi phạm phương sai. Chúng không tự tạo cùng một mô hình xác suất đầy đủ như Negative Binomial, và không khắc phục sai định nghĩa exposure hay sự phụ thuộc cụm nếu cách tính SE bỏ qua cấu trúc cụm.

Đối với dữ liệu nhiều nhóm/tài khoản lặp lại theo thời gian, có thể cần **cluster-robust SE, GEE hoặc mô hình hiệu ứng ngẫu nhiên**, tùy mục tiêu và số lượng cụm. **Ít cụm** làm các xấp xỉ robust khó đáng tin; không thể mặc định 6 kỳ đủ để ước lượng một SE theo cụm ổn định.

## 11. Count có quá nhiều số 0: không tự động chọn zero-inflated

Số ticket bằng 0 có thể là kết quả **bình thường** của một quá trình Poisson. Nếu kỳ vọng chỉ \(\mu=1\), xác suất không có sự kiện là:

\[
P(Y=0\mid\mu=1)=e^{-1}\approx\boxed{36{,}79\%}.
\]

Trong mô hình Poisson tổng quát:

\[
P(Y_i=0\mid X_i,e_i)=e^{-\mu_i}.
\]

Do đó phải so **tỷ lệ số 0 quan sát** với **số 0 dự đoán có điều kiện theo từng dòng** (mức exposure và predictor của mỗi dòng) trước khi kết luận có “quá nhiều số 0”.

### 11.1. Một ví dụ riêng về số 0

Mười dòng đếm giả định độc lập với cùng exposure:

\[
[0,0,0,0,0,0,1,1,3,5].
\]

Mean là \(10/10=1\), có **6/10 = 60%** số 0; mô hình Poisson đồng nhất với mean 1 dự đoán xác suất zero khoảng **36,79%**. Đây là một **tín hiệu khám phá**, nhưng **n=10 quá ít** để tự chứng minh một cơ chế tạo zero riêng biệt. Một số 0 tăng cao có thể do exposure nhỏ, phân khúc khác nhau hoặc overdispersion, chứ không nhất thiết là “structural zeros”.

### 11.2. Zero-inflated Poisson (ZIP)

ZIP kết hợp hai cơ chế:

1. Cơ chế **structural zero** với xác suất \(\pi_i\): đơn vị nằm ở trạng thái không sinh sự kiện theo mô hình.
2. Cơ chế **count** với xác suất \(1-\pi_i\): nếu đi vào nhánh này, số sự kiện theo Poisson, **vẫn có thể bằng 0**.

Với \(Y_i=0\):

\[
P(Y_i=0)=\pi_i+(1-\pi_i)e^{-\mu_i}.
\]

Với \(y\ge1\):

\[
P(Y_i=y)=(1-\pi_i)
\frac{e^{-\mu_i}\mu_i^y}{y!}.
\]

ZIP có hai phần cần giải thích và có thể khó phân biệt về thực nghiệm khi dữ liệu nhỏ. Đặc biệt, **thấy nhiều số 0 không chứng minh một khách cụ thể thuộc “nhóm structural zero”**.

### 11.3. Hurdle model

Hurdle tách:

1. **Có sự kiện nào hay không**: mô hình nhị phân cho \(P(Y>0)\).
2. **Nếu đã có sự kiện, số lần là bao nhiêu**: phân phối đếm **được cắt tại 0** (zero-truncated Poisson/NB hoặc lựa chọn phù hợp).

Khác với ZIP, nhánh đếm của hurdle **không tạo giá trị 0**. Hurdle hữu ích nếu doanh nghiệp có hai quyết định thật sự khác nhau, như **khách có liên hệ hỗ trợ lần nào không** và **nếu có, liên hệ mấy lần**.

| Mô hình | Cơ chế số 0 | Độ phân tán | Khi cân nhắc |
| --- | --- | --- | --- |
| **Poisson** | Zero từ cùng quá trình Poisson | Var = mean có điều kiện | Count phát sinh đơn giản, exposure rõ, kiểm tra phù hợp. |
| **Negative Binomial NB2** | Zero từ phân phối NB | Var = \(\mu+\alpha\mu^2\) | Quá phân tán còn tồn tại sau điều chỉnh covariate. |
| **ZIP/ZINB** | Trộn nhánh structural zero và count | Phụ thuộc nhánh đếm | Có giả thuyết nghiệp vụ về hai cơ chế tạo zero. |
| **Hurdle** | Nhánh riêng cho có/không, nhánh dương zero-truncated | Tùy mô hình dương | “Có phát sinh?” và “Nếu có, bao nhiêu?” là hai hành vi khác nhau. |

Không chỉ chọn mô hình theo AIC nhỏ nhất trên tập train. Cần xem **kiểm tra dự báo ngoài mẫu, hiệu chỉnh số 0/đuôi đếm, tính ổn định và khả năng diễn giải nghiệp vụ**.

## 12. Chất lượng dữ liệu và thiết kế phân tích quan trọng hơn tên mô hình

### 12.1. Tính đầy đủ và định nghĩa sự kiện

Một bảng đếm thường được tạo bằng `GROUP BY` từ log sự kiện. Kiểm tra trước khi fit:

1. **Event ID duy nhất:** có lặp event do retry hoặc JOIN 1–N không?
2. **Thời gian bắt đầu/kết thúc:** count và exposure có cùng kỳ, cùng múi giờ, cùng điều kiện hoàn tất không?
3. **Lọc nghiệp vụ:** ticket test, ticket bị hủy và ticket gộp có quy tắc xử lý thống nhất không?
4. **Không có event vs log thiếu:** một kỳ thật sự 0 ticket khác với pipeline chưa đồng bộ.
5. **Exposure dương và hợp lệ:** account-days được đo từ quần thể đủ điều kiện; tài khoản inactive có bị lẫn không?
6. **Trùng đơn vị phân tích:** một account-day có được đếm nhiều lần khi join phân khúc không?
7. **Thay đổi định nghĩa:** nếu thay cách phân loại ticket trong kỳ sau, mức giảm có thể là artefact.

### 12.2. Exposure có thể bị ảnh hưởng bởi can thiệp

Nếu quy trình mới làm khách rời hệ thống sớm hơn, số `account_days` của nhóm mới cũng thay đổi. Khi chia ticket cho account-days, ta đang ước lượng **tỷ suất trên thời gian có mặt**, không phải **tổng tác động trên tất cả người dùng đã được phân bổ**. Exposure khi đó có thể là một biến **sau can thiệp (*post-treatment*)**, làm câu hỏi nhân quả phức tạp hơn.

Vì vậy phải chọn estimand từ trước: **số ticket/người được phân bổ**, **ticket/account-day đang hoạt động**, hay **xác suất người dùng tạo ít nhất một ticket**? Không tùy ý thay đổi mẫu số sau khi nhìn kết quả để tạo tác động mạnh.

### 12.3. Phụ thuộc theo thời gian và cụm

Sáu kỳ của một quy trình có thể chia sẻ đội vận hành, quy trình logging, sản phẩm và mùa vụ. Dù dữ liệu có 12 dòng, không thể khẳng định đó là **12 đơn vị độc lập** cho suy luận. Nếu có dữ liệu theo nhiều cửa hàng/người dùng, cần cân nhắc **cluster-robust SE** theo đơn vị ngẫu nhiên hóa hoặc thiết kế mẫu; với chuỗi thời gian, xem **tự tương quan, xu hướng và ngày lễ**.

Không có kỹ thuật nào cho phép “biến mỗi ticket thành một mẫu độc lập” nếu cùng một account tạo nhiều ticket và cần suy luận theo account.

## 13. Thực hành Python: dữ liệu, rate và Poisson offset

Đoạn mã dưới đây dùng **pandas, NumPy và statsmodels**, với dữ liệu giả định của mục 3. Có thể chạy từng khối theo thứ tự trong một phiên Python; mã không truy cập bất kỳ nguồn ngoài nào.

### 13.1. Lập bảng và kiểm tra hợp đồng dữ liệu

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame({
    "period": list(range(1, 7)) * 2,
    "treatment": [0] * 6 + [1] * 6,
    "account_days": [
        1000, 1200, 800, 1000, 1500, 500,
        1000, 1500, 1000, 1500, 2000, 1000,
    ],
    "tickets": [
        19, 28, 12, 25, 27, 9,
        16, 25, 10, 18, 28, 15,
    ],
})

# Grain: mỗi cặp kỳ × quy trình chỉ có một dòng.
assert len(df) == 12
assert not df.duplicated(["period", "treatment"]).any()
assert df.groupby("treatment")["period"].nunique().eq(6).all()

# Kiểm tra exposure và count.
assert df["account_days"].notna().all()
assert df["tickets"].notna().all()
assert (df["account_days"] > 0).all()
assert (df["tickets"] >= 0).all()
assert np.all(df["tickets"] == np.floor(df["tickets"]))

df["exposure_k"] = df["account_days"] / 1000.0
df["observed_rate_per_1000"] = (
    df["tickets"] / df["exposure_k"]
)

group_totals = df.groupby("treatment", as_index=True).agg(
    total_exposure=("account_days", "sum"),
    total_tickets=("tickets", "sum"),
)
group_totals["rate_per_1000"] = (
    1000 * group_totals["total_tickets"]
    / group_totals["total_exposure"]
)

assert group_totals.loc[0, "total_exposure"] == 6000
assert group_totals.loc[1, "total_exposure"] == 8000
assert group_totals.loc[0, "total_tickets"] == 120
assert group_totals.loc[1, "total_tickets"] == 112
assert np.isclose(group_totals.loc[0, "rate_per_1000"], 20)
assert np.isclose(group_totals.loc[1, "rate_per_1000"], 14)

print(group_totals)
~~~

**Chú ý:** dữ liệu có tên `period` nhưng không có thông tin thực về ngày, mùa vụ hoặc sự phân bổ ngẫu nhiên. Các kiểm tra này bảo đảm **số học và grain** cho ví dụ, chưa chứng minh bảng nguồn đủ chất lượng để đưa vào báo cáo chính thức.

### 13.2. Fit GLM Poisson với offset

~~~python
import statsmodels.api as sm

X = sm.add_constant(df[["treatment"]], has_constant="add")
y = df["tickets"]
log_exposure_k = np.log(df["exposure_k"])

poisson_fit = sm.GLM(
    y,
    X,
    family=sm.families.Poisson(),
    offset=log_exposure_k,
).fit()

beta0 = float(poisson_fit.params["const"])
beta1 = float(poisson_fit.params["treatment"])
irr = np.exp(beta1)

# Chỉ có hai nhóm + offset: MLE khớp rate gộp từng nhóm.
assert np.isclose(np.exp(beta0), 20, atol=1e-6)
assert np.isclose(np.exp(beta0 + beta1), 14, atol=1e-6)
assert np.isclose(beta1, np.log(0.7), atol=1e-6)
assert np.isclose(irr, 0.7, atol=1e-6)

model_based_ci = poisson_fit.conf_int().loc["treatment"]
irr_ci = np.exp(model_based_ci.to_numpy())

dispersion = poisson_fit.pearson_chi2 / poisson_fit.df_resid
assert poisson_fit.df_resid == 10
assert dispersion > 0

print("Poisson coefficients:", poisson_fit.params)
print("IRR (new vs old):", round(irr, 3))
print("Poisson model-based 95% IRR CI:", irr_ci)
print("Pearson dispersion:", round(dispersion, 3))
~~~

`poisson_fit.conf_int()` dùng SE theo mô hình fitted, nên chỉ có diễn giải nếu giả định về likelihood và cấu trúc độc lập phù hợp. Với số dòng rất ít, đặc biệt nếu có phụ thuộc kỳ, **không nên dùng khoảng này như bằng chứng xác nhận nhân quả**.

### 13.3. Dự đoán hai phương án ở cùng exposure

~~~python
# Dự báo kỳ vọng cho MỖI phương án trên cùng 2.000 account-days.
new_X = sm.add_constant(
    pd.DataFrame({"treatment": [0, 1]}),
    has_constant="add",
)
new_offset = np.log(np.array([2.0, 2.0]))

prediction = poisson_fit.get_prediction(
    new_X, offset=new_offset
).summary_frame()

expected = prediction["mean"].to_numpy()
np.testing.assert_allclose(expected, [40, 28], atol=1e-6)

print(
    pd.DataFrame({
        "treatment": [0, 1],
        "account_days": [2000, 2000],
        "expected_tickets": expected,
    })
)

# Đây là chênh lệch KỲ VỌNG, không phải số ticket chắc chắn giảm.
print("Expected difference, new - old:", expected[1] - expected[0])
~~~

`get_prediction(...).summary_frame()` ở đây cung cấp thông tin về **kỳ vọng có điều kiện** của Poisson GLM. Nếu người dùng cần **khoảng dự đoán số ticket thực tế** cho kỳ tới, phải xem thêm phương sai của count/Negative Binomial, độ bất định tham số và thay đổi môi trường.

## 14. Thực hành Python: quá phân tán và Negative Binomial

Đây là **một tình huống mô phỏng riêng**, không sử dụng 12 dòng ở bảng chính để tuyên bố có overdispersion. Ta tạo nhiều đơn vị quan sát với exposure khác nhau, dùng một Negative Binomial giả định với phương sai lớn hơn mean, sau đó so mô hình Poisson và NB2.

~~~python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.discrete.discrete_model import NegativeBinomial

rng = np.random.default_rng(2026)
n_obs = 400

sim = pd.DataFrame({
    "treatment": rng.integers(0, 2, size=n_obs),
    "account_days": rng.choice(
        [500, 1000, 2000], size=n_obs
    ),
})
sim["exposure_k"] = sim["account_days"] / 1000.0

# Hệ số kỳ vọng được đặt trước để mô phỏng.
mean_count = (
    sim["exposure_k"].to_numpy()
    * 20
    * np.exp(np.log(0.7) * sim["treatment"].to_numpy())
)

# NB2: Var(Y|X) = mu + alpha * mu^2.
alpha_true = 0.60
size = 1 / alpha_true
prob_success = size / (size + mean_count)
sim["tickets"] = rng.negative_binomial(
    n=size, p=prob_success
)

sim_X = sm.add_constant(
    sim[["treatment"]], has_constant="add"
)
sim_offset = np.log(sim["exposure_k"])

fit_poisson = sm.GLM(
    sim["tickets"], sim_X,
    family=sm.families.Poisson(),
    offset=sim_offset,
).fit()

# Discrete NB2 ước lượng alpha thay vì cố định alpha tùy ý.
fit_nb2 = NegativeBinomial(
    sim["tickets"],
    sim_X,
    loglike_method="nb2",
    offset=sim_offset,
).fit(disp=False)

print(
    "Poisson Pearson dispersion:",
    fit_poisson.pearson_chi2 / fit_poisson.df_resid,
)
print("NB2 estimated parameters:", fit_nb2.params)
print(
    "Rate ratio, Poisson:",
    np.exp(fit_poisson.params["treatment"]),
)
print(
    "Rate ratio, NB2:",
    np.exp(fit_nb2.params["treatment"]),
)
~~~

Do mô phỏng ngẫu nhiên, các hệ số ước lượng sẽ **gần** chứ không bắt buộc **bằng đúng** 0,70 và alpha 0,60. Kết quả khớp mức trung bình không chứng minh một mô hình là phù hợp trong mọi bối cảnh.

### 14.1. Kiểm tra count, không chỉ nhìn một hệ số

Khi fit trên dữ liệu thực, nên kiểm tra:

- **Mean/rate dự báo theo decile hoặc phân khúc:** các nhóm có count thấp/cao bị dự báo lệch có hệ thống không?
- **Số 0 quan sát và dự đoán:** tính \(\sum_i P(Y_i=0\mid\hat\mu_i)\), không chỉ dùng \(e^{-\bar y}\) trên toàn bảng.
- **Đuôi phân phối:** ticket cực nhiều có thường xuyên hơn dự đoán không?
- **Phần dư có cấu trúc theo thời gian/địa lý:** nếu còn xu hướng, mô hình thiếu yếu tố quan trọng.
- **Khả năng dự đoán ngoài mẫu:** đánh giá trên kỳ tương lai hoặc nhóm chưa dùng để fit; không chỉ so AIC train.
- **Tính ổn định của IRR:** kết quả có phụ thuộc mạnh vào vài tuần/cụm hay thay đổi cách đo exposure không?

Không chọn “mô hình phức tạp nhất” vì có nhiều tham số hơn. Mô hình tốt phải phục vụ đúng estimand, có khả năng tái lập và cho khuyến nghị phù hợp dữ liệu.

## 15. Phân biệt count regression với các bài toán liên quan

### 15.1. Poisson count vs logistic binary

Nếu một khách có thể mở **0, 1, 2, 3 ticket** trong tuần, số ticket là **count**; Poisson/NB có thể là điểm bắt đầu. Nhưng nếu câu hỏi là **“khách có mở ít nhất một ticket trong tuần không?”**, biến mục tiêu đã thành **0/1**. Khi đó logistic hoặc một mô hình cho xác suất nhị phân có thể phù hợp hơn.

Không dùng IRR của số ticket để nói “xác suất khách mở ticket giảm tương đương” nếu không có giả định/mô hình nối hai đại lượng. Với Poisson đồng nhất, \(P(Y\ge1)=1-e^{-\mu}\), nhưng khi có overdispersion hoặc heterogeneity, xác suất này có thể khác đáng kể ngay ở cùng mean.

### 15.2. Số sự kiện trên lượt thử hữu hạn

Nếu theo dõi **số lần checkout thành công trên 100 lần thử**, mỗi lần thử tối đa một thành công, kết quả thuộc \(\{0,\ldots,100\}\). Một mô hình binomial với mẫu số lượt thử có thể chính xác hơn Poisson. Nếu tỷ lệ thành công thay đổi theo khách, có thể cân nhắc mô hình phù hợp với overdispersion nhị thức, như beta-binomial hoặc hiệu ứng nhóm.

### 15.3. Sự kiện lặp theo thời gian và thời gian đến lần đầu

Nếu mục tiêu là **thời gian cho đến ticket đầu tiên**, có người chưa có ticket tới cuối kỳ và bị censoring; đây là bài toán **survival/time-to-event**. Nếu mục tiêu là **tần suất sự kiện lặp** qua thời gian, có thể cần mô hình recurrent events hoặc Poisson/NB có cấu trúc thời gian/cụm.

### 15.4. Count ở cấp tổng và count ở cấp người không hoán đổi

Một bảng theo tháng–kênh có số ticket trên 20.000 account-days **không cho biết** bao nhiêu người mỗi người phát sinh ticket. Hai mô hình có cùng tổng ticket/rate vẫn có thể phản ánh:

- 200 tài khoản mỗi người mở một ticket; hoặc
- 20 tài khoản mỗi người mở mười ticket.

Nếu câu hỏi liên quan **trải nghiệm từng khách** hoặc nhóm khách rủi ro cao, cần dữ liệu đúng grain hoặc mô hình phân phối ở cấp người. Không thể suy ra hành vi cá thể từ tổng nhóm — đó là rủi ro **ngụy biện sinh thái (ecological fallacy)**.

## 16. Cách trình bày kết quả cho kinh doanh

Một báo cáo count regression tốt không dừng ở tên mô hình hoặc p-value. Nên có:

| Thành phần | Ví dụ từ dữ liệu giả định | Điều cần nói rõ |
| --- | --- | --- |
| **Định nghĩa KPI** | Ticket mới phát sinh | Quy tắc sự kiện và cửa sổ quan sát |
| **Exposure** | Account-days | Nhóm nào có bao nhiêu cơ hội phát sinh sự kiện |
| **Rate cũ** | **20 ticket/1.000 account-days** | Tổng 120 ticket / 6.000 account-days |
| **Rate mới** | **14 ticket/1.000 account-days** | Tổng 112 ticket / 8.000 account-days |
| **Rate difference** | **−6 ticket/1.000 account-days** | Tác động tuyệt đối theo cùng exposure |
| **IRR** | **0,70** | Nhóm mới có tỷ suất bằng 70% nhóm cũ |
| **CI minh họa** | **IRR [0,54; 0,91]** | Theo Poisson độc lập, Wald xấp xỉ |
| **Dự báo cùng exposure** | **40 vs 28** trên 2.000 account-days | Chênh lệch kỳ vọng, không đảm bảo count |
| **Giới hạn** | Chỉ 6 kỳ mỗi nhóm; có thể khác cơ cấu, tương quan thời gian | Chưa có bằng chứng nhân quả hoặc CI robust theo thiết kế |

### 16.1. Một đoạn kết luận đúng phạm vi

> Trong dữ liệu minh họa sáu kỳ, quy trình cũ phát sinh **120 ticket/6.000 account-days** (20 ticket/1.000), còn quy trình mới phát sinh **112 ticket/8.000 account-days** (14 ticket/1.000). Hồi quy Poisson với offset theo account-days cho **IRR = 0,70**, tương đương tỷ suất thấp hơn **30% tương đối**; khoảng Wald 95% theo giả định Poisson độc lập xấp xỉ **[0,54; 0,91]**. Trên cùng 2.000 account-days, count kỳ vọng lần lượt là **40 và 28 ticket**. Đây là khác biệt **có điều kiện theo mô hình minh họa**; cần xác minh độ đầy đủ log, cơ cấu tài khoản, phụ thuộc theo kỳ và thiết kế đánh giá trước khi quy nguyên nhân cho quy trình mới.

Nếu nhà quản lý hỏi “vậy có nên triển khai?”, hãy bổ sung **chi phí xử lý ticket thực sự thay đổi được, chi phí triển khai, mức độ hài lòng khách hàng, SLA, khiếu nại** và bằng chứng về khả năng tổng quát hóa, thay vì chỉ dựa trên IRR.

### 16.2. Báo cáo cho nhiều phân khúc

Nếu cần theo loại khách hoặc khu vực, có thể trình bày **rate chuẩn hóa theo exposure**, **IRR đã điều chỉnh**, **n/exposure của mỗi phân khúc** và CI theo thiết kế. Với phân khúc nhỏ, tránh overfit và tuân thủ quy tắc an toàn công bố. **Không chọn chỉ những phân khúc có IRR ấn tượng** sau khi chạy rất nhiều phép kiểm định mà không ghi rõ tính khám phá và xem xét kiểm soát đa kiểm định.

## 17. Những sai lầm thường gặp

1. **Chỉ so tổng ticket giữa nhóm có exposure khác nhau.** Nhóm có 8.000 account-days không thể so count thô trực tiếp với 6.000 account-days nếu câu hỏi là tỷ suất.
2. **Dùng trung bình số học của rate từng kỳ** khi exposure khác nhau. Cần dùng tổng count / tổng exposure cho tỷ suất gộp.
3. **Gọi IRR=0,70 là giảm 30 điểm phần trăm.** IRR diễn giải **giảm 30% tương đối về rate**, không phải thay đổi của một tỷ lệ 0–100%.
4. **Dùng `log(count)` làm nhãn rồi OLS**, tự thêm 1 cho zero mà không có giải thích. Poisson GLM log link không cần log count quan sát.
5. **Truyền exposure và offset cùng lúc cho một lượng.** Có thể nhân đôi phần log exposure trong mô hình.
6. **Để exposure bằng 0 rồi ép \(\log(e)\)** bằng một hằng số tùy ý. Phải kiểm tra định nghĩa và xử lý dòng không có cơ hội phát sinh.
7. **Coi mọi số 0 là structural zero.** Poisson/NB đã dự báo zero; nhiều zero cũng có thể do exposure hoặc heterogeneity.
8. **Coi variance gộp > mean gộp là chứng minh NB bắt buộc.** Cần chẩn đoán variance **có điều kiện** theo predictor và exposure.
9. **Dùng GLM Negative Binomial với alpha cố định rồi nói đã ước lượng alpha.** Cần xác nhận phương thức fit và tham số thực sự được ước lượng.
10. **Dùng SE Poisson cho nhiều quan sát phụ thuộc theo tài khoản/đội.** CI có thể quá hẹp; thiết kế và số cụm rất quan trọng.
11. **Hiểu count dự báo là số nguyên chắc chắn.** Mean kỳ vọng có thể là số thập phân; kết quả thực tế cần phân phối dự đoán.
12. **Chọn Poisson vì dữ liệu nhị phân 0/1 không “chuẩn”.** Cần kiểm tra đại lượng mục tiêu và số lần thử; logistic/binomial thường phù hợp hơn cho xác suất.
13. **Gọi khác biệt hồi quy là tác động nhân quả.** Hồi quy quan sát có thể chịu confounding, selection, drift và post-treatment exposure.
14. **Xóa ticket lớn hoặc kỳ bất thường không điều tra.** Một biến cố thật cần được phản ánh; phân tích độ nhạy phải minh bạch.

## 18. Bài tập vận dụng

**Bài 1–10** dùng đúng bảng 12 dòng ở mục 3, **bài 11–13** dùng các tình huống riêng được nêu rõ. Tự giải trước khi xem phần tự đối chiếu.

1. Tính tổng account-days và ticket của hai nhóm. Vì sao kết luận từ số ticket thô khác kết luận từ tỷ suất?
2. Tính tỷ suất ticket của C và T **trên 1.000 account-days**, chênh lệch tuyệt đối và IRR.
3. Nếu dùng mô hình Poisson với `offset=log(account_days/1000)`, hệ số intercept và hệ số `new` là log của đại lượng nào? Hãy tính gần đúng.
4. Diễn giải \(\exp(\beta_{\mathrm{new}})=0,70\) bằng một câu rõ thang đo và điều kiện. Nó có phải **odds ratio** không?
5. Dự báo số ticket kỳ vọng của C và T khi mỗi nhóm đều có **2.000 account-days**. Nếu có 50.000 account-days, chênh lệch count kỳ vọng là bao nhiêu?
6. Dùng tổng ticket 120 và 112 để tính SE xấp xỉ của **log IRR**; lấy CI Wald 95% cho IRR. Nêu một lý do khoảng đó có thể quá tự tin trên dữ liệu thực.
7. Vì sao \(\operatorname{Var}(Y\mid X,e)=\mu\) không có nghĩa phương sai của **12 giá trị count thô** phải bằng trung bình count thô?
8. Giải thích sự khác nhau giữa dùng `offset=log(account_days)` và đưa `log(account_days)` như một predictor có hệ số cần ước lượng.
9. Nếu một tuần có **0 ticket và 1.000 account-days**, mô hình Poisson có xử lý được không? Nếu có **10 ticket nhưng account_days=0**, nên làm gì?
10. Hãy nêu ba kiểm tra QA cần làm trước khi phân tích rate ticket theo kỳ.
11. Trong tình huống riêng có counts \([0,0,0,1,1,2,2,3,3,8]\) với cùng exposure, tính mean và phương sai mẫu. Điều đó gợi ý vấn đề gì và chưa chứng minh điều gì?
12. Trong tình huống riêng có counts \([0,0,0,0,0,0,1,1,3,5]\), số zero quan sát là bao nhiêu, Poisson với mean 1 dự báo xác suất zero bao nhiêu? Có đủ để kết luận ZIP không?
13. Nêu điểm khác nhau giữa **Negative Binomial NB2**, **ZIP** và **hurdle** về nguồn gốc phương sai/số zero.
14. Một tài khoản tạo 10 ticket và 10 tài khoản khác mỗi tài khoản 1 ticket. Vì sao tổng ticket bằng nhau ở hai nhóm không có nghĩa tỷ lệ khách từng phát sinh ticket bằng nhau?
15. Viết bốn câu cho quản lý: **rate C/T, IRR, chênh count tại cùng exposure và giới hạn suy luận**; tránh câu khẳng định nguyên nhân.

### Tự đối chiếu

1. C có **6.000 account-days, 120 ticket**, T có **8.000 account-days, 112 ticket**. Tổng ticket giảm **8** (−6,67%) nhưng exposure tăng **33,33%**, nên cần chuẩn hóa để đánh giá tần suất.
2. C **20 ticket/1.000 account-days**, T **14 ticket/1.000**; chênh **−6 ticket/1.000**, IRR \(14/20=\mathbf{0,70}\), tức **−30% tương đối**.
3. Vì exposure đo bằng **nghìn account-days**, \(e^{\beta_0}=20\) nên \(\beta_0=\log20\approx\mathbf{2,996}\); \(\beta_{\mathrm{new}}=\log(14/20)=\log0,7\approx\mathbf{-0,3567}\).
4. Với cùng account-days và các yếu tố khác giữ nguyên, **tỷ suất ticket kỳ vọng** của T bằng **70%** của C (thấp hơn 30% tương đối). Đây là **IRR**, không phải odds ratio hay xác suất khách mở ticket.
5. Trên **2.000 account-days**, C **40**, T **28**, chênh **−12 ticket kỳ vọng**. Trên **50.000 account-days**, C **1.000**, T **700**, chênh **−300 ticket kỳ vọng** nếu tỷ suất vẫn phù hợp.
6. \(SE(\log IRR)\approx\sqrt{1/112+1/120}\approx\mathbf{0,1314}\). Khoảng trên log là \(-0,3567\pm1,96(0,1314)\), cho CI 95% IRR xấp xỉ **[0,54; 0,91]**. Phụ thuộc kỳ hoặc overdispersion có thể làm SE Poisson không phù hợp.
7. Vì các dòng có **exposure và nhóm khác nhau**, nên mean có điều kiện \(\mu_i\) khác nhau. Phương sai gộp bao gồm biến thiên giữa các mức \(\mu_i\), không chỉ phương sai Poisson trong từng điều kiện.
8. Offset ấn định hệ số của log exposure **bằng 1**, biểu diễn count tăng tỷ lệ với exposure. Predictor cho phép hệ số đó **được ước lượng**, là giả định khác.
9. **0 ticket với exposure dương** là quan sát hợp lệ và Poisson xử lý được. **Ticket dương với exposure 0** mâu thuẫn định nghĩa, cần kiểm tra nguồn và kỳ; không thay bằng số nhỏ tùy tiện.
10. Ví dụ: **ticket ID không trùng**, **count cùng kỳ với exposure**, **kỳ đã chốt/không thiếu log**, **account-days đúng quần thể**, **timezone thống nhất** và **quy tắc loại ticket test/hủy**.
11. Mean **2**; tổng bình phương độ lệch **52**, phương sai mẫu \(52/9\approx\mathbf{5,78}\), lớn hơn mean. Gợi ý kiểm tra overdispersion nhưng **không tự chứng minh** NB phù hợp hoặc có hiện tượng tạo count riêng.
12. Có **6/10 = 60%** zero; với mean 1, Poisson dự báo \(P(Y=0)=e^{-1}\approx\mathbf{36,79\%}\). Mười quan sát quá ít để kết luận ZIP; còn phải xem exposure, covariate và phân tán.
13. **NB2** cho \(\operatorname{Var}(Y\mid X)=\mu+\alpha\mu^2\); **ZIP** trộn một nhánh structural zero với nhánh Poisson đếm vẫn có thể bằng 0; **hurdle** tách có/không sự kiện và count dương được cắt tại 0.
14. Nếu tổng ticket đều là 10, nhóm một tài khoản tạo 10 có **1 khách từng phát sinh**, còn nhóm mười tài khoản mỗi người 1 có **10 khách từng phát sinh**. Tổng count không suy ra tỷ lệ người có ít nhất một ticket.
15. Ví dụ: “Trong dữ liệu giả định, C có **20 ticket/1.000 account-days**, T có **14 ticket/1.000**. Poisson với offset theo account-days cho **IRR = 0,70**, tương đương tỷ suất thấp hơn 30% tương đối theo mô hình. Trên **2.000 account-days**, số ticket kỳ vọng là **40** ở C và **28** ở T, chênh **−12**. Do dữ liệu chỉ có sáu kỳ mỗi nhóm và chưa chứng minh tính độc lập hoặc kiểm soát sai lệch cơ cấu, chưa thể quy nguyên nhân cho quy trình mới.”

## Ghi nhớ

**Dữ liệu đếm cần mô hình hóa số sự kiện cùng với cơ hội phát sinh sự kiện.** Poisson GLM với **log link** cho kỳ vọng count dương và **offset log exposure** cho phép so sánh **tỷ suất** giữa những nhóm có quy mô/thời gian quan sát khác nhau; hệ số mũ hóa tạo **IRR**. Nhưng không phải count nào cũng phù hợp Poisson: cần kiểm tra **variance có điều kiện, số 0, phụ thuộc theo người/cụm/thời gian, định nghĩa ticket và exposure**. Khi cần có thể dùng **Negative Binomial, ZIP/hurdle hoặc mô hình theo thiết kế**, nhưng không lựa chọn chỉ bằng tên thuật toán. Một kết luận kinh doanh có căn cứ phải báo rõ **count, exposure, rate, IRR, bất định, số sự kiện kỳ vọng trên cùng quy mô và giới hạn nhân quả**.
