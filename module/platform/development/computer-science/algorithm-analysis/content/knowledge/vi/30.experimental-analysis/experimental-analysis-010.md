# Đồ thị thời gian theo n và các phép chuẩn hóa n, n log n, n²

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Thu thập và biểu diễn thời gian chạy \(T(n)\) theo kích thước đầu vào \(n\).
- Phân biệt đồ thị thời gian thô với đồ thị đã chuẩn hóa.
- Dùng các tỷ số \(T(n)/n\), \(T(n)/(n\log n)\) và \(T(n)/n^2\) để kiểm tra các giả thuyết tăng trưởng.
- Giải thích ý nghĩa của đường gần nằm ngang, tăng hoặc giảm trong đồ thị chuẩn hóa.
- So sánh tỷ lệ tăng thời gian khi kích thước đầu vào tăng gấp đôi.
- Dùng đồ thị log-log để ước lượng số mũ của mô hình lũy thừa.
- Nhận diện ảnh hưởng của hằng số, số hạng bậc thấp, chi phí khởi tạo, cache và I/O.
- Thiết kế phép đo có lặp, giữ cùng điều kiện và báo cáo độ biến động.
- Tránh kết luận độ phức tạp chỉ từ một vài điểm dữ liệu hoặc một đồ thị đẹp.
- Kết hợp đồ thị thực nghiệm với phân tích toán học để đánh giá thuật toán.

## 1. Vì sao cần vẽ thời gian theo kích thước đầu vào?

Một số đo thời gian tại một kích thước chỉ mô tả một tình huống cụ thể. Nó không cho biết thuật toán sẽ thay đổi ra sao khi dữ liệu lớn hơn.

Giả sử một thuật toán chạy trong 2 ms với 1.000 phần tử. Kết quả này chưa cho biết khi tăng lên 10.000 hoặc 1.000.000 phần tử, thời gian sẽ tăng gần tuyến tính, gần \(n\log n\), hay gần bình phương.

Để nghiên cứu xu hướng, ta đo nhiều kích thước:

\[
(n_1,T(n_1)),(n_2,T(n_2)),\ldots,(n_m,T(n_m)).
\]

Trong đó:

- \(n_i\) là kích thước đầu vào ở lần đo thứ \(i\).
- \(T(n_i)\) là thời gian chạy tương ứng.
- \(m\) là số cấu hình kích thước đã đo.

Đồ thị thời gian theo \(n\) giúp trả lời:

- Thời gian tăng nhanh đến mức nào khi dữ liệu lớn lên?
- Có điểm chuyển chế độ do cache, RAM hoặc I/O không?
- Hai thuật toán có thứ tự hiệu năng thay đổi theo kích thước không?
- Dữ liệu lớn có làm lộ chi phí mà dữ liệu nhỏ che khuất không?

Đồ thị là công cụ khám phá và kiểm tra giả thuyết. Nó không thay thế chứng minh độ phức tạp cho mọi đầu vào.

## 2. Định nghĩa \(T(n)\) và \(n\)

Ký hiệu \(T(n)\) thường biểu diễn thời gian chạy theo kích thước đầu vào. Nhưng trước khi vẽ, cần định nghĩa rõ \(n\) là gì.

Ví dụ:

- Với sắp xếp: \(n\) là số phần tử.
- Với đồ thị: có thể cần hai biến \(V\) và \(E\), không chỉ một \(n\).
- Với chuỗi: \(n\) có thể là số ký tự hoặc số byte.
- Với bảng băm: \(n\) là số khóa, nhưng hệ số tải cũng ảnh hưởng.
- Với Knapsack: \(n\) là số vật phẩm, còn độ lớn số nguyên có thể ảnh hưởng chi phí bit.

Nếu thuật toán đồ thị có thời gian \(O(V+E)\), biểu diễn thời gian chỉ theo \(V\) mà không ghi \(E\) có thể gây hiểu lầm. Hai đồ thị có cùng số đỉnh nhưng số cạnh khác nhau có thể tạo thời gian rất khác.

Trong bài này, \(n\) là kích thước chính của workload đã được xác định. Nếu còn tham số phụ, cần giữ chúng cố định hoặc phân nhóm riêng khi so sánh.

## 3. Đo thời gian một cách nhất quán

Để đồ thị phản ánh thuật toán, cần xác định vùng đo.

Một quy trình cơ bản:

1. Tạo hoặc nạp đầu vào trước vùng đo nếu mục tiêu chỉ là đo thuật toán.
2. Dùng cùng dữ liệu logic cho các lần so sánh.
3. Khởi tạo trạng thái cần thiết theo cùng quy tắc.
4. Bắt đầu đồng hồ ngay trước phần công việc được đo.
5. Chạy thuật toán.
6. Dừng đồng hồ ngay sau phần công việc.
7. Kiểm tra đầu ra ở ngoài vùng đo nếu kiểm tra không thuộc workload.
8. Lặp lại để quan sát biến động.

Nếu ứng dụng thực tế phải đọc file, giải mã, phân tích cú pháp và ghi kết quả, có thể đo thêm thời gian toàn pipeline. Nhưng phải tách thời gian thuật toán khỏi thời gian I/O nếu đang muốn nghiên cứu riêng độ phức tạp tính toán.

Dùng cùng đơn vị thời gian trong toàn bộ bảng và đồ thị. Có thể dùng ns, µs, ms hoặc s, nhưng không trộn các đơn vị mà không chuyển đổi.

## 4. Đồ thị thời gian thô \(T(n)\)

Đồ thị cơ bản đặt:

- Trục ngang: kích thước đầu vào \(n\).
- Trục dọc: thời gian chạy \(T(n)\).

Mỗi điểm tương ứng một cấu hình kích thước. Có thể nối các điểm để dễ nhìn xu hướng, nhưng đường nối chỉ là hướng dẫn trực quan; thuật toán không nhất thiết có thời gian biến thiên liên tục giữa hai kích thước đã đo.

Ví dụ, nếu tăng \(n\) gấp đôi và thời gian cũng gần gấp đôi, thuật toán có thể có xu hướng tuyến tính trong vùng đo. Nếu thời gian tăng gần bốn lần, có thể có thành phần bậc hai đáng kể.

Đồ thị thô hữu ích để trả lời câu hỏi vận hành: đầu vào có kích thước này mất bao lâu? Tuy nhiên, nó khó so sánh xu hướng khi các thuật toán có hằng số khác nhau hoặc thời gian nằm trên các thang đo rất khác nhau.

## 5. Vì sao cần chuẩn hóa?

Giả sử hai thuật toán có mô hình gần đúng:

\[
T_A(n)=100n
\]

và:

\[
T_B(n)=5n\log_2 n.
\]

Ở kích thước nhỏ, thuật toán B có thể nhanh hơn vì hệ số 5 nhỏ. Khi \(n\) tăng đủ lớn, số hạng \(n\log n\) có thể tăng nhanh hơn \(n\), và thứ tự hiệu năng có thể đổi.

Đồ thị thô cho biết thời gian, nhưng phép chuẩn hóa giúp kiểm tra một mô hình tăng trưởng cụ thể.

Ý tưởng là chia thời gian đo cho hàm tăng trưởng đang được kiểm tra:

\[
\boxed{
R_g(n)=\frac{T(n)}{g(n)}.
}
\]

Nếu mô hình gần đúng là:

\[
T(n)\approx c\,g(n),
\]

thì:

\[
R_g(n)\approx c.
\]

Khi đó, đồ thị \(T(n)/g(n)\) theo \(n\) có xu hướng gần nằm ngang trong vùng mà mô hình phù hợp.

Chuẩn hóa không loại bỏ mọi yếu tố gây nhiễu. Nó chỉ làm rõ cách thời gian thay đổi so với một hàm tham chiếu.

## 6. Chuẩn hóa theo \(n\)

Xét:

\[
\boxed{
R_1(n)=\frac{T(n)}n.
}
\]

Đây là thời gian đo trên mỗi phần tử theo mô hình trung bình đơn giản.

Nếu:

\[
T(n)=an+b,
\]

thì:

\[
\frac{T(n)}n=a+\frac bn.
\]

Khi \(n\) tăng, số hạng \(b/n\) giảm về 0 và tỷ số tiến gần \(a\). Đồ thị \(T(n)/n\) vì vậy có thể tiến đến một plateau.

Cách diễn giải:

- Gần nằm ngang: tương thích với tăng trưởng tuyến tính trong vùng đo.
- Tăng đều: có thể có số hạng tăng nhanh hơn \(n\), chẳng hạn \(n\log n\) hoặc \(n^2\).
- Giảm: có thể là thành phần tăng chậm hơn \(n\), hoặc chi phí cố định đang được phân bổ trên nhiều phần tử.

Không nên kết luận \(O(n)\) chỉ vì một vài điểm \(T(n)/n\) gần nhau. Hãy kiểm tra dải kích thước đủ rộng và các yếu tố hệ thống.

## 7. Chuẩn hóa theo \(n\log n\)

Xét:

\[
\boxed{
R_{n\log n}(n)=\frac{T(n)}{n\log n}.
}
\]

Cơ số của logarit không làm thay đổi lớp tiệm cận vì:

\[
\log_b n=\frac{\log_a n}{\log_a b}.
\]

Tuy nhiên, cơ số làm thay đổi hằng số của tỷ số chuẩn hóa. Khi vẽ và so sánh, cần dùng cùng một cơ số, chẳng hạn \(\log_2 n\).

Nếu:

\[
T(n)=a n\log_2 n+b n+c,
\]

thì:

\[
\frac{T(n)}{n\log_2 n}
=
a+\frac{b}{\log_2 n}
+\frac{c}{n\log_2 n}.
\]

Khi \(n\) tăng, hai số hạng sau giảm và tỷ số tiến gần \(a\).

Cách diễn giải:

- Gần nằm ngang: tương thích với \(n\log n\).
- Giảm về gần 0: thời gian có thể tăng chậm hơn \(n\log n\), chẳng hạn tuyến tính.
- Tăng: thời gian có thể có thành phần tăng nhanh hơn \(n\log n\), chẳng hạn bậc hai.

Với \(n=1\), \(\log n=0\) nếu dùng log cơ số bất kỳ, nên tỷ số không xác định. Thực nghiệm chuẩn hóa \(n\log n\) thường bắt đầu từ \(n\geq2\), hoặc dùng một hàm tham chiếu được định nghĩa riêng cho kích thước rất nhỏ.

## 8. Chuẩn hóa theo \(n^2\)

Xét:

\[
\boxed{
R_2(n)=\frac{T(n)}{n^2}.
}
\]

Nếu:

\[
T(n)=an^2+bn+c,
\]

thì:

\[
\frac{T(n)}{n^2}
=
a+\frac bn+\frac{c}{n^2}.
\]

Khi \(n\) tăng, hai số hạng bậc thấp giảm về 0 và tỷ số tiến gần \(a\).

Cách diễn giải:

- Gần nằm ngang: tương thích với tăng trưởng bậc hai.
- Giảm về 0: thời gian có thể tăng chậm hơn \(n^2\).
- Tăng: có thể có thành phần tăng nhanh hơn \(n^2\), hoặc hệ thống đã chuyển sang chế độ khác.

Tỷ số \(T(n)/n^2\) giảm không đủ để phân biệt tuyến tính với \(n\log n\). Muốn phân biệt, cần xem thêm các tỷ số chuẩn hóa khác và tốc độ tăng khi nhân đôi kích thước.

## 9. Bảng diễn giải ba phép chuẩn hóa

Bảng sau giả sử thời gian có dạng gần \(c g(n)\), với \(c>0\), và bỏ qua nhiễu đo:

| Mô hình thời gian | \(T(n)/n\) | \(T(n)/(n\log n)\) | \(T(n)/n^2\) |
|---|---|---|---|
| \(T(n)\sim an\) | Tiến gần \(a\) | Giảm về 0 | Giảm về 0 |
| \(T(n)\sim an\log n\) | Tăng như \(\log n\) | Tiến gần \(a\) | Giảm về 0 |
| \(T(n)\sim an^2\) | Tăng như \(n\) | Tăng như \(n/\log n\) | Tiến gần \(a\) |

Bảng này gợi ý một quy trình:

1. Vẽ cả ba tỷ số trên cùng dãy kích thước.
2. Tìm tỷ số nào ổn định hơn khi \(n\) tăng.
3. Kiểm tra xem tỷ số còn lại có xu hướng phù hợp với mô hình dự đoán không.
4. Xem đồ thị thô để bảo đảm kết quả vẫn có ý nghĩa về thời gian thực tế.

Không nên chỉ chọn đường phẳng nhất trong một đoạn rất ngắn. Nhiễu, hằng số và vùng kích thước chưa đủ lớn có thể làm nhiều mô hình trông giống nhau.

## 10. Ví dụ số liệu: thời gian gần \(n\log n\)

Giả sử thời gian được mô hình hóa bằng:

\[
T(n)=2n\log_2 n+15n+1000
\]

với đơn vị thời gian là micro giây. Đây là dữ liệu giả lập để minh họa phép chuẩn hóa, không phải kết quả đo từ một máy cụ thể.

| \(n\) | \(\log_2 n\) | \(T(n)\) (µs) | \(T(n)/n\) | \(T(n)/(n\log_2 n)\) | \(T(n)/n^2\) |
|---:|---:|---:|---:|---:|---:|
| 1.024 | 10 | 36.840 | 35,977 | 3,598 | 0,03513 |
| 2.048 | 11 | 76.776 | 37,488 | 3,408 | 0,01830 |
| 4.096 | 12 | 160.744 | 39,244 | 3,270 | 0,009581 |
| 8.192 | 13 | 336.872 | 41,122 | 3,163 | 0,005020 |
| 16.384 | 14 | 705.512 | 43,061 | 3,076 | 0,002628 |

Quan sát:

- \(T(n)/n\) tăng chậm.
- \(T(n)/(n\log_2 n)\) giảm dần về gần 2.
- \(T(n)/n^2\) giảm rõ rệt.

Mô hình được tạo từ số hạng chính \(2n\log_2 n\), cộng số hạng tuyến tính và hằng số. Khi \(n\) tăng, ảnh hưởng tương đối của \(15n+1000\) giảm so với \(n\log n\), nên tỷ số chuẩn hóa theo \(n\log n\) tiến gần 2.

Ví dụ này cho thấy plateau có thể chưa xuất hiện rõ ở kích thước vừa. Tỷ số đang giảm nhưng đã tiến về một hằng số.

## 11. Cách đọc đồ thị chuẩn hóa

Khi vẽ đồ thị chuẩn hóa, trục ngang vẫn là \(n\), còn trục dọc là tỷ số đã chia.

Nên đặt tên trục rõ ràng:

- \(T(n)/n\), đơn vị µs/phần tử.
- \(T(n)/(n\log_2 n)\), đơn vị µs/(phần tử · \(\log_2 n\)).
- \(T(n)/n^2\), đơn vị µs/phần tử².

Không nên gọi tất cả các tỷ số là “thời gian trung bình” nếu không giải thích mẫu số. Chúng là các đại lượng đã chuẩn hóa để kiểm tra một giả thuyết tăng trưởng.

Nếu vẽ cả ba đường trên cùng một trục tung, thang đo có thể khiến một số đường khó nhìn. Có thể dùng ba biểu đồ riêng hoặc các panel có cùng trục ngang. Nếu dùng trục tung logarit, phải ghi rõ để người đọc không nhầm độ dốc.

## 12. Tỷ số tăng trưởng khi nhân đôi kích thước

Một cách kiểm tra khác là so sánh:

\[
\boxed{
Q(n)=\frac{T(2n)}{T(n)}.
}
\]

Với các mô hình lý tưởng:

### Tuyến tính

Nếu \(T(n)=cn\):

\[
Q(n)=\frac{2cn}{cn}=2.
\]

### \(n\log n\)

Nếu \(T(n)=cn\log_2 n\):

\[
Q(n)
=
\frac{2n\log_2(2n)}{n\log_2 n}
=
2\left(1+\frac1{\log_2 n}\right).
\]

Tỷ số lớn hơn 2 nhưng tiến gần 2 khi \(n\) tăng.

### Bậc hai

Nếu \(T(n)=cn^2\):

\[
Q(n)=\frac{c(2n)^2}{cn^2}=4.
\]

Tỷ số nhân đôi giúp so sánh xu hướng mà không cần biết hằng số \(c\). Nhưng với dữ liệu thực nghiệm, phải dùng các kích thước đủ gần nhau và điều kiện đo nhất quán.

Nếu \(T(n)\) chứa chi phí khởi tạo lớn, \(Q(n)\) ở kích thước nhỏ có thể thấp hơn tỷ lệ tiệm cận.

## 13. Ước lượng số mũ bằng đồ thị log-log

Với mô hình lũy thừa:

\[
T(n)\approx cn^\alpha,
\]

lấy log hai vế:

\[
\log T(n)\approx\log c+\alpha\log n.
\]

Trên đồ thị log-log, trục ngang là \(\log n\), trục dọc là \(\log T(n)\). Nếu mô hình lũy thừa phù hợp, các điểm có thể gần một đường thẳng với độ dốc \(\alpha\).

Một ước lượng từ hai điểm:

\[
\boxed{
\hat\alpha=
\frac{\log T(n_2)-\log T(n_1)}
{\log n_2-\log n_1}.
}
\]

Nếu chọn \(n_2=2n_1\):

\[
\hat\alpha=\log_2\left(\frac{T(2n)}{T(n)}\right).
\]

Diễn giải gần đúng:

- \(\hat\alpha\approx1\): tương thích với mô hình tuyến tính.
- \(\hat\alpha\approx2\): tương thích với mô hình bậc hai.
- \(\hat\alpha\) nằm giữa 1 và 2: có thể là mô hình khác, hỗn hợp số hạng hoặc vùng chuyển tiếp.

Với \(n\log n\), số mũ hiệu dụng tiến gần 1 nhưng lớn hơn 1 ở kích thước hữu hạn. Vì vậy, không thể chỉ nhìn một độ dốc log-log để phân biệt chắc chắn \(n\) với \(n\log n\).

## 14. \(n\log n\) không phải một lũy thừa cố định

Hàm \(n\log n\) tăng nhanh hơn \(n\), nhưng chậm hơn \(n^{1+\delta}\) với mọi hằng số \(\delta>0\) khi \(n\) đủ lớn.

Trên một khoảng kích thước hẹp, \(n\log n\) có thể trông gần giống \(n^{1.1}\), \(n^{1.2}\) hoặc một hàm lũy thừa khác.

Đây là lý do nên kết hợp:

- Đồ thị log-log để quan sát độ dốc hiệu dụng.
- Tỷ số \(T(n)/n\).
- Tỷ số \(T(n)/(n\log n)\).
- Tỷ số \(T(n)/n^2\).
- Phân tích thuật toán để xác định các phép toán chi phối.

Đồ thị chỉ cung cấp bằng chứng thực nghiệm trong vùng đã đo. Phân tích toán học giải thích vì sao thuật toán có dạng tăng trưởng đó.

## 15. Hằng số và số hạng bậc thấp

Một mô hình thời gian thực tế thường có nhiều thành phần:

\[
T(n)=an^2+bn\log n+cn+d.
\]

Nếu \(a>0\), thành phần \(an^2\) cuối cùng chi phối khi \(n\) đủ lớn. Nhưng ở kích thước vừa, các thành phần \(bn\log n\), \(cn\) và \(d\) có thể đáng kể.

Chuẩn hóa theo \(n^2\):

\[
\frac{T(n)}{n^2}
=
a+b\frac{\log n}{n}+\frac cn+\frac d{n^2}.
\]

Các số hạng sau \(a\) giảm khi \(n\) tăng, nên tỷ số có thể từ từ tiến đến \(a\).

Nếu chỉ đo ở vùng mà \(d\) hoặc \(cn\) chi phối, ta có thể suy luận sai về số hạng chính.

Vì vậy, cần đủ dải kích thước để quan sát phần chuyển từ chi phí cố định sang chi phí phụ thuộc dữ liệu, rồi đến số hạng tiệm cận.

## 16. Vì sao một đường phẳng chưa chứng minh được độ phức tạp?

Nếu \(T(n)/n\) gần phẳng trên các điểm đo, điều đó tương thích với tăng trưởng tuyến tính trong vùng đó. Nó không chứng minh rằng thuật toán là \(O(n)\) cho mọi kích thước và mọi đầu vào.

Có nhiều lý do:

- Dải \(n\) quá hẹp.
- Chi phí bậc cao chưa chi phối.
- Bộ nhớ cache che giấu số lần truy cập.
- Dữ liệu được chọn quá thuận lợi.
- Số phép toán không phụ thuộc chỉ một tham số \(n\).
- Nhiễu đo làm phẳng hoặc làm cong đường.
- Thuật toán có nhiều chế độ thực thi.

Một thuật toán có thể chạy tuyến tính đến một ngưỡng rồi chuyển sang hành vi khác khi dữ liệu vượt bộ nhớ.

Kết luận độ phức tạp phải dựa trên mô hình thuật toán và chứng minh, còn đồ thị giúp kiểm tra xem mô hình có phù hợp với hành vi quan sát hay không.

## 17. So sánh nhiều thuật toán trên cùng đồ thị

Khi so sánh hai thuật toán, cần dùng:

- Cùng đầu vào logic.
- Cùng kích thước.
- Cùng điều kiện máy và runtime.
- Cùng quy tắc warm-up và lặp.
- Cùng vùng đo.
- Cùng cách kiểm tra đầu ra.

Có thể vẽ hai đường \(T_A(n)\) và \(T_B(n)\) trên cùng trục. Nếu thời gian chênh lệch nhiều bậc, dùng trục tung logarit để nhìn cả hai.

Ngoài đồ thị thời gian thô, có thể vẽ speed ratio:

\[
S(n)=\frac{T_A(n)}{T_B(n)}.
\]

Nếu \(S(n)>1\), thuật toán B nhanh hơn A tại kích thước đó. Nếu đường cắt qua 1, có thể tồn tại vùng kích thước mà thứ tự hiệu năng đổi.

Không nên kết luận thuật toán nào “tốt hơn” chỉ từ một kích thước. Một thuật toán có thể có hằng số thấp nhưng tăng trưởng nhanh hơn; thuật toán khác có thể chậm ở đầu vào nhỏ nhưng tốt hơn ở đầu vào lớn.

## 18. Chuẩn hóa không có nghĩa là chia tùy ý

Mẫu số phải xuất phát từ giả thuyết đang kiểm tra.

Nếu nghi ngờ thời gian tuyến tính, xem \(T(n)/n\).

Nếu nghi ngờ \(n\log n\), xem \(T(n)/(n\log n)\).

Nếu nghi ngờ bậc hai, xem \(T(n)/n^2\).

Chia cho một hàm không liên quan có thể tạo ra đường tăng hoặc giảm nhưng không giúp giải thích thuật toán.

Cũng cần giữ đúng định nghĩa \(n\). Nếu mẫu số dùng số cạnh \(E\) nhưng trục ngang dùng số đỉnh \(V\), phải giải thích quan hệ giữa hai biến. Với đồ thị, chuẩn hóa \(T(V,E)\) theo \(V+E\) có thể phù hợp hơn chỉ chia theo \(V\) nếu thuật toán duyệt cả đỉnh và cạnh.

## 19. Đơn vị của tỷ số chuẩn hóa

Giả sử \(T(n)\) đo bằng micro giây và \(n\) là số phần tử:

- \(T(n)/n\) có đơn vị micro giây trên phần tử.
- \(T(n)/(n\log_2 n)\) có đơn vị micro giây trên phần tử nhân logarit.
- \(T(n)/n^2\) có đơn vị micro giây trên bình phương số phần tử theo mô hình chuẩn hóa.

Các tỷ số này không phải đại lượng vật lý phổ quát; chúng là chỉ số thực nghiệm phụ thuộc cách định nghĩa kích thước và đơn vị thời gian.

Khi đổi thời gian từ µs sang ms, mọi tỷ số thời gian cũng đổi theo cùng hệ số. Hình dạng đường không đổi, nhưng giá trị plateau thay đổi.

Khi đổi cơ số logarit, giá trị chuẩn hóa theo \(n\log n\) đổi theo một hằng số. Vì vậy, cần ghi rõ cơ số nếu muốn so sánh hằng số giữa các thí nghiệm.

## 20. Trung bình, trung vị và dải biến động

Một kích thước \(n\) thường được đo nhiều lần:

\[
T_1(n),T_2(n),\ldots,T_r(n).
\]

Có thể dùng trung bình:

\[
\bar T(n)=\frac1r\sum_{i=1}^{r}T_i(n)
\]

hoặc trung vị để giảm ảnh hưởng của một vài lần chạy bất thường.

Nên báo cáo thêm độ phân tán, chẳng hạn:

- Độ lệch chuẩn.
- Khoảng tứ phân vị.
- Phân vị p10 và p90.
- Khoảng tin cậy nếu thiết kế thống kê phù hợp.

Khi chuẩn hóa, hãy chuẩn hóa đại lượng thống kê nhất quán. Ví dụ, nếu dùng trung vị thời gian, dùng trung vị đó để tính cả ba tỷ số.

Không nên chia thời gian trung bình của một thuật toán cho một mẫu số, nhưng lại dùng thời gian nhỏ nhất của thuật toán khác khi so sánh.

## 21. Sai số đo và các điểm bất thường

Một điểm dữ liệu có thể lệch do:

- Tiến trình khác sử dụng CPU.
- CPU thay đổi tần số hoặc nhiệt độ.
- Cache chưa ở trạng thái tương đương.
- Bộ cấp phát bộ nhớ mở rộng vùng heap.
- Hệ điều hành thực hiện tác vụ nền.
- JIT hoặc runtime thực hiện biên dịch đúng trong lần đo.
- I/O bị chậm bất thường.
- Dữ liệu sinh ra không đúng phân bố dự kiến.

Không nên tự động xóa điểm bất thường. Trước hết, kiểm tra log và điều kiện chạy. Nếu loại điểm, phải ghi tiêu chí loại trước hoặc giải thích rõ nguyên nhân.

Một điểm bất thường có thể là nhiễu, nhưng cũng có thể là dấu hiệu của một ngưỡng tài nguyên hoặc trường hợp đầu vào đặc biệt.

## 22. Đồ thị tuyến tính và đồ thị logarit

Đồ thị tuyến tính dùng khoảng cách đều trên trục giá trị. Nó dễ đọc thời gian tuyệt đối và khác biệt ở vùng nhỏ.

Đồ thị logarit dùng khoảng cách theo tỷ lệ. Nó hữu ích khi:

- Kích thước đầu vào trải qua nhiều bậc.
- Thời gian giữa các thuật toán chênh nhau rất lớn.
- Muốn kiểm tra mô hình lũy thừa bằng đồ thị log-log.

Có ba lựa chọn thường gặp:

1. Trục \(x\) tuyến tính, trục \(y\) tuyến tính: thời gian tuyệt đối theo kích thước.
2. Trục \(x\) logarit, trục \(y\) tuyến tính: quan sát thay đổi thời gian theo bậc kích thước.
3. Cả hai trục logarit: kiểm tra gần đúng mô hình \(T(n)=cn^\alpha\).

Không dùng logarit cho giá trị 0 hoặc âm nếu không có phép biến đổi được định nghĩa riêng. Khi dữ liệu có thời gian bằng 0 do độ phân giải đồng hồ, cần tăng thời gian đo hoặc gom nhiều lần chạy thay vì tùy tiện cộng một hằng số không giải thích.

## 23. Dùng đồ thị chuẩn hóa để phát hiện điểm chuyển

Một thuật toán có thể thay đổi hành vi tại một kích thước nhất định.

Ví dụ:

- Khi dữ liệu còn trong cache, \(T(n)/n\) gần ổn định.
- Khi dữ liệu vượt cache, tỷ số tăng.
- Khi dữ liệu vượt RAM, thời gian có thể tăng mạnh do I/O.
- Khi bảng băm phải rehash, một số kích thước có thể có chi phí đột biến.

Một đường chuẩn hóa không nhất thiết phải phẳng trên toàn dải. Có thể xuất hiện:

- Plateau ở vùng nhỏ.
- Tăng trong vùng vượt cache.
- Plateau mới khi hệ thống chuyển sang chế độ ổn định khác.

Khi thấy điểm gãy, hãy đo thêm các kích thước lân cận và ghi lại số lần cache miss, page fault, byte I/O hoặc số lần cấp phát nếu có công cụ.

Không nên ép toàn bộ dữ liệu vào một mô hình duy nhất nếu cơ chế thực thi đã thay đổi.

## 24. Chọn hàm chuẩn hóa cho thuật toán cụ thể

Một số ví dụ:

| Thuật toán hoặc cấu trúc | Mô hình cần kiểm tra | Phép chuẩn hóa gợi ý |
|---|---|---|
| Duyệt mảng một lượt | \(n\) | \(T(n)/n\) |
| Merge sort | \(n\log n\) | \(T(n)/(n\log n)\) |
| Heap sort | \(n\log n\) | \(T(n)/(n\log n)\) |
| Hai vòng lặp lồng nhau trên mọi cặp | \(n^2\) | \(T(n)/n^2\) |
| Nhân ma trận vuông cơ bản | \(n^3\) | \(T(n)/n^3\) |
| BFS với \(V,E\) | \(V+E\) | \(T(V,E)/(V+E)\) |
| Thuật toán theo số bit | \(L\) hoặc hàm của \(L\) | Chuẩn hóa theo mô hình bit phù hợp |

Bảng là gợi ý để kiểm tra giả thuyết, không phải bảo đảm mọi cài đặt có đúng hình dạng đó trên mọi kích thước.

Ví dụ, Merge sort có thêm chi phí cấp phát và truy cập bộ nhớ; tỷ số chuẩn hóa có thể chưa ổn định ở đầu vào nhỏ.

## 25. Ví dụ so sánh ba mô hình giả định

Giả sử có ba thuật toán với thời gian:

\[
T_A(n)=4n,
\]

\[
T_B(n)=0.8n\log_2 n,
\]

\[
T_C(n)=0.0002n^2.
\]

Các hệ số được chọn để minh họa. Ở một số kích thước nhỏ, C có thể nhanh hơn do hệ số rất nhỏ. Nhưng khi \(n\) tăng, thành phần \(n^2\) sẽ tăng nhanh hơn.

Tính các tỷ số:

\[
\frac{T_A(n)}n=4,
\qquad
\frac{T_B(n)}{n\log_2 n}=0.8,
\qquad
\frac{T_C(n)}{n^2}=0.0002.
\]

Ba tỷ số tương ứng đều không đổi trong mô hình lý tưởng. Đây là hình ảnh mục tiêu của một phép chuẩn hóa đúng khi số hạng chính đã chi phối.

Trong thực tế, ta không biết trước hệ số và hàm chính. Ta đo, vẽ các tỷ số, rồi so sánh với phân tích thuật toán.

## 26. Ước lượng bằng hồi quy

Có thể khớp mô hình thời gian với dữ liệu đo.

Ví dụ:

\[
T(n)=a n+b
\]

hoặc:

\[
T(n)=a n\log_2 n+b n+c.
\]

Với mô hình lũy thừa:

\[
T(n)=cn^\alpha,
\]

lấy log để khớp đường thẳng:

\[
\log T(n)=\log c+\alpha\log n.
\]

Hệ số góc ước lượng \(\alpha\).

Hồi quy hữu ích để tóm tắt dữ liệu, nhưng kết quả phụ thuộc mô hình đã chọn. Nếu mô hình thiếu số hạng, sai số khớp có thể tạo ra một số mũ gây hiểu nhầm.

Nên:

- Chọn mô hình dựa trên phân tích thuật toán.
- Dùng nhiều kích thước.
- Kiểm tra phần dư.
- So sánh mô hình trên cùng tập dữ liệu.
- Báo cáo khoảng bất định nếu có.
- Không ngoại suy xa khỏi miền kích thước đã đo mà không có lý do.

## 27. Kiểm tra phần dư của mô hình

Nếu mô hình dự đoán là \(\hat T(n)\), phần dư:

\[
e(n)=T_{\text{measured}}(n)-\hat T(n).
\]

Phần dư có cấu trúc có thể cho thấy mô hình chưa phù hợp.

Ví dụ:

- Phần dư tăng theo \(n\): có thể thiếu số hạng tăng trưởng.
- Phần dư dương đột ngột ở kích thước lớn: có thể có điểm chuyển cache hoặc I/O.
- Phần dư dao động ngẫu nhiên quanh 0: mô hình có thể mô tả dữ liệu tốt hơn trong vùng đo.
- Phần dư có chu kỳ: có thể liên quan đến cấp phát theo block, kích thước trang hoặc chu kỳ bộ nhớ.

Không nên chỉ báo cáo \(R^2\) cao rồi kết luận mô hình đúng. Một mô hình có thể khớp tốt trong khoảng hẹp nhưng ngoại suy rất kém.

## 28. Khi nào nên chuẩn hóa theo hàm khác?

Ba hàm \(n\), \(n\log n\) và \(n^2\) hữu ích cho nhiều thuật toán cơ bản, nhưng không bao phủ mọi mô hình.

Có thể cần kiểm tra:

- \(n^3\) cho một số thuật toán ba vòng lặp.
- \(2^n\) cho vét cạn tập con.
- \(\log n\) cho tìm kiếm nhị phân hoặc thao tác cây cân bằng.
- \(n+m\) cho đồ thị với hai tham số.
- \(nB\) cho thuật toán phụ thuộc số bit hoặc dung lượng.
- \(n^2/w\) cho thuật toán bit-parallel với word size \(w\).

Chọn hàm chuẩn hóa dựa trên giả thuyết về số thao tác hoặc mô hình chi phí, không dựa trên việc đường nào trông đẹp nhất sau khi thử nhiều hàm.

Nếu thử rất nhiều hàm rồi chỉ báo cáo hàm khớp tốt, cần ghi đây là khám phá dữ liệu và xác nhận trên một tập kích thước độc lập.

## 29. Quy trình tạo đồ thị thời gian và đồ thị chuẩn hóa

Một quy trình thực hành:

1. Xác định kích thước \(n\) và các tham số phụ phải giữ cố định.
2. Chọn dãy kích thước trải đủ rộng.
3. Chọn workload và phân bố đầu vào đại diện.
4. Tạo dữ liệu trước vùng đo nếu mục tiêu là đo riêng thuật toán.
5. Chạy warm-up theo quy tắc nhất quán.
6. Đo lặp ở mỗi kích thước.
7. Lưu toàn bộ mẫu thô, không chỉ giá trị trung bình.
8. Tính thống kê đại diện như median hoặc mean.
9. Vẽ \(T(n)\) theo \(n\).
10. Tính \(T(n)/n\), \(T(n)/(n\log_2 n)\) và \(T(n)/n^2\) cho \(n\geq2\).
11. Vẽ từng tỷ số theo cùng trục kích thước.
12. Tính thêm \(T(2n)/T(n)\) nếu có các cặp kích thước.
13. Vẽ log-log nếu đang kiểm tra mô hình lũy thừa.
14. Ghi điểm chuyển, ngoại lệ và điều kiện máy.
15. So sánh với phân tích toán học trước khi đưa ra kết luận.

Một bảng dữ liệu nên giữ các cột: kích thước, số lần lặp, thời gian thô, thống kê đại diện, độ phân tán và các tỷ số chuẩn hóa.

## 30. Mẫu bảng kết quả

Một bảng tối thiểu có thể dùng dạng:

| \(n\) | Số lần chạy | Median \(T(n)\) | \(T(n)/n\) | \(T(n)/(n\log_2 n)\) | \(T(n)/n^2\) |
|---:|---:|---:|---:|---:|---:|
| 1.024 | 15 | ... | ... | ... | ... |
| 2.048 | 15 | ... | ... | ... | ... |
| 4.096 | 15 | ... | ... | ... | ... |
| 8.192 | 15 | ... | ... | ... | ... |
| 16.384 | 15 | ... | ... | ... | ... |

Dấu ba chấm được thay bằng kết quả đo. Không nên điền số liệu giả vào báo cáo thực nghiệm.

Kèm bảng nên ghi:

- CPU, RAM và hệ điều hành.
- Compiler hoặc runtime.
- Phiên bản mã nguồn.
- Seed và bộ sinh dữ liệu.
- Đơn vị thời gian.
- Quy tắc warm-up.
- Phương pháp thống kê.
- Phân bố đầu vào.

## 31. Những lỗi thường gặp

- **Vẽ thời gian chỉ tại một kích thước.** Một điểm không mô tả xu hướng tăng trưởng.
- **Không định nghĩa \(n\).** Số đỉnh, số cạnh, số byte và số phần tử không thể thay thế tùy ý.
- **Chuẩn hóa sai hàm.** Mẫu số phải xuất phát từ giả thuyết độ phức tạp.
- **Quên cơ số logarit.** Cơ số không đổi lớp tiệm cận nhưng làm thay đổi hằng số của tỷ số.
- **Tính \(T(n)/(n\log n)\) tại \(n=1\).** Mẫu số bằng 0; cần loại hoặc định nghĩa riêng điểm này.
- **Coi plateau là chứng minh.** Một dải hữu hạn chỉ cung cấp bằng chứng thực nghiệm.
- **Bỏ qua số hạng bậc thấp.** Chi phí cố định có thể chi phối đầu vào nhỏ.
- **Bỏ qua hằng số.** Hai thuật toán cùng bậc có thể có thời gian rất khác.
- **Dùng một lần chạy.** Nhiễu hệ thống có thể làm sai xu hướng.
- **Chỉ báo cáo thời gian nhỏ nhất.** Giá trị nhỏ nhất không phản ánh biến động thông thường.
- **So sánh dữ liệu khác phân bố.** Khác biệt có thể đến từ workload chứ không phải thuật toán.
- **Ngoại suy quá xa.** Đồ thị trong một vùng không đảm bảo mô hình ở kích thước lớn hơn nhiều.
- **Dùng đồ thị log-log mà không kiểm tra mô hình.** Độ dốc gần thẳng không chứng minh một định luật lũy thừa.
- **Bỏ qua điểm chuyển tài nguyên.** Cache, RAM và I/O có thể tạo nhiều chế độ tăng trưởng.
- **Nhầm phân tích thực nghiệm với chứng minh worst-case.** Một tập đầu vào hữu hạn không bao phủ mọi đầu vào.

## 32. Tự kiểm tra

### Câu 1

Nếu \(T(n)/n\) gần như không đổi trên một dải kích thước rộng, điều đó gợi ý điều gì?

**Đáp án:** Thời gian có thể tăng gần tuyến tính trong vùng đo. Đây là bằng chứng thực nghiệm, không phải chứng minh cận \(O(n)\) cho mọi đầu vào.

### Câu 2

Nếu \(T(n)/(n\log_2 n)\) tiến gần một hằng số dương, mô hình nào phù hợp?

**Đáp án:** Mô hình \(T(n)\) gần \(c n\log n\), với \(c\) là hằng số dương trong vùng tiệm cận được quan sát.

### Câu 3

Với thời gian tuyến tính lý tưởng, \(T(2n)/T(n)\) bằng bao nhiêu?

**Đáp án:** Bằng 2.

### Câu 4

Với thời gian bậc hai lý tưởng, tăng kích thước gấp đôi làm thời gian tăng bao nhiêu lần?

**Đáp án:** Gấp 4 lần.

### Câu 5

Vì sao \(n\log n\) có thể trông giống \(n^{1.1}\) trên một khoảng dữ liệu nhỏ?

**Đáp án:** Trên khoảng hữu hạn, độ dốc hiệu dụng của \(n\log n\) thay đổi chậm và có thể gần một số mũ cố định. Cần nhiều kích thước và phép chuẩn hóa để phân biệt.

### Câu 6

Nếu \(T(n)/n^2\) giảm về 0, có thể kết luận thuật toán tuyến tính không?

**Đáp án:** Không. Kết quả chỉ gợi ý thời gian tăng chậm hơn \(n^2\); cả \(n\) và \(n\log n\) đều có tỷ số chia cho \(n^2\) tiến về 0.

### Câu 7

Vì sao phải giữ cùng workload khi so sánh hai thuật toán?

**Đáp án:** Phân bố, locality và cấu trúc đầu vào ảnh hưởng thời gian. Nếu dữ liệu khác nhau, ta không thể quy mọi khác biệt cho thuật toán.

## Kết luận

Đồ thị \(T(n)\) cho biết thời gian thực tế khi kích thước đầu vào tăng, còn các phép chuẩn hóa giúp kiểm tra giả thuyết về dạng tăng trưởng. \(T(n)/n\) phù hợp để xem xu hướng tuyến tính; \(T(n)/(n\log n)\) kiểm tra mô hình gần \(n\log n\); \(T(n)/n^2\) kiểm tra mô hình bậc hai. Một tỷ số tiến gần hằng số dương là dấu hiệu tương thích với hàm chuẩn hóa tương ứng, nhưng không phải chứng minh độ phức tạp cho mọi đầu vào. Tỷ số \(T(2n)/T(n)\), đồ thị log-log và hồi quy bổ sung góc nhìn về tốc độ tăng. Hằng số, số hạng bậc thấp, nhiễu, cache, RAM và I/O có thể làm đường cong lệch khỏi mô hình lý tưởng. Kết luận đáng tin cậy cần nhiều kích thước, phép đo lặp, workload nhất quán, đồ thị thô và chuẩn hóa, cùng phân tích toán học giải thích cơ chế chi phối.
