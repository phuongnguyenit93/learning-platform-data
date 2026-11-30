# Đỉnh, cạnh, cung và lựa chọn định danh cho đối tượng

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Biểu diễn đồ thị

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa một đồ thị bằng tập đỉnh và tập cạnh/cung.
2. Phân biệt **đỉnh (vertex)**, **cạnh vô hướng (edge)** và **cung có hướng (arc)**.
3. Xác định khi nào thứ tự hai đầu mút có ý nghĩa.
4. Nhận biết khuyên (self-loop), cạnh song song và các biến thể của đồ thị.
5. Phân biệt danh tính (identity), nhãn hiển thị (label) và thuộc tính của đối tượng.
6. Chọn ID ổn định cho đỉnh và cạnh trong dữ liệu thực tế.
7. Mô hình hóa các đối tượng nghiệp vụ thành đỉnh và quan hệ giữa chúng thành cạnh/cung.
8. Cài đặt mô hình đồ thị cơ bản bằng Python và kiểm tra các bất biến của dữ liệu.

## 1. Đồ thị mô tả những đối tượng và quan hệ nào?

Một mạng lưới đường bộ có các thành phố và những con đường nối chúng. Một mạng xã hội có người dùng và quan hệ theo dõi. Một hệ thống phụ thuộc phần mềm có các gói và quan hệ “A cần B”. Những bài toán này có cùng cấu trúc:

- Có một tập **đối tượng** cần mô hình hóa.
- Có một tập **quan hệ** giữa các đối tượng.
- Ta muốn truy vấn, phân tích hoặc biến đổi các quan hệ đó.

**Đồ thị (graph)** là mô hình toán học gồm các đỉnh và các cạnh/cung nối các đỉnh.

Ký hiệu tổng quát:

~~~text
G = (V, E)
~~~

Trong đó:

- V (vertex set) là tập các đỉnh.
- E (edge set) là tập các cạnh hoặc cung, tùy loại đồ thị.

Ví dụ mạng đường bộ:

~~~text
V = {Hà Nội, Hải Phòng, Đà Nẵng, Huế}
E = {
    {Hà Nội, Hải Phòng},
    {Đà Nẵng, Huế}
}
~~~

Mỗi thành phố là một đỉnh. Mỗi con đường được mô hình hóa là một cạnh nối hai đỉnh.

Điểm quan trọng là đồ thị mô tả **quan hệ**, không chỉ là danh sách đối tượng. Nếu chỉ lưu danh sách thành phố mà không lưu quan hệ đường đi, ta chưa có mạng lưới đường bộ.

## 2. Đỉnh (vertex): đối tượng được đưa vào đồ thị

**Đỉnh** là một thực thể mà bài toán muốn xem xét như một nút trong mạng.

Ví dụ:

| Bài toán | Đỉnh đại diện cho |
| --- | --- |
| Mạng xã hội | Người dùng |
| Bản đồ | Giao lộ, thành phố hoặc địa điểm |
| Mạng máy tính | Router, switch hoặc máy chủ |
| Phụ thuộc phần mềm | Gói thư viện hoặc tác vụ |
| Quy trình công việc | Công đoạn hoặc trạng thái |
| Sinh học | Protein, gene hoặc chất chuyển hóa |

### 2.1. Một đỉnh nên đại diện cho một đơn vị có danh tính rõ

Giả sử hệ thống có hai người cùng tên “An”. Nếu dùng tên làm định danh, hai người có thể bị nhập nhầm thành một đỉnh.

~~~text
Người A: id = user-104, tên = An
Người B: id = user-287, tên = An
~~~

Đây là hai đỉnh khác nhau vì ID khác nhau, dù nhãn hiển thị giống nhau.

### 2.2. Đỉnh có thể mang thuộc tính

Ngoài ID, một đỉnh có thể có:

- Tên hiển thị.
- Loại đối tượng.
- Tọa độ địa lý.
- Trạng thái hoạt động.
- Thời điểm tạo.
- Metadata riêng của ứng dụng.

Ví dụ:

~~~python
vertex = {
    "id": "station-17",
    "label": "Ga trung tâm",
    "kind": "rail_station",
    "latitude": 10.776,
    "longitude": 106.701,
}
~~~

Các thuộc tính giúp mô tả đối tượng, còn id xác định đối tượng nào đang được tham chiếu.

## 3. Cạnh vô hướng (edge): quan hệ không có chiều

Trong đồ thị vô hướng, một cạnh nối hai đỉnh mà không gán chiều từ đầu này sang đầu kia.

~~~text
A ----- B
~~~

Ta viết cạnh giữa u và v là:

~~~text
{u, v}
~~~

Hai đầu mút có vai trò ngang nhau:

~~~text
{u, v} = {v, u}
~~~

Với đồ thị đơn vô hướng, tập cạnh có thể được xem là một tập các cặp đỉnh **không có thứ tự**:

~~~text
E ⊆ {{u, v} | u, v ∈ V và u != v}
~~~

Điều kiện u != v loại khuyên; nếu mô hình cho phép khuyên hoặc cạnh song song, cần mở rộng định nghĩa cạnh.

Ví dụ:

- Hai thành phố có đường hai chiều.
- Hai người là bạn của nhau theo quan hệ đối xứng.
- Hai thiết bị nối với nhau bằng một liên kết không định hướng.

Nếu A là bạn của B thì quan hệ cũng đồng thời thể hiện B là bạn của A. Vì vậy, một cạnh vô hướng là mô hình tự nhiên.

### 3.1. Đầu mút của cạnh

Hai đỉnh được nối bởi một cạnh gọi là **hai đầu mút (endpoints)**. Cạnh e = {u, v} liên thuộc với cả u và v.

Trong đồ thị đơn, cạnh nối hai đỉnh phân biệt và giữa một cặp đỉnh chỉ có tối đa một cạnh.

### 3.2. Bậc của đỉnh

Trong đồ thị vô hướng, **bậc (degree)** của đỉnh v là số cạnh liên thuộc với v. Nếu có khuyên tại v, khuyên được tính hai lần vào bậc theo quy ước đồ thị vô hướng.

Ví dụ:

~~~text
    A
   / \
  B---C
      |
      D
~~~

- deg(A) = 2.
- deg(B) = 2.
- deg(C) = 3.
- deg(D) = 1.

Định lý bắt tay:

~~~text
Σ deg(v) = 2|E|
~~~

Mỗi cạnh vô hướng đóng góp một đơn vị bậc cho mỗi đầu mút, nên tổng bậc bằng hai lần số cạnh (với khuyên đóng góp hai vào cùng một đỉnh).

## 4. Cung có hướng (arc): quan hệ có chiều

Trong đồ thị có hướng, quan hệ đi từ một đỉnh nguồn tới một đỉnh đích.

~~~text
A ----> B
~~~

Ta viết cung từ u đến v là:

~~~text
(u, v)
~~~

Thứ tự hai đầu mút có ý nghĩa:

~~~text
(u, v) != (v, u)
~~~

Với đồ thị đơn có hướng, tập cung là một tập các cặp **có thứ tự**:

~~~text
A ⊆ V × V
~~~

Nếu không cho phép khuyên thì loại các cặp (u, u). Nếu cho phép nhiều cung cùng chiều giữa một cặp đỉnh, cần lưu từng cung như một đối tượng riêng.

Ví dụ:

- A theo dõi B trên mạng xã hội không có nghĩa B theo dõi A.
- Công việc A phụ thuộc vào B không có nghĩa B phụ thuộc vào A.
- Một tuyến đường một chiều từ u đến v không tự động cho phép đi từ v về u.

### 4.1. Đỉnh nguồn và đỉnh đích

Với cung (u, v):

- u là **đỉnh nguồn (tail/source)**.
- v là **đỉnh đích (head/target)**.

Đối với đỉnh trong đồ thị có hướng:

- **Bậc vào (in-degree):** số cung đi vào đỉnh.
- **Bậc ra (out-degree):** số cung đi ra khỏi đỉnh.

Ví dụ:

~~~text
A ----> C <---- B
        |
        v
        D
~~~

- A có out-degree 1, in-degree 0.
- B có out-degree 1, in-degree 0.
- C có in-degree 2, out-degree 1.
- D có in-degree 1, out-degree 0.

Tổng bậc vào và tổng bậc ra đều bằng số cung:

~~~text
Σ indegree(v) = |E|
Σ outdegree(v) = |E|
~~~

### 4.2. Không thay cung bằng cạnh vô hướng

Nếu ứng dụng lưu cung A → B rồi truy vấn B → A, kết quả phải phụ thuộc vào việc có cung ngược hay không.

Nếu bỏ chiều, ta sẽ làm mất thông tin quan trọng. Trong đồ thị phụ thuộc, điều đó có thể đảo ngược thứ tự thực thi; trong mạng xã hội, có thể biến quan hệ theo dõi một chiều thành quan hệ bạn bè hai chiều.

## 5. Đồ thị vô hướng và có hướng: chọn theo ngữ nghĩa

| Câu hỏi về quan hệ | Mô hình phù hợp |
| --- | --- |
| Hai người có phải bạn của nhau không? | Cạnh vô hướng, nếu tình bạn được xác nhận hai chiều |
| A có theo dõi B không? | Cung có hướng A → B |
| Đường có cho phép đi lại hai chiều không? | Cạnh vô hướng |
| Tuyến đường chỉ cho phép đi từ A sang B? | Cung A → B |
| Gói A cần gói B trước khi chạy? | Cung phụ thuộc theo quy ước rõ ràng |
| Hai thiết bị có liên kết vật lý đối xứng? | Cạnh vô hướng |

Một quan hệ trong đời thực có thể cần nhiều đồ thị khác nhau tùy câu hỏi. Chẳng hạn, đường bộ có thể có một đồ thị vô hướng về kết nối vật lý và một đồ thị có hướng về chiều lưu thông.

## 6. Khuyên và cạnh song song

Không phải mọi đồ thị đều bị giới hạn ở một cạnh giữa hai đỉnh phân biệt.

### 6.1. Khuyên (self-loop)

Khuyên là cạnh/cung nối một đỉnh với chính nó:

~~~text
   ┌───┐
   v   |
   A --┘
~~~

Trong đồ thị có hướng, khuyên tại u là cung (u, u). Trong đồ thị vô hướng, khuyên là cạnh {u, u}.

Khuyên có thể mang ý nghĩa:

- Một trạng thái có thể chuyển về chính nó.
- Một máy chủ tự gửi sự kiện tới chính nó.
- Một đỉnh có quan hệ tự tham chiếu.

Đồ thị đơn vô hướng thường không cho phép khuyên. Các mô hình tổng quát hơn có thể cho phép.

### 6.2. Cạnh song song (parallel edges)

Hai hoặc nhiều cạnh song song là các cạnh khác nhau cùng nối một cặp đỉnh.

~~~text
A ===== B
 \_____/
~~~

Ví dụ giữa hai thành phố có nhiều tuyến đường khác nhau; giữa hai máy chủ có nhiều kênh kết nối vật lý độc lập.

Nếu các cạnh chỉ được xác định bằng cặp đầu mút, ta không phân biệt được các tuyến đường riêng. Khi cần giữ từng tuyến, mỗi cạnh phải có ID riêng.

### 6.3. Các loại đồ thị thường gặp

| Loại | Hướng | Khuyên | Cạnh/cung song song |
| --- | --- | --- | --- |
| Đồ thị đơn vô hướng | Không | Không | Không |
| Đa đồ thị vô hướng | Không | Tùy định nghĩa | Có |
| Giả đồ thị vô hướng | Không | Có | Có thể có |
| Đồ thị đơn có hướng | Có | Thường không | Không |
| Đa đồ thị có hướng | Có | Tùy định nghĩa | Có |

Tên gọi và quy ước khuyên/cạnh song song có thể khác nhau giữa tài liệu. Khi thiết kế API, hãy ghi rõ mô hình cho phép những trường hợp nào.

## 7. Cạnh có trọng số và thuộc tính

Một cạnh/cung có thể mang thêm dữ liệu:

- Khoảng cách hoặc thời gian di chuyển.
- Chi phí truyền dữ liệu.
- Dung lượng liên kết.
- Độ tin cậy.
- Loại quan hệ.
- Thời điểm bắt đầu/kết thúc hiệu lực.

Đồ thị có trọng số thường được mô tả:

~~~text
G = (V, E, w)
~~~

Trong đó w ánh xạ mỗi cạnh/cung tới một giá trị trọng số.

Ví dụ:

~~~text
Hà Nội ---- 120 km ---- Hải Phòng
~~~

Trọng số là thuộc tính của **quan hệ cụ thể**, không phải danh tính của hai thành phố. Nếu có hai tuyến đường giữa cùng hai thành phố, mỗi tuyến có thể có trọng số khác nhau.

### 7.1. Không đồng nhất trọng số với ID cạnh

Hai cạnh có thể cùng trọng số nhưng vẫn là hai đối tượng khác nhau. Ngược lại, một cạnh có thể được cập nhật trọng số mà vẫn giữ nguyên danh tính.

~~~text
edge_id = road-701
source  = city-01
target  = city-09
weight  = 120
~~~

Nếu ngày mai tuyến đường được đo lại thành 118 km, ID road-701 vẫn có thể giữ nguyên vì đó vẫn là cùng tuyến đường.

## 8. Danh tính, nhãn và thuộc tính là ba khái niệm khác nhau

Đây là quyết định thiết kế quan trọng khi chuyển dữ liệu nghiệp vụ thành đồ thị.

### 8.1. Identity (danh tính)

Identity trả lời câu hỏi: **đây có phải cùng một đối tượng hay không?**

Một ID tốt thường:

- Duy nhất trong phạm vi đã chọn.
- Ổn định trong vòng đời đối tượng.
- Không phụ thuộc vào tên hiển thị có thể thay đổi.
- Có thể được dùng để tham chiếu từ cạnh, bảng phụ hoặc hệ thống khác.

Ví dụ: user-104, station-17, UUID hoặc khóa chính trong cơ sở dữ liệu.

### 8.2. Label (nhãn hiển thị)

Label là tên dễ đọc cho người dùng:

~~~text
id    = station-17
label = Ga trung tâm
~~~

Label có thể trùng hoặc thay đổi. Đổi tên ga không nên làm đứt các cạnh đang tham chiếu tới ga đó.

### 8.3. Attributes (thuộc tính)

Thuộc tính mô tả trạng thái hoặc dữ liệu của đối tượng:

~~~text
id       = station-17
label    = Ga trung tâm
status   = active
platform = 6
~~~

Thay đổi status hoặc số sân ga không có nghĩa là tạo ra một đỉnh mới.

### 8.4. Bảng phân biệt

| Thành phần | Câu hỏi trả lời | Có nên thay đổi thường xuyên? | Dùng làm khóa tham chiếu? |
| --- | --- | --- | --- |
| ID | Đối tượng nào? | Không nên | Có |
| Label | Hiển thị tên gì? | Có thể | Thường không |
| Attribute | Đối tượng có đặc điểm/trạng thái nào? | Có thể | Không mặc định |

Không dùng tên, email, tọa độ hoặc trọng số làm ID chỉ vì chúng đang có vẻ duy nhất. Hãy cân nhắc liệu giá trị ấy có thể đổi, tái sử dụng hoặc chuẩn hóa theo cách khác trong tương lai.

## 9. Chọn định danh cho đỉnh

### 9.1. ID tự nhiên (natural key)

ID tự nhiên là thuộc tính vốn có trong miền nghiệp vụ và được dùng để nhận diện đối tượng, ví dụ:

- Mã ISBN của một ấn bản sách.
- Mã sân bay IATA.
- Mã sản phẩm do hệ thống chuẩn hóa.

Ưu điểm:

- Có ý nghĩa nghiệp vụ.
- Có thể dùng chung giữa nhiều hệ thống.
- Dễ đọc và đối chiếu dữ liệu.

Rủi ro:

- Có thể thay đổi khi quy tắc nghiệp vụ đổi.
- Có thể tái sử dụng hoặc không duy nhất toàn cục.
- Có thể có vấn đề về chữ hoa/thường, dấu cách hoặc chuẩn hóa.

Chỉ dùng natural key khi hợp đồng nghiệp vụ bảo đảm tính duy nhất và ổn định cần thiết.

### 9.2. ID thay thế (surrogate key)

Surrogate key là ID do hệ thống cấp, chẳng hạn số nguyên tăng dần hoặc UUID:

~~~text
vertex_id = 8f1a... (UUID)
~~~

Ưu điểm:

- Không phụ thuộc tên hay thuộc tính hiển thị.
- Dễ giữ ổn định khi đối tượng đổi thông tin.
- Phù hợp làm khóa tham chiếu giữa vertex và edge.

Nhược điểm:

- Không tự mang ý nghĩa nghiệp vụ.
- Cần cơ chế cấp và bảo đảm duy nhất.
- UUID dài hơn số nguyên nhỏ trong một số cách lưu trữ.

### 9.3. ID cục bộ và ID toàn cục

ID 42 có thể duy nhất trong một đồ thị nhưng trùng với 42 ở đồ thị khác. Nếu nhiều đồ thị được hợp nhất hoặc tham chiếu chéo, cần:

- Dùng UUID toàn cục; hoặc
- Dùng cặp (namespace, local_id); hoặc
- Dùng ID có tiền tố hệ thống/tenant.

Ví dụ:

~~~text
(tenant-a, 42)
(tenant-b, 42)
~~~

Hai ID cục bộ giống nhau vẫn xác định hai đỉnh khác nhau vì namespace khác nhau.

### 9.4. Không dùng vị trí trong mảng làm ID lâu dài

Trong một cấu trúc tạm thời, index có thể dùng làm ID nội bộ:

~~~python
vertices = ["A", "B", "C"]
# A -> 0, B -> 1, C -> 2
~~~

Nhưng nếu xóa phần tử ở giữa rồi dồn mảng, index của các đỉnh sau nó có thể thay đổi. Khi cạnh lưu index cũ, quan hệ sẽ trỏ nhầm đối tượng.

Nếu dùng index để tối ưu bộ nhớ, hãy duy trì một bảng ánh xạ ID ổn định sang index hiện tại và cập nhật mọi tham chiếu khi tái tổ chức.

## 10. Chọn định danh cho cạnh/cung

Với đồ thị đơn, đôi khi cặp đầu mút đủ để xác định một cạnh. Với đa đồ thị hoặc dữ liệu cạnh có vòng đời riêng, nên cấp ID riêng cho từng cạnh.

### 10.1. Khi nào cặp đầu mút là đủ?

Nếu:

- Không cho phép cạnh song song.
- Không có khuyên.
- Mỗi cặp đầu mút chỉ có một quan hệ.
- Không cần tham chiếu cạnh độc lập từ hệ thống khác.

Thì cạnh vô hướng có thể được nhận diện bằng cặp đã chuẩn hóa:

~~~text
key({u, v}) = (min(u, v), max(u, v))
~~~

Với cung có hướng, giữ thứ tự:

~~~text
key((u, v)) = (u, v)
~~~

### 10.2. Khi nào cần edge_id?

Nếu hai thành phố có nhiều tuyến đường, hoặc hai người có nhiều loại quan hệ khác nhau, cặp đỉnh không còn duy nhất.

~~~text
edge_id = route-17
source  = city-A
target  = city-B
kind    = highway
weight  = 12.5
~~~

Một tuyến khác giữa A và B có ID route-29. Cả hai cùng đầu mút nhưng là hai cạnh khác nhau.

### 10.3. Cạnh vô hướng cần chuẩn hóa đầu mút khi tạo khóa

Nếu dùng tuple làm khóa cho cạnh vô hướng, (u, v) và (v, u) phải được xem là cùng một cặp:

~~~python
def undirected_pair(u, v):
    return (u, v) if u <= v else (v, u)
~~~

Hàm này giả định ID có thể so sánh được và không cho phép hai loại ID không tương thích. Nếu ID là UUID/string, có thể chuẩn hóa theo một thứ tự ổn định đã định nghĩa.

Với cung có hướng, **không sắp xếp hai đầu mút**:

~~~python
directed_key = (source, target)
~~~

Nếu vô tình chuẩn hóa cung như cạnh vô hướng, ta sẽ gộp A → B và B → A thành một quan hệ duy nhất.

## 11. Mô hình hóa đối tượng bằng Python

Dùng dataclass giúp phân biệt rõ ID, nhãn và thuộc tính:

~~~python
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Vertex:
    id: str
    label: str
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Edge:
    id: str
    source: str
    target: str
    weight: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
~~~

Trong mô hình này:

- Vertex.id là danh tính đỉnh.
- Vertex.label chỉ để hiển thị.
- Edge.id phân biệt từng quan hệ nếu cần.
- source và target tham chiếu ID của hai đỉnh.
- Cấu hình directed của Graph quyết định thứ tự source/target có ý nghĩa hay không.
- weight và attributes mô tả quan hệ.

Với ứng dụng lớn, thường nên tách directed/undirected thành hai loại cạnh hoặc hai lớp đồ thị riêng để không phải kiểm tra cờ ở mọi thao tác.

### 11.1. Một Graph tối giản có kiểm tra tham chiếu

~~~python
class Graph:
    def __init__(self, directed=False, allow_parallel=False,
                 allow_self_loops=False):
        self.directed = directed
        self.allow_parallel = allow_parallel
        self.allow_self_loops = allow_self_loops
        self.vertices = {}
        self.edges = {}
        self._endpoint_index = {}

    def add_vertex(self, vertex):
        if vertex.id in self.vertices:
            raise ValueError("duplicate vertex id")
        self.vertices[vertex.id] = vertex

    def _endpoint_key(self, source, target):
        if self.directed:
            return (source, target)
        return tuple(sorted((source, target)))

    def add_edge(self, edge):
        if edge.id in self.edges:
            raise ValueError("duplicate edge id")

        if edge.source not in self.vertices:
            raise KeyError("unknown source vertex")
        if edge.target not in self.vertices:
            raise KeyError("unknown target vertex")

        if edge.source == edge.target and not self.allow_self_loops:
            raise ValueError("self-loops are not allowed")

        key = self._endpoint_key(edge.source, edge.target)
        if not self.allow_parallel and key in self._endpoint_index:
            raise ValueError("parallel edges are not allowed")

        self.edges[edge.id] = edge
        self._endpoint_index.setdefault(key, []).append(edge.id)
~~~

Đây là mô hình lõi để minh họa ID và kiểm tra hợp đồng:

- ID đỉnh và ID cạnh phải duy nhất trong graph.
- Cạnh chỉ được thêm khi cả hai đầu mút đã tồn tại.
- Khuyên và cạnh song song được kiểm soát bằng cấu hình.
- Với graph vô hướng, endpoint key được chuẩn hóa; với graph có hướng, giữ nguyên thứ tự.

Code này chưa triển khai xóa đỉnh/cạnh hoặc adjacency index cho truy vấn láng giềng. Khi xóa một đỉnh trong ứng dụng thật, cần quy định xử lý các cạnh liên thuộc: từ chối nếu còn cạnh, hoặc xóa các cạnh đó trong cùng một thao tác nhất quán.

### 11.2. Ví dụ sử dụng

~~~python
graph = Graph(directed=False)

graph.add_vertex(Vertex("city-a", "Hà Nội"))
graph.add_vertex(Vertex("city-b", "Hải Phòng"))

graph.add_edge(Edge(
    id="road-01",
    source="city-a",
    target="city-b",
    weight=120.0,
))
~~~

Nếu đổi label của city-a từ “Hà Nội” sang một nhãn khác, cạnh road-01 vẫn trỏ đúng đỉnh vì nó tham chiếu ID.

### 11.3. Kiểm tra hướng và cạnh song song

Đồ thị vô hướng không cho phép cạnh song song trong cấu hình mặc định. Vì thế thêm cạnh ngược đầu mút với ID khác vẫn bị xem là trùng:

~~~python
try:
    graph.add_edge(Edge(
        id="road-02",
        source="city-b",
        target="city-a",
        weight=125.0,
    ))
except ValueError:
    pass  # Cùng một cặp đầu mút vô hướng đã tồn tại.
~~~

Trong đồ thị có hướng, hai cung ngược chiều là hai quan hệ khác nhau:

~~~python
directed_graph = Graph(directed=True)
directed_graph.add_vertex(Vertex("A", "A"))
directed_graph.add_vertex(Vertex("B", "B"))

directed_graph.add_edge(Edge("arc-1", "A", "B"))
directed_graph.add_edge(Edge("arc-2", "B", "A"))
assert len(directed_graph.edges) == 2
~~~

Nếu nghiệp vụ cần hai tuyến riêng cùng chiều giữa A và B, bật allow_parallel=True và cấp edge_id khác nhau cho từng tuyến.

## 12. Lựa chọn mô hình cho một số miền nghiệp vụ

### 12.1. Mạng xã hội

Đỉnh:

~~~text
user_id, display_name, joined_at
~~~

Cung:

~~~text
follower_id -> followed_id
~~~

Nếu nền tảng có quan hệ bạn bè hai chiều, có thể mô hình riêng bằng cạnh vô hướng hoặc hai cung đối xứng tùy các truy vấn cần thực hiện.

Không dùng display_name làm ID vì người dùng có thể đổi tên hoặc trùng tên.

### 12.2. Bản đồ và giao thông

Đỉnh có thể là giao lộ, không nhất thiết là thành phố. Cạnh/cung đại diện cho đoạn đường giữa hai giao lộ.

- Đường hai chiều: cạnh vô hướng hoặc hai cung đối xứng.
- Đường một chiều: cung.
- Nhiều làn/tuyến song song cần phân biệt: nhiều edge_id.
- Trọng số có thể là chiều dài, thời gian hoặc chi phí.

Nếu cần định tuyến theo thời gian thực, trọng số có thể thay đổi mà ID đoạn đường vẫn ổn định.

### 12.3. Phụ thuộc phần mềm

Đỉnh là package/module. Cung có thể biểu diễn:

~~~text
package-A -> package-B
~~~

Hãy định nghĩa rõ chiều cung có nghĩa là “A phụ thuộc B” hay “A phải chạy trước B”. Hai quy ước này ngược nhau. Chọn một quy ước và giữ nhất quán trong toàn bộ thuật toán.

ID package nên phân biệt phiên bản nếu các phiên bản được coi là đối tượng khác nhau:

~~~text
package = (name, version, registry)
~~~

### 12.4. Mạng máy tính

Đỉnh là interface, thiết bị hoặc router tùy mức phân giải của bài toán. Cạnh có thể là kết nối vật lý; cung có thể biểu diễn luồng dữ liệu một chiều.

Một thiết bị có nhiều cổng. Nếu chỉ dùng device_id làm đỉnh, có thể mất thông tin kết nối theo cổng. Khi câu hỏi cần phân biệt cổng, hãy mô hình mỗi interface là một đỉnh hoặc lưu port_id như thuộc tính/định danh của endpoint.

## 13. Kiểm tra mô hình đồ thị

Trước khi chạy thuật toán trên đồ thị, hãy kiểm tra các bất biến dữ liệu:

1. Mọi vertex ID là duy nhất trong namespace.
2. Mọi edge ID là duy nhất nếu cạnh được định danh riêng.
3. Source và target của mỗi cạnh đều tham chiếu tới vertex đang tồn tại.
4. Cạnh vô hướng không phụ thuộc thứ tự hai đầu mút.
5. Cung có hướng giữ nguyên thứ tự source/target.
6. Khuyên và cạnh song song tuân theo đúng chính sách graph.
7. Trọng số có miền giá trị hợp lệ theo thuật toán (ví dụ Dijkstra yêu cầu trọng số không âm).
8. Label và attributes không bị dùng nhầm làm identity.

### 13.1. Kiểm tra tham chiếu bằng Python

~~~python
def validate_graph(graph):
    for edge_id, edge in graph.edges.items():
        assert edge_id == edge.id
        assert edge.source in graph.vertices
        assert edge.target in graph.vertices

        if not graph.allow_self_loops:
            assert edge.source != edge.target

        key = graph._endpoint_key(edge.source, edge.target)
        assert edge_id in graph._endpoint_index.get(key, [])
~~~

Đây là kiểm tra nhất quán cho cấu trúc Graph minh họa ở phần 11. Nếu graph cho phép xóa/cập nhật, validator cần kiểm tra thêm chiều ngược từ endpoint index về edge table để phát hiện ID mồ côi.

## 14. Những lỗi mô hình hóa thường gặp

1. **Dùng label làm ID:** đổi tên có thể làm đứt tham chiếu; hai đối tượng trùng tên có thể bị nhập nhầm.
2. **Coi cạnh và cung giống nhau:** mất chiều quan hệ.
3. **Sắp xếp đầu mút của cung:** vô tình đồng nhất u → v với v → u.
4. **Dùng cặp đầu mút làm ID trong đa đồ thị:** không phân biệt được nhiều cạnh cùng nối hai đỉnh.
5. **Dùng trọng số làm ID:** hai quan hệ có thể cùng trọng số; trọng số còn có thể thay đổi.
6. **Dùng index mảng làm ID bền vững:** xóa hoặc sắp xếp lại mảng có thể làm index đổi nghĩa.
7. **Quên kiểm tra đỉnh tồn tại trước khi thêm cạnh:** tạo tham chiếu treo.
8. **Không định nghĩa khuyên/cạnh song song:** thuật toán và dữ liệu có thể hiểu khác nhau.
9. **Nhầm quan hệ đối xứng với quan hệ hai chiều:** hai cung ngược chiều có thể có thuộc tính/trọng số riêng.
10. **Chọn sai mức phân giải của đỉnh:** ví dụ dùng cả thiết bị làm một đỉnh trong khi cần phân biệt từng cổng.
11. **Không ghi rõ chiều phụ thuộc:** thuật toán topo sort có thể cho thứ tự ngược ý nghĩa.
12. **Đồng nhất ID cục bộ giữa nhiều tenant:** ID giống nhau có thể trỏ tới hai đối tượng khác nhau.

## 15. Bài tập tự luyện

**Câu 1.** Đồ thị G = (V, E) gồm những thành phần nào?

**Câu 2.** Đỉnh biểu diễn điều gì trong mô hình đồ thị?

**Câu 3.** Cạnh vô hướng {u, v} khác cung có hướng (u, v) ở điểm nào?

**Câu 4.** Trong đồ thị có hướng, source và target của cung (u, v) là gì?

**Câu 5.** Định nghĩa in-degree và out-degree.

**Câu 6.** Khuyên là gì? Đồ thị đơn vô hướng thường xử lý khuyên ra sao?

**Câu 7.** Cạnh song song là gì và khi nào cần edge_id riêng?

**Câu 8.** Vì sao label không nên mặc định làm ID?

**Câu 9.** Phân biệt identity, label và attributes.

**Câu 10.** Khi nào cặp đầu mút đủ để nhận diện cạnh vô hướng?

**Câu 11.** Vì sao cung có hướng không được chuẩn hóa bằng cách sắp xếp hai đầu mút?

**Câu 12.** Natural key và surrogate key có ưu/nhược điểm nào?

**Câu 13.** Vì sao index mảng không phải ID bền vững nếu mảng có thể xóa/dồn phần tử?

**Câu 14.** Một tuyến đường thay đổi trọng số có cần đổi edge_id không?

**Câu 15.** Nếu hai thiết bị có nhiều cổng và bài toán cần phân biệt kết nối theo cổng, nên mô hình hóa ra sao?

**Câu 16.** Với quan hệ “A phụ thuộc B”, cần làm rõ điều gì trước khi dùng cung trong thuật toán?

<details>
<summary>Gợi ý đáp án</summary>

1. V là tập đỉnh; E là tập cạnh/cung nối các đỉnh.
2. Đỉnh đại diện cho một thực thể mà bài toán muốn xét như một nút trong mạng.
3. Cạnh vô hướng không có thứ tự đầu mút; cung có hướng có source và target nên (u, v) khác (v, u).
4. u là source/tail; v là target/head.
5. In-degree là số cung đi vào; out-degree là số cung đi ra.
6. Khuyên nối một đỉnh với chính nó. Đồ thị đơn vô hướng thường không cho phép khuyên.
7. Các cạnh khác nhau cùng nối một cặp đỉnh. Dùng edge_id riêng khi cần phân biệt tuyến/quan hệ hoặc tham chiếu độc lập.
8. Label có thể trùng hoặc thay đổi; dùng làm ID dễ nhập nhầm hoặc làm đứt tham chiếu.
9. Identity xác định đối tượng; label là tên hiển thị; attributes mô tả đặc điểm/trạng thái.
10. Khi không có khuyên/cạnh song song, mỗi cặp đỉnh có tối đa một cạnh và không cần tham chiếu cạnh riêng.
11. Vì thứ tự source/target có ý nghĩa; sắp xếp sẽ làm mất hướng.
12. Natural key có ý nghĩa nhưng có thể thay đổi/không duy nhất toàn cục; surrogate key ổn định và do hệ thống cấp nhưng cần cơ chế cấp ID.
13. Khi xóa/dồn phần tử, index có thể đổi và tham chiếu cũ trỏ sang đối tượng khác.
14. Không nhất thiết. Nếu vẫn là cùng tuyến đường, edge_id có thể giữ nguyên; trọng số là thuộc tính cập nhật.
15. Dùng mỗi interface/port làm một đỉnh hoặc mô hình endpoint có port_id rõ ràng.
16. Quy ước chiều cung: A → B nghĩa là A phụ thuộc B hay A phải thực thi trước B.

</details>

## Ghi nhớ

Đồ thị mô hình hóa đối tượng bằng **đỉnh** và quan hệ bằng **cạnh/cung**. Cạnh vô hướng không có thứ tự đầu mút, còn cung có hướng phân biệt source và target. Khuyên và cạnh song song có được phép hay không phụ thuộc loại đồ thị và hợp đồng dữ liệu.

Khi mô hình hóa, hãy tách **identity** (ID ổn định), **label** (tên hiển thị) và **attributes** (thuộc tính). Dùng cặp đầu mút để nhận diện cạnh chỉ khi đồ thị bảo đảm không có cạnh song song; nếu cần phân biệt từng quan hệ, cấp edge_id riêng. Chọn đúng ngữ nghĩa hướng, mức phân giải của đỉnh và namespace ID ngay từ đầu giúp các cấu trúc biểu diễn và thuật toán đồ thị hoạt động nhất quán.
