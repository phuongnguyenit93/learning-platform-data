# Đếm hai cách và chứng minh bằng song ánh

Trong module **Computer Science Mathematical Foundations**, nguyên lý đếm không chỉ giúp tính số khả năng mà còn cung cấp cách chứng minh các đẳng thức tổ hợp. Có hai kỹ thuật đặc biệt hữu ích: **đếm hai cách** (double counting) và **chứng minh bằng song ánh** (bijective proof). Đếm hai cách xem cùng một tập đối tượng từ hai góc độ rồi đồng nhất hai kết quả; chứng minh bằng song ánh xây dựng một phép ghép một-một giữa hai tập để cho thấy chúng có cùng lực lượng. Hai phương pháp này xuất hiện trong tổ hợp, đồ thị, phân tích thuật toán và kiểm chứng các công thức đếm.

## 1. Nền tảng: lực lượng của tập hữu hạn

Với một tập hữu hạn `A`, ký hiệu `|A|` là số phần tử của tập. Nếu `A` và `B` là hai tập hữu hạn rời nhau thì:

```text
|A ∪ B| = |A| + |B|
```

Nếu hai tập có phần tử chung, cần tránh đếm lặp:

```text
|A ∪ B| = |A| + |B| - |A ∩ B|
```

Một **song ánh** từ `A` đến `B` là hàm `f: A → B` vừa đơn ánh vừa toàn ánh:

- Đơn ánh: nếu `f(a₁)=f(a₂)` thì `a₁=a₂`; hai phần tử khác nhau không bị ghép vào cùng một phần tử.
- Toàn ánh: với mọi `b∈B`, tồn tại `a∈A` sao cho `f(a)=b`; không có phần tử nào của `B` bị bỏ sót.

Với hai tập hữu hạn, tồn tại song ánh giữa chúng khi và chỉ khi chúng có cùng số phần tử. Vì vậy, để chứng minh `|A|=|B|`, ta có thể xây dựng một song ánh cụ thể thay vì đếm trực tiếp từng tập.

## 2. Chứng minh bằng song ánh

Ý tưởng của chứng minh bằng song ánh là ghép mỗi đối tượng của tập này với đúng một đối tượng của tập kia, theo một quy tắc có thể đảo ngược.

Để chứng minh hai tập hữu hạn `A` và `B` có cùng lực lượng, ta thực hiện:

1. Xác định rõ đối tượng thuộc `A` và đối tượng thuộc `B`.
2. Định nghĩa hàm `f: A → B` bằng một quy tắc cụ thể.
3. Chứng minh `f` đơn ánh.
4. Chứng minh `f` toàn ánh, thường bằng cách xây dựng hàm ngược.
5. Kết luận `|A|=|B|`.

### 2.1. Ví dụ: tập con và chuỗi nhị phân

Cho tập nền `[n]={1,2,...,n}`. Mỗi tập con `S⊆[n]` xác định một chuỗi nhị phân độ dài `n`:

- Bit thứ `i` bằng `1` nếu `i∈S`.
- Bit thứ `i` bằng `0` nếu `i∉S`.

Ví dụ với `[4]`, tập `S={1,3}` tương ứng chuỗi `1010`.

Quy tắc này là song ánh: từ chuỗi nhị phân ta khôi phục duy nhất tập gồm các vị trí có bit `1`. Vì có `2^n` chuỗi nhị phân độ dài `n`, số tập con của `[n]` cũng bằng:

```text
|P([n])| = 2ⁿ
```

Đây là một chứng minh bằng song ánh giữa hai cách biểu diễn cùng một loại thông tin.

### 2.2. Ví dụ: tập con có đúng k phần tử và vị trí chọn

Xét hai tập đối tượng:

- `A`: các tập con `S⊆[n]` có đúng `k` phần tử.
- `B`: các cặp `(T,x)` trong đó `T⊆[n]` có `k−1` phần tử, `x∈[n]\T`.

Ta có thể ghép `S∈A` với cặp `(S\{x},x)` bằng cách chọn một phần tử `x∈S`. Tuy nhiên, nếu chưa quy định cách chọn `x`, một tập `S` có `k` cách ghép. Vì vậy phép ghép này chưa phải song ánh từ `A` đến `B`.

Điểm này nhắc ta phải định nghĩa hàm thật chính xác. Một cách đúng là xét tập mở rộng `A'` gồm các cặp `(S,x)` với `S` là tập `k` phần tử và `x∈S`; ánh xạ:

```text
(S,x) ↦ (S\{x}, x)
```

là song ánh từ `A'` đến `B`. Ta sẽ dùng chính tập cặp này trong kỹ thuật đếm hai cách ở phần sau.

## 3. Đếm hai cách (double counting)

Đếm hai cách là tạo một tập hữu hạn `X` gồm các đối tượng dễ mô tả, rồi tính `|X|` theo hai cách khác nhau. Vì cả hai cách đều đếm cùng một tập `X`, hai biểu thức thu được phải bằng nhau.

Quy trình chung:

1. Định nghĩa tập đối tượng `X` một cách chính xác.
2. Cách đếm thứ nhất: phân nhóm các đối tượng theo thuộc tính thứ nhất.
3. Cách đếm thứ hai: phân nhóm chính tập đó theo thuộc tính khác.
4. Viết hai biểu thức cho `|X|` và cho chúng bằng nhau.
5. Rút ra đẳng thức cần chứng minh.

Điểm cốt yếu là hai cách đếm phải bao phủ toàn bộ `X`, không bỏ sót và không đếm lặp.

## 4. Ví dụ: tổng bậc của đồ thị

Xét đồ thị vô hướng hữu hạn `G=(V,E)` không có khuyên. Xét tập:

```text
X = {(v,e) | v∈V, e∈E và v là một đầu mút của e}
```

Mỗi phần tử của `X` là một quan hệ liên thuộc giữa một đỉnh và một cạnh.

**Đếm theo đỉnh:** với một đỉnh `v`, có `degree(v)` cạnh liên thuộc với nó. Cộng trên mọi đỉnh:

```text
|X| = Σ_{v∈V} degree(v)
```

**Đếm theo cạnh:** mỗi cạnh vô hướng không có khuyên có đúng hai đầu mút, nên đóng góp đúng hai cặp vào `X`. Vì có `|E|` cạnh:

```text
|X| = 2|E|
```

Đồng nhất hai kết quả:

```text
Σ_{v∈V} degree(v) = 2|E|
```

Đây là **định lý bắt tay** (handshaking lemma). Nó được gọi như vậy vì mỗi cạnh giống một cái bắt tay, được tính một lần ở mỗi đầu mút.

Ví dụ, nếu một đồ thị có các bậc đỉnh lần lượt là `2, 3, 1, 2`, tổng bậc là `8`, nên đồ thị có `8/2=4` cạnh.

Điều kiện không có khuyên giúp mỗi cạnh đóng góp đúng hai đầu mút phân biệt. Nếu cho phép khuyên và định nghĩa bậc của đỉnh có khuyên tính khuyên hai lần, công thức vẫn đúng với quy ước đó; cần nêu rõ quy ước khi làm việc với đa đồ thị.

## 5. Ví dụ: tổng số tập con theo kích thước

Ta đã biết một tập có `n` phần tử có `2^n` tập con. Ta cũng có thể đếm các tập con theo số phần tử:

```text
2ⁿ = Σ_{k=0}^{n} C(n,k)
```

Ở đây `C(n,k)` hay `binom(n,k)` là số cách chọn `k` phần tử từ `n` phần tử.

**Cách thứ nhất:** mỗi phần tử có hai lựa chọn độc lập: thuộc hoặc không thuộc tập con. Có `2^n` tập con.

**Cách thứ hai:** phân hoạch các tập con theo kích thước `k`. Với mỗi `k`, có `C(n,k)` tập con. Cộng từ `k=0` đến `n` cho ta tổng số tập con.

Vì cả hai cách đếm cùng tập tất cả tập con của `[n]`, suy ra đẳng thức trên. Đây cũng là hệ quả của khai triển nhị thức Newton khi đặt hai biến bằng `1`.

## 6. Ví dụ: tổng có trọng số theo kích thước tập con

Ta chứng minh đẳng thức:

```text
Σ_{k=0}^{n} k C(n,k) = n 2ⁿ⁻¹,  n ≥ 1
```

Xét tập các cặp:

```text
X = {(S,x) | S⊆[n], x∈S}
```

Một phần tử của `X` gồm một tập con `S` và một phần tử được đánh dấu `x` nằm trong `S`.

**Đếm theo kích thước tập con:** nếu `|S|=k`, có `C(n,k)` cách chọn `S`, rồi có `k` cách chọn phần tử `x∈S`. Tổng số cặp:

```text
|X| = Σ_{k=0}^{n} k C(n,k)
```

**Đếm theo phần tử được đánh dấu:** có `n` cách chọn `x∈[n]`. Sau khi cố định `x`, mỗi phần tử còn lại trong `[n]\{x}` có hai lựa chọn: thuộc hoặc không thuộc `S`. Vì vậy có `2ⁿ⁻¹` cách chọn `S` chứa `x`. Suy ra:

```text
|X| = n 2ⁿ⁻¹
```

Đồng nhất hai cách đếm cho kết quả:

```text
Σ_{k=0}^{n} k C(n,k) = n 2ⁿ⁻¹
```

Ví dụ với `n=3`:

```text
0·C(3,0) + 1·C(3,1) + 2·C(3,2) + 3·C(3,3)
= 0 + 3 + 6 + 3
= 12

3·2² = 12
```

## 7. Đẳng thức Pascal bằng đếm hai trường hợp

Với `0 < k < n`, ta có:

```text
C(n,k) = C(n-1,k) + C(n-1,k-1)
```

Xét tất cả tập con `S⊆[n]` có đúng `k` phần tử. Phân chia thành hai trường hợp rời nhau:

- **Không chứa phần tử `n`:** chọn cả `k` phần tử từ `[n−1]`, có `C(n−1,k)` cách.
- **Có chứa phần tử `n`:** đã chọn `n`, nên chọn thêm `k−1` phần tử từ `[n−1]`, có `C(n−1,k−1)` cách.

Hai trường hợp không giao nhau và bao phủ mọi tập `S`. Cộng số cách của hai trường hợp thu được đẳng thức Pascal.

Đây là đếm hai cách theo một phân hoạch: phân loại đối tượng dựa trên việc một phần tử cố định có xuất hiện hay không.

## 8. Đẳng thức Vandermonde

Với hai tập rời nhau `A`, `B` có lần lượt `m`, `n` phần tử, số cách chọn `r` phần tử từ `A∪B` là:

```text
C(m+n,r) = Σ_k C(m,k) C(n,r-k)
```

Trong tổng, chỉ cần lấy các `k` thỏa `0≤k≤m` và `0≤r−k≤n`; có thể quy ước `C(u,v)=0` nếu `v<0` hoặc `v>u` để viết tổng trên mọi số nguyên `k`.

**Đếm trực tiếp:** `A∪B` có `m+n` phần tử, nên có `C(m+n,r)` tập con gồm `r` phần tử.

**Đếm theo số phần tử lấy từ `A`:** nếu chọn đúng `k` phần tử từ `A`, ta phải chọn `r−k` phần tử từ `B`. Có `C(m,k)C(n,r−k)` cách. Cộng trên mọi `k` hợp lệ:

```text
|X| = Σ_k C(m,k) C(n,r-k)
```

Hai cách đếm cùng tập tất cả các tập con `r` phần tử của `A∪B`, nên thu được đẳng thức Vandermonde.

Ví dụ, chia `8` đối tượng thành hai nhóm, mỗi nhóm `4` phần tử; số cách chọn `3` đối tượng là:

```text
C(8,3) = C(4,0)C(4,3)
       + C(4,1)C(4,2)
       + C(4,2)C(4,1)
       + C(4,3)C(4,0)
       = 4 + 24 + 24 + 4
       = 56
```

## 9. Đẳng thức đối xứng của hệ số nhị thức bằng song ánh

Ta có:

```text
C(n,k) = C(n,n-k)
```

Xét tập `A` gồm các tập con `k` phần tử của `[n]`, và tập `B` gồm các tập con `n−k` phần tử của `[n]`. Định nghĩa:

```text
f(S) = [n] \ S
```

Vì `|S|=k`, phần bù có `n−k` phần tử nên `f(S)∈B`. Ánh xạ là song ánh vì áp dụng phép lấy phần bù lần thứ hai trả lại tập ban đầu:

```text
f(f(S)) = [n] \ ([n] \ S) = S
```

Do đó `A` và `B` có cùng lực lượng, suy ra `C(n,k)=C(n,n−k)`.

Đây là một chứng minh bằng song ánh điển hình: quy tắc đơn giản, xác định trên mọi đối tượng và tự đảo ngược.

## 10. Tổng bình phương hệ số nhị thức

Một đẳng thức khác là:

```text
Σ_{k=0}^{n} C(n,k)² = C(2n,n)
```

**Đếm trực tiếp:** có `2n` phần tử trong hai nhóm rời nhau, mỗi nhóm có `n` phần tử. Số cách chọn `n` phần tử từ hợp hai nhóm là `C(2n,n)`.

**Đếm theo số phần tử lấy từ nhóm thứ nhất:** nếu chọn `k` phần tử từ nhóm thứ nhất, phải chọn `n−k` phần tử từ nhóm thứ hai. Số cách là:

```text
C(n,k) C(n,n-k) = C(n,k)²
```

Cộng theo `k=0,...,n` cho tổng ở vế trái. Vì cả hai cách đếm cùng các tập con `n` phần tử, đẳng thức được chứng minh.

## 11. Đếm hai cách và song ánh khác nhau thế nào?

Hai kỹ thuật có liên hệ nhưng trọng tâm khác nhau:

| Khía cạnh | Đếm hai cách | Chứng minh bằng song ánh |
|---|---|---|
| Đối tượng chính | Một tập `X` được đếm theo hai cách | Hai tập `A`, `B` cần chứng minh cùng lực lượng |
| Cách làm | Phân hoạch hoặc nhóm `X` theo hai thuộc tính | Xây dựng hàm ghép `f:A→B` |
| Điều phải chứng minh | Mỗi cách đếm bao phủ `X` đúng một lần | Hàm `f` đơn ánh và toàn ánh |
| Kết quả | Hai biểu thức đếm cùng `|X|` bằng nhau | `|A|=|B|` |

Trong thực tế, một chứng minh đếm hai cách có thể được diễn giải thành song ánh giữa hai cách mô tả cùng đối tượng. Ngược lại, song ánh cũng có thể được xem là cách chứng minh hai tập có cùng số phần tử mà không liệt kê trực tiếp.

## 12. Ứng dụng trong khoa học máy tính

**Phân tích đồ thị.** Định lý bắt tay liên hệ tổng bậc với số cạnh. Từ đó suy ra số đỉnh có bậc lẻ luôn là số chẵn: tổng các bậc bằng `2|E|` là số chẵn, nên số số hạng lẻ trong tổng phải chẵn.

**Kiểm chứng công thức tổ hợp.** Các công thức về tập con, tổ hợp và phân hoạch có thể được chứng minh bằng cách đếm cùng một tập theo kích thước, phần tử được đánh dấu hoặc nhóm chứa phần tử.

**Phân tích thuật toán vét cạn.** Đếm các cặp `(S,x)` hoặc các cấu hình có phần tử đánh dấu giúp tính số lần một vòng lặp thực hiện, số cạnh được duyệt hoặc số trạng thái được xét.

**Thiết kế cấu trúc dữ liệu.** Song ánh giữa hai cách mã hóa giúp chứng minh một biểu diễn lưu trữ có cùng số trạng thái hoặc có thể chuyển đổi qua lại mà không mất thông tin.

**Đếm trạng thái và kiểm thử.** Đếm hai cách có thể xác định số cấu hình hợp lệ, số chuỗi thỏa điều kiện hoặc số trường hợp cần kiểm tra; song ánh giúp xây bộ sinh đầu vào từ một biểu diễn dễ liệt kê hơn.

## 13. Cách chọn kỹ thuật phù hợp

Khi cần chứng minh hai công thức đếm bằng nhau, hãy thử các câu hỏi sau:

1. Hai vế có đếm cùng một loại đối tượng nhưng theo các cách phân loại khác nhau không? Nếu có, hãy dùng đếm hai cách.
2. Có thể mô tả một đối tượng của tập thứ nhất bằng một đối tượng của tập thứ hai một cách duy nhất không? Nếu có, thử xây dựng song ánh.
3. Có một phần tử đặc biệt để chia đối tượng thành hai trường hợp rời nhau không? Nếu có, thử phân hoạch theo phần tử đó như chứng minh Pascal.
4. Có thể đánh dấu một phần tử, cạnh, vị trí hoặc thành phần trong đối tượng không? Tập các cặp gồm đối tượng và dấu đánh thường tạo ra đẳng thức tổng có trọng số.
5. Quy tắc ghép có thể đảo ngược không? Nếu không, kiểm tra xem ánh xạ có nhiều-một hoặc bỏ sót đối tượng hay không.

## 14. Những lỗi thường gặp

1. **Không định nghĩa tập đang đếm:** nếu không biết chính xác một đối tượng là gì, rất dễ bỏ sót hoặc đếm lặp.
2. **Hai cách đếm thực ra đếm hai tập khác nhau:** cần chứng minh cả hai mô tả cùng một tập `X`.
3. **Phân hoạch không rời nhau:** một đối tượng thuộc nhiều trường hợp sẽ bị đếm nhiều lần.
4. **Phân hoạch không bao phủ hết:** một đối tượng không thuộc trường hợp nào sẽ bị bỏ sót.
5. **Gọi một ánh xạ là song ánh khi mới chứng minh đơn ánh:** cần cả tính toàn ánh.
6. **Không định nghĩa hàm ngược rõ ràng:** một hàm ngược cụ thể thường là cách ngắn gọn để chứng minh song ánh.
7. **Chọn phần tử đánh dấu nhưng quên số lựa chọn:** một tập `k` phần tử có `k` cách chọn phần tử đánh dấu, không phải chỉ một cách.
8. **Nhầm `C(n,k)` với `C(n,n-k)`:** hai số bằng nhau nhưng biểu diễn hai cách chọn khác nhau; cần nêu song ánh phần bù để giải thích.
9. **Bỏ qua điều kiện biên:** các công thức tổ hợp cần quy ước miền hợp lệ của `n`, `k` và các hệ số ngoài miền.
10. **Dùng ví dụ số để thay chứng minh:** kiểm tra vài giá trị giúp phát hiện lỗi nhưng không chứng minh đẳng thức đúng với mọi tham số.

## 15. Quy trình viết một chứng minh đếm

1. Phát biểu đẳng thức cần chứng minh và miền tham số.
2. Định nghĩa tập đối tượng hữu hạn liên quan.
3. Nếu dùng song ánh, nêu rõ hai tập và công thức ánh xạ.
4. Nếu dùng đếm hai cách, mô tả lần lượt hai cách đếm cùng tập.
5. Chứng minh không bỏ sót và không đếm lặp; với song ánh, chứng minh đơn ánh và toàn ánh.
6. Viết hai biểu thức cho cùng lực lượng và đồng nhất chúng.
7. Kiểm tra một ví dụ nhỏ để xác nhận cách diễn giải, nhưng giữ chứng minh tổng quát làm cơ sở kết luận.

## 16. Tự kiểm tra

1. Song ánh cần thỏa hai tính chất nào? Đáp án: đơn ánh và toàn ánh.
2. Vì sao tập con của `[n]` có số lượng `2^n`? Đáp án: có song ánh với chuỗi nhị phân độ dài `n`.
3. Định lý bắt tay phát biểu điều gì? Đáp án: `Σ_{v∈V} degree(v)=2|E|` với đồ thị vô hướng không khuyên theo quy ước chuẩn.
4. Vì sao tổng bậc đỉnh là số chẵn? Đáp án: mỗi cạnh đóng góp hai vào tổng.
5. Đẳng thức `Σ C(n,k)=2^n` được chứng minh bằng cách nào? Đáp án: đếm tập con trực tiếp và phân nhóm theo kích thước.
6. Tập cặp `(S,x)` trong đẳng thức `Σ kC(n,k)=n2^(n−1)` gồm những gì? Đáp án: `S⊆[n]` và `x∈S`.
7. Vì sao `C(n,k)=C(n,n−k)`? Đáp án: phép lấy phần bù là song ánh giữa tập con `k` phần tử và tập con `n−k` phần tử.
8. Trong đẳng thức Vandermonde, `k` biểu diễn điều gì? Đáp án: số phần tử được chọn từ nhóm thứ nhất.
9. Vì sao phải kiểm tra toàn ánh khi chứng minh song ánh? Đáp án: để bảo đảm mọi phần tử của tập đích đều được ghép tới.
10. Khi nào nên dùng đếm hai cách? Đáp án: khi cùng một tập đối tượng có thể được phân loại và đếm tự nhiên theo hai góc nhìn khác nhau.

Đếm hai cách và chứng minh bằng song ánh biến một đẳng thức tổ hợp thành lập luận về các đối tượng cụ thể. Hãy định nghĩa tập cần đếm, bảo đảm mọi đối tượng được tính đúng một lần, rồi chọn cách phân nhóm hoặc quy tắc ghép phù hợp. Khi làm được điều đó, nhiều công thức tưởng như chỉ là biến đổi đại số sẽ có một lời giải thích tổ hợp rõ ràng.
