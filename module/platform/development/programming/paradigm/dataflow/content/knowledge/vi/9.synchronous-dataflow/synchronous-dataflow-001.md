# Một lần kích hoạt và tốc độ sản xuất, tiêu thụ cố định trong SDF

## 1. Một lần kích hoạt trong Synchronous Dataflow là gì?

Trong **DATAFLOW_PROGRAMMING**, một chương trình có thể được biểu diễn thành đồ thị gồm các actor (nút xử lý) và các kênh truyền token. Actor thực hiện công việc khi dữ liệu đầu vào cần thiết đã có, sau đó phát dữ liệu ra các kênh đầu ra. Với một hệ thống có quy tắc dữ liệu ổn định, ta có thể mô tả trước mỗi lần actor chạy sẽ đọc bao nhiêu token và tạo ra bao nhiêu token. Đó là ý tưởng trung tâm của **Synchronous Dataflow (SDF)**.

Trong SDF, một lần chạy của actor được gọi là **một lần kích hoạt (firing)**. Mỗi firing có số token tiêu thụ trên từng cạnh đầu vào và số token sản xuất trên từng cạnh đầu ra **được xác định trước, cố định và không phụ thuộc giá trị token**. Ví dụ, actor `Normalize` có thể luôn đọc 4 mẫu từ cạnh đầu vào và phát 4 mẫu đã chuẩn hóa ra cạnh đầu ra trong mỗi firing.

Điểm cần nhớ: **một firing không nhất thiết tương ứng với một token**. Một lần kích hoạt có thể tiêu thụ nhiều token, tạo nhiều token hoặc có nhiều cổng vào/ra với tốc độ riêng. Từ “synchronous” cũng không có nghĩa mọi actor phải chạy cùng một thời điểm trên cùng một xung nhịp. Nó nói tới quy tắc tốc độ token đồng bộ đã biết trước, để hệ thống có thể phân tích và lập lịch.

```mermaid
flowchart LR
    A["Actor A\nMỗi firing: +2 token"] -->|"FIFO"| B["Actor B\nMỗi firing: −3 token"]
```

Bài học thuộc chương **Luồng đồng bộ** của module **DATAFLOW_PROGRAMMING**, tập trung vào ý nghĩa của một firing, tốc độ sản xuất/tiêu thụ cố định, điều kiện firing được phép chạy và cách dùng phương trình cân bằng để tìm lịch thực thi.

Sau bài học, bạn có thể:

- Đọc hợp đồng tốc độ token của từng actor trên từng cạnh.
- Xác định khi nào một firing đủ điều kiện thực hiện.
- Lập phương trình cân bằng và tìm repetition vector cho đồ thị SDF.
- Kiểm tra một lịch firing, lượng token tồn trên cạnh và dung lượng buffer cần thiết.
- Nhận biết giới hạn của SDF khi tốc độ token phụ thuộc dữ liệu hoặc nhánh thực thi thay đổi.

## 2. Actor, cạnh và hợp đồng tốc độ token

Một đồ thị SDF có các actor và các cạnh có hướng. Mỗi cạnh thường là một kênh FIFO truyền token từ một actor sản xuất sang một actor tiêu thụ. Trên cạnh \(e:u\rightarrow v\), ta khai báo:

- \(p_e\): số token actor nguồn \(u\) **sản xuất** trên cạnh `e` trong một firing.
- \(c_e\): số token actor đích \(v\) **tiêu thụ** trên cạnh `e` trong một firing.
- \(d_e\): số token **khởi tạo** có sẵn trên cạnh trước khi mạng bắt đầu chạy.

Các giá trị \(p_e\), \(c_e\) là số nguyên không âm được biết trước; với cạnh tham gia truyền dữ liệu thông thường, các tốc độ thường là số nguyên dương. Một actor có thể có nhiều cạnh vào và ra; mỗi cạnh mang tốc độ riêng.

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Actor `A` | Đọc mẫu và tạo đặc trưng | Một đơn vị xử lý có thể được kích hoạt nhiều lần |
| Cạnh `A → B` | FIFO chứa mẫu | Giữ thứ tự token được ghi |
| Production rate | `A` sinh 2 token mỗi firing | Mỗi lần A chạy, thêm đúng 2 token lên cạnh |
| Consumption rate | `B` lấy 3 token mỗi firing | B chỉ được chạy khi cạnh có ít nhất 3 token |
| Initial tokens | Cạnh có sẵn 1 token lúc bắt đầu | Có thể cho phép chu trình bắt đầu hoạt động |

Ví dụ một actor xử lý khối dữ liệu:

```text
actor WindowFilter:
    input.samples:  consume 8 tokens per firing
    output.filtered: produce 8 tokens per firing

    fire():
        read 8 samples
        filter the samples
        write 8 filtered samples
```

Actor này có thể chạy khi cạnh `input.samples` chứa ít nhất 8 token. Sau firing, nó lấy 8 token đầu vào và phát 8 token đầu ra. Số token đầu ra được cố định dù giá trị mẫu thay đổi; nếu actor có thể bỏ từng mẫu theo nội dung, đó không còn là hợp đồng SDF đơn giản với tốc độ đầu ra 8.

### 2.1. Firing là một hành động logic

Trong mô hình, firing được xem như một hành động có hiệu lực xác định: nó tiêu thụ đúng số token đã khai báo và sản xuất đúng số token đầu ra. Khi phân tích lịch, ta thường xem việc đọc/ghi token của một firing như một bước logic. Khi triển khai trên máy thật, phần tính toán có thời gian chạy, có thể bị scheduler tạm dừng hoặc chạy song song với actor khác nếu không vi phạm phụ thuộc.

Do đó, số token mỗi firing là đặc tính của **ngữ nghĩa dữ liệu**; thời gian chạy mỗi firing là đặc tính thực thi/hiệu năng. Hai actor có tốc độ token cố định vẫn có thể có thời gian xử lý khác nhau giữa các firing nếu chi phí tính toán phụ thuộc dữ liệu, miễn là điều đó không làm thay đổi số token đọc/ghi đã cam kết.

## 3. Điều kiện để một firing được phép chạy

Một actor chỉ được kích hoạt khi **mọi cạnh đầu vào bắt buộc đều có đủ số token theo consumption rate** của actor đó. Với actor \(v\), tập cạnh đầu vào là \(In(v)\), điều kiện sẵn sàng có thể viết:

\[
enabled(v)\iff \forall e\in In(v): tokens(e)\ge c_e.
\]

Khi firing xảy ra:

1. Lấy \(c_e\) token đầu tiên từ mỗi cạnh vào `e`.
2. Thực hiện phép tính của actor.
3. Ghi \(p_f\) token lên từng cạnh đầu ra `f`.

Các bước trên mô tả một firing ở mức mô hình; thứ tự lập lịch giữa các actor khác nhau vẫn có thể thay đổi nếu thỏa phụ thuộc. Actor nguồn không có cạnh vào có thể được kích hoạt theo quy tắc riêng của nguồn. Actor sink không có cạnh ra chỉ tiêu thụ token và tạo kết quả ở nơi khác.

Ví dụ actor `B` tiêu thụ 3 token từ `A → B`:

| Token đang có | B có thể fire? | Lý do |
|---:|---|---|
| 0 | Không | Chưa có token |
| 1 | Không | Thiếu 2 token |
| 2 | Không | Thiếu 1 token |
| 3 | Có | Đủ đúng số token yêu cầu |
| 5 | Có | Có thể lấy 3 token; còn lại 2 |

Nếu actor có hai cạnh vào, chẳng hạn `inputA` cần 2 token và `inputB` cần 1 token, chỉ cần một trong hai cạnh thiếu token là firing chưa được phép. Không thể lấy đủ dữ liệu từ một cạnh để bù cho cạnh còn lại.

## 4. Ví dụ SDF nhiều actor và nhiều tốc độ

Xét mạng tuyến tính gồm ba actor:

```mermaid
flowchart LR
    A["Actor A\nproduce 2"] -->|"e1: FIFO"| B["Actor B\nconsume 3\nproduce 1"]
    B -->|"e2: FIFO"| C["Actor C\nconsume 2"]
```

Hợp đồng tốc độ:

| Actor | Cạnh vào | Cạnh ra |
|---|---|---|
| `A` | Không có | `e1`: sản xuất 2 token/firing |
| `B` | `e1`: tiêu thụ 3 token/firing | `e2`: sản xuất 1 token/firing |
| `C` | `e2`: tiêu thụ 2 token/firing | Không có |

Giả sử cả hai cạnh ban đầu rỗng. Ban đầu chỉ `A` có thể chạy. Sau một lần `A`, cạnh `e1` có 2 token; `B` vẫn chưa chạy được vì cần 3. Sau lần `A` thứ hai, `e1` có 4 token, lúc này `B` đủ điều kiện.

Một lịch firing hợp lệ là:

```text
A, A, B, A, B, C
```

Theo dõi số token sau mỗi firing:

| Bước | Actor vừa chạy | Token trên `e1` sau firing | Token trên `e2` sau firing |
|---:|---|---:|---:|
| 0 | Ban đầu | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 1 |
| 4 | A | 3 | 1 |
| 5 | B | 0 | 2 |
| 6 | C | 0 | 0 |

Sau chu kỳ này, cả hai cạnh trở lại số token ban đầu là 0. Ta đã chạy `A` ba lần, `B` hai lần và `C` một lần. Những số lần chạy này là cơ sở để xây dựng repetition vector ở phần tiếp theo.

## 5. Phương trình cân bằng và repetition vector

Trong một chu kỳ lặp ổn định, số token sản xuất trên mỗi cạnh phải bằng số token tiêu thụ trên cạnh đó để lượng token cuối chu kỳ trở về mức ban đầu. Với cạnh \(e:u\rightarrow v\):

\[
q_u\,p_e=q_v\,c_e,
\]

trong đó:

- \(q_u\): số firing của actor nguồn `u` trong một chu kỳ.
- \(q_v\): số firing của actor đích `v` trong chu kỳ.
- \(p_e\): số token `u` sinh trên cạnh trong một firing.
- \(c_e\): số token `v` lấy khỏi cạnh trong một firing.

Tập các phương trình cho mọi cạnh được gọi là **phương trình cân bằng (balance equations)**. Nghiệm số nguyên dương tối thiểu (sau khi chuẩn hóa) là **repetition vector**: cho biết mỗi actor cần fire bao nhiêu lần trong một chu kỳ lặp.

### 5.1. Tính repetition vector cho ví dụ

Với cạnh `e1: A → B`, actor A sinh 2 token, actor B lấy 3 token:

\[
2q_A=3q_B.
\]

Với cạnh `e2: B → C`, actor B sinh 1 token, actor C lấy 2 token:

\[
q_B=2q_C.
\]

Chọn nghiệm nguyên dương nhỏ nhất:

\[
q_A=3,\qquad q_B=2,\qquad q_C=1.
\]

Vì vậy repetition vector theo thứ tự `(A, B, C)` là:

\[
q=(3,2,1).
\]

Đây đúng với lịch ở phần trước: trong một chu kỳ, A chạy 3 lần, B chạy 2 lần, C chạy 1 lần. Tổng số token trên `e1` là `3 × 2 = 6` token được sản xuất và `2 × 3 = 6` token được tiêu thụ. Trên `e2`, B tạo `2 × 1 = 2` token và C lấy `1 × 2 = 2` token.

### 5.2. Repetition vector nói gì và không nói gì?

Repetition vector cho biết **tỷ lệ số lần firing** cần có để cân bằng lượng token trên các cạnh sau một chu kỳ. Nó không tự chỉ ra thứ tự firing, thời gian hoàn tất hay dung lượng buffer tối thiểu. Một vector cân bằng dương là điều kiện cần cho lịch tuần hoàn nhất quán trong thành phần đồ thị tương ứng, nhưng vẫn phải tìm một thứ tự firing hợp lệ với lượng token ban đầu và điều kiện sẵn sàng.

Nếu hệ phương trình không có nghiệm dương phù hợp, đồ thị không có repetition vector cân bằng cho chu kỳ mong muốn. Khi đó, nếu cứ lặp một tập firing cố định, lượng token trên ít nhất một cạnh sẽ tăng hoặc giảm qua các chu kỳ thay vì trở về mức ban đầu.

## 6. Lịch firing tĩnh và mức sử dụng buffer

Sau khi tìm repetition vector, ta cần chọn thứ tự firing sao cho mỗi actor chỉ chạy khi đủ token. Một chu kỳ chứa đúng số lần firing trong vector được gọi là **lịch tuần hoàn (periodic schedule)**. Lịch có thể được tính trước và lặp lại nếu các giả thiết SDF không đổi.

Với ví dụ trên, hai lịch sau đều hợp lệ:

```text
Schedule 1: A, A, B, A, B, C
Schedule 2: A, A, A, B, B, C
```

Theo dõi lượng token cho thấy thứ tự khác nhau dẫn tới nhu cầu buffer khác nhau:

| Lịch | Token tối đa trên `e1` | Token tối đa trên `e2` | Nhận xét |
|---|---:|---:|---|
| `A A B A B C` | 4 | 2 | Có thể giữ buffer `e1` nhỏ hơn |
| `A A A B B C` | 6 | 2 | A chạy hết trước khi B tiêu thụ nên backlog `e1` lớn hơn |

Nếu bộ đệm `e1` chỉ chứa được 4 token, lịch 1 phù hợp nhưng lịch 2 cần nhiều chỗ hơn. Trong mô hình SDF lý tưởng, kênh không bị giới hạn bởi capacity; khi hiện thực trên RAM, chọn lịch tốt giúp giảm bộ nhớ cần cấp phát.

### 6.1. Tính lượng token theo từng tiền tố lịch

Với cạnh `e` có `d_e` token ban đầu, sau một tiền tố lịch có `n_u` firing của producer `u` và `n_v` firing của consumer `v`, số token tồn là:

\[
B_e=d_e+n_u p_e-n_v c_e.
\]

Để lịch hợp lệ, lượng token sau mỗi bước phải không âm và actor chỉ fire khi đã đủ token để tiêu thụ. Dung lượng cần thiết cho lịch cụ thể là giá trị lớn nhất của \(B_e\) qua mọi tiền tố:

\[
Capacity_e\ge\max_{prefix} B_e.
\]

Đây là dung lượng cho **lịch và cách hiện thực cụ thể**. Một lịch khác có thể cần buffer lớn hơn hoặc nhỏ hơn. Nếu nhiều actor chạy đồng thời, cần tính thêm token đã được đặt chỗ, đang truyền hoặc đang giữ trong worker tùy cách runtime định nghĩa buffer.

### 6.2. Mô phỏng lịch firing bằng Java

Đoạn Java 17 dưới đây mô phỏng đúng lịch `A, A, B, A, B, C`. Mỗi actor cập nhật số token trên các cạnh theo rate đã khai báo; phương thức `consume` từ chối firing nếu cạnh chưa đủ token.

```java
public class SdfScheduleDemo {
    static final class Channel {
        int tokens;

        void produce(int count) {
            tokens += count;
        }

        void consume(int count) {
            if (tokens < count) {
                throw new IllegalStateException("Not enough input tokens");
            }
            tokens -= count;
        }
    }

    public static void main(String[] args) {
        Channel e1 = new Channel();
        Channel e2 = new Channel();
        int maxE1 = 0;
        int maxE2 = 0;
        String[] schedule = {"A", "A", "B", "A", "B", "C"};

        for (int i = 0; i < schedule.length; i++) {
            switch (schedule[i]) {
                case "A" -> e1.produce(2);          // A: produce 2 on e1
                case "B" -> {
                    e1.consume(3);                  // B: consume 3 from e1
                    e2.produce(1);                  // B: produce 1 on e2
                }
                case "C" -> e2.consume(2);          // C: consume 2 from e2
                default -> throw new IllegalArgumentException(schedule[i]);
            }

            maxE1 = Math.max(maxE1, e1.tokens);
            maxE2 = Math.max(maxE2, e2.tokens);
            System.out.printf("%d: %s -> e1=%d, e2=%d%n",
                    i + 1, schedule[i], e1.tokens, e2.tokens);
        }

        if (e1.tokens != 0 || e2.tokens != 0) {
            throw new IllegalStateException("Cycle did not restore initial marking");
        }
        System.out.printf("Peak buffers: e1=%d, e2=%d%n", maxE1, maxE2);
    }
}
```

Lưu thành `SdfScheduleDemo.java`, rồi chạy:

```bash
javac SdfScheduleDemo.java
java SdfScheduleDemo
```

Kết quả cuối xác nhận cả hai cạnh trở về 0 token và mức buffer cực đại là `e1=4`, `e2=2`. Đây là bộ mô phỏng nhỏ cho **một lịch đã chọn**; nó chưa tự tìm repetition vector, chưa tự sinh lịch và chưa mô phỏng nhiều actor chạy song song.

## 7. Token khởi tạo và đồ thị có chu trình

Đồ thị SDF có thể chứa chu trình. Với chu trình, số token ban đầu trên các cạnh (còn gọi là **delay/initial marking** trong nhiều mô hình) ảnh hưởng tới việc actor nào có thể chạy đầu tiên.

```mermaid
flowchart LR
    A["Actor A"] -->|"e1: produce 1 / consume 1"| B["Actor B"]
    B -->|"e2: produce 1 / consume 1; 1 token ban đầu"| A
```

Trong ví dụ hai actor, nếu `A` chỉ chạy khi có token từ `B`, còn `B` chỉ chạy khi có token từ `A`, và cả hai cạnh đều rỗng lúc đầu, không actor nào đủ điều kiện firing. Mạng bị deadlock trước khi có thể tạo dữ liệu đầu tiên. Nếu cạnh `e2` có sẵn một token khởi tạo, `A` có thể chạy, phát token sang `B`, rồi B tiếp tục tạo token cho vòng sau.

Token khởi tạo có thể biểu diễn trạng thái ban đầu của vòng lặp, ví dụ giá trị tích lũy `0` hoặc mẫu trễ của bộ lọc tín hiệu. Nó không làm thay đổi production/consumption rate mỗi firing, nhưng thay đổi **đánh dấu ban đầu (initial marking)** và lịch có thể thực hiện.

Một repetition vector cân bằng không chứng minh rằng mạng sẽ chạy được từ mọi marking. Cần kiểm tra có lịch hợp lệ bắt đầu từ số token ban đầu hay không và có deadlock trước khi hoàn thành chu kỳ không.

## 8. SDF có xác định thời gian và thứ tự đầu ra không?

SDF cố định số token đọc/ghi, nhưng không mặc định mọi actor có cùng thời gian xử lý. Có thể gắn thêm thời gian thực thi ước lượng cho mỗi actor để phân tích throughput và lập lịch theo tài nguyên. Nếu thời gian chạy thay đổi nhưng actor vẫn tuân thủ số token mỗi firing, hợp đồng SDF về dữ liệu vẫn được giữ.

Trong một đồ thị xác định với các tiến trình xử lý tuần tự và các kênh FIFO, thứ tự token trên mỗi cạnh được bảo toàn. Tuy nhiên, **thứ tự toàn cục giữa các nhánh độc lập** có thể khác nhau theo lịch chạy. Nếu các nhánh hội tụ, phải có hợp đồng ghép dữ liệu xác định; không được dựa vào thời điểm đến trước để ghép token nếu điều đó làm kết quả phụ thuộc scheduler.

### 8.1. Phân biệt tính đồng bộ và chạy lockstep

Một lịch tĩnh như `A A B A B C` không yêu cầu A, B, C chạy đồng thời. Runtime có thể thực hiện từng actor tuần tự, hoặc nhóm những firing độc lập để chạy song song. Điều bắt buộc là không vi phạm điều kiện token và thứ tự FIFO. Từ “synchronous” ở SDF mô tả **tốc độ token đã biết trước**, không phải đồng hồ phần cứng chung hay barrier sau mỗi firing.

## 9. SDF so với dataflow động và Reactive Streams

SDF phù hợp khi mỗi actor có thể công bố số token sẽ đọc/ghi cho mỗi firing trước khi xử lý dữ liệu. Nếu số lượng token phụ thuộc giá trị đầu vào, cần mô hình khác hoặc một cách biểu diễn mở rộng.

| Đặc điểm | SDF | Dataflow động / Reactive Streams |
|---|---|---|
| Số token mỗi firing | Cố định và biết trước | Có thể phụ thuộc dữ liệu hoặc demand |
| Điều kiện firing | Đủ token theo rate đã khai báo | Có thể phụ thuộc predicate, khóa, cửa sổ hoặc tín hiệu runtime |
| Lập lịch | Có thể tìm repetition vector và lịch tĩnh | Thường cần quyết định khi dữ liệu đến |
| Buffer | Có thể phân tích từ lịch và tốc độ | Phụ thuộc tải, demand và trạng thái thực tế |
| Trường hợp phù hợp | DSP, xử lý khối mẫu, pipeline có rate ổn định | Filter/flatMap biến đổi số phần tử, event stream, nguồn bất đồng bộ |

Ví dụ, actor `Filter` nhận 1 token và có thể phát 0 hoặc 1 token tùy giá trị. Tốc độ đầu ra không cố định theo từng firing, nên không phải SDF thuần. Có thể mô hình hóa bằng một actor có đầu ra đánh dấu `Keep/Drop` để duy trì số token cố định, hoặc dùng mô hình dataflow động. Cách chọn phụ thuộc việc hệ thống muốn biểu diễn token điều khiển và chi phí xử lý ra sao.

Reactive Streams có `Subscription.request(n)` để downstream điều tiết số phần tử được phát. Demand là tín hiệu runtime, không phải production rate cố định của SDF. Có thể kết hợp các công đoạn SDF bên trong một pipeline lớn hơn, nhưng ranh giới giữa phần rate cố định và phần stream động cần được mô tả rõ.

## 10. Mở rộng khi tốc độ thay đổi theo chu kỳ

Không phải mọi mô hình có rate thay đổi đều cần chuyển sang dataflow động hoàn toàn. **Cyclo-Static Dataflow (CSDF)** cho phép một actor có chuỗi pha (phase) lặp lại, mỗi pha có production/consumption rate riêng nhưng chuỗi rate đã biết trước. Ví dụ actor đọc lần lượt 1, 2, 1, 2 token qua bốn pha rồi lặp lại. Vì mẫu rate có tính chu kỳ, vẫn có thể phân tích lịch mở rộng bằng cách xem các pha như trạng thái của actor.

Ngược lại, nếu actor đọc một số token tùy thuộc nội dung của token vừa nhận hoặc quyết định nhánh không thể biết trước, cần mô hình động phù hợp. Sự khác nhau nằm ở việc **mẫu tốc độ có biết trước và lặp lại được hay không**, chứ không đơn giản ở chỗ tốc độ có bằng nhau ở mọi firing hay không.

## 11. Thiết kế actor SDF và kiểm tra hợp đồng

Khi định nghĩa một actor SDF, hãy ghi rõ:

1. Tên và kiểu token trên từng cổng.
2. Production rate trên từng cạnh đầu ra cho mỗi firing.
3. Consumption rate trên từng cạnh đầu vào cho mỗi firing.
4. Quy tắc khởi tạo token và trạng thái ban đầu.
5. Điều kiện tính toán có xác định và có thay đổi số token không.
6. Thời gian thực thi ước lượng, tài nguyên và tác dụng phụ nếu cần lập lịch hiệu năng.

Một hợp đồng mẫu:

```text
Actor: BlockAverage
Input:  samples (int), consume 4 tokens / firing
Output: averages (double), produce 1 token / firing
State:  none
Function: emit arithmetic mean of the 4 consumed samples
```

Với hợp đồng này, mỗi firing luôn tiêu thụ 4 mẫu và tạo 1 giá trị trung bình. Nếu muốn xử lý khối không đủ 4 mẫu cuối cùng, phải định nghĩa chính sách: giữ lại chờ thêm mẫu, phát khối đệm, hoặc phát tín hiệu kết thúc có ngữ nghĩa riêng. Không thể để actor tùy ý tiêu thụ 1, 2, 3 hoặc 4 token mà vẫn giữ nguyên hợp đồng SDF đã khai báo.

### 11.1. Kiểm tra trước khi chạy

Một công cụ xây dựng graph hoặc bước chuẩn bị lịch có thể:

- xác thực mọi cạnh có đúng một production rate và một consumption rate;
- dựng hệ phương trình cân bằng;
- tìm nghiệm nguyên dương nhỏ nhất cho repetition vector;
- kiểm tra các firing trong lịch có đủ token ở từng bước;
- tính số token cực đại trên mỗi cạnh cho lịch đã chọn;
- kiểm tra token khởi tạo, chu trình và khả năng deadlock.

Nếu một actor thay đổi rate sau khi đọc giá trị token, công cụ không thể dựa trên hợp đồng SDF cố định đó để lập lịch trước. Cần chuyển sang mô hình mở rộng hoặc tách actor để phần rate cố định có thể được mô tả riêng.

## 12. Bài tập tự thực hành

**Bài 1 — Kiểm tra firing.** Actor `A` tạo 3 token mỗi firing. Actor `B` lấy 4 token mỗi firing. Nếu cạnh ban đầu rỗng, `B` có thể chạy sau một lần `A` không? Sau bao nhiêu lần `A` thì `B` đủ điều kiện? Sau khi `B` chạy, còn lại bao nhiêu token?

**Bài 2 — Tìm repetition vector.** Trên cạnh `A → B`, A tạo 2 token và B lấy 3 token mỗi firing. Trên cạnh `B → C`, B tạo 1 token và C lấy 2 token mỗi firing. Hãy lập phương trình cân bằng và tìm repetition vector tối thiểu.

**Bài 3 — Kiểm tra lịch.** Với mạng ở Bài 2 và hai cạnh ban đầu rỗng, hãy kiểm tra lịch `A, A, B, A, B, C`. Tính số token tối đa trên mỗi cạnh. Lịch `A, A, A, B, B, C` cần buffer `A → B` lớn hơn bao nhiêu?

**Bài 4 — Nhận diện SDF.** Actor `Filter` nhận một token và chỉ phát token nếu giá trị lớn hơn 0. Đây có phải SDF thuần không? Hãy đề xuất một cách biểu diễn để số token đầu ra mỗi firing được cố định.

**Bài 5 — Chu trình và token khởi tạo.** Hai actor A và B đều cần một token đầu vào trước khi chạy; A phát cho B và B phát cho A. Nếu hai cạnh ban đầu rỗng, điều gì xảy ra? Một token khởi tạo trên một cạnh thay đổi điều kiện chạy ra sao?

### Gợi ý đáp án

- **Bài 1:** Sau một firing A có 3 token nên B chưa chạy được. Sau hai firing A có 6 token; B lấy 4 và còn 2 token.
- **Bài 2:** `2qA = 3qB`, `qB = 2qC`; nghiệm nguyên dương nhỏ nhất là `q = (3, 2, 1)`.
- **Bài 3:** Lịch hợp lệ. Lượng token `A → B` lần lượt là `2, 4, 1, 3, 0`, nên buffer cần tối thiểu 4 token; trên `B → C` là `1, 2`, cần 2 token. Lịch `A,A,A,B,B,C` làm cạnh đầu đạt 6 token, nhiều hơn 2 token.
- **Bài 4:** Không phải SDF thuần vì số token đầu ra phụ thuộc giá trị. Có thể luôn phát một token kiểu `Result<Kept, Dropped>` hoặc token điều khiển biểu thị giữ/bỏ để giữ rate đầu ra bằng 1; nếu thực sự không phát token, cần mô hình động.
- **Bài 5:** Mạng deadlock do không actor nào có token để bắt đầu. Token khởi tạo cho phép actor ở đầu nhận token chạy, phát token cho actor còn lại và khởi động chu trình.

## 13. Tổng kết

Trong SDF, **một firing** là một lần kích hoạt actor với số token tiêu thụ và sản xuất cố định trên từng cạnh. Actor chỉ được fire khi mọi cạnh đầu vào có đủ token theo consumption rate. Phương trình cân bằng \(q_u p_e=q_v c_e\) giúp tìm repetition vector, từ đó xác định số lần mỗi actor cần chạy trong một chu kỳ. Thứ tự firing hợp lệ quyết định buffer cần thiết và có thể ảnh hưởng khả năng tiến triển của mạng.

Khi áp dụng SDF trong **DATAFLOW_PROGRAMMING**, hãy tách rõ rate token với thời gian chạy, xác định token khởi tạo cho chu trình, kiểm tra lịch từ marking ban đầu và chỉ dùng mô hình rate cố định khi actor không thay đổi số token theo dữ liệu. Với pipeline có rate biến đổi hoặc demand runtime, cần mô hình động hoặc mô hình mở rộng như CSDF ở nơi thích hợp.
