# Phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất

Trong module **Computer Science Mathematical Foundations**, quan hệ thứ tự giúp so sánh các đối tượng theo một tiêu chí. Với thứ tự toàn phần, mọi cặp phần tử đều so sánh được; nhưng trong nhiều mô hình khoa học máy tính, có những đối tượng không thể so sánh trực tiếp. Khi đó ta dùng **thứ tự bộ phận** và cần phân biệt bốn khái niệm: phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất. Chúng giúp xác định các phần tử không còn phần tử nào tốt hơn theo một hướng, cũng như những phần tử đứng dưới hoặc trên toàn bộ tập đang xét.

## 1. Tập có thứ tự bộ phận

Một **quan hệ thứ tự bộ phận** `≤` trên tập `P` là quan hệ thỏa mãn ba tính chất:

- **Phản xạ:** với mọi `x ∈ P`, `x ≤ x`.
- **Phản đối xứng:** nếu `x ≤ y` và `y ≤ x` thì `x = y`.
- **Bắc cầu:** nếu `x ≤ y` và `y ≤ z` thì `x ≤ z`.

Tập `P` cùng quan hệ `≤` được gọi là **tập có thứ tự bộ phận** (partially ordered set, viết tắt là poset).

Hai phần tử `x` và `y` được gọi là **so sánh được** nếu `x ≤ y` hoặc `y ≤ x`. Nếu cả hai điều kiện đều sai thì chúng không so sánh được. Thứ tự bộ phận không yêu cầu mọi cặp phần tử đều so sánh được.

Ví dụ, trên tập các tập con của `U`, quan hệ bao hàm `⊆` là thứ tự bộ phận. Hai tập `{a}` và `{b}` không so sánh được vì không tập nào là tập con của tập kia.

Ta viết `x < y` khi `x ≤ y` và `x ≠ y`. Đây là quan hệ thứ tự nghiêm ngặt tương ứng, dùng để định nghĩa phần tử tối tiểu và tối đại.

## 2. Phần tử tối tiểu và phần tử nhỏ nhất

Hai khái niệm này có vẻ gần nhau nhưng khác nhau ở phạm vi so sánh.

### 2.1. Phần tử tối tiểu (minimal element)

Phần tử `m ∈ P` là **tối tiểu** nếu không có phần tử nào khác trong `P` nhỏ hơn nó:

```text
m là tối tiểu
⇔ không tồn tại x ∈ P sao cho x < m
```

Điều kiện chỉ nói rằng không có phần tử nào nằm thực sự bên dưới `m`. Nó không yêu cầu `m` phải so sánh được với mọi phần tử khác. Vì vậy một poset có thể có nhiều phần tử tối tiểu.

### 2.2. Phần tử nhỏ nhất (least element)

Phần tử `l ∈ P` là **nhỏ nhất** nếu nó nhỏ hơn hoặc bằng mọi phần tử trong `P`:

```text
l là nhỏ nhất
⇔ ∀x ∈ P, l ≤ x
```

Phần tử nhỏ nhất phải so sánh được với tất cả phần tử còn lại và đứng dưới tất cả chúng. Nếu phần tử nhỏ nhất tồn tại thì nó là phần tử tối tiểu duy nhất.

### 2.3. Quan hệ giữa hai khái niệm

Mọi phần tử nhỏ nhất đều tối tiểu, nhưng một phần tử tối tiểu chưa chắc là nhỏ nhất.

Ví dụ, xét `P = {{a}, {b}, {a, b}}` với thứ tự bao hàm `⊆`:

```text
        {a, b}
        /    \
      {a}    {b}
```

`{a}` và `{b}` đều tối tiểu vì không có tập nào khác trong `P` nằm dưới chúng. Tuy nhiên, không có phần tử nhỏ nhất: `{a}` không là tập con của `{b}`, và `{b}` không là tập con của `{a}`. Tập `{a, b}` là phần tử lớn nhất của poset này.

Điểm cần nhớ: **tối tiểu** là không có phần tử nào nhỏ hơn; **nhỏ nhất** là nhỏ hơn tất cả phần tử.

## 3. Phần tử tối đại và phần tử lớn nhất

Phía trên của thứ tự có hai khái niệm đối xứng với phần tối tiểu và nhỏ nhất.

### 3.1. Phần tử tối đại (maximal element)

Phần tử `M ∈ P` là **tối đại** nếu không có phần tử nào khác trong `P` lớn hơn nó:

```text
M là tối đại
⇔ không tồn tại x ∈ P sao cho M < x
```

Phần tử tối đại không nhất thiết lớn hơn mọi phần tử khác. Nó chỉ không có phần tử nào nằm thực sự phía trên trong poset.

### 3.2. Phần tử lớn nhất (greatest element)

Phần tử `g ∈ P` là **lớn nhất** nếu mọi phần tử trong `P` đều nhỏ hơn hoặc bằng nó:

```text
g là lớn nhất
⇔ ∀x ∈ P, x ≤ g
```

Nếu phần tử lớn nhất tồn tại thì nó là phần tử tối đại duy nhất.

### 3.3. Quan hệ giữa hai khái niệm

Mọi phần tử lớn nhất đều tối đại, nhưng một phần tử tối đại chưa chắc là lớn nhất. Một poset có thể có nhiều phần tử tối đại.

Ví dụ, lấy `P = {{a}, {b}}` với quan hệ bao hàm. Hai tập không so sánh được. Mỗi tập đều tối tiểu vì không có phần tử nào khác nhỏ hơn nó; đồng thời mỗi tập đều tối đại vì không có phần tử nào khác lớn hơn nó. Poset này không có phần tử nhỏ nhất và cũng không có phần tử lớn nhất.

## 4. Ví dụ với quan hệ chia hết

Xét tập:

```text
P = {2, 3, 6, 12}
```

Ta định nghĩa `a ≤ b` khi và chỉ khi `a` là ước của `b` (ký hiệu `a | b`), tức tồn tại số nguyên `k` sao cho `b = ak`. Quan hệ chia hết là thứ tự bộ phận trên các số nguyên dương.

Ta có:

- `2 | 6` và `2 | 12`.
- `3 | 6` và `3 | 12`.
- `6 | 12`.
- `2` và `3` không chia hết cho nhau, nên không so sánh được.

Sơ đồ Hasse:

```text
       12
        |
        6
       / \
      2   3
```

Trong poset này:

| Phần tử | Tối tiểu? | Tối đại? | Nhỏ nhất? | Lớn nhất? |
|---|---:|---:|---:|---:|
| `2` | Có | Không | Không | Không |
| `3` | Có | Không | Không | Không |
| `6` | Không | Không | Không | Không |
| `12` | Không | Có | Không | Có |

`2` và `3` là hai phần tử tối tiểu. Không có phần tử nhỏ nhất vì không phần tử nào trong tập chia hết tất cả phần tử còn lại. `12` là phần tử lớn nhất vì mọi phần tử trong `P` đều chia hết `12`; do đó `12` cũng là phần tử tối đại duy nhất.

Ví dụ này thể hiện rõ rằng một poset có thể có nhiều phần tử tối tiểu nhưng vẫn có một phần tử lớn nhất.

## 5. Bảng so sánh bốn khái niệm

| Khái niệm | Điều kiện | Có thể có nhiều? |
|---|---|---:|
| Tối tiểu | Không có phần tử khác nhỏ hơn nó | Có |
| Nhỏ nhất | Nhỏ hơn hoặc bằng mọi phần tử | Không, nếu tồn tại |
| Tối đại | Không có phần tử khác lớn hơn nó | Có |
| Lớn nhất | Lớn hơn hoặc bằng mọi phần tử | Không, nếu tồn tại |

Ta có thể ghi nhớ theo hai câu hỏi:

- **Tối tiểu/tối đại:** có phần tử nào nằm ngay theo hướng nhỏ hơn/lớn hơn không? Không có thì phần tử đang xét là cực trị theo nghĩa cục bộ.
- **Nhỏ nhất/lớn nhất:** phần tử đang xét có so sánh theo đúng hướng với tất cả phần tử hay không? Có thì đó là cực trị toàn cục.

## 6. Tính duy nhất và sự tồn tại

### 6.1. Phần tử nhỏ nhất và lớn nhất là duy nhất

Giả sử `l₁` và `l₂` đều là phần tử nhỏ nhất. Vì `l₁` nhỏ nhất nên `l₁ ≤ l₂`. Vì `l₂` nhỏ nhất nên `l₂ ≤ l₁`. Từ tính phản đối xứng, suy ra `l₁ = l₂`.

Vì vậy, một poset có nhiều nhất một phần tử nhỏ nhất. Lập luận tương tự cho thấy nó có nhiều nhất một phần tử lớn nhất.

### 6.2. Tối tiểu và tối đại có thể không duy nhất

Trong ví dụ chia hết, cả `2` và `3` đều tối tiểu. Trong ví dụ hai tập đơn `{a}` và `{b}`, cả hai phần tử đều vừa tối tiểu vừa tối đại. Vì vậy không có tính duy nhất cho phần tử tối tiểu hoặc tối đại.

### 6.3. Poset hữu hạn không rỗng luôn có phần tử tối tiểu và tối đại

Trong một poset hữu hạn không rỗng, bắt đầu từ một phần tử bất kỳ. Nếu nó chưa tối tiểu, chọn một phần tử nhỏ hơn. Tiếp tục như vậy. Vì tập chỉ có hữu hạn phần tử và quan hệ `<` không thể tạo chu trình, quá trình phải dừng tại một phần tử không còn phần tử nhỏ hơn; đó là phần tử tối tiểu. Lập luận đối xứng cho phần tử tối đại.

Điều này **không** bảo đảm có phần tử nhỏ nhất hoặc lớn nhất. Ví dụ `{{a}, {b}}` là poset hữu hạn không rỗng nhưng không có cả hai.

### 6.4. Poset vô hạn có thể không có phần tử tối tiểu hoặc tối đại

Xét tập số nguyên `ℤ` với thứ tự thông thường `≤`. Với mọi số nguyên `n`, số `n - 1` nhỏ hơn `n`, nên không có phần tử tối tiểu. Tương tự, với mọi `n`, số `n + 1` lớn hơn `n`, nên không có phần tử tối đại. Poset này cũng không có phần tử nhỏ nhất hoặc lớn nhất.

Ngược lại, `ℕ = {0, 1, 2, ...}` với thứ tự thông thường có phần tử nhỏ nhất `0` nhưng không có phần tử lớn nhất.

## 7. Thứ tự toàn phần và thứ tự bộ phận

Trong **thứ tự toàn phần**, mọi cặp phần tử đều so sánh được. Nếu một tập con hữu hạn và không rỗng của thứ tự toàn phần được xét, nó luôn có phần tử nhỏ nhất và phần tử lớn nhất. Khi đó các phần tử tối tiểu và tối đại lần lượt trùng với phần tử nhỏ nhất và lớn nhất.

Trong **thứ tự bộ phận**, có thể có các phần tử không so sánh được. Vì vậy:

- Có thể có nhiều phần tử tối tiểu và nhiều phần tử tối đại.
- Có thể không có phần tử nhỏ nhất hoặc lớn nhất.
- Một phần tử tối tiểu không nhất thiết nhỏ hơn các phần tử tối tiểu khác.

Ví dụ, trên tập các chuỗi bit độ dài `2`, xét thứ tự theo từng vị trí: `x ≤ y` nếu mọi bit của `x` đều nhỏ hơn hoặc bằng bit tương ứng của `y` (với `0 < 1`). Ta có `00` nhỏ nhất và `11` lớn nhất, nhưng `01` và `10` không so sánh được. Nếu chỉ xét tập con `{01, 10}`, cả hai đều tối tiểu và tối đại, nhưng không có nhỏ nhất hoặc lớn nhất.

## 8. Xét phần tử trong một tập con

Đôi khi ta có poset nền `(P, ≤)` nhưng chỉ quan tâm một tập con `A ⊆ P`. Khi đó cần xét thứ tự **hạn chế** trên `A`: hai phần tử chỉ được so sánh với các phần tử đang thuộc `A`.

Phần tử `a ∈ A` là tối tiểu trong `A` nếu không tồn tại `x ∈ A` sao cho `x < a`. Phần tử nhỏ nhất trong `A` phải thỏa `a ≤ x` với mọi `x ∈ A`.

Việc chỉ xét các phần tử trong `A` rất quan trọng. Một phần tử có thể không tối tiểu trong toàn bộ `P` nhưng trở thành tối tiểu trong tập con `A` nếu mọi phần tử nằm dưới nó đều bị loại khỏi `A`.

Ví dụ, trên các số nguyên dương với quan hệ chia hết, `6` không tối tiểu trong toàn bộ tập vì `2 | 6` và `3 | 6`. Nhưng trong tập con `A = {6, 10, 15}`, cả ba phần tử đều tối tiểu theo quan hệ chia hết, vì không phần tử nào trong `A` chia hết một phần tử khác theo chiều nhỏ hơn.

## 9. Biểu diễn bằng sơ đồ Hasse

Sơ đồ Hasse là cách trực quan hóa một poset hữu hạn:

- Mỗi phần tử được biểu diễn bằng một đỉnh.
- Nếu `x < y`, đỉnh `y` được đặt cao hơn `x`.
- Chỉ vẽ cạnh khi `y` **phủ** `x`: `x < y` và không có `z` sao cho `x < z < y`.
- Không vẽ vòng lặp phản xạ và không vẽ các cạnh suy ra từ tính bắc cầu.

Trong sơ đồ Hasse:

- Phần tử tối tiểu là đỉnh không có cạnh đi xuống.
- Phần tử tối đại là đỉnh không có cạnh đi lên.
- Phần tử nhỏ nhất, nếu có, nằm dưới mọi đỉnh khác theo đường đi đi lên.
- Phần tử lớn nhất, nếu có, nằm trên mọi đỉnh khác theo đường đi đi xuống.

Cần chú ý: một đỉnh nằm thấp nhất trên trang vẽ chưa chắc là phần tử nhỏ nhất nếu có đỉnh khác không nối với nó. Vị trí hình học chỉ hỗ trợ quan sát quan hệ; điều quyết định là các đường đi trong sơ đồ.

## 10. Tìm các phần tử cực trị trong một poset hữu hạn

Nếu poset được cho bằng tập hữu hạn `A` và phép kiểm tra quan hệ `≤`, ta có thể tìm các phần tử tối tiểu và tối đại bằng cách kiểm tra từng cặp.

```text
minimal = empty set
maximal = empty set

for each x in A:
    hasSmaller = false
    hasLarger = false

    for each y in A:
        if y != x and y <= x:
            hasSmaller = true
        if y != x and x <= y:
            hasLarger = true

    if not hasSmaller:
        minimal.add(x)
    if not hasLarger:
        maximal.add(x)
```

Với `n = |A|`, thuật toán thực hiện `O(n²)` phép kiểm tra quan hệ. Sau khi có các phần tử tối tiểu, để kiểm tra phần tử nhỏ nhất, ta kiểm tra xem có một `l` trong `A` thỏa `l ≤ x` với mọi `x ∈ A` hay không. Tương tự, phần tử lớn nhất phải thỏa `x ≤ g` với mọi `x ∈ A`.

Nếu quan hệ được biểu diễn bằng đồ thị có hướng của các cặp so sánh hoặc bằng sơ đồ Hasse, có thể khai thác cấu trúc đồ thị để tìm các đỉnh không có tiền nhiệm hoặc không có hậu nhiệm theo chiều thích hợp.

## 11. Ứng dụng trong khoa học máy tính

**Lập lịch phụ thuộc.** Các công việc có quan hệ “phải hoàn thành trước” tạo thành một thứ tự bộ phận. Một công việc tối tiểu trong tập công việc còn lại không có công việc tiền nhiệm nào chưa hoàn thành; nó có thể được chọn để thực hiện tiếp. Có thể có nhiều công việc tối tiểu cùng lúc, tương ứng với các công việc độc lập có thể chạy song song.

**Tối ưu đa mục tiêu.** Với các phương án được so sánh theo nhiều tiêu chí, ta có thể dùng thứ tự thành phần. Một phương án tối tiểu là phương án không bị phương án khác trội hơn ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí; đó là một dạng nghiệm Pareto không bị trội. Có thể tồn tại nhiều phương án tối tiểu và không có một phương án nhỏ nhất duy nhất.

**Phân quyền.** Các tập quyền được so sánh bằng quan hệ bao hàm. Một tập quyền tối tiểu trong một tập phương án có thể là phương án không còn tập quyền nào nhỏ hơn trong tập đang xét; một tập quyền nhỏ nhất phải là tập con của tất cả phương án khác. Hai điều kiện này khác nhau nếu các phương án không so sánh được.

**Phân tích phiên bản và cấu hình.** Một phiên bản có thể chứa các tính năng của phiên bản khác, tạo quan hệ bao hàm. Các cấu hình tối đại là cấu hình không có cấu hình nào trong tập xét chứa thêm tính năng theo quan hệ đã chọn; chúng không nhất thiết là một cấu hình lớn nhất duy nhất.

## 12. Những lỗi thường gặp

1. **Đồng nhất tối tiểu với nhỏ nhất:** tối tiểu chỉ yêu cầu không có phần tử nhỏ hơn; nhỏ nhất phải nhỏ hơn mọi phần tử.
2. **Đồng nhất tối đại với lớn nhất:** tối đại không có phần tử lớn hơn; lớn nhất phải lớn hơn mọi phần tử.
3. **Cho rằng phần tử tối tiểu duy nhất luôn tồn tại:** poset hữu hạn có ít nhất một phần tử tối tiểu, nhưng poset vô hạn có thể không có.
4. **Cho rằng poset hữu hạn luôn có nhỏ nhất và lớn nhất:** điều này chỉ được bảo đảm với thứ tự toàn phần hữu hạn không rỗng, không đúng với mọi poset.
5. **So sánh với phần tử ngoài tập con đang xét:** khi tìm cực trị của `A`, chỉ xét quan hệ giữa các phần tử thuộc `A`.
6. **Đọc sơ đồ Hasse theo vị trí hình học:** một đỉnh thấp nhất trên trang chưa chắc là phần tử nhỏ nhất nếu không nằm dưới mọi đỉnh theo quan hệ.
7. **Coi các phần tử không so sánh được là bằng nhau:** không so sánh được không có nghĩa là bằng nhau; chúng vẫn có thể là hai phần tử khác nhau.

## 13. Tự kiểm tra

1. Điều kiện để `m` là phần tử tối tiểu là gì? Đáp án: không tồn tại `x` khác `m` trong tập đang xét sao cho `x < m`.
2. Điều kiện để `l` là phần tử nhỏ nhất là gì? Đáp án: `l ≤ x` với mọi phần tử `x` trong tập.
3. Mọi phần tử nhỏ nhất có phải tối tiểu không? Có; nếu có phần tử nhỏ hơn nó thì mâu thuẫn với tính nhỏ nhất.
4. Mọi phần tử tối tiểu có phải nhỏ nhất không? Không; ví dụ `{a}` và `{b}` trong poset các tập con không so sánh được.
5. Một poset có thể có nhiều phần tử tối đại không? Có; tính tối đại không yêu cầu lớn hơn mọi phần tử khác.
6. Một poset có thể có hai phần tử lớn nhất khác nhau không? Không; tính phản đối xứng bảo đảm phần tử lớn nhất nếu tồn tại là duy nhất.
7. Poset hữu hạn không rỗng có bảo đảm phần tử tối tiểu không? Có, nhưng không nhất thiết có phần tử nhỏ nhất.
8. Trong tập số nguyên `ℤ` với thứ tự thông thường, có phần tử tối tiểu hoặc tối đại không? Không; luôn có số nguyên nhỏ hơn và lớn hơn mỗi số nguyên đã chọn.

Phân biệt bốn khái niệm bằng cách kiểm tra đúng phạm vi của điều kiện: tối tiểu và tối đại chỉ loại trừ phần tử nằm thấp hơn hoặc cao hơn; nhỏ nhất và lớn nhất phải so sánh được theo đúng hướng với toàn bộ tập. Sự phân biệt này đặc biệt hữu ích khi dữ liệu có nhiều tiêu chí và quan hệ so sánh chỉ là thứ tự bộ phận.
