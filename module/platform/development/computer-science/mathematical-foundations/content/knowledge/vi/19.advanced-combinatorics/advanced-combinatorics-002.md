# Nhị thức Newton và hệ số nhị thức

Khi khai triển `(x+y)^n`, số hạng xuất hiện theo một quy luật rất đều: hệ số lần lượt là `1`, `n`, `C(n,2)`, ..., `1`. Những hệ số này được gọi là **hệ số nhị thức**. Chúng đếm số cách chọn một số phần tử từ một tập hữu hạn, đồng thời quyết định hệ số của từng số hạng trong khai triển lũy thừa của tổng hai biểu thức.

**Nhị thức Newton** biến một lũy thừa có nhiều phép nhân thành tổng hữu hạn có công thức trực tiếp. Kết quả này kết nối đại số với tổ hợp: cùng một con số `C(n,k)` vừa đếm số tập con kích thước k, vừa cho biết có bao nhiêu cách chọn k thừa số để lấy y khi khai triển tích n thừa số `(x+y)`.

Bài học thuộc chương **Tổ hợp nâng cao** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Kiến thức này hỗ trợ đếm cấu hình, tìm hệ số của đa thức, chứng minh các đồng nhất thức tổ hợp và mô hình hóa số trường hợp trong thuật toán.

Sau bài học, bạn có thể:

- Định nghĩa và tính hệ số nhị thức `C(n,k)`.
- Sử dụng tam giác Pascal và công thức truy hồi để tính hệ số nhị thức.
- Phát biểu và chứng minh định lý nhị thức Newton cho số mũ nguyên không âm.
- Khai triển một nhị thức và tìm hệ số của một đơn thức cụ thể.
- Sử dụng các đồng nhất thức cơ bản của hệ số nhị thức.
- Áp dụng nhị thức Newton vào bài toán đếm, xác suất nhị thức và phân tích thuật toán.

## 1. Hệ số nhị thức là gì?

Với số nguyên n không âm và số nguyên k thỏa `0≤k≤n`, **hệ số nhị thức** (binomial coefficient) được định nghĩa:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

Ký hiệu `n!` là giai thừa của n:

\[
n!=n(n-1)(n-2)\cdots2\cdot1,
\qquad 0!=1.
\]

Hệ số nhị thức `C(n,k)` đếm số cách chọn một tập con gồm k phần tử từ tập có n phần tử phân biệt, khi không xét thứ tự và không chọn lặp.

Ví dụ, số cách chọn 2 người từ 5 người là:

\[
\binom52=\frac{5!}{2!3!}=10.
\]

Mỗi nhóm hai người chỉ được tính một lần; nhóm An–Bình giống nhóm Bình–An.

### Một số trường hợp đặc biệt

Với n không âm:

\[
\binom n0=1,\qquad \binom nn=1,
\]

vì chỉ có một cách chọn tập rỗng hoặc chọn toàn bộ n phần tử. Ngoài ra:

\[
\binom n1=n,\qquad \binom n{n-1}=n.
\]

Theo quy ước mở rộng thường dùng trong các công thức truy hồi, ta đặt:

\[
\binom nk=0\quad\text{khi }k<0\text{ hoặc }k>n.
\]

Quy ước này giúp viết công thức Pascal gọn hơn mà không phải tách riêng mọi trường hợp ở biên.

## 2. Tính chất đối xứng của hệ số nhị thức

Từ công thức giai thừa:

\[
\binom nk
=\frac{n!}{k!(n-k)!}
=\frac{n!}{(n-k)!k!}
=\binom n{n-k}.
\]

Do đó:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Ý nghĩa tổ hợp cũng rất trực quan: chọn k phần tử để đưa vào nhóm tương đương với chọn `n−k` phần tử để ở ngoài nhóm. Hai thao tác xác định cùng một tập con.

Ví dụ:

\[
\binom{10}{3}=\binom{10}{7}=120.
\]

Khi tính toán, ta thường dùng `k=min(k,n−k)` để giảm số phép nhân trong công thức.

## 3. Công thức Pascal

Hệ số nhị thức thỏa mãn **đồng nhất thức Pascal**:

\[
\boxed{\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}}
\]

với `n≥1` và quy ước hệ số nằm ngoài miền hợp lệ bằng 0.

### Chứng minh bằng cách phân loại tập con

Xét một tập có n phần tử và chọn một phần tử đặc biệt a. Muốn chọn tập con gồm k phần tử, có hai trường hợp loại trừ nhau:

1. **Có chứa a:** đã chọn a, còn phải chọn `k−1` phần tử trong `n−1` phần tử còn lại. Có `C(n−1,k−1)` cách.
2. **Không chứa a:** chọn cả k phần tử từ `n−1` phần tử còn lại. Có `C(n−1,k)` cách.

Hai trường hợp bao phủ mọi tập con kích thước k và không giao nhau. Theo quy tắc cộng:

\[
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

### Tam giác Pascal

Ta có thể dùng công thức Pascal để xây dựng các hàng hệ số nhị thức. Hai đầu mỗi hàng bằng 1; mỗi số ở giữa bằng tổng hai số ngay phía trên nó.

```text
n = 0:                 1
n = 1:               1   1
n = 2:             1   2   1
n = 3:           1   3   3   1
n = 4:         1   4   6   4   1
n = 5:       1   5  10  10   5   1
n = 6:     1   6  15  20  15   6   1
```

Hàng n chứa các hệ số:

\[
\binom n0,\binom n1,\ldots,\binom nn.
\]

Ví dụ, hàng n=5 là `1,5,10,10,5,1`, nên:

\[
(x+y)^5=x^5+5x^4y+10x^3y^2
+10x^2y^3+5xy^4+y^5.
\]

## 4. Định lý nhị thức Newton

Với hai biến hoặc hai biểu thức giao hoán x,y và số nguyên n không âm, **định lý nhị thức Newton** phát biểu:

\[
\boxed{
(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
}
\]

Viết khai triển theo từng số hạng:

\[
\begin{aligned}
(x+y)^n={}&\binom n0x^n
+\binom n1x^{n-1}y\\
&+\binom n2x^{n-2}y^2+\cdots\\
&+\binom n{n-1}xy^{n-1}+\binom nny^n.
\end{aligned}
\]

Ở số hạng thứ k:

- Hệ số là `C(n,k)`.
- Số mũ của x là `n−k`.
- Số mũ của y là k.
- Tổng hai số mũ luôn bằng n.

Vì k chạy từ 0 đến n, khai triển có đúng `n+1` số hạng trước khi có thể gộp các số hạng đồng dạng.

### Ví dụ: khai triển `(x+2y)^4`

Áp dụng định lý:

\[
(x+2y)^4=\sum_{k=0}^{4}\binom4k x^{4-k}(2y)^k.
\]

Tính từng số hạng:

\[
\begin{aligned}
(x+2y)^4={}&x^4+4x^3(2y)+6x^2(2y)^2\\
&+4x(2y)^3+(2y)^4\\
={}&x^4+8x^3y+24x^2y^2\\
&+32xy^3+16y^4.
\end{aligned}
\]

Hãy chú ý rằng hệ số 4, 6, 4 đến từ hàng n=4 của tam giác Pascal; hệ số 2 trong `2y` tiếp tục được nâng lên lũy thừa k.

### Ví dụ: khai triển có dấu trừ

Với `(2x−3y)^4`, xem biểu thức là `(2x+(-3y))^4`:

\[
\begin{aligned}
(2x-3y)^4={}&(2x)^4+4(2x)^3(-3y)\\
&+6(2x)^2(-3y)^2+4(2x)(-3y)^3\\
&+(-3y)^4\\
={}&16x^4-96x^3y+216x^2y^2\\
&-216xy^3+81y^4.
\end{aligned}
\]

Dấu của số hạng phụ thuộc vào lũy thừa k của `−3y`: k chẵn cho dấu dương, k lẻ cho dấu âm.

## 5. Chứng minh nhị thức Newton bằng cách đếm

Ta có:

\[
(x+y)^n=(x+y)(x+y)\cdots(x+y)
\]

gồm n thừa số giống nhau.

Khi khai triển tích, mỗi số hạng được tạo bằng cách chọn x hoặc y từ từng thừa số. Muốn tạo ra đơn thức:

\[
x^{n-k}y^k,
\]

ta phải chọn y từ đúng k thừa số và chọn x từ `n−k` thừa số còn lại.

Số cách chọn k thừa số trong n thừa số để lấy y là:

\[
\binom nk.
\]

Mỗi cách chọn tạo ra cùng đơn thức `x^(n−k)y^k`. Vì vậy hệ số của đơn thức này chính là `C(n,k)`. Cộng tất cả các khả năng từ k=0 đến k=n, ta được:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nkx^{n-k}y^k.
\]

Đây là chứng minh tổ hợp: hệ số nhị thức xuất hiện vì nó đếm số cách chọn những thừa số đóng góp y.

## 6. Chứng minh nhị thức Newton bằng quy nạp

Ta cũng có thể chứng minh công thức bằng quy nạp theo n.

### Cơ sở quy nạp

Với `n=0`:

\[
(x+y)^0=1.
\]

Vế phải cũng bằng:

\[
\sum_{k=0}^{0}\binom0k x^{0-k}y^k=1.
\]

Vậy công thức đúng với n=0.

### Bước quy nạp

Giả sử công thức đúng với n:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nkx^{n-k}y^k.
\]

Nhân hai vế với `(x+y)`:

\[
\begin{aligned}
(x+y)^{n+1}
&=(x+y)\sum_{k=0}^{n}\binom nkx^{n-k}y^k\\
&=\sum_{k=0}^{n}\binom nkx^{n+1-k}y^k\\
&\quad+\sum_{k=0}^{n}\binom nkx^{n-k}y^{k+1}.
\end{aligned}
\]

Đổi chỉ số ở tổng thứ hai bằng cách đặt `j=k+1`, rồi gộp các số hạng có cùng lũy thừa:

\[
\begin{aligned}
(x+y)^{n+1}
={}&x^{n+1}+y^{n+1}\\
&+\sum_{k=1}^{n}
\left(\binom nk+\binom n{k-1}\right)
x^{n+1-k}y^k.
\end{aligned}
\]

Theo công thức Pascal:

\[
\binom nk+\binom n{k-1}=\binom{n+1}{k}.
\]

Hai số hạng biên cũng có hệ số 1, bằng `C(n+1,0)` và `C(n+1,n+1)`. Do đó:

\[
(x+y)^{n+1}
=\sum_{k=0}^{n+1}\binom{n+1}{k}x^{n+1-k}y^k.
\]

Bước quy nạp hoàn tất. Theo nguyên lý quy nạp toán học, định lý đúng với mọi số nguyên n không âm.

## 7. Tìm hệ số của một đơn thức

Định lý nhị thức cho biết trực tiếp hệ số mà không cần khai triển toàn bộ biểu thức.

Trong:

\[
(ax+by)^n,
\]

số hạng tổng quát là:

\[
\binom nk(ax)^{n-k}(by)^k
=\binom nk a^{n-k}b^k x^{n-k}y^k.
\]

Vì vậy, hệ số của `x^(n−k)y^k` là:

\[
\boxed{\binom nk a^{n-k}b^k.}
\]

Nếu cần tìm hệ số của `x^r y^s`, trước hết kiểm tra `r+s=n`. Nếu tổng số mũ không bằng n, đơn thức đó không xuất hiện trong khai triển nhị thức bậc n.

### Ví dụ: hệ số của `x³y²` trong `(x+2y)^5`

Ta có `n=5`, số mũ của y là `k=2`, nên hệ số là:

\[
\binom52\cdot1^{3}\cdot2^2
=10\cdot4=40.
\]

Vậy hệ số cần tìm là 40.

### Ví dụ: hệ số của `x²` trong `(3x+2)^4`

Muốn có `x²`, ta chọn hai thừa số đóng góp `3x`, tức k theo số mũ của hằng số 2 là 2:

\[
\binom42(3x)^2 2^2
=6\cdot9\cdot4\,x^2
=216x^2.
\]

Hệ số của `x²` là 216.

### Ví dụ: hệ số của `x⁴y³` trong `(2x−y)^7`

Ở đây tổng số mũ là `4+3=7`, phù hợp với bậc nhị thức. Số mũ của `−y` là 3:

\[
\binom73(2x)^4(-y)^3
=35\cdot16\cdot(-1)x^4y^3.
\]

Hệ số là `−560`.

## 8. Các đồng nhất thức quan trọng

Nhị thức Newton tạo ra nhiều đẳng thức hữu ích bằng cách thay giá trị cụ thể cho x và y.

### Tổng các hệ số trong một hàng

Đặt `x=1`, `y=1`:

\[
2^n=(1+1)^n
=\sum_{k=0}^{n}\binom nk.
\]

Do đó:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Ý nghĩa tổ hợp: một tập có n phần tử có `2ⁿ` tập con, vì mỗi phần tử hoặc được chọn hoặc không được chọn.

### Tổng luân phiên

Đặt `x=1`, `y=−1`:

\[
0=(1-1)^n
=\sum_{k=0}^{n}(-1)^k\binom nk
\]

với `n≥1`. Vì vậy:

\[
\boxed{\sum_{k=0}^{n}(-1)^k\binom nk=0\quad(n\ge1).}
\]

Kết quả này cũng nói rằng tổng các hệ số ở vị trí chẵn bằng tổng các hệ số ở vị trí lẻ trong hàng n của tam giác Pascal.

### Tổng có trọng số k

Lấy đạo hàm hai vế của:

\[
(1+x)^n=\sum_{k=0}^{n}\binom nkx^k
\]

theo x:

\[
n(1+x)^{n-1}
=\sum_{k=1}^{n}k\binom nkx^{k-1}.
\]

Đặt `x=1`:

\[
\boxed{\sum_{k=0}^{n}k\binom nk=n2^{n-1}}
\]

với `n≥1`. Công thức đếm tổng số cặp `(S,a)`, trong đó S là tập con của một tập n phần tử và a là một phần tử được đánh dấu thuộc S: có n lựa chọn cho a và `2^(n−1)` cách chọn các phần tử còn lại.

### Đồng nhất thức Vandermonde

Với các số nguyên không âm r,s và k, ta có:

\[
\boxed{
\sum_{j=0}^{k}\binom rj\binom s{k-j}
=\binom{r+s}{k}.
}
\]

Nếu chỉ số nằm ngoài miền hợp lệ, hệ số nhị thức tương ứng bằng 0 theo quy ước đã nêu.

Chứng minh bằng cách đếm: có hai tập rời nhau, một tập gồm r phần tử và một tập gồm s phần tử. Muốn chọn k phần tử từ hợp của chúng, ta chọn j phần tử từ tập thứ nhất và `k−j` phần tử từ tập thứ hai. Cộng theo mọi j cho ta vế trái. Chọn trực tiếp k phần tử từ tổng cộng `r+s` phần tử cho vế phải. Hai cách đếm cùng một tập đối tượng.

## 9. Hệ số nhị thức trong đếm tập con và phân hoạch trường hợp

Vì `C(n,k)` đếm số tập con kích thước k, ta có thể phân loại tất cả tập con theo số phần tử được chọn:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

Ví dụ, một tập có 4 phần tử có:

- 1 tập con kích thước 0.
- 4 tập con kích thước 1.
- 6 tập con kích thước 2.
- 4 tập con kích thước 3.
- 1 tập con kích thước 4.

Tổng là `1+4+6+4+1=16=2⁴` tập con.

Đây là ví dụ của **phân hoạch trường hợp**: mọi tập con thuộc đúng một nhóm theo kích thước của nó. Các nhóm không giao nhau và bao phủ toàn bộ tập lũy thừa.

### Đếm tập con có kích thước chẵn và lẻ

Với `n≥1`, số tập con kích thước chẵn bằng số tập con kích thước lẻ. Từ tổng luân phiên:

\[
\sum_{k\text{ chẵn}}\binom nk
-\sum_{k\text{ lẻ}}\binom nk=0.
\]

Kết hợp với tổng tất cả tập con bằng `2ⁿ`, ta suy ra mỗi loại có:

\[
2^{n-1}
\]

tập con. Có thể ghép mỗi tập con không chứa một phần tử cố định a với tập thu được khi thêm a; phép ghép này đổi tính chẵn/lẻ của kích thước và tạo thành song ánh giữa hai nhóm.

## 10. Ứng dụng trong xác suất nhị thức

Giả sử thực hiện n phép thử độc lập, mỗi phép thử có hai kết quả: thành công với xác suất p và thất bại với xác suất `1−p`. Gọi X là số lần thành công. Để có đúng k lần thành công:

1. Chọn k vị trí trong n phép thử làm vị trí thành công: có `C(n,k)` cách.
2. Với mỗi cách chọn, xác suất của chuỗi kết quả đó là `p^k(1−p)^(n−k)`.

Vì các chuỗi kết quả loại trừ nhau, ta có phân phối nhị thức:

\[
\boxed{P(X=k)=\binom nkp^k(1-p)^{n-k}.}
\]

Đây là một ứng dụng trực tiếp của hệ số nhị thức: nó đếm số vị trí có thể đặt k lần thành công.

Ví dụ, tung một đồng xu cân bằng 5 lần. Xác suất có đúng 2 lần xuất hiện mặt ngửa là:

\[
P(X=2)=\binom52\left(\frac12\right)^2
\left(\frac12\right)^3
=10\cdot\frac1{32}=\frac{10}{32}=\frac5{16}.
\]

Điều kiện độc lập và xác suất thành công p giống nhau ở mỗi phép thử là quan trọng. Nếu các phép thử phụ thuộc hoặc xác suất thành công thay đổi, công thức nhị thức này không còn áp dụng trực tiếp.

## 11. Tính hệ số nhị thức trong chương trình

Có thể tính `C(n,k)` trực tiếp từ giai thừa:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

Nhưng tính riêng ba giai thừa có thể tạo số trung gian rất lớn. Một cách tính hiệu quả hơn dùng tính đối xứng và nhân chia lần lượt:

```text
binomial(n, k):
    if k < 0 or k > n:
        return 0

    k = min(k, n - k)
    result = 1

    for i = 1 to k:
        result = (result * (n - k + i)) // i

    return result
```

Với số nguyên chính xác, phép chia ở mỗi vòng là phép chia hết vì sau vòng i, kết quả bằng:

\[
\binom{n-k+i}{i}.
\]

Thuật toán thực hiện O(k) bước số học, với `k=min(k,n−k)`. Trong ngôn ngữ lập trình dùng số nguyên có độ rộng cố định, kết quả có thể vượt phạm vi kiểu số; cần dùng số nguyên lớn hoặc kiểm tra tràn. Nếu cần tính nhiều hệ số trong cùng một hàng, có thể xây tam giác Pascal bằng quy hoạch động.

### Xây tam giác Pascal bằng quy hoạch động

```text
pascalRow(n):
    C[0..n] = 0
    C[0] = 1

    for i = 1 to n:
        for k = i down to 1:
            C[k] = C[k] + C[k - 1]

    return C[0..n]
```

Vòng trong chạy giảm dần để giá trị `C[k−1]` vẫn thuộc hàng trước khi được cập nhật. Nếu chạy tăng dần trên cùng mảng một chiều, giá trị vừa cập nhật có thể bị dùng lại trong cùng hàng và tạo ra kết quả sai.

## 12. Những lỗi thường gặp

- **Nhầm `C(n,k)` với chỉnh hợp:** hệ số nhị thức đếm nhóm không xét thứ tự; chỉnh hợp đếm dãy có thứ tự.
- **Quên điều kiện `0≤k≤n`:** nếu dùng quy ước mở rộng, hệ số ngoài miền bằng 0.
- **Đảo số mũ trong số hạng tổng quát:** với chỉ số k, số mũ của x là `n−k`, của y là k.
- **Bỏ hệ số từ biểu thức bên trong:** trong `(ax+by)^n`, số hạng có thêm `a^(n−k)b^k`.
- **Sai dấu khi có nhị thức trừ:** phải dùng `(-y)^k`, nên dấu luân phiên theo k.
- **Tìm hệ số mà khai triển toàn bộ không cần thiết:** xác định số mũ trước rồi lấy đúng một số hạng tổng quát.
- **Quên tổng số mũ:** mọi đơn thức trong khai triển `(x+y)^n` có tổng số mũ bằng n.
- **Nhầm hàng Pascal:** hàng n có n+1 phần tử, bắt đầu ở `C(n,0)` và kết thúc ở `C(n,n)`.
- **Dùng tổng luân phiên với n=0:** `(1−1)^0=1`; kết luận tổng luân phiên bằng 0 chỉ đúng khi `n≥1`.
- **Dùng phân phối nhị thức khi phép thử không độc lập:** công thức xác suất yêu cầu các phép thử Bernoulli độc lập và cùng xác suất thành công.
- **Cập nhật mảng Pascal theo chiều tăng:** có thể dùng nhầm giá trị của hàng hiện tại thay vì hàng trước.

## 13. Quy trình giải bài toán nhị thức Newton

Khi gặp một biểu thức hoặc bài toán đếm liên quan đến hệ số nhị thức, hãy làm theo các bước:

1. **Xác định n:** số mũ của nhị thức phải là số nguyên không âm để dùng khai triển hữu hạn chuẩn.
2. **Viết số hạng tổng quát:** `C(n,k)x^(n−k)y^k` hoặc `C(n,k)(ax)^(n−k)(by)^k`.
3. **Xác định k:** dựa vào số mũ cần tìm hoặc số lần chọn một loại thừa số.
4. **Kiểm tra miền:** bảo đảm `0≤k≤n`; nếu ngoài miền thì hệ số bằng 0.
5. **Tính hệ số:** dùng công thức giai thừa, tính chất đối xứng hoặc Pascal.
6. **Giữ dấu và hệ số:** xử lý đúng hệ số của x,y và dấu âm nếu có.
7. **Kiểm tra:** tổng số mũ của đơn thức phải bằng n; với khai triển nhỏ, có thể đối chiếu hàng Pascal.

Khi bài toán là đếm tập con, hãy phân loại theo kích thước k rồi cộng `C(n,k)` trên mọi k. Khi bài toán xác suất, kiểm tra giả thiết độc lập và xác suất thành công không đổi trước khi dùng phân phối nhị thức.

## 14. Bài tập tự kiểm tra

**Bài 1 – Hệ số nhị thức.** Tính `C(8,3)`, `C(8,5)` và giải thích vì sao hai kết quả bằng nhau.

**Bài 2 – Pascal.** Dùng công thức Pascal để tính `C(7,3)` từ hai hệ số ở hàng 6. Giải thích ý nghĩa của hai trường hợp trong chứng minh tổ hợp.

**Bài 3 – Khai triển.** Khai triển đầy đủ `(x+3y)^4` theo nhị thức Newton.

**Bài 4 – Dấu âm.** Khai triển `(2x−y)^5`. Nêu quy luật dấu của các số hạng.

**Bài 5 – Tìm hệ số.** Tìm hệ số của `x²y³` trong `(3x+2y)^5` mà không khai triển toàn bộ biểu thức.

**Bài 6 – Tổng hệ số.** Dùng nhị thức Newton chứng minh tổng các hệ số ở hàng n của tam giác Pascal bằng `2ⁿ`.

**Bài 7 – Tổng luân phiên.** Chứng minh tổng các hệ số ở vị trí chẵn bằng tổng các hệ số ở vị trí lẻ khi `n≥1`.

**Bài 8 – Vandermonde.** Dùng cách đếm để giải thích `Σⱼ C(r,j)C(s,k−j)=C(r+s,k)`.

**Bài 9 – Xác suất.** Một phép thử độc lập có xác suất thành công 0,3. Thực hiện 6 lần; tính xác suất có đúng 2 lần thành công theo phân phối nhị thức.

**Bài tập tổng hợp:** Một tập có 10 phần tử. Hãy tính số tập con kích thước 0, 1, 2, 3 và 10; dùng tính đối xứng để rút gọn phép tính; chứng minh tổng số tập con bằng `2¹⁰`; sau đó giải thích vì sao số tập con kích thước chẵn bằng số tập con kích thước lẻ.

Hệ số nhị thức vừa là số cách chọn k phần tử từ n phần tử, vừa là hệ số của số hạng `x^(n−k)y^k` trong khai triển `(x+y)^n`. Hãy xác định đúng chỉ số k, giữ chính xác số mũ và dấu, rồi dùng Pascal hoặc các đồng nhất thức để tính nhanh và kiểm tra kết quả.
