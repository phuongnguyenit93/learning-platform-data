# Giao diện POSIX, khác biệt giữa các hệ điều hành và tính khả chuyển

Một chương trình thường phải tương tác với hệ điều hành để mở tệp, đọc dữ liệu, tạo tiến trình, đồng bộ luồng, nhận tín hiệu hoặc giao tiếp qua mạng. Nếu mỗi chương trình phụ thuộc trực tiếp vào cách riêng của từng hệ điều hành, cùng một chức năng sẽ phải được viết và bảo trì nhiều lần. POSIX cung cấp một tập giao diện và quy tắc hành vi chung để phần mềm có thể dùng các dịch vụ hệ thống theo cách nhất quán hơn.

Hiểu POSIX giúp người phát triển phân biệt phần nào của chương trình có thể dùng chung, phần nào phụ thuộc nền tảng và cách tổ chức mã để chuyển chương trình giữa Linux, macOS, các hệ BSD và những môi trường tương thích trên Windows. Đây là kiến thức quan trọng khi học hệ điều hành, tiến trình, luồng, hệ thống tệp, mạng và độ tin cậy của phần mềm.

## 1. Vì sao cần giao diện hệ điều hành?

Hệ điều hành quản lý tài nguyên và cung cấp dịch vụ cho chương trình. Một ứng dụng không nên tự điều khiển trực tiếp ổ đĩa, bộ nhớ vật lý hay bộ xử lý. Thay vào đó, ứng dụng yêu cầu hệ điều hành thực hiện các thao tác như:

- Tạo, kết thúc và theo dõi tiến trình.
- Mở, đọc, ghi, đổi tên và xóa tệp.
- Cấp phát không gian địa chỉ, ánh xạ tệp vào bộ nhớ.
- Tạo luồng và phối hợp truy cập tài nguyên dùng chung.
- Nhận và xử lý tín hiệu.
- Tạo kết nối, gửi và nhận dữ liệu qua mạng.
- Đọc đồng hồ hệ thống và chờ đến một thời điểm nhất định.

Các dịch vụ này được cung cấp qua những giao diện lập trình. Nếu giao diện, tên hàm, kiểu dữ liệu, quy tắc lỗi và hành vi của chúng khác nhau hoàn toàn giữa các hệ điều hành, mã nguồn sẽ khó tái sử dụng.

POSIX là tên thường dùng cho họ tiêu chuẩn IEEE 1003.1. Tiêu chuẩn này mô tả các giao diện và hành vi mà một hệ điều hành hoặc môi trường tương thích cần cung cấp, bao gồm các giao diện hệ thống, thư viện, shell và một số tiện ích dòng lệnh. Mục tiêu là tạo ra một nền tảng chung cho phần mềm, đặc biệt trong môi trường Unix-like.

POSIX không phải là một hệ điều hành, một nhân hệ điều hành hay một thư viện duy nhất. Linux, macOS và các hệ BSD có cách triển khai nội bộ khác nhau, nhưng có thể cung cấp nhiều giao diện POSIX giống nhau. Nhờ vậy, chương trình dùng các giao diện chuẩn có cơ hội chạy trên nhiều hệ thống mà không cần thay đổi lớn.

## 2. POSIX nằm ở đâu trong kiến trúc hệ thống?

Khi chương trình C gọi một hàm như open(), lời gọi thường đi qua thư viện hệ thống trước khi yêu cầu nhân hệ điều hành thực hiện thao tác. Với một số giao diện, thư viện có thể xử lý hoàn toàn ở không gian người dùng; với giao diện khác, thư viện chuyển yêu cầu qua cơ chế gọi hệ thống. Không nên giả định mỗi hàm POSIX tương ứng đúng một system call.

~~~mermaid
flowchart TD
    A["Ứng dụng"] --> B["API và khai báo trong header"]
    B --> C["Thư viện C hoặc thư viện hệ thống"]
    C --> D["Giao diện gọi hệ thống khi cần"]
    D --> E["Nhân hệ điều hành"]
    E --> F["Bộ nhớ, CPU, thiết bị và hệ thống tệp"]
~~~

Có thể hiểu các lớp như sau:

1. **Ứng dụng** gọi các hàm đã được khai báo trong header, chẳng hạn open(), read(), fork() hoặc pthread_create().
2. **Thư viện hệ thống** cung cấp phần triển khai mà chương trình liên kết khi biên dịch. Trên Linux, chương trình thường dùng glibc hoặc musl; trên macOS, các giao diện hệ thống được cung cấp qua thư viện của nền tảng.
3. **Cơ chế gọi hệ thống** chuyển những yêu cầu cần đặc quyền sang nhân hệ điều hành. Chi tiết và số hiệu system call là đặc thù của từng nền tảng.
4. **Nhân hệ điều hành** kiểm tra quyền, quản lý trạng thái và điều phối tài nguyên.
5. **Phần cứng và các lớp quản lý tài nguyên** thực hiện hoặc hỗ trợ thao tác được yêu cầu.

Điểm quan trọng là ứng dụng nên phụ thuộc vào hợp đồng giao diện công khai. Nếu ứng dụng gọi trực tiếp system call đặc thù, đọc cấu trúc nội bộ của nhân hoặc giả định một thư viện cụ thể, khả năng chuyển sang nền tảng khác sẽ giảm.

## 3. Những nhóm giao diện POSIX thường gặp

Các giao diện POSIX được chia thành nhiều nhóm. Bảng dưới đây nêu những thao tác thường xuất hiện trong chương trình hệ thống.

| Nhóm | Giao diện tiêu biểu | Mục đích |
|---|---|---|
| Tệp và bộ mô tả tệp | open(), read(), write(), close(), lseek(), fcntl() | Mở tệp, đọc ghi dữ liệu và điều khiển bộ mô tả tệp |
| Thông tin hệ thống tệp | stat(), fstat(), mkdir(), unlink(), rename() | Truy vấn thuộc tính và thay đổi cấu trúc tệp/thư mục |
| Tiến trình | fork(), execve(), waitpid(), getpid(), kill() | Tạo tiến trình, thay thế chương trình, chờ và gửi tín hiệu |
| Luồng | pthread_create(), pthread_join() | Tạo luồng và chờ luồng kết thúc |
| Đồng bộ | pthread_mutex_lock(), pthread_cond_wait(), các giao diện semaphore | Bảo vệ dữ liệu dùng chung và phối hợp luồng |
| Tín hiệu | sigaction(), sigprocmask(), sigwait() | Thiết lập và tiếp nhận sự kiện bất đồng bộ |
| IPC | pipe(), mkfifo(), shm_open() | Trao đổi dữ liệu giữa các tiến trình |
| Bộ nhớ | mmap(), munmap() | Ánh xạ tệp hoặc vùng nhớ vào không gian địa chỉ |
| Thời gian | clock_gettime(), nanosleep() | Đọc đồng hồ và tạm dừng thực thi |
| Mạng | socket(), bind(), connect(), accept(), send(), recv() | Giao tiếp qua socket trên các nền tảng hỗ trợ |

Các giao diện trong bảng là điểm khởi đầu để đọc tài liệu. Một số chức năng có thể thuộc nhóm tùy chọn hoặc có điều kiện hỗ trợ. Vì vậy, chương trình cần xác định phiên bản và các tùy chọn POSIX mà nó yêu cầu, thay vì suy luận rằng mọi hệ điều hành đều cung cấp toàn bộ giao diện.

### 3.1. Bộ mô tả tệp

POSIX dùng **file descriptor** (bộ mô tả tệp) để đại diện cho một đối tượng I/O đang mở. Đây thường là một số nguyên không âm thuộc về tiến trình. Ba bộ mô tả phổ biến là:

- 0: đầu vào chuẩn (stdin).
- 1: đầu ra chuẩn (stdout).
- 2: đầu ra lỗi chuẩn (stderr).

Một thao tác điển hình là gọi open() để nhận bộ mô tả, dùng read() hoặc write() để truyền dữ liệu rồi gọi close() khi hoàn tất. Bộ mô tả tệp khác với luồng C FILE *: FILE * thuộc thư viện I/O chuẩn của C và thường có bộ đệm riêng, còn file descriptor là giao diện mức thấp hơn của hệ điều hành.

Không được giả định một lần read() luôn trả về đủ số byte yêu cầu. Hàm có thể trả về ít byte hơn do dữ liệu hiện có, đặc điểm của pipe hoặc socket, hoặc do thao tác bị ngắt. Tương tự, write() có thể chỉ ghi được một phần dữ liệu. Chương trình cần xử lý giá trị trả về và tiếp tục cho đến khi hoàn tất hoặc gặp lỗi.

### 3.2. Tiến trình và chương trình

POSIX phân biệt tiến trình đang chạy với tệp chương trình được lưu trên đĩa. Trên hệ thống có hỗ trợ mô hình tiến trình Unix:

- fork() tạo một tiến trình con từ tiến trình gọi.
- Một hàm thuộc họ exec nạp chương trình khác vào tiến trình hiện tại.
- wait() hoặc waitpid() cho phép tiến trình cha thu nhận trạng thái kết thúc của tiến trình con.

fork() không phải là cách duy nhất để tạo tiến trình trên mọi hệ điều hành. Windows API gốc thường dùng CreateProcess() để tạo tiến trình mới. Vì vậy, mã nguồn dựa trực tiếp vào chuỗi fork() rồi exec() sẽ cần một lớp tương thích hoặc một cách triển khai riêng khi chuyển sang Windows native.

Các bộ mô tả tệp đang mở thường được kế thừa qua fork(). Bản sao trong tiến trình cha và con có thể cùng tham chiếu một mô tả tệp đang mở ở cấp hệ thống, do đó trạng thái như vị trí đọc ghi có thể được chia sẻ. Khi thiết kế chương trình nhiều tiến trình, cần hiểu rõ tài nguyên nào được kế thừa và cách đóng những bộ mô tả không còn cần thiết.

### 3.3. Luồng và đồng bộ

POSIX Threads (pthreads) cung cấp giao diện tạo và quản lý luồng. Các luồng trong cùng một tiến trình chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình, nhưng mỗi luồng có luồng thực thi và ngăn xếp riêng.

Mutex bảo vệ vùng dữ liệu dùng chung; condition variable giúp một luồng chờ đến khi điều kiện trở thành đúng. Mẫu sử dụng condition variable thường phải kiểm tra điều kiện trong vòng lặp, vì luồng có thể thức dậy khi điều kiện vẫn chưa thỏa mãn:

~~~c
pthread_mutex_lock(&mutex);

while (!ready) {
    pthread_cond_wait(&condition, &mutex);
}

/* Sử dụng dữ liệu khi điều kiện đã được xác nhận. */

pthread_mutex_unlock(&mutex);
~~~

pthread_cond_wait() tạm nhả mutex trong lúc chờ và khóa lại mutex trước khi trả về. Luồng gọi phải kiểm tra lại điều kiện sau khi thức dậy. Chỉ chờ một lần bằng câu lệnh if có thể tạo ra lỗi đồng bộ khó tái hiện.

### 3.4. Tín hiệu

Signal là cơ chế thông báo một sự kiện đến tiến trình hoặc luồng. Chương trình có thể thiết lập cách xử lý tín hiệu bằng sigaction(), chặn tín hiệu trong một khoảng thời gian hoặc chờ tín hiệu bằng giao diện đồng bộ.

Hàm xử lý tín hiệu có giới hạn nghiêm ngặt. Không phải hàm thư viện nào cũng an toàn khi gọi từ signal handler. Ví dụ, gọi printf() trong handler có thể gây hành vi không an toàn vì hàm này dùng trạng thái nội bộ và bộ đệm. Với chương trình cần xử lý tín hiệu đáng tin cậy, nên ghi nhận một trạng thái tối thiểu trong handler bằng cơ chế phù hợp hoặc dùng sigwait() để tiếp nhận tín hiệu trong luồng điều khiển thông thường.

### 3.5. Thời gian

Khi đo thời lượng, nên chọn đồng hồ đơn điệu như CLOCK_MONOTONIC thay vì lấy hiệu hai lần đọc đồng hồ lịch. Đồng hồ lịch (CLOCK_REALTIME) có thể thay đổi khi thời gian hệ thống được điều chỉnh; đồng hồ đơn điệu phù hợp hơn để đo khoảng thời gian trôi qua.

Phân biệt này quan trọng với timeout, đo hiệu năng và lập lịch. Một chương trình dùng đồng hồ không phù hợp có thể tính thời gian chờ sai khi đồng hồ hệ thống được đồng bộ hoặc chỉnh lại.

## 4. Những khác biệt giữa các hệ điều hành

POSIX tạo ra một mặt bằng chung, nhưng không làm cho các hệ điều hành trở thành một hệ thống duy nhất. Mỗi nền tảng có lịch sử, kiến trúc nhân, thư viện, hệ thống tệp và phần mở rộng riêng.

| Nền tảng | Giao diện và đặc điểm thường gặp | Điều cần chú ý |
|---|---|---|
| Linux | Cung cấp nhiều giao diện POSIX qua glibc hoặc musl; có các phần mở rộng như epoll, inotify và eventfd | Phân biệt API POSIX với API riêng của Linux; không đưa phần mở rộng vào lớp dùng chung nếu chưa có phương án thay thế |
| macOS | Cung cấp nhiều giao diện POSIX và giao diện có nguồn gốc BSD; có kqueue cùng các framework riêng của Apple | Một số hành vi, công cụ dòng lệnh và thuộc tính hệ thống tệp khác Linux; định dạng nhị phân và cơ chế đóng gói cũng khác |
| FreeBSD, OpenBSD và các hệ BSD | Có nền tảng Unix-like, giao diện POSIX cùng các phần mở rộng BSD; thường có kqueue | Phần mở rộng BSD không mặc nhiên có trên Linux hoặc macOS |
| Windows native | API hệ thống gốc chủ yếu là Win32/NT, với handle, mô hình tạo tiến trình và đồng bộ riêng | Mã dùng POSIX cần lớp tương thích, thư viện bổ sung hoặc phần triển khai riêng |
| Môi trường tương thích POSIX trên Windows | Cygwin, MSYS2 hoặc môi trường Linux trên Windows cung cấp những mức tương thích khác nhau | Chương trình chạy trong môi trường tương thích không đồng nghĩa đã trở thành ứng dụng Windows native |

### 4.1. POSIX và API gốc của Windows

Trên hệ Unix-like, thao tác mở tệp thường dùng open() và nhận về một file descriptor. Trên Windows native, chương trình thường dùng CreateFile() và nhận về một HANDLE. Hai khái niệm có mục đích tương tự ở mức ứng dụng nhưng không đồng nhất về kiểu dữ liệu, vòng đời, quyền truy cập hay các thao tác đi kèm.

Khác biệt còn xuất hiện ở nhiều nơi:

- **Tạo tiến trình:** Unix-like thường kết hợp fork() và exec(); Windows native thường tạo tiến trình bằng CreateProcess().
- **Đồng bộ:** pthread mutex và condition variable có mô hình sử dụng riêng; Windows có các đối tượng đồng bộ như mutex, event và critical section.
- **Đường dẫn:** POSIX dùng dấu / làm dấu phân cách thành phần đường dẫn; Windows native thường hỗ trợ dấu \, ký tự ổ đĩa và các dạng đường dẫn riêng.
- **Quyền truy cập:** mode bits của POSIX và ACL của Windows không ánh xạ hoàn toàn một-một.
- **Mạng:** giao diện socket trên Windows được cung cấp qua Winsock, có quy trình khởi tạo và kiểu dữ liệu riêng.
- **I/O:** chế độ văn bản và nhị phân của thư viện C trên Windows có thể xử lý ký tự xuống dòng khác với I/O byte trên Unix-like.

Nếu cần chạy mã POSIX trên Windows, có thể dùng một lớp tương thích hoặc một môi trường cung cấp API POSIX. Cần xác định rõ sản phẩm sẽ chạy trong môi trường đó hay chạy như ứng dụng Windows native, vì lựa chọn này ảnh hưởng đến cách đóng gói, triển khai và hỗ trợ người dùng.

### 4.2. POSIX và phần mở rộng của từng nền tảng

Một hệ điều hành có thể cung cấp nhiều API ngoài tiêu chuẩn. Chúng thường giải quyết một nhu cầu cụ thể tốt hơn hoặc tận dụng cơ chế riêng của nhân:

- Linux có epoll cho mô hình chờ nhiều sự kiện I/O, inotify để theo dõi thay đổi hệ thống tệp và eventfd để thông báo giữa các luồng hoặc tiến trình.
- BSD và macOS có kqueue để theo dõi nhiều loại sự kiện.
- Windows có I/O Completion Ports (IOCP) cho mô hình I/O bất đồng bộ.

Các giao diện này không thể thay thế trực tiếp cho nhau. Nếu ứng dụng cần dùng chúng để đạt hiệu năng hoặc khả năng mở rộng, nên đặt chúng sau một giao diện nội bộ thống nhất, chẳng hạn một lớp event loop. Lớp này có thể có một triển khai cho Linux, một triển khai cho BSD/macOS và một triển khai cho Windows.

Không nên gọi một API là “POSIX” chỉ vì nó xuất hiện trên một hệ Unix-like. Hãy kiểm tra tiêu chuẩn, tài liệu của thư viện và header của nền tảng. Ví dụ, getopt_long() phổ biến trên Linux nhưng không thuộc giao diện POSIX cơ bản; getopt() là lựa chọn phù hợp hơn khi cần phân tích tùy chọn dòng lệnh theo chuẩn.

### 4.3. Khác biệt của hệ thống tệp

Cùng một thao tác tệp có thể có kết quả khác nhau do cấu hình hoặc đặc điểm hệ thống tệp:

- Phân biệt chữ hoa và chữ thường trong tên tệp có thể khác nhau giữa volume hoặc cấu hình. Không nên tạo đồng thời Data.txt và data.txt rồi kỳ vọng chúng là hai tệp riêng trên mọi máy.
- Quyền truy cập có thể dựa trên mode bits, ACL, nhóm người dùng hoặc chính sách của hệ điều hành.
- Khả năng tạo symbolic link, quyền sở hữu, thuộc tính mở rộng và cách xử lý tệp đang được tiến trình khác mở có thể khác nhau.
- Độ dài tối đa của tên thành phần và đường dẫn phụ thuộc giới hạn của hệ thống tệp và môi trường. Không nên giả định một hằng số đường dẫn cố định luôn mô tả mọi đường dẫn hợp lệ.
- Các trường mở rộng trong struct stat hoặc struct dirent có thể khác nhau. Chỉ dựa vào các trường được tiêu chuẩn bảo đảm nếu mục tiêu là mã nguồn di động.

Ví dụ, d_type trong struct dirent không phải trường POSIX bảo đảm có mặt trên mọi nền tảng. Nếu chương trình cần biết một mục là thư mục hay tệp, hãy dùng giao diện truy vấn thuộc tính phù hợp thay vì phụ thuộc vào trường mở rộng này.

## 5. Tính khả chuyển có nhiều mức

Một chương trình “chạy được trên nhiều hệ điều hành” có thể mang nhiều ý nghĩa. Cần xác định rõ mức khả chuyển đang nhắm tới.

1. **Khả chuyển mã nguồn:** cùng mã nguồn có thể được biên dịch trên nhiều nền tảng sau khi chọn đúng header, thư viện và cờ biên dịch. Đây là mục tiêu thường gặp khi dùng POSIX.
2. **Khả chuyển khi xây dựng:** quy trình cấu hình, biên dịch, liên kết và đóng gói có thể chạy trên nhiều hệ thống xây dựng. Mã nguồn có thể di động nhưng script build lại phụ thuộc một lệnh riêng của GNU hoặc một đường dẫn cố định.
3. **Khả chuyển ABI:** chương trình đã biên dịch có thể tương thích với kiến trúc, quy ước gọi hàm, định dạng nhị phân và phiên bản thư viện của môi trường đích. Đây là vấn đề khác với khả chuyển mã nguồn.
4. **Khả chuyển hành vi:** chương trình cho kết quả và xử lý lỗi đúng trên các nền tảng khác nhau, kể cả khi hệ thống tệp, lập lịch, quyền truy cập hoặc thời điểm I/O khác nhau.
5. **Khả chuyển khi triển khai:** chương trình có thể được cài đặt, tìm thư viện phụ thuộc, đọc cấu hình và chạy trong môi trường thực tế của người dùng.

Một chương trình C chỉ dùng các hàm POSIX vẫn phải được biên dịch cho từng nền tảng và kiến trúc. Linux thường dùng định dạng ELF, macOS dùng Mach-O, còn Windows dùng PE/COFF. Tệp thực thi được tạo trên một hệ điều hành thường không thể chạy trực tiếp trên hệ điều hành khác chỉ vì mã nguồn ban đầu dùng POSIX.

Vì vậy, POSIX chủ yếu giúp tăng khả năng dùng chung mã nguồn và hành vi giao diện. Nó không bảo đảm khả năng tương thích nhị phân.

## 6. Cách thiết kế chương trình có tính khả chuyển

### 6.1. Chọn rõ chuẩn và tập giao diện cần hỗ trợ

Trước khi viết mã, xác định phiên bản POSIX tối thiểu và những tùy chọn mà chương trình cần. Một chương trình dùng pthread, shared memory hoặc một giao diện thời gian cụ thể cần kiểm tra nền tảng mục tiêu có hỗ trợ các chức năng đó hay không.

Trong C, có thể dùng feature test macro để yêu cầu header công bố tập giao diện tương ứng. Ví dụ sau yêu cầu các khai báo theo POSIX.1-2008 trên những thư viện hỗ trợ quy ước này:

~~~c
#define _POSIX_C_SOURCE 200809L

#include <unistd.h>
#include <fcntl.h>
~~~

Macro phải được định nghĩa trước khi đưa vào bất kỳ header hệ thống nào. Nếu định nghĩa sau đó, các khai báo đã bị header xử lý sẽ không tự xuất hiện trở lại. Tùy thư viện C và chế độ biên dịch, feature test macro còn ảnh hưởng đến việc hiển thị các phần mở rộng khác.

### 6.2. Ưu tiên giao diện chuẩn

Nếu một giao diện POSIX đáp ứng yêu cầu, hãy ưu tiên nó trong phần mã dùng chung. Chỉ dùng phần mở rộng nền tảng khi có lý do rõ ràng, chẳng hạn cần một khả năng hiệu năng hoặc sự kiện mà giao diện chuẩn không đáp ứng.

Khi dùng phần mở rộng, đặt lời gọi trong một module riêng. Phần còn lại của chương trình chỉ gọi giao diện nội bộ ổn định. Cách tổ chức này giới hạn phạm vi phải sửa khi thêm nền tảng mới.

~~~c
/* event_backend.h: giao diện nội bộ do ứng dụng định nghĩa */
int event_backend_init(void);
int event_backend_wait(int timeout_ms);
void event_backend_destroy(void);
~~~

Các tệp triển khai có thể dùng epoll, kqueue hoặc IOCP tương ứng. Tệp gọi event_backend_wait() không cần biết chi tiết của từng cơ chế.

### 6.3. Phát hiện tính năng thay vì đoán theo tên hệ điều hành

Một hệ điều hành có thể có nhiều phiên bản, thư viện C và cấu hình khác nhau. Hai máy cùng chạy Linux vẫn có thể khác nhau về thư viện, header hoặc tính năng nhân. Vì vậy, kiểm tra xem một hàm hoặc hằng số có biên dịch và liên kết được hay không thường đáng tin cậy hơn việc chỉ kiểm tra tên hệ điều hành.

Hệ thống build như Autoconf hoặc CMake có thể kiểm tra sự tồn tại của header, symbol và khả năng biên dịch một đoạn mã nhỏ. Với các tính năng tùy chọn POSIX, có thể kết hợp macro do header công bố và truy vấn runtime bằng sysconf() khi tiêu chuẩn cung cấp cách kiểm tra tương ứng.

Các macro như __linux__, __APPLE__ hoặc _WIN32 vẫn hữu ích khi chọn module triển khai theo nền tảng. Tuy nhiên, nên dùng chúng ở ranh giới giữa các backend, không rải điều kiện nền tảng khắp logic nghiệp vụ.

### 6.4. Xử lý lỗi và I/O đúng quy tắc

Các thao tác hệ thống thường báo lỗi bằng giá trị trả về và đặt errno. Chỉ đọc errno khi hàm đã báo lỗi theo quy ước của nó. Không giả định mọi lỗi đều có nghĩa giống nhau trên mọi nền tảng.

Với I/O mức thấp:

- Kiểm tra giá trị trả về của từng thao tác.
- Chấp nhận việc read() hoặc write() xử lý ít byte hơn số byte yêu cầu.
- Xử lý EINTR theo ngữ nghĩa của thao tác; có thể cần thử lại khi lời gọi bị ngắt bởi tín hiệu.
- Không lặp vô hạn nếu write() trả về 0 trong khi vẫn còn dữ liệu cần ghi.
- Đóng bộ mô tả tệp khi không còn sử dụng; kiểm tra lỗi đóng khi kết quả ghi cần được xác nhận.
- Không tự động thử lại close() khi gặp lỗi mà chưa hiểu trạng thái bộ mô tả, vì số hiệu đó có thể đã được tái sử dụng.

### 6.5. Tránh giả định về cấu trúc dữ liệu và đường dẫn

Không sao chép toàn bộ struct stat vào một định dạng lưu trữ do ứng dụng tự định nghĩa. Không giả định các trường mở rộng có cùng vị trí hoặc ý nghĩa giữa các hệ điều hành. Hãy chuyển dữ liệu cần thiết sang kiểu nội bộ do chương trình quản lý.

Đối với đường dẫn, tránh ghép chuỗi bằng cách giả định mọi hệ thống có cùng dấu phân cách hoặc cùng quy tắc đặt tên. Nếu ứng dụng có lớp quản lý đường dẫn riêng, hãy để lớp đó chuyển đổi biểu diễn theo nền tảng. Khi cần xác định giới hạn của hệ thống tệp, dùng giao diện truy vấn giới hạn thay vì dựa vào một con số cố định.

### 6.6. Tách thời gian, locale và biểu diễn dữ liệu

Dùng đồng hồ đơn điệu để đo thời lượng và đồng hồ lịch để hiển thị thời điểm. Không so sánh chuỗi ngày tháng được định dạng theo locale như thể chúng luôn có cùng thứ tự.

POSIX cung cấp mô hình locale, nhưng không nên mặc định mọi máy đều có cùng locale hoặc cùng cách sắp xếp chuỗi. Tương tự, UTF-8 rất phổ biến nhưng không phải mọi môi trường POSIX đều được cấu hình giống nhau. Nếu dữ liệu trao đổi cần một encoding cụ thể, hãy quy định encoding đó trong giao thức hoặc định dạng tệp của ứng dụng.

## 7. Ví dụ: sao chép dữ liệu bằng giao diện POSIX

Ví dụ sau minh họa việc sao chép dữ liệu từ một tệp sang tệp khác bằng open(), read(), write() và close(). Hàm ghi xử lý trường hợp write() chỉ ghi được một phần dữ liệu và thử lại khi lời gọi bị ngắt bởi tín hiệu (EINTR).

~~~c
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static int write_all(int fd, const char *buffer, size_t length)
{
    size_t written = 0;

    while (written < length) {
        ssize_t n = write(fd, buffer + written, length - written);

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }

        if (n == 0) {
            errno = EIO;
            return -1;
        }

        written += (size_t)n;
    }

    return 0;
}

static int copy_data(int input_fd, int output_fd)
{
    char buffer[16 * 1024];

    for (;;) {
        ssize_t n = read(input_fd, buffer, sizeof buffer);

        if (n == 0) {
            return 0; /* Đã đến cuối tệp. */
        }

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }

        if (write_all(output_fd, buffer, (size_t)n) < 0) {
            return -1;
        }
    }
}

int main(int argc, char **argv)
{
    int input_fd = -1;
    int output_fd = -1;
    int result = EXIT_FAILURE;

    if (argc != 3) {
        fprintf(stderr, "Cach dung: %s tep-nguon tep-dich\n", argv[0]);
        return EXIT_FAILURE;
    }

    input_fd = open(argv[1], O_RDONLY);
    if (input_fd < 0) {
        perror("open tep nguon");
        goto cleanup;
    }

    output_fd = open(argv[2], O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (output_fd < 0) {
        perror("open tep dich");
        goto cleanup;
    }

    if (copy_data(input_fd, output_fd) < 0) {
        perror("sao chep");
        goto cleanup;
    }

    result = EXIT_SUCCESS;

cleanup:
    if (output_fd >= 0 && close(output_fd) < 0) {
        perror("close tep dich");
        result = EXIT_FAILURE;
    }

    if (input_fd >= 0 && close(input_fd) < 0) {
        perror("close tep nguon");
        result = EXIT_FAILURE;
    }

    return result;
}
~~~

Biên dịch trên hệ thống có trình biên dịch C và thư viện POSIX phù hợp:

~~~sh
cc -std=c11 -Wall -Wextra -Wpedantic copy.c -o copy
./copy input.bin output.bin
~~~

Một số điểm cần quan sát:

- open() trả về file descriptor; giá trị âm cho biết có lỗi.
- read() trả về số byte thực tế đã đọc, 0 biểu thị cuối tệp và giá trị âm biểu thị lỗi.
- write_all() tiếp tục ghi phần dữ liệu còn lại nếu một lần ghi chưa hoàn tất.
- EINTR được xử lý bằng cách thử lại thao tác đọc hoặc ghi.
- Quyền 0666 là quyền yêu cầu ban đầu; quyền thực tế của tệp mới còn chịu ảnh hưởng của umask của tiến trình.
- Mẫu này minh họa I/O cơ bản. Một chương trình sao chép dùng trong sản phẩm còn cần xem xét trường hợp tệp nguồn và tệp đích là cùng một tệp, cách bảo toàn metadata, xử lý tệp lớn, ghi an toàn qua tệp tạm và yêu cầu đồng bộ dữ liệu xuống thiết bị lưu trữ.

Mã nguồn trên dùng các giao diện POSIX phổ biến nên có thể biên dịch trên nhiều hệ Unix-like. Để chạy trên Windows native, cần một môi trường cung cấp các giao diện đó hoặc thay phần I/O bằng backend Windows tương ứng.

## 8. Khả chuyển của shell và công cụ dòng lệnh

POSIX không chỉ liên quan đến API C. Shell và một số tiện ích dòng lệnh cũng có các quy tắc chuẩn hóa. Một script bắt đầu bằng #!/bin/sh nên dùng cú pháp shell POSIX nếu mục tiêu là chạy trên nhiều hệ Unix-like.

Một số cú pháp thường gặp trong Bash nhưng không thuộc shell POSIX gồm mảng Bash, [[ ... ]] và một số dạng mở rộng tham số. Ví dụ, [ ... ] có tính khả chuyển rộng hơn [[ ... ]]. Dùng printf để định dạng đầu ra thường ổn định hơn việc dựa vào các tùy chọn mở rộng của echo.

Tiện ích cùng tên cũng có thể có tùy chọn khác nhau. Chẳng hạn, cú pháp sed -i có khác biệt giữa các bản GNU và BSD. Script cần chạy trên nhiều nền tảng nên dùng tập tùy chọn chuẩn hoặc kiểm tra khả năng của công cụ trước khi gọi phần mở rộng.

Vì vậy, một dự án có mã C dùng POSIX vẫn có thể mất tính khả chuyển nếu script build, script cài đặt hoặc công cụ kiểm thử phụ thuộc riêng vào GNU/Linux.

## 9. Kiểm thử tính khả chuyển

Khả năng biên dịch trên một máy không chứng minh chương trình đúng trên mọi hệ điều hành. Nên kiểm thử theo ma trận gồm nền tảng, trình biên dịch, thư viện và tình huống sử dụng.

Một quy trình thực tế có thể gồm:

1. **Biên dịch với chế độ cảnh báo nghiêm ngặt:** dùng các cảnh báo của trình biên dịch để phát hiện khai báo thiếu, chuyển đổi kiểu và phần mở rộng không mong muốn.
2. **Biên dịch trên nhiều hệ Unix-like:** ví dụ Linux và macOS hoặc một hệ BSD, nếu các nền tảng đó thuộc phạm vi hỗ trợ.
3. **Kiểm tra nền tảng đích khác:** nếu hỗ trợ Windows, kiểm tra riêng Windows native hoặc môi trường tương thích đã chọn.
4. **Kiểm thử lỗi I/O:** thử tệp không tồn tại, thiếu quyền, hết dung lượng, dữ liệu rỗng, dữ liệu lớn và thao tác bị gián đoạn.
5. **Kiểm thử đồng bộ:** chạy nhiều luồng hoặc tiến trình, kiểm tra tranh chấp dữ liệu, deadlock và timeout.
6. **Kiểm thử hệ thống tệp:** thử tên tệp có chữ hoa/thường khác nhau, symbolic link, đường dẫn dài và quyền truy cập.
7. **Kiểm thử thời gian và locale:** kiểm tra timeout, thay đổi đồng hồ, locale khác nhau và dữ liệu có encoding đã quy định.
8. **Kiểm thử đóng gói:** xác nhận định dạng nhị phân, thư viện động, đường dẫn cấu hình và quyền thực thi phù hợp với môi trường triển khai.

Khi một kiểm thử thất bại trên một nền tảng, cần phân loại nguyên nhân: mã dùng API ngoài chuẩn, khác biệt hành vi được tiêu chuẩn cho phép, thiếu tùy chọn POSIX, lỗi trong giả định của chương trình hay lỗi riêng của môi trường build. Phân loại đúng giúp chọn cách sửa phù hợp.

## 10. Các lỗi thiết kế thường làm giảm tính khả chuyển

- **Gọi trực tiếp API đặc thù trong logic chính:** khiến mã nghiệp vụ phụ thuộc vào một nhân hoặc thư viện cụ thể.
- **Dựa vào phần mở rộng mà không kiểm tra:** ví dụ dùng epoll hoặc kqueue trong phần mã được kỳ vọng chạy ở mọi nơi.
- **Giả định một lần đọc hoặc ghi luôn hoàn tất:** có thể làm mất dữ liệu khi thao tác chỉ xử lý một phần.
- **Bỏ qua errno và giá trị trả về:** khiến lỗi quyền truy cập, lỗi tệp hoặc gián đoạn bị hiểu thành kết quả hợp lệ.
- **Giả định hệ thống tệp giống nhau:** đặc biệt về phân biệt hoa/thường, symbolic link, ACL và quyền sở hữu.
- **Dùng cấu trúc hệ thống như định dạng dữ liệu riêng:** làm dữ liệu phụ thuộc layout của một nền tảng.
- **Dùng thời gian lịch để đo timeout:** có thể sai khi đồng hồ hệ thống thay đổi.
- **Dùng cú pháp Bash trong script /bin/sh:** làm script không chạy trên shell POSIX tối giản.
- **Cho rằng mã nguồn POSIX tạo ra một tệp thực thi dùng chung:** bỏ qua khác biệt ABI, kiến trúc và định dạng nhị phân.

Một lưu ý khác là khả năng khả chuyển không đồng nghĩa với an toàn. Ví dụ, kiểm tra quyền hoặc kiểm tra sự tồn tại của đường dẫn rồi mới mở tệp có thể tạo ra khoảng thời gian để đối tượng bị thay đổi (TOCTOU). Khi xử lý tệp trong môi trường nhiều người dùng hoặc có đối thủ, cần dùng các thao tác nguyên tử và giao diện kiểm soát đường dẫn phù hợp, đồng thời kiểm tra quyền theo mô hình bảo mật của nền tảng.

## 11. Checklist khi xây dựng phần mềm dùng POSIX

Trước khi phát hành một chương trình cho nhiều hệ điều hành, hãy kiểm tra:

- [ ] Đã xác định hệ điều hành, kiến trúc và phiên bản POSIX tối thiểu cần hỗ trợ.
- [ ] Đã liệt kê các tùy chọn POSIX hoặc phần mở rộng mà chương trình phụ thuộc.
- [ ] Các header và feature test macro được khai báo đúng thứ tự.
- [ ] Phần mở rộng nền tảng được giới hạn trong module triển khai riêng.
- [ ] Mọi thao tác I/O đều kiểm tra giá trị trả về và xử lý I/O một phần.
- [ ] Lỗi hệ thống được xử lý theo errno và ngữ nghĩa của từng giao diện.
- [ ] Không giả định cấu trúc stat, dirent, quyền tệp hoặc đường dẫn giống nhau.
- [ ] Script build và script vận hành dùng cú pháp, tùy chọn có tính khả chuyển.
- [ ] Đã biên dịch và chạy kiểm thử trên các nền tảng thuộc phạm vi hỗ trợ.
- [ ] Đã kiểm tra thư viện phụ thuộc, ABI và cách đóng gói cho từng nền tảng.

## 12. Kết luận

POSIX tạo ra một hợp đồng giao diện chung cho nhiều dịch vụ hệ điều hành. Nhờ dùng các giao diện chuẩn như file descriptor, thao tác tiến trình, pthread, tín hiệu, thời gian và socket, chương trình có thể chia sẻ phần lớn mã nguồn giữa các hệ Unix-like.

Tính khả chuyển vẫn phụ thuộc vào cách chương trình xử lý khác biệt về hệ thống tệp, quyền truy cập, phần mở rộng, ABI, shell và môi trường triển khai. Thiết kế tốt bắt đầu bằng việc chọn rõ chuẩn cần hỗ trợ, cô lập phần phụ thuộc nền tảng, xử lý lỗi theo đúng hợp đồng và kiểm thử trên các hệ điều hành mục tiêu.
