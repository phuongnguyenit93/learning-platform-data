# Tính phản xạ, phi phản xạ, đối xứng và phản đối xứng

Một quan hệ trên tập hợp mô tả những cặp phần tử nào có liên hệ với nhau. Khi nghiên cứu quan hệ, ta thường cần biết mỗi phần tử có liên hệ với chính nó hay không, chiều liên hệ có được đảo ngược hay không và hai chiều liên hệ có buộc hai phần tử phải bằng nhau hay không. Bốn tính chất cơ bản để trả lời những câu hỏi này là **phản xạ**, **phi phản xạ**, **đối xứng** và **phản đối xứng**.

Các tính chất này là nền tảng để phân loại quan hệ thứ tự, quan hệ tương đương, đồ thị và cấu trúc dữ liệu. Chúng cũng giúp diễn đạt các quy tắc trong khoa học máy tính bằng ký hiệu chính xác, thay vì dựa vào cách hiểu mơ hồ của ngôn ngữ tự nhiên.

## 1. Quan hệ hai ngôi trên một tập hợp

Cho tập hợp `A`. Một quan hệ hai ngôi `R` trên `A` là một tập con của tích Descartes `A × A`:

\[
R\subseteq A\times A.
\]

Nếu cặp có thứ tự `(a,b)` thuộc `R`, ta nói `a` có quan hệ `R` với `b` và viết:

\[
aRb\quad\Longleftrightarrow\quad(a,b)\in R.
\]

Vì cặp có thứ tự nên nói chung `(a,b)` khác `(b,a)`. Việc một chiều thuộc quan hệ không tự động có nghĩa chiều ngược lại cũng thuộc quan hệ.

Ví dụ, trên tập số nguyên `ℤ`, quan hệ `≤` gồm các cặp `(a,b)` thỏa `a ≤ b`. Trên tập người dùng, quan hệ `Follows(u,v)` có thể biểu thị người dùng `u` theo dõi người dùng `v`. Trên tập đỉnh của đồ thị, quan hệ kề có thể biểu thị hai đỉnh được nối bởi một cạnh.

Bốn tính chất trong bài học được định nghĩa trên quan hệ hai ngôi `R` và tập nền `A`. Khi đọc định nghĩa, cần giữ nguyên miền `A`, vì thay đổi miền có thể làm thay đổi giá trị đúng sai của tính chất.

## 2. Tính phản xạ (reflexive)

Quan hệ `R` trên `A` là **phản xạ** nếu mọi phần tử đều có quan hệ với chính nó:

\[
\boxed{\forall a\in A,\quad aRa}
\]

hay tương đương:

\[
\forall a\in A,\quad(a,a)\in R.
\]

Nói cách khác, mọi cặp đường chéo `(a,a)` đều phải thuộc quan hệ.

**Ví dụ:**

- Quan hệ `≤` trên `ℤ` là phản xạ vì `a ≤ a` với mọi số nguyên `a`.
- Quan hệ bằng nhau `=` trên bất kỳ tập `A` nào là phản xạ vì `a = a`.
- Quan hệ “có cùng ngày sinh với” trên tập người là phản xạ nếu ngày sinh của mỗi người được xác định, vì mỗi người có cùng ngày sinh với chính mình.

**Phản ví dụ:** quan hệ `<` trên `ℤ` không phản xạ, vì không có số nguyên nào nhỏ hơn chính nó: `a < a` luôn sai.

Để bác bỏ tính phản xạ, chỉ cần tìm một phần tử `a ∈ A` sao cho `(a,a) ∉ R`. Để chứng minh phản xạ, phải chứng minh điều kiện đúng với mọi phần tử của `A`.

## 3. Tính phi phản xạ (irreflexive)

Quan hệ `R` trên `A` là **phi phản xạ** nếu không phần tử nào có quan hệ với chính nó:

\[
\boxed{\forall a\in A,\quad\neg(aRa)}
\]

hay:

\[
\forall a\in A,\quad(a,a)\notin R.
\]

Tất cả cặp đường chéo đều không thuộc quan hệ.

**Ví dụ:**

- Quan hệ `<` trên `ℤ` là phi phản xạ vì `a < a` không bao giờ đúng.
- Quan hệ “là tổ tiên thực sự của” trên tập người là phi phản xạ: không ai là tổ tiên thực sự của chính mình.
- Quan hệ kề trong đồ thị vô hướng đơn không có khuyên là phi phản xạ, vì một đỉnh không kề với chính nó.

**Phản ví dụ:** quan hệ `≤` không phi phản xạ, vì `a ≤ a` đúng với mọi `a`.

Để bác bỏ tính phi phản xạ, chỉ cần tìm một phần tử `a` có `aRa`. Chỉ cần một cặp đường chéo xuất hiện là đủ làm quan hệ không phi phản xạ.

### Phản xạ và phi phản xạ khác nhau thế nào?

| Tính chất | Điều kiện trên mọi `a ∈ A` | Cặp đường chéo |
|---|---|---|
| Phản xạ | `aRa` | Tất cả đều có |
| Phi phản xạ | `¬(aRa)` | Tất cả đều không có |

Nếu `A` không rỗng, một quan hệ không thể vừa phản xạ vừa phi phản xạ: lấy bất kỳ `a ∈ A`, hai tính chất sẽ đòi hỏi đồng thời `aRa` và `¬(aRa)`. Nếu `A = ∅`, cả hai mệnh đề phổ quát đều đúng một cách rỗng vì không có phần tử nào để kiểm tra. Đây là một trường hợp biên cần nhớ khi làm việc với định nghĩa tổng quát.

## 4. Tính đối xứng (symmetric)

Quan hệ `R` trên `A` là **đối xứng** nếu mỗi khi `a` có quan hệ với `b`, thì `b` cũng có quan hệ với `a`:

\[
\boxed{\forall a,b\in A,\quad aRb\Rightarrow bRa}
\]

Tương đương:

\[
(a,b)\in R\Rightarrow(b,a)\in R.
\]

Quan hệ đối xứng yêu cầu mọi cặp ngoài đường chéo phải xuất hiện theo cặp hai chiều. Các cặp `(a,a)` không gây thêm ràng buộc vì đảo chiều của chúng vẫn là chính chúng.

**Ví dụ:**

- Quan hệ bằng nhau `=` là đối xứng: nếu `a = b` thì `b = a`.
- Quan hệ “có cùng ngày sinh với” là đối xứng: nếu `a` cùng ngày sinh với `b`, thì `b` cũng cùng ngày sinh với `a`.
- Quan hệ kề trong đồ thị vô hướng là đối xứng: nếu có cạnh nối `a` và `b`, thì có thể xem `a` kề `b` và `b` kề `a`.

**Phản ví dụ:** quan hệ `≤` trên `ℤ` không đối xứng. Ta có `2 ≤ 5`, nhưng `5 ≤ 2` sai.

Để chứng minh một quan hệ không đối xứng, chỉ cần tìm một cặp `(a,b)` sao cho `aRb` đúng nhưng `bRa` sai. Ngược lại, để chứng minh đối xứng, cần xét một cặp tùy ý và chứng minh chiều đảo luôn đúng.

## 5. Tính phản đối xứng (antisymmetric)

Quan hệ `R` trên `A` là **phản đối xứng** nếu khi hai phần tử có quan hệ với nhau theo cả hai chiều, chúng phải bằng nhau:

\[
\boxed{\forall a,b\in A,\quad(aRb\land bRa)\Rightarrow a=b}
\]

Một cách đọc tương đương: với hai phần tử khác nhau `a ≠ b`, không thể đồng thời có `aRb` và `bRa`.

Phản đối xứng **không** có nghĩa là quan hệ phải luôn một chiều. Nó cho phép `aRb` mà không có `bRa`; nó cũng cho phép `aRa` ở đường chéo. Điều bị cấm là có hai phần tử khác nhau liên hệ với nhau theo cả hai chiều.

**Ví dụ:**

- Quan hệ `≤` trên `ℤ` là phản đối xứng. Nếu `a ≤ b` và `b ≤ a`, thì `a = b`.
- Quan hệ chia hết `|` trên các số nguyên dương là phản đối xứng. Nếu `a | b` và `b | a`, thì `a = b`.
- Quan hệ bao hàm `⊆` trên tập các tập con của một tập nền là phản đối xứng. Nếu `X ⊆ Y` và `Y ⊆ X`, thì `X = Y`.

**Phản ví dụ:** quan hệ “có cùng ngày sinh với” trên tập người không phản đối xứng nói chung. Hai người khác nhau có thể có cùng ngày sinh, nên quan hệ đúng theo cả hai chiều nhưng hai người không bằng nhau.

Để bác bỏ phản đối xứng, tìm `a ≠ b` sao cho đồng thời `aRb` và `bRa`. Để chứng minh, giả sử cả hai chiều đều đúng và suy ra `a = b`.

## 6. Phản đối xứng không phải là “không đối xứng”

Đây là nhầm lẫn phổ biến vì hai thuật ngữ có tên gần nhau. Đối xứng và phản đối xứng là hai định nghĩa độc lập.

| Tính chất | Điều kiện | Cách hiểu |
|---|---|---|
| Đối xứng | `aRb → bRa` | Có chiều đi thì phải có chiều ngược lại |
| Phản đối xứng | `(aRb ∧ bRa) → a=b` | Nếu có cả hai chiều thì hai phần tử phải bằng nhau |

Một quan hệ có thể vừa đối xứng vừa phản đối xứng. Khi đó, mọi cặp `(a,b)` thuộc quan hệ đều phải có `a = b`; quan hệ chỉ có thể chứa các cặp đường chéo. Quan hệ bằng nhau là ví dụ điển hình.

Một quan hệ cũng có thể không đối xứng nhưng vẫn phản đối xứng. Quan hệ `≤` là ví dụ: `2 ≤ 5` nhưng không có `5 ≤ 2`; đồng thời, nếu cả hai chiều cùng đúng thì hai số phải bằng nhau.

Ngược lại, quan hệ “có cùng ngày sinh” là đối xứng nhưng không phản đối xứng, vì hai người khác nhau vẫn có thể có cùng ngày sinh.

## 7. So sánh bốn tính chất qua ví dụ

Bảng sau xét một số quan hệ quen thuộc trên miền được nêu rõ.

| Quan hệ | Phản xạ | Phi phản xạ | Đối xứng | Phản đối xứng |
|---|---:|---:|---:|---:|
| `=` trên một tập bất kỳ | Có | Không | Có | Có |
| `≤` trên `ℤ` | Có | Không | Không | Có |
| `<` trên `ℤ` | Không | Có | Không | Có |
| `|` trên số nguyên dương | Có | Không | Không | Có |
| Kề trong đồ thị vô hướng đơn | Không | Có | Có | Không, nếu có cạnh giữa hai đỉnh khác nhau |
| Quan hệ rỗng trên tập không rỗng | Không | Có | Có | Có |
| Quan hệ toàn phần `A × A` trên `A` | Có | Không | Có | Chỉ khi `|A| ≤ 1` |

Lưu ý:

- Với quan hệ kề của đồ thị vô hướng đơn, ta giả sử đồ thị có ít nhất một cạnh nối hai đỉnh khác nhau khi đánh dấu “không” ở cột phản đối xứng. Nếu đồ thị không có cạnh nào, quan hệ rỗng sẽ phản đối xứng.
- Quan hệ rỗng trên tập không rỗng không phản xạ vì thiếu mọi cặp `(a,a)`, nhưng phi phản xạ, đối xứng và phản đối xứng đều đúng.
- Quan hệ toàn phần `A × A` chứa mọi cặp. Nếu `A` có ít nhất hai phần tử khác nhau thì có cả `(a,b)` và `(b,a)` với `a ≠ b`, nên không phản đối xứng.

Không nên gán một tính chất cho quan hệ chỉ dựa vào tên gọi hoặc ý nghĩa đời thường. Hãy kiểm tra định nghĩa hình thức trên đúng miền.

## 8. Quan hệ với ma trận Boolean

Với tập hữu hạn `A = {a₁, a₂, ..., aₙ}`, có thể biểu diễn quan hệ `R` bằng ma trận Boolean `M`, trong đó:

\[
M[i][j]=
\begin{cases}
1,&a_iRa_j,\\
0,&\text{ngược lại}.
\end{cases}
\]

Khi đó, bốn tính chất có thể nhận diện qua ma trận:

| Tính chất | Điều kiện trên ma trận |
|---|---|
| Phản xạ | Mọi phần tử đường chéo `M[i][i]` đều bằng 1 |
| Phi phản xạ | Mọi phần tử đường chéo `M[i][i]` đều bằng 0 |
| Đối xứng | `M[i][j] = M[j][i]` với mọi `i,j` |
| Phản đối xứng | Với `i ≠ j`, không được đồng thời có `M[i][j]=1` và `M[j][i]=1` |

Ví dụ, quan hệ `≤` trên tập `{1,2,3}` có ma trận:

\[
M=\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

Đường chéo toàn 1 nên quan hệ phản xạ. Ma trận không đối xứng vì `M[1][2]=1` nhưng `M[2][1]=0` (theo chỉ số bắt đầu từ 1 trong ma trận toán học). Không có cặp hai chiều ngoài đường chéo cùng bằng 1, nên quan hệ phản đối xứng.

Ma trận giúp kiểm tra các tính chất trên miền hữu hạn một cách có hệ thống. Tuy nhiên, ma trận chỉ biểu diễn quan hệ trên tập phần tử đã liệt kê; nó không tự chứng minh một tính chất trên miền vô hạn.

## 9. Kiểm tra tính chất bằng chương trình

Với quan hệ trên tập hữu hạn được lưu bằng ma trận vuông Boolean, có thể kiểm tra bốn tính chất bằng cách duyệt các ô. Đoạn Java sau giả định `relation` là ma trận vuông `n × n`:

```java
static boolean isReflexive(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        if (!relation[i][i]) {
            return false;
        }
    }
    return true;
}

static boolean isIrreflexive(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        if (relation[i][i]) {
            return false;
        }
    }
    return true;
}

static boolean isSymmetric(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (relation[i][j] != relation[j][i]) {
                return false;
            }
        }
    }
    return true;
}

static boolean isAntisymmetric(boolean[][] relation) {
    int n = relation.length;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (relation[i][j] && relation[j][i]) {
                return false;
            }
        }
    }
    return true;
}
```

Các hàm đều trả về `true` khi miền rỗng, phù hợp với định nghĩa phổ quát trong logic cổ điển. Trong ứng dụng thực tế, cần xác thực ma trận vuông trước khi gọi các hàm; mã trên không xử lý đầu vào có hàng thiếu hoặc độ dài hàng không đồng nhất.

Với ma trận có `n²` ô, kiểm tra phản xạ và phi phản xạ cần `O(n)` thời gian vì chỉ xét đường chéo. Kiểm tra đối xứng và phản đối xứng cần `O(n²)` thời gian trong trường hợp xấu nhất. Bộ nhớ bổ sung của các hàm là `O(1)` nếu không tính ma trận đầu vào.

## 10. Liên hệ với quan hệ thứ tự và quan hệ tương đương

Bốn tính chất này thường được kết hợp để định nghĩa các loại quan hệ quan trọng.

### Quan hệ tương đương

Một quan hệ tương đương phải có đủ ba tính chất:

1. Phản xạ: `aRa`.
2. Đối xứng: `aRb → bRa`.
3. Bắc cầu: `(aRb ∧ bRc) → aRc`.

Ví dụ, quan hệ “cùng phần dư khi chia cho `m`” trên số nguyên là quan hệ tương đương khi `m` là số nguyên dương. Quan hệ này chia tập số nguyên thành các lớp tương đương theo phần dư.

### Quan hệ thứ tự bộ phận

Một quan hệ thứ tự bộ phận phải có đủ:

1. Phản xạ.
2. Phản đối xứng.
3. Bắc cầu.

Quan hệ bao hàm `⊆` trên một họ tập hợp là ví dụ. Quan hệ `≤` trên số nguyên cũng là một quan hệ thứ tự (thậm chí là thứ tự toàn phần vì mọi hai số nguyên đều so sánh được).

### Quan hệ thứ tự nghiêm ngặt

Quan hệ `<` trên số nguyên là phi phản xạ và bắc cầu. Nó cũng bất đối xứng: nếu `a < b` thì không thể có `b < a`. Tính bất đối xứng mạnh hơn việc chỉ nói quan hệ không đối xứng.

Những tổ hợp này cho thấy bốn tính chất không tồn tại riêng lẻ. Chúng là thành phần để xây dựng cấu trúc toán học lớn hơn.

## 11. Cách chứng minh hoặc bác bỏ từng tính chất

Khi cần phân loại một quan hệ, hãy dùng đúng lượng từ và tìm phản ví dụ phù hợp.

| Tính chất | Cách chứng minh | Cách bác bỏ |
|---|---|---|
| Phản xạ | Lấy `a` tùy ý và chứng minh `aRa` | Tìm `a` sao cho `¬(aRa)` |
| Phi phản xạ | Lấy `a` tùy ý và chứng minh `¬(aRa)` | Tìm `a` sao cho `aRa` |
| Đối xứng | Lấy `a,b` tùy ý; giả sử `aRb`, suy ra `bRa` | Tìm `a,b` sao cho `aRb` đúng nhưng `bRa` sai |
| Phản đối xứng | Lấy `a,b` tùy ý; giả sử `aRb` và `bRa`, suy ra `a=b` | Tìm `a≠b` có cả `aRb` và `bRa` |

Một phản ví dụ phải thỏa miền xác định và mọi giả thiết của bài toán. Chẳng hạn, muốn bác bỏ tính phản đối xứng của quan hệ trên tập số nguyên, phải đưa ra hai số nguyên khác nhau có quan hệ theo cả hai chiều.

## 12. Những nhầm lẫn thường gặp

**Nhầm phi phản xạ với không phản xạ.** “Không phản xạ” chỉ có nghĩa là tính phản xạ không đúng, tức tồn tại ít nhất một phần tử không liên hệ với chính nó. Phi phản xạ mạnh hơn: mọi phần tử đều không liên hệ với chính nó.

**Nhầm phản đối xứng với không đối xứng.** Phản đối xứng chỉ cấm hai chiều đồng thời giữa hai phần tử khác nhau; nó vẫn cho phép một chiều. Quan hệ `≤` vừa phản đối xứng vừa không đối xứng.

**Cho rằng quan hệ đối xứng không thể phản đối xứng.** Hai tính chất có thể cùng đúng, chẳng hạn quan hệ bằng nhau. Khi cả hai cùng đúng, các cặp thuộc quan hệ chỉ có thể là cặp đường chéo.

**Chỉ kiểm tra một vài phần tử.** Một ví dụ đúng không chứng minh tính chất phổ quát. Để chứng minh cần lập luận với phần tử tùy ý; để bác bỏ chỉ cần một phản ví dụ hợp lệ.

**Bỏ qua miền của quan hệ.** Quan hệ chia hết trên số nguyên dương có thể có tính chất khác khi xét trên toàn bộ số nguyên. Mọi kết luận phải gắn với miền đã nêu.

**Nhầm quan hệ với hàm.** Một quan hệ có thể ghép một phần tử với nhiều phần tử khác hoặc không ghép nó với phần tử nào. Hàm có điều kiện bổ sung rằng mỗi đầu vào trong miền xác định có đúng một đầu ra.

## 13. Quy trình phân tích một quan hệ

Khi gặp một quan hệ `R` trên tập `A`, hãy thực hiện:

1. Xác định chính xác tập nền `A` và cách định nghĩa `aRb`.
2. Kiểm tra đường chéo để đánh giá phản xạ và phi phản xạ.
3. Với một cặp tùy ý, so sánh `aRb` và `bRa` để đánh giá đối xứng.
4. Giả sử cả `aRb` và `bRa`; kiểm tra có suy ra `a=b` hay không để đánh giá phản đối xứng.
5. Nếu quan hệ hữu hạn, lập danh sách cặp hoặc ma trận Boolean để hỗ trợ kiểm tra.
6. Tìm phản ví dụ nếu một tính chất không đúng; không kết luận từ vài trường hợp mẫu.
7. Nếu bài toán yêu cầu quan hệ tương đương hoặc thứ tự, kiểm tra thêm tính bắc cầu và các điều kiện còn lại.

## 14. Tự kiểm tra

1. Trên `ℤ`, quan hệ `aRb` khi `a ≤ b` có những tính chất nào trong bốn tính chất đã học?
2. Trên `ℤ`, quan hệ `aRb` khi `a < b` có phản xạ hay phi phản xạ? Có phản đối xứng không?
3. Cho `A = {1,2}` và `R = {(1,1),(2,2),(1,2),(2,1)}`. Quan hệ này có đối xứng và phản đối xứng không?
4. Vì sao quan hệ rỗng trên tập không rỗng vừa đối xứng vừa phản đối xứng nhưng không phản xạ?
5. “Phản đối xứng” có nghĩa là nếu `aRb` thì `bRa` sai không? Giải thích.
6. Với quan hệ kề trong đồ thị vô hướng đơn có ít nhất một cạnh, tính chất nào trong bốn tính chất đúng?
7. Một quan hệ có thể vừa phản xạ vừa phi phản xạ không? Xét riêng trường hợp tập nền rỗng.

**Gợi ý trả lời:**

1. `≤` phản xạ và phản đối xứng; không phi phản xạ và không đối xứng.
2. `<` phi phản xạ và phản đối xứng; không phản xạ và không đối xứng. Tính phản đối xứng đúng vì không có hai số nào thỏa đồng thời `a < b` và `b < a`.
3. Có đối xứng vì cả hai chiều đều có mặt; không phản đối xứng vì `1 ≠ 2` nhưng cả `(1,2)` và `(2,1)` đều thuộc `R`.
4. Đối xứng và phản đối xứng đúng rỗng vì không có cặp nào vi phạm điều kiện; phản xạ sai vì thiếu các cặp `(a,a)` khi miền không rỗng.
5. Không. Phản đối xứng chỉ yêu cầu nếu cả `aRb` và `bRa` cùng đúng thì `a=b`. Một chiều đơn lẻ vẫn có thể tồn tại.
6. Quan hệ kề là phi phản xạ và đối xứng. Nó không phản xạ; nếu có cạnh giữa hai đỉnh khác nhau thì không phản đối xứng.
7. Nếu tập nền không rỗng thì không thể; nếu tập nền rỗng thì cả hai đều đúng một cách rỗng.

## Kết luận

Phản xạ yêu cầu mọi phần tử liên hệ với chính nó; phi phản xạ cấm mọi cặp đường chéo; đối xứng yêu cầu mỗi cặp có chiều đảo; phản đối xứng yêu cầu hai chiều cùng đúng chỉ khi hai phần tử bằng nhau. Phản đối xứng không phải là phủ định của đối xứng, và một quan hệ có thể đồng thời mang cả hai tính chất. Khi phân tích quan hệ, hãy xác định miền, áp dụng đúng định nghĩa với lượng từ, dùng phản ví dụ để bác bỏ và kết hợp các tính chất để nhận diện quan hệ tương đương hoặc quan hệ thứ tự. Những công cụ này giúp mô hình hóa dữ liệu và lập luận về cấu trúc toán học trong khoa học máy tính.
