# Phương pháp kế toán và nơi lưu khoản trả trước

Phân tích khấu hao (amortized analysis) đánh giá tổng chi phí của một chuỗi thao tác, kể cả khi một thao tác riêng lẻ đôi lúc rất tốn kém. Trong **phương pháp kế toán** (accounting method), ta gán cho mỗi thao tác một khoản phí khấu hao (amortized charge). Phí này có thể lớn hơn chi phí thực tế của thao tác hiện tại; phần dư được giữ lại dưới dạng **tín dụng** (credit) để thanh toán cho công việc phát sinh trong tương lai.

Ý tưởng cốt lõi là phải chỉ rõ khoản tín dụng đang nằm ở đâu và thao tác nào được phép sử dụng nó. Có thể gắn tín dụng trực tiếp lên một đối tượng, chẳng hạn mỗi phần tử trong ngăn xếp giữ sẵn tiền cho lần bị lấy ra; có thể gắn lên trạng thái, chẳng hạn mỗi bit đang bằng 1 giữ một tín dụng để trả cho lần bit đó chuyển về 0; hoặc có thể gom vào một tài khoản chung của cấu trúc dữ liệu.

Một phép phân tích kế toán hợp lệ phải bảo đảm số dư tín dụng không âm sau mọi tiền tố của chuỗi thao tác. Nhờ đó, các thao tác đắt tiền về sau luôn có khoản trả trước hợp lệ để thanh toán. Bài học này xây dựng quy tắc đó, chứng minh qua ngăn xếp, bộ đếm nhị phân và mảng động, rồi chỉ ra cách chọn nơi lưu tín dụng và các lỗi thường gặp.

Bài học thuộc chương **Phân tích khấu hao** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Trọng tâm ở đây là chứng minh cận tổng chi phí bằng cách thu trước một phần chi phí và lưu khoản trả trước tại đúng nơi có thể sử dụng nó.

## 1. Vì sao cần phương pháp kế toán?

Một thao tác có thể rẻ trong hầu hết trường hợp nhưng thỉnh thoảng rất đắt. Ví dụ:

- Thêm phần tử vào ngăn xếp thường chỉ tốn một bước.
- Lấy một phần tử khỏi ngăn xếp cũng tốn một bước.
- Thao tác lấy nhiều phần tử có thể lấy ra nhiều phần tử trong cùng một lần gọi.
- Thêm phần tử vào mảng động thường chỉ ghi một ô, nhưng khi mảng đầy phải cấp phát vùng mới và sao chép nhiều phần tử.

Nếu chỉ nhìn chi phí xấu nhất của từng thao tác, ta có thể nhân một cận lớn với số lần gọi và thu được kết quả quá lỏng. Phân tích khấu hao xem cả chuỗi thao tác và khai thác quy luật rằng công việc đắt tiền thường chỉ xảy ra sau khi nhiều thao tác rẻ đã tạo đủ điều kiện hoặc tín dụng để trả cho nó.

Phương pháp kế toán diễn đạt quy luật này như một sổ thu chi:

- Mỗi thao tác được **thu** một khoản phí khấu hao.
- Phần phí dùng trả chi phí thực tế của thao tác được thanh toán ngay.
- Phần còn lại được **gửi** vào một nơi lưu tín dụng.
- Khi một thao tác tương lai phát sinh chi phí, nó có thể **rút** tín dụng đã tích lũy.
- Không được rút nhiều tín dụng hơn số đang có.

Tín dụng không phải tiền thật; nó là công cụ chứng minh. Mỗi tín dụng đại diện cho một đơn vị công việc đã được thanh toán trước trong mô hình chi phí.

## 2. Chi phí thực tế, phí khấu hao và số dư tín dụng

Xét một chuỗi gồm \(n\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_n).
\]

Ký hiệu:

- \(c_i\): chi phí thực tế của thao tác \(op_i\).
- \(\hat c_i\): phí khấu hao được thu cho thao tác \(op_i\).
- \(B_i\): số dư tín dụng sau khi hoàn thành thao tác thứ \(i\).
- \(B_0\): số dư tín dụng ban đầu.

Quy tắc kế toán là:

\[
B_i=B_{i-1}+\hat c_i-c_i.
\]

Diễn giải:

- Thu \(\hat c_i\) tín dụng từ thao tác hiện tại.
- Dùng \(c_i\) tín dụng để trả công việc thực tế.
- Phần còn lại cộng vào số dư; nếu phí thu thấp hơn chi phí thực tế thì phần thiếu phải được rút từ số dư đã có.

Một phương pháp kế toán hợp lệ phải bảo đảm:

\[
\boxed{B_i\ge0\quad\text{với mọi }i=0,1,\ldots,n.}
\]

Điều kiện phải đúng sau **mọi tiền tố** của chuỗi thao tác, không chỉ ở cuối chuỗi. Nếu số dư âm ở giữa chuỗi, ta đã tiêu một khoản chưa được thu trước; lời giải thích kế toán không hợp lệ, ngay cả khi các thao tác sau đó thu thêm đủ để số dư cuối cùng dương.

### 2.1. Cận tổng chi phí từ số dư

Cộng công thức số dư qua toàn bộ chuỗi:

\[
B_n=B_0+\sum_{i=1}^{n}\hat c_i-\sum_{i=1}^{n}c_i.
\]

Sắp xếp lại:

\[
\sum_{i=1}^{n}c_i
=
\sum_{i=1}^{n}\hat c_i+B_0-B_n.
\]

Vì \(B_n\ge0\), suy ra:

\[
\boxed{
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
}
\]

Nếu cấu trúc dữ liệu bắt đầu ở trạng thái rỗng và không có tín dụng ban đầu, \(B_0=0\), ta có:

\[
\boxed{
\text{Tổng chi phí thực tế}
\le
\text{Tổng phí khấu hao}.
}
\]

Đây là kết quả chính của phương pháp kế toán. Nếu mỗi thao tác được thu không quá \(K\) đơn vị, thì:

\[
\sum_{i=1}^{n}c_i\le Kn+B_0,
\]

và với \(B_0=0\), tổng chi phí là \(O(n)\).

### 2.2. Một thao tác có thể được thu nhiều hơn hoặc ít hơn chi phí thực tế

Phí khấu hao không bắt buộc bằng chi phí thực tế của chính thao tác đó.

- Nếu \(\hat c_i>c_i\), thao tác gửi phần dư vào quỹ.
- Nếu \(\hat c_i=c_i\), thao tác tự thanh toán đúng chi phí của nó.
- Nếu \(\hat c_i<c_i\), thao tác rút phần thiếu từ quỹ đã có.

Ví dụ, một thao tác có chi phí thực tế 8 nhưng chỉ được thu phí khấu hao 2. Điều này vẫn hợp lệ nếu trước thao tác có ít nhất 6 tín dụng và sau khi thanh toán số dư không âm.

Không cần mọi thao tác đều có phí khấu hao lớn hơn chi phí thực tế. Điều cần thiết là **toàn bộ sổ thu chi luôn có đủ tín dụng**.

## 3. Tín dụng phải được lưu ở đâu?

Một phép phân tích kế toán cần nêu rõ nơi lưu tín dụng. Có ba cách phổ biến.

### 3.1. Gắn tín dụng lên đối tượng

Mỗi đối tượng trong cấu trúc dữ liệu mang một số tín dụng riêng. Khi đối tượng được tạo, thao tác tạo nó có thể gửi tín dụng lên chính đối tượng đó. Khi đối tượng bị xóa hoặc biến đổi, tín dụng được dùng để trả chi phí tương ứng.

Ví dụ:

- Mỗi phần tử trong ngăn xếp giữ một tín dụng để trả cho lần pop trong tương lai.
- Mỗi bit đang bằng 1 trong bộ đếm nhị phân giữ một tín dụng để trả cho lần bit đó chuyển từ 1 về 0.

Cách này dễ kiểm tra vì nơi lưu tiền gắn với đối tượng sẽ gây ra chi phí tương lai.

### 3.2. Lưu trong tài khoản chung

Tín dụng có thể được gom vào một quỹ chung của cấu trúc dữ liệu. Mỗi thao tác cập nhật số dư tài khoản; thao tác đắt tiền rút từ quỹ khi cần.

Cách này phù hợp khi công việc tương lai không gắn tự nhiên với một đối tượng duy nhất, hoặc khi nhiều thao tác cùng đóng góp vào một lần mở rộng/cấp phát.

Khi dùng tài khoản chung, phải định nghĩa rõ:

- Tài khoản thuộc cấu trúc dữ liệu nào.
- Số dư ban đầu.
- Mỗi thao tác gửi bao nhiêu.
- Thao tác nào được rút và rút bao nhiêu.
- Vì sao số dư không âm sau mỗi thao tác.

### 3.3. Gắn tín dụng lên trạng thái hoặc vị trí

Đôi khi tín dụng được gắn với một trạng thái cụ thể thay vì một đối tượng riêng biệt. Ví dụ, mỗi bit 1 của bộ đếm giữ một tín dụng; mỗi phần tử đang nằm trong một vùng dữ liệu có thể mang một phần chi phí sao chép tương lai.

Cách lưu này hữu ích khi một chuyển đổi trạng thái xác định rõ ai sẽ trả cho công việc sắp xảy ra.

### 3.4. Nguyên tắc chọn nơi lưu

Nên đặt tín dụng tại nơi có thể giải thích trực tiếp cho chi phí tương lai:

| Nơi lưu tín dụng | Phù hợp khi | Ví dụ |
|---|---|---|
| Trên từng đối tượng | Mỗi đối tượng sẽ gây ra một công việc khi bị xóa hoặc thay đổi | Phần tử ngăn xếp |
| Trên từng bit/trạng thái | Mỗi trạng thái có một lần chuyển đổi tốn kém trong tương lai | Bit 1 của bộ đếm |
| Tài khoản chung | Một thao tác tương lai cần công việc tổng hợp trên nhiều đối tượng | Sao chép khi mảng động mở rộng |
| Trên nhóm đối tượng | Một nhóm được xử lý hoặc di chuyển cùng nhau | Lô phần tử trong bộ đệm |

Không được ghi chung chung rằng “đã tích lũy đủ tín dụng” mà không chỉ ra tín dụng nằm ở đâu và điều kiện nào cho phép sử dụng nó.

## 4. Ví dụ 1: Ngăn xếp với Push, Pop và thao tác lấy nhiều phần tử

Xét một ngăn xếp bắt đầu rỗng, hỗ trợ ba thao tác:

- **Push(x):** thêm một phần tử.
- **Pop():** lấy một phần tử ở đỉnh nếu ngăn xếp không rỗng.
- **MultiPop(k):** lấy tối đa \(k\) phần tử ở đỉnh, dừng khi ngăn xếp rỗng.

Giả sử mỗi lần thêm hoặc lấy một phần tử có chi phí thực tế bằng 1. Thao tác MultiPop lấy được \(t\) phần tử thì có chi phí thực tế \(t\), với:

\[
0\le t\le k.
\]

### 4.1. Quy tắc thu phí và lưu tín dụng

Chọn phí khấu hao:

| Thao tác | Chi phí thực tế | Phí khấu hao | Thay đổi tín dụng |
|---|---:|---:|---|
| Push | 1 | 2 | Gửi 1 tín dụng lên phần tử mới |
| Pop lấy được một phần tử | 1 | 0 | Dùng 1 tín dụng gắn với phần tử |
| MultiPop lấy \(t\) phần tử | \(t\) | 0 | Dùng \(t\) tín dụng, mỗi phần tử một tín dụng |
| Pop trên ngăn xếp rỗng | 0 | 0 | Không đổi |

Khi Push(x):

1. Thu 2 đơn vị phí.
2. Dùng 1 đơn vị trả chi phí thêm phần tử.
3. Gửi 1 đơn vị còn lại lên chính phần tử mới.

Khi Pop():

1. Phần tử bị lấy ra đã mang sẵn 1 tín dụng.
2. Dùng tín dụng đó trả chi phí lấy phần tử.
3. Không cần thu thêm phí khấu hao.

Khi MultiPop(k) lấy \(t\) phần tử, mỗi phần tử bị lấy ra mang một tín dụng riêng. Tổng \(t\) tín dụng trả cho \(t\) lần lấy.

### 4.2. Vì sao số dư không âm?

Mỗi phần tử đang nằm trong ngăn xếp đều được tạo bởi một thao tác Push. Thao tác Push đã gửi đúng 1 tín dụng lên phần tử đó.

Một phần tử chỉ có thể bị lấy ra tối đa một lần. Khi bị lấy ra, tín dụng của chính nó được dùng để trả chi phí pop. Sau khi phần tử rời khỏi ngăn xếp, không còn lần pop nào khác cần được thanh toán cho phần tử đó.

Vì thế:

- Phần tử đang ở trong ngăn xếp có đúng một tín dụng dành cho lần lấy ra tương lai.
- Phần tử đã bị lấy ra đã dùng tín dụng của nó.
- Không có thao tác nào dùng tín dụng của phần tử khác hoặc dùng hai lần cùng một tín dụng.

Số dư luôn không âm.

### 4.3. Cận tổng chi phí

Mỗi thao tác Push bị thu 2 đơn vị; Pop và MultiPop bị thu 0. Nếu có \(p\) thao tác push, tổng phí khấu hao là:

\[
\sum_i\hat c_i=2p.
\]

Theo kết quả kế toán:

\[
\boxed{
\text{Tổng chi phí thực tế}\le2p.
}
\]

Vì \(p\le n\), trong đó \(n\) là tổng số thao tác, ta có:

\[
T(n)=O(n).
\]

Một MultiPop riêng lẻ có thể tốn \(O(k)\), nhưng tổng chi phí của chuỗi \(n\) thao tác vẫn là \(O(n)\). Không thể có nhiều lần MultiPop cùng lấy đi một phần tử; mỗi phần tử chỉ được push một lần và pop tối đa một lần.

### 4.4. Ví dụ số dư cụ thể

Bắt đầu với ngăn xếp rỗng và số dư 0.

| Thao tác | Chi phí thực tế | Phí thu | Hành động với tín dụng | Số dư sau thao tác |
|---|---:|---:|---|---:|
| Push(A) | 1 | 2 | Gửi 1 lên A | 1 |
| Push(B) | 1 | 2 | Gửi 1 lên B | 2 |
| Push(C) | 1 | 2 | Gửi 1 lên C | 3 |
| Pop() | 1 | 0 | Dùng tín dụng của C | 2 |
| MultiPop(2) | 2 | 0 | Dùng tín dụng của B và A | 0 |

Tổng chi phí thực tế là \(1+1+1+1+2=6\). Tổng phí khấu hao là \(2+2+2=6\). Số dư cuối bằng 0.

Ví dụ này cho thấy phí khấu hao được thu ở các thao tác tạo phần tử và được giữ trên phần tử đó để thanh toán cho thao tác xóa về sau.

## 5. Ví dụ 2: Bộ đếm nhị phân và tín dụng trên bit 1

Xét bộ đếm nhị phân bắt đầu ở trạng thái toàn số 0. Một thao tác Increment tăng giá trị bộ đếm thêm 1.

Chi phí thực tế của thao tác là số bit bị lật. Một lần tăng có thể chỉ lật một bit, nhưng cũng có thể lật nhiều bit liên tiếp.

Ví dụ:

~~~text
0111 -> 1000
~~~

Trong ví dụ này, bốn bit đều thay đổi. Nếu chỉ dùng cận xấu nhất \(O(b)\) cho mỗi lần tăng với bộ đếm \(b\) bit, ta có thể đánh giá tổng \(n\) lần tăng là \(O(nb)\). Phương pháp kế toán cho thấy tổng số lần lật chỉ là \(O(n)\).

### 5.1. Quy tắc lưu tín dụng

Gán một tín dụng cho mỗi bit đang bằng 1.

Khi thực hiện Increment:

1. Các bit 1 ở cuối dãy liên tiếp được lật về 0. Mỗi bit như vậy dùng tín dụng đang gắn với nó để trả chi phí lật.
2. Bit 0 đầu tiên ngay bên trái dãy bit 1 được lật thành 1.
3. Gửi một tín dụng mới lên bit vừa chuyển thành 1.

Giả sử có \(t\) bit 1 liên tiếp ở cuối. Một lần tăng thông thường lật:

- \(t\) bit từ 1 thành 0.
- 1 bit từ 0 thành 1.

Chi phí thực tế là:

\[
c=t+1.
\]

Phí khấu hao được chọn là:

\[
\hat c=2.
\]

### 5.2. Kiểm tra sổ tín dụng

Trước thao tác, \(t\) bit sắp chuyển từ 1 về 0 đang giữ \(t\) tín dụng. Ta dùng chúng để trả \(t\) lần lật.

Bit mới chuyển từ 0 thành 1 nhận thêm một tín dụng. Vì vậy, số dư thay đổi:

\[
\Delta B=1-t.
\]

Theo công thức kế toán:

\[
\hat c=c+\Delta B
=(t+1)+(1-t)=2.
\]

Do đó, thu 2 đơn vị cho mỗi lần tăng là đủ để thanh toán cả chi phí hiện tại lẫn thay đổi số dư tín dụng.

### 5.3. Vì sao không có bit nào bị dùng tín dụng hai lần?

Một bit nhận tín dụng khi chuyển từ 0 thành 1. Tín dụng đó nằm trên bit trong suốt thời gian bit giữ giá trị 1.

Khi bit chuyển từ 1 về 0, tín dụng được dùng để trả đúng một lần lật. Sau đó bit không còn tín dụng. Nếu một lần tăng khác làm bit chuyển từ 0 thành 1, bit nhận một tín dụng mới.

Vì vậy, mỗi tín dụng trả cho tối đa một lần chuyển từ 1 về 0.

Phân tích giả định bộ đếm tăng trong miền biểu diễn cho phép mở rộng thêm bit khi cần, hoặc chuỗi thao tác dừng trước khi tràn bộ đếm có độ rộng cố định. Nhờ vậy, mỗi lần tăng đều có một bit 0 để chuyển thành 1 và nhận tín dụng mới.

### 5.4. Cận tổng chi phí

Mỗi lần tăng thu 2 đơn vị. Với \(n\) lần tăng:

\[
\sum_i\hat c_i=2n.
\]

Số tín dụng trên các bit 1 luôn không âm, do đó:

\[
\boxed{
\text{Tổng số lần lật bit}\le2n.
}
\]

Chi phí khấu hao mỗi lần Increment là \(O(1)\), và tổng chi phí của \(n\) lần tăng là \(O(n)\), mặc dù một thao tác riêng lẻ có thể lật \(O(\log n)\) bit.

## 6. Ví dụ 3: Mảng động và tài khoản tín dụng chung

Mảng động (dynamic array) tự tăng dung lượng khi số phần tử đạt sức chứa hiện tại. Một chính sách phổ biến là tăng gấp đôi dung lượng.

Giả sử:

- Dung lượng hiện tại là \(m\).
- Số phần tử đang lưu là \(n\).
- Thêm một phần tử không cần mở rộng có chi phí thực tế 1.
- Khi mảng đầy, cấp phát mảng mới dung lượng \(2m\), sao chép \(m\) phần tử cũ và ghi phần tử mới; chi phí thực tế là \(m+1\).

Một lần thêm gây mở rộng tốn \(O(m)\), nhưng các lần mở rộng cách nhau theo cấp số nhân.

### 6.1. Lưu tín dụng ở tài khoản chung

Trong ví dụ này, tín dụng được giữ trong một tài khoản chung của mảng. Ta thu 3 đơn vị cho mỗi thao tác thêm phần tử.

Đặt số dư tài khoản:

\[
B=2n-m+1,
\]

trong đó \(n\) là số phần tử và \(m\) là dung lượng. Ban đầu chọn dung lượng \(m=1\), số phần tử \(n=0\), nên:

\[
B=2(0)-1+1=0.
\]

Với chính sách tăng gấp đôi, số dư này không âm ở mọi trạng thái có thể đạt được.

### 6.2. Thêm phần tử không cần mở rộng

Nếu mảng chưa đầy:

- Chi phí thực tế là 1.
- Thu phí khấu hao 3.
- Số phần tử tăng từ \(n\) lên \(n+1\), dung lượng không đổi.

Số dư mới:

\[
B'=2(n+1)-m+1=B+2.
\]

Tài khoản trả 1 đơn vị cho lần ghi hiện tại và giữ thêm 2 tín dụng. Số dư tăng đúng 2.

### 6.3. Thêm phần tử làm mảng mở rộng

Nếu mảng đầy, \(n=m\). Ta cấp phát mảng dung lượng \(2m\), sao chép \(m\) phần tử và ghi phần tử mới.

Chi phí thực tế:

\[
c=m+1.
\]

Trước khi mở rộng, số dư là:

\[
B_{\text{before}}=2m-m+1=m+1.
\]

Sau khi mở rộng và thêm phần tử, số phần tử là \(m+1\), dung lượng là \(2m\). Số dư mới:

\[
\begin{aligned}
B_{\text{after}}
&=2(m+1)-2m+1\\
&=3.
\end{aligned}
\]

Tài khoản có \(m+1\) tín dụng trước thao tác. Dùng \(m\) tín dụng để trả chi phí sao chép, còn 1. Phí khấu hao 3 của thao tác hiện tại trả 1 đơn vị cho lần ghi mới và gửi 2 đơn vị vào tài khoản. Số dư cuối là \(1+2=3\), đúng như công thức.

### 6.4. Cận khấu hao của thao tác thêm

Với thao tác không mở rộng:

\[
\hat c=1+(B'-B)=1+2=3.
\]

Với thao tác mở rộng:

\[
\hat c
=(m+1)+(3-(m+1))
=3.
\]

Do đó, mọi thao tác thêm đều có phí khấu hao 3, bất kể có mở rộng hay không:

\[
\boxed{\hat c_{\text{append}}=3=O(1).}
\]

Với \(n\) lần thêm, tổng chi phí thực tế không vượt \(3n\), nên:

\[
T(n)=O(n).
\]

Một lần thêm gây mở rộng vẫn tốn \(O(m)\). Kết quả \(O(1)\) là chi phí khấu hao trên mỗi thao tác trong toàn chuỗi, không phải khẳng định rằng từng lần thêm đều chạy trong thời gian hằng số.

### 6.5. Tài khoản chung đang trả cho công việc nào?

Tín dụng trong tài khoản chung là khoản trả trước cho lần sao chép các phần tử khi mảng đầy. Những lần thêm không mở rộng tạo ra tín dụng; lần mở rộng rút tín dụng để thanh toán công việc sao chép.

Cách diễn giải này cho thấy tại sao nơi lưu tiền phải được xác định. Chi phí sao chép liên quan đến toàn bộ vùng dữ liệu, nên một tài khoản chung của mảng là mô hình tự nhiên.

## 7. So sánh ba ví dụ về vị trí lưu tín dụng

| Cấu trúc | Nơi lưu tín dụng | Công việc tương lai được trả trước | Phí khấu hao |
|---|---|---|---:|
| Ngăn xếp | Trên từng phần tử đang nằm trong stack | Lần pop phần tử đó | Push 2, Pop/MultiPop 0 |
| Bộ đếm nhị phân | Trên từng bit đang bằng 1 | Lần bit chuyển từ 1 về 0 | Increment 2 |
| Mảng động | Tài khoản chung của mảng | Sao chép phần tử khi mở rộng | Append 3 |

Ba ví dụ dùng cùng một quy tắc kế toán, nhưng nơi lưu tín dụng khác nhau vì công việc tương lai khác nhau.

- Với ngăn xếp, mỗi phần tử được pop tối đa một lần, nên tín dụng nên đi theo phần tử.
- Với bộ đếm, mỗi bit 1 có thể bị lật về 0 một lần trước khi nhận tín dụng mới, nên tín dụng nên đi theo bit.
- Với mảng động, một lần mở rộng sao chép cả vùng dữ liệu, nên tín dụng có thể được gom vào tài khoản chung.

## 8. Quy trình xây dựng một chứng minh kế toán

Khi phân tích một cấu trúc dữ liệu mới, có thể làm theo quy trình sau.

### Bước 1: Chọn đơn vị chi phí

Xác định chi phí thực tế được đo bằng gì:

- Số phép so sánh.
- Số lần ghi/đọc phần tử.
- Số lần di chuyển hoặc sao chép.
- Số thao tác nguyên thủy.
- Một mô hình chi phí khác được đề bài quy định.

Mọi phí khấu hao và tín dụng phải dùng cùng đơn vị với chi phí thực tế.

### Bước 2: Xác định công việc đắt tiền trong tương lai

Tìm thao tác nào có thể gây chi phí lớn và xác định điều kiện khiến nó xảy ra.

Ví dụ:

- Phần tử bị pop.
- Bit 1 bị lật về 0.
- Mảng đầy và phải sao chép.
- Một nhóm phần tử bị di chuyển hoặc giải phóng.

### Bước 3: Chọn nơi lưu tín dụng

Hỏi đối tượng nào hoặc trạng thái nào sẽ chịu công việc đó. Gắn tín dụng lên đối tượng, trạng thái hoặc tài khoản chung tương ứng.

### Bước 4: Gán phí khấu hao cho từng thao tác

Chọn \(\hat c_i\) sao cho các thao tác rẻ có thể thu dư để tài trợ cho thao tác đắt tiền sau này.

Không cần chọn phí nhỏ nhất có thể. Một mức phí đơn giản, dễ chứng minh và vẫn cho cận tiệm cận tốt thường hữu ích hơn một quy tắc phức tạp.

### Bước 5: Viết quy tắc gửi và rút

Với từng loại thao tác, nêu rõ:

- Thu bao nhiêu tín dụng.
- Trả chi phí thực tế bao nhiêu.
- Gửi bao nhiêu tín dụng và vào đâu.
- Rút tín dụng từ đâu khi cần.
- Đối tượng hoặc trạng thái nào giữ tín dụng sau thao tác.

### Bước 6: Chứng minh số dư không âm

Chứng minh bằng một trong các cách:

- Mỗi đối tượng đang tồn tại giữ đủ tín dụng cho công việc tương lai của nó.
- Mỗi trạng thái có một số tín dụng xác định và mỗi chuyển đổi chỉ tiêu đúng khoản đó.
- Một công thức số dư toàn cục luôn không âm.

Nếu không chứng minh được điều này cho mọi tiền tố, phép phân tích chưa hoàn chỉnh.

### Bước 7: Cộng phí khấu hao

Tính tổng phí:

\[
\sum_{i=1}^{n}\hat c_i.
\]

Nếu mỗi thao tác có phí không quá \(K\), tổng phí không quá \(Kn\). Kết hợp với số dư không âm để suy ra cận tổng chi phí thực tế.

## 9. Phân biệt phương pháp kế toán với phương pháp tổng hợp và phương pháp thế năng

Ba phương pháp phân tích khấu hao có cùng mục tiêu nhưng cách trình bày khác nhau.

### 9.1. Phương pháp tổng hợp (aggregate method)

Phương pháp tổng hợp đếm trực tiếp tổng số lần công việc có thể xảy ra trong cả chuỗi. Ví dụ, trong ngăn xếp, mỗi phần tử được push một lần và pop tối đa một lần, nên tổng số lần pop không vượt tổng số lần push.

Phương pháp này không cần gán tín dụng cụ thể lên từng phần tử.

### 9.2. Phương pháp kế toán (accounting method)

Phương pháp kế toán gán phí khấu hao cho từng thao tác và chỉ rõ tín dụng được lưu ở đâu. Chứng minh số dư không âm giải thích vì sao những thao tác đắt tiền có thể được thanh toán.

Đây là cách phù hợp khi muốn trả lời câu hỏi: thao tác nào đã trả trước cho công việc nào?

### 9.3. Phương pháp thế năng (potential method)

Phương pháp thế năng dùng một hàm \(\Phi(D)\) trên trạng thái cấu trúc dữ liệu \(D\). Hàm này biểu diễn lượng công việc tiềm ẩn hoặc tín dụng đang tích lũy.

Nếu trạng thái trước thao tác là \(D_{i-1}\) và sau thao tác là \(D_i\), chi phí khấu hao được định nghĩa:

\[
\hat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Nếu \(\Phi(D_0)=0\) và \(\Phi(D_i)\ge0\) cho mọi trạng thái đạt được, tổng chi phí thực tế không vượt tổng chi phí khấu hao.

Có thể xem tài khoản tín dụng chung trong phương pháp kế toán là một cách diễn giải trực quan của thế năng. Tuy nhiên, phương pháp kế toán thường nhấn mạnh vị trí lưu và quy tắc sử dụng tín dụng; phương pháp thế năng nhấn mạnh hàm số đo lượng tín dụng của trạng thái.

## 10. Chọn phí khấu hao như thế nào?

Không có một công thức duy nhất để chọn phí. Hãy bắt đầu từ công việc tương lai cần thanh toán.

### 10.1. Thu trước đúng một đơn vị

Trong ngăn xếp, mỗi phần tử cần đúng một lần pop. Vì vậy, mỗi lần push thu thêm một đơn vị để dành cho lần pop đó.

### 10.2. Thu trước theo số lần chuyển trạng thái

Trong bộ đếm nhị phân, mỗi bit khi chuyển từ 0 thành 1 nhận một tín dụng. Tín dụng được giữ cho đến lần chuyển 1 thành 0.

### 10.3. Thu trước vào quỹ cho công việc theo lô

Trong mảng động, mỗi lần thêm thu 3 đơn vị. Các khoản dư được tích lũy trong tài khoản chung và dùng để sao chép nhiều phần tử ở lần mở rộng.

### 10.4. Không cần phí khấu hao tối ưu tuyệt đối

Nếu một quy tắc thu 4 đơn vị thay vì 3 nhưng vẫn chứng minh được cận \(O(1)\) cho mỗi thao tác, quy tắc đó vẫn hợp lệ. Phí cao hơn làm cận hằng số kém chặt hơn, nhưng không nhất thiết làm thay đổi bậc tiệm cận.

Mục tiêu là tìm một cách thu phí đơn giản, bảo đảm số dư không âm và cho cận tổng chi phí cần chứng minh.

## 11. Các lỗi thường gặp khi dùng phương pháp kế toán

- **Chỉ kiểm tra số dư cuối cùng.** Số dư phải không âm sau mọi tiền tố; không thể vay tín dụng từ tương lai.
- **Không chỉ ra nơi lưu tín dụng.** Cần xác định tín dụng nằm trên phần tử, bit, nhóm đối tượng hay tài khoản chung.
- **Dùng cùng một tín dụng hai lần.** Một tín dụng chỉ được phép thanh toán một đơn vị công việc.
- **Để tín dụng tách khỏi đối tượng cần nó.** Nếu tín dụng gắn với phần tử nhưng phần tử bị di chuyển, cần quy định tín dụng di chuyển theo phần tử.
- **Xóa đối tượng mà quên quy tắc xử lý tín dụng.** Tín dụng còn dư có thể bị bỏ đi, nhưng không được tiếp tục tính nó như khoản có thể dùng ở nơi khác nếu chưa định nghĩa chuyển giao.
- **Thu phí không đủ cho thao tác đắt tiền.** Nếu số dư trước thao tác không đủ bù phần thiếu, số dư sẽ âm và chứng minh thất bại.
- **Nhầm phí khấu hao với chi phí thực tế của một thao tác.** Một thao tác đắt tiền có thể có phí thấp vì dùng tín dụng tích lũy trước đó.
- **Đếm số lần gọi thay cho công việc thực tế.** Một thao tác lấy nhiều phần tử có chi phí bằng số phần tử thực sự bị lấy, không phải luôn bằng 1.
- **Không xác định trạng thái ban đầu.** Nếu cấu trúc ban đầu đã chứa phần tử hoặc tín dụng, cần tính \(B_0\) và khoản chi phí khởi tạo.
- **Bỏ qua đơn vị chi phí.** Không thể cộng tín dụng tính theo số phép ghi với chi phí tính theo số lần cấp phát nếu chưa quy đổi cùng mô hình.
- **Tuyên bố từng thao tác đều có thời gian hằng số.** Phí khấu hao hằng số chỉ bảo đảm cận tổng trên chuỗi, không giới hạn chi phí thực tế của từng thao tác.
- **Nhầm phân tích khấu hao với kỳ vọng xác suất.** Phân tích khấu hao không cần giả định phân phối xác suất của chuỗi thao tác; nó chứng minh cận cho mọi chuỗi hợp lệ theo mô hình.

## 12. Khi tín dụng được mang theo hoặc chuyển giao

Một số cấu trúc dữ liệu thay đổi vị trí hoặc danh tính của đối tượng. Khi đó, quy tắc lưu tín dụng phải theo kịp cấu trúc.

Ví dụ:

- Nếu phần tử có tín dụng được chuyển từ một vùng mảng sang vùng mới, tín dụng có thể đi cùng phần tử nếu nó vẫn trả cho công việc tương lai của phần tử.
- Nếu một nút cây được thay bằng nút khác, không thể tự động chuyển tín dụng của nút cũ sang nút mới nếu công việc tương lai khác nhau.
- Nếu một nhóm đối tượng được gộp, có thể cộng các khoản tín dụng của chúng vào tài khoản nhóm, miễn là không đếm trùng.

Quy tắc an toàn là: tín dụng có thể di chuyển khi phép chứng minh chỉ ra rõ rằng quyền sử dụng tín dụng và công việc được trả trước vẫn được bảo toàn. Nếu không, hãy xem tín dụng cũ đã bị bỏ và thu khoản mới theo quy tắc đã định.

## 13. Xử lý trạng thái ban đầu

Phân tích thường thuận tiện nhất khi cấu trúc bắt đầu rỗng và số dư tín dụng bằng 0. Nhưng không phải bài toán nào cũng có trạng thái ban đầu như vậy.

Nếu cấu trúc bắt đầu với \(q\) phần tử, có thể cần:

- Gán tín dụng ban đầu cho từng phần tử.
- Ghi số dư ban đầu \(B_0\).
- Tính chi phí để tạo trạng thái ban đầu nếu chi phí đó thuộc phạm vi phân tích.

Công thức tổng quát vẫn là:

\[
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
\]

Không được bỏ qua \(B_0\) nếu lời giải sử dụng tín dụng đã tồn tại trước chuỗi thao tác đang phân tích.

Nếu mục tiêu là chứng minh chi phí của một chuỗi thao tác bắt đầu từ cấu trúc có sẵn, hãy nói rõ chi phí khởi tạo và tín dụng ban đầu có được tính vào hay không.

## 14. Bài tập tự kiểm tra

1. Trong phương pháp kế toán, \(c_i\) và \(\hat c_i\) biểu diễn điều gì?
2. Số dư tín dụng \(B_i\) được cập nhật theo công thức nào?
3. Vì sao số dư phải không âm sau mọi tiền tố của chuỗi thao tác?
4. Nếu một thao tác có chi phí thực tế 7 nhưng chỉ thu phí khấu hao 3, trước thao tác cần tối thiểu bao nhiêu tín dụng để số dư không âm?
5. Trong ngăn xếp, vì sao tín dụng nên được gắn lên từng phần tử?
6. Nếu MultiPop lấy \(t\) phần tử, cần bao nhiêu tín dụng để trả chi phí lấy?
7. Trong bộ đếm nhị phân, nơi lưu tín dụng là gì và bit nào nhận tín dụng?
8. Vì sao mỗi bit 1 chỉ cần giữ một tín dụng cho lần chuyển về 0?
9. Trong mảng động tăng gấp đôi, vì sao có thể dùng một tài khoản chung?
10. Với phí khấu hao 3 cho mỗi lần append, tổng chi phí của \(n\) lần thêm được chặn bởi bao nhiêu?
11. Phương pháp kế toán khác phương pháp tổng hợp ở điểm nào?
12. Mối liên hệ giữa số dư tín dụng và hàm thế năng là gì?
13. Nếu cấu trúc bắt đầu với số dư tín dụng \(B_0>0\), công thức cận tổng chi phí thay đổi ra sao?
14. Vì sao phí khấu hao hằng số không có nghĩa mọi thao tác thực tế đều có thời gian hằng số?

**Đáp án gợi ý**

1. \(c_i\) là chi phí thực tế; \(\hat c_i\) là phí khấu hao được thu cho thao tác.
2. \(B_i=B_{i-1}+\hat c_i-c_i\).
3. Vì mọi công việc đã thực hiện phải được thanh toán bằng tín dụng đã thu trước; không được vay từ các thao tác tương lai.
4. Cần ít nhất 4 tín dụng trước thao tác; sau khi thu 3 và trả 7, số dư không âm.
5. Mỗi phần tử được pop tối đa một lần; tín dụng gắn với phần tử trả đúng chi phí pop của nó.
6. \(t\) tín dụng, mỗi phần tử bị lấy ra dùng một tín dụng.
7. Mỗi bit đang bằng 1 giữ một tín dụng; bit mới chuyển từ 0 thành 1 nhận tín dụng.
8. Tín dụng được dùng đúng lúc bit chuyển từ 1 thành 0; sau đó bit không còn tín dụng cho đến khi chuyển thành 1 lần nữa.
9. Chi phí mở rộng sao chép cả vùng mảng, nên khoản trả trước có thể được gom và rút ở cấp toàn cấu trúc.
10. Không quá \(3n\), với mô hình chi phí đã nêu và trạng thái ban đầu có số dư 0.
11. Phương pháp tổng hợp đếm trực tiếp tổng công việc; phương pháp kế toán gán phí từng thao tác và chỉ rõ nơi lưu tín dụng.
12. Số dư tín dụng có thể được biểu diễn bằng hàm thế năng của trạng thái; biến thiên thế năng chính là phần phí thu thêm hoặc rút ra ngoài chi phí thực tế.
13. \(\sum c_i\le B_0+\sum\hat c_i\).
14. Một thao tác đắt tiền có thể dùng tín dụng đã tích lũy từ nhiều thao tác trước; cận hằng số áp dụng cho phí khấu hao và tổng chuỗi.

## 15. Ghi nhớ

Phương pháp kế toán gán cho mỗi thao tác một khoản phí khấu hao. Phần phí chưa dùng được giữ dưới dạng tín dụng để trả cho công việc tương lai. Nếu số dư sau mọi tiền tố luôn không âm, ta có:

\[
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
\]

Hãy chỉ rõ tín dụng nằm ở đâu: trên phần tử ngăn xếp, trên bit 1 của bộ đếm, hay trong tài khoản chung của mảng động. Mỗi tín dụng chỉ được sử dụng một lần và phải trả cho đúng công việc đã dự kiến. Khi mọi thao tác được thu phí khấu hao hằng số, tổng chi phí của chuỗi thao tác là tuyến tính, dù một số thao tác riêng lẻ có thể rất đắt.
