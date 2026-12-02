# Đồng hồ thời gian thực, đồng hồ đơn điệu và chọn đồng hồ cho đo thời lượng

Trong module **Computer Science System Foundations**, người học cần hiểu cách hệ thống máy tính biểu diễn và sử dụng thời gian. Thời gian xuất hiện trong lịch chạy của hệ điều hành, timeout mạng, ghi nhật ký, lưu dấu thời điểm tạo dữ liệu, đo hiệu năng và phối hợp giữa các máy trong hệ phân tán. Một lỗi thường gặp là dùng cùng một loại đồng hồ cho mọi mục đích. Trên thực tế, đồng hồ dùng để trả lời “bây giờ là ngày nào, mấy giờ?” có yêu cầu khác với đồng hồ dùng để trả lời “một thao tác đã mất bao lâu?”.

Bài học này phân biệt **đồng hồ thời gian thực** (*real-time or wall clock*) với **đồng hồ đơn điệu** (*monotonic clock*), làm rõ vai trò của đồng hồ thời gian thực phần cứng (RTC), và đưa ra cách chọn nguồn thời gian phù hợp. Nguyên tắc quan trọng là dùng thời gian lịch để biểu diễn một thời điểm có ý nghĩa bên ngoài hệ thống, còn dùng đồng hồ đơn điệu để đo khoảng thời gian và điều khiển timeout.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thời điểm (*instant*), thời lượng (*duration*) và cách hiển thị ngày giờ theo múi giờ.
- Giải thích vai trò của RTC phần cứng và đồng hồ hệ thống.
- Mô tả đặc tính của đồng hồ thời gian thực và đồng hồ đơn điệu.
- Giải thích vì sao đồng hồ thời gian thực có thể nhảy tiến hoặc lùi, còn đồng hồ đơn điệu phù hợp để đo thời lượng.
- Chọn API đồng hồ thích hợp cho timestamp, benchmark, timeout và lịch chạy.
- Nhận biết các giới hạn về độ phân giải, độ chính xác, đồng bộ thời gian và sai lệch giữa các máy.

## 1. Ba khái niệm cần tách biệt: thời điểm, thời lượng và giờ hiển thị

Một hệ thống thường xử lý ba khái niệm liên quan nhưng không giống nhau:

- **Thời điểm** (*instant*) là một vị trí cụ thể trên dòng thời gian, chẳng hạn thời điểm một đơn hàng được tạo hoặc một máy chủ nhận yêu cầu.
- **Thời lượng** (*duration*) là khoảng cách giữa hai thời điểm, chẳng hạn một yêu cầu mất 120 mili giây để hoàn tất.
- **Giờ lịch hoặc giờ hiển thị** (*calendar/local time*) là cách diễn đạt thời điểm theo lịch, múi giờ và quy ước của con người, chẳng hạn `09:30 ngày 29-11-2026` tại một địa điểm.

Một timestamp thường dùng để biểu diễn thời điểm. Một bộ đếm thời gian hoặc giá trị duration dùng để biểu diễn khoảng thời gian. Ngày giờ hiển thị được tạo bằng cách chuyển đổi thời điểm sang múi giờ và định dạng phù hợp.

Ví dụ, hệ thống có thể lưu thời điểm sự kiện dưới dạng Unix timestamp, rồi hiển thị thành giờ Việt Nam cho người dùng. Khi đo thời gian xử lý sự kiện đó, hệ thống nên lấy hai lần đọc từ đồng hồ đơn điệu và tính hiệu giữa chúng. Không nên coi một timestamp lịch là bộ đếm thời lượng ổn định.

### Epoch và múi giờ

Nhiều hệ thống biểu diễn thời điểm bằng số giây hoặc phần nhỏ của giây tính từ một mốc quy ước gọi là **epoch**. Với Unix time, mốc thông dụng là `1970-01-01 00:00:00 UTC`. Giá trị Unix timestamp mô tả một thời điểm theo quy ước thời gian toàn cầu; nó không tự mang theo múi giờ hiển thị của người dùng.

**UTC** là chuẩn thời gian tham chiếu thường dùng để trao đổi và lưu timestamp. Múi giờ như `Asia/Ho_Chi_Minh` là quy tắc chuyển thời điểm UTC sang giờ địa phương. Một timestamp có thể được hiển thị thành các giờ khác nhau ở những múi giờ khác nhau mà vẫn chỉ cùng một thời điểm.

Không nên lưu chuỗi như `09:30` mà không có ngày và múi giờ nếu hệ thống cần xác định chính xác một thời điểm. Ngược lại, một lịch hẹn lặp lại lúc 09:30 giờ địa phương có thể cần lưu quy tắc múi giờ, vì giờ địa phương là một phần ý nghĩa của lịch hẹn.

## 2. RTC phần cứng và đồng hồ hệ thống

Máy tính có thể có **đồng hồ thời gian thực phần cứng** (*Real-Time Clock*, RTC). RTC thường là mạch đồng hồ công suất thấp, có nguồn pin hoặc nguồn dự phòng để tiếp tục giữ thời gian khi máy tắt. Khi khởi động, firmware hoặc hệ điều hành có thể đọc RTC để có giá trị thời gian ban đầu.

Sau khi hệ điều hành khởi động, hệ điều hành duy trì các đồng hồ mà chương trình truy cập thông qua API. Đồng hồ hệ thống được cập nhật dựa trên bộ đếm phần cứng, nguồn clock của hệ thống và các cơ chế hiệu chỉnh thời gian. Hệ điều hành cũng có thể đồng bộ thời gian với máy chủ bên ngoài bằng giao thức như NTP.

RTC phần cứng và đồng hồ thời gian thực mà ứng dụng đọc có liên quan nhưng không phải cùng một khái niệm:

| Thành phần | Vai trò | Lưu ý |
|---|---|---|
| RTC phần cứng | Giữ ngày giờ khi máy không hoạt động hoặc mất nguồn chính | Có thể sai lệch và cần được hiệu chỉnh; cách lưu UTC hay giờ địa phương phụ thuộc cấu hình hệ thống |
| Đồng hồ hệ thống (wall clock) | Cung cấp thời điểm hiện tại cho hệ điều hành và ứng dụng | Có thể được điều chỉnh bởi quản trị viên, dịch vụ đồng bộ hoặc môi trường ảo hóa |
| Đồng hồ đơn điệu | Cung cấp giá trị tăng theo thời gian để đo khoảng cách giữa các lần đọc | Không nhằm biểu diễn ngày giờ lịch; mốc gốc thường không có ý nghĩa với người dùng |

RTC thường không phải nguồn mà ứng dụng trực tiếp dùng để đo benchmark. Ứng dụng nên dùng API thời gian của hệ điều hành, vì API đó cung cấp ngữ nghĩa đồng hồ phù hợp với mục đích và che giấu khác biệt phần cứng.

## 3. Đồng hồ thời gian thực (wall clock)

**Đồng hồ thời gian thực** (*real-time clock* theo ngữ cảnh API, còn gọi là *system clock* hoặc *wall clock*) biểu diễn thời điểm hiện tại theo lịch. Chương trình dùng nó khi cần ghi timestamp, hiển thị ngày giờ, xử lý thời điểm hết hạn theo lịch hoặc lưu lại thời điểm một sự kiện xảy ra.

Ví dụ:

- Ghi `created_at` cho một bản ghi trong cơ sở dữ liệu.
- Ghi thời điểm một giao dịch được chấp nhận.
- Hiển thị giờ hiện tại trên giao diện.
- Kiểm tra một báo cáo đã đến ngày phát hành hay chưa.
- Lên lịch chạy một tác vụ vào một ngày và giờ cụ thể.

Đồng hồ này có thể được biểu diễn bằng số giây từ epoch hoặc một cấu trúc ngày giờ. Giá trị có ý nghĩa bên ngoài tiến trình vì nó có thể được chuyển thành ngày, giờ và múi giờ.

### Vì sao wall clock có thể thay đổi?

Đồng hồ thời gian thực của hệ thống không nhất thiết tăng đều và liên tục theo đúng từng giây vật lý. Nó có thể bị điều chỉnh vì:

- Người quản trị hoặc người dùng thay đổi ngày giờ hệ thống.
- Dịch vụ đồng bộ thời gian nhận thấy đồng hồ máy đang nhanh hoặc chậm so với nguồn tham chiếu.
- Máy ảo được khôi phục từ snapshot hoặc được điều chỉnh bởi hypervisor.
- Hệ thống xử lý bước nhảy hoặc cách biểu diễn giây nhuận theo chính sách của nền tảng.
- Lỗi cấu hình, pin RTC yếu hoặc nguồn thời gian không đáng tin cậy làm đồng hồ sai lệch.

Một hiệu chỉnh có thể làm đồng hồ nhảy tiến hoặc lùi. Một số cơ chế đồng bộ thay đổi tốc độ đồng hồ dần dần (*slewing*) để giảm bước nhảy, nhưng ứng dụng không nên giả định mọi thay đổi đều diễn ra theo cách đó. Vì vậy, phép tính `end_wall_clock - start_wall_clock` có thể cho kết quả sai khi đồng hồ bị điều chỉnh giữa hai lần đọc.

Ví dụ, một tác vụ bắt đầu lúc 10:00. Sau khi chạy 30 giây, quản trị viên chỉnh đồng hồ lùi 2 phút. Khi tác vụ kết thúc, wall clock có thể cho thấy thời điểm kết thúc sớm hơn thời điểm bắt đầu. Hiệu hai timestamp âm dù tác vụ đã thực sự chạy trong khoảng thời gian dương.

Wall clock vẫn là lựa chọn đúng để lưu thời điểm sự kiện. Điểm cần lưu ý là nó có thể thay đổi theo lịch và chính sách đồng bộ, nên không phù hợp làm thước đo duy nhất cho thời lượng ngắn hoặc timeout đang chạy.

## 4. Đồng hồ đơn điệu (monotonic clock)

**Đồng hồ đơn điệu** (*monotonic clock*) là đồng hồ được thiết kế để giá trị quan sát không giảm theo thời gian. Nó thường dựa trên bộ đếm phần cứng hoặc nguồn thời gian ổn định do hệ điều hành cung cấp. Mốc bắt đầu của đồng hồ không nhất thiết là epoch và thường không có ý nghĩa lịch.

Ứng dụng quan tâm đến hiệu giữa hai lần đọc:

\[
\Delta t = C(t_2) - C(t_1)
\]

Trong đó `C` là giá trị của đồng hồ đơn điệu. Nếu đồng hồ bảo đảm không giảm, hiệu này phù hợp để tính thời lượng đã trôi qua giữa hai lần đọc trong cùng miền đồng hồ.

Các trường hợp sử dụng điển hình:

- Đo thời gian thực thi của một hàm hoặc một yêu cầu.
- Tính thời gian còn lại trước khi timeout.
- Điều khiển retry với khoảng chờ tăng dần.
- Đo độ trễ trong một tiến trình hoặc trên cùng một máy.
- Lập lịch một thao tác sau một khoảng thời gian tương đối.

Đồng hồ đơn điệu không bị thay đổi mốc bởi việc người dùng chỉnh giờ hệ thống theo cách wall clock bị ảnh hưởng. Tuy nhiên, điều đó không có nghĩa mọi đồng hồ đơn điệu đều có tần số tuyệt đối chính xác. Hệ điều hành có thể hiệu chỉnh tốc độ đồng hồ để bù sai lệch. Điều quan trọng là giá trị không lùi và phù hợp để đo thời lượng.

### Mốc gốc không phải timestamp

Giá trị đọc từ đồng hồ đơn điệu thường tính từ một mốc nội bộ do hệ điều hành chọn, chẳng hạn lúc khởi động hoặc một mốc không được công bố. Không thể chuyển giá trị đó trực tiếp thành ngày giờ lịch nếu không có một phép ánh xạ được nền tảng hỗ trợ.

Không nên lưu giá trị monotonic làm timestamp lâu dài, gửi nó sang máy khác để so sánh hoặc dùng nó sau khi khởi động lại máy. Mốc gốc có thể thay đổi qua lần khởi động, và giá trị của hai máy khác nhau không nằm trên cùng một trục thời gian.

### Đồng hồ đơn điệu và trạng thái tạm ngưng

Một khác biệt giữa các API là cách tính thời gian khi máy tạm ngưng (*suspend*). Có đồng hồ đơn điệu dừng đếm trong lúc hệ thống ngủ; có đồng hồ kiểu boot-time tiếp tục tính cả khoảng thời gian tạm ngưng. Điều này ảnh hưởng đến chính sách timeout.

Ví dụ, timeout của một tác vụ nền có thể cần tính cả lúc laptop đóng nắp và ngủ. Một phép đo thời gian CPU hoặc thời gian thực thi khi máy đang hoạt động có thể cần ngữ nghĩa khác. Hãy đọc tài liệu API của nền tảng để chọn loại clock có hành vi suspend phù hợp.

## 5. Phân biệt các loại đồng hồ và đại lượng thời gian

Không phải mọi API mang tên “timer” đều đo cùng một loại thời gian. Bảng sau tóm tắt các lựa chọn thường gặp:

| Loại thời gian | Mô tả | Dùng khi |
|---|---|---|
| Wall clock | Thời điểm hiện tại theo lịch, có thể được hiệu chỉnh | Timestamp, hiển thị giờ, lịch theo ngày giờ |
| Monotonic clock | Giá trị không giảm, mốc gốc nội bộ | Timeout, đo thời lượng, deadline tương đối |
| High-resolution performance counter | Nguồn đo thời gian có độ phân giải cao, thường có ngữ nghĩa đơn điệu | Benchmark và đo khoảng thời gian ngắn |
| CPU time | Thời gian CPU thực sự dành cho tiến trình hoặc luồng | Phân tích mức sử dụng CPU, tách thời gian CPU khỏi thời gian chờ |

**Độ phân giải** (*resolution*) mô tả bước nhỏ nhất mà API có thể biểu diễn hoặc quan sát. **Độ chính xác** (*accuracy*) mô tả mức gần đúng với thời gian thực hoặc chuẩn tham chiếu. **Độ ổn định** (*stability*) nói đến mức biến thiên của tốc độ đồng hồ. API trả về nanosecond không có nghĩa phép đo chính xác đến từng nanosecond; đơn vị biểu diễn và độ chính xác vật lý là hai chuyện khác nhau.

Một benchmark đo thời gian thực đã trôi qua thường cần monotonic/performance clock. Nếu cần biết CPU đã thực hiện bao nhiêu công việc, hãy đo CPU time. Một chương trình chờ I/O có thể có wall duration dài nhưng CPU time rất nhỏ.

## 6. Chọn đồng hồ theo mục đích

Quy tắc chọn clock có thể tóm tắt như sau:

| Nhu cầu | Nên dùng | Lý do |
|---|---|---|
| Ghi thời điểm một sự kiện xảy ra | Wall clock, thường lưu UTC | Có thể trao đổi, hiển thị và đối chiếu theo lịch |
| Hiển thị ngày giờ hiện tại | Wall clock và chuyển sang múi giờ phù hợp | Người dùng cần giờ lịch có ý nghĩa |
| Đo thời lượng một hàm hoặc yêu cầu | Monotonic hoặc performance clock | Không bị bước nhảy lịch làm hỏng hiệu thời gian |
| Đặt timeout 5 giây kể từ bây giờ | Monotonic clock | Cần một khoảng tương đối ổn định |
| Chạy tác vụ vào 09:00 ngày mai | Wall clock và quy tắc múi giờ | Đây là thời điểm theo lịch |
| Đo CPU time của một tiến trình | API CPU time | Chỉ tính thời gian CPU được sử dụng |
| So sánh thời điểm giữa nhiều máy | Wall clock đã đồng bộ, kèm nhận thức về sai số | Các máy cần tham chiếu thời gian chung; timestamp vẫn có sai số |

Trước khi chọn API, hãy tự hỏi: kết quả cần có ý nghĩa trên lịch hay chỉ cần đo một khoảng? Có cần tính thời gian khi máy tạm ngưng không? Giá trị có được lưu lâu dài hoặc truyền sang máy khác không? Những câu hỏi này thường xác định được loại đồng hồ cần dùng.

## 7. Ví dụ đo thời lượng bằng đồng hồ đơn điệu

Ví dụ Python dưới đây đo thời gian thực đã trôi qua của một thao tác. `time.perf_counter_ns()` trả về bộ đếm hiệu năng với đơn vị nanosecond; lấy hiệu hai lần đọc để tính thời lượng:

```python
import time

start_ns = time.perf_counter_ns()

perform_work()

end_ns = time.perf_counter_ns()
elapsed_ns = end_ns - start_ns
elapsed_ms = elapsed_ns / 1_000_000

print(f"Elapsed: {elapsed_ms:.3f} ms")
```

`perf_counter_ns()` thích hợp cho đo khoảng thời gian vì nó dùng đồng hồ hiệu năng đơn điệu trên các nền tảng Python hỗ trợ. Dùng phiên bản `_ns` giúp tránh mất độ phân giải do chuyển đổi qua số thực khi cần giữ giá trị nguyên nanosecond. Dù vậy, kết quả vẫn chịu ảnh hưởng của bộ lập lịch, tải hệ thống, cache, I/O và các tiến trình khác.

Nếu cần đo CPU time thay vì thời gian thực đã trôi qua, có thể dùng `time.process_time()` hoặc API CPU time tương ứng. Hai phép đo có thể rất khác nhau: một hàm chờ phản hồi mạng 500 ms có thể chỉ tiêu thụ một lượng CPU nhỏ.

### Ví dụ timeout dựa trên deadline

Một cách dễ gây sai lệch là lặp lại thao tác ngủ một khoảng cố định sau mỗi lần xử lý:

```python
while not finished:
    do_small_step()
    time.sleep(1)
```

Thời gian thực tế giữa các lần chạy sẽ dài hơn một giây vì còn có thời gian xử lý và độ trễ của bộ lập lịch. Sai lệch tích lũy qua nhiều vòng lặp.

Thay vào đó, tính một deadline từ đồng hồ đơn điệu rồi tính thời gian còn lại mỗi lần:

```python
import time

deadline = time.monotonic() + 5.0

while not finished:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Operation timed out")

    wait_for_event(timeout=remaining)
```

Ví dụ dùng `wait_for_event` như một hàm chờ giả định để minh họa cách tính. Trong mã thực tế, hãy dùng API chờ có timeout của thư viện đang sử dụng và xử lý trường hợp thức dậy giả (*spurious wakeup*) hoặc sự kiện chưa sẵn sàng. Sau mỗi lần thức dậy, cần kiểm tra lại điều kiện và thời gian còn lại. Cách dùng deadline tránh việc mỗi lần chờ lại đặt lại toàn bộ timeout.

## 8. Ví dụ trong C++ và các nền tảng phổ biến

Trong C++, thư viện `<chrono>` phân biệt hai kiểu đồng hồ quan trọng:

- `std::chrono::system_clock` biểu diễn thời điểm theo đồng hồ hệ thống và có thể được điều chỉnh.
- `std::chrono::steady_clock` được thiết kế để không đi lùi, phù hợp đo thời lượng.

Ví dụ:

```cpp
#include <chrono>
#include <iostream>

int main() {
    using clock = std::chrono::steady_clock;

    const auto start = clock::now();
    perform_work();
    const auto finish = clock::now();

    const auto elapsed = finish - start;
    const auto milliseconds =
        std::chrono::duration_cast<std::chrono::milliseconds>(elapsed);

    std::cout << "Elapsed: " << milliseconds.count() << " ms\n";
}
```

Tên hàm `perform_work()` trong ví dụ đại diện cho thao tác cần đo. Dùng `steady_clock` đảm bảo phép đo dựa trên đồng hồ đơn điệu. Nếu cần ghi thời điểm sự kiện, có thể dùng `system_clock::now()` và chuyển đổi sang định dạng timestamp thích hợp.

Một số API thường gặp ở các môi trường khác:

| Nền tảng | Wall clock | Monotonic hoặc performance clock |
|---|---|---|
| Python | `time.time()` | `time.monotonic()`, `time.perf_counter()` |
| C++ | `std::chrono::system_clock` | `std::chrono::steady_clock` |
| Java | `Instant.now()` hoặc `System.currentTimeMillis()` | `System.nanoTime()` |
| POSIX | `clock_gettime(CLOCK_REALTIME, ...)` | `clock_gettime(CLOCK_MONOTONIC, ...)` |
| Windows | `GetSystemTimePreciseAsFileTime()` hoặc API system time phù hợp | `QueryPerformanceCounter()` |

Tên và chi tiết triển khai có thể khác theo phiên bản hệ điều hành hoặc runtime. Cần đọc tài liệu chính thức của API đang dùng, đặc biệt về độ phân giải, việc tính thời gian khi suspend và bảo đảm đơn điệu.

## 9. Đồng bộ đồng hồ giữa các máy

Trong một máy, monotonic clock phù hợp để đo thời lượng cục bộ. Nhưng trong hệ phân tán, nhiều máy có đồng hồ riêng và không có một bộ đếm đơn điệu chung. Đồng hồ wall clock của từng máy có thể lệch nhau vì khác nguồn tham chiếu, độ trôi phần cứng, độ trễ mạng hoặc thời điểm hiệu chỉnh.

**Clock skew** là độ chênh giữa giá trị đồng hồ của các máy tại cùng một thời điểm thực. **Clock drift** mô tả tốc độ đồng hồ sai khác so với tốc độ tham chiếu, khiến độ lệch có thể tăng theo thời gian. Đồng bộ thời gian qua NTP hoặc PTP giúp giảm sai lệch, nhưng không biến các đồng hồ phân tán thành một nguồn thời gian hoàn toàn chính xác và đồng nhất.

Ví dụ, máy A ghi sự kiện lúc `10:00:01.200`, máy B ghi sự kiện lúc `10:00:01.150`. Không thể kết luận chắc chắn sự kiện ở B xảy ra trước sự kiện ở A nếu chưa biết độ lệch và sai số đồng hồ giữa hai máy. Timestamp hữu ích cho quan sát và đối chiếu, nhưng không tự tạo ra thứ tự nhân quả tuyệt đối.

Khi cần xác định thứ tự cập nhật hoặc quan hệ nhân quả trong hệ phân tán, hệ thống có thể cần thêm số thứ tự, log có thứ tự, cơ chế đồng thuận hoặc đồng hồ logic. Những kỹ thuật đó giải quyết một vấn đề khác với việc đo thời lượng trên một máy.

## 10. Những lỗi thường gặp khi sử dụng đồng hồ

**Dùng wall clock để đo thời lượng.** Nếu giờ hệ thống bị chỉnh trong lúc đo, hiệu hai lần đọc có thể sai hoặc âm. Hãy dùng monotonic/performance clock.

**Dùng monotonic value làm timestamp lưu trữ.** Mốc gốc của đồng hồ không có ý nghĩa lịch và có thể thay đổi qua lần khởi động. Hãy lưu timestamp wall clock cho sự kiện cần tồn tại lâu dài.

**Giả định độ phân giải nanosecond đồng nghĩa độ chính xác nanosecond.** API có thể biểu diễn số nanosecond nhưng nguồn clock, hệ điều hành và lịch chạy không bảo đảm sai số nhỏ đến mức đó.

**So sánh monotonic value giữa hai máy.** Hai máy có mốc gốc độc lập. Chỉ so sánh hiệu thời gian từ cùng miền đồng hồ, trừ khi một giao thức cụ thể cung cấp phép ánh xạ đáng tin cậy.

**Đặt lại timeout sau mỗi lần chờ.** Việc luôn chờ lại toàn bộ khoảng timeout có thể kéo dài thời gian chờ không giới hạn. Hãy tính deadline một lần và cập nhật thời gian còn lại.

**Nhầm thời gian thực đã trôi qua với CPU time.** Một chương trình có thể mất nhiều thời gian chờ mạng nhưng sử dụng CPU rất ít. Chọn phép đo theo câu hỏi cần trả lời.

**Bỏ qua thời gian máy tạm ngưng.** Các API monotonic khác nhau có thể tính hoặc không tính khoảng suspend. Cần chọn theo chính sách timeout và lịch của ứng dụng.

## 11. Quy trình chọn và kiểm tra clock

Khi thiết kế một tính năng liên quan đến thời gian, có thể làm theo trình tự:

1. **Xác định ý nghĩa cần đo:** thời điểm theo lịch, thời lượng đã trôi qua, CPU time hay thời điểm chạy trong tương lai.
2. **Chọn loại đồng hồ:** wall clock cho thời điểm lịch; monotonic/performance clock cho thời lượng; CPU clock cho thời gian xử lý của CPU.
3. **Xác định phạm vi:** giá trị chỉ dùng trong một lần chạy, được lưu lâu dài, hay cần trao đổi giữa nhiều máy.
4. **Kiểm tra hành vi nền tảng:** độ phân giải, tính đơn điệu, cách xử lý suspend và đơn vị trả về.
5. **Xử lý sai số:** không giả định đồng hồ tuyệt đối chính xác; tính đến scheduler, I/O, đồng bộ mạng và độ lệch nguồn thời gian.
6. **Kiểm thử tình huống biên:** giờ hệ thống nhảy tiến hoặc lùi, máy ngủ rồi thức dậy, timeout hết hạn, tác vụ bị đánh thức nhiều lần và đồng hồ giữa các máy bị lệch.

Một thiết kế tốt làm rõ ngay trong tên biến và cấu trúc dữ liệu loại thời gian đang lưu. Ví dụ, `created_at_utc` gợi ý timestamp theo lịch, `elapsed_ns` gợi ý duration tính bằng nanosecond, còn `deadline` cần ghi rõ nó được tạo từ monotonic clock hay wall clock.

## Ghi nhớ

Wall clock trả lời câu hỏi thời điểm lịch hiện tại là gì và phù hợp cho timestamp, hiển thị ngày giờ hoặc lịch chạy. Monotonic clock cung cấp giá trị không giảm và phù hợp cho đo thời lượng, timeout và deadline tương đối. RTC phần cứng giúp giữ thời gian khi máy tắt; đồng hồ hệ thống cung cấp thời điểm cho ứng dụng và có thể được hiệu chỉnh. Độ phân giải cao không đồng nghĩa độ chính xác tuyệt đối, và đồng hồ giữa nhiều máy luôn có thể có sai lệch. Hãy chọn clock theo ý nghĩa của dữ liệu cần biểu diễn: thời điểm, thời lượng hay thời gian CPU.
