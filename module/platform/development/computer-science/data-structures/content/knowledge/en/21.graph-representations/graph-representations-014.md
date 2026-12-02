# Tuần tự hóa đồ thị có chu trình và bảo toàn danh tính nút

## 1. Vì sao tuần tự hóa đồ thị cần xử lý danh tính?

Một đồ thị trong chương trình thường được biểu diễn bằng các đối tượng nút có tham chiếu tới những nút khác. Ví dụ, một nút A có thể trỏ tới B và C; cả B lẫn A lại có thể trỏ tới cùng một nút C.

Khi lưu đồ thị ra JSON, gửi qua mạng hoặc ghi xuống tệp, ta cần chuyển cấu trúc đối tượng trong bộ nhớ thành dữ liệu có thể truyền tải. Công việc này gọi là **tuần tự hóa (serialization)**. Chiều ngược lại, chuyển dữ liệu đã lưu thành các đối tượng trong bộ nhớ là **giải tuần tự hóa (deserialization)**.

Đồ thị tạo ra ba tình huống mà cách tuần tự hóa cây đệ quy thông thường không xử lý đúng:

1. **Chu trình (cycle):** A trỏ tới B, B trỏ ngược về A.
2. **Tham chiếu dùng chung (shared reference):** A và B cùng trỏ tới một đối tượng C.
3. **Cạnh khuyên (self-loop):** A trỏ tới chính A.

Nếu cứ lồng đối tượng con bên trong đối tượng cha, chu trình sẽ khiến thuật toán đệ quy vô hạn. Nếu sao chép nội dung của nút dùng chung ở mỗi nơi, sau khi giải mã ta có thể nhận hai đối tượng C khác nhau, làm mất danh tính và cấu trúc ban đầu.

Giải pháp là gán **ID riêng cho từng nút** và lưu cạnh dưới dạng **tham chiếu tới ID**. Khi giải mã, tạo tất cả nút trước rồi mới nối các cạnh. Cách làm này bảo toàn chu trình, self-loop và các tham chiếu dùng chung.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Biểu diễn đồ thị** này tập trung vào việc chuyển một đồ thị có tham chiếu vòng thành dữ liệu lưu trữ, đồng thời khôi phục đúng danh tính của từng nút.

Sau bài học, bạn có thể:

1. Phân biệt giá trị của nút với danh tính của đối tượng nút.
2. Giải thích vì sao lồng đối tượng đệ quy không phù hợp với đồ thị có chu trình.
3. Thiết kế định dạng nút có ID và cạnh tham chiếu bằng ID.
4. Tuần tự hóa một đồ thị có chu trình bằng cách duyệt có tập đã thăm.
5. Giải tuần tự hóa theo hai lượt để xử lý tham chiếu tiến và chu trình.
6. Bảo toàn self-loop, cạnh song song, nhiều gốc và shared subgraph.
7. Phân tích thời gian và bộ nhớ theo số nút và số tham chiếu cạnh.
8. Kiểm tra kết quả bằng phép so sánh danh tính đối tượng.

## 2. Đồ thị đối tượng khác cây lồng nhau

Một cây có một đường đi duy nhất từ gốc tới mỗi nút. Nếu biểu diễn cây bằng các đối tượng lồng nhau, mỗi nút con thường chỉ xuất hiện dưới một nút cha.

Đồ thị tổng quát không có ràng buộc đó:

- Một nút có thể có nhiều nút đi vào.
- Một nút có thể trỏ tới chính nó.
- Có thể đi theo cạnh rồi quay lại nút đã gặp.
- Nhiều gốc có thể cùng tham chiếu một vùng đồ thị.

Ví dụ:

~~~text
A ----> B
|       |
|       v
+-----> C
        |
        +----> A
~~~

Trong hình, A trỏ tới B và C; B cũng trỏ tới C; C trỏ ngược về A. Đây là đồ thị có chu trình và nút C được dùng chung bởi hai đường đi.

### 2.1. Cấu trúc trong bộ nhớ

Một mô hình đối tượng đơn giản:

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.edges = []
~~~

Mỗi phần tử trong edges sẽ tham chiếu tới một đối tượng Node khác. Ta có thể xem value là dữ liệu nghiệp vụ, còn chính đối tượng Node là một thực thể có danh tính riêng.

### 2.2. Giá trị bằng nhau không có nghĩa là cùng một nút

Hai đối tượng có thể chứa cùng giá trị nhưng vẫn là hai nút khác nhau:

~~~python
x = Node("user-7")
y = Node("user-7")

assert x.value == y.value
assert x is not y
~~~

Nếu đồ thị có cả x và y, bộ tuần tự hóa phải gán hai ID khác nhau. Dùng value làm ID sẽ gộp nhầm hai nút và thay đổi cấu trúc đồ thị.

Ngược lại, nếu hai cạnh cùng trỏ tới x, cả hai phải trỏ tới cùng một ID. Khi giải mã, cả hai cạnh phải tham chiếu tới cùng một đối tượng Node.

## 3. Danh tính đối tượng và ID tuần tự hóa

**Danh tính (identity)** trả lời câu hỏi “đây có phải chính đối tượng đó không?”. Trong Python, toán tử is kiểm tra danh tính:

~~~python
a = Node("A")
b = Node("B")

a.edges.append(b)

assert a.edges[0] is b
~~~

Giá trị b.value có thể được sao chép sang một đối tượng mới, nhưng điều đó không làm đối tượng mới trở thành chính b.

### 3.1. ID là tên tham chiếu trong tài liệu

Khi tuần tự hóa, ta cấp một ID duy nhất cho mỗi đối tượng nút được đưa vào tài liệu:

~~~text
Đối tượng trong bộ nhớ        ID trong tài liệu

object A -------------------> "n0"
object B -------------------> "n1"
object C -------------------> "n2"
~~~

ID này được dùng ở hai nơi:

- Trường id của bản ghi nút để định nghĩa nút.
- Trường to của cạnh để tham chiếu tới nút đích.

Ví dụ, cạnh từ n0 tới n2 được lưu là {"to": "n2"}. Không cần lồng toàn bộ bản ghi của n2 vào bản ghi n0.

### 3.2. ID nội bộ và ID ổn định lâu dài

Một bộ tuần tự hóa có thể tự sinh ID như n0, n1, n2 theo thứ tự duyệt. Các ID này chỉ cần duy nhất trong một tài liệu.

Không nên ghi trực tiếp kết quả id(object) của Python vào tệp như ID lâu dài. Giá trị đó chỉ có ý nghĩa trong tiến trình hiện tại và không được thiết kế để ổn định qua lần chạy khác.

Nếu ứng dụng cần nhận diện cùng một thực thể qua nhiều lần lưu, hãy dùng khóa nghiệp vụ ổn định như UUID hoặc database primary key. ID tuần tự hóa tạm thời và ID nghiệp vụ có thể là hai trường riêng.

## 4. Vì sao lồng đối tượng đệ quy bị lỗi với chu trình?

Một cách ngây thơ là chuyển mỗi nút thành object chứa toàn bộ các nút kề:

~~~python
def naive_encode(node):
    return {
        "value": node.value,
        "edges": [naive_encode(target) for target in node.edges],
    }
~~~

Với A → B → A:

~~~text
naive_encode(A)
  -> naive_encode(B)
       -> naive_encode(A)
            -> naive_encode(B)
                 -> ...
~~~

Thuật toán không có điểm dừng vì cứ quay lại các đối tượng đã gặp.

Ngay cả khi đồ thị không có chu trình, lồng đệ quy vẫn có thể sao chép một nút dùng chung nhiều lần:

~~~text
      A       B
       \     /
        \   /
          C
~~~

Nếu serialize C riêng trong A và B, tài liệu sẽ chứa hai bản ghi C. Khi deserialize, hai bản ghi tạo hai đối tượng khác nhau. Đồ thị sau khôi phục không còn shared reference.

### 4.1. Một tập visited là cần thiết nhưng phải kết hợp với ID

Tập đã thăm ngăn duyệt một nút nhiều lần. Tuy nhiên, chỉ đánh dấu visited rồi bỏ qua lần gặp lại chưa đủ để tái tạo cạnh. Ta phải lưu ID của nút đã thăm để các cạnh sau có thể tham chiếu tới ID đó.

Quy tắc:

1. Khi gặp một đối tượng mới, cấp ID và tạo bản ghi nút.
2. Khi gặp lại đối tượng đã có ID, dùng lại ID cũ.
3. Mỗi cạnh luôn được ghi thành một tham chiếu tới ID đích.

## 5. Định dạng tuần tự hóa: bảng nút và bảng tham chiếu

Một định dạng đơn giản có thể gồm ba trường:

- version: phiên bản schema.
- roots: danh sách ID của các nút gốc.
- nodes: danh sách bản ghi nút; mỗi bản ghi có ID, giá trị và các cạnh.

Ví dụ:

~~~json
{
  "version": 1,
  "roots": ["n0"],
  "nodes": [
    {
      "id": "n0",
      "value": "A",
      "edges": [{"to": "n1"}, {"to": "n2"}]
    },
    {
      "id": "n1",
      "value": "B",
      "edges": [{"to": "n2"}]
    },
    {
      "id": "n2",
      "value": "C",
      "edges": [{"to": "n0"}]
    }
  ]
}
~~~

Tài liệu này định nghĩa:

- A là n0.
- B là n1.
- C là n2.
- A trỏ tới B và C.
- B cũng trỏ tới C.
- C trỏ về A.

Tham chiếu n2 xuất hiện trong hai cạnh khác nhau nhưng chỉ có một bản ghi nút n2. Đó là cách bảo toàn danh tính của C.

### 5.1. Vì sao cần trường roots?

Trong một số bài toán, đồ thị có nhiều nút bắt đầu hoặc nhiều thành phần rời nhau. Trường roots xác định những đối tượng nào là entry point của tài liệu.

Nếu chỉ serialize một gốc, roots có thể chứa một ID. Nếu có nhiều gốc, danh sách có thể chứa nhiều ID. Danh sách cũng có thể lặp ID nếu hai vị trí gốc ban đầu cùng tham chiếu một đối tượng và cần bảo toàn điều đó.

Không phải nút nào cũng cần reachable từ một root trong mọi mô hình. Nếu muốn lưu cả một tập nút rời rạc, có thể đưa tất cả các nút đó vào roots hoặc định nghĩa thêm trường liệt kê entry points theo hợp đồng ứng dụng.

### 5.2. Cạnh có metadata

Một cạnh có thể lưu thêm trọng số, nhãn hoặc ID cạnh:

~~~json
{
  "to": "n2",
  "label": "depends-on",
  "weight": 3.5,
  "edge_id": "e17"
}
~~~

Danh sách cạnh vẫn là một mảng. Vì vậy, hai cạnh song song cùng đi tới n2 vẫn có thể được lưu thành hai phần tử riêng, kể cả khi metadata giống nhau.

## 6. Quy trình serialize: duyệt và cấp ID một lần

Để serialize đồ thị có chu trình, ta dùng một map từ **danh tính đối tượng** sang ID tài liệu:

\[
id\_by\_identity[id(node)] = node\_id.
\]

Trong Python, id(node) chỉ được dùng làm khóa tạm trong lúc duyệt. Tài liệu cuối cùng lưu chuỗi ID do bộ tuần tự hóa tự tạo.

### 6.1. Thuật toán

1. Nhận danh sách roots.
2. Khởi tạo stack chứa các root.
3. Lấy một nút khỏi stack.
4. Nếu danh tính nút đã có trong map, không cấp ID mới.
5. Nếu chưa có, cấp ID mới, lưu nút vào danh sách đã phát hiện.
6. Đưa các nút đích của cạnh vào stack nếu chưa phát hiện.
7. Sau khi khám phá xong, tạo bản ghi cho mỗi nút và chuyển từng cạnh thành ID đích.

~~~text
        roots
          |
          v
       stack
          |
          v
  Đã có ID cho nút này?
       /       \
     Có         Không
     |            |
     |         Cấp ID
     |         Lưu nút
     |         Đưa hàng xóm vào stack
     \            /
       Tiếp tục cho tới stack rỗng
                |
                v
       Ghi node records và edge references
~~~

### 6.2. Vì sao không dừng ở lần gặp lại?

Khi một nút đã có ID, ta không cần khám phá nó lần nữa. Nhưng cạnh đang xét vẫn phải được ghi vào bản ghi của nút nguồn với ID đích cũ. Nhờ vậy:

- Chu trình trỏ về ID đã có.
- Shared reference dùng chung ID.
- Self-loop tham chiếu tới ID của chính nút nguồn.

## 7. Cài đặt mô hình Node và serializer bằng Python

Ví dụ sử dụng danh sách cạnh. Mỗi phần tử là tuple (target, label, weight). Nếu không cần nhãn hoặc trọng số, có thể dùng None.

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.edges = []


def add_edge(source, target, label=None, weight=None):
    source.edges.append((target, label, weight))


def serialize_graph(roots):
    roots = list(roots)
    id_by_identity = {}
    ordered_nodes = []
    stack = list(reversed(roots))

    # Khám phá mỗi đối tượng đúng một lần.
    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in id_by_identity:
            continue

        node_id = f"n{len(ordered_nodes)}"
        id_by_identity[identity] = node_id
        ordered_nodes.append(node)

        # Đảo khi push để thứ tự pop gần với thứ tự edges ban đầu.
        for target, _label, _weight in reversed(node.edges):
            if id(target) not in id_by_identity:
                stack.append(target)

    # Khi đã khám phá xong, mọi đích cạnh đều có ID.
    records = []
    for node in ordered_nodes:
        records.append({
            "id": id_by_identity[id(node)],
            "value": node.value,
            "edges": [
                {
                    "to": id_by_identity[id(target)],
                    "label": label,
                    "weight": weight,
                }
                for target, label, weight in node.edges
            ],
        })

    return {
        "version": 1,
        "roots": [id_by_identity[id(root)] for root in roots],
        "nodes": records,
    }
~~~

Hàm nhận một iterable roots và trả về dictionary chỉ chứa giá trị có thể đưa tiếp vào JSON, với điều kiện value, label và weight là dữ liệu JSON-compatible.

### 7.1. Đồ thị được serialize chỉ gồm vùng reachable

Thuật toán bắt đầu từ roots, nên nó chỉ ghi các nút có thể đi tới bằng cách lần theo cạnh từ ít nhất một root. Một đối tượng nằm ngoài vùng reachable sẽ không được đưa vào tài liệu.

Nếu ứng dụng cần lưu mọi nút trong một graph registry, hãy truyền toàn bộ các nút registry như roots hoặc thiết kế đầu vào chứa rõ tập nút cần serialize. Không nên âm thầm kỳ vọng serializer tìm được các đối tượng không có đường đi từ roots.

## 8. Giải tuần tự hóa: tạo nút trước, nối cạnh sau

Đây là bước quyết định để khôi phục chu trình. Nếu đọc một bản ghi rồi lập tức đệ quy tạo các nút đích, ta lại gặp vấn đề quay vòng khi một cạnh trỏ về nút đang tạo.

Thay vào đó, dùng **hai lượt**:

**Lượt 1 — tạo mọi đối tượng nút**

- Đọc từng bản ghi.
- Tạo một Node mới từ value.
- Lưu vào map nodes theo ID.

**Lượt 2 — nối các cạnh**

- Đọc lại từng bản ghi.
- Tìm đối tượng nguồn trong map.
- Với mỗi cạnh, tra ID đích trong map.
- Thêm tham chiếu trực tiếp tới đối tượng đích vào danh sách cạnh nguồn.

~~~text
Tài liệu:
n0 -> n1
n0 -> n2
n1 -> n2
n2 -> n0

Lượt 1: cấp phát
nodes["n0"] = Node("A")
nodes["n1"] = Node("B")
nodes["n2"] = Node("C")

Lượt 2: nối tham chiếu
A -> B, C
B -> C
C -> A
~~~

Khi bắt đầu lượt 2, cả A, B và C đã tồn tại. Do đó, cạnh C → A chỉ cần tra nodes["n0"]; không cần tạo lại A hoặc gọi đệ quy.

### 8.1. Cài đặt deserializer

~~~python
def deserialize_graph(document):
    if not isinstance(document, dict):
        raise ValueError("graph document phải là object")
    if document.get("version") != 1:
        raise ValueError("phiên bản graph format không được hỗ trợ")

    records = document.get("nodes")
    root_ids = document.get("roots")
    if not isinstance(records, list) or not isinstance(root_ids, list):
        raise ValueError("nodes và roots phải là danh sách")

    nodes = {}

    # Lượt 1: tạo đúng một đối tượng cho mỗi ID.
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("node record phải là object")
        node_id = record.get("id")
        if not isinstance(node_id, str) or node_id in nodes:
            raise ValueError("node ID không hợp lệ hoặc bị trùng")
        if "value" not in record or not isinstance(record.get("edges"), list):
            raise ValueError("node record thiếu value hoặc edges không hợp lệ")
        nodes[node_id] = Node(record["value"])

    # Lượt 2: nối cạnh bằng cách tra ID đã cấp phát.
    for record in records:
        source = nodes[record["id"]]
        for edge in record["edges"]:
            if not isinstance(edge, dict):
                raise ValueError("edge record phải là object")
            target_id = edge.get("to")
            if not isinstance(target_id, str) or target_id not in nodes:
                raise ValueError(f"tham chiếu tới node không tồn tại: {target_id}")

            target = nodes[target_id]
            source.edges.append((
                target,
                edge.get("label"),
                edge.get("weight"),
            ))

    # Khôi phục đúng thứ tự và cả ID lặp trong danh sách roots.
    roots = []
    for root_id in root_ids:
        if not isinstance(root_id, str) or root_id not in nodes:
            raise ValueError(f"root ID không tồn tại: {root_id}")
        roots.append(nodes[root_id])

    return roots
~~~

Mỗi ID chỉ tạo đúng một đối tượng trong map nodes. Mọi cạnh và root cùng tra về map này, nên mọi tham chiếu tới cùng ID đều nhận lại cùng một object.

### 8.2. Vì sao phải kiểm tra ID trùng và tham chiếu thiếu?

Nếu hai bản ghi cùng dùng ID n0, map có thể ghi đè một nút bằng nút khác. Nếu cạnh tham chiếu tới ID không có trong bảng nodes, đồ thị khôi phục sẽ có cạnh treo. Vì vậy, deserializer nên từ chối tài liệu sai schema thay vì tự đoán.

## 9. Ví dụ hoàn chỉnh: chu trình, shared reference và self-loop

Ta tạo ba nút:

- A trỏ tới B và C.
- B trỏ tới C.
- C trỏ về A và tự trỏ tới chính C.

Các cạnh:

~~~text
A -> B
A -> C
B -> C
C -> A
C -> C   (self-loop)
~~~

Mô hình Python:

~~~python
a = Node("A")
b = Node("B")
c = Node("C")

add_edge(a, b, label="a-b", weight=5)
add_edge(a, c, label="a-c", weight=2)
add_edge(b, c, label="b-c", weight=3)
add_edge(c, a, label="c-a", weight=4)
add_edge(c, c, label="self", weight=0)

document = serialize_graph([a, b, a])
~~~

Danh sách roots có A hai lần. Đây là chủ ý để kiểm tra hai vị trí root cùng giữ một tham chiếu đối tượng.

### 9.1. Chuyển sang JSON và khôi phục

~~~python
import json


encoded = json.dumps(document, ensure_ascii=False, allow_nan=False)
decoded_document = json.loads(encoded)
restored_roots = deserialize_graph(decoded_document)

restored_a = restored_roots[0]
restored_b = restored_roots[1]
restored_a_again = restored_roots[2]
restored_c = restored_a.edges[1][0]
~~~

### 9.2. Kiểm tra danh tính, không chỉ kiểm tra giá trị

~~~python
# Hai vị trí root ban đầu cùng trỏ tới A.
assert restored_a is restored_a_again

# A -> B và root thứ hai đều trỏ tới cùng B.
assert restored_a.edges[0][0] is restored_b

# A -> C và B -> C cùng trỏ tới một object C.
assert restored_a.edges[1][0] is restored_c
assert restored_b.edges[0][0] is restored_c

# C -> A khôi phục chu trình.
assert restored_c.edges[0][0] is restored_a

# C -> C khôi phục self-loop.
assert restored_c.edges[1][0] is restored_c
~~~

Nếu chỉ kiểm tra value, một bản sao C khác có cùng value "C" cũng có thể vượt qua test. Phép so sánh danh tính bằng toán tử is chứng minh hai cạnh thật sự tham chiếu cùng một đối tượng.

## 10. Những cấu trúc được bảo toàn

Với định dạng node table và ID reference, ta có thể bảo toàn:

| Đặc điểm ban đầu | Cách thể hiện | Điều cần kiểm tra sau decode |
| --- | --- | --- |
| Chu trình A → B → A | Cạnh chứa ID của nút đã có | Lần theo cạnh quay về đúng object ban đầu |
| Self-loop A → A | Cạnh có to bằng ID của A | target is source |
| Shared reference A → C, B → C | Hai cạnh cùng có to = ID C | Hai target là cùng object |
| Hai nút cùng value | Hai bản ghi có hai ID | Hai object khác nhau dù value bằng nhau |
| Nhiều roots | Danh sách ID roots | Thứ tự và tham chiếu lặp được giữ |
| Cạnh song song | Nhiều phần tử trong mảng edges | Số lượng và thứ tự cạnh được giữ |
| Trọng số/nhãn cạnh | Metadata trong từng edge record | Giá trị metadata không bị gắn nhầm cạnh |

### 10.1. Cạnh song song và thứ tự cạnh

Nếu A có hai cạnh khác nhau cùng trỏ tới B:

~~~json
{
  "id": "n0",
  "value": "A",
  "edges": [
    {"to": "n1", "label": "primary"},
    {"to": "n1", "label": "backup"}
  ]
}
~~~

Không gộp hai mục chỉ vì chúng có cùng ID đích. Chúng có thể mang ý nghĩa khác nhau, và adjacency list ban đầu có thể phụ thuộc vào thứ tự cạnh.

### 10.2. Đồ thị vô hướng

Nếu mô hình trong bộ nhớ lưu mỗi cạnh vô hướng bằng hai tham chiếu đối xứng, ví dụ A có cạnh tới B và B có cạnh tới A, serializer ghi cả hai mục đó. Deserializer khôi phục đúng hai mục.

Định dạng này không tự suy luận một cạnh vô hướng từ một tham chiếu. Nếu ứng dụng lưu cạnh vô hướng chỉ một lần trong edge table, hãy định nghĩa schema riêng và tạo hai chiều theo quy tắc của ứng dụng khi giải mã.

## 11. Danh tính khác với giá trị và khóa nghiệp vụ

Ba khái niệm cần tách biệt:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Giá trị | Nút chứa dữ liệu gì? | name = "Lan" |
| Danh tính đối tượng | Hai tham chiếu có trỏ tới cùng object không? | object A is object B |
| Khóa nghiệp vụ | Hệ thống nhận diện thực thể nào qua nhiều lần lưu? | user_id = "u-104" |

Hai nút có thể có cùng value nhưng khác identity. Hai đối tượng có thể được giải mã ở hai thời điểm khác nhau nhưng cùng mang khóa nghiệp vụ. ID tuần tự hóa chỉ cần phân biệt nút trong một tài liệu, trừ khi schema quy định dùng khóa nghiệp vụ ổn định.

### 11.1. Không dùng giá trị làm ID mặc định

Ví dụ:

~~~python
first = Node({"name": "Lan"})
second = Node({"name": "Lan"})
~~~

Hai nút có value bằng nhau nhưng có thể đại diện hai người khác nhau hoặc hai bản ghi khác nhau. Nếu lấy JSON của value làm ID, chúng có thể bị gộp nhầm.

### 11.2. Khi nào dùng ID nghiệp vụ?

Nếu đồ thị biểu diễn thực thể trong hệ thống, có thể dùng UUID hoặc primary key làm ID nút. Điều kiện là ID đó duy nhất trong phạm vi tài liệu và không xung đột.

Nếu cùng một thực thể có thể xuất hiện nhiều lần trong đồ thị nhưng phải là một nút, ID nghiệp vụ là lựa chọn tốt. Nếu một thực thể có nhiều phiên bản/nút theo ngữ cảnh, hãy tạo ID node riêng và lưu business key trong value hoặc metadata.

## 12. Cạnh có hướng, vô hướng và trọng số

Serializer không cần hiểu ý nghĩa toán học của cạnh để bảo toàn nó. Nó cần ghi lại chính xác danh sách tham chiếu và metadata của từng cạnh.

- Đồ thị có hướng: mỗi edge record là một cung từ nút nguồn tới ID đích.
- Đồ thị vô hướng lưu đối xứng: mỗi phía có một edge record tương ứng.
- Đồ thị có trọng số: weight được ghi trong edge record.
- Multigraph: giữ nhiều edge record, kể cả khi trùng target.

Nếu dùng schema tổng quát, có thể thêm các trường như edge_id, label, weight, direction hoặc metadata. Ví dụ Python ở bài này giữ label và weight; nếu thêm edge_id, cần bổ sung trường đó vào mô hình cạnh, serializer và deserializer. Hãy phiên bản hóa schema khi thay đổi hợp đồng dữ liệu.

## 13. Độ phức tạp của serialization và deserialization

Gọi:

- V_r: số nút reachable từ danh sách roots.
- M_r: tổng số mục cạnh được lưu trong các nút reachable.
- P: tổng kích thước payload của value và metadata.

### 13.1. Serialization

Trong lúc khám phá:

- Mỗi nút được cấp ID một lần: O(V_r) kỳ vọng cho map identity.
- Mỗi mục cạnh được xét để tìm đích: O(M_r).
- Tạo các bản ghi và tham chiếu cạnh: O(V_r + M_r + P).

Tổng thời gian:

\[
O(V_r+M_r+P).
\]

Bộ nhớ phụ cho identity map, stack và danh sách nút:

\[
O(V_r+M_r)
\]

Trong cận trên này, stack có thể giữ O(M_r) tham chiếu khi nhiều cạnh cùng đẩy một nút chưa được xử lý. Tài liệu kết quả cần thêm O(V_r+M_r+P) bộ nhớ để chứa node records, edge records và payload.

### 13.2. Deserialization

Lượt 1 tạo V_r nút: O(V_r). Lượt 2 xử lý M_r tham chiếu cạnh: O(M_r) kỳ vọng cho tra cứu dictionary.

Tổng thời gian:

\[
O(V_r+M_r+P).
\]

Bộ nhớ đồ thị khôi phục, tính cả payload:

\[
O(V_r+M_r+P).
\]

Chi phí mã hóa JSON thành bytes/text phụ thuộc tổng kích thước tài liệu, thường tuyến tính theo kích thước đầu ra.

### 13.3. Đồ thị vô hướng và số mục cạnh

Nếu một cạnh vô hướng được lưu ở hai đầu trong adjacency list, M_r thường bằng 2E_r (không tính quy ước đặc biệt của self-loop). Khi đó O(V_r+M_r) tương đương O(V_r+E_r), bỏ qua hệ số hằng.

Để tránh nhầm lẫn, phân tích serializer nên dùng M là số **tham chiếu cạnh thực sự được ghi**, không mặc định M luôn bằng số cạnh logic E.

## 14. ID sinh tự động và tính xác định của tài liệu

Trong ví dụ, ID được cấp theo thứ tự nút được lấy khỏi stack. Điều này đủ để tham chiếu duy nhất trong một lần serialize.

Tuy nhiên, nếu thứ tự roots hoặc thứ tự edges thay đổi, thứ tự khám phá có thể thay đổi và ID n0, n1, n2 có thể gắn với các nút khác nhau. Cấu trúc đồ thị vẫn tương đương nhưng văn bản JSON có thể khác.

### 14.1. Khi cần output ổn định

Một số tình huống cần tài liệu giống nhau qua nhiều lần chạy:

- Tạo hash hoặc chữ ký số trên tài liệu.
- So sánh snapshot trong version control.
- Cache theo nội dung.
- Đồng bộ dữ liệu giữa các hệ thống.

Có thể cải thiện tính xác định bằng cách:

1. Dùng thứ tự roots cố định.
2. Dùng thứ tự edges ổn định hoặc sort theo khóa xác định.
3. Dùng ID nghiệp vụ/UUID đã lưu sẵn nếu cần ổn định qua lần chạy.
4. Chuẩn hóa cách mã hóa payload và thứ tự trường JSON theo quy ước.

Không sort cạnh một cách tùy tiện nếu thứ tự cạnh là một phần ngữ nghĩa của ứng dụng. Khi đó, hãy giữ thứ tự gốc và bảo đảm nguồn tạo đồ thị cung cấp thứ tự xác định.

### 14.2. ID ổn định không thay thế identity map

Nếu hai đối tượng khác nhau có cùng business key do dữ liệu lỗi, serializer phải phát hiện xung đột hoặc dùng ID node riêng. Không được âm thầm gộp chúng chỉ vì ID nghiệp vụ giống nhau.

Identity map trả lời “đối tượng Python nào đã được gặp?”. ID tài liệu trả lời “bản ghi nào đại diện cho đối tượng đó?”. Hai lớp này có liên hệ nhưng không nhất thiết là một.

## 15. Phạm vi bảo toàn: node, edge và payload

Schema ở bài này bảo toàn danh tính của **đối tượng Node** và các tham chiếu trong edges. Trường value được giả định là dữ liệu có thể tuần tự hóa độc lập.

Ví dụ value là chuỗi, số, boolean, null, list hoặc dictionary JSON-compatible thì có thể đưa trực tiếp vào JSON.

Nếu value chứa một object có tham chiếu vòng hoặc value của hai nút cùng trỏ tới một object dùng chung, schema đơn giản này chưa bảo toàn identity bên trong value. Khi cần, phải mở rộng định dạng để mọi object cần bảo toàn danh tính cũng có ID và reference riêng.

### 15.1. Cạnh là đối tượng riêng

Trong mô hình tuple (target, label, weight), danh tính cạnh không được bảo toàn như danh tính nút. Ta bảo toàn số lượng, thứ tự và metadata của từng mục cạnh.

Nếu cạnh có trạng thái riêng hoặc nhiều đối tượng cùng tham chiếu một Edge object, hãy tạo bảng edge records với edge_id riêng:

~~~json
{
  "edges": [
    {"id": "e0", "from": "n0", "to": "n1", "weight": 5}
  ]
}
~~~

Khi đó có thể bảo toàn identity của cả cạnh bằng quy trình hai lượt tương tự.

## 16. Kiểm tra và xác thực tài liệu đầu vào

Deserialization thường đọc dữ liệu từ tệp hoặc mạng. Không nên giả định tài liệu luôn đúng. Ít nhất cần xác thực:

1. Version có được hỗ trợ không?
2. nodes có phải danh sách bản ghi hợp lệ không?
3. Mỗi node ID có đúng kiểu và duy nhất không?
4. Mỗi bản ghi có value và edges theo schema không?
5. Mỗi edge có ID đích tồn tại không?
6. Mỗi root ID có tồn tại không?
7. Metadata cạnh và payload có đúng kiểu ứng dụng yêu cầu không?
8. Số lượng nút, cạnh và kích thước payload có nằm trong giới hạn không?

### 16.1. Phân biệt ID chưa khai báo với giá trị null

Nếu ID đích không tồn tại, đó là lỗi tham chiếu. Không được tự tạo một nút rỗng hoặc thay bằng None vì như vậy sẽ che giấu dữ liệu hỏng và thay đổi đồ thị.

### 16.2. Phiên bản schema

Trường version giúp ứng dụng thay đổi cấu trúc về sau. Ví dụ version 2 có thể thêm thuộc tính node, edge ID hoặc kiểu dữ liệu payload. Deserializer nên có nhánh xử lý theo version hoặc từ chối version chưa hỗ trợ.

Không nên thay đổi ý nghĩa của một trường hiện có mà vẫn giữ nguyên version; điều đó có thể khiến các chương trình cũ diễn giải sai dữ liệu.

## 17. JSON, pickle và ranh giới tin cậy

JSON là định dạng văn bản phổ biến, dễ kiểm tra và không tự khôi phục object tùy ý. Schema ID/reference làm cho cấu trúc đồ thị rõ ràng và có thể được xử lý bởi nhiều ngôn ngữ.

Python pickle có thể lưu nhiều cấu trúc object phức tạp, nhưng **không nên unpickle dữ liệu không đáng tin cậy**: quá trình unpickle có thể thực thi hành vi tùy ý. Với dữ liệu trao đổi giữa dịch vụ hoặc tải từ bên ngoài, định dạng tường minh như JSON cùng validation thường dễ kiểm soát hơn.

JSON cũng không tự bảo đảm an toàn. Hệ thống vẫn cần giới hạn kích thước đầu vào, độ sâu/nút/cạnh, xác thực payload và xử lý lỗi parse để tránh tiêu thụ tài nguyên quá mức.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Lồng nút đệ quy mà không có ID | Chu trình gây đệ quy vô hạn | Dùng node table và edge references |
| Chỉ có visited set, không có ID map | Không biết cạnh phải trỏ tới bản ghi nào | Lưu identity → node ID |
| Dùng value làm ID | Gộp các nút khác nhau có cùng giá trị | Cấp ID theo identity |
| Dùng Python id(object) làm ID lâu dài | ID không ổn định qua tiến trình | Sinh ID tài liệu hoặc dùng khóa nghiệp vụ |
| Cấp một ID mới mỗi lần gặp cạnh | Shared reference bị nhân bản | Cấp ID một lần cho mỗi object |
| Bỏ cạnh khi đích đã visited | Mất chu trình hoặc cạnh dùng chung | Vẫn ghi edge reference bằng ID cũ |
| Deserialize và nối cạnh ngay trong một lượt | Tham chiếu tiến/chu trình chưa có object đích | Hai lượt: allocate rồi connect |
| Không kiểm tra ID trùng | Bản ghi ghi đè nhau | Từ chối ID trùng |
| Không kiểm tra target ID | Tạo cạnh treo hoặc lỗi khó hiểu | Xác thực mọi tham chiếu |
| Chỉ lưu một root khi có nhiều entry points | Mất gốc khác hoặc thành phần rời | Lưu danh sách roots |
| Gộp cạnh song song | Mất cạnh hoặc metadata riêng | Giữ từng edge record |
| Không giữ thứ tự edges khi thứ tự có ý nghĩa | Thay đổi hành vi ứng dụng | Ghi và khôi phục đúng thứ tự |
| Nghĩ node value JSON-compatible là đủ cho mọi object | Identity trong payload vẫn có thể mất | Mở rộng schema cho payload cần identity |
| Không version hóa schema | Khó tương thích dữ liệu cũ | Có trường version và quy tắc migration |

## 19. Bộ kiểm thử round-trip

Một bộ kiểm thử tốt không chỉ so sánh JSON hoặc value. Nó cần xác nhận các quan hệ identity quan trọng:

1. Chu trình quay về đúng nút gốc.
2. Self-loop trỏ tới chính object nguồn.
3. Hai cạnh dùng chung đích vẫn trỏ tới cùng object.
4. Hai nút cùng value vẫn là hai object khác nhau.
5. Thứ tự và số lượng cạnh được giữ.
6. Nhiều roots và root lặp được giữ.
7. Tham chiếu tới ID thiếu bị từ chối.
8. ID trùng bị từ chối.

Ví dụ test riêng cho hai nút có cùng value:

~~~python
left = Node("same")
right = Node("same")
root = Node("root")

add_edge(root, left, label="left")
add_edge(root, right, label="right")

restored_root = deserialize_graph(
    serialize_graph([root])
)[0]

restored_left = restored_root.edges[0][0]
restored_right = restored_root.edges[1][0]

assert restored_left.value == restored_right.value
assert restored_left is not restored_right
~~~

### 19.1. Test tài liệu lỗi

~~~python
bad_document = {
    "version": 1,
    "roots": ["n0"],
    "nodes": [
        {
            "id": "n0",
            "value": "A",
            "edges": [{"to": "missing"}],
        }
    ],
}

try:
    deserialize_graph(bad_document)
except ValueError:
    pass
else:
    raise AssertionError("phải từ chối tham chiếu không tồn tại")
~~~

Trong dự án thực tế, nên dùng framework test và kiểm tra cụ thể loại lỗi, thay vì chỉ bắt mọi ValueError.

## 20. Mini project: lưu và khôi phục sơ đồ dịch vụ

**Bối cảnh:** Một hệ thống microservice có các service gọi lẫn nhau. A gọi B và C; B gọi C; C gọi ngược A để gửi callback. Hai service A và B cùng tham chiếu tới một đối tượng cấu hình C. Một service có thể có self-loop khi tự gọi endpoint nội bộ.

### 20.1. Yêu cầu

- Mô hình hóa mỗi service bằng một Node.
- Mỗi cạnh lưu nhãn endpoint và timeout hoặc weight.
- Serialize từ một hoặc nhiều root.
- Ghi ra JSON có version, roots và nodes.
- Deserialize thành object graph mới.
- Bảo toàn chu trình, self-loop, shared references và cạnh song song.
- Từ chối ID trùng, root không tồn tại và edge target không tồn tại.

### 20.2. Bất biến

- Một object Node chỉ có một ID trong tài liệu.
- Mọi edge target đều tham chiếu tới ID đã được khai báo.
- Mỗi ID trong nodes tạo đúng một object khi giải mã.
- Mọi edge trỏ tới cùng ID phải cùng trỏ tới một object.
- Thứ tự cạnh và metadata của cạnh được giữ.
- Danh sách roots giữ thứ tự và phần tử lặp.

### 20.3. Dữ liệu thử

~~~text
roots = [A, B, A]

A -> B  label="http"
A -> C  label="config"
B -> C  label="config"
C -> A  label="callback"
C -> C  label="health-check"
~~~

Sau round-trip, cần xác nhận:

- roots[0] is roots[2].
- roots[1] is roots[0].edges[0].target.
- A -> C và B -> C có cùng target object.
- C -> A quay về đúng A.
- C -> C là self-loop.

### 20.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi tài liệu JSON có schema rõ, thuật toán dùng hai lượt, không đệ quy theo cạnh, bảo toàn tất cả tham chiếu, từ chối dữ liệu lỗi và có test dùng identity comparison.

## 21. Bài tập tự luyện và gợi ý

### Bài 1 — Chu trình

Đồ thị có A → B và B → A. Vì sao serializer đệ quy lồng object không có điểm dừng?

**Gợi ý:** Khi encode A lại gặp B rồi quay về A; nếu không nhận diện object đã gặp, lời gọi tiếp tục vô hạn.

### Bài 2 — Shared reference

A và B cùng trỏ tới C. Nếu serialize C thành hai bản sao lồng nhau, lỗi gì xuất hiện sau deserialize?

**Gợi ý:** Hai bản sao thành hai object khác nhau; mất shared identity.

### Bài 3 — Giá trị trùng

Hai nút khác nhau đều có value = "X". Có thể dùng value làm node ID không?

**Gợi ý:** Không; sẽ gộp hai object khác identity.

### Bài 4 — Self-loop

Một nút A có cạnh A → A. Tài liệu tham chiếu nên ghi ID đích nào?

**Gợi ý:** Cùng ID của A.

### Bài 5 — ID map

Identity map có vai trò gì khi serialize?

**Gợi ý:** Ghi nhớ object đã gặp và ID đã cấp để dùng lại khi có tham chiếu tiếp theo.

### Bài 6 — Hai lượt deserialize

Vì sao cần tạo tất cả Node trước khi nối cạnh?

**Gợi ý:** Để mọi ID đích, kể cả nút được tham chiếu về phía trước hoặc tạo chu trình, đều đã có object trong map.

### Bài 7 — ID trùng

Nếu hai node records cùng ID n3, deserializer nên làm gì?

**Gợi ý:** Từ chối tài liệu; không ghi đè một object lên object kia.

### Bài 8 — Tham chiếu thiếu

Một cạnh có to = "n9" nhưng nodes không có n9. Vì sao không nên tự tạo Node rỗng?

**Gợi ý:** Đó là dữ liệu hỏng; tự tạo sẽ che giấu lỗi và thay đổi graph.

### Bài 9 — Nhiều roots

Vì sao schema có roots dạng danh sách thay vì chỉ một root ID?

**Gợi ý:** Đồ thị có thể có nhiều entry points hoặc nhiều thành phần cần lưu.

### Bài 10 — Root lặp

Nếu roots ban đầu là [A, B, A], điều gì cần đúng sau deserialize?

**Gợi ý:** roots[0] và roots[2] phải là cùng một object.

### Bài 11 — Cạnh song song

A có hai cạnh khác nhau cùng tới B với hai label khác nhau. Có thể gộp chúng thành một cạnh không?

**Gợi ý:** Không nếu cần bảo toàn số lượng và metadata cạnh.

### Bài 12 — Đồ thị vô hướng

Nếu adjacency list lưu cạnh vô hướng ở cả hai đầu, serializer có tự thêm chiều ngược không?

**Gợi ý:** Không; nó ghi đúng các mục cạnh hiện có. Muốn lưu một cạnh một lần thì schema phải định nghĩa quy tắc riêng.

### Bài 13 — ID Python

Vì sao không nên lưu id(object) vào JSON để dùng lại ở lần chạy sau?

**Gợi ý:** Giá trị đó chỉ có ý nghĩa trong tiến trình hiện tại, không phải ID bền vững.

### Bài 14 — ID nghiệp vụ

Khi nào nên dùng UUID hoặc primary key làm node ID?

**Gợi ý:** Khi cần nhận diện cùng thực thể qua nhiều lần lưu và ID đó duy nhất trong phạm vi dữ liệu.

### Bài 15 — Độ phức tạp

Một đồ thị reachable có V_r nút và M_r mục cạnh. Cận thời gian serialize là gì nếu map tra cứu trung bình O(1)?

**Gợi ý:** O(V_r + M_r + P), với P là kích thước payload cần encode.

### Bài 16 — Shared reference và visited

Vì sao chỉ bỏ qua nút đã visited mà không ghi edge reference là sai?

**Gợi ý:** Cạnh từ nút nguồn tới nút đã thăm sẽ biến mất; phải ghi lại ID cũ.

### Bài 17 — Payload phức tạp

Nếu value của Node chứa một object có tham chiếu vòng, schema hiện tại có bảo toàn identity bên trong value không?

**Gợi ý:** Không; schema chỉ bảo toàn Node và edge references. Cần mở rộng định dạng cho payload đó.

### Bài 18 — Tính xác định

Vì sao thứ tự roots và edges có thể làm thay đổi ID n0, n1 được sinh tự động?

**Gợi ý:** Chúng ảnh hưởng thứ tự khám phá. Muốn output ổn định, cần thứ tự đầu vào ổn định hoặc ID bền vững.

### Bài 19 — Version

Vì sao tài liệu cần trường version?

**Gợi ý:** Để deserializer biết schema nào đang đọc và xử lý tương thích hoặc từ chối version chưa hỗ trợ.

### Bài 20 — Round-trip

Hãy viết test chứng minh A → C và B → C vẫn trỏ tới cùng object sau serialize/deserialize.

**Gợi ý:** Lấy hai target sau khôi phục rồi assert target_a is target_b.

## 22. Checklist và tổng kết

Trước khi hoàn thiện bộ tuần tự hóa đồ thị, hãy kiểm:

1. **Identity:** ID được gán theo object identity hay theo một khóa có chủ đích?
2. **Uniqueness:** mỗi object có đúng một ID trong tài liệu?
3. **References:** cạnh lưu ID đích thay vì lồng object đệ quy?
4. **Visited:** nút đã gặp vẫn được tham chiếu bằng ID cũ?
5. **Cycles:** có test cạnh quay về nút đã gặp?
6. **Self-loop:** có test nút trỏ tới chính nó?
7. **Shared reference:** nhiều cạnh cùng đích có khôi phục cùng object?
8. **Equal values:** hai object khác nhau có bị gộp nhầm?
9. **Roots:** có giữ thứ tự, số lượng và ID lặp?
10. **Two-pass decode:** đã cấp phát toàn bộ nút trước khi nối cạnh?
11. **Validation:** ID trùng, target thiếu và root thiếu có bị từ chối?
12. **Edges:** thứ tự, cạnh song song và metadata có được giữ?
13. **Payload:** value có JSON-compatible và có identity nội bộ cần bảo toàn không?
14. **Version:** schema có phiên bản và quy tắc tương thích?
15. **Complexity:** đã phân tích theo số nút và số tham chiếu cạnh?
16. **Trust boundary:** dữ liệu đầu vào có giới hạn kích thước và được xác thực?

### Những điểm cần nhớ

- Đồ thị tổng quát có thể chứa chu trình, self-loop và shared references; không thể xem nó như cây lồng nhau.
- Giá trị bằng nhau không có nghĩa hai nút có cùng identity.
- Serializer cần identity map để cấp ID một lần cho mỗi object và ghi cạnh bằng ID tham chiếu.
- Deserializer cần hai lượt: tạo tất cả nút, sau đó nối cạnh.
- Dùng cùng một node map khi nối cạnh và khôi phục roots sẽ bảo toàn danh tính.
- Giữ từng edge record để không làm mất cạnh song song, thứ tự hoặc metadata.
- Độ phức tạp là O(V_r + M_r + P) với map tra cứu trung bình O(1).
- ID tự sinh chỉ ổn định trong một tài liệu; dùng ID nghiệp vụ khi cần nhận diện lâu dài.

**Kết luận:** Tuần tự hóa đồ thị có chu trình cần biểu diễn nút và tham chiếu thành hai phần riêng. Mỗi đối tượng nút được gán một ID duy nhất; các cạnh chỉ lưu ID đích. Khi giải mã, tạo toàn bộ đối tượng trước rồi nối các cạnh qua một map ID → object. Quy trình hai lượt này khôi phục được chu trình, self-loop, nhiều gốc và các tham chiếu dùng chung mà không nhân bản nhầm nút. Hãy kiểm tra bằng identity comparison, vì chỉ so sánh giá trị không chứng minh cấu trúc đối tượng đã được bảo toàn.

