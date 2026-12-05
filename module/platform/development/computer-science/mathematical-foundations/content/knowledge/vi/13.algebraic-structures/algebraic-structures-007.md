# Trường hữu hạn và số học trên trường

Trong chương **Cấu trúc đại số**, bài học này giới thiệu trường hữu hạn, cách xây dựng các trường có số phần tử là lũy thừa của một số nguyên tố và cách thực hiện phép cộng, trừ, nhân, chia trong những trường đó. Khác với số học modulo một hợp số, số học trên trường bảo đảm mọi phần tử khác không đều có nghịch đảo nhân. Tính chất này làm cho trường hữu hạn trở thành môi trường phù hợp để giải hệ phương trình tuyến tính, mã hóa và thực hiện nhiều thuật toán đại số.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Trường hữu hạn cung cấp một tập giá trị hữu hạn cùng các phép toán có quy tắc chặt chẽ, được dùng trong đại số tuyến tính, mã sửa lỗi, biểu diễn dữ liệu, mật mã và tính toán chính xác trên máy tính.

Sau bài học, người học có thể:

- Phát biểu các tiên đề cơ bản của một trường và giải thích vai trò của nghịch đảo.
- Xây dựng trường nguyên tố `Fₚ` từ các lớp đồng dư modulo số nguyên tố `p`.
- Giải thích vì sao `ℤ/nℤ` là trường khi và chỉ khi `n` là số nguyên tố.
- Nhận diện đặc trưng của trường hữu hạn và dạng lực lượng `pⁿ`.
- Xây dựng trường mở rộng bằng cách lấy thương vành đa thức theo một đa thức bất khả quy.
- Thực hiện phép cộng, nhân và tìm nghịch đảo trong trường hữu hạn.
- Dùng thuật toán Euclid mở rộng cho đa thức để tìm nghịch đảo nhân.
- Liên hệ trường hữu hạn với mã sửa lỗi, mật mã và tính toán trên dữ liệu nhị phân.

## 1. Trường là gì?

Một **trường** là một tập `F` có hai phép toán cộng `+` và nhân `·`, thỏa mãn các tính chất quen thuộc của số học. Cụ thể:

- `(F,+)` là một nhóm giao hoán: phép cộng kết hợp và giao hoán, có phần tử không `0`, và mỗi `a∈F` có số đối `−a` sao cho `a+(−a)=0`.
- Các phần tử khác không tạo thành một nhóm giao hoán dưới phép nhân: phép nhân kết hợp và giao hoán, có phần tử đơn vị `1≠0`, và mỗi `a≠0` có nghịch đảo `a⁻¹` sao cho `a·a⁻¹=1`.
- Phép nhân phân phối đối với phép cộng:

\[
a(b+c)=ab+ac.
\]

Phép trừ được định nghĩa thông qua số đối; phép chia `a/b` chỉ được định nghĩa khi `b≠0`, bằng `a·b⁻¹`.

Điểm phân biệt quan trọng giữa trường và nhiều cấu trúc đại số khác là **mọi phần tử khác không đều có nghịch đảo nhân**. Trong một vành, điều này không nhất thiết đúng.

Ví dụ quen thuộc là `ℚ`, `ℝ` và `ℂ`. Các tập này đều là trường. Tuy nhiên, chúng có vô hạn phần tử. Bài học tập trung vào trường hữu hạn, tức trường chỉ có hữu hạn phần tử.

## 2. Trường nguyên tố `Fₚ`

Cho `p` là số nguyên tố. Tập các lớp đồng dư modulo `p` được ký hiệu:

\[
\mathbb F_p=\mathbb Z/p\mathbb Z
=\{[0],[1],\ldots,[p-1]\}.
\]

Ta thường viết gọn lớp `[a]` thành `a` khi không gây nhầm lẫn. Các phép toán được thực hiện bằng cách cộng hoặc nhân số nguyên rồi lấy phần dư modulo `p`:

\[
a+b\pmod p,\qquad ab\pmod p.
\]

Vì `p` là số nguyên tố, mọi số `a` với `1≤a≤p−1` đều nguyên tố cùng nhau với `p`. Theo định lý Bézout, tồn tại `u,v∈ℤ` sao cho:

\[
au+pv=1.
\]

Lấy modulo `p`, ta được `au≡1 (mod p)`. Vì vậy mọi lớp khác không đều có nghịch đảo nhân, và `Fₚ` là một trường.

### Ví dụ: số học trong `F₅`

Các phần tử là `{0,1,2,3,4}`. Mọi kết quả được rút gọn modulo 5:

| Phép tính | Kết quả trong `F₅` |
|---|---:|
| `3+4` | `2` vì `7 mod 5 = 2` |
| `2−4` | `3` vì `−2 ≡ 3 (mod 5)` |
| `3·4` | `2` vì `12 mod 5 = 2` |
| `2⁻¹` | `3` vì `2·3 ≡ 1 (mod 5)` |
| `4⁻¹` | `4` vì `4·4 ≡ 1 (mod 5)` |

Trong `F₅`, phép chia cho 2 tương đương với nhân 3. Chẳng hạn:

\[
\frac{4}{2}=4\cdot2^{-1}=4\cdot3=12\equiv2\pmod5.
\]

Không thực hiện phép chia bằng cách lấy phần nguyên của thương như trong số nguyên. Phép chia trong trường luôn dùng nghịch đảo nhân của mẫu số.

## 3. Vì sao môđun phải là số nguyên tố?

Với mọi số nguyên dương `n`, ta có thể thực hiện phép cộng và nhân modulo `n`, tạo thành vành `ℤ/nℤ`. Nhưng cấu trúc này là trường khi và chỉ khi `n` là số nguyên tố.

**Nếu `n=p` là số nguyên tố:** mọi lớp khác không đều có nghịch đảo theo lập luận Bézout ở phần trước, nên `ℤ/pℤ` là trường.

**Nếu `n` là hợp số:** tồn tại hai số nguyên `a,b` sao cho:

\[
1<a<n,\qquad 1<b<n,\qquad ab=n.
\]

Trong `ℤ/nℤ`, cả `[a]` và `[b]` đều khác `[0]`, nhưng:

\[
[a][b]=[n]=[0].
\]

Vành có hai phần tử khác không nhân với nhau bằng không nên chứa ước của không và không thể là trường. Cụ thể, nếu `[a]` có nghịch đảo `[c]`, từ `[a][b]=[0]` nhân hai vế với `[c]` sẽ suy ra `[b]=[0]`, mâu thuẫn.

### Ví dụ: `ℤ/8ℤ` không phải trường

Trong modulo 8:

\[
2\cdot4=8\equiv0\pmod8.
\]

Hai lớp 2 và 4 đều khác 0 nhưng tích bằng 0. Vì thế 2 không có nghịch đảo modulo 8. Không thể chia cho 2 trong `ℤ/8ℤ` theo quy tắc của trường.

Lưu ý: một số phần tử khác không trong modulo hợp số vẫn có nghịch đảo. Chẳng hạn 3 có nghịch đảo 3 modulo 8 vì `3·3=9≡1 (mod 8)`. Điều kiện đúng là một lớp `[a]` có nghịch đảo modulo `n` khi và chỉ khi `gcd(a,n)=1`.

## 4. Đặc trưng của trường hữu hạn

Trong một trường `F`, đặc trưng là số nguyên dương nhỏ nhất `m` sao cho:

\[
\underbrace{1+1+\cdots+1}_{m\text{ lần}}=0,
\]

nếu tồn tại số như vậy. Nếu không tồn tại, trường có đặc trưng 0. Với trường hữu hạn, một dãy các bội `0,1,1+1,...` không thể tiếp tục tạo ra các phần tử khác nhau mãi mãi; do đó có hai bội trùng nhau và hiệu của chúng cho một số nguyên dương `m` sao cho `m·1=0`. Vì vậy đặc trưng của trường hữu hạn là dương.

Với trường hữu hạn, đặc trưng luôn là một số nguyên tố `p`. Lý do: nếu đặc trưng là hợp số `m=rs` với `1<r,s<m`, ta có:

\[
(r\cdot1)(s\cdot1)=m\cdot1=0.
\]

Nhưng cả `r·1` và `s·1` đều khác 0 theo tính tối tiểu của đặc trưng, tạo ra ước của không trong trường. Điều đó không thể xảy ra.

Trường có đặc trưng `p` chứa một bản sao của trường nguyên tố `Fₚ`, được tạo bởi các phần tử:

\[
0,\;1,\;1+1,\;\ldots,\;(p-1)\cdot1.
\]

Do đó mọi trường hữu hạn đều có số phần tử là lũy thừa của một số nguyên tố.

## 5. Định lý về lực lượng của trường hữu hạn

**Định lý:** nếu `F` là một trường hữu hạn thì tồn tại số nguyên tố `p` và số nguyên dương `n` sao cho:

\[
\boxed{|F|=p^n.}
\]

Ngược lại, với mọi số nguyên tố `p` và số nguyên dương `n`, tồn tại một trường có đúng `pⁿ` phần tử. Trường này thường được ký hiệu `F_{p^n}` hoặc `GF(p^n)`.

### Vì sao số phần tử phải là lũy thừa nguyên tố?

Trường hữu hạn `F` có đặc trưng là một số nguyên tố `p`, nên chứa trường con nguyên tố `Fₚ`. Xem `F` như một không gian vectơ trên `Fₚ`.

Vì `F` hữu hạn, không gian vectơ này có một cơ sở hữu hạn gồm `n` vectơ. Mỗi phần tử của `F` có biểu diễn duy nhất:

\[
a_1v_1+a_2v_2+\cdots+a_nv_n,
\qquad a_i\in\mathbb F_p.
\]

Mỗi hệ số có `p` lựa chọn và có `n` hệ số độc lập, nên tổng số vectơ là:

\[
|F|=\underbrace{p\cdot p\cdots p}_{n\text{ lần}}=p^n.
\]

### Tính duy nhất đến đẳng cấu

Với mỗi lũy thừa nguyên tố `pⁿ`, trường hữu hạn có `pⁿ` phần tử là duy nhất đến đẳng cấu. Điều này có nghĩa hai cách xây dựng có thể dùng ký hiệu hoặc biểu diễn khác nhau, nhưng có một phép song ánh bảo toàn phép cộng và phép nhân giữa chúng.

Không tồn tại trường hữu hạn có số phần tử là 6, 10, 12 hoặc 15 vì các số này không phải lũy thừa của một số nguyên tố. Có trường 4, 8, 9, 16 và 25 phần tử vì chúng lần lượt là `2²`, `2³`, `3²`, `2⁴` và `5²`.

## 6. Xây dựng trường mở rộng bằng đa thức

Để tạo trường có `pⁿ` phần tử với `n>1`, một phương pháp tiêu chuẩn là dùng đa thức trên `Fₚ`.

Xét vành đa thức `Fₚ[x]`. Chọn một đa thức `f(x)` có bậc `n` và **bất khả quy** trên `Fₚ`, nghĩa là không thể phân tích thành tích của hai đa thức có bậc dương nhỏ hơn trong `Fₚ[x]`.

Khi đó thương vành:

\[
\mathbb F_p[x]/(f(x))
\]

là một trường có đúng `pⁿ` phần tử.

Mỗi phần tử của trường mở rộng có thể biểu diễn duy nhất bằng một đa thức có bậc nhỏ hơn `n`:

\[
a_0+a_1x+\cdots+a_{n-1}x^{n-1},
\qquad a_i\in\mathbb F_p.
\]

Có `p` lựa chọn cho mỗi hệ số và `n` hệ số, nên có `pⁿ` đa thức đại diện. Hai đa thức được xem là cùng một phần tử nếu hiệu của chúng chia hết cho `f(x)`.

Trong phép nhân, ta nhân đa thức như bình thường rồi lấy phần dư khi chia cho `f(x)`. Việc chọn `f` bất khả quy bảo đảm mọi lớp đa thức khác không đều có nghịch đảo, nên thương vành là trường.

## 7. Ví dụ xây dựng trường `F₄`

Ta xây trường có 4 phần tử từ `F₂={0,1}`. Chọn đa thức:

\[
f(x)=x^2+x+1.
\]

Đa thức này bất khả quy trên `F₂`: một đa thức bậc hai khả quy trên trường phải có nghiệm trong trường; nhưng:

\[
f(0)=1,\qquad f(1)=1+1+1=1
\]

trong `F₂`, nên nó không có nghiệm.

Đặt `α` là lớp của `x` trong thương vành. Vì:

\[
\alpha^2+\alpha+1=0,
\]

và trong đặc trưng 2, số đối của một phần tử bằng chính nó, ta có:

\[
\alpha^2=\alpha+1.
\]

Các phần tử của trường là:

\[
\mathbb F_4=\{0,1,\alpha,\alpha+1\}.
\]

### Phép cộng trong `F₄`

Các hệ số được cộng modulo 2. Vì `1+1=0`:

\[
\alpha+\alpha=0,
\]

\[
(\alpha+1)+(\alpha+1)=0,
\]

\[
\alpha+(\alpha+1)=1.
\]

### Phép nhân trong `F₄`

Ta dùng quan hệ `α²=α+1` và rút gọn mọi tích về dạng bậc nhỏ hơn 2:

\[
\alpha(\alpha+1)=\alpha^2+\alpha
=(\alpha+1)+\alpha=1.
\]

Ngoài ra:

\[
(\alpha+1)^2
=\alpha^2+2\alpha+1
=\alpha^2+1
=(\alpha+1)+1=\alpha.
\]

Ở đây `2α=0` vì trường có đặc trưng 2.

### Nghịch đảo trong `F₄`

Ba phần tử khác không có nghịch đảo:

| Phần tử | Nghịch đảo |
|---|---|
| `1` | `1` |
| `α` | `α+1` |
| `α+1` | `α` |

Thật vậy, `α(α+1)=1`, nên hai phần tử này là nghịch đảo của nhau. Ví dụ cho thấy trường mở rộng có thể dùng các biểu thức đa thức làm phần tử, chứ không chỉ là các số nguyên modulo một số nguyên tố.

## 8. Số học đa thức trong trường mở rộng

Với trường `F_{p^n}=Fₚ[x]/(f(x))`, mỗi phần tử được biểu diễn bởi đa thức bậc nhỏ hơn `n`. Các phép toán được thực hiện theo quy tắc:

### Cộng và trừ

Cộng hoặc trừ các hệ số theo modulo `p`. Trong đặc trưng 2, cộng và trừ trùng nhau vì `−a=a`.

Ví dụ trong `F₄`:

\[
(\alpha+1)+\alpha=1.
\]

### Nhân

Nhân hai đa thức, sau đó lấy phần dư modulo đa thức bất khả quy `f(x)`.

Ví dụ trong `F₄`:

\[
\alpha\cdot\alpha=\alpha^2=\alpha+1.
\]

### Chia

Để tính `a/b`, cần `b≠0`. Tìm phần tử `b⁻¹` sao cho `bb⁻¹=1`, rồi tính:

\[
\frac ab=a\cdot b^{-1}.
\]

Không chia hệ số riêng lẻ theo cách chia phân số thông thường; nghịch đảo cần được tính trong trường thương.

## 9. Tìm nghịch đảo bằng thuật toán Euclid mở rộng cho đa thức

Trong trường nguyên tố, có thể tìm nghịch đảo modulo bằng thuật toán Euclid mở rộng trên số nguyên. Trong trường mở rộng, ta dùng phiên bản trên đa thức.

Cho phần tử khác không được biểu diễn bởi đa thức `g(x)` có bậc nhỏ hơn `n`, và đa thức bất khả quy `f(x)`. Vì `f` bất khả quy và `g` không phải đa thức 0 modulo `f`, ta có:

\[
\gcd(g(x),f(x))=1.
\]

Thuật toán Euclid mở rộng tìm các đa thức `u(x),v(x)` sao cho:

\[
u(x)g(x)+v(x)f(x)=1.
\]

Lấy modulo `f(x)`:

\[
u(x)g(x)\equiv1\pmod{f(x)}.
\]

Vì vậy lớp của `u(x)` là nghịch đảo của lớp `g(x)`.

Quy trình:

1. Biểu diễn phần tử cần đảo bằng đa thức `g(x)`.
2. Chạy Euclid mở rộng với `g(x)` và `f(x)` trên `Fₚ[x]`.
3. Lấy hệ số Bézout ứng với `g(x)`.
4. Rút gọn hệ số đó modulo `f(x)` để thu được nghịch đảo.
5. Nhân lại với `g(x)` và kiểm tra phần dư bằng 1.

Nếu phần tử đầu vào bằng 0 thì nghịch đảo không tồn tại. Đây là lý do phép chia cho 0 luôn bị loại khỏi định nghĩa trường.

## 10. Nhóm nhân của trường hữu hạn

Nếu `F` có `q` phần tử, tập các phần tử khác không:

\[
F^\times=F\setminus\{0\}
\]

cùng phép nhân tạo thành một nhóm có `q−1` phần tử.

Một định lý quan trọng cho biết nhóm nhân của mọi trường hữu hạn là **nhóm cyclic**: tồn tại phần tử `g` sao cho mọi phần tử khác không đều có dạng:

\[
g^0,g^1,\ldots,g^{q-2}.
\]

Phần tử `g` như vậy được gọi là phần tử sinh hoặc phần tử nguyên thủy. Cấp của nó là `q−1`.

Theo định lý Lagrange, với mọi `a≠0` trong trường hữu hạn `F_q`:

\[
a^{q-1}=1.
\]

Do đó:

\[
a^{-1}=a^{q-2}\qquad(a\ne0).
\]

Đây là một cách tìm nghịch đảo khác, thường được thực hiện bằng lũy thừa nhanh. Thuật toán Euclid mở rộng thường hiệu quả khi biểu diễn phần tử bằng đa thức; lựa chọn cách nào phụ thuộc vào kích thước trường và cách cài đặt.

## 11. Giải phương trình tuyến tính trên trường hữu hạn

Vì mọi phần tử khác không có nghịch đảo, các phép biến đổi sơ cấp trên hàng của ma trận vẫn thực hiện được trong trường hữu hạn. Do đó có thể dùng khử Gauss để giải hệ phương trình tuyến tính trên `F_q`.

Ví dụ trong `F₅`, xét:

\[
\begin{cases}
2x+y=1,\\
x+3y=4.
\end{cases}
\]

Từ phương trình thứ nhất:

\[
y=1-2x.
\]

Thay vào phương trình thứ hai:

\[
x+3(1-2x)=4\pmod5,
\]

\[
x+3-6x=4\pmod5,
\]

\[
-5x=1\pmod5.
\]

Vì `−5x≡0 (mod 5)`, ta thu được `0≡1 (mod 5)`, mâu thuẫn. Vậy hệ vô nghiệm.

Ví dụ này nhắc rằng trường bảo đảm phép chia cho hệ số khác không, nhưng không bảo đảm mọi hệ phương trình đều có nghiệm duy nhất. Sự tồn tại và số nghiệm còn phụ thuộc vào hạng ma trận và tính nhất quán của hệ.

## 12. Ứng dụng trong mã sửa lỗi

Mã sửa lỗi thường biểu diễn thông tin thành các phần tử của một trường hữu hạn, sau đó thêm các ký hiệu kiểm tra được tính bằng phép toán trong trường.

Một ví dụ quan trọng là mã Reed–Solomon. Dữ liệu được xem như các hệ số hoặc giá trị của đa thức trên một trường hữu hạn. Các ký hiệu mã có thể được tạo bằng cách đánh giá đa thức tại những phần tử khác nhau của trường.

Nếu hai đa thức khác nhau có bậc nhỏ hơn `k`, hiệu của chúng là đa thức khác không có bậc nhỏ hơn `k`; đa thức đó có nhiều nhất `k−1` nghiệm trong một trường. Vì vậy hai đa thức ban đầu không thể có nhiều hơn `k−1` điểm đánh giá trùng nhau. Tính chất này giúp chứng minh khả năng phát hiện và sửa một số lỗi khi dữ liệu được mã hóa thành các giá trị đánh giá.

Trường hữu hạn phù hợp cho mã hóa vì:

- Số phần tử hữu hạn, dễ biểu diễn bằng chuỗi bit có độ dài cố định.
- Các phép toán đóng trong trường: kết quả luôn là phần tử của trường.
- Mọi phần tử khác không có nghịch đảo, hỗ trợ giải hệ tuyến tính và khôi phục dữ liệu.
- Có thể chọn kích thước trường `pⁿ` phù hợp với bảng ký hiệu cần mã hóa.

## 13. Ứng dụng trong mật mã và xử lý dữ liệu

### 13.1. Mật mã trên trường hữu hạn

Một số hệ mật mã dùng phép toán trong trường hữu hạn để tạo phép biến đổi có cấu trúc đại số rõ ràng. Trong AES, mỗi byte được xem như một đa thức bậc nhỏ hơn 8 với hệ số thuộc `F₂`; phép nhân được thực hiện modulo một đa thức bất khả quy bậc 8.

Vì vậy, phép toán trên byte trong một số bước của AES không phải phép nhân số nguyên thông thường modulo 256. Nó là phép toán trong trường `GF(2⁸)`. Sự phân biệt này quan trọng khi đọc đặc tả hoặc tự triển khai thuật toán.

### 13.2. Tính toán nhị phân

Trong trường đặc trưng 2:

\[
1+1=0.
\]

Do đó cộng và trừ giống nhau. Khi biểu diễn phần tử bằng các bit, phép cộng hệ số tương ứng chính là XOR. Phép nhân cần quy tắc nhân đa thức và rút gọn theo đa thức bất khả quy.

Đây là lý do trường `GF(2ⁿ)` hữu ích trong phần cứng và phần mềm xử lý dữ liệu nhị phân.

## 14. Cài đặt số học trường hữu hạn

Khi cài đặt `Fₚ`, có thể biểu diễn mỗi phần tử bằng số nguyên trong khoảng `0,...,p−1`:

```text
add(a, b, p):
    return (a + b) mod p

subtract(a, b, p):
    return (a - b) mod p

multiply(a, b, p):
    return (a * b) mod p

inverse(a, p):
    require a != 0
    require gcd(a, p) == 1
    return extended_gcd_inverse(a, p)

divide(a, b, p):
    require b != 0
    return multiply(a, inverse(b, p), p)
```

Với `F_{pⁿ}`, biểu diễn mỗi phần tử bằng mảng `n` hệ số trong `Fₚ`. Nếu:

\[
a(x)=a_0+a_1x+\cdots+a_{n-1}x^{n-1},
\]

thì mảng hệ số có `n` phần tử, mỗi phần tử được lưu bằng một giá trị trong `[0,p−1]`.

Phép cộng thực hiện theo từng hệ số modulo `p`. Phép nhân dùng tích chập đa thức, sau đó chia lấy dư cho đa thức bất khả quy `f(x)`. Có thể tối ưu bằng cách dùng biểu diễn bit khi `p=2`.

Các kiểm tra triển khai quan trọng:

- Đa thức dùng để xây trường phải bất khả quy trên `Fₚ`.
- Phần tử được chuẩn hóa về đại diện bậc nhỏ hơn `n`.
- Mọi hệ số được chuẩn hóa modulo `p`.
- Không tính nghịch đảo của phần tử 0.
- Sau khi tìm nghịch đảo, nhân lại để xác nhận kết quả là phần tử đơn vị.
- Khi xử lý dữ liệu nhị phân, phân biệt XOR với phép nhân đa thức.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Cho rằng `ℤ/nℤ` luôn là trường | Với `n` hợp số có thể tồn tại ước của không và phần tử khác không không có nghịch đảo | Kiểm tra `n` là số nguyên tố |
| Cho rằng mọi phần tử khác không trong modulo hợp số đều không có nghịch đảo | Một số lớp vẫn khả nghịch nếu nguyên tố cùng nhau với môđun | Dùng điều kiện `gcd(a,n)=1` |
| Nghĩ trường hữu hạn có số phần tử bất kỳ | Lực lượng của trường hữu hạn phải là lũy thừa nguyên tố | Kiểm tra dạng `pⁿ` |
| Dùng đa thức khả quy để xây trường mở rộng | Thương vành có thể còn ước của không | Chọn đa thức bất khả quy |
| Nhân đa thức nhưng không rút gọn modulo `f(x)` | Kết quả không còn ở dạng đại diện chuẩn của trường mở rộng | Chia lấy dư theo đa thức bất khả quy |
| Chia cho 0 | Phần tử 0 không có nghịch đảo | Kiểm tra mẫu số khác 0 |
| Dùng phép nhân số nguyên modulo `2ⁿ` thay cho phép nhân trường `GF(2ⁿ)` | Hai phép toán có cấu trúc khác nhau | Nhân đa thức nhị phân rồi rút gọn theo đa thức xác định trường |
| Cho rằng mọi hệ tuyến tính trên trường đều có nghiệm duy nhất | Hệ có thể vô nghiệm hoặc có nhiều nghiệm | Xét hạng ma trận và tính nhất quán |

## 16. Quy trình làm việc với một trường hữu hạn

Khi cần xác định hoặc thực hiện phép toán trên một trường hữu hạn, hãy làm theo:

1. **Xác định kích thước:** kiểm tra số phần tử có dạng `q=pⁿ` với `p` nguyên tố.
2. **Xác định biểu diễn:** nếu `n=1`, dùng lớp đồng dư modulo `p`; nếu `n>1`, xác định đa thức bất khả quy dùng để xây trường mở rộng.
3. **Chuẩn hóa phần tử:** đưa số nguyên về phần dư chuẩn hoặc đa thức về bậc nhỏ hơn `n`.
4. **Thực hiện phép toán:** cộng hệ số modulo `p`, nhân rồi rút gọn theo đa thức, hoặc dùng nghịch đảo để chia.
5. **Kiểm tra điều kiện:** không chia cho 0 và chỉ dùng đa thức bất khả quy.
6. **Kiểm chứng kết quả:** thay lại vào phép toán, đặc biệt kiểm tra `a·a⁻¹=1` với `a≠0`.
7. **Xác định mục tiêu ứng dụng:** giải hệ tuyến tính, mã hóa, sửa lỗi hay thực hiện phép biến đổi dữ liệu.

Trước khi kết luận, hãy tự hỏi:

- Tập đang xét có thật sự là trường hay chỉ là vành?
- Mọi phần tử khác không có nghịch đảo không?
- Đặc trưng và số phần tử của trường là bao nhiêu?
- Đa thức dùng để tạo trường mở rộng đã được chứng minh bất khả quy chưa?
- Phép nhân đã được rút gọn theo đa thức môđun chưa?
- Kết quả có được chuẩn hóa về biểu diễn hợp lệ không?

## 17. Ghi nhớ

- Trường có phép cộng và nhân, cùng nghịch đảo cộng cho mọi phần tử và nghịch đảo nhân cho mọi phần tử khác không.
- `Fₚ=ℤ/pℤ` là trường khi `p` là số nguyên tố; `ℤ/nℤ` là trường khi và chỉ khi `n` nguyên tố.
- Mọi trường hữu hạn có `pⁿ` phần tử với `p` nguyên tố và `n≥1`; với mỗi lũy thừa nguyên tố như vậy tồn tại một trường hữu hạn duy nhất đến đẳng cấu.
- Có thể xây `F_{pⁿ}` bằng thương vành đa thức `Fₚ[x]/(f(x))` khi `f` bất khả quy bậc `n`.
- Phần tử khác không có nghịch đảo; trong trường mở rộng, có thể tìm nghịch đảo bằng Euclid mở rộng trên đa thức.
- Nhóm nhân của trường hữu hạn có `q−1` phần tử và là nhóm cyclic; vì vậy `a^{q−1}=1` với mọi `a≠0`.
- Trường hữu hạn là nền tảng cho khử Gauss, mã Reed–Solomon, AES và nhiều phép tính trên dữ liệu nhị phân.
