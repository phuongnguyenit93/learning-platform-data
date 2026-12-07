# Vai trò của token khởi tạo trên vòng phản hồi

Trong mô hình **Synchronous Dataflow (SDF)**, một mạng gồm các actor (tiến trình/toán tử) trao đổi token qua các kênh có hướng. Mỗi lần actor được kích hoạt (*firing*), nó tiêu thụ và tạo ra số token đã biết trước trên từng kênh. Với đồ thị không chu trình, dữ liệu thường đi từ nguồn tới đích theo một lịch thực thi. Nhưng khi đồ thị có **vòng phản hồi**, actor có thể phải đọc dữ liệu từ một kênh mà chỉ chính vòng đó mới tạo ra.

**Token khởi tạo (initial token)** là token đã có sẵn trên kênh trước khi vòng lặp bắt đầu. Nó biểu diễn trạng thái hoặc độ trễ ban đầu và có thể cho phép actor đầu tiên trong chu trình được kích hoạt. Nếu mọi actor trong vòng đều chờ token từ actor kế tiếp, một vòng phản hồi không có token ban đầu có thể deadlock ngay từ lúc khởi động.

Bài thuộc chương **Luồng đồng bộ** của module DATAFLOW_PROGRAMMING, tập trung vào vai trò của token khởi tạo trong việc mở vòng phản hồi, xác định hành vi ban đầu, lập lịch, tính xác định và phân tích deadlock trong SDF.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả actor, channel, token, production rate và consumption rate trong SDF.
2. Giải thích vì sao một chu trình phản hồi có thể không kích hoạt được nếu không có token khởi tạo.
3. Theo dõi số token trên từng kênh trước và sau một firing.
4. Phân biệt token khởi tạo với token đầu vào mới, tín hiệu kết thúc và buffer capacity.
5. Đánh giá tác động của số lượng và giá trị token ban đầu tới trạng thái khởi đầu, độ trễ và khả năng lập lịch.
6. Sử dụng phương trình cân bằng tốc độ để kiểm tra tính nhất quán của đồ thị SDF.
7. Nhận diện deadlock, thiếu token, buffer hữu hạn và các giới hạn khi triển khai mô hình trên hệ thống thực.

## 2. Nhắc lại mô hình Synchronous Dataflow

### 2.1. Actor, channel và token

Một đồ thị SDF thường được mô tả bởi:

- **Actor:** một đơn vị tính toán. Mỗi lần firing, actor chạy logic của nó một lần.
- **Channel/edge:** kênh có hướng nối output của actor gửi với input của actor nhận.
- **Token:** một đơn vị dữ liệu được truyền qua kênh.
- **Production rate:** số token actor ghi lên kênh trong một firing.
- **Consumption rate:** số token actor lấy khỏi kênh trong một firing.
- **Initial tokens/delays:** số token đã nằm trên kênh trước khi thực thi bắt đầu.

Đặc điểm quan trọng của SDF là số token được tiêu thụ và tạo ra trên mỗi cạnh được **xác định tĩnh**. Ví dụ, actor A luôn tiêu thụ 2 token và tạo 3 token trên một firing của nó. Đây là khác biệt với mô hình dataflow có tốc độ phát/nhận thay đổi tùy dữ liệu.

~~~mermaid
flowchart LR
    A["Actor A"] -->|"p = 2 tokens"| C["FIFO channel"]
    C -->|"c = 3 tokens"| B["Actor B"]
~~~

Trong mô hình, một firing của B chỉ đủ điều kiện khi kênh có ít nhất c = 3 token. Khi firing hoàn tất, nó lấy 3 token khỏi kênh. Token còn dư vẫn nằm trong FIFO theo thứ tự.

### 2.2. Điều kiện một actor được kích hoạt

Giả sử actor B có các input channel e1, e2, mỗi kênh cần số token lần lượt là c1, c2. B có thể firing khi **tất cả input channel** đều có đủ token:

\[
tokens(e_1)\ge c_1
\quad\land\quad
tokens(e_2)\ge c_2
\]

Khi firing:

- B tiêu thụ số token tương ứng trên từng input.
- B thực hiện phép tính.
- B tạo số token đã quy định trên từng output.

Trong mô hình SDF chuẩn, các rate này không thay đổi giữa các firing của cùng actor trên cùng cạnh. Một actor có thể cần nhiều input đồng thời; chỉ một input đã sẵn sàng chưa đủ để kích hoạt nếu input khác vẫn thiếu token.

### 2.3. “Đồng bộ” không có nghĩa mọi actor chạy cùng một thời điểm

Từ “synchronous” trong SDF nói đến **các tốc độ tiêu thụ/sản xuất token đã biết trước và ngữ nghĩa firing xác định**, hỗ trợ phân tích/lập lịch tĩnh. Nó không yêu cầu mọi actor phải chạy cùng clock tick, cũng không có nghĩa tất cả firing diễn ra đồng thời trên cùng một CPU.

Một runtime có thể thực thi các firing theo thứ tự tuần tự, trên nhiều thread hoặc phân tán qua nhiều node, miễn là tuân thủ các phụ thuộc token và lịch hợp lệ.

## 3. Vòng phản hồi trong đồ thị SDF

### 3.1. Cạnh phản hồi tạo phụ thuộc vòng

Xét hai actor:

- A đọc một token trạng thái x, tính y = x + 1, rồi gửi y sang B.
- B đọc y, phát nó ra output quan sát và đưa chính giá trị đó trở lại A làm trạng thái kế tiếp.

Đồ thị:

~~~mermaid
flowchart LR
    A["Actor A: x → x + 1"] -->|"1 token"| B["Actor B: forward"]
    B -->|"feedback: 1 token"| A
    B -->|"output: 1 token"| O["Sink"]
~~~

Mỗi firing của A tiêu thụ 1 token trên feedback input và tạo 1 token sang B. Mỗi firing của B tiêu thụ 1 token từ A, tạo 1 token trả về feedback và 1 token tới sink.

Hai actor có phụ thuộc vòng: A cần dữ liệu từ B; B cần dữ liệu từ A. Nếu feedback channel rỗng và A/B đều cần một token để firing, cả hai đều chưa thể bắt đầu.

### 3.2. Không có token ban đầu: vòng không thể khởi động

Trạng thái ban đầu:

| Kênh | Số token ban đầu | Điều kiện cần |
| --- | ---: | ---: |
| Feedback B → A | 0 | A cần 1 |
| A → B | 0 | B cần 1 |

- A không firing được vì feedback channel chưa có token.
- B không firing được vì channel A → B chưa có token.
- Không actor nào tạo dữ liệu để mở khóa actor còn lại.

~~~mermaid
flowchart LR
    A["A: cần 1 token"] -->|"A → B: 0 token"| B["B: cần 1 token"]
    B -->|"B → A: 0 token"| A
~~~

Đây là **deadlock ngay khi khởi động** đối với chu trình này. Scheduler đổi thứ tự chạy A trước hay B trước cũng không giúp được: điều kiện firing chưa thỏa.

### 3.3. Có một token khởi tạo: vòng có thể bắt đầu

Đặt một token giá trị x0 = 0 lên feedback channel B → A trước khi bắt đầu:

~~~mermaid
flowchart LR
    A["A: x → x + 1"] -->|"1 token"| B["B: forward"]
    B -->|"feedback: [x0 = 0]"| A
    B -->|"output"| O["Sink"]
~~~

Bây giờ:

1. A đọc token 0, tính 1 và ghi một token 1 lên A → B.
2. B đọc token 1, phát 1 ra sink và ghi token 1 lên feedback channel.
3. A có thể đọc token 1, tính 2; B tiếp tục chuyển 2.
4. Chu trình tiếp diễn với các giá trị 3, 4, ...

Token x0 không chỉ làm vòng lặp hết deadlock; nó còn xác định **trạng thái ban đầu** của phép tính. Nếu token ban đầu là 10, chuỗi output sẽ bắt đầu bằng 11, 12, ... thay vì 1, 2, ...

## 4. Theo dõi token qua từng firing

Để hiểu vai trò của token khởi tạo, cần đếm token trên mỗi kênh thay vì chỉ nhìn mũi tên.

Ký hiệu:

- eBA: feedback channel từ B về A.
- eAB: channel từ A sang B.
- eBO: output channel từ B tới sink.

Mỗi firing của A: tiêu thụ 1 từ eBA, sản xuất 1 vào eAB.

Mỗi firing của B: tiêu thụ 1 từ eAB, sản xuất 1 vào eBA và 1 vào eBO.

### 4.1. Diễn tiến khi có một token ban đầu

| Bước | Sự kiện | eBA sau bước | eAB sau bước | eBO đã phát |
| ---: | --- | ---: | ---: | --- |
| 0 | Khởi tạo eBA = [0] | 1 | 0 | — |
| 1 | A firing: đọc 0, tạo 1 | 0 | 1 | — |
| 2 | B firing: đọc 1, feedback 1 | 1 | 0 | 1 |
| 3 | A firing: đọc 1, tạo 2 | 0 | 1 | 1 |
| 4 | B firing: đọc 2, feedback 2 | 1 | 0 | 1, 2 |
| 5 | A firing: đọc 2, tạo 3 | 0 | 1 | 1, 2 |
| 6 | B firing: đọc 3, feedback 3 | 1 | 0 | 1, 2, 3 |

Sau mỗi cặp firing A rồi B, feedback channel lại có một token. Vòng lặp giữ được khả năng tiến triển.

### 4.2. Token là dữ liệu, không chỉ là một “cờ cho phép”

Nếu thay token 0 bằng token 100, output đầu tiên là 101. Điều này cho thấy initial token có thể chứa:

- Giá trị trạng thái ban đầu của thuật toán.
- Mẫu dữ liệu đầu tiên trong một pipeline tuần tự.
- Giá trị trễ (delay) của tín hiệu.
- Giá trị khởi tạo cho bộ lọc, bộ tích lũy hoặc phép tính lặp.

Không nên thay token khởi tạo bằng một giá trị tùy ý chỉ để chương trình chạy được. Giá trị đó phải phản ánh **ngữ nghĩa khởi đầu** mà bài toán yêu cầu.

### 4.3. Nhiều token khởi tạo

Nếu feedback channel chứa [x0, x1, x2], actor A có thể có nhiều lần firing đủ điều kiện (nếu các input rate tương ứng là 1). Khi A tạo kết quả, B cũng có thể có nhiều công việc sẵn sàng. Điều này có thể tăng số firing đang có khả năng tiến triển và mức song song, tùy cấu trúc mạng.

Tuy nhiên, số lượng token ban đầu cũng làm thay đổi chuỗi dữ liệu khởi đầu và trạng thái của hệ thống. Nhiều token hơn không mặc nhiên “tốt hơn”: chúng có thể biểu diễn nhiều mẫu trễ hợp lệ, hoặc làm thuật toán có kết quả khác với đặc tả ban đầu.

## 5. Token khởi tạo và khái niệm delay

Trong sơ đồ SDF, số token ban đầu trên cạnh thường được xem là **độ trễ (delay)** của cạnh. Với một cạnh có d initial tokens, kênh bắt đầu có d giá trị trước khi actor nhận thực hiện firing đầu tiên.

Ví dụ trong xử lý tín hiệu số:

~~~text
x[n] ──> (+) ──> y[n]
         ↑       |
         |       |
         └─ z⁻¹ ─┘
~~~

Phần tử z⁻¹ biểu diễn một đơn vị trễ: đầu ra của chu kỳ trước được đưa trở lại làm đầu vào của chu kỳ hiện tại. Token khởi tạo cung cấp giá trị cho trạng thái ở chu kỳ đầu tiên.

Một mô hình accumulator có thể được diễn tả:

\[
s[n]=s[n-1]+x[n]
\]

với trạng thái ban đầu:

\[
s[-1]=s_0
\]

Nếu không xác định s0, hệ thống chưa có đủ thông tin để tính giá trị đầu tiên. Initial token mang s0 làm rõ điều kiện ban đầu.

**Phân biệt số lượng và giá trị:**

- Số lượng initial tokens quyết định có bao nhiêu giá trị sẵn có trên kênh trước khi actor bắt đầu.
- Giá trị của từng token quyết định dữ liệu/trạng thái mà actor tiêu thụ.
- Độ trễ trong thuật toán thường liên quan đến vị trí của token trong chuỗi mẫu, không chỉ tổng số token.

## 6. Tác động của initial tokens tới lập lịch

### 6.1. Khả năng kích hoạt ban đầu

Một actor chỉ firing khi mọi input đủ token. Vì vậy, initial tokens có thể tạo ra một tập actor được kích hoạt ngay tại thời điểm bắt đầu. Nếu không có token trên bất kỳ cạnh nào của chu trình mà mọi actor đều cần đọc cạnh đó, vòng có thể bị khóa.

### 6.2. Repetition vector và phương trình cân bằng

SDF thường phân tích số lần mỗi actor phải firing trong một chu kỳ lịch để số token trên các cạnh trở về trạng thái ban đầu.

Với cạnh e từ actor u sang actor v:

- p(e): số token u sản xuất trên một firing.
- c(e): số token v tiêu thụ trên một firing.
- q(u), q(v): số firing của hai actor trong một lần lặp lịch (repetition vector).

Điều kiện cân bằng:

\[
q(u)\cdot p(e)=q(v)\cdot c(e)
\]

Ví dụ A sản xuất 2 token mỗi firing, B tiêu thụ 1 token mỗi firing:

\[
q(A)\cdot 2=q(B)\cdot 1
\]

Một repetition vector tối giản là q(A)=1, q(B)=2. Nghĩa là trong một chu kỳ lịch cân bằng, A firing một lần và B firing hai lần để lượng token sản xuất/tiêu thụ trên cạnh khớp nhau.

**Initial tokens không sửa được một đồ thị mất cân bằng tốc độ.** Chúng thay đổi trạng thái ban đầu và khả năng kích hoạt, còn phương trình repetition vector kiểm tra tính nhất quán dài hạn của tốc độ trên cạnh.

### 6.3. Initial tokens không tự bảo đảm có lịch hợp lệ

Có token ban đầu là điều kiện giúp mở khóa một số vòng phản hồi, nhưng chưa đủ để kết luận mạng luôn chạy được. Vẫn cần kiểm tra:

- Các actor có đủ token trên **tất cả** input hay không.
- Rate sản xuất/tiêu thụ có cân bằng không.
- Có lịch firing nào đưa mạng tới trạng thái không actor nào được kích hoạt không.
- Buffer capacity có đủ cho lịch đã chọn không.
- Actor có logic dữ liệu hoặc điều kiện kết thúc gây ngừng tiến triển không.

Một đồ thị có thể nhất quán về phương trình tốc độ nhưng vẫn có vấn đề về khả năng lập lịch hoặc deadlock do cấu trúc phụ thuộc và giới hạn buffer.

### 6.4. Tác động tới throughput và độ trễ

Trong một vòng phản hồi, token ban đầu là dữ liệu cho phép các firing trong chu trình tiến triển. Số token trên vòng có thể ảnh hưởng số lần lặp có thể nằm trong quá trình xử lý cùng lúc. Với actor có thời gian thực thi khác nhau, số delay cũng ảnh hưởng giới hạn throughput của chu trình.

Không thể kết luận rằng “thêm một token luôn tăng throughput”. Hiệu quả phụ thuộc tổng thời gian thực thi, tốc độ sản xuất/tiêu thụ, các vòng khác, tranh chấp tài nguyên và buffer. Để định lượng, cần timed SDF model và lịch thực thi cụ thể.

## 7. Deadlock, thiếu token và kết thúc luồng

### 7.1. Deadlock do thiếu token

Tình huống điển hình: A cần một token từ B; B cần một token từ A; cả hai channel rỗng. Không actor nào enabled.

Đây là deadlock cấu trúc ở vòng phản hồi. Thêm initial token có thể phá deadlock nếu token nằm đúng kênh và các rate/logic còn lại cho phép tiến triển.

### 7.2. Thiếu token trên một trong nhiều input

Giả sử actor C cần:

- 1 token từ A.
- 2 token từ B.

Nếu A đã có 1 token nhưng B chỉ có 1, C vẫn không thể firing. Token khởi tạo phải được phân tích **theo từng cạnh**, không chỉ đếm tổng số token trong toàn mạng.

### 7.3. Deadlock khác với nguồn đã hoàn tất

Một nguồn hữu hạn phát xong dữ liệu có thể khiến mạng ngừng tạo output vì không còn input mới. Đó có thể là **kết thúc bình thường**, không phải deadlock.

Ngược lại, nếu đặc tả yêu cầu tiếp tục xử lý nhưng mọi actor đều bị chặn do thiếu token, mạng đang deadlock. Cần phân biệt tín hiệu kết thúc/termination với token dữ liệu thông thường; không dùng một giá trị sentinel như 0 nếu 0 cũng là dữ liệu hợp lệ mà không có quy ước kiểu riêng.

## 8. Mô phỏng vòng phản hồi bằng Java 17

Ví dụ sau mô phỏng hai actor A và B với rate 1:1. Feedback channel được khởi tạo bằng token 0. A tăng giá trị một đơn vị, B chuyển giá trị trở lại feedback và đồng thời phát ra output.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfFeedback {
    public static void main(String[] args) {
        Deque<Integer> feedback = new ArrayDeque<>();
        Deque<Integer> aToB = new ArrayDeque<>();
        Deque<Integer> output = new ArrayDeque<>();

        // Initial token trên cạnh B -> A.
        feedback.addLast(0);

        for (int iteration = 0; iteration < 5; iteration++) {
            // Actor A: consume 1 từ feedback, produce 1 sang B.
            if (feedback.isEmpty()) {
                throw new IllegalStateException("A is not enabled");
            }
            int state = feedback.removeFirst();
            int next = state + 1;
            aToB.addLast(next);

            // Actor B: consume 1 từ A, produce 1 feedback và 1 output.
            if (aToB.isEmpty()) {
                throw new IllegalStateException("B is not enabled");
            }
            int value = aToB.removeFirst();
            feedback.addLast(value);
            output.addLast(value);

            System.out.println(output.removeFirst());
        }
    }
}
~~~

Kết quả:

~~~text
1
2
3
4
5
~~~

### 8.1. Mã mô phỏng điều gì?

- feedback đại diện kênh vòng phản hồi B → A.
- aToB đại diện kênh A → B.
- output là kênh quan sát kết quả.
- feedback.addLast(0) là initial token.
- Mỗi iteration thực hiện một firing A rồi một firing B.

Đây là **mô phỏng lịch tĩnh tuần tự** để minh họa token và firing. Nó không phải runtime SDF song song: chương trình tự chọn lịch A rồi B và không có scheduler tự động tìm mọi actor đang enabled.

### 8.2. Thử bỏ token khởi tạo

Nếu bỏ dòng:

~~~java
feedback.addLast(0);
~~~

thì feedback queue ban đầu rỗng. A không thể lấy token; do lịch ví dụ cố firing A trước, chương trình sẽ báo A is not enabled. B cũng không thể tự tạo token vì chưa có đầu vào từ A.

Đây là cách kiểm tra đơn giản cho deadlock khởi động trong ví dụ. Trong runtime thực tế, scheduler có thể theo dõi tập actor enabled và báo mạng không còn firing khả dụng.

## 9. Thiết kế và kiểm thử initial tokens

Khi xây dựng một vòng phản hồi SDF, nên trả lời lần lượt:

1. **Actor nào tiêu thụ token trên cạnh feedback?** Xác định consumption rate và điều kiện firing.
2. **Actor nào tạo token quay lại?** Xác định production rate và giá trị token được tạo.
3. **Trạng thái ban đầu của thuật toán là gì?** Token khởi tạo phải biểu diễn đúng trạng thái đó.
4. **Có đủ token để actor đầu tiên firing không?** Nếu actor có nhiều input, kiểm tra tất cả cạnh.
5. **Sau một firing, số token biến đổi thế nào?** Theo dõi từng cạnh để phát hiện thiếu/thừa token.
6. **Có repetition vector hợp lệ không?** Kiểm tra cân bằng tốc độ sản xuất/tiêu thụ.
7. **Có lịch không deadlock với buffer capacity thực tế không?** Kiểm tra cả chu trình và giới hạn bộ nhớ.

Một số ca kiểm thử hữu ích:

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Không có token ban đầu | Feedback channel rỗng, A/B đều cần 1 token | Không actor nào trong vòng enabled |
| Có một token | Feedback channel có [0] | A rồi B có thể firing |
| Token có giá trị khác | Feedback channel có [10] | Output bắt đầu từ 11 |
| Nhiều token ban đầu | Feedback có [0, 10] | Có thể có hai firing A sẵn sàng nếu rate và input khác cho phép |
| Thiếu một input phụ | Một input đủ, input còn lại thiếu | Actor chưa enabled |
| Rate không cân bằng | Production/consumption không có repetition vector dương | Không có lịch chu kỳ cân bằng theo giả định SDF |
| Buffer quá nhỏ | Bounded channel đầy trước khi actor cần đọc | Writer có thể bị block; phải kiểm tra deadlock mới |

## 10. Phân biệt SDF với KPN và các mô hình stream khác

| Đặc điểm | SDF | KPN cổ điển | Reactive Streams |
| --- | --- | --- | --- |
| Đơn vị tính toán | Actor với firing | Process tuần tự | Publisher/operator/subscriber |
| Số token mỗi firing | Rate cố định, biết trước | Số lần đọc/ghi có thể phụ thuộc dữ liệu | Phụ thuộc nguồn và operator |
| Đọc | Actor cần đủ token theo consumption rate | Blocking read trên FIFO | Subscriber nhận theo demand/giao thức |
| Ghi | Số token đầu ra cố định theo production rate | Non-blocking theo giả định kênh vô hạn | Publisher tuân thủ request/cancel |
| Initial token | Biểu diễn delay/trạng thái ban đầu trên cạnh | Token ban đầu có thể khởi động vòng phản hồi | Không phải khái niệm bắt buộc chung; có thể biểu diễn bằng dữ liệu/state |
| Lập lịch | Có thể phân tích và tạo lịch tĩnh | Tiến trình chạy theo blocking read/write | Runtime điều phối theo demand và scheduler |

KPN tổng quát hơn về số lần đọc/ghi vì hành vi process có thể phụ thuộc giá trị dữ liệu. SDF hạn chế hơn với rate cố định để có thể phân tích cân bằng và lập lịch tĩnh. Reactive Streams tập trung vào giao thức truyền dữ liệu bất đồng bộ và backpressure; nó không tự áp đặt rate cố định hay semantics initial token như SDF.

## 11. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Vòng phản hồi không bắt đầu | Không có token ban đầu trên cạnh cần thiết | Xác định trạng thái khởi tạo và đặt token đúng cạnh |
| Có token nhưng actor vẫn không chạy | Một input khác chưa đủ consumption rate | Kiểm tra token count trên từng input |
| Thêm token làm kết quả thay đổi | Token là dữ liệu/trạng thái ban đầu, không phải cờ bật | Chọn giá trị khởi tạo theo đặc tả thuật toán |
| Lịch lặp không trở về trạng thái token ban đầu | Production/consumption rate mất cân bằng | Giải phương trình repetition vector |
| Bounded buffer gây deadlock | Writer bị chặn trong chu trình | Phân tích lịch và dung lượng buffer, không giả định write luôn không chặn |
| Nhầm kết thúc với deadlock | Không phân biệt EOS và thiếu token | Thiết kế tín hiệu kết thúc riêng, theo dõi actor còn việc hay không |
| Kỳ vọng thêm token luôn tăng tốc | Bỏ qua thời gian actor và nút thắt khác | Phân tích timed SDF, throughput và buffer toàn mạng |

## 12. Bài tập thực hành

**Tình huống:** một bộ lọc tín hiệu có hai actor A và B trong vòng phản hồi:

- A tiêu thụ 1 token trạng thái từ feedback, cộng 2 rồi tạo 1 token.
- B tiêu thụ 1 token từ A, phát giá trị ra sink và đưa giá trị đó về feedback.
- Ban đầu feedback channel có token 3.

Yêu cầu:

1. Vẽ đồ thị gồm A, B, feedback channel và sink. Đánh dấu token ban đầu.
2. Tính năm giá trị đầu ra đầu tiên.
3. Nếu bỏ token ban đầu, actor nào được enabled? Giải thích.
4. Nếu initial token đổi từ 3 thành 10, kết quả thay đổi thế nào?
5. Giả sử A tạo 2 token mỗi firing nhưng B chỉ tiêu thụ 1 token mỗi firing. Tìm repetition vector tối giản cho cạnh A → B.
6. Nếu B cần 2 token từ A mỗi firing nhưng kênh A → B hiện chỉ có 1 token, điều kiện firing của B có thỏa không?
7. Giải thích vì sao giới hạn feedback buffer xuống 1 token có thể ảnh hưởng khả năng lập lịch khi actor có nhiều output hoặc có firing cần ghi trước khi đọc tiếp.

### Gợi ý đối chiếu

- Output từ token ban đầu 3 lần lượt là **5, 7, 9, 11, 13**.
- Nếu bỏ token ban đầu và cả A/B đều cần token trên cạnh trước khi firing, không actor nào trong chu trình được enabled.
- Với initial token 10, output bắt đầu **12, 14, 16, 18, 20**.
- Với A sản xuất 2 và B tiêu thụ 1, phương trình 2q(A) = q(B); repetition vector tối giản là q(A)=1, q(B)=2.
- B cần 2 token trên kênh A → B nhưng chỉ có 1 thì chưa thể firing.
- Buffer hữu hạn có thể block writer trong chu trình; cần phân tích lịch, thứ tự thao tác và dung lượng trên toàn mạng.

## 13. Ghi nhớ

- Trong SDF, mỗi firing tiêu thụ và sản xuất **số token cố định đã biết trước** trên từng cạnh.
- **Initial token** là dữ liệu có sẵn trước khi bắt đầu; nó có thể biểu diễn trạng thái ban đầu hoặc delay của vòng phản hồi.
- Một chu trình mà mọi actor đều chờ token từ actor kế tiếp có thể deadlock nếu không có token khởi tạo.
- Token khởi tạo ảnh hưởng cả **khả năng kích hoạt** lẫn **giá trị khởi đầu** của phép tính; không thể thay tùy ý.
- Phương trình cân bằng tốc độ và repetition vector kiểm tra tính nhất quán dài hạn; initial token không sửa được rate mất cân bằng.
- Có token không bảo đảm toàn mạng luôn có lịch hợp lệ; phải xét mọi input, buffer, thứ tự firing và điều kiện kết thúc.
- Khi chuyển sang triển khai thực tế, cần kiểm tra bounded buffer, backpressure, deadlock, trạng thái và lịch thực thi.

Khi thiết kế vòng phản hồi SDF, hãy xác định **actor nào cần token nào để firing, token ban đầu nằm trên cạnh nào và mang giá trị gì, rồi theo dõi số token sau từng firing**. Cách làm đó giúp giải thích chính xác vì sao vòng có thể khởi động, duy trì tiến triển hoặc deadlock.
