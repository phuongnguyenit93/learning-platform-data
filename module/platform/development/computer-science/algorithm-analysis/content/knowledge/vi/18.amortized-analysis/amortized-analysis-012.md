# Thế năng ban đầu, cận dưới thế năng và tổng dạng triệt tiêu

Phương pháp thế năng (potential method) chứng minh chi phí khấu hao bằng cách gán cho mỗi trạng thái của cấu trúc dữ liệu một giá trị `Φ` biểu diễn lượng công việc hoặc tín dụng đang tích lũy. Chi phí khấu hao của một thao tác bằng chi phí thực tế cộng phần thay đổi thế năng sau thao tác đó.

Trong lời giải đơn giản, người ta thường giả sử thế năng ban đầu bằng `0` và thế năng luôn không âm. Nhưng nhiều cấu trúc dữ liệu bắt đầu từ một trạng thái đã có sẵn phần tử hoặc tài nguyên; khi đó `Φ(D₀)` có thể khác `0`. Thế năng cũng có thể được định nghĩa bằng một công thức có giá trị âm, miễn là ta chứng minh được nó có một cận dưới `L` trên mọi trạng thái có thể đạt tới.

Điểm mấu chốt là tổng các hiệu thế năng sẽ triệt tiêu theo từng cặp liên tiếp. Sau khi cộng qua `m` thao tác, chỉ còn thế năng cuối và thế năng đầu. Nhờ cận dưới của thế năng cuối, ta thu được một cận tổng có thêm khoản ngân sách ban đầu `Φ(D₀)-L`. Bài học này thiết lập công thức tổng quát, giải thích ý nghĩa của khoản ngân sách đó và chỉ ra vì sao không thể bỏ qua điều kiện thế năng bị chặn dưới.

## 1. Trạng thái, chi phí thực tế và thế năng

Xét một cấu trúc dữ liệu bắt đầu ở trạng thái `D₀` và thực hiện chuỗi `m` thao tác. Sau thao tác thứ `i`, trạng thái là `Dᵢ`.

Ký hiệu:

- `cᵢ`: chi phí thực tế của thao tác thứ `i`.
- `Φ(Dᵢ)`: thế năng của trạng thái sau thao tác thứ `i`.
- `Φ(D₀)`: thế năng của trạng thái ban đầu, trước khi chuỗi thao tác bắt đầu.
- `ĉᵢ`: chi phí khấu hao được gán cho thao tác thứ `i`.

Định nghĩa chi phí khấu hao:

\[
\boxed{\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).}
\]

Có ba tình huống:

- Nếu thế năng tăng, thao tác tạo thêm tín dụng cho tương lai; chi phí khấu hao lớn hơn chi phí thực tế.
- Nếu thế năng giảm, thao tác sử dụng tín dụng đã tích lũy; chi phí khấu hao nhỏ hơn chi phí thực tế.
- Nếu thế năng không đổi, chi phí khấu hao bằng chi phí thực tế.

Thế năng là công cụ toán học để hạch toán chi phí. Nó không nhất thiết là năng lượng vật lý hay lượng bộ nhớ thực sự được cấp phát.

## 2. Từ chi phí từng thao tác đến tổng dạng triệt tiêu

Tổng chi phí thực tế của `m` thao tác là:

\[
C_m=\sum_{i=1}^{m}c_i.
\]

Tổng chi phí khấu hao là:

\[
\begin{aligned}
\hat C_m
&=\sum_{i=1}^{m}\hat c_i\\
&=\sum_{i=1}^{m}\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=\sum_{i=1}^{m}c_i
+\underbrace{(\Phi(D_1)-\Phi(D_0))}_{\text{thao tác 1}}\\
&\quad+\underbrace{(\Phi(D_2)-\Phi(D_1))}_{\text{thao tác 2}}\\
&\quad+\cdots\\
&\quad+\underbrace{(\Phi(D_m)-\Phi(D_{m-1}))}_{\text{thao tác }m}.
\end{aligned}
\]

Các hạng trung gian triệt tiêu:

\[
-\Phi(D_1)+\Phi(D_1),\quad
-\Phi(D_2)+\Phi(D_2),\quad\ldots
\]

Chỉ còn thế năng ở hai đầu chuỗi:

\[
\boxed{\hat C_m=C_m+\Phi(D_m)-\Phi(D_0).}
\]

Đây là tổng dạng triệt tiêu (telescoping sum). Công thức đúng với mọi giá trị thế năng ban đầu; không cần giả sử `Φ(D₀)=0`.

Biến đổi lại:

\[
\boxed{C_m=\hat C_m+\Phi(D_0)-\Phi(D_m).}
\]

Đẳng thức này là điểm xuất phát để chứng minh cận tổng.

## 3. Trường hợp chuẩn: thế năng không âm và ban đầu bằng 0

Trong nhiều ví dụ giáo khoa, ta chọn thế năng sao cho:

\[
\Phi(D)\ge0
\quad\text{với mọi trạng thái có thể đạt tới},
\]

và cấu trúc bắt đầu ở trạng thái có:

\[
\Phi(D_0)=0.
\]

Khi đó, từ tổng dạng triệt tiêu:

\[
C_m=\hat C_m-\Phi(D_m).
\]

Vì `Φ(Dₘ)≥0`:

\[
\boxed{C_m\le\hat C_m.}
\]

Do đó, nếu mỗi thao tác có chi phí khấu hao không vượt một hằng số `a`:

\[
\hat c_i\le a,
\]

thì:

\[
C_m\le\sum_{i=1}^{m}\hat c_i\le am.
\]

Tổng chi phí thực tế là `O(m)`, tức chi phí khấu hao mỗi thao tác là `O(1)`.

Đây là trường hợp thuận tiện nhất, nhưng không phải điều kiện bắt buộc của phương pháp thế năng.

## 4. Khi thế năng ban đầu khác 0

Giả sử thế năng vẫn không âm nhưng trạng thái ban đầu đã có tín dụng:

\[
\Phi(D)\ge0,\qquad \Phi(D_0)=P_0>0.
\]

Từ tổng dạng triệt tiêu:

\[
C_m=\hat C_m+P_0-\Phi(D_m).
\]

Vì thế năng cuối không âm:

\[
\boxed{C_m\le\hat C_m+P_0.}
\]

Khoản `P₀` là tín dụng đã tích lũy trước khi chuỗi đang phân tích bắt đầu. Các thao tác trong chuỗi có thể sử dụng khoản tín dụng đó để trả cho công việc thực tế.

Nếu tổng chi phí khấu hao là `O(m)`, ta chỉ suy ra:

\[
C_m=O(m+P_0).
\]

Muốn kết luận `Cₘ=O(m)`, cần thêm `P₀=O(m)` hoặc `P₀=O(1)`; không thể bỏ qua thế năng ban đầu nếu nó tăng theo kích thước trạng thái ban đầu.

## 5. Thế năng chỉ cần có cận dưới L

Một hàm thế năng không nhất thiết phải không âm. Điều kiện đủ tổng quát hơn là tồn tại một hằng số `L` sao cho:

\[
\boxed{\Phi(D)\ge L}
\]

với mọi trạng thái `D` có thể đạt tới trong mô hình đang xét.

Vì `Φ(Dₘ)≥L`, từ đẳng thức tổng:

\[
C_m=\hat C_m+\Phi(D_0)-\Phi(D_m)
\]

ta được:

\[
\boxed{C_m\le\hat C_m+\Phi(D_0)-L.}
\]

Đặt:

\[
P_0=\Phi(D_0)-L\ge0,
\]

ta có dạng dễ diễn giải:

\[
\boxed{C_m\le\hat C_m+P_0.}
\]

Nếu `ĉᵢ≤a` cho mọi thao tác, thì:

\[
\boxed{C_m\le am+\Phi(D_0)-L.}
\]

Vậy cận dưới `L` cho biết thế năng cuối không thể giảm thấp hơn mức nào; chênh lệch giữa thế năng ban đầu và cận dưới là ngân sách tối đa mà chuỗi thao tác có thể rút ra từ trạng thái ban đầu.

## 6. Dịch thế năng để đưa cận dưới về 0

Nếu `Φ(D)≥L`, ta có thể định nghĩa một hàm mới:

\[
\Psi(D)=\Phi(D)-L.
\]

Khi đó:

\[
\Psi(D)\ge0.
\]

Đặc biệt, hiệu thế năng không thay đổi:

\[
\begin{aligned}
\Psi(D_i)-\Psi(D_{i-1})
&=(\Phi(D_i)-L)-(\Phi(D_{i-1})-L)\\
&=\Phi(D_i)-\Phi(D_{i-1}).
\end{aligned}
\]

Vì vậy, chi phí khấu hao tính từ `Ψ` giống hệt chi phí khấu hao tính từ `Φ`:

\[
\hat c_i=c_i+\Delta\Psi_i=c_i+\Delta\Phi_i.
\]

Ta đã đưa cận dưới về `0` mà không thay đổi bất kỳ chi phí khấu hao nào. Thế năng ban đầu mới là:

\[
\Psi(D_0)=\Phi(D_0)-L.
\]

Đây chính là ngân sách ban đầu `P₀`. Dịch một hằng số khỏi hàm thế năng không thay đổi các hiệu liên tiếp, nhưng giúp nhìn rõ điều kiện không âm và lượng tín dụng ban đầu.

## 7. Ví dụ số: thế năng có giá trị âm nhưng bị chặn dưới

Giả sử một cấu trúc có thế năng:

\[
\Phi(D)=size(D)-5.
\]

Vì kích thước không âm, ta có:

\[
\Phi(D)\ge -5.
\]

Do đó `L=-5`. Nếu trạng thái ban đầu có `3` phần tử:

\[
\Phi(D_0)=3-5=-2.
\]

Ngân sách ban đầu so với cận dưới là:

\[
P_0=\Phi(D_0)-L=-2-(-5)=3.
\]

Nếu thực hiện ba thao tác pop, thế năng lần lượt là:

\[
-2,\ -3,\ -4,\ -5.
\]

Giả sử mỗi pop có chi phí thực tế `1`. Mỗi thao tác làm thế năng giảm `1`, nên:

\[
\hat c_i=1+(-1)=0.
\]

Tổng chi phí khấu hao là `0`, còn tổng chi phí thực tế là `3`. Công thức tổng cho:

\[
C_3=\hat C_3+\Phi(D_0)-\Phi(D_3)
=0+(-2)-(-5)=3.
\]

Thế năng cuối đạt cận dưới `-5`; toàn bộ ngân sách ban đầu `3` đã được sử dụng. Nếu dịch hàm thế năng lên `5`, ta nhận `Ψ(D)=size(D)`, bắt đầu ở `3` và kết thúc ở `0`; kết quả chi phí không thay đổi.

## 8. Ví dụ stack với trạng thái ban đầu không rỗng

Xét stack có `n₀` phần tử ngay trước khi chuỗi thao tác bắt đầu. Chọn:

\[
\Phi(D)=|D|.
\]

Thế năng luôn không âm, nhưng:

\[
\Phi(D_0)=n_0.
\]

Với mô hình chi phí mỗi lần `push` hoặc `pop` là `1`, ta có:

- `push`: chi phí thực tế `1`, thế năng tăng `1`, nên chi phí khấu hao `2`.
- `pop`: chi phí thực tế `1`, thế năng giảm `1`, nên chi phí khấu hao `0`.

Nếu chuỗi có `p` lần push và `q` lần pop hợp lệ, tổng chi phí khấu hao là `2p`. Từ cận dưới `0`:

\[
C_m\le2p+n_0\le2m+n_0.
\]

Kết quả là `O(m+n₀)`. Nếu stack ban đầu rỗng (`n₀=0`), ta thu lại cận `O(m)`. Nếu trạng thái ban đầu chứa nhiều phần tử, không thể xóa hạng `n₀` khỏi chứng minh chỉ bằng cách nói mỗi thao tác có chi phí khấu hao hằng số.

Đây là cách đọc đúng ý nghĩa của thế năng ban đầu: nó đại diện cho tín dụng được mang từ trước vào chuỗi đang phân tích.

## 9. Ví dụ tổng quát với thế năng cuối còn dư

Từ:

\[
C_m=\hat C_m+\Phi(D_0)-\Phi(D_m),
\]

ta thấy thế năng cuối càng lớn thì tổng chi phí thực tế càng nhỏ so với tổng chi phí khấu hao. Phần chênh lệch `Φ(Dₘ)-L` là tín dụng vẫn còn trong cấu trúc sau chuỗi thao tác.

Ví dụ, nếu:

\[
\Phi(D_0)=10,\quad L=0,\quad \hat C_m=20,
\quad \Phi(D_m)=4,
\]

thì:

\[
C_m=20+10-4=26.
\]

Ngân sách ban đầu là `10`; cuối chuỗi còn lại `4`; lượng tín dụng ròng đã dùng là `6`. Cận tổng tổng quát cho:

\[
C_m\le20+10=30,
\]

và giá trị thực tế `26` thỏa cận đó.

Nếu thế năng cuối đúng bằng cận dưới, toàn bộ ngân sách ban đầu đã được sử dụng và cận tổng đạt sát nhất theo công thức này. Nếu thế năng cuối cao hơn cận dưới, phần tín dụng còn dư làm tổng chi phí thực tế nhỏ hơn cận trên.

## 10. Vì sao thế năng phải bị chặn dưới?

Nếu thế năng có thể giảm không giới hạn, công thức triệt tiêu vẫn đúng nhưng không còn cận trên hữu ích cho chi phí thực tế.

Xét một chuỗi có `m` thao tác, mỗi thao tác có chi phí thực tế:

\[
c_i=1.
\]

Chọn một hàm thế năng không hợp lệ cho mục đích chứng minh:

\[
\Phi(D_i)=-i.
\]

Khi đó:

\[
\hat c_i=1+(-i)-(-(i-1))=0.
\]

Tổng chi phí khấu hao bằng `0`, nhưng tổng chi phí thực tế là `m`. Điều này không tạo ra bảo đảm miễn phí; thế năng đã giảm từ `0` xuống `-m`, tức giảm không giới hạn theo độ dài chuỗi.

Từ công thức tổng:

\[
C_m=0+0-(-m)=m.
\]

Không tồn tại hằng số `L` độc lập với `m` sao cho `Φ(D)≥L`. Vì thế, ta không thể thay `Φ(Dₘ)` bằng một cận dưới cố định để suy ra `Cₘ≤O(m)` từ tổng chi phí khấu hao.

Điều kiện bị chặn dưới ngăn phép chứng minh dùng một lượng tín dụng âm ngày càng lớn để che giấu chi phí thực tế.

## 11. Thế năng ban đầu và điều kiện để có cận O(m)

Giả sử đã chứng minh:

\[
\hat c_i\le a
\quad\text{cho mọi thao tác }i,
\]

và thế năng có cận dưới `L`. Khi đó:

\[
C_m\le am+\Phi(D_0)-L.
\]

Ta có các trường hợp:

| Điều kiện ban đầu | Cận tổng suy ra | Cách diễn giải |
| --- | --- | --- |
| `Φ(D₀)=L` | `Cₘ≤am` | Không có tín dụng ban đầu vượt mức nền |
| `Φ(D₀)-L=O(1)` | `Cₘ=O(m)` | Ngân sách ban đầu chỉ là hằng số |
| `Φ(D₀)-L=O(m)` | `Cₘ=O(m)` | Ngân sách ban đầu cùng bậc với số thao tác |
| `Φ(D₀)-L=O(n₀)` | `Cₘ=O(m+n₀)` | Phải tính cả kích thước trạng thái ban đầu |
| `Φ(D₀)-L` không bị chặn theo `m` hoặc kích thước đầu vào | Chưa đủ để kết luận `O(m)` | Cần thêm giả định hoặc một phân tích khác |

Nếu mục tiêu là chi phí khấu hao `O(1)` cho mỗi thao tác trong mọi chuỗi bắt đầu từ trạng thái tùy ý, cần kiểm soát lượng thế năng ban đầu so với độ dài chuỗi. Một chứng minh chỉ đúng khi bắt đầu từ trạng thái rỗng không tự động áp dụng cho trạng thái đã tích lũy kích thước hoặc tín dụng lớn.

## 12. Chi phí khấu hao âm có hợp lệ không?

Có. Một thao tác có thể có chi phí khấu hao âm nếu nó làm giảm thế năng nhiều hơn chi phí thực tế của nó:

\[
\hat c_i=c_i+\Delta\Phi_i<0.
\]

Điều này không có nghĩa chi phí thực tế âm. Nó chỉ nói thao tác đang giải phóng lượng tín dụng đã tích lũy trước đó.

Trong ví dụ stack, `pop` có chi phí thực tế `1`, nhưng chi phí khấu hao `0` vì thế năng giảm `1`. Nếu một thao tác giải phóng nhiều thế năng hơn chi phí thực tế, chi phí khấu hao thậm chí có thể âm.

Khi chứng minh cận trên tổng, điều cần thiết là tổng chi phí khấu hao được chặn trên và thế năng có cận dưới. Không bắt buộc từng `ĉᵢ` phải không âm. Tuy nhiên, nếu muốn diễn giải mỗi thao tác như một khoản phí không âm trong mô hình kế toán, ta có thể cần chọn một hàm thế năng hoặc cách phân bổ tín dụng khác.

## 13. Chọn hàm thế năng và cận dưới phù hợp

Một hàm thế năng hữu ích cần thỏa ba yêu cầu:

1. **Phụ thuộc vào trạng thái:** `Φ(D)` được xác định bởi trạng thái cấu trúc, không phụ thuộc trực tiếp vào tương lai chưa xảy ra.
2. **Có cận dưới trên miền đang xét:** tồn tại `L` áp dụng cho mọi trạng thái có thể đạt tới trong chuỗi.
3. **Hiệu thế năng dễ tính:** `Φ(Dᵢ)-Φ(Dᵢ₋₁)` có thể tính hoặc chặn được cho từng thao tác.

Không cần hàm thế năng phải phản ánh chính xác số byte hay số phép toán còn phải thực hiện. Nó chỉ cần giúp hạch toán tổng chi phí.

Khi chọn `Φ`, hãy kiểm tra:

- Trạng thái rỗng có thế năng bao nhiêu?
- Trạng thái ban đầu thực tế có thế năng bao nhiêu?
- Có trạng thái hợp lệ nào làm thế năng âm rất lớn không?
- Cận dưới `L` có độc lập với độ dài chuỗi thao tác không?
- Một thao tác tăng hoặc giảm thế năng bao nhiêu?
- Có thể chứng minh chi phí khấu hao mỗi thao tác bị chặn trên không?

Nếu hàm thế năng có cận dưới `L` khác `0`, có thể dịch hàm lên `-L` để thu được hàm không âm mà không làm thay đổi chi phí khấu hao.

## 14. Cách viết chứng minh tổng quát

Một lời giải rõ ràng có thể trình bày theo khuôn sau:

**Bước 1 — Định nghĩa trạng thái và thế năng.** Viết `Φ(D)` cùng miền trạng thái hợp lệ.

**Bước 2 — Xác định cận dưới.** Chứng minh `Φ(D)≥L` cho mọi trạng thái có thể đạt tới.

**Bước 3 — Tính thế năng ban đầu.** Tính `Φ(D₀)` từ trạng thái thực tế trước chuỗi thao tác.

**Bước 4 — Tính chi phí khấu hao.** Với mỗi loại thao tác, tính:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

**Bước 5 — Cộng qua chuỗi.** Dùng tổng dạng triệt tiêu:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\]

**Bước 6 — Dùng cận dưới.** Suy ra:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-L.
\]

**Bước 7 — Kết luận.** Nếu tổng chi phí khấu hao là `O(m)` và khoản ban đầu `Φ(D₀)-L` cũng được kiểm soát, nêu cận tổng tương ứng.

## 15. Sơ đồ quan hệ giữa các đại lượng

```mermaid
flowchart TD
    A[Trạng thái ban đầu D0] --> B[Tính thế năng Phi D0]
    B --> C[Thực hiện m thao tác]
    C --> D[Tính chi phí thực tế ci và thay đổi thế năng]
    D --> E[Chi phí khấu hao ci + Phi Di - Phi Di-1]
    E --> F[Cộng các chi phí khấu hao]
    F --> G[Hiệu thế năng trung gian triệt tiêu]
    G --> H[Tổng = chi phí thực tế + Phi Dm - Phi D0]
    H --> I[Dùng Phi Dm >= L]
    I --> J[Chi phí thực tế <= tổng khấu hao + Phi D0 - L]
```

## 16. Những lỗi thường gặp

- **Mặc định `Φ(D₀)=0`:** trạng thái ban đầu có thể đã chứa phần tử hoặc tín dụng.
- **Chỉ chứng minh thế năng không âm ở trạng thái rỗng:** cần cận dưới trên mọi trạng thái có thể đạt tới.
- **Quên hạng thế năng ban đầu:** công thức tổng có `-Φ(D₀)` ở phía tổng khấu hao; khi giải ngược để chặn chi phí thực tế, phải cộng `Φ(D₀)`.
- **Dùng cận dưới phụ thuộc độ dài chuỗi mà không tính lại:** nếu `L` thay đổi theo `m`, hạng bổ sung có thể không còn là hằng số.
- **Nhầm cận dưới với cận trên:** để chặn `-Φ(Dₘ)`, ta cần cận dưới của `Φ(Dₘ)`.
- **Cho rằng chi phí khấu hao âm là sai:** chi phí khấu hao âm có thể biểu diễn việc giải phóng tín dụng.
- **Cho rằng tổng triệt tiêu thành 0:** chỉ các hạng thế năng trung gian triệt tiêu; hai hạng đầu và cuối vẫn còn.
- **Bỏ qua trạng thái ban đầu khi phân tích chuỗi con:** chứng minh từ trạng thái rỗng không tự động áp dụng cho cấu trúc đã được sử dụng trước đó.
- **Dùng hàm thế năng giảm không giới hạn:** khi không có cận dưới, tổng chi phí khấu hao nhỏ không đủ để chặn tổng chi phí thực tế.
- **Dịch hàm thế năng nhưng quên dịch giá trị ban đầu:** dịch một hằng số không đổi hiệu thế năng, nhưng thế năng ban đầu mới là `Φ(D₀)-L`.

## 17. Danh sách kiểm tra

Trước khi kết luận từ phương pháp thế năng, hãy tự hỏi:

- Trạng thái `D₀` được xác định chính xác chưa?
- Hàm `Φ(D)` được định nghĩa trên toàn bộ miền trạng thái liên quan chưa?
- Đã tính `Φ(D₀)` thay vì tự giả sử bằng `0` chưa?
- Có một cận dưới `L` đúng với mọi trạng thái đạt tới không?
- Tổng hiệu `Φ(Dᵢ)-Φ(Dᵢ₋₁)` đã được viết ra và triệt tiêu đúng chưa?
- Công thức cuối có giữ lại cả `Φ(D₀)` và `L` không?
- Ngân sách ban đầu `Φ(D₀)-L` có phụ thuộc kích thước đầu vào không?
- Chi phí khấu hao mỗi thao tác có cận trên phù hợp không?
- Có thao tác nào có chi phí khấu hao âm và đã giải thích đúng ý nghĩa chưa?
- Kết luận là `O(m)`, `O(m+n₀)` hay một cận khác theo trạng thái ban đầu?

Phương pháp thế năng không đòi hỏi trạng thái ban đầu phải có thế năng bằng `0`, cũng không đòi hỏi hàm thế năng phải không âm theo cách viết ban đầu. Điều cần thiết là thế năng có một cận dưới trên miền trạng thái đang xét. Khi cộng chi phí khấu hao, mọi hiệu thế năng trung gian triệt tiêu và chỉ còn chênh lệch giữa trạng thái cuối với trạng thái đầu. Cận dưới biến chênh lệch đó thành một khoản ngân sách hữu hạn; nếu ngân sách ban đầu được kiểm soát và tổng chi phí khấu hao là tuyến tính theo số thao tác, ta thu được bảo đảm khấu hao tương ứng.
