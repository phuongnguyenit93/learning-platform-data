# Loại nút không sử dụng và tính toán lặp

Một dataflow graph có thể chứa những node không còn đóng góp vào kết quả quan sát được. Điều này xảy ra khi một nhánh pipeline bị bỏ, một output không còn được consumer dùng, hoặc một lần refactor để lại phép tính trung gian không có downstream cần đến. Đồ thị cũng có thể chứa nhiều node thực hiện cùng một phép tính trên cùng một phiên bản input, khiến CPU, I/O và bộ nhớ bị tiêu tốn lặp lại.

Hai kỹ thuật tối ưu quan trọng giải quyết hai vấn đề này:

- **Loại bỏ node không sử dụng (dead node elimination/dead code elimination):** bỏ những node không thể ảnh hưởng tới output hoặc side effect được yêu cầu.
- **Loại bỏ tính toán lặp (common subexpression elimination – CSE):** nhận diện các phép tính tương đương và chia sẻ một kết quả chung thay vì thực hiện nhiều lần.

Cả hai đều là phép biến đổi đồ thị. Chúng có thể giảm số node, số lần thực thi, lượng dữ liệu trung gian và áp lực lên scheduler. Nhưng chỉ được áp dụng khi giữ nguyên ngữ nghĩa. Một node không nối tới output dữ liệu vẫn có thể ghi audit, phát metric, cập nhật state hoặc gửi thông báo; một phép tính có cùng tên chưa chắc tương đương nếu cấu hình, phiên bản input hoặc side effect khác nhau.

Bài học thuộc chương **Tối ưu đồ thị** của module DATAFLOW_PROGRAMMING. Trọng tâm là tìm node còn sống từ các output quan sát được, bảo toàn node có side effect, hợp nhất biểu thức thuần tương đương, đánh giá chi phí chia sẻ kết quả và kiểm thử để bảo đảm graph sau tối ưu vẫn cho hành vi đúng.

## 1. Vì sao đồ thị cần được tinh giản?

Giả sử một pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    I["Order events"] --> N["Normalize"]
    N --> V["Validate"]
    V --> T["Calculate total"]
    T --> O["Order output"]
    N --> D["Debug formatting"]
    D --> X["Old debug sink"]
    T --> R["Revenue report"]
    T --> A["Audit write"]
~~~

Nếu old debug sink đã bị gỡ khỏi sản phẩm, nhánh Debug formatting không còn đóng góp vào output cần thiết. Runtime vẫn có thể tiếp tục parse, format và cấp phát object cho nhánh này nếu graph không được tối ưu.

Nếu Revenue report và Order output cùng cần một phép tính Calculate total với cùng input và cấu hình, việc tạo hai node độc lập có thể khiến phép tính chạy hai lần.

Các tác động thường gặp:
- CPU bị dùng cho nhánh không còn consumer.
- I/O và network request bị lặp.
- Nhiều intermediate object làm tăng garbage collection.
- Scheduler quản lý nhiều node và edge hơn cần thiết.
- Checkpoint hoặc materialization chứa state không còn giá trị.
- Tăng độ trễ do queue, backpressure và contention.
- Chi phí vận hành khó dự đoán khi graph được tạo động.

Tối ưu graph nhằm loại bỏ công việc không cần thiết và chia sẻ công việc có thể dùng chung, trong khi giữ nguyên output và các hiệu ứng được cam kết.

## 2. Mô hình graph và hướng duyệt

Trong bài này, cạnh có hướng từ upstream sang downstream:

~~~text
input -> transform -> consumer
~~~

Một node downstream phụ thuộc vào các node upstream nối tới nó. Output sink là điểm mà kết quả rời khỏi graph để đi tới người dùng, database, message broker, file hoặc một hệ thống khác.

Để loại node không sử dụng, ta bắt đầu từ các điểm có thể quan sát và đi ngược theo dependency:
- Output được yêu cầu là một root.
- Node có side effect cần được thực thi cũng là một root.
- Mọi dependency upstream của các root đều cần được giữ.
- Node không được thăm tới là ứng viên loại bỏ.

~~~mermaid
flowchart BT
    O["Observable output"] --> C["Transform C"]
    C --> A["Input A"]
    C --> B["Input B"]
    X["Unused transform"] --> Y["Unused result"]
    S["Required side effect"] --> D["Audit input"]
~~~

Chiều tính toán đi từ upstream tới downstream, nhưng chiều tìm node còn sống đi từ root ngược về dependency. Với graph DAG, có thể duyệt DFS hoặc BFS. Dùng tập visited để tránh đi lặp qua node có nhiều đường phụ thuộc.

## 3. Node còn sống và node không sử dụng

Một node được xem là **live** nếu nó có thể ảnh hưởng tới ít nhất một output hoặc side effect nằm trong hợp đồng thực thi.

Một node là **dead** khi không có đường phụ thuộc từ node đó tới bất kỳ root quan sát nào, và nó không tạo side effect cần giữ.

| Trường hợp | Có giữ node không? | Lý do |
|---|---|---|
| Nằm trên đường tới output được yêu cầu | Có | Giá trị ảnh hưởng kết quả |
| Là output sink được yêu cầu | Có | Đây là kết quả quan sát được |
| Ghi audit bắt buộc | Có | Side effect là một phần hợp đồng |
| Phát metric bắt buộc cho vận hành | Theo hợp đồng | Có thể là hiệu ứng quan sát được |
| Chỉ tạo giá trị không có consumer | Không | Kết quả không được sử dụng |
| Nhánh debug đã tắt và không có side effect cần giữ | Không | Không ảnh hưởng hành vi yêu cầu |
| Node stateful có timer/trigger còn hoạt động | Thường phải giữ | Có thể tạo output hoặc thay đổi state về sau |

Không nên định nghĩa live chỉ bằng việc node có downstream edge. Một output sink thường không có downstream nhưng vẫn phải được giữ. Ngược lại, một node có downstream nhưng toàn bộ nhánh đó không nối tới output nào vẫn có thể dead.

## 4. Observable roots: bắt đầu từ nơi nào?

Tập root quyết định kết quả của dead node elimination. Nếu tập này thiếu, optimizer có thể xóa công việc mà người dùng hoặc hệ thống vẫn cần.

Root thường gồm:
- Sink được cấu hình và bật.
- Output mà API hoặc query plan yêu cầu.
- Side effect được cam kết: ghi database, phát event, gửi notification.
- State transition phải tồn tại dù chưa phát output ngay.
- Timer, trigger hoặc callback có thể tạo hiệu ứng về sau.
- Diagnostic/metrics nếu chúng là một phần hợp đồng vận hành.

Một graph có thể có nhiều chế độ chạy. Ví dụ, chế độ production không cần debug output nhưng chế độ audit cần giữ audit branch. Tập root phải được tính theo cấu hình và quyền truy cập của lần chạy cụ thể.

Nếu output có thể được yêu cầu động, optimizer cần giữ đủ graph để phục vụ các output hợp lệ hoặc tạo plan riêng cho từng yêu cầu. Không được prune vĩnh viễn một nhánh chỉ vì lần chạy hiện tại chưa đọc nó nếu runtime cho phép consumer đăng ký sau đó.

## 5. Dead node elimination: thuật toán reachability ngược

Thuật toán khái niệm:

~~~text
live = empty set
worklist = observable roots

while worklist is not empty:
    node = remove one item from worklist

    if node is already in live:
        continue

    add node to live

    for each dependency of node:
        add dependency to worklist

optimizedGraph = originalGraph restricted to live nodes
~~~

Nếu graph có V node và E edge, traversal có độ phức tạp O(V + E) khi duyệt toàn graph. Khi chỉ một phần nhỏ graph được giữ, công việc thực tế tỷ lệ với vùng reachable ngược từ roots.

Thuật toán cần adjacency list hoặc cách truy cập nhanh tập dependency của mỗi node. Sau khi tìm live set, tạo graph mới chỉ gồm các node và edge giữa các node được giữ.

### Ví dụ

~~~mermaid
flowchart LR
    A["price"] --> C["subtotal"]
    B["quantity"] --> C
    C --> D["total"]
    D --> O["output"]
    A --> X["debug format"]
    X --> Y["unused sink"]
~~~

Bắt đầu từ output:
- Giữ output.
- Giữ total vì output cần total.
- Giữ subtotal vì total cần subtotal.
- Giữ price và quantity vì subtotal cần hai input.
- Không có đường từ debug format tới output được yêu cầu, nên loại debug format và unused sink nếu sink đó không còn được bật.
## 6. Bảo toàn side effect và node không thuần

Dead code elimination an toàn nhất với phép tính thuần (pure computation): cùng input và cùng cấu hình luôn tạo cùng output, không thay đổi trạng thái bên ngoài.

Các node sau thường có side effect hoặc có thể quan sát được:
- Ghi database hoặc object storage.
- Publish message.
- Gửi email hoặc gọi HTTP.
- Cập nhật counter/state bên ngoài.
- Ghi audit log.
- Đăng ký timer hoặc subscription.
- Phát metric/tracing nếu metric đó là một phần yêu cầu vận hành.

Một node không nối tới data output vẫn có thể phải chạy vì side effect. Do đó optimizer nên phân biệt:
- **Data dependency:** quan hệ cần để tính giá trị.
- **Effect dependency:** quan hệ cần để giữ thứ tự hoặc bảo toàn hiệu ứng.
- **Control dependency:** điều kiện quyết định một node có được chạy hay không.

Có thể xem side-effect node như một root độc lập, sau đó giữ toàn bộ upstream dependency của nó. Nếu hiệu ứng phải xảy ra sau một node khác, graph cũng phải giữ cạnh thứ tự tương ứng.

Không nên xóa một node chỉ vì kết quả trả về của nó không được đọc. Ví dụ gọi hàm gửi thanh toán trả về mã xác nhận nhưng consumer bỏ qua mã đó; thao tác thanh toán vẫn là side effect.

## 7. Stateful operator và timer làm phức tạp liveness

Node stateful có thể tạo output trong tương lai dù hiện tại chưa có downstream data edge rõ ràng. Ví dụ:
- Window operator giữ aggregate và phát khi watermark đến.
- Session operator giữ timer inactivity.
- Dedup operator giữ key để chặn retry.
- Join operator giữ bản ghi chờ phía còn lại.
- Feedback operator giữ state cho vòng lặp kế tiếp.

Khi prune, phải xét cả khả năng phát output tương lai và state lifecycle. Nếu một timer có thể gọi callback tới sink, node đó còn sống. Nếu state chỉ tồn tại cho một nhánh output đã bị gỡ và không có side effect, state có thể được loại cùng nhánh sau khi bảo đảm không còn callback đang chờ.

Với graph đang chạy, pruning cần một ranh giới an toàn:
1. Ngừng nhận công việc mới cho vùng graph sẽ thay đổi.
2. Xử lý hoặc hủy timer/subscription theo chính sách.
3. Chờ in-flight task hoàn tất hoặc hủy an toàn.
4. Cập nhật graph và state ownership.
5. Giải phóng state/cache của node bị loại.

Chỉ xóa node khỏi adjacency map trong khi callback vẫn có thể chạy sẽ tạo lỗi use-after-dispose hoặc side effect sau khi nhánh đã bị gỡ.

## 8. Common subexpression elimination là gì?

CSE tìm các node thực hiện cùng một phép tính trên cùng dependency và cùng cấu hình, rồi thay nhiều node bằng một node dùng chung.

Ví dụ:

~~~text
subtotalA = price * quantity
subtotalB = price * quantity
tax       = subtotalA * taxRate
total     = subtotalA + tax
summary   = formatCurrency(subtotalB)
~~~

Hai node subtotalA và subtotalB tương đương nếu:
- Cùng phép toán multiply.
- Cùng input price và quantity.
- Cùng kiểu dữ liệu, precision và cấu hình.
- Cùng snapshot/version của các input.
- Phép tính thuần và có thể chia sẻ kết quả.

Sau CSE:

~~~text
subtotal = price * quantity
tax      = subtotal * taxRate
total    = subtotal + tax
summary  = formatCurrency(subtotal)
~~~

Graph giảm một node tính toán và một lần thực thi. Các consumer cùng đọc một kết quả canonical.

~~~mermaid
flowchart TD
    P["price"] --> M["multiply"]
    Q["quantity"] --> M
    M --> T["tax"]
    M --> O["total"]
    M --> S["summary"]
~~~

CSE không chỉ là cache kết quả. Nó là phép biến đổi topology: hai node được hợp nhất thành một node chung. Cache có thể giữ nhiều kết quả theo key/version; CSE xác định ngay trong graph rằng các consumer đang yêu cầu cùng một biểu thức.

## 9. Điều kiện để hai phép tính được xem là tương đương

Không nên so sánh chỉ theo tên operator. Một signature đủ an toàn thường bao gồm:

| Thành phần | Vì sao cần? |
|---|---|
| Operator/function identity | Phân biệt phép toán |
| Canonical input identities | Cùng nguồn dữ liệu và thứ tự đầu vào |
| Parameters/configuration | Precision, locale, filter, timeout, mode |
| Input/source versions | Không dùng chung kết quả từ snapshot khác |
| Data type/schema | Tránh gộp phép tính có kiểu hoặc schema khác |
| Execution semantics | Null handling, overflow, rounding, timezone |
| UDF/model version | Logic tùy chỉnh có thể đổi qua deployment |
| Security/tenant context | Không chia sẻ kết quả qua ranh giới quyền truy cập |
| Side-effect/purity metadata | Chỉ gộp computation được phép chia sẻ |

Ví dụ multiply số nguyên 64-bit và multiply decimal có rounding khác nhau không thể gộp chỉ vì cùng tên multiply. Hai query cùng SQL nhưng chạy trên hai transaction snapshot khác nhau cũng không nhất thiết tương đương.

Một signature thiếu cấu hình hoặc source version có thể khiến optimizer hợp nhất sai và trả dữ liệu của một context cho context khác.

## 10. Pure, deterministic và idempotent không đồng nghĩa

Ba thuộc tính này cần phân biệt:

- **Pure:** kết quả chỉ phụ thuộc input, không tạo side effect quan sát được.
- **Deterministic:** cùng input và cùng context tạo cùng output.
- **Idempotent:** thực hiện lặp lại không làm thay đổi hiệu ứng cuối sau lần đầu.

CSE thường cần một phép tính thuần và xác định trong execution context đã chọn. Idempotency riêng lẻ không đủ.

Ví dụ:
- Gọi API GET có thể không thay đổi remote state nhưng trả kết quả khác theo thời gian; không deterministic nếu response không được version hóa.
- Ghi một giá trị cố định hai lần có thể idempotent nhưng vẫn là side effect và số lần ghi có thể được quan sát qua audit.
- Hàm đọc đồng hồ trả thời gian khác nhau mỗi lần; không thể hợp nhất hai lần gọi thành một kết quả.
- Hàm random tạo hai giá trị khác nhau; không thể thay bằng một lần gọi nếu hai consumer cần hai mẫu độc lập.

Muốn tối ưu các phép tính như đọc giá hoặc thời gian, hãy đưa snapshot/token/timestamp thành input tường minh để phép tính trở nên deterministic theo version đó.

## 11. Thứ tự đầu vào và phép toán giao hoán

Với phép toán không giao hoán, thứ tự dependency là một phần signature:

~~~text
subtract(A, B) != subtract(B, A)
concat(A, B) != concat(B, A)
~~~

Với phép toán giao hoán như integer addition trong miền không overflow, có thể canonicalize thứ tự input để nhận ra:

~~~text
add(A, B) == add(B, A)
~~~

Nhưng không nên tự động sắp xếp input cho mọi operator. Floating-point addition không có tính kết hợp chính xác do rounding; phép toán decimal có precision/scale; UDF có thể quan sát thứ tự argument. CSE cần dựa trên semantics được khai báo của operator, không dựa trên phỏng đoán tên hàm.

Một optimizer có thể có metadata như **commutative=true** hoặc một canonicalization function do operator cung cấp. Nếu không có metadata, giữ nguyên thứ tự input trong signature là lựa chọn an toàn hơn.

## 12. Hash-consing và xây dựng canonical node

Một cách triển khai CSE là **hash-consing**:
1. Duyệt graph theo topological order.
2. Canonicalize các dependency đã được hợp nhất.
3. Tạo signature từ operator, config và canonical inputs.
4. Tra signature trong bảng intern.
5. Nếu đã có node cùng signature, ánh xạ node hiện tại tới node canonical.
6. Nếu chưa có, lưu node hiện tại làm canonical.
7. Viết lại các cạnh downstream để trỏ tới node canonical.

~~~mermaid
flowchart TD
    N["Visit node"] --> I["Rewrite inputs to canonical nodes"]
    I --> H["Build expression signature"]
    H --> Q{"Signature exists?"}
    Q -->|Yes| M["Map to existing canonical node"]
    Q -->|No| C["Register this node"]
    M --> D["Continue to downstream"]
    C --> D
~~~

Với DAG, topological order bảo đảm các dependency đã được canonicalize trước khi xử lý node downstream. Nếu graph có cycle, cần xử lý strongly connected component hoặc một mô hình fixed-point riêng; không áp dụng thuật toán DAG một cách trực tiếp.

Cần cập nhật cả:
- Danh sách node.
- Input edge của downstream.
- Output root reference.
- Reverse dependency index.
- State/cache ownership nếu runtime đang chạy.
- Metadata lineage và tracing nếu chúng cần giữ identity cũ.

## 13. Dead node elimination và CSE nên chạy theo thứ tự nào?

Một pipeline tối ưu phổ biến:

1. Xây graph và xác định output/effect roots.
2. Validate schema, type và dependency.
3. Loại node không reachable từ roots.
4. Canonicalize biểu thức và hợp nhất computation thuần trùng lặp.
5. Có thể thực hiện constant folding hoặc simplify expression nếu semantics cho phép.
6. Loại lại node trở thành dead sau các phép rewrite.
7. Kiểm tra graph, side effect và output mapping.
8. Lập lịch, phân vùng và cấp tài nguyên cho graph mới.

Pruning trước CSE tránh phân tích các nhánh đã dead. Sau khi hợp nhất, một số node cũ không còn được tham chiếu; bước prune cuối có thể dọn metadata dư. Thứ tự cụ thể phụ thuộc optimizer, nhưng phải bảo đảm roots và effect semantics được giữ xuyên suốt.
## 14. Constant folding và các phép tối ưu liên quan

Ngoài hai kỹ thuật chính, graph optimizer có thể áp dụng một số phép biến đổi:

- **Constant folding:** tính trước biểu thức chỉ gồm hằng số.
- **Constant propagation:** truyền giá trị hằng qua các node có thể suy luận.
- **Identity elimination:** loại phép toán trung tính như cộng 0 nếu kiểu dữ liệu cho phép.
- **Operator fusion:** gộp các transform nhỏ để giảm intermediate materialization.
- **Projection/filter pushdown:** đẩy chọn cột hoặc lọc dữ liệu về gần source.
- **Subgraph reuse:** chia sẻ một DAG con giữa nhiều output.

Ví dụ:

~~~text
x = input * 1
y = x + 0
z = 2 * 3
~~~

Trong miền số học và kiểu dữ liệu tương ứng, optimizer có thể rút gọn x thành input, y thành input và z thành hằng số 6.

Nhưng phải xét overflow, null, floating-point, exception và side effect. Một phép chia cho 0 có thể ném lỗi; bỏ nó chỉ vì kết quả không dùng có thể thay đổi hành vi nếu exception là một phần hợp đồng. Compiler/runtime cần quy định exception của dead expression có được quan sát hay không.

## 15. Chi phí của chia sẻ kết quả

CSE giảm phép tính lặp nhưng làm tăng fan-out của node canonical. Một node dùng chung có thể trở thành điểm nóng.

Cần cân nhắc:
- Chi phí tính một lần so với nhiều lần.
- Kích thước kết quả được giữ.
- Số consumer và pattern truy cập.
- Chi phí network nếu consumer nằm ở worker khác.
- Backpressure từ một consumer chậm.
- Khả năng materialize kết quả để consumer đọc độc lập.
- Thời gian sống của kết quả và thời điểm invalidation.

Một heuristic đơn giản:

~~~text
benefit ≈ (duplicateExecutionsRemoved * computeCost)
          - sharingCost
          - materializationCost
          - coordinationCost
~~~

Nếu node chỉ thực hiện phép cộng nhỏ nhưng output rất lớn và consumer nằm trên nhiều máy, chia sẻ có thể tốn network và storage hơn tính lại tại chỗ. Nếu node thực hiện join đắt tiền và output nhỏ, chia sẻ thường có lợi.

Không phải mọi duplicate expression đều cần hợp nhất. Optimizer có thể giữ hai bản tính toán riêng khi parallelism, locality hoặc isolation đem lại lợi ích lớn hơn chi phí lặp.

## 16. Shared node, concurrency và backpressure

Khi nhiều consumer đọc cùng một node canonical, runtime cần xác định cách phân phối kết quả:
- Một computation tạo immutable result rồi nhiều consumer cùng đọc.
- Một materialized result được ghi vào storage và consumer đọc theo cursor riêng.
- Một stream được multicast với buffer/backpressure policy.
- Mỗi consumer có thể yêu cầu recompute riêng nếu kết quả không thể chia sẻ an toàn.

Một consumer chậm có thể làm buffer của shared stream tăng. Nếu runtime dùng một queue chung, consumer chậm có thể gây backpressure cho tất cả nhánh. Nếu dùng queue riêng, memory có thể tăng theo số consumer.

Cần chọn semantics:
- **Broadcast:** mọi consumer nhận cùng phần tử.
- **Competing consumers:** mỗi phần tử chỉ tới một consumer.
- **Replayable materialization:** consumer có cursor độc lập.
- **Bounded multicast:** buffer có giới hạn và chính sách khi consumer tụt quá xa.

CSE quyết định chia sẻ phép tính; runtime vẫn phải thiết kế fan-out và flow control phù hợp.

## 17. Dynamic graph và điều kiện chạy theo dữ liệu

Một graph có thể được thay đổi theo cấu hình hoặc dữ liệu:
- Một nhánh chỉ được tạo khi feature flag bật.
- Một query chọn cột theo request.
- Một node chọn model theo tenant.
- Một workflow sinh subgraph tại runtime.

Nếu optimizer prune theo một giá trị điều kiện tạm thời, nó có thể xóa nhánh cần thiết ở lần chạy sau. Có hai cách:
- Tối ưu graph chuyên biệt theo một execution/config snapshot.
- Giữ graph tổng quát và chỉ chọn nhánh khi evaluate.

Mỗi graph chuyên biệt phải gắn với config/version làm căn cứ tối ưu. Khi feature flag, schema hoặc policy thay đổi, cần tạo graph version mới và không dùng cache canonical của version cũ.

Dynamic dependency cũng ảnh hưởng CSE: hai node có thể chỉ tương đương trên một nhánh đang hoạt động. Nếu dependency set thay đổi, signature và canonical mapping phải được tính lại an toàn.

## 18. Stateful node, nondeterminism và ranh giới tối ưu

Không nên CSE hai stateful operator chỉ vì chúng có cùng tên và input. Hai operator có thể sở hữu state riêng, timer riêng, checkpoint identity riêng hoặc lịch sử xử lý khác nhau.

Ví dụ:
- Hai cửa sổ aggregate có cùng key nhưng window boundary khác.
- Hai dedup node có retention khác nhau.
- Hai retry operator có counter và backoff state độc lập.
- Hai node random cần tạo mẫu độc lập.
- Hai HTTP request có thể trả response khác nhau.

Một số stateful computation có thể chia sẻ nếu framework chứng minh cùng state semantics, cùng key space, cùng version và cùng lifecycle. Đây là tối ưu chuyên sâu, không phải CSE thuần trên expression.

Ranh giới an toàn:
- CSE ưu tiên pure, deterministic computation.
- Stateful node cần equivalence proof bao gồm state schema/lifecycle.
- Side-effect node không được gộp nếu việc giảm số lần thực hiện làm đổi hành vi.
- Nondeterministic node phải giữ riêng hoặc nhận seed/snapshot làm input rõ ràng.

## 19. Tối ưu trên graph phân tán

Trong graph phân tán, hai computation giống nhau có thể nằm ở hai worker khác nhau. Hợp nhất chúng có thể giảm CPU nhưng tạo network transfer hoặc shared-service bottleneck.

Các câu hỏi cần đánh giá:
- Input của hai node có cùng partition và source version không?
- Kết quả canonical nằm ở worker nào?
- Consumer khác worker phải kéo kết quả qua network bao nhiêu lần?
- Có cần replicate materialized result không?
- Việc chia sẻ có làm tăng latency do remote dependency không?
- Nếu canonical worker fail, node nào sở hữu state và checkpoint?
- Topology version mới có còn tham chiếu node canonical cũ không?

Một optimizer phân tán có thể ưu tiên local CSE trong cùng worker trước, rồi cân nhắc global CSE khi tiết kiệm computation lớn hơn network và coordination cost. Dead node elimination cũng phải tính output ở các worker khác và side effect được route qua graph.
## 20. Ví dụ Java 17: prune node dead và hợp nhất phép tính lặp

Ví dụ dưới đây mô hình hóa một DAG nhỏ. Graph có hai phép nhân giống nhau tạo subtotal, một nhánh debug không còn output sử dụng và một node audit có side effect. Optimizer sẽ:
1. Giữ các node reachable ngược từ output và side-effect root.
2. Loại nhánh debug dead.
3. Hợp nhất hai phép tính subtotal thuần có cùng input và cấu hình.
4. Viết lại downstream để summary dùng node subtotal canonical.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class GraphOptimizationDemo {
    static final class Node {
        final String id;
        final String op;
        final String configKey;
        final List<Node> inputs;
        final boolean pure;
        final boolean sideEffect;

        Node(String id, String op, String configKey,
             List<Node> inputs, boolean pure, boolean sideEffect) {
            this.id = id;
            this.op = op;
            this.configKey = configKey;
            this.inputs = List.copyOf(inputs);
            this.pure = pure;
            this.sideEffect = sideEffect;
        }
    }

    record Graph(List<Node> nodes, List<Node> outputs) {
        Graph {
            nodes = List.copyOf(nodes);
            outputs = List.copyOf(outputs);
        }
    }

    record Signature(String op, String configKey, List<String> inputIds) {}

    static Graph pruneDeadNodes(Graph graph) {
        Set<Node> live = Collections.newSetFromMap(new IdentityHashMap<>());
        Deque<Node> worklist = new ArrayDeque<>(graph.outputs);

        // Side effect là observable root dù không nối tới data output.
        for (Node node : graph.nodes) {
            if (node.sideEffect) {
                worklist.addLast(node);
            }
        }

        while (!worklist.isEmpty()) {
            Node current = worklist.removeFirst();
            if (!live.add(current)) {
                continue;
            }

            // Đi ngược từ consumer về tất cả dependency.
            worklist.addAll(current.inputs);
        }

        List<Node> kept = graph.nodes.stream()
                .filter(live::contains)
                .toList();

        return new Graph(kept, graph.outputs);
    }

    static Graph mergeCommonSubexpressions(Graph graph) {
        Map<Node, Node> canonical = new IdentityHashMap<>();
        Map<Signature, Node> interned = new LinkedHashMap<>();
        List<Node> rewrittenNodes = new ArrayList<>();

        // graph.nodes phải được cung cấp theo topological order.
        for (Node original : graph.nodes) {
            List<Node> rewrittenInputs = original.inputs.stream()
                    .map(input -> canonical.getOrDefault(input, input))
                    .toList();

            Node rewritten = new Node(
                    original.id,
                    original.op,
                    original.configKey,
                    rewrittenInputs,
                    original.pure,
                    original.sideEffect
            );

            if (original.pure && !original.sideEffect) {
                List<String> inputIds = rewrittenInputs.stream()
                        .map(node -> node.id)
                        .toList();

                Signature signature = new Signature(
                        original.op,
                        original.configKey,
                        inputIds
                );

                Node existing = interned.get(signature);
                if (existing != null) {
                    canonical.put(original, existing);
                } else {
                    interned.put(signature, rewritten);
                    canonical.put(original, rewritten);
                    rewrittenNodes.add(rewritten);
                }
            } else {
                // Source, stateful hoặc effectful node giữ identity riêng.
                canonical.put(original, rewritten);
                rewrittenNodes.add(rewritten);
            }
        }

        List<Node> rewrittenOutputs = graph.outputs.stream()
                .map(canonical::get)
                .toList();

        return new Graph(rewrittenNodes, rewrittenOutputs);
    }

    static List<String> ids(List<Node> nodes) {
        return nodes.stream()
                .map(node -> node.id)
                .toList();
    }

    public static void main(String[] args) {
        Node price = new Node(
                "price", "SOURCE", "decimal-v1",
                List.of(), false, false);
        Node quantity = new Node(
                "quantity", "SOURCE", "integer-v1",
                List.of(), false, false);
        Node taxRate = new Node(
                "taxRate", "SOURCE", "decimal-v1",
                List.of(), false, false);

        Node subtotalA = new Node(
                "subtotalA", "multiply", "decimal-scale-2",
                List.of(price, quantity), true, false);
        Node subtotalB = new Node(
                "subtotalB", "multiply", "decimal-scale-2",
                List.of(price, quantity), true, false);

        Node tax = new Node(
                "tax", "multiply", "decimal-scale-2",
                List.of(subtotalA, taxRate), true, false);
        Node total = new Node(
                "total", "add", "decimal-scale-2",
                List.of(subtotalA, tax), true, false);
        Node summary = new Node(
                "summary", "format-currency", "locale-vi-VN",
                List.of(subtotalB), true, false);

        Node unusedDebug = new Node(
                "unusedDebug", "format-debug", "verbose",
                List.of(price), true, false);
        Node audit = new Node(
                "audit", "audit-write", "ledger-v1",
                List.of(total), false, true);

        Graph original = new Graph(
                List.of(price, quantity, taxRate,
                        subtotalA, subtotalB, tax, total,
                        summary, unusedDebug, audit),
                List.of(total, summary)
        );

        System.out.println("before = " + ids(original.nodes()));

        Graph pruned = pruneDeadNodes(original);
        System.out.println("after prune = " + ids(pruned.nodes()));

        Graph optimized = mergeCommonSubexpressions(pruned);
        System.out.println("after CSE = " + ids(optimized.nodes()));
        System.out.println("outputs = " + ids(optimized.outputs()));

        Node optimizedSummary = optimized.nodes().stream()
                .filter(node -> node.id.equals("summary"))
                .findFirst()
                .orElseThrow();

        System.out.println("summary inputs = "
                + ids(optimizedSummary.inputs));
        System.out.println("audit retained = "
                + optimized.nodes().stream()
                        .anyMatch(node -> node.id.equals("audit")));
    }
}
~~~

Lưu thành **GraphOptimizationDemo.java**, biên dịch bằng **javac GraphOptimizationDemo.java** rồi chạy **java GraphOptimizationDemo** (Java 17 trở lên). Output dự kiến:

~~~text
before = [price, quantity, taxRate, subtotalA, subtotalB, tax, total, summary, unusedDebug, audit]
after prune = [price, quantity, taxRate, subtotalA, subtotalB, tax, total, summary, audit]
after CSE = [price, quantity, taxRate, subtotalA, tax, total, summary, audit]
outputs = [total, summary]
summary inputs = [subtotalA]
audit retained = true
~~~

**Cách đọc ví dụ:**
- Graph ban đầu có nhánh unusedDebug không đi tới output và không tạo side effect; node này bị loại.
- Audit không nối tới output dữ liệu nhưng được giữ vì nó là side-effect root.
- subtotalA và subtotalB có cùng operator, cấu hình và canonical inputs nên được hợp nhất.
- summary được viết lại để đọc subtotalA; không còn tham chiếu subtotalB.
- total và summary vẫn là hai output độc lập.

**Giới hạn:** ví dụ giả định graph là DAG đã sắp theo topological order, mỗi node có identity riêng và cấu hình được đại diện bằng configKey. Nó không thực thi giá trị dữ liệu, không quản lý state/checkpoint, không xử lý graph mutation đồng thời hoặc phân tán. Runtime production cần signature đầy đủ hơn, validate type/schema, quản lý version và cập nhật lineage/reverse index sau rewrite.
## 21. Kiểm thử tính đúng của graph sau tối ưu

Không chỉ kiểm tra số node giảm. Cần chứng minh graph mới giữ nguyên hành vi được quan sát.

Các kiểm thử quan trọng:

1. **Output equivalence:** output trước và sau tối ưu giống nhau với cùng input/version.
2. **Dead branch:** node không reachable bị loại khỏi graph.
3. **Side effect preservation:** audit/write/publish root vẫn tồn tại và giữ thứ tự cần thiết.
4. **Shared expression:** hai node thuần tương đương được map về cùng canonical node.
5. **Config mismatch:** khác precision, locale, schema hoặc UDF version thì không hợp nhất.
6. **Input order:** phép toán không giao hoán không bị đảo dependency.
7. **Source version:** hai snapshot khác nhau không dùng chung cache/node nếu semantics yêu cầu tách.
8. **Stateful nodes:** state, timer và trigger identity không bị gộp ngoài hợp đồng.
9. **Dynamic branch:** graph specialization không xóa nhánh cần cho config/version khác.
10. **Cycle:** optimizer từ chối hoặc xử lý SCC theo chính sách, không lặp vô hạn.
11. **Fan-out:** consumer chậm không làm shared buffer vượt giới hạn.
12. **Topology rewrite:** output roots, reverse index và lineage đều trỏ tới node canonical mới.

Có thể chạy differential test: tạo graph gốc và graph tối ưu với cùng bộ input, so sánh output và danh sách side effect. Với phép toán floating-point, phải xác định equality chính xác hay tolerance; không dùng tolerance để che một phép biến đổi không được phép.

## 22. Metrics để đánh giá hiệu quả

Theo dõi cả mức giảm graph và chi phí runtime:

| Metric | Ý nghĩa |
|---|---|
| Node count before/after | Số node đã loại hoặc hợp nhất |
| Edge count before/after | Mức đơn giản hóa topology |
| Dead node count | Số node bị prune |
| CSE merge count | Số biểu thức được hợp nhất |
| Estimated compute saved | Chi phí tính lặp được loại bỏ |
| Actual execution count | Số lần operator thực sự chạy |
| Shared-node fan-out | Số consumer dùng chung node |
| Materialized bytes | Dung lượng kết quả chia sẻ |
| Recompute/invalidation count | Mức thay đổi làm kết quả cần tính lại |
| Optimization time | Chi phí chạy optimizer |
| Graph build time | Thời gian tạo topology sau rewrite |
| End-to-end latency | Tác động tới latency thực |
| CPU/I/O/network | Tài nguyên tiết kiệm hoặc tăng thêm |
| Checkpoint size | Ảnh hưởng tới state snapshot |

Node count giảm không đồng nghĩa pipeline nhanh hơn. Nếu CSE tạo một shared node ở xa tất cả consumer, network transfer có thể tăng. Nếu pruning đòi hỏi phân tích graph rất lớn mỗi lần config đổi, chi phí optimizer có thể đáng kể. Đo end-to-end theo workload đại diện.

## 23. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Prune chỉ theo output data | Xóa node audit hoặc side effect cần thiết | Thêm effect roots và control dependencies |
| Chỉ kiểm tra node có downstream | Giữ nhánh dead hoặc xóa sink hợp lệ | Reachability ngược từ roots |
| CSE theo tên operator | Hợp nhất phép tính khác config/type | Signature đầy đủ theo semantics |
| Bỏ qua source version | Dùng kết quả từ snapshot cũ | Gắn dependency version vào signature |
| Gộp node nondeterministic | Hai consumer nhận cùng một mẫu/time value ngoài ý muốn | Giữ riêng hoặc đưa seed/time thành input |
| Gộp stateful node chỉ vì cùng code | Trộn state/timer/checkpoint identity | Chỉ gộp khi có equivalence proof |
| Bỏ qua side effect khi xóa node | Mất audit, write hoặc message | Phân loại purity/effect rõ ràng |
| CSE mọi biểu thức giao hoán | Đổi semantics rounding hoặc overflow | Dùng metadata toán học theo type |
| Chia sẻ node quá rộng | Network, fan-out và backpressure tăng | Đánh giá locality và cost |
| Không viết lại output references | Consumer vẫn trỏ node cũ | Rewrite mọi edge và root |
| Không cập nhật reverse index/lineage | Invalidation hoặc tracing sai | Cập nhật metadata cùng graph rewrite |
| Tối ưu graph đang chạy không có barrier | Callback cũ chạy sau khi node bị dispose | Dùng safe point và lifecycle protocol |

## 24. Quy trình tối ưu graph

Khi triển khai optimizer, hãy đi theo các bước:

1. **Xác định roots:** output, sink, side effect, timer và state transition nào phải được giữ?
2. **Xây dependency graph:** node inputs, outputs, control/effect edges và graph version được mô hình hóa ra sao?
3. **Validate:** type, schema, cycle policy và operator semantics có hợp lệ không?
4. **Prune:** duyệt ngược từ roots và loại node không reachable.
5. **Tạo signature:** operator, canonical inputs, config, type, schema, source version và purity.
6. **CSE:** chỉ hợp nhất computation tương đương và được phép chia sẻ.
7. **Rewrite:** cập nhật downstream edges, output roots, lineage và reverse index.
8. **Prune lại:** dọn node trở thành dead sau các phép rewrite.
9. **Validate kết quả:** side effect, ordering, state ownership và output contract còn nguyên.
10. **Plan execution:** chọn locality, fan-out, materialization và backpressure policy.
11. **Measure:** so sánh graph/runtime trước và sau trên workload thực.
12. **Version:** gắn graph plan với config/schema/code version để rollback và cache không bị trộn.

Một optimizer đáng tin cần ưu tiên tính đúng trước lợi ích hiệu năng. Nếu không chứng minh được hai node tương đương hoặc một node không quan sát được, giữ graph gốc là lựa chọn an toàn.

## 25. Bài tập vận dụng

Một pipeline báo cáo có graph:

~~~mermaid
flowchart LR
    A["orders"] --> N["normalize"]
    N --> S1["sum by region"]
    N --> S2["sum by region"]
    S1 --> R["revenue output"]
    S2 --> D["dashboard output"]
    N --> X["debug formatter"]
    X --> Z["disabled debug sink"]
    S1 --> L["audit write"]
~~~

Yêu cầu:
- Revenue output và dashboard output đều đang bật.
- Debug sink đã tắt.
- Audit write phải được thực hiện.
- Hai node sum by region dùng cùng input snapshot, cùng timezone và cùng cấu hình decimal.

**Câu hỏi:**

1. Những node nào là observable roots?
2. Debug formatter và disabled debug sink có bị loại không?
3. Audit write có bị loại vì không tạo data output không?
4. Hai node sum by region có thể được CSE không? Cần điều kiện gì?
5. Sau CSE, dashboard output cần được nối tới node nào?
6. Nếu hai sum node dùng hai source version khác nhau, có được hợp nhất không?
7. Nếu sum node ghi metric bắt buộc cho từng consumer, cần xét điều gì trước khi gộp?
8. Nếu shared sum node có một consumer chậm, cần chính sách runtime nào?

**Đáp án gợi ý:**

1. Revenue output, dashboard output và audit write là các root cần giữ.
2. Có. Nhánh debug không còn root và không tạo side effect cần bảo toàn.
3. Không. Audit write là effect root; upstream của nó cũng phải được giữ.
4. Có, nếu cùng operator, canonical inputs, source snapshot/version, decimal semantics, timezone/config và computation thuần.
5. Dashboard output được viết lại để dùng node sum canonical mà Revenue output cũng sử dụng.
6. Không. Hai phép tính đọc hai snapshot khác nhau nên không tương đương.
7. Metric là side effect có thể quan sát. Nếu mỗi consumer phải tạo một metric riêng, cần giữ effect riêng hoặc tách metric khỏi computation được chia sẻ.
8. Bounded buffer, multicast/backpressure policy, cancellation và giới hạn retained result để consumer chậm không làm memory tăng vô hạn.

### Ghi nhớ

**Dead node elimination loại công việc không ảnh hưởng tới output hoặc side effect được yêu cầu; CSE hợp nhất những phép tính thuần tương đương trên cùng dependency và cấu hình.** Bắt đầu pruning từ observable roots, giữ effect/state/timer cần thiết, rồi dùng signature đầy đủ để tìm biểu thức trùng. Sau khi hợp nhất, phải viết lại mọi cạnh và output reference, kiểm tra version, fan-out, backpressure và state semantics. Graph nhỏ hơn chỉ có ý nghĩa khi output và side effect vẫn đúng, đồng thời chi phí thực thi end-to-end thực sự giảm.
