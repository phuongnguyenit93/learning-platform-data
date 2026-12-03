# Chu trình tham chiếu và giới hạn của đếm tham chiếu đơn thuần

Một đối tượng trong bộ nhớ có thể được nhiều thành phần cùng sử dụng. Một thành phần giữ tham chiếu tới đối tượng để bảo đảm nó còn tồn tại; khi không còn ai cần đối tượng nữa, hệ thống có thể thu hồi vùng nhớ. **Đếm tham chiếu (reference counting)** là một cách quản lý vòng đời dựa trên số tham chiếu sở hữu đang trỏ tới một đối tượng.

Cơ chế này đơn giản và có thể thu hồi đối tượng khá sớm khi tham chiếu cuối cùng biến mất. Tuy nhiên, nếu các đối tượng giữ tham chiếu mạnh lẫn nhau tạo thành một **chu trình (reference cycle)**, bộ đếm của chúng có thể không bao giờ về 0, dù không còn thành phần bên ngoài nào truy cập được chúng. Đó là giới hạn quan trọng của đếm tham chiếu đơn thuần.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Đếm tham chiếu có thể được triển khai trong runtime, thư viện, bộ quản lý object hoặc một hệ thống tài nguyên; các khái niệm về đồ thị tham chiếu, chu trình và ownership áp dụng rộng rãi cho nhiều môi trường thực thi.

## 1. Vòng đời object và tham chiếu

Một object đang sống khi hệ thống vẫn xem nó là cần thiết và chưa thu hồi vùng nhớ của nó. Trong mô hình đếm tham chiếu, một object có một bộ đếm biểu thị số **tham chiếu mạnh (strong reference)** đang giữ nó sống.

Ví dụ, một thành phần ứng dụng tạo object cấu hình rồi hai thành phần khác cùng giữ tham chiếu:

~~~mermaid
flowchart TD
    A["Component A"] -->|"strong reference"| O["Config object<br/>reference count = 2"]
    B["Component B"] -->|"strong reference"| O
~~~

Khi một thành phần bỏ tham chiếu, bộ đếm giảm. Khi tham chiếu mạnh cuối cùng được bỏ, bộ đếm về 0 và runtime có thể hủy object.

Cần phân biệt:

- **Object:** vùng dữ liệu và trạng thái đang được quản lý.
- **Reference:** cách một thành phần truy cập object.
- **Strong reference:** tham chiếu góp phần giữ object tồn tại.
- **Weak reference:** tham chiếu quan sát object nhưng không giữ object sống.
- **Ownership:** trách nhiệm quản lý vòng đời hoặc quyết định khi nào tài nguyên được giải phóng.

Không phải mọi con trỏ hay địa chỉ đều là strong reference. Một raw pointer có thể không được runtime đếm; một handle có thể tham chiếu gián tiếp; một weak reference có quy tắc riêng. Phải xác định hợp đồng của cơ chế đang dùng trước khi diễn giải bộ đếm.

## 2. Đếm tham chiếu hoạt động như thế nào?

Ở mức khái niệm, một object bắt đầu với số strong reference tương ứng các tham chiếu sở hữu được tạo ra. Khi tạo thêm một strong reference, bộ đếm tăng; khi một strong reference bị bỏ hoặc chuyển quyền sở hữu, bộ đếm giảm.

Quy tắc cơ bản:

1. Tạo object và thiết lập trạng thái ban đầu của bộ đếm.
2. Khi một strong reference mới được tạo, tăng bộ đếm.
3. Khi một strong reference không còn tồn tại, giảm bộ đếm.
4. Nếu bộ đếm vẫn lớn hơn 0, object tiếp tục sống.
5. Nếu bộ đếm về 0, hủy object và giải phóng những strong reference mà object đang giữ.
6. Việc giải phóng tham chiếu từ object vừa bị hủy có thể khiến các object khác cũng về 0.

~~~mermaid
stateDiagram-v2
    [*] --> Alive: tạo object và strong reference
    Alive --> Alive: count tăng
    Alive --> Alive: count giảm nhưng vẫn lớn hơn 0
    Alive --> Destroying: count về 0
    Destroying --> Released: hủy object và bỏ tham chiếu con
    Released --> [*]
~~~

Đây là mô hình khái niệm. Triển khai thật có thể dùng bộ đếm trong object header, control block riêng, tối ưu compiler/runtime hoặc kỹ thuật đếm khác. Một số hệ thống còn trì hoãn hoặc gộp cập nhật để giảm chi phí.

### 2.1. Giả mã đơn giản

~~~text
create_object():
    object = allocate()
    object.strong_count = 1
    return strong_reference(object)

retain(reference):
    if reference is valid:
        reference.object.strong_count += 1

release(reference):
    if reference is valid:
        object = reference.object
        object.strong_count -= 1

        if object.strong_count == 0:
            destroy(object)
            for each owned_reference in object.outgoing_strong_references:
                release(owned_reference)
            deallocate(object)
~~~

Giả mã chỉ thể hiện nguyên tắc. Trong hệ thống thật, việc tăng/giảm cần xử lý an toàn khi có nhiều luồng, object có thể đang được hủy, hoặc tham chiếu được chuyển quyền sở hữu thay vì copy. Không thể dùng đoạn giả mã này như một implementation thread-safe hoàn chỉnh.

## 3. Một ví dụ không có chu trình

Giả sử object A giữ strong reference tới object B. Một thành phần bên ngoài cũng đang giữ A.

~~~mermaid
flowchart TD
    R["External owner"] --> A["Object A<br/>count = 1"]
    A -->|"owns"| B["Object B<br/>count = 1"]
~~~

Khi external owner bỏ tham chiếu tới A:

1. Count của A giảm từ 1 về 0.
2. A bị hủy.
3. Trong lúc hủy A, strong reference từ A tới B được bỏ.
4. Count của B giảm từ 1 về 0.
5. B cũng bị hủy.

Quá trình này có thể lan truyền qua một chuỗi object. Nếu đồ thị ownership không có chu trình và mọi strong reference đều được đếm đúng, việc bỏ tham chiếu gốc có thể dẫn tới giải phóng cả chuỗi object không còn được sở hữu.

Cơ chế cascade này giúp nhiều object được thu hồi ngay khi không còn strong owner. Tuy nhiên, một đồ thị có chu trình sẽ không tự giải phóng theo cách đó.

## 4. Chu trình tham chiếu là gì?

**Chu trình tham chiếu** xuất hiện khi đi theo các cạnh tham chiếu từ một object rồi có thể quay lại object ban đầu. Ví dụ A giữ B và B giữ A bằng strong reference:

~~~mermaid
flowchart LR
    A["Object A<br/>strong count = 1"] -->|"strong"| B["Object B<br/>strong count = 1"]
    B -->|"strong"| A
~~~

Nếu một thành phần bên ngoài từng giữ A và sau đó bỏ tham chiếu đó, count của A không về 0 vì B vẫn giữ A. Count của B cũng không về 0 vì A vẫn giữ B.

Kết quả:

- Không còn owner bên ngoài nào cần nhóm object.
- A vẫn có strong reference từ B.
- B vẫn có strong reference từ A.
- Bộ đếm của cả hai vẫn lớn hơn 0.
- Cơ chế RC đơn thuần không kích hoạt hủy object nào.

Đây là trường hợp **chu trình không còn reachable từ bên ngoài nhưng vẫn giữ các object sống bằng những tham chiếu nội bộ**. Trong cách nói thông thường, nó tạo ra memory leak hoặc object retention không mong muốn.

## 5. Reachable cycle và unreachable cycle

Không phải mọi chu trình đều là leak. Một chu trình có thể vẫn được ứng dụng sử dụng bình thường nếu còn một root bên ngoài giữ tham chiếu tới nó.

~~~mermaid
flowchart TD
    R["Application root"] --> A["Object A"]
    A --> B["Object B"]
    B --> A
~~~

Ở đây, A và B tạo chu trình nhưng vẫn reachable từ Application root. Chúng cần tiếp tục sống, nên không nên thu hồi.

So sánh:

| Trạng thái | Có root bên ngoài tới nhóm object? | RC đơn thuần có thể thu hồi? |
| --- | --- | --- |
| Chu trình còn reachable | Có | Không nên thu hồi; nhóm object vẫn đang được sử dụng. |
| Chu trình unreachable | Không | Không thể tự thu hồi chỉ bằng việc chờ count về 0. |
| Đồ thị không chu trình, mất hết owner | Không còn strong path từ owner | Thường có thể cascade về count 0. |

Vì vậy, vấn đề không phải “có chu trình là sai”. Vấn đề là **chu trình strong reference không còn reachable nhưng vẫn giữ count dương**. Một hệ thống có thể chủ động tạo chu trình trong lúc sử dụng, miễn là có chiến lược phá chu trình hoặc thu hồi phù hợp khi vòng đời kết thúc.

## 6. Ví dụ thực tế: parent và child cùng sở hữu nhau

Giả sử một object màn hình (Parent) giữ danh sách component con. Mỗi Child lại giữ strong reference tới Parent để gọi ngược và thông báo sự kiện.

~~~text
Parent
  └── strong reference ──> Child

Child
  └── strong reference ──> Parent
~~~

Khi màn hình bị đóng và ứng dụng bỏ strong reference bên ngoài tới Parent:

- Parent vẫn được Child giữ.
- Child vẫn được Parent giữ.
- Cả hai object không về 0.
- Nếu các component con cũng giữ tài nguyên hoặc listener, cả nhóm có thể tiếp tục tồn tại.

Một cách thiết kế thường gặp là Parent sở hữu Child bằng strong reference, còn Child giữ weak reference tới Parent. Khi Parent bị hủy, weak reference không giữ Parent sống; Child có thể kiểm tra xem Parent còn tồn tại trước khi gọi.

Tuy nhiên, không phải mọi quan hệ cha-con đều cần weak reference. Nếu Child thực sự có quyền sở hữu vòng đời Parent theo nghiệp vụ, quan hệ strong có thể là chủ đích. Điều quan trọng là phải có ownership model rõ ràng và tránh chu trình ngoài dự kiến.

## 7. Strong reference và weak reference

**Strong reference** giữ object tồn tại. **Weak reference** cho phép quan sát hoặc thử truy cập object mà không làm tăng strong count.

~~~mermaid
flowchart TD
    P["Parent object"] -->|"strong ownership"| C["Child object"]
    C -.->|"weak observer reference"| P
~~~

Khi strong count của Parent về 0, Parent có thể bị hủy dù Child vẫn giữ weak reference. Sau đó, thao tác nâng weak reference thành strong reference phải thất bại hoặc trả về trạng thái không còn object.

| Thuộc tính | Strong reference | Weak reference |
| --- | --- | --- |
| Giữ object sống | Có | Không |
| Tăng strong count | Có | Không |
| Có thể truy cập object | Có khi tham chiếu hợp lệ | Chỉ sau khi kiểm tra/nâng cấp thành công |
| Phù hợp | Ownership, lifetime dependency | Observer, back-reference, cache, registry |
| Rủi ro | Chu trình ownership | Object có thể biến mất trước lúc dùng |

### 7.1. Nâng weak reference an toàn

Không nên thực hiện theo hai bước tách rời: kiểm tra object còn sống rồi sau đó mới tăng strong count, nếu giữa hai bước object có thể bị thread khác hủy.

Một runtime hỗ trợ weak reference an toàn thường cung cấp thao tác **lock/upgrade** nguyên tử về mặt ngữ nghĩa: nếu object còn sống, thao tác tạo strong reference và bảo đảm object tiếp tục sống trong phạm vi sử dụng; nếu object đã bị hủy, thao tác thất bại.

~~~text
strong = weak_reference.try_upgrade()

if strong exists:
    use(strong.object)
else:
    handle_object_already_released()
~~~

Tên API tùy hệ thống. Weak reference cũng có thể cần một control block tồn tại lâu hơn object để quản lý trạng thái expired và các weak reference còn lại.

## 8. Weak reference không phải cách sửa mọi chu trình

Chuyển một cạnh strong thành weak có thể phá chu trình, nhưng chỉ đúng khi cạnh đó **không đại diện cho quyền sở hữu**.

Ví dụ phù hợp:

- Child quan sát Parent nhưng không sở hữu Parent.
- Cache lưu tham chiếu tới object để tái sử dụng nếu object còn sống.
- Observer đăng ký nhận sự kiện từ publisher.
- Một registry tra cứu object mà không quyết định vòng đời của nó.

Ví dụ không nên tùy tiện đổi thành weak:

- Một job cần giữ request context sống tới khi hoàn tất.
- Một transaction phải sở hữu buffer trong toàn bộ quá trình xử lý.
- Một object cần bảo đảm dependency còn tồn tại khi thực hiện thao tác.
- Một tài nguyên có quan hệ ownership thực sự.

Nếu đổi một cạnh sở hữu thành weak chỉ để tránh leak, object có thể biến mất giữa quy trình và gây lỗi truy cập hoặc mất dữ liệu. Cần xác định **ai chịu trách nhiệm giữ object sống** trước khi chọn loại reference.

## 9. Giới hạn thứ nhất: chu trình không tự về 0

Đây là giới hạn nổi bật nhất của reference counting đơn thuần.

Khi các object trong một chu trình chỉ còn giữ tham chiếu lẫn nhau, không có thao tác release nào làm count về 0. Mỗi object vẫn thấy ít nhất một strong reference nội bộ.

Ví dụ với ba object:

~~~mermaid
flowchart LR
    A["A<br/>count = 1"] --> B["B<br/>count = 1"]
    B --> C["C<br/>count = 1"]
    C --> A
~~~

Bỏ mọi tham chiếu từ bên ngoài không thay đổi ba cạnh nội bộ. Cả A, B, C vẫn sống.

Một ứng dụng có thể tạo nhiều chu trình theo thời gian: listener và publisher, cache và entry, parent-child, callback và context, graph node liên kết hai chiều. Nếu không phá hoặc thu gom chu trình, bộ nhớ giữ lại có thể tăng dần.

## 10. Giới hạn thứ hai: chi phí cập nhật bộ đếm

Reference counting yêu cầu cập nhật count khi strong reference được tạo, copy, chuyển hoặc bỏ. Với object được chia sẻ rộng, số lần retain/release có thể lớn.

Chi phí có thể gồm:

- Đọc/ghi bộ đếm khi thay đổi reference.
- Atomic operation nếu reference có thể được sử dụng đồng thời.
- Cache coherence và tranh chấp cache line khi nhiều core cập nhật cùng count.
- Nhánh kiểm tra count về 0.
- Công việc hủy object và giải phóng các tham chiếu con.

Runtime/compiler có thể tối ưu bằng move semantics, elision, batching, biased counting hoặc kỹ thuật khác. Vì vậy, chi phí thực tế phụ thuộc implementation và workload; không nên kết luận mọi RC đều chậm hoặc có chi phí cố định cho mỗi lần copy.

Tuy nhiên, khi một object được chia sẻ rất rộng và nhiều thread liên tục tạo/bỏ strong reference, bộ đếm có thể trở thành điểm tranh chấp.

## 11. Giới hạn thứ ba: thread safety của bộ đếm không bảo vệ toàn object

Một bộ đếm atomic có thể bảo vệ tính đúng đắn của thao tác tăng/giảm count, nhưng điều đó **không tự làm các field khác của object an toàn khi truy cập đồng thời**.

Cần phân biệt:

- **Lifetime safety:** object chưa bị hủy trong khi một thread đang giữ strong reference hợp lệ.
- **Data race safety:** nhiều thread đọc/ghi các field có đồng bộ phù hợp.
- **Logical consistency:** các thao tác nhiều bước giữ invariant nghiệp vụ.

Một object có thể còn sống nhưng dữ liệu bên trong vẫn bị race. Ngược lại, nếu một thread lấy raw pointer không được bảo vệ rồi thread khác release strong reference cuối cùng, object có thể bị hủy trong lúc raw pointer vẫn được dùng.

Các kỹ thuật như lock, immutable object, atomic field, ownership transfer hoặc message passing vẫn cần thiết tùy mô hình đồng thời.

## 12. Giới hạn thứ tư: giải phóng dây chuyền có thể tốn thời gian

Khi count của một object về 0, runtime có thể hủy object ngay và release các strong reference mà nó sở hữu. Việc đó có thể khiến object khác về 0, rồi tiếp tục hủy.

Một chuỗi object rất dài có thể tạo ra:

- Thời gian hủy kéo dài ngay tại thao tác release cuối.
- Call stack sâu nếu destructor/release đệ quy.
- Độ trễ không mong muốn trên thread đang xử lý request.
- Deadlock hoặc reentrancy nếu destructor gọi callback hoặc lấy khóa.
- Burst deallocation làm allocator phải xử lý nhiều block cùng lúc.

Một số runtime dùng cơ chế deferred destruction, queue giải phóng hoặc iterative release để kiểm soát độ sâu và thời điểm. Những cách đó thay đổi thời điểm thu hồi nhưng không tự giải quyết chu trình.

## 13. Giới hạn thứ năm: finalizer và tài nguyên bên ngoài

Reference count về 0 có thể kích hoạt destructor hoặc finalizer. Nhưng không nên đồng nhất **thu hồi object trong RAM** với **đóng tài nguyên bên ngoài đúng lúc**.

Một object có thể giữ:

- File handle.
- Socket hoặc kết nối mạng.
- Database transaction.
- Khóa hệ thống.
- Tài nguyên thiết bị.
- Subscription hoặc callback đăng ký với host.

Nếu object nằm trong chu trình, destructor có thể không được gọi khi ứng dụng kỳ vọng. Ngay cả khi RC thu hồi đúng lúc, destructor có thể chạy trên thread không phù hợp hoặc trong một ngữ cảnh đang giữ khóa.

Với tài nguyên cần đóng có kiểm soát, nên có giao thức lifetime tường minh như close/dispose, scope-based cleanup, lease hoặc supervisor. Destructor/finalizer có thể là lớp bảo vệ bổ sung, không nên là cơ chế duy nhất để bảo đảm side effect quan trọng.

## 14. Cách phá chu trình bằng thiết kế ownership

Giải pháp đầu tiên thường là thiết kế lại đồ thị strong reference để ownership không tạo chu trình ngoài ý muốn.

### 14.1. Một chiều sở hữu, một chiều quan sát

Parent giữ Child bằng strong reference; Child giữ Parent bằng weak reference. Đây là mô hình thường gặp trong cây giao diện hoặc cấu trúc component.

### 14.2. Dùng ID thay cho back-reference mạnh

Thay vì Child giữ Parent object, Child lưu Parent ID rồi tra cứu qua registry khi cần. Registry cần quản lý lifetime và xử lý trường hợp ID không còn tồn tại.

### 14.3. Tách publisher khỏi observer

Publisher có thể lưu observer bằng weak reference hoặc subscription token. Khi observer bị hủy, đăng ký được loại bỏ hoặc tự hết hiệu lực. Cần tránh publisher giữ callback mạnh mà callback lại giữ publisher.

### 14.4. Hủy liên kết khi kết thúc vòng đời

Khi đóng session, document hoặc component, ứng dụng có thể gọi detach/unsubscribe/clear để bỏ các cạnh strong. Thao tác này nên idempotent và được gọi trong shutdown/error path.

~~~text
close_component(component):
    component.stop_accepting_events()
    component.publisher.unsubscribe(component.subscription)
    component.parent = null
    component.children.clear()
    component.release_owned_resources()
    component.mark_closed()
~~~

Đây là giả mã minh họa. Nếu component còn được sử dụng ở nơi khác, cần đồng bộ và kiểm tra ownership trước khi xóa liên kết.

## 15. Giải pháp thứ hai: tracing garbage collection

**Tracing garbage collection (GC)** xác định object còn sống bằng cách bắt đầu từ những root được runtime xem là có thể truy cập, rồi lần theo các reference mạnh. Object không reachable từ bất kỳ root nào có thể được thu hồi, kể cả khi các object đó tạo thành chu trình.

~~~mermaid
flowchart TD
    R["GC roots"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    X["Object X"]
    Y["Object Y"]
    R --> A
    A --> B
    B --> A
    X --> Y
    Y --> X
    style X fill:#fdd,stroke:#b44
    style Y fill:#fdd,stroke:#b44
~~~

Trong sơ đồ, chu trình A–B vẫn reachable từ root nên được giữ lại. Chu trình X–Y không reachable từ root nên tracing collector có thể thu hồi cả nhóm.

So với RC đơn thuần:

- Tracing GC có thể thu hồi chu trình unreachable.
- RC có thể thu hồi object acyclic ngay khi count về 0.
- Tracing GC thường phải thực hiện các pha duyệt/đánh dấu và có thể cần pause hoặc concurrent coordination.
- RC tạo chi phí cập nhật reference; tracing GC tạo chi phí quét và quản lý heap theo chu kỳ.

Không có phương pháp nào miễn phí. Một số runtime kết hợp RC với tracing cycle collector để lấy ưu điểm của cả hai.

## 16. Giải pháp thứ ba: cycle collector kết hợp reference counting

Một **cycle collector** tìm các nhóm object có thể đang giữ nhau bằng strong reference nhưng không còn owner bên ngoài. Nó bổ sung khả năng thu gom chu trình mà bộ đếm thông thường không xử lý được.

Một cách giải thích khái niệm là:

1. Chọn một nhóm object có khả năng tạo chu trình làm ứng viên.
2. Xem các strong reference nội bộ trong nhóm.
3. Phân biệt count đến từ cạnh nội bộ với count đến từ owner bên ngoài.
4. Nếu vẫn có strong reference bên ngoài, giữ nhóm object.
5. Nếu không còn owner bên ngoài và toàn bộ nhóm không reachable theo quy tắc collector, thu hồi nhóm theo một quy trình an toàn.

Đây là ý tưởng **trial deletion** ở mức khái niệm; thuật toán thực tế có thể phức tạp hơn, cần xử lý concurrent mutation, finalizer và object graph lớn.

| Cơ chế | Cách thu hồi | Chu trình unreachable |
| --- | --- | --- |
| RC đơn thuần | Hủy khi strong count về 0. | Không tự thu hồi. |
| Tracing GC | Đánh dấu từ roots, thu hồi object không reachable. | Thu hồi được. |
| RC + cycle collector | RC xử lý object thường; collector bổ sung phát hiện chu trình. | Có thể thu hồi theo chu kỳ quét. |
| Ownership/region discipline | Thiết kế lifetime và vùng thu hồi theo cấu trúc. | Tránh hoặc thu hồi cả vùng theo quy ước. |

Cycle collector không nhất thiết quét toàn heap liên tục. Một số hệ thống chỉ kiểm tra ứng viên khi count giảm nhưng chưa về 0, hoặc theo chu kỳ và chính sách riêng.

## 17. Giải pháp thứ tư: ownership, lifetime và vùng nhớ

Thay vì dựa vào shared ownership rộng khắp, có thể thiết kế quan hệ sở hữu rõ ràng:

- Một thành phần sở hữu object; thành phần khác chỉ mượn hoặc quan sát.
- Dùng ownership transfer khi chuyển công việc sang worker.
- Dùng scope/region để thu hồi một nhóm object cùng lúc.
- Dùng arena cho dữ liệu có vòng đời chung.
- Dùng handle/ID thay vì giữ reference mạnh xuyên qua nhiều thành phần.
- Hạn chế các liên kết hai chiều nếu không có nhu cầu thực.

### 17.1. Region hoặc arena lifetime

Nếu nhiều object chỉ cần sống trong cùng một giai đoạn, có thể cấp phát chúng trong một region rồi giải phóng cả vùng khi giai đoạn kết thúc. Cách này giảm số lần quản lý từng object và tránh nhiều quan hệ ownership chéo.

Đánh đổi: object không thể sống lâu hơn region; cần bảo đảm không còn reference tới vùng đã giải phóng. Region không tự giải quyết mọi chu trình, nhưng có thể làm lifetime dễ dự đoán hơn nếu ranh giới vùng được chọn đúng.

### 17.2. Ownership transfer

Khi một task chuyển sang worker, có thể chuyển quyền sở hữu object thay vì tạo nhiều strong reference dùng chung. Sau khi chuyển, bên gửi không tiếp tục sử dụng object trừ khi hợp đồng cho phép.

Cách này giảm aliasing và làm rõ ai phải release, nhưng cần cơ chế truyền quyền an toàn và xử lý trường hợp gửi thất bại hoặc task bị hủy.

## 18. Những chu trình thường xuất hiện trong phần mềm

| Mẫu quan hệ | Cách chu trình hình thành | Hướng thiết kế cần xem xét |
| --- | --- | --- |
| **Parent–child** | Parent giữ Child; Child giữ Parent mạnh. | Back-reference yếu hoặc ownership một chiều. |
| **Publisher–subscriber** | Publisher giữ callback; callback giữ publisher. | Weak observer, subscription token, unsubscribe. |
| **Cache–entry** | Cache giữ entry; entry giữ cache để tự cập nhật. | Registry yếu, ID hoặc lifecycle detach. |
| **Session–request context** | Session giữ request; request giữ session. | Giới hạn lifetime, xóa liên kết sau request. |
| **Graph node** | Node giữ neighbor theo hai chiều. | Graph owner riêng, arena hoặc tracing collector. |
| **Task–continuation** | Task giữ continuation; continuation giữ task/context. | Hủy continuation, weak link hoặc cycle collection. |
| **Event loop–callback** | Loop giữ callback; callback giữ object đăng ký vào loop. | Unregister, cancellation và weak capture. |
| **Resource wrapper** | Wrapper giữ manager; manager giữ wrapper trong registry. | Registry không sở hữu hoặc remove khi close. |

Đây là các mẫu rủi ro, không phải khẳng định rằng mọi quan hệ hai chiều đều gây leak. Cần xem object graph thực tế và trạng thái reachable sau khi vòng đời nghiệp vụ kết thúc.

## 19. Cách điều tra nghi ngờ reference cycle

Khi memory tăng dần, không nên kết luận ngay là chu trình tham chiếu. Hãy xác định object nào còn sống, ai giữ nó và tại sao.

Một quy trình điều tra:

1. **Xác định đối tượng tăng:** loại object, số lượng instance, kích thước và thời điểm tạo.
2. **Kiểm tra strong reference count:** count có giảm khi tác vụ kết thúc không?
3. **Xem reference graph:** object nào giữ object nào; có cạnh quay ngược hoặc chu trình không?
4. **Tìm root bên ngoài:** registry, cache, global state, queue, callback hoặc thread có còn giữ nhóm object không?
5. **Phân biệt reachable và unreachable:** chu trình còn được ứng dụng dùng hay chỉ giữ lẫn nhau?
6. **Kiểm tra lifecycle cleanup:** unsubscribe, detach, clear, close hoặc release có được gọi không?
7. **Thử nghiệm có kiểm soát:** kết thúc session, đóng document hoặc xóa cache rồi quan sát object count.
8. **Đánh giá giải pháp:** weak reference, phá chu trình, tracing/cycle collector hoặc thay đổi ownership.

### 19.1. Dữ liệu nên quan sát

| Dữ liệu | Điều nó giúp xác định |
| --- | --- |
| Object count theo loại | Nhóm object nào tăng theo thời gian. |
| Strong/weak reference count | Mức ownership và số observer. |
| Retainer/reference graph | Thành phần nào đang giữ object sống. |
| Allocation stack/creation site | Object được tạo từ đường code nào. |
| Heap snapshot theo thời điểm | Object nào còn tồn tại sau một chu kỳ nghiệp vụ. |
| Cache/registry/listener size | Nguồn giữ object có chủ đích hay bị quên cleanup. |
| Cycle collector statistics | Số ứng viên, chu trình phát hiện và object đã thu hồi nếu runtime cung cấp. |
| Memory trend sau close/dispose | Object có biến mất sau khi vòng đời kết thúc không. |

Một heap snapshot chỉ cho thấy trạng thái tại thời điểm chụp. Để xác định leak, cần so sánh snapshot sau những chu kỳ workload tương đương và hiểu object nào đáng lẽ phải hết vòng đời.

## 20. Ví dụ điều tra: listener giữ lại document

Giả sử một ứng dụng có Document và EventBus:

- Document đăng ký listener với EventBus.
- EventBus giữ callback để phát sự kiện.
- Callback giữ strong reference tới Document để cập nhật giao diện.
- Document khi đóng không unsubscribe.

Đồ thị:

~~~mermaid
flowchart TD
    E["EventBus / registry"] -->|"strong callback"| C["Callback object"]
    C -->|"strong capture"| D["Document"]
    D -->|"strong registration token"| E
~~~

Khi người dùng đóng Document, ứng dụng bỏ tham chiếu từ cửa sổ chính tới Document. Nhưng EventBus vẫn giữ callback, callback giữ Document, Document giữ registration token hoặc EventBus. Nhóm object có thể còn sống.

Cách khắc phục tùy ownership:

- Unsubscribe khi Document đóng.
- Dùng weak capture nếu callback chỉ quan sát Document.
- Dùng subscription object có cleanup tự động theo scope/lifetime.
- Bảo đảm EventBus không giữ observer mạnh nếu không sở hữu observer.
- Thêm kiểm thử mở/đóng document nhiều lần và quan sát listener/object count.

Không nên chỉ ép giảm reference count bằng thao tác thủ công nếu không hiểu ai đang sở hữu object; có thể tạo dangling reference hoặc use-after-free.

## 21. Chọn chiến lược quản lý vòng đời phù hợp

| Chiến lược | Ưu điểm | Hạn chế | Phù hợp khi |
| --- | --- | --- | --- |
| **Reference counting đơn thuần** | Thu hồi object acyclic nhanh; lifetime dễ quan sát. | Không tự thu hồi chu trình unreachable; chi phí retain/release. | Đồ thị ownership chủ yếu một chiều và được kiểm soát. |
| **RC + weak references** | Phá các cạnh không sở hữu, giảm chu trình. | Phải xử lý object đã hết hạn khi upgrade. | Quan hệ observer, parent/back-reference, cache. |
| **RC + cycle collector** | Giữ thu hồi nhanh cho trường hợp thường và xử lý chu trình. | Thêm chi phí và độ phức tạp collector. | Có object graph phức tạp với shared ownership. |
| **Tracing GC** | Thu hồi được nhóm chu trình unreachable. | Có chi phí tracing và đặc tính pause/latency tùy runtime. | Ứng dụng có object graph động, nhiều liên kết. |
| **Ownership/region model** | Lifetime rõ, có thể giảm overhead quản lý từng reference. | Cần thiết kế ranh giới và quy tắc ownership chặt. | Dữ liệu có vòng đời theo scope, task hoặc batch. |
| **Explicit lifecycle** | Kiểm soát cleanup và tài nguyên ngoài rõ ràng. | Dễ quên gọi cleanup nếu thiếu cấu trúc hỗ trợ. | Socket, file, subscription, transaction và service. |

Không có một chiến lược tối ưu cho mọi hệ thống. Một runtime có thể kết hợp nhiều cách: RC cho object chia sẻ, weak reference cho observer, tracing collector cho chu trình, region cho dữ liệu theo batch và close/dispose cho tài nguyên ngoài.

## 22. Các nhầm lẫn cần tránh

**“Count về 0 là cách duy nhất để biết object không còn cần.”** Không. Tracing GC xác định khả năng truy cập từ roots; ownership/region model dùng quy tắc lifetime khác.

**“Mọi chu trình đều là memory leak.”** Không. Chu trình còn reachable từ root vẫn đang được sử dụng và phải được giữ sống.

**“Weak reference giữ object sống nhẹ hơn strong reference.”** Không. Weak reference không giữ object sống; nó chỉ cho phép thử truy cập object nếu object vẫn còn.

**“Atomic reference count làm object thread-safe.”** Không. Nó chỉ có thể bảo vệ thao tác đếm; field và invariant bên trong vẫn cần đồng bộ.

**“Khi object bị release, RAM process sẽ giảm ngay.”** Không. Allocator có thể giữ vùng nhớ để tái sử dụng; số liệu RSS có thể không giảm tương ứng.

**“Destructor luôn chạy đúng lúc để đóng mọi tài nguyên.”** Không. Chu trình có thể ngăn count về 0; finalizer cũng có thể có ngữ nghĩa và thời điểm không phù hợp. Tài nguyên quan trọng cần lifecycle tường minh.

**“Cứ đổi một cạnh strong thành weak là hết leak.”** Không. Nếu cạnh đó là ownership thật, object có thể biến mất quá sớm. Phải xác định quan hệ sở hữu trước.

**“Reference count bằng số biến trong source.”** Không nhất thiết. Runtime có thể tạo reference ẩn, tối ưu move/copy, dùng handle hoặc control block; số đếm phản ánh các strong ownership reference theo implementation.

## 23. Ghi nhớ

Đếm tham chiếu thu hồi object khi strong reference cuối cùng biến mất. Với đồ thị ownership không có chu trình, việc giải phóng một owner có thể kích hoạt cascade release và thu hồi cả chuỗi object.

Giới hạn lớn của RC đơn thuần là **chu trình strong reference unreachable vẫn có count dương**. A giữ B và B giữ A có thể tiếp tục sống dù không còn root bên ngoài. Ngoài ra, RC còn có chi phí cập nhật bộ đếm, vấn đề đồng thời, giải phóng dây chuyền và những giới hạn khi quản lý tài nguyên ngoài.

Khi thiết kế hoặc điều tra vòng đời bộ nhớ, hãy:

1. **Phân biệt strong và weak reference:** chỉ strong reference giữ object sống.
2. **Đọc object graph:** xác định cạnh ownership, chu trình và root bên ngoài.
3. **Phân biệt reachable cycle với unreachable cycle:** không thu hồi object còn được sử dụng.
4. **Chọn cách xử lý đúng:** phá liên kết khi kết thúc, dùng weak reference cho quan hệ quan sát, cycle collector/tracing GC hoặc mô hình ownership/region.
5. **Quản lý tài nguyên tường minh:** không phụ thuộc duy nhất vào thời điểm destructor/finalizer.
6. **Đo và xác minh:** so sánh object count, reference graph, heap snapshot và memory trend sau các chu kỳ nghiệp vụ.

Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình. Mấu chốt là hiểu **ai giữ object sống, quan hệ nào thực sự là ownership, và cơ chế nào thu hồi được một nhóm object khi vòng đời của chúng kết thúc**.
