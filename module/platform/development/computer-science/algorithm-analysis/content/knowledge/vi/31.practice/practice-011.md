# So sánh hai thuật toán theo nhiều tham số và điểm giao thực tế

Khi chọn giữa hai thuật toán, chỉ nhìn vào ký pháp \(O(\cdot)\) thường chưa đủ. Một thuật toán có độ phức tạp tiệm cận tốt hơn vẫn có thể chạy chậm hơn ở quy mô dữ liệu đang dùng vì chi phí khởi tạo, hằng số ẩn, cách bố trí bộ nhớ hoặc đặc điểm của phần cứng. Ngược lại, thuật toán có chi phí tiền xử lý lớn có thể trở thành lựa chọn tốt khi cùng một cấu trúc dữ liệu phục vụ đủ nhiều truy vấn.

Muốn so sánh có căn cứ, ta cần mô tả khối lượng công việc bằng nhiều tham số, xây dựng mô hình chi phí cho từng thuật toán, xác định vùng mà mỗi thuật toán có lợi thế, rồi kiểm tra điểm giao bằng thực nghiệm. Điểm giao không phải một hằng số phổ quát: nó phụ thuộc dữ liệu, tần suất thao tác, cách cài đặt và môi trường chạy.

Sau bài học, người học có thể:

- Xác định các tham số đầu vào và tham số môi trường ảnh hưởng đến hai thuật toán.
- So sánh chi phí tiền xử lý, chi phí mỗi thao tác, cập nhật, bộ nhớ và I/O.
- Thiết lập phương trình điểm giao và giải thích khi nào điểm giao tồn tại.
- Dùng số đo thực nghiệm để hiệu chỉnh mô hình và đưa ra quyết định theo workload.
- Nhận biết giới hạn của một kết luận chỉ dựa trên Big-O hoặc một lần benchmark.

## 1. Vì sao cần nhiều tham số?

Một bài toán thực tế hiếm khi chỉ có một đại lượng quyết định chi phí. Với một dịch vụ tra cứu, số phần tử \(n\) chưa mô tả đủ workload: số truy vấn \(q\), tỷ lệ khóa không tồn tại, số lần cập nhật \(u\), độ dài khóa và kích thước bộ nhớ đều có thể làm thay đổi lựa chọn. Với đồ thị, số đỉnh \(V\) và số cạnh \(E\) cùng quyết định chi phí. Với xử lý chuỗi, số chuỗi \(n\), tổng độ dài ký tự \(L\) và bảng chữ cái \(\sigma\) có thể quan trọng.

Có thể biểu diễn một workload bằng vector tham số:

\[
\mathbf{x}=(n,q,u,L,V,E,\ldots)
\]

Không phải bài toán nào cũng dùng tất cả thành phần. Ta chọn đúng những đại lượng có ảnh hưởng đến số phép toán hoặc tài nguyên cần dùng.

Ngoài dữ liệu đầu vào, kết quả còn phụ thuộc môi trường thực thi. Gọi vector tham số môi trường là:

\[
\boldsymbol{\theta}=(C,B,\lambda,\beta,w,p,\ldots)
\]

Trong đó, tùy hệ thống:

- \(C\): dung lượng cache hoặc bộ nhớ khả dụng.
- \(B\): kích thước khối I/O.
- \(\lambda\): độ trễ của một thao tác truy cập hoặc I/O.
- \(\beta\): băng thông truyền dữ liệu.
- \(w\): độ rộng từ máy hoặc kích thước đơn vị xử lý.
- \(p\): số lõi hoặc mức song song có thể khai thác.

Mô hình thời gian của thuật toán \(A\) vì thế nên được hiểu là:

\[
T_A=T_A(\mathbf{x};\boldsymbol{\theta},I)
\]

với \(I\) mô tả cách cài đặt và cấu hình chạy. Hai thuật toán chỉ có thể được so sánh công bằng khi chúng giải cùng bài toán, nhận cùng workload và chạy trong điều kiện tương đương.

### Các nhóm tham số thường gặp

| Nhóm | Ví dụ | Ảnh hưởng đến quyết định |
|---|---|---|
| Quy mô dữ liệu | \(n,V,E,L\) | Số phép toán cơ bản, kích thước cấu trúc |
| Cường độ sử dụng | \(q,u\), số batch | Chi phí thiết lập được phân bổ cho bao nhiêu thao tác |
| Phân bố dữ liệu | tỷ lệ tìm thấy, độ lệch, thứ tự, mật độ đồ thị | Số bước thực tế và nhánh được thực hiện |
| Kích thước phần tử | byte mỗi khóa, bản ghi hoặc cạnh | Bộ nhớ, cache, băng thông và I/O |
| Tài nguyên máy | cache, RAM, số lõi, băng thông | Hằng số thực tế và giới hạn khả thi |
| Ràng buộc chất lượng | độ trễ tối đa, sai số, tính ổn định | Thuật toán nào đủ điều kiện được chọn |

Một tham số có thể là biến đầu vào của bài toán hoặc biến mô tả môi trường. Không nên gộp chúng tùy tiện. Ví dụ, \(n\) tăng vì người dùng có nhiều bản ghi là thay đổi workload; cache nhỏ hơn là thay đổi môi trường. Tách riêng hai nhóm giúp ta biết kết luận có thể chuyển sang hệ thống khác hay không.

## 2. Xây dựng mô hình chi phí có thể so sánh

Trước khi viết công thức, hãy xác định chính xác đơn vị công việc. Một truy vấn là một lần tìm khóa hay một batch gồm nhiều khóa? Cập nhật có làm thay đổi dữ liệu gốc không? Có được phép tạo bản sao đã sắp xếp không? Kết quả cần trả về một vị trí, một bản ghi hay toàn bộ các bản ghi trùng?

Nếu hai thuật toán có tiền điều kiện khác nhau, phải tính chi phí để đưa dữ liệu về trạng thái mà thuật toán yêu cầu. Chẳng hạn, tìm kiếm nhị phân cần dữ liệu có thứ tự. Nếu dữ liệu ban đầu chưa được sắp xếp, thời gian sắp xếp thuộc về phương án dùng tìm kiếm nhị phân.

Một mô hình hữu ích cho workload có thao tác thiết lập, truy vấn và cập nhật là:

\[
T_A(n,q,u)=P_A(n)+q\,Q_A(n)+u\,U_A(n)
\]

Trong đó:

- \(P_A(n)\): chi phí chuẩn bị ban đầu, như sắp xếp, xây chỉ mục hoặc nạp dữ liệu.
- \(Q_A(n)\): chi phí trung bình của một truy vấn.
- \(U_A(n)\): chi phí trung bình của một cập nhật để cấu trúc tiếp tục hợp lệ.
- \(q\): số truy vấn trong khoảng thời gian đang xét.
- \(u\): số cập nhật trong cùng khoảng thời gian.

Đây là mô hình đơn giản hóa. Nếu truy vấn có nhiều loại, ta tách chúng:

\[
T_A=P_A+\sum_{i=1}^{k}q_iQ_{A,i}+\sum_{j=1}^{r}u_jU_{A,j}
\]

Cách viết này tránh dùng một giá trị trung bình che khuất workload có nhiều nhóm thao tác khác nhau.

Thời gian không phải tài nguyên duy nhất. Ta nên lập thêm vector chi phí:

\[
\mathbf{R}_A=(T_A,S_A,I_A,A_A,\ldots)
\]

với \(S_A\) là bộ nhớ cực đại, \(I_A\) là lượng dữ liệu đọc/ghi hoặc số lần I/O, \(A_A\) là lượng cấp phát. Có thể bổ sung năng lượng, độ trễ p95, thông lượng hoặc mức sử dụng CPU nếu chúng liên quan đến mục tiêu.

Không cộng trực tiếp các đại lượng khác đơn vị như mili giây và byte nếu chưa có cách quy đổi có ý nghĩa. Thông thường, ta áp dụng ràng buộc trước, ví dụ \(S_A\leq S_{\max}\) và \(T_A\leq T_{\max}\), rồi tối ưu mục tiêu chính trong tập phương án còn khả thi.

### Tách chi phí theo giai đoạn

Một mô hình chỉ ghi \(T_A(n)\) có thể bỏ sót chi phí thiết lập. Hãy hỏi:

1. Dữ liệu có phải chuyển đổi hoặc sao chép trước khi chạy không?
2. Cấu trúc phụ có cần xây một lần hay xây lại sau mỗi cập nhật?
3. Chi phí được trả theo từng truy vấn hay được chia sẻ giữa nhiều truy vấn?
4. Bộ nhớ phụ có tồn tại trong toàn bộ vòng đời dữ liệu không?
5. Kết quả có cần sắp xếp hoặc chuyển đổi thêm trước khi trả về không?

Ví dụ, xây hash table thường tốn thời gian và bộ nhớ ban đầu, nhưng tra cứu trung bình có thể nhanh. Nếu chỉ có một truy vấn, chi phí xây bảng có thể không được bù lại. Nếu có hàng triệu truy vấn trên dữ liệu ổn định, chi phí thiết lập được phân bổ trên rất nhiều thao tác.

### Giữ rõ loại cận

Khi xây mô hình, cần ghi rõ đang dùng trường hợp tốt nhất, trung bình, xấu nhất hay kỳ vọng theo phân bố xác suất nào. Một thuật toán có thời gian kỳ vọng \(O(1)\) cho thao tác tra cứu không có nghĩa mọi truy vấn đều mất một lượng thời gian cố định. Tương tự, số đo trung bình trên dữ liệu ngẫu nhiên không thay thế được bảo đảm trường hợp xấu nhất.

Nếu thời gian phụ thuộc phân bố dữ liệu, có thể viết:

\[
\mathbb{E}[T_A\mid D]
\]

trong đó \(D\) là giả định về phân bố. Khi phân bố thay đổi, giá trị kỳ vọng và điểm giao cũng có thể thay đổi.

## 3. Điểm giao được xác định như thế nào?

Điểm giao là giá trị tham số tại đó hai phương án có cùng chi phí theo một tiêu chí đã chọn. Với thời gian chạy, ta giải:

\[
T_A(\mathbf{x};\boldsymbol{\theta})=
T_B(\mathbf{x};\boldsymbol{\theta})
\]

Nếu chỉ thay đổi số truy vấn \(q\), còn quy mô dữ liệu \(n\) và môi trường được giữ cố định, mô hình có dạng:

\[
T_A=P_A+q\,c_A
\]
\[
T_B=P_B+q\,c_B
\]

Trong đó \(P\) là chi phí chuẩn bị và \(c\) là chi phí mỗi truy vấn. Cho hai vế bằng nhau:

\[
P_A+q^*c_A=P_B+q^*c_B
\]

Suy ra:

\[
q^*=\frac{P_B-P_A}{c_A-c_B}
\]

Công thức này chỉ có ý nghĩa khi mẫu số khác 0 và nghiệm nằm trong miền workload hợp lệ. Nếu \(c_A\leq c_B\) trong khi \(P_A\geq P_B\), phương án \(A\) không có lợi thế theo mô hình này. Nếu nghiệm âm, điểm giao nằm ngoài miền \(q\geq0\). Nếu mẫu số bằng 0, hai phương án có cùng độ dốc theo \(q\); phương án có chi phí thiết lập nhỏ hơn sẽ luôn tốt hơn trong mô hình tuyến tính.

Khi có thêm cập nhật:

\[
T_A=P_A+q c_A+u r_A
\]
\[
T_B=P_B+q c_B+u r_B
\]

Nếu giữ \(n\) và \(u\) cố định, điểm giao theo số truy vấn là:

\[
q^*=
\frac{P_B-P_A+u(r_B-r_A)}
{c_A-c_B}
\]

Công thức cho thấy cập nhật có thể đẩy điểm giao lên cao. Một chỉ mục giúp truy vấn nhanh nhưng tốn công duy trì sau mỗi lần cập nhật sẽ cần nhiều truy vấn hơn để bù lại.

Với hai tham số thay đổi đồng thời, điểm giao thường là một đường hoặc một mặt trong không gian tham số, không phải một con số duy nhất. Ta có thể cố định một số tham số để khảo sát từng lát cắt, hoặc biểu diễn ngưỡng theo một biến:

\[
q^*=q^*(n,u,\boldsymbol{\theta})
\]

Nếu phương trình phức tạp, không cần cố tìm nghiệm đóng. Ta có thể tính thời gian dự đoán ở từng giá trị, dùng tìm kiếm nhị phân khi hàm đơn điệu, hoặc quét một lưới tham số và kiểm tra bằng benchmark.

## 4. Ví dụ: quét tuần tự hay sắp xếp rồi tìm kiếm nhị phân?

Giả sử có một mảng gồm \(n\) khóa chưa được sắp xếp và hệ thống sẽ thực hiện \(q\) truy vấn. Ta so sánh hai phương án.

**Phương án A — quét tuần tự cho từng truy vấn.**

Mỗi truy vấn duyệt mảng cho đến khi tìm thấy khóa hoặc đi hết mảng. Với workload có tỷ lệ khóa không tồn tại đáng kể, số phần tử phải kiểm tra có thể gần \(n\). Mô hình đơn giản:

\[
T_A(n,q)=q(a n+c)
\]

**Phương án B — sắp xếp một lần rồi tìm kiếm nhị phân.**

Ta tạo thứ tự cho dữ liệu, sau đó mỗi truy vấn tìm trong \(O(\log n)\) bước:

\[
T_B(n,q)=b n\log_2 n+d n+q(e\log_2 n+f)
\]

Số hạng \(bn\log_2n+dn\) mô tả chuẩn bị; số hạng còn lại mô tả truy vấn. Nếu sắp xếp tại chỗ, dữ liệu gốc sẽ thay đổi. Nếu cần giữ nguyên thứ tự ban đầu, có thể phải tạo bản sao hoặc một mảng chỉ số, làm tăng bộ nhớ và chi phí thiết lập.

Giữ \(n\) cố định, đặt \(P_B=bn\log_2n+dn\), \(c_A=an+c\) và \(c_B=e\log_2n+f\). Nếu \(c_A>c_B\), điểm giao là:

\[
q^*(n)=\frac{P_B(n)}{c_A(n)-c_B(n)}
\]

- Khi \(q<q^*\), quét tuần tự thường có tổng thời gian thấp hơn vì chưa đủ truy vấn để bù chi phí sắp xếp.
- Khi \(q>q^*\), chi phí chuẩn bị được phân bổ trên nhiều truy vấn; phương án đã sắp xếp thường có lợi.
- Khi \(q\) gần \(q^*\), khác biệt nhỏ có thể bị lấn át bởi nhiễu đo, cache, tải hệ thống hoặc thay đổi dữ liệu.

### Tính điểm giao bằng số đo giả định

Giả sử benchmark trên đúng máy triển khai, đúng kiểu dữ liệu và workload mục tiêu cho kết quả:

- Quét tuần tự: \(60\ \mu s\) mỗi truy vấn.
- Sắp xếp bản sao một lần: \(7\,000\ \mu s\).
- Tìm kiếm nhị phân: \(0.8\ \mu s\) mỗi truy vấn.

Các con số này chỉ là dữ liệu minh họa cho phép tính, không phải hằng số chung cho mọi máy. Khi đó:

\[
T_A(q)=60q\ \mu s
\]
\[
T_B(q)=7\,000+0.8q\ \mu s
\]

Điểm giao:

\[
60q=7\,000+0.8q
\]

\[
q^*=\frac{7\,000}{59.2}\approx118.24
\]

Vì số truy vấn là số nguyên, vùng chuyển tiếp nằm quanh 118–119 truy vấn.

| Số truy vấn | Quét tuần tự | Sắp xếp + tìm nhị phân | Phương án nhanh hơn |
|---:|---:|---:|---|
| 50 | \(3\,000\ \mu s\) | \(7\,040\ \mu s\) | Quét tuần tự |
| 100 | \(6\,000\ \mu s\) | \(7\,080\ \mu s\) | Quét tuần tự |
| 150 | \(9\,000\ \mu s\) | \(7\,120\ \mu s\) | Sắp xếp + tìm nhị phân |
| 200 | \(12\,000\ \mu s\) | \(7\,160\ \mu s\) | Sắp xếp + tìm nhị phân |

Bảng cho thấy không có một phương án tốt nhất cho mọi \(q\). Với 50 truy vấn, chi phí sắp xếp chưa được bù. Với 200 truy vấn, phương án B tiết kiệm thời gian tổng thể.

Tuy nhiên, kết luận này còn phụ thuộc vào các giả định:

- Nếu dữ liệu đã được sắp xếp từ trước, chi phí chuẩn bị gần như biến mất và điểm giao thay đổi mạnh.
- Nếu khóa thường được tìm thấy sớm trong mảng, thời gian quét trung bình có thể thấp hơn số đo dùng trong ví dụ.
- Nếu dữ liệu thay đổi liên tục, phương án B phải trả chi phí cập nhật hoặc sắp xếp lại.
- Nếu mảng lớn hơn cache, quét tuần tự có thể tận dụng truy cập tuần tự và băng thông tốt; tìm kiếm nhị phân có các lần truy cập rời rạc.
- Nếu cần giữ thứ tự ban đầu, bản sao hoặc mảng chỉ số làm tăng bộ nhớ. Với 100.000 khóa 64-bit, riêng một bản sao khóa cần khoảng 0,8 MB, chưa tính metadata và bộ đệm.

### Khi có cập nhật, điểm giao dịch chuyển

Giả sử mỗi cập nhật trên phương án A chỉ sửa một phần tử với chi phí \(r_A\), còn phương án B phải chèn vào mảng đã sắp xếp và dịch chuyển phần tử với chi phí \(r_B\). Khi \(r_B>r_A\), công thức:

\[
q^*(n,u)=
\frac{P_B(n)+u(r_B-r_A)}
{c_A(n)-c_B(n)}
\]

cho thấy càng nhiều cập nhật thì càng cần nhiều truy vấn để bù chi phí duy trì thứ tự. Nếu hệ thống có nhiều cập nhật xen kẽ truy vấn, cần đo đúng chu kỳ vận hành thay vì benchmark riêng giai đoạn truy vấn.

## 5. Ví dụ với hai tham số đầu vào: Dijkstra trên đồ thị

Xét bài toán tìm đường đi ngắn nhất từ một đỉnh nguồn trong đồ thị có trọng số không âm. Hai cách cài đặt phổ biến của Dijkstra là:

- Dùng ma trận kề và tìm đỉnh chưa xử lý có khoảng cách nhỏ nhất bằng cách quét.
- Dùng danh sách kề và hàng đợi ưu tiên dạng binary heap.

Hai đại lượng đầu vào quan trọng là số đỉnh \(V\) và số cạnh \(E\). Nếu chỉ nói “đồ thị có kích thước \(n\)” thì ta đã bỏ mất mật độ, một yếu tố quyết định số cạnh phải duyệt.

Với ma trận kề, mỗi vòng chọn đỉnh tiếp theo bằng một lần quét tối đa \(V\) đỉnh; có \(V\) vòng. Chi phí thời gian là:

\[
T_M(V,E)=O(V^2)
\]

Mô hình bộ nhớ của ma trận thường là \(O(V^2)\), kể cả khi đồ thị thưa.

Với danh sách kề và binary heap, việc duyệt các cạnh cùng các thao tác hàng đợi cho cận quen thuộc:

\[
T_H(V,E)=O((V+E)\log V)
\]

Bộ nhớ thường là \(O(V+E)\), gồm danh sách kề, khoảng cách và cấu trúc heap.

### So sánh theo mật độ

Có thể mô tả mật độ đồ thị bằng:

\[
\rho=\frac{2E}{V(V-1)}
\]

với đồ thị vô hướng đơn không có khuyên. Khi \(\rho\) nhỏ, danh sách kề tránh phải quét phần lớn ô không có cạnh. Khi \(\rho\) gần 1, đồ thị dày và chi phí duyệt cạnh tăng mạnh; ma trận kề có thể trở nên cạnh tranh nhờ truy cập mảng liên tục và thao tác đơn giản.

Để hình dung điểm giao thực tế, dùng mô hình có hằng số:

\[
T_M(V,E)\approx aV^2+bV
\]
\[
T_H(V,E)\approx c(V+E)\log_2V+dV
\]

Giữ \(V\) cố định và bỏ qua các số hạng phụ để có ước lượng ban đầu:

\[
aV^2\approx c(V+E^*)\log_2V
\]

\[
E^*\approx\frac{aV^2}{c\log_2V}-V
\]

Đây là ngưỡng ước lượng từ mô hình, không phải định luật. Các hằng số \(a,c\) phải được đo trên cách cài đặt và phần cứng mục tiêu. Nếu \(E^*\) nằm ngoài miền số cạnh hợp lệ, mô hình không dự báo một điểm giao khả thi trong miền đó. Nếu hai phương án có giới hạn bộ nhớ khác nhau, phải loại phương án vi phạm giới hạn trước khi so sánh thời gian.

Ví dụ, ma trận \(V\times V\) lưu số nguyên 4 byte cần xấp xỉ \(4V^2\) byte, chưa tính cấu trúc phụ. Khi \(V=100\,000\), riêng ma trận đã cần khoảng 40 GB. Dù thời gian dự đoán có hấp dẫn, phương án đó có thể không phù hợp với máy chỉ có vài GB RAM. Danh sách kề thường tiết kiệm hơn nhiều trên đồ thị thưa.

Ví dụ này cho thấy điểm giao phụ thuộc đồng thời vào \(V\), \(E\), mật độ, hằng số cài đặt và giới hạn bộ nhớ. Một kết luận chỉ ghi “ma trận \(O(V^2)\), heap \(O(E\log V)\)” chưa đủ để chọn cấu trúc cho một workload cụ thể.

## 6. So sánh nhiều loại tài nguyên

Hai thuật toán có thể tạo ra một đánh đổi thay vì một người thắng tuyệt đối. Ví dụ:

- A chạy nhanh hơn nhưng cần bảng phụ lớn.
- B chậm hơn một chút nhưng dùng ít RAM và có thể xử lý dữ liệu lớn hơn.
- C có thông lượng cao khi chạy batch nhưng độ trễ của một yêu cầu đơn lẻ lớn.
- D giảm số phép toán CPU nhưng tạo nhiều truy cập ngẫu nhiên đến bộ nhớ hoặc đĩa.

Ta có thể lập bảng cho từng phương án:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Thời gian | Tổng thời gian, độ trễ trung vị hay p95? |
| Bộ nhớ | Bộ nhớ cực đại có vượt giới hạn không? |
| I/O | Có bao nhiêu lần đọc/ghi và bao nhiêu byte truyền? |
| Cấp phát | Có cấp phát lặp lại trong vòng lặp nóng không? |
| Cập nhật | Cấu trúc phụ cần duy trì với chi phí nào? |
| Tính ổn định | Kết quả có phụ thuộc mạnh vào dữ liệu đầu vào không? |
| Song song | Có thể tăng thông lượng bằng nhiều lõi không? |

Một phương án được gọi là trội hơn nếu nó không tệ hơn ở mọi tiêu chí đang xét và tốt hơn ở ít nhất một tiêu chí. Nếu A nhanh hơn nhưng dùng nhiều bộ nhớ hơn B, cả hai có thể nằm trên biên Pareto. Khi đó, quyết định phải dựa trên giới hạn và mục tiêu của hệ thống.

Không nên gán trọng số tùy ý cho mọi tiêu chí. Nếu mục tiêu là độ trễ, hãy đặt giới hạn bộ nhớ trước rồi tối ưu độ trễ. Nếu mục tiêu là xử lý dữ liệu lớn trong máy giới hạn RAM, khả năng vừa bộ nhớ có thể quan trọng hơn vài phần trăm thời gian.

## 7. Kết hợp phân tích tiệm cận với hằng số thực tế

Phân tích tiệm cận trả lời câu hỏi chi phí tăng như thế nào khi quy mô tăng. Benchmark cho biết một cài đặt cụ thể chạy ra sao trên một môi trường cụ thể. Hai cách nhìn bổ sung cho nhau.

Giả sử:

\[
T_A(n)=a n^2+b n+c
\]
\[
T_B(n)=d n\log_2n+e n+f
\]

Với \(n\) đủ lớn, số hạng bậc cao có thể chi phối. Nhưng ở quy mô nhỏ, các hằng số \(a,b,c,d,e,f\) có thể quyết định thứ tự. Nếu A có chi phí khởi tạo thấp và vòng lặp đơn giản, A có thể thắng trên một khoảng \(n\) đáng kể dù B có bậc tăng trưởng tốt hơn.

Khi so sánh, cần phân biệt:

- **Bậc tăng trưởng:** mô tả xu hướng khi quy mô tăng.
- **Hằng số và số hạng phụ:** quyết định chi phí ở quy mô hữu hạn.
- **Chi phí thiết lập:** được trả một lần hay nhiều lần.
- **Chi phí hệ thống:** cache miss, cấp phát, I/O, đồng bộ và chuyển dữ liệu.
- **Phạm vi đo:** chỉ đo hàm lõi hay toàn bộ luồng xử lý từ đầu vào đến đầu ra.

Nếu benchmark chỉ đo hàm tìm kiếm sau khi chỉ mục đã được tạo, nhưng sản phẩm phải tạo lại chỉ mục cho mỗi batch, phép so sánh đã loại mất một khoản chi phí quan trọng.

## 8. Quy trình tìm điểm giao bằng thực nghiệm

Một quy trình có thể lặp lại giúp kết luận đáng tin cậy hơn:

1. **Chốt workload.** Ghi rõ quy mô dữ liệu, số truy vấn, số cập nhật, phân bố khóa, tỷ lệ thành công, kích thước phần tử và yêu cầu kết quả.
2. **Chốt điều kiện tương đương.** Hai phương án phải tạo kết quả đúng như nhau, dùng cùng dữ liệu và chịu cùng ràng buộc.
3. **Liệt kê các khoản chi phí.** Tách thiết lập, thao tác chính, cập nhật, sao chép, cấp phát, I/O và chuyển đổi kết quả.
4. **Viết mô hình trước khi đo.** Dùng phân tích để xác định xu hướng, biến cần quét và miền có khả năng xuất hiện điểm giao.
5. **Đo nhiều quy mô.** Lấy các giá trị ở dưới, gần và trên ngưỡng dự đoán; không chỉ đo một kích thước.
6. **Lặp lại phép đo.** Chạy nhiều lần, kiểm soát tải nền, tách thời gian khởi động và ghi lại phân vị phù hợp.
7. **Thử nhiều dạng dữ liệu.** Bao gồm trường hợp thường gặp, trường hợp xấu và các phân bố có thể làm thay đổi số bước.
8. **Tính điểm giao từ số đo.** Ước lượng chi phí thiết lập và chi phí mỗi thao tác, sau đó giải phương trình hoặc nội suy giữa các điểm đo.
9. **Kiểm tra quanh ngưỡng.** Đo thêm các giá trị sát điểm giao để xác nhận dự báo và đánh giá độ nhiễu.
10. **Ghi rõ phạm vi kết luận.** Lưu phiên bản mã, trình biên dịch, phần cứng, cấu hình, dữ liệu và giả định.

### Thiết kế phép đo

Một benchmark có ích cần tránh một số sai lệch phổ biến:

- Dùng cùng dữ liệu đầu vào cho hai phương án, nhưng thay đổi seed khi cần đánh giá nhiều mẫu.
- Không để trình biên dịch loại bỏ kết quả tính toán vì kết quả không được sử dụng.
- Tách thời gian tạo cấu trúc khỏi thời gian truy vấn, rồi báo cáo cả hai và tổng thời gian.
- Đo cả trường hợp cache nóng và cache lạnh nếu hệ thống có cả hai trạng thái trong vận hành.
- Không lấy một lần chạy làm kết luận. Báo cáo trung vị và độ phân tán; dùng p95 khi đuôi độ trễ quan trọng.
- Không trộn thời gian biên dịch, khởi động runtime hoặc nạp dữ liệu vào một phép đo chỉ nhằm so sánh vòng lặp lõi.
- Kiểm tra bộ nhớ cực đại và số lần cấp phát, không chỉ thời gian CPU.
- Giữ cố định phiên bản phần mềm và cấu hình máy khi so sánh.

Nếu các điểm đo có nhiễu lớn, một điểm giao tính từ trung bình đơn lẻ có thể gây hiểu nhầm. Hãy xem vùng chuyển tiếp như một khoảng. Chẳng hạn, nếu hai phương án có thời gian gần nhau trong khoảng \(q=110\) đến \(q=130\), có thể chọn ngưỡng vận hành an toàn ở ngoài vùng bất định, hoặc chọn phương án có bộ nhớ và hành vi ổn định hơn.

## 9. Những lỗi thường gặp khi so sánh

**Chỉ so sánh Big-O.** Hai biểu thức tăng trưởng không cho biết đầy đủ thời gian ở kích thước hữu hạn. Cần xem hằng số, số hạng phụ và chi phí thiết lập.

**Bỏ qua số lần sử dụng.** Một cấu trúc chỉ mục tốn kém có thể không đáng xây cho một truy vấn, nhưng lại có lợi khi được tái sử dụng hàng nghìn lần.

**Bỏ qua cập nhật.** Phương án tối ưu cho dữ liệu tĩnh có thể trở nên đắt đỏ khi dữ liệu thay đổi thường xuyên.

**Dùng một tham số đại diện cho mọi thứ.** Cùng số bản ghi nhưng khác kích thước bản ghi, độ dài khóa hoặc mật độ đồ thị có thể tạo ra chi phí rất khác.

**Trộn trường hợp trung bình và xấu nhất.** So sánh trung bình của A với cận xấu nhất của B không tạo ra kết luận công bằng. Phải ghi rõ giả định của từng con số.

**Đo sai phần công việc.** Nếu A được đo cả bước chuẩn bị nhưng B chỉ đo thao tác lõi, kết quả không phản ánh cùng một workload.

**Ngoại suy quá xa.** Mô hình tuyến tính theo \(q\) có thể hữu ích trong một miền, nhưng cache, bộ nhớ, phân trang hoặc giới hạn băng thông có thể tạo ra điểm gãy khi quy mô thay đổi.

**Bỏ qua tính khả thi.** Thuật toán nhanh hơn nhưng vượt RAM, vi phạm giới hạn độ trễ đuôi hoặc không đáp ứng yêu cầu đúng đắn thì không phải lựa chọn hợp lệ.

**Coi điểm giao là bất biến.** Thay CPU, trình biên dịch, cấu trúc dữ liệu, phân bố đầu vào hoặc tỷ lệ cập nhật đều có thể dịch chuyển điểm giao. Ngưỡng cần được gắn với điều kiện đo và được kiểm tra lại khi điều kiện thay đổi.

## 10. Mẫu ra quyết định

Khi trình bày lựa chọn, có thể dùng mẫu ngắn sau:

| Nội dung | Cần ghi |
|---|---|
| Bài toán | Đầu ra và điều kiện đúng đắn |
| Workload | \(n\), \(q\), \(u\), phân bố dữ liệu, kích thước phần tử |
| Môi trường | CPU, RAM, cache, lưu trữ, phiên bản runtime |
| Phương án A | Tiền xử lý, chi phí mỗi thao tác, bộ nhớ, I/O |
| Phương án B | Tiền xử lý, chi phí mỗi thao tác, bộ nhớ, I/O |
| Điểm giao | Phương trình, nghiệm, miền áp dụng |
| Bằng chứng | Dữ liệu benchmark, số lần lặp, độ phân tán |
| Quyết định | Phương án theo từng vùng workload và lý do |
| Điều kiện xem xét lại | Quy mô, tỷ lệ cập nhật hoặc cấu hình làm ngưỡng thay đổi |

Một kết luận tốt có dạng: “Với dữ liệu chưa sắp xếp khoảng 100.000 phần tử, workload đo được có chi phí quét 60 micro giây mỗi truy vấn và chi phí chuẩn bị bản sao đã sắp xếp là 7 mili giây. Theo mô hình này, điểm giao nằm quanh 119 truy vấn. Dưới vùng đó chọn quét tuần tự; trên vùng đó chọn sắp xếp và tìm kiếm nhị phân, với điều kiện dữ liệu ít cập nhật và bộ nhớ đủ cho bản sao.”

Cách diễn đạt này nêu rõ workload, số đo, giả định và vùng áp dụng. Nó không biến một kết quả benchmark thành quy tắc cho mọi hệ thống.

## 11. Bài tập tự kiểm tra

### Bài 1 — Tính điểm giao

Một phương án A mất 40 micro giây cho mỗi truy vấn. Phương án B cần 4 mili giây để xây chỉ mục và mất 2 micro giây cho mỗi truy vấn.

1. Viết hai hàm thời gian theo \(q\).
2. Tìm \(q^*\).
3. Chọn phương án cho 50 truy vấn và 150 truy vấn.

**Gợi ý:** Đổi 4 mili giây thành 4.000 micro giây trước khi giải phương trình.

**Đáp án kiểm tra:** \(40q=4\,000+2q\), nên \(q^*=4\,000/38\approx105.26\). Với 50 truy vấn, A mất 2.000 micro giây còn B mất 4.100 micro giây, nên chọn A. Với 150 truy vấn, A mất 6.000 micro giây còn B mất 4.300 micro giây, nên chọn B.

### Bài 2 — Tác động của cập nhật

Giữ nguyên bài 1. Mỗi cập nhật làm A tốn thêm 1 micro giây, còn B tốn thêm 21 micro giây để duy trì chỉ mục. Với \(u=100\), hãy tính lại điểm giao.

**Đáp án kiểm tra:**

\[
q^*=\frac{4\,000+100(21-1)}{40-2}
=\frac{6\,000}{38}\approx157.89
\]

Cập nhật làm điểm giao tăng từ khoảng 106 lên khoảng 158 truy vấn. Phương án B cần nhiều truy vấn hơn mới bù được chi phí duy trì.

### Bài 3 — Chọn tham số cho đồ thị

Một nhóm chỉ báo cáo số đỉnh \(V\) khi so sánh Dijkstra bằng ma trận kề và danh sách kề. Hãy nêu ít nhất bốn thông tin cần bổ sung để kết luận có ý nghĩa.

**Đáp án gợi ý:** Số cạnh \(E\) hoặc mật độ \(\rho\); loại đồ thị có hướng hay vô hướng; trọng số và điều kiện không âm; giới hạn RAM; cách cài đặt hàng đợi ưu tiên; phần cứng và dữ liệu benchmark; yêu cầu về thời gian trung bình hay trường hợp xấu.

### Bài 4 — Diễn giải một kết quả benchmark

Hai phương án có thời gian gần bằng nhau ở \(q=120\). Phương án A dùng 2 MB bộ nhớ phụ; phương án B dùng 40 MB. Hệ thống có giới hạn 16 MB cho mỗi tiến trình.

**Đáp án gợi ý:** B không khả thi theo giới hạn bộ nhớ, dù thời gian đo tương đương. Chọn A trong workload và môi trường đã nêu, đồng thời ghi rõ giới hạn RAM là điều kiện quyết định.

## 12. Tự đánh giá trước khi kết luận

- [ ] Hai thuật toán giải cùng bài toán và tạo kết quả tương đương.
- [ ] Đã xác định đầy đủ tham số đầu vào, số lần truy vấn và số lần cập nhật.
- [ ] Đã tính chi phí chuẩn bị và duy trì cấu trúc phụ.
- [ ] Đã so sánh cùng loại cận và cùng workload.
- [ ] Đã xem xét thời gian, bộ nhớ và I/O theo ràng buộc thực tế.
- [ ] Phương trình điểm giao có nghiệm trong miền hợp lệ.
- [ ] Đã đo nhiều quy mô và kiểm tra vùng lân cận điểm giao.
- [ ] Kết luận nêu rõ phần cứng, cấu hình, giả định và giới hạn áp dụng.

Khi những điều kiện này được ghi nhận, việc chọn thuật toán trở thành một quyết định có thể giải thích và kiểm chứng. Phân tích tiệm cận giúp dự báo xu hướng; mô hình nhiều tham số làm rõ workload; benchmark xác nhận các hằng số và điểm giao trong môi trường thực tế.
