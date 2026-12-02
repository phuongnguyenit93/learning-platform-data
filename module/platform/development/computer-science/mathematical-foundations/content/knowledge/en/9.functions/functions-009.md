# Hàm đơn điệu và quan hệ với thứ tự

Nếu tăng một mức tài nguyên mà điều kiện khả thi vẫn được giữ, ta có một quan hệ đơn điệu giữa tài nguyên và kết quả. Nếu mở rộng một tập đầu vào mà tập kết quả không bị thu hẹp, ta cũng đang dùng tính đơn điệu, nhưng theo thứ tự bao hàm thay vì thứ tự số.

Bài học thuộc chương **Hàm số**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là định nghĩa hàm bảo toàn hoặc đảo thứ tự, phân biệt đơn điệu nghiêm ngặt với không nghiêm ngặt và áp dụng vào tập hợp, dãy và tìm kiếm nhị phân. Trọng tâm là điều kiện thứ tự nào được bảo đảm, trên miền nào, thay vì chỉ nhìn hình dạng một vài giá trị mẫu.

## 1. Thứ tự trên miền và tập đích

Một quan hệ \(\le\) là thứ tự bộ phận nếu có:

- Phản xạ: \(x\le x\).
- Phản đối xứng: \(x\le y\land y\le x\Rightarrow x=y\).
- Bắc cầu: \(x\le y\land y\le z\Rightarrow x\le z\).

Nếu với mọi \(x,y\), ít nhất một trong \(x\le y\), \(y\le x\) đúng, ta có thứ tự toàn phần.

Ví dụ:

- Thứ tự thông thường trên \(\mathbb R\), \(\mathbb Z\) là toàn phần.
- Quan hệ bao hàm \(\subseteq\) trên các tập con của một tập \(U\) là thứ tự bộ phận.

Hai tập \(\{a\}\), \(\{b\}\), với \(a\ne b\), không bao hàm nhau. Trong thứ tự bộ phận, có những cặp không so sánh được.

Với một thứ tự \(\le\), định nghĩa thứ tự nghiêm ngặt:

\[
x<y\iff x\le y\land x\ne y.
\]

Khi xét hàm giữa hai miền có thứ tự, cần giữ rõ thứ tự ở mỗi phía.

## 2. Hàm bảo toàn thứ tự và đảo thứ tự

Cho:

\[
f:(P,\le_P)\to(Q,\le_Q).
\]

### 2.1. Bảo toàn thứ tự

Hàm \(f\) là **không giảm**, hay bảo toàn thứ tự, nếu:

\[
\boxed{x\le_P y\Longrightarrow f(x)\le_Q f(y).}
\]

Đây là nghĩa của hàm đơn điệu tăng không nghiêm ngặt trong bài. Đầu vào tăng theo thứ tự không làm đầu ra giảm theo thứ tự tương ứng.

### 2.2. Đảo thứ tự

Hàm \(f\) là **không tăng**, hay đảo thứ tự, nếu:

\[
\boxed{x\le_P y\Longrightarrow f(y)\le_Q f(x).}
\]

Với số thực, có thể viết \(f(x)\ge f(y)\). Đầu vào tăng không làm đầu ra tăng.

Một số tài liệu dùng từ “đơn điệu” riêng cho bảo toàn thứ tự, tài liệu khác dùng nó chung cho không giảm hoặc không tăng. Vì vậy, nên phát biểu công thức hoặc nói rõ chiều đang dùng.

## 3. Nghiêm ngặt và không nghiêm ngặt

Trên các miền có thứ tự, ta có:

| Tính chất | Điều kiện |
|---|---|
| Không giảm | \(x\le y\Rightarrow f(x)\le f(y)\) |
| Không tăng | \(x\le y\Rightarrow f(x)\ge f(y)\) |
| Tăng nghiêm ngặt | \(x<y\Rightarrow f(x)<f(y)\) |
| Giảm nghiêm ngặt | \(x<y\Rightarrow f(x)>f(y)\) |

Ở hai dòng cuối, đầu vào phân biệt có thứ tự phải cho đầu ra phân biệt theo chiều tương ứng.

Ví dụ, hàm hằng \(f(x)=5\) vừa không giảm vừa không tăng. Nếu miền có ít nhất hai phần tử so sánh được phân biệt, nó không tăng nghiêm ngặt và không giảm nghiêm ngặt.

Trên miền có thứ tự toàn phần, một hàm vừa không giảm vừa không tăng phải là hàm hằng: mọi cặp đầu vào so sánh được, và hai chiều bất đẳng thức ép hai giá trị bằng nhau.

Không được dùng kết luận cuối này máy móc cho mọi thứ tự bộ phận, vì hai phần tử không so sánh được có thể không chịu ràng buộc với nhau.

## 4. Cách chứng minh bằng một cặp tùy ý

Để chứng minh không giảm:

1. Lấy \(x,y\) tùy ý trong miền.
2. Giả sử \(x\le y\).
3. Suy ra \(f(x)\le f(y)\) bằng định nghĩa và tính chất thứ tự.

Để bác bỏ, cần một cặp:

\[
x\le y
\quad\text{nhưng}\quad
f(x)\not\le f(y).
\]

Với đầu ra là số thực, đây là \(f(x)>f(y)\).

Nếu muốn bác bỏ tăng nghiêm ngặt, cần \(x<y\) nhưng \(f(x)\ge f(y)\). Trường hợp hai giá trị bằng nhau đã đủ làm tính nghiêm ngặt thất bại.

Thử một số điểm có thể tìm phản ví dụ. Để khẳng định tính chất trên miền vô hạn, cần lập luận cho cặp tùy ý hoặc một định lý phù hợp.

## 5. Ví dụ trên số thực

### 5.1. Hàm tuyến tính với hệ số dương

Cho:

\[
f(x)=2x+1.
\]

Nếu \(x<y\), thì \(y-x>0\), nên:

\[
f(y)-f(x)=2(y-x)>0.
\]

Vậy \(f\) tăng nghiêm ngặt trên \(\mathbb R\).

### 5.2. Hàm tuyến tính với hệ số âm

Cho \(g(x)=-3x+2\). Nếu \(x<y\), thì:

\[
g(y)-g(x)=-3(y-x)<0.
\]

Do đó \(g\) giảm nghiêm ngặt.

### 5.3. Miền quyết định tính đơn điệu của bình phương

Hàm \(h(x)=x^2\) không không giảm trên toàn \(\mathbb R\):

\[
-2<-1,
\qquad h(-2)=4>1=h(-1).
\]

Nó cũng không không tăng trên toàn \(\mathbb R\), vì:

\[
1<2,
\qquad h(1)=1<4=h(2).
\]

Nhưng trên \([0,\infty)\), nếu \(0\le x<y\), thì:

\[
h(y)-h(x)=(y-x)(y+x)>0.
\]

Vì vậy \(h\) tăng nghiêm ngặt trên miền không âm.

Trên \(( -\infty,0]\), với \(x<y\le0\), ta có \(y-x>0\), \(y+x<0\), nên \(h(y)-h(x)<0\). Hàm giảm nghiêm ngặt trên miền đó.

Không nên mô tả một công thức là đơn điệu mà bỏ qua miền đang xét.

## 6. Đơn điệu và tính đơn ánh

Trên một miền có thứ tự toàn phần, hàm tăng nghiêm ngặt hoặc giảm nghiêm ngặt đều đơn ánh.

**Chứng minh cho trường hợp tăng nghiêm ngặt:** nếu \(x\ne y\), tính toàn phần cho \(x<y\) hoặc \(y<x\). Trong cả hai trường hợp, các giá trị hàm khác nhau. Do đó \(f(x)=f(y)\) chỉ có thể xảy ra khi \(x=y\).

Không giảm chưa đủ cho đơn ánh: hàm hằng là phản ví dụ khi miền có nhiều phần tử.

### 6.1. Giới hạn của kết luận trên thứ tự bộ phận

Xét hàm số phần tử:

\[
size:\mathcal P(\{a,b\})\to\mathbb N,
\qquad size(S)=|S|.
\]

Nếu \(S\subsetneq T\), thì \(|S|<|T|\), nên hàm tăng nghiêm ngặt theo bao hàm thực sự trên miền hữu hạn này.

Nhưng:

\[
size(\{a\})=size(\{b\})=1,
\]

trong khi \(\{a\}\ne\{b\}\). Hai tập không so sánh được bằng bao hàm, nên điều kiện nghiêm ngặt không ràng buộc cặp ấy. Hàm không đơn ánh.

Vì vậy, khi suy đơn ánh từ đơn điệu nghiêm ngặt, giả thiết miền được sắp thứ tự toàn phần có vai trò thực sự.

## 7. Bảo toàn thứ tự không tự cho phép suy ngược

Từ:

\[
x\le y\Rightarrow f(x)\le f(y)
\]

không được tự suy ra:

\[
f(x)\le f(y)\Rightarrow x\le y.
\]

Ví dụ, hàm hằng trên \(\mathbb R\) có \(f(2)\le f(1)\), nhưng \(2\le1\) sai.

Một ánh xạ phản ánh đầy đủ thứ tự cần điều kiện mạnh hơn:

\[
x\le_P y\iff f(x)\le_Q f(y).
\]

Nó không chỉ bảo toàn so sánh đã có mà còn không tạo ra so sánh sai khi đọc ngược.

Với hàm tăng nghiêm ngặt giữa các miền thứ tự toàn phần, thứ tự trên ảnh phản ánh đúng thứ tự đầu vào. Hàm ngược từ ảnh về miền, khi xét theo cấu trúc này, cũng tăng nghiêm ngặt.

Trên thứ tự bộ phận, không nên suy các kết luận tương tự chỉ từ bảo toàn thứ tự hoặc một trực giác số học.

## 8. Hợp thành các hàm đơn điệu

Giả sử các miền nối đúng để \(g\circ f\) có nghĩa. Ta có bảng bảo đảm:

| \(f\) | \(g\) | \(g\circ f\) |
|---|---|---|
| Không giảm | Không giảm | Không giảm |
| Không giảm | Không tăng | Không tăng |
| Không tăng | Không giảm | Không tăng |
| Không tăng | Không tăng | Không giảm |

Ví dụ ở dòng cuối, từ \(x\le y\), tính không tăng của \(f\) cho:

\[
f(y)\le f(x).
\]

Áp dụng tính không tăng của \(g\) cho cặp theo thứ tự đó:

\[
g(f(x))\le g(f(y)).
\]

Vậy hợp thành không giảm.

Bảng nêu tính chất chắc chắn được bảo toàn; nó không khẳng định các trường hợp là loại trừ nhau. Một hợp thành hằng có thể vừa không giảm vừa không tăng.

Nếu muốn kết luận nghiêm ngặt, phải có các điều kiện nghiêm ngặt tương ứng, tránh một bước biến hai giá trị khác nhau thành bằng nhau.

## 9. Kết hợp các hàm có giá trị số

Cho \(f,g:D\to\mathbb R\) không giảm trên cùng miền có thứ tự.

### 9.1. Tổng

Nếu \(x\le y\), thì:

\[
f(x)\le f(y),
\qquad g(x)\le g(y).
\]

Cộng hai bất đẳng thức:

\[
f(x)+g(x)\le f(y)+g(y).
\]

Vậy tổng \(f+g\) không giảm.

### 9.2. Nhân với hằng số

- Nhân với hằng số không âm giữ tính không giảm.
- Nhân với hằng số âm đổi thành không tăng.

Điều này đến từ quy tắc giữ hoặc đảo chiều bất đẳng thức khi nhân.

### 9.3. Tích cần điều kiện dấu

Nếu thêm \(f(x),g(x)\ge0\) với mọi \(x\), thì tích \(fg\) không giảm:

\[
f(x)g(x)\le f(y)g(x)\le f(y)g(y).
\]

Không được bỏ điều kiện dấu. Hai hàm \(f(x)=x\), \(g(x)=x\) đều tăng trên \(\mathbb R\), nhưng tích \(x^2\) không không giảm trên toàn miền, như đã thấy.

## 10. Đơn điệu theo thứ tự bao hàm

Không phải mọi ví dụ đều là bất đẳng thức số. Trên \(\mathcal P(U)\), thứ tự là \(\subseteq\).

### 10.1. Hợp với một tập cố định

Cố định \(C\subseteq U\), đặt:

\[
F(S)=S\cup C.
\]

Nếu \(S\subseteq T\), thì mọi phần tử của \(S\cup C\) cũng thuộc \(T\cup C\). Do đó:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T).
\]

Hàm \(F\) bảo toàn thứ tự.

Tương tự, \(G(S)=S\cap C\) cũng bảo toàn thứ tự. Tuy nhiên, tăng tập đầu vào thực sự chưa chắc làm kết quả tăng thực sự; các phần tử thêm có thể đã nằm trong \(C\) khi hợp hoặc nằm ngoài \(C\) khi giao.

### 10.2. Phần bù đảo thứ tự

Đặt \(H(S)=U\setminus S\). Nếu \(S\subseteq T\), một phần tử không thuộc \(T\) chắc chắn không thuộc \(S\). Vì vậy:

\[
S\subseteq T
\Rightarrow
U\setminus T\subseteq U\setminus S.
\]

Phần bù là một hàm đảo thứ tự, không phải bảo toàn chiều bao hàm.

### 10.3. Ảnh và nghịch ảnh là các ánh xạ đơn điệu

Với \(h:A\to B\):

\[
S\subseteq T\Rightarrow h(S)\subseteq h(T),
\]

\[
V\subseteq W\Rightarrow h^{-1}(V)\subseteq h^{-1}(W).
\]

Ảnh và nghịch ảnh đi giữa các tập lũy thừa khác nhau, nhưng đều giữ chiều thứ tự bao hàm. Đây là ví dụ của cùng một khái niệm đơn điệu trên các miền không phải tập số.

## 11. Dãy và kiểm tra các cặp kề nhau

Một dãy \((a_n)\) là một hàm từ chỉ số số tự nhiên đến miền giá trị. Với giá trị số, dãy không giảm khi:

\[
\forall i\le j,\quad a_i\le a_j.
\]

Trên chỉ số nguyên, chỉ cần kiểm tra các cặp kề nhau:

\[
\forall n,\quad a_n\le a_{n+1}.
\]

Vì khi \(i<j\), có chuỗi hữu hạn:

\[
a_i\le a_{i+1}\le\cdots\le a_j,
\]

và tính bắc cầu cho \(a_i\le a_j\).

Với một dãy hữu hạn, có thể kiểm tra:

```text
function is_nondecreasing(values):
    for i from 0 to length(values) - 2:
        if values[i] > values[i + 1]:
            return false
    return true
```

Với dãy rỗng hoặc một phần tử, không có cặp kề nhau cần kiểm tra, nên tính chất đúng theo định nghĩa.

Cách kiểm tra “kề nhau” dựa vào cấu trúc chỉ số nguyên. Trên toàn số thực không có một số thực kế tiếp ngay sau mỗi số, nên không được chuyển nguyên cách diễn đạt ấy sang hàm thực trên một khoảng.

## 12. Vị từ đơn điệu và tìm kiếm ngưỡng

Xét một vị từ trên các chỉ số:

\[
P:\{0,\ldots,n-1\}\to\{False,True\},
\]

với thứ tự \(False<True\). Vị từ không giảm có dạng:

```text
False, False, ..., False, True, True, ..., True
```

Có thể tất cả đều Sai hoặc tất cả đều Đúng.

Điều kiện toán học:

\[
i\le j\land P(i)=True
\Longrightarrow P(j)=True.
\]

Muốn tìm chỉ số đầu tiên có giá trị Đúng, dùng:

```text
function first_true(P, n):
    left = 0
    right = n

    while left < right:
        mid = left + floor((right - left) / 2)

        if P(mid):
            right = mid
        else:
            left = mid + 1

    return left
```

Kết quả thuộc \(\{0,\ldots,n\}\). Nếu bằng \(n\), không có chỉ số hợp lệ nào làm \(P\) đúng.

### 12.1. Vì sao được loại một phần chỉ số?

Nếu \(P(mid)\) đúng, mọi chỉ số lớn hơn cũng đúng. Chỉ số Đúng đầu tiên không thể nằm sau `mid`, nên có thể giữ phía trái với cận `right = mid`.

Nếu \(P(mid)\) sai, mọi chỉ số nhỏ hơn hoặc bằng `mid` cũng phải sai. Nếu một chỉ số nhỏ hơn đúng, tính đơn điệu sẽ ép \(P(mid)\) đúng, mâu thuẫn. Vì vậy có thể đặt `left = mid + 1`.

### 12.2. Bất biến giải thích kết quả

Một bất biến phù hợp là:

\[
0\le left\le right\le n,
\]

mọi chỉ số nhỏ hơn `left` đều Sai, và mọi chỉ số từ `right` đến \(n-1\) đều Đúng.

Ban đầu hai vùng đã kết luận đều rỗng. Mỗi nhánh mở rộng một vùng bằng tính đơn điệu. Khi \(left=right=t\), mọi chỉ số trước \(t\) Sai và mọi chỉ số từ \(t\) trở đi Đúng.

Độ dài \(right-left\) là số nguyên không âm giảm nghiêm ngặt sau mỗi vòng, nên thuật toán kết thúc khi mỗi lần tính \(P(mid)\) kết thúc.

Nếu vị từ có thể chuyển từ Đúng trở lại Sai, các bước loại vùng không còn được bảo đảm. Tính đơn điệu là tiền điều kiện cốt lõi của cách tìm kiếm ngưỡng này.

## 13. Từ yêu cầu thực tế đến một thứ tự thích hợp

Để dùng tính đơn điệu trong mô hình, cần nêu rõ:

1. Đại lượng hoặc tập nào được coi là “tăng”.
2. Thứ tự ở đầu ra là gì.
3. Điều kiện nào bảo đảm tăng đầu vào không làm kết quả đi ngược chiều.

Ví dụ, với một bài toán cố định, vị từ “có phương án dùng không quá \(b\) đơn vị tài nguyên” không giảm theo ngân sách nguyên \(b\): một phương án hợp lệ dưới ngân sách nhỏ vẫn hợp lệ dưới ngân sách lớn.

Đây là phát biểu về sự tồn tại của phương án theo định nghĩa bài toán. Muốn dùng kết quả của một chương trình kiểm tra làm vị từ, còn phải bảo đảm chương trình ấy quyết định đúng điều kiện và kết thúc trên các đầu vào được tìm kiếm.

Chọn đúng thứ tự giúp phân biệt một tính chất được chứng minh từ mô hình với một mẫu số liệu chỉ tình cờ có vẻ tăng.

## 14. Những nhầm lẫn thường gặp

### 14.1. Không giảm bị đọc thành tăng nghiêm ngặt

Không giảm cho phép hai đầu vào khác nhau có cùng kết quả. Muốn loại phần bằng nhau, phải nêu điều kiện nghiêm ngặt.

### 14.2. Bỏ miền của phát biểu

\(x^2\) có chiều đơn điệu khác nhau ở miền không âm và miền không dương, và không có một chiều chung trên toàn \(\mathbb R\).

### 14.3. Suy ngược từ thứ tự đầu ra

Bảo toàn thứ tự chỉ cho một chiều kéo theo. Đọc ngược cần điều kiện bổ sung.

### 14.4. Suy đơn ánh trên mọi miền thứ tự bộ phận

Đơn điệu nghiêm ngặt chỉ ràng buộc cặp so sánh được. Hai đầu vào không so sánh được vẫn có thể có cùng đầu ra.

### 14.5. Nhân các hàm mà quên dấu

Tích của hai hàm không giảm không được bảo đảm không giảm trên miền có giá trị âm tùy ý. Điều kiện không âm ở ví dụ tích là thiết yếu.

### 14.6. Dùng tìm kiếm nhị phân cho một vị từ chưa chứng minh đơn điệu

Một vài giá trị theo thứ tự Sai rồi Đúng chưa đủ cho toàn miền. Cần bảo đảm mọi chỉ số bị loại đều có kết quả được suy ra hợp lệ từ tính đơn điệu.

## 15. Bài tập có lời giải

### Bài 1: Xác định chiều

Trên \(\mathbb R\), hàm \(f(x)=5x-7\) tăng hay giảm nghiêm ngặt?

**Lời giải:** tăng nghiêm ngặt. Với \(x<y\), có \(f(y)-f(x)=5(y-x)>0\).

### Bài 2: Hàm hằng

Hàm \(f:\mathbb R\to\mathbb R\), \(f(x)=0\), có không giảm không? Có đơn ánh không?

**Lời giải:** không giảm và cũng không tăng. Không đơn ánh vì nhiều đầu vào khác nhau cùng cho \(0\).

### Bài 3: Kiểm tra miền

Hàm \(f(x)=x^2\) trên \([0,\infty)\) có tăng nghiêm ngặt không? Cặp \((-2,-1)\) có bác bỏ điều đó không?

**Lời giải:** có tăng nghiêm ngặt trên miền đã nêu. Cặp \((-2,-1)\) không thuộc miền nên không là phản ví dụ cho phát biểu ấy; nó bác bỏ tính không giảm trên toàn \(\mathbb R\).

### Bài 4: Đảo thứ tự tập hợp

Nếu \(S\subseteq T\subseteq U\), quan hệ đúng giữa \(U\setminus S\) và \(U\setminus T\) là gì?

**Lời giải:** \(U\setminus T\subseteq U\setminus S\). Phần bù đảo chiều bao hàm.

### Bài 5: Hai hàm không tăng

Nếu \(f\) và \(g\) đều không tăng và các miền nối đúng, hợp thành \(g\circ f\) có tính chất nào được bảo đảm?

**Lời giải:** không giảm. Bước đầu đảo thứ tự, bước sau đảo thêm lần nữa.

### Bài 6: Thứ tự bộ phận và đơn ánh

Vì sao hàm \(S\mapsto|S|\) trên các tập con của \(\{a,b\}\) tăng nghiêm ngặt theo bao hàm thực sự nhưng không đơn ánh?

**Lời giải:** một bao hàm thực sự giữa các tập hữu hạn làm số phần tử tăng. Nhưng \(\{a\}\), \(\{b\}\) không so sánh được bằng bao hàm và đều có số phần tử bằng \(1\), nên hàm không đơn ánh.

### Bài 7: Tìm ngưỡng

Vị từ trên chỉ số \(0,\ldots,5\) có dãy giá trị `[False, False, True, True, True, True]`. `first_true` cần trả gì? Nếu mọi giá trị đều Sai thì trả gì?

**Lời giải:** trường hợp đầu trả \(2\). Nếu mọi giá trị Sai, trả \(n=6\), đóng vai trò dấu hiệu không có chỉ số Đúng.

### Bài 8: Cặp kề nhau

Cho dãy hữu hạn \(a_0,\ldots,a_{n-1}\) với mọi \(a_i\le a_{i+1}\) ở các chỉ số hợp lệ. Vì sao có \(a_i\le a_j\) với mọi \(i\le j\)?

**Lời giải:** trường hợp \(i=j\) do phản xạ. Khi \(i<j\), ghép hữu hạn các bất đẳng thức kề nhau và dùng bắc cầu.

## 16. Điều cần giữ khi dùng tính đơn điệu

Đơn điệu là mối liên hệ giữa thứ tự đầu vào và thứ tự đầu ra. Hãy nêu miền, chiều bảo toàn hay đảo thứ tự và mức nghiêm ngặt. Trên thứ tự bộ phận, chỉ những cặp so sánh được mới chịu ràng buộc từ định nghĩa.

Trong thuật toán, tính đơn điệu giúp suy ra thông tin về cả một vùng dữ liệu từ một lần kiểm tra. Để sử dụng bước suy ra ấy, cần chứng minh tính chất trên toàn miền liên quan và giữ các điều kiện về dấu, kiểu dữ liệu hoặc quan hệ bao hàm đã làm nó đúng.