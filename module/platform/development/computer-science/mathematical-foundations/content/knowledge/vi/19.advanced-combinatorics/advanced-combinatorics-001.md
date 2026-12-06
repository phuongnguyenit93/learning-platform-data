# Nguyên lý bù trừ cho nhiều tập hợp

Khi đếm số phần tử thuộc ít nhất một trong nhiều tập hợp, cộng riêng kích thước từng tập sẽ đếm trùng những phần tử nằm trong nhiều tập. Nguyên lý bù trừ (*inclusion–exclusion principle*) sửa phần đếm trùng đó bằng cách cộng kích thước các tập, trừ các giao từng đôi, cộng lại các giao từng ba tập, rồi tiếp tục đổi dấu theo số tập trong mỗi giao.

Nguyên lý này mở rộng trực tiếp quy tắc đếm cho hai tập lên một số hữu hạn tập bất kỳ. Nó cũng cho phép đếm phần tử thỏa đúng một số điều kiện, ít nhất một số điều kiện, không thỏa điều kiện nào, số hàm toàn ánh và số hoán vị không có điểm bất động. Đây là công cụ quan trọng của tổ hợp nâng cao trong toán rời rạc, đặc biệt khi các nhóm đối tượng có phần giao nhau.

## 1. Vì sao cần bù trừ?

Cho hai tập hữu hạn `A` và `B`. Nếu cộng `|A|+|B|`, mỗi phần tử nằm trong cả hai tập được tính hai lần. Muốn đếm số phần tử thuộc `A` hoặc `B`, ta trừ đi phần giao một lần:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|.}
\]

Ví dụ, trong một nhóm có 20 sinh viên, 12 người biết Java, 9 người biết Python và 5 người biết cả hai. Số người biết ít nhất một ngôn ngữ là:

\[
12+9-5=16.
\]

Nếu chỉ cộng `12+9`, năm người biết cả hai ngôn ngữ sẽ bị đếm hai lần. Trừ giao giúp mỗi người được tính đúng một lần.

Từ đây, bài toán tổng quát là: với nhiều tập `A₁,A₂,...,Aₘ`, làm thế nào để đếm hợp của chúng mà không đếm trùng?

## 2. Nguyên lý bù trừ cho hai và ba tập

### Hai tập

Với hai tập hữu hạn `A₁,A₂`:

\[
\boxed{|A_1\cup A_2|
=|A_1|+|A_2|-|A_1\cap A_2|.}
\]

Mỗi phần tử thuộc đúng một tập được tính một lần trong tổng đầu. Mỗi phần tử thuộc cả hai được tính hai lần, nên trừ giao một lần.

### Ba tập

Với ba tập hữu hạn `A₁,A₂,A₃`:

\[
\boxed{
\begin{aligned}
|A_1\cup A_2\cup A_3|
={}&|A_1|+|A_2|+|A_3|\\
&-|A_1\cap A_2|-|A_1\cap A_3|-|A_2\cap A_3|\\
&+|A_1\cap A_2\cap A_3|.
\end{aligned}}
\]

Ta cộng kích thước ba tập. Các phần tử thuộc hai tập bị tính hai lần, nên trừ từng giao đôi. Nhưng một phần tử thuộc cả ba tập ban đầu được tính ba lần và sau khi trừ ba giao đôi lại bị trừ ba lần, tổng tạm thời bằng 0. Vì phần tử đó phải được tính một lần, ta cộng lại giao ba tập.

Quy luật dấu là:

- Cộng các tập riêng lẻ.
- Trừ các giao của từng cặp.
- Cộng các giao của từng bộ ba.
- Tiếp tục cộng/trừ luân phiên theo số tập trong giao.

## 3. Công thức tổng quát cho m tập

Cho `A₁,A₂,...,Aₘ` là các tập hữu hạn. Với mỗi tập chỉ số không rỗng `I⊆{1,2,...,m}`, ký hiệu:

\[
A_I=\bigcap_{i\in I}A_i.
\]

Nguyên lý bù trừ phát biểu:

\[
\boxed{
\left|\bigcup_{i=1}^{m}A_i\right|
=\sum_{\emptyset\ne I\subseteq\{1,\ldots,m\}}
(-1)^{|I|+1}\left|\bigcap_{i\in I}A_i\right|.
}
\]

Có thể viết theo số tập trong mỗi giao:

\[
\boxed{
\left|\bigcup_{i=1}^{m}A_i\right|
=S_1-S_2+S_3-S_4+\cdots+(-1)^{m+1}S_m,
}
\]

trong đó:

\[
S_k=\sum_{1\le i_1<\cdots<i_k\le m}
|A_{i_1}\cap\cdots\cap A_{i_k}|.
\]

Nói cách khác:

- `S₁` là tổng kích thước của tất cả các tập đơn.
- `S₂` là tổng kích thước của mọi giao đôi.
- `S₃` là tổng kích thước của mọi giao ba tập.
- `Sₖ` là tổng kích thước của tất cả giao được tạo từ `k` tập khác nhau.

Hệ số `(-1)^(k+1)` quyết định dấu của `Sₖ`. Công thức có tổng cộng `2^m-1` giao khác rỗng, nên số hạng tăng theo hàm mũ của số tập nếu không khai thác thêm cấu trúc.

## 4. Chứng minh bằng cách đếm số lần một phần tử xuất hiện

Ta chứng minh công thức tổng quát bằng cách xét đóng góp của từng phần tử.

Lấy một phần tử `x` trong hợp các tập. Giả sử `x` thuộc đúng `r` tập trong số `A₁,...,Aₘ`, với `r≥1`.

- Trong tổng `S₁`, phần tử `x` được tính `r` lần.
- Trong tổng `S₂`, nó được tính `C(r,2)` lần.
- Trong tổng `S₃`, nó được tính `C(r,3)` lần.
- Tổng quát, trong `Sₖ`, nó được tính `C(r,k)` lần.

Đóng góp có dấu của `x` vào vế phải là:

\[
\begin{aligned}
\sum_{k=1}^{r}(-1)^{k+1}\binom rk
&=1,
\end{aligned}
\]

vì theo khai triển nhị thức:

\[
0=(1-1)^r=\sum_{k=0}^{r}(-1)^k\binom rk.
\]

Do đó mọi phần tử thuộc ít nhất một tập được tính đúng một lần. Phần tử không thuộc tập nào không xuất hiện trong bất kỳ giao nào, nên được tính 0 lần. Vậy tổng có dấu bằng đúng kích thước hợp.

Lập luận này giải thích vì sao phải đổi dấu luân phiên: nó hiệu chỉnh chính xác số lần một phần tử bị đếm trùng, bất kể phần tử đó thuộc bao nhiêu tập.

## 5. Đếm phần bù: không thuộc tập nào

Cho `U` là tập vũ trụ hữu hạn chứa tất cả đối tượng đang xét. Phần tử không thuộc bất kỳ tập `Aᵢ` nào chính là phần tử nằm trong phần bù của hợp:

\[
U\setminus\bigcup_{i=1}^{m}A_i.
\]

Do đó:

\[
\boxed{
\left|U\setminus\bigcup_{i=1}^{m}A_i\right|
=|U|-\left|\bigcup_{i=1}^{m}A_i\right|.
}
\]

Thay công thức bù trừ vào:

\[
|U|-S_1+S_2-S_3+\cdots+(-1)^mS_m.
\]

Ví dụ, trong các số từ 1 đến 100, nếu có 74 số chia hết cho ít nhất một trong các số 2, 3, 5, thì số không chia hết cho cả 2, 3 lẫn 5 là:

\[
100-74=26.
\]

Đếm phần bù thường đơn giản hơn đếm trực tiếp các đối tượng thỏa đồng thời nhiều điều kiện phủ định.

## 6. Ví dụ: đếm số nguyên chia hết cho ít nhất một trong nhiều số

Đếm các số nguyên từ 1 đến 100 chia hết cho 2 hoặc 3 hoặc 5.

Đặt:

- `A`: các số chia hết cho 2.
- `B`: các số chia hết cho 3.
- `C`: các số chia hết cho 5.

Ta có:

\[
|A|=\left\lfloor\frac{100}{2}\right\rfloor=50,
\]

\[
|B|=\left\lfloor\frac{100}{3}\right\rfloor=33,
\qquad
|C|=\left\lfloor\frac{100}{5}\right\rfloor=20.
\]

Các giao đôi tương ứng với bội chung nhỏ nhất:

\[
|A\cap B|=\left\lfloor\frac{100}{\operatorname{lcm}(2,3)}\right\rfloor
=\left\lfloor\frac{100}{6}\right\rfloor=16,
\]

\[
|A\cap C|=\left\lfloor\frac{100}{10}\right\rfloor=10,
\qquad
|B\cap C|=\left\lfloor\frac{100}{15}\right\rfloor=6.
\]

Giao ba tập là các số chia hết cho `lcm(2,3,5)=30`:

\[
|A\cap B\cap C|=\left\lfloor\frac{100}{30}\right\rfloor=3.
\]

Áp dụng công thức ba tập:

\[
\begin{aligned}
|A\cup B\cup C|
&=50+33+20-16-10-6+3\\
&=74.
\end{aligned}
\]

Vậy có **74 số** trong đoạn từ 1 đến 100 chia hết cho ít nhất một trong 2, 3, 5; có `100-74=26` số không chia hết cho số nào trong ba số đó.

### Công thức đếm bội số trong đoạn tổng quát

Với số nguyên dương `N` và `d>0`, số bội dương của `d` không vượt quá `N` là:

\[
\left\lfloor\frac Nd\right\rfloor.
\]

Vì vậy, giao của các tập số chia hết cho `d₁,...,dₖ` được đếm bằng:

\[
\left\lfloor\frac{N}{\operatorname{lcm}(d_1,\ldots,d_k)}\right\rfloor.
\]

Đây là mẫu rất thường gặp khi đếm số nguyên thỏa ít nhất một điều kiện chia hết.

## 7. Đếm phần tử thuộc đúng một tập

Đôi khi yêu cầu không phải “thuộc ít nhất một tập” mà là “thuộc đúng một tập”. Với ba tập `A,B,C`, số phần tử thuộc đúng một tập là:

\[
\boxed{
\begin{aligned}
&|A|+|B|+|C|\\
&\quad-2\bigl(|A\cap B|+|A\cap C|+|B\cap C|\bigr)\\
&\quad+3|A\cap B\cap C|.
\end{aligned}}
\]

Kiểm tra hệ số theo số tập mà một phần tử thuộc:

- Thuộc đúng một tập: đóng góp `1`.
- Thuộc đúng hai tập: đóng góp `2-2=0`.
- Thuộc cả ba tập: đóng góp `3-2·3+3=0`.

Do đó chỉ các phần tử thuộc đúng một tập được giữ lại.

Với `m` tập, công thức tổng quát là:

\[
\boxed{
\text{Số phần tử thuộc đúng một tập}
=\sum_{k=1}^{m}(-1)^{k+1}kS_k.
}
\]

Hệ số `k` xuất hiện vì một phần tử thuộc đúng `k` tập được tính `k` lần trong tổng các giao có `k` tập.

## 8. Đếm phần tử thuộc đúng r tập hoặc ít nhất r tập

Đặt `Sₖ` là tổng kích thước các giao của mọi nhóm `k` tập như ở phần 3. Có thể suy ra những công thức mạnh hơn.

### Thuộc đúng r tập

Số phần tử thuộc chính xác `r` trong `m` tập là:

\[
\boxed{
E_r=\sum_{k=r}^{m}(-1)^{k-r}\binom kr S_k.
}
\]

Lý do: nếu một phần tử thuộc đúng `q` tập, nó xuất hiện trong `C(q,k)` giao có `k` tập. Đóng góp của nó vào biểu thức là:

\[
\sum_{k=r}^{q}(-1)^{k-r}\binom kr\binom qk
=\binom qr\sum_{j=0}^{q-r}(-1)^j\binom{q-r}{j}.
\]

Tổng cuối bằng 1 khi `q=r` và bằng 0 khi `q>r`; nếu `q<r`, phần tử không xuất hiện. Vì thế biểu thức chỉ đếm các phần tử thuộc đúng `r` tập.

### Thuộc ít nhất r tập

Số phần tử thuộc ít nhất `r` tập là:

\[
\boxed{
L_r=\sum_{k=r}^{m}(-1)^{k-r}\binom{k-1}{r-1}S_k.
}
\]

Với một phần tử thuộc đúng `q` tập, đóng góp là:

\[
\sum_{k=r}^{q}(-1)^{k-r}\binom{k-1}{r-1}\binom qk,
\]

bằng 1 khi `q≥r` và bằng 0 khi `q<r`. Do đó mỗi phần tử thuộc ít nhất `r` tập được tính đúng một lần.

Khi chỉ cần đếm hợp, đặt `r=1` trong công thức “ít nhất r tập” sẽ thu lại nguyên lý bù trừ thông thường.

## 9. Đếm hàm toàn ánh bằng bù trừ

Cho tập nguồn `X` có `n` phần tử và tập đích `Y` có `m` phần tử. Tổng số hàm `f:X→Y` là:

\[
m^n,
\]

vì mỗi phần tử của `X` có `m` lựa chọn ảnh độc lập.

Ta muốn đếm số hàm **toàn ánh**, nghĩa là mọi phần tử của `Y` đều được ít nhất một phần tử nguồn ánh xạ tới.

Với mỗi `y∈Y`, đặt `A_y` là tập các hàm không nhận giá trị `y`. Ta cần đếm số hàm không thuộc hợp của các `A_y`, tức không bỏ sót phần tử nào của `Y`.

Nếu chọn một nhóm `k` giá trị đích bị bỏ sót, mỗi phần tử nguồn chỉ còn `m-k` lựa chọn. Có `(m-k)^n` hàm như vậy. Có `C(m,k)` cách chọn nhóm `k` giá trị bị bỏ sót. Áp dụng bù trừ:

\[
\boxed{
\#\{f:X\twoheadrightarrow Y\}
=\sum_{k=0}^{m}(-1)^k\binom mk(m-k)^n.
}
\]

Với `n>0`, quy ước `0^n=0`; nếu `n<m`, không có hàm toàn ánh và công thức cho kết quả 0. Nếu `n=0` và `m>0`, cũng không có hàm toàn ánh; trường hợp này được xử lý riêng để tránh biểu thức `0^0`.

**Ví dụ:** số hàm toàn ánh từ tập 3 phần tử đến tập 2 phần tử là:

\[
\begin{aligned}
2^3-\binom21 1^3+\binom22 0^3
&=8-2+0\\
&=6.
\end{aligned}
\]

Đây là một ứng dụng quan trọng của bù trừ khi đếm các phép gán, phân phối nhãn và cấu hình sử dụng hết mọi loại tài nguyên.

## 10. Đếm hoán vị không có điểm bất động (derangement)

Một hoán vị `π` của tập `{1,2,...,n}` có **điểm bất động** tại `i` nếu `π(i)=i`. Derangement là hoán vị không có điểm bất động:

\[
\pi(i)\ne i\quad\text{với mọi }i.
\]

Tổng số hoán vị là `n!`. Với mỗi `i`, đặt `Aᵢ` là tập hoán vị cố định phần tử `i`. Ta cần đếm số hoán vị không thuộc bất kỳ `Aᵢ` nào.

Nếu cố định một nhóm `k` phần tử, số hoán vị còn lại là `(n-k)!`; có `C(n,k)` cách chọn nhóm phần tử được cố định. Bù trừ cho:

\[
\begin{aligned}
!n
&=n!-\binom n1(n-1)!+\binom n2(n-2)!\\
&\quad-\binom n3(n-3)!+\cdots+(-1)^n\binom nn0!.
\end{aligned}
\]

Rút gọn `C(n,k)(n-k)!=n!/k!`:

\[
\boxed{
!n=n!\sum_{k=0}^{n}\frac{(-1)^k}{k!}.
}
\]

Với `n=4`:

\[
\begin{aligned}
!4&=4!\left(1-1+\frac12-\frac16+\frac1{24}\right)\\
&=24\cdot\frac38=9.
\end{aligned}
\]

Vậy có 9 hoán vị của 4 phần tử mà không phần tử nào giữ vị trí ban đầu.

Khi `n` lớn, tỷ lệ derangement trên tổng số hoán vị tiến gần `1/e`, nên:

\[
!n\approx\frac{n!}{e}.
\]

Đây là kết quả xấp xỉ; công thức tổng hữu hạn ở trên mới là biểu thức chính xác.

## 11. Phiên bản xác suất của nguyên lý bù trừ

Nếu `A₁,...,Aₘ` là các biến cố trong một không gian xác suất, công thức tương tự áp dụng cho xác suất:

\[
\boxed{
P\left(\bigcup_{i=1}^{m}A_i\right)
=\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
+\sum_{i<j<k}P(A_i\cap A_j\cap A_k)-\cdots.
}
\]

Đây là cùng một cấu trúc đại số, chỉ thay kích thước tập bằng xác suất. Nó hữu ích khi cần tính xác suất ít nhất một sự kiện xảy ra và các sự kiện có thể phụ thuộc nhau.

Không được cộng đơn giản các xác suất nếu biến cố giao nhau; chỉ khi các biến cố đôi một loại trừ nhau thì xác suất hợp mới bằng tổng xác suất từng biến cố. Nguyên lý bù trừ xử lý được trường hợp giao nhau bằng cách hiệu chỉnh các giao.

## 12. Đếm giao bằng cấu trúc của bài toán

Nguyên lý bù trừ cho công thức hợp, nhưng để dùng được cần tính các giao. Trong một số bài toán, giao có cấu trúc đơn giản hơn từng tập riêng.

### Giao của các tập chia hết

Tập số nguyên dương không vượt quá `N` chia hết cho từng số `d₁,...,dₖ` chính là tập các bội của:

\[
\operatorname{lcm}(d_1,\ldots,d_k).
\]

Vì vậy số phần tử của giao là:

\[
\left\lfloor\frac{N}{\operatorname{lcm}(d_1,\ldots,d_k)}\right\rfloor.
\]

### Giao của các điều kiện thuộc tính

Nếu `Aᵢ` là tập bản ghi thỏa điều kiện thứ `i`, giao `Aᵢ∩Aⱼ` là các bản ghi thỏa đồng thời cả hai điều kiện. Có thể tính giao bằng truy vấn, chỉ mục hoặc một phép lọc kết hợp, miễn là mỗi bản ghi được đếm đúng một lần.

### Giao của các sự kiện độc lập

Trong xác suất, nếu các biến cố độc lập theo từng nhóm phù hợp, xác suất giao có thể là tích xác suất. Nhưng tính độc lập là một giả thiết riêng; không được tự suy ra chỉ vì các biến cố được mô tả bằng những điều kiện khác nhau.

## 13. Cài đặt tính bù trừ cho số tập vừa phải

Nếu có `m` tập và có thể tính kích thước giao của bất kỳ nhóm tập nào, có thể duyệt mọi tập con chỉ số không rỗng:

```text
inclusionExclusion(sets):
    total = 0
    m = number of sets

    for mask from 1 to (1 << m) - 1:
        selected = indices whose bit is set in mask
        intersectionSize = size(intersection of selected sets)
        k = number of selected indices

        if k is odd:
            total += intersectionSize
        else:
            total -= intersectionSize

    return total
```

Mỗi mặt nạ biểu diễn một nhóm tập. Số nhóm khác rỗng là `2^m-1`, nên số lần tính giao tăng theo `O(2^m)`, chưa tính chi phí tìm giao. Cách làm này phù hợp khi số tập `m` nhỏ hoặc vừa và phép tính giao hiệu quả.

Nếu `m` lớn, việc liệt kê mọi tập con có thể quá tốn kém. Khi đó cần khai thác cấu trúc đặc biệt, dùng quy hoạch động, nhóm các điều kiện tương đương, biểu diễn bằng bitset hoặc một thuật toán chuyên biệt cho bài toán. Không nên áp dụng công thức một cách máy móc nếu không thể tính các giao cần thiết.

Trong cài đặt thực tế, cần lưu ý:

- Tránh tràn số khi cộng các kích thước giao.
- Không tính cùng một giao nhiều lần nếu có thể lưu kết quả trung gian.
- Xử lý đúng tập rỗng và các giao rỗng.
- Bảo đảm mỗi tập đầu vào đã loại bỏ phần tử trùng nếu đang dùng mô hình tập hợp.
- Với `m` lớn, dịch bit như `1 << m` có giới hạn theo kiểu số; cần kiểu hoặc biểu diễn phù hợp.

## 14. Các biến thể và cách diễn giải

| Yêu cầu đếm | Cách làm |
|---|---|
| Thuộc ít nhất một tập | Áp dụng bù trừ trực tiếp |
| Không thuộc tập nào | Lấy kích thước vũ trụ trừ kích thước hợp |
| Thuộc đúng một tập | Dùng `Σ(-1)^(k+1) kSₖ` |
| Thuộc đúng `r` tập | Dùng `Σ(-1)^(k-r) C(k,r)Sₖ` |
| Thuộc ít nhất `r` tập | Dùng `Σ(-1)^(k-r) C(k-1,r-1)Sₖ` |
| Hàm toàn ánh | Trừ các hàm bỏ sót ít nhất một giá trị đích |
| Hoán vị không điểm bất động | Trừ các hoán vị cố định ít nhất một phần tử |
| Xác suất ít nhất một biến cố xảy ra | Dùng phiên bản xác suất của bù trừ |

Các công thức “đúng `r`” và “ít nhất `r`” dùng `Sₖ` là tổng của mọi giao gồm `k` tập. Chúng không yêu cầu các tập rời nhau.

## 15. Những lỗi thường gặp

**Chỉ cộng kích thước các tập.** Nếu các tập giao nhau, phần tử chung bị đếm nhiều lần. Cần trừ giao đôi và tiếp tục hiệu chỉnh các giao bậc cao hơn.

**Trừ giao đôi nhưng quên cộng giao ba.** Phần tử thuộc cả ba tập sau bước cộng tập riêng và trừ giao đôi bị đếm 0 lần; phải cộng giao ba để đưa nó trở lại đúng một lần.

**Cộng giao ba trước khi trừ giao đôi.** Dấu phải luân phiên theo số tập trong giao: cộng số hạng lẻ, trừ số hạng chẵn.

**Nhầm “hoặc” bao hàm với “hoặc loại trừ”.** Trong ngôn ngữ thông thường, “A hoặc B” thường cho phép cả hai cùng đúng. Bù trừ đếm hợp theo nghĩa bao hàm.

**Tính sai kích thước giao.** Với điều kiện chia hết, giao của các tập chia hết cho `a,b` là tập bội của `lcm(a,b)`, không phải `gcd(a,b)`.

**Quên tập vũ trụ khi đếm phần bù.** Muốn đếm phần tử không thuộc tập nào, phải biết miền đối tượng đang xét `U`.

**Áp dụng công thức cho tập vô hạn mà không kiểm tra.** Các công thức đếm lực lượng ở đây được trình bày cho tập hữu hạn; với tập vô hạn, cần xem xét điều kiện hội tụ hoặc khái niệm lực lượng phù hợp.

**Cho rằng các biến cố độc lập vì chúng khác tên.** Muốn nhân xác suất giao, phải chứng minh giả thiết độc lập; nguyên lý bù trừ không tự tạo ra tính độc lập.

**Bỏ qua chi phí `2^m`.** Công thức tổng quát có thể có số hạng tăng theo hàm mũ của số tập. Cần cân nhắc số tập và khả năng tính giao trước khi chọn cách triển khai.

## 16. Quy trình giải bài toán bằng nguyên lý bù trừ

1. **Xác định vũ trụ `U`:** liệt kê rõ các đối tượng được phép đếm.
2. **Định nghĩa từng tập `Aᵢ`:** mỗi tập biểu diễn một điều kiện cụ thể.
3. **Xác định đại lượng cần tìm:** hợp, phần bù, đúng một, đúng `r`, ít nhất `r` hay một cấu hình khác.
4. **Tính kích thước các tập riêng:** tìm `|Aᵢ|`.
5. **Tính các giao cần thiết:** bắt đầu từ giao đôi, rồi giao ba và các bậc cao hơn.
6. **Áp dụng dấu đúng:** số tập trong giao lẻ thì cộng, chẵn thì trừ khi đếm hợp.
7. **Dùng phần bù nếu thuận tiện:** lấy `|U|` trừ số phần tử thỏa ít nhất một điều kiện.
8. **Kiểm tra đếm trùng:** xét một phần tử thuộc đúng 1, 2, 3,... tập và kiểm tra nó được tính cuối cùng đúng số lần mong muốn.
9. **Kiểm tra miền giá trị:** kết quả phải là số nguyên nằm trong `[0,|U|]`.
10. **Đánh giá cách tính:** nếu số tập lớn, xem có thể khai thác cấu trúc hoặc dùng thuật toán khác để tránh duyệt `2^m` giao hay không.

## 17. Tự kiểm tra

1. Một lớp có 30 sinh viên; 18 người học Java, 14 người học Python và 7 người học cả hai. Có bao nhiêu người học ít nhất một trong hai ngôn ngữ?
2. Có 40 số nguyên từ 1 đến 40. Đếm số chia hết cho 2 hoặc 3.
3. Trong các số từ 1 đến 100, có bao nhiêu số chia hết cho ít nhất một trong 2, 3, 5?
4. Với ba tập `A,B,C`, hãy viết công thức đếm `|A∪B∪C|`.
5. Vì sao giao ba tập phải được cộng lại trong công thức ba tập?
6. Nếu `S₁=30`, `S₂=12`, `S₃=2` cho ba tập, kích thước hợp là bao nhiêu?
7. Với ba tập, hãy viết công thức đếm phần tử thuộc đúng một tập.
8. Có bao nhiêu hàm toàn ánh từ tập 3 phần tử đến tập 2 phần tử?
9. Có bao nhiêu derangement của 4 phần tử?
10. Với `m` tập, có bao nhiêu giao ứng với các tập chỉ số khác rỗng cần xét trong công thức tổng quát?

**Gợi ý trả lời:**

1. `18+14-7=25` sinh viên.
2. Có `⌊40/2⌋=20` số chia hết cho 2, `⌊40/3⌋=13` số chia hết cho 3, giao có `⌊40/6⌋=6`; kết quả `20+13-6=27`.
3. `50+33+20-16-10-6+3=74` số.
4. `|A|+|B|+|C|-|A∩B|-|A∩C|-|B∩C|+|A∩B∩C|`.
5. Một phần tử thuộc cả ba tập sau khi cộng tập riêng và trừ ba giao đôi đã có đóng góp 0; cộng giao ba giúp nó được tính đúng một lần.
6. `S₁-S₂+S₃=30-12+2=20`.
7. `|A|+|B|+|C|-2(|A∩B|+|A∩C|+|B∩C|)+3|A∩B∩C|`.
8. `2^3-C(2,1)·1^3+C(2,2)·0^3=8-2=6`.
9. `!4=4!(1-1+1/2-1/6+1/24)=9`.
10. `2^m-1` giao khác rỗng.

## Kết luận

Nguyên lý bù trừ đếm hợp của nhiều tập bằng cách cộng kích thước từng tập, trừ tổng các giao đôi, cộng tổng các giao ba và tiếp tục đổi dấu luân phiên. Chứng minh dựa trên việc một phần tử thuộc đúng `r` tập có đóng góp tổng cộng `Σ(-1)^(k+1)C(r,k)=1`. Từ công thức hợp, ta đếm được phần bù, số phần tử thuộc đúng hoặc ít nhất một số tập, hàm toàn ánh và hoán vị không có điểm bất động. Trong ứng dụng, bước quan trọng là xác định đúng các tập và tính chính xác kích thước các giao; đồng thời cần chú ý chi phí có thể tăng theo `2^m` khi số tập lớn.
