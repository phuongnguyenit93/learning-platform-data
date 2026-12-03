# Tổng có trọng số như i·2ⁱ hoặc i/2ⁱ

Trong phân tích thuật toán, tổng thường xuất hiện khi ta cộng chi phí của nhiều vòng lặp, nhiều mức đệ quy hoặc nhiều nhóm thao tác. Có những tổng mà mỗi số hạng không chỉ phụ thuộc vào chỉ số `i`, mà còn được nhân với một trọng số tăng hoặc giảm theo cấp số nhân. Hai dạng tiêu biểu là `i·2ⁱ` và `i/2ⁱ`.

Nhìn qua, hai tổng này chỉ khác nhau ở việc trọng số `2ⁱ` tăng hay giảm. Nhưng hành vi của chúng rất khác: tổng `i·2ⁱ` tăng theo cấp số nhân và bị chi phối bởi các số hạng cuối, trong khi tổng `i/2ⁱ` tiến tới một giới hạn hữu hạn dù có vô hạn số hạng. Nắm được cách biến đổi và ước lượng các tổng có trọng số giúp ta tính chi phí của thuật toán chính xác hơn.

Trong học phần phân tích thuật toán, các tổng này xuất hiện khi đếm công việc theo mức, phân tích cây đệ quy, đánh giá chi phí kỳ vọng và chứng minh cận tiệm cận. Ta sẽ bắt đầu từ công thức tổng quát rồi áp dụng cho hai trường hợp cụ thể.

## 1. Tổng có trọng số là gì?

Một tổng có trọng số là tổng của các số hạng mà mỗi số hạng được nhân với một hệ số phụ thuộc vào chỉ số. Ví dụ:

\[
S_n = \sum_{i=1}^{n} i\,w_i,
\]

trong đó `wᵢ` là trọng số tại vị trí `i`. Nếu trọng số tăng theo lũy thừa của một hằng số `r`, ta có tổng hình học có trọng số:

\[
S_n(r)=\sum_{i=1}^{n} i r^i
= r+2r^2+3r^3+\cdots+nr^n.
\]

Chỉ số `i` biểu thị vị trí hoặc mức đang xét; `rⁱ` biểu thị trọng số tăng hay giảm theo mức đó. Khi `r > 1`, trọng số tăng theo cấp số nhân. Khi `0 < r < 1`, trọng số giảm theo cấp số nhân. Khi `r = 1`, tổng trở thành tổng các số nguyên liên tiếp.

Ví dụ với `n = 4`:

\[
S_4(2)=1\cdot2+2\cdot4+3\cdot8+4\cdot16=98,
\]

trong khi:

\[
S_4\!\left(\frac12\right)
=\frac12+\frac{2}{4}+\frac{3}{8}+\frac{4}{16}
=1.625.
\]

Hai tổng có cùng hệ số `i`, nhưng trọng số tăng và giảm tạo ra quy mô kết quả khác nhau rõ rệt.

## 2. Công thức tổng quát của tổng hình học có trọng số

Với `r ≠ 1`, tổng hữu hạn có công thức:

\[
\boxed{
S_n(r)=\sum_{i=1}^{n} i r^i
=\frac{r\left(1-(n+1)r^n+n r^{n+1}\right)}{(1-r)^2}
}
\]

Khi `r = 1`, ta có:

\[
S_n(1)=\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

### Cách suy ra công thức bằng phép dịch chỉ số

Đặt:

\[
S_n(r)=r+2r^2+3r^3+\cdots+nr^n.
\]

Nhân hai vế với `r`:

\[
rS_n(r)=r^2+2r^3+3r^4+\cdots+nr^{n+1}.
\]

Lấy biểu thức thứ nhất trừ biểu thức thứ hai, các hệ số ở giữa triệt tiêu từng phần:

\[
(1-r)S_n(r)
=r+r^2+\cdots+r^n-nr^{n+1}.
\]

Với `r ≠ 1`, dùng công thức tổng cấp số nhân:

\[
r+r^2+\cdots+r^n=\frac{r(1-r^n)}{1-r}.
\]

Thay vào và chia thêm cho `1-r`, ta được:

\[
S_n(r)
=\frac{r(1-r^n)-nr^{n+1}(1-r)}{(1-r)^2}
=\frac{r\left(1-(n+1)r^n+nr^{n+1}\right)}{(1-r)^2}.
\]

Phương pháp dịch chỉ số hữu ích vì nó biến một tổng có nhiều hệ số thành một tổng hình học đơn giản hơn. Cũng có thể suy ra công thức bằng cách lấy đạo hàm của tổng cấp số nhân hữu hạn.

## 3. Trường hợp trọng số tăng: tổng i·2ⁱ

Thay `r = 2` vào công thức tổng quát:

\[
\begin{aligned}
\sum_{i=1}^{n}i2^i
&=\frac{2\left(1-(n+1)2^n+n2^{n+1}\right)}{(1-2)^2}\\
&=2-(n+1)2^{n+1}+n2^{n+2}\\
&=2+(n-1)2^{n+1}.
\end{aligned}
\]

Do đó:

\[
\boxed{\sum_{i=1}^{n}i2^i=2+(n-1)2^{n+1}}
\]

Khi `n` lớn, thành phần chi phối là `n·2ⁿ`. Vì vậy:

\[
\boxed{\sum_{i=1}^{n}i2^i=\Theta(n2^n)}.
\]

### Vì sao số hạng cuối chi phối?

Số hạng cuối là `n2ⁿ`. Các số hạng trước giảm nhanh theo cấp số nhân khi đi ngược từ cuối về đầu. Chẳng hạn, số hạng ngay trước nó là `(n-1)2ⁿ⁻¹`, có tỷ lệ so với số hạng cuối bằng:

\[
\frac{(n-1)2^{n-1}}{n2^n}=\frac{n-1}{2n}<\frac12.
\]

Các số hạng xa hơn còn nhỏ hơn theo cấp số nhân. Vì thế, tổng có cùng bậc tăng trưởng với số hạng cuối. Công thức chính xác ở trên cũng cho thấy điều này: `2 + (n-1)2ⁿ⁺¹` có bậc `n2ⁿ`.

### Ví dụ số

Với `n = 4`:

\[
\sum_{i=1}^{4}i2^i=2+8+24+64=98.
\]

Công thức cho kết quả:

\[
2+(4-1)2^5=2+96=98.
\]

Hai cách tính khớp nhau.

## 4. Trường hợp trọng số giảm: tổng i/2ⁱ

Thay `r = 1/2` vào công thức tổng quát:

\[
\begin{aligned}
\sum_{i=1}^{n}\frac{i}{2^i}
&=\frac{\frac12\left(1-(n+1)2^{-n}+n2^{-(n+1)}\right)}{(1-\frac12)^2}\\
&=2-(n+2)2^{-n}\\
&=2-\frac{n+2}{2^n}.
\end{aligned}
\]

Vì vậy:

\[
\boxed{\sum_{i=1}^{n}\frac{i}{2^i}=2-\frac{n+2}{2^n}}
\]

Khi `n` tiến tới vô hạn, phần dư `(n+2)/2ⁿ` tiến về `0`. Do đó:

\[
\boxed{\sum_{i=1}^{\infty}\frac{i}{2^i}=2}.
\]

Tổng vô hạn này hội tụ. Các số hạng dần nhỏ đi đủ nhanh để tổng của vô hạn số hạng vẫn hữu hạn.

### Kiểm tra bằng vài số hạng đầu

\[
\frac12+\frac24+\frac38+\frac4{16}+\frac5{32}+\cdots
\]

Các số hạng đầu là `0.5`, `0.5`, `0.375`, `0.25`, `0.15625`, ... Tổng từng phần tăng dần nhưng tiến gần đến `2`, không tăng vô hạn.

Với `n = 4`:

\[
\sum_{i=1}^{4}\frac{i}{2^i}=0.5+0.5+0.375+0.25=1.625.
\]

Công thức hữu hạn cho:

\[
2-\frac{4+2}{2^4}=2-\frac6{16}=1.625.
\]

### Phần đuôi còn lại

Sai số khi thay tổng hữu hạn bằng tổng vô hạn chính là phần đuôi:

\[
\sum_{i=n+1}^{\infty}\frac{i}{2^i}
=2-\sum_{i=1}^{n}\frac{i}{2^i}
=\boxed{\frac{n+2}{2^n}}.
\]

Công thức này cho biết tổng từng phần tiến đến `2` nhanh đến mức nào. Khi cần một cận sai số, ta không chỉ biết tổng bị chặn mà còn biết chính xác phần chưa được cộng.

## 5. So sánh hai dạng tổng

| Đặc điểm | `Σ i·2ⁱ` | `Σ i/2ⁱ` |
| --- | --- | --- |
| Trọng số | Tăng theo cấp số nhân | Giảm theo cấp số nhân |
| Tổng hữu hạn từ `1` đến `n` | `2 + (n-1)2ⁿ⁺¹` | `2 - (n+2)/2ⁿ` |
| Hành vi khi `n → ∞` | Tăng vô hạn | Hội tụ đến `2` |
| Bậc tăng trưởng của tổng hữu hạn | `Θ(n2ⁿ)` | `Θ(1)` |
| Thành phần đáng chú ý | Các số hạng cuối chi phối | Phần đuôi giảm rất nhanh |

Điểm quan trọng là không thể kết luận hành vi của tổng chỉ từ hệ số `i`. Phải xem cả trọng số nhân với nó. Khi trọng số tăng theo cấp số nhân, tổng thường tăng theo cấp số nhân; khi trọng số giảm đủ nhanh, tổng có thể bị chặn dù có vô hạn số hạng.

## 6. Tổng có trọng số trong phân tích thuật toán

### Cộng chi phí theo mức của cây đệ quy

Giả sử mức `i` của một quá trình có `2ⁱ` nút và mỗi nút ở mức đó thực hiện lượng công việc tỷ lệ với `i`. Chi phí của mức `i` là:

\[
W_i=\Theta(i2^i).
\]

Nếu cây có các mức từ `1` đến `n`, tổng công việc là:

\[
W(n)=\sum_{i=1}^{n}\Theta(i2^i)
=\Theta(n2^n).
\]

Đếm riêng số nút ở mỗi mức sẽ bỏ qua chi phí phụ thuộc độ sâu. Hệ số `i` cần được giữ lại khi cộng chi phí của cả mức.

### Tổng chi phí giảm dần theo mức

Trong một quá trình khác, giả sử chi phí mức `i` tỷ lệ với `i/2ⁱ`. Tổng chi phí qua `n` mức là:

\[
W(n)=\sum_{i=1}^{n}\frac{i}{2^i}
=2-\frac{n+2}{2^n}<2.
\]

Do đó, dù số mức tăng lên, tổng chi phí vẫn bị chặn bởi một hằng số. Đây là dạng lập luận thường gặp khi chứng minh một chuỗi công việc giảm theo cấp số nhân có tổng hữu hạn.

### Liên hệ với chi phí kỳ vọng

Giả sử một biến ngẫu nhiên `I` nhận giá trị nguyên dương với phân phối:

\[
P(I=i)=\frac{1}{2^i},\quad i=1,2,3,\ldots
\]

Đây là một phân phối hợp lệ vì:

\[
\sum_{i=1}^{\infty}\frac{1}{2^i}=1.
\]

Kỳ vọng của `I` là:

\[
E[I]=\sum_{i=1}^{\infty}iP(I=i)
=\sum_{i=1}^{\infty}\frac{i}{2^i}=2.
\]

Vì vậy, tổng `i/2ⁱ` cũng có thể xuất hiện khi tính chi phí kỳ vọng. Nếu chi phí trong trường hợp `I=i` tỷ lệ với `i`, kỳ vọng chi phí là hữu hạn và bằng `2` lần hằng số tỷ lệ. Cần xác định đúng phân phối trước khi dùng phép tính này; không thể tự giả định xác suất của các mức là `1/2ⁱ` nếu bài toán không cho điều đó.

## 7. Một số quy tắc ước lượng hữu ích

Các quy tắc sau giúp nhận diện nhanh hành vi của tổng:

- Với hằng số `r > 1`, tổng `Σᵢ₌₁ⁿ i rⁱ` có bậc `Θ(nrⁿ)`.
- Với `r = 1`, tổng `Σᵢ₌₁ⁿ i` bằng `n(n+1)/2`, có bậc `Θ(n²)`.
- Với `0 < r < 1`, tổng `Σᵢ₌₁ⁿ i rⁱ` bị chặn trên bởi tổng vô hạn `r/(1-r)²`, nên là `Θ(1)` khi xét `n ≥ 1` và `r` cố định.
- Với `r = 1/2`, tổng vô hạn bằng `2` và phần đuôi sau mức `n` bằng `(n+2)/2ⁿ`.

Với `0 < r < 1`, công thức tổng vô hạn là:

\[
\sum_{i=1}^{\infty}ir^i=\frac{r}{(1-r)^2}.
\]

Ta có thể suy ra bằng cách cho `n` tiến đến vô hạn trong công thức tổng hữu hạn. Vì `rⁿ` và `nrⁿ` đều tiến về `0` khi `0 < r < 1`, các thành phần phụ thuộc `n` biến mất.

Các kết luận trên giả định `r` là hằng số độc lập với `n`. Nếu `r` cũng thay đổi theo kích thước đầu vào, cần phân tích lại thay vì áp dụng trực tiếp các bậc tăng trưởng này.

## 8. Cách nhận diện và xử lý trong bài toán

Khi gặp một tổng có trọng số, hãy thực hiện theo trình tự:

1. Xác định chính xác cận dưới và cận trên của chỉ số; thay đổi cận có thể làm thay đổi số hạng hoặc hằng số trong công thức.
2. Viết rõ số hạng tổng quát, tách phần tăng theo `i` và phần trọng số theo `rⁱ`.
3. Kiểm tra `r > 1`, `r = 1` hay `0 < r < 1` để dự đoán tổng tăng, tăng đa thức hay hội tụ.
4. Nếu cần kết quả chính xác, dùng công thức tổng hữu hạn hoặc phép dịch chỉ số.
5. Nếu chỉ cần độ phức tạp, tìm số hạng chi phối hoặc chứng minh tổng bị chặn bằng một tổng hình học.
6. Nếu tổng biểu diễn chi phí kỳ vọng, kiểm tra các trọng số có thực sự là xác suất và tổng xác suất có bằng `1` không.
7. Nêu rõ các giả định như `r` cố định, số mức hữu hạn hay vô hạn và đơn vị chi phí đang được cộng.

Quy trình có thể hình dung như sau:

```mermaid
flowchart TD
    A[Viết số hạng tổng quát i·rⁱ] --> B[Xác định cận tổng và giá trị r]
    B --> C{Giá trị r}
    C -->|r > 1| D[Tổng tăng, xét số hạng cuối]
    C -->|r = 1| E[Tổng số nguyên liên tiếp]
    C -->|0 < r < 1| F[Xét hội tụ và phần đuôi]
    D --> G[Chọn công thức hoặc cận tiệm cận]
    E --> G
    F --> G
    G --> H[Diễn giải thành chi phí thuật toán]
```

## 9. Những lỗi thường gặp

- **Bỏ mất hệ số `i`.** Tổng `Σ2ⁱ` có bậc `Θ(2ⁿ)`, còn `Σi2ⁱ` có bậc `Θ(n2ⁿ)`; hai kết quả khác nhau một thừa số `n`.
- **Nhầm tổng hữu hạn với tổng vô hạn.** Công thức từ `1` đến `n` còn phần dư; chỉ khi lấy giới hạn mới thu được tổng vô hạn.
- **Dùng công thức sai cận chỉ số.** Tổng bắt đầu từ `i=0` hay `i=1` có thể khác ở số hạng đầu, dù một số dạng có số hạng đầu bằng `0`.
- **Cho rằng số hạng giảm thì tổng luôn nhỏ.** Cần kiểm tra tốc độ giảm. Với trọng số giảm theo `1/2ⁱ`, tổng có trọng số `i` vẫn hội tụ; với trọng số giảm chậm hơn, kết luận có thể khác.
- **Nhầm số hạng cuối với tổng.** Trong trường hợp tăng theo cấp số nhân, số hạng cuối giúp xác định bậc tổng, nhưng công thức chính xác vẫn có các số hạng trước.
- **Bỏ qua giả định `r` cố định.** Nếu `r` phụ thuộc `n`, các cận `Θ(nrⁿ)` hoặc `Θ(1)` có thể không còn áp dụng.
- **Dùng trọng số như xác suất khi chưa chuẩn hóa.** Một tổng kỳ vọng cần các xác suất không âm có tổng bằng `1`.

## 10. Danh sách kiểm tra

Trước khi dùng tổng có trọng số trong một lời giải, hãy kiểm tra:

- Số hạng tổng quát có đúng là `i·rⁱ` hay có thêm hệ số hoặc cận khác?
- Tổng bắt đầu và kết thúc ở chỉ số nào?
- `r` lớn hơn `1`, bằng `1` hay nằm giữa `0` và `1`?
- Cần công thức chính xác, cận trên hay chỉ bậc tiệm cận?
- Tổng hữu hạn hay vô hạn; nếu vô hạn thì đã chứng minh hội tụ chưa?
- Nếu dùng tổng vô hạn để xấp xỉ, phần đuôi còn lại có đủ nhỏ không?
- Các trọng số có phải xác suất trong bài toán kỳ vọng không?
- Kết quả tổng mô tả chi phí mỗi mức, tổng công việc hay kỳ vọng của một đại lượng?

Tổng `i·2ⁱ` và `i/2ⁱ` minh họa hai hành vi đối lập của tổng có trọng số. Một tổng tăng theo `Θ(n2ⁿ)` vì các mức cuối chi phối; tổng kia hội tụ đến `2` vì trọng số giảm đủ nhanh. Nhận diện đúng cấu trúc này giúp chuyển việc cộng nhiều khoản chi phí thành công thức hoặc cận tiệm cận rõ ràng.
