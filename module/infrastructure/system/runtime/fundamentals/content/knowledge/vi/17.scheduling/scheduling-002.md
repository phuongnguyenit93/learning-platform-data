# Hàng đợi sẵn sàng, hàng đợi chờ và lựa chọn công việc

Trong một hệ thống có nhiều luồng hoặc tác vụ, không phải đơn vị nào cũng có thể chạy ngay tại mọi thời điểm. Có đơn vị đang chờ được cấp CPU hoặc worker; có đơn vị đang chờ I/O, timer, khóa hay một sự kiện khác; có đơn vị đã hoàn tất hoặc bị hủy. Runtime cần theo dõi những trạng thái đó và quyết định **công việc nào được thực hiện tiếp theo**.

Hai cấu trúc thường gặp là **hàng đợi sẵn sàng** (*ready queue*) và **hàng đợi chờ** (*wait queue*). Ready queue giữ những đơn vị đã đủ điều kiện chạy nhưng chưa được chọn. Wait queue giữ những đơn vị tạm thời không thể tiến triển vì đang chờ một điều kiện. Khi điều kiện xảy ra, đơn vị được đánh thức và chuyển về trạng thái sẵn sàng.

Trong module **RUNTIME_FUNDAMENTALS**, chủ đề này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Ready queue và wait queue có thể xuất hiện trong bộ lập lịch của hệ điều hành, thread pool, runtime task, event loop hoặc hệ thống xử lý sự kiện. Tên gọi và cách cài đặt khác nhau, nhưng nguyên tắc trạng thái và lựa chọn công việc có tính tổng quát.

## 1. Các trạng thái cơ bản của một đơn vị thực thi

### 1.1. Vì sao cần trạng thái?

Scheduler không thể chỉ biết một đơn vị thực thi có tồn tại hay không. Nó cần biết đơn vị đó:

- Đã sẵn sàng chạy chưa?
- Có đang chiếm CPU hoặc worker không?
- Đang chờ điều kiện nào?
- Có thể được đánh thức bởi sự kiện nào?
- Đã hoàn tất, bị hủy hay gặp lỗi chưa?

Một mô hình trạng thái đơn giản:

~~~text
                 tạo / submit
                       │
                       ▼
                    READY
                       │ được chọn
                       ▼
                    RUNNING
                   /   │    \
       chờ sự kiện /    │     \ hoàn tất
                 ▼      │      ▼
              WAITING   │   TERMINATED
                 │      │
        sự kiện xảy ra  │ bị preempt / nhường CPU
                 │      │
                 └──────┴──────► READY
~~~

Sơ đồ là mô hình khái niệm. Một runtime có thể bổ sung trạng thái như Created, Suspended, CancelRequested, Blocked, TimedOut hoặc Failed. Một số hệ thống cũng phân biệt đơn vị đang chờ CPU với đơn vị đang chờ worker trong một pool.

### 1.2. READY: đủ điều kiện chạy

Một đơn vị ở trạng thái **READY** đã có dữ liệu và điều kiện cần thiết để tiếp tục thực thi, nhưng hiện chưa được cấp tài nguyên xử lý. Với thread của hệ điều hành, nó có thể đang chờ được cấp thời gian CPU. Với task trong runtime, nó có thể đang chờ một worker hoặc một event loop chọn chạy.

READY không có nghĩa đơn vị đang chạy, cũng không có nghĩa nó sẽ được chạy ngay. Thời gian chờ trong ready queue có thể tăng nếu CPU/worker bận, có nhiều việc ưu tiên cao hơn hoặc chính sách lập lịch không công bằng.

### 1.3. RUNNING: đang được thực thi

Một đơn vị ở trạng thái **RUNNING** đang được CPU hoặc worker thực hiện. Trên một lõi CPU tại một thời điểm chỉ có thể thực thi một luồng hệ điều hành thông thường, nhưng hệ thống nhiều lõi có thể chạy nhiều luồng song song. Một worker thread cũng có thể chạy task trong một khoảng thời gian rồi chuyển sang task khác.

Khi đang chạy, đơn vị có thể:

- Hoàn tất công việc.
- Tự nhường quyền hoặc chờ sự kiện.
- Bị scheduler tạm dừng để đơn vị khác chạy.
- Bị yêu cầu hủy hoặc kết thúc do lỗi.

### 1.4. WAITING/BLOCKED: chưa thể tiếp tục

Một đơn vị ở trạng thái **WAITING** hoặc **BLOCKED** đang chờ điều kiện mà bản thân nó không thể tự làm cho xảy ra ngay. Ví dụ:

- I/O hoàn tất hoặc socket sẵn sàng.
- Một mutex được nhả.
- Dữ liệu xuất hiện trong queue.
- Timer đến hạn.
- Một task con hoàn tất.
- Một thông điệp hoặc tín hiệu được gửi đến.

Đơn vị đang chờ không nên được chọn chạy liên tục như một đơn vị READY, vì nó chưa có điều kiện để tiến triển. Khi sự kiện phù hợp xảy ra, runtime đánh thức nó và đưa trở lại hàng đợi sẵn sàng.

### 1.5. TERMINATED: đã kết thúc

Một đơn vị đã hoàn tất, bị hủy hoặc kết thúc do lỗi không còn được đưa trở lại ready queue. Runtime cần thu hồi trạng thái và tài nguyên theo quy tắc của hệ thống, chuyển kết quả hoặc lỗi cho bên quan tâm và loại bỏ các đăng ký chờ không còn cần thiết.

## 2. Hàng đợi sẵn sàng (ready queue)

### 2.1. Vai trò

**Ready queue** chứa các đơn vị thực thi đã sẵn sàng nhưng chưa được scheduler chọn. Nó là nơi scheduler lấy ứng viên cho lần chạy tiếp theo.

~~~text
Task A ──┐
Task B ──┼──► Ready queue ───► Scheduler chọn ───► CPU / Worker
Task C ──┤
Task D ──┘
~~~

Một ready queue có thể chứa thread, task, process hoặc work item tùy tầng đang lập lịch. Không nên giả định tất cả runtime đều có một queue duy nhất. Hệ thống có thể dùng nhiều queue theo CPU, mức ưu tiên, loại công việc hoặc nhóm tài nguyên.

### 2.2. Khi nào một đơn vị được đưa vào ready queue?

Các trường hợp thường gặp:

- Đơn vị mới được tạo hoặc submit và đã đủ điều kiện chạy.
- Đơn vị đang chờ được đánh thức bởi I/O, timer, thông điệp hoặc điều kiện.
- Đơn vị bị preempt sau khi hết quantum hoặc bị đơn vị ưu tiên cao hơn thay thế.
- Đơn vị tự nhường CPU nhưng vẫn còn công việc có thể tiếp tục.
- Task con hoặc dependency hoàn tất, làm task đang chờ trở nên runnable.

Khi một đơn vị chuyển từ WAITING sang READY, nó không nhất thiết chạy ngay. Nó chỉ trở thành ứng viên cho lần chọn tiếp theo.

### 2.3. Ready queue và worker pool

Trong thread pool, ready queue thường chứa work item hoặc task đang chờ worker. Worker rảnh lấy một công việc để chạy. Ở tầng hệ điều hành, chính worker thread đó lại có thể nằm trong ready queue của scheduler CPU.

~~~text
Tầng runtime ứng dụng:
Work items ──► Task ready queue ──► Worker pool
                                      │
                                      ▼
Tầng hệ điều hành:
                              Worker threads
                                      │
                                      ▼
                                CPU ready queue
                                      │
                                      ▼
                                     CPU
~~~

Như vậy có thể tồn tại nhiều tầng lập lịch. Một task đã được worker lấy ra nhưng worker thread chưa được CPU cấp chạy thì task chưa thực sự tiến triển. Khi phân tích độ trễ, cần biết đơn vị đang chờ ở queue nào.

## 3. Hàng đợi chờ (wait queue)

### 3.1. Vai trò

**Wait queue** lưu các đơn vị đang chờ một điều kiện hoặc sự kiện cụ thể. Thay vì liên tục kiểm tra điều kiện trong vòng lặp bận (*busy waiting*), đơn vị có thể tạm ngừng và được đánh thức khi điều kiện thay đổi.

~~~text
Đơn vị thực thi
      │
      ▼
Điều kiện đã thỏa mãn?
   /          \
 Có            Chưa
 │               │
 ▼               ▼
READY/RUNNING   WAIT QUEUE
                   │
                   ▼
             Sự kiện xảy ra
                   │
                   ▼
             Đánh thức đơn vị
                   │
                   ▼
                 READY
~~~

Wait queue thường gắn với một đối tượng hoặc điều kiện cụ thể: mutex, condition variable, semaphore, socket, timer, event, queue dữ liệu hoặc task con.

### 3.2. Có thể có nhiều wait queue

Một chương trình có thể có nhiều loại điều kiện chờ khác nhau:

| Hàng đợi chờ | Đơn vị chờ điều gì? | Sự kiện đánh thức |
|---|---|---|
| I/O wait queue | Đọc/ghi hoàn tất hoặc socket có trạng thái phù hợp | Completion hoặc readiness notification |
| Mutex wait queue | Khóa đang được thread khác giữ | Chủ sở hữu nhả khóa |
| Condition wait queue | Một điều kiện logic trở thành đúng | Thread khác gửi signal/broadcast |
| Timer queue | Thời điểm hẹn giờ đến | Đồng hồ đạt deadline |
| Message/event queue | Có thông điệp hoặc sự kiện mới | Producer gửi dữ liệu |
| Join/task wait queue | Một đơn vị khác hoàn tất | Task/thread được chờ kết thúc |

Một đơn vị có thể chờ nhiều điều kiện theo cơ chế wait-any hoặc wait-all. Runtime phải quản lý việc đánh thức, hủy đăng ký và tránh một đơn vị bị đưa vào ready queue nhiều lần cho cùng một lần chờ.

### 3.3. Chờ không nhất thiết chiếm một worker

Với thread bị block đồng bộ, thread đó vẫn tồn tại và giữ trạng thái thực thi, nhưng không được CPU lập lịch để tiếp tục cho đến khi điều kiện chờ được giải quyết. Nếu thread pool có ít worker và tất cả đều block chờ, các công việc khác có thể không còn worker để chạy.

Với task bất đồng bộ hoặc coroutine, runtime có thể lưu trạng thái task rồi trả worker về pool. Khi I/O hoặc sự kiện hoàn tất, task được đưa về ready queue để tiếp tục trên một worker bất kỳ phù hợp.

Đây là khác biệt quan trọng giữa **block một thread** và **suspend một task**. Hai cách đều có thể biểu diễn trạng thái chờ nhưng ảnh hưởng tài nguyên khác nhau.

## 4. Từ WAITING trở lại READY: đánh thức và chuyển trạng thái

### 4.1. Sự kiện đánh thức

Khi điều kiện chờ xảy ra, thành phần quản lý sự kiện hoặc tài nguyên thông báo cho scheduler/runtime. Đơn vị đang chờ được chuyển về READY nếu vẫn còn hợp lệ và chưa bị hủy.

Ví dụ với I/O:

~~~text
Task đọc dữ liệu
      │
      ▼
Đăng ký chờ socket
      │
      ▼
WAITING ───────────────────────┐
                               │
Socket có dữ liệu / I/O hoàn tất
                               │
                               ▼
                         Wake-up event
                               │
                               ▼
                             READY
                               │
                         Scheduler chọn
                               │
                               ▼
                             RUNNING
~~~

Được đánh thức không có nghĩa điều kiện nghiệp vụ chắc chắn vẫn còn đúng. Ví dụ, nhiều thread cùng chờ một mutex; khi mutex được nhả, một thread lấy được khóa trước, các thread khác có thể tiếp tục chờ.

### 4.2. Wake-up và điều kiện cần được kiểm tra lại

Một tín hiệu đánh thức thường chỉ có nghĩa “hãy kiểm tra lại điều kiện”. Nó không nhất thiết trao quyền sở hữu tài nguyên hoặc bảo đảm predicate vẫn đúng.

Với condition variable, mô hình an toàn thường là kiểm tra predicate trong vòng lặp dưới cùng mutex:

~~~text
lock(mutex)
while điều_kiện_chưa_đúng:
    wait(condition, mutex)

thực_hiện_công_việc
unlock(mutex)
~~~

Vòng lặp cần thiết vì có thể có wake-up giả (*spurious wakeup*), hoặc một thread khác lấy tài nguyên trước khi thread vừa thức dậy tiếp tục chạy.

### 4.3. Lost wake-up

**Lost wake-up** xảy ra khi một tín hiệu được gửi vào thời điểm không phù hợp với việc đăng ký chờ, khiến bên nhận bỏ lỡ sự kiện và có thể chờ vô thời hạn.

Một ví dụ khái niệm:

1. Thread A kiểm tra điều kiện và thấy chưa có dữ liệu.
2. Thread B thêm dữ liệu và gửi tín hiệu.
3. Thread A chỉ đăng ký chờ sau khi tín hiệu đã gửi.
4. Nếu giao thức không lưu trạng thái điều kiện hoặc tín hiệu, A có thể ngủ dù dữ liệu đã có.

Để tránh, thao tác kiểm tra predicate và chuyển sang chờ cần được phối hợp nguyên tử bằng mutex/condition variable, event có trạng thái, semaphore hoặc API chờ có hợp đồng phù hợp. Không nên tự xây dựng giao thức chỉ dựa trên một tín hiệu không lưu trạng thái.

### 4.4. Thundering herd

**Thundering herd** là tình huống một sự kiện đánh thức quá nhiều đơn vị đang chờ, nhưng chỉ một số ít có thể tiến triển. Các đơn vị thức dậy cùng tranh chấp khóa/tài nguyên rồi phần lớn lại phải ngủ.

Biện pháp có thể gồm:

- Chỉ đánh thức số worker cần thiết.
- Dùng signal thay vì broadcast khi chỉ cần một đơn vị.
- Phân phối sự kiện theo worker hoặc theo queue.
- Giới hạn số thao tác đồng thời.
- Dùng cơ chế accept/IO completion được thiết kế để đánh thức có chọn lọc.

Broadcast vẫn cần thiết khi mọi waiter đều phải quan sát một thay đổi, chẳng hạn một điều kiện chung đã kết thúc. Chính sách đánh thức cần phù hợp ngữ nghĩa sự kiện.

## 5. Scheduler và dispatcher

### 5.1. Scheduler chọn, dispatcher chuyển quyền

**Scheduler** quyết định đơn vị nào nên chạy tiếp theo dựa trên ready queue và chính sách lập lịch. **Dispatcher** thực hiện việc chuyển quyền thực thi sang đơn vị được chọn, có thể bao gồm:

- Lưu trạng thái đơn vị đang chạy.
- Khôi phục trạng thái đơn vị được chọn.
- Chuyển stack hoặc ngữ cảnh thực thi.
- Cập nhật trạng thái và bộ đếm thời gian.
- Chuyển CPU/worker sang đơn vị mới.

Một runtime có thể gộp scheduler và dispatcher trong cùng thành phần, nhưng về mặt khái niệm chúng giải quyết hai việc khác nhau.

### 5.2. Khi nào scheduler đưa ra lựa chọn?

Các điểm lập lịch (*scheduling points*) có thể xuất hiện khi:

- Đơn vị hiện tại kết thúc.
- Đơn vị hiện tại block hoặc chờ sự kiện.
- Đơn vị hiện tại tự nhường quyền.
- Quantum hết hạn.
- Một đơn vị ưu tiên cao hơn trở nên READY.
- Có thay đổi tải hoặc CPU trở nên rảnh.

Không phải runtime nào cũng preempt tại mọi điểm. Một số runtime dùng cooperative scheduling, nơi task cần nhường quyền tại các điểm xác định.

### 5.3. Preemptive và cooperative scheduling

| Cơ chế | Cách hoạt động | Đánh đổi |
|---|---|---|
| **Preemptive** | Scheduler có thể tạm dừng đơn vị đang chạy để chọn đơn vị khác | Đáp ứng tốt hơn với việc ưu tiên hoặc quantum; cần quản lý đồng thời và context switch |
| **Cooperative** | Đơn vị đang chạy tự nhường quyền hoặc chờ tại điểm hợp tác | Dễ kiểm soát một số trạng thái; một tác vụ không nhường quyền có thể làm chậm toàn bộ runtime |

Một hệ thống có thể kết hợp cả hai: hệ điều hành preempt thread, còn runtime lập lịch task hợp tác trên mỗi worker.

## 6. Các chính sách chọn công việc

### 6.1. FIFO (First In, First Out)

FIFO chọn đơn vị đã vào ready queue trước. Chính sách đơn giản và dễ dự đoán về thứ tự, nhưng không xét thời gian xử lý hoặc mức quan trọng.

Nếu một công việc dài đứng đầu, các công việc ngắn phía sau có thể phải chờ lâu. Đây là hiện tượng head-of-line blocking ở cấp hàng đợi.

### 6.2. Round-robin

Round-robin cho mỗi đơn vị một khoảng thời gian chạy (*time quantum*). Khi hết quantum mà đơn vị chưa hoàn tất hoặc block, nó bị đưa về cuối hàng đợi để đơn vị khác có cơ hội.

~~~text
Ready queue: [A, B, C]

Chọn A ── quantum hết ──► [B, C, A]
Chọn B ── quantum hết ──► [C, A, B]
Chọn C ── hoàn tất ──────► [A, B]
~~~

Quantum quá ngắn làm tăng context switch; quá dài khiến phản hồi của các đơn vị khác chậm. Round-robin không bảo đảm công bằng tuyệt đối nếu công việc có ưu tiên, CPU affinity hoặc thời gian block khác nhau.

### 6.3. Priority scheduling

Scheduler chọn đơn vị có mức ưu tiên cao hơn. Có thể dùng nhiều ready queue, mỗi queue ứng với một mức ưu tiên; scheduler chọn queue ưu tiên cao nhất còn việc.

Ưu điểm là công việc quan trọng có thể được phản hồi nhanh. Rủi ro là công việc ưu tiên thấp bị **starvation** nếu liên tục có việc ưu tiên cao.

Các hệ thống có thể dùng priority aging, quota hoặc giới hạn thời gian để bảo đảm các nhóm ưu tiên thấp vẫn có cơ hội.

### 6.4. Shortest-job-first và shortest-remaining-time

Các chính sách này ưu tiên công việc có thời gian xử lý dự kiến ngắn hơn:

- **Shortest-job-first (SJF):** chọn công việc có thời gian xử lý dự kiến ngắn nhất trong các công việc sẵn sàng.
- **Shortest-remaining-time-first (SRTF):** có thể preempt công việc đang chạy nếu một công việc mới có thời gian còn lại ngắn hơn.

Chúng có thể giảm thời gian chờ trung bình trong một số giả định, nhưng thời gian xử lý thường chỉ là ước lượng. Công việc dài có thể bị trì hoãn nếu liên tục có việc ngắn đến.

### 6.5. Deadline-aware scheduling

Với công việc có hạn hoàn thành, scheduler có thể ưu tiên deadline gần nhất hoặc mức khẩn cấp được tính từ deadline và thời gian xử lý còn lại.

Deadline-aware scheduling cần biết hoặc ước lượng:

- Deadline tuyệt đối hoặc thời gian còn lại.
- Thời gian xử lý dự kiến.
- Chi phí chuyển ngữ cảnh và tài nguyên cần thiết.
- Hậu quả nếu bỏ lỡ deadline.

Đến hạn không có nghĩa công việc chắc chắn được hoàn thành. Nếu tổng tải vượt năng lực hệ thống, một số deadline vẫn có thể bị trễ.

### 6.6. Multilevel queue và multilevel feedback queue

Một scheduler có thể chia ready queue thành nhiều nhóm theo loại hoặc mức ưu tiên. Multilevel feedback queue còn cho phép di chuyển đơn vị giữa các queue dựa trên hành vi, chẳng hạn thời gian CPU đã dùng hoặc việc thường xuyên block chờ I/O.

Mục tiêu là cân bằng giữa phản hồi nhanh cho công việc tương tác và thông lượng cho công việc nền. Cấu hình nhiều tầng cần cẩn thận để tránh starvation hoặc dao động ưu tiên.

### 6.7. So sánh các chính sách

| Chính sách | Tiêu chí chọn | Điểm mạnh | Hạn chế |
|---|---|---|---|
| FIFO | Thứ tự đến | Đơn giản | Head-of-line blocking |
| Round-robin | Luân phiên theo quantum | Chia cơ hội CPU | Context switch, quantum cần điều chỉnh |
| Priority | Mức ưu tiên | Phản hồi việc quan trọng | Starvation, priority inversion |
| SJF/SRTF | Thời gian xử lý dự kiến | Có thể giảm thời gian chờ trung bình | Khó ước lượng, việc dài có thể đói |
| Deadline-aware | Deadline/độ khẩn cấp | Phù hợp công việc có hạn | Deadline có thể không khả thi khi quá tải |
| Multilevel feedback | Nhóm và hành vi thực thi | Thích ứng nhiều loại công việc | Chính sách phức tạp, cần tuning |

Không có chính sách tốt nhất cho mọi workload. Hệ thống thực tế thường kết hợp nhiều tiêu chí.

## 7. Fairness, starvation và priority inversion

### 7.1. Fairness

**Fairness** là mức độ công bằng khi phân phối cơ hội thực thi giữa các đơn vị hoặc nhóm. Công bằng không nhất thiết có nghĩa mọi đơn vị nhận đúng cùng số CPU time; một số đơn vị có ưu tiên hoặc yêu cầu dịch vụ khác nhau.

Scheduler cần xác định fairness được đo theo:

- Thời gian CPU.
- Số công việc được xử lý.
- Thời gian chờ trong ready queue.
- Tỷ lệ tài nguyên được chia giữa các nhóm.
- Deadline hoặc mức dịch vụ đã cam kết.

### 7.2. Starvation

**Starvation** xảy ra khi một đơn vị chờ rất lâu hoặc vô thời hạn vì các đơn vị khác liên tục được chọn trước.

Ví dụ, một ready queue ưu tiên có việc mức cao được thêm liên tục. Nếu scheduler luôn chọn mức cao nhất, các công việc ưu tiên thấp có thể không bao giờ chạy.

Biện pháp giảm starvation:

- Aging: tăng ưu tiên theo thời gian chờ.
- Quota hoặc reservation cho từng nhóm.
- Chia thời gian phục vụ giữa các queue.
- Đặt giới hạn chuỗi công việc ưu tiên cao liên tiếp.
- Theo dõi tuổi công việc và cảnh báo khi vượt ngưỡng.

### 7.3. Priority inversion

**Priority inversion** xảy ra khi một đơn vị ưu tiên cao phải chờ tài nguyên đang bị đơn vị ưu tiên thấp giữ; trong khi một đơn vị ưu tiên trung bình có thể liên tục chiếm CPU, ngăn đơn vị ưu tiên thấp chạy để nhả tài nguyên.

~~~text
Low priority: giữ mutex M
High priority: cần M nên bị block
Medium priority: liên tục được chọn chạy

High priority bị trì hoãn bởi Medium
do Low chưa có cơ hội chạy để nhả M.
~~~

Một số hệ thống dùng priority inheritance hoặc priority ceiling để tạm điều chỉnh ưu tiên của chủ sở hữu tài nguyên, giúp nó có cơ hội chạy và nhả khóa. Cơ chế cần phù hợp với loại lock và scheduler.

## 8. Nhiều CPU, nhiều ready queue và cân bằng tải

### 8.1. Global ready queue

Một hệ thống có thể dùng queue chung cho nhiều CPU. CPU rảnh lấy đơn vị tiếp theo từ queue đó.

Ưu điểm là việc được chia cho CPU rảnh tương đối linh hoạt. Nhược điểm là nhiều CPU có thể tranh chấp cùng một cấu trúc queue, tạo chi phí đồng bộ và cache contention.

### 8.2. Per-CPU ready queue

Một cách khác là mỗi CPU có ready queue riêng. Scheduler ưu tiên chạy đơn vị trong queue cục bộ để tăng locality và giảm tranh chấp.

~~~text
Ready queue CPU 0 ──► CPU 0
Ready queue CPU 1 ──► CPU 1
Ready queue CPU 2 ──► CPU 2

Khi tải lệch:
CPU rảnh có thể nhận việc từ queue khác
theo chính sách cân bằng tải.
~~~

Thiết kế này cần cân bằng tải vì một CPU có thể quá bận trong khi CPU khác rảnh. Di chuyển đơn vị giữa CPU cũng có chi phí: cache nóng có thể mất, dữ liệu cục bộ và affinity có thể bị ảnh hưởng.

### 8.3. Work stealing

Trong một số runtime task, mỗi worker có queue cục bộ. Worker rảnh có thể lấy (*steal*) công việc từ queue của worker khác.

~~~text
Worker A: [Task 1, Task 2, Task 3]
Worker B: []
Worker C: [Task 4]

Worker B rảnh
    │
    └── steal một task từ Worker A

Worker A: [Task 1, Task 2]
Worker B: [Task 3]
Worker C: [Task 4]
~~~

Work stealing giúp cân bằng tải khi công việc có thể chia nhỏ và không gắn chặt với một worker. Nhưng nó cần xử lý đồng bộ queue, chi phí di chuyển và các task có affinity hoặc tài nguyên cục bộ.

### 8.4. CPU affinity

Một đơn vị có thể được ưu tiên hoặc bắt buộc chạy trên một tập CPU nhất định do cache locality, thiết bị, NUMA hoặc yêu cầu hệ thống. Đây là **CPU affinity**.

Affinity có thể cải thiện locality nhưng làm giảm tự do cân bằng tải. Nếu CPU được phép chạy một đơn vị quá bận, đơn vị đó có thể chờ lâu dù CPU khác đang rảnh.

## 9. Lập lịch trong event loop và runtime bất đồng bộ

### 9.1. Event loop chọn sự kiện và task

Một event loop thường chờ sự kiện từ I/O, timer hoặc nguồn thông điệp. Khi có sự kiện, nó đưa callback hoặc task tương ứng vào danh sách sẵn sàng và thực thi theo chính sách của runtime.

~~~text
              Event sources
       ┌────────┼─────────┐
       ▼        ▼         ▼
      I/O      Timer    Message
       └────────┼─────────┘
                ▼
          Event notification
                │
                ▼
          Ready task queue
                │
                ▼
             Event loop
                │
                ▼
           Chạy callback/task
~~~

Một callback chạy quá lâu có thể chặn event loop, khiến các callback khác dù đã READY cũng không được thực hiện. Vì vậy, công việc dài thường cần chia nhỏ hoặc chuyển sang worker pool.

### 9.2. Readiness và completion

Hai mô hình I/O phổ biến:

- **Readiness notification:** thông báo một thao tác có thể thực hiện mà không block, ví dụ socket có dữ liệu để đọc. Task thức dậy và tự thực hiện I/O.
- **Completion notification:** ứng dụng gửi thao tác I/O, sau đó được thông báo khi thao tác đã hoàn tất. Runtime nhận kết quả và đưa continuation/task về READY.

Readiness nói rằng điều kiện I/O đã sẵn sàng; completion nói rằng thao tác đã kết thúc. Nhầm hai mô hình có thể dẫn đến xử lý dữ liệu hoặc đăng ký chờ sai cách.

### 9.3. Task suspension và resumption

Task bất đồng bộ có thể tạm dừng khi chờ I/O mà không giữ một worker thread bị block. Runtime lưu trạng thái cần thiết, đăng ký sự kiện và trả worker về pool. Khi sự kiện hoàn tất, task được đưa vào ready queue để tiếp tục.

Task có thể tiếp tục trên worker khác. Vì vậy, không nên giả định dữ liệu thread-local hoặc trạng thái gắn với worker sẽ tự đi theo task nếu runtime không bảo đảm điều đó.

## 10. Timer queue, timeout và deadline

### 10.1. Timer queue

Một đơn vị có thể chờ đến thời điểm xác định. Runtime quản lý các timer bằng một cấu trúc như min-heap, timer wheel hoặc queue có thứ tự theo thời hạn. Khi timer đến hạn, đơn vị được đánh thức và đưa về READY.

~~~text
Timer queue (thời điểm đến hạn sớm nhất ở đầu)
  T1: 10:05:01
  T2: 10:05:03
  T3: 10:05:08
          │
          ▼
      Clock reaches deadline
          │
          ▼
      Wake T1 -> READY
~~~

Timer đến hạn chỉ có nghĩa đơn vị đủ điều kiện được đánh thức. Nếu CPU hoặc worker bận, thời điểm thực thi thực tế có thể trễ hơn deadline.

### 10.2. Timeout

Timeout giới hạn thời gian chờ một điều kiện. Khi hết thời hạn, runtime có thể đánh thức đơn vị với kết quả timeout để nó quyết định tiếp tục, thử lại hoặc hủy thao tác.

Timeout không tự động dừng một thao tác I/O hoặc công việc bên ngoài nếu API không hỗ trợ cancellation. Hệ thống cần phân biệt:

- Thời gian chờ của bên gọi đã hết.
- Thao tác nền thực sự đã bị hủy.
- Thao tác nền vẫn tiếp tục nhưng kết quả không còn được bên gọi chờ.

### 10.3. Deadline và thời điểm bắt đầu chạy

Một task có thể được READY trước deadline nhưng chỉ được scheduler chọn sau deadline. Vì thế, cần phân biệt:

- **Release time:** thời điểm công việc trở nên sẵn sàng.
- **Ready time:** thời điểm được đưa vào ready queue.
- **Start time:** thời điểm bắt đầu thực thi.
- **Completion time:** thời điểm hoàn tất.
- **Deadline:** thời điểm mục tiêu cần hoàn thành.

Các mốc này giúp đo thời gian chờ, thời gian xử lý và độ trễ vượt hạn.

## 11. Hủy công việc khi đang chờ hoặc sẵn sàng

Một task có thể bị hủy khi đang ở READY hoặc WAITING:

- Nếu đang READY, runtime cần loại nó khỏi queue hoặc đánh dấu để scheduler bỏ qua.
- Nếu đang WAITING, runtime cần hủy đăng ký sự kiện hoặc làm cho waiter thức dậy với trạng thái hủy.
- Nếu đang RUNNING, việc hủy thường cần cơ chế hợp tác hoặc điểm kiểm tra an toàn.

Việc loại bỏ khỏi queue cần tránh race giữa hủy và wake-up. Nếu sự kiện xảy ra cùng lúc với yêu cầu hủy, runtime phải bảo đảm task không bị chạy hai lần hoặc bị bỏ lại trong trạng thái không thể thu hồi.

~~~text
WAITING ── event ──► READY ── scheduler ──► RUNNING
   │                   ▲
   │ cancel            │ cancel trước khi chạy
   ▼                   ▼
CANCELLED           CANCELLED
~~~

Task đã bị hủy không nên được đưa lại vào ready queue bởi một sự kiện cũ. Cơ chế generation, token hoặc trạng thái đồng bộ có thể được dùng để phân biệt lần chờ cũ với lần chờ mới.

## 12. Các vấn đề thường gặp khi tổ chức ready/wait queue

| Vấn đề | Biểu hiện | Nguyên nhân hoặc hướng xử lý |
|---|---|---|
| Ready queue tăng liên tục | Công việc chờ lâu dù đã sẵn sàng | Tốc độ nhận việc vượt năng lực CPU/worker; cần backpressure hoặc tăng năng lực có kiểm soát |
| Wait queue không giảm | Nhiều đơn vị block lâu | Tài nguyên không được nhả, sự kiện không đến hoặc mất wake-up |
| Starvation | Một số đơn vị không được chọn | Ưu tiên không công bằng; dùng aging/quota |
| Thundering herd | Nhiều waiter thức dậy nhưng ít đơn vị tiến triển | Đánh thức quá rộng; dùng signal hoặc đánh thức có chọn lọc |
| Lost wake-up | Đơn vị chờ mãi dù điều kiện đã xảy ra | Kiểm tra điều kiện và đăng ký chờ không được phối hợp nguyên tử |
| Worker pool bị cạn | Task mới không chạy dù có nhiều task chờ | Worker bị block đồng bộ hoặc giữ tài nguyên quá lâu |
| Queue contention | Chi phí lấy/đưa việc tăng khi nhiều CPU | Queue chung bị tranh chấp; cân nhắc queue cục bộ hoặc batch |
| Wake-up trùng | Một task được đưa READY nhiều lần | Nhiều sự kiện cùng đánh thức; cần trạng thái/idempotent transition |
| Timeout nhưng thao tác vẫn chạy | Bên gọi đã ngừng chờ nhưng I/O chưa dừng | Timeout không đồng nghĩa cancellation; cần API hủy hoặc xử lý kết quả muộn |
| Deadline miss | Công việc bắt đầu hoặc hoàn tất quá trễ | Tải quá cao, ước lượng sai, queue wait dài hoặc ưu tiên chưa phù hợp |

## 13. Quan sát và đo lường scheduler

Để hiểu công việc đang chờ ở đâu, nên đo các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Ready queue depth | Số đơn vị đã sẵn sàng nhưng chưa được chọn |
| Wait queue depth | Số đơn vị đang chờ theo từng loại sự kiện |
| Ready wait time | Thời gian từ khi READY đến khi RUNNING |
| Blocked duration | Thời gian ở trạng thái WAITING/BLOCKED |
| Wake-up latency | Thời gian từ sự kiện đến khi đơn vị được đánh thức |
| Dispatch latency | Thời gian từ lúc được chọn đến khi thực sự chạy |
| CPU/worker utilization | Mức sử dụng tài nguyên xử lý |
| Context switch rate | Tần suất chuyển giữa các đơn vị thực thi |
| Preemption count | Số lần đơn vị bị tạm dừng bởi scheduler |
| Starvation/aging events | Số đơn vị vượt ngưỡng chờ hoặc được tăng ưu tiên |
| Deadline miss rate | Tỷ lệ công việc không đạt deadline |

Không nên nhìn riêng queue depth. Ready queue dài có thể là dấu hiệu thiếu CPU, trong khi wait queue dài có thể là dấu hiệu I/O chậm hoặc lock contention. Một queue ngắn cũng không chứng minh hệ thống phản hồi tốt nếu worker bị kẹt hoặc sự kiện không đánh thức đúng.

### 13.1. Phân rã độ trễ một công việc

Thời gian từ lúc công việc được tạo đến khi hoàn tất có thể chia thành:

\[
T_{total} = T_{queue} + T_{run} + T_{wait} + T_{resume/dispatch}
\]

Đây là phân rã khái niệm; một công việc có thể xen kẽ nhiều giai đoạn run và wait, nên khi đo thực tế cần cộng các khoảng tương ứng và tránh tính trùng.

Nếu độ trễ cao, cần xác định phần nào chiếm tỷ trọng lớn:

- Ready queue wait: thiếu năng lực xử lý hoặc chính sách chọn việc.
- Wait duration: phụ thuộc I/O, khóa hoặc sự kiện ngoài.
- Run time: thuật toán hoặc công việc tốn CPU.
- Wake-up/dispatch: overhead runtime, scheduler hoặc context switch.

## 14. Ví dụ tổng hợp: một dịch vụ nhận yêu cầu và chờ I/O

Giả sử một dịch vụ có worker pool nhận yêu cầu, đọc dữ liệu từ dịch vụ bên ngoài, xử lý kết quả rồi trả phản hồi.

~~~text
Yêu cầu mới
    │
    ▼
Task được tạo
    │
    ▼
READY queue
    │
    ▼
Worker chọn task
    │
    ▼
RUNNING: gửi yêu cầu I/O
    │
    ▼
WAITING: chờ I/O completion
    │
    ▼
I/O hoàn tất, task được đánh thức
    │
    ▼
READY queue
    │
    ▼
Worker chọn lại task
    │
    ▼
RUNNING: xử lý dữ liệu
    │
    ▼
TERMINATED: trả kết quả
~~~

### 14.1. Nếu dùng thread block đồng bộ

Worker thread có thể bị block trong lúc chờ I/O. Trong thời gian đó nó không xử lý task khác. Nếu tất cả worker đều block, ready queue có thể tăng dù CPU không bận.

### 14.2. Nếu dùng task bất đồng bộ

Task có thể chuyển sang WAITING và nhường worker ngay khi gửi I/O. Worker quay về pool để xử lý task khác. Khi completion đến, task cũ trở lại READY.

### 14.3. Những quyết định scheduler cần có

- Giới hạn số task đang chờ I/O để không tạo quá nhiều trạng thái pending.
- Chọn FIFO, priority hoặc deadline policy tùy yêu cầu dịch vụ.
- Đặt timeout và quy tắc cancellation.
- Đảm bảo completion muộn không đánh thức task đã bị hủy.
- Theo dõi ready wait, I/O wait và thời gian xử lý riêng biệt.

Ví dụ cho thấy một task có thể luân phiên qua nhiều trạng thái READY, RUNNING và WAITING trước khi hoàn tất. Scheduler chỉ chọn trong số đơn vị hiện đủ điều kiện chạy.

## 15. Nguyên tắc thiết kế hàng đợi và lựa chọn công việc

1. **Tách trạng thái sẵn sàng khỏi trạng thái chờ.** Đơn vị đang chờ sự kiện không nên chiếm vị trí trong ready queue như thể nó có thể chạy.
2. **Xác định rõ điều kiện đánh thức.** Mỗi wait queue cần biết sự kiện nào làm waiter trở nên READY.
3. **Kiểm tra lại predicate sau wake-up.** Được đánh thức không đồng nghĩa tài nguyên chắc chắn thuộc về đơn vị đó.
4. **Chọn chính sách theo mục tiêu.** FIFO, round-robin, priority, deadline và feedback queue có các đánh đổi khác nhau.
5. **Bảo đảm fairness phù hợp.** Dùng aging, quota hoặc giới hạn ưu tiên để tránh starvation.
6. **Quản lý preemption và cooperative yield.** Đảm bảo một đơn vị chạy lâu không làm các đơn vị khác bị đói.
7. **Cân bằng tải mà giữ locality.** Queue cục bộ và work stealing có thể hữu ích nhưng cần đo chi phí di chuyển.
8. **Xử lý race giữa wake-up, timeout và cancellation.** Một đơn vị chỉ được chuyển trạng thái hợp lệ theo đúng một lần chờ.
9. **Đặt giới hạn tài nguyên.** Hàng đợi không giới hạn có thể làm bộ nhớ và độ trễ tăng không kiểm soát.
10. **Đo từng giai đoạn.** Tách queue wait, blocked duration, run time và dispatch latency để tìm đúng nút thắt.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Ready queue chứa những đơn vị nào?

**Trả lời:** Những đơn vị đã đủ điều kiện chạy nhưng chưa được scheduler chọn hoặc cấp CPU/worker.

**Câu 2.** Wait queue khác ready queue ở điểm nào?

**Trả lời:** Wait queue chứa đơn vị đang chờ một điều kiện hoặc sự kiện; ready queue chứa đơn vị có thể chạy ngay khi được chọn.

**Câu 3.** Một task được đánh thức có chạy ngay không?

**Trả lời:** Không. Nó thường chuyển sang READY và chờ scheduler chọn.

**Câu 4.** Vì sao condition wait thường kiểm tra predicate trong vòng lặp?

**Trả lời:** Vì có thể có wake-up giả hoặc một đơn vị khác lấy tài nguyên trước. Tín hiệu đánh thức chỉ yêu cầu kiểm tra lại điều kiện.

**Câu 5.** Lost wake-up là gì?

**Trả lời:** Là tình huống bên nhận bỏ lỡ tín hiệu do kiểm tra điều kiện và đăng ký chờ không được phối hợp đúng, khiến nó có thể chờ dù điều kiện đã xảy ra.

**Câu 6.** Scheduler và dispatcher khác nhau thế nào?

**Trả lời:** Scheduler chọn đơn vị nên chạy; dispatcher thực hiện chuyển ngữ cảnh và trao quyền thực thi cho đơn vị đó.

**Câu 7.** Preemptive và cooperative scheduling khác nhau thế nào?

**Trả lời:** Preemptive cho phép scheduler tạm dừng đơn vị đang chạy; cooperative yêu cầu đơn vị tự nhường quyền hoặc chờ tại điểm hợp tác.

**Câu 8.** Starvation khác priority inversion thế nào?

**Trả lời:** Starvation là chờ quá lâu vì liên tục bị bỏ qua; priority inversion là đơn vị ưu tiên cao bị chặn bởi tài nguyên do đơn vị ưu tiên thấp giữ, trong khi đơn vị ưu tiên trung bình có thể cản trở việc nhả tài nguyên.

**Câu 9.** TLB hay cache không liên quan; work stealing giải quyết vấn đề gì trong scheduler task?

**Trả lời:** Worker rảnh lấy công việc từ queue của worker khác để cân bằng tải khi phân phối công việc bị lệch.

**Câu 10.** Vì sao timeout không nhất thiết có nghĩa thao tác nền đã bị hủy?

**Trả lời:** Timeout có thể chỉ kết thúc thời gian chờ của bên gọi. Thao tác I/O hoặc công việc nền cần cơ chế cancellation riêng để thực sự dừng.

## 17. Tóm lược tư duy

**Ready queue** chứa đơn vị đã sẵn sàng chạy; **wait queue** chứa đơn vị đang chờ sự kiện hoặc điều kiện. Khi sự kiện xảy ra, runtime đánh thức waiter và đưa nó về READY. Scheduler chọn đơn vị tiếp theo theo chính sách như FIFO, round-robin, priority, deadline hoặc feedback queue; dispatcher thực hiện chuyển quyền thực thi.

Thiết kế scheduler cần cân bằng phản hồi, thông lượng, fairness, deadline và locality. Cần tránh starvation, lost wake-up, thundering herd, queue contention và race giữa wake-up với cancellation. Trong runtime bất đồng bộ, task có thể chờ mà không giữ worker; trong mô hình block đồng bộ, thread chờ vẫn chiếm một đơn vị thực thi.

Muốn chẩn đoán đúng độ trễ, phải biết công việc đang nằm trong ready queue, wait queue hay đang chạy, đồng thời đo thời gian chờ, thời gian xử lý và độ trễ đánh thức. Đây là nền tảng để hiểu cách runtime của chương trình và phần mềm nói chung tổ chức hàng đợi và lựa chọn công việc.
