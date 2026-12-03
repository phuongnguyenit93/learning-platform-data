# Điểm giao chi phí và vai trò của hằng số ở quy mô thực tế

Ký hiệu tiệm cận mô tả cách chi phí của thuật toán tăng khi đầu vào đủ lớn. Tuy nhiên, khi triển khai một chương trình, ta thường phải chọn giữa các giải pháp có hệ số hằng số, chi phí khởi tạo và số hạng bậc thấp khác nhau. Vì vậy, thuật toán có bậc tăng trưởng tốt hơn chưa chắc chạy nhanh hơn trên mọi kích thước đầu vào.

**Điểm giao chi phí** (crossover point) là quy mô đầu vào tại đó hai mô hình chi phí bằng nhau. Trước điểm giao, một thuật toán có thể nhanh hơn nhờ hằng số nhỏ hoặc chi phí khởi tạo thấp. Sau điểm giao, thuật toán có tốc độ tăng tốt hơn có thể chiếm ưu thế.

Bài học giải thích cách lập mô hình chi phí có hằng số, tìm và diễn giải điểm giao, đánh giá tác động của số hạng bậc thấp, và dùng đo thực nghiệm để xác định ngưỡng phù hợp trong một môi trường cụ thể.

## 1. Vì sao bậc tiệm cận chưa quyết định tốc độ ở mọi quy mô?

Xét hai thuật toán giải cùng một bài toán. Mô hình thời gian đơn giản có thể là:

\[
T_A(n)=a f(n),\qquad T_B(n)=b g(n),
\]

trong đó \(a,b\) là các hệ số dương và \(f,g\) mô tả phần tăng theo kích thước đầu vào \(n\).

Ký hiệu \(O\), \(\Omega\) và \(\Theta\) tập trung vào tốc độ tăng khi \(n\) đủ lớn. Chúng không thể hiện đầy đủ:

- Hệ số nhân trước số hạng chính.
- Chi phí cố định khi khởi tạo chương trình hoặc cấu trúc dữ liệu.
- Các số hạng bậc thấp như \(bn\), \(c\log n\) hoặc một hằng số cộng.
- Chi phí cấp phát, sao chép, truy cập bộ nhớ và I/O.
- Khả năng tận dụng cache, vector hóa, song song hóa hoặc tối ưu của trình biên dịch.

Ví dụ, \(1000n\) và \(n^2\) có tốc độ tăng khác nhau. Thuật toán tuyến tính có hệ số 1000 vẫn có thể tốn nhiều thao tác hơn thuật toán bậc hai ở các giá trị \(n\) nhỏ. Khi \(n\) đủ lớn, thành phần \(n^2\) sẽ vượt qua \(1000n\).

Vì thế, cần tách hai câu hỏi:

1. Khi kích thước đầu vào tăng không giới hạn, thuật toán nào có tốc độ tăng tốt hơn?
2. Trong miền kích thước mà ứng dụng thực sự gặp, thuật toán nào có chi phí thấp hơn?

Câu hỏi thứ nhất thuộc về phân tích tiệm cận. Câu hỏi thứ hai cần mô hình chi phí chi tiết hơn và thường cần đo thực nghiệm.

## 2. Mô hình chi phí có hằng số và số hạng bậc thấp

Một mô hình thực tế hơn có thể viết:

\[
T_A(n)=a f(n)+b n+c,
\]

trong đó:

- \(a f(n)\) là thành phần tăng trưởng chính.
- \(bn\) là chi phí tuyến tính phụ, chẳng hạn duyệt hoặc sao chép dữ liệu.
- \(c\) là chi phí cố định, chẳng hạn khởi tạo bộ đệm hoặc cấu trúc dữ liệu.

Không phải mọi thuật toán đều có đúng dạng này. Mục đích là nhắc rằng thời gian chạy có thể gồm nhiều thành phần khác nhau.

Ví dụ, một thuật toán xây dựng chỉ mục rồi truy vấn có thể có:

\[
T(n,q)=T_{\text{build}}(n)+qT_{\text{query}}(n).
\]

Trong đó \(n\) là số bản ghi và \(q\) là số truy vấn. Nếu chỉ thực hiện một truy vấn, chi phí xây dựng chỉ mục có thể không được bù lại. Nếu thực hiện rất nhiều truy vấn, phần xây dựng có thể được phân bổ trên nhiều lần sử dụng và trở nên có lợi.

### 2.1. Hệ số hằng số đến từ đâu?

Trong phân tích lý thuyết, hệ số thường gộp chi phí của thao tác cơ bản. Trong chương trình thực tế, hệ số có thể phản ánh:

- Số lệnh máy cần cho một thao tác.
- Chi phí truy cập bộ nhớ và mức độ cache hit.
- Cách bố trí dữ liệu liên tục hay phân tán.
- Chi phí gọi hàm, cấp phát và quản lý đối tượng.
- Khả năng vector hóa và chạy song song.
- Đặc điểm trình biên dịch, thư viện và phần cứng.

Hai thuật toán cùng có \(O(n)\) không nhất thiết có cùng tốc độ. Một thuật toán có thể duyệt một mảng liên tục với ít thao tác; thuật toán kia có thể đi qua nhiều con trỏ, gọi hàm và truy cập bộ nhớ rải rác.

### 2.2. Chi phí cố định

Một số thuật toán phải trả chi phí trước khi xử lý phần tử đầu tiên:

- Tạo bảng băm hoặc chỉ mục.
- Cấp phát bộ đệm lớn.
- Khởi động worker hoặc luồng thực thi.
- Đọc metadata hoặc thiết lập kết nối.
- Biên dịch hoặc chuẩn bị dữ liệu trung gian.

Nếu mô hình chỉ giữ số hạng tăng theo \(n\), phần khởi tạo này biến mất. Điều đó có thể phù hợp khi phân tích giới hạn rất lớn, nhưng gây sai lệch khi ứng dụng xử lý nhiều đầu vào nhỏ.

### 2.3. Số hạng bậc thấp vẫn có thể quan trọng

Xét:

\[
T(n)=4n^2+30n+500.
\]

Khi \(n\) tăng rất lớn, số hạng \(4n^2\) chi phối và \(T(n)=\Theta(n^2)\). Nhưng ở quy mô nhỏ, \(30n+500\) vẫn đóng góp đáng kể.

Tương tự, hai thuật toán cùng có bậc \(\Theta(n\log n)\) có thể khác nhau đáng kể vì hệ số trước \(n\log n\), chi phí tuyến tính và chi phí khởi tạo khác nhau. Ký hiệu \(\Theta\) không cho biết thuật toán nào nhanh hơn trên một miền hữu hạn.

## 3. Điểm giao giữa hai mô hình chi phí

Với hai mô hình thời gian \(T_A(n)\) và \(T_B(n)\), điểm giao là nghiệm của phương trình:

\[
T_A(n)=T_B(n).
\]

Nếu có nghiệm \(n^\ast\), hai mô hình dự đoán chi phí bằng nhau tại \(n^\ast\). Ta so sánh hai hàm ở hai phía của nghiệm để xác định thuật toán nào có chi phí thấp hơn.

Điểm giao có thể:

- Không tồn tại trong miền đầu vào hợp lệ.
- Có một nghiệm.
- Có nhiều nghiệm.
- Là một giá trị thực, trong khi kích thước đầu vào chỉ nhận số nguyên.
- Chỉ có ý nghĩa trong một miền mà mô hình và các giả định còn đúng.

Vì vậy, không nên mặc định mọi cặp thuật toán đều có đúng một điểm giao.

### 3.1. Ví dụ: thuật toán tuyến tính có hệ số lớn và thuật toán bậc hai

Giả sử hai cách giải cùng một bài toán có mô hình:

\[
T_A(n)=1000n,\qquad T_B(n)=n^2.
\]

Cho hai chi phí bằng nhau:

\[
1000n=n^2.
\]

Với \(n>0\), chia hai vế cho \(n\):

\[
n^\ast=1000.
\]

Do đó:

- Khi \(1\leq n<1000\), \(n^2<1000n\), nên mô hình \(B\) dự đoán chi phí thấp hơn.
- Khi \(n=1000\), hai mô hình bằng nhau.
- Khi \(n>1000\), \(1000n<n^2\), nên mô hình \(A\) dự đoán chi phí thấp hơn.

<box gap={2}>
  <title size="md">Hai mô hình chi phí: \(1000n\) và \(n^2\)</title>
  <svg viewBox="0 0 340 205" width="100%" xmlns="http://www.w3.org/2000/svg">
    <line x1="34" y1="164" x2="320" y2="164" stroke="currentColor" strokeWidth="1.2"/>
    <line x1="34" y1="164" x2="34" y2="16" stroke="currentColor" strokeWidth="1.2"/>
    <path d="M40 160 L300 40" fill="none" stroke="#0D9488" strokeWidth="2.5"/>
    <path d="M40 160 Q100 158 170 100 T300 16" fill="none" stroke="#2563EB" strokeWidth="2.5"/>
    <line x1="170" y1="164" x2="170" y2="100" stroke="currentColor" strokeDasharray="4 4" strokeOpacity="0.65"/>
    <circle cx="170" cy="100" r="4" fill="#7C3AED"/>
    <text x="176" y="92" fontSize="10" fill="currentColor">n* = 1000</text>
    <text x="246" y="24" fontSize="10" fill="#2563EB">n²</text>
    <text x="246" y="52" fontSize="10" fill="#0D9488">1000n</text>
    <text x="26" y="178" fontSize="10" fill="currentColor">0</text>
    <text x="161" y="178" fontSize="10" fill="currentColor">1000</text>
    <text x="306" y="178" fontSize="10" fill="currentColor">n</text>
    <text x="8" y="18" fontSize="10" fill="currentColor">T</text>
    <text x="48" y="145" fontSize="9" fill="currentColor">B thấp hơn</text>
    <text x="215" y="145" fontSize="9" fill="currentColor">A thấp hơn</text>
  </svg>
  <caption>Minh họa định tính. Giao điểm được xác định từ hai công thức; hình vẽ không theo tỷ lệ trục số.</caption>
</box>

Thuật toán \(A\) có bậc tăng trưởng tốt hơn vì tuyến tính, nhưng mô hình cho thấy nó chỉ bắt đầu có lợi sau ngưỡng 1000. Ngưỡng này không phải hằng số phổ quát; nó phụ thuộc vào các hệ số đã giả định.

### 3.2. Ví dụ: hệ số trước \(n\log n\) và \(n\)

Giả sử:

\[
T_A(n)=20n\log_2 n,\qquad T_B(n)=200n.
\]

Cho hai mô hình bằng nhau:

\[
20n\log_2 n=200n.
\]

Với \(n>0\):

\[
\log_2 n=10
\quad\Rightarrow\quad
n^\ast=2^{10}=1024.
\]

Trong mô hình này, \(A\) có chi phí thấp hơn khi \(n<1024\), còn \(B\) thấp hơn khi \(n>1024\). Khi \(n\) tăng không giới hạn, \(n\) tăng chậm hơn \(n\log n\), nên \(B\) cuối cùng chiếm ưu thế.

Ví dụ này minh họa rằng hệ số có thể trì hoãn thời điểm một tốc độ tăng trưởng tốt hơn bắt đầu phát huy lợi thế.

### 3.3. Điểm giao khi có chi phí khởi tạo

Xét hai mô hình:

\[
T_A(n)=8000+4n,\qquad T_B(n)=50n.
\]

Giải phương trình:

\[
8000+4n=50n
\]

ta được:

\[
n^\ast=\frac{8000}{46}\approx173.91.
\]

Với kích thước nguyên, ngưỡng chuyển lợi thế nằm giữa 173 và 174. Trước ngưỡng, chi phí khởi tạo lớn của \(A\) làm \(B\) rẻ hơn. Sau ngưỡng, chi phí tăng thêm trên mỗi phần tử của \(A\) thấp hơn nên \(A\) có lợi.

Đây là mô hình thường gặp khi một giải pháp cần xây dựng cấu trúc dữ liệu ban đầu nhưng xử lý mỗi phần tử sau đó nhanh hơn.

## 4. Cách tìm và diễn giải điểm giao

Một quy trình cơ bản gồm:

1. Viết hàm chi phí của từng phương án theo cùng đơn vị và cùng tham số đầu vào.
2. Giữ lại các hệ số và chi phí cố định có ý nghĩa trong miền đang xét.
3. Giải phương trình \(T_A(n)=T_B(n)\).
4. Xác định nghiệm có thuộc miền đầu vào hợp lệ không.
5. Thử một giá trị ở mỗi phía để xác định phương án nào rẻ hơn.
6. Kiểm tra xem mô hình có dự đoán hợp lý trong miền đó không.

Nếu phương trình không có nghiệm giải tích đơn giản, có thể dùng phương pháp số hoặc đo thực nghiệm để tìm khoảng chuyển tiếp.

### 4.1. Nghiệm thực và kích thước nguyên

Kích thước đầu vào thường là số nguyên. Nếu nghiệm là \(n^\ast=173.91\), không có đầu vào đúng bằng điểm giao. Ta cần so sánh hai mô hình tại các giá trị nguyên gần nhất, chẳng hạn 173 và 174.

Với hàm chi phí rời rạc, có thể định nghĩa ngưỡng là số nguyên nhỏ nhất mà từ đó một phương án luôn có chi phí thấp hơn trong miền đang xét. Định nghĩa này cần được nêu rõ, đặc biệt khi hai hàm không đơn điệu hoặc có nhiều giao điểm.

### 4.2. Có thể có nhiều điểm giao

Xét hai hàm:

\[
T_A(n)=n^2+100,\qquad
T_B(n)=20n.
\]

Phương trình giao nhau là:

\[
n^2-20n+100=0
\quad\Rightarrow\quad
(n-10)^2=0.
\]

Hai hàm tiếp xúc tại \(n=10\) nhưng không đổi thứ tự chi phí ở hai phía. Đây là một nghiệm mà không tạo ra vùng chuyển lợi thế.

Với các hàm bậc cao hơn hoặc có nhiều thành phần, có thể xuất hiện nhiều nghiệm và nhiều khoảng mà mỗi phương án lần lượt rẻ hơn. Vì vậy, sau khi giải phương trình, cần phân tích dấu của:

\[
\Delta(n)=T_A(n)-T_B(n).
\]

- Nếu \(\Delta(n)<0\), phương án \(A\) có chi phí thấp hơn.
- Nếu \(\Delta(n)>0\), phương án \(B\) có chi phí thấp hơn.
- Nếu \(\Delta(n)=0\), hai mô hình bằng nhau.

### 4.3. Không có điểm giao trong miền sử dụng

Nếu một phương án có chi phí thấp hơn trên toàn bộ miền đầu vào hợp lệ, không cần tìm ngưỡng chuyển đổi trong miền đó. Một nghiệm nằm ngoài miền thực tế cũng không giúp quyết định triển khai.

Ví dụ, với hai mô hình ở mục 3.1, nếu đầu vào luôn có \(n\leq500\) thì \(T_B(n)=n^2\) thấp hơn \(T_A(n)=1000n\) trong toàn miền đó. Khi ấy, \(B\) có thể là lựa chọn hợp lý dù \(A\) có bậc tăng trưởng tốt hơn khi \(n\) tiến tới vô hạn.

## 5. Vai trò của hằng số trong miền kích thước thực tế

Hằng số không chỉ là con số toán học. Nó đại diện cho cách thuật toán thực hiện công việc trên một nền tảng cụ thể.

### 5.1. Cùng bậc tăng trưởng, khác hệ số

Nếu:

\[
T_A(n)=5n\log n+20n,\qquad
T_B(n)=30n\log n+2n,
\]

hai thuật toán đều có bậc \(\Theta(n\log n)\). Nhưng trong mô hình này, \(A\) có hệ số ở số hạng chính nhỏ hơn và cũng có số hạng tuyến tính không quá lớn. Không thể suy ra chỉ từ \(\Theta(n\log n)\) rằng hai phương án có tốc độ gần nhau.

Nếu các hệ số số hạng chính bằng nhau, số hạng bậc thấp vẫn có thể quyết định thứ tự ở miền đầu vào vừa phải. Cần so sánh toàn bộ biểu thức trong miền quan tâm.

### 5.2. Chi phí truy cập bộ nhớ

Một thuật toán có ít phép toán hơn vẫn có thể chạy chậm nếu truy cập bộ nhớ kém hiệu quả. Ví dụ:

- Mảng liên tục thường có tính cục bộ không gian tốt.
- Danh sách liên kết có thể cần truy cập nhiều địa chỉ phân tán.
- Cấu trúc dữ liệu lớn có thể vượt cache.
- Sao chép nhiều đối tượng có thể tốn băng thông bộ nhớ.

Các khác biệt này thường được phản ánh vào hệ số đo được, nhưng hệ số có thể thay đổi khi kích thước dữ liệu vượt ngưỡng cache hoặc bộ nhớ vật lý.

### 5.3. Chi phí I/O

Với dữ liệu lớn hơn RAM, thời gian đọc ghi có thể chi phối thời gian CPU. Một thuật toán có số phép tính ít hơn nhưng thực hiện nhiều lần đọc ghi ngẫu nhiên có thể chậm hơn thuật toán quét tuần tự.

Khi I/O là nút thắt, mô hình nên có thêm số lần chuyển khối hoặc lượng byte đọc ghi. Điểm giao khi đó có thể khác với điểm giao tính bằng số phép toán CPU.

### 5.4. Chi phí song song

Thuật toán song song có thể có chi phí khởi tạo worker, đồng bộ, truyền dữ liệu và gom kết quả. Với đầu vào nhỏ, phần chi phí này có thể lớn hơn lợi ích của việc chia công việc.

Một mô hình giản lược có thể là:

\[
T_p(n)=S+\frac{W(n)}{p}+H(n,p),
\]

trong đó:

- \(S\) là chi phí khởi tạo và điều phối.
- \(W(n)\) là tổng công việc.
- \(p\) là số bộ xử lý hoặc worker.
- \(H(n,p)\) là chi phí đồng bộ và trao đổi dữ liệu.

Tăng \(p\) không bảo đảm thời gian giảm tỷ lệ nghịch, vì \(H(n,p)\) và giới hạn tài nguyên có thể tăng. Điểm giao giữa bản tuần tự và bản song song phụ thuộc vào quy mô công việc, số worker và môi trường chạy.

## 6. Điểm giao khi có nhiều tham số

Không phải mọi đầu vào đều được mô tả bằng một số \(n\). Với ma trận, đồ thị hoặc tập truy vấn, chi phí có thể phụ thuộc vào nhiều tham số.

Ví dụ:

\[
T_A(r,c)=a\,rc+b\,r,
\qquad
T_B(r,c)=d(r+c).
\]

Điểm mà hai mô hình bằng nhau được xác định bởi:

\[
a\,rc+b\,r=d(r+c).
\]

Đây là một đường hoặc một tập điểm trong mặt phẳng \((r,c)\), không nhất thiết là một ngưỡng duy nhất. Một phương án có thể tốt hơn với ma trận cao và hẹp, còn phương án khác tốt hơn với ma trận gần vuông.

Với đồ thị, số đỉnh \(V\) và số cạnh \(E\) cũng có quan hệ. Đồ thị vô hướng đơn thỏa:

\[
0\leq E\leq\frac{V(V-1)}{2}.
\]

Một cận giao cần được phân tích trên miền hợp lệ này. Không nên coi \(V,E\) hoàn toàn độc lập nếu cấu trúc dữ liệu áp đặt ràng buộc.

### 6.1. So sánh theo chế độ dữ liệu

Có thể chia miền đầu vào thành các vùng:

- Dữ liệu thưa: \(E=O(V)\).
- Dữ liệu dày: \(E=\Theta(V^2)\).
- Số truy vấn nhỏ: chi phí tiền xử lý khó được bù.
- Số truy vấn lớn: tiền xử lý có thể được phân bổ trên nhiều truy vấn.

Cách chia này thường giúp giải thích vì sao một thuật toán không có ưu thế trên toàn bộ miền.

## 7. Từ điểm giao lý thuyết đến ngưỡng đo thực nghiệm

Mô hình toán học là công cụ dự đoán. Chương trình thực tế cần được đo trong môi trường triển khai để kiểm tra xem ngưỡng dự đoán có phù hợp hay không.

### 7.1. Thiết kế phép đo

Một phép đo hữu ích nên:

- Dùng cùng dữ liệu đầu vào và cùng yêu cầu đầu ra cho các phương án.
- Đo nhiều kích thước, bao gồm cả vùng trước và sau điểm giao dự đoán.
- Dùng nhiều dạng dữ liệu đại diện, không chỉ một bộ dữ liệu thuận lợi.
- Chạy đủ lần để giảm ảnh hưởng của nhiễu hệ thống.
- Tách thời gian khởi tạo, tiền xử lý và xử lý chính nếu ứng dụng có thể tái sử dụng cấu trúc.
- Ghi nhận phần cứng, hệ điều hành, trình biên dịch, cờ tối ưu và phiên bản thư viện.

Có thể dùng trung vị của nhiều lần chạy để giảm ảnh hưởng của các lần đo bất thường. Với hệ thống có độ biến thiên cao, nên ghi cả phân vị hoặc khoảng dao động thay vì chỉ một con số.

### 7.2. Đo đúng phần chi phí cần quyết định

Nếu chương trình trong thực tế phải đọc tệp, giải mã, xử lý và ghi kết quả, phép đo tổng thể nên phản ánh các giai đoạn đó. Nếu mục tiêu là so sánh riêng hai cấu trúc dữ liệu trong bộ nhớ, có thể đo riêng phần thao tác chính, nhưng phải ghi rõ phạm vi đo.

Cũng cần quyết định chi phí khởi tạo được tính vào mỗi lần chạy hay được phân bổ qua nhiều lần sử dụng. Hai cách đo trả lời hai câu hỏi khác nhau:

- Chạy một lần: tính cả khởi tạo và tiền xử lý.
- Tái sử dụng nhiều lần: phân bổ chi phí xây dựng trên tổng số lượt sử dụng.

### 7.3. Ước lượng ngưỡng chuyển đổi từ dữ liệu đo

Giả sử đã đo thời gian \(t_A(n)\) và \(t_B(n)\) ở một số kích thước. Có thể:

1. Vẽ hoặc lập bảng thời gian theo \(n\).
2. Tìm các khoảng mà thứ tự hai phương án đổi chiều.
3. Đo thêm tại các kích thước nằm giữa khoảng đó.
4. Lặp lại trên nhiều dạng dữ liệu.
5. Chọn ngưỡng có biên an toàn phù hợp với biến động đo.

Ngưỡng đo có thể khác điểm giao lý thuyết vì hệ số mô hình ban đầu chỉ là ước lượng, và chi phí cache, I/O, cấp phát hoặc lập lịch có thể thay đổi theo kích thước.

### 7.4. Không khớp một hàm chỉ vì có vài điểm đo

Một số ít điểm đo có thể phù hợp với nhiều mô hình khác nhau. Không nên suy ra một công thức chính xác từ hai hoặc ba lần chạy. Hãy dùng mô hình để giải thích xu hướng, kiểm tra trên nhiều kích thước và giữ lại các giả định có thể kiểm chứng.

## 8. Điểm giao về thời gian chưa chắc là điểm giao về bộ nhớ

Hai thuật toán có thể có thứ tự nhanh chậm khác với thứ tự tiết kiệm bộ nhớ.

Ví dụ:

- Thuật toán \(A\) chạy nhanh hơn nhưng cần lưu bản sao toàn bộ dữ liệu.
- Thuật toán \(B\) chạy chậm hơn nhưng xử lý theo luồng và chỉ giữ một bộ đệm nhỏ.
- Thuật toán \(C\) dùng chỉ mục lớn để tăng tốc truy vấn lặp lại.

Do đó, cần mô hình hóa riêng:

\[
T_A(n),\quad S_A(n)
\]

cho thời gian và bộ nhớ. Nếu ứng dụng có giới hạn RAM, một phương án nhanh hơn nhưng vượt giới hạn bộ nhớ không phải là phương án khả thi.

Trong một số tình huống, quyết định không phải là chọn đường thời gian thấp nhất mà là chọn phương án thỏa giới hạn tài nguyên trước, sau đó tối ưu tài nguyên còn lại.

## 9. Những lỗi thường gặp

- **Cho rằng thuật toán có bậc tốt hơn luôn nhanh hơn.** Hệ số và chi phí cố định có thể làm thứ tự đảo ngược ở đầu vào nhỏ.
- **Bỏ qua chi phí khởi tạo.** Tiền xử lý có thể chi phối khi cấu trúc chỉ được dùng một vài lần.
- **Tính điểm giao nhưng không kiểm tra dấu hai phía.** Một nghiệm không tự cho biết phương án nào rẻ hơn ở mỗi miền.
- **Giả định chỉ có một điểm giao.** Hai hàm có thể không giao, tiếp xúc hoặc giao nhiều lần.
- **Dùng điểm giao thực như ngưỡng nguyên.** Cần kiểm tra các giá trị nguyên lân cận.
- **Coi hệ số đo được là bất biến.** Cache, bộ nhớ, I/O và số worker có thể làm hệ số thay đổi theo kích thước.
- **So sánh hai chương trình không cùng điều kiện.** Dữ liệu, đầu ra, môi trường hoặc phạm vi đo khác nhau làm kết quả mất ý nghĩa.
- **Chỉ đo một kích thước.** Một điểm đo không thể xác định vùng chuyển lợi thế.
- **Chỉ xét thời gian.** Bộ nhớ, I/O và giới hạn tài nguyên có thể quyết định phương án khả thi.
- **Ngoại suy quá xa từ benchmark.** Kết quả đo chỉ hỗ trợ kết luận trong môi trường và miền dữ liệu đã kiểm tra.

## 10. Quy trình lựa chọn theo quy mô đầu vào

Khi so sánh hai thuật toán, hãy thực hiện:

1. Xác nhận cả hai giải cùng bài toán và đáp ứng cùng yêu cầu đúng đắn.
2. Viết hàm chi phí theo kích thước đầu vào, gồm số hạng chính, hệ số và chi phí cố định cần thiết.
3. Xác định miền kích thước thực tế và các ràng buộc của dữ liệu.
4. Giải phương trình điểm giao nếu có thể.
5. Kiểm tra thứ tự chi phí ở mỗi phía của các nghiệm.
6. Phân tích riêng thời gian, bộ nhớ, I/O và chi phí song song.
7. Đo thực nghiệm trên nhiều kích thước và dạng dữ liệu.
8. Ước lượng vùng chuyển tiếp từ kết quả đo, có xét đến độ biến thiên.
9. Chọn phương án theo miền sử dụng và giới hạn tài nguyên.
10. Ghi lại giả định, môi trường đo và ngưỡng để có thể đánh giá lại khi hệ thống thay đổi.

## 11. Câu hỏi tự kiểm tra

1. Vì sao thuật toán có bậc tăng trưởng thấp hơn vẫn có thể chậm hơn ở kích thước đầu vào nhỏ?
2. Với \(T_A(n)=1000n\) và \(T_B(n)=n^2\), điểm giao nằm ở đâu và phương án nào có chi phí thấp hơn ở mỗi phía?
3. Một chi phí khởi tạo cố định ảnh hưởng thế nào đến ngưỡng chuyển đổi giữa hai phương án?
4. Vì sao cần kiểm tra dấu của \(T_A(n)-T_B(n)\) sau khi giải phương trình giao nhau?
5. Hai hàm có thể có một điểm tiếp xúc mà không đổi thứ tự chi phí hay không?
6. Vì sao điểm giao trong mô hình có thể khác ngưỡng đo trên máy thật?
7. Khi đầu vào có hai tham số \(r,c\), điểm giao có thể là một đường trong mặt phẳng thay vì một giá trị đơn lẻ như thế nào?
8. Vì sao cần phân tích riêng bộ nhớ khi một thuật toán chạy nhanh hơn?
9. Chi phí tiền xử lý nên được tính thế nào khi cấu trúc dữ liệu được tái sử dụng cho nhiều truy vấn?

Điểm giao chi phí giúp giải thích khi nào lợi thế của một thuật toán bắt đầu bù được hệ số hoặc chi phí khởi tạo của nó. Kết hợp mô hình nhiều thành phần với phép đo có kiểm soát sẽ cho quyết định phù hợp hơn với quy mô dữ liệu, môi trường chạy và giới hạn tài nguyên thực tế.

