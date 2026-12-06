# Đồ thị đầy đủ, đồ thị chính quy và các họ đồ thị cơ bản

Trong chương **Lý thuyết đồ thị**, bài học này giới thiệu các lớp đồ thị thường gặp: đồ thị đầy đủ, đồ thị chính quy, đường đi, chu trình, đồ thị hai phía đầy đủ, hình sao, bánh xe và siêu lập phương. Ta sẽ mô tả mỗi họ bằng số đỉnh, số cạnh và bậc đỉnh, đồng thời dùng định lý bắt tay để kiểm tra khả năng tồn tại của đồ thị chính quy. Những cấu trúc này là mô hình nền tảng cho mạng máy tính, kết nối giữa các thành phần, quan hệ phụ thuộc và không gian trạng thái trong khoa học máy tính.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Lý thuyết đồ thị biến các đối tượng và mối liên hệ thành một mô hình toán học hữu hạn, giúp phân tích cấu trúc, kết nối, đường đi và chi phí của mạng.

Sau bài học, người học có thể:

- Định nghĩa đồ thị đơn vô hướng, bậc đỉnh và đồ thị con.
- Mô tả đồ thị đầy đủ `Kₙ` và tính số cạnh `n(n−1)/2`.
- Định nghĩa đồ thị `r`-chính quy và áp dụng định lý bắt tay.
- Nêu điều kiện cần và đủ để tồn tại đồ thị đơn `r`-chính quy trên `n` đỉnh.
- Tính bậc và số cạnh của các họ đồ thị cơ bản.
- Nhận diện quan hệ giữa đồ thị đầy đủ, đồ thị chính quy, đồ thị hai phía và đồ thị bù.
- Dùng ma trận kề hoặc danh sách kề để biểu diễn đồ thị.
- Chọn họ đồ thị thích hợp để mô hình hóa một mạng hoặc quan hệ trong khoa học máy tính.

## 1. Đồ thị và ký hiệu cơ bản

Một **đồ thị đơn vô hướng** (*simple undirected graph*) là cặp:

\[
G=(V,E),
\]

trong đó:

- `V` là tập hữu hạn các **đỉnh** (*vertices*).
- `E` là tập các **cạnh** (*edges*), mỗi cạnh là một cặp không thứ tự gồm hai đỉnh phân biệt.

Vì cạnh không có hướng, cạnh nối `u` với `v` cũng là cạnh nối `v` với `u`; ta ký hiệu `{u,v}` hoặc viết gọn `uv`. Đồ thị đơn không có khuyên (cạnh nối một đỉnh với chính nó) và không có nhiều cạnh trùng nhau giữa cùng một cặp đỉnh.

Số đỉnh và số cạnh lần lượt được ký hiệu:

\[
n=|V|,\qquad m=|E|.
\]

Hai đỉnh `u,v` được gọi là **kề nhau** nếu `{u,v}∈E`. Một cạnh có hai đầu mút là hai đỉnh mà nó nối.

Trong bài này, các công thức mặc định áp dụng cho đồ thị đơn vô hướng hữu hạn. Đồ thị có hướng, đa đồ thị hoặc đồ thị có khuyên cần định nghĩa bậc và đếm cạnh theo quy ước riêng.

## 2. Bậc của một đỉnh

**Bậc** (*degree*) của đỉnh `v`, ký hiệu `deg(v)` hoặc `d(v)`, là số cạnh kề với `v`. Trong đồ thị đơn vô hướng, nó cũng chính là số đỉnh kề với `v`.

Với đồ thị đơn có `n` đỉnh:

\[
0\le deg(v)\le n-1.
\]

- Đỉnh bậc 0 là đỉnh cô lập.
- Đỉnh bậc 1 là đỉnh treo.
- Đỉnh bậc `n−1` kề với mọi đỉnh còn lại.

Ví dụ, trong đồ thị có tập đỉnh `{a,b,c,d}` và tập cạnh `{ab,ac,bc,cd}`, ta có:

\[
deg(a)=2,\quad deg(b)=2,\quad
deg(c)=3,\quad deg(d)=1.
\]

Đỉnh `c` có bậc lớn nhất trong đồ thị; `d` là đỉnh treo.

## 3. Định lý bắt tay

Tổng bậc của tất cả đỉnh trong đồ thị đơn vô hướng bằng hai lần số cạnh:

\[
\boxed{\sum_{v\in V}deg(v)=2|E|=2m.}
\]

Đây là **định lý bắt tay** (*handshaking lemma*). Mỗi cạnh có đúng hai đầu mút nên đóng góp 1 vào bậc của mỗi đầu mút, tức đóng góp tổng cộng 2 vào tổng bậc.

Một hệ quả quan trọng là số đỉnh có bậc lẻ luôn là số chẵn. Thật vậy, tổng các bậc bằng số chẵn `2m`; tổng của một tập số nguyên chỉ có thể chẵn nếu số số hạng lẻ trong đó là chẵn.

### Ví dụ kiểm tra dãy bậc

Một đồ thị đơn có 5 đỉnh được cho là có dãy bậc `3,3,2,2,1`. Tổng bậc là:

\[
3+3+2+2+1=11.
\]

Vì tổng bậc phải chẵn, không tồn tại đồ thị đơn vô hướng có dãy bậc này.

Định lý bắt tay là một phép kiểm tra cần thiết, nhưng với một dãy bậc bất kỳ, điều kiện tổng chẵn chưa đủ để khẳng định dãy đó là dãy bậc của một đồ thị đơn. Còn cần kiểm tra các ràng buộc khác, chẳng hạn bằng thuật toán Havel–Hakimi.

## 4. Đồ thị đầy đủ

Một đồ thị đơn vô hướng được gọi là **đồ thị đầy đủ** nếu mọi cặp đỉnh phân biệt đều được nối bởi một cạnh. Đồ thị đầy đủ có `n` đỉnh được ký hiệu `Kₙ`.

Mỗi đỉnh của `Kₙ` kề với tất cả `n−1` đỉnh còn lại, nên:

\[
\boxed{deg(v)=n-1\quad\text{với mọi }v\in V.}
\]

Để đếm cạnh, ta chọn hai đỉnh phân biệt trong `n` đỉnh. Mỗi cặp tạo đúng một cạnh, do đó:

\[
\boxed{|E(K_n)|=\binom n2=\frac{n(n-1)}2.}
\]

### Ví dụ

- `K₁` có 1 đỉnh, 0 cạnh.
- `K₂` có 2 đỉnh, 1 cạnh.
- `K₃` là tam giác, có 3 đỉnh và 3 cạnh.
- `K₄` có 4 đỉnh và 6 cạnh.
- `K₅` có 5 đỉnh và 10 cạnh.

```mermaid
graph LR
    A((1)) --- B((2))
    B --- C((3))
    C --- A
```

Sơ đồ minh họa `K₃`: cả ba cặp đỉnh đều có cạnh. Với `K₄`, cần có đủ sáu cạnh nối mọi cặp trong bốn đỉnh.

Đồ thị `Kₙ` là `(n−1)`-chính quy. Nó chứa số cạnh lớn nhất có thể của một đồ thị đơn trên cùng tập `n` đỉnh.

### Ứng dụng

Đồ thị đầy đủ mô hình hóa một nhóm đối tượng mà mọi cặp đều có quan hệ trực tiếp, chẳng hạn một mạng giả định trong đó mọi máy đều có kết nối trực tiếp với mọi máy khác. Trong thực tế, mạng đầy đủ thường tốn nhiều kết nối: số cạnh tăng theo bậc hai của số đỉnh, xấp xỉ `n²/2`.

## 5. Đồ thị chính quy

Một đồ thị được gọi là **`r`-chính quy** (*r-regular graph*) nếu mọi đỉnh đều có cùng bậc `r`:

\[
\boxed{deg(v)=r\quad\text{với mọi }v\in V.}
\]

Ví dụ:

- Đồ thị không có cạnh trên `n` đỉnh là 0-chính quy.
- Chu trình `Cₙ` với `n≥3` là 2-chính quy.
- Đồ thị đầy đủ `Kₙ` là `(n−1)`-chính quy.
- Đồ thị lập phương `Q₃` là 3-chính quy.

Đồ thị chính quy có thể có cấu trúc rất khác nhau. Cùng số đỉnh và cùng bậc không có nghĩa hai đồ thị phải đẳng cấu.

### Số cạnh của đồ thị chính quy

Nếu `G` là đồ thị `r`-chính quy có `n` đỉnh và `m` cạnh, định lý bắt tay cho:

\[
nr=2m.
\]

Vì vậy:

\[
\boxed{m=\frac{nr}{2}.}
\]

Hệ quả: tích `nr` phải là số chẵn. Nếu `n` và `r` đều lẻ thì không thể tồn tại đồ thị đơn vô hướng `r`-chính quy trên `n` đỉnh.

### Ví dụ

Một đồ thị 3-chính quy có 8 đỉnh phải có số cạnh:

\[
m=\frac{8\cdot3}{2}=12.
\]

Nếu ai đó mô tả đồ thị 3-chính quy có 7 đỉnh thì tổng bậc sẽ là `7·3=21`, là số lẻ. Mô tả đó không thể đúng với đồ thị đơn vô hướng.

## 6. Điều kiện tồn tại đồ thị chính quy

Với `n≥1` và `0≤r≤n−1`, tồn tại một đồ thị đơn vô hướng `r`-chính quy trên `n` đỉnh **khi và chỉ khi**:

\[
\boxed{nr\text{ là số chẵn}.}
\]

Điều kiện cần đến từ định lý bắt tay. Điều kiện này cũng đủ; có thể xây dựng đồ thị theo hai trường hợp:

- Nếu `r` chẵn, đánh số đỉnh theo modulo `n` và nối mỗi đỉnh `i` với `i±1,i±2,...,i±r/2` (lấy modulo `n`). Mỗi đỉnh có đúng `r` láng giềng.
- Nếu `r` lẻ, điều kiện `nr` chẵn buộc `n` chẵn. Nối mỗi đỉnh `i` với `i±1,...,i±(r−1)/2`, đồng thời nối với đỉnh đối diện `i+n/2` (modulo `n`). Mỗi đỉnh có `r−1` láng giềng từ các cặp gần và thêm một láng giềng đối diện.

Hai cách dựng trên tạo đồ thị đơn vì `r≤n−1` bảo đảm các láng giềng được chọn là các đỉnh phân biệt và không có khuyên.

### Ví dụ điều kiện tồn tại

| Số đỉnh `n` | Bậc `r` | `nr` | Kết luận |
|---:|---:|---:|---|
| 6 | 3 | 18 | Có thể tồn tại |
| 5 | 3 | 15 | Không thể tồn tại |
| 7 | 2 | 14 | Có thể tồn tại |
| 4 | 4 | 16 | Không thể tồn tại vì `r>n−1` |
| 4 | 3 | 12 | Có thể tồn tại (`K₄`) |

Điều kiện `nr` chẵn phải đi kèm giới hạn `0≤r≤n−1`. Chẳng hạn `n=4,r=4` cho tích chẵn nhưng bậc 4 vượt quá bậc tối đa 3 của đồ thị đơn có 4 đỉnh.

## 7. Đồ thị bù

Cho đồ thị đơn `G=(V,E)`. **Đồ thị bù** của `G`, ký hiệu `\overline G`, có cùng tập đỉnh và chứa đúng những cạnh chưa có trong `G`:

\[
E(\overline G)=\binom{V}{2}\setminus E(G).
\]

Trong đó `\binom{V}{2}` là tập tất cả các tập con của `V` có đúng hai phần tử.

Với mỗi đỉnh `v`:

\[
deg_{\overline G}(v)=n-1-deg_G(v).
\]

Do đó, nếu `G` là `r`-chính quy thì đồ thị bù là `(n−1−r)`-chính quy.

Số cạnh của hai đồ thị cộng lại bằng số cạnh của `Kₙ`:

\[
|E(G)|+|E(\overline G)|=\binom n2.
\]

Ví dụ, đồ thị bù của `C₅` cũng là một chu trình 5 đỉnh (các cạnh nối những cặp đỉnh cách nhau hai bước trên chu trình ban đầu). Vì `C₅` là 2-chính quy và `n−1−r=5−1−2=2`, kết quả phù hợp với công thức.

## 8. Đồ thị đường đi `Pₙ`

**Đường đi** (*path graph*) `Pₙ` có `n` đỉnh được xếp thành một dãy và chỉ có cạnh giữa hai đỉnh liên tiếp:

\[
v_1-v_2-v_3-\cdots-v_n.
\]

Với `n≥1`:

\[
|V(P_n)|=n,\qquad |E(P_n)|=n-1.
\]

Nếu `n≥2`, hai đỉnh đầu mút có bậc 1, còn các đỉnh bên trong có bậc 2. Vì vậy `Pₙ` không chính quy khi `n≥3`; `P₂` là 1-chính quy và `P₁` là 0-chính quy.

Đường đi là mô hình của một chuỗi tuyến tính: các bước trong một quy trình, các nút trên một tuyến cáp hoặc chuỗi phụ thuộc tuần tự.

## 9. Đồ thị chu trình `Cₙ`

**Chu trình** (*cycle graph*) `Cₙ`, với `n≥3`, có `n` đỉnh được nối thành một vòng khép kín:

\[
v_1-v_2-\cdots-v_n-v_1.
\]

Mỗi đỉnh có đúng hai láng giềng, do đó:

\[
\boxed{|V(C_n)|=n,\quad |E(C_n)|=n,\quad deg(v)=2.}
\]

Vì vậy `Cₙ` là đồ thị 2-chính quy.

Chu trình mô hình hóa một vòng kết nối, chẳng hạn các máy nối theo vòng, chu kỳ trạng thái hoặc tuyến đường quay lại điểm xuất phát. Nếu `n` chẵn thì `Cₙ` là đồ thị hai phía; nếu `n` lẻ thì không thể chia đỉnh thành hai phía sao cho mọi cạnh đều nối hai phía khác nhau.

## 10. Đồ thị hai phía và đồ thị hai phía đầy đủ

Một đồ thị `G=(V,E)` là **đồ thị hai phía** (*bipartite graph*) nếu có thể chia tập đỉnh thành hai tập rời nhau `U` và `W` sao cho mọi cạnh đều có một đầu trong `U` và đầu còn lại trong `W`:

\[
V=U\cup W,\quad U\cap W=\varnothing,
\]

\[
E\subseteq\{\{u,w\}:u\in U,w\in W\}.
\]

Không có cạnh nào nối hai đỉnh cùng một phía. Đồ thị hai phía đầy đủ `K_{m,n}` có `m` đỉnh ở phía thứ nhất, `n` đỉnh ở phía thứ hai và mọi cặp đỉnh khác phía đều được nối.

Số đỉnh và số cạnh:

\[
|V(K_{m,n})|=m+n,
\qquad |E(K_{m,n})|=mn.
\]

Mỗi đỉnh ở phía có `m` đỉnh kề với tất cả `n` đỉnh phía kia, nên bậc của nó bằng `n`. Tương tự, mỗi đỉnh phía `n` có bậc `m`.

Do đó `K_{m,n}` là đồ thị chính quy khi và chỉ khi `m=n` (với hai phía đều không rỗng). Khi đó nó là `m`-chính quy.

### Ví dụ: `K₃,₃`

Đồ thị `K₃,₃` có 6 đỉnh, 9 cạnh và mọi đỉnh có bậc 3. Đây là một đồ thị 3-chính quy và hai phía.

Đồ thị hai phía đầy đủ mô hình hóa bài toán ghép cặp, chẳng hạn người với công việc, máy chủ với dịch vụ hoặc sinh viên với học phần. Cạnh biểu thị một cặp được phép ghép.

## 11. Đồ thị hình sao

**Đồ thị hình sao** với `n` lá, ký hiệu `K_{1,n}`, là đồ thị hai phía đầy đủ có một đỉnh trung tâm và `n` đỉnh lá. Mọi lá chỉ nối với trung tâm, không có cạnh giữa các lá.

Số đỉnh và số cạnh:

\[
|V|=n+1,\qquad |E|=n.
\]

Đỉnh trung tâm có bậc `n`; mỗi lá có bậc 1. Vì thế hình sao không chính quy khi `n>1`. Trường hợp `n=1` là `K₂`, một đồ thị 1-chính quy.

Hình sao mô tả cấu trúc một nút trung tâm kết nối với nhiều nút ngoại vi, như mạng hình sao trong hệ thống truyền thông hoặc cấu trúc phân cấp một cấp.

## 12. Đồ thị bánh xe

Trong bài học này, quy ước `Wₙ` là đồ thị có `n` đỉnh gồm:

- Một đỉnh trung tâm.
- Một chu trình `C_{n−1}` gồm `n−1` đỉnh vành ngoài, với `n≥4`.
- Các cạnh nối đỉnh trung tâm với tất cả đỉnh trên vành.

Do đó:

\[
|V(W_n)|=n,
\qquad |E(W_n)|=(n-1)+(n-1)=2(n-1).
\]

Đỉnh trung tâm có bậc `n−1`, còn mỗi đỉnh vành có bậc 3. Vì vậy `W₄=K₄` là 3-chính quy; với `n>4`, bánh xe không chính quy.

Đồ thị bánh xe mô hình hóa một nút trung tâm có liên kết trực tiếp đến các nút trên một vòng ngoại vi, đồng thời các nút ngoại vi còn kết nối theo chu trình.

## 13. Đồ thị siêu lập phương `Q_d`

Đồ thị siêu lập phương (*hypercube graph*) `Q_d`, với `d≥1`, có các đỉnh là mọi chuỗi bit độ dài `d`:

\[
V(Q_d)=\{0,1\}^d.
\]

Hai chuỗi bit kề nhau nếu chúng khác nhau đúng một vị trí (khoảng cách Hamming bằng 1).

Mỗi chuỗi có thể đổi một trong `d` bit để đi đến một đỉnh kề, nên mỗi đỉnh có bậc `d`. Số đỉnh là `2ᵈ`; theo định lý bắt tay, số cạnh là:

\[
\boxed{|V(Q_d)|=2^d,\quad
|E(Q_d)|=d2^{d-1},\quad
deg(v)=d.}
\]

Ví dụ:

- `Q₁` là một cạnh có 2 đỉnh.
- `Q₂` là hình vuông `C₄`.
- `Q₃` là đồ thị lập phương có 8 đỉnh, 12 cạnh và bậc 3 tại mọi đỉnh.

Đồ thị `Q_d` là `d`-chính quy và hai phía: chia các chuỗi theo tính chẵn/lẻ của số bit 1. Mỗi cạnh đổi đúng một bit nên luôn chuyển từ phía chẵn sang phía lẻ.

Siêu lập phương mô hình hóa các trạng thái bit và các phép biến đổi chỉ thay đổi một bit, ví dụ không gian trạng thái của hệ thống có `d` công tắc nhị phân.

## 14. Bảng so sánh các họ đồ thị cơ bản

Trong bảng, `n` là số đỉnh của đường đi, chu trình, đồ thị đầy đủ hoặc bánh xe theo quy ước đã nêu; `m,n` là kích thước hai phía của `K_{m,n}`; `d` là số chiều của siêu lập phương.

| Họ đồ thị | Số đỉnh | Số cạnh | Bậc đỉnh | Chính quy? |
|---|---:|---:|---|---|
| `Kₙ` | `n` | `n(n−1)/2` | `n−1` | Có, `(n−1)`-chính quy |
| `Pₙ` | `n` | `n−1` | Đầu mút 1, bên trong 2 | Chỉ với `n≤2` |
| `Cₙ` | `n` | `n` | 2 | Có, 2-chính quy |
| `K_{m,n}` | `m+n` | `mn` | `n` ở phía `m`, `m` ở phía `n` | Khi `m=n` |
| `K_{1,n}` | `n+1` | `n` | Trung tâm `n`, lá 1 | Chỉ khi `n=1` |
| `Wₙ` | `n` | `2(n−1)` | Trung tâm `n−1`, vành 3 | Chỉ `W₄` theo quy ước này |
| `Q_d` | `2ᵈ` | `d2^{d−1}` | `d` | Có, `d`-chính quy |

Các công thức trong bảng giả sử đồ thị đơn vô hướng và các điều kiện chỉ số đã nêu ở từng phần.

## 15. Ma trận kề và danh sách kề

Đồ thị có thể được biểu diễn bằng nhiều cấu trúc dữ liệu. Hai cách phổ biến là **ma trận kề** và **danh sách kề**.

### Ma trận kề

Với đồ thị có thứ tự đỉnh `v₁,...,vₙ`, ma trận kề `A` là ma trận `n×n`:

\[
A_{ij}=\begin{cases}
1,&\text{nếu }v_i\text{ kề }v_j,\\
0,&\text{nếu không.}
\end{cases}
\]

Với đồ thị đơn vô hướng, `A` đối xứng và đường chéo chính bằng 0. Tổng các phần tử trên hàng `i` bằng bậc của `vᵢ`.

Với đồ thị đầy đủ `Kₙ`, ma trận kề là:

\[
A=J-I,
\]

trong đó `J` là ma trận toàn số 1 và `I` là ma trận đơn vị.

### Danh sách kề

Với mỗi đỉnh `v`, lưu tập các đỉnh kề với nó. Trong đồ thị đơn vô hướng, mỗi cạnh xuất hiện trong danh sách của cả hai đầu mút.

Ví dụ đồ thị có cạnh `{ab,ac,bc,cd}`:

```text
a: b, c
b: a, c
c: a, b, d
d: c
```

Ma trận kề dùng `O(n²)` bộ nhớ, thuận tiện kiểm tra nhanh một cặp đỉnh có kề nhau không. Danh sách kề dùng `O(n+m)` bộ nhớ, thường phù hợp hơn với đồ thị thưa.

## 16. Đếm cạnh và kiểm tra tính chính quy bằng mã

Với danh sách kề của đồ thị đơn vô hướng, bậc mỗi đỉnh là độ dài danh sách tương ứng. Ta có thể kiểm tra tính chính quy và số cạnh bằng một lượt duyệt:

```text
is_regular(adjacency):
    if adjacency has no vertices:
        return true, 0

    degrees = []
    for vertex in adjacency:
        degrees.append(length(adjacency[vertex]))

    r = degrees[0]
    for degree in degrees:
        if degree != r:
            return false, null

    edge_count = sum(degrees) / 2
    return true, (r, edge_count)
```

Đoạn mã giả giả định danh sách kề được lưu đối xứng, không có láng giềng trùng và không có khuyên. Với đầu vào không bảo đảm các điều kiện đó, cần kiểm tra tính hợp lệ trước khi áp dụng định lý bắt tay.

Nếu đồ thị có `n` đỉnh và `m` cạnh, việc duyệt toàn bộ danh sách kề mất thời gian `O(n+m)`. Kiểm tra tất cả bậc bằng nhau vì thế có thể thực hiện trong thời gian tuyến tính theo kích thước biểu diễn của đồ thị.

## 17. Đẳng cấu đồ thị và họ đồ thị

Hai đồ thị `G₁=(V₁,E₁)` và `G₂=(V₂,E₂)` được gọi là **đẳng cấu** (*isomorphic*) nếu tồn tại một song ánh:

\[
f:V_1\to V_2
\]

sao cho hai đỉnh `u,v` kề nhau trong `G₁` khi và chỉ khi `f(u),f(v)` kề nhau trong `G₂`.

Đẳng cấu chỉ thay tên đỉnh, không thay đổi cấu trúc kề. Vì vậy hai hình vẽ khác nhau về vị trí hoặc cách đặt nhãn vẫn có thể biểu diễn cùng một đồ thị.

Số đỉnh, số cạnh và dãy bậc là các bất biến dưới đẳng cấu: nếu hai đồ thị đẳng cấu thì chúng có cùng các đại lượng này. Tuy nhiên, cùng số đỉnh, số cạnh và dãy bậc chưa đủ để kết luận hai đồ thị đẳng cấu.

Ví dụ, `C₆` và hợp rời của hai tam giác `K₃∪K₃` đều có 6 đỉnh, 6 cạnh và mọi đỉnh bậc 2, nhưng không đẳng cấu: `C₆` liên thông, còn `K₃∪K₃` có hai thành phần liên thông.

## 18. Ứng dụng của các họ đồ thị trong khoa học máy tính

Các họ đồ thị cơ bản là những mô hình có cấu trúc rõ ràng, giúp phân tích thuật toán và thiết kế hệ thống.

| Cấu trúc | Mô hình phù hợp | Ý nghĩa khi phân tích |
|---|---|---|
| `Kₙ` | Mạng mọi cặp đều kết nối | Số cạnh tăng theo `Θ(n²)` |
| `Pₙ` | Chuỗi bước hoặc quy trình tuyến tính | Có `n−1` liên kết |
| `Cₙ` | Mạng vòng hoặc chu kỳ | Mọi đỉnh có bậc 2 |
| `K_{m,n}` | Ghép cặp giữa hai nhóm | Có `mn` cặp kết nối khả dĩ |
| `K_{1,n}` | Mạng hình sao | Nút trung tâm có bậc cao |
| `Wₙ` | Trung tâm kết nối vòng ngoại vi | Có tuyến vòng và các cạnh hướng tâm |
| `Q_d` | Trạng thái của `d` bit | Có `2ᵈ` trạng thái, mỗi trạng thái có `d` láng giềng một bit |

Ví dụ, nếu một hệ thống có `d` công tắc nhị phân và mỗi thao tác chỉ đảo một công tắc, không gian trạng thái tự nhiên là `Q_d`. Nếu cần nối trực tiếp mọi cặp máy, mô hình là `Kₙ`, nhưng chi phí kết nối tăng nhanh theo số máy.

Việc chọn đúng họ đồ thị giúp ta suy ra số cạnh, bậc, khả năng kết nối và kích thước không gian trạng thái mà không phải liệt kê từng cạnh.

## 19. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Đếm cạnh của `Kₙ` thành `n(n−1)` | Mỗi cạnh bị đếm hai lần khi chọn đầu mút có thứ tự | Dùng `C(n,2)=n(n−1)/2` |
| Cho rằng tổng bậc bằng số cạnh | Mỗi cạnh đóng góp 2 vào tổng bậc | Dùng `Σdeg(v)=2m` |
| Kết luận `nr` chẵn là đủ mà quên `r≤n−1` | Bậc một đỉnh không thể vượt số đỉnh còn lại | Kiểm tra `0≤r≤n−1` và `nr` chẵn |
| Cho rằng mọi đồ thị hai phía đầy đủ đều chính quy | Hai phía có bậc lần lượt `n` và `m` | Chỉ `K_{m,m}` mới chính quy khi hai phía không rỗng |
| Nhầm hình sao với đồ thị đầy đủ | Lá không kề nhau trong hình sao | Nhớ hình sao là `K_{1,n}` |
| Không nêu quy ước ký hiệu bánh xe | Một số tài liệu dùng `Wₙ` cho số đỉnh vành thay vì tổng số đỉnh | Nêu rõ quy ước trước khi dùng công thức |
| Suy ra đẳng cấu chỉ từ dãy bậc | Dãy bậc là bất biến cần, nhưng không đủ | Kiểm tra thêm liên thông và cấu trúc kề |
| Dùng danh sách kề không đối xứng cho đồ thị vô hướng | Có thể làm sai bậc và số cạnh | Bảo đảm mỗi cạnh được ghi ở cả hai đầu mút |

## 20. Quy trình phân tích một đồ thị

Khi nhận một đồ thị hoặc bài toán mô hình hóa, hãy thực hiện:

1. **Xác định loại đồ thị:** đơn hay đa, có hướng hay vô hướng, có khuyên hay không.
2. **Xác định tập đỉnh và cạnh:** ghi rõ `V`, `E`, `n=|V|` và `m=|E|`.
3. **Tính bậc:** lập dãy bậc hoặc danh sách bậc của từng đỉnh.
4. **Kiểm tra định lý bắt tay:** xác nhận tổng bậc bằng `2m`.
5. **Nhận diện họ đồ thị:** so sánh cấu trúc với `Kₙ`, `Pₙ`, `Cₙ`, `K_{m,n}`, hình sao, bánh xe hoặc `Q_d`.
6. **Kiểm tra tính chính quy:** xác định có một giá trị `r` chung cho mọi bậc hay không.
7. **Dùng công thức phù hợp:** tính số cạnh, số đỉnh, bậc và các đại lượng liên quan.
8. **Chọn biểu diễn:** dùng ma trận kề cho đồ thị nhỏ/dày hoặc danh sách kề cho đồ thị thưa.
9. **Diễn giải mô hình:** giải thích đỉnh và cạnh đại diện cho thành phần, quan hệ nào của bài toán.

Trước khi kết luận, tự hỏi:

- Đồ thị có phải đồ thị đơn vô hướng như giả thiết của công thức không?
- Mỗi cạnh có được đếm đúng một lần không?
- Tổng bậc có bằng hai lần số cạnh không?
- Bậc dự kiến có nằm trong khoảng `0` đến `n−1` không?
- Nếu đồ thị chính quy, tích `nr` có chẵn không?
- Ký hiệu họ đồ thị có dùng đúng quy ước về số đỉnh không?
- Các thông tin đang xét có đủ để kết luận đẳng cấu hay chỉ là những bất biến cần?

## 21. Ghi nhớ

- Đồ thị đơn vô hướng là `G=(V,E)` với cạnh là cặp đỉnh phân biệt không thứ tự.
- Định lý bắt tay: `Σ_{v∈V}deg(v)=2|E|`; số đỉnh bậc lẻ luôn chẵn.
- Đồ thị đầy đủ `Kₙ` có `n(n−1)/2` cạnh và là `(n−1)`-chính quy.
- Đồ thị `r`-chính quy có `n` đỉnh có `nr/2` cạnh; tồn tại khi và chỉ khi `0≤r≤n−1` và `nr` chẵn.
- Đồ thị bù của đồ thị `r`-chính quy trên `n` đỉnh là `(n−1−r)`-chính quy.
- `Pₙ` có `n−1` cạnh; `Cₙ` có `n` cạnh và là 2-chính quy.
- `K_{m,n}` có `mn` cạnh; nó chính quy khi `m=n`.
- Hình sao là `K_{1,n}`; bánh xe gồm một chu trình và một đỉnh trung tâm; `Q_d` có `2ᵈ` đỉnh và bậc `d`.
- Ma trận kề có `O(n²)` phần tử; danh sách kề có kích thước `O(n+m)`.
- Các họ đồ thị là mô hình toán học cho mạng, ghép cặp, chuỗi phụ thuộc và không gian trạng thái bit.
