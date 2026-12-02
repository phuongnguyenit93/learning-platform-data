# Pipe, named pipe và truyền dữ liệu theo luồng byte

## 1. Pipe giải quyết bài toán gì?

Các tiến trình thường cần trao đổi dữ liệu để phối hợp công việc. Một tiến trình có thể tạo dữ liệu, tiến trình khác xử lý dữ liệu đó. Ví dụ, chương trình thứ nhất đọc một tệp và lọc các dòng phù hợp; chương trình thứ hai đếm hoặc sắp xếp kết quả. Nếu hai chương trình phải ghi dữ liệu ra tệp trung gian rồi chương trình còn lại mới đọc, hệ thống sẽ phát sinh thêm thao tác lưu trữ, quản lý tệp và dọn dẹp dữ liệu tạm.

**Pipe** là một cơ chế giao tiếp liên tiến trình (Interprocess Communication, IPC) cho phép một tiến trình ghi dữ liệu vào một đầu và tiến trình khác đọc dữ liệu từ đầu kia. Hệ điều hành quản lý bộ đệm của pipe trong kernel và chuyển byte giữa các đầu giao tiếp. Tiến trình gửi không cần biết tiến trình nhận xử lý dữ liệu ra sao; nó chỉ cần ghi vào đầu ghi theo giao diện mà hệ điều hành cung cấp.

Trong môn **Computer Science System Foundations**, pipe minh họa cách hệ điều hành cung cấp cơ chế IPC trên nền tiến trình, bộ mô tả tệp, bộ đệm bộ nhớ, lập lịch và đồng bộ. Chủ đề này cũng cho thấy vì sao phải hiểu ngữ nghĩa truyền dữ liệu, trạng thái đóng/mở và hành vi khi tốc độ giữa bên gửi với bên nhận không bằng nhau.

## 2. Pipe vô danh và named pipe

Hai dạng thường gặp trong hệ thống Unix/POSIX là pipe vô danh (anonymous pipe) và FIFO, thường được gọi là named pipe.

| Đặc điểm | Pipe vô danh (anonymous pipe) | Named pipe / FIFO |
|---|---|---|
| Cách tạo | Thường dùng lời gọi pipe() | Tạo một nút FIFO trong hệ thống tệp bằng mkfifo() |
| Cách tìm đầu giao tiếp | Nhận các file descriptor từ lời gọi tạo pipe, thường được thừa kế qua fork() | Các tiến trình mở cùng đường dẫn FIFO |
| Quan hệ tiến trình | Thường dùng giữa tiến trình có quan hệ cha-con hoặc đã chia sẻ descriptor | Có thể dùng giữa các tiến trình độc lập cùng truy cập đường dẫn |
| Tên trong hệ thống tệp | Không có tên đường dẫn thông thường | Có tên đường dẫn, quyền truy cập và metadata của nút FIFO |
| Dữ liệu có được lưu lâu dài không? | Không | Không; tên FIFO tồn tại nhưng byte truyền qua vẫn nằm trong bộ đệm kernel |

### 2.1. Pipe vô danh

Trên Unix/POSIX, pipe() tạo một cặp file descriptor: một đầu đọc và một đầu ghi. Chương trình thường gọi fork() sau đó để tiến trình con thừa kế các descriptor. Mỗi tiến trình đóng đầu mà nó không sử dụng.

~~~mermaid
flowchart LR
    P["Tiến trình cha"] -->|"write(fd[1])"| B["Bộ đệm pipe<br/>trong kernel"]
    B -->|"read(fd[0])"| C["Tiến trình con"]
~~~

Pipe vô danh thường truyền dữ liệu một chiều. Nếu cần trao đổi hai chiều giữa hai tiến trình, có thể tạo hai pipe: một pipe cho mỗi hướng. Cần đóng các descriptor không dùng ở cả hai tiến trình để hệ điều hành có thể nhận biết đúng thời điểm không còn đầu ghi hoặc đầu đọc.

### 2.2. Named pipe (FIFO)

FIFO là một loại đối tượng đặc biệt trong hệ thống tệp. Chương trình tạo nó bằng mkfifo() hoặc lệnh mkfifo trên shell. Các tiến trình độc lập có thể mở cùng đường dẫn để đọc và ghi.

~~~mermaid
flowchart LR
    A["Tiến trình A"] -->|"mở và ghi"| F["Đường dẫn FIFO<br/>nút đặc biệt"]
    F --> K["Bộ đệm trong kernel"]
    K -->|"đọc"| B["Tiến trình B"]
~~~

Tên FIFO giúp các tiến trình tìm thấy cùng một điểm giao tiếp mà không cần chia sẻ file descriptor từ một tiến trình cha. Tuy nhiên, FIFO không phải tệp lưu trữ thông thường: byte được ghi sẽ đi vào luồng dữ liệu để tiến trình đang đọc nhận được. Khi không còn tiến trình mở đầu đọc hoặc đầu ghi, dữ liệu không được giữ lại như nội dung của một tệp văn bản.

FIFO theo mô hình POSIX cũng là luồng một chiều. Nếu cần hai chiều, có thể dùng hai FIFO với hai đường dẫn hoặc chọn socket. Trên POSIX, cách mở FIFO có thể chờ tiến trình ở đầu kia mở tương ứng. Ví dụ, mở FIFO để đọc theo chế độ thông thường thường chờ đến khi có đầu ghi; mở để ghi thường chờ đến khi có đầu đọc. Chế độ non-blocking và chi tiết triển khai có thể thay đổi hành vi. Vì vậy, chương trình cần hiểu rõ cách mở FIFO và tránh chờ vô hạn ngoài dự kiến.

Ví dụ trên shell:

~~~sh
mkfifo /tmp/demo.fifo
~~~

Mở một terminal và chạy:

~~~sh
cat /tmp/demo.fifo
~~~

Ở terminal khác, ghi dữ liệu:

~~~sh
echo 'Xin chao tu FIFO' > /tmp/demo.fifo
~~~

Khi lệnh echo kết thúc và đóng đầu ghi, cat đọc hết dữ liệu còn trong bộ đệm rồi nhận EOF và kết thúc. Có thể xóa nút FIFO sau khi không còn sử dụng:

~~~sh
rm /tmp/demo.fifo
~~~

Xóa đường dẫn FIFO sẽ gỡ tên đối tượng khỏi hệ thống tệp. Các descriptor đã mở có thể tiếp tục tham chiếu đối tượng cho đến khi được đóng, nhưng tiến trình khác không thể dùng đường dẫn đã xóa để mở một phiên mới. FIFO không phải tệp dữ liệu chứa toàn bộ byte đã truyền.

## 3. Pipe truyền luồng byte, không truyền thông điệp

Điểm quan trọng nhất của pipe là nó cung cấp **luồng byte (byte stream)**. Bên ghi gửi một chuỗi byte; bên đọc nhận các byte theo thứ tự. Pipe không tự lưu ranh giới giữa các lần gọi write().

Giả sử bên gửi thực hiện:

~~~c
write(fd, "HELLO", 5);
write(fd, "WORLD", 5);
~~~

Bên nhận có thể gọi read() một lần và nhận đủ 10 byte HELLOWORLD, hoặc nhận 5 byte rồi nhận 5 byte ở lần đọc tiếp theo, hoặc nhận các đoạn nhỏ hơn tùy trạng thái bộ đệm và cách lập lịch. Không có bảo đảm một lần write() tương ứng đúng một lần read().

Tương tự, nếu bên gửi thực hiện một lần ghi 10 byte, bên nhận không nhất thiết nhận đủ 10 byte trong một lần đọc. read() thường trả về số byte hiện có, tối đa bằng kích thước bộ đệm mà bên gọi yêu cầu. Chương trình phải kiểm tra giá trị trả về và tiếp tục đọc nếu còn cần dữ liệu.

| Thao tác | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| write(fd, buf, n) | Gửi tối đa n byte vào pipe | Có thể ghi ít hơn số byte yêu cầu; phải xử lý partial write |
| read(fd, buf, n) | Nhận tối đa n byte từ pipe | Có thể trả về ít byte hơn n; không giữ ranh giới thông điệp |
| read() trả 0 | Đã gặp EOF | Xảy ra khi không còn đầu ghi mở và dữ liệu đã được đọc hết |
| write() khi không còn đầu đọc | Không thể tiếp tục gửi dữ liệu | Trên POSIX thường phát SIGPIPE; nếu tín hiệu bị bỏ qua hoặc xử lý, lời gọi trả lỗi EPIPE |

## 4. Tự định nghĩa ranh giới thông điệp

Vì pipe chỉ truyền byte, ứng dụng cần tự định nghĩa cách phân chia luồng thành các bản tin nếu dữ liệu có cấu trúc. Đây gọi là **framing** (đóng khung thông điệp).

Một số cách phổ biến:

1. **Dấu phân cách (delimiter):** mỗi thông điệp kết thúc bằng ký tự xuống dòng hoặc một chuỗi byte đặc biệt. Phù hợp với dữ liệu văn bản, nhưng phải quy định cách escape nếu dữ liệu có thể chứa chính dấu phân cách.
2. **Độ dài ở đầu (length prefix):** gửi một trường độ dài cố định hoặc có mã hóa rõ ràng, sau đó gửi đúng số byte nội dung. Bên nhận đọc đủ trường độ dài rồi đọc đủ phần nội dung.
3. **Bản ghi có kích thước cố định:** mỗi thông điệp luôn có cùng số byte, thuận tiện khi cấu trúc dữ liệu cố định.
4. **Giao thức có cấu trúc:** dùng header chứa phiên bản, loại thông điệp, độ dài và các trường kiểm tra cần thiết.

Ví dụ với length prefix, luồng có thể gồm:

~~~text
[4 byte độ dài][N byte nội dung][4 byte độ dài][N byte nội dung]...
~~~

Bên nhận phải xử lý trường hợp header hoặc nội dung bị chia qua nhiều lần read(). Không được giả định rằng một lần đọc sẽ lấy trọn một thông điệp. Khi truyền văn bản, cũng không nên dựa vào ký tự kết thúc chuỗi C (NUL) nếu giao thức không quy định nó; pipe có thể truyền byte nhị phân bất kỳ.

## 5. Bộ đệm, blocking và backpressure

Pipe có bộ đệm hữu hạn do kernel quản lý. Khi bên ghi gửi dữ liệu nhanh hơn bên đọc xử lý, byte tích lũy trong bộ đệm. Khi bộ đệm đầy:

- Ở chế độ blocking thông thường, write() có thể chờ đến khi bên đọc lấy bớt dữ liệu.
- Ở chế độ non-blocking, thao tác có thể thất bại tạm thời với EAGAIN hoặc EWOULDBLOCK tùy hệ thống.
- Ứng dụng cần quyết định chờ, thử lại sau, giảm tốc độ gửi hoặc hủy công việc.

Hiện tượng bên nhận chậm khiến bên gửi phải chậm lại được gọi là **backpressure**. Đây là một cơ chế hữu ích để giới hạn lượng dữ liệu đang chờ và tránh tăng bộ nhớ không kiểm soát. Tuy nhiên, nếu chương trình không thiết kế timeout, xử lý lỗi và vòng đời tiến trình hợp lý, nó có thể bị treo hoặc giữ tài nguyên quá lâu.

Kích thước bộ đệm pipe là hữu hạn và phụ thuộc hệ điều hành/cấu hình. Ứng dụng không nên giả định một dung lượng cố định. Hãy thiết kế để luồng dữ liệu có thể bị chặn hoặc ghi từng phần.

## 6. EOF, đóng đầu pipe và vòng đời descriptor

EOF (End Of File) trên pipe không có nghĩa là byte đặc biệt được gửi trong luồng. Nó là trạng thái mà kernel báo cho bên đọc khi **mọi file descriptor đang giữ đầu ghi đã được đóng** và dữ liệu còn trong bộ đệm đã được đọc hết.

Điều này tạo ra một quy tắc thực hành quan trọng: mỗi tiến trình phải đóng những đầu pipe mà nó không dùng. Nếu tiến trình cha giữ lại một bản sao của đầu ghi dù không còn ghi nữa, tiến trình con đọc có thể không bao giờ nhận EOF. Nó tiếp tục chờ vì kernel vẫn thấy có đầu ghi đang mở.

Tương tự, khi tất cả đầu đọc đã đóng, bên ghi không còn người nhận. Trên POSIX, thao tác ghi thường làm tiến trình nhận SIGPIPE; hành vi mặc định của tín hiệu này là kết thúc tiến trình. Nếu chương trình xử lý hoặc bỏ qua SIGPIPE, write() có thể trả về -1 và đặt errno thành EPIPE.

Với pipe vô danh sau fork(), cần rà soát descriptor ở cả cha và con:

- Tiến trình chỉ ghi thì đóng đầu đọc.
- Tiến trình chỉ đọc thì đóng đầu ghi.
- Khi ghi xong, bên ghi đóng descriptor để báo hiệu kết thúc luồng.
- Khi đọc trả về 0, bên đọc biết không còn dữ liệu mới từ các đầu ghi.

## 7. Tính nguyên tử và PIPE_BUF

Nhiều tiến trình có thể cùng ghi vào một pipe. Nếu các lần ghi xen kẽ, dữ liệu có nguy cơ bị trộn lẫn. POSIX định nghĩa hằng số PIPE_BUF để mô tả giới hạn kích thước mà một lần ghi có bảo đảm nguyên tử đối với các writer khác cùng pipe.

Với POSIX, một lần write() có kích thước không vượt quá PIPE_BUF được bảo đảm không bị xen byte với lần ghi của writer khác. Nếu một lần ghi lớn hơn giới hạn đó, dữ liệu có thể bị chia và xen kẽ với dữ liệu của writer khác. Giá trị PIPE_BUF cụ thể phụ thuộc hệ thống; chương trình có thể dùng macro tương ứng thay vì tự giả định một con số.

**Nguyên tử của lần ghi không tạo ra ranh giới bản tin cho lần đọc.** Ngay cả khi một writer ghi một bản tin nhỏ trong một lần gọi write(), bên đọc vẫn có thể nhận một phần bản tin hoặc nhiều bản tin trong cùng một lần read(). Nếu ứng dụng cần thông điệp hoàn chỉnh, vẫn phải dùng framing và logic đọc đủ dữ liệu.

Không nên nhầm PIPE_BUF với dung lượng bộ đệm pipe. Đây là hai khái niệm khác nhau: dung lượng bộ đệm quyết định lượng dữ liệu có thể chờ trong kernel; PIPE_BUF quy định bảo đảm nguyên tử của một lần ghi trong môi trường POSIX.

## 8. Ví dụ pipe vô danh giữa tiến trình cha và con

Ví dụ sau minh họa cách một tiến trình cha gửi chuỗi byte cho tiến trình con qua pipe trên hệ thống Unix/POSIX. Chương trình đóng các đầu không sử dụng, xử lý ghi từng phần và đọc cho đến EOF.

~~~c
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

static int write_all(int fd, const char *buf, size_t len) {
    size_t sent = 0;

    while (sent < len) {
        ssize_t n = write(fd, buf + sent, len - sent);

        if (n > 0) {
            sent += (size_t)n;
        } else if (n < 0 && errno == EINTR) {
            continue;
        } else {
            return -1;
        }
    }

    return 0;
}

int main(void) {
    int fd[2];

    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();

    if (pid == -1) {
        perror("fork");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }

    if (pid == 0) {
        /* Tiến trình con chỉ đọc. */
        close(fd[1]);

        char buf[128];
        ssize_t n;
        int failed = 0;

        while (1) {
            n = read(fd[0], buf, sizeof(buf));

            if (n > 0) {
                if (write_all(STDOUT_FILENO, buf, (size_t)n) == -1) {
                    perror("write stdout");
                    failed = 1;
                    break;
                }
            } else if (n == 0) {
                break; /* EOF */
            } else if (errno == EINTR) {
                continue;
            } else {
                perror("read");
                failed = 1;
                break;
            }
        }

        close(fd[0]);
        _exit(failed ? 1 : 0);
    }

    /* Tiến trình cha chỉ ghi. */
    close(fd[0]);

    const char message[] = "Du lieu di qua pipe.";
    int failed = write_all(fd[1], message, sizeof(message) - 1) == -1;

    if (failed) {
        perror("write pipe");
    }

    /* Đóng đầu ghi để tiến trình con có thể nhận EOF. */
    close(fd[1]);

    int status;
    if (waitpid(pid, &status, 0) == -1) {
        perror("waitpid");
        return 1;
    }

    if (failed || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        return 1;
    }

    return 0;
}
~~~

Biên dịch và chạy trên môi trường POSIX có trình biên dịch C:

~~~sh
cc -Wall -Wextra -O2 pipe_demo.c -o pipe_demo
./pipe_demo
~~~

Kết quả hiển thị:

~~~text
Du lieu di qua pipe.
~~~

Điểm đáng chú ý:

- pipe(fd) tạo fd[0] là đầu đọc và fd[1] là đầu ghi.
- Sau fork(), cả cha và con đều có bản sao của hai descriptor.
- Con đóng đầu ghi; cha đóng đầu đọc để không giữ nhầm đầu giao tiếp.
- Cha ghi dữ liệu rồi đóng đầu ghi.
- Con đọc đến khi read() trả 0, tức EOF.
- waitpid() giúp cha thu nhận trạng thái kết thúc của con, tránh để tiến trình con kết thúc mà chưa được thu hồi trạng thái.

Đây là ví dụ một chiều. Nếu cần con gửi phản hồi về cha, hãy tạo pipe thứ hai với hướng dữ liệu ngược lại và áp dụng quy tắc đóng descriptor tương tự.

## 9. Pipeline trong shell

Shell sử dụng pipe để kết nối đầu ra chuẩn của lệnh trước với đầu vào chuẩn của lệnh sau. Ví dụ:

~~~sh
cat access.log | grep " 500 " | wc -l
~~~

Luồng dữ liệu đi qua các tiến trình:

~~~mermaid
flowchart LR
    A["cat access.log<br/>stdout"] -->|"pipe"| B["grep 500<br/>stdin / stdout"]
    B -->|"pipe"| C["wc -l<br/>stdin"]
    C --> D["Số dòng lỗi"]
~~~

cat đọc tệp và ghi byte ra stdout. Shell nối stdout của cat với stdin của grep; tiếp đó nối stdout của grep với stdin của wc. Các tiến trình có thể chạy đồng thời: grep đọc khi cat đang ghi, thay vì chờ cat tạo xong một tệp trung gian.

Pipeline đơn giản có thể khiến người học nhầm rằng các lệnh gửi từng dòng như một thông điệp. Thực tế, pipe vẫn chỉ truyền byte. Các lệnh như grep tự xây dựng logic nhận diện dòng dựa trên ký tự xuống dòng.

## 10. Pipe khác gì với socket và tệp thông thường?

| Cơ chế | Mục đích và cách truy cập | Đặc điểm chính |
|---|---|---|
| Tệp thông thường | Lưu dữ liệu trên hệ thống tệp để đọc/ghi về sau | Có tên, nội dung bền vững theo cơ chế lưu trữ; thường hỗ trợ seek |
| Pipe vô danh | Truyền dữ liệu giữa các tiến trình có descriptor chung | Luồng byte một chiều trong cách dùng POSIX phổ biến; bộ đệm trong kernel |
| FIFO / named pipe | Truyền dữ liệu giữa các tiến trình mở cùng đường dẫn | Có tên trong hệ thống tệp nhưng nội dung không được lưu như tệp thường |
| Socket | Giao tiếp giữa tiến trình trên cùng máy hoặc qua mạng | Có thể hỗ trợ hai chiều, địa chỉ và nhiều kiểu giao thức |

Pipe phù hợp với luồng dữ liệu cục bộ có quan hệ producer-consumer. Socket phù hợp hơn khi cần giao tiếp hai chiều linh hoạt, địa chỉ hóa endpoint hoặc truyền qua mạng. Một số hệ điều hành có các biến thể named pipe riêng. Ví dụ, Windows named pipe có thể hỗ trợ kiểu byte hoặc kiểu message và các chế độ hai chiều; các chi tiết đó không đồng nhất với FIFO POSIX.

## 11. Các lỗi thường gặp khi lập trình với pipe

1. **Quên đóng đầu không sử dụng:** bên đọc không nhận EOF vì một tiến trình vẫn giữ đầu ghi mở.
2. **Giả định một lần đọc lấy đủ dữ liệu:** read() có thể trả ít byte hơn yêu cầu; cần vòng lặp đọc đủ theo giao thức.
3. **Giả định một lần ghi luôn gửi đủ:** write() có thể ghi một phần; cần xử lý partial write và lỗi EINTR.
4. **Không định nghĩa framing:** bên nhận không biết đâu là điểm kết thúc của một thông điệp.
5. **Bỏ qua backpressure:** bên gửi tạo dữ liệu nhanh hơn bên nhận, làm tiến trình bị chặn hoặc hàng đợi ở tầng ứng dụng tăng không giới hạn.
6. **Không xử lý reader đóng:** writer có thể nhận SIGPIPE hoặc lỗi EPIPE.
7. **Nhầm FIFO với tệp lưu trữ:** tạo FIFO không có nghĩa dữ liệu ghi vào sẽ được giữ lại để đọc sau khi mọi endpoint đã đóng.
8. **Dùng nhiều reader như thể là broadcast:** nhiều tiến trình cùng đọc một pipe thường cạnh tranh nhận byte; mỗi byte được lấy bởi một reader, không tự động được nhân bản cho mọi reader.

Khi cần phát dữ liệu cho nhiều người nhận, hãy chọn cơ chế broadcast hoặc publish-subscribe phù hợp, hoặc tự thiết kế tầng phân phối bản sao dữ liệu.

## 12. Khi nào nên dùng pipe?

Pipe là lựa chọn phù hợp khi:

- Một tiến trình tạo dữ liệu và một tiến trình khác xử lý dữ liệu đó theo luồng.
- Hai tiến trình trên cùng máy cần giao tiếp bằng cơ chế đơn giản của hệ điều hành.
- Muốn kết nối nhiều chương trình nhỏ thành pipeline.
- Không cần truy cập ngẫu nhiên vào dữ liệu đã truyền.
- Có thể định nghĩa rõ cách đóng luồng, framing và xử lý lỗi.

Nếu cần lưu dữ liệu để truy cập lại, truy vấn theo vị trí hoặc chia sẻ giữa nhiều lần chạy, tệp hoặc cơ sở dữ liệu phù hợp hơn. Nếu cần giao tiếp mạng, định tuyến hoặc nhiều kiểu giao thức, socket thường phù hợp hơn. Việc lựa chọn phụ thuộc quan hệ giữa các tiến trình, kiểu dữ liệu và yêu cầu độ tin cậy.

## 13. Ghi nhớ

- Pipe là cơ chế IPC để một tiến trình ghi byte và tiến trình khác đọc byte thông qua bộ đệm do kernel quản lý.
- Pipe vô danh thường được dùng giữa các tiến trình chia sẻ descriptor; FIFO có tên đường dẫn để các tiến trình độc lập mở cùng giao diện.
- FIFO có tên trong hệ thống tệp nhưng byte truyền qua không được lưu như nội dung tệp thông thường.
- Pipe cung cấp luồng byte, không bảo toàn ranh giới giữa các lần write(); ứng dụng phải tự định nghĩa framing.
- Bộ đệm hữu hạn tạo backpressure; bên ghi có thể bị chặn khi bên đọc chậm.
- EOF chỉ xuất hiện sau khi mọi đầu ghi đóng và dữ liệu còn lại đã được đọc hết; đóng descriptor đúng cách là thiết yếu.
- PIPE_BUF quy định bảo đảm nguyên tử của lần ghi nhỏ theo POSIX, không bảo đảm mỗi lần đọc tương ứng một thông điệp.
- Chọn pipe, FIFO, socket hay tệp dựa trên nhu cầu truyền dữ liệu, lưu trữ, giao tiếp hai chiều và phạm vi giữa các tiến trình.

