# Phân biệt đúng bộ phận với đúng toàn phần

Một chương trình có thể thỏa lời hứa “nếu trả kết quả thì kết quả đúng” nhưng vẫn chạy mãi trên một số đầu vào. Ngược lại, một chương trình có thể kết thúc rất nhanh và trả kết quả sai.

Vì vậy, khi chứng minh tính đúng đắn, cần phân biệt:

- **Đúng bộ phận:** mọi lần thực thi kết thúc bình thường từ đầu vào hợp lệ đều cho kết quả đáp ứng đặc tả.
- **Đúng toàn phần:** chương trình kết thúc bình thường và cho kết quả đáp ứng đặc tả trên mọi đầu vào hợp lệ.

Đúng toàn phần kết hợp hai nghĩa vụ: tính đúng của kết quả và sự kết thúc. Bất biến thường giúp chứng minh nghĩa vụ đầu; một đại lượng giảm trong miền có thứ tự tốt thường giúp chứng minh nghĩa vụ sau.

## 1. Tiền điều kiện, chương trình và hậu điều kiện

Giả sử:

- $P$ là tiền điều kiện trên trạng thái đầu.
- $C$ là chương trình.
- $Q$ là hậu điều kiện trên trạng thái kết thúc.

Bộ ba Hoare thường được viết:

$$
\{P\}\ C\ \{Q\}.
$$

Trong bài, khi cần phân biệt, ta ghi rõ bộ ba đang được hiểu theo tính đúng bộ phận hay toàn phần.

Ta xét các chương trình trong mô hình đã xác định, với phép toán và truy cập dữ liệu hợp lệ trên các trạng thái dùng trong chứng minh. Nếu chương trình có ngoại lệ hoặc kết thúc do lỗi, các hành vi đó cần được mô tả riêng trong đặc tả; không nên coi chúng như một lần trả kết quả thành công.

### 1.1. Ý nghĩa đúng bộ phận

$$
\{P\}\ C\ \{Q\}\quad\text{đúng bộ phận}
$$

nghĩa là:

> Nếu bắt đầu ở trạng thái thỏa $P$, và chương trình kết thúc bình thường, thì trạng thái cuối thỏa $Q$.

Định nghĩa này không khẳng định chương trình sẽ kết thúc.

### 1.2. Ý nghĩa đúng toàn phần

$$
\{P\}\ C\ \{Q\}\quad\text{đúng toàn phần}
$$

nghĩa là:

> Với mọi trạng thái đầu thỏa $P$, chương trình kết thúc bình thường sau hữu hạn bước và trạng thái cuối thỏa $Q$.

Vì vậy:

$$
\text{Đúng toàn phần}
\Rightarrow
\text{Đúng bộ phận}.
$$

Chiều ngược lại không đúng nói chung.

## 2. Một chương trình có kết quả đúng khi trả về nhưng có thể không trả về

Xét giả mã với biến số nguyên $x$ không đổi trong thân vòng lặp:

```text
while x != 0:
    do nothing

return 0
```

Tiền điều kiện cho phép mọi số nguyên $x$. Hậu điều kiện là “giá trị trả về bằng 0”.

- Nếu $x=0$, vòng lặp không chạy và chương trình trả 0.
- Nếu $x\ne0$, điều kiện luôn đúng, thân không đổi $x$, nên chương trình chạy mãi.

Mọi lần thực thi kết thúc đều trả 0. Do đó chương trình đúng bộ phận với hậu điều kiện đã nêu.

Nhưng nó không đúng toàn phần trên mọi số nguyên vì chẳng hạn đầu vào $x=1$ không kết thúc.

Nếu đổi tiền điều kiện thành $x=0$, chương trình lại đúng toàn phần trên miền đầu vào hẹp hơn đó. Tính đúng đắn luôn gắn với một tiền điều kiện cụ thể.

### Trường hợp không có lần thực thi kết thúc

Với chương trình:

```text
while true:
    do nothing
```

không có trạng thái kết thúc bình thường. Theo ý nghĩa đúng bộ phận, không có lần kết thúc nào vi phạm hậu điều kiện, bất kể hậu điều kiện là gì.

Điều này cho thấy tính đúng bộ phận một mình có thể không đủ cho yêu cầu “chương trình phải trả kết quả”. Sự kết thúc là một nghĩa vụ riêng cần xác lập.

## 3. Đúng bộ phận của vòng lặp: vai trò của bất biến

Xét:

```text
while B:
    body
```

với $B$ là điều kiện lặp và $I$ là bất biến được chọn ở đầu mỗi lượt.

Một chứng minh đúng bộ phận thường có ba phần:

### 3.1. Khởi tạo

Chứng minh:

$$
P\rightarrow I.
$$

Sau các lệnh khởi tạo, trạng thái trước lần kiểm tra điều kiện đầu tiên thỏa bất biến.

### 3.2. Duy trì

Chứng minh thân vòng lặp bảo toàn bất biến:

$$
\{I\land B\}\ body\ \{I\}
\quad\text{theo nghĩa đúng bộ phận}.
$$

Nếu bắt đầu một lượt với $I$ đúng và điều kiện lặp đúng, thì khi thân lượt đó kết thúc, $I$ vẫn đúng.

### 3.3. Suy ra hậu điều kiện khi thoát

Khi vòng lặp kết thúc, điều kiện $B$ sai. Vì vậy cần:

$$
I\land\neg B\rightarrow Q.
$$

Ba phần trên giải thích kết quả sẽ đúng **nếu có trạng thái thoát**. Chúng chưa chứng minh vòng lặp sẽ đạt trạng thái đó.

## 4. Đúng toàn phần: cần thêm bằng chứng kết thúc

Một cách phổ biến là tìm **hàm xếp hạng**, còn gọi là đại lượng giảm, $V$ từ trạng thái sang số tự nhiên.

Cần bảo đảm:

1. $V$ là số nguyên không âm ở các trạng thái vòng lặp đang xét.
2. Khi điều kiện lặp đúng, thân vòng lặp kết thúc.
3. Sau mỗi lượt hoàn chỉnh, $V$ giảm nghiêm ngặt.
4. Bất biến tiếp tục đúng.

Không tồn tại một dãy giảm nghiêm ngặt vô hạn trong:

$$
\mathbb N=\{0,1,2,\ldots\}.
$$

Vì vậy không thể thực hiện vô hạn lượt mà vẫn thỏa các điều kiện trên.

### 4.1. V có thể là một biểu thức, không cần là biến được lưu

Ví dụ:

- Vòng lặp tăng $i$ từ 0 đến $n$: thử $V=n-i$.
- Xử lý dần danh sách hữu hạn: thử số phần tử chưa xử lý.
- Tìm kiếm trong một đoạn: thử độ dài đoạn còn lại.
- Đệ quy trên cây hữu hạn: thử kích thước cây con đang xử lý.

Cần kiểm tra độ giảm theo đúng thân chương trình, không chỉ chọn một biểu thức có vẻ liên quan.

### 4.2. Bất biến và đại lượng giảm có vai trò khác nhau

Bất biến là một tính chất được duy trì, chẳng hạn $0\le i\le n$. Đại lượng giảm là một giá trị thay đổi có định hướng, chẳng hạn $n-i$ giảm mỗi lượt.

Bất biến có thể giúp chứng minh đại lượng giảm luôn không âm. Nhưng việc giữ một tính chất đúng không tự bảo đảm quá trình tiến tới kết thúc.

## 5. Ví dụ đầy đủ: chia số không âm bằng phép trừ lặp

### 5.1. Đặc tả và chương trình

Đầu vào là các số nguyên $a,b$ thỏa:

$$
a\ge0,\qquad b>0.
$$

Cần trả thương $q$ và số dư $r$ sao cho:

$$
a=bq+r,
\qquad q\ge0,
\qquad0\le r<b.
$$

Dùng số nguyên toán học và giữ nguyên hai đầu vào $a,b$:

```text
q = 0
r = a

while r >= b:
    r = r - b
    q = q + 1

return (q, r)
```

### 5.2. Chọn bất biến

Ở đầu mỗi lượt, chọn:

$$
I:\quad a=bq+r\land q\ge0\land r\ge0.
$$

Bất biến diễn đạt rằng phần đã lấy ra là $bq$, phần còn lại là $r$, và cả thương tạm thời lẫn phần còn lại đều không âm.

### 5.3. Khởi tạo

Sau `q = 0`, `r = a`:

$$
bq+r=b\cdot0+a=a.
$$

Ngoài ra $q=0\ge0$ và $r=a\ge0$. Vậy $I$ đúng.

### 5.4. Duy trì

Giả sử trước một lượt:

$$
a=bq+r,\qquad q\ge0,\qquad r\ge b.
$$

Sau cả hai lệnh của thân:

$$
q'=q+1,\qquad r'=r-b.
$$

Ta có:

$$
bq'+r'
=b(q+1)+(r-b)
=bq+r
=a.
$$

Vì $r\ge b$, ta có $r'\ge0$. Vì $q\ge0$, ta có $q'\ge0$.

Vậy bất biến đúng ở đầu lượt kế tiếp. Nó được yêu cầu sau một lượt hoàn chỉnh; đẳng thức có thể tạm thời chưa đúng giữa lệnh sửa `r` và lệnh sửa `q`.

### 5.5. Kết quả đúng nếu vòng lặp thoát

Khi thoát:

$$
\neg(r\ge b),
$$

tức $r<b$. Kết hợp với bất biến:

$$
a=bq+r,\qquad q\ge0,\qquad0\le r<b.
$$

Đó là hậu điều kiện mong muốn. Đến đây, ta đã có chứng minh đúng bộ phận.

### 5.6. Chứng minh kết thúc

Chọn đại lượng giảm:

$$
V=r.
$$

Theo bất biến, $r$ là số nguyên không âm. Khi điều kiện lặp đúng, $r\ge b$ và $b>0$, nên:

$$
r'=r-b<r.
$$

Đồng thời $r'\ge0$. Thân chỉ gồm các phép tính hữu hạn nên kết thúc.

Vậy mỗi lượt làm một số tự nhiên giảm nghiêm ngặt. Không thể có vô hạn lượt. Vòng lặp kết thúc.

Kết hợp với đúng bộ phận, chương trình đúng toàn phần trên miền $a\ge0$, $b>0$.

### 5.7. Tiền điều kiện b dương được dùng ở đâu?

Nếu cho phép $b=0$, lệnh `r = r - b` không làm $r$ giảm. Với $a\ge0$, điều kiện `r >= b` luôn đúng và vòng lặp chạy mãi trong mô hình số nguyên không bị chặn.

Giả thiết $b>0$ là phần thiết yếu của bằng chứng kết thúc, đồng thời phù hợp với đặc tả số dư $0\le r<b$.

### 5.8. Kết thúc không đồng nghĩa chạy nhanh

Vì $b\ge1$, mỗi lượt giảm $r$ ít nhất 1, nên số lượt không vượt quá $a$. Điều đó đủ để có một giới hạn hữu hạn.

Nhưng với $b=1$, chương trình thực hiện đúng $a$ lượt. Nếu $a$ được biểu diễn nhị phân bằng khoảng $m$ bit, giá trị của nó có thể gần $2^m$. Một thuật toán đúng toàn phần vẫn có thể có số lượt rất lớn so với độ dài biểu diễn đầu vào.

## 6. Vì sao giảm và có chặn dưới vẫn chưa luôn đủ?

Cần chú ý miền giá trị của đại lượng giảm.

Xét phép tính chính xác trên số thực hoặc số hữu tỉ:

```text
x = 1
while x > 0:
    x = x / 2
```

Sau $k$ lượt:

$$
x=\frac1{2^k}>0.
$$

Đại lượng $x$ giảm nghiêm ngặt và có chặn dưới là 0, nhưng không bao giờ bằng 0 sau hữu hạn lượt. Vòng lặp không kết thúc trong mô hình này.

Do đó, “giảm và không âm” chỉ cho bằng chứng kết thúc khi miền giảm có tính chất không chứa chuỗi giảm nghiêm ngặt vô hạn theo quan hệ đang dùng. Số tự nhiên với quan hệ nhỏ hơn có tính chất đó; số thực không âm thì không.

Nếu thay bằng phép chia nguyên, hoặc dùng số dấu phẩy động hữu hạn, hành vi có thể khác. Phải nêu đúng mô hình phép toán trước khi áp dụng bằng chứng.

## 7. Thân vòng lặp cũng phải kết thúc

Xét:

```text
while n > 0:
    runForever()
    n = n - 1
```

Nhìn vào lệnh cuối, ta có thể muốn chọn $V=n$. Nhưng chương trình không bao giờ đến lệnh giảm nếu `runForever()` không kết thúc.

Việc chứng minh “sau khi thân kết thúc thì $V$ nhỏ hơn” chưa đủ nếu chưa biết thân có kết thúc hay không.

Trong chương trình có vòng lặp lồng nhau hoặc lời gọi hàm đệ quy, nghĩa vụ kết thúc phải đi vào các thành phần đó. Một cách chứng minh đúng toàn phần cho vòng ngoài phải bảo đảm thân hoàn thành ở mỗi lượt được thực hiện.

Tương tự, điều kiện kiểm tra vòng lặp và những phép toán được dùng cũng phải được xác định và hoàn thành theo mô hình đã chọn.

## 8. Một cách tổ chức các nghĩa vụ chứng minh

Với vòng lặp `while B: body`, tiền điều kiện $P$, hậu điều kiện $Q$, bất biến $I$ và đại lượng giảm $V$, có thể dùng bảng:

| Nghĩa vụ | Đúng bộ phận | Đúng toàn phần |
|---|:---:|:---:|
| Sau khởi tạo, $P$ dẫn đến $I$ | Cần | Cần |
| Thân bảo toàn $I$ nếu hoàn thành | Cần | Cần |
| $I\land\neg B$ dẫn đến $Q$ | Cần | Cần |
| Thân hoàn thành khi $I\land B$ đúng | Chưa được bảo đảm bởi đúng bộ phận | Cần |
| Có bằng chứng loại trừ vô hạn lượt | Chưa được bảo đảm bởi đúng bộ phận | Cần |

Một quy tắc đủ cho phần kết thúc là: tại đầu lượt, $V\in\mathbb N$; khi $B$ đúng, thân kết thúc, giữ $I$ và đưa $V$ tới một giá trị tự nhiên nhỏ hơn giá trị trước lượt.

Có thể dùng một biến toán học tạm $v$ để ghi giá trị cũ:

$$
I\land B\land V=v
\quad\Rightarrow\quad
\text{thân kết thúc với }I\land0\le V<v.
$$

Biến $v$ chỉ phục vụ lập luận, không nhất thiết xuất hiện trong chương trình.

Không phải mọi chương trình kết thúc đều có một hàm xếp hạng đơn giản vào một số tự nhiên dễ nhìn thấy. Có những lập luận dùng bộ nhiều thành phần hoặc quan hệ thứ tự khác. Tuy nhiên, số tự nhiên thường là điểm bắt đầu thuận tiện cho vòng lặp cơ bản.

## 9. Nếu chương trình có nhiều lựa chọn thực thi

Với chương trình xác định, mỗi trạng thái đầu có một diễn tiến theo mô hình đã cho. Với chương trình có lựa chọn không xác định, cần nói rõ yêu cầu áp dụng cho những diễn tiến nào.

Theo cách hiểu thông thường dùng ở đây:

- Đúng bộ phận yêu cầu mọi diễn tiến kết thúc từ đầu vào hợp lệ đều có hậu điều kiện đúng.
- Đúng toàn phần còn yêu cầu mọi diễn tiến được phép đều kết thúc.

Ví dụ:

```text
while x > 0:
    choose one:
        x = x - 1
        do nothing
```

với $x$ là số nguyên không âm.

Có một cách chọn luôn giảm $x$ và sẽ kết thúc. Nhưng cũng có cách chọn `do nothing` mãi, nên sự tồn tại của một diễn tiến kết thúc chưa chứng minh đúng toàn phần theo yêu cầu mọi diễn tiến.

Nếu muốn dựa vào một quy tắc bảo đảm tiến triển của các lựa chọn, quy tắc đó phải được nêu thành giả thiết của mô hình. Không thể tự suy ra nó chỉ vì một nhánh có khả năng làm đại lượng giảm.

## 10. Kiểm thử và giới hạn thời gian cho biết điều gì?

Một lần chạy thành công cho biết chương trình kết thúc và đáp ứng điều kiện được kiểm tra ở lần chạy đó. Nó không tự chứng minh kết thúc trên mọi đầu vào hợp lệ.

Một lần hết giới hạn thời gian cho biết chương trình chưa hoàn thành trong khoảng thời gian đã đặt. Chỉ từ thông tin đó, chưa thể phân biệt:

- chương trình chạy vô hạn;
- chương trình sẽ kết thúc nhưng cần thêm thời gian;
- mô hình đo hoặc môi trường thực thi có yếu tố làm chậm.

Chứng minh kết thúc cần một lập luận bao phủ các diễn tiến được phép, không chỉ là chưa quan sát được một lần chạy vô hạn.

Ngược lại, bằng chứng kết thúc cũng không thay thế việc kiểm tra hậu điều kiện. Một hàm luôn trả 0 có thể kết thúc trên mọi đầu vào nhưng không đáp ứng bài toán tính tổng hay tìm cực đại.

## 11. Những lỗi thường gặp

| Lỗi | Điều còn thiếu | Cách xử lý |
|---|---|---|
| Có bất biến và hậu điều kiện khi thoát rồi kết luận toàn phần | Chưa biết vòng lặp có thoát không | Bổ sung bằng chứng kết thúc |
| Chọn một đại lượng không tăng | Có thể giữ nguyên mãi | Cần giảm nghiêm ngặt theo quy tắc phù hợp hoặc lập luận mạnh hơn |
| Đại lượng thực giảm và bị chặn dưới | Có thể giảm vô hạn mà chưa chạm điều kiện dừng | Dùng miền có thứ tự tốt hoặc chứng minh một giới hạn bước cụ thể |
| Chỉ một nhánh làm đại lượng giảm | Nhánh khác có thể được chọn vô hạn | Kiểm tra mọi bước thực thi được phép |
| Bỏ qua sự kết thúc của thân | Thân có thể mắc ở vòng lặp hoặc lời gọi con | Chứng minh các thành phần được gọi cũng hoàn thành |
| Chứng minh dừng rồi cho rằng kết quả đúng | Kết thúc không suy ra hậu điều kiện | Chứng minh đúng bộ phận riêng |
| Bỏ điều kiện đầu vào cần cho độ giảm | Có thể có trường hợp giảm bằng 0 hoặc tăng | Nêu và sử dụng tiền điều kiện chính xác |
| Dùng thời gian chạy mẫu để kết luận tổng quát | Chưa bao phủ mọi đầu vào | Phân biệt quan sát thực nghiệm với chứng minh |

## 12. Bài tập tự kiểm tra

### Bài 1: Vòng lặp không thay đổi điều kiện

Với $x\in\mathbb Z$:

```text
while x > 0:
    do nothing
return 0
```

Chương trình có đúng bộ phận với hậu điều kiện “trả 0” không? Nó đúng toàn phần trên mọi số nguyên không?

**Gợi ý đáp án:** đúng bộ phận vì mọi lần kết thúc đều trả 0. Không đúng toàn phần trên mọi số nguyên vì $x=1$ làm vòng lặp chạy mãi. Với tiền điều kiện $x\le0$, nó kết thúc ngay.

### Bài 2: Chọn đại lượng giảm

Giả sử $n$ là số nguyên không âm:

```text
x = n
while x > 0:
    x = x - 2
```

Có thể dùng $V=x$ với yêu cầu $V\ge0$ ở mọi đầu vòng lặp, kể cả lúc thoát, không?

**Gợi ý đáp án:** chưa phù hợp với yêu cầu đó vì khi $n$ lẻ, trạng thái thoát có thể là $x=-1$. Có thể chọn $V=\max(x,0)$: khi điều kiện đúng, $x$ là số nguyên dương và một lượt làm $\max(x,0)$ giảm nghiêm ngặt. Bất biến có thể ghi $x\ge-1$ để mô tả các trạng thái đạt được.

### Bài 3: Thiếu điều kiện nào?

Trong thuật toán chia bằng trừ lặp, nếu chỉ giả sử $a\ge0$ và $b\ge0$, điều gì xảy ra tại $b=0$?

**Gợi ý đáp án:** `r` giữ nguyên và điều kiện `r >= 0` luôn đúng. Vòng lặp không kết thúc; bằng chứng giảm của $r$ cần $b>0$.

### Bài 4: Dừng nhưng sai

Một hàm tính tổng mảng luôn lập tức trả 0. Nó có kết thúc không? Điều đó có đủ để gọi là đúng toàn phần cho đặc tả tổng mảng không?

**Gợi ý đáp án:** nó kết thúc, nhưng trả sai với nhiều đầu vào, chẳng hạn `[1]`. Đúng toàn phần cần cả sự kết thúc lẫn hậu điều kiện đúng trên mọi đầu vào hợp lệ.

### Bài 5: Giảm trên số thực

Vì sao `x = x / 2` với $x>0$ không đủ để chứng minh vòng lặp `while x > 0` kết thúc khi phép toán dùng số thực chính xác?

**Gợi ý đáp án:** sau mọi số hữu hạn $k$ lượt từ $x=1$, giá trị vẫn là $2^{-k}>0$. Dãy giảm không âm trên số thực có thể là vô hạn.

## 13. Quy trình báo cáo một chứng minh tính đúng đắn

Một báo cáo rõ ràng nên nói:

1. Tiền điều kiện và mô hình phép toán là gì.
2. Hậu điều kiện cần đạt là gì.
3. Bất biến nào xác lập tính đúng của kết quả khi thoát.
4. Bằng chứng nào bảo đảm các thành phần và toàn bộ chương trình kết thúc.
5. Kết luận đã đạt đúng bộ phận hay đúng toàn phần.

Nếu đã có bất biến nhưng chưa có bằng chứng kết thúc, kết luận phù hợp là đúng bộ phận trong phạm vi đã chứng minh. Nếu có thêm bằng chứng mọi diễn tiến hợp lệ hoàn thành, có thể kết luận đúng toàn phần. Việc tách rõ hai nghĩa vụ giúp đánh giá chính xác chương trình sẽ trả điều gì và liệu nó có thực sự trả kết quả hay không.