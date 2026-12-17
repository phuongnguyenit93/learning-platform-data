# Mô hình hóa lập kế hoạch bằng trạng thái, tiền điều kiện và hiệu ứng hành động

## 1. Từ yêu cầu thực tế đến bài toán lập kế hoạch

Một robot trong kho phải **lấy kiện hàng ở khu B và giao đến khu C**. Câu mô tả này nói rõ mục tiêu nghiệp vụ, nhưng chưa đủ để một chương trình quyết định từng bước:

- Robot đang ở đâu, kiện hàng đang ở đâu?
- Robot có đang mang kiện hàng khác hay không?
- Những khu nào nối với nhau?
- Robot được phép **nhặt hàng** khi nào?
- Sau khi di chuyển hoặc nhặt hàng, điều gì thay đổi và điều gì giữ nguyên?
- Khi nào có thể khẳng định nhiệm vụ đã hoàn thành?

**Lập kế hoạch tự động (automated planning)** trả lời câu hỏi: *Từ trạng thái ban đầu, có chuỗi hành động hợp lệ nào đưa hệ thống đến trạng thái thỏa mục tiêu?* Một bộ lập kế hoạch cần mô hình đủ rõ để kiểm tra hành động và tính trạng thái sau mỗi bước.

Bài học thuộc chương **Ràng buộc và kế hoạch** của module **AI_MACHINE_LEARNING**. Trong phạm vi module, người học chuyển yêu cầu thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, sau đó có thể chuẩn bị dữ liệu, xây dựng đặc trưng, so sánh mô hình và đánh giá sai số, khả năng khái quát hóa. Lập kế hoạch có quan hệ mật thiết với tìm kiếm trạng thái: dữ liệu hoặc mô hình học máy có thể dự đoán chi phí/thời lượng hành động, nhưng **tính hợp lệ của hành động và ràng buộc nghiệp vụ** vẫn phải được mô tả chính xác.

Sau bài này, người học có thể:

1. Xác định **trạng thái**, **trạng thái ban đầu**, **hành động** và **điều kiện đích** của một bài toán lập kế hoạch.
2. Viết **tiền điều kiện (preconditions)**, **hiệu ứng thêm (add effects)** và **hiệu ứng xóa (delete effects)** cho hành động.
3. Tính trạng thái tiếp theo theo ngữ nghĩa hành động kiểu **STRIPS**, phát hiện những hành động không hợp lệ.
4. Diễn giải ràng buộc bất biến, điều kiện mục tiêu và tiêu chí tối ưu như ba phần khác nhau.
5. Biểu diễn một kế hoạch mẫu, hiện thực tìm kiếm tiến cơ bản và đọc một đặc tả **PDDL**.
6. Nhận ra khi nào mô hình lập kế hoạch cổ điển không đủ vì có thời gian, tài nguyên, hành động đồng thời hoặc kết quả bất định.

## 2. Những thành phần của một bài toán lập kế hoạch

Với giả định hệ thống **xác định**, **quan sát đầy đủ**, hành động diễn ra **tuần tự** và thế giới chỉ thay đổi qua hành động đã mô hình hóa, ta có thể biểu diễn:

**Π = (F, A, s₀, G, c)**.

| Thành phần | Ý nghĩa | Ví dụ trong kho |
| --- | --- | --- |
| **F** | Tập các *fluent*, tức những tính chất có thể đổi giá trị theo trạng thái | RobotAt(A), PackageAt(B), Holding |
| **A** | Tập các hành động với tiền điều kiện và hiệu ứng | Move, Pick, Deliver |
| **s₀** | Trạng thái ban đầu | Robot tại A, kiện hàng tại B, tay robot trống |
| **G** | Điều kiện mục tiêu | Delivered có giá trị đúng |
| **c(a)** | Chi phí của hành động, nếu bài toán yêu cầu tối ưu | Move = 1, Pick = 2, Deliver = 1 |

Trong dạng biểu diễn phổ biến theo **mệnh đề Boolean**, một trạng thái s là tập các fluent đang **đúng**. Những fluent không thuộc s được xem là **sai** theo giả định thế giới đóng của mô hình STRIPS đang xét.

Ví dụ:

**s₀ = {RobotAt(A), PackageAt(B), HandFree}**.

Câu này không có nghĩa thế giới thật chỉ có ba sự kiện. Nó nói rằng trong **bộ biến trạng thái đã chọn**, ba fluent ấy đúng; các fluent động khác mặc định sai. Những dữ kiện bất biến như **Adjacent(A,B)** có thể được biểu diễn riêng làm **quan hệ tĩnh**, không cần sao chép vào mọi trạng thái.

Một **kế hoạch (plan)** là chuỗi hành động có thứ tự:

**π = ⟨a₁, a₂, …, aₙ⟩**,

sao cho mọi aᵢ đều hợp lệ ở trạng thái hiện tại, và trạng thái cuối cùng sₙ thỏa G:

**sᵢ = γ(sᵢ₋₁, aᵢ)**, với i từ 1 đến n; **sₙ ⊨ G**.

Ở đây **γ** là hàm chuyển trạng thái và **⊨** diễn tả “thỏa điều kiện”. Nếu mọi bước có chi phí, tổng chi phí kế hoạch là **C(π) = Σ c(aᵢ)**, có thể còn phụ thuộc trạng thái hoặc kết quả trong các mô hình phức tạp hơn.

**Phân biệt:** Tìm được *một* kế hoạch thỏa mục tiêu là bài toán **khả thi**. Chọn kế hoạch có tổng chi phí thấp nhất, ít bước nhất hoặc hoàn thành sớm nhất là bài toán **tối ưu**, cần xác định thước đo và giả định riêng.

## 3. Thiết kế trạng thái: phải nhớ đủ thông tin

### 3.1. Fluent là gì?

**Fluent** là thuộc tính có thể thay đổi qua một hành động. Ta thường mô tả chúng bằng vị từ:

- **RobotAt(A)**: robot đang ở A.
- **PackageAt(B)**: kiện hàng đang ở B.
- **HandFree**: robot đang rảnh tay.
- **Holding**: robot đang cầm kiện hàng.
- **Delivered**: kiện hàng đã được giao theo quy định.

Một vị từ có tham số, chẳng hạn **RobotAt(x)**, biểu diễn một *mẫu* thuộc tính; một fluent cụ thể như **RobotAt(A)** mới là phần tử đúng/sai trong một trạng thái đã định danh.

Phân biệt **fluent động** với **thông tin tĩnh**:

| Loại | Ví dụ | Có đổi sau hành động trong bài? |
| --- | --- | --- |
| Fluent động | RobotAt(A), Holding | Có |
| Thông tin tĩnh | Adjacent(A,B), Dropoff(C) | Không trong mô hình hiện tại |
| Thuộc tính nghiệp vụ bên ngoài | Tên người vận hành, tên khu vực | Chỉ thêm vào trạng thái nếu ảnh hưởng quyết định |

Nếu một cửa có thể đóng mở, **DoorOpen(A,B)** không còn là thông tin tĩnh; trạng thái phải mang thuộc tính ấy hoặc mô hình khác phải cung cấp nó tại thời điểm quyết định.

### 3.2. Trạng thái phải đủ để quyết định hành động tiếp theo

Chỉ lưu vị trí robot là thiếu nếu hành động **Deliver** đòi hỏi robot **đang mang kiện hàng**. Hai tình huống cùng vị trí C nhưng khác Holding có hành động hợp lệ khác nhau.

Một phép kiểm tra hữu ích:

> Có thể tồn tại hai tình huống có cùng biểu diễn trạng thái nhưng khác nhau về hành động được phép, hiệu ứng hoặc điều kiện hoàn thành không?

Nếu có, biểu diễn trạng thái cần thêm thông tin. Đây là trực giác của **tính Markov**: trạng thái hiện tại cần chứa đủ dữ liệu để xác định quy tắc chuyển tiếp mà không phụ thuộc vào lịch sử bị bỏ quên.

Ngược lại, không nên thêm một biến chỉ vì dữ liệu ấy sẵn có. Màu sơn robot không cần nằm trong trạng thái nếu nó không ảnh hưởng bất kỳ hành động, chi phí, ràng buộc hoặc mục tiêu nào của bài toán.

### 3.3. Bất biến và trạng thái hợp lệ

**Bất biến trạng thái (state invariant)** là điều bắt buộc đúng trong mọi trạng thái có thể đạt được. Ví dụ trong mô hình **chỉ có một robot và một kiện hàng**:

1. Robot ở **đúng một** khu A, B hoặc C.
2. Kiện hàng hoặc **nằm tại đúng một khu**, hoặc **đang được robot cầm**, nhưng không đồng thời ở cả hai trạng thái.
3. **HandFree** đúng khi và chỉ khi **Holding** sai.
4. Khi **Delivered** đúng, kiện hàng ở điểm giao C và tác vụ được coi là hoàn thành.

Những bất biến này có thể được bảo đảm bằng thiết kế hành động, kiểm tra trạng thái hoặc đưa thành ràng buộc hình thức. Một tập fluent tùy ý chưa chắc là trạng thái vật lý hợp lệ; chẳng hạn **{RobotAt(A), RobotAt(B)}** vi phạm điều kiện robot có đúng một vị trí.

Trong ví dụ chính, ta coi **Delivered là trạng thái kết thúc**: bộ lập kế hoạch dừng ngay khi mục tiêu đúng, không thực hiện thêm hành động nhặt lại kiện hàng. Khi cần mô hình một hệ thống tiếp tục hoạt động sau khi giao, phải quy định rõ khả năng nhặt lại, hủy trạng thái Delivered hay khóa hành động để giữ nguyên ý nghĩa của bất biến thứ tư.

## 4. Mô tả hành động bằng tiền điều kiện và hiệu ứng

### 4.1. Hành động kiểu STRIPS

Trong mô hình **STRIPS cổ điển**, một hành động a thường có ba tập:

- **Pre(a)**: các tiền điều kiện phải đúng trước khi thực hiện.
- **Add(a)**: các fluent trở thành đúng sau hành động.
- **Del(a)**: các fluent trở thành sai sau hành động.

Nếu mọi tiền điều kiện là dương, hành động hợp lệ tại s khi:

**Pre(a) ⊆ s**.

Khi đó trạng thái sau hành động được tính:

**γ(s,a) = (s \ Del(a)) ∪ Add(a)**.

Các fluent không nằm trong Add hoặc Del **giữ nguyên giá trị**. Đây là cách diễn đạt ngắn gọn của **giả định khung (frame assumption)**: thế giới không tự đổi mọi thứ chỉ vì có một hành động diễn ra.

Nếu hành động có **tiền điều kiện phủ định**, chẳng hạn “robot không mang hàng”, có thể biểu diễn bằng fluent dương **HandFree** hoặc mở rộng điều kiện thành **Pre⁺(a) ⊆ s** và **Pre⁻(a) ∩ s = ∅**. Khi dùng ký hiệu phủ định, phải xác định rõ hệ ngữ nghĩa hỗ trợ.

### 4.2. Hành động Move(u,v)

Điều kiện nghiệp vụ: robot chỉ di chuyển từ một khu sang khu kề bên.

**Move(u,v)**

- Tiền điều kiện: **RobotAt(u) ∧ Adjacent(u,v)**.
- Hiệu ứng thêm: **RobotAt(v)**.
- Hiệu ứng xóa: **RobotAt(u)**.
- Chi phí giả định: **1** đơn vị.

Nếu robot đang ở A và có lối A → B, hành động **Move(A,B)** hợp lệ:

~~~text
Trước: {RobotAt(A), PackageAt(B), HandFree}
Move(A,B):
    Pre = {RobotAt(A)} và Adjacent(A,B) đúng trong quan hệ tĩnh
    Add = {RobotAt(B)}
    Del = {RobotAt(A)}
Sau:   {RobotAt(B), PackageAt(B), HandFree}
~~~

**Vì sao phải xóa RobotAt(A)?** Nếu chỉ thêm RobotAt(B) mà không xóa vị trí cũ, robot sẽ xuất hiện ở cả A và B, vi phạm bất biến. Hiệu ứng xóa có vai trò quan trọng ngang với hiệu ứng thêm.

### 4.3. Hành động Pick(v)

Robot được nhặt kiện hàng nếu nó ở cùng khu với kiện hàng và đang rảnh tay.

**Pick(v)**

- Tiền điều kiện: **RobotAt(v) ∧ PackageAt(v) ∧ HandFree**.
- Hiệu ứng thêm: **Holding**.
- Hiệu ứng xóa: **PackageAt(v)** và **HandFree**.
- Chi phí giả định: **2** đơn vị.

Sau **Pick(B)**, robot đang ở B và cầm hàng:

~~~text
Trước: {RobotAt(B), PackageAt(B), HandFree}
Sau:   {RobotAt(B), Holding}
~~~

Không còn **PackageAt(B)** vì kiện hàng đã được cầm lên, cũng không còn **HandFree** vì tay robot đang bận.

### 4.4. Hành động Deliver(v)

Quy định: chỉ được giao hàng tại khu có **Dropoff(v)**, trong ví dụ là C.

**Deliver(v)**

- Tiền điều kiện: **RobotAt(v) ∧ Holding ∧ Dropoff(v)**.
- Hiệu ứng thêm: **Delivered**, **PackageAt(v)** và **HandFree**.
- Hiệu ứng xóa: **Holding**.
- Chi phí giả định: **1** đơn vị.

Khi ở C và đang mang hàng:

~~~text
Trước: {RobotAt(C), Holding}
Deliver(C):
    Pre = {RobotAt(C), Holding} và Dropoff(C) đúng
    Add = {Delivered, PackageAt(C), HandFree}
    Del = {Holding}
Sau:   {RobotAt(C), PackageAt(C), HandFree, Delivered}
~~~

Ở bài học này, **Delivered** có nghĩa thao tác giao tại khu C đã thực hiện thành công; nó không bao gồm xác nhận từ khách hàng hay kiểm tra chứng từ. Nếu quy trình thật đòi những bước đó, phải thêm hành động và điều kiện đích tương ứng.

### 4.5. Tiền điều kiện và hiệu ứng không được lẫn với nhau

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Precondition** | Được làm việc này khi nào? | Pick(B) cần robot ở B, kiện hàng ở B, tay trống |
| **Add effect** | Việc này làm điều gì trở thành đúng? | Pick(B) làm Holding đúng |
| **Delete effect** | Việc này làm điều gì không còn đúng? | Pick(B) làm PackageAt(B), HandFree sai |
| **Goal condition** | Đến trạng thái nào thì nhiệm vụ hoàn tất? | Delivered đúng |
| **Invariant** | Điều gì không được vi phạm ở mọi bước? | Không thể đồng thời ở A và B |
| **Cost** | Ta muốn tối ưu nguồn lực nào? | Tổng thời gian/đơn vị công việc |

Một hành động có tiền điều kiện sai **không được sinh hoặc thực hiện** trong bài toán lập kế hoạch cổ điển. Ví dụ, **Pick(B)** tại trạng thái RobotAt(A) bị từ chối; không được tự “đi tới B rồi nhặt” trong cùng một hành động nếu chưa mô tả hành động tổng hợp ấy.

## 5. Ví dụ xuyên suốt: chuyển kiện hàng từ B đến C

### 5.1. Dữ kiện của bài toán

Có ba khu **A, B, C**, với đường nối hai chiều giữa A–B và B–C. Không có đường đi trực tiếp A–C.

~~~text
[A] <----> [B] <----> [C]
Robot      Kiện hàng  Điểm giao
~~~

**Dữ kiện tĩnh:**

- **Adjacent(A,B)**, **Adjacent(B,A)**.
- **Adjacent(B,C)**, **Adjacent(C,B)**.
- **Dropoff(C)**.
- Các khu không có cạnh được khai báo thì không đi trực tiếp được trong mô hình.

**Trạng thái ban đầu:**

**s₀ = {RobotAt(A), PackageAt(B), HandFree}**.

**Mục tiêu:**

**G = Delivered**.

**Chi phí:** Move = 1, Pick = 2, Deliver = 1. Đây là đơn vị chi phí quy ước để minh họa; không mặc nhiên là phút, tiền hay điện năng.

### 5.2. Xây dựng kế hoạch hợp lệ

Một kế hoạch từ đầu đến đích:

**π = ⟨Move(A,B), Pick(B), Move(B,C), Deliver(C)⟩**.

Kiểm tra từng bước:

| Bước | Hành động | Tiền điều kiện cần có | Các fluent đúng sau bước |
| --- | --- | --- | --- |
| 0 | Bắt đầu | — | RobotAt(A), PackageAt(B), HandFree |
| 1 | Move(A,B) | RobotAt(A), Adjacent(A,B) | RobotAt(B), PackageAt(B), HandFree |
| 2 | Pick(B) | RobotAt(B), PackageAt(B), HandFree | RobotAt(B), Holding |
| 3 | Move(B,C) | RobotAt(B), Adjacent(B,C) | RobotAt(C), Holding |
| 4 | Deliver(C) | RobotAt(C), Holding, Dropoff(C) | RobotAt(C), PackageAt(C), HandFree, Delivered |

Tất cả hành động đều thỏa tiền điều kiện khi được thực hiện và giữ các bất biến của mô hình. Đến bước 4, **Delivered** đúng nên kết thúc.

**Số hành động:** 4.

**Tổng chi phí quy ước:** 1 + 2 + 1 + 1 = **5**.

Đây là kế hoạch hợp lệ; trong mô hình ba khu và một kiện hàng đã nêu, cần ít nhất hai lần Move, một lần Pick và một lần Deliver. Do đó kế hoạch còn là lời giải tối ưu theo **số hành động** và **tổng chi phí đã quy ước**.

### 5.3. Các thứ tự hành động sai

**Pick(B) ngay từ s₀:** không hợp lệ vì thiếu **RobotAt(B)**.

**Move(A,B), Move(B,C), Pick(C):** không hợp lệ vì kiện hàng vẫn ở B; thiếu **PackageAt(C)**.

**Move(A,B), Pick(B), Deliver(B):** không hợp lệ vì chỉ khu C có **Dropoff**.

**Move(A,B), Pick(B), Pick(B):** lần Pick thứ hai không hợp lệ vì đã xóa **PackageAt(B)** và **HandFree**.

Qua những trường hợp này, ta thấy lập kế hoạch không chỉ là tạo ra **danh sách công việc**, mà còn phải bảo đảm **thứ tự làm cho mỗi tiền điều kiện được thiết lập** trước khi hành động cần nó.

## 6. Tìm kiếm tiến trong không gian trạng thái

### 6.1. Từ hành động đến các cạnh của đồ thị

Trong **forward state-space planning**, một nút tìm kiếm là trạng thái đầy đủ. Từ trạng thái s, bộ lập kế hoạch:

1. Tìm các hành động a có **Pre(a)** thỏa trong s.
2. Với mỗi a, tính **γ(s,a)**.
3. Sinh các trạng thái sau thành nút kế tiếp.
4. Kiểm tra trạng thái có thỏa **G** hay chưa.
5. Lặp lại cho đến khi tìm được kế hoạch hoặc xác định không còn trạng thái để xét.

Mô hình chuyển thành **đồ thị tìm kiếm**. Nếu cần ít hành động nhất và mỗi hành động được tính là một bước, có thể dùng **BFS**. Nếu chi phí khác nhau và cần tổng chi phí thấp nhất, dùng **Uniform Cost Search/Dijkstra** với chi phí không âm; với heuristic thích hợp có thể dùng **A***.

### 6.2. Mã Python minh họa BFS

Mã chỉ dùng **thư viện chuẩn Python**. Mỗi trạng thái là một **frozenset các tuple fluent** để dùng làm khóa trong từ điển và tập đã thăm. Các hành động có chi phí, nhưng BFS bên dưới tối ưu **số hành động**, không tự động tối ưu tổng chi phí khi các loại hành động có giá khác nhau.

~~~python
from collections import deque

LOCATIONS = ("A", "B", "C")
ADJACENT = {
    "A": ("B",),
    "B": ("A", "C"),
    "C": ("B",),
}

ROBOT = "robot_at"
PACKAGE = "package_at"
HAND_FREE = ("hand_free",)
HOLDING = ("holding",)
DELIVERED = ("delivered",)

start = frozenset({
    (ROBOT, "A"),
    (PACKAGE, "B"),
    HAND_FREE,
})


def successors(state):
    """Sinh (tên hành động, trạng thái tiếp, chi phí hành động)."""
    if DELIVERED in state:
        return  # Coi giao xong là trạng thái kết thúc.

    # Bất biến có đúng một vị trí robot.
    location = next(
        loc for loc in LOCATIONS
        if (ROBOT, loc) in state
    )

    # Move(location, destination).
    for destination in ADJACENT[location]:
        new_state = (
            state - {(ROBOT, location)}
        ) | {(ROBOT, destination)}
        yield (
            f"Move({location},{destination})",
            frozenset(new_state),
            1,
        )

    # Pick(location).
    if (
        (PACKAGE, location) in state
        and HAND_FREE in state
    ):
        new_state = (
            state - {(PACKAGE, location), HAND_FREE}
        ) | {HOLDING}
        yield (
            f"Pick({location})",
            frozenset(new_state),
            2,
        )

    # Deliver(C).
    if location == "C" and HOLDING in state:
        new_state = (
            state - {HOLDING}
        ) | {DELIVERED, (PACKAGE, "C"), HAND_FREE}
        yield ("Deliver(C)", frozenset(new_state), 1)


def bfs_plan(initial_state):
    """Trả về kế hoạch ít hành động nhất, hoặc None."""
    queue = deque([initial_state])
    parent = {initial_state: (None, None, None)}

    while queue:
        current = queue.popleft()

        if DELIVERED in current:
            plan = []
            while parent[current][0] is not None:
                previous, action, cost = parent[current]
                plan.append((action, cost))
                current = previous
            plan.reverse()
            return plan

        for action, next_state, cost in successors(current):
            if next_state not in parent:
                parent[next_state] = (current, action, cost)
                queue.append(next_state)

    return None


plan = bfs_plan(start)

if plan is None:
    print("Không tồn tại kế hoạch trong mô hình hiện tại")
else:
    for name, cost in plan:
        print(f"{name}: {cost}")
    print("Số hành động:", len(plan))
    print("Tổng chi phí:", sum(cost for _, cost in plan))
~~~

Kết quả dự kiến theo mô hình:

~~~text
Move(A,B): 1
Pick(B): 2
Move(B,C): 1
Deliver(C): 1
Số hành động: 4
Tổng chi phí: 5
~~~

**Giải thích:**

- **successors** mã hóa tiền điều kiện ngay trong các lệnh kiểm tra. Nếu điều kiện không thỏa, hành động không được sinh.
- Những biểu thức **state − Del + Add** thực hiện hiệu ứng, chỉ đổi fluent liên quan; fluent khác giữ nguyên.
- **parent** vừa phục vụ khôi phục chuỗi hành động vừa ngăn duyệt lại cùng trạng thái. Điều này ngăn vòng lặp vô hạn khi robot đi qua lại A–B.
- **frozenset** làm trạng thái bất biến trong Python và phù hợp làm khóa; nó không phải một tính chất bắt buộc của lý thuyết lập kế hoạch.
- Vì các hành động có **chi phí 1 hoặc 2**, thuật toán này chỉ chứng minh đường trả về ngắn nhất theo số hành động, dù trong ví dụ nhỏ nó cũng có tổng chi phí tối ưu. Không được tổng quát kết luận BFS tối ưu chi phí trên mọi bài toán có trọng số.

### 6.3. Tối ưu chi phí khác tối ưu số hành động

Giả sử trong một bài toán khác có:

- Chuỗi **A → G** bằng một hành động, chi phí 10.
- Chuỗi **A → B → G** bằng hai hành động, mỗi hành động chi phí 2.

BFS theo số hành động có thể trả phương án **A → G** với chi phí 10. Phương án **A → B → G** tốn hai hành động nhưng chi phí chỉ **4**. Nếu nghiệp vụ tối ưu **chi phí**, cần chọn tìm kiếm có trọng số thay vì chỉ đếm bước.

Trong lập kế hoạch thực tế, chi phí còn có thể là **thời gian**, **năng lượng**, **mức rủi ro** hoặc tổng hợp nhiều mục tiêu. Đơn vị chi phí và quy tắc cộng phải được quy định rõ, đặc biệt nếu các đại lượng không cùng đơn vị.

## 7. Suy luận ngược từ mục tiêu: lập kế hoạch hồi quy

Ngoài tìm từ trạng thái đầu về phía đích, ta có thể bắt đầu bằng **điều kiện mục tiêu** và hỏi: “Hành động cuối nào có thể làm điều này đúng? Muốn thực hiện hành động ấy, trước đó cần những gì?”

Trong ví dụ:

1. Để đạt **Delivered**, hành động cuối có thể là **Deliver(C)**.
2. Muốn làm **Deliver(C)**, cần **RobotAt(C) ∧ Holding** và Dropoff(C).
3. Để có **RobotAt(C)**, khi đang ở B có thể dùng **Move(B,C)**; trước đó cần **RobotAt(B) ∧ Holding**.
4. Để có **Holding**, cần **Pick(B)**; trước đó cần **RobotAt(B) ∧ PackageAt(B) ∧ HandFree**.
5. Để có RobotAt(B), từ s₀ dùng **Move(A,B)**.

Chuỗi nguyên nhân được diễn giải:

~~~text
Delivered
   ^
   | Deliver(C) cần RobotAt(C), Holding
   |
RobotAt(C), Holding
   ^
   | Move(B,C) cần RobotAt(B), Holding
   |
RobotAt(B), Holding
   ^
   | Pick(B) cần RobotAt(B), PackageAt(B), HandFree
   |
RobotAt(B), PackageAt(B), HandFree
   ^
   | Move(A,B)
   |
RobotAt(A), PackageAt(B), HandFree   [trạng thái đầu]
~~~

Đây là trực giác của **goal regression**. Với mục tiêu là tập các fluent dương **G** và hành động a kiểu STRIPS, một bước lùi đơn giản có thể dùng:

**Regress(G,a) = (G \ Add(a)) ∪ Pre(a)**

**nếu** hành động a có tác dụng hữu ích cho mục tiêu và **không xóa một fluent mục tiêu mà nó không khôi phục**. Khi có tiền điều kiện phủ định, mục tiêu phủ định, hiệu ứng có điều kiện hoặc ràng buộc phức tạp, phải dùng phép hồi quy tổng quát thích hợp.

**Hồi quy trên điều kiện mục tiêu không giống phát ngược hành động trong thế giới thật.** Hành động Deliver không cần có thao tác “Undeliver” mới có thể suy ra các tiền điều kiện cần thiết trước khi giao. Kết quả hồi quy mô tả **điều kiện cần đạt trước một hành động**, không phải một đường đi vật lý chạy lùi.

Tìm kiếm lùi có thể tiết kiệm công việc khi mục tiêu cụ thể và chỉ vài hành động có thể tạo ra mục tiêu. Ngược lại, nếu mục tiêu quá mơ hồ hoặc có nhiều cách đạt đích, số nhánh cũng có thể lớn. Dù tìm theo hướng nào, kế hoạch cuối cùng phải được **mô phỏng theo chiều tiến** để xác nhận mọi hành động hợp lệ.

## 8. PDDL: ngôn ngữ mô tả miền và bài toán lập kế hoạch

**Planning Domain Definition Language (PDDL)** là một ngôn ngữ được dùng rộng rãi để mô tả miền hành động và bài toán cho các bộ lập kế hoạch tự động.

Thông thường cần hai phần:

- **Domain:** định nghĩa các **predicate** và **schema hành động** (tham số, tiền điều kiện, hiệu ứng). Domain có thể được tái sử dụng cho nhiều bài toán cùng loại.
- **Problem:** khai báo các **đối tượng cụ thể**, **trạng thái ban đầu** và **mục tiêu**.

Dưới đây là ví dụ PDDL **rút gọn nhưng đầy đủ về cấu trúc**, dùng ba vị trí A, B, C. Để giữ ý nghĩa “đã giao là kết thúc”, mô hình không cho phép tiếp tục Move/Pick/Deliver khi **delivered** đã đúng; vì vậy dùng yêu cầu **:negative-preconditions**.

### 8.1. Domain

~~~lisp
(define (domain single-package-delivery)
  (:requirements :strips :negative-preconditions)

  (:predicates
    (robot-at ?loc)
    (package-at ?loc)
    (hand-free)
    (holding)
    (delivered)
    (adjacent ?from ?to)
    (dropoff ?loc)
  )

  (:action move
    :parameters (?from ?to)
    :precondition
      (and (robot-at ?from)
           (adjacent ?from ?to)
           (not (delivered)))
    :effect
      (and (not (robot-at ?from))
           (robot-at ?to))
  )

  (:action pick
    :parameters (?loc)
    :precondition
      (and (robot-at ?loc)
           (package-at ?loc)
           (hand-free)
           (not (delivered)))
    :effect
      (and (holding)
           (not (package-at ?loc))
           (not (hand-free)))
  )

  (:action deliver
    :parameters (?loc)
    :precondition
      (and (robot-at ?loc)
           (holding)
           (dropoff ?loc)
           (not (delivered)))
    :effect
      (and (delivered)
           (package-at ?loc)
           (hand-free)
           (not (holding)))
  )
)
~~~

**Đặc điểm của domain:** Adjacent và Dropoff chỉ xuất hiện trong tiền điều kiện, không có hành động nào thay đổi chúng, nên chúng là quan hệ tĩnh trong mô hình. Cú pháp **not** trong hiệu ứng xóa fluent đã đúng; trong tiền điều kiện, **not (delivered)** đòi thuộc tính delivered đang sai.

### 8.2. Problem

~~~lisp
(define (problem deliver-b-to-c)
  (:domain single-package-delivery)
  (:objects a b c)

  (:init
    (robot-at a)
    (package-at b)
    (hand-free)
    (adjacent a b)
    (adjacent b a)
    (adjacent b c)
    (adjacent c b)
    (dropoff c)
  )

  (:goal (delivered))
)
~~~

Một kế hoạch hợp lệ theo bài toán PDDL này:

~~~text
(move a b)
(pick b)
(move b c)
(deliver c)
~~~

**Điểm giới hạn:** ví dụ PDDL trên mô tả **hành động hợp lệ và khả năng đạt mục tiêu**, chưa khai báo **chi phí 1/2/1**. Nếu cần lập kế hoạch tối ưu chi phí theo PDDL, phải mở rộng domain/problem bằng cơ chế action cost, hàm tích lũy chi phí và metric tương thích với planner đang sử dụng. Không được giả định mọi planner đều hiểu cùng một phần mở rộng PDDL.

Ngoài ra, miền hiện tại được đơn giản hóa cho **một robot và một kiện hàng**. Nếu có nhiều robot/kiện hàng, cần đưa chúng vào tham số vị từ như **RobotAt(robot,loc)**, **PackageAt(package,loc)**, **Holding(robot,package)** và thêm ràng buộc để mỗi robot/kiện hàng có trạng thái nhất quán. Không thể thêm tùy ý nhiều đối tượng vào miền đã viết rồi mong nó tự phân biệt tất cả.

## 9. Phân biệt ràng buộc cứng, mục tiêu và tối ưu

Cùng một đề bài có thể chứa ba nhóm yêu cầu:

| Loại | Ví dụ | Thời điểm kiểm tra |
| --- | --- | --- |
| **Ràng buộc cứng / bất biến** | Robot không ở hai nơi; pin không âm; không vào khu cấm | **Mọi bước** trong kế hoạch |
| **Điều kiện mục tiêu** | Kiện hàng đã giao; có xác nhận hoàn thành | **Trạng thái kết thúc** |
| **Tiêu chí tối ưu** | Tổng thời gian nhỏ nhất; ít năng lượng nhất | **So sánh các kế hoạch hợp lệ** |

Một kế hoạch đưa kiện hàng tới C nhưng đi xuyên khu cấm **không hợp lệ**, dù kết thúc thỏa mục tiêu giao hàng. Một kế hoạch hợp lệ nhưng tốn thời gian cao hơn kế hoạch khác **không tối ưu**, dù vẫn hoàn thành nhiệm vụ.

Đặc biệt, **tiền điều kiện** là ràng buộc **cục bộ cho một hành động**, còn bất biến là yêu cầu duy trì **trên mọi trạng thái**. Ví dụ, tiền điều kiện của Pick(B) là **HandFree**; bất biến chung là một robot không thể vừa HandFree vừa Holding.

### 9.1. Tác động của thời gian và tài nguyên

Nếu robot có pin và mỗi lần Move mất một đơn vị, trạng thái phải bổ sung **Battery(e)** hoặc một đại lượng số thích hợp. Hành động Move cần điều kiện **e ≥ 1** và hiệu ứng giảm e. Lúc đó kế hoạch có thể không còn khả thi dù tồn tại đường hình học.

Nếu hai robot có thể làm việc đồng thời, cần xét **thời lượng hành động**, **điều kiện trong lúc thực hiện** và **xung đột tài nguyên**. Ví dụ hai robot cùng muốn đi qua một cửa hẹp tại cùng thời điểm; chỉ kiểm tra trạng thái đầu và cuối của từng hành động có thể bỏ sót va chạm khi đang di chuyển.

Nếu phải hoàn thành trước 10:00, mô hình cần thêm thời gian hoặc dùng ngôn ngữ lập kế hoạch thời gian. **Kế hoạch cổ điển tuần tự** không tự mô tả thời hạn, chồng lấn hay hành động kéo dài.

### 9.2. Ràng buộc trong CSP và trong lập kế hoạch

**Constraint Satisfaction Problem (CSP)** thường mô tả các **biến**, miền giá trị và điều kiện để một phép gán được chấp nhận. Ví dụ xếp mỗi nhân viên vào một ca sao cho không trùng lịch và đủ người trực là CSP nếu chỉ cần tìm phép gán cuối.

**Planning** chú ý **chuỗi hành động** biến đổi trạng thái qua thời gian: lấy dụng cụ, mở cửa, di chuyển, lắp đặt, xác nhận hoàn thành. Khi thứ tự và tiền điều kiện của từng thao tác quyết định tính khả thi, mô hình hành động rất quan trọng.

Hai cách có thể kết hợp. Lập kế hoạch có thể được mã hóa thành SAT/CSP theo từng mốc thời gian; hệ thống quản lý lịch cũng có thể vừa chọn lịch hợp lệ vừa phải tạo chuỗi thao tác thực thi lịch.

## 10. Trường hợp phải mở rộng mô hình cổ điển

| Hiện tượng ngoài đời | Vì sao mô hình đơn giản chưa đủ | Hướng mở rộng |
| --- | --- | --- |
| Robot có giới hạn pin | Trạng thái chỉ lưu vị trí không biết đủ năng lượng hay không | Thêm tài nguyên và hiệu ứng tiêu thụ |
| Hành động kéo dài 5 phút | Một bước chuyển tức thời không phản ánh thời lượng | Temporal planning, durative actions |
| Hai robot hoạt động cùng lúc | Không thể xác minh tranh chấp tài nguyên theo một chuỗi đơn giản | Lập kế hoạch đồng thời / ràng buộc tài nguyên |
| Cửa có thể đóng ngẫu nhiên | Một hành động không luôn cho cùng kết quả | Nondeterministic hoặc probabilistic planning |
| Robot không biết chắc vị trí hàng | Trạng thái không được quan sát đầy đủ | Belief state, contingent planning |
| Đơn hàng mới xuất hiện khi đang thực hiện | Mô hình thế giới tĩnh trở nên lỗi thời | Replanning / online planning |
| Quy tắc nghiệp vụ có ngoại lệ | Action schema đơn giản có thể thiếu điều kiện | Bổ sung trạng thái, kiểm tra ngoại lệ, luật |
| Tốn chi phí không tuyến tính | Tổng các hằng số c(a) không diễn tả đúng | Hàm chi phí phụ thuộc trạng thái, tài nguyên |
| Mục tiêu cần xác nhận từ hệ ngoài | Delivered đơn thuần chưa đủ | Thêm hành động xác nhận và điều kiện goal |

Trong môi trường bất định, chỉ xây dựng một kế hoạch tuyến tính **⟨a₁,…,aₙ⟩** có thể không bảo đảm thành công. Tác nhân có thể cần một **chính sách (policy)**: quan sát kết quả rồi chọn hành động tiếp theo phù hợp. Phân biệt “tồn tại một chuỗi hành động có thể thành công” với “có chiến lược thành công dưới những kết quả khác nhau” là điều cần thiết.

Một mô hình học máy có thể dự đoán **thời lượng di chuyển** hoặc **xác suất cửa mở** từ dữ liệu. Khi kết hợp với planner, cần đánh giá **sai số dự đoán** và độ nhạy của kế hoạch trước thay đổi phân phối; dự đoán là đầu vào có thể sai, không biến thành bảo đảm logic chỉ vì planner chọn một chuỗi hành động.

## 11. Các lỗi thường gặp khi mô hình hóa hành động

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ khai báo Add, quên Del cho Move | Robot ở nhiều vị trí đồng thời | Xóa vị trí cũ khi thêm vị trí mới |
| Quên xóa PackageAt(v) khi Pick | Hàng vừa được cầm vừa vẫn nằm trên kệ | Khai báo delete effects đúng |
| Thiếu HandFree trong tiền điều kiện Pick | Robot có thể cầm nhiều kiện hơn khả năng | Mô hình hóa sức chứa và ràng buộc |
| Đánh dấu Delivered ngay khi robot tới C | Đích đạt dù chưa giao hàng | Goal cần gắn với hành động giao hợp lệ |
| Coi Adjacent(A,B) suy ra Adjacent(B,A) | Sinh đường đi sai ở lối một chiều | Khai báo rõ chiều cạnh hoặc quy tắc đối xứng nếu đúng |
| Thêm trạng thái không chứa pin trong bài toán pin giới hạn | Planner tạo kế hoạch robot không thực hiện được | Thêm tài nguyên và kiểm tra tiền điều kiện |
| Dùng BFS rồi tuyên bố tối ưu chi phí | Số hành động ít nhưng có thể đắt hơn | Chọn UCS/A* theo chi phí phù hợp |
| Mặc nhiên mọi fluent không khai báo đều sai trong dữ liệu thực | Nhầm “chưa biết” thành “sai” | Phân biệt giả định thế giới đóng của mô hình với dữ liệu bất định |
| Chỉ kiểm tra goal, không mô phỏng từng bước | Kế hoạch chứa hành động không hợp lệ | Kiểm tra Pre, Add, Del và bất biến cho toàn đường |
| Không khóa thời điểm dữ liệu khi dùng ML dự đoán chi phí | Planner dựa trên thông tin tương lai | Chỉ dùng dữ liệu có tại thời điểm quyết định |
| Đặt quá nhiều chi tiết không ảnh hưởng quyết định vào state | Không gian trạng thái tăng nhanh | Giữ những biến ảnh hưởng hành động, chi phí, mục tiêu, bất biến |
| Không mô hình hóa ngoại lệ | Kế hoạch có thể vi phạm quy định nghiệp vụ | Kiểm thử ca biên và quy tắc bổ sung |

## 12. Quy trình thiết kế một bài toán lập kế hoạch

Khi nhận một yêu cầu mới, nên trả lời tuần tự:

1. **Kết quả cần đạt là gì?** Viết goal thành mệnh đề kiểm tra được. Ví dụ “Delivered(P)=true và Signed(P)=true” nếu phải giao và ký xác nhận.
2. **Hệ thống cần nhớ biến nào?** Chọn vị trí, tình trạng kiện hàng, pin, quyền truy cập, thời gian hoặc tài nguyên thực sự ảnh hưởng các bước.
3. **Trạng thái ban đầu là gì?** Nêu rõ các fluent đúng, các giá trị chưa biết và phạm vi giả định.
4. **Có những hành động nào?** Đặt tên, tham số và phân biệt dữ kiện tĩnh với hiệu ứng.
5. **Mỗi hành động được phép khi nào?** Liệt kê tiền điều kiện dương/âm hoặc ngưỡng số.
6. **Sau hành động, cái gì thay đổi?** Ghi Add/Del; các fluent không đề cập giữ nguyên.
7. **Có bất biến và ràng buộc nào?** Robot ở đúng một nơi, tài nguyên không âm, vùng cấm không được đi qua.
8. **Chỉ cần một kế hoạch hay phải tối ưu?** Nếu tối ưu, xác định chi phí và đơn vị trước khi chọn thuật toán.
9. **Kiểm tra bằng trường hợp nhỏ.** Mô phỏng trạng thái sau từng hành động, thử sai tiền điều kiện, thử mục tiêu không thể đạt, kiểm tra mọi bất biến.
10. **Kiểm tra độ phù hợp với thực tế.** Có hành động thất bại, thông tin thiếu, thời gian hay thao tác đồng thời cần mô hình khác không?

Mẫu điền khi triển khai:

~~~text
Tên bài toán:
Các thực thể:
Fluent động:
Quan hệ tĩnh:
Trạng thái đầu s0:
Mục tiêu G:
Bất biến:
Hành động a(tham số):
    Pre(a):
    Add(a):
    Del(a):
    Cost(a):
Trạng thái kiểm tra sau mỗi bước:
Thuật toán tìm kế hoạch:
Điều kiện dừng / báo không có kế hoạch:
Giả định và dữ liệu cần xác minh:
~~~

## 13. Bài tập tự luyện

### Bài 1 — Tính trạng thái sau hành động

Cho trạng thái ban đầu:

**s = {RobotAt(A), PackageAt(B), HandFree}**.

Có cạnh Adjacent(A,B), và hai schema hành động Move, Pick như trong bài.

a. **Pick(B)** có hợp lệ tại s không? Vì sao?  
b. Tính trạng thái sau **Move(A,B)**.  
c. Tính trạng thái sau khi tiếp tục **Pick(B)**.  
d. Bất biến nào sẽ bị vi phạm nếu Move chỉ Add RobotAt(B) mà không Del RobotAt(A)?

### Bài 2 — Thiết kế schema hành động

Robot có thể **sạc pin** tại khu C. Dùng fluent **RobotAt(x)**, **AtCharger(x)** và biến số **Battery(e)**. Giả sử pin nguyên trong khoảng **0 đến 3**, hành động **Charge(C)** làm pin tăng đúng 1 đơn vị, không vượt giới hạn 3.

a. Viết tiền điều kiện của Charge(C).  
b. Viết hiệu ứng lên Battery và giải thích vì sao không được chỉ thêm Battery(e+1) mà giữ Battery(e) cũ nếu biểu diễn pin bằng fluent Boolean.  
c. Nếu robot đang ở C và pin là 3, Charge(C) có hợp lệ không?

### Bài 3 — Mục tiêu so với bất biến

Một xe giao hàng phải đưa hàng tới kho D, đồng thời không được vào vùng cấm X. Viết:

a. Một điều kiện đích phù hợp nếu chỉ cần đến D.  
b. Một bất biến về vùng cấm.  
c. Giải thích vì sao chỉ kiểm tra điểm cuối ở D có thể bỏ sót kế hoạch không hợp lệ.

### Bài 4 — Thứ tự hành động và mục tiêu

Dùng bản đồ A–B–C, robot ban đầu ở A, kiện hàng ở B, điểm giao ở C.

a. Chứng minh chuỗi **Move(A,B), Move(B,C), Deliver(C)** không phải kế hoạch hợp lệ.  
b. Chèn hành động tối thiểu cần thiết để thành kế hoạch hợp lệ.  
c. Kế hoạch thu được gồm bao nhiêu bước và chi phí bao nhiêu theo chi phí trong bài?

### Bài 5 — Chọn thuật toán

Một domain có hai cách đạt cùng mục tiêu:

- Kế hoạch **π₁**: 2 hành động, chi phí lần lượt **1** và **10**.
- Kế hoạch **π₂**: 3 hành động, mỗi hành động chi phí **2**.

a. Kế hoạch nào có ít bước nhất?  
b. Kế hoạch nào có tổng chi phí nhỏ nhất?  
c. Nếu mục tiêu tối ưu là tổng chi phí, BFS trên đồ thị hành động đơn vị có đủ không?

### Bài 6 — Mở rộng mô hình

Một kho có hai robot, một cửa hẹp chỉ cho phép một robot đi qua tại một thời điểm, mỗi lần đi qua mất 3 phút. Hai robot đều cần giao kiện hàng trước hạn.

a. Nêu ít nhất ba thông tin mà mô hình một robot, hành động tức thời trong bài chưa biểu diễn.  
b. Vì sao kế hoạch tuyến tính chỉ xét vị trí đầu/cuối mỗi hành động có thể bỏ sót xung đột?  
c. Đề xuất nhóm kỹ thuật hoặc mô hình mở rộng phù hợp.

---

## 14. Đáp án tự đối chiếu

**Bài 1.**

- a. **Không**, vì Pick(B) yêu cầu RobotAt(B), trong khi s chỉ có RobotAt(A).
- b. Sau Move(A,B): **{RobotAt(B), PackageAt(B), HandFree}**.
- c. Sau Pick(B): **{RobotAt(B), Holding}**.
- d. Nếu quên xóa RobotAt(A), trạng thái sẽ có cả RobotAt(A) và RobotAt(B), vi phạm bất biến **robot ở đúng một vị trí**.

**Bài 2.**

- a. Tiền điều kiện gồm **RobotAt(C)**, **AtCharger(C)** và **Battery(e) với e < 3**; nếu dùng fluent theo từng mức, điều kiện cần đúng Battery(e) với e thuộc {0,1,2}.
- b. Với biến số: **e′ = e + 1**. Nếu biểu diễn bằng fluent mức pin: **Add Battery(e+1), Del Battery(e)**; nếu không xóa mức cũ, robot có thể đồng thời mang hai mức pin mâu thuẫn.
- c. **Không**, vì đã chạm giới hạn e = 3.

**Bài 3.**

- a. **VehicleAt(D)** hoặc một fluent **ArrivedAtDestination** nếu định nghĩa rõ.
- b. **¬VehicleAt(X)** phải đúng ở mọi trạng thái đường đi. Nếu có nhiều xe, áp dụng cho từng xe theo quy định.
- c. Một đường đi có thể qua X rồi mới tới D. Chỉ kiểm tra goal ở điểm cuối sẽ coi đường này thành công dù đã vi phạm bất biến giữa chừng.

**Bài 4.**

- a. Khi chưa nhặt kiện hàng, robot không có Holding, nên **Deliver(C)** không thỏa tiền điều kiện. Di chuyển A→B→C không tự động cầm kiện hàng.
- b. Chèn **Pick(B)** sau Move(A,B): **Move(A,B), Pick(B), Move(B,C), Deliver(C)**.
- c. **4 hành động**, tổng chi phí **1+2+1+1=5**.

**Bài 5.**

- a. **π₁** có 2 bước, ít hơn 3 bước của π₂.
- b. C(π₁) = 1+10 = **11**; C(π₂) = 2+2+2 = **6**, nên **π₂** rẻ hơn.
- c. **Không**. BFS chỉ tối ưu số cạnh; cần **Uniform Cost Search/Dijkstra** hoặc **A*** với heuristic và điều kiện bảo đảm phù hợp để tối ưu tổng chi phí không âm.

**Bài 6.**

- a. Cần trạng thái/vị trí riêng của **hai robot**, **mức chiếm dụng cửa hẹp**, **thời gian bắt đầu/kết thúc**, **thời hạn** và thông tin kiện hàng từng robot mang; nêu ba yếu tố đầu đã đủ.
- b. Nếu robot 1 và robot 2 cùng qua cửa trong một khoảng thời gian, chỉ xét điểm đầu/cuối có thể thấy hai chuyển tiếp đều hợp lệ nhưng **đường đi thời gian** của chúng xung đột tài nguyên cửa.
- c. Cần **temporal planning/scheduling** với thời lượng hành động, tài nguyên dung lượng 1, ràng buộc không chồng lấn và thời hạn; có thể kết hợp lập lịch với bộ lập kế hoạch hành động.

## 15. Ghi nhớ

- **Trạng thái** mô tả những gì đúng ở thời điểm hiện tại, bằng bộ biến đủ để xác định tính hợp lệ của bước tiếp theo.
- **Tiền điều kiện** trả lời “khi nào được làm?”; **Add/Del effects** trả lời “sau khi làm, điều gì trở thành đúng/sai?”.
- Với hành động STRIPS hợp lệ, **γ(s,a) = (s \ Del(a)) ∪ Add(a)**; những gì không đề cập giữ nguyên.
- **Kế hoạch** là chuỗi hành động mà mỗi bước đều hợp lệ và trạng thái cuối thỏa mục tiêu; phải kiểm tra cả **bất biến** trên đường đi.
- **BFS** phù hợp khi tối ưu số hành động; tối ưu chi phí khác nhau cần thuật toán theo trọng số.
- **PDDL** giúp tách domain hành động khỏi problem cụ thể, nhưng khả năng biểu diễn thời gian, tài nguyên và chi phí tùy vào phần mở rộng và planner sử dụng.
- Mô hình xác định, tuần tự là điểm khởi đầu; hệ thực tế có thể đòi **thời gian, tài nguyên, quan sát thiếu và hành động bất định**.

Trước khi lựa chọn thuật toán lập kế hoạch hay đưa dữ liệu dự đoán vào hệ thống, hãy xác nhận rằng bạn trả lời được bốn câu hỏi: **Trạng thái hiện tại là gì? Hành động nào được phép? Hành động ấy thay đổi trạng thái thế nào? Và điều kiện nào chứng minh nhiệm vụ đã hoàn tất?**
