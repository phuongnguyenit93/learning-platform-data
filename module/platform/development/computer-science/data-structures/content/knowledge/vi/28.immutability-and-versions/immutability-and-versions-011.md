# Quản lý vòng đời các phiên bản và chi phí giữ nút được chia sẻ

Persistent data structure cho phép nhiều phiên bản cùng tồn tại bằng cách giữ lại các node cũ và chia sẻ phần cấu trúc không đổi. Cách làm này giảm số node phải tạo khi cập nhật, nhưng không có nghĩa bộ nhớ tự được giải phóng ngay sau mỗi thao tác. Một node chỉ có thể được thu hồi khi **không còn phiên bản, node sống hoặc tác vụ đang chạy nào tham chiếu tới nó**.

Vì vậy, thiết kế persistent tree cần trả lời hai câu hỏi song song: cập nhật tạo thêm bao nhiêu node, và hệ thống giữ lại bao nhiêu root theo thời gian? Nếu giữ mọi snapshot, các node trên đường cập nhật của từng phiên bản vẫn có thể còn được tham chiếu. Nếu chỉ giữ root hiện tại, nhiều node đường cũ có thể trở nên unreachable và được garbage collector thu hồi. Chính sách giữ phiên bản quyết định chi phí bộ nhớ thực tế.

Bài thuộc chương **Bất biến và phiên bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **quản lý vòng đời các phiên bản và chi phí giữ nút được chia sẻ**, gồm root registry, reachability, thu hồi bộ nhớ, retention policy, chi phí structural sharing và cách đo mức sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao node được chia sẻ chỉ được thu hồi khi không còn tham chiếu sống.
2. Phân biệt node đã cấp phát, node còn reachable và bộ nhớ tiến trình đang giữ.
3. Mô hình hóa nhiều phiên bản bằng các root tham chiếu tới chung một DAG node.
4. Phân tích chi phí bộ nhớ theo số phiên bản còn giữ và chiều cao cây.
5. Thiết kế registry quản lý root theo version ID.
6. Chọn chính sách giữ phiên bản: current-only, sliding window, checkpoint hoặc pinning.
7. Phân biệt reference counting với tracing garbage collection.
8. Giải thích tác động của reader đang giữ snapshot cũ tới thời điểm thu hồi.
9. Hiểu vì sao manual reclamation cần epoch, hazard pointer hoặc RCU.
10. Đo số node riêng biệt và số node dùng chung giữa các root.
11. Nhận diện overhead do metadata, con trỏ, allocator và serialization.
12. Thiết kế compaction/rebuild mà không phá các snapshot còn hiệu lực.

## 2. Mỗi phiên bản được giữ bởi một root

Trong persistent tree, root là handle đại diện cho một trạng thái hoàn chỉnh. Cập nhật tạo root mới; root cũ vẫn dùng được nếu chương trình còn giữ tham chiếu tới nó.

Ví dụ, sau khi chèn một khóa:

```text
       root V0                         root V1
          |                               |
        node A                          node A'
        /    \                          /     \
    subtree B  subtree C           subtree B' subtree C
                                      (mới)       ^
                                                 |
                                      subtree C được chia sẻ

Hai root khác nhau; nhánh B được tạo lại, nhánh C không đổi.
```

Một phiên bản không phải là bản sao riêng biệt của mọi node. Nó là một root cộng với toàn bộ node có thể đi tới từ root đó. Nhiều root có thể cùng đi tới một node, nên hợp các phiên bản tạo thành một DAG.

Nếu root V0 không còn được giữ, V0 không còn là một phiên bản có thể truy vấn qua registry. Tuy nhiên, node từng thuộc V0 chỉ được thu hồi nếu không còn đường tham chiếu nào khác tới chúng.

## 3. Ba khái niệm bộ nhớ cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Allocated | Bộ cấp phát đã tạo vùng nhớ/node | Một node mới vừa được cấp phát |
| Reachable/live | Có thể đi tới từ root hoặc tham chiếu sống | Node thuộc một snapshot còn giữ |
| Resident/committed | Bộ nhớ runtime hoặc hệ điều hành vẫn đang giữ/cấp cho tiến trình | Heap có thể chưa trả trang cho OS dù object đã được giải phóng |

Khi bỏ một root, một số node có thể trở thành unreachable. Garbage collector hoặc reference counting có thể giải phóng object tương ứng, nhưng bộ cấp phát chưa chắc trả ngay toàn bộ trang nhớ về hệ điều hành. Vì vậy, RSS của tiến trình có thể giảm chậm hoặc không giảm dù số object sống đã giảm.

Đo số node reachable giúp hiểu cấu trúc dữ liệu; đo heap/runtime và RSS giúp hiểu chi phí tiến trình. Hai số liệu này không thể thay thế cho nhau.

## 4. Reachability quyết định node còn sống

Một node còn sống nếu tồn tại ít nhất một đường tham chiếu từ:

- Một root phiên bản còn được giữ.
- Một node khác còn sống.
- Một biến cục bộ, stack frame, closure hoặc đối tượng đang hoạt động.
- Một reader/task đang giữ snapshot.
- Một cache hoặc registry khác giữ root hay node.

Xóa một version ID khỏi registry không đảm bảo node của phiên bản đó lập tức được thu hồi. Có thể còn một biến cục bộ đang giữ root cũ hoặc một reader chưa kết thúc.

Ngược lại, khi một node cha chỉ được root cũ tham chiếu và root đó bị bỏ, node cha có thể trở thành unreachable. Nếu node cha là đường duy nhất dẫn tới một chuỗi node khác không được chia sẻ, toàn bộ chuỗi đó cũng có thể được thu hồi.

## 5. Tại sao node được chia sẻ không thể xóa theo phiên bản?

Giả sử V0 và V1 cùng tham chiếu node C:

```text
root V0 ----\
             +----> node C ----> subtree D
root V1 ----/
```

Nếu xóa V0, node C vẫn reachable từ V1. Nếu hệ thống xóa C chỉ vì V0 bị bỏ, V1 sẽ trỏ vào vùng nhớ đã giải phóng và cấu trúc bị hỏng.

Vì vậy, vòng đời node phụ thuộc vào **tổng thể các tham chiếu**, không phụ thuộc node được tạo trong phiên bản nào. Một node được tạo khi xây V0 có thể sống lâu hơn V0 vì các phiên bản mới tiếp tục chia sẻ nó.

## 6. Reference counting

Reference counting theo dõi số tham chiếu mạnh đang giữ một object. Khi số tham chiếu về 0, object có thể được giải phóng ngay.

Với persistent tree:

1. Một root giữ tham chiếu tới node gốc.
2. Mỗi node giữ tham chiếu tới các child.
3. Root mới có thể trỏ tới subtree cũ, làm tăng số tham chiếu tới subtree đó.
4. Khi bỏ một root, tham chiếu root giảm.
5. Nếu node gốc cũ không còn được ai giữ, nó được giải phóng; việc giải phóng có thể làm giảm tham chiếu tới các child.
6. Quá trình tiếp tục cho tới khi gặp node còn được root khác hoặc node sống khác tham chiếu.

Trong ngôn ngữ dùng shared ownership, cơ chế này có thể được triển khai bằng reference count của từng node. Trong Python, việc xóa một tên khỏi dict chỉ bỏ một tham chiếu; object còn có thể được giữ bởi biến khác hoặc node cha.

Reference counting cho phép thu hồi khá tức thời khi không còn tham chiếu mạnh, nhưng cập nhật bộ đếm có overhead và cần xử lý chu trình tham chiếu. Một persistent tree chỉ có cạnh từ cha xuống con thường tạo DAG không chu trình, nhưng giá trị payload bên trong vẫn có thể tạo chu trình riêng.

## 7. Tracing garbage collection

Tracing garbage collector không nhất thiết lưu bộ đếm tham chiếu chính xác cho từng node. Nó bắt đầu từ tập root mà runtime xem là sống, đánh dấu các object có thể đi tới, rồi thu hồi các object không được đánh dấu.

Với persistent tree:

- Mỗi root phiên bản đang giữ là một điểm bắt đầu.
- Các child reachable từ root được giữ.
- Node được nhiều phiên bản chia sẻ chỉ cần được đánh dấu một lần.
- Node không reachable từ bất kỳ root sống nào có thể được thu hồi.

Tracing GC xử lý chu trình tham chiếu tốt hơn reference counting thuần. Đổi lại, thời điểm thu hồi có thể không xác định chính xác và bộ nhớ đã giải phóng có thể vẫn nằm trong heap của runtime để tái sử dụng.

Không nên viết logic ứng dụng dựa vào giả định rằng node sẽ được giải phóng ngay sau câu lệnh bỏ root. Hãy dựa vào hợp đồng quản lý bộ nhớ của ngôn ngữ/runtime.

## 8. Reference counting và tracing GC

| Tiêu chí | Reference counting | Tracing GC |
|---|---|---|
| Thời điểm thu hồi | Thường khi count về 0 | Khi collector chạy và xác định object unreachable |
| Chu trình tham chiếu | Cần cơ chế bổ sung | Có thể thu hồi chu trình không reachable |
| Chi phí cập nhật | Tăng/giảm count khi thay tham chiếu | Chi phí đánh dấu/quét theo chu kỳ |
| Độ trễ giải phóng | Thường dễ dự đoán hơn | Có thể trễ hơn |
| Persistent DAG | Phù hợp nếu quản lý ownership đúng | Tự nhiên qua reachability từ roots |
| RSS | Allocator có thể vẫn giữ vùng đã giải phóng | Runtime/allocator có thể giữ heap để tái sử dụng |

Một số runtime kết hợp nhiều kỹ thuật, chẳng hạn reference counting cùng cycle collector. Cách ứng dụng quản lý root vẫn quan trọng dù runtime dùng kỹ thuật nào.

## 9. Chi phí node mới theo mỗi lần cập nhật

Đặt:

- n: số node trong cây hiện tại.
- h: chiều cao cây.
- v: số phiên bản được giữ.
- c: chi phí bộ nhớ trung bình của một node, gồm payload, con trỏ và metadata.

Một cập nhật path-copying thường tạo O(h) node mới. Nếu mỗi node mới có kích thước trung bình c byte, chi phí cấp phát cho một update là:

\[
M_{\mathrm{update}}=O(c h).
\]

Với cây cân bằng, h=O(log n), nên chi phí node mới cho mỗi update là O(c log n). Với BST lệch, h có thể O(n).

Chi phí này là số node được tạo thêm, chưa phải tổng bộ nhớ của tất cả phiên bản còn sống.

## 10. Bộ nhớ khi giữ mọi phiên bản

Giả sử bắt đầu với n_0 node và thực hiện v cập nhật. Gọi h_i là chiều cao đường cập nhật thứ i. Nếu mỗi update tạo tối đa tỷ lệ với h_i node mới, tổng số node đã cấp phát có cận:

\[
N_{\mathrm{allocated}}
=O\left(n_0+\sum_{i=1}^{v}h_i\right).
\]

Nếu giữ mọi root và không có node nào được thu hồi:

\[
N_{\mathrm{retained}}
=O\left(n_0+\sum_{i=1}^{v}h_i\right).
\]

Với cây cân bằng có kích thước tăng dần:

\[
N_{\mathrm{retained}}
=O(n_0+v\log(n_0+v)).
\]

Đây là cận trên theo số node mới được tạo; structural sharing làm các node không đổi chỉ được tính một lần trong hợp các phiên bản. Nếu một update là no-op, chẳng hạn insert khóa đã tồn tại, nó có thể tạo 0 node.

Ví dụ ước lượng: cây ban đầu có khoảng 1.000 node, giữ 100 phiên bản mới và mỗi cập nhật tạo khoảng 12 node trên đường đi. Phần node mới được giữ có cỡ 1.200 node; tổng hợp các phiên bản có cỡ 2.200 node, thay vì sao chép khoảng 1.000 node cho mỗi snapshot. Đây là phép tính minh họa theo số node, chưa tính byte metadata và overhead runtime.

## 11. Bộ nhớ khi chỉ giữ root hiện tại

Nếu chỉ giữ root mới nhất và không có reader/cache nào giữ root cũ:

- Các node trên đường cũ đã bị thay thế có thể trở thành unreachable.
- Các subtree không đổi vẫn reachable từ root mới.
- Tổng số node reachable thường cùng bậc với kích thước cây hiện tại, O(n).

Điều này không có nghĩa runtime sẽ lập tức trả toàn bộ bộ nhớ về hệ điều hành. Node không reachable có thể chờ collector; allocator có thể giữ trang để tái sử dụng.

Điểm quan trọng là path copying không nhất thiết làm bộ nhớ tăng mãi theo số lần cập nhật. Bộ nhớ sống phụ thuộc vào các root và tham chiếu còn được giữ.

## 12. Sliding window: chỉ giữ K phiên bản gần nhất

Một chính sách phổ biến là giữ phiên bản hiện tại và K-1 phiên bản trước:

```text
Lịch sử: V0 -> V1 -> V2 -> V3 -> V4 -> V5

Giữ K = 3:
                  [V3] [V4] [V5]

Bỏ root V0, V1, V2 khỏi registry.
Node còn được V3, V4, V5 dùng chung vẫn sống.
```

Nếu mỗi update tạo O(h) node và chỉ giữ K snapshot gần nhất, phần node lịch sử tăng thêm do các đường cập nhật gần đây thường được chặn bởi O(Kh), cộng với cấu trúc hiện tại. Cận cụ thể phụ thuộc thao tác, branching và số node bị xóa/thay thế.

Sliding window phù hợp khi cần undo trong phạm vi gần đây hoặc debug các trạng thái mới nhất, nhưng không đáp ứng yêu cầu truy vấn lịch sử lâu dài.

## 13. Checkpoint và nhật ký thay đổi

Khi cần giữ lịch sử dài nhưng không muốn giữ mọi root trong RAM, có thể kết hợp:

1. Lưu checkpoint định kỳ.
2. Ghi log các thao tác hoặc sự kiện giữa hai checkpoint.
3. Bỏ các root trung gian khỏi bộ nhớ khi không còn cần.
4. Khi cần khôi phục thời điểm cũ, nạp checkpoint gần nhất rồi replay log.

Checkpoint có thể là bản serialize đầy đủ của cây hoặc một persistent snapshot được lưu bền vững. Log cần có thứ tự, ID, version/schema và quy tắc replay xác định.

Đừng nhầm **persistent data structure** với **durable persistence**. Persistent data structure nói rằng các phiên bản cũ vẫn tồn tại trong bộ nhớ sau cập nhật. Durable persistence nói rằng dữ liệu sống qua restart/crash, thường cần serialization, transaction hoặc storage bền vững.

## 14. Pinning: giữ một snapshot lâu hơn chính sách mặc định

Một số phiên bản có thể cần giữ lâu hơn vì:

- Một báo cáo đang đọc snapshot cũ.
- Một tác vụ nền cần dữ liệu nhất quán.
- Một người dùng đang mở nhánh chỉnh sửa.
- Một transaction cần snapshot tại thời điểm bắt đầu.
- Một checkpoint được đánh dấu quan trọng.

Có thể xem các tham chiếu này là **pin**. Một version chỉ được bỏ khỏi registry mặc định khi không còn được pin hoặc chính sách cho phép thu hồi.

Pinning phải có vòng đời rõ ràng: ai tạo pin, pin được giải phóng khi nào, có timeout không, và làm sao phát hiện pin bị rò rỉ. Một reader quên giải phóng snapshot có thể giữ cả một phần lớn lịch sử sống lâu hơn dự kiến.

## 15. Root registry và version ID

Ứng dụng thường cần một registry ánh xạ ID phiên bản tới root:

```text
version_id -> root

"v100" -> root A
"v101" -> root B
"v102" -> root C

current_version = "v102"
```

Registry là chủ sở hữu tham chiếu mạnh tới các phiên bản được giữ. Xóa một ID khỏi registry bỏ một đường tham chiếu, nhưng không đảm bảo node bị thu hồi nếu còn nơi khác giữ root.

Một version record có thể lưu:

- Version ID duy nhất.
- Root handle.
- Parent version hoặc danh sách nguồn tạo ra nó.
- Thời điểm tạo và metadata nghiệp vụ.
- Trạng thái pin/retention.
- Checkpoint/log offset nếu có.

Không nên lưu metadata lịch sử bằng cách sửa node của cây; hãy giữ metadata phiên bản ở registry hoặc object wrapper riêng.

## 16. Python minh họa: persistent BST và đếm node reachable

Ví dụ dưới đây dùng node bất biến, insert path-copying và một registry nhiều root. Hàm thống kê đếm số node trong từng phiên bản và số node phân biệt trong hợp các root. Nó đo cấu trúc tham chiếu, không đo chính xác byte mà Python allocator đang giữ.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, eq=False)
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None


def insert(root: Optional[Node], key: int) -> Node:
    if root is None:
        return Node(key)
    if key == root.key:
        return root
    if key < root.key:
        new_left = insert(root.left, key)
        if new_left is root.left:
            return root
        return Node(root.key, new_left, root.right)

    new_right = insert(root.right, key)
    if new_right is root.right:
        return root
    return Node(root.key, root.left, new_right)


def reachable_nodes(root: Optional[Node]) -> set[Node]:
    seen = set()
    stack = [] if root is None else [root]

    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.left is not None:
            stack.append(node.left)
        if node.right is not None:
            stack.append(node.right)
    return seen


def sharing_report(roots: dict[str, Optional[Node]]) -> dict:
    owner_count = {}
    per_version = {}

    for version_id, root in roots.items():
        nodes = reachable_nodes(root)
        per_version[version_id] = len(nodes)
        for node in nodes:
            owner_count[node] = owner_count.get(node, 0) + 1

    unique_nodes = len(owner_count)
    shared_nodes = sum(
        1 for owners in owner_count.values() if owners > 1
    )
    total_per_root = sum(per_version.values())

    return {
        "per_version_nodes": per_version,
        "unique_reachable_nodes": unique_nodes,
        "shared_nodes": shared_nodes,
        "extra_root_references": total_per_root - unique_nodes,
    }


roots = {"v0": None}
for key in [8, 3, 12, 1, 6, 10, 14]:
    roots["v0"] = insert(roots["v0"], key)

roots["v1"] = insert(roots["v0"], 4)
roots["v2"] = insert(roots["v1"], 5)

print(sharing_report(roots))
```

`eq=False` giữ phép so sánh node theo identity mặc định của object, nên set đếm mỗi node thực tế một lần. Nếu dataclass dùng equality theo nội dung, hai node khác nhau nhưng có cùng giá trị có thể bị gộp sai trong thống kê.

## 17. Đọc kết quả thống kê đúng cách

Các trường trong báo cáo có ý nghĩa:

- `per_version_nodes`: số node reachable từ từng root riêng.
- `unique_reachable_nodes`: số node phân biệt reachable từ ít nhất một root trong registry.
- `shared_nodes`: số node được ít nhất hai root tham chiếu tới.
- `extra_root_references`: tổng số lần node xuất hiện trong các tập reachable theo root, trừ số node phân biệt.

`extra_root_references` không phải số byte tiết kiệm được. Nó đếm mức trùng lặp về khả năng reachable giữa các root. Một node có thể được nhiều root dùng chung nhưng chi phí byte của nó còn phụ thuộc kích thước object, con trỏ, allocator và payload.

Hàm `reachable_nodes` duyệt từng root. Độ phức tạp tổng gần O(R + E_R), trong đó R là tổng số lần node được thăm qua các root và E_R là số cạnh được xét. Bộ nhớ phụ O(U_R) cho tập node phân biệt. Không nên chạy phép đo đầy đủ trên mỗi request trong hệ thống lớn; dùng sampling, metrics định kỳ hoặc instrumentation ở môi trường kiểm thử.

## 18. Bỏ một phiên bản khỏi registry

Một thao tác bỏ phiên bản có thể đơn giản:

```python
def drop_version(roots, version_id, current_version):
    if version_id == current_version:
        raise ValueError("cannot drop the current version")
    if version_id not in roots:
        return False
    del roots[version_id]
    return True


current_version = "v2"
drop_version(roots, "v0", current_version)
print(sharing_report(roots))
```

Sau khi bỏ `v0`, những node chỉ còn được root `v0` tham chiếu có thể trở thành unreachable. Node được `v1` hoặc `v2` chia sẻ vẫn còn sống. Hàm này chỉ bỏ tham chiếu trong registry; nó không gọi một API giải phóng node cụ thể.

Trong ứng dụng thật, cần kiểm tra pin, transaction đang hoạt động, reader đang giữ snapshot và chính sách retention trước khi bỏ version.

## 19. Đếm shared node không đồng nghĩa đo byte tiết kiệm

Hai node cùng được chia sẻ có thể có kích thước rất khác:

- Node chỉ có hai con trỏ và một khóa số nguyên.
- Node chứa payload chuỗi lớn.
- Node chứa metadata, cache hoặc mảng phụ.
- Node wrapper trỏ tới block dữ liệu ngoài heap.

Để ước lượng byte, cần tính kích thước shallow của node và các vùng payload thuộc quyền sở hữu của nó, đồng thời tránh đếm cùng một object nhiều lần. Một phép getsizeof đơn lẻ thường chỉ đo object nông, không tính toàn bộ đồ thị tham chiếu.

Trong Python, sys.getsizeof có thể hữu ích cho object nông; trong runtime khác, dùng profiler/heap snapshot phù hợp. Số node reachable vẫn là metric tốt để so sánh phiên bản trước/sau, nhưng không thay thế memory profiler.

## 20. Chi phí ngoài node: metadata, root và allocator

Tổng bộ nhớ của hệ thống persistent có thể gồm:

\[
M_{\mathrm{total}}=
M_{\mathrm{nodes}}+
M_{\mathrm{roots}}+
M_{\mathrm{metadata}}+
M_{\mathrm{allocator}}+
M_{\mathrm{indexes}}.
\]

Trong đó:

- Node chứa key/value, child pointer, height, size hoặc hash.
- Root registry chứa version ID, handle và metadata.
- Metadata lưu timestamp, parent version, pin count, checkpoint offset.
- Allocator có header, alignment, free list và fragmentation.
- Index phụ có thể lập bản đồ version ID, range hoặc trạng thái pin.

Nếu node nhỏ nhưng mỗi node là object heap riêng, overhead object và con trỏ có thể lớn hơn payload. Arena hoặc packed node array có thể giảm overhead, nhưng cần thiết kế quản lý lifetime cẩn thận vì nhiều phiên bản cùng chia sẻ node.

## 21. Retention policy thường gặp

| Chính sách | Cách giữ | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Current-only | Chỉ root hiện tại | Không cần undo/snapshot | Mất khả năng quay lại trạng thái cũ |
| Sliding window | Giữ K phiên bản gần nhất | Undo ngắn hạn, debug | Snapshot cũ hơn K bị loại |
| Time-based | Giữ trong một khoảng thời gian | Audit ngắn hạn, tác vụ theo thời gian | Lưu lượng cao làm số root biến động |
| Checkpoint | Giữ mốc định kỳ và log | Lịch sử dài, RAM giới hạn | Phải replay log khi khôi phục |
| Pinned versions | Giữ các snapshot được tham chiếu rõ ràng | Transaction, báo cáo, nhánh đang mở | Pin bị rò rỉ làm node sống lâu |
| Quota-based | Giữ tới khi chạm ngân sách bộ nhớ | Hệ thống có giới hạn RAM | Cần chính sách loại bỏ và ưu tiên rõ |

Các chính sách có thể kết hợp. Ví dụ giữ 20 phiên bản gần nhất, checkpoint mỗi 100 cập nhật và pin các snapshot đang được người dùng mở.

## 22. Chọn chính sách theo workload

Hãy bắt đầu từ yêu cầu truy vấn lịch sử:

- Nếu chỉ đọc trạng thái mới nhất, current-only thường đủ.
- Nếu cần undo một số bước, sliding window có giới hạn K rõ ràng.
- Nếu cần xem lịch sử theo thời gian, time-based retention hoặc checkpoint/log phù hợp hơn.
- Nếu người dùng tạo nhiều nhánh song song, cần quản lý root theo branch ID và pin theo vòng đời branch.
- Nếu snapshot được reader dùng lâu, phải đo thời gian pin và số node chỉ được giữ bởi reader đó.

Không nên đặt retention chỉ theo số phiên bản nếu kích thước mỗi phiên bản khác nhau quá nhiều. Một update nhỏ có thể tạo ít node; một batch update hoặc tái cân bằng có thể tạo nhiều node. Quota theo node/byte hoặc theo áp lực heap có thể phù hợp hơn.

## 23. Compaction và rebuild

Sau thời gian dài, cây có thể chứa metadata hoặc layout không còn phù hợp. Có thể rebuild một cây mới từ dữ liệu hiện tại để:

- Tạo hình dạng cân bằng hơn.
- Nén hoặc thay đổi layout node.
- Loại metadata cũ.
- Chuyển sang phiên bản định dạng mới.

Rebuild tạo một tập node mới. Trong lúc root cũ còn được giữ, cả cây cũ lẫn cây mới cùng tồn tại, nên bộ nhớ có thể tăng đột biến. Chỉ sau khi mọi snapshot cũ được bỏ và không còn reader giữ chúng, node cũ mới có thể được thu hồi.

Một chiến lược an toàn:

1. Xác định root nguồn cần rebuild.
2. Xây root mới riêng biệt.
3. Kiểm tra thứ tự, metadata và số phần tử.
4. Công bố root mới như một version mới.
5. Giữ root cũ trong thời gian rollback/pin cho phép.
6. Thu hồi root cũ theo retention policy.

Đừng sửa node cũ tại chỗ trong lúc compaction; làm vậy sẽ phá snapshot và có thể gây lỗi reader.

## 24. Serialization và chi phí lưu nhiều phiên bản trên đĩa

Structural sharing trong RAM không tự động chuyển thành chia sẻ khi serialize. Nếu ghi từng phiên bản như một cây độc lập, cùng một subtree có thể bị ghi lặp lại nhiều lần.

Có hai hướng:

- **Snapshot độc lập:** serialize đầy đủ từng root. Đơn giản để tải riêng nhưng tốn dung lượng.
- **Object graph có ID:** ghi mỗi node một lần, lưu ID node con và mỗi version lưu root ID. Cách này giữ sharing trên đĩa nhưng cần format, reference management và garbage collection cho object store.

Một lựa chọn khác là checkpoint định kỳ và log cập nhật. Khi thiết kế format bền vững, cần quan tâm version schema, checksum, crash consistency và quy trình thu hồi node không còn được snapshot nào tham chiếu.

## 25. Reader lâu sống và reclamation an toàn

Trong môi trường đồng thời, writer có thể bỏ root cũ khỏi registry trong khi reader vẫn đang duyệt cây đó. Nếu runtime dùng garbage collection hoặc reference counting đúng, tham chiếu của reader giữ node sống. Với bộ nhớ quản lý thủ công, writer không thể giải phóng node ngay chỉ vì registry đã bỏ root.

Các kỹ thuật thường gặp:

- **Reference counting:** reader giữ một strong reference tới root; thả root khi hoàn tất.
- **Epoch-based reclamation:** reader thông báo epoch đang đọc; node chỉ được thu hồi sau khi không còn reader ở epoch cũ.
- **Hazard pointers:** reader công bố node/root đang sử dụng; writer trì hoãn giải phóng các node đang được bảo vệ.
- **RCU (Read-Copy-Update):** writer tạo bản mới, công bố root rồi chờ grace period trước khi thu hồi bản cũ.

Không cần triển khai các kỹ thuật này trong mọi ứng dụng. Chúng đặc biệt quan trọng khi dùng C/C++ hoặc arena/manual allocator mà reader có thể truy cập node sau khi writer thay root.

## 26. Theo dõi bộ nhớ và cảnh báo

Các metric có ích:

| Metric | Điều nó cho biết |
|---|---|
| Current tree node count | Kích thước cấu trúc hiện tại |
| Retained root count | Số snapshot registry đang giữ |
| Unique reachable nodes | Số node phân biệt trong tất cả root |
| Shared node count | Số node được nhiều root sử dụng |
| Nodes allocated per update | Chi phí cấp phát theo thao tác |
| Oldest pinned snapshot age | Snapshot cũ nhất còn được giữ |
| Root retention duration | Thời gian trung bình/mức cao của một root |
| Heap live bytes | Bộ nhớ object đang sống theo runtime |
| RSS | Bộ nhớ vật lý tiến trình đang chiếm |
| Reclamation backlog | Số node chờ qua grace period hoặc chờ collector |

Nên cảnh báo khi root cũ tồn tại lâu bất thường, số node reachable tăng nhanh hơn kích thước dữ liệu hiện tại, hoặc heap/RSS tiến gần ngân sách. Đừng cảnh báo chỉ dựa vào số root: mười root nhỏ có thể rẻ hơn một root lớn có payload nặng.

## 27. Chiến lược giảm chi phí

Một số cách giảm bộ nhớ mà vẫn giữ semantics:

1. Chỉ giữ các phiên bản thật sự cần truy vấn.
2. Bỏ root cũ sau khi transaction, reader hoặc tác vụ hoàn tất.
3. Dùng sliding window hoặc checkpoint để giới hạn lịch sử trong RAM.
4. Chọn cấu trúc cân bằng để chiều cao h nhỏ, giảm node mới mỗi update.
5. Dùng node layout compact hoặc arena khi runtime và workload phù hợp.
6. Tránh lưu payload mutable lớn trực tiếp trong node nếu có thể tham chiếu tới immutable value store có vòng đời rõ ràng.
7. Gộp nhiều cập nhật thành một batch khi cấu trúc hỗ trợ để tránh tạo quá nhiều root trung gian không cần giữ.
8. Đo số node chia sẻ và heap thực tế trước khi tối ưu.

Batch update cần được thiết kế cẩn thận: nếu người dùng cần từng phiên bản trung gian để undo, không thể bỏ các root đó chỉ để tiết kiệm bộ nhớ.

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Nghĩ bỏ version ID là node được giải phóng ngay | Bỏ sót tham chiếu từ reader/cache/biến khác | Dựa trên reachability toàn cục |
| Giải phóng node theo phiên bản đã tạo nó | Phá node còn được root khác chia sẻ | Thu hồi khi không còn tham chiếu sống |
| Đếm node theo từng root rồi cộng | Đếm trùng node được chia sẻ | Dùng identity set để đếm hợp node |
| Đồng nhất reachable nodes với RSS | Dự báo sai bộ nhớ tiến trình | Đo cả heap/runtime và RSS |
| Giữ mọi snapshot vô hạn | Lịch sử làm tăng bộ nhớ không giới hạn | Đặt retention/pinning rõ ràng |
| Bỏ root trong khi reader vẫn dùng | Use-after-free ở manual memory | Pin, reference count, epoch hoặc RCU |
| Cho rằng path copying luôn O(log n) | BST lệch tạo O(n) node mới | Dùng cây cân bằng hoặc ghi rõ h |
| Rebuild rồi giải phóng cây cũ ngay | Reader/snapshot cũ bị hỏng | Chờ hết pin và grace period |
| Coi persistent là durable | Mất lịch sử sau process crash | Thêm checkpoint/log hoặc storage bền vững |
| Đo byte bằng số node nhân một hằng số tùy ý | Bỏ qua payload/allocator/metadata | Dùng profiler và layout thực tế |
| Giữ pin không có thời hạn | Snapshot cũ giữ nhiều node sống | Timeout, owner và metric cho pin |
| Batch update bỏ root trung gian cần thiết | Mất khả năng undo theo từng bước | Xác định semantics lịch sử trước khi gộp |

## 29. Bài tập vận dụng

**Bài 1 — Reachability.** Hai root cùng trỏ tới một subtree. Khi bỏ root thứ nhất, subtree có thể được thu hồi ngay không?

**Gợi ý:** Không, root thứ hai vẫn giữ đường tham chiếu.

**Bài 2 — Root registry.** Xóa một version ID khỏi registry có đảm bảo không còn reader dùng snapshot đó không?

**Gợi ý:** Không; reader có thể giữ tham chiếu riêng.

**Bài 3 — Reference counting.** Khi count của một node về 0, điều gì có thể xảy ra với child của nó?

**Gợi ý:** Tham chiếu từ node cha được bỏ; child chỉ giảm count và được thu hồi nếu không còn tham chiếu khác.

**Bài 4 — Tracing GC.** Collector bắt đầu đánh dấu từ đâu?

**Gợi ý:** Từ các root mà runtime xem là live, rồi đi theo các tham chiếu.

**Bài 5 — Chi phí.** Một cây cân bằng có chiều cao O(log n). Insert path-copying tạo bao nhiêu node mới theo bậc lớn?

**Gợi ý:** O(log n).

**Bài 6 — Giữ mọi phiên bản.** Sau v lần cập nhật, mỗi lần tạo O(h) node. Cận tổng node mới là gì?

**Gợi ý:** O(sum h_i), cộng số node ban đầu.

**Bài 7 — Sliding window.** Nếu chỉ giữ K root gần nhất, phần node lịch sử tăng thêm có thể được chặn theo bậc nào?

**Gợi ý:** O(Kh) trong mô hình mỗi update tạo O(h) node, cộng cây hiện tại.

**Bài 8 — Pinning.** Vì sao một reader giữ snapshot cũ có thể làm tăng bộ nhớ?

**Gợi ý:** Root cũ giữ các node chỉ có phiên bản đó tham chiếu.

**Bài 9 — RSS.** Vì sao số node live giảm nhưng RSS không giảm ngay?

**Gợi ý:** Runtime allocator có thể giữ vùng nhớ đã giải phóng để tái sử dụng.

**Bài 10 — Compaction.** Vì sao rebuild có thể làm bộ nhớ tăng đột biến?

**Gợi ý:** Cây mới được tạo trong khi cây cũ vẫn còn được snapshot/reader giữ.

**Bài 11 — Concurrency.** Khi dùng manual memory, kỹ thuật nào có thể trì hoãn reclamation cho tới khi reader rời epoch?

**Gợi ý:** Epoch-based reclamation hoặc RCU grace period.

**Bài 12 — Đo sharing.** Vì sao cần identity set khi đếm node giữa nhiều root?

**Gợi ý:** Cùng một node được nhiều root reach tới chỉ được tính một lần trong hợp.

## 30. Checklist quản lý vòng đời phiên bản

Trước khi triển khai persistent tree trong hệ thống, hãy kiểm tra:

1. **Root ownership:** nơi nào giữ strong reference tới từng root?
2. **Version ID:** ID có duy nhất và có thể truy vết?
3. **Retention:** giữ current-only, sliding window, time-based hay checkpoint?
4. **Pinning:** ai có thể pin snapshot và pin được giải phóng lúc nào?
5. **Reader lifetime:** reader có thể giữ root cũ bao lâu?
6. **Reachability:** có cache hoặc biến ngoài registry giữ root không?
7. **Node immutability:** node chia sẻ có thực sự không bị sửa?
8. **Memory model:** runtime dùng refcount, tracing GC hay manual ownership?
9. **Reclamation:** manual memory có epoch/hazard/RCU nếu cần?
10. **Cost model:** số node mới mỗi update có theo O(h)?
11. **Height:** cây có cân bằng để h=O(log n)?
12. **Sharing metrics:** có đo unique nodes và shared nodes?
13. **Heap metrics:** có phân biệt live heap với RSS?
14. **Checkpoint:** có cần log/replay cho lịch sử dài?
15. **Compaction:** có giữ cây cũ tới khi mọi reader hoàn tất?
16. **Serialization:** snapshot độc lập hay object graph có ID?
17. **Quota:** có ngân sách node/byte và chính sách loại bỏ?
18. **Failure handling:** nếu build root mới thất bại, root hiện tại có còn nguyên?

## 31. Tổng kết

**Chi phí bộ nhớ của persistent data structure phụ thuộc vào tập root còn sống và toàn bộ node reachable từ các root đó.** Path copying chỉ tạo O(h) node cho một cập nhật, nhưng nếu giữ mọi phiên bản thì tổng node mới có thể tăng theo O(sum h_i). Nếu chỉ giữ root hiện tại, các node đường cũ không còn được tham chiếu có thể được thu hồi; các subtree còn được chia sẻ vẫn sống.

Reference counting và tracing garbage collection là hai cách phổ biến để xác định thời điểm node không còn được sử dụng. Trong môi trường manual memory và truy vấn đồng thời, cần cơ chế pinning, epoch, hazard pointer hoặc RCU để tránh giải phóng node khi reader vẫn đang truy cập. Root registry, retention policy, checkpoint và compaction giúp kiểm soát thời gian sống của snapshot.

Hãy đo riêng số node reachable, số node chia sẻ, heap live và RSS. Một số root nhỏ không nhất thiết tốn nhiều bộ nhớ, còn một reader giữ snapshot rất cũ có thể kéo dài vòng đời của nhiều node. **Structural sharing giảm chi phí tạo phiên bản; quản lý root và vòng đời tham chiếu mới quyết định bộ nhớ được giữ trong bao lâu.**
