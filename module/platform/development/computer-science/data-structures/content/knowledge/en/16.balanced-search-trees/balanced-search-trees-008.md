# Các trường hợp khôi phục sau khi xóa trong cây đỏ–đen

Trong cây tìm kiếm nhị phân thông thường, xóa một nút có thể chỉ cần nối cha của nó với một cây con hoặc đưa **successor** lên thay thế. Nhưng với **cây đỏ–đen (Red–Black Tree)**, việc xóa một nút đen còn có thể làm giảm số nút đen trên một đường đi từ gốc tới lá. Khi đó cây vẫn có thể giữ đúng thứ tự tìm kiếm, nhưng **không còn thỏa bất biến cân bằng màu**.

Để khôi phục, thuật toán dùng một trạng thái thường được gọi là **double black** (đen kép): một nút hoặc vị trí `NIL` mang thêm một đơn vị “đen” cần được xử lý. Tùy màu của anh em và hai cháu của nó, thuật toán áp dụng một trong bốn trường hợp: **đổi màu và xoay**, hoặc **đẩy phần đen thiếu lên cha**. Các trường hợp ở nhánh phải là ảnh gương của nhánh trái.

Bài thuộc chương **Cây tìm kiếm cân bằng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích **xóa trong cây đỏ–đen và các trường hợp fix-up**, chú trọng liên kết cha, gốc, nút `NIL`, màu và phép xoay.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu năm bất biến cơ bản của cây đỏ–đen và hiểu khái niệm **black-height**.
2. Giải thích vì sao xóa một nút đen có thể tạo ra vị trí **thiếu một nút đen**.
3. Phân biệt **nút bị xóa về mặt cấu trúc** với nút successor được đưa lên vị trí của nó.
4. Xác định đúng `x`, `y`, `y_original_color` và `x.parent` trong thuật toán xóa.
5. Phân tích bốn trường hợp fix-up khi `x` là con trái, cùng bốn trường hợp đối xứng khi `x` là con phải.
6. Giải thích cách recolor và rotate chuyển trạng thái double black hoặc đẩy nó lên cha.
7. Duy trì liên kết `root`, `parent`, `left`, `right` và sentinel `NIL`.
8. Hiểu cách cập nhật metadata bổ sung như `subtree_size` sau transplant và rotation.
9. Phân tích thời gian xóa `O(log n)` và kiểm thử đầy đủ các trường hợp khôi phục.

## 2. Năm bất biến của cây đỏ–đen

Một cây đỏ–đen là BST có thêm màu **đỏ (RED)** hoặc **đen (BLACK)** cho mỗi nút, cùng các lá rỗng `NIL` được xem là đen. Một cây hợp lệ phải thỏa:

1. Mỗi nút là đỏ hoặc đen.
2. Gốc là đen.
3. Mọi lá `NIL` đều đen.
4. Nếu một nút đỏ thì các con của nó đều đen (không có hai nút đỏ liên tiếp trên một đường).
5. Với mỗi nút, mọi đường đi từ nút đó tới các lá `NIL` bên dưới có **cùng số nút đen**.

```text
                 8(B)
                /    \
              3(R)   12(B)
              / \     / \
            NIL NIL 10(R) NIL
                    / \
                  NIL NIL

(B) = BLACK, (R) = RED
Mọi NIL đều BLACK.
```

### Black-height

**Black-height** của một nút là số nút đen trên một đường từ nút đó xuống một lá `NIL`, theo một quy ước đếm nhất quán. Một số định nghĩa không tính chính nút đang xét; một số mô tả tính cả `NIL`. Khi so sánh các đường đi, điều quan trọng là **mọi đường từ cùng một nút phải có cùng số đen**.

Ta có thể dùng quy ước:

- `NIL` có black-height bằng `1` (tính chính lá `NIL`).
- Với nút đen, black-height của nút lớn hơn black-height con một đơn vị.
- Với nút đỏ, black-height bằng black-height con.

Không cần thuộc một công thức đếm duy nhất; hãy giữ nhất quán khi kiểm tra đường đi.

## 3. Vì sao xóa nút đen tạo ra vấn đề?

Nếu xóa một nút đỏ, số nút đen trên mọi đường qua vị trí đó không đổi. Các bất biến màu còn lại thường vẫn được giữ, sau khi liên kết được nối đúng.

Nếu xóa một nút đen, đường đi qua vị trí của nó mất đi **một nút đen**. Những đường khác không mất nút đen đó, dẫn đến chênh lệch black-height. Thuật toán cần bù lại phần đen thiếu.

```text
Trước khi xóa:
                 P(B)
                /    \
             X(B)    W(B)
              |       |
             NIL     ...

Sau khi xóa nút đen tại vị trí X:
                 P(B)
                /    \
            NIL(?)    W(B)

Đường bên trái thiếu một BLACK so với đường bên phải.
```

Ký hiệu `NIL(?)` ở đây không có nghĩa sentinel đổi màu thành đỏ. Nó biểu diễn **vị trí thay thế đang mang thêm một đơn vị đen về mặt khái niệm**. Cách mô tả này giúp thuật toán giữ cân bằng black-height trong quá trình sửa.

### Nếu nút thay thế là đỏ thì sao?

Khi xóa một nút đen có đúng một con không rỗng trong cây đỏ–đen hợp lệ, con đó phải là đỏ. Chỉ cần đổi con thay thế thành đen là bù được nút đen vừa mất. Vòng fix-up không cần chạy.

Đây là lý do thuật toán theo dõi **màu ban đầu của nút thực sự bị lấy khỏi vị trí cũ**, không chỉ màu của nút được đưa lên vị trí mới.

## 4. Ba vai trò quan trọng trong RB-DELETE

Trong thuật toán xóa chuẩn, ba biến có ý nghĩa riêng:

| Biến | Ý nghĩa |
|---|---|
| `z` | Nút mà người dùng yêu cầu xóa |
| `y` | Nút thực sự bị tách khỏi vị trí cũ trong quá trình xóa |
| `x` | Cây con thay vào vị trí cũ của `y`; có thể là một nút thật hoặc `NIL` |

`y_original_color` lưu màu của `y` **trước khi** tách nó khỏi vị trí cũ. Nếu màu đó là đen, black-height tại vị trí cũ bị giảm và cần fix-up.

Trường hợp `z` có hai con:

- `y` là **minimum(z.right)**, tức successor inorder của `z`.
- `x = y.right`, vì successor không có con trái.
- `y` được đưa lên vị trí cũ của `z` và nhận màu của `z`.
- Nhưng quyết định có chạy fix-up hay không vẫn dựa vào **màu ban đầu của `y`**.

Đừng nhầm `z` với `y`: khi xóa nút hai con, đối tượng bị tách khỏi vị trí cũ để bù black-height là successor `y`, dù khóa yêu cầu xóa nằm ở `z`.

## 5. Bước cấu trúc: transplant trước, fix-up sau

Thuật toán xóa đỏ–đen có hai phần:

1. **BST deletion:** tìm nút thay thế, thay liên kết cha–con, cập nhật root và parent.
2. **RB delete fix-up:** nếu nút bị lấy khỏi vị trí cũ có màu đen, khôi phục black-height và các quy tắc màu.

Transplant thay nút `u` bằng cây con `v`:

```text
transplant(u, v):
    if u.parent == NIL:
        root = v
    else if u == u.parent.left:
        u.parent.left = v
    else:
        u.parent.right = v

    v.parent = u.parent
```

Trong mô hình sentinel, phép gán `v.parent` được thực hiện **kể cả khi `v` là `NIL`**. `NIL.parent` tạm lưu cha của vị trí thay thế để fix-up biết phải nhìn sibling ở đâu.

Nếu dùng `None` thay `NIL`, không thể gọi `x.parent` khi `x is None`; phải truyền riêng cha và phía trái/phải của vị trí thiếu. Hai cách biểu diễn đều có thể đúng, nhưng không nên trộn giả định của chúng.

## 6. Xóa nút có hai con: successor và màu ban đầu

Khi `z` có hai con, tìm `y = minimum(z.right)`. `y.left` chắc chắn là `NIL`, nhưng `y.right` có thể là nút thật hoặc `NIL`.

### Successor là con phải trực tiếp

Nếu `y.parent == z`:

1. `x = y.right`.
2. Gán `x.parent = y` (kể cả khi `x` là `NIL`).
3. Thay `z` bằng `y`.
4. Gắn `z.left` làm `y.left` và cập nhật parent.
5. Đặt `y.color = z.color`.

### Successor nằm sâu hơn

Nếu `y.parent != z`:

1. `x = y.right`.
2. Transplant `y` bằng `y.right`, đưa con phải của `y` lên vị trí cũ của `y`.
3. Gắn cây con phải cũ của `z` vào `y.right`.
4. Transplant `z` bằng `y`.
5. Gắn cây con trái cũ của `z` vào `y.left`.
6. Đặt `y.color = z.color`.

```text
        z                         y
       / \                       / \
      L   R       ─────▶        L   R'
         /                           \
        ...                           ...
       /
      y
       \
        x

y được tách khỏi vị trí cũ; x thay y tại vị trí đó.
y chuyển lên thay z và nhận màu cũ của z.
Fix-up phụ thuộc màu ban đầu của y.
```

Nếu `y_original_color` là đỏ, không mất black-height ở vị trí cũ. Nếu nó là đen, gọi `RB-DELETE-FIXUP(x)`.

## 7. Double black là gì?

**Double black** là cách diễn giải trạng thái mà `x` đang đại diện cho một vị trí có **thừa một đơn vị đen cần phân phối lại**. Nó không nhất thiết là một màu thứ ba được lưu trong node.

Trong cài đặt chuẩn, `x.color` vẫn là `BLACK`; “đen kép” nằm trong **ngữ nghĩa của vị trí** khi fix-up chạy. Thuật toán phải loại bỏ phần đen dư đó mà không làm mất các bất biến còn lại.

Mỗi vòng lặp xem:

- `x`: vị trí đang mang double black.
- `p = x.parent`: cha của vị trí đó.
- `w`: sibling của `x`.
- `near`: cháu gần `x` hơn, tức con của `w` ở cùng phía với `x`.
- `far`: cháu xa `x` hơn, tức con của `w` ở phía đối diện.

Nếu `x` là con trái:

```text
          p
         / \
        x   w
           / \
        near far

near = w.left
far  = w.right
```

Nếu `x` là con phải, hai phía được đảo lại:

```text
          p
         / \
        w   x
       / \
     far near

near = w.right
far  = w.left
```

Bốn trường hợp bên dưới trước hết mô tả `x` là con trái; cuối bài có bảng đối xứng để không nhầm hướng xoay.

## 8. Trường hợp 1: sibling màu đỏ

Giả sử `x` là con trái và sibling `w` là đỏ:

```text
             p(B)
            /    \
          x(BB)   w(R)
                 /   \
               a(B)  b(B)
```

Trong cây đỏ–đen hợp lệ, con của nút đỏ `w` phải đen. Ta thực hiện:

1. Đổi `w` thành đen.
2. Đổi `p` thành đỏ.
3. **Xoay trái tại `p`**.
4. Cập nhật lại `w = x.parent.right`.

```text
Sau xoay trái tại p:

              w(B)
             /    \
           p(R)    b(B)
          /   \
        x(BB)  a(B)
```

**Trường hợp 1 không trực tiếp loại bỏ double black.** Nó biến cấu hình thành một cấu hình tương đương có sibling mới màu đen, để tiếp tục xét trường hợp 2, 3 hoặc 4.

Điểm dễ nhầm: sau phép xoay, `p` trở thành con trái của `w`, còn sibling mới của `x` là nút `a` (cây con trái cũ của `w`). Vì thế phải **tính lại sibling**, không tiếp tục dùng biến `w` cũ.

## 9. Trường hợp 2: sibling đen, cả hai cháu đều đen

Giả sử `w` đen và cả `w.left`, `w.right` đều đen:

```text
             p(?)
            /    \
          x(BB)   w(B)
                 /   \
               a(B)  b(B)
```

Thao tác:

1. Đổi `w` thành đỏ.
2. Đặt `x = p`, tức **đẩy phần đen dư lên cha**.
3. Lặp lại nếu vị trí mới vẫn chưa phải root và vẫn mang trạng thái đen cần xử lý.

```text
Trước:                  Sau:
       p                     p(BB)
      / \                   /    \
   x(BB) w(B)              x?     w(R)
         / \                     / \
       B   B                   B   B
```

Vì sibling mất một nút đen trên cả hai nhánh của nó, số đen hai phía ở cấp `p` được cân bằng lại; phần thiếu được chuyển lên `p`.

Có hai kết quả:

- Nếu `p` là đỏ, vòng lặp dừng vì điều kiện yêu cầu `x` đen không còn đúng; cuối cùng tô `p` thành đen để hấp thụ phần đen dư.
- Nếu `p` là đen, phần thiếu tiếp tục được đẩy lên tổ tiên.

Đây là **trường hợp duy nhất có thể lặp qua nhiều cấp**, nên số vòng fix-up có thể là `O(log n)`.

## 10. Trường hợp 3: sibling đen, cháu gần đỏ, cháu xa đen

Giả sử `x` là con trái:

- `w` đen.
- `w.left` (cháu gần) đỏ.
- `w.right` (cháu xa) đen.

```text
             p(?)
            /    \
          x(BB)   w(B)
                 /   \
               a(R)  b(B)
```

Ta cần biến cháu gần thành cháu xa đỏ để áp dụng trường hợp 4:

1. Đổi `a` thành đen.
2. Đổi `w` thành đỏ.
3. **Xoay phải tại `w`**.
4. Cập nhật `w = x.parent.right`.

```text
Sau xoay phải tại w:

             p(?)
            /    \
          x(BB)   a(B)
                    \
                    w(R)
                   /
                 b(B)
```

Sau phép biến đổi, sibling mới là `a` (đen), cháu xa mới của `x` là `w` (đỏ). Ta chuyển sang **trường hợp 4**.

**Trường hợp 3 cũng không kết thúc fix-up một mình**; nó chỉ chuẩn hóa hình dạng để trường hợp 4 có thể xóa phần đen dư.

## 11. Trường hợp 4: sibling đen, cháu xa đỏ

Giả sử `x` là con trái và `w.right` (cháu xa) đỏ:

```text
             p(P)
            /    \
          x(BB)   w(B)
                 /   \
               a(?)  b(R)
```

Thực hiện:

1. Đặt `w.color = p.color`.
2. Đặt `p.color = BLACK`.
3. Đặt `w.right.color = BLACK` (cháu xa thành đen).
4. **Xoay trái tại `p`**.
5. Đặt `x = root` để kết thúc vòng lặp.

```text
Trước:                    Sau xoay trái tại p:

       p(P)                        w(P)
      /   \                       /   \
    x(BB)  w(B)                 p(B)   b(B)
          /   \                / \
        a(?)  b(R)          x(B) a(?)
```

Màu của `w` nhận màu cũ của cha, còn cha và cháu xa trở thành đen. Phép xoay phân phối lại cấu trúc sao cho black-height hai phía bằng nhau và **double black được loại bỏ**.

Sau trường hợp 4, thuật toán đặt `x = root` (hoặc kết thúc trực tiếp). Cuối hàm, tô `x` thành đen để bảo đảm root và nút thay thế đều đen.

## 12. Bốn trường hợp đối xứng khi x là con phải

Nếu `x` là con phải, sibling `w = x.parent.left`. Các vai trò gần/xa đảo hướng:

| Trường hợp | Khi `x` là con trái | Khi `x` là con phải |
|---|---|---|
| 1 — sibling đỏ | `w = parent.right`, xoay trái tại parent | `w = parent.left`, xoay phải tại parent |
| 2 — hai cháu đen | Tô `w` đỏ, `x = parent` | Giống hệt: tô `w` đỏ, `x = parent` |
| 3 — cháu gần đỏ, xa đen | `w.left` đỏ; xoay phải tại `w` | `w.right` đỏ; xoay trái tại `w` |
| 4 — cháu xa đỏ | `w.right` đỏ; xoay trái tại parent | `w.left` đỏ; xoay phải tại parent |

Nhớ theo quy tắc:

- **Case 1:** xoay tại cha theo hướng về phía sibling đỏ.
- **Case 3:** xoay tại sibling theo hướng ngược lại để đưa cháu đỏ ra xa.
- **Case 4:** xoay tại cha về phía sibling, dùng cháu xa đỏ để hấp thụ double black.

Không cần học thuộc tám hình rời rạc nếu nắm được khái niệm **near/far** và phản chiếu trái–phải.

## 13. Mã giả RB-DELETE-FIXUP

Mã giả dưới đây dùng sentinel `NIL` màu đen, có `left`, `right` trỏ về chính nó. Nó mô tả đầy đủ nhánh `x` là con trái và nhánh đối xứng:

```text
RB-DELETE-FIXUP(T, x):
    while x != T.root and x.color == BLACK:
        if x == x.parent.left:
            w = x.parent.right

            // Case 1: sibling đỏ
            if w.color == RED:
                w.color = BLACK
                x.parent.color = RED
                LEFT-ROTATE(T, x.parent)
                w = x.parent.right

            // Case 2: sibling đen, hai cháu đen
            if w.left.color == BLACK and w.right.color == BLACK:
                w.color = RED
                x = x.parent
            else:
                // Case 3: cháu xa đen, cháu gần đỏ
                if w.right.color == BLACK:
                    w.left.color = BLACK
                    w.color = RED
                    RIGHT-ROTATE(T, w)
                    w = x.parent.right

                // Case 4: cháu xa đỏ
                w.color = x.parent.color
                x.parent.color = BLACK
                w.right.color = BLACK
                LEFT-ROTATE(T, x.parent)
                x = T.root
        else:
            w = x.parent.left

            // Case 1 đối xứng
            if w.color == RED:
                w.color = BLACK
                x.parent.color = RED
                RIGHT-ROTATE(T, x.parent)
                w = x.parent.left

            // Case 2 đối xứng
            if w.right.color == BLACK and w.left.color == BLACK:
                w.color = RED
                x = x.parent
            else:
                // Case 3 đối xứng
                if w.left.color == BLACK:
                    w.right.color = BLACK
                    w.color = RED
                    LEFT-ROTATE(T, w)
                    w = x.parent.left

                // Case 4 đối xứng
                w.color = x.parent.color
                x.parent.color = BLACK
                w.left.color = BLACK
                RIGHT-ROTATE(T, x.parent)
                x = T.root

    x.color = BLACK
```

Trong mỗi nhánh, case 1 có thể được thực hiện trước rồi thuật toán xét case 2/3/4 với sibling mới. Case 3 cũng chuyển tiếp sang case 4 trong cùng vòng lặp. Case 2 có thể lặp lên cha.

Trong một cây đỏ–đen hợp lệ, trạng thái fix-up có `x` đen và chưa phải root không thể có sibling `NIL` trong tình huống cần recolor case 2; nếu cả `x` và sibling đều là `NIL` thì black-height trước khi xóa đã không hợp lệ. Sentinel luôn phải được giữ **màu đen**; không dùng một cấu trúc đầu vào sai để suy ra cần tô sentinel đỏ.

## 14. Mã giả RB-DELETE: xác định đúng x và màu cần fix

```text
RB-DELETE(T, z):
    y = z
    y_original_color = y.color

    if z.left == T.NIL:
        x = z.right
        RB-TRANSPLANT(T, z, z.right)

    else if z.right == T.NIL:
        x = z.left
        RB-TRANSPLANT(T, z, z.left)

    else:
        y = TREE-MINIMUM(z.right)
        y_original_color = y.color
        x = y.right

        if y.parent == z:
            x.parent = y
        else:
            RB-TRANSPLANT(T, y, y.right)
            y.right = z.right
            y.right.parent = y

        RB-TRANSPLANT(T, z, y)
        y.left = z.left
        y.left.parent = y
        y.color = z.color

    if y_original_color == BLACK:
        RB-DELETE-FIXUP(T, x)

    // Root phải đen; thường fix-up đã bảo đảm điều này.
    T.root.color = BLACK
```

Nếu cây rỗng dùng `T.root = T.NIL`, sentinel cũng đen nên phép gán cuối vẫn hợp lệ. Một cài đặt có root `None` cần điều kiện hóa riêng.

### Vì sao điều kiện dùng y_original_color?

Trong trường hợp hai con, `y` nhận màu `z.color` khi được đưa lên vị trí `z`. Nhưng vị trí cũ của `y` mới là nơi bị rút đi một nút. Nếu `y` ban đầu đen, black-height ở vị trí cũ giảm một; nếu `y` ban đầu đỏ, không giảm black-height. Do đó:

```text
Fix-up condition = y_original_color == BLACK
Không phải:
    z.color == BLACK
Không phải:
    y.color sau khi đã nhận màu của z
```

Đây là một trong những lỗi triển khai phổ biến nhất.

## 15. Sentinel NIL và con trỏ parent

Nhiều cài đặt RB tree dùng một sentinel chung `NIL` thay cho mọi con rỗng:

- `NIL.color = BLACK`.
- `NIL.left = NIL`, `NIL.right = NIL` (hoặc quy ước tương đương).
- `root.parent = NIL`.
- Mọi `left/right` không có con trỏ tới nút thật đều trỏ tới `NIL`.

Lợi ích: code fix-up có thể đọc `w.left.color` hoặc `w.right.color` mà không phải kiểm tra `None` trước.

### Tại sao NIL.parent cần được cập nhật?

Khi `x` là `NIL`, fix-up vẫn cần biết:

- `x` đang là con trái hay con phải của ai?
- sibling `w` của vị trí `x` là nút nào?

Do đó `transplant(u, v)` đặt `v.parent = u.parent` **kể cả khi `v` là sentinel**. Nếu bỏ qua phép gán này, khi xóa một lá đen, `x=NIL` không thể xác định đúng cha để chạy các trường hợp fix-up.

### Không nên sửa parent của NIL trong mọi phép xoay

Với một sentinel dùng chung, các phép xoay chỉ nên cập nhật parent của **con thật** được chuyển vị trí. Ví dụ trong `LEFT-ROTATE(x)`, khi chuyển `y.left` thành `x.right`, chỉ đặt `y.left.parent = x` nếu `y.left != NIL`. Nếu `y.left` là sentinel, không nên ghi đè `NIL.parent` một cách tùy tiện vì sentinel có thể đang đại diện cho vị trí `x` mà fix-up cần theo dõi.

Nói ngắn gọn:

- **Transplant:** cần đặt parent của replacement, kể cả `NIL`, để fix-up theo dõi vị trí rỗng.
- **Rotation:** cập nhật parent cho các nút thật được chuyển; không ghi đè parent của sentinel chung qua một cạnh không liên quan.

Một thiết kế khác dùng `None` và truyền riêng `(x, parent, is_left)` cũng hợp lệ, nhưng phải thực hiện nhất quán trong toàn bộ fix-up.

## 16. Giữ đúng root và liên kết cha trong rotation

Xoay trái tại `x`:

```text
Trước:                    Sau:
       x                         y
      / \                       / \
     A   y                     x   C
        / \                   / \
       B   C                 A   B
```

Các liên kết phải đổi:

1. `x.right = y.left`.
2. Nếu `y.left` là nút thật, đặt `y.left.parent = x`.
3. `y.parent = x.parent`.
4. Nếu `x` là root, `root = y`; nếu không, thay đúng liên kết con của cha `x` bằng `y`.
5. `y.left = x`.
6. `x.parent = y`.

Xoay phải là phép đối xứng. Trong cả hai:

- Không được quên thay `root` khi xoay tại root.
- Không được gắn `y` vào nhầm phía của cha cũ.
- Không được quên cập nhật parent của nút trung gian `B`.
- Nếu có metadata `subtree_size`, height hoặc tổng hợp, phải tính lại theo thứ tự **nút bị đẩy xuống trước, nút được đưa lên sau**.

## 17. Metadata bổ sung khi xóa và xoay

Cây đỏ–đen cơ bản chỉ cần màu và liên kết. Nhưng một ứng dụng có thể lưu thêm:

| Metadata | Cập nhật khi xóa |
|---|---|
| `tree.size` | Giảm đúng một khi xóa thành công |
| `subtree_size` | Sửa đường bị rút nút; cập nhật lại ở mỗi rotation |
| `height` | Tính lại các nút bị ảnh hưởng; RB tree không dùng height làm điều kiện cân bằng |
| `sum`, `min`, `max` | Tính lại các tổ tiên của vùng cấu trúc đổi |
| `black_height` lưu sẵn | Cần duy trì theo định nghĩa cụ thể; nhiều cài đặt không lưu riêng |
| `parent` | Bắt buộc cập nhật ở transplant và rotation |
| `root` | Bắt buộc cập nhật nếu transplant/rotation tác động root |

### Cập nhật subtree_size trong rotation

Với xoay trái:

- `x` bị đẩy xuống dưới, nhận cây con `B` làm con phải.
- `y` được đưa lên trên, nhận `x` làm con trái.

Sau khi nối xong:

1. Tính lại `subtree_size(x)` từ `x.left` và `x.right`.
2. Tính lại `subtree_size(y)` từ `y.left` và `y.right`.

Các tổ tiên phía trên vẫn chứa **cùng tập nút** trước và sau rotation, nên `subtree_size` của chúng không đổi chỉ vì phép xoay. Nhưng thao tác xóa trước đó đã làm giảm kích thước; đường tổ tiên chịu ảnh hưởng của thao tác xóa vẫn phải được cập nhật.

### Recolor không thay đổi kích thước cây con

Đổi màu không làm thay đổi số nút hoặc quan hệ cha–con, nên `subtree_size`, tổng khóa và height không đổi chỉ vì recolor. Nếu hệ thống lưu **black-height** như metadata, recolor có thể làm giá trị đó thay đổi và cần xử lý riêng.

## 18. Loop invariant của delete fix-up

Trong vòng lặp `RB-DELETE-FIXUP`, ta duy trì một ý tưởng:

1. `x` đang đại diện cho vị trí có **một đơn vị đen dư/thiếu cần phân phối**.
2. Mọi bất biến đỏ–đen khác vẫn được giữ, ngoại trừ yêu cầu black-height trên các đường đi qua `x`.
3. Các liên kết BST và quan hệ cha–con vẫn hợp lệ.
4. Cấu trúc cây vẫn không có chu trình và root/sentinel vẫn được liên kết đúng.

Mỗi trường hợp có tác dụng:

| Trường hợp | Tác dụng lên trạng thái double black |
|---|---|
| Case 1 | Đổi hình dạng để sibling trở thành đen; tiếp tục phân loại |
| Case 2 | Đẩy double black lên cha; có thể lặp |
| Case 3 | Đổi hình dạng để cháu xa trở thành đỏ; tiếp tục Case 4 |
| Case 4 | Dùng cháu xa đỏ và rotation để loại bỏ double black |

Vòng lặp kết thúc khi `x` trở thành root, `x` là đỏ và được tô đen, hoặc Case 4 loại bỏ trạng thái thiếu đen. Cuối cùng `x.color = BLACK` bảo đảm nút tại vị trí đó đen và root đen.

## 19. Độ phức tạp của xóa Red–Black

Cây đỏ–đen bảo đảm chiều cao `h = O(log n)`. Vì vậy:

| Công việc | Chi phí |
|---|---:|
| Tìm nút cần xóa | `O(log n)` |
| Tìm successor | `O(log n)` |
| Transplant và cập nhật liên kết cơ sở | `O(1)` phép gán |
| Vòng fix-up | `O(log n)` |
| Recolor | `O(log n)` trong trường hợp lặp Case 2 |
| Rotation | Tối đa 3 lần trong thuật toán xóa chuẩn |
| Cập nhật metadata dọc đường | `O(log n)` nếu tính lại mỗi nút trong `O(1)` |

Do đó:

\[
\boxed{T_{\mathrm{delete}}=O(\log n).}
\]

Fix-up có thể đi lên nhiều tầng qua Case 2, nhưng mỗi lần chỉ chuyển `x` lên cha một mức. Case 1/3 chuẩn hóa để đi tiếp, Case 4 kết thúc. Vì chiều cao cây là logarithmic, tổng số vòng lặp là `O(log n)`.

Thuật toán fix-up chuẩn dùng **không quá ba phép xoay** trong một lần xóa; số lần recolor có thể nhiều hơn vì Case 2 lan truyền lên tổ tiên.

Nếu lưu metadata bổ sung và mỗi lần recompute là `O(1)`, chi phí cập nhật theo các đường tổ tiên vẫn là `O(log n)`. Nếu metadata đòi hỏi quét toàn bộ cây con hoặc gọi một phép tính tốn kém, chi phí thực tế có thể cao hơn cận cơ bản.

## 20. Bộ kiểm tra bất biến sau xóa

Sau mỗi thao tác xóa trong môi trường phát triển, nên kiểm tra:

1. Root là `NIL` hoặc màu đen.
2. `root.parent` là `NIL`.
3. Mọi `NIL` đều đen.
4. Mỗi con thật có `parent` trỏ về đúng cha.
5. Không có nút đỏ nào có con đỏ.
6. Mọi đường từ mỗi nút tới các lá `NIL` có black-height bằng nhau.
7. Thứ tự BST đúng trên toàn bộ cây.
8. `tree.size` bằng số nút thật đi tới được từ root.
9. Metadata bổ sung khớp giá trị tính lại.

Mã giả kiểm tra black-height:

```text
check(node, lower, upper, expected_parent):
    if node == NIL:
        return 1  // NIL đen theo quy ước đếm ở bài.

    assert node.parent == expected_parent
    assert lower < node.key < upper

    if node.color == RED:
        assert node.left.color == BLACK
        assert node.right.color == BLACK

    left_bh = check(node.left, lower, node.key, node)
    right_bh = check(node.right, node.key, upper, node)

    assert left_bh == right_bh
    return left_bh + (1 if node.color == BLACK else 0)
```

Đây là mã giả cho khóa phân biệt và comparator thứ tự thông thường. Khi dùng sentinel chung, phải tránh xem `NIL.parent` là parent cố định của mọi lá; trong quá trình fix-up nó chỉ đại diện cho **vị trí NIL đang được xử lý**. Bộ kiểm tra cấu trúc tổng quát nên kiểm tra parent của nút thật, còn `NIL` được xử lý theo quy ước sentinel.

Chi phí kiểm tra toàn cây là `O(n)` thời gian và `O(h)` stack nếu đệ quy, hoặc `O(n)` stack nếu dùng cấu trúc tường minh trong trường hợp xấu. Đây là chi phí kiểm thử, không cộng vào mỗi lần xóa trong triển khai sản phẩm.

## 21. Các trường hợp kiểm thử xóa cần có

| Trường hợp | Điều cần xác minh |
|---|---|
| Xóa nút đỏ lá | Không cần fix-up; parent và size đúng |
| Xóa nút đen lá | Fix-up xử lý vị trí `NIL` và parent của sentinel |
| Xóa nút đen có con đỏ | Con thay thế được tô đen |
| Xóa root | Root mới đen, parent là `NIL` |
| Xóa nút hai con, successor trực tiếp | `x.parent` được đặt đúng về successor |
| Xóa nút hai con, successor sâu | Con phải của successor thay đúng vị trí cũ |
| Case 1 | Sibling đỏ, xoay và cập nhật sibling mới |
| Case 2 | Hai cháu đen, double black lan lên cha |
| Case 3 | Cháu gần đỏ, cháu xa đen, xoay tại sibling |
| Case 4 | Cháu xa đỏ, xoay tại cha và kết thúc |
| Các case đối xứng | Thử khi `x` là con phải |
| Xóa khóa không tồn tại | Không đổi root, size, màu và liên kết |
| Xóa liên tiếp tới cây rỗng | Không còn nút thật, root bằng `NIL` |

Một bộ test tốt không chỉ tạo một cây cho mỗi case; cần thử **cả hai hướng trái/phải**, và cả tình huống Case 1 chuyển tiếp sang Case 2, 3 hoặc 4.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Dùng màu của `z` để quyết định fix-up | Bỏ qua việc successor bị lấy khỏi vị trí cũ là đen | Dùng `y_original_color` |
| Quên `x = y.right` trong trường hợp hai con | Fix-up xử lý sai vị trí thiếu đen | `x` là cây con thay vị trí cũ của successor |
| Successor sâu: quên transplant `y` bằng `y.right` | Mất cây con phải của successor hoặc tạo liên kết sai | Tách successor trước rồi mới nối cây con phải của `z` |
| Successor trực tiếp: quên `x.parent = y` | `x=NIL` không biết cha để fix-up | Gán parent cả khi `x` là sentinel |
| Quên đặt `y.color = z.color` | Vị trí mới có màu sai, phá black-height | Successor nhận màu của nút bị thay |
| Case 1 không tính lại sibling sau rotation | Các case sau dùng nhầm nút | Gán lại `w = x.parent.right/left` |
| Nhầm near và far nephew | Xoay sai hướng hoặc kết thúc sai | Xác định near/far theo phía của `x` |
| Case 3 dùng rotation tại parent | Không đưa cháu gần thành cháu xa | Xoay tại sibling |
| Case 4 không chuyển màu cha cho sibling | Black-height sau xoay sai | `w.color = parent.color`, parent và far nephew thành đen |
| Quên nhánh đối xứng | Xóa phía phải có thể sai | Đổi trái/phải và đổi hướng xoay nhất quán |
| Tô sentinel `NIL` thành đỏ | Phá bất biến mọi lá đen | Giữ `NIL` luôn đen |
| Transplant bỏ qua `NIL.parent` | Fix-up không biết cha của vị trí rỗng | Đặt parent cho replacement sentinel |
| Rotation ghi đè parent của sentinel chung | Vị trí `x=NIL` có thể mất parent cần thiết | Chỉ cập nhật parent của con thật trong rotation |
| Chỉ kiểm tra BST order | Cây có thể đúng thứ tự nhưng sai black-height | Kiểm tra đầy đủ các bất biến màu |
| Quên cập nhật subtree_size sau rotation | Rank/select trả kết quả sai | Recompute nút bị đẩy xuống rồi nút được đưa lên |

## 23. Bài tập vận dụng

**Bài 1 — Vì sao màu ban đầu quan trọng?** Khi xóa nút `z` có hai con, successor `y` ban đầu màu đen nhưng được chuyển lên vị trí `z` và nhận màu đỏ. Có cần fix-up không?

**Gợi ý:** Có. Vị trí cũ của `y` mất một nút đen; quyết định dựa vào `y_original_color`, không dựa vào màu mới của `y`.

**Bài 2 — Nút thay thế đỏ.** Nếu `y_original_color` là đen và `x` là nút đỏ, cần làm gì để khôi phục black-height?

**Gợi ý:** Tô `x` thành đen. Nó hấp thụ phần đen thiếu; vòng while không cần chạy.

**Bài 3 — Case 1.** `x` là con trái và sibling đỏ. Sau khi tô sibling đen, cha đỏ và xoay trái tại cha, vì sao phải tính lại sibling?

**Gợi ý:** Rotation đưa sibling cũ lên trên; sibling mới của `x` là cây con trái cũ của sibling đỏ.

**Bài 4 — Case 2.** Sibling đen và hai cháu đen. Điều gì xảy ra với double black?

**Gợi ý:** Tô sibling đỏ rồi chuyển `x` lên cha. Phần đen dư được đẩy lên một mức và có thể tiếp tục lặp.

**Bài 5 — Case 3.** `x` là con trái, sibling đen, cháu gần đỏ và cháu xa đen. Xoay ở đâu và theo hướng nào?

**Gợi ý:** Tô cháu gần đen, sibling đỏ rồi xoay phải tại sibling; sau đó cấu hình trở thành Case 4.

**Bài 6 — Case 4.** `x` là con trái và cháu xa của sibling đỏ. Phép xoay cuối cùng thực hiện ở đâu?

**Gợi ý:** Đổi màu sibling theo màu cha, tô cha và cháu xa đen, rồi xoay trái tại cha.

**Bài 7 — Nhánh đối xứng.** Khi `x` là con phải, sibling nằm ở đâu và cháu xa là con nào của sibling?

**Gợi ý:** Sibling là `parent.left`; cháu xa là `sibling.left`.

**Bài 8 — Sentinel.** Tại sao transplant phải cập nhật `NIL.parent` khi `x=NIL`?

**Gợi ý:** Fix-up cần biết cha và phía của vị trí rỗng để tìm sibling.

**Bài 9 — Successor sâu.** `y` là minimum của `z.right`, có con phải `x`. Sau khi tách `y`, nút nào thay `y` ở vị trí cũ?

**Gợi ý:** `x=y.right`; transplant `y` bằng `x` trước khi đưa `y` lên vị trí `z`.

**Bài 10 — Độ phức tạp.** Vì sao Case 2 có thể lặp `O(log n)` lần nhưng số rotation trong xóa RB chuẩn vẫn không quá ba?

**Gợi ý:** Case 2 chỉ đẩy trạng thái lên cha, không xoay. Các case 1/3 chuẩn hóa và Case 4 kết thúc; chiều cao cây là `O(log n)`.

**Bài 11 — Metadata.** Sau một phép xoay trái trong fix-up, nếu lưu `subtree_size`, nên tính lại nút nào trước?

**Gợi ý:** Nút bị đẩy xuống (`x`) trước, rồi nút được đưa lên (`y`), vì size của `y` phụ thuộc size mới của `x`.

**Bài 12 — Kiểm thử.** Một cây vẫn có inorder traversal tăng dần sau xóa. Điều đó đã chứng minh cây đỏ–đen hợp lệ chưa?

**Gợi ý:** Chưa. Còn phải kiểm tra root đen, NIL đen, không có hai nút đỏ liên tiếp và black-height bằng nhau trên mọi đường.

## 24. Checklist trước khi kết thúc thao tác xóa

Sau khi xóa một nút khỏi cây đỏ–đen, hãy xác nhận:

1. **Nút thực sự bị lấy khỏi vị trí cũ là ai?** `z` hay successor `y`?
2. **Màu ban đầu đã lưu chưa?** `y_original_color` có được ghi trước khi đổi màu?
3. **x đúng chưa?** `x` có phải cây con thay thế vị trí cũ của `y`?
4. **Successor sâu:** `y.right` có được transplant vào vị trí cũ của `y`?
5. **Successor trực tiếp:** `x.parent` có được đặt thành `y`, kể cả `x=NIL`?
6. **Màu successor:** `y.color` có nhận màu cũ của `z`?
7. **Root:** transplant/rotation có cập nhật `T.root` và bảo đảm root đen?
8. **Parent/child:** mọi liên kết hai chiều có khớp?
9. **Sentinel:** `NIL` luôn đen; parent của vị trí `x=NIL` có đúng?
10. **Case 1:** sau xoay sibling đỏ, đã tính lại sibling chưa?
11. **Case 2:** hai cháu đen có làm `x` chuyển lên cha?
12. **Case 3:** có xoay tại sibling đúng hướng để đưa cháu đỏ ra xa?
13. **Case 4:** có đổi màu và xoay tại cha để kết thúc double black?
14. **Đối xứng:** đã xử lý đủ trường hợp `x` là con phải?
15. **Metadata:** size, subtree_size, height hoặc aggregate đã được cập nhật sau transplant/rotation?
16. **Bất biến cuối:** BST order, màu, black-height, root, parent và số nút đều hợp lệ?

## 25. Tổng kết

Xóa trong cây đỏ–đen gồm **một bước thay đổi cấu trúc BST** và, khi nút bị lấy khỏi vị trí cũ là đen, **một bước fix-up black-height**. Với nút hai con, successor được đưa lên vị trí nút cần xóa; `y_original_color` mới là màu quyết định có cần fix-up. `x` đại diện cho vị trí thay thế, kể cả khi đó là sentinel `NIL`, nên parent của `NIL` phải được giữ đủ để thuật toán xác định sibling.

Bốn trường hợp fix-up có một mục tiêu rõ ràng: **Case 1** đổi hình dạng để sibling thành đen; **Case 2** đẩy double black lên cha; **Case 3** biến cháu gần đỏ thành cháu xa đỏ; **Case 4** dùng cháu xa đỏ, recolor và xoay để loại bỏ phần đen dư. Khi `x` ở nhánh phải, các vai trò và hướng xoay được phản chiếu.

Với chiều cao `O(log n)`, thao tác xóa Red–Black tree có thời gian `O(log n)`; vòng fix-up có thể lặp qua nhiều tầng ở Case 2 nhưng số rotation của thuật toán chuẩn bị chặn bởi một hằng số. Để triển khai đúng, phải giữ đồng thời **thứ tự BST, màu, black-height, root, parent, sentinel và metadata phụ**. Chỉ kiểm tra thứ tự inorder là chưa đủ để chứng minh cây đã được khôi phục.
