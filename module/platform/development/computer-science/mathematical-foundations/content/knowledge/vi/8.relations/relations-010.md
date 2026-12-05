# Quan hệ đạt tới trong mô hình chuyển trạng thái

Trong module **Computer Science Mathematical Foundations**, quan hệ giúp mô tả cách các trạng thái hoặc đối tượng liên hệ với nhau. Với một hệ thống thay đổi theo thời gian, ta thường biết một trạng thái có thể chuyển trực tiếp sang trạng thái nào. Tuy nhiên, nhiều câu hỏi quan trọng cần xét nhiều bước liên tiếp: từ trạng thái hiện tại có thể đi đến trạng thái đích hay không, trạng thái nào có thể xuất hiện sau một chuỗi thao tác, hoặc một trạng thái lỗi có thể xảy ra từ trạng thái khởi đầu không. **Quan hệ đạt tới** mô tả chính xác khả năng đi từ trạng thái này đến trạng thái khác qua không hoặc nhiều chuyển tiếp.

## 1. Mô hình chuyển trạng thái

Một mô hình chuyển trạng thái cơ bản gồm:

- `S`: tập hợp các trạng thái có thể có của hệ thống.
- `T ⊆ S × S`: quan hệ chuyển trạng thái một bước.
- `S₀ ⊆ S`: tập trạng thái khởi đầu, nếu bài toán có quy định trạng thái bắt đầu.

Nếu `(s, t) ∈ T`, ta viết `s → t` và đọc là “hệ thống có thể chuyển trực tiếp từ trạng thái `s` sang trạng thái `t`”.

Quan hệ `T` không nhất thiết là hàm. Một trạng thái có thể có nhiều trạng thái kế tiếp (hệ không tất định), chỉ có một trạng thái kế tiếp, hoặc không có trạng thái kế tiếp nào. Trạng thái không có chuyển tiếp ra được gọi là trạng thái kết thúc hoặc trạng thái cụt, tùy ngữ cảnh.

Ví dụ, xét quy trình xử lý đơn hàng:

```text
New → Reviewed
Reviewed → Approved
Reviewed → Rejected
Approved → Shipped
Rejected → Closed
Shipped → Closed
```

Tập trạng thái là `S = {New, Reviewed, Approved, Rejected, Shipped, Closed}`. Mỗi mũi tên biểu diễn một chuyển tiếp trực tiếp. Từ `New`, hệ thống không chuyển thẳng đến `Shipped`; cần đi qua `Reviewed` và `Approved`.

## 2. Đường đi và quan hệ đạt tới

**Đường đi độ dài `n`** từ trạng thái `s` đến trạng thái `t` là một dãy trạng thái:

```text
s₀, s₁, ..., sₙ
```

thỏa mãn `s₀ = s`, `sₙ = t` và `sᵢ → sᵢ₊₁` với mọi `i` từ `0` đến `n - 1`. Độ dài đường đi là số chuyển tiếp, tức `n`.

Ta nói `t` **đạt tới được** từ `s` nếu tồn tại một đường đi hữu hạn từ `s` đến `t`. Ký hiệu quan hệ đạt tới:

```text
s →* t
```

Ở đây cho phép đường đi có độ dài `0`. Vì vậy mỗi trạng thái đạt tới được từ chính nó:

```text
s →* s
```

Điều này không khẳng định hệ thống thực hiện một chuyển tiếp từ `s` về `s`; đó là đường đi rỗng, không có bước nào.

Đôi khi ta cần yêu cầu có ít nhất một chuyển tiếp. Khi đó dùng quan hệ đạt tới dương:

```text
s →+ t
```

`s →+ t` nghĩa là có một đường đi độ dài lớn hơn hoặc bằng `1`. Nếu có một vòng lặp bắt đầu và kết thúc tại `s`, thì `s →+ s` đúng; nếu không có vòng lặp như vậy, `s →+ s` sai dù `s →* s` luôn đúng.

## 3. Bao đóng phản xạ và bắc cầu

Quan hệ đạt tới được xây dựng từ quan hệ chuyển trạng thái một bước bằng cách cho phép ghép nhiều chuyển tiếp liên tiếp. Với `T` là quan hệ một bước trên `S`, ký hiệu:

```text
T⁰ = Id_S = {(s, s) | s ∈ S}
T* = ⋃_{n ≥ 0} Tⁿ
T+ = ⋃_{n ≥ 1} Tⁿ
```

`Id_S` là quan hệ đồng nhất trên `S`. `Tⁿ` mô tả các cặp trạng thái nối với nhau bằng đúng `n` chuyển tiếp. Do đó `T*` là **bao đóng phản xạ và bắc cầu** của `T`, còn `T+` là bao đóng bắc cầu với ít nhất một bước.

`T*` là quan hệ nhỏ nhất vừa phản xạ, vừa bắc cầu, đồng thời chứa `T`:

- **Phản xạ:** với mọi `s ∈ S`, `s T* s` vì có đường đi độ dài `0`.
- **Bắc cầu:** nếu `s T* t` và `t T* u`, ghép hai đường đi tại `t` để được `s T* u`.
- **Chứa chuyển tiếp ban đầu:** nếu `s T t`, đường đi một bước cho ta `s T* t`.

Ví dụ, nếu `A → B` và `B → C`, thì `A →* C`, dù không có chuyển tiếp trực tiếp `A → C`. Đây là khác biệt cốt lõi giữa quan hệ chuyển một bước và quan hệ đạt tới.

## 4. Ví dụ xác định các trạng thái đạt tới

Cho mô hình:

```text
S = {A, B, C, D}
T = {(A, B), (B, C), (B, D), (C, C)}
```

Các đường đi từ `A` gồm:

- Độ dài `0`: `A`.
- Độ dài `1`: `A → B`.
- Độ dài `2`: `A → B → C` và `A → B → D`.
- Từ `C` có thể tiếp tục ở `C` qua chuyển tiếp `C → C` bao nhiêu lần cũng được.

Vì vậy tập trạng thái đạt tới từ `A` là:

```text
Reach(A) = {A, B, C, D}
```

Một số nhận định:

| Nhận định | Đúng/Sai | Lý do |
|---|---|---|
| `A →* A` | Đúng | Đường đi độ dài 0 |
| `A →+ A` | Sai | Không có đường đi dương từ A quay về A |
| `A →* C` | Đúng | Có đường `A → B → C` |
| `C →* D` | Sai | Không có đường từ C đến D |
| `B →* D` | Đúng | Có chuyển tiếp trực tiếp `B → D` |

Để kiểm tra `s →* t`, ta không chỉ xem có cạnh trực tiếp hay không. Ta phải xét tất cả các chuỗi chuyển tiếp có thể dẫn từ `s` đến `t`.

## 5. Các tính chất của quan hệ đạt tới

### 5.1. Phản xạ và bắc cầu

Quan hệ đạt tới `T*` luôn phản xạ và bắc cầu theo định nghĩa. Vì thế nó là một **quan hệ tiền thứ tự** (preorder).

### 5.2. Không nhất thiết đối xứng

Quan hệ đạt tới nói chung không đối xứng. Nếu `s →* t`, không có nghĩa `t →* s`. Ví dụ trong quy trình đơn hàng, `New` có thể đạt tới `Shipped`, nhưng từ `Shipped` không thể quay lại `New`.

### 5.3. Không nhất thiết phản đối xứng

Quan hệ đạt tới cũng không nhất thiết phản đối xứng. Nếu có chu trình giữa hai trạng thái khác nhau, ta có thể vừa đạt từ `s` đến `t`, vừa đạt từ `t` về `s`, dù `s ≠ t`.

Ví dụ `A → B` và `B → A` cho ta `A →* B` và `B →* A`. Vì vậy không thể mặc định quan hệ đạt tới là quan hệ thứ tự bộ phận.

### 5.4. Quan hệ đạt tới hai chiều và thành phần liên thông mạnh

Định nghĩa quan hệ:

```text
s ~ t  ⇔  (s →* t và t →* s)
```

Quan hệ `~` là quan hệ tương đương:

- Phản xạ vì `s →* s`.
- Đối xứng vì điều kiện hai chiều không đổi khi hoán đổi `s` và `t`.
- Bắc cầu vì có thể ghép các đường đi theo cả hai chiều.

Các lớp tương đương của quan hệ này chính là **thành phần liên thông mạnh** (strongly connected components, SCC) trong đồ thị có hướng. Mọi trạng thái trong cùng một SCC đều đạt tới lẫn nhau. Khi co mỗi SCC thành một đỉnh, đồ thị thu được không còn chu trình có hướng giữa các đỉnh khác nhau.

## 6. Tập trạng thái đạt tới từ tập khởi đầu

Nếu hệ thống có tập trạng thái khởi đầu `S₀`, tập tất cả trạng thái có thể xuất hiện sau một số hữu hạn bước là:

```text
Reach(S₀) = {t ∈ S | tồn tại s₀ ∈ S₀ sao cho s₀ →* t}
```

Có thể xây dựng tập này theo từng lớp:

```text
R₀ = S₀
Rₖ₊₁ = Rₖ ∪ Post(Rₖ)
Reach(S₀) = ⋃_{k ≥ 0} Rₖ
```

`Post(X)` là tập các trạng thái có thể đạt trực tiếp từ ít nhất một trạng thái trong `X`:

```text
Post(X) = {t ∈ S | tồn tại s ∈ X sao cho s → t}
```

Ta bắt đầu từ trạng thái khởi đầu, thêm các trạng thái kế tiếp, rồi tiếp tục thêm trạng thái kế tiếp của những trạng thái vừa tìm được. Quá trình dừng khi không còn trạng thái mới.

Nếu `S` hữu hạn, quá trình này chắc chắn ổn định sau hữu hạn vòng cập nhật, vì mỗi vòng có thêm trạng thái mới hoặc không thêm gì; tổng số trạng thái mới không thể vượt quá `|S|`.

## 7. Tìm kiếm trạng thái đạt tới bằng BFS và DFS

Với đồ thị trạng thái hữu hạn được biểu diễn tường minh bằng danh sách kề, ta có thể dùng tìm kiếm theo chiều rộng (BFS) hoặc chiều sâu (DFS). Cả hai đều tìm được toàn bộ trạng thái đạt tới từ một trạng thái nguồn nếu đánh dấu các trạng thái đã thăm.

### 7.1. BFS

BFS dùng hàng đợi và duyệt theo số cạnh tính từ nguồn. Nó phù hợp khi cần tìm đường đi có ít chuyển tiếp nhất trong đồ thị không trọng số.

```text
BFS(G, source):
    visited = {source}
    queue = [source]
    parent[source] = NONE

    while queue không rỗng:
        s = queue.pop_front()
        for each t trong neighbors(s):
            if t không thuộc visited:
                visited.add(t)
                parent[t] = s
                queue.push_back(t)

    return visited, parent
```

`visited` là tập trạng thái đạt tới từ `source`. Mảng `parent` lưu trạng thái đi trước để có thể khôi phục một đường đi đến mỗi trạng thái đã tìm thấy.

### 7.2. DFS

DFS dùng ngăn xếp hoặc lời gọi đệ quy để đi sâu theo một nhánh trước khi quay lui. Nó phù hợp khi chỉ cần xác định khả năng đạt tới hoặc duyệt toàn bộ vùng trạng thái; thứ tự duyệt không bảo đảm tìm được đường đi ngắn nhất.

```text
DFS(G, source):
    visited = empty set
    stack = [source]

    while stack không rỗng:
        s = stack.pop()
        if s thuộc visited:
            continue
        visited.add(s)
        for each t trong neighbors(s):
            if t không thuộc visited:
                stack.push(t)

    return visited
```

### 7.3. Độ phức tạp

Với đồ thị hữu hạn được lưu bằng danh sách kề, BFS và DFS có thời gian:

```text
O(|S| + |T|)
```

Trong đó `|S|` là số trạng thái (đỉnh) và `|T|` là số chuyển tiếp (cạnh). Bộ nhớ phụ trợ thường là `O(|S|)` cho tập đã thăm, cấu trúc hàng đợi/ngăn xếp và thông tin cha. Nếu không gian trạng thái được sinh động thay vì lưu tường minh, chi phí còn phụ thuộc vào chi phí sinh trạng thái kế tiếp và số trạng thái thực sự được khám phá.

## 8. Chứng minh một trạng thái không thể đạt tới

Muốn chứng minh một trạng thái đích `bad` không đạt tới từ tập khởi đầu, có thể dùng **bất biến trạng thái**. Tìm một thuộc tính `I(s)` sao cho:

1. Mọi trạng thái khởi đầu đều thỏa `I`.
2. Nếu `I(s)` đúng và `s → t`, thì `I(t)` cũng đúng.
3. Mọi trạng thái thỏa `I` đều không phải trạng thái `bad`, hoặc riêng `bad` không thỏa `I`.

Khi đó mọi trạng thái đạt tới đều thỏa `I`, nên `bad` không đạt tới.

Ví dụ, một bộ điều khiển có biến `doorOpen` và `motorOn`. Nếu trạng thái ban đầu thỏa `¬doorOpen`, và mọi chuyển tiếp được thiết kế sao cho `motorOn ⇒ ¬doorOpen`, ta có thể dùng mệnh đề `motorOn ⇒ ¬doorOpen` làm bất biến an toàn. Nếu trạng thái nguy hiểm được định nghĩa là `motorOn ∧ doorOpen`, trạng thái nguy hiểm vi phạm bất biến nên không thể đạt tới từ trạng thái ban đầu, miễn là bước khởi tạo và mọi chuyển tiếp đều đã được chứng minh giữ bất biến.

Đây là cách lập luận thường dùng trong xác minh mô hình (model checking) và chứng minh thuộc tính an toàn (safety).

## 9. Đạt tới được không đồng nghĩa chắc chắn sẽ xảy ra

Phát biểu `s →* t` có ý nghĩa **tồn tại ít nhất một đường đi** từ `s` đến `t`. Nó không khẳng định mọi cách thực thi đều đi đến `t`.

Ví dụ, từ trạng thái `Reviewed`, hệ thống có hai lựa chọn: `Approved` hoặc `Rejected`. Nếu có đường đi đến `Approved`, ta nói `Approved` đạt tới được. Nhưng điều đó không có nghĩa mọi đơn hàng đều được duyệt; một đường đi khác có thể đi đến `Rejected`.

Cần phân biệt:

- **Có thể đạt tới:** tồn tại một đường đi đưa hệ thống đến trạng thái đích.
- **Bắt buộc cuối cùng đạt tới:** mọi đường thực thi được xét đều phải đi đến trạng thái đích theo điều kiện công bằng hoặc giả thiết bổ sung của mô hình.

Thuộc tính thứ hai mạnh hơn và cần một cách đặc tả riêng. Không thể suy ra nó chỉ từ việc tìm được một đường đi.

## 10. Mô hình chuyển trạng thái có nhãn

Trong một hệ thống thực tế, chuyển tiếp có thể gắn với hành động hoặc sự kiện. Khi đó dùng quan hệ chuyển có nhãn:

```text
s ──a──> t
```

Ý nghĩa là hệ thống chuyển từ `s` sang `t` khi thực hiện hành động `a`. Một mô hình chuyển trạng thái có nhãn thường có dạng `S`, tập nhãn hành động `Act` và quan hệ chuyển `→ ⊆ S × Act × S`.

Đường đi có nhãn ghi lại cả trạng thái lẫn hành động. Nếu chỉ quan tâm trạng thái nào đạt tới được, ta có thể bỏ qua nhãn và xét các cặp trạng thái có ít nhất một hành động chuyển tiếp. Nếu bài toán yêu cầu một chuỗi hành động cụ thể, phải giữ nhãn trong điều kiện của đường đi.

Ví dụ trong giao thức mạng, trạng thái có thể là `Disconnected`, `Connecting`, `Connected`; nhãn hành động có thể là `connect`, `accept` hoặc `timeout`. Quan hệ đạt tới cho biết những trạng thái nào có thể xuất hiện qua các sự kiện được mô hình hóa.

## 11. Ứng dụng trong khoa học máy tính

**Xác minh giao thức và máy trạng thái.** Ta kiểm tra từ trạng thái khởi đầu có thể đạt đến trạng thái lỗi hay không. Nếu không, một thuộc tính an toàn có thể được bảo đảm bằng tìm kiếm đầy đủ hoặc bằng bất biến.

**Phân tích chương trình.** Mỗi trạng thái có thể biểu diễn giá trị biến và vị trí thực thi. Quan hệ một bước mô tả một lệnh hoặc một bước thực thi; quan hệ đạt tới mô tả trạng thái có thể xuất hiện sau nhiều lệnh.

**Phân tích phụ thuộc và đồ thị.** Trong đồ thị có hướng, quan hệ đạt tới cho biết có đường đi từ đỉnh này đến đỉnh kia. Nó được dùng để phân tích phụ thuộc, tổ tiên/hậu duệ, khả năng truy cập và cấu trúc thành phần liên thông mạnh.

**Kiểm tra trạng thái kết thúc.** Một trạng thái kết thúc đạt tới được từ trạng thái khởi đầu nếu tồn tại một đường thực thi hữu hạn đi đến nó. Để chứng minh mọi thực thi đều kết thúc, cần phân tích thêm chu trình, tính công bằng hoặc một hàm giảm; chỉ có đường đi đến trạng thái kết thúc là chưa đủ.

## 12. Những lỗi thường gặp

1. **Nhầm một bước với nhiều bước:** `s → t` chỉ nói có chuyển tiếp trực tiếp; `s →* t` cho phép chuỗi chuyển tiếp.
2. **Quên đường đi độ dài 0:** theo quy ước `→*`, mỗi trạng thái đạt tới chính nó.
3. **Dùng `→*` khi cần ít nhất một bước:** nếu yêu cầu phải có chuyển tiếp thực sự, dùng `→+`.
4. **Cho rằng đạt tới có tính đối xứng:** đường đi có hướng thường không thể đảo ngược.
5. **Cho rằng có đường đi nghĩa là mọi lần chạy đều đi qua đó:** đạt tới là mệnh đề tồn tại về một đường đi.
6. **Bỏ qua chu trình:** chu trình có thể làm hai trạng thái khác nhau đạt tới lẫn nhau, nên quan hệ đạt tới không nhất thiết phản đối xứng.
7. **Dừng BFS/DFS quá sớm:** nếu mục tiêu là liệt kê toàn bộ trạng thái đạt tới, phải tiếp tục cho đến khi cấu trúc chờ rỗng.
8. **Không đánh dấu trạng thái đã thăm:** đồ thị có chu trình có thể khiến thuật toán lặp vô hạn hoặc xử lý cùng trạng thái nhiều lần.
9. **Áp dụng độ phức tạp đồ thị tường minh cho mô hình ẩn:** nếu không gian trạng thái được sinh động, cần tính cả chi phí sinh trạng thái và kích thước không gian có thể rất lớn.

## 13. Quy trình phân tích quan hệ đạt tới

Khi giải một bài toán, hãy lần lượt:

1. Xác định tập trạng thái `S` và ý nghĩa của từng trạng thái.
2. Liệt kê hoặc mô tả chính xác quan hệ chuyển một bước `T`.
3. Xác định có cho phép đường đi độ dài `0` hay cần ít nhất một bước.
4. Viết điều kiện đạt tới bằng một dãy trạng thái hoặc bằng bao đóng `T*`/`T+`.
5. Nếu cần liệt kê trạng thái đạt tới, chọn BFS hoặc DFS và đánh dấu trạng thái đã thăm.
6. Nếu cần chứng minh không đạt tới, tìm bất biến được khởi tạo đúng và được bảo toàn qua mọi chuyển tiếp.
7. Phân biệt câu hỏi “có một đường đi” với “mọi đường thực thi đều phải đi đến”.

## 14. Tự kiểm tra

1. Nếu `s → t` và `t → u`, ta có thể kết luận gì? Đáp án: `s →* u`, vì ghép hai chuyển tiếp thành một đường đi dài hai bước.
2. Vì sao `s →* s` luôn đúng? Vì quan hệ đạt tới cho phép đường đi độ dài `0`.
3. Khi nào `s →+ s` đúng? Khi tồn tại một đường đi có ít nhất một chuyển tiếp quay từ `s` về `s`.
4. Quan hệ đạt tới `T*` có những tính chất nào luôn đúng? Đáp án: phản xạ và bắc cầu.
5. Hai trạng thái đạt tới lẫn nhau tạo thành quan hệ gì? Đáp án: quan hệ tương đương; các lớp tương đương là thành phần liên thông mạnh.
6. BFS và DFS khác nhau thế nào khi tìm đường? BFS tìm đường ít cạnh nhất trong đồ thị không trọng số; DFS không bảo đảm đường ngắn nhất.
7. Nếu tìm thấy một đường đến trạng thái lỗi, điều đó chứng minh điều gì? Trạng thái lỗi có thể đạt tới; chưa nói rằng mọi lần thực thi đều đến trạng thái đó.
8. Muốn chứng minh trạng thái lỗi không đạt tới, có thể dùng cách nào? Đáp án: tìm bất biến đúng ở trạng thái đầu, được bảo toàn qua mọi chuyển tiếp và loại trừ trạng thái lỗi.

Quan hệ đạt tới mở rộng quan hệ chuyển một bước thành khả năng đi qua một chuỗi hữu hạn các trạng thái. Hãy phân biệt rõ `T` với `T*`, đường đi rỗng với đường đi dương, và khả năng tồn tại với tính bắt buộc. Những phân biệt này là nền tảng để phân tích đồ thị, xác minh giao thức và chứng minh tính an toàn của chương trình.
