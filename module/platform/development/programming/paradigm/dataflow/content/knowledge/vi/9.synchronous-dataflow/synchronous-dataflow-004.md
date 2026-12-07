# Vector số lần kích hoạt trong một chu kỳ

Trong **Synchronous Dataflow (SDF)**, mỗi tiến trình (actor) tiêu thụ và phát ra một số lượng token **cố định, biết trước ở mỗi lần kích hoạt (firing)**. Nhờ biết trước các tốc độ sản xuất và tiêu thụ này, ta có thể tính số lần mỗi actor cần chạy trong một chu kỳ để toàn bộ đồ thị cân bằng dữ liệu.

Vector biểu diễn số lần kích hoạt đó gọi là **repetition vector**. Nó là cơ sở để lập lịch tĩnh, ước lượng dung lượng buffer và kiểm tra tính nhất quán của đồ thị. Tuy nhiên, repetition vector chỉ trả lời **mỗi actor cần chạy bao nhiêu lần trong một chu kỳ**; nó chưa tự chỉ ra thứ tự chạy, chưa chứng minh mọi lịch đều không deadlock và cũng không quyết định thời gian thực thi.

## 1. Nhắc lại giả thiết của Synchronous Dataflow

Một đồ thị SDF có các actor nối với nhau bằng các kênh FIFO. Với mỗi cạnh, số token được sản xuất và tiêu thụ trong một lần firing là hằng số:

- **Production rate \(p\):** số token actor nguồn ghi vào cạnh mỗi lần firing.
- **Consumption rate \(c\):** số token actor đích lấy khỏi cạnh mỗi lần firing.
- **Initial tokens \(d\):** số token có sẵn trên cạnh trước khi bắt đầu lịch (nếu có).

Một firing hợp lệ phải có đủ token đầu vào theo consumption rate. Trong mô hình cơ bản, firing tiêu thụ và tạo token theo quy tắc đã khai báo; actor không tùy ý đổi số token theo giá trị dữ liệu.

```mermaid
flowchart LR
    A["Actor A"] -->|"p = 2 token / firing"| Q["FIFO channel"]
    Q -->|"c = 3 token / firing"| B["Actor B"]
```

Ví dụ trên có nghĩa: mỗi lần A chạy, nó thêm 2 token vào kênh; mỗi lần B chạy, nó lấy 3 token ra. Nếu chỉ xét cạnh này và không có token ban đầu, số lần chạy của A và B phải được phối hợp để lượng token không tăng hoặc giảm mãi sau mỗi chu kỳ.

SDF phù hợp khi tốc độ giao tiếp có thể xác định trước, ví dụ bộ giải mã tín hiệu, xử lý ảnh theo block, pipeline DSP hoặc một đồ thị tính toán mà mỗi bước luôn tiêu thụ/phát số mẫu cố định. Nếu số token phụ thuộc vào giá trị dữ liệu hoặc nhánh điều kiện, cần mô hình động hoặc một biến thể khác như CSDF/parameterized dataflow.

## 2. Phương trình cân bằng trên một cạnh

Giả sử cạnh \(e\) nối actor \(A\) đến actor \(B\):

- A chạy \(q_A\) lần, mỗi lần phát \(p\) token, tổng cộng \(q_Ap\) token.
- B chạy \(q_B\) lần, mỗi lần lấy \(c\) token, tổng cộng \(q_Bc\) token.

Để sau một chu kỳ lượng token trên cạnh trở lại như ban đầu, ta cần:

\[
q_A p = q_B c
\]

Hay:

\[
\frac{q_A}{q_B} = \frac{c}{p}
\]

Đây là **phương trình cân bằng (balance equation)** của cạnh. Lưu ý tỷ lệ số lần kích hoạt là consumption/production, không phải production/consumption.

Ví dụ A phát 2 token mỗi firing, B tiêu thụ 3 token mỗi firing:

\[
2q_A = 3q_B
\]

Nghiệm số nguyên dương tối tiểu là \(q_A=3,\ q_B=2\). Trong một chu kỳ cân bằng, A chạy 3 lần và B chạy 2 lần; tổng sản xuất và tiêu thụ đều bằng 6 token.

Nếu có \(d\) token ban đầu trên cạnh, số token sau một chu kỳ là:

\[
d + q_Ap - q_Bc
\]

Phương trình cân bằng làm số token cuối chu kỳ bằng \(d\). Initial tokens ảnh hưởng **khả năng bắt đầu và thứ tự firing**, nhưng không thay đổi phương trình cân bằng tổng thể khi chu kỳ hoàn tất.

## 3. Repetition vector của toàn đồ thị

Với \(n\) actor, repetition vector là:

\[
\mathbf{q} =
\begin{bmatrix}
q_1 & q_2 & \cdots & q_n
\end{bmatrix}^{T}
\]

Trong đó \(q_i\) là số lần actor \(i\) cần firing trong một chu kỳ lặp. Mỗi cạnh tạo ra một phương trình cân bằng. Tập phương trình có thể viết dưới dạng:

\[
\Gamma\mathbf{q} = \mathbf{0}
\]

\(\Gamma\) là **topology matrix** (ma trận cấu trúc) với quy ước mỗi hàng ứng với một cạnh: hệ số tại actor nguồn là production rate, tại actor đích là âm của consumption rate; các actor không liên quan có hệ số 0.

Nếu tồn tại nghiệm nguyên dương, ta có thể nhân hoặc chia theo ước chung để tìm **nghiệm nguyên dương tối tiểu** (minimal positive integer solution). Vector này cho tỷ lệ số lần firing cần thiết của các actor trong một chu kỳ.

### Ví dụ đồ thị ba actor

Xét ba actor A, B, C và ba cạnh:

| Cạnh | Production rate | Consumption rate | Phương trình cân bằng |
| --- | ---: | ---: | --- |
| A → B | A phát 2 | B lấy 3 | \(2q_A=3q_B\) |
| A → C | A phát 1 | C lấy 3 | \(q_A=3q_C\) |
| B → C | B phát 1 | C lấy 2 | \(q_B=2q_C\) |

Sơ đồ:

```mermaid
flowchart LR
    A["A"] -->|"2"| B["B"]
    A -->|"1"| C["C"]
    B -->|"1"| C
```

Giải hệ:

\[
\begin{aligned}
2q_A &= 3q_B\\
q_A &= 3q_C\\
q_B &= 2q_C
\end{aligned}
\]

Chọn \(q_C=1\), ta có \(q_B=2\) và \(q_A=3\). Vậy:

\[
\boxed{\mathbf{q}=(q_A,q_B,q_C)^T=(3,2,1)^T}
\]

Kiểm tra lượng token trong một chu kỳ:

- A chạy 3 lần, phát \(3\times2=6\) token lên A→B và \(3\times1=3\) token lên A→C.
- B chạy 2 lần, tiêu thụ \(2\times3=6\) token từ A→B và phát \(2\times1=2\) token lên B→C.
- C chạy 1 lần, tiêu thụ \(1\times3=3\) token từ A→C và \(1\times2=2\) token từ B→C.

Mỗi cạnh có lượng token sản xuất bằng lượng tiêu thụ. Sau chu kỳ, số token tồn trên mỗi cạnh trở về mức ban đầu.

### Ma trận topology

Với thứ tự cột A, B, C và thứ tự hàng A→B, A→C, B→C:

\[
\Gamma =
\begin{bmatrix}
2 & -3 & 0\\
1 & 0 & -3\\
0 & 1 & -2
\end{bmatrix}
\]

Thay \(\mathbf q=(3,2,1)^T\):

\[
\Gamma\mathbf q =
\begin{bmatrix}
2(3)-3(2)\\
1(3)-3(1)\\
1(2)-2(1)
\end{bmatrix}
=
\begin{bmatrix}
0\\0\\0
\end{bmatrix}
\]

Do đó vector thỏa tất cả phương trình cân bằng. Nếu một phương trình không tương thích với các phương trình còn lại, đồ thị không có repetition vector dương thỏa tất cả các cạnh theo các rate đã khai báo.

## 4. Từ repetition vector đến lịch lặp

Repetition vector cho **số lần firing**, không cho thứ tự firing. Một lịch lặp (periodic schedule) là một chuỗi actor sao cho:

1. Mỗi actor xuất hiện đúng số lần trong repetition vector.
2. Tại thời điểm actor chạy, mọi cạnh đầu vào có đủ token để tiêu thụ.
3. Các firing tuân thủ quy tắc sản xuất/tiêu thụ trên từng cạnh.
4. Sau khi hoàn thành chu kỳ, số token trên các cạnh trở lại marking ban đầu.

Với \(\mathbf q=(3,2,1)\), một lịch hợp lệ cho đồ thị ví dụ là:

\[
\boxed{A,\ A,\ B,\ A,\ B,\ C}
\]

Theo dõi lượng token:

| Bước | Firing | A→B sau bước | A→C sau bước | B→C sau bước |
| ---: | --- | ---: | ---: | ---: |
| 0 | Ban đầu | 0 | 0 | 0 |
| 1 | A | 2 | 1 | 0 |
| 2 | A | 4 | 2 | 0 |
| 3 | B | 1 | 2 | 1 |
| 4 | A | 3 | 3 | 1 |
| 5 | B | 0 | 3 | 2 |
| 6 | C | 0 | 0 | 0 |

Mỗi lần B chạy cần 3 token trên A→B; lịch đã chờ đến bước 3 mới kích hoạt B lần đầu. C cần đồng thời 3 token trên A→C và 2 token trên B→C; vì thế C chỉ chạy ở bước cuối.

Lịch khác cũng có thể hợp lệ. Chẳng hạn \(A,A,A,B,B,C\) vẫn cân bằng và đủ dữ liệu, nhưng A→B tạm thời chứa 6 token thay vì tối đa 4 token trong lịch trên. **Thứ tự lịch ảnh hưởng buffer peak**, dù repetition vector không đổi.

## 5. Repetition vector không tự chứng minh lịch hợp lệ

Một vector dương thỏa \(\Gamma\mathbf q=0\) chứng minh **cân bằng số token sau một chu kỳ**, nhưng chưa chứng minh:

- Có thể bắt đầu firing từ trạng thái token ban đầu hay không.
- Có thứ tự firing nào tránh deadlock hay không.
- Dung lượng buffer cần thiết là bao nhiêu.
- Mọi actor có thể tiến triển dưới scheduler thực tế hay không.
- Một chu kỳ có kết thúc về mặt thời gian hay không.

Ví dụ hai actor A và B tạo vòng:

```mermaid
flowchart LR
    A["A: consume 1, produce 1"] -->|"FIFO"| B["B: consume 1, produce 1"]
    B -->|"FIFO"| A
```

Phương trình cân bằng cho \(q_A=q_B\), nên \((1,1)\) là một repetition vector. Nhưng nếu hai cạnh đều ban đầu rỗng và cả A lẫn B đều cần đọc trước khi ghi, cả hai sẽ block ngay từ đầu. Vector cân bằng không tạo ra token khởi đầu.

Nếu có ít nhất một token ban đầu trên một cạnh và quy tắc firing phù hợp, vòng có thể tiến triển. Initial tokens là một phần của **initial marking** và có ảnh hưởng đến khả năng lập lịch, deadlock và dung lượng buffer.

## 6. Consistency, repetition vector và topology matrix

Trong SDF, **consistency** thường được dùng để chỉ việc tồn tại một repetition vector dương thỏa các phương trình cân bằng trên toàn đồ thị. Nếu không tồn tại vector như vậy, số token trên ít nhất một cạnh sẽ tăng hoặc giảm qua mỗi lần lặp chu kỳ, trừ khi có thay đổi khác trong semantics.

Một số trường hợp:

| Tình huống | Ý nghĩa |
| --- | --- |
| Có nghiệm nguyên dương | Tỷ lệ firing có thể cân bằng trên tất cả cạnh |
| Chỉ có nghiệm tầm thường \(\mathbf q=0\) | Không có chu kỳ firing dương |
| Phương trình mâu thuẫn | Các rate không tương thích; không có vector cân bằng dương |
| Đồ thị rời rạc thành nhiều thành phần | Mỗi thành phần có thể có repetition ratio riêng; tỷ lệ toàn cục cần chọn cách kết hợp |
| Có nghiệm nhưng lịch bị deadlock từ initial marking | Consistency không đủ bảo đảm khả năng bắt đầu hoặc hoàn tất lịch |

Với đồ thị liên thông phù hợp và các ràng buộc nhất quán, nghiệm dương thường xác định tỷ lệ firing duy nhất đến một hệ số nhân. Khi tìm vector nguyên tối tiểu, ta chọn hệ số để tất cả thành phần là số nguyên dương và chia cho ước chung lớn nhất.

Nếu graph có nhiều thành phần độc lập, mỗi thành phần có thể có một tỷ lệ riêng. Ta không nên khẳng định một vector duy nhất cho toàn graph nếu chưa quy định cách ghép chu kỳ của các thành phần.

## 7. Dung lượng buffer và lựa chọn lịch

Repetition vector cho biết tổng số token qua một chu kỳ, nhưng **không cho biết buffer lớn nhất tại mọi thời điểm**. Buffer peak phụ thuộc thứ tự actor trong lịch.

Trong ví dụ A/B/C:

- Lịch \(A,A,B,A,B,C\) cần tối đa 4 token trên A→B, 3 token trên A→C và 2 token trên B→C.
- Lịch \(A,A,A,B,B,C\) cần tối đa 6 token trên A→B, 3 token trên A→C và 2 token trên B→C.

Nếu mục tiêu là giảm bộ nhớ, ta có thể chọn lịch làm giảm lượng token tồn đồng thời, miễn lịch vẫn hợp lệ. Trong một số đồ thị, tìm lịch có buffer tối thiểu là một bài toán tối ưu riêng; repetition vector chỉ là bước đầu.

### Các mục tiêu khi lập lịch tĩnh

| Mục tiêu | Điều cần cân nhắc |
| --- | --- |
| Giảm peak buffer | Sắp xếp firing để consumer lấy token sớm nhưng vẫn đủ đầu vào |
| Giảm thời gian hoàn thành | Khai thác song song giữa actor độc lập |
| Giảm chuyển context | Chain các firing phù hợp trên cùng worker |
| Tôn trọng giới hạn bộ nhớ | Không vượt dung lượng buffer hoặc RAM |
| Tôn trọng tài nguyên | Không chạy quá nhiều actor cạnh tranh cùng CPU/I/O |
| Tránh deadlock | Bảo đảm có actor đủ điều kiện để bắt đầu và tiến triển |

Một lịch tuần tự hợp lệ có thể cần ít buffer nhưng không tận dụng hết khả năng song song. Một lịch song song có thể tăng thông lượng nhưng đòi hỏi buffer lớn hơn. Vì vậy scheduler/optimizer cần cân bằng các mục tiêu theo yêu cầu hệ thống.

## 8. Mô phỏng lịch lặp bằng Java

Đoạn Java 17 dưới đây mô phỏng đồ thị ba actor. Mỗi firing tuân thủ rate cố định:

- A: phát 2 token lên A→B và 1 token lên A→C.
- B: tiêu thụ 3 token A→B, phát 1 token B→C.
- C: tiêu thụ 3 token A→C và 2 token B→C.

Lịch được chọn là \(A,A,B,A,B,C\), tương ứng repetition vector \((3,2,1)\).

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfRepetitionVectorDemo {
    private static int nextToken = 1;
    private static int aFirings = 0;

    // A: produce 2 tokens on AB and 1 token on AC.
    static void fireA(Deque<Integer> ab, Deque<Integer> ac) {
        ab.addLast(nextToken++);
        ab.addLast(nextToken++);
        ac.addLast(100 + aFirings++);
    }

    // B: consume 3 tokens from AB and produce 1 token on BC.
    static void fireB(Deque<Integer> ab, Deque<Integer> bc) {
        int x = ab.removeFirst();
        int y = ab.removeFirst();
        int z = ab.removeFirst();
        bc.addLast(x + y + z);
    }

    // C: consume 3 tokens from AC and 2 tokens from BC.
    static void fireC(
            Deque<Integer> ac,
            Deque<Integer> bc,
            Deque<Integer> output) {
        int c1 = ac.removeFirst();
        int c2 = ac.removeFirst();
        int c3 = ac.removeFirst();
        int b1 = bc.removeFirst();
        int b2 = bc.removeFirst();
        output.addLast(c1 + c2 + c3 + b1 + b2);
    }

    public static void main(String[] args) {
        Deque<Integer> ab = new ArrayDeque<>();
        Deque<Integer> ac = new ArrayDeque<>();
        Deque<Integer> bc = new ArrayDeque<>();
        Deque<Integer> output = new ArrayDeque<>();

        // Static schedule: A, A, B, A, B, C.
        fireA(ab, ac);
        fireA(ab, ac);
        fireB(ab, bc);
        fireA(ab, ac);
        fireB(ab, bc);
        fireC(ac, bc, output);

        System.out.println("repetition=(A:3, B:2, C:1)");
        System.out.println("output=" + output.removeFirst());
        System.out.println("remaining tokens: AB=" + ab.size()
                + ", AC=" + ac.size() + ", BC=" + bc.size());
    }
}
```

Lưu mã thành `SdfRepetitionVectorDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac SdfRepetitionVectorDemo.java
java SdfRepetitionVectorDemo
```

Đầu ra:

```text
repetition=(A:3, B:2, C:1)
output=324
remaining tokens: AB=0, AC=0, BC=0
```

Mã dùng `ArrayDeque` để mô phỏng channel FIFO trong một scheduler tuần tự. Nó minh họa rate và lịch lặp; **không phải runtime SDF song song**, không mô phỏng blocking, giới hạn buffer hoặc phân tích deadlock. Các lời gọi firing được viết theo lịch đã chọn để làm rõ quan hệ giữa vector và schedule.

## 9. Khi giả thiết SDF không còn phù hợp

SDF yêu cầu số token mỗi lần firing là cố định. Một số ứng dụng có tốc độ giao tiếp thay đổi theo trạng thái hoặc giá trị dữ liệu:

### Conditional SDF (CSDF)

Actor có thể có một chu kỳ hành vi với các phase; mỗi phase có production/consumption rate riêng, nhưng chuỗi rate lặp theo quy tắc xác định. Ví dụ một actor đọc header ở phase 1 rồi đọc payload ở các phase sau. Khi đó cần phân tích repetition theo **chu kỳ phase**, không chỉ một rate duy nhất.

### Dynamic Dataflow

Số token phát/tiêu thụ có thể phụ thuộc dữ liệu runtime, nhánh điều kiện hoặc kích thước gói. Không thể luôn xác định repetition vector cố định chỉ từ topology. Scheduler cần quyết định động dựa trên dữ liệu và điều kiện sẵn sàng.

### Parameterized / Scenario-aware Dataflow

Một số hệ thống có nhiều cấu hình hoặc kịch bản; mỗi cấu hình có thể tạo ra một bộ rate khác nhau. Có thể tính vector theo từng kịch bản, sau đó chọn lịch phù hợp khi biết tham số.

Không nên ép mọi pipeline vào SDF nếu rate thay đổi theo dữ liệu. Việc giả định rate cố định khi thực tế không cố định có thể gây thiếu token, dư token, chờ vô hạn hoặc sai kết quả.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Đảo tỷ lệ \(p/c\) khi lập phương trình | Phải cân bằng \(q_Ap=q_Bc\) | Viết tổng sản xuất và tiêu thụ trước khi rút tỷ lệ |
| Chọn nghiệm phân số hoặc số 0 | Repetition vector cần số lần firing nguyên dương | Quy đồng mẫu và chia ước chung lớn nhất |
| Nghĩ vector đã là lịch | Vector không xác định thứ tự firing | Tạo schedule và kiểm tra token availability |
| Nghĩ consistency đồng nghĩa deadlock-free | Initial marking và chu trình có thể khiến mọi actor chờ | Phân tích token ban đầu và firing sequence |
| Bỏ qua buffer peak | Các lịch có cùng vector nhưng peak memory khác nhau | Theo dõi token sau từng firing |
| Dùng SDF cho rate phụ thuộc dữ liệu | Rate không còn là hằng số | Chọn CSDF hoặc mô hình dataflow động |
| Coi lịch tuần tự là tối ưu thông lượng | Có thể bỏ lỡ parallelism giữa actor độc lập | Phân tích lịch song song và giới hạn tài nguyên |

## 11. Quy trình tìm repetition vector

Khi được giao một đồ thị SDF, có thể thực hiện theo các bước:

1. Liệt kê tất cả actor và hướng cạnh.
2. Ghi production rate \(p_e\) ở phía nguồn và consumption rate \(c_e\) ở phía đích cho từng cạnh.
3. Viết phương trình \(q_{\text{src}}p_e=q_{\text{dst}}c_e\).
4. Giải đồng thời toàn bộ hệ phương trình, không giải từng cạnh một cách độc lập rồi bỏ qua các ràng buộc khác.
5. Kiểm tra hệ có nghiệm dương hay không.
6. Quy đồng để có nghiệm nguyên dương và chia ước chung lớn nhất để tìm vector tối tiểu.
7. Tạo lịch firing, bắt đầu từ initial tokens, kiểm tra mỗi firing có đủ input.
8. Theo dõi số token sau từng bước để tính buffer peak và xác nhận marking trở lại sau chu kỳ.
9. Nếu đồ thị có vòng hoặc lịch không thể bắt đầu, xem lại initial tokens và cấu trúc phụ thuộc.

### Tự kiểm tra nhanh

**Câu 1:** Actor A phát 4 token mỗi firing, B tiêu thụ 6 token mỗi firing. Tỷ lệ repetition tối tiểu A:B là bao nhiêu?

*Đáp án:* \(4q_A=6q_B\), nên \(q_A:q_B=3:2\).

**Câu 2:** Vector \((3,2,1)\) có cho biết actor A chạy trước B không?

*Đáp án:* Không. Nó chỉ cho biết số lần firing trong một chu kỳ; thứ tự cần được xác định bằng lịch hợp lệ.

**Câu 3:** Một đồ thị có repetition vector dương có chắc chắn không deadlock không?

*Đáp án:* Không. Cần xét initial marking, cấu trúc chu trình và thứ tự firing.

**Câu 4:** Hai lịch có cùng repetition vector có thể cần buffer khác nhau không?

*Đáp án:* Có. Thứ tự firing quyết định lượng token tồn đồng thời và buffer peak.

## 12. Tổng kết

**Repetition vector** là công cụ cốt lõi để phân tích một đồ thị SDF. Nó được tìm bằng cách cân bằng tổng token sản xuất và tiêu thụ trên từng cạnh:

\[
\Gamma\mathbf q=\mathbf 0.
\]

Nghiệm nguyên dương tối tiểu cho biết số lần mỗi actor cần chạy trong một chu kỳ. Từ đó, ta xây dựng lịch firing hợp lệ, phân tích initial tokens, dung lượng buffer và khả năng tiến triển.

Hãy luôn phân biệt ba việc: **tìm vector cân bằng**, **xây dựng lịch thực thi** và **kiểm tra tính khả thi của lịch**. Vector không thay thế scheduler; consistency không tự bảo đảm deadlock-free; và một lịch hợp lệ chưa chắc tối ưu thời gian hoặc bộ nhớ. Nắm rõ những giới hạn này giúp áp dụng SDF chính xác trong các pipeline có tốc độ sản xuất/tiêu thụ cố định.
