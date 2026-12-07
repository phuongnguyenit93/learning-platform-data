# Tốc độ token và sự khác biệt với tốc độ theo thời gian

Trong **Synchronous Dataflow (SDF)**, các actor trao đổi dữ liệu thông qua token trên những cạnh của đồ thị. Mỗi lần một actor thực thi (*firing*), nó tiêu thụ và tạo ra một số lượng token đã biết trước. Các con số như “tạo 2 token” hoặc “tiêu thụ 3 token” mô tả **lượng dữ liệu trên mỗi lần firing**; chúng không trực tiếp nói actor chạy bao nhiêu lần trong một giây.

Đây là điểm cần nắm khi thiết kế đồ thị luồng đồng bộ thuộc module **DATAFLOW_PROGRAMMING**. Ta phải tách **tỷ lệ token theo firing** khỏi **tốc độ thực thi theo thời gian**. Tỷ lệ token giúp xác định quan hệ phụ thuộc, số lần lặp của actor và lịch thực thi có thể lặp lại. Tốc độ theo thời gian còn phụ thuộc thời lượng xử lý, tài nguyên, lịch chạy, truyền dữ liệu và giới hạn của hệ thống.

## 1. Hai ý nghĩa khác nhau của từ “tốc độ”

Trong một đồ thị SDF, cạnh nối từ actor A đến actor B có thể ghi:

- A tạo **2 token mỗi firing**;
- B tiêu thụ **3 token mỗi firing**.

Đó là các **production rate** và **consumption rate** của cạnh. Chúng là số lượng token nguyên cố định cho mỗi lần actor chạy theo mô hình SDF.

Ngược lại, khi đo hệ thống theo thời gian, ta có thể nói A thực hiện 100 firing mỗi giây, phát 200 token mỗi giây; B thực hiện khoảng 66,7 firing mỗi giây và tiêu thụ 200 token mỗi giây. Đây là **firing frequency** và **throughput**. Chúng có đơn vị thời gian, ví dụ `firings/s` hoặc `tokens/s`.

| Đại lượng | Ý nghĩa | Đơn vị điển hình | Được xác định bởi |
| --- | --- | --- | --- |
| Production rate | Số token actor tạo trên mỗi firing | token/firing | Hợp đồng SDF của cạnh |
| Consumption rate | Số token actor lấy khỏi mỗi cạnh trên mỗi firing | token/firing | Hợp đồng SDF của cạnh |
| Firing count | Số lần actor chạy trong một chu kỳ lịch | firing/iteration | Phương trình cân bằng và repetition vector |
| Firing frequency | Số lần actor chạy trong một đơn vị thời gian | firings/s | Lịch chạy và thời lượng thực thi |
| Throughput | Số token hoặc kết quả hoàn thành trong một đơn vị thời gian | tokens/s, results/s | Năng lực thực thi toàn pipeline |
| Latency | Thời gian từ đầu vào đến khi có kết quả tương ứng | ms, s | Đường phụ thuộc, thời gian xử lý và hàng đợi |

**Production rate 2 token/firing không có nghĩa là 2 token/giây.** Muốn đổi sang token/giây, phải biết actor thực hiện bao nhiêu firing trong một giây.

Tên gọi **synchronous** trong SDF nói đến việc số token tiêu thụ và sản xuất trên mỗi firing được xác định trước. Nó không có nghĩa mọi actor firing đồng thời trên cùng một nhịp đồng hồ hoặc mỗi firing luôn cách nhau một khoảng thời gian cố định. Scheduler có thể thực hiện các firing theo lịch tuần tự hay song song; thời điểm thực tế là một vấn đề lập lịch và hiệu năng riêng.

## 2. Tỷ lệ token trên một cạnh SDF

Trong mô hình SDF cơ bản, mỗi actor có các cổng vào và ra. Mỗi firing tiêu thụ/tạo số token cố định trên từng cạnh. Ví dụ:

```mermaid
flowchart LR
    A["Actor A<br/>produce 2 tokens/firing"] -->|"FIFO: 2 token mỗi A firing"| B["Actor B<br/>consume 3 tokens/firing"]
```

Ở đây, `p = 2` là production rate của A và `c = 3` là consumption rate của B trên cùng cạnh.

Một firing của A chỉ thêm 2 token vào FIFO. B cần đủ 3 token mới có thể firing. Vì vậy, sau một firing A, B chưa đủ dữ liệu; sau hai firing A, FIFO có 4 token và B có thể chạy một lần, lấy đi 3 token.

Điều này là quy tắc về **số lượng token**, không phải thời gian chờ. Actor A có thể chạy hai lần trong vài micro giây hoặc vài giây, tùy lịch và tài nguyên.

### Phương trình cân bằng

Để một lịch tuần hoàn không làm số token trên cạnh tăng hoặc giảm mãi, tổng số token A tạo ra trong một vòng lặp phải bằng tổng số token B tiêu thụ:

\[
q_A \times p = q_B \times c
\]

Trong đó:

- `q_A` là số lần A firing trong một chu kỳ lịch;
- `q_B` là số lần B firing trong chu kỳ đó;
- `p` là số token A tạo mỗi firing;
- `c` là số token B tiêu thụ mỗi firing.

Với `p=2` và `c=3`:

\[
2q_A=3q_B
\]

Nghiệm nguyên dương nhỏ nhất là:

\[
q_A=3,\qquad q_B=2
\]

Như vậy, trong một chu kỳ lặp cơ bản, A firing 3 lần và B firing 2 lần. Tổng cộng có 6 token được tạo và 6 token được tiêu thụ. **Tỷ lệ số lần firing là 3:2**; phương trình chưa nói chu kỳ này mất bao nhiêu mili giây.

Với đồ thị nhiều actor, mỗi cạnh tạo ra một phương trình cân bằng. Tập phương trình được giải để tìm **repetition vector** (vector số lần lặp). Nếu không có nghiệm nguyên dương phù hợp, đồ thị không nhất quán theo các production/consumption rate đã khai báo.

## 3. Repetition vector không phải tốc độ theo thời gian

Repetition vector cho biết số lần mỗi actor phải firing trong một lần lặp của đồ thị. Nó hữu ích để:

1. Xác định số lần thực thi tương đối giữa các actor;
2. Xây dựng lịch tĩnh, chẳng hạn lịch có thể lặp lại theo chu kỳ;
3. Kiểm tra tổng số token sản xuất và tiêu thụ trên mỗi cạnh;
4. Ước lượng bộ đệm cần thiết khi chọn thứ tự firing;
5. Chuẩn bị phân vùng và ánh xạ actor lên tài nguyên thực thi.

Nhưng repetition vector **không chứa thông tin về thời gian thực thi**. Hai đồ thị có cùng topology và cùng repetition vector có thể có throughput rất khác nhau nếu actor của đồ thị thứ nhất chạy trong micro giây còn actor của đồ thị thứ hai chạy trong hàng trăm mili giây.

### Ví dụ về một lịch tuần hoàn hợp lệ

Vẫn dùng A tạo 2 token/firing và B tiêu thụ 3 token/firing. Một lịch hợp lệ là:

```text
A, A, B, A, B
```

Giả sử FIFO ban đầu rỗng:

| Bước | Actor firing | Token tạo | Token tiêu thụ | Token còn trong FIFO |
| ---: | --- | ---: | ---: | ---: |
| 1 | A | 2 | 0 | 2 |
| 2 | A | 2 | 0 | 4 |
| 3 | B | 0 | 3 | 1 |
| 4 | A | 2 | 0 | 3 |
| 5 | B | 0 | 3 | 0 |

Lịch này thực hiện đúng 3 firing A và 2 firing B. FIFO đạt đỉnh 4 token rồi trở về 0 ở cuối chu kỳ. Một lịch hợp lệ khác có thể có đỉnh buffer khác; vì vậy **production/consumption rate xác định lượng trao đổi**, còn thứ tự firing ảnh hưởng đến lượng token tạm thời cần lưu.

Repetition vector là điều kiện cân bằng về số lượng. Để có lịch thực thi cụ thể, còn phải bảo đảm tại mỗi firing actor có đủ token đầu vào và có khả năng ghi token đầu ra theo giới hạn buffer. Đồ thị có chu trình còn phải xét token khởi tạo (*initial tokens*) và khả năng deadlock.

## 4. Từ số token mỗi firing sang token mỗi giây

Giả sử actor A tạo `p_A` token mỗi firing và thực hiện `f_A` firing mỗi giây. Tốc độ phát token theo thời gian là:

\[
R_A=p_A\times f_A
\]

Tương tự, với actor B tiêu thụ `c_B` token mỗi firing và có firing frequency `f_B`:

\[
R_B=c_B\times f_B
\]

Đơn vị được kiểm tra như sau:

\[
\frac{\text{token}}{\text{firing}}
\times
\frac{\text{firing}}{\text{second}}
=
\frac{\text{token}}{\text{second}}
\]

Nếu luồng hoạt động ổn định, không tăng buffer vô hạn và không mất token, tốc độ token dài hạn trên một cạnh phải cân bằng giữa hai phía:

\[
p_A f_A=c_B f_B
\]

Với `p_A=2` và `c_B=3`, nếu A chạy 100 firing/s thì A tạo:

\[
R_A=2\times100=200\ \text{tokens/s}
\]

Để B tiêu thụ cùng tốc độ, B cần:

\[
f_B=\frac{200}{3}\approx66.67\ \text{firings/s}
\]

Đây là cách chuyển đổi giữa **số token trên một firing** và **tốc độ token theo thời gian**. Nếu chưa biết firing frequency, không thể suy ra throughput chỉ từ production/consumption rate.

### Ví dụ với chu kỳ thời gian

Nếu A firing một lần mỗi 10 ms, A có firing frequency 100/s và tạo 200 token/s. Nếu B firing một lần mỗi 15 ms, B có firing frequency khoảng 66,67/s và tiêu thụ khoảng 200 token/s. Hai phía cân bằng trong dài hạn, giả sử thời gian và lịch thực thi thực tế đáp ứng các chu kỳ này.

Nếu B chỉ có thể firing một lần mỗi 20 ms, B tiêu thụ 3 × 50 = 150 token/s. Trong khi A vẫn phát 200 token/s, FIFO tăng trung bình 50 token/s. Hệ thống sẽ cần buffer tăng dần, làm chậm A bằng backpressure/throttle hoặc thay đổi năng lực xử lý. Phương trình cân bằng token theo firing vẫn đúng; **tốc độ thời gian thực tế lại không cân bằng**.

## 5. Throughput phụ thuộc thời gian thực thi và lịch chạy

Để tính throughput, phải bổ sung thông tin thời gian. Giả sử lịch tuần hoàn `A, A, B, A, B` chạy tuần tự trên một processor:

- Mỗi firing A mất 2 ms;
- Mỗi firing B mất 3 ms.

Một chu kỳ lịch có thời lượng:

\[
T=3\times2+2\times3=12\ \text{ms}
\]

Trong chu kỳ đó, cạnh có 6 token được tạo và tiêu thụ. Throughput dài hạn theo ví dụ là:

\[
\frac{6\ \text{tokens}}{0.012\ \text{s}}=500\ \text{tokens/s}
\]

Đây là ví dụ đơn giản với **một processor và lịch tuần tự**. Nếu actor chạy trên nhiều processor, một số firing có thể chồng lấp; chu kỳ lịch khi đó phụ thuộc quan hệ phụ thuộc, tranh chấp tài nguyên, truyền dữ liệu và cách lập lịch.

### Ví dụ Java 17 mô phỏng lịch token và thời gian

Đoạn code sau mô phỏng lịch tuần tự trên. Nó theo dõi số token trong FIFO, tổng số token tạo/tiêu thụ, buffer đỉnh và thời lượng giả định của từng firing.

```java
import java.util.List;

public class SdfRateDemo {
    public static void main(String[] args) {
        List<String> schedule = List.of("A", "A", "B", "A", "B");

        int tokens = 0;
        int produced = 0;
        int consumed = 0;
        int peakBuffer = 0;
        double elapsedMs = 0.0;

        for (String actor : schedule) {
            if (actor.equals("A")) {
                tokens += 2;
                produced += 2;
                elapsedMs += 2.0;
                System.out.println("A fires; FIFO = " + tokens);
            } else if (actor.equals("B")) {
                if (tokens < 3) {
                    throw new IllegalStateException(
                        "B needs 3 tokens, available: " + tokens
                    );
                }
                tokens -= 3;
                consumed += 3;
                elapsedMs += 3.0;
                System.out.println("B fires; FIFO = " + tokens);
            }
            peakBuffer = Math.max(peakBuffer, tokens);
        }

        double seconds = elapsedMs / 1000.0;
        System.out.println("Produced = " + produced);
        System.out.println("Consumed = " + consumed);
        System.out.println("Remaining = " + tokens);
        System.out.println("Peak buffer = " + peakBuffer);
        System.out.printf(
            "Throughput = %.1f tokens/s%n",
            produced / seconds
        );
    }
}
```

Kết quả:

```text
A fires; FIFO = 2
A fires; FIFO = 4
B fires; FIFO = 1
A fires; FIFO = 3
B fires; FIFO = 0
Produced = 6
Consumed = 6
Remaining = 0
Peak buffer = 4
Throughput = 500.0 tokens/s
```

Đoạn code là mô phỏng một lịch SDF đã biết, không phải scheduler tổng quát. Thời gian 2 ms và 3 ms là giả định minh họa; code cộng thời gian tuần tự và không mô phỏng concurrency, overhead lập lịch, I/O hoặc truyền dữ liệu qua mạng.

## 6. Phân biệt throughput, firing frequency, latency và sample rate

Các chỉ số thời gian thường bị dùng lẫn:

| Chỉ số | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Firing frequency | Actor chạy bao nhiêu lần mỗi giây? | 100 firing/s |
| Token throughput | Có bao nhiêu token đi qua cạnh mỗi giây? | 200 token/s |
| Output throughput | Có bao nhiêu kết quả nghiệp vụ hoàn tất mỗi giây? | 50 đơn hàng/s |
| Latency | Một dữ liệu mất bao lâu từ đầu vào đến đầu ra? | 12 ms |
| Sample rate | Một hệ thống xử lý bao nhiêu mẫu tín hiệu mỗi giây? | 48.000 samples/s |
| Period | Một chu kỳ lịch hoặc mẫu lặp mất bao lâu? | 12 ms/iteration |

Trong xử lý tín hiệu số, sample rate có thể được xác định bởi môi trường bên ngoài. Ví dụ, một pipeline âm thanh cần xử lý 48.000 sample mỗi giây. Nếu actor A tạo 2 sample mỗi firing thì để đáp ứng tốc độ đầu vào, A cần 24.000 firing/s. Nếu B tiêu thụ 3 sample mỗi firing thì B cần 16.000 firing/s. Tỷ lệ số lần firing vẫn là 3:2 như phương trình cân bằng; thời gian thực tế phải đủ nhanh để đáp ứng 48 kHz.

Một pipeline có throughput cao chưa chắc có latency thấp. Nó có thể xử lý nhiều batch song song nhưng mỗi phần tử phải đợi lâu trong queue. Ngược lại, pipeline có latency thấp ở tải nhẹ có thể không duy trì được throughput khi tải tăng.

## 7. SDF, lịch tĩnh và giới hạn của mô hình

Điểm mạnh của SDF là production/consumption rate được biết trước. Từ đồ thị và repetition vector, công cụ có thể lập **static schedule**: một chuỗi firing được xác định trước và lặp lại. Điều này hỗ trợ phân tích tính nhất quán, ước lượng buffer, giảm overhead lập lịch động, ánh xạ actor lên processor/phần cứng và phân tích thời gian khi có execution-time model.

Tuy nhiên, cần tách hai loại kết luận:

**Kết luận cấu trúc:** đồ thị cân bằng về token theo repetition vector; một lịch có thể được tạo nếu các điều kiện firing và token ban đầu cho phép.

**Kết luận thời gian:** lịch đáp ứng throughput, deadline hoặc sample rate hay không. Điều này cần execution time, tài nguyên, communication cost, scheduling policy và các giới hạn vận hành.

Một đồ thị có thể cân bằng hoàn hảo về số token nhưng vẫn không đáp ứng thời gian thực vì actor xử lý quá chậm. Ngược lại, actor chạy rất nhanh không sửa được một đồ thị có production/consumption rate không nhất quán.

### Khi tỷ lệ token không cố định

SDF cơ bản yêu cầu mỗi firing tiêu thụ và sản xuất số token cố định. Nếu số token thay đổi theo dữ liệu, mô hình có thể cần một dạng dataflow khác:

- **Cyclo-static dataflow (CSDF):** mẫu production/consumption rate thay đổi theo chu kỳ xác định.
- **Dynamic dataflow:** số token tiêu thụ/tạo ra phụ thuộc dữ liệu hoặc trạng thái runtime.
- **Scenario-aware/static variants:** chọn một trong các kịch bản rate đã biết để lập lịch tương ứng.

Không nên gán một production rate cố định cho actor có hành vi thay đổi tùy dữ liệu nếu điều đó làm sai hợp đồng mô hình.

## 8. Buffer và backpressure: nơi hai loại tốc độ gặp nhau

Nếu producer tạo token nhanh hơn consumer tiêu thụ, số token chờ trong FIFO tăng. Nếu consumer nhanh hơn producer, consumer có thể bị chặn vì thiếu token. Vì vậy, ngoài phương trình cân bằng theo firing, hệ thống cần một lịch thời gian phù hợp và giới hạn buffer rõ ràng.

| Tình huống | Hành vi của FIFO | Hệ quả |
| --- | --- | --- |
| Producer và consumer cân bằng dài hạn | Mức tồn kho có thể ổn định theo chu kỳ | Có thể duy trì throughput |
| Producer nhanh hơn consumer | Buffer tăng | Tăng bộ nhớ và latency; cuối cùng có thể tràn |
| Consumer nhanh hơn producer | Consumer chờ token | CPU có thể nhàn rỗi; throughput bị giới hạn bởi nguồn |
| Buffer hữu hạn đã đầy | Producer bị chặn hoặc firing không khả thi | Backpressure/throttle có thể lan ngược |
| Buffer rỗng nhưng consumer cần token | Consumer chưa thể firing | Chờ dữ liệu đầu vào |

Trong SDF, lịch tĩnh hợp lệ có thể giúp tính trước lượng buffer cần cho một chu kỳ. Nhưng nếu execution time biến động, mạng truyền chậm hoặc actor được chia sẻ tài nguyên với tác vụ khác, buffer thực tế vẫn cần được kiểm soát và giám sát.

Backpressure điều chỉnh việc phát/nhận khi downstream không theo kịp. Nó giúp tránh tích lũy không giới hạn, nhưng không làm tăng năng lực xử lý của consumer. Nếu tốc độ đầu vào trung bình cao hơn năng lực dài hạn, hệ thống phải giảm tốc, lưu trữ, loại bỏ theo chính sách hoặc mở rộng tài nguyên.

## 9. Cách phân tích một đồ thị SDF thực tế

Khi đọc một đồ thị, hãy đi theo trình tự:

1. **Đọc nhãn cạnh:** actor nguồn tạo bao nhiêu token mỗi firing? actor đích tiêu thụ bao nhiêu?
2. **Viết phương trình cân bằng:** với mỗi cạnh, đặt `q_source × production = q_destination × consumption`.
3. **Tìm repetition vector:** giải các phương trình để có số lần firing nguyên dương tối thiểu.
4. **Xây dựng lịch:** chọn thứ tự firing sao cho mỗi actor có đủ token đầu vào và không vượt giới hạn buffer.
5. **Tính số token trong FIFO:** theo dõi token sau từng firing để ước lượng buffer đỉnh.
6. **Thêm thời gian thực thi:** xác định execution time của actor, overhead và thời gian truyền dữ liệu.
7. **Ước lượng throughput và latency:** xét chu kỳ lịch, đường găng, tài nguyên và mức chồng lấp.
8. **So sánh với yêu cầu hệ thống:** ví dụ 48 kHz, 100.000 event/s hoặc deadline 20 ms.
9. **Kiểm tra khi tải thay đổi:** quan sát buffer, backpressure, thời gian chờ và tỷ lệ bỏ/lỗi.

### Ví dụ phân tích

Một đồ thị có actor A tạo 4 token/firing, actor B tiêu thụ 2 token/firing. A có execution time 5 ms và B có execution time 3 ms. Ta suy ra được:

- Phương trình cân bằng: `4q_A=2q_B`;
- Repetition vector tối thiểu: `q_A=1, q_B=2`;
- Mỗi chu kỳ lặp tạo và tiêu thụ 4 token.

Nhưng chưa thể kết luận throughput chính xác nếu chưa biết lịch chạy trên một hay nhiều processor, có overhead hay không và hai firing B có chạy song song được không. Nếu giả sử một processor và lịch tuần tự A, B, B, thời gian tính toán tối thiểu của chu kỳ là `5+2×3=11 ms`; khi đó throughput theo cạnh khoảng `4/0.011 ≈ 363.6 token/s`. Đây là ước lượng theo giả định, không phải hệ quả của repetition vector đơn thuần.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách diễn giải đúng |
| --- | --- | --- |
| A tạo 2 token/firing nên A tạo 2 token/s | Bỏ qua firing frequency | Nhân production rate với firing/s |
| Repetition vector 3:2 nghĩa A chạy nhanh hơn B theo thời gian | Vector chỉ nói số lần firing trong một iteration | Cần thời lượng actor và lịch để tính tần suất |
| Phương trình cân bằng bảo đảm deadline | Cân bằng chỉ xét số lượng token | Phải phân tích execution time và scheduling |
| Buffer lớn hơn luôn làm throughput cao hơn | Buffer chỉ hấp thụ burst, không tăng năng lực consumer | Đo bottleneck và điều tiết tốc độ |
| Consumer không chạy nghĩa actor bị lỗi | Có thể đơn giản là thiếu token | Phân biệt blocked vì thiếu dữ liệu với failed |
| Cùng production/consumption rate nghĩa hai hệ thống có hiệu năng giống nhau | Thời gian xử lý và tài nguyên có thể khác xa | So sánh cả throughput, latency và buffer |
| SDF cho phép actor tự ý đổi số token mỗi firing | Vi phạm giả định rate cố định của SDF cơ bản | Chọn mô hình phù hợp nếu rate phụ thuộc dữ liệu |

## 11. Bài tập tự kiểm tra

**Câu 1.** Actor A tạo 5 token/firing và actor B tiêu thụ 2 token/firing. Phương trình cân bằng là gì và repetition vector nguyên dương nhỏ nhất là bao nhiêu?

*Đáp án:* `5q_A=2q_B`. Nghiệm tối thiểu là `q_A=2`, `q_B=5`. Trong một iteration, hai firing A tạo 10 token và năm firing B tiêu thụ 10 token.

**Câu 2.** Một actor tạo 4 token mỗi firing và chạy 25 firing/s. Throughput token là bao nhiêu?

*Đáp án:* `4 × 25 = 100 token/s`.

**Câu 3.** Actor A tạo 2 token/firing, B tiêu thụ 3 token/firing. A chạy 90 firing/s. Nếu hệ thống ổn định và không mất token, B cần chạy trung bình bao nhiêu firing/s?

*Đáp án:* A tạo `2 × 90 = 180 token/s`. B cần `180 / 3 = 60 firing/s`.

**Câu 4.** Hai actor có cùng production/consumption rate và repetition vector, nhưng execution time của actor B tăng gấp đôi. Throughput có nhất thiết giữ nguyên không?

*Đáp án:* Không. Nếu B nằm trên đường găng hoặc là bottleneck, throughput giảm. Repetition vector không chứa execution time.

**Câu 5.** Một đồ thị cân bằng token nhưng FIFO tăng liên tục khi chạy. Có thể giải thích thế nào?

*Đáp án:* Tỷ lệ firing theo thời gian thực tế có thể không cân bằng, ví dụ producer chạy nhanh hơn consumer. Cũng cần kiểm tra lịch, retry/duplicate, actor bị chặn và việc mô hình thời gian có phù hợp không.

## Ghi nhớ

Trong SDF, **production rate và consumption rate** là số token tạo/tiêu thụ **trên mỗi firing**. Phương trình cân bằng và repetition vector xác định số lần các actor phải firing tương đối trong một chu kỳ. Chúng không tự cho biết actor chạy bao nhiêu lần mỗi giây hay pipeline đạt throughput nào.

Muốn chuyển từ số token sang hiệu năng thời gian, phải biết **firing frequency**, execution time, lịch, tài nguyên, chi phí truyền dữ liệu và giới hạn buffer. Hãy giữ riêng hai lớp: **cân bằng token để đồ thị đúng về cấu trúc** và **phân tích thời gian để hệ thống đáp ứng yêu cầu vận hành**. Đây là cơ sở để thiết kế pipeline SDF có lịch thực thi và throughput có thể dự đoán.
