# Lời gọi hệ thống, thư viện chuẩn và chi phí chuyển ranh giới

Trong module **Computer Science System Foundations**, hệ điều hành là lớp quản lý tài nguyên và cung cấp môi trường để chương trình chạy an toàn. Ứng dụng thường cần đọc tệp, gửi dữ liệu qua mạng, tạo tiến trình, cấp phát bộ nhớ hoặc lấy thời gian. Những thao tác này có thể cần quyền truy cập tài nguyên mà chương trình thông thường không được phép tự thực hiện. Hệ điều hành cung cấp một giao diện có kiểm soát gọi là **lời gọi hệ thống** (*system call*).

Trong mã nguồn, lập trình viên thường gọi hàm của thư viện chuẩn hoặc thư viện hệ thống như `printf()`, `fopen()`, `read()` hay `socket()`. Không phải lời gọi hàm nào cũng đi vào kernel. Một số hàm chỉ xử lý dữ liệu trong không gian người dùng; một số hàm là wrapper gọi system call; một số hàm có thể thực hiện nhiều system call tùy trạng thái. Hiểu ranh giới này giúp giải thích chi phí thực thi và thiết kế chương trình hiệu quả hơn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của system call trong việc yêu cầu dịch vụ từ kernel.
- Phân biệt lời gọi hàm thông thường, API thư viện và system call.
- Mô tả sự khác nhau giữa user mode và kernel mode.
- Trình bày các bước khái quát khi CPU chuyển từ chương trình người dùng vào kernel rồi quay lại.
- Phân biệt chuyển chế độ đặc quyền với chuyển ngữ cảnh tiến trình hoặc luồng.
- Nhận diện các thành phần tạo nên chi phí của một system call.
- Giải thích cách buffering, batching, memory mapping và I/O bất đồng bộ có thể giảm chi phí.
- Đo và phân tích số lượng system call cũng như thời gian thực thi trong một chương trình.

## 1. Vì sao chương trình cần system call?

Một chương trình đang chạy thường ở **user mode** (chế độ người dùng). Ở chế độ này, chương trình có quyền hạn giới hạn: nó không thể tùy ý truy cập bộ nhớ của kernel, điều khiển thiết bị phần cứng hoặc thay đổi trạng thái bảo vệ của toàn hệ thống. Giới hạn đó giúp cô lập các ứng dụng và ngăn một lỗi trong chương trình thông thường trực tiếp làm hỏng toàn bộ hệ thống.

Nhưng ứng dụng vẫn cần sử dụng tài nguyên do hệ điều hành quản lý. Ví dụ:

- Đọc hoặc ghi nội dung của tệp.
- Tạo tiến trình mới hoặc kết thúc tiến trình.
- Cấp phát thêm vùng nhớ ảo hoặc thay đổi quyền truy cập trang nhớ.
- Gửi hoặc nhận dữ liệu qua socket mạng.
- Chờ sự kiện từ thiết bị hoặc một luồng khác.
- Lấy thông tin về tiến trình, người dùng hoặc thời gian hệ thống.

Các thao tác này cần kernel kiểm tra quyền, quản lý trạng thái dùng chung và phối hợp với phần cứng. **System call** là cơ chế để chương trình yêu cầu kernel thực hiện một dịch vụ như vậy.

Ví dụ, ứng dụng không tự đọc trực tiếp các sector của ổ đĩa. Nó yêu cầu đọc một tệp qua API hệ thống; kernel kiểm tra quyền truy cập, tra cứu hệ thống tệp, phối hợp cache và driver lưu trữ rồi trả kết quả cho ứng dụng.

## 2. Phân biệt function call, library API và system call

Ba khái niệm này thường xuất hiện cạnh nhau nhưng nằm ở các lớp khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Function call | Chuyển điều khiển đến một hàm trong chương trình hoặc thư viện theo quy ước gọi hàm | Gọi `calculate_total()` |
| Library API | Giao diện hàm do thư viện cung cấp cho lập trình viên | `printf()`, `fopen()`, `std::filesystem` |
| System call | Giao diện có kiểm soát để yêu cầu kernel thực hiện dịch vụ | `read()`, `write()`, `openat()`, `mmap()` trên hệ POSIX/Linux |

Một lời gọi hàm thông thường thường chỉ thay đổi luồng điều khiển trong user space: chương trình truyền đối số theo calling convention, nhảy đến mã hàm và nhận kết quả. Nó không nhất thiết phải chuyển CPU sang kernel mode.

Một library API có thể:

- Tính toán hoàn toàn trong user space.
- Quản lý bộ đệm hoặc cấu trúc dữ liệu trong thư viện.
- Gọi một hoặc nhiều system call.
- Chọn giữa nhiều đường thực thi tùy trạng thái hoặc nền tảng.

System call là ranh giới dịch vụ do kernel cung cấp. API thư viện có thể thuận tiện và ổn định hơn cho ứng dụng, trong khi system call là cơ chế thấp hơn mà thư viện sử dụng khi cần quyền của kernel.

### Ví dụ: `printf()` và `write()`

`printf()` là hàm thư viện chuẩn C. Nó định dạng dữ liệu, có thể chuyển số thành chuỗi, xử lý định dạng và thường ghi kết quả vào bộ đệm của `FILE*`. Khi bộ đệm cần được đẩy ra, thư viện có thể gọi system call như `write()` để chuyển byte xuống kernel.

`write()` trên hệ POSIX là giao diện system call được cung cấp qua wrapper của thư viện C. Nó yêu cầu kernel ghi một số byte vào file descriptor. Ngay cả khi `write()` trả về thành công, điều đó thường chỉ có nghĩa kernel đã chấp nhận một số byte; chưa chắc dữ liệu đã được ghi vật lý xuống thiết bị lưu trữ. Việc đồng bộ dữ liệu bền vững có thể cần các thao tác khác như `fsync()` tùy yêu cầu.

Ví dụ:

```c
#include <stdio.h>
#include <unistd.h>

int main(void) {
    printf("Hello from stdio\n");
    write(STDOUT_FILENO, "Hello from write\n", 17);
    return 0;
}
```

Trong chương trình này, `printf()` có thể chỉ cập nhật bộ đệm user-space, còn `write()` yêu cầu kernel xử lý ngay thao tác ghi theo giao diện file descriptor. Số system call thực tế phụ thuộc buffering, trạng thái luồng, môi trường chạy và cách thư viện triển khai.

## 3. User mode và kernel mode

CPU hỗ trợ các mức đặc quyền để hệ thống phân chia quyền thực thi. Trên nhiều kiến trúc phổ biến, kernel chạy ở mức đặc quyền cao nhất mà hệ điều hành sử dụng, còn ứng dụng chạy ở mức hạn chế hơn. Các thuật ngữ thường gặp là:

- **User mode:** chương trình ứng dụng chạy với quyền hạn hạn chế, chỉ truy cập không gian địa chỉ và tài nguyên được cấp phép.
- **Kernel mode:** kernel chạy với quyền truy cập đặc biệt để quản lý bộ nhớ, tiến trình, thiết bị, ngắt và các tài nguyên hệ thống.

Tên và cách triển khai mức đặc quyền khác nhau theo kiến trúc CPU. Ví dụ, x86-64 có các privilege level (ring), trong đó kernel hệ điều hành thông thường chạy ở ring 0 và ứng dụng ở ring 3. ARM sử dụng các exception level. Đây là chi tiết triển khai; ý tưởng chung là ứng dụng không được tự ý thực hiện thao tác đặc quyền.

Khi ứng dụng cần một dịch vụ kernel, CPU thực hiện một chuyển đổi có kiểm soát vào kernel mode. Kernel kiểm tra yêu cầu, thực hiện hoặc khởi động thao tác, rồi trả kết quả về user mode.

### System call không phải lệnh gọi hàm thông thường

Một system call không đơn giản là `call` đến một hàm kernel ở địa chỉ bất kỳ. CPU có cơ chế chuyển quyền đặc biệt, chẳng hạn lệnh `syscall` trên x86-64 hoặc cơ chế exception/supervisor call trên các kiến trúc khác. Cơ chế này chuyển điều khiển đến điểm vào kernel đã được cấu hình, chuyển sang ngữ cảnh đặc quyền và thiết lập trạng thái cần thiết.

Ứng dụng không nên tự viết mã gọi trực tiếp địa chỉ kernel. Thay vào đó, nó gọi wrapper/API được hệ điều hành và thư viện cung cấp; wrapper tuân thủ system call ABI của nền tảng.

## 4. Một system call diễn ra như thế nào?

Chi tiết khác nhau giữa hệ điều hành và kiến trúc CPU, nhưng luồng khái quát thường gồm các bước:

1. **Ứng dụng gọi API:** chương trình gọi wrapper của thư viện hoặc một giao diện hệ thống.
2. **Chuẩn bị đối số:** wrapper đặt số hiệu system call và các tham số theo ABI, thường trong thanh ghi hoặc vùng dữ liệu được quy định.
3. **Chuyển vào kernel:** wrapper thực thi lệnh chuyển quyền như `syscall` hoặc cơ chế tương ứng.
4. **Kernel tiếp nhận:** CPU chuyển đến điểm vào system call; kernel lưu hoặc thiết lập trạng thái cần thiết và xác định dịch vụ được yêu cầu.
5. **Kiểm tra và xử lý:** kernel xác thực tham số, quyền truy cập, địa chỉ bộ nhớ và trạng thái tài nguyên; sau đó thực hiện thao tác hoặc đưa yêu cầu vào hàng đợi.
6. **Trả kết quả:** kernel đặt kết quả hoặc mã lỗi theo ABI rồi chuyển CPU về user mode.
7. **Wrapper trả về:** thư viện chuyển kết quả thành quy ước API mà chương trình sử dụng, ví dụ trả số byte hoặc báo lỗi qua `errno`.

```mermaid
sequenceDiagram
    participant App as Ứng dụng (user mode)
    participant Lib as Wrapper thư viện
    participant CPU as Cơ chế system call
    participant Kernel as Kernel (kernel mode)
    App->>Lib: gọi read(fd, buffer, size)
    Lib->>Lib: đặt số hiệu và tham số theo ABI
    Lib->>CPU: thực thi lệnh chuyển quyền
    CPU->>Kernel: vào điểm tiếp nhận system call
    Kernel->>Kernel: kiểm tra quyền, tham số và xử lý I/O
    Kernel-->>CPU: kết quả hoặc mã lỗi
    CPU-->>Lib: quay lại user mode
    Lib-->>App: trả số byte hoặc báo lỗi
```

Với thao tác I/O, kernel có thể hoàn tất ngay nếu dữ liệu đã có trong cache hoặc thiết bị sẵn sàng. Nếu phải chờ, kernel có thể đặt luồng vào trạng thái chờ và cho scheduler chạy luồng khác. Khi sự kiện hoàn tất, luồng có thể được đánh thức và tiếp tục. Vì vậy, một system call có thể chỉ mất một khoảng ngắn để vào kernel, hoặc có thể khiến ứng dụng chờ lâu do I/O.

## 5. Chi phí chuyển ranh giới gồm những gì?

Một system call có chi phí cao hơn một function call thông thường vì CPU và kernel phải thực hiện thêm công việc để duy trì cách ly và quản lý tài nguyên. Tuy nhiên, không có một con số cố định áp dụng cho mọi system call. Chi phí phụ thuộc CPU, kiến trúc, kernel, trạng thái cache, loại thao tác và tải hệ thống.

Các thành phần chi phí có thể gồm:

- **Chuyển quyền đặc quyền:** CPU chuyển từ user mode sang kernel mode rồi quay lại.
- **Lưu và khôi phục trạng thái:** kernel cần bảo toàn các thanh ghi và trạng thái thực thi theo ABI và quy tắc kiến trúc.
- **Dispatch và kiểm tra:** kernel xác định system call, kiểm tra tham số, quyền truy cập và tính hợp lệ của vùng nhớ.
- **Tra cứu tài nguyên:** tìm file descriptor, socket, cấu trúc tiến trình hoặc đối tượng kernel liên quan.
- **Sao chép dữ liệu:** một số thao tác cần copy dữ liệu giữa user space và kernel space.
- **Ảnh hưởng cache và TLB:** chuyển luồng điều khiển và truy cập cấu trúc kernel có thể làm thay đổi trạng thái cache hoặc TLB.
- **Chờ và lập lịch:** thao tác có thể phải đợi thiết bị hoặc tài nguyên; scheduler có thể chạy luồng khác trong thời gian đó.

Không phải system call nào cũng chịu tất cả chi phí này. Ví dụ, một system call truy vấn thông tin nhỏ có thể hoàn tất nhanh; một system call đọc tệp có thể chủ yếu mất thời gian chờ thiết bị lưu trữ hoặc mạng.

### Chuyển mode không đồng nghĩa context switch

Hai khái niệm này rất dễ bị nhầm:

- **Mode switch** là chuyển giữa user mode và kernel mode trong khi vẫn xử lý luồng gọi system call.
- **Context switch** là chuyển CPU từ một luồng hoặc tiến trình đang chạy sang một luồng hoặc tiến trình khác, cần lưu và khôi phục trạng thái thực thi tương ứng.

Một system call có thể vào kernel và quay lại mà không có context switch. Context switch có thể xảy ra nếu luồng bị chặn chờ I/O, hết thời gian CPU hoặc scheduler quyết định chạy luồng khác. Ngược lại, một số context switch được kích hoạt bởi timer interrupt hoặc sự kiện khác mà không bắt nguồn từ system call của luồng đang chạy.

Ví dụ, `getpid()` trên Linux thường hoàn tất nhanh trong kernel hoặc có thể được tối ưu tùy môi trường. `read()` từ một tệp đang có dữ liệu trong page cache có thể trả về mà không cần chờ thiết bị. Nhưng `read()` từ socket chưa có dữ liệu có thể làm luồng bị chặn; khi đó scheduler có thể chuyển sang luồng khác. Hai trường hợp đều gọi cùng API nhưng thời gian thực thi khác đáng kể.

## 6. Vì sao thư viện chuẩn có thể giảm số system call?

Thư viện chuẩn thường cung cấp tiện ích cao hơn system call và có thể giữ trạng thái trong user space để giảm số lần vào kernel.

### Buffering

Thư viện I/O có bộ đệm có thể gom nhiều thao tác ghi nhỏ thành một lần ghi lớn hơn. Ví dụ, gọi `fputc()` nhiều lần có thể chỉ cập nhật bộ đệm `FILE*`; khi bộ đệm đầy hoặc được flush, thư viện mới gọi `write()`.

```c
#include <stdio.h>

int main(void) {
    FILE *out = fopen("result.txt", "w");
    if (out == NULL) {
        return 1;
    }

    for (int i = 0; i < 1000; ++i) {
        fputc('A', out);
    }

    if (fclose(out) != 0) {
        return 1;
    }
    return 0;
}
```

Trong ví dụ, 1.000 lần gọi `fputc()` không nhất thiết tạo 1.000 system call. Thư viện có thể gom các byte trong bộ đệm rồi ghi thành một hoặc vài lần. `fclose()` sẽ flush dữ liệu còn lại trước khi đóng luồng theo quy tắc thư viện.

Buffering có thể cải thiện hiệu năng nhưng cũng ảnh hưởng thời điểm dữ liệu được chuyển xuống kernel. Nếu chương trình cần hiển thị hoặc gửi dữ liệu ngay, có thể cần `fflush()` hoặc một API phù hợp. Flush xuống kernel cũng chưa đồng nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ.

### Batching

**Batching** là gom nhiều công việc vào một lần gọi hoặc một lần trao đổi với kernel. Thay vì gọi system call cho từng phần tử, ứng dụng có thể:

- Đọc hoặc ghi một khối dữ liệu lớn hơn.
- Gom nhiều thông điệp vào một lần gửi nếu giao thức cho phép.
- Dùng API xử lý nhiều sự kiện hoặc nhiều file descriptor trong một lần chờ.
- Gửi nhiều yêu cầu I/O theo lô qua một giao diện hàng đợi.

Batching giảm số lần chuyển ranh giới trên mỗi đơn vị công việc. Tuy nhiên, lô quá lớn có thể làm tăng độ trễ của phần tử đầu tiên phải chờ đủ lô, tăng bộ nhớ đệm hoặc làm một luồng giữ tài nguyên lâu hơn. Cần chọn kích thước lô theo yêu cầu throughput và latency.

## 7. Một số đường thực thi không cần system call trực tiếp

Không phải mọi API có tên liên quan đến hệ điều hành đều luôn thực hiện system call.

### Hàm thư viện thuần user space

Các hàm như `strlen()`, `memcpy()` hoặc phép toán chuỗi thường chạy hoàn toàn trong user space. Chúng không cần kernel cấp quyền truy cập tài nguyên nên không cần chuyển ranh giới.

### vDSO trên Linux

Linux cung cấp **vDSO** (*virtual Dynamic Shared Object*) để một số thao tác hệ thống thường dùng có thể được thực hiện bằng mã chạy trong user space, sử dụng dữ liệu do kernel cập nhật. Ví dụ, một số cách đọc thời gian như `clock_gettime()` có thể được thư viện thực hiện qua vDSO mà không cần system call thực sự, tùy clock và kiến trúc.

Điều này giúp giảm chi phí cho các thao tác được gọi thường xuyên. Tuy nhiên, ứng dụng nên dùng API chuẩn thay vì phụ thuộc trực tiếp vào chi tiết vDSO.

### Memory mapping

`mmap()` trên hệ POSIX/Linux là system call tạo ánh xạ vùng nhớ vào không gian địa chỉ tiến trình. Sau khi ánh xạ, chương trình có thể truy cập dữ liệu qua load/store thông thường thay vì gọi `read()` cho từng đoạn nhỏ. Khi trang nhớ chưa có trong RAM, một page fault có thể khiến kernel nạp dữ liệu hoặc xử lý ánh xạ.

Memory mapping không loại bỏ mọi chi phí kernel: việc thiết lập ánh xạ vẫn cần system call, page fault vẫn có thể vào kernel, và việc ghi dữ liệu xuống lưu trữ vẫn cần cơ chế đồng bộ phù hợp nếu ứng dụng yêu cầu độ bền. Nó thay đổi cách truy cập dữ liệu và có thể giảm sao chép hoặc số lần gọi I/O, tùy workload.

## 8. Blocking, non-blocking và asynchronous I/O

Một system call I/O có thể có hành vi chờ khác nhau:

- **Blocking I/O:** luồng gọi chờ cho đến khi có dữ liệu, hoàn tất thao tác hoặc gặp lỗi.
- **Non-blocking I/O:** system call trả về ngay nếu hiện chưa thể hoàn tất, thường báo trạng thái như `EAGAIN` hoặc `EWOULDBLOCK`; ứng dụng thử lại sau khi nhận tín hiệu sẵn sàng.
- **Asynchronous I/O:** ứng dụng gửi yêu cầu và nhận thông báo hoàn tất sau đó, qua một giao diện bất đồng bộ.

Non-blocking không có nghĩa thao tác tự động chạy nền. Ứng dụng vẫn phải quản lý trạng thái và chờ sự kiện phù hợp. Asynchronous I/O có thể giảm thời gian luồng ứng dụng phải chờ, nhưng cần quản lý vòng đời buffer, callback hoặc completion queue.

Trên Linux, `epoll` cho phép một luồng theo dõi sự kiện sẵn sàng của nhiều file descriptor; `io_uring` cung cấp giao diện hàng đợi cho một số thao tác I/O bất đồng bộ. Đây là các cơ chế cụ thể của nền tảng, trong khi khái niệm blocking/non-blocking/asynchronous có thể xuất hiện dưới hình thức khác ở hệ điều hành khác.

## 9. Ví dụ: đọc tệp bằng thư viện và system call

Một cách đọc tệp phổ biến trong C là dùng `fread()`:

```c
#include <stdio.h>

int main(void) {
    FILE *file = fopen("input.bin", "rb");
    if (file == NULL) {
        return 1;
    }

    unsigned char buffer[4096];
    size_t count;

    while ((count = fread(buffer, 1, sizeof buffer, file)) > 0) {
        process(buffer, count);
    }

    if (ferror(file)) {
        fclose(file);
        return 1;
    }

    fclose(file);
    return 0;
}
```

`fopen()` và `fread()` là API thư viện chuẩn C. Thư viện có thể dùng file descriptor bên dưới, duy trì buffer và gọi system call như `openat()` hoặc `read()` khi cần. Mỗi lần `fread()` không nhất thiết tương ứng một lần `read()`.

Nếu dùng `read()` trực tiếp, ứng dụng làm việc với file descriptor và phải xử lý số byte thực tế trả về:

```c
#include <fcntl.h>
#include <unistd.h>

int main(void) {
    int fd = open("input.bin", O_RDONLY);
    if (fd < 0) {
        return 1;
    }

    unsigned char buffer[4096];
    for (;;) {
        ssize_t n = read(fd, buffer, sizeof buffer);
        if (n == 0) {
            break; // EOF
        }
        if (n < 0) {
            close(fd);
            return 1;
        }
        process(buffer, (size_t)n);
    }

    close(fd);
    return 0;
}
```

Một lần `read()` có thể trả về ít byte hơn số byte yêu cầu mà không phải lỗi, chẳng hạn khi đọc từ pipe hoặc socket. Ứng dụng cần kiểm tra giá trị trả về và tiếp tục nếu giao thức yêu cầu đọc đủ dữ liệu. Ví dụ này minh họa đường gọi thấp hơn; trong mã thực tế cần xử lý `EINTR`, lỗi tạm thời và các yêu cầu đặc thù của loại file descriptor.

## 10. Đo chi phí system call

Để tối ưu, trước tiên cần xác định chương trình thực sự gọi system call nào và gọi bao nhiêu lần. Trên Linux, có thể dùng `strace` để quan sát system call:

```bash
strace -c ./program
```

Tùy phiên bản và môi trường, `strace -c` có thể thống kê số lần gọi và thời gian tích lũy theo loại system call. Có thể theo dõi chi tiết hơn bằng cách chỉ định nhóm hoặc tên system call:

```bash
strace -e trace=read,write,openat,close ./program
```

`strace` hữu ích để tìm trường hợp gọi `write()` quá nhiều lần, mở/đóng tệp liên tục hoặc thực hiện nhiều thao tác nhỏ. Tuy nhiên, việc trace có thể làm chậm chương trình và thay đổi hành vi thời gian. Không nên dùng kết quả có tracing làm số benchmark cuối cùng nếu cần đo hiệu năng chính xác.

Khi đo thời lượng, dùng đồng hồ đơn điệu như `clock_gettime(CLOCK_MONOTONIC, ...)` hoặc API benchmark phù hợp. Nên đo nhiều lần, so sánh cùng workload và tách thời gian system call khỏi thời gian chờ I/O nếu có thể.

### Một phép đo không đủ để kết luận

Thời gian của một system call có thể thay đổi theo trạng thái cache, độ dài hàng đợi, tình trạng thiết bị, scheduler và tải hệ thống. Một lần `read()` lấy dữ liệu từ page cache có thể nhanh hơn nhiều so với lần đọc buộc phải truy cập thiết bị. Vì vậy, cần đo phân phối, lặp lại trong điều kiện tương đương và quan sát cả throughput lẫn latency.

## 11. Cách giảm chi phí chuyển ranh giới

Không phải lúc nào cũng cần giảm số system call. Một system call có thể là cách rõ ràng và an toàn nhất để dùng tài nguyên kernel. Khi phép đo cho thấy chi phí chuyển ranh giới đáng kể, có thể xem xét:

1. **Dùng thư viện buffering:** gom nhiều thao tác nhỏ vào bộ đệm user space.
2. **Tăng kích thước khối I/O:** đọc/ghi theo khối phù hợp thay vì từng byte hoặc từng phần rất nhỏ.
3. **Batch nhiều yêu cầu:** gửi nhiều thao tác trong một lần trao đổi với kernel khi API hỗ trợ.
4. **Dùng memory mapping:** phù hợp khi truy cập vùng dữ liệu lớn hoặc lặp lại theo mẫu truy cập thích hợp.
5. **Dùng I/O bất đồng bộ:** cho phép ứng dụng làm việc khác trong khi kernel hoặc thiết bị xử lý yêu cầu.
6. **Tránh thao tác lặp không cần thiết:** tái sử dụng file descriptor, socket hoặc tài nguyên đã mở khi vòng đời ứng dụng cho phép.
7. **Giảm dữ liệu phải copy:** cân nhắc API hỗ trợ zero-copy hoặc chia sẻ buffer khi có lợi và vẫn bảo đảm quyền sở hữu dữ liệu.

Các kỹ thuật này có đánh đổi. Buffering có thể làm dữ liệu đến nơi muộn hơn; batching có thể tăng thời gian chờ để đủ lô; memory mapping có thể phát sinh page fault; asynchronous I/O làm chương trình phức tạp hơn; zero-copy có thể yêu cầu quản lý buffer chặt chẽ. Hãy chọn dựa trên bottleneck đo được và yêu cầu đúng đắn của ứng dụng.

## 12. Bảo mật và độ tin cậy tại ranh giới system call

System call là ranh giới tin cậy giữa ứng dụng và kernel. Kernel không được giả định rằng tham số do ứng dụng cung cấp là hợp lệ.

Kernel thường cần:

- Kiểm tra số hiệu system call và các giá trị tham số.
- Kiểm tra file descriptor hoặc handle có hợp lệ và thuộc quyền truy cập của tiến trình hay không.
- Kiểm tra địa chỉ user-space có thể đọc hoặc ghi an toàn trước khi sao chép dữ liệu.
- Kiểm tra quyền truy cập tệp, socket, thiết bị và các tài nguyên liên quan.
- Xử lý lỗi như địa chỉ không hợp lệ, tài nguyên hết, thao tác bị gián đoạn hoặc trạng thái thiết bị thay đổi.

Ứng dụng cũng phải kiểm tra giá trị trả về. System call có thể thất bại vì nhiều lý do và thường biểu diễn lỗi bằng mã trả về hoặc quy ước như `errno`. Bỏ qua lỗi có thể khiến dữ liệu bị thiếu, file descriptor rò rỉ hoặc trạng thái ứng dụng không nhất quán.

Kernel thường phải sao chép dữ liệu giữa user space và kernel space vì hai vùng có quyền truy cập và vòng đời khác nhau. Các API zero-copy hoặc shared memory có thể giảm sao chép trong một số trường hợp, nhưng cần cơ chế bảo vệ để ứng dụng không thay đổi dữ liệu vào thời điểm kernel đang sử dụng hoặc ngược lại.

## 13. Những nhầm lẫn thường gặp

**Cho rằng mọi lời gọi hàm thư viện đều là system call.** Nhiều hàm chỉ chạy trong user space. Một API thư viện có thể gọi system call, nhưng không phải mọi lần gọi API đều cần vào kernel.

**Cho rằng một system call luôn gây context switch.** System call thường gây mode switch; context switch chỉ xảy ra nếu scheduler chuyển sang luồng khác, chẳng hạn luồng gọi bị chặn hoặc mất quyền chạy.

**Cho rằng kernel mode đồng nghĩa CPU luôn chạy kernel trong thời gian dài.** Một thao tác system call có thể rất ngắn; thời gian dài có thể đến từ I/O, hàng đợi hoặc chờ tài nguyên.

**Cho rằng `write()` thành công nghĩa là dữ liệu đã nằm an toàn trên đĩa.** `write()` thường chỉ báo kernel đã chấp nhận số byte. Độ bền dữ liệu cần cơ chế đồng bộ phù hợp với hệ thống tệp và thiết bị.

**Cho rằng buffering luôn làm chương trình tốt hơn.** Buffering giảm số lần gọi nhỏ nhưng có thể làm tăng độ trễ trước khi dữ liệu được đẩy đi hoặc làm tăng bộ nhớ sử dụng.

**Cho rằng memory mapping không có chi phí kernel.** Thiết lập mapping cần system call; truy cập trang chưa có trong RAM có thể gây page fault và cần kernel xử lý.

**Cho rằng asynchronous I/O loại bỏ mọi chi phí.** Nó thay đổi cách chờ và quản lý hoàn tất; ứng dụng vẫn chịu chi phí thiết lập, đồng bộ, quản lý buffer và xử lý sự kiện.

## 14. Quy trình phân tích một đường gọi hệ thống

Khi muốn hiểu hoặc tối ưu một thao tác của chương trình, hãy lần theo các câu hỏi:

1. **Ứng dụng gọi API nào?** Xác định hàm trong mã nguồn và thư viện cung cấp nó.
2. **API có cần kernel không?** Kiểm tra tài liệu hoặc quan sát system call thực tế bằng công cụ tracing.
3. **Có bao nhiêu lần vào kernel?** Một API có thể gọi nhiều system call hoặc không gọi lần nào tùy trạng thái.
4. **Luồng có bị chặn không?** Phân biệt thời gian chuyển mode với thời gian chờ I/O và context switch.
5. **Dữ liệu được copy bao nhiêu lần?** Xác định buffer nằm ở user space, kernel space hay vùng được chia sẻ.
6. **Có thể gom thao tác không?** Xem xét buffering, batching, memory mapping hoặc asynchronous I/O.
7. **Đã đo trong điều kiện đại diện chưa?** Đo lặp lại với workload tương đương, dùng đồng hồ đơn điệu và quan sát cả throughput lẫn latency.
8. **Các lỗi có được xử lý không?** Kiểm tra số byte thực tế, mã lỗi, thao tác bị gián đoạn và vòng đời tài nguyên.

Phân tích từ API đến system call rồi đến hành vi kernel giúp tìm đúng nơi phát sinh chi phí. Đôi khi vấn đề nằm ở số lần chuyển ranh giới; đôi khi nó nằm ở thiết bị chậm, hàng đợi hoặc cách ứng dụng xử lý dữ liệu.

## Ghi nhớ

System call là giao diện có kiểm soát để ứng dụng yêu cầu kernel thực hiện dịch vụ đặc quyền. Function call và library API có thể chạy hoàn toàn trong user space hoặc gọi một hay nhiều system call. Khi system call xảy ra, CPU chuyển từ user mode sang kernel mode rồi quay lại; mode switch không đồng nghĩa với context switch. Chi phí có thể đến từ chuyển quyền, kiểm tra tham số, tra cứu tài nguyên, sao chép dữ liệu, ảnh hưởng cache và việc chờ I/O. Thư viện buffering, batching, memory mapping và asynchronous I/O có thể giảm một số chi phí nhưng đều có đánh đổi. Hãy quan sát system call thực tế, đo trong điều kiện đại diện và tối ưu theo bottleneck đã xác định.
