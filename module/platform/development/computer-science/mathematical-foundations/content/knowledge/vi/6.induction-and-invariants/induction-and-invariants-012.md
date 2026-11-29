# Lỗi thường gặp khi chọn giả thiết hoặc bước cơ sở

Một bài quy nạp có thể trông đủ hai phần “cơ sở” và “bước quy nạp” nhưng vẫn chưa chứng minh được mệnh đề. Cơ sở có thể nằm ngoài miền, bước chuyển có thể không áp dụng ở những chỉ số đầu, hoặc giả thiết quy nạp có thể quá yếu so với điều đang được sử dụng.

Trong chương **Quy nạp và bất biến** của nền tảng toán học cho khoa học máy tính, bài học này tập trung vào cách phát hiện các lỗ hổng đó. Mục tiêu là chọn đúng phát biểu cần quy nạp, xác định đủ các trường hợp đầu và kiểm tra sự phụ thuộc giữa các trường hợp. Các ví dụ bao gồm số học, dãy truy hồi, thuật toán đệ quy và bất biến vòng lặp.

## 1. Một chứng minh quy nạp cần ba lựa chọn khớp nhau

Trước khi kiểm tra phép tính, hãy xác định:

1. **Miền chỉ số:** cần chứng minh cho những số nguyên nào?
2. **Mệnh đề \(P(n)\):** chứa những biến và lượng từ nào?
3. **Bước phụ thuộc:** trường hợp mới cần những trường hợp nhỏ hơn nào?

Ví dụ, với mục tiêu:

\[
\forall n\ge n_0\;P(n),
\]

quy nạp thông thường cần:

\[
P(n_0)
\quad\text{và}\quad
\forall k\ge n_0,\ P(k)\to P(k+1).
\]

Nếu bước mới dùng nhiều trường hợp trước, có thể dùng quy nạp mạnh:

\[
P(n_0),\ldots,P(k)\to P(k+1),
\]

kèm cơ sở và các trường hợp đầu phù hợp.

Sai sót thường xảy ra khi miền, giả thiết và bước chuyển thuộc ba cách hiểu khác nhau. Chẳng hạn, phát biểu bắt đầu ở \(n=1\), giả thiết chỉ nói về \(k\), nhưng phép tính lại dùng \(k-1\) ở ngay bước đầu.

## 2. Có bước chuyển đúng nhưng không có cơ sở

Xét mệnh đề sai:

\[
P(n):\quad n=n+1
\qquad(n\in\mathbb N).
\]

Nếu giả sử \(P(k)\), tức \(k=k+1\), cộng \(1\) hai vế cho:

\[
k+1=k+2,
\]

chính là \(P(k+1)\). Vậy bước kéo theo:

\[
P(k)\to P(k+1)
\]

hợp lệ.

Nhưng cơ sở \(P(0)\) là \(0=1\), sai. Không có cơ sở, bước chuyển không tạo ra trường hợp đúng đầu tiên.

Đây không phải mâu thuẫn của phương pháp quy nạp. Một phép kéo theo có thể đúng ngay cả khi tiền đề của nó sai. Quy nạp cần cả cơ sở lẫn bước chuyển.

### Cách sửa thói quen trình bày

Không kết luận chỉ sau khi viết “giả sử đúng với \(k\), suy ra đúng với \(k+1\)”. Phải chỉ rõ trường hợp bắt đầu nào đã được chứng minh độc lập và vì sao nó nằm trong miền mục tiêu.

## 3. Chọn cơ sở ngoài miền hoặc tại nơi biểu thức chưa xác định

Nếu mục tiêu là một phát biểu có \(1/n\) trên miền \(n\ge1\), không thể thay \(n=0\) rồi coi đó là cơ sở, vì biểu thức không xác định tại \(0\).

Ví dụ:

\[
P(n):\quad \frac1n\le1
\qquad(n\ge1).
\]

Cơ sở tự nhiên là \(n=1\), với \(1/1\le1\).

Mốc \(0\) không có vai trò đặc biệt bắt buộc trong mọi chứng minh. Mốc cơ sở do miền của định lý và dạng bước chuyển quyết định.

Có thể bắt đầu sớm hơn miền cần kết luận nếu phát biểu đã được mở rộng hợp lệ và bước quy nạp thực sự nối đến miền ấy. Nhưng không được tự dùng những giá trị mà định nghĩa chưa cho phép.

### Một trường hợp dễ nhầm với cấu trúc dữ liệu

- Nếu chuỗi rỗng thuộc miền, quy nạp theo độ dài thường bắt đầu ở \(0\).
- Nếu định lý chỉ nói về cây không rỗng, cơ sở thường là cây nhỏ nhất có thể xuất hiện, chẳng hạn một lá.
- Nếu loại cây được định nghĩa chỉ bằng `Leaf` và `Branch`, không nên mở một trường hợp `Empty` không thuộc loại đó.

Cơ sở phải bao phủ các cấu trúc nhỏ nhất thực sự thuộc miền của phát biểu.

## 4. Một cơ sở chưa đủ khi bước chuyển bỏ qua chỉ số

Xét lập luận sai:

```text
0 là số chẵn.
Nếu k chẵn thì k + 2 chẵn.
Vậy mọi số tự nhiên đều chẵn.
```

Cơ sở đúng và bước chuyển cũng đúng. Nhưng bước chuyển từ \(k\) đến \(k+2\) chỉ nối:

\[
0\to2\to4\to6\to\cdots
\]

Nó không chạm tới các chỉ số lẻ.

Muốn dùng một bước tăng \(2\) để bao phủ mọi số tự nhiên, thường cần hai điểm bắt đầu, chẳng hạn \(0\) và \(1\). Trong ví dụ này, \(1\) không chẵn, nên không thể sửa chứng minh bằng cách thêm một cơ sở đúng; chính kết luận ban đầu sai.

Một kết luận đúng là:

\[
\forall m\in\mathbb N,\quad 2m\text{ chẵn}.
\]

Ở đây có thể quy nạp thông thường theo \(m\).

### Nguyên tắc kiểm tra

Hãy hình dung các chỉ số mà bước chuyển thực sự đi qua. Nếu có nhiều dãy chỉ số tách rời, cơ sở phải bao phủ chúng hoặc miền mục tiêu phải được giới hạn tương ứng.

## 5. Bước quy nạp chỉ đúng sau một ngưỡng

Xét phát biểu:

\[
2^n\ge n^2.
\]

Nó đúng tại \(n=0,1,2\), nhưng sai tại \(n=3\), vì \(8<9\). Do đó, kiểm tra vài cơ sở nhỏ không đủ cho kết luận ở mọi \(n\ge0\).

Một phép tính thường được thử là:

\[
2^{k+1}=2\cdot2^k\ge2k^2.
\]

Để đi tiếp đến \((k+1)^2\), cần:

\[
2k^2\ge(k+1)^2.
\]

Điều kiện này không đúng với mọi \(k\ge0\). Chẳng hạn, tại \(k=2\), nó trở thành \(8\ge9\), sai.

### 5.1. Một phiên bản và chứng minh hợp lệ

Phát biểu:

\[
\forall n\ge4,\quad 2^n\ge n^2
\]

đúng.

**Cơ sở:** \(2^4=16=4^2\).

**Bước:** giả sử \(2^k\ge k^2\) với \(k\ge4\). Ta có:

\[
2^{k+1}\ge2k^2.
\]

Mặt khác:

\[
2k^2-(k+1)^2=k^2-2k-1=k(k-2)-1.
\]

Với \(k\ge4\), biểu thức cuối ít nhất bằng \(4\cdot2-1=7>0\). Vậy:

\[
2^{k+1}\ge2k^2\ge(k+1)^2.
\]

Kết luận theo quy nạp từ mốc \(4\).

Bài học ở đây là phải kiểm tra **ngưỡng áp dụng của bước**, thay vì chỉ đếm số cơ sở đã thử. Một bước không dùng được ở chỗ nối đầu tiên sẽ làm chuỗi chứng minh bị đứt.

## 6. Dùng trường hợp trước nhưng chưa khai báo đủ giả thiết

Cho dãy:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2).
\]

Muốn chứng minh \(F_n\le2^n\), nếu chỉ giả sử:

\[
F_k\le2^k,
\]

thì chưa có cơ sở trực tiếp cho:

\[
F_{k-1}\le2^{k-1}.
\]

Vì vậy, dòng:

\[
F_{k+1}=F_k+F_{k-1}\le2^k+2^{k-1}
\]

đang dùng nhiều thông tin hơn giả thiết đã khai báo.

Có hai cách sửa thông dụng.

### 6.1. Dùng quy nạp mạnh

Khi chứng minh trường hợp \(n\ge2\), giả sử:

\[
F_j\le2^j
\qquad\text{với mọi }0\le j<n.
\]

Khi đó được dùng cả \(j=n-1\) và \(j=n-2\). Cần kiểm tra cơ sở tại \(0\) và \(1\), vì công thức truy hồi chỉ áp dụng từ \(2\).

### 6.2. Quy nạp thông thường trên một phát biểu mạnh hơn

Đặt:

\[
Q(k):\quad
F_k\le2^k
\quad\land\quad
F_{k+1}\le2^{k+1}.
\]

Từ \(Q(k)\), giữ lại chặn tại \(k+1\), dùng hai chặn để chứng minh chặn tại \(k+2\), rồi được \(Q(k+1)\).

Việc tăng cường mệnh đề là hợp lệ khi cơ sở và bước quy nạp đều được chứng minh cho mệnh đề mới. Không được chỉ thêm một sự kiện thuận tiện vào giả thiết mà không thiết lập nó bằng nguyên lý tương ứng.

## 7. Nhiều cơ sở khi tham chiếu lùi nhiều đơn vị

Giả sử cần chứng minh \(P(n)\) cho mọi \(n\ge6\), và bước tổng quát dùng \(P(n-3)\) để suy ra \(P(n)\).

Muốn gọi giả thiết ở \(n-3\), phải có:

\[
6\le n-3<n.
\]

Cận dưới đòi \(n\ge9\). Vậy bước tổng quát chỉ xử lý các trường hợp từ \(9\) trở đi. Những trường hợp \(6,7,8\) phải được giải quyết riêng.

### Ví dụ: biểu diễn bằng nhóm 3 và 4

Muốn chứng minh mọi \(n\ge6\) có dạng \(3a+4b\), với \(a,b\) nguyên không âm, có các cơ sở:

\[
6=3+3,\qquad7=3+4,\qquad8=4+4.
\]

Với \(n\ge9\), theo giả thiết cho \(n-3\):

\[
n-3=3a+4b.
\]

Do đó:

\[
n=3(a+1)+4b.
\]

Nếu chỉ kiểm tra \(6\), câu “theo giả thiết mọi trường hợp nhỏ hơn đều đúng” không tự hợp thức hóa \(7\) và \(8\). Quy nạp mạnh vẫn phải có một bước áp dụng được cho mọi trường hợp ngoài nhóm cơ sở đã xử lý.

## 8. Giả thiết quá yếu khi tham số phụ thay đổi

Một lỗi khó thấy hơn xuất hiện trong thuật toán đệ quy có biến tích lũy.

Định nghĩa giai thừa:

\[
0!=1,
\qquad
(n+1)!=(n+1)n!.
\]

Xét mã giả trên số nguyên toán học:

```text
function fact_acc(n, a):
    require n >= 0 and n is an integer
    require a is an integer

    if n == 0:
        return a
    return fact_acc(n - 1, a * n)
```

Mục tiêu ban đầu:

\[
fact\_acc(n,1)=n!.
\]

Nếu giả thiết quy nạp chỉ là:

\[
fact\_acc(k,1)=k!,
\]

thì khi xử lý \(n=k+1\), lời gọi đệ quy là:

\[
fact\_acc(k,k+1),
\]

với tham số thứ hai bằng \(k+1\), không phải \(1\). Giả thiết yếu không áp dụng được trực tiếp.

### 8.1. Tăng cường phát biểu đúng cách

Đặt:

\[
P(n):\quad
\forall a\in\mathbb Z,\quad fact\_acc(n,a)=a\,n!.
\]

**Cơ sở:** với mọi \(a\in\mathbb Z\):

\[
fact\_acc(0,a)=a=a\cdot0!.
\]

**Bước:** giả sử \(P(k)\) đúng. Với \(a\in\mathbb Z\) tùy ý:

\[
\begin{aligned}
fact\_acc(k+1,a)
&=fact\_acc(k,a(k+1))\\
&=a(k+1)k!\\
&=a(k+1)!.
\end{aligned}
\]

Dòng thứ hai dùng giả thiết tại tham số nguyên \(a(k+1)\), được phép vì giả thiết đúng với **mọi** \(a\).

Sau khi chứng minh phát biểu mạnh, thay \(a=1\) để được mục tiêu ban đầu. Tham số \(n\) giảm một ở mỗi lời gọi và có cơ sở tại \(0\), nên đệ quy cũng kết thúc.

### 8.2. Ý nghĩa của ví dụ

Đôi khi mục tiêu ban đầu đúng nhưng quá yếu để tự làm giả thiết quy nạp. Cần mở rộng phát biểu để nó ổn định dưới phép biến đổi của lời gọi đệ quy.

Tăng cường giả thiết ở đây thực chất là chứng minh một định lý mạnh hơn, chứ không phải được quyền giả sử thêm điều chưa có cơ sở.

## 9. Giả sử chính trường hợp đang chứng minh

Trong quy nạp thông thường, khi chứng minh \(P(k+1)\), giả thiết là \(P(k)\). Trong quy nạp mạnh, có thể giả sử tất cả trường hợp đến \(k\), nhưng vẫn không có \(P(k+1)\).

Những câu sau cần được kiểm tra kỹ:

```text
Giả sử mệnh đề đúng với mọi n.
Xét n = k + 1, suy ra điều cần chứng minh.
```

Nếu “mọi \(n\)” không bị giới hạn ở những chỉ số nhỏ hơn theo nguyên lý quy nạp, toàn bộ kết luận đã bị đưa vào giả thiết.

Tương tự, một cơ sở không được chứng minh bằng cách viện dẫn “giả thiết quy nạp” chưa được thiết lập. Cơ sở là điểm khởi đầu độc lập của chuỗi suy luận.

### Cách viết ít gây nhầm

- Thông thường: “Giả sử \(P(k)\) đúng, với \(k\ge n_0\) tùy ý. Ta chứng minh \(P(k+1)\).”
- Mạnh: “Giả sử \(P(j)\) đúng với mọi \(n_0\le j<n\). Ta chứng minh \(P(n)\).”

Nêu rõ cận giúp phân biệt một giả thiết hợp lệ với việc giả sử luôn kết luận.

## 10. Một bước ghép dùng phần giao nhưng phần giao có thể rỗng

Xét phát biểu sai:

> Trong mọi nhóm hữu hạn không rỗng các vật có màu, tất cả các vật có cùng màu.

Một “chứng minh” đề xuất:

1. Nhóm một vật hiển nhiên có cùng màu.
2. Giả sử mọi nhóm \(k\) vật đều cùng màu.
3. Với nhóm \(k+1\) vật, bỏ vật cuối để được nhóm \(k\) vật cùng màu; bỏ vật đầu để được nhóm \(k\) vật cùng màu.
4. Hai nhóm có vật chung, nên màu của chúng giống nhau; vậy cả nhóm cùng màu.

Lỗi ở bước 4 khi \(k=1\). Nhóm \(2\) vật được tách thành hai nhóm một vật **không có phần tử chung**. Không có vật làm cầu nối để suy ra hai màu giống nhau.

Với \(k\ge2\), phần giao có \(k-1\ge1\) vật, nhưng bước quy nạp cần áp dụng ngay từ \(k=1\). Cơ sở đúng không được nối đến trường hợp \(2\).

Không thể sửa bằng cách tùy tiện thêm cơ sở \(2\), vì một nhóm gồm hai vật khác màu làm cơ sở ấy sai. Phản ví dụ cho thấy chính định lý quá mạnh.

Ví dụ này minh họa một kiểu thiếu giả thiết về tính không rỗng nằm ẩn trong bước quy nạp, thay vì xuất hiện trong công thức đại số.

## 11. Chỉ kiểm tra một đối tượng ở mỗi kích thước

Khi quy nạp theo độ dài chuỗi hoặc số nút cây, \(P(n)\) thường phải nói:

> Mọi cấu trúc có kích thước \(n\) đều thỏa tính chất.

Nếu chỉ chứng minh một cây cân bằng cụ thể ở mỗi kích thước, chưa bao phủ các cây có hình dạng khác.

Trong một cây \(n\) nút, kích thước hai cây con có thể là nhiều giá trị nhỏ hơn \(n\). Giả thiết mạnh cần áp dụng cho **mọi cây** ở các kích thước đó, không chỉ một cây mẫu.

Ngoài ra, cách xây dựng trong bước quy nạp phải bao phủ toàn bộ loại cấu trúc của định lý. Một bước luôn tạo nút có hai con không rỗng chỉ bao phủ cây đầy đủ, không tự bao phủ cây có nút một con nếu loại cây ban đầu cho phép.

## 12. Liên hệ với bất biến vòng lặp

Chứng minh bất biến là quy nạp theo số lần lặp, nên các lỗi chọn cơ sở và giả thiết cũng xuất hiện ở đây.

Xét vòng tính tổng:

```text
i = 0
s = 0
while i < n:
    s = s + A[i]
    i = i + 1
```

Bất biến phù hợp tại đầu vòng lặp:

\[
0\le i\le n,
\qquad
s=\sum_{j=0}^{i-1}A[j].
\]

- **Cơ sở:** sau khởi tạo, tiền tố đã xử lý rỗng và tổng bằng \(0\).
- **Duy trì:** thêm \(A[i]\), rồi tăng \(i\), nên quan hệ tiếp tục đúng.

Nếu chọn “\(s\) bằng tổng toàn bộ mảng” làm bất biến, nó thường sai ngay lúc khởi tạo. Nếu chọn chỉ “\(i\ge0\)”, bất biến quá yếu để chứng minh kết quả tính tổng.

Một bất biến hữu ích phải vừa đúng ở cơ sở, vừa được bảo toàn, vừa đủ mạnh để suy ra hậu điều kiện khi thoát. Chỉ kiểm tra một trong ba phần sẽ chưa đủ.

## 13. Cách kiểm tra nhanh cơ sở và giả thiết

Có thể dùng bảng sau trước khi hoàn thiện chứng minh:

| Câu hỏi | Lỗi có thể phát hiện |
|---|---|
| Miền bắt đầu ở đâu? | Kiểm tra cơ sở ngoài miền hoặc biểu thức chưa xác định |
| Bước tổng quát áp dụng từ đâu? | Có khoảng trống giữa cơ sở và bước |
| Bước tăng hoặc giảm bao nhiêu? | Bỏ sót một nhóm chỉ số |
| Bước mới dùng những chỉ số nào? | Giả thiết quá yếu hoặc chỉ số ngoài phạm vi |
| Tham số phụ có thay đổi không? | Cần lượng hóa rộng hơn trong giả thiết |
| Đối tượng nhỏ hơn có thuộc đúng loại không? | Dùng giả thiết cho cấu trúc ngoài miền |
| Có dùng chính trường hợp đang chứng minh không? | Vòng quanh |
| Cơ sở có được chứng minh độc lập không? | Dùng giả thiết quy nạp để chứng minh điểm khởi đầu |

Một cách thực hành là viết riêng tập chỉ số đã được giải quyết. Sau mỗi bước, xác định chính xác chỉ số mới nào được thêm vào. Nếu chuỗi không bao phủ toàn bộ miền mục tiêu, chứng minh còn thiếu.

## 14. Bài tập có lời giải

### Bài 1: Cơ sở nào phù hợp?

Muốn chứng minh một tính chất chứa \(1/n\) với mọi \(n\ge1\). Một bài kiểm tra \(n=0\) làm cơ sở. Lỗi là gì?

**Lời giải:** \(1/0\) không xác định và \(0\) không thuộc miền đã nêu. Cần chọn cơ sở hợp lệ, thường là \(n=1\), rồi kiểm tra bước từ \(k\) đến \(k+1\) với mọi \(k\ge1\).

### Bài 2: Bước nhảy hai đơn vị

Biết \(P(2)\) và \(P(k)\to P(k+2)\) với mọi \(k\ge2\). Có thể kết luận mọi \(P(n)\) với \(n\ge2\) không?

**Lời giải:** chưa. Các dữ kiện chỉ nối trực tiếp các chỉ số chẵn \(2,4,6,\ldots\). Cần xử lý chuỗi chỉ số lẻ, chẳng hạn bằng cơ sở \(P(3)\), nếu phát biểu đó đúng và bước áp dụng được.

### Bài 3: Thiếu cơ sở của truy hồi

Cho \(a_n\) được định nghĩa bằng \(a_{n-1},a_{n-2}\) từ \(n\ge2\). Một chứng minh chỉ kiểm tra \(P(0)\), rồi áp dụng truy hồi để chứng minh \(P(1)\). Có hợp lệ không?

**Lời giải:** không, vì truy hồi chưa áp dụng ở \(n=1\) và sẽ tham chiếu chỉ số \(-1\). Thông thường cần kiểm tra riêng \(P(0)\) và \(P(1)\), rồi thực hiện bước tổng quát từ \(n\ge2\).

### Bài 4: Giả thiết mạnh có bao gồm đích không?

Khi chứng minh \(P(n)\) cho \(n\ge5\), một bài giả sử \(P(j)\) đúng với mọi \(5\le j\le n\). Vấn đề là gì?

**Lời giải:** giả thiết đã chứa \(P(n)\), chính là mục tiêu hiện tại. Với quy nạp mạnh theo cách viết này, phạm vi đúng phải là \(5\le j<n\), cùng các cơ sở thích hợp.

### Bài 5: Chọn cơ sở khi giảm bốn đơn vị

Một bước dùng \(P(n-4)\) để chứng minh \(P(n)\), và miền bắt đầu ở \(n=12\). Nếu không có bước khác cho các chỉ số đầu, cần xử lý những cơ sở nào?

**Lời giải:** \(12,13,14,15\). Bước tổng quát chỉ dùng được từ \(n=16\), vì khi đó \(n-4\ge12\).

### Bài 6: Tham số tích lũy

Vì sao giả thiết \(fact\_acc(k,1)=k!\) không đủ để thay kết quả của lời gọi \(fact\_acc(k,a(k+1))\)?

**Lời giải:** tham số thứ hai của lời gọi không nhất thiết bằng \(1\). Cần phát biểu cho mọi tham số tích lũy, chẳng hạn \(\forall b\in\mathbb Z, fact\_acc(k,b)=b\,k!\), rồi áp dụng với \(b=a(k+1)\).

### Bài 7: Kiểm tra bước đầu tiên

Trong lập luận các nhóm đều cùng màu, tại sao cơ sở một vật đúng không đủ?

**Lời giải:** bước từ một vật lên hai vật dùng hai nhóm một vật có phần giao rỗng. Điều kiện “có vật chung” không đúng tại bước đầu, nên cơ sở không được nối đến trường hợp kế tiếp.

### Bài 8: Bất biến quá mạnh

Ở vòng tính tổng bắt đầu với \(s=0\), một người đặt bất biến “\(s\) bằng tổng toàn mảng”. Đó có phải một lựa chọn tốt chỉ vì nó đúng hậu điều kiện không?

**Lời giải:** không. Bất biến phải đúng sau khởi tạo. Tổng toàn mảng có thể khác \(0\), nên lựa chọn này sai ở cơ sở. Thay bằng tổng của tiền tố đã xử lý giúp thiết lập và duy trì quan hệ.

## 15. Điều cần giữ khi viết quy nạp

Hãy chọn mệnh đề đủ mạnh để áp dụng cho đúng các trường hợp và tham số mà bước mới sử dụng. Đồng thời, cơ sở phải bao phủ mọi trường hợp mà bước tổng quát chưa xử lý được. Số cơ sở không do một công thức cố định quyết định, mà phụ thuộc vào miền và cách giảm bài toán.

Trước khi kết luận, kiểm tra bước đầu tiên nối cơ sở với trường hợp mới, các chỉ số nhỏ nhất được tham chiếu và phạm vi của từng giả thiết. Những kiểm tra nhỏ này thường phát hiện các lỗ hổng mà một chuỗi biến đổi dài dễ che mất.