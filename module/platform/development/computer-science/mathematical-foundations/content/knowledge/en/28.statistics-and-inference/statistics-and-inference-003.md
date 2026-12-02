# Trung bình, trung vị, phân vị và các thước đo phân tán

Một hệ thống có thời gian phản hồi trung bình thấp vẫn có thể khiến một nhóm yêu cầu chờ rất lâu. Hai tập dữ liệu có cùng trung vị cũng có thể khác nhau rõ rệt về mức dao động. Một con số tóm tắt chỉ hữu ích khi ta hiểu nó đo khía cạnh nào của dữ liệu.

**Trung bình, trung vị và phân vị** mô tả vị trí hoặc ngưỡng của phân bố. **Phương sai, độ lệch chuẩn, khoảng tứ phân vị và các thước đo phân tán khác** mô tả mức độ trải rộng. Chúng bổ sung cho nhau, không phải những tên gọi thay thế cho cùng một đại lượng.

Trong chương **Thống kê và suy luận**, bài học này xây dựng các công thức từ dữ liệu hữu hạn, giải thích quy ước tính và liên hệ với việc báo cáo thời gian chạy, số yêu cầu hoặc kết quả đo. Trọng tâm là lựa chọn thước đo theo câu hỏi, giữ đúng đơn vị và phân biệt mô tả mẫu với suy luận về một quần thể lớn hơn.

## 1. Dữ liệu, thứ tự và mục tiêu mô tả

Cho \(n\ge1\) quan sát số:

\[
x_1,x_2,\ldots,x_n.
\]

Ký hiệu dữ liệu được sắp tăng dần là:

\[
x_{(1)}\le x_{(2)}\le\cdots\le x_{(n)}.
\]

Chỉ số trong ngoặc tròn chỉ vị trí sau khi sắp thứ tự, không phải thời điểm thu thập ban đầu.

Trước khi tính, cần xác định:

- Các giá trị đo cùng đại lượng và cùng đơn vị không?
- Mỗi quan sát đại diện cho một yêu cầu, một người dùng hay một nhóm?
- Có dữ liệu thiếu, giá trị bị chặn hoặc chỉ những trường hợp được chọn mới được ghi lại không?
- Đang mô tả đúng tập dữ liệu này hay muốn suy luận về hệ thống tạo dữ liệu?

Bài học dùng một tập dữ liệu xuyên suốt, có thể xem là thời gian của bảy lần chạy, đơn vị mili giây:

\[
2,3,3,4,5,7,18.
\]

Tập này có phần lớn giá trị gần nhau và một giá trị lớn ở phía phải. Nó giúp thấy rõ những thước đo khác nhau phản ứng ra sao.

## 2. Trung bình cộng: chia đều tổng giá trị

**Trung bình cộng** là:

\[
\boxed{\overline x=\frac1n\sum_{i=1}^{n}x_i.}
\]

Với dữ liệu ví dụ:

\[
\overline x=\frac{2+3+3+4+5+7+18}{7}=6\text{ ms}.
\]

Trung bình có cùng đơn vị với dữ liệu. Nó giữ quan hệ trực tiếp với tổng:

\[
\sum_i x_i=n\overline x.
\]

Vì vậy, trung bình hữu ích khi quan tâm tổng công việc, tổng chi phí hoặc mức tải bình quân trên mỗi quan sát.

### 2.1. Ý nghĩa cân bằng bình phương sai lệch

Với mọi số \(a\):

\[
\sum_i(x_i-a)^2
=\sum_i(x_i-\overline x)^2+n(a-\overline x)^2.
\]

Hạng cuối không âm và bằng 0 khi \(a=\overline x\). Do đó, trung bình là điểm làm tổng bình phương khoảng cách tới dữ liệu nhỏ nhất.

Cách đo bình phương đặt trọng số lớn lên sai lệch lớn. Điều này liên hệ với việc trung bình nhạy với các giá trị cực đoan.

### 2.2. Ảnh hưởng của một giá trị lớn

Nếu thay 18 bằng 180, dữ liệu trở thành:

\[
2,3,3,4,5,7,180.
\]

Trung bình mới là:

\[
\frac{204}{7}\approx29{,}14\text{ ms}.
\]

Sáu quan sát đầu không đổi, nhưng trung bình tăng mạnh. Đây không phải lỗi của công thức: tổng thời gian thật sự đã tăng rất nhiều. Vấn đề là liệu câu hỏi đang hỏi tổng chi phí bình quân hay một giá trị đại diện cho phần lớn các quan sát.

## 3. Trung bình có trọng số và việc gộp nhóm

Nếu mỗi giá trị \(x_i\) đại diện cho trọng số \(w_i\ge0\), với \(\sum_iw_i>0\), trung bình có trọng số là:

\[
\boxed{\overline x_w=\frac{\sum_iw_ix_i}{\sum_iw_i}.}
\]

Với bảng tần số, \(w_i\) có thể là số lần giá trị xuất hiện. Với các nhóm, trọng số có thể là số quan sát của từng nhóm.

### Ví dụ gộp thời gian theo nhóm

Có hai nhóm yêu cầu:

| Nhóm | Số yêu cầu | Thời gian trung bình |
|---|---:|---:|
| A | 100 | 10 ms |
| B | 900 | 100 ms |

Trung bình của toàn bộ 1000 yêu cầu là:

\[
\frac{100\cdot10+900\cdot100}{1000}=91\text{ ms}.
\]

Lấy \((10+100)/2=55\) sẽ cho trọng số ngang nhau cho hai nhóm, không phải cho từng yêu cầu.

Cả hai phép tính có thể trả lời những câu hỏi khác nhau. Nếu mục tiêu là thời gian trung bình của một yêu cầu trong toàn bộ dữ liệu, cần trọng số theo số yêu cầu. Nếu mỗi người dùng cần có trọng số bằng nhau, trong khi số yêu cầu mỗi người khác nhau, phải định nghĩa thống kê theo mục tiêu đó.

## 4. Trung vị: vị trí giữa theo thứ tự

**Trung vị mẫu** theo quy ước thông dụng là:

\[
\boxed{
\operatorname{med}(x)=
\begin{cases}
x_{((n+1)/2)},&n\text{ lẻ},\\
\dfrac{x_{(n/2)}+x_{(n/2+1)}}2,&n\text{ chẵn}.
\end{cases}
}
\]

Với bảy giá trị ví dụ, quan sát thứ tư là 4:

\[
\operatorname{med}(x)=4\text{ ms}.
\]

Một trung vị chia dữ liệu sao cho ít nhất một nửa quan sát không lớn hơn nó và ít nhất một nửa không nhỏ hơn nó.

### 4.1. Trung vị và sai lệch tuyệt đối

Các trung vị làm nhỏ nhất tổng khoảng cách tuyệt đối:

\[
\sum_i|x_i-a|.
\]

Nếu số quan sát chẵn, mọi điểm trong khoảng giữa hai quan sát trung tâm đều là một nghiệm tối ưu cho bài toán này. Quy ước lấy trung bình hai điểm giữa chọn ra một giá trị cụ thể trong khoảng đó.

Điều này khác với bài toán bình phương sai lệch của trung bình.

### 4.2. Khả năng chống chịu với giá trị cực đoan

Thay 18 bằng 180 không làm thay đổi thứ tự của những quan sát trung tâm trong ví dụ. Trung vị vẫn là 4.

Trung vị thường ổn định hơn trước một số ít giá trị cực đoan. Nhưng nó không giữ thông tin về tổng chi phí và không mô tả phần đuôi. Nếu chỉ báo cáo trung vị, một số yêu cầu rất chậm có thể bị che khuất.

Không có thước đo nào tốt cho mọi mục tiêu: trung bình hữu ích cho tổng, trung vị hữu ích cho vị trí giữa theo thứ tự.

## 5. Phân vị: ngưỡng theo tỷ lệ tích lũy

Phân vị mức \(p\), với \(0<p<1\), tìm một ngưỡng tương ứng với mức tích lũy \(p\) của phân bố.

Với biến ngẫu nhiên \(X\) có CDF \(F\), một định nghĩa phổ biến là:

\[
\boxed{Q(p)=\inf\{x:F(x)\ge p\}.}
\]

Với dữ liệu hữu hạn, CDF thực nghiệm là:

\[
\widehat F_n(t)=\frac1n\sum_{i=1}^{n}\mathbf1_{\{x_i\le t\}}.
\]

Nếu dùng nghịch đảo tổng quát của CDF này:

\[
\boxed{\widehat Q(p)=x_{(\lceil np\rceil)},\qquad 0<p\le1.}
\]

Ta thường mở rộng \(\widehat Q(0)=x_{(1)}\).

Phân vị 25%, 50%, 75% lần lượt được gọi là tứ phân vị dưới, phân vị giữa và tứ phân vị trên. Các tên như p90, p95, p99 chỉ các mức 90%, 95%, 99%.

### 5.1. Ví dụ theo nghịch đảo CDF thực nghiệm

Với \(2,3,3,4,5,7,18\):

\[
\widehat Q(0{,}25)=x_{(2)}=3,
\]

\[
\widehat Q(0{,}5)=x_{(4)}=4,
\]

\[
\widehat Q(0{,}75)=x_{(6)}=7.
\]

CDF có bước nhảy, nên tỷ lệ tại ngưỡng có thể vượt mức mục tiêu. Không nhất thiết tồn tại \(q\) thỏa \(\widehat F_n(q)=p\) chính xác.

## 6. Các phần mềm có thể dùng quy ước phân vị khác nhau

Một cách phổ biến khác là nội suy theo vị trí:

\[
h=1+(n-1)p.
\]

Nếu \(h=j+\gamma\), với \(j=\lfloor h\rfloor\), \(0\le\gamma<1\), giá trị được tính bằng:

\[
(1-\gamma)x_{(j)}+\gamma x_{(j+1)},
\]

với xử lý trực tiếp hai đầu khi \(p=0,1\). Cách này không giống nghịch đảo bậc thang của CDF thực nghiệm.

Với ví dụ bảy quan sát:

- Mức 25% có \(h=2{,}5\), nội suy giữa 3 và 3 nên vẫn bằng 3.
- Mức 75% có \(h=5{,}5\), nội suy giữa 5 và 7 nên bằng 6.

Vì vậy, cùng dữ liệu có thể cho tứ phân vị trên bằng 7 hoặc 6 tùy quy ước.

### 6.1. Trung vị chẵn và phân vị 50%

Với dữ liệu \(1,2,10,20\):

- Trung vị thông dụng bằng \((2+10)/2=6\).
- Nghịch đảo CDF thực nghiệm tại \(p=0{,}5\) bằng quan sát thứ hai, tức 2.
- Quy tắc nội suy ở trên cho 6.

Đây là khác biệt quy ước, không tự động là lỗi tính toán. Khi báo cáo hoặc đối chiếu kết quả, cần ghi phương pháp tính thay vì chỉ nêu từ “phân vị”.

### 6.2. Phân vị đuôi cần đủ thông tin

Với bảy quan sát, phân vị 99% theo nghịch đảo thực nghiệm chính là giá trị lớn nhất. Nó mô tả tập dữ liệu hiện có nhưng chứa rất ít thông tin về đuôi của hệ thống ngoài mẫu.

Một p99 ổn định cần cách lấy mẫu phù hợp và đủ dữ liệu liên quan phần đuôi. Nội suy không tạo thêm những quan sát chưa thu thập được.

Không lấy trung bình p99 của các nhóm để coi là p99 của dữ liệu gộp. Khác trung bình có trọng số, phân vị thường cần thông tin thứ tự hoặc phân bố của toàn bộ dữ liệu.

## 7. Khoảng biến thiên: nhìn hai đầu dữ liệu

**Khoảng biến thiên** là:

\[
\boxed{R=x_{(n)}-x_{(1)}.}
\]

Trong ví dụ:

\[
R=18-2=16\text{ ms}.
\]

Ưu điểm là đơn giản và cho biết độ rộng từ nhỏ nhất đến lớn nhất trong mẫu. Hạn chế là nó chỉ dùng hai quan sát và rất nhạy với ngoại lệ cũng như kích thước mẫu.

Thay 18 bằng 180 làm khoảng biến thiên tăng lên 178 ms. Điều này phản ánh đầu đuôi thay đổi mạnh, nhưng không nói sáu quan sát còn lại phân bố ra sao.

Giá trị lớn nhất của mẫu không phải một cận trên chắc chắn cho mọi giá trị tương lai.

## 8. Phương sai và độ lệch chuẩn

### 8.1. Phương sai mô tả tập dữ liệu

Nếu chọn đều một quan sát từ chính tập dữ liệu, phương sai của phân bố thực nghiệm là:

\[
\boxed{v_n=\frac1n\sum_{i=1}^{n}(x_i-\overline x)^2.}
\]

Độ lệch chuẩn tương ứng là:

\[
\boxed{d_n=\sqrt{v_n}.}
\]

Phương sai có đơn vị bình phương; độ lệch chuẩn có cùng đơn vị với dữ liệu.

Với ví dụ có trung bình 6, tổng bình phương sai lệch là:

\[
16+9+9+4+1+1+144=184.
\]

Vì vậy:

\[
v_n=\frac{184}{7}\approx26{,}29\text{ ms}^2,
\]

\[
d_n\approx5{,}13\text{ ms}.
\]

### 8.2. Phương sai mẫu để ước lượng quần thể

Một công thức khác là:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\overline x)^2,\qquad n\ge2.}
\]

Với dữ liệu ví dụ:

\[
s^2=\frac{184}{6}\approx30{,}67\text{ ms}^2,
\qquad s\approx5{,}54\text{ ms}.
\]

Nếu dữ liệu là mẫu độc lập và cùng phân bố từ một quần thể có phương sai hữu hạn, thống kê dùng mẫu số \(n-1\) là ước lượng không chệch của phương sai quần thể.

Mẫu số \(n\) và \(n-1\) phục vụ hai mục tiêu khác nhau. Không nên nói một công thức luôn đúng và công thức kia luôn sai mà không nêu đang mô tả dữ liệu hay ước lượng tham số.

Độ lệch chuẩn mẫu \(s\), là căn của ước lượng phương sai, không tự trở thành một ước lượng không chệch của độ lệch chuẩn chỉ vì \(s^2\) không chệch.

### 8.3. Tính chất và giới hạn diễn giải

- Phương sai và độ lệch chuẩn không âm.
- Với dữ liệu hữu hạn, độ lệch chuẩn bằng 0 khi và chỉ khi mọi giá trị bằng nhau.
- Các sai lệch lớn đóng góp theo bình phương, nên một ngoại lệ có thể ảnh hưởng mạnh.
- Độ lệch chuẩn tự nó không cho một tỷ lệ cố định của dữ liệu nằm trong một hay hai độ lệch chuẩn quanh trung bình.

Những quy tắc phần trăm quen thuộc của phân phối chuẩn cần giả thiết phù hợp về phân bố. Không áp chúng cho một tập dữ liệu lệch chỉ vì đã tính được trung bình và độ lệch chuẩn.

## 9. Khoảng tứ phân vị và độ lệch tuyệt đối trung vị

### 9.1. Khoảng tứ phân vị

Đặt \(Q_1,Q_3\) là các phân vị 25% và 75% theo một quy tắc đã chọn. **Khoảng tứ phân vị** là:

\[
\boxed{\operatorname{IQR}=Q_3-Q_1.}
\]

Nó mô tả độ rộng của vùng giữa theo các ngưỡng tứ phân vị. Với dữ liệu ví dụ:

- Theo nghịch đảo CDF thực nghiệm: \(Q_1=3,Q_3=7\), IQR bằng 4 ms.
- Theo quy tắc nội suy ở phần trước: \(Q_1=3,Q_3=6\), IQR bằng 3 ms.

IQR ít chịu tác động của một vài giá trị cực đoan hơn khoảng biến thiên và độ lệch chuẩn. Nhưng nó cũng không mô tả toàn bộ phần đuôi.

### 9.2. Độ lệch tuyệt đối trung vị

Một thước đo bền vững khác là **MAD**:

\[
\boxed{\operatorname{MAD}=\operatorname{med}_i\bigl|x_i-\operatorname{med}(x)\bigr|.}
\]

Trong ví dụ, trung vị bằng 4. Các độ lệch tuyệt đối là:

\[
2,1,1,0,1,3,14.
\]

Sắp lại:

\[
0,1,1,1,2,3,14,
\]

nên MAD bằng 1 ms.

Một số quy trình nhân MAD với một hệ số để hiệu chỉnh theo một phân bố tham chiếu. Nếu dùng dạng đã hiệu chỉnh, cần ghi rõ hệ số và mục đích. MAD nguyên bản ở đây chỉ là trung vị của các độ lệch tuyệt đối.

### 9.3. Bền vững không nghĩa là không thể bằng 0

Nếu nhiều quan sát trùng nhau, MAD hoặc IQR có thể bằng 0 dù dữ liệu không hoàn toàn hằng. Ví dụ \(0,0,0,1,2\) có MAD bằng 0.

Do đó, không suy “mọi giá trị giống nhau” chỉ từ MAD bằng 0, và không chia cho MAD hoặc IQR khi chúng bằng 0 trong một công thức chuẩn hóa.

## 10. Đánh dấu ngoại lệ không phải tự động xóa dữ liệu

Một quy tắc thăm dò thường dùng các hàng rào:

\[
Q_1-1{,}5\operatorname{IQR},
\qquad
Q_3+1{,}5\operatorname{IQR}.
\]

Các giá trị vượt ngoài được đánh dấu để xem xét. Với quy ước nghịch đảo trong ví dụ, hai hàng rào là:

\[
3-1{,}5\cdot4=-3,
\qquad
7+1{,}5\cdot4=13.
\]

Giá trị 18 vượt hàng rào trên.

Nhưng một quan sát khác biệt có thể là:

- Một lỗi đo hoặc lỗi đơn vị.
- Một trường hợp hợp lệ nhưng hiếm.
- Dấu hiệu của một nhóm hoặc một chế độ khác.
- Một giá trị quan trọng nhất đối với câu hỏi đang phân tích.

Không xóa tự động chỉ để trung bình hoặc đồ thị trông ổn định hơn. Cần giải thích nguyên nhân và quy tắc xử lý, đồng thời xem việc loại bỏ có làm đổi quần thể mục tiêu hay không.

Nếu đo trải nghiệm yêu cầu chậm, các giá trị ở đuôi có thể chính là đối tượng cần nghiên cứu, thay vì nhiễu cần bỏ.

## 11. Hệ số biến thiên và thay đổi thang đo

Khi dữ liệu có thang tỷ lệ phù hợp, trung bình dương và có ý nghĩa, một thước đo phân tán tương đối là:

\[
\boxed{\operatorname{CV}=\frac{\text{độ lệch chuẩn}}{\text{trung bình}}.}
\]

Có thể nhân 100 để viết theo phần trăm. Ví dụ, trung bình thời gian 100 ms và độ lệch chuẩn 12 ms cho CV bằng 0,12, hay 12%.

CV không phải xác suất một yêu cầu bị chậm hoặc xác suất lệch quá một ngưỡng.

### 11.1. Khi nào cần thận trọng?

- Trung bình bằng 0 làm tỷ số không xác định.
- Trung bình rất gần 0 làm tỷ số thiếu ổn định và khó diễn giải.
- Với thang đo có gốc tùy ý, như nhiệt độ Celsius, CV không giữ được ý nghĩa qua thay đổi gốc.
- Cần nêu dùng độ lệch chuẩn mô tả theo \(n\) hay mẫu theo \(n-1\).

### 11.2. Quy luật đổi đơn vị

Với \(y_i=ax_i+b\):

\[
\overline y=a\overline x+b,
\]

\[
\operatorname{Var}(y)=a^2\operatorname{Var}(x),
\]

\[
\operatorname{SD}(y)=|a|\operatorname{SD}(x).
\]

Với \(a>0\), trung vị và các phân vị theo các quy tắc đã nêu cũng đổi thành \(aQ+b\); IQR và MAD nhân với \(a\).

Đổi mili giây sang giây làm trung bình và độ lệch chuẩn chia 1000, phương sai chia \(1000^2\). CV giữ nguyên khi chỉ nhân toàn bộ dữ liệu với một hệ số dương, nhưng có thể đổi khi cộng một hằng số.

## 12. Chọn bộ thước đo theo câu hỏi

Không cần chọn duy nhất một con số. Một bộ nhỏ nhưng phù hợp thường có ích hơn.

| Câu hỏi | Thước đo nên xem |
|---|---|
| Tổng chi phí bình quân trên mỗi quan sát | Trung bình, cùng số quan sát |
| Giá trị ở giữa theo thứ tự | Trung vị |
| Phần lớn yêu cầu có hoàn thành trước ngưỡng không? | Phân vị liên quan và tỷ lệ vượt ngưỡng |
| Mức dao động quanh trung bình | Độ lệch chuẩn hoặc phương sai |
| Độ rộng vùng trung tâm khi có ngoại lệ | IQR, có thể kèm MAD |
| Những giá trị lớn nhất trong mẫu | Cực trị, khoảng biến thiên và bối cảnh |
| So sánh độ dao động tương đối của đại lượng có thang tỷ lệ | CV khi điều kiện phù hợp |

Với thời gian phản hồi lệch phải, có thể báo cáo số quan sát, trung bình, trung vị, p95 hoặc p99 theo mục tiêu, kèm một thước đo phân tán. Cần giữ cửa sổ quan sát, đơn vị và quy tắc phân vị nhất quán khi so sánh.

Hai tập dữ liệu có thể cùng trung bình và độ lệch chuẩn nhưng khác hình dạng. Khi phân bố nhiều đỉnh hoặc có nhóm rõ rệt, nên xem thêm bảng tần số, biểu đồ hoặc kết quả theo nhóm. Những số tóm tắt không thay thế toàn bộ phân bố.

### Độ lệch chuẩn khác sai số chuẩn

Độ lệch chuẩn mô tả độ dao động giữa các quan sát. Dưới mô hình lấy mẫu i.i.d. với phương sai hữu hạn, sai số chuẩn của trung bình được ước lượng bằng \(s/\sqrt n\).

Một trung bình có thể được ước lượng rất chính xác trong khi các quan sát riêng lẻ vẫn phân tán mạnh. Không dùng sai số chuẩn nhỏ để kết luận từng yêu cầu có thời gian gần nhau.

## 13. Tính toán và tính ổn định trong chương trình

Đếm dữ liệu, tính tổng và trung bình có thể thực hiện trong một lượt duyệt. Để có trung vị và phân vị chính xác, một cách đơn giản là sắp thứ tự rồi áp đúng quy tắc đã chọn.

- Trung bình: \(O(n)\) thời gian.
- Phương sai: \(O(n)\) thời gian với cách tính phù hợp.
- Sắp thứ tự để đọc nhiều phân vị: thường \(O(n\log n)\) thời gian.

Không nhất thiết phải tính phương sai bằng hiệu của hai số lớn:

\[
\frac1n\sum_i x_i^2-\overline x^2.
\]

Công thức đúng về đại số nhưng có thể mất độ chính xác khi hai hạng lớn và gần nhau. Một cách cập nhật ổn định hơn lưu trung bình và tổng bình phương sai lệch:

```text
count = 0
mean = 0
M2 = 0

for each x:
    count = count + 1
    delta = x - mean
    mean = mean + delta / count
    deltaAfter = x - mean
    M2 = M2 + delta * deltaAfter

if count == 0:
    không có trung bình hoặc phân vị để báo cáo
else:
    descriptiveVariance = M2 / count

if count >= 2:
    sampleVariance = M2 / (count - 1)
```

Trong số học chính xác, `M2` là tổng \(\sum_i(x_i-\overline x)^2\). Cách này dùng bộ nhớ hằng cho trung bình và phương sai. Nó không đồng thời cung cấp trung vị hoặc các phân vị chính xác của một luồng không lưu dữ liệu.

Khi dữ liệu quá lớn và dùng một cấu trúc xấp xỉ phân vị, cần ghi rõ đó là xấp xỉ và loại sai số mà phương pháp kiểm soát. Một p99 xấp xỉ không thể được so như thể cùng quy tắc và cùng độ chính xác với mọi báo cáo khác.

### Trường hợp thiếu hoặc quá ít dữ liệu

- \(n=0\): trung bình, trung vị và phân vị mẫu chưa được xác định.
- \(n=1\): phương sai mô tả bằng 0, nhưng phương sai mẫu theo \(n-1\) chưa được xác định.
- Dữ liệu thiếu không tự đồng nghĩa giá trị bằng 0.
- Giá trị hết hạn bị ghi thành thời gian chờ tối đa là dữ liệu bị chặn, cần phân biệt với thời gian hoàn thành thật.

Những quy tắc xử lý này ảnh hưởng ý nghĩa thống kê, không chỉ là chi tiết triển khai.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Trung bình luôn là giá trị điển hình cho mọi phân bố | Với dữ liệu lệch, cần xem trung vị và đuôi theo câu hỏi. |
| Trung vị không đổi thì toàn bộ dữ liệu không đổi đáng kể | Phần đuôi hoặc tổng chi phí có thể đã tăng rất mạnh. |
| Hai công cụ cho phân vị khác nhau thì một công cụ sai | Có nhiều quy ước vị trí và nội suy; cần đối chiếu định nghĩa. |
| Lấy trung bình các trung bình nhóm không có trọng số | Muốn trung bình theo quan sát phải dùng kích thước nhóm. |
| Lấy trung bình p99 của nhóm để có p99 tổng | Phân vị không có quy tắc gộp đơn giản như trung bình. |
| Phương sai và độ lệch chuẩn cùng đơn vị | Phương sai có đơn vị bình phương; độ lệch chuẩn có đơn vị gốc. |
| Mẫu số \(n-1\) luôn bắt buộc cho mọi mô tả | Nó gắn với mục tiêu ước lượng phương sai; mô tả phân bố thực nghiệm dùng \(n\). |
| IQR hoặc MAD bằng 0 nghĩa mọi giá trị bằng nhau | Các thước đo bền vững có thể bằng 0 khi nhiều điểm trùng nhau. |
| Ngoại lệ được đánh dấu phải xóa | Cần kiểm tra nguyên nhân và mục tiêu phân tích. |
| Sai số chuẩn nhỏ nghĩa dữ liệu ít phân tán | Sai số chuẩn đo độ không chắc chắn của trung bình theo mô hình, không phải độ rộng quan sát. |

## 15. Bài tập tự kiểm tra

### Bài 1: Tính ba thước đo vị trí

Với dữ liệu \(1,2,2,3,12\), tính trung bình, trung vị và phân vị 80% theo nghịch đảo CDF thực nghiệm.

**Gợi ý đối chiếu:** Trung bình 4, trung vị 2. Phân vị 80% là \(x_{(\lceil5\cdot0{,}8\rceil)}=x_{(4)}=3\).

### Bài 2: Trung vị chẵn

Với \(1,2,10,20\), tính trung vị thông dụng và phân vị 50% theo nghịch đảo CDF thực nghiệm.

**Gợi ý đối chiếu:** Trung vị bằng 6, phân vị theo nghịch đảo bằng 2. Khác biệt đến từ quy ước được nêu rõ.

### Bài 3: Phương sai theo hai mục tiêu

Dữ liệu \(1,3\) có trung bình 2. Tính phương sai mô tả và phương sai mẫu dùng \(n-1\).

**Gợi ý đối chiếu:** Tổng bình phương sai lệch bằng 2. Phương sai mô tả bằng 1, phương sai mẫu bằng 2.

### Bài 4: Gộp nhóm

Một nhóm có 20 quan sát, trung bình 5; nhóm còn lại có 80 quan sát, trung bình 10. Tính trung bình theo toàn bộ 100 quan sát.

**Gợi ý đối chiếu:** \((20\cdot5+80\cdot10)/100=9\), không phải 7,5.

### Bài 5: MAD bằng 0

Với \(0,0,0,1,2\), tính trung vị và MAD. Dữ liệu có hoàn toàn hằng không?

**Gợi ý đối chiếu:** Trung vị 0, các độ lệch tuyệt đối là chính các giá trị đã cho, nên MAD 0. Dữ liệu vẫn có giá trị 1 và 2, nên không hằng.

### Bài 6: Đổi đơn vị

Một tập thời gian có trung bình 200 ms và độ lệch chuẩn 50 ms. Đổi sang giây, trung bình, độ lệch chuẩn và phương sai là bao nhiêu?

**Gợi ý đối chiếu:** Trung bình 0,2 s, độ lệch chuẩn 0,05 s, phương sai \(0{,}0025\text{ s}^2\).

### Bài 7: Diễn giải p99 từ mẫu nhỏ

Có mười quan sát. Phân vị 99% theo nghịch đảo thực nghiệm bằng giá trị lớn nhất. Có thể xem đó là một bảo đảm cho 99% mọi yêu cầu tương lai không?

**Gợi ý đối chiếu:** Không. Nó mô tả ngưỡng của tập dữ liệu theo quy tắc đã chọn. Suy luận ra hệ thống cần mô hình lấy mẫu và đánh giá độ không chắc chắn phù hợp.

## 16. Những điều cần nắm vững

Trung bình giữ quan hệ với tổng và nhạy với những giá trị lớn. Trung vị mô tả vị trí giữa theo thứ tự và thường bền vững hơn trước một số ít ngoại lệ. Phân vị mô tả các ngưỡng tích lũy, nhưng cách tính trên mẫu hữu hạn cần một quy ước cụ thể.

Phương sai và độ lệch chuẩn đo dao động quanh trung bình; IQR và MAD tập trung vào cấu trúc bền vững hơn của dữ liệu. Khoảng biến thiên nhìn hai đầu, còn CV đo mức phân tán tương đối khi thang đo và trung bình cho phép diễn giải đó.

Một báo cáo tốt giữ rõ đơn vị, số quan sát, cách gộp nhóm và quy tắc tính. Những con số mô tả mẫu không tự trở thành bảo đảm về quần thể hoặc tương lai. Chọn đúng thước đo theo mục tiêu là một phần của lập luận thống kê, không chỉ là thao tác áp công thức.