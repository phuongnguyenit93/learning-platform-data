# Khấu hao cho cây splay và cấu trúc cập nhật lười ở mức định hướng

Cây splay (*splay tree*) là cây tìm kiếm nhị phân tự điều chỉnh: sau khi truy cập một nút, thuật toán xoay cây để đưa nút đó lên gốc. Một lần truy cập riêng lẻ có thể đi qua và xoay `Θ(n)` nút, nhưng phân tích khấu hao cho thấy một chuỗi `m` thao tác trên cây có kích thước tối đa `n` có tổng chi phí `O(m log n)` trong mô hình chuẩn. Kết quả này được chứng minh bằng phương pháp thế năng, với thế năng đo tổng logarit kích thước cây con.

Cấu trúc cập nhật lười (*lazy update*) dùng một ý tưởng khác: ghi nhận công việc cần làm rồi trì hoãn việc lan truyền hoặc xử lý đến khi thật sự cần. Ví dụ điển hình là lazy propagation trong segment tree và xóa lười trong hàng đợi ưu tiên. Việc trì hoãn có thể giảm số thao tác lặp lại, nhưng tự nó không chứng minh được chi phí khấu hao thấp. Ta vẫn phải xác định công việc được hoãn, thời điểm phải trả chi phí và một đại lượng có thể dùng để chặn tổng công việc.

Bài học này giới thiệu hai hướng tiếp cận ở mức định hướng: phân tích khấu hao của cây splay bằng hàm thế năng và cách đánh giá cấu trúc cập nhật lười bằng việc theo dõi trạng thái công việc còn treo. Mục tiêu là phân biệt rõ thời gian worst-case của một thao tác, chi phí khấu hao trên chuỗi thao tác và chi phí của việc dời công việc sang thời điểm sau.

## 1. Nhắc lại: chi phí khấu hao khác thời gian trung bình

Giả sử một cấu trúc dữ liệu nhận chuỗi thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi `c_i` là chi phí thực tế của thao tác thứ `i`. Tổng chi phí của chuỗi là:

\[
T(\sigma)=\sum_{i=1}^{m}c_i.
\]

Phân tích worst-case riêng lẻ tìm cận lớn nhất của một thao tác. Phân tích khấu hao tìm cận cho tổng chi phí của mọi chuỗi thao tác hợp lệ, rồi chia cho số thao tác để nhận chi phí khấu hao trên mỗi thao tác.

| Loại phân tích | Câu hỏi | Có cần giả định xác suất? |
|---|---|---|
| Worst-case | Một thao tác có thể tốn tối đa bao nhiêu? | Không |
| Average-case | Chi phí kỳ vọng theo phân phối đầu vào là bao nhiêu? | Có |
| Amortized | Tổng chi phí của mọi chuỗi thao tác dài `m` bị chặn thế nào? | Không |

Vì vậy, cây splay có thể có một lần truy cập tốn `Θ(n)` mà vẫn có chi phí khấu hao `O(log n)` cho mỗi thao tác. Kết luận khấu hao không nói rằng mọi lần truy cập đều nhanh; nó nói những thao tác đắt phải được bù bởi thay đổi trạng thái của cấu trúc trong toàn chuỗi.

## 2. Cây splay là gì?

Cây splay là cây tìm kiếm nhị phân (*binary search tree*, BST). Với mỗi nút `x`:

- Mọi khóa trong cây con trái nhỏ hơn khóa của `x`.
- Mọi khóa trong cây con phải lớn hơn khóa của `x`.
- Mỗi nút có thể có con trái, con phải và con trỏ cha.

Khác với AVL hoặc red-black tree, cây splay không lưu chiều cao hay màu để duy trì cân bằng nghiêm ngặt. Sau một thao tác truy cập, nó thực hiện một chuỗi phép xoay (*rotation*) để đưa nút được truy cập lên gốc. Việc tự điều chỉnh này khiến các nút được truy cập gần đây thường nằm gần gốc hơn trong những lần truy cập tiếp theo.

### 2.1. Phép xoay trái và xoay phải

Xoay phải tại nút `z` đưa con trái `x` của `z` lên vị trí của `z`; cây con phải của `x` trở thành cây con trái của `z`.

```text
        z                 x
       / \               / \
      x   C     ->      A   z
     / \                   / \
    A   B                 B   C
```

Xoay trái là phép đối xứng: đưa con phải lên trên và giữ nguyên thứ tự khóa của BST.

Mỗi phép xoay chỉ thay đổi một số hằng con trỏ, nên có chi phí `Θ(1)` trong mô hình RAM. Tuy nhiên, số phép xoay trong một lần splay có thể tỷ lệ với chiều cao cây, tối đa `Θ(n)`.

## 3. Ba trường hợp splay

Để đưa nút `x` lên gốc, thuật toán xem vị trí của `x`, cha `p` và ông `g`.

### 3.1. Zig: cha là gốc

Nếu `p` là gốc, thực hiện một phép xoay giữa `x` và `p`:

- `x` là con trái của `p`: xoay phải tại `p`.
- `x` là con phải của `p`: xoay trái tại `p`.

Sau một phép xoay, `x` trở thành gốc và quá trình kết thúc.

### 3.2. Zig-zig: cùng hướng

Nếu `x` và `p` cùng là con trái hoặc cùng là con phải:

- Trường hợp trái-trái: xoay phải tại `g`, sau đó xoay phải tại `p`.
- Trường hợp phải-phải: xoay trái tại `g`, sau đó xoay trái tại `p`.

Hai phép xoay cùng hướng đưa `x` lên cao hai mức.

### 3.3. Zig-zag: khác hướng

Nếu `x` và `p` nằm ở hai phía khác nhau:

- Trái-phải: xoay trái tại `p`, rồi xoay phải tại `g`.
- Phải-trái: xoay phải tại `p`, rồi xoay trái tại `g`.

Hai phép xoay đổi hướng đưa `x` lên cao hai mức.

Mã giả khái quát:

```text
SPLAY(x):
    while x.parent != null:
        p = x.parent
        g = p.parent

        if g == null:
            perform one zig rotation
        else if x and p are on the same side of their parents:
            perform zig-zig rotations
        else:
            perform zig-zag rotations
```

Các phép xoay bảo toàn thứ tự BST. Khi vòng lặp kết thúc, `x` là gốc của cây.

## 4. Các thao tác tìm kiếm, chèn và xóa

### 4.1. Tìm kiếm

Tìm khóa `k` như trong BST thông thường. Nếu tìm thấy nút `x`, splay `x` lên gốc. Nếu không tìm thấy, nhiều cài đặt splay nút cuối cùng được thăm lên gốc để lần truy cập tiếp theo có thể tận dụng vị trí vừa tìm.

Thời gian tìm kiếm worst-case của một lần là `O(n)` nếu cây bị lệch. Chi phí khấu hao của thao tác truy cập là `O(log n)` theo định lý splay chuẩn.

### 4.2. Chèn

Có thể chèn như BST thông thường, sau đó splay nút mới lên gốc. Việc tìm vị trí chèn có thể đi qua `O(n)` nút trong worst-case; kết hợp splay, thao tác có chi phí khấu hao `O(log n)`.

### 4.3. Xóa

Một cách xóa nút `x`:

1. Tìm và splay `x` lên gốc.
2. Tách cây con trái `L` và cây con phải `R` khỏi `x`.
3. Nếu `L` rỗng, gốc mới là `R`.
4. Nếu `L` không rỗng, splay nút lớn nhất của `L` lên gốc của `L`; nút này không có con phải.
5. Gắn `R` làm cây con phải của gốc mới.

Thao tác tách và nối dùng số lượng hằng phép gán con trỏ sau các lần splay. Xóa cũng có chi phí khấu hao `O(log n)` trong phân tích chuẩn.

## 5. Vì sao cây splay cần phân tích khấu hao?

Một BST có thể trở thành chuỗi nếu các khóa được chèn theo thứ tự tăng dần. Khi đó, một lần tìm kiếm ở cuối chuỗi tốn `Θ(n)`. Cây splay không ngăn mọi trạng thái lệch xuất hiện; thay vào đó, nó tự điều chỉnh sau mỗi truy cập.

Ví dụ, nếu cây đang là một chuỗi dài và ta truy cập nút ở đáy, thao tác đầu có thể thực hiện nhiều phép xoay. Sau khi splay, nút đó ở gốc. Truy cập lại cùng khóa thường chỉ cần một số thao tác hằng số.

Phân tích worst-case riêng lẻ không thể mô tả lợi ích tích lũy này. Ta cần một hàm đo trạng thái cây trước và sau mỗi thao tác để tính phần công việc được bù bởi sự thay đổi cấu trúc.

## 6. Hàm thế năng của cây splay

Với mỗi nút `x`, gọi `s(x)` là kích thước cây con có gốc tại `x`, bao gồm chính `x`. Định nghĩa hạng (*rank*) của nút:

\[
r(x)=\log_2 s(x).
\]

Hàm thế năng của toàn cây:

\[
\boxed{\Phi(T)=\sum_{x\in T}r(x)
=\sum_{x\in T}\log_2 s(x)}.
\]

Mỗi kích thước cây con ít nhất bằng `1`, nên `r(x)≥0` và:

\[
\Phi(T)\ge0.
\]

Nếu cây có `n` nút, kích thước cây con của mọi nút không vượt `n`. Do đó:

\[
0\le\Phi(T)\le n\log_2 n.
\]

Thế năng lớn khi nhiều nút có cây con lớn; nó thay đổi khi các phép xoay tái cấu trúc cây.

Chi phí khấu hao của thao tác thứ `i` là:

\[
\hat c_i=c_i+\Phi(T_i)-\Phi(T_{i-1}),
\]

trong đó `c_i` là chi phí thực tế của thao tác và `T_i` là cây sau thao tác. Nếu một thao tác tốn nhiều phép xoay nhưng làm giảm thế năng đáng kể, chi phí khấu hao của nó có thể nhỏ hơn chi phí thực tế.

## 7. Định lý truy cập (Access Lemma)

Định lý truy cập là công cụ cốt lõi trong phân tích cây splay. Với hàm thế năng dựa trên tổng logarit kích thước cây con, chi phí khấu hao để truy cập và splay một nút `x` trong cây có `n` nút bị chặn bởi:

\[
\hat c_{splay(x)}
\le 3\bigl(r(root)-r(x)\bigr)+1.
\]

Vì `root` là gốc nên `s(root)=n`, do đó:

\[
\hat c_{splay(x)}
\le 3\log_2\frac{n}{s(x)}+1
\le 3\log_2 n+1.
\]

Suy ra chi phí khấu hao của một thao tác truy cập là:

\[
\boxed{O(\log n)}.
\]

Định lý này là một kết quả phân tích chuyên biệt; không nên chỉ nhìn thấy hàm `Σ log s(x)` rồi tự suy ra bất đẳng thức. Ý tưởng chứng minh là so sánh thay đổi hạng của các nút trong từng bước zig, zig-zig và zig-zag, rồi cộng các thay đổi thế năng để thu được một cận theo chênh lệch hạng giữa gốc và nút được splay.

### 7.1. Ý nghĩa trực giác của hạng

Nếu `x` nằm sâu trong một cây con rất nhỏ, `s(x)` nhỏ và `r(x)` thấp. Sau khi splay, `x` trở thành gốc có kích thước cây con bằng `n`, nên hạng của nó tăng lên. Sự tăng thế năng này ghi nhận một phần công việc đã dùng để đưa `x` lên gốc.

Ngược lại, những nút khác có thể giảm kích thước cây con và giảm hạng. Sự giảm thế năng của chúng góp phần trả cho các phép xoay. Định lý truy cập tổng hợp các hiệu ứng này, kể cả các trường hợp xoay hai bước.

## 8. Từ chi phí khấu hao đến tổng chi phí chuỗi thao tác

Với chuỗi `m` thao tác, ta có:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi(T_m)-\Phi(T_0).
\]

Sắp xếp lại:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi(T_0)-\Phi(T_m).
\]

Vì thế năng cuối không âm:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\hat c_i+\Phi(T_0).
\]

Nếu cây có tối đa `n` nút trong suốt chuỗi và mỗi thao tác có chi phí khấu hao `O(log n)`, ta thu được:

\[
T(m,n)=O(m\log n+\Phi(T_0)).
\]

Với `n` nút ban đầu, `Φ(T₀)=O(n log n)`, nên một cận tổng quát là:

\[
T(m,n)=O((m+n)\log n).
\]

Khi chỉ xét một chuỗi truy cập trên tập `n` khóa cố định, phần chi phí khởi tạo có thể được nêu riêng; cận khấu hao quen thuộc cho mỗi lần truy cập là `O(log n)`. Nếu kích thước cây thay đổi do chèn/xóa, dùng `N` là kích thước lớn nhất trong chuỗi để có cận thống nhất `O(log N)` cho mỗi thao tác khấu hao.

## 9. Worst-case và amortized của cây splay

| Đại lượng | Cận | Ý nghĩa |
|---|---|---|
| Một lần truy cập | `O(n)` worst-case | Cây có thể đang lệch thành chuỗi |
| Một lần splay | `O(n)` worst-case | Có thể cần số phép xoay tỷ lệ với chiều cao |
| Một thao tác chuẩn | `O(log n)` amortized | Cận cho chuỗi thao tác qua Access Lemma |
| `m` thao tác, kích thước tối đa `n` | `O(m log n)` cộng thế năng ban đầu | Cận tổng theo phương pháp thế năng |
| Bộ nhớ lưu cây | `Θ(n)` | Mỗi nút lưu khóa và các liên kết |

Không được diễn giải `O(log n)` amortized thành `O(log n)` worst-case cho mọi thao tác. Một thao tác đơn lẻ vẫn có thể tốn tuyến tính; các thao tác khác trong chuỗi được hưởng lợi từ cấu trúc đã được điều chỉnh.

## 10. Cấu trúc cập nhật lười: trì hoãn công việc có kiểm soát

Một cấu trúc cập nhật lười lưu thông tin rằng một phần công việc cần được áp dụng về sau. Thay vì cập nhật ngay mọi phần tử hoặc mọi nút con, cấu trúc ghi lại một nhãn (*tag*), bộ đếm hoặc trạng thái chờ.

Một thiết kế lazy update cần nêu rõ:

1. **Thông tin nào được áp dụng ngay?** Ví dụ tổng của cả đoạn được cập nhật ngay tại nút đại diện.
2. **Thông tin nào bị trì hoãn?** Ví dụ tag cộng thêm được giữ để chưa phải đi xuống mọi lá.
3. **Khi nào phải đẩy hoặc xử lý phần việc đang chờ?** Ví dụ khi truy vấn hoặc cập nhật chỉ phủ một phần đoạn.
4. **Invariant nào luôn đúng?** Giá trị lưu tại nút phải phản ánh đúng toàn bộ cập nhật đã nhận, kể cả tag chưa truyền xuống con.
5. **Tổng công việc bị chặn ra sao?** Cần cận worst-case từng thao tác hoặc một chứng minh khấu hao cho chuỗi.

Trì hoãn không làm công việc biến mất. Nó thay đổi thời điểm công việc được thực hiện và có thể gom nhiều cập nhật lại để giảm thao tác lặp.

## 11. Ví dụ: lazy propagation trong segment tree

Segment tree lưu thông tin tổng hợp của các đoạn con. Với bài toán cộng một giá trị `v` vào mọi phần tử trong đoạn `[l,r]` và truy vấn tổng trên một đoạn, nếu cập nhật từng phần tử trực tiếp, một lần cập nhật có thể tốn `Θ(n)`.

Lazy propagation cho phép lưu một tag tại nút biểu diễn đoạn được phủ hoàn toàn. Khi một thao tác sau đó cần đi sâu vào một phần của đoạn, tag mới được đẩy xuống hai con.

### 11.1. Thông tin ở mỗi nút

Một nút `p` quản lý đoạn `[L,R]` có thể lưu:

- `sum[p]`: tổng các phần tử trong đoạn, đã phản ánh các cập nhật được áp dụng cho toàn đoạn.
- `lazy[p]`: lượng cộng đang chờ được truyền xuống các nút con.

Với cập nhật cộng `v` cho toàn đoạn `[L,R]`, độ dài đoạn là `len=R-L+1`:

```text
apply(p, len, v):
    sum[p] = sum[p] + v * len
    lazy[p] = lazy[p] + v
```

Khi cần đi xuống con:

```text
push(p, left_len, right_len):
    if lazy[p] != 0:
        apply(left_child(p), left_len, lazy[p])
        apply(right_child(p), right_len, lazy[p])
        lazy[p] = 0
```

Sau khi xử lý hai con, tổng ở nút cha được cập nhật lại:

```text
pull(p):
    sum[p] = sum[left_child(p)] + sum[right_child(p)]
```

### 11.2. Invariant của lazy propagation

Invariant quan trọng là `sum[p]` luôn biểu diễn tổng chính xác của đoạn mà `p` quản lý sau mọi cập nhật đã nhận. `lazy[p]` ghi nhận phần cập nhật đã được tính vào `sum[p]` nhưng chưa được truyền xuống các con.

Khi một truy vấn hoặc cập nhật chỉ phủ một phần đoạn, thuật toán gọi `push` trước khi xử lý con để bảo đảm hai con nhận đủ các cập nhật đang chờ. Sau khi xử lý, `pull` khôi phục tổng của nút cha từ hai con.

### 11.3. Chi phí

Với segment tree nhị phân cân bằng trên `n` phần tử, chiều cao là `O(log n)`. Một cập nhật đoạn hoặc truy vấn đoạn đi qua một số lượng nút tỷ lệ với chiều cao và các nhánh biên; mỗi nút thực hiện số thao tác hằng số. Do đó:

\[
T_{update}(n)=O(\log n),\qquad
T_{query}(n)=O(\log n).
\]

Đây là cận worst-case cho các thao tác chuẩn trong mô hình segment tree lazy, không cần dựa vào phân tích khấu hao để đạt được. Lazy propagation giúp tránh cập nhật mọi lá trong một đoạn phủ hoàn toàn.

## 12. Xóa lười trong hàng đợi ưu tiên

Một ví dụ định hướng khác là xóa lười trong heap. Thay vì tìm và xóa ngay một phần tử ở giữa heap, ta đánh dấu phần tử đó là không còn hiệu lực. Khi phần tử đã đánh dấu xuất hiện ở đỉnh, thao tác lấy đỉnh sẽ loại bỏ nó và tiếp tục cho đến khi gặp phần tử còn hiệu lực.

Ví dụ, heap có các phần tử `A`, `B`, `C`. Nếu `B` bị xóa lười, heap vẫn giữ bản ghi của `B` nhưng bảng trạng thái bên ngoài đánh dấu `B` là stale. Khi `B` nổi lên đỉnh, thuật toán bỏ qua và pop nó.

Nếu mỗi bản ghi được chèn một lần, đánh dấu stale một lần và loại khỏi heap tối đa một lần, tổng số lần loại stale không vượt số bản ghi đã chèn. Tuy nhiên, mỗi lần heap pop có chi phí `O(log N)`, nên tổng chi phí loại stale là `O(P log N)` với `P` bản ghi được chèn, không phải `O(P)` phép toán đơn vị. Một thao tác lấy đỉnh có thể phải loại nhiều bản ghi stale và tốn `O(N log N)` trong trường hợp riêng lẻ; trên chuỗi thao tác, việc mỗi bản ghi bị loại tối đa một lần giúp chặn tổng công việc.

Nếu dùng thêm bảng ánh xạ để xác định bản ghi nào còn hiệu lực, cần tính chi phí tra cứu/cập nhật bảng đó. Nếu cấu trúc cho phép cùng một khóa được chèn nhiều phiên bản, phải gắn mã phiên bản hoặc định danh để không nhầm một bản ghi cũ với bản ghi mới có cùng khóa.

## 13. Lazy update có tự động tạo ra amortized bound không?

Không. “Lazy” mô tả cách trì hoãn công việc; “amortized” mô tả cách chứng minh tổng chi phí của một chuỗi thao tác. Hai khái niệm có thể kết hợp, nhưng không đồng nghĩa.

Ví dụ:

- Segment tree lazy có cập nhật và truy vấn đoạn `O(log n)` worst-case mỗi thao tác trong mô hình chuẩn. Đây đã là cận đủ mạnh mà không cần gọi nó là amortized.
- Heap xóa lười có thể để lại nhiều bản ghi stale; cần đếm mỗi bản ghi được loại tối đa một lần để chặn tổng số lần pop stale.
- Một bộ đệm ghi lười có thể gom nhiều cập nhật rồi flush cùng lúc; muốn chứng minh chi phí khấu hao, phải tính số lần flush, số mục được ghi và số lần mỗi mục được ghi lại.

Một cấu trúc trì hoãn công việc có thể làm một thao tác sau đó đắt hơn. Nếu không có giới hạn về số lượng hoặc tuổi thọ của công việc chờ, tổng chi phí có thể tăng lớn. Vì vậy cần ghi rõ invariant và quy tắc xử lý công việc chờ.

## 14. So sánh cây splay và cập nhật lười

| Khía cạnh | Cây splay | Cấu trúc cập nhật lười |
|---|---|---|
| Ý tưởng | Tái cấu trúc sau truy cập để đưa nút lên gốc | Ghi nhận công việc rồi trì hoãn lan truyền hoặc xử lý |
| Trạng thái cần theo dõi | Kích thước cây con, quan hệ cha-con | Tag, cờ stale, bộ đếm hoặc công việc chờ |
| Công cụ phân tích | Hàm thế năng và Access Lemma | Cận worst-case từng thao tác, đếm vòng đời hoặc hàm thế năng tùy cấu trúc |
| Cận tiêu biểu | `O(log n)` amortized; một thao tác có thể `O(n)` | Segment tree lazy: `O(log n)` worst-case cho update/query chuẩn; lazy deletion cần phân tích chuỗi |
| Rủi ro | Một truy cập riêng lẻ có thể tốn tuyến tính | Công việc bị dồn lại khiến một lần flush/cleanup đắt |
| Lợi ích | Thích nghi với mẫu truy cập | Tránh cập nhật ngay mọi phần tử hoặc nút con |

Điểm chung là trạng thái cấu trúc thay đổi qua chuỗi thao tác. Điểm khác là splay chủ động tái cấu trúc cây sau truy cập, còn lazy update lưu lại công việc chưa lan truyền. Phương pháp chứng minh phải phù hợp với cơ chế cụ thể.

## 15. Cách thiết kế một chứng minh khấu hao

Khi phân tích một cấu trúc tự điều chỉnh hoặc cập nhật lười, hãy theo các bước:

1. Xác định các thao tác công khai và chi phí thực tế của từng thao tác.
2. Xác định trạng thái cấu trúc có thể thay đổi sau mỗi thao tác.
3. Tìm một đại lượng đo “tài nguyên dự trữ” hoặc mức độ phức tạp của trạng thái.
4. Chứng minh đại lượng đó bị chặn dưới, thường là không âm.
5. Tính chi phí khấu hao `ĉ_i=c_i+Φ_i-Φ_(i-1)` hoặc gán tín dụng theo phương pháp kế toán.
6. Chặn chi phí khấu hao của từng thao tác hoặc tổng chi phí của một nhóm thao tác.
7. Cộng trên chuỗi và dùng tính không âm của thế năng cuối để suy ra cận tổng.
8. Kiểm tra chi phí khởi tạo hoặc trạng thái ban đầu; không bỏ qua thế năng ban đầu nếu nó không bằng `0`.
9. Nêu rõ kích thước lớn nhất của cấu trúc nếu số phần tử thay đổi trong chuỗi.
10. Tách riêng cận worst-case của một thao tác và cận amortized của cả chuỗi.

Với cây splay, đại lượng dự trữ là tổng logarit kích thước cây con. Với heap xóa lười, có thể đếm số bản ghi stale được tạo và số lần chúng bị loại. Với segment tree lazy, trước hết cần chứng minh invariant của tag; cận `O(log n)` mỗi thao tác đến từ chiều cao cây và số nút được thăm.

## 16. Những lỗi thường gặp

- **Nói cây splay luôn có chiều cao `O(log n)`:** Cây có thể lệch và một thao tác có thể tốn `O(n)`.
- **Đổi cận amortized thành worst-case:** `O(log n)` amortized không bảo đảm từng lần truy cập đều logarithmic.
- **Nêu hàm thế năng nhưng không định nghĩa kích thước cây con:** Phải xác định `s(x)` bao gồm những nút nào.
- **Bỏ qua thế năng ban đầu:** Khi cộng chi phí khấu hao, cần giữ số hạng `Φ(T₀)`.
- **Dùng Access Lemma mà không nói điều kiện:** Kết quả áp dụng cho quy tắc splay chuẩn và hàm thế năng tương ứng.
- **Cho rằng lazy update làm công việc biến mất:** Công việc chỉ được dời sang thời điểm khác hoặc gom lại.
- **Gọi segment tree lazy là amortized chỉ vì có tag:** Cận chuẩn của update/query là worst-case `O(log n)`.
- **Đếm bản ghi stale nhưng quên chi phí heap pop:** Mỗi pop stale tốn `O(log N)`, nên phải nhân với chi phí thao tác heap.
- **Không xác định thời điểm đẩy tag:** Truy vấn một phần đoạn phải nhận đủ các cập nhật đang chờ trước khi đi xuống con.
- **Không phân biệt tag đã áp dụng vào nút với tag đã truyền xuống con:** Invariant phải nêu rõ ý nghĩa của cả `sum` và `lazy`.
- **Bỏ qua trạng thái khởi tạo hoặc dung lượng tối đa:** Các đại lượng này có thể tạo số hạng phụ trong cận tổng.

## 17. Kết luận

Cây splay đưa nút vừa truy cập lên gốc bằng các phép zig, zig-zig và zig-zag. Một lần thao tác có thể tốn `O(n)` worst-case, nhưng hàm thế năng `Φ(T)=Σ_x log s(x)` cùng Access Lemma cho cận `O(log n)` amortized trên mỗi thao tác chuẩn. Trên một chuỗi thao tác, tổng chi phí được chặn bằng tổng chi phí khấu hao cộng thế năng ban đầu.

Cấu trúc cập nhật lười ghi nhận công việc chưa lan truyền hoặc chưa xử lý để tránh lặp lại thao tác trên nhiều phần tử. Lazy propagation trong segment tree duy trì tag và invariant để cập nhật/truy vấn đoạn trong `O(log n)` worst-case; xóa lười trong heap có thể cần phân tích vòng đời bản ghi stale và tính cả chi phí pop. Trì hoãn công việc không tự động tạo ra cận khấu hao: cần đếm công việc chờ, chứng minh nó được xử lý có giới hạn và phân biệt rõ cận của một thao tác với cận tổng của chuỗi.
