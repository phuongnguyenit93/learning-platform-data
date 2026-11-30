# Thời gian CPU, thời gian thực và thời gian chờ

Một thao tác truy vấn dữ liệu mất 800 mili giây chưa chắc đã khiến bộ xử lý (CPU) làm việc liên tục trong 800 mili giây. Chương trình có thể chỉ dùng 20 mili giây CPU để xây dựng yêu cầu và xử lý kết quả, còn phần lớn thời gian dành cho việc chờ cơ sở dữ liệu phản hồi. Ngược lại, một chương trình chạy song song trên bốn lõi có thể sử dụng tổng cộng 2 giây **thời gian CPU** dù người dùng chỉ chờ 0,6 giây.

Để hiểu hiệu năng của một chương trình, cần phân biệt ba khái niệm:

- **Thời gian CPU (CPU time):** thời gian bộ xử lý thực sự thực thi công việc được tính cho một tiến trình hoặc luồng, theo cách đo của hệ điều hành.
- **Thời gian thực hay thời gian trôi qua (real/elapsed/wall-clock time):** khoảng thời gian từ lúc bắt đầu đến lúc kết thúc hoạt động theo đồng hồ đo thời lượng.
- **Thời gian chờ (waiting time):** khoảng thời gian công việc chưa thể tiếp tục thực thi vì đang chờ điều kiện nào đó, chẳng hạn được cấp CPU, dữ liệu từ đĩa hoặc mạng, khóa, bộ hẹn giờ.

Những đại lượng này trả lời **các câu hỏi khác nhau**. Thời gian thực liên quan trực tiếp đến trải nghiệm chờ của người dùng; thời gian CPU giúp ước lượng công sức tính toán; thời gian chờ gợi ý nơi công việc bị trì hoãn. Hiểu đúng chúng là nền tảng cho việc phân tích thuật toán, lập lịch trong hệ điều hành, chẩn đoán ứng dụng mạng và cơ sở dữ liệu, cũng như thiết kế hệ thống có hiệu năng và độ tin cậy tốt.

> **Lưu ý về thuật ngữ:** Trong bài này, “thời gian thực” có nghĩa là **real time** trong kết quả đo thời lượng của một lệnh (elapsed/wall-clock time). Khái niệm này khác với **hệ thống thời gian thực (real-time systems)**, nơi tính đúng đắn còn phụ thuộc việc hoàn thành trước một hạn chót (deadline).

## 1. Ba cách nhìn về cùng một công việc

Hãy xét chức năng “xem lịch sử đơn hàng”. Một yêu cầu có thể gồm:

1. CPU kiểm tra tham số: 5 ms.
2. Gửi truy vấn rồi chờ cơ sở dữ liệu: 40 ms.
3. CPU xử lý kết quả: 10 ms.
4. Gọi dịch vụ khác rồi chờ mạng: 60 ms.
5. CPU tạo phản hồi: 15 ms.

Trong **ví dụ đơn giản hóa**, các bước diễn ra tuần tự trên một luồng, không có chờ lập lịch đáng kể và không có công việc nào chồng lấp:

| Giai đoạn | Thời lượng | Có tiêu thụ CPU của chương trình? |
| --- | ---: | --- |
| Kiểm tra tham số | 5 ms | Có |
| Chờ truy vấn DB | 40 ms | Hầu như không, nếu gọi chặn và luồng được ngủ |
| Xử lý kết quả | 10 ms | Có |
| Chờ dịch vụ qua mạng | 60 ms | Hầu như không |
| Tạo phản hồi | 15 ms | Có |
| **Tổng** | **130 ms** | **30 ms CPU, 100 ms chờ** |

Đối với trường hợp này:

\[
T_{\text{elapsed}}=5+40+10+60+15=130\ \mathrm{ms}
\]

\[
T_{\text{CPU}}=5+10+15=30\ \mathrm{ms}
\]

\[
T_{\text{wait}}=40+60=100\ \mathrm{ms}
\]

Đây là một cách phân tích **theo dòng thời gian tuần tự lý tưởng**. Trong hệ thống thật, thời gian xử lý có thể chồng lấp giữa nhiều luồng, nhiều tiến trình và các thiết bị; có thể còn chờ được lập lịch, đồng bộ, cấp phát tài nguyên hoặc xử lý ở các dịch vụ khác. Vì vậy, không nên áp dụng phép trừ `elapsed - CPU` như một định nghĩa tổng quát cho “thời gian chờ I/O”.

### 1.1. Sơ đồ thời gian

```text
Thời điểm (ms)
0      5               45        55                        115          130
| CPU  |    chờ DB       |   CPU   |       chờ mạng            |     CPU      |
|  5   |       40        |    10   |           60              |      15      |

Elapsed time: từ 0 đến 130 ms
CPU time: 5 + 10 + 15 = 30 ms
Thời gian chờ được mô tả: 40 + 60 = 100 ms
```

Nếu chỉ nhìn thời gian thực 130 ms, ta chưa biết phải tối ưu mã tính toán hay truy vấn dữ liệu. Nếu chỉ nhìn thời gian CPU 30 ms, ta cũng không biết người dùng đã chờ bao lâu. **Hai phép đo bổ sung thông tin cho nhau.**

## 2. Thời gian thực (elapsed/wall-clock time)

### 2.1. Định nghĩa

Thời gian thực là khoảng thời gian mà đồng hồ ghi nhận giữa hai mốc:

\[
T_{\text{elapsed}}=t_{\text{end}}-t_{\text{start}}.
\]

Đơn vị thường gặp: giây (s), mili giây (ms), micro giây (µs), nano giây (ns).

Nó bao gồm những khoảng người dùng phải đợi, chẳng hạn:

- CPU thực hiện thuật toán của ứng dụng.
- Luồng chờ CPU khi máy bận.
- Chờ đọc/ghi tệp, bộ nhớ ngoài và hệ thống tệp.
- Chờ mạng, máy chủ hoặc cơ sở dữ liệu trả lời.
- Chờ khóa, hàng đợi, bộ hẹn giờ, tác vụ khác.
- Các trì hoãn do môi trường chạy hoặc trình lập lịch.

**Thời gian thực đo thời lượng hoàn thành**, không cho biết bộ phận nào đã gây ra khoảng thời gian đó.

### 2.2. Chọn đồng hồ đo đúng mục đích

Để tính thời lượng thực thi trong chương trình, nên dùng **đồng hồ đơn điệu (monotonic clock)** hoặc bộ đếm thời gian chuyên đo hiệu năng. Đồng hồ lịch (wall-clock calendar time) có thể bị điều chỉnh khi đồng bộ giờ, sửa giờ hệ thống hoặc thay đổi cấu hình.

Ví dụ Python:

```python
from time import perf_counter

start = perf_counter()
# Thực hiện công việc cần đo...
end = perf_counter()

elapsed_seconds = end - start
print(f"Elapsed: {elapsed_seconds:.6f} s")
```

`time.perf_counter()` phù hợp để đo các khoảng thời gian ngắn; trong Python, đồng hồ này có độ phân giải cao và dùng cơ chế đơn điệu. Không nên dùng thời điểm lịch `time.time()` làm chuẩn đo thời lượng khi độ tin cậy của kết quả đo quan trọng.

Trong JavaScript chạy ở môi trường hỗ trợ Web Performance API, có thể dùng `performance.now()` để lấy mốc thời gian có độ phân giải cao và mang tính đơn điệu. Không nhất thiết so sánh trực tiếp các giá trị mốc của hai tiến trình hoặc hai máy khác nhau.

### 2.3. “Real time” trong lệnh `time`

Khi dùng tiện ích đo thời gian trên hệ Unix/Linux:

```bash
/usr/bin/time -f 'real=%e s, user=%U s, sys=%S s' python app.py
```

Một kết quả **minh họa** có thể là:

```text
real=0.82 s, user=0.06 s, sys=0.02 s
```

Ở đây, `real` gần 820 ms từ khi lệnh bắt đầu đến khi kết thúc. Phần `user + sys` gần 80 ms thời gian CPU được hệ thống ghi nhận. **Không thể khẳng định chính xác 740 ms còn lại đều là chờ mạng hay đĩa**: cần thêm công cụ quan sát để biết nguyên nhân.

Tùy hệ điều hành và bản tiện ích `time`, cú pháp lệnh và cách thu thập số liệu có thể khác nhau. Đặc biệt, `/usr/bin/time -f` là cú pháp của GNU time, không phải mọi hệ Unix đều hỗ trợ.

## 3. Thời gian CPU (CPU time)

### 3.1. CPU time đo điều gì?

CPU time là khoảng thời gian CPU được ghi nhận đã thực thi công việc của một **luồng** hoặc **tiến trình**. Thường có hai thành phần:

- **User CPU time:** thời gian CPU chạy mã ở chế độ người dùng, bao gồm việc thực thi phần tính toán, thuật toán và các thư viện trong tiến trình.
- **System CPU time:** thời gian CPU thực thi mã nhân hệ điều hành thay mặt cho tiến trình, ví dụ một phần công việc liên quan lời gọi hệ thống.

Với một phạm vi đo nhất định:

\[
T_{\text{CPU}}=T_{\text{user}}+T_{\text{system}}.
\]

Giá trị này không phải “phần trăm CPU đang sử dụng”. **CPU time là một lượng thời gian tích lũy; CPU utilization là tỉ lệ sử dụng CPU trong một khoảng quan sát.**

### 3.2. Một luồng so với nhiều luồng

Giả sử một tiến trình chạy **một luồng tính toán** gần như liên tục trong 1 giây. Kết quả có thể xấp xỉ:

- `elapsed ≈ 1.0 s`
- `CPU ≈ 1.0 s`

Nếu tiến trình dùng **bốn luồng** chạy song song trên bốn lõi trong 1 giây, hệ điều hành có thể ghi nhận:

- `elapsed ≈ 1.0 s`
- `process CPU ≈ 4.0 s`

Lý do là CPU time ở cấp tiến trình thường **cộng thời gian thực thi của tất cả các luồng**. Hai luồng chạy đồng thời trong 100 ms đóng góp khoảng 200 ms CPU time tổng cộng. Vì thế:

> **CPU time cấp tiến trình có thể lớn hơn elapsed time khi các luồng chạy đồng thời trên nhiều lõi.**

Không nên kết luận một phép đo bị sai chỉ vì thấy `CPU time > elapsed time`. Hãy kiểm tra phạm vi thống kê: *một luồng, một tiến trình, hay cả cây tiến trình*.

### 3.3. CPU không chạy không đồng nghĩa chương trình đã kết thúc

Khi luồng yêu cầu dữ liệu từ mạng theo cách chặn, hệ điều hành có thể đưa nó sang trạng thái ngủ/chờ và cấp CPU cho tiến trình khác. Luồng vẫn đang có công việc chưa xong, nhưng **không tích lũy CPU time đáng kể trong thời gian ngủ**.

Điều này là lý do một yêu cầu mất vài giây có thể chỉ tiêu thụ vài chục mili giây CPU của chính tiến trình yêu cầu. Trong lúc đó, CPU của **máy chủ ở đầu kia** có thể đang xử lý yêu cầu; thời gian CPU ấy không được tính vào CPU time của tiến trình cục bộ.

### 3.4. Đo CPU time trong Python

Python cung cấp các đồng hồ hữu ích:

```python
import time

start_elapsed = time.perf_counter()
start_cpu = time.process_time()

# Thực hiện tác vụ cần đo
time.sleep(0.25)

elapsed = time.perf_counter() - start_elapsed
cpu = time.process_time() - start_cpu

print(f"Elapsed: {elapsed:.4f} s")
print(f"CPU:     {cpu:.4f} s")
```

Khi chạy ví dụ, `elapsed` thường xấp xỉ hoặc lớn hơn 0,25 giây, còn `CPU` thường nhỏ vì `time.sleep` cho tiến trình ngừng thực thi để chờ bộ hẹn giờ. **Số đo thực tế phụ thuộc hệ điều hành và tải máy**.

- `time.process_time()` đo tổng thời gian CPU của tiến trình hiện tại; không tính thời gian ngủ và không cộng CPU của tiến trình con.
- `time.thread_time()`, trên nền tảng hỗ trợ, đo CPU time của luồng hiện tại.
- `time.perf_counter()` đo thời lượng thực tế trôi qua, bao gồm cả khoảng chờ.

Đừng cộng `process_time` của hai đoạn đo khác phạm vi rồi so trực tiếp với một `elapsed` khác. Mốc bắt đầu/kết thúc và phạm vi (luồng, tiến trình, request) phải rõ ràng.

## 4. Thời gian chờ: chờ điều gì?

Cụm từ **waiting time** có nhiều ý nghĩa tùy bối cảnh. Khi phân tích hiệu năng, cần nói rõ đang xét loại chờ nào.

| Loại chờ | Tình huống ví dụ | Tín hiệu quan sát hữu ích |
| --- | --- | --- |
| **Chờ CPU (ready-queue wait)** | Luồng đã sẵn sàng chạy nhưng lõi CPU đang bận | Run-queue latency, scheduling delay |
| **Chờ I/O** | Đọc đĩa, đợi dữ liệu trả về từ socket | I/O latency, số I/O đang chờ, tracing |
| **Chờ mạng/dịch vụ ngoài** | Gọi HTTP đến API khác và đợi phản hồi | Span của lời gọi, DNS/connect/TTFB |
| **Chờ khóa/đồng bộ** | Hai luồng tranh chấp mutex hoặc semaphore | Lock contention, blocked threads |
| **Chờ hàng đợi** | Request đến nhưng phải đợi worker xử lý | Queue depth, queue latency |
| **Chờ bộ hẹn giờ** | `sleep`, rate limit hoặc backoff | Traces, timer duration |
| **Chờ cấp tài nguyên** | Pool kết nối DB đã hết, phải đợi kết nối | Pool wait, active/idle connections |
| **Chờ do giới hạn tài nguyên** | Tiến trình/container bị quota CPU giới hạn | CPU throttling, quota metrics |

Các khoảng chờ có thể **lồng nhau hoặc chồng lấp** khi hệ thống dùng nhiều luồng, bất đồng bộ và các dịch vụ phân tán. Không cộng tùy ý tất cả span chờ vào elapsed time của một yêu cầu; tổng các khoảng con có thể vượt thời lượng thực vì chúng xảy ra đồng thời.

### 4.1. Chờ trong lý thuyết lập lịch CPU

Trong bài toán lập lịch tiến trình, **waiting time** thường được định nghĩa chặt chẽ là **thời gian một tiến trình ở hàng đợi sẵn sàng (ready queue), chờ được CPU cấp lượt chạy**. Nó khác với thời gian tiến trình bị chặn để chờ I/O.

Với mô hình đơn giản trong đó mỗi tiến trình chỉ có **một CPU burst, không có I/O**:

\[
T_{\text{turnaround}}=T_{\text{completion}}-T_{\text{arrival}}
\]

\[
T_{\text{waiting}}=T_{\text{turnaround}}-T_{\text{CPU burst}}.
\]

Nếu tiến trình có I/O hoặc nhiều lần bị chặn, công thức thứ hai **không còn đo riêng thời gian chờ ở ready queue**. Ta phải phân loại các giai đoạn:

\[
T_{\text{turnaround}}
=
T_{\text{running}}
+
T_{\text{ready}}
+
T_{\text{blocked}}
\]

trong một mô hình phân trạng thái không chồng lấp và bỏ qua những trạng thái đặc biệt khác. Ở đây `T_ready` là thời gian chờ CPU, còn `T_blocked` là thời gian đợi sự kiện như I/O.

### 4.2. Ví dụ lập lịch ba tiến trình

Giả sử ba tiến trình xuất hiện ở thời điểm 0, chạy trên **một CPU**, không có I/O; hệ thống dùng **FCFS (First Come, First Served)** và thứ tự là P1, P2, P3.

| Tiến trình | CPU burst | Bắt đầu | Hoàn thành | Waiting time |
| --- | ---: | ---: | ---: | ---: |
| P1 | 4 ms | 0 ms | 4 ms | 0 ms |
| P2 | 3 ms | 4 ms | 7 ms | 4 ms |
| P3 | 2 ms | 7 ms | 9 ms | 7 ms |

Thời gian chờ trung bình:

\[
\overline{T}_{\text{waiting}}=\frac{0+4+7}{3}=\frac{11}{3}\ \mathrm{ms}\approx 3.67\ \mathrm{ms}.
\]

```text
CPU:
0         4       7     9 ms
|--- P1 ---|-- P2 --| P3 |
P1: ready [0,0]  → waiting 0 ms
P2: ready [0,4]  → waiting 4 ms
P3: ready [0,7]  → waiting 7 ms
```

Đây là waiting time của **lập lịch**. Nó không phải cùng đại lượng với “chờ mạng 60 ms” trong ví dụ truy vấn đơn hàng ở phần đầu.

### 4.3. Nhầm lẫn phổ biến về `iowait`

Trong một số công cụ Linux, chỉ số CPU `iowait` mô tả khoảng thời gian CPU ở trạng thái rỗi trong khi hệ thống có công việc I/O đang chờ, theo cách hạch toán của nhân và công cụ. Nó **không phải** tổng thời gian mọi tiến trình đã chờ I/O.

Do đó, không thể nhìn `iowait = 10%` rồi khẳng định “request mất 10% thời gian để chờ đĩa”. Với ứng dụng phân tán, thời gian chờ API từ xa cũng không nhất thiết phản ánh thành chỉ số `iowait` của máy ứng dụng.

## 5. Công thức quan hệ giữa CPU, elapsed và wait

### 5.1. Mô hình một luồng tuần tự

Trong mô hình lý tưởng **một luồng, một yêu cầu, không chồng lấp**:

\[
T_{\text{elapsed}}
\approx T_{\text{CPU}}+
T_{\text{wait-ready}}+
T_{\text{wait-blocked}}+
T_{\text{other}}.
\]

`T_other` có thể bao gồm độ trễ đo đạc hoặc các phần chưa được phân loại. Nếu chỉ quan tâm hai nhóm CPU và không CPU, ta có thể ước lượng:

\[
T_{\text{not-running}} \approx T_{\text{elapsed}} - T_{\text{CPU}}.
\]

Nhưng `T_not-running` **không đồng nghĩa** `T_IO`. Phần này có thể gồm chờ mutex, đợi scheduler, `sleep`, hàng đợi hoặc nguyên nhân khác.

### 5.2. Mô hình nhiều luồng hoặc chạy song song

Khi hai tác vụ chạy đồng thời, tổng công CPU của chúng khác thời gian người dùng phải chờ:

```text
Một yêu cầu tạo 2 tác vụ CPU song song trên 2 lõi:

Wall clock:
0 ms                  100 ms
|----------------------|

Worker A: chạy CPU 100 ms
Worker B: chạy CPU 100 ms (cùng khoảng thời gian)

Elapsed ≈ 100 ms
Tổng CPU time ≈ 200 ms
```

Trong trường hợp này:

\[
T_{\text{elapsed}}-T_{\text{CPU}}\approx -100\ \mathrm{ms}.
\]

Kết quả âm không có nghĩa “thời gian chờ âm”. Nó cho thấy **không thể dùng phép trừ đơn giản cho CPU time cộng dồn giữa nhiều luồng**.

Nếu các luồng còn thực hiện I/O song song, tình hình càng cần phân tích theo **đường đi quyết định thời gian hoàn thành (critical path)** thay vì cộng mọi số đo.

### 5.3. Thời gian CPU của ai?

Một lời gọi từ trình duyệt có thể đi qua gateway, ứng dụng, cơ sở dữ liệu và dịch vụ thanh toán. **Thời gian đáp ứng đầu cuối** bao gồm đường đi của yêu cầu qua các thành phần đó, nhưng **CPU time đo tại máy ứng dụng** không bao gồm CPU time của máy DB hay thiết bị mạng.

Khi phân tích hệ thống phân tán, cần ghép thông tin từ trace của yêu cầu với metric ở từng dịch vụ. Cộng CPU time của các dịch vụ cũng không cho ra trực tiếp thời gian chờ mà người dùng cảm nhận.

## 6. CPU-bound và I/O-bound: bài toán bị giới hạn bởi điều gì?

**CPU-bound** nghĩa là hiệu năng của tác vụ chủ yếu bị giới hạn bởi khả năng tính toán của CPU. **I/O-bound** nghĩa là tiến độ chủ yếu phụ thuộc thao tác hoặc dữ liệu từ thiết bị hay dịch vụ vào/ra.

| Đặc điểm | CPU-bound | I/O-bound |
| --- | --- | --- |
| Công việc ví dụ | Mã hóa, xử lý ảnh, mô phỏng, sắp xếp lớn | Truy vấn DB, gọi HTTP, đọc file |
| Tỉ lệ CPU/elapsed trong ví dụ một luồng | Thường tương đối cao | Thường tương đối thấp |
| Nút thắt điển hình | Số phép tính, hiệu quả thuật toán, giới hạn lõi | Latency thiết bị, mạng, truy vấn, pool |
| Cách cải thiện thường gặp | Chọn thuật toán tốt hơn, tận dụng lõi, giảm tính toán | Giảm số chuyến I/O, truy vấn tốt hơn, cache, chồng lấp các công việc độc lập |
| Rủi ro khi tăng concurrency | Tranh chấp CPU, context switch | Quá tải DB/API, queue, timeout |

Đây là cách phân loại **theo nút thắt thực tế**, không phải theo ngôn ngữ lập trình hoặc loại ứng dụng. Một API web có thể CPU-bound nếu nó nén hoặc mã hóa dữ liệu rất nặng. Một chương trình phân tích dữ liệu có thể I/O-bound nếu phải tải hàng terabyte từ lưu trữ chậm.

### 6.1. Ví dụ CPU-bound

```python
from time import perf_counter, process_time

start_wall = perf_counter()
start_cpu = process_time()

result = sum(i * i for i in range(2_000_000))

print("Result:", result)
print("Elapsed:", perf_counter() - start_wall)
print("CPU:", process_time() - start_cpu)
```

Với một tiến trình Python thông thường chạy phép tính trên một luồng, CPU time thường gần elapsed time khi máy không quá bận. Nhưng hiệu năng thực tế vẫn có thể chịu ảnh hưởng từ quản lý bộ nhớ, thu gom rác, cache CPU, trình lập lịch và xung nhịp CPU.

### 6.2. Ví dụ I/O-bound hoặc timer-bound

```python
from time import perf_counter, process_time, sleep

start_wall = perf_counter()
start_cpu = process_time()

sleep(0.3)

print("Elapsed:", perf_counter() - start_wall)
print("CPU:", process_time() - start_cpu)
```

Trong ví dụ này, **chờ bộ hẹn giờ**, không phải I/O, chiếm phần lớn thời gian thực. Kết quả giúp minh họa rằng “CPU thấp nhưng elapsed cao” **không đủ để kết luận tác vụ I/O-bound**.

### 6.3. CPU thấp vẫn có thể là hệ thống đang tắc

Nếu một ứng dụng có CPU chỉ 15% nhưng thời gian đáp ứng rất cao, nguyên nhân có thể là:

- Chờ DB trả truy vấn hoặc chờ lấy kết nối từ pool.
- Chờ khóa ứng dụng hoặc khóa trong cơ sở dữ liệu.
- Chờ hàng đợi do giới hạn số worker.
- Gọi API ngoài mất nhiều thời gian.
- Đang backoff sau lỗi hoặc bị rate limit.

Nâng cấp CPU không nhất thiết cải thiện tình huống này. Cần đo đúng **thành phần thời gian đang chi phối elapsed time**.

## 7. Cách đọc các số đo mà không suy luận sai

Xét ba phép đo **minh họa** sau:

| Tình huống | Elapsed | CPU time | Diễn giải hợp lý ban đầu |
| --- | ---: | ---: | --- |
| A: một luồng tính toán | 1,20 s | 1,12 s | Phần lớn thời gian đang chạy CPU |
| B: một luồng gọi dịch vụ | 1,20 s | 0,06 s | Nhiều thời gian không dùng CPU; cần phân loại nguồn chờ |
| C: xử lý song song | 0,80 s | 2,60 s | Nhiều luồng/lõi đã dùng CPU đồng thời |

Không thể kết luận B **chắc chắn** đang chờ mạng, hay C **chắc chắn** sử dụng đúng bốn lõi, nếu không có thêm số liệu.

### 7.1. Tỉ lệ CPU/elapsed hữu ích khi nào?

Một cách ước lượng mức sử dụng lõi CPU trung bình của tiến trình trong khoảng đo là:

\[
U_{\text{cores}}=\frac{\Delta T_{\text{process CPU}}}{\Delta T_{\text{elapsed}}}.
\]

Ví dụ `2,6 / 0,8 = 3,25` nghĩa là **trung bình tương đương 3,25 lõi CPU chạy đủ tải** trong khoảng đó, nếu số liệu là CPU time của cùng tiến trình, đo cùng thời đoạn và hệ thống ghi nhận đúng.

Nếu máy có 8 lõi logic và muốn biểu diễn **tỉ lệ của toàn bộ năng lực 8 lõi**:

\[
U_{\text{normalized}}=\frac{\Delta T_{\text{process CPU}}}{8\cdot\Delta T_{\text{elapsed}}}\times 100\%.
\]

Với ví dụ trên, kết quả gần `40,6%` của 8 lõi logic. Tuy nhiên, công cụ như `top`, `ps` hoặc công cụ container có thể dùng quy ước phần trăm khác nhau. Vì vậy phải **đọc định nghĩa metric**, nhất là khi có CPU quota, cgroup, hyperthreading hoặc giới hạn VM.

### 7.2. Tại sao CPU cao không phải lúc nào cũng là lỗi?

CPU cao có thể hoàn toàn bình thường nếu hệ thống đang làm đúng một tác vụ tính toán nặng và đạt mục tiêu tốc độ. Ngược lại, CPU thấp không bảo đảm trải nghiệm tốt nếu phần lớn yêu cầu tắc ở DB.

Cần đánh giá đồng thời:

- **Latency:** thời gian hoàn thành của từng yêu cầu.
- **Throughput:** số yêu cầu hoàn thành mỗi đơn vị thời gian.
- **CPU time và utilization:** tài nguyên tính toán đã sử dụng.
- **Queue depth, wait time, số kết nối:** dấu hiệu ùn tắc.
- **Error rate và timeout:** ảnh hưởng đến độ tin cậy.
- **Workload:** số lượng và loại yêu cầu trong thời điểm đo.

## 8. Từ thời gian chờ đến thời gian đáp ứng

### 8.1. Response time của ứng dụng không chỉ là CPU

Với một yêu cầu HTTP, thời gian người dùng quan sát có thể bao gồm:

```mermaid
flowchart LR
    U["Trình duyệt"] --> N1["DNS / mạng / TLS"]
    N1 --> Q["Hàng đợi tại máy chủ"]
    Q --> APP["Ứng dụng: CPU + chờ"]
    APP --> DB["DB / dịch vụ ngoài"]
    DB --> APP
    APP --> N2["Truyền phản hồi"]
    N2 --> U
```

Một trace phân tán có thể chỉ ra các bước tiêu tốn thời gian thực. Nhưng các span có thể **lồng nhau**; nếu một span “xử lý request” dài 120 ms chứa span “gọi DB” dài 80 ms, cộng thành 200 ms là tính trùng.

### 8.2. Phần nào nằm trên đường găng?

Giả sử sau khi chuẩn bị dữ liệu 20 ms CPU, ứng dụng gọi **hai dịch vụ độc lập** song song:

- Dịch vụ A hoàn thành sau 80 ms.
- Dịch vụ B hoàn thành sau 120 ms.
- CPU ghép kết quả thêm 10 ms.

Nếu chúng thực sự bắt đầu cùng lúc, chờ cả hai và bỏ qua overhead:

\[
T_{\text{elapsed}}\approx 20+\max(80,120)+10=150\ \mathrm{ms}.
\]

Nếu gọi tuần tự:

\[
T_{\text{elapsed}}\approx 20+80+120+10=230\ \mathrm{ms}.
\]

Tổng thời lượng của hai lời gọi là 200 ms trong **cả hai trường hợp**, nhưng elapsed time khác nhau do cách chồng lấp công việc. Đây là lý do phải xem **đồ thị phụ thuộc và critical path** khi tối ưu hệ thống bất đồng bộ.

### 8.3. Concurrency và parallelism khác nhau

- **Concurrency (đồng thời về tiến độ):** có thể xử lý nhiều công việc xen kẽ, ví dụ một event loop phục vụ nhiều socket khi chờ mạng.
- **Parallelism (song song về thực thi):** có nhiều công việc thực sự chạy cùng lúc trên nhiều lõi hoặc bộ xử lý.

Concurrency thường giúp **tận dụng khoảng chờ**; parallelism có thể tăng khả năng hoàn thành phần tính toán. Nhưng thêm concurrency không làm một yêu cầu mạng đơn lẻ tự nhanh hơn và có thể tạo thêm hàng đợi nếu quá nhiều yêu cầu cùng dồn vào dịch vụ ngoài.

## 9. Hàng đợi và độ trễ: vì sao tải cao làm thời gian chờ tăng?

Giả sử một máy chủ có khả năng xử lý một yêu cầu CPU trong 10 ms. Khi lưu lượng yêu cầu đến tăng gần năng lực tối đa, các yêu cầu có thể phải **đợi lượt**, dù thời gian CPU cần cho từng yêu cầu vẫn là 10 ms.

Các thành phần đáng quan sát:

- **Service time:** thời gian tài nguyên phục vụ một công việc.
- **Queue waiting time:** thời gian công việc ở hàng đợi trước khi được phục vụ.
- **Response/sojourn time:** thời gian kể từ khi công việc đến đến khi hoàn tất, trong mô hình hàng đợi đó.

Với một hàng đợi đơn giản không bị chồng lấp:

\[
T_{\text{response}}=T_{\text{queue}}+T_{\text{service}}.
\]

Một hệ thống web thật thường gồm **nhiều hàng đợi nối tiếp**: gateway, worker pool, kết nối DB, message broker, dịch vụ phụ thuộc.

### 9.1. Little's Law

Trong hệ thống ổn định ở trạng thái dài hạn, **Little's Law** liên hệ số công việc trung bình trong hệ thống, tốc độ đến/hoàn thành và thời gian trung bình trong hệ thống:

\[
L=\lambda W.
\]

Ở đây:

- `L`: số công việc trung bình đang ở trong hệ thống.
- `λ`: tốc độ công việc đến/hoàn thành trung bình khi ổn định, ví dụ request/giây.
- `W`: thời gian trung bình một công việc ở trong hệ thống, ví dụ giây.

Ví dụ một dịch vụ ổn định hoàn thành 20 request/giây, mỗi request ở hệ thống trung bình 0,2 giây:

\[
L=20\times 0,2=4\ \text{request}.
\]

Nghĩa là trung bình có khoảng bốn request đang tồn tại trong phạm vi được đo, **không phải** bốn lõi CPU đang bận. Các request có thể đồng thời chờ mạng/DB.

Công thức không tự cho biết nguyên nhân chờ và không thể áp dụng tùy tiện cho giai đoạn ngắn khi lưu lượng đang tăng hoặc hàng đợi chưa ổn định.

### 9.2. Độ trễ đuôi (tail latency)

Giá trị trung bình có thể che giấu một nhóm yêu cầu chậm nghiêm trọng. Vì vậy, hệ thống thường theo dõi:

- **p50:** phân vị 50 của thời gian đáp ứng.
- **p95:** khoảng 95% mẫu có thời gian đáp ứng không vượt quá giá trị này, tùy cách tính phân vị.
- **p99:** nhấn mạnh nhóm yêu cầu chậm nhất ở phía đuôi phân phối.

Một lỗi tranh chấp khóa, một truy vấn DB chậm hoặc một hàng đợi đột biến có thể làm p99 tăng mạnh ngay cả khi CPU time trung bình thay đổi ít. Độ tin cậy của dịch vụ cũng phụ thuộc việc đáp ứng các ngưỡng thời gian đã cam kết, không chỉ trả kết quả đúng.

## 10. Đo lường và phân tích trong thực tế

### 10.1. Cấp độ đo: hàm, tiến trình, yêu cầu và toàn hệ thống

| Cấp đo | Công cụ/kỹ thuật tham khảo | Đọc được gì? |
| --- | --- | --- |
| Một đoạn mã | `perf_counter`, `performance.now` | Elapsed của đoạn mã |
| Luồng | `thread_time`, thread profiler | CPU time của luồng |
| Tiến trình | `process_time`, `time`, process monitor | CPU time, bộ nhớ và tài nguyên theo tiến trình |
| Hệ điều hành | `top`, `pidstat`, `vmstat`, `iostat` | Mức tải CPU, lịch chạy, đĩa, hàng đợi |
| API/service | Request metrics, log có thời lượng, profiler | Latency, throughput, error rate |
| Nhiều dịch vụ | Distributed tracing | Quan hệ và đường đi thời gian giữa các lời gọi |

Không công cụ nào đo được **mọi loại chờ** chỉ từ một con số. Muốn phân biệt I/O wait với lock contention, cần thêm dữ liệu về trạng thái luồng, span, pool, trace hệ thống hoặc profiler.

### 10.2. Ví dụ dùng GNU time

```bash
/usr/bin/time -f 'real=%e user=%U sys=%S maxrss=%MKB' \
  python worker.py
```

Các trường:

- `real`: elapsed time (giây).
- `user`: CPU time ở user mode (giây).
- `sys`: CPU time ở kernel mode (giây).
- `maxrss`: dung lượng bộ nhớ thường trú cực đại (đơn vị báo cáo của GNU time trên Linux thường là KiB).

Ví dụ đầu ra **giả định**:

```text
real=2.10 user=0.45 sys=0.05 maxrss=53248KB
```

Tổng CPU khoảng 0,50 giây trong 2,10 giây elapsed. Bước tiếp theo là kiểm tra process có chủ yếu ngủ/chờ, bị scheduler trì hoãn, hay chạy nhiều tác vụ khác nhau. Chỉ bằng phép đo này chưa biết chính xác 1,60 giây còn lại nằm ở loại chờ nào.

### 10.3. Khi cần đo từng giai đoạn của một API

Có thể chèn mốc thời gian vào những bước có ý nghĩa:

```python
from time import perf_counter

def load_order(repo, order_id):
    start = perf_counter()

    order = repo.find_by_id(order_id)
    after_db = perf_counter()

    response = {
        "id": order.id,
        "total": order.total_vnd
    }
    end = perf_counter()

    return response, {
        "db_call_elapsed_ms": (after_db - start) * 1000,
        "response_build_elapsed_ms": (end - after_db) * 1000,
        "total_elapsed_ms": (end - start) * 1000,
    }
```

Ví dụ giả định `repo.find_by_id` là thao tác đồng bộ. “DB call elapsed” **bao gồm cả những việc bên trong thư viện driver**, cấp kết nối, truyền qua mạng và xử lý của DB; nó không tự động chỉ là “thời gian CPU của DB”.

Trong hệ thống sản xuất, nên có log/tracing với ID yêu cầu để ghép các giai đoạn và đo sự chậm trễ mà không để lộ dữ liệu nhạy cảm trong log.

### 10.4. Biểu diễn thời gian bằng đơn vị phù hợp

| Đại lượng | Ví dụ | Cách hiểu |
| --- | --- | --- |
| 0,0005 s | 0,5 ms | Thao tác ngắn |
| 0,075 s | 75 ms | Độ trễ đáng chú ý trong một luồng tương tác |
| 0,8 s | 800 ms | Có thể ảnh hưởng rõ đến trải nghiệm người dùng |
| 3,2 s CPU | CPU 3,2 giây | Có thể đã chạy song song trên nhiều lõi |
| 90% CPU | Tỉ lệ sử dụng | Không phải một thời lượng; phải biết mẫu số và khoảng đo |

Các con số trong bảng chỉ để luyện **đọc đơn vị**, không phải ngưỡng hiệu năng chuẩn cho mọi ứng dụng. Mục tiêu độ trễ phải xuất phát từ đặc tính sản phẩm và yêu cầu dịch vụ.

## 11. Cách lựa chọn hướng tối ưu từ kết quả đo

Hãy bắt đầu từ **thời gian đáp ứng và dấu vết của công việc chậm**, sau đó tìm nguyên nhân chi phối.

### 11.1. Khi CPU time cao

Các câu hỏi cần kiểm tra:

- Thuật toán có thực hiện quá nhiều phép tính hay lặp lại cùng kết quả?
- Độ phức tạp có không phù hợp với kích thước dữ liệu (ví dụ duyệt lồng nhau `O(n²)`)?
- Có nhiều lần chuyển kiểu, sao chép dữ liệu hoặc cấp phát bộ nhớ?
- Có thể dùng cache, tính toán tăng dần, xử lý theo lô hoặc cấu trúc dữ liệu tốt hơn?
- Có công việc độc lập có thể chạy song song khi lõi CPU còn khả dụng?

**Ví dụ:** tìm một phần tử bằng cách quét toàn bộ danh sách mất `O(n)` cho mỗi truy vấn; tạo cấu trúc bảng băm có thể giúp truy vấn trung bình gần `O(1)` nếu đặc điểm dữ liệu phù hợp, đổi lại cần bộ nhớ và chi phí xây dựng chỉ mục.

Thay đổi thuật toán có thể giảm **CPU time**, qua đó giảm elapsed time và tăng khả năng phục vụ nhiều yêu cầu.

### 11.2. Khi chờ DB hoặc mạng cao

Hãy quan sát số chuyến gọi, thời lượng mỗi chuyến, thời gian chờ trong pool và phần việc của dịch vụ đích.

Những hướng khả thi:

- Giảm kiểu truy vấn N+1 bằng truy vấn gộp phù hợp.
- Tạo chỉ mục đúng hoặc tối ưu truy vấn sau khi xem kế hoạch thực thi.
- Dùng cache với chính sách hết hạn và nhất quán rõ ràng.
- Gộp các thao tác I/O độc lập, hoặc thực thi bất đồng bộ khi an toàn.
- Đặt timeout, giới hạn concurrency, backpressure và thử lại có kiểm soát.

**Tăng số luồng không tự làm DB nhanh hơn**; nếu tăng quá mức có thể làm pool cạn, tăng cạnh tranh khóa và kéo dài p99.

### 11.3. Khi chờ CPU do hệ thống quá tải

Nếu hàng đợi sẵn sàng dài và có nhiều luồng tranh CPU, có thể:

- Giảm công việc không cần thiết hoặc cải thiện thuật toán.
- Giới hạn số tác vụ CPU đồng thời để tránh chuyển ngữ cảnh quá mức.
- Phân tách công việc nền và công việc cần phản hồi nhanh.
- Tăng năng lực CPU khi kết quả đo chứng minh nhu cầu.
- Kiểm tra giới hạn container CPU hoặc quota có khiến ứng dụng bị throttling không.

Nâng cấp tài nguyên chỉ là một trong nhiều cách. Nếu nút thắt là một khóa toàn cục thì thêm lõi không nhất thiết tăng tốc.

### 11.4. Khi chờ khóa hoặc tài nguyên dùng chung

Đo thời gian đợi mutex, giao dịch DB, pool kết nối hoặc hàng đợi. Có thể giảm phạm vi vùng găng, rút ngắn giao dịch, phân hoạch dữ liệu và giảm tài nguyên chia sẻ. Nhưng tối ưu đồng thời phải giữ đúng tính nhất quán và các bất biến dữ liệu.

## 12. Đo hiệu năng đáng tin cậy: những yếu tố gây nhiễu

Một phép đo duy nhất hiếm khi đủ để kết luận. Những sai số thường gặp:

1. **Warm-up:** JIT, cache và tải thư viện khiến lần chạy đầu khác những lần sau.
2. **Tác vụ nền:** hệ điều hành, phần mềm khác và các tiến trình cạnh tranh tài nguyên.
3. **Thay đổi tải:** dữ liệu hoặc số người dùng không giống nhau giữa hai phép đo.
4. **Mạng và dịch vụ ngoài:** độ trễ có thể biến động không do mã ứng dụng.
5. **Xung nhịp CPU:** turbo boost, tiết kiệm điện và giới hạn nhiệt ảnh hưởng thời lượng.
6. **GC và cấp phát:** các đợt thu gom rác có thể làm latency đột biến.
7. **Độ phân giải đồng hồ:** với thao tác quá ngắn, sai số đọc đồng hồ trở nên đáng kể.
8. **Chi phí quan sát:** profiler hoặc log chi tiết làm thay đổi thời gian chạy.

Một quy trình benchmark tối thiểu:

- Xác định rõ **phạm vi** và **đại lượng** cần so sánh.
- Dùng cùng loại đầu vào, cấu hình và điều kiện tải khi có thể.
- Chạy khởi động phù hợp rồi lặp lại nhiều lần.
- Báo cáo độ phân tán hoặc phân vị, không chỉ một giá trị tốt nhất.
- Ghi thông tin môi trường, phiên bản và cấu hình công cụ.
- Khi tối ưu, đo lại **cả CPU time và elapsed time**, cùng throughput và tỉ lệ lỗi nếu là dịch vụ.

Đừng lấy một số liệu CPU thấp làm lý do kết luận chương trình luôn nhanh; cũng đừng dùng một lần elapsed time tăng để khẳng định thuật toán mới tệ hơn mà chưa xét nhiễu đo.

## 13. Liên hệ với độ tin cậy của phần mềm

Hiệu năng và độ tin cậy có liên hệ trực tiếp:

- **Timeout:** yêu cầu không hoàn thành trước giới hạn có thể bị xem là thất bại, dù tiến trình cuối cùng vẫn làm xong.
- **Retry:** khi nhiều yêu cầu chậm đồng loạt thử lại, lưu lượng tăng thêm có thể làm nghẽn dịch vụ.
- **Queue buildup:** hàng đợi dài gây độ trễ tăng, tiêu thụ bộ nhớ và có thể dẫn đến từ chối phục vụ.
- **Tắc nghẽn lan truyền:** một dịch vụ phụ thuộc chậm khiến các dịch vụ gọi nó giữ kết nối và worker lâu hơn.
- **CPU starvation:** các tác vụ nền chiếm CPU có thể khiến nhiệm vụ ưu tiên cao bị trì hoãn.

Các biện pháp phù hợp gồm **deadline/timeout có căn cứ**, giới hạn số request đồng thời, thiết kế **backpressure**, circuit breaker ở nơi cần và giám sát thời gian đáp ứng theo phân vị. Tuy nhiên, mỗi kỹ thuật cũng có đánh đổi; ví dụ retry không có giới hạn có thể làm sự cố nặng hơn.

Trong **hệ thống thời gian thực có deadline**, một thao tác chỉ đúng nếu hoàn tất trước hạn yêu cầu. Thời gian CPU nhỏ không đủ bảo đảm deadline nếu tiến trình vẫn có thể chờ lập lịch hoặc khóa quá lâu. Cần phân tích **worst-case execution time**, lịch chạy và giới hạn chặn theo yêu cầu của hệ thống đó.

## 14. Bài toán tình huống tổng hợp

Một dịch vụ nhận yêu cầu lấy thông tin sản phẩm. Một phiên đo ghi nhận cho **mỗi request**:

- 12 ms CPU kiểm tra dữ liệu và xác thực.
- 75 ms elapsed gọi cơ sở dữ liệu.
- 8 ms CPU biến đổi kết quả.
- 35 ms elapsed gọi dịch vụ gợi ý.
- 5 ms CPU tạo JSON.

Giả sử các giai đoạn tuần tự, hai lời gọi bên ngoài chỉ chờ và không có trì hoãn khác.

**Câu hỏi 1: Elapsed time dự kiến là bao nhiêu?**

\[
T_{\text{elapsed}}=12+75+8+35+5=135\ \mathrm{ms}.
\]

**Câu hỏi 2: CPU time cục bộ dự kiến là bao nhiêu?**

\[
T_{\text{CPU}}=12+8+5=25\ \mathrm{ms}.
\]

**Câu hỏi 3: Tổng thời gian chờ được mô tả là bao nhiêu?**

\[
T_{\text{wait}}=75+35=110\ \mathrm{ms}.
\]

**Câu hỏi 4: Nếu giảm chi phí CPU tạo JSON từ 5 ms xuống 2 ms, elapsed thay đổi thế nào trong mô hình này?**

Nếu các thời lượng còn lại giữ nguyên, elapsed giảm từ 135 ms xuống 132 ms, tức khoảng 2,2%. Tối ưu này có ích nhưng không giải quyết phần lớn thời gian chờ.

**Câu hỏi 5: Nếu truy vấn DB giảm 75 ms xuống 30 ms thì sao?**

Elapsed giảm còn 90 ms trong mô hình tuần tự (giảm 45 ms, khoảng 33,3%). Đây là hướng có tác động lớn hơn đến latency của request, nếu giảm truy vấn không đổi tính đúng đắn và không tạo nút thắt khác.

**Câu hỏi 6: Nếu có 20 request/giây, trung bình bao nhiêu request đang trong hệ thống?**

Giả sử hệ thống ổn định, thời gian trung bình 135 ms = 0,135 s:

\[
L=\lambda W=20\times 0,135=2,7\ \text{request}.
\]

Đây là **số request trung bình đang được xử lý hoặc chờ**, không phải số lõi CPU đã sử dụng.

Bài toán cho thấy lý do cần kết hợp thời gian CPU, thời gian thực và thời gian chờ trước khi quyết định tối ưu.

## 15. Những nhầm lẫn thường gặp

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Chạy 2 giây thì dùng CPU 2 giây” | Có thể chờ I/O, mạng, khóa | Đo CPU time và elapsed riêng |
| “CPU time luôn nhỏ hơn elapsed” | Nhiều luồng có thể chạy song song | CPU time của tiến trình là tổng của các luồng |
| “Elapsed trừ CPU là thời gian chờ I/O” | Còn chờ scheduler, khóa, timer và việc chồng lấp | Phân loại chờ bằng profiling/tracing |
| “CPU thấp nghĩa là ứng dụng khỏe” | Có thể nghẽn DB hoặc hàng đợi | Xem latency, error, queue và phụ thuộc |
| “CPU cao nghĩa là ứng dụng chậm” | Công việc tính toán có thể vẫn đạt mục tiêu | Xem throughput, latency và yêu cầu |
| “Tăng luồng sẽ giảm mọi độ trễ” | Tăng cạnh tranh và quá tải dịch vụ | Dựa trên nút thắt được đo |
| “Một trace 200 ms nghĩa là các span con cộng lại 200 ms” | Span có thể lồng nhau hoặc song song | Phân tích critical path |
| “`iowait` là thời gian request chờ đĩa” | Đó là metric CPU cấp hệ thống với quy ước riêng | Dùng I/O tracing và thời lượng thao tác |
| “Thời gian thực trong `time` là deadline” | Elapsed khác với real-time scheduling | Phân biệt thời lượng và ràng buộc deadline |
| “Một lần benchmark đủ kết luận” | Nhiễu và biến động tải | Chạy lặp, kiểm soát môi trường, đo phân phối |

## 16. Bài tập thực hành

### Bài tập 1 — Phân loại thời gian

Một tác vụ tuần tự có 20 ms CPU, 150 ms chờ mạng, 30 ms CPU và 50 ms chờ khóa. Bỏ qua các chi phí khác. Tính elapsed, CPU và waiting time. Nếu tối ưu đoạn CPU đầu từ 20 còn 10 ms, elapsed mới là bao nhiêu?

*Gợi ý:* elapsed = 250 ms, CPU = 50 ms, các đoạn chờ mô tả = 200 ms; elapsed sau tối ưu là 240 ms.

### Bài tập 2 — CPU time lớn hơn elapsed

Một chương trình có bốn luồng tính toán chạy song song trên bốn lõi trong khoảng 500 ms. Giả sử các luồng đều liên tục sử dụng CPU trong khoảng đó. Hãy ước lượng elapsed và CPU time cấp tiến trình. Tại sao không thể tính thời gian chờ bằng elapsed trừ CPU?

*Gợi ý:* elapsed khoảng 0,5 s, CPU time tổng khoảng 2 s; phép trừ cho số âm vì cộng thời gian của các luồng chạy đồng thời.

### Bài tập 3 — Phân biệt loại chờ

Trong bài toán FCFS, P1, P2, P3 xuất hiện cùng lúc, có CPU burst lần lượt 6 ms, 2 ms và 4 ms, không có I/O. Hãy tính waiting time từng tiến trình và thời gian chờ trung bình.

*Gợi ý:* Waiting lần lượt 0 ms, 6 ms, 8 ms; trung bình `14/3 ≈ 4,67 ms`.

### Bài tập 4 — Chẩn đoán nút thắt

API X có elapsed trung bình 900 ms, CPU time trung bình 40 ms. Traces cho biết thời gian chờ lấy kết nối từ pool DB là 600 ms. Bạn đề xuất kiểm tra và thay đổi gì đầu tiên?

*Gợi ý:* Đo số kết nối đang dùng, queue, thời gian giữ kết nối, truy vấn dài và giới hạn DB; không mặc định tăng số kết nối hoặc nâng cấp CPU khi chưa biết năng lực DB.

### Bài tập 5 — Đo với Python

Viết chương trình dùng `perf_counter` và `process_time` để đo lần lượt một vòng tính toán và một lần `sleep(0.2)`. Chạy nhiều lần rồi giải thích vì sao các con số không hoàn toàn giống nhau.

*Gợi ý:* Elapsed bao gồm lúc không được CPU thực thi; CPU time chủ yếu tăng khi CPU làm việc; phép đo chịu ảnh hưởng điều kiện tải, clock và độ phân giải.

### Bài tập 6 — Số yêu cầu trong hệ thống

Một dịch vụ ổn định xử lý trung bình 50 yêu cầu/giây, thời gian ở trong hệ thống trung bình 0,4 giây. Dùng Little's Law để ước lượng số yêu cầu đồng thời trung bình. Con số đó có cho biết CPU sử dụng bao nhiêu lõi không?

*Gợi ý:* `L = 50 × 0,4 = 20` yêu cầu trung bình; không suy ra trực tiếp số lõi CPU.

### Bài tập 7 — Tối ưu đường găng

Một request phải gọi hai dịch vụ A và B độc lập; A mất 150 ms, B mất 90 ms. CPU chuẩn bị 10 ms và CPU tổng hợp 20 ms. So sánh elapsed xấp xỉ nếu gọi tuần tự và gọi song song (giả sử không có overhead). Lợi ích này có chắc giữ nguyên khi tăng concurrency lên rất cao không?

*Gợi ý:* Tuần tự 270 ms; song song 180 ms. Khi nhiều request cùng chạy, các dịch vụ phụ thuộc có thể bị quá tải hoặc xếp hàng.

## 17. Câu hỏi tự kiểm tra

1. Thời gian CPU đo điều gì? Thời gian CPU ở user mode và system mode khác nhau thế nào?
2. Vì sao `real` trong lệnh `time` không đồng nghĩa CPU time?
3. Vì sao một ứng dụng chạy đa luồng có thể có CPU time lớn hơn elapsed?
4. Chờ CPU trong ready queue khác chờ I/O hoặc chờ khóa ra sao?
5. Khi nào có thể dùng gần đúng `elapsed ≈ CPU + waiting`, và khi nào không?
6. Hai số liệu CPU thấp, elapsed cao đã đủ kết luận tác vụ I/O-bound chưa?
7. Vì sao tối ưu một hàm dùng 2 ms CPU có thể ít tác động đến request chờ DB 500 ms?
8. Phân vị p95/p99 và hàng đợi giúp giải thích điều gì mà số trung bình che giấu?
9. Muốn đo thời lượng chương trình, vì sao nên dùng monotonic clock?
10. Thời gian hoàn thành dưới deadline liên hệ thế nào đến độ tin cậy của hệ thống thời gian thực?

## 18. Kết luận

**Thời gian CPU** cho biết bao nhiêu thời gian xử lý được tính cho công việc của tiến trình hoặc luồng. **Thời gian thực** cho biết người dùng hoặc hệ thống đã phải chờ bao lâu để công việc hoàn thành. **Thời gian chờ** giải thích những khoảng tiến độ bị trì hoãn, nhưng phải xác định rõ đang chờ **CPU, I/O, mạng, khóa, hàng đợi hay bộ hẹn giờ**.

Trong mô hình tuần tự đơn giản, CPU time cộng các khoảng chờ có thể xấp xỉ elapsed time. Trong chương trình song song hoặc hệ thống phân tán, các khoảng thời gian chồng lấp khiến tổng CPU time có thể lớn hơn elapsed, và cần phân tích theo phạm vi đo cùng đường găng.

Khi một chương trình chậm, đừng vội kết luận “thiếu CPU”. Hãy bắt đầu từ **elapsed time của công việc cần cải thiện**, đo CPU time cùng các loại chờ liên quan, xác định nút thắt bằng dữ liệu rồi mới lựa chọn thuật toán, cách tổ chức I/O, lịch chạy hoặc tài nguyên phù hợp. Đó là nền tảng để tối ưu hiệu năng và nâng cao độ tin cậy một cách có căn cứ.

