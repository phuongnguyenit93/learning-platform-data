# Công bằng, độ phản hồi, thông lượng và thời gian chờ

Một máy tính có thể chạy hàng chục tiến trình và hàng trăm luồng, trong khi mỗi lõi CPU chỉ thực thi một luồng tại một thời điểm. Hệ điều hành phải quyết định luồng nào được chạy tiếp, luồng nào chờ và khi nào cần chuyển CPU sang luồng khác. Cách lập lịch ảnh hưởng trực tiếp đến cảm giác nhanh hay chậm của ứng dụng, số công việc hoàn tất trong một giây và việc một tiến trình có bị chờ quá lâu hay không.

Không có một thuật toán lập lịch tối ưu cho mọi mục tiêu. Một thuật toán có thể giảm thời gian chờ trung bình nhưng khiến một công việc dài bị trì hoãn; thuật toán chia CPU công bằng có thể tăng số lần chuyển ngữ cảnh; thuật toán ưu tiên tác vụ tương tác có thể làm giảm thông lượng của công việc nền. Muốn đánh giá bộ lập lịch, cần hiểu rõ các chỉ số và đánh đổi:

- **Công bằng (fairness):** các tiến trình hoặc nhóm được chia tài nguyên theo quyền lợi đã định.
- **Độ phản hồi (response time):** thời gian từ lúc công việc sẵn sàng đến khi được CPU phục vụ lần đầu.
- **Thông lượng (throughput):** số công việc hoàn tất trong một đơn vị thời gian.
- **Thời gian chờ (waiting time):** tổng thời gian công việc nằm trong hàng đợi sẵn sàng chờ CPU.
- **Thời gian hoàn tất (turnaround time):** thời gian từ lúc công việc đến hệ thống đến khi hoàn tất.

Các chỉ số này mô tả những khía cạnh khác nhau. Một hệ thống tương tác thường quan tâm response time và độ trễ đuôi; một hệ thống xử lý hàng loạt thường quan tâm throughput và turnaround; hệ thống đa người dùng cần fairness để tránh một người hoặc một nhóm chiếm CPU quá mức.

## 1. Bộ lập lịch đang quyết định điều gì?

Khi một tiến trình hoặc luồng cần CPU, nó có thể ở trạng thái **ready**. Bộ lập lịch ngắn hạn chọn một thực thể trong hàng đợi ready để chạy trên một lõi CPU. Khi đang chạy, luồng có thể:

- Hoàn tất hoặc tự kết thúc.
- Bị chặn để chờ I/O, khóa hoặc một sự kiện.
- Bị ngắt bởi bộ lập lịch để nhường CPU.
- Tiếp tục chạy nếu chưa cần nhường và chưa có sự kiện ưu tiên cao hơn.

~~~mermaid
stateDiagram-v2
    [*] --> READY: được tạo / hết chặn
    READY --> RUNNING: được cấp CPU
    RUNNING --> READY: bị preempt / hết quantum
    RUNNING --> BLOCKED: chờ I/O hoặc sự kiện
    BLOCKED --> READY: sự kiện hoàn tất
    RUNNING --> TERMINATED: kết thúc
    TERMINATED --> [*]
~~~

**Ready queue** chứa các luồng có thể chạy ngay nhưng đang chờ CPU. **Blocked queue** hoặc hàng đợi sự kiện chứa các luồng chưa thể chạy vì đang chờ I/O, khóa hoặc điều kiện khác. Hai loại thời gian chờ này không giống nhau.

### Preemptive và non-preemptive

- **Non-preemptive scheduling:** khi đã được cấp CPU, luồng tiếp tục chạy cho đến khi tự nhường, bị chặn hoặc kết thúc. Bộ lập lịch không chủ động thu hồi CPU chỉ vì một luồng khác vừa đến.
- **Preemptive scheduling:** hệ điều hành có thể tạm dừng luồng đang chạy và chuyển CPU cho luồng khác, chẳng hạn khi hết time quantum hoặc có luồng ưu tiên cao hơn.

Preemption giúp cải thiện khả năng phản hồi và chia CPU giữa nhiều công việc. Nó cũng làm tăng nhu cầu đồng bộ, số lần chuyển ngữ cảnh và độ phức tạp khi xử lý dữ liệu dùng chung.

## 2. Các mốc thời gian của một công việc

Để tính các chỉ số, xét một tiến trình hoặc luồng có:

- \(A\): thời điểm đến (arrival time), khi công việc gia nhập hệ thống hoặc hàng đợi ready.
- \(S\): thời điểm được CPU chạy lần đầu.
- \(C\): thời điểm hoàn tất.
- \(B\): tổng thời gian CPU cần dùng (CPU service time), tức tổng các CPU burst.
- \(W\): tổng thời gian chờ trong ready queue.
- \(R\): response time.
- \(T\): turnaround time.

~~~text
arrival A        first run S                  completion C
    |                 |                              |
    v                 v                              v
----+---- ready wait--+------ CPU / I/O / ready -----+---->
    <---------------- response ---------------->
    <---------------- turnaround -------------------->
~~~

### Response time – thời gian phản hồi

Trong ngữ cảnh lập lịch CPU, response time thường được tính từ lúc công việc đến hệ thống đến lần đầu được cấp CPU:

\[
R = S - A
\]

Chỉ số này đo công việc phải chờ bao lâu trước khi bắt đầu được phục vụ. Với ứng dụng tương tác, thời điểm bắt đầu chạy sớm thường giúp ứng dụng phản hồi nhanh hơn, dù công việc chưa hoàn tất.

Trong đo lường dịch vụ, “response time” đôi khi được dùng để chỉ thời gian từ lúc nhận request đến khi gửi response. Khi nói về lập lịch CPU trong bài này, ta dùng định nghĩa đến lần cấp CPU đầu tiên. Cần xác định rõ điểm bắt đầu và kết thúc trước khi so sánh số liệu.

### Turnaround time – thời gian hoàn tất

Turnaround time là thời gian từ lúc công việc đến hệ thống đến khi hoàn tất:

\[
T = C - A
\]

Chỉ số này bao gồm thời gian chờ CPU, thời gian thực thi CPU và thời gian blocked để chờ I/O hoặc sự kiện. Với công việc hàng loạt, turnaround cho biết người dùng phải đợi bao lâu để nhận kết quả cuối.

### Waiting time – thời gian chờ CPU

Waiting time là tổng thời gian công việc nằm trong ready queue, chờ được cấp CPU. Nếu một tiến trình có nhiều CPU burst xen kẽ với I/O, cần cộng tất cả các khoảng thời gian chờ ready queue:

\[
W = \sum_k \text{ready-wait interval}_k
\]

Với mô hình đơn giản chỉ có một CPU burst, không có I/O và không tính overhead:

\[
W = T - B
\]

Không được lấy turnaround trừ CPU burst để tính waiting time cho mọi tiến trình có I/O. Thời gian blocked do I/O không phải thời gian chờ CPU trong ready queue.

### Throughput – thông lượng

Throughput là số công việc hoàn tất trong một khoảng thời gian:

\[
\text{Throughput} =
\frac{\text{số công việc hoàn tất}}{\text{thời gian quan sát}}
\]

Ví dụ, nếu hệ thống hoàn tất 240 tác vụ trong 60 giây thì throughput trung bình là 4 tác vụ/giây. Cần ghi rõ loại công việc, khoảng đo và điều kiện tải; throughput của các request có chi phí rất khác nhau không thể so sánh chỉ bằng số lượng mà không xem xét kích thước công việc.

### CPU utilization – mức sử dụng CPU

CPU utilization là tỷ lệ thời gian CPU bận thực thi công việc hoặc xử lý tác vụ hệ thống theo cách đo đã chọn:

\[
\text{CPU utilization} =
\frac{\text{thời gian CPU bận}}{\text{tổng thời gian quan sát}}
\times 100\%
\]

Utilization cao không tự động đồng nghĩa hệ thống hiệu quả. CPU có thể bận vì làm công việc hữu ích, nhưng cũng có thể tiêu tốn nhiều thời gian cho context switch, spin loop hoặc xử lý quá tải. Ngược lại, utilization thấp có thể là bình thường nếu workload thường xuyên chờ I/O.

Với máy nhiều lõi, cần ghi rõ utilization theo từng lõi hay toàn máy. Nếu tính toàn máy, mẫu số phải là tổng năng lực của tất cả lõi trong khoảng đo; không lấy tổng thời gian bận của nhiều lõi chia cho thời gian thực rồi gọi đó là phần trăm trên một lõi.

## 3. Phân biệt các chỉ số qua một ví dụ

Giả sử một CPU có ba tiến trình cùng đến tại thời điểm 0. Mỗi tiến trình chỉ có một CPU burst và không có I/O:

| Tiến trình | Arrival time | CPU burst |
|---|---:|---:|
| P1 | 0 | 6 |
| P2 | 0 | 2 |
| P3 | 0 | 4 |

Nếu chạy theo FCFS với thứ tự P1, P2, P3:

~~~text
Thời gian: 0       6   8       12
           |-- P1 --| P2 |-- P3 --|
~~~

| Tiến trình | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 0 | 6 | 0 | 6 | 0 |
| P2 | 6 | 8 | 6 | 8 | 6 |
| P3 | 8 | 12 | 8 | 12 | 8 |
| Trung bình | — | — | 4,67 | 8,67 | 4,67 |

Vì tất cả cùng đến lúc 0 và không có I/O, response time bằng waiting time. Turnaround time lớn hơn hoặc bằng thời gian CPU cần dùng vì nó còn chứa thời gian chờ.

Nếu đổi thứ tự thành P2, P3, P1:

~~~text
Thời gian: 0   2       6           12
           | P2 |-- P3 --|--- P1 ---|
~~~

Thứ tự này làm waiting time trung bình giảm xuống:

| Tiến trình | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 6 | 12 | 6 | 12 | 6 |
| P2 | 0 | 2 | 0 | 2 | 0 |
| P3 | 2 | 6 | 2 | 6 | 2 |
| Trung bình | — | — | 2,67 | 6,67 | 2,67 |

CPU vẫn bận liên tục từ 0 đến 12, nên throughput của cả hai lịch là 3/12 = 0,25 tiến trình trên mỗi đơn vị thời gian và utilization của một lõi là 100% (bỏ qua overhead). Tuy vậy, thời gian chờ và turnaround trung bình khác nhau đáng kể. Đây là lý do phải đo đúng mục tiêu thay vì chỉ nhìn CPU utilization.

## 4. Fairness – công bằng trong phân chia CPU

Fairness mô tả mức độ công bằng khi phân phối CPU giữa các tiến trình, luồng, người dùng hoặc nhóm. Công bằng không nhất thiết có nghĩa mọi tiến trình nhận số mili giây CPU bằng nhau.

Ví dụ:

- Hai tiến trình có cùng trọng số và luôn runnable có thể được chia CPU gần bằng nhau trong một cửa sổ đủ dài.
- Một tiến trình thuộc nhóm được cấp trọng số gấp đôi nhóm khác có thể được nhận khoảng gấp đôi CPU khi cả hai nhóm luôn có nhu cầu.
- Tiến trình đang blocked chờ đĩa không cần được cấp CPU như tiến trình đang runnable.
- Một công việc có deadline cứng có thể được ưu tiên theo yêu cầu thời gian thực thay vì chia đều CPU.

Vì vậy, fairness phải được đánh giá theo **quyền lợi (entitlement)** và **nhu cầu runnable**, không chỉ bằng tổng CPU time thô.

### Công bằng theo thời gian

Giả sử hai nhóm A và B có trọng số bằng nhau, cả hai luôn có công việc runnable. Trong một khoảng đo dài, nếu A nhận 80% CPU còn B chỉ nhận 20%, lịch có thể không công bằng theo chính sách chia đều.

Tuy nhiên, nếu A chỉ có nhu cầu runnable trong 20% thời gian và B runnable liên tục, chia CPU theo tổng thời gian không thể phản ánh fairness đúng. Cần đo khi nhóm thực sự có nhu cầu và chuẩn hóa theo trọng số.

### Công bằng theo trọng số

Với các nhóm có trọng số \(w_i\), phần CPU mục tiêu khi tất cả nhóm đều runnable có thể được mô hình hóa:

\[
\text{share}_i =
\frac{w_i}{\sum_j w_j}
\]

Ví dụ, nhóm A có trọng số 2 và nhóm B có trọng số 1. Khi cả hai luôn runnable và không có ràng buộc khác, mục tiêu dài hạn là A nhận khoảng hai phần ba CPU, B nhận một phần ba.

Trọng số biểu diễn quyền lợi tương đối; nó không đảm bảo từng khoảng thời gian rất ngắn sẽ chia chính xác theo tỷ lệ. Bộ lập lịch cần cân bằng giữa độ hạt của quantum, chi phí chuyển ngữ cảnh và độ công bằng theo thời gian.

### Jain's fairness index

Một thước đo thường dùng để mô tả độ cân bằng giữa các phần tài nguyên là Jain's fairness index:

\[
J(x_1,\ldots,x_n) =
\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Trong đó \(x_i\) là phần tài nguyên đã chuẩn hóa mà thực thể i nhận được trong cùng một khoảng đo. Giá trị nằm trong khoảng \(1/n\) đến 1; 1 biểu thị các giá trị bằng nhau.

Ví dụ, hai nhóm nhận phần CPU 50 và 50 có chỉ số 1. Nếu nhận 90 và 10 thì chỉ số thấp hơn. Với nhóm có trọng số khác nhau, nên chuẩn hóa theo quyền lợi trước khi tính; nếu không, một chính sách phân chia có trọng số đúng có thể bị đánh giá nhầm là thiếu công bằng.

Jain's index không thay thế mọi đánh giá fairness. Nó không cho biết một tiến trình đã bị bỏ đói bao lâu, không phản ánh deadline và có thể che khuất độ trễ của từng request. Cần kết hợp với waiting time, response time và thời gian chờ lâu nhất.

## 5. Starvation – bỏ đói tiến trình

Starvation xảy ra khi một tiến trình liên tục không nhận được tài nguyên cần thiết dù vẫn có nhu cầu. Trong lập lịch CPU, một tiến trình có thể ở ready queue rất lâu vì các tiến trình khác luôn được chọn trước.

Ví dụ, bộ lập lịch ưu tiên tuyệt đối cho tác vụ độ ưu tiên cao. Nếu luôn có tác vụ ưu tiên cao mới đến, tác vụ ưu tiên thấp có thể không bao giờ được chạy.

~~~mermaid
flowchart TD
    A["P_low chờ trong ready queue"] --> B{"Có tác vụ ưu tiên cao?"}
    B -->|Có| C["Chọn tác vụ ưu tiên cao"]
    C --> D["P_low tiếp tục chờ"]
    D --> B
    B -->|Không| E["P_low được cấp CPU"]
~~~

Starvation khác với việc một tiến trình chờ lâu nhưng cuối cùng vẫn được chạy. Để đánh giá, cần xem thời gian chờ cực đại, phân vị cao như p95/p99 và số tiến trình vượt ngưỡng chờ.

### Aging – tăng ưu tiên theo thời gian chờ

Aging là kỹ thuật tăng dần độ ưu tiên của tiến trình khi nó chờ lâu. Một tiến trình ban đầu có ưu tiên thấp sẽ dần được nâng lên để cuối cùng có cơ hội chạy.

Aging giảm nguy cơ starvation nhưng cần chọn tốc độ tăng phù hợp. Nếu tăng quá nhanh, tiến trình có thể giành ưu tiên quá sớm; nếu tăng quá chậm, tác dụng chống bỏ đói không đủ.

### Fairness và starvation không hoàn toàn giống nhau

Một lịch có thể công bằng trung bình nhưng vẫn có một tiến trình bị chờ lâu trong một khoảng ngắn. Ngược lại, mọi tiến trình có thể cuối cùng đều được chạy nhưng một nhóm vẫn nhận ít CPU hơn entitlement trong thời gian dài.

Do đó:

- Fairness xem xét phân phối tài nguyên giữa các thực thể.
- Starvation xem xét một thực thể có bị trì hoãn vô hạn hoặc quá lâu hay không.
- Bounded waiting đặt giới hạn thời gian hoặc số lượt mà một thực thể phải chờ theo mô hình cụ thể.

## 6. FCFS – First Come, First Served

FCFS chọn tiến trình theo thứ tự đến hàng đợi ready. Tiến trình đến trước được chạy trước. Cách triển khai cơ bản là non-preemptive.

### Ví dụ

Với P1=6, P2=2, P3=4 và cùng đến lúc 0, FCFS chạy:

~~~text
0       6   8       12
|-- P1 --| P2 |-- P3 --|
~~~

Waiting time lần lượt là 0, 6 và 8; trung bình 4,67 đơn vị thời gian.

### Ưu điểm

- Dễ triển khai và dễ giải thích.
- Công việc đến trước không bị công việc đến sau vượt qua.
- Chi phí lập lịch thấp.
- Phù hợp với một số workload batch đơn giản.

### Hạn chế: convoy effect

Một tiến trình dài ở đầu hàng đợi có thể khiến nhiều tiến trình ngắn phải chờ phía sau. Hiện tượng này gọi là **convoy effect**.

Ví dụ, một công việc CPU-bound cần 100 ms đứng trước nhiều công việc I/O-bound chỉ cần 2 ms CPU. Các công việc ngắn có thể bị chậm dù chúng chỉ cần rất ít CPU.

FCFS không bảo đảm response time thấp cho tác vụ tương tác và có thể làm thiết bị I/O hoạt động kém hiệu quả nếu các công việc ngắn phải chờ lâu.

## 7. SJF – Shortest Job First

SJF chọn tiến trình có CPU burst kế tiếp ngắn nhất. Phiên bản cơ bản là non-preemptive: khi đã chọn một tiến trình, nó chạy hết CPU burst hoặc tự nhường CPU.

Với ví dụ trước, SJF chọn P2=2, sau đó P3=4, cuối cùng P1=6:

~~~text
0   2       6           12
| P2 |-- P3 --|--- P1 ---|
~~~

Waiting time trung bình là:

\[
\frac{0+2+6}{3} = 2.67
\]

Trong trường hợp tất cả công việc đã đến, chỉ có một CPU burst mỗi công việc và biết chính xác độ dài burst, SJF cho waiting time trung bình nhỏ nhất trong các lịch không ngắt. Điều kiện này rất quan trọng: hệ điều hành thường không biết trước chính xác CPU burst tương lai.

### Dự đoán CPU burst

Hệ điều hành có thể ước lượng burst tiếp theo từ lịch sử. Một cách khái niệm là exponential averaging:

\[
\tau_{n+1} = \alpha t_n + (1-\alpha)\tau_n
\]

Trong đó:

- \(\tau_{n+1}\) là ước lượng cho burst tiếp theo.
- \(t_n\) là độ dài burst vừa quan sát.
- \(\tau_n\) là ước lượng trước đó.
- \(0 \leq \alpha \leq 1\) quyết định mức ảnh hưởng của quan sát mới.

Giá trị \(\alpha\) lớn phản ứng nhanh với burst gần nhất; giá trị nhỏ giữ ảnh hưởng của lịch sử lâu hơn.

### Hạn chế

- Khó biết chính xác burst tương lai.
- Công việc dài có thể bị trì hoãn nếu liên tục có công việc ngắn đến.
- Tối ưu waiting time trung bình không có nghĩa tối ưu fairness hoặc response time cho mọi công việc.

## 8. SRTF – Shortest Remaining Time First

SRTF là phiên bản preemptive của SJF. Bộ lập lịch luôn ưu tiên tiến trình có thời gian CPU còn lại ngắn nhất. Nếu một tiến trình mới đến với thời gian còn lại nhỏ hơn tiến trình đang chạy, CPU có thể bị thu hồi.

Ví dụ:

- P1 đến lúc 0, cần 10 đơn vị CPU.
- P2 đến lúc 1, cần 1 đơn vị CPU.

Với FCFS:

~~~text
0                   10  11
|------- P1 --------| P2 |
~~~

P2 có response time bằng 9 vì phải đợi từ lúc đến t=1 đến lúc được chạy t=10.

Với SRTF:

~~~text
0   1   2                   11
|P1|P2|-------- P1 ---------|
~~~

Khi P2 đến ở t=1, P1 còn 9 đơn vị; P2 chỉ cần 1 đơn vị nên được chạy trước. P2 có response time bằng 0. P1 bị ngắt và phải chờ thêm 1 đơn vị trước khi tiếp tục.

### Ưu điểm và hạn chế

- Có thể giảm waiting time và turnaround cho nhiều workload có burst ngắn.
- Tác vụ ngắn đến sau có thể được phục vụ nhanh.
- Cần ước lượng thời gian còn lại.
- Có thể gây starvation cho công việc dài nếu liên tục có công việc ngắn đến.
- Preemption và quyết định lập lịch thường xuyên làm tăng overhead.

SRTF phù hợp hơn khi hệ thống biết hoặc ước lượng được thời gian còn lại đủ tốt. Với workload thực tế có burst biến động, ước lượng sai có thể làm lịch kém hiệu quả.

## 9. Priority scheduling

Priority scheduling chọn tiến trình theo mức ưu tiên. Ưu tiên có thể được gán tĩnh hoặc thay đổi động dựa trên thời gian chờ, loại công việc, deadline hoặc chính sách hệ thống.

Có thể triển khai:

- **Non-preemptive:** tiến trình mới có ưu tiên cao hơn vẫn phải đợi tiến trình đang chạy nhường CPU.
- **Preemptive:** tiến trình ưu tiên cao hơn có thể ngắt tiến trình đang chạy.

Quy ước số ưu tiên lớn hay nhỏ là ưu tiên cao phụ thuộc hệ điều hành; cần đọc đúng quy ước trước khi diễn giải số liệu.

### Ưu điểm

- Cho phép hệ thống đáp ứng chính sách ưu tiên.
- Có thể dành CPU cho tác vụ quan trọng hoặc tương tác.
- Linh hoạt khi kết hợp với aging hoặc quota.

### Hạn chế: starvation và priority inversion

Tiến trình ưu tiên thấp có thể bị bỏ đói nếu tiến trình ưu tiên cao luôn sẵn sàng.

**Priority inversion** xảy ra khi một tác vụ ưu tiên cao phải chờ tài nguyên đang được giữ bởi tác vụ ưu tiên thấp, trong khi tác vụ ưu tiên trung bình liên tục chiếm CPU khiến tác vụ thấp không chạy để giải phóng tài nguyên.

Một cách xử lý là **priority inheritance**: tạm thời nâng ưu tiên của tác vụ đang giữ khóa lên mức cần thiết để nó có thể chạy và giải phóng khóa. Sau khi nhả khóa, ưu tiên được khôi phục theo chính sách.

Priority inheritance giảm một dạng priority inversion nhưng không thay thế thiết kế khóa tốt, timeout hoặc phân tích deadline.

## 10. Round Robin – chia lát thời gian

Round Robin (RR) là thuật toán preemptive thường dùng cho hệ thống chia sẻ thời gian. Mỗi tiến trình runnable được cấp CPU trong tối đa một **time quantum** \(q\). Nếu chưa hoàn tất hoặc chưa bị chặn khi quantum hết, tiến trình được đưa về cuối ready queue.

Ví dụ với P1=6, P2=2, P3=4 và quantum \(q=2\):

~~~text
0   2   4   6   8   10  12
|P1 |P2 |P3 |P1 |P3 |P1 |
~~~

Kết quả:

| Tiến trình | First start | Completion | Response | Turnaround | Waiting |
|---|---:|---:|---:|---:|---:|
| P1 | 0 | 12 | 0 | 12 | 6 |
| P2 | 2 | 4 | 2 | 4 | 2 |
| P3 | 4 | 10 | 4 | 10 | 6 |
| Trung bình | — | — | 2,00 | 8,67 | 4,67 |

Ở ví dụ này, tất cả tiến trình cùng đến lúc 0, chỉ có một CPU burst và không tính overhead. RR làm response time trung bình thấp hơn FCFS, nhưng turnaround trung bình không thấp hơn SJF.

### Chọn quantum

- Quantum quá lớn: RR gần giống FCFS; tác vụ ngắn đến sau có thể phải đợi lâu.
- Quantum quá nhỏ: nhiều lần preemption và context switch, làm tăng overhead.
- Quantum phù hợp: cân bằng độ phản hồi với chi phí chuyển ngữ cảnh.

Nếu context switch mất thời gian đáng kể so với quantum, một phần lớn năng lực CPU bị dùng cho quản lý thay vì công việc hữu ích.

RR thường tạo bounded waiting trong một ready queue hữu hạn với giả định các tiến trình tiếp tục runnable và mỗi lượt chạy có giới hạn. Điều đó không có nghĩa mọi tiến trình hoàn tất trong thời gian giống nhau; burst dài vẫn cần nhiều vòng.

## 11. Multilevel Queue và Multilevel Feedback Queue

### Multilevel Queue (MLQ)

MLQ chia ready queue thành nhiều hàng theo loại hoặc lớp công việc, ví dụ:

- Tác vụ hệ thống.
- Tác vụ tương tác.
- Tác vụ batch.
- Tác vụ nền có ưu tiên thấp.

Mỗi hàng có thể dùng một thuật toán riêng. Bộ lập lịch cấp cao hơn quyết định phân chia CPU giữa các hàng, chẳng hạn ưu tiên tuyệt đối hoặc chia theo tỷ lệ.

Hạn chế của MLQ là tiến trình thường được gán cố định vào một hàng. Nếu chính sách ưu tiên giữa các hàng không hợp lý, hàng ưu tiên thấp có thể bị starvation.

### Multilevel Feedback Queue (MLFQ)

MLFQ cho phép tiến trình di chuyển giữa các hàng dựa trên hành vi quan sát được:

- Tiến trình dùng hết quantum nhiều lần có thể bị chuyển xuống hàng ưu tiên thấp hơn.
- Tiến trình thường xuyên nhường CPU để chờ I/O có thể giữ hoặc nhận mức ưu tiên cao hơn để cải thiện response time.
- Một cơ chế priority boost định kỳ có thể đưa tiến trình chờ lâu lên hàng cao hơn.

~~~mermaid
flowchart TD
    A["Q0: ưu tiên cao, quantum ngắn"] -->|Dùng hết quantum| B["Q1: ưu tiên trung bình"]
    B -->|Tiếp tục dùng hết quantum| C["Q2: ưu tiên thấp, quantum dài"]
    A -->|Chờ I/O / nhường CPU| A
    B -->|Chờ I/O / nhường CPU| B
    C -->|Chờ I/O / nhường CPU| C
    C -->|Priority boost định kỳ| A
~~~

MLFQ cố gắng thích nghi mà không cần biết trước công việc là interactive hay CPU-bound. Nó dùng lịch sử gần đây để suy đoán loại hành vi.

### Trade-off của MLFQ

- Nhiều hàng và quy tắc di chuyển làm chính sách phức tạp.
- Công việc có thể cố tình nhường CPU trước khi hết quantum để tránh bị hạ ưu tiên; hệ điều hành cần thiết kế chính sách chống hành vi này nếu có nguy cơ.
- Priority boost giúp giảm starvation nhưng có thể làm giảm ưu tiên tương đối của tác vụ khác.
- Tham số quantum, số hàng và ngưỡng di chuyển cần được điều chỉnh theo workload.

## 12. Fair-share scheduling và lập lịch theo nhóm

Nếu chỉ chia CPU công bằng giữa từng thread, một người dùng có thể tạo hàng trăm thread để chiếm phần CPU lớn hơn người dùng chỉ tạo một thread. Vì vậy, nhiều hệ thống cần chia tài nguyên theo **nhóm**, chẳng hạn user, process group, container hoặc cgroup.

Ví dụ:

- Nhóm A có 100 thread.
- Nhóm B có 1 thread.
- Nếu chia đều theo thread, A có thể nhận gần như toàn bộ CPU.
- Nếu chia theo nhóm với trọng số bằng nhau, A và B nhận phần CPU tương đương khi cả hai nhóm đều có nhu cầu.

Fair-share scheduling phân bổ theo entitlement của nhóm, sau đó mới chia phần trong nhóm cho các tiến trình hoặc luồng.

### Trọng số và quota

Trọng số thường điều chỉnh tỷ lệ tương đối khi nhiều nhóm cùng tranh CPU. Quota đặt giới hạn tổng CPU mà nhóm được phép dùng trong một khoảng thời gian. Hai khái niệm khác nhau:

- **Weight:** chia phần tương đối khi có tranh chấp.
- **Quota/cap:** giới hạn mức sử dụng tối đa trong cửa sổ đo.

Một nhóm có weight cao vẫn có thể bị giới hạn bởi quota. Ngược lại, nhóm có quota cao không nhất thiết nhận CPU nếu không có nhu cầu runnable.

### Fair scheduling trong Linux

Linux có các cơ chế lập lịch khác nhau cho các lớp công việc. Cơ chế fair scheduling truyền thống của CFS dùng khái niệm virtual runtime để theo dõi mức CPU tương đối mà task đã nhận, có điều chỉnh theo trọng số. Các phiên bản kernel hiện đại tiếp tục phát triển chính sách lập lịch, vì vậy không nên xem một chi tiết triển khai của CFS là quy tắc bất biến cho mọi phiên bản Linux.

Điểm cần nắm ở mức hệ thống là bộ lập lịch fair cố gắng cân bằng phần CPU nhận được theo trọng số và thời gian runnable, thay vì chỉ chạy theo thứ tự đến hoặc ưu tiên cố định.

## 13. Lập lịch thời gian thực

Các hệ thống thời gian thực quan tâm đến việc hoàn thành công việc trước deadline. Mục tiêu không chỉ là trung bình nhanh hoặc chia CPU công bằng.

Một số khái niệm:

- **Deadline:** thời điểm muộn nhất mà công việc cần hoàn tất.
- **Period:** khoảng thời gian giữa các lần phát sinh công việc định kỳ.
- **Worst-case execution time (WCET):** cận trên thời gian thực thi CPU trong giả định phân tích.
- **Deadline miss:** công việc hoàn tất sau deadline hoặc không hoàn tất đúng hạn.

Earliest Deadline First (EDF) ưu tiên công việc có deadline gần nhất trong các công việc sẵn sàng. Rate Monotonic (RM) thường gán ưu tiên cao hơn cho tác vụ có chu kỳ ngắn hơn trong mô hình tác vụ định kỳ phù hợp.

EDF và RM được phân tích dưới các giả định về deadline, period, thời gian thực thi và chi phí chuyển ngữ cảnh. Không thể chỉ chọn EDF rồi kết luận hệ thống chắc chắn đáp ứng mọi deadline.

Với hệ thống hard real-time, một lần deadline miss có thể gây hậu quả nghiêm trọng. Với soft real-time, một số deadline miss có thể chấp nhận nhưng cần giới hạn tỷ lệ và độ trễ. Fairness vẫn có thể quan trọng, nhưng phải cân bằng với yêu cầu thời gian thực.

## 14. Tác động của I/O và loại workload

Tiến trình CPU-bound thường có CPU burst dài; tiến trình I/O-bound thường chạy CPU ngắn rồi chờ thiết bị hoặc mạng. Một workload thực tế thường trộn cả hai.

### CPU-bound

- Có nhiều thời gian runnable.
- Thường dùng hết quantum nếu bộ lập lịch cấp đủ.
- Nhạy với throughput, CPU utilization và tỷ lệ CPU share.
- Có thể làm tác vụ tương tác chờ nếu chính sách không preempt hợp lý.

### I/O-bound

- Thường chạy một đoạn CPU ngắn rồi chuyển sang blocked.
- Có thể cần response time thấp để xử lý sự kiện và khởi tạo I/O.
- Khi I/O hoàn tất, tiến trình quay lại ready queue.
- Không nên bị nhầm thời gian blocked với waiting time trong ready queue.

Một bộ lập lịch có thể ưu tiên tương đối tác vụ tương tác hoặc I/O-bound để hệ thống có cảm giác phản hồi nhanh. Nhưng nếu nâng ưu tiên quá mức, CPU-bound hoặc batch job có thể bị trì hoãn.

## 15. Context switch và chi phí lập lịch

Khi chuyển CPU từ luồng này sang luồng khác, hệ điều hành cần lưu trạng thái thực thi của luồng cũ và khôi phục trạng thái của luồng mới. Quá trình này gọi là **context switch**.

Thông tin có thể bao gồm:

- Program counter và register.
- Stack pointer.
- Trạng thái quản lý luồng và scheduler.
- Thông tin memory mapping hoặc trạng thái cần thiết tùy kiến trúc.
- Trạng thái FPU/vector nếu cần.

Context switch không làm công việc ứng dụng tiến triển trực tiếp. Nó cần thiết để chia CPU, nhưng có chi phí về thời gian, cache locality và đôi khi TLB.

### Quantum và overhead

Giả sử mỗi lần chuyển ngữ cảnh mất \(c\) đơn vị thời gian và quantum là \(q\). Trong mô hình đơn giản, tỷ lệ thời gian dành cho context switch khi mỗi quantum đều phải chuyển có thể xấp xỉ:

\[
\text{overhead fraction} = \frac{c}{q+c}
\]

Đây là mô hình minh họa, không phải công thức đo chính xác cho mọi hệ điều hành. Trong thực tế, tiến trình có thể kết thúc hoặc bị chặn trước khi quantum hết; chi phí còn phụ thuộc cache, kiến trúc và đường đi kernel.

Quantum càng nhỏ thường cải thiện cơ hội được chạy sớm nhưng tăng số lần chuyển. Quantum càng lớn giảm overhead nhưng làm tác vụ khác chờ lâu hơn.

### Cache locality

Một luồng vừa chạy có thể để lại dữ liệu nóng trong cache CPU. Nếu bộ lập lịch chuyển sang luồng khác hoặc di chuyển luồng sang lõi khác, cache có thể không còn phù hợp. Chi phí cache miss và TLB miss làm thời gian thực thi tăng, dù thời gian context switch trực tiếp không đổi.

## 16. Lập lịch trên hệ thống đa lõi

Trên máy nhiều lõi, nhiều luồng có thể chạy đồng thời. Bộ lập lịch cần phân phối công việc giữa các CPU, đồng thời cân bằng tải và duy trì locality.

### Per-CPU run queue

Một số hệ thống duy trì hàng đợi runnable riêng cho từng CPU. Điều này giảm tranh chấp trên một hàng đợi toàn cục, nhưng có thể tạo mất cân bằng nếu một CPU có nhiều việc còn CPU khác rảnh.

Load balancing có thể di chuyển task giữa các CPU. Việc di chuyển giúp tận dụng lõi rảnh nhưng có thể làm mất cache locality.

### CPU affinity

CPU affinity cho phép giới hạn một luồng hoặc tiến trình chạy trên một tập CPU. Affinity có thể cải thiện cache locality và hỗ trợ ràng buộc phần cứng, nhưng nếu đặt quá chặt có thể khiến một lõi quá tải trong khi lõi khác rảnh.

### Fairness đa lõi

Chia CPU công bằng trên toàn máy phức tạp hơn chia thời gian trên một lõi. Cần tính đến:

- Tổng CPU time trên tất cả lõi.
- Số luồng runnable của từng nhóm.
- Trọng số và quota.
- CPU affinity và NUMA locality.
- Thời gian task bị migrate.
- Tài nguyên dùng chung như cache và memory bandwidth.

Một nhóm có thể nhận đủ CPU time nhưng vẫn chạy chậm do tranh chấp memory bandwidth hoặc cache. Fairness về CPU không bảo đảm fairness về mọi tài nguyên hệ thống.

## 17. Đo lường và diễn giải hiệu năng lập lịch

Khi đánh giá scheduler, cần đo nhiều chỉ số trong cùng điều kiện workload.

| Chỉ số | Câu hỏi trả lời | Lưu ý |
|---|---|---|
| Average waiting time | Trung bình công việc chờ CPU bao lâu? | Có thể che khuất tiến trình bị chờ rất lâu. |
| p95/p99 response time | 95%/99% công việc bắt đầu được phục vụ trong bao lâu? | Phản ánh độ trễ đuôi tốt hơn chỉ số trung bình. |
| Average turnaround | Công việc hoàn tất trung bình sau bao lâu? | Bao gồm cả thời gian blocked. |
| Throughput | Có bao nhiêu công việc hoàn tất mỗi giây? | Phải so sánh cùng loại công việc và cùng mức tải. |
| CPU utilization | CPU bận bao nhiêu phần trăm? | Không phân biệt hoàn toàn công việc hữu ích và overhead. |
| Context switches/sec | Có bao nhiêu lần chuyển ngữ cảnh? | Tăng cao có thể là dấu hiệu quantum quá nhỏ hoặc workload tranh chấp. |
| Ready queue length | Có bao nhiêu công việc chờ CPU? | Hàng đợi dài kéo dài có thể báo hiệu CPU là nút thắt. |
| Max waiting / starvation age | Công việc chờ lâu nhất bao nhiêu? | Hữu ích để phát hiện starvation. |
| CPU share theo nhóm | Nhóm nhận bao nhiêu CPU so với entitlement? | Cần chuẩn hóa theo trọng số và thời gian runnable. |

### Trung bình không kể hết câu chuyện

Giả sử 99 request có response time 5 ms và một request có response time 2 giây. Trung bình có thể vẫn trông chấp nhận được, nhưng người dùng gặp request chậm sẽ có trải nghiệm rất kém. Vì vậy, nên xem p50, p95, p99 và giá trị cực đại cùng với trung bình.

### Little's Law và thời gian trong hệ thống

Với một hệ thống ổn định, Little's Law liên hệ số công việc trung bình trong hệ thống \(L\), tốc độ đến trung bình \(\lambda\) và thời gian ở trong hệ thống trung bình \(W_{sys}\). Ký hiệu này được tách riêng với \(W\) đã dùng cho waiting time trong ready queue:

\[
L = \lambda W_{sys}
\]

Ví dụ, nếu trung bình có 20 request trong hệ thống và throughput ổn định là 5 request/giây, thời gian ở trong hệ thống trung bình là 4 giây. Công thức áp dụng cho hệ thống ổn định và các đại lượng được đo trên cùng phạm vi. Nó không nói riêng thời gian chờ CPU; thời gian trong hệ thống có thể gồm ready wait, CPU service và I/O blocking.

## 18. Chọn thuật toán theo mục tiêu

| Thuật toán | Kiểu | Điểm mạnh | Rủi ro / hạn chế |
|---|---|---|---|
| FCFS | Thường non-preemptive | Đơn giản, theo thứ tự đến | Convoy effect, response time kém với job ngắn đến sau |
| SJF | Non-preemptive | Waiting trung bình tối ưu trong điều kiện biết burst | Cần dự đoán burst, job dài có thể starvation |
| SRTF | Preemptive | Phản hồi tốt cho job ngắn đến sau | Preemption nhiều, có thể starvation job dài |
| Priority | Có thể preemptive hoặc không | Thể hiện mức quan trọng | Starvation, priority inversion |
| Round Robin | Preemptive | Chia lượt, response tương đối đều | Quantum nhỏ gây overhead, quantum lớn gần FCFS |
| Multilevel Queue | Nhiều hàng cố định | Phân loại workload rõ | Hàng thấp có thể bị bỏ đói |
| MLFQ | Nhiều hàng có feedback | Thích nghi theo hành vi | Nhiều tham số, dễ bị khai thác nếu chính sách kém |
| Fair-share | Theo nhóm/trọng số | Chia tài nguyên theo entitlement | Cần xác định nhóm và trọng số hợp lý |
| EDF / RM | Thời gian thực | Hỗ trợ mục tiêu deadline | Cần mô hình thời gian và phân tích khả năng đáp ứng |

Không nên chọn thuật toán chỉ vì một chỉ số. Ví dụ, SJF có thể giảm waiting trung bình nhưng không phù hợp nếu công việc dài phải có tiến độ đảm bảo. RR có thể cải thiện response nhưng tạo thêm overhead. Fair-share bảo vệ quyền lợi nhóm nhưng không tự bảo đảm deadline.

### Quy trình đánh giá

1. Xác định loại workload: interactive, batch, CPU-bound, I/O-bound hay real-time.
2. Xác định mục tiêu: response, throughput, turnaround, fairness hay deadline.
3. Đo baseline bằng workload đại diện.
4. Chọn thuật toán hoặc chính sách phù hợp.
5. Đo cả trung bình, phân vị đuôi, starvation age, CPU share và overhead.
6. Kiểm tra khi tải tăng, khi một nhóm tạo nhiều thread và khi có I/O chậm.
7. Điều chỉnh quantum, weight, priority hoặc quota có kiểm soát.
8. Lặp lại phép đo trong điều kiện giống nhau để tránh kết luận từ một lần chạy.

## 19. Những nhầm lẫn thường gặp

- **Đồng nhất response time với turnaround time:** response kết thúc ở lần chạy đầu tiên; turnaround kết thúc khi công việc hoàn tất.
- **Tính thời gian blocked vào waiting time:** waiting time trong lập lịch CPU là thời gian ở ready queue; blocked time cần được đo riêng.
- **Cho rằng throughput cao đồng nghĩa mọi request nhanh:** hệ thống có thể hoàn tất nhiều công việc nhưng vẫn có một số request rất chậm.
- **Cho rằng CPU utilization 100% luôn tốt:** CPU có thể đang tiêu tốn nhiều thời gian cho overhead hoặc công việc không hữu ích.
- **Cho rằng fairness là chia CPU bằng nhau cho mọi thread:** cần xét entitlement, trọng số và thời gian runnable; có thể chia theo nhóm.
- **Cho rằng Round Robin quantum càng nhỏ càng tốt:** quantum quá nhỏ làm tăng context switch.
- **Cho rằng SJF luôn là lựa chọn tốt nhất:** ưu thế waiting trung bình dựa trên giả định biết burst và không xét mọi mục tiêu khác.
- **Cho rằng priority thấp chắc chắn sẽ được chạy sau một thời gian:** điều này chỉ đúng nếu có cơ chế như aging hoặc bounded waiting phù hợp.
- **Cho rằng fairness trên một lõi tự động mở rộng sang nhiều lõi:** đa lõi còn có load balancing, affinity, cache và tài nguyên chia sẻ.
- **Cho rằng scheduler có thể sửa mọi nút thắt hiệu năng:** nếu ứng dụng bị chặn bởi đĩa, mạng hoặc khóa, thay đổi CPU scheduler có thể không giúp nhiều.

## 20. Tự kiểm tra mức độ hiểu

1. Phân biệt ready queue và blocked queue.
2. Response time và turnaround time khác nhau ở mốc kết thúc nào?
3. Vì sao waiting time không bao gồm thời gian blocked do I/O?
4. Tính waiting time trung bình của FCFS với ba burst 6, 2, 4 cùng đến lúc 0.
5. Vì sao SJF giảm waiting time trung bình trong ví dụ nhưng có thể gây starvation?
6. SRTF phản ứng thế nào khi một job ngắn đến trong lúc job dài đang chạy?
7. Quantum quá nhỏ và quá lớn gây hậu quả gì với Round Robin?
8. Aging giúp giảm starvation như thế nào?
9. Priority inversion xảy ra trong tình huống nào?
10. Vì sao chia CPU theo thread có thể không công bằng giữa các user?
11. Weight khác quota ở điểm nào?
12. Vì sao MLFQ có thể ưu tiên tác vụ tương tác?
13. Khi nào EDF hoặc RM phù hợp hơn thuật toán chia sẻ thời gian thông thường?
14. Context switch ảnh hưởng throughput và cache locality ra sao?
15. Vì sao fairness trên nhiều lõi cần xét cả CPU affinity và load balancing?
16. Vì sao nên theo dõi p95/p99 thay vì chỉ average response time?
17. Little's Law liên hệ số công việc, throughput và thời gian trong hệ thống thế nào?

Nếu có thể tính đúng response, waiting và turnaround; giải thích tác động của quantum; và chọn chính sách dựa trên workload cùng mục tiêu, bạn đã nắm được cách đánh giá lập lịch CPU một cách có hệ thống.

## Kết luận

Bộ lập lịch phân phối CPU giữa các luồng và tiến trình, vì vậy quyết định của nó ảnh hưởng đến độ phản hồi, thời gian chờ, thời gian hoàn tất, thông lượng và fairness. Response time đo thời điểm được phục vụ lần đầu; waiting time cộng các khoảng chờ trong ready queue; turnaround time tính từ lúc đến đến khi hoàn tất; throughput đếm số công việc hoàn tất trong một khoảng thời gian.

FCFS đơn giản nhưng có thể tạo convoy effect; SJF/SRTF ưu tiên burst ngắn nhưng có nguy cơ bỏ đói công việc dài; priority cần aging và xử lý priority inversion; Round Robin cân bằng lượt chạy bằng quantum; MLFQ thích nghi theo hành vi; fair-share chia CPU theo nhóm và trọng số; scheduler thời gian thực tập trung vào deadline. Đánh giá đúng cần đo nhiều chỉ số cùng lúc, tính cả overhead và workload thực tế, thay vì tối ưu một con số riêng lẻ.
