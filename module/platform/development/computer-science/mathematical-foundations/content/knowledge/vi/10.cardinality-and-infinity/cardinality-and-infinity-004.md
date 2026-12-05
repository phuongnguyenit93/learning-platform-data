# Tính đếm được của số nguyên và số hữu tỉ

Một tập hợp vô hạn không nhất thiết “lớn hơn” một tập hợp vô hạn khác theo cách ta thường hình dung khi đếm các phần tử hữu hạn. Chẳng hạn, tập số nguyên chứa toàn bộ số tự nhiên và còn có thêm các số âm, nhưng ta vẫn có thể liệt kê tất cả số nguyên theo một thứ tự sao cho mỗi số xuất hiện đúng một lần. Điều tương tự cũng đúng với số hữu tỉ, dù giữa hai số hữu tỉ bất kỳ luôn có vô số số hữu tỉ khác.

Khái niệm **đếm được** mô tả những tập có thể ghép từng phần tử với một số tự nhiên theo cách một-một và phủ hết tập. Bài học thuộc chương **Lực lượng và vô hạn** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi ta dùng cấu trúc tập hợp và ánh xạ để so sánh kích thước các tập vô hạn, lập luận về không gian dữ liệu và hiểu sự khác biệt giữa số lượng phần tử với cách các phần tử phân bố.

Sau bài học, bạn có thể:

- Định nghĩa tập hữu hạn, tập đếm được và tập đếm được vô hạn.
- Giải thích vì sao tập số nguyên `ℤ` là đếm được bằng một phép liệt kê không lặp.
- Xây dựng cách liệt kê số hữu tỉ `ℚ` bằng các phân số tối giản theo từng đường chéo hữu hạn.
- Chứng minh mỗi số hữu tỉ xuất hiện và chỉ xuất hiện một lần trong cách liệt kê đã xây dựng.
- Hiểu vì sao `ℤ` và `ℚ` có cùng lực lượng với tập số tự nhiên dù cách biểu diễn của chúng khác nhau.
- Phân biệt tính đếm được với tính dày đặc của một tập số trên trục số.

## 1. Lực lượng và khái niệm đếm được

Hai tập A và B có **cùng lực lượng** nếu tồn tại một song ánh giữa chúng. Song ánh là hàm vừa đơn ánh (hai đầu vào khác nhau cho hai đầu ra khác nhau) vừa toàn ánh (mọi phần tử của tập đích đều được đạt tới).

Ta viết:

\[
|A|=|B|
\]

khi A và B có cùng lực lượng. Với tập hữu hạn, điều này tương ứng với việc hai tập có cùng số phần tử. Với tập vô hạn, ta vẫn dùng song ánh để so sánh kích thước.

Đặt:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}.
\]

Một tập A được gọi là **đếm được vô hạn** (countably infinite) nếu tồn tại song ánh:

\[
f:\mathbb{N}_0\to A.
\]

Điều đó có nghĩa các phần tử của A có thể được liệt kê thành một dãy vô hạn:

\[
a_0,a_1,a_2,\ldots
\]

trong đó mỗi phần tử của A xuất hiện đúng một lần.

Trong nhiều tài liệu, từ **đếm được** (countable) được dùng theo nghĩa bao gồm cả tập hữu hạn và tập đếm được vô hạn. Theo quy ước này:

- Tập hữu hạn là đếm được.
- Tập đếm được vô hạn có song ánh với `ℕ₀`.
- Tập không đếm được (uncountable) là tập không hữu hạn và không có song ánh với `ℕ₀`.

Một số tài liệu dùng “đếm được” chỉ cho trường hợp đếm được vô hạn. Khi đọc tài liệu, cần kiểm tra quy ước; trong bài này, “đếm được vô hạn” luôn chỉ trường hợp có song ánh với `ℕ₀`.

### Liệt kê và song ánh

Một danh sách vô hạn chưa chắc là cách liệt kê hợp lệ. Muốn chứng minh A đếm được vô hạn, cần bảo đảm:

1. **Không bỏ sót:** mỗi phần tử của A xuất hiện ở một vị trí nào đó.
2. **Không lặp:** không có hai vị trí khác nhau chứa cùng một phần tử.

Hai điều kiện này chính là tính toàn ánh và đơn ánh của hàm từ `ℕ₀` đến A. Nếu chỉ chứng minh được mỗi phần tử xuất hiện ít nhất một lần, danh sách vẫn có thể lặp lại phần tử. Nếu danh sách không lặp nhưng bỏ sót một phần tử, nó chưa liệt kê hết A.

## 2. Tập số nguyên là đếm được vô hạn

Tập số tự nhiên `ℕ₀={0,1,2,...}` hiển nhiên có thể liệt kê theo thứ tự tăng dần. Tập số nguyên:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}
\]

có cả số âm và số dương. Nếu liệt kê số nguyên theo thứ tự tăng dần, ta không thể bắt đầu từ một số nguyên nhỏ nhất vì không có số nguyên nhỏ nhất. Ta cần xen kẽ số dương và số âm.

Một cách liệt kê là:

\[
0,1,-1,2,-2,3,-3,4,-4,\ldots
\]

Mỗi bước thêm một cặp số đối nhau. Cách liệt kê này bao phủ toàn bộ `ℤ` và không lặp.

### Xây dựng song ánh tường minh

Định nghĩa hàm `f:ℕ₀→ℤ` như sau:

\[
f(n)=
\begin{cases}
0,&n=0,\\
\dfrac{n+1}{2},&n\text{ lẻ},\\
-\dfrac{n}{2},&n>0\text{ chẵn}.
\end{cases}
\]

Một vài giá trị đầu:

| n | f(n) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | -1 |
| 3 | 2 |
| 4 | -2 |
| 5 | 3 |
| 6 | -3 |
| 7 | 4 |

Ta chứng minh f là song ánh.

**Đơn ánh:** `f(0)=0` chỉ xảy ra tại n=0. Với n dương lẻ, f(n) là số nguyên dương; với n dương chẵn, f(n) là số nguyên âm. Hai nhóm đầu ra không thể trùng nhau. Trong nhóm n lẻ, nếu `f(n₁)=f(n₂)` thì `(n₁+1)/2=(n₂+1)/2`, suy ra `n₁=n₂`. Trong nhóm n chẵn, nếu `−n₁/2=−n₂/2` thì `n₁=n₂`. Vậy f đơn ánh.

**Toàn ánh:** lấy một số nguyên z tùy ý.

- Nếu `z=0`, chọn `n=0`.
- Nếu `z>0`, chọn `n=2z−1`, là số lẻ. Khi đó `f(n)=((2z−1)+1)/2=z`.
- Nếu `z<0`, chọn `n=−2z`, là số chẵn dương. Khi đó `f(n)=−(−2z)/2=z`.

Mọi số nguyên đều có một phần tử trong `ℕ₀` được ánh xạ tới, nên f toàn ánh. Do đó:

\[
\boxed{|\mathbb{Z}|=|\mathbb{N}_0|.}
\]

Tập số nguyên là đếm được vô hạn, dù nó chứa cả một nửa âm và một nửa dương.

## 3. Vì sao số hữu tỉ khó liệt kê hơn?

Tập số hữu tỉ là:

\[
\mathbb{Q}=\left\{\frac{p}{q}\;\middle|\;p,q\in\mathbb{Z},\ q\ne0\right\}.
\]

Ta có thể chọn q dương bằng cách đổi dấu cả tử và mẫu nếu cần. Một số hữu tỉ có nhiều cách viết:

\[
\frac12=\frac24=\frac36=\frac{-1}{-2}.
\]

Nếu liệt kê tất cả cặp tử và mẫu mà không chuẩn hóa, cùng một số hữu tỉ sẽ xuất hiện nhiều lần. Để có một danh sách không lặp, ta dùng phân số tối giản với mẫu dương.

Mỗi số hữu tỉ dương có duy nhất một biểu diễn:

\[
\frac pq,\qquad p,q\in\mathbb{Z}_{>0},\qquad \gcd(p,q)=1.
\]

Điều kiện `gcd(p,q)=1` nghĩa là tử và mẫu nguyên tố cùng nhau. Đây là dạng phân số tối giản và mẫu được chọn dương để loại bỏ sự trùng lặp do đổi dấu.

Số hữu tỉ âm được biểu diễn duy nhất dưới dạng `−p/q` với p, q dương và nguyên tố cùng nhau. Số 0 chỉ xuất hiện một lần, với biểu diễn chuẩn `0/1`.

## 4. Liệt kê số hữu tỉ dương theo đường chéo

Ta xét các cặp số nguyên dương `(p,q)`, trong đó p là tử số và q là mẫu số. Mỗi cặp biểu diễn phân số `p/q`. Sắp xếp các cặp theo tổng `p+q` tăng dần; với cùng tổng, sắp xếp p tăng dần. Chỉ giữ lại các cặp nguyên tố cùng nhau.

Ta thu được các đường chéo hữu hạn:

| Tổng p+q | Các cặp (p,q) nguyên tố cùng nhau | Phân số tương ứng |
|---:|---|---|
| 2 | (1,1) | 1 |
| 3 | (1,2), (2,1) | 1/2, 2 |
| 4 | (1,3), (3,1) | 1/3, 3 |
| 5 | (1,4), (2,3), (3,2), (4,1) | 1/4, 2/3, 3/2, 4 |
| 6 | (1,5), (5,1) | 1/5, 5 |

Ở tổng 4, cặp `(2,2)` bị loại vì `gcd(2,2)=2`, nên `2/2` không phải biểu diễn tối giản. Tương tự, các cặp như `(2,4)` bị loại vì cùng biểu diễn một phân số đã có ở dạng tối giản `1/2`.

Các đường chéo tiếp tục vô hạn. Mỗi đường chéo chỉ có hữu hạn cặp vì với tổng s cố định, p chỉ nhận các giá trị nguyên từ 1 đến s−1 và `q=s−p`.

### Vì sao cách liệt kê này không bỏ sót số hữu tỉ dương?

Lấy một số hữu tỉ dương bất kỳ r. Viết r dưới dạng tối giản:

\[
r=\frac pq,\qquad p,q\ge1,\qquad\gcd(p,q)=1.
\]

Đặt `s=p+q`. Vì p và q đều là số nguyên dương, s là một số nguyên hữu hạn lớn hơn hoặc bằng 2. Cặp `(p,q)` sẽ xuất hiện trên đường chéo có tổng s. Do `gcd(p,q)=1`, cặp đó không bị loại. Vì vậy r xuất hiện trong danh sách.

### Vì sao cách liệt kê không lặp số hữu tỉ dương?

Mỗi phân số được đưa vào danh sách đều ở dạng tối giản và có mẫu dương. Nếu hai cặp `(p,q)` và `(a,b)` biểu diễn cùng một số hữu tỉ:

\[
\frac pq=\frac ab,
\]

và cả hai cặp đều là số nguyên dương nguyên tố cùng nhau, tính duy nhất của phân số tối giản cho ta `p=a` và `q=b`. Do đó hai cặp không thể là hai cặp khác nhau. Mỗi số hữu tỉ dương chỉ xuất hiện một lần.

Ta đã xây dựng được một danh sách vô hạn không lặp và bao phủ toàn bộ `ℚ_{>0}`. Vì vậy tập số hữu tỉ dương là đếm được vô hạn.

## 5. Liệt kê toàn bộ số hữu tỉ

Gọi dãy số hữu tỉ dương vừa xây dựng là:

\[
r_1,r_2,r_3,\ldots
\]

Ta tạo một dãy bao phủ cả số 0, số hữu tỉ dương và số hữu tỉ âm bằng cách xen kẽ mỗi số dương với số đối của nó:

\[
0,r_1,-r_1,r_2,-r_2,r_3,-r_3,\ldots
\]

Ví dụ, một vài phần tử đầu có thể là:

\[
0,1,-1,\frac12,-\frac12,2,-2,\frac13,-\frac13,3,-3,\ldots
\]

Thứ tự các phân số dương ở đây là thứ tự đường chéo đã chọn, không phải thứ tự tăng dần theo giá trị số. Điều đó không ảnh hưởng đến tính đếm được; một phép liệt kê chỉ cần bao phủ mỗi phần tử đúng một lần.

### Chứng minh bao phủ và không lặp

**Bao phủ:** mọi số hữu tỉ x thuộc đúng một trong ba trường hợp:

- `x=0`, xuất hiện ở phần tử đầu tiên.
- `x>0`, xuất hiện trong dãy `r₁,r₂,...` vì cách liệt kê đường chéo bao phủ mọi số hữu tỉ dương.
- `x<0`, khi đó `−x>0` xuất hiện ở một vị trí `rₖ`; số đối `−rₖ=x` được đặt ngay sau nó.

**Không lặp:** số 0 chỉ xuất hiện một lần. Các số dương không lặp vì mỗi phân số tối giản xuất hiện đúng một lần. Các số âm cũng không lặp vì lấy số đối là phép biến đổi một-một. Số dương không thể trùng số âm và không số nào khác 0 có thể trùng số 0.

Vì vậy ta có một song ánh giữa `ℕ₀` và `ℚ`:

\[
\boxed{|\mathbb{Q}|=|\mathbb{N}_0|.}
\]

Tập số hữu tỉ là đếm được vô hạn.

## 6. Một cách nhìn khác: tích Descartes của hai tập đếm được

Mỗi số hữu tỉ có thể được biểu diễn bằng một cặp số nguyên `(p,q)` với `q≠0`. Điều này gợi ý xem xét tích `ℤ×(ℤ\{0})`.

Nếu A và B là hai tập đếm được vô hạn, tích Descartes `A×B` cũng đếm được vô hạn. Với `ℕ₀×ℕ₀`, ta có thể liệt kê các cặp theo đường chéo:

\[
(0,0),
(0,1),(1,0),
(0,2),(1,1),(2,0),
(0,3),(1,2),(2,1),(3,0),\ldots
\]

Mỗi đường chéo `i+j=s` có hữu hạn cặp. Khi đi qua các đường chéo theo thứ tự s tăng dần, mọi cặp số tự nhiên đều xuất hiện.

Vì `ℤ` đếm được và `ℤ\{0}` cũng đếm được, các cặp `(p,q)` với q khác 0 có thể được liệt kê. Tập số hữu tỉ là ảnh của tập cặp này qua ánh xạ:

\[
\varphi(p,q)=\frac pq.
\]

Ảnh của một tập đếm được qua một hàm cũng đếm được hoặc hữu hạn, vì ta có thể lấy danh sách các đầu vào rồi ánh xạ từng phần tử sang đầu ra; nếu có đầu ra lặp thì bỏ các lần lặp. Do đó `ℚ` đếm được.

Lập luận này ngắn gọn, nhưng phép liệt kê bằng phân số tối giản ở các phần trước còn cho thấy rõ cách tránh lặp và tạo một song ánh tường minh.

## 7. Vì sao tính đếm được của số hữu tỉ đáng chú ý?

Một điều dễ gây ngạc nhiên là số hữu tỉ nằm dày đặc trên trục số nhưng vẫn đếm được. Hai tính chất này nói về hai khía cạnh khác nhau.

- **Đếm được:** có thể liệt kê tất cả phần tử trong một dãy theo chỉ số tự nhiên.
- **Dày đặc trong ℝ:** giữa hai số thực phân biệt bất kỳ luôn có ít nhất một số hữu tỉ.

Thực ra giữa hai số thực `a<b` có vô hạn số hữu tỉ. Ta có thể thấy sự tồn tại của một số hữu tỉ bằng cách chọn số nguyên dương n đủ lớn sao cho `n(b−a)>1`. Chọn số nguyên m là số nguyên nhỏ nhất lớn hơn `na`; khi đó:

\[
na<m\le na+1<nb.
\]

Chia cho n dương:

\[
a<\frac mn<b.
\]

Vậy có một số hữu tỉ nằm giữa a và b. Bằng cách tiếp tục chia nhỏ khoảng hoặc chọn các mẫu số lớn hơn, ta có thể tìm được vô hạn số hữu tỉ trong khoảng đó.

Do đó, việc có thể tìm thấy số hữu tỉ trong mọi khoảng nhỏ không có nghĩa tập số hữu tỉ không đếm được. “Dày đặc” mô tả vị trí tương đối của các phần tử; “đếm được” mô tả cách ghép các phần tử với số tự nhiên.

## 8. So sánh số nguyên và số hữu tỉ

Ta đã chứng minh cả hai tập đều có song ánh với `ℕ₀`:

\[
|\mathbb{Z}|=|\mathbb{N}_0|,
\qquad
|\mathbb{Q}|=|\mathbb{N}_0|.
\]

Theo tính bắc cầu của quan hệ cùng lực lượng:

\[
\boxed{|\mathbb{Z}|=|\mathbb{Q}|.}
\]

Vì vậy, tập số nguyên và tập số hữu tỉ có cùng lực lượng đếm được vô hạn.

Kết quả này không có nghĩa hai tập bằng nhau. Ta có `ℤ⊊ℚ` vì mọi số nguyên đều là số hữu tỉ (`n=n/1`), nhưng tồn tại số hữu tỉ không phải số nguyên, chẳng hạn `1/2`. Hai tập khác nhau vẫn có thể có cùng lực lượng vô hạn.

Đây là một khác biệt quan trọng so với tập hữu hạn. Với tập hữu hạn, một tập con thực sự luôn có ít phần tử hơn tập gốc. Với tập vô hạn, một tập có thể có cùng lực lượng với một tập con thực sự của nó. Ví dụ, ánh xạ:

\[
f:\mathbb{N}_0\to\{2,4,6,8,\ldots\},\qquad f(n)=2n+2
\]

là song ánh. Vì vậy tập các số chẵn dương có cùng lực lượng với `ℕ₀`, dù nó là tập con thực sự của `ℕ₀`.

## 9. Thuật toán liệt kê số hữu tỉ

Ý tưởng đường chéo có thể được chuyển thành thuật toán sinh dãy số hữu tỉ dương. Ta duyệt tổng `s=p+q` tăng dần, rồi duyệt p từ 1 đến s−1; đặt `q=s−p`. Chỉ phát ra phân số nếu p và q nguyên tố cùng nhau.

```text
enumeratePositiveRationals():
    for s = 2, 3, 4, ...:
        for p = 1 to s - 1:
            q = s - p
            if gcd(p, q) == 1:
                emit p / q
```

Để liệt kê toàn bộ số hữu tỉ, có thể phát ra 0 trước, rồi với mỗi phân số dương được sinh ra, phát lần lượt phân số đó và số đối của nó:

```text
enumerateRationals():
    emit 0
    for r in enumeratePositiveRationals():
        emit r
        emit -r
```

Đây là thuật toán liệt kê vô hạn: sau hữu hạn bước, nó chỉ phát ra một đoạn đầu của dãy. Nó không kết thúc bằng một danh sách hữu hạn vì tập số hữu tỉ vô hạn. Tuy nhiên, mỗi số hữu tỉ cố định sẽ xuất hiện sau hữu hạn bước vì phân số tối giản của nó có tổng tử và mẫu hữu hạn.

### Vì sao mỗi phần tử xuất hiện sau hữu hạn bước?

Với số hữu tỉ dương `p/q` đã tối giản, tổng `s=p+q` là một số nguyên hữu hạn. Thuật toán sẽ hoàn tất các đường chéo có tổng nhỏ hơn s rồi duyệt đến cặp `(p,q)` trên đường chéo s. Mỗi đường chéo có hữu hạn cặp, nên cặp đó được xử lý sau hữu hạn bước.

Điều này là khác biệt quan trọng giữa “có một quy tắc liệt kê” và “một chương trình chạy hữu hạn có thể in hết tập”. Với tập đếm được vô hạn, không có thời điểm hữu hạn nào mà thuật toán đã in xong tất cả phần tử.

## 10. Những lỗi thường gặp

- **Chỉ viết một danh sách mà không chứng minh bao phủ:** một vài số đầu không đủ chứng minh tất cả phần tử đều xuất hiện.
- **Liệt kê số nguyên theo thứ tự tăng dần:** không thể bắt đầu từ số nguyên nhỏ nhất vì `ℤ` không có số nhỏ nhất.
- **Liệt kê mọi phân số mà không xử lý trùng lặp:** `1/2`, `2/4` và `3/6` là cùng một số hữu tỉ.
- **Không cố định dấu của mẫu:** cùng một số có thể được viết với tử và mẫu cùng đổi dấu.
- **Quên số 0:** khi liệt kê số hữu tỉ, cần thêm 0 riêng vì không có biểu diễn `p/q` với p dương.
- **Chỉ liệt kê số hữu tỉ dương:** cần thêm các số âm bằng cách lấy số đối.
- **Nhầm đường chéo với thứ tự giá trị:** dãy được liệt kê không cần tăng dần theo giá trị số.
- **Nhầm dày đặc với không đếm được:** một tập có thể dày đặc trên trục số mà vẫn đếm được.
- **Cho rằng tập con thực sự luôn có lực lượng nhỏ hơn:** tính chất này đúng cho tập hữu hạn, không đúng nói chung cho tập vô hạn.
- **Nói thuật toán liệt kê vô hạn sẽ kết thúc:** mỗi phần tử xuất hiện sau hữu hạn bước, nhưng toàn bộ quá trình không kết thúc trong hữu hạn bước.

## 11. Quy trình chứng minh một tập là đếm được

Khi được yêu cầu chứng minh tập A đếm được vô hạn, hãy cân nhắc quy trình:

1. **Chọn tập chuẩn:** thường là `ℕ₀`, vì đây là tập chỉ số tự nhiên.
2. **Xây dựng cách liệt kê hoặc ánh xạ:** định nghĩa một hàm từ `ℕ₀` đến A.
3. **Chứng minh không lặp:** kiểm tra tính đơn ánh, hoặc chứng minh hai vị trí khác nhau không thể cho cùng phần tử.
4. **Chứng minh không bỏ sót:** lấy phần tử tùy ý của A và tìm một chỉ số được ánh xạ tới nó.
5. **Kết luận song ánh:** nếu cả hai điều kiện đúng, A có cùng lực lượng với `ℕ₀`.

Nếu chỉ xây dựng được một ánh xạ đơn ánh từ A vào `ℕ₀`, ta đã chứng minh A không lớn hơn một tập đếm được và do đó A hữu hạn hoặc đếm được. Nếu A vô hạn, kết luận A đếm được vô hạn. Nếu xây dựng được song ánh, kết luận trực tiếp hơn.

## 12. Bài tập tự kiểm tra

**Bài 1 – Ánh xạ số nguyên.** Viết sáu giá trị đầu của hàm `f:ℕ₀→ℤ` trong bài. Với số nguyên `−8`, hãy tìm chỉ số n sao cho `f(n)=−8`. Với số nguyên 11, tìm chỉ số tương ứng.

**Bài 2 – Chứng minh song ánh.** Trình bày riêng chứng minh đơn ánh và toàn ánh của ánh xạ liệt kê số nguyên. Vì sao cần cả hai tính chất?

**Bài 3 – Phân số tối giản.** Giải thích vì sao điều kiện `gcd(p,q)=1` cùng với `q>0` giúp mỗi số hữu tỉ có đúng một biểu diễn chuẩn. Nêu một số biểu diễn khác nhau của `3/5` và dạng tối giản.

**Bài 4 – Đường chéo.** Liệt kê tất cả cặp `(p,q)` nguyên tố cùng nhau trên các đường chéo `p+q=2`, `3`, `4`, `5` và viết các phân số tương ứng.

**Bài 5 – Vị trí của một số hữu tỉ.** Số `7/5` xuất hiện ở đường chéo nào trong cách liệt kê số hữu tỉ dương? Trước nó có bao nhiêu cặp nguyên tố cùng nhau được phát ra? Hãy xác định thứ tự của nó trong dãy số hữu tỉ dương.

**Bài 6 – Bao phủ số âm.** Giải thích vì sao nếu mọi số hữu tỉ dương xuất hiện đúng một lần trong dãy `r₁,r₂,...`, thì dãy `0,r₁,−r₁,r₂,−r₂,...` bao phủ mọi số hữu tỉ đúng một lần.

**Bài 7 – Đếm được và dày đặc.** Giải thích bằng lời sự khác nhau giữa “tập số hữu tỉ đếm được” và “tập số hữu tỉ dày đặc trong số thực”. Vì sao hai mệnh đề này không mâu thuẫn?

**Bài tập tổng hợp:** Một hệ thống cần sinh lần lượt mọi tỷ lệ dương có thể biểu diễn bằng phân số, sau đó tạo cả giá trị âm và 0 để kiểm thử bộ xử lý số. Hãy thiết kế cách sinh dựa trên cặp tử/mẫu tối giản theo đường chéo; giải thích cách tránh lặp, chứng minh mọi tỷ lệ hữu tỉ đều xuất hiện sau hữu hạn bước và chỉ ra vì sao tiến trình tổng thể không thể kết thúc bằng một danh sách hữu hạn.

Số nguyên và số hữu tỉ đều là những tập đếm được vô hạn. Điều cốt lõi của chứng minh không nằm ở việc viết ra vài phần tử đầu, mà ở việc xây dựng một cách đánh số có thể tiếp tục vô hạn, không lặp và không bỏ sót. Với số nguyên, ta xen kẽ số dương và âm; với số hữu tỉ, ta chuẩn hóa phân số rồi duyệt các cặp theo những đường chéo hữu hạn.
