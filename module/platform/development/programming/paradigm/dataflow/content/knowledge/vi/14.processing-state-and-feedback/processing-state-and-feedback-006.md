# Mô hình hóa vòng lặp bằng dữ liệu phản hồi

Trong một đồ thị dataflow, mỗi nút thực hiện một phép biến đổi và mỗi cạnh chuyển token từ nút này sang nút khác. Nhiều pipeline có dạng DAG: dữ liệu đi từ đầu vào tới đầu ra mà không quay lại nút trước. Nhưng nhiều bài toán cần **lặp lại phép tính dựa trên kết quả vừa tạo ra**: cập nhật trạng thái, tinh chỉnh một ước lượng, xử lý đến khi hội tụ hoặc tiếp tục cho tới khi nhận điều kiện dừng.

Ta có thể mô hình hóa vòng lặp bằng một **cạnh phản hồi (feedback edge)** đưa token đầu ra của một vòng tính toán trở lại đầu vào của vòng tiếp theo. Token trên cạnh này thường mang trạng thái hiện tại, số vòng lặp và thông tin điều khiển như `continue` hoặc `done`. Cách biểu diễn này làm rõ dữ liệu nào được dùng ở vòng sau, điều kiện nào cho phép lặp tiếp và khi nào kết quả được phát ra.

Ví dụ, thuật toán tìm căn bậc hai có thể bắt đầu bằng một ước lượng `x0`, tính ước lượng mới `x1`, rồi dùng `x1` làm đầu vào cho vòng kế tiếp. Vòng lặp không cần một biến mutable bị nhiều nút cùng sửa; trạng thái được chuyển thành token qua cạnh feedback. Đây là cách nhìn phù hợp với mô hình dataflow và giúp phân tích thứ tự, tính xác định, deadlock và tài nguyên.

Bài này thuộc chương **Trạng thái và phản hồi** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu cấu trúc feedback loop, initial token/delay, recurrence, điều kiện kết thúc và hội tụ, hiện thực bằng Java, cùng các lưu ý khi dùng KPN, SDF, `CompletableFuture` và Reactive Streams.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Biểu diễn một vòng lặp bằng feedback edge và token trạng thái trong đồ thị dataflow.
2. Phân biệt trạng thái ban đầu, trạng thái ở vòng hiện tại và kết quả cuối cùng.
3. Giải thích vì sao chu trình cần initial token/delay để có thể khởi động trong nhiều mô hình dataflow.
4. Viết recurrence và xác định điều kiện tiếp tục, điều kiện hội tụ, giới hạn số vòng lặp.
5. Phân biệt vòng lặp hữu hạn, vòng lặp hội tụ và stream feedback chạy liên tục.
6. Nhận diện deadlock, vòng phản hồi không ổn định, feedback không giới hạn và tranh chấp trạng thái.
7. Hiện thực một vòng lặp xác định bằng Java và chọn cách điều phối phù hợp cho xử lý bất đồng bộ.

## 1. Từ vòng lặp điều khiển sang vòng lặp dữ liệu

Trong cách viết tuần tự, vòng lặp thường được biểu diễn bằng biến thay đổi qua mỗi lần chạy:

```java
while (!done) {
    state = update(state, input);
    done = shouldStop(state);
}
```

Trong dataflow, có thể mô tả cùng hành vi bằng đồ thị: một actor nhận token trạng thái, tính trạng thái kế tiếp và gửi token đó trở lại đầu vào của actor ở vòng tiếp theo. Một nhánh quyết định token tiếp tục quay lại hay đi ra output cuối.

```mermaid
flowchart LR
    I["Input / tham số"] --> C["Compute next state"]
    D["Initial state token"] --> C
    C --> Q{"Continue?"}
    Q -->|"Yes: state token"| F["Feedback edge / delay"]
    F --> C
    Q -->|"No: final state"| O["Output"]
```

Cạnh feedback là một phần của đồ thị dữ liệu. Nó biểu diễn rằng kết quả của vòng trước trở thành dữ liệu đầu vào của vòng sau. Nút `Continue?` kiểm tra điều kiện dừng; token chỉ quay lại khi vòng lặp cần tiếp tục.

### Feedback edge mang dữ liệu gì?

Một token phản hồi nên mang đủ thông tin để lần chạy tiếp theo xác định được. Một cấu trúc tổng quát có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `state` | Trạng thái hiện tại của thuật toán hoặc thực thể. |
| `iteration` | Số vòng đã thực hiện, dùng cho giới hạn và quan sát. |
| `inputId` / `correlationId` | Liên kết trạng thái với yêu cầu hoặc luồng dữ liệu gốc. |
| `status` | `CONTINUE`, `CONVERGED`, `FAILED` hoặc trạng thái điều khiển đã định nghĩa. |
| `metrics` | Sai số, thay đổi trạng thái hoặc thông tin chẩn đoán cần thiết. |

Không phải bài toán nào cũng cần tất cả trường. Điều quan trọng là token phải mô tả trạng thái đủ rõ, không phụ thuộc vào một biến global bị sửa ngầm ở nơi khác.

### Trạng thái là dữ liệu, không phải side effect ẩn

Nếu actor A cập nhật một biến dùng chung rồi actor B đọc biến đó, thứ tự chạy và đồng bộ có thể ảnh hưởng kết quả. Khi trạng thái được phát thành token bất biến, cạnh feedback thể hiện rõ phiên bản nào đang được xử lý. Cách này giúp:

- Theo dõi trạng thái qua từng vòng lặp.
- Replay một vòng tính toán từ token đầu vào đã lưu.
- Kiểm thử hàm chuyển trạng thái độc lập.
- Tránh nhiều actor ghi đồng thời vào cùng một object.
- Gắn version/iteration để phát hiện kết quả cũ hoặc token trùng.

## 2. Initial token và delay trên chu trình

Một feedback loop có chu trình dữ liệu. Nếu mọi actor trong chu trình đều bắt đầu bằng cách đọc token từ đầu vào feedback, nhưng cạnh đó ban đầu rỗng, không actor nào có thể chạy để tạo token đầu tiên. Vì vậy, nhiều mô hình dataflow cần **initial token** hoặc **delay** trên ít nhất một cạnh để khởi động chu trình.

```mermaid
flowchart LR
    A["Actor A"] -->|"next state"| B["Actor B"]
    B -->|"feedback"| D["Delay: initial token s0"]
    D --> A
```

`Delay` không phải phép tính mới; nó cung cấp trạng thái đã tồn tại từ trước để chu trình có thể bắt đầu. Sau khi `A` và `B` xử lý token ban đầu, chúng tạo token kế tiếp cho vòng tiếp theo.

### Không có initial token: chu trình có thể bị deadlock

Giả sử actor `A` phải đọc `B→A` trước khi ghi `A→B`, và actor `B` cũng phải đọc `A→B` trước khi ghi `B→A`. Nếu cả hai cạnh đều rỗng, cả hai actor chờ đọc; không ai tới được thao tác ghi. Đây là deadlock do chu trình không có token khởi tạo.

### Có initial token: chu trình có thể tiến triển

Nếu `B→A` có token `s0`, `A` có thể chạy trước, tạo token mới cho `B`; sau đó `B` tạo token phản hồi tiếp theo. Token khởi tạo phá vỡ vòng chờ ban đầu.

Tuy nhiên, initial token **không tự bảo đảm** mọi vòng lặp đều kết thúc hoặc tiến triển mãi. Actor có thể phát token không hợp lệ, không bao giờ phát token tiếp theo, hoặc điều kiện điều khiển có thể chặn nhánh feedback. Cần phân tích logic và chính sách lỗi của từng actor.

### Initial token trong KPN và SDF

- Trong **Kahn Process Networks (KPN)**, đọc trên channel rỗng sẽ chặn, còn ghi không chặn trong mô hình channel không giới hạn. Một token ban đầu trên chu trình có thể cho phép process đầu tiên đi qua lệnh đọc và bắt đầu tính toán.
- Trong **Synchronous Dataflow (SDF)**, delay/initial token trên cạnh feedback ảnh hưởng khả năng firing và lịch chu kỳ. Phải tính cả token ban đầu trong phương trình occupancy và lịch admissible.
- Trong hiện thực bằng queue hữu hạn, token ban đầu vẫn cần capacity; ngoài ra, `write` có thể chặn khi queue đầy. Khi đó cần phân tích thêm deadlock do capacity và thứ tự đọc/ghi.

Initial token là dữ liệu trạng thái ban đầu của chu trình. Không nên nhầm nó với một giá trị mặc định tùy tiện: nó phải có ý nghĩa theo bài toán, ví dụ trạng thái bộ lọc ban đầu, ước lượng đầu tiên hoặc phiên bản state được khôi phục từ checkpoint. Với đồ thị nhiều đầu vào, vị trí và số lượng initial token phải đủ để ít nhất một firing đầu tiên có đủ token trên mọi cổng cần đọc; thêm một token vào một cạnh bất kỳ chưa chắc đã làm toàn chu trình sẵn sàng.

## 3. Mô tả vòng lặp bằng recurrence

Một vòng lặp có thể được mô tả bằng trạng thái `s_n` ở vòng `n` và hàm chuyển trạng thái `F`:

```text
s_(n+1) = F(s_n, input)
```

Trong đó:

- `s_n` là token trạng thái đi vào lần lặp thứ `n`.
- `input` là tham số hoặc dữ liệu đầu vào giữ nguyên trong quá trình lặp.
- `F` là phép biến đổi xác định tạo trạng thái tiếp theo.
- `s_(n+1)` được phát trên cạnh feedback hoặc chuyển sang output cuối nếu đã đạt điều kiện dừng.

Một recurrence tường minh giúp tách **logic tính toán** khỏi **logic điều phối**. `F` trả trạng thái kế tiếp; một actor điều khiển quyết định token đó tiếp tục quay lại hay kết thúc.

### Ví dụ: lặp tìm căn bậc hai

Muốn tính căn bậc hai của số dương `a`, có thể dùng phép lặp Newton:

```text
x_(n+1) = 0.5 * (x_n + a / x_n)
```

Bắt đầu từ một ước lượng `x_0 > 0`. Mỗi vòng tạo ước lượng mới từ trạng thái trước. Khi sai số giữa `x_(n+1)` và `x_n` đủ nhỏ, hoặc đã đạt số vòng tối đa, ta chốt kết quả.

```mermaid
flowchart TD
    S["Initial token: x0, a, iteration=0"] --> N["Newton update F(x, a)"]
    N --> E["Compute delta = |xNext - x|"]
    E --> G{"delta <= tolerance?"}
    G -->|"No, iteration < max"| F["Feedback token: xNext"]
    F --> N
    G -->|"Yes"| O["Emit converged result"]
    G -->|"Max reached"| M["Emit limit result / non-converged"]
```

Vòng lặp có hai điều kiện dừng độc lập: hội tụ theo sai số và giới hạn tài nguyên theo số vòng. Nếu chỉ có điều kiện sai số, một input khó hoặc lỗi số học có thể khiến vòng lặp chạy mãi. Nếu chỉ có giới hạn số vòng, thuật toán luôn dừng nhưng chưa chắc đã đạt độ chính xác yêu cầu.

### State token nên bất biến

Thay vì sửa `x` trong object dùng chung, mỗi firing tạo một state mới:

```text
IterationState(
    input = a,
    estimate = xNext,
    iteration = n + 1,
    delta = abs(xNext - x),
    status = CONTINUE | CONVERGED | LIMIT_REACHED
)
```

Token mới là kết quả của một firing; cạnh feedback chuyển nó tới firing kế tiếp. Nếu cần giữ lịch sử, có thể phát một event chẩn đoán riêng thay vì giữ toàn bộ lịch sử trong mỗi state token.

## 4. Điều kiện kết thúc, hội tụ và giới hạn vòng lặp

Một vòng feedback cần có quy tắc quyết định khi nào tiếp tục và khi nào kết thúc. Một số loại điều kiện thường gặp:

| Điều kiện | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Predicate trên state** | `error <= epsilon` | Kết thúc khi trạng thái đạt tiêu chí chất lượng. |
| **Số vòng tối đa** | `iteration >= maxIterations` | Bảo vệ tài nguyên và bảo đảm có giới hạn vận hành. |
| **Không còn thay đổi** | `newState.equals(oldState)` | Kết thúc khi đạt điểm bất động hoặc không có cập nhật. |
| **Tín hiệu điều khiển** | Token `STOP` | Một thành phần bên ngoài yêu cầu dừng theo giao thức. |
| **Deadline/timeout** | Đã hết ngân sách thời gian | Dừng theo giới hạn thời gian, cần phân biệt timeout với hội tụ. |
| **Input kết thúc** | Nhận EOS từ nguồn | Không còn dữ liệu mới cần đưa qua vòng lặp. |

Không nên gộp mọi trường hợp thành một trạng thái `done=true`. Kết quả **CONVERGED**, **MAX_ITERATIONS**, **CANCELLED**, **TIMED_OUT** và **FAILED** có ý nghĩa khác nhau. Consumer cần biết thuật toán dừng vì đã đạt mục tiêu hay vì hết ngân sách.

### Sai số tuyệt đối và sai số tương đối

Với một đại lượng số, có thể dùng sai số tuyệt đối:

```text
absoluteError = abs(next - current)
```

Hoặc sai số tương đối khi độ lớn giá trị thay đổi đáng kể:

```text
relativeError = abs(next - current) / max(abs(next), scaleFloor)
```

`scaleFloor` tránh chia cho số quá nhỏ hoặc bằng 0. Ngưỡng `epsilon` cần phù hợp đơn vị, độ chính xác và điều kiện số học của bài toán. Không dùng một hằng số tolerance tùy tiện cho mọi miền giá trị.

### Hội tụ không được bảo đảm chỉ vì có vòng lặp

Một recurrence có thể hội tụ, dao động, phân kỳ hoặc rơi vào chu kỳ. Ví dụ:

- `x_(n+1) = 0.5 * (x_n + a/x_n)` với `a > 0` và `x_0 > 0` là phương pháp Newton cho căn bậc hai, với các điều kiện số học phù hợp sẽ hội tụ về căn bậc hai.
- `x_(n+1) = 2*x_n` với `x_0 != 0` có độ lớn tăng dần và phân kỳ.
- `x_(n+1) = -x_n` có thể dao động giữa hai giá trị và không hội tụ, trừ trường hợp `x_0 = 0`.

Do đó, cần có phân tích toán học hoặc kiểm thử miền đầu vào cho hàm `F`. `maxIterations` là hàng rào vận hành, không phải bằng chứng thuật toán hội tụ.

### Điểm bất động

Một trạng thái `s*` là điểm bất động nếu:

```text
F(s*, input) = s*
```

Nếu mục tiêu là tìm điểm bất động, điều kiện dừng có thể so sánh `F(s_n)` với `s_n`. Trong tính toán số, thường dùng sai số/tolerance thay vì đòi bằng tuyệt đối vì làm tròn floating point có thể khiến giá trị không bao giờ bằng nhau chính xác.

## 5. Ví dụ Java 17: state token quay lại qua feedback

Ví dụ sau hiện thực phương pháp Newton để tính căn bậc hai. `IterationState` là token bất biến; hàm `step()` nhận state hiện tại và tạo state kế tiếp. Hàm `run()` đóng vai trò scheduler: nó đưa state mới trở lại `step()` khi status còn `CONTINUE`, và phát kết quả khi trạng thái đã hội tụ hoặc chạm giới hạn.

```java
public class FeedbackLoopDemo {
    enum Status { CONTINUE, CONVERGED, MAX_ITERATIONS }

    record IterationState(
            double target,
            double estimate,
            int iteration,
            double delta,
            Status status) {}

    static IterationState step(IterationState current,
                               double tolerance,
                               int maxIterations) {
        double next = 0.5 * (current.estimate()
                + current.target() / current.estimate());
        double delta = Math.abs(next - current.estimate());
        int nextIteration = current.iteration() + 1;

        Status status;
        if (delta <= tolerance) {
            status = Status.CONVERGED;
        } else if (nextIteration >= maxIterations) {
            status = Status.MAX_ITERATIONS;
        } else {
            status = Status.CONTINUE;
        }

        return new IterationState(current.target(), next,
                nextIteration, delta, status);
    }

    static IterationState run(double target, double tolerance, int maxIterations) {
        if (!Double.isFinite(target) || target <= 0.0) {
            throw new IllegalArgumentException("target must be finite and > 0");
        }
        if (!(tolerance > 0.0) || !Double.isFinite(tolerance)) {
            throw new IllegalArgumentException("tolerance must be finite and > 0");
        }
        if (maxIterations <= 0) {
            throw new IllegalArgumentException("maxIterations must be > 0");
        }

        double initial = Math.max(1.0, target);
        IterationState state = new IterationState(
                target, initial, 0, Double.POSITIVE_INFINITY, Status.CONTINUE);

        while (state.status() == Status.CONTINUE) {
            state = step(state, tolerance, maxIterations);
        }
        return state;
    }

    public static void main(String[] args) {
        IterationState result = run(2.0, 1.0e-12, 100);
        System.out.printf("status=%s iterations=%d estimate=%.12f delta=%g%n",
                result.status(), result.iteration(),
                result.estimate(), result.delta());
    }
}
```

Kết quả kỳ vọng có status `CONVERGED` và ước lượng gần `1.414213562373`. Số vòng cụ thể phụ thuộc tolerance và phép tính floating point. Ví dụ dùng absolute tolerance cho mục tiêu `2.0`; với miền giá trị có độ lớn rất khác nhau, nên dùng tiêu chí scale-aware hoặc relative error để tránh ngưỡng tuyệt đối quá lỏng với giá trị nhỏ.

### Ánh xạ code vào đồ thị

| Thành phần Java | Vai trò trong đồ thị |
| --- | --- |
| `IterationState` | Token trạng thái đi trên cạnh feedback. |
| `step(current, ...)` | Actor tính trạng thái kế tiếp. |
| `status == CONTINUE` | Điều kiện định tuyến token về feedback. |
| `status == CONVERGED` | Nhánh output thành công. |
| `status == MAX_ITERATIONS` | Nhánh kết thúc do chạm giới hạn. |
| `while` trong `run()` | Scheduler tuần tự thực hiện vòng lặp của đồ thị. |

Ví dụ dùng vòng `while` để mô phỏng scheduler đơn giản. Trong một runtime dataflow, feedback có thể được triển khai bằng queue/channel hoặc operator lặp; ý nghĩa dữ liệu vẫn là state token được tạo ở vòng trước và tiêu thụ ở vòng kế tiếp.

### Vì sao không sửa state dùng chung?

`step()` là hàm thuần theo state và tham số: cùng input tạo cùng output. Mỗi lần chạy tạo một record mới. Nhờ vậy, ta có thể ghi log state theo `iteration`, replay từ một state bất kỳ và chạy kiểm thử mà không cần lock quanh biến `estimate` dùng chung. Nếu state chứa collection, cần dùng collection bất biến hoặc sao chép/ownership rõ ràng để tránh mutation lọt qua token.

## 6. Vòng lặp có trạng thái và vòng lặp trên sự kiện liên tục

Không phải mọi feedback loop đều là thuật toán lặp đến hội tụ. Có thể phân biệt ba dạng phổ biến:

| Dạng vòng lặp | Token phản hồi | Điều kiện kết thúc | Ví dụ |
| --- | --- | --- | --- |
| **Bounded iteration** | State và số vòng | Đủ N vòng hoặc đạt predicate | Tinh chỉnh kết quả tối đa 20 lần. |
| **Convergence loop** | Ước lượng, sai số và trạng thái hội tụ | Sai số dưới tolerance hoặc hết ngân sách | Newton, iterative solver, tối ưu hóa. |
| **Continuous feedback** | State/event mới nhất | Có tín hiệu dừng, hủy hoặc kết thúc hệ thống | Bộ điều khiển, theo dõi trạng thái thiết bị. |

### Bounded iteration

Vòng lặp chạy đúng N lần có thể mang `iteration` trong token và tăng sau mỗi firing. Khi `iteration == N`, token đi ra output. Cần xác định N là số lần update hay số lần kiểm tra; nhầm lẫn off-by-one có thể khiến thuật toán chạy thừa hoặc thiếu một vòng.

### Convergence loop

Vòng lặp hội tụ thường so sánh trạng thái mới với trạng thái cũ hoặc kiểm tra residual/error. Một token có thể mang cả `estimate`, `error`, `iteration` và `status`. Nên phát snapshot tiến độ nếu consumer cần quan sát, nhưng đánh dấu rõ snapshot đó là provisional hay final.

### Continuous feedback

Với bộ điều khiển thiết bị, mỗi sự kiện cảm biến có thể cập nhật state rồi tạo lệnh phản hồi. Vòng lặp có thể hoạt động liên tục cho tới khi thiết bị dừng. Khi đó cần quy định:

- Chu kỳ hoặc điều kiện kích hoạt cập nhật.
- Thứ tự xử lý event time và cách xử lý event đến muộn.
- Giới hạn tốc độ phát lệnh và backpressure.
- Hành vi khi mất sensor, timeout hoặc actuator lỗi.
- Cách dừng an toàn và trạng thái cuối cùng.

Không nên dùng một vòng lặp feedback không giới hạn mà không có quan sát, giới hạn tài nguyên hoặc cơ chế dừng vận hành.

## 7. Feedback bất đồng bộ với `CompletableFuture`

`CompletableFuture<T>` biểu diễn một kết quả sẽ hoàn tất một lần. Một future không phải channel chứa nhiều token, và dependency graph của các future thường được xây dựng như DAG. Nếu cần lặp, ta phải tạo **stage kế tiếp từ kết quả stage hiện tại** thay vì tạo hai future chờ lẫn nhau.

Mẫu điều phối có thể mô tả như sau:

```text
iterate(state):
    next = async(step(state))
    if next.status == CONTINUE:
        return compose(iterate(next))
    else:
        return completedFuture(next)
```

Trong Java, có thể dùng `thenCompose` để nối stage kế tiếp mà không block worker:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class AsyncFeedbackLoop {
    static CompletableFuture<FeedbackLoopDemo.IterationState> iterate(
            FeedbackLoopDemo.IterationState state,
            double tolerance,
            int maxIterations,
            Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> FeedbackLoopDemo.step(state, tolerance, maxIterations),
                executor)
            .thenCompose(next -> {
                if (next.status() == FeedbackLoopDemo.Status.CONTINUE) {
                    return iterate(next, tolerance, maxIterations, executor);
                }
                return CompletableFuture.completedFuture(next);
            });
    }
}
```

Đoạn mã này dùng các kiểu `FeedbackLoopDemo` ở ví dụ trước. Mỗi stage tính một bước trên executor; nếu còn tiếp tục, `thenCompose` trả về future của vòng sau. Callback không gọi `join()` để chờ vòng kế tiếp, nên worker có thể quay lại pool thay vì bị giữ trong trạng thái chờ.

### Giới hạn và lưu ý

- **Bắt buộc có điều kiện dừng hoặc ngân sách:** nếu `step()` luôn trả `CONTINUE`, chuỗi future sẽ tiếp tục tạo stage mới.
- **Executor phải có capacity:** mỗi iteration là một tác vụ; giới hạn số feedback loop chạy đồng thời và số tác vụ đang in-flight.
- **Không block trong callback:** gọi `join()`/`get()` để đợi chính dependency kế tiếp có thể làm cạn pool.
- **Lỗi được truyền qua future:** exception trong `step()` làm future kết quả hoàn tất lỗi; cần xử lý `exceptionally`, `handle` hoặc `whenComplete` theo hợp đồng.
- **Cancellation cần được truyền rõ:** hủy future ngoài không nhất thiết dừng tác vụ đã chạy; tác vụ nên kiểm tra cancellation/interruption hoặc nhận token hủy.
- **Không tạo future cycle:** hai future phụ thuộc vòng tròn và chờ nhau sẽ không tạo ra một feedback loop có tiến triển; chúng chỉ có thể chờ nhau mãi.

`thenCompose` thích hợp cho một chuỗi bước bất đồng bộ có quan hệ tuần tự. Nếu mỗi vòng xử lý một phần tử của stream liên tục, Reactive Streams hoặc một stream processor thường phù hợp hơn việc tạo một future mới thủ công cho từng token.

## 8. Feedback trong Reactive Streams và pipeline liên tục

Trong Reactive Streams, feedback thường được hiện thực bằng một publisher/processor phát kết quả trở lại một nhánh đầu vào, hoặc bằng operator lặp do thư viện cung cấp. API cụ thể khác nhau giữa Reactor, RxJava, Akka Streams và Java Flow; không có một operator chuẩn chung mang tên `feedback` với cùng semantics ở mọi thư viện.

Một cấu trúc logic có thể là:

```mermaid
flowchart LR
    I["Input events"] --> P["State processor"]
    S["Initial state"] --> P
    P --> D{"Continue?"}
    D -->|"Yes"| F["Feedback publisher / bounded queue"]
    F --> P
    D -->|"No"| O["Final output"]
```

### Demand và feedback

Nếu processor phát token phản hồi nhanh hơn downstream tiêu thụ, queue feedback có thể tăng. Cần xác định:

- Feedback publisher có tuân thủ demand hay tự đẩy token?
- Queue có bounded capacity không; khi đầy thì wait, drop hay error?
- Có giới hạn số iteration hoặc tốc độ phát không?
- Cancellation từ subscriber có dừng vòng feedback và giải phóng state không?
- Một token có thể được xử lý lại do retry/replay không; cần idempotency/version nào?

Một vòng feedback tự cấp dữ liệu cho chính nó có thể tạo ra vô hạn token ngay cả khi không có input mới. Vì vậy, backpressure chỉ điều tiết tốc độ; nó không tự tạo điều kiện kết thúc. Cần predicate dừng, cancellation hoặc một giao thức đóng rõ ràng.

### Feedback theo key

Trong hệ thống nhiều thực thể, state phải được tách theo key. Ví dụ mỗi `deviceId` có state riêng; token feedback của thiết bị A không được cập nhật state thiết bị B. Có thể dùng keyed state store hoặc partition theo key, kèm version/sequence number để phát hiện event đến trễ và cập nhật sai thứ tự.

Nếu một key nhận nhiều event đồng thời, cần chính sách serialization, optimistic version check hoặc merge xác định. Nếu không, hai bản cập nhật cùng đọc version cũ rồi ghi state mới có thể làm mất một cập nhật.

## 9. Trạng thái, thứ tự và tính xác định

Để vòng feedback có thể suy luận và replay, cần xác định rõ quan hệ giữa state token và input event.

### Một state token cho mỗi vòng

Trong một vòng lặp tuần tự, state `s_n` được tiêu thụ đúng một lần để tạo `s_(n+1)`. Nếu token bị xử lý hai lần do retry, kết quả có thể bị nhân đôi hoặc iteration tăng sai. Nếu token bị mất, vòng lặp có thể dừng sớm hoặc không bao giờ đạt điều kiện dừng.

Nên mang `iteration` hoặc `version` trong token và định nghĩa:

- Token nào là phiên bản mới hơn?
- Có chấp nhận xử lý lặp cùng version không?
- Nếu nhận version cũ sau version mới, bỏ, lưu cách ly hay merge?
- Khi checkpoint/replay, bắt đầu từ state nào và input nào đã được áp dụng?

### Tính xác định của hàm chuyển trạng thái

Nếu `F(state, input)` là hàm xác định và input được xử lý theo thứ tự quy định, cùng state ban đầu và cùng chuỗi input sẽ tạo cùng chuỗi state tiếp theo. Nếu `F` đọc đồng hồ, sinh số ngẫu nhiên hoặc truy vấn trạng thái ngoài thay đổi, các giá trị đó cần được đưa vào token input hoặc được kiểm soát để replay có cùng kết quả.

### Feedback và side effect

Không nên thực hiện side effect không idempotent bên trong vòng lặp mà không có cơ chế bảo vệ. Ví dụ, nếu mỗi iteration trừ tồn kho hoặc gửi thanh toán, retry một token có thể thực hiện side effect nhiều lần. Tách phần tính state thuần khỏi phần commit side effect; dùng transaction, idempotency key hoặc outbox tùy yêu cầu giao nhận.

## 10. Ổn định, dao động và kiểm soát feedback

Vòng feedback không chỉ cần kết thúc; với hệ thống điều khiển hoặc cập nhật trạng thái liên tục, nó còn phải ổn định theo mục tiêu. Một vòng phản hồi có thể khuếch đại sai số, dao động hoặc phản ứng quá chậm nếu độ trễ và mức cập nhật không được tính đến.

### Feedback dương và feedback âm

- **Positive feedback:** output làm tăng thêm nguyên nhân tạo ra output tương tự. Nó có thể khuếch đại tín hiệu hoặc sai lệch; nếu không có giới hạn, giá trị có thể tăng rất nhanh.
- **Negative feedback:** output chống lại sai lệch đầu vào, thường giúp hệ thống tiến về một giá trị mục tiêu. Tuy nhiên, độ trễ, gain quá lớn hoặc lấy mẫu không phù hợp vẫn có thể gây dao động.

Ví dụ điều khiển nhiệt độ: nếu nhiệt độ thấp hơn setpoint, bộ điều khiển tăng công suất gia nhiệt; khi nhiệt độ gần mục tiêu, công suất giảm. State feedback có thể gồm nhiệt độ đo, setpoint, sai số, công suất hiện tại và timestamp. Việc cập nhật cần xét độ trễ cảm biến và giới hạn actuator.

### Giới hạn tốc độ và biên độ

Với feedback liên tục, nên xác định:

- **Rate limit:** số lần cập nhật hoặc lệnh tối đa trong một đơn vị thời gian.
- **Value bounds:** miền giá trị state/command hợp lệ.
- **Deadband/hysteresis:** vùng sai số mà hệ thống không cần phản ứng liên tục, tránh bật/tắt quá nhanh.
- **Slew rate:** tốc độ thay đổi tối đa của lệnh điều khiển.
- **Watchdog/deadline:** hành vi an toàn nếu không nhận được feedback đúng hạn.

Các giới hạn này là một phần của hợp đồng điều khiển. Chúng không thay thế phân tích ổn định của hệ thống, nhưng giúp ngăn token bất thường tạo ra lệnh vượt miền hoặc vòng lặp phát quá dày.

## 11. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chu trình không có initial token | Các actor có thể cùng chờ đọc và không ai khởi động được | Cung cấp state ban đầu có ý nghĩa hoặc thiết kế lại thứ tự khởi động. |
| Không có điều kiện dừng | Vòng lặp tạo token mãi, tiêu thụ CPU/tài nguyên | Predicate dừng, max iterations, cancellation hoặc shutdown protocol. |
| Chỉ có max iterations nhưng không báo trạng thái | Consumer không biết thuật toán đã hội tụ hay chỉ hết ngân sách | Phân biệt `CONVERGED` và `MAX_ITERATIONS`. |
| Dùng biến mutable dùng chung làm feedback ẩn | Race condition và khó replay | Phát state token bất biến có version/iteration. |
| Xử lý token lặp mà không idempotency | State hoặc side effect bị áp dụng hai lần | Sequence/version check, deduplication và idempotency key. |
| Feedback nhanh hơn consumer | Queue tăng, memory pressure và latency tăng | Backpressure, bounded queue, rate limit hoặc coalescing theo semantics. |
| Future chờ lẫn nhau theo chu trình | Future không hoàn tất, worker có thể bị giữ | Tạo stage kế tiếp bằng composition; không tạo dependency cycle. |
| Coi mọi vòng lặp là hội tụ | Thuật toán có thể phân kỳ hoặc dao động | Phân tích `F`, kiểm tra residual và đặt giới hạn vận hành. |
| Dừng do timeout nhưng báo thành công | Consumer sử dụng kết quả chưa đạt chất lượng | Trả trạng thái dừng riêng và metadata nguyên nhân. |

## 12. Quy trình thiết kế một feedback loop

Có thể dùng quy trình sau khi đưa vòng lặp vào đồ thị:

1. **Xác định state:** token nào phải đi từ vòng trước sang vòng sau; trường nào bất biến và trường nào thay đổi?
2. **Viết recurrence:** định nghĩa rõ `s_(n+1) = F(s_n, input)` và bảo đảm `F` có hành vi xác định theo hợp đồng.
3. **Cấp initial token:** xác định trạng thái ban đầu, cách khởi tạo hoặc khôi phục từ checkpoint.
4. **Xác định predicate:** điều kiện tiếp tục, hội tụ, lỗi và dừng vận hành.
5. **Đặt giới hạn:** max iterations, deadline, rate limit, queue capacity và memory budget.
6. **Định nghĩa semantics lỗi:** retry, duplicate, cancellation, timeout và side effect.
7. **Chọn runtime:** vòng tuần tự, KPN/SDF, `CompletableFuture` composition hay stream processor có feedback.
8. **Quan sát vòng lặp:** iteration count, state version, residual/error, queue depth và lý do kết thúc.

### Hợp đồng đầu ra của một vòng lặp

Một output hữu ích có thể mang:

```text
LoopResult(
    correlationId,
    finalState,
    iterations,
    finalError,
    status,
    startedAt,
    completedAt
)
```

`status` phải phân biệt ít nhất thành công do hội tụ, kết thúc theo giới hạn, hủy, timeout và lỗi. Với vòng lặp liên tục không có final state, output có thể là chuỗi snapshot/event kèm version thay vì một `LoopResult` duy nhất.

## 13. Kiểm thử và quan sát

### Các ca kiểm thử cần có

- Initial token hợp lệ: vòng đầu tiên có thể chạy và tạo state kế tiếp.
- Không có initial token: xác minh hệ thống phát hiện chờ/deadlock theo thiết kế thay vì treo không quan sát được.
- Hội tụ ngay ở vòng đầu hoặc đạt ngưỡng sau nhiều vòng.
- Không hội tụ trước `maxIterations`: kết quả phải là `MAX_ITERATIONS`, không phải `CONVERGED`.
- Input ở biên: 0, giá trị rất nhỏ/lớn, `NaN`, infinity hoặc state ngoài miền hợp lệ.
- Duplicate feedback token: version/idempotency ngăn cập nhật lặp ngoài ý muốn.
- Token đến sai thứ tự: chính sách stale-version được thực thi.
- Cancellation/timeout: vòng lặp dừng nhận việc mới và giải phóng tài nguyên.
- Consumer chậm: queue feedback không tăng ngoài ngân sách.
- Lỗi trong một iteration: trạng thái lỗi được phát hoặc lưu theo hợp đồng.

### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `feedback_iterations_total{loop}` | Tổng số iteration đã chạy. |
| `feedback_iteration_duration_seconds{loop}` | Thời gian mỗi vòng. |
| `feedback_residual{loop}` | Sai số/residual hiện tại hoặc cuối cùng. |
| `feedback_queue_depth{edge}` | Số token đang chờ trên feedback edge. |
| `feedback_termination_total{loop,reason}` | Số lần dừng theo hội tụ, giới hạn, hủy, timeout hoặc lỗi. |
| `feedback_stale_tokens_total{loop}` | Token cũ bị từ chối theo version. |
| `feedback_in_flight{loop}` | Số vòng/tác vụ đang được xử lý đồng thời. |

Không đưa `correlationId`, `deviceId` hoặc state payload vào label metrics vì cardinality có thể tăng theo từng thực thể. Dùng tên loop và nhóm nguyên nhân hữu hạn; chi tiết từng vòng nên nằm trong log/trace có kiểm soát.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao feedback loop thường cần initial token trên ít nhất một cạnh của chu trình?

**Đáp án:** Nếu mọi actor đều bắt đầu bằng đọc channel rỗng trước khi ghi, tất cả có thể cùng chờ và không ai tạo token đầu tiên. Initial token cung cấp state để một actor khởi động chu trình.

**Câu 2.** Với recurrence `s_(n+1) = F(s_n, input)`, token nào được gửi qua feedback edge?

**Đáp án:** State mới `s_(n+1)` cùng metadata cần thiết như iteration/version và trạng thái điều khiển. Vòng sau tiêu thụ token này làm state hiện tại.

**Câu 3.** Một thuật toán dừng vì đạt `maxIterations` nhưng sai số vẫn lớn hơn tolerance. Có thể báo `CONVERGED` không?

**Đáp án:** Không. Phải báo `MAX_ITERATIONS` hoặc trạng thái tương đương để phân biệt hết ngân sách với đạt tiêu chí hội tụ.

**Câu 4.** Một hàm chuyển trạng thái đọc đồng hồ hệ thống bên trong `F`. Cùng state và input có chắc tạo cùng state kế tiếp khi replay không?

**Đáp án:** Không. Thời gian là input ẩn có thể khác giữa các lần chạy. Nếu timestamp ảnh hưởng kết quả, hãy đưa nó thành token đầu vào hoặc ghi nhận giá trị đã dùng.

**Câu 5.** Vì sao không nên dùng `CompletableFuture` A chờ B và B chờ A để mô hình hóa feedback?

**Đáp án:** Hai future phụ thuộc vòng tròn không tạo ra một chuỗi stage tiến triển; chúng có thể chờ nhau mãi. Hãy tạo future kế tiếp từ kết quả hiện tại bằng composition và có điều kiện dừng.

**Câu 6.** Feedback publisher tự phát token mới liên tục và queue ngày càng tăng. `request(n)` hoặc backpressure có tự làm vòng lặp kết thúc không?

**Đáp án:** Không. Backpressure điều tiết tốc độ giao token; cần predicate dừng, cancellation hoặc shutdown protocol để kết thúc vòng lặp.

**Câu 7.** Một token state version 12 đến sau version 14. Nên xử lý thế nào?

**Đáp án:** Theo hợp đồng versioning, thường từ chối hoặc cách ly token stale để tránh ghi đè state mới. Chỉ merge nếu thuật toán có quy tắc hợp nhất xác định.

## Ghi nhớ

- **Feedback edge** đưa state/result của vòng trước trở lại input của vòng sau; state nên được biểu diễn thành token tường minh.
- **Initial token/delay** cung cấp dữ liệu khởi tạo cho chu trình; thiếu token có thể khiến các actor cùng chờ và deadlock.
- **Recurrence** mô tả phép chuyển `s_(n+1) = F(s_n, input)`; mỗi vòng tạo state mới thay vì sửa trạng thái dùng chung.
- **Điều kiện dừng** phải phân biệt hội tụ, đạt giới hạn, timeout, hủy và lỗi.
- **Có vòng lặp không đồng nghĩa có hội tụ.** Hàm chuyển trạng thái có thể hội tụ, phân kỳ hoặc dao động; cần phân tích và đặt ngân sách.
- **KPN/SDF** có quy tắc riêng về blocking read, initial token và lịch; bounded queue bổ sung rủi ro capacity/backpressure.
- `CompletableFuture` nên nối vòng kế tiếp bằng composition, không tạo future chờ nhau; Reactive Streams cần demand, queue limit và cancellation rõ ràng.
- **Version, idempotency, metrics và replay** giúp vòng feedback có thể quan sát và phục hồi an toàn.

Khi mô hình hóa một vòng lặp, hãy làm rõ **state nào quay lại, token khởi tạo đến từ đâu, điều kiện nào tiếp tục và điều kiện nào kết thúc**. Khi các quy tắc đó nằm ngay trong dữ liệu và hợp đồng của cạnh feedback, vòng lặp sẽ dễ suy luận, kiểm thử, replay và kiểm soát tài nguyên hơn.
