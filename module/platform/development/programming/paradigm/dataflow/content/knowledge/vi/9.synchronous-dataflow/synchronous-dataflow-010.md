# Tối ưu lịch, bộ nhớ và mức độ song song

Trong **Synchronous Dataflow (SDF)**, mỗi actor tiêu thụ và phát một số token cố định trên từng cổng trong mỗi lần kích hoạt (*firing*). Nhờ các tốc độ này đã biết trước, ta có thể tính số lần mỗi actor cần chạy trong một chu kỳ, xây dựng lịch thực thi lặp lại, mô phỏng số token tồn trên từng cạnh và cấp phát bộ đệm phù hợp. Khi có nhiều tài nguyên xử lý, ta còn có thể sắp lịch các firing độc lập chạy song song để tăng throughput.

Ba mục tiêu **lịch thực thi**, **bộ nhớ đệm** và **mức độ song song** có quan hệ chặt chẽ. Một lịch tuần tự có thể dùng ít bộ nhớ vì token được tiêu thụ sớm; một lịch nhóm nhiều firing của producer có thể giảm chi phí điều phối nhưng làm buffer tăng; một lịch song song có thể rút ngắn thời gian nhưng cần thêm buffer, đồng bộ và tài nguyên. Vì vậy, tối ưu SDF luôn cần xuất phát từ **hợp đồng tốc độ token**, sau đó cân bằng throughput, dung lượng buffer và chi phí triển khai.

Bài này thuộc chương **Luồng đồng bộ** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu phương trình cân bằng, repetition vector, lịch tuần tự và song song, cách tính peak buffer occupancy, cấp phát bộ nhớ tĩnh, cùng ví dụ Java mô phỏng một chu kỳ SDF.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tính repetition vector từ tốc độ tiêu thụ/phát token trên các cạnh SDF.
2. Xây dựng một lịch tuần tự hợp lệ và xác minh số firing trong một chu kỳ.
3. Mô phỏng occupancy của từng buffer để xác định dung lượng tối thiểu theo một lịch.
4. So sánh lịch tối ưu bộ nhớ với lịch single-appearance hoặc lịch giảm overhead điều phối.
5. Phân biệt phụ thuộc dữ liệu với giới hạn tài nguyên khi lập lịch song song.
6. Ước lượng throughput, memory footprint và các đánh đổi khi hiện thực SDF trên nhiều processor hoặc bằng API Java.

## 1. Từ tốc độ token đến repetition vector

Trong SDF, mỗi actor có số token tiêu thụ/phát cố định cho mỗi firing. Với một cạnh `e` nối actor `A` tới actor `B`, gọi:

- `p_e`: số token `A` phát lên cạnh `e` trong một firing.
- `c_e`: số token `B` tiêu thụ từ cạnh `e` trong một firing.
- `q_A`, `q_B`: số firing tương ứng của hai actor trong một chu kỳ đồ thị.

Để sau một chu kỳ, số token trên cạnh trở về mức ban đầu, cần thỏa **phương trình cân bằng**:

\[
q_A p_e = q_B c_e
\]

Phương trình này phải đúng trên **mọi cạnh**. Tập phương trình tạo thành hệ cân bằng của đồ thị SDF. Nếu có nghiệm nguyên dương, ta có thể chọn nghiệm tối giản theo ước chung lớn nhất; vector đó gọi là **repetition vector**.

### Ví dụ hai actor

Actor `A` phát 2 token mỗi firing; actor `B` tiêu thụ 3 token mỗi firing:

```mermaid
flowchart LR
    A["A: produce 2"] -->|"FIFO channel"| B["B: consume 3"]
```

Phương trình cân bằng:

\[
2q_A = 3q_B
\]

Nghiệm nguyên dương tối giản là:

\[
q_A = 3,\qquad q_B = 2
\]

Như vậy, một chu kỳ hợp lệ cần 3 firing của `A` và 2 firing của `B`. Trong chu kỳ đó, `A` phát tổng cộng 6 token và `B` tiêu thụ tổng cộng 6 token. Đây là điều kiện **cân bằng số lượng**; nó chưa xác định thứ tự firing và cũng chưa chứng minh mạng không deadlock.

### Repetition vector của đồ thị nhiều cạnh

Với mỗi cạnh `e: A → B`, ta tạo một phương trình `q_A p_e = q_B c_e`. Nếu một actor có nhiều đầu vào/đầu ra, tất cả các phương trình đều phải nhất quán với cùng một vector `q`.

Ví dụ:

```mermaid
flowchart LR
    A["A"] -->|"2 / firing"| B["B"]
    B -->|"3 / firing"| C["C"]
    C -->|"1 / firing"| A
```

Giả sử `B` tiêu thụ 2 token từ `A` và phát 3 token sang `C`; `C` tiêu thụ 3 token và phát 1 token về `A`; `A` tiêu thụ 1 token trên cạnh feedback. Hệ cân bằng là:

\[
2q_A = 2q_B,\qquad 3q_B = 3q_C,\qquad q_C = q_A
\]

Vector tối giản là `q_A = q_B = q_C = 1`. Trong đồ thị có chu trình, vector này chỉ nói mỗi actor cần chạy một lần trong một chu kỳ; để bắt đầu được, cạnh feedback có thể cần **initial token/delay**. Cân bằng không tự bảo đảm mọi firing đều có đủ token tại thời điểm cần.

Nếu hệ phương trình không có nghiệm nguyên dương nhất quán, đồ thị không phải một SDF graph nhất quán theo các tốc độ đã khai báo. Cần xem lại rates, kết nối hoặc chọn mô hình khác nếu tốc độ thật sự phụ thuộc dữ liệu.

## 2. Lịch tuần tự hợp lệ

Repetition vector cho biết **bao nhiêu lần** mỗi actor phải chạy trong chu kỳ; scheduler còn phải quyết định **chạy theo thứ tự nào**. Một lịch tuần tự hợp lệ (*admissible sequential schedule*) chỉ kích hoạt actor khi mọi cổng đầu vào có đủ token theo consumption rate của actor đó.

Quay lại ví dụ `A` phát 2 token, `B` tiêu thụ 3 token. Ban đầu buffer rỗng. Ta có thể dùng lịch:

```text
A, A, B, A, B
```

Theo dõi số token sau mỗi firing:

| Bước | Firing | Occupancy trước | Thay đổi | Occupancy sau |
| ---: | --- | ---: | ---: | ---: |
| 1 | `A₁` | 0 | `+2` | 2 |
| 2 | `A₂` | 2 | `+2` | 4 |
| 3 | `B₁` | 4 | `-3` | 1 |
| 4 | `A₃` | 1 | `+2` | 3 |
| 5 | `B₂` | 3 | `-3` | 0 |

Tại mọi thời điểm, `B` chỉ chạy khi buffer có ít nhất 3 token; `A` có thể chạy vì không cần token đầu vào. Sau chu kỳ, occupancy trở về 0 như ban đầu. **Peak occupancy là 4 token**, nên buffer có capacity 4 là đủ cho lịch này.

### Lịch khác, lượng bộ nhớ khác

Một lịch hợp lệ khác là:

```text
A, A, A, B, B
```

Lịch này cũng chạy đủ 3 lần `A` và 2 lần `B`, nhưng `A` tạo cả 6 token trước khi `B` bắt đầu tiêu thụ. Peak occupancy là 6 token.

| Lịch | Occupancy sau từng firing | Peak buffer |
| --- | --- | ---: |
| `A A B A B` | `2, 4, 1, 3, 0` | 4 |
| `A A A B B` | `2, 4, 6, 3, 0` | 6 |

Hai lịch tương đương về số firing và số token cuối chu kỳ, nhưng **không tương đương về dung lượng bộ nhớ cần cấp phát**. Đây là lý do cần mô phỏng buffer occupancy khi chọn lịch.

### Cách tìm lịch

Một cách dựng lịch tuần tự cơ bản:

1. Tính repetition vector.
2. Khởi tạo occupancy của từng cạnh bằng số initial token (nếu có).
3. Chọn actor còn số firing chưa hoàn thành và có đủ token trên tất cả cổng đầu vào.
4. Trừ số token tiêu thụ, cộng số token phát theo các cạnh.
5. Lặp đến khi tất cả actor chạy đủ số lần trong repetition vector.
6. Nếu không còn actor nào admissible trước khi hoàn tất chu kỳ, lịch hiện tại bị bế tắc; kiểm tra initial token, thứ tự firing và tính khả thi của graph.

Một lịch hợp lệ phải thỏa **điều kiện token ở từng bước**, không chỉ thỏa phương trình cân bằng ở cuối chu kỳ.

## 3. Tính dung lượng buffer và footprint bộ nhớ

Với một lịch tuần tự, gọi `b_e(t)` là số token trên cạnh `e` sau firing thứ `t`. Dung lượng tối thiểu cho cạnh đó theo lịch là:

\[
K_e = \max_t b_e(t)
\]

Nếu có `d_e` initial token, occupancy ban đầu là `b_e(0)=d_e`. Khi mô phỏng chu kỳ, phải giữ các token ban đầu trong phép tính; không được mặc định mọi cạnh bắt đầu rỗng.

Với token có kích thước cố định `s_e` byte, ước lượng dung lượng dữ liệu cần cho các buffer là:

\[
M_{buffers} \approx \sum_{e\in E} K_e \times s_e
\]

Đây là phần bộ nhớ cho payload token; tổng footprint thực tế còn gồm metadata, con trỏ, căn chỉnh, object header, cấu trúc scheduler, trạng thái actor và vùng nhớ dự phòng. Nếu token có kích thước biến thiên, cần dùng kích thước tối đa đã giới hạn hoặc một chính sách cấp phát động có ngân sách rõ ràng.

### Cấp phát vòng (circular buffer)

Khi đã biết capacity `K_e`, buffer có thể được cấp phát trước dưới dạng mảng vòng. Writer ghi tại `(head + size) mod K_e`; reader lấy tại `head` rồi tăng `head` theo modulo. Cách này tránh tạo object queue mới cho mỗi token và cho phép dùng lại vùng nhớ trong các chu kỳ lặp.

```text
capacity = K
head = 0
size = 0

write(token):
    assert size < K
    tail = (head + size) mod K
    buffer[tail] = token
    size = size + 1

read():
    assert size > 0
    token = buffer[head]
    head = (head + 1) mod K
    size = size - 1
    return token
```

Mã giả trên mô tả buffer tuần tự. Nếu producer và consumer chạy song song, phải bổ sung đồng bộ hoặc dùng cấu trúc lock-free có bảo đảm phù hợp; chỉ dùng `head` và `size` bình thường từ nhiều thread sẽ tạo race condition.

### Tối ưu peak buffer khác với tối ưu tổng bộ nhớ

Có thể một lịch làm peak occupancy của một cạnh rất thấp nhưng tăng occupancy ở cạnh khác. Vì vậy cần phân biệt:

- **Peak theo cạnh:** `K_e` để cấp capacity cho từng channel.
- **Tổng payload buffer:** tổng `K_e × s_e`.
- **Peak memory toàn hệ thống:** tổng vùng nhớ thực sự sống đồng thời, bao gồm cả buffer và workspace tạm của actor.

Nếu token ở các cạnh có kích thước rất khác nhau, tối ưu tổng số token không đồng nghĩa tối ưu byte. Một cạnh chứa 4 token ảnh nhỏ có thể rẻ hơn cạnh chứa 2 token lớn.

## 4. Đánh đổi giữa lịch ít bộ nhớ và lịch dễ triển khai

Lịch `A A B A B` trong ví dụ dùng buffer 4 token, còn lịch `A A A B B` cần 6 token. Nhưng lịch thứ hai gom firing của `A` thành một cụm, có thể giúp giảm số lần chuyển đổi giữa actor hoặc dễ biểu diễn thành một đoạn lặp. Đây là đánh đổi giữa **memory** và **schedule/code complexity**.

### Single-appearance schedule

Một lịch **single-appearance** thường biểu diễn mỗi actor một lần trong cấu trúc lịch, còn số lần firing được gom vào vòng lặp hoặc repetition count. Ví dụ lịch dạng `A(3), B(2)` thể hiện rõ mỗi actor có một đoạn lặp. Nó có thể giảm kích thước mã lịch và overhead điều phối, nhưng không nhất thiết đạt peak buffer nhỏ nhất.

| Tiêu chí | Lịch xen kẽ | Lịch gom theo actor |
| --- | --- | --- |
| Ví dụ | `A A B A B` | `A A A B B` |
| Peak buffer của ví dụ | 4 token | 6 token |
| Chuyển actor | Nhiều lần hơn | Ít lần hơn |
| Biểu diễn lịch | Danh sách firing chi tiết | Có thể gói bằng vòng lặp theo actor |
| Tiềm năng | Giảm buffer, tăng tương tác producer-consumer | Giảm overhead/code size, dễ batch |

Không có một lịch tối ưu đồng thời cho mọi tiêu chí. Một scheduler có thể tối ưu theo weighted objective, chẳng hạn:

\[
Cost = \alpha M_{buffers} + \beta T_{iteration} + \gamma C_{schedule}
\]

Trong đó `M_buffers` là bộ nhớ buffer, `T_iteration` là thời gian một chu kỳ, `C_schedule` là chi phí biểu diễn/điều phối lịch; `α`, `β`, `γ` phản ánh ưu tiên hệ thống. Công thức chỉ là khung mô hình hóa mục tiêu, không phải một thuật toán tối ưu duy nhất.

## 5. Lập lịch song song

Một lịch tuần tự chạy mỗi firing lần lượt. Khi có nhiều processor/core, có thể chạy đồng thời các firing **không phụ thuộc dữ liệu và không xung đột tài nguyên**.

Ví dụ graph có một nguồn phát dữ liệu tới hai nhánh độc lập:

```mermaid
flowchart TD
    S["Source"] --> A["A: normalize"]
    S --> B["B: enrich metadata"]
    A --> J["Join"]
    B --> J
```

Sau khi `Source` tạo token đầu vào phù hợp, firing của `A` và `B` có thể chạy song song. `Join` chỉ được kích hoạt khi có đủ token từ cả hai nhánh theo hợp đồng ghép. Lịch song song phải giữ các phụ thuộc dữ liệu đó dù thứ tự hoàn tất của hai nhánh khác nhau.

### Các dạng song song

| Dạng | Cách thực hiện | Điều kiện |
| --- | --- | --- |
| **Task parallelism** | Actor khác nhau chạy cùng lúc | Không có phụ thuộc dữ liệu buộc actor này đợi actor kia. |
| **Pipeline parallelism** | Actor ở các stage khác nhau xử lý token/iteration khác nhau | Buffer giữa stage đủ sức chứa và thứ tự dữ liệu được giữ theo hợp đồng. |
| **Data parallelism** | Nhiều firing cùng loại xử lý các phần dữ liệu độc lập | Actor phải reentrant hoặc có trạng thái được phân vùng/synchronization đúng. |

Không được mặc định mọi firing của cùng actor đều có thể chạy song song. Nếu actor giữ trạng thái như bộ đếm, accumulator hoặc trạng thái bộ lọc theo chuỗi, thứ tự cập nhật có thể ảnh hưởng kết quả. Cần chứng minh các firing độc lập hoặc dùng bản sao trạng thái theo partition.

### Phụ thuộc dữ liệu và phụ thuộc tài nguyên

Một firing có thể đã đủ token đầu vào nhưng vẫn chưa chạy vì:

- Processor được gán cho firing khác.
- Output buffer không còn chỗ theo capacity đã cấp.
- Actor cần thiết bị dùng chung (GPU, disk, network connection) đang bận.
- Runtime đang giữ chỗ bộ nhớ hoặc đồng bộ với một firing khác.

Do đó, **enabled theo token không đồng nghĩa được thực thi ngay**. Scheduler song song cần xét cả dependency graph, processor assignment, buffer capacity và resource constraints.

### Độ dài đường găng và throughput

Nếu một chu kỳ gồm nhiều stage, đường phụ thuộc dài nhất tạo ra một giới hạn cho thời gian hoàn thành chu kỳ. Khi có chu trình feedback, số initial token/delay trên chu trình cũng giới hạn mức pipeline overlap và throughput. Ngoài ra, một processor bị gán quá nhiều firing hoặc một actor chậm có thể trở thành bottleneck.

Với lịch tuần hoàn có thời gian một iteration là `T`, nếu sink phát `r` token trong mỗi iteration, throughput trung bình là:

\[
Throughput = \frac{r}{T}\quad\text{token/giây}
\]

Đây là throughput ở trạng thái ổn định khi lịch lặp và các giả định thời gian/nguồn lực giữ nguyên. Tăng số processor chỉ có ích nếu có đủ firing độc lập và bottleneck không nằm ở actor, buffer, memory bandwidth hoặc truyền dữ liệu.

## 6. Bộ nhớ trong lịch song song

Khi hai actor chạy song song, buffer có thể tăng cao hơn so với lịch tuần tự vì producer có thể phát nhiều token trước khi consumer được chạy. Ngoài ra, runtime có thể phải đặt chỗ cho output trước khi firing bắt đầu để bảo đảm không ghi vượt capacity.

Ví dụ `A` phát 2, `B` tiêu thụ 3. Trong lịch tuần tự `A A B A B`, peak là 4. Nếu runtime cho `A` chạy trước nhiều lần hoặc đồng thời với `B` theo cách đặt chỗ buffer bảo thủ, cần tính lại peak theo **lịch song song cụ thể**, không lấy capacity 4 từ lịch tuần tự rồi mặc định an toàn.

### Cách tính buffer cho lịch song song

Một cách thực tế là mô phỏng các sự kiện `reserve`, `consume`, `produce` và `release` theo thời gian:

1. Xác định firing nào được phép bắt đầu cùng lúc dựa trên input token và dependency.
2. Xác định output capacity được giữ chỗ ở thời điểm nào.
3. Theo dõi token đã được tạo, token đã tiêu thụ và vùng nhớ đang được giữ bởi firing đang chạy.
4. Tính peak occupancy/peak reserved capacity trên từng cạnh.
5. Lặp lại với các phương án processor assignment và thứ tự ưu tiên khác nhau.

Nếu runtime có thể ghi trực tiếp token vào queue khi firing kết thúc, peak occupancy khác với trường hợp nó đặt chỗ output trước khi chạy. Mô hình buffer phải khớp **semantics thực tế của runtime**.

### Các chiến lược giảm bộ nhớ

- Chọn lịch tuần tự hoặc mức concurrency phù hợp với memory budget.
- Dùng buffer vòng có capacity tính trước theo lịch.
- Tái sử dụng vùng nhớ/token object khi vòng đời dữ liệu cho phép.
- Tránh copy payload lớn giữa các stage; cân nhắc truyền tham chiếu bất biến hoặc ownership rõ ràng.
- Đặt giới hạn kích thước token và batch.
- Tách buffer dữ liệu lớn sang off-heap/disk khi cần, đồng thời tính chi phí I/O và cleanup.

## 7. Ví dụ Java: mô phỏng lịch SDF và peak occupancy

Đoạn Java 17 sau mô phỏng hai actor trên một cạnh FIFO. `A` phát hai token mỗi firing; `B` lấy ba token mỗi firing. Lịch `AABAB` chạy đúng repetition vector `(q_A=3, q_B=2)` và cần capacity 4.

```java
public class SdfScheduleDemo {
    static final class IntFifo {
        private final int[] data;
        private int head;
        private int size;

        IntFifo(int capacity) {
            if (capacity <= 0) throw new IllegalArgumentException("capacity");
            data = new int[capacity];
        }

        void write(int value) {
            if (size == data.length) {
                throw new IllegalStateException("buffer full");
            }
            data[(head + size) % data.length] = value;
            size++;
        }

        int read() {
            if (size == 0) throw new IllegalStateException("not enough tokens");
            int value = data[head];
            head = (head + 1) % data.length;
            size--;
            return value;
        }

        int size() { return size; }
    }

    public static void main(String[] args) {
        IntFifo channel = new IntFifo(4); // Capacity theo lịch đã chọn.
        int nextToken = 1;
        int peak = 0;

        for (char actor : "AABAB".toCharArray()) {
            if (actor == 'A') {
                // A: production rate = 2.
                channel.write(nextToken++);
                channel.write(nextToken++);
            } else {
                // B: consumption rate = 3.
                int result = channel.read() + channel.read() + channel.read();
                System.out.println("B output=" + result);
            }

            peak = Math.max(peak, channel.size());
            System.out.printf("after %c: occupancy=%d%n", actor, channel.size());
        }

        if (channel.size() != 0) {
            throw new IllegalStateException("cycle is not balanced");
        }
        System.out.println("peak=" + peak); // peak=4
    }
}
```

Kết quả minh họa:

```text
after A: occupancy=2
after A: occupancy=4
B output=6
after B: occupancy=1
after A: occupancy=3
B output=15
after B: occupancy=0
peak=4
```

`IntFifo` dùng mảng vòng cố định, không cấp phát thêm khi chạy chu kỳ. Nếu đổi lịch thành `AAABB`, capacity 4 sẽ không đủ vì sau ba firing `A`, buffer cần chứa 6 token. Ví dụ mô phỏng lịch tuần tự; nó không tạo thread song song và không thay thế scheduler SDF đầy đủ.

## 8. Liên hệ với `CompletableFuture` và Reactive Streams

### `CompletableFuture`: ghép các firing độc lập

Với graph hữu hạn dạng DAG, `CompletableFuture` có thể biểu diễn các firing độc lập và dependency giữa chúng:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class FutureBranchesDemo {
    record Partial(int value) {}
    record Combined(int left, int right) {}

    static CompletableFuture<Combined> runBranches(int input, Executor executor) {
        CompletableFuture<Partial> left = CompletableFuture.supplyAsync(
                () -> new Partial(input * 2), executor);
        CompletableFuture<Partial> right = CompletableFuture.supplyAsync(
                () -> new Partial(input + 10), executor);

        return left.thenCombineAsync(right,
                (a, b) -> new Combined(a.value(), b.value()), executor);
    }
}
```

Hai nhánh có thể chạy đồng thời; stage ghép chờ cả hai kết quả. Tuy nhiên, `CompletableFuture` không tự tính repetition vector, không tự cấp phát FIFO buffer theo peak occupancy và không cung cấp lịch chu kỳ SDF. Nếu cần các bảo đảm đó, ứng dụng phải xây scheduler/buffer riêng hoặc dùng runtime chuyên cho dataflow.

### Reactive Streams: demand động thay cho lịch tĩnh

Reactive Streams biểu diễn luồng nhiều phần tử với `Publisher`, `Subscriber` và `Subscription.request(n)`. Demand giúp downstream điều tiết số phần tử được giao; các operator có thể buffer hoặc prefetch. Đây là cơ chế hữu ích cho streaming và backpressure, nhưng không tự tạo ra lịch firing tĩnh theo repetition vector như SDF.

Có thể kết hợp hai góc nhìn: dùng phân tích SDF để xác định rate và lịch cho phần pipeline có tốc độ cố định; dùng Reactive Streams ở ranh giới có nguồn biến thiên hoặc consumer thay đổi demand. Khi kết hợp, cần nêu rõ nơi chuyển từ **lịch tĩnh** sang **demand động**, cùng giới hạn buffer ở ranh giới đó.

## 9. Quy trình tối ưu một đồ thị SDF

Một quy trình có thể áp dụng trong thiết kế:

1. **Khai báo rates:** với từng cạnh, ghi production rate và consumption rate; ghi kích thước/kiểu token nếu biết.
2. **Giải repetition vector:** lập phương trình cân bằng và tìm vector nguyên dương tối giản.
3. **Kiểm tra khả thi:** xét initial tokens, chu trình, điều kiện firing và khả năng tạo lịch admissible.
4. **Sinh lịch tuần tự ban đầu:** mô phỏng firing và occupancy trên mọi cạnh.
5. **Tối ưu buffer:** thử các thứ tự firing khác nhau; cân nhắc peak occupancy, tổng byte và single-appearance/code size.
6. **Lập lịch song song:** xác định firing độc lập, gán processor và tính lại buffer/reservation theo lịch song song.
7. **Đánh giá throughput:** xét thời gian firing, đường găng, resource bottleneck, communication và chu trình feedback.
8. **Kiểm chứng hiện thực:** đo occupancy/throughput thực tế, xác minh không vượt capacity, không mất token và xử lý được lỗi/hủy.

### Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| `firings_per_iteration{actor}` | Số firing actor trong repetition vector/lịch. |
| `buffer_occupancy{edge}` | Số token hiện có trên từng cạnh. |
| `buffer_capacity{edge}` | Capacity đã cấp cho cạnh. |
| `buffer_peak{edge}` | Peak occupancy quan sát được. |
| `iteration_duration_seconds` | Thời gian một chu kỳ lịch. |
| `actor_busy_seconds{actor}` | Thời gian actor thực sự sử dụng tài nguyên. |
| `scheduler_idle_seconds` | Thời gian tài nguyên rảnh do thiếu firing hoặc dependency. |

Khi đưa các chỉ số vào hệ thống metrics, tránh gắn `eventId` hoặc dữ liệu người dùng làm label vì cardinality có thể tăng không giới hạn. Dùng tên actor/edge hữu hạn và mã trạng thái đã chuẩn hóa.

## 10. Bài tập tự kiểm tra

**Câu 1.** Actor `A` phát 4 token mỗi firing; actor `B` tiêu thụ 6 token mỗi firing. Repetition vector tối giản là gì?

**Đáp án:** Cần `4q_A = 6q_B`; chia hai vế cho 2 được `2q_A = 3q_B`. Nghiệm nguyên dương tối giản là `q_A=3`, `q_B=2`.

**Câu 2.** Với `A` phát 2 và `B` tiêu thụ 3, lịch `AABAB` có peak occupancy bao nhiêu?

**Đáp án:** Occupancy lần lượt `2, 4, 1, 3, 0`; peak là **4 token**.

**Câu 3.** Cùng repetition vector, lịch `AAABB` cần capacity tối thiểu bao nhiêu?

**Đáp án:** Sau ba firing `A`, buffer có `6` token trước khi `B` chạy; peak là **6 token**.

**Câu 4.** Phương trình cân bằng token đã đúng. Có thể kết luận graph không deadlock không?

**Đáp án:** **Không.** Cân bằng chỉ bảo đảm tổng production/consumption qua chu kỳ. Graph có chu trình vẫn cần initial tokens và một lịch admissible để bắt đầu/tiến triển.

**Câu 5.** Hai nhánh độc lập có thể chạy song song. Có thể mặc định peak buffer vẫn bằng lịch tuần tự tối ưu không?

**Đáp án:** **Không.** Firing đồng thời, output reservation và thứ tự scheduler có thể làm occupancy/reserved capacity tăng. Phải mô phỏng hoặc phân tích đúng lịch song song dự kiến.

**Câu 6.** `CompletableFuture.thenCombine` có tự cung cấp repetition vector và FIFO buffer cho SDF không?

**Đáp án:** **Không.** Nó ghép hai kết quả bất đồng bộ. Rates, lịch chu kỳ, buffer capacity và quy tắc firing phải được quản lý riêng nếu cần semantics SDF.

## Ghi nhớ

- **Repetition vector** được tính từ phương trình cân bằng `q_A × production = q_B × consumption` trên mọi cạnh.
- **Lịch hợp lệ** phải bảo đảm đủ token trước mỗi firing; repetition vector chỉ xác định số lần chạy trong chu kỳ.
- **Peak buffer occupancy phụ thuộc lịch.** Cùng một repetition vector có thể cần dung lượng khác nhau tùy thứ tự firing.
- **Bộ nhớ tĩnh** có thể cấp phát theo peak occupancy và tái sử dụng bằng circular buffer; cần tính cả kích thước token và overhead.
- **Lịch song song** khai thác firing độc lập nhưng phải xét dependency, resource constraints, output reservation và trạng thái actor.
- **Tăng processor không tự tăng throughput.** Đường găng, actor chậm, chu trình, memory bandwidth và communication có thể là bottleneck.
- `CompletableFuture` giúp ghép dependency một kết quả; Reactive Streams cung cấp demand động. Không API nào tự động thay thế phân tích repetition vector và buffer của SDF.

Khi tối ưu một graph SDF, hãy đi theo thứ tự **cân bằng rates → tìm repetition vector → sinh lịch → mô phỏng buffer → khai thác song song → đo throughput**. Cách làm này giữ cho mọi tối ưu về tốc độ và bộ nhớ dựa trên cùng một hợp đồng token, đồng thời giúp phát hiện sớm lịch không hợp lệ hoặc hiện thực vượt capacity.
