# Mệnh đề đảo, phản và phản đảo

Từ một mệnh đề kéo theo `P → Q`, ta có thể tạo ra ba mệnh đề liên quan bằng cách đổi vị trí hai vế hoặc phủ định một hay cả hai vế. Ba dạng đó thường được gọi là **mệnh đề đảo**, **mệnh đề phản** và **mệnh đề phản đảo**. Chúng có công thức gần giống nhau nhưng quan hệ logic khác nhau: mệnh đề phản đảo tương đương với mệnh đề ban đầu, còn mệnh đề đảo tương đương với mệnh đề phản.

Phân biệt chính xác các dạng này rất quan trọng khi chứng minh định lý, kiểm tra một phát biểu điều kiện, đọc đặc tả và lập luận về tính đúng đắn của chương trình. Nếu chỉ đổi chiều hoặc thêm dấu phủ định mà không xét quan hệ tương đương, ta có thể đưa ra kết luận không được bảo đảm.

## 1. Mệnh đề kéo theo làm điểm xuất phát

Cho hai mệnh đề `P` và `Q`. Mệnh đề kéo theo:

\[
P\rightarrow Q
\]

được đọc là “nếu `P` thì `Q`”. `P` là tiền đề (điều kiện), `Q` là kết luận. Theo bảng chân trị của phép kéo theo, mệnh đề chỉ sai khi `P` đúng và `Q` sai.

Ví dụ, xét các số nguyên `n` và đặt:

- `P`: `n` chia hết cho 4.
- `Q`: `n` chia hết cho 2.

Mệnh đề `P → Q` phát biểu: “Nếu một số nguyên chia hết cho 4 thì số đó chia hết cho 2”. Đây là mệnh đề đúng với mọi số nguyên, vì mọi bội của 4 đều là bội của 2.

Từ mệnh đề gốc này, ta tạo ba dạng mới. Cần giữ nguyên ý nghĩa của `P` và `Q` trong suốt quá trình biến đổi; không tự thay đổi miền đối tượng hoặc giả thiết.

## 2. Ba dạng mệnh đề được tạo ra

Với mệnh đề gốc `P → Q`, các dạng tương ứng là:

| Dạng | Công thức | Cách tạo |
|---|---|---|
| Mệnh đề đảo | `Q → P` | Đổi vị trí tiền đề và kết luận |
| Mệnh đề phản | `¬P → ¬Q` | Phủ định cả tiền đề và kết luận, giữ nguyên thứ tự |
| Mệnh đề phản đảo | `¬Q → ¬P` | Đổi vị trí hai vế rồi phủ định cả hai |

Trong một số tài liệu, mệnh đề phản còn được gọi là mệnh đề nghịch hoặc mệnh đề phủ định của hai vế. Bài học này dùng thuật ngữ **mệnh đề phản** cho công thức `¬P → ¬Q` để phân biệt rõ với **mệnh đề phản đảo** `¬Q → ¬P`.

Áp dụng vào ví dụ chia hết:

- **Gốc:** Nếu `n` chia hết cho 4 thì `n` chia hết cho 2.
- **Đảo:** Nếu `n` chia hết cho 2 thì `n` chia hết cho 4.
- **Phản:** Nếu `n` không chia hết cho 4 thì `n` không chia hết cho 2.
- **Phản đảo:** Nếu `n` không chia hết cho 2 thì `n` không chia hết cho 4.

Mệnh đề đảo và mệnh đề phản đều sai trong ví dụ này. Lấy `n = 6`: số 6 chia hết cho 2 nhưng không chia hết cho 4. Vì vậy, mệnh đề đảo sai. Đồng thời, 6 không chia hết cho 4 nhưng lại chia hết cho 2, nên mệnh đề phản cũng sai. Mệnh đề phản đảo đúng: nếu một số không chia hết cho 2 thì nó chắc chắn không chia hết cho 4.

## 3. Bảng chân trị của bốn mệnh đề

Ta có thể xác định quan hệ giữa các dạng bằng cách lập bảng chân trị. Bảng dưới đây xét mọi cách gán giá trị cho `P` và `Q`.

| `P` | `Q` | `P → Q` (gốc) | `Q → P` (đảo) | `¬P → ¬Q` (phản) | `¬Q → ¬P` (phản đảo) |
|---|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Đúng | Sai |
| Sai | Đúng | Đúng | Sai | Sai | Đúng |
| Sai | Sai | Đúng | Đúng | Đúng | Đúng |

Hai cột `P → Q` và `¬Q → ¬P` giống nhau ở mọi dòng. Hai cột `Q → P` và `¬P → ¬Q` cũng giống nhau ở mọi dòng. Do đó:

\[
\boxed{P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P}
\]

\[
\boxed{Q\rightarrow P\ \equiv\ \neg P\rightarrow\neg Q}
\]

Ký hiệu `≡` biểu thị tương đương logic: hai công thức có cùng giá trị chân lý trong mọi cách gán giá trị cho các mệnh đề thành phần.

Điểm cần nhớ là phép đảo chiều và phép phủ định không phải thao tác tùy ý. Mệnh đề gốc ghép cặp tương đương với mệnh đề phản đảo; mệnh đề đảo ghép cặp tương đương với mệnh đề phản.

## 4. Quan hệ tương đương và không tương đương

### Mệnh đề gốc và phản đảo tương đương

Ta có:

\[
P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P.
\]

Điều này có nghĩa là chứng minh được một mệnh đề kéo theo thì cũng chứng minh được mệnh đề phản đảo của nó, và ngược lại. Hai mệnh đề chỉ khác cách diễn đạt.

Ví dụ, hai phát biểu sau tương đương:

- Nếu một số nguyên chia hết cho 4 thì nó chia hết cho 2.
- Nếu một số nguyên không chia hết cho 2 thì nó không chia hết cho 4.

Vì thế, nếu cách chứng minh trực tiếp khó thực hiện, ta có thể thử chứng minh phản đảo. Cách làm này thường được gọi là **chứng minh phản đảo** (*proof by contraposition*).

### Mệnh đề đảo và phản tương đương với nhau

Ta cũng có:

\[
Q\rightarrow P\ \equiv\ \neg P\rightarrow\neg Q.
\]

Vì vậy, mệnh đề đảo và mệnh đề phản luôn có cùng giá trị chân lý. Nếu một mệnh đề đúng thì mệnh đề kia đúng; nếu một mệnh đề sai thì mệnh đề kia sai.

### Mệnh đề đảo không tương đương với mệnh đề gốc

Nói chung:

\[
P\rightarrow Q\ \not\equiv\ Q\rightarrow P.
\]

Mệnh đề gốc nói `P` là điều kiện đủ để có `Q`, còn mệnh đề đảo nói `Q` là điều kiện đủ để có `P`. Hai yêu cầu này khác nhau. Một kết luận có thể đúng vì nhiều điều kiện khác nhau, nên biết `Q` đúng chưa đủ để khẳng định `P` đúng.

Ví dụ, chia hết cho 4 bảo đảm chia hết cho 2, nhưng chia hết cho 2 không bảo đảm chia hết cho 4. Số 6 là phản ví dụ cho mệnh đề đảo.

## 5. Phản ví dụ và cách đánh giá một mệnh đề

Để chứng minh một mệnh đề kéo theo sai, chỉ cần tìm một trường hợp trong đó tiền đề đúng và kết luận sai. Trường hợp đó được gọi là phản ví dụ.

Đối với từng dạng, điều kiện tạo phản ví dụ là:

| Dạng | Trường hợp làm mệnh đề sai |
|---|---|
| Gốc `P → Q` | `P` đúng, `Q` sai |
| Đảo `Q → P` | `Q` đúng, `P` sai |
| Phản `¬P → ¬Q` | `P` sai, `Q` đúng |
| Phản đảo `¬Q → ¬P` | `Q` sai, `P` đúng |

Các trường hợp sai của mệnh đề gốc và phản đảo trùng nhau. Các trường hợp sai của mệnh đề đảo và phản cũng trùng nhau. Đây là một cách khác để kiểm tra hai cặp tương đương.

Khi tìm phản ví dụ, phải giữ đúng miền xác định của phát biểu. Nếu mệnh đề nói về mọi số nguyên, phản ví dụ phải là một số nguyên. Nếu mệnh đề nói về người dùng trong một hệ thống, dữ liệu được đưa ra phải thỏa các điều kiện đầu vào của hệ thống đó.

Một ví dụ đơn lẻ có thể bác bỏ mệnh đề tổng quát, nhưng không thể tự chứng minh mệnh đề tổng quát đúng. Muốn chứng minh đúng, cần lập luận cho mọi trường hợp thuộc phạm vi đã xác định.

## 6. Chứng minh phản đảo

Chứng minh phản đảo là phương pháp chứng minh `P → Q` bằng cách chứng minh mệnh đề tương đương `¬Q → ¬P`.

Quy trình gồm các bước:

1. Xác định tiền đề `P` và kết luận `Q` của mệnh đề cần chứng minh.
2. Phủ định kết luận để có `¬Q`.
3. Từ giả thiết `¬Q`, suy luận để chứng minh `¬P`.
4. Kết luận `¬Q → ¬P` đúng, do đó `P → Q` đúng vì hai mệnh đề tương đương.

**Ví dụ:** Chứng minh nếu `n²` là số lẻ thì `n` là số lẻ, với `n` là số nguyên.

Đặt:

- `P`: `n²` là số lẻ.
- `Q`: `n` là số lẻ.

Ta chứng minh phản đảo: nếu `n` không lẻ thì `n²` không lẻ. Với số nguyên, `n` không lẻ nghĩa là `n` chẵn. Khi đó tồn tại số nguyên `k` sao cho `n = 2k`. Suy ra:

\[
n^2=(2k)^2=4k^2=2(2k^2).
\]

Vì `2k²` là số nguyên nên `n²` chẵn. Ta đã chứng minh `¬Q → ¬P`, do đó mệnh đề ban đầu `P → Q` đúng.

Phương pháp này không phải chứng minh bằng cách giả sử điều ngược lại rồi tìm mâu thuẫn theo cách tùy ý. Ta đang chứng minh một mệnh đề kéo theo tương đương, với tiền đề là phủ định kết luận và kết luận là phủ định tiền đề.

## 7. Phân biệt chứng minh phản đảo với chứng minh phản chứng

Hai phương pháp có liên hệ nhưng không đồng nhất.

**Chứng minh phản đảo** chuyển mục tiêu `P → Q` thành mục tiêu tương đương `¬Q → ¬P`. Ta giả sử `¬Q` và suy ra `¬P`.

**Chứng minh phản chứng** muốn chứng minh một mệnh đề `R`, ta giả sử `¬R` rồi suy ra một mâu thuẫn. Từ mâu thuẫn đó kết luận `R` đúng.

Trong chứng minh phản đảo, ta không nhất thiết phải tạo ra mâu thuẫn; ta chỉ cần suy ra phủ định của tiền đề. Trong chứng minh phản chứng, mâu thuẫn là bước cốt lõi. Một chứng minh phản đảo đôi khi có thể được trình bày theo hình thức phản chứng, nhưng mục tiêu logic của hai cách lập luận khác nhau.

## 8. Ứng dụng trong đặc tả và lập trình

Ba dạng mệnh đề thường xuất hiện khi viết điều kiện, kiểm tra dữ liệu và chứng minh tính đúng đắn của chương trình.

### Điều kiện và kiểm tra đầu vào

Giả sử hệ thống yêu cầu: “Nếu người dùng được cấp quyền quản trị thì tài khoản phải đã xác thực”. Đặt:

- `P`: người dùng được cấp quyền quản trị.
- `Q`: tài khoản đã xác thực.

Quy tắc là `P → Q`. Ba dạng liên quan là:

- Đảo: nếu tài khoản đã xác thực thì người dùng được cấp quyền quản trị (`Q → P`).
- Phản: nếu người dùng không được cấp quyền quản trị thì tài khoản chưa xác thực (`¬P → ¬Q`).
- Phản đảo: nếu tài khoản chưa xác thực thì người dùng không được cấp quyền quản trị (`¬Q → ¬P`).

Trong một hệ thống thực tế, người dùng có thể đã xác thực nhưng không phải quản trị viên. Vì vậy mệnh đề đảo không được suy ra từ quy tắc ban đầu. Người dùng chưa xác thực thì không được cấp quyền quản trị là nội dung phản đảo và tương đương logic với quy tắc gốc.

### Biểu thức Boolean

Phép kéo theo `P → Q` tương đương `!p || q`. Mệnh đề đảo và phản có thể kiểm tra tương ứng bằng `!q || p` và `p || !q`; mệnh đề phản đảo có thể viết `q || !p`.

```java
static boolean implies(boolean p, boolean q) {
    return !p || q;
}

static boolean converse(boolean p, boolean q) {
    return !q || p;
}

static boolean inverse(boolean p, boolean q) {
    return p || !q;
}

static boolean contrapositive(boolean p, boolean q) {
    return q || !p;
}
```

Trong đó:

- `implies(p, q)` tính `P → Q`.
- `converse(p, q)` tính `Q → P`.
- `inverse(p, q)` tính `¬P → ¬Q`.
- `contrapositive(p, q)` tính `¬Q → ¬P`.

Với mọi giá trị Boolean, `implies(p, q)` phải cho cùng kết quả với `contrapositive(p, q)`, và `converse(p, q)` phải cho cùng kết quả với `inverse(p, q)`. Đây là hai quan hệ có thể kiểm tra bằng bảng chân trị hoặc bằng kiểm thử vét cạn bốn trường hợp.

### Đặc tả và chứng minh thuật toán

Một đặc tả chương trình thường có dạng: “Nếu tiền điều kiện `P` đúng và chương trình kết thúc thì hậu điều kiện `Q` phải đúng”. Khi cần chứng minh mối kéo theo giữa hai điều kiện, ta có thể thử chứng minh phản đảo. Chẳng hạn, thay vì chứng minh trực tiếp rằng một kết quả có tính chất `Q` khi đầu vào thỏa `P`, đôi khi dễ hơn khi giả sử kết quả không có `Q` rồi chỉ ra đầu vào không thể thỏa `P`.

Tuy nhiên, phải xác định đúng miền đầu vào, trạng thái chương trình và giả định về kiểu dữ liệu. Một chứng minh trên số nguyên toán học không tự động bao phủ mọi giá trị của kiểu `int` hữu hạn. Phần cài đặt cần bảo đảm các phép toán không tràn số và các điều kiện được đánh giá trên đúng trạng thái.

## 9. Những lỗi thường gặp

**Cho rằng mệnh đề đảo luôn đúng khi mệnh đề gốc đúng.** Đây là lỗi đổi chiều kéo theo. Cần chứng minh `Q → P` độc lập hoặc tìm phản ví dụ.

**Nhầm mệnh đề phản với phản đảo.** `¬P → ¬Q` là mệnh đề phản; `¬Q → ¬P` là mệnh đề phản đảo. Thứ tự phủ định và đổi chỗ rất quan trọng.

**Cho rằng mệnh đề phản tương đương với mệnh đề gốc.** Mệnh đề phản tương đương với mệnh đề đảo. Cặp tương đương với mệnh đề gốc là phản đảo.

**Dùng một vài ví dụ để chứng minh phát biểu tổng quát.** Ví dụ đúng chỉ minh họa; muốn bác bỏ mệnh đề tổng quát, một phản ví dụ hợp lệ là đủ; muốn chứng minh đúng, cần lập luận cho toàn bộ miền xác định.

**Bỏ qua miền xác định.** Phát biểu có thể đúng trên số nguyên nhưng sai trên một miền khác hoặc khi thay đổi giả thiết. Mỗi lần biến đổi phải giữ nguyên miền và điều kiện áp dụng.

**Đồng nhất chứng minh phản đảo với phản chứng.** Hãy xác định mục tiêu của lập luận: suy ra `¬P` từ `¬Q`, hay tạo mâu thuẫn từ giả thiết phủ định toàn bộ kết luận.

## 10. Tự kiểm tra

1. Với mệnh đề `P → Q`, hãy viết công thức của mệnh đề đảo, phản và phản đảo.
2. Cặp mệnh đề nào tương đương với nhau? Giải thích bằng bảng chân trị.
3. Cho `P`: “`n` chia hết cho 6” và `Q`: “`n` chia hết cho 3”. Hãy viết bốn dạng mệnh đề và tìm phản ví dụ cho mệnh đề đảo.
4. Vì sao có thể dùng phản đảo để chứng minh mệnh đề kéo theo ban đầu?
5. Phân biệt chứng minh phản đảo và chứng minh phản chứng.
6. Trong Java, vì sao `implies(p, q)` và `contrapositive(p, q)` phải trả cùng kết quả cho mọi cặp Boolean?

**Gợi ý trả lời:**

1. Đảo: `Q → P`; phản: `¬P → ¬Q`; phản đảo: `¬Q → ¬P`.
2. `P → Q` tương đương `¬Q → ¬P`; `Q → P` tương đương `¬P → ¬Q`. Các cặp có cùng cột giá trị trong bảng chân trị.
3. Đảo: nếu `n` chia hết cho 3 thì `n` chia hết cho 6. Lấy `n = 3`: tiền đề đúng nhưng kết luận sai, nên đây là phản ví dụ.
4. Vì `P → Q` và `¬Q → ¬P` tương đương logic, chứng minh một mệnh đề cũng chứng minh mệnh đề còn lại.
5. Phản đảo chứng minh `¬Q → ¬P`; phản chứng giả sử phủ định điều cần chứng minh rồi suy ra mâu thuẫn.
6. Vì hai công thức biểu diễn hai mệnh đề tương đương, chúng có cùng giá trị chân lý trong mọi cách gán Boolean.

## Kết luận

Với mệnh đề kéo theo `P → Q`, mệnh đề đảo là `Q → P`, mệnh đề phản là `¬P → ¬Q`, còn mệnh đề phản đảo là `¬Q → ¬P`. Mệnh đề gốc tương đương với phản đảo; mệnh đề đảo tương đương với mệnh đề phản. Nắm chắc hai cặp tương đương này giúp tránh lỗi suy luận khi đổi chiều điều kiện, đồng thời cung cấp một cách chứng minh hữu ích trong toán học và khoa học máy tính. Khi áp dụng, luôn xác định rõ tiền đề, kết luận và miền xác định trước khi biến đổi công thức.
