# Biểu đồ Venn và giới hạn của minh họa trực quan

Biểu đồ Venn giúp nhìn thấy những cách một đối tượng có thể thuộc hoặc không thuộc nhiều tập. Ta có thể dùng nó để đọc hợp, giao, hiệu, phần bù và tìm vùng dữ liệu mà một điều kiện lọc chọn nhầm.

Tuy nhiên, hình vẽ không tự cho biết một vùng có phần tử hay không, có bao nhiêu phần tử hoặc một đẳng thức đã đúng với mọi tập hợp hay chưa. Muốn dùng trực quan chính xác, cần nối mỗi vùng với điều kiện logic của nó và biết thông tin nào thật sự được hình biểu diễn.

Bài học đi từ hai tập đến ba tập, sau đó phân biệt vai trò gợi ý của hình với lập luận toán học và cách dùng hình trong mô hình hóa dữ liệu.

## 1. Tập vũ trụ và những miền điều kiện

Giả sử mọi tập đang xét đều là tập con của tập vũ trụ $U$.

Trên biểu đồ:

- Hình chữ nhật biểu diễn phạm vi $U$.
- Một đường khép kín biểu diễn một tập.
- Vị trí bên trong đường biểu diễn điều kiện thuộc tập đó.
- Vị trí bên ngoài đường nhưng vẫn trong $U$ biểu diễn điều kiện không thuộc tập đó.

Với hai tập $A,B$, mỗi phần tử $x\in U$ có đúng một trong bốn trạng thái:

$$
\begin{aligned}
&x\in A,\ x\notin B;\\
&x\in A,\ x\in B;\\
&x\notin A,\ x\in B;\\
&x\notin A,\ x\notin B.
\end{aligned}
$$

Biểu đồ Venn bố trí các miền cho cả bốn khả năng. Mỗi miền có thể chứa nhiều phần tử, một phần tử hoặc không có phần tử nào.

## 2. Biểu đồ hai tập

Sơ đồ sau đánh số các vùng điều kiện. Màu nhạt giúp phân biệt hai tập; màu không khẳng định vùng rỗng hay có phần tử.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 280" width="640" role="img" aria-label="Biểu đồ Venn hai tập A và B trong U, gồm bốn vùng điều kiện được đánh số">
  <rect x="10" y="10" width="620" height="260" rx="10" fill="#ffffff" stroke="#475569" stroke-width="2"/>
  <circle cx="250" cy="150" r="100" fill="#93c5fd" fill-opacity="0.45" stroke="#2563eb" stroke-width="2"/>
  <circle cx="370" cy="150" r="100" fill="#fcd34d" fill-opacity="0.45" stroke="#b45309" stroke-width="2"/>
  <g font-family="Arial, sans-serif" font-size="20" fill="#0f172a" text-anchor="middle">
    <text x="40" y="40">U</text>
    <text x="205" y="75">A</text>
    <text x="415" y="75">B</text>
    <text x="220" y="158">1</text>
    <text x="310" y="158">2</text>
    <text x="400" y="158">3</text>
    <text x="550" y="230">4</text>
  </g>
</svg>

| Vùng | Điều kiện của phần tử $x\in U$ | Tập tương ứng |
|---:|---|---|
| 1 | $x\in A$ và $x\notin B$ | $A\setminus B$ |
| 2 | $x\in A$ và $x\in B$ | $A\cap B$ |
| 3 | $x\notin A$ và $x\in B$ | $B\setminus A$ |
| 4 | $x\notin A$ và $x\notin B$ | $U\setminus(A\cup B)$ |

Bốn vùng rời nhau và phủ hết $U$: một phần tử không thể thuộc hai vùng khác nhau trong bảng, và không phần tử nào của $U$ nằm ngoài cả bốn điều kiện.

### Đọc các phép toán bằng vùng

- $A$: vùng 1 và 2.
- $B$: vùng 2 và 3.
- $A\cup B$: vùng 1, 2 và 3.
- $A\cap B$: chỉ vùng 2.
- $A\setminus B$: chỉ vùng 1.
- $B\setminus A$: chỉ vùng 3.
- $A^c=U\setminus A$: vùng 3 và 4.
- $B^c=U\setminus B$: vùng 1 và 4.

Phép hợp lấy cả phần chung. Nếu muốn các phần tử thuộc đúng một trong hai tập, phải lấy vùng 1 và 3, tức:

$$
(A\setminus B)\cup(B\setminus A).
$$

## 3. Đặt phần tử cụ thể vào các vùng

Cho:

$$
U=\{1,2,3,4,5,6\},
$$

$$
A=\{1,2,3\},
\qquad
B=\{3,4\}.
$$

Khi đó:

| Vùng trong sơ đồ hai tập | Các phần tử thực tế |
|---:|---|
| 1 | $\{1,2\}$ |
| 2 | $\{3\}$ |
| 3 | $\{4\}$ |
| 4 | $\{5,6\}$ |

Sơ đồ cho biết điều kiện của vùng. Dữ liệu tập hợp cho biết phần tử nào nằm trong vùng đó.

Nếu thay $U$ bằng $\{1,2,3,4\}$ nhưng giữ nguyên $A,B$, vùng 4 không còn phần tử nào. Hình dạng hai đường tròn không buộc vùng ngoài cả hai phải có phần tử.

Tập vũ trụ là một phần của dữ liệu khi xét phần bù. Không nên đọc phần ngoài một đường tròn mà quên phạm vi hình chữ nhật.

## 4. Biểu đồ ba tập và tám khả năng thuộc tập

Với ba tập $A,B,C$, mỗi phần tử có ba quyết định thuộc hoặc không thuộc. Vì vậy có:

$$
2^3=8
$$

mẫu điều kiện.

Sơ đồ sau dùng cách đánh số riêng cho ba tập:

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 350" width="640" role="img" aria-label="Biểu đồ Venn ba tập A, B, C trong U với tám vùng điều kiện">
  <rect x="10" y="10" width="620" height="330" rx="10" fill="#ffffff" stroke="#475569" stroke-width="2"/>
  <circle cx="270" cy="135" r="100" fill="#93c5fd" fill-opacity="0.40" stroke="#2563eb" stroke-width="2"/>
  <circle cx="370" cy="135" r="100" fill="#fcd34d" fill-opacity="0.40" stroke="#b45309" stroke-width="2"/>
  <circle cx="320" cy="220" r="100" fill="#86efac" fill-opacity="0.40" stroke="#15803d" stroke-width="2"/>
  <g font-family="Arial, sans-serif" font-size="19" fill="#0f172a" text-anchor="middle">
    <text x="40" y="40">U</text>
    <text x="200" y="60">A</text>
    <text x="440" y="60">B</text>
    <text x="320" y="333">C</text>
    <text x="235" y="115">1</text>
    <text x="405" y="115">2</text>
    <text x="320" y="285">3</text>
    <text x="320" y="95">4</text>
    <text x="250" y="200">5</text>
    <text x="390" y="200">6</text>
    <text x="320" y="165">7</text>
    <text x="560" y="295">8</text>
  </g>
</svg>

| Vùng | Thuộc $A$? | Thuộc $B$? | Thuộc $C$? | Điều kiện tập hợp |
|---:|:---:|:---:|:---:|---|
| 1 | Có | Không | Không | $A\cap B^c\cap C^c$ |
| 2 | Không | Có | Không | $A^c\cap B\cap C^c$ |
| 3 | Không | Không | Có | $A^c\cap B^c\cap C$ |
| 4 | Có | Có | Không | $A\cap B\cap C^c$ |
| 5 | Có | Không | Có | $A\cap B^c\cap C$ |
| 6 | Không | Có | Có | $A^c\cap B\cap C$ |
| 7 | Có | Có | Có | $A\cap B\cap C$ |
| 8 | Không | Không | Không | $A^c\cap B^c\cap C^c$ |

Mọi phần bù trong bảng đều lấy theo cùng tập vũ trụ $U$.

### Giao hai tập vẫn chứa phần thuộc tập thứ ba

Trong sơ đồ này:

$$
A\cap B
$$

gồm vùng 4 **và vùng 7**. Chỉ lấy vùng 4 sẽ diễn đạt điều kiện mạnh hơn:

$$
A\cap B\cap C^c.
$$

Tương tự, hợp $A\cup B$ không loại phần nằm trong $C$. Một phần tử thuộc cả ba tập vẫn thuộc hợp của $A$ và $B$.

## 5. Dùng hình để gợi ý một đẳng thức

Xét:

$$
A\cap(B\cup C)
=(A\cap B)\cup(A\cap C).
$$

Theo bảng ba tập:

- $A\cap(B\cup C)$ lấy các vùng thuộc $A$ và thuộc ít nhất một trong $B,C$: vùng 4, 5, 7.
- $A\cap B$ lấy vùng 4, 7.
- $A\cap C$ lấy vùng 5, 7.
- Hợp hai kết quả sau cũng lấy vùng 4, 5, 7.

Hai biểu thức chọn cùng các điều kiện thuộc tập.

### Viết lại thành lập luận tổng quát

Lấy $x\in U$ tùy ý:

$$
\begin{aligned}
x\in A\cap(B\cup C)
&\leftrightarrow
x\in A\land(x\in B\lor x\in C)\\
&\leftrightarrow
(x\in A\land x\in B)
\lor(x\in A\land x\in C)\\
&\leftrightarrow
x\in(A\cap B)\cup(A\cap C).
\end{aligned}
$$

Vì điều kiện thuộc hai vế tương đương với mọi $x$, hai tập bằng nhau.

Hình giúp tìm ra các vùng cần so sánh. Chuỗi tương đương giải thích vì sao kết luận áp dụng cho các tập bất kỳ trong cùng vũ trụ, không phụ thuộc vị trí hay kích thước đường tròn.

## 6. Luật De Morgan nhìn từ vùng ngoài

Với sơ đồ hai tập:

$$
(A\cup B)^c
$$

chỉ lấy vùng 4.

Mặt khác:

- $A^c$ lấy vùng 3, 4.
- $B^c$ lấy vùng 1, 4.
- Giao của chúng chỉ còn vùng 4.

Điều này gợi ý:

$$
(A\cup B)^c=A^c\cap B^c.
$$

Chứng minh theo phần tử:

$$
\begin{aligned}
x\in(A\cup B)^c
&\leftrightarrow\neg(x\in A\lor x\in B)\\
&\leftrightarrow x\notin A\land x\notin B\\
&\leftrightarrow x\in A^c\cap B^c,
\end{aligned}
$$

với $x\in U$.

Tương tự:

$$
(A\cap B)^c=A^c\cup B^c.
$$

Không thuộc phần giao nghĩa là thiếu ít nhất một trong hai điều kiện thuộc tập, nên dùng hợp của các phần bù.

### Kiểm tra các mẫu điều kiện không phải thử vài phần tử

Nếu kiểm tra đủ bốn mẫu thuộc hai tập, ta đã bao phủ mọi khả năng logic của một phần tử tùy ý. Đó là phân chia trường hợp đầy đủ.

Điều này khác với việc chỉ đặt bốn phần tử cụ thể lên hình rồi thấy chúng đáp ứng đẳng thức. Bốn phần tử mẫu có thể không đại diện cho đủ các điều kiện cần xét.

## 7. Vùng được vẽ không khẳng định có phần tử

Đây là một giới hạn quan trọng khi đọc hình.

Biểu đồ Venn tổng quát dành chỗ cho mọi mẫu thuộc tập. Nhưng một số mẫu có thể không xuất hiện trong dữ liệu cụ thể.

### 7.1. Hai tập rời nhau

Nếu $A\cap B=\varnothing$, vùng giao không có phần tử dù trong sơ đồ Venn tổng quát vẫn có một miền hình học dành cho nó.

### 7.2. Một tập nằm trong tập khác

Nếu $A\subseteq B$, vùng $A\setminus B$ rỗng. Hình hai đường tròn giao nhau không cho phép tự kết luận có phần tử thuộc $A$ mà không thuộc $B$.

### 7.3. Hai tập bằng nhau

Nếu $A=B$, cả hai vùng chỉ thuộc một tập đều rỗng. Vùng giao chứa toàn bộ phần tử của cả hai.

### Quy ước đánh dấu phải được nêu rõ

Có thể dùng dấu $\varnothing$ để ghi vùng rỗng, hoặc đặt một nhãn $x$ để khẳng định có phần tử cụ thể trong vùng. Nhưng cần công bố ý nghĩa ký hiệu.

Trong một số cách dùng biểu đồ, tô màu nghĩa là chọn vùng đang xét; trong cách dùng khác, tô màu có thể biểu diễn vùng rỗng. Hai quy ước này khác nhau. Các sơ đồ trong bài dùng màu để phân biệt tập và dùng bảng để nêu điều kiện, không dùng màu làm khẳng định tồn tại.

## 8. Biểu đồ Venn và biểu đồ Euler

Hai loại biểu đồ thường được dùng gần nhau nhưng nhấn mạnh khác nhau:

- Biểu đồ Venn bố trí các miền cho mọi tổ hợp thuộc hoặc không thuộc các tập đang xét.
- Biểu đồ Euler thể hiện trực tiếp những quan hệ hiện có, chẳng hạn bao hàm hoặc rời nhau, và có thể không tạo miền cho các tổ hợp bất khả thi.

Ví dụ, để biểu diễn $A\subseteq B$, một hình Euler có thể vẽ miền $A$ nằm hoàn toàn trong miền $B$. Để biểu diễn hai tập rời nhau, có thể vẽ hai miền không giao nhau.

Khi cần chứng minh một đẳng thức cho các tập bất kỳ, bố trí tổng quát của Venn giúp không bỏ sót mẫu điều kiện. Khi cần mô tả quan hệ cụ thể đã biết, bố trí Euler có thể gọn và trực tiếp hơn.

Trong cả hai trường hợp, phải biết hình đang mã hóa quan hệ nào. Không nên suy ra thêm một quan hệ chỉ từ một cách bố trí không được giải thích.

## 9. Diện tích không tự biểu diễn số phần tử

Các sơ đồ trong bài không được vẽ theo tỉ lệ số lượng. Hai đường tròn bằng nhau về diện tích không có nghĩa hai tập có cùng số phần tử.

Một vùng nhỏ trên hình có thể chứa nhiều phần tử hơn một vùng lớn. Các tập vô hạn cũng có thể được minh họa bằng những miền hình học hữu hạn.

Nếu muốn diện tích biểu diễn số lượng, cần một thiết kế định lượng với quy tắc tỉ lệ rõ ràng. Không thể mặc nhiên lấy diện tích của một sơ đồ minh họa thông thường làm dữ liệu đếm.

### Đếm bằng số liệu gắn với vùng

Trong sơ đồ ba tập, gọi $r_i$ là số phần tử của vùng $i$, nếu các tập hữu hạn. Khi đó:

$$
|A\cap B|=r_4+r_7,
$$

và:

$$
|A\cup B\cup C|=r_1+r_2+r_3+r_4+r_5+r_6+r_7.
$$

Số liệu được cộng vì các vùng điều kiện rời nhau. Điều này dựa trên cách phân hoạch theo thành viên, không dựa trên diện tích đo bằng thước.

Đường biên vẽ trên giấy cũng không tự quy định những thuộc tính như khoảng mở, khoảng đóng hoặc khoảng cách giữa các phần tử. Nếu các tập thật sự là miền hình học, những tính chất đó cần được định nghĩa riêng.

## 10. Khi số tập tăng lên

Với $n$ tập, có:

$$
2^n
$$

mẫu thuộc hoặc không thuộc. Với ba tập có 8 mẫu; với bốn tập có 16 mẫu.

Việc thêm nhiều đường tròn không tự tạo một biểu đồ Venn đầy đủ. Bốn đường tròn chỉ chia mặt phẳng thành nhiều nhất 14 vùng, nên không thể dành một vùng cho đủ 16 mẫu.

Có thể thấy giới hạn bằng cách thêm từng đường tròn:

- Đường thứ nhất tạo 2 vùng.
- Đường thứ hai cắt đường đầu nhiều nhất 2 điểm, nên thêm nhiều nhất 2 vùng.
- Đường thứ ba cắt hai đường trước nhiều nhất 4 điểm, nên thêm nhiều nhất 4 vùng.
- Đường thứ tư thêm nhiều nhất 6 vùng.

Tổng tối đa là:

$$
2+2+4+6=14.
$$

Có thể dùng những đường khép kín có dạng khác để bố trí biểu đồ Venn nhiều tập. Tuy nhiên, khi số tập lớn, bảng mẫu bit hoặc công thức logic thường dễ đối chiếu hơn một hình nhiều đường đan nhau.

Mỗi hàng của bảng có thể dùng vectơ:

$$
(b_1,b_2,\ldots,b_n)\in\{0,1\}^n,
$$

trong đó $b_i=1$ nghĩa là phần tử thuộc tập thứ $i$. Cách biểu diễn này giữ rõ toàn bộ các mẫu điều kiện mà không phụ thuộc khả năng vẽ bằng đường tròn.

## 11. Ứng dụng: tìm vùng mà một bộ lọc chọn nhầm

Giả sử:

- $A$: tài khoản đang hoạt động.
- $B$: tài khoản đang dùng thử.
- $C$: tài khoản bị chặn.

Yêu cầu là lấy tài khoản đang hoạt động hoặc đang dùng thử, rồi loại mọi tài khoản bị chặn:

$$
Correct=(A\cup B)\setminus C.
$$

Một biểu thức dễ viết nhầm là:

$$
Wrong=A\cup(B\setminus C).
$$

Theo sơ đồ ba tập:

- `Correct` lấy vùng 1, 2, 4.
- `Wrong` còn lấy cả vùng 5, 7, vì toàn bộ $A$ được đưa vào bất kể có thuộc $C$ hay không.

Phần chọn thêm chính là:

$$
A\cap C.
$$

Một phản ví dụ cụ thể là tài khoản $u$ đang hoạt động, bị chặn và không dùng thử:

$$
u\in A,\qquad u\notin B,\qquad u\in C.
$$

Biểu thức đúng loại $u$, còn biểu thức sai vẫn lấy $u$.

### Phản ví dụ phải phù hợp giả thiết

Nếu mô hình hệ thống có ràng buộc $A\cap C=\varnothing$, vùng chọn thêm không có phần tử. Trong phạm vi giả thiết đó, hai biểu thức cho cùng kết quả.

Vì vậy, hình giúp xác định mẫu có thể gây khác biệt, nhưng để bác bỏ một kết luận trong hệ thống cụ thể, mẫu đó phải được phép xảy ra theo các giả thiết của hệ thống.

## 12. Từ hình minh họa đến chứng minh

Một quy trình hữu ích gồm:

1. Ghi rõ tập vũ trụ và các tập.
2. Viết điều kiện thuộc từng tập bằng vị từ.
3. Dùng sơ đồ để xác định vùng mà mỗi biểu thức chọn.
4. Kiểm tra có vùng điều kiện nào bị bỏ sót hoặc thêm sai.
5. Viết lại kết quả bằng tương đương logic, hai chiều bao hàm hoặc bảng mẫu đầy đủ.
6. Nếu dùng số lượng, gắn số liệu rõ ràng thay vì suy từ diện tích.

Một hình có thể là thành phần của lập luận chặt chẽ khi các vùng và quy tắc của nó được giải thích đầy đủ. Điều cần tránh là kết luận chỉ từ cảm giác “trông giống nhau” hoặc từ một trường hợp hình học cụ thể chưa bao phủ mọi quan hệ tập hợp.

Ví dụ, vẽ hai tập rời nhau rồi kiểm tra một đẳng thức có thể che khuất lỗi chỉ xuất hiện ở vùng giao. Vẽ một tập nằm trong tập khác cũng có thể làm một biểu thức sai tổng quát trông như đúng.

Bố trí hình phải phù hợp với phạm vi kết luận: minh họa một trường hợp riêng hay phân tích mọi mẫu thuộc tập.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Thấy vùng giao được vẽ rồi kết luận có phần tử chung | Miền điều kiện có thể rỗng | Dùng dữ liệu hoặc giả thiết tồn tại |
| Lấy diện tích làm số phần tử | Hình có thể không theo tỉ lệ | Gắn số đếm vào vùng và dùng quy tắc đếm |
| Bỏ phần ngoài mọi đường | Quên phần tử của $U$ không thuộc tập nào | Giữ tập vũ trụ khi xét phần bù |
| Hiểu $A\cap B$ là phần giao không thuộc $C$ | Bỏ sót giao ba tập | Lấy cả vùng 4 và 7 trong sơ đồ ba tập |
| Dùng hình các tập rời nhau để kết luận cho mọi tập | Chưa xét vùng giao có thể có | Dùng bố trí tổng quát hoặc lập luận theo phần tử |
| Tô màu mà không nói ý nghĩa | Có thể nhầm vùng chọn với vùng rỗng | Nêu quy ước ngay cạnh sơ đồ |
| Vẽ bốn đường tròn rồi cho rằng có đủ mọi mẫu | Thiếu miền cho một số tổ hợp | Kiểm tra đủ 16 mẫu hoặc dùng bảng bit |
| Đặt một phản ví dụ vào vùng bị giả thiết cấm | Phản ví dụ không thuộc phạm vi bài toán | Đối chiếu mọi điều kiện chung |

## 14. Bài tập tự kiểm tra

### Bài 1: Đọc vùng trong sơ đồ hai tập

Dùng cách đánh số của sơ đồ hai tập, biểu thức $(A\cap B)^c$ gồm những vùng nào?

**Gợi ý đáp án:** vùng 1, 3 và 4. Chỉ loại vùng 2 là phần thuộc cả hai tập.

### Bài 2: Vùng giao có thể rỗng

Cho $U=\{1,2,3,4\}$, $A=\{1,2\}$, $B=\{3,4\}$. Nếu dùng một hình Venn có hai đường tròn giao nhau, vùng giao có buộc phải chứa một phần tử không?

**Gợi ý đáp án:** không. Dữ liệu cho $A\cap B=\varnothing$. Hình tổng quát chỉ dành một miền cho mẫu thuộc cả hai tập; mẫu đó không xuất hiện trong trường hợp này.

### Bài 3: Giao hai tập trong hình ba tập

Vùng 4 của sơ đồ ba tập có bằng toàn bộ $A\cap B$ không?

**Gợi ý đáp án:** không. Vùng 4 là $A\cap B\cap C^c$. Toàn bộ $A\cap B$ còn chứa vùng 7 là giao cả ba tập.

### Bài 4: Diện tích và số lượng

Hai hình tròn biểu diễn $A,B$ có cùng bán kính. Có thể suy ra $|A|=|B|$ không?

**Gợi ý đáp án:** không nếu chưa có quy tắc diện tích biểu diễn số lượng. Trong sơ đồ tập hợp thông thường, bán kính chỉ phục vụ minh họa.

### Bài 5: Tìm phản ví dụ cho một biểu thức

Muốn phân biệt $(A\cup B)\setminus C$ với $A\cup(B\setminus C)$, cần xét mẫu phần tử nào?

**Gợi ý đáp án:** phần tử thuộc $A\cap C$, vì biểu thức thứ nhất loại nó còn biểu thức thứ hai vẫn lấy qua nhánh $A$. Có thể chọn mẫu cụ thể $x\in A$, $x\in C$, $x\notin B$, miễn không bị giả thiết chung cấm.

## 15. Cách dùng trực quan chính xác

Biểu đồ Venn đặc biệt hữu ích để tìm điều kiện thành viên, kiểm tra phạm vi phép hiệu và phần bù, hoặc chỉ ra nơi hai biểu thức có thể khác nhau. Để đưa ra kết luận toán học, cần giữ rõ tập vũ trụ, ý nghĩa từng vùng, khả năng vùng rỗng và các giả thiết của bài toán.

Khi hình được nối với điều kiện logic của một phần tử tùy ý, trực quan trở thành công cụ dẫn đường cho lập luận. Khi số tập lớn hoặc cần bằng chứng tổng quát, bảng mẫu thành viên và phép biến đổi theo phần tử giúp bảo đảm những điều hình vẽ một mình chưa thể hiện đầy đủ.