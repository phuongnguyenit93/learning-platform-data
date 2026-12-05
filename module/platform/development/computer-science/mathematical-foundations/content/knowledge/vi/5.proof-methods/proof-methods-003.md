# Chứng minh bằng phản đảo

Chứng minh bằng phản đảo là phương pháp chứng minh một mệnh đề kéo theo bằng cách chứng minh mệnh đề tương đương với nó. Thay vì bắt đầu từ giả thiết `P` và cố gắng suy ra kết luận `Q`, ta giả sử `Q` sai rồi chứng minh `P` cũng phải sai. Trong logic mệnh đề cổ điển, hai phát biểu `P → Q` và `¬Q → ¬P` tương đương, nên chứng minh được phát biểu thứ hai cũng đủ để kết luận phát biểu ban đầu đúng.

Phương pháp này đặc biệt hữu ích khi phủ định kết luận tạo ra một điều kiện dễ xử lý hơn kết luận ban đầu. Trong toán rời rạc và khoa học máy tính, ta thường dùng phản đảo để chứng minh tính chất số nguyên, quan hệ chia hết, giới hạn của cấu trúc dữ liệu hoặc các mệnh đề về đầu vào và đầu ra của thuật toán.

## 1. Cơ sở logic của phép phản đảo

Cho hai mệnh đề `P` và `Q`. Mệnh đề kéo theo `P → Q` chỉ sai khi `P` đúng và `Q` sai. Mệnh đề phản đảo của nó là:

\[
\neg Q\rightarrow\neg P.
\]

Mệnh đề phản đảo cũng chỉ sai khi `¬Q` đúng và `¬P` sai, tức là khi `Q` sai và `P` đúng. Đây chính là trường hợp làm `P → Q` sai. Vì hai mệnh đề sai ở cùng một cách gán giá trị, chúng có cùng bảng chân trị:

| `P` | `Q` | `P → Q` | `¬Q` | `¬P` | `¬Q → ¬P` |
|---|---|---|---|---|---|
| Đúng | Đúng | Đúng | Sai | Sai | Đúng |
| Đúng | Sai | Sai | Đúng | Sai | Sai |
| Sai | Đúng | Đúng | Sai | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng | Đúng | Đúng |

Do đó, trong logic cổ điển:

\[
\boxed{P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P}
\]

Ký hiệu `≡` biểu thị tương đương logic: hai mệnh đề có cùng giá trị chân lý trong mọi cách gán cho các mệnh đề thành phần. Phản đảo không phải là một phỏng đoán hay một mẹo biến đổi; nó là hệ quả của định nghĩa phép kéo theo.

## 2. Cấu trúc của một chứng minh phản đảo

Để chứng minh `P → Q` bằng phản đảo, ta thực hiện bốn bước:

1. Xác định rõ giả thiết `P` và kết luận `Q`.
2. Viết phủ định của kết luận là `¬Q`.
3. Giả sử `¬Q` đúng và dùng định nghĩa, giả thiết về miền hoặc các định lý đã biết để suy ra `¬P`.
4. Kết luận `¬Q → ¬P` đúng; vì mệnh đề này tương đương với `P → Q`, mệnh đề cần chứng minh cũng đúng.

Có thể trình bày ngắn gọn theo mẫu:

```text
Mục tiêu: P -> Q.

Chứng minh phản đảo:
  Giả sử Q sai (¬Q).
  Từ giả sử và các định nghĩa, suy ra P sai (¬P).
  Vậy ¬Q -> ¬P đúng.

Do P -> Q tương đương với ¬Q -> ¬P,
ta có điều phải chứng minh.
```

Điểm quan trọng là phải phủ định đúng kết luận, sau đó chứng minh được phủ định của tiền đề. Nếu chỉ chứng minh một phát biểu có vẻ gần giống `¬Q → ¬P`, ta chưa hoàn thành lập luận.

## 3. Ví dụ số học: bình phương chẵn thì số ban đầu chẵn

**Mệnh đề:** Với mọi số nguyên `n`, nếu `n²` là số chẵn thì `n` là số chẵn.

Đặt:

- `P`: `n²` là số chẵn.
- `Q`: `n` là số chẵn.

Ta cần chứng minh `P → Q`. Phản đảo là: nếu `n` không chẵn thì `n²` không chẵn. Vì `n` là số nguyên, `n` không chẵn có nghĩa là `n` lẻ.

Giả sử `n` lẻ. Theo định nghĩa số lẻ, tồn tại số nguyên `k` sao cho:

\[
n=2k+1.
\]

Bình phương hai vế:

\[
\begin{aligned}
n^2&=(2k+1)^2\\
   &=4k^2+4k+1\\
   &=2(2k^2+2k)+1.
\end{aligned}
\]

Vì `2k² + 2k` là số nguyên nên `n²` có dạng `2m + 1` với `m` nguyên. Do đó `n²` lẻ, tức là không chẵn. Ta đã chứng minh `¬Q → ¬P`.

Theo tính tương đương giữa mệnh đề kéo theo và phản đảo, suy ra:

\[
\forall n\in\mathbb{Z},\quad n^2\text{ chẵn}\rightarrow n\text{ chẵn}.
\]

Trong ví dụ này, làm việc với giả thiết “`n` lẻ” giúp ta có ngay dạng `2k+1`, từ đó khai triển bình phương rất thuận tiện.

## 4. Ví dụ về chia hết: nếu tích chia hết cho số nguyên tố thì có thừa số chia hết

**Mệnh đề:** Với số nguyên tố `p` và các số nguyên `a`, `b`, nếu `p` chia hết tích `ab` thì `p` chia hết `a` hoặc `p` chia hết `b`.

Ký hiệu `p | ab` nghĩa là tồn tại số nguyên `k` sao cho `ab = pk`. Kết luận là `p | a ∨ p | b`.

Đặt:

- `P`: `p | ab`.
- `Q`: `p | a ∨ p | b`.

Phản đảo của mệnh đề là:

\[
\neg(p\mid a\lor p\mid b)\rightarrow\neg(p\mid ab).
\]

Theo quy tắc De Morgan, giả thiết phản đảo tương đương với `p ∤ a` và `p ∤ b`. Vì `p` là số nguyên tố, nếu `p` không chia hết `a` thì `a` có nghịch đảo modulo `p`; tương tự, `b` cũng có nghịch đảo modulo `p`. Tích của hai phần tử khả nghịch modulo `p` vẫn khả nghịch, nên không thể đồng dư với 0 modulo `p`. Do đó `p ∤ ab`.

Ta đã chứng minh phản đảo, nên mệnh đề ban đầu đúng. Ví dụ này cho thấy phản đảo có thể kết hợp với tính chất của một cấu trúc toán học như số học modulo.

## 5. Ví dụ trong khoa học máy tính: tổng không âm

Xét một mảng hữu hạn gồm các số thực `a[0], a[1], ..., a[n-1]`. Mệnh đề cần chứng minh là:

> Nếu mọi phần tử của mảng đều không âm thì tổng các phần tử không âm.

Viết bằng logic vị từ, với `n ≥ 0`:

\[
P:\quad\forall i\;(0\le i<n\rightarrow a_i\ge 0)
\]

\[
Q:\quad\sum_{i=0}^{n-1}a_i\ge 0.
\]

Ta cần chứng minh `P → Q`. Phản đảo là:

\[
\sum_{i=0}^{n-1}a_i<0
\quad\rightarrow\quad
\exists i\;(0\le i<n\land a_i<0).
\]

Giả sử tổng nhỏ hơn 0. Nếu tất cả phần tử đều không âm thì tổng hữu hạn của chúng phải không âm, mâu thuẫn với giả sử. Vì vậy phải có ít nhất một phần tử âm. Đây chính là `¬P`.

Lập luận này giúp giải thích một phép kiểm tra trong chương trình: nếu tính tổng của một dãy hữu hạn và nhận được kết quả âm, ta biết chắc rằng có ít nhất một phần tử đầu vào âm. Khi dùng `double`, ví dụ dưới đây giả định các phần tử đều hữu hạn và không phải `NaN`; phép cộng số thực máy có thể làm tròn hoặc tràn, nên cần nêu rõ miền dữ liệu và tính chất số học mà chương trình dựa vào.

```java
static boolean allNonNegative(double[] values) {
    for (double value : values) {
        if (!Double.isFinite(value) || value < 0) {
            return false;
        }
    }
    return true;
}

static double sum(double[] values) {
    double total = 0.0;
    for (double value : values) {
        total += value;
    }
    return total;
}
```

Mệnh đề toán học giả định phép cộng trên số thực chính xác. Trong chương trình dùng `double`, sai số dấu phẩy động có thể ảnh hưởng kết quả gần 0; với kiểu số nguyên hữu hạn, tràn số cũng có thể làm sai dấu tổng. Do đó, khi chuyển chứng minh sang mã nguồn, cần nêu giả định về miền giá trị và cách biểu diễn.

## 6. Phản đảo với mệnh đề có lượng từ

Trong nhiều bài toán, mệnh đề cần chứng minh có dạng tổng quát:

\[
\forall x\in D,\quad P(x)\rightarrow Q(x).
\]

Ta có thể chứng minh bằng phản đảo theo từng phần tử:

\[
\forall x\in D,\quad \neg Q(x)\rightarrow\neg P(x).
\]

Quy trình là lấy một `x` tùy ý trong miền `D`, giả sử `Q(x)` sai, rồi suy ra `P(x)` sai. Vì `x` được chọn tùy ý, kết quả đúng với mọi phần tử trong `D`.

Ví dụ, mệnh đề “với mọi số nguyên `n`, nếu `n` chia hết cho 6 thì `n` chia hết cho 3” có phản đảo: “với mọi số nguyên `n`, nếu `n` không chia hết cho 3 thì `n` không chia hết cho 6”. Khi chứng minh, ta lấy một `n` tùy ý và dùng định nghĩa chia hết để lập luận.

Với mệnh đề có nhiều lượng từ, cần phủ định toàn bộ kết luận một cách chính xác. Ví dụ:

\[
\neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
\]

và

\[
\neg\exists y\,Q(y)\equiv\forall y\,\neg Q(y).
\]

Không được thay `¬∀x P(x)` bằng `∀x ¬P(x)`: câu thứ nhất nói có ít nhất một phản ví dụ; câu thứ hai nói mọi phần tử đều không có tính chất đó. Hai ý nghĩa khác nhau.

## 7. Phản đảo khác gì với chứng minh phản chứng?

Hai phương pháp có liên hệ gần gũi nhưng cần phân biệt mục tiêu lập luận.

| Phương pháp | Cách bắt đầu | Điều cần đạt |
|---|---|---|
| Chứng minh trực tiếp `P → Q` | Giả sử `P` đúng | Suy ra `Q` |
| Chứng minh phản đảo | Giả sử `¬Q` đúng | Suy ra `¬P` |
| Chứng minh phản chứng cho `P → Q` | Giả sử `P` và `¬Q` cùng đúng | Suy ra mâu thuẫn |

Khi chứng minh phản đảo, mục tiêu trung gian là một mệnh đề kéo theo tương đương `¬Q → ¬P`. Khi chứng minh phản chứng cho `P → Q`, ta giả sử đồng thời tiền đề đúng và kết luận sai, rồi chứng minh tổ hợp đó không thể xảy ra.

Trong logic cổ điển, hai cách trình bày sau có thể dẫn đến cùng một chuỗi lập luận: giả sử `¬Q`; để chứng minh `¬P`, giả sử tiếp `P` và suy ra mâu thuẫn. Sau đó kết luận `¬P`, tức là hoàn thành phản đảo. Tuy vậy, việc gọi đúng tên phương pháp giúp người đọc biết rõ mục tiêu đang được chứng minh.

## 8. Khi nào nên dùng chứng minh phản đảo?

Phản đảo thường thuận tiện khi:

- Phủ định kết luận tạo ra một dạng dễ sử dụng hơn kết luận ban đầu, chẳng hạn “không chẵn” tương đương “lẻ” trên số nguyên.
- Giả sử kết luận sai giúp khai thác một định nghĩa, như không chia hết, không tồn tại hoặc không có phần tử thỏa mãn.
- Mệnh đề phủ định của tiền đề có cấu trúc dễ chứng minh hơn tiền đề ban đầu.
- Bài toán có một định lý đã biết ở dạng phản đảo hoặc có thể áp dụng trực tiếp khi biết kết luận không xảy ra.

Không nhất thiết phải dùng phản đảo cho mọi mệnh đề kéo theo. Nếu từ `P` có thể suy ra `Q` ngay bằng định nghĩa hoặc phép biến đổi đơn giản, chứng minh trực tiếp thường ngắn và dễ đọc hơn. Nên chọn cách chứng minh làm rõ nhất mối liên hệ giữa giả thiết và kết luận.

## 9. Những lỗi thường gặp

**Phủ định sai kết luận.** Nếu `Q` là “`a > 0`”, phủ định phải là `a ≤ 0`, không phải `a < 0`. Nếu `Q` là “`A` và `B`”, phủ định là “không `A` hoặc không `B`”.

**Chứng minh nhầm mệnh đề đảo.** Từ `P → Q`, phản đảo là `¬Q → ¬P`; mệnh đề đảo `Q → P` không tương đương nói chung. Đổi chỗ mà không phủ định là một lỗi logic.

**Chưa chứng minh được phủ định của tiền đề.** Giả sử `¬Q` rồi chỉ đưa ra một nhận xét liên quan đến `P` chưa đủ. Cần suy luận rõ ràng đến `¬P`.

**Không nêu miền xác định.** “Không chẵn thì lẻ” đúng với số nguyên, nhưng không phải mọi miền số đều được chia thành hai loại chẵn và lẻ. Mỗi chứng minh phải nêu đúng miền của biến.

**Dùng giả thiết ẩn.** Khi dùng định lý về số nguyên tố, tính chất thứ tự hoặc phép toán, phải bảo đảm các điều kiện của định lý được thỏa mãn.

**Bỏ qua giới hạn biểu diễn khi áp dụng vào chương trình.** Chứng minh trên số nguyên hoặc số thực toán học không tự động chứng minh phép tính trong `int` hoặc `double` có cùng kết quả. Cần xem xét tràn số, làm tròn và miền đầu vào.

## 10. Quy trình tự kiểm tra một chứng minh phản đảo

Sau khi viết xong, hãy kiểm tra:

1. Mệnh đề gốc có được viết đúng dạng `P → Q` không?
2. Phủ định `¬Q` có thực sự là phủ định đầy đủ của kết luận không?
3. Các giả thiết về miền xác định và điều kiện áp dụng đã được nêu chưa?
4. Từ `¬Q`, từng bước suy luận có dẫn đến `¬P` không?
5. Có sử dụng một kết luận tương đương với điều đang cần chứng minh theo cách vòng quanh không?
6. Kết luận đã nêu rõ vì sao `¬Q → ¬P` kéo theo `P → Q` chưa?
7. Nếu chuyển sang chương trình, kiểu dữ liệu và phép toán có bảo toàn các giả định toán học không?

Một chứng minh tốt phải cho người đọc thấy rõ giả thiết nào được sử dụng ở mỗi bước, chứ không chỉ đưa ra kết luận cuối cùng.

## 11. Tự kiểm tra

1. Viết phản đảo của mệnh đề: “Nếu `n` chia hết cho 10 thì `n` chia hết cho 5”, với `n` là số nguyên.
2. Chứng minh bằng phản đảo: nếu `n²` là số lẻ thì `n` là số lẻ.
3. Phủ định mệnh đề “Mọi phần tử trong mảng đều không âm” bằng logic vị từ.
4. Nếu tổng của một dãy hữu hạn các số thực âm, có thể kết luận điều gì về các phần tử của dãy? Hãy trình bày theo phản đảo.
5. Phân biệt mục tiêu của chứng minh phản đảo và chứng minh phản chứng cho một mệnh đề `P → Q`.
6. Vì sao cần nêu miền xác định khi chứng minh “không chẵn thì lẻ”?
7. Khi cài đặt phép cộng bằng kiểu số nguyên hữu hạn, giả thiết nào cần kiểm tra trước khi dùng chứng minh về tổng không âm?

**Gợi ý trả lời:**

1. Nếu `n` không chia hết cho 5 thì `n` không chia hết cho 10.
2. Giả sử `n` chẵn, viết `n = 2k`. Khi đó `n² = 4k² = 2(2k²)` chẵn. Đây là phản đảo của mệnh đề cần chứng minh.
3. Tồn tại ít nhất một chỉ số hợp lệ `i` sao cho `a[i] < 0`.
4. Ít nhất một phần tử phải âm; nếu mọi phần tử đều không âm thì tổng của chúng không thể âm.
5. Phản đảo giả sử `¬Q` và suy ra `¬P`; phản chứng giả sử đồng thời `P` và `¬Q`, rồi suy ra mâu thuẫn.
6. Vì tính chẵn lẻ được định nghĩa cho số nguyên; trên miền số thực, phát biểu đó không có cùng ý nghĩa.
7. Cần bảo đảm tổng trung gian không tràn số và phép tính thực thi giữ được quan hệ thứ tự, dấu của các giá trị.

## Kết luận

Chứng minh bằng phản đảo dựa trên tương đương logic `P → Q` và `¬Q → ¬P`. Phương pháp yêu cầu phủ định kết luận, giả sử phủ định đó đúng và suy ra phủ định của tiền đề. Nó hữu ích khi giả thiết phản đảo dễ khai thác hơn giả thiết ban đầu, đặc biệt trong chứng minh về số nguyên, chia hết, cấu trúc dữ liệu và tính chất của thuật toán. Để chứng minh chặt chẽ, cần xác định đúng miền, phủ định chính xác, trình bày từng bước suy luận và kiểm tra các giả định khi chuyển kết quả toán học sang chương trình.
