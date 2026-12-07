# Cạnh phản hồi, giá trị trễ và token khởi tạo

## Mục tiêu bài học

Trong **Dataflow Programming**, đồ thị thường mô tả quan hệ dữ liệu từ producer tới consumer. Một số thuật toán cần kết quả của lần xử lý trước để tính lần tiếp theo. Khi đó, đồ thị có thể chứa **cạnh phản hồi (feedback edge)** nối đầu ra của một phần xử lý quay lại đầu vào của chính nó hoặc một actor đứng trước.

Một chu trình phản hồi cần có ngữ nghĩa thời gian/trạng thái rõ ràng. **Giá trị trễ (delayed value)** lưu kết quả của một lần firing để dùng ở lần sau; **token khởi tạo (initial token)** cung cấp giá trị ban đầu trước khi chu trình có kết quả được tính lần đầu. Chúng giúp biểu diễn các thuật toán tích lũy, bộ lọc đệ quy, máy trạng thái và pipeline có vòng lặp.

Sau bài học, người học có thể:

- Nhận diện cạnh phản hồi và phân biệt nó với cạnh phụ thuộc thông thường trong DAG.
- Giải thích vai trò của delay element, initial value và initial token.
- Phân tích vì sao chu trình không có token khởi tạo có thể không firing được.
- Mô tả điều kiện firing theo token trong KPN/SDF.
- Tính ảnh hưởng của initial marking tới khả năng bắt đầu và occupancy của FIFO.
- Hiện thực một delay register và accumulator có trạng thái bằng Java.
- Thiết kế checkpoint, phục hồi và xử lý replay cho stateful feedback loop.

## 1. Cạnh phản hồi trong đồ thị dataflow

Trong đồ thị không có chu trình, dữ liệu thường đi theo một hướng từ source tới sink. Với bài toán có trạng thái, đầu ra của một bước có thể trở thành đầu vào của bước tiếp theo:

~~~mermaid
flowchart LR
    X["Input x[n]"] --> A["Compute"]
    A --> Y["Output y[n]"]
    Y --> D["Delay z⁻¹"]
    D --> A
~~~

Cạnh từ output quay lại input là **feedback edge**. Delay element trên cạnh đó giữ giá trị cũ để lần tính hiện tại không phụ thuộc tức thời vào chính output mà nó đang tạo.

Ví dụ bộ tích lũy:

\[
y[n] = y[n-1] + x[n]
\]

Để tính y[n], actor cần:

- Input mới x[n].
- Giá trị trước đó y[n−1], được giữ trong delay/state.

Kết quả y[n] vừa được phát ra sink, vừa được lưu lại làm giá trị trễ cho lần firing tiếp theo.

### Feedback edge khác cạnh DAG thông thường

| Cạnh | Ý nghĩa | Điều kiện dữ liệu |
|---|---|---|
| Dependency edge | Nút sau cần kết quả của nút trước trong cùng lần chạy | Predecessor phải hoàn tất hoặc cung cấp dữ liệu theo contract |
| Feedback edge có delay | Lần firing sau dùng kết quả đã lưu từ lần trước | Cần initial value/token để bắt đầu |
| Feedback edge không delay | Tạo phụ thuộc tức thời quay lại chính chu trình | Có thể tạo algebraic loop hoặc không có actor nào đủ dữ liệu để chạy |

Một graph có feedback không còn là DAG, vì vậy không thể dùng topological sort thông thường để tạo thứ tự cho tất cả nút. Scheduler cần hiểu token, delay và trạng thái hiện có để xác định actor nào được firing.

## 2. Delay element và ngữ nghĩa giá trị trễ

**Delay element** là một phần của mô hình tính toán, giữ một hoặc nhiều giá trị để cung cấp cho lần xử lý kế tiếp. Trong xử lý tín hiệu số, delay một mẫu thường được ký hiệu:

\[
z^{-1}
\]

Nếu đầu vào của delay ở lần n là v[n], đầu ra được cung cấp cho bước hiện tại là giá trị đã lưu từ bước trước:

\[
d[n] = v[n-1]
\]

Với delay một bước, cần một giá trị khởi tạo v[−1] để tính bước đầu tiên.

### Một delay và nhiều delay

| Delay | Ý nghĩa | Giá trị cần khởi tạo |
|---|---|---|
| 1 bước | Lưu một kết quả gần nhất | Một initial value |
| 2 bước | Lưu hai kết quả trước đó | Hai initial values |
| k bước | Giữ lịch sử k giá trị | k initial values hoặc chính sách khởi tạo tương đương |

Delay theo bước xử lý không nhất thiết là delay theo giây. Một token delay nghĩa là giá trị được dùng ở firing/iteration sau; nếu muốn chờ 500 ms theo đồng hồ, cần thêm timer hoặc time-based operator.

### Delay là semantics, không chỉ là queue

Queue có thể được dùng để triển khai delay, nhưng hai khái niệm không hoàn toàn giống nhau:

- Delay quy định giá trị nào thuộc bước hiện tại và giá trị nào chỉ được dùng ở bước sau.
- Queue chỉ lưu một chuỗi phần tử và có thể có nhiều chính sách đọc/ghi.
- Một queue rỗng không tự tạo ra initial value.
- Một queue có nhiều token chưa chắc tương đương delay k bước nếu không quy định thứ tự và thời điểm tiêu thụ.

Delay phải là một phần của contract dữ liệu để scheduler, checkpoint và replay cùng hiểu đúng.

## 3. Initial token: khởi động chu trình

Trong mô hình token-based như Kahn Process Networks hoặc Synchronous Dataflow, một cạnh có thể chứa token ngay từ đầu. Số token ban đầu trên cạnh được gọi là **initial marking**; từng giá trị token là initial data.

Ví dụ vòng phản hồi đơn giản:

~~~mermaid
flowchart LR
    A["Actor A"] -->|"output"| B["Actor B"]
    B -->|"feedback: initial token = 0"| A
~~~

Nếu A cần một token từ B trước khi firing và B cũng cần một token từ A trước khi firing, hai actor đều không thể bắt đầu khi cả hai cạnh rỗng. Một initial token trên feedback edge có thể cung cấp dữ liệu cho lần firing đầu tiên.

### Ví dụ trạng thái khởi đầu

~~~text
Feedback FIFO:
  ban đầu: [0]

Lần firing 1:
  actor đọc 0
  tính kết quả 5
  kết quả 5 được lưu cho lần sau

Lần firing 2:
  actor đọc 5
  tính kết quả tiếp theo
~~~

Initial token không phải một kết quả đã được tính từ input hiện tại. Nó là trạng thái ban đầu được định nghĩa bởi bài toán, ví dụ:

- 0 cho bộ tích lũy bắt đầu từ 0.
- 1 cho bộ nhân tích lũy bắt đầu từ 1.
- Hai giá trị 0 và 1 cho dãy Fibonacci.
- Giá trị đo gần nhất đã lưu bền vững cho một bộ điều khiển được phục hồi.

### Không phải chu trình nào cũng chỉ cần một token

Một token khởi tạo chỉ đủ nếu actor có thể firing với số lượng và kiểu token đó. Nếu actor cần 2 token đầu vào trong mỗi firing, một initial token có thể vẫn chưa đủ.

Điều kiện tổng quát:

~~~text
actor enabled khi:
  mọi input channel có đủ số token cần consume
  và mọi output channel có đủ capacity cho số token sẽ produce
~~~

Với graph SDF, phải xét production/consumption rate trên từng cổng và initial marking của từng cạnh. Một token trên mỗi chu trình là một trực giác hữu ích cho một số graph đơn giản, nhưng không phải chứng minh đủ cho mọi mạng đa tốc độ.

## 4. Ví dụ: bộ tích lũy có feedback

Ta cần tính tổng chạy của một luồng số:

\[
y[n] = y[n-1] + x[n], \qquad y[-1] = 0
\]

Đồ thị:

~~~mermaid
flowchart LR
    X["x[n]"] --> A["Adder"]
    D["Delay<br/>initial = 0"] --> A
    A --> Y["y[n]"]
    A --> D
~~~

Với input:

~~~text
x = [3, 2, -1, 4]
~~~

Ta có:

| Lần n | Input x[n] | Initial/previous y[n−1] | Output y[n] |
|---:|---:|---:|---:|
| 0 | 3 | 0 | 3 |
| 1 | 2 | 3 | 5 |
| 2 | -1 | 5 | 4 |
| 3 | 4 | 4 | 8 |

Kết quả:

~~~text
y = [3, 5, 4, 8]
~~~

Ở mỗi bước, adder chỉ đọc giá trị cũ từ delay. Sau khi tính xong, nó cập nhật delay bằng output mới để bước sau sử dụng. Điều này tránh việc phép tính hiện tại đọc nhầm giá trị mà chính nó đang tạo.

### Mô phỏng bằng Java 17

~~~java
import java.util.ArrayList;
import java.util.List;

public class FeedbackAccumulator {
    private long previous;

    FeedbackAccumulator(long initialValue) {
        this.previous = initialValue;
    }

    long process(long input) {
        long output = Math.addExact(previous, input);
        previous = output;
        return output;
    }

    public static void main(String[] args) {
        FeedbackAccumulator accumulator = new FeedbackAccumulator(0);
        List<Long> outputs = new ArrayList<>();

        for (long input : List.of(3L, 2L, -1L, 4L)) {
            outputs.add(accumulator.process(input));
        }

        System.out.println(outputs); // [3, 5, 4, 8]
    }
}
~~~

previous chính là trạng thái trễ một bước. process đọc state cũ, tính output rồi cập nhật state cho lần gọi tiếp theo. Math.addExact phát hiện overflow thay vì âm thầm wrap-around; ứng dụng cần định nghĩa cách xử lý exception nếu tổng vượt miền long.

Ví dụ này xử lý tuần tự. Nếu gọi process đồng thời từ nhiều thread trên cùng một instance, thứ tự đọc/cập nhật previous có thể bị race. Với stateful actor, cần bảo đảm mỗi state instance được xử lý tuần tự hoặc dùng cơ chế đồng bộ hóa/partition phù hợp.

## 5. Ví dụ: Fibonacci với hai giá trị khởi tạo

Dãy Fibonacci:

\[
F[n] = F[n-1] + F[n-2]
\]

với:

\[
F[0]=0,\qquad F[1]=1
\]

Đồ thị cần hai delay register:

~~~mermaid
flowchart LR
    D1["Delay 1<br/>initial 0"] --> A["Adder"]
    D2["Delay 2<br/>initial 1"] --> A
    A --> O["F[n]"]
    D2 --> D1
    A --> D2
~~~

Ở mỗi iteration:

1. Đọc hai giá trị cũ a và b.
2. Tính next = a + b.
3. Phát next.
4. Cập nhật hai delay: delay thứ nhất nhận b, delay thứ hai nhận next.

~~~java
import java.util.ArrayList;
import java.util.List;

public class FibonacciFeedback {
    public static List<Long> generate(int count) {
        long previous2 = 0; // F[0]
        long previous1 = 1; // F[1]
        List<Long> values = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            if (i == 0) {
                values.add(previous2);
                continue;
            }
            if (i == 1) {
                values.add(previous1);
                continue;
            }

            long next = Math.addExact(previous2, previous1);
            values.add(next);
            previous2 = previous1;
            previous1 = next;
        }
        return values;
    }

    public static void main(String[] args) {
        System.out.println(generate(8));
        // [0, 1, 1, 2, 3, 5, 8, 13]
    }
}
~~~

Hai giá trị khởi tạo không thể thay bằng một initial token tùy ý. Chúng định nghĩa điều kiện đầu của recurrence; thay đổi chúng sẽ thay đổi toàn bộ dãy.

## 6. Firing, initial marking và lịch trong SDF

Trong Synchronous Dataflow, mỗi actor có production/consumption rate cố định trên từng cổng. Một actor được enabled khi đủ token trên tất cả input; với bounded buffer, còn phải có đủ slot trên output.

Với một cạnh e:

\[
q_e(k) = d_e + P_e(k) - C_e(k)
\]

Trong đó:

- d_e: số initial token.
- P_e(k): số token đã được sản xuất sau k firing.
- C_e(k): số token đã được tiêu thụ sau k firing.

Điều kiện hợp lệ:

\[
0 \leq q_e(k) \leq capacity(e)
\]

Initial marking ảnh hưởng trạng thái ban đầu và việc actor có thể bắt đầu hay không. Repetition vector vẫn được xác định từ cân bằng tổng production/consumption trên các cạnh; initial token không thay đổi các rate đã khai báo.

### Ví dụ actor cần hai token

Giả sử actor A cần tiêu thụ 2 token trên feedback edge mỗi firing:

| Initial tokens | A có thể firing lần đầu? |
|---:|---|
| 0 | Không |
| 1 | Không, còn thiếu 1 token |
| 2 | Có, nếu các input khác cũng sẵn sàng |

Sau khi A firing, số token còn lại phụ thuộc consumption rate và lượng token được các actor khác sản xuất. Vì vậy, để chứng minh một lịch có thể lặp, cần mô phỏng toàn bộ marking qua các bước chứ không chỉ nhìn số token ban đầu.

### Initial token và capacity là hai thứ khác nhau

- **Initial token count** là số dữ liệu có sẵn khi bắt đầu.
- **Capacity** là số token tối đa cạnh có thể giữ.

Nếu initial token count bằng capacity, queue ban đầu đã đầy. Producer chưa thể ghi thêm cho tới khi consumer giải phóng slot. Capacity phải ít nhất bằng initial token count, nhưng chỉ điều kiện này không bảo đảm mọi firing sau đó đều không bị chặn.

## 7. Chu trình không có delay và algebraic loop

Xét vòng:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

Nếu mỗi actor cần một token từ predecessor trước khi firing và tất cả cạnh ban đầu rỗng, không actor nào enabled. Mạng không có bước đầu tiên để tạo token.

Trong mô hình xử lý tín hiệu, một chu trình không có delay đôi khi được gọi là **algebraic loop**. Khi đó các giá trị trong cùng một thời điểm phụ thuộc lẫn nhau:

~~~text
a = f(c)
b = g(a)
c = h(b)
~~~

Không thể giải bằng cách thực thi tuần tự theo thứ tự topo vì không có thứ tự topo. Tùy miền bài toán, có thể:

- Bổ sung delay nếu nghiệp vụ thực sự cho phép dùng giá trị ở bước trước.
- Giải hệ phương trình đồng thời bằng phương pháp số nếu đó là quan hệ đại số cùng thời điểm.
- Thiết kế lại graph để tách rõ state update và output.

Không tự ý thêm initial token chỉ để chương trình chạy. Thêm delay làm thay đổi ngữ nghĩa: output hiện tại sẽ phụ thuộc vào trạng thái cũ thay vì giá trị đồng thời.

## 8. Feedback trong stream và stateful processing

Feedback không chỉ xuất hiện trong mô hình tín hiệu. Nhiều pipeline nghiệp vụ giữ state giữa các event:

- Tổng doanh thu lũy kế theo cửa hàng.
- Số lần đăng nhập thất bại liên tiếp theo tài khoản.
- Trạng thái đơn hàng qua các event created, paid, shipped.
- Bộ đếm hoặc rolling metric theo partition.
- Bộ điều khiển điều chỉnh tham số dựa trên kết quả đo trước đó.

Ví dụ bộ đếm lỗi liên tiếp:

~~~text
state(account) = số lần lỗi liên tiếp trước event hiện tại

on event:
  nếu event là failure:
    state = state + 1
  nếu event là success:
    state = 0
  phát state mới
~~~

Trong dataflow, có thể biểu diễn state như feedback từ output của actor về lần xử lý kế tiếp. Khi có nhiều account, state thường được partition theo key để mỗi key có lịch cập nhật độc lập.

### State theo key

~~~mermaid
flowchart LR
    E["Incoming events"] --> P["Partition by accountId"]
    P --> A["Stateful actor"]
    A --> S["Updated state / output"]
    S -.->|"state for next event"| A
~~~

Mỗi key có một state riêng:

~~~text
account-1 -> failureCount = 2
account-2 -> failureCount = 0
account-3 -> failureCount = 5
~~~

Nếu hai event cùng key được xử lý đồng thời trên cùng state mà không có thứ tự hoặc transaction, cập nhật có thể bị ghi đè. Cần chọn một trong các cách:

- Tuần tự hóa xử lý theo key.
- Dùng actor/mailbox riêng cho từng key hoặc partition.
- Dùng optimistic concurrency/version check.
- Dùng atomic update khi phép toán và storage hỗ trợ.

Không nhất thiết phải tuần tự hóa mọi key trên toàn hệ thống; có thể xử lý song song giữa các partition độc lập.

## 9. Checkpoint và phục hồi trạng thái phản hồi

Khi process restart, feedback state phải được khôi phục đúng. Nếu chỉ phục hồi input offset nhưng mất state, kết quả các lần xử lý tiếp theo có thể sai.

Ví dụ accumulator:

~~~text
Đã xử lý x[0..99]
state hiện tại = 420
source offset đã commit = 100
~~~

Sau restart, nếu bắt đầu từ event 100 nhưng state trở về 0, tổng tích lũy sẽ sai. Nếu state được phục hồi nhưng offset lùi về 90, các event 90..99 có thể được cộng lại và tạo duplicate.

### Checkpoint cần gắn với điều gì?

- State value hoặc state snapshot của từng actor/key.
- Version/schema của state.
- Source offset/sequence đã xử lý.
- Feedback queue/delay contents và thứ tự token nếu chúng chưa được chuyển thành state snapshot.
- Output commit marker hoặc transaction boundary.
- Partition/epoch để phân biệt lần chạy và lần khôi phục.

### Quan hệ giữa state và offset

State và vị trí source cần biểu diễn một ranh giới nhất quán. Các cách thường gặp:

1. Ghi state và offset trong cùng transaction nếu storage hỗ trợ.
2. Dùng checkpoint barrier để snapshot state cùng vị trí input.
3. Dùng changelog/event log để tái dựng state từ một điểm snapshot.
4. Gắn event ID/version để cập nhật idempotent khi replay.

Nếu state được ghi nhưng offset chưa commit, event có thể chạy lại. Nếu offset commit trước state, event có thể bị bỏ qua sau crash. Cần xác định rõ thứ tự commit và khả năng phục hồi của source/sink.

### State schema evolution

State có thể tồn tại lâu hơn một phiên bản ứng dụng. Khi thay đổi kiểu dữ liệu, thêm field hoặc đổi ý nghĩa, cần migration/versioning:

- Giữ tương thích đọc state cũ trong thời gian chuyển đổi.
- Viết migration có thể kiểm tra và phục hồi.
- Không diễn giải một state cũ theo schema mới nếu ý nghĩa đã thay đổi.
- Kiểm tra checkpoint sau nâng cấp trước khi mở lại luồng xử lý.

## 10. Retry, duplicate và tác dụng phụ trong feedback loop

Một phép cập nhật state thường không idempotent:

~~~text
state = state + 1
~~~

Nếu cùng một event được xử lý hai lần, state tăng hai lần. Feedback làm tác động của duplicate kéo dài sang các lần xử lý sau.

Ví dụ:

~~~text
state ban đầu = 5
event E: increment

Xử lý lần 1 -> 6
Replay E    -> 7
~~~

Để kiểm soát:

- Dùng event ID duy nhất và lưu dấu đã xử lý theo phạm vi phù hợp.
- Commit state và checkpoint theo transaction hoặc checkpoint barrier.
- Dùng sequence/version để từ chối update cũ hoặc duplicate.
- Đảm bảo side effect ngoài hệ thống state có idempotency key.
- Xác định retry có thể phát lại output downstream hay không.

Không dựa vào việc FIFO giữ thứ tự để kết luận không có duplicate. FIFO bảo toàn thứ tự những token đã được ghi; nó không tự loại bỏ một event được gửi lại.

## 11. Kiểm thử feedback và quan sát trạng thái

### Invariant cần kiểm tra

- Initial values/tokens đúng với điều kiện đầu của thuật toán.
- Mỗi firing đọc đúng phiên bản state trước khi cập nhật.
- State mới chỉ được công bố sau khi phép tính thành công theo contract.
- Mỗi event có tác động lên state đúng số lần.
- Thứ tự event trong cùng key/partition được bảo toàn nếu thuật toán phụ thuộc thứ tự.
- Checkpoint khôi phục state và source position nhất quán.
- Feedback queue không âm và không vượt capacity.
- Chu trình có thể bắt đầu với initial marking đã cấu hình.

### Các tình huống kiểm thử

1. Khởi động với initial token count bằng 0 và bằng giá trị hợp lệ.
2. Thử chu trình thiếu token để xác nhận scheduler báo không có actor enabled.
3. Kiểm tra delay một bước và nhiều bước bằng chuỗi input đã biết.
4. Restart sau một checkpoint và so sánh output với lần chạy liên tục.
5. Crash sau state update nhưng trước offset commit.
6. Replay cùng event ID hai lần để kiểm tra deduplication.
7. Hai event cùng key tới đồng thời để kiểm tra serialization/version conflict.
8. Thay đổi schema state và phục hồi checkpoint cũ.
9. Bounded feedback queue đầy để kiểm tra backpressure và deadlock.

### Metrics nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| feedback_tokens | Số token đang có trên cạnh phản hồi |
| initial_marking | Số token khởi tạo đã cấu hình |
| state_version | Phiên bản state đang được dùng |
| state_update_total | Số lần cập nhật state |
| duplicate_event_total | Số event bị nhận diện trùng |
| checkpoint_age | Thời gian từ checkpoint gần nhất |
| restore_duration | Thời gian phục hồi state |
| blocked_firing_total | Số lần actor chưa thể firing vì thiếu token/slot |
| loop_progress | Tiến độ iteration/sequence của vòng |

Với state partition theo key, không dùng mọi key làm metric label nếu số lượng key lớn; dùng histogram/counter theo partition hoặc stage, còn key cụ thể nằm trong log/tracing có kiểm soát.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo feedback cycle nhưng không có initial token | Không actor nào enabled | Khai báo điều kiện đầu hoặc giải quyết algebraic loop |
| Thêm token khởi tạo tùy ý | Thay đổi kết quả thuật toán | Xác định initial state từ yêu cầu nghiệp vụ/toán học |
| Nhầm delay một firing với delay theo giây | Sai timing semantics | Dùng timer/time window riêng khi cần thời gian thực |
| Chỉ kiểm tra có token mà bỏ qua consumption rate | Actor firing khi chưa đủ dữ liệu | Kiểm tra đủ token trên mọi input |
| Không tính initial token vào capacity | Queue đầy ngay khi khởi động | Capacity ít nhất bằng initial marking |
| Cập nhật state đồng thời không kiểm soát | Lost update hoặc kết quả phụ thuộc race | Tuần tự hóa theo key hoặc dùng version/atomic update |
| Restore offset nhưng không restore state | Kết quả sau restart sai | Checkpoint state và source position nhất quán |
| Retry event không idempotent | State bị cập nhật lặp | Event ID, dedupe và transaction |
| Cho rằng feedback FIFO loại bỏ duplicate | Replay vẫn có thể gửi lại token | Deduplication theo identity/sequence |
| Dùng topological sort cho graph có chu trình | Không có thứ tự topo toàn graph | Scheduler token-driven hoặc tách delay semantics |

## 13. Bài tập vận dụng

### Bài 1 — Bộ tích lũy

Cho recurrence:

~~~text
y[n] = y[n-1] + 2x[n]
y[-1] = 10
x = [1, 3, -2, 4]
~~~

Tính chuỗi output và giải thích giá trị initial token được dùng ở firing đầu tiên.

**Gợi ý:** output lần lượt là 12, 18, 14, 22.

### Bài 2 — Delay hai bước

Một actor cần hai giá trị gần nhất để tính:

~~~text
y[n] = x[n] + x[n-1] + x[n-2]
~~~

Hãy xác định số delay register và initial values cần có nếu các mẫu trước khi bắt đầu được giả định bằng 0.

### Bài 3 — Chu trình không token

Hai actor A và B đều cần một token từ actor kia trước khi firing. Cả hai channel ban đầu rỗng. Mô tả trạng thái enabled và giải thích vì sao scheduler không thể bắt đầu. Đề xuất cách sửa phù hợp với bài toán có trạng thái.

### Bài 4 — Multi-rate feedback

Một actor cần 2 token trên feedback input mỗi firing. Initial marking chỉ có 1 token. Actor có thể firing lần đầu không? Nếu không, cần kiểm tra thêm những thông tin nào để chọn initial marking hợp lệ?

### Bài 5 — Phục hồi state

Accumulator đã xử lý 100 event và có state 420. Phân tích hai trường hợp crash: (a) state đã ghi nhưng offset chưa commit; (b) offset đã commit nhưng state chưa ghi. Nêu cách tránh mất hoặc nhân đôi tác động.

### Bài 6 — Stateful actor theo key

Một pipeline đếm số lần đăng nhập thất bại theo account ID. Hãy thiết kế partition key, initial state, update rule, xử lý event success, deduplication và checkpoint. Điều gì xảy ra nếu hai event cùng account được xử lý đồng thời?

### Checklist trước khi triển khai feedback loop

- Feedback edge mang giá trị hiện tại hay giá trị của firing trước?
- Delay là một bước, nhiều bước hay một khoảng thời gian thực?
- Initial token/value có phản ánh điều kiện đầu đúng không?
- Mọi actor có đủ token theo consumption rate để firing lần đầu không?
- Feedback queue có capacity phù hợp với initial marking và lịch không?
- Scheduler có hiểu chu trình thay vì giả định graph là DAG không?
- State update có được tuần tự hóa theo key/partition khi cần không?
- State và source offset/checkpoint có cùng ranh giới nhất quán không?
- Retry/replay có thể áp dụng state update hai lần không?
- Có thể quan sát loop progress, blocked firing và checkpoint age không?

Cạnh phản hồi đưa kết quả của lần xử lý trước trở lại lần xử lý sau. Delay xác định **khi nào** giá trị đó được dùng; initial token xác định **giá trị đầu tiên** của chu trình. Khi các semantics này được mô tả rõ và state được checkpoint nhất quán, pipeline có thể triển khai các phép tính tích lũy, feedback và stateful processing mà vẫn kiểm soát được thứ tự, khả năng tiến triển và phục hồi sau lỗi.
