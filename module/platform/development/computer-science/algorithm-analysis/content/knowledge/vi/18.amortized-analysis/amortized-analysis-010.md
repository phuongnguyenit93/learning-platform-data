# Điều kiện khoản tín dụng hợp lệ khi kết thúc mọi tiền tố thao tác

Trong phân tích khấu hao bằng phương pháp kế toán, mỗi thao tác được gán một khoản phí khấu hao. Khoản phí này có thể lớn hơn chi phí thực tế để tích lũy tín dụng cho tương lai, hoặc nhỏ hơn chi phí thực tế để dùng tín dụng đã tích lũy từ trước. Một phép phân tích chỉ hợp lệ khi tài khoản tín dụng không âm sau mỗi tiền tố của dãy thao tác.

Điều kiện này quan trọng vì chi phí của một thao tác đắt có thể được thanh toán bằng phần tín dụng do các thao tác trước đó để lại. Ta không được lấy tín dụng của thao tác tương lai để trả ngược cho một khoản chi đã xảy ra. Nếu tài khoản chỉ không âm ở cuối toàn bộ dãy nhưng âm ở một tiền tố giữa chừng, cách gán phí đã vay trước tín dụng tương lai và không phải một chứng minh kế toán hợp lệ với số dư ban đầu bằng 0.

Bài học này xây dựng bất biến số dư tín dụng, chứng minh cận chi phí cho mọi tiền tố, phân biệt điều kiện cuối dãy với điều kiện mọi tiền tố, liên hệ phương pháp kế toán với hàm thế năng, và áp dụng vào ngăn xếp cùng mảng động tăng gấp đôi dung lượng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa chi phí thực tế, phí khấu hao và số dư tín dụng.
- Viết công thức số dư sau tiền tố thứ \(t\).
- Phát biểu điều kiện cần để tài khoản tín dụng hợp lệ ở mọi thời điểm kết thúc thao tác.
- Chứng minh tổng chi phí thực tế của mọi tiền tố không vượt tổng phí khấu hao đã thu.
- Giải thích vì sao chỉ kiểm tra số dư cuối dãy là chưa đủ.
- Phân biệt tín dụng tích lũy, tín dụng được tiêu dùng và khoản nợ chưa được phép phát sinh.
- Thiết kế cách gán phí sao cho số dư không âm với mọi dãy thao tác hợp lệ.
- Liên hệ số dư tín dụng với hàm thế năng trong phương pháp thế năng.
- Phân tích các ví dụ ngăn xếp và mảng động bằng bất biến số dư.
- Sử dụng điều kiện tín dụng để suy ra cận khấu hao cho mỗi thao tác và cho cả tiền tố.

## 2. Mô hình chi phí và tài khoản tín dụng

Xét một dãy thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Với mỗi thao tác \(op_i\), đặt:

- \(c_i\): chi phí thực tế của thao tác thứ \(i\).
- \(\hat c_i\): phí khấu hao được gán cho thao tác thứ \(i\).
- \(B_i\): số dư tín dụng sau khi hoàn tất thao tác thứ \(i\).

Ta bắt đầu với tài khoản rỗng:

\[
B_0=0.
\]

Sau khi thực hiện một thao tác, ta thu phí khấu hao \(\hat c_i\) và thanh toán chi phí thực tế \(c_i\). Số dư mới là:

\[
\boxed{B_i=B_{i-1}+\hat c_i-c_i}.
\]

Có ba tình huống:

1. Nếu \(\hat c_i>c_i\), thao tác để lại tín dụng.
2. Nếu \(\hat c_i=c_i\), thao tác tự thanh toán vừa đủ.
3. Nếu \(\hat c_i<c_i\), thao tác phải dùng tín dụng đã có trong tài khoản.

Tín dụng không nhất thiết là tiền thật. Đây là cách ghi sổ để theo dõi phần chi phí đã được thanh toán trước và dành cho các thao tác tương lai.

### 2.1. Điều kiện hợp lệ ở mọi tiền tố

Một tiền tố độ dài \(t\) là dãy gồm \(t\) thao tác đầu tiên:

\[
\sigma_t=(op_1,\ldots,op_t).
\]

Phương pháp kế toán hợp lệ khi:

\[
\boxed{B_t\ge 0\quad\text{với mọi }t=0,1,\ldots,m.}
\]

Thay công thức số dư vào, ta được:

\[
\boxed{
\sum_{i=1}^{t}\hat c_i
\ge
\sum_{i=1}^{t}c_i
\quad\text{với mọi }t.
}
\]

Đây là điều kiện khoản tín dụng không âm sau khi kết thúc mọi tiền tố thao tác.

Nói cách khác, tổng phí khấu hao đã thu đến thời điểm \(t\) phải đủ trả toàn bộ chi phí thực tế đã phát sinh đến thời điểm đó. Phần chênh lệch còn lại là tín dụng có thể dùng cho tương lai.

### 2.2. Vì sao phải kiểm tra mọi tiền tố?

Một thao tác có chi phí lớn có thể cần tín dụng được tích lũy từ nhiều thao tác trước. Nếu tài khoản đã âm trước khi thao tác tương lai xuất hiện, ta đang sử dụng một khoản tiền chưa được thu.

Điều kiện mọi tiền tố ngăn việc vay tín dụng từ tương lai. Nó bảo đảm mọi thao tác trong dãy đều được thanh toán bằng phí đã thu từ chính thao tác đó hoặc các thao tác trước đó.

### 2.3. Bất biến số dư

Một cách trình bày tương đương là dùng bất biến:

> Sau mỗi tiền tố hợp lệ, số dư tín dụng bằng tổng phí khấu hao đã thu trừ tổng chi phí thực tế đã trả, và số dư đó không âm.

Ta chứng minh bất biến bằng quy nạp:

- Ban đầu \(B_0=0\), nên bất biến đúng.
- Giả sử sau thao tác \(i-1\), \(B_{i-1}\ge0\).
- Khi thao tác \(i\) kết thúc, số dư là \(B_i=B_{i-1}+\hat c_i-c_i\).
- Nếu cách gán phí bảo đảm \(B_i\ge0\) cho mọi thao tác hợp lệ, bất biến tiếp tục đúng.

Điểm cần chứng minh trong một phân tích cụ thể chính là bước cuối: mọi thao tác có thể xảy ra đều để lại số dư không âm.

## 3. Cận tổng chi phí cho từng tiền tố

Từ công thức:

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i)
\]

và điều kiện \(B_t\ge0\), ta suy ra:

\[
\boxed{
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
}
\]

cho mọi \(t\).

Đây là kết quả chính của phương pháp kế toán. Nó nói rằng tổng chi phí thực tế của bất kỳ tiền tố nào đều được chặn trên bởi tổng phí khấu hao đã gán cho tiền tố đó.

Nếu mỗi thao tác có phí khấu hao không vượt quá một hằng số \(a\):

\[
\hat c_i\le a,
\]

thì:

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
\le at.
\]

Do đó tổng chi phí của mọi tiền tố dài \(t\) là:

\[
O(t),
\]

và chi phí khấu hao trung bình trên mỗi thao tác không vượt quá \(a\).

### 3.1. Cận khấu hao không phải cận tốt nhất của từng thao tác

Một thao tác riêng lẻ có thể có chi phí thực tế lớn hơn \(a\). Điều đó không mâu thuẫn với cận khấu hao nếu tài khoản đã có đủ tín dụng.

Ví dụ, một thao tác có chi phí thực tế 8 nhưng được gán phí 3 có thể hợp lệ nếu trước đó đã tích lũy ít nhất 5 tín dụng. Khi hoàn tất thao tác, số dư vẫn không âm.

Vì vậy, cận khấu hao giới hạn chi phí trung bình của mọi tiền tố, chứ không khẳng định mỗi thao tác đều có chi phí thực tế không vượt \(a\).

### 3.2. Bảo đảm cho mọi dãy thao tác

Khi phân tích một cấu trúc dữ liệu, ta thường muốn bảo đảm cho mọi dãy thao tác hợp lệ, không chỉ một dãy cụ thể.

Khi đó, cách gán phí phải đi kèm một lập luận rằng số dư không âm sau mọi thao tác có thể xuất hiện trong mọi dãy hợp lệ.

Một bảng số dư cho một ví dụ chỉ chứng minh tính hợp lệ của dãy đó. Muốn có định lý tổng quát, cần mô tả trạng thái cấu trúc dữ liệu và chứng minh bất biến số dư từ trạng thái ban đầu đến mọi trạng thái có thể đạt được.

## 4. Điều kiện cuối dãy khác điều kiện mọi tiền tố

Kiểm tra duy nhất \(B_m\ge0\) ở cuối dãy là chưa đủ. Một tài khoản có thể âm trong một khoảng thời gian rồi dương trở lại nhờ các khoản phí thu sau đó.

Xét hai thao tác có chi phí và phí khấu hao như sau:

| Thao tác | Chi phí thực tế \(c_i\) | Phí khấu hao \(\hat c_i\) | Số dư sau thao tác |
|---|---:|---:|---:|
| 1 | 8 | 3 | -5 |
| 2 | 1 | 6 | 0 |

Tổng chi phí thực tế là:

\[
8+1=9.
\]

Tổng phí khấu hao cũng là:

\[
3+6=9.
\]

Số dư cuối cùng bằng 0, nhưng sau thao tác đầu tiên:

\[
B_1=3-8=-5.
\]

Cách gán phí này không hợp lệ khi tài khoản ban đầu bằng 0. Thao tác thứ nhất đã cần vay 5 tín dụng từ khoản phí của thao tác thứ hai.

### 4.1. Vì sao khoản phí tương lai không thể trả cho quá khứ?

Trong mô hình kế toán, chi phí thực tế được phát sinh khi thao tác thực hiện. Tín dụng chỉ có thể được tích lũy từ những khoản phí đã thu.

Nếu số dư âm sau một tiền tố, ta không thể giải thích chi phí của tiền tố đó bằng phí chưa thu. Một khoản phí trong tương lai có thể làm số dư cuối dãy dương, nhưng không sửa được sự thiếu hụt đã xảy ra ở thời điểm trước.

### 4.2. Khi nào có thể bắt đầu với tín dụng ban đầu?

Một số phân tích cho phép cấu trúc dữ liệu bắt đầu với một khoản tín dụng dự trữ \(B_0>0\). Khi đó điều kiện trở thành:

\[
B_0+\sum_{i=1}^{t}(\hat c_i-c_i)\ge0
\]

với mọi tiền tố \(t\).

Cận tổng chi phí tương ứng là:

\[
\sum_{i=1}^{t}c_i
\le
B_0+\sum_{i=1}^{t}\hat c_i.
\]

Khoản tín dụng ban đầu phải được nêu rõ và tính vào cận. Không được ngầm giả định có dự trữ ban đầu nếu mô hình bài toán không cung cấp.

## 5. Quy trình thiết kế một cách gán phí hợp lệ

Khi xây dựng phương pháp kế toán cho một cấu trúc dữ liệu, có thể thực hiện theo các bước:

1. **Xác định chi phí thực tế.** Chọn mô hình đếm thao tác như số lần ghi phần tử, số lần sao chép, số phép so sánh hoặc tổng trọng số thao tác.
2. **Liệt kê các loại thao tác.** Ví dụ thêm, xóa, tìm kiếm, tăng dung lượng hoặc gộp dữ liệu.
3. **Chọn phí khấu hao.** Gán một khoản phí cho từng loại thao tác hoặc cho từng trạng thái cụ thể.
4. **Xác định nơi giữ tín dụng.** Tín dụng có thể nằm trong tài khoản chung hoặc gắn với đối tượng cụ thể.
5. **Quy định cách tiêu dùng tín dụng.** Mỗi chi phí tương lai phải được thanh toán bằng tín dụng đã tồn tại.
6. **Viết công thức cập nhật số dư.** Dùng \(B_i=B_{i-1}+\hat c_i-c_i\).
7. **Chọn bất biến trạng thái.** Mô tả số dư qua số phần tử, dung lượng, số bit 1 hoặc trạng thái khác của cấu trúc.
8. **Chứng minh cơ sở.** Kiểm tra số dư ban đầu không âm.
9. **Chứng minh bước duy trì.** Với từng loại thao tác, chứng minh số dư sau thao tác vẫn không âm.
10. **Suy ra cận tiền tố.** Cộng công thức số dư để chặn tổng chi phí thực tế bằng tổng phí khấu hao.

Một cách gán phí chỉ có vẻ hợp lý ở một vài ví dụ là chưa đủ. Bước quan trọng nhất là chứng minh bất biến số dư được duy trì với mọi thao tác hợp lệ.

## 6. Tín dụng chung và tín dụng gắn với đối tượng

Có hai cách tổ chức sổ tín dụng thường gặp.

### 6.1. Tài khoản tín dụng chung

Mọi khoản tín dụng được đưa vào một quỹ chung. Một thao tác đắt có thể dùng bất kỳ tín dụng nào đã tích lũy trước đó.

Ưu điểm là chứng minh thường chỉ cần theo dõi một số dư:

\[
B_t\ge0.
\]

Cách này phù hợp khi các khoản tín dụng có thể thay thế nhau và không phụ thuộc vào danh tính của phần tử đã tạo ra chúng.

### 6.2. Tín dụng gắn với đối tượng

Tín dụng được đặt trên từng phần tử hoặc từng thành phần của cấu trúc dữ liệu. Khi một thao tác tương lai tác động đến đối tượng đó, nó dùng tín dụng gắn với đối tượng.

Ví dụ, mỗi phần tử trong ngăn xếp có thể giữ một tín dụng để thanh toán chi phí lấy phần tử ra khỏi ngăn xếp.

Cách này giúp giải thích vì sao một thao tác tương lai có thể được thanh toán. Tuy nhiên, cần bảo đảm:

- Mỗi tín dụng chỉ được tiêu dùng một lần.
- Đối tượng bị xóa không mang tín dụng đã tiêu dùng sang thao tác khác.
- Tín dụng được gắn đúng đối tượng có thể phát sinh chi phí.
- Tổng tín dụng của mọi đối tượng bằng số dư được dùng trong chứng minh.

Nếu tín dụng không thể chuyển giữa các đối tượng, một tài khoản tổng không âm chưa chắc đã đủ để chứng minh từng đối tượng có thể tự thanh toán. Khi đó cần kiểm tra cả ràng buộc phân bổ tín dụng.

## 7. Ví dụ 1: Ngăn xếp với PUSH, POP và MULTIPOP

Xét ngăn xếp hỗ trợ ba thao tác:

- PUSH: thêm một phần tử lên đỉnh.
- POP: lấy một phần tử khỏi đỉnh nếu ngăn xếp không rỗng.
- MULTIPOP(k): lấy tối đa \(k\) phần tử khỏi đỉnh.

Dùng mô hình chi phí đếm số phần tử được ghi hoặc lấy ra:

- PUSH có chi phí thực tế 1.
- POP lấy một phần tử có chi phí 1.
- MULTIPOP lấy \(r\) phần tử có chi phí \(r\).
- POP hoặc MULTIPOP trên ngăn xếp rỗng là thao tác không làm thay đổi dữ liệu và có chi phí 0 trong mô hình này.

### 7.1. Gán tín dụng

Ta gán phí khấu hao:

| Thao tác | Chi phí thực tế | Phí khấu hao |
|---|---:|---:|
| PUSH | 1 | 2 |
| POP lấy một phần tử | 1 | 0 |
| MULTIPOP lấy \(r\) phần tử | \(r\) | 0 |

Mỗi lần PUSH trả 2 đơn vị:

- 1 đơn vị thanh toán chi phí thêm phần tử.
- 1 đơn vị được gắn vào phần tử mới như tín dụng dành cho lúc phần tử bị lấy ra.

Khi POP hoặc MULTIPOP lấy một phần tử, tín dụng gắn với phần tử đó được dùng để thanh toán chi phí lấy ra.

### 7.2. Bất biến số dư

Gọi \(s_i\) là số phần tử trong ngăn xếp sau tiền tố thứ \(i\).

Ta có bất biến:

\[
\boxed{B_i=s_i.}
\]

Ban đầu, ngăn xếp rỗng và \(B_0=0\), nên bất biến đúng.

- Với PUSH: chi phí thực tế là 1, phí khấu hao là 2. Số dư tăng 1; số phần tử cũng tăng 1.
- Với POP: chi phí thực tế là 1, phí khấu hao là 0. Số dư giảm 1; số phần tử cũng giảm 1. Tín dụng trên phần tử bị lấy ra thanh toán chi phí.
- Với MULTIPOP lấy \(r\) phần tử: chi phí thực tế là \(r\), phí khấu hao là 0. Số dư giảm \(r\); số phần tử cũng giảm \(r\). Mỗi phần tử bị lấy ra dùng một tín dụng.

Do đó bất biến luôn được duy trì. Vì số phần tử không âm:

\[
B_i=s_i\ge0
\]

sau mọi tiền tố thao tác.

### 7.3. Cận tổng chi phí

Với dãy có \(p\) lần PUSH, tổng phí khấu hao là:

\[
2p.
\]

Vì số dư không âm, tổng chi phí thực tế của mọi tiền tố không vượt tổng phí khấu hao của tiền tố đó:

\[
\sum c_i\le2p.
\]

Mỗi thao tác PUSH, POP hoặc MULTIPOP đều có phí khấu hao không quá 2. Nếu có \(t\) thao tác, ta cũng có cận đơn giản:

\[
\sum_{i=1}^{t}c_i\le2t.
\]

Điều này giải thích vì sao MULTIPOP có thể lấy nhiều phần tử trong một lần mà chi phí khấu hao vẫn hằng số theo số thao tác. Một lần MULTIPOP có thể tốn \(O(n)\) trong trường hợp riêng lẻ, nhưng các phần tử bị lấy ra đã được PUSH trước đó và mỗi phần tử chỉ có thể bị lấy ra một lần.

## 8. Ví dụ 2: Mảng động tăng gấp đôi dung lượng

Xét một mảng động có dung lượng ban đầu 1. Khi mảng đầy và cần thêm phần tử, ta cấp phát mảng mới có dung lượng gấp đôi rồi sao chép toàn bộ phần tử cũ sang vùng nhớ mới.

Mô hình chi phí:

- Ghi phần tử mới: 1 đơn vị.
- Sao chép một phần tử cũ khi mở rộng: 1 đơn vị.
- Khi chưa đầy, thao tác thêm chỉ cần ghi phần tử mới.
- Khi đầy ở dung lượng \(m\), thao tác thêm cần sao chép \(m\) phần tử rồi ghi phần tử mới, tổng chi phí \(m+1\).

Một lần thêm ở thời điểm mở rộng có chi phí lớn, nhưng các lần thêm trước đã trả phí khấu hao để tích lũy tín dụng.

### 8.1. Gán phí khấu hao bằng 3

Ta gán mỗi thao tác thêm một phần tử phí khấu hao:

\[
\hat c_i=3.
\]

Mỗi lần thêm:

- 1 đơn vị trả cho thao tác ghi phần tử mới.
- 2 đơn vị còn lại được đưa vào tài khoản tín dụng chung.

Khi cần mở rộng, tài khoản dùng tín dụng đã tích lũy để thanh toán việc sao chép các phần tử cũ.

### 8.2. Chứng minh số dư không âm cho mọi tiền tố

Sau \(t\) lần thêm, tổng chi phí thực tế gồm:

\[
C_t=t+M_t,
\]

trong đó \(M_t\) là tổng số phần tử đã được sao chép trong các lần mở rộng xảy ra trong tiền tố đó.

Dung lượng tăng theo các lũy thừa của 2. Các lần mở rộng sao chép lần lượt:

\[
1,2,4,\ldots,2^r
\]

phần tử, nếu lần mở rộng cuối cùng trong tiền tố có dung lượng cũ \(2^r\).

Tổng số phần tử được sao chép là:

\[
M_t=1+2+4+\cdots+2^r
=2^{r+1}-1.
\]

Lần mở rộng với dung lượng cũ \(2^r\) chỉ có thể xảy ra khi số lần thêm đã đạt ít nhất \(2^r+1\). Vì thế:

\[
t\ge2^r+1.
\]

Suy ra:

\[
M_t=2^{r+1}-1<2t.
\]

Nếu tiền tố chưa có lần mở rộng nào thì \(M_t=0\), bất đẳng thức cũng đúng.

Do đó, với mọi tiền tố:

\[
C_t=t+M_t<3t.
\]

Tổng phí khấu hao đã thu là \(3t\), nên:

\[
B_t=3t-C_t>0
\]

sau mọi tiền tố có ít nhất một thao tác. Với tiền tố rỗng, \(B_0=0\).

Vậy cách gán phí 3 cho mỗi lần thêm là hợp lệ ở mọi tiền tố.

### 8.3. Cách nhìn bằng số dư tín dụng

Tài khoản tín dụng chung không cần gắn từng đồng tín dụng với một phần tử cụ thể. Mỗi lần thêm, tài khoản nhận 2 đơn vị sau khi đã trả chi phí ghi phần tử mới.

Khi mở rộng, tài khoản trả chi phí sao chép các phần tử đang có. Chứng minh tổng ở trên cho thấy số tín dụng tích lũy từ các lần thêm trước luôn đủ trả chi phí sao chép ở mọi lần mở rộng.

Điểm quan trọng là tín dụng được tích lũy trước thời điểm mở rộng. Ta không cần giả định thao tác thêm đang gây mở rộng có thể sử dụng phí của các thao tác trong tương lai.

## 9. Liên hệ với phương pháp thế năng

Phương pháp thế năng mô tả cùng nguyên tắc bằng một hàm số gắn với trạng thái cấu trúc dữ liệu.

Gọi \(S_i\) là trạng thái sau thao tác thứ \(i\). Chọn hàm thế năng:

\[
\Phi(S_i)\ge0
\]

cho mọi trạng thái có thể đạt được, và thường chọn:

\[
\Phi(S_0)=0.
\]

Định nghĩa chi phí khấu hao:

\[
\boxed{
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
}
\]

Nếu thế năng tăng, thao tác tích lũy năng lượng cho tương lai. Nếu thế năng giảm, thao tác dùng phần năng lượng đã tích lũy để trả cho chi phí thực tế.

### 9.1. Chứng minh bằng tổng rút gọn

Cộng chi phí khấu hao của \(t\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{t}\hat c_i
&=\sum_{i=1}^{t}
\left(c_i+\Phi(S_i)-\Phi(S_{i-1})\right)\\
&=\sum_{i=1}^{t}c_i+\Phi(S_t)-\Phi(S_0).
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu nhau. Nếu \(\Phi(S_0)=0\) và \(\Phi(S_t)\ge0\), ta có:

\[
\sum_{i=1}^{t}c_i
=
\sum_{i=1}^{t}\hat c_i-\Phi(S_t)
\le
\sum_{i=1}^{t}\hat c_i.
\]

Vì điều kiện \(\Phi(S_t)\ge0\) đúng với mọi trạng thái có thể đạt được, bất đẳng thức đúng với mọi tiền tố.

### 9.2. Số dư tín dụng chính là thế năng

Trong cách diễn giải kế toán, ta có thể đặt:

\[
B_i=\Phi(S_i).
\]

Khi đó công thức số dư:

\[
B_i=B_{i-1}+\hat c_i-c_i
\]

trở thành:

\[
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
\]

Vì thế, phương pháp kế toán và phương pháp thế năng là hai cách mô tả cùng một nguyên tắc:

- Kế toán theo dõi tín dụng đã tích lũy.
- Thế năng gán một giá trị cho trạng thái để biểu diễn lượng tín dụng đó.

### 9.3. Điều kiện không âm của hàm thế năng

Nếu hàm thế năng âm ở một trạng thái có thể đạt được, nó không thể trực tiếp được hiểu là số tín dụng không âm trong tài khoản với số dư ban đầu bằng 0.

Một hàm thế năng có thể vẫn tạo ra một công thức đại số hữu ích, nhưng để dùng nó làm chứng minh khấu hao chuẩn, cần bảo đảm:

\[
\Phi(S_0)=0,\qquad \Phi(S)\ge0
\]

cho mọi trạng thái có thể đạt được.

Nếu dùng một thế năng ban đầu khác 0, phải đưa lượng thế năng ban đầu vào cận:

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i+\Phi(S_0).
\]

Không nên bỏ qua hằng số ban đầu này khi diễn giải kết quả.

## 10. Cách xây dựng hàm thế năng từ tín dụng

Một cách tìm hàm thế năng là bắt đầu từ sổ tín dụng của phương pháp kế toán.

1. Xác định những chi phí tương lai mà cấu trúc dữ liệu có thể phải trả.
2. Xác định các thao tác hiện tại có thể thu trước tín dụng cho những chi phí đó.
3. Đếm lượng tín dụng còn lại trong mỗi trạng thái.
4. Biểu diễn tổng tín dụng bằng một hàm của trạng thái.
5. Kiểm tra hàm bằng điều kiện ban đầu và tính không âm.
6. Thay hàm vào công thức chi phí khấu hao.
7. Chứng minh chi phí khấu hao của từng loại thao tác có cận mong muốn.

Ví dụ, trong ngăn xếp, mỗi phần tử đang nằm trong ngăn xếp giữ một tín dụng. Tổng tín dụng bằng số phần tử, nên chọn:

\[
\Phi(S)=|S|.
\]

Với mảng động tăng gấp đôi, một hàm thế năng phù hợp có thể được biểu diễn theo số phần tử \(n\) và dung lượng \(m\):

\[
\Phi(n,m)=2n-m+1
\]

với trạng thái ban đầu có dung lượng 1 và \(n=0\). Hàm này không âm trên các trạng thái có thể đạt được của chiến lược tăng gấp đôi. Nó cho chi phí khấu hao bằng 3 cho mỗi lần thêm theo mô hình đã nêu.

### 10.1. Kiểm tra hàm thế năng của mảng động

Ta kiểm tra công thức trên cho thao tác thêm phần tử. Gọi \(n\) là số phần tử hiện có và \(m\) là dung lượng mảng.

Trạng thái ban đầu có \(n=0,m=1\), nên:

\[
\Phi(0,1)=2\cdot0-1+1=0.
\]

Hàm thế năng cũng không âm ở mọi trạng thái có thể đạt được. Khi dung lượng là 1, số phần tử chỉ có thể là 0 hoặc 1. Sau mỗi lần mở rộng từ dung lượng \(m/2\) lên \(m\), số phần tử ngay sau lần mở rộng là \(m/2+1\), rồi tăng dần đến \(m\). Vì vậy với \(m\ge2\), ta có \(n\ge m/2+1\), suy ra:

\[
\Phi(n,m)=2n-m+1\ge3.
\]

Xét hai trường hợp của thao tác thêm:

**Không cần mở rộng.** Chi phí thực tế là \(c=1\), số phần tử tăng từ \(n\) lên \(n+1\), dung lượng giữ nguyên. Do đó:

\[
\Delta\Phi=2(n+1)-m+1-(2n-m+1)=2.
\]

Chi phí khấu hao:

\[
\hat c=c+\Delta\Phi=1+2=3.
\]

**Cần mở rộng.** Trước thao tác, mảng đầy nên \(n=m\). Ta sao chép \(m\) phần tử và ghi phần tử mới, vì vậy chi phí thực tế là \(c=m+1\). Sau thao tác, số phần tử là \(m+1\) và dung lượng mới là \(2m\). Thế năng trước và sau lần lượt là:

\[
\Phi_{\text{trước}}=2m-m+1=m+1,
\]

\[
\Phi_{\text{sau}}=2(m+1)-2m+1=3.
\]

Vì vậy:

\[
\Delta\Phi=3-(m+1)=2-m,
\]

và chi phí khấu hao:

\[
\hat c=(m+1)+(2-m)=3.
\]

Cả hai trường hợp đều có chi phí khấu hao bằng 3, còn thế năng không âm ở mọi trạng thái đạt được. Theo tổng rút gọn, tổng chi phí thực tế của mọi tiền tố không vượt \(3t\), đúng với chứng minh bằng tài khoản tín dụng ở phần trước.

## 11. Ví dụ số dư theo từng tiền tố

Giả sử một dãy thao tác có chi phí thực tế:

\[
(c_1,c_2,c_3,c_4)=(1,4,1,3)
\]

và ta gán phí khấu hao:

\[
(\hat c_1,\hat c_2,\hat c_3,\hat c_4)=(2,2,2,3).
\]

Ta tính số dư lần lượt:

\[
B_0=0.
\]

\[
B_1=0+2-1=1.
\]

\[
B_2=1+2-4=-1.
\]

\[
B_3=-1+2-1=0.
\]

\[
B_4=0+3-3=0.
\]

Dù số dư cuối bằng 0, số dư sau tiền tố thứ hai âm. Do đó cách gán phí không hợp lệ với tài khoản ban đầu rỗng.

Nếu muốn thao tác thứ hai có chi phí 4, cần có ít nhất 2 tín dụng sau thao tác thứ nhất khi phí khấu hao của thao tác thứ hai là 2. Có thể tăng phí của thao tác thứ nhất hoặc thay đổi cách phân bổ phí giữa các thao tác, miễn là bất biến không âm được duy trì cho mọi tiền tố.

Ví dụ này cho thấy chỉ nhìn tổng chi phí và tổng phí của cả dãy có thể bỏ sót một vi phạm ở giữa.

## 12. Điều kiện theo từng loại thao tác

Trong thực tế, cấu trúc dữ liệu thường có nhiều loại thao tác. Ta có thể xây dựng bảng kiểm tra cho từng loại.

| Loại thao tác | Chi phí thực tế | Phí khấu hao | Tác động đến số dư |
|---|---|---|---|
| Thao tác rẻ | Nhỏ | Có thể lớn hơn chi phí | Tích lũy tín dụng |
| Thao tác có chi phí tương đương | Gần bằng phí | Bằng hoặc gần chi phí | Số dư ít thay đổi |
| Thao tác đắt | Lớn | Có thể nhỏ hơn chi phí | Tiêu dùng tín dụng trước đó |
| Thao tác không thay đổi cấu trúc | Có thể bằng 0 hoặc hằng số | Phụ thuộc mô hình | Có thể tích lũy hoặc không đổi tín dụng |

Với mỗi loại thao tác, cần kiểm tra:

\[
B_{\text{mới}}=B_{\text{cũ}}+\hat c-c\ge0.
\]

Nếu chi phí thao tác phụ thuộc trạng thái, phí khấu hao cũng có thể phụ thuộc trạng thái. Khi đó cần chứng minh bất đẳng thức cho mọi trạng thái hợp lệ, không chỉ cho một kích thước đầu vào cụ thể.

## 13. Tín dụng có thể được tiêu dùng nhiều lần không?

Không. Một khoản tín dụng chỉ có thể thanh toán một lần cho một đơn vị chi phí.

Nếu một thao tác cần 5 đơn vị chi phí và ta dùng 3 tín dụng để thanh toán, số dư phải giảm đúng 3 đơn vị. Không thể tiếp tục dùng chính 3 tín dụng đó để trả cho thao tác khác.

Khi tín dụng gắn với phần tử, việc xóa phần tử thường đồng thời tiêu dùng hoặc hủy tín dụng gắn với nó. Nếu phần tử bị sao chép, cần xác định tín dụng có được chuyển sang bản sao hay không. Không được nhân đôi tín dụng chỉ vì dữ liệu được nhân đôi.

Khi tín dụng nằm trong tài khoản chung, chỉ cần theo dõi tổng số dư, nhưng vẫn phải bảo đảm không có khoản chi nào làm số dư âm.

### 13.1. Tín dụng không phải là số lần thao tác tương lai chắc chắn xảy ra

Một phần tử có thể được thêm rồi không bao giờ bị xóa trong dãy thao tác đang xét. Tín dụng gắn với nó vẫn nằm trong tài khoản khi dãy kết thúc.

Điều đó không làm chứng minh sai. Phương pháp khấu hao chỉ cần tổng chi phí thực tế không vượt tổng phí đã thu. Tín dụng còn lại có thể được giữ cho những thao tác tương lai ngoài tiền tố hiện tại.

### 13.2. Dãy kết thúc khi tài khoản còn dư

Không yêu cầu số dư cuối phải bằng 0. Điều kiện hợp lệ chỉ yêu cầu:

\[
B_t\ge0.
\]

Số dư dương nghĩa là đã thu nhiều phí khấu hao hơn chi phí thực tế cần trả trong tiền tố. Phần dư là khoản dự trữ hợp lệ.

## 14. Phân biệt phân tích khấu hao và phân tích kỳ vọng

Phân tích khấu hao và phân tích kỳ vọng đều có thể cho một chi phí trung bình nhỏ, nhưng chúng dựa trên lập luận khác nhau.

| Khía cạnh | Phân tích khấu hao | Phân tích kỳ vọng |
|---|---|---|
| Nền tảng | Tổng chi phí của mọi dãy thao tác hợp lệ | Kỳ vọng theo phân phối xác suất |
| Điều kiện chính | Số dư tín dụng không âm ở mọi tiền tố hoặc thế năng không âm | Mô hình xác suất được xác định |
| Phụ thuộc phân phối | Không cần phân phối xác suất | Có |
| Bảo đảm | Cận tổng cho mọi dãy hợp lệ nếu chứng minh đúng | Cận trung bình theo mô hình xác suất |
| Thao tác đắt riêng lẻ | Có thể được trả bằng tín dụng trước đó | Có thể xuất hiện với xác suất nhỏ |

Một dãy thao tác có thể có một thao tác đắt nhưng vẫn có cận khấu hao nhỏ vì các thao tác trước đã tích lũy tín dụng. Không cần giả định thao tác đắt hiếm khi xảy ra.

Ngược lại, một phân tích kỳ vọng có thể cho chi phí trung bình nhỏ nhờ xác suất xảy ra thấp, dù không có bất biến tín dụng nào bảo đảm cận cho mọi dãy.

## 15. Những lỗi thường gặp

- **Chỉ kiểm tra số dư cuối dãy.** Phải kiểm tra số dư sau mọi tiền tố.
- **Cho phép số dư âm tạm thời.** Điều đó có nghĩa thao tác hiện tại đang vay tín dụng tương lai.
- **Không nêu số dư ban đầu.** Cần xác định tài khoản bắt đầu bằng 0 hay có khoản dự trữ được cấp trước.
- **Gán phí mà không xác định chi phí thực tế.** Không thể chứng minh số dư nếu chưa có mô hình chi phí.
- **Không chỉ rõ nơi lưu tín dụng.** Cần biết tín dụng là quỹ chung hay gắn với từng phần tử.
- **Dùng một tín dụng nhiều lần.** Mỗi khoản chỉ được tiêu dùng một lần.
- **Cho rằng thao tác đắt phải có phí khấu hao cao bằng chi phí thực tế.** Tín dụng trước đó có thể trả phần chênh lệch.
- **Cho rằng phí khấu hao luôn phải bằng chi phí thực tế.** Phần chênh lệch được tích lũy hoặc tiêu dùng là cơ chế cốt lõi.
- **Dùng ví dụ hữu hạn thay cho chứng minh tổng quát.** Cần chứng minh số dư không âm cho mọi thao tác hợp lệ.
- **Nhầm cận khấu hao với cận xấu nhất từng thao tác.** Một thao tác riêng lẻ vẫn có thể đắt.
- **Bỏ qua trạng thái ban đầu trong phương pháp thế năng.** Nếu thế năng ban đầu khác 0, phải tính khoản đó vào cận.
- **Dùng hàm thế năng âm mà vẫn gọi nó là tín dụng.** Tín dụng phải không âm; cần chuẩn hóa hoặc đưa dự trữ ban đầu vào mô hình.
- **Nhầm phân tích khấu hao với phân tích kỳ vọng.** Khấu hao không cần phân phối xác suất để bảo đảm tổng chi phí cho mọi dãy hợp lệ.

## 16. Bài tập tự kiểm tra

### Bài 1: Điều kiện số dư

Viết công thức số dư sau tiền tố thứ \(t\) nếu tài khoản ban đầu bằng 0.

**Lời giải.**

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i).
\]

Điều kiện hợp lệ là \(B_t\ge0\) với mọi \(t\).

### Bài 2: Kiểm tra một cách gán phí

Một dãy có hai thao tác với chi phí thực tế là 6 và 2. Phí khấu hao lần lượt là 4 và 4. Cách gán phí có hợp lệ không?

**Lời giải.**

Sau thao tác đầu:

\[
B_1=4-6=-2.
\]

Số dư âm nên cách gán phí không hợp lệ với số dư ban đầu bằng 0, dù số dư cuối bằng 0.

### Bài 3: Cận tổng chi phí

Nếu mỗi thao tác có phí khấu hao không vượt quá 5 và số dư không âm ở mọi tiền tố, tổng chi phí thực tế của \(t\) thao tác bị chặn bởi bao nhiêu?

**Lời giải.**

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
\le5t.
\]

### Bài 4: Ngăn xếp

Trong mô hình ngăn xếp, mỗi PUSH có chi phí thực tế 1 và phí khấu hao 2. Mỗi POP có chi phí thực tế 1 và phí khấu hao 0. Tín dụng còn lại sau một tiền tố bằng đại lượng nào?

**Lời giải.** Tín dụng còn lại bằng số phần tử hiện có trong ngăn xếp. Mỗi phần tử đang nằm trong ngăn xếp giữ một tín dụng để thanh toán khi bị lấy ra.

### Bài 5: Mảng động

Một mảng động tăng gấp đôi dung lượng khi đầy. Nếu mỗi lần thêm được thu phí khấu hao 3, một phần trả cho ghi phần tử mới và phần còn lại dùng cho mục đích gì?

**Lời giải.** Một đơn vị thanh toán ghi phần tử mới; hai đơn vị còn lại tích lũy trong tài khoản chung để thanh toán chi phí sao chép các phần tử khi mở rộng dung lượng.

### Bài 6: Phương pháp thế năng

Viết công thức chi phí khấu hao theo hàm thế năng.

**Lời giải.**

\[
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
\]

Nếu \(\Phi(S_0)=0\) và \(\Phi(S_i)\ge0\) cho mọi trạng thái có thể đạt được, tổng chi phí thực tế của mọi tiền tố không vượt tổng chi phí khấu hao.

### Bài 7: Tín dụng ban đầu

Nếu tài khoản có \(B_0=4\) tín dụng ban đầu, điều kiện hợp lệ và cận tổng chi phí thay đổi thế nào?

**Lời giải.**

\[
B_0+\sum_{i=1}^{t}(\hat c_i-c_i)\ge0.
\]

Do đó:

\[
\sum_{i=1}^{t}c_i
\le
4+\sum_{i=1}^{t}\hat c_i.
\]

Khoản dự trữ ban đầu phải được tính rõ trong cận.

### Bài 8: Khấu hao hay kỳ vọng?

Một thuật toán có chi phí tổng được chứng minh không vượt \(7t\) cho mọi dãy thao tác hợp lệ. Đây là kết quả khấu hao hay kỳ vọng?

**Lời giải.** Đây là cận khấu hao nếu chứng minh dựa trên cách gán phí hợp lệ hoặc hàm thế năng không âm. Không cần phân phối xác suất để có bảo đảm cho mọi dãy thao tác.

## 17. Quy trình kiểm tra một chứng minh tín dụng

Trước khi kết luận một cách gán phí hợp lệ, hãy tự kiểm tra:

- Tài khoản bắt đầu với số dư nào?
- Chi phí thực tế của mỗi thao tác đã được định nghĩa rõ chưa?
- Phí khấu hao được thu ở thời điểm nào?
- Công thức cập nhật số dư có nhất quán không?
- Số dư sau thao tác đầu tiên có không âm không?
- Với từng loại thao tác, có thể chứng minh số dư mới không âm không?
- Tín dụng đã tiêu dùng có bị dùng lại không?
- Tín dụng gắn với đối tượng có còn hợp lệ khi đối tượng bị xóa hoặc di chuyển không?
- Điều kiện được chứng minh cho mọi trạng thái có thể đạt được hay chỉ một ví dụ?
- Tổng chi phí của từng tiền tố có thực sự được chặn bởi tổng phí đã thu không?
- Nếu dùng hàm thế năng, giá trị ban đầu và tính không âm trên mọi trạng thái đã được kiểm tra chưa?

Nếu tất cả điều kiện đều được đáp ứng, cách gán phí cung cấp một chứng minh khấu hao hợp lệ.

## 18. Kết luận

Trong phương pháp kế toán, tín dụng được tích lũy khi phí khấu hao lớn hơn chi phí thực tế và được tiêu dùng khi một thao tác đắt hơn khoản phí của chính nó. Điều kiện cốt lõi là số dư phải không âm sau khi kết thúc mọi tiền tố thao tác:

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i)\ge0.
\]

Điều kiện này bảo đảm tổng chi phí thực tế của mọi tiền tố không vượt tổng phí khấu hao đã thu. Chỉ kiểm tra số dư cuối dãy là chưa đủ vì một số dư âm ở giữa dãy thể hiện việc vay tín dụng từ tương lai.

Phương pháp thế năng diễn đạt cùng nguyên tắc bằng một hàm không âm trên mọi trạng thái có thể đạt được. Ví dụ ngăn xếp cho thấy tín dụng có thể gắn với từng phần tử; ví dụ mảng động cho thấy một tài khoản chung có thể thanh toán chi phí sao chép lớn khi tăng dung lượng. Khi thiết kế chứng minh, cần xác định rõ chi phí thực tế, phí khấu hao, số dư ban đầu, cách lưu và tiêu dùng tín dụng, rồi chứng minh bất biến cho mọi thao tác hợp lệ.
