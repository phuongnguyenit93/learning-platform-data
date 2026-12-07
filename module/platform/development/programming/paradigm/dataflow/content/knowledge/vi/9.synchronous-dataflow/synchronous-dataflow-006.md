# Tạo lịch thực thi tuần hoàn

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích mô hình **Synchronous Dataflow (SDF)**: mỗi lần kích hoạt một actor tiêu thụ và sản xuất số token cố định trên từng cạnh.
- Thiết lập phương trình cân bằng tốc độ (*balance equations*) và tính **repetition vector** để biết số lần mỗi actor cần chạy trong một chu kỳ.
- Phân biệt một lịch hợp lệ (*admissible schedule*) với lịch tuần hoàn (*periodic schedule*) có thể lặp lại mà không làm thay đổi trạng thái token ở ranh giới chu kỳ.
- Mô phỏng lượng token trên từng channel khi actor firing, từ đó tính dung lượng buffer cực đại và so sánh các lịch khác nhau.
- Phát hiện lịch không khả thi, thiếu token khởi tạo, deadlock và sự khác biệt giữa tính nhất quán tốc độ với khả năng tiến triển.
- Thiết kế lịch thực thi tĩnh, lịch lặp và cách đưa lịch vào runtime có buffer hữu hạn.
- Nhận diện giới hạn của SDF khi tốc độ phụ thuộc dữ liệu, nhánh điều kiện hoặc tác vụ bất đồng bộ có thời gian thay đổi.

Trong **Dataflow Programming**, đồ thị mô tả các actor và channel truyền dữ liệu. Một câu hỏi quan trọng khi vận hành đồ thị là: **mỗi actor cần chạy bao nhiêu lần và theo thứ tự nào để mạng xử lý được một chu kỳ dữ liệu hoàn chỉnh?** Mô hình **Synchronous Dataflow (SDF)** giúp trả lời câu hỏi này khi số token tiêu thụ và sản xuất của mỗi actor là cố định cho mỗi lần kích hoạt. Từ các tốc độ đó, ta tính số lần firing cần thiết của từng actor, xây dựng lịch thực thi và phân tích lượng buffer cần dùng.

Từ “synchronous” trong SDF nói về **số lượng token được tiêu thụ/sản xuất đã biết tại mỗi lần firing**, không có nghĩa mọi actor phải chạy cùng một thời điểm hoặc theo một xung đồng hồ toàn cục. Các actor có thể chạy bất đồng bộ; lịch chỉ quy định thứ tự hợp lệ giữa những lần firing.

## 1. Actor, channel và tốc độ token cố định

Một đồ thị SDF gồm:

- **Actor:** đơn vị xử lý; mỗi lần firing thực hiện một phép biến đổi xác định.
- **Channel:** FIFO một chiều nối đầu ra của actor này với đầu vào của actor khác.
- **Production rate (p):** số token actor phát lên channel trong một lần firing.
- **Consumption rate (c):** số token actor lấy khỏi channel trong một lần firing.
- **Initial tokens (d):** số token có sẵn trên channel trước khi lịch bắt đầu; thường quan trọng với đồ thị có chu trình phản hồi.

Ví dụ, actor `A` sản xuất 2 token mỗi lần, còn actor `B` tiêu thụ 3 token mỗi lần trên channel nối A đến B:

```mermaid
flowchart LR
    A["Actor A\nproduce 2"] -->|"FIFO channel"| B["Actor B\nconsume 3"]
```

`B` chỉ được firing khi channel có ít nhất 3 token. Sau khi `B` chạy, số token giảm 3. `A` có thể firing độc lập với `B` khi không có phụ thuộc đầu vào, nhưng số token tồn trong channel sẽ thay đổi theo lịch.

### 1.1. Firing là một bước nguyên tử ở mức mô hình

Để phân tích lịch, ta xem một lần firing là một bước logic:

1. Kiểm tra mọi channel đầu vào có đủ số token theo consumption rate.
2. Tiêu thụ số token yêu cầu từ các đầu vào.
3. Thực hiện phép xử lý của actor.
4. Sản xuất số token cố định lên các channel đầu ra.

Trong mô hình SDF cổ điển, số lượng token ở mỗi đầu vào/đầu ra không thay đổi theo giá trị payload. Một actor có thể tính toán giá trị phức tạp, nhưng **số token tiêu thụ và phát ra** của mỗi lần firing đã biết trước.

### 1.2. Lịch firing và marking

**Schedule** là một chuỗi tên actor, trong đó mỗi tên biểu thị một lần firing. **Marking** là số lượng token hiện có trên tất cả channel tại một thời điểm.

Ví dụ:

```text
Initial marking: A-B = 0
Schedule: A, A, B

Sau A lần 1: A-B = 2
Sau A lần 2: A-B = 4
Sau B:       A-B = 1
```

Một actor chỉ có thể được đưa vào lịch tại một thời điểm mà tất cả channel đầu vào đều đủ token. Một lịch vi phạm điều kiện này là **không khả thi** (*inadmissible*).

## 2. Phương trình cân bằng tốc độ

Trong một chu kỳ xử lý hoàn chỉnh, số token actor ghi lên channel phải bằng số token actor nhận từ channel đó, nếu ta muốn marking ở ranh giới chu kỳ trở lại như ban đầu.

Xét channel `e` từ actor `A` đến actor `B`:

- `A` sản xuất `p` token mỗi lần firing.
- `B` tiêu thụ `c` token mỗi lần firing.
- `q_A`, `q_B` lần lượt là số lần `A`, `B` phải firing trong một chu kỳ.

Phương trình cân bằng:

\[
q_A p = q_B c
\]

Tổng quát, với mỗi channel `e` nối `u` đến `v`:

\[
q_u p_e = q_v c_e
\]

Vector số lần firing:

\[
q = (q_1,q_2,\ldots,q_n)
\]

được gọi là **repetition vector**. Ta cần tìm một vector nguyên dương thỏa tất cả phương trình cân bằng. Thường chọn vector nguyên dương nhỏ nhất, tức các phần tử có ước chung lớn nhất bằng 1.

### 2.1. Ví dụ hai actor

Actor `A` sản xuất 2 token, actor `B` tiêu thụ 3 token trên channel `A → B`:

\[
2q_A = 3q_B
\]

Nghiệm nguyên dương nhỏ nhất:

\[
q_A=3,\quad q_B=2
\]

Như vậy, trong một chu kỳ hoàn chỉnh, `A` firing 3 lần và `B` firing 2 lần. Tổng số token được sản xuất là `3 × 2 = 6`, bằng số token tiêu thụ `2 × 3 = 6`.

Lịch `A, A, A, B, B` là khả thi từ marking ban đầu bằng 0: sau ba lần A, channel có 6 token; hai lần B lần lượt tiêu thụ 3 token và kết thúc với 0 token.

### 2.2. Ví dụ ba actor và repetition vector

Xét đồ thị:

```mermaid
flowchart LR
    A["A"] -->|"produce 2"| AB["A-B"]
    AB -->|"consume 3"| B["B"]
    B -->|"produce 2"| BC["B-C"]
    BC -->|"consume 1"| C["C"]
```

Các phương trình cân bằng:

\[
2q_A = 3q_B
\]

\[
2q_B = q_C
\]

Từ phương trình thứ nhất, chọn `q_A = 3`, `q_B = 2`. Thay vào phương trình thứ hai, `q_C = 4`. Repetition vector nhỏ nhất là:

\[
q=(q_A,q_B,q_C)=(3,2,4)
\]

Một chu kỳ cần 3 lần firing A, 2 lần firing B và 4 lần firing C. Tổng số lần firing là `3 + 2 + 4 = 9`.

### 2.3. Tìm repetition vector cho nhiều channel

Có thể biểu diễn tất cả phương trình bằng ma trận topology/incidence:

\[
\Gamma q = 0
\]

Mỗi cột tương ứng một actor; mỗi hàng tương ứng một channel. Với channel từ `u` đến `v`, hàng có hệ số `+p_e` tại cột `u`, `-c_e` tại cột `v`, các vị trí khác bằng 0. Khi đó phương trình hàng chính là `q_u p_e - q_v c_e = 0`.

Quy trình tính:

1. Liệt kê actor, channel, production rate và consumption rate.
2. Viết một phương trình cân bằng cho mỗi channel.
3. Giải hệ phương trình tuyến tính trên số hữu tỉ hoặc tỉ lệ.
4. Nếu tồn tại nghiệm dương, nhân với bội chung nhỏ nhất để được số nguyên.
5. Chia các phần tử cho ước chung lớn nhất để chuẩn hóa repetition vector.
6. Nếu các ràng buộc mâu thuẫn, không tồn tại repetition vector dương chung cho mạng theo các rate đã khai báo.

**Lưu ý:** Có nghiệm cân bằng là điều kiện nhất quán về số token, nhưng **chưa chứng minh mạng có thể tiến triển từ marking ban đầu**. Đồ thị có chu trình có thể deadlock nếu thiếu token khởi tạo hoặc nếu mọi actor đều đang chờ dữ liệu.

## 3. Từ repetition vector đến lịch thực thi

Repetition vector chỉ cho biết **mỗi actor phải firing bao nhiêu lần** trong một chu kỳ. Nó chưa cho biết thứ tự firing. Một lịch hợp lệ phải thỏa hai điều kiện:

- Tổng số lần xuất hiện của actor `i` bằng `q_i` trong chu kỳ.
- Mỗi lần actor firing, mọi channel đầu vào đều có đủ token cần tiêu thụ.

Với đồ thị ba actor ở trên, một lịch hợp lệ là:

```text
A, A, A, B, B, C, C, C, C
```

Nhưng đây không phải lịch hợp lệ duy nhất. Ta có thể xen kẽ actor để giảm số token tồn trong buffer.

### 3.1. Lịch thứ nhất: producer chạy trước

| Bước | Actor firing | Token A-B sau bước | Token B-C sau bước |
| ---: | --- | ---: | ---: |
| 0 | Initial | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | A | 6 | 0 |
| 4 | B | 3 | 2 |
| 5 | B | 0 | 4 |
| 6 | C | 0 | 3 |
| 7 | C | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

Lịch này khả thi và hoàn tất đúng repetition vector. Dung lượng đỉnh của channel A-B là 6 token, channel B-C là 4 token.

### 3.2. Lịch thứ hai: xen kẽ producer và consumer

Một lịch khác:

```text
A, A, B, C, C, A, B, C, C
```

| Bước | Actor firing | Token A-B sau bước | Token B-C sau bước |
| ---: | --- | ---: | ---: |
| 0 | Initial | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 2 |
| 4 | C | 1 | 1 |
| 5 | C | 1 | 0 |
| 6 | A | 3 | 0 |
| 7 | B | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

Lịch thứ hai cũng có 3 lần A, 2 lần B và 4 lần C, nhưng dung lượng đỉnh giảm còn 4 token trên A-B và 2 token trên B-C.

**Kết quả logic của các actor không đổi** nếu actor xác định và nhận cùng chuỗi token theo đúng thứ tự. Thứ tự firing có thể thay đổi lượng token tạm thời trong buffer và vì vậy thay đổi yêu cầu bộ nhớ.

### 3.3. Admissible schedule và periodic schedule

- **Admissible schedule:** mọi lần firing trong chuỗi đều có đủ token đầu vào và tuân thủ production/consumption rate.
- **Periodic schedule:** một admissible schedule thực hiện đúng repetition vector và đưa marking của mạng trở lại trạng thái ban đầu tại cuối chu kỳ, để chuỗi firing có thể lặp lại.

Với ví dụ DAG ở trên, cả hai lịch đều bắt đầu và kết thúc với marking `(A-B=0, B-C=0)`. Vì vậy có thể lặp lại lịch. Với mạng có chu trình, marking ban đầu có thể chứa token delay; lịch tuần hoàn phải đưa mạng trở lại **chính marking ban đầu**, không nhất thiết là tất cả channel rỗng.

Từ “periodic” ở đây chỉ **chu kỳ firing của đồ thị**. Nó không tự cam kết chu kỳ đó mất đúng 10 ms, 1 giây hay một khoảng thời gian cố định. Thời lượng thật còn phụ thuộc thời gian thực thi actor, I/O, scheduler và tài nguyên.

## 4. Lập lịch tĩnh và tối ưu buffer

Khi repetition vector và lịch firing đã được xác định trước, runtime có thể sử dụng **static schedule**: thực thi chuỗi actor đã biên dịch/thẩm định, rồi lặp lại chuỗi đó cho mỗi chu kỳ dữ liệu.

Lợi ích:

- Không phải quyết định lại actor nào sẵn sàng ở mỗi bước nếu lịch đã được chứng minh hợp lệ.
- Có thể dự đoán số lần firing và lượng token trên mỗi channel.
- Có thể cấp phát buffer trước, giảm chi phí cấp phát động.
- Dễ phân tích thời gian thực, bộ nhớ và phân bố công việc trong các hệ thống có tốc độ ổn định.

Đánh đổi:

- Lịch tĩnh ít linh hoạt khi nhánh điều kiện hoặc tốc độ token thay đổi theo payload.
- Actor chạy chậm hoặc I/O biến động có thể khiến các bước sau phải chờ.
- Lịch tối ưu buffer chưa chắc tối ưu throughput hoặc latency.
- Khi cấu hình rate hoặc topology thay đổi, repetition vector và lịch phải được tính/kiểm tra lại.

### 4.1. Tính dung lượng đỉnh của channel

Với một channel `e`, gọi `M_e(k)` là số token sau `k` lần firing trong lịch. Nếu ban đầu có `d_e` token, khi actor producer firing ta cộng `p_e`, khi consumer firing ta trừ `c_e`:

\[
M_e(k+1)=M_e(k)+\Delta_e(k)
\]

Trong đó `Δ` là lượng token được sản xuất trừ lượng token tiêu thụ ở bước tương ứng. Dung lượng tối thiểu để thực hiện một lịch mà không tràn buffer là:

\[
B_e=\max_k M_e(k)
\]

Với lịch thứ nhất, `B_AB=6`, `B_BC=4`. Với lịch thứ hai, `B_AB=4`, `B_BC=2`. Như vậy **cùng một repetition vector có thể có nhiều lịch với yêu cầu buffer khác nhau**.

Trong hệ thống thực tế, cần cộng thêm overhead metadata, token payload có kích thước biến đổi, alignment, vùng nhớ tạm của actor và buffer dành cho I/O. Công thức trên chỉ tính **số token logic** của channel SDF.

### 4.2. Lựa chọn lịch theo mục tiêu

| Mục tiêu | Tiêu chí lập lịch |
| --- | --- |
| Giảm bộ nhớ | Giảm tổng hoặc cực đại số token đang chờ trên các channel |
| Tăng throughput | Giữ các actor cần thiết bận, tránh chờ không cần thiết và tận dụng tài nguyên |
| Giảm latency | Đưa các consumer quan trọng chạy sớm sau khi đủ token |
| Cân bằng tải | Phân bố actor theo CPU, I/O và worker khả dụng |
| Thời gian thực | Bảo đảm deadline, thời gian firing và giới hạn buffer |

Một lịch ít buffer nhất có thể buộc actor chạy gần như tuần tự; lịch khai thác song song tối đa có thể giữ nhiều token đồng thời. Vì vậy, tối ưu lịch thường là bài toán có nhiều mục tiêu và ràng buộc, không có một chuỗi firing tốt nhất cho mọi trường hợp.

## 5. Đồ thị có chu trình: token khởi tạo và deadlock

Với đồ thị DAG, nguồn có thể phát token để kích hoạt các actor phía sau. Với đồ thị có chu trình, mọi actor có thể đang đợi token từ actor khác. **Initial tokens** tạo độ trễ hoặc trạng thái khởi đầu cho chu trình.

```mermaid
flowchart LR
    A["Actor A\nconsume 1, produce 1"] --> B["Actor B\nconsume 1, produce 1"]
    B --> A
    D["Initial token"] -.-> A
```

Nếu hai actor đều cần một token từ channel đầu vào trước khi phát token ra channel còn lại, nhưng cả hai channel ban đầu rỗng, mạng deadlock ngay từ đầu. Thêm token khởi tạo có thể cho phép một actor firing, mở đường cho actor kế tiếp.

### 5.1. Cân bằng không bảo đảm deadlock-free

Phương trình cân bằng chỉ xét số lượng token được tạo và tiêu thụ trong một chu kỳ. Nó không trả lời:

- Có actor nào firing được từ marking ban đầu không?
- Có thể sắp xếp firing để thực hiện đủ repetition vector không?
- Sau khi chạy một số actor, có xảy ra trạng thái mà mọi actor còn lại đều thiếu token không?
- Số token ban đầu có đủ để khởi động và duy trì chu kỳ không?

Vì vậy phải kiểm tra **admissible schedule** với marking ban đầu cụ thể. Nếu không tìm được lịch hợp lệ, mạng có thể cần thêm initial tokens hoặc thay đổi cấu trúc/production-consumption rates.

### 5.2. Ví dụ lịch có delay

Một channel trong vòng phản hồi có thể bắt đầu với `d=1` token. Khi actor firing, nó tiêu thụ token đó rồi phát token mới để duy trì trạng thái cho vòng sau. Nếu một chu kỳ tiêu thụ và sản xuất cùng số lượng trên mọi channel, marking có thể quay về giá trị ban đầu sau một repetition vector.

Token khởi tạo có thể biểu diễn:

- Giá trị state ban đầu của thuật toán lặp.
- Một mẫu dữ liệu đã có trước khi pipeline bắt đầu.
- Độ trễ một hoặc nhiều bước trong bộ lọc số/tín hiệu.
- Điều kiện phá vòng chờ để actor đầu tiên có thể chạy.

Không nên thêm token chỉ để “làm hết deadlock” mà không xét ý nghĩa dữ liệu: token khởi tạo sai giá trị có thể làm lịch chạy được nhưng kết quả nghiệp vụ sai.

## 6. Thuật toán xây dựng lịch tuần hoàn

Với đồ thị SDF nhỏ, có thể xây dựng lịch bằng cách mô phỏng marking:

1. Tính repetition vector `q`.
2. Khởi tạo số token của từng channel theo marking ban đầu.
3. Theo dõi số lần còn phải firing của từng actor trong chu kỳ.
4. Chọn actor còn lượt và đủ token trên mọi đầu vào.
5. Trừ consumption rate trên đầu vào, cộng production rate trên đầu ra.
6. Ghi actor vào lịch và giảm số lượt còn lại.
7. Lặp đến khi mọi actor đã firing đủ số lần trong `q`.
8. Xác nhận marking cuối bằng marking ban đầu nếu yêu cầu lịch tuần hoàn.

Nếu tại một bước không còn actor nào đủ điều kiện nhưng vẫn còn lượt firing, thuật toán đã đi vào ngõ cụt với lựa chọn trước đó hoặc marking ban đầu không cho phép lịch. Có thể thử lựa chọn actor khác, dùng thuật toán tìm kiếm/backtracking hoặc phân tích token khởi tạo.

### 6.1. Pseudocode

```text
remaining[actor] = repetitionVector[actor]
tokens[channel] = initialTokens[channel]
schedule = []

while exists actor with remaining[actor] > 0:
    candidates = actors where:
        remaining[actor] > 0
        and every input channel has enough tokens

    if candidates is empty:
        report "no admissible firing from this marking"

    choose actor from candidates
    consume required tokens from input channels
    produce fixed-rate tokens on output channels
    remaining[actor] -= 1
    schedule.append(actor)

verify final marking == initial marking
verify each actor fired exactly repetitionVector[actor] times
```

Lựa chọn actor trong `candidates` có thể dựa vào heuristic: giảm buffer, ưu tiên actor nằm trên đường găng, ưu tiên consumer để giải phóng channel, hoặc cân bằng tài nguyên. Mỗi lựa chọn có thể tạo một lịch hợp lệ khác nhau và dung lượng buffer khác nhau.

### 6.2. Java 17: mô phỏng hai lịch và lượng token

Ví dụ dưới đây mô phỏng đồ thị A-B-C ở mục 2. Actor A phát 2 token, B lấy 3 token và phát 2 token, C lấy 1 token. Mục tiêu là kiểm tra lịch có khả thi và tính đỉnh buffer, không mô phỏng payload.

```java
import java.util.List;

public class SdfScheduleDemo {
    record Result(int peakAB, int peakBC, int finalAB, int finalBC) {}

    static Result simulate(List<String> schedule) {
        int ab = 0;
        int bc = 0;
        int peakAB = 0;
        int peakBC = 0;

        for (String actor : schedule) {
            switch (actor) {
                case "A" -> {
                    ab += 2;
                    peakAB = Math.max(peakAB, ab);
                }
                case "B" -> {
                    if (ab < 3) {
                        throw new IllegalStateException("B needs 3 tokens on A-B");
                    }
                    ab -= 3;
                    bc += 2;
                    peakBC = Math.max(peakBC, bc);
                }
                case "C" -> {
                    if (bc < 1) {
                        throw new IllegalStateException("C needs 1 token on B-C");
                    }
                    bc -= 1;
                }
                default -> throw new IllegalArgumentException("Unknown actor: " + actor);
            }
        }

        return new Result(peakAB, peakBC, ab, bc);
    }

    static void print(String name, List<String> schedule) {
        Result result = simulate(schedule);
        System.out.printf(
            "%s: peak A-B=%d, peak B-C=%d, final=(%d,%d)%n",
            name, result.peakAB(), result.peakBC(),
            result.finalAB(), result.finalBC()
        );
        if (result.finalAB() != 0 || result.finalBC() != 0) {
            throw new IllegalStateException("Schedule did not restore initial marking");
        }
    }

    public static void main(String[] args) {
        List<String> producerFirst = List.of(
            "A", "A", "A", "B", "B", "C", "C", "C", "C"
        );
        List<String> interleaved = List.of(
            "A", "A", "B", "C", "C", "A", "B", "C", "C"
        );

        print("producer-first", producerFirst);
        print("interleaved", interleaved);
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac SdfScheduleDemo.java
java SdfScheduleDemo
```

Kết quả:

```text
producer-first: peak A-B=6, peak B-C=4, final=(0,0)
interleaved: peak A-B=4, peak B-C=2, final=(0,0)
```

Hai lịch có cùng số lần firing `(3,2,4)` và cùng marking cuối, nhưng lịch xen kẽ cần buffer nhỏ hơn. Trong runtime thật, việc chọn lịch còn phải xét thời gian actor, CPU, I/O, khả năng chạy song song và kích thước payload.

## 7. Từ lịch tuần hoàn đến triển khai runtime

Sau khi có lịch, runtime có thể thực thi theo hai hướng:

- **Static/sequential schedule:** một thread chạy đúng chuỗi actor đã tính; cách này dễ dự đoán buffer và không cần điều phối actor sẵn sàng ở mỗi bước.
- **Parallel schedule:** runtime chạy đồng thời những firing không có phụ thuộc xung đột, nhưng vẫn bảo toàn điều kiện token và số lần firing. Cần quản lý channel và state an toàn giữa các worker.

Lịch tuần hoàn thường mô tả một chu kỳ **logic**. Runtime có thể lặp chu kỳ nhiều lần cho dữ liệu đến liên tục. Nếu actor có thời gian chạy khác nhau, các chu kỳ thực tế không nhất thiết cách nhau cùng một khoảng thời gian.

### 7.1. Số lần firing không phải số thread

Repetition vector `(3,2,4)` có nghĩa A firing 3 lần, B 2 lần, C 4 lần trong một chu kỳ. Nó **không** có nghĩa phải tạo 3 thread cho A, 2 thread cho B và 4 thread cho C. Một actor instance có thể firing nhiều lần trên cùng thread; nhiều actor khác nhau có thể được lập lịch trên một pool worker chung.

### 7.2. Lập lịch song song và giới hạn tài nguyên

Nếu hai actor cùng đủ token và không tranh chấp state, runtime có thể cho chúng chạy đồng thời. Nhưng cần bảo đảm:

- Một token không bị hai firing tiêu thụ ngoài hợp đồng.
- Số token được phát chỉ xuất hiện khi firing tương ứng hoàn tất theo ngữ nghĩa actor.
- Buffer đủ chỗ hoặc có cơ chế chờ/backpressure.
- Actor không sửa chung payload gây data race.
- Lịch vẫn thực hiện đủ repetition vector và giữ marking đúng ở ranh giới chu kỳ.

Trong ví dụ A-B-C, A và C không có cạnh phụ thuộc trực tiếp, nhưng C cần token từ B. Vì vậy không thể chỉ nhìn tên actor để kết luận chúng luôn chạy đồng thời; phải xét marking tại thời điểm đó.

### 7.3. Thời gian chu kỳ và throughput

Nếu thời gian firing của actor `i` là `t_i`, tổng công việc của một chu kỳ tuần tự lý tưởng là:

\[
T_{seq}=\sum_i q_i t_i
\]

Nếu các firing có thể chạy song song, thời gian chu kỳ có thể thấp hơn, nhưng bị giới hạn bởi đường phụ thuộc, tài nguyên và tranh chấp. Repetition vector cho biết khối lượng firing theo chu kỳ, không tự xác định lịch song song tối ưu.

Với nguồn và sink liên tục, throughput dài hạn còn phụ thuộc chu kỳ nhanh nhất có thể hoàn tất, thời gian chờ, backpressure và số instance. Không nên suy ra throughput chỉ từ số lượng actor hoặc repetition vector.

## 8. Khi SDF không còn đủ: rate động và mô hình mở rộng

SDF phù hợp khi production/consumption rate cố định ở mỗi lần firing. Một số ứng dụng có số lượng token phụ thuộc payload hoặc trạng thái:

- Actor `Filter` có thể phát 0 hoặc 1 token tùy điều kiện.
- Actor `Parser` có thể tạo số bản ghi khác nhau tùy kích thước nội dung.
- Actor `Batch` có thể chờ đến khi đủ số phần tử hoặc nhận tín hiệu đóng batch.
- Một nhánh `if/else` chỉ kích hoạt một trong nhiều đường đi.

Trong các trường hợp này, một repetition vector tĩnh có thể không mô tả đủ số lần firing và lượng token trên mọi chu kỳ. Các mô hình mở rộng thường được dùng:

| Mô hình | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **SDF** | Rate cố định cho mỗi actor firing | DSP, pipeline có nhịp dữ liệu xác định |
| **Cyclo-static Dataflow (CSDF)** | Rate thay đổi theo chu kỳ pha cố định của actor | Pattern tiêu thụ/sản xuất lặp theo phase |
| **Parameterized/Scenario-aware SDF** | Lịch hoặc rate phụ thuộc tham số/scenario được chọn | Cấu hình vận hành có một số chế độ đã biết |
| **Dynamic Dataflow** | Số token phụ thuộc dữ liệu hoặc điều kiện runtime | Parser, filter, nhánh dữ liệu không dự đoán trước |

Không nên ép một pipeline có rate tùy payload thành SDF chỉ bằng cách lấy tốc độ trung bình. Làm vậy có thể tạo lịch không khả thi khi gặp trường hợp biên.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách kiểm tra/sửa |
| --- | --- | --- |
| Không viết balance equation | Số token tăng/giảm qua mỗi chu kỳ | Tính repetition vector cho mọi channel |
| Có nghiệm cân bằng nhưng không kiểm tra marking | Lịch có thể deadlock ngay khi bắt đầu | Mô phỏng admissible firing từ initial tokens |
| Chọn actor chưa đủ token | Lịch không hợp lệ | Kiểm tra consumption rate trên mọi input trước firing |
| Không tính buffer peak | Tràn bộ nhớ hoặc queue bị block | Mô phỏng marking qua lịch và tính cực đại từng channel |
| Nhầm chu kỳ logic với thời gian cố định | Ước lượng deadline/throughput sai | Đo thời gian actor và phân tích critical path/tài nguyên |
| Dùng SDF cho rate thay đổi theo payload | Lịch tĩnh không phản ánh dữ liệu thực | Chọn CSDF, scenario-aware hoặc dynamic dataflow |
| Giả định lịch ít buffer nhất cũng nhanh nhất | Giảm bộ nhớ nhưng tăng chờ/giảm song song | Đánh giá nhiều mục tiêu cùng lúc |
| Không xét lỗi giữa chu kỳ | State/checkpoint có thể không nhất quán | Xác định điểm checkpoint, replay và khôi phục marking |

## 10. Quy trình xây dựng lịch tuần hoàn

Khi thiết kế một mạng SDF, có thể làm theo trình tự:

1. **Vẽ đồ thị:** xác định actor, channel, chiều dữ liệu và nơi có chu trình.
2. **Gán rate:** với mỗi cạnh, ghi số token producer tạo và consumer lấy trong một firing.
3. **Tính repetition vector:** giải hệ balance equations, chuẩn hóa về vector nguyên dương nhỏ nhất.
4. **Xác định initial marking:** ghi số token ban đầu trên từng channel, đặc biệt với feedback cycle.
5. **Tạo admissible schedule:** mỗi bước chọn actor còn lượt và đủ token trên tất cả đầu vào.
6. **Kiểm tra chu kỳ:** bảo đảm mọi actor firing đủ số lần và marking cuối bằng marking đầu.
7. **Đo buffer:** tính token peak trên mỗi channel; so sánh các lịch để cân bằng bộ nhớ và khả năng song song.
8. **Triển khai và quan sát:** theo dõi firing count, queue depth, blocked actor, throughput và thời gian chu kỳ.
9. **Kiểm tra lại khi thay đổi:** mọi thay đổi rate, topology hoặc initial tokens đều có thể làm repetition vector/lịch cũ không còn hợp lệ.

## 11. Bài tập thực hành

### Bài 1: tính repetition vector

Đồ thị có hai actor:

- A sản xuất 4 token mỗi firing lên channel A-B.
- B tiêu thụ 6 token mỗi firing từ channel A-B.

Hãy viết balance equation và tìm repetition vector nguyên dương nhỏ nhất. Trong một chu kỳ, tổng số token được tạo và tiêu thụ là bao nhiêu?

### Bài 2: tính lịch và buffer peak

Cho đồ thị A-B-C ở mục 2 với repetition vector `(3,2,4)`:

- A sản xuất 2 token lên A-B.
- B tiêu thụ 3 token từ A-B và sản xuất 2 token lên B-C.
- C tiêu thụ 1 token từ B-C.

1. Kiểm tra lịch `A, B, A, C, A, B, C, C, C` có admissible không.
2. Tính buffer peak của A-B và B-C nếu lịch hợp lệ.
3. So sánh với lịch `A, A, B, C, C, A, B, C, C`.

### Bài 3: initial tokens và deadlock

Một chu trình gồm P và Q; P đọc một token từ Q rồi phát một token cho Q, Q làm tương tự. Ban đầu cả hai channel đều rỗng.

1. Có actor nào firing được không?
2. Thêm một token khởi tạo vào channel Q→P có thể giúp gì?
3. Vì sao repetition vector cân bằng chưa đủ chứng minh chu trình không deadlock?

### Bài 4: chọn mô hình

Một actor lọc sự kiện chỉ phát token khi `temperature > 80`; nếu không, nó không phát token nào. Production rate phụ thuộc giá trị payload. SDF cơ bản có mô tả chính xác actor này bằng một rate cố định không? Hãy đề xuất mô hình phù hợp hơn.

### Đáp án tham khảo

- **Bài 1:** `4q_A = 6q_B`, rút gọn `2q_A = 3q_B`, repetition vector nhỏ nhất `(q_A,q_B)=(3,2)`. Tổng token sản xuất/tiêu thụ trong chu kỳ là `3×4 = 2×6 = 12`.
- **Bài 2:** Lịch không admissible: sau `A` đầu tiên A-B có 2 token, nhưng `B` cần 3 token nên firing thứ hai trong lịch bị chặn. Lịch tham chiếu `A,A,B,C,C,A,B,C,C` là admissible và có peak A-B=4, B-C=2. Nếu cần kiểm tra một lịch khác, mô phỏng token count sau từng firing và từ chối ngay bước actor thiếu đầu vào.
- **Bài 3:** Ban đầu P và Q đều chờ đọc nên không actor nào firing được. Token khởi tạo cho Q→P cho phép P bắt đầu, phát token sang Q và mở tiến trình. Repetition vector chỉ cân bằng tổng token theo chu kỳ, không chứng minh có đường firing bắt đầu được từ marking hiện tại.
- **Bài 4:** Không. Rate đầu ra thay đổi theo payload (0 hoặc 1), không phải fixed production rate của SDF cơ bản. Có thể dùng dynamic dataflow hoặc mô hình có điều kiện/parameterized nếu các scenario được mô tả hữu hạn và rõ ràng.

## Tổng kết

Trong SDF, **production/consumption rate cố định** cho phép thiết lập balance equations và tính repetition vector: số lần mỗi actor phải firing trong một chu kỳ. Từ vector đó, ta xây dựng admissible schedule, xác nhận marking cuối trở về marking đầu và tính buffer peak. Nhiều lịch có thể thực hiện cùng số lần firing nhưng cần lượng buffer khác nhau, nên lựa chọn lịch phải cân bằng bộ nhớ, throughput, latency và khả năng song song. Với đồ thị có chu trình, initial tokens và kiểm tra deadlock là điều kiện quan trọng; với rate thay đổi theo dữ liệu, cần cân nhắc mô hình mở rộng thay vì áp dụng lịch SDF tĩnh một cách máy móc.
