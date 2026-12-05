# Đồng cấu, đẳng cấu và bảo toàn cấu trúc

Hai hệ thống có thể dùng những phần tử và cách biểu diễn rất khác nhau nhưng vẫn thực hiện cùng một phép toán theo cùng một quy luật. Chẳng hạn, số thực dương với phép nhân có thể được liên hệ với số thực với phép cộng thông qua hàm logarit; số nguyên có thể được ánh xạ sang các lớp dư modulo n bằng phép lấy phần dư. Để mô tả chính xác những ánh xạ giữ nguyên quy tắc đại số, ta dùng khái niệm **đồng cấu**. Nếu ánh xạ đó còn ghép từng phần tử của hệ thứ nhất với đúng một phần tử của hệ thứ hai và phủ hết hệ thứ hai, ta có **đẳng cấu**.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, cấu trúc đại số giúp mô hình hóa các phép toán và quy tắc trên tập hợp; đồng cấu và đẳng cấu cho biết khi nào một phép biến đổi bảo toàn những quy tắc ấy. Bài học thuộc chương **Cấu trúc đại số**, tập trung vào định nghĩa đồng cấu, điều kiện bảo toàn phép toán và phần tử đặc biệt, đẳng cấu và ánh xạ ngược, cùng ứng dụng khi thay đổi cách biểu diễn dữ liệu hoặc chứng minh hai mô hình có cùng cấu trúc.

Sau bài học, bạn có thể:

- Nhận diện tập hợp, phép toán và cấu trúc đại số đang được xét.
- Kiểm tra một hàm có phải là đồng cấu bằng cách kiểm tra điều kiện bảo toàn phép toán.
- Suy ra các tính chất về phần tử đơn vị, nghịch đảo, lũy thừa, hạt nhân và ảnh của đồng cấu nhóm.
- Phân biệt đồng cấu, đơn cấu, toàn cấu, đẳng cấu, tự đồng cấu và tự đẳng cấu.
- Chứng minh một song ánh đồng cấu có ánh xạ ngược cũng là đồng cấu.
- Giải thích vì sao các tính chất cấu trúc được bảo toàn qua đẳng cấu.
- Áp dụng các khái niệm này vào số học modulo, biểu diễn dữ liệu và mô hình hóa phép toán trong khoa học máy tính.

## 1. Cấu trúc đại số gồm những gì?

Một cấu trúc đại số cơ bản gồm:

1. Một tập hợp các phần tử.
2. Một hoặc nhiều phép toán được định nghĩa trên tập đó.
3. Có thể có các phần tử đặc biệt như phần tử đơn vị hoặc phần tử không.
4. Các tiên đề quy định phép toán phải tuân theo những quy tắc nào.

Ví dụ:

| Cấu trúc | Tập nền | Phép toán và quy tắc tiêu biểu |
|---|---|---|
| Nửa nhóm | Tập S | Phép toán hai ngôi kết hợp |
| Monoid | Tập M | Phép toán kết hợp và có phần tử đơn vị |
| Nhóm | Tập G | Monoid mà mọi phần tử có nghịch đảo |
| Nhóm abel | Tập G | Nhóm có phép toán giao hoán |
| Vành | Tập R | Phép cộng và nhân, thỏa các tiên đề và tính phân phối |

Khi so sánh hai cấu trúc, ta phải biết phép toán nào được xem là thành phần của cấu trúc. Một ánh xạ có thể bảo toàn phép cộng nhưng không bảo toàn phép nhân; khi đó nó có thể là đồng cấu của nhóm cộng nhưng không phải đồng cấu của vành.

### Ký hiệu hai cấu trúc

Giả sử cấu trúc thứ nhất có tập nền A và phép toán `⋆`; cấu trúc thứ hai có tập nền B và phép toán `◇`. Ta viết:

\[
(A,\star),\qquad(B,\diamond).
\]

Nếu hai cấu trúc có nhiều phép toán, ta cần ghi rõ phép toán tương ứng nào phải được bảo toàn. Với nhóm, thường viết:

\[
(G,\cdot,e_G),\qquad(H,\circ,e_H),
\]

trong đó `e_G` và `e_H` là phần tử đơn vị của hai nhóm.

## 2. Đồng cấu là gì?

Cho hai cấu trúc có cùng loại phép toán hai ngôi:

\[
(A,\star),\qquad(B,\diamond).
\]

Một hàm `h:A→B` là **đồng cấu** (homomorphism) nếu với mọi `x,y∈A`:

\[
\boxed{h(x\star y)=h(x)\diamond h(y).}
\]

Điều kiện này nói rằng thực hiện phép toán trước rồi ánh xạ cho cùng kết quả với ánh xạ từng đầu vào trước rồi thực hiện phép toán tương ứng ở cấu trúc đích.

Ta có thể hình dung sơ đồ giao hoán:

```mermaid
flowchart TD
    A[x, y thuộc A] --> B[Thực hiện ⋆]
    A --> C[Ánh xạ h từng phần tử]
    B --> D[h(x ⋆ y)]
    C --> E[h(x), h(y) thuộc B]
    E --> F[Thực hiện ◇]
    F --> G[h(x) ◇ h(y)]
    D --> H[Hai kết quả bằng nhau]
    G --> H
```

Nếu cấu trúc có phần tử hằng, đồng cấu cũng phải bảo toàn các phần tử hằng theo định nghĩa của loại cấu trúc đang xét. Ví dụ, với monoid, ta yêu cầu:

\[
h(e_A)=e_B.
\]

Với vành có đơn vị, bài học này dùng quy ước đồng cấu vành phải bảo toàn cả 0 và 1:

\[
h(0_A)=0_B,\qquad h(1_A)=1_B.
\]

Một số tài liệu dùng quy ước khác đối với đồng cấu vành không nhất thiết bảo toàn 1; khi đọc hoặc xây dựng định nghĩa, cần nêu rõ quy ước.

### Ví dụ 1: nhân đôi là đồng cấu nhóm cộng

Xét hàm:

\[
h:(\mathbb Z,+)\to(2\mathbb Z,+),\qquad h(n)=2n.
\]

Với mọi số nguyên a,b:

\[
h(a+b)=2(a+b)=2a+2b=h(a)+h(b).
\]

Vậy h bảo toàn phép cộng và là đồng cấu nhóm. Tập đích `2ℤ` là tập các số nguyên chẵn.

### Ví dụ 2: phép lấy phần dư là đồng cấu cộng

Với số nguyên dương n, xét:

\[
\pi:\mathbb Z\to\mathbb Z_n,\qquad \pi(a)=[a]_n,
\]

trong đó `[a]ₙ` là lớp dư của a modulo n. Ta có:

\[
\pi(a+b)=[a+b]_n=[a]_n+[b]_n.
\]

Do đó phép lấy phần dư bảo toàn phép cộng. Đây là đồng cấu từ nhóm cộng số nguyên sang nhóm cộng các lớp dư modulo n.

## 3. Đồng cấu nhóm bảo toàn những gì?

Với hai nhóm `(G,·,e_G)` và `(H,∘,e_H)`, hàm `h:G→H` là đồng cấu nhóm nếu:

\[
\forall x,y\in G,\quad h(x\cdot y)=h(x)\circ h(y).
\]

Từ điều kiện này, ta có thể suy ra h bảo toàn phần tử đơn vị, nghịch đảo và lũy thừa.

### Bảo toàn phần tử đơn vị

Vì:

\[
h(e_G)=h(e_G\cdot e_G)=h(e_G)\circ h(e_G),
\]

nhân hai vế trong nhóm H với nghịch đảo của `h(e_G)` cho thấy:

\[
\boxed{h(e_G)=e_H.}
\]

### Bảo toàn nghịch đảo

Ta có `x·x⁻¹=e_G`. Áp dụng h:

\[
h(x)\circ h(x^{-1})=h(e_G)=e_H.
\]

Vì nghịch đảo trong nhóm là duy nhất:

\[
\boxed{h(x^{-1})=h(x)^{-1}.}
\]

### Bảo toàn lũy thừa

Với số nguyên k:

\[
\boxed{h(x^k)=h(x)^k.}
\]

Với `k≥0`, kết quả được chứng minh bằng quy nạp theo k; với k âm, dùng tính chất bảo toàn nghịch đảo.

Các kết quả trên là hệ quả của định nghĩa đồng cấu nhóm. Khi kiểm tra một ánh xạ, chỉ cần chứng minh điều kiện bảo toàn phép toán; không cần kiểm tra lại từng hệ quả nếu các giả thiết về nhóm đã được xác nhận.

## 4. Ví dụ đồng cấu nhưng không phải đẳng cấu

Đồng cấu không bắt buộc là đơn ánh hoặc toàn ánh. Xét phép lấy phần dư:

\[
\pi:\mathbb Z\to\mathbb Z_n,\qquad \pi(a)=[a]_n,
\]

với `n≥2`.

- **Bảo toàn phép cộng:** `[a+b]ₙ=[a]ₙ+[b]ₙ`.
- **Toàn ánh:** mọi lớp dư `[r]ₙ` đều là ảnh của số nguyên r.
- **Không đơn ánh:** `π(0)=[0]ₙ=π(n)` dù `0≠n`.

Do đó π là đồng cấu toàn ánh nhưng không đơn ánh, nên không phải đẳng cấu.

Ví dụ này cho thấy đồng cấu có thể gộp nhiều phần tử của cấu trúc ban đầu vào cùng một phần tử của cấu trúc đích. Những khác biệt bị gộp lại là thông tin không còn phân biệt được sau ánh xạ.

## 5. Hạt nhân và ảnh của đồng cấu nhóm

Với đồng cấu nhóm `h:G→H`, **hạt nhân** (kernel) và **ảnh** (image) là hai tập quan trọng.

Hạt nhân:

\[
\boxed{\ker h=\{g\in G\mid h(g)=e_H\}.}
\]

Ảnh:

\[
\boxed{\operatorname{im}h=\{h(g)\mid g\in G\}\subseteq H.}
\]

Hạt nhân gồm các phần tử được ánh xạ về đơn vị của nhóm đích. Ảnh gồm tất cả phần tử thực sự được ánh xạ tới.

### Hạt nhân và tính đơn ánh

Đồng cấu nhóm h là đơn ánh khi và chỉ khi:

\[
\boxed{\ker h=\{e_G\}.}
\]

Nếu h đơn ánh và `h(g)=e_H=h(e_G)`, tính đơn ánh buộc `g=e_G`. Ngược lại, nếu hạt nhân chỉ chứa đơn vị và `h(x)=h(y)`, ta có:

\[
h(x\cdot y^{-1})=h(x)\circ h(y)^{-1}=e_H.
\]

Do đó `x·y⁻¹∈ker h`, suy ra `x·y⁻¹=e_G`, nên `x=y`. Vậy h đơn ánh.

### Hạt nhân và ảnh trong phép lấy phần dư

Với `π:ℤ→ℤₙ`:

\[
\ker\pi=\{k\in\mathbb Z\mid[k]_n=[0]_n\}=n\mathbb Z.
\]

Ảnh của π là toàn bộ `ℤₙ`, vì mọi lớp dư đều có đại diện nguyên. Hạt nhân `nℤ` chứa nhiều phần tử khi `n≥2`, nên π không đơn ánh.

### Định lý đẳng cấu thứ nhất cho nhóm

Một kết quả quan trọng nối hạt nhân, ảnh và tập thương là:

\[
\boxed{G/\ker h\cong\operatorname{im}h.}
\]

Nghĩa là khi ta gom các phần tử của G có cùng ảnh qua h thành các lớp, nhóm thương thu được đẳng cấu với ảnh của h. Với phép lấy phần dư:

\[
\mathbb Z/n\mathbb Z\cong\mathbb Z_n.
\]

Kết quả này giải thích chính xác vì sao các lớp số nguyên theo modulo n có thể được xem như một nhóm cộng gồm n phần tử.

## 6. Đẳng cấu là gì?

Một đồng cấu `h:A→B` là **đẳng cấu** (isomorphism) nếu h là song ánh, tức vừa đơn ánh vừa toàn ánh.

\[
\boxed{h\text{ là đẳng cấu}\iff h\text{ là đồng cấu và song ánh}.}
\]

Khi tồn tại một đẳng cấu giữa hai cấu trúc, ta nói hai cấu trúc **đẳng cấu** và viết:

\[
A\cong B.
\]

Đẳng cấu có nghĩa hai cấu trúc có cùng dạng đại số: mỗi phần tử ở cấu trúc này tương ứng với đúng một phần tử ở cấu trúc kia và phép toán được bảo toàn. Hai tập nền không cần có cùng cách biểu diễn hoặc cùng tên phần tử.

### Ví dụ: số nguyên và số nguyên chẵn đẳng cấu như nhóm cộng

Xét:

\[
h:(\mathbb Z,+)\to(2\mathbb Z,+),\qquad h(n)=2n.
\]

Ta đã chứng minh h bảo toàn phép cộng.

- **Đơn ánh:** nếu `h(a)=h(b)`, thì `2a=2b`, suy ra `a=b`.
- **Toàn ánh lên 2ℤ:** lấy một số chẵn tùy ý `m∈2ℤ`. Có số nguyên k sao cho `m=2k`; khi đó `h(k)=m`.

Vậy h là song ánh đồng cấu, nên:

\[
(\mathbb Z,+)\cong(2\mathbb Z,+).
\]

Ánh xạ ngược là `h⁻¹(m)=m/2` với `m∈2ℤ`. Nó cũng bảo toàn phép cộng.

### Ví dụ: số thực với phép cộng và số thực dương với phép nhân

Xét hàm mũ:

\[
\exp:(\mathbb R,+)\to(\mathbb R_{>0},\times),\qquad
\exp(x)=e^x.
\]

Ta có:

\[
\exp(x+y)=e^{x+y}=e^xe^y=\exp(x)\times\exp(y).
\]

Hàm mũ là song ánh từ ℝ lên tập số thực dương; hàm ngược là logarit tự nhiên `ln`. Do đó:

\[
(\mathbb R,+)\cong(\mathbb R_{>0},\times).
\]

Phép cộng trên số thực và phép nhân trên số thực dương là hai phép toán khác nhau, nhưng chúng có cùng cấu trúc nhóm thông qua ánh xạ hàm mũ.

## 7. Vì sao ánh xạ ngược của đẳng cấu cũng bảo toàn cấu trúc?

Giả sử h là song ánh đồng cấu từ `(A,⋆)` đến `(B,◇)`. Ta muốn chứng minh `h⁻¹` cũng là đồng cấu.

Lấy hai phần tử tùy ý `u,v∈B`. Vì h toàn ánh, tồn tại `x,y∈A` sao cho:

\[
u=h(x),\qquad v=h(y).
\]

Do h bảo toàn phép toán:

\[
u\diamond v=h(x)\diamond h(y)=h(x\star y).
\]

Áp dụng h⁻¹ vào hai vế:

\[
h^{-1}(u\diamond v)=x\star y
=h^{-1}(u)\star h^{-1}(v).
\]

Vậy:

\[
\boxed{h^{-1}(u\diamond v)=h^{-1}(u)\star h^{-1}(v).}
\]

Do đó ánh xạ ngược cũng bảo toàn phép toán. Đây là lý do quan hệ đẳng cấu có tính đối xứng: nếu `A≅B` thì `B≅A`.

## 8. Đơn cấu, toàn cấu, đẳng cấu và tự đẳng cấu

Các thuật ngữ sau mô tả những tính chất khác nhau của một đồng cấu:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Đồng cấu (homomorphism) | Bảo toàn các phép toán và hằng theo cấu trúc |
| Đơn cấu (monomorphism) | Trong phạm vi nhóm và cấu trúc đại số quen thuộc, thường chỉ đồng cấu đơn ánh |
| Toàn cấu (epimorphism) | Thường dùng cho đồng cấu toàn ánh trong các bài toán đại số cơ bản; trong lý thuyết phạm trù, khái niệm này rộng hơn |
| Đẳng cấu (isomorphism) | Đồng cấu song ánh |
| Tự đồng cấu (endomorphism) | Đồng cấu từ một cấu trúc vào chính nó |
| Tự đẳng cấu (automorphism) | Đẳng cấu từ một cấu trúc vào chính nó |

Trong bài học nhập môn này, khi nói đồng cấu đơn cấu hoặc toàn cấu, ta dùng nghĩa đơn ánh hoặc toàn ánh tương ứng. Cần chú ý rằng thuật ngữ categorical monomorphism/epimorphism có định nghĩa trừu tượng hơn và không phải lúc nào cũng đồng nhất với đơn ánh/toàn ánh trong mọi phạm trù.

### Đồng cấu đơn ánh chưa chắc là đẳng cấu

Xét:

\[
f:(\mathbb Z,+)\to(\mathbb Z,+),\qquad f(n)=2n.
\]

Hàm này bảo toàn phép cộng và đơn ánh. Nhưng nó không toàn ánh lên ℤ vì không có số nguyên n nào thỏa `2n=1`. Do đó f không phải đẳng cấu từ ℤ lên ℤ.

Nếu thay tập đích thành `2ℤ`, cùng quy tắc `f(n)=2n` lại trở thành đẳng cấu. Kết luận phụ thuộc vào cả hàm và tập đích được khai báo.

### Tự đẳng cấu

Một tự đẳng cấu là cách đổi tên hoặc hoán vị các phần tử mà vẫn giữ nguyên toàn bộ cấu trúc. Ví dụ trên nhóm cộng số nguyên, hàm:

\[
\alpha:\mathbb Z\to\mathbb Z,\qquad \alpha(n)=-n
\]

là tự đẳng cấu vì:

\[
\alpha(a+b)=-(a+b)=(-a)+(-b)=\alpha(a)+\alpha(b),
\]

và α là song ánh. Ánh xạ đồng nhất cũng luôn là một tự đẳng cấu.

## 9. Những tính chất được bảo toàn qua đẳng cấu

Nếu hai nhóm G và H đẳng cấu, các tính chất được diễn đạt chỉ bằng phép toán nhóm và các phần tử liên quan sẽ được bảo toàn qua ánh xạ đẳng cấu.

Ví dụ:

- Phần tử đơn vị được ánh xạ tới phần tử đơn vị.
- Nghịch đảo của một phần tử được ánh xạ tới nghịch đảo tương ứng.
- Phép toán giao hoán được bảo toàn: nếu G abel thì H cũng abel.
- Phần tử có bậc hữu hạn k được ánh xạ tới phần tử có cùng bậc k.
- Tính cyclic được bảo toàn: ảnh của một nhóm cyclic qua đẳng cấu là nhóm cyclic.
- Số phần tử được bảo toàn; nếu một nhóm hữu hạn có n phần tử thì nhóm đẳng cấu với nó cũng có n phần tử.
- Các phương trình đại số có cùng dạng tương ứng với nhau qua ánh xạ đẳng cấu.

### Ví dụ về bậc phần tử

Giả sử h là đẳng cấu nhóm và x có bậc k, nghĩa là k là số nguyên dương nhỏ nhất sao cho `x^k=e_G`. Vì h bảo toàn lũy thừa và đơn vị:

\[
h(x)^k=h(x^k)=h(e_G)=e_H.
\]

Nếu `h(x)^j=e_H` với một j dương nhỏ hơn k, thì:

\[
h(x^j)=e_H=h(e_G).
\]

Do h đơn ánh, `x^j=e_G`, trái với tính nhỏ nhất của k. Vậy h(x) có đúng bậc k.

### Đồng cấu không bảo toàn mọi tính chất theo cách song ánh

Với đồng cấu không đơn ánh, các phần tử khác nhau có thể bị gộp lại. Vì vậy bậc của phần tử có thể giảm khi ánh xạ sang ảnh. Chẳng hạn, phép lấy phần dư modulo n ánh xạ số nguyên n về lớp đơn vị `[0]ₙ`; phần tử n khác 0 trong nhóm cộng ℤ nhưng ảnh của nó là phần tử đơn vị trong `ℤₙ`.

Do đó, khi muốn kết luận một tính chất được bảo toàn hai chiều, thường cần đẳng cấu. Đồng cấu chỉ bảo đảm những quan hệ trực tiếp suy ra từ phép bảo toàn, không tự động giữ mọi thông tin của cấu trúc ban đầu.

## 10. Hợp thành các đồng cấu

Giả sử:

\[
h:A\to B,\qquad g:B\to C
\]

là hai đồng cấu giữa các cấu trúc cùng loại và miền/đối miền tương thích. Khi đó hợp thành `g∘h` cũng là đồng cấu:

\[
\begin{aligned}
(g\circ h)(x\star y)
&=g(h(x\star y))\\
&=g(h(x)\diamond h(y))\\
&=g(h(x))\circ g(h(y))\\
&=(g\circ h)(x)\circ(g\circ h)(y).
\end{aligned}
\]

Nếu h và g đều là đẳng cấu, hợp thành của chúng cũng là đẳng cấu. Ánh xạ đồng nhất là phần tử trung hòa của phép hợp thành; ánh xạ ngược của đẳng cấu là nghịch đảo đối với phép hợp thành.

Các tính chất này cho phép ghép nhiều bước biến đổi mà vẫn giữ cấu trúc đại số. Chúng cũng giải thích vì sao quan hệ đẳng cấu có tính phản xạ, đối xứng và bắc cầu.

## 11. Phân biệt đồng cấu đại số với các ánh xạ khác

Không phải mọi hàm giữa hai tập đều là đồng cấu. Một hàm chỉ trở thành đồng cấu khi bảo toàn đúng các phép toán và hằng đã quy định.

### Hàm cộng một đơn vị không phải đồng cấu nhóm cộng

Xét `f:ℤ→ℤ`, `f(n)=n+1`. Ta có:

\[
f(a+b)=a+b+1,
\]

nhưng:

\[
f(a)+f(b)=(a+1)+(b+1)=a+b+2.
\]

Hai vế không bằng nhau, nên f không bảo toàn phép cộng. Cũng có thể nhận ra ngay `f(0)=1` khác phần tử đơn vị 0 của nhóm cộng.

### Hàm bình phương không phải đồng cấu cộng

Xét `q:ℤ→ℤ`, `q(n)=n²`. Ta có:

\[
q(a+b)=(a+b)^2=a^2+2ab+b^2,
\]

trong khi:

\[
q(a)+q(b)=a^2+b^2.
\]

Hai biểu thức không bằng nhau với mọi a,b; chẳng hạn a=b=1 cho 4 và 2. Vì vậy q không phải đồng cấu của nhóm cộng.

### Bảo toàn phép toán không đồng nghĩa với bảo toàn thứ tự

Đồng cấu nhóm chỉ được yêu cầu bảo toàn phép toán nhóm. Nếu muốn bảo toàn thêm một quan hệ thứ tự, cần nêu rõ điều kiện tương ứng. Ví dụ, với hai tập có thứ tự, một ánh xạ đơn điệu thỏa `x≤y ⇒ h(x)≤h(y)` là ánh xạ bảo toàn thứ tự; để là đẳng cấu thứ tự, thường cần song ánh và bảo toàn/phản ánh quan hệ thứ tự. Không nên tự suy ra tính đơn điệu từ định nghĩa đồng cấu nhóm.

## 12. Ứng dụng trong khoa học máy tính

### Thay đổi biểu diễn mà giữ phép toán

Một hệ thống có thể lưu cùng một cấu trúc theo nhiều cách. Ví dụ, số nguyên chẵn có thể được biểu diễn bằng số nguyên k thông qua hàm `k↦2k`. Ánh xạ này là đẳng cấu giữa `(ℤ,+)` và `(2ℤ,+)`. Ta có thể tính toán trên chỉ số k rồi chuyển kết quả về số chẵn bằng cách nhân 2 mà không làm thay đổi quy tắc cộng.

Điều quan trọng là phép biến đổi phải bảo toàn thao tác mà ứng dụng quan tâm. Nếu hệ thống còn cần phép nhân, cần kiểm tra thêm tính bảo toàn phép nhân; một đẳng cấu nhóm cộng chưa chắc là đẳng cấu vành.

### Số học modulo và biểu diễn trạng thái

Phép lấy phần dư:

\[
\pi:\mathbb Z\to\mathbb Z_n
\]

bảo toàn phép cộng và phép nhân:

\[
\pi(a+b)=\pi(a)+\pi(b),
\]

\[
\pi(ab)=\pi(a)\pi(b).
\]

Vì vậy, đây là đồng cấu vành theo quy ước bảo toàn đơn vị. Nó cho phép thay một số nguyên bằng lớp dư khi các phép tính đang xét chỉ phụ thuộc vào giá trị modulo n. Tuy nhiên, ánh xạ này không đơn ánh: các số có cùng số dư bị gộp vào một lớp.

### Tính đúng đắn của phép biến đổi dữ liệu

Giả sử một chương trình chuyển đối tượng từ biểu diễn A sang biểu diễn B bằng hàm h. Nếu một thao tác `⋆` trên A tương ứng với thao tác `◇` trên B, điều kiện:

\[
h(x\star y)=h(x)\diamond h(y)
\]

cho biết chuyển đổi có thể được thực hiện trước hoặc sau thao tác mà vẫn cho kết quả tương ứng. Đây là một cách hình thức hóa tính nhất quán giữa hai biểu diễn.

Ví dụ, nếu dữ liệu được mã hóa thành số nguyên chẵn bằng `h(n)=2n`, phép cộng có thể thực hiện trên dữ liệu đã mã hóa:

\[
h(a+b)=h(a)+h(b).
\]

Nếu chuyển đổi không bảo toàn phép toán, việc thay biểu diễn có thể làm thay đổi kết quả tính toán.

### Tương đương các mô hình và kiểm thử

Nếu hai mô hình đại số đẳng cấu, ta có thể chuyển các đầu vào, phép toán và kết quả giữa hai mô hình qua song ánh bảo toàn cấu trúc. Điều này hữu ích khi:

- Kiểm thử một cài đặt bằng một mô hình tham chiếu dễ hiểu hơn.
- Chọn biểu diễn dữ liệu phù hợp hơn cho tính toán.
- Chứng minh hai cách biểu diễn của cùng một đối tượng có cùng hành vi đại số.
- Giảm bài toán về một cấu trúc đã biết mà không làm mất tính chất đang nghiên cứu.

Đẳng cấu chỉ bảo đảm các tính chất được mô tả bởi cấu trúc đã khai báo. Nếu chương trình phụ thuộc thêm vào thứ tự bộ nhớ, thời gian chạy, trạng thái ngoại vi hoặc một quan hệ không được đưa vào cấu trúc, đẳng cấu đại số không tự động bảo đảm các yếu tố đó tương đương.

## 13. Quy trình kiểm tra đồng cấu và đẳng cấu

Khi được cho hai cấu trúc và một ánh xạ h, hãy thực hiện:

1. **Xác định cấu trúc:** ghi tập nền, phép toán, phần tử đơn vị và các hằng cần bảo toàn.
2. **Kiểm tra miền và đối miền:** bảo đảm h nhận mọi phần tử của cấu trúc nguồn và trả về phần tử hợp lệ trong cấu trúc đích.
3. **Kiểm tra phép toán:** lấy các phần tử tùy ý x,y và chứng minh `h(x⋆y)=h(x)◇h(y)`.
4. **Kiểm tra hằng:** nếu cấu trúc có đơn vị hoặc phần tử hằng, kiểm tra h ánh xạ chúng đúng theo định nghĩa.
5. **Kiểm tra đơn ánh:** giả sử `h(x)=h(y)` và suy ra `x=y`, hoặc dùng hạt nhân nếu là đồng cấu nhóm.
6. **Kiểm tra toàn ánh:** lấy phần tử tùy ý ở tập đích và tìm một tiền ảnh.
7. **Kết luận:** đồng cấu nếu bảo toàn cấu trúc; đẳng cấu nếu thêm song ánh.
8. **Kiểm tra ánh xạ ngược:** nếu h là đẳng cấu, xác định `h⁻¹` và có thể xác nhận nó cũng bảo toàn phép toán.

| Câu hỏi | Ý nghĩa |
|---|---|
| Có bảo toàn phép toán không? | Xác định đồng cấu |
| Có bảo toàn phần tử hằng/đơn vị không? | Kiểm tra đúng loại cấu trúc |
| Có đơn ánh không? | Không gộp hai phần tử nguồn khác nhau |
| Có toàn ánh không? | Không bỏ sót phần tử đích |
| Vừa đồng cấu vừa song ánh? | Đẳng cấu |

## 14. Bài tập tự kiểm tra

**Bài 1 – Kiểm tra đồng cấu.** Cho `h:ℤ→ℤ`, `h(n)=3n`. Chứng minh h là đồng cấu nhóm cộng. Hàm có đơn ánh và toàn ánh không nếu tập đích vẫn là ℤ?

**Bài 2 – Phép lấy phần dư.** Cho `π:ℤ→ℤ₅`, `π(n)=[n]₅`. Chứng minh π bảo toàn phép cộng, xác định hạt nhân và ảnh, rồi kết luận π có phải đẳng cấu không.

**Bài 3 – Hạt nhân.** Cho đồng cấu nhóm `h:G→H`. Chứng minh h đơn ánh khi và chỉ khi `ker h={e_G}`.

**Bài 4 – Đẳng cấu.** Chứng minh hàm `h:ℤ→2ℤ`, `h(n)=2n` là đẳng cấu nhóm cộng bằng cách kiểm tra bảo toàn phép cộng, đơn ánh và toàn ánh.

**Bài 5 – Hàm mũ.** Chứng minh `exp:(ℝ,+)→(ℝ_{>0},×)` là đẳng cấu. Viết ánh xạ ngược và xác nhận ánh xạ ngược bảo toàn phép toán.

**Bài 6 – Phản ví dụ.** Cho `f:ℤ→ℤ`, `f(n)=n+1`. Tìm một cặp đầu vào cho thấy f không bảo toàn phép cộng. Có thể dùng phần tử đơn vị để bác bỏ nhanh hơn không?

**Bài 7 – Bậc phần tử.** Chứng minh một đẳng cấu nhóm bảo toàn bậc của mọi phần tử có bậc hữu hạn.

**Bài 8 – Đồng cấu và thứ tự.** Cho một đồng cấu nhóm giữa hai nhóm có thêm quan hệ thứ tự. Giải thích vì sao chỉ từ định nghĩa đồng cấu nhóm không thể kết luận ánh xạ bảo toàn thứ tự.

**Bài tập tổng hợp:** Một hệ thống biểu diễn mỗi số nguyên n bằng số chẵn `2n`. Hệ thống muốn thay phép cộng trên số nguyên bằng phép cộng trực tiếp trên biểu diễn đã mã hóa. Hãy xác định hai cấu trúc, định nghĩa ánh xạ mã hóa, chứng minh điều kiện đồng cấu, kiểm tra tính song ánh lên tập số chẵn và viết hàm giải mã. Sau đó giải thích điều gì thay đổi nếu tập đích là toàn bộ số nguyên thay vì chỉ các số chẵn.

Đồng cấu diễn tả một ánh xạ giữ nguyên các phép toán và hằng đã xác định; đẳng cấu là đồng cấu song ánh, nên hai cấu trúc có thể chuyển đổi qua lại mà không mất thông tin đại số. Khi kiểm tra một ánh xạ, hãy xác định rõ loại cấu trúc trước, chứng minh bảo toàn phép toán, rồi kiểm tra riêng tính đơn ánh và toàn ánh để kết luận có đẳng cấu hay không.
