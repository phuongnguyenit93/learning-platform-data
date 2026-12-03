# Tỉ số cạnh tranh và hằng số cộng trong phát biểu bảo đảm

Khi đánh giá một thuật toán trực tuyến, ta so sánh chi phí của nó với nghiệm tối ưu ngoại tuyến trên cùng chuỗi yêu cầu. Một phát biểu bảo đảm thường có dạng:

\[
\mathrm{ALG}(\sigma)\leq c\,\mathrm{OPT}(\sigma)+\beta
\]

cho bài toán cực tiểu. Ở đây \(c\) là hệ số cạnh tranh, còn \(\beta\) là hằng số cộng không phụ thuộc vào chuỗi đầu vào \(\sigma\).

Hằng số cộng giúp mô tả chính xác chi phí khởi tạo, giai đoạn đầu hoặc sai khác hữu hạn giữa trạng thái ban đầu của hai chiến lược. Khi chi phí tối ưu lớn, phần cộng này trở nên nhỏ so với \(\mathrm{OPT}\); với chuỗi ngắn hoặc chi phí tối ưu nhỏ, nó có thể ảnh hưởng đáng kể đến tỷ số quan sát được.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Phân tích trực tuyến**. Nội dung giải thích tỉ số cạnh tranh thuần, bảo đảm có hằng số cộng cho bài toán cực tiểu và cực đại, cách diễn giải \(\beta\), cùng ví dụ về chi phí khởi tạo và thuật toán LRU trong bài toán thay trang.

## 1. So sánh online với offline trên cùng đầu vào

Gọi \(\sigma=(r_1,r_2,\ldots,r_n)\) là chuỗi yêu cầu.

- \(\mathrm{ALG}(\sigma)\) là tổng chi phí của thuật toán trực tuyến khi xử lý \(\sigma\).
- \(\mathrm{OPT}(\sigma)\) là chi phí nhỏ nhất mà một chiến lược ngoại tuyến hợp lệ có thể đạt được trên chính chuỗi đó.

Online phải quyết định khi yêu cầu đến và không biết toàn bộ tương lai. Offline biết trước toàn bộ chuỗi, nhưng vẫn phải tuân thủ cùng quy tắc vận hành, giới hạn tài nguyên, trạng thái ban đầu và hàm chi phí.

Với bài toán cực tiểu, chi phí càng thấp càng tốt. Vì OPT là nghiệm tối ưu nên:

\[
\mathrm{OPT}(\sigma)\leq\mathrm{ALG}(\sigma)
\]

Một bảo đảm cạnh tranh định lượng mức chi phí tăng thêm do online thiếu thông tin tương lai.

## 2. Tỉ số cạnh tranh thuần

Khi \(\mathrm{OPT}(\sigma)>0\), tỉ số chi phí trên một chuỗi là:

\[
R(\sigma)=
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\]

Tỉ số cạnh tranh thuần (strict competitive ratio) của thuật toán cho bài toán cực tiểu thường được định nghĩa:

\[
\mathrm{CR}(\mathrm{ALG})
=
\sup_{\sigma:\mathrm{OPT}(\sigma)>0}
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\]

Nếu \(\mathrm{CR}(\mathrm{ALG})\leq c\), ta có:

\[
\mathrm{ALG}(\sigma)\leq c\,\mathrm{OPT}(\sigma)
\]

cho mọi chuỗi có OPT dương.

Hệ số \(c\geq1\) đo mức chi phí tệ nhất của online so với offline. Chẳng hạn, \(c=2\) nghĩa là online không tốn quá hai lần chi phí tối ưu trên bất kỳ chuỗi hợp lệ nào trong mô hình đã nêu.

### Vấn đề với chuỗi ngắn và OPT bằng 0

Tỉ số thuần không được xác định khi \(\mathrm{OPT}(\sigma)=0\). Ngay cả khi OPT dương, một khoản chi phí cố định cũng có thể làm tỷ số của chuỗi ngắn lớn hơn nhiều so với tỷ số trên chuỗi dài.

Ví dụ, nếu:

\[
\mathrm{ALG}(\sigma)=\mathrm{OPT}(\sigma)+10
\]

thì khi OPT bằng 5, tỷ số là 3; khi OPT bằng 1.000, tỷ số chỉ còn 1,01. Phần chi phí cố định có ảnh hưởng lớn khi mẫu số nhỏ.

Đây là lý do nhiều định lý trực tuyến dùng một hằng số cộng bên cạnh hệ số nhân.

## 3. Bảo đảm có hằng số cộng cho bài toán cực tiểu

Một thuật toán được gọi là \(c\)-competitive với hằng số cộng \(\beta\) nếu tồn tại \(\beta\geq0\), không phụ thuộc vào chuỗi yêu cầu, sao cho:

\[
\boxed{
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\beta
}
\]

với mọi chuỗi hợp lệ \(\sigma\).

Trong phát biểu này:

- \(c\geq1\) là hệ số nhân.
- \(\beta\geq0\) là hằng số cộng.
- \(\mathrm{ALG}\) và \(\mathrm{OPT}\) được tính trên cùng chuỗi và cùng mô hình.
- \(\beta\) không được tăng theo độ dài chuỗi hoặc nội dung chuỗi.

Với một bài toán có tham số cố định, chẳng hạn cache có dung lượng \(k\), \(\beta\) có thể phụ thuộc vào \(k\), thuật toán và trạng thái khởi tạo. Điều cần thiết là khi \(k\) đã cố định, \(\beta\) không phụ thuộc vào chuỗi \(\sigma\).

### Cách đọc phát biểu

Nếu:

\[
\mathrm{ALG}(\sigma)\leq3\,\mathrm{OPT}(\sigma)+20
\]

thì online tốn không quá ba lần OPT cộng thêm 20 đơn vị chi phí. Không được diễn giải thành online luôn tốn không quá ba lần OPT, vì số hạng 20 vẫn có thể đáng kể với chuỗi ngắn.

Nếu \(\mathrm{OPT}(\sigma)=0\), bất đẳng thức yêu cầu:

\[
\mathrm{ALG}(\sigma)\leq\beta
\]

Do đó hằng số cộng cũng đặt ra một giới hạn hữu hạn cho chi phí online trên các chuỗi mà offline không phải trả chi phí.

## 4. Bảo đảm tương ứng cho bài toán cực đại

Với bài toán cực đại, giá trị càng lớn càng tốt. Vì OPT là giá trị tốt nhất nên:

\[
\mathrm{ALG}(\sigma)\leq\mathrm{OPT}(\sigma)
\]

Một quy ước thường dùng cho bảo đảm có hằng số cộng là:

\[
\boxed{
\mathrm{ALG}(\sigma)
\geq
\frac{\mathrm{OPT}(\sigma)}{c}-\beta
}
\]

với \(c\geq1\), \(\beta\geq0\).

Khi \(\mathrm{ALG}(\sigma)>0\), tỉ số thuần cho bài toán cực đại có thể viết:

\[
\mathrm{CR}_{\max}(\mathrm{ALG})
=
\sup_{\sigma:\mathrm{ALG}(\sigma)>0}
\frac{\mathrm{OPT}(\sigma)}{\mathrm{ALG}(\sigma)}
\]

Nếu không có hằng số cộng, bảo đảm hệ số \(c\) tương đương với \(\mathrm{ALG}(\sigma)\geq\mathrm{OPT}(\sigma)/c\).

Hệ số \(c\) giới hạn phần giá trị online thu được so với offline; \(\beta\) biểu diễn một khoản thiếu hụt cố định. Khi \(\mathrm{OPT}\) lớn, phần thiếu hụt \(\beta\) trở nên nhỏ so với giá trị tối ưu.

Một số tài liệu viết dạng tương đương:

\[
\mathrm{OPT}(\sigma)
\leq
c\,\mathrm{ALG}(\sigma)+\gamma
\]

Hai dạng có cùng tinh thần nhưng hằng số cộng thay đổi theo cách biến đổi đại số. Từ bất đẳng thức thứ nhất, nhân hai vế với \(c\) cho:

\[
\mathrm{OPT}(\sigma)
\leq
c\,\mathrm{ALG}(\sigma)+c\beta
\]

Vì vậy nếu dùng dạng thứ hai, có thể chọn \(\gamma=c\beta\). Khi đọc một định lý, cần giữ đúng quy ước của tác giả.

## 5. Ý nghĩa toán học của hằng số cộng

Xét bảo đảm cực tiểu:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\beta
\]

Với \(\mathrm{OPT}(\sigma)>0\), chia hai vế cho OPT:

\[
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\leq
c+\frac{\beta}{\mathrm{OPT}(\sigma)}
\]

Công thức cho thấy hai vùng hành vi:

- Khi OPT nhỏ, \(\beta/\mathrm{OPT}\) có thể lớn và ảnh hưởng đáng kể đến tỷ số.
- Khi OPT lớn, \(\beta/\mathrm{OPT}\) tiến về 0, nên tỷ số tiến gần giới hạn \(c\).

Cụ thể, nếu \(\mathrm{OPT}(\sigma)\geq T>0\), thì:

\[
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\leq
c+\frac{\beta}{T}
\]

Đây là cách chuyển một bảo đảm có hằng số cộng thành giới hạn tỷ số trên nhóm chuỗi có chi phí tối ưu ít nhất \(T\).

Với bài toán cực đại, từ:

\[
\mathrm{ALG}(\sigma)
\geq
\frac{\mathrm{OPT}(\sigma)}{c}-\beta
\]

ta có:

\[
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\geq
\frac1c-\frac{\beta}{\mathrm{OPT}(\sigma)}
\]

khi OPT dương. Khi OPT tăng lớn, tỷ lệ giá trị online đạt được tiến gần mức \(1/c\) từ phía dưới.

## 6. Hằng số cộng phải độc lập với chuỗi

Một số \(\beta\) chỉ là hằng số cộng hợp lệ nếu nó được chọn trước và áp dụng cho mọi chuỗi thuộc mô hình.

Ví dụ, phát biểu:

\[
\mathrm{ALG}(\sigma)
\leq
2\,\mathrm{OPT}(\sigma)+15
\]

là một bảo đảm có hằng số cộng nếu 15 không thay đổi theo \(\sigma\).

Ngược lại:

\[
\mathrm{ALG}(\sigma)
\leq
2\,\mathrm{OPT}(\sigma)+|\sigma|
\]

không phải bảo đảm với hằng số cộng độc lập chuỗi, vì \(|\sigma|\) là độ dài chuỗi và có thể tăng tùy ý.

Tương tự, không thể gọi \(n/10\) là hằng số cộng nếu \(n\) là kích thước đầu vào đang tăng. Việc một đại lượng không thay đổi trong một lần chạy cụ thể không làm nó trở thành hằng số của định lý.

Khi một tham số như dung lượng cache \(k\) được cố định, một biểu thức \(\beta(k)\) có thể là hằng số đối với chuỗi yêu cầu. Nếu bài toán nghiên cứu đồng thời cả \(k\) và độ dài chuỗi, phải nêu rõ sự phụ thuộc này.

## 7. Ví dụ: chi phí khởi tạo cố định

Xét một mô hình trong đó thuật toán trực tuyến phải trả một khoản khởi tạo cố định 10 đơn vị. Sau bước khởi tạo, chi phí xử lý còn lại bằng chi phí tối ưu ngoại tuyến trên cùng workload.

Khi đó:

\[
\mathrm{ALG}(\sigma)
=
\mathrm{OPT}(\sigma)+10
\]

Suy ra:

\[
\mathrm{ALG}(\sigma)
\leq
1\cdot\mathrm{OPT}(\sigma)+10
\]

Thuật toán có bảo đảm với \(c=1\) và \(\beta=10\).

| OPT | ALG = OPT + 10 | Tỷ số ALG/OPT |
|---:|---:|---:|
| 1 | 11 | 11 |
| 5 | 15 | 3 |
| 20 | 30 | 1,5 |
| 100 | 110 | 1,1 |
| 1.000 | 1.010 | 1,01 |

Nếu chỉ nhìn tỷ số trên các chuỗi ngắn, thuật toán có thể có vẻ kém. Phát biểu có hằng số cộng cho biết phần chênh lệch cố định đến từ khởi tạo; khi workload lớn, chi phí tương đối tiến gần mức tối ưu.

Ví dụ này minh họa ý nghĩa của dạng bất đẳng thức, không giả định mọi thuật toán trực tuyến đều có thể đạt chính xác OPT sau khi khởi tạo.

## 8. Ví dụ thuật toán: LRU trong bài toán thay trang

Xét bài toán paging với cache có dung lượng \(k\). Mỗi yêu cầu là một trang; nếu trang không có trong cache, hệ thống phải nạp trang và phát sinh một page fault. Mục tiêu là tối thiểu hóa tổng số page fault.

- LRU (Least Recently Used) loại trang ít được sử dụng gần đây nhất.
- OPT là chiến lược ngoại tuyến biết trước chuỗi và loại trang có lần sử dụng tiếp theo xa nhất.

Trong mô hình paging chuẩn, với cùng cache ban đầu và chi phí một đơn vị cho mỗi page fault, LRU thỏa một bảo đảm dạng:

\[
\boxed{
\mathrm{LRU}(\sigma)
\leq
k\,\mathrm{OPT}(\sigma)+k
}
\]

Đây là bảo đảm \(k\)-competitive với hằng số cộng \(k\) khi dung lượng cache \(k\) được cố định.

### Phân tích theo pha

Chia chuỗi yêu cầu thành các pha tối đa, mỗi pha chứa không quá \(k\) trang phân biệt. Một pha kết thúc khi yêu cầu tiếp theo làm số trang phân biệt vượt quá \(k\).

Gọi \(p\) là số pha:

1. Trong một pha, LRU có thể phát sinh nhiều nhất \(k\) page fault, vì pha chỉ có tối đa \(k\) trang phân biệt.
2. Lập luận chuẩn theo pha cho thấy OPT phải phát sinh ít nhất \(p-1\) page fault trên toàn chuỗi. Tại mỗi ranh giới pha, pha sau bắt đầu bằng một trang không xuất hiện trong pha trước. Nếu OPT không giữ được trang đó thì yêu cầu đầu tiên của pha sau gây fault; nếu OPT đã giữ nó, dung lượng cache buộc chiến lược phải thay thế các trang cần cho pha trước và chịu các fault tương ứng khi những trang bị thiếu được yêu cầu. Có thể quy các fault cần thiết này cho \(p-1\) ranh giới pha mà không tính một fault hai lần.
3. Vì vậy \(\mathrm{OPT}(\sigma)\geq p-1\), hay \(p\leq\mathrm{OPT}(\sigma)+1\).
4. Kết hợp với \(\mathrm{LRU}(\sigma)\leq kp\):

\[
\begin{aligned}
\mathrm{LRU}(\sigma)
&\leq kp\\
&\leq k(\mathrm{OPT}(\sigma)+1)\\
&=k\,\mathrm{OPT}(\sigma)+k
\end{aligned}
\]

Số hạng cộng \(k\) bao phủ phần chi phí của pha đầu tiên, nơi không thể dùng cùng lập luận so sánh với một pha trước đó.

Bảo đảm này là worst-case trên mọi chuỗi yêu cầu của mô hình paging đã nêu. Nó không nói LRU luôn tốn gần \(k\) lần OPT trên workload thực tế; nhiều chuỗi có tỷ số nhỏ hơn đáng kể.

## 9. Phân biệt hệ số nhân và hằng số cộng

Trong:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\beta
\]

hai tham số có vai trò khác nhau.

| Thành phần | Ý nghĩa | Có thể phụ thuộc vào |
|---|---|---|
| \(c\) | Mức nhân chi phí tối ưu | Thuật toán, mô hình, tham số cố định |
| \(\beta\) | Phần chi phí cố định được cộng thêm | Thuật toán, trạng thái ban đầu, tham số cố định |
| \(\mathrm{OPT}(\sigma)\) | Chi phí tối ưu cho chuỗi hiện tại | Chính chuỗi \(\sigma\) |

Khi so sánh hai thuật toán, không nên chỉ nhìn \(c\). Một thuật toán có \(c\) nhỏ nhưng \(\beta\) lớn có thể kém hơn trên chuỗi ngắn. Thuật toán có \(c\) lớn hơn nhưng \(\beta\) nhỏ có thể có kết quả tốt hơn trên một vùng kích thước nhất định.

Ví dụ, so sánh hai bảo đảm:

\[
\mathrm{ALG}_1\leq1{,}5\,\mathrm{OPT}+100
\]

\[
\mathrm{ALG}_2\leq2\,\mathrm{OPT}+5
\]

Nếu OPT nhỏ, số hạng 100 có thể làm bảo đảm thứ nhất yếu hơn. Khi OPT rất lớn, hệ số 1,5 có lợi hơn. Muốn biết ngưỡng giao nhau, giải:

\[
1{,}5\,OPT+100=2\,OPT+5
\]

suy ra \(OPT=190\). Trên mức đó, cận thứ nhất nhỏ hơn; dưới mức đó, cận thứ hai nhỏ hơn.

Đây là phép so sánh hai cận bảo đảm, không nhất thiết dự đoán chính xác chi phí thực tế của hai thuật toán.

## 10. Bảo đảm kỳ vọng cho thuật toán trực tuyến ngẫu nhiên

Nếu thuật toán online sử dụng ngẫu nhiên, chi phí là biến ngẫu nhiên. Khi đó có thể phát biểu bảo đảm theo kỳ vọng:

\[
\mathbb{E}[\mathrm{ALG}(\sigma,R)]
\leq
c\,\mathrm{OPT}(\sigma)+\beta
\]

cho bài toán cực tiểu.

Trong đó:

- \(\sigma\) là chuỗi yêu cầu được cố định.
- \(R\) là các lựa chọn ngẫu nhiên nội bộ của thuật toán.
- Kỳ vọng được lấy theo \(R\).
- OPT biết toàn bộ \(\sigma\), nhưng chịu cùng mô hình tài nguyên và chi phí.

Đây thường là bảo đảm trước đối thủ oblivious: đối thủ chọn chuỗi mà không quan sát các kết quả ngẫu nhiên nội bộ. Nếu đối thủ có thể quan sát lựa chọn ngẫu nhiên rồi điều chỉnh yêu cầu tiếp theo, phải nêu mô hình đối thủ thích nghi và chứng minh riêng.

Với bài toán cực đại, dạng kỳ vọng tương ứng là:

\[
\mathbb{E}[\mathrm{ALG}(\sigma,R)]
\geq
\frac{\mathrm{OPT}(\sigma)}{c}-\beta
\]

Bảo đảm theo kỳ vọng không đồng nghĩa với việc mọi lần chạy đều thỏa cùng bất đẳng thức. Nếu muốn bảo đảm với xác suất cao, cần thêm một phát biểu xác suất riêng.

## 11. Hằng số cộng và trạng thái ban đầu

Chi phí của thuật toán trực tuyến có thể phụ thuộc vào trạng thái khởi tạo:

- Cache ban đầu rỗng hay đã chứa một số trang.
- Hàng đợi đã có phần tử hay chưa.
- Kết nối mạng đã thiết lập hay cần khởi tạo.
- Cấu trúc dữ liệu đã được xây dựng hay phải tạo mới.

Khi so sánh với OPT, phải quy định trạng thái ban đầu của cả hai chiến lược. Nếu trạng thái khác nhau, phần chênh lệch khởi tạo có thể cần được tính vào \(\beta\), nhưng không được bỏ qua tùy tiện.

Một hằng số cộng hợp lệ có thể bao phủ:

- Chi phí khởi tạo cố định.
- Một số bước đầu chưa đạt trạng thái ổn định.
- Chênh lệch hữu hạn do điều kiện biên.
- Chi phí của pha đầu trong một phân tích theo pha.

Nó không thể bao phủ một khoản chi phí tăng tuyến tính theo độ dài chuỗi nếu định lý yêu cầu \(\beta\) độc lập với chuỗi.

## 12. Cách chứng minh một bảo đảm có hằng số cộng

Để chứng minh:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\beta
\]

có thể thực hiện theo các bước:

1. **Xác định mô hình:** yêu cầu, hành động hợp lệ, tài nguyên, trạng thái ban đầu và hàm chi phí.
2. **Định nghĩa ALG và OPT:** cả hai phải được tính trên cùng chuỗi.
3. **Chọn đại lượng trung gian:** số pha, số lần đổi trạng thái, số lần nạp trang hoặc số thao tác.
4. **Chặn chi phí online:** chứng minh \(\mathrm{ALG}(\sigma)\leq f(\sigma)\).
5. **Chặn chi phí offline:** chứng minh \(f(\sigma)\leq c\,\mathrm{OPT}(\sigma)+\beta\).
6. **Kiểm tra hằng số:** xác nhận \(\beta\) không phụ thuộc vào chuỗi hoặc độ dài chuỗi.
7. **Xử lý trường hợp biên:** chuỗi rỗng, OPT bằng 0, trạng thái ban đầu và chuỗi ngắn.
8. **Nêu rõ phạm vi:** bảo đảm xác định, kỳ vọng hay xác suất cao; đối thủ oblivious hay thích nghi.

Nếu chứng minh chỉ cho thấy \(\beta=O(k)\) nhưng \(k\) là tham số đầu vào đang tăng, không thể gọi đó là hằng số tuyệt đối theo mọi tham số. Cần ghi rõ bảo đảm là với \(k\) cố định hay là một họ bảo đảm phụ thuộc \(k\).

## 13. Những cách phát biểu dễ gây nhầm lẫn

- **Nói “c-competitive” nhưng bỏ qua quy ước:** một số tài liệu ngầm cho phép hằng số cộng, số khác dùng strict ratio. Hãy viết bất đẳng thức đầy đủ.
- **Gọi \(\beta\) là hằng số nhưng để nó phụ thuộc \(|\sigma|\):** khi đó nó không độc lập với chuỗi.
- **So sánh hai trạng thái ban đầu khác nhau:** chi phí khởi tạo có thể làm kết quả sai lệch.
- **Bỏ qua trường hợp OPT bằng 0:** tỷ số thuần không xác định, còn bất đẳng thức có hằng số cộng vẫn có ý nghĩa.
- **Nhầm hệ số nhân với phần trăm sai số:** \(c=2\) không có nghĩa là cộng thêm hai đơn vị.
- **Dùng cùng công thức cho cực tiểu và cực đại:** hướng bất đẳng thức phải phù hợp với mục tiêu.
- **Cho rằng \(\beta\) không quan trọng:** trên chuỗi ngắn, nó có thể chi phối toàn bộ cận.
- **Cho rằng hằng số cộng có thể hấp thụ mọi chi phí:** nó chỉ bao phủ phần bị chặn độc lập với chuỗi.
- **Nhầm bảo đảm kỳ vọng với bảo đảm từng lần chạy:** phải nêu rõ biến ngẫu nhiên và đối thủ.
- **Suy ra hiệu năng thực tế chỉ từ \(c,\beta\):** đây là bảo đảm worst-case; benchmark vẫn cần đo workload thực.

## 14. Tự kiểm tra

**Câu 1.** Bảo đảm có hằng số cộng cho bài toán cực tiểu thường có dạng nào?

Đáp án:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\beta
\]

**Câu 2.** Hằng số \(\beta\) có được phụ thuộc vào độ dài chuỗi yêu cầu không?

Đáp án: không. Nó có thể phụ thuộc vào thuật toán và tham số cố định của mô hình, nhưng phải độc lập với chuỗi đang xét.

**Câu 3.** Vì sao strict competitive ratio có thể đánh giá bất lợi một khoản khởi tạo cố định?

Đáp án: vì khi OPT nhỏ, tỷ số \(\mathrm{ALG}/\mathrm{OPT}\) có thể lớn dù phần chênh lệch chỉ là một hằng số.

**Câu 4.** Nếu \(\mathrm{ALG}\leq2\,\mathrm{OPT}+8\) và OPT bằng 20, cận trên cho ALG là bao nhiêu?

Đáp án: \(2\cdot20+8=48\).

**Câu 5.** Nếu \(\mathrm{OPT}\geq100\), từ bảo đảm \(\mathrm{ALG}\leq2\,\mathrm{OPT}+8\) suy ra tỷ số ALG/OPT không vượt quá bao nhiêu?

Đáp án:

\[
2+\frac8{100}=2{,}08
\]

**Câu 6.** Bảo đảm có hằng số cộng cho bài toán cực đại theo quy ước trong bài là gì?

Đáp án:

\[
\mathrm{ALG}(\sigma)
\geq
\frac{\mathrm{OPT}(\sigma)}{c}-\beta
\]

**Câu 7.** Trong mô hình paging, bảo đảm LRU được trình bày là gì?

Đáp án:

\[
\mathrm{LRU}(\sigma)
\leq
k\,\mathrm{OPT}(\sigma)+k
\]

với cache có dung lượng cố định \(k\).

**Câu 8.** Với thuật toán trực tuyến ngẫu nhiên, cần nêu thêm điều gì trong phát biểu bảo đảm?

Đáp án: kỳ vọng được lấy theo ngẫu nhiên nội bộ nào và mô hình đối thủ đang dùng.

## 15. Kết nối với phân tích thuật toán

Tỉ số cạnh tranh mô tả mức chi phí của thuật toán trực tuyến so với nghiệm tối ưu ngoại tuyến. Hằng số cộng bổ sung một phần chi phí hữu hạn, chẳng hạn khởi tạo hoặc giai đoạn đầu, để bảo đảm phản ánh đúng cả chuỗi ngắn và chuỗi dài.

Khi đọc hoặc chứng minh một kết quả cạnh tranh, hãy kiểm tra đầy đủ hệ số \(c\), hằng số \(\beta\), hướng bất đẳng thức, trạng thái ban đầu và phạm vi chuỗi. Viết rõ dạng \(\mathrm{ALG}\leq c\,\mathrm{OPT}+\beta\) hoặc dạng tương ứng cho cực đại giúp phân biệt bảo đảm thuần với bảo đảm tiệm cận, đồng thời tránh nhầm một hằng số cố định với chi phí tăng theo kích thước đầu vào.
