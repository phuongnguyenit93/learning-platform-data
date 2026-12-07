# Thực hiện mạng SDF nhỏ và kiểm tra cân bằng token

> **Mục tiêu dự án:** Xây dựng và kiểm chứng một mạng Synchronous Dataflow (SDF) có chu trình hồi tiếp. Bạn sẽ khai báo actor, production/consumption rate, giải phương trình cân bằng để tìm repetition vector, xác định token ban đầu để khởi chạy chu trình, mô phỏng một lịch firing hợp lệ và chứng minh marking được khôi phục sau một chu kỳ. Dự án nhấn mạnh sự khác nhau giữa cân bằng đại số, khả năng thực thi của lịch và giới hạn buffer thực tế.

Bài thực hành thuộc chương **Dự án thực hành** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu cách biểu diễn quan hệ phụ thuộc bằng graph, cách ghép pipeline, lập lịch, backpressure và xử lý phân tán. SDF là một mô hình dataflow trong đó mỗi lần actor firing tiêu thụ và sản xuất số token cố định trên từng port. Vì rate cố định, ta có thể phân tích tính nhất quán và repetition vector trước khi chạy mạng.

## 1. Bối cảnh và yêu cầu

Một hệ thống xử lý tín hiệu có ba actor chạy theo vòng:

- **A – Batch Producer:** lấy hai token từ feedback FIFO, biến đổi chúng và phát hai token sang B.
- **B – Normalizer:** tiêu thụ một token từ A, chuẩn hóa rồi phát một token sang C.
- **C – Feedback Aggregator:** tiêu thụ một token từ B, cập nhật trạng thái vòng và phát một token về A.

Cạnh C → A là feedback edge. Ban đầu cạnh này có hai token, đại diện cho trạng thái khởi tạo của vòng. Một vòng lặp hoàn chỉnh gồm một lần A firing, hai lần B firing và hai lần C firing.

~~~mermaid
flowchart LR
    A["A: Batch Producer"] -->|"eAB: 2 produced / 1 consumed"| B["B: Normalizer"]
    B -->|"eBC: 1 produced / 1 consumed"| C["C: Feedback Aggregator"]
    C -->|"eCA: 1 produced / 2 consumed; 2 initial tokens"| A
~~~

Dự án cần hoàn thành các yêu cầu:

1. Khai báo graph và rate của từng cạnh.
2. Viết phương trình cân bằng token cho mỗi cạnh.
3. Tìm repetition vector nguyên dương tối giản.
4. Xác định marking ban đầu để chu trình có thể bắt đầu.
5. Đề xuất lịch firing thực thi được.
6. Mô phỏng số token trong từng FIFO sau mỗi firing.
7. Xác minh số firing trong lịch khớp repetition vector.
8. Xác minh marking cuối chu kỳ bằng marking ban đầu.
9. Tính peak token count để suy ra dung lượng FIFO tối thiểu cho lịch đã chọn.
10. Tạo các tình huống lỗi để chứng minh checker phát hiện mạng hoặc lịch không hợp lệ.

## 2. SDF là gì trong dự án này?

Synchronous Dataflow mô tả mạng actor giao tiếp bằng FIFO token. Mỗi actor có các input/output port và rate cố định cho mỗi lần firing.

Một firing của actor:
- Chỉ được thực hiện khi mọi input FIFO có đủ số token cần tiêu thụ.
- Tiêu thụ đúng số token khai báo trên mỗi input edge.
- Thực hiện phép tính của actor.
- Sản xuất đúng số token khai báo trên mỗi output edge.

Rate không thay đổi theo giá trị token trong một firing. Đây là điểm giúp SDF có thể phân tích tĩnh trước khi thực thi.

### 2.1. Thuật ngữ dùng trong dự án

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Actor | Một phép tính hoặc tác vụ trong graph |
| Firing | Một lần actor thực thi |
| Token | Đơn vị dữ liệu truyền trên edge |
| FIFO edge | Hàng đợi token có hướng giữa hai actor |
| Production rate | Số token actor phát trên edge mỗi firing |
| Consumption rate | Số token actor lấy khỏi edge mỗi firing |
| Marking | Số token hiện có trên từng edge |
| Initial marking | Số token có sẵn trước firing đầu tiên |
| Repetition vector | Số lần mỗi actor cần firing trong một chu kỳ cân bằng |
| Schedule | Thứ tự firing cụ thể |
| Deadlock | Không actor nào trong lịch có thể firing dù công việc chưa hoàn tất |

### 2.2. Phạm vi giả định

Để checker nhỏ và dễ hiểu, dự án giả định:
- Mỗi edge là FIFO có hướng.
- Mỗi actor có rate cố định.
- Một firing tiêu thụ input trước rồi mới phát output.
- Token count là số nguyên không âm.
- Không có firing đồng thời trong mô phỏng tham chiếu; lịch được kiểm tra theo thứ tự tuần tự.
- Actor không tạo hoặc hủy token ngoài rate đã khai báo.
- Mạng dùng một repetition vector tối giản cho một chu kỳ.

Một runtime thật có thể chạy nhiều actor song song nếu các dependency và buffer cho phép. Lịch tuần tự ở đây là công cụ chứng minh một chu kỳ có thể thực thi, không phải yêu cầu runtime phải chạy tuần tự.

## 3. Khai báo actor và edge

Graph có ba actor:

| Actor | Vai trò | Input mỗi firing | Output mỗi firing |
| --- | --- | --- | --- |
| A | Batch Producer | 2 token từ eCA | 2 token sang eAB |
| B | Normalizer | 1 token từ eAB | 1 token sang eBC |
| C | Feedback Aggregator | 1 token từ eBC | 1 token sang eCA |

Ba cạnh FIFO:

| Edge | Producer | Production rate | Consumer | Consumption rate | Initial tokens |
| --- | --- | ---: | --- | ---: | ---: |
| eAB | A | 2 | B | 1 | 0 |
| eBC | B | 1 | C | 1 | 0 |
| eCA | C | 1 | A | 2 | 2 |

Rate được tính theo một firing của actor. Ví dụ A phát hai token trên eAB mỗi lần A firing; B lấy một token trên eAB mỗi lần B firing.

### 3.1. Đồ thị và hướng token

Các edge có hướng theo chiều producer → consumer. Feedback edge eCA vẫn là một edge bình thường về mặt cân bằng; điểm khác biệt là nó có token ban đầu.

Token ban đầu trên feedback edge không phải dữ liệu được tạo bởi một firing trong chu kỳ hiện tại. Nó là marking khởi tạo để actor A có đủ input và bắt đầu chu trình.

## 4. Lập phương trình cân bằng token

Một mạng SDF cân bằng khi tổng số token một actor sản xuất trên edge trong một chu kỳ bằng tổng số token consumer lấy khỏi edge đó.

Với edge e nối actor u tới actor v:

\[
p_e q_u = c_e q_v
\]

Trong đó:
- p_e là production rate của producer trên edge.
- c_e là consumption rate của consumer trên edge.
- q_u là số firing của producer trong một chu kỳ.
- q_v là số firing của consumer trong một chu kỳ.

Áp dụng cho từng cạnh:

**Edge eAB:**

\[
2q_A = 1q_B
\]

**Edge eBC:**

\[
1q_B = 1q_C
\]

**Edge eCA:**

\[
1q_C = 2q_A
\]

Suy ra:

\[
q_B = 2q_A,\quad q_C = q_B = 2q_A
\]

Chọn q_A = 1 để có vector nguyên dương nhỏ nhất:

\[
\boxed{q = (q_A,q_B,q_C) = (1,2,2)}
\]

### 4.1. Kiểm tra từng edge

| Edge | Tokens sản xuất trong chu kỳ | Tokens tiêu thụ trong chu kỳ | Cân bằng |
| --- | ---: | ---: | --- |
| eAB | 1 × 2 = 2 | 2 × 1 = 2 | PASS |
| eBC | 2 × 1 = 2 | 2 × 1 = 2 | PASS |
| eCA | 2 × 1 = 2 | 1 × 2 = 2 | PASS |

Repetition vector cho biết số lần firing cần thiết trong một chu kỳ cân bằng. Nó chưa cho biết lịch nào thực thi được từ marking ban đầu. Ta cần kiểm tra token availability riêng.

## 5. Vì sao cần hai token ban đầu trên feedback edge?

Actor A cần tiêu thụ hai token từ eCA. Nếu initial marking của eCA bằng 0 hoặc 1, A chưa thể firing.

Ban đầu:

| Edge | Initial tokens |
| --- | ---: |
| eAB | 0 |
| eBC | 0 |
| eCA | 2 |

Vì eCA có hai token, A được phép firing đầu tiên. A tiêu thụ hai token đó và phát hai token lên eAB. B có thể firing một lần; sau đó C có một token để tiêu thụ và phát một token về eCA. Quá trình B → C lặp lại thêm một lần để khôi phục đủ hai token cho A.

Initial token trên feedback edge đóng vai trò delay/state ban đầu của vòng. Nếu bỏ chúng, phương trình cân bằng vẫn đúng nhưng lịch không thể bắt đầu từ marking rỗng.

### 5.1. Cân bằng đại số không tự chứng minh không deadlock

Một repetition vector dương cho biết lượng sản xuất/tiêu thụ khớp nhau sau một chu kỳ. Nó không thay thế việc kiểm tra:
- Initial marking có đủ token để khởi động không?
- Có lịch firing nào không bị underflow không?
- Có actor nào cần token mà không có actor nào có thể tạo token đó không?
- FIFO có đủ capacity cho lịch đã chọn không?

Đó là lý do project cần cả balance checker và schedule simulator.

## 6. Xây dựng lịch firing hợp lệ

Với initial marking đã cho, chọn lịch:

\[
A \rightarrow B \rightarrow C \rightarrow B \rightarrow C
\]

Số lần firing:
- A: 1 lần.
- B: 2 lần.
- C: 2 lần.

Lịch này khớp repetition vector (1, 2, 2).

### 6.1. Theo dõi marking từng bước

Ký hiệu marking là (eAB, eBC, eCA).

| Bước | Firing | Token trước firing | Token sau firing | Giải thích |
| ---: | --- | --- | --- | --- |
| 0 | — | — | (0, 0, 2) | Initial marking |
| 1 | A | (0, 0, 2) | (2, 0, 0) | A lấy 2 từ eCA, phát 2 lên eAB |
| 2 | B | (2, 0, 0) | (1, 1, 0) | B lấy 1 từ eAB, phát 1 lên eBC |
| 3 | C | (1, 1, 0) | (1, 0, 1) | C lấy 1 từ eBC, phát 1 lên eCA |
| 4 | B | (1, 0, 1) | (0, 1, 1) | B lấy token còn lại từ eAB |
| 5 | C | (0, 1, 1) | (0, 0, 2) | C hoàn tất vòng feedback |

Marking cuối bằng marking ban đầu:

\[
M_{final} = (0,0,2) = M_{initial}
\]

Đây là bằng chứng một chu kỳ schedule hoàn tất và đưa số token trong mỗi edge về trạng thái ban đầu.

### 6.2. Peak token count

Trong lịch đã chọn:
- eAB đạt tối đa 2 token ngay sau A firing.
- eBC đạt tối đa 1 token sau B firing.
- eCA không vượt quá 2 token.

Vì vậy, dung lượng FIFO tối thiểu đủ cho lịch tuần tự này là:

| Edge | Peak tokens | Capacity tối thiểu theo lịch |
| --- | ---: | ---: |
| eAB | 2 | 2 |
| eBC | 1 | 1 |
| eCA | 2 | 2 |

Đây là capacity cần cho lịch tham chiếu tuần tự. Khi runtime cho phép firing song song hoặc producer chạy trước consumer, peak occupancy có thể lớn hơn. Cần mô phỏng hoặc phân tích lịch thực thi tương ứng.

## 7. Điều kiện một firing được phép

Trước khi actor firing, checker phải kiểm tra mọi input edge có đủ token.

Với actor v và input edge e:

\[
tokens(e) \ge c_e
\]

Nếu một input không đủ token, firing không hợp lệ. Không được cho token count âm hoặc âm thầm bỏ qua input.

Quy trình mô phỏng một firing:
1. Xác định tất cả edge đi vào actor.
2. Kiểm tra token count trên từng edge.
3. Nếu bất kỳ input nào thiếu token, từ chối firing.
4. Trừ consumption rate khỏi tất cả input edge.
5. Cộng production rate vào tất cả output edge.
6. Cập nhật peak occupancy.
7. Ghi lại marking để phục vụ audit/debug.

Kiểm tra tất cả input trước khi thay đổi marking giúp tránh trạng thái cập nhật dở dang khi một input khác không đủ token.

## 8. Triển khai checker bằng Java

Dùng Java 17 trở lên để sử dụng record. Mỗi edge giữ tên, producer, production rate, consumer, consumption rate và initial token count.

~~~java
import java.util.*;

public class SdfBalanceCheck {

    record Edge(
        String name,
        String source,
        int productionRate,
        String target,
        int consumptionRate,
        int initialTokens
    ) {}

    static boolean isBalanced(
        List<Edge> edges,
        Map<String, Integer> repetitions
    ) {
        for (Edge edge : edges) {
            int produced =
                repetitions.get(edge.source()) * edge.productionRate();

            int consumed =
                repetitions.get(edge.target()) * edge.consumptionRate();

            if (produced != consumed) {
                return false;
            }
        }
        return true;
    }

    static void fire(
        String actor,
        List<Edge> edges,
        Map<String, Integer> tokens
    ) {
        // Check every input before changing any marking.
        for (Edge edge : edges) {
            if (edge.target().equals(actor)
                    && tokens.get(edge.name()) < edge.consumptionRate()) {
                throw new IllegalStateException(
                    "Not enough tokens on " + edge.name()
                    + " before actor " + actor
                );
            }
        }

        // Consume input tokens.
        for (Edge edge : edges) {
            if (edge.target().equals(actor)) {
                tokens.put(
                    edge.name(),
                    tokens.get(edge.name()) - edge.consumptionRate()
                );
            }
        }

        // Produce output tokens.
        for (Edge edge : edges) {
            if (edge.source().equals(actor)) {
                tokens.put(
                    edge.name(),
                    tokens.get(edge.name()) + edge.productionRate()
                );
            }
        }
    }

    static int gcd(int a, int b) {
        while (b != 0) {
            int next = a % b;
            a = b;
            b = next;
        }
        return Math.abs(a);
    }

    static boolean isPrimitive(Map<String, Integer> repetitions) {
        int divisor = 0;
        for (int value : repetitions.values()) {
            if (value <= 0) {
                return false;
            }
            divisor = divisor == 0 ? value : gcd(divisor, value);
        }
        return divisor == 1;
    }

    public static void main(String[] args) {
        List<Edge> edges = List.of(
            new Edge("eAB", "A", 2, "B", 1, 0),
            new Edge("eBC", "B", 1, "C", 1, 0),
            new Edge("eCA", "C", 1, "A", 2, 2)
        );

        Map<String, Integer> repetitions = Map.of(
            "A", 1,
            "B", 2,
            "C", 2
        );

        if (!isPrimitive(repetitions)) {
            throw new IllegalStateException("Repetition vector is not primitive");
        }

        if (!isBalanced(edges, repetitions)) {
            throw new IllegalStateException("SDF graph is not balanced");
        }

        Map<String, Integer> initial = new LinkedHashMap<>();
        for (Edge edge : edges) {
            initial.put(edge.name(), edge.initialTokens());
        }

        Map<String, Integer> tokens = new LinkedHashMap<>(initial);
        Map<String, Integer> fired = new LinkedHashMap<>();
        Map<String, Integer> peak = new LinkedHashMap<>(initial);

        for (String actor : repetitions.keySet()) {
            fired.put(actor, 0);
        }

        List<String> schedule = List.of("A", "B", "C", "B", "C");

        for (String actor : schedule) {
            fire(actor, edges, tokens);
            fired.merge(actor, 1, Integer::sum);

            for (Edge edge : edges) {
                peak.put(
                    edge.name(),
                    Math.max(peak.get(edge.name()), tokens.get(edge.name()))
                );
            }
        }

        if (!fired.equals(repetitions)) {
            throw new IllegalStateException("Schedule firing counts do not match q");
        }

        if (!tokens.equals(initial)) {
            throw new IllegalStateException("Final marking differs from initial marking");
        }

        System.out.println("Balanced: true");
        System.out.println("Repetition vector: " + repetitions);
        System.out.println("Schedule: " + schedule);
        System.out.println("Firing counts: " + fired);
        System.out.println("Initial marking: " + initial);
        System.out.println("Final marking: " + tokens);
        System.out.println("Peak tokens: " + peak);
    }
}
~~~

### 8.1. Giải thích các phần của checker

**isBalanced** kiểm tra phương trình production/consumption trên từng edge. Nếu một cạnh không cân bằng, graph không thỏa repetition vector đã cung cấp.

**isPrimitive** kiểm tra các thành phần của vector đều dương và ước chung lớn nhất bằng 1. Điều này bảo đảm vector không phải bội số nguyên của một vector nhỏ hơn.

**fire** kiểm tra đủ token trên mọi input trước, sau đó mới consume và produce. Hàm ném exception nếu lịch yêu cầu actor firing khi FIFO chưa đủ token.

**main** tạo graph, đánh dấu ban đầu, chạy schedule, đếm firing, theo dõi peak token count và xác minh marking cuối.

Checker này tập trung vào tính nhất quán của một graph đã khai báo và một repetition vector ứng viên. Nó chưa tự giải hệ phương trình tổng quát, chưa kiểm tra actor name trùng/lỗi schema và chưa tối ưu schedule.

## 9. Kết quả mong đợi

Với graph và lịch đã chọn, chương trình phải xác nhận:

~~~text
Balanced: true
Repetition vector: {A=1, B=2, C=2}
Schedule: [A, B, C, B, C]
Firing counts: {A=1, B=2, C=2}
Initial marking: {eAB=0, eBC=0, eCA=2}
Final marking: {eAB=0, eBC=0, eCA=2}
Peak tokens: {eAB=2, eBC=1, eCA=2}
~~~

Thứ tự in các key trong Map có thể khác tùy implementation; nội dung và giá trị mới là điều cần kiểm tra. Nếu dùng Map có thứ tự như LinkedHashMap cho kết quả hiển thị, output sẽ dễ so sánh hơn.

## 10. Kiểm tra lịch và token underflow

Hãy thử thay lịch đúng bằng một số lịch sai:

| Lịch thử | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| A, B, C, B, C | PASS | Mỗi firing có đủ input và vector khớp |
| B, A, C, B, C | FAIL | B cần 1 token eAB nhưng ban đầu eAB rỗng |
| A, B, B, C, C | PASS | Hai lần B tạo đủ token cho hai lần C |
| A, B, C, C, B | FAIL | C lần hai chưa có token thứ hai trên eBC |
| A, B, C, B | FAIL | Firing count chưa đủ repetition vector và marking chưa khôi phục |

Một lịch có thể có nhiều thứ tự hợp lệ. Điều kiện là mọi firing đều đủ token và số lần firing trong chu kỳ khớp repetition vector.

Lưu ý: lịch A, B, B, C, C cũng hợp lệ với FIFO count của graph này; marking sau firing thứ hai của B có eBC = 2 và C có thể tiêu thụ hai token liên tiếp.

## 11. Các kiểm tra âm cần bổ sung

Một checker hữu ích cần chứng minh nó từ chối dữ liệu sai. Hãy thêm test cho các trường hợp:

1. **Sai production rate:** đổi A production trên eAB từ 2 thành 3; vector cũ không còn cân bằng.
2. **Sai consumption rate:** đổi B consumption trên eAB từ 1 thành 2; phương trình edge thay đổi.
3. **Repetition vector bằng zero:** đặt q_A = 0; vector không hợp lệ.
4. **Vector không primitive:** dùng (2, 4, 4); vẫn cân bằng nhưng không tối giản.
5. **Thiếu initial token:** đổi eCA initial tokens từ 2 thành 1; A không thể firing đầu tiên.
6. **Lịch sai thứ tự:** chạy B trước A; checker phải báo thiếu token eAB.
7. **Thiếu firing:** bỏ lần C cuối; firing count không khớp q và marking chưa trở về ban đầu.
8. **Thừa firing:** thêm một lần B sau chu kỳ; thiếu token eAB.
9. **Final marking sai:** thay đổi production/consumption hoặc lịch để trạng thái cuối khác trạng thái đầu.
10. **Capacity overflow:** đặt capacity eAB bằng 1; lịch A trước B tạo hai token nên vượt capacity.

Đừng chỉ kiểm tra kết quả PASS của một happy path. Negative test xác minh checker thật sự bảo vệ invariant.

## 12. Phân biệt consistency, schedulability và bounded buffer

Ba thuộc tính cần được báo cáo riêng:

| Thuộc tính | Ý nghĩa | Cách kiểm tra trong dự án |
| --- | --- | --- |
| Consistency | Tổng production bằng tổng consumption trên mỗi edge trong chu kỳ | Phương trình cân bằng |
| Schedulability | Có lịch firing thực thi được từ initial marking | Mô phỏng token availability |
| Bounded buffer | Lịch có peak occupancy hữu hạn và không vượt capacity | Theo dõi peak token count và so với capacity |

Một graph cân bằng có thể vẫn không khởi chạy nếu initial marking không đủ. Một schedule hợp lệ có thể cần buffer lớn hơn cấu hình runtime. Vì vậy không gộp ba kết quả này thành một boolean duy nhất trong báo cáo.

### 12.1. Token balance không phải dữ liệu correctness đầy đủ

Checker đếm token, không kiểm tra nội dung token. Một mạng có thể cân bằng số lượng nhưng actor vẫn tính sai giá trị hoặc đổi thứ tự dữ liệu không đúng nghiệp vụ.

Trong hệ thống thực, cần thêm test nội dung:
- Token đầu vào nào tạo token đầu ra nào.
- Giá trị có được bảo toàn hoặc biến đổi đúng không.
- FIFO có giữ thứ tự không.
- Actor có side effect hoặc state transition đúng không.
- Replay có tạo duplicate không.

## 13. Vì sao repetition vector phải là số nguyên dương?

Số lần firing không thể là âm hoặc phân số. Vector q phải gồm số nguyên dương. Nếu tất cả thành phần có ước chung lớn hơn 1, vector là một chu kỳ lớn hơn mức cần thiết.

Ví dụ (2, 4, 4) là bội của (1, 2, 2). Cả hai đều thỏa phương trình cân bằng, nhưng vector thứ hai là primitive repetition vector.

Với graph lớn, có thể giải hệ phương trình tuyến tính trên số hữu tỉ rồi chuẩn hóa về vector nguyên tối giản. Nếu graph không liên thông, mỗi connected component có thể có scale tự do riêng. Nếu các phương trình mâu thuẫn hoặc không có nghiệm dương, graph không có repetition vector dương cho các actor liên quan.

Checker trong ví dụ nhận vector do người dùng cung cấp; bước tự động giải hệ phương trình là phần mở rộng.

## 14. Thay đổi initial marking và quan sát deadlock

Thử các marking:
- eCA = 0: không actor nào có đủ input để bắt đầu.
- eCA = 1: A vẫn chưa đủ hai token.
- eCA = 2: A có thể firing.
- eCA = 3: A có thể firing, nhưng sau một chu kỳ có thể còn token dư nếu lịch không tiêu thụ thêm; cần phân tích marking và chu kỳ tiếp theo.

Initial token ảnh hưởng startup và trạng thái vận hành. Nó không thay đổi phương trình cân bằng rate, nhưng có thể thay đổi khả năng schedule và peak buffer.

Một actor không firing được ở một thời điểm không luôn đồng nghĩa graph deadlock vĩnh viễn; có thể actor khác vẫn firing và tạo token cần thiết. Deadlock xảy ra khi không còn firing nào có thể tiến triển trong khi hệ thống chưa hoàn tất theo contract.

## 15. SDF, CSDF và dynamic dataflow

SDF giả định rate cố định mỗi firing. Một số hệ thống có rate thay đổi theo phase hoặc dữ liệu:
- **Cyclo-Static Dataflow (CSDF):** rate thay đổi theo chu kỳ phase đã biết.
- **Dynamic Dataflow:** rate hoặc cấu trúc phụ thuộc dữ liệu/runtime.
- **Kahn Process Network:** process giao tiếp qua FIFO và đọc/ghi theo mô hình blocking, không nhất thiết có rate cố định như SDF.

Không áp dụng repetition vector SDF đơn giản cho mạng có rate thay đổi tùy dữ liệu mà không mở rộng mô hình. Nếu actor có thể tiêu thụ số token khác nhau theo input, cần phân tích semantics của mô hình tương ứng.

## 16. Mở rộng project

Sau khi checker cơ bản hoạt động, có thể mở rộng:

### 16.1. Tự giải repetition vector

Xây dựng solver:
1. Tạo một phương trình cho mỗi edge.
2. Chọn một actor làm biến chuẩn hóa.
3. Lan truyền tỷ lệ q giữa các actor.
4. Phát hiện mâu thuẫn khi một actor nhận hai tỷ lệ khác nhau.
5. Quy đồng mẫu số để có vector nguyên.
6. Chia ước chung lớn nhất để thu vector primitive.
7. Xác minh lại mọi phương trình.

Với graph phức tạp, cần dùng thuật toán giải hệ tuyến tính hữu tỉ và phân tích từng connected component thay vì lan truyền đơn giản.

### 16.2. Tìm schedule tự động

Một scheduler tham chiếu có thể:
1. Liệt kê actor còn số firing chưa đạt q.
2. Chọn actor có đủ token trên mọi input.
3. Firing actor và cập nhật marking.
4. Lặp đến khi mọi actor đạt q.
5. Nếu chưa hoàn tất mà không actor nào enabled, báo deadlock theo marking hiện tại.

Scheduler greedy có thể tìm được một schedule nhưng không nhất thiết tìm schedule tối ưu buffer. Với graph lớn, lựa chọn thứ tự firing là bài toán tối ưu riêng.

### 16.3. Thêm FIFO capacity

Thêm capacity cho từng edge. Trước firing, kiểm tra:
- Input đủ token để consume.
- Sau khi consume và produce, output không vượt capacity.
- Nếu không đủ chỗ, actor phải chờ hoặc scheduler chọn actor khác.

Cần thống nhất semantics firing nguyên tử hay consume/produce từng bước. Ví dụ checker dùng firing nguyên tử: xác minh input trước, consume rồi produce.

## 17. Tiêu chí nghiệm thu

Dự án được xem là hoàn thành khi:

- [ ] Graph có đúng ba actor A, B, C và ba edge eAB, eBC, eCA.
- [ ] Production/consumption rate được khai báo rõ.
- [ ] Phương trình cân bằng của cả ba edge được viết đúng.
- [ ] Repetition vector tối giản là (1, 2, 2).
- [ ] Initial marking là (0, 0, 2).
- [ ] Lịch A, B, C, B, C thực thi không underflow.
- [ ] Firing count khớp repetition vector.
- [ ] Final marking bằng initial marking.
- [ ] Peak occupancy được ghi nhận.
- [ ] Negative test phát hiện lịch sai và vector sai.
- [ ] Báo cáo phân biệt consistency, schedulability và bounded buffer.
- [ ] Giải thích rõ token count không thay thế kiểm thử nội dung dữ liệu.

## 18. Bài tập mở rộng

1. Thay production rate của A trên eAB thành 3. Hãy giải lại phương trình và cho biết có repetition vector dương với các rate còn lại không.
2. Tăng consumption rate của A trên eCA thành 3. Tìm rate cần thay đổi để mạng cân bằng.
3. Tìm mọi lịch tuần tự hợp lệ cho repetition vector (1, 2, 2) với initial marking (0, 0, 2).
4. So sánh peak occupancy của các lịch hợp lệ.
5. Đặt capacity eAB = 1 và chứng minh lịch A trước B không thể thực thi với firing nguyên tử.
6. Thêm một actor D đọc kết quả từ B nhưng không tiêu thụ token của eAB; mô hình hóa fork bằng hai edge riêng và viết lại balance equations.
7. Thêm token payload và xác minh actor C thực sự tạo feedback value đúng.
8. Thêm sequence number để kiểm tra FIFO ordering.
9. Xây dựng scheduler greedy và phát hiện deadlock khi không actor nào enabled.
10. Viết báo cáo so sánh SDF với CSDF cho một actor có hai phase production rate khác nhau.

## 19. Câu hỏi tự kiểm tra

1. **Production rate là gì?** Số token actor phát trên một edge mỗi firing.
2. **Consumption rate là gì?** Số token actor lấy từ edge mỗi firing.
3. **Phương trình cân bằng cho edge là gì?** Production rate nhân số firing producer bằng consumption rate nhân số firing consumer.
4. **Repetition vector của mạng này là gì?** (1, 2, 2).
5. **Vì sao cần hai initial token trên eCA?** Actor A cần tiêu thụ hai token để firing đầu tiên.
6. **Balance vector có bảo đảm lịch chạy được không?** Không; phải kiểm tra initial marking và token availability.
7. **Marking là gì?** Số token hiện có trên từng FIFO edge.
8. **Vì sao final marking cần bằng initial marking?** Để chu kỳ firing có thể lặp lại với cùng trạng thái token.
9. **Peak occupancy dùng để làm gì?** Ước lượng capacity FIFO cần cho lịch đã chọn.
10. **SDF khác dynamic dataflow ở đâu?** SDF có production/consumption rate cố định mỗi firing; dynamic dataflow có rate phụ thuộc dữ liệu/runtime.

## 20. Kết luận

Dự án đã xây dựng một mạng SDF vòng kín với ba actor và ba FIFO edge. Từ các production/consumption rate, ta lập được phương trình cân bằng và tìm repetition vector primitive (1, 2, 2). Hai token ban đầu trên feedback edge cho phép actor A bắt đầu; lịch A, B, C, B, C thực thi không underflow và đưa marking cuối trở về marking ban đầu.

Bài học quan trọng là phải kiểm tra riêng consistency, schedulability và bounded buffer. Phương trình cân bằng chứng minh lượng token khớp sau một chu kỳ; mô phỏng lịch chứng minh actor có đủ input; peak occupancy cho biết buffer cần bao nhiêu chỗ. Khi mở rộng sang runtime song song hoặc mạng phân tán, cần xét thêm lịch thực tế, capacity, failure và semantics của token payload.
