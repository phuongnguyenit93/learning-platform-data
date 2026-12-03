# Tính đúng bộ phận và tính đúng toàn phần

Một thuật toán có thể luôn trả về kết quả đúng mỗi khi nó kết thúc, nhưng vẫn có thể chạy mãi với một số đầu vào. Vì vậy, khi chứng minh một chương trình đúng, ta cần phân biệt hai yêu cầu: kết quả cuối cùng có thỏa mãn đặc tả hay không, và chương trình có chắc chắn đi đến kết quả đó hay không.

**Tính đúng bộ phận** (partial correctness) nói về mối quan hệ giữa đầu vào hợp lệ và kết quả của mọi lần chạy kết thúc. **Tính đúng toàn phần** (total correctness) bao gồm cả tính đúng bộ phận lẫn bảo đảm chương trình kết thúc. Hai khái niệm này giúp phân tích riêng tính chính xác của kết quả và tính dừng của thuật toán, trước khi đánh giá thời gian hay bộ nhớ mà thuật toán sử dụng.

Trong học phần phân tích thuật toán, ta nghiên cứu tính đúng đắn cùng với thời gian, bộ nhớ, ký pháp tiệm cận, hệ thức truy hồi và các mô hình chi phí. Một cận thời gian hữu hạn chỉ có ý nghĩa trên miền đầu vào mà thuật toán thực sự kết thúc; do đó, hiểu rõ hai mức đúng là nền tảng để phân tích hiệu năng đáng tin cậy.

## 1. Đặc tả bằng tiền điều kiện và hậu điều kiện

Để phát biểu một chương trình phải làm gì, ta mô tả:

- **Tiền điều kiện** `P`: điều kiện phải đúng trước khi chương trình bắt đầu. Nó xác định miền đầu vào được bảo đảm hỗ trợ.
- **Chương trình** `C`: đoạn lệnh hoặc thuật toán cần chứng minh.
- **Hậu điều kiện** `Q`: điều kiện phải đúng trên trạng thái kết quả khi chương trình kết thúc bình thường.

Bộ ba Hoare được viết:

\[
\{P\}\ C\ \{Q\}
\]

Cách đọc: nếu `P` đúng trước khi chạy `C`, thì khi `C` kết thúc bình thường, `Q` phải đúng. Bộ ba này là công cụ để diễn đạt tính đúng bộ phận. Muốn khẳng định tính đúng toàn phần, ta còn phải chứng minh rằng `C` luôn kết thúc với mọi trạng thái đầu vào thỏa `P`.

Ví dụ, với phép chia nguyên không âm, ta có thể đặc tả một chương trình tính thương `q` và số dư `r` của `n` khi chia cho `d` như sau:

- Tiền điều kiện: `n` và `d` là số nguyên, `n ≥ 0`, `d > 0`.
- Hậu điều kiện: `n = q × d + r` và `0 ≤ r < d`.

Tiền điều kiện rất quan trọng. Nếu `d = 0`, phép chia không được xác định; nếu cho phép `n` âm, đặc tả số dư và quy ước chia cần được nêu rõ. Một chứng minh chỉ có giá trị trên miền đầu vào mà tiền điều kiện mô tả.

## 2. Tính đúng bộ phận

Chương trình `C` có tính đúng bộ phận đối với `P` và `Q` nếu thỏa mãn mệnh đề:

> Với mọi trạng thái bắt đầu thỏa `P`, nếu một lần chạy của `C` kết thúc bình thường thì trạng thái cuối cùng thỏa `Q`.

Điểm cốt lõi là cụm từ **nếu kết thúc**. Tính đúng bộ phận không hứa rằng chương trình sẽ kết thúc. Nó chỉ bảo đảm rằng chương trình không tạo ra kết quả sai trong những lần chạy có kết thúc.

Xét đoạn mã giả sau, trong mô hình số nguyên không giới hạn:

```text
x = 1
while x > 0:
    x = x + 1
```

Giả sử đặc tả là:

```text
P: x ban đầu = 1
Q: x cuối cùng > 0
```

Trong mô hình đã nêu, vòng lặp không kết thúc: `x` bắt đầu dương và mỗi lần lặp lại tăng thêm một. Không có trạng thái kết thúc để vi phạm `Q`, nên bộ ba trên thỏa tính đúng bộ phận theo nghĩa logic. Tuy nhiên, đây không phải một chương trình hữu ích để giải bài toán yêu cầu trả về kết quả, vì người gọi sẽ không nhận được kết quả.

Ví dụ này cho thấy tính đúng bộ phận không thể thay thế yêu cầu kết thúc. Trong thực tế, ta thường cần chứng minh cả hai phần để biết rằng lời gọi vừa trả kết quả hợp lệ vừa trả kết quả sau hữu hạn bước.

## 3. Tính đúng toàn phần

Chương trình `C` có tính đúng toàn phần đối với `P` và `Q` khi đồng thời thỏa mãn hai điều kiện:

1. **Đúng bộ phận:** mọi lần chạy kết thúc bình thường từ đầu vào thỏa `P` đều tạo ra trạng thái cuối thỏa `Q`.
2. **Kết thúc:** với mọi đầu vào thỏa `P`, chương trình chắc chắn kết thúc bình thường sau hữu hạn bước.

Có thể diễn đạt ngắn gọn:

\[
\text{Đúng toàn phần} = \text{Đúng bộ phận} + \text{Tính dừng}
\]

Do đó, tính đúng toàn phần kéo theo tính đúng bộ phận. Chiều ngược lại không đúng: chương trình có thể bảo đảm kết quả chính xác nếu nó dừng, nhưng không bảo đảm nó sẽ dừng.

Khi chương trình có nhiều nhánh hoặc nhiều đường thực thi, yêu cầu kết thúc áp dụng cho mọi đường thực thi được phép bởi mô hình và tiền điều kiện. Nếu một đường có thể chạy vô hạn thì chưa thể kết luận chương trình đúng toàn phần.

## 4. Chứng minh tính đúng bộ phận bằng bất biến vòng lặp

Với vòng lặp, một công cụ quan trọng là **bất biến vòng lặp**: mệnh đề `I` đúng trước khi kiểm tra điều kiện lặp ở mỗi lượt. Để chứng minh tính đúng bộ phận của vòng lặp `while B do C`, ta thường chứng minh ba nghĩa vụ:

1. **Khởi tạo:** tiền điều kiện `P` bảo đảm bất biến đúng trước lượt lặp đầu tiên (`P ⇒ I`).
2. **Duy trì:** nếu bất biến đúng và điều kiện lặp `B` đúng, chạy thân vòng lặp `C` sẽ giữ bất biến đúng (`{I ∧ B} C {I}`).
3. **Khi thoát:** nếu bất biến đúng và điều kiện lặp sai, hậu điều kiện được suy ra (`I ∧ ¬B ⇒ Q`).

Ba bước này cho thấy rằng nếu vòng lặp kết thúc, trạng thái cuối sẽ thỏa hậu điều kiện. Chúng chưa chứng minh vòng lặp kết thúc; đó là nghĩa vụ riêng của tính đúng toàn phần.

### Ví dụ: tính thương và số dư bằng phép trừ

Ta có thể tính thương và số dư bằng cách liên tục trừ `d` khỏi phần còn lại `r`:

```text
divideBySubtraction(n, d):
    q = 0
    r = n
    while r >= d:
        r = r - d
        q = q + 1
    return (q, r)
```

Giả sử `n`, `d` là số nguyên và tiền điều kiện là `n ≥ 0`, `d > 0`. Ta cần chứng minh kết quả trả về thỏa:

\[
n = qd + r \quad\text{và}\quad 0 \le r < d.
\]

Chọn bất biến:

\[
I: n = qd + r \quad\text{và}\quad r \ge 0.
\]

**Khởi tạo.** Ban đầu `q = 0` và `r = n`. Vì `n ≥ 0`, ta có `n = 0 × d + n` và `r ≥ 0`. Bất biến đúng.

**Duy trì.** Giả sử bất biến đúng và điều kiện vòng lặp `r ≥ d` đúng. Sau một lượt, chương trình đặt `q' = q + 1` và `r' = r - d`. Khi đó:

\[
q'd + r' = (q+1)d + (r-d) = qd+r=n.
\]

Vì `r ≥ d`, ta cũng có `r' = r-d ≥ 0`. Bất biến tiếp tục đúng.

**Khi thoát.** Vòng lặp chỉ thoát khi `r ≥ d` sai, tức là `r < d`. Kết hợp với bất biến `r ≥ 0` và `n = qd+r`, ta thu được đúng hậu điều kiện.

Như vậy, ta đã chứng minh tính đúng bộ phận: nếu vòng lặp kết thúc, cặp `(q, r)` trả về là thương và số dư hợp lệ.

## 5. Chứng minh tính dừng bằng hàm biến thiên

Để chứng minh vòng lặp kết thúc, ta thường tìm một **hàm biến thiên** (variant hoặc ranking function). Hàm này gán cho mỗi trạng thái đang lặp một giá trị trong một tập có thứ tự tốt, và giá trị phải giảm nghiêm ngặt sau mỗi lượt.

Với vòng lặp hữu hạn trên số nguyên, cách phổ biến là tìm một số nguyên không âm `V` sao cho:

- `V ≥ 0` ở đầu mỗi lượt lặp.
- Nếu điều kiện lặp đúng và thân vòng lặp thực hiện, giá trị mới `V'` nhỏ hơn giá trị cũ `V`.
- Mỗi lượt thực hiện thân vòng lặp đều kết thúc.

Không thể giảm nghiêm ngặt vô hạn lần trong tập số nguyên không âm. Vì vậy, vòng lặp phải dừng sau hữu hạn lượt. Điều kiện thứ ba bảo đảm mỗi lượt không tự mắc kẹt trong thân vòng lặp.

### Tiếp tục ví dụ phép trừ

Trong thuật toán `divideBySubtraction`, chọn hàm biến thiên:

\[
V = r.
\]

Ở đầu mỗi lượt, bất biến cho biết `r ≥ 0`. Khi vòng lặp chạy, điều kiện `r ≥ d` đúng và `d > 0`, nên:

\[
V' = r-d < r=V.
\]

Giá trị `V` luôn là số nguyên không âm và giảm ít nhất một đơn vị mỗi lượt. Thân vòng lặp chỉ gồm hai phép gán nên mỗi lượt kết thúc. Vì vậy, vòng lặp phải kết thúc sau hữu hạn lượt.

Ta đã có cả chứng minh tính đúng bộ phận và chứng minh tính dừng, do đó thuật toán đúng toàn phần với tiền điều kiện `n ≥ 0`, `d > 0`.

Số lượt lặp chính là `⌊n/d⌋`. Trong mô hình phép toán số nguyên có chi phí hằng số, thời gian là `Θ(⌊n/d⌋ + 1)` và bộ nhớ phụ là `Θ(1)`. Phân tích chi phí này dựa trên miền đầu vào đã nêu và mô hình tính toán đã chọn.

## 6. Áp dụng cho thuật toán đệ quy

Với thuật toán đệ quy, hai phần chứng minh cũng cần được tách rõ.

Để chứng minh tính đúng bộ phận, ta thường dùng quy nạp theo kích thước bài toán: chứng minh trường hợp cơ sở trả lời đúng, rồi giả sử các lời gọi trên bài toán nhỏ hơn trả lời đúng và chứng minh lời gọi hiện tại kết hợp các kết quả đó thành lời giải đúng.

Để chứng minh tính dừng, cần bảo đảm mỗi nhánh đệ quy tiến gần đến trường hợp cơ sở. Một cách phổ biến là tìm số đo nguyên không âm `V(n)` của bài toán sao cho mỗi lời gọi đệ quy có số đo nhỏ hơn nghiêm ngặt. Cũng cần chứng minh rằng mỗi lời gọi không đệ quy và phần kết hợp kết quả đều kết thúc.

Ví dụ, thuật toán tính giai thừa đệ quy có thể được mô tả:

```text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
```

Với tiền điều kiện `n` là số nguyên không âm và hậu điều kiện `result = n!`, tính đúng bộ phận được chứng minh bằng quy nạp theo `n`. Tính dừng được chứng minh bằng số đo `V(n) = n`: mỗi lời gọi khi `n > 0` gọi tiếp với `n-1`, là số nguyên không âm nhỏ hơn, cho đến trường hợp cơ sở `n = 0`.

Nếu một lời gọi đệ quy không làm giảm kích thước, hoặc có thể tạo chu trình gọi lại cùng trạng thái, chứng minh tính đúng bộ phận vẫn chưa đủ để kết luận thuật toán đúng toàn phần.

## 7. Phân biệt hai nghĩa vụ trong thực hành

| Nội dung | Tính đúng bộ phận | Tính đúng toàn phần |
| --- | --- | --- |
| Kết quả khi chương trình kết thúc | Phải thỏa hậu điều kiện | Phải thỏa hậu điều kiện |
| Bảo đảm kết thúc | Không yêu cầu | Bắt buộc với mọi đầu vào thỏa tiền điều kiện |
| Công cụ chứng minh thường dùng | Bộ ba Hoare, bất biến vòng lặp, quy nạp | Các công cụ đó và thêm hàm biến thiên hoặc số đo đệ quy |
| Câu hỏi chính | “Nếu kết thúc, kết quả có đúng không?” | “Chương trình có kết thúc và kết quả có đúng không?” |

Một trình tự chứng minh thực tế thường là:

```mermaid
flowchart TD
    A[Viết tiền điều kiện P và hậu điều kiện Q] --> B[Chọn bất biến hoặc lập luận quy nạp]
    B --> C[Chứng minh kết quả đúng nếu chương trình kết thúc]
    C --> D[Tìm hàm biến thiên hoặc số đo giảm]
    D --> E[Chứng minh mọi lần chạy đều kết thúc]
    E --> F[Kết luận tính đúng toàn phần]
```

Khi chứng minh không thành công, cần xác định nghĩa vụ nào còn thiếu. Có thể thuật toán trả kết quả sai, bất biến chưa đủ mạnh, điều kiện tiền đề chưa đúng với dữ liệu thực tế, hoặc chưa tìm được lập luận bảo đảm kết thúc.

## 8. Những lỗi lập luận thường gặp

- **Chỉ kiểm tra một vài ví dụ rồi kết luận đúng.** Kiểm thử hữu ích để tìm lỗi, nhưng không chứng minh tính đúng với mọi đầu vào hợp lệ.
- **Dùng tính đúng bộ phận để kết luận tính đúng toàn phần.** Cần thêm chứng minh kết thúc.
- **Chọn bất biến chỉ đúng sau một số lượt.** Bất biến phải đúng ngay trước lượt đầu tiên, được duy trì qua mỗi lượt và đủ mạnh để suy ra hậu điều kiện khi thoát.
- **Chỉ ra hàm biến thiên giảm nhưng quên cận dưới.** Một đại lượng giảm trong tập số nguyên không giới hạn dưới vẫn có thể giảm mãi; cần miền có thứ tự tốt, chẳng hạn các số nguyên không âm.
- **Giả định thân vòng lặp luôn kết thúc.** Nếu thân vòng lặp có lời gọi có thể chạy vô hạn, việc giảm hàm biến thiên bên ngoài chưa đủ để chứng minh toàn bộ vòng lặp kết thúc.
- **Bỏ qua tiền điều kiện.** Một chứng minh với `d > 0` không áp dụng cho `d = 0`; điều kiện đầu vào phải được kiểm tra ở nơi gọi hoặc bảo đảm bởi hợp đồng của hàm.
- **Không nêu mô hình số học.** Tràn số, phép chia, phép so sánh hoặc thao tác có thể có ngữ nghĩa khác nhau giữa số nguyên toán học và số nguyên hữu hạn trên máy.

## 9. Liên hệ với phân tích độ phức tạp

Tính đúng đắn trả lời thuật toán có thực hiện đúng đặc tả hay không. Phân tích độ phức tạp trả lời thuật toán cần bao nhiêu tài nguyên khi thực hiện. Hai việc liên quan chặt chẽ nhưng có mục tiêu khác nhau.

Trước khi khẳng định một thuật toán có thời gian chạy `O(f(n))`, ta cần hiểu thuật toán có kết thúc trên miền đầu vào được xét và số thao tác được đếm theo mô hình nào. Nếu một đầu vào làm chương trình chạy vô hạn, không thể gán cho lần chạy đó một cận thời gian hữu hạn thông thường. Nếu thuật toán chỉ kết thúc khi có thêm điều kiện, cận độ phức tạp chỉ có ý nghĩa trên miền thỏa điều kiện đó.

Trong ví dụ phép trừ, hàm biến thiên `r` vừa chứng minh kết thúc vừa cho thấy số lượt lặp không vượt quá `n` khi `d ≥ 1`. Phân tích chặt hơn cho biết số lượt chính xác là `⌊n/d⌋`. Như vậy, một lập luận về tính dừng có thể cung cấp thông tin hữu ích cho việc phân tích thời gian.

Trong hệ thống thực tế, cần xét thêm các nguyên nhân khiến chương trình không hoàn thành như chờ tài nguyên vô hạn, deadlock, vòng lặp sự kiện không có điều kiện thoát hoặc lỗi môi trường. Chứng minh thuật toán ở mức trừu tượng thường giả định các phép toán cơ bản kết thúc; khi triển khai, các giả định đó cần phù hợp với hệ thống đang chạy.

## 10. Danh sách kiểm tra khi chứng minh

Trước khi kết luận một thuật toán đúng toàn phần, hãy kiểm tra:

- Tiền điều kiện có mô tả chính xác miền đầu vào hợp lệ không?
- Hậu điều kiện có mô tả đầy đủ kết quả cần trả về không?
- Bất biến hoặc giả thuyết quy nạp có đúng từ trạng thái ban đầu không?
- Bất biến có được duy trì sau mọi bước lặp hoặc lời gọi đệ quy không?
- Khi vòng lặp thoát hoặc đệ quy chạm trường hợp cơ sở, có suy ra được hậu điều kiện không?
- Có hàm biến thiên hoặc số đo trong một tập có thứ tự tốt không?
- Đại lượng đó có giảm nghiêm ngặt ở mọi bước tiếp tục không?
- Thân vòng lặp, các nhánh và các lời gọi con có tự kết thúc không?
- Mô hình số học và các giả định về môi trường đã được nêu rõ chưa?

Khi các nghĩa vụ về kết quả và kết thúc đều được chứng minh, ta có cơ sở kết luận thuật toán đúng toàn phần trên miền đầu vào đã đặc tả. Từ đó, việc phân tích thời gian, bộ nhớ và khả năng mở rộng mới dựa trên một thuật toán có hành vi được xác định rõ.
