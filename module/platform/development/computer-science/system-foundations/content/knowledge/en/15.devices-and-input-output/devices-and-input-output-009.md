# Zero-copy: những lần sao chép có thể tránh và các điều kiện áp dụng

Khi một ứng dụng đọc file, gửi dữ liệu qua mạng hoặc trao đổi dữ liệu với thiết bị, dữ liệu thường đi qua nhiều vùng nhớ. Mỗi lần sao chép giữa các buffer có thể tiêu tốn chu kỳ CPU, băng thông bộ nhớ và thời gian. Với tải I/O lớn, chi phí sao chép có thể trở thành nút thắt dù thiết bị lưu trữ hoặc mạng vẫn còn khả năng xử lý thêm dữ liệu.

Zero-copy là nhóm kỹ thuật tổ chức đường đi dữ liệu để tránh những lần sao chép payload không cần thiết giữa các buffer. Hệ điều hành có thể chuyển tham chiếu đến các trang nhớ, ánh xạ cùng vùng nhớ vào nhiều không gian địa chỉ hoặc cho thiết bị truy cập buffer bằng DMA. Nhờ đó CPU giảm công việc copy byte và có thể dành thời gian cho xử lý khác.

Zero-copy không có nghĩa dữ liệu không di chuyển qua bus, không có lần đọc/ghi bộ nhớ hay không cần đồng bộ. Thiết bị vẫn phải đọc hoặc ghi dữ liệu; CPU vẫn phải quản lý quyền sở hữu buffer, địa chỉ DMA, thời điểm hoàn tất và tính nhất quán. Hiệu quả phụ thuộc vào loại thiết bị, driver, hệ điều hành, kích thước dữ liệu và cách ứng dụng sử dụng buffer.

Sau bài học, người học có thể:

- Giải thích một lần sao chép payload khác với thao tác DMA như thế nào.
- Phân tích đường đi dữ liệu trong mô hình đọc file rồi gửi socket truyền thống.
- Mô tả cách sendfile, splice, mmap, MSG_ZEROCOPY, io_uring, AF_XDP và RDMA giảm sao chép.
- Nhận diện điều kiện về buffer, thiết bị, driver, vòng đời dữ liệu và đồng bộ để zero-copy hoạt động.
- Đánh giá chi phí pin bộ nhớ, ánh xạ DMA, cache, NUMA và các trường hợp phải fallback sang copy.
- Chọn kỹ thuật phù hợp và đo hiệu quả trên workload thực tế.

## 1. Sao chép dữ liệu trong đường đi I/O

Một lần sao chép (copy) xảy ra khi nội dung của một vùng nhớ được đọc rồi ghi sang một vùng nhớ khác. Ví dụ, hàm memcpy() sao chép một dãy byte từ buffer nguồn sang buffer đích. CPU hoặc một engine chuyên dụng thực hiện việc đọc và ghi đó; dù CPU không trực tiếp copy, dữ liệu vẫn phải đi qua hệ thống bộ nhớ.

Cần phân biệt ba hoạt động:

- **Copy giữa các buffer:** payload được ghi từ vùng nhớ này sang vùng nhớ khác. Copy thường tiêu tốn băng thông bộ nhớ và có thể làm nóng hoặc đẩy dữ liệu khỏi cache CPU.
- **DMA (Direct Memory Access):** thiết bị hoặc bộ điều khiển DMA đọc/ghi RAM mà không yêu cầu CPU copy từng byte. DMA vẫn di chuyển dữ liệu qua bus và hệ thống bộ nhớ.
- **Chia sẻ hoặc chuyển tham chiếu:** nhiều thành phần cùng truy cập một vùng nhớ hoặc kernel chuyển quyền sở hữu/tham chiếu đến trang nhớ. Cách này có thể tránh copy payload nhưng đòi hỏi quản lý vòng đời và quyền truy cập.

### Đường đi truyền thống: đọc file rồi gửi qua TCP

Giả sử ứng dụng đọc một file từ ổ đĩa rồi gửi nội dung qua socket. Với I/O có buffer thông thường, một đường đi phổ biến có thể gồm:

1. Bộ điều khiển lưu trữ đọc dữ liệu từ thiết bị và DMA dữ liệu vào page cache của kernel.
2. Lời gọi read() copy dữ liệu từ page cache sang buffer của tiến trình người dùng.
3. Lời gọi write() hoặc send() copy dữ liệu từ buffer người dùng vào buffer socket trong kernel.
4. Driver mạng chuẩn bị descriptor và NIC dùng DMA để đọc dữ liệu từ bộ nhớ trước khi phát frame.

Trong mô hình này, CPU thường thực hiện hai lần copy payload: kernel sang user và user trở lại kernel. Hai thao tác DMA ở hai đầu là hoạt động chuyển dữ liệu giữa thiết bị và RAM, không phải hai lần CPU memcpy. Đường đi thực tế có thể khác tùy filesystem, cache, driver, giao thức và phần cứng.

~~~mermaid
flowchart TD
    A[Ổ đĩa] -->|DMA đọc| B[Page cache của kernel]
    B -->|copy 1: read| C[Buffer của ứng dụng]
    C -->|copy 2: send hoặc write| D[Buffer socket của kernel]
    D -->|DMA đọc| E[Card mạng]
    E --> F[Mạng]
~~~

Mỗi copy payload có thể làm tăng lượng dữ liệu phải đọc/ghi trong hệ thống bộ nhớ. Nếu ứng dụng gửi một file nhiều gigabyte, việc copy hai lần có thể tiêu tốn đáng kể băng thông RAM và chu kỳ CPU. Nếu có nhiều luồng I/O đồng thời, áp lực lên cache và memory controller cũng tăng.

Tuy nhiên, copy không phải lúc nào cũng xấu. Copy tạo ra buffer riêng, giúp ứng dụng có thể sửa dữ liệu, giải phóng buffer nguồn sớm hoặc tách quyền sở hữu giữa các thành phần. Zero-copy thường phải đánh đổi những tiện ích này bằng quy tắc quản lý bộ nhớ chặt chẽ hơn.

## 2. Zero-copy thực sự loại bỏ điều gì?

Zero-copy thường nhằm loại bỏ copy payload giữa các vùng buffer mà kernel và ứng dụng có thể chia sẻ hoặc tham chiếu an toàn. Nó không nhất thiết loại bỏ:

- DMA giữa thiết bị và RAM.
- Đọc/ghi dữ liệu từ RAM vào cache hoặc từ cache ra RAM.
- Việc tạo descriptor, metadata, packet header hay cấu trúc quản lý.
- Chuyển đổi định dạng, mã hóa, nén, kiểm tra checksum hoặc phân mảnh dữ liệu.
- Các bản copy fallback khi đường đi không hỗ trợ chia sẻ trang nhớ.
- Chi phí page fault, pin/unpin trang, ánh xạ IOMMU và đồng bộ cache.

Vì vậy, khi nói một API là zero-copy, cần xác định rõ copy nào được tránh, trong đường đi nào và trên tổ hợp kernel/driver/phần cứng nào. Một API có thể cung cấp đường zero-copy khi đủ điều kiện nhưng vẫn dùng copy trong một số trường hợp.

### So sánh các cách tiếp cận

| Cách làm | Copy payload có thể tránh | Điều vẫn cần làm |
|---|---|---|
| read() rồi send() | Không tránh được hai copy phổ biến trong mô hình nêu trên | CPU copy giữa page cache, user buffer và socket buffer |
| sendfile() | Có thể tránh copy page cache sang user rồi copy ngược vào socket | Kernel quản lý tham chiếu trang, socket buffer và DMA của NIC |
| splice() qua pipe | Có thể chuyển tham chiếu trang giữa các endpoint hỗ trợ | Cần pipe và endpoint tương thích; có thể fallback |
| mmap() | Tránh copy page cache sang buffer riêng của ứng dụng | Page fault, ánh xạ trang; send() thông thường vẫn có thể copy |
| MSG_ZEROCOPY | Có thể tránh copy payload từ user buffer vào kernel socket buffer | Pin/giữ trang, DMA, thông báo hoàn tất và quản lý buffer |
| AF_XDP zero-copy hoặc RDMA | Có thể cho NIC DMA trực tiếp vào/ra vùng buffer ứng dụng đã đăng ký | Cần phần cứng/driver hỗ trợ, đăng ký bộ nhớ và quản lý ownership |

## 3. sendfile: truyền dữ liệu file qua socket trong kernel

sendfile() cho phép chuyển dữ liệu từ một file descriptor sang một file descriptor khác mà không buộc ứng dụng đọc payload vào buffer người dùng rồi gửi lại. Trường hợp thường gặp là gửi file từ filesystem qua TCP socket.

~~~c
#include <sys/sendfile.h>
#include <sys/types.h>
#include <unistd.h>

ssize_t send_file(int socket_fd, int file_fd, off_t *offset, size_t length) {
    size_t total = 0;

    while (total < length) {
        ssize_t n = sendfile(
            socket_fd,
            file_fd,
            offset,
            length - total
        );

        if (n > 0) {
            total += (size_t)n;
            continue;
        }

        if (n == 0) {
            break;  // Đã đến cuối file
        }

        // Mã thực tế phải xử lý EINTR, EAGAIN và lỗi khác.
        return -1;
    }

    return (ssize_t)total;
}
~~~

Ứng dụng chỉ yêu cầu kernel chuyển một đoạn file sang socket. Với đường đi hỗ trợ zero-copy, kernel có thể tham chiếu đến các trang trong page cache khi tạo packet buffer; NIC đọc các trang đó bằng DMA. Nhờ vậy, payload không cần đi qua buffer trung gian của ứng dụng.

sendfile() đặc biệt hữu ích cho máy chủ HTTP, máy chủ tải file, proxy hoặc dịch vụ chuyển tiếp nội dung tĩnh. Ứng dụng không cần biến đổi từng byte payload nên kernel có thể chuyển dữ liệu trực tiếp hơn.

Một số giới hạn cần lưu ý:

- sendfile() có thể trả về ít byte hơn số byte yêu cầu; ứng dụng phải tiếp tục cho đến khi gửi đủ hoặc gặp lỗi.
- Socket không blocking có thể trả EAGAIN; ứng dụng cần chờ socket sẵn sàng rồi tiếp tục.
- Không phải mọi cặp file descriptor hoặc mọi filesystem đều hỗ trợ cùng một đường tối ưu.
- Mã hóa, nén, biến đổi nội dung hoặc xử lý theo từng byte có thể làm mất lợi thế của sendfile(), trừ khi hệ thống có đường offload tương ứng.
- Kernel hoặc driver có thể phải dùng copy fallback khi không thể tham chiếu trang nguồn trực tiếp.

## 4. splice: chuyển dữ liệu qua pipe

splice() là lời gọi Linux cho phép chuyển dữ liệu giữa các file descriptor mà không cần copy qua buffer người dùng. Ít nhất một đầu của thao tác splice() phải là pipe. Kernel có thể chuyển các tham chiếu đến trang nhớ qua pipe buffer thay vì sao chép payload.

Ví dụ về luồng file sang socket:

~~~c
int pipefd[2];
pipe(pipefd);

/* Ví dụ rút gọn: mã thực tế phải lặp để xử lý partial transfer,
   EINTR, EAGAIN, EOF và đóng các file descriptor đúng lúc. */
ssize_t n = splice(file_fd, NULL, pipefd[1], NULL, length, 0);
if (n > 0) {
    ssize_t sent = splice(
        pipefd[0], NULL, socket_fd, NULL, (size_t)n, 0
    );
}
~~~

Pipe ở đây là một cấu trúc trung gian trong kernel. Dữ liệu được đưa vào pipe dưới dạng pipe buffer; nếu endpoint hỗ trợ, kernel có thể chuyển tham chiếu trang đến socket mà không copy toàn bộ payload sang buffer người dùng.

splice() hữu ích khi xây dựng proxy hoặc pipeline chuyển dữ liệu giữa các file descriptor. Tuy nhiên, khả năng zero-copy phụ thuộc vào loại endpoint và cách driver triển khai. Nếu một endpoint không hỗ trợ trao đổi tham chiếu trang, kernel có thể phải copy dữ liệu. Pipe cũng tiêu thụ tài nguyên quản lý và làm luồng xử lý phức tạp hơn.

sendfile() thường đơn giản hơn khi chỉ cần gửi file qua socket. splice() linh hoạt hơn khi cần nối nhiều endpoint qua pipe hoặc xây dựng pipeline trong kernel.

## 5. mmap: ánh xạ file vào không gian địa chỉ tiến trình

mmap() ánh xạ một vùng file vào không gian địa chỉ ảo của tiến trình. Thay vì gọi read() để copy dữ liệu từ page cache vào một buffer riêng, tiến trình truy cập trực tiếp các trang được ánh xạ.

~~~c
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

int fd = open("data.bin", O_RDONLY);
struct stat st;
fstat(fd, &st);

void *mapped = mmap(
    NULL,
    (size_t)st.st_size,
    PROT_READ,
    MAP_PRIVATE,
    fd,
    0
);

if (mapped != MAP_FAILED) {
    const unsigned char *data = mapped;
    /* Đọc hoặc phân tích dữ liệu qua data. */
    munmap(mapped, (size_t)st.st_size);
}
close(fd);
~~~

Đây là khung minh họa, đã lược bỏ xử lý lỗi của open() và fstat(). Chương trình thực tế phải kiểm tra các lời gọi này, xử lý file rỗng vì mmap() với độ dài 0 không hợp lệ, kiểm tra MAP_FAILED và chỉ gọi munmap() cho vùng ánh xạ đã tạo thành công.

Ánh xạ file có thể tránh copy từ page cache sang buffer người dùng. Khi tiến trình chạm vào một trang chưa hiện diện trong page table, CPU có thể phát sinh page fault; kernel thiết lập ánh xạ và nạp trang nếu cần. Sau đó, CPU đọc dữ liệu qua địa chỉ ảo đã ánh xạ.

mmap() không tự động làm cho toàn bộ đường truyền trở thành zero-copy. Nếu ứng dụng lấy dữ liệu từ vùng mmap rồi gọi send() thông thường, kernel vẫn có thể copy payload vào buffer socket. Để giảm copy ở bước gửi, cần kết hợp với API hoặc đường truyền hỗ trợ phù hợp, chẳng hạn sendfile() khi nguồn là file hoặc cơ chế gửi zero-copy trên socket.

mmap() phù hợp khi ứng dụng cần truy cập ngẫu nhiên, đọc nhiều vùng của file hoặc chia sẻ dữ liệu qua ánh xạ. Cần lưu ý:

- Truy cập file quá lớn hoặc phân tán có thể gây nhiều page fault.
- Kích thước file có thể thay đổi trong lúc ánh xạ; truy cập vùng bị truncate có thể gây SIGBUS trên Linux.
- MAP_PRIVATE và MAP_SHARED có ngữ nghĩa khác nhau khi ghi.
- Việc ánh xạ tránh copy không loại bỏ nhu cầu quản lý quyền truy cập, đồng bộ và vòng đời file descriptor.

## 6. Zero-copy khi gửi socket: MSG_ZEROCOPY và io_uring

### MSG_ZEROCOPY trên Linux

Với send() thông thường, kernel thường copy dữ liệu từ buffer của ứng dụng vào bộ nhớ quản lý socket để ứng dụng có thể tái sử dụng buffer ngay sau khi lời gọi hoàn tất. Cờ MSG_ZEROCOPY cho phép một số socket trên Linux gửi dữ liệu bằng cách giữ và tham chiếu các trang của buffer người dùng thay vì copy payload ngay lập tức.

Ứng dụng thường cần bật tùy chọn SO_ZEROCOPY trên socket, sau đó gửi với MSG_ZEROCOPY. Kernel có thể pin hoặc giữ các trang liên quan trong thời gian NIC còn cần đọc chúng. Khi buffer đã có thể được tái sử dụng, kernel gửi thông báo hoàn tất qua error queue của socket.

Một vòng đời đơn giản:

1. Ứng dụng cấp phát và điền dữ liệu vào buffer.
2. Ứng dụng gửi buffer với MSG_ZEROCOPY.
3. Kernel giữ quyền tham chiếu đến buffer; ứng dụng không được sửa hoặc giải phóng vùng nhớ đó.
4. NIC đọc dữ liệu qua DMA và truyền packet.
5. Kernel thông báo hoàn tất qua error queue.
6. Ứng dụng nhận thông báo và mới tái sử dụng hoặc giải phóng buffer tương ứng.

Điểm quan trọng là việc send() trả về số byte đã nhận xử lý không đồng nghĩa buffer đã có thể được sửa ngay. Ứng dụng phải xử lý thông báo hoàn tất theo quy ước của API. Nếu ghi đè buffer quá sớm, dữ liệu gửi ra có thể bị thay đổi hoặc hỏng.

MSG_ZEROCOPY có chi phí pin trang, quản lý completion và thông báo. Với gói nhỏ, overhead này có thể lớn hơn chi phí copy; kernel có thể chọn copy fallback. Kỹ thuật thường có lợi hơn với payload lớn và tải gửi đủ cao để bù chi phí quản lý.

### io_uring và thao tác gửi zero-copy

io_uring cung cấp giao diện I/O bất đồng bộ dựa trên submission queue và completion queue. Một số thao tác gửi, như IORING_OP_SEND_ZC trên các phiên bản kernel hỗ trợ, cho phép sử dụng đường gửi zero-copy và thông báo riêng khi buffer đã hết thời gian được kernel/NIC tham chiếu.

Cần phân biệt đăng ký buffer với zero-copy. Đăng ký buffer giúp kernel biết trước vùng nhớ, có thể giảm chi phí pin/unpin hoặc thiết lập lặp lại. Bản thân việc đăng ký không bảo đảm một thao tác I/O sẽ tránh copy payload. Ứng dụng phải chọn đúng opcode và tuân thủ completion semantics của thao tác đó.

io_uring hữu ích khi dịch vụ có nhiều I/O đồng thời và muốn giảm overhead syscall hoặc quản lý completion tập trung. Zero-copy là một tùy chọn của đường dữ liệu, không phải thuộc tính tự động của mọi thao tác io_uring.

## 7. Zero-copy ở phía nhận: AF_XDP, DPDK và RDMA

Đường nhận mạng truyền thống thường có NIC DMA packet vào buffer do driver quản lý, sau đó kernel xử lý packet và cuối cùng copy payload qua socket receive buffer sang buffer người dùng khi ứng dụng gọi recv(). Với tải packet cao, copy cuối cùng có thể trở thành chi phí đáng kể.

Một số kiến trúc cho phép NIC DMA trực tiếp vào vùng nhớ ứng dụng đã đăng ký hoặc chia sẻ:

### AF_XDP

AF_XDP là socket family trên Linux dành cho xử lý packet tốc độ cao. Ứng dụng quản lý vùng nhớ UMEM và các ring để trao đổi buffer giữa ứng dụng và kernel/driver. Ở chế độ zero-copy, NIC có thể DMA packet trực tiếp vào UMEM nếu driver và phần cứng hỗ trợ. Nếu không có hỗ trợ phù hợp, hệ thống có thể dùng chế độ copy.

AF_XDP phù hợp với các ứng dụng cần kiểm soát packet ở mức thấp như load balancer, firewall hoặc hệ thống đo lường mạng. Đổi lại, ứng dụng phải quản lý ring, buffer ownership, queue và backpressure cẩn thận.

### DPDK

DPDK cho phép ứng dụng xử lý packet trong user space qua poll-mode driver. Buffer thường được cấp phát từ memory pool, thường dùng hugepage và được đăng ký/map cho DMA. NIC có thể DMA packet trực tiếp vào buffer của ứng dụng. Cách này giảm một phần đường đi qua networking stack của kernel, nhưng ứng dụng phải tự đảm nhận nhiều chức năng như quản lý queue, packet, timer và tích hợp với hệ điều hành.

DPDK có thể yêu cầu dành riêng lõi CPU, bộ nhớ và quyền truy cập thiết bị. Đây là lựa chọn phù hợp cho một số hệ thống mạng hiệu năng cao, nhưng chi phí vận hành và tích hợp lớn hơn socket thông thường.

### RDMA

RDMA (Remote Direct Memory Access) cho phép NIC truy cập vùng nhớ đã đăng ký của máy cục bộ hoặc máy từ xa theo các giao thức và cơ chế bảo vệ tương ứng. Với RDMA, ứng dụng đăng ký vùng nhớ, tạo queue pair và gửi work request. NIC thực hiện truyền dữ liệu mà CPU không cần copy payload qua nhiều buffer trung gian.

RDMA không có nghĩa bộ nhớ hoàn toàn không được truy cập hay dữ liệu không đi qua mạng. Bộ nhớ phải được đăng ký và bảo vệ; NIC vẫn thực hiện DMA; ứng dụng vẫn phải đồng bộ completion và ownership. RDMA phù hợp với cụm tính toán, lưu trữ phân tán và workload cần độ trễ thấp hoặc throughput cao.

## 8. DMA, IOMMU và quản lý buffer

Zero-copy thường dựa vào DMA để thiết bị đọc hoặc ghi trực tiếp vào RAM. Tuy nhiên, driver không thể tùy ý đưa địa chỉ ảo của tiến trình cho thiết bị. Thiết bị cần một địa chỉ DMA hợp lệ, có thể khác địa chỉ vật lý CPU nhìn thấy.

Trong Linux, driver dùng DMA API để ánh xạ buffer cho thiết bị. DMA API phối hợp với kiến trúc, IOMMU và yêu cầu cache coherence để tạo địa chỉ DMA phù hợp và đồng bộ dữ liệu khi cần. Một driver không nên tự giả định địa chỉ CPU, địa chỉ vật lý và địa chỉ DMA giống nhau.

IOMMU có thể giới hạn thiết bị chỉ truy cập những vùng bộ nhớ đã được ánh xạ. Đây là lớp bảo vệ quan trọng, đặc biệt khi thiết bị có thể thực hiện DMA và ứng dụng đăng ký buffer trực tiếp. Nếu ánh xạ sai hoặc vùng nhớ không còn hợp lệ trong khi DMA vẫn diễn ra, hệ thống có thể gặp lỗi dữ liệu hoặc lỗi thiết bị.

### Buffer ownership và thời điểm hoàn tất

Trong đường DMA, ownership của buffer cần được xác định rõ:

- Trước khi gửi, ứng dụng hoặc kernel sở hữu buffer và chuẩn bị dữ liệu.
- Khi đã bàn giao cho thiết bị, thiết bị có thể đọc hoặc ghi buffer theo chiều DMA đã cấu hình.
- Trong lúc DMA đang diễn ra, CPU không được tùy ý sửa hoặc giải phóng buffer.
- Khi nhận completion, driver hoặc ứng dụng thực hiện bước đồng bộ cần thiết rồi mới tái sử dụng buffer.

Trên hệ thống DMA không coherent, việc đồng bộ cache có thể cần thao tác cụ thể trước hoặc sau DMA. Trên hệ thống coherent, phần cứng hỗ trợ nhất quán cache nhưng driver vẫn phải tuân thủ DMA API và memory ordering. Không được tự suy luận rằng mọi nền tảng đều có cùng hành vi cache.

### Scatter-gather và giới hạn thiết bị

Dữ liệu ứng dụng có thể nằm trên nhiều trang không liên tiếp. Thiết bị hỗ trợ scatter-gather có thể nhận danh sách các đoạn nhớ thay vì yêu cầu một buffer vật lý liên tục. Nếu thiết bị hoặc driver giới hạn số đoạn, kích thước segment, boundary hay alignment, kernel có thể phải gom dữ liệu vào bounce buffer hoặc thực hiện copy.

Các điều kiện thường gặp:

- Địa chỉ và độ dài đáp ứng alignment của thiết bị hoặc API.
- Số segment và kích thước từng segment nằm trong giới hạn DMA.
- Trang nhớ còn được giữ trong suốt thời gian thiết bị truy cập.
- IOMMU có thể ánh xạ các vùng nhớ với quyền đọc/ghi đúng chiều.
- Cache được đồng bộ theo yêu cầu của nền tảng.
- Thiết bị, driver và protocol stack hỗ trợ đường truyền không copy.

## 9. Những điều kiện quyết định zero-copy có hiệu quả

Zero-copy có lợi khi tiết kiệm từ các lần copy lớn hơn chi phí quản lý vùng nhớ và đồng bộ. Những điều kiện sau thường quyết định kết quả.

### Kích thước và số lượng buffer

Copy một buffer nhỏ có thể rất nhanh vì dữ liệu nằm trong cache và memcpy được tối ưu bằng vector instruction. Chi phí pin trang, đăng ký buffer, tạo descriptor hoặc chờ completion có thể lớn hơn lợi ích. Zero-copy thường có lợi hơn khi payload lớn, số lần truyền nhiều hoặc CPU đang bị giới hạn bởi copy.

Không có ngưỡng kích thước đúng cho mọi hệ thống. Cần đo trên CPU, NIC, kernel, driver và workload thực tế.

### Vòng đời và tính bất biến của dữ liệu

Khi kernel hoặc thiết bị giữ tham chiếu đến buffer, ứng dụng phải giữ buffer còn sống và không sửa nội dung trong thời gian đó. Một API có thể yêu cầu completion notification trước khi buffer được tái sử dụng. Nếu ứng dụng không thể giữ buffer lâu như vậy, việc copy sang buffer do kernel quản lý có thể đơn giản và an toàn hơn.

### Bộ nhớ được pin và áp lực RAM

Để thiết bị DMA vào/ra buffer, kernel có thể phải pin hoặc giữ trang không được di chuyển/thu hồi trong một khoảng thời gian. Pin quá nhiều hoặc quá lâu làm giảm khả năng reclaim bộ nhớ, tăng áp lực RAM và có thể ảnh hưởng hệ thống khác. Dịch vụ phải giới hạn số byte đang bay (in-flight), số buffer đã đăng ký và thời gian giữ buffer.

### Thiết bị, driver và giao thức hỗ trợ

Zero-copy phụ thuộc cả đường đi. Một filesystem có thể hỗ trợ sendfile tốt nhưng một endpoint khác không hỗ trợ. NIC có thể hỗ trợ scatter-gather nhưng giới hạn segment. Driver có thể cần copy khi xử lý checksum, phân mảnh hoặc chuyển đổi định dạng. Khi thiếu hỗ trợ, kernel có thể fallback để bảo đảm tính đúng đắn.

### Biến đổi dữ liệu và bảo mật

Nếu ứng dụng cần nén, mã hóa, chuyển định dạng hoặc sửa header trong payload, dữ liệu có thể phải được đọc và ghi lại. Một số offload như checksum, segmentation hoặc kernel TLS có thể giữ được đường truyền hiệu quả, nhưng phụ thuộc nền tảng và cấu hình.

Buffer dùng chung hoặc được đăng ký cho DMA cũng cần được bảo vệ. Ứng dụng phải kiểm tra phạm vi và quyền truy cập, tránh để thiết bị hoặc thành phần khác đọc/ghi vùng nhớ chứa dữ liệu nhạy cảm. IOMMU, quyền mapping và quy trình unregister/unmap là một phần của ranh giới an toàn.

### NUMA và vị trí bộ nhớ

Trên máy nhiều socket, buffer có thể nằm ở node NUMA khác với CPU hoặc NIC đang xử lý. Zero-copy tránh memcpy nhưng có thể khiến thiết bị hoặc CPU truy cập bộ nhớ từ xa, tăng độ trễ và tiêu thụ liên kết liên socket. Đôi khi copy một lần sang vùng nhớ gần NIC hoặc CPU đích lại nhanh hơn việc giữ một buffer ở vị trí không thuận lợi.

## 10. Khi nào nên dùng kỹ thuật nào?

| Nhu cầu | Kỹ thuật nên xem xét | Lý do và điều kiện |
|---|---|---|
| Gửi file tĩnh qua TCP | sendfile() | Đường đi đơn giản, kernel có thể tham chiếu trang file trực tiếp |
| Chuyển dữ liệu giữa file, pipe và socket | splice() | Nối endpoint qua pipe, tránh buffer trung gian của ứng dụng nếu endpoint hỗ trợ |
| Đọc ngẫu nhiên hoặc phân tích file lớn | mmap() | Truy cập trang file qua địa chỉ ảo, tránh copy read vào buffer riêng |
| Gửi payload lớn từ buffer do ứng dụng tạo | MSG_ZEROCOPY hoặc IORING_OP_SEND_ZC | Giảm copy vào socket buffer; cần giữ buffer đến completion |
| Nhận packet tốc độ cao | AF_XDP zero-copy hoặc DPDK | NIC có thể DMA vào vùng buffer ứng dụng; yêu cầu driver/phần cứng và quản lý queue |
| Truyền dữ liệu giữa các máy hoặc node tính toán | RDMA | NIC truy cập vùng nhớ đã đăng ký; phù hợp với workload và hạ tầng hỗ trợ |
| I/O file cần bỏ qua page cache | O_DIRECT | Có thể giảm cache pollution; không tự động bảo đảm zero-copy và có yêu cầu alignment |

O_DIRECT là ví dụ quan trọng về một khái niệm dễ nhầm. Nó yêu cầu I/O trực tiếp giữa filesystem và vùng nhớ của ứng dụng theo các ràng buộc nhất định, thường bỏ qua page cache. Tuy nhiên, filesystem hoặc driver vẫn có thể dùng bounce buffer, và thao tác DMA vẫn cần ánh xạ, đồng bộ. Do đó, direct I/O không đồng nghĩa zero-copy.

## 11. Đo lường và xác minh lợi ích

Không nên đánh giá zero-copy chỉ bằng số lần gọi API hoặc nhãn của một tùy chọn. Hãy đo toàn bộ đường đi và so sánh với baseline có cùng workload.

Một quy trình đánh giá hợp lý:

1. Chọn workload đại diện: kích thước file, packet, số kết nối, số luồng, tốc độ gửi/nhận và thời gian chạy.
2. Đo baseline với read()/write() hoặc send()/recv() thông thường.
3. Thay đổi một yếu tố mỗi lần, chẳng hạn dùng sendfile() hoặc MSG_ZEROCOPY.
4. Đo throughput, latency trung vị và tail latency, CPU time, số byte copy nếu công cụ hỗ trợ, memory pressure và số buffer đang in-flight.
5. Thử nhiều kích thước payload để xác định điểm mà chi phí quản lý bắt đầu được bù bởi lượng copy tiết kiệm.
6. Lặp lại với tải đồng thời, trạng thái cache nóng/lạnh và vị trí NUMA khác nhau.
7. Kiểm tra fallback và thông báo completion, không chỉ đo trường hợp lý tưởng.

Một số công cụ trên Linux:

~~~sh
perf stat -e cycles,instructions,cache-misses ./benchmark
strace -c ./benchmark
cat /proc/interrupts
ethtool -S eth0
~~~

perf stat cung cấp số liệu CPU và cache ở mức tổng quát. strace -c cho thấy số lượng và thời gian system call, nhưng không đo chính xác số byte memcpy trong mọi đường đi. ethtool -S có thể hiển thị bộ đếm driver/NIC tùy thiết bị. Để xác định chính xác copy path, cần kết hợp tracing, profiling kernel, tài liệu driver và phép đo ứng dụng.

Cũng cần theo dõi tính đúng đắn: dữ liệu nhận có khớp dữ liệu gửi không, buffer có bị tái sử dụng sớm không, completion có bị bỏ sót không, và hệ thống có tăng pin memory hoặc lỗi DMA khi tải cao không. Một kết quả throughput tốt nhưng làm tăng tail latency hoặc áp lực bộ nhớ có thể không phù hợp với dịch vụ sản xuất.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dùng sendfile() nhưng CPU vẫn copy nhiều | Endpoint hoặc driver không hỗ trợ đường tham chiếu trang; có fallback | Kiểm tra loại file descriptor, kernel, driver và tracing |
| MSG_ZEROCOPY làm ứng dụng phức tạp nhưng không nhanh hơn | Payload nhỏ hoặc chi phí pin/completion cao | Đo theo kích thước; dùng copy cho payload nhỏ |
| Dữ liệu gửi bị sai hoặc thay đổi | Ứng dụng sửa buffer trước khi nhận completion | Giữ buffer bất biến đến khi được phép tái sử dụng |
| Bộ nhớ tăng cao khi tải mạng lớn | Quá nhiều buffer đang được pin hoặc chưa nhận completion | Giới hạn dữ liệu in-flight và xử lý completion đầy đủ |
| DMA ghi dữ liệu không nhất quán | Thiếu đồng bộ cache hoặc dùng sai DMA API | Dùng DMA API đúng chiều và đồng bộ theo kiến trúc |
| Zero-copy chậm hơn copy một lần | Buffer nằm xa NUMA node của thiết bị hoặc CPU | Đặt buffer gần thiết bị, đo affinity và NUMA placement |
| O_DIRECT trả lỗi alignment | Địa chỉ, độ dài hoặc offset không đáp ứng yêu cầu | Kiểm tra giới hạn alignment của filesystem và thiết bị |
| Driver dùng bounce buffer | Thiết bị không thể DMA trực tiếp vùng nhớ đã cung cấp | Kiểm tra giới hạn DMA, scatter-gather và IOMMU mapping |

## 13. Những điểm cần nhớ

- Zero-copy giảm các lần copy payload giữa buffer; nó không loại bỏ DMA, bus transfer, metadata hay đồng bộ.
- DMA cho phép thiết bị đọc/ghi RAM mà không cần CPU copy từng byte, nhưng driver vẫn phải quản lý địa chỉ DMA và ownership.
- read() rồi send() thường có copy từ page cache sang user buffer và từ user buffer sang socket buffer.
- sendfile() và splice() có thể giữ dữ liệu trong kernel và chuyển tham chiếu trang giữa các endpoint hỗ trợ.
- mmap() tránh copy từ page cache vào buffer riêng, nhưng send() thông thường vẫn có thể copy dữ liệu vào socket.
- MSG_ZEROCOPY và thao tác gửi zero-copy của io_uring yêu cầu ứng dụng giữ buffer đến khi nhận completion phù hợp.
- AF_XDP, DPDK và RDMA có thể đưa NIC DMA trực tiếp vào/ra buffer ứng dụng đã đăng ký khi phần cứng và driver hỗ trợ.
- Pin bộ nhớ, IOMMU, cache coherence, scatter-gather, alignment, NUMA và vòng đời buffer quyết định tính đúng đắn và hiệu quả.
- O_DIRECT không đồng nghĩa với zero-copy; đường direct I/O vẫn có thể cần bounce buffer.
- Chỉ nên chọn zero-copy sau khi đo workload thực tế và so sánh cả throughput, latency, CPU, bộ nhớ và độ phức tạp vận hành.

## 14. Tự kiểm tra cách hiểu

1. Trong đường đi read() rồi send() của một file, hai lần copy payload phổ biến diễn ra giữa những vùng nhớ nào?
2. Vì sao DMA từ ổ đĩa vào page cache không được tính là CPU memcpy?
3. sendfile() có thể tránh những lần copy nào khi gửi file qua TCP? Khi nào kernel vẫn có thể fallback sang copy?
4. mmap() tránh copy trong bước nào, và vì sao gọi send() thông thường sau đó vẫn có thể tạo một lần copy khác?
5. Ứng dụng gửi buffer bằng MSG_ZEROCOPY. Vì sao không được sửa hoặc giải phóng buffer ngay khi send() trả về?
6. Đăng ký buffer trong io_uring có tự động bảo đảm zero-copy cho mọi thao tác không? Hãy giải thích.
7. Một NIC hỗ trợ DMA nhưng không hỗ trợ đủ scatter-gather. Điều gì có thể xảy ra với đường zero-copy?
8. Vì sao pin quá nhiều trang nhớ có thể làm giảm độ ổn định toàn hệ thống?
9. Một ứng dụng xử lý packet cần độ trễ thấp có thể cân nhắc AF_XDP hoặc DPDK trong những điều kiện nào?
10. Vì sao O_DIRECT không đồng nghĩa với zero-copy?

Hãy vận dụng các câu hỏi này để lần theo đường đi của dữ liệu từ thiết bị đến RAM, qua kernel và ứng dụng, rồi đến thiết bị đích. Khi xác định được mỗi lần copy, mỗi lần DMA và thời điểm chuyển quyền sở hữu buffer, bạn có thể đánh giá chính xác kỹ thuật zero-copy nào phù hợp với một đường I/O cụ thể.

