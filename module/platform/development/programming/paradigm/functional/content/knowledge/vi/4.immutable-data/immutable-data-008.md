# Cấu trúc dữ liệu bền vững (persistent data structure) và chia sẻ cấu trúc

## Mục tiêu học tập

Một câu hỏi xuất hiện rất sớm khi học **dữ liệu bất biến (immutable data)** là: *“Nếu không sửa mảng hay cây hiện có, mỗi lần thay đổi có phải sao chép toàn bộ dữ liệu không?”* Với một danh sách nhỏ, biểu thức `[...items, item]` hoặc `Map.copyOf(...)` có thể đủ đơn giản. Nhưng với lịch sử chỉnh sửa, nhiều phiên bản của cùng cấu hình, hoặc một tập dữ liệu lớn chỉ thay đổi một phần nhỏ, việc sao chép toàn bộ ở mỗi bước có thể trở thành chi phí đáng kể.

**Cấu trúc dữ liệu bền vững (persistent data structure)** giải quyết bài toán này bằng cách để **phiên bản cũ tiếp tục sử dụng được** sau mỗi thao tác cập nhật, trong khi phiên bản mới **tái sử dụng những phần không đổi** của cấu trúc cũ. Kỹ thuật chủ đạo là **chia sẻ cấu trúc (structural sharing)**: tạo các nút mới chỉ dọc theo đường cần thay đổi, thay vì nhân bản toàn bộ đồ thị dữ liệu.

Bài học thuộc chương **Dữ liệu bất biến** trong module **FUNCTIONAL_PROGRAMMING**. Nó liên hệ trực tiếp với **pure function, immutability, composition, recursion, đánh đổi bộ nhớ/hiệu năng, trạng thái ứng dụng và xử lý đồng thời**. Bạn sẽ nhìn thấy vì sao persistent data structures hữu ích cho một lõi tính toán thuần, nhưng cũng hiểu những giới hạn thật: phân bổ nút, truy cập cache, thu gom rác, chiều sâu cây và các object mutable lồng bên trong.

Sau bài, bạn có thể:

1. Phân biệt **persistent data structure**, **immutable data**, **durability trên ổ đĩa**, **snapshot** và **copy-on-write**.
2. Giải thích cách **path copying** bảo toàn phiên bản cũ bằng sơ đồ tham chiếu và ví dụ giá trị.
3. Phân tích cấu trúc **cons list**, cây tìm kiếm, cây cân bằng, **bit-partitioned vector trie** và **HAMT** ở mức mô hình.
4. Ước lượng độ phức tạp đọc/cập nhật, số nút mới và chi phí giữ nhiều phiên bản.
5. Hiểu vì sao **shallow immutability** không đủ khi phần tử là object có thể bị thay đổi qua alias.
6. Viết thao tác thêm, đọc, cập nhật cho một persistent list và persistent BST đơn giản bằng Java 17.
7. Xác minh **non-interference** (không sửa phiên bản cũ), tính nhất quán của phiên bản mới và việc chia sẻ đúng các nhánh không đổi.
8. Nhận ra giới hạn của **BST không tự cân bằng** và lý do library production dùng balanced trees/trie.
9. Phân tích ứng dụng: undo/redo, version history, state snapshots, branch/fork, reducer và cache.
10. Sử dụng **AtomicReference/CAS** để công bố snapshot bất biến mà không đưa tác dụng phụ vào callback retry.
11. Biết khi nào nên dùng dữ liệu bất biến, **builder mutable cục bộ** hoặc cấu trúc persistent thư viện.
12. Thiết kế phép đo đúng để so sánh path-copy với sao chép toàn bộ mà không bịa kết quả hiệu năng.

> **Môi trường:** Ví dụ sử dụng **Java 17+**. Chương trình hoàn chỉnh trong bài chỉ dùng JDK và cố tình triển khai một **BST không cân bằng** để người học nhìn thấy việc chia sẻ nút; nó **không thay thế** một persistent map được tối ưu, có cân bằng và bảo đảm về hash/comparator. Đối với benchmark, phần JMH chỉ là mẫu mã cần cấu hình thêm JMH. Không có số liệu tốc độ thực tế nào được suy đoán hoặc công bố trong bài.

## 1. “Persistent” không có nghĩa là “được ghi xuống đĩa”

Thuật ngữ *persistent* có hai cách sử dụng trong kỹ thuật phần mềm dễ gây nhầm:

- **Data structure persistence:** thao tác cập nhật tạo ra **phiên bản mới** mà phiên bản cũ vẫn dùng được trong bộ nhớ.
- **Storage durability:** dữ liệu vẫn tồn tại sau crash/restart vì được ghi, đồng bộ và phục hồi từ phương tiện lưu trữ bền vững.

Trong bài này, **persistent data structure** dùng nghĩa **thứ nhất**.

```text
v0 = trạng thái ban đầu
v1 = update(v0, ...)
v2 = update(v1, ...)

v0, v1, v2 đều còn dùng được nếu có tham chiếu giữ chúng.
```

Không có lời hứa rằng `v2` tự động tồn tại sau khi JVM thoát. Muốn lưu lâu dài cần **serialization, database/file, log/transaction và quy trình phục hồi** riêng.

### 1.1. Ba khái niệm liên quan nhưng khác nhau

| Khái niệm | Cam kết chính | Không tự bảo đảm |
| --- | --- | --- |
| Immutable value | Không thể thay đổi trạng thái có ý nghĩa của **giá trị đó** qua API/hợp đồng | Có phiên bản mới hay lưu đĩa |
| Persistent data structure | Thao tác “cập nhật” giữ phiên bản cũ và trả cấu trúc mới | Không cần cấp phát, không cần quản lý lifetime |
| Durable storage | Dữ liệu sống qua restart/crash theo hợp đồng lưu trữ | Mỗi thay đổi tạo giá trị bất biến trong bộ nhớ |

Ví dụ `List.of("A", "B")` không cho thêm qua `add`; nó là list unmodifiable. Nhưng Java List API đó **không cung cấp một persistent append hoạt động bằng path copying**. Muốn cập nhật, ta có thể tự tạo list khác hoặc sử dụng thư viện với hợp đồng persistent.

### 1.2. Vì sao tên gọi “bền vững” dễ hiểu sai?

“Bền vững” ở đây mô tả **bản cũ không bị xóa bởi cập nhật**, không phải “nút không bao giờ bị thu gom rác”. Khi không còn tham chiếu từ bất kỳ root nào, JVM hoàn toàn có thể thu hồi các nút không còn truy cập được.

## 2. Bài toán: nhiều phiên bản của một trạng thái

Giả sử ứng dụng có cấu hình:

```text
Config v0:
  theme = "light"
  fontSize = 14
  notifications = true

Config v1:
  theme = "dark"
  fontSize = 14
  notifications = true
```

Nếu dữ liệu là một object phẳng với ba trường, tạo bản sao mới không đáng kể. Nhưng cấu hình thật có thể có hàng chục nghìn mục, nhiều cây con chứa role, permission, preference, policy và feature flags.

Nếu mỗi lần đổi `theme` lại copy **mọi nhánh**, tổng thời gian và bộ nhớ tạm có thể tăng lớn. Nếu chỉ tạo object mới trên đường tới `theme`, còn các nhánh khác **tái sử dụng**, mỗi phiên bản nhẹ hơn về số nút mới.

### 2.1. Mô hình update thuần

```java
NewState next = previous.withTheme("dark");
```

Về ngữ nghĩa:

\[
update : (State, Change) \rightarrow State
\]

Không phải:

```java
previous.setTheme("dark"); // Biến đổi chính object trước.
```

Lõi biến đổi thuần trả trạng thái mới, cho phép so sánh, rollback hoặc replay theo yêu cầu.

### 2.2. Lợi ích cho suy luận

Với các phiên bản giữ nguyên:

- Debugger có thể giữ snapshot ở trước bước gây lỗi.
- Một test có thể kiểm tra `before` và `after` mà không phải phục hồi dữ liệu cũ.
- Undo có thể chọn lại root trước.
- Một tác vụ đọc snapshot không bị cập nhật giữa chừng **nếu toàn bộ đồ thị dữ liệu được chia sẻ cũng bất biến**.
- Các nhánh lịch sử có thể phát triển độc lập từ cùng bản gốc.

### 2.3. Không phải mọi nơi cần lưu phiên bản

Một pipeline chỉ tạo một giá trị đầu ra duy nhất có thể dùng builder mutable cục bộ rồi trả snapshot. Persistent data structure phát huy giá trị hơn khi cần **nhiều phiên bản đồng tồn tại, cập nhật nhỏ lặp lại, chia nhánh hoặc chia sẻ giữa các phần chương trình**.

## 3. Structural sharing: chia sẻ nút thay vì sao chép toàn cây

Hình dung một cây:

```text
Phiên bản v0:

          A
        /   \
       B     C
      / \   / \
     D   E F   G
```

Muốn thay giá trị `E` thành `E'`, một cấu trúc persistent **không thay E tại chỗ**. Nó có thể tạo:

```text
Phiên bản v1:

          A'             (nút mới)
        /    \
       B'     C          (C được chia sẻ với v0)
      /  \
     D    E'             (D được chia sẻ, E' là nút mới)
```

Trong khi đó, `v0` vẫn giữ:

```text
v0.root = A → B → E
v1.root = A' → B' → E'
```

Các nhánh `C` và `D` có thể **cùng một object vật lý** trong cả hai phiên bản. Vì chúng bất biến, không có nguy cơ phiên bản mới sửa dữ liệu mà phiên bản cũ đang đọc.

### 3.1. Sơ đồ chia sẻ tham chiếu

```mermaid
flowchart TD
    R0["v0 root: A"] --> B0["B"]
    R0 --> C["C (chia sẻ)"]
    B0 --> D["D (chia sẻ)"]
    B0 --> E["E"]

    R1["v1 root: A'"] --> B1["B'"]
    R1 --> C
    B1 --> D
    B1 --> E1["E'"]
```

Mũi tên ở đây là tham chiếu tới nút con. Việc cùng trỏ tới `C` và `D` **không nguy hiểm nếu các nút và toàn bộ giá trị chia sẻ không thay đổi**.

### 3.2. Quy tắc path copying

Cập nhật nút ở độ sâu `h` thường làm:

1. Tìm đường từ root đến vị trí cần đổi.
2. Xây nút mới tại vị trí đó.
3. Đi ngược lên và xây bản sao của từng tổ tiên trên đường.
4. Với mỗi nút mới, dùng lại tham chiếu đến **mọi nhánh con không đổi**.
5. Trả root mới; không sửa root cũ.

Số nút mới tỷ lệ với **độ dài đường tới vị trí cập nhật**, không nhất thiết với **tổng số nút của cây**.

### 3.3. Chia sẻ cấu trúc là một kỹ thuật, không phải một kiểu dữ liệu riêng

Linked list, balanced tree, vector trie, HAMT và một số cấu trúc rope/finger tree có chiến lược sharing khác nhau. Không có một thuật toán chung đảm bảo mọi phép `append`, `remove`, `lookup` đều nhanh như nhau.

## 4. Giải bài toán nhỏ nhất: persistent singly linked list

Danh sách liên kết đơn có dạng:

```text
A → B → C → ∅
```

Đầu mỗi nút chứa `value` và tham chiếu `next`.

### 4.1. Thêm ở đầu với O(1)

Từ danh sách:

```text
v0: A → B → C → ∅
```

Tạo nút mới `X` có `next` trỏ vào đầu `v0`:

```text
v1: X → A → B → C → ∅
        ↑
v0 ─────┘
```

Không phải copy `A,B,C`. Thao tác **prepend/cons** chỉ tạo một nút mới và một tham chiếu root mới.

\[
T_{\text{prepend}}=O(1),\qquad \text{nút mới}=O(1)
\]

### 4.2. Tail cũng O(1)

Để lấy phần đuôi của `v1`, chỉ giữ tham chiếu bắt đầu từ `A`:

```text
tail(v1) = v0 = A → B → C → ∅
```

Không cần xóa `X` hay copy ba nút còn lại.

### 4.3. Thay phần tử ở giữa phải copy tiền tố

Đổi `B` thành `b` trong danh sách `A→B→C`:

```text
v0: A  → B  → C → ∅
v2: A' → b' ────↑
```

Cần tạo `A'` và `b'` để không thay nút cũ. Nút `C` và phần đuôi sau nó được chia sẻ.

Với chỉ số `k` bắt đầu từ 0:

\[
T_{\text{replaceAt}(k)}=O(k+1)
\]

và số nút mới thường là `k+1`, nếu giá trị thực sự khác theo chính sách so sánh.

### 4.4. Append trên singly linked list

Để thêm vào **cuối** danh sách liên kết đơn bất biến, phải tạo lại toàn bộ đường từ head tới tail:

```text
v0: A → B → C → ∅
v3: A'→ B'→ C'→ D → ∅
```

Chi phí `append` là `O(n)` trong representation đơn giản này. Vì thế **persistent list không tự giải quyết mọi nhu cầu của một ArrayList**.

## 5. Độ phức tạp của các thao tác phụ thuộc representation

Một danh sách bất biến có thể có implementation với lợi thế lớn ở đầu nhưng không phù hợp để truy cập ngẫu nhiên.

| Thao tác | Singly linked list persistent | Mảng mutable thông thường |
| --- | --- | --- |
| Lấy phần tử đầu | O(1) | O(1) |
| Thêm vào đầu | O(1), một nút mới | Thường O(n), phải dịch phần tử |
| Lấy tail | O(1), chia sẻ phần đuôi | Có thể là view theo contract hoặc phải tạo bản sao |
| Truy cập chỉ số k | O(k) | O(1) |
| Thay phần tử k giữ bản cũ | O(k), copy tiền tố | Cần bản sao riêng nếu giữ cả hai phiên bản |
| Thêm cuối giữ bản cũ | O(n) | Copy dữ liệu hoặc cấu trúc khác |
| Duyệt tất cả | O(n) | O(n), locality thường khác |

Đối với array mutable, nếu **không cần giữ phiên bản cũ**, ghi `arr[k]=x` là O(1). Nếu cần snapshot cũ mà không cho sửa, sao chép array trước có chi phí O(n). Vì vậy khi so sánh thời gian phải so **cùng yêu cầu về snapshot**, không so persistent update với một in-place update làm mất lịch sử.

### 5.1. Complexity không nói hết hiệu năng

Một thao tác O(log n) với nhiều pointer indirection có thể chậm hơn copy mảng ngắn O(n) do cache locality. Big-O mô tả tốc độ tăng theo `n`, không tự cho biết hằng số, allocation, GC hay latency tại `n=20`.

### 5.2. Stack depth của đệ quy

Cách viết `replaceAt` đệ quy rất tự nhiên với linked list, nhưng nếu `k` cực lớn, Java không bảo đảm tối ưu *tail-call elimination*. Có nguy cơ `StackOverflowError`. Với dữ liệu rất sâu, dùng thuật toán lặp thích hợp hoặc chọn cấu trúc dữ liệu khác.

## 6. Persistent tree: copy đường từ root đến nút thay đổi

Cây tìm kiếm nhị phân (**BST**) có quy tắc:

```text
mọi khóa ở left < key(root)
mọi khóa ở right > key(root)
```

Ví dụ:

```text
        10
      /    \
     5      15
    / \
   3   7
```

Cập nhật giá trị ở key `5`:

```text
v0: root(10) → left(5), right(15)
v1: root'(10) → left'(5), right(15)  ← dùng lại right
```

Nút `3`, `7` và cả cây `15` không đổi; có thể chia sẻ.

### 6.1. Thay một giá trị

Một implementation thuần có dạng giả mã:

```text
put(node, key, value):
  if node = null:
    return NewNode(key, value, null, null)

  if key = node.key:
    return NewNode(node.key, value, node.left, node.right)

  if key < node.key:
    return NewNode(
      node.key, node.value,
      put(node.left, key, value),
      node.right  // chia sẻ
    )

  return NewNode(
    node.key, node.value,
    node.left,   // chia sẻ
    put(node.right, key, value)
  )
```

Đây là **path copying**. Không có lời gọi `node.left = ...`, vì mỗi node là bất biến.

### 6.2. Chiều cao h quyết định chi phí

Với cây có độ cao `h`:

\[
T_{\text{get}}=O(h),\qquad
T_{\text{put}}=O(h),\qquad
\text{nút mới}=O(h)
\]

Nếu cây cân bằng, `h=O(log n)`. Nếu BST **không tự cân bằng**, chèn khóa đã sắp xếp có thể làm cây lệch thành dây dài:

```text
1
 \
  2
   \
    3
     \
      4
```

Khi đó `h=O(n)`. Một “persistent BST” không tự động là persistent map production tốt.

### 6.3. Xóa cần chú ý hơn thêm

Xóa nút lá có thể tạo lại đường đi đơn giản. Xóa nút có hai con cần chọn predecessor/successor hoặc kết hợp hai cây, rồi dựng đường mới theo quy tắc BST. Nếu cây phải cân bằng, việc xóa còn có thể yêu cầu rotation/rebalancing.

Không thể chỉ “bỏ liên kết cũ” trên một nút đang được phiên bản trước chia sẻ; phải tạo các nút thay thế phù hợp.

## 7. Cây cân bằng persistent: AVL và Red–Black tree

Vì BST lệch có thể O(n), nhiều cấu trúc Map/Set persistent dựa trên **cây tìm kiếm tự cân bằng**.

### 7.1. AVL tree

AVL duy trì chênh lệch độ cao hai cây con trong giới hạn. Khi chèn hoặc xóa gây mất cân bằng, thuật toán quay trái/phải hoặc quay kép theo các trường hợp thích hợp.

Trong biến thể immutable:

- Rotation **không sửa node cũ**.
- Tạo một số node mới để mô tả cây sau rotation.
- Những nhánh không liên quan vẫn được chia sẻ.
- Cập nhật đi qua đường có chiều cao O(log n).

### 7.2. Red–Black tree

Cây đỏ–đen dùng màu và các invariant để giữ chiều cao O(log n). Một implementation persistent cũng dựng node mới khi đổi màu/quay cây, không sửa trực tiếp node đang được version cũ giữ.

### 7.3. Một điểm cần nhớ

**Path copying** là cơ chế giữ phiên bản; **balancing** là cơ chế khống chế chiều cao. Hai trách nhiệm khác nhau:

| Trách nhiệm | Câu hỏi |
| --- | --- |
| Persistence | Bản cũ còn đúng không khi bản mới được cập nhật? |
| Balancing | Worst-case chiều cao có bị lệch tới n không? |
| Comparator | Khóa được sắp xếp bằng quy tắc nhất quán nào? |
| API semantics | Thứ tự duyệt, null, equality và lỗi thế nào? |

Một cây có thể persistent nhưng không cân bằng; có thể cân bằng nhưng mutable; hoặc vừa persistent vừa cân bằng.

## 8. Persistent vector: truy cập ngẫu nhiên nhờ trie phân nhánh rộng

Singly linked list hợp lý cho `head/tail/prepend`, nhưng không thuận tiện cho index-based access. **Persistent vector** thường dùng cây phân nhánh rộng, chẳng hạn **bit-partitioned vector trie**.

Thay vì cây nhị phân với mỗi node tối đa 2 con, một node có thể chứa tối đa **32 nhánh**. Chỉ số được chia thành nhóm bit để định tuyến từ root tới leaf.

### 8.1. Trực giác chia nhóm 5 bit

Vì \(32 = 2^5\), mỗi tầng có thể dùng 5 bit của chỉ số:

```text
index bits:
[nhóm cao] [nhóm giữa] [nhóm thấp]
     ↓          ↓           ↓
    root      child        leaf slot
```

Hình minh họa:

```text
             Root
       /      |      \
    Node0   Node1   Node2
    /...     /...     /...
  values   values   values
```

Cây có branching factor lớn nên với lượng phần tử rất lớn, số tầng vẫn thấp. Tuy nhiên, **cách tổ chức tail, slot rỗng, rebalance và index semantics** khác nhau giữa thư viện; không phải mọi persistent vector đều giống nhau.

### 8.2. Cập nhật một index

```text
v0: root → A → B → [value i]
v1: root'→ A'→ B'→ [new value i]
```

Chỉ tạo node trên đường chỉ số và leaf cần đổi; các child khác được dùng lại.

Với branching factor \(B\):

\[
T_{\text{get}} \approx O(\log_B n)
\]

\[
T_{\text{set}} \approx O(\log_B n)
\]

Mỗi cập nhật phải tạo một số node mới trên đường đi và có thể copy các mảng slot nhỏ trong node. Các chi tiết này ảnh hưởng **allocation** và cache.

### 8.3. Append không luôn O(1) trong mọi trường hợp

Nhiều implementation vector trie có một **tail buffer** để thêm cuối nhanh ở trường hợp phổ biến. Khi tail đầy, phải tích hợp nó vào cây; đôi khi root phải lớn thêm. Độ phức tạp chính xác phụ thuộc implementation và cách tính amortized/worst-case.

Không nên phát biểu “mọi persistent vector append là O(1)” hoặc “mọi append luôn phải copy n phần tử”. Cần đọc contract của cấu trúc cụ thể.

### 8.4. Khi nào dùng persistent vector?

Khi cần:

- Index-based read/update thường xuyên.
- Nhiều phiên bản tồn tại.
- Undo/redo có snapshot của cả sequence.
- Ánh xạ `map` hoặc splice theo index mà không sửa bản cũ.
- Tránh sao chép toàn bộ mảng ở mỗi cập nhật nhỏ.

Nếu chỉ streaming một lần rồi bỏ dữ liệu, một mảng/ArrayList thông thường có thể đơn giản và nhanh hơn.

## 9. Persistent Hash Map và HAMT

Một persistent map cần tìm/ghi theo khóa nhanh nhưng không muốn copy toàn bộ `HashMap` cho mỗi thay đổi. **Hash Array Mapped Trie (HAMT)** là một hướng thiết kế phổ biến cho các immutable hash map.

### 9.1. Phân tuyến bằng các phần của hash

Thay vì so sánh khóa theo thứ tự như BST:

1. Tính hash của khóa.
2. Dùng một nhóm bit để chọn nhánh tầng hiện tại.
3. Dùng nhóm bit tiếp theo cho tầng sau.
4. Đến leaf hoặc collision node để kiểm tra khóa.
5. Khi thêm/sửa, dựng các nút trên đường tới khóa; nhánh khác chia sẻ.

Với 5 bit mỗi tầng, có tối đa 32 lựa chọn trên mỗi cấp.

```text
hash(k) = [bít nhóm 0][bít nhóm 1][bít nhóm 2]...

        root
         ↓ nhóm 0
       branch
         ↓ nhóm 1
       branch
         ↓
    leaf/collision
```

### 9.2. Bitmap nén child slots

Nếu mỗi node cấp phát sẵn 32 con dù chỉ có 2 khóa đi qua, có thể lãng phí. Một số HAMT dùng **bitmap** để đánh dấu slot thực sự có child, rồi lưu mảng child ngắn.

Số slot trước bit `k` được tính từ số bit đã bật trước nó (*popcount*) trong bitmap, từ đó ánh xạ vị trí logic sang vị trí mảng nén.

Đây là **chi tiết implementation**, không phải điều kiện bắt buộc của mọi hash trie.

### 9.3. Collision không biến mất

Hai khóa có thể cùng hash, hoặc cùng phần hash trên nhiều tầng. HAMT cần cơ chế như collision node để phân biệt khóa bằng equality. Hiệu năng còn phụ thuộc **phân bố hash** và chiến lược xử lý collision.

Không thể nói mọi thao tác HAMT đều O(1) worst-case độc lập với số lượng khóa. Với hash phân bố tốt và implementation phù hợp, đường đi thường ngắn; va chạm bất lợi có thể làm tốn thêm thời gian/bộ nhớ.

### 9.4. So với balanced tree

| Thuộc tính | Persistent balanced tree | Persistent hash trie/HAMT |
| --- | --- | --- |
| Định tuyến | So sánh khóa | Các bit của hash |
| Duyệt sorted order | Tự nhiên theo comparator | Thường không bảo đảm thứ tự sắp xếp |
| Tìm/ghi | O(log n) worst-case nếu cân bằng đúng | Thường đường ngắn với hash tốt; phụ thuộc collisions |
| Chi phí cập nhật | Copy path + rebalance nếu cần | Copy path + thay bitmap/collision |
| Yêu cầu với key | Comparator nhất quán | Hash/equality ổn định |
| Hợp đồng iteration | Có thể sorted | Phụ thuộc thư viện |

Chọn cấu trúc theo **kiểu truy vấn và hợp đồng iteration**, không chỉ số chữ trong tên HAMT.

## 10. Structural sharing khác shallow copy như thế nào?

Cả hai đều có thể giữ tham chiếu đến object cũ, nhưng **mô hình đảm bảo khác nhau**.

### 10.1. Shallow copy của mảng object

```java
record Item(String sku, List<String> tags) {}

List<Item> original = new ArrayList<>();
original.add(new Item("BOOK", new ArrayList<>(List.of("edu"))));

List<Item> copied = new ArrayList<>(original);

// "copied" là list khác, nhưng Item và tags được chia sẻ.
copied.get(0).tags().add("sale");

// original.get(0).tags() cũng thấy "sale".
```

Đây là **chia sẻ các phần tử mutable**, không phải sự bất biến an toàn.

### 10.2. Structural sharing trong persistent structure

Sự chia sẻ có chủ đích chỉ an toàn khi:

- Các node được chia sẻ không thay đổi.
- Key/value lồng bên trong giữ semantics bất biến hoặc được snapshot phù hợp.
- Không lộ tham chiếu đến internal mutable array mà caller sửa được.
- Không dùng callback có thể mutate node trong quá trình traversal.

Với các điều kiện đó, chia sẻ là **tối ưu hóa không làm đổi giá trị**.

### 10.3. Java `List.copyOf` không phải một thư viện persistent vector

```java
List<String> snapshot = List.copyOf(mutableList);
```

Nó cung cấp list không sửa được qua API, không tự sinh ra thao tác `snapshot.setPersistent(index, value)` sử dụng path-copy trie. Implementation có thể tái sử dụng một số nguồn đã unmodifiable theo contract; không nên suy ra **cách nó chia sẻ bộ nhớ**.

### 10.4. `Collections.unmodifiableList` là view

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");

// view lúc này cũng nhìn thấy "B".
```

Bản view không cho sửa **qua view**, nhưng phần tử có thể đổi nếu source đổi. Vì thế view không phải snapshot độc lập hoặc persistent version.

## 11. Deep immutability và hợp đồng khóa/giá trị

Một persistent map có thể bất biến về **các node nội bộ** nhưng vẫn không an toàn nếu value là object mutable.

```java
Map<String, List<String>> mutableValues = new HashMap<>();
mutableValues.put("roles", new ArrayList<>(List.of("viewer")));
```

Nếu một value `List<String>` được đặt vào cây bất biến mà vẫn có alias mutable bên ngoài, caller có thể sửa danh sách quyền mà **không tạo version mới**. Snapshot logic sẽ thay đổi “xuyên thời gian”.

### 11.1. Nguyên tắc khi đưa value vào persistent map

- Dùng value object bất biến, chẳng hạn `record UserRole(String name)` với component bất biến.
- Hoặc thực hiện defensive copy đúng tầng trước khi thêm vào.
- Hoặc document rõ caller phải không mutate value/key và kiểm tra ở boundary.
- Không để iterator hoặc accessor lộ node/mảng nội bộ mutable.

### 11.2. Key còn phải ổn định

Nếu key thay đổi kết quả `compareTo`, `hashCode` hoặc `equals` **sau khi insert**, cấu trúc lookup có thể không tìm được key hoặc vi phạm invariant sắp xếp/hash.

Trong mẫu Java, key loại `Integer` là bất biến và `Comparable` ổn định. Nếu dùng khóa domain custom, cần hợp đồng comparator/equality phù hợp.

### 11.3. “final” khác “deep immutable”

`final List<T> items` cấm gán lại tham chiếu `items`, **không cấm `items.add(...)`**. `record` tự động lưu component trong final field nhưng cũng không deep-copy nested collection. Persistence an toàn yêu cầu **cả đường dữ liệu có thể quan sát được** thỏa hợp đồng.

## 12. Phiên bản, giá trị và reference identity

Hai version có thể **dùng chung một phần bộ nhớ**, nhưng mỗi root biểu diễn một giá trị trạng thái riêng.

```text
v0 = {a: 1, b: 2}
v1 = v0.put(a, 10)

value(v0) = {a: 1, b: 2}
value(v1) = {a: 10, b: 2}
```

Nhánh chứa `b` có thể có **reference identity trùng nhau** trong cả hai version. Việc giống tham chiếu đó chỉ là đặc điểm implementation; API chính nên đưa ra **hợp đồng giá trị**.

### 12.1. Khi giá trị không đổi

```text
v2 = v0.put(a, 1)  // a vốn đã là 1
```

Một implementation có thể trả **chính root cũ** để tránh cấp phát. Nhưng đây là tối ưu hóa tùy implementation, không được mặc định mọi thư viện persistent đều dùng identical object.

### 12.2. Equality phải được định nghĩa

- `==` trên reference Java đo **cùng một object**.
- `equals` có thể đo **nội dung** nếu class triển khai.
- Một custom map đơn giản chưa override `equals` thì không nên dùng `map1.equals(map2)` để khẳng định hai Map có cùng cặp khóa–giá trị.
- Kiểm tra nội dung bằng `get`/entries hoặc API equality theo contract.

### 12.3. Referential transparency ở mức mô hình giá trị

Trong FP, chúng ta thường suy luận rằng một phép cập nhật trả một **giá trị có nghĩa xác định**, không tạo side effect trên version cũ. Nhưng việc cấp phát object có thể được quan sát bằng identity, memory profiler và GC trong Java. Đừng đánh đồng **tương đương ngữ nghĩa** với **cùng một tham chiếu vật lý**.

## 13. Chi phí thời gian và bộ nhớ: bảng tổng hợp

Các ký hiệu:

- `n`: số phần tử.
- `h`: chiều cao cây.
- `B`: hệ số phân nhánh của trie.
- `k`: index/độ dài tiền tố trong linked list.
- “Node mới” tính số nút cần cấp phát để giữ phiên bản cũ, không tính chi phí object wrappers/helper.

| Cấu trúc | Truy cập | Cập nhật giữ phiên bản cũ | Nút mới xấp xỉ | Lưu ý |
| --- | --- | --- | --- | --- |
| Persistent singly list | Index k: O(k) | Prepend O(1), replace k O(k), append O(n) | 1 hoặc O(k)/O(n) | Chia sẻ phần đuôi |
| Persistent BST không cân bằng | O(h) | O(h) | O(h) | `h` có thể bằng n |
| Persistent AVL/RB tree | O(log n) | O(log n) | O(log n) | Có thao tác cân bằng |
| Persistent vector trie | O(log_B n) | Set O(log_B n) | Theo chiều sâu trie | Tail/append tùy thư viện |
| Persistent HAMT | Phụ thuộc độ sâu hash/collision | Copy đường hash | Theo đường cập nhật | Không mặc định sorted |
| Copy toàn `ArrayList` | Index O(1) | Copy trước update O(n) | O(n) slot refs | Locality thường tốt |
| Mutable array không giữ cũ | Index O(1) | Set O(1) | 0 khi capacity đủ | Không có persistence |

### 13.1. Một phép so sánh mô hình giả định

Với một cây cân bằng có `n ≈ 1.000.000`, chiều cao nhị phân lý tưởng ở khoảng vài chục mức. Cập nhật một leaf có thể phải tạo khoảng `O(log₂ n)` node thay vì copy một triệu entry.

Tuy nhiên, con số node thực còn phụ thuộc **metadata, balancing, node arity, compression và chính sách trùng giá trị**. Đây là lập luận complexity, **không phải kết quả benchmark trên JVM**.

### 13.2. Cost của một node

Một node Java có object header, reference fields, padding và allocation/GC cost. Không thể lấy “20 nodes” rồi suy ra “chỉ tốn đúng 20×8 byte” vì còn layout, compressed oops và implementation JVM.

### 13.3. Tính toán snapshot cần xét tổng chi phí

Nếu giữ `m` phiên bản của mỗi cấu trúc có `n` phần tử:

- Copy toàn bộ: có thể cần khoảng O(mn) entry references.
- Path-copy trên cây cân bằng với mỗi version chỉ một update: về số node mới có thể khoảng O(n + m log n).
- Nhưng các version có thể chứa **những nhánh khác nhau lớn** hoặc giữ các value objects lớn, nên tổng bộ nhớ thật phụ thuộc cách cập nhật và phiên bản được giữ.

Không coi công thức thứ hai là cam kết dung lượng từ một library bất kỳ.

## 14. Những gì structural sharing không giải quyết được

Persistent data structures là công cụ thiết kế, không phải tối ưu hóa miễn phí.

### 14.1. Allocation và garbage collection

Mỗi lần update có thể tạo path mới. Nếu update hàng triệu lần/giây, allocation rate và GC có thể thành bottleneck. Một phiên bản mới nhẹ hơn full copy nhưng vẫn **không có nghĩa zero allocation**.

### 14.2. Cache locality

Array liên tục trong bộ nhớ thường có locality tốt. Linked nodes hoặc trie với nhiều reference có thể tăng pointer chasing/cache miss. Một thuật toán O(log n) có thể thua một lần copy mảng nhỏ O(n) do hằng số.

### 14.3. Retention của các phiên bản cũ

Nếu một danh sách Undo giữ 10.000 root, mọi node còn được tham chiếu từ những root đó vẫn có thể sống trong heap, kể cả node đã bị “xóa” khỏi bản mới.

GC chỉ giải phóng khi **không còn root nào giữ**. Do đó cần chính sách:

- Giới hạn số snapshot.
- Gộp hoặc nén lịch sử nếu thích hợp.
- Cắt history theo retention policy.
- Đảm bảo cache không giữ old roots vô hạn.
- Kiểm tra heap usage và GC dưới workload thật.

### 14.4. Không tự giải quyết serialization

Lưu một DAG có shared nodes vào JSON đơn giản có thể tạo ra bản sao lặp lại khi serialize, hoặc mất identity sharing khi deserialize. Muốn bảo tồn sharing qua lưu trữ phải dùng định dạng/thuật toán có hỗ trợ graph hoặc chia sẻ theo hash/ID riêng.

### 14.5. Không tự bảo đảm atomic transaction

Một immutable root có thể được publish atomically qua một reference, nhưng **nhiều database, thanh toán, email hoặc nhiều object ngoài root** vẫn cần transaction/coordination phù hợp.

## 15. Các mô hình sử dụng thực tế

### 15.1. Undo / redo trong trình biên tập

```text
history = [state0, state1, state2]
current = state2

Undo → current = state1
Redo → current = state2
```

Không cần đảo ngược từng phép sửa nếu giữ snapshot phù hợp. Tuy nhiên, history lớn phải có retention và chiến lược lưu trữ; một ứng dụng đồ họa còn có thể dùng command log hoặc delta vì payload quá lớn.

### 15.2. Time-travel debugging

Sau mỗi pure state transition:

```text
s0 --Action A--> s1 --Action B--> s2
```

Ta có thể giữ các root `s0, s1, s2` để tái hiện trạng thái và tìm bước đầu tiên xuất hiện sai lệch.

Điều kiện: mọi dữ liệu chia sẻ phải thực sự ổn định, và các tác dụng phụ ngoài như gửi mail hoặc ghi DB **không được tự động phát lại** chỉ vì đã phát lại state transition.

### 15.3. Branch/fork và speculative computation

```text
          s0
         /  \
       s1a  s1b
       /      \
     s2a      s2b
```

Hai nhánh có thể dùng chung phần lớn cấu trúc từ `s0`. Chọn nhánh phù hợp không đòi sửa bản gốc. Nhưng “merge hai nhánh” là **một nghiệp vụ riêng**, không tự đơn giản chỉ vì có structural sharing.

### 15.4. Reducer và state application

Một reducer thuần:

```java
AppState next = reduce(previous, action);
```

có thể trả root mới chỉ thay một phần trạng thái. Điều này giúp kiểm tra state transitions bằng unit test. Nếu UI framework dựa trên reference identity để phát hiện thay đổi, cần hiểu hợp đồng của framework; một update có nội dung không đổi có thể trả cùng instance, nhưng không nên dựa vào điều đó nếu API không bảo đảm.

### 15.5. Snapshot cho nhiều reader

Nếu nhiều thread đọc **một root bất biến được công bố an toàn**, không cần khóa riêng để bảo vệ các node bất biến. Writer có thể tạo root mới và công bố nó. Nhưng value object mutable bên trong sẽ phá giả định này, và nhiều writer cần cơ chế điều phối.

## 16. Concurrency: immutable snapshot và AtomicReference/CAS

Với một trạng thái đơn chứa persistent map, có thể công bố root qua `AtomicReference`:

```java
AtomicReference<PersistentBstMap<Integer, String>> ref =
    new AtomicReference<>(initialMap);
```

Một phép update thuần:

```java
ref.updateAndGet(oldState ->
    oldState.put(42, "updated")
);
```

`oldState` không bị sửa. Một reader đã giữ tham chiếu `oldState` có thể tiếp tục xem snapshot của mình, còn reader mới thấy root vừa công bố.

### 16.1. Vì sao callback phải thuần?

`AtomicReference.updateAndGet` có thể gọi hàm cập nhật **nhiều lần** khi CAS thất bại do cạnh tranh. Nếu callback:

```java
oldState -> {
    sendEmail(); // Sai: có thể lặp.
    return oldState.put(42, "updated");
}
```

thì email có thể được gửi nhiều lần ngay cả khi chỉ một root được công bố thành công. Không làm I/O hoặc cập nhật global trong hàm được dùng làm retry transformation.

### 16.2. Atomic publish khác transaction

CAS trên **một reference** hỗ trợ điều kiện nguyên tử cho root đó. Nó không tự bảo đảm:

- Ghi đồng thời hai reference thành một transaction.
- Cập nhật nhiều bản ghi database.
- Gửi thông báo đúng một lần.
- Giải quyết yêu cầu nghiệp vụ khi hai người cùng chỉnh **cùng một khóa**.
- Bảo đảm rằng caller chỉ đọc các root nhất quán với dữ liệu ngoài nếu không có protocol.

Nếu cần invariant đa nguồn, cần thiết kế transaction/version/idempotency ở shell.

### 16.3. Safe publication

`AtomicReference` cung cấp semantics đồng bộ cần thiết cho việc công bố root trong Java. Các node với field `final` giúp giữ trạng thái cấu trúc ổn định, nhưng **không cứu được value mutable** hoặc việc object bị leak khi đang xây.

### 16.4. Khi conflict có ý nghĩa nghiệp vụ

Hai phép cập nhật độc lập có thể được CAS retry để áp dụng lên root mới nhất, nhưng khi input mang ý nghĩa “cập nhật nếu version vẫn là X”, việc retry vô điều kiện có thể làm sai hợp đồng. Cần kiểm tra version ở state transition hoặc từ chối xung đột theo thiết kế.

## 17. Functional transformations: map, fold, composition và sharing

Lập trình hàm thường biến đổi toàn collection bằng `map`, `filter`, `fold` hoặc `flatMap`. Không phải thao tác nào cũng tận dụng cùng lượng structural sharing.

### 17.1. Thay một path khác map toàn bộ

```text
state.withUser(42, userUpdated)
```

chỉ thay một đường trong cây Map có thể copy O(log n) node.

```text
users.map(user -> transform(user))
```

nếu thay đổi **mọi phần tử**, có thể phải tạo phần lớn hoặc toàn bộ cấu trúc mới. Một số thư viện có thể giữ nguyên nhánh không đổi, nhưng điều đó là tối ưu hóa cụ thể, không tự suy ra từ tên `map`.

### 17.2. Fold có thể dùng accumulator bất biến

```text
foldLeft(initial, items, update)
```

Nếu mỗi update tạo một persistent version, ta có thể giữ hoặc bỏ các version trung gian. Khi không cần giữ history, một builder cục bộ có thể giảm allocation. Khi cần debug từng bước, version history lại mang giá trị rõ.

### 17.3. Functor law xét theo giá trị

Luật composition của `map` thường được phát biểu:

\[
map(g, map(f, xs)) \equiv map(g\circ f, xs)
\]

Ký hiệu `≡` ở đây cần hiểu là **tương đương về giá trị theo hợp đồng**, không phải cùng reference identity hoặc allocation count. Nếu callback có hiệu ứng, kết quả quan sát có thể khác, đặc biệt khi evaluation lazy hoặc song song.

### 17.4. Monad không làm giảm allocation tự động

`flatMap` cho phép hợp thành phép tính trong ngữ cảnh như Optional/Result/List, nhưng không bảo đảm persistent storage tối ưu. Cần phân biệt **trừu tượng đại số về cách hợp thành** với **representation vật lý của dữ liệu**.

### 17.5. Lazy evaluation cũng khác persistence

Một lazy sequence trì hoãn tính phần tử cho tới khi cần. Persistent collection lưu nhiều phiên bản còn truy cập được. Có cấu trúc vừa lazy vừa persistent, nhưng **hai tính chất độc lập**. Cấu trúc lazy còn có thể có cache memoized với state nội bộ cần đồng bộ trong môi trường nhiều thread.

## 18. Chọn representation theo workload, không theo nhãn “immutable”

Hãy xác định thao tác nào quan trọng nhất.

| Workload | Lựa chọn đáng cân nhắc | Cần kiểm tra thêm |
| --- | --- | --- |
| Thêm ở đầu và lấy tail thường xuyên | Persistent singly list | Random access chậm |
| Nhiều cập nhật theo khóa, cần sorted iteration | Persistent balanced tree | Comparator và chi phí rebalance |
| Nhiều cập nhật Map theo key, không cần sort | Persistent HAMT | Hash quality/collision, iteration contract |
| Nhiều truy cập/cập nhật theo index | Persistent vector trie | Tail, concat, slicing, memory locality |
| Dựng dữ liệu một lần rồi đọc | Mutable builder → immutable snapshot | Ownership và defensive copy |
| Phần lớn ghi in-place, không giữ history | Mutable array/map có owner rõ | Concurrency, rollback và alias |
| Undo/redo nhiều bước | Persistent versions hoặc command log | Retention/GC và nghĩa redo |
| Nhiều reader, ít writer | Immutable root + atomic publication | Snapshot freshness, value deep immutability |
| Cần persistence sau restart | Database/log/serialization | Durability không đến từ structural sharing |

### 18.1. Dùng thư viện khi phù hợp

Một persistent vector/HAMT production đòi hỏi nhiều xử lý tinh tế: collisions, balancing, iteration, hash consistency, null policy, memory layout, concurrent usage và performance. **Không nên tự xây library tổng quát chỉ vì bản demo BST hoạt động.**

Đánh giá thư viện theo:

- Contract của API và complexity công bố.
- Equality/hash/comparator của key.
- Cách xử lý null và element mutability.
- Khả năng serialization và chuyển đổi với Java collections.
- Độ trưởng thành, test, bảo trì và nâng cấp.
- Benchmark trên workload thực của dự án.

### 18.2. Không ép team dùng cấu trúc phức tạp khi chưa cần

Nếu `N=30`, update vài lần mỗi ngày, một bản `List.copyOf` mới có thể đủ dễ hiểu. Với `N=1.000.000` và hàng nghìn snapshot, chia sẻ cấu trúc có thể đáng giá hơn. Đây là **giả thuyết cần đo**, không phải một ngưỡng cố định.

## 19. Chương trình Java 17+ hoàn chỉnh: list và BST persistent

Bản demo có hai cấu trúc:

1. `PList<T>` — danh sách liên kết có `prepend`, `tail`, `get`, `replaceAt`. Mọi thao tác “sửa” đều trả object mới; path-copy chia sẻ phần đuôi.
2. `PMap<K,V>` — persistent **BST không cân bằng**, có `put`, `get`, `keysInOrder` và `size`. Khi cập nhật một key, các nhánh không đổi được tái sử dụng.

Mục đích là nhìn thấy **reference sharing thật**, không tối ưu hiệu năng. Với chuỗi chèn khóa có thứ tự, BST có thể lệch O(n), và các hàm đệ quy sâu có thể gây `StackOverflowError`. Không dùng implementation này để thay thế persistent Map production.

Lưu mã vào tệp `PersistentStructureSharingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

public class PersistentStructureSharingDemo {

    // Một nút bất biến, chỉ lưu value và tham chiếu next.
    static final class Link<T> {
        final T value;
        final Link<T> next;

        Link(T value, Link<T> next) {
            this.value = Objects.requireNonNull(value);
            this.next = next;
        }
    }

    static final class PList<T> {
        private final Link<T> head;
        private final int size;

        private PList(Link<T> head, int size) {
            this.head = head;
            this.size = size;
        }

        static <T> PList<T> empty() {
            return new PList<>(null, 0);
        }

        int size() {
            return size;
        }

        boolean isEmpty() {
            return size == 0;
        }

        PList<T> prepend(T value) {
            return new PList<>(
                new Link<>(value, head),
                Math.addExact(size, 1)
            );
        }

        PList<T> tail() {
            if (isEmpty()) {
                throw new NoSuchElementException(
                    "Không có tail của list rỗng"
                );
            }

            // Chỉ đổi root; các nút sau head được chia sẻ.
            return new PList<>(head.next, size - 1);
        }

        T get(int index) {
            Objects.checkIndex(index, size);

            Link<T> current = head;

            for (int i = 0; i < index; i++) {
                current = current.next;
            }

            return current.value;
        }

        PList<T> replaceAt(int index, T value) {
            Objects.checkIndex(index, size);
            Objects.requireNonNull(value);

            Link<T> nextHead = replace(head, index, value);

            return nextHead == head
                ? this
                : new PList<>(nextHead, size);
        }

        // Copy tiền tố; dùng lại suffix không thay đổi.
        private static <T> Link<T> replace(
            Link<T> current,
            int index,
            T value
        ) {
            if (index == 0) {
                return Objects.equals(current.value, value)
                    ? current
                    : new Link<>(value, current.next);
            }

            Link<T> next =
                replace(current.next, index - 1, value);

            return next == current.next
                ? current
                : new Link<>(current.value, next);
        }

        List<T> toList() {
            List<T> values = new ArrayList<>(size);
            Link<T> current = head;

            while (current != null) {
                values.add(current.value);
                current = current.next;
            }

            return List.copyOf(values);
        }
    }

    // Cây bất biến. count lưu kích thước cây con.
    static final class BNode<K, V> {
        final K key;
        final V value;
        final BNode<K, V> left;
        final BNode<K, V> right;
        final int count;

        BNode(
            K key,
            V value,
            BNode<K, V> left,
            BNode<K, V> right
        ) {
            this.key = Objects.requireNonNull(key);
            this.value = Objects.requireNonNull(value);
            this.left = left;
            this.right = right;
            this.count = Math.addExact(
                1,
                Math.addExact(
                    left == null ? 0 : left.count,
                    right == null ? 0 : right.count
                )
            );
        }
    }

    static final class PMap<
        K extends Comparable<? super K>, V
    > {
        private final BNode<K, V> root;

        private PMap(BNode<K, V> root) {
            this.root = root;
        }

        static <K extends Comparable<? super K>, V>
        PMap<K, V> empty() {
            return new PMap<>(null);
        }

        int size() {
            return root == null ? 0 : root.count;
        }

        Optional<V> get(K key) {
            Objects.requireNonNull(key);

            BNode<K, V> current = root;

            while (current != null) {
                int comparison = key.compareTo(current.key);

                if (comparison == 0) {
                    return Optional.of(current.value);
                }

                current = comparison < 0
                    ? current.left
                    : current.right;
            }

            return Optional.empty();
        }

        PMap<K, V> put(K key, V value) {
            Objects.requireNonNull(key);
            Objects.requireNonNull(value);

            BNode<K, V> nextRoot =
                insert(root, key, value);

            // Nếu value không đổi theo equals:
            // không cần tạo version mới ở wrapper.
            return nextRoot == root
                ? this
                : new PMap<>(nextRoot);
        }

        private BNode<K, V> insert(
            BNode<K, V> current,
            K key,
            V value
        ) {
            if (current == null) {
                return new BNode<>(
                    key, value, null, null
                );
            }

            int comparison =
                key.compareTo(current.key);

            if (comparison == 0) {
                return Objects.equals(current.value, value)
                    ? current
                    : new BNode<>(
                        current.key,
                        value,
                        current.left,
                        current.right
                    );
            }

            if (comparison < 0) {
                BNode<K, V> nextLeft =
                    insert(current.left, key, value);

                return nextLeft == current.left
                    ? current
                    : new BNode<>(
                        current.key,
                        current.value,
                        nextLeft,
                        current.right
                    );
            }

            BNode<K, V> nextRight =
                insert(current.right, key, value);

            return nextRight == current.right
                ? current
                : new BNode<>(
                    current.key,
                    current.value,
                    current.left,
                    nextRight
                );
        }

        List<K> keysInOrder() {
            List<K> keys = new ArrayList<>(size());
            collect(root, keys);
            return List.copyOf(keys);
        }

        private void collect(
            BNode<K, V> current,
            List<K> out
        ) {
            if (current == null) {
                return;
            }

            collect(current.left, out);
            out.add(current.key);
            collect(current.right, out);
        }
    }

    static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // A) Persistent list: tạo version bằng cons.
        PList<String> empty = PList.empty();

        PList<String> list0 = empty
            .prepend("C")
            .prepend("B")
            .prepend("A");

        PList<String> list1 = list0.prepend("X");
        PList<String> list2 = list0.replaceAt(1, "b");

        check(
            list0.toList().equals(List.of("A", "B", "C")),
            "list0 bị thay đổi"
        );

        check(
            list1.toList().equals(List.of("X", "A", "B", "C")),
            "prepend sai"
        );

        check(
            list2.toList().equals(List.of("A", "b", "C")),
            "replaceAt sai"
        );

        check(
            list0.tail().toList().equals(List.of("B", "C")),
            "tail sai"
        );

        // Reference identity chỉ dùng trong test implementation.
        check(
            list1.head.next == list0.head,
            "Prepend chưa chia sẻ toàn suffix"
        );

        check(
            list2.head.next.next == list0.head.next.next,
            "replaceAt chưa chia sẻ suffix C"
        );

        PList<String> sameList = list0.replaceAt(1, "B");

        check(
            sameList == list0,
            "No-op update đáng ra giữ chính root"
        );

        // B) BST persistent: chèn vài key để nhìn path-copy.
        PMap<Integer, String> map0 = PMap.empty();

        PMap<Integer, String> map1 = map0
            .put(10, "ten")
            .put(5, "five")
            .put(15, "fifteen")
            .put(3, "three");

        PMap<Integer, String> map2 =
            map1.put(5, "FIVE");

        check(map0.size() == 0, "map0 không rỗng");
        check(map1.size() == 4, "map1 sai size");
        check(map2.size() == 4, "update sai size");

        check(
            map1.get(5).orElseThrow().equals("five"),
            "Đã sửa giá trị cũ"
        );

        check(
            map2.get(5).orElseThrow().equals("FIVE"),
            "Chưa thay giá trị ở map mới"
        );

        check(
            map1.keysInOrder().equals(List.of(3, 5, 10, 15)),
            "Thứ tự khóa BST sai"
        );

        check(
            map1.root.right == map2.root.right,
            "Cây con bên phải phải được chia sẻ"
        );

        check(
            map1.root.left.left == map2.root.left.left,
            "Nút key=3 phải được chia sẻ"
        );

        PMap<Integer, String> sameMap =
            map1.put(5, "five");

        check(
            sameMap == map1,
            "No-op put phải trả root cũ trong demo"
        );

        // C) Hai nhánh lịch sử độc lập từ cùng map1.
        PMap<Integer, String> branchA =
            map1.put(7, "seven");

        PMap<Integer, String> branchB =
            map1.put(12, "twelve");

        check(
            branchA.get(7).isPresent(),
            "Nhánh A thiếu key 7"
        );

        check(
            branchA.get(12).isEmpty(),
            "Nhánh A bị nhiễm thay đổi từ B"
        );

        check(
            branchB.get(12).isPresent(),
            "Nhánh B thiếu key 12"
        );

        check(
            branchB.get(7).isEmpty(),
            "Nhánh B bị nhiễm thay đổi từ A"
        );

        check(
            map1.get(7).isEmpty()
                && map1.get(12).isEmpty(),
            "Root cũ bị thay đổi"
        );

        // D) Công bố root mới bằng AtomicReference.
        AtomicReference<PMap<Integer, String>> current =
            new AtomicReference<>(map1);

        PMap<Integer, String> published =
            current.updateAndGet(
                oldMap -> oldMap.put(20, "twenty")
            );

        check(
            published.get(20).orElseThrow().equals("twenty"),
            "Root mới thiếu key 20"
        );

        check(
            map1.get(20).isEmpty(),
            "Root cũ bị thay đổi sau atomic update"
        );

        System.out.println(
            "PASS: persistence, sharing, versions and CAS"
        );

        System.out.println("v0 list: " + list0.toList());
        System.out.println("v1 list: " + list1.toList());
        System.out.println("v2 list: " + list2.toList());

        System.out.println(
            "map1 keys: " + map1.keysInOrder()
        );
    }
}
```

### 19.1. Cách chạy

Trong thư mục chứa tệp Java:

```bash
javac PersistentStructureSharingDemo.java
java PersistentStructureSharingDemo
```

Đầu ra kỳ vọng:

```text
PASS: persistence, sharing, versions and CAS
v0 list: [A, B, C]
v1 list: [X, A, B, C]
v2 list: [A, b, C]
map1 keys: [3, 5, 10, 15]
```

### 19.2. Điều chương trình chứng minh

- `list0` giữ giá trị trước khi `list1` và `list2` được tạo.
- `prepend` chia sẻ chính head cũ làm suffix của version mới.
- `replaceAt(1)` copy tiền tố đến chỉ số 1, giữ lại nút `C`.
- `map2.put(5,"FIVE")` thay giá trị ở map mới; map cũ còn `"five"`.
- BST dùng lại cây con `right` và nhánh `key=3` không bị ảnh hưởng.
- Hai nhánh phát triển từ `map1` không tự nhiễm thay đổi sang nhau.
- `AtomicReference.updateAndGet` công bố root mới mà không sửa `map1`.
- No-op update được **implementation demo** tối ưu trả root cũ.

### 19.3. Những điều chương trình không chứng minh

- BST không cân bằng có thể O(n) và nguy cơ stack overflow khi sâu.
- `PList.replaceAt` dùng đệ quy và không phù hợp danh sách cực sâu.
- `PMap` chưa triển khai xóa, iterator đầy đủ, equals/hashCode, serialization, null-value policy tùy biến, balanced rotation.
- Chỉ có các test minh họa, chưa chạy tải nhiều thread thực sự.
- Generic `V` không được Java chứng minh deep immutable; caller phải tuân thủ hợp đồng.
- `AtomicReference` không cung cấp transaction cho nhiều nguồn I/O.
- Không có benchmark; không được gọi demo này là “cấu trúc nhanh hơn HashMap” từ một lần chạy.

## 20. Kiểm thử tính đúng, sharing và tính độc lập phiên bản

Một cấu trúc persistent cần được kiểm tra ở **hai tầng**:

**Tầng 1 — hành vi giá trị (bắt buộc với mọi implementation):**

- Get/size/iteration trả đúng.
- Update trả version mới đúng.
- Version cũ giữ dữ liệu.
- Hai nhánh từ cùng root không ảnh hưởng lẫn nhau.
- Lỗi index/key/null theo contract.
- Tính nhất quán khi gọi update nhiều lần.

**Tầng 2 — sharing và performance promises (khi implementation có hợp đồng):**

- Nhánh không đổi giữ reference identity.
- Số node mới nằm trong phạm vi kỳ vọng.
- No-op update không cấp phát nếu được hứa.
- Độ sâu không phát triển quá mức nếu là cây cân bằng.
- GC/retention trong ngân sách.

Không nên phụ thuộc trực tiếp vào `root.right == old.root.right` ở code nghiệp vụ; đó là **test nội bộ implementation**. Một thư viện khác có thể đạt value semantics đúng nhưng có chiến lược sharing khác.

### 20.1. Property preservation

Cho `v1 = v0.put(k,x)`:

```text
v0.get(k) == giá trị cũ
v1.get(k) == x
v0.get(j) == v1.get(j)  với j khác k
```

Giả định `k,j` là các khóa hợp lệ, comparator ổn định và value equality được định nghĩa.

### 20.2. Property branch independence

```text
base
  ├── left  = base.put(a, 1)
  └── right = base.put(b, 2)

base không đổi
left không tự có thay đổi chỉ dành cho right
right không tự có thay đổi chỉ dành cho left
```

Lưu ý: nếu `a==b` thì phải định nghĩa expected khác. Property trên hữu ích khi chọn `a != b`.

### 20.3. Differential testing với Map tham chiếu

Có thể tạo một mô hình oracle bằng `HashMap` **copy riêng ở mỗi version**:

```java
Map<Integer, String> expected =
    new HashMap<>(previousExpected);

expected.put(key, value);
```

So nội dung của map persistent với `expected` sau mỗi thao tác. Đừng dùng `HashMap` mutating chung làm “version cũ”, vì nó sẽ mất snapshot.

### 20.4. Property-based testing có seed

Sinh chuỗi `put` ngẫu nhiên với `Random(2026L)`, giữ một số old roots và đối chiếu:

- Mỗi root với Map oracle tương ứng.
- Mọi `get` cho tập key đã biết.
- Size/iteration.
- Các branch độc lập.
- Các no-op/repeated puts.
- Trường hợp sorted insertion để phát hiện **BST suy giảm**.

Khi có failure, lưu seed, thao tác thứ mấy và chuỗi thao tác nhỏ nhất có thể tái hiện. Với BST không cân bằng trong demo, test nhiều key sorted cần giới hạn kích thước để tránh stack overflow khi khảo sát.

### 20.5. Cần kiểm tra element mutability riêng

Nếu `V` là `List<String>` mutable, cả hai root chia sẻ cùng một value object có thể quan sát thay đổi. Test này giúp phát hiện **vi phạm hợp đồng về value**, không nhất thiết là bug trong path-copy node.

## 21. Benchmark: khi nào chia sẻ thực sự rẻ hơn sao chép toàn bộ?

Không suy ra hiệu năng từ độ phức tạp một cách tuyệt đối. Hãy so **hai chiến lược cùng giữ version cũ**:

1. Path-copy `PMap.put` trả map mới.
2. Copy toàn bộ `HashMap` rồi cập nhật bản copy.

Nếu so path-copy với `mutableMap.put` trực tiếp **không giữ phiên bản trước**, đó là hai hợp đồng khác nhau và kết quả không trả lời câu hỏi persistence.

### 21.1. Các trục workload cần đo

| Trục | Ví dụ |
| --- | --- |
| Số khóa | 10, 1.000, 100.000 |
| Thứ tự thêm | Random, sorted, nearly sorted |
| Tần suất update | Một lần, nhiều lần |
| Giữ history | Chỉ root mới nhất, 100 roots, 10.000 roots |
| Loại value | Primitive wrapper, value object lớn |
| Operation | Get, put mới, thay value có sẵn, delete nếu có |
| Hệ thống | JDK, CPU, heap, GC, quota |
| Kết quả | ns/op, allocation B/op, GC, retained heap |

Bản BST không cân bằng sẽ **bị thiệt mạnh** với input sorted; đó là thông tin quan trọng về representation, không phải bằng chứng phản bác persistent balanced tree hoặc HAMT.

### 21.2. JMH minh họa cho thao tác tạo phiên bản mới

Lớp dưới đây là một **benchmark riêng**, cần thêm JMH và đặt cạnh bản demo ở mục 19 trong cùng package. Nó giả định tên class `PersistentStructureSharingDemo` vẫn như trên.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class PersistentSharingBenchmark {

    @Param({"10", "1000", "10000"})
    public int size;

    private PersistentStructureSharingDemo.PMap<
        Integer, Integer
    > persistent;

    private Map<Integer, Integer> fullCopySource;

    @Setup(Level.Trial)
    public void setup() {
        List<Integer> keys = new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            keys.add(i);
        }

        // Tránh tình cờ đo riêng trường hợp cây BST lệch
        // vì chèn số nguyên đã sorted. Không cân bằng
        // vẫn không có worst-case O(log n).
        Collections.shuffle(keys, new Random(2026L));

        persistent =
            PersistentStructureSharingDemo.PMap.empty();

        fullCopySource = new HashMap<>();

        for (Integer key : keys) {
            persistent = persistent.put(key, key);
            fullCopySource.put(key, key);
        }
    }

    @Benchmark
    public PersistentStructureSharingDemo.PMap<
        Integer, Integer
    > pathCopyUpdate() {
        return persistent.put(size + 1, 123);
    }

    @Benchmark
    public Map<Integer, Integer> fullCopyUpdate() {
        Map<Integer, Integer> next =
            new HashMap<>(fullCopySource);

        next.put(size + 1, 123);
        return next;
    }
}
```

### 21.3. Cách đọc kết quả hợp lý

- Hai benchmark **trả một version mới**, không sửa nguồn.
- Input Map được tạo trước bằng `@Setup`.
- JMH có warmup/forks/measurements, nhưng vẫn cần kiểm tra noise.
- Phải xác nhận **cùng kết quả giá trị** của hai đường ở test riêng.
- So sánh trên một BST không cân bằng **không đại diện** cho HAMT/vector trie production.
- Để đánh giá memory retention, cần một phép đo khác giữ hàng loạt root; benchmark chỉ một update không đủ.
- Nếu tính một chuỗi nhiều update, phải tránh vô tình đo JIT đã loại bỏ kết quả hoặc trạng thái benchmark bị thay đổi không kiểm soát.

### 21.4. Bảng kết quả chưa đo

| Số khóa | Path copy, µs/op | Full copy, µs/op | B/op | Ghi chú |
| ---: | ---: | ---: | ---: | --- |
| 10 | Chưa đo | Chưa đo | Chưa đo | Không kết luận |
| 1.000 | Chưa đo | Chưa đo | Chưa đo | Không kết luận |
| 10.000 | Chưa đo | Chưa đo | Chưa đo | Không kết luận |

Không điền số giả vào bảng rồi gọi đó là benchmark thực tế.

## 22. Kỹ thuật builder/transient: mutation bên trong, bất biến bên ngoài

Đôi khi một loạt update chỉ cần **một kết quả cuối**:

```text
load 100.000 records
map / validate / group
publish final immutable snapshot
```

Nếu gọi `persistent.put` cho từng record, implementation có thể tạo rất nhiều path trung gian. Một chiến lược thay thế là:

1. Tạo mutable builder **chỉ thuộc lời gọi**.
2. Thực hiện các cập nhật hiệu quả trong builder.
3. Chuyển thành snapshot immutable/persistent.
4. **Không cho phép sửa builder sau khi snapshot được công bố**, theo contract.

Một số persistent collection libraries cung cấp **transient/ephemeral builders** tối ưu để làm việc này, có thể tận dụng ownership và chỉnh sửa node nội bộ tạm thời trước khi chuyển về persistent form.

### 22.1. Ví dụ Java thuần về ranh giới

```java
static Map<String, Integer> buildCounts(
    List<String> words
) {
    Map<String, Integer> counts = new HashMap<>();

    for (String word : words) {
        counts.merge(word, 1, Integer::sum);
    }

    return Map.copyOf(counts);
}
```

Ở đây mutation nằm trong `counts` local chưa rò rỉ. `Map.copyOf` tạo snapshot unmodifiable theo contract; **đây không tự biến HashMap thành HAMT persistent**.

### 22.2. Không nhầm transient với mutable shared state

Nếu builder được lưu vào global hoặc lộ ra cho callback trước khi hoàn thành, một tác vụ khác có thể sửa nó. Bất biến ở boundary đòi **không leak builder** và dữ liệu phần tử phải đáp ứng hợp đồng sở hữu.

### 22.3. Khi nào tối ưu bằng builder?

Đo trên workload:

- Bao nhiêu cập nhật trong một batch?
- Có cần giữ **mỗi** version trung gian không?
- Kích thước dataset?
- Chi phí chuyển builder sang persistent?
- Allocation/GC/latency?
- Có rủi ro một transient object bị dùng sau khi đã “freeze” không?

Nếu cần undo từng bước, builder chỉ giữ final state có thể **không đáp ứng yêu cầu**. Nếu không cần history, builder có thể là lựa chọn đơn giản hơn.

## 23. Những hiểu nhầm phổ biến

1. **“Persistent data structure luôn ghi xuống database.”** Sai: persistence ở đây nói về giữ phiên bản trong bộ nhớ.
2. **“Immutable và persistent là từ đồng nghĩa.”** Không: giá trị unmodifiable chưa chắc có API cập nhật chia sẻ cấu trúc.
3. **“Mỗi update bất biến phải deep-copy mọi object.”** Sai: structural sharing có thể tái sử dụng nhánh không đổi.
4. **“Structural sharing nghĩa là an toàn ngay cả khi node mutable.”** Sai: mutate node chia sẻ có thể sửa nhiều version cùng lúc.
5. **“Copy reference là deep-copy.”** Sai: các object lồng có thể vẫn alias.
6. **“`List.copyOf` chính là persistent vector.”** Không: không có hợp đồng path-copy update.
7. **“`Collections.unmodifiableList` là snapshot vĩnh viễn.”** Sai: source có thể thay đổi và view thấy thay đổi.
8. **“Java `record` luôn bất biến sâu.”** Sai nếu component mutable.
9. **“`final` làm một `List` không thể add.”** Không: final chỉ khóa tham chiếu field.
10. **“Persistent list append nhanh O(1) như prepend.”** Sai với singly list đơn giản.
11. **“Persistent list có get theo index O(1).”** Không: linked list cần đi qua các node.
12. **“Mọi persistent tree update đều O(log n).”** Sai nếu BST không cân bằng.
13. **“Chỉ cần path copying là cây tự cân bằng.”** Sai: balance là trách nhiệm khác.
14. **“HAMT không có hash collision.”** Sai: vẫn phải xử lý va chạm và equality.
15. **“HAMT luôn có sorted iteration.”** Không: phụ thuộc cấu trúc và contract.
16. **“Vector trie luôn append O(1) worst-case.”** Không nên khẳng định chung; phụ thuộc implementation và tail.
17. **“Node mới ít nghĩa là ít byte tuyệt đối.”** Sai: overhead object/node array và JVM layout khác nhau.
18. **“Giữ 100.000 phiên bản không tốn bộ nhớ vì có sharing.”** Sai: root và các path cũ vẫn giữ node sống.
19. **“GC tự biết phiên bản nào không còn cần dù cache vẫn giữ root.”** Không: cache còn tham chiếu thì node vẫn reachable.
20. **“Một Map persistent tự hỗ trợ transaction DB.”** Không: persistence và durability/transaction độc lập.
21. **“Immutable root giúp gửi email đúng một lần.”** Không: delivery có I/O và retry semantics riêng.
22. **“AtomicReference.updateAndGet gọi callback đúng một lần.”** Không: CAS retry có thể gọi lại.
23. **“Callback updateAndGet có thể ghi log/gửi mail thoải mái.”** Sai: side effect có thể lặp và gây sai.
24. **“Tất cả value trong persistent map tự nhiên bất biến.”** Không: còn generic `V` và alias mutable.
25. **“Map key có thể sửa hash/comparator sau khi insert.”** Rất nguy hiểm: lookup/invariant có thể hỏng.
26. **“Một lời gọi `map` luôn chia sẻ mọi node của collection cũ.”** Không: nếu mọi giá trị thay đổi có thể phải xây lại phần lớn.
27. **“Luật Functor nói hai kết quả phải là cùng Java object.”** Sai: luật xét tương đương giá trị phù hợp.
28. **“Persistent luôn nhanh hơn mutable.”** Sai: workload, độ lớn và hằng số quan trọng.
29. **“Mutable builder local luôn phá tính thuần.”** Không nếu không sửa state ngoài và không rò rỉ.
30. **“Có thể dùng demo BST này cho production vì mọi test pass.”** Không: thiếu balance, delete, iteration contract đầy đủ và nhiều yếu tố.
31. **“Không cần test phiên bản cũ vì kết quả mới đúng.”** Sai: non-interference là hợp đồng cốt lõi.
32. **“Benchmark một update chứng minh memory retention tốt.”** Không: cần đo nhiều version được giữ.
33. **“Thêm nhiều snapshot giúp undo miễn phí.”** Không: chi phí memory/GC và chính sách retention vẫn cần.
34. **“Tạo bản sao hời hợt với mutable children vẫn là time-travel snapshot đúng.”** Sai: trạng thái cũ có thể thay đổi qua alias.
35. **“Chỉ cần một API bất biến là toàn hệ thống thread-safe.”** Không: safe publication, mutable values, concurrent writers và I/O còn là vấn đề.

## 24. Bài tập thực hành

**Bài 1 — Thuật ngữ.** Phân biệt persistent data structure, immutable value và durable storage bằng một ví dụ cho mỗi khái niệm.

**Bài 2 — Sơ đồ chia sẻ.** Với cây root A, hai con B/C, B có D/E, hãy vẽ hai root sau khi đổi E thành E'. Chỉ ra node nào mới, node nào được chia sẻ.

**Bài 3 — Prepend.** Với danh sách `A→B→C`, thêm `X` vào đầu mà không sửa list cũ. Cần cấp phát bao nhiêu nút?

**Bài 4 — Thay phần tử.** Với list `A→B→C→D`, thay chỉ số 1 (B) thành b. Những nút nào được copy? Phần nào chia sẻ?

**Bài 5 — Append.** Vì sao append vào cuối persistent singly linked list đơn giản tốn O(n), khác prepend O(1)?

**Bài 6 — Cây lệch.** Chèn lần lượt khóa 1, 2, 3, 4, 5 vào BST không cân bằng. Vẽ cây, ước lượng chiều cao và độ phức tạp tìm 5.

**Bài 7 — Cây cân bằng.** Nêu hai vai trò riêng của path-copy và rotation trong persistent AVL/Red–Black tree.

**Bài 8 — Trie.** Một vector trie có branching factor 32: vì sao độ sâu nhỏ hơn cây nhị phân ở cùng `n`? Phép set cần sao chép những node nào?

**Bài 9 — HAMT.** Mô tả cách bit của hash chọn nhánh; giải thích tại sao collision và hash quality vẫn quan trọng.

**Bài 10 — List.copyOf.** Phân biệt `List.copyOf(source)` với `Collections.unmodifiableList(source)` khi caller tiếp tục mutate `source`. Cả hai có bảo vệ mutable element không?

**Bài 11 — Record.** Một `record User(List<String> roles)` có deep immutable không? Viết compact constructor dùng `List.copyOf`. Nếu element là mutable object thì sao?

**Bài 12 — Value versus identity.** Hai persistent maps có cùng entry nhưng khác root: `==` và equality theo nội dung có thể khác thế nào?

**Bài 13 — Path-copy cost.** Nếu balanced tree cao `h=20`, thay một leaf thường tạo số node cỡ nào? Vì sao không nói chính xác 20 node cho mọi implementation?

**Bài 14 — Memory retention.** Một ứng dụng giữ tất cả 50.000 root sau mỗi lần cập nhật. Nêu hai lợi ích và ba rủi ro vận hành.

**Bài 15 — Undo/redo.** Thiết kế cấu trúc lịch sử giữ current, undo stack, redo stack. Khi thực hiện edit mới sau undo, nên xử lý redo thế nào?

**Bài 16 — Concurrency.** Giải thích vì sao `AtomicReference.updateAndGet(old -> old.put(...))` nên dùng callback thuần. Điều gì có thể xảy ra nếu gửi email trong callback?

**Bài 17 — Diff test.** Dùng `HashMap` copy ở mỗi version làm oracle cho `PMap`. Cần kiểm tra những trường hợp nào ngoài `get` ở version mới?

**Bài 18 — Benchmark.** So persistent put với mutable HashMap.put trực tiếp có công bằng nếu yêu cầu giữ version cũ không? Đề xuất so sánh công bằng.

**Bài 19 — Deep immutability.** Một persistent map chứa `ArrayList<String>` làm value. Caller vẫn giữ alias và thêm phần tử. Hãy giải thích vấn đề và hai cách khắc phục.

**Bài 20 — Chọn cấu trúc.** Chọn một representation cho mỗi workload: (a) thêm ở đầu, (b) cập nhật theo index, (c) Map sorted keys, (d) Map hash keys không cần thứ tự. Nêu tradeoff.

**Bài 21 — Builder.** Khi nhập 100.000 dòng rồi chỉ cần một snapshot cuối, vì sao mutable builder có thể hợp lý? Điều kiện để nó không phá hợp đồng thuần là gì?

**Bài 22 — Hàm bậc cao.** Vì sao `map` với callback có side effect không tự trở thành pure chỉ vì collection persistent?

**Bài 23 — Phân tích demo.** Trong `PersistentStructureSharingDemo`, giải thích những test `list1.head.next == list0.head` và `map1.root.right == map2.root.right` chứng minh điều gì, và tại sao code nghiệp vụ không nên phụ thuộc identity đó.

**Bài 24 — Bài tổng hợp.** Một ứng dụng biên tập có 1 triệu node, 10.000 lần chỉnh sửa nhỏ, cần undo, nhiều reader và một writer. Đề xuất mô hình root phiên bản, cơ chế sharing, công bố snapshot, retention và ma trận test/benchmark. Chỉ ra giới hạn chưa giải quyết được.

### Gợi ý đáp án

- **Bài 1:** Persistent giữ root cũ sau update; immutable không cho sửa giá trị đã công bố; durable lưu qua restart. Một collection persistent trong heap vẫn mất nếu process thoát mà chưa serialize.
- **Bài 2:** Root A' và node B'/E' mới; C và D được chia sẻ, root A/B/E cũ vẫn tồn tại qua root v0.
- **Bài 3:** Một nút X mới trỏ vào A; không copy A/B/C.
- **Bài 4:** Tạo A' và b'; chia sẻ suffix C→D, version A→B→C→D giữ nguyên.
- **Bài 5:** Phải dựng lại đường tham chiếu từ head tới tail mới, O(n), trong khi prepend chỉ cần một node với `next=head`.
- **Bài 6:** Chuỗi lệch sang phải 1→2→3→4→5, chiều cao tuyến tính và tìm khóa cuối O(n).
- **Bài 7:** Path-copy bảo toàn version cũ; rotation/recoloring duy trì invariant cân bằng, giảm chiều cao worst-case.
- **Bài 8:** Mỗi tầng chọn tối đa 32 child, nên số tầng khoảng log cơ số 32; set copy leaf và các ancestor dọc đường đi, giữ những child khác.
- **Bài 9:** Hash được chia thành nhóm bit chọn slot các tầng; collision node/equality cần phân biệt các khóa có hash trùng hoặc chung tiền tố hash.
- **Bài 10:** `List.copyOf` cung cấp snapshot membership không sửa được theo contract; unmodifiable view thấy thay đổi của nguồn. Cả hai không tự deep-copy element mutable.
- **Bài 11:** `record User(List<String> roles) { User { roles = List.copyOf(roles); } }`; nếu element mutable cần copy phần tử/value object immutable.
- **Bài 12:** `==` có thể false vì root khác; một equality được định nghĩa theo cùng tập entry có thể true. Demo PMap chưa override `equals`.
- **Bài 13:** Nút mới O(h), ở mức khoảng vài chục; balancing, việc có thay value thật hay không và layout node khác nhau.
- **Bài 14:** Undo/time-travel và branch/versioning; rủi ro retained heap, GC pause, cache/history không cắt và serialization cần thiết.
- **Bài 15:** Giữ root trước trong undo; undo chuyển current sang redo và lấy root trước; edit mới sau undo thường xóa redo branch theo hợp đồng editor, hoặc lưu branch riêng nếu cần.
- **Bài 16:** CAS có thể retry và gọi callback nhiều lần; gửi email trong callback có thể phát nhiều lần dù một cập nhật root được commit.
- **Bài 17:** Kiểm tra old root không đổi, size, missing keys, sorted traversal, overwrite/no-op, hai nhánh từ cùng root và chuỗi update.
- **Bài 18:** Không công bằng: in-place mutable put bỏ mất phiên bản trước. So path-copy với copy cả HashMap rồi put, hoặc thiết kế snapshot semantics tương đương.
- **Bài 19:** Alias mutable làm value của old root thay đổi; dùng value immutable/`List.copyOf` ở boundary hoặc copy đúng tầng và không lộ builder.
- **Bài 20:** (a) linked list; (b) vector trie; (c) balanced ordered tree; (d) HAMT. Phải xét complexity, locality, hash/comparator và memory.
- **Bài 21:** Builder có thể tránh cấp phát path tại mỗi lần thêm; chỉ thuộc lời gọi, không rò rỉ và đóng thành snapshot trước khi công bố. Nếu cần từng phiên bản trung gian thì phải giữ lịch sử riêng.
- **Bài 22:** `map` gọi callback; nếu callback ghi global/I/O, toàn pipeline có hiệu ứng dù container bất biến.
- **Bài 23:** Cả hai xác nhận node không đổi được tái sử dụng vật lý. Identity là chi tiết representation, không nên là điều kiện logic của bài toán.
- **Bài 24:** Dùng root persistent tree/trie cân bằng, giữ history có giới hạn, writer tạo root mới rồi publish qua atomic reference cho readers, test non-interference/concurrency/undo, benchmark time và heap retention. Transaction của I/O và deep immutability của payload vẫn cần thiết kế riêng.

## Kết luận

**Persistent data structures giữ nhiều phiên bản của cùng một giá trị mà không buộc phải sao chép toàn bộ dữ liệu mỗi lần thay đổi.** Cơ chế quan trọng là **structural sharing**: tạo những node mới dọc đường thay đổi và dùng lại các nhánh còn nguyên. Với persistent list, prepend có thể O(1); với balanced tree, cập nhật thường O(log n); với vector trie và HAMT, nhánh rộng hoặc hash partition giúp truy cập và cập nhật hiệu quả theo đặc điểm của representation.

Tuy nhiên, **persistence không đồng nghĩa lưu đĩa, deep immutability, thread-safety tuyệt đối hoặc không tốn bộ nhớ**. Các root cũ còn tham chiếu sẽ giữ node sống; việc path-copy tạo allocation và pointer indirection; các value mutable có thể phá snapshot; việc công bố root mới không thay thế transaction hoặc quản lý hiệu ứng I/O.

Trong Functional Programming, cấu trúc persistent là một **công cụ hiện thực hóa state transition thuần, undo/redo, snapshot và chia sẻ dữ liệu an toàn**. Hãy chọn cấu trúc theo workload, dùng builder cục bộ khi phù hợp, kiểm thử cả **giá trị mới lẫn tính bất biến của phiên bản cũ**, và đo hiệu năng/GC với cùng yêu cầu snapshot trước khi quyết định đưa một implementation vào hệ thống thật.
