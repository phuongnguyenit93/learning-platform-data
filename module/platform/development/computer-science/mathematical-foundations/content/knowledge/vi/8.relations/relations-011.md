# Quan hệ tương thích với phép toán

Nếu hai số có cùng số dư khi chia cho \(m\), ta có thể thay số này bằng số kia khi cộng hoặc nhân mà không đổi lớp số dư của kết quả. Tuy nhiên, việc hai đối tượng được coi là tương đương chưa bảo đảm mọi phép xử lý đều cho kết quả tương đương. Điều cần kiểm tra là **tính tương thích với phép toán**.

Bài học thuộc chương **Quan hệ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là phát biểu điều kiện tương thích, chứng minh bằng cách thay các đối số và hiểu khi nào một phép toán có thể được định nghĩa trên tập thương. Các ví dụ liên hệ số dư, chuỗi, quan hệ thứ tự và việc chuẩn hóa dữ liệu.

## 1. Phép toán phải được xác định trên miền đang xét

Một phép toán hai ngôi trên tập \(A\) là một hàm:

\[
\star:A\times A\to A.
\]

Với \(a,b\in A\), kết quả \(a\star b\) phải được xác định và vẫn thuộc \(A\).

Ví dụ:

- Cộng và nhân là phép toán hai ngôi trên \(\mathbb Z\).
- Nối chuỗi là phép toán hai ngôi trên tập chuỗi hữu hạn \(\Sigma^*\).
- Phép chia thông thường không là một phép toán hai ngôi trên toàn \(\mathbb Z\): có thể chia cho \(0\), và kết quả có thể không là số nguyên.

Trước khi hỏi một quan hệ có tương thích không, cần nêu rõ tập \(A\), quan hệ \(R\) trên \(A\) và phép toán đang xét. Không thể bỏ qua miền hoặc những đầu vào chưa được phép tính.

## 2. Định nghĩa tương thích với phép toán hai ngôi

Cho \(R\subseteq A\times A\) và \(\star:A\times A\to A\). Ta nói \(R\) **tương thích với \(\star\)** nếu:

\[
\boxed{
\forall a,a',b,b'\in A,\quad
(aRa'\land bRb')
\to
(a\star b)R(a'\star b').
}
\]

Ý nghĩa: thay từng đầu vào bằng một đầu vào có liên hệ với nó sẽ tạo ra hai kết quả vẫn có liên hệ.

Có thể hình dung:

```text
a  R  a'       b  R  b'
   kết hợp bằng cùng phép toán
(a ⋆ b)  R  (a' ⋆ b')
```

Điều kiện nói về việc bảo toàn quan hệ, không nhất thiết bảo toàn giá trị kết quả bằng nhau.

### 2.1. Trường hợp quan hệ là tương đương

Nếu \(R\) là quan hệ tương đương, thường viết \(\sim\). Điều kiện trở thành:

\[
a\sim a',\quad b\sim b'
\quad\Longrightarrow\quad
 a\star b\sim a'\star b'.
\]

Lúc này, những đầu vào cùng lớp tạo kết quả cùng lớp. Đây là cơ sở để tính toán bằng các lớp tương đương thay vì từng đại diện.

### 2.2. Tương thích luôn gắn với một phép toán cụ thể

Một quan hệ có thể tương thích với phép nhân nhưng không tương thích với phép cộng. Khi một cấu trúc có nhiều phép toán, phải kiểm tra từng phép toán được nêu trong cấu trúc đó.

## 3. Tương thích một ngôi và nhiều ngôi

Với một phép biến đổi một ngôi \(f:A\to A\), điều kiện là:

\[
aRa'\Longrightarrow f(a)Rf(a').
\]

Với phép toán \(k\) ngôi \(F:A^k\to A\), điều kiện là:

\[
a_iRa_i'\text{ với mọi }i
\Longrightarrow
F(a_1,\ldots,a_k)R F(a_1',\ldots,a_k').
\]

Mỗi đối số phải được thay bằng một đối số có quan hệ tương ứng. Các đối số khác nhau không bị buộc phải bằng nhau.

Nếu đầu ra được xét bằng một quan hệ khác, có thể phát biểu một điều kiện bảo toàn giữa hai miền. Bài học tập trung vào trường hợp đầu vào và đầu ra cùng dùng quan hệ trên \(A\), để thấy rõ phép toán trên tập thương.

## 4. Thay từng đối số một khi quan hệ là tương đương

Với \(\sim\) là quan hệ tương đương, tương thích hai ngôi tương đương với hai điều kiện:

\[
a\sim a'
\Longrightarrow
 a\star c\sim a'\star c
\qquad\text{với mọi }c\in A,
\]

\[
b\sim b'
\Longrightarrow
 c\star b\sim c\star b'
\qquad\text{với mọi }c\in A.
\]

### 4.1. Từ điều kiện chung đến thay một đối số

Giữ nguyên đối số còn lại bằng cách dùng \(c\sim c\), được bảo đảm bởi tính phản xạ.

### 4.2. Từ thay từng đối số đến thay đồng thời

Nếu \(a\sim a'\) và \(b\sim b'\), ta có:

\[
a\star b\sim a'\star b,
\]

rồi:

\[
a'\star b\sim a'\star b'.
\]

Tính bắc cầu cho:

\[
a\star b\sim a'\star b'.
\]

Trong phép chứng minh này, phản xạ và bắc cầu có vai trò cụ thể. Với một quan hệ bất kỳ thiếu những tính chất ấy, không nên tự coi các cách phát biểu là tương đương.

Ngoài ra, chỉ chứng minh thay được đối số thứ nhất chưa tự chứng minh thay được đối số thứ hai đối với một phép toán không có thêm tính chất hỗ trợ.

## 5. Ví dụ cơ bản: đồng dư modulo m tương thích với phép cộng

Cố định số nguyên \(m\ge2\). Trên \(\mathbb Z\), định nghĩa:

\[
a\equiv a'\pmod m
\iff
m\mid(a-a').
\]

Đây là một quan hệ tương đương. Ta chứng minh nó tương thích với phép cộng.

Giả sử:

\[
a\equiv a'\pmod m,
\qquad
b\equiv b'\pmod m.
\]

Theo định nghĩa, có \(k,\ell\in\mathbb Z\) sao cho:

\[
a-a'=mk,
\qquad
b-b'=m\ell.
\]

Khi đó:

\[
(a+b)-(a'+b')
=(a-a')+(b-b')
=m(k+\ell).
\]

Vì \(k+\ell\in\mathbb Z\), suy ra:

\[
\boxed{a+b\equiv a'+b'\pmod m.}
\]

Chứng minh kết thúc bằng đúng định nghĩa của quan hệ ở đầu ra.

Tương tự:

\[
(a-b)-(a'-b')=m(k-\ell)
\]

cho tính tương thích với phép trừ, và:

\[
(-a)-(-a')=-mk
\]

cho tính tương thích với phép lấy đối.

## 6. Đồng dư modulo m tương thích với phép nhân

Giữ các giả thiết:

\[
a-a'=mk,
\qquad b-b'=m\ell.
\]

Ta cần chứng minh \(m\mid(ab-a'b')\). Biến đổi:

\[
\begin{aligned}
ab-a'b'
&=a(b-b')+b'(a-a')\\
&=am\ell+b'mk\\
&=m(a\ell+b'k).
\end{aligned}
\]

Hệ số \(a\ell+b'k\) là số nguyên, nên:

\[
\boxed{ab\equiv a'b'\pmod m.}
\]

### Ví dụ tính toán

Modulo \(5\), có \(7\equiv2\) và \(9\equiv4\). Vì tương thích:

\[
7+9\equiv2+4\pmod5,
\]

\[
7\cdot9\equiv2\cdot4\pmod5.
\]

Thật vậy, \(16\) và \(6\) cùng dư \(1\), còn \(63\) và \(8\) cùng dư \(3\).

Ta được thay bằng đại diện thuận tiện để tính **lớp số dư** của kết quả. Không có khẳng định \(16=6\) hoặc \(63=8\).

## 7. Quan hệ đồng dư trong nghĩa tổng quát

Trong một cấu trúc có các phép toán đã xác định, một quan hệ tương đương tương thích với mọi phép toán của cấu trúc được gọi là một **quan hệ đồng dư** theo nghĩa đại số, hay *congruence*.

Khái niệm này rộng hơn đồng dư của số nguyên modulo \(m\). Điểm chung là:

1. Có các lớp tương đương rõ ràng.
2. Kết quả của phép toán không phụ thuộc việc chọn đại diện nào trong mỗi lớp, nếu chỉ xét lớp đầu ra.

Nếu cấu trúc chỉ có một phép toán \(\star\), kiểm tra tương thích với \(\star\) là đủ cho phần phép toán của cấu trúc ấy. Nếu cấu trúc có cả cộng và nhân, phải kiểm tra cả hai.

Không được suy tính tương thích chỉ từ ba tính chất phản xạ, đối xứng và bắc cầu. Những tính chất ấy bảo đảm phân lớp nhất quán, chưa bảo đảm phép toán giữ cách phân lớp đó.

## 8. Vì sao tương thích cho phép định nghĩa phép toán trên tập thương?

Cho \(\sim\) tương đương trên \(A\). Tập thương:

\[
A/{\sim}=\{[a]\mid a\in A\}
\]

gồm các lớp tương đương.

Ta muốn định nghĩa:

\[
\boxed{[a]\widehat\star[b]=[a\star b].}
\]

Vấn đề là một lớp có nhiều đại diện. Nếu \([a]=[a']\), \([b]=[b']\), thì hai cách tính phải cho cùng lớp:

\[
[a\star b]=[a'\star b'].
\]

Dùng tiêu chuẩn bằng nhau của lớp, điều kiện này chính là:

\[
a\sim a'\land b\sim b'
\Longrightarrow
 a\star b\sim a'\star b'.
\]

Vì vậy:

\[
\boxed{
\text{Phép toán trên lớp xác định tốt}
\iff
\sim\text{ tương thích với phép toán gốc}.
}
\]

### 8.1. Chiều đủ

Tương thích bảo đảm mọi cách chọn đại diện của cùng hai lớp đều đưa đến cùng một lớp kết quả. Công thức trên do đó định nghĩa một hàm từ cặp lớp đến lớp.

### 8.2. Chiều cần

Nếu phép toán trên lớp đã xác định tốt, hai cặp đại diện của cùng đầu vào phải cho cùng đầu ra. Viết điều kiện bằng quan hệ tương đương sẽ cho đúng tính tương thích.

Đây là lý do việc kiểm tra tương thích là một nghĩa vụ toán học, không chỉ là thuận tiện ký hiệu.

## 9. Ví dụ lớp chẵn và lớp lẻ

Theo quan hệ đồng dư modulo \(2\), tập số nguyên có hai lớp:

- \(E\): các số chẵn.
- \(O\): các số lẻ.

Vì cộng và nhân tương thích, có thể định nghĩa phép cộng và nhân trên hai lớp:

| \(+\) trên lớp | \(E\) | \(O\) |
|---|---|---|
| \(E\) | \(E\) | \(O\) |
| \(O\) | \(O\) | \(E\) |

| \(\times\) trên lớp | \(E\) | \(O\) |
|---|---|---|
| \(E\) | \(E\) | \(E\) |
| \(O\) | \(E\) | \(O\) |

Để tính lớp của tổng hai số lẻ, có thể chọn đại diện \(1,1\), nhận tổng \(2\) thuộc \(E\). Tính tương thích bảo đảm chọn hai số lẻ khác vẫn cho lớp \(E\).

Chỉ kiểm tra một đại diện mà chưa biết tính tương thích sẽ chưa đủ để lập một phép toán trên các lớp.

## 10. Một quan hệ tương đương tương thích với nhân nhưng không với cộng

Trên \(\mathbb Z\), định nghĩa:

\[
a\sim b\iff |a|=|b|.
\]

Đây là quan hệ tương đương vì nó là bằng nhau của giá trị tuyệt đối.

### 10.1. Tương thích với phép nhân

Nếu \(|a|=|a'|\), \(|b|=|b'|\), thì:

\[
|ab|=|a||b|=|a'||b'|=|a'b'|.
\]

Vậy \(ab\sim a'b'\).

### 10.2. Không tương thích với phép cộng

Chọn:

\[
a=1,\quad a'=-1,\quad b=b'=1.
\]

Ta có \(a\sim a'\) và \(b\sim b'\). Nhưng:

\[
a+b=2,
\qquad a'+b'=0,
\]

và \(|2|\ne|0|\). Hai tổng không tương đương.

Bốn giá trị này là một phản ví dụ đầy đủ: quan hệ ở cả hai đầu vào đúng, quan hệ ở đầu ra sai.

Nếu thử định nghĩa cộng trên lớp bằng \([a]\oplus[b]=[a+b]\), cùng lớp \([1]=[-1]\) sẽ dẫn đến hai kết quả khác nhau khi cộng với \([1]\). Vì vậy, phép cộng trên lớp không xác định tốt theo công thức ấy.

## 11. Ví dụ trên chuỗi: bằng độ dài và phép nối

Cho \(A=\Sigma^*\), định nghĩa:

\[
u\sim u'\iff |u|=|u'|.
\]

Với phép nối chuỗi, nếu \(u\sim u'\), \(v\sim v'\), thì:

\[
|uv|=|u|+|v|=|u'|+|v'|=|u'v'|.
\]

Vậy:

\[
uv\sim u'v'.
\]

Quan hệ bằng độ dài tương thích với nối chuỗi. Có thể tính lớp độ dài của chuỗi ghép chỉ từ hai lớp độ dài đầu vào.

Các giá trị cụ thể của ký tự bị bỏ qua, nhưng tổng độ dài vẫn được xác định nhất quán.

Phép đảo chuỗi cũng tương thích với quan hệ này, vì \(|rev(u)|=|u|\). Hai chuỗi cùng độ dài sau khi đảo vẫn cùng độ dài.

## 12. Chuẩn hóa không tự bảo đảm tương thích với phép ghép

Xét hàm \(N\) chỉ bỏ khoảng trắng ở đầu và cuối chuỗi. Đặt:

\[
u\sim v\iff N(u)=N(v).
\]

Đây là quan hệ tương đương, vì được định nghĩa bằng bằng nhau của khóa chuẩn hóa. Nhưng nó không tương thích với phép nối chuỗi thông thường.

Chọn:

```text
u  = "a "
u' = "a"
v  = "b"
v' = "b"
```

Ta có:

```text
N(u) = N(u') = "a"
N(v) = N(v') = "b"
```

Nhưng sau khi nối:

```text
u + v   = "a b"
u' + v' = "ab"
```

Khoảng trắng ở giữa không bị bỏ bởi \(N\), nên:

\[
N(uv)\ne N(u'v').
\]

Các đầu vào thuộc cùng lớp theo từng vị trí nhưng hai đầu ra không cùng lớp. Không thể tự định nghĩa phép ghép trên các lớp chuẩn hóa bằng cách nối đại diện rồi lấy lớp mà chưa kiểm tra điều kiện này.

Ví dụ cho thấy việc một khóa tạo được phân hoạch không có nghĩa mọi thao tác trên dữ liệu đều có thể chuyển sang mức nhóm.

## 13. Tương thích với thứ tự là tính đơn điệu, không phải phân lớp

Khái niệm tương thích còn áp dụng cho quan hệ không phải tương đương. Trên \(\mathbb R\), phép cộng bảo toàn \(\le\):

\[
a\le a',\quad b\le b'
\Longrightarrow
 a+b\le a'+b'.
\]

Đây là tính đơn điệu theo hai đối số.

Phép nhân cũng bảo toàn thứ tự theo hai đối số trên miền số thực không âm:

\[
0\le a\le a',\quad0\le b\le b'
\Longrightarrow ab\le a'b'.
\]

Nhưng điều đó không đúng trên toàn \(\mathbb R\). Chẳng hạn:

\[
1\le2,
\qquad -1\le-1,
\]

nhưng:

\[
1\cdot(-1)=-1\not\le-2=2\cdot(-1).
\]

Điều kiện miền không âm là cần cho kết luận được nêu.

Quan hệ \(\le\) không là quan hệ tương đương trên số thực. Vì vậy, ví dụ này nói về bảo toàn thứ tự, không trực tiếp xây tập thương theo \(\le\). Cần giữ rõ loại quan hệ và mục đích sử dụng.

## 14. Tương thích không cho phép khử ngược tùy ý

Từ:

\[
a\sim a',\quad b\sim b'
\]

suy ra các kết quả tương đương là chiều bảo toàn thuận. Nó không tự cho phép đi ngược từ kết quả về từng đầu vào.

Ví dụ modulo \(6\):

\[
2\cdot1=2,
\qquad
2\cdot4=8,
\]

và \(2\equiv8\pmod6\). Nhưng:

\[
1\not\equiv4\pmod6.
\]

Do đó, từ \(2a\equiv2b\pmod6\) không được tự khử \(2\) rồi kết luận \(a\equiv b\pmod6\).

Tương tự, phép biến đổi một ngôi \(f(n)=\lfloor n/2\rfloor\) không tương thích với quan hệ cùng tính chẵn lẻ: \(0\sim2\), nhưng \(f(0)=0\), \(f(2)=1\) khác tính chẵn lẻ.

Mỗi phép toán hoặc thao tác khử cần điều kiện riêng. Kết quả về cộng và nhân không chuyển nguyên vẹn sang phép chia hoặc các phép làm tròn.

## 15. Cách kiểm tra hoặc chứng minh tính tương thích

### 15.1. Chứng minh bằng đối số tùy ý

1. Xác định rõ \(A,R,\star\).
2. Lấy \(a,a',b,b'\in A\) tùy ý.
3. Giả sử \(aRa'\) và \(bRb'\).
4. Khai triển định nghĩa quan hệ ở đầu vào.
5. Biến đổi để có đúng định nghĩa quan hệ giữa hai kết quả.

### 15.2. Bác bỏ bằng phản ví dụ

Cần chỉ rõ:

\[
aRa',
\qquad bRb',
\qquad
\neg\bigl((a\star b)R(a'\star b')\bigr).
\]

Ứng viên phải thuộc miền và phép toán phải được xác định. Một ví dụ có một tiền đề sai không bác bỏ được tính tương thích.

### 15.3. Kiểm tra đầy đủ trên tập hữu hạn

```text
function check_compatible(A, R, operation):
    for each a in A:
        for each a2 in A:
            if not R(a, a2):
                continue

            for each b in A:
                for each b2 in A:
                    if R(b, b2):
                        left = operation(a, b)
                        right = operation(a2, b2)
                        if not R(left, right):
                            return false, (a, a2, b, b2)

    return true, no_witness
```

Giả sử `operation` thực sự là phép toán trên \(A\), thuật toán duyệt đủ các bộ bốn để kiểm tra định nghĩa. Với \(|A|=n\), có không quá \(n^4\) bộ bốn; nếu mỗi phép kiểm tra và phép toán có chi phí hằng số, cách duyệt có chặn trên \(O(n^4)\).

Trên miền vô hạn, một số ví dụ thành công không thay thế chứng minh tổng quát. Một phản ví dụ hợp lệ vẫn đủ để bác bỏ.

## 16. Bài tập có lời giải

### Bài 1: Viết đúng điều kiện

Với quan hệ tương đương \(\sim\) và phép toán \(\star\), hãy viết điều kiện để \([a]\widehat\star[b]=[a\star b]\) xác định tốt.

**Lời giải:** với mọi \(a,a',b,b'\), nếu \(a\sim a'\), \(b\sim b'\), thì \(a\star b\sim a'\star b'\). Điều này bảo đảm kết quả không đổi lớp khi thay đại diện.

### Bài 2: Phép trừ modulo m

Giả sử \(a-a'=mk\), \(b-b'=m\ell\). Chứng minh \(a-b\equiv a'-b'\pmod m\).

**Lời giải:** \((a-b)-(a'-b')=m(k-\ell)\), với \(k-\ell\in\mathbb Z\). Do đó hiệu hai kết quả chia hết cho \(m\).

### Bài 3: Tìm phản ví dụ cho phép cộng

Với \(a\sim b\iff|a|=|b|\) trên \(\mathbb Z\), tìm đầu vào bác bỏ tính tương thích với cộng.

**Lời giải:** \(1\sim-1\), \(1\sim1\), nhưng \(1+1=2\) không tương đương \(-1+1=0\). Hai giá trị tuyệt đối khác nhau.

### Bài 4: Nối chuỗi và độ dài

Tại sao quan hệ bằng độ dài tương thích với nối chuỗi?

**Lời giải:** nếu \(|u|=|u'|\), \(|v|=|v'|\), thì \(|uv|=|u|+|v|=|u'|+|v'|=|u'v'|\). Kết quả vẫn cùng độ dài.

### Bài 5: Một quan hệ tương đương đã đủ chưa?

Biết \(\sim\) phản xạ, đối xứng và bắc cầu. Có thể kết luận nó tương thích với một phép toán bất kỳ không?

**Lời giải:** không. Quan hệ bằng giá trị tuyệt đối là tương đương nhưng không tương thích với cộng. Tương thích là điều kiện bổ sung gắn với từng phép toán.

### Bài 6: Khử một thừa số

Từ \(2a\equiv2b\pmod6\), có luôn suy ra \(a\equiv b\pmod6\) không?

**Lời giải:** không. Lấy \(a=1,b=4\). Hai tích là \(2,8\), cùng dư modulo \(6\), nhưng \(1,4\) không cùng dư. Bảo toàn thuận không đồng nghĩa có thể khử ngược.

### Bài 7: Thay một đối số

Trong chứng minh tương thích cho một quan hệ tương đương, dùng tính chất nào để đi từ \(a\star b\sim a'\star b\) và \(a'\star b\sim a'\star b'\) đến kết luận chung?

**Lời giải:** dùng tính bắc cầu. Để suy mỗi điều kiện thay một đối số từ điều kiện chung, còn dùng tính phản xạ của đối số giữ nguyên.

### Bài 8: Bỏ khoảng trắng và phép ghép

Vì sao việc bỏ khoảng trắng đầu–cuối tạo quan hệ tương đương nhưng không tương thích với phép nối chuỗi?

**Lời giải:** bằng nhau của kết quả chuẩn hóa luôn tạo quan hệ tương đương. Nhưng `"a "` tương đương `"a"`, còn nối cùng `"b"` tạo `"a b"` và `"ab"`, có kết quả chuẩn hóa khác nhau. Khoảng trắng biên của một thành phần đã trở thành khoảng trắng bên trong kết quả.

## 17. Điều cần giữ khi chuyển phép toán sang lớp

Tính tương thích nói rằng các đầu vào có quan hệ tương ứng tạo ra các kết quả vẫn có quan hệ. Với quan hệ tương đương, đây chính là điều kiện để tính toán trên tập thương mà không phụ thuộc đại diện.

Hãy kiểm tra từng phép toán, miền xác định và cả hai vị trí đầu vào. Đừng suy tương thích chỉ từ việc đã có một phân hoạch, và đừng suy khả năng khử ngược từ một quy tắc bảo toàn thuận. Những kiểm tra này giúp việc gộp đối tượng và xử lý dữ liệu ở mức lớp giữ được ý nghĩa toán học nhất quán.