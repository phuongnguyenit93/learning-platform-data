# Thu gom rác và phân biệt khả năng truy cập với tài nguyên bên ngoài

> **Chương:** Chương trình và bộ nhớ  
> **Trọng tâm:** Nắm được lý do hệ thống thu gom rác (*garbage collection*, GC) có thể giải phóng đối tượng không còn cần thiết trong bộ nhớ, đồng thời hiểu **GC không tự bảo đảm việc đóng tệp, socket, giải phóng khóa hay hoàn tất giao dịch cơ sở dữ liệu đúng thời điểm**. Bài học kết nối mô hình tham chiếu, thời gian sống, thuật toán thu gom và quản lý tài nguyên trong chương trình thực tế.

Hãy xem hai đoạn mã Python:

```python
def tao_du_lieu() -> list[int]:
    numbers = [1, 2, 3]
    return numbers


result = tao_du_lieu()
assert result == [1, 2, 3]
```

```python
from io import StringIO

with StringIO("BK-127\n") as stream:
    content = stream.read()

assert content == "BK-127\n"
assert stream.closed is True
```

Đoạn đầu cho thấy một đối tượng **có thể sống lâu hơn lần gọi hàm đã tạo nó** vì người gọi vẫn giữ tham chiếu. Đoạn sau cho thấy đối tượng `stream` **vẫn có tên để truy cập** sau khối `with`, nhưng tài nguyên luồng đã được **đóng có chủ đích**.

Đó là hai chiều khác nhau:

- **Khả năng truy cập tới đối tượng trong bộ nhớ** (*reachability*) giúp bộ thu gom rác xác định những đối tượng có thể còn được chương trình sử dụng.
- **Quyền sở hữu và trạng thái của tài nguyên bên ngoài** giúp quyết định lúc nào phải đóng hoặc hoàn trả tệp, socket, khóa, kết nối hay giao dịch.

Nhầm hai chiều này có thể khiến chương trình không lỗi trong những bài kiểm thử nhỏ nhưng cạn file descriptor, giữ giao dịch quá lâu, để lộ kết nối hoặc tích tụ bộ nhớ sau thời gian vận hành.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **tên biến**, **đối tượng**, **tham chiếu**, **GC root**, **khả năng truy cập** và **thời gian sống**.
2. Dùng đồ thị đối tượng để tìm những vùng bộ nhớ còn có đường tham chiếu từ root và những vùng không còn truy cập được.
3. Giải thích vì sao **không truy cập được** thường chỉ có nghĩa **đủ điều kiện thu gom**, không đồng nghĩa giải phóng ngay.
4. Mô tả cơ bản các chiến lược **đếm tham chiếu**, **đánh dấu–quét**, **nén/di chuyển**, **thu gom theo thế hệ** và những đánh đổi của chúng.
5. Phân biệt **rò rỉ bộ nhớ do vẫn còn tham chiếu không mong muốn** với đối tượng không truy cập được nhưng chưa được thu gom.
6. Hiểu vai trò và giới hạn của **weak reference**, finalizer và các cơ chế dọn dẹp tự động.
7. Giải thích vì sao GC không thay thế `close`, `finally`, `with`, RAII, `Dispose` hoặc giao thức hoàn trả tài nguyên tương ứng.
8. Thiết kế vòng đời an toàn cho tệp, socket, khóa, kết nối DB, transaction, iterator và tác vụ bất đồng bộ.
9. Phân tích khác biệt giữa đối tượng còn sống, tài nguyên đang mở và bộ nhớ tiến trình chưa trả về hệ điều hành.
10. Áp dụng sơ đồ quyền sở hữu, bài tập, tình huống lỗi và bảng kiểm để lựa chọn chiến lược quản lý đúng.

## 2. Bản đồ ba câu hỏi: tên, đối tượng và tài nguyên

Khi chương trình sử dụng một tệp, ta có thể quan sát ba lớp:

```text
Tên trong chương trình           Đối tượng runtime            Tài nguyên bên ngoài
---------------------            ----------------            -------------------
 file ──────────────────────────> File object ────────────────> OS file descriptor
       tham chiếu                 quản lý trạng thái             đại diện tệp mở

    Phạm vi tên                 Khả năng truy cập/GC             Open / Closed
```

Ba câu hỏi cần được trả lời riêng:

1. **Tên `file` còn dùng được ở đâu?** Đây là quy tắc **phạm vi tên** (*scope*) của ngôn ngữ.
2. **Đối tượng File còn được tham chiếu từ đâu?** Đây là câu hỏi về **đồ thị đối tượng và khả năng truy cập**.
3. **File descriptor đã được đóng chưa?** Đây là trạng thái **tài nguyên hệ điều hành**, không thể suy chỉ từ việc có hay không một tên biến.

### 2.1. Tên và đối tượng không phải một

```python
a = ["BK-127"]
b = a

assert a is b

del a
b.append("BK-128")
assert b == ["BK-127", "BK-128"]
```

`del a` xóa liên kết tên `a`, nhưng đối tượng list vẫn được `b` giữ. Vì vậy không thể nói “đã xóa `a` nên list bị hủy”.

### 2.2. Đối tượng còn sống không có nghĩa tài nguyên còn mở

```python
from io import StringIO

stream = StringIO("demo")
assert stream.closed is False

stream.close()
assert stream.closed is True
assert stream is not None
```

Đối tượng `stream` vẫn có thể được tham chiếu và kiểm tra thuộc tính `closed`, dù nội dung I/O không còn sẵn sàng để sử dụng như khi mở.

### 2.3. Đối tượng hết được tham chiếu cũng không bảo đảm tài nguyên đã đóng đúng hạn

Nếu người lập trình dựa vào việc bộ gom rác cuối cùng sẽ hủy một wrapper tệp, **không có hợp đồng chung** buộc GC phải chạy đúng lúc ứng dụng cần nhả file descriptor. Ngay cả khi runtime hoặc thư viện có cơ chế đóng khi hủy, thời điểm ấy có thể phụ thuộc trình thực thi và độ trễ thu gom.

Vì vậy với tài nguyên có vòng đời hữu hạn và cần dọn **đúng hạn**, hãy dùng giao thức quản lý tài nguyên **tường minh**.

## 3. Đồ thị tham chiếu và GC roots

Một bộ gom rác kiểu *tracing* thường xem bộ nhớ như **đồ thị có hướng**:

- **Nút** là những đối tượng được quản lý.
- **Cạnh** là tham chiếu từ một đối tượng tới đối tượng khác.
- **GC roots** là những điểm xuất phát mà runtime xem là đang sống/đang sử dụng.

Ví dụ root có thể gồm các tham chiếu từ khung thực thi đang hoạt động, dữ liệu tĩnh/module, handle mà runtime giữ hoặc những vị trí đặc thù của môi trường. **Tập root chính xác phụ thuộc runtime và cơ chế thu gom**; nó không đơn giản bằng “mọi tên xuất hiện trong file mã nguồn”.

### 3.1. Một sơ đồ cụ thể

```mermaid
flowchart LR
    R1["GC root: biến ở frame"] --> A["A: danh sách"]
    A --> B["B: bản ghi"]
    B --> C["C: chuỗi"]
    R2["GC root: cache module"] --> D["D: cache"]
    D --> B
    X["X: nút"] --> Y["Y: nút"]
    Y --> X
```

Trong sơ đồ, A, B, C, D còn có đường tham chiếu từ root. Hai đối tượng X và Y tham chiếu lẫn nhau nhưng **không có đường đi từ root** đến chúng.

Đối với tracing GC, X và Y có thể được xem là **không truy cập được** (*unreachable*) và là ứng viên thu gom, dù bên trong chúng có một chu trình.

### 3.2. Khả năng truy cập là tính chất của đường đi

Cho đồ thị \(G=(V,E)\) và tập roots \(R\subseteq V\). Một đối tượng \(v\) là *reachable* khi:

\[
\exists r\in R\ \text{và một đường đi }r\leadsto v.
\]

Tập đối tượng có thể được tìm thấy bằng việc duyệt đồ thị từ roots:

\[
\operatorname{Reachable}(R)=
\{v\in V\mid \exists r\in R,\ r\leadsto v\}.
\]

Tập còn lại \(V\setminus\operatorname{Reachable}(R)\) là những đối tượng không truy cập được theo mô hình và thời điểm duyệt đang xét.

Điều quan trọng: **reachable không có nghĩa chắc chắn sẽ được ứng dụng dùng lại**. Một cache vô hạn có thể giữ hàng triệu đối tượng cũ hoàn toàn không hữu ích. GC không thể tự suy ra “người lập trình không còn muốn dữ liệu này” khi vẫn có đường tham chiếu hợp lệ.

### 3.3. Root gián tiếp cũng giữ dữ liệu sống

```python
cache: dict[str, list[int]] = {}


def tao_du_lieu():
    local_data = [1, 2, 3]
    cache["latest"] = local_data


tao_du_lieu()
assert cache["latest"] == [1, 2, 3]
```

Sau khi hàm kết thúc, tên `local_data` không còn là biến của một lần gọi đang hoạt động. Nhưng `cache` trong module vẫn giữ đường tham chiếu tới list. Đối tượng đó **không trở thành garbage** chỉ vì hàm tạo nó đã return.

## 4. Reachable, unreachable, live và garbage: thuật ngữ có giới hạn

Trong tài liệu GC, chữ *live* và *garbage* thường dùng trong mô hình thu gom. Cần chú ý **ý nghĩa kỹ thuật** so với **ý nghĩa nghiệp vụ**.

| Trạng thái | Ý nghĩa kỹ thuật | Có chắc còn hữu ích cho nghiệp vụ? |
| --- | --- | --- |
| Reachable | Có đường tham chiếu từ tập root theo mô hình. | **Không.** Có thể bị giữ ngoài ý muốn. |
| Unreachable | Không còn đường từ root theo mô hình tracing. | Chương trình bình thường không thể truy cập qua các đường tham chiếu đã xét. |
| Eligible for collection | Bộ thu gom có thể xem xét giải phóng khi điều kiện thích hợp. | Không xác định thời điểm thu hồi. |
| Collected/reclaimed | Bộ thu gom đã xử lý và thu hồi vùng đối tượng theo cơ chế của nó. | Không bảo đảm RSS giảm ngay. |
| External resource released | File/socket/khóa/giao dịch được đóng hoặc hoàn trả theo hợp đồng. | Không suy ra từ trạng thái GC. |

### 4.1. Một đối tượng unreachable không tự động được thu hồi tức thì

Trong runtime có GC tự động, việc thu gom có thể xảy ra khi:

- Có áp lực cấp phát hoặc vượt ngưỡng.
- Bộ thu gom kích hoạt một chu kỳ theo chính sách.
- Runtime thực hiện một pha nền.
- Một cơ chế riêng xử lý thế hệ đối tượng hoặc vùng nhớ cụ thể.

Thời điểm và trình tự phụ thuộc thuật toán GC, runtime, cấu hình và hệ thống. Lập trình viên **không được suy** “vừa gán `x = None` thì mọi bộ nhớ liên quan phải biến mất ngay”.

### 4.2. Reachability và liveness theo tối ưu hóa

Một tên biến còn nằm trong phạm vi nguồn **không đủ** để suy nó luôn được GC coi là một root đến tận cuối khối. Runtime tối ưu có thể xác định đối tượng không còn cần thiết ở những điểm chương trình cụ thể; ngược lại runtime có thể giữ tham chiếu lâu hơn người viết tưởng.

Không nên viết logic phụ thuộc vào **thời điểm chính xác** runtime nhận ra một object không còn được sử dụng.

### 4.3. Garbage không phải lúc nào cũng có thể bỏ qua tác dụng cuối cùng

Một số ngôn ngữ có finalizer hoặc cơ chế thông báo khi object chuẩn bị bị thu gom. Nhưng finalizer có thể bị trì hoãn, chạy trong ngữ cảnh hạn chế hoặc không chạy trước khi tiến trình chấm dứt. Do đó **không coi finalizer là giao thức giao dịch hoặc giải phóng tài nguyên đúng hạn**.

## 5. Thu gom rác khác giải phóng bộ nhớ thủ công như thế nào?

Các cơ chế quản lý bộ nhớ phổ biến gồm:

- **Quản lý thủ công:** mã yêu cầu cấp phát/giải phóng vùng nhớ hoặc đối tượng theo API; dễ kiểm soát hơn về thời điểm nhưng cũng dễ dùng sau khi giải phóng, giải phóng hai lần hoặc quên giải phóng.
- **Đếm tham chiếu:** theo dõi số liên kết tham chiếu đến đối tượng, có thể thu hồi khi số tham chiếu mạnh phù hợp về 0; nhưng chu trình là bài toán riêng.
- **Tracing GC:** xuất phát từ root, tìm đồ thị đối tượng còn truy cập được và thu hồi vùng không truy cập được theo thuật toán.
- **Quản lý theo quyền sở hữu/vòng đời tĩnh:** hệ thống ngôn ngữ có thể dùng ownership, borrow, destructor hoặc RAII để giới hạn việc cấp phát/giải phóng.

Một runtime có thể kết hợp nhiều kỹ thuật. Ví dụ **CPython** chủ yếu dùng đếm tham chiếu cùng cơ chế xử lý chu trình; Java/JavaScript thường dùng những họ tracing GC với thiết kế cụ thể tùy runtime.

### 5.1. Trách nhiệm không biến mất

GC giảm gánh nặng xác định **thời điểm bộ nhớ của đối tượng không còn truy cập được** có thể thu hồi. Nhưng nó **không tự kiểm chứng**:

- Quy tắc nghiệp vụ của dữ liệu đúng.
- Không tồn tại tham chiếu giữ dữ liệu ngoài ý muốn.
- File descriptor không bị cạn.
- Socket được đóng đúng giao thức.
- Giao dịch DB được commit hoặc rollback đúng.
- Khóa được nhả trước khi thao tác khác bị chặn.

Quản lý bộ nhớ tự động **khác** quản lý mọi nguồn lực của chương trình tự động.

## 6. Đếm tham chiếu (*reference counting*)

Ý tưởng đơn giản: mỗi đối tượng có một số đếm tham chiếu phù hợp. Khi một tham chiếu mạnh mới xuất hiện, số đếm có thể tăng; khi một tham chiếu bị bỏ, số đếm giảm. Nếu đếm về 0 và không có cơ chế giữ khác, đối tượng đủ điều kiện được giải phóng theo thuật toán.

```text
a ─┐
   ├──> Object O     refcount ≈ 2
b ─┘

del a
   b ───> Object O   refcount ≈ 1

del b
                     refcount ≈ 0
```

Đây chỉ là mô hình khái niệm. Trên CPython, có nhiều tham chiếu nội bộ, đối tượng bất tử hóa trong một số triển khai và tối ưu khác; **không nên dùng sơ đồ như khẳng định giá trị số đếm thực tế của một đối tượng cụ thể**.

### 6.1. Lợi ích

Một ưu điểm của reference counting là nhiều đối tượng có thể được thu hồi **sớm khi không còn tham chiếu**, không nhất thiết phải đợi một lượt tracing toàn bộ. Điều này có thể giúp quản lý bộ nhớ dễ dự đoán hơn trong một số trường hợp.

Tuy nhiên, hành vi đó là **chi tiết của trình thực thi**; Python như một ngôn ngữ không hứa mọi implementation sẽ hủy ngay đối tượng khi tên local không còn được tham chiếu.

### 6.2. Vấn đề chu trình

```python
class Node:
    def __init__(self, name: str) -> None:
        self.name = name
        self.other: Node | None = None


a = Node("A")
b = Node("B")
a.other = b
b.other = a
```

Nếu những liên kết bên ngoài đến A và B đều được bỏ, chúng vẫn có tham chiếu **từ nhau**. Một cơ chế chỉ kiểm tra “refcount có bằng 0 không” có thể không giải phóng được chu trình này.

Vì vậy các runtime dựa trên refcount có thể cần **bộ thu gom chu trình** hoặc quy tắc thiết kế tránh vòng tham chiếu không cần thiết.

### 6.3. Chi phí của reference counting

Việc duy trì số đếm có thể tạo overhead khi gán/bỏ tham chiếu, đặc biệt trong hệ thống nhiều luồng. Quyết định chính xác về hiệu năng phụ thuộc runtime, tối ưu, loại đối tượng và workload; không nên kết luận refcount luôn nhanh hoặc luôn chậm.

## 7. Thuật toán đánh dấu–quét (*mark-and-sweep*)

Một tracing collector đơn giản có thể hoạt động theo hai pha:

1. **Mark:** bắt đầu từ GC roots và đánh dấu những đối tượng đi tới được theo các cạnh tham chiếu.
2. **Sweep:** duyệt vùng được quản lý và thu hồi những đối tượng không được đánh dấu.

```mermaid
flowchart TD
    A["Bắt đầu chu kỳ GC"] --> B["Xác định GC roots"]
    B --> C["Duyệt đồ thị và đánh dấu reachable"]
    C --> D["Xét những đối tượng không được đánh dấu"]
    D --> E["Thu hồi vùng đủ điều kiện"]
    E --> F["Chuẩn bị chu kỳ kế tiếp"]
```

### 7.1. Mô hình giả mã

```text
marked = empty set
stack = all_gc_roots

while stack is not empty:
    obj = pop(stack)
    if obj in marked:
        continue
    add obj to marked
    for child in strong_references(obj):
        push(stack, child)

for obj in managed_heap:
    if obj not in marked:
        reclaim_if_allowed(obj)
```

Giả mã minh họa **tracing GC tuần tự đơn giản**. Runtime thật còn phải xử lý đối tượng đang được thay đổi trong lúc GC chạy, weak reference, finalizer, đối tượng đặc biệt và chiến lược biểu diễn bộ nhớ.

### 7.2. Độ phức tạp khái quát

Trong mô hình đồ thị đơn giản, một pha duyệt reachability có thể tốn \(O(V_r+E_r)\), với \(V_r\) là số đối tượng có thể truy cập và \(E_r\) là số cạnh tham chiếu giữa chúng. Pha sweep có thể cần xét một vùng đối tượng quản lý khác, phụ thuộc cấu trúc heap.

Đây là mô hình lý thuyết, **không phải công thức dự đoán trực tiếp độ trễ GC** trong mọi JVM hay JavaScript engine. Chi phí thực tế còn phụ thuộc thế hệ, kích thước heap, phân bố đối tượng và cơ chế chạy đồng thời.

### 7.3. Một bộ đếm tham chiếu không phát hiện được, tracing GC có thể

Trong trường hợp chu trình A ↔ B không được root nào trỏ tới, mark từ roots **không tới được A hoặc B**. Vì vậy thuật toán tracing có thể xác định cả chu trình là không truy cập được.

Nhưng một đối tượng được giữ bởi cache module vẫn là reachable: **tracing GC không thể biết ý định nghiệp vụ của cache** để tự giải phóng nó.

## 8. Các biến thể GC: nén, thế hệ và thực thi đồng thời

Không phải mọi tracing collector chỉ đánh dấu rồi quét. Những hệ thống thực tế còn tối ưu **độ trễ**, **thông lượng**, **phân mảnh** và **khả năng chịu áp lực bộ nhớ**.

### 8.1. Mark–compact và moving collector

Sau một thời gian cấp phát rồi thu hồi, vùng nhớ trống có thể phân tán thành những lỗ nhỏ:

```text
Trước:
| A | trống | B | trống | C | trống | trống |

Sau nén (mô hình):
| A | B | C |            vùng trống liên tiếp   |
```

Một bộ thu gom kiểu **mark–compact** hoặc **moving GC** có thể di chuyển những đối tượng còn sống, đồng thời cập nhật tham chiếu cần thiết. Mục tiêu là giảm phân mảnh, tạo vùng cấp phát liên tiếp hoặc tăng hiệu quả quản lý heap.

Nhưng việc **di chuyển object** không phải chi tiết có thể bỏ qua cho mã native: runtime và giao diện tương tác với mã native cần bảo đảm tham chiếu/handle luôn hợp lệ theo quy tắc của chúng. Không được giữ một địa chỉ bộ nhớ “cứng” của đối tượng có thể di chuyển nếu API không bảo đảm điều đó.

### 8.2. Thu gom theo thế hệ (*generational GC*)

Nhiều workload có xu hướng **tạo nhiều đối tượng ngắn hạn** và giữ một số ít đối tượng sống lâu hơn. Đây là động lực của bộ thu gom theo thế hệ:

```text
Các đối tượng mới
       |
       v
  Vùng thế hệ trẻ
    |         \
  Thu gom     còn sống qua các đợt
    |              |
    v              v
  Thu hồi       thăng cấp / theo chính sách
                       |
                       v
                 Vùng sống lâu hơn
```

Trong một thiết kế cụ thể, runtime có thể thu gom vùng trẻ thường xuyên hơn và vùng già ít thường xuyên hơn. Nhưng:

- Không có một số lượng thế hệ chuẩn cho mọi runtime.
- “Một object sống lâu” không có nghĩa mặc định nó **không bao giờ** được GC xét lại.
- Chiến lược thế hệ và thời điểm thăng cấp thay đổi theo implementation và phiên bản.

Ví dụ “đối tượng sống ngắn thường bị thu hồi sớm” là một **đặc điểm workload** hay gặp, không phải định lý cho mọi chương trình.

### 8.3. Stop-the-world, incremental và concurrent GC

Một bộ thu gom cần biết đồ thị tham chiếu thay đổi ra sao khi ứng dụng hoạt động. Có nhiều chiến lược:

| Chiến lược | Ý tưởng | Đánh đổi thường gặp |
| --- | --- | --- |
| Stop-the-world | Tạm dừng một hoặc nhiều luồng ứng dụng để thực hiện pha GC. | Dễ kiểm soát trạng thái trong pha dừng, nhưng tạo **pause latency**. |
| Incremental | Chia công việc GC thành những bước nhỏ xen kẽ với chạy ứng dụng. | Giảm độ dài một số đợt dừng, thêm công tác phối hợp. |
| Concurrent | Thực hiện một phần GC đồng thời với chương trình. | Giảm thời gian dừng ở vài pha, nhưng đòi hỏi cơ chế ghi nhận thay đổi tham chiếu. |
| Generational | Tập trung thu gom các vùng tuổi khác nhau theo chính sách. | Giảm công việc thường xuyên khi giả định phù hợp, nhưng tăng độ phức tạp. |

Một runtime có thể **kết hợp** nhiều chiến lược, chẳng hạn generational và concurrent. Tên chiến lược không đủ để kết luận độ trễ của một ứng dụng cụ thể.

### 8.4. Vì sao cần write barrier?

Giả sử collector đang duyệt đồ thị từ roots, trong khi một luồng ứng dụng **thay đổi tham chiếu**: đối tượng A trước đó không trỏ tới B, nay tạo cạnh A → B.

Nếu GC không phối hợp với thay đổi ấy, nó có thể đánh dấu sai tập reachable. Nhiều thuật toán GC đồng thời hoặc theo thế hệ dùng những cơ chế như **write barrier**, remembered set hoặc quy tắc đánh dấu bổ sung để theo dõi các thay đổi cần thiết.

Không phải viết `a.child = b` trong mã ứng dụng thì phải gọi thủ công một “barrier”; trong runtime quản lý, thao tác cần thiết thường do môi trường thực thi/cơ chế biên dịch thực hiện. Vấn đề này quan trọng khi học nội bộ runtime hoặc tương tác mã native.

### 8.5. GC có thể ảnh hưởng độ trễ nhưng không bảo đảm dọn đúng hạn

Trong các hệ thống yêu cầu phản hồi nhanh, thời gian dừng GC có thể quan trọng. Nhưng dù dùng concurrent collector giảm pause, thời điểm một finalizer chạy vẫn **không phải** phương thức tin cậy để bảo đảm “đóng socket trước khi hết hạn request”.

Độ trễ GC và vòng đời tài nguyên bên ngoài là **hai bài toán khác nhau**.

## 9. Ví dụ xuyên suốt: reachable nhưng đã không còn hữu ích

Một hệ thống ghi nhớ báo cáo đã tạo cho người dùng:

```python
reports: dict[str, list[int]] = {}


def create_report(request_id: str) -> None:
    temp = [i for i in range(1000)]
    reports[request_id] = temp


for i in range(5):
    create_report(f"REQ-{i}")

assert len(reports) == 5
```

Mỗi lần gọi tạo một list và lưu vào dict module `reports`. Khi `create_report` kết thúc, các tên local đã hết lần gọi, nhưng **dict global giữ mọi list**.

Nếu mã thực tế không bao giờ xóa báo cáo cũ và tiếp tục tạo request mới, bộ nhớ có thể tăng theo số request. Đây là một dạng **rò rỉ logic do giữ tham chiếu không cần thiết** (*unintended retention*): GC đang làm đúng công việc — các list vẫn reachable.

### 9.1. GC không biết chính sách hết hạn

Những chính sách ứng dụng có thể áp dụng:

- Chỉ giữ tối đa N báo cáo gần nhất.
- Xóa theo thời gian sống (*TTL*).
- Giữ báo cáo cho đến khi người dùng tải xuống rồi xóa.
- Lưu dữ liệu phù hợp vào hệ thống ngoài, chỉ giữ metadata nhỏ trong bộ nhớ.

Để giải phóng bộ nhớ cần **bỏ những đường tham chiếu không còn mong muốn**. GC không tự xác định một cache có hạn mức bao nhiêu hoặc có được giữ dữ liệu người dùng trong bao lâu.

### 9.2. Một cache có giới hạn

```python
from collections import OrderedDict


class RecentReports:
    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity phải dương")
        self.capacity = capacity
        self.items: OrderedDict[str, tuple[int, ...]] = OrderedDict()

    def put(self, key: str, value: tuple[int, ...]) -> None:
        if key in self.items:
            del self.items[key]
        self.items[key] = value
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)


cache = RecentReports(2)
cache.put("A", (1,))
cache.put("B", (2,))
cache.put("C", (3,))

assert list(cache.items) == ["B", "C"]
```

Đây là chính sách loại bản ghi theo **thứ tự thêm/cập nhật** đơn giản, không phải LRU hoàn chỉnh vì không cập nhật thứ tự khi truy cập đọc. Nó minh họa **giới hạn dung lượng tường minh**. Khi xóa mục A, dữ liệu của A có thể trở thành không truy cập được **nếu không còn tham chiếu mạnh từ nơi khác**.

### 9.3. Cache phải xét dữ liệu nhạy cảm

Một cache chứa token, thông tin người dùng hay kết quả truy vấn riêng tư có thể giữ dữ liệu lâu hơn chính sách. Kể cả một chuỗi bất biến và có GC tự động, nếu còn bị cache giữ thì nó vẫn có thể ở trong bộ nhớ.

**Thu gom rác không thay thế quyền truy cập, chính sách lưu giữ, xóa bản ghi hoặc cơ chế bảo vệ dữ liệu nhạy cảm.**

## 10. Closure, callback, task và generator có thể giữ object lâu

Không chỉ biến global mới giữ tham chiếu mạnh. Một object có thể được giữ qua những cơ chế gián tiếp khó thấy.

### 10.1. Closure giữ đối tượng của hàm đã kết thúc

```python
def make_searcher():
    catalog = ["BK-101", "BK-102", "BK-103"]

    def contains(book_id: str) -> bool:
        return book_id in catalog

    return contains


searcher = make_searcher()
assert searcher("BK-102") is True
```

Hàm `make_searcher` đã kết thúc, nhưng closure `searcher` vẫn giữ đường tham chiếu tới `catalog` vì còn cần dùng nó. Tên cục bộ không còn xuất hiện trên call stack đang hoạt động **không làm list biến mất**.

### 10.2. Đăng ký callback không gỡ

```python
callbacks: list = []


def register_callback(user_id: str) -> None:
    user_data = {"id": user_id, "permissions": ["read"]}

    def on_event(event: str) -> str:
        return f"{user_data['id']}:{event}"

    callbacks.append(on_event)


register_callback("U-01")
assert callbacks[0]("LOGIN") == "U-01:LOGIN"
```

`callbacks` giữ closure và closure giữ `user_data`. Nếu mỗi session đăng ký một callback mới nhưng không hủy đăng ký, dữ liệu phiên có thể được giữ **sau khi người dùng đăng xuất**.

Để quản lý đúng, cần định nghĩa khi nào gọi **unregister**, hoặc dùng cơ chế subscription có thể hủy và vòng đời tường minh.

### 10.3. Generator giữ trạng thái giữa các lần `yield`

```python
def partial_sums():
    values = [2, 3, 5]
    total = 0
    for x in values:
        total += x
        yield total


gen = partial_sums()
assert next(gen) == 2
assert next(gen) == 5
assert next(gen) == 10
```

Generator giữ trạng thái thực thi và những tham chiếu cần thiết trong khi tạm dừng. Nếu nó giữ một tệp mở hay một cursor DB trong khi chưa được tiêu thụ hết, tài nguyên có thể **bị giữ lâu hơn dự kiến**.

### 10.4. Task bất đồng bộ giữ tham số và state

Một task bất đồng bộ có thể tiếp tục sống sau khi hàm tạo ra nó trả về, theo chính sách quản lý task. Task có thể giữ request context, buffer hoặc client kết nối. Chỉ vì biến local trong hàm tạo task đã hết phạm vi **không có nghĩa** mọi tham chiếu liên quan đã được loại bỏ.

Muốn dọn dẹp đúng cần quản lý việc **chờ hoàn tất, hủy và giải phóng tài nguyên khi có ngoại lệ**; không dựa vào GC giải phóng task “khi rảnh”.

## 11. Weak reference: theo dõi mà không giữ object sống

**Tham chiếu yếu** (*weak reference*) là một cơ chế tham chiếu **không được tính như tham chiếu mạnh giữ object sống** đối với collector tương ứng. Nó hữu ích khi ứng dụng muốn biết object còn tồn tại hay không mà không kéo dài thời gian sống chỉ vì bảng theo dõi.

Trong Python, `weakref` hỗ trợ tham chiếu yếu tới một số kiểu đối tượng.

### 11.1. Một ví dụ không phụ thuộc thời điểm GC

```python
import weakref


class Session:
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


session = Session("U-01")
weak = weakref.ref(session)

assert weak() is session

strong = session
del session
assert weak() is strong
```

Vì `strong` vẫn giữ tham chiếu mạnh, object chưa trở thành unreachable. Ví dụ **cố ý không kiểm tra** rằng `weak() is None` ngay sau xóa tham chiếu cuối, vì thời điểm thu gom không phải bảo đảm chung cho mọi runtime.

### 11.2. Một số kiểu không hỗ trợ weak reference trực tiếp

Không phải đối tượng nào cũng có thể tạo weak reference bằng `weakref.ref`. Chẳng hạn list dựng sẵn trong Python **không hỗ trợ weak reference trực tiếp** theo cách thông thường.

Khi cần theo dõi object của thư viện, phải kiểm tra kiểu đó có hỗ trợ weak reference không. Một weak reference không biến một kiểu dữ liệu thành hợp lệ cho mọi loại cache.

### 11.3. Weak reference có thể hết hiệu lực giữa lúc kiểm tra và sử dụng

Một mẫu hợp lý là lấy đối tượng từ weak reference và **giữ tham chiếu mạnh cục bộ** trong quá trình sử dụng:

```python
obj = weak()
if obj is not None:
    print(obj.user_id)
```

Trong đoạn này, biến local `obj` giữ object nếu phép lấy thành công. Không nên kiểm tra `weak() is not None` rồi gọi `weak().user_id` lần nữa với giả định object **bắt buộc** vẫn còn, đặc biệt trong môi trường concurrent hoặc runtime có thu gom đồng thời.

### 11.4. WeakKeyDictionary và WeakValueDictionary

Python có những cấu trúc như `weakref.WeakKeyDictionary` và `weakref.WeakValueDictionary`, dùng tham chiếu yếu cho khóa hoặc giá trị theo hợp đồng của chúng.

Chúng có ích để liên kết metadata với đối tượng mà không giữ mọi đối tượng sống chỉ vì bảng metadata. Tuy vậy:

- Đối tượng khóa/giá trị phải hỗ trợ weak reference theo yêu cầu.
- Số phần tử bảng có thể thay đổi do GC.
- Không được coi weak map là nguồn lưu dữ liệu **bền vững**.
- Cần xem quy tắc bằng nhau, danh tính và khả năng băm của đối tượng.

Weak reference phù hợp để quản lý **quan hệ quan sát/cache phụ**, không thích hợp làm cách duy nhất giữ một tài nguyên mà nghiệp vụ bắt buộc cần dùng đến khi hoàn tất.

## 12. Finalizer: dọn dẹp “cuối đời” không phải lịch hẹn

Một **finalizer** là cơ chế chạy mã liên quan đến quá trình object bị thu hồi hoặc không còn sử dụng theo quy tắc runtime. Ví dụ ngôn ngữ/runtime có thể hỗ trợ phương thức hủy, callback dọn hoặc `weakref.finalize`.

Tuy nhiên, thời gian chạy finalizer **không nhất thiết xác định**, và việc nó có chạy trước khi tiến trình thoát hay không cũng phụ thuộc ngữ cảnh.

### 12.1. Vì sao không nên đóng file bằng finalizer làm chiến lược chính?

Giả sử một dịch vụ mở 10.000 tệp ngắn hạn rồi bỏ tham chiếu tới các wrapper, mong “GC sẽ đóng hộ”. Những vấn đề có thể xảy ra:

1. GC chưa chạy trước khi giới hạn file descriptor bị chạm.
2. Wrapper vẫn đang reachable qua cache, callback hoặc trace.
3. Runtime chưa thu hồi object vì còn đường tham chiếu hoặc vì chính sách GC.
4. Việc đóng xảy ra trên luồng/pha khác, gây hạn chế đối với những thao tác không an toàn ở đó.
5. Trình tự đóng phụ thuộc các đối tượng khác nhưng finalizer không bảo đảm thứ tự phù hợp.

Một số runtime **có thể** giải phóng tài nguyên cuối cùng khi object bị hủy; đây là **lớp bảo vệ dự phòng**, không thay thế vòng đời được định nghĩa trong chương trình.

### 12.2. Python `__del__` cần thận trọng

Trong Python, `__del__` có những tình huống khó về thứ tự chạy, ngoại lệ, tham chiếu và quá trình shutdown. Không nên đặt logic nghiệp vụ quan trọng — ví dụ commit giao dịch, gửi xác nhận thanh toán hay nhả khóa cần đúng hạn — chỉ trong `__del__`.

Một ngoại lệ phát sinh trong `__del__` thường không được truyền như lỗi bình thường tới người gọi để họ xử lý. Vì vậy tính tin cậy của dọn dẹp theo finalizer thấp hơn đường dọn dẹp tường minh có cấu trúc.

### 12.3. `weakref.finalize` cũng không thay thế quản lý vòng đời

`weakref.finalize` có thể đăng ký callback khi object được thu gom theo quy tắc công cụ. Nhưng vẫn có các điểm cần cân nhắc:

- Callback chỉ chạy khi điều kiện tương ứng thực sự xảy ra.
- Callback không được giữ object mục tiêu sống qua một tham chiếu mạnh vô tình.
- Khi tiến trình dừng đột ngột, không có đảm bảo mọi callback đều chạy.
- Dọn dẹp cần thứ tự đặc biệt hoặc có thể thất bại thường phải được quản lý tường minh.

**Quy tắc thiết kế:** finalizer có thể là *safety net*, không nên là nơi duy nhất đảm bảo “giao dịch phải rollback” hay “khóa phải được nhả ngay khi rời vùng tới hạn”.

## 13. Khác nhau giữa bộ nhớ đối tượng, heap và RSS của tiến trình

Khi quan sát hệ thống, có thể thấy:

> “Đã bỏ mọi tham chiếu tới danh sách lớn nhưng RAM của tiến trình vẫn cao.”

Không thể kết luận ngay rằng GC đã thất bại.

### 13.1. Những lớp bộ nhớ

```text
Đối tượng ứng dụng
      |
      v
Runtime / memory allocator
      |
      v
Vùng nhớ ảo đã cấp cho tiến trình
      |
      v
Các trang nhớ vật lý do OS quản lý
```

- **Object memory**: vùng cần để biểu diễn các đối tượng còn tồn tại.
- **Allocator pools/arenas**: vùng mà runtime giữ để cấp phát đối tượng sau này.
- **Process virtual memory**: không gian địa chỉ ảo của tiến trình, có thể chứa vùng chưa gắn với trang vật lý đang cư trú.
- **RSS** (*resident set size*): đo lường một phần bộ nhớ vật lý đang cư trú cho tiến trình theo cách hệ điều hành cung cấp.

### 13.2. Object đã thu hồi nhưng RSS vẫn chưa giảm

Runtime có thể giữ một vùng heap để **tái sử dụng cấp phát sau**. Nó cũng có thể không thể trả một phần trang nếu còn những đối tượng sống xen kẽ. Vì vậy object được thu hồi **không kéo theo** việc hệ điều hành báo RAM của tiến trình giảm đúng bằng kích thước object.

### 13.3. Bộ nhớ native nằm ngoài mô hình đối tượng thông thường

Một đối tượng nhỏ trong Python/Java có thể là wrapper quanh buffer native lớn, vùng mmap hoặc dữ liệu do thư viện C cấp phát. Công cụ chỉ đo heap managed có thể không phản ánh đầy đủ bộ nhớ native.

Nếu ứng dụng tăng RAM, cần xem cả **managed heap**, **native allocations**, **mmap**, **cache**, **số lượng file/socket/transaction** và chính sách allocator, thay vì chỉ gọi GC nhiều lần.

### 13.4. Gọi GC thủ công không giải quyết mọi vấn đề

Một số runtime cung cấp API yêu cầu chạy/đề nghị GC. Nhưng:

- Object còn reachable không tự biến thành unreachable.
- Heap có thể giữ vùng trống để tái sử dụng.
- Bộ nhớ native và file descriptor không tự được đóng theo cách ứng dụng yêu cầu.
- Gọi GC quá thường xuyên có thể làm giảm hiệu năng.

**Tìm đúng nguồn giữ tham chiếu hoặc tài nguyên** thường có ích hơn việc cố ép chạy nhiều chu kỳ GC.

## 14. Tài nguyên bên ngoài là gì và vì sao cần vòng đời riêng?

Trong lập trình hệ thống, **tài nguyên bên ngoài** (*external resource*) là những nguồn lực mà chương trình sử dụng thông qua runtime, hệ điều hành hoặc một hệ thống khác, có giao thức cấp phát/sử dụng/giải phóng riêng.

Ví dụ:

| Tài nguyên | Khi nhận quyền sử dụng | Khi kết thúc hợp đồng sử dụng | Vấn đề nếu giữ quá lâu |
| --- | --- | --- | --- |
| Tệp | `open` hoặc API mở tệp. | `close` hoặc context manager tương ứng. | Cạn file descriptor, dữ liệu chưa flush đúng lúc. |
| Socket | Tạo/kết nối hoặc chấp nhận kết nối. | Đóng theo giao thức và yêu cầu ứng dụng. | Cạn descriptor, kết nối treo, trạng thái mạng tồn đọng. |
| Khóa | `acquire` thành công. | `release` bởi chủ sở hữu hợp lệ. | Luồng khác chờ mãi, deadlock. |
| Giao dịch DB | Begin hoặc implicit transaction. | Commit/rollback theo kết quả. | Giữ khóa, tăng xung đột, trạng thái không hoàn tất. |
| Kết nối DB | Kết nối mới hoặc mượn từ pool. | Đóng thật hoặc **trả về pool** theo hợp đồng. | Cạn pool, request khác không lấy được kết nối. |
| Cursor/stream | Thực hiện truy vấn/đọc luồng. | Đóng khi không còn tiêu thụ. | Giữ tài nguyên server/buffer hoặc tệp. |
| GPU/native buffer | Cấp phát vùng bộ nhớ không do managed heap quản lý trực tiếp. | Release/free theo API. | Cạn thiết bị/bộ nhớ native. |
| Subscription | Đăng ký callback/observer. | Unsubscribe khi không cần sự kiện. | Giữ object gián tiếp, phát sự kiện sai vòng đời. |
| Tiến trình con | Spawn process. | Chờ/thu kết quả và giải phóng handle theo OS. | Process/handle tồn đọng, tài nguyên hệ thống bị giữ. |

**Không phải tài nguyên nào cũng dùng `close`.** Khóa được nhả, pool được hoàn trả, transaction commit/rollback, subscription hủy đăng ký. Quan trọng là làm theo **giao thức vòng đời** được tài nguyên cung cấp.

### 14.1. Ba thời điểm khác nhau

Với một wrapper socket:

1. **Tạo đối tượng wrapper** trong runtime.
2. **Kết nối hoặc bắt đầu sử dụng** socket với OS.
3. **Đóng kết nối** theo giao thức.
4. **Wrapper hết reachable** và có thể được GC thu hồi sau.

Thứ tự 3 và 4 **không nhất thiết là một sự kiện**, và yêu cầu hệ thống thường cần **đảm bảo 3 xảy ra đúng hạn**, không chờ 4.

### 14.2. Tài nguyên là hữu hạn

Một tiến trình có thể có nhiều GB RAM nhưng chỉ có một số lượng hữu hạn descriptor, connection pool slots hoặc GPU memory. Mở nhiều tệp nhỏ cũng có thể thất bại vì **hết descriptor**, dù GC heap còn dư bộ nhớ.

Vì vậy giám sát **heap usage** chưa đủ; cần quan sát **số handle đang mở, số kết nối được mượn, giao dịch đang chạy và thời gian giữ khóa**.

### 14.3. Chi phí đóng và thời điểm đóng là một phần của thiết kế

Một tài nguyên có thể cần:

- Flush buffer trước khi đóng.
- Commit/rollback.
- Gửi thông điệp kết thúc giao thức.
- Đợi thao tác đang chạy hoàn tất.
- Bảo đảm không còn người dùng khác đang mượn tài nguyên.

Khi một lớp chỉ “đợi GC”, nó khó kiểm soát **đúng lúc nào** các bước này xảy ra và **lỗi phát sinh khi đóng** phải được xử lý ở đâu.

## 15. Quản lý tài nguyên bằng `try/finally` và `with` trong Python

Một nguyên tắc phổ biến:

> Đối tượng hoặc hàm **nhận quyền sở hữu tài nguyên** phải có đường dọn dẹp rõ ràng, cả khi công việc thành công lẫn thất bại.

### 15.1. `try/finally` đảm bảo chạy đường dọn dẹp thông thường

```python
from io import StringIO

stream = StringIO("A\nB\n")

try:
    content = stream.read()
finally:
    stream.close()

assert content == "A\nB\n"
assert stream.closed is True
```

Trong mô hình thực thi Python thông thường, khối `finally` chạy khi rời `try` kể cả khi có ngoại lệ, `return` hoặc các luồng điều khiển thích hợp. Tuy vậy nó **không bảo đảm** chạy nếu tiến trình bị hủy đột ngột ở mức hệ điều hành, máy bị mất điện hoặc runtime bị ngừng không có cơ hội thực thi dọn dẹp.

### 15.2. `with` diễn đạt quyền sở hữu theo phạm vi thao tác

```python
from io import StringIO

with StringIO("A\nB\n") as stream:
    content = stream.read()
    assert stream.closed is False

assert content == "A\nB\n"
assert stream.closed is True
```

`with` yêu cầu đối tượng tuân theo **context manager protocol**, trong đó các phương thức vào/ra context quản lý vòng đời tài nguyên.

So với viết `try/finally` bằng tay, `with` thường:

- Làm **điểm bắt đầu và kết thúc sử dụng** rõ ràng.
- Giảm nguy cơ quên đóng ở một nhánh lỗi.
- Diễn đạt ý định quản lý tài nguyên theo giao thức chuẩn.

### 15.3. `with` không tạo phạm vi tên mới

```python
from io import StringIO

with StringIO("BK-127") as stream:
    value = stream.read()

assert value == "BK-127"
assert stream.closed
```

Tên `stream` vẫn có thể tra ở phạm vi ngoài khối theo cú pháp Python, nhưng stream **đã đóng**. Đây là bằng chứng trực tiếp cho hai khái niệm độc lập:

\[
\text{Tên còn nhìn thấy}\ \not\Rightarrow\ \text{Tài nguyên còn mở}.
\]

### 15.4. Context manager có thể biểu diễn bất kỳ quy tắc vào/ra

Không phải mọi context manager đóng “một file”. Một context manager có thể nhả khóa, rollback transaction, ghi đo thời gian hoặc khôi phục biến môi trường.

```python
from contextlib import contextmanager

events: list[str] = []


@contextmanager
def managed_demo():
    events.append("acquire")
    try:
        yield "resource"
    finally:
        events.append("release")


with managed_demo() as name:
    assert name == "resource"

assert events == ["acquire", "release"]
```

Ví dụ chỉ mô phỏng vòng đời, **không giữ tài nguyên OS thật**. Với context manager thực tế, phải xác nhận `__exit__` làm gì, có thể ném lỗi không và có chặn ngoại lệ hay không.

### 15.5. Exception trong khối không được bỏ qua vô tình

```python
from contextlib import contextmanager

events: list[str] = []


@contextmanager
def managed_demo():
    events.append("acquire")
    try:
        yield
    finally:
        events.append("release")


try:
    with managed_demo():
        raise RuntimeError("Lỗi nghiệp vụ mô phỏng")
except RuntimeError:
    pass

assert events == ["acquire", "release"]
```

Hàm trên dùng `finally` và không nuốt ngoại lệ. Tuy nhiên một context manager có thể **chủ động chặn/suppress ngoại lệ** theo giao thức của nó. Phải đọc hợp đồng thay vì giả định mọi `with` đều truyền lỗi ra ngoài.

## 16. Tệp và bộ đệm: đóng đúng hạn khác chờ GC

Khi ghi tệp, dữ liệu có thể đi qua nhiều lớp buffer của chương trình và hệ điều hành. Một wrapper tệp được thu gom lúc nào không phải cơ chế phù hợp để quyết định lúc ghi đã hoàn tất.

### 16.1. Tạo báo cáo tệp theo hợp đồng

```python
def save_report(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)
```

Đoạn mã là **ví dụ**, không chạy I/O trong tài liệu. `with` đảm bảo đóng tệp theo hợp đồng `open` của Python khi rời khối thông thường, kể cả khi `write` lỗi.

**Đóng không nhất thiết đồng nghĩa đã đồng bộ vật lý bền vững** với thiết bị lưu trữ. Với yêu cầu bền vững cao, cần tìm hiểu `flush`, `fsync`, chiến lược ghi tệp tạm–đổi tên, filesystem và hợp đồng phần cứng.

### 16.2. Tệp là ví dụ về “còn wrapper, hết quyền sử dụng”

```python
from io import StringIO

with StringIO("data") as f:
    text = f.read()

assert text == "data"
assert f.closed is True

try:
    f.read()
except ValueError:
    pass
else:
    raise AssertionError("Stream đã đóng phải từ chối đọc")
```

Wrapper `f` chưa biến mất. Nhưng sử dụng nó cho thao tác đọc sau khi đóng là **vi phạm vòng đời tài nguyên**.

### 16.3. Mở nhiều tệp trong vòng lặp

Không nên:

```python
# Ví dụ ý tưởng không tốt:
# opened = []
# for path in paths:
#     opened.append(open(path, "r", encoding="utf-8"))
# ...
# chờ GC dọn các đối tượng tệp
```

Nếu tất cả tệp không cần mở đồng thời, nên giới hạn phạm vi từng tệp:

```python
def read_first_lines(paths: list[str]) -> list[str]:
    result: list[str] = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as stream:
            result.append(stream.readline().rstrip("\n"))
    return result
```

Tối đa một tệp được mở do vòng lặp này tại một thời điểm trong luồng thực thi đã mô tả, nếu mỗi lần mở/đóng diễn ra theo hợp đồng. Trong ứng dụng thực tế còn cần xử lý lỗi đường dẫn, quyền đọc, file quá lớn và policy về dữ liệu đầu vào.

### 16.4. Mỗi tầng có trách nhiệm riêng

| Tầng | Trách nhiệm |
| --- | --- |
| GC | Quản lý bộ nhớ đối tượng wrapper khi không còn truy cập được. |
| File object | Cung cấp thao tác đọc/ghi và quản lý handle/buffer theo API. |
| Context manager | Ràng buộc vòng đời sử dụng tài nguyên trong một khối. |
| Filesystem/OS | Quản lý handle, cache và trạng thái tệp theo hợp đồng hệ thống. |
| Ứng dụng | Quyết định nội dung đúng, phân quyền, chính sách bền vững, xử lý lỗi. |

Không một tầng đơn lẻ nào thay thế hoàn toàn các tầng còn lại.

## 17. Socket, kết nối mạng và vòng đời phiên

Socket có thể được đại diện bằng một đối tượng nhỏ trong chương trình nhưng sử dụng tài nguyên hệ điều hành và trạng thái giao thức ở đầu bên kia.

### 17.1. Quản lý socket theo context

```python
import socket


def connect_and_read(host: str, port: int) -> bytes:
    # Ví dụ mã ứng dụng: không thực hiện kết nối khi chỉ đọc tài liệu.
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(5)
        return sock.recv(4096)
```

`with` trên socket Python quản lý bước đóng socket ở cuối khối. Nhưng một lần `recv(4096)` **không đảm bảo đã đọc đủ một thông điệp ứng dụng**: mạng là luồng dữ liệu, có thể nhận một phần, kết thúc sớm hoặc gặp timeout.

Tính đúng của giao thức cần định nghĩa framing, timeout, retry, đóng một nửa kết nối hoặc các thông điệp hoàn tất nếu cần.

### 17.2. GC không gửi thông điệp kết thúc nghiệp vụ

Một ứng dụng có thể cần gửi `QUIT`, đợi ACK, hoặc kết thúc phiên giao dịch trước khi đóng socket. Không thể trông chờ GC thực hiện quy trình **có thứ tự** và **đúng hạn** chỉ từ việc socket wrapper không còn được tham chiếu.

Đóng kết nối là bước cấp thấp, không thay thế **ngữ nghĩa kết thúc phiên** của ứng dụng.

### 17.3. Connection pool khác với luôn đóng vật lý

Một thư viện HTTP/DB có thể dùng **connection pool**. Khi người dùng “đóng” một handle, API có thể thực hiện **trả kết nối về pool** để tái sử dụng, không đóng TCP connection ngay.

Đây là hành vi hợp lý nếu được hợp đồng quy định. Điều người lập trình phải bảo đảm là **hoàn trả đúng hạn** để các tác vụ khác có thể mượn tài nguyên.

### 17.4. Giới hạn đồng thời và backpressure

Ngay cả khi mỗi kết nối được đóng đúng, việc tạo quá nhiều kết nối **cùng lúc** có thể vượt giới hạn pool hay hệ thống. Cần giới hạn đồng thời (*concurrency limit*), timeout và cơ chế backpressure nếu workload yêu cầu.

GC không thay thế chiến lược điều phối nguồn lực khi tải cao.

## 18. Kết nối và transaction cơ sở dữ liệu không được gộp làm một

Trong cơ sở dữ liệu, thường có hai vòng đời độc lập nhưng liên quan:

1. **Connection/lease**: quyền sử dụng một kết nối hoặc phiên.
2. **Transaction**: nhóm thao tác có quy tắc commit/rollback và mức cô lập.

### 18.1. “Đóng connection” và “commit transaction” khác nhau

Một transaction có thể:

- Thành công và cần **commit**.
- Thất bại và cần **rollback**.
- Bị timeout hoặc mất kết nối.

Trả connection về pool **không nên** làm transaction còn dang dở trở thành trạng thái không rõ. Cần dùng API transaction của thư viện để bảo đảm hành vi phù hợp.

### 18.2. Pseudocode có đường hoàn tất rõ

```text
connection = pool.acquire()
try:
    transaction = connection.begin()
    try:
        kiểm tra điều kiện theo giao dịch
        cập nhật tồn kho có điều kiện
        tạo phiếu mượn
        transaction.commit()
    except:
        transaction.rollback()
        raise
finally:
    pool.release(connection)
```

Đây là **pseudocode**, không phải mã áp dụng trực tiếp cho mọi driver. Thư viện có thể cung cấp context manager hoặc API async thay vì các phương thức đúng tên như trên.

### 18.3. `with connection` không luôn có nghĩa đóng connection

Trong một số thư viện cơ sở dữ liệu Python, context manager quanh connection **quản lý commit/rollback transaction** nhưng **không đóng connection** khi rời khối. Các driver khác có thể có hành vi khác.

Vì vậy không thể nói “đã dùng `with conn` nên chắc chắn kết nối được đóng/trả pool”. Cần đọc tài liệu API cụ thể và, khi quan trọng, kiểm tra bằng bài test tích hợp.

### 18.4. Đọc–tính–ghi vẫn cần bảo vệ đồng thời

Giả sử hai request cùng:

```text
Đọc available = 1
Nếu available > 0:
    Ghi available = 0
    Tạo một phiếu mượn
```

Cả hai đều có thể tạo phiếu dù chỉ còn một bản. Việc đóng kết nối đúng hạn không tự bảo vệ bất biến. Cần giao dịch, ràng buộc, cập nhật có điều kiện hoặc cơ chế phối hợp phù hợp.

**Bài học:** GC quản lý bộ nhớ wrapper; pool quản lý quyền sử dụng connection; transaction quản lý tính nhất quán; các cơ chế **không thể thay thế nhau**.

## 19. Khóa đồng bộ phải được nhả theo đường điều khiển, không theo GC

Giả sử một luồng nhận khóa trước khi sửa dữ liệu dùng chung:

```python
from threading import Lock

lock = Lock()
counter = 0


def increment() -> int:
    global counter
    with lock:
        counter += 1
        return counter


assert increment() == 1
```

Context manager của `Lock` trong Python thực hiện nhận khóa trước khi vào khối và nhả khi rời khối bình thường hoặc do ngoại lệ, theo hợp đồng.

### 19.1. Vì sao không nhả khóa thông qua GC?

Một đối tượng khóa có thể được nhiều luồng cùng tham chiếu, nhưng **quyền giữ khóa** là trạng thái đồng bộ gắn với đoạn thực thi. Nếu một luồng giữ khóa rồi tạm dừng và chờ GC để nhả, các luồng khác có thể bị chặn vô thời hạn.

Không có lý do để bộ thu gom rác biết **ai là người sở hữu khóa** và **điểm an toàn để nhả nó**; việc nhả phải theo giao thức đồng bộ.

### 19.2. `try/finally` khi API không có context manager

```python
lock.acquire()
try:
    # Thao tác với dữ liệu được bảo vệ.
    pass
finally:
    lock.release()
```

Đây là cấu trúc kinh điển đảm bảo nhả khóa khi rời vùng được bảo vệ. Dù vậy, phải tránh:

- Nhả khóa chưa nhận thành công.
- Nhả khóa thuộc quyền sở hữu của luồng khác nếu loại khóa không cho phép.
- Giữ khóa qua thao tác I/O chậm hoặc chờ một khóa khác không có thứ tự nhất quán.

### 19.3. Có `with lock` vẫn có thể deadlock

Nếu hai luồng nhận khóa A và B theo thứ tự khác nhau, chúng có thể chờ nhau:

```text
Luồng 1: giữ A, chờ B
Luồng 2: giữ B, chờ A
```

Context manager giúp **nhả trên đường thoát thông thường**, nhưng không tự giải quyết tình huống cả hai luồng **không thể thoát vùng chờ**. Cần chiến lược thứ tự nhận khóa, timeout hoặc thiết kế đồng bộ phù hợp.

### 19.4. Phân biệt synchronization resource và object memory

Một đối tượng `Lock` còn reachable chưa nói trạng thái khóa là “đang mở” hay “đang giữ”. Và một lock được giải phóng khỏi bộ nhớ không phải bằng chứng mọi luồng đã phối hợp đúng để bảo vệ dữ liệu.

Quy tắc đồng thời phải được phân tích theo **lịch thực thi và bất biến**, không chỉ đồ thị reachable.

## 20. Generator, iterator và tác vụ bất đồng bộ: phạm vi sử dụng có thể kéo dài

### 20.1. Generator có thể giữ file mở khi tạm dừng

Xét một hàm đọc tệp theo từng dòng:

```python
def iter_book_ids(path: str):
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            book_id = line.strip()
            if book_id:
                yield book_id
```

Điểm dễ bỏ qua là:

1. Gọi `iter_book_ids(path)` tạo một **generator object**; thân hàm chưa chạy ngay.
2. Lần tiêu thụ đầu tiên bắt đầu chạy, mở tệp và đọc dòng.
3. Mỗi `yield` tạm dừng hàm, có thể giữ **tệp vẫn mở** trong context `with`.
4. Chỉ khi generator hoàn tất hoặc được đóng/dọn phù hợp, đường thoát khỏi `with` mới chạy để đóng tệp.

Nếu người dùng chỉ đọc phần tử đầu rồi giữ generator trong cache lâu dài, tệp có thể cũng bị giữ mở lâu. Không nên suy “hàm đã yield rồi nên đã kết thúc và đóng file”.

### 20.2. Dùng `closing` cho generator có `close`

```python
from contextlib import closing


def first_book_id(path: str) -> str | None:
    with closing(iter_book_ids(path)) as rows:
        return next(rows, None)
```

`closing` gọi `close()` khi rời khối, giúp generator đang tạm dừng chạy đường dọn dẹp `finally`/`with` của nó khi cơ chế ngôn ngữ cho phép.

Đây là lựa chọn phù hợp khi **người gọi là chủ sở hữu generator** và cần đảm bảo đóng dù không duyệt hết. Khi dùng tài nguyên bất đồng bộ, cần context manager thích hợp, không áp dụng máy móc `closing` đồng bộ cho mọi đối tượng async.

### 20.3. Minh họa không cần mở tệp thật

```python
events: list[str] = []


def generate():
    events.append("start")
    try:
        yield 1
        yield 2
    finally:
        events.append("cleanup")


g = generate()
assert events == []
assert next(g) == 1
assert events == ["start"]

g.close()
assert events == ["start", "cleanup"]
```

Nếu chỉ định nghĩa generator mà không bắt đầu nó, thân hàm chưa chạy nên cả phần setup và cleanup bên trong cũng chưa diễn ra. **Đường dọn dẹp cần được hiểu theo trạng thái thực thi thực tế**, không chỉ sự tồn tại của một object generator.

### 20.4. Coroutine và tác vụ bị hủy

Trong chương trình bất đồng bộ, một coroutine có thể tạm dừng ở `await` trong khi đang giữ kết nối hoặc một resource lease. Khi task bị hủy, cần có đường dọn dẹp tương ứng:

```python
async def use_remote_resource(resource):
    await resource.acquire()
    try:
        return await resource.perform()
    finally:
        await resource.release()
```

Đây là **mã minh họa một giao thức tài nguyên giả định**. Những API `acquire`, `perform` và `release` phải được thư viện tương ứng định nghĩa. Trong ứng dụng thật, cleanup bất đồng bộ có thể tự thất bại hoặc bị hủy tiếp, nên cần hiểu chính sách cancellation của framework và giao thức.

Nếu tài nguyên hỗ trợ `async with`, nên ưu tiên:

```python
async def use_managed_resource(factory):
    async with factory() as resource:
        return await resource.perform()
```

### 20.5. Task được tạo không có nghĩa đã xong

Một request có thể tạo task làm việc nền. Khi handler HTTP trả response, task vẫn có thể chạy và giữ tham chiếu tới dữ liệu request, buffer hoặc kết nối. Cần xác định **ai chịu trách nhiệm chờ, hủy, báo lỗi và giải phóng tài nguyên của task**.

Đó là một dạng **quyền sở hữu theo thời gian**, không thể giải thích chỉ bằng biến local của request đã hết scope.

## 21. Quản lý nhiều tài nguyên bằng `ExitStack`

Khi cần mở một số lượng tài nguyên chỉ biết lúc chạy, lồng nhiều `with` thủ công có thể bất tiện. Python cung cấp `contextlib.ExitStack` để quản lý những context manager được thêm động.

### 21.1. Ví dụ nhiều tài nguyên mô phỏng

```python
from contextlib import ExitStack, contextmanager

events: list[str] = []


@contextmanager
def tracked(name: str):
    events.append(f"open:{name}")
    try:
        yield name
    finally:
        events.append(f"close:{name}")


with ExitStack() as stack:
    first = stack.enter_context(tracked("A"))
    second = stack.enter_context(tracked("B"))
    assert (first, second) == ("A", "B")

assert events == [
    "open:A", "open:B",
    "close:B", "close:A",
]
```

`ExitStack` thoát các context theo **thứ tự ngược** với lúc vào (LIFO), hữu ích khi một tài nguyên phụ thuộc vào tài nguyên được mở trước.

### 21.2. Khi mở tài nguyên thứ ba thất bại

Nếu hai tài nguyên đầu đã mở thành công nhưng tài nguyên thứ ba thất bại, `ExitStack` vẫn có thể thoát những context đã được đăng ký **khi điều khiển rời khối**. Điều này tránh bỏ quên tài nguyên chỉ vì quá trình khởi tạo **một phần** thất bại.

Tuy nhiên, nếu tài nguyên thứ ba thất bại **trước khi nó đăng ký được cleanup**, thư viện tài nguyên thứ ba vẫn cần chịu trách nhiệm xử lý phần cấp phát chưa hoàn tất của chính nó. `ExitStack` không thể tự biết những handle nội bộ mà nó chưa nhận.

### 21.3. Quy tắc cho hệ thống có nhiều owner

Khi một object được chia sẻ bởi nhiều thành phần, một câu hỏi thiết kế quan trọng là:

> “Ai là chủ sở hữu cuối cùng, có quyền đóng tài nguyên và chịu trách nhiệm đảm bảo không thành phần nào dùng sau khi đóng?”

Trong trường hợp pool, mỗi người mượn có trách nhiệm **trả lease**, còn pool có trách nhiệm quản lý vòng đời kết nối vật lý. Trong trường hợp file được truyền giữa hàm, phải nêu rõ hàm nhận **mượn** stream hay **nhận sở hữu** stream.

## 22. Nhiều ngôn ngữ, nhiều giao thức giải phóng tài nguyên

Các ngôn ngữ dùng những cơ chế khác nhau để quản lý **bộ nhớ đối tượng** và **tài nguyên có vòng đời**.

### 22.1. C++: RAII

**RAII** (*Resource Acquisition Is Initialization*) liên kết quyền sở hữu tài nguyên với vòng đời một đối tượng. Destructor của đối tượng có thời gian sống tự động có thể được gọi khi rời phạm vi theo ngữ nghĩa C++, kể cả khi có ngoại lệ được xử lý bằng cơ chế unwinding.

```cpp
#include <fstream>
#include <string>

std::string first_line(const std::string& path) {
    std::ifstream stream(path);
    std::string line;
    std::getline(stream, line);
    return line;
} // Destructor của stream giải phóng handle theo hợp đồng.
```

Ví dụ cần thêm kiểm tra lỗi mở/đọc theo yêu cầu hệ thống thực tế. RAII không có nghĩa mọi thao tác I/O đều thành công hay dữ liệu được ghi bền vững.

### 22.2. Rust: ownership và `Drop`

Rust dùng hệ thống ownership để xác định nhiều vòng đời tài nguyên. Đối tượng có thể được dọn thông qua `Drop` khi chủ sở hữu kết thúc vòng đời tương ứng.

```rust
use std::fs::File;
use std::io::{self, Read};

fn read_file(path: &str) -> io::Result<String> {
    let mut file = File::open(path)?;
    let mut text = String::new();
    file.read_to_string(&mut text)?;
    Ok(text)
} // File được drop khi ra khỏi phạm vi sở hữu phù hợp.
```

Tuy vậy, cơ chế `Drop` không đảm bảo mọi loại tài nguyên luôn được đóng ngay khi cần nếu bị giữ bởi một owner sống quá lâu. Một số cấu trúc tham chiếu vòng với `Rc` cũng có thể giữ dữ liệu trong bộ nhớ. Các thao tác như flush, commit hay shutdown giao thức có thể cần bước tường minh có khả năng báo lỗi.

### 22.3. Java: try-with-resources

Java hỗ trợ `try-with-resources` cho đối tượng đáp ứng `AutoCloseable`:

```java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

public final class ReportReader {
    public static String readFirstLine(String path) throws IOException {
        try (BufferedReader reader = new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
```

Tài nguyên trong khối được đóng theo hợp đồng khi rời khối, kể cả đường ngoại lệ thích hợp. **JVM garbage collector vẫn quản lý bộ nhớ object**, nhưng đóng `reader` có quy tắc **tường minh** do chương trình biểu đạt.

### 22.4. C#: `using` và `IDisposable`

Trong C#, những đối tượng triển khai `IDisposable` có thể được giải phóng theo vòng đời `using`:

```csharp
using System.IO;

public static class ReportReader
{
    public static string ReadFirstLine(string path)
    {
        using var reader = new StreamReader(path);
        return reader.ReadLine() ?? "";
    }
}
```

`using` giúp gọi cơ chế dispose phù hợp, trong khi bộ gom rác của .NET xử lý bộ nhớ managed object theo chính sách riêng. Những tài nguyên async có thể dùng giao thức như `IAsyncDisposable` khi thư viện hỗ trợ.

### 22.5. JavaScript: GC và dọn tài nguyên

JavaScript runtime phổ biến có GC, nhưng API tệp/socket/subscription vẫn có giao thức kết thúc riêng; trong môi trường web, cần xét việc hủy đăng ký listener, đóng kết nối hoặc hủy tác vụ.

```javascript
const controller = new AbortController();

try {
  // Ví dụ: một API chấp nhận signal.
  // const result = await fetch(url, { signal: controller.signal });
} finally {
  controller.abort();
}
```

`AbortController` hỗ trợ tín hiệu yêu cầu hủy với những API có hỗ trợ `signal`, **không phải lệnh tổng quát đóng mọi tài nguyên JavaScript**. Cơ chế `FinalizationRegistry` không nên được dùng như bảo đảm dọn đúng thời điểm.

### 22.6. Bảng đối chiếu cơ chế

| Ngôn ngữ/môi trường | Bộ nhớ đối tượng thông thường | Cơ chế tài nguyên điển hình |
| --- | --- | --- |
| Python/CPython | Đếm tham chiếu và xử lý chu trình; không nên dựa vào thời điểm hủy chung cho mọi Python. | `with`, `try/finally`, `close`, `async with`. |
| Java/JVM | Tracing GC theo runtime. | `try-with-resources` và `AutoCloseable`. |
| C#/.NET | Managed GC. | `using`, `IDisposable`, `IAsyncDisposable`. |
| C++ | Nhiều thời hạn lưu trữ, cấp phát thủ công và đối tượng RAII. | Destructor, smart pointer, scope guard. |
| Rust | Ownership và vòng đời với `Drop`. | RAII-style scope/`Drop`, hàm flush/commit theo API. |
| JavaScript | GC theo engine. | Explicit unsubscribe/close/abort và giao thức API tương ứng. |

**Không suy chỉ từ việc “ngôn ngữ có GC” rằng tài nguyên được giải phóng muộn; cũng không suy từ “ngôn ngữ có RAII” rằng ứng dụng không thể giữ tài nguyên quá lâu.** Mỗi cơ chế có phạm vi bảo đảm riêng.

## 23. Vòng đời tài nguyên như một máy trạng thái

Một cách tránh nhầm là mô tả tài nguyên bằng những **trạng thái hợp lệ**:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Acquired: acquire/open thành công
    New --> Failed: acquire/open lỗi
    Acquired --> InUse: bắt đầu thao tác
    InUse --> Acquired: thao tác kết thúc
    Acquired --> Released: close/release
    InUse --> Released: cleanup khi thoát
    Failed --> [*]
    Released --> [*]
```

Trong một API cụ thể, có thể có thêm trạng thái **Closing**, **HalfClosed**, **ReturnedToPool**, **FailedCommit** hoặc **Cancelled**.

### 23.1. Các bất biến vòng đời

Ví dụ những điều kiện cần đảm bảo:

- Một tài nguyên **chỉ được dùng** khi đang ở trạng thái cho phép sử dụng.
- Một lease **được hoàn trả** khi chủ sở hữu kết thúc công việc.
- Một khóa không được **nhả bởi chủ thể không có quyền** theo quy tắc loại khóa.
- Một transaction chỉ được **commit một lần** theo API và không để trạng thái dang dở ngoài phạm vi quản lý.
- Mọi đường đi có lỗi sau khi nhận tài nguyên đều có chính sách **dọn dẹp hoặc chuyển sở hữu** rõ.

Những bất biến này khác tính chất của GC:

\[
\operatorname{Reachable}(object)\ \text{không xác định trực tiếp}\ 
\operatorname{State}(resource).
\]

### 23.2. Tránh double-close và use-after-close

Một số API cho phép gọi `close` nhiều lần mà không lỗi (*idempotent close*), số khác có thể từ chối. Không nên áp dụng một giả định cho tất cả.

Với tài nguyên được chia sẻ, nếu một thành phần đóng trong khi thành phần khác còn sử dụng, có thể xảy ra **use-after-close** dù đối tượng wrapper vẫn reachable.

Hãy biểu diễn rõ quyền sở hữu:

```text
Pool hoặc creator: chủ sở hữu nguồn
       |
       v
Borrower: nhận lease để dùng trong một khối
       |
       v
Release: hoàn trả lease cho pool
       |
       v
Pool quyết định khi nào đóng kết nối vật lý
```

Nếu một hàm chỉ **mượn tài nguyên**, hợp đồng thường nên nói rõ nó **không tự đóng** tài nguyên do người gọi sở hữu. Nếu một hàm **tạo và sở hữu tài nguyên**, nó thường phải đóng hoặc chuyển sở hữu minh bạch.

### 23.3. Timeout không thay thế cleanup

Một socket có timeout không tự bảo đảm mọi handle được giải phóng; timeout chỉ là một cơ chế giới hạn một số lần chờ/hoạt động. Chương trình vẫn phải có đường dọn dẹp sau khi nhận ngoại lệ timeout.

Tương tự, transaction timeout có thể giúp hệ thống bảo vệ tài nguyên nhưng không thay thế việc ứng dụng xử lý rollback và hoàn trả connection theo hợp đồng.

## 24. Chẩn đoán: rò rỉ bộ nhớ hay rò rỉ tài nguyên?

Khi một dịch vụ chậm dần hoặc thất bại sau nhiều giờ, cần quan sát nhiều tín hiệu:

| Hiện tượng | Giả thuyết cần kiểm tra | Đo và phân tích |
| --- | --- | --- |
| Số managed objects tăng đều | Cache/listener/closure giữ tham chiếu mạnh. | Heap snapshot, đường giữ tham chiếu, số item trong cache. |
| Heap GC đã giảm nhưng RSS cao | Allocator giữ vùng, phân mảnh, native memory. | Heap vs RSS vs native allocation. |
| Lỗi “too many open files” | File/socket descriptors không được đóng đúng hạn. | Số descriptor/handle, vị trí open/close. |
| Pool DB hết slot | Connection lease không được hoàn trả hoặc truy vấn quá dài. | Active/idle/waiting connections, lease duration. |
| Nhiều transaction treo | Thiếu commit/rollback hoặc giữ giao dịch qua I/O. | Transaction age, lock wait và log DB. |
| Thread chờ mãi | Deadlock hoặc giữ khóa quá lâu. | Thread dump, lock ownership, thời gian chờ. |
| Callback tăng sau mỗi request | Không unsubscribe, dữ liệu request bị closure giữ. | Số subscription, graph reference, vòng đời session. |
| Generator mở tệp lâu | Iterator tạm dừng chưa đóng/tiêu thụ. | Số iterator sống, trạng thái stream, thời gian mở. |

### 24.1. Bốn câu hỏi chẩn đoán đầu tiên

1. **Đại lượng nào đang tăng?** Heap, RSS, handle, connection, transaction hay queue?
2. **Nguồn gốc giữ gì?** Root nào, cache nào, task nào, object nào hoặc component nào?
3. **Điểm giải phóng theo hợp đồng ở đâu?** Có `close`/rollback/release/unsubscribe trên mọi đường thoát không?
4. **Tái hiện được theo workload nào?** Tăng theo số request, lỗi, thời gian hoặc kích thước dữ liệu?

### 24.2. Công cụ đo bộ nhớ Python

Python có `tracemalloc` để theo dõi **những cấp phát bộ nhớ Python mà công cụ ghi nhận**, và module `gc` để làm việc với một số khía cạnh của bộ thu gom.

Ví dụ minh họa:

```python
import tracemalloc

tracemalloc.start()
snapshot_before = tracemalloc.take_snapshot()

data = [i for i in range(1000)]

snapshot_after = tracemalloc.take_snapshot()
top = snapshot_after.compare_to(snapshot_before, "lineno")

# Có thể xem các thay đổi đã ghi nhận trong "top".
# Dừng công cụ khi không cần theo dõi nữa:
tracemalloc.stop()
```

Đây **không phải phép đo mọi bộ nhớ của tiến trình**: native allocations, một số bộ đệm thư viện và bộ nhớ do OS quản lý có thể không xuất hiện đầy đủ. Tracing còn tạo overhead, nên phải chọn môi trường và mẫu đo phù hợp.

### 24.3. Kiểm tra tài nguyên cần công cụ riêng

Để chẩn đoán file descriptor, socket hoặc transaction, có thể dùng API quan sát của hệ điều hành, metrics thư viện, log DB hoặc công cụ giám sát tương ứng. Trình thu gom managed heap không nhất thiết cung cấp đủ thông tin về những nguồn lực ấy.

Trong ứng dụng cần độ tin cậy, hữu ích khi đo:

- Số tài nguyên **được nhận** và **được hoàn trả**.
- Thời gian giữ mỗi lease.
- Số kết nối đang hoạt động/đang chờ trong pool.
- Tuổi giao dịch.
- Số listener/task/generator còn tồn tại theo vòng đời.

### 24.4. “Gọi GC xong hết lỗi” chưa chứng minh đã sửa bug

Giả sử cạn handle, sau khi gọi GC cưỡng bức thì nhiều wrapper bị thu hồi và handle tạm thời giảm. Điều đó **không chứng minh** chương trình đã quản lý tài nguyên đúng: lỗi có thể xuất hiện lại ở tải cao hoặc dưới runtime khác.

Cần sửa đường **acquire–use–release** và giải thích tại sao mọi trường hợp bình thường/lỗi đều hoàn trả tài nguyên theo hợp đồng.

## 25. Tình huống tổng hợp: dịch vụ xuất báo cáo mượn sách

Một hệ thống web nhận yêu cầu xuất báo cáo, truy vấn DB rồi trả CSV. Người lập trình dùng:

```text
request -> open DB connection -> query -> tạo generator CSV
       -> trả generator cho HTTP framework
```

Mã có thể “chạy đúng” khi client đọc hết báo cáo nhỏ. Nhưng nếu client **ngắt kết nối giữa chừng**, generator không chạy tới cuối, còn cursor và connection có thể bị giữ mở.

### 25.1. Mô hình quyền sở hữu

```mermaid
flowchart LR
    H["HTTP request handler"] --> G["Generator CSV"]
    G --> C["DB cursor"]
    C --> L["Connection lease"]
    L --> P["DB connection pool"]
```

GC có thể thấy generator và cursor vẫn reachable vì framework HTTP chưa dọn stream. Ngay cả khi không còn reachable, **không nên chờ GC** để trả lease về pool.

### 25.2. Bất biến cần giữ

Một thiết kế đúng nên có hợp đồng:

> “Sau khi phản hồi hoàn tất, thất bại hoặc bị hủy, mọi cursor và connection lease thuộc phản hồi đều được đóng/hoàn trả bằng đường cleanup tương ứng.”

Điều này bao gồm **kết thúc sớm**, không chỉ đường đọc hết dữ liệu.

### 25.3. Phân tách truy xuất, biến đổi và hoàn tất

Một cách tư duy:

1. **Acquire:** mượn connection theo API.
2. **Query:** thực hiện truy vấn và tạo cursor/iterator.
3. **Transform:** chuyển bản ghi thành dòng CSV, tốt nhất là hàm tính toán thuần đối với dữ liệu đã đọc.
4. **Stream:** đưa dòng tới HTTP response, có cơ chế nhận biết hủy/kết thúc.
5. **Release:** đóng cursor và trả lease về pool trên mọi đường thoát phù hợp.

Nếu framework hỗ trợ context manager hoặc cơ chế lifecycle hook gắn với streaming response, cần sử dụng **đúng API của framework**. Chỉ đặt `with connection` bên trong handler rồi **trả generator để chạy sau** có thể làm connection bị đóng quá sớm hoặc hoàn trả sai thời điểm.

### 25.4. Hai lỗi trái chiều đều có thể xảy ra

- **Đóng quá sớm:** handler rời `with` trước khi framework bắt đầu đọc generator; generator sử dụng connection đã đóng.
- **Đóng quá muộn:** generator bị giữ sau khi client ngắt; pool không nhận lại lease.

GC không biết hợp đồng streaming response và không tự chọn thời điểm chính xác giữa hai cực đoan này. Vòng đời phải được **thiết kế theo kiến trúc bất đồng bộ/streaming của framework**.

### 25.5. Kiểm thử kịch bản

Một bộ test tích hợp tốt nên có:

- Xuất báo cáo hết dữ liệu.
- Client ngắt sau vài bản ghi.
- Truy vấn SQL ném ngoại lệ giữa chừng.
- Chuyển bản ghi thành CSV bị lỗi.
- Timeout và cancellation.
- Nhiều request song song với pool nhỏ.

Ở mỗi kịch bản, cần xác nhận **active leases cuối cùng trở về mức mong đợi**, không chỉ nội dung CSV đúng trong ca thành công.

## 26. Bài tập và lời giải định hướng

### Bài 1 — Tên đã xóa, object còn không?

Xét:

```python
first = [1, 2]
second = first
del first
```

Hỏi danh sách có bị xóa khỏi bộ nhớ ngay không? `second[0]` có còn hợp lệ không?

**Đáp án:** `second` vẫn giữ tham chiếu mạnh tới list, nên list vẫn reachable trong ví dụ. `second[0]` là 1. `del first` chỉ bỏ liên kết tên `first`; không phải lệnh hủy trực tiếp mọi object nó từng tham chiếu.

### Bài 2 — Vẽ đồ thị có chu trình

Cho sơ đồ:

```text
root -> A -> B -> C
             ^    |
             |____|

X -> Y
^    |
|____|
```

Giả sử **không có root khác**. Những đối tượng nào reachable?

**Đáp án:** A, B, C reachable từ root, kể cả B ↔ C tạo chu trình. X và Y không reachable dù tham chiếu lẫn nhau. Một tracing collector có thể xem X/Y là ứng viên thu gom.

### Bài 3 — Refcount và chu trình

Vì sao reference counting thuần có thể không thu hồi X ↔ Y ở bài 2?

**Đáp án:** X và Y vẫn giữ tham chiếu tới nhau; số đếm tham chiếu không giảm về 0 dù không còn đường đi từ root. Cần cơ chế phát hiện chu trình hoặc cấu trúc/chiến lược tránh giữ chu trình.

### Bài 4 — Reachable nhưng không hữu ích

Ứng dụng lưu mọi báo cáo vào dict `all_reports` ở module và không bao giờ xóa. Sau một triệu request, GC có lỗi không nếu những báo cáo cũ vẫn nằm trong heap?

**Đáp án:** chưa thể kết luận GC lỗi. Nếu dict còn reachable và giữ từng báo cáo, các object báo cáo vẫn reachable. Đây có thể là lỗi **chính sách cache/retention** của ứng dụng. Cần eviction, TTL, giới hạn dung lượng hoặc dọn sau khi dùng theo hợp đồng.

### Bài 5 — Phạm vi khác với reachability

```python
def create():
    data = {"book_id": "BK-127"}
    return data


saved = create()
```

Hỏi vì sao dict còn tồn tại sau khi tên local `data` hết lần gọi?

**Đáp án:** `saved` giữ đường tham chiếu tới dict. Phạm vi của tên `data` là khái niệm khác với thời gian sống của dict.

### Bài 6 — Object còn, stream đã đóng

```python
from io import StringIO

with StringIO("abc") as stream:
    result = stream.read()

status = stream.closed
```

Hỏi `result` và `status` bằng gì?

**Đáp án:** `result == "abc"` và `status is True`. Tên `stream` vẫn truy cập được, nhưng context manager đã đóng stream. Việc đóng không cần chờ GC hủy object.

### Bài 7 — `del` có thay `close` được không?

```python
# Không nên xem đây là quản lý tài nguyên đầy đủ:
# f = open(path, "r")
# data = f.read()
# del f
```

Vì sao không nên dựa vào `del f`?

**Đáp án:** `del` chỉ bỏ một liên kết; object có thể còn tham chiếu khác và GC/finalizer không có thời điểm đóng được bảo đảm chung. Dùng `with open(...) as f` hoặc `try/finally` với `close` theo hợp đồng.

### Bài 8 — Khối `with` có tạo scope mới không?

Sau khối:

```python
from io import StringIO

with StringIO("X") as f:
    x = f.read()
```

Tên `f` có bị xóa khỏi namespace chứa nó không?

**Đáp án:** không, `with` thông thường không tạo local scope mới trong Python. `f` vẫn có thể được truy cập nhưng stream đã đóng. Phân biệt rõ **scope của tên** với **resource lifetime**.

### Bài 9 — Có thể khẳng định weak ref đã thành None không?

```python
import weakref


class C:
    pass


x = C()
r = weakref.ref(x)
del x
```

Hỏi có được kết luận chắc chắn rằng `r() is None` ngay ở dòng kế tiếp trên mọi Python runtime không?

**Đáp án:** không. Trong CPython tình huống đơn giản có thể được xử lý ngay theo reference counting, nhưng thời điểm thu gom không được Python ngôn ngữ bảo đảm trên mọi implementation. Không dùng kết luận ấy để điều khiển vòng đời tài nguyên quan trọng.

### Bài 10 — Cache dùng weak reference

Một bảng chỉ cần gắn metadata cho những object session đang tồn tại, nhưng không muốn bảng **giữ session sống thêm**. Có thể cân nhắc cơ chế gì?

**Hướng giải:** weak reference hoặc weak-key map nếu kiểu object hỗ trợ; kiểm tra xem kết quả còn tồn tại trước khi dùng. Không dùng weak reference làm nơi giữ một session mà nghiệp vụ bắt buộc phải sống tới khi hoàn tất.

### Bài 11 — Vì sao `__del__` không nên commit?

Một người viết đặt lệnh commit giao dịch vào finalizer của object transaction để “khỏi quên”. Rủi ro là gì?

**Hướng giải:** thời điểm finalizer không xác định; có thể bị trì hoãn, thứ tự không phù hợp, hoặc không chạy trước khi tiến trình bị ngừng đột ngột. Commit còn có thể lỗi và cần thông báo. Phải commit/rollback trong **đường điều khiển tường minh** theo API transaction.

### Bài 12 — Đóng connection và trả pool

Một thư viện trả handle từ connection pool. Phương thức `close` trên handle có thể làm gì ngoài việc đóng TCP connection?

**Đáp án:** theo hợp đồng thư viện, nó có thể **hoàn trả lease về pool** để connection vật lý được tái sử dụng. Không thể suy hành vi chỉ từ tên phương thức; phải đọc tài liệu và kiểm tra vòng đời.

### Bài 13 — Vì sao `with conn` chưa chắc đủ?

Một driver DB có context manager quanh connection để commit/rollback transaction nhưng không đóng connection. Sau khối `with conn: ...`, có thể kết luận connection đã được trả pool chưa?

**Đáp án:** không. Cần xác định **cơ chế trả pool/đóng** riêng. Transaction và connection là hai vòng đời liên quan nhưng không đồng nhất.

### Bài 14 — Khóa cần được nhả khi ngoại lệ

Viết khung mã Python bảo đảm khóa được nhả nếu thao tác trong vùng bảo vệ ném lỗi.

**Hướng giải:**

```python
from threading import Lock

lock = Lock()
shared: list[str] = []


def append_safe(value: str) -> None:
    with lock:
        shared.append(value)
```

`with lock` quản lý acquire/release theo giao thức. Nhưng nếu các luồng nhận nhiều khóa theo thứ tự không nhất quán, vẫn có thể deadlock; chỉ dùng `with` không giải quyết mọi vấn đề đồng thời.

### Bài 15 — Generator mở tệp và chỉ đọc một dòng

Một generator có `with open(...)` bên trong và `yield` cho từng dòng. Người gọi chỉ thực hiện `next(gen)` một lần rồi giữ `gen` trong danh sách toàn cục. Rủi ro gì?

**Đáp án:** generator tạm dừng trong khối `with` nên tệp có thể vẫn mở. Danh sách toàn cục giữ generator reachable; GC không giải phóng nó. Cần quản lý vòng đời generator và đóng đúng lúc; có thể dùng `contextlib.closing` hoặc API streaming có hợp đồng rõ.

### Bài 16 — Khi generator chưa bắt đầu

```python
events = []


def f():
    events.append("open")
    try:
        yield 1
    finally:
        events.append("close")


g = f()
```

Ngay sau `g = f()`, `events` chứa gì?

**Đáp án:** danh sách rỗng. Thân generator chưa thực thi cho đến lúc bắt đầu tiêu thụ; chưa có “open” để phải cleanup.

### Bài 17 — LIFO của `ExitStack`

Bạn đăng ký hai context A rồi B bằng `ExitStack`. Khi rời khối, chúng được thoát theo thứ tự nào?

**Đáp án:** B rồi A, theo **last-in, first-out**. Điều này hữu ích khi B phụ thuộc tài nguyên A được mở trước.

### Bài 18 — Heap giảm nhưng RSS không giảm

Sau một lần GC, số object theo profiler giảm mạnh nhưng RSS vẫn cao. Có chắc runtime làm rò rỉ object không?

**Đáp án:** không. Allocator có thể giữ pool/arena để tái sử dụng, có phân mảnh hoặc còn native buffers. Cần phân biệt managed objects, allocator, native memory và RSS; đo theo workload trước khi kết luận.

### Bài 19 — Lợi và hại của moving GC

Một collector di chuyển các object sống về các vùng liên tiếp. Lợi ích và vấn đề phải xử lý?

**Hướng giải:** có thể giảm phân mảnh, giúp cấp phát thuận tiện hơn; đồng thời phải cập nhật tham chiếu/handle, phối hợp với code native và các thread ứng dụng. Không thể giữ địa chỉ “cứng” một cách không được API cho phép.

### Bài 20 — Phân biệt memory leak và resource leak

Dịch vụ có hai chỉ số:

1. Số báo cáo trong cache tăng mãi, dùng ngày càng nhiều heap.
2. Heap ổn định nhưng số connection lease đang mượn tăng và pool cạn.

Hãy phân loại.

**Đáp án:** (1) có thể là **unintended retention** (rò rỉ bộ nhớ logic do cache). (2) có thể là **resource leak** do không hoàn trả connection hoặc do giao dịch lâu bất thường. Hai trường hợp cần công cụ và sửa chữa khác nhau.

### Bài 21 — Client ngắt khi đang xuất CSV

Server trả generator CSV đang dùng cursor DB. Client đóng kết nối sau 10 dòng. Điều gì cần được kiểm tra?

**Hướng giải:** framework có dừng/hủy generator không; cursor có được đóng không; connection lease có trả pool không; transaction có rollback/hoàn tất không; metrics active connections sau kịch bản trở về mức mong đợi không. Chỉ kiểm tra 10 dòng CSV đã gửi là chưa đủ.

### Bài 22 — Ràng buộc tồn kho không thể giao cho GC

Hai request cùng đọc tồn kho 1 và cùng cập nhật còn 0, tạo hai phiếu. GC có phát hiện lỗi này không?

**Đáp án:** không. Đây là lỗi đồng thời/bất biến nghiệp vụ. Dù memory wrapper và tài nguyên được thu hồi đúng, hệ thống vẫn có thể ghi sai; cần giao dịch và ràng buộc phù hợp.

### Bài 23 — C++ RAII và Python `with` giống nhau ở điểm nào?

**Hướng giải:** cả hai đều giúp ràng buộc giải phóng tài nguyên với **vòng đời sử dụng có cấu trúc**. Khác biệt: C++ RAII gắn cleanup với thời gian sống của đối tượng sở hữu theo ngữ nghĩa destructor; Python `with` gắn cleanup với việc rời context, trong khi object có thể vẫn reachable sau đó.

### Bài 24 — Đối tượng bất biến có bảo đảm tài nguyên đã đóng không?

Một dataclass frozen có trường `connection_id` hoặc tham chiếu tới wrapper tệp. Bản ghi bất biến có nghĩa connection/socket bên ngoài tự đóng đúng lúc không?

**Đáp án:** không. Bất biến chỉ hạn chế thay đổi trạng thái biểu diễn của object theo API tương ứng; giao thức tài nguyên và vòng đời sử dụng vẫn phải quản lý riêng.

### Bài 25 — Hãy thiết kế bất biến mở–đóng

Một ứng dụng mượn tối đa 5 connection từ pool. Hãy phát biểu bất biến về số lượng lease.

**Hướng giải:** tại mỗi thời điểm hợp lệ:

\[
0\le\text{active\_leases}\le5.
\]

Mỗi lần acquire thành công tăng số active; mỗi lease hoàn trả thành công giảm số active; khi mọi request hoàn tất hoặc bị hủy và không có tác vụ khác đang giữ, active nên trở về 0. Cần kiểm thử cả đường có lỗi.

### Bài 26 — Root nào giữ object?

Một object rất lớn vẫn còn sống sau khi xóa tên local. Heap snapshot cho thấy đường:

```text
module.registry -> callback -> closure -> large_object
```

Hãy đề xuất cách xử lý.

**Hướng giải:** xác định vòng đời hợp lệ của callback. Nếu không cần nữa, unregister khỏi `registry` hoặc thay đổi closure để chỉ giữ dữ liệu cần thiết. Cần kiểm tra các tham chiếu khác và chính sách dữ liệu; gọi GC khi registry vẫn giữ callback không sửa được nguyên nhân.

### Bài 27 — Finalizer và tắt tiến trình

Hãy giải thích vì sao một callback dọn chạy ở finalizer không bảo đảm được gửi thông điệp “transaction completed” khi máy chủ bị mất điện.

**Đáp án:** tiến trình không có cơ hội thực thi callback lúc dừng đột ngột; ngay cả dừng bình thường, thứ tự và thời điểm finalizer có thể không phù hợp. Hệ thống cần giao thức giao dịch/durable logging và thiết kế phục hồi riêng nếu yêu cầu bảo đảm hoàn tất.

### Bài 28 — Đo sai đại lượng

Một nhóm đo chỉ số lượng managed objects, kết luận “không có rò rỉ”, trong khi pool DB luôn hết connection. Lập luận sai ở đâu?

**Đáp án:** managed object count không đo trực tiếp **connection leases**, trạng thái server, thời gian giữ transaction hoặc số descriptor. Cần metric cho đúng tài nguyên; managed heap ổn định không đủ để kết luận mọi nguồn lực được giải phóng đúng.

## 27. Bảng kiểm thiết kế và vận hành

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Đối tượng được giữ bằng tham chiếu nào? | Có thể truy từ GC root nào, trực tiếp hay qua cache, closure, task? |
| Object unreachable hay chỉ không còn hữu ích? | Không nhầm “không dùng nữa” với “không reachable”. |
| Runtime đang dùng mô hình GC nào? | Biết giới hạn của refcount, tracing, generational và finalizer. |
| Có chu trình tham chiếu không? | Chu trình không được root trỏ tới có thể được tracing/cycle GC xử lý; chu trình còn root vẫn sống. |
| Có weak reference không? | Không coi weak ref là bằng chứng object vẫn tồn tại; kiểm tra kết quả an toàn. |
| Có finalizer không? | Không dùng nó làm đường duy nhất commit, rollback, nhả khóa hoặc đóng file đúng hạn. |
| Tài nguyên được acquire ở đâu? | Biết ai là chủ sở hữu, ai mượn và vòng đời được truyền tới đâu. |
| Tài nguyên release bằng API gì? | `close`, `release`, `dispose`, `commit/rollback` hay trả pool? |
| Có `try/finally` hoặc context manager không? | Đảm bảo cleanup trên đường thành công và ngoại lệ thông thường. |
| Context manager có làm đúng điều tưởng tượng không? | Xem hợp đồng cụ thể, không giả định `with conn` luôn đóng connection. |
| Có trường hợp trả stream/generator để dùng sau không? | Không đóng quá sớm, không để tài nguyên bị giữ quá lâu. |
| Có task async hoặc cancellation không? | Cleanup được thiết kế cho trường hợp hủy, timeout và lỗi. |
| Có nhiều tài nguyên phụ thuộc nhau không? | Thoát theo thứ tự thích hợp, cân nhắc `ExitStack`/scope guard. |
| Có lock hoặc transaction dài không? | Theo dõi tuổi giữ và đường hoàn tất/rollback. |
| Có giới hạn tài nguyên không? | Giới hạn connection, descriptor, bộ đệm và mức đồng thời. |
| Có cache/listener không giới hạn không? | Có eviction, TTL, unsubscribe và chính sách lưu giữ. |
| Có tách managed heap với native memory và RSS không? | Tránh kết luận sai từ một chỉ số. |
| Có giám sát vòng đời tài nguyên không? | Đo active leases, open handles, transaction age và failure rate. |
| Có kiểm thử đường lỗi không? | Thử giữa chừng, cancellation, timeout, dữ liệu sai và nhiều request song song. |
| Có dữ liệu nhạy cảm không? | Không giữ token/thông tin người dùng qua cache hoặc callback quá thời hạn. |

## 28. Tổng kết

**Thu gom rác** chủ yếu giải quyết bài toán quản lý **bộ nhớ của đối tượng** trong môi trường có GC. Với tracing collector, một đối tượng có thể được tìm thấy bằng cách duyệt từ **GC roots** qua các tham chiếu mạnh. Nếu không còn đường đi từ root, object có thể trở thành **ứng viên thu gom**, nhưng không có bảo đảm chung rằng nó được thu hồi ngay tại dòng mã vừa xóa một tên.

Những điểm cốt lõi cần nhớ:

1. **Phạm vi tên khác khả năng truy cập đối tượng.** Hàm kết thúc không làm đối tượng biến mất nếu kết quả được trả về, được cache giữ hoặc được closure tham chiếu.
2. **Reachable khác hữu ích.** GC không tự xóa báo cáo cũ khỏi một cache vô hạn vì ứng dụng vẫn giữ tham chiếu.
3. **Chu trình không nhất thiết là rò rỉ vĩnh viễn.** Tracing GC hoặc bộ thu gom chu trình có thể xử lý một cụm không còn được root nào tới, trong khi reference counting thuần không tự xử lý mọi chu trình.
4. **Đối tượng được thu gom khác RSS giảm.** Bộ cấp phát có thể giữ vùng nhớ để tái sử dụng; native buffer và OS handle cần quan sát riêng.
5. **Tài nguyên bên ngoài có vòng đời và giao thức riêng.** Tệp cần đóng, kết nối pool cần hoàn trả, transaction cần commit/rollback, khóa cần nhả, subscription cần unregister. Không thể suy ra những hành động ấy chỉ từ reachability của wrapper.
6. **Finalizer không phải lịch hẹn dọn dẹp.** Nó có thể bị trì hoãn hoặc không chạy trong những tình huống chấm dứt bất thường; không giao cho nó nhiệm vụ đảm bảo nghiệp vụ.
7. **Quyền sở hữu và đường điều khiển mới quyết định cleanup đúng hạn.** Trong Python dùng `with`/`try/finally`/`async with` phù hợp; các ngôn ngữ khác có RAII, `Drop`, `AutoCloseable`, `IDisposable` và giao thức tương đương.
8. **GC không sửa được lỗi đồng thời.** Hai yêu cầu mượn cùng một bản cuối có thể cùng vượt kiểm tra tồn kho dù mọi object được quản lý bộ nhớ hoàn hảo; bảo vệ bất biến vẫn cần transaction/ràng buộc và cơ chế đồng bộ.

Khi điều tra một “rò rỉ” hoặc thiết kế một API mới, hãy luôn hỏi **ba câu độc lập**:

- **Ai còn đường tham chiếu tới object?**
- **Object này còn cần sống bao lâu và ai quyết định không cần nữa?**
- **Tài nguyên bên ngoài mà object sử dụng phải được hoàn trả chính xác ở điểm nào, kể cả khi lỗi hoặc hủy?**

Trả lời tách bạch ba câu hỏi ấy sẽ giúp bạn hiểu đúng vai trò của GC, tránh nhầm bộ nhớ với tài nguyên hệ thống, và xây chương trình có vòng đời dữ liệu rõ ràng, an toàn hơn khi chạy cùng hệ điều hành, mạng và cơ sở dữ liệu.
