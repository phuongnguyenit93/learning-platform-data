# Quyền sở hữu cây con và những thay đổi ảnh hưởng nhiều nút

Giả sử một ứng dụng quản lý sơ đồ tổ chức có cây: giám đốc `R` quản lý phòng `A` và `B`; trong phòng `A` có nhóm `X` với 200 nhân viên nằm ở nhiều cấp bên dưới. Khi chuyển **cả nhóm `X`** sang phòng `B`, ta có thể chỉ cần gỡ một liên kết rồi gắn một liên kết mới. Nhưng liệu thời gian xử lý thực sự luôn là `O(1)`? Điều gì xảy ra với **nút cha, độ sâu, kích thước cây con, quyền sở hữu bộ nhớ và những tham chiếu đang giữ các nút bên trong `X`**?

Đó là trọng tâm của bài: **một thay đổi cục bộ ở các cạnh của cây có thể ảnh hưởng đến rất nhiều nút và bất biến phụ trợ**. Nếu chỉ đếm số phép gán con trỏ, ta dễ bỏ sót công việc cập nhật metadata, kiểm tra chu trình và giải phóng tài nguyên.

Bài thuộc chương **Cây cơ bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán. Ở đây, ta tìm hiểu **quyền sở hữu cây con (subtree ownership)**, cách tách–gắn–di chuyển–xóa cây con và tác động của chúng đến toàn bộ cấu trúc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu các bất biến của **cây có gốc** và giải thích thế nào là một **cây con**.
2. Phân biệt **liên kết cha–con về mặt logic** với **quyền sở hữu và trách nhiệm giải phóng bộ nhớ**.
3. Thực hiện các thao tác **detach**, **attach**, **reparent/move**, **clone** và **delete subtree** mà không tạo chu trình hoặc nhiều cha ngoài ý muốn.
4. Phân biệt chi phí **đổi liên kết `O(1)`** với cập nhật **`O(h)` trên tổ tiên** và **`O(k)` trên các nút của cây con**.
5. Duy trì metadata như `parent`, `subtree_size`, `depth` và `height` sau một thao tác chuyển cây con.
6. Giải thích sự khác nhau giữa **sở hữu duy nhất**, **tham chiếu không sở hữu**, **sở hữu chia sẻ** và một cấu trúc **DAG**.
7. Phân tích ví dụ Python và C++ dùng `std::unique_ptr` để thể hiện quyền sở hữu một cây con.

## 2. Mô hình cây có gốc và các bất biến

**Cây có gốc (rooted tree)** là một cấu trúc liên kết các nút thành một hệ phân cấp. Với cây không rỗng:

- Có đúng **một nút gốc (root)**.
- Gốc **không có cha**.
- Mỗi nút khác gốc có **đúng một cha**.
- Mỗi nút đều **đi tới được từ gốc** bằng đường đi theo các cạnh cha → con.
- Không có chu trình; giữa gốc và mỗi nút có **một đường đi duy nhất**.

Ví dụ:

```text
                   R                    depth(R)=0
                 /   \
                A     B                 depth(A)=depth(B)=1
               / \     \
              X   Y     Z               depth(X)=depth(Y)=depth(Z)=2
             / \
            P   Q                      depth(P)=depth(Q)=3

root = R
parent(X) = A
children(A) = [X, Y]
```

Cây này có `n=8` nút và `n-1=7` cạnh. Con số `n-1` đúng cho **một cây liên thông có gốc** với mỗi nút khác gốc có đúng một cha.

### Bất biến đối với con trỏ hai chiều

Nếu mỗi nút có cả `parent` và danh sách `children`, cần giữ:

1. Nếu `v` thuộc `children(u)` thì `parent(v) = u`.
2. Nếu `parent(v) = u` thì `v` phải xuất hiện **đúng một lần** trong `children(u)`.
3. `parent(root) = null`.
4. Không được gắn một nút vào **chính nó** hoặc vào **bất cứ hậu duệ nào của nó**.
5. Tập các nút đi được từ gốc đúng với tập các nút được quản lý trong cây đó.

Bất biến 1–2 đòi hỏi cập nhật **cả hai phía của quan hệ cha–con** nếu cấu trúc có lưu cả hai. Chỉ thêm con vào `children` mà quên đổi `parent`, hoặc ngược lại, sẽ khiến các thuật toán đi lên và đi xuống nhìn thấy hai cây khác nhau.

## 3. Cây con là gì?

Với một nút `v`, **cây con gốc `v`** (subtree rooted at `v`) gồm:

- Chính nút `v`.
- Tất cả hậu duệ của `v`, ở mọi độ sâu.
- Các cạnh giữa những nút đó.

Ví dụ, cây con gốc `X` là:

```text
      X
     / \
    P   Q

subtree(X) = {X, P, Q}
subtree_size(X) = 3
```

Ký hiệu `k=|subtree(v)|` là **số nút của cây con sẽ được thao tác**. Nếu `v` là một lá thì `k=1`; nếu `v` là gốc thì `k=n`.

Khi **di chuyển `X`**, các nút `P` và `Q` vẫn thuộc cây con của `X`. Nếu quyền sở hữu được tổ chức theo cạnh cha → con, việc chuyển quyền sở hữu của **nút gốc cây con** có thể kéo theo quyền sở hữu **toàn bộ hậu duệ** mà không cần nối lại từng cạnh nội bộ.

Đây là một tính chất quan trọng: **một cây con có thể được xem là một đơn vị cấu trúc**, nhưng các dữ liệu phụ thuộc vào vị trí của nó trong cây lớn hơn có thể phải tính lại.

## 4. Quyền sở hữu khác với tham chiếu và liên kết cha

Trong lập trình, từ “sở hữu” có ít nhất hai tầng ý nghĩa cần phân biệt:

**Quan hệ cấu trúc (logical parent–child).** Nút `A` là cha của `X` vì cây lưu cạnh `A → X`. Điều này cho biết đường đi và thứ tự phân cấp, nhưng tự nó chưa nói **ai chịu trách nhiệm giải phóng bộ nhớ**.

**Quyền sở hữu tài nguyên (memory/resource ownership).** Một đối tượng hoặc thành phần có trách nhiệm duy trì vòng đời của một nút và giải phóng nó đúng lúc. Trong thiết kế **sở hữu duy nhất**, một nút được một chủ sở hữu trực tiếp quản lý; khi chủ sở hữu bị hủy, các nút con do nó sở hữu có thể bị hủy theo.

```text
Mô hình sở hữu duy nhất:

Tree.root ──owns──▶ R
                   ├──owns──▶ A
                   │          ├──owns──▶ X
                   │          │          ├──owns──▶ P
                   │          │          └──owns──▶ Q
                   │          └──owns──▶ Y
                   └──owns──▶ B
                              └──owns──▶ Z

X.parent ──borrows/references──▶ A
```

Trong sơ đồ này, cạnh từ `A` đến `X` có thể là **con trỏ sở hữu**, còn `X.parent` có thể chỉ là **tham chiếu không sở hữu** để đi ngược lên cha. Nếu cả hai chiều cùng là tham chiếu sở hữu chia sẻ, rất dễ tạo **chu trình sở hữu**, làm tài nguyên không được thu hồi bằng cơ chế đếm tham chiếu đơn giản.

### Ba loại quan hệ cần phân biệt

| Quan hệ | Có chịu trách nhiệm vòng đời? | Ví dụ |
|---|---|---|
| **Owning reference** | Có | `unique_ptr<Node>` từ cha đến con |
| **Non-owning reference** | Không | `Node* parent` trỏ ngược lên cha; iterator hoặc handle mượn |
| **Shared ownership** | Nhiều chủ cùng góp quyền sở hữu | `shared_ptr` hoặc `Rc`, cần đặc biệt chú ý chu trình |

Không phải ngôn ngữ nào cũng biểu diễn những quan hệ này bằng kiểu tường minh. Trong Python, `parent` và `children` thường chỉ là tham chiếu đối tượng; chương trình cần quy ước trách nhiệm cập nhật cấu trúc và để runtime quản lý khả năng thu hồi bộ nhớ.

## 5. Một thay đổi ở cạnh có thể tác động những nút nào?

Xét thao tác **di chuyển `X` từ cha `A` sang cha `B`** trong cây ví dụ:

```text
Trước:                           Sau:

        R                                R
       / \                              / \
      A   B                            A   B
     / \   \                            \ / \
    X   Y   Z                            Y Z  X
   / \                                       / \
  P   Q                                     P   Q
```

Về mặt liên kết, chỉ cần **gỡ `X` khỏi danh sách con của `A`** và **thêm `X` vào danh sách con của `B`**, đồng thời đặt `X.parent = B`. **Không có cạnh nội bộ `X → P` hoặc `X → Q` nào phải đổi.**

Tuy nhiên, xét toàn bộ dữ liệu có thể bị tác động:

| Loại dữ liệu | Nút có thể bị ảnh hưởng |
|---|---|
| `parent` trực tiếp | `X` |
| `children` | `A` và `B` |
| `subtree_size` | Các tổ tiên của `A` và `B` |
| `depth` lưu sẵn | `X` và mọi hậu duệ trong `subtree(X)` |
| `height` hoặc tổng hợp phụ thuộc hậu duệ | Một số tổ tiên của `A` và `B` |
| Quyền sở hữu cấp cây khi chuyển **giữa hai cây** | Có thể toàn bộ `k` nút của `subtree(X)` |
| Chỉ mục đường đi, tên tuyệt đối, quyền truy cập kế thừa | Có thể toàn bộ cây con và các chỉ mục liên quan |

Vì thế, **ít phép sửa cạnh không đồng nghĩa ít công việc cho toàn hệ thống**. Chi phí thực phải tính đúng những metadata và hậu điều kiện mà API cam kết.

## 6. Các thao tác cần phân biệt

| Thao tác | Ý nghĩa về cấu trúc | Có thể ảnh hưởng đến quyền sở hữu? |
|---|---|---|
| `attach(parent, subtree)` | Gắn gốc một cây con đang tách vào một cha mới | Có: chuyển chủ sở hữu gốc cây con |
| `detach(node)` | Gỡ cạnh tới cha; cây con trở thành một cây riêng | Có: trả lại handle sở hữu cây con |
| `move/reparent(node, parent)` | Tách rồi gắn vào cha khác | Có nếu chủ sở hữu trực tiếp thay đổi |
| `delete_subtree(node)` | Loại nút và **toàn bộ hậu duệ** | Có: phải hủy/giải phóng tài nguyên của `k` nút |
| `clone_subtree(node)` | Sao chép thành một cây con **độc lập** | Có: tạo `k` nút mới |
| `link_to(node)` | Tạo tham chiếu tới nút hiện có | Không nhất thiết; có thể chỉ là liên kết không sở hữu |

Một hàm đặt tên là `remove(node)` rất dễ mơ hồ. Nó **chỉ tháo cây con** rồi trả quyền sở hữu cho bên gọi, hay **hủy cả cây con**? Hai hành vi có hệ quả khác nhau về vòng đời và tính an toàn.

Khi thiết kế API, nên dùng tên rõ ràng như `detach_subtree`, `erase_subtree` và `move_subtree`, đồng thời quy định ai giữ quyền sở hữu sau khi thao tác hoàn tất.

## 7. Detach: tách một cây con mà không xóa hậu duệ

Giả sử cây `R → A → X → {P,Q}`. Thao tác `detach_subtree(X)`:

1. Xác định cha cũ `A = X.parent`.
2. Bỏ đúng một cạnh `A → X`.
3. Đặt `X.parent = null`.
4. Giữ nguyên tất cả cạnh bên trong cây con `X`.
5. Nếu có metadata, cập nhật kích thước/tổng hợp ở các tổ tiên của `A`.
6. **Chuyển giao một handle sở hữu** hoặc trả lại một đối tượng đại diện cho cây con đã tách.

```text
Trước:
R
└─ A
   └─ X
      ├─ P
      └─ Q

Sau detach(X):
R                          X
└─ A                        ├─ P
                            └─ Q

Hai cây riêng biệt; không hủy P hoặc Q.
```

**Không nên gọi detach là delete.** Khi tách, đối tượng cây con có thể vẫn còn sống. Với ngôn ngữ quản lý bộ nhớ thủ công hoặc sở hữu duy nhất, nếu bên gọi **không giữ handle được trả về**, cây con có thể bị hủy theo quy tắc vòng đời của handle; đó là quyết định của API/bên gọi.

### Độ phức tạp detach

Nếu biết cả nút `X` và vị trí liên kết từ `A` đến `X` (ví dụ nhánh `left`/`right` của cây nhị phân), **đổi liên kết** có thể là `O(1)`. Nếu `A.children` là một **mảng/danh sách động chứa `d` con**, tìm vị trí `X` hoặc xóa khỏi giữa danh sách có thể cần `O(d)` để tìm và dịch phần tử.

Nếu lưu `subtree_size` ở mọi nút, còn phải giảm kích thước tại các tổ tiên của `A`: `O(h)` với `h` là chiều cao/độ dài đường tổ tiên liên quan. Vì thế, không nên hứa **toàn bộ detach luôn `O(1)`**.

## 8. Attach: gắn cây con vào một cha mới

Đối với cây có gốc và sở hữu duy nhất, `attach(parent, subtree)` thường yêu cầu:

- `subtree` có gốc đang **tách** (`subtree.root.parent = null`).
- `parent` thuộc một cây hợp lệ, còn sống và cho phép thêm con.
- `parent` **không nằm trong chính cây con được gắn**, nếu không sẽ tạo chu trình.
- Nút gốc cây con **chưa có một chủ sở hữu trực tiếp khác**.
- Loại cây cho phép số con và thứ tự con mong muốn (cây nhị phân chỉ có hai vị trí, ví dụ).

```text
Trước:
Tree 1: R ──▶ B                  Tree 2: X ──▶ P
                                               └──▶ Q

Sau attach(B, X):
R
└── B
    └── X
        ├── P
        └── Q
```

Sau khi gắn, `X.parent` phải trỏ tới `B` nếu cấu trúc có lưu liên kết cha. **Tất cả hậu duệ của `X` vẫn giữ cha nội bộ cũ**, nên không cần cập nhật từng `parent(P)` hay `parent(Q)`.

Nếu mọi nút lưu metadata `owner_tree` trỏ trực tiếp đến đối tượng cây đang quản lý nó, một phép gắn **giữa hai cây** có thể đòi hỏi duyệt tất cả `k` nút để sửa `owner_tree`. Nếu không lưu owner ở từng nút mà xác định chủ sở hữu bằng cách lần về gốc, ta có thể chuyển cả cây con bằng handle ở gốc nhưng chi phí kiểm tra chủ sở hữu theo parent lại tăng.

## 9. Move/reparent: một thao tác, nhiều bất biến

**Di chuyển cây con (subtree move)** trong cùng một cây có thể hiểu là:

```text
move_subtree(x, new_parent):
    require x is not root
    require x and new_parent belong to the same valid tree
    require new_parent is not x or a descendant of x

    old_parent = x.parent
    if old_parent == new_parent:
        return

    detach x from old_parent
    attach x below new_parent
    update required metadata
```

Đây là một đặc tả **ngắn gọn về hành vi**, chưa quy định cách lưu con hay cập nhật các loại metadata. Nếu danh sách con có thứ tự, còn phải quyết định **đưa cây con vào vị trí nào**; chèn vào giữa có thể có chi phí dịch phần tử.

### Vì sao phải kiểm tra chu trình trước?

Nếu chuyển `A` xuống dưới `P` trong cây ban đầu, mà `P` đã là hậu duệ của `A`, sẽ tạo:

```text
A → X → P → A → ...
```

Chuỗi này là **chu trình**, không còn là cây. Các thuật toán đi theo `parent` hoặc duyệt hậu duệ có thể lặp vô hạn, và việc hủy theo sở hữu có thể gây lỗi nghiêm trọng.

Trong cây có `parent` hợp lệ, để biết `new_parent` có nằm trong cây con của `x` hay không, ta có thể **lần từ `new_parent` lên gốc**, kiểm tra có gặp `x` không. Đường đi có tối đa `h` nút theo chiều cao của cây, nên kiểm tra là **`O(h)`**, không cần duyệt tất cả `k` hậu duệ của `x`.

Nếu **không có parent pointer**, việc kiểm tra quan hệ tổ tiên–hậu duệ có thể phải **duyệt cây con `O(k)`** hoặc dựa vào một chỉ mục phụ được duy trì nhất quán.

## 10. Kích thước cây con: thay đổi ở những tổ tiên nào?

Giả sử mỗi nút `v` lưu:

\[
\boxed{\mathrm{subtree\_size}(v)=1+\sum_{c\in\mathrm{children}(v)}
\mathrm{subtree\_size}(c)}.
\]

Với cây ví dụ:

```text
                R:8
               /   \
             A:5   B:2
            /   \     \
          X:3   Y:1   Z:1
         /   \
       P:1   Q:1
```

Chuyển cây con `X` với `k=3` từ `A` sang `B`:

- `subtree_size(X)=3` **không đổi**; `P` và `Q` cũng không đổi.
- `subtree_size(A)` giảm từ `5` xuống `2` (còn `A,Y`).
- `subtree_size(B)` tăng từ `2` lên `5` (gồm `B,Z,X,P,Q`).
- `subtree_size(R)` **không đổi** vì tổng số nút toàn cây không đổi.

Có thể thực hiện bằng hai lượt cập nhật:

```text
for ancestor in old_parent → ... → root:
    ancestor.subtree_size -= k

for ancestor in new_parent → ... → root:
    ancestor.subtree_size += k
```

Nếu hai đường tổ tiên có phần chung, các nút chung sẽ nhận `-k` rồi `+k` nên **triệt tiêu**. Cách này dễ cài đặt; bản tối ưu có thể xác định **tổ tiên chung thấp nhất (LCA)** để chỉ cập nhật các đoạn cần thay đổi.

**Chi phí:** duyệt các đường tổ tiên mất `O(h)`. Với cây rất lệch, `h` có thể bằng `\Theta(n)`; với cây cân bằng, `h` có thể ở mức `O(\log n)`. Bởi vậy, **đổi cạnh `O(1)` không đồng nghĩa duy trì `subtree_size` cũng `O(1)`**.

## 11. Độ sâu và chiều cao: hai đại lượng thay đổi khác nhau

**Độ sâu (depth)** của nút `v` là số cạnh từ gốc của cây hiện tại đến `v`:

\[
\mathrm{depth}(\mathrm{root})=0,\qquad
\mathrm{depth}(v)=\mathrm{depth}(\mathrm{parent}(v))+1.
\]

**Chiều cao (height)** của nút `v` là độ dài đường đi dài nhất từ `v` tới một lá trong cây con của nó:

\[
\mathrm{height}(v)=
\begin{cases}
0,&v\text{ là lá},\\
1+\max_{c\in\mathrm{children}(v)}\mathrm{height}(c),&\text{ngược lại}.
\end{cases}
\]

Khi di chuyển cây con gốc `x` từ cha cũ `a` sang cha mới `b`:

- **Độ sâu của mọi nút trong cây con** có thể đổi cùng một lượng:

\[
\Delta=\mathrm{depth}_{\text{new}}(x)-\mathrm{depth}_{\text{old}}(x).
\]

- **Chiều cao nội tại của mỗi nút trong cây con** không đổi nếu cấu trúc bên trong cây con không đổi.
- **Chiều cao của các tổ tiên** ở phía cha cũ và cha mới **có thể đổi**, vì nhánh dài nhất của chúng có thể thay đổi.

### Metadata lưu sẵn và chi phí

| Metadata | Nếu tính theo yêu cầu | Nếu lưu sẵn và cập nhật khi move |
|---|---|---|
| `depth(v)` | Lần theo `parent` lên gốc: `O(h)` | Có thể phải sửa **`k` nút** trong cây con: `O(k)` |
| `subtree_size(v)` | Duyệt hậu duệ: `O(k_v)` với `k_v=|subtree(v)|` | Sửa các tổ tiên của điểm cắt/gắn: `O(h)` |
| `height(v)` | Duyệt cây con để tìm độ sâu xa nhất: `O(k_v)` | Có thể cần tính lại trên các đường tổ tiên, tùy số con và metadata hỗ trợ |
| `root_of(v)` | Lần theo `parent`: `O(h)` | Nếu lưu `owner/root` tại từng nút, chuyển giữa cây có thể cần `O(k)` |

Không có một chính sách lưu metadata tối ưu cho mọi bài toán. **Lưu sẵn để truy vấn nhanh** thường làm cho **các thao tác cập nhật cấu trúc đắt hơn**.

### Tại sao cập nhật height có thể không chỉ là O(h)?

Với nút có nhiều con, công thức height dùng **giá trị lớn nhất của tất cả con**. Nếu không có metadata hỗ trợ, sau khi bỏ một nhánh dài nhất, tìm nhánh dài nhất mới có thể cần **quét `d` con** tại một tổ tiên. Vì vậy chi phí cập nhật height có thể là tổng số con được kiểm tra trên các tổ tiên; không nên khẳng định mọi kiểu cây nhiều nhánh có cập nhật height `O(h)` tuyệt đối.

Trong cây nhị phân, mỗi nút có tối đa hai con nên việc tính lại height của một tổ tiên từ height hai con là `O(1)`, và việc lan truyền qua `h` tổ tiên có thể thực hiện trong `O(h)`.

## 12. Cài đặt Python: parent, children và subtree_size

Mã sau tập trung vào **di chuyển cây con bên trong một cây có gốc**, với các quy ước:

- Nút lưu `parent`, `children` theo thứ tự và `subtree_size`.
- Không cho di chuyển **nút gốc** bằng `move_subtree`.
- Chỉ cho di chuyển giữa các nút **của cùng một cây**.
- Từ chối di chuyển nút xuống dưới **chính nó hoặc hậu duệ của nó**.
- Việc xóa khỏi `children` dùng `list.remove`, có chi phí theo số con của cha.

```python
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(eq=False)
class Node:
    name: str
    parent: Node | None = None
    children: list[Node] = field(default_factory=list)
    subtree_size: int = 1


def root_of(node: Node) -> Node:
    while node.parent is not None:
        node = node.parent
    return node


def adjust_ancestors(node: Node | None, delta: int) -> None:
    while node is not None:
        node.subtree_size += delta
        node = node.parent


def add_leaf(parent: Node, name: str) -> Node:
    child = Node(name=name, parent=parent)
    parent.children.append(child)
    adjust_ancestors(parent, +1)
    return child


def move_subtree(node: Node, new_parent: Node) -> None:
    if node.parent is None:
        raise ValueError("Không di chuyển gốc bằng hàm này")
    if root_of(node) is not root_of(new_parent):
        raise ValueError("Hai nút không thuộc cùng một cây")

    # Kiểm tra new_parent không nằm trong subtree(node).
    cursor = new_parent
    while cursor is not None:
        if cursor is node:
            raise ValueError("Di chuyển này tạo chu trình")
        cursor = cursor.parent

    old_parent = node.parent
    if old_parent is new_parent:
        return

    k = node.subtree_size

    # Tháo cạnh cha cũ, cập nhật metadata đường tổ tiên cũ.
    old_parent.children.remove(node)
    adjust_ancestors(old_parent, -k)

    # Gắn vào cha mới và cập nhật metadata đường tổ tiên mới.
    node.parent = new_parent
    new_parent.children.append(node)
    adjust_ancestors(new_parent, +k)


def names_preorder(root: Node) -> list[str]:
    # Duyệt không đệ quy: O(số nút trong cây con).
    result = []
    stack = [root]
    while stack:
        node = stack.pop()
        result.append(node.name)
        stack.extend(reversed(node.children))
    return result


root = Node("R")
a = add_leaf(root, "A")
b = add_leaf(root, "B")
x = add_leaf(a, "X")
y = add_leaf(a, "Y")
p = add_leaf(x, "P")
q = add_leaf(x, "Q")
z = add_leaf(b, "Z")

print(root.subtree_size)  # 8
print(a.subtree_size)     # 5
print(b.subtree_size)     # 2
print(x.subtree_size)     # 3

move_subtree(x, b)
print(root.subtree_size)  # 8
print(a.subtree_size)     # 2
print(b.subtree_size)     # 5
print(x.subtree_size)     # 3
print(names_preorder(root))
# ['R', 'A', 'Y', 'B', 'Z', 'X', 'P', 'Q']

try:
    move_subtree(b, p)   # P là hậu duệ của B sau khi di chuyển X.
except ValueError as exc:
    print(exc)           # Di chuyển này tạo chu trình
```

### Đọc đúng độ phức tạp của ví dụ Python

Với `h` là chiều cao cây và `d` là số con của cha cũ:

1. `root_of` và kiểm tra tổ tiên có chi phí `O(h)`.
2. `old_parent.children.remove(node)` cần tìm nút và dồn phần tử trong `list`, tốn `O(d)`.
3. `new_parent.children.append(node)` có chi phí **khấu hao `O(1)`** đối với danh sách động Python.
4. Hai vòng cập nhật `subtree_size` đi qua các tổ tiên: `O(h)`.
5. Không cần duyệt nội bộ `k` nút của cây con vì **không lưu `depth` hoặc `owner_tree` riêng cho từng nút**.

Vì vậy, thao tác di chuyển trong mô hình này thường được phân tích là:

\[
\boxed{T_{\mathrm{move}}=O(h+d)}
\]

chưa tính các trường hợp hiếm liên quan tới cấp phát/ngoại lệ của runtime. Nếu xóa cạnh cha–con có thể làm trong `O(1)` (nhờ nút con giữ vị trí trong một cấu trúc cho phép xóa bằng handle, hoặc cây nhị phân đã biết slot), chi phí chính có thể là `O(h)` để kiểm tra và duy trì metadata.

**Giới hạn của mã học tập:** ví dụ cho phép truy cập trực tiếp `parent`, `children` và `subtree_size`. Nếu người gọi sửa những trường đó bên ngoài API, bất biến có thể bị phá. Trong thư viện thực tế, nên **đóng gói** các trường và hỗ trợ thao tác đồng bộ/rollback hoặc transaction nếu cập nhật có thể thất bại giữa chừng.

## 13. Xóa một cây con khác hoàn toàn xóa một nút lá

Giả sử cây con gốc `X` gồm `k` nút. Nếu yêu cầu **xóa cây con và giải phóng mọi tài nguyên của nó**, về mặt logic phải xử lý các nút `X` cùng tất cả hậu duệ.

Mã giả:

```text
delete_subtree(x):
    require x is a valid node of the tree
    detach subtree rooted at x from its parent

    for each node v in subtree(x):
        release resources owned by v
        destroy v
```

Với mỗi nút có chi phí hủy hằng số, tổng chi phí hủy là:

\[
\boxed{\Theta(k)}.
\]

Đây là **giới hạn do phải xử lý `k` nút**, ngay cả khi việc tháo liên kết tới cha chỉ mất `O(1)`. Nếu một nút chứa file handle, buffer hoặc đối tượng có destructor phức tạp, tổng thời gian còn phụ thuộc chi phí thu hồi của chúng.

### Trong Python, “xóa khỏi cây” chưa chắc hủy đối tượng

Giả sử một nút bị tháo khỏi danh sách con nhưng biến `saved_reference` ở nơi khác vẫn trỏ vào nó. Nút và các hậu duệ có thể còn sống vì vẫn có tham chiếu. Bộ gom rác sẽ quyết định thu hồi khi thích hợp; thao tác gỡ cạnh **không hứa giải phóng ngay một số byte bộ nhớ nhất định**.

### Trong C++ với sở hữu duy nhất

Nếu mỗi nút sở hữu các con bằng `std::unique_ptr`, hủy một handle sở hữu gốc cây con có thể làm hủy **toàn bộ cây con** theo quan hệ sở hữu. Số lượng nút cần hủy vẫn là `k`. Một chuỗi cây cực sâu có thể khiến việc hủy đệ quy qua destructor tiêu tốn ngăn xếp lời gọi; với cây rất sâu, có thể cần chiến lược hủy lặp phù hợp.

## 14. C++: thể hiện quyền sở hữu cây con bằng unique_ptr

Ví dụ C++ dưới đây dùng:

- `std::unique_ptr<Node>` từ **cha tới từng con**: sở hữu duy nhất.
- `Node* parent` từ con tới cha: **không sở hữu**.
- `std::vector<std::unique_ptr<Node>> children`: danh sách con có thứ tự.

```cpp
#include <algorithm>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct Node {
    explicit Node(std::string n) : name(std::move(n)) {}

    std::string name;
    Node* parent = nullptr;  // Non-owning.
    std::vector<std::unique_ptr<Node>> children;
};

std::unique_ptr<Node> detach_subtree(Node& child) {
    Node* p = child.parent;
    if (p == nullptr) {
        throw std::invalid_argument("Node has no parent");
    }

    auto& siblings = p->children;
    auto it = std::find_if(
        siblings.begin(), siblings.end(),
        [&child](const std::unique_ptr<Node>& ptr) {
            return ptr.get() == &child;
        }
    );
    if (it == siblings.end()) {
        throw std::logic_error("Parent-child invariant broken");
    }

    std::unique_ptr<Node> owned = std::move(*it);
    siblings.erase(it);
    owned->parent = nullptr;
    return owned;  // Chuyển quyền sở hữu cho bên gọi.
}

void attach_subtree(Node& parent, std::unique_ptr<Node>& subtree) {
    if (!subtree || subtree->parent != nullptr) {
        throw std::invalid_argument("Subtree must be detached");
    }

    // Không được gắn một cây con xuống dưới chính hậu duệ của nó.
    for (Node* p = &parent; p != nullptr; p = p->parent) {
        if (p == subtree.get()) {
            throw std::invalid_argument("Cycle would be created");
        }
    }

    Node* raw_root = subtree.get();
    parent.children.push_back(std::move(subtree));
    raw_root->parent = &parent;
}
```

Với chữ ký `attach_subtree(Node&, std::unique_ptr<Node>&)`, nếu kiểm tra tiền điều kiện thất bại thì tham chiếu `subtree` của bên gọi **vẫn giữ quyền sở hữu**. Sau khi gắn thành công, `subtree` trở thành `nullptr` vì handle đã được chuyển vào `parent.children`.

Trong C++, hàm `std::move` **không tự hủy hoặc nhân bản cây con**; nó cho phép **chuyển quyền sở hữu** `unique_ptr`. Toàn bộ `k` nút vẫn còn nguyên; chỉ handle sở hữu ở gốc cây con chuyển sang cha khác.

### Ví dụ sử dụng

```cpp
int main() {
    auto root = std::make_unique<Node>("R");
    auto a = std::make_unique<Node>("A");
    auto b = std::make_unique<Node>("B");
    a->parent = root.get();
    b->parent = root.get();

    root->children.push_back(std::move(a));
    root->children.push_back(std::move(b));

    Node* a_ptr = root->children[0].get();
    Node* b_ptr = root->children[1].get();
    auto x = std::make_unique<Node>("X");

    attach_subtree(*a_ptr, x);
    Node* x_ptr = a_ptr->children[0].get();

    auto detached = detach_subtree(*x_ptr);
    attach_subtree(*b_ptr, detached);
    // X đã đổi cha, nhưng cùng một đối tượng Node vẫn còn sống.
}
```

**Chi phí:** tìm/xóa khỏi vector con cũ có thể `O(d)`; kiểm tra chu trình bằng parent pointer `O(h)`; thêm cuối vector `O(1)` khấu hao. **Không phải sao chép `k` nút**. Tuy nhiên, mã này **không lưu `subtree_size`, `depth` hoặc chủ sở hữu cấp cây**, nên chưa thực hiện các cập nhật metadata tương ứng; nếu thêm những trường ấy, phải mở rộng API.

**Lưu ý an toàn:** con trỏ thô `Node*` tới nút có thể giữ nguyên địa chỉ khi chỉ di chuyển `unique_ptr`, vì đối tượng nút nằm trên heap. Nhưng nó sẽ trở thành **con trỏ treo** khi chủ sở hữu cuối cùng của nút bị hủy. Iterator của `std::vector` chứa các `unique_ptr` có thể bị vô hiệu sau `erase` hoặc reallocation; đừng nhầm **địa chỉ của Node** với **vị trí ô trong vector**.

## 15. Quyền sở hữu chia sẻ và sự khác nhau giữa cây với DAG

Nếu một nút `X` xuất hiện như **con của cả `A` và `B`**, ta đã phá bất biến “mỗi nút khác gốc có đúng một cha”:

```text
      R
     / \
    A   B
     \ /
      X
```

Đây không còn là cây có gốc theo định nghĩa đang dùng; nó có thể là một **đồ thị có hướng không chu trình (DAG)** nếu các cạnh khác không tạo vòng. DAG cho phép **chia sẻ một nút giữa nhiều đường đi**. Khi đó:

- `parent(X)` không còn là một giá trị duy nhất nếu muốn biểu diễn đủ các cha.
- Khái niệm `subtree(X)` như một vùng sở hữu độc quyền cần được xem lại.
- Xóa cạnh `A → X` **không nhất thiết có nghĩa xóa `X`**, vì `B` vẫn tham chiếu tới `X`.
- Đếm nút bằng cách cộng `1+\sum subtree_size(children)` có thể **đếm trùng** các nút được chia sẻ.

**Sở hữu chia sẻ không mặc nhiên đồng nghĩa với DAG**, nhưng nó cho phép tồn tại nhiều chủ và buộc ta thiết kế rõ vòng đời. Nếu dùng `shared_ptr` từ cha tới con và `shared_ptr` từ con ngược về cha, các cạnh có thể tạo **chu trình tham chiếu mạnh**, khiến cơ chế đếm tham chiếu không thể tự thu hồi. Một mẫu thường gặp là **con sở hữu cha? Không**: cha giữ con bằng strong/shared reference còn `parent` là **weak reference** hoặc non-owning reference theo hợp đồng.

Khi nghiệp vụ thật sự cần **dùng chung một đối tượng ở nhiều nhánh** (ví dụ một tài nguyên được nhiều nhóm tham chiếu), hãy cân nhắc mô hình **DAG hoặc đồ thị** có quyền sở hữu độc lập với cạnh tham chiếu, thay vì ép mọi đường liên kết trở thành cạnh sở hữu của một cây.

## 16. Clone không phải move: vì sao sao chép cây con tốn O(k)?

**Move** chuyển một cây con hiện có đến vị trí khác. **Clone** tạo **những nút mới độc lập** mang cùng thông tin cấu trúc và dữ liệu.

```text
Move:
  A ─owns─▶ X ─▶ P,Q      thành       B ─owns─▶ X ─▶ P,Q
  (vẫn là các đối tượng X, P, Q cũ)

Clone:
  A ─owns─▶ X ─▶ P,Q      và         B ─owns─▶ X' ─▶ P',Q'
  (cây con sao chép có các nút mới)
```

Để clone `k` nút, thuật toán phải tạo **ít nhất `k` nút mới** và chép cấu trúc liên kết tương ứng. Với giá trị mỗi nút có chi phí sao chép hằng số:

\[
T_{\mathrm{clone}}(k)=\Theta(k),\qquad
S_{\mathrm{clone}}(k)=\Theta(k).
\]

Nếu các nút chứa buffer lớn hoặc những đối tượng cần sao chép sâu, chi phí có thể cao hơn. Nếu chỉ **sao chép con trỏ tới các nút cũ**, đó không phải clone độc lập; nó tạo thêm tham chiếu và có thể làm dữ liệu bị chia sẻ ngoài ý muốn.

### Tham chiếu bên ngoài sau move và clone

- Sau **move**, tham chiếu tới `X` có thể vẫn chỉ cùng đối tượng khi đối tượng không bị hủy/di dời; nhưng **đường đi từ gốc, parent, depth, quyền truy cập kế thừa** có thể đã đổi.
- Sau **clone**, tham chiếu cũ vẫn trỏ vào cây gốc; muốn truy cập `X'` phải nhận tham chiếu mới. Không được giả định ID nội bộ hoặc con trỏ của clone trùng bản gốc.

## 17. Một thay đổi có thể lan truyền đến metadata khác

Ngoài `subtree_size` và `depth`, cây thường có những dữ liệu tổng hợp hoặc chỉ mục phụ:

| Metadata/bất biến | Tác động có thể có khi move subtree |
|---|---|
| **Tổng/trọng số cây con** | Phải trừ tổng cây con khỏi tổ tiên cũ và cộng vào tổ tiên mới |
| **Chiều cao của các nút** | Có thể đổi trên các đường tổ tiên cũ/mới |
| **Đường dẫn tuyệt đối** trong cây thư mục | Đường dẫn của **mọi hậu duệ** có thể đổi |
| **Quyền truy cập kế thừa** theo thư mục/tổ chức | Các nút trong cây con có thể cần đánh giá lại quyền |
| **Depth được cache ở từng nút** | Có thể phải cộng `\Delta` cho **`k` nút** |
| **Chỉ mục Euler tour/tin–tout** | Thứ tự đi DFS và khoảng của nhiều nút có thể thay đổi; cần cập nhật/xây lại đúng thuật toán |
| **Tham chiếu tổ tiên / binary lifting** | Tổ tiên của nhiều nút có thể đổi, đòi hỏi cập nhật các mục liên quan |
| **Owner ID lưu riêng ở từng nút** | Chuyển giữa hai cây có thể cần đổi owner ở **`k` nút** |
| **Hash của cấu trúc con (Merkle-style)** | Giá trị của các tổ tiên chịu ảnh hưởng có thể phải tính lại |

Không thể quy kết tất cả những công việc này vào `O(1)` chỉ vì cạnh cha–con của một nút gốc cây con được thay bằng vài phép gán.

### Khi nào tránh được duyệt O(k)?

Nếu **không lưu depth riêng**, có thể tính `depth(v)` bằng cách lần theo `parent` khi được hỏi, tốn `O(h)` mỗi truy vấn. Nếu chỉ cần biết “nút thuộc cây nào”, có thể tìm lên gốc thay vì lưu owner trên mọi nút. Đây là ví dụ **đánh đổi giữa chi phí truy vấn và chi phí cập nhật**.

Ngược lại, nếu ứng dụng yêu cầu hàng triệu truy vấn độ sâu và rất ít thao tác move, lưu/cập nhật `depth` có thể đáng giá. Quyết định đúng phụ thuộc **tần suất sử dụng và giới hạn tài nguyên**, không có một lựa chọn phổ quát.

## 18. Chi phí tổng hợp của các thao tác

Đặt:

- `n`: số nút toàn cây.
- `k`: số nút thuộc cây con thao tác.
- `h`: chiều cao cây hoặc độ dài lớn nhất của các đường tổ tiên liên quan.
- `d`: số con của cha cũ nếu cần tìm/xóa phần tử trong danh sách con.

Giả sử mỗi thay đổi con trỏ hoặc phép xử lý metadata đơn giản trên một nút tốn `O(1)`.

| Thao tác | Chi phí cơ sở | Công việc có thể phải cộng thêm |
|---|---|---|
| Đổi liên kết `parent` và một cạnh cha–con đã biết slot | `O(1)` | Kiểm tra chu trình, owner, metadata |
| Detach từ `children` là vector/list | `O(d)` trong trường hợp xấu | `O(h)` cập nhật kích thước/tổng hợp |
| Attach vào cuối `children` vector/list | `O(1)` **khấu hao** | `O(h)` kiểm tra chu trình hoặc cập nhật metadata |
| Move cùng cây, lưu `subtree_size` và `parent` | Thường `O(d+h)` với cách cài ví dụ | `O(k)` nếu còn lưu depth/owner theo nút |
| Xóa toàn bộ cây con | `\Theta(k)` khi hủy mỗi nút `O(1)` | Giải phóng tài nguyên phức tạp, cập nhật tổ tiên |
| Clone độc lập một cây con | `\Theta(k)` khi sao chép mỗi nút `O(1)` | Giá trị bên trong đòi hỏi deep copy |
| Tính `subtree_size(v)` từ đầu | `\Theta(k_v)` | `k_v` là số nút thuộc cây con của `v` |
| Tính `depth(v)` qua parent | `O(h)` | `O(1)` nếu depth đã lưu và nhất quán |
| Kiểm tra `new_parent` là hậu duệ của `x` qua parent | `O(h)` | Không cần duyệt `k` nút nếu parent hợp lệ |
| Duy trì `depth` của mọi nút khi move | `O(k)` | Có thể thêm `O(h+d)` cho các việc khác |

Các giá trị là **phân tích trong mô hình và điều kiện cụ thể**, không phải cam kết của mọi API cây. Ví dụ, nếu mỗi cha quản lý con bằng một danh sách liên kết và đã có **con trỏ đến vị trí của nút con**, việc tháo cạnh có thể `O(1)`; nếu phải tìm con trong vector chưa biết vị trí, chi phí khác.

### Trường hợp cây lệch và cây cân bằng

Một cây hình dây:

```text
R → A → B → C → D → ...
```

có `h=\Theta(n)`. Trái lại, trong một cây cân bằng với độ phân nhánh được kiểm soát, `h` thường là `O(\log n)`. Cùng thao tác cập nhật metadata tổ tiên có thể nhanh hơn đáng kể trên cây thấp, nhưng **cấu trúc cây cơ bản không mặc nhiên được cân bằng**.

## 19. Trường hợp đặc biệt: cây nhị phân và cây tìm kiếm nhị phân

**Cây nhị phân** có nhiều nhất hai vị trí con: `left` và `right`. Nếu đã biết nút và vị trí cần thay, việc gỡ/gắn một cây con có thể là **`O(1)` về số liên kết** vì không phải tìm trong danh sách con dài.

Tuy nhiên, nếu cây còn giữ bất biến **cây tìm kiếm nhị phân (BST)**:

\[
\mathrm{keys(left)} < \mathrm{key(root)} <
\mathrm{keys(right)}
\]

(theo quy tắc khóa duy nhất được chọn), việc chuyển cây con tùy ý có thể **phá bất biến thứ tự**, dù không tạo chu trình. Cây mới có thể là một cây nhị phân hợp lệ về hình học, nhưng **không còn là BST hợp lệ**.

Ví dụ:

```text
BST ban đầu:
        10
       /  \
      5    15
     / \
    2   7

Nếu chuyển cây con gốc 5 sang bên phải 15,
mọi khóa 2,5,7 đều nhỏ hơn 10 nhưng lại nằm nhánh phải.
⇒ Vi phạm thứ tự BST.
```

Tương tự, với **AVL tree** hoặc **red–black tree**, một thao tác gắn cây con còn phải bảo toàn bất biến cân bằng/độ cao/màu. Không được dùng thao tác `attach` của cây cơ bản như một hàm chỉnh BST cân bằng mà không có điều kiện bổ sung.

## 20. Kiểm thử bất biến sau một lần chuyển cây con

Khi phát triển, có thể viết một phép kiểm tra **duyệt toàn cây** để xác nhận:

1. Không có chu trình hoặc nút bị thăm lặp.
2. Mỗi nút khác gốc có đúng một cha.
3. Với mỗi cạnh `u → v`, `v.parent is u`.
4. `root.parent is None`.
5. `subtree_size(v)` bằng `1` cộng tổng kích thước các con (nếu lưu metadata này).
6. Tổng số nút đếm được từ gốc bằng kích thước đã công bố.

Ví dụ Python kiểm tra lặp:

```python
def validate_tree(root: Node) -> int:
    if root.parent is not None:
        raise AssertionError("Gốc không được có cha")

    seen = set()
    stack = [(root, False)]     # Cờ True: xử lý sau các con.
    sizes = {}

    while stack:
        node, finished = stack.pop()
        if finished:
            count = 1 + sum(sizes[child] for child in node.children)
            if node.subtree_size != count:
                raise AssertionError("subtree_size sai")
            sizes[node] = count
            continue

        if node in seen:
            raise AssertionError("Có chu trình hoặc nút dùng chung")
        seen.add(node)
        stack.append((node, True))

        for child in node.children:
            if child.parent is not node:
                raise AssertionError("parent/children không khớp")
            stack.append((child, False))

    return sizes[root]


assert validate_tree(root) == 8  # Sử dụng cây ở mục 12.
```

Lớp `Node` trong mục 12 được khai báo `@dataclass(eq=False)` để các nút có **equality/hash theo identity**, thuận tiện dùng trong `seen` và `sizes`. Hàm trên giả định các trường của nút không bị mã bên ngoài sửa theo cách tạo vòng ở đường `parent` trước khi bắt đầu.

**Độ phức tạp kiểm thử toàn cây:** `O(n)` thời gian và `O(n)` bộ nhớ phụ cho `seen`/`sizes`. Đây là công cụ rất tốt cho bài tập và gỡ lỗi, nhưng **nếu chạy sau mọi thao tác move trong sản phẩm**, thời gian toàn thao tác có thêm `O(n)`, không còn bằng cận `O(h+d)` của riêng phép cập nhật cục bộ.

## 21. Vòng đời, tham chiếu treo và thao tác đang dở

### 21.1. Tham chiếu treo sau khi hủy cây con

Trong ngôn ngữ quản lý bộ nhớ thủ công, nếu cây sở hữu và hủy toàn bộ `subtree(X)`, mọi con trỏ `Node*` bên ngoài tới `X`, `P` hoặc `Q` đều có thể trở thành **dangling pointer**. Dùng lại chúng là lỗi vòng đời. Một API có thể trả **ID/handle có generation** thay vì con trỏ thô nếu cần phát hiện handle đã hết hiệu lực.

### 21.2. Di chuyển không nhất thiết làm mất địa chỉ nút

Nếu các nút được cấp phát riêng và chỉ **chuyển handle sở hữu** như `unique_ptr`, địa chỉ `Node*` có thể giữ nguyên sau move. Nhưng những thuộc tính **phụ thuộc đường đi** — cha, độ sâu, quyền, vị trí trong danh sách con — vẫn thay đổi. Không thể vì con trỏ còn hợp lệ mà suy ra trạng thái nghiệp vụ vẫn như cũ.

### 21.3. Nguy cơ cập nhật dở dang

Một thao tác move có nhiều bước: tháo cạnh cũ, sửa `parent`, thêm cạnh mới, cập nhật metadata. Nếu phát sinh lỗi cấp phát, exception, callback hoặc một luồng khác xen vào, chương trình có thể tạm thời có:

- Cây con đã tách nhưng chưa có chủ sở hữu cuối cùng rõ ràng.
- Nút cha mới trỏ tới con nhưng `child.parent` vẫn là cha cũ.
- `subtree_size` đã giảm ở nhánh cũ nhưng chưa tăng ở nhánh mới.

Trong hệ thống cần nhất quán mạnh, nên **kiểm tra hết tiền điều kiện trước khi sửa**, chuẩn bị tài nguyên, sử dụng RAII/rollback hoặc transaction thích hợp, và ngăn tác vụ khác nhìn thấy trạng thái cập nhật dở dang.

### 21.4. Không tự động an toàn đa luồng

Một số phép gán con trỏ **không tạo thành một thao tác nguyên tử**. Nếu nhiều luồng cùng sửa cấu trúc cây, cần khóa hoặc thiết kế đồng thời chuyên dụng. Tránh dựa vào tính nguyên tử của một phép gán địa chỉ để kết luận toàn bộ cây luôn duy trì bất biến.

## 22. Các trường hợp sử dụng thực tế

### Cây thư mục

Di chuyển một thư mục có thể chỉ thay đổi **liên kết từ thư mục cha**, nhưng **đường dẫn tuyệt đối của mọi tệp/thư mục nằm bên dưới** thay đổi về mặt logic. Nếu đường dẫn được tạo khi cần bằng cách đi theo tổ tiên, không nhất thiết phải ghi lại từng nút ngay. Nếu ứng dụng cache đường dẫn ở mỗi nút, có thể phải cập nhật **`k` mục**.

Đường dẫn tượng trưng (symlink) và các loại liên kết khác có thể tạo quan hệ **không còn thuần cây**, nên phải xác định rõ ta đang xét cây thư mục thật hay một đồ thị truy cập có liên kết bổ sung.

### DOM và cây giao diện

Di chuyển một nhóm phần tử UI có thể thay đổi cha, các quy tắc định kiểu/kế thừa, bố cục và thứ tự hiển thị của cả nhánh. Số cạnh cấu trúc sửa ít không bảo đảm chi phí tính lại layout nhỏ; điều này phụ thuộc engine và metadata được cache.

### Cây cú pháp trừu tượng (AST)

Chuyển một cây con biểu thức có thể thay đổi ngữ cảnh tên biến, phạm vi (scope) hoặc kiểu suy luận. Một AST vẫn hợp lệ về quan hệ cha–con nhưng **không tự bảo đảm chương trình sau biến đổi giữ đúng ý nghĩa**; cần tính lại những chú giải hoặc chỉ mục phụ có liên quan.

### Sơ đồ tổ chức

Chuyển một phòng ban có thể tác động quyền truy cập kế thừa và báo cáo tổng hợp của nhiều cấp quản lý. Tách cây con thành một đơn vị giúp thao tác cấu trúc gọn, nhưng quy trình nghiệp vụ phải cập nhật các ràng buộc trên toàn cây con hoặc đường tổ tiên phù hợp.

## 23. Những ngộ nhận phổ biến

| Ngộ nhận | Vì sao chưa đúng? | Điều cần kiểm tra |
|---|---|---|
| “Đổi một cạnh nên mọi thao tác move đều `O(1)`” | Metadata và kiểm tra chu trình có thể cần `O(h)` hoặc `O(k)` | Các hậu điều kiện API thực sự cam kết |
| “Xóa nút `X` chỉ ảnh hưởng `X`” | Xóa cây con có thể hủy `k` hậu duệ | Phân biệt remove node, detach, delete subtree |
| “Một nút có thể là con sở hữu của hai cha” | Phá bất biến cha duy nhất trong cây thường | Clone hoặc mô hình DAG/shared ownership |
| “Chỉ cần thêm `X` vào `B.children` là xong” | Cần gỡ ở cha cũ và sửa `X.parent` | Bất biến hai chiều của cạnh |
| “Move cây con cần cập nhật parent của từng hậu duệ” | Cha **nội bộ** không đổi khi chỉ chuyển gốc cây con | Chỉ cập nhật parent của gốc; metadata vị trí có thể khác |
| “Tách cây con cũng là giải phóng bộ nhớ” | Detach có thể chuyển ownership mà không destroy | Ai giữ handle được trả về? |
| “`shared_ptr` ở cả hai chiều luôn an toàn” | Chu trình sở hữu mạnh có thể không được thu hồi | Dùng weak/non-owning cho liên kết ngược khi phù hợp |
| “Gắn cây con dưới hậu duệ của nó vẫn là cây” | Tạo chu trình | Kiểm tra tổ tiên trước khi gắn |
| “subtree_size của tất cả nút đều phải tính lại” | Chỉ các tổ tiên bị ảnh hưởng khi move; cây con nội bộ không đổi | Cập nhật `±k` theo đường tổ tiên |
| “depth và height là cùng một số” | Depth đo từ gốc xuống, height đo tới lá | Phân biệt chiều thay đổi của chúng |
| “Con trỏ Node còn sống thì dữ liệu cache vị trí còn đúng” | Parent/path/depth có thể đã đổi | Vô hiệu hoặc cập nhật cache liên quan |
| “Mọi cây có chiều cao `O(\log n)`” | Cây cơ bản có thể lệch `\Theta(n)` | Chỉ giả định cân bằng khi có bất biến cân bằng |
| “Một lần duyệt kiểm tra toàn cây không ảnh hưởng Big-O thao tác” | Kiểm tra thêm `O(n)` công việc | Phân tích toàn bộ mã thực thi |

## 24. Bài tập vận dụng

**Bài 1 — Cây con và số nút.** Với cây `R`, `A`, `B`, `X`, `Y`, `Z`, `P`, `Q` ở mục 2, hãy liệt kê các nút trong `subtree(X)` và kích thước của nó.

**Gợi ý:** `subtree(X)={X,P,Q}` và `subtree_size(X)=3`.

**Bài 2 — Move và subtree_size.** Trước khi chuyển `X` từ `A` sang `B`, `subtree_size(A)=5`, `subtree_size(B)=2` và `subtree_size(R)=8`. Sau move, ba giá trị là bao nhiêu?

**Gợi ý:** `A=2`, `B=5`, `R=8`. Số nút toàn cây không đổi.

**Bài 3 — Độ sâu.** Trước move, `depth(X)=2` và `depth(P)=3`. Nếu `X` được gắn vào một nút `B` có `depth(B)=1`, độ sâu của `X` và `P` thay đổi không?

**Gợi ý:** `depth(X)` vẫn là `2` và `depth(P)` vẫn là `3` vì cha mới `B` cùng độ sâu với cha cũ `A`. Điều này nhắc rằng **move không phải lúc nào cũng làm depth đổi**.

**Bài 4 — Move xuống sâu hơn.** Nếu gắn cây con `X` dưới một nút mới có `depth=4`, trong khi trước đó `depth(X)=2`, mọi nút trong `subtree(X)` thay đổi độ sâu bao nhiêu?

**Gợi ý:** Độ sâu mới của `X` là `5`, nên `\Delta=+3`. Mọi hậu duệ của `X` cũng tăng depth `3` nếu vẫn trong cùng một cây.

**Bài 5 — Tạo chu trình.** Vì sao không được chuyển `A` xuống dưới `P` trong cây ban đầu?

**Gợi ý:** `P` là hậu duệ của `A` qua `A → X → P`; gắn `A` dưới `P` tạo chu trình. Có thể kiểm tra bằng cách lần `parent` từ `P` lên gặp `A`.

**Bài 6 — Chi phí.** Một cây con có `k=1000` nút, cha cũ có `d=50` con và chiều cao cây `h=20`. Nếu lưu `subtree_size` trên tổ tiên nhưng không lưu `depth` riêng, những đại lượng nào quyết định chi phí move?

**Gợi ý:** Có chi phí tìm/xóa khỏi `children` `O(d)` và duyệt tổ tiên `O(h)`; không bắt buộc duyệt `k=1000` nút chỉ để nối lại cây con.

**Bài 7 — Delete so với detach.** Nêu sự khác nhau giữa `detach_subtree(X)` trả về handle và `delete_subtree(X)` hủy mọi hậu duệ. Đâu là chi phí tối thiểu khi cần hủy đúng `k` nút có tài nguyên riêng?

**Gợi ý:** Detach chỉ gỡ quyền sở hữu khỏi cha cũ; delete phải xử lý/hủy `k` nút nên `\Theta(k)` nếu mỗi nút có chi phí hủy hằng số.

**Bài 8 — Sở hữu chia sẻ.** Nếu `X` được sở hữu mạnh bởi cả `A` và `B`, việc xóa cạnh `A → X` có nhất thiết hủy `X` không? Cấu trúc còn là cây không?

**Gợi ý:** Không nhất thiết, vì còn chủ sở hữu `B`. Với hai cha thực sự, quan hệ này không còn là cây theo định nghĩa cha duy nhất; nó có thể là DAG nếu không có chu trình.

**Bài 9 — unique_ptr và con trỏ thô.** Trong C++, vì sao việc di chuyển `unique_ptr<Node>` chứa `X` không nhất thiết đổi địa chỉ của `X`, nhưng hủy handle sở hữu cuối cùng sẽ làm `Node*` tới `X` không hợp lệ?

**Gợi ý:** `unique_ptr` di chuyển quyền sở hữu một đối tượng đã cấp phát, không di chuyển chính đối tượng đó; hủy chủ sở hữu cuối giải phóng đối tượng.

**Bài 10 — Metadata.** Vì sao tính lại `height` của một nút có hàng nghìn con có thể đắt hơn tính lại `height` của một nút trong cây nhị phân?

**Gợi ý:** Công thức height dùng max của các con. Nếu không có metadata phụ, phải quét nhiều con để tìm max; cây nhị phân chỉ có nhiều nhất hai con.

**Bài 11 — BST.** Với BST gốc `10`, nhánh trái chứa `5` và nhánh phải chứa `15`, có thể chuyển nguyên cây con gốc `5` sang nhánh phải `15` mà vẫn là BST hợp lệ không?

**Gợi ý:** Không: các khóa trong cây con `5` nhỏ hơn `10` nhưng lại nằm phía phải `10`, phá bất biến thứ tự BST.

**Bài 12 — Kiểm thử.** Sau một chuỗi move, phương pháp nào có thể phát hiện nút vừa có hai cha, chu trình hoặc `subtree_size` sai? Nếu duyệt mọi nút một lần, chi phí là bao nhiêu?

**Gợi ý:** Duyệt cây với `seen` theo identity, kiểm tra liên kết `parent/children` và tính lại `subtree_size`. Chi phí là `O(n)` thời gian và `O(n)` bộ nhớ cho các cấu trúc kiểm tra.

## 25. Checklist trước khi triển khai

Trước khi viết hoặc sử dụng API quản lý cây con, hãy tự xác nhận:

1. **Cấu trúc là cây hay DAG?** Mỗi nút có một cha duy nhất hay có thể được chia sẻ?
2. **Ai sở hữu nút và hậu duệ?** Cha sở hữu con, cây sở hữu toàn bộ, hay một bộ quản lý độc lập?
3. **`detach` có chuyển ownership không?** Ai nhận handle và ai chịu trách nhiệm hủy?
4. **`delete` có hủy toàn bộ cây con không?** Những tham chiếu bên ngoài sẽ ra sao?
5. **Có kiểm tra chu trình trước khi attach/move không?** Parent pointer hoặc chỉ mục nào được sử dụng?
6. **Liên kết hai chiều có nhất quán không?** `parent` và `children` có được cập nhật cùng nhau?
7. **Danh sách con được lưu bằng gì?** Vector, danh sách liên kết, tập hợp hay hai slot `left/right`?
8. **Metadata nào được lưu sẵn?** `subtree_size`, `depth`, `height`, tổng trọng số, owner ID, đường dẫn?
9. **Công việc lan truyền nào là bắt buộc?** Cập nhật tổ tiên `O(h)` hay duyệt cây con `O(k)`?
10. **Có bất biến cao hơn không?** BST, AVL, quyền truy cập kế thừa, scope của AST hoặc chỉ mục phụ?
11. **Địa chỉ và handle có ổn định không?** Có nguy cơ iterator bị vô hiệu hoặc con trỏ treo?
12. **Tính nhất quán khi lỗi và đồng thời ra sao?** Có transaction, khóa, rollback hoặc RAII?
13. **Đã kiểm thử trường hợp biên?** Di chuyển dưới cùng cha, nút lá, nút sâu, chuyển qua tổ tiên chung, thử tạo chu trình, tách gốc và xóa cây lớn?

## 26. Tổng kết

**Cây con là một đơn vị cấu trúc gồm một nút gốc và toàn bộ hậu duệ**. Trong một cây có gốc, mỗi nút khác gốc có đúng một cha; nếu các cạnh cha → con còn biểu diễn **sở hữu duy nhất**, chuyển handle của nút gốc cây con có thể chuyển quyền sở hữu **cả nhánh** mà không cần nối lại từng cạnh nội bộ. Nhưng phải phân biệt **detach**, **move**, **clone** và **delete**: chuyển quyền sở hữu không có nghĩa sao chép hay hủy ngay các nút.

Một thao tác move có thể chỉ sửa vài liên kết, nhưng **kiểm tra chu trình và cập nhật `subtree_size` có thể tốn `O(h)`**, việc xóa khỏi danh sách con có thể tốn `O(d)`, còn duy trì `depth` hoặc owner trên từng nút có thể cần **`O(k)`**. **Xóa hoặc clone thực sự `k` nút** cần ít nhất công việc tỷ lệ `k`. Cây lệch, cây cân bằng, vector con và cây nhị phân còn tạo ra những cận chi phí khác nhau.

Khi thiết kế cấu trúc cây, hãy bắt đầu từ **bất biến cha–con, mô hình sở hữu, vòng đời tài nguyên và metadata cần hỗ trợ**. Chỉ sau đó mới đánh giá Big-O của từng thao tác. Đó là cách chuyển một thay đổi tưởng như cục bộ thành một cập nhật **đúng, có thể kiểm chứng và an toàn** trên toàn bộ cây.
