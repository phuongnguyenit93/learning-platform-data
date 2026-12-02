# Nguyên lý quy nạp toán học và tập chỉ số áp dụng

Quy nạp toán học chứng minh một họ phát biểu bằng cách thiết lập một điểm bắt đầu và một quy tắc chuyển từ trường hợp đã đúng sang trường hợp kế tiếp. Một chứng minh hữu hạn nhờ đó có thể bao phủ vô hạn chỉ số.

Sức mạnh của phương pháp nằm ở cấu trúc của tập chỉ số. Từ 0 và các bước tăng 1, ta đến được mọi số nguyên không âm sau hữu hạn bước. Từ 0 và các bước tăng 2, ta chỉ đến được các số chẵn. Vì vậy, trước khi thực hiện phép biến đổi, phải xác định chính xác chỉ số nào cần được chứng minh và quy tắc chuyển có đi đến hết các chỉ số đó hay không.

Bài mở đầu chương **Quy nạp và bất biến** trình bày nguyên lý quy nạp, ý nghĩa của giả thiết quy nạp và cách kiểm tra miền áp dụng. Đây là nền tảng cho lập luận về công thức số học, cấu trúc rời rạc, thuật toán đệ quy và bất biến vòng lặp trong khoa học máy tính.

## 1. Họ phát biểu P(n) là gì?

Một công thức có tham số \(n\) tạo ra một họ phát biểu:

\[
P(0),P(1),P(2),\ldots
\]

Ví dụ, đặt:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

Khi \(n=3\), đây là phát biểu:

\[
1+2+3=\frac{3\cdot4}{2}.
\]

Khi \(n=0\), cần quy ước tổng rỗng bằng 0 để \(P(0)\) có nghĩa và đúng.

Trong bài này:

\[
\mathbb N=\{0,1,2,\ldots\}.
\]

Nếu một tài liệu khác dùng \(\mathbb N=\{1,2,\ldots\}\), phải điều chỉnh điểm bắt đầu tương ứng. Viết rõ miền giúp tránh phụ thuộc vào khác biệt ký hiệu này.

Mục tiêu quy nạp không phải chỉ kiểm tra một vài \(P(n)\), mà là chứng minh:

\[
\forall n\in D,\ P(n),
\]

với \(D\) là tập chỉ số đã xác định.

## 2. Nguyên lý quy nạp trên số nguyên không âm

Để chứng minh \(P(n)\) đúng với mọi \(n\in\mathbb N\), cần hoàn thành:

1. **Cơ sở:** chứng minh \(P(0)\).
2. **Bước quy nạp:** với \(k\in\mathbb N\) tùy ý, chứng minh \(P(k)\rightarrow P(k+1)\).

Khi cả hai nghĩa vụ đúng, kết luận:

\[
\forall n\in\mathbb N,\ P(n).
\]

Dạng ký hiệu đầy đủ là:

\[
\left[
P(0)\land
\forall k\in\mathbb N,\bigl(P(k)\rightarrow P(k+1)\bigr)
\right]
\rightarrow
\forall n\in\mathbb N,\ P(n).
\]

Đối với bước quy nạp, ta thường viết:

> Lấy \(k\ge0\) tùy ý. Giả sử \(P(k)\) đúng. Ta chứng minh \(P(k+1)\).

Giả sử \(P(k)\) trong bước này được gọi là **giả thiết quy nạp**.

## 3. Vì sao việc giả sử P(k) không tạo lập luận vòng tròn?

Trong bước quy nạp, ta không tuyên bố toàn bộ định lý đã đúng. Ta chứng minh một quan hệ có điều kiện:

\[
P(k)\rightarrow P(k+1).
\]

Giả thiết \(P(k)\) chỉ có hiệu lực cục bộ để thiết lập phép chuyển. Sau đó, trường hợp cơ sở cung cấp điểm bắt đầu thực sự:

\[
P(0)\Rightarrow P(1)\Rightarrow P(2)\Rightarrow\cdots
\]

Muốn kết luận \(P(100)\), ta có thể hình dung áp dụng phép chuyển 100 lần từ \(P(0)\). Mỗi chỉ số cụ thể đều cách 0 hữu hạn bước, dù toàn bộ tập chỉ số là vô hạn.

Hai phần có vai trò riêng:

- Cơ sở làm chuỗi khởi động được.
- Bước quy nạp bảo đảm chuỗi không bị đứt khi chuyển sang chỉ số kế tiếp.

Nếu không có cơ sở, các mệnh đề kéo theo có thể đúng trong khi mọi \(P(n)\) đều sai. Chẳng hạn, đặt \(P(n)\) là “\(n=n+1\)”. Mỗi \(P(n)\) sai, nên mỗi kéo theo \(P(n)\rightarrow P(n+1)\) đúng theo nghĩa của phép kéo theo, nhưng không có trường hợp cơ sở đúng.

Nếu có cơ sở nhưng thiếu bước chuyển, việc \(P(0)\) đúng chưa nói gì về \(P(1)\), \(P(2)\) hay các chỉ số khác.

## 4. Một cách hiểu bằng chỉ số sai nhỏ nhất

Tính chất thứ tự tốt của \(\mathbb N\) nói rằng mọi tập con không rỗng của \(\mathbb N\) đều có phần tử nhỏ nhất.

Giả sử cơ sở và bước quy nạp đúng, nhưng có chỉ số làm \(P(n)\) sai. Chọn chỉ số sai nhỏ nhất \(m\).

- \(m\ne0\), vì \(P(0)\) đúng.
- Do đó \(m\ge1\), nên \(m-1\in\mathbb N\).
- Vì \(m\) là chỉ số sai nhỏ nhất, \(P(m-1)\) đúng.
- Bước quy nạp suy ra \(P(m)\) đúng, mâu thuẫn.

Vậy không có chỉ số sai.

Lập luận này cho thấy vì sao không thể có một “lỗi đầu tiên” sau cơ sở. Nguyên lý quy nạp và tính thứ tự tốt có thể được xây dựng từ những hệ tiên đề thích hợp; phần giải thích ở đây sử dụng tính thứ tự tốt như một tính chất nền đã biết.

## 5. Ví dụ 1: Tổng n số nguyên dương đầu tiên

**Mệnh đề.** Với mọi \(n\in\mathbb N\):

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
\]

trong đó tổng với \(n=0\) được hiểu là tổng rỗng bằng 0.

### Cơ sở

Với \(n=0\):

\[
\sum_{i=1}^{0}i=0=\frac{0\cdot1}{2}.
\]

Vậy \(P(0)\) đúng.

### Bước quy nạp

Lấy \(k\in\mathbb N\) tùy ý và giả sử:

\[
\sum_{i=1}^{k}i=\frac{k(k+1)}2.
\]

Cần chứng minh:

\[
\sum_{i=1}^{k+1}i=\frac{(k+1)(k+2)}2.
\]

Tách số hạng cuối và dùng giả thiết quy nạp:

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\left(\sum_{i=1}^{k}i\right)+(k+1)\\
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

Vậy \(P(k)\rightarrow P(k+1)\) đúng với mọi \(k\ge0\). Theo nguyên lý quy nạp, công thức đúng với mọi \(n\in\mathbb N\). \(\square\)

Điểm dùng giả thiết quy nạp là dòng thay tổng đến \(k\) bằng \(k(k+1)/2\). Nếu bỏ dòng ấy và chỉ viết lại mục tiêu, chưa có phép chuyển được chứng minh.

## 6. Điểm bắt đầu có thể là n₀

Nhiều mệnh đề chỉ đúng từ một ngưỡng nào đó. Với một số nguyên cố định \(n_0\), xét:

\[
D=\{n\in\mathbb Z:n\ge n_0\}.
\]

Nguyên lý quy nạp tương ứng là:

\[
P(n_0),
\qquad
\forall k\ge n_0,\ P(k)\rightarrow P(k+1)
\quad\Longrightarrow\quad
\forall n\ge n_0,\ P(n).
\]

Điều quan trọng là cơ sở và phạm vi bước chuyển phải khớp với cùng một điểm bắt đầu.

Nếu chứng minh cơ sở tại 1 và bước chuyển cho mọi \(k\ge1\), kết luận là mọi \(n\ge1\). Không tự có kết quả tại \(n=0\).

Nếu cơ sở tại 5 và bước chuyển cho mọi \(k\ge5\), kết luận chỉ bao phủ \(5,6,7,\ldots\). Nếu muốn thêm các chỉ số 0 đến 4, phải kiểm tra chúng hoặc có lập luận khác.

### Vì sao n₀ có thể âm?

Tập \(\{-3,-2,-1,0,1,\ldots\}\) vẫn có điểm bắt đầu \(-3\), và mọi phần tử cách điểm đó hữu hạn bước tăng 1. Có thể đặt \(m=n+3\in\mathbb N\) để đưa về quy nạp thông thường.

Tính chất cần thiết ở đây là cấu trúc một dãy rời rạc có điểm đầu, không phải việc ký hiệu của phần tử bắt đầu nhất thiết dương.

## 7. Ví dụ 2: Một bất đẳng thức và điều kiện của bước chuyển

**Mệnh đề.** Với mọi \(n\in\mathbb N\):

\[
2^n\ge n+1.
\]

**Cơ sở:** tại \(n=0\), \(2^0=1\ge1\).

**Bước quy nạp:** giả sử \(2^k\ge k+1\) với \(k\ge0\). Vì nhân với 2 giữ chiều bất đẳng thức:

\[
2^{k+1}=2\cdot2^k\ge2(k+1).
\]

Mặt khác:

\[
2(k+1)-(k+2)=k\ge0,
\]

nên \(2(k+1)\ge k+2\). Do đó:

\[
2^{k+1}\ge k+2,
\]

chính là \(P(k+1)\). Vậy bất đẳng thức đúng với mọi \(n\ge0\). \(\square\)

Điều kiện \(k\ge0\) được dùng ở bước so sánh cuối. Khi làm bất đẳng thức khác, có thể xuất hiện một ngưỡng lớn hơn; lúc đó cần chọn cơ sở phù hợp hoặc xử lý riêng các chỉ số trước ngưỡng.

## 8. Bước nhảy quyết định những chỉ số được bao phủ

### 8.1. Tăng 2 từ một cơ sở chỉ bao phủ một lớp chẵn lẻ

Nếu chỉ có:

\[
P(0),\qquad
\forall k\ge0,\ P(k)\rightarrow P(k+2),
\]

thì chuỗi đi được là:

\[
0\rightarrow2\rightarrow4\rightarrow6\rightarrow\cdots
\]

Ta được \(P(n)\) cho mọi số nguyên không âm chẵn. Chưa có đường đi đến 1, 3, 5 và các chỉ số lẻ khác.

Một ví dụ làm rõ sai sót: đặt \(P(n)\) là “\(n\) chẵn”. \(P(0)\) đúng và \(P(k)\rightarrow P(k+2)\) đúng với mọi \(k\ge0\), nhưng không thể kết luận mọi số nguyên không âm đều chẵn.

### 8.2. Muốn bao phủ cả hai lớp cần hai điểm bắt đầu

Nếu có thêm \(P(1)\), hai chuỗi là:

\[
0\rightarrow2\rightarrow4\rightarrow\cdots,
\]

\[
1\rightarrow3\rightarrow5\rightarrow\cdots.
\]

Kết hợp chúng bao phủ toàn bộ \(\mathbb N\).

Có thể trình bày bằng hai phép quy nạp thông thường trên các họ \(Q(m)=P(2m)\) và \(R(m)=P(2m+1)\).

### 8.3. Bước nhảy m

Với bước \(k\rightarrow k+m\), \(m\ge1\) cố định, một cơ sở chỉ đi đến một lớp số dư modulo \(m\). Để bao phủ mọi \(n\ge0\) theo đúng quy tắc này, có thể dùng các cơ sở:

\[
P(0),P(1),\ldots,P(m-1),
\]

rồi chứng minh phép chuyển cho mọi \(k\ge0\).

Mỗi chỉ số \(n\) có dạng \(n=qm+r\), với \(0\le r<m\), nên được đi đến từ cơ sở \(r\) sau \(q\) bước.

Điểm cốt lõi là kiểm tra sự bao phủ bằng các bước đã chứng minh, thay vì chỉ đếm số cơ sở một cách máy móc.

## 9. Quy nạp trên một tập chỉ số hữu hạn

Muốn chứng minh \(P(n)\) cho:

\[
n\in\{0,1,\ldots,N\},
\]

với \(N\in\mathbb N\), chỉ cần:

\[
P(0),
\qquad
\forall k\in\mathbb Z,\ 0\le k<N\rightarrow
\bigl(P(k)\rightarrow P(k+1)\bigr).
\]

Không cần bước chuyển từ \(N\) sang \(N+1\), vì \(N+1\) nằm ngoài miền cần chứng minh.

Điều này hữu ích khi một biểu thức như \(a[k+1]\) chỉ hợp lệ đến một giới hạn. Đòi hỏi bước quy nạp ngoài miền có thể dẫn đến truy cập hoặc công thức không có nghĩa.

### Quy nạp đi xuống trong một đoạn hữu hạn

Cũng có thể bắt đầu từ \(P(N)\) và chứng minh:

\[
P(k)\rightarrow P(k-1)
\qquad\text{với }1\le k\le N.
\]

Khi đó bao phủ \(N,N-1,\ldots,0\).

Ở đây có điểm bắt đầu hữu hạn rõ ràng. Cụm từ “bắt đầu từ vô hạn rồi đi xuống” không mô tả một trường hợp cơ sở hợp lệ trên \(\mathbb N\).

## 10. Vì sao không áp dụng nguyên xi cho mọi tập số?

### 10.1. Toàn bộ số nguyên

Từ \(P(0)\) và bước \(P(k)\rightarrow P(k+1)\), dù bước đó đúng với mọi \(k\in\mathbb Z\), chỉ có thể lan truyền từ 0 về phía không âm. Ta chưa có căn cứ để suy ra \(P(-1)\).

Để bao phủ toàn bộ \(\mathbb Z\), một cách là chứng minh:

- Cơ sở \(P(0)\).
- Từ \(P(k)\) suy ra \(P(k+1)\) với \(k\ge0\).
- Từ \(P(k)\) suy ra \(P(k-1)\) với \(k\le0\).

Hai hướng bao phủ phần không âm và phần không dương. Cũng có thể đổi chỉ số để làm hai phép quy nạp trên \(\mathbb N\).

### 10.2. Số thực không âm

Từ \(P(0)\) và \(P(x)\rightarrow P(x+1)\) với mọi số thực \(x\ge0\), ta chỉ có chuỗi khởi động từ 0:

\[
0,1,2,3,\ldots
\]

Không có bước nào từ chuỗi này đi đến \(1/2\) hoặc \(\sqrt2\). Vì vậy không thể kết luận \(P(x)\) đúng với mọi số thực không âm bằng khuôn đó.

Chẳng hạn, đặt \(P(x)\) là “\(x\) là số nguyên”. \(P(0)\) đúng và \(P(x)\rightarrow P(x+1)\) đúng, nhưng \(P(1/2)\) sai.

Các dạng lập luận trên miền liên tục cần những cấu trúc hoặc định lý thích hợp. Không nên chuyển nguyên lý quy nạp số nguyên sang số thực chỉ vì vẫn viết được ký hiệu \(x+1\).

### 10.3. Các tập có cấu trúc khác

Cây, biểu thức, chuỗi và cặp số có thể có những nguyên lý quy nạp phù hợp với cách chúng được tạo ra hoặc được sắp thứ tự. Trước khi dùng, phải xác định trường hợp cơ sở và những phép tạo hoặc quan hệ thứ tự bao phủ toàn bộ đối tượng.

Nguyên lý quy nạp thông thường trên \(\mathbb N\) là một trường hợp nền tảng, không phải công thức có thể áp dụng cho mọi miền mà không kiểm tra cấu trúc.

## 11. Quy nạp thường và quy nạp mạnh

Trong quy nạp thường, bước chuyển dùng giả thiết \(P(k)\).

Trong một dạng quy nạp mạnh bắt đầu từ \(n_0\), khi chứng minh \(P(k+1)\), có thể giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Hình thức này thuận tiện khi trường hợp mới phụ thuộc vào nhiều chỉ số nhỏ hơn, thay vì chỉ chỉ số ngay trước đó. Trong phạm vi số nguyên bắt đầu từ \(n_0\), hai nguyên lý có sức mạnh tương đương, nhưng cách tổ chức giả thiết khác nhau.

Dùng quy nạp mạnh vẫn cần kiểm tra cơ sở, miền và tất cả trường hợp nhỏ mà bước chuyển chưa xử lý. Việc cho phép dùng nhiều giả thiết hơn không tự tạo một điểm bắt đầu hoặc vá một khoảng chỉ số bị bỏ sót.

## 12. Liên hệ với bất biến vòng lặp

Xét thuật toán tính tổng từ 1 đến \(n\), với \(n\in\mathbb N\), trên mô hình số nguyên toán học:

```text
i = 0
sum = 0
while i < n:
    i = i + 1
    sum = sum + i
return sum
```

Một bất biến tại đầu mỗi lần kiểm tra vòng lặp là:

\[
0\le i\le n
\quad\land\quad
sum=\frac{i(i+1)}2.
\]

Cấu trúc chứng minh phản ánh quy nạp:

- **Trạng thái ban đầu:** \(i=0,sum=0\), tương ứng cơ sở.
- **Một lần lặp:** từ tính chất đúng với giá trị \(i\), chứng minh đúng với giá trị \(i+1\), tương ứng bước chuyển.
- **Phạm vi:** bước chuyển chỉ cần khi \(i<n\), tương ứng tập chỉ số hữu hạn từ 0 đến \(n\).

Khi thoát, \(i\ge n\); kết hợp bất biến \(i\le n\), suy ra \(i=n\). Do đó:

\[
sum=\frac{n(n+1)}2.
\]

Để bảo đảm thuật toán kết thúc, xét \(n-i\): đại lượng này là số nguyên không âm và giảm 1 sau mỗi lần lặp. Việc giữ bất biến và việc kết thúc là hai nghĩa vụ cần được kiểm tra riêng.

Ví dụ dùng số nguyên toán học để tập trung vào lập luận. Khi chuyển sang kiểu số nguyên cố định của ngôn ngữ lập trình, phải nêu điều kiện tránh tràn hoặc chọn biểu diễn phù hợp; một chứng minh trên số nguyên không tự bỏ qua được hành vi số học máy.

## 13. Những lỗi thường gặp

### 13.1. Chọn một k cụ thể trong bước quy nạp

Chứng minh \(P(5)\rightarrow P(6)\) chỉ xử lý một mắt xích. Bước quy nạp phải đúng với \(k\) tùy ý trong phạm vi đã nêu.

### 13.2. Giả sử luôn P(k+1)

Để chứng minh \(P(k)\rightarrow P(k+1)\), ta được giả sử \(P(k)\), không được dùng \(P(k+1)\) như một dữ kiện đã có. Nếu biến đổi từ mục tiêu để tìm hướng giải, bản chứng minh cuối cần nêu các bước hợp lệ hoặc những tương đương đã được kiểm tra.

### 13.3. Cơ sở không nối được với bước chuyển

Nếu cơ sở là \(P(0)\) nhưng bước chuyển chỉ được chứng minh cho \(k\ge3\), ta chưa có \(P(1),P(2),P(3)\) để nối chuỗi. Cần thêm cơ sở hoặc mở rộng phạm vi bước chuyển.

### 13.4. Nhầm vài ví dụ với bước quy nạp

Kiểm tra 10 trường hợp đầu không chứng minh quan hệ từ một \(k\) tùy ý sang \(k+1\). Các ví dụ có ích để dự đoán công thức và tìm lỗi, nhưng chưa thay thế nguyên lý quy nạp.

### 13.5. Bước tăng 2 nhưng kết luận mọi chỉ số

Một cơ sở và bước tăng 2 chỉ đi đến một lớp chẵn lẻ. Cần thêm cơ sở cho lớp còn lại hoặc thu hẹp kết luận về đúng tập đã được bao phủ.

### 13.6. Không kiểm tra công thức có nghĩa tại cơ sở

Nếu \(P(n)\) chứa \(1/n\), chỉ số \(n=0\) có thể không thuộc miền xác định. Không được chọn cơ sở 0 theo thói quen; cần chọn miền và điểm bắt đầu phù hợp với phát biểu thực tế.

### 13.7. Quên tham số khác

Với phát biểu phụ thuộc \(n\) và một tham số \(x\), cần nói rõ \(x\) được cố định tùy ý hay có thể thay đổi theo \(n\). Giả thiết quy nạp phải giữ đúng phạm vi lượng từ, tránh dùng kết quả chỉ biết cho một giá trị \(x\) như thể đúng với mọi \(x\).

## 14. Bài tập có lời giải

### Bài 1: Kết luận chính xác từ một cơ sở

Có \(P(3)\) và \(P(k)\rightarrow P(k+1)\) với mọi \(k\ge3\). Kết luận được những chỉ số nào?

**Lời giải:** Mọi số nguyên \(n\ge3\). Chưa có kết quả cho 0, 1, 2 từ hai dữ kiện này.

### Bài 2: Bước nhảy 3

Có \(P(1)\) và \(P(k)\rightarrow P(k+3)\) với mọi \(k\ge1\). Kết luận được những chỉ số nào?

**Lời giải:** Các chỉ số \(1,4,7,10,\ldots\), tức \(n=1+3q\) với \(q\in\mathbb N\). Để bao phủ mọi \(n\ge1\) bằng cùng bước nhảy, có thể thêm \(P(2)\) và \(P(3)\).

### Bài 3: Thiếu mắt xích

Một lời giải có cơ sở \(P(0)\), rồi chứng minh bước chuyển chỉ với \(k\ge1\). Có đủ kết luận mọi \(n\ge0\) chưa?

**Lời giải:** Chưa, vì thiếu cách đi từ \(P(0)\) đến \(P(1)\). Có thể chứng minh thêm \(P(1)\) hoặc chứng minh bước chuyển cả tại \(k=0\).

### Bài 4: Một công thức chia hết

Chứng minh \(3\mid(4^n-1)\) với mọi \(n\in\mathbb N\).

**Lời giải:** Tại \(n=0\), \(4^0-1=0\), chia hết cho 3. Giả sử \(4^k-1=3t\) với \(t\in\mathbb Z\). Khi đó:

\[
4^{k+1}-1=4(4^k-1)+3=3(4t+1).
\]

Vì \(4t+1\in\mathbb Z\), trường hợp \(k+1\) cũng đúng. Theo quy nạp, kết luận đúng với mọi \(n\ge0\).

### Bài 5: Toàn bộ số nguyên

Vì sao \(P(0)\) và \(P(k)\rightarrow P(k+1)\) với mọi \(k\in\mathbb Z\) chưa đủ kết luận mọi \(P(k)\) trên \(\mathbb Z\)?

**Lời giải:** Đặt \(P(k)\) là “\(k\ge0\)”. Cơ sở đúng. Nếu \(k\ge0\), thì \(k+1\ge0\), nên mọi phép kéo theo đều đúng; nhưng \(P(-1)\) sai. Cần thêm một hướng truyền sang các số âm hoặc một cách lập luận khác.

### Bài 6: Miền hữu hạn

Muốn chứng minh \(P(n)\) cho \(0\le n\le10\), có cần bước \(P(10)\rightarrow P(11)\) không?

**Lời giải:** Không. Chỉ cần cơ sở tại 0 và các bước chuyển với \(0\le k<10\). Chỉ số 11 nằm ngoài kết luận cần thiết.

## 15. Kiểm tra tập chỉ số trước khi kết thúc

Một chứng minh quy nạp hoàn chỉnh cần trả lời được:

- \(P(n)\) được định nghĩa trên tập nào?
- Cơ sở nằm ở đâu và đã được chứng minh trực tiếp chưa?
- Bước chuyển đi từ chỉ số nào đến chỉ số nào?
- Bước chuyển đúng trên toàn phạm vi cần dùng hay chỉ từ một ngưỡng?
- Mỗi chỉ số trong kết luận có thể đi đến sau hữu hạn bước từ các cơ sở không?
- Trong bước chuyển, giả thiết quy nạp được dùng đúng phạm vi và không giả sử trước kết luận mới chứ?

Khi miền, cơ sở và phép chuyển khớp nhau, quy nạp biến một quy tắc cục bộ thành một kết luận cho toàn bộ tập chỉ số được bao phủ. Cách kiểm tra này cũng là nền tảng để hiểu vì sao một bất biến được giữ qua mọi lần lặp và vì sao một chứng minh đệ quy cần những trường hợp đầu vào nhỏ nhất được xử lý đầy đủ.