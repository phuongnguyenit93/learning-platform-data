# Quy hoạch tuyến tính và hình học miền đa diện

Trong quy hoạch tuyến tính, mục tiêu và các ràng buộc đều có cấu trúc tuyến tính hoặc affine. Miền khả thi là giao của các nửa không gian và siêu phẳng, tạo thành một miền đa diện.

Cấu trúc đó cho phép kết nối tối ưu hóa với hình học: các mặt phẳng mức của mục tiêu dịch chuyển tới một mặt đỡ của miền, và trong những điều kiện thích hợp có thể chọn một đỉnh làm nghiệm tối ưu. Tuy nhiên, không phải mọi miền đa diện đều bị chặn, không phải mọi miền đều có đỉnh, và không phải mọi nghiệm tối ưu đều là đỉnh.

Bài học xây dựng mô hình quy hoạch tuyến tính, giải thích mặt, đỉnh và nghiệm cơ sở, rồi dùng một ví dụ để minh họa nghiệm tối ưu, nhiều nghiệm và chứng nhận bằng cận tuyến tính.

## 1. Một mô hình quy hoạch tuyến tính

Một dạng thường gặp là:

\[
\boxed{\begin{aligned}
\max_{\mathbf x\in\mathbb R^n}\quad
&\mathbf c^T\mathbf x,\\
\text{với}\quad&A\mathbf x\le\mathbf b,\\
&\mathbf x\ge0.
\end{aligned}}
\]

Trong đó:

| Ký hiệu | Vai trò |
|---|---|
| \(\mathbf x\) | Biến quyết định |
| \(\mathbf c\) | Hệ số đánh giá đóng góp vào mục tiêu |
| \(A\) | Hệ số sử dụng tài nguyên hoặc mô tả điều kiện |
| \(\mathbf b\) | Các giới hạn tương ứng |

Một mục tiêu affine \(\mathbf c^T\mathbf x+d\) có cùng điểm tối ưu với \(\mathbf c^T\mathbf x\); hằng số chỉ dịch giá trị tối ưu.

Các dạng có đẳng thức, biến tự do hoặc bất đẳng thức chiều ngược vẫn là quy hoạch tuyến tính nếu các biểu thức giữ tính affine. Tối thiểu hóa có thể đổi thành tối đa hóa mục tiêu đối dấu.

Tích như \(x_1x_2\), bình phương \(x_1^2\) hoặc hệ số phụ thuộc biến không thuộc dạng tuyến tính trực tiếp. Một số biểu thức có cấu trúc đặc biệt có thể được mô hình hóa lại bằng biến phụ và ràng buộc tuyến tính, nhưng cần chứng minh tính tương đương.

## 2. Nửa không gian, siêu phẳng và miền đa diện

Một bất đẳng thức:

\[
\mathbf a^T\mathbf x\le b
\]

xác định một nửa không gian đóng. Biên của nó là siêu phẳng \(\mathbf a^T\mathbf x=b\), khi \(\mathbf a\ne0\).

Trong hai chiều, biên là một đường thẳng; trong ba chiều, đó là một mặt phẳng.

Một **miền đa diện** được xác định bằng giao hữu hạn các nửa không gian đóng:

\[
\boxed{P=\{\mathbf x:A\mathbf x\le\mathbf b\}.}
\]

Đẳng thức có thể được viết thành hai bất đẳng thức đối nhau, nên cũng nằm trong mô tả này.

Miền đa diện có thể:

- Rỗng hoặc không rỗng.
- Bị chặn hoặc không bị chặn.
- Có số chiều bằng không gian xung quanh hoặc nằm trong một không gian affine thấp chiều hơn.

Một miền đa diện bị chặn được gọi là **polytope**. Trong hai chiều, các ví dụ quen thuộc là đa giác lồi; một đoạn thẳng hay một điểm cũng là những trường hợp thấp chiều.

Không dùng từ đa diện như thể nó tự bảo đảm một khối hữu hạn kín theo trực giác hình vẽ ba chiều. Nửa mặt phẳng \(x\ge0\) cũng là một miền đa diện và không bị chặn.

### 2.1. Vì sao miền đa diện lồi?

Nếu \(\mathbf x,\mathbf y\in P\), với \(0\le t\le1\):

\[
A((1-t)\mathbf x+t\mathbf y)
=(1-t)A\mathbf x+tA\mathbf y
\le\mathbf b.
\]

Toàn bộ đoạn nối hai điểm khả thi vẫn khả thi. Do đó quy hoạch tuyến tính liên tục là một lớp bài toán lồi, dù các hệ số mục tiêu có dấu tùy ý.

## 3. Đỉnh là điểm không thể pha trộn từ hai điểm khác

Một điểm \(\mathbf v\in P\) là **đỉnh**, hay điểm cực biên, nếu không thể viết:

\[
\mathbf v=(1-t)\mathbf y+t\mathbf z,
\qquad0<t<1,
\]

với hai điểm phân biệt \(\mathbf y,\mathbf z\in P\).

Ở một điểm nằm giữa cạnh, có thể di chuyển một chút theo cả hai chiều của cạnh và viết nó thành trung bình hai điểm khác. Một đỉnh thì không có khả năng đó trong miền.

Định nghĩa không dựa vào hình vẽ và áp dụng được trong nhiều chiều hoặc miền thấp chiều.

### 3.1. Ràng buộc hoạt động tại điểm

Với hàng \(\mathbf a_i^T\mathbf x\le b_i\), ràng buộc hoạt động tại \(\mathbf x\) nếu:

\[
\mathbf a_i^T\mathbf x=b_i.
\]

Nếu \(P\subseteq\mathbb R^n\), một điểm khả thi là đỉnh đúng khi các vectơ pháp tuyến của những ràng buộc hoạt động sinh đủ \(\mathbb R^n\), tức ma trận gồm các hàng hoạt động có hạng \(n\).

Nếu mô hình giữ đẳng thức riêng, các hàng đẳng thức cũng tham gia điều kiện hạng cùng các bất đẳng thức hoạt động.

### 3.2. Đếm số ràng buộc chưa đủ

Cần đủ các điều kiện **độc lập tuyến tính**, không chỉ đủ số dòng viết ra. Hai ràng buộc trùng hoặc là bội nhau không chặn được thêm một hướng mới.

Nếu hạng của các hàng hoạt động nhỏ hơn \(n\), tồn tại \(\mathbf d\ne0\) vuông góc với mọi hàng đó. Với bước đủ nhỏ, cả \(\mathbf x+\varepsilon\mathbf d\) và \(\mathbf x-\varepsilon\mathbf d\) vẫn thỏa các bất đẳng thức còn dư, nên \(\mathbf x\) không là đỉnh.

Nếu các hàng hoạt động có hạng \(n\), hai điểm khả thi pha trộn thành \(\mathbf x\) buộc cùng thỏa các đẳng thức hoạt động. Hạng đầy đủ khiến chúng phải trùng nhau và trùng \(\mathbf x\).

## 4. Mặt, cạnh và mặt tối ưu

Một siêu phẳng đỡ của \(P\) là siêu phẳng:

\[
\mathbf a^T\mathbf x=\beta
\]

chạm miền, trong khi toàn bộ \(P\) nằm về một phía, chẳng hạn \(\mathbf a^T\mathbf x\le\beta\).

Phần giao của siêu phẳng đỡ với miền là một **mặt**. Các trường hợp thường gặp:

- Mặt số chiều 0 là một đỉnh.
- Mặt số chiều 1 là một cạnh.
- Với miền đầy chiều trong \(\mathbb R^n\), mặt số chiều \(n-1\) là một mặt biên lớn, thường gọi là facet.

Giả sử bài tối đa hóa \(\mathbf c^T\mathbf x\) có giá trị tối ưu hữu hạn được đạt là \(z_*\). Khi đó:

\[
\boxed{F_*=
\{\mathbf x\in P:\mathbf c^T\mathbf x=z_*\}}
\]

là một mặt tối ưu. Nó có thể là một đỉnh, một cạnh, một mặt cao chiều hoặc toàn bộ miền nếu mục tiêu không đổi trên miền.

Do đó nhiều nghiệm tối ưu không là một hiện tượng bất thường: mục tiêu có thể song song với một mặt của miền khả thi.

## 5. Hình học của hàm mục tiêu tuyến tính

Các tập mức:

\[
\mathbf c^T\mathbf x=k
\]

là những siêu phẳng song song khi \(\mathbf c\ne0\). Tối đa hóa tương ứng với dịch siêu phẳng theo chiều tăng \(k\) cho tới vị trí đỡ cuối cùng còn chạm miền, nếu có một giá trị hữu hạn được đạt.

Ở hai chiều, ta có thể vẽ các đường mục tiêu song song và quan sát lần tiếp xúc cuối. Tuy nhiên, kết luận tối ưu cần dựa vào miền đúng và một lập luận hoặc chứng nhận chính xác, không chỉ một hình có độ phân giải hữu hạn.

Vì mục tiêu tuyến tính, trên đoạn nối hai điểm:

\[
\mathbf c^T((1-t)\mathbf x+t\mathbf y)
=(1-t)\mathbf c^T\mathbf x+t\mathbf c^T\mathbf y.
\]

Không có độ cong của mục tiêu dọc đoạn. Phần hình học khó nằm ở tập các hướng và điểm được phép bởi ràng buộc.

## 6. Khi nào có thể chọn một đỉnh tối ưu?

Với một polytope không rỗng, mục tiêu tuyến tính đạt tối ưu vì miền compact. Hơn nữa, có thể chọn ít nhất một đỉnh làm nghiệm tối ưu.

Một cách hiểu là mọi điểm của polytope là tổ hợp lồi của hữu hạn đỉnh:

\[
\mathbf x=\sum_i\alpha_i\mathbf v_i,
\qquad\alpha_i\ge0,
\qquad\sum_i\alpha_i=1.
\]

Do đó:

\[
\mathbf c^T\mathbf x
=\sum_i\alpha_i\mathbf c^T\mathbf v_i
\le\max_i\mathbf c^T\mathbf v_i.
\]

Không điểm nào tốt hơn đỉnh tốt nhất.

### 6.1. Phát biểu rộng hơn cần điều kiện về đỉnh

Với một miền đa diện không rỗng, nếu bài quy hoạch tuyến tính có giá trị tối ưu hữu hạn thì giá trị đó được đạt. Nếu miền còn có ít nhất một đỉnh, có thể chọn một đỉnh tối ưu, kể cả khi miền không bị chặn.

Không phải mọi miền đa diện đều có đỉnh. Ví dụ:

\[
P=\{(x,y):x\ge0,\ y\in\mathbb R\},
\qquad\min_P x.
\]

Giá trị tối ưu bằng 0 trên toàn đường \(x=0\). Miền không có đỉnh vì tại mọi điểm có thể đi một chút theo cả hai chiều \(y\).

Vì vậy câu “nghiệm tối ưu của mọi LP luôn nằm ở đỉnh” thiếu điều kiện và còn dùng sai từ “mọi”. Phát biểu đúng trong các mô hình quen thuộc là **tồn tại một đỉnh tối ưu** khi các giả thiết phù hợp thỏa.

### 6.2. Không phải mọi nghiệm tối ưu đều là đỉnh

Nếu cả một cạnh tối ưu, những điểm nằm giữa cạnh cũng tối ưu nhưng không là đỉnh. Việc có thể chọn một nghiệm đỉnh không có nghĩa các nghiệm khác không tồn tại.

Các ràng buộc nghiêm ngặt như \(x<1\) không thuộc dạng miền đa diện đóng thông thường đang xét; chúng có thể làm mất tính đạt giá trị, nên không bỏ điều kiện đóng khi dùng kết luận về LP.

## 7. Ví dụ hai tài nguyên và hai loại khối lượng công việc

Chọn hai lượng xử lý liên tục \(x,y\ge0\). Mỗi đơn vị của hai loại dùng tài nguyên theo các hệ số khác nhau, với hai ngân sách bằng 4. Bài toán là:

\[
\begin{aligned}
\max\quad&3x+2y,\\
\text{với}\quad&2x+y\le4,\\
&x+2y\le4,\\
&x,y\ge0.
\end{aligned}
\]

Mục tiêu là một điểm số có trọng số. Mô hình giả sử khối lượng có thể chia liên tục và các đóng góp tài nguyên có tính cộng tuyến tính.

### 7.1. Tìm các đỉnh khả thi

Các giao điểm biên tạo bốn đỉnh:

\[
(0,0),\quad(2,0),\quad(0,2),
\quad(4/3,4/3).
\]

Điểm cuối được tính từ:

\[
2x+y=4,
\qquad x+2y=4.
\]

Một giao điểm của hai đường biên chỉ là ứng viên; luôn phải kiểm tra mọi ràng buộc. Chẳng hạn giao \(x=0\) với \(2x+y=4\) cho \((0,4)\), nhưng điểm đó vi phạm \(x+2y\le4\), nên không là đỉnh khả thi.

### 7.2. So sánh mục tiêu tại các đỉnh

| Đỉnh | \(3x+2y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((2,0)\) | 6 |
| \((0,2)\) | 4 |
| \((4/3,4/3)\) | \(20/3\) |

Miền là polytope, nên việc so các đỉnh cho:

\[
\boxed{(x_*,y_*)=(4/3,4/3),
\qquad z_*=20/3.}
\]

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 340" role="img" aria-labelledby="lp-title lp-desc">
  <title id="lp-title">Miền đa giác và đường mục tiêu đỡ tại đỉnh tối ưu</title>
  <desc id="lp-desc">Miền khả thi có các đỉnh không, không; hai, không; bốn phần ba, bốn phần ba; không, hai. Đường ba x cộng hai y bằng hai mươi phần ba đỡ miền tại đỉnh giao hai ràng buộc tài nguyên.</desc>
  <rect width="480" height="340" fill="#ffffff"/>
  <path d="M70 280L170 280L136.666667 213.333333L70 180Z" fill="#dbeafe" stroke="#334155" stroke-width="1.5"/>
  <path d="M70 80L170 280" stroke="#d97706" stroke-width="2" fill="none"/>
  <path d="M70 180L270 280" stroke="#2563eb" stroke-width="2" fill="none"/>
  <path d="M70 113.333333L181.111111 280" stroke="#059669" stroke-width="2" stroke-dasharray="6 4" fill="none"/>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M40 280H290M70 305V35M285 276L290 280L285 284M66 40L70 35L74 40"/>
  </g>
  <circle cx="136.666667" cy="213.333333" r="4" fill="#dc2626"/>
  <g font-family="sans-serif" font-size="13" fill="#334155">
    <text x="55" y="299">0</text><text x="166" y="299">2</text><text x="53" y="183">2</text><text x="301" y="285">x</text><text x="81" y="35">y</text>
    <text x="90" y="257">Miền khả thi</text><text x="150" y="209" fill="#dc2626">(4/3, 4/3)</text>
    <text x="305" y="98" fill="#d97706">2x + y = 4</text><text x="305" y="130" fill="#2563eb">x + 2y = 4</text>
    <text x="305" y="165" fill="#059669">3x + 2y = 20/3</text>
  </g>
</svg>

Tại nghiệm, hai ràng buộc tài nguyên hoạt động, còn \(x,y>0\). Hai pháp tuyến \((2,1)\), \((1,2)\) độc lập vì định thức bằng 3, nên giao điểm là một đỉnh.

## 8. Một chứng nhận tối ưu không cần dựa vào hình vẽ

Nhân ràng buộc thứ nhất với \(4/3\), ràng buộc thứ hai với \(1/3\), rồi cộng:

\[
\frac43(2x+y)+\frac13(x+2y)
\le\frac43\cdot4+\frac13\cdot4.
\]

Vế trái chính là \(3x+2y\). Vì vậy mọi điểm khả thi thỏa:

\[
\boxed{3x+2y\le\frac{20}{3}.}
\]

Điểm \((4/3,4/3)\) đạt đúng cận đó, nên chắc chắn tối ưu toàn cục. Đây là một chứng nhận đại số độc lập với độ chính xác của hình phác.

### 8.1. Liên hệ với đối ngẫu

Với bài:

\[
\max\{\mathbf c^T\mathbf x:A\mathbf x\le\mathbf b,
\ \mathbf x\ge0\},
\]

nếu tìm được \(\boldsymbol\lambda\ge0\) và:

\[
A^T\boldsymbol\lambda\ge\mathbf c,
\]

thì với mọi \(\mathbf x\) khả thi:

\[
\mathbf c^T\mathbf x
\le\boldsymbol\lambda^TA\mathbf x
\le\boldsymbol\lambda^T\mathbf b.
\]

Điều kiện \(\mathbf x\ge0\) cho phép dùng bất đẳng thức đầu; \(\boldsymbol\lambda\ge0\) cho phép cộng các ràng buộc mà giữ đúng chiều ở bất đẳng thức sau.

Bài tìm cận trên tốt nhất là:

\[
\min\{\mathbf b^T\boldsymbol\lambda:
A^T\boldsymbol\lambda\ge\mathbf c,
\ \boldsymbol\lambda\ge0\}.
\]

Đó là bài đối ngẫu tương ứng. Nếu một phương án khả thi và một cận đối ngẫu có cùng giá trị, phương án đã tối ưu. Với LP có giá trị tối ưu hữu hạn, lý thuyết đối ngẫu mạnh bảo đảm có thể đạt cùng giá trị ở hai phía thích hợp.

Trong ví dụ, \(\boldsymbol\lambda=(4/3,1/3)\) tạo cận khớp \(20/3\).

## 9. Khi cả một cạnh tối ưu

Giữ nguyên miền, nhưng đổi mục tiêu thành:

\[
\max\ 2x+y.
\]

Ràng buộc đầu tiên cho cận trên 4. Mọi điểm khả thi trên:

\[
2x+y=4
\]

đều đạt cận. Phần đó là đoạn nối:

\[
(2,0)\quad\text{và}\quad(4/3,4/3).
\]

Vì vậy có vô số nghiệm tối ưu, gồm hai đỉnh và tất cả các tổ hợp lồi giữa chúng.

Ví dụ, trung điểm của hai đỉnh cũng tối ưu nhưng không là đỉnh của miền. Đây là lý do phải nói “có thể chọn một đỉnh tối ưu”, thay vì “mọi nghiệm tối ưu đều là đỉnh”.

Tính duy nhất phụ thuộc hướng mục tiêu so với các mặt. Một mục tiêu hơi đổi hệ số có thể ưu tiên một đầu của cạnh thay vì toàn cạnh, dù miền khả thi không đổi.

## 10. Miền không bị chặn và bài toán không bị chặn là hai điều khác nhau

Cho \(P=\{\mathbf x:A\mathbf x\le\mathbf b\}\). Nếu có điểm khả thi \(\mathbf x_0\) và vectơ \(\mathbf d\) thỏa:

\[
A\mathbf d\le0,
\]

thì:

\[
\mathbf x_0+t\mathbf d\in P
\qquad\text{với mọi }t\ge0.
\]

Vectơ như vậy là một hướng của nón suy thoái, tức một hướng có thể đi mãi mà không rời miền.

Nếu đang tối đa hóa và còn có:

\[
\mathbf c^T\mathbf d>0,
\]

thì mục tiêu tăng vô hạn theo tia đó. Đây là chứng nhận bài toán không bị chặn trên.

Khi các cận không âm được viết riêng, cũng phải bảo đảm hướng không phá chúng; có thể gộp tất cả cận vào ma trận bất đẳng thức để dùng công thức thống nhất.

### Hai ví dụ trên cùng miền

Trên \(x,y\ge0\):

- Tối đa hóa \(x+y\) không bị chặn, chẳng hạn đi theo \((1,0)\).
- Tối đa hóa \(-x-y\) có nghiệm duy nhất \((0,0)\), giá trị 0.

Miền đều không bị chặn, nhưng chỉ một mục tiêu có hướng cải thiện vô hạn.

Một tình trạng khác là không khả thi: không có điểm thỏa các điều kiện, như \(x+y\le1\), \(x+y\ge3\). Khi ấy vấn đề không phải tìm đỉnh tốt nhất mà là miền giao đã rỗng.

## 11. Dạng chuẩn và biến dư

Một dạng chuẩn thường dùng cho lý thuyết nghiệm cơ sở là:

\[
\boxed{\min\ \mathbf c^T\mathbf x,
\qquad A\mathbf x=\mathbf b,
\qquad\mathbf x\ge0.}
\]

Các mô hình tuyến tính có thể được chuyển về dạng này bằng những thao tác có kiểm soát:

| Điều kiện ban đầu | Cách chuyển |
|---|---|
| \(\mathbf a^T\mathbf x\le b\) | Thêm biến dư \(s\ge0\): \(\mathbf a^T\mathbf x+s=b\) |
| \(\mathbf a^T\mathbf x\ge b\) | Trừ một biến \(s\ge0\): \(\mathbf a^T\mathbf x-s=b\) |
| Biến \(x_j\) tự do | Viết \(x_j=x_j^+-x_j^-\), \(x_j^+,x_j^-\ge0\) |
| Tối đa hóa | Đổi dấu mục tiêu nếu cần dạng tối thiểu hóa |

Các biến phụ cũng phải có điều kiện dấu đúng. Nếu bỏ \(s\ge0\), đẳng thức mới không còn tương đương với bất đẳng thức cũ.

Phép tách biến tự do có thể cho nhiều cặp biến mới cùng biểu diễn một giá trị cũ. Điều cần giữ là tập phương án gốc và giá trị mục tiêu tương ứng, không bắt buộc phép biến đổi luôn là một–một.

## 12. Nghiệm cơ sở khả thi và đỉnh

Giả sử \(A\in\mathbb R^{m\times n}\) có hạng hàng đầy đủ \(m\), \(m\le n\), trong dạng \(A\mathbf x=\mathbf b\), \(\mathbf x\ge0\).

Chọn \(m\) cột độc lập tuyến tính tạo ma trận vuông \(A_B\). Đặt các biến không cơ sở bằng 0, rồi giải:

\[
\boxed{A_B\mathbf x_B=\mathbf b.}
\]

Kết quả là một nghiệm cơ sở. Nếu \(\mathbf x_B\ge0\), nó là **nghiệm cơ sở khả thi**.

Trong dạng chuẩn này, các nghiệm cơ sở khả thi tương ứng với các đỉnh của miền khả thi. Đây là liên hệ giữa mô tả đại số bằng một bộ cột độc lập và mô tả hình học bằng điểm cực biên.

### 12.1. Ví dụ với hai biến dư

Đưa ví dụ tài nguyên về đẳng thức:

\[
2x+y+s_1=4,
\]

\[
x+2y+s_2=4,
\qquad x,y,s_1,s_2\ge0.
\]

Ma trận hệ số:

\[
A=\begin{pmatrix}2&1&1&0\\1&2&0&1\end{pmatrix}.
\]

- Chọn cơ sở \(x,y\), đặt \(s_1=s_2=0\), được \(x=y=4/3\).
- Chọn cơ sở \(x,s_2\), đặt \(y=s_1=0\), được \(x=2,s_2=2\).
- Chọn cơ sở \(s_1,s_2\), đặt \(x=y=0\), được \(s_1=s_2=4\).

Ba lựa chọn tạo các đỉnh khả thi tương ứng.

Nếu chọn cơ sở \(x,s_1\), đặt \(y=s_2=0\), hàng thứ hai cho \(x=4\), rồi hàng đầu cho \(s_1=-4\). Đây là nghiệm cơ sở nhưng không khả thi.

Vì vậy không đồng nhất mọi nghiệm của một bộ cột cơ sở với một phương án hợp lệ.

### 12.2. Suy biến và nhiều cơ sở cho một đỉnh

Một nghiệm cơ sở khả thi là suy biến nếu có biến cơ sở bằng 0. Khi đó nhiều bộ cột có thể biểu diễn cùng một điểm đỉnh.

Về hình học, có thể có nhiều ràng buộc hoạt động hơn số chiều cần thiết, hoặc một số ràng buộc dư thừa cùng hoạt động. Điều quan trọng vẫn là hạng độc lập, không chỉ số điều kiện đang bằng dấu bằng.

## 13. Liên hệ với các phương pháp giải

### 13.1. Phương pháp đơn hình

Phương pháp đơn hình tổ chức tìm kiếm qua các cơ sở khả thi, tương ứng với việc di chuyển giữa các đỉnh hoặc giữ cùng đỉnh trong bước suy biến. Một phép đổi cơ sở thường được gọi là pivot.

Từ một cơ sở, thông tin đại số cho biết các hướng thay đổi biến và mức thay đổi mục tiêu. Thuật toán còn cần xử lý việc tìm cơ sở khả thi ban đầu, suy biến, tiêu chí chọn bước và các tình trạng không bị chặn.

Hình ảnh đi từ đỉnh này sang đỉnh khác giúp hiểu thuật toán, nhưng không tự là một phân tích số bước. Muốn đánh giá chi phí cần xét quy tắc cụ thể và kích thước dữ liệu.

### 13.2. Phương pháp điểm trong

Các phương pháp điểm trong dùng những đường đi và hệ phương trình bên trong miền thích hợp thay vì liệt kê lần lượt các đỉnh. Nghiệm tối ưu có thể nằm ở biên, nhưng quá trình tính không bắt buộc chỉ đi trên các cạnh.

Thông tin miền đa diện vẫn quan trọng vì nó quyết định khả thi, các ràng buộc đang gần hoạt động và hình dạng hệ tuyến tính cần giải.

### 13.3. Vì sao không liệt kê mọi giao điểm trong nhiều chiều?

Với nhiều ràng buộc, số bộ \(n\) hàng ứng viên có thể là \(\binom{m}{n}\), trước khi kiểm tra độc lập và khả thi. Liệt kê có thể thích hợp cho một hình hai chiều nhỏ, nhưng tăng rất nhanh khi kích thước lớn.

Đánh giá thuật toán LP còn cần tính kích thước mã hóa của các hệ số, không chỉ số biến hoặc số đỉnh nhìn thấy trong hình. Các phương pháp giải chuyên biệt khai thác cấu trúc tuyến tính thay vì mặc định thử toàn bộ tổ hợp.

## 14. Biến nguyên tạo một bài toán khác

Nếu các lượng \(x,y\) buộc là số nguyên, cần thêm:

\[
x,y\in\mathbb Z.
\]

Tập điểm nguyên khả thi không chứa đầy đủ các đoạn nối hai điểm, nên không còn là miền lồi liên tục của LP gốc. Đó là bài toán quy hoạch nguyên hoặc hỗn hợp nguyên tùy kiểu biến.

Trong ví dụ tài nguyên, nghiệm LP là \((4/3,4/3)\), giá trị \(20/3\), không là lựa chọn nguyên.

Các điểm nguyên tốt nhất cho mục tiêu \(3x+2y\) gồm ứng viên \((2,0)\) với giá trị 6; kiểm tra các điểm nguyên khả thi cho thấy đây là nghiệm nguyên tối ưu.

Làm tròn gần nhất nghiệm LP thành \((1,1)\) cho giá trị 5, bỏ lỡ nghiệm nguyên tốt hơn. Làm tròn lên \((2,2)\) còn vi phạm tài nguyên.

Vì bỏ điều kiện nguyên làm miền lớn hơn, giá trị LP tối đa là một cận trên cho bài nguyên tương ứng. Nhưng có được cận không đồng nghĩa đã tìm được một phương án nguyên đạt nó.

Một số lớp mô hình có cấu trúc bảo đảm nghiệm nguyên từ LP, nhưng tính chất đó phải được xác định và chứng minh; nó không đúng với mọi hệ tuyến tính.

## 15. Mô hình, sai số số học và chứng nhận

Một mô hình LP giả sử các đóng góp được cộng tuyến tính theo hệ số đã cho. Trước khi giải, cần xác nhận biến có thể chia liên tục, hệ số được dùng trên đúng miền và các giới hạn tài nguyên được phát biểu đúng.

Khi có một ứng viên \(\widehat{\mathbf x}\), nên phân biệt:

1. **Khả thi:** thỏa các ràng buộc, cận và kiểu biến.
2. **Giá trị mục tiêu:** được tính theo đúng mô hình gốc.
3. **Chứng nhận tối ưu:** chẳng hạn một cận đối ngẫu khớp hoặc một lập luận hình học đầy đủ.

Trong số dấu phẩy động, nghiệm gần biên có thể có phần dư rất nhỏ. Dung sai khả thi cần được đọc theo thang của dữ liệu; không kết luận các đẳng thức đúng chính xác chỉ từ một số đã làm tròn để hiển thị.

Ngược lại, một chênh lệch nhỏ giữa cận khả thi và cận đối ngẫu có thể cho một mức sai số mục tiêu cụ thể, khi cả hai phía được kiểm tra đúng. Điều đó có căn cứ hơn việc chỉ quan sát mục tiêu không thay đổi qua vài vòng lặp.

Ở ví dụ nhỏ có hệ số hữu tỷ, các giá trị chính xác như \(4/3\), \(20/3\) giúp thấy rõ chứng nhận. Với bài lớn, việc giữ cấu trúc thưa và giải các hệ tuyến tính hiệu quả thường quan trọng hơn vẽ hoặc liệt kê hình học tường minh.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Miền đa diện luôn bị chặn | Nó có thể là nửa không gian, dải hoặc miền có tia vô hạn. |
| Mọi giao điểm của các đường biên là đỉnh khả thi | Phải kiểm tra toàn bộ các ràng buộc. |
| Đủ n ràng buộc hoạt động là đủ cho đỉnh | Cần hạng độc lập của các pháp tuyến bằng n. |
| Mọi LP đều có đỉnh | Miền có đường thẳng vô hạn theo hai chiều có thể không có đỉnh. |
| Mọi nghiệm tối ưu đều là đỉnh | Một cạnh hoặc mặt có thể gồm toàn điểm tối ưu. |
| Có thể chọn đỉnh tối ưu mà không cần điều kiện nào | Cần tính khả thi, tối ưu hữu hạn và điều kiện tồn tại đỉnh phù hợp. |
| Miền không bị chặn nghĩa mục tiêu không bị chặn | Phải có hướng khả thi làm mục tiêu tăng hoặc giảm vô hạn theo chiều bài toán. |
| Mọi nghiệm cơ sở đều khả thi | Các biến cơ sở tính được có thể âm. |
| Biến dư không cần điều kiện dấu | Bỏ điều kiện không âm làm thay đổi bất đẳng thức gốc. |
| Mục tiêu tuyến tính nên nghiệm phải duy nhất | Mục tiêu có thể song song với một mặt. |
| Làm tròn nghiệm LP luôn cho nghiệm nguyên tốt nhất | Có thể mất khả thi hoặc bỏ qua phương án nguyên tốt hơn. |
| Hình vẽ đủ để chứng nhận mọi bài nhiều chiều | Cần lập luận đại số hoặc chứng nhận phù hợp với kích thước bài toán. |

## 17. Bài tập tự kiểm tra

### Bài 1: Nhận diện LP

Bài toán tối đa hóa \(3x+2y\) với \(2x+y\le4\), \(x+2y\le4\), \(x,y\ge0\) có là LP không? Nếu thay mục tiêu bằng \(xy\) thì sao?

**Đối chiếu:** Bài đầu là LP liên tục. Mục tiêu \(xy\) là phi tuyến, nên bài sau không còn là LP ở dạng đó.

### Bài 2: Tìm đỉnh

Liệt kê các đỉnh khả thi của miền ở Bài 1.

**Đối chiếu:** \((0,0),(2,0),(0,2),(4/3,4/3)\). Các giao điểm biên khác phải loại nếu vi phạm một điều kiện còn lại.

### Bài 3: Chứng nhận bằng tổ hợp ràng buộc

Dùng hai ràng buộc tài nguyên để chứng minh \(3x+2y\le20/3\).

**Đối chiếu:** Nhân hàng thứ nhất với \(4/3\), hàng thứ hai với \(1/3\), rồi cộng. Điểm \((4/3,4/3)\) đạt dấu bằng nên tối ưu.

### Bài 4: Nhiều nghiệm

Trên cùng miền, tối đa hóa \(2x+y\). Nghiệm có duy nhất không?

**Đối chiếu:** Không. Toàn bộ đoạn từ \((2,0)\) đến \((4/3,4/3)\) có giá trị 4 và là mặt tối ưu.

### Bài 5: Miền không bị chặn

Trên \(x,y\ge0\), so sánh bài tối đa hóa \(x+y\) với bài tối đa hóa \(-x-y\).

**Đối chiếu:** Bài đầu không bị chặn trên; bài sau có nghiệm \((0,0)\), giá trị 0. Miền không bị chặn không quyết định một mình tình trạng mục tiêu.

### Bài 6: Không có đỉnh

Miền \(P=\{(x,y):x\ge0,y\in\mathbb R\}\) có đỉnh không? Bài tối thiểu hóa x trên miền có nghiệm không?

**Đối chiếu:** Không có đỉnh vì luôn có thể dịch theo cả hai chiều y. Bài vẫn có nghiệm: mọi điểm \((0,y)\) đạt giá trị 0.

### Bài 7: Nghiệm cơ sở chưa chắc khả thi

Với \(2x+y+s_1=4\), \(x+2y+s_2=4\), đặt \(y=s_2=0\). Nghiệm theo cơ sở \(x,s_1\) có khả thi không?

**Đối chiếu:** Hàng thứ hai cho \(x=4\), hàng đầu cho \(s_1=-4\). Không khả thi vì biến dư phải không âm.

### Bài 8: LP và bài nguyên

Nghiệm LP ở Bài 1 là \((4/3,4/3)\). Làm tròn thành \((1,1)\) có giải bài nguyên tối ưu không?

**Đối chiếu:** Không. Giá trị tại \((1,1)\) là 5, trong khi điểm nguyên khả thi \((2,0)\) đạt 6. Giá trị LP \(20/3\) là cận trên cho bài nguyên tối đa, không là một phương án nguyên.

## 18. Những điều cần nắm vững

Quy hoạch tuyến tính tối ưu một hàm tuyến tính trên miền đa diện lồi. Các nửa không gian tạo mặt, cạnh và đỉnh; tại một đỉnh, các ràng buộc hoạt động chặn đủ mọi hướng theo điều kiện hạng.

Một polytope không rỗng có ít nhất một đỉnh tối ưu cho mục tiêu tuyến tính. Với miền không bị chặn, cần phân biệt sự tồn tại đỉnh, sự đạt tối ưu hữu hạn và hướng cải thiện vô hạn. Tập nghiệm tối ưu có thể là cả một mặt, nên không phải mọi nghiệm đều là đỉnh.

Nghiệm cơ sở khả thi nối mô tả hình học với đại số và các thuật toán giải. Các tổ hợp ràng buộc tạo cận đối ngẫu có thể chứng nhận tối ưu toàn cục. Khi thêm điều kiện nguyên, bài toán và tập phương án thay đổi; nghiệm liên tục hoặc một phép làm tròn chưa tự giải quyết được bài toán mới.