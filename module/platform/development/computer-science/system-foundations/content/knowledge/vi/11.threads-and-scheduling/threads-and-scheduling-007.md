# Hàng đợi nhiều mức phản hồi và điều chỉnh độ ưu tiên

## 1. Vì sao cần hàng đợi nhiều mức phản hồi?

Bộ lập lịch CPU phải quyết định luồng hoặc tiến trình runnable nào được sử dụng CPU tiếp theo. Một hệ thống tương tác cần phản hồi nhanh khi người dùng nhấn phím, gửi request hoặc thao tác với giao diện. Trong khi đó, các tác vụ tính toán dài cũng cần được cấp CPU đủ công bằng để hoàn tất.

Nếu chỉ dùng một hàng đợi Round Robin với quantum cố định, mọi tác vụ đều được đối xử giống nhau dù hành vi khác nhau. Tác vụ thường xuyên chờ I/O có thể chỉ cần một khoảng CPU ngắn rồi nhường CPU; tác vụ tính toán có thể liên tục dùng hết quantum. Hai kiểu này có nhu cầu khác nhau.

**Multilevel Feedback Queue (MLFQ)** là thuật toán lập lịch dùng nhiều hàng đợi runnable có mức ưu tiên khác nhau. Scheduler điều chỉnh mức ưu tiên dựa trên hành vi sử dụng CPU của tác vụ theo thời gian. Tác vụ thường nhường CPU sớm có thể tiếp tục ở hàng đợi ưu tiên cao; tác vụ liên tục dùng hết phần CPU được cấp thường bị chuyển xuống hàng đợi ưu tiên thấp hơn.

MLFQ hướng tới ba mục tiêu:

- Phản hồi nhanh cho tác vụ tương tác và I/O-bound.
- Vẫn cấp CPU cho tác vụ CPU-bound để chúng có thể tiến triển.
- Tự điều chỉnh ưu tiên mà không yêu cầu ứng dụng khai báo chính xác loại công việc từ trước.

Trong Computer Science System Foundations, chủ đề này kết nối thread scheduling, preemption, context switch, CPU burst, I/O wait và công bằng tài nguyên. MLFQ là một mô hình quan trọng để hiểu cách hệ điều hành cân bằng độ phản hồi với thông lượng và starvation.

## 2. Cấu trúc của MLFQ

MLFQ có nhiều hàng đợi runnable. Mỗi hàng đợi tương ứng với một mức ưu tiên; hàng đợi có ưu tiên cao được chọn trước hàng đợi có ưu tiên thấp.

Một cấu hình minh họa:

~~~text
Ưu tiên cao nhất
    Q0  -> Round Robin, quantum 4 ms
    Q1  -> Round Robin, quantum 8 ms
    Q2  -> Round Robin, quantum 16 ms
    Q3  -> Round Robin, quantum 32 ms
Ưu tiên thấp nhất
~~~

Khi chọn tác vụ:

1. Scheduler tìm hàng đợi có ưu tiên cao nhất đang có tác vụ runnable.
2. Chọn tác vụ ở đầu hàng đợi đó theo chính sách nội bộ của hàng đợi.
3. Cấp CPU trong phạm vi quantum hoặc đến khi tác vụ block, kết thúc hay bị preempt.
4. Cập nhật mức ưu tiên theo lượng CPU đã dùng và chính sách MLFQ.

Trong cùng một hàng đợi, Round Robin là lựa chọn phổ biến. Một số thiết kế dùng chính sách khác, ví dụ FIFO ở hàng đợi thấp nhất. Số hàng đợi, quantum và quy tắc điều chỉnh ưu tiên là tham số của thuật toán, không phải hằng số chung cho mọi hệ điều hành.

~~~mermaid
flowchart TD
    A["Tác vụ runnable"] --> B{"Hàng đợi ưu tiên cao nhất không rỗng"}
    B --> C["Chọn tác vụ trong hàng đợi"]
    C --> D["Cấp CPU theo quantum"]
    D --> E{"Tác vụ block, kết thúc hay hết quantum?"}
    E -->|Block| F["Đưa vào hàng chờ sự kiện"]
    E -->|Kết thúc| K["Đánh dấu hoàn tất"]
    E -->|Hết quantum| G["Cập nhật CPU allotment"]
    E -->|Bị preempt| J
    G --> H{"Đã dùng hết allotment ở mức này?"}
    H -->|Có| I["Demote xuống hàng đợi thấp hơn"]
    H -->|Không| J["Giữ mức ưu tiên hiện tại"]
    I --> A
    J --> A
    F -->|Sự kiện hoàn tất| A
~~~

## 3. Các quy tắc nền tảng

Một MLFQ cần xác định rõ ít nhất năm chính sách:

1. Có bao nhiêu hàng đợi ưu tiên?
2. Mỗi hàng đợi dùng thuật toán nào để chọn tác vụ?
3. Quantum ở từng mức là bao lâu?
4. Khi nào tác vụ được chuyển xuống hoặc lên hàng đợi khác?
5. Làm thế nào để tác vụ ưu tiên thấp không bị bỏ đói?

### 3.1. Ưu tiên cao hơn được chạy trước

Nếu Q0 có tác vụ runnable và Q2 cũng có tác vụ runnable, scheduler chọn Q0. Khi một tác vụ ở hàng đợi ưu tiên cao hơn trở nên runnable, scheduler có thể preempt tác vụ đang chạy ở hàng đợi thấp hơn tại điểm lập lịch phù hợp.

Điều này giúp một tác vụ tương tác vừa thức dậy sau I/O không phải chờ toàn bộ tác vụ CPU-bound ở hàng đợi thấp hơn hoàn tất.

### 3.2. Round Robin trong cùng mức

Các tác vụ cùng mức ưu tiên thường chia sẻ CPU theo Round Robin. Mỗi tác vụ được cấp một quantum; khi hết quantum mà vẫn runnable, nó được đưa về cuối hàng đợi cùng mức hoặc được xử lý theo chính sách cụ thể của scheduler.

Round Robin trong cùng mức tạo cơ hội tiến triển cho các tác vụ ngang ưu tiên. Nó không bảo đảm mọi tác vụ hoàn tất trong cùng thời gian vì chúng có thể có CPU burst, thời gian block và số lần thức dậy khác nhau.

### 3.3. Quantum thường dài hơn ở mức ưu tiên thấp

Quantum ngắn ở hàng đợi trên giúp tác vụ tương tác có cơ hội chạy sớm và nhường CPU nhanh. Quantum dài hơn ở hàng đợi dưới giảm số lần context switch cho các tác vụ tính toán dài.

Ví dụ, một tác vụ CPU-bound ở Q3 có thể được chạy trong lát 32 ms, trong khi tác vụ ở Q0 chỉ cần tối đa 4 ms trước khi scheduler xem xét lại. Đây là lựa chọn thiết kế; quantum quá ngắn gây overhead, còn quantum quá dài làm tăng thời gian phản hồi.

## 4. Quantum và CPU allotment khác nhau

Hai tham số thường bị nhầm:

- **Quantum (time slice)**: thời gian CPU tối đa của một lượt chạy liên tục trước khi scheduler xem xét chuyển tác vụ.
- **CPU allotment**: tổng lượng CPU mà tác vụ được phép sử dụng tại một mức ưu tiên trước khi bị demote.

Ví dụ, Q0 có quantum 4 ms và allotment 8 ms. Một tác vụ có thể nhận hai lượt 4 ms ở Q0. Khi tổng CPU đã dùng tại mức này đạt 8 ms, nó bị chuyển xuống Q1.

Allotment có thể được theo dõi qua nhiều quantum và nhiều lần block/wakeup. Nếu chỉ đếm thời gian của một lượt chạy, tác vụ có thể liên tục nhường CPU ngay trước khi hết quantum để tránh bị demote.

### 4.1. Vì sao cần allotment?

Giả sử tác vụ CPU-bound luôn dùng hết quantum. Nó cần bị chuyển dần xuống hàng đợi thấp hơn để các tác vụ tương tác mới đến có thể được phục vụ nhanh.

Nếu scheduler chỉ demote khi tác vụ chạy hết một quantum liên tục, tác vụ có thể lách quy tắc bằng cách nhường CPU hoặc thực hiện I/O rất ngắn trước khi quantum kết thúc. Allotment tích lũy giúp scheduler nhận ra tổng lượng CPU tác vụ đã tiêu thụ tại mức đó.

### 4.2. Khi tác vụ block trước khi hết quantum

Tác vụ I/O-bound thường chạy một đoạn ngắn rồi chờ đĩa, mạng hoặc sự kiện. Nó có thể rời CPU trước khi dùng hết quantum. MLFQ thường xem hành vi này là dấu hiệu tác vụ cần phản hồi nhanh và có thể giữ mức ưu tiên hiện tại.

Quy tắc cụ thể khác nhau giữa các biến thể. Một thiết kế có thể giữ nguyên mức ưu tiên nhưng vẫn trừ phần CPU đã dùng vào allotment; thiết kế khác có thể điều chỉnh dựa trên thời gian chờ I/O hoặc sự kiện. Điều quan trọng là không để việc block ngắn liên tục trở thành cách miễn phí để né demotion.

## 5. Thăng và giáng mức ưu tiên

### 5.1. Demotion: chuyển xuống hàng đợi thấp hơn

Khi một tác vụ dùng hết CPU allotment tại hàng đợi hiện tại, scheduler chuyển nó xuống hàng đợi có ưu tiên thấp hơn.

Đây là cách MLFQ nhận diện gần đúng tác vụ CPU-bound: tác vụ liên tục cần CPU và ít nhường CPU trước khi allotment cạn sẽ dần xuống mức thấp hơn.

Demotion không có nghĩa tác vụ bị dừng hoặc mất quyền chạy. Khi các hàng đợi cao hơn rỗng, nó vẫn được cấp CPU theo chính sách của mức hiện tại.

### 5.2. Promotion: chuyển lên hàng đợi ưu tiên cao hơn

Một số biến thể có thể nâng ưu tiên tác vụ khi nó chờ quá lâu, khi có sự kiện tương tác hoặc theo chính sách phản hồi. Promotion giúp tác vụ không bị mắc kẹt vĩnh viễn ở hàng đợi thấp.

Promotion cần có quy tắc rõ ràng:

- Khi nào tác vụ đủ điều kiện được nâng?
- Nâng một mức hay đưa về hàng đợi cao nhất?
- CPU allotment tại mức mới được đặt lại hay giữ lại?
- Làm thế nào tránh một tác vụ liên tục tạo sự kiện giả để được ưu tiên cao?

Không có một quy tắc promotion duy nhất cho mọi MLFQ. Một số thiết kế dựa chủ yếu vào periodic priority boost thay vì nâng riêng từng tác vụ.

### 5.3. Aging: tăng ưu tiên theo thời gian chờ

**Aging** là kỹ thuật điều chỉnh ưu tiên dựa trên thời gian tác vụ đã chờ. Nếu tác vụ ở mức thấp chờ quá lâu, scheduler có thể tăng mức ưu tiên của nó.

Aging giảm nguy cơ starvation khi hàng đợi ưu tiên cao liên tục có việc. Mức tăng và chu kỳ kiểm tra cần được chọn sao cho tác vụ chờ lâu có cơ hội chạy mà không làm mất hoàn toàn lợi ích của phân tầng ưu tiên.

## 6. Priority boost định kỳ

Một cách đơn giản để chống starvation là định kỳ đưa các tác vụ chưa kết thúc về mức ưu tiên cao nhất. Tác vụ đang blocked vẫn giữ trạng thái chờ; khi sự kiện hoàn tất, nó được đưa vào hàng đợi cao nhất theo chính sách boost. Cơ chế này thường gọi là **priority boost**.

Ví dụ:

~~~text
Mỗi T giây:
    đưa các tác vụ đủ điều kiện về Q0
    đặt lại bộ đếm allotment theo chính sách
~~~

Sau boost, scheduler quan sát lại hành vi CPU:

- Tác vụ tương tác tiếp tục block sớm và có thể giữ mức cao.
- Tác vụ CPU-bound tiếp tục dùng hết allotment và bị demote.

Priority boost tạo cơ hội định kỳ cho tác vụ mức thấp, nhưng nếu chu kỳ quá ngắn, các tác vụ CPU-bound liên tục được đưa lên Q0 và làm giảm khả năng phản hồi. Nếu chu kỳ quá dài, thời gian chờ tệ nhất của tác vụ thấp cũng tăng.

### 6.1. Aging và priority boost

| Cơ chế | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| Aging | Nâng ưu tiên của tác vụ chờ lâu | Cần theo dõi thời gian chờ và chọn ngưỡng |
| Priority boost | Định kỳ đưa một nhóm hoặc tất cả tác vụ đủ điều kiện lên mức cao | Dễ triển khai nhưng có thể tạo burst cạnh tranh ở Q0 |
| Promotion theo sự kiện | Nâng khi tác vụ có sự kiện tương tác hoặc hoàn tất I/O | Có thể bị lợi dụng nếu không tính CPU allotment |

Các cơ chế có thể kết hợp. Mục tiêu là tạo giới hạn hợp lý cho thời gian chờ mà vẫn giữ khả năng ưu tiên tác vụ cần phản hồi nhanh.

## 7. Ví dụ MLFQ với tác vụ CPU-bound và I/O-bound

Giả sử có ba hàng đợi:

| Hàng đợi | Ưu tiên | Quantum | CPU allotment |
|---|---:|---:|---:|
| Q0 | Cao nhất | 4 ms | 8 ms |
| Q1 | Trung bình | 8 ms | 16 ms |
| Q2 | Thấp nhất | 16 ms | 32 ms |

Giả sử Q0 và Q1 dùng Round Robin; Q2 cũng dùng Round Robin trong ví dụ này. Một tác vụ CPU-bound Pcpu liên tục cần CPU. Một tác vụ tương tác Pio thường thức dậy, chạy ngắn rồi block chờ I/O.

### 7.1. Tác vụ CPU-bound dần xuống hàng đợi thấp

| Thời gian | Tác vụ | Hàng đợi | Diễn biến |
|---|---|---|---|
| 0–4 ms | Pcpu | Q0 | Dùng hết quantum thứ nhất |
| 4–8 ms | Pcpu | Q0 | Tổng allotment Q0 đạt 8 ms; demote xuống Q1 |
| 8–16 ms | Pcpu | Q1 | Dùng quantum 8 ms; còn 8 ms allotment tại Q1 |
| 16–17 ms | Pio | Q0 | Pio vừa thức dậy; ưu tiên cao hơn nên preempt Pcpu, chạy 1 ms rồi block I/O |
| 17–25 ms | Pcpu | Q1 | Tiếp tục chạy; allotment Q1 đạt 16 ms và demote xuống Q2 |

Ví dụ cho thấy MLFQ nhận diện Pcpu qua lượng CPU sử dụng tích lũy. Pio được phục vụ nhanh khi trở lại runnable ở mức ưu tiên cao.

### 7.2. Tác vụ tương tác có thể giữ ưu tiên cao

Giả sử Pio chạy 1–2 ms rồi chờ bàn phím, đĩa hoặc phản hồi mạng. Khi nó block, CPU được cấp cho tác vụ khác. Khi sự kiện hoàn tất, Pio trở lại hàng đợi runnable.

Nếu chính sách cho phép giữ mức ưu tiên khi block sớm và allotment chưa cạn, Pio tiếp tục được phục vụ ở Q0. Nhờ vậy, nó không phải chờ các tác vụ CPU-bound đã xuống Q2 hoàn thành toàn bộ công việc.

MLFQ không biết chắc tác vụ có phải “tương tác” hay không. Nó chỉ quan sát hành vi sử dụng CPU và block, rồi dùng hành vi đó làm tín hiệu để điều chỉnh ưu tiên.

## 8. Chống starvation và bảo đảm tiến triển

**Starvation** xảy ra khi một tác vụ runnable phải chờ vô hạn vì các tác vụ khác liên tục được ưu tiên hơn.

MLFQ có nguy cơ starvation tự nhiên: nếu Q0 luôn có tác vụ, Q2 có thể không bao giờ được chọn. Aging hoặc priority boost tạo cơ hội cho tác vụ thấp quay lại mức cao.

### 8.1. Thời gian chờ và fairness

Không nên chỉ đo thời gian CPU trung bình. Cần quan sát:

- Waiting time: tổng thời gian tác vụ runnable nhưng chưa được cấp CPU.
- Response time: thời gian từ khi tác vụ được đưa vào hệ thống đến lần đầu được cấp CPU. Với tác vụ tương tác đã chạy trước đó, có thể đo riêng wake-up latency từ lúc nó trở lại runnable sau I/O đến lần chạy tiếp theo.
- Turnaround time: thời gian từ khi tác vụ được đưa vào hệ thống đến khi hoàn tất.
- CPU share: tỷ lệ CPU mà tác vụ hoặc nhóm tác vụ nhận được.
- Số lần bị preempt và số lần chuyển hàng đợi.

Một scheduler có response time tốt cho tác vụ tương tác vẫn có thể bất công với tác vụ batch nếu không có aging hoặc giới hạn thời gian chờ.

### 8.2. Fairness không có nghĩa mọi tác vụ luôn nhận CPU bằng nhau

Một tác vụ có thể block phần lớn thời gian và chỉ cần CPU ngắn; tác vụ khác cần CPU liên tục. Mục tiêu của MLFQ là phản hồi theo hành vi và vẫn đảm bảo tiến triển, không nhất thiết chia CPU bằng nhau cho mọi tiến trình.

Nếu cần chia CPU công bằng giữa người dùng, nhóm hoặc container, scheduler có thể cần thêm cơ chế phân bổ theo nhóm, weight hoặc quota ngoài MLFQ cơ bản.

## 9. Gaming scheduler và cách thiết kế chống lách luật

Một vấn đề kinh điển là tác vụ có thể cố ý nhường CPU ngay trước khi hết quantum để tránh bị demote, dù tổng nhu cầu CPU của nó rất lớn.

Ví dụ:

~~~text
Q0 quantum = 4 ms
Tác vụ chạy 3,9 ms
Tác vụ gọi yield hoặc thực hiện I/O rất ngắn
Tác vụ quay lại Q0
Lặp lại
~~~

Nếu scheduler chỉ nhìn từng lần chạy riêng lẻ, tác vụ có thể duy trì ưu tiên cao vô thời hạn.

Các cách giảm gaming:

- Theo dõi CPU allotment tích lũy tại từng mức, không chỉ quantum của lượt chạy hiện tại.
- Tính cả các lần chạy trước khi tác vụ block hoặc yield.
- Giới hạn mức promotion dựa trên thời gian chờ và lịch sử sử dụng CPU.
- Dùng periodic boost có kiểm soát thay vì nâng ưu tiên vô điều kiện sau mọi lần I/O.
- Quan sát hành vi trong cửa sổ thời gian đủ dài để tránh bị đánh lừa bởi một burst ngắn.

Chính sách cần cân bằng: nếu phạt mọi lần yield quá mạnh, tác vụ tương tác thực sự cũng có thể bị hạ ưu tiên dù nó thường xuyên phải chờ sự kiện bên ngoài.

## 10. MLFQ và preemption

MLFQ thường được dùng với scheduler có preemption. Nếu tác vụ ở hàng đợi thấp đang chạy và một tác vụ ở hàng đợi cao trở nên runnable, scheduler có thể thu hồi CPU từ tác vụ thấp để chạy tác vụ cao.

Preemption cải thiện response time nhưng có chi phí:

- Context switch lưu và khôi phục trạng thái thực thi.
- Cache CPU có thể bị ảnh hưởng khi chuyển giữa các tác vụ.
- Scheduler phải cập nhật hàng đợi và bộ đếm thời gian.
- Quá nhiều lần chuyển ngữ cảnh làm giảm CPU dành cho công việc hữu ích.

Quantum ngắn làm tăng tần suất scheduler xem xét lại lựa chọn. Quantum dài giảm overhead nhưng làm tác vụ ưu tiên cao phải chờ lâu hơn nếu không có preemption.

### 10.1. Preemption do quantum và do ưu tiên

Hai sự kiện khác nhau:

- **Quantum expiration**: tác vụ đã dùng hết time slice ở mức hiện tại; scheduler chọn tác vụ tiếp theo theo chính sách hàng đợi.
- **Priority preemption**: tác vụ ưu tiên cao hơn trở nên runnable; tác vụ đang chạy ở mức thấp có thể bị preempt trước khi hết quantum.

Việc bị preempt do ưu tiên không nhất thiết có nghĩa tác vụ đã dùng hết allotment. Bộ đếm CPU cần phản ánh chính xác thời gian thực sự đã chạy.

## 11. Phân biệt MLFQ với các thuật toán khác

| Thuật toán | Cách chọn tác vụ | Điều chỉnh ưu tiên | Điểm mạnh / hạn chế |
|---|---|---|---|
| FCFS | Tác vụ đến trước chạy trước | Không | Đơn giản; tác vụ dài có thể làm tác vụ ngắn chờ lâu |
| Round Robin | Luân phiên trong một hàng đợi | Không | Chia sẻ CPU đơn giản; quantum ảnh hưởng response và overhead |
| Fixed-priority scheduling | Hàng đợi ưu tiên cao chạy trước | Ưu tiên thường cố định | Phù hợp khi lớp ưu tiên được biết trước; có thể starvation |
| Multilevel Queue | Nhiều hàng đợi theo lớp tác vụ | Thường không phản hồi theo hành vi | Phân loại rõ; tác vụ khó đổi lớp |
| MLFQ | Nhiều hàng đợi và phản hồi theo hành vi | Có demotion, promotion, aging/boost | Linh hoạt; cần chọn tham số và chống gaming |
| Proportional-share / fair scheduling | Phân bổ CPU theo weight hoặc mức công bằng | Theo chính sách chia sẻ | Hữu ích cho fairness; không nhất thiết ưu tiên response theo kiểu MLFQ |

### 11.1. Multilevel Queue khác Multilevel Feedback Queue

**Multilevel Queue (MLQ)** phân loại tác vụ vào các hàng đợi theo lớp đã xác định, chẳng hạn foreground và background. Tác vụ thường ở lại hàng đợi được gán.

**MLFQ** cho phép tác vụ di chuyển giữa các hàng đợi dựa trên hành vi CPU, thời gian chờ hoặc sự kiện theo chính sách. Từ “Feedback” nói đến vòng phản hồi: scheduler quan sát cách tác vụ dùng CPU rồi điều chỉnh ưu tiên.

## 12. MLFQ và scheduler trong hệ điều hành hiện đại

MLFQ là mô hình rất hữu ích để học cách scheduler cân bằng độ phản hồi và công bằng. Tuy nhiên, không nên mặc định mọi hệ điều hành hiện đại triển khai nguyên xi MLFQ giáo khoa.

Ví dụ:

- Linux dùng Completely Fair Scheduler (CFS) trong nhiều phiên bản kernel truyền thống cho các tác vụ thông thường; từ Linux 6.6, fair scheduling class bắt đầu tích hợp EEVDF, tiếp nối và thay thế dần cách chọn tác vụ của CFS. Các chính sách real-time và deadline dùng lớp lập lịch khác.
- Windows có dynamic priority cho nhiều luồng thông thường, gồm các cơ chế điều chỉnh ưu tiên dựa trên sự kiện và mức cơ sở; chính sách chi tiết khác MLFQ giáo khoa.
- Hệ điều hành có thể kết hợp nhiều scheduling class, nhóm tài nguyên, CPU affinity và cơ chế ưu tiên riêng.

Vì vậy, MLFQ nên được xem là mô hình thuật toán để hiểu nguyên lý phản hồi ưu tiên. Khi phân tích một hệ điều hành cụ thể, cần xem tài liệu và phiên bản scheduler đang chạy thay vì suy ra từ tên thuật toán.

## 13. Nhiều CPU và hàng đợi theo lõi

Ví dụ MLFQ cơ bản thường giả định một CPU để dễ hình dung. Trên máy đa lõi, scheduler còn phải quyết định tác vụ chạy trên CPU nào.

Một số vấn đề phát sinh:

- Mỗi CPU có thể có run queue riêng để giảm tranh chấp khóa.
- Tác vụ có thể được di chuyển giữa các CPU để cân bằng tải.
- CPU affinity và cache locality có thể khiến di chuyển tác vụ tốn chi phí.
- Mức ưu tiên phải được diễn giải nhất quán khi nhiều CPU cùng chọn tác vụ.
- Tác vụ ưu tiên cao có thể cần preempt một tác vụ trên CPU khác tùy thiết kế.

MLFQ đa lõi cần thêm cơ chế đồng bộ hàng đợi và load balancing. Một hàng đợi toàn cục đơn giản có thể dễ mô tả nhưng gây tranh chấp khi nhiều lõi cùng truy cập.

## 14. Chọn tham số và đánh giá MLFQ

Không có một bộ tham số tối ưu cho mọi workload. Khi thiết kế hoặc mô phỏng MLFQ, cần xác định:

1. Số mức ưu tiên.
2. Quantum của mỗi mức.
3. CPU allotment tại từng mức.
4. Chính sách khi tác vụ block hoặc yield.
5. Quy tắc promotion và demotion.
6. Chu kỳ priority boost hoặc ngưỡng aging.
7. Chính sách hàng đợi cuối cùng.

### 14.1. Quantum quá ngắn

- Context switch diễn ra thường xuyên.
- Chi phí scheduler và cache tăng.
- Tác vụ tính toán dài bị chia nhỏ quá mức.

### 14.2. Quantum quá dài

- Tác vụ tương tác có thể phải chờ lâu.
- Response time tăng khi tác vụ ưu tiên cao vừa trở nên runnable.
- Hệ thống có thể giống FCFS hơn trong từng mức.

### 14.3. Boost quá thường xuyên hoặc quá thưa

Boost quá thường xuyên làm nhiều tác vụ CPU-bound liên tục quay lại mức cao, giảm lợi ích phân tầng. Boost quá thưa làm tác vụ ở mức thấp chờ lâu và tăng nguy cơ starvation.

### 14.4. Chỉ số đánh giá

| Mục tiêu | Chỉ số nên quan sát |
|---|---|
| Phản hồi tương tác | Response time p50/p95/p99 |
| Hoàn tất công việc | Turnaround time |
| Công bằng | Waiting time, CPU share, thời gian chờ lớn nhất |
| Hiệu quả CPU | Throughput, CPU utilization |
| Chi phí lập lịch | Context switch rate, scheduler overhead |
| Ổn định ưu tiên | Số lần promotion/demotion và phân bố tác vụ theo queue |

Nên thử với nhiều workload: tác vụ CPU-bound, I/O-bound, burst ngắn, workload hỗn hợp và workload cố tình yield gần hết quantum. Đo cả trung bình lẫn tail để phát hiện tác vụ bị bỏ đói.

## 15. Mô phỏng chính sách MLFQ

Một mô phỏng đơn giản có thể duy trì:

- Một deque cho mỗi mức ưu tiên.
- Quantum và allotment cho từng mức.
- CPU time đã dùng của mỗi tác vụ tại mức hiện tại.
- Trạng thái runnable, running, blocked hoặc finished.
- Thời điểm tác vụ thức dậy sau I/O.

Pseudocode:

~~~text
while còn tác vụ chưa hoàn tất:
    nếu đến kỳ priority boost:
        đưa các tác vụ đủ điều kiện về mức cao theo chính sách

    q = hàng đợi ưu tiên cao nhất không rỗng
    task = lấy tác vụ đầu q
    budget = min(quantum[q], allotment_remaining(task, q))

    chạy task cho đến khi:
        - hết budget,
        - task block,
        - task kết thúc,
        - hoặc bị preempt bởi tác vụ ưu tiên cao hơn

    cập nhật CPU time thực tế đã dùng

    nếu task kết thúc:
        đánh dấu hoàn tất
    nếu task block:
        đưa vào hàng chờ sự kiện
    nếu task còn runnable và allotment tại q đã hết:
        chuyển task xuống q thấp hơn
    nếu task còn runnable và allotment chưa hết:
        đưa task về vị trí phù hợp trong q
~~~

Đây là khung mô phỏng, không phải đặc tả đầy đủ của mọi MLFQ. Một mô phỏng cần xử lý chính xác sự kiện đến, I/O completion, preemption, tie-breaking và thời gian CPU đã dùng.

### 15.1. Kiểm tra một lịch chạy

Khi kiểm tra mô phỏng, hãy xác nhận:

- Tác vụ ở hàng đợi cao hơn không bị bỏ qua khi runnable.
- Tác vụ cùng mức tuân thủ chính sách hàng đợi.
- CPU allotment được tính tích lũy đúng qua nhiều lần chạy.
- Tác vụ block không bị tính CPU trong thời gian chờ I/O.
- Tác vụ thức dậy được đưa về đúng mức theo quy tắc đã chọn.
- Aging/boost thực sự tạo cơ hội cho tác vụ chờ lâu.
- Không có tác vụ bị demote hoặc promote chỉ vì bị preempt trước khi dùng CPU tương ứng.

## 16. Phân biệt starvation, priority inversion và deadlock

Ba vấn đề này có thể cùng xuất hiện trong hệ thống đồng thời nhưng nguyên nhân khác nhau:

- **Starvation**: một tác vụ runnable liên tục không được cấp CPU vì tác vụ khác được ưu tiên hơn.
- **Priority inversion**: tác vụ ưu tiên cao phải chờ tài nguyên đang bị giữ bởi tác vụ ưu tiên thấp; tác vụ ưu tiên trung bình có thể làm tình hình kéo dài.
- **Deadlock**: các tác vụ chờ lẫn nhau theo chu trình tài nguyên và không thể tiếp tục.

MLFQ có thể giảm starvation bằng aging hoặc priority boost. Nó không tự giải quyết priority inversion do mutex. Hệ điều hành hoặc runtime có thể dùng priority inheritance hoặc priority ceiling để xử lý một số trường hợp priority inversion.

Deadlock cần phân tích quan hệ chờ tài nguyên, thứ tự khóa, phát hiện hoặc phòng tránh chu trình; đổi hàng đợi ưu tiên không làm các khóa tự được giải phóng.

## 17. Những lỗi thiết kế và hiểu nhầm thường gặp

| Nhầm lẫn hoặc cách làm sai | Hệ quả | Cách hiểu đúng |
|---|---|---|
| Xem quantum và allotment là một | Tác vụ có thể né demotion bằng cách yield sớm | Theo dõi tổng CPU đã dùng tại từng mức |
| Luôn đưa tác vụ vừa I/O xong lên Q0 | Tác vụ có thể lợi dụng I/O ngắn để giữ ưu tiên | Xác định rõ chính sách wakeup và tính allotment |
| Không có aging hoặc boost | Tác vụ ở queue thấp có thể starvation | Đặt cơ chế giới hạn thời gian chờ |
| Quantum mọi mức giống nhau mà không có lý do | Mất lợi ích cân bằng response và overhead | Chọn quantum theo mục tiêu từng mức và đo thực tế |
| Demote ngay khi bị preempt | Tác vụ có thể bị hạ dù chưa dùng đủ CPU | Chỉ tính CPU thực sự đã tiêu thụ |
| Cho rằng MLFQ biết chính xác loại ứng dụng | Scheduler chỉ suy luận từ hành vi quan sát | Xem phân loại là heuristic |
| Nghĩ MLFQ giải quyết mọi vấn đề ưu tiên | Priority inversion và deadlock vẫn tồn tại | Dùng cơ chế khóa và đồng bộ phù hợp |
| Cho rằng Linux/Windows dùng nguyên xi MLFQ giáo khoa | Hiểu sai scheduler thực tế | Kiểm tra scheduling class và phiên bản hệ điều hành |

## 18. Tự kiểm tra

1. MLFQ khác Multilevel Queue ở khả năng nào?
2. Vì sao tác vụ I/O-bound thường được giữ ở hàng đợi ưu tiên cao?
3. Quantum và CPU allotment khác nhau như thế nào?
4. Vì sao cần tính allotment tích lũy qua nhiều lần chạy?
5. Khi nào tác vụ CPU-bound bị demote?
6. Aging và periodic priority boost giải quyết vấn đề gì?
7. Vì sao tác vụ có thể gaming scheduler bằng cách yield trước khi hết quantum?
8. Khi một tác vụ Q0 trở nên runnable, điều gì có thể xảy ra với tác vụ đang chạy ở Q2?
9. Quantum quá ngắn và quá dài tạo ra đánh đổi gì?
10. Vì sao MLFQ cơ bản khó triển khai hơn trên máy đa lõi?
11. MLFQ có tự giải quyết priority inversion không?
12. Nên dùng những metric nào để đánh giá response time và fairness?

**Gợi ý trả lời:** MLFQ cho phép tác vụ di chuyển giữa các queue theo feedback; I/O-bound thường block sớm nên cần phản hồi nhanh; quantum là một lượt chạy còn allotment là tổng CPU tại một mức trước demotion; allotment tích lũy chống yield để né hạ ưu tiên; tác vụ CPU-bound bị demote khi dùng hết allotment; aging/boost chống starvation; yield sớm có thể đánh lừa quy tắc chỉ nhìn một quantum; tác vụ Q0 có thể preempt tác vụ Q2; quantum ngắn tăng context switch còn quantum dài tăng response time; đa lõi cần đồng bộ run queue và load balancing; MLFQ không tự xử lý priority inversion; đo response percentile, waiting time, turnaround, CPU share và scheduler overhead.

## 19. Kết luận

Multilevel Feedback Queue tổ chức các tác vụ runnable thành nhiều hàng đợi ưu tiên và điều chỉnh vị trí của chúng dựa trên hành vi sử dụng CPU. Quantum quyết định độ dài một lượt chạy, còn CPU allotment quyết định tổng lượng CPU được dùng tại một mức trước khi demote. Tác vụ thường block sớm có thể giữ ưu tiên cao để phản hồi nhanh; tác vụ liên tục dùng CPU sẽ dần xuống hàng đợi thấp hơn. Aging và periodic priority boost tạo cơ hội cho tác vụ chờ lâu, trong khi theo dõi allotment tích lũy giúp hạn chế gaming scheduler. MLFQ là mô hình linh hoạt nhưng cần chọn quantum, allotment và chính sách promotion cẩn thận; đánh giá đúng phải xem đồng thời response time, fairness, throughput và overhead lập lịch.
