# Giải thích giới hạn suy luận khi không quan sát được yếu tố gây nhiễu quan trọng

Trong **Data Analytics**, dữ liệu có thể cho thấy một nhóm khách hàng dùng tính năng mới **quay lại nhiều hơn 24 điểm phần trăm** so với nhóm không dùng. Tuy nhiên, chênh lệch quan sát được chưa chứng minh rằng **tính năng tạo ra 24 điểm phần trăm cải thiện**. Người vốn chủ động hơn có thể **vừa tự chọn dùng tính năng, vừa có khả năng quay lại cao hơn**. Nếu mức độ chủ động đó không được đo, mô hình hồi quy đẹp, mẫu lớn và khoảng tin cậy hẹp cũng không tự phân biệt được tác động thật với **nhiễu chưa được quan sát (*unmeasured confounding*)**.

Đây là một giới hạn cốt lõi của **suy luận nhân quả**: không thể cùng lúc quan sát một người **có** và **không** nhận can thiệp trong cùng điều kiện. Muốn đi từ quan hệ quan sát sang khẳng định nguyên nhân, ta cần một **thiết kế nhận diện**, các **giả định có căn cứ** và cách đánh giá xem kết luận nhạy với yếu tố chưa đo như thế nào.

Bài thuộc chương **Cơ sở suy luận nhân quả** này hướng dẫn xác định yếu tố gây nhiễu chưa quan sát, chỉ ra vì sao dữ liệu hiện có có thể **không nhận diện được** hiệu ứng, tính **độ lệch do confounding** trong ví dụ giả định, xây dựng **phân tích độ nhạy** và nhận biết khi nào cần thiết kế nghiên cứu tốt hơn. Mã **Python/pandas/NumPy** giúp người học đối chiếu số học và trình bày một khuyến nghị kinh doanh **đúng mức độ bằng chứng**, thay vì biến một hệ số liên hệ thành tuyên bố nhân quả.

> **Phạm vi dữ liệu:** tất cả người dùng, tỷ lệ, số lượng và kịch bản trong bài đều **giả định** để học tập. Một số bảng có cột “mức độ chủ động \(U\)” chỉ tồn tại ở **góc nhìn của người thiết kế ví dụ**; nhà phân tích thực tế **không nhìn thấy \(U\)**. Không được nhầm bảng “biết toàn bộ sự thật” trong bài với một phép điều chỉnh có thể thực hiện trên dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chênh lệch quan sát**, **hiệu ứng nhân quả**, **yếu tố gây nhiễu**, **trung gian**, **collider** và **thiên lệch chọn mẫu**.
2. Viết các đại lượng \(Y(1),Y(0)\), **ATE**, và giải thích vì sao ta không đồng thời quan sát hai kết quả tiềm năng của cùng một người.
3. Dùng đồ thị nhân quả **DAG** để nhận biết đường gây nhiễu \(T\leftarrow U\rightarrow Y\), ngay cả khi \(U\) không có trong dữ liệu.
4. Tính một ví dụ có **chênh lệch quan sát +24 điểm phần trăm nhưng ATE thật bằng 0** do phân bố \(U\) giữa hai nhóm khác nhau.
5. Giải thích bằng hai thế giới nhân quả khác nhau vì sao **cùng bảng \(T,Y\)** có thể tương thích với **ATE bằng 0 hoặc +24 điểm phần trăm**.
6. Thực hiện **sensitivity analysis** bằng giả định mức ảnh hưởng của \(U\) lên kết quả và chênh lệch tỷ lệ \(U\) giữa hai nhóm; biết đâu là giả định, đâu là dữ liệu quan sát.
7. Hiểu giới hạn của **regression adjustment, matching, propensity score, IPW**, kiểm tra cân bằng covariate và các proxy khi còn yếu tố quan trọng chưa đo.
8. Đề xuất thiết kế giảm rủi ro confounding, như **ngẫu nhiên hóa, regression discontinuity, instrumental variables hoặc difference-in-differences**, cùng giả định riêng của từng cách.

## 2. Từ “hai nhóm khác nhau” đến “can thiệp tạo ra khác biệt”

Giả sử doanh nghiệp có chương trình **hướng dẫn sử dụng sản phẩm chủ động**. Kết quả cần phân tích là người dùng có **quay lại trong 30 ngày** hay không.

Ký hiệu:

- \(T=1\): người dùng tham gia hướng dẫn.
- \(T=0\): người dùng không tham gia.
- \(Y=1\): có quay lại trong 30 ngày; \(Y=0\): không quay lại.
- \(Y(1)\): kết quả quay lại nếu **người đó tham gia**.
- \(Y(0)\): kết quả quay lại nếu **chính người đó không tham gia**.

Hiệu ứng nhân quả trên một người, nếu xác định được, là:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

**Average Treatment Effect (ATE)** trên quần thể mục tiêu:

\[
\boxed{\mathrm{ATE}=E[Y(1)-Y(0)]}.
\]

Với kết quả nhị phân, ATE là **chênh lệch xác suất quay lại**, thường trình bày theo **điểm phần trăm**, không phải chênh phần trăm tương đối.

Tuy nhiên, một người chỉ nhận **một** trạng thái can thiệp trong kỳ. Nếu \(T_i=1\), ta quan sát \(Y_i=Y_i(1)\), còn \(Y_i(0)\) là **phản thực tế (*counterfactual*)**; nếu \(T_i=0\), điều ngược lại xảy ra. Đây là **vấn đề cơ bản của suy luận nhân quả**.

### 2.1. Chênh lệch quan sát được là gì?

Từ dữ liệu, ta tính được:

\[
\Delta_{\mathrm{obs}}
=E[Y\mid T=1]-E[Y\mid T=0].
\]

Thay bằng kết quả tiềm năng quan sát:

\[
\Delta_{\mathrm{obs}}
=E[Y(1)\mid T=1]-E[Y(0)\mid T=0].
\]

Trong khi ATE cần:

\[
E[Y(1)]-E[Y(0)].
\]

**Hai biểu thức không nhất thiết bằng nhau**. Khác biệt chính nằm ở việc nhóm tham gia và không tham gia có thể khác **trước khi can thiệp**, kể cả ở các yếu tố người phân tích **không quan sát**.

### 2.2. Một cách phân rã khác: ATT và selection bias

**Average Treatment Effect on the Treated (ATT)**:

\[
\mathrm{ATT}=E[Y(1)-Y(0)\mid T=1].
\]

Cộng trừ \(E[Y(0)\mid T=1]\), ta có đẳng thức:

\[
\boxed{
\Delta_{\mathrm{obs}}
=\mathrm{ATT}
+\underbrace{
E[Y(0)\mid T=1]-E[Y(0)\mid T=0]
}_{\text{khác biệt nền / selection bias}}.
}
\]

Phần thứ hai so **kết quả nếu không can thiệp** ở người được hướng dẫn với người không được hướng dẫn. Nó **không quan sát được trực tiếp**, vì \(Y(0)\) của người đã hướng dẫn là phản thực tế. Khi nhóm tự chọn tham gia khác nhóm còn lại về động lực, kinh nghiệm hoặc nhu cầu, phần selection bias này có thể rất lớn.

**ATT không phải ATE** khi tác động thay đổi theo người. Muốn đưa ra khuyến nghị cho **toàn bộ người dùng đủ điều kiện**, phải chỉ rõ estimand, không mặc nhiên lấy hiệu ứng trên người đã tham gia làm hiệu ứng cho tất cả.

## 3. Yếu tố gây nhiễu chưa quan sát là gì?

Một biến \(U\) có vai trò **gây nhiễu** khi, trong cấu trúc nhân quả đang xét, nó ảnh hưởng đến **cơ hội nhận can thiệp \(T\)** và **kết quả \(Y\)** (hoặc là nguồn của một đường gây nhiễu tương đương), và đường này không được chặn đúng cách bởi các biến điều chỉnh.

Trong ví dụ:

- \(U\): **mức độ chủ động/ý định quay lại của khách hàng trước khi được mời**.
- Người chủ động có thể **tìm đến chương trình hướng dẫn** nhiều hơn.
- Cũng chính họ có thể **quay lại sản phẩm nhiều hơn**, ngay cả nếu chương trình không mang tác dụng.
- Hệ thống chỉ ghi nhận \(T\), \(Y\) và vài thông tin tài khoản, nhưng **không đo đủ \(U\)**.

Đường gây nhiễu:

\[
\boxed{T\ \leftarrow\ U\ \rightarrow\ Y}.
\]

Đường \(T\leftarrow U\rightarrow Y\) là một **backdoor path**. Nếu không chặn được đường này bằng thiết kế hoặc điều chỉnh trên một bộ biến phù hợp, liên hệ quan sát \(T\)–\(Y\) có thể không phản ánh hiệu ứng can thiệp.

### 3.1. Sơ đồ nhân quả giản lược

~~~text
        U: mức chủ động trước can thiệp (KHÔNG QUAN SÁT)
        |                                  |
        v                                  v
    T: tham gia  -------------------->  Y: quay lại 30 ngày
           đường T -> Y là hiệu ứng đang muốn kiểm tra
~~~

Mũi tên từ \(T\) tới \(Y\) trong **mô hình ứng viên** thể hiện mối quan hệ muốn kiểm chứng, **không phải bằng chứng chắc chắn đường này có hiệu ứng khác 0**. Trong một thế giới được dựng ở phần sau, đường nhân quả thực sự có thể **không tạo tác động**, mặc dù \(T\) và \(Y\) liên hệ rõ trong dữ liệu.

**Không nhìn thấy \(U\) trong bảng không có nghĩa \(U\) không tồn tại.** Các biến chưa đo có thể là khả năng tài chính, mức độ cần sản phẩm, kinh nghiệm, độ phức tạp nhu cầu, kênh tiếp cận thực tế hoặc động lực tự chọn. Chúng phải có **lập luận nhân quả gắn với quyết định**; không nên gọi mọi biến bị thiếu là confounder nếu biến đó không nằm trên đường gây nhiễu phù hợp.

## 4. Bộ dữ liệu 1.000 người: liên hệ quan sát là +24 điểm phần trăm

Giả sử thu được bảng sau từ dữ liệu **quan sát**, nơi người dùng **tự quyết định** có tham gia hướng dẫn hay không.

| Nhóm quan sát | Tổng người | Quay lại trong 30 ngày | Không quay lại | Tỷ lệ quay lại |
| --- | ---: | ---: | ---: | ---: |
| **Có hướng dẫn (\(T=1\))** | **500** | **310** | 190 | **62%** |
| **Không hướng dẫn (\(T=0\))** | **500** | **190** | 310 | **38%** |
| **Tổng** | **1.000** | **500** | **500** | **50%** |

Chênh lệch quan sát:

\[
\hat\Delta_{\mathrm{obs}}
=\frac{310}{500}-\frac{190}{500}
=0{,}62-0{,}38
=\boxed{+0{,}24}
=\boxed{+24\text{ điểm phần trăm}}.
\]

Tỷ số tỷ lệ quan sát:

\[
\widehat{RR}_{\mathrm{obs}}
=\frac{0{,}62}{0{,}38}
\approx\boxed{1{,}63}.
\]

**Câu mô tả đúng:** “Trong 1.000 người dùng được quan sát, nhóm tham gia hướng dẫn có tỷ lệ quay lại cao hơn **24 điểm phần trăm** so với nhóm không tham gia.”

**Câu nhân quả chưa có căn cứ:** “Hướng dẫn giúp mỗi khách quay lại nhiều hơn 24 điểm phần trăm.”

Nhóm tự chọn tham gia có thể khác nhóm còn lại **trước khi sử dụng chương trình**, dù cả hai nhóm đều có 500 người.

### 4.1. Vì sao cân bằng số người chưa phải cân bằng confounder?

Số quan sát 500–500 chỉ cho thấy **hai nhóm cùng kích thước**, không cho biết:

- Họ có giống nhau về lịch sử sử dụng, nhu cầu, nguồn truy cập và ý định không.
- Có yếu tố quan trọng nào doanh nghiệp **chưa ghi nhận** không.
- Việc phân bổ có ngẫu nhiên hay do khách hàng/nhân viên chủ động chọn không.
- Có xảy ra sai lệch do mất dữ liệu hoặc chỉ quan sát người trả lời khảo sát không.

Mẫu cân bằng **quy mô** không đồng nghĩa với nhóm cân bằng **về phản thực tế**.

## 5. “Góc nhìn biết toàn bộ”: tác động thật bằng 0 nhưng liên hệ là +24 điểm

Để nhìn thấy cơ chế gây nhiễu, ta dựng một **thế giới giả định A**. Trong thế giới này:

1. Quần thể có **500 người chủ động cao** (\(U=1\)) và **500 người chủ động thấp** (\(U=0\)).
2. Trong nhóm chủ động cao, **80% tham gia hướng dẫn**; trong nhóm chủ động thấp, chỉ **20% tham gia**.
3. Khi **không hướng dẫn**, xác suất quay lại của người chủ động cao là **70%**, của người chủ động thấp là **30%**.
4. **Theo cấu trúc giả định, chương trình không tạo tác động cho bất kỳ người nào:** \(Y_i(1)=Y_i(0)\). Việc khác nhau giữa người dùng bắt nguồn từ \(U\) và biến thiên cá thể, không phải từ \(T\).
5. Trạng thái tham gia không phụ thuộc thêm vào kết quả tiềm năng sau khi giữ cố định \(U\); bảng chỉ chọn các số nguyên minh họa nhất quán với các xác suất trên.

### 5.1. Bảng “oracle” chỉ người thiết kế bài thấy được

| Mức chủ động \(U\) | Có hướng dẫn? \(T\) | Số người | Quay lại | Tỷ lệ quay lại |
| --- | --- | ---: | ---: | ---: |
| **Cao (\(U=1\))** | Có (\(T=1\)) | **400** | **280** | **70%** |
| **Cao (\(U=1\))** | Không (\(T=0\)) | **100** | **70** | **70%** |
| **Thấp (\(U=0\))** | Có (\(T=1\)) | **100** | **30** | **30%** |
| **Thấp (\(U=0\))** | Không (\(T=0\)) | **400** | **120** | **30%** |
| **Tổng** | | **1.000** | **500** | **50%** |

Bảng này **không phải dữ liệu có thể truy cập trong thực tế** nếu \(U\) chưa được đo. Ta dùng nó để **chứng minh sự tồn tại của một cơ chế tạo dữ liệu** có thể dẫn tới bảng quan sát ở phần 4 **mà không có hiệu ứng nhân quả**.

Kiểm tra gộp theo \(T\):

\[
T=1:\ n=400+100=500,\quad
y=280+30=310,\quad
\hat p_1=310/500=\boxed{62\%}.
\]

\[
T=0:\ n=100+400=500,\quad
y=70+120=190,\quad
\hat p_0=190/500=\boxed{38\%}.
\]

Như vậy bảng đã gộp **trùng hoàn toàn** bảng mà người phân tích nhìn thấy: chênh **+24 điểm phần trăm**.

### 5.2. Nếu được điều chỉnh đúng theo \(U\), còn chênh lệch nào?

Trong nhóm chủ động cao:

\[
\Delta_{U=1}
=\frac{280}{400}-\frac{70}{100}
=0{,}70-0{,}70
=\boxed{0}.
\]

Trong nhóm chủ động thấp:

\[
\Delta_{U=0}
=\frac{30}{100}-\frac{120}{400}
=0{,}30-0{,}30
=\boxed{0}.
\]

Nếu biết cấu trúc thế giới A và chuẩn hóa theo phân bố \(U\) trong quần thể, mỗi mức chiếm 50%:

\[
\Delta_{\mathrm{std}}
=0{,}5(0{,}70-0{,}70)
+0{,}5(0{,}30-0{,}30)
=\boxed{0}.
\]

Hơn nữa, chính **giả định cấu trúc \(Y_i(1)=Y_i(0)\)** bảo đảm:

\[
\boxed{\mathrm{ATE}=E[Y(1)-Y(0)]=0}.
\]

**Cẩn trọng:** việc hai tỷ lệ trong từng tầng \(U\) bằng nhau trong **một mẫu** không tự chứng minh mọi hiệu ứng cá thể đều bằng 0. Trong ví dụ này, kết luận ATE bằng 0 dựa trên **cơ chế phản thực tế đã được dựng rõ**, không phải do một phép kiểm định từ dữ liệu quan sát.

### 5.3. Sự thay đổi cơ cấu tạo chênh lệch thế nào?

Người chủ động cao chiếm:

\[
P(U=1\mid T=1)=\frac{400}{500}=\boxed{80\%},
\]

\[
P(U=1\mid T=0)=\frac{100}{500}=\boxed{20\%}.
\]

Tỷ lệ quay lại trong mỗi nhóm \(T\) là một **trung bình có trọng số theo cơ cấu \(U\)**:

\[
P(Y=1\mid T=1)
=0{,}8(0{,}7)+0{,}2(0{,}3)
=\boxed{0{,}62}.
\]

\[
P(Y=1\mid T=0)
=0{,}2(0{,}7)+0{,}8(0{,}3)
=\boxed{0{,}38}.
\]

Sự khác biệt **không đến từ hiệu quả chương trình bên trong tầng**; nó đến từ **cơ cấu người chủ động**: 80% ở nhóm tham gia so với 20% ở nhóm không tham gia.

## 6. Cùng bảng quan sát còn có thể tương thích với hiệu ứng thật +24 điểm

Giả sử **thế giới B**, cũng cho đúng bảng quan sát 500 người tham gia/310 quay lại và 500 người không tham gia/190 quay lại, nhưng:

- \(T\) được **phân bổ ngẫu nhiên** độc lập với kết quả tiềm năng.
- Xác suất \(Y(1)=1\) trong quần thể là **62%**.
- Xác suất \(Y(0)=1\) trong quần thể là **38%**.
- Tính nhất quán, không có giao thoa giữa người dùng và các điều kiện nhận diện cần thiết đều thỏa.

Trong thế giới B:

\[
\mathrm{ATE}
=E[Y(1)]-E[Y(0)]
=0{,}62-0{,}38
=\boxed{+24\text{ điểm phần trăm}}.
\]

**Hai thế giới cho cùng dữ liệu quan sát \(T,Y\):**

| Nội dung | Thế giới A: tự chọn, \(U\) không đo | Thế giới B: phân bổ ngẫu nhiên |
| --- | --- | --- |
| Nhóm \(T=1\) quay lại | **310/500 = 62%** | **310/500 = 62%** |
| Nhóm \(T=0\) quay lại | **190/500 = 38%** | **190/500 = 38%** |
| Chênh lệch quan sát | **+24 điểm %** | **+24 điểm %** |
| Cấu trúc chọn can thiệp | Phụ thuộc \(U\), vốn ảnh hưởng \(Y\) | Độc lập với kết quả tiềm năng |
| ATE thật theo cơ chế đã dựng | **0 điểm %** | **+24 điểm %** |

Điều được chứng minh ở đây là **giới hạn nhận diện (*non-identifiability*)**: **nếu chỉ có phân phối quan sát của \(T,Y\)**, hai cơ chế nhân quả khác nhau vẫn phù hợp, nên không thể suy ra duy nhất ATE từ dữ liệu đó.

Đây **không phải** bằng chứng rằng **mọi** nghiên cứu quan sát đều vô giá trị hoặc hiệu ứng thật nhất thiết bằng 0. Nó là lý do ta phải tìm **thông tin về cơ chế gán can thiệp**, covariate trước can thiệp và thiết kế/quy tắc nhận diện đáng tin.

## 7. Điều kiện để đi từ liên hệ đến tác động nhân quả

Với giả định đơn giản cho một can thiệp nhị phân, ba nhóm điều kiện quen thuộc gồm:

### 7.1. Consistency và định nghĩa can thiệp

Nếu người dùng thực nhận \(T=t\), kết quả quan sát phải tương ứng với kết quả tiềm năng \(Y(t)\) của **chính phiên bản can thiệp đã định**. “Tham gia hướng dẫn” phải có cùng ý nghĩa, thời gian, nội dung và tiêu chí hoàn tất giữa những người được so sánh.

Nếu có nhiều phiên bản hướng dẫn khác nhau hoặc người dùng nhóm không tham gia vẫn được nhân viên hỗ trợ bằng kênh khác, cách định nghĩa \(T\) có thể không rõ. **Giao thoa (*interference*)** giữa người dùng cũng cần xem xét: một người được hướng dẫn có thể giúp người khác, làm kết quả của người thứ hai phụ thuộc vào can thiệp của người thứ nhất.

### 7.2. Exchangeability / không còn gây nhiễu sau điều chỉnh

Nếu có các biến **trước can thiệp** đo được \(X\), điều kiện thường mong muốn là:

\[
\boxed{
(Y(1),Y(0))\perp T\mid X.
}
\]

Ý nghĩa: **sau khi giữ cố định \(X\)**, việc một người tham gia hướng dẫn không còn mang thông tin về kết quả tiềm năng của họ. Đây là **giả định về dữ liệu phản thực tế**, không thể được chứng minh chỉ bằng việc mô hình dự báo \(T\) tốt hoặc các biến quan sát đã cân bằng.

Trong thế giới A, nếu chỉ có \(X\) mà **không có \(U\)**, đường:

\[
T\leftarrow U\rightarrow Y
\]

vẫn mở. Hồi quy `Y ~ T + X`, propensity matching hay IPW trên **chỉ \(X\)** không thể tự loại confounding do \(U\).

### 7.3. Positivity / đủ mức chồng lấn

Với mọi cấu hình \(X\) quan trọng được dùng trong quần thể mục tiêu:

\[
0<P(T=1\mid X=x)<1.
\]

Nếu nhóm khách có đặc điểm nào đó **luôn** được hướng dẫn, không có đối chứng tương đương trong nhóm đó, ATE trên toàn bộ quần thể có thể cần **ngoại suy mô hình mạnh**. Việc đo được \(U\) không giải quyết positivity nếu xác suất tham gia là 0 hoặc 1 trong một tầng.

**Ba điều kiện này phục vụ nhận diện**, và một ước lượng cụ thể còn cần đúng định nghĩa đối tượng, dữ liệu đủ chất lượng, cách tính phương sai phù hợp và các giả định của phương pháp dùng.

## 8. Vì sao nhiều kỹ thuật điều chỉnh vẫn không “thấy” được \(U\)?

| Phương pháp | Có thể giải quyết gì khi đo đủ biến phù hợp? | Không tự giải quyết được gì? |
| --- | --- | --- |
| **Hồi quy đa biến** | Điều chỉnh mối liên hệ với các covariate quan sát trước can thiệp khi mô hình phù hợp. | Không điều chỉnh trực tiếp \(U\) nếu **không đo**; đặc tả sai và nonlinearity vẫn có thể gây lệch. |
| **Propensity score matching** | Ghép người có xác suất tham gia ước lượng tương tự dựa trên \(X\). | Cùng propensity trên \(X\) không chứng minh bằng nhau về ý định ẩn \(U\). |
| **IPW / propensity weighting** | Tạo lại cân bằng theo \(X\) dưới điều kiện positivity và mô hình trọng số phù hợp. | Trọng số từ \(X\) không tự cân bằng \(U\); trọng số cực lớn gây bất ổn. |
| **Doubly robust / AIPW** | Có thể nhất quán nếu một trong hai mô hình nuisance phù hợp **và giả định nhận diện theo \(X\) đúng**. | “Doubly robust” **không** có nghĩa miễn nhiễm với unmeasured confounding. |
| **Machine learning cho propensity/outcome** | Linh hoạt hơn khi mô hình hóa tương tác/phức tạp trong biến đã có. | Thuật toán mạnh không tạo thông tin về confounder bị bỏ sót. |
| **Fixed effects theo người** | Có thể loại yếu tố **bất biến theo thời gian** trong thiết kế và giả định thích hợp. | Không tự loại **confounder thay đổi theo thời gian**, xu hướng khác nhau hay phản hồi ngược. |

### 8.1. Kiểm tra cân bằng trên \(X\) vẫn hữu ích, nhưng có giới hạn

Sau matching hoặc weighting, cần xem:

- Chênh lệch chuẩn hóa của các biến **đã đo**.
- Mức chồng lấn propensity, số quan sát bị loại và trọng số cực lớn.
- Tính ổn định trước thay đổi đặc tả và các nhóm.

Nếu các biến **đã đo** cân bằng rất tốt, chỉ có thể nói **cân bằng quan sát đạt được trên bộ \(X\)**. Không kết luận “đã loại bỏ mọi thiên lệch lựa chọn”.

### 8.2. Proxy cho \(U\) giúp tới đâu?

Có thể thu thập các proxy **trước can thiệp** như tần suất đăng nhập lịch sử, mức chủ động tìm kiếm tài liệu, số ngày hoạt động trước kỳ hoặc mục tiêu sử dụng tự khai. Chúng giúp giảm confounding **nếu phản ánh đúng nguồn nhiễu**, nhưng:

- Proxy có **measurement error** có thể để lại **residual confounding**.
- Một proxy có thể liên hệ với \(T\) và \(Y\) qua **cấu trúc khác** cần DAG riêng.
- Biến chỉ đo **sau can thiệp** có thể là **mediator** hoặc **collider**, không phải covariate trước can thiệp.
- Không có bảo đảm rằng thêm **càng nhiều biến càng tốt**.

Nếu muốn dùng phương pháp **negative controls, proxy-based identification hoặc latent-variable model**, phải nêu rõ các điều kiện đặc biệt của phương pháp và kiểm tra tính phù hợp. Chúng không thể mặc định tái tạo \(U\) từ không khí.

## 9. Phân tích độ nhạy: \(U\) phải mạnh đến đâu mới giải thích được chênh lệch?

Khi \(U\) không quan sát, một cách trung thực là **không gán cho nó một giá trị ước lượng giả**, mà đặt **nhiều kịch bản giả định** để đo kết luận thay đổi thế nào.

Xét mô hình minh họa với \(U\in\{0,1\}\), hiệu ứng của \(U\) lên xác suất quay lại là **cộng thêm cố định**, không tương tác với \(T\):

\[
E[Y(t)\mid U=u]=a+\tau t+\gamma u.
\]

Trong đó:

- \(\tau\): hiệu ứng can thiệp **trên thang chênh xác suất** theo mô hình cộng.
- \(\gamma\): chênh xác suất quay lại giữa \(U=1\) và \(U=0\), giữ \(T\) cố định.
- \(q_1=P(U=1\mid T=1)\), \(q_0=P(U=1\mid T=0)\).
- \(\delta=q_1-q_0\): chênh **tỷ lệ người có \(U=1\)** giữa hai nhóm.

Giả sử không còn đường gây nhiễu nào khác và mô hình cộng phù hợp, ta có:

\[
E[Y\mid T=1]=a+\tau+\gamma q_1,
\]

\[
E[Y\mid T=0]=a+\gamma q_0.
\]

Lấy chênh:

\[
\boxed{
\Delta_{\mathrm{obs}}=\tau+\gamma(q_1-q_0)
=\tau+\gamma\delta.
}
\]

Do đó:

\[
\boxed{
\tau=\Delta_{\mathrm{obs}}-\gamma\delta.
}
\]

**Đây là đẳng thức trong mô hình nhạy cảm được giả định**, **không phải công thức nhận diện \(\tau\) từ dữ liệu khi \(U\) chưa được đo**. Nó đặc biệt dễ hiểu với hiệu ứng cộng đồng nhất; nếu có tương tác \(T\times U\), các nhóm khác nền hoặc nhiều confounder tương quan, cần mô hình nhạy cảm khác.

### 9.1. Kiểm tra cơ chế của thế giới A

Trong thế giới A:

\[
\gamma=0{,}70-0{,}30=0{,}40,
\]

\[
\delta=0{,}80-0{,}20=0{,}60.
\]

Độ lệch do confounding:

\[
\boxed{
\mathrm{Bias}=\gamma\delta=0{,}40(0{,}60)
=0{,}24.
}
\]

Tác động còn lại:

\[
\tau=0{,}24-0{,}24=\boxed{0}.
\]

**Toàn bộ chênh lệch quan sát +24 điểm phần trăm có thể được giải thích bởi chênh cơ cấu của \(U\)** trong thế giới đã dựng. Với dữ liệu thật, nhà phân tích **không biết \(\gamma\) hay \(\delta\)** nếu chưa có dữ liệu hoặc giả định ngoài.

### 9.2. Bảng kịch bản độ nhạy

Giữ \(\Delta_{\mathrm{obs}}=+24\) điểm phần trăm, thay các tham số **giả định**:

| Kịch bản | \(\gamma\): ảnh hưởng \(U\) tới quay lại | \(\delta\): chênh tỷ lệ \(U=1\) | Bias \(\gamma\delta\) | \(\tau\) sau hiệu chỉnh giả định |
| --- | ---: | ---: | ---: | ---: |
| **A — nhiễu vừa** | 0,20 | 0,30 | **+6 điểm %** | **+18 điểm %** |
| **B — nhiễu mạnh hơn** | 0,30 | 0,50 | **+15 điểm %** | **+9 điểm %** |
| **C — đủ giải thích hết** | 0,40 | 0,60 | **+24 điểm %** | **0 điểm %** |
| **D — đảo dấu hiệu ứng** | 0,50 | 0,60 | **+30 điểm %** | **−6 điểm %** |

Giá trị bảng là **kết quả của phép giả định**, không phải bốn ước lượng thực nghiệm. Một vài tổ hợp \(\gamma,\delta,\tau\) có thể không khả thi cho **mọi xác suất thành phần** nếu còn giữ thêm các ràng buộc khác; phải kiểm tra tính nhất quán với các tỷ lệ quan sát và miền \([0,1]\) trước khi dùng để báo cáo định lượng nghiêm túc.

### 9.3. “Tipping point”: điều kiện nào làm kết luận đảo?

Muốn chênh lệch quan sát **không còn tác động dương**, theo mô hình cộng cần:

\[
\gamma\delta\ge0{,}24.
\]

Ví dụ nếu \(\gamma=0{,}40\), cần \(\delta\ge0{,}60\) để làm \(\tau\le0\). Nếu \(\delta=0{,}30\), cần \(\gamma\ge0{,}80\), một hiệu ứng rất mạnh trên thang xác suất có thể không hợp lý trong một số bối cảnh.

Phân tích này giúp đặt câu hỏi **“giả định gây nhiễu mạnh như vậy có hợp lý theo hiểu biết nghiệp vụ, dữ liệu ngoài và chuyên gia không?”**. Nó **không chứng minh** câu trả lời, và không loại confounding chỉ vì người phân tích cảm thấy các ngưỡng đó “khó xảy ra”.

## 10. E-value: một thước đo nhạy cảm trên thang risk ratio

Một công cụ khác cho **mối liên hệ dạng risk ratio lớn hơn 1** là **E-value**, nhằm mô tả mức mạnh tối thiểu của một confounder chưa đo với **cả việc nhận can thiệp và kết quả**, trên thang tỷ số rủi ro theo định nghĩa của phương pháp, để có thể giải thích hết liên hệ quan sát trong các giả định thích hợp.

Với ước lượng \(RR_{\mathrm{obs}}>1\), công thức thông dụng:

\[
\boxed{
E\text{-value}
=RR_{\mathrm{obs}}
+\sqrt{RR_{\mathrm{obs}}(RR_{\mathrm{obs}}-1)}.
}
\]

Trong bảng minh họa:

\[
RR_{\mathrm{obs}}=\frac{0{,}62}{0{,}38}
\approx1{,}6316,
\]

\[
E\text{-value}
\approx1{,}6316
+\sqrt{1{,}6316(1{,}6316-1)}
\approx\boxed{2{,}65}.
\]

**Diễn giải đúng:** theo khung giả định của E-value, cần một confounder chưa đo có liên hệ đủ mạnh với **cả can thiệp và kết quả** — cỡ risk ratio ít nhất khoảng **2,65 mỗi phía nếu hai phía mạnh ngang nhau** — để giải thích hoàn toàn RR quan sát, sau khi xét các covariate đã điều chỉnh. Một liên hệ có thể nhỏ hơn nếu phía kia mạnh hơn; E-value **không** nói “confounder thật có RR bằng 2,65”.

**Giới hạn bắt buộc:**

- E-value trên đây chỉ áp dụng **cho ước lượng điểm RR đang xét**, **không phải** cho khoảng tin cậy hoặc odds ratio chưa chuyển đổi phù hợp.
- Không tự xử lý **selection bias, sai đo lường, phụ thuộc dữ liệu, mô hình sai hoặc thiếu positivity**.
- Con số lớn/nhỏ **không chứng minh** đã loại trừ unmeasured confounding; phải đánh giá plausibility của biến chưa đo.
- E-value cho một **cận CI** cần tính riêng theo quy tắc của phương pháp; không lấy E-value điểm rồi gắn nhãn mức tin cậy 95%.

Trong thế giới A, gây nhiễu thực sự tồn tại và có thể giải thích hết RR quan sát. **E-value không mâu thuẫn với ví dụ đó**: nó chỉ tóm tắt **cỡ liên hệ gây nhiễu cần thiết**, không xác nhận biến ẩn có hay không.

## 11. Nếu không đặt giả định nào về confounder: ATE được chặn rộng thế nào?

Đây là một cách khác để thấy bản chất **không nhận diện**. Giả sử \(T\) và \(Y\) nhị phân, quần thể mục tiêu được quan sát đại diện đủ và **consistency** giữ đúng, nhưng **không** giả định exchangeability hay một mô hình về \(U\).

Từ bảng quan sát:

\[
P(T=1,Y=1)=310/1000=\boxed{0{,}31},
\]

\[
P(T=0,Y=1)=190/1000=\boxed{0{,}19},
\]

\[
P(T=1)=P(T=0)=\boxed{0{,}50}.
\]

Ta biết \(Y(1)\) của **người đã điều trị**, nhưng không biết \(Y(1)\) của 50% người không tham gia. Vì \(Y(1)\in\{0,1\}\):

\[
0{,}31\le E[Y(1)]\le0{,}31+0{,}50=0{,}81.
\]

Tương tự:

\[
0{,}19\le E[Y(0)]\le0{,}19+0{,}50=0{,}69.
\]

Suy ra các **giới hạn không giả định thêm (Manski-style worst-case bounds)**:

\[
\boxed{
-0{,}38
\le\mathrm{ATE}
\le+0{,}62.
}
\]

Hay từ **−38 đến +62 điểm phần trăm**. Đây là khoảng **giới hạn logic của estimand với thông tin quan sát và giả định consistency**, **không phải CI 95%** và **không phải khoảng xác suất hậu nghiệm**.

Nó bao gồm cả:

- Thế giới A có **ATE = 0**.
- Thế giới B có **ATE = +24 điểm phần trăm**.
- Cả những mức **tác động âm** hoặc **dương lớn** khác phù hợp với những phản thực tế chưa quan sát.

**Ý nghĩa:** nếu không chấp nhận thêm giả định nhận diện, dữ liệu quan sát đơn thuần có thể chỉ xác định **một tập rất rộng** cho ATE. Thu thập thêm nhiều người theo **đúng cùng cơ chế tự chọn có confounding** có thể làm ước lượng liên hệ chính xác hơn, nhưng **không nhất thiết thu hẹp được giới hạn nhận diện về một điểm**.

## 12. Khoảng tin cậy rất hẹp vẫn có thể xoay quanh một liên hệ sai về nhân quả

Giả sử hai tỷ lệ **62%** và **38%** được ước lượng từ hai nhóm độc lập, mỗi nhóm \(n=500\), với cơ chế lấy mẫu cho phép tính sai số chuẩn kiểu nhị thức cho **liên hệ quan sát**.

Sai số chuẩn của chênh lệch hai tỷ lệ:

\[
\widehat{SE}(\hat\Delta_{\mathrm{obs}})
=\sqrt{
\frac{0{,}62(1-0{,}62)}{500}
+
\frac{0{,}38(1-0{,}38)}{500}
}
\]

\[
=\sqrt{0{,}0009424}
\approx\boxed{0{,}0307}.
\]

Khoảng Wald xấp xỉ 95% cho **chênh lệch quan sát**:

\[
0{,}24\pm1{,}96(0{,}0307)
\approx\boxed{[0{,}18;\ 0{,}30]}.
\]

Tức **khoảng +18 đến +30 điểm phần trăm** dưới mô hình lấy mẫu minh họa. Khoảng này **không chứa 0**, nhưng **ATE thật trong thế giới A vẫn bằng 0**.

Không có mâu thuẫn vì hai phát biểu khác nhau:

1. **Bất định thống kê của liên hệ quan sát:** nếu lấy lại mẫu theo cơ chế phù hợp, \(\hat\Delta_{\mathrm{obs}}\) dao động bao nhiêu?
2. **Bất định nhận diện của tác động nhân quả:** liệu \(\Delta_{\mathrm{obs}}\) có bằng ATE, hay còn bị \(\gamma\delta\) do \(U\) gây ra?

**Tăng n có thể làm SE nhỏ**, nhưng không tự xóa \(\gamma\delta\). Trong thế giới A, với mẫu rất lớn, chênh quan sát sẽ hội tụ về **+24 điểm phần trăm**, còn ATE vẫn bằng **0** theo mô hình.

### 12.1. Một phân biệt cần ghi vào báo cáo

| Loại bất định | Nguồn chính | Biện pháp thường hữu ích |
| --- | --- | --- |
| **Sampling uncertainty** | Chọn một mẫu hữu hạn từ cơ chế quan sát | Tăng số đơn vị độc lập, SE/CI theo thiết kế. |
| **Unmeasured-confounding bias** | Nhóm khác nhau do yếu tố ảnh hưởng cả can thiệp và kết quả chưa đo | Thiết kế tốt hơn, đo confounder, sensitivity analysis, nguồn nhận diện bổ sung. |
| **Measurement error** | Định nghĩa \(T,Y,X\) sai, log thiếu, event trùng | QA, nguồn đo độc lập, mô hình sai số đo. |
| **Selection bias** | Chỉ một phần quần thể được quan sát hoặc phản hồi | Thiết kế lấy mẫu, kiểm tra cơ chế tham gia, sensitivity. |
| **Model uncertainty** | Đặc tả mô hình, biến, dạng hàm và giả định thay đổi | Kiểm tra độ nhạy mô hình, validation và lập luận nhân quả. |

Một CI tính đúng công thức có thể **bỏ qua gần như toàn bộ rủi ro về nhận diện**. Vì vậy không dùng “CI không chứa 0” làm đồng nghĩa với “đã chứng minh can thiệp hiệu quả”.

## 13. Phương án thiết kế tốt hơn khi nghi ngờ \(U\) quan trọng

Không phải lúc nào cũng đo trực tiếp \(U\). Những chiến lược sau **có thể** tạo thêm cơ sở nhận diện, nhưng **mỗi chiến lược có điều kiện riêng**.

### 13.1. Randomized Controlled Trial (RCT) hoặc encouragement design

Nếu có thể **ngẫu nhiên hóa việc được mời/được cấp quyền hướng dẫn**, việc gán ngẫu nhiên giúp phân bổ cả yếu tố **đã đo và chưa đo** gần cân bằng **theo kỳ vọng**, chặn đường confounding do tự chọn tại thời điểm phân bổ.

- Xác định **đơn vị ngẫu nhiên hóa** (người dùng, đội hay cửa hàng) và cửa sổ theo dõi.
- Kiểm tra **sample ratio mismatch**, mất theo dõi, contamination, spillover và guardrail.
- Nếu người được mời **không nhất thiết tham gia**, hiệu ứng theo phân bổ là **ITT (*intention-to-treat*)**; không tự đổi thành hiệu ứng của việc thực sự tham gia.
- **Encouragement design** có thể dùng lời mời ngẫu nhiên làm công cụ trong những điều kiện phù hợp, nhưng cần xét cơ chế tuân thủ và giả định của IV nếu muốn suy hiệu ứng của việc tham gia.

Ngẫu nhiên hóa **không bảo đảm hai nhóm quan sát bằng nhau trên mọi biến trong một mẫu hữu hạn**; nó tạo cơ sở nhận diện **theo thiết kế**, không tự sửa lỗi đo, mất dữ liệu khác nhau hoặc giao thoa.

### 13.2. Instrumental Variables (IV)

Nếu có một biến \(Z\) ảnh hưởng đến **cơ hội tham gia \(T\)** nhưng không có đường tác động không được phép tới \(Y\), IV có thể giúp nhận diện một loại hiệu ứng ngay cả khi \(U\) không đo.

Các yêu cầu thường gồm:

- **Relevance:** \(Z\) có ảnh hưởng thật đến \(T\).
- **Independence/exogeneity:** \(Z\) độc lập với các nguyên nhân chưa đo của kết quả theo thiết kế phù hợp.
- **Exclusion restriction:** \(Z\) chỉ ảnh hưởng \(Y\) thông qua \(T\), không có đường tác động trực tiếp hoặc gián tiếp khác bị bỏ qua.
- **Monotonicity** và những điều kiện bổ sung nếu diễn giải hiệu ứng **LATE** cho nhóm *compliers*.

Ví dụ, **lời mời ngẫu nhiên** có thể là IV nếu lời mời thực sự thay đổi tham gia và không tự tác động việc quay lại qua đường khác. Nhưng nếu lời mời làm khách thấy được quan tâm nên quay lại ngay cả khi không tham gia, **exclusion có thể sai**. Không coi mọi biến tương quan với tham gia đều là công cụ hợp lệ.

**LATE khác ATE**: một IV thường chỉ nhận diện hiệu ứng cho nhóm **thay đổi hành vi tham gia do công cụ**, không nhất thiết cho toàn bộ người dùng.

### 13.3. Regression Discontinuity (RD)

Nếu chương trình hướng dẫn được cấp theo **ngưỡng điểm đã định trước** (ví dụ ưu tiên người có điểm đủ điều kiện trên một mốc), có thể so những người **ngay hai phía ngưỡng** trong một thiết kế RD phù hợp.

Giả định quan trọng gồm:

- Không thao túng hoặc sắp xếp chính xác quanh ngưỡng một cách gây lệch.
- Các kết quả tiềm năng/covariate nền biến thiên đủ **liên tục quanh ngưỡng** nếu không có can thiệp.
- Không có chính sách khác thay đổi đúng tại cùng mốc, hoặc phải xử lý rõ.
- Estimand thông thường là **tác động cục bộ gần ngưỡng**, không mặc định ATE cho mọi người.

RD không cần đo mọi \(U\) nếu thiết kế thỏa các giả định, nhưng không bảo vệ được trước **ngưỡng bị thao túng** hoặc chính sách đồng thời khác.

### 13.4. Difference-in-Differences (DiD)

Nếu chương trình áp dụng theo vùng/đội tại các thời điểm khác nhau, có thể cân nhắc **DiD** khi có dữ liệu trước–sau cho nhóm can thiệp và nhóm so sánh.

Điều kiện cốt lõi là **parallel trends của kết quả tiềm năng không điều trị** giữa các nhóm trong kỳ cần so, thường có điều kiện theo covariate/thiết kế. Ngoài ra phải xét anticipation, spillover, thành phần nhóm, thay đổi đo lường và thời điểm rollout.

- **Pre-trends tương tự** là bằng chứng hỗ trợ nhưng **không chứng minh** parallel trends của phản thực tế sau can thiệp.
- Nếu \(U\) tạo **xu hướng khác nhau theo thời gian** giữa hai nhóm, DiD vẫn có thể lệch.
- Với rollout nhiều thời điểm và hiệu ứng dị biệt, phương pháp two-way fixed effects ngây thơ có thể có vấn đề; cần estimand và phương pháp phù hợp thiết kế.

### 13.5. Negative controls và kiểm tra dựa trên cơ chế

Một **negative-control outcome** là kết quả mà can thiệp **không nên gây ảnh hưởng**, nhưng có thể cùng chịu nhiễu; một **negative-control exposure** là yếu tố không có đường tác động nhân quả hợp lý đến kết quả mục tiêu nhưng chia sẻ cơ chế nhiễu. Chúng có thể giúp **phát hiện một số sai lệch còn lại**, hoặc làm đầu vào cho phương pháp nhận diện chuyên biệt dưới các giả định mạnh.

Không tìm thấy tín hiệu ở negative control **không chứng minh** mọi confounding đã biến mất. Việc chọn negative control phải dựa trên **lập luận cơ chế**, không chọn tùy tiện một biến không có ý nghĩa thống kê.

## 14. Những sai lầm đặc biệt nguy hiểm khi chọn biến điều chỉnh

### 14.1. Mediator không phải confounder trước can thiệp

Giả sử hướng dẫn làm tăng số lần sử dụng trong tuần đầu, rồi việc sử dụng nhiều hơn làm tăng xác suất quay lại:

\[
T\rightarrow M\rightarrow Y.
\]

Nếu mục tiêu là **tổng tác động** của hướng dẫn, điều chỉnh \(M\) có thể chặn một phần đường tác động thật. Nếu \(M\) còn chịu ảnh hưởng của biến ẩn liên quan đến \(Y\), điều chỉnh sai còn có thể tạo thêm thiên lệch. Muốn tách **direct/indirect effects** cần định nghĩa estimand và giả định riêng, không chỉ thêm `M` vào hồi quy.

### 14.2. Collider và thiên lệch do chọn mẫu

Ví dụ:

\[
T\rightarrow S\leftarrow Y,
\]

với \(S\) là biến quyết định một người **được quan sát trong tập phân tích**, chẳng hạn chỉ lưu người trả lời khảo sát; cả việc được hướng dẫn và kết quả sử dụng đều có thể ảnh hưởng đến phản hồi.

Nếu phân tích **chỉ những người có \(S=1\)**, ta có thể tạo liên hệ giữa \(T\) và \(Y\) qua việc điều kiện hóa trên một **collider** ngay cả khi ban đầu không có đường nhiễu tương ứng. Đó là **selection/collider bias**, không nhất thiết cùng loại với \(U\) trước can thiệp.

Không gọi một biến là confounder chỉ vì nó dự đoán tốt \(T\) hoặc \(Y\). Vai trò của biến phụ thuộc **thời điểm và cấu trúc nhân quả**.

### 14.3. Reverse causality và thời điểm đo

Nếu chương trình hướng dẫn được kích hoạt **sau khi khách quay lại**, dùng `T` để giải thích `Y` quay lại trước đó sẽ gây **đảo chiều thời gian**. Với dữ liệu hành vi, cần khóa rõ:

- **Tại thời điểm nào** người dùng đủ điều kiện?
- Khi nào ghi **\(T\)**?
- Khi nào bắt đầu theo dõi **\(Y\)**?
- \(X\) được đo **trước hay sau** can thiệp?
- Có **immortal time** hoặc chọn chỉ người sống sót/hoạt động đến mốc nhận can thiệp không?

Một bảng dữ liệu hoàn chỉnh về mặt kỹ thuật vẫn có thể cho kết quả nhân quả sai nếu thứ tự thời gian bị đảo.

## 15. Thực hành Python/pandas: cùng số liệu, hai cách hiểu nhân quả

Các đoạn mã sau dùng **số lượng tổng hợp giả định** từ phần 4–5; không chứa người dùng thật, không kết nối hệ thống ngoài. Có thể chạy lần lượt trong cùng phiên Python nếu cần.

### 15.1. Khôi phục bảng quan sát từ thế giới A

~~~python
import numpy as np
import pandas as pd

# Bảng "oracle" chỉ có trong THÍ NGHIỆM GIẢ ĐỊNH:
# U là confounder KHÔNG ĐO ĐƯỢC trong dữ liệu thật.
oracle = pd.DataFrame([
    # U,   T,   số người, số quay lại
    ("high", 1, 400, 280),
    ("high", 0, 100,  70),
    ("low",  1, 100,  30),
    ("low",  0, 400, 120),
], columns=["U_hidden", "treatment", "n", "retained"])

assert oracle["n"].sum() == 1000
assert oracle["retained"].sum() == 500
assert (oracle["n"] >= oracle["retained"]).all()
assert not oracle.duplicated(["U_hidden", "treatment"]).any()

# Đây mới là bảng nhà phân tích có thể quan sát: T và Y.
observed = (
    oracle.groupby("treatment", as_index=True)
          [["n", "retained"]].sum()
          .sort_index()
)
observed["rate"] = observed["retained"] / observed["n"]

p0 = float(observed.loc[0, "rate"])
p1 = float(observed.loc[1, "rate"])
obs_rd = p1 - p0
obs_rr = p1 / p0

assert observed.loc[0, "n"] == 500
assert observed.loc[1, "n"] == 500
assert observed.loc[0, "retained"] == 190
assert observed.loc[1, "retained"] == 310
assert np.isclose(p0, 0.38)
assert np.isclose(p1, 0.62)
assert np.isclose(obs_rd, 0.24)
assert np.isclose(obs_rr, 0.62 / 0.38)

print(observed)
print("Observed difference (percentage points):", 100 * obs_rd)
print("Observed risk ratio:", round(obs_rr, 3))
~~~

Ở đây các tỷ lệ từ bảng tổng hợp **không phải dữ liệu counterfactual**. Code tính **liên hệ quan sát** đúng số học; muốn gắn nhãn “ATE” cần các giả định nhận diện bổ sung.

### 15.2. Chỉ để minh họa: chuẩn hóa khi **giả sử nhìn thấy \(U\)**

~~~python
# CHỈ TRONG THẾ GIỚI GIẢ ĐỊNH: có quyền xem cột oracle.U_hidden.
within_u = oracle.copy()
within_u["rate"] = within_u["retained"] / within_u["n"]
within_u = within_u.pivot(
    index="U_hidden", columns="treatment", values="rate"
)

assert np.isclose(within_u.loc["high", 0], 0.70)
assert np.isclose(within_u.loc["high", 1], 0.70)
assert np.isclose(within_u.loc["low", 0], 0.30)
assert np.isclose(within_u.loc["low", 1], 0.30)

population_weights = (
    oracle.groupby("U_hidden")["n"].sum() / oracle["n"].sum()
)
assert np.isclose(population_weights.loc["high"], 0.5)
assert np.isclose(population_weights.loc["low"], 0.5)

standardized_rates = {
    t: float((within_u[t] * population_weights).sum())
    for t in [0, 1]
}
standardized_rd = standardized_rates[1] - standardized_rates[0]

assert np.isclose(standardized_rates[0], 0.50)
assert np.isclose(standardized_rates[1], 0.50)
assert np.isclose(standardized_rd, 0)
print("Standardized RD in oracle world:", standardized_rd)
~~~

**Không thực hiện đoạn điều chỉnh này trên dữ liệu thật khi `U_hidden` không tồn tại.** Nếu nhà phân tích tạo một cột `U=0` cho tất cả người dùng hoặc dự đoán \(U\) từ thông tin sau can thiệp, đó **không phải** là cách xử lý hợp lệ mặc định.

### 15.3. Độ nhạy bias theo giả định \(\gamma,\delta\)

~~~python
# Mọi dòng là KỊCH BẢN GIẢ ĐỊNH, không phải ước lượng từ dữ liệu.
scenarios = pd.DataFrame([
    ("A", 0.20, 0.30),
    ("B", 0.30, 0.50),
    ("C", 0.40, 0.60),
    ("D", 0.50, 0.60),
], columns=["scenario", "gamma", "delta"])

scenarios["assumed_bias"] = (
    scenarios["gamma"] * scenarios["delta"]
)
scenarios["tau_under_model"] = (
    obs_rd - scenarios["assumed_bias"]
)

np.testing.assert_allclose(
    scenarios["assumed_bias"].to_numpy(),
    [0.06, 0.15, 0.24, 0.30]
)
np.testing.assert_allclose(
    scenarios["tau_under_model"].to_numpy(),
    [0.18, 0.09, 0.00, -0.06]
)
print(scenarios)

# Kiểm tra đại số đúng với thế giới oracle ở phần 5.
gamma_oracle = 0.70 - 0.30
delta_oracle = 400 / 500 - 100 / 500
assert np.isclose(gamma_oracle * delta_oracle, obs_rd)
~~~

Nếu dùng bảng kịch bản cho dữ liệu thật, cần nêu **nguồn biện minh cho mỗi \(\gamma,\delta\)** (nghiên cứu cũ, khảo sát bổ sung, chuyên gia, proxy đáng tin), kiểm tra xem kịch bản có **khả thi với xác suất quan sát và ràng buộc mô hình** không. Không được gọi `tau_under_model` là “ATE đã xác định từ dữ liệu” khi cả hai tham số gây nhiễu đều chưa biết.

### 15.4. Tính CI của liên hệ, E-value và giới hạn ATE logic

~~~python
from math import sqrt

n1 = int(observed.loc[1, "n"])
n0 = int(observed.loc[0, "n"])
se_obs_rd = sqrt(
    p1 * (1 - p1) / n1
    + p0 * (1 - p0) / n0
)
ci_obs_rd = (
    obs_rd - 1.96 * se_obs_rd,
    obs_rd + 1.96 * se_obs_rd
)

assert np.isclose(se_obs_rd, sqrt(0.0009424))
np.testing.assert_allclose(ci_obs_rd, [0.18, 0.30], atol=0.001)

# E-value của RR điểm, với RR > 1.
assert obs_rr > 1
e_value = obs_rr + sqrt(obs_rr * (obs_rr - 1))
assert np.isclose(e_value, 2.65, atol=0.01)

# Worst-case ATE bounds cho binary Y, chỉ dùng consistency.
N = int(observed["n"].sum())
p_t1_y1 = observed.loc[1, "retained"] / N
p_t0_y1 = observed.loc[0, "retained"] / N
p_t1 = observed.loc[1, "n"] / N
p_t0 = observed.loc[0, "n"] / N

lower_e_y1 = p_t1_y1
upper_e_y1 = p_t1_y1 + p_t0
lower_e_y0 = p_t0_y1
upper_e_y0 = p_t0_y1 + p_t1

ate_lower = lower_e_y1 - upper_e_y0
ate_upper = upper_e_y1 - lower_e_y0

assert np.isclose(ate_lower, -0.38)
assert np.isclose(ate_upper, 0.62)

print("95% CI of OBSERVED association:", ci_obs_rd)
print("Point-estimate E-value:", round(e_value, 2))
print("ATE logical bounds (not CI):", ate_lower, ate_upper)
~~~

**Ba kết quả ở khối mã này có tên và ý nghĩa khác nhau:** CI của **liên hệ quan sát**, E-value **độ nhạy trên thang RR**, và giới hạn **không nhận diện** của ATE. Không vẽ chúng như ba khoảng tin cậy của cùng một estimand. Đặc biệt, `[-0.38, 0.62]` không phải CI 95%.

## 16. Checklist khi báo cáo một kết quả có nguy cơ unmeasured confounding

| Câu kiểm tra | Bằng chứng cần có | Nếu chưa có |
| --- | --- | --- |
| **Estimand** | ATE, ATT, tác động của lời mời hay tác động của việc thực sự tham gia? | Ghi rõ chỉ đang báo **liên hệ quan sát**. |
| **Thời gian** | \(X\) đo trước \(T\), \(Y\) sau \(T\), cửa sổ theo dõi cố định. | Xem nguy cơ reverse causality và immortal time. |
| **Cơ chế tham gia** | Ai quyết định nhận can thiệp, vì sao? | Liệt kê biến có thể ảnh hưởng cả \(T,Y\). |
| **DAG** | Các đường backdoor, mediator, collider và selection được thảo luận. | Không thêm biến vào mô hình chỉ vì tương quan cao. |
| **Biến đo được \(X\)** | Mức đầy đủ, sai số đo, overlap và cân bằng sau điều chỉnh. | Không tuyên bố đã loại bỏ mọi confounding. |
| **Biến chưa đo \(U\)** | Yếu tố quan trọng nào còn thiếu, có proxy/nguồn ngoài không? | Phân tích độ nhạy hoặc thừa nhận chưa nhận diện. |
| **Đơn vị phân tích** | Một người–một quan sát hay nhiều phiên/đơn? | Điều chỉnh phụ thuộc cụm và kiểm tra đếm trùng. |
| **Thiết kế nhận diện** | RCT/IV/RD/DiD hoặc giả định exchangeability có căn cứ. | Không dùng từ “gây ra” chỉ từ hồi quy. |
| **Độ chính xác** | CI/SE theo thiết kế, số đơn vị và mức mất dữ liệu. | Không suy chênh quan sát là CI của ATE. |
| **Sensitivity** | Kịch bản \(\gamma,\delta\), nguồn giả định, threshold và khả thi. | Nêu kết luận dễ đổi khi confounding chưa đo. |
| **Kinh doanh** | Mức tác động tối thiểu, chi phí, guardrail, phạm vi rollout. | Chỉ đề xuất thử nghiệm/đo thêm khi thiếu nhận diện. |

### 16.1. Mẫu báo cáo trung thực

> Trong dữ liệu quan sát giả định gồm **1.000 người dùng**, nhóm tự tham gia hướng dẫn có tỷ lệ quay lại 30 ngày **310/500 = 62%**, so với **190/500 = 38%** ở nhóm không tham gia, chênh **+24 điểm phần trăm**. Đây là **liên hệ quan sát**, chưa phải tác động nhân quả, vì mức độ chủ động trước can thiệp có thể ảnh hưởng cả việc tham gia và việc quay lại nhưng chưa được đo. Một mô hình nhạy cảm giả định cho thấy nếu mức chủ động làm tỷ lệ quay lại khác **40 điểm phần trăm** và tỷ trọng người chủ động cao chênh **60 điểm phần trăm** giữa hai nhóm, toàn bộ chênh quan sát có thể do confounding; **ATE vẫn có thể bằng 0**. Để kết luận về hiệu quả hướng dẫn, cần đo thêm biến trước can thiệp, xem xét **phân bổ lời mời ngẫu nhiên** hoặc thiết kế nhận diện khác, và công bố độ nhạy trước khi quyết định triển khai.

Mẫu báo cáo **không** nói “chương trình thất bại” vì đã dựng được một thế giới A có ATE bằng 0. Nó chỉ nói **không đủ căn cứ để xác nhận hiệu ứng** từ dữ liệu quan sát hiện có.

## 17. Những sai lầm thường gặp

1. **“Đã có khác biệt có ý nghĩa thống kê thì đó là tác động.”** Sai: CI/p-value của liên hệ không tự giải quyết giả định exchangeability.
2. **“Hai nhóm đều 500 người nên được coi là tương đương.”** Sai: bằng số người không đồng nghĩa cân bằng động lực, mức nhu cầu hay kết quả tiềm năng.
3. **“Hồi quy càng nhiều biến càng loại mọi gây nhiễu.”** Sai: chỉ điều chỉnh biến quan sát thích hợp; thêm mediator/collider còn có thể gây bias.
4. **“Matching/IPW là phân bổ ngẫu nhiên giả.”** Sai: chỉ cân bằng theo bộ covariate đã đo và điều kiện mô hình/trọng số.
5. **“Propensity model có AUC cao chứng minh không có confounding.”** Sai: khả năng dự đoán tham gia không kiểm chứng độc lập của kết quả tiềm năng.
6. **“Yếu tố không đo được thì bỏ qua vì không chứng minh có thật.”** Sai: cần lập luận cơ chế, nguồn ngoài và sensitivity, không giả định mặc định không có \(U\).
7. **“Tính được một số bias từ \(\gamma\delta\) tức đã đo được \(\gamma,\delta\).”** Sai: chúng là **tham số giả định** trong phân tích độ nhạy.
8. **“E-value 2,65 chứng minh không thể có confounding.”** Sai: E-value mô tả mức liên hệ cần thiết dưới khung giả định, không xác nhận confounder tồn tại hay không.
9. **“Mẫu 1 triệu người sẽ xóa hết bias.”** Sai: mẫu lớn chủ yếu giảm dao động chọn mẫu; confounding có hệ thống có thể giữ nguyên.
10. **“Giới hạn ATE −38% đến +62% là khoảng tin cậy 95%.”** Sai: đó là **bounds nhận diện logic** cho dữ liệu nhị phân với giả định tối thiểu.
11. **“Thêm biến sau can thiệp để kiểm soát tốt hơn.”** Có thể chặn mediator, tạo collider/selection bias hoặc đổi estimand.
12. **“Một biến tương quan với can thiệp là IV hợp lệ.”** Còn phải kiểm tra exogeneity, exclusion, relevance và các điều kiện diễn giải hiệu ứng.
13. **“Pre-trends giống nhau chứng minh parallel trends ở tương lai.”** Không: chỉ hỗ trợ kiểm tra, không xác minh phản thực tế chưa quan sát.
14. **“Nếu tìm thấy một thế giới A có ATE 0 thì ATE thật phải bằng 0.”** Sai: thế giới B có thể cùng dữ liệu quan sát nhưng ATE khác 0; đó chính là không nhận diện.
15. **“Có thể đổi KPI hoặc mẫu số sau khi nhìn dữ liệu mà không ảnh hưởng nhân quả.”** Sai: nó đổi estimand và có thể tạo bias hoặc chọn kết quả thuận lợi.

## 18. Bài tập vận dụng

**Bài 1–12** dùng bảng giả định 1.000 người ở phần 4–5; **bài 13–15** đặt tình huống thiết kế mới, không cộng dữ liệu với bảng chính. Tự làm trước khi đọc phần tự đối chiếu.

1. Viết ATE bằng \(Y(1),Y(0)\). Vì sao một người dùng không thể cung cấp đầy đủ cả hai kết quả tiềm năng trong cùng thời điểm?
2. Tính tỷ lệ quay lại của nhóm hướng dẫn và không hướng dẫn, chênh lệch theo **điểm phần trăm**, và RR quan sát. Có thể gọi đó là tác động nhân quả chưa?
3. Ở thế giới A, có bao nhiêu người \(U=1\) trong nhóm hướng dẫn và nhóm không hướng dẫn? Tính \(P(U=1\mid T=1)\) và \(P(U=1\mid T=0)\).
4. Tính tỷ lệ quay lại của hai nhóm \(T\) **bên trong tầng \(U=1\)** và **bên trong tầng \(U=0\)**. Phân rã cơ cấu nào tạo ra liên hệ +24 điểm phần trăm?
5. Viết \(\gamma\), \(\delta\), tính **bias = \(\gamma\delta\)** của thế giới A, và hiệu ứng \(\tau\) còn lại trong mô hình cộng.
6. Nếu giả định \(\gamma=0{,}20,\delta=0{,}30\), hiệu ứng sau điều chỉnh giả định là bao nhiêu? Nếu \(\gamma=0{,}50,\delta=0{,}60\), dấu của hiệu ứng có đổi không?
7. Dựa trên chính bảng \(T,Y\), giải thích vì sao không thể chọn chắc chắn giữa thế giới A (ATE bằng 0) và thế giới B (ATE +24 điểm phần trăm).
8. Với hai nhóm có 500 người và tỷ lệ 62%/38%, tính SE và CI Wald xấp xỉ 95% cho **chênh liên hệ**. Vì sao CI không chứa 0 vẫn không phủ nhận được thế giới A?
9. Tính các bound logic cho \(E[Y(1)]\), \(E[Y(0)]\) và ATE khi chỉ giả định consistency với kết quả nhị phân. Bound đó có phải khoảng tin cậy 95% không?
10. Tính E-value của **RR điểm 0,62/0,38** và diễn giải đúng phạm vi. Nó có loại trừ confounding chưa đo không?
11. Một người dùng nhận hướng dẫn rồi tăng số phiên trong tuần đầu, sau đó quay lại nhiều hơn. Số phiên tuần đầu là **mediator** hay confounder trước can thiệp? Điều gì xảy ra nếu điều chỉnh nó khi muốn ATE tổng?
12. Một dashboard chỉ giữ người **trả lời khảo sát**, và khả năng trả lời phụ thuộc cả có hướng dẫn lẫn việc quay lại. Biến “có phản hồi” có thể là loại nút nào trong DAG, và điều kiện hóa trên đó có nguy cơ gì?
13. Công ty có thể phân bổ **lời mời hướng dẫn** ngẫu nhiên, nhưng người được mời có quyền không tham gia. Kết quả theo phân bổ là estimand gì? Khi nào việc dùng lời mời làm IV để suy hiệu ứng tham gia cần thận trọng?
14. Do chính sách, chỉ người có điểm ưu tiên vượt ngưỡng được hướng dẫn. Khi nào RD có thể hỗ trợ nhận diện và nó thường cho hiệu ứng ở đâu?
15. Hai khu vực triển khai ở hai thời điểm khác nhau. DiD cần giả định nào về xu hướng khi không có chương trình, và tại sao pre-trends giống nhau chưa phải bằng chứng xác nhận đầy đủ?
16. Viết một đoạn báo cáo cho quản lý có **liên hệ quan sát, giả thuyết \(U\), phân tích độ nhạy, giới hạn kết luận và bước nghiên cứu tiếp theo**.

### Tự đối chiếu

1. \(\mathrm{ATE}=E[Y(1)-Y(0)]\). Một người trong cùng điều kiện chỉ nhận một trạng thái can thiệp, nên kết quả của trạng thái còn lại là **phản thực tế**.
2. Hướng dẫn **310/500=62%**, không hướng dẫn **190/500=38%**; chênh **+24 điểm phần trăm**; \(RR\approx1{,}63\). Chưa thể gọi là tác động vì **tự chọn tham gia** có thể chịu ảnh hưởng của \(U\).
3. Nhóm hướng dẫn có **400/500=80%** chủ động cao; nhóm không hướng dẫn có **100/500=20%** chủ động cao. Chênh cơ cấu \(U\) là **60 điểm phần trăm**.
4. Trong \(U=1\): có hướng dẫn **280/400=70%**, không hướng dẫn **70/100=70%**. Trong \(U=0\): **30/100=30%** và **120/400=30%**. Tỷ lệ tổng nhóm hướng dẫn \(0,8\cdot0,7+0,2\cdot0,3=0,62\), nhóm còn lại \(0,2\cdot0,7+0,8\cdot0,3=0,38\).
5. \(\gamma=0{,}70-0{,}30=0{,}40\), \(\delta=0{,}80-0{,}20=0{,}60\), bias \(=0{,}24\), nên \(\tau=0{,}24-0{,}24=\mathbf0\) trong mô hình giả định.
6. Với \(\gamma=0{,}20,\delta=0{,}30\), bias **0,06** và \(\tau=+0,18\) (**+18 điểm phần trăm**). Với \(\gamma=0{,}50,\delta=0{,}60\), bias **0,30** và \(\tau=-0,06\) (**−6 điểm phần trăm**) theo mô hình nhạy cảm đã nêu.
7. Cùng phân phối \(T,Y\) có thể đến từ tự chọn theo \(U\) với hiệu ứng 0 hoặc phân bổ ngẫu nhiên với hiệu ứng +0,24. Dữ liệu chỉ có \(T,Y\) **không chứa thông tin đủ để phân biệt cơ chế**, nên ATE không được nhận diện duy nhất.
8. \(SE=\sqrt{0{,}62(0{,}38)/500+0{,}38(0{,}62)/500}\approx0{,}0307\). CI Wald cho **liên hệ** \(0{,}24\pm1{,}96\cdot0{,}0307\approx[0{,}18;0{,}30]\). CI này không bao gồm **bias do \(U\)** và không phải CI đã nhận diện của ATE.
9. \(E[Y(1)]\in[0{,}31;0{,}81]\); \(E[Y(0)]\in[0{,}19;0{,}69]\); \(\mathrm{ATE}\in[-0{,}38;+0{,}62]\). Đó là **bounds logic** dưới giả định tối thiểu, không phải CI 95%.
10. \(RR=0{,}62/0{,}38\approx1{,}6316\), \(E\text{-value}\approx2{,}65\). Nó định lượng cường độ kết hợp với can thiệp và kết quả của \(U\) cần thiết dưới khung giả định, **không chứng minh không có nhiễu** hoặc mọi sai lệch đã được xử lý.
11. Số phiên tăng **sau hướng dẫn** là ứng viên **mediator**, không phải confounder trước can thiệp. Điều chỉnh nó có thể **chặn một phần tổng tác động** hoặc gây thiên lệch khác.
12. Biến phản hồi khảo sát \(S\) có thể là **collider** với \(T\to S\leftarrow Y\). Chỉ phân tích \(S=1\) có thể mở một đường liên hệ do **selection bias**, ngay cả khi điều chỉnh covariate khác.
13. Hiệu ứng theo phân bổ lời mời là **ITT**. IV cho hiệu ứng tham gia cần **relevance, independence, exclusion restriction** và điều kiện bổ sung như monotonicity khi diễn giải LATE; lời mời tự tác động \(Y\) có thể vi phạm exclusion.
14. RD hữu ích khi khó thao túng chính xác điểm xung quanh ngưỡng và kết quả tiềm năng thay đổi **liên tục quanh ngưỡng** trong điều kiện thích hợp. Kết quả thường là **hiệu ứng cục bộ quanh mốc**, không tự là ATE toàn dân số.
15. DiD cần **parallel trends của kết quả tiềm năng không can thiệp**, cùng các điều kiện về thời gian/nhóm, không anticipation/spillover phù hợp. Pre-trends tương tự **chỉ hỗ trợ**, không chứng minh xu hướng phản thực tế sau triển khai.
16. Ví dụ: “Trong dữ liệu quan sát 1.000 người, nhóm tự tham gia hướng dẫn quay lại **62%**, nhóm không tham gia **38%**, chênh **+24 điểm phần trăm**. Mức chủ động trước can thiệp có thể làm tăng cả xác suất tham gia lẫn xác suất quay lại nhưng chưa được đo, nên chưa nhận diện được ATE. Theo mô hình nhạy cảm cộng, nếu \(U\) ảnh hưởng kết quả 40 điểm phần trăm và chênh tỷ trọng \(U=1\) giữa nhóm là 60 điểm phần trăm, toàn bộ chênh quan sát có thể bị giải thích mà **hiệu ứng thật bằng 0**. Khuyến nghị kiểm chứng qua thiết kế **phân bổ lời mời ngẫu nhiên**, hoặc đo thêm biến trước can thiệp và báo độ nhạy trước khi kết luận nhân quả.”

## Ghi nhớ

**Khi một yếu tố quan trọng ảnh hưởng cả việc nhận can thiệp và kết quả nhưng không được đo, chênh lệch quan sát không tự nhận diện được tác động nhân quả.** Cùng bảng tỷ lệ quay lại **62% so với 38%** có thể được tạo bởi **hiệu ứng thật bằng 0 kèm confounding**, hoặc **hiệu ứng thật +24 điểm phần trăm dưới phân bổ ngẫu nhiên**. Regression, propensity matching hay IPW chỉ xử lý đúng phần gây nhiễu **đo được và điều chỉnh hợp lệ**; CI hẹp không xóa bias có hệ thống. Hãy dùng **DAG, estimand rõ ràng, giả định nhận diện, phân tích độ nhạy, giới hạn logic và thiết kế tốt hơn** để nói rõ điều gì đã quan sát, điều gì phụ thuộc giả định và điều gì chưa thể biết. Một khuyến nghị kinh doanh có căn cứ đôi khi chính là **chưa khẳng định tác động, mà đề xuất thu thập bằng chứng đủ để phân biệt các cơ chế nhân quả**.
