# Phương pháp tổng hợp và chặn tổng chi phí

*Chương: Phân tích khấu hao*

Trong một chuỗi thao tác trên cấu trúc dữ liệu, có thao tác rất rẻ nhưng cũng có thao tác thỉnh thoảng phải làm nhiều việc. Ví dụ, thêm một phần tử vào cuối mảng động thường chỉ cần ghi một ô; nhưng khi mảng đầy, thao tác thêm phải cấp phát vùng nhớ mới và sao chép nhiều phần tử. Nếu chỉ lấy chi phí xấu nhất của một thao tác rồi nhân với số thao tác, ta có thể đánh giá quá cao chi phí của cả chuỗi.

**Phương pháp tổng hợp** (aggregate method) phân tích trực tiếp tổng chi phí của một chuỗi gồm \(m\) thao tác. Ta chứng minh rằng với mọi chuỗi hợp lệ có độ dài \(m\), tổng chi phí không vượt một hàm \(T(m)\). Khi đó, chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\boxed{\hat c=\frac{T(m)}{m}.}
\]

Nếu \(T(m)=O(m)\), chi phí khấu hao là \(O(1)\) cho mỗi thao tác, ngay cả khi một số thao tác riêng lẻ có thể tốn \(O(m)\). Bảo đảm này đúng cho mọi chuỗi thao tác hợp lệ trong mô hình đã phân tích, không cần giả định đầu vào ngẫu nhiên.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Phương pháp tổng hợp là công cụ để đánh giá chi phí của cả chuỗi thao tác thay vì chỉ nhìn vào một thao tác riêng lẻ.

## 1. Chi phí của một chuỗi thao tác

Giả sử một cấu trúc dữ liệu bắt đầu ở trạng thái xác định và nhận một chuỗi gồm \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác \(op_i\), đo theo một mô hình chi phí đã chọn. Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Chi phí từng thao tác có thể khác nhau. Có thao tác chỉ đọc hoặc ghi một số ô; có thao tác phải dịch chuyển, sao chép hoặc tái cấu trúc nhiều phần tử.

Với phương pháp tổng hợp, ta tìm một hàm \(T(m)\) sao cho:

\[
\boxed{
C(\sigma)\le T(m)
\quad\text{với mọi chuỗi hợp lệ }\sigma
\text{ có độ dài }m.
}
\]

Sau đó, chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\hat c_m=\frac{T(m)}m.
\]

Nếu \(T(m)=am+b\), với \(a,b\) là hằng số không âm, thì:

\[
\hat c_m\le a+\frac bm=O(1).
\]

Đây là kết luận về trung bình trên chuỗi trong trường hợp xấu nhất, không phải kết luận rằng từng thao tác đều tốn \(O(1)\).

## 2. Quy trình áp dụng phương pháp tổng hợp

Một chứng minh bằng phương pháp tổng hợp thường gồm bốn bước:

1. **Chọn mô hình chi phí.** Xác định thao tác cơ bản nào được tính là một đơn vị: so sánh, ghi phần tử, dịch chuyển, cấp phát hay một phép toán khác.
2. **Xét chuỗi tùy ý.** Không chọn riêng một chuỗi thuận lợi; lấy một chuỗi bất kỳ gồm \(m\) thao tác hợp lệ.
3. **Đếm tổng số công việc.** Dùng bất biến, giới hạn số lần xảy ra sự kiện đắt hoặc một tổng hữu hạn để chặn tổng chi phí.
4. **Chia cho số thao tác.** Từ \(C(\sigma)\le T(m)\), suy ra chi phí khấu hao không vượt \(T(m)/m\).

Điểm khó nhất thường là bước thứ ba. Ta cần tìm một đại lượng mà mỗi công việc đắt chỉ có thể xảy ra sau khi đã tích lũy đủ điều kiện, hoặc mỗi phần tử chỉ có thể bị xử lý đắt một số lần hữu hạn.

## 3. Chi phí khấu hao không phải chi phí của từng lần chạy

Giả sử có \(m\) thao tác và tổng chi phí luôn không vượt \(3m+5\). Khi đó:

\[
\hat c_m\le\frac{3m+5}{m}=3+\frac5m.
\]

Chi phí khấu hao bị chặn bởi một hằng số. Tuy nhiên, một thao tác riêng lẻ trong chuỗi vẫn có thể tốn hàng trăm hoặc hàng nghìn đơn vị. Những thao tác rẻ trước đó đã tạo điều kiện để tổng chi phí không tăng quá nhanh.

Ví dụ, một lần mở rộng mảng có thể sao chép \(n\) phần tử, nên riêng lần đó tốn \(\Theta(n)\). Nhưng nếu dung lượng được nhân đôi sau mỗi lần đầy, các lần sao chép trong cả chuỗi có tổng chi phí tuyến tính theo số phần tử được thêm.

Không nên viết “mỗi thao tác có chi phí thực tế \(O(1)\)” khi chứng minh chỉ cho thấy chi phí khấu hao \(O(1)\). Cách diễn đạt chính xác là: **tổng chi phí của mọi chuỗi \(m\) thao tác là \(O(m)\), do đó chi phí khấu hao mỗi thao tác là \(O(1)\)**.

## 4. Ví dụ 1: ngăn xếp với Push, Pop và MultiPop

Xét ngăn xếp (stack) hỗ trợ ba thao tác:

- **Push(x):** thêm phần tử \(x\) lên đỉnh.
- **Pop():** lấy và xóa phần tử ở đỉnh nếu ngăn xếp không rỗng.
- **MultiPop(k):** lấy tối đa \(k\) phần tử ở đỉnh; dừng khi đã lấy đủ \(k\) phần tử hoặc ngăn xếp rỗng.

Chi phí của Push và Pop là hằng số. Chi phí MultiPop phụ thuộc số phần tử thực sự bị lấy ra:

\[
c_{\mathrm{MultiPop}}=\min(k,s),
\]

trong đó \(s\) là kích thước ngăn xếp trước thao tác.

Một lần MultiPop có thể tốn \(\Theta(n)\) nếu ngăn xếp đang có \(n\) phần tử. Vì vậy, cận xấu nhất của một thao tác riêng lẻ là tuyến tính.

### 4.1. Đếm tổng số lần lấy phần tử

Giả sử ngăn xếp ban đầu rỗng và ta thực hiện một chuỗi \(m\) thao tác bất kỳ.

Gọi:

- \(P\) là số thao tác Push.
- \(R\) là tổng số phần tử thực sự bị lấy ra bởi Pop và MultiPop.

Mỗi phần tử được Push chỉ có thể bị lấy ra tối đa một lần. Không có thao tác nào tự tạo thêm phần tử trong ngăn xếp ngoài Push. Do đó:

\[
R\le P.
\]

Vì mỗi Push là một thao tác trong chuỗi:

\[
P\le m.
\]

Suy ra:

\[
\boxed{R\le m.}
\]

### 4.2. Chặn tổng chi phí

Nếu tính một lượng công việc hằng số cho mỗi lần gọi thao tác, cộng thêm một đơn vị cho mỗi phần tử được thêm hoặc lấy ra, tổng chi phí có dạng:

\[
C(\sigma)\le a m+bP+dR
\]

với \(a,b,d\) là các hằng số phụ thuộc mô hình chi phí.

Do \(P\le m\) và \(R\le P\le m\):

\[
C(\sigma)\le(a+b+d)m=O(m).
\]

Vì thế:

\[
\boxed{\hat c=O(1).}
\]

Một lần MultiPop có thể tốn tuyến tính, nhưng toàn bộ chuỗi vẫn có tổng chi phí tuyến tính vì mỗi phần tử chỉ được thêm một lần và lấy ra tối đa một lần.

### 4.3. Ví dụ cụ thể

Xét chuỗi:

~~~text
Push(A)
Push(B)
Push(C)
MultiPop(2)
Push(D)
Pop()
~~~

Diễn biến:

| Thao tác | Nội dung ngăn xếp sau thao tác | Số phần tử bị lấy |
|---|---|---:|
| Push(A) | [A] | 0 |
| Push(B) | [A, B] | 0 |
| Push(C) | [A, B, C] | 0 |
| MultiPop(2) | [A] | 2 |
| Push(D) | [A, D] | 0 |
| Pop() | [A] | 1 |

Có 4 lần Push và tổng cộng 3 phần tử bị lấy. Không thể có nhiều hơn 4 lần lấy trong bất kỳ chuỗi nào bắt đầu từ ngăn xếp rỗng với 4 lần Push.

### 4.4. Nếu ngăn xếp ban đầu không rỗng

Nếu ban đầu có \(s_0\) phần tử, số lần lấy có thể bao gồm các phần tử có sẵn:

\[
R\le s_0+P.
\]

Vì vậy tổng chi phí bị chặn bởi \(O(m+s_0)\). Nếu \(s_0\) là hằng số hoặc ta tính riêng chi phí xây dựng trạng thái ban đầu, chi phí khấu hao theo chuỗi thao tác vẫn là \(O(1)\).

## 5. Ví dụ 2: bộ đếm nhị phân

Xét một bộ đếm nhị phân bắt đầu từ 0. Mỗi thao tác Increment tăng giá trị bộ đếm thêm 1.

Một lần tăng có thể làm đổi nhiều bit. Ví dụ:

| Giá trị trước | Giá trị sau | Các bit đổi |
|---|---|---:|
| 0000 | 0001 | 1 |
| 0001 | 0010 | 2 |
| 0010 | 0011 | 1 |
| 0011 | 0100 | 3 |
| 0100 | 0101 | 1 |
| 0101 | 0110 | 2 |
| 0110 | 0111 | 1 |
| 0111 | 1000 | 4 |

Một lần Increment riêng lẻ có thể đổi \(\Theta(b)\) bit với bộ đếm \(b\) bit, chẳng hạn khi giá trị kết thúc bằng một dãy dài các bit 1.

Ta sẽ chứng minh tổng số lần lật bit qua \(m\) lần Increment chỉ là \(O(m)\).

### 5.1. Tần suất lật của từng bit

Đánh số bit từ 0 ở vị trí thấp nhất. Bit 0 đổi sau mỗi lần tăng, nên nó lật \(m\) lần.

Bit 1 chỉ lật sau mỗi 2 lần tăng, nên nó lật không quá:

\[
\left\lfloor\frac m2\right\rfloor
\]

lần.

Tổng quát, bit \(j\) chỉ lật sau mỗi \(2^j\) lần tăng. Vì bộ đếm bắt đầu từ 0 và xét \(m\) lần tăng không tràn phạm vi biểu diễn, số lần lật bit \(j\) là:

\[
F_j=\left\lfloor\frac{m}{2^j}\right\rfloor.
\]

### 5.2. Cộng số lần lật của mọi bit

Tổng số lần lật bit là:

\[
\begin{aligned}
F
&=\sum_{j=0}^{b-1}\left\lfloor\frac{m}{2^j}\right\rfloor\\
&\le\sum_{j=0}^{\infty}\frac{m}{2^j}\\
&=m\sum_{j=0}^{\infty}\left(\frac12\right)^j\\
&=2m.
\end{aligned}
\]

Do đó:

\[
F<2m
\]

với tổng hữu hạn các bit đang xét, và tổng chi phí lật bit là \(O(m)\). Nếu mỗi lần gọi Increment còn có một lượng công việc cố định, tổng chi phí vẫn là \(O(m)\).

Suy ra chi phí khấu hao của một lần Increment là:

\[
\boxed{\hat c=O(1).}
\]

### 5.3. Trực giác

Bit thấp lật thường xuyên nhưng mỗi lần chỉ tốn một đơn vị. Bit cao lật rất ít. Một lần tăng có thể phải lật nhiều bit cùng lúc, nhưng các sự kiện đắt như vậy thưa dần theo cấp số nhân.

Phương pháp tổng hợp tận dụng chính tần suất này: đếm từng loại công việc trên toàn bộ chuỗi thay vì lấy số bit tối đa của một lần tăng rồi nhân với \(m\).

## 6. Ví dụ 3: mảng động tăng dung lượng gấp đôi

Một mảng động (dynamic array) duy trì:

- Dung lượng \(capacity\): số ô đã cấp phát.
- Kích thước \(size\): số phần tử đang lưu.

Khi thêm phần tử và mảng còn chỗ, ta ghi phần tử vào ô kế tiếp. Khi mảng đầy, ta cấp phát một vùng mới có dung lượng gấp đôi, sao chép các phần tử cũ rồi thêm phần tử mới.

Giả sử dung lượng bắt đầu từ 1 và tăng theo dãy:

\[
1,2,4,8,16,\ldots
\]

Một lần Append khi chưa đầy tốn \(O(1)\). Một lần Append làm mảng đầy có thể phải sao chép tất cả phần tử hiện tại, nên riêng thao tác đó tốn \(O(n)\).

### 6.1. Tổng số phần tử được sao chép

Giả sử thực hiện \(m\) lần Append từ mảng rỗng. Các lần mở rộng sao chép số phần tử lần lượt:

\[
1,2,4,8,\ldots,2^q
\]

với \(2^q<m\) ở lần mở rộng cuối cùng có sao chép.

Tổng số phần tử được sao chép không vượt:

\[
1+2+4+\cdots+2^q=2^{q+1}-1<2m.
\]

Vì vậy tổng chi phí sao chép là \(O(m)\).

### 6.2. Cộng chi phí ghi phần tử mới

Mỗi lần Append còn ghi phần tử mới đúng một lần. Có \(m\) lần Append, nên phần ghi mới tốn \(O(m)\).

Tổng chi phí:

\[
C(m)\le 2m+m+O(1)=O(m).
\]

Do đó:

\[
\boxed{\hat c_{\mathrm{Append}}=O(1).}
\]

Một lần Append kích hoạt mở rộng vẫn có thể tốn \(O(m)\), nhưng chi phí khấu hao của chuỗi Append là hằng số.

### 6.3. Vì sao nhân đôi quan trọng?

Nếu dung lượng chỉ tăng thêm một ô mỗi khi đầy, lần thêm thứ \(i\) có thể phải sao chép \(i-1\) phần tử. Tổng chi phí sao chép:

\[
0+1+2+\cdots+(m-1)=\Theta(m^2).
\]

Chi phí khấu hao khi đó là \(\Theta(m)\), không còn hằng số. Chính sách tăng dung lượng theo cấp số nhân làm số lần mở rộng ít hơn và tổng số phần tử bị sao chép tuyến tính.

## 7. Một khuôn mẫu chứng minh bằng cách đếm sự kiện

Ba ví dụ trên có cùng cấu trúc:

1. Xác định loại thao tác đắt hoặc công việc tốn thời gian.
2. Tìm một sự kiện hoặc tài nguyên cần có trước khi thao tác đắt xảy ra.
3. Chứng minh mỗi sự kiện/tài nguyên chỉ có thể bị tiêu thụ một số lần hữu hạn.
4. Đếm tổng số sự kiện có thể xảy ra trong \(m\) thao tác.

Ví dụ:

| Cấu trúc | Công việc đắt | Đại lượng dùng để chặn |
|---|---|---|
| Stack | Lấy nhiều phần tử trong MultiPop | Mỗi phần tử đã Push chỉ bị lấy tối đa một lần |
| Bộ đếm nhị phân | Lật bit cao | Bit \(j\) chỉ lật mỗi \(2^j\) lần tăng |
| Mảng động | Sao chép khi mở rộng | Tổng kích thước các mảng cũ là cấp số nhân |

Nếu tổng số công việc đắt là \(O(m)\), và mỗi thao tác còn có phần công việc cơ sở \(O(1)\), tổng chi phí cả chuỗi là \(O(m)\).

## 8. Chặn tổng chi phí bằng cách phân loại thao tác

Một cách khác là chia thao tác thành hai nhóm:

- **Thao tác rẻ:** chi phí không vượt \(a\).
- **Thao tác đắt:** chi phí có thể lớn, nhưng số lần xảy ra hoặc tổng chi phí của chúng bị chặn.

Giả sử có tối đa \(m\) thao tác rẻ, mỗi thao tác tốn \(O(1)\). Nếu tổng chi phí của mọi thao tác đắt cũng không vượt \(O(m)\), thì:

\[
C(m)=O(m)+O(m)=O(m).
\]

Do đó chi phí khấu hao là \(O(1)\).

Không nhất thiết phải đếm số lần thao tác đắt nếu chi phí của chúng khác nhau. Có thể chặn trực tiếp tổng kích thước dữ liệu được sao chép, tổng số bit lật hoặc tổng số phần tử bị loại bỏ.

## 9. Phương pháp tổng hợp với nhiều loại thao tác

Một chuỗi có thể gồm nhiều loại thao tác với chi phí khác nhau. Gọi \(m_i\) là số lần thao tác loại \(i\) xuất hiện, và \(C_i\) là tổng chi phí của các thao tác loại đó. Khi đó:

\[
C(\sigma)=\sum_i C_i.
\]

Ta có thể tìm cận riêng:

\[
C_i\le f_i(m_1,m_2,\ldots).
\]

Sau đó cộng lại:

\[
C(\sigma)\le\sum_i f_i(m_1,m_2,\ldots).
\]

Ví dụ với Stack, số lần lấy phần tử bị chặn bởi số lần Push. Ta không cần biết chính xác số lần Pop hay MultiPop; chỉ cần dùng quan hệ giữa tổng số phần tử được thêm và tổng số phần tử được lấy.

Với cấu trúc dữ liệu có thao tác truy vấn và cập nhật, có thể đếm riêng số lần thay đổi cấu trúc, số lần tái xây dựng và số lần truy vấn. Điều quan trọng là các cận phải cùng áp dụng cho một chuỗi thao tác hợp lệ.

## 10. Phương pháp tổng hợp không yêu cầu chi phí từng thao tác bằng nhau

Giả sử chi phí thực tế của một chuỗi là:

\[
1,1,1,1,100,1,1,1,1,1.
\]

Tổng chi phí là 109 cho 10 thao tác. Chi phí trung bình trên chuỗi là 10,9. Một thao tác tốn 100, nhưng điều đó không làm sai một cận tổng tuyến tính.

Nếu trong chuỗi dài hơn, các thao tác đắt xuất hiện ngày càng thưa và tổng chi phí của chúng vẫn bị chặn tuyến tính, chi phí khấu hao tiếp tục là hằng số.

Phân tích khấu hao hữu ích khi một cấu trúc dữ liệu có trạng thái tích lũy: các thao tác rẻ làm thay đổi trạng thái để chuẩn bị cho một thao tác đắt trong tương lai, hoặc một thao tác đắt tiêu thụ công việc đã tích lũy từ nhiều thao tác trước.

## 11. Phân biệt tổng chi phí, chi phí trung bình và chi phí kỳ vọng

Ba khái niệm này trả lời các câu hỏi khác nhau:

| Khái niệm | Đại lượng được xét | Điều kiện |
|---|---|---|
| Tổng chi phí | \(\sum_i c_i\) trên một chuỗi cụ thể | Phụ thuộc chuỗi thao tác |
| Chi phí khấu hao | Cận tổng chi phí chia cho số thao tác | Bảo đảm cho mọi chuỗi hợp lệ trong mô hình |
| Chi phí trung bình theo phân phối | Kỳ vọng chi phí trên đầu vào hoặc chuỗi ngẫu nhiên | Cần chỉ rõ phân phối xác suất |

Phương pháp tổng hợp thường chứng minh một cận xác định cho mọi chuỗi thao tác hợp lệ. Nó không cần gán xác suất cho chuỗi.

Phân tích trung bình (average-case analysis) lại cần mô hình phân phối đầu vào. Một thuật toán có thể có thời gian kỳ vọng tốt vì đầu vào ngẫu nhiên, nhưng có những chuỗi cụ thể rất đắt.

Phân tích khấu hao bảo đảm rằng dù chuỗi thao tác được chọn theo cách nào, tổng chi phí vẫn không vượt cận đã chứng minh. Nếu thuật toán có yếu tố ngẫu nhiên, ta cần nói rõ đang chặn tổng chi phí cho mọi kết quả ngẫu nhiên hay đang lấy kỳ vọng theo lựa chọn ngẫu nhiên.

## 12. Không lấy worst-case từng thao tác rồi nhân với m

Một cách phân tích đơn giản nhưng có thể lỏng là:

\[
C(m)\le m\cdot c_{\max},
\]

trong đó \(c_{\max}\) là chi phí xấu nhất của một thao tác.

Với MultiPop, \(c_{\max}=O(n)\). Nhân với \(m\) cho cận \(O(mn)\), dù tổng số phần tử bị lấy trong toàn chuỗi chỉ là \(O(m)\).

Phương pháp tổng hợp dùng quan hệ giữa các thao tác để có cận chặt hơn:

\[
C(m)=O(m).
\]

Điều này không có nghĩa cận \(m\cdot c_{\max}\) sai. Nó vẫn là cận trên hợp lệ nhưng không tận dụng được cấu trúc của chuỗi.

## 13. Chặn tổng chi phí theo tiền tố

Đôi khi ta cần bảo đảm không chỉ tổng chi phí của toàn bộ chuỗi dài \(m\), mà còn chi phí của mọi tiền tố.

Nếu chứng minh được:

\[
C(t)\le at+b
\quad\text{với mọi }t\ge1,
\]

thì mọi tiền tố dài \(t\) cũng có chi phí khấu hao trung bình không vượt:

\[
\frac{C(t)}t\le a+\frac bt.
\]

Trong nhiều chứng minh aggregate, ta xét một chuỗi tùy ý có độ dài \(m\), nhưng vì \(m\) là tùy ý nên cùng lập luận áp dụng cho mọi độ dài tiền tố.

Tính chất này hữu ích khi hệ thống có thể dừng ở bất kỳ thời điểm nào. Một cận chỉ đúng cho độ dài cuối cùng đặc biệt nhưng không đúng cho mọi độ dài sẽ không đủ để kết luận chi phí khấu hao đồng đều theo thời gian.

## 14. Chọn đúng mô hình chi phí

Phương pháp tổng hợp chỉ chính xác trong phạm vi mô hình chi phí đã chọn. Ví dụ:

- Nếu mỗi phép ghi một phần tử được tính là 1, sao chép \(s\) phần tử có chi phí \(s\).
- Nếu cấp phát một vùng nhớ kích thước \(s\) được giả định \(O(1)\), mô hình đang bỏ qua chi phí khởi tạo hoặc cam kết trang nhớ.
- Nếu cấp phát phải khởi tạo toàn bộ vùng mới, cần tính thêm chi phí tỷ lệ với dung lượng mới.
- Nếu phần tử là bản ghi lớn, sao chép một phần tử có thể không còn là hằng số.
- Nếu thao tác truy cập đĩa hoặc mạng, chi phí I/O có thể chi phối số phép toán CPU.

Với mảng động nhân đôi, nếu cấp phát vùng mới có chi phí tuyến tính theo dung lượng và sao chép cũng tuyến tính, tổng dung lượng được cấp qua các lần mở rộng vẫn là cấp số nhân có tổng \(O(m)\). Vì vậy kết luận tuyến tính tổng thể vẫn giữ trong mô hình đó.

## 15. Một ví dụ tổng hợp tổng quát bằng chuỗi hình học

Giả sử một cấu trúc dữ liệu đôi khi phải thực hiện công việc với kích thước:

\[
1,2,4,8,\ldots,2^q,
\]

và ta biết \(2^q<m\). Tổng công việc là:

\[
\begin{aligned}
S
&=1+2+4+\cdots+2^q\\
&=\frac{2^{q+1}-1}{2-1}\\
&=2^{q+1}-1\\
&<2m.
\end{aligned}
\]

Nếu ngoài công việc này còn \(m\) đơn vị thao tác cơ sở:

\[
C(m)\le m+S<3m.
\]

Do đó chi phí khấu hao nhỏ hơn 3 đơn vị theo mô hình này:

\[
\hat c<3=O(1).
\]

Đây là mẫu chứng minh thường gặp trong phân tích mảng động, bảng băm có tái băm theo cấp số nhân và các cấu trúc tăng dung lượng.

## 16. So sánh ba ví dụ chính

| Ví dụ | Chi phí riêng lẻ lớn nhất | Tổng chi phí của \(m\) thao tác | Chi phí khấu hao |
|---|---:|---:|---:|
| Stack với MultiPop | \(O(m)\) | \(O(m)\) | \(O(1)\) |
| \(m\) lần Increment bộ đếm nhị phân | \(O(b)\) cho một lần | \(O(m)\) lần lật bit | \(O(1)\) |
| \(m\) lần Append mảng nhân đôi | \(O(m)\) khi mở rộng | \(O(m)\) | \(O(1)\) |

Các cột chi phí riêng lẻ lớn nhất và chi phí khấu hao mô tả hai khía cạnh khác nhau. Không được dùng cột thứ hai để kết luận rằng không có thao tác đắt.

## 17. Những lỗi thường gặp khi dùng phương pháp tổng hợp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ xét một thao tác | Bỏ qua quan hệ giữa các thao tác trong chuỗi | Đặt chuỗi tùy ý dài \(m\) và tính tổng |
| Lấy worst-case từng thao tác rồi nhân với \(m\) | Có thể tạo cận rất lỏng | Đếm tổng số sự kiện đắt hoặc công việc tích lũy |
| Chia tổng chi phí cho \(m\) nhưng không chứng minh cận tổng | Phép chia không tạo ra một bảo đảm mới | Chứng minh \(C(\sigma)\le T(m)\) trước |
| Nhầm chi phí khấu hao với chi phí thực tế | Một thao tác riêng lẻ vẫn có thể rất đắt | Phân biệt \(c_i\) và \(\hat c\) |
| Dùng xác suất dù không có phân phối | Không thể suy ra kỳ vọng hợp lệ | Chứng minh cận cho mọi chuỗi hoặc nêu rõ phân phối |
| Đếm phần tử được tạo nhưng quên phần tử bị xóa | Có thể đánh giá sai số lần tiêu thụ tài nguyên | Theo dõi bất biến số phần tử được thêm và lấy |
| Bỏ qua trạng thái ban đầu | Có thể có tài nguyên sẵn làm thay đổi cận | Ghi rõ trạng thái ban đầu và thêm hạng chi phí tương ứng |
| Bỏ qua chi phí cấp phát hoặc sao chép | Mô hình không phản ánh công việc thực tế đã chọn | Nêu rõ mô hình và cộng mọi thành phần chi phí |
| Chỉ chứng minh cho độ dài \(m\) đặc biệt | Không bảo đảm cho mọi tiền tố | Chứng minh với \(m\) tùy ý hoặc với mọi \(t\) |

## 18. Quy trình giải một bài toán bằng phương pháp tổng hợp

Khi phân tích một chuỗi thao tác, có thể làm theo trình tự:

1. **Mô tả trạng thái ban đầu.** Nêu số phần tử, dung lượng, số bit hoặc tài nguyên đang có.
2. **Liệt kê loại thao tác.** Xác định thao tác nào rẻ và thao tác nào có thể đắt.
3. **Chọn đơn vị chi phí.** Đếm phép so sánh, ghi, sao chép, lật bit hoặc bước xử lý.
4. **Đặt chuỗi tổng quát.** Gọi số thao tác là \(m\), không giả định một thứ tự thuận lợi.
5. **Tìm quan hệ bảo toàn.** Ví dụ, phần tử bị lấy phải từng được thêm; bit cao chỉ lật theo chu kỳ; mở rộng chỉ xảy ra khi dung lượng đầy.
6. **Đếm tổng sự kiện.** Chặn số lần hoặc tổng kích thước của các công việc đắt.
7. **Cộng công việc cơ sở.** Mỗi lần gọi thao tác thường vẫn có một chi phí cố định.
8. **Viết cận tổng.** Chứng minh \(C(\sigma)\le T(m)\) cho mọi chuỗi hợp lệ.
9. **Chia cho \(m\).** Suy ra cận chi phí khấu hao.
10. **Nêu giới hạn mô hình.** Xác định chi phí cấp phát, sao chép, I/O hoặc dữ liệu lớn có được tính hay không.
11. **Phân biệt từng thao tác.** Nêu rõ thao tác nào có thể đạt worst-case lớn.
12. **Kiểm tra bằng ví dụ.** Theo dõi một chuỗi nhỏ để xác nhận cách đếm không bỏ sót công việc.

## 19. Bài tập tự kiểm tra

### Bài 1

Một chuỗi có \(m\) thao tác và tổng chi phí không vượt \(5m+8\). Cận chi phí khấu hao mỗi thao tác là gì?

**Đáp án:**

\[
\hat c\le\frac{5m+8}{m}=5+\frac8m=O(1).
\]

### Bài 2

Một ngăn xếp bắt đầu rỗng, có \(P\) lần Push. Vì sao tổng số phần tử bị lấy bởi tất cả Pop và MultiPop không vượt \(P\)?

**Đáp án:** Mỗi phần tử được thêm bởi Push chỉ có thể tồn tại trong ngăn xếp một lần và bị lấy ra tối đa một lần. Không có thao tác Pop hay MultiPop nào tạo thêm phần tử.

### Bài 3

Một chuỗi có \(m\) lần Increment trên bộ đếm nhị phân bắt đầu từ 0. Bit thứ \(j\) lật không quá bao nhiêu lần?

**Đáp án:** Không quá \(\lfloor m/2^j\rfloor\) lần.

### Bài 4

Tổng số lần lật bit của bộ đếm nhị phân qua \(m\) lần tăng bị chặn bởi đại lượng nào?

**Đáp án:**

\[
\sum_{j\ge0}\left\lfloor\frac m{2^j}\right\rfloor<2m.
\]

### Bài 5

Mảng động có dung lượng nhân đôi. Tổng số phần tử phải sao chép qua \(m\) lần Append có bậc bao nhiêu?

**Đáp án:** \(O(m)\), vì số phần tử sao chép tạo thành tổng cấp số nhân \(1+2+4+\cdots<2m\).

### Bài 6

Một thao tác riêng lẻ tốn \(O(m)\). Điều đó có mâu thuẫn với kết luận chi phí khấu hao \(O(1)\) không?

**Đáp án:** Không. Chi phí khấu hao là cận trên trung bình trên toàn chuỗi; một thao tác đắt có thể được bù bởi nhiều thao tác rẻ, miễn tổng chi phí của mọi chuỗi vẫn là \(O(m)\).

### Bài 7

Một chứng minh chỉ cho biết tổng chi phí của một chuỗi đặc biệt dài \(m\) là \(O(m)\). Có đủ để kết luận chi phí khấu hao của cấu trúc dữ liệu là \(O(1)\) không?

**Đáp án:** Chưa. Cần chứng minh cận tổng cho mọi chuỗi thao tác hợp lệ có độ dài \(m\), không chỉ một chuỗi được chọn.

## 20. Kết luận

Phương pháp tổng hợp chứng minh chi phí khấu hao bằng cách chặn trực tiếp tổng chi phí của một chuỗi thao tác tùy ý. Nếu mọi chuỗi gồm \(m\) thao tác đều có tổng chi phí \(O(m)\), thì chi phí khấu hao mỗi thao tác là \(O(1)\), dù một số thao tác riêng lẻ có thể rất đắt.

Với ngăn xếp, mỗi phần tử được Push chỉ bị lấy tối đa một lần; với bộ đếm nhị phân, bit cao lật theo chu kỳ ngày càng dài; với mảng động nhân đôi, tổng kích thước các lần sao chép tạo thành cấp số nhân. Cả ba lập luận đều biến những thao tác đắt thành một tổng công việc tuyến tính trên toàn chuỗi. Khi áp dụng phương pháp này, hãy nêu rõ mô hình chi phí, xét chuỗi bất kỳ, chứng minh cận tổng trước rồi mới chia cho số thao tác; đồng thời luôn phân biệt chi phí khấu hao với chi phí thực tế của một thao tác riêng lẻ.
