# Covariance, Pearson correlation và Spearman correlation

Trong một phân tích về nền tảng cho thuê, nhóm sản phẩm nhận thấy: người dùng có **nhiều lượt xem chi tiết tài sản** thường có **giá trị yêu cầu thuê cao hơn**. Có thể mô tả quan hệ này bằng một con số không? Khi nào nên tính **covariance (hiệp phương sai)**, khi nào dùng **Pearson correlation (tương quan Pearson)** và khi nào dùng **Spearman correlation (tương quan Spearman)**?

Ba thước đo đều liên quan đến sự biến động đồng thời của hai biến số, nhưng **không trả lời hoàn toàn cùng một câu hỏi**:

- **Covariance** cho biết hai biến có xu hướng lệch khỏi trung bình **cùng chiều hay ngược chiều**, nhưng phụ thuộc đơn vị đo.
- **Pearson correlation** chuẩn hóa covariance, mô tả **mức độ liên hệ tuyến tính** trên thang từ −1 đến +1.
- **Spearman correlation** tính tương quan Pearson **trên thứ hạng**, mô tả **mức độ liên hệ đơn điệu** (*monotonic*), hữu ích khi quan hệ tăng/giảm không nhất thiết theo đường thẳng.

Trong module **DATA_ANALYTICS**, đây là các công cụ thống kê mô tả cơ bản giúp chuyển câu hỏi kinh doanh thành bước khám phá dữ liệu bằng Python hoặc R. Chúng có thể hỗ trợ hình thành giả thuyết cho kiểm định, phân tích thử nghiệm, phân khúc và dự báo; **không tự chứng minh quan hệ nhân quả** hoặc bảo đảm một biến có giá trị dự báo ngoài mẫu.

Sau bài học, người học có thể:

1. Tính và diễn giải covariance, Pearson r và Spearman rho từ một tập dữ liệu nhỏ.
2. Hiểu sự khác biệt giữa covariance mẫu và covariance tổng thể; biết khi nào tương quan không xác định.
3. Chọn thước đo phù hợp với câu hỏi: đồng biến có đơn vị, quan hệ tuyến tính hay quan hệ đơn điệu.
4. Dùng bảng số và biểu đồ phát hiện điểm ngoại lệ, dạng cong, dữ liệu thiếu, nhóm có hành vi khác nhau.
5. Tính các thước đo bằng pandas và R với quy tắc xử lý dữ liệu rõ ràng.
6. Trình bày kết quả cho người ra quyết định cùng với đơn vị quan sát, cỡ mẫu, giới hạn và bước kiểm chứng tiếp theo.

## 1. Đặt đúng câu hỏi trước khi tính một hệ số

Giả sử mỗi dòng của bảng là **một người dùng**, đã được chọn theo quần thể và kỳ quan sát nhất quán. Các biến:

- **X:** Số lượt xem chi tiết tài sản trong 7 ngày đầu kể từ khi đăng ký.
- **Y:** Tổng giá trị giao dịch hợp lệ trong 30 ngày đầu, tính theo triệu đồng.
- **Z:** Phân khúc khách hàng hoặc nguồn tiếp cận được xác định tại thời điểm phù hợp.

Có ít nhất bốn câu hỏi khác nhau:

| Câu hỏi | Phương pháp khám phá phù hợp | Điều chưa thể kết luận |
| --- | --- | --- |
| Khi X vượt trung bình, Y thường vượt hay dưới trung bình? | Covariance | Mức độ mạnh yếu có thể so sánh giữa đơn vị khác nhau |
| Các điểm (X, Y) có nằm gần một đường thẳng tăng/giảm? | Pearson r + scatter plot | Tăng X sẽ gây ra tăng Y |
| Người có thứ hạng X cao thường có thứ hạng Y cao? | Spearman rho + scatter plot | Quan hệ tuyến tính hoặc độ tăng Y trên mỗi đơn vị X |
| Quan hệ có giống nhau ở khách mới, quay lại, theo khu vực? | Hệ số theo phân khúc + cơ cấu và biểu đồ từng nhóm | Đã kiểm soát hết yếu tố gây nhiễu |

**Đơn vị quan sát phải được chốt trước.** Nếu một khách có nhiều giao dịch nhưng mỗi dòng là một giao dịch, Pearson giữa “lượt xem của khách” và “giá trị giao dịch” có thể lặp lại cùng X nhiều lần. Hệ số ấy **không tương đương** với Pearson ở cấp một dòng mỗi khách. Không thể sửa vấn đề đơn vị chỉ bằng đổi hàm tính tương quan.

Cần phân biệt kết quả **mô tả trên tập đang có** với kết luận về quần thể rộng hơn, thời kỳ tương lai hoặc tác động của can thiệp.

## 2. Hiệp phương sai (covariance): hai biến lệch trung bình cùng chiều?

Cho n cặp quan sát \((x_i,y_i)\), có cùng đơn vị quan sát và không thiếu giá trị trong các cặp dùng để tính.

**Covariance tổng thể**, khi n giá trị là toàn bộ tổng thể cần mô tả:

\[
\operatorname{Cov}_{pop}(X,Y)
=\frac{1}{n}\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y}).
\]

**Covariance mẫu**, với n từ 2 trở lên, dùng mẫu số n−1:

\[
s_{xy}=\frac{1}{n-1}\sum_{i=1}^{n}
(x_i-\bar{x})(y_i-\bar{y}).
\]

Trong công thức của tổng thể hữu hạn ở trên, \(\bar{x},\bar{y}\) là trung bình của toàn bộ n phần tử. Trong công thức mẫu, chúng là trung bình mẫu. Khi muốn ước lượng covariance của một quần thể từ mẫu độc lập cùng phân bố với các giả định thích hợp, dạng dùng n−1 là quy ước thống kê phổ biến.

### Đọc dấu hiệp phương sai

| Giá trị | Diễn giải mô tả |
| --- | --- |
| **Dương** | Các quan sát có X cao hơn trung bình thường đi với Y cao hơn trung bình; hoặc cả hai cùng thấp |
| **Âm** | X cao hơn trung bình thường đi với Y thấp hơn trung bình, và ngược lại |
| **Gần 0** | Không có nhiều xu hướng đồng biến tuyến tính theo tổng tích độ lệch; vẫn có thể tồn tại dạng quan hệ khác |

Hiệp phương sai được đo theo **tích đơn vị của X và Y**. Nếu X là lượt xem và Y là triệu đồng, đơn vị covariance là **lượt xem × triệu đồng**. Nếu đổi triệu đồng thành đồng, độ lớn covariance sẽ tăng một triệu lần dù quan hệ giữa những người dùng không đổi.

Do đó:

- Không so sánh trực tiếp covariance = 4 của một cặp biến với covariance = 100 của cặp biến khác để nói cặp nào “liên hệ mạnh hơn”.
- Hiệp phương sai phụ thuộc vào độ phân tán của từng biến và đơn vị đo.
- Covariance không có giới hạn cố định như [−1, 1].
- Covariance của X với chính nó là **variance**: \(\operatorname{Cov}(X,X)=\operatorname{Var}(X)\), khi cùng định nghĩa mẫu/tổng thể.

## 3. Tính covariance bằng tay: bộ dữ liệu 5 quan sát

Đây là **dữ liệu giả định cho học tập**, không phải dữ liệu thực của doanh nghiệp. Giả sử X và Y đều là đại lượng số đã đo bằng đơn vị thống nhất:

| ID | X | Y |
| --- | ---: | ---: |
| U1 | 1 | 2 |
| U2 | 2 | 5 |
| U3 | 3 | 3 |
| U4 | 4 | 4 |
| U5 | 5 | 10 |

Trung bình:

\[
\bar{x}=(1+2+3+4+5)/5=3,
\qquad
\bar{y}=(2+5+3+4+10)/5=4{,}8.
\]

Bảng tính trung gian:

| ID | \(x_i-\bar{x}\) | \(y_i-\bar{y}\) | Tích độ lệch | Bình phương lệch X | Bình phương lệch Y |
| --- | ---: | ---: | ---: | ---: | ---: |
| U1 | −2 | −2,8 | 5,6 | 4 | 7,84 |
| U2 | −1 | 0,2 | −0,2 | 1 | 0,04 |
| U3 | 0 | −1,8 | 0 | 0 | 3,24 |
| U4 | 1 | −0,8 | −0,8 | 1 | 0,64 |
| U5 | 2 | 5,2 | 10,4 | 4 | 27,04 |
| **Tổng** | **0** | **0** | **15,0** | **10** | **38,80** |

Hiệp phương sai **mẫu**:

\[
s_{xy}=\frac{15}{5-1}=\boxed{3{,}75}.
\]

Hiệp phương sai nếu coi năm quan sát là **toàn bộ tổng thể hữu hạn** đang mô tả:

\[
\operatorname{Cov}_{pop}(X,Y)=\frac{15}{5}=\boxed{3{,}00}.
\]

Hai số khác nhau vì mẫu số khác nhau, không phải công thức nào bị lỗi. Khi báo cáo cho đồng nghiệp, cần nêu rõ **mẫu** hay **tổng thể**, cùng cách lọc cặp quan sát.

### Vì sao hiệp phương sai dương?

U1 có X và Y đều thấp hơn trung bình, nên tích hai độ lệch **dương**. U5 có cả X và Y cao hơn trung bình, tích cũng **dương**. U2 và U4 lệch ngược chiều nên tích âm; tổng các tích vẫn **+15**, tức dữ liệu có xu hướng đồng biến.

Đây là cách hiểu trực giác: hiệp phương sai cộng các lần “cùng chiều” và “ngược chiều” theo mức độ lệch, nhưng giá trị tuyệt đối của nó chưa được chuẩn hóa để so sánh.

## 4. Pearson correlation: chuẩn hóa covariance để đo liên hệ tuyến tính

Hệ số tương quan Pearson của mẫu thường được viết:

\[
r_{xy}=\frac{s_{xy}}{s_xs_y}
=\frac{\sum_i(x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_i(x_i-\bar{x})^2}\sqrt{\sum_i(y_i-\bar{y})^2}}.
\]

Trong đó \(s_x,s_y\) là **độ lệch chuẩn mẫu**. Khi dùng cùng tập quan sát và nhất quán định nghĩa, các mẫu số n−1 ở covariance và độ lệch chuẩn sẽ triệt tiêu trong biểu thức thứ hai.

Pearson r nằm trong **[−1, 1]** khi được xác định:

- **r = +1:** Mọi điểm nằm chính xác trên một đường thẳng có độ dốc dương.
- **r = −1:** Mọi điểm nằm chính xác trên một đường thẳng có độ dốc âm.
- **r gần 0:** Ít có liên hệ **tuyến tính** trong tập đang xét; không loại trừ quan hệ phi tuyến.
- **r âm:** Khi X lớn hơn, Y thường nhỏ hơn theo khuynh hướng tuyến tính, không phải mọi quan sát bắt buộc đều tuân theo.
- **r dương:** Khi X lớn hơn, Y thường lớn hơn theo khuynh hướng tuyến tính, không phải cứ tăng X sẽ làm Y tăng.

### 4.1. Tính Pearson cho bộ dữ liệu phần 3

Từ bảng trung gian:

\[
\sum (x_i-\bar{x})(y_i-\bar{y})=15,
\]

\[
\sum (x_i-\bar{x})^2=10,\quad
\sum (y_i-\bar{y})^2=38{,}8.
\]

Vậy:

\[
r_{xy}=\frac{15}{\sqrt{10\times38{,}8}}
=\frac{15}{\sqrt{388}}
\approx\boxed{0{,}7615}.
\]

Có thể tính qua độ lệch chuẩn mẫu để đối chiếu:

\[
s_x=\sqrt{10/4}=\sqrt{2{,}5}\approx1{,}5811,
\quad
s_y=\sqrt{38{,}8/4}=\sqrt{9{,}7}\approx3{,}1145.
\]

\[
r_{xy}=\frac{3{,}75}{s_xs_y}\approx0{,}7615.
\]

Kết quả mô tả **mối liên hệ tuyến tính dương** trong năm quan sát. Nó không chứng minh một mô hình dự báo tốt, không xác định độ dốc hồi quy trực tiếp, và không phải bằng chứng rằng tăng lượt xem sẽ làm tăng giá trị giao dịch.

### 4.2. Khác biệt giữa độ dốc và tương quan

Trong hồi quy tuyến tính đơn có hệ số chặn, độ dốc OLS có thể viết:

\[
\hat{\beta}_1=r_{xy}\frac{s_y}{s_x},
\]

khi cả hai độ lệch chuẩn đều khác 0. Với dữ liệu trên:

\[
\hat{\beta}_1=0{,}7615\times\frac{3{,}1145}{1{,}5811}
=\frac{15}{10}=1{,}5.
\]

Tương quan **không có đơn vị**, còn độ dốc có đơn vị **Y trên một đơn vị X**. Nếu đổi đơn vị X từ phút sang giây, **độ dốc thay đổi** nhưng tương quan Pearson **không thay đổi dấu hay độ lớn** khi chuyển đổi chỉ nhân bằng một hằng số dương.

Không tự diễn giải độ dốc hồi quy quan sát như hiệu ứng can thiệp nếu không có điều kiện suy luận nhân quả phù hợp.

## 5. Spearman correlation: tương quan theo thứ hạng

Spearman rho là **tương quan Pearson giữa thứ hạng của X và thứ hạng của Y**. Ký hiệu thường dùng là \(\rho_s\) cho tham số tổng thể, hoặc \(r_s\) cho hệ số từ mẫu.

Các bước tính:

1. Lấy các cặp \((X,Y)\) hợp lệ, giữ đúng cùng một tập quan sát.
2. Xếp hạng X từ nhỏ tới lớn; khi giá trị bằng nhau, thường dùng **thứ hạng trung bình** (*average ranks*).
3. Xếp hạng Y tương tự.
4. Tính **Pearson correlation** giữa hai dãy thứ hạng.

Spearman giúp phát hiện quan hệ **đơn điệu**: X tăng thì Y có xu hướng tăng hoặc giảm, dù mức tăng giữa các khoảng X không đều. Nó cũng thích hợp với một số biến thứ bậc, nhưng vẫn bị ảnh hưởng bởi mẫu nhỏ, giá trị bằng nhau (*ties*), dữ liệu thiếu và thiên lệch chọn mẫu.

### 5.1. Tính Spearman bằng tay trên cùng bộ dữ liệu

Với X = 1, 2, 3, 4, 5, thứ hạng X là 1, 2, 3, 4, 5. Với Y = 2, 5, 3, 4, 10, thứ hạng Y là 1, 4, 2, 3, 5.

| ID | X | Y | Rank(X) | Rank(Y) | \(d_i=R_X-R_Y\) | \(d_i^2\) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| U1 | 1 | 2 | 1 | 1 | 0 | 0 |
| U2 | 2 | 5 | 2 | 4 | −2 | 4 |
| U3 | 3 | 3 | 3 | 2 | 1 | 1 |
| U4 | 4 | 4 | 4 | 3 | 1 | 1 |
| U5 | 5 | 10 | 5 | 5 | 0 | 0 |
| **Tổng** | | | | | | **6** |

Khi **không có ties**, có công thức tắt:

\[
r_s=1-\frac{6\sum_i d_i^2}{n(n^2-1)}.
\]

Thay n = 5 và tổng \(d_i^2=6\):

\[
r_s=1-\frac{6\times6}{5(25-1)}
=1-\frac{36}{120}
=\boxed{0{,}70}.
\]

Như vậy cùng dữ liệu:

| Thước đo | Giá trị |
| --- | ---: |
| Covariance mẫu | **3,75** |
| Pearson r | **xấp xỉ 0,7615** |
| Spearman rho | **0,70** |

Pearson đánh giá độ sát của các **giá trị thực tế** với xu hướng tuyến tính; Spearman đánh giá mức nhất quán của **thứ tự**. Hai số gần nhau ở tập này nhưng không phải lúc nào cũng vậy.

### 5.2. Ties: vì sao phải dùng average ranks?

Giả sử một biến có giá trị **10, 20, 20, 40**. Thứ hạng thông thường sẽ là **1, 2,5, 2,5, 4**: hai giá trị 20 đồng hạng chiếm vị trí 2 và 3, nên mỗi giá trị nhận **(2+3)/2 = 2,5**.

Khi có ties:

- Dùng tương quan Pearson của hai dãy **average ranks** để tính Spearman.
- **Không áp dụng trực tiếp** công thức tắt \(1-6\sum d_i^2/[n(n^2-1)]\) vốn chỉ đúng trong trường hợp không có ties.
- Có quá nhiều giá trị giống nhau (ví dụ điểm đánh giá chỉ 1–5 sao) sẽ giảm độ phân giải về thứ tự; báo phân phối và mức độ ties.
- Nếu một biến **hằng số**, cả Pearson và Spearman đều **không xác định**, không phải bằng 0.

## 6. So sánh ba thước đo trong cùng một bảng

| Thuộc tính | Covariance | Pearson r | Spearman rho |
| --- | --- | --- | --- |
| Căn cứ tính | Tích độ lệch so với trung bình | Covariance chuẩn hóa bởi độ lệch chuẩn | Pearson trên thứ hạng |
| Quan hệ được nhấn mạnh | Xu hướng đồng biến/tương biến tuyến tính, còn đơn vị đo | **Tuyến tính** | **Đơn điệu**, không buộc tuyến tính |
| Miền giá trị | Không bị chặn bởi −1 và 1 | [−1, 1] khi xác định | [−1, 1] khi xác định |
| Có đơn vị? | Có: đơn vị X × đơn vị Y | Không | Không |
| Đổi thang đo bằng phép nhân dương | Độ lớn thay đổi | Không đổi | Không đổi |
| Biến đổi đơn điệu không tuyến tính | Thường thay đổi | Thường thay đổi | Không đổi thứ hạng nếu biến đổi nghiêm ngặt đơn điệu tăng |
| Nhạy với ngoại lệ giá trị lớn | Cao | Cao | Thường ít nhạy với độ lớn cực đoan hơn, nhưng vẫn có thể bị ảnh hưởng |
| Dữ liệu thứ bậc | Không thường là lựa chọn chính | Cần thận trọng vì khoảng cách mã hóa có thể tùy ý | Thường phù hợp hơn |
| Biến hằng số | Covariance với biến hằng số bằng 0 | Không xác định | Không xác định |
| Tự chứng minh nhân quả? | Không | Không | Không |

**Lưu ý:** Nếu biến đổi một biến bằng hàm **nghịch biến nghiêm ngặt**, dấu tương quan Spearman sẽ đảo. Với Pearson, nhân X hoặc Y bằng hằng số **âm** cũng đảo dấu. Mọi so sánh phải được tính trên cùng quần thể và có quy tắc xử lý dữ liệu thiếu nhất quán.


## 7. Khi Pearson và Spearman khác rõ: quan hệ tăng nhưng không tuyến tính

Xét một bộ dữ liệu giả định **độc lập với ví dụ ở phần 3**:

| Quan sát | X | Y |
| --- | ---: | ---: |
| A | 1 | 1 |
| B | 2 | 2 |
| C | 3 | 3 |
| D | 4 | 4 |
| E | 5 | 100 |

X tăng thì Y cũng **tăng nghiêm ngặt**. Thứ tự năm quan sát theo X **giống hệt** thứ tự theo Y, nên:

\[
r_s=\boxed{1}.
\]

Tuy nhiên, điểm E có Y = 100 rất xa so với phần còn lại. Các điểm không nằm trên cùng một đường thẳng. Tính Pearson:

\[
\bar{x}=3,\qquad \bar{y}=22,
\]

\[
\sum(x_i-\bar{x})(y_i-\bar{y})=200,
\]

\[
\sum(x_i-\bar{x})^2=10,\qquad
\sum(y_i-\bar{y})^2=7610.
\]

Suy ra:

\[
r=\frac{200}{\sqrt{10\times7610}}
\approx\boxed{0{,}725}.
\]

**Spearman = 1 không có nghĩa mọi điểm nằm trên một đường thẳng.** Nó phản ánh thứ hạng tăng hoàn toàn nhất quán. Ngược lại, Pearson thấp hơn 1 vì độ lớn và hình dạng liên hệ không tuyến tính hoàn hảo.

### 7.1. Có nên xóa điểm E?

Không chỉ vì điểm E “quá lớn”. Giá trị Y = 100 có thể là:

- Lỗi nhập liệu, sai đơn vị hoặc JOIN nhân dòng.
- Một giao dịch rất lớn nhưng hoàn toàn hợp lệ.
- Khách thuộc một phân khúc khác, khiến một mô hình chung không thích hợp.
- Hiện tượng phi tuyến hoặc một phân phối có đuôi dài.

Hãy **xác minh nguồn** và thực hiện phân tích độ nhạy có/không có điểm E với lý do ghi rõ. Nếu chỉ giữ A–D, cả Pearson và Spearman đều bằng 1; nhưng sự thay đổi đó không có nghĩa loại E chắc chắn đúng. Khi báo cáo, nên trình bày **cả tập dữ liệu ban đầu và kịch bản kiểm tra**.

### 7.2. Spearman không miễn nhiễm mọi ngoại lệ

Spearman thay giá trị bằng thứ hạng nên **ít chịu tác động của độ lớn cực đoan** khi thứ tự không thay đổi. Nhưng nếu ngoại lệ làm thay đổi mạnh **thứ tự**, hoặc là một lỗi gán nhãn, Spearman vẫn có thể thay đổi. Với số mẫu nhỏ, chỉ một điểm cũng có thể đảo đáng kể hệ số.

Nếu câu hỏi thực sự cần dự báo giá trị Y theo độ lớn X, việc Spearman cao chưa chứng minh một mô hình tuyến tính là phù hợp. Cần xem scatter plot, các phân khúc và sai số ngoài mẫu.

## 8. Tương quan bằng 0 vẫn có thể tồn tại quan hệ rất mạnh

Xét quan hệ **hình chữ U**:

| X | −2 | −1 | 0 | 1 | 2 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| Y | 4 | 1 | 0 | 1 | 4 |

Ở mọi điểm:

\[
Y=X^2.
\]

Có một quy tắc **hoàn toàn xác định** giữa X và Y. Nhưng khi X tăng từ −2 đến 0, Y giảm; sau đó X tăng từ 0 đến 2, Y tăng. Đây **không phải quan hệ đơn điệu** và cũng không phải đường thẳng.

Do tính đối xứng, tổng tích độ lệch của X và Y bằng 0, nên:

\[
\operatorname{Cov}(X,Y)=0,\qquad
r_{Pearson}=0,\qquad
r_{Spearman}=0
\]

trong tập năm quan sát này.

Vậy câu “Pearson = 0, không có quan hệ gì” là **sai**. Trong ví dụ có quan hệ phi tuyến hoàn hảo. Ngay cả khi covariance bằng 0 trong một phân phối, điều đó **không nhìn chung kéo theo độc lập thống kê**. Độc lập là một điều kiện mạnh hơn.

**Quy tắc thực hành:** Luôn nhìn scatter plot và phân bố cơ bản **trước** khi diễn giải một hệ số tương quan, đặc biệt nếu hệ số gần 0.

### 8.1. Phân biệt quan hệ tuyến tính, đơn điệu và phi tuyến không đơn điệu

- **Tuyến tính tăng:** Điểm nằm gần đường thẳng đi lên. Pearson và Spearman thường cùng dương.
- **Tăng đơn điệu nhưng cong:** Y tăng theo X, tốc độ tăng thay đổi. Spearman có thể rất cao trong khi Pearson thấp hơn.
- **Hình chữ U:** Y giảm rồi tăng. Cả Pearson và Spearman có thể gần 0 dù phụ thuộc rõ ràng.
- **Nhiều cụm khác nhau:** Quan hệ tổng thể có thể hình thành từ khác biệt giữa nhóm, không đại diện cho quan hệ trong nhóm.
- **Đám mây không có quy luật dễ thấy:** Hệ số gần 0 có thể là mô tả phù hợp, nhưng độ bao phủ, ngoại lệ và n vẫn cần được xem xét.

Không dùng r hoặc rho như phép phát hiện tổng quát cho **mọi dạng phụ thuộc** giữa hai biến. Nếu mục đích là phát hiện dạng phức tạp, cần kết hợp biểu đồ, mô hình phi tuyến hoặc thước đo phụ thuộc khác được chọn theo mục tiêu phân tích.

## 9. Python pandas: tính cả ba thước đo trên cùng tập quan sát

Đoạn mã **tự chứa** sau dùng Python 3 và pandas trên bộ dữ liệu phần 3. Không dùng dữ liệu thực, không đọc hệ thống bên ngoài và không ghi ra tệp.

~~~python
import pandas as pd

data = pd.DataFrame({
    "user_id": ["U1", "U2", "U3", "U4", "U5"],
    "x": [1, 2, 3, 4, 5],
    "y": [2, 5, 3, 4, 10],
})

# Một dòng cho mỗi đơn vị quan sát.
assert data["user_id"].notna().all()
assert data["user_id"].is_unique

pairs = data[["x", "y"]].dropna()
x, y = pairs["x"], pairs["y"]

if len(pairs) < 3:
    raise ValueError("Ví dụ yêu cầu ít nhất 3 cặp hợp lệ")
if x.nunique() < 2 or y.nunique() < 2:
    raise ValueError("Tương quan không xác định khi biến hằng số")

sample_cov = x.cov(y)             # Mẫu số n - 1.
population_cov = x.cov(y, ddof=0) # Mẫu số n.
pearson = x.corr(y, method="pearson")
spearman = x.corr(y, method="spearman")

print("n =", len(pairs))
print("Covariance mẫu =", round(sample_cov, 4))
print("Covariance tổng thể =", round(population_cov, 4))
print("Pearson =", round(pearson, 4))
print("Spearman =", round(spearman, 4))

# Tính Pearson từ các tích độ lệch để đối chiếu.
dx = x - x.mean()
dy = y - y.mean()
pearson_manual = (
    (dx * dy).sum()
    / ((dx.pow(2).sum() * dy.pow(2).sum()) ** 0.5)
)

# Spearman là Pearson trên thứ hạng trung bình.
rank_x = x.rank(method="average")
rank_y = y.rank(method="average")
spearman_manual = rank_x.corr(rank_y)

assert abs(sample_cov - 3.75) < 1e-12
assert abs(population_cov - 3.0) < 1e-12
assert abs(pearson - 15 / (388 ** 0.5)) < 1e-12
assert abs(spearman - 0.7) < 1e-12
assert abs(pearson - pearson_manual) < 1e-12
assert abs(spearman - spearman_manual) < 1e-12
~~~

Đầu ra mong đợi:

~~~text
n = 5
Covariance mẫu = 3.75
Covariance tổng thể = 3.0
Pearson = 0.7615
Spearman = 0.7
~~~

**Điều quan trọng về hàm pandas:**

- **Series.cov()** mặc định tính covariance mẫu với **ddof = 1**. Để mô tả covariance tổng thể hữu hạn theo mẫu số n, có thể truyền **ddof = 0**.
- **Series.corr(..., method="pearson")** tính Pearson.
- **Series.corr(..., method="spearman")** tính tương quan theo thứ hạng.
- **dropna() trên cặp x/y** bảo đảm hai thước đo dùng **cùng các cặp hợp lệ**. Nếu mỗi thước đo tính trên quần thể khác nhau do lọc thiếu dữ liệu không nhất quán, so sánh hệ số có thể gây hiểu lầm.
- **assert** hữu ích cho dữ liệu kiểm thử. Trong pipeline chính thức, điều kiện bắt buộc bảo vệ chất lượng dữ liệu nên được kiểm tra bằng cơ chế luôn thực thi, không chỉ bằng assert có thể bị vô hiệu hóa khi chạy tối ưu hóa.

### 9.1. Trực quan hóa đi kèm Pearson/Spearman

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(6, 4))
ax.scatter(data["x"], data["y"])
ax.set_title("Dữ liệu giả định: quan hệ X và Y")
ax.set_xlabel("X (đơn vị đã định nghĩa)")
ax.set_ylabel("Y (đơn vị đã định nghĩa)")
plt.tight_layout()
plt.show()
~~~

Trong ứng dụng thực, cần đặt **đơn vị cụ thể** cho X và Y, ví dụ lượt xem và triệu đồng, và ghi rõ một điểm là một người dùng hay một yêu cầu thuê. Nếu có phân khúc, có thể tạo biểu đồ riêng theo nhóm để phát hiện quan hệ bị che bởi sự khác biệt cơ cấu.

### 9.2. Hàm dùng lại với kiểm tra dữ liệu

Để tránh việc mỗi notebook tự xử lý dữ liệu thiếu khác nhau, có thể viết một hàm:

~~~python
import pandas as pd

def pair_association(
    frame: pd.DataFrame,
    *,
    x_col: str,
    y_col: str,
) -> dict:
    required = {x_col, y_col}
    if not required.issubset(frame.columns):
        raise ValueError("Thiếu cột phân tích")

    pair = frame[[x_col, y_col]].copy()
    for col in [x_col, y_col]:
        pair[col] = pd.to_numeric(pair[col], errors="raise")

    n_input = len(pair)
    pair = pair.dropna(subset=[x_col, y_col])
    n = len(pair)

    if n < 3:
        raise ValueError("Không đủ cặp hợp lệ")
    if (
        pair[x_col].nunique() < 2
        or pair[y_col].nunique() < 2
    ):
        raise ValueError("Có biến hằng số; tương quan không xác định")

    return {
        "n_input": n_input,
        "n_complete": n,
        "n_excluded": n_input - n,
        "sample_cov": float(pair[x_col].cov(pair[y_col])),
        "pearson": float(
            pair[x_col].corr(pair[y_col], method="pearson")
        ),
        "spearman": float(
            pair[x_col].corr(pair[y_col], method="spearman")
        ),
    }
~~~

Hàm này chỉ là **mẫu nền tảng**. Trong dữ liệu nghiệp vụ cần kiểm tra trước tính duy nhất của đơn vị, timestamp, logic sự kiện, ngoại lệ, phân khúc và chính sách dữ liệu thiếu. Hàm không thể tự suy ra các giả định đó từ hai tên cột.

## 10. Tính bằng R và đối chiếu với Python

R có sẵn các hàm **cov()** và **cor()** trong gói stats, không cần thư viện ngoài cho những phép tính cơ bản này.

~~~r
data <- data.frame(
  user_id = c("U1", "U2", "U3", "U4", "U5"),
  x = c(1, 2, 3, 4, 5),
  y = c(2, 5, 3, 4, 10)
)

stopifnot(!anyDuplicated(data$user_id))

pairs <- data[complete.cases(data[c("x", "y")]), ]
stopifnot(nrow(pairs) == 5L)

sample_cov <- cov(pairs$x, pairs$y)       # Mẫu số n - 1.
pearson <- cor(pairs$x, pairs$y, method = "pearson")
spearman <- cor(pairs$x, pairs$y, method = "spearman")

# Covariance tổng thể hữu hạn, tính từ tổng các tích lệch.
population_cov <- mean(
  (pairs$x - mean(pairs$x)) *
    (pairs$y - mean(pairs$y))
)

# Spearman bằng Pearson của average ranks.
spearman_from_ranks <- cor(
  rank(pairs$x, ties.method = "average"),
  rank(pairs$y, ties.method = "average")
)

print(list(
  n = nrow(pairs),
  sample_cov = sample_cov,
  population_cov = population_cov,
  pearson = pearson,
  spearman = spearman
))

stopifnot(
  isTRUE(all.equal(sample_cov, 3.75)),
  isTRUE(all.equal(population_cov, 3.0)),
  isTRUE(all.equal(pearson, 15 / sqrt(388))),
  isTRUE(all.equal(spearman, 0.7)),
  isTRUE(all.equal(spearman, spearman_from_ranks))
)
~~~

Cách đọc kết quả **giống nhau về thống kê**, dù tên hàm và hành vi mặc định của thư viện khác. Nếu Python và R cho kết quả khác, trước tiên kiểm tra **tập cặp được giữ**, quy tắc NA, cỡ mẫu, đơn vị, kiểu số, cách xếp thứ hạng khi ties và tùy chọn covariance mẫu/tổng thể.

Không nên thay giá trị thiếu bằng 0 chỉ để hàm chạy; việc gán 0 tạo ra các cặp quan sát mới và có thể làm đổi dấu hệ số.

## 11. Quan hệ tổng thể có thể khác quan hệ trong từng phân khúc

Tương quan có thể bị chi phối bởi **khác biệt giữa các nhóm**, tương tự nghịch lý Simpson trong tỷ lệ chuyển đổi.

Một ví dụ giả định **độc lập** với dữ liệu trước:

| Phân khúc | X | Y |
| --- | ---: | ---: |
| Nhóm 1 | 1 | 10 |
| Nhóm 1 | 2 | 11 |
| Nhóm 1 | 3 | 12 |
| Nhóm 2 | 4 | 1 |
| Nhóm 2 | 5 | 2 |
| Nhóm 2 | 6 | 3 |

Trong **Nhóm 1**, khi X tăng từ 1 lên 3, Y tăng từ 10 lên 12 theo đường thẳng ⇒ **Pearson = +1**. Trong **Nhóm 2**, khi X tăng từ 4 lên 6, Y tăng từ 1 lên 3 ⇒ **Pearson = +1**.

Nhưng khi **gộp sáu điểm**, nhóm có X lớn lại có mức Y cơ bản thấp hơn nhiều. Ta có:

\[
\bar{x}=3{,}5,\qquad \bar{y}=6{,}5,
\]

\[
\sum_i(x_i-\bar{x})(y_i-\bar{y})=-36{,}5,
\]

\[
\sum_i(x_i-\bar{x})^2=17{,}5,\quad
\sum_i(y_i-\bar{y})^2=125{,}5.
\]

Hệ số Pearson toàn bộ:

\[
r_{pooled}=\frac{-36{,}5}{\sqrt{17{,}5\times125{,}5}}
\approx\boxed{-0{,}779}.
\]

**Trong từng nhóm: tương quan +1. Toàn bộ: tương quan âm.**

Điều này minh họa rằng tương quan gộp có thể phản ánh **chênh lệch mức nền giữa các phân khúc** hơn là quan hệ X–Y bên trong phân khúc.

### 11.1. Kiểm tra bằng Python

~~~python
import pandas as pd

segmented = pd.DataFrame({
    "segment": ["Nhóm 1"] * 3 + ["Nhóm 2"] * 3,
    "x": [1, 2, 3, 4, 5, 6],
    "y": [10, 11, 12, 1, 2, 3],
})

pooled_r = segmented["x"].corr(segmented["y"])
by_group = segmented.groupby("segment").apply(
    lambda g: g["x"].corr(g["y"]),
    include_groups=False,
)

print("Tương quan toàn bộ:", round(pooled_r, 3))
print("Tương quan trong nhóm:")
print(by_group)
~~~

Đối với các phiên bản pandas **không hỗ trợ tham số include_groups** trong GroupBy.apply, cách tương đương đơn giản là:

~~~python
by_group = {
    name: group["x"].corr(group["y"])
    for name, group in segmented.groupby("segment")
}
~~~

Dùng cách thứ hai để đảm bảo dễ hiểu và không phụ thuộc hành vi áp dụng hàm trên các cột nhóm. Không cần chạy cả hai biến thể cùng lúc.

### 11.2. Không suy diễn “đã kiểm soát tác động” chỉ bằng phân nhóm

Phân tích theo phân khúc giúp kiểm tra **tính đồng nhất của quan hệ**, nhưng:

- Một phân khúc có thể được gán **sau khi xảy ra Y**, gây rò rỉ thông tin kết quả.
- Một số nhóm quá nhỏ hoặc có rất ít biến thiên ở X/Y khiến hệ số không ổn định.
- Biến Z có thể là **trung gian** hoặc **collider**; điều kiện hóa không luôn làm suy luận tốt hơn.
- Hai nhóm có khoảng X không chồng lặp, nên so sánh hệ số trong nhóm không tương đương so sánh kết quả ở cùng một mức X.
- Vẫn có thể tồn tại các yếu tố gây nhiễu chưa đo và cơ chế chọn mẫu khác nhau.

Do đó, hãy trình bày tương quan **toàn bộ, từng nhóm, cỡ mẫu và biểu đồ**; nếu câu hỏi là tác động của một can thiệp, cần thiết kế nhận diện nhân quả riêng.


## 12. Chuyển đơn vị đo: covariance đổi, tương quan không đổi

Một kiểm tra trực giác hữu ích là thay đổi đơn vị đo.

Giả sử X đo thời gian phản hồi theo **phút** và Y đo giá trị yêu cầu theo **triệu đồng**. Nếu chuyển X sang **giây** bằng \(X'=60X\):

\[
\operatorname{Cov}(X',Y)=60\operatorname{Cov}(X,Y).
\]

Như vậy, nếu covariance mẫu ban đầu là 3,75 đơn vị X × Y thì với cùng bảng số, chỉ đổi thang X bằng cách nhân 60, covariance mới là **225** theo đơn vị mới.

Nhưng:

\[
\operatorname{Corr}(60X,Y)=\operatorname{Corr}(X,Y)
\]

đối với Pearson khi nhân với một hằng số dương và độ lệch chuẩn khác 0. Với Spearman, **thứ hạng của X không đổi** khi nhân X với 60 nên hệ số cũng không đổi.

Tổng quát:

- Cộng một hằng số vào X hoặc Y không đổi covariance hay correlation.
- Nhân X với số dương c làm covariance nhân c, nhưng không đổi Pearson/Spearman.
- Nhân X với số âm c làm covariance nhân c; **Pearson đảo dấu**, Spearman đảo dấu khi thứ tự hoàn toàn bị đảo.
- Chuyển đổi **phi tuyến đơn điệu tăng** (như log của các giá trị dương) có thể thay đổi Pearson, nhưng **giữ thứ hạng và Spearman** khi không tạo ties mới.
- Phép **làm tròn** có thể tạo ties, nên Spearman sau làm tròn cũng có thể khác giá trị trước đó.

Khi đặt tên cột trong notebook, nên kèm đơn vị cụ thể: `response_minutes`, `value_million_vnd`. Không so sánh covariance giữa hai kỳ nếu một kỳ dùng giây còn kỳ khác dùng phút.

## 13. Dữ liệu thiếu: hai hệ số phải tính trên quần thể so sánh được

Trong một bảng người dùng, X có thể thiếu do tracking, còn Y thiếu do giao dịch chưa chốt hoặc không có giao dịch. Nếu gọi các hàm thống kê mặc định, phần mềm có thể âm thầm bỏ một số dòng.

Ví dụ:

| Người dùng | X | Y |
| --- | ---: | ---: |
| A | 1 | 10 |
| B | 2 | 20 |
| C | 3 | Không rõ |
| D | Không rõ | 40 |
| E | 5 | 50 |

Bảng có **5 người dùng** nhưng chỉ **3 cặp hoàn chỉnh**: A, B, E. Các hàm chỉ tính trên cặp hoàn chỉnh sẽ báo một hệ số của **3 quan sát**, không phải của toàn bộ 5 người dùng.

### 13.1. Thiếu Y khác Y = 0

Cần xác định:

- **Y = 0:** Người dùng không phát sinh giá trị theo định nghĩa, và dữ liệu đủ để xác nhận điều đó.
- **Y = NULL/NA:** Chưa biết Y, ID không khớp hoặc nguồn chưa hoàn chỉnh.
- **Không có người trong bảng:** Có thể do điều kiện truy vấn, lọc cohort hoặc JOIN; chưa chắc có nghĩa người đó không tồn tại.

Không điền 0 cho mọi Y thiếu rồi tính Pearson, vì những cặp mới được tạo có thể thay đổi độ lệch chuẩn, covariance và dấu tương quan.

Nếu X bị thiếu chủ yếu trên thiết bị Android, còn Y cao chủ yếu ở nhóm đó, phân tích chỉ trên cặp hoàn chỉnh có thể **không còn đại diện** cho quần thể. Cần xem tỷ lệ và nguyên nhân thiếu theo nhóm, kỳ và kết quả; khi phù hợp, đối chiếu nguồn, mô hình hóa dữ liệu thiếu hoặc báo khoảng/kịch bản độ nhạy.

### 13.2. Pairwise deletion và ma trận tương quan

Khi tạo ma trận tương quan của nhiều biến, có hai cách chọn mẫu:

- **Listwise / complete-case chung:** Giữ những hàng không thiếu ở tất cả các biến cần xét. Mỗi ô dùng cùng tập người nhưng có thể mất nhiều quan sát.
- **Pairwise deletion:** Mỗi cặp biến dùng tối đa những hàng có đủ **riêng cặp đó**. Từng ô có thể có n khác nhau.

Pairwise deletion đôi khi giữ được nhiều thông tin hơn cho từng cặp, nhưng:

1. Hệ số của các cặp có thể **không so sánh trên cùng quần thể**.
2. Ma trận kết quả đôi khi **không dương bán xác định** (*not positive semidefinite*), gây khó khăn cho một số mô hình dùng ma trận covariance/correlation.
3. Nếu thiếu dữ liệu có hệ thống, không cách loại dòng nào tự sửa được thiên lệch.

Trong báo cáo, nên ghi **n_complete theo cặp** hoặc bảng độ bao phủ, đặc biệt khi phát hiện liên hệ quan trọng từ dữ liệu rất ít cặp.

~~~python
import pandas as pd

demo = pd.DataFrame({
    "x": [1, 2, 3, None, 5],
    "y": [10, 20, None, 40, 50],
})

pair = demo[["x", "y"]].dropna()
print("Tổng hàng:", len(demo))
print("Cặp đầy đủ:", len(pair))
print("Pearson trên cặp đầy đủ:", pair["x"].corr(pair["y"]))
~~~

Ví dụ này có **3 cặp đầy đủ** và tương quan bằng +1 vì (1,10), (2,20), (5,50) thẳng hàng. **Pearson +1 trên 3 cặp không chứng minh quan hệ mạnh trong toàn bộ 5 người**; hai trường hợp thiếu có thể thay đổi kết quả đáng kể khi được xác minh.

## 14. Dữ liệu lặp, ngoại lệ, nhóm nhỏ và độ dài thời gian

### 14.1. Cùng một người có nhiều dòng

Một khách có 30 giao dịch trong khi khách khác chỉ có một giao dịch. Nếu mỗi dòng chứa đặc tính cấp khách X và giá trị giao dịch Y, khách có nhiều giao dịch đóng góp nhiều điểm vào hệ số. Tùy mục tiêu, điều này có thể:

- Hợp lệ nếu muốn mô tả **quan hệ ở cấp giao dịch**, nhưng phải giải thích trọng số ngầm của khách hoạt động nhiều.
- Không hợp lệ nếu muốn mô tả **quan hệ ở cấp khách hàng** với mỗi khách một trọng số tương đương.

Nếu muốn một dòng mỗi khách, cần tổng hợp số lượt xem và giá trị theo cửa sổ đã chốt trước khi tính correlation. Nếu cần suy luận thống kê ở cấp giao dịch, các quan sát từ cùng người có thể không độc lập và cần mô hình/sai số chuẩn phù hợp.

### 14.2. Ngoại lệ có thể do nguồn hoặc do hoạt động thật

Không xóa giá trị lớn chỉ vì hệ số Pearson thay đổi. Cần phân biệt:

- Giá trị không hợp lệ: thời lượng âm, tiền tệ sai, giao dịch bị JOIN nhân.
- Giá trị hợp lệ nhưng hiếm: khách thuê tài sản giá trị cao hoặc nhiều yêu cầu.
- Phân khúc khác biệt: khách doanh nghiệp so với cá nhân.

Có thể báo cả kết quả **toàn bộ** và kết quả độ nhạy trên một tiêu chí ngoại lệ rõ ràng, nhưng không lựa chọn riêng phiên bản có hệ số mong muốn.

### 14.3. Range restriction: chỉ xem một phần khoảng giá trị

Nếu chỉ lấy khách **đã giao dịch lớn** hoặc chỉ người có **trên 50 lượt xem**, biến X/Y trong mẫu bị thu hẹp khoảng quan sát. Pearson thường thay đổi khi miền dữ liệu bị giới hạn; tương quan trong nhóm chọn lọc không nhất thiết đại diện cho toàn bộ khách.

Ví dụ, nếu mọi tài sản trong dữ liệu đều thuộc phân khúc giá cao, tương quan giữa giá và nhu cầu đo được có thể không phản ánh thị trường tài sản giá thấp. Không kéo đường hồi quy vượt khỏi phạm vi X có bằng chứng.

### 14.4. Biến thời gian có thể tạo tương quan giả

Hai chuỗi, chẳng hạn **số phiên theo tháng** và **chi phí quảng cáo theo tháng**, đều tăng theo xu hướng thời gian. Pearson trên các giá trị thô có thể cao dù chưa chứng minh chi phí quảng cáo là nguyên nhân của sự gia tăng phiên.

Với chuỗi thời gian, cần cân nhắc:

- Xu hướng dài hạn, mùa vụ và thay đổi hành vi theo kỳ.
- Độ trễ giữa X và Y; tránh dùng giá trị **sau kết quả** để giải thích nguyên nhân.
- Tự tương quan qua thời gian khiến số kỳ không tương đương số quan sát độc lập.
- Điểm gãy do tracking, phiên bản sản phẩm hoặc chính sách.
- Có nên xem biến động, sai phân hoặc mô hình thời gian phù hợp trước khi suy luận.

Tính tương quan giữa hai chuỗi tăng cùng lúc chỉ là **phát hiện mô tả**. Không đưa ra ngân sách quảng cáo dựa duy nhất vào Pearson của hai chuỗi có xu hướng.

## 15. Cỡ mẫu, khoảng tin cậy và p-value: khi nào mới cần?

Covariance và correlation trong bài này trước hết là **thống kê mô tả**. Một hệ số 0,8 với n = 4 khác về độ tin cậy và tính ổn định với hệ số 0,8 trên hàng nghìn quan sát được thu thập đúng cách.

### 15.1. Luôn báo n và cách chọn mẫu

Một bảng kết quả tối thiểu:

| Nhóm | Số cặp hợp lệ | Pearson r | Spearman rho | Lưu ý |
| --- | ---: | ---: | ---: | --- |
| Toàn bộ | n | r | rho | Quy tắc loại thiếu, kỳ, đơn vị |
| Khách mới | n_mới | r_mới | rho_mới | Cỡ mẫu, biến thiên X/Y |
| Khách quay lại | n_quay_lại | r_quay_lại | rho_quay_lại | Có đủ miền dữ liệu để so sánh? |

Đừng gắn nhãn “yếu/vừa/mạnh” theo một ngưỡng chung cho mọi ngành. Hệ số có ý nghĩa kinh doanh hay không phụ thuộc câu hỏi, sai số đo, cơ chế tạo dữ liệu và mức thay đổi quyết định.

Một hệ số gần 1 trong nhóm có **hai điểm với cả hai biến khác nhau** thường là ±1 theo hình học, nhưng **không có giá trị kiểm chứng mạnh**. Với biến hằng số, tương quan không xác định; không thay bằng 0 để biểu đồ đủ hàng.

### 15.2. Hệ số tương quan khác p-value

- **r hoặc rho** mô tả **hướng và mức liên hệ** trên dữ liệu.
- **p-value** là một đại lượng suy luận dưới giả thuyết và điều kiện mô hình được chọn, không phải “xác suất giả thuyết vô hiệu là đúng”.
- **Khoảng tin cậy** ước lượng độ bất định cho đại lượng quần thể trong những điều kiện áp dụng của phương pháp.
- **Cỡ mẫu lớn** có thể khiến một tương quan nhỏ đạt ý nghĩa thống kê mà vẫn không hữu ích về mặt kinh doanh.
- **Sai lệch đo lường hoặc chọn mẫu có hệ thống** không được sửa chỉ bằng khoảng tin cậy hẹp.

Một cách xấp xỉ khoảng tin cậy Pearson phổ biến sử dụng **biến đổi Fisher z**, thường dựa trên quan sát độc lập từ phân phối phù hợp và n đủ lớn. Không nên áp dụng máy móc cho nhóm rất nhỏ, dữ liệu có cụm lặp, chuỗi thời gian hoặc nhiều ngoại lệ.

Với Spearman, nếu cần kiểm định hoặc khoảng tin cậy, phải chọn phương pháp phù hợp với ties, mẫu, thiết kế và mục tiêu; p-value tính tự động chưa chắc đáng tin khi có nhiều quan sát phụ thuộc hoặc giả thuyết được chọn sau EDA.

### 15.3. Nhiều phép thử và rủi ro chọn lọc kết quả

Nếu phân tích 100 cặp biến rồi chỉ báo 3 cặp có hệ số lớn hoặc p-value thấp nhất, người đọc phải biết có **quá trình khám phá nhiều phép so sánh**. Nên lưu danh sách biến đã xem, cách lọc và tiêu chí chọn phát hiện.

Khi cần nâng một phát hiện thành giả thuyết để quyết định đầu tư hoặc thay đổi sản phẩm, nên có **kế hoạch kiểm định định trước**, dữ liệu độc lập hoặc thiết kế thử nghiệm phù hợp.

## 16. Khi nào chọn covariance, Pearson hay Spearman?

Có thể dùng các câu hỏi sau để quyết định:

**Câu hỏi 1 — Bạn muốn mô tả đại lượng nào?**

- Cần một thành phần trong **ma trận hiệp phương sai** để mô hình hóa biến thiên cùng nhau và các biến có đơn vị được xác định rõ? Covariance có thể phù hợp.
- Muốn biết **mối liên hệ tuyến tính được chuẩn hóa** giữa hai biến số? Pearson.
- Muốn biết **thứ hạng** của hai biến có xu hướng cùng hoặc ngược chiều, không yêu cầu độ dốc tuyến tính? Spearman.

**Câu hỏi 2 — Scatter plot cho thấy dạng nào?**

- Gần đường thẳng, không bị chi phối hoàn toàn bởi vài điểm: Pearson có thể dễ diễn giải.
- Tăng/giảm đơn điệu nhưng cong: Spearman có thể mô tả thứ tự tốt hơn; vẫn cần báo hình dạng.
- Hình chữ U, nhiều nhánh, vòng tròn hoặc quan hệ theo nhóm: không dùng một r hoặc rho làm toàn bộ kết luận.

**Câu hỏi 3 — Dữ liệu có phù hợp không?**

- Hai biến đều có mức biến thiên khác 0?
- Có đủ cặp quan sát và định nghĩa đơn vị đúng?
- Dữ liệu thiếu, ngoại lệ, ties, thang đo, phân khúc được kiểm tra?
- Có lý do suy luận nhân quả hoặc chỉ có mục đích mô tả?
- Trên các nhóm và kỳ quan trọng, hệ số có giữ dấu và hình dạng không?

**Quy tắc đơn giản:** Trong EDA, hãy bắt đầu bằng **biểu đồ + n + kiểm tra chất lượng**, sau đó tính Pearson và/hoặc Spearman phù hợp. Covariance hữu ích để hiểu cơ chế và các mô hình dùng ma trận covariance, nhưng độ lớn của nó khó dùng riêng để so sánh hiệu quả kinh doanh.

## 17. Mẫu diễn giải cho báo cáo kinh doanh

Một cách viết chưa đầy đủ:

> “Pearson giữa số lượt xem và doanh thu là 0,76, vậy tăng lượt xem sẽ tăng doanh thu.”

Câu này nhầm **tương quan quan sát** với **tác động can thiệp**, không nêu cỡ mẫu hay nguồn.

Cách viết phù hợp hơn:

> “Trong **5 cặp quan sát giả định**, Pearson giữa X và Y là khoảng **0,762**, Spearman là **0,700** và covariance mẫu là **3,75 theo tích đơn vị của hai biến**. Kết quả mô tả xu hướng đồng biến, nhưng số quan sát rất ít, có giá trị Y cao ở điểm cuối và chưa có bằng chứng xác định nguyên nhân. Cần xem scatter, kiểm tra độ ổn định trong các phân khúc/kỳ và thu thập đủ dữ liệu trước khi dùng cho quyết định sản phẩm.”

Trong dự án thực, hãy thay “X/Y” bằng tên biến, đơn vị, quần thể và kỳ cụ thể. Ví dụ:

- “Số lượt xem chi tiết trong 7 ngày đầu” và “giá trị giao dịch trong 30 ngày đầu, triệu VND”.
- “Một dòng mỗi người dùng” chứ không phải một dòng mỗi event.
- “Chỉ gồm người dùng có đầy đủ dữ liệu và đủ 30 ngày quan sát”; báo số bị loại do thiếu.
- Nếu dùng mô hình dự báo, kiểm tra tính sẵn có của X **trước thời điểm cần dự báo** để tránh rò rỉ thông tin tương lai.

### 17.1. Từ phát hiện đến giả thuyết có thể kiểm tra

Tương quan dương giữa lượt xem và giá trị giao dịch có thể gợi ra nhiều giả thuyết:

1. Người có nhu cầu thuê cao xem nhiều tài sản và có giá trị giao dịch lớn.
2. Danh mục tài sản đắt tiền có nhiều lượt xem hơn, tạo liên hệ từ loại tài sản.
3. Một chiến dịch đưa nhiều người dùng chất lượng cao vào ứng dụng, làm cả hai biến tăng.
4. Trải nghiệm tìm kiếm tốt hơn có thể tăng hoạt động và tỷ lệ giao dịch — nhưng giả thuyết này cần thiết kế đo tác động.
5. Tracking có thể ghi lượt xem nhiều hơn trên một nền tảng thiết bị, tạo sai lệch đo.

EDA giúp **liệt kê và ưu tiên kiểm chứng** các cơ chế này; nó không chọn được nguyên nhân chỉ từ một hệ số.

## 18. Bài tập ứng dụng: tính ba thước đo và phản biện kết luận

*Tình huống sau độc lập với các ví dụ ở trên. Số liệu là giả định cho học tập, không cộng dồn dữ liệu giữa các tình huống.*

Một nhóm muốn khám phá quan hệ giữa số lượt xem chi tiết tài sản **X** và chỉ số giá trị giao dịch **Y** của bốn khách đủ điều kiện, mỗi khách có một hàng:

| Khách | X | Y |
| --- | ---: | ---: |
| A | 1 | 1 |
| B | 2 | 2 |
| C | 3 | 3 |
| D | 4 | 10 |

Các biến được đo cùng quần thể, không thiếu, không trùng ID. Nhóm chưa có bằng chứng về cơ chế nhân quả.

**Yêu cầu:**

1. Tính \(\bar{x}\), \(\bar{y}\), bảng các độ lệch và tổng tích độ lệch.
2. Tính covariance **mẫu** và covariance **tổng thể hữu hạn** nếu coi đúng bốn khách là toàn bộ quần thể.
3. Tính Pearson r bằng công thức trên tổng tích độ lệch.
4. Xếp hạng X/Y, tính Spearman rho và giải thích vì sao hai hệ số có thể khác nhau.
5. Nếu đổi X từ “lượt xem” sang X' = 60X, covariance mẫu và Pearson/Spearman thay đổi ra sao?
6. Nếu Y có một giá trị ghi thiếu ở khách D thay vì 10, có được coi là Y = 0 không? Cần ghi thêm thông tin gì?
7. Người quản lý nói “Spearman = 1, cứ tăng một lượt xem sẽ tăng giá trị giao dịch”. Hãy viết phản biện hai câu.
8. Khi phân tích 1.000 khách thật, cần kiểm tra ít nhất năm vấn đề chất lượng hoặc thiết kế nào trước khi ra khuyến nghị?

### Gợi ý tự đối chiếu

**1. Trung bình và tích độ lệch.**

\[
\bar{x}=(1+2+3+4)/4=2{,}5,
\quad
\bar{y}=(1+2+3+10)/4=4.
\]

| Khách | \(x-\bar{x}\) | \(y-\bar{y}\) | Tích |
| --- | ---: | ---: | ---: |
| A | −1,5 | −3 | 4,5 |
| B | −0,5 | −2 | 1 |
| C | 0,5 | −1 | −0,5 |
| D | 1,5 | 6 | 9 |
| **Tổng** | | | **14** |

**2. Covariance.**

\[
s_{xy}=14/(4-1)=\boxed{4{,}6667\ \text{(xấp xỉ)}},
\]

\[
\operatorname{Cov}_{pop}=14/4=\boxed{3{,}5}.
\]

**3. Pearson.** Tổng bình phương độ lệch X = **5**, Y = **50**. Vậy:

\[
r=\frac{14}{\sqrt{5\times50}}
=\frac{14}{\sqrt{250}}
\approx\boxed{0{,}8854}.
\]

**4. Spearman.** Thứ hạng X và Y đều là **1, 2, 3, 4**, nên \(\sum d_i^2=0\) và:

\[
r_s=\boxed{1}.
\]

Spearman cho thấy thứ tự tăng hoàn toàn nhất quán; Pearson thấp hơn 1 vì điểm cuối Y = 10 không nằm trên cùng đường thẳng với ba điểm đầu.

**5. Đổi đơn vị.** Covariance mẫu nhân 60: \(60\times14/3=\boxed{280}\). Pearson vẫn khoảng **0,8854** và Spearman vẫn **1**, do chỉ nhân X với số dương.

**6. Thiếu Y.** Không tự điền 0. Cần xác minh đây là kết quả không phát sinh theo nguồn đã chốt, chưa đủ thời gian quan sát, sự kiện mất hay giá trị chưa xác định; báo cỡ mẫu và tác động khi loại dòng.

**7. Phản biện.** “Spearman = 1 trong bốn quan sát chỉ cho biết thứ hạng hai biến tăng cùng nhau; nó không nói Y sẽ tăng tuyến tính hay tăng một mức cố định trên mỗi lượt xem.” “Chưa có bằng chứng về tác động nhân quả, và mẫu quá nhỏ để quyết định thay đổi sản phẩm.”

**8. Kiểm tra trước quyết định.** Ít nhất: grain một dòng mỗi khách, trùng ID, độ chính xác lượt xem, thời gian ghi nhận X/Y, khách chưa đủ thời gian quan sát, dữ liệu thiếu, ngoại lệ, phân khúc mới/quay lại, xu hướng theo kỳ, nguy cơ chọn mẫu và cơ chế gây nhiễu.

## 19. Checklist khi sử dụng covariance, Pearson và Spearman

- [ ] Câu hỏi kinh doanh, đại lượng X/Y, đơn vị và kỳ quan sát được ghi rõ.
- [ ] Đơn vị một dòng phù hợp với câu hỏi: khách, yêu cầu, đơn hay phiên.
- [ ] Hai biến lấy từ đúng **cùng cặp quan sát**, không vô tình nối sai hoặc nhân bản dữ liệu.
- [ ] Các mốc thời gian và độ trưởng thành của kết quả được xử lý nhất quán.
- [ ] Đã kiểm tra missing, trùng khóa, sai đơn vị, ngoại lệ và sai thời điểm phân khúc.
- [ ] Có thống kê n, số cặp hoàn chỉnh và số bị loại.
- [ ] Có scatter plot hoặc biểu đồ phù hợp để quan sát dạng quan hệ.
- [ ] Không dùng Pearson như thước đo mọi dạng phụ thuộc phi tuyến.
- [ ] Chọn Pearson khi cần **tuyến tính**, Spearman khi cần **đơn điệu/thứ hạng**.
- [ ] Covariance được ghi rõ là mẫu hay tổng thể, cùng tích đơn vị X/Y.
- [ ] Độ lớn covariance không được so sánh trực tiếp giữa các đơn vị khác nhau.
- [ ] Nếu dùng Spearman có ties, áp dụng thứ hạng trung bình và không dùng công thức tắt không điều chỉnh.
- [ ] Biến hằng số được ghi là tương quan **không xác định**, không thay bằng 0.
- [ ] Khi hệ số bị ảnh hưởng bởi điểm cực đoan, kiểm tra nguồn và phân tích độ nhạy.
- [ ] Đã xem kết quả tổng thể và trong các phân khúc có liên quan.
- [ ] Đã xem nguy cơ tương quan giả do xu hướng thời gian và chọn mẫu.
- [ ] Nếu thử nhiều cặp biến, phân biệt phát hiện EDA với giả thuyết kiểm định định trước.
- [ ] Nếu dùng p-value/khoảng tin cậy, đánh giá điều kiện độc lập, kích thước mẫu và thiết kế dữ liệu.
- [ ] Không diễn giải một hệ số tương quan như bằng chứng can thiệp hoặc quan hệ nhân quả.
- [ ] Kết quả báo n, hệ số, kỳ, nhóm, nguồn và giới hạn.
- [ ] Khuyến nghị nêu bước xác minh, dữ liệu bổ sung hoặc thử nghiệm phù hợp trước quyết định.

**Ghi nhớ:** Covariance mô tả **chiều biến động chung có đơn vị**, Pearson mô tả **liên hệ tuyến tính được chuẩn hóa**, còn Spearman mô tả **liên hệ đơn điệu qua thứ hạng**. Không có hệ số nào thay thế được việc hiểu dữ liệu, kiểm tra scatter plot, phân khúc và xác minh giả định. Trong Data Analytics, thước đo tốt là thước đo **trả lời đúng câu hỏi kinh doanh** và được diễn giải trong đúng giới hạn bằng chứng.
