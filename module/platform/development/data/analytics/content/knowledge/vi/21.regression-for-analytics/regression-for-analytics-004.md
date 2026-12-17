# Biến tương tác và quan hệ phi tuyến bằng biến đổi đặc trưng

## 1. Vì sao hồi quy chỉ có các hệ số cộng chưa đủ?

Trong **DATA_ANALYTICS**, hồi quy giúp chuyển câu hỏi kinh doanh thành mối liên hệ định lượng giữa một kết quả và những yếu tố có thể giải thích kết quả đó. Nhưng một mô hình chỉ cộng tác động tuyến tính của từng biến thường ngầm giả định:

- Nếu biến \(x\) tăng một đơn vị, kỳ vọng của kết quả \(y\) thay đổi một lượng **không đổi**, bất kể \(x\) đang thấp hay cao.
- Tác động liên hệ của \(x\) là **giống nhau giữa mọi phân khúc**, trừ mức chênh lệch cố định do biến phân khúc.

Hai giả định ấy có thể không phù hợp với dữ liệu kinh doanh. Khi số yêu cầu hỗ trợ đang tồn tăng từ 0 lên 5, thời gian xử lý một yêu cầu có thể tăng ít; nhưng khi backlog tăng từ 15 lên 20, thời gian có thể tăng nhanh hơn vì hệ thống quá tải. Đồng thời, mức độ ảnh hưởng của backlog có thể khác giữa yêu cầu gửi từ App và từ Web.

**Biến tương tác (interaction term)** mô tả việc mối liên hệ của một biến với kết quả **phụ thuộc vào biến khác**. **Biến đổi đặc trưng (feature transformation)** như bình phương, log, hàm bậc thang hoặc spline giúp biểu diễn **quan hệ phi tuyến**, thay vì ép mọi biến thiên thành một đường thẳng.

Hai kỹ thuật có liên hệ nhưng **không đồng nghĩa**:

- **Phi tuyến theo \(x\)**: độ dốc của đường dự báo thay đổi khi \(x\) thay đổi.
- **Tương tác giữa \(x\) và nhóm \(g\)**: độ dốc hoặc hình dạng quan hệ của \(x\) có thể khác giữa các giá trị \(g\).
- Một mô hình có thể có **phi tuyến nhưng không có tương tác**, hoặc **tương tác nhưng tuyến tính trong từng nhóm**, hoặc có cả hai.

Sau bài học, người học có thể viết, ước lượng và diễn giải các mô hình này với **Python hoặc R**; kiểm tra khả năng dự báo và độ bất định; đồng thời phân biệt **liên hệ điều kiện** với **tác động nhân quả** trước khi đưa khuyến nghị.

## 2. Đặt câu hỏi và hợp đồng dữ liệu trước khi tạo biến

Tình huống xuyên suốt: nhóm vận hành nền tảng đặt thuê muốn hiểu **thời gian xử lý yêu cầu hỗ trợ** phụ thuộc vào **số ticket đang tồn tại thời điểm tiếp nhận** và **kênh phát sinh yêu cầu** như thế nào.

| Thành phần | Hợp đồng ví dụ |
| --- | --- |
| Câu hỏi | Khi backlog tăng, thời gian xử lý có tăng nhanh dần không? Mối liên hệ này khác giữa App và Web bao nhiêu? |
| Biến kết quả \(y\) | **resolution_hours**: số giờ từ lúc nhận yêu cầu đến khi xử lý xong |
| Biến số \(x\) | **backlog**: số yêu cầu đang tồn tại **trước khi** ticket mới được tiếp nhận |
| Biến nhóm \(g\) | **is_web** = 1 cho Web, 0 cho App |
| Grain | Một dòng trên một ticket_id độc lập, không nhân dòng theo event trạng thái |
| Phạm vi thời gian | Bộ dữ liệu học tập giả định, không đại diện một kỳ vận hành thực tế |
| Miền quan sát | backlog thuộc **0, 5, 10, 15, 20**; hai kênh App/Web |
| Đơn vị | Giờ/ticket và ticket backlog |
| Mục đích | **Mô tả, kiểm tra đặc trưng và dự báo trong phạm vi quan sát**; chưa phải ước lượng tác động nhân quả |

Đây là **dữ liệu tổng hợp giả định, không phải dữ liệu của doanh nghiệp**. Trong hệ thống thật, thời gian xử lý có thể phụ thuộc nhiều yếu tố khác như mức độ khó, đội xử lý, giờ làm việc, ngày lễ, loại sản phẩm, sự kiện hệ thống và thứ tự ưu tiên. Không nên cho rằng chỉ hai biến backlog và kênh đã giải thích được toàn bộ thời gian xử lý.

**Quy tắc chống rò rỉ thời gian:** backlog phải được đo **tại thời điểm ticket được tạo**. Nếu thay bằng số ticket tồn lúc **ticket đã giải quyết xong**, đặc trưng có thể chứa thông tin tương lai, khiến dự báo đẹp giả và không sử dụng được khi tiếp nhận yêu cầu mới.

## 3. Mô hình cộng tuyến tính: giả định được đặt ở đâu?

Một mô hình hồi quy tuyến tính cộng đơn giản cho ví dụ là:

\[
E[y\mid x,g]=\beta_0+\beta_1x+\beta_2g,
\qquad g\in\{0,1\}.
\]

Từ phương trình suy ra:

| Kênh | Giá trị dự báo | Độ dốc theo backlog |
| --- | --- | --- |
| App, \(g=0\) | \(\beta_0+\beta_1x\) | \(\beta_1\) |
| Web, \(g=1\) | \(\beta_0+\beta_2+\beta_1x\) | \(\beta_1\) |

Mô hình áp đặt:

1. Hai đường của App/Web **song song**.
2. Chênh lệch dự báo Web − App luôn bằng **\(\beta_2\)**, bất kể backlog.
3. Mỗi lần backlog tăng thêm 1 ticket làm thay đổi \(y\) kỳ vọng đúng **\(\beta_1\) giờ** trên toàn miền x.

Nếu biểu đồ cho thấy hai đường tách xa nhau khi backlog tăng, hoặc tăng nhanh hơn ở vùng backlog cao, một mô hình cộng tuyến tính có thể **underfit**. Tuy nhiên, nhìn hình cong chưa đủ chứng minh cần đa thức bậc cao: phải xem cỡ mẫu, phân phối x, outlier, sai số đo, đơn vị quan sát và kiểm tra ngoài mẫu.

## 4. Biến tương tác: hệ số của \(x\times g\) thay đổi cách đọc mô hình

Thêm tích của backlog và is_web:

\[
\boxed{
E[y\mid x,g]
=\beta_0+\beta_1x+\beta_2g+\beta_3(xg).
}
\]

Với App \(g=0\):

\[
E[y\mid x,\mathrm{App}]=\beta_0+\beta_1x.
\]

Với Web \(g=1\):

\[
E[y\mid x,\mathrm{Web}]
=(\beta_0+\beta_2)+(\beta_1+\beta_3)x.
\]

Do đó:

- **\(\beta_0\)**: mức dự báo App ở backlog = 0, nếu x=0 có ý nghĩa và nằm trong phạm vi khảo sát.
- **\(\beta_1\)**: độ dốc backlog của App.
- **\(\beta_2\)**: chênh lệch Web − App **tại backlog = 0**.
- **\(\beta_3\)**: **chênh lệch độ dốc** Web so với App; không phải tác động cố định của Web.

Tác động điều kiện của Web so với App tại backlog \(x\):

\[
\boxed{\Delta_{\mathrm{Web-App}}(x)=\beta_2+\beta_3x.}
\]

Nếu \(\beta_3\neq0\), **không được báo “Web chậm hơn \(\beta_2\) giờ” mà không ghi rõ x=0**. Chênh lệch phải được tính tại một backlog có ý nghĩa, ví dụ 5, 10 hoặc 15 ticket.

### Tương tác không phải phép nhân tùy tiện

Tích \(xg\) được tạo vì câu hỏi nghiệp vụ có cơ sở rằng **mối liên hệ backlog–thời gian xử lý khác theo kênh**. Nếu thử tất cả các tích có thể có rồi chỉ giữ tích p-value nhỏ nhất, rủi ro overfitting và lựa chọn hậu nghiệm tăng lên. Trong mô hình có nhiều biến, ưu tiên tương tác được lý giải bằng quy trình vận hành hoặc kế hoạch phân tích.

## 5. Mô hình phi tuyến bằng bình phương: độ dốc thay đổi theo \(x\)

Một cách biểu diễn độ cong đơn giản là thêm \(x^2\):

\[
E[y\mid x]=\beta_0+\beta_1x+\beta_2x^2.
\]

Đạo hàm theo \(x\), được diễn giải như **độ dốc cục bộ** của đường kỳ vọng:

\[
\frac{\partial E[y\mid x]}{\partial x}
=\beta_1+2\beta_2x.
\]

Nếu \(\beta_2>0\), đường cong **lồi (convex)**: liên hệ biên của một ticket backlog bổ sung tăng theo x. Nếu \(\beta_2<0\), đường cong lõm; không mặc định kết quả luôn là “lợi ích giảm dần”, bởi điều đó còn phụ thuộc dấu và miền quan sát.

### Tính năng phi tuyến nhưng tuyến tính theo hệ số

Dù có \(x^2\), mô hình trên vẫn là **hồi quy tuyến tính theo tham số \(\beta\)**, nên có thể ước lượng bằng OLS khi điều kiện phù hợp. “Hồi quy tuyến tính” trong tên phương pháp không đòi mọi biến dự báo chỉ xuất hiện ở bậc một.

Không đưa đa thức bậc rất cao chỉ để đường đi qua từng điểm dữ liệu. Đa thức có thể dao động mạnh ở biên, đặc biệt khi dự báo ngoài miền đã quan sát; thường cần so sánh với splines hoặc phương pháp linh hoạt có điều chuẩn.

## 6. Ghép tương tác và phi tuyến trong một phương trình

Nếu kênh có chênh lệch độ dốc riêng, còn độ cong backlog được giả định **chung cho cả hai kênh**, mô hình là:

\[
\boxed{
E[y\mid x,g]
=\beta_0+\beta_1x+\beta_2x^2
+\beta_3g+\beta_4xg.
}
\]

Từ đó:

\[
\frac{\partial E[y\mid x,g]}{\partial x}
=\beta_1+2\beta_2x+\beta_4g,
\]

\[
\Delta_{\mathrm{Web-App}}(x)=\beta_3+\beta_4x.
\]

**Hai điều khác nhau cần đọc riêng:**

- **\(\beta_2\)** xác định **độ cong chung** theo backlog.
- **\(\beta_4\)** xác định **mức chênh lệch độ dốc** theo backlog giữa Web và App.

Nếu có lý do tin độ cong của hai kênh cũng khác, có thể thêm \(x^2g\):

\[
E[y\mid x,g]=\cdots+\beta_5x^2g.
\]

Khi ấy Web − App là \(\beta_3+\beta_4x+\beta_5x^2\), **không còn là hàm tuyến tính của x**. Nhưng việc thêm các bậc tương tác làm tăng số tham số và độ bất định, đặc biệt ở những nhóm có ít dữ liệu tại backlog cao.

## 7. Dữ liệu tổng hợp để tính tay: hai kênh và năm mức backlog

Ta dùng một ví dụ có **20 ticket**, mỗi tổ hợp kênh × backlog có **2 ticket**. Giá trị giờ của hai ticket quanh cùng mức backlog/kênh chênh nhau **±0,20 giờ**. Việc tạo dữ liệu có quy luật rõ là để đối chiếu phương trình, **không phải chứng cứ thực tế** rằng vận hành có dạng toán học này.

Giá trị trung bình hai ticket tại mỗi ô được dựng theo phương trình:

\[
\boxed{
\widehat y
=2+0{,}15x+0{,}02x^2
+0{,}5g+0{,}20xg,
}
\]

với \(g=1\) cho Web.

| Backlog \(x\) | App: giờ ticket 1, 2 | Mean App (giờ) | Web: giờ ticket 1, 2 | Mean Web (giờ) | Web − App |
| ---: | --- | ---: | --- | ---: | ---: |
| **0** | 1,80; 2,20 | **2,00** | 2,30; 2,70 | **2,50** | **0,50** |
| **5** | 3,05; 3,45 | **3,25** | 4,55; 4,95 | **4,75** | **1,50** |
| **10** | 5,30; 5,70 | **5,50** | 7,80; 8,20 | **8,00** | **2,50** |
| **15** | 8,55; 8,95 | **8,75** | 12,05; 12,45 | **12,25** | **3,50** |
| **20** | 12,80; 13,20 | **13,00** | 17,30; 17,70 | **17,50** | **4,50** |

Đối soát:

- **10 ticket App**, **10 ticket Web**, tổng **20 ticket**; mỗi hàng của bảng gộp có 4 ticket.
- Backlog nằm trong **0–20**; mỗi mức có cả App và Web.
- Tại \(x=10\), phương trình cho App = \(2+1{,}5+2=\mathbf{5{,}50}\) giờ và Web = \(5{,}50+0{,}5+2=\mathbf{8{,}00}\) giờ.
- Mỗi ô có một ticket dưới và một ticket trên mean đúng **0,20 giờ**; vì vậy trung bình ô đúng bằng giá trị mô hình đã dựng.
- Khi backlog tăng từ 5 lên 15, chênh lệch Web − App tăng từ **1,50 lên 3,50 giờ**; thay đổi **2,00 giờ cho 10 ticket backlog**, tức tương tác **0,20 giờ/ticket backlog**.

**Không dùng 20 dòng dữ liệu tổng hợp này để chứng minh p-value trong hoạt động kinh doanh.** Mẫu rất nhỏ, được dựng có chủ đích, các sai số ±0,20 không phát sinh từ quá trình chọn mẫu ngẫu nhiên đã xác định.

## 8. Diễn giải tác động tại từng mức backlog, không chỉ đọc bảng hệ số

Trong phương trình đã dựng:

\[
\beta_0=2,\quad
\beta_1=0{,}15,\quad
\beta_2=0{,}02,\quad
\beta_3=0{,}50,\quad
\beta_4=0{,}20.
\]

### Chênh lệch giữa kênh tại một backlog cố định

\[
\Delta_{\mathrm{Web-App}}(x)
=0{,}50+0{,}20x.
\]

| Backlog | Web − App | Cách nói đúng |
| ---: | ---: | --- |
| 0 | **0,50 giờ** | Web có thời gian dự báo cao hơn 0,50 giờ khi backlog bằng 0 |
| 5 | **1,50 giờ** | Web cao hơn 1,50 giờ khi backlog bằng 5 |
| 10 | **2,50 giờ** | Web cao hơn 2,50 giờ khi backlog bằng 10 |
| 15 | **3,50 giờ** | Web cao hơn 3,50 giờ khi backlog bằng 15 |
| 20 | **4,50 giờ** | Web cao hơn 4,50 giờ khi backlog bằng 20 |

**Không gọi \(\beta_4=0,20\) là “Web chậm hơn 20%”**. Đơn vị của hệ số là **giờ thời gian xử lý trên một ticket backlog bổ sung, xét mức chênh lệch độ dốc giữa kênh**, không phải phần trăm.

### Độ dốc backlog tại một kênh cố định

\[
\frac{\partial E[y\mid x,\mathrm{App}]}{\partial x}
=0{,}15+0{,}04x,
\]

\[
\frac{\partial E[y\mid x,\mathrm{Web}]}{\partial x}
=0{,}35+0{,}04x.
\]

Tại backlog = 10:

- App: **0,55 giờ trên một ticket backlog bổ sung** (độ dốc tức thời của đường dự báo).
- Web: **0,75 giờ trên một ticket backlog bổ sung**.
- Chênh lệch độ dốc: **0,20 giờ/ticket backlog**, giống \(\beta_4\).

Vì mô hình là quadratic, mức thay đổi dự báo từ backlog **10 lên 11** không đúng bằng đạo hàm tại 10: App tăng \(0,15+0,02(11^2-10^2)=\mathbf{0,57}\) giờ; Web tăng **0,77 giờ**. Đạo hàm 0,55/0,75 mô tả **độ dốc cục bộ**, còn chênh lệch hai mức rời rạc cần tính dự báo tại cả hai giá trị.

### Tương tác có phải khác biệt-trong-khác biệt không?

Trong bảng này:

\[
[\widehat y_{\rm Web}(15)-\widehat y_{\rm App}(15)]
-[\widehat y_{\rm Web}(5)-\widehat y_{\rm App}(5)]
=3{,}5-1{,}5=\mathbf{2\ giờ}.
\]

Đây là **hiệu của hai chênh lệch dự báo theo backlog**, một cách đọc hệ số tương tác. **Không tự gọi nó là ước lượng nhân quả difference-in-differences (DiD)**: DiD nhân quả đòi thiết kế trước/sau, nhóm can thiệp/đối chứng và các giả định riêng, chẳng hạn xu hướng song song phù hợp.

## 9. Centering: đưa hệ số gốc về mức backlog có ý nghĩa

Nếu backlog = 0 hiếm gặp trong dữ liệu thực, việc diễn giải \(\beta_0\) và \(\beta_3\) tại 0 có thể không hữu ích. Ta có thể **center**:

\[
x_c=x-10.
\]

Thay \(x=x_c+10\) vào mô hình ở mục 7:

\[
\begin{aligned}
\widehat y
&=2+0{,}15(x_c+10)+0{,}02(x_c+10)^2\\
&\quad+0{,}50g+0{,}20(x_c+10)g\\
&=\boxed{
5{,}50+0{,}55x_c+0{,}02x_c^2
+2{,}50g+0{,}20x_cg.
}
\end{aligned}
\]

| Hệ số sau center | Giá trị | Diễn giải |
| --- | ---: | --- |
| Intercept | **5,50 giờ** | App tại backlog = **10** |
| \(x_c\) | **0,55 giờ/ticket** | Độ dốc App **tại backlog = 10** |
| \(x_c^2\) | **0,02** | Độ cong chung |
| \(g\) | **2,50 giờ** | Web − App **tại backlog = 10** |
| \(x_cg\) | **0,20 giờ/ticket** | Chênh lệch độ dốc Web − App tại mọi x, vì không có tương tác bậc hai |

Centering **không đổi dự báo** của hai mô hình tương đương nếu có đủ các số hạng bậc thấp và không dùng hình phạt điều chuẩn làm thay đổi quy ước. Nó chỉ thay cách tham số hóa, có thể làm bảng hệ số dễ đọc hơn và giảm một số dạng tương quan giữa \(x\) và \(x^2\).

**Centering không tự loại bỏ đa cộng tuyến** trong mọi dữ liệu, cũng không biến liên hệ quan sát thành nhân quả. Nếu dùng mean trong tập huấn luyện để center, cần **lưu mean của train** và dùng chính mean ấy trên dữ liệu validation/test/sản xuất; không tính mean từ dữ liệu tương lai.

## 10. Nguyên tắc phân cấp (hierarchy principle) khi đưa tương tác vào mô hình

Trong hồi quy tuyến tính thông thường, nếu thêm \(xg\) thì thường **giữ cả \(x\) và \(g\)**. Nếu thêm \(x^2\) thì thường **giữ \(x\)**. Đây là nguyên tắc cấu trúc **hierarchy / marginality**:

\[
\text{Mô hình nên có } 1,\ x,\ g,\ xg
\quad\text{khi xét tương tác }xg.
\]

Lý do:

- Nếu chỉ đặt \(xg\) mà bỏ main effect \(x\), mô hình buộc độ dốc App = 0 nếu App là nhóm g=0; đây thường là giả định không có căn cứ.
- Nếu bỏ \(g\), mô hình buộc App và Web có cùng intercept tại x=0 ngay cả khi quan sát cho thấy khác nhau.
- Nếu dùng \(x^2\) nhưng bỏ \(x\), mô hình ép độ dốc tại x=0 = 0; chỉ hợp lý khi đó là ràng buộc có lý do nghiệp vụ.
- Giữ cấu trúc phân cấp giúp **biến đổi mốc tham chiếu** (centering) không làm mất tương đương của mô hình.

Một ngoại lệ có thể xảy ra khi mô hình đặt ràng buộc có cơ sở vật lý hoặc thiết kế. Khi đó ràng buộc cần được ghi rõ, chứ không chọn vì một hệ số bậc thấp không đạt p < 0,05.

## 11. Chọn biến đổi đặc trưng theo hình dạng và đơn vị dữ liệu

Không có một phép biến đổi “tốt nhất” cho mọi KPI. Bảng sau giúp nối **hình dạng quan hệ** với **cách biểu diễn**:

| Quan hệ nghi ngờ | Biến đổi/đặc trưng | Có ích khi | Lưu ý |
| --- | --- | --- | --- |
| Độ dốc tăng hoặc giảm đều theo x | **x²** cùng x | Đường cong trơn dạng parabol là xấp xỉ hợp lý | Có thể phóng đại mạnh ngoài miền đã quan sát |
| X tăng rất lệch phải, tác động có xu hướng bão hòa | **log(x)** hoặc **log1p(x)** | Biến không âm, một thay đổi tương đối của x có ý nghĩa | log(x) không định nghĩa tại x=0; log1p thay đổi thang diễn giải |
| Hiệu ứng tăng nhanh ở x nhỏ rồi chậm dần | **sqrt(x)** hoặc log1p(x) | X không âm, hiệu ứng giảm dần | Không coi là định luật trước khi xem dữ liệu |
| Có ngưỡng nghiệp vụ đã biết | **max(0, x−k)** | Độ dốc sau ngưỡng k khác trước | Chọn k theo tri thức/validation, không tùy tiện sau khi nhìn test |
| Đường cong linh hoạt nhiều đoạn | **Cubic B-splines / natural splines** | Có nhiều dữ liệu bao phủ các vùng x | Cần chọn bậc tự do, knots và kiểm tra ngoại suy |
| Chu kỳ thời gian | **sin/cos** của giờ/ngày trong chu kỳ | 23h gần 0h, thứ 7 gần chủ nhật | Cần đúng chu kỳ, timezone, mùa vụ |
| Nhóm khác độ dốc | **x×g** | Có giả thuyết tác động điều kiện | Giữ main effects và báo hiệu ứng tại các giá trị x |
| Nhóm khác cả độ cong | **x²×g** | Đủ dữ liệu trong từng nhóm trên miền x | Dễ quá khớp nếu một nhóm thiếu dữ liệu ở vùng biên |
| Nhiều biến liên tục tương tác | **x1×x2** | Quan hệ một biến phụ thuộc mức biến kia | Hệ số có đơn vị tích và phụ thuộc cách chuẩn hóa |

**Quan trọng:** thay đổi đặc trưng \(X\) không giống biến đổi **outcome \(Y\)**. Nếu dùng \(\log(Y)\), ý nghĩa hệ số và cách chuyển dự báo về thang gốc khác hẳn việc dùng \(\log(X)\).

## 12. Log và log1p: diễn giải không được nhầm mức tuyệt đối với phần trăm

Xét mô hình đơn giản cho một outcome dương:

\[
\log(Y)=\alpha+\beta X+\varepsilon.
\]

Nếu \(X\) tăng một đơn vị, phần thay đổi tương ứng trên **thang log** là \(\beta\). Ở các điều kiện thích hợp, giá trị điển hình/mức nhân trên thang gốc là \(e^\beta\); có thể mô tả thay đổi tương đối **\((e^\beta-1)\times100\%\)** của median có điều kiện hoặc geometric mean. Ví dụ với \(\beta=0,1\):

\[
100(e^{0,1}-1)\%\approx\mathbf{10,52\%}.
\]

**Không mặc định** mức tăng 10,52% của **arithmetic mean \(E[Y\mid X]\)**, vì:

\[
E[\exp(\widehat{\log Y}+\varepsilon)\mid X]
\neq \exp(\widehat{\log Y})
\]

nói chung do **Jensen's inequality**. Nếu cần dự báo mean trên thang gốc, phải có cách hiệu chỉnh biến đổi ngược (ví dụ **smearing** hoặc giả định sai số phù hợp) và đánh giá ngoài mẫu.

Với \(X\ge0\), dùng **log1p(X)=log(1+X)** tránh log(0) không xác định. Tuy nhiên, hệ số của log1p(X) vẫn cần diễn giải theo thay đổi của \(\log(1+X)\), **không phải cứ tăng 1 đơn vị X thì Y đổi \(\beta\) đơn vị**.

Nếu biến đo có thể âm hoặc bằng 0, không tự thêm một hằng số lớn vào mọi giá trị chỉ để lấy log mà không báo rõ đơn vị và ảnh hưởng đến so sánh.

### Khi outcome là số đếm hoặc tỷ lệ

- **Số ticket mới** là dữ liệu đếm không âm: cân nhắc Poisson/negative-binomial GLM với log-link nếu giả định phù hợp, thay vì OLS dự báo số âm.
- **Tỷ lệ confirmed của từng checkout (0/1)**: logistic hoặc mô hình xác suất phù hợp, kiểm tra calibration và độ bất định. OLS trên 0/1 có thể dùng như linear probability model với các giới hạn rõ ràng, nhưng dễ cho dự báo ngoài [0,1].
- **Thời gian đến một sự kiện còn kiểm duyệt (censoring)**: cần survival model phù hợp, không loại bỏ những trường hợp chưa kết thúc rồi hồi quy trên thời gian đã hoàn tất.

Biến tương tác và đặc trưng phi tuyến vẫn có thể xuất hiện trong các GLM này, nhưng **hệ số được diễn giải theo link function** chứ không tự theo thang Y ban đầu.

## 13. Piecewise linear và spline: thay thế đa thức toàn cục

Nếu nghiệp vụ cho rằng backlog bắt đầu gây quá tải sau ngưỡng **10 ticket**, một mô hình đoạn có thể dùng **hinge feature**:

\[
h(x)=\max(0,x-10).
\]

Sau đó:

\[
E[y\mid x,g]
=\beta_0+\beta_1x+\beta_2h(x)
+\beta_3g+\beta_4xg.
\]

**Nếu giữ g cố định** và chưa thêm tương tác với hinge:

- Độ dốc theo x trước ngưỡng 10 là \(\beta_1+\beta_4g\).
- Độ dốc sau ngưỡng là \(\beta_1+\beta_2+\beta_4g\).
- \(\beta_2\) biểu diễn thay đổi độ dốc chung tại ngưỡng.

Mô hình liên tục tại x=10 khi không thêm một bước nhảy. Nếu nghiệp vụ có bước nhảy thật tại một ngưỡng chính sách, cần đặc trưng chỉ báo ngưỡng với cách xử lý biên đúng, chứ không nhầm với hinge.

**Splines** ghép nhiều đoạn đa thức trơn hơn, thường có các knot và bậc tự do được chọn. Chúng linh hoạt hơn một parabol duy nhất, nhưng:

1. Phải có dữ liệu ở đủ vùng x, nhất là quanh các knot và biên.
2. Knots/độ linh hoạt nên dựa trên tri thức hoặc chọn qua validation trong **train**.
3. Cần hiển thị vùng không có quan sát; mô hình có thể tạo đường cong “hợp mắt” qua các khoảng trống.
4. Độ phức tạp phải phù hợp với kích thước mẫu và mục tiêu dự báo/giải thích.
5. Nếu spline tương tác với kênh, mỗi kênh cần đủ dữ liệu để học hình dạng riêng.

Với **20 ticket dựng sẵn**, một đa thức bậc hai đã mô tả đúng cấu trúc ví dụ; thêm spline nhiều knot chỉ để tăng độ khớp là không cần thiết.

## 14. Python tự chứa: tạo dữ liệu đúng grain và kiểm tra

Khối mã sử dụng **pandas** và **NumPy**, tự tạo đúng 20 dòng giả định của mục 7. Nó được thiết kế để người học chạy sau khi cài các thư viện cần thiết. **Không có mã nào được thực thi trong lúc biên soạn bài này**.

~~~python
import numpy as np
import pandas as pd

rows = []
for channel in ["App", "Web"]:
    g = int(channel == "Web")
    for backlog in [0, 5, 10, 15, 20]:
        mean_hours = (
            2
            + 0.15 * backlog
            + 0.02 * backlog**2
            + 0.50 * g
            + 0.20 * backlog * g
        )
        for replicate, noise in enumerate([-0.20, 0.20], start=1):
            rows.append({
                "ticket_id": f"{channel[0]}{backlog:02d}_{replicate}",
                "channel": channel,
                "is_web": g,
                "backlog": backlog,
                "resolution_hours": round(mean_hours + noise, 2),
            })

df = pd.DataFrame(rows)

# Gate 0: một dòng/ticket, không lặp ID, đúng phạm vi và đơn vị.
assert len(df) == 20
assert df["ticket_id"].notna().all()
assert df["ticket_id"].is_unique
assert set(df["channel"]) == {"App", "Web"}
assert set(df["backlog"]) == {0, 5, 10, 15, 20}
assert df["resolution_hours"].gt(0).all()
assert df["backlog"].between(0, 20).all()
assert (
    df.groupby(["channel", "backlog"])
      .size()
      .eq(2)
      .all()
)

table = (
    df.groupby(["backlog", "channel"], as_index=False)
      .agg(
          n_tickets=("ticket_id", "size"),
          mean_hours=("resolution_hours", "mean"),
      )
)
wide = table.pivot(
    index="backlog", columns="channel", values="mean_hours"
)
wide["web_minus_app"] = wide["Web"] - wide["App"]

assert np.allclose(
    wide["App"].to_numpy(), [2, 3.25, 5.5, 8.75, 13]
)
assert np.allclose(
    wide["Web"].to_numpy(), [2.5, 4.75, 8, 12.25, 17.5]
)
assert np.allclose(
    wide["web_minus_app"].to_numpy(), [0.5, 1.5, 2.5, 3.5, 4.5]
)
print(wide)
~~~

Trong dữ liệu sản xuất cần kiểm tra thêm:

- **Timestamp và as-of:** backlog phải được đo trước khi ticket bắt đầu.
- **Độ đầy đủ:** thời gian xử lý chỉ có ở ticket đã giải quyết; ticket chưa giải quyết có thể bị **right-censoring**, không thể lặng lẽ loại nếu muốn dự báo thời gian của tất cả ticket.
- **Phân nhóm:** request phát sinh từ App/Web có thể được chuyển kênh trong khi xử lý; nên dùng kênh tại **thời điểm được định nghĩa trong hợp đồng**.
- **Tương quan:** ticket cùng agent, ngày hoặc khách có thể tương quan; không chỉ kiểm tra trùng ticket_id.
- **Outlier:** thời gian cực dài có thể do nghỉ lễ hoặc vấn đề thật, không tự xóa cho đẹp đồ thị.

## 15. Python: hồi quy OLS có interaction và quadratic

Khối code sau tiếp nối **df** từ mục 14. Để các hệ số dễ đọc, ta center x tại backlog 10 rồi tạo \(x_c^2\). Sử dụng **statsmodels** với công thức có đủ main effects:

~~~python
import numpy as np
import statsmodels.formula.api as smf

df["backlog_c"] = df["backlog"] - 10
df["backlog_c2"] = df["backlog_c"] ** 2

# Mô hình so sánh: cộng tuyến tính (không tương tác, không cong).
m_additive = smf.ols(
    "resolution_hours ~ backlog_c + is_web",
    data=df,
).fit()

# Tương tác nhưng vẫn giả định tuyến tính trong mỗi kênh.
m_interaction = smf.ols(
    "resolution_hours ~ backlog_c + is_web + backlog_c:is_web",
    data=df,
).fit()

# Tương tác và phi tuyến với độ cong CHUNG cho hai kênh.
m_full = smf.ols(
    "resolution_hours ~ backlog_c + backlog_c2"
    " + is_web + backlog_c:is_web",
    data=df,
).fit()

expected_coef = {
    "Intercept": 5.50,
    "backlog_c": 0.55,
    "backlog_c2": 0.02,
    "is_web": 2.50,
    "backlog_c:is_web": 0.20,
}
for term, expected in expected_coef.items():
    assert np.isclose(m_full.params[term], expected, atol=1e-9)

assert int(m_full.nobs) == 20
assert int(m_full.df_resid) == 15

# Tổng bình phương sai số: 20 lần độ lệch ±0.20, mỗi lần bình phương 0.04.
assert np.isclose(np.sum(m_full.resid**2), 0.80, atol=1e-9)

print("Hệ số mô hình đầy đủ:")
print(m_full.params)
print("RMSE trên train (chỉ để đối soát cấu trúc):",
      np.sqrt(np.mean(m_full.resid**2)))
print("AIC của các mô hình trên cùng y/dữ liệu:",
      m_additive.aic, m_interaction.aic, m_full.aic)
~~~

**Vì sao hệ số khớp chính xác?** Mỗi ô kênh × backlog có hai quan sát lệch đối xứng **−0,20 và +0,20** quanh hàm bậc hai đã khai báo. Điều đó làm cho phần dư ở mỗi ô có tổng 0 và **không làm lệch** các phương trình chuẩn OLS cho các đặc trưng tương ứng. Kết quả được **dựng để minh họa**, không phải một mô hình phát hiện ra sự thật từ dữ liệu thực.

Với 20 quan sát và 5 hệ số (gồm intercept), bậc tự do phần dư là **20−5=15**. SSE = **0,80 giờ²**; độ lệch chuẩn phần dư ước lượng theo OLS là:

\[
\widehat\sigma=\sqrt{\frac{0,80}{15}}\approx\mathbf{0,231\ giờ}.
\]

Đừng lấy p-value hay \(R^2\) rất đẹp trong bộ dữ liệu dựng sẵn này để tuyên bố một quy luật vận hành đã được kiểm chứng.

## 16. Dự báo điều kiện và kiểm tra Web − App trong Python

Chênh lệch nhóm ở backlog 15 được tính từ hệ số:

\[
\widehat\Delta(15)
=\widehat\beta_{\rm is\_web}
+(15-10)\widehat\beta_{\rm backlog_c:is\_web}
=2,5+5\times0,2=\mathbf{3,5\ giờ}.
\]

Mã tiếp nối mô hình **m_full** của mục 15:

~~~python
import numpy as np
import pandas as pd

def predictor_frame(backlog_values, channel):
    b = np.asarray(backlog_values, dtype=float)
    if channel not in ("App", "Web"):
        raise ValueError("channel phải là App hoặc Web")
    c = b - 10
    return pd.DataFrame({
        "backlog_c": c,
        "backlog_c2": c**2,
        "is_web": int(channel == "Web"),
    })

grid = [0, 5, 10, 15, 20]
app_predict = m_full.predict(predictor_frame(grid, "App"))
web_predict = m_full.predict(predictor_frame(grid, "Web"))
gap = web_predict.to_numpy() - app_predict.to_numpy()

assert np.allclose(app_predict, [2, 3.25, 5.5, 8.75, 13])
assert np.allclose(web_predict, [2.5, 4.75, 8, 12.25, 17.5])
assert np.allclose(gap, [0.5, 1.5, 2.5, 3.5, 4.5])

print(pd.DataFrame({
    "backlog": grid,
    "pred_app_hours": app_predict.to_numpy(),
    "pred_web_hours": web_predict.to_numpy(),
    "web_minus_app_hours": gap,
}).round(2))

# Minh họa tính contrast tuyến tính để kiểm tra beta_web + 5 beta_int.
# Trong dữ liệu thật, SE/CI chỉ đáng tin khi giả định về sai số/cụm được xử lý.
contrast = np.zeros(len(m_full.params))
coef_names = list(m_full.params.index)
contrast[coef_names.index("is_web")] = 1
contrast[coef_names.index("backlog_c:is_web")] = 5
print(m_full.t_test(contrast))
~~~

Trong một báo cáo thực tế, thay vì chỉ nêu hệ số của **backlog_c:is_web**, hãy báo **marginal effect** tại các mức backlog có ý nghĩa: 5, 10, 15; kèm **khoảng tin cậy của chênh lệch dự báo** khi các giả định suy luận phù hợp. Các dự báo ở backlog ngoài **0–20** là ngoại suy; không nên dùng để cam kết SLA nếu chưa có dữ liệu tương ứng.

## 17. Python: trực quan hóa đường cong, điểm quan sát và phần dư

Biểu đồ nên phân biệt **dữ liệu thực của tập học**, **đường dự báo**, và **vùng chưa có quan sát**. Với hai nhóm, vẽ hai đường trên cùng trục giờ/ticket giúp đọc tương tác; bảng hoặc hình phụ về chênh lệch Web−App theo backlog giúp kiểm tra trực tiếp hệ số.

~~~python
import numpy as np
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10, 5))
fine_grid = np.linspace(0, 20, 201)

for channel in ["App", "Web"]:
    subset = df.loc[df["channel"].eq(channel)]
    ax.scatter(
        subset["backlog"], subset["resolution_hours"],
        alpha=0.65, label=f"{channel}: ticket quan sát"
    )
    predictions = m_full.predict(
        predictor_frame(fine_grid, channel)
    )
    ax.plot(
        fine_grid, predictions,
        linewidth=2.2, label=f"{channel}: đường OLS"
    )

ax.set_title("Backlog × kênh: tương tác và độ cong minh họa")
ax.set_xlabel("Backlog lúc tiếp nhận (ticket)")
ax.set_ylabel("Thời gian xử lý (giờ/ticket)")
ax.set_xlim(0, 20)  # Không hiển thị ngoại suy chưa có chứng cứ.
ax.grid(alpha=0.25)
ax.legend()
fig.tight_layout()
plt.show()

# Kiểm tra hình dạng phần dư trên chính tập học (chưa phải validation).
fig, ax = plt.subplots(figsize=(9, 4))
ax.scatter(m_full.fittedvalues, m_full.resid)
ax.axhline(0, linestyle="--", linewidth=1)
ax.set_xlabel("Giờ dự báo trên tập học")
ax.set_ylabel("Phần dư (giờ)")
ax.set_title("Phần dư so với fitted values")
ax.grid(alpha=0.20)
fig.tight_layout()
plt.show()
~~~

**Đừng chỉ kết luận “đã có tương tác” vì hai đường không song song trong một hình:** cần biết dữ liệu có đủ cho hai nhóm cùng miền x, mô hình có hợp lý không, khoảng bất định có đủ hẹp không và liệu một vài outlier có chi phối hình dạng.

Đồ thị phần dư giúp phát hiện sai dạng hàm, phương sai thay đổi và outlier. Nhưng với số liệu được dựng đối xứng ±0,20, phần dư **đương nhiên có dạng rất đều**; hình đó không phải một phép kiểm định chất lượng mô hình sản xuất.

## 18. So sánh mô hình: không chọn chỉ vì R² của train tăng

Có thể bắt đầu với ba mô hình lồng nhau:

| Mô hình | Đặc trưng | Giả thuyết cấu trúc |
| --- | --- | --- |
| **M0 – cộng tuyến tính** | \(1,x_c,g\) | Cùng độ dốc, đường thẳng |
| **M1 – tương tác tuyến tính** | \(1,x_c,g,x_cg\) | Độ dốc khác kênh, vẫn là đường thẳng |
| **M2 – tương tác + độ cong** | \(1,x_c,x_c^2,g,x_cg\) | Cùng độ cong bậc hai, khác độ dốc theo kênh |

Vì M2 có nhiều tham số hơn, **SSE/R² trên train** thường ít nhất cũng không tệ hơn M1 và M0. Điều này **không chứng minh** M2 dự báo tốt hơn trên dữ liệu mới.

Các tiêu chí nên xét:

1. **Có cơ sở nghiệp vụ** cho tương tác và độ cong không?
2. Có đủ số quan sát và **độ phủ từng nhóm trên các mức x** hay không?
3. **Validation ngoài mẫu**: MAE/RMSE trên giờ, lỗi theo nhóm và theo vùng backlog.
4. **Độ ổn định** của hệ số, hình dạng và chênh lệch nhóm qua kỳ, cohort và các phép kiểm tra độ nhạy.
5. **Độ phức tạp**: nguy cơ overfit, đa cộng tuyến, khả năng giải thích và chi phí bảo trì.
6. Nếu đánh giá suy luận, dùng phương pháp SE/CI phù hợp với **heteroskedasticity, clustering, sampling design** và quá trình chọn mô hình.

**Không so AIC/BIC giữa hai mô hình có outcome khác thang mà không xét likelihood và hằng số tương ứng**, ví dụ một mô hình hồi quy Y và một mô hình hồi quy log(Y). Với cùng likelihood/mẫu Y và cùng phương pháp ước lượng thích hợp, AIC/BIC có thể hữu ích như một góc nhìn, nhưng không thay thế validation theo mục tiêu.

## 19. Validation đúng bài toán: tránh leakage và xem lỗi theo vùng

Với dữ liệu vận hành thật, chọn cách chia train/validation/test theo **bối cảnh sử dụng dự báo**:

- **Dự báo tương lai:** chia theo thời gian; train trước, validation/test sau. Không lấy feature aggregate của toàn bộ dữ liệu, chứa cả các tháng tương lai.
- **Dự báo cho khách/agent mới:** tách nhóm bằng customer_id hoặc agent_id để tránh một người xuất hiện cả train và test.
- **Dự báo ở mức backlog chưa thấy:** cần đánh giá ở vùng x khác, có thể giữ lại các mức backlog làm validation; đây cũng là thử nghiệm khả năng **nội suy/ngoại suy**, phải báo ranh giới.
- **Mô hình nhóm hiếm:** kiểm tra mỗi nhóm trong train/test; nếu Web không có backlog >15 trong train, dự báo Web tại 20 rất không chắc dù tổng mẫu lớn.

Với dữ liệu nhỏ được dựng ở mục 7, một minh họa **leave-one-backlog-level-out** sử dụng GroupKFold để giữ cả hai kênh của cùng một mức backlog trong một fold, không để hai bản sao tại x=10 xuất hiện đồng thời ở train và validation:

~~~python
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupKFold

df["interaction"] = df["backlog_c"] * df["is_web"]
feature_sets = {
    "M0_additive": ["backlog_c", "is_web"],
    "M1_interaction": [
        "backlog_c", "is_web", "interaction"
    ],
    "M2_curve_and_interaction": [
        "backlog_c", "backlog_c2",
        "is_web", "interaction"
    ],
}

cv = GroupKFold(n_splits=5)
for name, cols in feature_sets.items():
    fold_mae = []
    for train_idx, valid_idx in cv.split(
        df, groups=df["backlog"]
    ):
        estimator = LinearRegression()
        estimator.fit(
            df.iloc[train_idx][cols],
            df.iloc[train_idx]["resolution_hours"],
        )
        pred = estimator.predict(df.iloc[valid_idx][cols])
        fold_mae.append(
            mean_absolute_error(
                df.iloc[valid_idx]["resolution_hours"], pred
            )
        )
    print(name, "MAE từng fold:", np.round(fold_mae, 3))
    print(name, "MAE trung bình:", np.mean(fold_mae))
~~~

**Giới hạn minh họa:** năm mức backlog chỉ tạo **năm fold** và dữ liệu được dựng từ chính M2 nên M2 có lợi thế có chủ đích; đây không phải một cuộc thi mô hình khách quan. Nếu mục tiêu sản xuất là dự báo theo thời gian, hãy dùng **time-based validation**, không sao chép GroupKFold theo backlog như tiêu chuẩn chung.

Trong pipeline ML, mọi thao tác học từ dữ liệu (imputation, chuẩn hóa, chọn knot, chọn đặc trưng, tìm hyperparameter) phải **fit trên train của mỗi fold** và áp dụng không thay đổi lên validation/test. Nếu tự biến đổi với thông tin từ test, điểm đánh giá có thể lạc quan giả.

## 20. Sai số chuẩn, tương quan dữ liệu và kiểm định tương tác

Điểm khác biệt giữa **hồi quy dự báo** và **suy luận về hệ số** cần được giữ rõ. Một đường có dạng tốt không tự bảo đảm hệ số tương tác có SE đúng.

### Heteroskedasticity và clustering

Nếu độ phân tán thời gian xử lý tăng mạnh cùng backlog, giả định phương sai sai số không đổi của OLS có thể sai. **HC3 robust covariance** là một lựa chọn cho dị phương sai trong trường hợp quan sát độc lập; nó **không tự sửa phụ thuộc cụm**.

Nếu nhiều ticket thuộc cùng agent/ngày/khách, cần đánh giá **cluster-robust SE**, GEE, mixed effects hoặc bootstrap theo cụm phù hợp. Cỡ mẫu cluster thực sự và số cluster ít có thể gây vấn đề cho xấp xỉ; không lấy hàng nghìn ticket làm hàng nghìn quan sát độc lập khi chỉ có vài agent.

~~~python
# Tiếp nối m_full ở ví dụ giả định.
hc3_result = m_full.get_robustcov_results(cov_type="HC3")
print("OLS SE thông thường:")
print(m_full.bse)
print("HC3 SE (chỉ minh họa giả định quan sát độc lập):")
print(hc3_result.bse)

# Nếu dữ liệu sản xuất có cột agent_id hoặc cụm được xác định
# trong thiết kế: phải dùng cov_type='cluster' với groups đúng.
# Không giả tạo group ID chỉ để có sai số chuẩn nhỏ hơn.
~~~

### Kiểm định một tương tác hoặc chênh lệch điều kiện

- Kiểm định \(H_0:\beta_4=0\) trong **mô hình đã chọn** hỏi liệu có bằng chứng về **chênh lệch độ dốc có điều kiện**, với các giả định mô hình và suy luận thích hợp.
- Kiểm định **Web − App tại x=15** là kiểm định \(H_0:\beta_3+5\beta_4=0\) trong mô hình centered tại 10.
- Nếu tương tác theo cả \(x\) và \(x^2\), nên xem **kiểm định chung các số hạng tương tác** và đường contrast theo x, không chỉ một p-value của một hệ số.
- **p≥0,05 không chứng minh hai nhóm có hiệu ứng giống hệt**; cỡ mẫu và khoảng tin cậy có thể rất rộng.

Nếu đã xem hàng chục biến tương tác và chọn số hạng có p-value hấp dẫn nhất, kiểm định cuối cùng chịu **selection bias và multiple testing**. Một hướng chắc chắn hơn là đặt giả thuyết chính trước, dùng validation và báo rõ kết quả khám phá.

## 21. Tương tác trong logistic: hệ số nằm trên thang log-odds

Nếu kết quả là **confirmed/not confirmed**, hồi quy logistic thường phù hợp hơn OLS dự báo trực tiếp 0/1:

\[
\operatorname{logit}(p)
=\log\frac{p}{1-p}
=\beta_0+\beta_1x_c+\beta_2g
+\beta_3x_cg+\beta_4x_c^2.
\]

Với kênh Web so với App tại backlog \(x_c\), **odds ratio có điều kiện**:

\[
OR_{\mathrm{Web/App}}(x_c)
=\exp(\beta_2+\beta_3x_c).
\]

Điều này **không bằng** chênh lệch xác suất \(p_{\rm Web}-p_{\rm App}\). Để tính chênh lệch trên thang xác suất, cần dự báo:

\[
p(x,g)=\frac{1}{1+\exp[-\eta(x,g)]},
\]

rồi lấy \(p(x,1)-p(x,0)\) tại cùng x, có thể lấy trung bình theo phân phối x mục tiêu đã xác định.

**Lưu ý ít được chú ý:** ngay cả khi \(\beta_3=0\), **chênh lệch xác suất** có thể thay đổi theo x do hàm logistic phi tuyến. “Không tương tác trên thang log-odds” không nhất thiết là “không tương tác trên thang chênh lệch xác suất”. Quy tắc diễn giải tương tác phụ thuộc **link và thang đo câu hỏi kinh doanh**.

### Python tự chứa: một ví dụ nhị phân riêng

Ví dụ này **độc lập với 20 ticket thời gian xử lý**. Ta dựng xác suất mô phỏng cho 1.000 checkout, rồi tạo Bernoulli outcome với seed cố định. Kết quả ước lượng là mẫu mô phỏng, **không được kỳ vọng hệ số ước lượng bằng đúng hệ số sinh dữ liệu**.

~~~python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

rng = np.random.default_rng(2026)
n = 1000
x = rng.integers(0, 21, size=n)
web = rng.binomial(1, 0.45, size=n)
c = x - 10

# Công thức giả định trên thang log-odds.
eta = -0.50 + 0.06 * c - 0.004 * c**2 \
      - 0.30 * web + 0.025 * c * web
p = 1 / (1 + np.exp(-eta))
y = rng.binomial(1, p)

binary = pd.DataFrame({
    "converted": y,
    "backlog_c": c,
    "backlog_c2": c**2,
    "is_web": web,
})

logit = smf.logit(
    "converted ~ backlog_c + backlog_c2"
    " + is_web + backlog_c:is_web",
    data=binary,
).fit(disp=False)

scenarios = pd.DataFrame({
    "backlog_c": [0, 0, 5, 5],
    "backlog_c2": [0, 0, 25, 25],
    "is_web": [0, 1, 0, 1],
})
scenarios["predicted_probability"] = logit.predict(scenarios)
assert scenarios["predicted_probability"].between(0, 1).all()

gap_at_10 = (
    scenarios.loc[1, "predicted_probability"]
    - scenarios.loc[0, "predicted_probability"]
)
gap_at_15 = (
    scenarios.loc[3, "predicted_probability"]
    - scenarios.loc[2, "predicted_probability"]
)
print(scenarios)
print("Web-App probability gap, backlog 10/15:",
      gap_at_10, gap_at_15)
~~~

Với một sản phẩm thật, kiểm tra **calibration, log loss/Brier score, độ ổn định theo thời gian**, class imbalance và độ tin cậy của nhãn. Khi đưa ra quyết định can thiệp, cần phân biệt **xác suất dự báo** với **tác động nếu thay đổi kênh hoặc backlog bằng chính sách**.

## 22. Những nguy cơ đặc biệt của biến đổi đặc trưng

| Nguy cơ | Biểu hiện | Biện pháp kiểm soát |
| --- | --- | --- |
| **Đa cộng tuyến** | Hệ số của \(x,x^2,xg\) dao động khi dữ liệu ít hoặc miền x hẹp | Center/scale có kiểm soát, xem phân phối và VIF phù hợp, kiểm tra độ ổn định dự báo |
| **Ngoại suy** | Đa thức bậc hai dự báo thời gian vô lý tại backlog 100 | Giới hạn áp dụng, cảnh báo ngoài miền, thử mô hình có ràng buộc |
| **Overfitting** | Đường cong/spline rất sát train nhưng sai trên kỳ mới | Chọn độ linh hoạt bằng validation, điều chuẩn, thêm dữ liệu |
| **Thiếu vùng chồng lấn (overlap)** | App có backlog 0–10, Web chỉ 15–30 | Không suy chênh lệch tại cùng x khi không có hỗ trợ dữ liệu tương ứng |
| **Feature leakage** | Dùng backlog tính sau khi ticket đã giải quyết | Chỉ dùng thông tin có tại thời điểm dự báo |
| **Sai dạng hàm** | Còn cấu trúc cong trong phần dư | Xem residual/đồ thị, spline, biến thay thế |
| **Outlier/influence** | Một ticket cực lâu kéo hệ số \(x^2\) và tương tác | Kiểm tra nguồn, Cook's distance và phân tích độ nhạy |
| **Mẫu phụ thuộc** | Nhiều ticket cùng agent/khách/ca làm SE nhỏ giả | Khai báo cụm, phương pháp variance phù hợp |
| **Sai đơn vị** | x là chục ticket ở train nhưng ticket đơn lẻ ở test | Ghi schema và đơn vị, version pipeline |
| **Dữ liệu thiếu** | Dropna làm mất toàn bộ nhóm Web backlog cao | Báo missingness theo nhóm và vùng x, xác minh cơ chế thiếu |
| **Chọn mô hình hậu nghiệm** | Thử nhiều công thức rồi chỉ báo công thức đẹp | Kế hoạch phân tích, holdout, công bố số phép thử |
| **Nhầm tương quan với nguyên nhân** | Kết luận chuyển ticket sang App sẽ giảm giờ xử lý | Thiết kế nhân quả/kiểm soát gây nhiễu phù hợp |

### Tại sao vùng overlap quan trọng ngay cả với hồi quy dự báo?

Nếu trong dữ liệu chỉ có **Web tại backlog cao** và **App tại backlog thấp**, một hệ số tương tác có thể đang thay sự khác biệt của **miền x** thành sự khác biệt **kênh**. Mô hình vẫn trả một giá trị cho App ở backlog cao, nhưng không có dữ liệu App tại vùng đó để kiểm chứng. Hãy xem phân phối x theo kênh trước khi diễn giải đường contrast.

## 23. Khi nào biến tương tác giúp khuyến nghị kinh doanh?

Với một kết quả vận hành quan sát, có thể dùng mô hình tương tác/phi tuyến để:

1. **Phân khúc rủi ro SLA:** xác định mức backlog nào đi kèm thời gian xử lý tăng nhanh, theo kênh.
2. **Theo dõi KPI:** thiết kế bảng cảnh báo backlog × kênh thay vì nhìn trung bình toàn bộ che khuất nhóm nguy cơ.
3. **Dự báo nguồn lực:** đưa hình dạng phi tuyến vào dự báo workload trong **miền có dữ liệu hỗ trợ**, với khoảng bất định.
4. **Thiết kế thử nghiệm:** khi có giả thuyết hai kênh phản ứng khác nhau với một can thiệp, đặt tương tác cần kiểm định từ trước.
5. **Ưu tiên điều tra:** xem các nhóm Web tại backlog cao có ticket phức tạp hơn hoặc khác tỷ lệ chuyển bộ phận.

**Không được suy ngay** “nên chuyển toàn bộ yêu cầu Web sang App” từ mô hình mô tả. Kênh có thể đại diện mức độ khó, cách routing, loại người dùng hoặc năng lực đội xử lý. Muốn ước lượng thay đổi giờ xử lý **nếu can thiệp đổi kênh hoặc tăng nhân sự**, cần dữ liệu và thiết kế để nhận diện tác động nhân quả.

### Mẫu câu kết luận có căn cứ

> “Trong dữ liệu học tập 20 ticket với backlog 0–20, một mô hình quadratic kèm tương tác kênh cho dự báo ở backlog 10 là **5,5 giờ (App)** và **8,0 giờ (Web)**, chênh **2,5 giờ**. Chênh lệch tăng theo backlog với hệ số tương tác **0,20 giờ/ticket backlog** và cả hai đường tăng nhanh dần. Những hệ số này được dựng để minh họa; dữ liệu vận hành thật cần validation theo thời gian, kiểm tra loại ticket và khả năng phụ thuộc theo agent trước khi dùng để bố trí nguồn lực.”

## 24. R tự chứa: hồi quy tương tác và bậc hai bằng lm

Nếu nhóm dùng R, ví dụ sau tái tạo **đúng quy luật giả định của 20 ticket** từ mục 7. Mọi giá trị được tạo ngay trong mã; không phụ thuộc kết quả Python.

~~~r
# Dữ liệu giả định: 2 kênh x 5 mức backlog x 2 ticket.
dat <- expand.grid(
  channel = c("App", "Web"),
  backlog = c(0, 5, 10, 15, 20),
  replicate = 1:2
)
dat <- dat[order(
  dat$channel, dat$backlog, dat$replicate
), ]

dat$is_web <- as.integer(dat$channel == "Web")
dat$mean_hours <- with(
  dat,
  2 + 0.15 * backlog + 0.02 * backlog^2
  + 0.50 * is_web + 0.20 * backlog * is_web
)
dat$resolution_hours <- dat$mean_hours +
  ifelse(dat$replicate == 1L, -0.20, 0.20)

dat$backlog_c <- dat$backlog - 10
dat$backlog_c2 <- dat$backlog_c^2

stopifnot(
  nrow(dat) == 20L,
  all(dat$resolution_hours > 0),
  length(unique(dat$backlog)) == 5L,
  all(table(dat$channel, dat$backlog) == 2L)
)

fit <- lm(
  resolution_hours ~ backlog_c + backlog_c2
  + is_web + backlog_c:is_web,
  data = dat
)

expected <- c(
  "(Intercept)" = 5.50,
  "backlog_c" = 0.55,
  "backlog_c2" = 0.02,
  "is_web" = 2.50,
  "backlog_c:is_web" = 0.20
)
stopifnot(
  isTRUE(all.equal(
    unname(coef(fit)[names(expected)]),
    unname(expected),
    tolerance = 1e-9
  ))
)

new_data <- data.frame(
  backlog_c = c(0, 0, 5, 5),
  is_web = c(0, 1, 0, 1)
)
new_data$backlog_c2 <- new_data$backlog_c^2
new_data$pred_hours <- predict(fit, newdata = new_data)

stopifnot(isTRUE(all.equal(
  round(new_data$pred_hours, 2),
  c(5.50, 8.00, 8.75, 12.25)
)))

print(coef(fit))
print(new_data)
print(summary(fit))
~~~

**Điểm giống Python:** mô hình R giữ \(x_c\), \(x_c^2\), biến kênh và \(x_cg\); hệ số centered 5,50; 0,55; 0,02; 2,50; 0,20. **summary(fit)** trên dữ liệu dựng sẵn chỉ để học cách đọc phần mềm, không phải bằng chứng sản phẩm.

Nếu muốn dùng spline trong R, có thể cân nhắc **splines::ns(backlog, df=...)** và interaction với nhóm khi dữ liệu đủ; phải so bằng validation và kiểm tra dự báo ở vùng biên.

## 25. Bài tập thực hành độc lập

### Đề bài

Một nhóm vận hành giả định có dữ liệu **độc lập với 20 ticket ở phần trên**, mô tả **thời gian xử lý (giờ)** theo lượng backlog \(x\) và kênh App/Web \(g\), với Web = 1, App = 0. Để người học tập trung vào cách đọc hệ số, bảng dưới là **giá trị trung bình chính xác được dựng**, không phải dữ liệu nhiễu ngẫu nhiên:

| Backlog \(x\) | App (giờ) | Web (giờ) |
| ---: | ---: | ---: |
| **0** | **10** | **13** |
| **2** | **18** | **23** |
| **4** | **34** | **41** |

Giả định phương trình mô tả cần kiểm tra có dạng:

\[
\widehat y
=\beta_0+\beta_1x+\beta_2x^2
+\beta_3g+\beta_4xg.
\]

**Yêu cầu:**

1. Từ ba giá trị App, giải hệ số \(\beta_0,\beta_1,\beta_2\).
2. Từ chênh lệch Web−App tại x=0 và x=2, giải \(\beta_3,\beta_4\). Kiểm tra với x=4.
3. Viết phương trình dự báo riêng cho App và Web.
4. Tại x=2, Web−App bao nhiêu giờ? Độ dốc tức thời theo backlog của mỗi kênh là bao nhiêu?
5. Center \(x_c=x-2\). Viết lại toàn bộ mô hình và giải thích ý nghĩa của intercept, hệ số kênh và hệ số tương tác sau center.
6. Nếu chỉ giữ mô hình cộng tuyến tính không có \(xg\), nó ép chênh lệch kênh như thế nào? Điều ấy có phù hợp bảng không?
7. Một quản lý muốn dùng mô hình để dự báo tại backlog = 8. Hãy nêu **rủi ro ngoại suy** và thông tin cần kiểm tra trước khi triển khai.

### Tự đối chiếu

**Câu 1.** Với App \(g=0\):

- Tại x=0: \(\beta_0=\mathbf{10}\).
- Tại x=2: \(10+2\beta_1+4\beta_2=18\), nên \(2\beta_1+4\beta_2=8\).
- Tại x=4: \(10+4\beta_1+16\beta_2=34\), nên \(4\beta_1+16\beta_2=24\).
- Trừ hai lần phương trình đầu khỏi phương trình sau: \(8\beta_2=8\) ⇒ \(\beta_2=\mathbf1\); suy ra \(\beta_1=\mathbf2\).

**Câu 2.** Chênh lệch Web−App:

\[
\Delta(x)=\beta_3+\beta_4x.
\]

- Tại x=0, \(13-10=3\) ⇒ \(\beta_3=\mathbf3\).
- Tại x=2, \(23-18=5\) ⇒ \(3+2\beta_4=5\) ⇒ \(\beta_4=\mathbf1\).
- Tại x=4, dự báo chênh \(3+4=7\), khớp \(41-34=7\).

**Câu 3.** Mô hình đầy đủ:

\[
\boxed{\widehat y=10+2x+x^2+3g+xg.}
\]

App: \(\widehat y_A=10+2x+x^2\). Web: \(\widehat y_W=13+3x+x^2\).

**Câu 4.** Tại x=2, Web−App = **5 giờ**. Độ dốc App là \(2+2x=6\) giờ/ticket backlog, còn Web là \(3+2x=7\) giờ/ticket backlog. Đây là **độ dốc của đường dự báo**, không phải bằng chứng tác động nhân quả của tăng backlog.

**Câu 5.** Đặt \(x_c=x-2\), nên \(x=x_c+2\):

\[
\widehat y
=\boxed{18+6x_c+x_c^2+5g+x_cg.}
\]

Intercept = **18 giờ của App tại backlog 2**. Hệ số g = **5 giờ Web−App tại backlog 2**. Hệ số \(x_cg=1\) là **chênh lệch độ dốc theo backlog giữa hai kênh**; không đổi chỉ vì đổi tâm.

**Câu 6.** Mô hình cộng không có \(xg\) buộc Web−App bằng một hằng số ở mọi backlog. Nhưng bảng cho chênh lệch **3, 5, 7 giờ**, nên không thể khớp đầy đủ theo cùng cấu trúc khi giả định đúng mọi điểm.

**Câu 7.** Backlog = 8 **nằm ngoài 0–4**, nên mọi kết quả từ đa thức là ngoại suy. Về mặt đại số có thể tính một con số nhưng chưa có bằng chứng hình dạng vẫn đúng; cần dữ liệu ở backlog cao, kiểm tra tải hệ thống, thay đổi routing, mức thiếu và hiệu quả validation theo vùng. Không dùng trực tiếp số ngoại suy để cam kết nguồn lực/SLA.

## 26. Quy trình kiểm tra hồi quy có tương tác và biến đổi đặc trưng

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh, Y, X, đơn vị và phạm vi"] --> B["Kiểm tra grain, thời điểm feature và dữ liệu thiếu"]
    B --> C["EDA: phân bố X theo nhóm và scatter Y-X"]
    C --> D["M0: mô hình cộng và kiểm tra phần dư"]
    D --> E["Giả thuyết về tương tác và phi tuyến"]
    E --> F["Tạo X^2, X×G hoặc spline theo quy tắc"]
    F --> G["Fit trên train; giữ main effects"]
    G --> H["Validation theo thời gian/nhóm và vùng X"]
    H --> I{"Mô hình tốt hơn và ổn định?"}
    I -->|"Chưa"| J["Xem lại feature, likelihood, leakage, cỡ mẫu"]
    J --> E
    I -->|"Có"| K["Báo đường dự báo, contrast, SE/CI và giới hạn"]
    K --> L["Khuyến nghị có căn cứ, lưu pipeline và theo dõi drift"]
~~~

Một vòng lặp mô hình cần xem **hiệu quả ngoài mẫu và độ hợp lý của diễn giải**, không chỉ làm cho hệ số tương tác đạt ngưỡng p. Khi hướng đến vận hành, nên thiết kế **monitoring** cho phân phối backlog, cơ cấu App/Web, sai số dự báo và lỗi ngoài miền quan sát.

## 27. Checklist trước khi đưa mô hình vào báo cáo

- [ ] Đã xác định **câu hỏi kinh doanh, outcome, biến dự báo, thời điểm dự báo và đơn vị**.
- [ ] Một dòng ứng với đúng grain, không nhân bởi event/JOIN; outcome và X đã kiểm tra miền hợp lệ.
- [ ] Feature chỉ sử dụng thông tin **có sẵn tại thời điểm dự báo**, không leakage.
- [ ] Có biểu đồ phân tán và bảng **phân phối x theo nhóm**, kiểm tra overlap.
- [ ] Biết mô hình đang giả định **đường song song**, tương tác độ dốc, độ cong hay cả hai.
- [ ] Với tích \(xg\), đã giữ **main effects** \(x\) và \(g\), trừ khi ràng buộc có căn cứ.
- [ ] Với \(x^2\), đã giữ \(x\) và kiểm tra hành vi ở vùng biên.
- [ ] Hệ số tương tác được diễn giải **đúng đơn vị và tại mức x cụ thể**.
- [ ] Đã phân biệt độ dốc tức thời, chênh lệch khi x tăng nguyên đơn vị và chênh lệch nhóm.
- [ ] Nếu center hoặc scale, quy tắc được học từ **train** và dùng nhất quán ở test/sản xuất.
- [ ] Biến đổi log, log1p, spline và hinge có miền xác định, ý nghĩa và quy tắc knots rõ ràng.
- [ ] Nếu mô hình hóa log(Y), đã kiểm tra cách chuyển về thang gốc và Jensen's inequality.
- [ ] Nếu Y là 0/1 hoặc số đếm, đã cân nhắc **GLM phù hợp** và giải thích hệ số theo link.
- [ ] Có **validation** theo thời gian/nhóm/tình huống sử dụng, không chỉ \(R^2\) trên train.
- [ ] Đã kiểm tra MAE/RMSE hoặc metric phù hợp, phần dư, outlier và lỗi theo nhóm/vùng backlog.
- [ ] Có cảnh báo **ngoại suy ngoài miền x**, đặc biệt khi có bậc hai hoặc spline.
- [ ] Sai số chuẩn/khoảng tin cậy xét dị phương sai và **phụ thuộc cụm** nếu có.
- [ ] Không coi p-value nhỏ của tương tác là bằng chứng **tác động nhân quả**.
- [ ] Đã công bố mô hình so sánh, số phép thử, lựa chọn feature và giới hạn khi model selection.
- [ ] Có khả năng tái lập bằng snapshot, schema, code, tham số transform, phiên bản mô hình và người chịu trách nhiệm.

**Ghi nhớ:** **Biến tương tác** trả lời câu hỏi “mối liên hệ của X với Y **thay đổi theo điều kiện nào?**”; **biến đổi phi tuyến** trả lời “mối liên hệ ấy **thay đổi như thế nào khi X tăng?**”. Hãy tính và biểu diễn hiệu ứng **tại những giá trị X có dữ liệu hỗ trợ**, giữ đúng các main effects, kiểm tra validation, phương sai và cấu trúc nhóm. Một hồi quy có hình dạng đẹp chỉ trở thành khuyến nghị kinh doanh đáng tin khi giới hạn dự báo và giới hạn suy luận nhân quả được trình bày minh bạch.
