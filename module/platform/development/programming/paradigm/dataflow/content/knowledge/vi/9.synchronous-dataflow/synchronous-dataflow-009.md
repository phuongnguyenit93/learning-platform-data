# Tính kích thước bộ đệm theo lịch thực thi

## Mục tiêu bài học

Trong **Synchronous Dataflow (SDF)**, mỗi actor tiêu thụ và sản xuất một số token cố định trên từng cổng ở mỗi lần firing. Nhờ biết trước tốc độ token, ta có thể tính số lần mỗi actor cần chạy trong một chu kỳ và phân tích lượng token tồn đọng trên từng kênh FIFO.

Kích thước bộ đệm (buffer capacity) phụ thuộc vào **thứ tự firing**. Hai lịch có thể thực hiện cùng số lần mỗi actor, tạo cùng kết quả dữ liệu, nhưng yêu cầu dung lượng FIFO khác nhau. Vì vậy, thiết kế SDF cần kết hợp phương trình cân bằng token với việc chọn và phân tích lịch thực thi.

Sau bài học, người học có thể:

- Xác định tốc độ sản xuất/tiêu thụ token trên từng cạnh SDF.
- Tính repetition vector (vector số lần firing) từ các phương trình cân bằng.
- Mô phỏng occupancy của từng FIFO theo từng bước trong một lịch.
- Tính dung lượng tối thiểu cho **một lịch cụ thể** và so sánh các lịch khác nhau.
- Phân biệt cân bằng token, lịch khả thi, giới hạn bộ đệm và khả năng tiến triển.
- Hiểu ảnh hưởng của lịch tuần tự, lịch song song, initial tokens và backpressure.
- Viết chương trình Java để kiểm tra occupancy và capacity trước khi triển khai pipeline.

## 1. Buffer trong mô hình SDF

Một đồ thị SDF gồm các actor nối với nhau bằng các kênh FIFO. Mỗi lần actor firing, nó đọc và ghi số token đã được xác định trước:

~~~mermaid
flowchart LR
    A["Actor A<br/>produce p tokens"] -->|"FIFO e"| B["Actor B<br/>consume c tokens"]
~~~

Ví dụ, nếu A sản xuất 2 token trên cạnh e trong mỗi firing và B tiêu thụ 3 token trong mỗi firing:

- Mỗi lần A chạy, occupancy của e tăng 2.
- Mỗi lần B chạy, occupancy của e giảm 3.
- B chỉ được firing khi e có ít nhất 3 token.
- Nếu e có capacity hữu hạn, A chỉ được firing khi việc sản xuất 2 token không làm occupancy vượt capacity.

**Buffer** là nơi lưu token đang chờ được tiêu thụ. Kích thước buffer thường được đo bằng số token; nếu payload token có kích thước khác nhau, phải quy đổi thêm sang byte để ước lượng RAM.

### Các đại lượng cần phân biệt

| Đại lượng | Ý nghĩa |
|---|---|
| Production rate p | Số token actor ghi lên một cạnh trong một firing |
| Consumption rate c | Số token actor đọc từ một cạnh trong một firing |
| Initial tokens d | Số token có sẵn trên cạnh trước khi lịch bắt đầu |
| Occupancy q(t) | Số token hiện có trong FIFO tại thời điểm/bước t |
| Capacity C | Số token tối đa FIFO có thể giữ |
| Repetition count r(v) | Số lần actor v firing trong một lần lặp của lịch |
| Schedule | Thứ tự firing của các actor |

Không được nhầm production rate với tốc độ token/giây. Rate trong SDF là **số token trên mỗi firing**; thời gian thực thi của actor là một thuộc tính khác.

## 2. Phương trình cân bằng và repetition vector

Xét một cạnh e nối actor u tới actor v:

~~~text
u -- e --> v

u sản xuất p_e token mỗi firing
v tiêu thụ c_e token mỗi firing
~~~

Để sau một chu kỳ toàn đồ thị, số token trên cạnh trở về mức ban đầu, tổng sản xuất phải bằng tổng tiêu thụ:

\[
r(u) \times p_e = r(v) \times c_e
\]

Trong đó r(u) và r(v) là số firing của từng actor trong một lần lặp của lịch. Phương trình này được lập cho **từng cạnh** trong đồ thị.

### Ví dụ một pipeline ba actor

~~~mermaid
flowchart LR
    A["A<br/>produce 2"] -->|"e1"| B["B<br/>consume 3<br/>produce 1"]
    B -->|"e2"| C["C<br/>consume 2"]
~~~

Tốc độ cố định:

| Actor | Cổng | Token mỗi firing |
|---|---|---:|
| A | Sản xuất lên e1 | 2 |
| B | Tiêu thụ từ e1 | 3 |
| B | Sản xuất lên e2 | 1 |
| C | Tiêu thụ từ e2 | 2 |

Trên cạnh e1:

\[
2r(A) = 3r(B)
\]

Trên cạnh e2:

\[
r(B) = 2r(C)
\]

Nghiệm nguyên dương nhỏ nhất:

\[
r(A)=3,\quad r(B)=2,\quad r(C)=1
\]

Vì vậy repetition vector là:

~~~text
r = (3, 2, 1)

A firing 3 lần
B firing 2 lần
C firing 1 lần
~~~

Kiểm tra tổng token:

~~~text
e1: A sản xuất 3 × 2 = 6
    B tiêu thụ 2 × 3 = 6

e2: B sản xuất 2 × 1 = 2
    C tiêu thụ 1 × 2 = 2
~~~

Phương trình cân bằng cho biết **số lần firing cần thiết**, chưa cho biết firing nào phải xảy ra trước và buffer cần bao nhiêu token.

### Khi không có repetition vector nguyên dương

Nếu các phương trình trên một chu trình không tương thích, không tồn tại repetition vector dương thỏa tất cả cạnh. Khi đó graph không có lịch lặp cân bằng theo rate đã khai báo. Cần kiểm tra lại production/consumption rate, cấu trúc cạnh hoặc mô hình actor.

Trong graph có nhiều thành phần độc lập, có thể phân tích từng thành phần liên thông. Một actor không có đường nối với các actor khác cần được xem xét theo contract đầu vào/đầu ra riêng.

## 3. Occupancy theo từng bước của lịch

Với cạnh e, occupancy sau bước thứ k của lịch:

\[
q_e(k) = d_e + P_e(k) - C_e(k)
\]

Trong đó:

- d_e: số initial tokens trên cạnh.
- P_e(k): tổng token đã sản xuất lên cạnh trong k bước đầu.
- C_e(k): tổng token đã tiêu thụ khỏi cạnh trong k bước đầu.

Nếu queue có capacity C_e, mọi tiền tố của lịch phải thỏa:

\[
0 \leq q_e(k) \leq C_e
\]

Điều kiện dưới bảo đảm actor không đọc token chưa có. Điều kiện trên bảo đảm actor không ghi vượt dung lượng buffer.

Với một lịch cụ thể S, capacity tối thiểu theo số token trên cạnh là:

\[
C_{\min}(e,S) = \max_{0 \leq k \leq |S|} q_e(k)
\]

Đỉnh occupancy được tính cả trạng thái ban đầu và sau từng firing. Nếu có initial tokens, chúng cũng chiếm capacity.

### Điều kiện firing

Một actor chỉ có thể firing khi:

1. Mỗi cạnh đầu vào có ít nhất số token actor cần tiêu thụ.
2. Mỗi cạnh đầu ra còn đủ slot cho số token actor sẽ sản xuất, nếu dùng bounded FIFO.
3. Actor đã hoàn thành các điều kiện điều khiển/tài nguyên khác của runtime.

Trong SDF cơ bản, firing được mô hình hóa theo lượng token cố định. Nếu actor có nhiều cổng, phải kiểm tra tất cả cổng đầu vào và đầu ra trước khi cho firing.

## 4. Ví dụ tính capacity theo một lịch

Dùng graph A→B→C ở phần 2:

- A sản xuất 2 token lên e1 mỗi firing.
- B tiêu thụ 3 token từ e1 và sản xuất 1 token lên e2.
- C tiêu thụ 2 token từ e2.
- Ban đầu cả hai FIFO rỗng.
- Repetition vector là (3, 2, 1).

Một lịch firing hợp lệ:

~~~text
S1 = [A, A, B, A, B, C]
~~~

### Theo dõi từng FIFO

| Bước | Firing | Thay đổi e1 (A→B) | Occupancy e1 | Thay đổi e2 (B→C) | Occupancy e2 |
|---:|---|---:|---:|---:|---:|
| 0 | Ban đầu | — | 0 | — | 0 |
| 1 | A₁ | +2 | 2 | 0 | 0 |
| 2 | A₂ | +2 | 4 | 0 | 0 |
| 3 | B₁ | −3 | 1 | +1 | 1 |
| 4 | A₃ | +2 | 3 | 0 | 1 |
| 5 | B₂ | −3 | 0 | +1 | 2 |
| 6 | C₁ | 0 | 0 | −2 | 0 |

Từ bảng:

\[
C_{\min}(e1,S1)=4
\]

\[
C_{\min}(e2,S1)=2
\]

Do đó, với lịch S1, có thể chọn:

~~~text
capacity(e1) = 4 tokens
capacity(e2) = 2 tokens
~~~

Ở cuối lịch:

- A đã firing 3 lần, B firing 2 lần, C firing 1 lần.
- e1 và e2 đều trở về 0 token như trạng thái ban đầu.
- Pha/lần lặp của các actor đã hoàn tất một chu kỳ graph.

Đây là lịch có thể lặp lại nếu dữ liệu đầu vào tiếp tục được cung cấp và các actor đáp ứng tốc độ xử lý.

### Cùng repetition vector, lịch khác, capacity khác

Một lịch khác cũng hợp lệ:

~~~text
S2 = [A, A, A, B, B, C]
~~~

Occupancy trên e1:

~~~text
Ban đầu: 0
A₁:     2
A₂:     4
A₃:     6
B₁:     3
B₂:     0
~~~

Occupancy trên e2:

~~~text
Ban đầu: 0
B₁:     1
B₂:     2
C₁:     0
~~~

Vì vậy:

| Lịch | Capacity e1 tối thiểu | Capacity e2 tối thiểu |
|---|---:|---:|
| S1 = A, A, B, A, B, C | 4 | 2 |
| S2 = A, A, A, B, B, C | 6 | 2 |

Hai lịch có cùng số lần firing và cùng cân bằng token, nhưng S2 cần buffer e1 lớn hơn. Đây là lý do **buffer capacity phụ thuộc lịch**, không chỉ phụ thuộc repetition vector.

Trong ví dụ này, B cần 3 token nên không thể firing sau lần A đầu tiên (mới có 2 token). Bắt buộc phải có hai lần A trước lần B đầu tiên, tạo ít nhất 4 token ở e1. Lịch S1 đạt đúng đỉnh 4, vì vậy capacity 4 là tối thiểu trong các lịch hợp lệ từ trạng thái ban đầu đã cho.

## 5. Lập lịch để giảm bộ nhớ

### Static schedule và dynamic schedule

**Static schedule** xác định trước thứ tự firing, ví dụ S1. Runtime có thể triển khai lịch như một chuỗi thao tác đã được phân tích, giúp tính capacity và giảm chi phí điều phối.

**Dynamic schedule** chọn actor đang sẵn sàng tại runtime. Cách này linh hoạt với tài nguyên và trạng thái, nhưng occupancy có thể phụ thuộc thứ tự scheduler chọn actor. Nếu muốn bảo đảm capacity cố định, cần:

- Giới hạn tập lịch mà scheduler được phép tạo.
- Phân tích worst-case occupancy trong tập lịch đó.
- Hoặc dùng backpressure/blocking để không vượt capacity, đồng thời kiểm tra deadlock/liveness.

### Quy tắc chọn firing

Với graph SDF đơn giản, có thể mô phỏng lịch bằng cách chọn một actor còn lượt firing và đang **enabled**:

~~~text
remaining[v] = repetition count của actor v
occupancy[e] = initial token count của cạnh e

while còn actor có remaining > 0:
    tìm actor v sao cho:
      - mọi input e có occupancy[e] >= consume(v, e)
      - mọi output e có occupancy[e] + produce(v, e) <= capacity[e]

    nếu không có actor nào enabled:
      lịch hiện tại không thể tiến thêm

    firing v:
      trừ token trên các input
      cộng token trên các output
      remaining[v] -= 1

kiểm tra tất cả remaining = 0
kiểm tra occupancy cuối bằng occupancy đầu
~~~

Đây là mô hình kiểm tra một lịch khả thi, không phải chứng minh rằng mọi cách chọn actor đều tốt. Một lựa chọn greedy có thể dẫn tới trạng thái không còn actor enabled dù một lịch khác vẫn tồn tại.

### Tối ưu capacity là một bài toán lập lịch

Có thể đặt mục tiêu:

- Giảm tổng số slot: tổng capacity trên mọi cạnh.
- Giảm đỉnh bộ nhớ byte: xét kích thước token từng cạnh.
- Giữ throughput tối thiểu.
- Giảm số lần producer bị block.
- Hạn chế latency và tránh starvation.

Các mục tiêu có thể xung đột. Lịch tuần tự thường giảm buffer nhưng ít song song; lịch cho nhiều actor chạy sớm có thể tăng throughput nhưng cần nhiều token tồn đọng hơn.

Không có một lịch “tốt nhất” độc lập với mục tiêu. Với hệ thống real-time, latency và deadline có thể quan trọng hơn tổng dung lượng; với pipeline batch, tổng RAM có thể là giới hạn chính.

## 6. Initial tokens và chu trình

Initial tokens là token có sẵn trên cạnh trước khi lịch bắt đầu. Chúng thường được dùng để biểu diễn trạng thái ban đầu hoặc phá vỡ vòng chờ trong graph có feedback.

~~~mermaid
flowchart LR
    A["Actor A"] -->|"e1"| B["Actor B"]
    B -->|"e2: initial token"| A
~~~

Với một cạnh có initial tokens:

\[
q_e(0)=d_e
\]

Capacity phải ít nhất bằng d_e. Sau các firing, occupancy có thể giảm xuống rồi tăng lại; điều kiện cân bằng vẫn yêu cầu tổng sản xuất bằng tổng tiêu thụ trong một lần lặp.

### Ví dụ vòng phản hồi

Hai actor A và B, mỗi actor tiêu thụ 1 token từ đầu vào và sản xuất 1 token ra đầu ra. Một initial token trên cạnh B→A có thể cho phép A firing trước, rồi B, và token tiếp tục luân chuyển.

Nếu cả hai cạnh đều rỗng và cả hai actor đều cần một token trước khi chạy, không actor nào enabled. Không có lịch firing nào bắt đầu được. Repetition vector cân bằng không tự tạo token ban đầu.

### Initial token không phải slot trống

Với capacity 2 và initial token count 2, queue đã đầy lúc khởi động. Một producer muốn ghi thêm token phải chờ consumer giải phóng slot. Nếu consumer cũng đang chờ một hành động khác, có thể xuất hiện deadlock.

Do đó, cần tính cả:

- Initial marking: số token ban đầu.
- Capacity: tổng số token tối đa.
- Thứ tự consume/produce của actor.
- Điều kiện enabled ở từng bước.

## 7. Từ số token sang bộ nhớ thực tế

Buffer trong mô hình SDF được đo bằng token, nhưng hệ thống thực tế tiêu thụ byte. Nếu mỗi token trên cạnh e có kích thước cố định s_e byte:

\[
Memory(e) \approx capacity(e) \times s_e
\]

Ví dụ capacity 4 token, mỗi token 64 KiB:

~~~text
4 × 64 KiB = 256 KiB
~~~

Nếu token có kích thước thay đổi, phải xét phân phối payload hoặc kích thước tối đa được phép. Một capacity 1.000 token không có nghĩa bộ nhớ luôn nhỏ; 1.000 ảnh lớn khác hoàn toàn 1.000 ID số nguyên.

### Các phần bộ nhớ ngoài FIFO

Tổng bộ nhớ pipeline còn có thể gồm:

- Token đã lấy khỏi FIFO nhưng actor chưa xử lý xong.
- Output đang được actor xây dựng trước khi ghi.
- Batch/collection trung gian bên trong actor.
- Retry buffer và dead-letter queue.
- Serialization/network buffers.
- Metadata, object header và cấu trúc hàng đợi.

Vì vậy, tính capacity FIFO là một phần của sizing; không nên dùng nó làm tổng ngân sách RAM mà không cộng các vùng nhớ khác.

### Capacity theo số byte

Nếu cần giới hạn theo byte thay vì số token, phải có cơ chế ước lượng kích thước token trước khi enqueue và đặt chỗ tương ứng. Queue theo số phần tử có thể vẫn vượt RAM nếu payload quá lớn. Với payload lớn, có thể đưa dữ liệu vào object storage và truyền token tham chiếu, kèm chính sách vòng đời và quyền truy cập.

## 8. Backpressure và bounded FIFO

Trong SDF lý thuyết, lịch được phân tích có thể giả định đủ buffer. Khi triển khai bằng FIFO hữu hạn, actor sản xuất phải chờ nếu output queue không còn slot; actor tiêu thụ phải chờ nếu thiếu token.

~~~mermaid
flowchart LR
    P["Producer actor"] --> Q["FIFO<br/>capacity C"]
    Q --> T["Consumer actor"]
    T -.->|"Giải phóng slot"| Q
    Q -.->|"Queue đầy: chặn write"| P
~~~

Đây là backpressure ở mức queue: tốc độ downstream ảnh hưởng ngược đến upstream. Nếu lịch đã được chứng minh có occupancy không vượt capacity, queue sẽ không block vì thiếu slot khi chạy đúng lịch đó. Nếu runtime chọn lịch khác có đỉnh cao hơn, bounded queue có thể chặn producer.

### Không thể giải quyết lệch tốc độ dài hạn bằng cách tăng buffer mãi

Nếu producer tạo 1.000 token/giây còn consumer xử lý 800 token/giây, backlog tăng 200 token/giây. Capacity 20.000 token chỉ trì hoãn thời điểm đầy khoảng 100 giây khi bắt đầu từ rỗng và tốc độ ổn định.

Muốn hệ thống ổn định lâu dài, phải:

- Giảm tốc độ source hoặc phát theo demand.
- Tăng năng lực consumer hoặc thêm worker nếu phép xử lý cho phép song song.
- Chia partition để cân bằng tải.
- Lưu bền backlog ở broker/disk nếu chấp nhận độ trễ và chi phí.
- Dùng drop/reject chỉ khi nghiệp vụ cho phép mất dữ liệu và có đối soát.

### Buffer lớn hơn có luôn tốt hơn?

Buffer lớn giúp hấp thụ burst và giảm blocking ngắn hạn, nhưng:

- Tăng memory footprint.
- Có thể che giấu consumer bị chậm trong thời gian dài.
- Tăng thời gian một token chờ trước khi được xử lý.
- Khi sự cố xảy ra, số dữ liệu cần replay có thể lớn hơn.
- Không sửa được deadlock logic nếu các process chờ nhau theo chu trình.

Capacity cần dựa trên mục tiêu latency, burst, memory budget và lịch được phép, không chỉ chọn một con số lớn để “an toàn”.

## 9. Java 17+: mô phỏng occupancy và capacity

Ví dụ sau mô phỏng lịch S1 của graph A→B→C. Nó theo dõi số token trên hai cạnh, kiểm tra điều kiện input và giới hạn capacity.

~~~java
public class SdfBufferSizing {
    private static final int CAP_E1 = 4;
    private static final int CAP_E2 = 2;

    private int e1 = 0;
    private int e2 = 0;
    private int maxE1 = 0;
    private int maxE2 = 0;

    private void fireA() {
        if (e1 + 2 > CAP_E1) {
            throw new IllegalStateException("e1 buffer is full");
        }
        e1 += 2;
        maxE1 = Math.max(maxE1, e1);
        print("A", "produce 2 on e1");
    }

    private void fireB() {
        if (e1 < 3) {
            throw new IllegalStateException("B needs 3 tokens on e1");
        }
        if (e2 + 1 > CAP_E2) {
            throw new IllegalStateException("e2 buffer is full");
        }
        e1 -= 3;
        e2 += 1;
        maxE2 = Math.max(maxE2, e2);
        print("B", "consume 3 from e1, produce 1 on e2");
    }

    private void fireC() {
        if (e2 < 2) {
            throw new IllegalStateException("C needs 2 tokens on e2");
        }
        e2 -= 2;
        print("C", "consume 2 from e2");
    }

    private void print(String actor, String action) {
        System.out.printf(
            "%s: %s | e1=%d, e2=%d%n",
            actor, action, e1, e2
        );
    }

    public static void main(String[] args) {
        SdfBufferSizing simulation = new SdfBufferSizing();
        String[] schedule = {"A", "A", "B", "A", "B", "C"};

        for (String actor : schedule) {
            switch (actor) {
                case "A" -> simulation.fireA();
                case "B" -> simulation.fireB();
                case "C" -> simulation.fireC();
                default -> throw new IllegalArgumentException(actor);
            }
        }

        if (simulation.e1 != 0 || simulation.e2 != 0) {
            throw new IllegalStateException("Not at initial marking");
        }

        System.out.printf(
            "Required capacities: e1=%d, e2=%d%n",
            simulation.maxE1, simulation.maxE2
        );
    }
}
~~~

Kết quả chính:

~~~text
Required capacities: e1=4, e2=2
~~~

Ví dụ mô phỏng lịch đã chọn, không phải scheduler tự tìm lịch tối ưu. Nếu thay capacity e1 thành 3, lần firing A thứ hai sẽ bị từ chối bởi kiểm tra output capacity; lịch S1 không thể chạy với capacity đó. Nếu thay schedule thành A, A, A, B, B, C, capacity e1=4 cũng không đủ.

Trong runtime thực tế, thay vì ném exception khi queue đầy, actor có thể chờ slot hoặc scheduler có thể chọn actor khác. Khi đó phải quản lý trạng thái pending và tránh chiếm worker trong lúc chờ.

## 10. Kiểm thử lịch và chứng minh giới hạn

### Các invariant cần kiểm tra

Với mỗi cạnh:

- Occupancy không bao giờ âm.
- Occupancy không vượt capacity.
- Cuối một lần lặp, occupancy bằng initial occupancy.
- Tổng số firing của actor đúng repetition vector.

Với toàn graph:

- Mọi actor chỉ firing khi tất cả input cần thiết đã sẵn sàng.
- Mọi output có đủ slot trước khi firing.
- Không actor nào bị bỏ lượt hoặc firing thừa.
- Nếu lịch được lặp, trạng thái token/pha cuối chu kỳ tương thích với trạng thái đầu.

### Các trường hợp biên

1. Initial token count bằng 0 và khác 0.
2. Capacity đúng bằng đỉnh occupancy và nhỏ hơn đỉnh một token.
3. Actor có nhiều input/output.
4. Lịch khác nhau nhưng cùng repetition vector.
5. Actor chạy tuần tự so với chạy đồng thời.
6. Producer tạo burst trong khi consumer bị chậm.
7. Queue đầy khi actor cần ghi nhiều output channel.
8. Actor lỗi sau khi consume nhưng trước khi produce; cần xác định cơ chế transaction/rollback hoặc phục hồi.

### Kiểm thử bằng nhiều lịch

Với graph nhỏ, có thể liệt kê các thứ tự firing thỏa điều kiện enabled và repetition vector để tìm:

- Capacity tối thiểu có thể đạt được.
- Capacity lớn nhất trong tập lịch được phép.
- Trạng thái không còn actor enabled trước khi hoàn thành repetition vector.

Nếu graph lớn, số lịch có thể tăng rất nhanh. Khi đó dùng thuật toán lập lịch SDF hoặc ràng buộc scheduler rõ ràng thay vì thử mọi hoán vị.

### Đừng nhầm capacity tối thiểu với capacity vận hành

`C_min` theo lịch là mức thấp nhất để thực thi lịch đó mà không block do queue đầy. Hệ thống production có thể cần thêm headroom cho:

- Firing song song hoặc nhiều instance actor.
- Token đang được gửi qua mạng nhưng chưa được ghi vào FIFO.
- Buffer nội bộ của thư viện/framework.
- Payload biến thiên và burst ngoài giả định.
- Retry, checkpoint và dữ liệu đang chờ xác nhận.

Nếu muốn giữ đúng mô hình schedule tĩnh, có thể cố định thứ tự firing và capacity đã phân tích. Nếu runtime được phép chạy linh hoạt hơn, cần sizing theo tập lịch và mức concurrency thực tế.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Repetition vector cho biết buffer size | Nó chỉ cho số firing cân bằng | Cần mô phỏng occupancy theo lịch |
| Cùng repetition vector thì capacity giống nhau | Thứ tự firing có thể làm occupancy đỉnh khác | Phân tích từng lịch |
| Chỉ xem occupancy cuối chu kỳ | Buffer có thể đầy ở bước giữa | Kiểm tra mọi prefix của lịch |
| Capacity không cần tính initial token | Token ban đầu đã chiếm slot | Bắt đầu từ q(0)=d |
| Producer và consumer cân bằng trung bình thì buffer nhỏ | Burst vẫn tạo đỉnh occupancy cao | Xét burst và scheduler |
| Tăng capacity luôn sửa deadlock | Deadlock logic hoặc starvation có thể vẫn còn | Phân tích vòng chờ dữ liệu và tài nguyên |
| Số token bằng số byte | Token có thể chứa payload rất lớn | Ước lượng kích thước payload và overhead |
| Một lịch hợp lệ chứng minh mọi lịch đều hợp lệ | Lịch khác có thể vượt capacity hoặc kẹt | Giới hạn scheduler hoặc phân tích tập lịch |
| Buffer đầy chỉ là vấn đề hiệu năng | Blocking có thể thay đổi liveness | Xem capacity là một phần của semantics triển khai |

## 12. Bài tập vận dụng

### Bài 1 — Repetition vector

Graph A→B→C có tốc độ:

~~~text
A produce 4 tokens per firing
B consume 6 tokens from A, produce 2 tokens to C
C consume 3 tokens from B
~~~

Hãy lập phương trình cân bằng và tìm repetition vector nguyên dương nhỏ nhất.

**Gợi ý:** `4r(A)=6r(B)` cho tỷ lệ `r(A):r(B)=3:2`. Thay vào phương trình `2r(B)=3r(C)`, rồi nhân đồng thời các giá trị để có nghiệm nguyên dương nhỏ nhất. Kết quả là `r=(9, 6, 4)`.

### Bài 2 — Tính capacity theo lịch

Cho graph ở phần 4 với repetition vector `(3, 2, 1)`. Hãy tính occupancy của e1/e2 cho lịch:

~~~text
S3 = [A, B, A, A, B, C]
~~~

Lịch này có hợp lệ không? Nếu không, firing nào đầu tiên không thể chạy? Hãy sửa lịch thành một lịch hợp lệ rồi tính capacity tối thiểu cho từng cạnh.

**Gợi ý:** B không thể firing sau A đầu tiên vì e1 chỉ có 2 token, trong khi B cần 3. Vì vậy S3 không hợp lệ ngay tại bước thứ hai.

### Bài 3 — So sánh hai lịch

Với S1 và S2 ở phần 4, tính tổng capacity C(e1)+C(e2) của từng lịch. Lịch nào tiết kiệm buffer hơn? Đổi lại, lịch nào cho phép A chạy liên tiếp nhiều firing hơn?

### Bài 4 — Initial tokens

Một cạnh có 2 initial tokens và actor tiêu thụ 1 token mỗi firing. Capacity là 2. Actor có thể đọc token ngay không? Producer có thể ghi thêm token trước khi consumer đọc không? Giải thích occupancy.

### Bài 5 — Sizing theo byte

Một graph cần capacity 12 token trên một cạnh; payload trung bình 48 KiB nhưng có thể lớn nhất 256 KiB. Hãy ước lượng RAM payload theo kích thước trung bình và theo kích thước tối đa, rồi giải thích vì sao chỉ dùng giá trị trung bình có thể không bảo đảm giới hạn bộ nhớ.

### Bài 6 — Thiết kế runtime

Bạn có 4 producer actor và 2 consumer actor trên một fixed thread pool 4 worker. Producer có thể block khi output queue đầy. Hãy mô tả nguy cơ thread starvation và đề xuất cách tách executor, giới hạn concurrency hoặc dùng demand-based scheduling.

### Checklist trước khi chọn buffer capacity

- Production/consumption rate trên mọi cạnh đã chính xác chưa?
- Repetition vector có nghiệm nguyên dương và đã được kiểm tra trên mọi cạnh chưa?
- Lịch có đủ số firing theo vector và mỗi firing đều enabled không?
- Occupancy đã được tính sau **từng bước** và bao gồm initial tokens chưa?
- Capacity được tính theo lịch cụ thể hay worst-case của tập lịch?
- Có actor chạy đồng thời hoặc nhiều instance làm tăng số token in-flight không?
- Kích thước payload và bộ nhớ ngoài FIFO đã được tính chưa?
- Bounded queue có thể gây deadlock, starvation hoặc tăng latency không?
- Scheduler có giữ đúng lịch đã phân tích, hay có thể chọn thứ tự khác?
- Có metrics và kiểm thử cho queue full, consumer chậm và actor failure không?

Kích thước buffer trong SDF là kết quả của **tốc độ token, repetition vector và lịch firing**. Phương trình cân bằng xác định số lần mỗi actor phải chạy; lịch quyết định token tích tụ ở đâu và cao đến mức nào. Chỉ khi kiểm tra occupancy ở mọi bước, xét initial tokens và các ràng buộc thực thi, ta mới có thể chọn capacity có căn cứ cho pipeline.
