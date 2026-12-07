# Mở rộng từ SDF sang tốc độ biến thiên tuần hoàn trong CSDF

Trong **Synchronous Dataflow (SDF)**, mỗi actor tiêu thụ và sản xuất số token cố định ở mọi lần kích hoạt. Giả thiết này giúp xây dựng phương trình cân bằng và tìm repetition vector để biết mỗi actor phải chạy bao nhiêu lần trong một chu kỳ. Tuy nhiên, có những thuật toán vẫn có cấu trúc lặp xác định nhưng tốc độ dữ liệu **thay đổi theo từng giai đoạn**: một bước phát ra nhiều mẫu, bước tiếp theo chỉ phát ít mẫu hoặc không phát mẫu nào.

**Cyclo-Static Dataflow (CSDF)** mở rộng SDF cho trường hợp đó. Mỗi actor có một chuỗi phase tuần hoàn; ở mỗi phase, số token tiêu thụ và sản xuất là hằng số đã biết. Chuỗi phase lặp lại theo thứ tự cố định. Nhờ vậy CSDF mô tả được tốc độ biến thiên theo chu kỳ mà vẫn có thể phân tích cân bằng token và lập lịch tĩnh.

Bài học tập trung vào cách biểu diễn phase, tính repetition vector theo tổng tốc độ của cả chu kỳ, kiểm tra điều kiện firing ở từng phase và phân biệt CSDF với SDF hoặc Dynamic Dataflow.

## 1. Vì sao cần CSDF?

Giả sử một actor đọc dữ liệu theo từng khung (frame). Trong phase đầu, nó phát hai token mô tả header; trong phase tiếp theo, nó không phát token nào vì đang xử lý phần nội bộ. Một actor phía sau tiêu thụ lần lượt một token ở mỗi phase. Mức sản xuất trung bình có thể giống SDF, nhưng cách token xuất hiện theo thời điểm khác nhau.

SDF chỉ mô tả được một rate cố định cho mỗi lần firing. Nếu thay chuỗi `2, 0, 2, 0, ...` bằng mức trung bình `1, 1, 1, 1, ...`, ta có thể giữ tổng số token sau nhiều phase nhưng làm mất **mẫu burst**, điều kiện đủ token và yêu cầu buffer tại từng bước.

```mermaid
flowchart LR
    A["Actor A<br/>P = [2, 0]"] --> Q["FIFO channel"]
    Q --> B["Actor B<br/>C = [1, 1]"]
```

Hình minh họa chuỗi rate thay đổi theo phase. Trong một CSDF thực tế, actor có thể có nhiều kênh đầu vào/đầu ra; mỗi phase quy định rate riêng trên từng kênh.

CSDF thường hữu ích trong:

- Xử lý tín hiệu số (DSP) có các giai đoạn lấy mẫu hoặc biến đổi theo block.
- Pipeline audio/video, nơi mỗi frame hoặc block có cấu trúc xử lý lặp theo phase.
- Bộ giải mã, bộ đóng gói hoặc phân tích gói có bước đọc header và bước xử lý payload.
- Phần cứng streaming có lịch truyền dữ liệu lặp và số token mỗi bước đã biết.

## 2. Actor và chuỗi phase

Trong CSDF, một actor có một chuỗi phase hữu hạn và thực hiện chúng theo thứ tự tuần hoàn:

\[
\phi_0 \rightarrow \phi_1 \rightarrow \cdots
\rightarrow \phi_{L-1} \rightarrow \phi_0 \rightarrow \cdots
\]

\(L\) là số phase trong một chu kỳ của actor. Mỗi lần actor firing, nó thực hiện **phase hiện tại**, tiêu thụ/phát token theo các rate của phase đó, rồi chuyển sang phase tiếp theo.

Ví dụ actor A có hai phase trên cạnh đi ra:

| Phase | Token phát mỗi firing |
| --- | ---: |
| \(\phi_0\) | 2 |
| \(\phi_1\) | 0 |
| Chu kỳ lặp | 2 firing, tổng 2 token |

Actor B có hai phase trên cạnh đầu vào:

| Phase | Token tiêu thụ mỗi firing |
| --- | ---: |
| \(\phi_0\) | 1 |
| \(\phi_1\) | 1 |
| Chu kỳ lặp | 2 firing, tổng 2 token |

**Phase là một phần trạng thái của actor.** Nếu actor A đã chạy phase \(\phi_0\), lần firing kế tiếp phải là \(\phi_1\), không thể tùy ý quay lại \(\phi_0\) chỉ vì scheduler thấy buffer thuận tiện hơn. Sau phase cuối, actor trở về phase đầu.

### Rate trên từng cạnh

Với cạnh \(e\) từ actor A đến actor B, ký hiệu:

- \(p_{A,e}(k)\): số token A sản xuất trên cạnh \(e\) ở phase \(k\).
- \(c_{B,e}(j)\): số token B tiêu thụ trên cạnh \(e\) ở phase \(j\).
- \(L_A\), \(L_B\): số phase trong chu kỳ tương ứng của A và B.

Các rate này là số nguyên không âm đã biết trước. Giá trị có thể bằng 0 ở một phase; điều đó nghĩa là actor không phát hoặc không tiêu thụ token trên cạnh ấy trong lần firing đó.

Một actor có thể có rate khác nhau trên các cạnh khác nhau. Ví dụ, phase đọc header có thể tiêu thụ một token từ kênh điều khiển, nhưng chưa tiêu thụ token từ kênh payload.

## 3. Từ SDF đến CSDF: điều gì thay đổi?

| Đặc điểm | SDF | CSDF |
| --- | --- | --- |
| Rate mỗi firing | Cố định ở mọi lần firing | Cố định theo phase, có thể khác giữa các phase |
| Chuỗi hành vi | Một cấu hình rate lặp lại | Một chuỗi phase lặp theo thứ tự xác định |
| Trạng thái phase | Không cần chu kỳ phase riêng | Cần biết phase hiện tại của mỗi actor |
| Cân bằng token | Rate cố định trên cạnh | Tổng rate qua toàn bộ chu kỳ phase |
| Lập lịch | Actor firing khi đủ token theo rate cố định | Actor firing khi đủ token theo rate của phase hiện tại |
| Phân tích buffer | Theo firing với rate cố định | Phải xét mẫu rate ở từng phase và thứ tự lịch |
| Mức linh hoạt | Phù hợp tốc độ đều | Mô tả được burst/idle có chu kỳ |

CSDF vẫn giữ tính **đồng bộ theo nghĩa rate và thứ tự phase đã biết trước**. Điều đó không có nghĩa mọi actor phải chạy đồng thời theo đồng hồ toàn cục. Scheduler có thể chạy các firing tuần tự hoặc song song miễn là bảo toàn phụ thuộc, phase order và điều kiện token.

SDF là trường hợp đặc biệt của CSDF khi mỗi actor chỉ có một phase, hoặc mọi phase có cùng rate và có thể gộp thành một cấu hình không đổi.

## 4. Phương trình cân bằng theo toàn bộ chu kỳ phase

Trong SDF, cân bằng trên cạnh A→B là:

\[
q_A p = q_B c
\]

Trong CSDF, rate thay đổi theo phase. Ta cộng tổng lượng token sản xuất và tiêu thụ trong **một chu kỳ phase hoàn chỉnh**:

\[
P_{A,e} = \sum_{k=0}^{L_A-1} p_{A,e}(k)
\]

\[
C_{B,e} = \sum_{j=0}^{L_B-1} c_{B,e}(j)
\]

Khi \(q_A\) là số chu kỳ hoàn chỉnh của A và \(q_B\) là số chu kỳ hoàn chỉnh của B trong một lần lặp toàn mạng, phương trình cân bằng trở thành:

\[
q_A P_{A,e} = q_B C_{B,e}
\]

hay:

\[
q_A \sum_{k=0}^{L_A-1} p_{A,e}(k)
=
q_B \sum_{j=0}^{L_B-1} c_{B,e}(j)
\]

**Quy ước quan trọng:** trong bài này, repetition vector đếm **số chu kỳ phase hoàn chỉnh** của mỗi actor. Vì vậy, nếu actor A có \(L_A=3\) phase và \(q_A=2\), A thực hiện tổng cộng \(2\times3=6\) phase firings trong một chu kỳ lặp toàn mạng.

Phương trình cân bằng bảo đảm tổng token trên cạnh trở về mức ban đầu sau khi tất cả actor hoàn thành số chu kỳ tương ứng. Nó chưa chứng minh rằng tồn tại thứ tự firing hợp lệ ở từng bước.

### 4.1. Ví dụ một cạnh

Actor A sản xuất theo chu kỳ \([2,0]\), còn actor B tiêu thụ theo chu kỳ \([1,1]\):

\[
P_A = 2+0=2,\qquad C_B=1+1=2
\]

Do đó:

\[
2q_A=2q_B \Rightarrow q_A=q_B
\]

Repetition vector nguyên dương tối tiểu là:

\[
\boxed{\mathbf q=(q_A,q_B)^T=(1,1)^T}
\]

Mỗi actor chạy một chu kỳ phase; vì cả hai có hai phase, số phase firing tương ứng là 2 và 2. Tổng lượng sản xuất và tiêu thụ đều là 2 token.

### 4.2. Ma trận cân bằng tổng quát

Với nhiều actor và nhiều cạnh, xây dựng ma trận \(\Gamma_{CSDF}\) theo tổng rate của từng chu kỳ:

- Hệ số dương ở cột actor nguồn là tổng production rate trên cạnh.
- Hệ số âm ở cột actor đích là âm của tổng consumption rate trên cạnh.
- Các actor không liên quan có hệ số 0.

Hệ phương trình:

\[
\Gamma_{CSDF}\mathbf q=\mathbf 0
\]

Nghiệm nguyên dương tối tiểu là repetition vector theo **chu kỳ actor**. Cách xây dựng tương tự SDF, nhưng mỗi hệ số được tính từ tổng rate của tất cả phase trong chu kỳ tương ứng.

Nếu không tồn tại nghiệm nguyên dương, các chuỗi rate không cân bằng được theo số chu kỳ actor đã định nghĩa. Nếu có nghiệm, ta vẫn cần kiểm tra phase sequence và initial tokens để tìm lịch khả thi.

## 5. Ví dụ đầy đủ: actor phát theo burst, actor tiêu thụ đều theo phase

Xét hai actor A và B nối bởi một FIFO channel, ban đầu không có token:

```mermaid
flowchart LR
    A["Actor A<br/>P = [2, 0]"] -->|"FIFO"| B["Actor B<br/>C = [1, 1]"]
```

Rate theo phase:

| Actor | Phase 0 | Phase 1 | Tổng mỗi chu kỳ |
| --- | ---: | ---: | ---: |
| A: production | 2 | 0 | 2 |
| B: consumption | 1 | 1 | 2 |

Repetition vector là \((1,1)\). Một lịch phase-level hợp lệ:

\[
A_0,\ B_0,\ A_1,\ B_1
\]

Theo dõi số token:

| Bước | Phase firing | Số token phát/tiêu thụ | Token còn trong channel |
| ---: | --- | ---: | ---: |
| 0 | Ban đầu | — | 0 |
| 1 | A phase 0 | +2 | 2 |
| 2 | B phase 0 | −1 | 1 |
| 3 | A phase 1 | +0 | 1 |
| 4 | B phase 1 | −1 | 0 |

Sau một chu kỳ, A và B đều trở về phase 0, channel trở về số token ban đầu. Buffer peak của lịch này là 2 token.

Nếu thay bằng SDF có rate trung bình 1 token mỗi firing, ta không còn biểu diễn được việc A phát hai token ở phase 0 rồi không phát ở phase 1. Tổng lượng token vẫn bằng nhau, nhưng khả năng firing và buffer ở từng thời điểm khác nhau. Đây là lý do CSDF giữ chuỗi phase thay vì chỉ dùng rate trung bình.

## 6. Điều kiện firing và phase order

Một phase firing hợp lệ khi:

1. Actor đang ở phase \(k\) theo thứ tự tuần hoàn.
2. Mỗi cạnh đầu vào có ít nhất số token mà phase \(k\) cần tiêu thụ.
3. Firing tiêu thụ đúng số token đầu vào theo phase.
4. Firing sản xuất đúng số token đầu ra theo phase.
5. Actor chuyển sang phase tiếp theo (quay lại phase 0 sau phase cuối).

Nếu actor B đang ở phase 1 và phase này cần lấy 1 token, nhưng channel rỗng, B phải chờ. B không được tự quay về phase 0 để lấy một cấu hình rate khác. Việc bỏ qua phase sẽ phá vỡ chu kỳ hành vi đã khai báo.

### Phase zero-rate

Rate bằng 0 là hợp lệ. Một phase có thể:

- Chỉ tiêu thụ mà không sản xuất trên một cạnh.
- Chỉ sản xuất mà không tiêu thụ trên một cạnh.
- Không giao tiếp trên một cạnh cụ thể.
- Không giao tiếp trên bất kỳ cạnh dữ liệu nào nhưng vẫn thực hiện công việc nội bộ.

Một phase không tiêu thụ token có thể đủ điều kiện ngay cả khi các channel đầu vào rỗng. Điều đó không có nghĩa actor được phép bỏ qua thứ tự phase.

## 7. Repetition vector chưa phải lịch CSDF

Repetition vector cho biết **bao nhiêu chu kỳ phase** của mỗi actor cần thực hiện. Lịch CSDF còn phải thỏa các điều kiện:

- Bảo toàn thứ tự phase bên trong mỗi actor.
- Ở mỗi phase firing, có đủ token trên mọi cạnh đầu vào.
- Không vượt giới hạn buffer nếu triển khai có giới hạn.
- Sau khi hoàn thành số chu kỳ actor theo vector, phase của mọi actor trở về trạng thái ban đầu và marking token trở lại như trước.

Một vector thỏa phương trình tổng không đảm bảo mọi thứ tự firing đều hợp lệ. Nếu actor cần token ở phase đầu nhưng không có token khởi tạo hoặc producer chưa thể phát, lịch có thể deadlock.

### Initial tokens và chu trình

Với đồ thị có chu trình, **initial tokens** có thể cần thiết để khởi động quá trình. Xét A và B phụ thuộc vòng: A cần một token từ B trước khi phát cho B; B cũng cần một token từ A trước khi phát cho A. Nếu cả hai channel ban đầu rỗng, không actor nào firing được, dù tổng production và consumption có thể cân bằng.

CSDF không loại bỏ vấn đề này. Phase đầu tiên của mỗi actor và initial marking phải được xét khi tìm lịch.

## 8. Buffer sizing và tác động của chuỗi phase

Tổng production/consumption trong một chu kỳ chỉ cho biết lượng token ròng bằng 0; nó không cho biết **buffer peak**. Buffer phụ thuộc vào:

- Mẫu production/consumption trong từng phase.
- Thứ tự firing được chọn.
- Initial tokens trên cạnh.
- Những ràng buộc phụ thuộc giữa các actor.
- Khả năng chạy song song và giới hạn tài nguyên.

Trong ví dụ A:[2,0], B:[1,1], lịch A0→B0→A1→B1 cần buffer peak 2. Nếu B không thể chạy ngay sau A0 vì còn phụ thuộc đầu vào khác, token có thể phải chờ lâu hơn; khi nhiều actor cùng phát vào các cạnh khác, nhu cầu bộ nhớ có thể tăng.

Khi tối ưu lịch CSDF, thường cần cân bằng:

| Mục tiêu | Tác động |
| --- | --- |
| Giảm buffer peak | Hạn chế số token chờ đồng thời |
| Tăng song song | Có thể cần buffer lớn hơn để các actor không phải chờ nhau |
| Giảm số lần chuyển context | Có thể chain nhiều phase trên cùng worker |
| Giảm độ trễ | Ưu tiên firing tạo dữ liệu cho nhánh đang chờ |
| Tránh deadlock | Chọn thứ tự firing phù hợp với token hiện có và chu trình |

Nếu triển khai bằng buffer hữu hạn, ghi vào channel đầy có thể block hoặc kích hoạt backpressure. Khi đó cần kiểm tra lịch với capacity thực tế, không chỉ với phương trình cân bằng lý thuyết.

## 9. Mô phỏng CSDF bằng Java

Ví dụ Java 17 sau mô phỏng actor A có production rate \([2,0]\) và actor B có consumption rate \([1,1]\). Mỗi actor tự giữ chỉ số phase; lịch được viết tường minh để thấy thứ tự phase và lượng token trong FIFO.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class CsdfPhaseDemo {
    static final class Producer {
        private final Deque<String> channel;
        private int phase;
        private int nextToken = 1;

        Producer(Deque<String> channel) {
            this.channel = channel;
        }

        void fire() {
            if (phase == 0) {
                String first = "x" + nextToken++;
                String second = "x" + nextToken++;
                channel.addLast(first);
                channel.addLast(second);
                System.out.println("A phase 0 produced "
                        + first + ", " + second);
            } else {
                System.out.println("A phase 1 produced 0 tokens");
            }
            phase = (phase + 1) % 2;
        }
    }

    static final class Consumer {
        private final Deque<String> channel;
        private int phase;

        Consumer(Deque<String> channel) {
            this.channel = channel;
        }

        void fire() {
            if (channel.isEmpty()) {
                throw new IllegalStateException(
                        "Not enough tokens for current phase");
            }
            String value = channel.removeFirst();
            System.out.println("B phase " + phase
                    + " consumed " + value);
            phase = (phase + 1) % 2;
        }
    }

    public static void main(String[] args) {
        Deque<String> channel = new ArrayDeque<>();
        Producer a = new Producer(channel);
        Consumer b = new Consumer(channel);

        // One periodic schedule: A0, B0, A1, B1.
        a.fire();
        System.out.println("buffer=" + channel.size());

        b.fire();
        System.out.println("buffer=" + channel.size());

        a.fire();
        System.out.println("buffer=" + channel.size());

        b.fire();
        System.out.println("buffer=" + channel.size());

        System.out.println("one CSDF cycle completed");
    }
}
```

Lưu thành `CsdfPhaseDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```text
javac CsdfPhaseDemo.java
java CsdfPhaseDemo
```

Kết quả:

```text
A phase 0 produced x1, x2
buffer=2
B phase 0 consumed x1
buffer=1
A phase 1 produced 0 tokens
buffer=1
B phase 1 consumed x2
buffer=0
one CSDF cycle completed
```

Ví dụ mô phỏng một lịch tuần tự hợp lệ, không phải scheduler tổng quát. `ArrayDeque` không tự chặn khi rỗng; mã kiểm tra điều kiện token trước khi consumer firing. Một runtime thực tế cần quản lý trạng thái enabled, phase, buffer, đồng thời và deadlock.

## 10. CSDF khác Dynamic Dataflow như thế nào?

Điểm phân biệt chính là **nguồn gốc của sự thay đổi rate**:

| Mô hình | Rate thay đổi theo | Có thể phân tích trước chu kỳ? |
| --- | --- | --- |
| SDF | Không thay đổi giữa các firing | Có; một rate cố định |
| CSDF | Phase hiện tại trong chuỗi tuần hoàn đã biết | Có; tổng rate và phase sequence đã biết |
| Dynamic Dataflow | Giá trị dữ liệu, nhánh điều kiện hoặc trạng thái runtime | Không nhất thiết; scheduler phải phản ứng với dữ liệu thực tế |

Ví dụ:

- Actor phát \([2,0,2,0,\ldots]\) theo chu kỳ đã biết là CSDF.
- Actor phát số token bằng giá trị trường `length` của từng gói là dynamic nếu `length` không biết trước.
- Actor phát một token ở mọi firing là SDF.

CSDF tạo điểm cân bằng giữa khả năng mô tả và khả năng phân tích: linh hoạt hơn SDF nhưng vẫn giữ chu kỳ rate xác định để hỗ trợ lập lịch tĩnh.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Dùng rate trung bình thay chuỗi phase | Mất thông tin burst/idle và điều kiện token tại từng bước | Giữ production/consumption rate theo phase |
| Đảo thứ tự phase để dễ chạy | Phá hành vi tuần hoàn đã định nghĩa | Lưu phase index và chỉ chuyển sau firing hợp lệ |
| Chỉ cân bằng một phase | Các actor có chu kỳ khác nhau; cần xét toàn bộ chu kỳ | Cộng rate trên mọi phase trước khi lập phương trình |
| Nghĩ repetition vector là schedule | Vector không chứa thứ tự phase firing | Tạo lịch và kiểm tra token availability |
| Bỏ qua initial tokens | Chu trình có thể deadlock ngay từ đầu | Kiểm tra initial marking và firing đầu tiên |
| Bỏ qua buffer peak | Cân bằng tổng không giới hạn lượng token tồn đồng thời | Theo dõi occupancy sau từng phase firing |
| Dùng CSDF cho rate phụ thuộc dữ liệu tùy ý | Không còn chu kỳ rate cố định | Chọn Dynamic Dataflow hoặc mô hình phù hợp |

## 12. Quy trình phân tích một đồ thị CSDF

1. Liệt kê actor, các cạnh và hướng truyền token.
2. Với mỗi actor, xác định số phase và thứ tự phase lặp.
3. Ghi production/consumption rate trên từng cạnh ở từng phase.
4. Cộng rate qua toàn chu kỳ của mỗi actor.
5. Viết phương trình cân bằng theo tổng chu kỳ và tìm repetition vector nguyên dương tối tiểu.
6. Chuyển vector chu kỳ thành số phase firing bằng cách nhân với số phase của actor.
7. Xác định initial tokens và kiểm tra điều kiện firing ở từng phase.
8. Tạo lịch hợp lệ, bảo toàn phase order và theo dõi buffer occupancy.
9. Đánh giá deadlock, buffer peak, khả năng song song và giới hạn tài nguyên.
10. Nếu rate không lặp theo phase cố định, xem xét CSDF có còn phù hợp hay cần mô hình động.

### Tự kiểm tra

**Câu 1:** Actor A có production sequence \([3,0]\), actor B có consumption sequence \([1,2]\). Repetition vector tối tiểu của hai actor là gì?

*Đáp án:* Tổng production A là 3, tổng consumption B là 3. Phương trình \(3q_A=3q_B\), do đó \((q_A,q_B)=(1,1)\).

**Câu 2:** Repetition vector \((1,1)\) có nghĩa mỗi actor chỉ firing một lần không?

*Đáp án:* Không. Trong bài này vector đếm chu kỳ phase hoàn chỉnh. Nếu mỗi actor có hai phase, mỗi actor firing hai lần trong một chu kỳ actor.

**Câu 3:** Có thể thay production sequence \([2,0]\) bằng SDF rate trung bình 1 không?

*Đáp án:* Chỉ khi yêu cầu không phụ thuộc mẫu burst và điều kiện token ở từng phase. Nếu cần bảo toàn thời điểm phát, khả năng firing hoặc buffer, thay bằng trung bình sẽ làm mất ngữ nghĩa.

**Câu 4:** Phương trình cân bằng có bảo đảm lịch không deadlock không?

*Đáp án:* Không. Cần kiểm tra initial tokens, phase order và từng firing có đủ token đầu vào.

## 13. Tổng kết

CSDF mở rộng SDF bằng cách cho phép mỗi actor có **chuỗi phase tuần hoàn**, trong đó production và consumption rate có thể thay đổi theo phase nhưng vẫn biết trước. Ta tính repetition vector bằng cách cân bằng **tổng token trên toàn bộ chu kỳ phase**:

\[
q_A\sum_k p_{A,e}(k)
=
q_B\sum_j c_{B,e}(j).
\]

Vector cho biết số chu kỳ actor cần chạy; lịch thực thi vẫn phải bảo toàn phase order, initial marking và điều kiện đủ token ở từng firing. Vì vậy, consistency không tự chứng minh lịch hợp lệ hoặc deadlock-free, và rate trung bình không thay thế được chuỗi phase khi mẫu burst có ý nghĩa.

Hãy dùng SDF khi rate không đổi, CSDF khi rate biến thiên theo chu kỳ đã biết, và mô hình dynamic khi số token phụ thuộc dữ liệu hoặc điều kiện runtime. Chọn đúng mô hình giúp phân tích repetition, lập lịch và buffer sát với hành vi thực tế của pipeline.
