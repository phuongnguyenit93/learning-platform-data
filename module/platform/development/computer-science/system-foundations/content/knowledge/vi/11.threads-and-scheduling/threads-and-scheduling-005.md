# FCFS, SJF, round-robin và các giả định của từng chính sách

Khi nhiều tiến trình hoặc luồng cùng ở trạng thái sẵn sàng, CPU cần một chính sách để chọn tác vụ tiếp theo được chạy. Thành phần thực hiện quyết định này là **CPU scheduler**. Mỗi chính sách lập lịch phản ánh một mục tiêu và một tập giả định khác nhau: ưu tiên thứ tự đến, ưu tiên CPU burst ngắn hay chia thời gian CPU thành các lát nhỏ.

Ba chính sách cơ bản thường dùng để học lập lịch là **FCFS (First-Come, First-Served)**, **SJF (Shortest Job First)** và **Round-Robin (RR)**. FCFS dễ triển khai nhưng có thể khiến tác vụ ngắn phải chờ sau tác vụ dài. SJF giảm thời gian chờ trung bình trong mô hình lý tưởng nhưng cần biết hoặc ước lượng CPU burst. Round-robin chia CPU theo time quantum, phù hợp với hệ thống chia sẻ thời gian nhưng chịu ảnh hưởng trực tiếp từ độ dài quantum và chi phí chuyển ngữ cảnh.

## 1. CPU scheduler chọn ai để chạy?

Một tiến trình có thể luân phiên giữa CPU burst và I/O burst. CPU burst là khoảng thời gian tiến trình thực sự cần CPU trước khi chờ I/O hoặc nhường CPU; I/O burst là khoảng thời gian chờ thiết bị hay một sự kiện bên ngoài. Scheduler CPU chủ yếu chọn trong số các tiến trình/luồng đang **ready**, tức có thể chạy nếu được cấp CPU.

Trong hệ điều hành đa luồng, đơn vị được lập lịch có thể là kernel thread hoặc một thực thể thực thi khác tùy mô hình. Các ví dụ trong bài dùng từ “tiến trình” cho dễ theo dõi, nhưng cùng nguyên tắc có thể áp dụng cho các luồng kernel đang runnable.

```mermaid
flowchart TD
    A[New] --> B[Ready queue]
    B --> C[Running on CPU]
    C -->|Hết CPU burst / chờ I/O| D[Waiting / Blocked]
    D -->|I/O hoàn tất| B
    C -->|Bị preempt| B
    C -->|Kết thúc| E[Terminated]
```

Scheduler chọn một tác vụ từ ready queue. Dispatcher thực hiện chuyển quyền điều khiển cho tác vụ đó, bao gồm chuyển ngữ cảnh khi cần. Nếu tác vụ đang chạy kết thúc, tự block để chờ I/O hoặc bị preempt, scheduler lại có cơ hội chọn tác vụ khác.

## 2. Các đại lượng dùng để đánh giá chính sách lập lịch

Để so sánh chính sách, cần thống nhất các mốc thời gian:

- **Arrival time (thời điểm đến):** thời điểm tác vụ vào hệ thống hoặc trở thành ứng viên được lập lịch.
- **CPU burst (thời gian CPU cần):** tổng thời gian CPU mà tác vụ cần trong mô hình đơn giản.
- **First start time:** thời điểm tác vụ được cấp CPU lần đầu.
- **Completion time:** thời điểm tác vụ hoàn thành.

Từ đó tính các chỉ số:

\[
\text{Turnaround time} = \text{Completion time} - \text{Arrival time}
\]

\[
\text{Waiting time} = \text{Turnaround time} - \text{CPU burst}
\]

\[
\text{Response time} = \text{First start time} - \text{Arrival time}
\]

Các công thức trên giả định mỗi tác vụ có một CPU burst và không tính thời gian I/O. Với tác vụ có nhiều CPU burst xen kẽ I/O, waiting time là tổng thời gian ở ready queue; cần tách các khoảng chạy và chờ để tính chính xác.

Các mục tiêu thường gặp:

| Chỉ số | Ý nghĩa | Mục tiêu thường mong muốn |
| --- | --- | --- |
| CPU utilization | Tỷ lệ thời gian CPU bận | Cao, nhưng không phải bằng mọi giá |
| Throughput | Số tác vụ hoàn thành trong một đơn vị thời gian | Cao |
| Turnaround time | Từ lúc đến tới lúc hoàn thành | Thấp |
| Waiting time | Tổng thời gian chờ trong ready queue | Thấp |
| Response time | Từ lúc đến tới lần được chạy đầu tiên | Thấp, đặc biệt với hệ thống tương tác |
| Fairness | Mức công bằng khi chia tài nguyên | Tránh một tác vụ bị bỏ đói |

Không có một chính sách đơn giản nào tối ưu mọi chỉ số cùng lúc. Ví dụ, tăng quantum có thể giảm số lần chuyển ngữ cảnh nhưng làm tác vụ tương tác phải chờ lâu hơn trước khi được chạy lại.

## 3. Preemptive và non-preemptive scheduling

**Non-preemptive scheduling (lập lịch không cưỡng đoạt):** khi một tác vụ đã được cấp CPU, nó tiếp tục chạy cho tới khi kết thúc CPU burst, block để chờ sự kiện hoặc tự nhường CPU. Scheduler không lấy CPU chỉ vì một tác vụ khác vừa trở nên sẵn sàng.

**Preemptive scheduling (lập lịch cưỡng đoạt):** hệ điều hành có thể tạm dừng tác vụ đang chạy để cấp CPU cho tác vụ khác, chẳng hạn khi hết time quantum hoặc khi một tác vụ có ưu tiên cao hơn xuất hiện.

Preemption giúp cải thiện khả năng đáp ứng và chia sẻ CPU, nhưng cần lưu/khôi phục trạng thái thực thi và đồng bộ dữ liệu dùng chung. Việc chuyển từ một tác vụ sang tác vụ khác thường có chi phí **context switch**: lưu trạng thái của tác vụ cũ, nạp trạng thái tác vụ mới và có thể làm cache/TLB kém hiệu quả hơn.

FCFS và SJF cơ bản thường được dạy ở dạng non-preemptive. Biến thể preemptive của SJF thường gọi là **SRTF (Shortest Remaining Time First)**. Round-robin là chính sách preemptive.

## 4. FCFS — First-Come, First-Served

FCFS chọn tác vụ theo thứ tự chúng đi vào ready queue: tác vụ đến trước được chạy trước. Có thể hình dung đây là hàng đợi FIFO.

### Cách hoạt động

1. Khi tác vụ trở thành ready, đưa nó vào cuối hàng đợi.
2. Nếu CPU rảnh, lấy tác vụ ở đầu hàng đợi để chạy.
3. Trong FCFS non-preemptive, tác vụ tiếp tục dùng CPU cho tới khi CPU burst kết thúc hoặc nó block.
4. Khi CPU rảnh trở lại, chọn tác vụ tiếp theo ở đầu hàng đợi.

Ví dụ, ba tác vụ đều đến tại thời điểm 0:

| Tác vụ | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 8 |
| P2 | 0 | 4 |
| P3 | 0 | 2 |

Giả sử thứ tự đến khi hòa là P1, P2, P3. Gantt chart:

```text
0          8      12  14
|    P1    |  P2  | P3 |
```

P1 chạy trước vì đứng đầu hàng đợi, dù có CPU burst dài nhất.

### Tính các chỉ số FCFS

| Tác vụ | Bắt đầu | Hoàn thành | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 8 | 0 | 8 | 0 |
| P2 | 8 | 12 | 8 | 12 | 8 |
| P3 | 12 | 14 | 12 | 14 | 12 |
| **Trung bình** | — | — | **6,67** | **11,33** | **6,67** |

Với FCFS non-preemptive trong ví dụ một CPU burst, response time bằng waiting time vì tác vụ bắt đầu chạy ngay sau khi kết thúc thời gian chờ đầu tiên và không bị preempt.

### Ưu điểm và hạn chế

Ưu điểm:

- Đơn giản, dễ triển khai bằng hàng đợi FIFO.
- Thứ tự phục vụ dễ dự đoán; tác vụ đã vào hàng đợi không bị một tác vụ mới vượt lên.
- Chi phí lập lịch thấp và không cần ước lượng CPU burst.

Hạn chế:

- Tác vụ ngắn có thể phải chờ sau một tác vụ dài.
- Thời gian đáp ứng có thể kém trong hệ thống tương tác.
- Tác vụ CPU-bound dài ở đầu hàng đợi có thể làm nhiều tác vụ I/O-bound ngắn phải chờ.

Hiện tượng nhiều tác vụ ngắn phải chờ sau một tác vụ dài được gọi là **convoy effect**. FCFS vẫn hữu ích trong một số hàng đợi xử lý theo lô, nhưng thường không đủ cho hệ thống đa nhiệm tương tác.

### Giả định của FCFS

- Hàng đợi có thứ tự đến rõ ràng; nếu thời điểm đến trùng nhau cần quy tắc tie-break.
- Phiên bản cơ bản là non-preemptive.
- Không cần biết trước CPU burst.
- Tác vụ được phục vụ theo FIFO; tác vụ mới không vượt lên trước tác vụ đã chờ.
- Phân tích đơn giản thường giả định một CPU và bỏ qua chi phí context switch.

## 5. SJF — Shortest Job First

SJF chọn tác vụ có **CPU burst kế tiếp ngắn nhất** trong số các tác vụ đang ready. Tác vụ có burst ngắn được chạy trước để giảm thời gian chờ trung bình của toàn bộ tập tác vụ.

Trong bài toán lập lịch CPU, “job” thường được hiểu là CPU burst tiếp theo chứ không nhất thiết là toàn bộ thời gian sống của tiến trình. Một tiến trình có thể có nhiều CPU burst xen kẽ I/O; scheduler chỉ cần ước lượng burst sắp chạy.

### Cách hoạt động

1. Khi CPU rảnh, xem các tác vụ hiện có trong ready queue.
2. Chọn tác vụ có CPU burst kế tiếp ngắn nhất.
3. Trong SJF non-preemptive, cho tác vụ chạy tới khi CPU burst kết thúc hoặc nó block.
4. Khi CPU rảnh, chọn lại trong số các tác vụ đang ready.

Dùng cùng tập dữ liệu P1=8, P2=4, P3=2 và tất cả đến tại thời điểm 0. SJF chọn P3, rồi P2, cuối cùng P1:

```text
0  2      6          14
|P3|  P2  |    P1    |
```

| Tác vụ | Bắt đầu | Hoàn thành | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 6 | 14 | 6 | 14 | 6 |
| P2 | 2 | 6 | 2 | 6 | 2 |
| P3 | 0 | 2 | 0 | 2 | 0 |
| **Trung bình** | — | — | **2,67** | **7,33** | **2,67** |

Trong ví dụ này, SJF giảm waiting time trung bình từ 6,67 xuống 2,67 so với FCFS.

### Vì sao SJF có thể tối ưu waiting time trung bình?

Giả sử tất cả tác vụ đã có mặt trong hàng đợi, chỉ có một CPU, mỗi tác vụ cần một CPU burst đã biết chính xác, không có I/O, không có preemption và bỏ qua chi phí chuyển ngữ cảnh. Nếu tác vụ dài chạy trước tác vụ ngắn, tác vụ ngắn phải chờ toàn bộ burst dài. Đổi thứ tự để tác vụ ngắn chạy trước sẽ giảm thời gian chờ của tác vụ đó nhiều hơn phần tăng thời gian chờ của tác vụ dài. Lặp lại lập luận này dẫn tới thứ tự tăng dần theo CPU burst.

Vì vậy, trong mô hình batch lý tưởng nêu trên, SJF non-preemptive tối thiểu hóa tổng và trung bình waiting time. Kết quả này phụ thuộc vào giả định; nó không có nghĩa SJF luôn tốt nhất cho mọi workload thực tế.

### Vấn đề: CPU burst chưa biết trước

Hệ điều hành thường không biết chính xác tác vụ sẽ cần CPU bao lâu trước khi nó block hoặc kết thúc. Một cách tiếp cận là dự đoán burst kế tiếp dựa trên các burst trước đó bằng trung bình mũ:

\[
\tau_{n+1} = \alpha t_n + (1-\alpha)\tau_n
\]

Trong đó:

- `t_n` là độ dài burst vừa quan sát.
- `τ_n` là dự đoán trước đó.
- `τ_{n+1}` là dự đoán cho burst kế tiếp.
- `α` nằm trong khoảng 0 đến 1, quyết định mức ảnh hưởng của quan sát mới.

Nếu `α` gần 1, dự đoán phản ứng mạnh với burst gần nhất. Nếu `α` gần 0, dự đoán thay đổi chậm và phụ thuộc nhiều vào lịch sử cũ.

### Starvation và aging

Nếu liên tục có tác vụ burst ngắn xuất hiện, một tác vụ burst dài có thể bị trì hoãn rất lâu. Đây là nguy cơ **starvation (đói CPU)**.

Một kỹ thuật giảm starvation là **aging**: tăng dần độ ưu tiên của tác vụ theo thời gian chờ. Aging không phải thuộc tính bắt buộc của SJF thuần túy; nó là cơ chế bổ sung trong các scheduler dùng priority hoặc biến thể phù hợp.

### Giả định và hạn chế của SJF

- Scheduler chỉ chọn trong các tác vụ đã ready; không thể chọn một tác vụ chưa đến.
- Cần biết hoặc dự đoán CPU burst kế tiếp.
- SJF cơ bản là non-preemptive; tác vụ mới có burst ngắn hơn vẫn phải chờ tác vụ đang chạy kết thúc hoặc block.
- SJF tối ưu waiting time trung bình trong mô hình batch lý tưởng với burst biết trước, không có chi phí và một CPU.
- Tác vụ dài có thể bị starvation nếu liên tục có tác vụ ngắn tới.
- Một burst được dự đoán ngắn nhưng thực tế kéo dài có thể làm các dự đoán và kết quả lập lịch kém chính xác.

## 6. SRTF — biến thể preemptive của SJF

**Shortest Remaining Time First (SRTF)** là biến thể cưỡng đoạt của SJF. Thay vì chỉ so sánh độ dài burst ban đầu, scheduler so sánh **thời gian CPU còn lại** của các tác vụ ready và tác vụ đang chạy.

Khi một tác vụ mới đến với thời gian còn lại ngắn hơn tác vụ đang chạy, scheduler có thể preempt tác vụ hiện tại và chuyển CPU cho tác vụ mới.

Ví dụ:

| Tác vụ | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 7 |
| P2 | 2 | 4 |
| P3 | 4 | 1 |

Một lịch SRTF có thể là:

```text
0      2       4  5   7          12
|  P1  |  P2   |P3|P2|    P1    |
```

- Từ 0 tới 2, chỉ P1 ready nên P1 chạy; còn 5 đơn vị.
- Tại thời điểm 2, P2 đến với burst 4, ngắn hơn 5 còn lại của P1 nên P1 bị preempt.
- Tại thời điểm 4, P3 đến với burst 1, ngắn hơn 2 còn lại của P2 nên P2 bị preempt.
- P3 kết thúc tại 5; P2 còn 2 và chạy tới 7; sau đó P1 chạy 5 đơn vị còn lại tới 12.

| Tác vụ | Lần đầu chạy | Hoàn thành | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 12 | 5 | 12 | 0 |
| P2 | 2 | 7 | 1 | 5 | 0 |
| P3 | 4 | 5 | 0 | 1 | 0 |
| **Trung bình** | — | — | **2,00** | **6,00** | **0,00** |

SRTF có thể giảm waiting time trung bình so với SJF non-preemptive khi các tác vụ đến ở những thời điểm khác nhau và burst được biết chính xác. Đổi lại, nó cần theo dõi thời gian còn lại, xử lý preemption và chịu chi phí chuyển ngữ cảnh. Tác vụ dài cũng có nguy cơ starvation nếu liên tục có tác vụ ngắn tới.

## 7. Round-robin (RR)

Round-robin được thiết kế cho môi trường chia sẻ thời gian. Ready queue được tổ chức như hàng đợi vòng; mỗi tác vụ được cấp CPU tối đa một khoảng thời gian gọi là **time quantum** hoặc time slice.

### Cách hoạt động

1. Lấy tác vụ ở đầu ready queue và cấp CPU tối đa `q` đơn vị thời gian.
2. Nếu tác vụ kết thúc hoặc block trước khi hết quantum, chuyển sang tác vụ tiếp theo.
3. Nếu quantum hết mà tác vụ vẫn runnable, preempt nó và đưa nó về cuối ready queue.
4. Lặp lại cho tới khi không còn tác vụ ready.

Với P1=8, P2=4, P3=2, tất cả đến lúc 0 và quantum `q=2`:

```text
0  2  4  6  8  10 12 14
|P1|P2|P3|P1| P2| P1|P1|
```

Ở thời điểm 6, P3 kết thúc. P1 và P2 tiếp tục luân phiên; P2 kết thúc ở thời điểm 10, P1 hoàn thành ở thời điểm 14.

| Tác vụ | Lần đầu chạy | Hoàn thành | Waiting time | Turnaround time | Response time |
| --- | ---: | ---: | ---: | ---: | ---: |
| P1 | 0 | 14 | 6 | 14 | 0 |
| P2 | 2 | 10 | 6 | 10 | 2 |
| P3 | 4 | 6 | 4 | 6 | 4 |
| **Trung bình** | — | — | **5,33** | **10,00** | **2,00** |

Round-robin cho P2 và P3 cơ hội phản hồi sớm hơn FCFS trong ví dụ này, dù tổng waiting time không thấp bằng SJF.

### Chọn time quantum

Time quantum là tham số quan trọng:

- Nếu `q` quá lớn so với CPU burst, phần lớn tác vụ hoàn thành hoặc block trước khi hết quantum; RR gần giống FCFS.
- Nếu `q` quá nhỏ, tác vụ bị preempt thường xuyên, số context switch tăng và CPU mất nhiều thời gian cho overhead.
- Nếu `q` ở mức hợp lý, các tác vụ ready có cơ hội được chạy định kỳ và response time thường dễ dự đoán hơn.

Không có một quantum tối ưu cho mọi hệ thống. Cần cân nhắc độ dài CPU burst thường gặp, tốc độ timer, chi phí context switch, số lượng tác vụ runnable và yêu cầu tương tác. Một quy tắc kinh điển trong mô hình giảng dạy là chọn quantum đủ lớn để phần lớn CPU burst ngắn hoàn thành trong một lát, nhưng không lớn tới mức làm mất tính chia sẻ thời gian.

### Ưu điểm và hạn chế

Ưu điểm:

- Mỗi tác vụ ready được cấp CPU theo lượt, tạo cảm giác hệ thống phản hồi thường xuyên.
- Phù hợp với hệ thống time-sharing và các workload tương tác.
- Không cần biết trước CPU burst.
- Có thể triển khai bằng hàng đợi vòng và timer preemption.

Hạn chế:

- Kết quả phụ thuộc mạnh vào time quantum.
- Quantum nhỏ làm tăng context switch và overhead.
- Quantum lớn làm response time của tác vụ phía sau dài hơn.
- RR cơ bản không xét deadline hoặc mức quan trọng của tác vụ.
- Nếu nhiều tác vụ có mức ưu tiên khác nhau, cần chính sách bổ sung để tránh một nhóm chiếm CPU quá nhiều.

### Giả định của Round-robin

- Có một ready queue vòng với thứ tự phục vụ xác định.
- Mỗi tác vụ được cấp tối đa một quantum mỗi lượt.
- Scheduler có timer hoặc cơ chế preemption để lấy lại CPU khi quantum hết.
- Tác vụ có thể kết thúc hoặc block trước khi quantum hết.
- Mô hình cơ bản giả định các tác vụ cùng mức ưu tiên và dùng chung quantum.
- Phân tích lý tưởng thường bỏ qua chi phí context switch, nhưng triển khai thật phải tính chi phí này.

## 8. So sánh FCFS, SJF và Round-robin

| Tiêu chí | FCFS | SJF non-preemptive | Round-robin |
| --- | --- | --- | --- |
| Quy tắc chọn | Đến trước chạy trước | CPU burst kế tiếp ngắn nhất trong ready queue | Theo lượt, tối đa một quantum |
| Preemption | Không trong phiên bản cơ bản | Không trong phiên bản cơ bản | Có khi quantum hết |
| Cần biết CPU burst? | Không | Có hoặc cần dự đoán | Không |
| Độ phức tạp cơ bản | Thấp | Cao hơn do phải so sánh burst | Thấp đến trung bình |
| Response time | Có thể rất kém nếu tác vụ dài đứng trước | Tốt cho tác vụ ngắn, có thể kém cho tác vụ dài | Thường phù hợp hơn cho time-sharing |
| Waiting time trung bình | Có thể cao do convoy effect | Tối ưu trong mô hình batch lý tưởng | Phụ thuộc quantum và tải |
| Starvation | Thường tránh được với hàng đợi hữu hạn và phục vụ FIFO | Có thể xảy ra với tác vụ dài | Tránh starvation trong mô hình một queue công bằng, mỗi quantum hữu hạn |
| Workload phù hợp | Batch đơn giản, thứ tự FIFO quan trọng | Batch có thể ước lượng burst | Hệ thống chia sẻ thời gian, tương tác |

Không nên đọc bảng như một bảng xếp hạng tuyệt đối. Kết quả phụ thuộc arrival time, CPU burst, I/O, quantum, chi phí chuyển ngữ cảnh, số CPU và cách tie-break.

## 9. Tác động của thời điểm đến

Ví dụ P1, P2, P3 ở trên giả định tất cả đến tại thời điểm 0. Nếu các tác vụ đến ở những thời điểm khác nhau, SJF chỉ được chọn trong số tác vụ hiện có trong ready queue.

Ví dụ:

| Tác vụ | Arrival time | CPU burst |
| --- | ---: | ---: |
| P1 | 0 | 7 |
| P2 | 2 | 4 |
| P3 | 4 | 1 |

Với SJF non-preemptive, tại thời điểm 0 chỉ P1 có mặt nên P1 chạy tới khi kết thúc burst tại 7. Khi đó P2 và P3 đã ready; SJF chọn P3 (1) trước P2 (4):

```text
0              7  8       12
|      P1      |P3|   P2   |
```

SJF non-preemptive không ngắt P1 tại thời điểm 2 hoặc 4 dù các tác vụ mới có burst ngắn hơn. Nếu muốn tác vụ mới có thể giành CPU ngay, cần biến thể preemptive SRTF.

## 10. Tie-breaking khi các tác vụ bằng nhau

Nếu hai tác vụ có cùng arrival time hoặc cùng CPU burst, chính sách cần một quy tắc phá hòa (tie-break). Một quy tắc đơn giản là dùng FCFS giữa các tác vụ có cùng độ dài. Hệ điều hành thực tế có thể dùng thứ tự trong hàng đợi, priority, CPU affinity hoặc quy tắc riêng.

Khi làm bài tập, phải ghi rõ tie-break. Nếu không, hai Gantt chart khác nhau có thể đều phù hợp với chính sách được nêu nhưng cho kết quả waiting/turnaround khác nhau.

## 11. CPU burst và I/O burst trong workload thực tế

Một tiến trình thường không dùng CPU liên tục cho tới khi kết thúc. Nó có thể:

1. Chạy CPU để tính toán hoặc chuẩn bị dữ liệu.
2. Gọi thao tác đọc tệp, gửi mạng hoặc chờ sự kiện.
3. Block trong lúc I/O được thực hiện.
4. Trở lại ready queue khi I/O hoàn tất.
5. Tiếp tục CPU burst tiếp theo.

Tiến trình **CPU-bound** thường có CPU burst dài và ít block vì I/O. Tiến trình **I/O-bound** thường có CPU burst ngắn, sau đó chờ thiết bị hoặc sự kiện. Một chính sách chỉ tối ưu CPU burst có thể ảnh hưởng tới khả năng phản hồi của tiến trình I/O-bound.

FCFS có thể tạo convoy effect khi tác vụ CPU-bound dài đứng trước nhiều tác vụ I/O-bound. SJF có xu hướng ưu tiên CPU burst ngắn nhưng cần dự đoán. RR cho mỗi tác vụ một lượt CPU, nhờ vậy các tác vụ tương tác thường có cơ hội chạy định kỳ.

## 12. Context switch và chi phí thực tế

Trong các bài toán Gantt chart cơ bản, context switch thường được giả định có thời gian bằng 0. Trong hệ thống thật, chuyển từ tác vụ này sang tác vụ khác cần lưu/khôi phục trạng thái và có thể làm giảm hiệu quả cache.

Với FCFS non-preemptive, số lần preemption thấp, nhưng một tác vụ dài có thể giữ CPU lâu. Với SJF non-preemptive, số lần chuyển giữa các tác vụ phụ thuộc số burst hoàn tất hoặc block. Với RR, quantum nhỏ thường làm tăng số lần preemption và context switch.

Nếu mỗi context switch tốn `c` đơn vị thời gian và quantum là `q`, phần thời gian hữu ích trong một chu kỳ đơn giản có thể xấp xỉ:

\[
\text{CPU efficiency} = \frac{q}{q+c}
\]

Biểu thức này chỉ minh họa overhead của một lần chuyển ngữ cảnh sau mỗi quantum; hệ thống thực tế còn có chi phí timer, cache/TLB, đồng bộ và các sự kiện khác. Khi `q` nhỏ hơn nhiều so với `c`, tỷ lệ thời gian dành cho công việc hữu ích giảm rõ rệt.

## 13. Chính sách nào phù hợp với tình huống nào?

**FCFS** phù hợp khi tính đơn giản và thứ tự đến là quan trọng, ví dụ một hàng đợi xử lý công việc batch không yêu cầu phản hồi nhanh. Nó không phù hợp khi một tác vụ dài có thể chặn nhiều tác vụ tương tác ngắn.

**SJF** hữu ích khi có thể ước lượng CPU burst và mục tiêu là giảm waiting time trung bình trong một nhóm công việc. Trong hệ thống thật, burst thay đổi và không thể biết trước chính xác; cần dùng dự đoán hoặc chính sách kết hợp. Phải cân nhắc starvation cho tác vụ dài.

**Round-robin** phù hợp với hệ thống chia sẻ thời gian, nơi người dùng mong đợi mỗi tác vụ được phản hồi định kỳ. Cần chọn quantum cân bằng giữa response time và overhead. RR cơ bản không thay thế chính sách deadline hoặc ưu tiên cho tác vụ thời gian thực.

## 14. Vì sao hệ điều hành hiện đại không chỉ dùng một trong ba chính sách?

Ba chính sách trên là mô hình nền tảng để hiểu các đánh đổi. Scheduler của hệ điều hành đa dụng thường phải xử lý nhiều CPU, nhiều lớp ưu tiên, tác vụ thời gian thực, affinity, NUMA, cgroup và yêu cầu tương tác. Vì vậy, nó có thể dùng cấu trúc dữ liệu và quy tắc phức tạp hơn nhiều.

Ví dụ, Linux dùng các lớp lập lịch. Các tác vụ thông thường được quản lý bởi scheduler công bằng (CFS trên các kernel truyền thống; các kernel mới có thể dùng EEVDF cho lớp fair scheduling), trong khi các chính sách real-time như `SCHED_FIFO` và `SCHED_RR` có quy tắc riêng. Tên `SCHED_RR` của Linux là chính sách round-robin trong lớp real-time và có priority; nó không đồng nhất với mô hình RR đơn giản trong mọi bài tập.

Do đó, FCFS, SJF và RR nên được xem là mô hình để phân tích nguyên lý, không phải mô tả đầy đủ scheduler mặc định của mọi hệ điều hành hiện đại.

## 15. Quy trình giải bài tập lập lịch

Khi nhận một bài toán FCFS, SJF hoặc RR, có thể làm theo các bước:

1. Liệt kê arrival time và CPU burst của từng tác vụ.
2. Ghi rõ chính sách là preemptive hay non-preemptive.
3. Nếu là RR, ghi time quantum và quy tắc đưa tác vụ hết quantum về cuối queue.
4. Nếu là SJF/SRTF, xác định có biết burst chính xác hay dùng burst dự đoán.
5. Tại mỗi thời điểm CPU rảnh hoặc có sự kiện preemption, chỉ xét các tác vụ đã ready.
6. Ghi Gantt chart với mốc thời gian rõ ràng.
7. Tính completion time, turnaround time, waiting time và response time.
8. Tính trung bình và kiểm tra lại tổng thời gian CPU đã cấp có bằng tổng burst hay không (nếu bỏ qua overhead và I/O).

### Kiểm tra kết quả

- Mỗi tác vụ phải nhận đủ tổng CPU burst.
- Không tác vụ nào chạy trước arrival time.
- Không có hai tác vụ cùng dùng một CPU tại cùng thời điểm.
- Với RR, một lát chạy không vượt quantum trừ khi tác vụ kết thúc hoặc block trước đó.
- Với SJF, mỗi lần chọn phải chọn burst ngắn nhất trong tập ready tại thời điểm chọn.
- Với SRTF, khi có tác vụ mới đến, so sánh thời gian còn lại và preempt nếu chính sách yêu cầu.
- Turnaround time phải bằng completion trừ arrival.
- Trong mô hình chỉ có một CPU burst, waiting time phải bằng turnaround trừ burst.

## 16. Tóm tắt các giả định cốt lõi

| Chính sách | Điều kiện cần để quyết định | Kiểu lập lịch cơ bản | Rủi ro/đánh đổi chính |
| --- | --- | --- | --- |
| FCFS | Thứ tự đến | Non-preemptive | Convoy effect và response time kém cho tác vụ ngắn |
| SJF | CPU burst kế tiếp đã biết hoặc được dự đoán | Non-preemptive | Dự đoán khó và starvation cho tác vụ dài |
| SRTF | Thời gian CPU còn lại đã biết hoặc dự đoán | Preemptive | Nhiều preemption, starvation và overhead |
| Round-robin | Time quantum và ready queue vòng | Preemptive | Quantum quá nhỏ gây overhead; quá lớn gần FCFS |

Các mô hình trên thường giả định một CPU, một mức ưu tiên, chi phí context switch bằng 0 và không xét I/O trong phần tính toán. Khi đề bài bổ sung arrival time, I/O, priority hoặc chi phí chuyển ngữ cảnh, cần cập nhật Gantt chart và công thức tương ứng.

## Ghi nhớ

- FCFS chọn theo thứ tự đến, đơn giản nhưng dễ tạo convoy effect khi tác vụ CPU-bound dài đứng trước tác vụ ngắn.
- SJF chọn CPU burst kế tiếp ngắn nhất trong ready queue; nó tối thiểu hóa waiting time trung bình trong mô hình batch lý tưởng với burst biết trước và các giả định đơn giản.
- SRTF là biến thể preemptive của SJF, chọn tác vụ có thời gian CPU còn lại ngắn nhất.
- Round-robin chia CPU thành time quantum và đưa tác vụ chưa hoàn tất về cuối ready queue sau khi quantum hết.
- Quantum quá lớn khiến RR gần FCFS; quantum quá nhỏ làm tăng context switch và overhead.
- Arrival time quyết định tác vụ nào đang ready; SJF không thể chọn tác vụ chưa đến.
- Waiting time, turnaround time và response time là ba đại lượng khác nhau; phải dùng đúng mốc thời gian khi tính.
- Starvation, fairness và chi phí context switch là các yếu tố cần cân nhắc bên cạnh waiting time trung bình.
- Scheduler hiện đại thường kết hợp nhiều lớp/chính sách; FCFS, SJF và RR là mô hình nền tảng để hiểu các đánh đổi.
