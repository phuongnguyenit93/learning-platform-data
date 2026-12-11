# Zero-copy, sendfile và phạm vi lợi ích

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích chi phí của đường truyền file truyền thống qua user space.
- Mô tả zero-copy ở cấp hệ điều hành và phân biệt nó với ý tưởng “không có byte nào được sao chép”.
- Dùng `sendfile()` trên Linux để chuyển dữ liệu từ file đến TCP socket.
- Dùng `FileChannel.transferTo()` trong Java và xử lý trường hợp chỉ truyền được một phần.
- Nhận biết vai trò của page cache, socket buffer, kernel và NIC trong đường truyền dữ liệu.
- Xác định khi nào TLS, nén, biến đổi dữ liệu hoặc nền tảng có thể làm giảm lợi ích của sendfile.
- Đo hiệu quả bằng throughput, CPU, system calls, memory bandwidth và độ trễ thay vì chỉ dựa vào tên API.

## 1. Chi phí của đường truyền file truyền thống

Giả sử một server đọc file từ đĩa rồi gửi nội dung qua TCP. Với cách làm thông thường, ứng dụng gọi `read()` để đưa dữ liệu từ kernel vào buffer trong user space, sau đó gọi `write()`/`send()` để đưa dữ liệu trở lại kernel qua socket.

Đường đi khái quát:

1. Storage đưa dữ liệu vào page cache của kernel nếu dữ liệu chưa có sẵn.
2. `read()` sao chép dữ liệu từ page cache/kernel buffer sang buffer của ứng dụng.
3. `write()`/`send()` sao chép dữ liệu từ user buffer vào socket buffer của kernel.
4. TCP xử lý sequence number, congestion control và segment hóa dữ liệu.
5. Network stack chuyển packet xuống driver và NIC để phát lên mạng.

~~~mermaid
flowchart TD
    A[File trên storage] --> B[Kernel page cache]
    B -->|read: copy| C[User-space buffer]
    C -->|write/send: copy| D[Kernel socket buffer]
    D --> E[TCP/IP stack]
    E --> F[NIC / network]
~~~

Với file lớn hoặc nhiều kết nối, việc chuyển dữ liệu qua user space có thể tiêu tốn CPU, memory bandwidth và thời gian trong system calls. Ứng dụng có thể không cần đọc hoặc sửa từng byte; nó chỉ muốn chuyển nguyên nội dung file đến socket.

**Zero-copy API** giúp giảm một số lần sao chép dữ liệu giữa kernel và user space, đồng thời có thể giảm số lần chuyển ngữ cảnh hoặc số system call. Tuy nhiên, “zero-copy” là tên gọi cho một nhóm kỹ thuật tối ưu đường đi dữ liệu; không nên hiểu là không có bất kỳ thao tác sao chép, ánh xạ bộ nhớ, DMA hay xử lý packet nào xảy ra.

## 2. Zero-copy thực sự có nghĩa gì?

Trong ngữ cảnh truyền file qua socket, mục tiêu thường là tránh đưa toàn bộ payload qua một buffer do ứng dụng quản lý. Kernel có thể tham chiếu các trang dữ liệu trong page cache, gắn chúng với buffer/socket phù hợp rồi để network stack và NIC xử lý việc truyền.

~~~mermaid
flowchart TD
    A[File data] --> B[Kernel page cache]
    B --> C[sendfile / kernel-assisted transfer]
    C --> D[TCP socket / network stack]
    D --> E[NIC / network]
    C -.->|Không cần copy payload qua user buffer| F[Application chỉ điều khiển offset và length]
~~~

Lợi ích tiềm năng:

- Giảm số lần copy payload giữa kernel và user space.
- Giảm lượng dữ liệu phải đi qua cache CPU do các lần copy lớn.
- Giảm công việc đọc/ghi lặp trong ứng dụng.
- Có thể giảm system calls khi API chuyển được lượng dữ liệu lớn trong một lần gọi.
- Giải phóng CPU cho logic xử lý khác khi server phục vụ nhiều file.

Các thao tác vẫn còn diễn ra:

- Storage có thể phải đọc dữ liệu vào page cache.
- Kernel vẫn quản lý socket buffer, TCP state, checksum, congestion control và packet scheduling.
- NIC có thể dùng DMA để đọc dữ liệu từ bộ nhớ, nhưng driver/hardware vẫn có thể cần mapping, descriptor hoặc copy tùy nền tảng.
- Header, metadata và một số phần dữ liệu có thể vẫn được copy.
- TLS, nén, mã hóa ở user space hoặc xử lý nội dung có thể yêu cầu đưa dữ liệu qua user space.

Vì vậy, nên hiểu zero-copy là **giảm các lần copy không cần thiết trong đường đi dữ liệu**, không phải cam kết không-copy tuyệt đối từ storage đến dây mạng.

## 3. `sendfile()` trên Linux

`sendfile()` là system call cho phép chuyển dữ liệu giữa hai file descriptor mà không cần ứng dụng đọc payload vào user-space buffer. Trường hợp phổ biến là chuyển dữ liệu từ file descriptor nguồn sang socket TCP đích.

Prototype trong Linux:

~~~c
#include <sys/sendfile.h>

ssize_t sendfile(int out_fd, int in_fd, off_t *offset, size_t count);
~~~

Các tham số:

- `out_fd`: file descriptor đích, thường là TCP socket.
- `in_fd`: file descriptor nguồn, thường là file mở để đọc.
- `offset`: vị trí bắt đầu trong file. Nếu là `NULL`, vị trí file hiện tại của `in_fd` được cập nhật. Nếu là con trỏ hợp lệ, kernel dùng giá trị đó làm offset và cập nhật giá trị được trỏ tới; file offset dùng chung của `in_fd` không bị thay đổi theo cách này.
- `count`: số byte tối đa muốn chuyển trong lần gọi.

Giá trị trả về là số byte thực sự đã chuyển. Một lần gọi có thể chuyển ít hơn `count`; ứng dụng phải cập nhật offset và lặp cho đến khi đủ dữ liệu hoặc gặp EOF/lỗi.

### Ví dụ C: gửi file qua TCP socket

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sys/sendfile.h>
#include <sys/stat.h>
#include <unistd.h>

int send_file(int client_fd, const char *path) {
    int file_fd = open(path, O_RDONLY);
    if (file_fd < 0) return -1;

    struct stat st;
    if (fstat(file_fd, &st) < 0) {
        close(file_fd);
        return -1;
    }

    off_t offset = 0;
    off_t remaining = st.st_size;

    while (remaining > 0) {
        size_t chunk = remaining > 1024 * 1024
            ? 1024 * 1024
            : (size_t)remaining;

        ssize_t sent = sendfile(client_fd, file_fd, &offset, chunk);

        if (sent > 0) {
            remaining -= sent;
            continue;
        }
        if (sent == 0) {
            // EOF trước khi gửi đủ kích thước đã quan sát.
            break;
        }
        if (errno == EINTR) {
            continue; // Bị ngắt bởi signal; thử lại.
        }
        close(file_fd);
        return -1;
    }

    close(file_fd);
    return remaining == 0 ? 0 : -1;
}
~~~

Ví dụ này giả định socket ở chế độ blocking và minh họa một transfer đồng bộ; nếu `sendfile()` gặp lỗi thì hàm dừng và trả lỗi. Đây không phải một HTTP server hoàn chỉnh. Với socket non-blocking, không dùng nguyên hàm này: cần giữ `file_fd`, `offset` và `remaining` trong state của connection, chờ `poll()`/`epoll` hoặc event loop báo writable rồi tiếp tục. Production code cũng cần xử lý timeout, peer disconnect và `SIGPIPE` theo chính sách ứng dụng. Nếu file có thể thay đổi trong lúc gửi, cần xác định semantics về kích thước/version của file thay vì mặc định metadata ban đầu luôn còn đúng.

Trên Linux, một lần `sendfile()` bị giới hạn số byte tối đa theo giới hạn của kernel (hiện thường được tài liệu hóa là `0x7ffff000` byte). Chia transfer thành các chunk vừa phải giúp xử lý partial transfer, cancellation và fairness dễ hơn. Ví dụ dùng chunk 1 MiB để minh họa việc lặp, không phải một kích thước tối ưu bắt buộc.

### Những điều `sendfile()` không làm

- Không tự tạo HTTP header, content length hay framing ứng dụng.
- Không tự quản lý retry nghiệp vụ hoặc bảo đảm client đã lưu file.
- Không bỏ qua TCP congestion control, receive window hay retransmission.
- Không bảo đảm một lần gọi gửi hết số byte yêu cầu.
- Không áp dụng cho mọi cặp file descriptor hoặc mọi hệ điều hành theo cùng một cách.

## 4. Gửi header rồi mới gửi nội dung file

Một HTTP server thường phải gửi status line và header trước body. Ứng dụng có thể dùng `send()` để gửi phần header nhỏ, sau đó dùng `sendfile()` để chuyển nội dung file. Hai phần phải được gửi theo đúng thứ tự trên cùng kết nối.

Ví dụ về trình tự:

~~~text
1. Tạo response header (status, Content-Length, Content-Type...)
2. Gửi hết header qua socket, xử lý partial write nếu có
3. Gọi sendfile() với offset của file và số byte body cần gửi
4. Lặp cho đến khi đủ body, EOF hoặc lỗi
5. Đóng/giữ kết nối theo framing và lifecycle của HTTP
~~~

Không được gọi `sendfile()` cho body trong khi header vẫn còn byte chưa gửi trong write queue; nếu hai luồng gửi đồng thời không có thứ tự, client có thể nhận byte body trước header hoặc dữ liệu bị xen kẽ. Với event-driven server, header và file body cần nằm trong cùng một hàng đợi output có thứ tự hoặc được điều phối bởi một state machine duy nhất.

## 5. `FileChannel.transferTo()` trong Java

Java NIO cung cấp `FileChannel.transferTo(position, count, target)` để chuyển byte từ file channel sang một `WritableByteChannel`. Khi target là socket channel, JVM có thể dùng cơ chế tối ưu của hệ điều hành như sendfile nếu nền tảng và điều kiện cho phép.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileSender {
    public static void transfer(Path path, SocketChannel client)
            throws IOException {
        try (FileChannel file = FileChannel.open(path, StandardOpenOption.READ)) {
            long position = 0;
            long size = file.size();

            while (position < size) {
                long sent = file.transferTo(position, size - position, client);

                if (sent > 0) {
                    position += sent;
                    continue;
                }

                // transferTo có thể trả 0 khi target tạm thời không nhận thêm,
                // hoặc khi không còn dữ liệu. Với non-blocking socket, hãy
                // chờ OP_WRITE rồi thử lại; tránh vòng lặp bận.
                waitUntilWritable(client);
            }
        }
    }

    private static void waitUntilWritable(SocketChannel client)
            throws IOException {
        // Placeholder: tích hợp Selector/deadline của server tại đây.
        // Không dùng Thread.yield() hoặc busy-loop làm cơ chế chờ production.
        throw new UnsupportedOperationException("Implement selector wait");
    }
}
~~~

Đây là khung minh họa cách theo dõi `position`; `waitUntilWritable()` là placeholder cần được triển khai theo mô hình I/O của ứng dụng. Với socket blocking, `transferTo()` có thể vẫn trả về ít byte hơn yêu cầu, nên vòng lặp cập nhật position vẫn cần thiết. Với socket non-blocking, khi không tiến triển, hãy đăng ký/đợi `OP_WRITE` thay vì quay vòng liên tục.

`transferTo()` không bảo đảm JVM luôn dùng zero-copy. Việc tối ưu phụ thuộc hệ điều hành, filesystem, loại channel, TLS, giới hạn kernel và phiên bản JDK. API giúp ứng dụng mô tả ý định chuyển dữ liệu giữa channel; runtime quyết định cơ chế khả dụng.

## 6. `sendfile()`, `mmap()` và copy qua user space

Có nhiều cách triển khai server gửi file:

| Cách | Đường đi dữ liệu khái quát | Đặc điểm |
|---|---|---|
| `read()` + `write()` | Page cache → user buffer → socket buffer | Dễ biến đổi dữ liệu, nhưng payload thường đi qua user space và có thêm copy. |
| `mmap()` + `write()` | File được ánh xạ vào address space; `write()` gửi vùng nhớ qua socket | Tránh một lần `read()` copy tường minh, nhưng write thường vẫn phải chuyển dữ liệu vào kernel socket path. |
| `sendfile()` | File/page cache → kernel-assisted socket transfer | Có thể tránh copy payload qua user buffer và giảm system-call overhead. |
| `splice()` | Chuyển dữ liệu giữa file descriptor qua pipe trong kernel | Có thể xây dựng pipeline kernel-to-kernel; cần pipe và quản lý backpressure. |
| `FileChannel.transferTo()` | Java API yêu cầu chuyển channel-to-channel | Có thể được ánh xạ sang sendfile hoặc cơ chế tối ưu tương đương; không bảo đảm trên mọi nền tảng. |

`mmap()` không tự động là zero-copy khi gửi qua socket. Nếu ứng dụng đọc vùng nhớ ánh xạ rồi gọi `write()`, kernel vẫn có thể copy payload vào socket buffer. Ngược lại, `sendfile()` có thể giảm copy nhưng không cho ứng dụng dễ sửa từng byte trước khi gửi.

`splice()` trên Linux cho phép chuyển dữ liệu giữa file descriptor thông qua pipe mà không cần đưa payload vào user-space buffer theo cách thông thường. Đây là API mức thấp hơn, cần hiểu pipe capacity, partial transfer và readiness. Không nên chọn nó chỉ vì tên gọi; đo lợi ích trong workload thực tế.

## 7. Khi nào zero-copy/sendfile phát huy tác dụng?

Lợi ích thường rõ hơn khi:

- Server gửi file tĩnh hoặc nội dung đã có sẵn, không cần biến đổi từng byte.
- Payload lớn hoặc số lượng kết nối truyền file cao.
- CPU hoặc memory bandwidth đang là nút thắt do copy dữ liệu.
- Dữ liệu có thể phục vụ từ page cache hoặc storage đủ nhanh.
- Server có thể chuyển file trực tiếp đến socket và quản lý partial transfer hiệu quả.

Ví dụ phù hợp:

- Web server phục vụ file tĩnh, package, image hoặc video đã encode.
- File download service gửi nội dung bất biến theo offset.
- Proxy nội bộ chuyển tiếp file hoặc object mà không cần inspect payload ở user space.
- Backup/distribution service truyền blob lớn qua TCP.

Lợi ích có thể nhỏ khi:

- Payload nhỏ, overhead network hoặc latency chiếm phần lớn thời gian.
- Server bị giới hạn bởi disk I/O, mạng, TLS encryption, compression hoặc application logic thay vì memory copy.
- Dữ liệu cần sửa, lọc, nén, mã hóa ở user space trước khi gửi.
- File không có trong page cache và storage chậm.
- Runtime hoặc hệ điều hành không hỗ trợ fast path cho loại channel đang dùng.

Zero-copy không tăng băng thông của đường truyền và không làm RTT giảm. Nó tối ưu đường đi dữ liệu trong host. Nếu bottleneck nằm ở router, WAN, congestion window, receiver hoặc disk, giảm copy trong host có thể không cải thiện throughput đầu-cuối.

## 8. TLS, compression và các trường hợp làm thay đổi fast path

### TLS

Với TLS kết thúc trong user space, ứng dụng thường phải lấy plaintext, mã hóa thành TLS records rồi gửi ciphertext. Điều này đòi hỏi xử lý dữ liệu ở user space và có thể ngăn đường `sendfile()` đơn giản.

Một số nền tảng hỗ trợ **kTLS (kernel TLS)** để chuyển một phần TLS record processing vào kernel và có thể kết hợp một số đường truyền file tối ưu. Tuy nhiên, khả năng này phụ thuộc kernel, cipher suite, cấu hình TLS, NIC và thư viện/runtime. Không được giả định `sendfile()` qua một TLS socket luôn zero-copy.

### Compression hoặc biến đổi nội dung

Nếu server phải nén file, thêm watermark, lọc byte, thay thế nội dung hoặc tạo payload theo từng người dùng, dữ liệu cần được xử lý trước hoặc trong lúc gửi. Một pipeline có thể dùng buffer ứng dụng, worker hoặc API khác; lợi ích của sendfile có thể giảm vì payload không còn là nội dung file nguyên trạng.

### Range request và offset

`sendfile()` hỗ trợ gửi một vùng của file bằng offset và count. Điều này phù hợp với HTTP range hoặc resume download, nhưng ứng dụng phải xác thực range, kiểm tra overflow, bảo đảm offset nằm trong file và xử lý trường hợp file thay đổi giữa lúc xác định size và gửi.

## 9. Backpressure và partial transfer

Fast path không loại bỏ backpressure. Socket có thể không nhận thêm dữ liệu vì send buffer đầy, receiver quảng bá receive window nhỏ hoặc congestion control giới hạn dữ liệu đang bay. `sendfile()` và `transferTo()` đều có thể trả ít byte hơn số lượng yêu cầu.

Một sender cần duy trì:

- File descriptor/channel còn mở trong suốt transfer.
- Offset hiện tại và số byte còn lại.
- Trạng thái chờ socket writable.
- Deadline, cancellation và chính sách retry khi client ngắt kết nối.
- Thứ tự giữa header, file body và dữ liệu ứng dụng tiếp theo.

~~~mermaid
flowchart TD
    A[Offset hiện tại và remaining bytes] --> B[Gọi sendfile / transferTo]
    B --> C{Số byte trả về}
    C -->|Lớn hơn 0| D[Cập nhật offset và remaining]
    D --> E{Còn dữ liệu?}
    E -->|Có| B
    E -->|Không| F[Transfer hoàn tất]
    C -->|0 hoặc tạm thời không tiến triển| G[Kiểm tra EOF / chờ writable / deadline]
    G --> B
    C -->|Lỗi| H[Xử lý disconnect hoặc I/O error]
~~~

Nếu socket non-blocking, `EAGAIN`/`EWOULDBLOCK` hoặc kết quả 0 cần được xử lý bằng readiness event. Không lặp liên tục vì sẽ gây busy-loop và tiêu tốn CPU. Nếu peer đóng kết nối, ứng dụng cần dừng transfer và giải phóng file descriptor.

## 10. An toàn khi phục vụ file

Zero-copy chỉ tối ưu đường truyền; nó không làm file serving tự an toàn. Server vẫn phải:

- Ánh xạ URL/path sang file trong thư mục được phép; không nối chuỗi path từ input chưa kiểm tra.
- Ngăn path traversal và kiểm tra quyền truy cập.
- Xác định kích thước và loại nội dung phù hợp.
- Không để client yêu cầu offset/count vượt file hoặc gây overflow.
- Giới hạn số transfer đồng thời, tốc độ và thời gian giữ file descriptor.
- Xử lý file bị thay thế, truncate hoặc sửa trong lúc transfer theo semantics đã chọn.
- Không giả định TCP ACK nghĩa là client đã ghi file thành công; cần xác nhận tầng ứng dụng nếu nghiệp vụ cần.

Khi gửi nội dung file nhạy cảm, TLS và kiểm soát truy cập vẫn cần thiết. Zero-copy không cung cấp mã hóa, xác thực hay phân quyền.

## 11. Đo hiệu quả thay vì chỉ tin tên API

Để biết sendfile có thực sự giúp workload, so sánh cùng một server và cùng điều kiện:

1. Dùng cùng file, kích thước, client, số kết nối và giới hạn băng thông.
2. Đo baseline `read()` + `write()` và phiên bản `sendfile()`/`transferTo()`.
3. Đo throughput, thời gian hoàn tất, CPU user/system, context switches và memory bandwidth nếu có.
4. Theo dõi disk read, page cache hit, socket queue, retransmission và network utilization.
5. Thử cả file nhỏ và file lớn, cache nóng và cache lạnh, một kết nối và nhiều kết nối.
6. Kiểm tra TLS/compression nếu production có sử dụng chúng.
7. Lặp lại phép đo và báo cáo phân vị latency, không chỉ trung bình.

Một số công cụ trên Linux:

~~~bash
time curl -o /dev/null http://127.0.0.1:8080/large-file.bin
pidstat -p <PID> 1
perf stat -p <PID> -e task-clock,context-switches,cpu-migrations,page-faults
ss -tinm
~~~

Thay `<PID>` bằng process ID của server và URL bằng endpoint thử nghiệm. Các event `perf` khả dụng phụ thuộc CPU/kernel và quyền hệ thống; không phải mọi máy đều hỗ trợ cùng bộ đếm. Đo trên loopback có thể giúp cô lập CPU/memory path nhưng không đại diện cho NIC hoặc WAN.

Wireshark hoặc packet capture giúp kiểm tra throughput, segment size, retransmission, RTT và thời gian truyền. Capture không thể tự chứng minh kernel đã dùng zero-copy; cần kết hợp số liệu CPU/system calls, tracing hoặc tài liệu runtime/platform.

## 12. Chẩn đoán khi sendfile không nhanh hơn

Nếu bật sendfile mà throughput không tăng hoặc CPU không giảm, hãy kiểm tra theo thứ tự:

1. **Xác định bottleneck:** CPU copy, disk, network, TLS, compression hay receiver.
2. **Kiểm tra fast path:** runtime/kernel có hỗ trợ tổ hợp file descriptor và socket đang dùng không?
3. **Kiểm tra partial transfer:** ứng dụng có lặp đúng offset, chờ writable và tránh busy-loop không?
4. **Kiểm tra cache:** file có trong page cache hay mỗi request đều chờ storage?
5. **Kiểm tra TLS:** mã hóa có diễn ra trong user space hay có kTLS được hỗ trợ không?
6. **Kiểm tra kích thước file:** payload quá nhỏ có thể khiến chi phí thiết lập và metadata lớn hơn lợi ích.
7. **Kiểm tra mạng:** congestion, receive window, retransmission hoặc bandwidth cap có đang giới hạn tốc độ không?
8. **So sánh CPU user/system:** copy user-space giảm nhưng kernel processing hoặc TLS có thể vẫn chiếm CPU.

## 13. Những nhầm lẫn thường gặp

- **“Zero-copy nghĩa là không có lần copy nào.”** Nó thường giảm copy giữa kernel và user space; page cache, socket path, driver và NIC vẫn có thể thực hiện thao tác dữ liệu.
- **“`sendfile()` gửi thẳng từ đĩa đến NIC.”** Dữ liệu thường đi qua page cache/kernel networking path; storage và NIC có thể dùng DMA nhưng không phải một đường vật lý trực tiếp đơn giản.
- **“Một lần `sendfile()` gửi hết count.”** API có thể trả partial transfer; phải cập nhật offset và lặp.
- **“`mmap()` rồi `write()` chắc chắn zero-copy.”** Write qua socket vẫn có thể copy dữ liệu vào kernel socket buffer.
- **“Java `transferTo()` luôn dùng sendfile.”** JVM chỉ có thể dùng fast path khi nền tảng và điều kiện cho phép; không có bảo đảm cho mọi runtime/channel.
- **“TLS không ảnh hưởng zero-copy.”** TLS user-space thường cần xử lý plaintext/ciphertext và có thể làm mất fast path; kTLS hỗ trợ một số trường hợp cụ thể.
- **“Zero-copy làm TCP nhanh hơn trong mọi trường hợp.”** Nó không sửa bottleneck ở mạng, disk, congestion control, receiver hoặc logic ứng dụng.
- **“TCP ACK nghĩa là file đã được lưu trên máy khách.”** ACK chỉ xác nhận dữ liệu ở tầng transport; ứng dụng cần xác nhận riêng nếu cần biết file đã được ghi thành công.

## Ghi nhớ

Đường truyền file bằng `read()` rồi `write()` thường đưa payload qua user-space buffer và có thể tạo thêm copy cùng system-call overhead. `sendfile()` trên Linux và `FileChannel.transferTo()` trong Java cho phép kernel/runtime chuyển dữ liệu từ file sang socket với khả năng giảm copy payload qua user space. Zero-copy là tối ưu đường đi dữ liệu, không phải cam kết không có bất kỳ copy hay xử lý nào. Các API có thể trả partial transfer, nên phải quản lý offset, remaining bytes, readiness và backpressure. TLS user-space, compression hoặc biến đổi nội dung có thể làm giảm lợi ích; kTLS và fast path phụ thuộc nền tảng. Chỉ kết luận hiệu quả sau khi đo throughput, CPU, system calls, cache, disk và network trong workload tương tự production.
