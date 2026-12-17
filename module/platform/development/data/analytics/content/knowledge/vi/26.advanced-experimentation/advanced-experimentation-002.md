# Chọn ngẫu nhiên theo cụm khi người dùng trong cùng tổ chức ảnh hưởng lẫn nhau

Trong **Data Analytics**, A/B test thường được giới thiệu với quy tắc “chia ngẫu nhiên người dùng thành nhóm A và B”. Nhưng quy tắc đó có thể không phù hợp nếu người dùng **làm việc, trao đổi và tác động qua lại trong cùng một tổ chức**. Chẳng hạn một tính năng cộng tác giúp một nhân viên tạo lịch làm việc, sau đó đồng nghiệp của họ thấy lịch và tham gia. Nếu một nửa tổ chức nhận phiên bản mới, người ở nhóm đối chứng vẫn có thể bị ảnh hưởng bởi hành vi của đồng nghiệp ở nhóm thử nghiệm. Khi ấy, việc coi từng người là đơn vị ngẫu nhiên hóa độc lập có thể làm **sai câu hỏi nghiên cứu, nhiễm chéo trải nghiệm và đánh giá bất định quá lạc quan**.

Một hướng thiết kế là **ngẫu nhiên hóa theo cụm (*cluster-randomized experiment*)**: phân bổ **cả tổ chức** vào một phiên bản. Nhờ đó các tương tác **trong tổ chức** diễn ra dưới cùng một chính sách. Tuy nhiên, thay vì hàng nghìn người dùng độc lập, lượng thông tin để so sánh can thiệp thường phụ thuộc mạnh vào **số tổ chức, sự khác nhau giữa tổ chức, kích thước cụm và mức tương quan nội cụm (ICC)**.

Ví dụ xuyên suốt: có **12 tổ chức**, mỗi tổ chức **100 người dùng đủ điều kiện**; **6 tổ chức** được phân bổ vào chính sách cũ A và **6 tổ chức** vào chính sách mới B. Sau 14 ngày, nhóm A có **130/600 = 21,67%** người hoạt động, nhóm B có **166/600 = 27,67%**; chênh lệch quan sát là **+6 điểm phần trăm**. Đây là một minh họa dễ tính tay, nhưng **không được tính sai số chuẩn như thể có 1.200 người dùng độc lập**. Phân tích cần tôn trọng đơn vị gán ngẫu nhiên là **tổ chức**.

Bài thuộc chương **Thử nghiệm nâng cao**, trong phạm vi **DATA_ANALYTICS**: biến câu hỏi kinh doanh thành thiết kế phân tích, kiểm định giả thuyết và khuyến nghị dựa trên bằng chứng. Nội dung trình bày cách chọn cụm, đại lượng nhân quả muốn ước lượng, hiệu ứng lan truyền, tính số cụm/power, phân tích kết quả và mã **Python/pandas/NumPy/SciPy** tự chứa.

> **Giả định học tập:** mọi tổ chức, số người dùng và kết quả trong bài đều **giả định**, không phải dữ liệu thực tế của một doanh nghiệp. Ví dụ chính gồm 12 tổ chức **cùng 100 người/tổ chức** để làm rõ ngẫu nhiên hóa theo cụm. Ví dụ kích thước cụm khác nhau và ví dụ tính cỡ mẫu theo ICC là **hai tình huống riêng**, không cộng trực tiếp vào bảng 12 tổ chức.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận ra khi nào **tương tác nội bộ tổ chức** làm ngẫu nhiên hóa theo từng người dùng dễ tạo **interference, spillover hoặc contamination**.
2. Phân biệt **đơn vị ngẫu nhiên hóa**, **đơn vị đo kết quả**, **đơn vị phân tích** và **quần thể mục tiêu**.
3. Diễn giải giả định **partial interference** và lý do cần kiểm tra liên hệ **giữa các tổ chức**.
4. Phân biệt **tác động của việc áp dụng chính sách ở cấp tổ chức** với tác động trực tiếp khi chỉ một cá nhân nhận tính năng.
5. Tính tỷ lệ hoạt động theo tổ chức, chênh lệch trung bình theo cụm và hiểu vì sao **12 tổ chức** không tương đương **1.200 đơn vị ngẫu nhiên hóa**.
6. Ước lượng sai số chuẩn đơn giản ở cấp cụm, hiểu vai trò của **randomization inference**, số cụm nhỏ và cách phân bổ theo khối/cặp.
7. Dùng **intracluster correlation coefficient (ICC)** và **design effect** để giải thích vì sao power/cỡ mẫu cần điều chỉnh.
8. Nhận biết vấn đề do **kích thước cụm không đều, thành viên thuộc nhiều tổ chức, tuyển người sau phân bổ, thiếu dữ liệu và đa chỉ số**.
9. Lập kế hoạch triển khai và viết kết luận có căn cứ, không nhầm khác biệt quan sát với bằng chứng đã giải quyết mọi hình thức giao thoa.

## 2. Vì sao randomize từng người có thể sai câu hỏi?

Giả sử một nền tảng làm việc nhóm thử tính năng **bảng lịch chung**. Khi một thành viên dùng tính năng mới, họ có thể:

- Tạo lịch mới khiến đồng nghiệp nhìn thấy cuộc họp hoặc nhận thông báo.
- Mời người khác vào một tác vụ mới, làm thay đổi số lần đăng nhập của họ.
- Hướng dẫn đồng nghiệp sử dụng quy trình mới dù đồng nghiệp đang ở phiên bản cũ.
- Tạo một tiêu chuẩn làm việc chung, thay đổi hành vi của cả tổ chức.

Đơn giản hóa, gọi \(Z_i=1\) nếu người \(i\) nhận tính năng mới; \(Z_i=0\) nếu không. Nếu người dùng không tác động lẫn nhau, có thể viết kết quả tiềm năng của người \(i\) là \(Y_i(Z_i)\). Nhưng khi đồng nghiệp ảnh hưởng lẫn nhau, dạng phù hợp hơn là:

\[
Y_i(Z_i,Z_{-i}),
\]

trong đó \(Z_{-i}\) biểu diễn phân bổ của **những người khác có thể tác động đến \(i\)**.

Nghĩa là kết quả của người \(i\) có thể thay đổi **ngay cả khi phân bổ của chính họ không đổi**, chỉ vì đồng nghiệp nhận phiên bản khác.

### 2.1. Interference, spillover và contamination

| Khái niệm | Ý nghĩa | Minh họa trong một tổ chức |
| --- | --- | --- |
| **Interference** | Kết quả của một người phụ thuộc phân bổ của người khác. | Một người hoạt động trở lại vì đồng nghiệp tạo lịch chung. |
| **Spillover** | Hiệu ứng can thiệp lan tới người không trực tiếp được gán/nhận can thiệp. | Người ở nhóm A được đồng nghiệp nhóm B hướng dẫn cách làm mới. |
| **Contamination** | Nhóm đối chứng nhận một phần trải nghiệm/cơ chế của nhóm thử nghiệm. | Hai phiên bản cùng xuất hiện trong một quy trình của đội. |
| **Shared environment** | Các thành viên chịu điều kiện/văn hóa/quản lý chung tạo tương quan. | Tổ chức có quản lý thúc đẩy hoạt động mạnh hơn tổ chức khác. |

**Interference** là vấn đề về **định nghĩa kết quả tiềm năng và estimand**; **tương quan nội cụm** còn ảnh hưởng **phương sai của ước lượng**. Chúng liên quan nhưng **không đồng nhất**. Một tổ chức có người dùng giống nhau vì cùng điều kiện nền có thể có ICC dương **dù không có spillover do can thiệp**; ngược lại, spillover có thể tồn tại mà một chỉ số ICC đơn giản không phát hiện rõ.

### 2.2. Khi nào randomize theo người vẫn có thể phù hợp?

Không phải cứ có tổ chức là **bắt buộc** randomize theo cụm. Nếu thay đổi **hoàn toàn cá nhân**, không tạo phản hồi tới người khác, mục tiêu nghiên cứu là **hiệu ứng trực tiếp theo người**, hệ thống có thể randomize user độc lập và xử lý tương quan đo lường theo thiết kế.

Tuy nhiên, cần có lập luận từ **cơ chế sản phẩm**, sơ đồ tương tác, khả năng người dùng tiếp xúc tính năng và cách rollout. Chọn cụm vì “dữ liệu có cột organization_id” là chưa đủ; chọn cá nhân vì “có rất nhiều user” cũng là chưa đủ.

## 3. Đơn vị ngẫu nhiên hóa, đo kết quả và phân tích

Trong một thử nghiệm theo tổ chức:

- **Đơn vị ngẫu nhiên hóa:** tổ chức \(g\), ví dụ công ty hoặc workspace.
- **Đơn vị đo kết quả:** người dùng \(i\) bên trong tổ chức \(g\), ví dụ có hoạt động ít nhất một lần trong 14 ngày.
- **Đơn vị để tính bất định phù hợp:** phải tôn trọng cấu trúc **tổ chức được gán ngẫu nhiên**; không mặc định mọi người dùng độc lập.
- **Đơn vị điều hành rollout:** cũng thường là tổ chức, bởi cấu hình bật/tắt tính năng áp dụng cho toàn bộ tổ chức.

Đặt:

\[
Z_g=
\begin{cases}
1,& \text{tổ chức }g\text{ được gán chính sách B};\\
0,& \text{tổ chức }g\text{ được gán chính sách A}.
\end{cases}
\]

Với tổ chức \(g\) có \(n_g\) thành viên đủ điều kiện tại thời điểm chốt danh sách, kết quả của người \(i\) trong tổ chức là:

\[
Y_{ig}\in\{0,1\},
\]

và tỷ lệ hoạt động của tổ chức:

\[
\bar Y_g=\frac1{n_g}\sum_{i=1}^{n_g}Y_{ig}.
\]

Ở ví dụ chính, **mỗi tổ chức có 100 người**, nên \(\bar Y_g\) là số người hoạt động trong 14 ngày chia 100.

### 3.1. Không dùng số dòng event làm số đơn vị độc lập

Nếu 600 người của nhóm A tạo 20.000 phiên đăng nhập, **20.000 phiên không phải 20.000 đơn vị randomize**. Thậm chí 600 người cũng không phải 600 **tổ chức độc lập**: họ chỉ thuộc **6 tổ chức được gán A**.

Việc có nhiều dữ liệu ở cấp người rất hữu ích để **đo kết quả chính xác trong từng tổ chức**, nhưng không tự tạo thêm số lần phân bổ độc lập giữa các tổ chức.

### 3.2. Tổ chức cần được xác định trước khi randomize

Định nghĩa cụm nên trả lời:

1. `organization_id` có ổn định suốt thử nghiệm không?
2. Một người dùng có thể thuộc **hai tổ chức** hay không?
3. Các nhóm con/chi nhánh của cùng công ty có giao thoa với nhau không?
4. Ai là thành viên đủ điều kiện **trước thời điểm gán**?
5. Có tổ chức đủ nhỏ hoặc đủ lớn để gây **rủi ro thiếu cân bằng** không?
6. Có tổ chức nào dùng chung dữ liệu, quản trị viên hoặc kênh thông báo với tổ chức khác không?

Nếu một tài khoản tham gia nhiều workspace, việc gán riêng từng workspace có thể khiến người đó **nhìn thấy hai phiên bản**, tạo đường lan truyền giữa các cụm. Cần xác định cách xử lý ngay trong thiết kế: cụm lớn hơn, thành phần liên thông theo đồ thị, hoặc một chính sách gán nhất quán khác.

## 4. Partial interference: giả định cho phép phân tích theo cụm

Một giả định thường dùng để đơn giản hóa là **partial interference**:

> Thành viên có thể ảnh hưởng lẫn nhau **bên trong cùng tổ chức**, nhưng **phân bổ ở tổ chức khác không ảnh hưởng đến kết quả** của thành viên tổ chức này.

Khi mọi người trong tổ chức nhận **cùng** chính sách \(Z_g\), có thể ký hiệu kết quả tiềm năng:

\[
Y_{ig}(z),\qquad z\in\{0,1\}.
\]

Đây là **kết quả của người \(i\) khi toàn bộ tổ chức \(g\) nhận chính sách \(z\)**. Các tương tác nội bộ do chính sách gây ra đã được gói trong \(Y_{ig}(z)\).

Với tổ chức \(g\):

\[
\bar Y_g(z)=\frac1{n_g}\sum_iY_{ig}(z).
\]

Tác động của chính sách ở cấp tổ chức:

\[
\tau_g=\bar Y_g(1)-\bar Y_g(0).
\]

Ta chỉ quan sát \(\bar Y_g(1)\) **hoặc** \(\bar Y_g(0)\) cho một tổ chức, không quan sát cả hai cùng lúc.

### 4.1. Khi nào partial interference có thể sai?

Giả định này có thể không phù hợp khi:

- Người dùng là thành viên của **nhiều tổ chức**, mang thông tin quy trình mới sang tổ chức đối chứng.
- Các tổ chức có **cộng đồng, nhóm chat hoặc ban quản trị chung**.
- Tính năng mới thay đổi **thị trường, giá, tải hệ thống hoặc thuật toán gợi ý toàn nền tảng**.
- Nhà cung cấp hoặc đối tác phục vụ đồng thời nhiều tổ chức, làm hành vi của họ thay đổi.

Nếu có spillover **giữa cụm**, ngẫu nhiên hóa theo tổ chức vẫn có thể **không cô lập được can thiệp**. Cần phân tích mạng tương tác, định nghĩa **cụm lớn hơn**, thiết kế theo địa lý/thị trường, hoặc mô hình hóa exposure tới người dùng được gán B ở cụm khác; **không giả định partial interference chỉ vì cách gán là theo tổ chức**.

## 5. Estimand: tác động theo tổ chức hay theo người dùng?

Hai câu hỏi thường bị trộn lẫn:

1. **Một tổ chức điển hình sẽ đổi tỷ lệ hoạt động bao nhiêu nếu bật B cho toàn tổ chức?**
2. **Một người dùng điển hình trong quần thể sẽ đổi xác suất hoạt động bao nhiêu nếu tổ chức của họ bật B?**

Khi kích thước tổ chức không bằng nhau, hai câu hỏi thường có **trọng số khác nhau**.

### 5.1. Hiệu ứng trung bình theo tổ chức (cluster-average)

Với \(G\) tổ chức mục tiêu, mỗi tổ chức có trọng số bằng nhau:

\[
\boxed{
\tau_{\mathrm{cluster}}
=\frac1G\sum_{g=1}^{G}
\left[\bar Y_g(1)-\bar Y_g(0)\right].
}
\]

Nếu một tổ chức có 20 người và tổ chức khác có 2.000 người, mỗi tổ chức vẫn đóng góp **một trọng số** trong estimand này.

### 5.2. Hiệu ứng trung bình theo người (individual-average)

Nếu tổ chức \(g\) có \(n_g\) người thuộc quần thể cố định **trước phân bổ**:

\[
\boxed{
\tau_{\mathrm{individual}}
=
\frac{
\sum_g n_g
\left[\bar Y_g(1)-\bar Y_g(0)\right]
}{\sum_g n_g}.
}
\]

Một tổ chức lớn đóng góp trọng số lớn hơn vì có nhiều người dùng.

**Cần chốt trước:** nếu mục tiêu kinh doanh là trải nghiệm **người dùng điển hình**, estimand người dùng có thể phù hợp; nếu chính sách được định giá theo **tổ chức**, hoặc nhà quản lý muốn biết hiệu quả ở một tổ chức điển hình, estimand theo tổ chức cũng có lý.

### 5.3. Khi kích thước cụm phụ thuộc can thiệp

Không dùng **số thành viên hoạt động sau rollout** làm trọng số một cách vô tư nếu can thiệp có thể làm người dùng gia nhập/rời tổ chức. Kích thước cụm khi đó có thể là **biến sau can thiệp**. Một cách thiết kế rõ ràng là **khóa cohort thành viên đủ điều kiện trước randomization** và theo dõi 14 ngày, áp dụng quy tắc phân tích đã định cho người dùng mất dữ liệu.

Nếu câu hỏi nhắm tới **người dùng mới gia nhập sau can thiệp**, cần estimand và thiết kế lấy mẫu khác, không tự thay mẫu số để làm kết quả thuận lợi.

## 6. Bộ dữ liệu 12 tổ chức: 6 cụm A và 6 cụm B

Giả sử 12 tổ chức cùng có **100 người dùng đủ điều kiện tại baseline**. Sáu tổ chức đầu được phân bổ A, sáu tổ chức sau được phân bổ B. Kết quả là **số người hoạt động ít nhất một lần trong 14 ngày**:

| Tổ chức | Phiên bản gán | Người đủ điều kiện | Người hoạt động sau 14 ngày | Tỷ lệ hoạt động |
| --- | --- | ---: | ---: | ---: |
| A1 | A | 100 | 20 | 20% |
| A2 | A | 100 | 24 | 24% |
| A3 | A | 100 | 18 | 18% |
| A4 | A | 100 | 22 | 22% |
| A5 | A | 100 | 26 | 26% |
| A6 | A | 100 | 20 | 20% |
| **Tổng A** | **6 tổ chức** | **600** | **130** | **21,67%** |
| B1 | B | 100 | 27 | 27% |
| B2 | B | 100 | 29 | 29% |
| B3 | B | 100 | 22 | 22% |
| B4 | B | 100 | 31 | 31% |
| B5 | B | 100 | 30 | 30% |
| B6 | B | 100 | 27 | 27% |
| **Tổng B** | **6 tổ chức** | **600** | **166** | **27,67%** |

Các tổng:

\[
y_A=20+24+18+22+26+20=\boxed{130},
\qquad n_A=6(100)=\boxed{600}.
\]

\[
y_B=27+29+22+31+30+27=\boxed{166},
\qquad n_B=6(100)=\boxed{600}.
\]

Tỷ lệ hoạt động gộp:

\[
\hat p_A=\frac{130}{600}
\approx\boxed{21{,}67\%},
\qquad
\hat p_B=\frac{166}{600}
\approx\boxed{27{,}67\%}.
\]

Chênh lệch:

\[
\boxed{
\widehat\Delta=27{,}67\%-21{,}67\%
=+6{,}00\text{ điểm phần trăm}.
}
\]

Uplift tương đối theo mức A:

\[
\frac{166/600}{130/600}-1
=\frac{166}{130}-1
\approx\boxed{+27{,}69\%}.
\]

**Đây mới là ước lượng điểm.** Nó chưa chứa bất định, chưa kiểm tra interference giữa tổ chức và chưa tự chứng minh tác động có thể nhân rộng.

### 6.1. Vì sao ở bảng này tỷ lệ gộp bằng trung bình theo tổ chức?

Vì mọi tổ chức có **đúng 100 người**, trung bình các tỷ lệ hoạt động của 6 tổ chức A:

\[
\bar y_A
=\frac{20+24+18+22+26+20}{6}
=\boxed{21{,}67\%}.
\]

Tương tự:

\[
\bar y_B
=\frac{27+29+22+31+30+27}{6}
=\boxed{27{,}67\%}.
\]

Chênh trung bình theo tổ chức bằng **+6 điểm phần trăm**, trùng chênh tỷ lệ gộp theo người **chỉ vì kích thước cụm bằng nhau**. Không suy rộng điều này cho bảng có tổ chức 20 người và tổ chức 2.000 người.

### 6.2. Đơn vị gán ngẫu nhiên chỉ có 12

Không nên tính khoảng tin cậy của **hai tỷ lệ Bernoulli độc lập 600 người/nhóm** rồi tuyên bố đó là kết quả phân tích đúng cho thử nghiệm randomize theo tổ chức. Số người trong cùng tổ chức có thể có **mức hoạt động và sự phản ứng tương tự** vì họ chia sẻ đặc điểm tổ chức.

Trong ví dụ này, dữ liệu có **1.200 người**, nhưng chỉ có **12 đơn vị phân bổ độc lập theo thiết kế**: 6 ở A, 6 ở B. Phân tích cần phản ánh **biến động giữa các tổ chức**, không chỉ biến động nhị phân giữa những người trong cùng tổ chức.

## 7. Phân tích theo trung bình tổ chức và bất định giữa các cụm

Với kích thước cụm bằng nhau và kế hoạch randomize hoàn toàn **6/12 tổ chức** vào B, ta có thể khởi đầu bằng chênh lệch hai trung bình tỷ lệ theo tổ chức:

\[
\widehat\tau_{\mathrm{cluster}}
=\frac1{G_B}\sum_{g:Z_g=1}\bar Y_g
-\frac1{G_A}\sum_{g:Z_g=0}\bar Y_g.
\]

Ở đây \(G_A=G_B=6\) và \(\widehat\tau_{\mathrm{cluster}}=0{,}06\).

### 7.1. Sai số chuẩn từ phương sai giữa tổ chức

Gọi \(s_A^2,s_B^2\) là phương sai **mẫu** của tỷ lệ hoạt động ở cấp **tổ chức** trong mỗi nhánh. Một sai số chuẩn xấp xỉ có dạng:

\[
\boxed{
\widehat{SE}(\widehat\tau)
=\sqrt{\frac{s_A^2}{G_A}+\frac{s_B^2}{G_B}}.
}
\]

Nếu dùng đơn vị **điểm phần trăm** để tính phương sai, các tỷ lệ tổ chức A là:

\[
[20,24,18,22,26,20]\text{ điểm phần trăm},
\]

có trung bình \(21{,}6667\), phương sai mẫu:

\[
s_A^2
=\frac{\sum_g(y_{Ag}-21{,}6667)^2}{6-1}
\approx\boxed{8{,}6667\ (\text{điểm phần trăm})^2}.
\]

Nhóm B:

\[
[27,29,22,31,30,27]\text{ điểm phần trăm},
\]

có trung bình \(27{,}6667\), phương sai mẫu:

\[
s_B^2\approx\boxed{10{,}2667\ (\text{điểm phần trăm})^2}.
\]

Do đó:

\[
\widehat{SE}
=\sqrt{\frac{8{,}6667}{6}
+\frac{10{,}2667}{6}}
\approx\boxed{1{,}7764\text{ điểm phần trăm}}.
\]

Điểm ước lượng +6 điểm phần trăm tương ứng thống kê kiểu Welch:

\[
t\approx\frac{6}{1{,}7764}\approx\boxed{3{,}38}.
\]

Với xấp xỉ Welch–Satterthwaite, số bậc tự do khoảng **9,93**. Nếu minh họa một khoảng t 95%:

\[
\widehat\tau\pm t_{0{,}975,\nu}\,\widehat{SE},
\qquad \nu\approx9{,}93.
\]

Kết quả xấp xỉ **[+2,0; +10,0] điểm phần trăm** sau làm tròn. Đây là khoảng **tham khảo theo giả định của phép t trên tỷ lệ cụm**, với chỉ sáu cụm mỗi nhánh; không coi là một bảo đảm tự động về độ bao phủ trong mọi thiết kế cụm.

### 7.2. Vì sao phải thận trọng khi số cụm ít?

Với **6 tổ chức mỗi nhóm**, các phép xấp xỉ chuẩn hoặc **cluster-robust standard error** thông thường có thể kém chính xác. Cần xem:

- Phương án ngẫu nhiên hóa thực tế: hoàn toàn, chia khối hay ghép cặp.
- Phân bố tỷ lệ theo tổ chức, outlier và tính ổn định khi bỏ từng cụm.
- Số cụm đủ lớn hay không cho ước lượng phương sai tin cậy.
- Các phương pháp dành cho ít cụm như **t trên tóm tắt cụm, hiệu chỉnh bậc tự do** hoặc **randomization inference** khi phù hợp.

Không thể biến 12 tổ chức thành “1.200 quan sát độc lập” bằng việc mở rộng bảng tổng hợp thành từng dòng người dùng.

## 8. Randomization inference theo cụm

Khi thiết kế phân bổ **ngẫu nhiên hoàn toàn 6 trong 12 tổ chức vào B**, có thể xét tất cả cách phân bổ hợp lệ:

\[
\binom{12}{6}
=\frac{12!}{6!6!}
=\boxed{924\text{ phân bổ}}.
\]

Nếu kiểm định **sharp null** rằng việc gán B **không thay đổi kết quả của bất kỳ người nào/tổ chức nào**, đồng thời giả định interference chỉ xảy ra trong tổ chức, các kết quả quan sát sẽ **giữ nguyên dưới mọi cách phân bổ**. Ta có thể:

1. Lấy mỗi cách chọn 6 tổ chức làm B trong 924 cách.
2. Tính chênh lệch trung bình tỷ lệ tổ chức giữa B và A.
3. So độ lớn tuyệt đối của chênh lệch đó với chênh lệch quan sát **6 điểm phần trăm**.
4. Tính tỷ phần cách phân bổ có thống kê **ít nhất cực đoan bằng quan sát**.

Với đúng 12 tỷ lệ ở mục 6 và thống kê chênh trung bình tổ chức hai phía, có **12 trong 924** phân bổ cho trị tuyệt đối chênh **ít nhất 6 điểm phần trăm**:

\[
\boxed{
p_{\mathrm{randomization}}
=\frac{12}{924}
\approx0{,}01299.
}
\]

Đây là **p-value cho sharp null dưới đúng cơ chế ngẫu nhiên hóa vừa nêu**, không phải xác suất “tác động thật bằng 0” và không tự động suy ra một khoảng tin cậy 95% cho ATE mà không có thêm phương pháp đảo kiểm định/giả định.

### 8.1. Nếu dùng phân bổ theo cặp hoặc theo khối?

Phân tích hoán vị phải **giữ nguyên những giới hạn của cơ chế phân bổ thực sự**:

- Nếu tổ chức được **ghép thành 6 cặp**, rồi chọn một trong hai tổ chức của mỗi cặp nhận B, có **\(2^6=64\)** cấu hình gán theo cặp, **không phải 924**.
- Nếu chia thành các khối quy mô và randomize trong từng khối, chỉ hoán vị **bên trong khối**.
- Nếu phân bổ thay đổi theo thời gian, có adaptive randomization hoặc hạn chế cân bằng, không tự áp dụng công thức hoán vị hoàn toàn.

**Không thay đổi cơ chế gán sau khi nhìn outcome** để tạo p-value nhỏ hơn.

### 8.2. Sharp null khác giả thuyết “ATE bằng 0”

Sharp null nói **không ai bị tác động**, mạnh hơn giả thuyết **tác động trung bình bằng 0** nhưng có người lợi, người hại. Phép hoán vị giữ nguyên outcome quan sát dưới mọi phân bổ được biện minh trực tiếp bởi **sharp null**. Để kiểm định một giả thuyết trung bình hoặc lập CI, cần phương pháp phù hợp, không chỉ đổi tên giả thuyết rồi tái dùng cùng p-value.

## 9. Intracluster correlation coefficient (ICC)

**ICC** đo mức độ giống nhau của các quan sát **trong cùng cụm** so với các cụm khác dưới một mô hình/estimand tương quan xác định. Trên lý thuyết đơn giản với hai người khác nhau trong một cụm:

\[
\rho=\operatorname{Corr}(Y_{ig},Y_{jg}),\quad i\ne j.
\]

Nếu \(\rho>0\), quan sát cùng tổ chức có **thông tin trùng lặp**, và việc bổ sung một người thứ 100 vào cùng tổ chức thường ít tăng lượng thông tin độc lập hơn việc bổ sung người trong một tổ chức mới.

### 9.1. Design effect cho các cụm kích thước gần bằng nhau

Với cỡ cụm \(m\) bằng nhau và ICC \(\rho\), một xấp xỉ cơ bản:

\[
\boxed{
DE=1+(m-1)\rho.
}
\]

Nếu \(m=50\) người/tổ chức và \(\rho=0{,}05\):

\[
DE=1+(50-1)(0{,}05)
=1+2{,}45
=\boxed{3{,}45}.
\]

Diễn giải: trong những giả định đơn giản phù hợp công thức, phương sai của ước lượng khi dữ liệu có cụm có thể lớn khoảng **3,45 lần** so với thiết kế giả định các người dùng độc lập có cùng tổng số người và cấu trúc tương đương. **Không có nghĩa effect thật tăng 3,45 lần**.

Một phép tính lượng thông tin hiệu dụng thường dùng để minh họa:

\[
n_{\mathrm{effective}}\approx\frac{n_{\mathrm{observed}}}{DE}.
\]

Nếu theo dõi 1.000 người với \(DE=3,45\), số người “tương đương độc lập” theo xấp xỉ này chỉ:

\[
1000/3{,}45\approx\boxed{290}.
\]

**Cảnh báo:** đây là quy đổi **minh họa độ chính xác**, không phải phép thay thế đầy đủ cho việc tính power theo **số tổ chức, số nhánh, kích thước cụm, ICC, tỷ lệ biến cố và phương pháp phân tích**.

### 9.2. ICC đo ở đâu?

Có thể ước lượng từ dữ liệu lịch sử cùng KPI và quần thể bằng một mô hình thích hợp, hoặc tham khảo nghiên cứu tương đồng. Cần tài liệu hóa:

- Đơn vị cụm, cửa sổ đo và chỉ số \(Y\).
- Quần thể và thời gian đo có giống thử nghiệm sắp chạy không.
- Mô hình ước lượng ICC cho kết quả nhị phân hay liên tục; ICC phụ thuộc **thang đo và mô hình**.
- Khoảng bất định của ICC và giá trị **bảo thủ** dùng trong phân tích độ nhạy.

**Không ước lượng một ICC duy nhất từ 12 tỷ lệ tổ chức gộp rồi coi là một hằng số chắc chắn**. Với dữ liệu ít cụm, ICC rất không ổn định.

## 10. Thiết kế cỡ mẫu: tổ chức mới quan trọng hơn tăng thành viên trong cùng tổ chức

Giả sử **một tình huống lập kế hoạch độc lập**: một A/B theo người dùng độc lập cần **1.000 người mỗi nhánh** để đạt power mục tiêu đã chọn, nhưng doanh nghiệp dự kiến randomize theo tổ chức, mỗi tổ chức khoảng **50 người**, ICC giả định **0,05**.

Theo phép nhân design effect sơ bộ:

\[
n_{\mathrm{cluster,arm}}
\approx1000\times3{,}45
=\boxed{3450\text{ người/nhánh}}.
\]

Nếu mỗi tổ chức đúng 50 người:

\[
G_{\mathrm{arm}}
\approx\left\lceil\frac{3450}{50}\right\rceil
=\boxed{69\text{ tổ chức/nhánh}}.
\]

Tức khoảng **138 tổ chức**, **6.900 người** tổng nếu mọi cụm thật sự có 50 người và không có attrition, thay vì 2.000 người theo giả định độc lập.

### 10.1. Vì sao 69 cụm/nhánh chưa phải kết quả power chính thức?

Phép nhân \(DE\) chưa tự tính:

- **Bậc tự do** và phương pháp kiểm định ở cấp cụm.
- Sự **khác nhau về kích thước** giữa tổ chức.
- Việc ngẫu nhiên hóa theo **khối, cặp, địa bàn** và covariate.
- **Outcome prevalence**, tỷ lệ mất dữ liệu, hiệu ứng dị biệt, ICC của từng chỉ số.
- Không gian áp dụng partial interference và khả năng tổ chức rời thử nghiệm.

Vì thế cần tính power bằng công thức phù hợp **cluster randomized trial** hoặc **mô phỏng nguyên cơ chế randomization → sinh outcome có tương quan → chạy đúng phân tích cuối cùng**. Mô phỏng phải xét nhiều kịch bản ICC và quy mô tổ chức; không chỉ tìm số người.

### 10.2. Lợi ích biên của việc tăng số người/cụm giảm dần

Với \(\rho>0\), khi tăng \(m\):

\[
DE=1+(m-1)\rho
\]

cũng tăng. Bổ sung thêm người trong tổ chức đang có thường cho lợi ích thông tin nhỏ dần; tuyển thêm **tổ chức độc lập mới** có thể hiệu quả hơn nếu chi phí và khả năng tuyển cho phép.

Nếu doanh nghiệp chỉ có **12 tổ chức**, dù mỗi tổ chức có 10.000 người, vẫn chỉ có **12 cụm được randomize**. Khi ấy phải xem liệu mục tiêu power có khả thi không, hoặc cần thay câu hỏi/thời gian/thực nghiệm thay thế.

## 11. Kích thước tổ chức không đều: chọn trọng số theo estimand

Ví dụ **độc lập** sau chỉ minh họa khác biệt giữa **trung bình theo tổ chức** và **trung bình theo người**. Có hai tổ chức mỗi nhánh với kích thước rất khác:

| Tổ chức | Nhóm | Người đủ điều kiện | Người hoạt động | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| A-nhỏ | A | 50 | 5 | 10% |
| A-lớn | A | 500 | 100 | 20% |
| B-nhỏ | B | 50 | 15 | 30% |
| B-lớn | B | 500 | 100 | 20% |

Nếu coi **mỗi tổ chức có trọng số bằng nhau**:

\[
\bar p_A^{(\mathrm{cluster})}
=\frac{10\%+20\%}{2}
=15\%,
\]

\[
\bar p_B^{(\mathrm{cluster})}
=\frac{30\%+20\%}{2}
=25\%,
\]

chênh:

\[
\boxed{\widehat\Delta_{\mathrm{cluster}}=+10\text{ điểm phần trăm}}.
\]

Nếu tính **mỗi người có trọng số bằng nhau**:

\[
\bar p_A^{(\mathrm{individual})}
=\frac{5+100}{50+500}
=\frac{105}{550}
\approx19{,}09\%,
\]

\[
\bar p_B^{(\mathrm{individual})}
=\frac{15+100}{50+500}
=\frac{115}{550}
\approx20{,}91\%.
\]

Chênh:

\[
\boxed{
\widehat\Delta_{\mathrm{individual}}
=\frac{10}{550}
\approx+1{,}82\text{ điểm phần trăm}.
}
\]

**+10 điểm phần trăm** và **+1,82 điểm phần trăm** đều là phép tóm tắt đúng số học cho **hai cách gán trọng số khác nhau**, nhưng không cùng estimand. Với đúng **hai tổ chức mỗi nhánh**, tuyệt đối không dùng ví dụ này để kết luận hiệu ứng chính sách thật hoặc CI đáng tin.

### 11.1. Cụm lớn có thể làm ước lượng rất nhạy

Nếu một tổ chức chiếm 60% tổng số người dùng, ước lượng theo người có thể gần như phản ánh riêng tổ chức đó. Cần kiểm tra:

- Quy tắc giới hạn hoặc trọng số có được **định trước** không.
- Kích thước cụm dùng làm trọng số là **trước** hay **sau can thiệp**.
- Các cụm cực lớn có hành vi nền rất khác không.
- Phương sai và CI phản ánh đúng **cơ chế lấy mẫu/cấp gán**, không chỉ mẫu số user.

Một công thức design effect sơ bộ có xét hệ số biến thiên kích thước cụm \(CV\) (trong những giả định nhất định) là:

\[
DE_{\mathrm{unequal}}
\approx1+\left[(1+CV^2)\bar m-1\right]\rho.
\]

Với \(\bar m=50\), \(\rho=0{,}05\), \(CV=0{,}50\):

\[
DE_{\mathrm{unequal}}
\approx1+\left[(1+0{,}25)(50)-1\right](0{,}05)
\]

\[
=1+(61{,}5)(0{,}05)
=\boxed{4{,}075}.
\]

So với \(DE=3,45\) khi \(CV=0\), biến động kích thước cụm làm **tăng yêu cầu thông tin theo xấp xỉ này**. Công thức có những điều kiện áp dụng cụ thể, không được dùng thay mọi thiết kế khi kích thước cụm có tính thông tin (*informative cluster size*).

## 12. Chọn và ngẫu nhiên hóa các tổ chức trước khi chạy

Với những tổ chức có đặc tính nền rất khác nhau, ngẫu nhiên hóa nên được **thiết kế từ trước**, không chỉ chọn nửa đầu danh sách làm A.

### 12.1. Danh sách cụm và điều kiện đủ

Trước randomization, lập danh sách tổ chức:

- Đủ điều kiện về quy mô, khu vực, loại gói, lịch sử sử dụng và kết nối nền tảng.
- Còn hoạt động, không nằm trong chương trình can thiệp xung đột.
- `organization_id` duy nhất và cách xử lý **người thuộc nhiều tổ chức** được định nghĩa.
- Có thể bật/tắt tính năng thống nhất cho **toàn tổ chức**.
- Có thể thu thập **cùng KPI** ở tất cả tổ chức.

Không loại tổ chức sau khi randomize chỉ vì tỷ lệ hoạt động thấp hoặc quy mô giảm, trừ khi quy tắc đó đã được thiết kế và xử lý đúng trong phân tích.

### 12.2. Simple randomization ở cấp tổ chức

Với 12 tổ chức, chọn ngẫu nhiên **6 tổ chức làm B** từ 12; sáu còn lại là A. Cơ chế này cho xác suất gán như nhau đối với mọi tập gồm 6 tổ chức. Nó tạo **924 phân bổ có thể xảy ra**.

Không nên thao tác bằng cách sort tổ chức theo **tỷ lệ hoạt động sau khi thử** rồi chọn các tổ chức cao cho B. Đó là **gán theo outcome**, không phải randomization.

### 12.3. Stratified/blocked randomization

Nếu tổ chức rất khác nhau về **quy mô, loại khách, tỷ lệ hoạt động lịch sử, khu vực**, có thể chia khối theo các đặc tính **trước can thiệp** rồi randomize trong khối. Mục tiêu là cải thiện cân bằng và độ chính xác cho những yếu tố dự báo mạnh.

Ví dụ, chia tổ chức thành nhóm **nhỏ/vừa/lớn**, nhưng phải có **đủ tổ chức trong từng khối** để phân bổ A/B hợp lệ. Nếu ghép cặp theo tỷ lệ hoạt động lịch sử, có thể randomize **một tổ chức A và một tổ chức B trong mỗi cặp**.

**Quan trọng:** quy tắc phân tích và hoán vị phải **giữ đúng cấu trúc khối/cặp**, không dùng SE hay permutation của simple randomization như thể không có ghép cặp.

### 12.4. Đăng ký thiết kế trước

Cần ghi lại:

1. Danh sách tổ chức đủ điều kiện và lý do loại cụm.
2. Mã/hạt giống randomization hoặc bằng chứng hệ thống gán phiên bản.
3. Biến dùng tạo khối/cặp và tỷ lệ phân bổ.
4. Primary KPI, cửa sổ quan sát, estimand, đơn vị phân tích, guardrail.
5. Công thức hoặc thuật toán power, ICC và số cụm tối thiểu.
6. Phương pháp phân tích: tóm tắt cụm, hồi quy điều chỉnh hay randomization inference.
7. Quy tắc dừng, mất dữ liệu, xử lý tổ chức mới/gộp/tách và giao thoa.

Đăng ký thiết kế giúp tránh lựa chọn quy tắc phân tích sau khi nhìn kết quả, nhưng **không thay thế** việc kiểm tra chất lượng dữ liệu khi thử nghiệm chạy thật.

## 13. Python: dựng bảng 12 tổ chức và tính uplift đúng cấp

Các đoạn mã dưới đây sử dụng **NumPy, pandas và SciPy**. Chúng tự chứa và dùng **chính số lượng giả định** ở phần 6; có thể chạy lần lượt trong cùng phiên Python. Chúng **không** lấy dữ liệu nội bộ hoặc truy cập mạng.

### 13.1. Dựng bảng với một dòng trên một tổ chức

~~~python
import numpy as np
import pandas as pd

orgs = pd.DataFrame({
    "organization_id": [
        "A1", "A2", "A3", "A4", "A5", "A6",
        "B1", "B2", "B3", "B4", "B5", "B6",
    ],
    "treatment": [0] * 6 + [1] * 6,
    "eligible_users": [100] * 12,
    "active_users": [
        20, 24, 18, 22, 26, 20,
        27, 29, 22, 31, 30, 27,
    ],
})

# Grain phải là một dòng / một tổ chức.
assert len(orgs) == 12
assert orgs["organization_id"].is_unique
assert orgs["treatment"].isin([0, 1]).all()
assert (orgs["eligible_users"] > 0).all()
assert (orgs["active_users"] >= 0).all()
assert (orgs["active_users"] <= orgs["eligible_users"]).all()
assert orgs.groupby("treatment").size().to_dict() == {0: 6, 1: 6}

orgs["active_rate"] = (
    orgs["active_users"] / orgs["eligible_users"]
)

by_arm = orgs.groupby("treatment").agg(
    n_orgs=("organization_id", "nunique"),
    users=("eligible_users", "sum"),
    active=("active_users", "sum"),
    mean_org_rate=("active_rate", "mean"),
)
by_arm["user_weighted_rate"] = (
    by_arm["active"] / by_arm["users"]
)

assert by_arm.loc[0, "users"] == 600
assert by_arm.loc[1, "users"] == 600
assert by_arm.loc[0, "active"] == 130
assert by_arm.loc[1, "active"] == 166
assert np.isclose(by_arm.loc[0, "mean_org_rate"], 130 / 600)
assert np.isclose(by_arm.loc[1, "mean_org_rate"], 166 / 600)

diff_cluster = (
    by_arm.loc[1, "mean_org_rate"]
    - by_arm.loc[0, "mean_org_rate"]
)
relative_uplift = (
    by_arm.loc[1, "mean_org_rate"]
    / by_arm.loc[0, "mean_org_rate"] - 1
)

assert np.isclose(diff_cluster, 0.06)
assert np.isclose(relative_uplift, 166 / 130 - 1)
print(by_arm)
print("Difference in percentage points:", 100 * diff_cluster)
print("Relative uplift (%):", 100 * relative_uplift)
~~~

Chênh +6 điểm phần trăm ở đây cũng bằng chênh tỷ lệ theo người vì **mỗi cụm đúng 100 người**. Không dùng phép trùng nhau trong bảng này để kết luận mọi thiết kế có cụm sẽ cho kết quả giống nhau trên hai thang trọng số.

### 13.2. Sai số chuẩn theo tổ chức và khoảng t minh họa

~~~python
from scipy.stats import t as student_t

a_rates = orgs.loc[orgs["treatment"] == 0, "active_rate"].to_numpy()
b_rates = orgs.loc[orgs["treatment"] == 1, "active_rate"].to_numpy()

G_a, G_b = len(a_rates), len(b_rates)
assert (G_a, G_b) == (6, 6)

v_a = np.var(a_rates, ddof=1)  # Phương sai các tỷ lệ CỤM.
v_b = np.var(b_rates, ddof=1)
se = np.sqrt(v_a / G_a + v_b / G_b)

# Welch–Satterthwaite: minh họa bậc tự do cho hai nhóm cụm.
df_welch = (v_a / G_a + v_b / G_b) ** 2 / (
    (v_a / G_a) ** 2 / (G_a - 1)
    + (v_b / G_b) ** 2 / (G_b - 1)
)
crit = student_t.ppf(0.975, df=df_welch)
ci_cluster = diff_cluster + np.array([-1, 1]) * crit * se

assert np.isclose(v_a * 100**2, 8.6666666667)
assert np.isclose(v_b * 100**2, 10.2666666667)
assert np.isclose(se * 100, 1.7763883459)
assert 9.8 < df_welch < 10.1

print("SE difference (pp):", 100 * se)
print("Welch df:", df_welch)
print("Approx. 95% t CI (pp):", 100 * ci_cluster)
~~~

Đây là **xấp xỉ cấp cụm** trong ví dụ với **số cụm rất nhỏ**, không phải “bảo đảm CI 95% đúng trong mọi thiết kế”. Nếu tổ chức được **ghép cặp/stratify**, cách phân tích phải phản ánh ghép cặp/khối. Nếu kích thước cụm không bằng nhau, cần xác định estimand và phương pháp trọng số tương ứng.

## 14. Python: randomization inference với đúng 924 phân bổ

Trong mô hình **randomize hoàn toàn 6 trong 12 tổ chức** vào B, có thể liệt kê đầy đủ cách gán và tính p-value dưới **sharp null không có tác động cho bất cứ đơn vị nào**:

~~~python
from itertools import combinations
import numpy as np

rates = orgs["active_rate"].to_numpy()
G = len(rates)
n_treat = int(orgs["treatment"].sum())
observed_diff = float(diff_cluster)

all_diffs = []
for treat_positions in combinations(range(G), n_treat):
    assigned = np.zeros(G, dtype=bool)
    assigned[list(treat_positions)] = True
    d = rates[assigned].mean() - rates[~assigned].mean()
    all_diffs.append(d)

all_diffs = np.asarray(all_diffs)
randomization_p = np.mean(
    np.abs(all_diffs) >= abs(observed_diff) - 1e-12
)

assert len(all_diffs) == 924
assert np.isclose(observed_diff, 0.06)
assert np.isclose(randomization_p, 12 / 924)
assert 0 <= randomization_p <= 1

print("All allowed assignments:", len(all_diffs))
print("Extreme assignments:", int(round(
    randomization_p * len(all_diffs)
)))
print("Two-sided randomization p-value:", randomization_p)
~~~

Kết quả dự kiến là **12/924 ≈ 0,01299**. Không lấy p-value này làm xác suất một quyết định có lãi, hoặc coi nó là chứng minh giả định **không có spillover giữa các tổ chức**. Nếu cơ chế gán thật là **randomize trong từng cặp**, khối mã trên **không còn đúng**: phải hoán vị theo từng cặp.

## 15. Python: design effect và kích thước tổ chức không đều

### 15.1. Phép tính cỡ mẫu sơ bộ theo ICC

~~~python
import math
import numpy as np

individual_n_per_arm = 1000
mean_cluster_size = 50
icc = 0.05
cv_cluster_size = 0.50

de_equal = 1 + (mean_cluster_size - 1) * icc
de_unequal = 1 + (
    (1 + cv_cluster_size**2) * mean_cluster_size - 1
) * icc

approx_users_per_arm = math.ceil(individual_n_per_arm * de_equal)
approx_clusters_per_arm = math.ceil(
    approx_users_per_arm / mean_cluster_size
)

assert np.isclose(de_equal, 3.45)
assert np.isclose(de_unequal, 4.075)
assert approx_users_per_arm == 3450
assert approx_clusters_per_arm == 69

print({
    "design_effect_equal_clusters": de_equal,
    "design_effect_unequal_example": de_unequal,
    "users_per_arm_rough": approx_users_per_arm,
    "clusters_per_arm_rough": approx_clusters_per_arm,
})
~~~

Chương trình này **không** tự ước lượng ICC hay tính power chính thức. Nó minh họa ảnh hưởng của ICC và CV trên một công thức xấp xỉ. Muốn triển khai thật phải mô phỏng/thiết kế đúng **số cụm, kích thước cụm, baseline, effect size và phương pháp phân tích**.

### 15.2. Cluster-average khác individual-average

~~~python
unequal = pd.DataFrame({
    "organization_id": ["A_small", "A_large", "B_small", "B_large"],
    "treatment": [0, 0, 1, 1],
    "users": [50, 500, 50, 500],
    "active": [5, 100, 15, 100],
})
unequal["rate"] = unequal["active"] / unequal["users"]

cluster_means = unequal.groupby("treatment")["rate"].mean()
group_totals = unequal.groupby("treatment")[["users", "active"]].sum()
user_means = group_totals["active"] / group_totals["users"]

delta_cluster = cluster_means.loc[1] - cluster_means.loc[0]
delta_user = user_means.loc[1] - user_means.loc[0]

assert np.isclose(cluster_means.loc[0], 0.15)
assert np.isclose(cluster_means.loc[1], 0.25)
assert np.isclose(delta_cluster, 0.10)
assert np.isclose(user_means.loc[0], 105 / 550)
assert np.isclose(user_means.loc[1], 115 / 550)
assert np.isclose(delta_user, 10 / 550)

print("Cluster-average difference (pp):", 100 * delta_cluster)
print("Individual-weighted difference (pp):", 100 * delta_user)
~~~

**Hai cụm mỗi nhánh không đủ để rút kết luận tổng quát ở ví dụ này.** Đoạn mã chỉ chứng minh cùng bảng có thể cho **+10 điểm phần trăm** khi mỗi cụm có trọng số bằng nhau và **+1,82 điểm phần trăm** khi mỗi người có trọng số bằng nhau.

## 16. Những kiểm tra dữ liệu đặc thù thử nghiệm theo tổ chức

Trước khi tính uplift, cần đối soát:

| Kiểm tra | Câu hỏi | Rủi ro nếu thất bại |
| --- | --- | --- |
| **Khóa tổ chức** | Mọi thành viên của một tổ chức nhận cùng biến thể? | Một cụm bị pha trộn A/B, hiệu ứng lan truyền trong cụm không còn đúng thiết kế. |
| **Một người nhiều tổ chức** | Người có thể thấy B ở tổ chức này và A ở tổ chức khác? | Spillover **giữa các cụm**, vi phạm partial interference. |
| **Cohort baseline** | Danh sách người đủ điều kiện được khóa trước khi phân bổ? | Chọn mẫu sau can thiệp, thay đổi mẫu số và selection bias. |
| **Biến nền** | Kích thước, mức hoạt động lịch sử, khu vực và gói dịch vụ có cân bằng hợp lý? | Bất định cao, nguy cơ trộn khác biệt nền; cần xem theo cơ chế randomize. |
| **Số cụm A/B** | Có đúng số tổ chức dự kiến, không bị gán lại hoặc loại sau khi thấy outcome? | Phân bổ không hợp lệ, sai số chuẩn sai. |
| **Kích thước cụm** | Có tổ chức rất lớn ảnh hưởng mạnh tới ước lượng theo người? | Trọng số và độ nhạy không phù hợp estimand. |
| **Đo KPI** | Mỗi người có đủ 14 ngày, event hoạt động đo thống nhất? | Khác thời lượng theo dõi, missingness và tracking bias. |
| **Tương tác liên cụm** | Có dùng chung quản trị viên, cộng đồng hoặc hệ thống? | Partial interference có thể sai. |
| **Thời gian** | Tổ chức rollout cùng mốc hay có lịch phát hành lệch? | Hiệu ứng lẫn mùa vụ và thay đổi sản phẩm đồng thời. |
| **Guardrail** | Chất lượng cộng tác, lỗi hệ thống, ticket, churn có xấu đi? | Không thể khuyến nghị theo active rate đơn lẻ. |

### 16.1. SRM cần được hiểu theo đơn vị gán

Nếu dự kiến **6 tổ chức A và 6 tổ chức B**, kiểm tra số **tổ chức** gán có đúng cơ chế hay không. Với kích thước cụm khác nhau, tổng **người dùng A/B không nhất thiết bằng nhau dù randomization hoàn toàn chính xác** ở cấp tổ chức.

Không dùng chi-square phân bổ 50:50 trên từng **người dùng** rồi kết luận “SRM do hệ thống lỗi” khi thực chất 6 tổ chức bên B có nhiều người hơn 6 tổ chức bên A. Cần kiểm tra **đơn vị randomization**, danh sách cụm và các giới hạn phân bổ đã chốt.

### 16.2. Thay đổi thành viên sau phân bổ

Nếu tổ chức B tăng tỷ lệ mời thêm người mới và dashboard chỉ tính những người đang là thành viên tại ngày đọc kết quả, điều đó có thể:

- Là một **tác động thật của can thiệp lên quy mô tổ chức**.
- Hoặc tạo thay đổi **mẫu số của KPI**, dẫn đến tỷ lệ hoạt động khác theo cách khó so sánh.

Để ước lượng tác động trên người dùng baseline, nên **khóa cohort trước khi phân bổ** và theo dõi cohort này. Nếu muốn đánh giá **growth hoặc retention của tất cả thành viên mới**, cần định nghĩa một KPI/estimand khác, không dùng cùng tỷ lệ mà thiếu giải thích.

## 17. Phân tích hồi quy, điều chỉnh baseline và ít cụm

Với nhiều tổ chức và các biến baseline đo trước, có thể dùng **hồi quy ở cấp cụm** hoặc **mô hình cấp người có phương sai điều chỉnh theo tổ chức**, tùy estimand và số cụm:

\[
\bar Y_g=\alpha+\tau Z_g+\gamma^\top X_g+\varepsilon_g,
\]

trong đó \(X_g\) là biến nền của tổ chức **trước thử nghiệm**. Hệ số \(\tau\) có thể hữu ích khi mô hình và cách lấy trọng số phù hợp.

Một dạng cấp người:

\[
E[Y_{ig}\mid Z_g,X_{ig},W_g]
=h(\beta_0+\beta_1Z_g+\cdots),
\]

với \(h\) là hàm liên kết hoặc dạng dự đoán phù hợp cho KPI. Dù có 1.200 dòng người, **SE/CI vẫn phải phản ánh randomization theo tổ chức**; không được dùng SE Bernoulli độc lập ngây thơ.

### 17.1. Vì sao “cluster-robust SE” không là phép cứu mọi trường hợp?

Cluster-robust SE kiểu sandwich thường có xấp xỉ theo **nhiều cụm**. Với chỉ **6 cụm một nhóm**, ước lượng phương sai có thể thiếu ổn định. Cần xem:

- Hiệu chỉnh số cụm và bậc tự do phù hợp.
- Phương án phân tích tóm tắt theo cụm.
- Randomization inference đúng cách gán.
- Độ nhạy khi loại từng tổ chức và phân bố tổ chức cực đoan.

Nếu số cụm rất nhỏ, không nên khẳng định “đã xử lý cụm” chỉ vì một hàm phần mềm nhận `groups=organization_id`.

### 17.2. Vì sao điều chỉnh baseline có thể giúp?

Nếu tỷ lệ hoạt động lịch sử theo tổ chức dự đoán mạnh tỷ lệ 14 ngày, đưa biến lịch sử **trước can thiệp** vào phân tích (được lên kế hoạch trước) có thể giảm phương sai. Phân tầng hoặc ghép cặp ngay từ khâu randomization cũng có thể cải thiện cân bằng.

Nhưng điều chỉnh quá nhiều biến khi chỉ có 12 tổ chức có nguy cơ **overfit**, và thêm biến **bị ảnh hưởng bởi B** có thể thay đổi estimand hoặc tạo thiên lệch. Cần ưu tiên một số ít biến nền quan trọng đã có lập luận.

## 18. Khi nào nên dùng thiết kế khác?

Ngẫu nhiên hóa theo tổ chức không phải phương án tối ưu trong mọi trường hợp.

### 18.1. Nếu tính năng thực sự cá nhân và không lan truyền

Có thể randomize theo người dùng để tăng hiệu quả thông tin, nếu can thiệp không làm thay đổi trải nghiệm của đồng nghiệp. Vẫn cần theo dõi cấu trúc cụm cho chất lượng dữ liệu và phương sai khi phù hợp.

### 18.2. Nếu can thiệp lan truyền qua nhiều tổ chức

Có thể cân nhắc:

- **Cụm lớn hơn** theo nhóm doanh nghiệp chung, mạng đối tác hoặc vùng địa lý.
- **Graph cluster randomization** để giảm đường tương tác cắt qua ranh giới A/B.
- **Thiết kế saturation/partial-population** nếu muốn ước lượng riêng hiệu ứng trực tiếp và lan truyền; cần nhiều mức độ bao phủ và giả định rõ.
- **Randomize theo thị trường/khu vực** khi hiệu ứng gây thay đổi cân bằng chung của hệ thống.

Những lựa chọn này làm bài toán power và phân tích phức tạp hơn. **Không thể đồng thời hứa loại hết interference và giữ cỡ mẫu rẻ như user-level randomization** nếu cơ chế thực sự có lan truyền mạnh.

### 18.3. Nếu số tổ chức ít và không thể mở rộng

Có thể:

- Thay đổi **mục tiêu** từ khẳng định tác động nhỏ sang thăm dò khả thi hoặc đo tác động lớn.
- Thu thập baseline nhiều thời điểm để tăng khả năng điều chỉnh, **không coi nhiều thời điểm là nhiều cụm độc lập**.
- Xem thiết kế **switchback/time-based** khi hiệu ứng không có carryover lớn và phù hợp vận hành; cần điều chỉnh chu kỳ thời gian, autocorrelation và washout.
- Xem xét rollout theo giai đoạn và phương pháp phù hợp, nhưng không dùng trước–sau đơn giản để thay ngẫu nhiên hóa mà bỏ qua xu hướng.

Nếu không đủ cụm để đạt power cần thiết, báo **giới hạn khả thi**. Không giải quyết vấn đề bằng cách gọi thêm phiên/thiết bị là “người tham gia độc lập”.

## 19. Mẫu kế hoạch nghiên cứu cấp tổ chức

| Thành phần | Quyết định trước thử nghiệm |
| --- | --- |
| **Câu hỏi** | Bật bảng lịch chung cho toàn tổ chức có tăng tỷ lệ người hoạt động 14 ngày không? |
| **Cơ chế lan truyền** | Người dùng trong cùng tổ chức chia sẻ lịch, thông báo và quy trình làm việc. |
| **Đơn vị randomize** | **organization_id** với quy tắc thành viên đa tổ chức được xác định. |
| **Giả định interference** | Có thể trong tổ chức, **không có giữa tổ chức** hoặc có kế hoạch đo/giảm lan truyền liên cụm. |
| **Quần thể** | Thành viên đủ điều kiện của các tổ chức đã khóa tại baseline. |
| **KPI chính** | Có hoạt động ít nhất một lần trong 14 ngày, một giá trị 0/1 mỗi thành viên. |
| **Estimand** | Hiệu ứng chính sách toàn tổ chức, xác định **trọng số theo tổ chức hay theo người**. |
| **Thiết kế gán** | Randomize hoàn toàn 50:50 theo tổ chức, hoặc theo khối/cặp nếu đã định trước. |
| **Power** | Chọn MDE, baseline, alpha, số cụm, kích thước cụm, ICC và phân bố kích thước. |
| **Phân tích** | Chênh trung bình theo tổ chức; phương sai/suy luận đúng cấp và đúng cách randomize. |
| **QA** | Tính toàn vẹn assignment, đa tổ chức, tracking, thiếu 14 ngày, số cụm/nhánh. |
| **Guardrail** | Churn, lỗi hệ thống, thông báo quá mức, phản hồi tiêu cực, tải dịch vụ. |
| **Quy tắc dừng** | Nghiệm thu cửa sổ 14 ngày của cohort cuối, cố định ngưỡng và phương pháp đọc. |

### 19.1. Một báo cáo đúng phạm vi với bảng 12 tổ chức

> Trong dữ liệu giả định gồm **12 tổ chức** được gán ngẫu nhiên theo cụm (6 A, 6 B), mỗi tổ chức có **100 người đủ điều kiện**. Tỷ lệ người dùng hoạt động ít nhất một lần sau 14 ngày là **130/600 = 21,67%** ở A và **166/600 = 27,67%** ở B, chênh lệch **+6,00 điểm phần trăm** hay **+27,69% tương đối** so với A. Phân tích sơ bộ trên tỷ lệ từng tổ chức có SE chênh lệch khoảng **1,78 điểm phần trăm**; phép hoán vị hai phía theo đúng thiết kế chọn 6 trong 12 cụm cho **p ≈ 0,013** dưới sharp null không có tác động. Vì chỉ có **6 tổ chức mỗi nhánh**, kết luận về độ chính xác và khả năng tổng quát hóa còn nhạy với từng tổ chức; cần kiểm tra randomization, thành viên nhiều tổ chức, partial interference, lịch rollout và guardrail trước khi quyết định mở rộng.

**Không viết:** “Có 1.200 mẫu độc lập; B tăng hoạt động 6 điểm phần trăm với độ chính xác của 600 Bernoulli mỗi nhóm, nên sản phẩm chắc chắn hiệu quả cho mọi tổ chức”.

## 20. Những sai lầm thường gặp

1. **Chia người trong cùng tổ chức A/B khi tính năng tạo tương tác nội bộ.** Có thể làm đối chứng tiếp xúc cơ chế mới và đổi estimand.
2. **Randomize tổ chức nhưng dùng SE độc lập theo người.** Số 1.200 người không thay thế số **12 tổ chức được gán**.
3. **Coi ICC và interference là một.** ICC mô tả tương quan, interference mô tả kết quả phụ thuộc phân bổ của người khác.
4. **Giả định có tổ chức thì partial interference đương nhiên đúng.** Người đa tổ chức và mạng liên thông có thể lan truyền giữa cụm.
5. **Gộp tỷ lệ theo người và gọi là hiệu ứng tổ chức điển hình.** Khi cụm khác kích thước, cần chốt estimand/trọng số.
6. **Bỏ tổ chức sau randomization vì kết quả thấp.** Có thể tạo thiên lệch và làm sai cơ chế randomize.
7. **Dùng số thành viên sau can thiệp làm mẫu số mà không xét thay đổi cohort.** Can thiệp có thể ảnh hưởng việc gia nhập/rời tổ chức.
8. **Ước lượng ICC từ rất ít cụm rồi coi là chính xác.** Phải xem nguồn lịch sử, thang đo và độ nhạy.
9. **Nhân design effect rồi coi là đã hoàn thành tính power.** Còn số cụm, bậc tự do, CV và phân tích cuối cùng.
10. **Dùng permutation trên 924 cách trong khi thực tế gán theo cặp.** Sai không gian ngẫu nhiên hóa.
11. **Gọi p-value hoán vị là xác suất giả thuyết tác động bằng 0.** P-value không có diễn giải đó.
12. **Tưởng thêm một triệu event sẽ bù được thiếu tổ chức.** Event trong cùng cụm không tạo cụm độc lập mới.
13. **Thêm mọi biến sau rollout vào hồi quy.** Có thể điều chỉnh mediator hoặc thay đổi estimand.
14. **SRM theo số người là lỗi mặc định khi randomize tổ chức khác quy mô.** Cần so theo cấp gán và cơ chế dự kiến.
15. **Một phân tích có p nhỏ ⇒ có thể rollout tất cả tổ chức.** Cần kiểm tra effect heterogeneity, rủi ro, chi phí và khả năng tổng quát hóa.

## 21. Bài tập vận dụng

**Bài 1–11** sử dụng **12 tổ chức của phần 6**. **Bài 12–16** là tình huống thiết kế độc lập; không cộng số người của các tình huống khác với bảng 12 tổ chức.

1. Khi một người B tạo lịch làm đồng nghiệp A truy cập ứng dụng, hiện tượng đó thuộc **interference hay chỉ là tương quan ICC**? Tại sao user-level randomization có thể không phù hợp?
2. Trong ví dụ chính, **đơn vị randomization**, **đơn vị đo kết quả** và **số đơn vị randomization ở mỗi nhánh** là gì?
3. Tính tỷ lệ hoạt động A và B từ tổng số người hoạt động/tổng số người đủ điều kiện, chênh theo điểm phần trăm và uplift tương đối.
4. Vì sao trung bình tỷ lệ theo tổ chức trùng tỷ lệ gộp theo người trong bảng 12 tổ chức? Khi nào hai cách có thể khác?
5. Viết công thức sai số chuẩn theo phương sai **tỷ lệ của các tổ chức**. Với \(s_A^2=8,6667\) và \(s_B^2=10,2667\) trên đơn vị điểm phần trăm bình phương, \(G_A=G_B=6\), tính SE.
6. Với chênh +6 điểm phần trăm và SE khoảng 1,776, thống kê t xấp xỉ bằng bao nhiêu? Có được tuyên bố CI cấp người như có 600 quan sát độc lập mỗi nhánh không?
7. Nếu randomize hoàn toàn 6 trong 12 tổ chức, có bao nhiêu phân bổ hợp lệ? Khi có 12 phân bổ cực đoan bằng hoặc hơn quan sát, p-value hai phía dưới sharp null là bao nhiêu?
8. Nếu thay thiết kế bằng **6 cặp tổ chức**, mỗi cặp một A/một B, số phân bổ hợp lệ là bao nhiêu? Có thể giữ nguyên phép hoán vị 924 cách không?
9. Phân biệt **hiệu ứng của chính sách áp dụng cho toàn tổ chức** với hiệu ứng **trực tiếp của người được gán B** khi đồng nghiệp có thể tác động qua lại.
10. Nêu hai con đường khiến partial interference sai trong sản phẩm đa tổ chức.
11. Mô tả ba kiểm tra QA cần thực hiện trước khi báo kết quả về uplift.
12. Với \(m=50,\rho=0,05\), tính design effect và số người “tương đương độc lập” khi đã đo 1.000 người.
13. Nếu tính power theo người độc lập cần 1.000/nhánh, dùng cùng \(m,\rho\), dự trù sơ bộ bao nhiêu người và bao nhiêu tổ chức mỗi nhánh? Vì sao chưa phải kế hoạch power cuối cùng?
14. Trong ví dụ **bốn tổ chức kích thước không đều** ở mục 11, tính chênh lệch tỷ lệ theo tổ chức và theo người. Vì sao hai số khác nhau?
15. Nếu \(CV\) kích thước cụm là 0,5, \(\bar m=50\), \(\rho=0,05\), tính design effect xấp xỉ có xét CV.
16. Nếu chỉ có **12 tổ chức nhưng 20.000 người**, liệu số người lớn tự làm phép kiểm định tổ chức đáng tin hơn nhiều không? Nên cân nhắc thiết kế/diễn giải thế nào?
17. Viết đoạn kết luận cho quản lý gồm **đơn vị gán, chênh lệch tỷ lệ, bất định ở cấp cụm, điều kiện partial interference và bước nghiên cứu tiếp theo**.

### Tự đối chiếu

1. Đây là **interference/spillover** vì kết quả của người A phụ thuộc vào can thiệp của đồng nghiệp B. ICC chỉ đo mức tương quan, không định nghĩa đường tác động giữa phân bổ và outcome.
2. Randomization ở **tổ chức**, outcome đo ở **người dùng**, có **6 tổ chức mỗi nhánh** (12 tổ chức tổng), không phải 600 đơn vị randomize mỗi nhánh.
3. A **130/600 ≈ 21,67%**, B **166/600 ≈ 27,67%**; chênh **+6,00 điểm phần trăm**. Relative uplift \((166/600)/(130/600)-1=166/130-1\approx\mathbf{+27,69\%}\).
4. Mỗi tổ chức đều có **100 người** nên trung bình tỷ lệ tổ chức bằng tỷ lệ gộp theo người. Nếu kích thước khác nhau, trung bình cụm trọng số bằng nhau khác trung bình theo người trọng số \(n_g\).
5. \(SE=\sqrt{s_A^2/6+s_B^2/6}=\sqrt{8,6667/6+10,2667/6}\approx\mathbf{1,7764}\) điểm phần trăm.
6. \(t\approx6/1,7764=\mathbf{3,38}\). Không: người trong cùng tổ chức có phụ thuộc/cùng một assignment; SE phải xét **cụm**.
7. \(\binom{12}{6}=\mathbf{924}\); \(p=12/924\approx\mathbf{0,01299}\) theo thống kê hoán vị hai phía dưới **sharp null** và cơ chế phân bổ hoàn toàn.
8. Có \(2^6=\mathbf{64}\) cấu hình; **không** dùng 924 vì phải giữ cấu trúc mỗi cặp có một A, một B.
9. Chính sách toàn tổ chức gồm **hiệu ứng trực tiếp và lan truyền nội bộ** trong bối cảnh tất cả thành viên cùng nhận A hoặc B; nó không tự tách riêng hiệu ứng trực tiếp khi cá nhân được B và đồng nghiệp có thể được A.
10. Ví dụ: người tham gia **nhiều workspace** mang trải nghiệm giữa cụm; các tổ chức chia sẻ **đội quản trị/kênh giao tiếp**, hoặc thay đổi tải/giá ở toàn nền tảng.
11. Ví dụ: kiểm tra **mọi thành viên trong tổ chức có cùng phiên bản**, **cohort baseline và 14 ngày đầy đủ**, **tổ chức không bị thiếu/gán lại**, **người đa tổ chức**, và các **guardrail**.
12. \(DE=1+(50-1)(0,05)=\mathbf{3,45}\); 1.000 người có số “tương đương độc lập” gần **1.000/3,45 ≈ 290** theo xấp xỉ.
13. Dự trù \(1.000\times3,45=\mathbf{3.450}\) người/nhánh; với 50 người/tổ chức là **69 tổ chức/nhánh**. Cần phân tích power theo số cụm, bậc tự do, ICC bất định, phân bố kích thước và cách kiểm định thật.
14. Trung bình tổ chức A \(=(10+20)/2=15\%\), B \(=(30+20)/2=25\%\), chênh **+10 điểm phần trăm**. Theo người A \(=105/550\approx19,09\%\), B \(=115/550\approx20,91\%\), chênh **+1,82 điểm phần trăm**.
15. \(DE\approx1+[(1+0,5^2)50-1](0,05)=1+(61,5)(0,05)=\mathbf{4,075}\).
16. Không: thêm người trong cùng tổ chức giúp đo trung bình từng tổ chức nhưng vẫn chỉ có **12 đơn vị gán**. Cần tăng số tổ chức nếu có thể, dùng phân khối/ghép cặp và phương pháp phù hợp ít cụm, cân nhắc power khả thi và không kết luận quá mức.
17. Ví dụ: “Thử nghiệm giả định gán **12 tổ chức** (6 A, 6 B), mỗi tổ chức 100 người, cho tỷ lệ hoạt động **21,67%** ở A và **27,67%** ở B, chênh **+6 điểm phần trăm**. Sai số chuẩn xấp xỉ theo tỷ lệ **tổ chức** là **1,78 điểm phần trăm**, khác với cách coi 1.200 người độc lập. Cần xác minh **không có lan truyền giữa tổ chức**, thành viên đa workspace, tính toàn vẹn phân bổ, mức hoạt động baseline và guardrail; do số cụm ít, kết luận nên được coi là **bằng chứng thử nghiệm ban đầu** và cần kiểm chứng tính tổng quát hóa trước rollout.”

## Ghi nhớ

**Nếu người dùng trong cùng tổ chức ảnh hưởng lẫn nhau, hãy chọn đơn vị ngẫu nhiên hóa theo cơ chế lan truyền của sản phẩm, không theo số dòng dữ liệu thuận tiện.** Ngẫu nhiên hóa **cả tổ chức** có thể giữ tương tác nội bộ trong cùng chính sách và làm rõ **hiệu ứng của chính sách áp dụng cho toàn tổ chức**, nhưng chỉ có giá trị khi xem xét **spillover giữa tổ chức và giả định partial interference**. Phân biệt **cluster-average** với **individual-average**, tính bất định theo **đơn vị được gán**, và lập kế hoạch power theo **số cụm, ICC, kích thước cụm và mức biến thiên giữa tổ chức**. Một báo cáo tốt nêu rõ **đơn vị randomization, estimand, uplift, CI/phép hoán vị phù hợp, giới hạn ít cụm, chất lượng dữ liệu và điều kiện áp dụng**, trước khi đề xuất triển khai rộng.
