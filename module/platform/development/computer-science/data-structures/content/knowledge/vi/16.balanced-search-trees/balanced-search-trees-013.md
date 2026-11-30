# Chi phí khấu hao của splay và một thao tác có thể vẫn tuyến tính

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây tìm kiếm cân bằng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **splay tree** tự điều chỉnh sau truy cập nhưng không duy trì chiều cao cân bằng nghiêm ngặt.
2. Mô tả ba trường hợp xoay **zig, zig-zig và zig-zag** và lý do splay đưa nút được truy cập lên root.
3. Phân biệt **chi phí thực tế của một thao tác** với **chi phí khấu hao của một chuỗi thao tác**.
4. Dùng phương pháp thế năng với \(\Phi(T)=\sum_x \log_2 s(x)\), trong đó \(s(x)\) là kích thước cây con của x.
5. Phát biểu ý nghĩa của access lemma và suy ra chi phí khấu hao O(log n) cho một lần splay trong chuỗi.
6. Giải thích bằng ví dụ vì sao một lần truy cập riêng lẻ vẫn có thể tốn **Θ(n)**.
7. Cài đặt các phép xoay, splay và tìm kiếm cơ bản; biết khi nào kết luận O(log n) là khấu hao chứ không phải worst-case cho từng lệnh.

## 1. Tình huống: cây tự điều chỉnh nhưng không luôn cân bằng

Giả sử một ứng dụng tra cứu các mã khóa trong BST. Một vài khóa được truy cập liên tục, còn phần lớn khóa hiếm khi được dùng. Ta muốn cấu trúc tự đưa những khóa vừa được truy cập lên gần gốc để các lần truy cập tiếp theo có thể nhanh hơn.

**Splay tree** thực hiện điều này bằng cách sau khi tìm thấy một nút, nó dùng các phép xoay để đưa nút ấy lên **root**. Nếu truy cập một khóa thường xuyên, nó thường được đưa về vị trí gần gốc sau mỗi lần dùng.

Điểm cần hiểu đúng:

- Splay tree vẫn giữ **bất biến thứ tự BST**.
- Nó không lưu height, balance factor hay màu để buộc mọi nhánh luôn cân bằng.
- Một thao tác riêng lẻ có thể đi qua một đường dài Θ(n).
- Trên một chuỗi thao tác, cận chi phí **khấu hao cho mỗi thao tác** là O(log n), theo phân tích chuẩn.

~~~text
BST lệch trước truy cập:

1
 \
  2
   \
    3
     \
      4
       \
        5

Truy cập 5 và splay:

        5
       /
      2
     / \
    1   4
       /
      3
~~~

Hình minh họa cho thấy thao tác có thể cần nhiều lần xoay. Sau khi kết thúc, nút 5 ở root; hình dạng cây mới không nhất thiết là cây cân bằng hoàn hảo.

## 2. Splay tree duy trì bất biến nào?

Splay tree là một **BST tự điều chỉnh**. Mọi phép xoay phải giữ thứ tự inorder của các khóa:

~~~text
mọi khóa trong cây trái < key(node) < mọi khóa trong cây phải
~~~

Khi truy cập nút x:

1. Tìm x như tìm trong BST thông thường.
2. Nếu tìm thấy, thực hiện chuỗi phép xoay để đưa x lên root.
3. Nếu không tìm thấy, một số cách cài đặt splay nút cuối cùng đã đi qua lên root.

Việc đưa nút lên root được gọi là **splaying**.

### 2.1. Splay tree không cam kết chiều cao O(log n) tại mọi thời điểm

Sau một chuỗi chèn tăng dần, cây có thể trông như một danh sách:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

Chiều cao khi ấy là Θ(n). Splay tree không có bất biến “mọi đường đi từ root tới lá dài O(log n)” giống các cây tự cân bằng nghiêm ngặt như AVL hoặc red-black.

Điều được bảo đảm là **tổng chi phí của một chuỗi thao tác** được kiểm soát bằng phân tích khấu hao. Không được thay phát biểu đó bằng “mọi thao tác đều worst-case O(log n)”.

### 2.2. Vì sao vẫn có thể hữu ích?

Splay tree có thể phù hợp khi:

- Một số khóa được truy cập lặp lại.
- Muốn cấu trúc tự điều chỉnh mà không lưu balance factor hoặc màu.
- Cần hỗ trợ các thao tác BST như tìm kiếm, chèn, xóa, min/max.
- Chấp nhận độ trễ từng thao tác có thể biến động, nhưng quan tâm chi phí trên cả chuỗi.

Nếu ứng dụng yêu cầu **giới hạn độ trễ worst-case cho từng truy vấn**, splay tree có thể không đáp ứng yêu cầu đó; cây cân bằng nghiêm ngặt thường phù hợp hơn.

## 3. Ba phép xoay trong thao tác splay

Splay lặp lại các bước đưa nút x lên cao hơn. Gọi:

- **x:** nút đang được splay.
- **p:** cha của x.
- **g:** ông của x, tức cha của p.

Có ba trường hợp.

### 3.1. Zig: x là con của root

Nếu p là root, chỉ cần một phép xoay để đưa x lên root:

~~~text
Zig phải: x là con trái của p

       p                 x
      /                 / \
     x        ->       A   p
    / \                   /
   A   B                 B
~~~

Nếu x là con phải, thực hiện xoay trái đối xứng:

~~~text
     p                     x
      \                   / \
       x       ->        p   C
      / \                 \
     B   C                 B
~~~

Một zig dùng **một rotation**. Sau đó x trở thành root.

### 3.2. Zig-zig: x và p cùng phía so với cha

Có hai dạng đối xứng:

- x là con trái của p và p là con trái của g (**left-left**).
- x là con phải của p và p là con phải của g (**right-right**).

Ví dụ left-left:

~~~text
Trước:          Sau rotation thứ nhất:       Sau rotation thứ hai:

    g                    p                         x
   /                    / \                         \
  p          ->        x   g           ->             p
 /                                                    \
x                                                      g
~~~

Ta xoay p lên trước, rồi xoay x lên. Cả hai phép xoay đều đi theo cùng hướng. Right-right là hình đối xứng.

**Zig-zig dùng hai rotation.**

### 3.3. Zig-zag: x và p ở hai phía khác nhau

Ví dụ x là con phải của p, còn p là con trái của g (**left-right**):

~~~text
          g                 g                  x
         / \               / \                / \
        p   D     ->      x   D      ->       p   g
       / \               / \                 / \ / \
      A   x             p   C               A  B C  D
         / \           / \
        B   C         A   B
~~~

Ta xoay x lên qua p, rồi tiếp tục xoay x lên qua g. Hai phép xoay theo hai hướng khác nhau. Right-left là trường hợp đối xứng.

**Zig-zag cũng dùng hai rotation.**

### 3.4. Bảng nhận diện

| Quan hệ | Hướng của x so với p | Hướng của p so với g | Trình tự |
| --- | --- | --- | --- |
| **Zig** | Trái hoặc phải | p là root | Xoay x lên một lần |
| **Zig-zig** | Trái | Trái | Xoay p lên, rồi x lên |
| **Zig-zig** | Phải | Phải | Xoay p lên, rồi x lên |
| **Zig-zag** | Phải | Trái | Xoay x lên qua p, rồi qua g |
| **Zig-zag** | Trái | Phải | Xoay x lên qua p, rồi qua g |

Sau mỗi bước, x tiến gần root. Khi x không còn parent, thao tác splay kết thúc.

## 4. Vì sao zig-zig và zig-zag không giống hai lần zig?

Điểm quan trọng trong phân tích splay không chỉ là “x được xoay lên hai tầng”. **Zig-zig** xoay nút p trước rồi x; **zig-zag** xoay x hai lần. Thứ tự này quyết định hình dạng cây con sau thao tác và sự thay đổi kích thước các cây con.

~~~text
Zig-zig:
    rotate(p, g)
    rotate(x, p)

Zig-zag:
    rotate(x, p)
    rotate(x, g)
~~~

Trong cả hai trường hợp, x tiến lên hai tầng và trở thành gốc của vùng cây từng có g làm gốc. Các cây con A, B, C, D được nối lại sao cho thứ tự inorder không đổi.

### 4.1. Ví dụ zig-zig phải-phải

Trước:

~~~text
1
 \
  2
   \
    3
~~~

Splay 3:

1. Xoay trái tại 1: 2 lên trên 1.
2. Xoay trái tại 2: 3 lên trên 2.

Sau:

~~~text
  3
 /
2
/
1
~~~

### 4.2. Ví dụ zig-zag trái-phải

Trước:

~~~text
    3
   /
  1
   \
    2
~~~

Splay 2:

1. Xoay trái tại 1: 2 lên trên 1.
2. Xoay phải tại 3: 2 lên trên 3.

Sau:

~~~text
  2
 / \
1   3
~~~

Thứ tự inorder vẫn là 1, 2, 3 trước và sau xoay. Đây là điều kiện nền tảng để splay giữ được BST.

## 5. Chi phí thực tế của một lần splay

Gọi **h** là số cạnh từ root đến nút x trước khi splay.

Trong bottom-up splay:

- Mỗi zig dùng một rotation.
- Mỗi zig-zig hoặc zig-zag dùng hai rotation và đưa x lên hai tầng.
- Tổng số rotation có cùng bậc với độ sâu của x.

Vì vậy, chi phí thực tế của một lần truy cập/splay là:

~~~text
O(h)
~~~

Trong BST lệch, h có thể bằng n−1. Do đó, một thao tác riêng lẻ có thể tốn:

~~~text
Θ(n)
~~~

### 5.1. Ví dụ một thao tác tuyến tính

Giả sử cây có n nút nằm trên một nhánh phải:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        ...
         \
          n
~~~

Truy cập nút n ở cuối đường đi phải. Để splay n lên root, thuật toán phải thực hiện số rotation tỷ lệ với n (chính xác là n−1 rotation trong chuỗi hình dạng này).

Chi phí lần truy cập ấy là **Θ(n)**. Không có mâu thuẫn với kết quả O(log n) khấu hao: cây trước thao tác có thế năng lớn, và thao tác đắt có thể giải phóng phần thế năng tích lũy từ lịch sử trước đó.

### 5.2. Một thao tác rẻ không chứng minh chuỗi thao tác rẻ

Nếu nút đang ở root, truy cập nó gần như không cần rotation. Nhưng nếu liên tục truy cập những nút nằm sâu trong các vùng khác nhau, chi phí từng thao tác có thể biến động.

Phân tích khấu hao không giả định mọi lần đều rẻ. Nó chứng minh rằng **tổng chi phí của cả chuỗi** bị chặn bởi một đại lượng tuyến tính theo số thao tác nhân log n, cộng thế năng ban đầu.

## 6. Phương pháp khấu hao: tổng hợp, kế toán và thế năng

Để hiểu O(log n) khấu hao, cần phân biệt ba cách phân tích.

### 6.1. Phương pháp tổng hợp (aggregate)

Xét một chuỗi m thao tác và chặn trực tiếp tổng chi phí:

~~~text
Tổng chi phí của m thao tác <= f(m, n)
~~~

Nếu tổng là O(m log n), chi phí khấu hao mỗi thao tác là O(log n). Phương pháp này không cần gán chi phí riêng cho từng thao tác, nhưng có thể khó tìm một bất đẳng thức tổng trực tiếp.

### 6.2. Phương pháp kế toán (accounting)

Gán mỗi thao tác một khoản phí khấu hao:

- Thao tác rẻ có thể trả phí lớn hơn chi phí thực và tích lũy credit.
- Thao tác đắt dùng credit đã tích lũy từ các thao tác trước.

Điều cần bảo đảm là credit không âm và tổng phí đã thu đủ trả tổng chi phí thực.

### 6.3. Phương pháp thế năng (potential)

Gán cho trạng thái cấu trúc T một giá trị **thế năng** Φ(T), biểu diễn lượng công việc tiềm ẩn có thể được dùng để trả cho thao tác sau.

Với thao tác i:

~~~text
chi phí khấu hao:
    ĉ_i = c_i + Φ(T_i) - Φ(T_(i-1))
~~~

Trong đó:

- c_i là chi phí thực tế của thao tác i.
- T_(i−1) là trạng thái trước thao tác.
- T_i là trạng thái sau thao tác.
- Φ là thế năng của trạng thái.

Nếu thao tác làm giảm thế năng, hiệu Φ_sau − Φ_trước âm và giúp giảm chi phí khấu hao. Nếu thao tác làm tăng thế năng, ta thu thêm “credit” cho tương lai.

### 6.4. Tổng hóa qua m thao tác

Cộng các chi phí khấu hao:

~~~text
Σ ĉ_i = Σ c_i + Φ(T_m) - Φ(T_0)
~~~

Suy ra:

~~~text
Σ c_i = Σ ĉ_i + Φ(T_0) - Φ(T_m)
~~~

Nếu Φ luôn không âm:

~~~text
Σ c_i <= Σ ĉ_i + Φ(T_0)
~~~

Đây là lý do phải chọn một hàm thế năng vừa phản ánh cấu trúc, vừa có cận dưới hữu ích.

## 7. Thế năng dành riêng cho splay tree

Để phân tích splay, ta đo kích thước cây con của từng nút.

Với nút x:

~~~text
s(x) = số nút trong cây con có gốc tại x
r(x) = log2(s(x))
~~~

**r(x)** được gọi là **rank** của nút x.

Thế năng của toàn cây T:

~~~text
Φ(T) = Σ r(x)
     = Σ log2(s(x))
       trên mọi nút x trong T
~~~

### 7.1. Vì sao chọn log kích thước cây con?

- Mỗi nút có ít nhất chính nó, nên **s(x) ≥ 1** và log2(s(x)) ≥ 0.
- Mỗi cây con không lớn hơn toàn cây, nên **s(x) ≤ n**.
- Một nút ở vị trí gốc của cây con lớn có rank cao; khi xoay, kích thước cây con và rank của một số nút thay đổi.
- Logarithm biến quan hệ nhân giữa kích thước thành quan hệ cộng, giúp các bất đẳng thức khi phân tích rotation có thể cộng dồn và triệt tiêu.

Vì thế:

~~~text
0 <= Φ(T) <= n log2(n)
~~~

Đây là cận thô nhưng đủ để thấy thế năng ban đầu hữu hạn và không âm.

### 7.2. Một thao tác có thể tiêu thụ thế năng

Khi một nút sâu được splay lên root, nhiều cây con thay đổi kích thước. Một thao tác có thể cần nhiều rotation, nhưng nó cũng có thể làm **giảm thế năng** đã tích lũy trong hình dạng cây trước đó.

Ngược lại, một thao tác khác có thể tạo ra cấu trúc thuận lợi cho những truy cập tiếp theo và làm thế năng tăng. Phân tích không yêu cầu mỗi thao tác tự trả toàn bộ chi phí của chính nó; nó cho phép **chuyển credit giữa các thao tác**.

## 8. Access lemma: cận khấu hao cho một lần splay

Định lý trung tâm trong phân tích splay tree là **access lemma**.

Gọi x là nút được splay, T là cây trước thao tác, và:

- s(x) là kích thước cây con gốc x trước khi splay.
- root là gốc của T trước khi splay.
- r(v) = log2(s(v)).
- c là số rotation trong thao tác splay.

Khi splay x lên root, chi phí khấu hao bị chặn bởi:

~~~text
c + Φ(T_sau) - Φ(T_trước)
    <= 3 * (r(root) - r(x)) + 1
~~~

Đây là access lemma. Nó liên hệ chi phí thao tác với **chênh lệch rank**, chứ không phải chiều cao tức thời của toàn cây.

Vì cây có n nút:

~~~text
s(root) = n
r(root) = log2(n)
r(x) >= 0
~~~

Suy ra:

~~~text
chi phí khấu hao của một lần splay
    <= 3 log2(n) + 1
    = O(log n)
~~~

Ở công thức trên, c đếm rotation của pha splay. Phép so sánh để tìm x từ root được tính riêng ở phần 10.3; số phép so sánh tỷ lệ với độ sâu và có thể cộng vào cận khấu hao bằng cách đổi hệ số hằng.

### 8.1. Điều định lý không nói

Access lemma **không nói**:

- Mỗi lần splay chỉ dùng O(log n) rotation.
- Chiều cao cây luôn O(log n).
- Một truy vấn riêng lẻ không thể mất Θ(n).
- Splay tree có cùng bảo đảm worst-case cho từng thao tác như AVL hoặc red-black tree.

Nó nói rằng **chi phí thực tế cộng thay đổi thế năng** của thao tác bị chặn bởi O(log n) theo cận rank.

## 9. Trực giác chứng minh access lemma

Chứng minh đầy đủ cần theo dõi rank trước/sau của x, cha và ông trong từng kiểu xoay. Ta có thể nắm ý tưởng bằng các bước sau.

### 9.1. Rank thay đổi khi xoay

Một rotation giữ nguyên tập khóa của vùng cây con được xoay, nhưng đổi nút nào làm gốc của vùng đó. Vì thế:

- Kích thước cây con của nút x có thể tăng đáng kể khi x được đưa lên.
- Kích thước cây con của p và g thay đổi.
- Các cây con A, B, C, D bên dưới vẫn giữ nguyên thứ tự và kích thước của chính chúng.

Chỉ các rank của những nút đổi kích thước cây con mới đóng góp vào thay đổi thế năng.

### 9.2. Hai rotation được phân tích cùng nhau

Với zig-zig hoặc zig-zag, x tiến lên hai tầng trong hai rotation. Ta không chỉ cộng hai chi phí rotation một cách độc lập; ta xét **tổng thay đổi rank của cả bước**.

Các bất đẳng thức logarit trên kích thước cây con cho phép chặn chi phí khấu hao của bước hai rotation bởi một bội hằng số của mức tăng rank của x:

~~~text
chi phí khấu hao của bước hai rotation
    <= 3 * (rank_x_sau - rank_x_trước)
~~~

Đây là ý tưởng cốt lõi: một bước tốn hai rotation nhưng thường đưa x lên một vùng có cây con lớn hơn, nên rank của x tăng.

### 9.3. Cộng dồn thì rank của x triệt tiêu theo kiểu telescoping

Giả sử x đi qua nhiều bước splay. Rank của x sau bước trước chính là rank trước bước kế tiếp. Khi cộng các chênh lệch:

~~~text
(r1 - r0) + (r2 - r1) + ... + (rk - r(k-1))
    = rk - r0
~~~

Các hạng tử ở giữa triệt tiêu. Cuối cùng x trở thành root, nên rank cuối của x là log2(n).

Nếu có một bước zig cuối cùng, nó chỉ thêm một hằng số vào cận. Do đó tổng chi phí khấu hao bị chặn theo:

~~~text
3 * (log2(n) - r(x)_ban_đầu) + 1
    <= 3 log2(n) + 1
~~~

### 9.4. Vì sao cần đưa x lên root?

Nếu chỉ xoay x lên một tầng trong mỗi bước và không dùng cặp zig-zig/zig-zag đúng cách, rank của x có thể không tăng đủ nhanh để bù tổng chi phí. Splay dùng hai kiểu bước hai rotation nhằm tạo thay đổi cấu trúc thuận lợi cho bất đẳng thức khấu hao.

## 10. Từ một lần splay đến cả chuỗi thao tác

Giả sử ta thực hiện m lần truy cập trên một cây có n khóa, và mỗi lần truy cập đều splay nút được tìm thấy (hoặc nút cuối cùng đã đi qua nếu không tìm thấy).

Từ access lemma, mỗi thao tác có chi phí khấu hao tối đa:

~~~text
ĉ_i <= 3 log2(n) + 1
~~~

Cộng m thao tác:

~~~text
Σ ĉ_i <= m * (3 log2(n) + 1)
~~~

Theo phương pháp thế năng:

~~~text
Σ c_i <= Σ ĉ_i + Φ(T_0) - Φ(T_m)
~~~

Vì Φ(T_m) ≥ 0:

~~~text
Σ c_i <= m * (3 log2(n) + 1) + Φ(T_0)
~~~

Và vì Φ(T_0) ≤ n log2(n):

~~~text
Σ c_i = O(m log n + n log n)
~~~

Nếu cây ban đầu có thế năng O(n log n), tổng chi phí của chuỗi m thao tác được chặn như trên. Khi bỏ qua chi phí khởi tạo hoặc xét m đủ lớn so với n, ta thường diễn đạt là **O(log n) khấu hao cho mỗi thao tác**.

### 10.1. Tại sao cần số hạng thế năng ban đầu?

Nếu cây đầu vào đã rất lệch, nó có thể mang một lượng thế năng lớn. Thao tác đầu tiên có thể tốn tuyến tính để splay một nút sâu. Phân tích chuỗi phải tính cả credit có sẵn trong trạng thái ban đầu:

~~~text
Tổng chi phí thực tế
    <= tổng chi phí khấu hao + thế năng ban đầu
~~~

Không thể bỏ Φ(T₀) nếu không có giả định về cách cây được tạo hoặc về trạng thái ban đầu.

### 10.2. Nếu số nút thay đổi?

Khi insert/delete, n không cố định. Có thể dùng N là số nút lớn nhất trong giai đoạn xét để lấy cận log N, đồng thời phải tính đúng thay đổi thế năng do thêm hoặc loại nút. Kết quả amortized O(log N) vẫn đúng cho các thao tác splay chuẩn dưới hợp đồng cài đặt tương ứng, nhưng chứng minh cần xử lý riêng các bước chèn/xóa và join/split.

Trong phần access lemma ở trên, ta giữ n cố định để làm rõ phép phân tích một lần truy cập.

### 10.3. Tính cả phép so sánh khi tìm khóa

Access lemma thường được phát biểu theo số bước splay/rotation. Trong cài đặt bottom-up, nếu nút cần splay nằm ở độ sâu d:

- Tìm kiếm đã so sánh với khoảng d+1 nút.
- Splay thực hiện đúng d rotation, vì mỗi rotation đưa nút x lên một tầng.

Vì vậy, tổng chi phí tìm kiếm cộng rotation không quá một hằng số lần số rotation, cộng một hằng số. Nếu đặt thế năng cho tổng chi phí là **2Φ**, ta có:

~~~text
C_i <= 2 c_i + 1

C_i + 2(Φ_sau - Φ_trước)
    <= 2(c_i + Φ_sau - Φ_trước) + 1
    <= 6 log2(n) + 3
~~~

Đây là cách giữ nguyên kết luận O(log n) khấu hao khi tính cả so sánh tìm kiếm lẫn rotation. Hệ số hằng phụ thuộc cách đếm, nhưng bậc tiệm cận không đổi.

### 10.4. Cận tổng cho chuỗi truy cập

Với m lần truy cập trên cây có n khóa cố định:

~~~text
Σ C_i <= m * (6 log2(n) + 3) + 2 Φ(T_0)
~~~

Do Φ(T₀) ≤ n log2(n):

~~~text
Σ C_i = O(m log n + n log n)
~~~

Đây là cận cho **toàn chuỗi**, không phải cận worst-case của từng C_i.

## 11. Một thao tác Θ(n) được trả bằng thế năng như thế nào?

Quay lại cây lệch có n nút trên một nhánh phải:

~~~text
1 -> 2 -> 3 -> ... -> n
~~~

Kích thước cây con của từng nút lần lượt là:

~~~text
s(1)=n
s(2)=n-1
s(3)=n-2
...
s(n)=1
~~~

Thế năng ban đầu:

~~~text
Φ(T) = log2(n) + log2(n-1) + ... + log2(1)
     = log2(n!)
~~~

Theo công thức Stirling, đây là Θ(n log n). Cây ban đầu đang mang một lượng thế năng lớn.

Nếu truy cập nút sâu nhất n, số rotation là n−1, tức chi phí thực tế Θ(n). Sau splay, cấu trúc được sắp xếp lại; thay đổi thế năng có thể âm và bù một phần lớn chi phí của thao tác này. Access lemma bảo đảm:

~~~text
rotation_cost + Φ_after - Φ_before
    <= 3 log2(n) + 1
~~~

Với c = n−1 rotation, bất đẳng thức cho:

~~~text
Φ_after - Φ_before
    <= 3 log2(n) + 1 - (n - 1)
~~~

Khi n lớn, thế năng phải giảm ít nhất một lượng có bậc tuyến tính theo n. Ta không cần mỗi thao tác riêng lẻ có ít rotation. Điều quan trọng là **một thao tác đắt phải làm thay đổi cấu trúc theo cách giải phóng thế năng đủ để tổng chi phí khấu hao được kiểm soát**.

### 11.1. Đừng hiểu nhầm “trả bằng thế năng” là thời gian miễn phí

Máy tính vẫn thực hiện đủ n−1 rotation và các phép so sánh. Khấu hao là **cách phân tích chi phí qua một chuỗi**, không phải cơ chế làm thao tác tuyến tính chạy nhanh đi.

Nếu một request có deadline cứng và lần truy cập đó rơi đúng vào cây lệch sâu, request vẫn có thể chậm Θ(n). Lợi ích khấu hao chỉ nói tổng công việc của chuỗi được giới hạn.

## 12. Cài đặt rotation và splay trong Python

Đoạn mã dưới đây minh họa BST có liên kết parent và đếm số rotation trong thao tác tìm kiếm/chèn. Mỗi khóa phân biệt chỉ có một nút; chèn khóa đã tồn tại sẽ splay nút cũ lên root.

~~~python
class SplayNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None


class SplayTree:
    def __init__(self):
        self.root = None
        self.rotations = 0

    def _rotate_left(self, parent):
        child = parent.right
        if child is None:
            raise ValueError("left rotation requires a right child")

        parent.right = child.left
        if child.left is not None:
            child.left.parent = parent

        child.parent = parent.parent
        if parent.parent is None:
            self.root = child
        elif parent is parent.parent.left:
            parent.parent.left = child
        else:
            parent.parent.right = child

        child.left = parent
        parent.parent = child
        self.rotations += 1

    def _rotate_right(self, parent):
        child = parent.left
        if child is None:
            raise ValueError("right rotation requires a left child")

        parent.left = child.right
        if child.right is not None:
            child.right.parent = parent

        child.parent = parent.parent
        if parent.parent is None:
            self.root = child
        elif parent is parent.parent.left:
            parent.parent.left = child
        else:
            parent.parent.right = child

        child.right = parent
        parent.parent = child
        self.rotations += 1

    def _splay(self, node):
        while node.parent is not None:
            parent = node.parent
            grandparent = parent.parent

            if grandparent is None:
                # Zig
                if node is parent.left:
                    self._rotate_right(parent)
                else:
                    self._rotate_left(parent)

            elif node is parent.left and parent is grandparent.left:
                # Zig-zig trái-trái
                self._rotate_right(grandparent)
                self._rotate_right(parent)

            elif node is parent.right and parent is grandparent.right:
                # Zig-zig phải-phải
                self._rotate_left(grandparent)
                self._rotate_left(parent)

            elif node is parent.right and parent is grandparent.left:
                # Zig-zag trái-phải
                self._rotate_left(parent)
                self._rotate_right(grandparent)

            else:
                # Zig-zag phải-trái
                self._rotate_right(parent)
                self._rotate_left(grandparent)

    def find(self, key):
        self.rotations = 0
        current = self.root
        last = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # Không tìm thấy: splay nút cuối cùng đã được kiểm tra.
        if last is not None:
            self._splay(last)
        return None

    def insert(self, key):
        self.rotations = 0

        if self.root is None:
            self.root = SplayNode(key)
            return self.root

        current = self.root
        while True:
            if key == current.key:
                self._splay(current)
                return current

            if key < current.key:
                if current.left is not None:
                    current = current.left
                else:
                    node = SplayNode(key)
                    current.left = node
                    node.parent = current
                    self._splay(node)
                    return node
            else:
                if current.right is not None:
                    current = current.right
                else:
                    node = SplayNode(key)
                    current.right = node
                    node.parent = current
                    self._splay(node)
                    return node
~~~

### 12.1. Vì sao phải cập nhật parent ở mỗi rotation?

Một rotation thay đổi ba nhóm liên kết:

1. Liên kết giữa parent cũ và child được đưa lên.
2. Liên kết giữa parent cũ và cây con giữa (nếu có).
3. Liên kết giữa nút mới ở trên và nút cũ ở dưới.

Nếu quên cập nhật một parent pointer, vòng splay tiếp theo có thể đi sai đường, lặp hoặc làm hỏng cấu trúc.

### 12.2. Thử các thao tác cơ bản

~~~python
tree = SplayTree()
for key in (10, 20, 30, 40, 50):
    tree.insert(key)
    assert tree.root.key == key

found = tree.find(30)
assert found is not None and found.key == 30
assert tree.root is found

missing = tree.find(35)
assert missing is None
# Nút cuối cùng đã đi qua được splay lên root.
assert tree.root is not None
~~~

Mã này minh họa **find, insert và splay**. Nó chưa cài delete, split, join hoặc xử lý khóa tùy chỉnh bằng comparator.

### 12.3. Kiểm tra bất biến BST và parent

Sau các phép xoay, thứ tự khóa phải không đổi. Một kiểm tra đệ quy cho cây nhỏ:

~~~python
def assert_splay_tree(node, parent=None, lower=None, upper=None):
    if node is None:
        return

    assert node.parent is parent
    if lower is not None:
        assert lower < node.key
    if upper is not None:
        assert node.key < upper

    assert_splay_tree(node.left, node, lower, node.key)
    assert_splay_tree(node.right, node, node.key, upper)


assert_splay_tree(tree.root)
~~~

Đoạn kiểm tra dùng None làm dấu “không có cận”, nên giả định khóa không phải None. Nếu None là khóa hợp lệ, hãy dùng sentinel riêng.

## 13. Đo thế năng cho mục đích học tập

Ta có thể tính Φ(T) trực tiếp để quan sát trạng thái trước và sau một thao tác. Hàm sau duyệt hậu tự để tính kích thước cây con:

~~~python
from math import log2


def splay_potential(root):
    if root is None:
        return 0.0

    sizes = {}
    potential = 0.0
    pending = [(root, False)]

    while pending:
        node, expanded = pending.pop()

        if not expanded:
            pending.append((node, True))
            if node.right is not None:
                pending.append((node.right, False))
            if node.left is not None:
                pending.append((node.left, False))
        else:
            left_size = sizes.get(node.left, 0)
            right_size = sizes.get(node.right, 0)
            size = 1 + left_size + right_size
            sizes[node] = size
            potential += log2(size)

    return potential
~~~

Ví dụ quan sát:

~~~python
before = splay_potential(tree.root)
tree.find(20)
after = splay_potential(tree.root)

print("rotations:", tree.rotations)
print("potential before:", before)
print("potential after:", after)
print("potential change:", after - before)
~~~

**Không kỳ vọng thế năng luôn giảm sau mọi lần truy cập.** Có thao tác làm Φ tăng và thao tác khác làm Φ giảm. Điều cần kiểm tra trong phân tích là:

~~~text
rotation_cost + potential_change
~~~

chứ không phải chỉ nhìn potential_change riêng lẻ.

Hàm tính potential ở trên tốn O(n) thời gian và O(n) bộ nhớ để lưu kích thước từng nút; nó là công cụ quan sát trong bài học, **không được gọi trong đường chạy lookup production**.

## 14. Insert và delete trong splay tree

Phân tích access lemma tập trung vào thao tác **splay một nút đã xác định**. Các phép cập nhật chuẩn cũng dùng splay để đưa vùng liên quan lên root.

### 14.1. Insert

Một cách chèn thông dụng:

1. Tìm vị trí như BST bình thường.
2. Nếu khóa đã tồn tại, splay nút đó lên root và xử lý theo chính sách khóa trùng.
3. Nếu khóa chưa tồn tại, tạo nút lá tại vị trí tìm được.
4. Splay nút mới lên root.

~~~text
insert(k):
    nếu cây rỗng:
        tạo root k
    ngược lại:
        tìm vị trí chèn như BST
        nếu gặp khóa k:
            splay nút đó
            return
        gắn nút mới vào vị trí lá
        splay nút mới
~~~

Một lần chèn riêng lẻ vẫn có thể đi qua đường dài O(n) trong cây lệch. Với thao tác splay chuẩn, chi phí khấu hao trên chuỗi thao tác được kiểm soát ở O(log n).

### 14.2. Delete

Để xóa khóa k:

1. Tìm k và splay nút tìm được lên root.
2. Nếu không tìm thấy, theo hợp đồng có thể splay nút cuối đã truy cập rồi báo không tồn tại.
3. Nếu tìm thấy, tách hai cây con trái L và phải R của root; đặt parent của hai gốc con thành None.
4. Nếu L rỗng, R trở thành root.
5. Nếu L không rỗng, đặt L làm cây hiện tại, splay **nút lớn nhất của L** lên root; nút này không có con phải.
6. Gắn R làm con phải của root mới.

~~~text
             k
           /   \
          L     R

Splay maximum(L):

          max(L)
          /    \
       phần L   R
~~~

Vì mọi khóa trong L nhỏ hơn k và mọi khóa trong R lớn hơn k, sau khi max(L) lên root, gắn R vào bên phải sẽ giữ bất biến BST.

Chi phí một lần delete riêng lẻ vẫn có thể tuyến tính. Cận khấu hao O(log n) là cận trên cho chuỗi thao tác của splay tree chuẩn, không phải lời hứa mỗi lần delete chạy worst-case logarithmic.

### 14.3. Vì sao dùng max(L) để nối?

Nút lớn nhất của L là phần tử đứng ngay trước k trong thứ tự inorder. Khi đưa nó lên root của L, nó không còn con phải; do đó có thể gắn R vào right mà không phá thứ tự:

~~~text
mọi khóa trong L < max(L) < mọi khóa trong R
~~~

Nếu dùng một nút tùy ý trong L, có thể vẫn còn một nhánh phải lớn hơn nút đó và việc gắn R sẽ ghi đè hoặc làm sai liên kết.

## 15. Splay tree so với AVL và red-black tree

| Tiêu chí | Splay tree | AVL tree | Red-black tree |
| --- | --- | --- | --- |
| Cách giữ cấu trúc | Tự điều chỉnh nút vừa truy cập bằng splay | Duy trì chênh lệch chiều cao theo bất biến AVL | Duy trì các quy tắc màu/đen-đỏ |
| Chiều cao tại mọi thời điểm | Có thể Θ(n) | O(log n) | O(log n) |
| Tìm kiếm riêng lẻ | Worst-case O(n) | Worst-case O(log n) | Worst-case O(log n) |
| Chi phí khấu hao thao tác chuẩn | O(log n) | Thường cũng O(log n), với cận worst-case | O(log n) worst-case |
| Thích nghi truy cập lặp | Có, nút vừa dùng được đưa lên root | Không tự đưa nút vừa truy cập lên root | Không tự đưa nút vừa truy cập lên root |
| Metadata cân bằng | Không cần height/color | Cần balance factor hoặc height | Cần màu và quy tắc sửa |
| Độ trễ từng thao tác | Có thể biến động mạnh | Có cận logarithmic | Có cận logarithmic |

### 15.1. Khi nào splay phù hợp?

- Truy cập có tính **locality**: một số khóa được dùng lặp lại trong khoảng thời gian gần nhau.
- Ứng dụng quan tâm tổng chi phí chuỗi thao tác hơn là giới hạn cứng cho từng request.
- Muốn cấu trúc tự điều chỉnh bằng rotation mà không lưu metadata cân bằng.

### 15.2. Khi nào nên chọn AVL hoặc red-black?

- Cần giới hạn worst-case O(log n) cho từng thao tác.
- Hệ thống có SLA độ trễ chặt, không thể chấp nhận một truy vấn Θ(n).
- Cần dự đoán ổn định độ sâu tìm kiếm.

Không có lựa chọn nào tốt nhất cho mọi workload. Hãy xem **phân bố truy cập, độ trễ tail, bộ nhớ, tần suất cập nhật và chi phí triển khai**.

## 16. Những cách hiểu sai về chi phí khấu hao

1. **“Amortized O(log n) nghĩa là mọi lần find O(log n).”** Sai. Một lần riêng lẻ có thể Θ(n).
2. **“Trung bình khấu hao là trung bình trên dữ liệu ngẫu nhiên.”** Sai. Phân tích khấu hao chặn chi phí của chuỗi thao tác theo bất đẳng thức, không cần giả định phân bố xác suất truy cập.
3. **“Splay tree luôn có chiều cao O(log n).”** Sai. Có thể tồn tại trạng thái lệch với chiều cao Θ(n).
4. **“Một truy vấn tuyến tính chứng minh access lemma sai.”** Sai. Nó có thể tiêu thụ thế năng đã tích lũy; định lý áp dụng cho chi phí khấu hao của chuỗi.
5. **“Thế năng là bộ nhớ hoặc dữ liệu thật được lưu trong cây.”** Sai. Φ là đại lượng toán học dùng để phân tích, không phải trường cần lưu trong mỗi nút.
6. **“Thế năng phải giảm sau mọi thao tác.”** Sai. Nó có thể tăng hoặc giảm; tổng thay đổi mới quan trọng.
7. **“Chỉ cần đếm rotation, không cần nói mô hình chi phí.”** Chưa đủ. Phải nêu có tính phép so sánh, tìm kiếm, cấp phát hay không; các khoản có cùng bậc nhưng hệ số có thể khác.
8. **“Zig-zig và zig-zag chỉ khác tên.”** Sai. Thứ tự rotation khác nhau và hình dạng cây con sau bước khác nhau.
9. **“Zig-zig xoay x trước.”** Sai. Zig-zig xoay p qua g trước, rồi x qua p.
10. **“Zig-zag xoay p trước.”** Sai. Zig-zag xoay x qua p, rồi x qua g.
11. **“Splay chỉ áp dụng khi tìm thấy khóa.”** Không nhất thiết. Nhiều cài đặt splay nút cuối cùng đã truy cập khi tìm kiếm thất bại.
12. **“Parent pointer có thể bỏ cập nhật trong rotation.”** Sai. Liên kết cha-con phải được cập nhật đồng bộ.
13. **“Một lần delete luôn O(log n).”** Sai ở worst-case; cận khấu hao áp dụng trên chuỗi thao tác.
14. **“O(log n) khấu hao đủ cho mọi hệ thống.”** Không. Hệ thống có deadline cho từng request có thể cần cấu trúc bảo đảm worst-case.

## 17. Quy trình phân tích một workload splay

Khi cân nhắc dùng splay tree:

1. **Xác định phép toán:** find, insert, delete, min/max hay duyệt theo thứ tự.
2. **Chọn mô hình chi phí:** đếm phép so sánh, rotation, cấp phát và thao tác con trỏ ở mức nào.
3. **Kiểm tra từng thao tác:** tìm đường đi có thể dài bao nhiêu trong trạng thái hiện tại?
4. **Xét cả chuỗi:** có truy cập lặp/locality không? Một thao tác đắt có làm thay đổi thế năng không?
5. **Dùng access lemma:** kiểm tra cận khấu hao O(log n) cho chuỗi splay chuẩn.
6. **Đo tail latency:** không chỉ đo throughput trung bình; quan sát p95/p99 và trường hợp cây lệch.
7. **So sánh cấu trúc thay thế:** AVL/red-black nếu cần worst-case logarithmic; hash map nếu chủ yếu cần exact lookup và không cần thứ tự.
8. **Kiểm tra bất biến sau rotation:** inorder không đổi, parent pointer đúng và root có parent None.

### 17.1. Một bảng ghi nhận thực nghiệm nên có

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số nút n | Kích thước dữ liệu |
| Độ sâu trước truy cập | Chi phí tìm kiếm tức thời |
| Số rotation | Công việc tái cấu trúc |
| Độ sâu sau truy cập | Hình dạng mới tại thời điểm kết thúc |
| Thay đổi Φ | Thế năng tăng/giảm bao nhiêu |
| Tổng phép so sánh và rotation | Chi phí thực tế theo mô hình đã chọn |
| p50/p95/p99 | Độ trễ phân bố, nhất là tail |

Đo một lần truy cập không đủ để kiểm chứng khấu hao. Cần ghi nhận **một chuỗi đủ dài**, cộng tổng chi phí và so với thế năng đầu/cuối.

## 18. Tự kiểm tra

**Câu 1.** Splay tree khác AVL ở bảo đảm chiều cao như thế nào?

**Câu 2.** Zig xảy ra khi nào và cần bao nhiêu rotation?

**Câu 3.** Phân biệt zig-zig và zig-zag theo quan hệ vị trí của x, p và g.

**Câu 4.** Trong zig-zig trái-trái, nút nào được xoay lên trước?

**Câu 5.** Vì sao một thao tác truy cập trong cây lệch có thể tốn Θ(n)?

**Câu 6.** Amortized O(log n) có phải worst-case O(log n) cho từng thao tác không?

**Câu 7.** Định nghĩa s(x) và rank r(x) trong phân tích thế năng.

**Câu 8.** Viết công thức thế năng Φ(T) của splay tree.

**Câu 9.** Vì sao Φ(T) không âm?

**Câu 10.** Phát biểu access lemma theo rank của root và nút x.

**Câu 11.** Với n khóa, tại sao r(root) = log2(n)?

**Câu 12.** Vì sao phải tính thế năng ban đầu khi suy ra tổng chi phí của chuỗi?

**Câu 13.** Nếu tìm kiếm thất bại, một cài đặt splay thường đưa nút nào lên root?

**Câu 14.** Trong delete, tại sao splay maximum của cây con trái lên root trước khi gắn cây con phải?

**Câu 15.** Khi nào nên ưu tiên AVL hoặc red-black thay cho splay?

**Câu 16.** Vì sao đo throughput trung bình chưa đủ để đánh giá splay trong hệ thống có SLA?

<details>
<summary>Gợi ý đáp án</summary>

1. Splay có thể cao Θ(n); AVL duy trì chiều cao O(log n).
2. Khi cha p của x là root; dùng một rotation để đưa x lên root.
3. Zig-zig: x và p cùng phía của p/g; zig-zag: x và p ở hai phía khác nhau.
4. Xoay p lên qua g trước, sau đó xoay x lên qua p.
5. Nút cần truy cập có thể nằm ở cuối một đường dài n−1 cạnh; splay cần số rotation tỷ lệ độ sâu.
6. Không. O(log n) là cận khấu hao trên chuỗi; một thao tác riêng lẻ vẫn có thể Θ(n).
7. s(x) là số nút trong cây con gốc x; r(x)=log2(s(x)).
8. **Φ(T)=Σ_x log2(s(x))**, tổng trên mọi nút.
9. Mọi cây con có ít nhất một nút, nên s(x)≥1 và log2(s(x))≥0.
10. Chi phí splay cộng thay đổi thế năng không quá **3(r(root)−r(x))+1** theo quy ước chuẩn.
11. Cây con của root chính là toàn cây, kích thước n.
12. Trạng thái ban đầu có thể đã tích lũy thế năng; thao tác đầu có thể dùng lượng credit ấy để trả chi phí lớn.
13. Nút cuối cùng đã được thăm trong quá trình tìm kiếm.
14. max(L) không có con phải; sau khi đưa lên root của L, có thể gắn R bên phải mà vẫn giữ mọi khóa trái nhỏ hơn mọi khóa phải.
15. Khi cần worst-case O(log n) cho từng thao tác hoặc SLA độ trễ chặt.
16. Một số truy vấn có thể Θ(n), làm p95/p99 xấu dù throughput trung bình vẫn tốt.

</details>

## Ghi nhớ

**Splay tree** giữ bất biến BST và tự đưa nút vừa truy cập lên root bằng các bước **zig, zig-zig, zig-zag**. Nó không duy trì chiều cao cân bằng nghiêm ngặt, nên một thao tác riêng lẻ vẫn có thể tốn **Θ(n)** trên cây lệch.

Phương pháp thế năng dùng **Φ(T)=Σ log2(s(x))** và access lemma để chứng minh chi phí khấu hao của một lần splay là **O(log n)**. Cận này áp dụng cho **chuỗi thao tác**, không phải worst-case của từng request; thế năng ban đầu và thay đổi thế năng giữa các thao tác là phần không thể bỏ qua. Chọn splay khi thích nghi truy cập và chi phí khấu hao phù hợp workload; chọn AVL/red-black khi cần cận worst-case logarithmic cho từng thao tác.
