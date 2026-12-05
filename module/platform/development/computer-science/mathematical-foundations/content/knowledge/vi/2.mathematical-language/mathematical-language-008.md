# Điều kiện cần, điều kiện đủ và điều kiện cần–đủ

Trong module **Computer Science Mathematical Foundations**, logic và cách chứng minh giúp ta mô tả chính xác khi nào một kết luận được bảo đảm từ các giả thiết. Điều kiện cần, điều kiện đủ và điều kiện cần–đủ là cách diễn đạt mối quan hệ đó. Chúng xuất hiện trong định lý toán học, đặc tả chương trình, kiểm tra dữ liệu đầu vào và chứng minh tính đúng đắn của thuật toán.

## 1. Mệnh đề và phép kéo theo

Giả sử `P` và `Q` là hai mệnh đề được xét trên cùng một miền đối tượng và cùng các giả thiết nền. Mỗi mệnh đề có một trong hai giá trị chân lý: đúng hoặc sai. Ký hiệu:

```text
P ⇒ Q
```

đọc là “nếu P thì Q” hoặc “P kéo theo Q”. Mệnh đề này khẳng định rằng mỗi khi `P` đúng thì `Q` cũng đúng. Nó chỉ sai trong trường hợp `P` đúng nhưng `Q` sai.

| `P` | `Q` | `P ⇒ Q` |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Khi `P` sai, phép kéo theo vẫn được xem là đúng vì không có trường hợp nào `P` đúng mà `Q` sai. Đây là quy ước logic chuẩn, giúp các quy tắc suy luận nhất quán.

Ví dụ, xét các số nguyên `n` và hai mệnh đề:

- `P`: `n` chia hết cho `4`.
- `Q`: `n` là số chẵn.

Ta có `P ⇒ Q`, vì mọi số nguyên chia hết cho `4` đều chia hết cho `2`. Tuy nhiên, `Q ⇒ P` không đúng: `n = 6` là số chẵn nhưng không chia hết cho `4`.

## 2. Điều kiện đủ

`P` là **điều kiện đủ** để `Q` đúng khi:

```text
P ⇒ Q
```

Nói cách khác, chỉ cần `P` đúng thì ta có thể kết luận `Q` đúng. `P` bảo đảm cho `Q`, nhưng `Q` có thể đúng vì những lý do khác ngay cả khi `P` sai.

Trong ví dụ trên, “`n` chia hết cho `4`” là điều kiện đủ để “`n` là số chẵn”. Nếu biết `n` chia hết cho `4`, ta không cần thêm giả thiết nào để suy ra `n` chẵn.

Điều kiện đủ không nhất thiết là điều kiện duy nhất. Chẳng hạn, với số nguyên `n`, mỗi điều kiện sau đều đủ để kết luận `n` chẵn:

- `n` chia hết cho `4`.
- `n` chia hết cho `6`.
- `n = 2k` với một số nguyên `k`.

Ba điều kiện trên đều dẫn đến cùng kết luận, nhưng chúng không phải cùng một mệnh đề.

## 3. Điều kiện cần

`P` là **điều kiện cần** để `Q` đúng khi:

```text
Q ⇒ P
```

Điều này có nghĩa: nếu `Q` đúng thì bắt buộc `P` phải đúng. `Q` không thể xảy ra khi `P` sai. Tuy nhiên, chỉ biết `P` đúng chưa đủ để kết luận `Q` đúng.

Với hai mệnh đề về tính chia hết ở trên, “`n` là số chẵn” là điều kiện cần để “`n` chia hết cho `4`”. Mọi số chia hết cho `4` đều chẵn. Nhưng `n` chẵn chưa đủ để kết luận `n` chia hết cho `4`, vì `n = 6` là phản ví dụ.

Một điều kiện có thể cần mà không đủ. Ví dụ, để một số nguyên chia hết cho `6`, số đó phải chia hết cho `3`; nhưng chia hết cho `3` chưa đủ để chia hết cho `6` (xét `n = 9`).

## 4. Điều kiện cần và đủ

`P` là **điều kiện cần và đủ** để `Q` đúng khi cả hai chiều kéo theo đều đúng:

```text
P ⇔ Q

P ⇔ Q  nghĩa là  (P ⇒ Q) và (Q ⇒ P)
```

Ký hiệu `⇔` đọc là “khi và chỉ khi”. Khi đó:

- `P` là điều kiện đủ để `Q`.
- `P` cũng là điều kiện cần để `Q`.
- `Q` cũng là điều kiện cần và đủ để `P`.

Ví dụ, với mọi số nguyên `n`, ta có:

```text
n là số chẵn  ⇔  tồn tại k ∈ ℤ sao cho n = 2k
```

Chiều từ trái sang phải: nếu `n` chẵn thì theo định nghĩa, có một số nguyên `k` sao cho `n = 2k`. Chiều từ phải sang trái: nếu `n = 2k` với `k` nguyên thì `n` chia hết cho `2`, nên `n` chẵn. Cả hai chiều đều đúng, do đó đây là điều kiện cần và đủ.

Một ví dụ khác: với số nguyên `n`, `n` chia hết cho `6` khi và chỉ khi `n` chia hết cho `2` và đồng thời chia hết cho `3`. Hai yêu cầu cùng nhau vừa cần, vừa đủ để xác định tính chia hết cho `6`.

## 5. Đọc đúng cách diễn đạt bằng lời

Ngôn ngữ tự nhiên có thể khiến ta đảo chiều kéo theo. Hãy quy đổi câu chữ thành ký hiệu trước khi lập luận:

| Cách diễn đạt | Ký hiệu | Ý nghĩa |
|---|---|---|
| Nếu `P` thì `Q` | `P ⇒ Q` | `P` đủ cho `Q`; `Q` cần cho `P` |
| `Q` nếu `P` | `P ⇒ Q` | `P` là điều kiện đủ để có `Q` |
| `Q` chỉ khi `P` | `Q ⇒ P` | `P` là điều kiện cần để có `Q` |
| `P` là điều kiện cần để `Q` | `Q ⇒ P` | Có `Q` thì phải có `P` |
| `P` là điều kiện đủ để `Q` | `P ⇒ Q` | Có `P` thì bảo đảm có `Q` |
| `P` khi và chỉ khi `Q` | `P ⇔ Q` | Cả hai chiều kéo theo đều đúng |

Ví dụ với số nguyên `n`:

- “Nếu `n` chia hết cho `4` thì `n` chẵn” nghĩa là `4 | n ⇒ 2 | n`.
- “`n` chẵn chỉ khi `n` chia hết cho `2`” nghĩa là `n` chẵn `⇒ 2 | n`.
- “`n` chia hết cho `4` khi và chỉ khi `n = 4k` với một số nguyên `k`” diễn đạt hai điều kiện tương đương theo định nghĩa chia hết.

Đặc biệt, cụm “`Q` chỉ khi `P`” phải được hiểu là `Q ⇒ P`. `P` là điều kiện bắt buộc cho `Q`, chứ bản thân `P` chưa đủ để kết luận `Q`.

## 6. Mệnh đề đảo, mệnh đề nghịch và phản đảo

Với mệnh đề kéo theo `P ⇒ Q`, có ba dạng liên quan cần phân biệt:

| Dạng | Biểu thức | Quan hệ với `P ⇒ Q` |
|---|---|---|
| Mệnh đề ban đầu | `P ⇒ Q` | Mệnh đề đang xét |
| Mệnh đề đảo | `Q ⇒ P` | Không nhất thiết tương đương với mệnh đề ban đầu |
| Mệnh đề nghịch | `¬P ⇒ ¬Q` | Không nhất thiết tương đương với mệnh đề ban đầu |
| Mệnh đề phản đảo | `¬Q ⇒ ¬P` | Luôn tương đương với mệnh đề ban đầu |

`¬P` đọc là “không P”. Một mệnh đề và phản đảo của nó luôn có cùng giá trị chân lý:

```text
P ⇒ Q  ⇔  ¬Q ⇒ ¬P
```

Ngược lại, không thể tự động suy ra mệnh đề đảo hoặc mệnh đề nghịch từ mệnh đề ban đầu. Chẳng hạn:

- Ban đầu: nếu `n` chia hết cho `4` thì `n` chẵn.
- Mệnh đề đảo: nếu `n` chẵn thì `n` chia hết cho `4` — sai với `n = 6`.
- Mệnh đề nghịch: nếu `n` không chia hết cho `4` thì `n` không chẵn — cũng sai với `n = 6`.
- Mệnh đề phản đảo: nếu `n` không chẵn thì `n` không chia hết cho `4` — đúng.

Phản đảo thường là cách chứng minh thuận tiện. Muốn chứng minh `P ⇒ Q`, ta có thể chứng minh rằng `¬Q ⇒ ¬P`. Ví dụ, để chứng minh “nếu bình phương của số nguyên `n` là số lẻ thì `n` lẻ”, có thể chứng minh phản đảo: nếu `n` chẵn, viết `n = 2k`, thì `n² = 4k² = 2(2k²)` là số chẵn.

## 7. Cách chứng minh và bác bỏ

Để chứng minh **điều kiện đủ** (`P ⇒ Q`), giả sử `P` đúng rồi suy luận để thu được `Q`. Không được giả sử sẵn điều cần chứng minh.

Để chứng minh **điều kiện cần** (`Q ⇒ P`), bắt đầu từ giả thiết `Q` và chứng minh `P`. Có thể dùng phản đảo `¬P ⇒ ¬Q` nếu cách đó ngắn gọn hơn.

Để chứng minh **điều kiện cần và đủ** (`P ⇔ Q`), phải chứng minh cả hai chiều:

1. `P ⇒ Q`: chứng minh `P` đủ để có `Q`.
2. `Q ⇒ P`: chứng minh `P` cần để có `Q`.

Chỉ chứng minh một chiều thì chưa thể kết luận tương đương. Nếu thiếu chiều thứ hai, kết luận mạnh nhất có thể rút ra chỉ là một quan hệ kéo theo.

Để bác bỏ `P ⇒ Q`, chỉ cần đưa ra **một phản ví dụ** làm `P` đúng và `Q` sai. Để bác bỏ `P ⇔ Q`, chỉ cần chỉ ra ít nhất một trong hai chiều không đúng. Khi tìm phản ví dụ, cần bảo đảm đối tượng nằm trong miền đã nêu và thỏa các giả thiết nền.

### Ví dụ chứng minh hai chiều

Xét số nguyên `n`. Ta chứng minh `n` chẵn khi và chỉ khi `n²` chẵn.

**Chiều 1 — Nếu `n` chẵn thì `n²` chẵn.** Vì `n` chẵn, tồn tại `k ∈ ℤ` sao cho `n = 2k`. Khi đó `n² = 4k² = 2(2k²)`, nên `n²` chẵn.

**Chiều 2 — Nếu `n²` chẵn thì `n` chẵn.** Chứng minh phản đảo: giả sử `n` lẻ. Khi đó tồn tại `k ∈ ℤ` sao cho `n = 2k + 1`. Ta có `n² = 4k² + 4k + 1 = 2(2k² + 2k) + 1`, nên `n²` lẻ. Vì vậy nếu `n²` chẵn thì `n` không thể lẻ; do `n` là số nguyên, `n` phải chẵn.

Vì hai chiều đều đúng, ta kết luận `n` chẵn `⇔` `n²` chẵn.

## 8. Ứng dụng trong khoa học máy tính

**Đặc tả miền chỉ số.** Giả sử mảng có độ dài `n` và `i` là số nguyên. Chỉ số `i` hợp lệ khi và chỉ khi:

```text
0 ≤ i < n
```

Điều kiện `i ≥ 0` là cần nhưng chưa đủ: với `n = 5`, chỉ số `i = 7` không âm nhưng vẫn nằm ngoài mảng. Điều kiện `i < n` cũng cần nhưng chưa đủ: `i = -1` nhỏ hơn `n` nhưng không hợp lệ. Kết hợp hai điều kiện tạo thành điều kiện cần và đủ cho chỉ số hợp lệ (với `n ≥ 0`).

```java
boolean isValidIndex(int i, int length) {
    return i >= 0 && i < length;
}
```

**Tiền điều kiện và hậu điều kiện.** Khi mô tả một hàm hoặc thuật toán, tiền điều kiện `P` nêu những gì phải đúng trước khi chạy; hậu điều kiện `Q` nêu kết quả cần được bảo đảm sau khi chạy. Với một chương trình đã được chứng minh đúng và thỏa giả thiết về việc kết thúc, `P` đủ để bảo đảm `Q`. Nếu tiền điều kiện quá yếu, có thể tồn tại đầu vào làm hậu điều kiện không đạt được.

Ví dụ, hàm tính căn bậc hai thực trên miền số thực cần điều kiện đầu vào `x ≥ 0`. Điều kiện này cho phép hàm trả về một giá trị thực `r` thỏa `r² = x` và `r ≥ 0`. Nếu muốn mô tả đầy đủ kết quả, ta có thể viết hậu điều kiện bằng cả hai mệnh đề `r² = x` và `r ≥ 0`.

**Kiểm tra và phân loại dữ liệu.** Một điều kiện cần có thể loại bỏ dữ liệu chắc chắn không hợp lệ, nhưng không đủ để xác nhận dữ liệu hợp lệ. Ví dụ, độ dài chuỗi không âm là điều kiện cần cho một chuỗi được lưu trong bộ nhớ theo mô hình thông thường, nhưng không đủ để bảo đảm chuỗi thỏa định dạng email. Bộ kiểm tra cần thêm các điều kiện khác hoặc một đặc tả tương đương chính xác với khái niệm hợp lệ.

**Định nghĩa bằng hai chiều.** Nhiều đặc tả thuật toán có dạng “kết quả đúng khi và chỉ khi ...”. Chẳng hạn, phần tử `x` thuộc giao hai tập `A` và `B` khi và chỉ khi nó thuộc cả hai tập:

```text
x ∈ A ∩ B  ⇔  (x ∈ A và x ∈ B)
```

Chiều thuận cho biết phần tử của giao phải thuộc từng tập; chiều ngược cho biết phần tử thuộc cả hai tập chắc chắn thuộc giao. Hai chiều giúp định nghĩa được đầy đủ và hỗ trợ chứng minh các phép biến đổi tập hợp.

## 9. Những nhầm lẫn thường gặp

1. **Đảo điều kiện cần và đủ:** từ `P ⇒ Q` kết luận `Q ⇒ P`. Đây là lỗi phổ biến; phải chứng minh riêng chiều đảo.
2. **Nhầm “nếu” và “chỉ khi”:** “`Q` nếu `P`” là `P ⇒ Q`, còn “`Q` chỉ khi `P`” là `Q ⇒ P`.
3. **Coi điều kiện cần là đủ:** `n` chẵn là điều kiện cần để `n` chia hết cho `4`, nhưng `n = 6` cho thấy điều kiện đó chưa đủ.
4. **Chứng minh tương đương bằng một chiều:** `P ⇒ Q` chưa đủ để kết luận `P ⇔ Q`.
5. **Bỏ qua miền xét:** một mệnh đề có thể đúng trên số nguyên nhưng sai trên số thực, hoặc ngược lại. Luôn nêu miền và giả thiết trước khi kết luận.
6. **Dùng ví dụ thay cho chứng minh:** nhiều trường hợp đúng không chứng minh mệnh đề đúng với mọi đối tượng. Một phản ví dụ đủ bác bỏ mệnh đề phổ quát, nhưng muốn chứng minh phải có lập luận tổng quát.

## 10. Tự kiểm tra

1. Với số nguyên `n`, “chia hết cho `8`” là điều kiện gì để “chia hết cho `4`”? Đây là điều kiện đủ vì `8 | n ⇒ 4 | n`.
2. Với số nguyên `n`, “chia hết cho `3`” là điều kiện gì để “chia hết cho `6`”? Đây là điều kiện cần, vì `6 | n ⇒ 3 | n`, nhưng chưa đủ (xét `n = 9`).
3. Nếu `P ⇒ Q`, mệnh đề nào luôn tương đương với nó: `Q ⇒ P`, `¬P ⇒ ¬Q` hay `¬Q ⇒ ¬P`? Đáp án là phản đảo `¬Q ⇒ ¬P`.
4. Muốn chứng minh `P ⇔ Q`, cần thực hiện bao nhiêu chiều? Cần chứng minh cả `P ⇒ Q` và `Q ⇒ P`.
5. Vì sao `i ≥ 0` chưa đủ để khẳng định chỉ số mảng hợp lệ? Vì còn cần `i < length`.

Khi đọc hoặc viết một điều kiện, hãy chuyển câu chữ thành phép kéo theo trước. Xác định rõ điều kiện nào phải đúng, điều kiện nào được bảo đảm, rồi kiểm tra từng chiều bằng chứng minh hoặc phản ví dụ. Thói quen này giúp đặc tả chương trình và lập luận toán học tránh được những kết luận vượt quá giả thiết.
