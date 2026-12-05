# Chứng minh chi phí khấu hao cho cả chuỗi cập nhật

Một thao tác riêng lẻ trong cấu trúc dữ liệu có thể rất đắt, nhưng nếu thao tác đắt đó chỉ xảy ra sau nhiều thao tác rẻ, thì tổng chi phí của cả chuỗi vẫn có thể nhỏ. Phân tích khấu hao (*amortized analysis*) dùng quan sát này để chứng minh một cận cho **mọi chuỗi thao tác hợp lệ**, thay vì chỉ nhìn chi phí lớn nhất của một thao tác.

Ví dụ, thêm một phần tử vào mảng động thường chỉ ghi vào một ô. Khi mảng đầy, thao tác thêm tiếp theo phải cấp phát mảng lớn hơn và sao chép các phần tử cũ. Lần thêm đó có thể tốn \(\Theta(n)\), nhưng việc tăng gấp đôi dung lượng khiến các lần sao chép lớn ngày càng thưa. Tổng chi phí của \(n\) lần thêm vẫn là \(O(n)\), tức chi phí khấu hao \(O(1)\) trên mỗi lần thêm.

Để chứng minh kết quả như vậy, ta cần xác định chi phí thực tế của từng thao tác, mô tả trạng thái cấu trúc dữ liệu sau thao tác, rồi dùng một trong ba công cụ: phương pháp tổng hợp, phương pháp ghi công và phương pháp thế năng. Mỗi công cụ nhìn cùng một chuỗi cập nhật theo một cách khác nhau, nhưng đều phải kết luận được một bất đẳng thức cho tổng chi phí.

Bài học thuộc chương **Thực hành tổng hợp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, trọng tâm là lập luận định lượng cho chi phí duy trì cấu trúc dữ liệu qua cả chuỗi cập nhật.

Sau bài học, bạn có thể:

- Phân biệt chi phí thực tế, chi phí khấu hao và chi phí trung bình theo xác suất.
- Phát biểu mục tiêu chứng minh tổng chi phí cho mọi chuỗi thao tác.
- Dùng phương pháp tổng hợp để chặn trực tiếp tổng chi phí.
- Dùng phương pháp ghi công để phân bổ chi phí giữa các thao tác.
- Dùng hàm thế năng để theo dõi công việc đã tích lũy trong trạng thái dữ liệu.
- Chứng minh cận khấu hao cho ngăn xếp có thao tác PUSH, POP và MULTIPOP.
- Chứng minh chi phí khấu hao \(O(1)\) cho thao tác thêm vào mảng động tăng gấp đôi dung lượng.
- Phân tích số bit bị lật khi tăng bộ đếm nhị phân.
- Xác định điều kiện ban đầu và tính không âm của thế năng.
- Giải thích vì sao một thao tác riêng lẻ vẫn có thể tốn thời gian tuyến tính.
- Viết một chứng minh đầy đủ cho cả chuỗi cập nhật, với hằng số và giả thiết rõ ràng.

## 1. Bài toán phân tích chi phí của một chuỗi

Xét một cấu trúc dữ liệu bắt đầu ở trạng thái \(D_0\). Thuật toán thực hiện chuỗi \(n\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_n).
\]

Sau thao tác thứ \(i\), cấu trúc ở trạng thái \(D_i\). Gọi:

\[
c_i=c(op_i,D_{i-1})
\]

là chi phí thực tế của thao tác \(op_i\) khi trạng thái trước thao tác là \(D_{i-1}\).

Tổng chi phí thực tế của chuỗi là:

\[
\boxed{C(\sigma)=\sum_{i=1}^{n}c_i.}
\]

Chi phí \(c_i\) có thể đếm số phép toán cơ bản, số lần truy cập bộ nhớ, số phần tử được sao chép hoặc một đơn vị chi phí cụ thể khác. Cần chọn mô hình trước khi chứng minh.

### Chi phí xấu nhất của một thao tác

Một thao tác có thể có cận xấu nhất lớn:

\[
c_i=O(n)
\]

nếu nó phải duyệt hoặc sao chép một cấu trúc chứa \(O(n)\) phần tử. Cận này trả lời câu hỏi: một lần gọi riêng lẻ có thể đắt đến mức nào?

### Chi phí khấu hao của một thao tác

Phân tích khấu hao tìm một cận cho tổng chi phí trên mọi chuỗi hợp lệ có độ dài \(n\):

\[
\boxed{C(\sigma)\le an+b}
\]

với các hằng số \(a,b\) không phụ thuộc chuỗi cụ thể và kích thước \(n\). Khi đó chi phí khấu hao trung bình trên mỗi thao tác không vượt quá:

\[
\frac{C(\sigma)}{n}\le a+\frac bn=O(1).
\]

Đối với các loại thao tác khác nhau, ta có thể gán một chi phí khấu hao riêng cho từng loại, rồi chứng minh tổng các chi phí khấu hao đó chặn tổng chi phí thực tế.

### Lượng từ “mọi chuỗi” rất quan trọng

Một chứng minh khấu hao phải áp dụng cho mọi chuỗi thao tác hợp lệ theo mô hình. Chuỗi có thể gồm nhiều thao tác rẻ, một thao tác đắt, hoặc các thao tác xen kẽ theo cách bất lợi.

Không được chỉ chọn một chuỗi thuận lợi rồi kết luận. Nếu có giới hạn về số lần PUSH, POP, APPEND hoặc loại thao tác khác, giới hạn đó phải xuất phát từ quy tắc của cấu trúc dữ liệu và được dùng rõ trong chứng minh.

## 2. Phân biệt khấu hao, trung bình và kỳ vọng

Ba khái niệm này có thể cùng cho ra một con số dạng \(O(1)\), nhưng ý nghĩa khác nhau.

### Phân tích xấu nhất

Xét thao tác đắt nhất có thể xảy ra:

\[
\max_{D,op}c(op,D).
\]

Nếu một lần mở rộng mảng phải sao chép \(n\) phần tử, chi phí xấu nhất của APPEND có thể là \(\Theta(n)\).

### Phân tích trung bình theo phân phối đầu vào

Giả sử đầu vào hoặc chuỗi thao tác được lấy từ một phân phối xác suất. Ta tính:

\[
\mathbb{E}[C(\sigma)].
\]

Kết quả phụ thuộc phân phối. Nếu phân phối thay đổi, kết quả trung bình có thể thay đổi.

### Phân tích khấu hao

Ta chứng minh một cận tất định cho tổng chi phí của mọi chuỗi hợp lệ:

\[
\forall \sigma,\quad |\sigma|=n
\implies C(\sigma)\le an+b.
\]

Không cần giả định chuỗi được lấy ngẫu nhiên. Một chuỗi do đối thủ lựa chọn vẫn phải thỏa cận nếu nó hợp lệ.

### Bảng phân biệt

| Phương pháp | Đối tượng được xét | Có cần phân phối xác suất? |
|---|---|---|
| Xấu nhất | Một thao tác hoặc một đầu vào bất lợi nhất | Không |
| Trung bình theo đầu vào | Kết quả trung bình trên phân phối đã chọn | Có |
| Khấu hao | Tổng chi phí trên mọi chuỗi thao tác hợp lệ | Không |
| Kỳ vọng của thuật toán ngẫu nhiên | Chi phí trung bình theo bit ngẫu nhiên | Có |

Vì vậy, không nên gọi chi phí khấu hao \(O(1)\) là “mỗi thao tác luôn chạy \(O(1)\)”. Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(n)\); điều được bảo đảm là tổng chi phí trên chuỗi.

## 3. Ba phương pháp chứng minh khấu hao

Có ba cách thường dùng để chứng minh cận cho chuỗi cập nhật.

### Phương pháp tổng hợp (*aggregate method*)

Tính trực tiếp tổng chi phí của \(n\) thao tác:

\[
C(n)=\sum_{i=1}^{n}c_i.
\]

Nếu chứng minh được \(C(n)\le an+b\), thì chi phí khấu hao là \(O(1)\) trên mỗi thao tác.

### Phương pháp ghi công (*accounting method*)

Gán cho mỗi loại thao tác một khoản phí khấu hao. Phí có thể lớn hơn chi phí thực tế ở thao tác hiện tại. Phần dư được giữ dưới dạng **tín dụng** để trả cho các thao tác đắt xảy ra sau này.

Điều kiện quan trọng là số tín dụng trong ngân hàng không được âm ở bất kỳ thời điểm nào.

### Phương pháp thế năng (*potential method*)

Gán cho mỗi trạng thái \(D_i\) một giá trị thế năng \(\Phi(D_i)\), biểu diễn công việc hoặc chi phí đã tích lũy trong cấu trúc. Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa:

\[
\boxed{
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
}
\]

Khi cộng qua cả chuỗi, các số hạng thế năng triệt tiêu theo kiểu tổng lồng nhau. Nếu thế năng cuối không âm, tổng chi phí thực tế được chặn bởi tổng chi phí khấu hao cộng thế năng ban đầu.

Ba phương pháp là ba cách tổ chức cùng một lập luận. Có bài toán dễ đếm tổng trực tiếp; có bài toán dễ hình dung tín dụng; có bài toán cần một hàm thế năng để diễn đạt trạng thái.

## 4. Phương pháp tổng hợp: chứng minh tổng trước

Phương pháp tổng hợp không cần gán phí cho từng thao tác. Ta đếm tổng số đơn vị công việc mà cả chuỗi có thể tạo ra.

Giả sử mỗi thao tác loại A tốn một đơn vị, còn một số thao tác có thể phát sinh thêm chi phí sao chép hoặc xóa phần tử. Ta tìm cách chứng minh mỗi phần tử chỉ có thể bị xử lý đắt một số lần bị chặn.

### Ví dụ nguyên tắc: mỗi phần tử chỉ bị xóa một lần

Nếu một phần tử được đưa vào cấu trúc một lần và sau đó bị loại bỏ tối đa một lần, thì trong chuỗi có \(n\) thao tác, số lần thêm và số lần loại bỏ đều không vượt quá \(n\). Tổng số lần xử lý phần tử theo hai sự kiện đó là \(O(n)\).

Điều này hữu ích với cấu trúc dữ liệu mà thao tác đắt là xóa, chuyển hoặc đánh dấu phần tử đã xử lý.

### Cách viết chứng minh

Một chứng minh tổng hợp rõ ràng nên có các bước:

1. Chọn đơn vị chi phí: phép ghi, phép sao chép, phép so sánh hoặc một thao tác nguyên thủy.
2. Chia tổng chi phí thành các nhóm dễ đếm.
3. Chứng minh số lần xuất hiện của mỗi nhóm bị chặn.
4. Cộng các cận và thu được \(C(n)\le an+b\).
5. Chia cho \(n\) nếu muốn nêu chi phí khấu hao trên mỗi thao tác.

Không cần tính chính xác tổng chi phí nếu một cận trên đủ để chứng minh bậc tiệm cận. Tuy nhiên, phải bảo đảm mỗi thao tác thực tế đều đã được tính vào ít nhất một nhóm.

## 5. Ví dụ tổng hợp: mảng động tăng gấp đôi

Xét mảng động có dung lượng ban đầu là 1. Mỗi thao tác APPEND(x) thêm một phần tử. Nếu mảng đầy, cấp phát vùng nhớ có dung lượng gấp đôi rồi sao chép các phần tử cũ sang vùng mới trước khi ghi phần tử mới.

Giả sử ghi một phần tử hoặc sao chép một phần tử có chi phí 1.

### Chi phí của một lần thêm

- Nếu còn chỗ: chỉ ghi phần tử mới, chi phí 1.
- Nếu mảng dung lượng \(m\) đã đầy: sao chép \(m\) phần tử, sau đó ghi phần tử mới, chi phí \(m+1\).

Vì vậy, một lần APPEND có thể tốn \(\Theta(m)\), tức tuyến tính theo kích thước hiện tại.

### Tổng số phần tử được sao chép

Dung lượng tăng theo:

\[
1,2,4,8,\ldots
\]

Các lần mở rộng trước khi đạt ít nhất \(n\) phần tử sao chép lần lượt:

\[
1+2+4+\cdots+2^j
\]

với \(2^j<n\) (bỏ qua khác biệt hằng số ở lần cuối).

Tổng cấp số nhân:

\[
1+2+4+\cdots+2^j
=2^{j+1}-1
<2n.
\]

Do đó, tổng số lần sao chép nhỏ hơn \(2n\).

### Tổng chi phí của n lần APPEND

Có đúng \(n\) lần ghi phần tử mới. Số lần sao chép nhỏ hơn \(2n\). Vì vậy:

\[
C(n)<n+2n=3n.
\]

Suy ra:

\[
\boxed{C(n)=O(n)}
\]

và chi phí khấu hao của mỗi lần APPEND là:

\[
\boxed{O(1).}
\]

### Điều kết quả này nói và không nói

Kết quả cho biết tổng chi phí của \(n\) lần thêm là tuyến tính. Nó không nói rằng lần thêm làm mảng mở rộng chỉ tốn hằng số. Lần mở rộng ở dung lượng lớn vẫn sao chép nhiều phần tử.

Kết quả cũng phụ thuộc chiến lược tăng dung lượng. Nếu mỗi lần đầy chỉ tăng thêm một ô, tổng số phần tử sao chép có thể là:

\[
1+2+\cdots+(n-1)=\Theta(n^2),
\]

nên chi phí khấu hao của APPEND không còn là \(O(1)\).

## 6. Phương pháp ghi công: dùng tín dụng trả cho chi phí tương lai

Trong phương pháp ghi công, ta thu một khoản phí khấu hao \(\widehat c_i\) cho mỗi thao tác. Phần phí chưa dùng được cất trong ngân hàng tín dụng.

Với từng thao tác:

\[
\text{tín dụng mới}
=
\text{tín dụng cũ}
+\widehat c_i-c_i.
\]

Để chứng minh hợp lệ, cần bảo đảm:

\[
\text{tín dụng sau mỗi thao tác}\ge0.
\]

Khi cộng qua cả chuỗi:

\[
\sum_{i=1}^{n}\widehat c_i
=
\sum_{i=1}^{n}c_i+\text{tín dụng cuối}.
\]

Do tín dụng cuối không âm:

\[
\boxed{
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\widehat c_i.
}
\]

Nếu mỗi thao tác được thu phí không quá một hằng số \(a\), tổng chi phí thực tế không vượt \(an\).

### Tín dụng phải gắn với một chi phí có thể xảy ra

Không thể chỉ nói “để dành một ít tín dụng”. Cần chỉ ra:

- Tín dụng được tạo ra ở thao tác nào.
- Tín dụng được gắn với phần tử hoặc cấu trúc nào.
- Tín dụng được dùng để thanh toán thao tác đắt nào.
- Sau khi dùng, ngân hàng vẫn không âm.

Cách mô tả cụ thể giúp tránh đếm trùng hoặc dùng một tín dụng nhiều lần.

## 7. Ví dụ ghi công: ngăn xếp với PUSH và POP

Xét ngăn xếp hỗ trợ hai thao tác:

- PUSH(x): đưa phần tử x lên đỉnh.
- POP(): loại bỏ phần tử trên đỉnh nếu ngăn xếp không rỗng.

Giả sử mỗi lần thêm hoặc loại bỏ một phần tử có chi phí thực tế 1. Ta thu phí khấu hao như sau:

| Thao tác | Chi phí thực tế | Phí khấu hao | Thay đổi tín dụng |
|---|---:|---:|---:|
| PUSH | 1 | 2 | +1 |
| POP hợp lệ | 1 | 0 | -1 |

Khi PUSH, một đơn vị trả cho thao tác hiện tại và một đơn vị tín dụng được gắn vào phần tử vừa đưa vào ngăn xếp.

Khi POP, tín dụng gắn với phần tử bị loại bỏ trả chi phí loại bỏ phần tử đó.

### Vì sao ngân hàng không âm?

Mỗi phần tử đang có trong ngăn xếp đã được đưa vào bằng một lần PUSH, và lần PUSH đó đã tạo một tín dụng cho phần tử. Phần tử chỉ có thể bị POP khi nó còn trong ngăn xếp, nên tín dụng tương ứng vẫn tồn tại.

Một phần tử bị loại bỏ thì tín dụng của nó được dùng đúng một lần. Không thể dùng tín dụng của một phần tử đã bị loại bỏ để trả cho lần POP khác.

### Tổng chi phí

Mỗi PUSH thu phí 2, mỗi POP thu phí 0. Với chuỗi dài \(n\), tổng phí khấu hao không vượt \(2n\). Do ngân hàng không âm:

\[
C(n)\le2n.
\]

Vì vậy, chi phí khấu hao của mỗi thao tác là \(O(1)\).

Nếu mô hình tính thêm một chi phí hằng số cho việc gọi hàm hoặc kiểm tra ngăn xếp rỗng, ta chỉ cần cộng thêm hằng số đó vào phí của mỗi thao tác; kết luận tiệm cận không thay đổi.

## 8. Ví dụ ghi công: MULTIPOP

Mở rộng ngăn xếp với thao tác MULTIPOP(k): loại bỏ tối đa \(k\) phần tử trên đỉnh, dừng khi đã loại bỏ \(k\) phần tử hoặc ngăn xếp rỗng.

Chi phí thực tế của thao tác này có thể là:

\[
c=\min(k,s)
\]

với \(s\) là số phần tử hiện có, nếu chỉ đếm số phần tử bị loại bỏ.

Ta giữ cách ghi công cũ:

- PUSH thu phí khấu hao 2, trong đó 1 đơn vị trả thao tác và 1 đơn vị gắn vào phần tử.
- POP hoặc mỗi phần tử bị MULTIPOP loại bỏ dùng 1 tín dụng gắn với phần tử đó.

### Vì sao MULTIPOP không phá vỡ cận?

Một lời gọi MULTIPOP(k) có thể loại bỏ nhiều phần tử và có chi phí \(\Theta(k)\). Nhưng mỗi phần tử chỉ được PUSH một lần và chỉ có thể bị loại bỏ một lần.

Nếu một MULTIPOP loại bỏ \(r\) phần tử, nó tiêu \(r\) tín dụng đã được tạo ra bởi \(r\) thao tác PUSH trước đó. Không có phần tử nào bị tính phí loại bỏ lần thứ hai.

Vì vậy, mọi chi phí loại bỏ trong cả chuỗi đều đã được trả bằng tín dụng. Tổng phí khấu hao vẫn chỉ là 2 cho mỗi lần PUSH và 0 cho mỗi phần tử bị loại bỏ.

Nếu tính thêm chi phí hằng số cho mỗi lời gọi MULTIPOP, tổng số lời gọi không vượt \(n\), nên tổng phần chi phí này là \(O(n)\).

### Kết luận

Với chuỗi \(n\) thao tác gồm PUSH, POP và MULTIPOP:

\[
\boxed{C(n)=O(n).}
\]

Do đó, chi phí khấu hao mỗi thao tác là \(O(1)\), dù một lần MULTIPOP riêng lẻ có thể tốn thời gian tuyến tính theo số phần tử bị loại bỏ.

## 9. Phương pháp thế năng: đo công việc tích lũy trong trạng thái

Phương pháp thế năng thay ngân hàng tín dụng bằng một hàm toán học trên trạng thái cấu trúc dữ liệu.

Gọi \(D_i\) là trạng thái sau thao tác thứ \(i\). Chọn một hàm:

\[
\Phi(D_i)\ge0
\]

trên mọi trạng thái có thể đạt tới. Hàm này được gọi là **hàm thế năng**.

Chi phí khấu hao của thao tác thứ \(i\) là:

\[
\boxed{
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
}
\]

Cách hiểu:

- Nếu thao tác tạo ra trạng thái có thế năng cao hơn, một phần chi phí được ghi nhận cho công việc đã tích lũy.
- Nếu thao tác làm thế năng giảm, phần công việc tích lũy được dùng để bù cho chi phí thực tế hiện tại.
- Thế năng không cần trùng với một đại lượng vật lý; nó chỉ cần làm cho chứng minh đúng.

### Tổng lồng nhau

Cộng chi phí khấu hao qua \(n\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{n}\widehat c_i
&=
\sum_{i=1}^{n}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=
\sum_{i=1}^{n}c_i
+\Phi(D_n)-\Phi(D_0).
\end{aligned}
\]

Các thế năng trung gian triệt tiêu:

\[
+\Phi(D_1)-\Phi(D_1),\quad
+\Phi(D_2)-\Phi(D_2),\quad\ldots
\]

Suy ra:

\[
\boxed{
C(n)
=
\sum_{i=1}^{n}\widehat c_i
+\Phi(D_0)-\Phi(D_n).
}
\]

Nếu:

\[
\Phi(D_0)=0,\qquad \Phi(D_n)\ge0,
\]

thì:

\[
\boxed{
C(n)\le\sum_{i=1}^{n}\widehat c_i.
}
\]

Vì thế, nếu mỗi chi phí khấu hao bị chặn trên bởi hằng số \(a\), ta có:

\[
C(n)\le an.
\]

### Trạng thái ban đầu không có thế năng bằng 0

Nếu \(\Phi(D_0)\) là một hằng số không âm, công thức vẫn cho:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i+\Phi(D_0)
\]

vì \(\Phi(D_n)\ge0\). Hạng ban đầu chỉ cộng một hằng số vào cận tổng.

Nếu thế năng cuối có thể âm, lập luận trên không còn tự động đúng. Vì vậy, điều kiện không âm là một phần quan trọng của chứng minh chuẩn.

## 10. Chọn hàm thế năng như thế nào?

Một hàm thế năng hữu ích thường đo lượng công việc tiềm tàng mà cấu trúc dữ liệu đang giữ lại.

Các dấu hiệu có thể dùng:

- Số phần tử đang chờ được xử lý.
- Số bit 1 trong một bộ đếm nhị phân.
- Số phần tử vượt quá một ngưỡng tải.
- Số mục đang nằm trong vùng có thể phải sao chép.
- Khoảng trống hoặc mức sử dụng của một cấu trúc dữ liệu.
- Số lần gộp hoặc tái cấu trúc có thể cần trong tương lai.

Một quy trình chọn hàm thế năng:

1. Xác định thao tác nào có chi phí lớn.
2. Tìm sự kiện trong trạng thái hiện tại khiến thao tác lớn đó có thể xảy ra.
3. Gán thế năng cho sự kiện hoặc công việc đang tích lũy.
4. Tính \(\Delta\Phi=\Phi(D_i)-\Phi(D_{i-1})\) cho từng loại thao tác.
5. Kiểm tra \(\Phi\ge0\) trên mọi trạng thái hợp lệ.
6. Chứng minh chi phí khấu hao \(c_i+\Delta\Phi\) bị chặn.

Không cần hàm thế năng phải là duy nhất. Có thể có nhiều hàm khác nhau cùng chứng minh một cận; hãy chọn hàm làm phép tính ngắn và dễ kiểm tra.

## 11. Ví dụ thế năng: ngăn xếp có MULTIPOP

Với ngăn xếp, chọn:

\[
\boxed{\Phi(D)=\text{số phần tử hiện có trong ngăn xếp}.}
\]

Thế năng không âm vì số phần tử không âm. Ban đầu ngăn xếp rỗng nên \(\Phi(D_0)=0\).

### Thao tác PUSH

PUSH có chi phí thực tế 1. Số phần tử tăng một, nên:

\[
\Delta\Phi=+1.
\]

Chi phí khấu hao:

\[
\widehat c=1+1=2.
\]

### Thao tác POP

Nếu ngăn xếp không rỗng, POP có chi phí thực tế 1 và làm số phần tử giảm một:

\[
\Delta\Phi=-1.
\]

Do đó:

\[
\widehat c=1-1=0.
\]

Nếu POP trên ngăn xếp rỗng có chi phí kiểm tra hằng số, trạng thái không đổi và chi phí khấu hao bằng chính chi phí kiểm tra, vẫn là \(O(1)\).

### Thao tác MULTIPOP

Giả sử thao tác loại bỏ \(r=\min(k,s)\) phần tử, với \(s\) là kích thước ngăn xếp trước thao tác. Chi phí thực tế là \(r\), còn thế năng giảm \(r\):

\[
\Delta\Phi=-r.
\]

Vì vậy:

\[
\widehat c=r-r=0.
\]

Nếu có chi phí gọi hàm hằng số, chi phí khấu hao chỉ tăng thêm hằng số.

### Kết luận

Mỗi thao tác có chi phí khấu hao không vượt quá một hằng số. Với chuỗi \(n\) thao tác:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i
=O(n).
\]

Đây là chứng minh bằng thế năng cho cùng kết quả đã thu được bằng phương pháp ghi công.

## 12. Ví dụ thế năng: mảng động tăng gấp đôi

Xét mảng động có dung lượng \(m\), đang chứa \(n\) phần tử, với \(0\le n\le m\). Khi mảng đầy, thao tác APPEND cấp phát mảng dung lượng \(2m\), sao chép \(m\) phần tử cũ rồi thêm phần tử mới.

Chọn hàm thế năng:

\[
\boxed{
\Phi(D)=\max(0,\,2n-m).
}
\]

Hàm này đo mức đầy của mảng sau khi vượt quá nửa dung lượng. Khi mảng còn thưa, thế năng bằng 0; khi gần đầy, thế năng tăng để dành chi phí cho lần mở rộng.

Thế năng luôn không âm. Với mảng ban đầu dung lượng 1 và rỗng:

\[
\Phi(D_0)=\max(0,0-1)=0.
\]

### Trường hợp 1: APPEND không làm mở rộng

Chi phí thực tế là:

\[
c_i=1.
\]

Dung lượng \(m\) không đổi, kích thước tăng từ \(n\) lên \(n+1\). Do hàm \(\max(0,x)\) tăng không quá mức tăng của đối số:

\[
\Delta\Phi
=
\max(0,2(n+1)-m)-\max(0,2n-m)
\le2.
\]

Vì vậy:

\[
\widehat c_i=c_i+\Delta\Phi\le1+2=3.
\]

### Trường hợp 2: APPEND làm mở rộng

Trước thao tác, mảng đầy:

\[
n=m.
\]

Chi phí thực tế gồm sao chép \(m\) phần tử và ghi phần tử mới:

\[
c_i=m+1.
\]

Sau thao tác, kích thước mới là \(m+1\), dung lượng mới là \(2m\). Thế năng trước và sau:

\[
\Phi(D_{i-1})=2m-m=m,
\]

\[
\Phi(D_i)=\max(0,2(m+1)-2m)=2.
\]

Do đó:

\[
\Delta\Phi=2-m.
\]

Chi phí khấu hao:

\[
\widehat c_i
=(m+1)+(2-m)=3.
\]

### Kết luận

Trong cả hai trường hợp:

\[
\widehat c_i\le3.
\]

Thế năng ban đầu bằng 0 và luôn không âm, nên với \(n\) lần thêm:

\[
\boxed{C(n)\le3n.}
\]

Vì vậy, APPEND có chi phí khấu hao \(O(1)\), mặc dù một lần mở rộng có chi phí thực tế \(\Theta(m)\).

### Vì sao chọn hệ số 2?

Hàm \(2n-m\) được thiết kế để khi mảng đầy, thế năng đủ lớn để bù phần sao chép. Sau khi mở rộng gấp đôi, thế năng giảm mạnh; phần giảm này thanh toán cho chi phí sao chép ở lần thêm hiện tại.

Nếu thay chiến lược tăng dung lượng, hàm thế năng có thể cần thay đổi. Không nên dùng một hàm thế năng chỉ vì nó quen thuộc mà không kiểm tra \(\Delta\Phi\) ở mọi trường hợp.

## 13. Ví dụ thế năng: bộ đếm nhị phân

Xét bộ đếm nhị phân không giới hạn số bit. Mỗi thao tác INCREMENT tăng giá trị bộ đếm thêm 1. Khi tăng, các bit 1 liên tiếp ở cuối được đổi thành 0, rồi bit 0 đầu tiên tiếp theo đổi thành 1.

Chi phí thực tế là số bit bị lật.

Chọn thế năng:

\[
\boxed{\Phi(D)=\text{số bit 1 trong biểu diễn nhị phân}.}
\]

Thế năng không âm và ban đầu bằng 0 nếu bộ đếm bắt đầu tại 0.

### Phân tích một lần tăng

Giả sử cuối bộ đếm có \(k\) bit 1 liên tiếp, rồi đến một bit 0. Khi tăng:

- \(k\) bit 1 bị đổi thành 0.
- Một bit 0 đổi thành 1.

Chi phí thực tế:

\[
c_i=k+1.
\]

Số bit 1 giảm \(k\) rồi tăng 1, nên:

\[
\Delta\Phi=1-k.
\]

Chi phí khấu hao:

\[
\widehat c_i
=(k+1)+(1-k)=2.
\]

### Kết luận

Với \(n\) lần tăng:

\[
C(n)\le2n.
\]

Tổng số bit bị lật là \(O(n)\), dù một lần tăng riêng lẻ có thể lật \(\Theta(\log n)\) bit ở thời điểm bộ đếm có nhiều bit 1 liên tiếp.

Ví dụ này minh họa rõ vai trò của thế năng: các bit 1 được tạo ra trong những lần tăng trước là công việc tiềm tàng có thể phải trả khi các lần tăng sau lật chúng về 0.

## 14. Chọn giữa ba phương pháp

Ba phương pháp có thể áp dụng cho cùng một bài toán. Việc chọn cách nào phụ thuộc vào cách ta nhìn thấy cấu trúc của tổng chi phí.

| Phương pháp | Nên dùng khi | Cần chứng minh |
|---|---|---|
| Tổng hợp | Có thể đếm trực tiếp số lần một sự kiện đắt xảy ra | Tổng số đơn vị công việc là \(O(n)\) |
| Ghi công | Có thể gắn tín dụng với phần tử hoặc công việc cụ thể | Ngân hàng tín dụng không âm |
| Thế năng | Trạng thái có một đại lượng tích lũy tự nhiên | Thế năng không âm và chi phí khấu hao bị chặn |

### Một bài toán, nhiều chứng minh

Với ngăn xếp có MULTIPOP:

- Tổng hợp: mỗi phần tử được đẩy vào và lấy ra tối đa một lần.
- Ghi công: mỗi PUSH để lại một tín dụng để trả lần loại bỏ.
- Thế năng: số phần tử trong ngăn xếp là thế năng.

Ba chứng minh cùng cho tổng chi phí \(O(n)\), nhưng mỗi cách làm nổi bật một khía cạnh khác nhau.

### Khi phương pháp tổng hợp khó dùng

Nếu chi phí thao tác phụ thuộc phức tạp vào trạng thái, hoặc một thao tác thay đổi nhiều loại tài nguyên, việc đếm trực tiếp có thể rối. Hàm thế năng có thể gom các hiệu ứng đó vào một số hạng \(\Delta\Phi\).

### Khi phương pháp thế năng khó chọn

Nếu chưa tìm được đại lượng trạng thái tự nhiên, phương pháp ghi công có thể dễ giải thích hơn. Ta có thể gắn tín dụng trực tiếp vào từng phần tử, nút hoặc mục dữ liệu.

## 15. Mẫu chứng minh khấu hao hoàn chỉnh

Một chứng minh có thể được trình bày theo mẫu sau.

### Phần A: mô hình chi phí

- Định nghĩa trạng thái \(D_i\).
- Định nghĩa chi phí thực tế \(c_i\).
- Nêu chuỗi có \(n\) thao tác hợp lệ.
- Nêu rõ chi phí nào được tính và chi phí nào bỏ qua.

### Phần B: chọn phương pháp

Với tổng hợp, xác định nhóm chi phí và đếm số lần.

Với ghi công, xác định phí khấu hao và cách lưu tín dụng.

Với thế năng, định nghĩa \(\Phi(D)\) và kiểm tra miền giá trị.

### Phần C: chứng minh cận từng bước

- Nếu dùng tổng hợp: chứng minh từng nhóm chi phí bị chặn.
- Nếu dùng ghi công: chứng minh ngân hàng không âm sau mọi thao tác.
- Nếu dùng thế năng: chứng minh \(\widehat c_i\le a\) cho mọi loại thao tác.

### Phần D: cộng qua chuỗi

Với phương pháp thế năng:

\[
\begin{aligned}
C(n)
&=\sum_{i=1}^{n}c_i\\
&=\sum_{i=1}^{n}\widehat c_i
+\Phi(D_0)-\Phi(D_n)\\
&\le an+\Phi(D_0).
\end{aligned}
\]

Với phương pháp ghi công:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i\le an.
\]

Với phương pháp tổng hợp, dùng cận đã chứng minh trực tiếp:

\[
C(n)\le an+b.
\]

### Phần E: kết luận đúng phạm vi

Nêu rõ:

- Tổng chi phí là \(O(n)\).
- Chi phí khấu hao mỗi thao tác là \(O(1)\).
- Một thao tác riêng lẻ có thể có cận xấu nhất lớn hơn.
- Kết luận áp dụng cho mọi chuỗi thao tác hợp lệ trong mô hình đã nêu.

## 16. Những lỗi thường gặp khi chứng minh khấu hao

**Nhầm khấu hao với trung bình xác suất.** Khấu hao không cần giả định chuỗi thao tác ngẫu nhiên.

**Chỉ xét thao tác đắt nhất.** Một thao tác có thể đắt nhưng xảy ra đủ thưa để tổng chi phí vẫn tuyến tính.

**Chia tổng chi phí cho n mà chưa chứng minh cận tổng.** Cần chứng minh \(C(n)\le an+b\) trước khi kết luận chi phí khấu hao \(O(1)\).

**Dùng tín dụng âm.** Trong phương pháp ghi công, tín dụng chưa được tạo không thể dùng để trả chi phí hiện tại.

**Không gắn tín dụng với phần tử cụ thể.** Nếu một tín dụng được dùng nhiều lần, phép phân bổ không hợp lệ.

**Chọn thế năng có thể âm.** Nếu \(\Phi(D_n)\) có thể âm không bị chặn, không thể bỏ số hạng cuối một cách tùy tiện.

**Quên thế năng ban đầu.** Nếu \(\Phi(D_0)\ne0\), phải giữ số hạng này trong cận tổng.

**Tính sai dấu của \(\Delta\Phi\).** Chi phí khấu hao là \(c_i+\Phi(D_i)-\Phi(D_{i-1})\). Thế năng giảm tạo ra phần bù cho chi phí thực tế.

**Chỉ chứng minh một trường hợp thao tác.** Mọi loại thao tác và mọi trường hợp biên phải được xét.

**Bỏ chi phí khởi tạo hoặc gọi hàm.** Nếu chúng có chi phí hằng số mỗi lần, có thể cộng vào cận; nếu không hằng số, phải phân tích riêng.

**Cho rằng \(O(1)\) khấu hao nghĩa là độ trễ xấu nhất \(O(1)\).** Mảng động vẫn có lần mở rộng tuyến tính; MULTIPOP vẫn có thể loại bỏ nhiều phần tử trong một lời gọi.

**Dùng một hàm thế năng mà không kiểm tra trạng thái hợp lệ.** Cần chứng minh hàm không âm trên mọi trạng thái có thể đạt tới, không chỉ trên vài ví dụ.

## 17. Bài tập tự kiểm tra

### Bài 1 — Mục tiêu của phân tích khấu hao

Cần chứng minh điều gì để kết luận một chuỗi \(n\) thao tác có chi phí khấu hao \(O(1)\) mỗi thao tác?

**Đáp án:** Chứng minh tổng chi phí thực tế của mọi chuỗi hợp lệ có độ dài \(n\) bị chặn bởi \(an+b\), với \(a,b\) là hằng số.

### Bài 2 — Phân biệt kỳ vọng

Một thuật toán có chi phí trung bình \(O(1)\) khi đầu vào được lấy đều ngẫu nhiên. Điều đó có tự động chứng minh chi phí khấu hao \(O(1)\) không?

**Đáp án:** Không. Phân tích trung bình phụ thuộc phân phối; phân tích khấu hao cần cận tổng cho mọi chuỗi hợp lệ.

### Bài 3 — Tổng chi phí mảng động

Dung lượng mảng tăng theo lũy thừa của 2. Tổng số phần tử được sao chép trong \(n\) lần APPEND có bậc nào?

**Đáp án:** Tổng cấp số nhân \(1+2+4+\cdots\) nhỏ hơn \(2n\), nên là \(O(n)\).

### Bài 4 — Chi phí khấu hao của APPEND

Nếu tổng chi phí \(n\) lần thêm nhỏ hơn \(3n\), cận khấu hao mỗi lần thêm là bao nhiêu?

**Đáp án:** Nhỏ hơn 3 theo mô hình chi phí đã chọn, do đó \(O(1)\).

### Bài 5 — Ghi công cho ngăn xếp

Vì sao có thể thu phí khấu hao 2 cho PUSH và 0 cho POP?

**Đáp án:** Một đơn vị trả thao tác PUSH, đơn vị còn lại được gắn vào phần tử và trả chi phí khi phần tử đó bị POP.

### Bài 6 — MULTIPOP

Một phần tử được PUSH một lần và bị loại bỏ tối đa một lần. Điều này giúp chứng minh tổng số lần loại bỏ như thế nào?

**Đáp án:** Tổng số phần tử bị loại bỏ không vượt tổng số phần tử đã được thêm, nên không vượt số lần PUSH, tối đa \(n\).

### Bài 7 — Công thức thế năng

Viết công thức chi phí khấu hao theo thế năng.

**Đáp án:**

\[
\widehat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

### Bài 8 — Tổng lồng nhau

Nếu \(\Phi(D_0)=0\), \(\Phi(D_n)\ge0\) và mỗi \(\widehat c_i\le4\), cận tổng chi phí là gì?

**Đáp án:**

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i\le4n.
\]

### Bài 9 — Bộ đếm nhị phân

Một lần tăng có \(k\) bit 1 liên tiếp ở cuối. Chi phí thực tế và thay đổi thế năng là bao nhiêu nếu thế năng bằng số bit 1?

**Đáp án:** Chi phí thực tế \(k+1\), thay đổi thế năng \(1-k\), nên chi phí khấu hao bằng 2.

### Bài 10 — Cận xấu nhất và khấu hao

Một lần MULTIPOP xóa \(r\) phần tử có chi phí \(\Theta(r)\). Điều này có mâu thuẫn với cận khấu hao \(O(1)\) không?

**Đáp án:** Không. Cận khấu hao nói về tổng chi phí của cả chuỗi; mỗi phần tử chỉ có thể được xóa sau khi đã được thêm và tối đa một lần.

## 18. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách chứng minh chi phí khấu hao cho cả chuỗi cập nhật khi có thể:

- Viết tổng chi phí thực tế \(C(n)=\sum_i c_i\).
- Phân biệt cận xấu nhất, trung bình theo xác suất và khấu hao.
- Chứng minh cận tổng cho mọi chuỗi thao tác hợp lệ.
- Dùng tổng cấp số nhân để phân tích mảng động tăng gấp đôi.
- Gán tín dụng và chứng minh ngân hàng không âm trong phương pháp ghi công.
- Dùng một tín dụng cho đúng một chi phí tương lai.
- Chọn hàm thế năng không âm trên các trạng thái hợp lệ.
- Tính đúng dấu của thay đổi thế năng.
- Triển khai phép cộng lồng nhau để thu cận tổng.
- Chứng minh chi phí khấu hao của PUSH, POP và MULTIPOP.
- Chứng minh tổng số bit bị lật của bộ đếm nhị phân là tuyến tính theo số lần tăng.
- Phát biểu rõ rằng cận khấu hao không phải cận độ trễ xấu nhất của từng thao tác.

Phân tích khấu hao chuyển trọng tâm từ một thao tác riêng lẻ sang toàn bộ chuỗi cập nhật. Hãy xác định chi phí thực tế, tìm cách đếm hoặc lưu lại công việc đã tích lũy, rồi chứng minh tổng chi phí không vượt quá một hàm tuyến tính theo số thao tác. Khi các giả thiết và trạng thái được nêu rõ, cận khấu hao trở thành một chứng minh chặt chẽ cho chi phí duy trì cấu trúc dữ liệu, kể cả khi thỉnh thoảng có thao tác rất đắt.
