# Quan sát tiến trình, bộ nhớ, tệp và kết nối mạng của ứng dụng

Khi một ứng dụng chạy, hệ điều hành phải cấp tài nguyên và theo dõi trạng thái của nó: **tiến trình** nào đang thực thi, **bộ nhớ** nào được sử dụng, **tệp** nào đang mở, **socket** nào đang chờ hoặc trao đổi dữ liệu qua mạng. Việc quan sát các tài nguyên đó là kỹ năng nền tảng khi kiểm tra hiệu năng, tìm nguyên nhân chương trình bị treo, xác minh một dịch vụ đã khởi động hoặc xử lý lỗi “cổng mạng đang được sử dụng”.

Bài thực hành thuộc chương **Thực hành nền tảng** của học phần **Computer Science Fundamentals**. Bạn sẽ vận dụng kiến thức về biểu diễn thông tin, cấu trúc dữ liệu, thuật toán, hệ điều hành và mạng máy tính để **đo và giải thích các dấu hiệu thực tế của cùng một ứng dụng**. Ta tạo một chương trình Python đơn giản, rồi quan sát nó bằng công cụ có sẵn trên Linux, macOS hoặc Windows.

**Sau bài học, bạn có thể:**

1. Tìm đúng tiến trình bằng PID và xác định trạng thái, tiến trình cha, thời gian chạy và CPU.
2. Phân biệt kích thước bộ nhớ ảo, phần bộ nhớ đang cư trú và các bộ đếm bộ nhớ thường gặp.
3. Nhận diện tệp đang mở, file descriptor/handle và quan hệ giữa đường dẫn với tiến trình.
4. Gắn một kết nối TCP hoặc cổng đang lắng nghe với tiến trình sở hữu.
5. Thực hiện chuỗi quan sát **trước – trong – sau** một yêu cầu mạng và giải thích kết quả.
6. Sử dụng số đo để kiểm chứng giả thuyết, tránh những kết luận sai khi chẩn đoán lỗi.

> **Phạm vi:** Bài sử dụng một ứng dụng thử nghiệm do chính bạn chạy trên máy cá nhân và chỉ lắng nghe tại `127.0.0.1`. Các lệnh trong bài mang tính quan sát; không cần quét hay can thiệp tiến trình của người khác. Tên công cụ và quyền truy cập có thể khác nhau theo phiên bản hệ điều hành.

## 1. Bốn loại tài nguyên cần quan sát

### 1.1. Tiến trình không đồng nhất với tệp chương trình

**Chương trình (program)** là mã và dữ liệu được lưu, ví dụ tệp `observe_app.py`. **Tiến trình (process)** là một thực thể thực thi của chương trình, có trạng thái và tài nguyên do hệ điều hành quản lý.

Một tiến trình thường có:

- **PID (process identifier):** định danh do hệ điều hành gán trong lúc tiến trình tồn tại.
- **PPID (parent process identifier):** PID của tiến trình cha, khi hệ điều hành cung cấp thông tin này.
- **Luồng (thread):** đơn vị thực thi được lập lịch trong tiến trình; một tiến trình có thể có nhiều luồng.
- **Không gian địa chỉ ảo:** vùng địa chỉ mà mã, dữ liệu, heap, stack và bộ nhớ ánh xạ có thể sử dụng.
- **Tay nắm tài nguyên:** file descriptor trên hệ Unix hoặc handle trong Windows để truy cập tệp, socket và các đối tượng khác.
- **Trạng thái:** đang chạy, đang chờ, bị dừng hoặc đã kết thúc tùy mô hình hệ điều hành.

Chạy hai lần `observe_app.py` sẽ tạo **hai tiến trình khác nhau**, dù cùng dựa trên một tệp. PID có thể được **tái sử dụng sau khi tiến trình kết thúc**; khi điều tra lâu dài, nên ghi thêm thời điểm khởi chạy và phiên bản ứng dụng.

### 1.2. Bộ nhớ được biểu diễn bằng nhiều số khác nhau

Không có một cột “Memory” duy nhất có thể mô tả mọi thứ:

| Chỉ số | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| **VSZ/VIRT/Virtual size** | Lượng không gian địa chỉ ảo đang được tiến trình ánh xạ hoặc dự trữ theo cách hệ điều hành/công cụ báo cáo | Không phải toàn bộ số byte đang nằm trong RAM |
| **RSS (resident set size)** | Ước lượng kích thước các trang bộ nhớ của tiến trình đang cư trú trong RAM | Không phải toàn bộ RAM chỉ riêng tiến trình này sở hữu; có thể gồm trang chia sẻ |
| **Working set (Windows)** | Các trang bộ nhớ của tiến trình hiện nằm trong bộ nhớ vật lý theo định nghĩa của Windows | Không hoàn toàn tương đương với “bộ nhớ riêng” |
| **Private bytes / private commit** | Bộ nhớ riêng đã được hệ thống cam kết cho tiến trình theo bộ đếm tương ứng | Không nhất thiết đang chiếm chừng ấy RAM tại thời điểm đo |
| **CPU time** | Tổng thời gian CPU đã sử dụng trong đời tiến trình | Không phải phần trăm CPU tức thời |
| **CPU %** | Tỷ lệ sử dụng CPU trong một khoảng lấy mẫu, theo quy ước công cụ | Không luôn so sánh trực tiếp giữa hai công cụ có cách chuẩn hóa khác nhau |

Số `16 MiB` được cấp phát trong chương trình không có nghĩa RSS sẽ tăng đúng `16 MiB`: còn có trình thông dịch, bộ nhớ dùng chung, căn chỉnh trang, cơ chế cấp phát, nhu cầu bộ nhớ của hệ thống và thời điểm lấy mẫu. Việc **ghi dữ liệu vào từng trang** giúp phép thử tạo ra thay đổi quan sát được rõ ràng hơn.

### 1.3. Tệp và socket đều đi qua cơ chế tài nguyên của hệ điều hành

Khi chương trình mở một tệp nhật ký, hệ điều hành cấp cho tiến trình một **file descriptor** (Unix) hoặc một **handle** (Windows). Tiến trình có thể tiếp tục đọc/ghi qua tài nguyên này cho đến khi đóng hoặc kết thúc, tùy hệ điều hành.

**Socket** cũng là đối tượng được quản lý để chương trình giao tiếp qua mạng. Một dịch vụ TCP có thể có một socket ở trạng thái `LISTEN` (chờ kết nối). Khi khách kết nối, dịch vụ thường tạo hoặc nhận một socket khác để trao đổi dữ liệu ở trạng thái `ESTABLISHED`. Trạng thái của kết nối có thể thay đổi rất nhanh, nên ảnh chụp trạng thái không nhất thiết bắt gặp mọi kết nối.

~~~mermaid
flowchart TD
    P[Tiến trình Python với PID] --> M[Không gian địa chỉ và các trang bộ nhớ]
    P --> F[Handle / file descriptor mở tới tệp log]
    P --> L[Socket TCP LISTEN tại 127.0.0.1:PORT]
    C[Trình duyệt hoặc HTTP client] -->|TCP qua loopback| L
    L --> S[Socket trao đổi với client]
    P -->|Ghi khi có yêu cầu| F
~~~

Dòng mũi tên trên mô tả quan hệ logic. Một kết nối TCP thực tế có hai đầu cuối và được điều phối bởi ngăn xếp mạng của hệ điều hành; socket `LISTEN` không phải cùng một đối tượng với socket đã được `accept`.

## 2. Chuẩn bị môi trường quan sát

### 2.1. Yêu cầu tối thiểu

Bạn cần:

- Máy Windows, Linux hoặc macOS, có một terminal (PowerShell, Terminal hay shell tương ứng).
- Python 3 có trong đường dẫn chạy lệnh. Trên một số máy dùng `python3`, `python` hoặc `py -3`.
- Quyền xem **tiến trình do chính bạn khởi tạo**.
- Một trình duyệt hoặc HTTP client để gửi yêu cầu tới `127.0.0.1`.

Thực hành sử dụng **chỉ thư viện chuẩn Python**; không yêu cầu cài gói bên ngoài. Công cụ hệ điều hành như `lsof` hoặc `ss` có thể chưa được cài sẵn. Nếu thiếu công cụ, dùng lựa chọn khác trong bảng lệnh tương ứng.

Mở **hai cửa sổ terminal**. Terminal A dành cho ứng dụng thử nghiệm, terminal B dành cho lệnh quan sát. Giữ terminal A chạy trong lúc thực hiện các bước.

### 2.2. Tạo chương trình nhỏ có thể quan sát

Lưu nội dung sau thành tệp `observe_app.py` trong thư mục thực hành của bạn.

~~~python
"""Chương trình quan sát tiến trình, bộ nhớ, tệp và TCP loopback."""
import os
import socket
import tempfile
from pathlib import Path

MIB = 1024 * 1024


def touch_pages(block):
    """Ghi 1 byte ở mỗi trang 4 KiB để bộ nhớ được truy cập thực sự."""
    for offset in range(0, len(block), 4096):
        block[offset] = 1


# Duy trì một vùng nhớ lớn trong suốt thời gian chạy.
base_memory = bytearray(16 * MIB)
touch_pages(base_memory)
extra_memory = None

pid = os.getpid()
log_path = Path(tempfile.gettempdir()) / f"cs-observe-{pid}.log"

# Giữ cả tệp log lẫn socket mở để có thể quan sát.
with log_path.open("a", encoding="utf-8", buffering=1) as log:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))  # Cổng 0: hệ điều hành chọn cổng trống.
        server.listen(5)
        port = server.getsockname()[1]

        log.write(f"START pid={pid} port={port}\n")
        print(f"PID={pid}", flush=True)
        print(f"PORT={port}", flush=True)
        print(f"LOG={log_path}", flush=True)
        print("Mở http://127.0.0.1:PORT/ hoặc /grow (thay PORT).")
        print("Nhấn Ctrl+C trong terminal này để kết thúc.")

        try:
            while True:
                connection, peer = server.accept()
                with connection:
                    connection.settimeout(3)
                    try:
                        request = connection.recv(1024)
                        first_line = request.split(b"\r\n", 1)[0]

                        if first_line.startswith(b"GET /grow "):
                            if extra_memory is None:
                                extra_memory = bytearray(8 * MIB)
                                touch_pages(extra_memory)
                            response_body = b"GROWN"
                        else:
                            response_body = b"OK"

                        response = (
                            b"HTTP/1.1 200 OK\r\n"
                            b"Content-Type: text/plain\r\n"
                            b"Connection: close\r\n"
                            b"Content-Length: "
                            + str(len(response_body)).encode("ascii")
                            + b"\r\n\r\n"
                            + response_body
                        )
                        connection.sendall(response)
                        log.write(
                            f"REQUEST peer={peer} "
                            f"line={first_line!r} "
                            f"bytes={len(request)}\n"
                        )
                    except OSError as exc:
                        log.write(f"NETWORK_ERROR {type(exc).__name__}\n")
        except KeyboardInterrupt:
            print("\nDừng ứng dụng theo yêu cầu.")
~~~

**Chương trình thực hiện bốn việc có chủ đích:**

1. Khởi động thành **một tiến trình** và in `PID`.
2. Cấp phát `16 MiB` bộ nhớ, chạm vào các trang để dễ quan sát RSS/working set. Khi gọi đường dẫn `/grow` lần đầu, cấp thêm `8 MiB` và giữ vùng nhớ ấy cho tới khi kết thúc.
3. Mở tệp `cs-observe-<PID>.log` trong thư mục tạm của hệ điều hành và giữ tệp mở trong lúc chạy.
4. Tạo TCP server chỉ trên `127.0.0.1` với **cổng ngẫu nhiên còn trống** do hệ điều hành chọn. Trả lời `OK` hoặc `GROWN` và ghi nhật ký mỗi yêu cầu nhận được.

`127.0.0.1` là địa chỉ **loopback**: kết nối từ cùng máy đến chính máy đó. Bài không cần công khai cổng trên mạng LAN hoặc Internet. Khi hai ứng dụng demo chạy đồng thời, mỗi tiến trình thường có PID và cổng được cấp riêng.

### 2.3. Khởi chạy và ghi lại ba thông tin

Trong terminal A:

~~~bash
python observe_app.py
~~~

Nếu máy cài Python dưới tên `python3`, dùng `python3 observe_app.py`; trên Windows có thể dùng `py -3 observe_app.py`.

Ví dụ đầu ra, **chỉ là số minh họa**:

~~~text
PID=23842
PORT=49371
LOG=/tmp/cs-observe-23842.log
Mở http://127.0.0.1:PORT/ hoặc /grow (thay PORT).
Nhấn Ctrl+C trong terminal này để kết thúc.
~~~

Hãy thay `<PID>`, `<PORT>` và `<LOG_PATH>` trong những lệnh bên dưới bằng **giá trị thực** mà ứng dụng in ra; đường dẫn log trên Windows thường nằm trong thư mục tạm của người dùng thay vì `/tmp`.

| Thông tin | Ghi lại | Dùng để |
|---|---|---|
| PID | Ví dụ `23842` | Truy vấn chính xác tiến trình |
| PORT | Ví dụ `49371` | Tìm socket đang lắng nghe và gọi HTTP |
| LOG | Ví dụ `/tmp/cs-observe-23842.log` | Tìm tệp đang mở và kiểm tra nội dung log |

Giữ terminal A hoạt động. Nếu kết thúc rồi chạy lại, hãy lấy **PID, PORT và LOG mới**. Không dùng ví dụ `23842` như thể đó là PID cố định.

## 3. Quan sát tiến trình trên Linux

Terminal B dùng shell trên máy Linux. Các lệnh dưới đây chỉ xem tiến trình của ứng dụng thử nghiệm.

### 3.1. Xem PID, tiến trình cha, CPU và bộ nhớ

~~~bash
ps -p <PID> -o pid,ppid,stat,etime,%cpu,%mem,rss,vsz,comm
~~~

Giải thích các cột thường gặp:

| Cột | Nội dung |
|---|---|
| `PID` | PID đang được truy vấn |
| `PPID` | PID của tiến trình cha (ví dụ shell đã khởi chạy Python) |
| `STAT` | Ký hiệu trạng thái; `S` thường chỉ đang ngủ/chờ, `R` là đang chạy |
| `ELAPSED`/`ETIME` | Thời gian trôi qua từ khi tiến trình bắt đầu |
| `%CPU` | Tỷ lệ CPU theo quy ước của `ps`; thường phản ánh trung bình qua thời gian, không phải chỉ số tức thời |
| `%MEM` | Ước lượng tỷ lệ bộ nhớ vật lý được ghi nhận cho tiến trình |
| `RSS` | Resident set size; trên Linux với `ps` thường tính bằng **KiB** |
| `VSZ` | Dung lượng bộ nhớ ảo; trên Linux với `ps` thường tính bằng **KiB** |
| `COMMAND`/`COMM` | Tên lệnh; có thể chỉ là `python`, không phải tên script |

Để xem các chỉ số trạng thái bộ nhớ Linux dưới dạng dễ đọc hơn:

~~~bash
cat /proc/<PID>/status
~~~

Trong đầu ra, chú ý các trường như `Name`, `State`, `Pid`, `PPid`, `VmSize`, `VmRSS`, `Threads`. Một số trường hoặc cách tính có thể khác theo kernel; giá trị có thể thay đổi giữa hai lệnh.

Để quan sát cập nhật liên tục nếu đã cài:

~~~bash
top -p <PID>
~~~

Nhấn `q` để thoát `top` (không làm dừng ứng dụng). Công cụ `top` lấy mẫu theo chu kỳ; `ps` chỉ cung cấp **ảnh chụp tại thời điểm gọi**.

### 3.2. Xem các tệp và tài nguyên đang mở

Trên Linux, thư mục `/proc/<PID>/fd` thường chứa các liên kết tượng trưng từ **số file descriptor** tới tài nguyên đang mở:

~~~bash
ls -l /proc/<PID>/fd
~~~

Bạn có thể thấy đầu ra có dạng:

~~~text
0 -> /dev/pts/0
1 -> /dev/pts/0
2 -> /dev/pts/0
3 -> /tmp/cs-observe-23842.log
4 -> socket:[...]
~~~

Các số descriptor **chỉ mang tính minh họa**: `0`, `1` và `2` thường tương ứng stdin, stdout, stderr nhưng không phải lúc nào chúng cũng dẫn tới terminal như ví dụ. Số descriptor của log và socket phụ thuộc môi trường, thư viện và thời điểm.

Nếu có `lsof` (List Open Files), xem:

~~~bash
lsof -nP -p <PID>
~~~

Trong `lsof`, tệp log thường có kiểu `REG` (regular file), socket có thể hiển thị như `IPv4` và những mục như `cwd`, `txt`, thư viện dùng chung có thể xuất hiện. `-nP` giúp tránh tra cứu DNS hoặc tên dịch vụ khi hiển thị địa chỉ/cổng.

**Lưu ý:** một tệp **tồn tại trên ổ đĩa** không nhất thiết đang được tiến trình mở; thao tác liệt kê tệp đang mở cho biết mối liên hệ hiện hành giữa tiến trình và tài nguyên. Quyền xem một số thông tin `/proc` hoặc `lsof` có thể bị hạn chế dù tiến trình vẫn đang chạy.

### 3.3. Tìm socket TCP thuộc tiến trình

Trên hệ Linux có lệnh `ss`:

~~~bash
ss -ltnp
~~~

Ý nghĩa một số cờ: `-l` chỉ socket đang lắng nghe, `-t` chọn TCP, `-n` hiện địa chỉ/cổng dạng số, `-p` yêu cầu thông tin tiến trình. Tìm hàng có `127.0.0.1:<PORT>`. Trong một số cấu hình, phần thông tin `pid=...` bị ẩn vì quyền truy cập.

Nếu đã có `lsof`, kết hợp PID và TCP:

~~~bash
lsof -nP -a -p <PID> -iTCP
~~~

Một dòng điển hình sẽ biểu diễn tiến trình `python`, giao thức TCP, địa chỉ `127.0.0.1:<PORT>` và trạng thái `LISTEN`. `-a` yêu cầu các bộ lọc được áp dụng đồng thời.

Không nên tìm duy nhất theo số cổng rồi gán nhầm ứng dụng: một công cụ khác có thể hiển thị cổng từ thời điểm khác, PID có thể thay đổi và socket có thể kết thúc trước khi lệnh chạy xong. Đối chiếu **PID, địa chỉ cục bộ, cổng và trạng thái**.

## 4. Quan sát trên macOS

macOS cũng dùng các khái niệm tiến trình, bộ nhớ ảo và file descriptor, nhưng không có hệ thống `/proc/<PID>/fd` theo kiểu Linux trong cài đặt thông thường. Có thể dùng các công cụ sau.

### 4.1. Tiến trình và bộ nhớ

~~~bash
ps -p <PID> -o pid,ppid,stat,etime,%cpu,rss,vsz,comm
~~~

`rss` và `vsz` được `ps` hiển thị theo đơn vị KiB trên các phiên bản thông dụng; các con số không hoàn toàn đồng nghĩa với số đo trong Activity Monitor. Mở **Activity Monitor** (Giám sát hoạt động), tìm tiến trình Python theo PID trong danh sách nếu giao diện cho phép hiển thị cột PID, rồi xem các trường CPU, Memory và số luồng.

Trên macOS, **Activity Monitor** trình bày khái niệm “Memory” với các phân loại như Real Memory; không nên so sánh giá trị màn hình với `VSZ` mà không hiểu bộ đếm tương ứng.

### 4.2. Tệp và kết nối TCP

~~~bash
lsof -nP -p <PID>
lsof -nP -a -p <PID> -iTCP
~~~

Lệnh đầu liệt kê tài nguyên đang mở, lệnh sau tập trung vào những socket TCP của tiến trình. Tìm tệp `cs-observe-<PID>.log` và địa chỉ `127.0.0.1:<PORT>`.

Trong Activity Monitor, chọn tiến trình và xem phần **Open Files and Ports** nếu phiên bản đang dùng cung cấp. Công cụ đồ họa và `lsof` có thể hiển thị tập thông tin khác nhau do thời điểm lấy mẫu và quyền truy cập.

## 5. Quan sát trên Windows

Sử dụng **PowerShell** trong terminal B. Các lệnh bên dưới giả định bạn thay `<PID>` bằng số PID thực.

### 5.1. Xem tiến trình và bộ nhớ

~~~powershell
Get-Process -Id <PID> |
    Select-Object Id, ProcessName, CPU, WorkingSet64,
        PrivateMemorySize64, Handles,
        @{Name="Threads";Expression={$_.Threads.Count}}
~~~

Giải thích:

- `Id` là PID; `ProcessName` thường là `python`.
- `CPU` của `Get-Process` thường là **tổng số giây thời gian CPU tích lũy**, không phải “% CPU hiện tại”.
- `WorkingSet64` là kích thước working set tính bằng **byte** tại thời điểm đọc.
- `PrivateMemorySize64` là bộ đếm bộ nhớ riêng theo cơ chế Windows, không có nghĩa tất cả đang nằm trong RAM.
- `Handles` là tổng số handle do công cụ báo cáo; nó **không** liệt kê chi tiết tên từng tệp.
- `Threads` là số luồng đang được ghi nhận.

Muốn tìm PID cha và đường lệnh qua WMI/CIM khi được phép:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = <PID>" |
    Select-Object ProcessId, ParentProcessId, CommandLine
~~~

`CommandLine` có thể chứa đường dẫn hoặc tham số nhạy cảm trong ứng dụng thật; bài thực hành chỉ dùng với tiến trình của chính mình. Một số thông tin có thể bị ẩn bởi giới hạn quyền.

**Task Manager**: mở `Ctrl + Shift + Esc`, vào tab **Details** (Chi tiết), tìm PID đã in và quan sát CPU/Memory; có thể bật thêm cột theo phiên bản Windows. **Resource Monitor** (chạy `resmon`) hỗ trợ xem hoạt động CPU, bộ nhớ, đĩa và mạng theo tiến trình. Các nhãn giao diện có thể khác giữa phiên bản.

### 5.2. Tìm tệp và handle

Trên Windows, `Get-Process` cho thấy **số lượng handle**, nhưng không có lệnh PowerShell chuẩn đơn giản nào tương đương hoàn toàn `lsof -p PID` để liệt kê tất cả đường dẫn tệp của một tiến trình.

Có thể dùng **Resource Monitor → CPU → Associated Handles** để tìm tên tệp `cs-observe-<PID>.log`, hoặc công cụ **Process Explorer** của Microsoft Sysinternals nếu sẵn có. Công cụ chuyên dụng có thể cần quyền cao hơn; hãy dùng đúng quyền được cấp và chỉ xem tiến trình thử nghiệm.

Phân biệt **handle** với **đường dẫn tệp**: cùng một tệp có thể được mở nhiều lần qua nhiều handle; số handle gồm cả những đối tượng không phải tệp. Nếu không thấy đường dẫn trong một công cụ, chưa thể kết luận chương trình không giữ tệp mở.

### 5.3. Xem cổng TCP và tiến trình sở hữu

~~~powershell
Get-NetTCPConnection -OwningProcess <PID> |
    Select-Object LocalAddress, LocalPort,
        RemoteAddress, RemotePort, State, OwningProcess
~~~

Tìm hàng có `LocalAddress` là `127.0.0.1`, `LocalPort` bằng `<PORT>`, `State` là `Listen` và `OwningProcess` bằng PID của chương trình.

Nếu `Get-NetTCPConnection` không khả dụng trong môi trường hiện tại, có thể xem qua **Resource Monitor → Network → Listening Ports** hoặc chạy `netstat -ano -p tcp` rồi tự đối chiếu cổng và PID. Kết quả có thể thay đổi theo quyền truy cập, thời điểm và phiên bản hệ thống.

## 6. Thực hành quan sát trước – trong – sau

Các bước sau phù hợp cho cả ba hệ điều hành. Ở mỗi bước, dùng những công cụ tương ứng ở các mục 3, 4 hoặc 5.

### Bước 1 — Ghi số đo ban đầu

Khi server đã khởi chạy nhưng chưa có yêu cầu, hãy quan sát:

- PID và PPID; tiến trình có còn tồn tại không?
- CPU đang bận hay phần lớn thời gian chờ?
- RSS trên Linux/macOS hoặc WorkingSet64 trên Windows.
- Tệp log `<LOG_PATH>` đang mở.
- Socket `127.0.0.1:<PORT>` ở trạng thái `LISTEN`.

Không cần mọi giá trị chính xác tuyệt đối. Điều quan trọng là lập **mốc đo ban đầu** và ghi công cụ/đơn vị của mỗi số.

### Bước 2 — Gửi yêu cầu bình thường

Trong trình duyệt trên **cùng máy**, mở:

~~~text
http://127.0.0.1:<PORT>/
~~~

Với `<PORT>` thay bằng cổng thực, bạn sẽ nhận được `OK`. Chương trình ghi một dòng `REQUEST` vào tệp log nếu nhận và xử lý yêu cầu thành công.

Kiểm tra nội dung log bằng lệnh của hệ điều hành:

Linux/macOS:

~~~bash
cat <LOG_PATH>
~~~

Windows PowerShell:

~~~powershell
Get-Content -LiteralPath "<LOG_PATH>"
~~~

Khi đường dẫn chứa dấu cách, cần đặt trong dấu nháy đúng cách ở shell. Dòng log giúp đối chiếu **yêu cầu ứng dụng đã thực sự nhận**, trong khi bảng kết nối mạng chỉ phản ánh những socket đang tồn tại khi lấy mẫu.

### Bước 3 — Quan sát kết nối ngắn hạn

Trước khi gửi yêu cầu tiếp, có thể mở công cụ theo dõi socket hoặc lặp lại `ss`/`lsof`/`Get-NetTCPConnection`. Khi gửi HTTP, có thể xuất hiện trạng thái `ESTABLISHED` rồi biến mất rất nhanh sau khi trao đổi hoàn tất. Tùy hệ điều hành và thời điểm, bạn cũng có thể thấy `TIME_WAIT` tại một đầu kết nối.

**Nếu không kịp nhìn thấy `ESTABLISHED`, điều đó không chứng minh không có kết nối.** Chương trình chỉ gửi phản hồi nhỏ và đóng socket, nên thời gian trao đổi có thể ngắn hơn khoảng lấy mẫu của công cụ. Dùng log và kết quả HTTP để kiểm chứng rằng yêu cầu đã được xử lý.

### Bước 4 — Tạo thay đổi bộ nhớ có chủ đích

Trong trình duyệt, truy cập:

~~~text
http://127.0.0.1:<PORT>/grow
~~~

Máy chủ trả về `GROWN` và cấp thêm **8 MiB** khi xử lý yêu cầu `/grow` **lần đầu tiên**. Quan sát lại RSS hoặc WorkingSet64. Vì chương trình tiếp tục giữ tham chiếu `extra_memory`, có cơ sở kỳ vọng bộ nhớ đang cư trú sẽ tăng, nhưng **không có yêu cầu số đo tăng đúng 8 MiB**.

Các lần gọi `/grow` tiếp theo **không** tạo thêm 8 MiB, vì biến `extra_memory` đã được gán. Thiết kế này giúp thực hành có giới hạn bộ nhớ và dễ giải thích.

So sánh:

\[
\Delta M = M_{\text{sau /grow}} - M_{\text{trước /grow}}.
\]

Nếu muốn đổi từ byte sang MiB, dùng:

\[
M_{\text{MiB}} = \frac{M_{\text{byte}}}{1024^2}.
\]

Với `rss` hoặc `vsz` từ `ps` thường tính theo **KiB**, đổi sang MiB bằng cách chia `1024`. Không trừ lẫn số đo byte với số đo KiB.

### Bước 5 — Kết thúc và quan sát sự thay đổi

Quay lại terminal A rồi nhấn **Ctrl+C**. Vì ứng dụng dùng các khối `with`, luồng chạy bình thường sẽ thoát và các đối tượng tệp/socket được đóng.

Kiểm tra lại bằng các công cụ cũ:

- Truy vấn theo PID thường không còn tìm thấy tiến trình đang chạy.
- Socket `LISTEN` ở `127.0.0.1:<PORT>` không còn do tiến trình đó sở hữu.
- Tệp log **vẫn có thể tồn tại trên ổ đĩa**, dù handle đã đóng. Đây là khác biệt giữa *tệp tồn tại* và *tệp đang mở*.
- Có thể còn trạng thái kết nối TCP tạm thời do hệ điều hành duy trì, nhưng đó không có nghĩa tiến trình Python vẫn còn lắng nghe.

Chỉ xóa **tệp log đúng đường dẫn mà chương trình in ra** sau khi đã xem xong nếu muốn dọn dữ liệu thực hành. Không xóa toàn bộ thư mục tạm và không kết thúc các tiến trình Python không thuộc bài thực hành.

### Mẫu ghi nhận kết quả

| Quan sát | Ban đầu | Sau khi gọi `/` | Sau `/grow` | Sau khi dừng |
|---|---|---|---|---|
| Tiến trình PID tồn tại | Có | Có | Có | Thường không |
| Bộ nhớ cư trú / working set | Mốc ban đầu | Thay đổi nhỏ hoặc không đáng kể | Có thể tăng đáng kể | Không còn số đo tiến trình |
| Tệp log đang mở | Có | Có | Có | Đóng |
| Nội dung tệp log | Dòng `START` | Có `REQUEST` | Có thêm `REQUEST` | Các dòng đã ghi vẫn được lưu |
| TCP `LISTEN` trên cổng demo | Có | Có | Có | Không còn |
| TCP `ESTABLISHED` | Thường không | Có thể rất ngắn | Có thể rất ngắn | Không còn kết nối ứng dụng đang hoạt động |

Bảng nêu **kỳ vọng**, không phải giá trị đã đo trên máy của bạn. Kết quả cụ thể thay đổi theo hệ điều hành, các ứng dụng khác, thời điểm lấy mẫu và chính sách quản lý tài nguyên.

## 7. Đọc số liệu đúng: ảnh chụp trạng thái và phép đo theo thời gian

### 7.1. Một lần đo chưa chứng minh được nguyên nhân

Giả sử bạn thấy RSS từ `26 MiB` tăng lên `34 MiB` sau `/grow`. Đây là chứng cứ phù hợp với việc cấp thêm bộ nhớ, nhưng nếu chỉ xem hai con số ấy mà không biết chương trình đã làm gì, ta chưa thể kết luận có “rò rỉ bộ nhớ”.

**Rò rỉ bộ nhớ (memory leak)** thường được hiểu là bộ nhớ được giữ lại hoặc không được thu hồi khi không còn cần thiết, khiến mức dùng tài nguyên tăng hoặc không trở về mức hợp lý theo vòng đời ứng dụng. Trong bài này, `extra_memory` được **cố tình giữ lại**, nên sự tăng một lần là hành vi dự kiến. Một xu hướng tăng liên tục qua hàng nghìn yêu cầu cần phân tích khác.

Tương tự, CPU thấp khi server đợi `accept()` là bình thường; lệnh gọi đang chờ hoạt động mạng, không có nghĩa chương trình đã dừng hay bị treo.

### 7.2. Các bộ đếm không giống nhau giữa nền tảng

| Hiện tượng cần xác nhận | Nguồn quan sát | Những điều có thể gây hiểu nhầm |
|---|---|---|
| Tiến trình còn chạy không? | PID, thời gian bắt đầu, trạng thái, log | PID có thể được tái sử dụng sau khi tiến trình thoát |
| Chương trình đang dùng CPU nhiều? | `top`/Task Manager, biểu đồ trong một khoảng thời gian | CPU time tích lũy và CPU % khác nhau; số CPU logic ảnh hưởng cách báo % |
| Bộ nhớ có tăng? | RSS hoặc WorkingSet64 theo chuỗi thời gian | Cấp phát, thu hồi trang, bộ nhớ dùng chung và cache làm số đo dao động |
| Có mở đúng tệp log không? | `lsof`, `/proc/PID/fd`, Resource Monitor | Tên đường dẫn có thể khác, cần quyền phù hợp; tệp còn trên đĩa không nghĩa còn mở |
| Ứng dụng đang chờ kết nối? | `ss`, `lsof`, `Get-NetTCPConnection` | Cần phân biệt `LISTEN` với `ESTABLISHED` và quan sát đúng PID |
| Một yêu cầu HTTP có hoàn thành? | Phản hồi từ client, log ứng dụng | Một socket xuất hiện không bảo đảm ứng dụng đã xử lý thành công |

### 7.3. Tiến trình, luồng và thao tác I/O

Một tiến trình đang chạy có thể **không liên tục chiếm CPU**. Trong vòng lặp ứng dụng:

~~~text
CPU chuẩn bị xử lý
    |
    v
accept() --chờ yêu cầu mạng--> nhận kết nối
    |
    v
recv()   --chờ dữ liệu-------> đọc request
    |
    v
ghi log / gửi phản hồi
    |
    v
quay lại accept()
~~~

Khi chờ I/O, luồng thường ở trạng thái ngủ/chờ theo cơ chế lập lịch. Vì vậy, một tiến trình `S` trên Linux hoặc CPU gần 0 trên Windows vẫn có thể đang hoạt động **đúng thiết kế**.

Mặt khác, một ứng dụng có **nhiều luồng** có thể sử dụng nhiều CPU logic. Công cụ khác nhau có quy ước hiển thị CPU % khác nhau; khi so số liệu phải xem chú thích và cách tổng hợp.

## 8. Tình huống chẩn đoán lỗi bằng bộ chứng cứ tối thiểu

### 8.1. Ứng dụng không khởi động được vì “Address already in use”

Giả sử một ứng dụng muốn lắng nghe tại cổng cố định `8080` và báo lỗi trùng địa chỉ.

**Quy trình điều tra:**

1. Kiểm tra địa chỉ lắng nghe thực tế: `127.0.0.1:8080` hay `0.0.0.0:8080`, và giao thức TCP hay UDP.
2. Dùng `ss`, `lsof` hoặc `Get-NetTCPConnection` để tìm socket `LISTEN` trên cổng đó.
3. Đối chiếu PID và tên tiến trình; kiểm tra đây có phải tiến trình bạn quản lý không.
4. Nếu đó là một dịch vụ hợp lệ, chọn cổng khác hoặc điều chỉnh cấu hình. Không vội dừng tiến trình chỉ vì nó sở hữu cổng.

Một cổng đang trong trạng thái `TIME_WAIT` **khác với socket `LISTEN`**. Tùy hệ điều hành và cách ứng dụng thiết lập tùy chọn socket, hậu quả với thao tác bind cũng khác. Nên quan sát trước khi quyết định cách khắc phục.

### 8.2. Ứng dụng “chậm” nhưng CPU thấp

Nguyên nhân có thể là chờ I/O đĩa, chờ mạng, khóa đồng bộ, dịch vụ phụ thuộc hoặc cơ sở dữ liệu trả lời chậm. CPU thấp chỉ cho biết tiến trình không bận tính toán trong phần lớn khoảng đo; nó **không** chỉ ra chính xác đang chờ việc gì.

Hãy kết hợp:

- Trạng thái tiến trình và luồng.
- Độ trễ request trong log.
- Hoạt động tệp/đĩa hoặc socket và trạng thái kết nối.
- Độ trễ của dịch vụ phụ thuộc nếu có dữ liệu quan sát thích hợp.

Một hệ thống phân tán cần thêm timestamp đồng bộ, mã định danh yêu cầu và thời gian chờ tại từng bước. Việc có kết nối TCP hoạt động không chứng minh dịch vụ từ xa đã xử lý thành công.

### 8.3. Dung lượng bộ nhớ tăng dần

Theo dõi theo **nhiều thời điểm** và cùng một đơn vị:

| Thời điểm | RSS ví dụ |
|---|---:|
| 0 phút | 45 MiB |
| 5 phút | 52 MiB |
| 10 phút | 66 MiB |
| 15 phút | 80 MiB |

Nếu xu hướng tiếp diễn, cần hỏi có lưu cache, xử lý dữ liệu lớn, giữ tham chiếu không cần thiết hay rò rỉ tài nguyên không. Chỉ số RSS tăng là **tín hiệu**, chưa phải kết luận. Có thể cần profiler hoặc heap snapshot để xác định đối tượng chiếm bộ nhớ, đồng thời so sánh tải công việc qua các thời điểm.

## 9. Cách thiết kế một phép đo có thể giải thích được

Một phương pháp thực nghiệm đơn giản gồm:

1. **Nêu giả thuyết.** Ví dụ: “Gọi `/grow` lần đầu sẽ làm bộ nhớ cư trú của tiến trình tăng”.
2. **Xác định biến kiểm soát.** Dùng cùng PID, cùng ứng dụng, cùng công cụ và cùng đơn vị trong khoảng thử nghiệm ngắn.
3. **Lấy mốc trước.** Ghi PID, thời điểm, bộ đếm và điều kiện tải.
4. **Thực hiện một thay đổi.** Gọi `/grow` đúng một lần.
5. **Đo lại bằng cùng cách.** So giá trị sau vài nhịp lấy mẫu, nếu cần.
6. **Đối chiếu nhiều nguồn.** Xác nhận HTTP trả `GROWN`, log có dòng request và bộ nhớ biến động phù hợp.
7. **Nêu giới hạn.** Không kết luận số byte chính xác do khác biệt giữa cấp phát và bộ nhớ vật lý; không gán sự tăng một lần thành memory leak.

Tư duy này liên hệ với **thuật toán và độ phức tạp**: phân tích lý thuyết dự đoán tài nguyên tăng theo kích thước đầu vào, còn đo đạc giúp kiểm tra xem chương trình thực tế có biểu hiện tương ứng không. Ví dụ, thuật toán lưu `n` phần tử thường dùng không gian `O(n)` cho dữ liệu chính, nhưng RSS còn phụ thuộc overhead của runtime, bộ cấp phát và bố trí cấu trúc dữ liệu.

Một phép đo tốt có thể **lặp lại**, có ghi bối cảnh, nêu rõ đơn vị và phân biệt tín hiệu quan sát với diễn giải nguyên nhân.

## 10. Những sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Tệp `observe_app.py` là một tiến trình.” | Tệp là chương trình; mỗi lần chạy tạo một thực thể tiến trình có PID riêng |
| “CPU 0% tức là ứng dụng đã chết.” | Ứng dụng có thể đang chờ mạng hoặc tệp |
| “VSZ 2 GiB nghĩa là app chiếm 2 GiB RAM.” | VSZ biểu diễn không gian địa chỉ ảo, khác RSS/working set |
| “Windows PrivateMemorySize64 và Linux RSS là cùng một số đo.” | Chúng biểu diễn những khái niệm khác nhau; cần biết đơn vị/định nghĩa |
| “Tệp log vẫn tồn tại nên ứng dụng vẫn đang mở tệp.” | Tệp trên đĩa có thể tồn tại sau khi handle đã đóng |
| “Một cổng TCP là một kết nối duy nhất.” | Có thể có socket lắng nghe và nhiều kết nối với cùng cổng cục bộ nhưng endpoint từ xa khác nhau |
| “Không nhìn thấy `ESTABLISHED` tức không hề có request.” | Kết nối có thể diễn ra ngắn hơn chu kỳ lấy mẫu |
| “TCP `LISTEN` nghĩa là bất kỳ ai trên Internet cũng truy cập được.” | Địa chỉ bind, firewall và cấu hình mạng quyết định phạm vi; `127.0.0.1` chỉ nhận kết nối loopback |
| “PID tìm thấy là đủ xác định cùng một tiến trình mãi mãi.” | PID có thể tái sử dụng; cần thêm thời điểm khởi chạy khi đối chiếu lâu dài |
| “Sau `/grow` bộ nhớ tăng thì ứng dụng bị memory leak.” | Trong ví dụ đây là cấp phát và giữ bộ nhớ có chủ đích |
| “Công cụ không hiện file/socket nghĩa là chúng không có.” | Có thể do quyền truy cập, công cụ, bộ lọc hoặc thời điểm quan sát |

## 11. Quyền truy cập, tính riêng tư và an toàn thực hành

Công cụ quan sát hệ điều hành có thể tiết lộ **đường dẫn thư mục riêng, tên người dùng, tham số dòng lệnh, tên máy, địa chỉ mạng** và đôi khi dữ liệu nhạy cảm khác. Trong môi trường học hoặc làm việc:

- Chỉ quan sát tiến trình, tệp và cổng do bạn tạo hoặc được phép kiểm tra.
- Tránh chia sẻ nguyên văn `CommandLine`, log hay ảnh chụp màn hình nếu chúng có chứa token, mật khẩu, thông tin khách hàng hoặc dữ liệu cá nhân.
- Không dùng quyền quản trị chỉ để vượt qua giới hạn của máy người khác; thử các công cụ trên tiến trình của chính mình trước.
- Khi dùng công cụ giám sát có cờ liên quan đến network payload hoặc dump bộ nhớ, cần hiểu dữ liệu được thu thập. Bài này **không yêu cầu** các thao tác ấy.
- Giữ server demo trên `127.0.0.1`; không tự sửa thành `0.0.0.0` để mở cho cả mạng nếu không có lý do và kiểm soát phù hợp.
- Không kết thúc tiến trình hệ thống, dịch vụ sản xuất hoặc xóa tệp của chương trình khác để hoàn thành bài thực hành.

Giới hạn của bài là quan sát tài nguyên cấp hệ điều hành. Với lỗi ứng dụng phức tạp, cần thêm **application logs, metrics, tracing, profiler và công cụ kiểm thử** để liên kết mức hệ điều hành với từng hàm, request hoặc giao dịch.

## 12. Bài tập tự kiểm tra

**Bài 1 — Phân biệt chương trình và tiến trình.** Mở hai lần `observe_app.py` trong hai terminal riêng. Hãy ghi lại PID, PORT và LOG của từng lần chạy. Vì sao tên chương trình giống nhau mà hai dòng kết quả lại khác?

*Gợi ý:* Mỗi thực thể chạy có tài nguyên và bộ định danh riêng. Cổng bằng `0` được hệ điều hành chọn cho mỗi socket.

**Bài 2 — Dấu hiệu bộ nhớ tăng.** Đo RSS/working set trước và sau khi gọi `/grow`. Gọi `/grow` lần thứ hai và đo tiếp. Vì sao lần đầu có thể tăng còn lần sau có thể không tăng đáng kể?

*Gợi ý:* Biến `extra_memory` chỉ được cấp phát một lần; mọi số đo còn có sai khác do chính sách cấp phát của hệ điều hành.

**Bài 3 — Tệp mở và tệp tồn tại.** Ghi tên tệp log khi ứng dụng đang chạy, dừng ứng dụng, sau đó xem lại tệp. Hãy giải thích vì sao tệp còn nội dung dù tiến trình không còn.

*Gợi ý:* Việc đóng descriptor/handle không đồng nghĩa xóa tệp khỏi hệ thống tệp.

**Bài 4 — Kết nối mạng ngắn.** Chạy lệnh quan sát socket vài lần trong lúc gọi `/`. Nếu chỉ thấy `LISTEN` và không thấy `ESTABLISHED`, có thể kết luận request thất bại không?

*Gợi ý:* So kết quả HTTP và nhật ký với thời điểm lấy mẫu. Kết nối có thể đóng rất nhanh.

**Bài 5 — Phân tích tình huống vận hành.** Một dịch vụ HTTP vẫn có PID, CPU gần 0%, đang `LISTEN`, nhưng trình duyệt báo chờ quá lâu. Hãy nêu ít nhất ba phép quan sát tiếp theo và loại giả thuyết mà mỗi phép có thể kiểm tra.

*Gợi ý:* Kiểm tra số kết nối, độ trễ log, trạng thái luồng/chờ I/O, kết nối tới dịch vụ phụ thuộc và giới hạn tài nguyên. Trạng thái `LISTEN` không chứng minh request được xử lý hoàn tất.

### Bảng ghi kết quả cá nhân

| Thuộc tính | Giá trị đo được | Thời điểm/công cụ | Nhận xét |
|---|---|---|---|
| PID, PPID, thời gian chạy | … | … | … |
| CPU, trạng thái | … | … | … |
| RSS/working set trước `/grow` | … | … | … |
| RSS/working set sau `/grow` | … | … | … |
| Tệp log đang mở | … | … | … |
| TCP `LISTEN` và cổng | … | … | … |
| Dòng log sau HTTP | … | … | … |
| Trạng thái sau Ctrl+C | … | … | … |

## 13. Liên hệ kiến thức nền tảng

| Khái niệm khoa học máy tính | Điều được nhìn thấy trong thực hành |
|---|---|
| **Biểu diễn thông tin** | Các bộ đếm CPU, RSS, VSZ, byte, KiB, MiB đều là phép đo cần giải thích đơn vị |
| **Hệ điều hành** | PID, PPID, luồng, bộ nhớ ảo, descriptor/handle, cơ chế lập lịch và trạng thái chờ I/O |
| **Cấu trúc dữ liệu** | `bytearray` chiếm bộ nhớ; vùng nhớ cần được cấp phát và truy cập qua địa chỉ |
| **Thuật toán và độ phức tạp** | Lượng bộ nhớ tăng khi thêm dữ liệu; lý thuyết `O(n)` cần được kiểm chứng trên số đo thực |
| **Hệ thống tệp** | Tên tệp, đường dẫn, nội dung và descriptor/handle là các khái niệm có quan hệ nhưng khác nhau |
| **Mạng máy tính** | TCP, địa chỉ loopback, cổng, socket `LISTEN`, kết nối ngắn hạn và HTTP |
| **Cơ sở dữ liệu và dịch vụ** | Nhật ký, số đo và request là các nguồn chứng cứ giúp phân tích hệ thống hoạt động |
| **Tư duy tính toán** | Đặt giả thuyết, tách biến, đo trước/sau và rút kết luận có giới hạn |

**Kết luận:** Quan sát một ứng dụng là quá trình nối **mã nguồn** với **tài nguyên thật** mà hệ điều hành cấp phát. PID cho biết thực thể đang chạy; bộ đếm CPU và bộ nhớ phản ánh việc sử dụng tài nguyên; tệp và handle cho biết những tài nguyên đang được mở; địa chỉ, cổng và trạng thái socket cho biết ứng dụng tham gia giao tiếp mạng như thế nào. Khi đo đúng tiến trình, đúng thời điểm, đúng đơn vị và đối chiếu nhiều nguồn chứng cứ, bạn có thể chuyển từ cảm giác “ứng dụng có vấn đề” sang một giả thuyết kỹ thuật cụ thể và kiểm chứng được.
