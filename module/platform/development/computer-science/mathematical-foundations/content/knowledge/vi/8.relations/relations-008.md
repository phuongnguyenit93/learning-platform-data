# Tập thương và phân hoạch sinh bởi quan hệ tương đương

Trong nhiều bài toán, các đối tượng khác nhau vẫn được xem là giống nhau theo một tiêu chí nhất định. Hai số nguyên có thể được xem là giống nhau nếu chúng có cùng số dư khi chia cho 5; hai chuỗi có thể được xem là giống nhau nếu sau khi chuẩn hóa chúng cho cùng một kết quả; hai đỉnh của đồ thị có thể thuộc cùng một thành phần liên thông. Ta có thể gom các đối tượng tương đương vào cùng một nhóm, rồi xem mỗi nhóm như một đối tượng mới. Cấu trúc tập hợp tạo ra bằng cách gom nhóm đó được gọi là **tập thương**.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, quan hệ và tập hợp giúp mô hình hóa cách các đối tượng liên kết hoặc được phân loại. Bài học thuộc chương **Quan hệ**, tập trung vào cách một quan hệ tương đương sinh ra các lớp tương đương, cách các lớp tạo thành một phân hoạch và cách xây dựng tập thương từ các lớp đó.

Sau bài học, bạn có thể:

- Kiểm tra một quan hệ có phản xạ, đối xứng và bắc cầu hay không.
- Xác định lớp tương đương của một phần tử và chứng minh hai lớp bằng nhau hoặc không giao nhau.
- Xây dựng phân hoạch do một quan hệ tương đương sinh ra.
- Định nghĩa tập thương `X/~` và giải thích các phần tử của tập thương là gì.
- Dùng ánh xạ chiếu để liên hệ tập ban đầu với tập thương.
- Nhận diện khi nào một hàm hoặc phép tính được định nghĩa tốt trên các lớp tương đương.
- Áp dụng tập thương vào số học modulo, gom nhóm dữ liệu và thành phần liên thông của đồ thị.

## 1. Quan hệ tương đương

Cho tập X. Một **quan hệ hai ngôi** R trên X là một tập con của tích Descartes `X×X`. Ta viết `x R y` nếu cặp `(x,y)` thuộc R.

Một quan hệ R trên X là **quan hệ tương đương** nếu thỏa mãn cả ba tính chất:

1. **Phản xạ:** mọi phần tử liên hệ với chính nó.

\[
\forall x\in X,\quad x\sim x.
\]

2. **Đối xứng:** nếu x tương đương với y thì y tương đương với x.

\[
\forall x,y\in X,\quad x\sim y\Rightarrow y\sim x.
\]

3. **Bắc cầu:** nếu x tương đương với y và y tương đương với z thì x tương đương với z.

\[
\forall x,y,z\in X,\quad
(x\sim y\land y\sim z)\Rightarrow x\sim z.
\]

Ký hiệu `~` thường được dùng để biểu diễn một quan hệ tương đương. Ba tính chất này đảm bảo rằng việc gom các phần tử “được xem là giống nhau” tạo ra những nhóm nhất quán: một phần tử luôn cùng nhóm với chính nó; thứ tự so sánh không làm thay đổi kết quả; và tính tương đương được truyền qua các thành viên trung gian.

### Ví dụ: cùng số dư modulo 4

Trên tập số nguyên `ℤ`, định nghĩa:

\[
a\sim b\quad\Longleftrightarrow\quad 4\mid(a-b).
\]

Hai số nguyên tương đương nếu hiệu của chúng chia hết cho 4, hay nói cách khác chúng có cùng số dư khi chia cho 4.

- **Phản xạ:** `a-a=0`, và 4 chia hết 0, nên `a~a`.
- **Đối xứng:** nếu `a-b=4k` thì `b-a=4(-k)`, nên `b~a`.
- **Bắc cầu:** nếu `a-b=4k` và `b-c=4m` thì `a-c=4(k+m)`, nên `a~c`.

Vậy `~` là quan hệ tương đương trên `ℤ`.

### Những quan hệ không phải quan hệ tương đương

Không phải mọi quan hệ đều có thể dùng để tạo tập thương theo cách này.

- Quan hệ `≤` trên số nguyên có tính phản xạ và bắc cầu nhưng không đối xứng: nếu `2≤3` thì không có `3≤2`.
- Quan hệ “là cha/mẹ của” không phản xạ và cũng không đối xứng.
- Quan hệ “có khoảng cách không quá 1” trên các số thực có thể đối xứng và phản xạ nhưng không bắc cầu: 0 cách 0.8 không quá 1, 0.8 cách 1.6 không quá 1, nhưng 0 cách 1.6 lớn hơn 1.

Nếu thiếu một trong ba tính chất, các nhóm được xác định bằng cách gom trực tiếp những phần tử liên hệ với một phần tử có thể chồng lấn hoặc không bao phủ theo cách cần thiết. Vì vậy, trước khi xây dựng tập thương, hãy chứng minh quan hệ là quan hệ tương đương trên đúng miền X.

## 2. Lớp tương đương

Với quan hệ tương đương `~` trên X và phần tử `x∈X`, **lớp tương đương** của x là tập tất cả phần tử trong X tương đương với x:

\[
\boxed{[x]=[x]_{\sim}=\{y\in X\mid y\sim x\}}.
\]

Ký hiệu `[x]` biểu diễn nhóm chứa x. Vì quan hệ có tính phản xạ, `x~x`, nên `x∈[x]`. Do đó mọi lớp tương đương đều không rỗng.

### Lớp tương đương modulo 4

Với quan hệ `a~b` khi `4|(a-b)`, lớp của 0 là:

\[
[0]=\{..., -8,-4,0,4,8,12,...\}.
\]

Lớp của 1 là:

\[
[1]=\{..., -7,-3,1,5,9,13,...\}.
\]

Tương tự:

\[
[2]=\{..., -6,-2,2,6,10,14,...\},
\]

\[
[3]=\{..., -5,-1,3,7,11,15,...\}.
\]

Ta có `[5]=[1]`, vì 5 và 1 có cùng số dư modulo 4. Ta cũng có `[-2]=[2]`. Một phần tử khác có thể là đại diện cho cùng một lớp; lớp tương đương là nhóm, còn phần tử cụ thể chỉ là một đại diện của nhóm đó.

## 3. Hai lớp tương đương bằng nhau hoặc không giao nhau

Tính chất quan trọng nhất của lớp tương đương là: hai lớp tương đương bất kỳ hoặc bằng nhau hoàn toàn, hoặc không có phần tử chung.

### Nếu hai phần tử tương đương thì hai lớp bằng nhau

Giả sử `x~y`. Ta chứng minh `[x]=[y]`.

Lấy một phần tử tùy ý `z∈[x]`. Theo định nghĩa lớp tương đương, `z~x`. Vì `x~y` và quan hệ có tính bắc cầu, suy ra `z~y`, nên `z∈[y]`. Do đó `[x]⊆[y]`.

Đổi vai trò x và y, hoặc dùng tính đối xứng `y~x`, ta có `[y]⊆[x]`. Theo hai chiều bao hàm:

\[
x\sim y\quad\Longrightarrow\quad[x]=[y].
\]

### Nếu hai lớp có phần tử chung thì hai lớp bằng nhau

Giả sử:

\[
[x]\cap[y]\ne\varnothing.
\]

Khi đó tồn tại z sao cho `z∈[x]` và `z∈[y]`. Theo định nghĩa:

\[
z\sim x\qquad\text{và}\qquad z\sim y.
\]

Do tính đối xứng, `x~z`; kết hợp với `z~y` và tính bắc cầu, ta có `x~y`. Theo kết quả vừa chứng minh, `[x]=[y]`.

Vì vậy:

\[
\boxed{[x]=[y]\quad\text{hoặc}\quad[x]\cap[y]=\varnothing.}
\]

Một cách viết tương đương là:

\[
[x]=[y]\quad\Longleftrightarrow\quad x\sim y.
\]

Tính chất này giải thích vì sao các lớp tương đương có thể được dùng làm các khối không giao nhau. Không có trường hợp hai lớp chỉ giao nhau một phần.

## 4. Phân hoạch sinh bởi quan hệ tương đương

Cho quan hệ tương đương `~` trên X. Họ tất cả các lớp tương đương là:

\[
\Pi_{\sim}=\{[x]\mid x\in X\}.
\]

Họ này được gọi là **phân hoạch sinh bởi quan hệ tương đương**.

Để chứng minh `Π~` là phân hoạch của X, ta kiểm tra các điều kiện:

1. **Mỗi lớp không rỗng:** vì `x∈[x]` theo tính phản xạ.
2. **Bao phủ X:** với mọi `x∈X`, phần tử x thuộc lớp `[x]`; do đó hợp các lớp bằng X.
3. **Đôi một không giao nhau hoặc bằng nhau:** nếu hai lớp có phần tử chung thì chúng bằng nhau theo tính chất ở phần trước. Khi chỉ giữ các lớp khác nhau trong họ, mọi cặp khối khác nhau không giao nhau.

Vì vậy các lớp tương đương tạo thành một phân hoạch của X.

### Ví dụ modulo 4

Quan hệ cùng số dư modulo 4 trên `ℤ` sinh ra bốn lớp:

\[
\Pi_{\sim}=\{[0],[1],[2],[3]\}.
\]

Mỗi số nguyên thuộc đúng một trong bốn lớp. Chẳng hạn:

- `12∈[0]` vì `12-0=12` chia hết cho 4.
- `-7∈[1]` vì `-7-1=-8` chia hết cho 4.
- `10∈[2]` vì `10-2=8` chia hết cho 4.
- `7∈[3]` vì `7-3=4` chia hết cho 4.

Không số nguyên nào có thể thuộc hai lớp khác nhau, bởi nếu thuộc cả `[i]` và `[j]` thì hai lớp phải bằng nhau, kéo theo i và j có cùng số dư modulo 4.

### Trường hợp tập nền rỗng

Nếu `X=∅`, không có phần tử x để tạo lớp `[x]`. Khi đó họ các lớp tương đương là họ rỗng:

\[
\Pi_{\sim}=\varnothing.
\]

Theo quy ước phân hoạch thông thường, họ rỗng là phân hoạch của tập rỗng. Nếu X không rỗng, mọi lớp tương đương đều không rỗng và có ít nhất một lớp.

## 5. Tập thương

**Tập thương** của X theo quan hệ tương đương `~` là tập hợp tất cả các lớp tương đương:

\[
\boxed{X/\sim=\{[x]\mid x\in X\}.}
\]

Ký hiệu này đọc là “X thương theo quan hệ tương đương ~”. Các phần tử của `X/~` là các lớp tương đương, tức bản thân chúng là những tập con của X.

Điểm cần phân biệt:

- X chứa các đối tượng ban đầu.
- Mỗi `[x]` là một tập con của X gồm tất cả đối tượng tương đương với x.
- `X/~` là tập hợp các lớp đó.

Tập thương gom tất cả đối tượng được xem là tương đương thành một đại diện trừu tượng cho mỗi nhóm. Các đại diện x và y khác nhau nhưng tương đương sẽ cho cùng một phần tử `[x]=[y]` trong tập thương.

### Tập thương modulo 4

Với X là `ℤ` và quan hệ cùng số dư modulo 4:

\[
\mathbb{Z}/\sim=\{[0],[1],[2],[3]\}.
\]

Ta cũng thường ký hiệu tập thương này là `ℤ/4ℤ` hoặc `ℤ₄` khi đang xét cấu trúc số học modulo 4. Bốn phần tử của tập thương là bốn lớp số dư, không phải bốn số nguyên đơn lẻ.

Ví dụ, `[9]=[1]` và `[-3]=[1]`, vì tất cả các số này có số dư 1 khi chia cho 4. Do đó `[9]` và `[−3]` không tạo thêm phần tử mới trong tập thương.

### Tập thương là một tập hợp, không phải danh sách đại diện

Nếu viết:

\[
\{[0],[1],[2],[3],[4]\},
\]

thì `[4]=[0]`. Vì tập hợp không giữ phần tử lặp, biểu thức này bằng `{[0],[1],[2],[3]}`. Khi liệt kê tập thương, chỉ liệt kê mỗi lớp một lần. Ta thường chọn đại diện thuận tiện nhất, nhưng việc chọn đại diện không làm thay đổi lớp tương đương.

## 6. Ánh xạ chiếu từ X lên tập thương

Từ tập X, ta định nghĩa **ánh xạ chiếu** (canonical projection):

\[
\pi:X\to X/\sim,\qquad \pi(x)=[x].
\]

Ánh xạ này đưa mỗi phần tử ban đầu vào lớp tương đương chứa nó.

Ánh xạ chiếu có hai tính chất quan trọng:

- **Toàn ánh:** mọi phần tử của `X/~` đều là một lớp `[x]` với một `x∈X`, nên đều có phần tử trong X được chiếu tới.
- **Đồng nhất các phần tử tương đương:** `π(x)=π(y)` khi và chỉ khi `[x]=[y]`, tương đương với `x~y`.

Do đó:

\[
\boxed{\pi(x)=\pi(y)\quad\Longleftrightarrow\quad x\sim y.}
\]

Các phần tử cùng lớp có cùng ảnh qua π; các phần tử không tương đương có ảnh là hai lớp khác nhau.

### Ví dụ modulo 4

Với `π:ℤ→ℤ/4ℤ`, ta có:

\[
\pi(6)=[6]=[2],\qquad
\pi(10)=[10]=[2].
\]

Vì `6~10`, cả hai số được chiếu tới cùng một lớp. Trong khi đó `π(7)=[3]`, khác `[2]`.

Ánh xạ chiếu có thể được hiểu như một thao tác chuẩn hóa: nhiều đầu vào khác nhau được gom về cùng một giá trị đại diện cho lớp. Tuy nhiên, lớp `[x]` vẫn là tập các phần tử tương đương, không nhất thiết là một giá trị số đơn giản.

## 7. Hàm được định nghĩa tốt trên tập thương

Một phép tính trên tập thương cần cho kết quả không phụ thuộc vào việc ta chọn đại diện nào trong một lớp. Nếu cùng một lớp có thể được biểu diễn bằng x hoặc y, kết quả tính từ x phải nhất quán với kết quả tính từ y.

Giả sử `f:X→Y` là một hàm. Ta muốn định nghĩa hàm trên tập thương bằng:

\[
\bar f:X/\sim\to Y,\qquad \bar f([x])=f(x).
\]

Để định nghĩa này hợp lệ, cần có điều kiện:

\[
\boxed{x\sim y\Rightarrow f(x)=f(y).}
\]

Nói cách khác, f phải nhận cùng giá trị trên mọi phần tử trong cùng một lớp tương đương. Khi điều kiện này đúng, `f̄` được gọi là **được định nghĩa tốt** (well-defined).

Nếu tồn tại `x~y` nhưng `f(x)≠f(y)`, cùng một lớp `[x]=[y]` sẽ được gán hai kết quả khác nhau. Khi đó công thức `f̄([x])=f(x)` không xác định được một giá trị duy nhất.

### Ví dụ: hàm lấy bình phương modulo 4

Trên `ℤ`, xét quan hệ cùng số dư modulo 4. Ta muốn định nghĩa:

\[
\bar f([x])=[x^2].
\]

Nếu `x~y`, thì `x≡y (mod 4)`. Khi đó:

\[
x^2-y^2=(x-y)(x+y).
\]

Vì `4|(x-y)`, suy ra `4|(x²-y²)`, nên `x²~y²`. Do đó `[x²]=[y²]`, và hàm trên được định nghĩa tốt.

Ví dụ, `[1]=[5]`, nhưng:

\[
[1^2]=[1],\qquad [5^2]=[25]=[1].
\]

Kết quả không phụ thuộc vào việc chọn 1 hay 5 làm đại diện.

### Ví dụ phép lấy đại diện không được định nghĩa tốt

Vẫn trên các lớp modulo 4, thử đặt:

\[
g([x])=x.
\]

Ta có `[1]=[5]`, nhưng công thức trên sẽ yêu cầu cùng một lớp có giá trị vừa là 1 vừa là 5. Vì vậy g không phải là hàm được định nghĩa tốt từ `ℤ/4ℤ` sang `ℤ`.

Trước khi định nghĩa một phép toán trên tập thương, hãy chứng minh kết quả không thay đổi khi thay đại diện bằng một phần tử tương đương.

## 8. Tập thương và cấu trúc toán học

Trong nhiều lĩnh vực, tập thương được dùng để loại bỏ những khác biệt không quan trọng đối với câu hỏi đang xét.

### Số học modulo

Các số nguyên có cùng số dư modulo n được xem là tương đương:

\[
a\equiv b\pmod n\quad\Longleftrightarrow\quad n\mid(a-b).
\]

Tập thương `ℤ/nℤ` có n lớp tương đương, đại diện thường chọn là:

\[
[0],[1],\ldots,[n-1].
\]

Phép cộng và phép nhân modulo n được định nghĩa trên các lớp:

\[
[a]+[b]=[a+b],\qquad [a]\cdot[b]=[ab].
\]

Hai phép toán này được định nghĩa tốt vì nếu thay a, b bằng các số tương đương modulo n, tổng và tích vẫn tương đương modulo n. Đây là cơ sở để xây dựng cấu trúc đại số trên tập thương.

### Chuẩn hóa dữ liệu

Giả sử các chuỗi được xem là tương đương nếu chúng có cùng kết quả sau khi chuẩn hóa theo quy tắc của ứng dụng, chẳng hạn loại bỏ khoảng trắng ở hai đầu và chuyển về chữ thường. Đặt:

\[
s\sim t\quad\Longleftrightarrow\quad normalize(s)=normalize(t).
\]

Nếu hàm `normalize` là xác định, quan hệ “có cùng kết quả chuẩn hóa” có tính phản xạ, đối xứng và bắc cầu. Lớp tương đương của một chuỗi gồm tất cả cách viết được chuẩn hóa về cùng một giá trị.

Ví dụ, theo quy tắc minh họa trên, `" Chat "`, `"chat"` và `"CHAT"` cùng lớp. Tập thương biểu diễn các dạng chuẩn hóa khác nhau thay vì mọi cách viết đầu vào. Trong hệ thống thực tế, quy tắc chuẩn hóa cần được xác định rõ về Unicode, dấu, locale và các ký tự đặc biệt; nếu quy tắc thay đổi theo môi trường thì việc phân lớp có thể thay đổi.

### Thành phần liên thông của đồ thị

Trong đồ thị vô hướng G, định nghĩa hai đỉnh u và v tương đương nếu có một đường đi nối u với v. Quan hệ này là quan hệ tương đương:

- Mỗi đỉnh có đường đi độ dài 0 đến chính nó.
- Nếu có đường đi từ u đến v thì có thể đi ngược từ v về u.
- Nếu có đường đi từ u đến v và từ v đến w, ghép hai đường đi ta có đường đi từ u đến w.

Các lớp tương đương chính là các **thành phần liên thông** của đồ thị. Tập thương của tập đỉnh theo quan hệ này là tập các thành phần liên thông. Khi cần phân tích cấu trúc ở mức nhóm, ta có thể thay mỗi thành phần bằng một đỉnh đại diện trong một đồ thị thương; các cạnh giữa thành phần cần được định nghĩa theo bài toán cụ thể.

Trong đồ thị có hướng, quan hệ “có đường đi từ u đến v” không nhất thiết đối xứng. Để tạo quan hệ tương đương, ta có thể dùng quan hệ “hai đỉnh đi tới nhau” (có đường đi từ u đến v và từ v đến u); các lớp khi đó là các thành phần liên thông mạnh.

### Gom nhóm bằng Disjoint-set Union

Cấu trúc dữ liệu Disjoint-set Union (Union-Find) duy trì một phân hoạch động của tập phần tử. Các thao tác `find` xác định lớp hiện tại của một phần tử; `union` hợp nhất hai lớp khi quan hệ bài toán cho biết các phần tử cần thuộc cùng nhóm.

Trong bài toán thành phần liên thông, mỗi lần xử lý một cạnh vô hướng `(u,v)`, ta thực hiện `union(u,v)`. Sau khi xử lý các cạnh, hai đỉnh có cùng đại diện khi và chỉ khi chúng thuộc cùng thành phần liên thông. DSU duy trì các nhóm không giao nhau, tức duy trì phân hoạch sinh bởi quan hệ “được nối với nhau qua một chuỗi cạnh đã xử lý”.

## 9. Từ phân hoạch tạo ra quan hệ tương đương

Mối liên hệ giữa phân hoạch và quan hệ tương đương đi theo cả hai chiều.

Cho `Π` là một phân hoạch của X. Định nghĩa:

\[
x\sim_{\Pi}y
\quad\Longleftrightarrow\quad
\text{x và y thuộc cùng một khối của }\Pi.
\]

Quan hệ này là quan hệ tương đương:

- **Phản xạ:** mỗi x thuộc đúng một khối, nên cùng khối với chính nó.
- **Đối xứng:** nếu x và y cùng thuộc một khối thì y và x cũng cùng thuộc khối đó.
- **Bắc cầu:** nếu x,y cùng khối và y,z cùng khối, vì các khối của phân hoạch không giao nhau nên khối chứa y là duy nhất; do đó x,y,z cùng thuộc một khối.

Các lớp tương đương của `~Π` chính là các khối của Π. Vì vậy:

\[
\boxed{\text{Phân hoạch của X}\;\longleftrightarrow\;\text{Quan hệ tương đương trên X}.}
\]

Đây là một tương ứng một-một: từ quan hệ tương đương ta thu được phân hoạch bằng các lớp; từ phân hoạch ta thu được quan hệ “cùng khối”. Hai cách mô tả chứa cùng thông tin về việc các phần tử được nhóm với nhau.

### Ví dụ hữu hạn

Cho `X={a,b,c,d,e}` và phân hoạch:

\[
\Pi=\{\{a,b\},\{c,d,e\}\}.
\]

Quan hệ tương đương sinh ra có các cặp:

\[
\begin{aligned}
R=\{&(a,a),(a,b),(b,a),(b,b),\\
&(c,c),(c,d),(c,e),(d,c),(d,d),(d,e),\\
&(e,c),(e,d),(e,e)\}.
\end{aligned}
\]

Hai phần tử tương đương khi chúng cùng thuộc một khối. Không có cặp như `(a,c)` trong R vì a và c thuộc hai khối khác nhau.

Ngược lại, nếu bắt đầu từ quan hệ R này, lớp của a là `{a,b}` và lớp của c là `{c,d,e}`. Tập thương là:

\[
X/R=\big\{\{a,b\},\{c,d,e\}\big\}.
\]

## 10. Những lỗi thường gặp

- **Nhầm lớp tương đương với một phần tử:** `[x]` là tập tất cả phần tử tương đương với x, không chỉ là x.
- **Cho rằng các lớp khác nhau có thể giao một phần:** với quan hệ tương đương, hai lớp hoặc bằng nhau hoặc rời nhau hoàn toàn.
- **Liệt kê trùng lớp trong tập thương:** nếu `[x]=[y]`, chúng chỉ là một phần tử của `X/~`.
- **Quên kiểm tra ba tính chất:** một quan hệ thiếu phản xạ, đối xứng hoặc bắc cầu không phải quan hệ tương đương.
- **Dùng đại diện tùy ý mà không kiểm tra:** một hàm trên tập thương phải cho kết quả không phụ thuộc đại diện.
- **Nhầm tập thương với tập các đại diện:** tập thương chứa các lớp tương đương, không phải một tập con được chọn tùy ý từ X.
- **Không nêu miền:** cùng một quan hệ có thể là tương đương trên miền này nhưng không có ý nghĩa tương tự trên miền khác; mọi lượng từ và lớp đều được hiểu trong X.
- **Cho rằng mọi quan hệ đều sinh ra phân hoạch:** chỉ quan hệ tương đương mới có các lớp tạo thành phân hoạch theo định nghĩa đang học.

Một cách tự kiểm tra là lấy hai phần tử x, y được cho là tương đương, xác nhận `[x]=[y]`; sau đó lấy hai phần tử không tương đương và kiểm tra hai lớp không giao nhau. Nếu tìm thấy hai lớp giao nhau nhưng không bằng nhau, có thể quan hệ đã thiếu một tính chất tương đương hoặc phép tính lớp có lỗi.

## 11. Quy trình xây dựng tập thương

Khi được giao một quan hệ trên tập X và yêu cầu tìm tập thương, hãy thực hiện:

1. **Xác định miền:** viết rõ X và điều kiện để cặp `(x,y)` thuộc quan hệ.
2. **Kiểm tra tương đương:** chứng minh phản xạ, đối xứng và bắc cầu.
3. **Tìm lớp đại diện:** chọn một x và viết `[x]={y∈X | y~x}`.
4. **Gộp các lớp trùng:** nếu `[x]=[y]`, chỉ giữ một lớp trong tập thương.
5. **Kiểm tra bao phủ và rời nhau:** mọi phần tử phải thuộc một lớp và các lớp khác nhau phải không giao nhau.
6. **Viết tập thương:** `X/~={[x] | x∈X}`.
7. **Nếu định nghĩa phép tính trên tập thương:** chứng minh kết quả không phụ thuộc vào đại diện được chọn.

Với tập vô hạn, không cần liệt kê từng phần tử. Có thể mô tả các lớp bằng điều kiện hoặc bằng dạng tổng quát, như các lớp số dư modulo n.

## 12. Bài tập tự kiểm tra

**Bài 1 – Kiểm tra quan hệ.** Trên `ℤ`, định nghĩa `a~b` khi `3` chia hết `a-b`. Chứng minh đây là quan hệ tương đương bằng cách kiểm tra phản xạ, đối xứng và bắc cầu.

**Bài 2 – Tìm lớp tương đương.** Với quan hệ modulo 5 trên `ℤ`, hãy viết `[0]`, `[1]`, `[2]`, `[3]`, `[4]`. Xác định lớp chứa `-8`, `12` và `25`.

**Bài 3 – Hai lớp bằng nhau hoặc rời nhau.** Chứng minh rằng nếu `[x]∩[y]` không rỗng thì `[x]=[y]`. Chỉ rõ nơi sử dụng tính đối xứng và bắc cầu.

**Bài 4 – Tập thương hữu hạn.** Cho `X={1,2,3,4,5,6}` và quan hệ `x~y` khi x và y cùng tính chẵn lẻ. Tìm tất cả lớp tương đương và viết tập thương `X/~`.

**Bài 5 – Từ phân hoạch đến quan hệ.** Cho `X={a,b,c,d}` và `Π={{a,c},{b},{d}}`. Viết quan hệ “cùng khối” dưới dạng tập các cặp có thứ tự và xác định các lớp tương đương.

**Bài 6 – Hàm được định nghĩa tốt.** Trên `ℤ/3ℤ`, xét quy tắc `f̄([x])=[2x]`. Chứng minh quy tắc này được định nghĩa tốt. Sau đó xét quy tắc `ḡ([x])=x` với giá trị thuộc `ℤ` và giải thích vì sao không được định nghĩa tốt.

**Bài 7 – Quan hệ đường đi.** Trong một đồ thị vô hướng, định nghĩa hai đỉnh tương đương khi có đường đi nối chúng. Chứng minh ba tính chất tương đương và giải thích các lớp là thành phần liên thông.

**Bài tập tổng hợp:** Một hệ thống lưu mã định danh chuỗi và muốn xem hai mã là tương đương nếu chúng giống nhau sau khi bỏ khoảng trắng ở hai đầu và chuyển về chữ thường. Hãy định nghĩa hàm chuẩn hóa và quan hệ tương đương tương ứng; chứng minh ba tính chất; mô tả lớp của chuỗi `" User-01 "`; viết tập thương theo cách mô tả tổng quát; và kiểm tra liệu hàm trả về độ dài chuỗi ban đầu có được định nghĩa tốt trên tập thương hay không.

Tập thương cho phép thay một nhóm các đối tượng tương đương bằng một phần tử trừu tượng duy nhất. Hãy bắt đầu từ quan hệ tương đương, xác định các lớp, chứng minh chúng tạo thành phân hoạch và sau đó xem tập các lớp như một tập hợp mới. Khi cần tính toán trên tập thương, luôn kiểm tra kết quả có độc lập với đại diện được chọn hay không.
