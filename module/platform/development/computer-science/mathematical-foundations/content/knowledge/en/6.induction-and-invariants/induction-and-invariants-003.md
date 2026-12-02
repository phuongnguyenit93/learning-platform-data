# Quy nạp mạnh và quan hệ với quy nạp thông thường

Trong quy nạp thông thường, để chứng minh trường hợp kế tiếp, ta thường dùng trường hợp ngay trước nó. Nhưng một số bài toán phụ thuộc vào nhiều trường hợp nhỏ hơn: một số hợp được phân tích thành hai thừa số, một công thức truy hồi dùng hai số hạng trước, hoặc thuật toán chia một dữ liệu lớn thành các phần có kích thước khác nhau. Quy nạp mạnh cho phép phát biểu giả thiết phù hợp với cấu trúc đó.

Bài học thuộc chương **Quy nạp và bất biến**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ học nguyên lý quy nạp mạnh, chứng minh vì sao nó tương đương với quy nạp thông thường và áp dụng vào phân tích số nguyên, biểu diễn số lượng, dãy truy hồi và tính đúng đắn của thuật toán đệ quy.

## 1. Nhắc lại quy nạp thông thường

Cho \(P(n)\) là một mệnh đề với \(n\) nguyên và \(n\ge n_0\). Quy nạp thông thường có hai phần:

1. **Cơ sở:** chứng minh \(P(n_0)\).
2. **Bước quy nạp:** với \(k\ge n_0\) tùy ý, chứng minh \(P(k)\to P(k+1)\).

Khi hai phần đã được thiết lập:

\[
\forall n\ge n_0\;P(n).
\]

Trong bước quy nạp, ta được giả sử \(P(k)\) để chứng minh \(P(k+1)\). Giả thiết này chỉ nói trực tiếp về chỉ số \(k\); nó không tự cho \(P(k-1)\), \(P(k-2)\) hoặc một trường hợp \(P(j)\) bất kỳ với \(j<k\).

Đôi khi chỉ \(P(k)\) đã đủ. Chẳng hạn, để chứng minh công thức tổng \(1+\cdots+n\), ta thêm số hạng \(k+1\) vào tổng đã biết ở chỉ số \(k\).

Nếu đối tượng ở bước mới liên quan đến các chỉ số nhỏ hơn khác, quy nạp mạnh thường giúp trình bày tự nhiên hơn.

## 2. Nguyên lý quy nạp mạnh

Quy nạp mạnh cho phép giả sử **mọi trường hợp từ mốc bắt đầu đến chỉ số hiện tại**.

Để chứng minh \(P(n)\) với mọi số nguyên \(n\ge n_0\), ta thực hiện:

1. Chứng minh \(P(n_0)\).
2. Với \(k\ge n_0\) tùy ý, giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

đều đúng, rồi chứng minh \(P(k+1)\).

Dạng gọn:

\[
P(n_0)
\quad\land\quad
\forall k\ge n_0,
\left[
\left(\forall j\in\mathbb Z,\ n_0\le j\le k\to P(j)\right)
\to P(k+1)
\right]
\]

cho phép kết luận:

\[
\forall n\ge n_0\;P(n).
\]

### 2.1. Cách viết theo trường hợp đang chứng minh

Một cách trình bày thường gặp là:

> Xét \(n>n_0\). Giả sử \(P(j)\) đúng với mọi \(j\) thỏa \(n_0\le j<n\). Ta chứng minh \(P(n)\).

Hai cách viết tương ứng với việc đặt \(n=k+1\). Chọn một cách và giữ nhất quán giúp tránh lỗi lệch chỉ số.

### 2.2. Giả thiết mạnh hơn ở điểm nào?

| Phương pháp | Giả thiết trong bước quy nạp | Mục tiêu |
|---|---|---|
| Thông thường | \(P(k)\) | \(P(k+1)\) |
| Mạnh | \(P(n_0),\ldots,P(k)\) | \(P(k+1)\) |

Từ giả thiết quy nạp mạnh, có thể dùng một, hai hoặc nhiều trường hợp trước tùy bài. Không bắt buộc dùng tất cả.

Tên gọi “mạnh” nói về lượng thông tin được phép dùng trong bước quy nạp. Nó không có nghĩa nguyên lý này chứng minh được những mệnh đề mà quy nạp thông thường về bản chất không thể chứng minh.

## 3. Vì sao không phải đang giả sử luôn điều cần chứng minh?

Khi chứng minh \(P(n)\), giả thiết quy nạp mạnh chỉ chứa các trường hợp có chỉ số **nhỏ hơn \(n\)**. Nó không chứa chính \(P(n)\).

Cơ sở bảo đảm chuỗi lập luận có chỗ bắt đầu. Bước quy nạp bảo đảm nếu mọi trường hợp nhỏ hơn đã đúng thì trường hợp mới cũng đúng.

Có thể hiểu qua ý tưởng “trường hợp sai nhỏ nhất”. Nếu một \(P(n)\) sai, trong tập các chỉ số sai từ \(n_0\) trở lên sẽ có một chỉ số nhỏ nhất \(m\). Cơ sở loại \(m=n_0\). Với \(m>n_0\), mọi trường hợp nhỏ hơn \(m\) đều đúng, nên bước quy nạp lại cho \(P(m)\) đúng, mâu thuẫn.

Lập luận này dựa vào tính chất mọi tập con không rỗng của các số nguyên bị chặn dưới đều có phần tử nhỏ nhất. Đây là lý do phụ thuộc vào chỉ số nhỏ hơn không tạo một vòng lặp vô căn cứ.

## 4. Ví dụ 1: mọi số nguyên từ 2 trở lên là tích các số nguyên tố

### 4.1. Phát biểu chính xác

Với mọi số nguyên \(n\ge2\), \(n\) viết được dưới dạng một tích hữu hạn của các số nguyên tố. Một số nguyên tố tự nó được xem là một tích chỉ có một thừa số.

Gọi \(P(n)\) là phát biểu trên đối với \(n\).

### 4.2. Cơ sở

\(n=2\) là số nguyên tố, nên có biểu diễn một thừa số:

\[
2=2.
\]

Vậy \(P(2)\) đúng.

### 4.3. Bước quy nạp mạnh

Xét \(n\ge3\) và giả sử \(P(j)\) đúng với mọi số nguyên \(j\) thỏa:

\[
2\le j<n.
\]

Có hai trường hợp.

**Trường hợp 1: \(n\) nguyên tố.** Khi đó chính \(n\) là biểu diễn cần tìm.

**Trường hợp 2: \(n\) là hợp số.** Theo định nghĩa, có các số nguyên \(a,b\) sao cho:

\[
n=ab,
\qquad
2\le a<n,
\qquad
2\le b<n.
\]

Vì cả \(a\) và \(b\) nằm trong phạm vi giả thiết quy nạp, chúng đều là tích hữu hạn các số nguyên tố. Giả sử:

\[
a=p_1p_2\cdots p_r,
\qquad
b=q_1q_2\cdots q_s.
\]

Suy ra:

\[
n=ab=p_1\cdots p_rq_1\cdots q_s,
\]

cũng là một tích hữu hạn các số nguyên tố. Vậy \(P(n)\) đúng.

Theo quy nạp mạnh, mệnh đề đúng với mọi \(n\ge2\). \(\square\)

### 4.4. Vì sao quy nạp mạnh phù hợp?

Thừa số \(a,b\) không nhất thiết bằng \(n-1\). Nếu \(n=60\), một cách tách là \(60=6\cdot10\), nên cần thông tin về \(6\) và \(10\), không phải chỉ về \(59\).

Chỉ giả sử \(P(n-1)\) không trực tiếp cung cấp các kết quả ấy. Quy nạp mạnh cho phép dùng bất kỳ chỉ số nhỏ hơn nào nằm trong miền.

Chứng minh trên chỉ thiết lập **sự tồn tại** của phân tích thừa số nguyên tố. Tính duy nhất của phân tích là một mệnh đề khác, chưa được chứng minh ở đây.

## 5. Nhiều trường hợp cơ sở khi bước giảm đi nhiều đơn vị

Một bài quy nạp mạnh không luôn chỉ có một phép tính cơ sở. Số trường hợp cần kiểm tra phụ thuộc vào cách bước quy nạp giảm bài toán và mốc áp dụng của bước đó.

### Ví dụ: ghép số lượng bằng các nhóm 3 hoặc 4

**Mệnh đề.** Với mọi số nguyên \(n\ge6\), tồn tại \(a,b\in\mathbb Z_{\ge0}\) sao cho:

\[
n=3a+4b.
\]

Có thể hiểu \(n\) là số vật cần chia thành những nhóm gồm \(3\) hoặc \(4\) vật.

**Cơ sở:**

\[
6=3\cdot2+4\cdot0,
\]

\[
7=3\cdot1+4\cdot1,
\]

\[
8=3\cdot0+4\cdot2.
\]

Vậy \(P(6),P(7),P(8)\) đều đúng.

**Bước quy nạp mạnh.** Xét \(n\ge9\). Giả sử mọi số nguyên \(j\) với \(6\le j<n\) đều biểu diễn được. Vì:

\[
6\le n-3<n,
\]

áp dụng giả thiết quy nạp cho \(n-3\), có \(a,b\ge0\) nguyên sao cho:

\[
n-3=3a+4b.
\]

Do đó:

\[
n=3(a+1)+4b.
\]

Vì \(a+1,b\) vẫn là các số nguyên không âm, \(P(n)\) đúng. Kết luận đúng với mọi \(n\ge6\). \(\square\)

### 5.1. Vì sao phải kiểm tra 7 và 8?

Bước trên chỉ áp dụng khi \(n\ge9\), để bảo đảm \(n-3\ge6\). Nếu chỉ kiểm tra \(n=6\), ta chưa có cơ sở cho \(7\) và \(8\).

Giả thiết “mọi trường hợp nhỏ hơn đều đúng” không tự biến các trường hợp đầu còn bỏ trống thành định lý. Khi muốn bước quy nạp chỉ bắt đầu từ một ngưỡng lớn hơn, mọi trường hợp giữa mốc đầu và ngưỡng đó phải được giải quyết riêng.

## 6. Ví dụ 3: dãy phụ thuộc vào hai số hạng trước

Cho dãy:

\[
F_0=0,
\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}
\qquad(n\ge2).
\]

Ta chứng minh:

\[
F_n\le2^n
\qquad\text{với mọi }n\ge0.
\]

**Cơ sở:**

\[
F_0=0\le1=2^0,
\qquad
F_1=1\le2=2^1.
\]

**Bước quy nạp mạnh.** Xét \(n\ge2\) và giả sử \(F_j\le2^j\) với mọi \(0\le j<n\). Vì \(n-1,n-2\) đều trong phạm vi đó:

\[
\begin{aligned}
F_n
&=F_{n-1}+F_{n-2}\\
&\le2^{n-1}+2^{n-2}\\
&=3\cdot2^{n-2}\\
&\le4\cdot2^{n-2}\\
&=2^n.
\end{aligned}
\]

Vậy chặn đúng với mọi \(n\ge0\). \(\square\)

Bài này chỉ dùng hai trường hợp trước. Quy nạp mạnh vẫn hợp lệ vì cho phép dùng một tập con của các giả thiết được cung cấp.

Hai cơ sở cần thiết để khởi động công thức truy hồi ở \(n=2\). Không được áp dụng công thức với \(n=1\), vì khi đó sẽ xuất hiện chỉ số \(-1\), ngoài định nghĩa của dãy.

## 7. Quy nạp mạnh suy ra quy nạp thông thường

Giả sử đã có:

\[
P(n_0),
\]

và với mọi \(k\ge n_0\):

\[
P(k)\to P(k+1).
\]

Muốn dùng quy nạp mạnh, trong bước quy nạp ta được giả sử:

\[
P(n_0),\ldots,P(k).
\]

Trong số các giả thiết ấy có \(P(k)\). Áp dụng bước thông thường đã biết, suy ra \(P(k+1)\).

Do đó, mọi chứng minh theo mẫu quy nạp thông thường đều có thể được xem là một trường hợp sử dụng quy nạp mạnh, trong đó chỉ dùng trường hợp cuối cùng của giả thiết mạnh.

## 8. Quy nạp thông thường suy ra quy nạp mạnh

Chiều này giải thích vì sao quy nạp mạnh không có sức mạnh logic vượt quy nạp thông thường.

Giả sử ta đã chứng minh được cơ sở \(P(n_0)\) và bước mạnh:

\[
\bigl(P(n_0)\land\cdots\land P(k)\bigr)
\to P(k+1).
\]

Đặt một mệnh đề tích lũy:

\[
Q(k):\quad
\forall j\in\mathbb Z,\ n_0\le j\le k\to P(j).
\]

Nói bằng lời, \(Q(k)\) là “mọi trường hợp từ \(n_0\) đến \(k\) đều đúng”.

### 8.1. Cơ sở cho Q

\(Q(n_0)\) chỉ yêu cầu \(P(n_0)\), đã có theo cơ sở.

### 8.2. Bước quy nạp thông thường cho Q

Giả sử \(Q(k)\) đúng. Khi đó đã có tất cả:

\[
P(n_0),\ldots,P(k).
\]

Áp dụng bước mạnh đã được thiết lập, suy ra \(P(k+1)\). Kết hợp các trường hợp cũ trong \(Q(k)\) với trường hợp mới này, có:

\[
Q(k+1).
\]

Vậy \(Q(k)\to Q(k+1)\). Theo quy nạp thông thường, \(Q(k)\) đúng với mọi \(k\ge n_0\). Với mỗi \(n\ge n_0\), lấy \(k=n\), ta được \(P(n)\).

### 8.3. Ý nghĩa của phép biến đổi

Quy nạp mạnh trên \(P\) có thể được viết thành quy nạp thông thường trên phát biểu tích lũy \(Q\). Một phương pháp cung cấp các trường hợp trước trực tiếp trong giả thiết, phương pháp kia đóng gói chúng vào một mệnh đề lớn hơn.

Điều quan trọng là chọn cách giúp cấu trúc phụ thuộc của bài toán rõ nhất, thay vì tranh luận phương pháp nào “mạnh hơn” theo tên gọi.

## 9. Đóng gói một số hữu hạn trường hợp trước

Không phải lúc nào cũng cần tích lũy toàn bộ lịch sử. Nếu bước mới chỉ phụ thuộc vào hai trường hợp liên tiếp, có thể đặt:

\[
Q(k)=P(k)\land P(k+1).
\]

Từ \(Q(k)\), nếu suy ra được \(P(k+2)\), ta sẽ có:

\[
P(k+1)\land P(k+2)=Q(k+1).
\]

Đây là quy nạp thông thường trên một cặp mệnh đề.

Với ví dụ dãy \(F_n\), có thể chọn:

\[
Q(k):\quad
F_k\le2^k
\quad\land\quad
F_{k+1}\le2^{k+1}.
\]

Cơ sở chứa hai chặn tại \(0\) và \(1\). Bước từ \(Q(k)\) đến \(Q(k+1)\) giữ lại chặn tại \(k+1\) và chứng minh thêm chặn tại \(k+2\) bằng truy hồi.

Quy nạp mạnh thường ngắn hơn khi các chỉ số cần dùng thay đổi theo dữ liệu, như các thừa số của một số hợp. Quy nạp thông thường trên một nhóm cố định thường thuận tiện khi có truy hồi phụ thuộc vào một số hữu hạn vị trí trước.

## 10. Ứng dụng: chứng minh thuật toán chia để trị

Xét thuật toán sắp xếp kiểu chia đôi:

```text
function sort(a):
    if length(a) <= 1:
        return a

    split a into left and right
    sorted_left = sort(left)
    sorted_right = sort(right)
    return merge(sorted_left, sorted_right)
```

Ta làm việc với dãy hữu hạn. Giả sử các thành phần hỗ trợ đã có đặc tả được chứng minh độc lập:

- `split` tạo hai dãy có độ dài \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\), giữ nguyên tổng đa tập phần tử.
- `merge` kết thúc với mọi hai dãy đã có thứ tự, trả dãy có thứ tự và giữ đúng đa tập phần tử của hai dãy đầu vào.

Đa tập ghi nhận cả giá trị lẫn số lần xuất hiện, nên yêu cầu này không cho phép làm mất phần tử lặp.

### 10.1. Chọn mệnh đề quy nạp đủ mạnh

Đặt \(P(n)\):

> Với mọi dãy \(a\) có độ dài \(n\), `sort(a)` kết thúc và trả một dãy không giảm có cùng đa tập phần tử với \(a\).

Phát biểu nói về **mọi dãy có độ dài \(n\)**. Chỉ chứng minh cho một dãy mẫu ở mỗi độ dài sẽ không đủ áp dụng vào hai dãy con tùy dữ liệu.

### 10.2. Cơ sở

Với \(n=0\) hoặc \(n=1\), hàm trả ngay dãy ban đầu. Dãy có thứ tự và không thay đổi phần tử. Thuật toán kết thúc.

### 10.3. Bước quy nạp mạnh

Xét \(n\ge2\). Giả sử \(P(j)\) đúng với mọi \(0\le j<n\).

Hai dãy con có kích thước:

\[
\left\lfloor\frac n2\right\rfloor,
\qquad
\left\lceil\frac n2\right\rceil.
\]

Với \(n\ge2\), cả hai kích thước đều nhỏ hơn \(n\). Vì vậy, giả thiết quy nạp áp dụng được cho cả hai lời gọi đệ quy:

1. Hai lời gọi kết thúc.
2. Mỗi lời gọi trả dãy có thứ tự.
3. Mỗi lời gọi bảo toàn đa tập phần tử của dãy con tương ứng.

Sau đó `merge` được gọi với đúng tiền điều kiện của nó. Theo đặc tả của `merge`, lời gọi kết thúc và trả dãy có thứ tự chứa đúng đa tập phần tử của hai dãy con đã sắp xếp.

Kết hợp với tính bảo toàn của `split`, đầu ra có cùng đa tập phần tử với dãy ban đầu. Vậy \(P(n)\) đúng.

Theo quy nạp mạnh, thuật toán có tính chất đã nêu với mọi độ dài hữu hạn. \(\square\)

### 10.4. Vai trò của các giả thiết hỗ trợ

Chứng minh trên không thay thế chứng minh cho `merge`. Nó cho thấy khi đã có hợp đồng đúng của `split` và `merge`, quy nạp mạnh nối các hợp đồng đó với tính đúng đắn của hai lời gọi trên dữ liệu nhỏ hơn.

Nếu một nhánh đệ quy có thể giữ nguyên kích thước \(n\), ta không được áp dụng giả thiết quy nạp cho nhánh đó. Phải tìm một đại lượng giảm khác hoặc sửa thuật toán.

## 11. Chọn phương pháp dựa vào quan hệ phụ thuộc

| Bước mới cần dùng gì? | Cách trình bày thường thuận tiện |
|---|---|
| Chỉ trường hợp ngay trước | Quy nạp thông thường |
| Hai hoặc vài trường hợp liên tiếp cố định | Quy nạp mạnh hoặc quy nạp trên một nhóm mệnh đề |
| Các chỉ số nhỏ hơn thay đổi theo đối tượng | Quy nạp mạnh |
| Nhiều bài toán con có kích thước nhỏ hơn | Quy nạp mạnh theo kích thước |

Để quyết định, hãy thử viết bước mới trước: muốn chứng minh \(P(n)\), cần biết \(P(j)\) ở những \(j\) nào? Câu trả lời chỉ ra giả thiết quy nạp và các trường hợp cơ sở cần có.

Các phương pháp tương đương về nguyên lý không có nghĩa mọi cách viết dài ngắn như nhau. Chọn giả thiết bám sát bài toán giúp tránh phải giấu thông tin cần dùng trong những bổ đề không cần thiết.

## 12. Các lỗi thường gặp

### 12.1. Dùng chính trường hợp đang chứng minh

Nếu đang chứng minh \(P(n)\), không được viện dẫn \(P(n)\) trong giả thiết mạnh. Phạm vi hợp lệ là \(n_0\le j<n\).

### 12.2. Dùng chỉ số ngoài miền

Nếu mệnh đề bắt đầu từ \(n=6\), không được áp dụng giả thiết cho \(n-3=4\). Trước khi gọi giả thiết, kiểm tra cả cận dưới lẫn cận trên.

### 12.3. Bỏ các trường hợp đầu mà bước quy nạp chưa bao phủ

Một bước chỉ áp dụng từ \(n\ge9\) không tự chứng minh \(n=7,8\). Tất cả các trường hợp trước ngưỡng phải được xử lý.

### 12.4. Ghi giả thiết thông thường nhưng dùng như giả thiết mạnh

Nếu chỉ viết “giả sử \(P(k)\)” rồi dùng \(P(k-1)\), chứng minh chưa khai báo đủ giả thiết. Có thể sửa bằng cách phát biểu đúng quy nạp mạnh hoặc đóng gói hai trường hợp vào một mệnh đề quy nạp thông thường.

### 12.5. Chỉ chứng minh cho một đối tượng ở mỗi kích thước

Trong bài về thuật toán, \(P(n)\) thường cần nói về mọi dữ liệu kích thước \(n\). Một dãy hoặc một cây mẫu không đại diện cho mọi cấu trúc cùng kích thước nếu chưa có lập luận tổng quát.

### 12.6. Quên tính giảm của kích thước

“Thuật toán gọi đệ quy” chưa đủ để áp dụng quy nạp mạnh. Mỗi lời gọi phải có tham số đo nhỏ hơn trường hợp hiện tại và vẫn nằm trong miền đã xét.

## 13. Khung viết một chứng minh quy nạp mạnh

```text
Đặt P(n) là ... với n ≥ n0.

Cơ sở:
Kiểm tra tất cả trường hợp đầu cần thiết.

Bước quy nạp:
Xét n ở ngưỡng mà bước tổng quát áp dụng được.
Giả sử P(j) đúng với mọi n0 ≤ j < n.
Xác định các chỉ số j1, j2, ... cần sử dụng.
Kiểm tra n0 ≤ ji < n cho từng chỉ số.
Áp dụng giả thiết quy nạp cho các trường hợp đó.
Kết hợp kết quả để chứng minh P(n).

Kết luận:
Theo quy nạp mạnh, P(n) đúng với mọi n ≥ n0.
```

Khi viết bài hoàn chỉnh, không cần lặp mọi câu nếu bước đó hiển nhiên. Tuy nhiên, kiểm tra miền của chỉ số và phạm vi của giả thiết là phần không được bỏ qua về mặt lập luận.

## 14. Bài tập có lời giải

### Bài 1: Viết đúng giả thiết mạnh

Muốn chứng minh \(P(n)\) với mọi \(n\ge3\). Trong bước đang xét \(n\), giả thiết mạnh nên viết thế nào?

**Lời giải:** giả sử \(P(j)\) đúng với mọi số nguyên \(j\) thỏa \(3\le j<n\). Không bao gồm \(P(n)\), và không tự bao gồm các chỉ số nhỏ hơn \(3\).

### Bài 2: Phát hiện thiếu cơ sở

Một bài chứng minh mệnh đề cho mọi \(n\ge6\), dùng bước từ \(P(n-3)\) đến \(P(n)\) khi \(n\ge9\), nhưng chỉ kiểm tra \(P(6)\). Còn thiếu gì?

**Lời giải:** cần xử lý \(P(7)\) và \(P(8)\), hoặc cung cấp bước khác bao phủ chúng. Bước giảm \(3\) từ \(n\ge9\) không chạm đến hai trường hợp đó từ cơ sở duy nhất \(6\).

### Bài 3: Đóng gói thành quy nạp thông thường

Nếu bước chứng minh \(P(n)\) cần cả \(P(n-1)\) và \(P(n-2)\), có thể chọn mệnh đề tích lũy ngắn nào?

**Lời giải:** chọn \(Q(k)=P(k)\land P(k+1)\). Từ \(Q(k)\), dùng hai mệnh đề để chứng minh \(P(k+2)\), rồi giữ lại \(P(k+1)\) để có \(Q(k+1)\). Cơ sở phải chứng minh hai trường hợp ban đầu tương ứng.

### Bài 4: Kiểm tra chỉ số ở bài phân tích thừa số

Trong chứng minh cho số hợp \(n=ab\), tại sao không đủ chỉ biết \(a<n\)?

**Lời giải:** còn cần \(a\ge2\) để \(a\) thuộc miền của mệnh đề quy nạp. Tương tự, phải kiểm tra \(2\le b<n\). Cả hai điều kiện được bảo đảm bởi cách chọn các thừa số của số hợp.

### Bài 5: Một biểu diễn bằng nhóm 4 và 5

Chứng minh mọi số nguyên \(n\ge12\) có dạng \(4a+5b\), với \(a,b\) nguyên không âm.

**Lời giải:** kiểm tra:

\[
12=4\cdot3,\quad
13=4\cdot2+5,\quad
14=4+5\cdot2,\quad
15=5\cdot3.
\]

Với \(n\ge16\), có \(12\le n-4<n\). Theo giả thiết mạnh, \(n-4=4a+5b\). Suy ra \(n=4(a+1)+5b\), với các hệ số vẫn nguyên không âm. Kết luận theo quy nạp mạnh.

### Bài 6: Phát biểu đúng cho thuật toán

Để chứng minh một thuật toán sắp xếp đúng theo độ dài, tại sao \(P(n)\) nên nói “mọi dãy độ dài \(n\)” thay vì “một dãy độ dài \(n\)”?

**Lời giải:** dãy con được tạo ra có thể là bất kỳ dữ liệu nào ở kích thước đó. Một kết quả tồn tại cho một dãy không bảo đảm đúng cho dãy con thực tế. Phát biểu phổ dụng mới cung cấp giả thiết đủ để áp dụng cho các lời gọi đệ quy.

### Bài 7: Một nhánh không giảm

Một hàm trên dữ liệu kích thước \(n\) gọi lại chính nó với dữ liệu cũng kích thước \(n\). Có thể dùng ngay giả thiết quy nạp mạnh theo kích thước không?

**Lời giải:** không. Giả thiết chỉ bao phủ kích thước nhỏ hơn \(n\). Cần chứng minh một đại lượng khác giảm theo thứ tự có cơ sở, hoặc thay đổi thuật toán để các lời gọi đáp ứng điều kiện giảm cần thiết.

## 15. Điều cần giữ khi thực hành

Quy nạp mạnh cho phép dùng mọi trường hợp nhỏ hơn, nhưng vẫn yêu cầu cơ sở đầy đủ và bước quy nạp không sử dụng chính điều đang cần chứng minh. Mỗi lần áp dụng giả thiết, hãy kiểm tra chỉ số thuộc miền và nhỏ hơn trường hợp hiện tại.

Quy nạp mạnh và quy nạp thông thường tương đương: có thể đóng gói lịch sử của \(P\) thành một mệnh đề tích lũy \(Q\). Trong thực hành, hãy chọn cách trình bày bộc lộ rõ cấu trúc phụ thuộc của số, dãy hoặc các lời gọi thuật toán. Điều đó giúp chứng minh ngắn hơn và làm rõ vì sao mọi trường hợp đều được bao phủ.