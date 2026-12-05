# Chọn công cụ giải tích hoặc tối ưu hóa cho một mô hình

Khi xây dựng mô hình toán học cho một vấn đề thực tế, ta thường phải trả lời hai câu hỏi khác nhau. Câu hỏi thứ nhất là hệ thống thay đổi như thế nào khi đầu vào thay đổi; câu hỏi thứ hai là nên chọn quyết định nào để đạt mục tiêu tốt nhất trong các giới hạn đã cho. Giải tích cung cấp công cụ mô tả tốc độ thay đổi, độ nhạy và cấu trúc cục bộ của mô hình. Tối ưu hóa tìm một phương án khả thi làm cực đại hoặc cực tiểu một hàm mục tiêu.

Hai nhóm công cụ có liên hệ chặt chẽ. Đạo hàm và gradient thường được dùng bên trong thuật toán tối ưu hóa liên tục; ngược lại, một bài toán tối ưu có thể cần quy hoạch tuyến tính, thuật toán đồ thị, quy hoạch động hoặc phương pháp nguyên thay vì đạo hàm. Chọn đúng công cụ bắt đầu từ cấu trúc của biến, mục tiêu, ràng buộc và loại câu hỏi cần trả lời.

Bài học thuộc chương **Mô hình và thực hành** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Chuyển một tình huống thực tế thành biến, tham số, hàm mục tiêu, ràng buộc và miền khả thi.
- Phân biệt câu hỏi phân tích bằng giải tích với câu hỏi lựa chọn phương án bằng tối ưu hóa.
- Nhận biết khi nào mô hình liên tục, khả vi phù hợp với đạo hàm, gradient, Hessian và nhân tử Lagrange.
- Chọn quy hoạch tuyến tính, quy hoạch nguyên, quy hoạch động hoặc thuật toán đồ thị khi cấu trúc bài toán yêu cầu.
- Giải một mô hình tối ưu một biến bằng đạo hàm, kiểm tra điểm tới hạn và biên miền.
- Xác định nghiệm tối ưu của một mô hình phân bổ tuyến tính bằng cách xét các đỉnh miền khả thi.
- Giải thích mối liên hệ giữa bình phương tối thiểu, đạo hàm và tối ưu hóa.
- Phân biệt nghiệm tối ưu cục bộ với nghiệm tối ưu toàn cục và nhận biết vai trò của tính lồi.
- Đánh giá độ nhạy, tính khả thi, tính không bị chặn và giới hạn của mô hình.
- Lập quy trình lựa chọn, giải, kiểm chứng và diễn giải công cụ toán học cho một mô hình.

## 1. Bắt đầu từ câu hỏi của mô hình

Một mô hình toán học là cách biểu diễn có cấu trúc một phần của thế giới thực bằng biến, tham số, quan hệ và giả định. Mô hình không cần mô tả mọi chi tiết; nó cần giữ lại những yếu tố ảnh hưởng đến câu hỏi đang được nghiên cứu.

Ví dụ, khi phân tích thời gian xử lý một tác vụ, ta có thể mô hình hóa:

\[
T=f(n,c),
\]

trong đó \(n\) là kích thước đầu vào, \(c\) là số lõi xử lý và \(T\) là thời gian hoàn thành. Nếu câu hỏi là thời gian thay đổi nhanh thế nào khi tăng số lõi, ta cần phân tích độ nhạy theo \(c\). Nếu câu hỏi là nên phân bổ bao nhiêu lõi cho mỗi dịch vụ khi tổng số lõi bị giới hạn, ta cần một bài toán tối ưu hóa.

Trước khi chọn công cụ, hãy viết câu hỏi thành một trong các dạng sau:

- **Mô tả:** Đại lượng đầu ra phụ thuộc đầu vào như thế nào?
- **Dự đoán:** Đầu ra sẽ có giá trị bao nhiêu ở một trạng thái mới?
- **Độ nhạy:** Đầu ra thay đổi bao nhiêu khi một đầu vào thay đổi nhỏ?
- **Tối ưu:** Phương án khả thi nào làm mục tiêu lớn nhất hoặc nhỏ nhất?
- **Khả thi:** Có phương án nào đáp ứng tất cả giới hạn hay không?
- **Đánh đổi:** Các phương án cân bằng nhiều mục tiêu như thế nào?

Một bài toán có thể chứa nhiều câu hỏi. Ta có thể dùng giải tích để hiểu hàm mục tiêu, rồi dùng tối ưu hóa để chọn phương án tốt nhất.

## 2. Cấu trúc cơ bản của một mô hình tối ưu

Một bài toán tối ưu thường có bốn thành phần.

### 2.1. Biến quyết định

Biến quyết định là các đại lượng mà người giải có thể lựa chọn.

Ví dụ:

\[
x=\text{số giờ dành cho tác vụ A},
\qquad
y=\text{số giờ dành cho tác vụ B}.
\]

Biến có thể là:

- Liên tục: thời gian, tỷ lệ tài nguyên, lượng vật liệu có thể chia nhỏ.
- Nguyên: số máy chủ, số nhân viên, số gói cần mua.
- Nhị phân: bật/tắt, chọn/không chọn, triển khai/không triển khai.
- Vector hoặc ma trận: tham số mô hình, luồng hàng hóa, trạng thái theo thời gian.

Kiểu biến là dấu hiệu quan trọng khi chọn thuật toán. Một biến số máy chủ không thể nhận giá trị 3.7 nếu máy chủ chỉ được triển khai theo đơn vị nguyên.

### 2.2. Tham số

Tham số là dữ liệu đầu vào được xem là đã biết trong một lần giải mô hình, chẳng hạn năng lực máy, ngân sách, đơn giá hoặc nhu cầu dự kiến.

Ký hiệu tổng quát:

\[
\theta=(\theta_1,\ldots,\theta_p).
\]

Trong thực tế, tham số có thể được ước lượng từ dữ liệu và có sai số. Cần phân biệt tham số mô hình với biến quyết định: tham số mô tả bối cảnh, còn biến quyết định là thứ ta đang lựa chọn.

### 2.3. Hàm mục tiêu

Hàm mục tiêu đo chất lượng của một phương án:

\[
\min_{x\in\mathcal F} f(x)
\qquad\text{hoặc}\qquad
\max_{x\in\mathcal F} f(x).
\]

Ví dụ:

- Tối thiểu hóa chi phí hoặc độ trễ.
- Tối đa hóa lợi nhuận hoặc thông lượng.
- Tối thiểu hóa sai số dự báo.
- Tối đa hóa độ phủ dịch vụ.

Phải xác định rõ đại lượng được tối ưu và đơn vị của nó. Một hàm mục tiêu viết sai đơn vị hoặc không phản ánh mục tiêu thực tế sẽ tạo ra nghiệm toán học nhưng không có ý nghĩa vận hành.

### 2.4. Ràng buộc và miền khả thi

Ràng buộc biểu diễn những giới hạn mà phương án phải thỏa:

\[
g_i(x)\leq0,\qquad
h_j(x)=0.
\]

Miền khả thi là tập:

\[
\mathcal F=
\{x:\ g_i(x)\leq0,\ h_j(x)=0,\ x\in\mathcal D\},
\]

trong đó \(\mathcal D\) quy định miền giá trị của biến, chẳng hạn \(x\geq0\) hoặc \(x\in\mathbb Z\).

Nếu \(\mathcal F\) rỗng, mô hình không có phương án thỏa tất cả điều kiện. Nếu hàm mục tiêu có thể cải thiện vô hạn trong miền khả thi, bài toán có thể không bị chặn và không có nghiệm tối ưu hữu hạn.

## 3. Giải tích trả lời câu hỏi nào?

Giải tích nghiên cứu giới hạn, đạo hàm, tích phân và hành vi của hàm. Với một mô hình \(y=f(x)\), đạo hàm:

\[
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}h
\]

mô tả tốc độ thay đổi tức thời khi \(x\) biến thiên.

Giải tích đặc biệt hữu ích khi câu hỏi liên quan đến:

- Tốc độ tăng hoặc giảm.
- Độ nhạy của đầu ra đối với đầu vào.
- Xấp xỉ thay đổi nhỏ.
- Điểm cực trị của hàm trơn.
- Tổng tích lũy hoặc đại lượng liên tục theo thời gian.
- Hành vi tiệm cận khi quy mô tăng lớn.

### 3.1. Đạo hàm để phân tích độ nhạy

Nếu \(y=f(x)\), thay đổi nhỏ \(\Delta x\) tạo ra xấp xỉ:

\[
\Delta y\approx f'(x)\Delta x.
\]

Đạo hàm lớn về trị tuyệt đối cho biết đầu ra nhạy với thay đổi nhỏ của đầu vào tại điểm đang xét. Đạo hàm dương cho biết hàm đang tăng; đạo hàm âm cho biết hàm đang giảm.

Ví dụ, thời gian xử lý theo kích thước dữ liệu:

\[
T(n)=0.002n^2+3n+20.
\]

Ta có:

\[
T'(n)=0.004n+3.
\]

Tại \(n=1000\):

\[
T'(1000)=7.
\]

Xấp xỉ cục bộ cho biết khi kích thước tăng thêm một đơn vị gần điểm này, thời gian tăng khoảng 7 đơn vị thời gian theo đơn vị của mô hình. Đạo hàm giúp phân tích độ nhạy, nhưng tự nó chưa trả lời nên chọn \(n\) bằng bao nhiêu.

### 3.2. Đạo hàm để tìm điểm cực trị

Với hàm một biến khả vi, một cực trị địa phương nằm bên trong miền xác định thường phải thỏa:

\[
f'(x^\ast)=0.
\]

Các điểm thỏa điều kiện này là điểm tới hạn, nhưng không phải điểm nào cũng là cực trị. Cần xét đạo hàm bậc hai, dấu đạo hàm hai phía và biên miền.

Với hàm nhiều biến:

\[
\nabla f(x^\ast)=0
\]

là điều kiện cần bậc nhất cho cực trị địa phương ở điểm bên trong miền, khi hàm khả vi.

Điều kiện đạo hàm bằng 0 chỉ là bước tìm ứng viên. Ta vẫn phải kiểm tra tính khả thi và so sánh giá trị hàm tại các ứng viên cùng biên miền.

### 3.3. Tích phân để mô tả tích lũy

Nếu \(r(t)\) là tốc độ tiêu thụ tài nguyên tại thời điểm \(t\), tổng lượng tài nguyên trong khoảng \([0,T]\) có thể được mô tả bởi:

\[
C(T)=\int_0^T r(t)\,dt.
\]

Tích phân phù hợp với câu hỏi về tổng lượng tích lũy, năng lượng, lưu lượng hoặc xác suất trên một miền liên tục. Nếu cần chọn lịch phân bổ tài nguyên để giảm tổng chi phí, tích phân có thể tạo ra hàm mục tiêu cho một bài toán tối ưu hóa.

## 4. Tối ưu hóa trả lời câu hỏi nào?

Tối ưu hóa nghiên cứu việc chọn biến quyết định trong miền khả thi để đạt giá trị tốt nhất của hàm mục tiêu.

Dạng tổng quát:

\[
\boxed{
\min_x f(x)
\quad\text{subject to}\quad
g_i(x)\leq0,\quad h_j(x)=0.
}
\]

Tối ưu hóa cần có mục tiêu và miền khả thi rõ ràng. Một mô hình chỉ có hàm mô tả \(y=f(x)\) chưa phải bài toán tối ưu nếu chưa nêu đại lượng cần tối ưu và các điều kiện lựa chọn.

### 4.1. Tối ưu không ràng buộc

Nếu không có ràng buộc ngoài miền xác định, ta tìm:

\[
\min_{x\in\mathcal D}f(x).
\]

Với hàm khả vi một biến, đạo hàm giúp tìm điểm tới hạn. Với hàm nhiều biến, gradient giúp tìm hướng giảm nhanh nhất.

### 4.2. Tối ưu có ràng buộc

Nếu biến phải thỏa điều kiện, chẳng hạn:

\[
x+y\leq B,\qquad x\geq0,\ y\geq0,
\]

thì ta chỉ được chọn điểm trong miền khả thi. Điểm tối ưu có thể nằm ở bên trong, trên biên hoặc tại giao điểm của nhiều ràng buộc.

Đạo hàm vẫn có thể hữu ích, nhưng phải xét điều kiện ràng buộc. Với ràng buộc đẳng thức trơn, nhân tử Lagrange là một công cụ phổ biến.

### 4.3. Tối ưu rời rạc

Nếu biến chỉ nhận giá trị nguyên hoặc nhị phân, đạo hàm theo biến đó không mô tả các bước lựa chọn hợp lệ. Ta thường cần quy hoạch nguyên, quy hoạch động, tìm kiếm tổ hợp hoặc thuật toán đồ thị.

Ví dụ, chọn máy chủ nào để bật là biến nhị phân:

\[
z_i\in\{0,1\}.
\]

Không có ý nghĩa vận hành khi chọn \(z_i=0.4\). Một phương pháp tối ưu liên tục có thể tạo ra nghiệm phân số, nhưng nghiệm đó không nhất thiết là phương án triển khai được.

## 5. Quyết định giữa giải tích và tối ưu hóa

Hai công cụ không loại trừ nhau. Bảng sau giúp chọn điểm bắt đầu theo câu hỏi.

| Câu hỏi chính | Công cụ bắt đầu phù hợp | Lý do |
|---|---|---|
| Đầu ra tăng hay giảm khi đầu vào đổi? | Đạo hàm, gradient | Đo tốc độ thay đổi cục bộ |
| Đầu ra nhạy đến mức nào? | Đạo hàm, vi phân, số điều kiện | Định lượng ảnh hưởng của nhiễu |
| Tổng tích lũy theo thời gian là bao nhiêu? | Tích phân | Cộng liên tục các đóng góp |
| Hàm trơn đạt cực trị ở đâu? | Đạo hàm, Hessian | Tìm và phân loại ứng viên cực trị |
| Chọn phương án tốt nhất dưới giới hạn? | Tối ưu hóa | Tìm điểm tốt nhất trong miền khả thi |
| Phân bổ tài nguyên với quan hệ tuyến tính? | Quy hoạch tuyến tính | Khai thác cấu trúc tuyến tính |
| Chọn số lượng nguyên hoặc bật/tắt? | Quy hoạch nguyên | Biểu diễn lựa chọn rời rạc |
| Quyết định theo nhiều giai đoạn? | Quy hoạch động | Tận dụng cấu trúc trạng thái và giai đoạn |
| Tìm đường đi hoặc luồng trên mạng? | Thuật toán đồ thị | Khai thác cấu trúc nút và cạnh |
| Có bất định trong nhu cầu hoặc chi phí? | Tối ưu ngẫu nhiên hoặc bền vững | Đưa phân phối hoặc kịch bản vào mô hình |

Một quy tắc thực hành:

- Nếu mục tiêu là **hiểu hành vi của hàm**, bắt đầu bằng giải tích.
- Nếu mục tiêu là **chọn một quyết định tốt nhất**, bắt đầu bằng mô hình tối ưu hóa.
- Nếu bài toán tối ưu liên tục và trơn, dùng giải tích để xây dựng hoặc giải mô hình.
- Nếu biến rời rạc, hàm không trơn hoặc cấu trúc có tính tổ hợp, chọn phương pháp tối ưu tương ứng.

## 6. Kiểm tra miền biến trước khi lấy đạo hàm

Một trong những bước dễ bị bỏ qua là xác định miền giá trị hợp lệ của biến. Một nghiệm đạo hàm bằng 0 có thể nằm ngoài miền được phép hoặc vi phạm ràng buộc.

Ví dụ, nếu \(q\) là số sản phẩm, ta có thể có:

\[
0\leq q\leq q_{\max}.
\]

Nghiệm không ràng buộc \(q^\ast\) cần được so sánh với hai biên 0 và \(q_{\max}\). Nếu nghiệm nằm ngoài khoảng, nghiệm tối ưu có ràng buộc thường nằm tại một biên.

Với một hàm liên tục trên đoạn đóng \([a,b]\), định lý giá trị lớn nhất và nhỏ nhất bảo đảm hàm đạt cực đại và cực tiểu. Để tìm chúng, cần kiểm tra:

1. Các điểm tới hạn bên trong đoạn.
2. Điểm mà đạo hàm không tồn tại nhưng hàm vẫn xác định.
3. Hai đầu mút \(a,b\).

Không thể chỉ giải \(f'(x)=0\) rồi bỏ qua biên.

## 7. Ví dụ 1: dùng giải tích để tối đa hóa lợi nhuận

Một doanh nghiệp bán một sản phẩm. Giả sử giá bán phụ thuộc lượng bán \(q\) theo mô hình:

\[
p(q)=100-2q,
\]

chi phí biến đổi trên mỗi đơn vị là 20, chi phí cố định là 100. Giả sử \(q\) liên tục trong mô hình xấp xỉ và:

\[
0\leq q\leq50
\]

để giá không âm.

Doanh thu:

\[
R(q)=p(q)q=(100-2q)q.
\]

Tổng chi phí:

\[
C(q)=100+20q.
\]

Lợi nhuận:

\[
\begin{aligned}
P(q)
&=R(q)-C(q)\\
&=(100-2q)q-(100+20q)\\
&=80q-2q^2-100.
\end{aligned}
\]

### 7.1. Tìm ứng viên bằng đạo hàm

Đạo hàm:

\[
P'(q)=80-4q.
\]

Giải:

\[
P'(q)=0
\quad\Longrightarrow\quad q^\ast=20.
\]

Đạo hàm bậc hai:

\[
P''(q)=-4<0.
\]

Vì hàm lõm trên toàn miền, điểm \(q=20\) là cực đại toàn cục trên miền thực đang xét.

### 7.2. Kiểm tra biên miền

Tính:

\[
P(0)=-100,
\]

\[
P(20)=80(20)-2(20)^2-100=700,
\]

\[
P(50)=80(50)-2(50)^2-100=-1100.
\]

Giá trị tại \(q=20\) lớn nhất, nên nghiệm tối ưu là:

\[
\boxed{q^\ast=20.}
\]

Giá bán tương ứng:

\[
p(20)=100-40=60.
\]

Doanh thu bằng \(60\times20=1200\), tổng chi phí bằng \(100+20\times20=500\), lợi nhuận bằng 700.

### 7.3. Nếu có giới hạn sản xuất thấp hơn

Giả sử công suất chỉ cho phép \(q\leq15\). Điểm cực đại không ràng buộc \(20\) không khả thi. Vì \(P'(q)>0\) trên \([0,15]\), lợi nhuận tăng trong toàn khoảng, nên nghiệm tối ưu có ràng buộc là:

\[
q^\ast=15.
\]

Đây là lý do phải kiểm tra miền khả thi sau khi tìm nghiệm bằng giải tích.

### 7.4. Nếu số sản phẩm phải là số nguyên

Nếu \(q\in\mathbb Z_{\geq0}\), ta không thể bán 20.4 sản phẩm. Trong ví dụ này, nghiệm liên tục \(q=20\) đã là số nguyên nên vẫn hợp lệ. Nhưng nói chung, cần so sánh các giá trị nguyên lân cận hoặc dùng phương pháp tối ưu nguyên khi có nhiều biến và ràng buộc phức tạp.

## 8. Ví dụ 2: dùng quy hoạch tuyến tính để phân bổ tài nguyên

Một nhóm có hai loại công việc, A và B. Gọi:

\[
x=\text{số đơn vị công việc A},
\qquad
y=\text{số đơn vị công việc B}.
\]

Mỗi đơn vị A tạo 40 điểm giá trị và dùng 2 giờ tài nguyên loại 1, 1 giờ tài nguyên loại 2. Mỗi đơn vị B tạo 30 điểm giá trị và dùng 1 giờ loại 1, 2 giờ loại 2.

Nhóm có tối đa 100 giờ loại 1 và 80 giờ loại 2. Mô hình:

\[
\max 40x+30y
\]

với:

\[
\begin{cases}
2x+y\leq100,\\
x+2y\leq80,\\
x\geq0,\ y\geq0.
\end{cases}
\]

Đây là quy hoạch tuyến tính vì hàm mục tiêu và các ràng buộc đều tuyến tính.

### 8.1. Xác định các đỉnh miền khả thi

Các đỉnh được tạo bởi giao điểm của các đường biên:

- Gốc tọa độ \((0,0)\).
- Trên trục \(x\): \(y=0\), suy ra \(x\leq50\), có đỉnh \((50,0)\).
- Trên trục \(y\): \(x=0\), suy ra \(y\leq40\), có đỉnh \((0,40)\).
- Giao của hai ràng buộc tài nguyên:

\[
\begin{cases}
2x+y=100,\\
x+2y=80.
\end{cases}
\]

Từ phương trình đầu \(y=100-2x\). Thay vào phương trình thứ hai:

\[
x+2(100-2x)=80
\]

\[
-3x=-120
\quad\Longrightarrow\quad x=40,
\]

và:

\[
y=100-2(40)=20.
\]

Giao điểm là \((40,20)\).

### 8.2. So sánh hàm mục tiêu tại các đỉnh

| Điểm \((x,y)\) | Giá trị \(40x+30y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((50,0)\) | 2000 |
| \((0,40)\) | 1200 |
| \((40,20)\) | 2200 |

Nghiệm tối ưu:

\[
\boxed{(x^\ast,y^\ast)=(40,20)}
\]

với giá trị mục tiêu 2200.

### 8.3. Vì sao không cần đạo hàm để giải ví dụ này?

Hàm mục tiêu tuyến tính có gradient không đổi:

\[
\nabla f=(40,30)^T.
\]

Gradient cho hướng tăng giá trị mục tiêu, nhưng không tự xác định điểm tối ưu trong miền có ràng buộc. Với quy hoạch tuyến tính có miền khả thi đa diện và nghiệm tối ưu hữu hạn, tồn tại một nghiệm tối ưu tại ít nhất một đỉnh. Vì vậy, phương pháp simplex hoặc các phương pháp điểm trong có thể giải bài toán quy mô lớn; ví dụ nhỏ có thể xét các đỉnh.

Nếu \(x,y\) phải nguyên, bài toán chuyển thành quy hoạch tuyến tính nguyên. Không thể mặc nhiên làm tròn nghiệm liên tục vì phép làm tròn có thể vi phạm ràng buộc hoặc làm mất tối ưu.

## 9. Ví dụ 3: khi biến quyết định là rời rạc

Một hệ thống có 4 dịch vụ, mỗi dịch vụ hoặc được đặt lên máy chủ A hoặc máy chủ B. Đặt:

\[
z_i=
\begin{cases}
1,&\text{nếu dịch vụ }i\text{ đặt trên A},\\
0,&\text{nếu đặt trên B}.
\end{cases}
\]

Các biến \(z_i\) chỉ nhận 0 hoặc 1. Nếu chi phí và tải của mỗi dịch vụ đã biết, ta có thể đặt mục tiêu giảm tổng chi phí hoặc cân bằng tải, cùng các ràng buộc dung lượng.

Ví dụ, tổng tải trên A:

\[
L_A=\sum_{i=1}^{4}a_i z_i,
\]

và trên B:

\[
L_B=\sum_{i=1}^{4}a_i(1-z_i).
\]

Điều kiện dung lượng:

\[
L_A\leq C_A,\qquad L_B\leq C_B.
\]

Đây là mô hình rời rạc. Đạo hàm theo \(z_i\) không có diễn giải như thay đổi liên tục giữa hai vị trí triển khai. Ta có thể dùng quy hoạch nguyên, tìm kiếm nhánh cận hoặc một thuật toán tổ hợp phù hợp.

Nếu số dịch vụ nhỏ, có thể liệt kê \(2^4=16\) phương án và kiểm tra từng phương án. Khi số dịch vụ lớn, vét cạn tăng theo hàm mũ và cần phương pháp tốt hơn.

## 10. Ví dụ 4: kết hợp giải tích và tối ưu hóa trong hồi quy

Giả sử có các quan sát \((x_i,y_i)\), ta muốn tìm đường thẳng:

\[
\hat y_i=ax_i+b
\]

sao cho tổng bình phương sai số nhỏ nhất:

\[
\min_{a,b}
L(a,b)=\sum_{i=1}^{N}(ax_i+b-y_i)^2.
\]

Đây là một bài toán tối ưu hóa. Hàm mục tiêu khả vi và là hàm bậc hai theo \(a,b\), nên ta có thể dùng đạo hàm để tìm điểm dừng.

Tính các đạo hàm riêng:

\[
\frac{\partial L}{\partial a}
=
2\sum_{i=1}^{N}x_i(ax_i+b-y_i),
\]

\[
\frac{\partial L}{\partial b}
=
2\sum_{i=1}^{N}(ax_i+b-y_i).
\]

Tại nghiệm tối ưu không ràng buộc, gradient bằng 0:

\[
\nabla L(a,b)=0.
\]

Ta thu được hệ phương trình chuẩn. Nếu viết dưới dạng ma trận \(X\theta\approx y\), với:

\[
X=
\begin{bmatrix}
x_1&1\\
x_2&1\\
\vdots&\vdots\\
x_N&1
\end{bmatrix},
\qquad
\theta=
\begin{bmatrix}a\\b\end{bmatrix},
\]

thì bài toán là:

\[
\min_\theta\|X\theta-y\|_2^2.
\]

Có thể giải bằng QR hoặc SVD để tránh hình thành \(X^TX\) khi vấn đề số nhạy. Đây là ví dụ điển hình trong đó tối ưu hóa xác định mục tiêu, còn giải tích và đại số tuyến tính cung cấp công cụ giải.

## 11. Công cụ tối ưu hóa thường gặp

Cấu trúc của mô hình quyết định phương pháp.

| Loại mô hình | Đặc điểm | Công cụ thường dùng |
|---|---|---|
| Tối ưu liên tục trơn không ràng buộc | Hàm khả vi, biến thực | Gradient descent, Newton, quasi-Newton |
| Tối ưu liên tục có ràng buộc | Có bất đẳng thức hoặc đẳng thức | Lagrange, KKT, phương pháp điểm trong |
| Quy hoạch tuyến tính | Mục tiêu và ràng buộc tuyến tính | Simplex, interior-point |
| Quy hoạch bậc hai | Mục tiêu bậc hai, ràng buộc thường tuyến tính | Quadratic programming |
| Quy hoạch nguyên | Một số biến nguyên hoặc nhị phân | Branch-and-bound, cutting planes |
| Quy hoạch động | Quyết định theo giai đoạn, có trạng thái | Dynamic programming |
| Bài toán mạng | Nút, cạnh, luồng, đường đi | Shortest path, max-flow, min-cost flow |
| Tối ưu ngẫu nhiên | Dữ liệu hoặc kết quả ngẫu nhiên | Stochastic programming, stochastic gradient |
| Tối ưu bền vững | Tham số bất định theo tập kịch bản | Robust optimization |

Không nên chọn thuật toán chỉ vì tên gọi quen thuộc. Cần kiểm tra giả định toán học của thuật toán có phù hợp với biến, hàm mục tiêu và ràng buộc hay không.

## 12. Tối ưu liên tục: gradient, Hessian và tính lồi

Với hàm nhiều biến \(f:\mathbb R^n\to\mathbb R\), gradient:

\[
\nabla f(x)
\]

chỉ hướng tăng nhanh nhất theo chuẩn Euclid. Hướng giảm nhanh nhất là hướng ngược gradient.

Một bước gradient descent:

\[
\boxed{x_{k+1}=x_k-\eta_k\nabla f(x_k)}
\]

với \(\eta_k>0\) là bước học.

### 12.1. Vai trò của Hessian

Hessian là ma trận đạo hàm riêng bậc hai:

\[
\nabla^2f(x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{bmatrix}.
\]

Hessian mô tả độ cong cục bộ. Với điểm dừng của hàm hai lần khả vi:

- Hessian xác định dương: cực tiểu địa phương nghiêm ngặt.
- Hessian xác định âm: cực đại địa phương nghiêm ngặt.
- Hessian không xác định: thường là điểm yên ngựa.
- Hessian bán xác định hoặc suy biến: kiểm tra bậc hai chưa đủ để kết luận.

### 12.2. Tính lồi và nghiệm toàn cục

Một hàm \(f\) là lồi trên miền lồi nếu với mọi \(x,y\) trong miền và \(0\leq\lambda\leq1\):

\[
f(\lambda x+(1-\lambda)y)
\leq\lambda f(x)+(1-\lambda)f(y).
\]

Với hàm khả vi trên miền lồi, điều kiện:

\[
\nabla f(x^\ast)=0
\]

đủ để \(x^\ast\) là nghiệm cực tiểu toàn cục. Nếu hàm lồi nghiêm ngặt, nghiệm cực tiểu nếu tồn tại là duy nhất.

Tính lồi làm bài toán dễ phân tích hơn vì mọi cực tiểu địa phương đều là cực tiểu toàn cục. Với hàm không lồi, thuật toán gradient có thể dừng ở cực tiểu địa phương hoặc điểm dừng khác.

### 12.3. Chọn bước và hội tụ

Gradient cho hướng nhưng không tự chọn độ dài bước. Bước quá lớn có thể làm hàm tăng hoặc dao động; bước quá nhỏ khiến tiến độ chậm. Các phương pháp như line search, trust region hoặc quy tắc learning rate thích nghi giúp kiểm soát bước.

Điều kiện dừng thường dựa trên chuẩn gradient, thay đổi hàm mục tiêu hoặc thay đổi nghiệm giữa các vòng lặp. Một điều kiện dừng số nhỏ không tự động chứng minh đã tìm được nghiệm toàn cục nếu mô hình không lồi.

## 13. Tối ưu có ràng buộc và nhân tử Lagrange

Xét bài toán:

\[
\min_x f(x)
\quad\text{subject to}\quad g(x)=0.
\]

Tại nghiệm tối ưu chính quy, gradient của mục tiêu song song với gradient của ràng buộc:

\[
\boxed{\nabla f(x^\ast)=\lambda\nabla g(x^\ast).}
\]

Ta xây dựng hàm Lagrange:

\[
\mathcal L(x,\lambda)=f(x)-\lambda g(x)
\]

và giải hệ:

\[
\nabla_x\mathcal L=0,\qquad g(x)=0.
\]

Dấu của \(\lambda\) phụ thuộc quy ước định nghĩa hàm Lagrange; cần dùng nhất quán trong toàn bộ phép tính.

### 13.1. Ví dụ phân bổ hai biến với tổng cố định

Muốn cực đại hóa:

\[
f(x,y)=xy
\]

với:

\[
x+y=10,\qquad x,y\geq0.
\]

Hàm Lagrange:

\[
\mathcal L(x,y,\lambda)=xy-\lambda(x+y-10).
\]

Điều kiện dừng:

\[
\frac{\partial\mathcal L}{\partial x}=y-\lambda=0,
\]

\[
\frac{\partial\mathcal L}{\partial y}=x-\lambda=0,
\]

\[
x+y=10.
\]

Từ hai phương trình đầu \(x=y\). Do đó:

\[
x=y=5,\qquad f(5,5)=25.
\]

Ở biên \(x=0\) hoặc \(y=0\), giá trị hàm bằng 0. Vì vậy điểm \((5,5)\) là cực đại trên đoạn khả thi.

### 13.2. Ràng buộc bất đẳng thức

Với ràng buộc \(g_i(x)\leq0\), điều kiện tối ưu tổng quát thường được mô tả bằng điều kiện Karush–Kuhn–Tucker (KKT), bao gồm:

- Tính khả thi của biến và ràng buộc.
- Điều kiện dừng của Lagrange.
- Nhân tử của bất đẳng thức không âm theo quy ước chuẩn.
- Điều kiện bù trừ: nhân tử chỉ có thể dương khi ràng buộc tương ứng đang chặt.

KKT là điều kiện cần dưới các giả định chính quy thích hợp; trong bài toán lồi với điều kiện khả thi phù hợp, chúng có thể trở thành điều kiện đủ cho tối ưu toàn cục.

## 14. Mô hình không trơn hoặc có hàm mục tiêu từng đoạn

Không phải mô hình thực tế nào cũng khả vi. Ví dụ:

\[
f(x)=|x|
\]

không có đạo hàm tại \(x=0\), dù hàm liên tục và có cực tiểu tại đó.

Một mô hình chi phí có thể chứa phí cố định, ngưỡng hoặc lựa chọn bật/tắt, tạo ra hàm từng đoạn hoặc gián đoạn. Khi đó, giải phương trình \(f'(x)=0\) có thể bỏ qua điểm gấp khúc hoặc không áp dụng được.

Công cụ phù hợp có thể gồm:

- Kiểm tra trực tiếp các điểm gấp khúc và biên.
- Phương pháp tối ưu không trơn hoặc dưới gradient.
- Quy hoạch tuyến tính với biến phụ để biểu diễn giá trị tuyệt đối.
- Quy hoạch nguyên nếu xuất hiện lựa chọn rời rạc.

Ví dụ, để tối thiểu hóa \(|x-3|\) trên \([0,10]\), điểm tối ưu là \(x=3\), nơi hàm không khả vi. Ta nhận ra điều này bằng cấu trúc hình học hoặc biểu diễn tương đương, không cần giải \(f'(x)=0\).

## 15. Nhiều mục tiêu và đánh đổi

Một mô hình có thể cần tối thiểu hóa đồng thời chi phí và độ trễ, hoặc tối đa hóa thông lượng và độ tin cậy. Hai mục tiêu có thể xung đột.

Có hai cách thường dùng:

1. **Kết hợp có trọng số:**

\[
\min_x \alpha C(x)+\beta T(x)
\]

với \(\alpha,\beta\geq0\) thể hiện mức ưu tiên tương đối.

2. **Tối ưu đa mục tiêu:** tìm các phương án Pareto, trong đó không thể cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu khác.

Trọng số cần được chọn có ý nghĩa. Nếu chi phí đo bằng đồng còn độ trễ đo bằng mili giây, cộng trực tiếp hai đại lượng có thể vô nghĩa nếu không chuẩn hóa hoặc diễn giải trọng số đúng đơn vị.

Không có một phương án “tốt nhất” duy nhất nếu chưa xác định cách đánh đổi giữa các mục tiêu.

## 16. Bất định và mô hình thực tế

Tham số trong mô hình thường không chắc chắn. Nhu cầu, tải hệ thống, thời gian xử lý hoặc giá đầu vào có thể thay đổi.

### 16.1. Tối ưu theo giá trị kỳ vọng

Nếu chi phí \(C(x,\omega)\) phụ thuộc vào kịch bản ngẫu nhiên \(\omega\), có thể tối thiểu hóa chi phí kỳ vọng:

\[
\min_x E[C(x,\omega)].
\]

Cách này phù hợp khi mục tiêu là hiệu quả trung bình và phân phối xác suất có thể mô hình hóa hợp lý.

### 16.2. Tối ưu bền vững

Nếu cần bảo đảm phương án hoạt động trong nhiều kịch bản, có thể tối ưu hóa theo trường hợp xấu nhất:

\[
\min_x\max_{\omega\in\Omega}C(x,\omega).
\]

Cách tiếp cận này thường thận trọng hơn nhưng có thể tạo chi phí cao. Chọn kỳ vọng hay trường hợp xấu nhất phụ thuộc mức chấp nhận rủi ro và hậu quả khi hệ thống thất bại.

### 16.3. Phân tích độ nhạy của nghiệm

Sau khi tìm được nghiệm \(x^\ast\), thay đổi tham số \(\theta\) trong một khoảng hợp lý và quan sát nghiệm:

\[
x^\ast(\theta).
\]

Nếu nghiệm thay đổi mạnh khi tham số thay đổi rất nhỏ, quyết định có thể nhạy và cần thu thập dữ liệu tốt hơn hoặc xây dựng phương án dự phòng.

Phân tích độ nhạy giúp kiểm tra độ bền của quyết định, chứ không chỉ kiểm tra độ chính xác của phép giải.

## 17. Cách đánh giá một lời giải tối ưu

Một bộ giải trả về trạng thái “optimal” không thay thế việc kiểm tra mô hình và kết quả. Cần xem xét:

### 17.1. Tính khả thi

Thay nghiệm vào từng ràng buộc:

\[
g_i(x^\ast)\leq0,\qquad h_j(x^\ast)=0.
\]

Trong tính toán số, ràng buộc có thể được thỏa trong một dung sai. Cần kiểm tra mức vi phạm thực tế, không chỉ tin vào nhãn trạng thái.

### 17.2. Giá trị mục tiêu

Tính lại hàm mục tiêu từ nghiệm và đơn vị gốc. Kiểm tra có dùng đúng chiều tối ưu hay không: cực đại và cực tiểu rất dễ bị đảo khi chuyển đổi giữa lợi ích và chi phí.

### 17.3. Tính tối ưu

- Với bài toán lồi, kiểm tra điều kiện tối ưu và giả định lồi.
- Với quy hoạch tuyến tính, kiểm tra nghiệm và trạng thái tối ưu của bộ giải.
- Với bài toán nguyên, kiểm tra cận trên/cận dưới và khoảng cách tối ưu nếu bộ giải chưa chứng minh tối ưu tuyệt đối.
- Với thuật toán heuristic, phân biệt phương án tốt tìm được với nghiệm tối ưu đã được chứng minh.

### 17.4. Kiểm tra đơn vị và quy mô

Một nghiệm có thể thỏa phương trình nhưng sai vì nhầm phút với giây, byte với bit, hoặc nghìn đơn vị với đơn vị đơn. Kiểm tra thứ nguyên thường phát hiện lỗi mô hình trước khi chạy thuật toán.

### 17.5. Đối chiếu với thực tế

So sánh dự báo và quyết định với dữ liệu quan sát hoặc thử nghiệm. Nếu mô hình dự đoán không phù hợp, cần xem lại giả định, tham số, biến bị bỏ sót và cách đo lường.

## 18. Quy trình lựa chọn công cụ cho một mô hình

Có thể dùng quy trình sau trong một bài toán thực hành:

1. **Nêu câu hỏi quyết định.** Cần mô tả, dự đoán, phân tích độ nhạy hay chọn phương án tốt nhất?
2. **Xác định biến.** Biến nào là đầu vào, biến nào là quyết định, biến nào là trạng thái?
3. **Xác định kiểu biến.** Liên tục, nguyên, nhị phân, vector hay biến theo thời gian?
4. **Xây dựng hàm quan hệ.** Mô tả đầu ra theo biến và tham số.
5. **Chọn mục tiêu.** Nêu rõ đại lượng cần cực đại hoặc cực tiểu và đơn vị.
6. **Viết ràng buộc.** Biểu diễn ngân sách, năng lực, miền giá trị và điều kiện logic.
7. **Kiểm tra cấu trúc.** Hàm có trơn, tuyến tính, lồi, rời rạc hay ngẫu nhiên?
8. **Chọn công cụ.** Đạo hàm/gradient cho độ nhạy và tối ưu trơn; LP, IP, DP hoặc thuật toán đồ thị cho cấu trúc tương ứng.
9. **Giải và kiểm tra ứng viên.** Kiểm tra điểm tới hạn, biên, ràng buộc và trạng thái của bộ giải.
10. **Đánh giá độ nhạy.** Thay đổi tham số trong khoảng hợp lý và xem nghiệm thay đổi thế nào.
11. **Kiểm chứng mô hình.** Đối chiếu với dữ liệu hoặc kịch bản thực tế.
12. **Diễn giải quyết định.** Nêu nghiệm, giá trị mục tiêu, giả định, giới hạn và đánh đổi.

## 19. Bảng quyết định nhanh

| Đặc điểm quan sát được | Câu hỏi nên đặt | Hướng công cụ |
|---|---|---|
| Hàm liên tục, khả vi | Đạo hàm và gradient có tồn tại ổn định không? | Giải tích, tối ưu trơn |
| Hàm lồi, miền lồi | Có thể bảo đảm tối ưu toàn cục không? | Tối ưu lồi |
| Hàm tuyến tính, ràng buộc tuyến tính | Miền khả thi có phải đa diện không? | Quy hoạch tuyến tính |
| Biến nguyên hoặc nhị phân | Có cần chọn theo đơn vị rời rạc không? | Quy hoạch nguyên |
| Quyết định nối tiếp theo thời gian | Có thể mô tả trạng thái và phương trình truy hồi không? | Quy hoạch động |
| Quan hệ đường đi hoặc luồng | Có cấu trúc mạng không? | Thuật toán đồ thị |
| Hàm có điểm gấp khúc | Đạo hàm có tồn tại tại nghiệm không? | Tối ưu không trơn hoặc mô hình hóa phụ |
| Tham số không chắc chắn | Mục tiêu là trung bình hay bảo đảm kịch bản? | Tối ưu ngẫu nhiên/bền vững |
| Chỉ cần tốc độ thay đổi | Có cần chọn quyết định tối ưu không? | Đạo hàm, gradient, độ nhạy |
| Cần chọn phương án dưới giới hạn | Miền khả thi và mục tiêu đã rõ chưa? | Mô hình tối ưu hóa |

## 20. Những lỗi thường gặp

**Dùng đạo hàm trước khi xác định miền biến.** Điểm tới hạn có thể nằm ngoài miền khả thi hoặc vi phạm ràng buộc. Hãy xác định miền trước khi kết luận.

**Cho rằng giải tích và tối ưu hóa là hai lựa chọn loại trừ nhau.** Giải tích thường cung cấp điều kiện và hướng tìm nghiệm cho tối ưu hóa liên tục.

**Tối ưu một hàm chưa phản ánh mục tiêu thực tế.** Một nghiệm toán học chỉ tốt theo hàm mục tiêu đã viết. Nếu bỏ qua độ tin cậy, công bằng hoặc chi phí vận hành, kết quả có thể không phù hợp.

**Bỏ sót ràng buộc.** Thiếu giới hạn năng lực, không âm, thời gian hoặc tính nguyên có thể tạo nghiệm không thể triển khai.

**Coi mọi biến là liên tục.** Số máy chủ, số nhân sự và lựa chọn bật/tắt thường là biến nguyên hoặc nhị phân.

**Dùng gradient cho hàm không khả vi mà không điều chỉnh.** Điểm gấp khúc như trị tuyệt đối có thể là nghiệm tối ưu dù đạo hàm không tồn tại.

**Chỉ giải phương trình đạo hàm bằng 0.** Cần kiểm tra biên, điểm không khả vi và các ràng buộc đang hoạt động.

**Nhầm điểm dừng với cực tiểu toàn cục.** Hàm không lồi có thể có nhiều điểm dừng và điểm yên ngựa.

**Dùng quy hoạch tuyến tính cho quan hệ phi tuyến mà không biến đổi hợp lệ.** Một mô hình tuyến tính hóa có thể là xấp xỉ; phải nêu sai số hoặc điều kiện áp dụng.

**Làm tròn nghiệm liên tục để có nghiệm nguyên.** Làm tròn có thể vi phạm ràng buộc và không bảo đảm tối ưu. Cần giải bài toán nguyên nếu tính nguyên là yêu cầu thực sự.

**Chọn thuật toán mà không xét cấu trúc.** Vét cạn có thể tăng theo hàm mũ; một thuật toán đồ thị hoặc quy hoạch động có thể khai thác cấu trúc hiệu quả hơn.

**Bỏ qua đơn vị và thang đo.** Các đại lượng khác đơn vị không thể cộng tùy ý; cần chuẩn hóa hoặc đặt trọng số có ý nghĩa.

**Tin vào nghiệm bộ giải mà không kiểm tra.** Phải xác minh ràng buộc, giá trị mục tiêu, dung sai và trạng thái tối ưu.

**Đánh đồng nghiệm tối ưu mô hình với quyết định tốt ngoài thực tế.** Mô hình phụ thuộc giả định và dữ liệu. Cần kiểm chứng, phân tích độ nhạy và cập nhật khi bối cảnh đổi.

## 21. Bài tập tự kiểm tra

**Bài 1 — Phân loại câu hỏi.** Một nhóm muốn biết thời gian xử lý thay đổi ra sao khi tăng số lõi CPU. Nên bắt đầu bằng công cụ nào? Giải thích.

**Bài 2 — Chọn công cụ theo biến.** Một hệ thống cần quyết định bật hay tắt từng máy chủ. Vì sao mô hình biến liên tục và đạo hàm có thể không phù hợp?

**Bài 3 — Tìm cực đại bằng giải tích.** Cho:

\[
f(x)=12x-x^2,\qquad 0\leq x\leq10.
\]

Tìm điểm cực đại và giá trị cực đại.

**Bài 4 — Kiểm tra biên.** Cho:

\[
g(x)=x^2-4x,\qquad 1\leq x\leq5.
\]

Tìm giá trị nhỏ nhất trên đoạn. Nêu các điểm cần kiểm tra.

**Bài 5 — Mô hình lợi nhuận.** Với:

\[
P(q)=60q-q^2-100,\qquad 0\leq q\leq50,
\]

tìm lượng sản phẩm tối ưu và lợi nhuận tối đa.

**Bài 6 — Ràng buộc công suất.** Nếu mô hình ở bài 5 có thêm \(q\leq20\), nghiệm tối ưu thay đổi thế nào?

**Bài 7 — Quy hoạch tuyến tính.** Giải bài toán:

\[
\max 3x+2y
\]

với:

\[
x+y\leq4,\quad x\leq2,\quad y\leq3,\quad x,y\geq0.
\]

Xác định các đỉnh cần xét và nghiệm tối ưu.

**Bài 8 — Biến nguyên.** Nếu \(x,y\) ở bài 7 phải là số nguyên, vì sao nghiệm liên tục chưa đủ để kết luận? Nêu cách xử lý phù hợp.

**Bài 9 — Bình phương tối thiểu.** Viết mô hình toán học để tìm tham số \(\theta\) sao cho \(X\theta\) gần vector quan sát \(y\) nhất theo chuẩn Euclid. Công cụ nào có thể dùng?

**Bài 10 — Tính lồi.** Vì sao tính lồi của hàm mục tiêu trên miền lồi giúp phân biệt nghiệm tối ưu toàn cục với nghiệm cục bộ?

**Bài 11 — Nhiều mục tiêu.** Một hệ thống cần giảm cả chi phí và độ trễ. Nêu một cách kết hợp hai mục tiêu và một hạn chế cần chú ý khi chọn trọng số.

**Bài 12 — Phân tích mô hình.** Một bộ giải trả về nghiệm có giá trị mục tiêu rất tốt nhưng vi phạm dung lượng máy chủ. Có thể chấp nhận nghiệm đó không? Cần kiểm tra điều gì?

**Đáp án gợi ý:**

1. Dùng đạo hàm hoặc độ nhạy nếu số lõi được mô hình hóa liên tục để hiểu tốc độ thay đổi; nếu số lõi là số nguyên, cần lưu ý miền rời rạc.
2. Biến bật/tắt chỉ nhận 0 hoặc 1. Giá trị trung gian không có ý nghĩa triển khai; dùng quy hoạch nguyên/nhị phân.
3. \(f'(x)=12-2x=0\) cho \(x=6\). Vì \(f''(x)=-2<0\), đây là cực đại; \(f(6)=36\).
4. \(g'(x)=2x-4=0\) cho \(x=2\). Kiểm tra \(x=1,2,5\): \(g(1)=-3\), \(g(2)=-4\), \(g(5)=5\). Giá trị nhỏ nhất là \(-4\) tại \(x=2\).
5. \(P'(q)=60-2q=0\), nên \(q=30\). Vì \(P''(q)=-2<0\), đây là cực đại; \(P(30)=60(30)-30^2-100=800\). Theo mô hình đã cho, giá trị lớn nhất trên đoạn là 800 tại \(q=30\).
6. Miền mới là \([0,20]\). Vì \(P'(q)=60-2q>0\) trên đoạn này, nghiệm tối ưu bị chặn tại \(q=20\), giá trị \(P(20)=60(20)-20^2-100=700\).
7. Các đỉnh khả thi là \((0,0),(2,0),(2,2),(1,3),(0,3)\). Giá trị mục tiêu tương ứng: 0, 6, 10, 9, 6. Nghiệm tối ưu \((2,2)\), giá trị 10.
8. Nghiệm liên tục có thể chứa số thập phân và làm tròn có thể phá ràng buộc. Dùng quy hoạch nguyên hoặc liệt kê các phương án nguyên nếu miền nhỏ.
9. \(\min_\theta\|X\theta-y\|_2^2\). Có thể dùng đạo hàm để lập phương trình chuẩn, QR hoặc SVD để giải ổn định.
10. Với hàm lồi trên miền lồi, mọi cực tiểu địa phương là cực tiểu toàn cục; điều kiện gradient bằng 0 đủ cho cực tiểu toàn cục khi hàm khả vi và điểm khả thi.
11. Ví dụ \(\min \alpha C(x)+\beta T(x)\), với trọng số không âm. Cần chuẩn hóa đơn vị và chọn trọng số theo mức ưu tiên thực tế; kết quả phụ thuộc lựa chọn trọng số.
12. Không. Nghiệm không khả thi không đáp ứng mô hình. Kiểm tra từng ràng buộc, dung sai số, đơn vị và dữ liệu đầu vào; sau đó xem lại mô hình hoặc trạng thái bộ giải.

## 22. Kết luận học tập

Giải tích và tối ưu hóa giải quyết hai lớp câu hỏi có liên quan. Giải tích mô tả tốc độ thay đổi, độ nhạy, tích lũy và cấu trúc cực trị của hàm. Tối ưu hóa chọn một phương án tốt nhất trong miền khả thi theo mục tiêu đã xác định.

Với mô hình liên tục, trơn và có cấu trúc phù hợp, đạo hàm, gradient, Hessian và nhân tử Lagrange thường là công cụ quan trọng để phân tích hoặc giải bài toán tối ưu. Với mô hình tuyến tính, rời rạc, nhiều giai đoạn hoặc trên mạng, quy hoạch tuyến tính, quy hoạch nguyên, quy hoạch động và thuật toán đồ thị có thể phù hợp hơn.

Chất lượng quyết định phụ thuộc vào chất lượng mô hình: biến phải đúng kiểu, mục tiêu phải đúng ý nghĩa, ràng buộc phải đầy đủ và đơn vị phải nhất quán. Sau khi giải, cần kiểm tra tính khả thi, điều kiện tối ưu, độ nhạy và mức phù hợp với dữ liệu thực tế.
