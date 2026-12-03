# Phân tích làm trơn với nhiễu nhỏ trên dữ liệu

Phân tích trường hợp xấu nhất đánh giá thuật toán trên đầu vào bất lợi nhất có thể. Cách đánh giá này an toàn nhưng đôi khi quá bi quan: một đầu vào đặc biệt, rất hiếm hoặc có cấu trúc suy biến có thể làm thuật toán chạy lâu, dù những dữ liệu gần với nó thường không gây ra vấn đề tương tự.

**Phân tích làm trơn** (smoothed analysis) nghiên cứu tình huống khác: trước hết một đối thủ có thể chọn đầu vào xấu tùy ý, sau đó dữ liệu bị tác động bởi một nhiễu ngẫu nhiên nhỏ theo mô hình đã nêu. Ta đo thời gian chạy kỳ vọng sau nhiễu và lấy trường hợp xấu nhất theo đầu vào ban đầu. Cách này kết hợp tính thận trọng của phân tích trường hợp xấu nhất với giả định rằng dữ liệu thực tế hiếm khi giữ nguyên những cấu hình chính xác, mong manh.

Phân tích làm trơn là một loại bảo đảm khác với cả trường hợp xấu nhất và trường hợp trung bình. Kết quả chỉ có ý nghĩa khi ta nói rõ nhiễu được lấy từ phân phối nào, có độ lớn bao nhiêu, đầu vào sau nhiễu có còn hợp lệ không và kỳ vọng được tính trên đại lượng nào.

## 1. Ba cách nhìn về hiệu năng

Gọi `A` là thuật toán, `Iₙ` là tập đầu vào hợp lệ có kích thước `n`, và `T_A(x)` là thời gian chạy trên đầu vào `x`.

### Trường hợp xấu nhất

Thời gian trường hợp xấu nhất là:

\[
T_{\mathrm{worst}}(n)
=\sup_{x\in I_n}T_A(x).
\]

Ta xét đầu vào chậm nhất trong toàn bộ tập đầu vào hợp lệ. Không cần giả định đầu vào phổ biến hay hiếm gặp.

### Trường hợp trung bình

Nếu có một phân phối xác suất `D` trên các đầu vào, thời gian trung bình là:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{x\sim D}[T_A(x)].
\]

Kết quả phụ thuộc vào phân phối `D`. Nếu phân phối không phản ánh dữ liệu thực tế, kết luận có thể không hữu ích cho ứng dụng.

### Phân tích làm trơn

Trong phân tích làm trơn, ta xét đầu vào gốc `x`, sau đó lấy nhiễu ngẫu nhiên `η` theo phân phối `D_{σ,x}` có mức nhiễu được điều khiển bởi `σ`. Một dạng định nghĩa tổng quát là:

\[
\boxed{
T_{\mathrm{smooth}}(n,\sigma)
=\sup_{x\in I_n}
\mathbb E_{\eta\sim D_{\sigma,x}}
\left[T_A(\rho(x+\eta))\right]
}
\]

Trong đó:

- `x` là đầu vào ban đầu, có thể được chọn theo cách bất lợi nhất.
- `η` là nhiễu ngẫu nhiên nhỏ được thêm vào dữ liệu.
- `σ` mô tả thang độ lớn của nhiễu.
- `ρ` là quy tắc bảo đảm đầu vào sau nhiễu vẫn hợp lệ, nếu mô hình cần một bước như vậy. Có thể thay `ρ` bằng cách định nghĩa trực tiếp phân phối chỉ sinh ra đầu vào hợp lệ.
- `T_A` là thời gian chạy của thuật toán trên đầu vào đã bị nhiễu.

Nếu thuật toán `A` cũng có ngẫu nhiên nội bộ `R`, kỳ vọng có thể lấy thêm theo `R`:

\[
\sup_{x\in I_n}
\mathbb E_{\eta,R}[T_A(\rho(x+\eta);R)].
\]

Điểm cốt lõi là thứ tự lượng hóa: đối thủ chọn `x` trước, sau đó nhiễu được lấy ngẫu nhiên. Đối thủ không được quan sát nhiễu rồi chọn lại đầu vào để chống lại chính nhiễu đó.

## 2. Phân tích làm trơn khác phân tích trung bình như thế nào?

Hai phương pháp đều dùng kỳ vọng, nhưng phân phối được đặt ở vị trí khác nhau.

| Tiêu chí | Trường hợp xấu nhất | Trường hợp trung bình | Phân tích làm trơn |
| --- | --- | --- | --- |
| Đầu vào được xét | Mọi đầu vào hợp lệ | Lấy theo một phân phối cố định | Đầu vào gốc có thể là xấu nhất |
| Nguồn biến thiên | Không có | Phân phối của đầu vào | Nhiễu nhỏ thêm vào đầu vào gốc |
| Đại lượng chính | Supremum thời gian chạy | Kỳ vọng theo phân phối đầu vào | Supremum theo đầu vào gốc của kỳ vọng sau nhiễu |
| Giả định quan trọng | Không cần phân phối | Cần mô hình dữ liệu đầu vào | Cần mô hình nhiễu và mức nhiễu |

Ví dụ, một phân tích trung bình có thể giả sử các hoán vị xuất hiện đồng đều. Phân tích làm trơn cho phép đầu vào gốc là hoán vị bất lợi nhất, rồi áp dụng một nhiễu nhỏ theo mô hình được chọn. Hai kết quả trả lời những câu hỏi khác nhau.

Không nên gọi một kết quả là “làm trơn” chỉ vì đã lấy trung bình thời gian chạy trên một bộ dữ liệu ngẫu nhiên. Phải chỉ ra đầu vào ban đầu được chọn thế nào và nhiễu nhỏ được áp dụng ra sao.

## 3. Nhiễu nhỏ được mô hình hóa như thế nào?

Giả sử dữ liệu là một vector `x ∈ R^d`. Một mô hình nhiễu cộng có dạng:

\[
\widetilde{x}=x+\eta.
\]

Độ lớn nhiễu có thể được giới hạn theo một chuẩn:

\[
\|\eta\|_2\le\sigma
\qquad\text{hoặc}\qquad
\|\eta\|_\infty\le\sigma.
\]

Hai điều kiện không giống nhau:

- Chuẩn `L₂` giới hạn độ lớn tổng hợp của vector nhiễu.
- Chuẩn `L∞` giới hạn mức thay đổi của từng tọa độ.

Một số mô hình phổ biến:

- **Nhiễu Gaussian:** mỗi tọa độ được cộng nhiễu chuẩn với độ lệch chuẩn liên quan đến `σ`.
- **Nhiễu đều:** nhiễu được lấy đều trong một đoạn, hộp hoặc miền hình học có bán kính liên quan đến `σ`.
- **Nhiễu bị chặn:** phân phối có miền hỗ trợ nằm trong một quả cầu hoặc hộp bán kính `σ`.
- **Nhiễu rời rạc:** dữ liệu nguyên hoặc cấu trúc tổ hợp được thay đổi theo một quy tắc ngẫu nhiên, chẳng hạn lật bit hoặc thay một giá trị bằng giá trị lân cận.

Không có một mô hình nhiễu duy nhất phù hợp với mọi bài toán. Chọn mô hình phải dựa trên ý nghĩa của dữ liệu và cấu trúc thuật toán đang phân tích.

## 4. Tham số σ và ý nghĩa của “nhỏ”

`σ` không tự có ý nghĩa nếu chưa gắn với thang đo dữ liệu. Nhiễu `0,01` có thể nhỏ với tọa độ đã chuẩn hóa trong `[0,1]`, nhưng rất lớn với đại lượng vốn có độ lớn `10⁻⁶`.

Khi mô tả mức nhiễu, cần nói rõ:

- Nhiễu là tuyệt đối hay tương đối theo độ lớn từng giá trị.
- Dùng chuẩn nào để đo khoảng cách giữa đầu vào gốc và đầu vào bị nhiễu.
- `σ` được chuẩn hóa theo miền dữ liệu hay đơn vị vật lý.
- Nhiễu tác động độc lập lên từng tọa độ hay có tương quan.
- Phân phối có bị cắt cụt hoặc điều kiện hóa để giữ đầu vào hợp lệ không.

Một kết quả thường có dạng thời gian làm trơn là đa thức theo kích thước đầu vào và nghịch đảo mức nhiễu, ví dụ:

\[
T_{\mathrm{smooth}}(n,\sigma)
=O\left(\operatorname{poly}(n,1/\sigma)\right).
\]

Điều này có nghĩa khi `σ` cố định, thời gian tăng đa thức theo `n`; nếu `σ` tiến rất nhanh về `0`, cận theo `1/σ` có thể lớn. Vì vậy, không nên bỏ qua sự phụ thuộc vào `σ` khi diễn giải kết quả.

## 5. Vì sao nhiễu có thể giúp phân tích thực tế hơn?

Một số thuật toán có hiệu năng rất nhạy với các cấu hình chính xác như:

- Nhiều giá trị bằng nhau hoặc gần bằng nhau.
- Các điểm hình học thẳng hàng, đồng viên hoặc trùng nhau.
- Ma trận gần suy biến.
- Nhiều ràng buộc gần song song hoặc nhiều nghiệm gần hòa nhau.
- Các trường hợp hòa (tie) khiến thuật toán phải xử lý nhiều nhánh tương đương.

Một thay đổi nhỏ có thể phá vỡ sự trùng khớp chính xác hoặc làm giảm xác suất gặp những cấu hình cực đoan. Khi đó, thuật toán có thể hoạt động ổn định hơn trên đầu vào đã bị nhiễu.

Tuy nhiên, “nhiễu làm mất suy biến chính xác” không đồng nghĩa “mọi trường hợp gần suy biến đều biến mất”. Một cấu hình gần suy biến vẫn có thể gây khó khăn về thời gian hoặc độ ổn định số. Muốn kết luận về hiệu năng, phải chứng minh một cận kỳ vọng hoặc cận xác suất theo đúng mô hình nhiễu.

## 6. Ví dụ trực quan: dữ liệu hình học suy biến

Xét một thuật toán hình học xử lý tập điểm trong mặt phẳng. Một số bước của thuật toán có thể phải quyết định ba điểm có thẳng hàng hay không, hoặc bốn điểm có cùng nằm trên một đường tròn hay không.

Nếu dữ liệu được tạo ra với tọa độ chính xác khiến nhiều bộ điểm đồng thời thỏa một quan hệ đặc biệt, thuật toán có thể phải xử lý nhiều trường hợp hòa hoặc nhánh phụ. Đây là một cấu hình suy biến (degenerate configuration).

Nếu cộng nhiễu liên tục nhỏ vào các tọa độ, xác suất một quan hệ đại số chính xác như thẳng hàng thường bằng `0`, miễn là phân phối nhiễu không tập trung trên tập suy biến đó. Điều này giải thích tại sao giả định tổng quát (general position) thường hợp lý trong một số mô hình ngẫu nhiên.

Nhưng có ba giới hạn cần nhớ:

1. Xác suất bằng `0` của suy biến chính xác không cho biết xác suất gần suy biến.
2. Thuật toán có thể vẫn chậm trên các cấu hình gần suy biến.
3. Nhiễu số học có thể làm sai dấu của phép kiểm tra nếu thuật toán dùng số thực dấu phẩy động không ổn định.

Do đó, phân tích làm trơn cần gắn với cả thuật toán và mô hình tính toán. Trong hình học tính toán, có thể cần dùng phép kiểm tra chính xác hoặc phân tích độ nhạy số để tách vấn đề hiệu năng khỏi vấn đề sai số số học.

## 7. Ví dụ nghiên cứu: thuật toán đơn hình cho quy hoạch tuyến tính

Thuật toán đơn hình (simplex) giải bài toán quy hoạch tuyến tính bằng cách di chuyển giữa các đỉnh của miền nghiệm khả thi. Có những họ đầu vào khiến số bước của thuật toán đơn hình tăng theo hàm mũ, nên phân tích trường hợp xấu nhất không cho một bảo đảm đa thức tổng quát.

Phân tích làm trơn đặt câu hỏi: nếu các hệ số hoặc dữ liệu của bài toán được nhiễu nhẹ theo một phân phối cụ thể, số bước kỳ vọng của thuật toán đơn hình có còn lớn không?

Một kết quả nghiên cứu nổi tiếng cho thấy, với những mô hình quy hoạch tuyến tính và phân phối nhiễu thỏa giả định của định lý, số bước kỳ vọng của các biến thể đơn hình có thể được chặn bởi một đa thức theo kích thước bài toán và nghịch đảo mức nhiễu. Kết quả này giải thích vì sao một thuật toán có trường hợp xấu nhất theo hàm mũ vẫn có thể hoạt động tốt trên dữ liệu có nhiễu nhỏ.

Không được suy rộng kết quả đó thành khẳng định mọi thuật toán đơn hình đều chạy đa thức trên mọi bài toán. Bảo đảm phụ thuộc vào biến thể thuật toán, cách nhiễu các hệ số, giới hạn dữ liệu và các giả định kỹ thuật trong định lý.

## 8. Một phép tính kỳ vọng minh họa

Để hiểu vì sao phải tính kỳ vọng thay vì chỉ nhìn đầu vào trung tâm, xét một hàm chi phí đồ chơi phụ thuộc vào khoảng cách `z` đến một cấu hình nhạy:

\[
C(z)=\frac{1}{|z|+\tau},\qquad \tau>0.
\]

Giả sử đầu vào gốc có `z=0` và nhiễu `δ` được lấy đều trên `[-σ,σ]`. Sau nhiễu, chi phí là:

\[
C(\delta)=\frac{1}{|\delta|+\tau}.
\]

Kỳ vọng bằng:

\[
\begin{aligned}
\mathbb E[C(\delta)]
&=\frac{1}{2\sigma}\int_{-\sigma}^{\sigma}
\frac{1}{|z|+\tau}\,dz\\
&=\frac{1}{\sigma}\int_0^\sigma
\frac{1}{z+\tau}\,dz\\
&=\boxed{\frac{1}{\sigma}
\ln\left(1+\frac{\sigma}{\tau}\right)}.
\end{aligned}
\]

Đây chỉ là một mô hình chi phí minh họa, không phải định lý về một thuật toán cụ thể. Nó cho thấy kết quả phụ thuộc cả độ lớn nhiễu `σ` và ngưỡng nhạy `τ`; chỉ nói “có thêm nhiễu” mà không định lượng hai tham số sẽ không đủ để kết luận.

Một ví dụ cảnh báo khác là `C(z)=1/|z|` với `δ` đều trên `[-σ,σ]`. Dù xác suất `δ=0` bằng `0`, kỳ vọng:

\[
\mathbb E\left[\frac1{|\delta|}\right]
=\frac1\sigma\int_0^\sigma\frac1z\,dz
=+\infty.
\]

Vì vậy, việc một điểm suy biến có xác suất bằng `0` không tự động bảo đảm chi phí kỳ vọng hữu hạn. Cần kiểm soát cả hành vi gần điểm suy biến và đuôi phân phối.

## 9. Kỳ vọng không giống bảo đảm xác suất cao

Một kết quả smoothed analysis thường chặn kỳ vọng:

\[
\mathbb E[T_A(\widetilde{x})]\le P(n,1/\sigma)
\]

với một đa thức `P`. Điều này không có nghĩa mọi đầu vào bị nhiễu đều chạy trong thời gian `P`.

Nếu `T` không âm, bất đẳng thức Markov cho:

\[
\Pr[T\ge t]\le\frac{\mathbb E[T]}{t}.
\]

Đây là một cận xác suất tổng quát nhưng có thể khá lỏng. Muốn chứng minh thuật toán chạy nhanh với xác suất rất cao, cần một cận đuôi mạnh hơn hoặc phân tích tập trung xác suất phù hợp.

Vì vậy, khi đọc một kết quả, hãy phân biệt:

- **Kỳ vọng đa thức:** trung bình theo nhiễu là đa thức.
- **Xác suất cao:** xác suất vượt một ngưỡng thời gian nhỏ.
- **Chắc chắn sau nhiễu:** mọi đầu vào trong miền hỗ trợ của nhiễu đều thỏa cận.

Ba phát biểu này không tương đương.

## 10. Phân tích làm trơn không phải thuật toán ngẫu nhiên

Phân tích làm trơn là cách đánh giá thuật toán dưới một mô hình nhiễu đầu vào. Bản thân thuật toán có thể tất định. Ngẫu nhiên xuất hiện từ quá trình làm nhiễu dữ liệu.

Ngược lại, một thuật toán ngẫu nhiên có thể chọn pivot ngẫu nhiên, lấy mẫu hoặc tung đồng xu trong khi giữ nguyên đầu vào. Khi phân tích thuật toán ngẫu nhiên, ta lấy kỳ vọng theo lựa chọn ngẫu nhiên nội bộ của thuật toán. Hai nguồn ngẫu nhiên có thể cùng tồn tại nhưng cần được tách riêng:

\[
\mathbb E_{\eta,R}[T_A(x+\eta;R)].
\]

Nếu thuật toán có ngẫu nhiên nội bộ, phải nói rõ bảo đảm đang lấy kỳ vọng theo nhiễu, theo thuật toán hay theo cả hai.

## 11. Chọn mô hình nhiễu hợp lý

Một phân tích làm trơn có sức thuyết phục khi mô hình nhiễu phản ánh được sai lệch nhỏ có thể xảy ra trong dữ liệu.

Hãy xác định:

- **Đối tượng bị nhiễu:** tọa độ, hệ số ma trận, trọng số cạnh, giá trị đo, tham số mô hình hay bit dữ liệu.
- **Miền hợp lệ:** sau khi nhiễu, dữ liệu có còn thỏa ràng buộc như không âm, chuẩn hóa hoặc tính nguyên không?
- **Phân phối:** Gaussian, đều, phân phối bị chặn hay phân phối rời rạc nào?
- **Mức nhiễu:** `σ` được đo theo chuẩn nào và đơn vị nào?
- **Sự phụ thuộc:** các tọa độ độc lập hay có tương quan?
- **Đối thủ:** đầu vào gốc được phép chọn tùy ý đến mức nào?
- **Đại lượng:** thời gian kỳ vọng, số phép toán, số bước lặp, bộ nhớ hay xác suất vượt ngưỡng?

Nếu phép nhiễu có thể tạo ra dữ liệu không hợp lệ, phải quy định cách xử lý. Chẳng hạn, nhiễu Gaussian có hỗ trợ trên toàn trục thực có thể làm một trọng số vốn không âm trở thành âm. Ta có thể dùng phân phối bị cắt cụt, điều kiện hóa trên miền hợp lệ hoặc định nghĩa phép chiếu, nhưng mỗi lựa chọn tạo ra một mô hình khác và cần được ghi rõ.

## 12. Quy trình thực hiện một phân tích làm trơn

Khi phân tích một thuật toán bằng smoothed analysis, có thể làm theo các bước:

1. Xác định thuật toán `A`, miền đầu vào hợp lệ và kích thước `n`.
2. Tìm cấu hình đầu vào xấu trong phân tích trường hợp xấu nhất và xác định vì sao nó làm thuật toán chậm.
3. Chọn biến dữ liệu có thể bị nhiễu và xác định mô hình nhiễu `D_{σ,x}`.
4. Chứng minh hoặc bảo đảm đầu vào sau nhiễu vẫn nằm trong miền hợp lệ.
5. Viết đại lượng cần chặn: `sup_x E_η[T_A(ρ(x+η))]`.
6. Phân tích thời gian theo các đặc trưng của đầu vào bị nhiễu, chẳng hạn số cấu hình gần suy biến hoặc số lần thuật toán phải xử lý trường hợp khó.
7. Tính kỳ vọng hoặc chặn xác suất của các đặc trưng đó.
8. Cộng các thành phần chi phí và giữ rõ phụ thuộc vào `n` và `σ`.
9. Kiểm tra xem kết quả là kỳ vọng, xác suất cao hay cận chắc chắn.
10. Nêu rõ các giả định và giới hạn của kết luận.

```mermaid
flowchart TD
    A[Chọn thuật toán và miền đầu vào] --> B[Xác định cấu hình xấu]
    B --> C[Định nghĩa nhiễu và mức σ]
    C --> D[Đảm bảo đầu vào sau nhiễu hợp lệ]
    D --> E[Viết sup theo đầu vào gốc và kỳ vọng theo nhiễu]
    E --> F[Phân tích thời gian trên dữ liệu bị nhiễu]
    F --> G[Chặn kỳ vọng hoặc xác suất đuôi]
    G --> H[Báo cáo cận theo n và σ cùng giả định]
```

## 13. Những giới hạn và cách diễn giải thận trọng

- **Không xóa bỏ trường hợp xấu nhất tuyệt đối:** thuật toán vẫn có thể có đầu vào bị nhiễu khiến nó chạy lâu; smoothed analysis chặn kỳ vọng trên nhiễu theo mô hình đã chọn.
- **Không tự động đại diện cho dữ liệu thực:** phân phối nhiễu phải có lý do phù hợp với ứng dụng.
- **Phụ thuộc mạnh vào `σ`:** cận đa thức theo `1/σ` có thể rất lớn nếu mức nhiễu cực nhỏ.
- **Không phải mọi nhiễu đều giống nhau:** thay chuẩn, phân phối hoặc cách bảo toàn miền hợp lệ có thể làm thay đổi kết quả.
- **Không suy ra xác suất cao từ kỳ vọng một cách tùy tiện:** kỳ vọng đa thức không đồng nghĩa mọi lần chạy đều đa thức với xác suất áp đảo.
- **Không đồng nghĩa ổn định số:** nhiễu có thể tránh suy biến chính xác nhưng thuật toán số vẫn có thể chịu sai số lớn gần vùng nhạy.
- **Không thay thế cận worst-case khi có yêu cầu bảo đảm tuyệt đối:** hệ thống an toàn hoặc thời gian thực cứng có thể vẫn cần giới hạn trường hợp xấu nhất.
- **Cần tính đúng kích thước mã hóa:** nếu dữ liệu số có độ chính xác tùy ý, chi phí đọc và xử lý phụ thuộc số bit chứ không chỉ số trường dữ liệu.

## 14. Những lỗi thường gặp

- **Nhầm với average-case:** smoothed analysis vẫn lấy trường hợp xấu nhất theo đầu vào gốc.
- **Không nêu phân phối nhiễu:** kỳ vọng không có nghĩa nếu chưa xác định biến ngẫu nhiên và phân phối.
- **Nói nhiễu “nhỏ” mà không định lượng:** cần có chuẩn, đơn vị và tham số `σ`.
- **Đối thủ chọn đầu vào sau khi biết nhiễu:** điều này thay đổi thứ tự lượng hóa và không còn là mô hình chuẩn đang xét.
- **Bỏ qua miền hợp lệ:** nhiễu có thể phá vỡ ràng buộc dữ liệu nếu không được xử lý.
- **Suy ra thời gian nhanh cho mọi mẫu:** kết quả kỳ vọng không phải cận chắc chắn cho từng đầu vào.
- **Cho rằng xác suất suy biến bằng 0 là đủ:** các cấu hình gần suy biến vẫn có thể tạo ra thời gian lớn hoặc sai số số học.
- **Bỏ qua sự phụ thuộc `1/σ`:** cận có thể mất tính hữu ích khi nhiễu quá nhỏ.
- **Khẳng định một định lý cho mọi biến thể thuật toán:** kết quả nghiên cứu luôn gắn với thuật toán, phân phối và điều kiện cụ thể.

## 15. Danh sách kiểm tra

Trước khi sử dụng hoặc trình bày một bảo đảm làm trơn, hãy tự hỏi:

- Đầu vào gốc có được phép là trường hợp xấu nhất không?
- Nhiễu được thêm vào dữ liệu nào và theo phân phối nào?
- `σ` được đo theo chuẩn và thang đo nào?
- Đầu vào sau nhiễu có luôn hợp lệ không?
- Kỳ vọng lấy theo nhiễu, ngẫu nhiên nội bộ của thuật toán hay cả hai?
- Đang chặn kỳ vọng thời gian hay xác suất vượt ngưỡng?
- Kết quả phụ thuộc `n` và `1/σ` như thế nào?
- Các trường hợp gần suy biến đã được xử lý trong chứng minh chưa?
- Kết luận có bị mở rộng quá phạm vi của mô hình và định lý không?

Phân tích làm trơn đặt một câu hỏi thực tế hơn cho nhiều thuật toán nhạy với dữ liệu: nếu đầu vào ban đầu có thể rất bất lợi nhưng dữ liệu bị thay đổi một lượng nhỏ theo một mô hình ngẫu nhiên xác định, thời gian chạy kỳ vọng sẽ ra sao? Câu trả lời vẫn giữ tinh thần trường hợp xấu nhất ở đầu vào gốc, đồng thời định lượng tác động của nhiễu. Để bảo đảm có ý nghĩa, phải công bố rõ phân phối, mức nhiễu, miền hợp lệ và loại kết luận đang được chứng minh.
