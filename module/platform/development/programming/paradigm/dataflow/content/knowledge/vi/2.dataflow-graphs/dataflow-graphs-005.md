# Đơn vị dữ liệu (token) và ý nghĩa của một lần kích hoạt

Trong đồ thị **lập trình dataflow**, các nút biểu diễn phép tính, các cạnh biểu diễn quan hệ truyền dữ liệu và phụ thuộc, còn **token** là đơn vị dữ liệu xuất hiện trên các cạnh trong quá trình thực thi. Một nút chỉ có thể thực hiện một **lần kích hoạt** (*firing*) khi những điều kiện cần thiết của mô hình được đáp ứng, thường bắt đầu từ việc có đủ token ở các cổng đầu vào.

Đây là cách đọc đồ thị ở cấp độ **ngữ nghĩa thực thi**: không chỉ biết dữ liệu đi từ đâu đến đâu, mà còn biết **khi nào một phép tính được phép chạy, lần chạy đó lấy dữ liệu nào và tạo ra dữ liệu nào**. Khái niệm này là nền tảng khi thiết kế pipeline, lập lịch, ghép nhánh, xử lý luồng, backpressure và đồ thị phân tán; nó cũng giúp phân biệt mô hình token với các cơ chế hiện thực như `CompletableFuture` và Reactive Streams.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích token là gì, nó có thể mang những gì và nó khác với nút/cạnh như thế nào.
2. Phân biệt **nút có đủ điều kiện kích hoạt** (*enabled*) với **nút đang thực thi** và **nút đã hoàn tất một lần kích hoạt**.
3. Mô phỏng thao tác tiêu thụ/phát token trên cạnh FIFO ở nút một đầu vào và nhiều đầu vào.
4. Giải thích vì sao số token tiêu thụ hoặc phát ra trong một lần firing phụ thuộc mô hình và loại toán tử.
5. Nhận ra các vấn đề như ghép sai dữ liệu, thiếu token dẫn tới chờ, chu trình không có token khởi tạo và giới hạn bộ đệm.

## 1. Token trong đồ thị dataflow là gì?

Xét pipeline đơn giản:

```mermaid
flowchart LR
    S["Nguồn số"] -->|"2, 5, 7, ..."| M["Nhân đôi"]
    M -->|"4, 10, 14, ..."| O["Nhận kết quả"]
```

Trong sơ đồ:

- **Nút** `Nhân đôi` định nghĩa thao tác tính toán `x -> 2*x`.
- **Cạnh** từ `Nguồn số` đến `Nhân đôi` quy định đường đi/quan hệ phụ thuộc.
- **Token** `2`, `5`, `7` là các phần tử dữ liệu riêng biệt lần lượt xuất hiện trên cạnh.

Một cạnh logic có thể mang **nhiều token theo thời gian**. Số cạnh không tăng khi có thêm phần tử đi qua pipeline. Tùy ngôn ngữ hoặc hệ thống, token cũng có thể được gọi là *item*, *record*, *message*, *value* hoặc *event*. Các tên gọi này có sắc thái riêng: ví dụ, một event thường gắn với điều đã xảy ra, còn token trong lý thuyết dataflow nhấn mạnh vai trò **được tạo, sẵn có, tiêu thụ** trong quá trình kích hoạt nút.

### Token có thể mang nội dung nào?

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Giá trị dữ liệu | `42`, `Order`, `byte[]` | Nội dung mà phép tính sử dụng. |
| Kiểu/schema | `Integer`, `ValidatedOrder` | Xác định đầu vào hợp lệ đối với nút. |
| Khóa tương quan | `orderId = "ORD-42"` | Giúp ghép đúng token từ nhiều nhánh. |
| Metadata thời gian | `eventTime = 10:00:03` | Hữu ích cho cửa sổ thời gian và sự kiện đến muộn. |
| Định danh hoặc phiên bản | `eventId`, `version` | Hữu ích cho truy vết, chống xử lý trùng và cập nhật dữ liệu. |

**Không phải token nào cũng có tất cả các trường trên.** Trong mô hình cổ điển, token có thể chỉ là một số nguyên hoặc một tín hiệu điều khiển. Trong hệ thống phân tán hiện đại, giá trị có thể kèm metadata do ứng dụng hoặc runtime quy định. Một token có thể mang cả một cấu trúc hoặc một batch; **token không nhất thiết tương ứng một byte hay một bản ghi**.

### Token tồn tại ở đâu?

Để học ngữ nghĩa, ta thường mô hình hóa mỗi cạnh như một **kênh chứa token**, ví dụ hàng đợi FIFO (*first in, first out*):

```text
Nguồn  -->  cạnh e: [t1, t2, t3]  -->  Nút xử lý
                     ^
             token đến sớm ở bên trái
```

Nút nhận token `t1` trước `t2` nếu kênh bảo toàn thứ tự FIFO. Nhưng **FIFO không phải mặc định của mọi loại cạnh trong mọi hệ thống**: một dependency của `CompletableFuture` không phải hàng đợi nhiều token, còn một kênh truyền phân tán có thể có các bảo đảm thứ tự khác nhau. Khi dùng FIFO trong bài này, đó là **giả định minh họa được nêu rõ**, không phải cam kết của tất cả thư viện dataflow.

## 2. Một lần kích hoạt (*firing*) nghĩa là gì?

**Một lần firing** là một lần nút thực hiện hành vi tính toán theo quy tắc của mô hình: lấy các token đầu vào cần thiết, cập nhật trạng thái nội bộ nếu có, rồi tạo các token đầu ra tương ứng. Đối với một **actor không trạng thái, đơn giản**, có thể hình dung:

\[
\text{input token(s)} \xrightarrow{\text{one firing of } f} \text{output token(s)}
\]

Ví dụ nút `Nhân đôi` có một đầu vào và một đầu ra:

```text
Trước firing:   in = [2, 5, 7]    out = []
Thực hiện:      lấy 2; tính 2 * 2 = 4
Sau firing:     in = [5, 7]       out = [4]
```

Lần firing tiếp theo có thể lấy `5` và tạo `10`. Như vậy **một lần firing không đồng nghĩa “xử lý toàn bộ luồng”**. Nó là một đơn vị thực thi có ranh giới do mô hình quy định.

### Enabled, executing và completed là ba trạng thái khác nhau

Giả sử nút `Join` cần một token ở mỗi cổng `left` và `right`:

| Trạng thái | Điều kiện/diễn biến | Kết luận |
| --- | --- | --- |
| **Enabled** (đủ điều kiện kích hoạt) | `left` có token và `right` có token; các điều kiện khác của mô hình cũng cho phép | Nút **có thể** được scheduler chọn chạy. |
| **Executing** (đang chạy) | Runtime đã bắt đầu xử lý một firing | Phép tính đang chiếm tài nguyên hoặc chờ thao tác bên trong. |
| **Completed** (kết thúc firing) | Firing hoàn tất theo ngữ nghĩa mô hình | Đầu ra/trạng thái của firing đã được cam kết theo quy tắc thực thi. |

Vì thế, **có đủ token không đồng nghĩa nút đã chạy**. Scheduler có thể trì hoãn vì tài nguyên, ưu tiên, output buffer đầy hoặc giới hạn số tác vụ đồng thời. Ngược lại, nút đang chạy không nhất thiết đã phát tất cả token đầu ra; runtime có thể chỉ xuất kết quả khi thao tác hoàn thành, hoặc triển khai phát dữ liệu theo cách khác.

Trong nhiều mô tả *actor-based dataflow*, điều kiện đủ token thường được gọi là **firing rule**. Với mô hình streaming tổng quát, điều kiện còn có thể phụ thuộc nhãn dữ liệu, thời gian, trạng thái hoặc chính sách kích hoạt riêng của toán tử.

### Firing không nhất thiết là một thread hay một lần gọi API

Một firing là **đơn vị ngữ nghĩa**, không phải sự cam kết rằng hệ điều hành tạo một thread. Runtime có thể:

- thực hiện nhiều firing tuần tự trên một thread;
- chạy firing độc lập của các nút khác nhau song song;
- gộp nhiều phần tử thành một batch để giảm overhead;
- thực thi actor trên máy khác nếu có mô hình phân tán.

Do đó, **đồ thị cho thấy quan hệ phụ thuộc**, còn **scheduler và runtime quyết định cách triển khai thực thi**.

## 3. Quy tắc tiêu thụ và phát token

Với một actor `A`, ta có thể mô tả:

- `c_i`: số token phải **tiêu thụ** ở cổng đầu vào `i` trong một firing.
- `p_j`: số token **được tạo** ở cổng đầu ra `j` sau firing.
- `f`: phép tính biến đổi những token đã nhận thành đầu ra/trạng thái mới.

Trong **synchronous dataflow (SDF)**, các hệ số tiêu thụ và phát `c_i`, `p_j` là cố định cho mỗi actor/cổng. Với **dynamic dataflow**, số lượng hay điều kiện kích hoạt có thể thay đổi dựa trên token, trạng thái hoặc nhánh điều khiển. Không nên áp quy tắc “một token vào, một token ra” cho tất cả đồ thị.

### Một đầu vào, một đầu ra

Nút `square` có cấu hình tiêu thụ `1`, phát `1`:

```text
in = [2, 3]    out = []
firing #1: consume 2 -> produce 4
firing #2: consume 3 -> produce 9
in = []        out = [4, 9]
```

Nút lọc `filter(x > 0)` có thể tiêu thụ một phần tử nhưng **không tạo đầu ra** nếu điều kiện sai. Ở một số mô hình, filter là actor động với tốc độ phát thay đổi; ở framework stream, filter thường được xem là toán tử nhận phần tử và chỉ chuyển tiếp những phần tử đạt điều kiện.

### Hai đầu vào: cần đủ token ở cả hai bên

Giả sử actor `sum` tiêu thụ **một token từ mỗi cổng** và phát **một token tổng**. Mỗi cạnh là FIFO và các phần tử theo đúng thứ tự tương ứng:

```mermaid
flowchart LR
    L["left: [2, 5, 7]"] --> J["sum(left, right)"]
    R["right: [10, 20]"] --> J
    J --> O["out: [12, 25]"]
```

| Thời điểm | `left` còn lại | `right` còn lại | `out` | Có thể firing tiếp? |
| --- | --- | --- | --- | --- |
| Ban đầu | `[2, 5, 7]` | `[10, 20]` | `[]` | Có |
| Sau firing 1 | `[5, 7]` | `[20]` | `[12]` | Có |
| Sau firing 2 | `[7]` | `[]` | `[12, 25]` | Không, thiếu token bên `right` |

Nút đã nhận đủ dữ liệu để chạy **hai lần**, dù cổng `left` có ba token. Token `7` chưa bị tiêu thụ; nó có thể được sử dụng khi một token mới xuất hiện ở `right`.

### Một firing có thể tiêu thụ nhiều token trên cùng một cổng

Xét actor `pairAndAdd` với tốc độ tiêu thụ:

\[
c_{left} = 2, \qquad c_{right} = 1, \qquad p_{out} = 1
\]

Nút lấy **hai** token từ `left` và **một** token từ `right`, rồi tính tổng ba giá trị:

```text
left  = [3, 4, 5, 6]
right = [10, 20]

firing #1: (3 + 4) + 10 = 17
firing #2: (5 + 6) + 20 = 31

out = [17, 31]
```

Nếu `left` chỉ có một token còn `right` có mười token, nút **chưa enabled** theo quy tắc SDF ở ví dụ này. Một token ở `left` không đáp ứng được mức tiêu thụ `c_left = 2`.

### Nguồn và đích có gì đặc biệt?

- **Source** có thể không có cổng dữ liệu đầu vào; lần phát của nó được quyết định bởi lịch, tín hiệu ngoài, timer hoặc khả năng sẵn có của nguồn.
- **Sink** có thể không có cổng dữ liệu đầu ra; một firing tiêu thụ dữ liệu để ghi log, lưu bảng, hiển thị hoặc kích hoạt tác dụng phụ.

Nguồn không có đầu vào **không có nghĩa được phát vô hạn mà không kiểm soát**. Với kênh có sức chứa hữu hạn, khả năng phát còn phụ thuộc bộ đệm, flow control và chính sách nguồn.

## 4. Firing và chuyển trạng thái của đồ thị

Mỗi cạnh có thể được mô hình hóa bằng số token đang chờ. Gọi `q_e` là số token trên cạnh `e`; một firing hợp lệ làm **giảm** số token ở các đầu vào đã tiêu thụ và **tăng** số token ở các đầu ra được phát:

\[
q_e' = q_e - c_e + p_e
\]

Trong đó `c_e`/`p_e` là số lượng tiêu thụ/phát **trên chính cạnh `e` trong firing đang xét**; các cạnh không bị tác động có `c_e = p_e = 0`. Công thức là cách nhìn về **số lượng token**, chưa thể hiện đầy đủ thứ tự, nội dung token hoặc trạng thái nội bộ actor.

Ở một kênh hữu hạn có sức chứa `K_e`, sau firing cần thỏa:

\[
0 \le q_e' \le K_e
\]

Trong mô hình tài nguyên/bộ đệm hữu hạn, runtime còn phải đảm bảo không đọc thiếu token và không ghi vượt sức chứa tại thời điểm cam kết kết quả. Một runtime có thể giữ chỗ đầu ra trước khi chạy, chặn ghi khi bộ đệm đầy hoặc dùng giao thức demand. Vì thế điều kiện đầu vào đủ token là điều kiện **cần**, nhưng chưa luôn là điều kiện **đủ** để hoàn thành firing trong hệ thống thực.

### Mô phỏng một vòng lập lịch

Đoạn giả mã sau minh họa scheduler cho một graph với các actor SDF đơn giản và các cạnh FIFO. Mục đích là mô tả **quy tắc kích hoạt**, không giả định đây là thuật toán lập lịch tối ưu:

```text
repeat:
    readyActors = []

    for each actor A:
        enoughInput  = all(inputQueue[i].size >= consumeRate(A, i))
        enoughOutput = all(outputCapacityAvailable(A, j))
        if enoughInput and enoughOutput:
            readyActors.add(A)

    if readyActors is empty:
        break   // Đồ thị đang chờ dữ liệu, chờ sức chứa, hoặc bế tắc.

    A = scheduler.choose(readyActors)
    inputs = takeRequiredTokens(A)     // Tiêu thụ đúng số token/cổng.
    outputs = A.compute(inputs)        // Tính toán theo định nghĩa actor.
    publishOutputs(A, outputs)         // Phát token lên các cạnh đầu ra.
```

Giả mã đơn giản hóa việc đặt chỗ và tính nguyên tử; các runtime có thể tách bước đọc, tính toán, ghi hoặc chạy bất đồng bộ. Với actor có trạng thái, runtime cũng phải cập nhật/truy xuất trạng thái đúng quy tắc. Nếu không có actor nào sẵn sàng, điều đó **chưa đủ kết luận deadlock**: hệ thống có thể đang chờ nguồn bên ngoài hoặc sự kiện sẽ đến sau.

## 5. Phân nhánh và ghép nhánh: token nào đi với token nào?

### Phân nhánh: một token được dùng ở nhiều nơi

Trong pipeline tính tổng tiền đơn hàng, cùng một đơn `ORD-42` có thể cấp dữ liệu cho `subtotal` và `shipping`:

```mermaid
flowchart LR
    S["Order ORD-42"] --> A["Tính subtotal"]
    S --> B["Tính shipping"]
    A -->|"Subtotal ORD-42"| J["Join theo orderId"]
    B -->|"Shipping ORD-42"| J
    J --> C["OrderTotal ORD-42"]
```

Đồ thị thể hiện **hai nhu cầu nhận dữ liệu**. Cách thức thực thi cần được xác định rõ:

- **Broadcast/fan-out:** cả hai nhánh nhận dữ liệu tương ứng từ cùng đơn hàng.
- **Partition/work sharing:** chỉ một trong các worker nhận token để phân tải.

Nếu hai nhánh phải tính hai thành phần của **cùng một** hóa đơn, dùng cơ chế chia việc mà mỗi token chỉ đến một worker sẽ làm thiếu một đầu vào của `Join`. Hình vẽ hai mũi tên chưa nói đủ về luật broadcast, copy hay chia sẻ bộ nhớ; runtime cần định nghĩa các luật ấy.

### Ghép nhánh: đủ số lượng chưa chắc ghép đúng

Giả sử hai nhánh hoàn tất theo thứ tự khác nhau:

```text
subtotal: [Subtotal(ORD-42, 240000), Subtotal(ORD-43, 50000)]
shipping: [Shipping(ORD-43, 10000), Shipping(ORD-42, 15000)]
```

Nếu nút `Join` chỉ lấy **đầu hàng đợi bên trái và đầu hàng đợi bên phải** theo FIFO, nó sẽ ghép `ORD-42` với `ORD-43`: đủ hai token nhưng **sai ngữ nghĩa nghiệp vụ**.

Một nút join theo `orderId` cần giữ hoặc tìm các token tương ứng:

| Khóa `orderId` | Subtotal | Shipping | Kết quả |
| --- | ---: | ---: | ---: |
| `ORD-42` | `240000` | `15000` | `255000` |
| `ORD-43` | `50000` | `10000` | `60000` |

Tùy mô hình, runtime có thể dùng **token gắn nhãn (tagged tokens)**, khóa tương quan, buffer theo key hoặc chiến lược join của hệ thống streaming. Khi token có key, định nghĩa **enabled** có thể là “đã có đủ token với **cùng key**”, thay vì chỉ “mỗi cổng có ít nhất một token”.

Đừng nhầm các toán tử khác nhau:

| Toán tử/ý tưởng | Điều kiện tạo kết quả | Hệ quả |
| --- | --- | --- |
| **Zip theo vị trí** | Có phần tử kế tiếp từ mỗi nhánh | Đúng khi các nhánh đã có quan hệ vị trí tương ứng. |
| **Join theo khóa** | Có phần tử phù hợp theo key và chính sách join | Cần quản lý token đến lệch thứ tự, thiếu hoặc trùng. |
| **Combine latest** | Đã có giá trị ban đầu ở các nguồn và có một cập nhật theo luật toán tử | Có thể tái dùng giá trị mới nhất của nhánh còn lại; **không phải** ghép mỗi token đúng một lần. |

Hợp đồng về ghép nhánh cần quy định điều gì xảy ra khi một phía đến rất muộn, biến mất, phát nhiều bản ghi cùng khóa hoặc kết thúc luồng. Những quyết định này ảnh hưởng trực tiếp đến tính đúng đắn và lượng bộ nhớ dùng để giữ token chờ ghép.

## 6. Token trong chu trình và hiện tượng chờ vô hạn

Đồ thị dataflow **không bắt buộc là DAG** (đồ thị có hướng không chu trình). Các hệ thống cho phép feedback có thể tạo chu trình, chẳng hạn dùng kết quả bước trước làm đầu vào bước sau.

```mermaid
flowchart LR
    A["A: xử lý"] --> B["B: cập nhật"]
    B -->|"cạnh feedback"| A
```

Giả sử cả `A` và `B` đều cần **một token từ cổng đầu vào** để firing. Nếu cả hai cạnh trong chu trình ban đầu đều rỗng, không nút nào enabled: `A` chờ `B`, còn `B` chờ `A`. Đây là ví dụ cơ bản về tình trạng **bế tắc do thiếu token khởi tạo**.

Một số mô hình có thể đặt **initial token/delay** lên cạnh feedback để mở đầu vòng tính:

```text
Ban đầu:     A -> B: []       B -> A: [state0]
Firing A:    nhận state0, phát nextState lên A -> B
Firing B:    nhận nextState, phát state1 lên B -> A
Lặp lại:     xử lý state1, state2, ... theo quy tắc dừng
```

Tuy vậy, thêm token khởi tạo **không bảo đảm** đồ thị luôn chạy tiến: tốc độ tiêu thụ/phát, sức chứa buffer, điều kiện nhánh và lịch thực thi vẫn có thể gây chờ hoặc bế tắc. Trong SDF, việc phân tích cân bằng tốc độ token và lịch lặp là một bước quan trọng khi xác định đồ thị có thể chạy ổn định hay không.

### Khi nào là deadlock, khi nào chỉ đang chờ?

- **Chờ hợp lệ:** nút đang đợi dữ liệu sẽ được producer hoặc nguồn ngoài cung cấp sau đó.
- **Bế tắc (deadlock):** các tác vụ/actor phụ thuộc vòng tròn hoặc bị khóa điều kiện khiến không tác vụ nào có thể tiến triển theo quy tắc hiện tại.
- **Đói tài nguyên (starvation):** actor có cơ hội chạy nhưng scheduler liên tục chọn công việc khác hoặc nó không nhận được tài nguyên cần thiết.

Để chẩn đoán, cần xem trạng thái các cạnh, số token, nguồn còn hoạt động hay không, giới hạn buffer và quyết định scheduler. Việc quan sát thấy “không có firing” tại một thời điểm riêng lẻ không đủ để kết luận hệ thống bế tắc.

## 7. Firing, tốc độ token và backpressure

Một pipeline hoạt động liên tục có thể sản sinh token nhanh hơn khả năng nút kế tiếp tiêu thụ. Ví dụ:

\[
\lambda_{in} = 200\ \text{token/s},\quad \mu_{out} = 150\ \text{token/s}
\]

Nếu tốc độ duy trì như giả định, không có cơ chế giảm tốc hay giới hạn bộ đệm, số token chờ sẽ tăng xấp xỉ:

\[
\Delta q = (200-150)\times 60 = 3000\ \text{token sau 60 giây}
\]

Hậu quả có thể là tăng độ trễ, chiếm bộ nhớ hoặc làm producer phải chờ. **Backpressure** là cơ chế truyền áp lực từ bên nhận chậm về bên phát để điều tiết tốc độ hoặc lượng dữ liệu đang được xử lý.

| Cơ chế | Ảnh hưởng đến token/firing | Điểm cần hiểu |
| --- | --- | --- |
| Bộ đệm hữu hạn | Giới hạn số token có thể nằm trên cạnh | Buffer đầy có thể chặn việc phát hoặc kích hoạt chính sách tràn. |
| Pull/request | Bên nhận thông báo nhu cầu nhận dữ liệu | Có demand không đồng nghĩa mọi node đã hoàn tất firing. |
| Giới hạn concurrency | Giảm số firing/tác vụ đồng thời | Tránh quá tải nhưng cũng có thể giảm throughput. |
| Batching | Một lần xử lý gom nhiều token | Có thể tăng hiệu suất, đổi độ trễ và ranh giới xử lý. |
| Drop/retry/persist | Xử lý khi vượt khả năng phục vụ | Phải định nghĩa rõ chấp nhận mất, lặp hay lưu dữ liệu. |

**Token và firing mô tả logic dữ liệu; backpressure mô tả khả năng hệ thống kiểm soát lưu lượng trong quá trình hiện thực.** Không nên suy ra hệ thống an toàn với tải cao chỉ từ việc nút có quy tắc kích hoạt rõ ràng.

## 8. Minh họa firing bằng Java: hai hàng đợi đầu vào

Ví dụ sau hiện thực đúng quy tắc **mỗi firing tiêu thụ một số từ mỗi hàng đợi và phát một số tổng**. Đây là mô phỏng bằng bộ nhớ để làm rõ ngữ nghĩa, **không phải** một framework dataflow bất đồng bộ hay hệ thống backpressure hoàn chỉnh.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public class TokenFiringDemo {
    // Một lần firing chỉ hợp lệ khi mỗi cổng đầu vào có ít nhất một token.
    static boolean fireOnce(Deque<Integer> left,
                            Deque<Integer> right,
                            Deque<Integer> out) {
        if (left.isEmpty() || right.isEmpty()) {
            return false; // Chưa enabled: không tiêu thụ token nào.
        }

        int a = left.removeFirst();
        int b = right.removeFirst();
        out.addLast(Math.addExact(a, b));
        return true;
    }

    public static void main(String[] args) {
        Deque<Integer> left = new ArrayDeque<>(List.of(2, 5, 7));
        Deque<Integer> right = new ArrayDeque<>(List.of(10, 20));
        Deque<Integer> out = new ArrayDeque<>();

        int firings = 0;
        while (fireOnce(left, right, out)) {
            firings++;
        }

        System.out.println("firings=" + firings); // firings=2
        System.out.println("out=" + out);         // out=[12, 25]
        System.out.println("left=" + left);       // left=[7]
        System.out.println("right=" + right);     // right=[]
    }
}
```

Trong ví dụ này, mỗi `Integer` là một token. Hai `Deque` đầu vào là các cạnh FIFO; `fireOnce` mô tả một actor; lệnh gọi trả về `true` tương ứng một firing thành công. Dữ liệu còn lại `[7]` cho thấy **có token ở một cổng chưa đủ để firing**.

Mã sử dụng hàng đợi không có giới hạn tường minh, không xử lý phát song song và không hiện thực điều kiện output capacity. Nếu triển khai đa luồng, đọc và ghi nhiều hàng đợi phải được đồng bộ phù hợp để tránh mất tính nhất quán giữa kiểm tra điều kiện và tiêu thụ; ví dụ đơn luồng này không giải quyết vấn đề đó.

### Liên hệ `CompletableFuture` và Reactive Streams

Đối với module lập trình dataflow, cần phân biệt hai cách hiện thực quen thuộc:

- **`CompletableFuture<T>`:** biểu diễn một phép tính tương lai sẽ hoàn thành với **một giá trị `T` hoặc lỗi**. `thenApply`, `thenCombine`, `allOf` khai báo quan hệ phụ thuộc giữa các stage. Khi stage được kích hoạt bởi completion, ta có thể *liên tưởng* đến firing, nhưng mỗi `CompletableFuture` không phải một cạnh FIFO mang nhiều token; không có cơ chế `request(n)` theo từng phần tử.
- **Reactive Streams / `java.util.concurrent.Flow`:** biểu diễn một luồng nhiều phần tử; `Publisher` có thể phát nhiều `onNext(item)`, `Subscriber` dùng `Subscription.request(n)` để biểu thị số lượng phần tử muốn nhận. Từng item có thể được xem là đơn vị dữ liệu đi qua pipeline, nhưng một lần `onNext` **không nhất thiết tương đương** một firing theo ngữ nghĩa SDF; các toán tử như `buffer`, `filter`, `zip`, `flatMap` có quy tắc tiêu thụ/phát khác nhau.

Trong các hệ xử lý phân tán, runtime còn có thể thực hiện lại tác vụ sau sự cố. **Một firing theo mô hình logic không bảo đảm tác dụng phụ chỉ diễn ra đúng một lần trong hệ thống thực.** Nếu sink ghi tiền hoặc cập nhật trạng thái ngoài, ứng dụng cần lựa chọn cơ chế bảo đảm giao nhận, giao dịch hoặc thao tác idempotent theo yêu cầu nghiệp vụ.

## 9. Các nhầm lẫn thường gặp

| Nhận định dễ nhầm | Hiểu đúng |
| --- | --- |
| “Một cạnh chỉ chứa một token.” | Một cạnh có thể mang nhiều token theo thời gian, hoặc lưu nhiều token cùng lúc nếu mô hình và buffer cho phép. |
| “Có token là nút phải chạy ngay.” | Có token chỉ góp phần làm nút enabled; còn thiếu đầu vào khác, output capacity, scheduler hoặc điều kiện bổ sung. |
| “Một firing luôn nhận một token và phát một token.” | Tốc độ tiêu thụ/phát phụ thuộc actor và mô hình; có thể là nhiều-vào/một-ra, một-vào/nhiều-ra hoặc không phát phần tử. |
| “Hai nhánh có token thì luôn ghép đúng.” | Join theo vị trí, theo key, theo thời gian hay theo latest có ngữ nghĩa khác nhau. |
| “Hai firing nghĩa là hai thread.” | Firing là đơn vị ngữ nghĩa; thread là quyết định lập lịch/triển khai. |
| “Không nút nào chạy nghĩa là deadlock.” | Có thể đang chờ nguồn dữ liệu ngoài hoặc một tín hiệu hợp lệ sẽ đến sau. |
| “Token xử lý một lần nghĩa là sink chắc chắn ghi đúng một lần.” | Retry, lỗi mạng và tác dụng phụ cần cơ chế bảo đảm riêng. |

## 10. Bài tập tự kiểm tra

**Bài 1 — Đếm firing:** Actor `A` tiêu thụ `2` token từ cổng `x` và `1` token từ cổng `y`, phát một kết quả. Hiện `x=[1,2,3,4,5]`, `y=[10,20,30]`. Giả sử không bị giới hạn output và không có token mới đến. Actor firing được tối đa bao nhiêu lần?

**Đáp án:** **2 lần.** Cổng `x` hỗ trợ `floor(5/2)=2` firing, cổng `y` hỗ trợ `floor(3/1)=3`; lấy giới hạn nhỏ nhất là `2`. Còn một token ở `x` và một token ở `y`, nhưng `x` không đủ hai token cho firing thứ ba.

**Bài 2 — Ghép dữ liệu:** Nhánh `subtotal` đã phát kết quả cho `ORD-42`, còn `shipping` chỉ có token cho `ORD-43`. Nút join theo `orderId` có enabled để tính tổng `ORD-42` không?

**Đáp án:** **Không.** Với join theo khóa, cần cả hai token mang `orderId=ORD-42`. Chỉ đủ một token ở mỗi nhánh mà không cùng khóa thì chưa đủ điều kiện ghép cho đơn đó.

**Bài 3 — Chu trình:** Hai actor `A` và `B` nối vòng tròn, mỗi actor cần một token đầu vào để phát một token. Mọi cạnh ban đầu đều rỗng, không có nguồn bên ngoài. Điều gì xảy ra?

**Đáp án:** **Không actor nào enabled**, vì cả hai đều đợi token từ actor kia. Trong mô hình đã mô tả, hệ thống không thể tiến triển. Có thể cần initial token hoặc thiết kế lại cách kích hoạt, đồng thời phải xét giới hạn buffer và luật phát token.

**Bài 4 — Firing và concurrency:** Một actor nhận mỗi giây 100 token, mỗi firing tiêu thụ 10 token và mất 200 ms để hoàn tất. Nếu runtime chỉ thực hiện được **một firing tại một thời điểm**, nó có đủ năng lực duy trì lưu lượng không?

**Đáp án:** **Không.** Năng lực xử lý là `1/0,2 = 5` firing/giây, tương ứng `5 × 10 = 50` token/giây, thấp hơn 100 token/giây đi vào. Nếu tốc độ giữ nguyên và không điều tiết, backlog sẽ tăng khoảng 50 token/giây.

## Ghi nhớ

- **Token** là đơn vị dữ liệu/điều khiển được truyền hoặc tiêu thụ theo quy tắc đồ thị. Cạnh là đường đi logic của token; nút định nghĩa phép xử lý.
- **Firing** là một lần actor thực thi theo ngữ nghĩa: cần đủ token và các điều kiện liên quan, tiêu thụ đầu vào, có thể cập nhật trạng thái và phát đầu ra.
- **Enabled khác executing, và executing khác completed.** Scheduler, tài nguyên và buffer quyết định tiến độ thực tế.
- **Số token mỗi firing không cố định trên mọi mô hình**. Trong SDF có thể mô tả rõ các mức tiêu thụ/phát; trong các mô hình động, quy tắc có thể phụ thuộc dữ liệu hoặc trạng thái.
- **Firing đúng chưa đủ đảm bảo hệ thống đúng.** Phải xác định quy tắc join, điều kiện khởi tạo vòng lặp, giới hạn lưu đệm, xử lý lỗi và bảo đảm tác dụng phụ.

Khi đã hình dung token di chuyển và bị tiêu thụ qua từng lần firing, bạn có thể tiếp tục phân tích **ngữ nghĩa thực thi đồ thị, lập lịch actor, backpressure, pipeline batch/stream và xử lý phân tán** ở mức có thể mô phỏng, kiểm chứng và triển khai.
