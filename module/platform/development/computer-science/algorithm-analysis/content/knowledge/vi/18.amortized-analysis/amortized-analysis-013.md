# Chọn hàm thế năng theo công việc còn tích lũy

Phương pháp thế năng (potential method) phân tích một chuỗi thao tác bằng cách gắn cho mỗi trạng thái của cấu trúc dữ liệu một giá trị gọi là thế năng. Thế năng biểu diễn phần chi phí đã được tích lũy hoặc phần công việc còn chờ xử lý. Khi một thao tác rẻ tạo thêm công việc cho tương lai, thế năng có thể tăng. Khi một thao tác đắt xử lý phần công việc đó, thế năng giảm và bù lại chi phí thực tế.

Việc chọn hàm thế năng là bước quan trọng nhất của phương pháp. Một hàm tốt phải phản ánh đúng loại công việc được tích lũy trong trạng thái, tăng khi thao tác tạo ra nghĩa vụ tương lai và giảm khi nghĩa vụ đó được thanh toán. Hàm cũng phải không âm trên mọi trạng thái có thể đạt tới, để tổng chi phí khấu hao thực sự chặn được tổng chi phí thực tế.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Phân tích khấu hao**. Nội dung tập trung vào cách tìm biến trạng thái, chọn đại lượng đo công việc còn tích lũy, xác định hệ số và kiểm tra hàm thế năng bằng các thao tác cụ thể.

## 1. Thế năng ghi nhận công việc còn lại

Một thao tác có thể rẻ ở hiện tại nhưng tạo ra công việc mà thao tác sau phải trả. Ví dụ:

- Một phần tử được push vào stack có thể phải được pop trong một thao tác multipop sau này.
- Một bit 1 trong bộ đếm nhị phân có thể bị lật thành 0 khi lần tăng tiếp theo tạo carry.
- Một phần tử được thêm vào mảng động có thể phải được sao chép khi mảng tăng dung lượng.
- Một phần tử đang ở ngăn xếp nhận của hàng đợi hai stack có thể phải được chuyển sang ngăn xếp phục vụ.

Thế năng là cách ghi nhận công việc tương lai ngay trong trạng thái hiện tại. Có thể hình dung nó như một khoản dự trữ: thao tác tạo ra công việc đóng góp vào khoản dự trữ; thao tác xử lý công việc sử dụng khoản dự trữ.

Điều quan trọng là hàm thế năng phải được tính từ trạng thái cấu trúc dữ liệu hiện tại. Nó không phải một bộ đếm lịch sử tùy ý. Trạng thái có thể chứa thông tin về số phần tử, dung lượng, số bit 1, số mục đang chờ hoặc những đại lượng khác liên quan trực tiếp đến công việc chưa hoàn tất.

## 2. Định nghĩa chính thức

Gọi \(D_i\) là trạng thái cấu trúc dữ liệu sau thao tác thứ \(i\). Chọn một hàm thế năng:

\[
\Phi(D_i)\geq 0
\]

với mọi trạng thái có thể đạt tới. Giá trị ban đầu thường được chọn là:

\[
\Phi(D_0)=0
\]

hoặc ít nhất là một hằng số không phụ thuộc độ dài chuỗi thao tác.

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Chi phí khấu hao được định nghĩa:

\[
\widehat{c_i}
=
c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Có thể viết ngắn gọn:

\[
\widehat{c_i}=c_i+\Delta\Phi_i
\]

Trong đó \(\Delta\Phi_i\) là mức thay đổi thế năng do thao tác tạo ra.

- Nếu thế năng tăng, thao tác đang tích lũy thêm công việc hoặc tín dụng cho tương lai.
- Nếu thế năng giảm, thao tác đang tiêu thụ phần công việc hoặc tín dụng đã tích lũy.
- Nếu thế năng không đổi, chi phí khấu hao bằng chi phí thực tế.

Công thức này không yêu cầu thế năng phải giảm ở mọi thao tác. Một thao tác rẻ có thể làm thế năng tăng để trả trước cho một thao tác đắt về sau.

## 3. Vì sao hàm thế năng cho cận tổng chi phí?

Với một chuỗi gồm \(m\) thao tác, cộng chi phí khấu hao:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat{c_i}
&=\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0)
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu nhau. Đây là tổng dạng telescoping.

Sắp xếp lại:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m)
\]

Nếu \(\Phi(D_0)=0\) và \(\Phi(D_m)\geq0\), ta có:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}
\]

Vì vậy, nếu chứng minh được mỗi thao tác có chi phí khấu hao không vượt quá một hằng số \(K\), tổng chi phí thực tế của \(m\) thao tác không vượt quá \(Km\). Chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\).

Nếu thế năng ban đầu là một hằng số dương, tổng chi phí còn có thêm số hạng \(\Phi(D_0)\), không ảnh hưởng đến bậc tiệm cận. Nếu thế năng ban đầu tăng theo kích thước đầu vào, phải giữ số hạng đó trong kết luận thay vì bỏ qua.

## 4. Chọn hàm thế năng bắt đầu từ công việc được tích lũy

Không nên bắt đầu bằng cách đoán một biểu thức rồi cố chứng minh. Hãy bắt đầu từ cơ chế gây ra thao tác đắt.

Một quy trình thực tế gồm các bước:

1. **Xác định thao tác đắt:** thao tác nào có thể tốn nhiều hơn hằng số, chẳng hạn multipop, carry dây chuyền hoặc sao chép mảng?
2. **Tìm nguyên nhân gây chi phí:** thao tác đắt phải xử lý những phần tử, bit hoặc khối dữ liệu nào?
3. **Tìm nơi công việc đang chờ:** trước khi thao tác đắt xảy ra, trạng thái nào chứa những phần tử hoặc bit đó?
4. **Chọn đại lượng đo backlog:** đếm số phần tử, số bit 1, dung lượng còn lại, số mục chờ hoặc một đại lượng có trọng số.
5. **Chọn hệ số:** mỗi đơn vị thế năng phải đủ lớn để trả cho phần chi phí tương lai mà đơn vị đó gây ra.
6. **Kiểm tra từng loại thao tác:** tính chi phí thực tế và mức thay đổi thế năng, rồi kiểm tra chi phí khấu hao có bị chặn hay không.
7. **Kiểm tra điều kiện toàn cục:** thế năng không âm trên mọi trạng thái đạt được và giá trị ban đầu phù hợp.

Một hàm thế năng thường có dạng đơn giản như số phần tử hoặc số bit. Trong cấu trúc phức tạp hơn, nó có thể là tổng có trọng số của nhiều đại lượng trạng thái.

## 5. Nguyên tắc cân bằng giữa tích lũy và thanh toán

Giả sử một thao tác đắt xử lý \(k\) đơn vị công việc. Nếu mỗi đơn vị cần tối đa \(a\) đơn vị chi phí để xử lý, ta muốn thế năng giảm khoảng \(ak\) khi thao tác đó chạy.

Nếu thao tác rẻ tạo ra một đơn vị công việc, thế năng cần tăng đủ để tích lũy khoản dự trữ cho lần xử lý sau.

Có thể biểu diễn ý tưởng bằng một đại lượng backlog \(B(D)\):

\[
\Phi(D)=aB(D)
\]

Trong đó \(a\) là hệ số được chọn theo chi phí xử lý một đơn vị backlog.

Nếu một thao tác rẻ làm backlog tăng một đơn vị và chi phí thực tế là \(O(1)\), chi phí khấu hao của nó vẫn là hằng số. Nếu một thao tác đắt xử lý \(k\) đơn vị backlog, thế năng giảm \(ak\), giúp triệt tiêu phần chi phí tỷ lệ với \(k\).

Đây là nguyên tắc thiết kế, không phải công thức áp dụng máy móc. Cần tính chính xác thay đổi trạng thái của từng thao tác, vì một thao tác có thể vừa tạo công việc mới vừa xử lý công việc cũ.

## 6. Ví dụ 1: Stack với thao tác multipop

Xét stack hỗ trợ:

- push(x): thêm một phần tử.
- pop(): lấy một phần tử trên đỉnh.
- multipop(k): lấy tối đa \(k\) phần tử trên đỉnh.

Chi phí thực tế được tính theo số phần tử được thêm hoặc lấy ra. Nếu multipop lấy được \(r=\min(k,|S|)\) phần tử, chi phí của nó là \(r\).

### Chọn thế năng

Thao tác multipop đắt vì phải lấy nhiều phần tử đang nằm trong stack. Những phần tử đó đã được thêm từ các thao tác push trước đó. Vì thế, chọn:

\[
\Phi(S)=|S|
\]

Mỗi phần tử đang nằm trong stack đóng góp một đơn vị thế năng, đại diện cho một đơn vị công việc lấy phần tử ra trong tương lai.

### Phân tích từng thao tác

**Push**

Push có chi phí thực tế \(c=1\), kích thước stack tăng một nên:

\[
\Delta\Phi=+1
\]

Chi phí khấu hao:

\[
\widehat{c}=1+1=2
\]

**Pop**

Pop có chi phí thực tế \(c=1\), kích thước stack giảm một:

\[
\Delta\Phi=-1
\]

Chi phí khấu hao:

\[
\widehat{c}=1-1=0
\]

**Multipop lấy \(r\) phần tử**

Chi phí thực tế \(c=r\), kích thước stack giảm \(r\):

\[
\Delta\Phi=-r
\]

Chi phí khấu hao:

\[
\widehat{c}=r-r=0
\]

| Thao tác | Chi phí thực tế | Thay đổi thế năng | Chi phí khấu hao |
|---|---:|---:|---:|
| push | 1 | +1 | 2 |
| pop | 1 | -1 | 0 |
| multipop lấy \(r\) phần tử | \(r\) | \(-r\) | 0 |

Thế năng không âm vì kích thước stack không âm, và thế năng ban đầu bằng 0 nếu stack ban đầu rỗng. Mỗi thao tác có chi phí khấu hao bị chặn bởi 2, nên tổng chi phí của \(m\) thao tác là \(O(m)\).

Hàm thế năng được chọn trực tiếp từ công việc còn tích lũy: mỗi phần tử đang nằm trong stack có thể phải được lấy ra đúng một lần.

## 7. Ví dụ 2: Bộ đếm nhị phân và số bit 1

Xét bộ đếm nhị phân tăng từng đơn vị. Một phép increment có thể lật nhiều bit liên tiếp:

- Các bit 1 ở cuối được lật thành 0.
- Bit 0 đầu tiên bên trái chúng được lật thành 1.

Nếu có \(t\) bit 1 liên tiếp ở cuối, số bit bị lật là \(t+1\). Một lần increment riêng lẻ có thể tốn \(O(\log n)\) khi nhiều bit cùng bị lật.

### Chọn thế năng

Các bit 1 là những bit có thể bị lật thành 0 khi carry lan qua chúng. Vì vậy, chọn:

\[
\Phi(D)=\text{số bit 1 trong bộ đếm}
\]

Thế năng đếm số bit đang có thể bị xóa trong một lần carry tương lai.

Giả sử một lần increment lật \(t\) bit 1 thành 0 và một bit 0 thành 1. Chi phí thực tế:

\[
c=t+1
\]

Số bit 1 giảm \(t\) rồi tăng 1, do đó:

\[
\Delta\Phi=1-t
\]

Chi phí khấu hao:

\[
\widehat{c}
=(t+1)+(1-t)=2
\]

Như vậy, dù một lần increment có thể lật nhiều bit, chi phí khấu hao của nó không vượt quá 2 trong mô hình đếm số bit bị lật.

### Ví dụ

Tăng bộ đếm từ 7 (111) lên 8 (1000):

- Ba bit 1 cuối đổi thành 0.
- Một bit mới đổi thành 1.
- Chi phí thực tế là 4 lần lật bit.
- Thế năng giảm từ 3 xuống 1, tức \(\Delta\Phi=-2\).
- Chi phí khấu hao là \(4-2=2\).

Hàm thế năng phù hợp vì nó đếm đúng loại trạng thái tạo ra chuỗi carry. Nếu chọn số bit 0 thay vì số bit 1, một lần increment có thể làm số bit 0 tăng khi carry đi qua nhiều bit, khiến thế năng tăng cùng với chi phí thực tế và không tạo được cận hằng số.

## 8. Ví dụ 3: Mảng động tăng dung lượng gấp đôi

Mảng động giữ \(n\) phần tử trong vùng nhớ có dung lượng \(C\). Khi mảng đầy, thao tác append phải cấp phát vùng lớn hơn và sao chép các phần tử cũ.

Giả sử:

- Mảng bắt đầu rỗng với dung lượng \(C_0\), có thể bằng 0.
- Khi đầy, dung lượng tăng gấp đôi.
- Một lần append thông thường ghi một phần tử với chi phí 1.
- Khi mở rộng từ \(C\) lên \(2C\), phải sao chép \(C\) phần tử cũ và ghi phần tử mới, nên chi phí là \(C+1\).
- Chi phí cấp phát vùng nhớ được xem là hằng số ngoài số lần sao chép; nếu mô hình cấp phát tính cả khởi tạo từng ô, hệ số cần được điều chỉnh.

Một append kích hoạt mở rộng có thể tốn \(\Theta(C)\). Để chọn thế năng, ta cần một đại lượng tăng khi mảng gần đầy và có thể trả cho chi phí sao chép.

### Chọn thế năng

Một lựa chọn phù hợp là:

\[
\Phi(n,C)=2n-C+C_0
\]

Trong đó \(n\) là số phần tử và \(C\) là dung lượng hiện tại. Khi mảng bắt đầu với dung lượng \(C_0\), trạng thái ban đầu có \(n=0,C=C_0\), nên \(\Phi=0\).

Nếu \(C_0=0\), lần append đầu tiên cấp phát ô đầu tiên với dung lượng 1; đây là trường hợp khởi tạo riêng có chi phí \(O(1)\). Sau bước này, mọi lần mở rộng đều bắt đầu từ dung lượng dương và có thể tăng gấp đôi như mô hình bên dưới.

Với chính sách tăng gấp đôi, các trạng thái có thể đạt được thỏa điều kiện đủ để thế năng không âm: sau mỗi lần mở rộng, số phần tử vừa vượt quá một nửa dung lượng mới; trong giai đoạn không mở rộng, \(n\) chỉ tăng. Vì vậy \(\Phi\geq0\) trên các trạng thái có thể đạt được.

### Append không làm đầy mảng

Chi phí thực tế là \(c=1\). Dung lượng không đổi, số phần tử tăng 1:

\[
\Delta\Phi=2
\]

Do đó:

\[
\widehat{c}=1+2=3
\]

Riêng lần append đầu tiên khi \(C_0=0\), dung lượng chuyển từ 0 lên 1, \(n\) chuyển từ 0 lên 1 và thế năng tăng từ 0 lên 1. Chi phí thực tế là hằng số, nên chi phí khấu hao của bước khởi tạo này cũng là \(O(1)\).

### Append làm đầy mảng và kích hoạt mở rộng

Trước thao tác, mảng đầy: \(n=C\). Sau thao tác:

\[
n'=C+1,\qquad C'=2C
\]

Chi phí thực tế gồm sao chép \(C\) phần tử và ghi phần tử mới:

\[
c=C+1
\]

Thế năng trước thao tác:

\[
\Phi_{\mathrm{before}}=2C-C+C_0=C+C_0
\]

Thế năng sau thao tác:

\[
\Phi_{\mathrm{after}}
=2(C+1)-2C+C_0
=2+C_0
\]

Vì vậy:

\[
\Delta\Phi=(2+C_0)-(C+C_0)=2-C
\]

Chi phí khấu hao:

\[
\widehat{c}
=(C+1)+(2-C)=3
\]

Cả append thường và append kích hoạt mở rộng đều có chi phí khấu hao không vượt quá hằng số 3 trong mô hình này. Do thế năng ban đầu bằng 0 và luôn không âm, tổng chi phí của \(m\) lần append là \(O(m)\).

Hàm thế năng phản ánh khoảng cách đến lần mở rộng tiếp theo và phần chi phí sao chép có thể phát sinh. Hệ số 2 được chọn để khi một lần mở rộng sao chép \(C\) phần tử, thế năng giảm gần \(C\), bù cho phần lớn chi phí thực tế.

## 9. Ví dụ 4: Hàng đợi bằng hai ngăn xếp

Một hàng đợi bằng hai ngăn xếp có:

- in_stack nhận phần tử mới.
- out_stack phục vụ phần tử cũ nhất.
- Khi out_stack rỗng, toàn bộ phần tử từ in_stack được chuyển sang out_stack.

Một lần dequeue kích hoạt chuyển có thể tốn \(O(n)\). Nhưng mỗi phần tử chỉ chuyển theo chiều từ in_stack sang out_stack tối đa một lần.

Chọn hàm:

\[
\Phi=2|in\_stack|
\]

Mỗi phần tử trong in_stack tích lũy hai đơn vị thế năng, đủ trả cho một pop khỏi in_stack và một push vào out_stack khi chuyển.

- Enqueue: chi phí thực tế 1, thế năng tăng 2, chi phí khấu hao 3.
- Dequeue khi out_stack không rỗng: chi phí thực tế 1, thế năng không đổi, chi phí khấu hao 1.
- Dequeue chuyển \(k\) phần tử: chi phí thực tế \(2k+1\), thế năng giảm \(2k\), chi phí khấu hao 1.

Ví dụ này minh họa việc chọn hệ số từ số thao tác tương lai cần thiết cho mỗi đơn vị backlog. Nếu một phần tử cần hai thao tác stack để chuyển, mỗi phần tử đang chờ được gán hai đơn vị thế năng.

## 10. Cách xác định hệ số trong hàm thế năng

Hệ số của hàm thế năng không nên được chọn tùy ý. Nó cần đủ lớn để thanh toán chi phí phát sinh khi công việc tích lũy được xử lý.

Giả sử trạng thái có một đại lượng backlog \(B\). Một đơn vị backlog khi được xử lý cần tối đa \(a\) đơn vị chi phí. Khi đó có thể thử:

\[
\Phi(D)=aB(D)
\]

Nếu thao tác rẻ làm backlog tăng 1 và chi phí thực tế của nó là \(c_0\), chi phí khấu hao của thao tác đó là:

\[
\widehat{c}=c_0+a
\]

Đây vẫn là hằng số nếu \(a\) cố định.

Nếu thao tác đắt xử lý \(k\) đơn vị backlog, thế năng giảm \(ak\). Nếu chi phí thực tế của thao tác đó không vượt quá \(ak+O(1)\), chi phí khấu hao sẽ là \(O(1)\).

Trong một số cấu trúc, mỗi đơn vị backlog có thể được xử lý với chi phí khác nhau. Khi đó có thể dùng tổng có trọng số:

\[
\Phi(D)=\sum_j w_j B_j(D)
\]

Các trọng số \(w_j\) phản ánh chi phí tương lai của từng loại công việc. Cần kiểm tra mỗi thao tác làm thay đổi các thành phần \(B_j\) như thế nào.

## 11. Khi một đại lượng đơn lẻ không đủ

Không phải lúc nào chỉ đếm số phần tử cũng mô tả được toàn bộ công việc còn tích lũy.

Ví dụ, một cấu trúc dữ liệu có thể đồng thời giữ:

- Số phần tử đang chờ chuyển.
- Số ô trống trước lần cấp phát tiếp theo.
- Số mục đã đánh dấu nhưng chưa xử lý.
- Số khối dữ liệu cần hợp nhất.

Nếu chi phí tương lai phụ thuộc vào nhiều đại lượng, hàm thế năng có thể kết hợp chúng:

\[
\Phi(D)=\alpha X(D)+\beta Y(D)+\gamma Z(D)
\]

Các hệ số được chọn để chi phí khấu hao của từng loại thao tác đều bị chặn.

Cần cẩn thận với các đại lượng có quan hệ phụ thuộc. Nếu cùng một công việc được đếm hai lần, thế năng có thể quá lớn; điều đó không nhất thiết làm sai bất đẳng thức, nhưng có thể khiến một thao tác làm thế năng tăng quá nhiều và cận khấu hao không còn hữu ích.

## 12. Dấu hiệu một hàm thế năng được chọn tốt

Một hàm thế năng hữu ích thường có các đặc điểm:

- **Có ý nghĩa trạng thái:** giải thích được nó đang đo công việc nào còn chờ xử lý.
- **Không âm:** không có trạng thái hợp lệ nào làm thế năng âm.
- **Giá trị đầu hợp lý:** thế năng ban đầu bằng 0 hoặc bị chặn bởi hằng số.
- **Tăng đúng lúc:** thao tác rẻ tạo nghĩa vụ tương lai thì thế năng tăng.
- **Giảm đúng lúc:** thao tác đắt xử lý backlog thì thế năng giảm tương ứng.
- **Chi phí khấu hao bị chặn:** sau khi cộng thay đổi thế năng, mỗi loại thao tác có cận đủ nhỏ.
- **Dễ kiểm chứng:** có thể tính \(\Delta\Phi\) từ trạng thái trước và sau từng thao tác.

Một hàm không cần giống hệt số lượng thao tác tương lai. Nó chỉ cần tạo ra một cận toán học hợp lệ và đủ chặt cho mục tiêu phân tích.

## 13. Các cách chọn sai và lý do thất bại

### Chỉ dùng số phần tử khi chi phí phụ thuộc vào dung lượng

Với mảng động, chọn \(\Phi=n\) làm thế năng tăng 1 sau mỗi append. Khi mảng đầy, thao tác sao chép \(C\) phần tử nhưng thế năng chỉ giảm rất ít hoặc không giảm theo \(C\). Chi phí khấu hao của lần mở rộng vẫn có thể là \(\Theta(C)\).

Cần đưa dung lượng \(C\) vào hàm, chẳng hạn \(\Phi=2n-C+C_0\), để mô tả công việc sao chép có thể xảy ra.

### Đếm số bit 0 thay vì bit 1 trong bộ đếm nhị phân

Khi increment có nhiều bit 1 ở cuối, các bit đó đổi thành 0. Nếu thế năng đếm số bit 0, thao tác có thể làm thế năng tăng cùng lúc với chi phí lật bit. Hàm đó không bù được chi phí carry. Số bit 1 phù hợp hơn vì nó giảm khi các bit bị carry xóa.

### Bỏ qua trạng thái ban đầu

Một hàm có thể cho chi phí khấu hao hằng số nhưng thế năng ban đầu lại âm hoặc tăng theo kích thước đầu vào. Khi đó không thể tự động suy ra tổng chi phí thực tế \(O(m)\) chỉ từ cận khấu hao.

### Chọn hệ số quá nhỏ

Nếu một đơn vị backlog cần hai thao tác nguyên thủy nhưng hàm chỉ tích lũy một đơn vị thế năng, thao tác đắt có thể tiêu thụ backlog nhanh hơn mức thế năng giảm. Chi phí khấu hao khi đó vẫn tăng theo kích thước thao tác.

### Chọn hàm tăng theo lịch sử thay vì trạng thái

Hàm thế năng phải được xác định từ trạng thái hiện tại. Nếu biểu thức chỉ ghi lại số thao tác đã xảy ra mà không mô tả công việc còn tồn tại, nó có thể không giảm khi công việc được xử lý và không phản ánh được trạng thái của cấu trúc dữ liệu.

## 14. Phân biệt thế năng với chi phí trung bình xác suất

Phân tích khấu hao không cần giả định đầu vào ngẫu nhiên. Nó xét mọi chuỗi thao tác hợp lệ và chứng minh tổng chi phí bị chặn.

Chi phí trung bình xác suất (expected cost) cần một phân phối xác suất trên đầu vào hoặc thao tác. Một thuật toán có thể có expected cost thấp nhưng vẫn có chuỗi thao tác tốn kém.

Phân tích thế năng có thể chứng minh chi phí khấu hao \(O(1)\) cho mọi thao tác trong mọi chuỗi hợp lệ, dù một thao tác riêng lẻ có worst-case \(O(n)\).

Vì vậy:

- Worst-case của một thao tác hỏi chi phí lớn nhất của một lần gọi.
- Expected cost hỏi chi phí trung bình theo một mô hình xác suất.
- Amortized cost hỏi tổng chi phí trên mọi chuỗi thao tác hợp lệ, sau đó quy đổi thành cận trên mỗi thao tác.

Ba khái niệm trả lời các câu hỏi khác nhau và không thể thay thế cho nhau.

## 15. Quy trình kiểm chứng một hàm thế năng

Sau khi đề xuất hàm \(\Phi\), hãy lập bảng cho từng loại thao tác:

| Nội dung cần kiểm tra | Câu hỏi |
|---|---|
| Trạng thái | Những biến nào xác định trạng thái trước và sau thao tác? |
| Chi phí thực tế | Thao tác thực hiện bao nhiêu phép toán nguyên thủy? |
| Thay đổi thế năng | \(\Phi(D_i)-\Phi(D_{i-1})\) bằng bao nhiêu? |
| Chi phí khấu hao | \(c_i+\Delta\Phi_i\) có bị chặn không? |
| Tính không âm | \(\Phi(D)\geq0\) trên mọi trạng thái đạt được không? |
| Trạng thái ban đầu | \(\Phi(D_0)\) có bằng 0 hoặc bị chặn không? |
| Tổng chuỗi | Tổng các số hạng có triệt tiêu để tạo cận mong muốn không? |

Có thể kiểm tra bằng đại số trước, rồi mô phỏng một vài chuỗi ngắn để phát hiện nhầm dấu hoặc bỏ sót trường hợp biên. Mô phỏng chỉ hỗ trợ kiểm tra ví dụ; nó không thay thế chứng minh cho mọi trạng thái.

## 16. Những nhầm lẫn thường gặp

- **Cho rằng thế năng phải giảm sau mọi thao tác:** thao tác rẻ có thể làm thế năng tăng để tích lũy công việc.
- **Chọn một hàm chỉ vì biểu thức đơn giản:** hàm cần phản ánh nguyên nhân gây ra chi phí tương lai.
- **Quên điều kiện không âm:** thế năng âm có thể làm hỏng cận tổng chi phí.
- **Bỏ qua thế năng ban đầu:** nếu \(\Phi(D_0)\) lớn, phải giữ số hạng đó trong bất đẳng thức.
- **Chọn hệ số không đủ:** thế năng không giảm đủ để bù chi phí thao tác đắt.
- **Đếm cùng công việc nhiều lần:** có thể tạo hàm quá lớn và làm chi phí khấu hao của thao tác tạo trạng thái tăng theo kích thước.
- **Nhầm chi phí khấu hao với worst-case từng thao tác:** một thao tác vẫn có thể đắt.
- **Nhầm amortized với expected:** phương pháp thế năng không cần phân phối xác suất.
- **Không xét mọi loại thao tác:** một hàm chỉ tốt cho append nhưng có thể không kiểm soát delete hoặc resize.
- **Không kiểm tra trạng thái biên:** mảng rỗng, stack rỗng, bộ đếm vừa tăng thêm bit hoặc trạng thái ngay sau resize có thể làm công thức thay đổi.

## 17. Tự kiểm tra

**Câu 1.** Hàm thế năng nên được chọn dựa trên điều gì?

Đáp án: công việc còn tích lũy trong trạng thái và nguyên nhân gây ra chi phí của thao tác đắt trong tương lai.

**Câu 2.** Công thức chi phí khấu hao của thao tác thứ \(i\) là gì?

Đáp án:

\[
\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

**Câu 3.** Vì sao thế năng cần không âm?

Đáp án: khi thế năng ban đầu bằng 0, thế năng cuối không âm bảo đảm tổng chi phí thực tế không vượt tổng chi phí khấu hao.

**Câu 4.** Với stack có multipop, vì sao \(\Phi(S)=|S|\) phù hợp?

Đáp án: mỗi phần tử đang nằm trong stack có thể phải được pop một lần; multipop lấy \(r\) phần tử làm thế năng giảm đúng \(r\).

**Câu 5.** Vì sao bộ đếm nhị phân dùng số bit 1 làm thế năng?

Đáp án: các bit 1 ở cuối là những bit sẽ bị lật thành 0 khi carry; thế năng giảm để bù chi phí lật nhiều bit.

**Câu 6.** Với mảng động tăng gấp đôi, vì sao chỉ dùng \(\Phi=n\) chưa đủ?

Đáp án: một lần resize có thể sao chép \(C\) phần tử nhưng số phần tử chỉ tăng một; hàm cần phản ánh cả dung lượng và công việc sao chép.

**Câu 7.** Thế năng có phải giảm sau mỗi thao tác không?

Đáp án: không. Thao tác rẻ có thể tăng thế năng; thao tác đắt sử dụng phần thế năng đã tích lũy.

**Câu 8.** Amortized \(O(1)\) có nghĩa mọi thao tác đều worst-case \(O(1)\) không?

Đáp án: không. Một thao tác riêng lẻ có thể tốn \(O(n)\), nhưng tổng chi phí của chuỗi thao tác vẫn bị chặn tuyến tính.

## 18. Kết nối với phân tích thuật toán

Chọn hàm thế năng là tìm một đại lượng trạng thái đại diện cho công việc chưa được xử lý. Stack dùng số phần tử còn nằm trong cấu trúc; bộ đếm nhị phân dùng số bit 1 có thể bị carry xóa; mảng động cần kết hợp số phần tử với dung lượng; hàng đợi hai stack dùng số phần tử còn ở ngăn xếp nhận.

Sau khi chọn hàm, cần tính thay đổi thế năng cho từng thao tác, kiểm tra chi phí khấu hao, chứng minh thế năng không âm và xử lý trạng thái ban đầu. Một hàm tốt làm cho thao tác rẻ tích lũy đủ dự trữ và thao tác đắt tiêu thụ dự trữ đó. Nhờ vậy, ta chứng minh được cận tổng chi phí cho cả chuỗi mà vẫn giữ rõ chi phí xấu nhất của từng thao tác riêng lẻ.
