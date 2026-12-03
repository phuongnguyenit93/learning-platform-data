# Phương pháp thế và chứng minh cận trên bằng quy nạp

Khi giải một hệ thức truy hồi, ta thường dự đoán trước tốc độ tăng trưởng của nghiệm rồi dùng quy nạp để chứng minh dự đoán đó đúng. Cách làm này được gọi là **phương pháp thế** (substitution method). Phương pháp không chỉ giúp kiểm tra một đáp án tìm được từ khai triển hoặc cây đệ quy; nó còn cho phép chứng minh trực tiếp một cận trên mà không cần tìm nghiệm chính xác.

Ý tưởng gồm hai phần: đề xuất một hàm `U(n)` làm cận trên cho chi phí `T(n)`, sau đó chứng minh bằng quy nạp rằng `T(n) ≤ U(n)` với mọi kích thước đầu vào thuộc miền xét. Bước quan trọng là chọn hằng số và dạng giả thuyết đủ mạnh để phép thế khép kín.

Trong học phần phân tích thuật toán, phương pháp này thường được dùng để chứng minh `O` cho truy hồi của thuật toán đệ quy. Nó cũng có thể được điều chỉnh để chứng minh cận dưới hoặc cận chặt, nhưng bài học này tập trung vào cách chứng minh cận trên bằng quy nạp.

## 1. Phương pháp thế là gì?

Giả sử chi phí của thuật toán thỏa mãn truy hồi:

\[
T(n)\le 2T(n/2)+cn,
\]

với `c > 0` và `n` là lũy thừa của `2`. Ta muốn chứng minh:

\[
T(n)=O(n\log n).
\]

Theo định nghĩa `O`, cần tìm các hằng số `C > 0` và `n₀` sao cho:

\[
T(n)\le Cn\log n\quad\text{với mọi }n\ge n_0.
\]

Phương pháp thế biến mục tiêu này thành một mệnh đề quy nạp. Ta giả sử cận đúng với kích thước nhỏ hơn, thay giả thuyết đó vào truy hồi, rồi chứng minh cận vẫn đúng ở kích thước hiện tại.

Tên gọi “thế” xuất phát từ thao tác thay cận giả định cho `T(n/2)` vào vế phải của truy hồi. Vì truy hồi có dấu `≤`, mọi bước biến đổi phải giữ đúng chiều bất đẳng thức.

## 2. Quy trình tổng quát

Khi dùng phương pháp thế để chứng minh cận trên, hãy làm theo các bước:

1. **Đề xuất cận:** dự đoán một hàm `U(n)` sao cho có lý do tin rằng `T(n)=O(U(n))`. Dự đoán có thể đến từ khai triển truy hồi, cây đệ quy hoặc định lý phù hợp.
2. **Viết mệnh đề quy nạp:** phát biểu rõ `T(n) ≤ U(n)` cần chứng minh, kèm các hằng số chưa xác định.
3. **Kiểm tra trường hợp cơ sở:** chọn `n₀` hoặc các kích thước nhỏ sao cho mệnh đề đúng ở điểm bắt đầu.
4. **Giả sử quy nạp:** giả sử cận đúng cho các kích thước nhỏ hơn xuất hiện trong truy hồi.
5. **Thế vào truy hồi:** thay các cận đã giả sử vào vế phải.
6. **Rút gọn:** so sánh biểu thức nhận được với `U(n)`.
7. **Chọn hằng số:** xác định điều kiện mà các hằng số phải thỏa để bất đẳng thức khép kín.
8. **Kết luận:** nếu bước quy nạp và các trường hợp cơ sở đều đúng, cận được chứng minh cho mọi kích thước trong miền xét.

Một chứng minh hoàn chỉnh phải chỉ ra cả trường hợp cơ sở lẫn bước quy nạp. Chỉ thay biểu thức rồi thấy nó “có vẻ cùng bậc” chưa phải là chứng minh.

## 3. Ví dụ chính: chứng minh T(n) = O(n log n)

Xét truy hồi cận trên:

\[
T(1)\le d,\qquad
T(n)\le 2T(n/2)+cn,
\]

trong đó `c,d > 0` và `n = 2^k` với `k` là số nguyên không âm.

Ta muốn chứng minh `T(n)=O(n log n)`. Chọn logarit cơ số `2` để phù hợp với việc chia đôi kích thước. Ta sẽ chứng minh mệnh đề mạnh hơn:

\[
\boxed{T(n)\le Cn\log_2 n+Dn}
\]

với các hằng số `C ≥ c` và `D ≥ d`.

### Trường hợp cơ sở

Với `n=1`, ta có `log₂ 1=0`, nên vế phải bằng `D`. Do `T(1)≤d` và `D≥d`, suy ra:

\[
T(1)\le d\le D=C\cdot 1\cdot 0+D\cdot 1.
\]

Mệnh đề đúng ở trường hợp cơ sở.

### Giả thuyết quy nạp

Giả sử với kích thước `n/2`, mệnh đề đúng:

\[
T(n/2)\le C\frac n2\log_2\frac n2+D\frac n2.
\]

Vì `n` là lũy thừa của `2`, `n/2` cũng thuộc miền kích thước đang xét.

### Bước quy nạp

Thế giả thuyết vào truy hồi:

\[
\begin{aligned}
T(n)
&\le 2T(n/2)+cn\\
&\le 2\left(C\frac n2\log_2\frac n2+D\frac n2\right)+cn\\
&=Cn\log_2\frac n2+Dn+cn\\
&=Cn(\log_2 n-1)+Dn+cn\\
&=Cn\log_2 n+Dn+(c-C)n.
\end{aligned}
\]

Do `C ≥ c`, ta có `(c-C)n ≤ 0`. Vì vậy:

\[
T(n)\le Cn\log_2 n+Dn.
\]

Mệnh đề đúng ở kích thước `n`. Theo quy nạp, nó đúng với mọi `n` là lũy thừa của `2`.

### Kết luận tiệm cận

Với `n ≥ 2`, ta có `log₂ n ≥ 1`, nên:

\[
Cn\log_2 n+Dn
\le (C+D)n\log_2 n.
\]

Do đó tồn tại hằng số `C+D` sao cho:

\[
\boxed{T(n)=O(n\log n).}
\]

Ta đã chứng minh cận trên bằng quy nạp mà không cần tìm chính xác nghiệm của truy hồi.

## 4. Vì sao cần chọn đúng hằng số?

Trong bước quy nạp ở ví dụ trên, ta thu được:

\[
T(n)\le Cn\log_2 n+Dn+(c-C)n.
\]

Để biểu thức này không vượt quá giả thuyết cần chứng minh, ta cần:

\[
c-C\le 0,
\]

tức là `C ≥ c`. Đồng thời, trường hợp cơ sở yêu cầu `D ≥ d`.

Hai điều kiện này có thể đồng thời thỏa mãn bằng cách chọn `C` và `D` đủ lớn. Hằng số trong định nghĩa `O` không cần là nhỏ nhất; chỉ cần tồn tại một hằng số cố định phù hợp với mọi kích thước đủ lớn.

Không nên chọn hằng số sau khi đã bỏ qua điều kiện của bước quy nạp. Cách làm đúng là rút ra bất đẳng thức cần có từ bước thế, rồi chọn hằng số để thỏa mãn cả bước quy nạp và trường hợp cơ sở.

## 5. Khi dự đoán đúng bậc nhưng giả thuyết chưa đủ mạnh

Đôi khi cận tiệm cận ta đoán là đúng, nhưng phép thế không chứng minh được với dạng giả thuyết ban đầu. Điều này không nhất thiết có nghĩa là cận sai; có thể giả thuyết đang thiếu một số hạng phụ để hấp thụ chi phí còn dư.

Xét truy hồi:

\[
T(1)=1,\qquad T(n)=2T(n/2)+1,
\]

với `n` là lũy thừa của `2`.

Ta dự đoán `T(n)=O(n)`. Thử giả thuyết đơn giản:

\[
T(n)\le Cn.
\]

Nếu giả sử `T(n/2)≤C(n/2)`, thì:

\[
T(n)\le 2C\frac n2+1=Cn+1.
\]

Kết quả `Cn+1` chưa được chặn bởi `Cn`. Phép thế chưa khép kín. Ta cần điều chỉnh dạng giả thuyết.

### Tăng cường giả thuyết

Thay vì `T(n)≤Cn`, ta thử chứng minh mệnh đề mạnh hơn:

\[
T(n)\le Cn-1.
\]

Chọn `C=2`.

**Cơ sở:** Với `n=1`, `T(1)=1=2\cdot1-1`, nên mệnh đề đúng.

**Bước quy nạp:** Giả sử `T(n/2)≤2(n/2)-1`. Khi đó:

\[
\begin{aligned}
T(n)&=2T(n/2)+1\\
&\le 2\left(2\frac n2-1\right)+1\\
&=2n-1.
\end{aligned}
\]

Mệnh đề được duy trì. Do đó:

\[
T(n)\le 2n-1=O(n).
\]

Việc thêm `-1` làm giả thuyết mạnh hơn và giúp hấp thụ số hạng `+1` trong truy hồi. Đây là một kỹ thuật thường gặp: nếu bước quy nạp tạo ra một phần dư không thể hấp thụ, hãy thử thêm hoặc điều chỉnh một số hạng phụ trong giả thuyết.

## 6. Những cách tăng cường giả thuyết thường dùng

Khi phép thế chưa khép kín, có thể thử một số điều chỉnh sau:

- **Thêm số hạng bậc thấp:** thay `Cn²` bằng `Cn²+Dn` hoặc `Cn²-Dn` nếu phần dư có bậc tuyến tính.
- **Thêm hằng số hoặc hạng hiệu chỉnh với dấu phù hợp:** `+D` có thể giúp thỏa trường hợp cơ sở, chẳng hạn với cận dạng `C log n + D`; với truy hồi có nhiều lời gọi con, đôi khi cần hạng hiệu chỉnh âm như `Cn-D` để hấp thụ chi phí cố định.
- **Mở rộng giả thuyết quy nạp:** dùng quy nạp mạnh, giả sử mệnh đề đúng cho mọi kích thước nhỏ hơn `n`, thay vì chỉ một kích thước cụ thể.
- **Điều chỉnh ngưỡng cơ sở:** chứng minh riêng một số kích thước nhỏ, rồi bắt đầu bước quy nạp từ `n₀` phù hợp.
- **Dùng dạng cận linh hoạt hơn:** nếu nghiệm dự kiến có nhiều thành phần, giữ chúng trong giả thuyết thay vì chỉ giữ hạng chi phối.

Mỗi điều chỉnh phải được kiểm tra lại bằng đại số. Không phải cứ thêm một số hạng là chứng minh sẽ thành công; mục tiêu là tạo ra một bất đẳng thức đủ mạnh và được duy trì qua bước quy nạp.

## 7. Quy nạp yếu và quy nạp mạnh

Với truy hồi chỉ phụ thuộc vào `T(n/2)`, một giả thuyết cho kích thước `n/2` thường đủ. Nhưng có truy hồi phụ thuộc vào nhiều kích thước nhỏ hơn, chẳng hạn:

\[
T(n)\le T(n-1)+T(n-2)+c.
\]

Khi đó, để chứng minh mệnh đề tại `n`, ta cần dùng giả thuyết cho cả `n-1` và `n-2`. Quy nạp mạnh thuận tiện hơn vì giả sử mệnh đề đúng với mọi kích thước từ trường hợp cơ sở đến `n-1`.

Sự khác biệt nằm ở phạm vi giả định quy nạp:

- **Quy nạp yếu:** giả sử mệnh đề đúng tại một kích thước liền trước.
- **Quy nạp mạnh:** giả sử mệnh đề đúng với tất cả kích thước nhỏ hơn trong miền xét.

Cả hai đều là nguyên lý quy nạp hợp lệ. Hãy chọn dạng phù hợp với các đối số xuất hiện trong truy hồi. Với truy hồi chia thành các bài toán con có kích thước nhỏ hơn `n`, quy nạp mạnh thường giúp xử lý các phép làm tròn và kích thước con không đồng nhất.

## 8. Xử lý floor, ceil và trường hợp cơ sở

Trong thuật toán thực tế, kích thước đầu vào không phải lúc nào cũng chia hết cho `b`. Truy hồi có thể có dạng:

\[
T(n)\le T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+cn.
\]

Khi chứng minh cận trên, giả thuyết cần áp dụng cho cả hai kích thước con. Vì cả hai đều nhỏ hơn `n` khi `n ≥ 2`, quy nạp mạnh là một lựa chọn tự nhiên.

Nếu dùng cận `U(m)` cho mọi `m < n`, ta có:

\[
T(n)\le U(\lfloor n/2\rfloor)+U(\lceil n/2\rceil)+cn.
\]

Sau đó cần chứng minh vế phải không vượt quá `U(n)`. Việc thay `floor` và `ceil` bằng `n/2` chỉ được thực hiện nếu có lập luận cho thấy sai khác làm tròn không phá vỡ bất đẳng thức.

Các trường hợp cơ sở cũng phải bao phủ mọi kích thước mà truy hồi không áp dụng, chẳng hạn `n=0`, `n=1` hoặc một khoảng kích thước nhỏ. Không được bỏ qua chúng chỉ vì chúng không ảnh hưởng bậc tiệm cận.

## 9. Phương pháp thế chứng minh cận trên khác gì giải nghiệm chính xác?

Phương pháp thế không yêu cầu tìm công thức đóng của `T(n)`. Ta chỉ cần chứng minh một hàm ứng viên chặn trên chi phí.

| Khía cạnh | Giải nghiệm chính xác | Chứng minh cận trên bằng thế |
| --- | --- | --- |
| Mục tiêu | Tìm biểu thức nghiệm của truy hồi | Chứng minh `T(n)≤U(n)` |
| Thông tin cần | Thường cần phương trình và trường hợp cơ sở đầy đủ | Có thể chỉ cần bất đẳng thức cận trên |
| Kết quả | Có thể cho biểu thức chính xác | Cho cận `O(U(n))` |
| Công cụ chính | Khai triển, biến đổi, cây đệ quy, định lý | Quy nạp, thế và chọn hằng số |
| Khi hữu ích | Muốn hiểu đầy đủ nghiệm | Chỉ cần chứng minh mức tăng trưởng tối đa |

Một truy hồi có thể có nhiều cận trên đúng. Ví dụ, nếu `T(n)=Θ(n)`, thì `T(n)=O(n)`, `O(n log n)` và `O(n²)` đều đúng. Phương pháp thế chỉ chứng minh cận đã chọn; để tìm cận chặt, cần chọn cận trên đủ tốt và chứng minh thêm cận dưới.

## 10. Mẹo chọn hàm ứng viên

Một số nguồn giúp dự đoán `U(n)` trước khi bắt đầu chứng minh:

- **Khai triển vài mức:** quan sát số hạng xuất hiện sau mỗi lần thế.
- **Cây đệ quy:** tính tổng chi phí theo mức và chi phí tại lá.
- **Định lý Master:** nếu truy hồi thỏa giả định, dùng kết quả để đề xuất bậc nghiệm.
- **So sánh với tổng quen thuộc:** nhận diện tổng cấp số nhân, tổng số nguyên liên tiếp hoặc tổng có trọng số.
- **Thử nghiệm số nhỏ:** tính một vài giá trị để phát hiện dạng tăng trưởng có thể có; đây chỉ là gợi ý, không thay thế chứng minh.

Sau khi có dự đoán, hãy giữ các hạng phụ cần thiết trong giả thuyết. Ví dụ, nếu bước thế sinh ra `+n`, một giả thuyết chỉ có `Cn log n` có thể chưa đủ trong một số truy hồi; thêm `Dn` có thể giúp xử lý trường hợp cơ sở hoặc phần dư. Nếu sinh ra `+1`, một hằng số phụ hoặc một số hạng hiệu chỉnh có thể cần thiết.

## 11. Sơ đồ thực hiện phương pháp thế

```mermaid
flowchart TD
    A[Đọc truy hồi và trường hợp cơ sở] --> B[Đề xuất cận trên U(n)]
    B --> C[Phát biểu mệnh đề quy nạp]
    C --> D[Kiểm tra các trường hợp cơ sở]
    D --> E[Giả sử cận đúng ở kích thước nhỏ hơn]
    E --> F[Thế giả thuyết vào truy hồi]
    F --> G{Bất đẳng thức có khép kín?}
    G -->|Có| H[Chọn hằng số và hoàn tất quy nạp]
    G -->|Không| I[Tăng cường hoặc điều chỉnh giả thuyết]
    I --> C
    H --> J[Kết luận cận O]
```

## 12. Những lỗi thường gặp

- **Đoán đúng bậc nhưng bỏ qua trường hợp cơ sở:** một mệnh đề có thể đúng với mọi `n` lớn nhưng sai ở các kích thước nhỏ cần xử lý riêng.
- **Chọn hằng số quá sớm:** phải suy ra điều kiện từ bước quy nạp và cơ sở, rồi mới chọn hằng số thỏa mãn cả hai.
- **Thế cận sai chiều:** từ `T(n/2)≤U(n/2)` chỉ có thể thay vào một vế có hệ số không âm và phải giữ chiều `≤`.
- **Giả sử điều cần chứng minh:** không được dùng `T(n)≤U(n)` ở chính kích thước `n`; chỉ dùng giả thuyết ở các kích thước nhỏ hơn.
- **Bỏ qua hạng dư:** nếu phép thế tạo ra `U(n)+n` thì chưa chứng minh được `T(n)≤U(n)`.
- **Không tăng cường giả thuyết:** đôi khi cần thêm hạng tuyến tính, hằng số hoặc chuyển sang quy nạp mạnh.
- **Không nêu miền kích thước:** các công thức `n/2`, `floor` và `ceil` phải gắn với miền xác định và trường hợp cơ sở cụ thể.
- **Kết luận `Θ` từ cận trên:** phương pháp thế theo chiều `≤` chỉ chứng minh cận trên; muốn có `Θ` cần thêm cận dưới cùng bậc.
- **Nhầm cận lý thuyết với thời gian thực tế:** `O(U(n))` là phát biểu theo mô hình chi phí, không phải cam kết số giây trên một máy cụ thể.

## 13. Danh sách kiểm tra

Trước khi hoàn tất chứng minh cận trên bằng phương pháp thế, hãy kiểm tra:

- Truy hồi và các trường hợp cơ sở đã được phát biểu đầy đủ chưa?
- Hàm ứng viên `U(n)` có dựa trên một lập luận hợp lý không?
- Mệnh đề quy nạp có đủ mạnh để áp dụng cho mọi lời gọi con không?
- Các kích thước nhỏ hơn trong giả thuyết có đúng miền xác định không?
- Bước thế có giữ đúng chiều bất đẳng thức không?
- Điều kiện đối với các hằng số đã được suy ra rõ ràng chưa?
- Mọi trường hợp cơ sở đều thỏa mệnh đề không?
- Nếu bước quy nạp chưa khép kín, đã thử thêm hạng phụ hoặc dùng quy nạp mạnh chưa?
- Kết luận đang là `O`, hay đã có thêm chứng minh để kết luận `Θ`?

Phương pháp thế biến một dự đoán về tốc độ tăng trưởng thành một chứng minh quy nạp. Ta chọn cận ứng viên, thế giả thuyết vào truy hồi, xác định hằng số và kiểm tra trường hợp cơ sở. Nếu phép thế chưa khép kín, cần tăng cường giả thuyết để hấp thụ phần dư. Khi làm đúng các bước này, ta có thể chứng minh cận trên rõ ràng ngay cả khi không biết nghiệm chính xác của truy hồi.
