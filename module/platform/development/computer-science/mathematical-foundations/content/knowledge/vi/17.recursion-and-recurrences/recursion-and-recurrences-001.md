# Định nghĩa đệ quy và điều kiện làm cho định nghĩa hợp lệ

Đệ quy là cách định nghĩa một đối tượng hoặc một hàm thông qua những trường hợp đơn giản hơn của chính đối tượng hoặc hàm đó. Ta thường gặp cách định nghĩa này khi mô tả dãy số, tập hợp, chuỗi, cây, biểu thức và thuật toán. Ví dụ, giai thừa được định nghĩa từ trường hợp \(0!\), rồi dùng giá trị ở bước trước để xác định giá trị tiếp theo.

Một định nghĩa đệ quy chỉ có ý nghĩa khi các quy tắc của nó xác định được đối tượng cần tìm. Cần có trường hợp cơ sở, quy tắc đệ quy phù hợp với miền xác định, và một nguyên tắc bảo đảm quá trình xây dựng không phụ thuộc vào chính nó theo vòng lặp vô hạn. Với nhiều dạng đệ quy, ta còn cần chứng minh đối tượng tồn tại và là duy nhất.

Trong khoa học máy tính, những điều kiện này giúp phân biệt một định nghĩa toán học hợp lệ với một thuật toán đệ quy có thể chạy đến kết thúc. Bài học tập trung vào cấu trúc của định nghĩa, tính xác định, tính tồn tại, tính duy nhất và cách chứng minh các tính chất đó.

## 1. Đệ quy là gì?

### 1.1. Ý tưởng cơ bản

Một định nghĩa đệ quy thường có hai thành phần:

1. **Trường hợp cơ sở (base case):** mô tả một hoặc nhiều đối tượng đơn giản nhất mà ta biết trực tiếp.
2. **Quy tắc đệ quy (recursive rule):** mô tả cách tạo đối tượng mới từ những đối tượng đã được xác định trước đó.

Ví dụ, giai thừa trên các số tự nhiên không âm được định nghĩa:

\[
0!=1,
\qquad
n!=n\cdot(n-1)!\quad(n\geq1).
\]

Trường hợp cơ sở cho biết \(0!\). Quy tắc đệ quy dùng giá trị giai thừa của số nhỏ hơn để xác định giá trị tiếp theo.

Từ định nghĩa:

\[
\begin{aligned}
1!&=1\cdot0!=1,\\
2!&=2\cdot1!=2,\\
3!&=3\cdot2!=6,\\
4!&=4\cdot3!=24.
\end{aligned}
\]

Mỗi bước đều dựa trên một trường hợp đã có.

### 1.2. Đệ quy trong định nghĩa và đệ quy trong chương trình

Hai cách dùng có liên hệ nhưng không hoàn toàn giống nhau:

- **Định nghĩa đệ quy:** mô tả một đối tượng toán học bằng các trường hợp cơ sở và quy tắc tạo đối tượng.
- **Hàm đệ quy trong chương trình:** một hàm gọi lại chính nó, trực tiếp hoặc gián tiếp, để giải bài toán nhỏ hơn.

Ví dụ, công thức giai thừa là định nghĩa toán học. Hàm Python gọi lại chính hàm tính giai thừa với đối số nhỏ hơn là một cách cài đặt định nghĩa đó.

Một định nghĩa toán học có thể hợp lệ nhưng một chương trình cài đặt nó vẫn có thể bị lỗi do tràn ngăn xếp, sai điều kiện dừng hoặc xử lý đầu vào ngoài miền. Ngược lại, việc chương trình dừng trên một vài đầu vào chưa chứng minh định nghĩa toán học được đặc tả đầy đủ.

## 2. Định nghĩa đệ quy trên số tự nhiên

### 2.1. Dạng đệ quy một bước

Một dạng cơ bản để định nghĩa hàm \(f:\mathbb{N}_0\rightarrow A\) là:

\[
f(0)=a_0,
\]

\[
f(n+1)=G(n,f(n))\quad(n\geq0),
\]

trong đó \(a_0\in A\) và \(G:\mathbb{N}_0\times A\rightarrow A\) là quy tắc đã xác định.

Trường hợp đầu tiên xác định \(f(0)\). Mỗi giá trị tiếp theo chỉ phụ thuộc vào chỉ số nhỏ hơn và giá trị đã xác định.

Ví dụ:

\[
f(0)=3,\qquad f(n+1)=f(n)+2.
\]

Ta lần lượt có \(f(1)=5\), \(f(2)=7\), \(f(3)=9\). Công thức đóng tương ứng là:

\[
f(n)=3+2n.
\]

### 2.2. Định lý đệ quy trên \(\mathbb{N}_0\)

Cho một tập \(A\), một phần tử \(a_0\in A\), và một hàm:

\[
G:\mathbb{N}_0\times A\rightarrow A.
\]

Khi đó tồn tại duy nhất hàm \(f:\mathbb{N}_0\rightarrow A\) thỏa mãn:

\[
f(0)=a_0,\qquad
f(n+1)=G(n,f(n)).
\]

Kết quả này là nguyên tắc nền tảng để định nghĩa hàm bằng đệ quy trên số tự nhiên. Nó bảo đảm rằng khi có một giá trị đầu và một quy tắc xác định giá trị kế tiếp từ dữ liệu đã có, ta nhận được đúng một hàm trên toàn bộ \(\mathbb{N}_0\).

### 2.3. Ví dụ: dãy số cộng

Xét dãy:

\[
a_0=4,\qquad a_{n+1}=a_n+3.
\]

Các số hạng đầu:

\[
4,\ 7,\ 10,\ 13,\ 16,\ldots
\]

Ta có thể dự đoán công thức:

\[
a_n=4+3n.
\]

Để chứng minh công thức, dùng quy nạp:

- Cơ sở: \(a_0=4=4+3\cdot0\).
- Bước quy nạp: giả sử \(a_n=4+3n\). Khi đó

\[
a_{n+1}=a_n+3=4+3n+3=4+3(n+1).
\]

Vậy công thức đúng với mọi \(n\geq0\).

## 3. Trường hợp cơ sở phải bao phủ miền xác định

### 3.1. Cơ sở không có nghĩa là luôn chỉ có một trường hợp

Một định nghĩa có thể cần nhiều trường hợp cơ sở. Ví dụ dãy Fibonacci:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2).
\]

Ta cần hai giá trị ban đầu vì quy tắc dùng hai số hạng trước đó. Chỉ cho \(F_0\) là chưa đủ để xác định \(F_1,F_2,\ldots\) duy nhất.

Các số hạng đầu là:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

### 3.2. Số điều kiện đầu phụ thuộc vào bậc truy hồi

Nếu:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}
\quad(n\geq k),
\]

thì thông thường cần \(k\) giá trị đầu:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

Khi các hệ số và điều kiện đầu đã xác định, mỗi số hạng tiếp theo được tính từ các số hạng trước.

Ví dụ:

\[
a_0=1,\quad a_1=2,\quad
a_n=3a_{n-1}-2a_{n-2}\quad(n\geq2).
\]

Hai điều kiện đầu xác định hai số hạng đầu; công thức sau đó lần lượt xác định \(a_2,a_3,\ldots\).

### 3.3. Cơ sở phải phù hợp với miền

Nếu hàm được định nghĩa trên \(\mathbb{N}_0\), trường hợp cơ sở thường bắt đầu tại 0. Nếu định nghĩa trên các số nguyên dương, cơ sở có thể là 1. Nếu miền là cây hoặc chuỗi, cơ sở thường là cây rỗng, nút lá hoặc chuỗi rỗng.

Không được bỏ sót phần tử nhỏ nhất của miền hoặc một nhánh của quy tắc. Ví dụ, nếu định nghĩa \(f(n)\) chỉ cho \(n\geq1\) nhưng không nêu \(f(1)\), thì chưa có giá trị để bắt đầu áp dụng quy tắc.

## 4. Quy tắc đệ quy phải xác định rõ ràng

### 4.1. Quy tắc phải cho đúng một kết quả

Với mỗi đầu vào thuộc trường hợp áp dụng, quy tắc phải xác định được một giá trị. Nếu một đầu vào có thể nhận nhiều kết quả khác nhau mà không có điều kiện phân biệt, định nghĩa có thể không xác định duy nhất hàm.

Ví dụ, quy tắc:

\[
f(0)=1,\qquad f(n+1)=2f(n)+1
\]

xác định một giá trị duy nhất cho từng \(n\in\mathbb{N}_0\).

Ngược lại, câu “\(f(n)\) là một số lớn hơn \(f(n-1)\)” không xác định duy nhất giá trị tiếp theo: có vô số số có thể thỏa điều kiện đó.

### 4.2. Quy tắc phải giữ kết quả trong tập đích

Nếu định nghĩa \(f:\mathbb{N}_0\rightarrow\mathbb{N}_0\), mọi bước phải tạo ra số tự nhiên không âm.

Ví dụ:

\[
f(0)=0,\qquad f(n+1)=f(n)-1
\]

không tạo ra hàm từ \(\mathbb{N}_0\) vào \(\mathbb{N}_0\), vì ngay bước đầu \(f(1)=-1\).

Nếu muốn dùng phép trừ, phải thay đổi miền, thay đổi quy tắc hoặc xác định rõ miền đầu vào để mọi giá trị nằm trong tập đích.

### 4.3. Điều kiện áp dụng phải rõ

Với dãy Fibonacci, công thức \(F_n=F_{n-1}+F_{n-2}\) chỉ được áp dụng khi \(n\geq2\). Nếu áp dụng cho \(n=1\), ta cần \(F_{-1}\), một giá trị chưa thuộc miền đã xác định.

Một định nghĩa hợp lệ phải nêu:

- Trường hợp cơ sở nào được dùng.
- Quy tắc đệ quy áp dụng cho chỉ số hoặc đối tượng nào.
- Mọi ký hiệu ở vế phải đã được định nghĩa tại thời điểm cần sử dụng.

## 5. Phụ thuộc vào trường hợp nhỏ hơn và tính kết thúc

### 5.1. Chỉ số phải tiến về trường hợp cơ sở

Với định nghĩa trên số tự nhiên, một điều kiện thường dùng là mỗi bước đệ quy phụ thuộc vào giá trị có chỉ số nhỏ hơn:

\[
f(n)\text{ phụ thuộc vào }f(m)\text{ với }m<n.
\]

Nếu chỉ số giảm qua các số tự nhiên, quá trình không thể giảm mãi mà không chạm một giá trị nhỏ nhất. Vì \(\mathbb{N}_0\) không có chuỗi giảm vô hạn, việc phụ thuộc theo cách này cho phép xây dựng giá trị từ dưới lên.

Ví dụ, công thức giai thừa dùng \(n-1\), và khi lặp đủ số lần sẽ đến \(0!\).

### 5.2. Thước đo giảm nghiêm ngặt

Tổng quát hơn, ta có thể gán cho mỗi đối tượng một **thước đo**:

\[
\mu(x)\in\mathbb{N}_0.
\]

Mỗi lần áp dụng quy tắc đệ quy, thước đo của đối tượng con phải nhỏ hơn:

\[
\mu(x_i)<\mu(x).
\]

Vì không tồn tại chuỗi giảm vô hạn trong các số tự nhiên, quá trình đệ quy phải tiến đến trường hợp cơ sở nếu mỗi nhánh đều tuân theo quy tắc giảm này.

Ví dụ:

- Với số nguyên không âm \(n\), dùng \(\mu(n)=n\).
- Với danh sách hữu hạn, dùng độ dài danh sách.
- Với cây hữu hạn, dùng số nút hoặc chiều cao.
- Với biểu thức cú pháp hữu hạn, dùng số nút trong cây cú pháp.

### 5.3. Quan hệ thứ tự tốt

Trong lý thuyết, điều kiện tổng quát là quan hệ phụ thuộc phải **well-founded** (có tính nền tảng tốt). Với một quan hệ giảm nghiêm ngặt, tính well-founded có nghĩa không tồn tại chuỗi vô hạn:

\[
x_0\succ x_1\succ x_2\succ\cdots.
\]

Trên số tự nhiên với quan hệ lớn hơn thông thường, tính chất này được bảo đảm. Trên các cấu trúc khác, ta phải chọn và chứng minh một thước đo hoặc quan hệ phù hợp.

Không phải mọi cách viết có vẻ “nhỏ hơn” đều bảo đảm kết thúc. Ví dụ, nếu một hàm trên số nguyên không âm gọi lại chính nó với \(n+1\), đối số tăng lên và không tiến về trường hợp cơ sở ở 0.

## 6. Tồn tại và duy nhất của đối tượng được định nghĩa

Một định nghĩa đệ quy tốt cần trả lời hai câu hỏi:

- **Tồn tại:** có đối tượng hoặc hàm nào thỏa mãn các quy tắc không?
- **Duy nhất:** có đúng một đối tượng hoặc hàm thỏa mãn các quy tắc không?

Hai câu hỏi này có liên quan nhưng là hai nghĩa vụ chứng minh riêng.

### 6.1. Chứng minh tồn tại bằng cách xây dựng

Với hàm trên số tự nhiên:

\[
f(0)=a_0,\qquad f(n+1)=G(n,f(n)),
\]

ta xây dựng lần lượt:

\[
f(0), f(1), f(2),\ldots
\]

Ở mỗi bước, giá trị trước đã có và \(G\) trả về một phần tử của tập đích. Do đó ta có thể tiếp tục xây dựng cho mọi chỉ số hữu hạn.

Định lý đệ quy trên \(\mathbb{N}_0\) chính thức hóa lập luận này và bảo đảm có một hàm trên toàn miền.

### 6.2. Chứng minh duy nhất bằng quy nạp

Giả sử \(f\) và \(g\) đều thỏa cùng một định nghĩa:

\[
f(0)=g(0)=a_0,
\]

\[
f(n+1)=G(n,f(n)),\qquad
g(n+1)=G(n,g(n)).
\]

Ta chứng minh \(f(n)=g(n)\) với mọi \(n\):

**Cơ sở:** tại \(n=0\), \(f(0)=a_0=g(0)\).

**Bước quy nạp:** giả sử \(f(n)=g(n)\). Khi đó:

\[
\begin{aligned}
f(n+1)
&=G(n,f(n))\\
&=G(n,g(n))\\
&=g(n+1).
\end{aligned}
\]

Theo nguyên lý quy nạp, \(f(n)=g(n)\) với mọi \(n\in\mathbb{N}_0\). Vậy hàm thỏa định nghĩa là duy nhất.

### 6.3. Vai trò của quy nạp

Quy nạp thường được dùng để:

- Chứng minh một định nghĩa đệ quy xác định giá trị cho mọi đầu vào.
- Chứng minh hai hàm được định nghĩa theo hai cách là bằng nhau.
- Chứng minh công thức đóng của một dãy truy hồi.
- Chứng minh tính chất đúng với mọi đối tượng được tạo bằng các quy tắc đệ quy.

Đệ quy dùng các trường hợp đã có để xây dựng đối tượng; quy nạp dùng cấu trúc đó để chứng minh tính chất của mọi đối tượng. Hai phương pháp thường bổ trợ trực tiếp cho nhau.

## 7. Định nghĩa đệ quy của tập hợp

### 7.1. Tập được sinh bởi các quy tắc

Một tập hợp có thể được định nghĩa bằng:

1. Một hoặc nhiều phần tử cơ sở.
2. Một hoặc nhiều quy tắc tạo phần tử mới từ phần tử đã có.
3. Điều kiện tập được định nghĩa là **tập nhỏ nhất** chứa các phần tử cơ sở và đóng dưới các quy tắc.

Điều kiện “nhỏ nhất” rất quan trọng. Chỉ nói tập chứa phần tử cơ sở và đóng dưới quy tắc có thể cho phép nhiều tập khác nhau.

### 7.2. Ví dụ: tập số tự nhiên chẵn

Định nghĩa \(E\) là tập nhỏ nhất thỏa:

- \(0\in E\).
- Nếu \(n\in E\), thì \(n+2\in E\).

Ta sinh được:

\[
0,\ 2,\ 4,\ 6,\ 8,\ldots
\]

Do đó:

\[
E=\{2k\mid k\in\mathbb{N}_0\}.
\]

Nếu bỏ điều kiện “nhỏ nhất”, cả tập \(\mathbb{N}_0\) cũng chứa 0 và đóng dưới phép cộng 2. Vì vậy, quy tắc đóng đơn thuần chưa xác định đúng tập số chẵn.

### 7.3. Chứng minh một phần tử thuộc tập được định nghĩa đệ quy

Để chứng minh \(x\in E\), ta có thể đưa ra một **dẫn xuất hữu hạn** từ các trường hợp cơ sở bằng cách áp dụng các quy tắc.

Ví dụ, để chứng minh \(6\in E\):

\[
0\in E,\quad
2=0+2\in E,\quad
4=2+2\in E,\quad
6=4+2\in E.
\]

Để chứng minh một phần tử không thuộc tập, có thể dùng một bất biến: chứng minh mọi phần tử được sinh ra đều có tính chất \(P\), rồi chỉ ra phần tử cần xét không có \(P\).

### 7.4. Định nghĩa quy nạp và quy tắc đóng

Với một tập được sinh bởi các quy tắc, ta thường cần hai chiều:

- **Đóng:** mọi phần tử cơ sở thuộc tập; áp dụng quy tắc lên phần tử trong tập vẫn tạo phần tử trong tập.
- **Tối tiểu:** mọi tập khác chứa các phần tử cơ sở và đóng dưới các quy tắc đều phải chứa tập được sinh.

Hai tính chất này xác định chính xác tập nhỏ nhất được mô tả bởi các quy tắc.

## 8. Đệ quy trên cấu trúc dữ liệu và cú pháp

### 8.1. Danh sách hữu hạn

Một danh sách trên tập phần tử \(A\) có thể được định nghĩa đệ quy:

- Danh sách rỗng \([]\) là một danh sách.
- Nếu \(x\in A\) và \(L\) là danh sách, thì \(x::L\) là danh sách.

Ví dụ:

\[
[a,b,c]=a::(b::(c::[])).
\]

Mỗi danh sách không rỗng có thể được phân rã thành phần tử đầu và phần đuôi ngắn hơn.

### 8.2. Cây nhị phân

Một cây nhị phân có thể được định nghĩa:

- Cây rỗng \(\varnothing\) là cây nhị phân.
- Nếu \(L,R\) là cây nhị phân và \(x\) là nhãn nút, thì \(\operatorname{Node}(x,L,R)\) là cây nhị phân.

Ví dụ:

\[
\operatorname{Node}(a,\varnothing,\varnothing)
\]

là cây chỉ có một nút gốc.

Một cây hữu hạn được tạo sau hữu hạn lần áp dụng các quy tắc. Cấu trúc của cây cho phép định nghĩa đệ quy số nút:

\[
\operatorname{size}(\varnothing)=0,
\]

\[
\operatorname{size}(\operatorname{Node}(x,L,R))
=1+\operatorname{size}(L)+\operatorname{size}(R).
\]

### 8.3. Biểu thức số học

Một tập biểu thức có thể được sinh từ:

- Mọi số nguyên là biểu thức.
- Nếu \(E_1,E_2\) là biểu thức, thì \((E_1+E_2)\) là biểu thức.
- Nếu \(E_1,E_2\) là biểu thức, thì \((E_1\cdot E_2)\) là biểu thức.

Hàm đánh giá biểu thức cũng được định nghĩa theo cấu trúc:

\[
\operatorname{eval}(n)=n,
\]

\[
\operatorname{eval}(E_1+E_2)
=\operatorname{eval}(E_1)+\operatorname{eval}(E_2),
\]

\[
\operatorname{eval}(E_1\cdot E_2)
=\operatorname{eval}(E_1)\cdot\operatorname{eval}(E_2).
\]

Mỗi lời gọi đệ quy xử lý một biểu thức con có ít nút hơn biểu thức ban đầu.

## 9. Hàm được định nghĩa đệ quy trên cấu trúc

### 9.1. Đệ quy cấu trúc

Với danh sách hoặc cây, không nhất thiết phải dùng một chỉ số số học. Ta định nghĩa hàm theo cách đối tượng được tạo:

- Xác định kết quả trên cấu trúc cơ sở.
- Xác định kết quả của cấu trúc mới từ kết quả trên các thành phần con.

Đây là **đệ quy cấu trúc** (structural recursion).

Ví dụ, độ dài danh sách:

\[
\operatorname{len}([])=0,
\]

\[
\operatorname{len}(x::L)=1+\operatorname{len}(L).
\]

Mỗi bước bỏ phần tử đầu, nên danh sách con ngắn hơn.

### 9.2. Hàm tính tổng danh sách

Định nghĩa:

\[
\operatorname{sum}([])=0,
\]

\[
\operatorname{sum}(x::L)=x+\operatorname{sum}(L).
\]

Với danh sách \([2,5,7]\):

\[
\begin{aligned}
\operatorname{sum}([2,5,7])
&=2+\operatorname{sum}([5,7])\\
&=2+5+\operatorname{sum}([7])\\
&=2+5+7+\operatorname{sum}([])\\
&=14.
\end{aligned}
\]

### 9.3. Tính hợp lệ và tính duy nhất

Để hàm đệ quy cấu trúc hợp lệ, cần:

1. Mỗi dạng cấu trúc cơ sở có kết quả được xác định.
2. Mỗi dạng cấu trúc được tạo có một quy tắc kết quả tương ứng.
3. Các thành phần con trong vế phải đã được định nghĩa.
4. Việc gọi đệ quy chỉ đi xuống cấu trúc con nhỏ hơn theo một thước đo hữu hạn.

Tính duy nhất có thể chứng minh bằng quy nạp cấu trúc: hai hàm cùng tuân theo các phương trình sẽ bằng nhau ở cấu trúc cơ sở, và nếu bằng nhau trên các thành phần con thì bằng nhau trên cấu trúc được tạo từ chúng.

## 10. Từ định nghĩa đệ quy đến thuật toán đệ quy

### 10.1. Ví dụ: tính giai thừa

Một cách cài đặt trực tiếp:

~~~python
def factorial(n):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Đối số của lời gọi đệ quy giảm từ \(n\) xuống \(n-1\). Với \(n\) là số nguyên không âm, sau hữu hạn bước ta đạt \(0\).

### 10.2. Cấu trúc của một hàm đệ quy

Một hàm đệ quy thường cần:

- Kiểm tra đầu vào có thuộc miền được hỗ trợ không.
- Xử lý trường hợp cơ sở.
- Chia bài toán thành một hoặc nhiều bài toán con.
- Bảo đảm mỗi bài toán con nhỏ hơn theo một thước đo phù hợp.
- Kết hợp kết quả con thành kết quả của bài toán hiện tại.

Không phải hàm đệ quy nào cũng có đúng một lời gọi. Cây đệ quy có thể có nhiều nhánh, nhưng mỗi nhánh phải kết thúc và tổng số lời gọi phải hữu hạn nếu muốn chương trình hoàn tất.

### 10.3. Ví dụ: độ dài danh sách

~~~python
def length(items):
    if items == []:
        return 0
    return 1 + length(items[1:])
~~~

Trường hợp cơ sở là danh sách rỗng. Mỗi lời gọi loại bỏ một phần tử đầu, vì vậy độ dài giảm một đơn vị.

Với danh sách liên kết, thao tác lấy phần đuôi thường chỉ cần chuyển sang nút kế tiếp; với mảng hoặc danh sách động, tạo lát cắt có thể sao chép dữ liệu. Cùng một định nghĩa toán học nhưng chi phí cài đặt có thể khác nhau.

## 11. Điều kiện kết thúc của thuật toán đệ quy

### 11.1. Có trường hợp cơ sở chưa đủ

Một hàm có nhánh cơ sở nhưng không bao giờ đi đến nhánh đó vẫn có thể gọi vô hạn.

Ví dụ:

~~~python
def bad(n):
    if n == 0:
        return 0
    return bad(n + 1)
~~~

Với đầu vào dương, đối số tăng mãi và không đạt 0. Vì vậy có trường hợp cơ sở không đồng nghĩa mọi lời gọi đều kết thúc.

### 11.2. Chứng minh bằng thước đo giảm

Để chứng minh một hàm đệ quy kết thúc, hãy tìm một hàm đo:

\[
\mu:\text{Input}\rightarrow\mathbb{N}_0
\]

sao cho:

1. \(\mu\) luôn là số tự nhiên không âm.
2. Mỗi lời gọi đệ quy làm \(\mu\) giảm nghiêm ngặt.
3. Khi \(\mu\) đạt giá trị cơ sở, hàm không gọi đệ quy tiếp.

Do không thể giảm nghiêm ngặt vô hạn trong \(\mathbb{N}_0\), lời gọi phải kết thúc.

Ví dụ với giai thừa, chọn \(\mu(n)=n\). Mỗi lời gọi chuyển từ \(n\) sang \(n-1\), và \(n=0\) là trường hợp cơ sở.

### 11.3. Đệ quy có nhiều nhánh

Ví dụ Fibonacci:

~~~python
def fib(n):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Với \(n\geq2\), cả hai đối số \(n-1\) và \(n-2\) đều nhỏ hơn \(n\). Vì vậy mỗi nhánh cuối cùng đi đến 0 hoặc 1.

Hàm này kết thúc nhưng cách cài đặt trực tiếp lặp lại nhiều phép tính. Tính kết thúc không đồng nghĩa tính hiệu quả; dùng ghi nhớ kết quả hoặc quy hoạch động có thể giảm thời gian tính.

## 12. Những dạng định nghĩa đệ quy không hợp lệ hoặc chưa đủ

### 12.1. Thiếu trường hợp cơ sở

Xét:

\[
f(n)=2f(n-1)\quad(n\geq1).
\]

Không có giá trị ban đầu như \(f(0)\), nên chưa xác định được dãy duy nhất. Mọi lựa chọn \(f(0)=c\) tạo ra một dãy:

\[
f(n)=c\,2^n.
\]

Có nhiều nghiệm, nên quy tắc đã cho chưa xác định một hàm duy nhất.

### 12.2. Phụ thuộc vào chính giá trị đang định nghĩa

Xét:

\[
f(n)=f(n)+1.
\]

Không có số nào thỏa phương trình này. Đây không phải một định nghĩa tạo ra giá trị hợp lệ.

### 12.3. Phụ thuộc vào chỉ số lớn hơn

Xét quy tắc:

\[
f(n)=f(n+1)+1.
\]

Nếu miền là \(\mathbb{N}_0\), tập đích là \(\mathbb{N}_0\), và quy tắc áp dụng cho mọi \(n\geq0\), thì không có nghiệm. Thật vậy, ta có:

\[
f(0)>f(1)>f(2)>\cdots,
\]

trái với việc mọi giá trị đều là số tự nhiên không âm. Quy tắc này không cho cách xây dựng từ các trường hợp nhỏ hơn và cũng không thể thỏa trên miền, tập đích đã nêu.

Ví dụ này cho thấy một quy tắc cần có hướng phụ thuộc phù hợp với miền, hoặc cần thêm điều kiện biên khác được chứng minh đủ mạnh.

### 12.4. Không xác định được tập nhỏ nhất

Nếu chỉ nói “\(S\) chứa 0 và nếu \(n\in S\) thì \(n+2\in S\)” mà không nói \(S\) là tập nhỏ nhất thỏa điều kiện, có nhiều tập thỏa: tập số chẵn không âm, toàn bộ số tự nhiên, và một số tập lớn hơn khác.

Để xác định tập được sinh, phải nêu rõ lấy tập nhỏ nhất đóng dưới các quy tắc, hay tương đương chỉ chứa các phần tử có thể tạo ra bằng một dẫn xuất hữu hạn từ cơ sở.

### 12.5. Quy tắc không giữ miền đích

Nếu hàm được yêu cầu nhận giá trị trong một tập nhưng quy tắc có thể tạo ra phần tử ngoài tập đó, định nghĩa không tạo thành hàm đúng kiểu đã công bố.

Ví dụ, \(f:\mathbb{N}_0\rightarrow\mathbb{N}_0\) với \(f(0)=0\) và \(f(n+1)=f(n)-1\) sai ngay ở \(n=0\), vì \(f(1)=-1\notin\mathbb{N}_0\).

## 13. Chứng minh tính chất của đối tượng đệ quy

### 13.1. Quy nạp trên chỉ số

Với dãy \(a_0,a_1,\ldots\), để chứng minh \(P(n)\) đúng với mọi \(n\geq0\):

1. Chứng minh \(P(0)\).
2. Giả sử \(P(n)\) đúng.
3. Dùng định nghĩa đệ quy để chứng minh \(P(n+1)\).
4. Kết luận bằng nguyên lý quy nạp.

Ví dụ, với \(a_0=1\), \(a_{n+1}=2a_n\), ta chứng minh:

\[
a_n=2^n.
\]

Cơ sở đúng vì \(a_0=1=2^0\). Nếu \(a_n=2^n\), thì:

\[
a_{n+1}=2a_n=2\cdot2^n=2^{n+1}.
\]

### 13.2. Quy nạp cấu trúc

Với tập được sinh bởi nhiều constructor, chứng minh theo từng quy tắc tạo:

- Chứng minh tính chất đúng cho mỗi dạng cơ sở.
- Giả sử tính chất đúng cho các thành phần con.
- Chứng minh tính chất vẫn đúng sau khi áp dụng constructor.

Ví dụ, với cây nhị phân hữu hạn, để chứng minh hàm size luôn trả về số nguyên không âm:

- Cây rỗng có kích thước 0.
- Nếu kích thước hai cây con không âm, thì \(1+\operatorname{size}(L)+\operatorname{size}(R)\) cũng không âm.

Vậy tính chất đúng với mọi cây được sinh hữu hạn.

### 13.3. Quy nạp mạnh

Trong một số định nghĩa, giá trị hiện tại phụ thuộc vào nhiều trường hợp nhỏ hơn chứ không chỉ \(n-1\). Khi đó, quy nạp mạnh thường thuận tiện:

- Cơ sở: chứng minh các trường hợp đầu.
- Bước quy nạp: giả sử mệnh đề đúng với mọi chỉ số nhỏ hơn \(n\), rồi chứng minh tại \(n\).

Ví dụ, khi chứng minh một số nguyên lớn hơn 1 có thể phân tích thành tích các số nguyên tố, ta xét một số \(n\): nếu \(n\) là nguyên tố thì xong; nếu hợp số, \(n=ab\) với \(1<a,b<n\), rồi áp dụng giả thiết cho \(a,b\).

## 14. Phân biệt định nghĩa đệ quy và quan hệ truy hồi

### 14.1. Quan hệ truy hồi

Một **quan hệ truy hồi** (recurrence relation) là phương trình mô tả một số hạng của dãy thông qua các số hạng trước đó.

Ví dụ:

\[
a_n=3a_{n-1}+2\quad(n\geq1).
\]

Quan hệ này chưa xác định dãy duy nhất nếu chưa cho giá trị ban đầu. Khi thêm:

\[
a_0=1,
\]

ta xác định được:

\[
a_1=5,\quad a_2=17,\quad a_3=53,\ldots
\]

### 14.2. Định nghĩa đệ quy đầy đủ

Một định nghĩa dãy đệ quy đầy đủ thường gồm:

- Miền chỉ số.
- Một hoặc nhiều giá trị đầu.
- Quan hệ truy hồi cho các chỉ số còn lại.

Ví dụ:

\[
a_0=1,\qquad a_n=3a_{n-1}+2\quad(n\geq1).
\]

Quan hệ truy hồi là quy tắc; điều kiện đầu hoàn thiện định nghĩa.

### 14.3. Truy hồi bậc cao

Với truy hồi bậc \(k\), giá trị \(a_n\) phụ thuộc tối đa \(k\) số hạng đứng trước. Thông thường cần \(k\) điều kiện đầu để xác định dãy.

Ví dụ Fibonacci là truy hồi bậc hai:

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2),
\]

với \(F_0=0,F_1=1\).

Nếu thiếu một điều kiện đầu, sẽ có nhiều dãy thỏa cùng quan hệ truy hồi.

## 15. Đánh giá tính hợp lệ của một định nghĩa đệ quy

Khi gặp một định nghĩa đệ quy mới, hãy kiểm tra lần lượt:

1. **Miền xác định:** đối tượng đầu vào là số tự nhiên, chuỗi, danh sách, cây hay cấu trúc nào?
2. **Tập đích:** kết quả phải thuộc tập nào?
3. **Trường hợp cơ sở:** mọi dạng nhỏ nhất đã có kết quả chưa?
4. **Độ bao phủ:** các trường hợp cơ sở và quy tắc có xử lý toàn bộ miền không?
5. **Tính xác định:** mỗi đầu vào có đúng một kết quả không?
6. **Tính đóng:** quy tắc có luôn tạo kết quả trong tập đích không?
7. **Hướng phụ thuộc:** mỗi lời gọi hoặc thành phần phụ thuộc có nhỏ hơn theo một quan hệ well-founded không?
8. **Tồn tại:** có thể xây dựng đối tượng bằng cách áp dụng hữu hạn các quy tắc không?
9. **Duy nhất:** hai đối tượng cùng thỏa định nghĩa có bắt buộc bằng nhau không?
10. **Tính kết thúc khi cài đặt:** mỗi nhánh gọi đệ quy có tiến đến trường hợp cơ sở không?

Không phải mọi định nghĩa đều cần một chứng minh riêng dài dòng nếu nó là trường hợp trực tiếp của định lý đệ quy đã biết. Tuy nhiên, người học cần nhận ra các giả thiết mà định lý đó yêu cầu.

## 16. Bảng tổng hợp các cấu trúc thường gặp

| Đối tượng | Trường hợp cơ sở | Quy tắc đệ quy | Thước đo giảm |
|---|---|---|---|
| Giai thừa | \(0!=1\) | \(n!=n(n-1)!\) | Giá trị \(n\) |
| Fibonacci | \(F_0=0,F_1=1\) | \(F_n=F_{n-1}+F_{n-2}\) | Chỉ số \(n\) |
| Danh sách | \([]\) | \(x::L\) | Độ dài |
| Cây nhị phân | Cây rỗng | \(\operatorname{Node}(x,L,R)\) | Số nút |
| Biểu thức | Hằng số | Kết hợp biểu thức con bằng toán tử | Số nút cú pháp |
| Số chẵn không âm | \(0\) | \(n\mapsto n+2\) | Khi kiểm tra ngược, \(n\mapsto n-2\) |

Thước đo trong bảng được dùng theo hướng phân tích đối tượng con hoặc quá trình chứng minh. Với quy tắc sinh tập, đối tượng mới lớn hơn phần tử trước; để chứng minh phần tử được sinh, ta xét chuỗi dẫn xuất hữu hạn ngược về cơ sở.

## 17. Những lỗi thường gặp

- **Thiếu trường hợp cơ sở:** quy tắc không có điểm bắt đầu để xác định giá trị đầu tiên.
- **Thiếu số điều kiện đầu:** truy hồi bậc hai nhưng chỉ cho một số hạng đầu.
- **Không ghi miền chỉ số:** công thức có thể gọi đến \(a_{-1}\) hoặc một giá trị chưa định nghĩa.
- **Quy tắc không xác định duy nhất:** một đầu vào có nhiều kết quả có thể xảy ra.
- **Kết quả ra ngoài tập đích:** công thức không bảo toàn miền giá trị đã công bố.
- **Có cơ sở nhưng không tiến đến cơ sở:** lời gọi đệ quy tăng đối số hoặc đi vào chu kỳ.
- **Nhầm tính đóng với tính tối tiểu:** một tập đóng dưới quy tắc chưa chắc là tập nhỏ nhất được sinh.
- **Không chứng minh duy nhất:** có thể tồn tại nhiều hàm hoặc tập thỏa cùng các điều kiện đã nêu.
- **Nhầm đệ quy với quy nạp:** một bên định nghĩa hoặc xây dựng, bên kia chứng minh tính chất.
- **Cho rằng chương trình dừng là đủ:** cần kiểm tra kết quả đúng với đặc tả và đầu vào thuộc miền hỗ trợ.
- **Bỏ qua chi phí:** hàm đệ quy có thể kết thúc nhưng lặp lại tính toán quá nhiều hoặc dùng quá sâu ngăn xếp.

## 18. Tự kiểm tra

1. Một định nghĩa đệ quy thường có hai thành phần cơ bản nào?
2. Vì sao định nghĩa Fibonacci cần hai trường hợp cơ sở?
3. Định lý đệ quy trên \(\mathbb{N}_0\) bảo đảm điều gì?
4. Vì sao quy tắc phải giữ kết quả trong tập đích?
5. Thước đo giảm nghiêm ngặt giúp chứng minh điều gì?
6. Thế nào là quan hệ well-founded?
7. Vì sao một tập được định nghĩa bằng quy tắc sinh cần điều kiện “tập nhỏ nhất”?
8. Phân biệt chứng minh tồn tại và chứng minh duy nhất.
9. Đệ quy cấu trúc khác đệ quy trên chỉ số như thế nào?
10. Vì sao có trường hợp cơ sở vẫn chưa đủ bảo đảm chương trình kết thúc?
11. Một truy hồi bậc ba thông thường cần bao nhiêu điều kiện đầu?
12. Phân biệt định nghĩa đệ quy và quy nạp toán học.

**Gợi ý trả lời:**

1. Trường hợp cơ sở và quy tắc đệ quy.
2. Vì mỗi số hạng từ \(n=2\) phụ thuộc vào hai số hạng trước.
3. Với một giá trị đầu và quy tắc xác định bước kế tiếp trong tập đích, tồn tại duy nhất một hàm trên toàn bộ số tự nhiên không âm.
4. Để hàm có đúng kiểu ánh xạ đã khai báo và mọi giá trị đều hợp lệ.
5. Nó bảo đảm không thể có chuỗi lời gọi giảm vô hạn trong số tự nhiên, từ đó chứng minh kết thúc.
6. Quan hệ không cho phép chuỗi giảm vô hạn.
7. Vì nhiều tập lớn hơn cũng có thể đóng dưới các quy tắc; tập nhỏ nhất chọn đúng các phần tử được sinh hữu hạn.
8. Tồn tại chứng minh có ít nhất một đối tượng thỏa; duy nhất chứng minh mọi đối tượng thỏa đều bằng nhau.
9. Đệ quy cấu trúc đi theo các thành phần con của danh sách, cây hoặc cú pháp; đệ quy trên chỉ số đi theo thứ tự các số tự nhiên.
10. Vì một nhánh có thể không bao giờ tiến đến trường hợp cơ sở.
11. Thông thường cần ba điều kiện đầu.
12. Đệ quy định nghĩa hoặc xây dựng đối tượng từ trường hợp đơn giản; quy nạp chứng minh tính chất trên mọi đối tượng được xây dựng.

## 19. Kết nối với các chủ đề tiếp theo

Định nghĩa đệ quy tạo ra một ngôn ngữ chung để mô tả dãy số, tập hợp, danh sách, cây, biểu thức và thuật toán. Một định nghĩa đáng tin cậy phải nêu rõ miền, trường hợp cơ sở, quy tắc tạo tiếp, tính đóng và hướng phụ thuộc. Với đối tượng được sinh từ các quy tắc, điều kiện tập nhỏ nhất giúp tránh việc mô tả mơ hồ.

Quy nạp là công cụ tự nhiên để chứng minh tính chất của các đối tượng đệ quy; thước đo giảm và quan hệ well-founded giúp chứng minh quá trình xây dựng hoặc lời gọi chương trình kết thúc. Những ý tưởng này là nền tảng để nghiên cứu quan hệ truy hồi, giải truy hồi và phân tích độ phức tạp của thuật toán đệ quy.
