# Chu kỳ hàng đợi và nguy cơ bế tắc do giới hạn dung lượng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao **queue hữu hạn** có thể tạo phụ thuộc ngược từ producer sang consumer khi queue đầy.
- Mô hình hóa **chu kỳ chờ (wait-for cycle)** giữa các actor, channel và tài nguyên đang bị giữ.
- Phân biệt deadlock do thiếu token đầu vào với deadlock do không còn chỗ ghi vào buffer.
- Phân tích vai trò của **initial tokens**, thứ tự đọc/ghi, atomic firing và sức chứa channel trong mạng dataflow có chu trình.
- Tính lượng token cực đại theo một lịch firing và chọn capacity đủ để lịch đó tiến triển.
- Thiết kế backpressure, output-space reservation, lịch tĩnh, timeout, cancellation và chính sách phục hồi phù hợp.
- Hiểu vì sao tăng dung lượng queue chỉ hấp thụ burst trong thời gian hữu hạn và không tự giải quyết chênh lệch tốc độ kéo dài.
- Hiện thực ví dụ Java với `ArrayBlockingQueue`, nhận diện nguy cơ deadlock và kiểm tra thao tác ghi có timeout.

Trong **Dataflow Programming**, producer tạo token và consumer lấy token để xử lý. Khi channel là queue không giới hạn, thao tác ghi trong mô hình lý thuyết có thể tiếp tục mà không phải chờ chỗ trống. Nhưng hệ thống thực tế thường dùng **buffer hữu hạn** để kiểm soát bộ nhớ. Khi queue đầy, producer phải chờ consumer lấy bớt dữ liệu. Nếu consumer cũng đang chờ một producer khác, các phụ thuộc có thể tạo thành chu trình và toàn mạng ngừng tiến triển.

Đây là một nguồn deadlock quan trọng trong pipeline có feedback, nhiều channel hoặc actor giữ token/tài nguyên trong lúc chờ ghi. Muốn tránh nó, cần xem đồng thời **token đầu vào, chỗ trống đầu ra, thứ tự thao tác và dung lượng của toàn chu trình**.

## 1. Từ queue vô hạn đến buffer hữu hạn

Một channel FIFO có thể được mô hình hóa bằng số token đang chờ:

```mermaid
flowchart LR
    P["Producer"] --> Q["FIFO buffer"]
    Q --> C["Consumer"]
    P -.->|"write token"| Q
    C -.->|"read token"| Q
```

Với queue có capacity `K`, số token hiện có `n` phải thỏa:

\[
0 \le n \le K
\]

Hai điều kiện cơ bản:

- **Read:** chỉ thực hiện được khi `n > 0`; đọc một token làm `n` giảm 1.
- **Write:** chỉ thực hiện được khi `n < K`; ghi một token làm `n` tăng 1.

Nếu queue rỗng, consumer có thể chờ dữ liệu. Nếu queue đầy, producer có thể chờ chỗ trống. Với buffer hữu hạn, **cả đọc và ghi đều có thể bị chặn**.

### 1.1. Hai loại chờ khác nhau

| Trạng thái | Task đang chờ điều gì? | Ai có thể làm nó tiếp tục? |
| --- | --- | --- |
| Blocked on read | Chưa có đủ token đầu vào | Producer của channel phải ghi thêm token |
| Blocked on write | Không còn chỗ trống ở channel đầu ra | Consumer của channel phải đọc bớt token |
| Waiting for resource | Chưa lấy được lock, permit hoặc connection | Task đang giữ tài nguyên phải release hoặc scheduler cấp slot |
| Waiting for dependency | Chưa có kết quả từ task upstream | Task phụ thuộc phải hoàn tất |

Khi debug, cần ghi nhận rõ task đang chờ **đọc**, **ghi** hay **tài nguyên**. Một thông báo chung như “queue wait” không đủ để xác định hướng phụ thuộc.

### 1.2. Vì sao queue đầy tạo phụ thuộc ngược?

Trong đồ thị dữ liệu, ta thường thấy cạnh `Producer → Consumer`: dữ liệu đi từ producer sang consumer. Nhưng khi queue đầy, producer chỉ có thể tiếp tục nếu consumer đọc dữ liệu. Vì vậy xuất hiện một quan hệ điều khiển ngược:

```mermaid
flowchart LR
    P["Producer"] -->|"data"| Q["Full queue"]
    Q -->|"data"| C["Consumer"]
    C -.->|"must read to free space"| P
```

Quan hệ ngược này là nền tảng của **backpressure**. Backpressure có thể hoạt động đúng và giúp mạng ổn định; nó trở thành vấn đề khi các actor bị chặn theo một chu trình mà không còn actor nào có thể giải phóng buffer.

## 2. Chu kỳ chờ và wait-for graph

Một mạng dataflow có chu trình khi các channel và actor nối lại thành vòng. Chu trình dữ liệu không tự động là deadlock: nếu có token khởi tạo và actor tiếp tục tiêu thụ/sản xuất đúng cách, dữ liệu có thể luân chuyển liên tục.

Deadlock xuất hiện khi trạng thái hiện tại tạo ra một chu kỳ chờ mà không có thao tác nào có thể hoàn tất để phá chu kỳ đó.

### 2.1. Ví dụ hai actor và hai queue đầy

Xét hai channel:

- `A_to_B`: từ actor A sang B, capacity 1.
- `B_to_A`: từ actor B sang A, capacity 1.

Giả sử mỗi channel đang chứa một token. Hai actor có thứ tự thao tác:

```text
A: ghi token mới vào A_to_B, sau đó đọc B_to_A
B: ghi token mới vào B_to_A, sau đó đọc A_to_B
```

Vì cả hai queue đang đầy:

- A bị chặn khi ghi `A_to_B`; A chưa đi đến bước đọc `B_to_A`.
- B bị chặn khi ghi `B_to_A`; B chưa đi đến bước đọc `A_to_B`.
- Chỉ B mới đọc được `A_to_B`, nhưng B đang chờ A.
- Chỉ A mới đọc được `B_to_A`, nhưng A đang chờ B.

```mermaid
flowchart LR
    A["Actor A\nblocked writing A_to_B"] -->|"needs B to read"| BQ["A_to_B full"]
    B["Actor B\nblocked writing B_to_A"] -->|"needs A to read"| AQ["B_to_A full"]
    BQ --> B
    AQ --> A
```

Ta có chu kỳ chờ:

\[
A \rightarrow B \rightarrow A
\]

Không actor nào có thể tiếp tục để đọc queue và giải phóng chỗ. Đây là deadlock do **buffer đầy kết hợp với thứ tự thao tác ghi trước đọc**.

### 2.2. Wait-for graph tổng quát

Wait-for graph biểu diễn task nào đang chờ task hoặc tài nguyên nào:

- Một nút là actor/task hoặc tài nguyên.
- Cạnh `T1 → T2` nghĩa là T1 cần T2 thực hiện hành động hoặc release tài nguyên để tiếp tục.
- Một chu trình chờ có thể chỉ ra deadlock nếu mọi cạnh trong chu trình đều là điều kiện cần và không có cơ chế phá chờ.

Ví dụ với ba actor:

```mermaid
flowchart LR
    A["A chờ channel X"] --> B["B phải đọc X"]
    B --> C["C phải giải phóng Y"]
    C --> A["A phải đọc Y"]
```

Trong thực tế, phải phân biệt **chu trình chờ thật** với chu trình trong đồ thị dữ liệu. Một vòng dữ liệu có thể tiến triển nhờ token khởi tạo; một wait-for cycle có nghĩa các thao tác tiếp theo hiện đang bị chặn bởi nhau.

## 3. Phân biệt deadlock do thiếu token và do đầy buffer

Hai trạng thái đều có thể khiến actor không chạy được, nhưng nguyên nhân và cách khắc phục khác nhau.

| Tình huống | Điều kiện chặn | Cách phá chờ thường gặp |
| --- | --- | --- |
| Thiếu token đầu vào | Actor cần đọc `c` token nhưng queue có ít hơn `c` | Producer tạo token, khởi tạo delay token, sửa logic hoặc phát hiện nguồn kết thúc |
| Đầy buffer đầu ra | Actor cần ghi `p` token nhưng queue không còn đủ chỗ | Consumer đọc bớt, tăng capacity, thay đổi lịch hoặc reservation |
| Giữ token trong khi chờ ghi | Actor đã lấy một phần đầu vào rồi bị chặn khi ghi | Điều chỉnh firing/atomicity, cấp chỗ trước, hoặc thiết kế rollback an toàn |
| Chờ tài nguyên ngoài | Actor giữ queue/token nhưng chờ lock, permit hoặc connection | Thay thứ tự acquire, giảm thời gian giữ, tách giai đoạn |

### 3.1. Thiếu token đầu vào

Trong một vòng feedback, A chờ token từ B và B chờ token từ A. Nếu cả hai channel ban đầu rỗng và actor chỉ đọc trước khi ghi, không actor nào có thể bắt đầu. Có thể cần **initial token** để khởi tạo chu trình.

```mermaid
flowchart LR
    A["A: read B_to_A"] --> B["B: read A_to_B"]
    B --> A
    NOTE["Cả hai channel rỗng"] -.-> A
```

### 3.2. Đầy buffer đầu ra

Ngược lại, khi channel đã đầy, actor có thể không ghi được dù đầu vào đã sẵn sàng. Thêm initial token có thể làm tình hình xấu hơn nếu token đó chiếm chỗ trong buffer và actor cần ghi trước khi đọc. Do đó không nên dùng một quy tắc “thêm token để phá mọi deadlock”. Phải xác định actor đang chờ đọc hay chờ ghi.

### 3.3. Deadlock không giống backpressure bình thường

Backpressure bình thường làm producer chậm lại khi consumer không theo kịp, nhưng consumer vẫn tiếp tục đọc khi được lập lịch. Deadlock xảy ra khi mọi thao tác có khả năng giải phóng tài nguyên đều bị chặn bởi một thao tác khác trong cùng chu trình.

Một queue đầy không tự chứng minh deadlock. Nếu consumer còn chạy và đọc được token, producer chỉ đang bị điều tiết tạm thời. Cần kiểm tra **khả năng tiến triển của toàn mạng**, không chỉ một snapshot queue.

## 4. Thứ tự đọc/ghi và atomic firing

Thứ tự thao tác trong actor ảnh hưởng khả năng tiến triển với buffer hữu hạn.

### 4.1. Ghi trước rồi mới đọc

```text
produce output token(s)
consume input token(s)
```

Nếu output channel đầy, actor có thể bị chặn trước khi đọc input. Nếu input đang giữ token cần thiết để một actor khác tiến triển, việc ghi trước có thể tạo chu kỳ chờ.

### 4.2. Đọc trước rồi mới ghi

```text
consume input token(s)
produce output token(s)
```

Cách này có thể giải phóng input channel sớm, giúp upstream tiếp tục. Nhưng nếu actor lấy token khỏi input rồi bị chặn khi ghi output, nó đang giữ dữ liệu trong state nội bộ. Nếu actor không thể rollback hoặc lưu state an toàn, retry/cancel có thể làm mất token hoặc phát trùng.

### 4.3. Atomic firing và reservation

Một mô hình runtime có thể xem firing là nguyên tử: chỉ bắt đầu khi đủ token đầu vào và có thể bảo đảm đủ chỗ cho toàn bộ output. Khi đó scheduler cần kiểm tra:

\[
InputTokens_e \ge c_e \quad \text{với mọi input } e
\]

và

\[
FreeSlots_e \ge p_e \quad \text{với mọi output } e
\]

trước khi cấp firing. Nếu có nhiều output channel, phải đảm bảo việc reservation được thực hiện nhất quán; không giữ chỗ ở một channel vô thời hạn trong khi chờ channel khác.

Atomic reservation giúp tránh firing nửa chừng, nhưng cần scheduler hoặc channel hỗ trợ cơ chế đặt chỗ. Nó cũng không tự bảo đảm deadlock-free nếu đồ thị có chu trình và marking ban đầu không cho phép bất kỳ firing nào.

### 4.4. Không thể luôn “đọc trước” như một cách sửa

Đọc trước có thể giảm áp lực lên input queue, nhưng có thể tăng state nội bộ và làm mất khả năng rollback. Nếu actor đọc token rồi chờ vô hạn ở output, token đã rời queue nhưng chưa tạo được kết quả downstream. Vì vậy cần thiết kế **transaction boundary** cho firing: token được tiêu thụ khi nào, output được commit khi nào và điều gì xảy ra khi task lỗi giữa chừng.

## 5. Dung lượng queue và phân tích lịch

Với một lịch firing đã biết, ta có thể tính số token trên mỗi channel sau từng bước. Capacity phải đủ lớn để chứa số token cực đại theo lịch đó.

Gọi:

- `M_e(0)`: số token ban đầu trên channel `e`.
- `p_e`: số token producer tạo trong một firing.
- `c_e`: số token consumer lấy trong một firing.
- `M_e(k)`: số token sau bước firing thứ `k`.

Nếu bước `k` là producer firing:

\[
M_e(k+1)=M_e(k)+p_e
\]

Nếu bước `k` là consumer firing:

\[
M_e(k+1)=M_e(k)-c_e
\]

Capacity tối thiểu để thực hiện lịch:

\[
K_e \ge \max_k M_e(k)
\]

Đây là điều kiện theo **lịch cụ thể**. Lịch khác có thể có peak khác dù tổng số token được sản xuất/tiêu thụ trong một chu kỳ giống nhau.

### 5.1. Ví dụ một producer và một consumer

Actor A sản xuất 2 token mỗi lần; B tiêu thụ 3 token mỗi lần. Repetition vector nhỏ nhất là:

\[
q_A=3,\quad q_B=2
\]

Với marking ban đầu 0, lịch:

```text
A, A, B, A, B
```

cho diễn tiến:

| Bước | Firing | Token sau bước |
| ---: | --- | ---: |
| 0 | Initial | 0 |
| 1 | A: +2 | 2 |
| 2 | A: +2 | 4 |
| 3 | B: -3 | 1 |
| 4 | A: +2 | 3 |
| 5 | B: -3 | 0 |

Peak buffer là 4 token. Nếu capacity chỉ bằng 3, lịch này không thể thực hiện nguyên vẹn vì lần A thứ hai cần ghi 2 token trong khi chỉ còn 1 slot. Có thể đổi lịch? Từ marking 0, B không đủ 3 token sau lần A đầu tiên, nên A phải firing lần hai; với output production 2 token và capacity 3, actor có thể bị chặn nếu không có cơ chế tách firing hoặc consumer có thể đọc token từng phần. Nếu actor firing nguyên tử và cần ghi đủ 2 token, capacity 3 vẫn đủ ở lần A thứ hai khi marking 2? Không: free slots là 1, nên không đủ 2; đây là điểm phải kiểm tra theo atomic firing. Lịch cần capacity 4 để actor A hoàn tất firing thứ hai trước khi B chạy.

### 5.2. Capacity phụ thuộc vào atomicity của thao tác ghi

Nếu producer ghi từng token độc lập, với capacity 3 và đang có 2 token, nó có thể ghi thêm một token, consumer có thể đọc một token rồi producer ghi token thứ hai. Nhưng khi đó actor firing bị xen kẽ với consumer và trạng thái firing không còn nguyên tử ở mức channel.

Nếu runtime yêu cầu **một firing phải reserve đủ 2 output slots trước khi bắt đầu**, capacity 4 là cần thiết cho lịch nêu trên. Vì vậy, khi tính buffer, phải nêu rõ actor được phép phát từng token hay cần cấp chỗ cho toàn bộ batch output trong một firing.

### 5.3. Buffer sizing không chỉ là số token

Nếu token có kích thước thay đổi, capacity theo số phần tử chưa đủ để giới hạn bộ nhớ. Ví dụ queue capacity 1.000 token nhưng mỗi token có thể từ 1 KiB đến 20 MiB thì mức sử dụng bộ nhớ rất khác nhau. Có thể cần giới hạn đồng thời:

- Số lượng token.
- Tổng byte được giữ.
- Số request/record đang in-flight.
- Tuổi token tối đa.
- Số buffer native/GPU đang được mượn.

## 6. Ví dụ Java: bounded queue và chu kỳ chờ

Ví dụ sau mô phỏng hai actor cùng ghi trước rồi mới đọc. Mỗi channel có capacity 1 và ban đầu đã đầy. Hai lần `offer` có timeout cho thấy cả hai actor đều không thể ghi; trong triển khai dùng `put()` không timeout, cả hai thread sẽ chờ vô hạn nếu không có hành động bên ngoài can thiệp.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BoundedCycleDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> aToB = new ArrayBlockingQueue<>(1);
        BlockingQueue<Integer> bToA = new ArrayBlockingQueue<>(1);

        // Initial marking: cả hai channel đều đầy.
        aToB.put(100);
        bToA.put(200);

        Thread actorA = new Thread(() -> {
            try {
                boolean written = bToA.offer(201, 200, TimeUnit.MILLISECONDS);
                System.out.println("A write to B->A channel: " + written);
                if (written) {
                    int input = aToB.take();
                    System.out.println("A consumed " + input);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread actorB = new Thread(() -> {
            try {
                boolean written = aToB.offer(101, 200, TimeUnit.MILLISECONDS);
                System.out.println("B write to A->B channel: " + written);
                if (written) {
                    int input = bToA.take();
                    System.out.println("B consumed " + input);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        actorA.start();
        actorB.start();
        actorA.join();
        actorB.join();

        System.out.println("aToB size=" + aToB.size());
        System.out.println("bToA size=" + bToA.size());
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac BoundedCycleDemo.java
java BoundedCycleDemo
```

Hai phép `offer` có thể trả về `false` vì queue đích đang đầy. Thứ tự log có thể khác nhau, nhưng cả hai queue vẫn giữ token ban đầu. Ví dụ dùng timeout để chương trình kết thúc và quan sát được tình trạng chặn; nếu thay `offer(..., timeout, ...)` bằng `put(...)`, cả hai actor sẽ chờ mãi trong tình huống này.

**Giới hạn:** đây là mô phỏng có chủ đích cho thứ tự write-before-read và initial marking đầy. Nó minh họa một chu kỳ chờ cụ thể, không chứng minh mọi mạng dùng `ArrayBlockingQueue` đều deadlock. Nếu actor đọc trước, có lịch khác, hoặc có consumer thứ ba, mạng có thể tiến triển.

## 7. Cách phòng tránh deadlock do buffer hữu hạn

Không có một biện pháp duy nhất áp dụng cho mọi topology. Thường cần phối hợp phân tích lịch, capacity và quy tắc acquire/consume.

### 7.1. Phân tích lịch trước khi chọn capacity

Với SDF hoặc graph có rate cố định:

1. Tính repetition vector.
2. Tìm admissible schedule từ initial marking.
3. Mô phỏng token count sau từng firing.
4. Tính peak occupancy trên từng channel.
5. Xác nhận mọi firing có đủ input token và output capacity theo atomicity đã chọn.
6. Kiểm tra chu kỳ lặp lại có đưa marking về trạng thái mong muốn.

Nếu dùng lịch tĩnh, có thể đặt capacity theo peak đã phân tích. Nếu dùng scheduler động, cần đảm bảo mọi lịch runtime có thể chọn đều nằm trong vùng an toàn, hoặc runtime phải kiểm tra output capacity trước mỗi firing.

### 7.2. Output-space reservation

Trước khi actor bắt đầu firing, scheduler có thể đặt chỗ cho toàn bộ output cần tạo. Chỉ khi đủ token đầu vào và đủ output slots, firing mới được dispatch.

Ưu điểm:

- Tránh actor tiêu thụ input rồi bị kẹt giữa chừng khi ghi output.
- Có thể bảo đảm firing hoàn tất theo hợp đồng atomic.
- Làm điều kiện readiness rõ ràng hơn.

Đánh đổi:

- Reservation có thể giữ slot trong lúc actor chưa chạy, làm giảm utilization.
- Nhiều actor cùng reserve một phần tài nguyên có thể gây hold-and-wait nếu reservation không nguyên tử.
- Scheduler cần biết production rate trước; với dynamic rate, phải dùng upper bound hoặc cơ chế reservation mở rộng.

### 7.3. Thay đổi thứ tự firing

Nếu consumer chạy sớm hơn, nó có thể giải phóng buffer cho producer. Trong ví dụ A-B ở trên, lịch `A, A, B, A, B` giúp consumer B lấy token trước khi A tiếp tục sản xuất lần cuối, giảm peak so với chạy hết producer trước.

Tuy nhiên, lịch chỉ có thể chọn actor đã đủ input token. Không thể yêu cầu consumer chạy khi queue chưa đủ số token mà nó cần. Vì vậy thứ tự firing phải được phân tích cùng production/consumption rate.

### 7.4. Initial tokens và delay

Trong feedback cycle, initial token có thể khởi động actor đang chờ đọc. Nhưng thêm token cũng làm tăng occupancy ban đầu và giảm free slots. Hãy kiểm tra cả hai điều kiện:

- Có đủ initial token để ít nhất một actor firing được không?
- Có đủ output capacity để actor đó hoàn tất firing không?

Initial tokens giải quyết một số deadlock do thiếu dữ liệu; chúng không tự giải quyết deadlock do buffer đầy.

### 7.5. Tránh giữ input khi chờ output

Một actor có thể:

- Reserve output trước khi consume input.
- Consume input vào vùng state tạm có giới hạn, sau đó retry output và bảo đảm không mất dữ liệu.
- Dùng transaction hoặc commit protocol để input chỉ được xác nhận đã tiêu thụ khi output được commit.
- Tách actor thành các giai đoạn nhỏ hơn để không giữ nhiều token trong lúc chờ.

Mỗi cách có trade-off. Reserve trước cần quản lý capacity; giữ state tạm cần giới hạn bộ nhớ và phục hồi; transaction cần đảm bảo commit/rollback; chia nhỏ actor có thể thêm queue và overhead.

## 8. Backpressure, overflow và deadlock

Backpressure là cách điều tiết producer khi downstream không theo kịp. Nó có thể ngăn queue tăng vô hạn, nhưng cần phân biệt với deadlock.

| Cơ chế | Khi queue đầy | Tác động đến dữ liệu | Nguy cơ cần xem xét |
| --- | --- | --- | --- |
| Blocking write | Producer chờ consumer đọc | Giữ đủ dữ liệu nếu chờ thành công | Chu kỳ blocking có thể deadlock |
| Reject | Từ chối token mới | Caller phải retry hoặc xử lý lỗi | Retry đồng loạt có thể tạo thundering herd |
| Drop latest | Bỏ token mới | Mất cập nhật mới nhất | Có thể làm mất sự kiện bắt buộc |
| Drop oldest | Bỏ token cũ | Giữ dữ liệu mới hơn | Có thể phá thứ tự/lịch sử |
| Coalesce | Hợp nhất nhiều token thành snapshot | Không còn từng sự kiện riêng lẻ | Chỉ phù hợp dữ liệu có thể gộp |
| Durable spill | Ghi backlog ra log/đĩa | Giữ dữ liệu lâu hơn | Cần quản lý disk capacity, retention và replay |

### 8.1. Queue lớn hơn không phải cách chữa lâu dài

Nếu producer phát `λ` token/giây và consumer xử lý `μ` token/giây, với `λ > μ`, backlog tăng xấp xỉ:

\[
Backlog(t)=Backlog(0)+(\lambda-\mu)t
\]

Giả sử producer phát 1.000 token/giây, consumer xử lý 700 token/giây. Chênh lệch là 300 token/giây. Buffer 6.000 slot chỉ hấp thụ được khoảng 20 giây mất cân bằng nếu ban đầu rỗng và không có burst khác. Sau đó producer vẫn phải bị chặn, dữ liệu phải được lưu bền, năng lực consumer phải tăng hoặc phải áp dụng chính sách bỏ/gộp dữ liệu.

### 8.2. Backpressure trong chu trình

Trong một DAG không có chu trình, backpressure thường lan ngược từ sink về source và có thể làm pipeline chậm lại. Trong một graph có feedback, backpressure có thể đi vòng trở lại actor đang cần chính channel đó để tiến triển. Vì vậy, cần phân tích **toàn bộ chu trình**, không chỉ một queue đầy riêng lẻ.

## 9. Deadlock prevention, avoidance và detection

Ba nhóm kỹ thuật giải quyết vấn đề ở những thời điểm khác nhau:

| Nhóm | Thời điểm | Cách làm |
| --- | --- | --- |
| **Prevention** | Khi thiết kế | Phá một điều kiện cần của deadlock, chẳng hạn thống nhất thứ tự acquire hoặc không giữ input khi chờ output |
| **Avoidance** | Trước khi cấp firing/tài nguyên | Chỉ cho phép bước chuyển trạng thái nếu trạng thái sau vẫn an toàn theo mô hình đã biết |
| **Detection and recovery** | Khi đang chạy | Phát hiện wait-for cycle hoặc không tiến triển, rồi hủy/retry/rollback hoặc tái lập lịch |

### 9.1. Prevention

- Quy định thứ tự acquire tài nguyên và thứ tự truy cập channel nhất quán.
- Tránh hold-and-wait: không giữ tài nguyên này trong lúc chờ tài nguyên khác nếu có thể.
- Đặt giới hạn cho state tạm và số token actor được giữ.
- Thiết kế feedback cycle có initial marking và firing order hợp lệ.
- Tách queue theo partition khi việc cô lập giúp phá phụ thuộc vòng.

### 9.2. Avoidance

Nếu scheduler biết resource demand và trạng thái queue, nó có thể chỉ cấp firing khi sau firing vẫn còn một chuỗi bước có thể hoàn tất. Ý tưởng này tương tự kiểm tra trạng thái an toàn trong resource allocation. Với SDF nhỏ, mô phỏng marking và kiểm tra output capacity là cách thực tế. Với graph động lớn, việc chứng minh trạng thái an toàn có thể tốn kém hoặc không khả thi nếu rate không biết trước.

### 9.3. Detection và recovery

Có thể phát hiện tình trạng không tiến triển bằng cách theo dõi:

- Task nào blocked on read, blocked on write hoặc blocked on resource.
- Channel nào full/empty và actor nào là consumer/producer tương ứng.
- Wait-for graph có chu trình hay không.
- Thời gian từ lần cuối một token được consume/produce.
- Queue depth không đổi trong thời gian dài dù còn công việc.
- Task nào giữ token hoặc reservation lâu bất thường.

Khi phát hiện, hệ thống có thể cancel một firing, release reservation, khôi phục từ checkpoint, thay đổi lịch hoặc chuyển dữ liệu sang durable queue. **Không nên tự động drop token** nếu chưa xác định được tác động nghiệp vụ.

## 10. Timeout và cancellation: thoát chờ nhưng phải giữ tính đúng đắn

Timeout có thể giúp một thread không chờ vô hạn, nhưng nó không tự phá mọi deadlock an toàn. Nếu actor đã tiêu thụ input rồi timeout khi ghi output, cần biết token đó đang ở đâu và có được retry không.

Một hợp đồng xử lý an toàn cần xác định:

1. Input được xem là consumed tại thời điểm đọc khỏi queue hay khi output commit?
2. Nếu output không ghi được, actor giữ input trong state tạm hay đưa trở lại queue?
3. Nếu retry, làm sao tránh phát output trùng?
4. Nếu cancel, reservation và tài nguyên đang giữ được release thế nào?
5. Nếu process chết, checkpoint có đủ thông tin để phục hồi trạng thái firing không?

Với side effect như ghi database hoặc gửi thanh toán, cần transaction, idempotency key, outbox hoặc compensation phù hợp. Timeout chỉ báo rằng thao tác không hoàn tất trong thời hạn; nó không chứng minh side effect chưa xảy ra.

## 11. Java: bounded queue, timeout và xử lý áp lực

Ví dụ dưới đây minh họa producer ghi vào queue capacity 2 và consumer đọc chậm. Producer dùng `offer` với timeout để có thể phát hiện không còn chỗ trong thời hạn, thay vì chờ vô hạn. Trong pipeline thật, timeout cần dẫn đến chính sách rõ như retry có backoff, spill sang durable storage hoặc trả lỗi upstream.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BoundedBackpressureDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take();
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("Consumed " + value);
                    Thread.sleep(700);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread producer = new Thread(() -> {
            try {
                for (int value = 1; value <= 8; value++) {
                    boolean accepted = queue.offer(
                        value, 500, TimeUnit.MILLISECONDS);
                    if (!accepted) {
                        System.out.println("Timed out; apply overload policy for " + value);
                        // Demo: dừng phát; hệ thống thật cần retry/spill/reject rõ ràng.
                        break;
                    }
                    System.out.println("Produced " + value
                        + ", queue size=" + queue.size());
                }

                // Đưa tín hiệu kết thúc vào queue sau khi consumer đã lấy chỗ.
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();
        producer.start();
        producer.join();
        consumer.join();
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac BoundedBackpressureDemo.java
java BoundedBackpressureDemo
```

Consumer xử lý chậm hơn producer, nên queue có thể đầy trong thời gian ngắn. `offer` đợi tối đa 500 ms để có chỗ; nếu hết thời gian, chương trình ghi nhận overload. Đây là backpressure/timeout ở một queue đơn, không phải thuật toán giải deadlock tổng quát.

**Lưu ý về ví dụ:** sentinel `STOP` được gửi sau vòng lặp. Nếu producer bị interrupt hoặc consumer đã dừng bất thường, `queue.put(STOP)` có thể chờ mãi; hệ thống production cần giao thức shutdown/cancellation riêng, bảo đảm producer không chờ một consumer đã chết.

## 12. Quan sát và chẩn đoán chu kỳ queue

Để phát hiện deadlock do buffer hữu hạn, nên theo dõi theo từng channel và actor:

| Metric/trạng thái | Câu hỏi |
| --- | --- |
| `queue_capacity` | Capacity cấu hình là bao nhiêu? |
| `queue_depth` | Queue hiện có bao nhiêu token? |
| `queue_utilization` | Tỷ lệ sử dụng buffer có thường xuyên gần 100% không? |
| `blocked_write_total` | Bao nhiêu lần actor phải chờ chỗ ghi? |
| `blocked_read_total` | Bao nhiêu lần actor chờ token đầu vào? |
| `blocked_duration` | Actor đã chờ bao lâu và đang chờ loại điều kiện nào? |
| `last_progress_timestamp` | Lần cuối có token được consume/produce là khi nào? |
| `in_flight_tokens` | Có bao nhiêu token đang nằm trong queue hoặc state actor? |
| `reservation_count` | Có bao nhiêu output slot đang được reserve? |
| `wait_for_cycle_detected` | Có chu trình chờ trong wait-for graph không? |

Một queue thường xuyên đầy chưa chắc là deadlock; nó có thể chỉ cho thấy downstream đang chậm. Dấu hiệu đáng ngờ hơn là **nhiều actor cùng blocked, không có queue nào thay đổi, không có token nào được consume/produce và wait-for graph chứa chu trình**.

### 12.1. Quy trình điều tra

1. Xác định actor nào đang blocked và thao tác bị chặn là read, write hay resource acquire.
2. Ghi nhận channel đầu vào/đầu ra, token count và capacity.
3. Xác định actor nào có thể giải phóng channel đang đầy hoặc tạo token cho channel đang rỗng.
4. Dựng wait-for graph từ các quan hệ đó.
5. Kiểm tra chu trình và trạng thái token ban đầu.
6. Đối chiếu firing order với production/consumption rate.
7. Kiểm tra có actor giữ token hoặc output reservation trong khi chờ channel khác không.
8. Chọn biện pháp sửa và kiểm thử lại dưới cùng capacity, tải và lịch.

## 13. Quy trình thiết kế buffer hữu hạn an toàn

1. **Vẽ topology:** đánh dấu DAG, feedback cycle, producer/consumer và channel dùng chung.
2. **Ghi rate:** số token mỗi firing và số token initial trên từng channel.
3. **Xác định atomicity:** actor phát từng token hay phải reserve đủ output cho cả firing?
4. **Tính repetition vector** nếu rate cố định và bài toán phù hợp SDF.
5. **Tìm admissible schedule:** kiểm tra đủ input token và đủ output space.
6. **Tính peak occupancy:** mô phỏng marking cho từng lịch ứng viên.
7. **Phân tích chu kỳ chờ:** đặc biệt với feedback và actor có nhiều output.
8. **Đặt capacity và policy:** block, reject, durable spill hoặc drop/coalesce nếu nghiệp vụ cho phép.
9. **Thiết kế phục hồi:** timeout, cancellation, checkpoint, idempotency và cleanup.
10. **Đo dưới tải:** queue depth, blocked duration, throughput, latency và thời gian không tiến triển.

Không nên chọn capacity chỉ theo số token trung bình. Cần tính burst, thời gian consumer có thể ngừng đọc, kích thước payload và số token actor giữ ngoài queue.

## 14. Bài tập thực hành

### Bài 1: nhận diện wait-for cycle

Hai actor A và B nối với hai queue capacity 1. Cả hai queue đều đang chứa một token. A thực hiện `write(A_to_B)` rồi `read(B_to_A)`; B thực hiện `write(B_to_A)` rồi `read(A_to_B)`.

1. Actor nào đang blocked ở thao tác nào?
2. Vì sao không actor nào có thể giải phóng queue?
3. Viết wait-for cycle.

### Bài 2: thiếu token hay đầy buffer?

Một actor cần 2 token đầu vào và muốn phát 1 token đầu ra. Input queue có 1 token, output queue còn 3 chỗ trống.

1. Actor có thể firing không?
2. Đây là blocked-on-read hay blocked-on-write?
3. Tăng capacity output có giúp không?

### Bài 3: tính capacity theo lịch

Actor A sản xuất 2 token mỗi firing, B tiêu thụ 3 token mỗi firing. Marking ban đầu bằng 0 và repetition vector là `(qA=3, qB=2)`.

1. Với lịch `A, A, B, A, B`, tính token count sau từng bước và peak.
2. Nếu actor A phải reserve đủ 2 output slots cho mỗi firing, capacity 3 có đủ để thực hiện lịch này không?
3. Vì sao kết quả khác với trường hợp producer ghi từng token độc lập?

### Bài 4: initial token trong feedback cycle

Hai actor P và Q đều đọc input trước khi ghi output. Hai channel nối thành vòng và ban đầu rỗng.

1. Vì sao mạng không thể bắt đầu?
2. Một initial token có thể giúp gì?
3. Vì sao không nên thêm token tùy ý khi channel đã gần đầy?

### Bài 5: chọn chính sách overload

Một pipeline có hai nhánh:

- Nhánh ledger phải giữ mọi giao dịch.
- Nhánh dashboard chỉ cần trạng thái mới nhất theo tài khoản.

Hãy chọn chính sách khi buffer đầy cho mỗi nhánh và giải thích vì sao một chính sách drop chung không phù hợp.

### Bài 6: chẩn đoán deadlock

Một log vận hành cho thấy queue X và Y đều full, actor A blocked khi ghi X, actor B blocked khi ghi Y, không có token nào được consume trong 15 giây.

1. Cần thu thập thêm thông tin nào để dựng wait-for graph?
2. Làm sao phân biệt deadlock với consumer chỉ bị chậm tạm thời?
3. Nêu hai biện pháp phòng ngừa có thể áp dụng ở scheduler hoặc thiết kế actor.

### Đáp án tham khảo

- **Bài 1:** A blocked khi ghi A→B vì queue đã đầy; B blocked khi ghi B→A. A cần B đọc A→B, B cần A đọc B→A, tạo chu trình `A → B → A`. Không actor nào đi tới thao tác read nên không có chỗ được giải phóng.
- **Bài 2:** Không firing được vì input chỉ có 1 token trong khi cần 2. Đây là blocked-on-read; output còn chỗ nên tăng capacity output không giúp.
- **Bài 3:** Token count lần lượt `0 → 2 → 4 → 1 → 3 → 0`; peak là 4. Nếu firing A cần reserve đủ 2 slot, capacity 3 không đủ ở lần A thứ hai khi queue đang có 2 token, vì chỉ còn 1 slot. Nếu ghi từng token và cho phép consumer xen kẽ đọc, có thể giải phóng chỗ giữa hai lần ghi, nhưng đó là semantics thực thi khác và cần xử lý firing không nguyên tử.
- **Bài 4:** Cả P và Q chờ đọc channel rỗng nên không actor nào phát token đầu tiên. Một token khởi tạo có thể cho phép một actor bắt đầu và kích hoạt actor kia. Nhưng token cũng chiếm capacity; phải kiểm tra output space và ý nghĩa giá trị khởi tạo.
- **Bài 5:** Ledger nên block/backpressure hoặc spill sang durable log, tuyệt đối không tự drop giao dịch. Dashboard có thể coalesce/latest-value theo tài khoản hoặc drop-oldest nếu mỗi snapshot mới thay thế đầy đủ snapshot cũ. Chính sách phụ thuộc semantics của từng nhánh.
- **Bài 6:** Cần biết consumer của X/Y là actor nào, trạng thái read/write của chúng, token đang giữ trong state, output capacity, các lock/resource đang chờ và actor có thể chạy hay không. Deadlock có wait-for cycle không có tiến triển; consumer chậm thường vẫn có thể đọc và queue depth thay đổi. Có thể dùng output reservation/admissible static schedule, thay đổi thứ tự đọc/ghi, hoặc tránh giữ input khi chờ output.

## Tổng kết

Queue hữu hạn giới hạn bộ nhớ nhưng biến thao tác ghi thành một điểm có thể bị chặn. Trong graph có chu trình, actor có thể giữ token hoặc tài nguyên trong khi chờ chỗ ghi ở channel khác, tạo **wait-for cycle** và deadlock. Cần phân biệt chờ thiếu input với chờ output đầy, xác định atomicity của firing và tính capacity theo lịch thực thi. Initial token có thể khởi động feedback cycle nhưng cũng chiếm buffer; tăng queue chỉ hấp thụ burst chứ không giải quyết quá tải kéo dài. Thiết kế an toàn kết hợp phân tích lịch, output-space reservation, backpressure, timeout/cancellation có cleanup, chính sách overflow theo nghiệp vụ và quan sát blocked actor cùng queue state.
