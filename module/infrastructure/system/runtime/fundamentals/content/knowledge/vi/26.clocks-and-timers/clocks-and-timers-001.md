# Thời gian thực tế, thời gian đơn điệu và thời gian CPU

## 1. Vì sao chương trình cần nhiều loại đồng hồ?

Chương trình thường phải trả lời những câu hỏi tưởng như giống nhau nhưng thực chất khác nhau:

- Bây giờ là mấy giờ để ghi vào log hoặc hiển thị cho người dùng?
- Đã trôi qua bao lâu kể từ khi bắt đầu một thao tác?
- Một yêu cầu còn bao nhiêu thời gian trước deadline?
- Tiến trình đã thực sự sử dụng CPU trong bao lâu?
- Timer đã tới hạn chưa và callback sẽ được chạy lúc nào?

Không có một loại đồng hồ duy nhất phù hợp cho tất cả các câu hỏi. **Thời gian thực tế (wall-clock/realtime)** biểu diễn thời điểm theo lịch. **Thời gian đơn điệu (monotonic time)** phù hợp để đo khoảng thời gian và tính deadline vì không đi lùi theo điều chỉnh đồng hồ lịch. **Thời gian CPU (CPU time)** đo lượng thời gian bộ xử lý đã thực thi cho process hoặc thread, không phải thời gian thực tế mà người dùng phải chờ.

Nếu dùng nhầm loại đồng hồ, chương trình có thể tính timeout sai khi đồng hồ hệ thống được chỉnh, báo thời gian chạy âm, lập lịch định kỳ bị trôi, hoặc kết luận sai rằng một tiến trình tốn CPU dù nó thực tế chỉ đang chờ I/O.

Bài thuộc chương **Thời gian và bộ định thời** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các khái niệm áp dụng cho process, thread, runtime, hệ điều hành, máy ảo, container, thiết bị và hệ thống phân tán; tên API và semantics cụ thể phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Phân biệt wall-clock, monotonic clock và CPU time.
- Phân biệt thời điểm lịch với khoảng thời gian đã trôi qua.
- Hiểu resolution, precision, accuracy, stability, drift và jitter.
- Chọn clock phù hợp cho timestamp, timeout, deadline và profiling.
- Hiểu timer expiration khác thời điểm callback thực sự chạy.
- Thiết kế lịch định kỳ hạn chế tích lũy sai số.
- Nhận diện ảnh hưởng của NTP, suspend/resume và virtualization.
- Hiểu clock skew và giới hạn đồng bộ thời gian giữa các máy.

## 2. Ba khái niệm: thời điểm, thời lượng và thời gian CPU

| Khái niệm | Câu hỏi | Ví dụ sử dụng |
| --- | --- | --- |
| **Wall-clock time** | Thời điểm theo lịch hiện tại là khi nào? | Timestamp log, thời điểm tạo bản ghi, hiển thị lịch. |
| **Monotonic time** | Bao lâu đã trôi qua trên cùng clock? | Timeout, deadline, đo latency, retry budget. |
| **CPU time** | CPU đã thực thi cho process/thread bao lâu? | Profiling, đo chi phí tính toán, thống kê CPU. |

Một thao tác có thể mất 5 giây wall-clock nhưng chỉ tiêu thụ 0,2 giây CPU time vì phần lớn thời gian chờ mạng. Ngược lại, một process nhiều thread có thể tích lũy 8 giây CPU time trong 3 giây wall-clock nếu nhiều lõi cùng thực thi.

~~~mermaid
flowchart TD
    A["Cần đo thời gian"]
    B{"Đang cần loại thông tin nào?"}
    C["Thời điểm theo lịch"]
    D["Khoảng thời gian / deadline"]
    E["CPU thực sự đã chạy"]
    F["Wall-clock"]
    G["Monotonic clock"]
    H["Process / thread CPU clock"]
    A --> B
    B --> C --> F
    B --> D --> G
    B --> E --> H
~~~

Trước khi chọn API, hãy xác định câu hỏi cần trả lời. “Mất bao lâu?” thường cần monotonic time; “xảy ra lúc nào?” cần wall-clock timestamp; “tốn bao nhiêu CPU?” cần CPU time.

## 3. Wall-clock time và thời gian dân sự

Wall-clock là đồng hồ hệ thống biểu diễn thời điểm theo một thang thời gian lịch, thường dựa trên Unix time hoặc một biểu diễn tương đương. Nó được dùng để gắn timestamp cho sự kiện và chuyển đổi sang ngày/giờ mà con người đọc được.

Thời gian dân sự (civil time) là cách biểu diễn ngày, giờ theo múi giờ và quy tắc lịch tại một địa điểm. Cùng một thời điểm tuyệt đối có thể được hiển thị thành giờ địa phương khác nhau ở các vùng khác nhau.

Ví dụ, một timestamp UTC có thể được hiển thị ở Việt Nam theo UTC+7. Việc đổi múi giờ chỉ thay đổi cách trình bày, không làm thay đổi thời điểm tuyệt đối mà timestamp biểu diễn.

### 3.1. UTC, local time và timezone

- **UTC:** thang thời gian chuẩn dùng làm mốc chung để trao đổi timestamp.
- **Local time:** giờ dân sự được hiển thị theo múi giờ được chọn.
- **Timezone:** tập quy tắc ánh xạ thời điểm sang giờ địa phương, có thể bao gồm thay đổi lịch sử và daylight saving time.

Không nên lưu thời điểm sự kiện quan trọng chỉ dưới dạng chuỗi giờ địa phương không kèm offset hoặc timezone. Ví dụ 01:30 có thể xuất hiện hai lần vào ngày kết thúc daylight saving ở một số vùng, hoặc không tồn tại vào ngày bắt đầu daylight saving.

### 3.2. DST và thay đổi múi giờ

Daylight saving time làm thay đổi cách hiển thị giờ địa phương. Nó không phải lý do để dùng wall-clock làm đồng hồ đo thời lượng. Một thao tác chạy qua thời điểm đổi DST vẫn có duration được đo bằng monotonic clock.

Đối với lịch hẹn hoặc lịch chạy theo giờ địa phương, cần lưu timezone và quy tắc lịch phù hợp, thay vì cộng một số giây cố định rồi giả định giờ địa phương luôn có cùng offset.

## 4. Wall-clock có thể nhảy tiến hoặc lùi

Đồng hồ lịch của hệ thống có thể được điều chỉnh bởi:

- Đồng bộ thời gian mạng như NTP.
- Quản trị viên hoặc người dùng thay đổi giờ hệ thống.
- Khởi động và khôi phục trạng thái từ đồng hồ phần cứng.
- Hypervisor điều chỉnh clock của máy ảo.
- Cơ chế xử lý leap second hoặc time smear.

Một số điều chỉnh được thực hiện bằng cách thay đổi tức thời giá trị clock (step); một số điều chỉnh tốc độ clock trong một khoảng thời gian (slew). Vì thế wall-clock có thể nhảy tiến, nhảy lùi hoặc chạy nhanh/chậm tạm thời so với thời gian vật lý.

~~~mermaid
flowchart TD
    A["Đồng hồ lịch hệ thống"]
    B["NTP / time service"]
    C["Quản trị viên"]
    D["RTC / hypervisor"]
    E["Điều chỉnh clock"]
    F["Timestamp mới"]
    A --> E
    B --> E
    C --> E
    D --> E
    E --> F
~~~

Nếu chương trình tính duration bằng phép trừ hai wall-clock timestamp, một lần chỉnh lùi có thể làm duration âm; chỉnh tiến có thể làm duration lớn bất thường. Đây là lý do không nên dùng wall-clock để đo timeout hoặc latency.

## 5. Monotonic clock

Monotonic clock cung cấp một thang thời gian tăng đơn điệu theo semantics của nền tảng: giá trị quan sát không đi lùi. Mốc gốc của nó thường không có ý nghĩa lịch đối với ứng dụng; điều quan trọng là hiệu giữa hai lần đọc trên cùng clock.

~~~text
start = monotonic_now()
perform_operation()
end = monotonic_now()

elapsed = end - start
~~~

Đây là cách đo duration. Không cần biết start tương ứng ngày giờ nào; chỉ cần clock có semantics phù hợp và hai lần đọc dùng cùng clock domain.

### 5.1. Monotonic không có nghĩa là tốc độ hoàn toàn không đổi

Monotonic clock không đi lùi, nhưng tốc độ của nó có thể được điều chỉnh để bù sai lệch theo một số cơ chế hệ thống. Nó cũng không nhất thiết phản ánh thời gian ngủ suspend trên mọi nền tảng. Vì vậy, cần đọc semantics cụ thể của clock được chọn.

### 5.2. Không so sánh trực tiếp mốc monotonic giữa các máy

Giá trị monotonic thường chỉ có ý nghĩa trong clock domain của một hệ thống/boot/runtime. Không nên gửi monotonic timestamp từ máy A sang máy B rồi trừ trực tiếp với monotonic timestamp của máy B. Hai clock có mốc gốc và tốc độ khác nhau.

## 6. Clock bao gồm hay loại trừ thời gian suspend?

Khi máy tính ngủ hoặc bị suspend, một số clock tiếp tục tính thời gian, trong khi clock khác tạm dừng. Khác biệt này quan trọng đối với deadline:

- Một timeout cần hết hạn sau 30 giây thực tế kể cả khi laptop ngủ có thể cần clock bao gồm suspend.
- Một phép đo thời gian hoạt động của hệ thống có thể muốn loại trừ thời gian suspend.
- Một timer trong runtime có thể được tạm dừng, chạy bù hoặc hết hạn ngay khi máy thức dậy tùy nền tảng và API.

Trên Linux, CLOCK_MONOTONIC không tính khoảng thời gian suspend, còn CLOCK_BOOTTIME có tính. Đây là ví dụ cụ thể của Linux, không phải tên clock portable cho mọi hệ điều hành.

Trên các nền tảng khác, cần kiểm tra clock/API nào bao gồm sleep, cách timer được xử lý khi resume và liệu thời hạn đã trôi qua có được báo ngay hay không.

## 7. CPU time: thời gian process và thread thực thi

CPU time đo lượng thời gian CPU đã thực thi cho một process hoặc thread. Nó thường không tăng trong lúc tác vụ ngủ, chờ I/O hoặc bị block chờ một tài nguyên.

Hai loại thường gặp:

- **Process CPU time:** tổng CPU time được tính cho process, có thể bao gồm nhiều thread theo semantics hệ thống.
- **Thread CPU time:** CPU time của một thread cụ thể.

CPU time hữu ích để phân biệt công việc compute-bound với thời gian chờ. Nếu wall-clock là 10 giây nhưng process CPU time chỉ 0,1 giây, ứng dụng có thể dành phần lớn thời gian chờ I/O, lock hoặc scheduler.

### 7.1. CPU time có thể lớn hơn wall-clock

Giả sử bốn thread chạy đồng thời trên bốn lõi trong khoảng 2 giây. Tổng CPU time của process có thể gần 8 giây trong khi wall-clock chỉ khoảng 2 giây. Đây không phải sai số; process đã nhận được nhiều thời gian CPU song song.

### 7.2. CPU time không đo thời gian phản hồi người dùng

CPU time không bao gồm phần lớn thời gian chờ mạng, disk, timer hoặc queue. Một request có thể dùng rất ít CPU nhưng vẫn mất vài giây để phản hồi. Khi đánh giá hiệu năng, cần đo cả wall-clock latency, CPU time, queue wait và thời gian I/O.

## 8. So sánh wall-clock, monotonic và CPU time

| Thuộc tính | Wall-clock | Monotonic | CPU time |
| --- | --- | --- | --- |
| Biểu diễn thời điểm lịch | Có | Không | Không |
| Dùng đo duration | Không nên | Phù hợp | Chỉ đo CPU execution |
| Có thể nhảy lùi | Có thể | Theo hợp đồng thì không | Thường không giảm nhưng chỉ tích lũy CPU |
| Tăng khi process chờ I/O | Có, theo thời gian thực | Có, theo clock semantics | Thường không |
| Nhiều thread chạy song song | Không cộng dồn theo thread | Không cộng dồn theo thread | Process CPU time có thể cộng dồn |
| Dùng cho deadline | Không phù hợp nếu cần chịu điều chỉnh clock | Phù hợp | Không phù hợp |
| Dùng timestamp log | Phù hợp | Không có mốc lịch | Không phù hợp |

Không nên chọn clock chỉ vì API trả về số có đơn vị nanosecond. Đơn vị biểu diễn không quyết định semantics, độ chính xác hoặc độ phân giải thực tế.

## 9. Resolution, precision, accuracy và stability

Các khái niệm này thường bị dùng lẫn:

- **Resolution (độ phân giải):** bước nhỏ nhất mà API/clock có thể biểu diễn hoặc báo cáo theo hợp đồng.
- **Precision (độ chụm):** mức độ lặp lại/nhất quán của các phép đo.
- **Accuracy (độ chính xác so với thực tế):** mức độ gần với thời gian tham chiếu đúng.
- **Stability (độ ổn định):** mức độ duy trì đặc tính tốc độ theo thời gian.
- **Granularity:** mức chia nhỏ thời gian hoặc đơn vị mà một cơ chế timer có thể xử lý.

Clock trả timestamp theo nanosecond không có nghĩa phần cứng thực sự đo chính xác tới một nanosecond. Độ phân giải API, độ chính xác và độ ổn định là các thuộc tính khác nhau.

### 9.1. Ví dụ về độ phân giải và độ chính xác

Một API có thể trả giá trị 1.234567890 giây, nhưng clock source thực tế chỉ cập nhật mỗi vài microsecond. Nhiều chữ số thập phân không tạo thêm thông tin đo được.

Một đồng hồ có độ phân giải cao nhưng lệch 500 ms so với UTC vẫn có accuracy thấp đối với timestamp toàn cầu. Ngược lại, một clock monotonic không biết UTC nhưng có thể rất phù hợp để đo duration cục bộ.

## 10. Drift, skew và jitter

- **Drift:** tốc độ clock lệch dần so với clock tham chiếu.
- **Skew:** chênh lệch giá trị giữa hai clock tại một thời điểm.
- **Jitter:** biến động về thời gian quan sát/đáp ứng giữa các lần đo hoặc lần kích hoạt.

Ví dụ, clock của máy A chạy nhanh hơn 20 phần triệu so với tham chiếu. Sau thời gian dài, timestamp của A có thể lệch dần. Nếu máy B chạy chậm hơn, khoảng cách giữa hai clock tăng nhanh hơn.

Jitter của timer có thể đến từ scheduler, tải CPU, interrupt, event-loop queue hoặc độ trễ thiết bị. Một timer đặt 100 ms không bảo đảm callback chạy chính xác tại mốc 100 ms.

## 11. Nguồn tạo thời gian trong hệ thống

Một hệ thống có thể kết hợp nhiều nguồn:

- **RTC (real-time clock):** đồng hồ phần cứng giúp hệ thống có mốc gần đúng khi khởi động.
- **Clock source của kernel:** bộ đếm phần cứng hoặc nguồn thời gian mà kernel dùng để xây dựng clock.
- **Time synchronization service:** điều chỉnh đồng hồ hệ thống theo nguồn tham chiếu như NTP hoặc PTP.
- **Virtual clock:** hypervisor hoặc môi trường ảo hóa cung cấp/điều chỉnh clock cho guest.
- **Application clock abstraction:** runtime cung cấp API wall-clock, monotonic và timer.

~~~mermaid
flowchart TD
    A["RTC / clock hardware"]
    B["Kernel clock source"]
    C["NTP / PTP / time service"]
    D["System clock APIs"]
    E["Runtime clock abstraction"]
    F["Ứng dụng"]
    G["Timer / scheduler"]
    A --> B
    C --> B
    B --> D --> E
    E --> F
    E --> G
~~~

Ứng dụng thường không cần truy cập trực tiếp hardware clock. Nó nên dùng API của hệ điều hành/runtime với semantics được mô tả rõ.

## 12. Đồng bộ thời gian: NTP và PTP

Máy tính cần đồng bộ wall-clock với nguồn tham chiếu để timestamp giữa các hệ thống có thể so sánh gần đúng.

- **NTP (Network Time Protocol):** đồng bộ thời gian qua mạng, thường dùng trong máy chủ và thiết bị phổ thông.
- **PTP (Precision Time Protocol):** cung cấp khả năng đồng bộ chính xác hơn trong môi trường có hỗ trợ phù hợp, thường gặp ở công nghiệp, viễn thông và hệ thống đo lường.

Đồng bộ không có nghĩa mọi máy có cùng thời gian tuyệt đối hoàn hảo. Độ trễ mạng, bất đối xứng đường truyền, tải hệ thống, chất lượng clock source và thuật toán điều chỉnh đều tạo sai số.

### 12.1. Step và slew

Time service có thể:

- **Step:** thay đổi giá trị wall-clock tức thời để sửa sai lệch lớn.
- **Slew:** điều chỉnh tốc độ clock trong một khoảng thời gian để bù sai lệch dần.

Step có thể làm timestamp nhảy tiến hoặc lùi. Slew tránh bước nhảy nhưng làm clock chạy nhanh/chậm hơn một chút trong thời gian hiệu chỉnh. Monotonic clock được thiết kế để không đi lùi, nhưng tốc độ có thể chịu điều chỉnh theo semantics nền tảng.

## 13. Leap second và time smear

UTC có cơ chế điều chỉnh liên quan đến leap second để duy trì quan hệ với thời gian quay của Trái Đất. Hệ thống máy tính có thể xử lý theo những cách khác nhau:

- Thể hiện giây nhuận theo cách hệ thống hỗ trợ.
- Lặp hoặc điều chỉnh một khoảng thời gian.
- Dùng time smear, phân tán hiệu chỉnh trên một khoảng dài hơn.
- Dựa vào time service và clock model của nhà cung cấp.

Vì cách xử lý có thể khác, không nên giả định mọi máy có cùng biểu diễn cho giây nhuận tại cùng thời điểm. Hệ thống phân tán cần biết chính sách đồng bộ của các node nếu timestamp có yêu cầu chính xác cao.

Đối với đo duration trong một process, monotonic clock thường giúp tránh các vấn đề do wall-clock leap adjustment.

## 14. Timeout và deadline nên dùng monotonic clock

Một timeout là khoảng thời gian cho phép chờ. Cách tính an toàn thường là tạo deadline trên monotonic clock rồi mỗi lần kiểm tra tính phần thời gian còn lại:

\[
remaining = deadline - monotonic\_now()
\]

~~~text
deadline = monotonic_now() + timeout

while chưa hoàn tất:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        xử lý timeout
        break

    chờ sự kiện với thời gian tối đa remaining
~~~

Nếu dùng wall-clock và đồng hồ bị chỉnh lùi, timeout có thể kéo dài ngoài dự kiến; nếu bị chỉnh tiến, timeout có thể kết thúc sớm.

### 14.1. Truyền deadline thay vì reset timeout

Trong một workflow gồm nhiều bước, hãy truyền deadline chung. Mỗi bước tính remaining từ cùng một mốc monotonic. Nếu mỗi bước tạo timeout mới, tổng thời gian có thể vượt ngân sách end-to-end.

### 14.2. Timeout cần có clock domain rõ

Không truyền một monotonic timestamp qua mạng như thể node khác có thể dùng trực tiếp. Với request phân tán, có thể truyền deadline theo giao thức đã xác định hoặc truyền budget/remaining duration có điều chỉnh theo độ trễ; node nhận cần tạo deadline cục bộ và cân nhắc sai số truyền tải.

## 15. Timer: yêu cầu một sự kiện trong tương lai

Timer cho phép runtime hoặc hệ điều hành thông báo khi một thời hạn đến. Timer có thể được dùng cho:

- Timeout một thao tác.
- Retry sau backoff.
- Chạy tác vụ định kỳ.
- Debounce/throttle.
- Đánh thức worker.
- Hẹn thời điểm phát một sự kiện.

Timer thường chỉ xác định thời điểm sớm nhất hoặc deadline mà sự kiện đủ điều kiện xảy ra. Callback có thể được thực thi muộn do scheduler, event loop, tải CPU hoặc các callback trước đó.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant T as Timer subsystem
    participant S as Scheduler / event loop
    A->>T: Đăng ký timer tại deadline
    Note over T: Thời hạn đến
    T->>S: Đưa callback vào hàng đợi
    Note over S: Có thể đang bận xử lý việc khác
    S-->>A: Chạy callback khi được lập lịch
~~~

Vì vậy, phải phân biệt **timer expiration** với **callback dispatch time**. Timer hết hạn không đồng nghĩa code ứng dụng chạy đúng tại thời điểm đó.

## 16. Timer resolution và timer accuracy

Timer có thể nhận thời lượng rất nhỏ nhưng nền tảng không nhất thiết đánh thức ứng dụng với độ chính xác tương ứng. Các yếu tố ảnh hưởng:

- Resolution/granularity của timer subsystem.
- Clock source và cách kernel cập nhật thời gian.
- Tickless hoặc tick-based scheduling.
- Scheduler latency và độ ưu tiên thread.
- Event loop đang xử lý callback khác.
- CPU power state, virtualization và tải hệ thống.
- Timer coalescing để tiết kiệm năng lượng.

Nếu yêu cầu thời gian thực nghiêm ngặt, cần nền tảng và cấu hình real-time phù hợp; timer API thông thường không tự bảo đảm hard real-time deadline.

### 16.1. Timer coalescing

Hệ điều hành có thể gom các timer gần nhau để đánh thức CPU ít lần hơn, giảm tiêu thụ điện. Điều này hữu ích với workload không cần độ chính xác cao, nhưng có thể làm callback chạy muộn trong một cửa sổ cho phép.

Nếu ứng dụng cần độ trễ thấp, phải hiểu timer slack/tolerance và cấu hình phù hợp, đồng thời đo thực tế dưới tải.

## 17. Relative timer và absolute timer

- **Relative timer:** đặt khoảng thời gian tính từ hiện tại, ví dụ “sau 500 ms”.
- **Absolute timer:** đặt một mốc thời gian cụ thể trên clock được chọn, ví dụ “khi monotonic clock đạt T”.

Relative timer thuận tiện cho một lần chờ. Absolute timer hữu ích cho lịch định kỳ vì mỗi lần chạy có thể dựa trên mốc dự kiến, không phụ thuộc thời điểm callback trước thực sự chạy.

### 17.1. Sai số tích lũy khi lặp sleep tương đối

Mẫu:

~~~text
while running:
    do_work()
    sleep(period)
~~~

Nếu do_work mất 20 ms và sleep 100 ms, chu kỳ thực tế gần 120 ms cộng thêm scheduler delay. Sai số tích lũy theo từng vòng.

Mẫu dựa trên deadline tuyệt đối:

~~~text
next_deadline = monotonic_now()

while running:
    next_deadline += period
    do_work()
    sleep_until(next_deadline)
~~~

Mốc kế tiếp không bị dời theo thời điểm callback chạy muộn. Tuy nhiên, nếu công việc kéo dài quá nhiều chu kỳ, chương trình cần chính sách catch-up hoặc skip.

## 18. Xử lý timer trễ: catch-up, skip hay rebase

Khi callback chạy trễ hoặc công việc mất nhiều thời gian hơn chu kỳ, có ba chính sách thường gặp:

| Chính sách | Hành vi | Tác động |
| --- | --- | --- |
| **Catch-up** | Chạy bù các lần bị lỡ. | Có thể tạo burst công việc và làm hệ thống càng trễ. |
| **Skip** | Bỏ qua các tick đã lỡ, chỉ chạy tick kế tiếp còn phù hợp. | Tránh backlog nhưng bỏ một số lần cập nhật. |
| **Rebase** | Đặt lịch tiếp theo từ thời điểm hiện tại. | Tránh chạy bù nhưng có thể làm lịch trôi pha. |

Ví dụ, tác vụ cập nhật dashboard mỗi giây có thể chọn skip; tác vụ cần xử lý từng kỳ dữ liệu có thể cần catch-up hoặc lưu backlog; tác vụ định kỳ không cần giữ pha có thể rebase.

Chính sách phải phù hợp ý nghĩa nghiệp vụ. Không có một lựa chọn đúng cho mọi timer.

## 19. Sleep và scheduler

Sleep thường yêu cầu thread không được chạy trước một khoảng thời gian tối thiểu hoặc cho tới một deadline, theo semantics API. Khi thời gian chờ kết thúc, thread trở thành runnable; scheduler vẫn quyết định khi nào thread thực sự được chạy.

Do đó:

- Sleep 100 ms không bảo đảm thread chạy đúng ở mốc 100 ms.
- Thread có thể thức dậy muộn do CPU bận hoặc độ ưu tiên thấp.
- Sleep có thể bị ngắt hoặc hủy tùy API.
- Một số API trả về thời gian còn lại hoặc trạng thái interrupted.
- Busy-wait có thể giảm latency trong trường hợp đặc biệt nhưng tiêu thụ CPU và gây ảnh hưởng các task khác.

Nếu cần chờ một sự kiện, nên dùng primitive chờ phù hợp thay vì sleep polling liên tục. Nếu cần deadline, tính remaining trên monotonic clock sau mỗi lần thức dậy.

## 20. CPU profiling: wall time và CPU time

Để hiểu hiệu năng, thường cần đo cả elapsed time lẫn CPU time:

\[
CPU\ utilization \approx \frac{process\ CPU\ time}{wall\ elapsed\ time}
\]

Với một process đơn luồng trên một lõi, tỷ lệ có thể gần 100% khi CPU-bound. Với nhiều thread chạy song song trên nhiều lõi, tỷ lệ có thể vượt 100% nếu biểu diễn theo cách “một lõi = 100%”.

Ví dụ:

| Đo lường | Giá trị |
| --- | ---: |
| Wall-clock elapsed | 4 giây |
| Process CPU time | 6 giây |
| CPU utilization theo một lõi = 100% | 150% |

Điều này có thể xảy ra khi trung bình khoảng 1,5 lõi được sử dụng trong 4 giây.

### 20.1. Diễn giải chênh lệch

- Wall time cao, CPU time thấp: có thể đang chờ I/O, lock, queue hoặc timer.
- Wall time cao, CPU time cao: có thể compute-bound hoặc đang chạy nhiều công việc CPU.
- CPU time tăng nhưng throughput không tăng: có thể có contention, retry, busy-wait hoặc công việc dư thừa.
- Một thread CPU time cao: có thể có bottleneck tuần tự dù tổng CPU còn dư.

Đo CPU time không thay thế profiling theo stack, lock wait, I/O wait hoặc scheduler trace.

## 21. Thời gian trong máy ảo và container

Máy ảo có thể nhận clock từ hypervisor; guest clock có thể bị ảnh hưởng bởi pause/resume, migration, CPU scheduling và cấu hình time synchronization. Một khoảng guest không được chạy có thể làm wall-clock, monotonic và timer quan sát được khác nhau tùy cơ chế ảo hóa.

Container thường chia sẻ kernel và clock domain của host, nhưng có thể có namespace hoặc chính sách tài nguyên riêng. CPU quota có thể làm thread runnable nhưng không được cấp CPU liên tục; timer vẫn hết hạn nhưng callback bị trễ vì scheduler quota.

Không nên giả định CPU time, wall-clock và timer behavior trong container giống hệt môi trường máy vật lý không giới hạn. Khi đo hiệu năng, ghi nhận CPU quota, cgroup limits, VM configuration và trạng thái host.

## 22. Thời gian trong hệ thống phân tán

Mỗi máy có clock riêng. Dù các máy được đồng bộ bằng NTP/PTP, vẫn có skew và sai số. Timestamp từ hai node không luôn cho biết chính xác thứ tự sự kiện nếu khoảng cách thời gian nhỏ hơn sai số đồng bộ.

Ví dụ:

- Node A ghi event lúc 10:00:00.100.
- Node B ghi event lúc 10:00:00.090.

Không thể chỉ dựa vào hai timestamp để kết luận B xảy ra trước A nếu clock của B có thể lệch 30 ms.

### 22.1. Wall-clock không phải thứ tự nhân quả

Timestamp hỗ trợ tìm kiếm và tương quan, nhưng không thay thế quan hệ nhân quả. Để xác định thứ tự trong một luồng nghiệp vụ, có thể dùng:

- Sequence number do một nguồn phát hành.
- Version tăng đơn điệu của một đối tượng.
- Causal metadata hoặc vector clock trong hệ thống phù hợp.
- Logical clock như Lamport clock.
- Acknowledgment và protocol ordering.

Monotonic clock cục bộ hữu ích cho timeout của một node nhưng không thể so sánh trực tiếp giữa node khác.

### 22.2. Truyền deadline qua mạng

Không nên gửi raw monotonic timestamp của client để server trừ với monotonic clock riêng. Có thể gửi deadline wall-clock kèm giả định sai số đồng bộ, hoặc gửi budget còn lại và giảm trừ thời gian truyền/queue theo chính sách giao thức.

Server cần giới hạn ngân sách theo chính sách của chính nó; không nên tin mù quáng deadline do client gửi vì client có thể sai clock hoặc cố tình gửi giá trị quá lớn.

## 23. Chọn clock cho từng tình huống

| Tình huống | Clock nên cân nhắc | Lý do |
| --- | --- | --- |
| Timestamp log/audit | Wall-clock UTC | Cần liên hệ sự kiện với lịch. |
| Đo latency một request | Monotonic | Không bị sai bởi wall-clock step. |
| Timeout chờ socket | Monotonic/deadline API | Tính thời gian còn lại ổn định hơn. |
| Đo CPU của process | Process CPU clock | Đo lượng CPU đã tiêu thụ. |
| Đo CPU của một worker | Thread CPU clock nếu có | Tách chi phí giữa thread. |
| Lịch chạy theo giờ địa phương | Civil time + timezone | Cần tuân thủ quy tắc lịch địa phương. |
| Timer lặp theo chu kỳ | Monotonic absolute deadline | Hạn chế drift tích lũy. |
| Deadline qua suspend | Clock có semantics bao gồm suspend | Bảo đảm ngân sách thời gian theo yêu cầu. |
| So sánh sự kiện nhiều node | Wall-clock đồng bộ + logical ordering | Timestamp có sai số; cần metadata nhân quả khi cần. |

## 24. Chẩn đoán lỗi về thời gian và timer

Khi timeout quá sớm, quá muộn hoặc timer chạy lệch, hãy kiểm tra:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Đang dùng loại clock nào? | Wall-clock, monotonic, boottime hay CPU time. |
| Hai mốc có cùng clock domain không? | Không trừ timestamp từ hai clock khác nhau. |
| Clock có bị step/slew không? | Kiểm tra NTP, quản trị viên và hypervisor. |
| Clock có tính suspend không? | Đối chiếu semantics của nền tảng. |
| Deadline được tạo một lần hay reset mỗi bước? | Tránh cộng dồn timeout ngoài ý muốn. |
| Timer expiration và callback dispatch cách nhau bao lâu? | Đo scheduler/event-loop latency. |
| Có timer coalescing không? | Kiểm tra tolerance/slack. |
| Thread có được scheduler cấp CPU không? | Xem priority, CPU quota và contention. |
| CPU time có khác wall time nhiều không? | Phân biệt compute và waiting. |
| Các node có clock skew không? | Đánh giá NTP/PTP và sai số đồng bộ. |

### 24.1. Triệu chứng và hướng điều tra

- **Duration âm:** có thể đang dùng wall-clock bị chỉnh lùi.
- **Timeout kéo dài sau khi đổi giờ:** timeout dựa trên wall-clock thay vì monotonic.
- **Timer callback chạy muộn:** scheduler, event loop, CPU quota hoặc timer coalescing.
- **Job định kỳ ngày càng trễ:** lặp sleep tương đối sau khi làm việc.
- **CPU time lớn hơn elapsed time:** nhiều thread có thể chạy song song.
- **Timestamp giữa node đảo thứ tự:** clock skew hoặc độ trễ đồng bộ.
- **Deadline hết sau laptop resume:** clock dùng để tính timeout có thể đã loại trừ suspend.
- **Số nanosecond nhưng phép đo thô:** API có độ phân giải biểu diễn cao hơn clock source thực tế.

## 25. Những nhầm lẫn thường gặp

**“Wall-clock luôn tăng đều.”** Không. Nó có thể bị step hoặc slew bởi đồng bộ và điều chỉnh hệ thống.

**“Monotonic clock cho biết bây giờ là ngày nào.”** Không. Mốc monotonic thường không mang ý nghĩa lịch.

**“Monotonic luôn tính cả thời gian máy ngủ.”** Không. Semantics suspend phụ thuộc clock và nền tảng.

**“CPU time là thời gian người dùng chờ.”** Không. CPU time đo thời gian CPU thực thi, không bao gồm phần lớn thời gian chờ.

**“Process CPU time không thể lớn hơn wall-clock.”** Không. Nhiều thread có thể tích lũy CPU time song song.

**“Clock trả nanosecond thì chính xác tới nanosecond.”** Không. Resolution, precision và accuracy là các thuộc tính khác nhau.

**“Timer hết hạn thì callback chạy ngay.”** Không. Callback còn chờ scheduler hoặc event loop.

**“Sleep 1 giây bảo đảm thread chạy đúng sau 1 giây.”** Không. Thread chỉ trở thành runnable; thời điểm thực sự chạy có thể muộn.

**“Lặp sleep(period) tạo lịch định kỳ chính xác.”** Không. Thời gian làm việc và scheduler delay có thể tích lũy thành drift.

**“Monotonic timestamp có thể gửi sang máy khác để so sánh.”** Không. Mỗi node có clock domain riêng.

**“Timestamp mới hơn luôn có nghĩa sự kiện xảy ra sau.”** Không. Clock skew có thể làm thứ tự wall-clock khác thứ tự nhân quả.

## 26. Tình huống tự kiểm tra

**Tình huống A — Đo latency.** Một request bắt đầu và kết thúc trong cùng process. Nên lấy hiệu hai wall-clock hay monotonic timestamp? **Monotonic**, vì cần đo duration không bị ảnh hưởng bởi bước chỉnh đồng hồ lịch.

**Tình huống B — Timestamp log.** Cần ghi thời điểm người dùng gửi lệnh để đối chiếu với log hệ thống khác. Nên dùng gì? **Wall-clock timestamp**, thường lưu UTC và giữ thông tin cần thiết để trình bày theo timezone.

**Tình huống C — CPU profiling.** Một tác vụ mất 8 giây wall time nhưng chỉ dùng 0,3 giây CPU. Điều đó gợi ý gì? **Phần lớn thời gian là chờ**, chẳng hạn I/O, lock, queue hoặc timer.

**Tình huống D — Multi-thread.** Process chạy 2 giây wall time và có 5 giây process CPU time. Có bất khả thi không? **Không.** Nhiều thread có thể chạy trên nhiều lõi và cộng dồn CPU time.

**Tình huống E — Clock step.** Một chương trình đo duration bằng wall-clock; NTP chỉnh giờ lùi 3 giây. Duration có thể âm hoặc sai không? **Có.** Dùng monotonic clock để đo duration.

**Tình huống F — Suspend.** Laptop ngủ 10 phút. Timeout 5 phút có cần hết hạn khi thức dậy không? **Tùy yêu cầu.** Chọn clock/API có semantics bao gồm suspend nếu deadline tính theo thời gian thực trôi qua.

**Tình huống G — Periodic job.** Công việc mất 30 ms, sau đó sleep 1 giây. Chu kỳ thực tế có thể là bao nhiêu? **Khoảng 1,03 giây cộng scheduler delay**, vì sleep bắt đầu sau khi công việc kết thúc.

**Tình huống H — Timer dispatch.** Timer đặt 100 ms nhưng callback chạy sau 140 ms. Có nhất thiết timer subsystem sai không? **Không.** Callback có thể được dispatch trễ vì scheduler hoặc event loop bận.

**Tình huống I — Distributed logs.** Node B ghi timestamp nhỏ hơn node A 5 ms. Có thể kết luận event B xảy ra trước A không? **Không**, nếu clock skew có thể lớn hơn 5 ms; cần sequence hoặc causal metadata.

**Tình huống J — Deadline qua nhiều service.** Một request có ngân sách 4 giây đi qua ba service. Có nên cấp 4 giây mới cho từng service không? **Không**, nếu đó là deadline end-to-end. Truyền deadline/budget chung và tính phần còn lại.

## 27. Ghi nhớ

**Wall-clock** trả lời sự kiện xảy ra vào thời điểm lịch nào; nó có thể bị điều chỉnh và phù hợp cho timestamp. **Monotonic clock** dùng đo duration và deadline trong cùng clock domain; nó không mang mốc lịch và semantics suspend phụ thuộc nền tảng. **CPU time** đo lượng CPU process/thread thực thi, nên có thể nhỏ hơn wall time khi chờ hoặc lớn hơn wall time khi nhiều thread chạy song song.

Đừng suy ra độ chính xác từ đơn vị nanosecond: resolution, precision, accuracy, stability và jitter khác nhau. Timer expiration cũng khác thời điểm callback được scheduler chạy. Dùng monotonic deadline cho timeout, absolute schedule để hạn chế drift, wall-clock UTC cho timestamp và CPU clock cho profiling. Trong hệ thống phân tán, xét clock skew và dùng sequence/logical ordering khi cần quan hệ nhân quả. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
