# Thực thi theo thứ tự tô-pô trên DAG

## 1. Vì sao phải lập lịch theo thứ tự tô-pô?

Trong **Dataflow Programming**, chương trình được biểu diễn bằng các nút xử lý và các cạnh thể hiện quan hệ phụ thuộc dữ liệu. Một nút chỉ có thể bắt đầu khi những kết quả mà nó cần đã sẵn sàng. Khi đồ thị có nhiều nhánh độc lập, hệ thống có thể thực hiện chúng song song; nhưng mọi nhánh vẫn phải tôn trọng quan hệ phụ thuộc.

Ví dụ, một pipeline xử lý đơn hàng có các bước:

- Nhận đơn hàng.
- Kiểm tra dữ liệu đầu vào.
- Tính giá và kiểm tra tồn kho độc lập.
- Tổng hợp hai kết quả để quyết định xác nhận đơn.

Ta có thể biểu diễn quan hệ này bằng **DAG (Directed Acyclic Graph — đồ thị có hướng không chu trình)**. Cạnh `A → B` có nghĩa là B phụ thuộc vào kết quả của A; A phải hoàn tất trước khi B được phép chạy.

```mermaid
flowchart LR
    A["Nhận đơn"] --> B["Validate"]
    B --> C["Tính giá"]
    B --> D["Kiểm tra tồn kho"]
    C --> E["Tạo quyết định"]
    D --> E
```

Một **thứ tự tô-pô (topological order)** là thứ tự tuyến tính của các đỉnh sao cho với mọi cạnh `u → v`, đỉnh `u` xuất hiện trước `v`. Với đồ thị trên, một thứ tự hợp lệ là:

```text
Nhận đơn → Validate → Tính giá → Kiểm tra tồn kho → Tạo quyết định
```

Một thứ tự khác cũng hợp lệ:

```text
Nhận đơn → Validate → Kiểm tra tồn kho → Tính giá → Tạo quyết định
```

Hai thứ tự đều giữ đúng quan hệ phụ thuộc. Việc chọn thứ tự cụ thể ảnh hưởng cách thực thi tuần tự, nhưng **thứ tự tô-pô không bắt buộc các nút độc lập phải chạy lần lượt**. Khi scheduler có nhiều worker, tính giá và kiểm tra tồn kho có thể được khởi chạy cùng lúc sau khi Validate hoàn tất.

Mục tiêu của bài học là hiểu cách xây dựng thứ tự tô-pô, kiểm tra DAG, phát hiện chu trình và sử dụng thứ tự đó để điều phối thực thi an toàn.

## 2. DAG và các điều kiện của thứ tự tô-pô

Một đồ thị có hướng `G=(V,E)` gồm tập đỉnh `V` và tập cạnh `E`. Trong bài toán lập lịch:

- **Đỉnh (vertex/node):** một tác vụ hoặc một bước xử lý.
- **Cạnh (directed edge):** quan hệ phụ thuộc; cạnh `u → v` nghĩa là v cần kết quả hoặc điều kiện hoàn tất từ u.
- **Tiền nhiệm (predecessor):** nút phải hoàn tất trước một nút khác.
- **Hậu nhiệm (successor/dependent):** nút đang chờ kết quả từ một nút khác.
- **Bậc vào (in-degree):** số cạnh đi vào một nút. Trong Kahn, bộ đếm được giảm dần để phản ánh số predecessor trực tiếp chưa được loại khỏi graph.
- **Ready node:** nút chưa chạy và tất cả tiền nhiệm đã hoàn tất.

Một đồ thị là **DAG** khi không tồn tại đường đi có hướng nào bắt đầu tại một đỉnh và quay lại chính đỉnh đó. DAG không có self-loop và không có chu trình dài hơn một cạnh.

Thứ tự tô-pô chỉ tồn tại khi đồ thị có hướng là không chu trình. Nếu có chu trình `A → B → C → A`, ta sẽ yêu cầu A đợi C, B đợi A và C đợi B; không có nút nào trong chu trình có thể là bước đầu tiên nếu không có ngữ nghĩa feedback hoặc token khởi tạo bổ sung.

### 2.1. Quy tắc phụ thuộc phải được biểu diễn đúng chiều

Hướng cạnh là một phần của hợp đồng. Nếu tác vụ B cần dữ liệu do A tạo ra, cạnh phải là `A → B`. Đảo thành `B → A` sẽ khiến scheduler cho phép A chạy quá muộn hoặc B chạy trước khi có dữ liệu.

Ví dụ:

```mermaid
flowchart TB
    src["Đọc cấu hình"] --> parse["Phân tích cấu hình"]
    parse --> build["Tạo kế hoạch"]
    build --> run["Thực thi kế hoạch"]
```

Trong đồ thị này, `build` không thể chạy trước `parse`, và `run` không thể chạy trước `build`. Các cạnh phải mô tả **phụ thuộc thực sự**, không chỉ mô tả thứ tự mong muốn trong một lần chạy mẫu.

### 2.2. Một DAG có thể có nhiều thứ tự tô-pô

Nếu hai nút không có đường phụ thuộc giữa chúng, chúng có thể xuất hiện theo nhiều thứ tự khác nhau. Trong ví dụ đơn hàng, sau Validate, hai nút Tính giá và Kiểm tra tồn kho đều sẵn sàng. Vì vậy, có ít nhất hai thứ tự tuyến tính hợp lệ.

Thứ tự tô-pô **không duy nhất trong phần lớn đồ thị**. Nếu ứng dụng cần kết quả xác định để log, test snapshot hoặc tái lập lịch, có thể chọn quy tắc tie-break như thứ tự từ điển theo ID hoặc độ ưu tiên. Quy tắc tie-break chỉ quyết định giữa các nút cùng sẵn sàng; nó không được vi phạm cạnh phụ thuộc.

## 3. Thuật toán Kahn: lập thứ tự bằng bậc vào

Thuật toán Kahn xây dựng thứ tự tô-pô bằng cách liên tục chọn một nút có bậc vào bằng 0:

1. Tính **in-degree** của mọi nút.
2. Đưa tất cả nút có in-degree bằng 0 vào hàng đợi ready.
3. Lấy một nút khỏi hàng đợi và thêm nó vào kết quả.
4. Với mỗi cạnh từ nút vừa lấy đến các hậu nhiệm, giảm in-degree của hậu nhiệm đi 1.
5. Khi in-degree của một hậu nhiệm trở thành 0, đưa nó vào hàng đợi.
6. Lặp lại đến khi hàng đợi rỗng.
7. Nếu số nút trong kết quả bằng tổng số nút, ta có thứ tự tô-pô. Nếu còn nút chưa được lấy, đồ thị chứa chu trình hoặc bị chặn bởi một chu trình.

```mermaid
flowchart TD
    A["Tính in-degree cho mọi nút"] --> B["Đưa nút có in-degree = 0 vào ready"]
    B --> C{"Ready còn nút?"}
    C -->|"Có"| D["Lấy một nút u"]
    D --> E["Thêm u vào thứ tự"]
    E --> F["Giảm in-degree các successor của u"]
    F --> G["Successor nào về 0 thì đưa vào ready"]
    G --> C
    C -->|"Không"| H{"Đã lấy đủ |V| nút?"}
    H -->|"Có"| I["Trả về thứ tự tô-pô"]
    H -->|"Không"| J["Phát hiện chu trình / nút bị chặn"]
```

### 3.1. Ví dụ tính in-degree

Xét đồ thị:

```mermaid
flowchart LR
    A["A"] --> C["C"]
    B["B"] --> C
    B --> D["D"]
    C --> E["E"]
    D --> E
```

Ban đầu:

| Nút | Tiền nhiệm | In-degree |
| --- | --- | ---: |
| A | Không có | 0 |
| B | Không có | 0 |
| C | A, B | 2 |
| D | B | 1 |
| E | C, D | 2 |

Ready ban đầu là `{A, B}`. Chọn A:

- Đưa A vào kết quả.
- Giảm in-degree của C từ 2 xuống 1.
- Ready còn B.

Chọn B:

- Đưa B vào kết quả.
- Giảm in-degree C từ 1 xuống 0, đưa C vào ready.
- Giảm in-degree D từ 1 xuống 0, đưa D vào ready.

Sau đó có thể chọn C rồi D, hoặc D rồi C. Khi cả hai đã được xử lý, E về in-degree 0 và được chọn cuối. Hai kết quả hợp lệ là:

```text
A, B, C, D, E
B, A, D, C, E
```

Thứ tự khác có thể xuất hiện tùy cấu trúc hàng đợi và tie-break, nhưng luôn phải đảm bảo A/B đứng trước C, B đứng trước D và C/D đứng trước E.

### 3.2. In-degree là số phụ thuộc trực tiếp, không phải số phụ thuộc gián tiếp

Nếu có đường `A → B → C`, C phụ thuộc gián tiếp vào A nhưng in-degree của C chỉ tính cạnh trực tiếp `B → C`. Khi B hoàn tất, C có thể sẵn sàng vì kết quả của A đã được truyền qua B theo graph.

Không cần thêm một cạnh `A → C` nếu quan hệ phụ thuộc đó đã được bảo đảm qua đường A→B→C. Thêm cạnh bắc cầu không làm sai thứ tự tô-pô, nhưng có thể làm graph khó hiểu và khiến scheduler phải theo dõi một ràng buộc dư thừa.

## 4. Vì sao thuật toán Kahn đúng?

Thuật toán dựa trên một nhận xét: **mọi DAG hữu hạn không rỗng đều có ít nhất một nút in-degree bằng 0**.

Nếu mọi nút đều có ít nhất một cạnh đi vào, ta có thể bắt đầu từ một nút bất kỳ, liên tục đi theo một cạnh ngược về predecessor. Vì graph hữu hạn, sớm muộn ta phải gặp lại một nút đã đi qua; điều đó tạo thành chu trình. Mâu thuẫn với giả định graph là DAG. Do đó, phải tồn tại ít nhất một nút không có predecessor.

Khi chọn nút `u` có in-degree 0:

- Không có cạnh nào từ một nút chưa xử lý đi vào u.
- Vì vậy, đặt u ở đầu phần thứ tự còn lại không vi phạm cạnh phụ thuộc.
- Loại u và các cạnh đi ra khỏi nó tương đương loại một nút nguồn khỏi graph.
- Phần graph còn lại vẫn là DAG.

Lặp lại lập luận này, mỗi nút được thêm vào kết quả đều đứng sau tất cả predecessor của nó. Nếu cuối cùng lấy được mọi nút, kết quả là thứ tự tô-pô.

Nếu thuật toán dừng khi ready rỗng nhưng vẫn còn nút, mỗi nút còn lại có ít nhất một predecessor chưa được loại. Truy ngược các predecessor trong tập còn lại sẽ tìm được một chu trình. Một số nút bị kẹt có thể chỉ là **hậu duệ của chu trình**, không thuộc chu trình trực tiếp; đây là điểm cần nhớ khi đọc danh sách nút còn lại.

## 5. Độ phức tạp và cấu trúc dữ liệu

Với danh sách kề (*adjacency list*), mỗi nút được đưa vào và lấy khỏi hàng đợi tối đa một lần; mỗi cạnh được xét khi giảm in-degree của một hậu nhiệm.

| Công việc | Chi phí |
| --- | --- |
| Khởi tạo in-degree | `O(V)` |
| Thêm nút nguồn vào queue | `O(V)` tổng cộng |
| Xử lý mọi cạnh | `O(E)` |
| Lấy/thêm phần tử ở FIFO queue | `O(1)` mỗi thao tác |
| Tổng thời gian Kahn với FIFO queue | **`O(V + E)`** |
| Bộ nhớ cho adjacency list, in-degree, queue và kết quả | **`O(V + E)`** |

Trong đó `V` là số nút, `E` là số cạnh.

Nếu dùng **priority queue** để luôn chọn nút có ID nhỏ nhất, thao tác thêm/lấy có chi phí `O(log V)`; tổng thời gian thường là `O(E + V log V)`. Cách này giúp thứ tự đầu ra ổn định hơn khi graph và ID không đổi, đổi lại tốn thêm chi phí sắp xếp.

Với graph rất lớn, adjacency list thường tiết kiệm hơn ma trận kề `O(V²)`, đặc biệt khi mỗi nút chỉ phụ thuộc một số ít nút khác.

## 6. Thuật toán DFS: một cách khác để tìm thứ tự tô-pô

Có thể dùng **Depth-First Search (DFS)** với ba trạng thái:

- **WHITE / chưa thăm:** nút chưa được khám phá.
- **GRAY / đang ở ngăn xếp đệ quy:** nút thuộc đường DFS hiện tại.
- **BLACK / đã hoàn tất:** tất cả hậu nhiệm của nút đã được duyệt.

Khi DFS đi từ u tới v:

- Nếu v là WHITE, tiếp tục DFS(v).
- Nếu v là GRAY, cạnh u→v tạo back edge và phát hiện chu trình.
- Nếu v là BLACK, nhánh đó đã được xử lý.

Sau khi duyệt hết hậu nhiệm của u, thêm u vào danh sách hoàn tất. Đảo ngược danh sách đó để có thứ tự tô-pô.

```mermaid
flowchart TD
    A["DFS(u)"] --> B["Duyệt từng successor v"]
    B --> C{"Màu của v?"}
    C -->|"WHITE"| D["DFS(v)"]
    C -->|"GRAY"| E["Phát hiện chu trình"]
    C -->|"BLACK"| F["Bỏ qua cạnh đã xử lý"]
    D --> G["Duyệt xong hậu nhiệm"]
    F --> G
    G --> H["Đưa u vào danh sách hoàn tất"]
```

DFS cũng có độ phức tạp `O(V+E)` với adjacency list. Ưu điểm là dễ mở rộng để tìm một chu trình cụ thể qua stack và parent pointer. Nhược điểm là cài đặt đệ quy có thể tràn stack với graph sâu; có thể dùng stack tường minh để tránh phụ thuộc giới hạn call stack.

Kahn thuận tiện khi cần duy trì tập nút đang sẵn sàng và lập lịch tăng dần. DFS thuận tiện khi cần duyệt sâu, phát hiện back edge hoặc xây dựng thứ tự dựa trên quá trình hoàn tất.

## 7. Thứ tự tô-pô và thực thi song song là hai bước khác nhau

Một danh sách tô-pô là **một thứ tự tuyến tính hợp lệ**, nhưng scheduler có thể tận dụng nhiều nút cùng sẵn sàng để chạy song song.

Ví dụ:

```mermaid
flowchart TB
    A["A: Nhận đơn"] --> B["B: Validate"]
    B --> C["C: Tính giá"]
    B --> D["D: Kiểm tra tồn kho"]
    C --> E["E: Tổng hợp"]
    D --> E
```

Lịch tuần tự có thể là:

```text
A → B → C → D → E
```

Lịch song song có thể là:

```text
Thời điểm 1: A
Thời điểm 2: B
Thời điểm 3: C và D chạy đồng thời
Thời điểm 4: E sau khi C và D hoàn tất
```

Sau khi B hoàn tất, C và D cùng có in-degree bằng 0 trong graph phần còn lại. Scheduler có thể gửi cả hai vào executor. Khi C hoàn tất, E vẫn phải chờ D; chỉ khi cả hai cạnh đầu vào của E được thỏa mãn, E mới được chạy.

### 7.1. Mô hình ready queue trong scheduler

Một scheduler dựa trên Kahn có thể chạy theo vòng lặp:

1. Tạo tập ready gồm các nút chưa chạy có mọi predecessor đã hoàn tất.
2. Chọn một hoặc nhiều nút theo giới hạn tài nguyên và chính sách ưu tiên.
3. Gửi các nút đã chọn đến worker/executor.
4. Khi một nút hoàn tất thành công, giảm số predecessor chưa hoàn tất của từng hậu nhiệm.
5. Đưa hậu nhiệm có bộ đếm về 0 vào ready.
6. Tiếp tục cho đến khi mọi nút terminal hoặc graph bị lỗi/đình trệ.

Với thực thi song song, **không được giảm in-degree chỉ vì task đã được gửi đi**. Phải giảm khi dependency đã đạt trạng thái hoàn tất mà downstream yêu cầu, thường là hoàn tất thành công. Nếu task thất bại, chính sách có thể đánh dấu hậu nhiệm failed, retry predecessor hoặc cung cấp fallback; không nên xem lỗi như thành công nếu kết quả không hợp lệ.

### 7.2. Mức song song (parallelism) theo từng lớp

Có thể chia graph thành các lớp (*levels*): nút không có predecessor thuộc level 0; level của một nút khác bằng 1 cộng level lớn nhất trong các predecessor của nó. Các nút cùng level không có đường phụ thuộc giữa chúng và có thể được xem xét chạy song song.

```mermaid
flowchart TB
    subgraph L0["Level 0"]
        A["A"]
        B["B"]
    end
    subgraph L1["Level 1"]
        C["C"]
        D["D"]
    end
    subgraph L2["Level 2"]
        E["E"]
    end
    A --> C
    B --> C
    B --> D
    C --> E
    D --> E
```

Các nút trong cùng lớp không có quan hệ phụ thuộc với nhau theo cách phân lớp này, nên có thể chạy song song nếu tài nguyên và side effect cho phép. Tuy nhiên, **level scheduling** có thể chờ cả lớp kết thúc trước khi chuyển lớp, dù một nút ở lớp sau có thể đã đủ predecessor sớm hơn. Scheduler ready-queue linh hoạt thường tận dụng cơ hội đó tốt hơn.

## 8. DAG có chu trình: phát hiện và xử lý

Một graph có chu trình không có thứ tự tô-pô toàn phần. Ví dụ:

```mermaid
flowchart LR
    A["A: Đọc trạng thái"] --> B["B: Tính bước mới"]
    B --> C["C: Kiểm tra hội tụ"]
    C -->|"chưa hội tụ"| A
    C -->|"đã hội tụ"| D["D: Xuất kết quả"]
```

Đây là một thuật toán lặp có feedback. Nếu biểu diễn cạnh C→A như một dependency thông thường, graph không còn là DAG. Ta cần một mô hình vòng lặp tường minh:

- Định nghĩa iteration hoặc superstep.
- Phân biệt dữ liệu vòng hiện tại với dữ liệu vòng kế tiếp.
- Có trạng thái khởi tạo hoặc token ban đầu nếu mô hình yêu cầu.
- Chỉ chuyển sang vòng mới sau khi điều kiện hoàn tất vòng trước được thỏa mãn.
- Có điều kiện dừng và giới hạn số vòng.

Một lựa chọn khác là **unroll** một số vòng lặp thành các bản sao nút có tag iteration:

```text
A_0 → B_0 → C_0 → A_1 → B_1 → C_1 → A_2 → ...
```

Graph được unroll hữu hạn có thể là DAG, nhưng số nút tăng theo số vòng đã mở rộng. Nếu vòng lặp không có giới hạn, không thể tạo toàn bộ graph hữu hạn từ đầu.

### 8.1. Nút còn lại sau Kahn có phải toàn bộ là nút trong chu trình?

Không. Xét:

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> A
    B --> C["C: phụ thuộc vào chu trình"]
    X["X: độc lập"]
```

Kahn lấy được X, nhưng A, B và C còn lại. Chỉ A và B nằm trong chu trình; C là hậu duệ bị chặn vì chờ B. Vì vậy, danh sách nút còn lại là **tập nút không thể loại bằng quy trình Kahn**, gồm các nút trong chu trình và những nút phụ thuộc vào chúng.

Để tìm chính xác chu trình, có thể chạy DFS trên phần graph còn lại hoặc dùng thuật toán strongly connected components (SCC). Một SCC có nhiều hơn một nút, hoặc một SCC một nút có self-loop, là một thành phần chứa chu trình.

## 9. Xử lý lỗi khi thực thi theo DAG

Thứ tự tô-pô chỉ mô tả **điều kiện phụ thuộc**, chưa quy định chính sách khi task thất bại.

Giả sử A tạo dữ liệu đầu vào cho B và C; D cần cả B lẫn C:

```mermaid
flowchart LR
    A["A"] --> B["B"]
    A --> C["C"]
    B --> D["D"]
    C --> D
```

Nếu B thất bại:

- C có thể tiếp tục vì dependency của C vẫn hợp lệ.
- D không thể chạy với hợp đồng yêu cầu cả B và C thành công.
- Có thể retry B, đánh dấu D failed, hoặc cung cấp fallback cho B nếu nghiệp vụ cho phép.

Nếu C thất bại nhưng B thành công, nguyên tắc tương tự. Một scheduler tốt phân biệt các trạng thái:

| Trạng thái task | Ý nghĩa | Ảnh hưởng đến hậu nhiệm |
| --- | --- | --- |
| **PENDING** | Chưa đủ điều kiện chạy. | Tiếp tục chờ predecessor. |
| **READY** | Mọi dependency bắt buộc đã hoàn tất. | Có thể được lập lịch. |
| **RUNNING** | Đang thực thi. | Chưa được xem là dependency hoàn tất. |
| **SUCCEEDED** | Hoàn tất thành công. | Có thể giải phóng dependency tương ứng. |
| **FAILED** | Thất bại. | Hậu nhiệm cần retry, fallback hoặc chuyển failed/skipped. |
| **CANCELLED** | Bị hủy theo chính sách. | Hậu nhiệm cần quy tắc hủy hoặc bỏ qua rõ ràng. |
| **SKIPPED** | Không chạy do điều kiện hoặc dependency. | Phải xác định nó có được coi như kết quả hợp lệ không. |

### 9.1. Fail-fast và tiếp tục nhánh độc lập

Với một DAG, lỗi ở một nhánh không nhất thiết phải hủy toàn graph. Nếu B lỗi nhưng C độc lập với B sau A, có thể tiếp tục C để thu thập kết quả hoặc hoàn thành công việc khác. Tuy nhiên, nếu mục tiêu là một kết quả tổng hợp duy nhất, scheduler có thể chọn fail-fast và hủy phần công việc còn lại.

Chính sách phụ thuộc nghiệp vụ:

- **Fail-fast:** dừng graph khi một dependency bắt buộc lỗi.
- **Continue independent branches:** cho các nhánh không phụ thuộc tiếp tục.
- **Fallback:** tạo một kết quả thay thế có kiểu và ý nghĩa rõ ràng.
- **Retry:** chạy lại task nếu thao tác có thể lặp an toàn hoặc có idempotency.
- **Compensation:** nếu side effect đã xảy ra, thực hiện thao tác bù theo quy trình nghiệp vụ.

### 9.2. Hủy không tự động dừng mọi tác vụ nền

Hủy future hoặc đánh dấu task cancelled không nhất thiết dừng được I/O, truy vấn database hoặc lệnh gọi API đã gửi đi. Task cần có cơ chế cancellation riêng và phải giải phóng tài nguyên. Nếu graph được chạy lại, cần idempotency key hoặc checkpoint để tránh lặp side effect.

## 10. Ví dụ Java 17: sắp xếp tô-pô và thực thi DAG

Ví dụ sau mô tả một pipeline đơn hàng:

- `receive` nhận đơn.
- `validate` kiểm tra đầu vào và phụ thuộc `receive`.
- `price` và `stock` cùng phụ thuộc `validate`, có thể chạy đồng thời.
- `quote` phụ thuộc cả `price` và `stock`.

Chương trình thực hiện hai việc riêng:

1. Dùng thuật toán Kahn với priority queue để tìm một thứ tự tô-pô xác định.
2. Tạo `CompletableFuture` cho từng task theo thứ tự đó; mỗi future chỉ bắt đầu sau khi tất cả future tiền nhiệm hoàn tất.

Mã **Java 17+**, có thể lưu thành `DagTopologicalExecutionDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

public class DagTopologicalExecutionDemo {
    record Task(
            String id,
            List<String> dependencies,
            Function<Map<String, String>, String> action) {
        Task {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(dependencies, "dependencies");
            Objects.requireNonNull(action, "action");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Blank task id");
            }
            dependencies = List.copyOf(dependencies);
        }
    }

    static List<String> topologicalOrder(Map<String, Task> tasks) {
        Map<String, Integer> indegree = new HashMap<>();
        Map<String, List<String>> dependents = new HashMap<>();

        for (Map.Entry<String, Task> entry : tasks.entrySet()) {
            String id = entry.getKey();
            Task task = entry.getValue();
            if (!id.equals(task.id())) {
                throw new IllegalArgumentException(
                        "Map key does not match task id: " + id);
            }
            indegree.put(id, 0);
            dependents.put(id, new ArrayList<>());
        }

        for (Task task : tasks.values()) {
            Set<String> unique = new HashSet<>();
            for (String dependency : task.dependencies()) {
                if (!tasks.containsKey(dependency)) {
                    throw new IllegalArgumentException(
                            "Unknown dependency: " + dependency);
                }
                if (!unique.add(dependency)) {
                    throw new IllegalArgumentException(
                            "Duplicate dependency " + dependency
                                    + " for " + task.id());
                }
                indegree.merge(task.id(), 1, Integer::sum);
                dependents.get(dependency).add(task.id());
            }
        }

        // PriorityQueue tạo kết quả ổn định theo ID khi có nhiều nút ready.
        PriorityQueue<String> ready = new PriorityQueue<>();
        indegree.forEach((id, degree) -> {
            if (degree == 0) {
                ready.add(id);
            }
        });

        List<String> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            String current = ready.remove();
            order.add(current);

            for (String next : dependents.get(current)) {
                int remaining = indegree.merge(next, -1, Integer::sum);
                if (remaining == 0) {
                    ready.add(next);
                }
            }
        }

        if (order.size() != tasks.size()) {
            List<String> blocked = indegree.entrySet().stream()
                    .filter(entry -> entry.getValue() > 0)
                    .map(Map.Entry::getKey)
                    .sorted()
                    .toList();
            throw new IllegalStateException(
                    "Cycle or cycle-blocked tasks: " + blocked);
        }
        return List.copyOf(order);
    }

    static Map<String, CompletableFuture<String>> execute(
            Map<String, Task> tasks,
            List<String> order,
            ExecutorService executor) {
        Map<String, CompletableFuture<String>> futures =
                new ConcurrentHashMap<>();

        for (String id : order) {
            Task task = tasks.get(id);
            CompletableFuture<?>[] prerequisites =
                    task.dependencies().stream()
                            .map(futures::get)
                            .toArray(CompletableFuture[]::new);

            CompletableFuture<String> result =
                    CompletableFuture.allOf(prerequisites)
                            .thenApplyAsync(ignored -> {
                                Map<String, String> inputs =
                                        new LinkedHashMap<>();
                                for (String dependency : task.dependencies()) {
                                    inputs.put(
                                            dependency,
                                            futures.get(dependency).join());
                                }
                                return task.action().apply(Map.copyOf(inputs));
                            }, executor);
            futures.put(id, result);
        }
        return futures;
    }

    public static void main(String[] args) throws Exception {
        Map<String, Task> tasks = new LinkedHashMap<>();
        tasks.put("receive", new Task(
                "receive", List.of(),
                ignored -> "order-101"));
        tasks.put("validate", new Task(
                "validate", List.of("receive"),
                input -> input.get("receive") + ":valid"));
        tasks.put("price", new Task(
                "price", List.of("validate"),
                input -> input.get("validate") + ":price=100"));
        tasks.put("stock", new Task(
                "stock", List.of("validate"),
                input -> input.get("validate") + ":available"));
        tasks.put("quote", new Task(
                "quote", List.of("price", "stock"),
                input -> input.get("price") + "|" + input.get("stock")));

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            List<String> order = topologicalOrder(tasks);
            Map<String, CompletableFuture<String>> results =
                    execute(tasks, order, pool);

            CompletableFuture.allOf(
                    results.values().toArray(CompletableFuture[]::new))
                    .get(5, TimeUnit.SECONDS);

            System.out.println("topological order = " + order);
            for (String id : order) {
                System.out.println(id + " -> " + results.get(id).join());
            }
        } finally {
            pool.shutdown();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

Một thứ tự đầu ra có thể là:

```text
topological order = [receive, validate, price, stock, quote]
receive -> order-101
validate -> order-101:valid
price -> order-101:valid:price=100
stock -> order-101:valid:available
quote -> order-101:valid:price=100|order-101:valid:available
```

Priority queue chọn ID theo thứ tự từ điển khi có nhiều nút sẵn sàng, nên ví dụ tạo được thứ tự ổn định. Nếu dùng FIFO queue, một thứ tự hợp lệ khác có thể xuất hiện.

### 10.1. Vì sao hai nhánh có thể chạy đồng thời?

Trong vòng lặp tạo future:

- Future của `receive` không có dependency nên có thể bắt đầu ngay.
- Future của `validate` đợi `receive`.
- Future của `price` và `stock` đều đợi `validate`. Khi validate hoàn tất, cả hai callback được đưa vào executor; chúng có thể chạy trên hai worker khác nhau.
- Future của `quote` đợi cả `price` và `stock` thông qua `allOf`.

Danh sách tô-pô bảo đảm future của các predecessor đã được tạo trước khi future của hậu nhiệm được xây dựng. `allOf` bảo đảm hành động của task chỉ chạy khi các prerequisite future đã hoàn tất bình thường.

**Lưu ý về lỗi:** nếu một prerequisite hoàn tất exceptionally, `allOf` của task hậu nhiệm cũng hoàn tất exceptionally và action của hậu nhiệm không chạy. Các nhánh độc lập có thể tiếp tục; ví dụ này không cài đặt retry, fallback hoặc cancellation lan truyền. Trong hệ thống thực, cần định nghĩa rõ chính sách lỗi và giới hạn concurrency.

Lệnh `get(5, TimeUnit.SECONDS)` chỉ giới hạn thời gian `main` chờ toàn graph; timeout không tự dừng các task đang chạy. Muốn hủy công việc nền, phải truyền cancellation tới task và các API I/O mà task đang sử dụng.

**Lưu ý về tài nguyên:** ví dụ dùng một thread pool có kích thước cố định. Topological order không tự giới hạn số task đồng thời, không đảm bảo deadline và không làm cho side effect trở nên idempotent. Scheduler production còn cần queue có giới hạn, timeout, metric, cancellation và cơ chế phục hồi.

## 11. Thứ tự tô-pô có tối ưu thời gian hoàn thành không?

Không nhất thiết. Nhiều thứ tự có thể đúng về phụ thuộc nhưng có thời gian hoàn thành khác nhau khi tài nguyên bị giới hạn. Nếu task có thời lượng khác nhau, scheduler có thể cần ưu tiên tác vụ trên **critical path** (đường găng).

Với thời lượng mỗi task `w(v)`, tổng công việc là:

\[
W=\sum_{v\in V} w(v).
\]

Độ dài đường găng là tổng thời lượng trên đường phụ thuộc dài nhất:

\[
L_{\text{critical}}
=\max_{\text{path }P}\sum_{v\in P}w(v).
\]

Trên `P` worker giống nhau, thời gian hoàn thành không thể nhỏ hơn:

\[
T_P \ge \max\left(\frac{W}{P},L_{\text{critical}}\right).
\]

Đây là cận dưới lý tưởng; overhead lập lịch, truyền dữ liệu, khóa và tranh chấp tài nguyên có thể làm thời gian thực tế lớn hơn.

Ví dụ, một graph có nhánh A→C→E kéo dài 20 giây và nhánh B→D→E kéo dài 8 giây. Dù B/D được chạy rất sớm, E vẫn phải chờ nhánh A/C dài hơn. Ưu tiên task trên critical path có thể giúp giảm thời gian chờ tổng thể.

Một số chính sách scheduler:

| Chính sách | Cách chọn task ready | Khi hữu ích |
| --- | --- | --- |
| FIFO | Task nào vào ready trước được chọn trước. | Đơn giản, dễ dự đoán. |
| Priority | Chọn task có độ ưu tiên nghiệp vụ cao. | Có deadline hoặc SLA khác nhau. |
| Critical-path first | Ưu tiên task có phần đường găng còn lại dài. | Tối ưu makespan trên nhiều worker. |
| Shortest task first | Ưu tiên task ước lượng ngắn. | Tăng số task hoàn tất sớm, giảm một số loại chờ. |
| Resource-aware | Chọn task phù hợp CPU, memory, GPU hoặc vị trí dữ liệu hiện có. | Hệ thống nhiều loại tài nguyên. |

Mọi chính sách đều phải chọn trong tập **ready tasks**. Không được ưu tiên một task chưa đủ dependency chỉ vì nó có điểm ưu tiên cao.

## 12. DAG động và thay đổi graph khi đang chạy

Trong dynamic dataflow, graph có thể được mở rộng theo dữ liệu. Ví dụ, một task đọc manifest rồi tạo thêm một task cho mỗi file. Khi đó, graph ban đầu chưa chứa toàn bộ đỉnh và cạnh.

Có hai hướng triển khai phổ biến:

- **Đóng băng graph trước khi chạy:** hoàn tất việc tạo tất cả task/edge rồi mới tính thứ tự tô-pô. Cách này đơn giản, dễ kiểm tra chu trình.
- **Mở rộng graph trong khi chạy:** scheduler thêm node và dependency theo sự kiện; phải duy trì trạng thái in-degree và đảm bảo không thêm cạnh tạo chu trình.

Nếu thêm cạnh `u → v` khi v đã chạy, dependency mới không thể được thực thi đúng theo thứ tự đã bắt đầu. Runtime cần từ chối thay đổi, tạo một activation/graph version mới, hoặc có giao thức đồng bộ đặc biệt.

Khi graph thay đổi, cần xác định:

1. Node mới thuộc graph version hoặc activation nào?
2. Những predecessor nào phải hoàn tất trước khi node mới ready?
3. Có thể thêm edge tới một node đã hoàn tất hay đang chạy không?
4. Làm sao phát hiện chu trình do edge mới tạo?
5. Khi nào graph được xem là đã đóng để biết không còn node mới?

Với graph được tạo động theo từng activation, tag/correlation ID giúp phân biệt các graph instance. Một activation con không nên phụ thuộc nhầm vào node cùng tên thuộc một lần chạy khác.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đảo chiều cạnh phụ thuộc | Hậu nhiệm có thể chạy trước khi dữ liệu sẵn sàng. | Thống nhất quy ước `predecessor → dependent`. |
| Không kiểm tra chu trình | Kahn không lấy đủ node hoặc DFS gặp back edge. | Validate DAG trước khi thực thi. |
| Coi danh sách node còn lại là toàn bộ node trong chu trình | Báo cáo nguyên nhân không chính xác; có thể gồm cả hậu duệ bị chặn. | Chạy DFS/SCC trên phần còn lại để tìm chu trình cụ thể. |
| Giảm in-degree khi task mới được submit | Hậu nhiệm chạy trước khi predecessor hoàn tất. | Chỉ giải phóng dependency khi predecessor đạt trạng thái terminal hợp lệ theo hợp đồng. |
| Dùng topological order như lịch song song tối ưu | Bỏ lỡ các nhánh độc lập hoặc dùng tài nguyên không hiệu quả. | Duy trì ready queue và chính sách lập lịch tài nguyên. |
| Giả định thứ tự tô-pô duy nhất | Test phụ thuộc vào thứ tự không được bảo đảm. | Kiểm tra quan hệ phụ thuộc; dùng tie-break rõ nếu cần tính xác định. |
| Hủy một task nhưng không xử lý hậu nhiệm | Graph có thể chờ vô hạn. | Quy định propagate failure, fallback, skip hoặc retry. |
| Thêm dependency vào node đã chạy | Vi phạm thứ tự đã thực thi. | Đóng băng graph hoặc dùng version/activation mới. |
| Chạy mọi task sẵn sàng không giới hạn | Executor, memory hoặc dịch vụ bên ngoài quá tải. | Bounded concurrency, admission control và backpressure. |

## 14. Quy trình lập lịch theo thứ tự tô-pô

### Bước 1 — Mô tả tác vụ và đầu ra

Liệt kê từng task, input, output và điều kiện hoàn tất. Một task phải có định danh ổn định trong phạm vi graph/activation để các cạnh tham chiếu chính xác.

### Bước 2 — Vẽ cạnh theo quan hệ dữ liệu

Với mỗi output được task khác sử dụng, thêm cạnh từ producer sang consumer. Không thêm cạnh chỉ để ép thứ tự nếu không có phụ thuộc thật; điều đó có thể hạn chế song song hóa không cần thiết.

### Bước 3 — Kiểm tra graph là DAG

Dùng Kahn hoặc DFS để tìm thứ tự tô-pô. Nếu không lấy đủ node, báo lỗi graph và tìm chu trình/SCC. Không bắt đầu chạy những task có thể tạo side effect trước khi graph được xác thực nếu toàn graph phải hợp lệ.

### Bước 4 — Chọn quy tắc tie-break và chính sách ready

FIFO, priority queue hoặc critical-path score đều có thể được dùng. Tie-break phải ổn định nếu cần tái lập thứ tự trong test hoặc audit.

### Bước 5 — Thực thi và cập nhật trạng thái dependency

Chỉ submit task ready. Khi task hoàn tất thành công, cập nhật hậu nhiệm; nếu thất bại, áp dụng retry/fallback/fail-fast/continue theo hợp đồng.

### Bước 6 — Giới hạn tài nguyên

Đặt số task đồng thời, queue capacity, timeout, giới hạn bộ nhớ và quota của dịch vụ ngoài. Nếu không còn worker, giữ task ở trạng thái ready thay vì tạo không giới hạn future.

### Bước 7 — Quan sát và phục hồi

Ghi task ID, graph/activation ID, thời điểm ready/start/end, trạng thái và dependency. Khi restart, dùng checkpoint hoặc lưu trạng thái để biết task nào đã hoàn tất và task nào cần chạy lại an toàn.

## 15. Bài tập tự đánh giá

**Bài A — Tìm thứ tự tô-pô.** Cho graph có các cạnh:

```text
A -> C
B -> C
B -> D
C -> E
D -> E
```

Hãy tìm một thứ tự tô-pô và giải thích vì sao E phải đứng sau C và D.

**Gợi ý:** `A, B, C, D, E` hoặc `B, A, D, C, E` đều hợp lệ. E có hai predecessor trực tiếp nên chỉ ready sau khi cả C và D hoàn tất.

**Bài B — Phát hiện chu trình.** Thêm cạnh `E → B` vào graph của bài A. Graph còn thứ tự tô-pô không?

**Gợi ý:** Không. Có chu trình `B → C → E → B` (và cũng có chu trình B→D→E→B).

**Bài C — Phân biệt node bị chặn.** Graph có `A → B`, `B → A` và `B → C`; thêm node X độc lập. Kahn lấy được node nào? Node nào thực sự nằm trong chu trình?

**Gợi ý:** Kahn lấy X. A và B nằm trong chu trình; C chỉ bị chặn bởi B.

**Bài D — Song song hóa.** Trong graph `A → B`, `B → C`, `B → D`, `C → E`, `D → E`, thời điểm nào C và D có thể chạy song song?

**Gợi ý:** Sau khi B hoàn tất và C/D đều ready. E chỉ chạy sau khi cả hai hoàn tất.

**Bài E — Tài nguyên.** Graph có 20 task ready nhưng executor chỉ có 4 worker. Scheduler nên làm gì?

**Gợi ý:** Chỉ submit tối đa số task phù hợp với capacity, giữ các task ready còn lại trong queue có giới hạn, rồi tiếp tục khi worker hoàn tất. Topological order không cho phép bỏ qua quota tài nguyên.

## 16. Ghi nhớ

**Thứ tự tô-pô** bảo đảm mọi predecessor đứng trước dependent trong một DAG. Thuật toán Kahn tìm thứ tự bằng in-degree và ready queue; DFS tìm thứ tự bằng quá trình hoàn tất và có thể phát hiện chu trình qua back edge. Cả hai có thể chạy trong `O(V+E)` với adjacency list.

Thứ tự tô-pô là nền tảng để lập lịch, nhưng **không đồng nghĩa lịch thực thi tối ưu hoặc bắt buộc tuần tự**. Scheduler có thể chạy song song các task ready, miễn là tôn trọng dependency, giới hạn tài nguyên và chính sách lỗi. Nếu graph có chu trình, cần mô hình feedback/iteration tường minh hoặc sửa lại graph trước khi áp dụng topological scheduling.
