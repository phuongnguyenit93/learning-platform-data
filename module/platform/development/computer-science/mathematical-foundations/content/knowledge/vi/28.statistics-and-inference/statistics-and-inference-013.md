# Tương quan, hồi quy và giới hạn suy luận nhân quả

Những yêu cầu lớn thường xử lý lâu hơn. Các máy chủ có tải cao thường ghi nhận nhiều lỗi hơn. Những lượt chạy bật một chế độ tối ưu có thể nhanh hơn hoặc chậm hơn các lượt còn lại. Dữ liệu về các mối liên hệ này hữu ích để mô tả và dự đoán, nhưng chưa tự trả lời câu hỏi: **nếu chủ động thay đổi một yếu tố, kết quả sẽ thay đổi bao nhiêu?**

Tương quan tóm tắt một dạng biến động chung. Hồi quy mô hình hóa quan hệ giữa đầu vào và đầu ra. Suy luận nhân quả đặt câu hỏi về tác động của một can thiệp. Bài học xây dựng các công cụ toán học cơ sở rồi chỉ rõ phạm vi kết luận của từng công cụ.

## 1. Ba mục tiêu cần phân biệt

| Mục tiêu | Câu hỏi minh họa | Thông tin cần quan tâm |
|---|---|---|
| Mô tả liên hệ | Tải và thời gian xử lý cùng biến động thế nào? | Phân phối chung, hiệp phương sai, tương quan |
| Dự đoán | Biết kích thước yêu cầu, dự đoán thời gian bao nhiêu? | Quan hệ có điều kiện, mô hình hồi quy, sai số dự đoán |
| Đánh giá can thiệp | Nếu bật tối ưu, thời gian của cùng loại yêu cầu sẽ đổi thế nào? | Thiết kế can thiệp hoặc giả định nhân quả bổ sung |

Một mô hình có thể dự đoán tốt nhờ một dấu hiệu liên quan đến kết quả mà dấu hiệu đó không phải nguyên nhân tạo ra kết quả. Ngược lại, một yếu tố có tác động nhân quả nhưng độ biến động hoặc dữ liệu hạn chế khiến việc dự đoán từng quan sát vẫn khó.

Trước khi chọn công thức, cần xác định câu hỏi thuộc mục tiêu nào. Không nên chuyển từ một kết luận về liên hệ sang một kết luận về can thiệp chỉ bằng cách đổi cách diễn đạt.

## 2. Hiệp phương sai và tương quan Pearson

Cho hai biến ngẫu nhiên X, Y có mômen bậc hai hữu hạn. Hiệp phương sai là:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])].
\]

Khi hai phương sai đều dương, hệ số tương quan Pearson là:

\[
\boxed{
\rho_{X,Y}=
\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)}\sqrt{\operatorname{Var}(Y)}}.
}
\]

Ta có \(-1\le\rho\le1\). Dấu của hệ số diễn tả xu hướng tuyến tính cùng chiều hoặc ngược chiều. Độ lớn gần 1 cho thấy các độ lệch có quan hệ tuyến tính chặt chẽ; gần 0 chỉ cho biết mức liên hệ theo hiệp phương sai nhỏ.

Hệ số không có đơn vị. Đổi từ giây sang mili giây bằng một hệ số dương không thay đổi tương quan, dù làm hiệp phương sai thay đổi. Nếu một biến hằng, phương sai bằng 0 và tương quan theo công thức trên không xác định.

### 2.1. Tương quan mẫu

Với các cặp quan sát \((x_i,y_i)\), đặt:

\[
S_{xx}=\sum_i(x_i-\bar x)^2,
\qquad S_{yy}=\sum_i(y_i-\bar y)^2,
\]

\[
S_{xy}=\sum_i(x_i-\bar x)(y_i-\bar y).
\]

Khi \(S_{xx},S_{yy}>0\), tương quan mẫu là:

\[
\boxed{r=\frac{S_{xy}}{\sqrt{S_{xx}S_{yy}}}.}
\]

Mỗi cặp phải đến từ cùng một đơn vị quan sát. Trộn lại thứ tự một cột có thể giữ nguyên hai phân phối riêng nhưng phá vỡ quan hệ giữa các biến.

r là thống kê từ dữ liệu hữu hạn, không phải tự động bằng tham số \(\rho\) của mô hình. Độ bất định của r còn phụ thuộc cỡ mẫu, cách lấy mẫu và cấu trúc dữ liệu.

## 3. Không tương quan chưa có nghĩa độc lập

Cho X nhận \(-1,0,1\) đều nhau và \(Y=X^2\). Khi đó:

\[
\mathbb E[X]=0,\qquad
\mathbb E[Y]=\frac23,\qquad
\mathbb E[XY]=0.
\]

Do đó hiệp phương sai bằng 0. Hai phương sai dương nên tương quan cũng bằng 0.

Nhưng Y được xác định hoàn toàn từ X. Biết X bằng 0 thì Y chắc chắn bằng 0, trong khi xác suất Y bằng 0 vô điều kiện chỉ là \(1/3\). Hai biến không độc lập.

Ví dụ này cho thấy tương quan Pearson có thể bỏ qua quan hệ phi tuyến. Một đồ thị phân tán có dạng chữ U không được tóm tắt đầy đủ bằng một hệ số r gần 0.

Chiều ngược lại có một kết quả đúng: nếu X, Y độc lập và có mômen bậc hai hữu hạn, chúng có hiệp phương sai bằng 0. Không được đảo kết quả này cho mọi mô hình.

Ngay cả tương quan bằng 1 hoặc \(-1\) cũng chỉ diễn tả một quan hệ affine gần như chắc chắn. Nó không xác định chiều nguyên nhân; một biến có thể là bản đổi đơn vị của biến kia hoặc cả hai cùng được tạo từ một nguồn chung.

## 4. Hồi quy tuyến tính đơn bằng bình phương tối thiểu

Giả sử muốn mô tả Y theo X bằng một đường thẳng:

\[
\widehat y=b_0+b_1x.
\]

Với dữ liệu \((x_i,y_i)\), bình phương tối thiểu chọn hệ số làm nhỏ nhất:

\[
Q(b_0,b_1)=\sum_{i=1}^{n}(y_i-b_0-b_1x_i)^2.
\]

Nếu \(S_{xx}>0\), nghiệm là:

\[
\boxed{\widehat b_1=\frac{S_{xy}}{S_{xx}},
\qquad\widehat b_0=\bar y-\widehat b_1\bar x.}
\]

Để suy ra, đặt đạo hàm của Q theo \(b_0,b_1\) bằng 0. Phương trình theo \(b_0\) cho đường thẳng đi qua \((\bar x,\bar y)\). Thay vào phương trình còn lại cho hệ số góc \(S_{xy}/S_{xx}\).

Nếu mọi x giống nhau thì \(S_{xx}=0\): dữ liệu không có biến động ở X để xác định riêng một hệ số góc. Không được chia cho 0 rồi tiếp tục diễn giải mô hình.

### 4.1. Ý nghĩa hệ số

Hệ số \(\widehat b_1\) có đơn vị của Y chia đơn vị của X. Trong đường dự đoán đã khớp, tăng x một đơn vị làm giá trị dự đoán tăng \(\widehat b_1\) đơn vị Y.

Đó là một diễn giải của **đường mô hình**, chưa phải tác động nhân quả của việc buộc X tăng một đơn vị. Muốn có diễn giải nhân quả cần những giả định hoặc thiết kế phù hợp ở các phần sau.

Hệ số chặn là giá trị đường thẳng tại x bằng 0. Nếu dữ liệu chỉ nằm ở những x lớn hơn 0 nhiều, điểm chặn có thể chỉ phục vụ hình học của đường, không phải một dự đoán thực tế được dữ liệu kiểm chứng tại 0.

## 5. Ví dụ tính đầy đủ đường hồi quy

Một ví dụ nhỏ ghi số đơn vị công việc x và thời gian y tính bằng ms:

| i | x | y |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 2 | 3 |
| 3 | 3 | 7 |

Ta có:

\[
\bar x=2,\qquad\bar y=4,
\]

\[
S_{xx}=(-1)^2+0^2+1^2=2,
\]

\[
S_{xy}=(-1)(-2)+0(-1)+1(3)=5.
\]

Vậy:

\[
\widehat b_1=2.5,
\qquad\widehat b_0=4-2.5\cdot2=-1,
\]

và đường khớp là:

\[
\widehat y=-1+2.5x.
\]

Các giá trị dự đoán và phần dư:

| x | y | \(\widehat y\) | \(e=y-\widehat y\) |
|---|---:|---:|---:|
| 1 | 2 | 1.5 | 0.5 |
| 2 | 3 | 4 | \(-1\) |
| 3 | 7 | 6.5 | 0.5 |

Tổng phần dư bằng 0. Đây là tính chất đại số của bình phương tối thiểu có hệ số chặn trên chính tập dữ liệu đã khớp; không phải bằng chứng mô hình đúng cho các quan sát mới.

Tại x bằng 0, đường dự đoán cho thời gian \(-1\) ms. Giá trị này không có nghĩa thời gian âm là hợp lý. Nó cho thấy không nên kéo dài diễn giải đường khớp sang vùng ngoài dữ liệu mà chưa có mô hình phù hợp.

## 6. Phần dư và hệ số xác định R bình phương

Với hồi quy có hệ số chặn, đặt:

\[
\operatorname{SST}=\sum_i(y_i-\bar y)^2,
\qquad
\operatorname{SSE}=\sum_i(y_i-\widehat y_i)^2.
\]

Khi SST dương:

\[
\boxed{R^2=1-\frac{\operatorname{SSE}}{\operatorname{SST}}.}
\]

Nó so sánh sai số bình phương của mô hình trên tập đã khớp với cách dự đoán mọi y bằng \(\bar y\).

Trong ví dụ:

\[
\operatorname{SST}=4+1+9=14,
\qquad\operatorname{SSE}=0.25+1+0.25=1.5,
\]

nên:

\[
R^2=1-\frac{1.5}{14}=\frac{25}{28}\approx0.893.
\]

Trong hồi quy tuyến tính đơn có hệ số chặn, với hai biến có biến động dương:

\[
\boxed{R^2=r^2.}
\]

Ở đây r bằng \(5/\sqrt{28}\), xấp xỉ 0.945, phù hợp với \(R^2\) vừa tính.

R bình phương cao không chứng minh:

- X gây ra Y.
- Mô hình dự đoán tốt ngoài tập khớp hoặc ngoài miền x đã quan sát.
- Hệ số được ước lượng chính xác từ một mẫu nhỏ.
- Quan hệ tuyến tính là cơ chế sinh dữ liệu đúng.

Trong bình phương tối thiểu có hệ số chặn trên tập đã khớp, R bình phương nằm giữa 0 và 1. Các cách đánh giá khác, như dùng dữ liệu mới với cùng đường đã khớp, có thể cho giá trị âm nếu mô hình kém hơn dự đoán bằng trung bình tham chiếu. Vì vậy cần ghi rõ cách tính và tập dữ liệu dùng để tính.

## 7. Tính đường khớp khác với suy luận về hệ số

Công thức bình phương tối thiểu có thể được tính trên một tập cặp số mà chưa giả sử sai số chuẩn hoặc độc lập. Nhưng muốn đánh giá độ bất định, kiểm định hệ số hoặc dự đoán theo xác suất, cần một mô hình thống kê.

Một mô hình quen thuộc là:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i,
\qquad \mathbb E[\varepsilon_i\mid X_i]=0.
\]

Khi đó:

\[
\mathbb E[Y_i\mid X_i]=\beta_0+\beta_1X_i.
\]

Điều kiện kỳ vọng sai số bằng 0 khi biết X xác định đường thẳng là trung bình có điều kiện. Nếu còn một yếu tố liên quan cả X và Y bị bỏ sót, điều kiện này có thể không phù hợp với mô hình đang viết.

Các công thức sai số chuẩn quen thuộc còn có thể cần những giả thiết như độc lập giữa các quan sát và phương sai có điều kiện không đổi. Sai số chuẩn để trống cấu trúc thời gian hoặc cụm quan sát có thể đánh giá sai mức biến động của hệ số.

Giả định sai số chuẩn thường được dùng để có những phân phối kiểm định chính xác trong mô hình tuyến tính; nó không phải yêu cầu để thực hiện phép tối ưu Q. Những phương pháp xấp xỉ hoặc xử lý phương sai thay đổi có điều kiện riêng và không được thay bằng một nhãn chung “hồi quy”.

Phần dư \(e_i\) tính từ dữ liệu cũng khác sai số mô hình \(\varepsilon_i\). Phần dư phụ thuộc các hệ số đã được ước lượng từ cả mẫu, nên không nên coi chúng là những sai số độc lập đã quan sát trực tiếp.

## 8. Nguồn của một liên hệ quan sát được

Một tương quan giữa X và Y có thể xuất hiện theo nhiều cơ chế:

- X tác động đến Y.
- Y tác động đến X.
- Một yếu tố Z tác động lên cả hai.
- Cách chọn dữ liệu hoặc điều kiện hóa tạo ra liên hệ.
- Một quan hệ toán học hoặc cùng cách tính tạo ra sự gắn kết.

Ví dụ, số máy chủ đang bật và số yêu cầu chờ có thể tương quan dương vì hệ thống tăng số máy khi tải tăng. Từ tương quan đó không thể kết luận bật thêm máy làm hàng đợi dài hơn. Chiều phản hồi từ tải tới quyết định bật máy cần được mô tả.

Một đồ thị nhân quả đơn giản cho yếu tố chung là:

```mermaid
flowchart LR
    Z["Z: độ khó đầu vào"] --> X["X: chế độ được chọn"]
    Z --> Y["Y: thời gian xử lý"]
    X --> Y
```

Trong mô hình này, độ khó ảnh hưởng cả lựa chọn chế độ và thời gian. So sánh trực tiếp Y giữa hai chế độ có thể trộn tác động của chế độ với khác biệt độ khó đầu vào. Z đóng vai trò biến gây nhiễu đối với câu hỏi tác động của X lên Y.

Các mũi tên là giả định về cơ chế, không được xác định chỉ từ một hệ số tương quan. Cần kiến thức về quy trình, thứ tự thời gian hoặc thiết kế thí nghiệm để biện minh cho chúng.

## 9. Nghịch lý Simpson: gộp nhóm có thể đảo chiều liên hệ

Xét dữ liệu thời gian của hai phiên bản trên đầu vào dễ và khó:

| Loại đầu vào | Cũ: số lượt | Cũ: thời gian trung bình | Mới: số lượt | Mới: thời gian trung bình |
|---|---:|---:|---:|---:|
| Dễ | 90 | 10 ms | 10 | 9 ms |
| Khó | 10 | 100 ms | 90 | 90 ms |

Trong từng loại, phiên bản mới nhanh hơn: 9 nhỏ hơn 10, và 90 nhỏ hơn 100. Nhưng trung bình gộp của phiên bản cũ là:

\[
\bar y_{\text{cũ}}=\frac{90\cdot10+10\cdot100}{100}=19\text{ ms}.
\]

Trung bình gộp của phiên bản mới là:

\[
\bar y_{\text{mới}}=\frac{10\cdot9+90\cdot90}{100}=81.9\text{ ms}.
\]

Số gộp có vẻ cho kết luận ngược vì hai phiên bản được đánh giá trên hỗn hợp đầu vào khác nhau. Phiên bản mới chủ yếu nhận đầu vào khó.

Nếu câu hỏi là so sánh ở một phân bố mục tiêu có 50% dễ và 50% khó, các trung bình chuẩn hóa theo cùng trọng số sẽ là:

\[
0.5\cdot10+0.5\cdot100=55\text{ ms},
\]

\[
0.5\cdot9+0.5\cdot90=49.5\text{ ms}.
\]

Đó là so sánh tại cùng hỗn hợp loại đầu vào, khác với hai trung bình gộp ban đầu.

Ví dụ chỉ ra vai trò của trọng số và phân nhóm. Nó chưa tự chứng minh chênh lệch trong từng nhóm là nhân quả: bên trong nhóm vẫn có thể có khác biệt chưa được kiểm soát. Cũng không phải mọi sự đảo chiều đều được giải quyết bằng cách chọn bất kỳ biến nào để phân nhóm; phải gắn cách điều chỉnh với câu hỏi và cấu trúc nguyên nhân.

## 10. Hồi quy nhiều biến và giới hạn của việc điều chỉnh

Một mô hình hồi quy có thêm biến Z có thể viết:

\[
Y=\beta_0+\beta_1X+\beta_2Z+\varepsilon.
\]

Trong đường mô hình, \(\beta_1\) mô tả thay đổi dự đoán của Y khi X tăng một đơn vị và Z được giữ ở cùng giá trị. Diễn giải này là một quan hệ **có điều kiện** trong mô hình đã chọn.

Muốn xem \(\beta_1\) là tác động nhân quả, cần nhiều hơn việc đã đưa Z vào phương trình. Những vấn đề có thể gồm:

- Biến gây nhiễu liên quan chưa được đo hoặc đo sai.
- Dạng tuyến tính không phản ánh quan hệ hoặc tương tác thực sự.
- Thiếu dữ liệu cho cả hai lựa chọn X ở những vùng Z cần so sánh.
- Việc lựa chọn mẫu làm các nhóm không còn so sánh được theo giả định.

Thêm càng nhiều biến cũng không tự tạo suy luận tốt hơn. Một biến có thể nằm trên đường tác động:

\[
X\to M\to Y.
\]

Nếu quan tâm toàn bộ tác động của X lên Y, cố định M có thể loại khỏi phân tích chính phần tác động truyền qua M.

Một cấu trúc khác là:

\[
X\to C\leftarrow U\to Y.
\]

C là một kết quả chung của X và U. Chọn hoặc điều kiện theo C có thể tạo liên hệ giữa X và U, rồi làm X liên hệ với Y theo một đường không có trước khi điều kiện. Đây là lý do không thể xem mọi biến bổ sung đều là biến gây nhiễu cần điều chỉnh.

Các ví dụ trên cho thấy hồi quy là công cụ tính toán và mô hình hóa; lựa chọn biến để điều chỉnh phải dựa trên câu hỏi nhân quả và giả định cơ chế, không chỉ dựa vào khả năng làm R bình phương tăng.

## 11. Câu hỏi nhân quả qua kết quả tiềm năng

Gọi A là lựa chọn áp dụng tối ưu, với A bằng 1 nếu bật và 0 nếu tắt. Với mỗi đơn vị nghiên cứu, định nghĩa:

- \(Y(1)\): thời gian nếu đơn vị đó được áp dụng tối ưu.
- \(Y(0)\): thời gian nếu đơn vị đó không được áp dụng tối ưu.

Tác động trên đơn vị là:

\[
Y(1)-Y(0),
\]

và tác động trung bình trong tổng thể mục tiêu là:

\[
\boxed{\tau=\mathbb E[Y(1)-Y(0)].}
\]

Hiệu âm nghĩa là tối ưu làm thời gian giảm theo quy ước này.

Vấn đề cốt lõi là trong một tình huống quan sát cụ thể, ta chỉ thấy kết quả tương ứng với lựa chọn đã áp dụng. Kết quả của cùng đơn vị trong tình huống còn lại là phản thực, không được quan sát trực tiếp trong chính tình huống đó.

Một hiệu quan sát:

\[
\mathbb E[Y\mid A=1]-\mathbb E[Y\mid A=0]
\]

so sánh hai nhóm thực tế. Nó có thể khác \(\tau\) vì hai nhóm có các kết quả tiềm năng khác nhau ngay từ trước khi áp dụng lựa chọn.

### 11.1. Vì sao phân công ngẫu nhiên hữu ích?

Nếu lựa chọn A được phân công ngẫu nhiên và độc lập với các kết quả tiềm năng:

\[
A\perp (Y(0),Y(1)),
\]

với cả hai xác suất phân công đều dương, thì cùng các điều kiện như kết quả quan sát đúng với lựa chọn được áp dụng, ta có:

\[
\mathbb E[Y\mid A=a]=\mathbb E[Y(a)].
\]

Do đó hiệu hai trung bình nhóm bằng tác động trung bình trong mô hình.

Cần xác định rõ can thiệp và đơn vị nghiên cứu. Nếu việc bật tối ưu cho một yêu cầu làm thay đổi thời gian của những yêu cầu khác qua bộ nhớ đệm hoặc tài nguyên chung, các kết quả tiềm năng phải phản ánh cấu trúc tương tác đó. Không được giữ nguyên một mô hình từng đơn vị không ảnh hưởng nhau nếu cơ chế thực tế có ảnh hưởng chéo.

Phân công ngẫu nhiên giúp tạo khả năng so sánh về nguyên nhân; nó không đồng nghĩa mẫu thí nghiệm tự đại diện mọi môi trường triển khai. Câu hỏi mở rộng kết quả sang tổng thể khác vẫn cần xét riêng.

## 12. So sánh thuật toán bằng thiết kế có chủ đích

Trong thí nghiệm phần mềm, có thể cải thiện khả năng diễn giải bằng cách:

1. Xác định đầu vào và môi trường mục tiêu.
2. Giữ các điều kiện cần thiết có thể so sánh giữa hai phiên bản.
3. Phân công ngẫu nhiên lựa chọn hoặc thứ tự chạy khi phù hợp.
4. Ghép cặp các phép đo trên cùng đầu vào nếu thiết kế cho phép.
5. Ghi lại trạng thái như tải, warm-up, bộ nhớ đệm và những tác động còn lại.
6. Xác định đơn vị độc lập và cách xử lý ảnh hưởng giữa các lượt.

Chạy cả hai phiên bản trên cùng đầu vào giúp so sánh trong cùng loại nhiệm vụ, nhưng không làm mọi điều kiện tự giống nhau. Một phiên bản chạy sau có thể hưởng bộ nhớ đệm hoặc chịu tải khác. Hai phép đo tuần tự không phải hai kết quả tiềm năng của cùng một trạng thái hoàn toàn bất biến nếu chính lượt đầu đã làm thay đổi trạng thái.

Nếu mục tiêu là mô tả khả năng dự đoán, cần đánh giá trên dữ liệu chưa dùng để khớp mô hình. Nếu mục tiêu là tác động can thiệp, cần thiết kế hoặc giả định nhận dạng nhân quả. Chỉ tăng độ phức tạp của mô hình hồi quy không thay thế hai yêu cầu này.

Một kết quả có độ chính xác lấy mẫu cao vẫn có thể trả lời sai câu hỏi nếu chọn sai tổng thể hoặc dùng một tương quan quan sát như tác động can thiệp.

## 13. Cách trình bày kết quả đúng phạm vi

Có thể dùng những cách viết gắn với mức kết luận:

- “Trong mẫu, kích thước yêu cầu và thời gian có tương quan Pearson r.”
- “Đường hồi quy dự đoán tăng b ms khi kích thước tăng một đơn vị trong miền dữ liệu.”
- “Sau khi điều chỉnh các biến đã nêu, hệ số có điều kiện được ước lượng là b.”
- “Trong thiết kế phân công ngẫu nhiên và theo các giả định đã nêu, hiệu trung bình ước lượng tác động của việc bật tối ưu.”

Những câu này có phạm vi khác nhau. Cần nêu đơn vị, cỡ mẫu, mức bất định và điều kiện của mô hình để người đọc đánh giá kết luận.

Khi báo cáo tương quan hoặc hồi quy, những câu hỏi kiểm tra hữu ích gồm:

| Câu hỏi | Vì sao cần hỏi? |
|---|---|
| Hai cột có ghép đúng cùng quan sát không? | Quan hệ phụ thuộc nằm ở các cặp |
| Có nhóm hoặc cấu trúc thời gian không? | Có thể thay đổi liên hệ và sai số chuẩn |
| Có quan hệ phi tuyến hoặc điểm ảnh hưởng lớn không? | Một đường hoặc một hệ số có thể tóm tắt không đủ |
| Có dự đoán ngoài miền đã quan sát không? | Đường khớp chưa được kiểm chứng ở vùng đó |
| Mục tiêu là dự đoán hay can thiệp? | Hai câu hỏi cần các giả định khác nhau |
| Biến điều chỉnh có vai trò gì trong cơ chế? | Điều chỉnh sai biến có thể làm sai mục tiêu |

## 14. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi tương quan bằng 0 là độc lập | Quan hệ phi tuyến có thể tồn tại | Xét phân phối chung và cấu trúc quan hệ |
| Coi tương quan lớn là nhân quả | Có thể có nguyên nhân chung hoặc chiều ngược | Nêu cơ chế hoặc thiết kế can thiệp phù hợp |
| Coi hệ số hồi quy luôn là tác động của việc thay X | Hệ số có thể chỉ mô tả liên hệ có điều kiện | Phân biệt dự đoán với can thiệp |
| Coi R bình phương cao xác nhận mô hình nguyên nhân | Chỉ tóm tắt độ khớp theo tiêu chí đã dùng | Xét thiết kế và giả định ngoài dữ liệu khớp |
| Trộn lại các cột rồi tính liên hệ | Phá ghép cặp quan sát | Giữ đúng khóa hoặc chỉ số quan sát |
| Dự đoán quá xa miền x mà không xét mô hình | Đường thẳng có thể cho giá trị vô lý | Giới hạn diễn giải và kiểm tra cơ chế |
| Coi phần dư là sai số mô hình độc lập đã quan sát | Phần dư dùng hệ số ước lượng từ cùng mẫu | Phân biệt đại lượng khớp và đại lượng mô hình |
| Gộp nhóm khác thành phần rồi so sánh trực tiếp | Trọng số có thể đảo chiều liên hệ | Xác định phân bố mục tiêu và vai trò của nhóm |
| Thêm mọi biến vào hồi quy để loại gây nhiễu | Có thể điều chỉnh qua trung gian hoặc biến chọn mẫu | Chọn biến từ cấu trúc nguyên nhân đã biện minh |
| Coi phân công ngẫu nhiên là đại diện mọi tổng thể | Khả năng so sánh và khả năng khái quát khác nhau | Nêu đúng đối tượng của thí nghiệm |

## 15. Bài tập tự kiểm tra

### Bài 1: Tương quan sau đổi đơn vị

Thời gian Y đổi từ giây sang mili giây thành \(Y'=1000Y\). Hệ số tương quan Pearson giữa X và Y có đổi không, nếu các phương sai dương và hữu hạn?

**Lời giải:** Không. Hiệp phương sai nhân 1000, SD của Y cũng nhân 1000, nên các hệ số triệt tiêu trong tỉ số. Hệ số góc hồi quy Y theo X thì nhân 1000 vì đơn vị đầu ra đã đổi.

### Bài 2: Một quan hệ phi tuyến

X nhận \(-1,0,1\) đều nhau và \(Y=X^2\). Tương quan bằng 0 có chứng minh không thể dự đoán Y từ X không?

**Lời giải:** Không. Y được xác định đúng từ X bằng phép bình phương. Tương quan Pearson chỉ tóm tắt một dạng liên hệ tuyến tính.

### Bài 3: Tính hệ số đường thẳng

Với dữ liệu \((1,2),(2,3),(3,7)\), biết \(S_{xy}=5\), \(S_{xx}=2\), \(\bar x=2\), \(\bar y=4\). Tìm đường bình phương tối thiểu có hệ số chặn.

**Lời giải:** Hệ số góc bằng 2.5, hệ số chặn bằng \(4-2.5\cdot2=-1\). Đường là \(\widehat y=-1+2.5x\).

### Bài 4: Đọc R bình phương

Một hồi quy có R bình phương bằng 0.99 trên tập đã khớp. Có thể kết luận tăng X chủ động chắc chắn tạo ra thay đổi của Y theo hệ số đã ước lượng không?

**Lời giải:** Không. R bình phương đo độ khớp theo tiêu chí trên tập dữ liệu đó, không chứng minh cơ chế can thiệp hoặc loại bỏ gây nhiễu.

### Bài 5: Trung bình gộp và hỗn hợp đầu vào

Một phiên bản nhận chủ yếu đầu vào dễ, phiên bản khác nhận chủ yếu đầu vào khó. So sánh thời gian trung bình gộp có tự cho tác động nhân quả của phiên bản không?

**Lời giải:** Không. Khác biệt có thể phản ánh hỗn hợp đầu vào. Cần xác định phân bố mục tiêu và thiết kế so sánh phù hợp; điều chỉnh loại đầu vào cũng chỉ đủ khi những giả định cần thiết khác được thỏa mãn.

### Bài 6: Phân công ngẫu nhiên và tổng thể mục tiêu

Một thí nghiệm phân công ngẫu nhiên phiên bản xử lý trên máy thử nghiệm. Điều đó có tự bảo đảm cùng tác động ở mọi phần cứng và mọi nhóm đầu vào tương lai không?

**Lời giải:** Không. Thiết kế giúp so sánh tác động trong mô hình và phạm vi thí nghiệm. Khái quát sang môi trường hoặc đầu vào khác cần thêm căn cứ.

## 16. Các điểm cần ghi nhớ

Tương quan Pearson tóm tắt biến động tuyến tính chung; bằng 0 không loại bỏ mọi phụ thuộc. Hồi quy bình phương tối thiểu tạo một quy tắc dự đoán theo tiêu chí sai số, còn suy luận về hệ số và quan sát mới cần mô hình xác suất bổ sung.

Một quan hệ quan sát có thể đến từ tác động trực tiếp, chiều ngược, yếu tố chung hoặc cách chọn dữ liệu. Hệ số hồi quy, p-value hay R bình phương không tự xác định một tác động nhân quả.

Muốn trả lời câu hỏi can thiệp, cần định nghĩa rõ tác động mục tiêu và biện minh thiết kế hoặc giả định làm các nhóm có thể so sánh. Trong các bài toán thuật toán và hệ thống, giữ đúng cặp quan sát, hỗn hợp đầu vào và trạng thái thực nghiệm là cơ sở để kết luận phản ánh đúng câu hỏi đã đặt.