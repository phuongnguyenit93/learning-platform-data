# Điều kiện sẵn sàng và quy tắc kích hoạt nút

## 1. Câu hỏi cốt lõi của ngữ nghĩa thực thi

Trong **dataflow programming**, đồ thị cho biết dữ liệu đi qua những nút nào và các nút phụ thuộc nhau ra sao. Tuy nhiên, chỉ nhìn thấy một cạnh `A → B` chưa đủ để quyết định **khi nào B thực sự được phép chạy**. Bộ thực thi cần biết liệu dữ liệu đã tới đúng cổng chưa, có đủ các đầu vào phải ghép hay chưa, điều kiện lọc có thỏa mãn không và nút đã xử lý bộ dữ liệu đó lần nào chưa.

Xét một hệ thống tính tổng tiền đơn hàng. Một nút cần **giá sản phẩm** và **phí vận chuyển** để tính tiền cuối cùng. Giá đến trước không có nghĩa là nút được tính ngay: nó phải chờ phí vận chuyển của **cùng đơn hàng**. Trái lại, nút nhận sự kiện từ *một trong hai nguồn thanh toán* có thể xử lý ngay từng sự kiện hợp lệ mà không cần chờ nguồn còn lại. Hai trường hợp đều có hai cạnh đầu vào, nhưng **quy tắc kích hoạt (firing rule)** khác nhau.

Đây là chủ đề nền tảng của phần **Ngữ nghĩa thực thi** trong module **DATAFLOW_PROGRAMMING**: hiểu cách tác vụ được kích hoạt theo luồng dữ liệu để thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và triển khai bằng `CompletableFuture` hoặc Reactive Streams.

Học xong bài này, bạn sẽ có thể:

- Phân biệt nút **sẵn sàng về logic**, **đã được xếp lịch**, **đang chạy** và **đã hoàn thành**.
- Xác định quy tắc kích hoạt phù hợp cho nút một đầu vào, `join`, `merge`, nhánh điều kiện và nút xử lý luồng.
- Giải thích cách token/giá trị được ghép đúng lượt xử lý và cách tránh chạy trùng hoặc chờ vô hạn.
- Liên hệ điều kiện sẵn sàng với `CompletableFuture`, tín hiệu `request(n)` và việc giới hạn tài nguyên trong Reactive Streams.

## 2. Dữ liệu đến nút: token, cổng và lần kích hoạt

Một **nút (node)** đại diện cho phép biến đổi hoặc tác vụ; mỗi **cổng vào (input port)** nhận dữ liệu từ cạnh đi vào; một **token** biểu thị một đơn vị dữ liệu sẵn có trên cạnh/cổng. Token có thể là giá trị đơn lẻ, bản ghi, thông điệp sự kiện hoặc kết quả hoàn tất của tác vụ bất đồng bộ. Từ *token* ở đây là mô hình diễn giải; không phải mọi thư viện Java đều tạo ra một đối tượng tên `Token`.

Ví dụ, nút `total` có hai cổng:

```text
total.price    <- 100_000
total.shipping <- 20_000
total.output   -> 120_000
```

Để biết nút có thể chạy chưa, cần định nghĩa **hợp đồng đầu vào**: mỗi cổng đòi hỏi bao nhiêu giá trị, những giá trị nào thuộc cùng một lượt xử lý, điều kiện chọn nhánh là gì và dữ liệu sẽ được tiêu thụ hay giữ lại sau khi chạy.

| Khái niệm | Ý nghĩa trong thực thi | Ví dụ |
|---|---|---|
| `available` | Token đã tới và đang được giữ tại cổng/hàng đợi | Phí vận chuyển đã tính xong |
| `enabled` / `ready` | Có đủ dữ liệu phù hợp với quy tắc để **cho phép** một lần kích hoạt | Đã có cả giá và phí của đơn `O-17` |
| `scheduled` | Một lượt chạy được chọn vào hàng đợi executor | `total(O-17)` đã xếp hàng |
| `running` | Worker đang thực hiện phép toán | Worker tính tổng tiền |
| `completed` | Lượt chạy hoàn tất thành công và xuất đầu ra | Xuất tổng tiền |
| `consumed` / `reserved` | Token được lấy ra hoặc giữ độc quyền cho lượt chạy | Hai đầu vào không bị lượt khác dùng trùng |

**Sẵn sàng không đồng nghĩa với đang chạy.** Một nút có thể đủ dữ liệu nhưng phải đợi worker trống, giới hạn số request đang hoạt động, giới hạn bộ nhớ hoặc tín hiệu từ hạ nguồn. Ngược lại, worker rảnh không cho phép nút chạy khi nó còn thiếu dữ liệu bắt buộc.

### 2.1. Mô tả điều kiện kích hoạt bằng ký hiệu

Với nút `v`, gọi `I(v)` là tập cổng vào và `B(v,p,k)` là hàng đợi token trên cổng `p` cho lượt xử lý/khóa tương quan `k`. Một nút kiểu **AND-join** nhận một token từ mỗi cổng bắt buộc sẽ sẵn sàng khi:

\[
ready(v,k) \iff \bigwedge_{p\in I_{required}(v)} |B(v,p,k)|\ge 1
\]

Nếu có thêm điều kiện nghiệp vụ `guard(v,k)`, thì:

\[
enabled(v,k) = ready(v,k)\land guard(v,k)
\]

Hai công thức trên chỉ áp dụng cho **quy tắc đợi đủ cổng và một token mỗi cổng**; chúng không phải định nghĩa chung của mọi mô hình dataflow. Nút `merge` có thể được phép chạy khi **một** cổng có dữ liệu, trong khi nút tổng hợp cửa sổ thời gian có thể cần thêm điều kiện kết thúc cửa sổ.

Trong hệ thống thực, `k` có thể là `orderId`, `requestId`, khóa bản ghi, chỉ số lượt hoặc định danh của một batch. Không gắn khóa tương quan cho các nhánh bất đồng bộ dễ dẫn đến tình huống nút chạy đúng thời điểm nhưng sử dụng **sai cặp giá trị**.

## 3. Theo dõi một lần thực thi: AND-join

Giả sử một đơn hàng cần hai phép tính độc lập: thuế và phí vận chuyển.

```mermaid
flowchart LR
    O["Đơn hàng"] --> T["Tính thuế"]
    O --> S["Tính phí vận chuyển"]
    T -->|"tax(orderId)"| J["Tính tổng tiền (AND-join)"]
    S -->|"shipping(orderId)"| J
    J --> R["Kết quả"]
```

Điều kiện kích hoạt của nút `J` là **đã có `tax` và `shipping` cùng `orderId`**. Ví dụ với `O-17`, giá trị cơ sở là 100, thuế 10 và phí vận chuyển 7:

| Thời điểm | Token mới tới | Dữ liệu đang giữ tại `J` | `J` sẵn sàng? | Hành động |
|---|---|---|---|---|
| `t0` | Chưa có | Không có | Không | Chờ |
| `t1` | `tax(O-17)=10` | `tax=10` | Không | Giữ token thuế |
| `t2` | `shipping(O-17)=7` | `tax=10`, `shipping=7` | Có | Tạo một lượt chạy |
| `t3` | Nút chạy xong | Hai token đã được tiêu thụ cho lượt này | Không còn lượt chờ | Phát `total(O-17)=117` |

**Tại `t1`, nút đã có dữ liệu nhưng chưa đủ điều kiện kích hoạt.** Tại `t2`, cả hai cổng cần thiết đều có token cùng khóa; hệ thống được phép xếp lịch một lần tính. Tại `t3`, nút phát đầu ra; nó chỉ có thể kích hoạt lần nữa nếu có bộ token hợp lệ mới theo chính sách của hệ thống.

### 3.1. Vì sao cần khóa tương quan?

Giả sử token đến theo thứ tự:

```text
tax(O-17) = 10
tax(O-18) = 15
shipping(O-18) = 9
shipping(O-17) = 7
```

Nếu ghép token thuế đầu tiên với token vận chuyển đầu tiên theo **thứ tự đến**, hệ thống sẽ tạo cặp `tax(O-17)` và `shipping(O-18)` sai. Ghép theo `orderId` cho kết quả đúng:

- `O-18`: `tax=15` được ghép với `shipping=9`.
- `O-17`: `tax=10` được ghép với `shipping=7`.

Để thực thi lâu dài, trạng thái chờ cần giới hạn dung lượng hoặc thời gian sống (*TTL*): nếu một nhánh không bao giờ gửi dữ liệu cho `O-19`, giữ token ở nhánh kia vĩnh viễn sẽ làm rò rỉ bộ nhớ. Chính sách timeout phải xác định rõ hủy lượt, báo lỗi hay dùng giá trị mặc định.

## 4. Các quy tắc kích hoạt thường gặp

Các nút có cùng số cạnh đầu vào **không nhất thiết** có cùng điều kiện `ready`.

| Quy tắc | Điều kiện cho một lần kích hoạt | Hành vi cần chú ý |
|---|---|---|
| **Nguồn (source)** | Sự kiện ngoài, timer hoặc vòng đời ứng dụng yêu cầu phát dữ liệu | Không nhất thiết cần cạnh vào |
| **Một đầu vào (map)** | Có token ở cổng bắt buộc | Thường xử lý một token và phát kết quả tương ứng |
| **Tất cả (AND / join)** | Đủ token phù hợp ở **mọi** cổng bắt buộc | Cần ghép theo khóa/lượt, tránh ghép nhầm |
| **Bất kỳ (OR / merge)** | Có token tại **ít nhất một** cổng hợp lệ | Có thể xử lý từng token, không đợi các nguồn khác |
| **Lấy cặp theo vị trí (zip)** | Mỗi nguồn có phần tử kế tiếp | Ghép theo thứ tự phần tử, dễ kẹt khi một nguồn chậm hoặc kết thúc |
| **Giá trị mới nhất (combine latest)** | Mỗi nguồn đã có giá trị đầu tiên; sau đó một nguồn có giá trị mới | Có thể phát nhiều lần với giá trị mới nhất của nguồn còn lại |
| **Điều kiện (guard / filter)** | Có dữ liệu cần thiết **và** điều kiện đúng | Khi guard sai, phải định nghĩa rõ bỏ token hay tiếp tục chờ |
| **Cửa sổ / tập hợp** | Đủ số phần tử hoặc cửa sổ được đóng theo quy tắc | Phụ thuộc event time, watermark, timeout hoặc chính sách riêng |
| **Tích lũy có trạng thái** | Có sự kiện mới và trạng thái khởi tạo/sẵn sàng | Mỗi lượt cập nhật trạng thái theo thứ tự xác định |

### 4.1. `join` khác `merge` như thế nào?

Với hai cổng A, B:

```text
AND-join: A có token + B có token -> chạy với (A, B)
OR-merge: A có token hoặc B có token -> chạy với token đến từ nguồn đó
```

Nếu một hệ thống báo động nhận dữ liệu từ cảm biến khói **hoặc** nhiệt, `merge` có thể kích hoạt theo từng cảnh báo. Nếu hệ thống cần xác nhận **cả hai** tín hiệu trong cùng cửa sổ thời gian trước khi nâng mức báo động, nó cần quy tắc `join` hoặc một phép kết hợp có trạng thái rõ ràng. Chọn sai quy tắc sẽ dẫn đến báo động sớm hoặc bỏ sót sự kiện.

### 4.2. `zip` khác `combineLatest`

Cho hai nguồn phát lần lượt:

```text
A:  A1 ---- A2 -------- A3
B:  ---- B1 -------- B2
```

- `zip` ghép lần lượt `(A1,B1)`, `(A2,B2)` và có thể giữ `A3` chờ `B3`; chính sách hoàn tất sẽ quyết định cách xử lý token còn dư.
- `combineLatest` thường chỉ bắt đầu phát sau khi **cả hai nguồn đã có ít nhất một giá trị**. Khi có `(A1,B1)`, nó phát một kết quả; sau đó `A2` đến sẽ tạo `(A2,B1)`, `B2` đến sẽ tạo `(A2,B2)` và `A3` sẽ tạo `(A3,B2)`.

Đây là hai hợp đồng khác nhau. `combineLatest` giữ lại bản sao giá trị gần nhất để dùng lại, còn `zip` thường tiêu thụ từng phần tử theo vị trí. Hợp đồng cụ thể về thứ tự, lỗi và hoàn tất phụ thuộc thư viện/operator được sử dụng.

### 4.3. Nhánh điều kiện và token không được tạo

```mermaid
flowchart LR
    X["Sự kiện đầu vào"] --> C{"Có hợp lệ?"}
    C -->|"Đúng"| V["Xử lý hợp lệ"]
    C -->|"Sai"| E["Ghi nhận lỗi"]
```

Trong luồng `if/else`, thường **chỉ một nhánh** phát token cho mỗi lượt. Nút phía sau không được mặc định chờ token từ cả hai nhánh nếu nhánh không được chọn sẽ không bao giờ tạo token. Có thể dùng một nút hợp nhất lựa chọn, token đánh dấu kết thúc nhánh, hoặc hợp đồng cho phép đầu vào tùy chọn. Cần mô tả quy tắc này ngay từ lúc thiết kế đồ thị, thay vì hy vọng bộ lập lịch tự suy ra từ mũi tên.

## 5. Vòng đời của một lần kích hoạt

Một lượt xử lý có thể được quan sát qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Ready: đủ token + guard đúng
    Ready --> Scheduled: scheduler nhận lượt
    Scheduled --> Running: worker bắt đầu
    Running --> Completed: xuất kết quả
    Running --> Failed: ném lỗi / hết hạn
    Completed --> [*]
    Failed --> [*]
```

Đây là **vòng đời của một lượt kích hoạt**, không phải trạng thái vĩnh viễn của nút. Trong pipeline streaming, cùng một nút có thể có nhiều lượt thuộc các `orderId` khác nhau; mỗi lượt có trạng thái độc lập. Khi hạn mức song song cho phép, những lượt này có thể chạy đồng thời.

Một quy trình thực thi thực dụng gồm bốn quyết định:

1. **Kiểm tra dữ liệu:** cổng nào đã có token và token nào cùng lượt/khóa?
2. **Kiểm tra quy tắc:** `AND`, `OR`, guard, cửa sổ hoặc điều kiện trạng thái có thỏa mãn?
3. **Giữ đầu vào và xếp lịch:** chọn token của lượt chạy, đánh dấu đã đặt chỗ, tránh một token tạo hai lượt không chủ đích.
4. **Chạy và phát kết quả:** khi có tài nguyên, thực hiện phép biến đổi; phát token đầu ra, hoặc xử lý lỗi/hủy theo hợp đồng.

Phân biệt **ready logic** và **có tài nguyên thực thi** giúp tránh một hiểu lầm phổ biến: khi thiếu worker hoặc hạ nguồn chưa nhận dữ liệu, nút vẫn có thể *ready* nhưng chưa được chạy. Đối với một nút có tác dụng phụ, việc đánh dấu/giữ token cần đảm bảo **một lượt không bị lên lịch hai lần do hai đầu vào đến gần như đồng thời**.

## 6. Bộ kích hoạt tối giản cho DAG thực thi một lần

Trong DAG chạy **đúng một lần** cho một bộ đầu vào, mỗi nút có thể giữ `remainingInputs`: số cổng đầu vào bắt buộc còn thiếu. Giá trị này gần giống `in-degree` của nút khi mỗi cạnh tương ứng đúng một đầu vào phải có kết quả. Khi một tiền nhiệm hoàn tất thành công, nút nhận được đầu vào; khi đếm về 0, nó được đánh dấu `ready`.

```text
initialize:
    for mỗi nút v:
        remainingInputs[v] = số đầu vào bắt buộc của v
        state[v] = WAITING

onInputAvailable(v, inputPort, value):
    nếu inputPort đã nhận dữ liệu cho lượt này:
        xử lý theo chính sách trùng lặp; không tự giảm bộ đếm lần nữa
    ngược lại:
        lưu value ở inputPort
        remainingInputs[v] -= 1

    nếu remainingInputs[v] == 0 và state[v] == WAITING:
        nếu guard(v) thỏa mãn:
            state[v] = READY
            đưa v vào readyQueue đúng một lần

dispatcher:
    khi có worker và còn hạn mức chạy:
        lấy v khỏi readyQueue
        chuyển READY -> SCHEDULED -> RUNNING một cách an toàn
        chạy v trên bộ đầu vào đã chốt
        nếu thành công: phát đầu ra cho các nút kế tiếp
        nếu thất bại: đánh dấu FAILED và xử lý phụ thuộc/lỗi
```

**Giới hạn của cách đếm:** không thể tái sử dụng nguyên xi `remainingInputs == 0` cho stream vô hạn, nút `merge`, kết hợp theo khóa, cổng tùy chọn hoặc token lặp lại. Với luồng liên tục, mỗi cổng thường có hàng đợi và nút phải lựa chọn **một bộ token hợp lệ cho từng lần kích hoạt**. Đếm cạnh của đồ thị chỉ xác định cấu trúc phụ thuộc, không cho biết có bao nhiêu phần tử đang đợi trong hàng đợi.

Đối với nhiều luồng/khóa, có thể dùng thuật toán ở mức khái niệm:

```text
onToken(v, port, key, token):
    lưu token vào inbox[v, key, port]
    nếu firingRule(v, key, inbox) thỏa mãn:
        chọn và đặt chỗ bộ token cần cho một lượt chạy
        enqueueReady(v, key, reservedTokens)

onWorkerAvailable():
    lấy lượt hợp lệ từ readyQueue
    chạy với reservedTokens
    phát đầu ra hoặc lỗi theo cùng key
    giải phóng tài nguyên và xét các lượt tiếp theo còn đủ dữ liệu
```

Pseudocode không quy định một cấu trúc lưu trữ duy nhất. Khi có nhiều thread, bước **kiểm tra quy tắc + đặt chỗ token + ghi nhận lượt** phải được đồng bộ hoặc xử lý tuần tự theo cùng khóa để tránh race condition. Khi quy tắc có thể tạo nhiều lượt từ nhiều token đang chờ, bộ thực thi cần tiếp tục kiểm tra cho đến khi không còn bộ đầu vào hợp lệ hoặc đạt hạn mức.

## 7. Trạng thái, vòng lặp và nguy cơ deadlock

Một đồ thị dataflow không nhất thiết là DAG. Vòng phản hồi có thể hợp lệ nếu nút lưu trạng thái tạo được token khởi đầu. Ví dụ tính tổng tích lũy:

\[
s_{t+1}=s_t+x_t, \qquad s_0=0
\]

```mermaid
flowchart LR
    X["Token mới x(t)"] --> A["Cộng"]
    S["Bộ nhớ trạng thái, khởi tạo s(0)=0"] -->|"s(t)"| A
    A -->|"s(t+1)"| S
    A --> OUT["Kết quả tích lũy"]
```

Ở mỗi lượt `t`, nút `Cộng` cần một token `x(t)` và giá trị trạng thái `s(t)`. Nếu bộ nhớ trạng thái không có giá trị khởi tạo, nút sẽ chờ trạng thái, trong khi trạng thái lại chờ kết quả của nút: **chờ vòng (deadlock)**. Mặt khác, nếu hai lượt cập nhật cùng một trạng thái được chạy không có quy tắc đồng bộ, kết quả có thể bị mất cập nhật hoặc không còn đúng thứ tự mong muốn.

Vì vậy, với nút có trạng thái phải xác định rõ giá trị ban đầu, thời điểm đọc/ghi, quyền sở hữu trạng thái, quy tắc xử lý các lượt cạnh tranh và điều kiện dừng. Đồ thị vòng có thể thực thi được, nhưng việc “đủ cạnh đầu vào” không đủ để chứng minh tiến triển.

## 8. Ánh xạ điều kiện kích hoạt sang `CompletableFuture`

Trong Java, `CompletableFuture` thường được dùng để biểu diễn **một kết quả bất đồng bộ cho một lượt xử lý**. Mỗi phép kết hợp future mang một quy tắc phụ thuộc cụ thể. Ví dụ sau dùng Java 17, tính tổng chi phí dựa trên giá cơ sở, giảm giá và phí vận chuyển:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FiringRuleDemo {
    static CompletableFuture<Integer> total(
            int basePrice,
            ExecutorService executor) {

        // Hai nhánh không phụ thuộc nhau có thể chạy đồng thời.
        CompletableFuture<Integer> discount =
                CompletableFuture.supplyAsync(() -> 15, executor);
        CompletableFuture<Integer> shipping =
                CompletableFuture.supplyAsync(() -> 8, executor);

        // AND-join: chỉ tính sau khi cả hai future hoàn tất thành công.
        return discount.thenCombine(shipping,
                (d, s) -> basePrice - d + s);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            System.out.println(total(100, executor).join()); // 93
        } finally {
            executor.shutdown();
        }
    }
}
```

Biên dịch và chạy:

```bash
javac FiringRuleDemo.java
java FiringRuleDemo
```

Trong ví dụ, `discount` và `shipping` hoàn tất độc lập. `thenCombine` mô tả **điểm hợp nhánh**: hàm `(d,s) -> ...` chỉ chạy khi **cả hai future hoàn tất bình thường**, bất kể nhánh nào xong trước. Nếu một nhánh hoàn tất lỗi, phép kết hợp bình thường không được gọi và future kết quả hoàn tất lỗi; `join()` có thể ném `CompletionException`.

| API | Quy tắc phụ thuộc/kích hoạt điển hình | Lưu ý |
|---|---|---|
| `thenApply(fn)` | Kích hoạt sau khi **một** future hoàn tất thành công | Phù hợp nút biến đổi một đầu vào |
| `thenCompose(fn)` | Sau kết quả thành công của future trước, khởi tạo/nối future tiếp theo | Phù hợp phụ thuộc bất đồng bộ tuần tự |
| `thenCombine(other, fn)` | Đợi **cả hai** future hoàn tất thành công | `AND-join` cho hai đầu vào |
| `allOf(futures...)` | Future tổng hợp chỉ hoàn tất bình thường khi **tất cả** hoàn tất bình thường | Tự lấy giá trị kết quả từ từng future nếu cần |
| `anyOf(futures...)` | Hoàn tất theo **future đầu tiên hoàn tất**, kể cả khi lỗi | Không tương đương “lấy kết quả thành công đầu tiên” |
| `applyToEither(other, fn)` | Áp dụng hàm khi có một future hoàn tất **bình thường** theo quy tắc API | Ngữ nghĩa lỗi khác `anyOf` |
| `exceptionally(fn)` / `handle(fn)` | Cho phép chuyển hướng kết quả khi lỗi | Phải quyết định cách phục hồi, không mặc định retry |

Các biến thể `*Async(..., executor)` cho phép điều phối hàm tiếp theo lên executor được chỉ định. Phương thức không có hậu tố `Async` không bảo đảm callback chạy trên thread riêng; nó có thể chạy trên thread hoàn tất future hoặc trong tình huống khác do API cho phép. **Quy tắc kích hoạt** quyết định *điều kiện* callback được phép chạy, còn **executor** quyết định *cách bố trí tài nguyên*.

`CompletableFuture` không mặc nhiên xử lý dòng sự kiện vô hạn, ghép token theo khóa hoặc backpressure. Với nhiều đơn hàng đồng thời, ứng dụng phải quản lý future và trạng thái cho từng đơn hàng, cùng giới hạn số tác vụ đang hoạt động.

## 9. Khi nút xử lý luồng liên tục: demand và backpressure

Giả sử nút `parse` liên tục nhận sự kiện từ nguồn và nút `save` ở hạ nguồn ghi vào cơ sở dữ liệu. `parse` có thể đã có đầu vào và sẵn sàng xử lý, nhưng nếu `save` chậm mà `parse` cứ phát đầu ra vô hạn, hàng đợi giữa hai nút có thể tăng không kiểm soát.

```mermaid
flowchart LR
    P["Publisher: nhận sự kiện"] --> A["Processor: parse"]
    A -->|"dữ liệu + demand"| B["Subscriber: lưu DB"]
```

Trong **Reactive Streams**, `Subscriber` có thể báo số phần tử muốn nhận qua `Subscription.request(n)`; `Publisher` phải tôn trọng nhu cầu được yêu cầu theo hợp đồng giao thức. Đó là **backpressure**: hạ nguồn góp phần điều tiết lượng dữ liệu được đẩy tới nó. Trong Java, `java.util.concurrent.Flow` cung cấp các giao diện tương ứng.

Ví dụ một subscriber yêu cầu từng phần tử:

```java
import java.util.concurrent.Flow;

class OneAtATimeSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(Integer item) {
        try {
            process(item);                 // Ví dụ: xử lý đồng bộ một phần tử
            subscription.request(1);      // Chỉ xin phần tử tiếp theo sau đó
        } catch (RuntimeException ex) {
            subscription.cancel();
            System.err.println("Xử lý thất bại: " + ex.getMessage());
        }
    }

    private void process(Integer value) {
        System.out.println(value);
    }

    @Override public void onError(Throwable error) {
        System.err.println("Luồng lỗi: " + error.getMessage());
    }

    @Override public void onComplete() {
        System.out.println("Luồng hoàn tất");
    }
}
```

Mẫu trên minh họa việc **chỉ yêu cầu thêm sau khi xử lý xong**. Với xử lý bất đồng bộ, điểm gọi `request(1)` phải gắn với sự kiện công việc thực sự hoàn tất; gọi ngay sau khi khởi tạo async task có thể cho phép quá nhiều tác vụ đồng thời. Trong ứng dụng thực tế, lỗi của subscriber cần được chuyển qua chính sách hủy/ghi log phù hợp với hợp đồng thư viện. Không ném ngoại lệ từ `onNext` để trông chờ publisher tự gọi `onError`: `onError` dùng để nhận lỗi được báo từ phía luồng upstream.

**Hai loại điều kiện cần phân biệt:** nút *đủ token đầu vào* là **sẵn sàng về dữ liệu**, nhưng nút hoặc cạnh có thể phải *chờ demand/capacity* để không tạo thêm đầu ra vượt giới hạn. Một hệ thống tốt thiết kế cả **firing rule** và **chính sách áp lực ngược**, kể cả bộ đệm hữu hạn, số tác vụ tối đa và chính sách lỗi khi nguồn không thể chậm lại.

## 10. Lỗi, hoàn tất và thời gian chờ cũng là một phần ngữ nghĩa

Điều kiện kích hoạt “đã có dữ liệu” mới mô tả đường thành công. Trong thực tế, mỗi nút và cạnh còn có thể nhận **lỗi**, tín hiệu **hoàn tất nguồn**, **hủy** hoặc **timeout**. Nếu một nhánh bắt buộc thất bại, nút `AND-join` sẽ không thể tạo kết quả bình thường bằng các đầu vào cũ.

| Tình huống | Nếu không định nghĩa chính sách | Một cách xử lý rõ ràng |
|---|---|---|
| Nhánh A có dữ liệu, nhánh B không bao giờ đến | Nút chờ mãi, tồn đọng token | Timeout theo khóa; phát lỗi/hủy hoặc dùng mặc định có chủ ý |
| Một nhánh hoàn tất lỗi | Lượt join không thể thành công | Lan truyền lỗi, phục hồi hoặc retry có giới hạn |
| Nguồn kết thúc trước khi đủ cặp `zip` | Còn token chờ không có đối tác | Định nghĩa điều kiện hoàn tất và xử lý phần tử dư |
| Hai input đến cùng lúc | Một lượt bị xếp lịch hai lần | Đặt chỗ token và chuyển trạng thái nguyên tử |
| Giao hàng thông điệp lặp sau retry | Nút bị kích hoạt lại, ghi kết quả trùng | Dedupe theo khóa/lượt, idempotency với tác dụng phụ |
| Worker đang chạy bị hủy | Token đã đặt chỗ không được giải phóng | Chính sách hủy và dọn tài nguyên, báo trạng thái cuối |

Trong xử lý phân tán, **thông điệp đến ít nhất một lần (*at-least-once*)** có thể bị giao lặp. Bộ đếm số cạnh hoặc kiểm tra `ready` không tự tạo ra ngữ nghĩa xử lý đúng một lần. Cần phân biệt **một lượt tính logic** với **một lần thử thực thi**, đồng thời thiết kế khóa chống trùng, checkpoint, transactional sink hoặc phương pháp tương ứng với mức đảm bảo cần đạt.

Một nguyên tắc quan trọng là **không ghép “đủ số lượng” thành “đúng ngữ nghĩa”**: hai token đúng số cổng nhưng sai khóa, sai phiên bản dữ liệu hoặc sai cửa sổ vẫn không phải bộ đầu vào hợp lệ.

## 11. Quan sát và kiểm thử quy tắc kích hoạt

Khi kiểm tra một pipeline, nên ghi được chuỗi sự kiện của từng lượt xử lý:

```text
12:00:00.001  receive tax         key=O-17 port=tax
12:00:00.001  waiting             key=O-17 missing=shipping
12:00:00.008  receive shipping    key=O-17 port=shipping
12:00:00.008  ready               key=O-17 rule=AND
12:00:00.009  running             key=O-17 worker=2
12:00:00.011  completed           key=O-17 total=117
```

Các trường hữu ích khi quan sát gồm `nodeId`, `key`, `inputPort`, `rule`, trạng thái trước/sau, độ dài hàng đợi, thời gian chờ token, thời gian chờ worker, thời gian xử lý, số lượt retry và nguyên nhân lỗi. Không nên log dữ liệu nhạy cảm nguyên văn chỉ để gỡ lỗi một nút.

Các tình huống kiểm thử nên có:

1. **Đến đủ, đến đảo thứ tự:** với `AND-join`, chạy đúng một lần dù token A đến trước hoặc B đến trước.
2. **Đến lệch khóa:** token của hai đơn hàng không bị ghép chung.
3. **Thiếu hoặc lỗi một nhánh:** hệ thống có kết thúc đúng theo timeout/chính sách lỗi.
4. **Token đến trùng:** không tạo lượt hoặc tác dụng phụ trùng ngoài hợp đồng.
5. **Hai sự kiện đến đồng thời:** không tạo hai lượt từ cùng một bộ token.
6. **Hạ nguồn chậm:** độ dài hàng đợi và số tác vụ in-flight được kiểm soát.
7. **Nhánh điều kiện không chọn:** nút hợp lưu không chờ một token vốn không được phát.

Kiểm tra **tính an toàn (safety)**: không kích hoạt khi thiếu dữ liệu, không dùng sai khóa và không tiêu thụ token sai số lần. Đồng thời kiểm tra **khả năng tiến triển (liveness)**: nếu dữ liệu và tài nguyên đáp ứng hợp đồng thì lượt xử lý cuối cùng có thể hoàn tất hoặc kết thúc bằng lỗi xác định, thay vì treo vô thời hạn.

## 12. Bài tập tự thực hành

**Bài 1 — Xác định thời điểm ready.** Nút `Charge` yêu cầu `stockReserved(orderId)` và `paymentAuthorized(orderId)`. Token đến lần lượt: `stockReserved(A)` lúc `t1`, `paymentAuthorized(B)` lúc `t2`, `paymentAuthorized(A)` lúc `t3`, `stockReserved(B)` lúc `t4`. Hãy cho biết mỗi đơn hàng được phép kích hoạt từ thời điểm nào và vì sao không thể ghép hai token đầu tiên.

**Bài 2 — Chọn quy tắc.** Với mỗi tình huống, chọn `AND-join`, `merge`, `zip` hoặc `combineLatest`: (a) nhận cảnh báo độc lập từ hai cảm biến; (b) ghép byte đo thứ `n` của hai thiết bị đã đồng bộ lượt; (c) cập nhật UI mỗi khi nhiệt độ hoặc độ ẩm đổi sau khi cả hai đã có giá trị; (d) đợi đủ ảnh mặt trước và mặt sau của cùng chứng từ trước khi xử lý.

**Bài 3 — Phát hiện lỗi thiết kế.** Một nút nhận sự kiện từ hai nguồn và giảm `remainingInputs` cho mỗi thông điệp. Nguồn A gửi trùng hai lần trong khi nguồn B chưa gửi; bộ đếm về 0 và nút chạy. Hãy giải thích lỗi và đề xuất cách sửa. Nếu cùng nút được dùng cho stream liên tục thì còn cần bổ sung gì?

**Bài 4 — Liên hệ Java.** Trong `CompletableFuture`, giải thích tại sao `allOf(A,B)` và `anyOf(A,B)` có điều kiện hoàn tất khác nhau; điều gì xảy ra nếu A thất bại trước khi B thành công? Vì sao `anyOf` không tự động là “lấy kết quả thành công trước tiên”?

### Gợi ý đáp án

- **Bài 1:** `Charge(A)` ready tại `t3`, `Charge(B)` ready tại `t4`. Hai token `stockReserved(A)` và `paymentAuthorized(B)` sai `orderId` nên không tạo thành một bộ hợp lệ.
- **Bài 2:** (a) `merge`; (b) `zip` khi nhà sản xuất đảm bảo đồng bộ thứ tự; (c) `combineLatest`; (d) `AND-join` theo khóa chứng từ.
- **Bài 3:** Bộ đếm giảm theo **số thông điệp** thay vì **số cổng bắt buộc đã có dữ liệu hợp lệ**. Phải ghi nhận trạng thái từng cổng/lượt, phát hiện trùng và chuyển ready nguyên tử; với stream cần hàng đợi theo khóa, tiêu thụ token theo lượt, chính sách hoàn tất và backpressure.
- **Bài 4:** `allOf(A,B)` đợi mọi future hoàn tất và chỉ hoàn tất bình thường khi tất cả thành công; `anyOf(A,B)` hoàn tất theo future đầu tiên hoàn tất, kể cả thất bại. Nếu A thất bại trước, `anyOf` có thể hoàn tất lỗi ngay dù B thành công sau; muốn chọn kết quả thành công cần toán tử/chính sách phù hợp thay vì mặc định `anyOf`.

## 13. Tổng kết

**Điều kiện sẵn sàng** mô tả liệu một nút đã có đúng bộ đầu vào để thực hiện **một lượt tính logic** hay chưa. **Quy tắc kích hoạt** xác định cách chọn và tiêu thụ token: đợi tất cả, nhận bất kỳ, ghép theo lượt, dùng giá trị mới nhất, kiểm tra guard hoặc đợi cửa sổ đóng. Sau khi đủ điều kiện, scheduler vẫn cần tài nguyên và cơ chế đặt chỗ để thực thi an toàn.

Trong **DATAFLOW_PROGRAMMING**, tách rõ `ready → scheduled → running → completed` giúp xây dựng pipeline đúng với quan hệ phụ thuộc, hiểu các phép kết hợp `CompletableFuture`, kiểm soát demand của Reactive Streams và xử lý các vấn đề thực tế như token lệch khóa, backpressure, lỗi và retry trong hệ thống phân tán.
