# Phương trình cân bằng dữ liệu trên từng cạnh

Trong **Synchronous Dataflow (SDF)**, chương trình được biểu diễn bằng các actor (tác vụ) nối với nhau qua các cạnh mang token. Mỗi lần một actor thực thi (*firing*), nó tiêu thụ và tạo ra một số lượng token **đã biết trước và cố định** trên từng cạnh tương ứng.

Vì số token mỗi firing là cố định, ta có thể viết phương trình cho từng cạnh để xác định số lần mỗi actor phải firing trong một chu kỳ xử lý sao cho lượng token được tạo ra cân bằng với lượng token được tiêu thụ. Hệ phương trình này cho biết mạng có **nhất quán về số lượng dữ liệu** hay không và cung cấp cơ sở để lập lịch tĩnh, phân tích buffer và kiểm tra khả năng thực thi.

Bài học thuộc chương **Luồng đồng bộ** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là cách lập phương trình cân bằng, tìm repetition vector, đọc ý nghĩa của nghiệm và phân biệt tính nhất quán token với điều kiện tiến triển của mạng.

## 1. Actor, firing, token và cạnh trong SDF

Một đồ thị SDF có thể biểu diễn bằng `G = (V, E)`:

- **Actor** (`v ∈ V`): một tác vụ xử lý dữ liệu. Actor có thể là đọc nguồn, lọc, biến đổi, tổng hợp hoặc ghi kết quả.
- **Firing**: một lần thực thi actor. Mỗi firing tuân theo số lượng token tiêu thụ/phát đã khai báo.
- **Token**: đơn vị dữ liệu truyền qua cạnh; ví dụ một mẫu cảm biến, một số nguyên hoặc một bản ghi.
- **Edge** (`e ∈ E`): kênh có hướng nối producer với consumer.
- **Production rate** (`p_e`): số token actor nguồn tạo ra trên cạnh e trong một firing.
- **Consumption rate** (`c_e`): số token actor đích lấy từ cạnh e trong một firing.

Ví dụ một pipeline:

```mermaid
flowchart LR
    A["Actor A<br/>Source"] -->|"2 token / firing"| B["Actor B<br/>Transform"]
    B -->|"2 token / firing"| C["Actor C<br/>Sink"]
```

Nếu A firing một lần, nó ghi đúng 2 token lên cạnh A → B. Nếu B firing một lần, nó phải tiêu thụ đúng số token quy định trên mỗi input edge và tạo đúng số token quy định trên mỗi output edge.

**Synchronous** ở đây nói về tính cố định, được biết trước của tốc độ sản xuất/tiêu thụ token cho mỗi firing. Nó **không có nghĩa mọi actor phải chạy đồng thời trên cùng một nhịp đồng hồ**. Các actor vẫn có thể được scheduler thực thi vào những thời điểm khác nhau, miễn là đủ token đầu vào và các ràng buộc buffer được thỏa mãn.

## 2. Phương trình cân bằng trên một cạnh

Xét cạnh có hướng từ actor A sang actor B:

- A tạo `p` token mỗi lần firing.
- B tiêu thụ `c` token mỗi lần firing.
- Trong một chu kỳ lặp của toàn mạng, A firing `q_A` lần và B firing `q_B` lần.

Tổng số token A tạo ra trong chu kỳ:

~~~text
produced = qA * p
~~~

Tổng số token B tiêu thụ trong chu kỳ:

~~~text
consumed = qB * c
~~~

Để lượng token không tăng hoặc giảm ròng sau một chu kỳ ổn định:

~~~text
qA * p = qB * c
~~~

Đây là **phương trình cân bằng dữ liệu** (balance equation) trên cạnh A → B.

Có thể viết lại:

~~~text
qA / qB = c / p
~~~

Tỷ lệ số lần firing của hai actor được quyết định bởi tỷ lệ token mà consumer cần so với token producer phát ra. Nếu A tạo ít token trên mỗi firing nhưng B tiêu thụ nhiều token, A phải firing nhiều lần hơn trong một chu kỳ.

### Ví dụ đơn giản

A tạo 2 token mỗi firing; B tiêu thụ 3 token mỗi firing:

~~~text
2qA = 3qB
~~~

Một nghiệm số nguyên dương nhỏ nhất là:

~~~text
qA = 3, qB = 2
~~~

Sau một chu kỳ:

- A firing 3 lần, tạo 3 x 2 = 6 token.
- B firing 2 lần, tiêu thụ 2 x 3 = 6 token.

Lượng token tạo ra và tiêu thụ bằng nhau. Nếu A chỉ firing 1 lần còn B firing 1 lần, A tạo 2 token nhưng B cần 3; B không đủ dữ liệu để firing và còn thiếu một token theo tỷ lệ cân bằng.

## 3. Repetition vector là gì?

Trong một đồ thị có nhiều actor, ta lập một phương trình cho **mỗi cạnh**. Số lần firing của tất cả actor được gom thành vector:

~~~text
q = [q1, q2, ..., qn]^T
~~~

Vector q thỏa tất cả phương trình cân bằng được gọi là **repetition vector** (vector số lần lặp). Mỗi thành phần q_i cho biết actor i cần firing bao nhiêu lần trong một chu kỳ lặp của đồ thị.

Thông thường ta tìm nghiệm **số nguyên dương nhỏ nhất** để có chu kỳ lặp cơ sở. Nếu nhân toàn bộ vector với cùng một số nguyên dương, ta có một chu kỳ lớn hơn nhưng vẫn giữ tỷ lệ cân bằng.

Một repetition vector hữu hạn, dương cho tất cả actor là điều kiện quan trọng để đồ thị SDF có thể được lập lịch theo chu kỳ với số lần firing hữu hạn. Nếu hệ phương trình không có nghiệm dương khác 0 phù hợp, đồ thị không nhất quán theo các tốc độ đã khai báo.

### Dạng ma trận cho đồ thị lớn

Với m cạnh và n actor, có thể xếp các phương trình vào ma trận cân bằng Gamma kích thước m x n. Trên hàng ứng với cạnh e từ u đến v, đặt hệ số +p_e ở cột u và -c_e ở cột v; các cột actor không liên quan nhận giá trị 0. Khi đó:

~~~text
Gamma * q = 0
~~~

Mỗi hàng vẫn là một phương trình riêng cho một cạnh. Nếu có nhiều cạnh song song giữa cùng hai actor, mỗi cạnh tạo một hàng và tất cả hàng đều phải được thỏa mãn. Trong thực tế, có thể giải hệ trên số hữu tỉ rồi nhân với bội chung nhỏ nhất để thu được vector số nguyên dương tối thiểu; cuối cùng chia các thành phần cho ước chung lớn nhất nếu cần chuẩn hóa.

## 4. Giải hệ cân bằng trên một đồ thị

Xét ba actor A, B và C:

- A tạo **2 token** trên cạnh A → B mỗi firing.
- B tiêu thụ **3 token** trên cạnh A → B mỗi firing.
- B tạo **2 token** trên cạnh B → C mỗi firing.
- C tiêu thụ **1 token** trên cạnh B → C mỗi firing.

```mermaid
flowchart LR
    A["A"] -->|"A tạo 2 / B tiêu thụ 3"| B["B"]
    B -->|"B tạo 2 / C tiêu thụ 1"| C["C"]
```

Hai cạnh tạo ra hai phương trình:

**Cạnh A → B**

~~~text
2qA = 3qB
~~~

**Cạnh B → C**

~~~text
2qB = qC
~~~

Từ phương trình thứ nhất:

~~~text
qA = (3 / 2) * qB
~~~

Để qA là số nguyên, có thể chọn qB = 2, suy ra qA = 3. Thay vào phương trình thứ hai:

~~~text
qC = 2 * qB = 4
~~~

Vậy repetition vector nguyên dương tối thiểu là:

~~~text
q = [3, 2, 4]^T
~~~

| Actor | Số lần firing | Tổng token tạo/tiêu thụ liên quan |
|---|---:|---|
| A | 3 | Tạo (3 × 2 = 6) token trên A → B |
| B | 2 | Tiêu thụ (2 × 3 = 6) token từ A → B; tạo (2 × 2 = 4) token trên B → C |
| C | 4 | Tiêu thụ (4 × 1 = 4) token từ B → C |

Cả hai cạnh đều cân bằng sau một chu kỳ.

### Cách kiểm tra nhanh

Sau khi tìm được vector, thay trực tiếp vào **từng cạnh**:

~~~text
q_source * p_e == q_sink * c_e
~~~

Không chỉ kiểm tra một cạnh hoặc một cặp actor. Nếu hai actor có nhiều cạnh song song, mỗi cạnh có thể có tốc độ khác nhau và tạo ra một ràng buộc riêng. Toàn bộ ràng buộc phải cùng được thỏa mãn.

## 5. Lập lịch firing từ repetition vector

Repetition vector cho biết **số lần** mỗi actor phải chạy trong một chu kỳ, nhưng chưa chỉ ra thứ tự chạy. Scheduler cần chọn một lịch hợp lệ sao cho mỗi actor chỉ firing khi đủ token đầu vào.

Với đồ thị A → B → C ở trên, giả sử ban đầu hai cạnh rỗng. Một lịch hợp lệ là:

```text
A, A, B, A, C, C, B, C, C
```

Đếm số lần firing:

- A: 3 lần.
- B: 2 lần.
- C: 4 lần.

Kiểm tra token trên cạnh A → B:

1. A firing lần 1: có 2 token.
2. A firing lần 2: có 4 token.
3. B firing lần 1: tiêu thụ 3, còn 1.
4. A firing lần 3: thêm 2, tổng 3.
5. B firing lần 2: tiêu thụ 3, còn 0.

Kiểm tra cạnh B → C:

1. B firing lần 1: tạo 2 token.
2. C firing hai lần: tiêu thụ hết 2 token.
3. B firing lần 2: tạo 2 token.
4. C firing hai lần: tiêu thụ hết 2 token.

Sau chu kỳ, hai cạnh đều trở về trạng thái rỗng. Lịch đã thực hiện đủ repetition vector mà không có actor nào đọc khi thiếu token.

Một lịch khác cũng có thể hợp lệ nếu vẫn giữ điều kiện sẵn sàng. Repetition vector cố định số lần firing, nhưng không nhất thiết cố định một thứ tự duy nhất.

Trong mô hình trừu tượng, một firing chỉ được kích hoạt khi **mọi input edge đều có đủ số token mà actor cần tiêu thụ**. Firing sẽ tiêu thụ đúng các token đó và tạo số token đã khai báo trên các output edge. Khi mô phỏng buffer hữu hạn, còn phải kiểm tra output edge có đủ chỗ chứa hay không; điều kiện capacity này có thể khiến firing phải đợi trong một triển khai thực tế.

## 6. Phương trình tổng quát khi có token ban đầu

Trong đồ thị có chu trình, một cạnh có thể chứa token ban đầu (initial tokens hoặc delay tokens). Gọi:

- d_e: số token ban đầu trên cạnh e.
- q_u: số lần firing của producer u.
- p_e: số token u tạo mỗi firing.
- q_v: số lần firing của consumer v.
- c_e: số token v tiêu thụ mỗi firing.
- d'_e: số token còn lại sau chu kỳ.

Ta có phương trình số lượng:

~~~text
d'_e = d_e + q_u * p_e - q_v * c_e
~~~

Nếu chu kỳ lặp phải quay về cùng trạng thái đánh dấu (same marking), thì:

~~~text
d'_e = d_e
~~~

Suy ra:

~~~text
q_u * p_e = q_v * c_e
~~~

Vì vậy, token ban đầu ảnh hưởng **khả năng bắt đầu firing và trạng thái buffer**, nhưng không thay đổi tỷ lệ repetition vector của một chu kỳ tuần hoàn quay về cùng marking.

Nếu thiết kế một lần chạy hữu hạn mà đầu ra cuối cùng được phép còn token, ta phải xác định rõ điều kiện kết thúc và số token tồn dư; không nên áp dụng điều kiện marking tuần hoàn một cách máy móc.

## 7. Đồ thị không nhất quán: khi các phương trình mâu thuẫn

Một mạng có thể khai báo tốc độ trên các cạnh không tương thích. Ví dụ ba actor tạo chu trình:

- A tạo 2 token cho B; B tiêu thụ 3 token.
- B tạo 1 token cho C; C tiêu thụ 1 token.
- C tạo 1 token cho A; A tiêu thụ 1 token.

Các phương trình:

~~~text
2qA = 3qB
~~~

~~~text
qB = qC
~~~

~~~text
qC = qA
~~~

Từ hai phương trình sau, qA = qB = qC. Thay vào phương trình đầu:

~~~text
2qA = 3qA
~~~

Chỉ có nghiệm qA = 0, không có repetition vector dương. Mạng **không nhất quán (inconsistent)** với các tốc độ đã khai báo.

Điều này không thể sửa bằng cách chọn scheduler khác, vì bất kỳ lịch nào muốn thực hiện một chu kỳ cân bằng cũng phải thỏa các phương trình. Cần xem lại production/consumption rate, schema của token hoặc cách chia actor.

### Dấu hiệu cần kiểm tra

- Một actor tạo quá nhiều token so với lượng consumer có thể tiêu thụ trong chu kỳ.
- Hai cạnh cùng nối một cặp actor nhưng tốc độ không tương thích.
- Tốc độ ở một cạnh bị khai báo nhầm chiều.
- Actor được chia thành các node nhỏ nhưng quy tắc token không còn cân bằng.

## 8. Nhất quán không đồng nghĩa với không deadlock

Có repetition vector dương nghĩa là số lượng token có thể cân bằng qua một chu kỳ. Nó **không tự bảo đảm** mạng bắt đầu được hoặc luôn có lịch firing hợp lệ.

Ví dụ hai actor A và B tạo thành vòng:

```mermaid
flowchart LR
    A["A<br/>read(B→A), then write(A→B)"] -->|"1 token"| B["B<br/>read(A→B), then write(B→A)"]
    B -->|"1 token"| A
```

Mỗi actor tiêu thụ 1 token và tạo 1 token. Phương trình cân bằng là:

~~~text
qA = qB
~~~

Repetition vector tối thiểu là [1, 1]^T. Nhưng nếu cả hai cạnh ban đầu đều rỗng và mỗi actor đọc trước khi ghi, A chờ B còn B chờ A. Mạng deadlock ngay khi bắt đầu.

Nếu thêm một initial token vào một cạnh và thứ tự đọc/ghi phù hợp, một actor có thể firing trước và khởi động chu trình. Do đó cần kiểm tra hai điều riêng:

- **Consistency:** tồn tại repetition vector dương thỏa cân bằng token.
- **Liveness/schedulability:** có thể tìm được lịch firing hợp lệ từ marking ban đầu và tiếp tục đạt tiến triển theo yêu cầu.

## 9. Phân tích dung lượng buffer

Sau khi có repetition vector và lịch firing, ta có thể mô phỏng số token trên mỗi cạnh để xác định dung lượng cần thiết cho lịch đó.

Với cạnh e, sau mỗi firing:

- Producer firing: số token tăng thêm p_e.
- Consumer firing: số token giảm đi c_e.
- Số token không được âm.
- Capacity tối thiểu cho lịch đã chọn bằng số token lớn nhất từng xuất hiện trên cạnh.

Với lịch `A, A, B, A, C, C, B, C, C`:

| Thời điểm | Hành động | A → B | B → C |
|---|---|---:|---:|
| Ban đầu | — | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 2 |
| 4 | A | 3 | 2 |
| 5 | C | 3 | 1 |
| 6 | C | 3 | 0 |
| 7 | B | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

Vì vậy, với lịch này:

- A → B cần capacity ít nhất 4 token.
- B → C cần capacity ít nhất 2 token.

Một lịch khác có thể tạo mức đỉnh buffer khác. Vì thế **dung lượng buffer phụ thuộc lịch**, không chỉ repetition vector. Trong đồ thị lớn, tối ưu lịch để giảm tổng buffer là một bài toán lập lịch riêng.

Nếu runtime dùng buffer hữu hạn, actor có thể chỉ được firing khi đủ token đầu vào **và** đủ chỗ cho token đầu ra. Điều kiện thứ hai có thể làm actor phải chờ dù đã đủ dữ liệu đầu vào.

## 10. SDF khác KPN và luồng động như thế nào?

| Khía cạnh | SDF | KPN | Dataflow động tổng quát |
|---|---|---|---|
| Tốc độ token mỗi firing | Cố định, biết trước | Phụ thuộc dữ liệu/logic process | Có thể thay đổi theo dữ liệu hoặc trạng thái |
| Cân bằng | Có thể lập phương trình tuyến tính trên từng cạnh | Không nhất thiết biết trước số token mỗi lần | Cần cơ chế runtime hoặc phân tích khác |
| Lập lịch | Có thể phân tích và lập lịch tĩnh | Thường dựa trên token sẵn sàng | Thường linh hoạt hơn, runtime quyết định |
| Buffer | Có thể phân tích capacity theo schedule | Kênh lý tưởng không giới hạn trong mô hình cổ điển | Phụ thuộc framework và chính sách backpressure |
| Ví dụ | DSP, xử lý tín hiệu theo block | Pipeline process giao tiếp FIFO | Stream join theo dữ liệu, event-driven graph |

Trong KPN, một process có thể đọc số lượng token tùy logic hoặc giá trị đã nhận; điều này làm cho số lượng token không nhất thiết biết trước ở thời điểm thiết kế. SDF đơn giản hóa bài toán bằng cách yêu cầu production/consumption rate cố định cho mỗi firing.

Các biến thể như **Cyclo-Static Dataflow (CSDF)** cho phép rate thay đổi theo chu kỳ firing đã biết trước. Dynamic Dataflow có thể chọn rate dựa trên dữ liệu runtime. Không nên áp dụng trực tiếp một repetition vector SDF cố định cho các mô hình mà rate thay đổi không có chu kỳ tĩnh.

## 11. Ví dụ Java: mô phỏng một chu kỳ SDF

Ví dụ dưới đây mô phỏng ba actor A, B và C:

- A tạo 2 token mỗi firing.
- B tiêu thụ 3 token và tạo 2 token mỗi firing.
- C tiêu thụ 1 token mỗi firing.
- Repetition vector là [3, 2, 4].

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfBalanceDemo {
    private static final Deque<Integer> aToB = new ArrayDeque<>();
    private static final Deque<Integer> bToC = new ArrayDeque<>();
    private static int nextToken = 1;

    static void fireA() {
        // A tạo đúng 2 token trên mỗi firing.
        aToB.addLast(nextToken++);
        aToB.addLast(nextToken++);
        System.out.println("A fires; A->B tokens = " + aToB.size());
    }

    static void fireB() {
        // B chỉ firing khi có đủ 3 token.
        if (aToB.size() < 3) {
            throw new IllegalStateException("B chưa đủ 3 input token");
        }

        int sum = 0;
        for (int i = 0; i < 3; i++) {
            sum += aToB.removeFirst();
        }

        // B tạo đúng 2 token cho mỗi firing.
        bToC.addLast(sum);
        bToC.addLast(sum);
        System.out.println("B fires; A->B = " + aToB.size()
                + ", B->C = " + bToC.size());
    }

    static void fireC() {
        // C tiêu thụ đúng 1 token mỗi firing.
        if (bToC.isEmpty()) {
            throw new IllegalStateException("C chưa có input token");
        }
        int value = bToC.removeFirst();
        System.out.println("C consumes " + value
                + "; B->C tokens = " + bToC.size());
    }

    public static void main(String[] args) {
        // Một lịch hợp lệ: A=3, B=2, C=4.
        fireA();
        fireA();
        fireB();
        fireA();
        fireC();
        fireC();
        fireB();
        fireC();
        fireC();

        if (!aToB.isEmpty() || !bToC.isEmpty()) {
            throw new IllegalStateException("Chu kỳ chưa cân bằng");
        }

        System.out.println("SDF iteration completed.");
    }
}
```

Lưu thành `SdfBalanceDemo.java`, sau đó chạy:

```bash
javac SdfBalanceDemo.java
java SdfBalanceDemo
```

Ví dụ dùng `ArrayDeque` làm FIFO trong một thread để minh họa token marking và lịch firing. Nó không phải runtime SDF song song; các actor được gọi tuần tự theo lịch đã chọn. Kết quả quan trọng là sau 3 lần A, 2 lần B và 4 lần C, hai queue đều rỗng, đúng với phương trình cân bằng.

Trong hệ thống thật, mỗi actor có thể chạy trên thread riêng; scheduler cần quản lý readiness, capacity, lỗi và cancellation. Nhưng vector số lần lặp vẫn cung cấp một kế hoạch số lượng hữu ích trước khi chọn cách thực thi.

## 12. Quy trình lập phương trình và kiểm tra một đồ thị SDF

Khi nhận một đồ thị, có thể làm theo các bước:

1. **Liệt kê actor và cạnh.** Mỗi cạnh xác định một producer, một consumer và hướng dữ liệu.
2. **Ghi rate ở hai đầu cạnh.** Với mỗi edge e, ghi p_e của producer và c_e của consumer.
3. **Viết phương trình.** Tạo q_u * p_e = q_v * c_e cho từng cạnh.
4. **Giải hệ.** Tìm nghiệm dương; chuẩn hóa thành vector số nguyên dương tối thiểu.
5. **Kiểm tra từng cạnh.** Thay vector vào mọi phương trình, kể cả các cạnh song song.
6. **Tìm lịch firing.** Chỉ firing actor khi đủ token đầu vào; nếu buffer hữu hạn, kiểm tra cả chỗ trống đầu ra.
7. **Mô phỏng marking.** Theo dõi token trên từng cạnh sau mỗi firing để tính capacity cần thiết.
8. **Kiểm tra deadlock/liveness.** Xét token khởi tạo, chu trình, thứ tự đọc và khả năng scheduler cấp CPU.
9. **Đánh giá chi phí.** Rate cố định cho biết số token, nhưng execution time và throughput cần thêm thời gian xử lý và tài nguyên.

Một repetition vector hợp lệ là cơ sở cho lịch, không phải bản thân lịch. Một lịch hợp lệ là cơ sở để phân tích buffer, không tự bảo đảm tối ưu latency hoặc throughput.

## 13. Bài tập vận dụng

Một đồ thị SDF có ba actor P, Q và R:

- P tạo 3 token trên cạnh P → Q mỗi firing.
- Q tiêu thụ 2 token trên P → Q mỗi firing.
- Q tạo 1 token trên cạnh Q → R mỗi firing.
- R tiêu thụ 2 token trên Q → R mỗi firing.

**Câu hỏi:**

1. Viết hai phương trình cân bằng.
2. Tìm repetition vector nguyên dương tối thiểu [qP, qQ, qR].
3. Sau một chu kỳ, tổng số token P tạo và Q tiêu thụ trên cạnh P → Q là bao nhiêu?
4. Nếu Q → R ban đầu rỗng, R có thể firing ngay sau lần Q đầu tiên không?
5. Nếu thay rate Q → R thành Q tạo 2 token và R tiêu thụ 1 token, repetition vector có thay đổi không?
6. Nếu hệ phương trình có nghiệm dương, điều đó có đủ để kết luận mọi lịch chạy đều không deadlock không?

**Đáp án gợi ý:**

1. 3qP = 2qQ và qQ = 2qR.
2. Chọn qQ = 3 để qP = 2; từ 3 = 2qR suy ra qR = 1,5, chưa nguyên. Nhân toàn bộ với 2: [qP, qQ, qR] = [4, 6, 3].
3. P tạo 4 x 3 = 12 token; Q tiêu thụ 6 x 2 = 12 token.
4. Có. Q tạo 1 token mỗi firing nhưng R cần 2, nên R phải đợi Q firing đủ hai lần (trừ khi có initial token).
5. Có. Phương trình thứ hai trở thành 2qQ = qR, làm thay đổi tỷ lệ q giữa Q và R; cần giải lại toàn bộ hệ.
6. Không. Nghiệm dương chỉ xác nhận consistency về số lượng; token khởi tạo và lịch firing vẫn có thể dẫn đến deadlock hoặc thiếu tiến triển.

### Ghi nhớ

**Phương trình cân bằng được viết riêng cho từng cạnh: số lần producer firing nhân với production rate phải bằng số lần consumer firing nhân với consumption rate.** Giải đồng thời các phương trình cho ta repetition vector, tức số lần mỗi actor cần chạy trong một chu kỳ. Vector này giúp kiểm tra consistency và làm cơ sở lập lịch, nhưng cần tiếp tục kiểm tra token ban đầu, thứ tự firing, deadlock và dung lượng buffer để bảo đảm mạng thực thi được.
