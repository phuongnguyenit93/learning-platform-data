# Mô hình một luồng mỗi kết nối và giới hạn mở rộng

## 1. Mô hình một luồng mỗi kết nối là gì?

Một máy chủ mạng thường phải phục vụ nhiều client cùng lúc. Mỗi client mở một kết nối TCP, gửi yêu cầu, chờ phản hồi và có thể giữ kết nối mở để trao đổi nhiều lần. Một cách triển khai trực tiếp là tạo một luồng thực thi riêng cho từng kết nối. Mô hình này thường được gọi là **thread-per-connection** (một luồng mỗi kết nối).

Luồng chính của máy chủ lắng nghe cổng mạng và chấp nhận kết nối mới. Mỗi khi `accept()` trả về một socket, máy chủ tạo một worker thread để xử lý socket đó. Worker có thể dùng API blocking như `recv()`, `read()` hoặc `write()`; khi chờ dữ liệu, luồng bị chặn và hệ điều hành có thể lập lịch cho luồng khác chạy.

Sơ đồ khái quát:

```text
                    Máy chủ
                       |
                 accept() loop
                       |
          +------------+------------+
          |            |            |
          v            v            v
       Socket A     Socket B     Socket C
          |            |            |
          v            v            v
       Thread A     Thread B     Thread C
          |            |            |
       xử lý A      xử lý B      xử lý C
          |            |            |
       đọc/ghi      đọc/ghi      đọc/ghi
       blocking     blocking     blocking
```

Mỗi worker thường quản lý vòng đời của một kết nối: đọc dữ liệu, phân tích yêu cầu, gọi logic nghiệp vụ, gửi phản hồi và đóng socket khi phiên kết thúc. Cách tổ chức này dễ hiểu vì luồng xử lý của một client có thể viết tuần tự như một chương trình thông thường.

Tuy nhiên, số kết nối đồng thời cũng trở thành số luồng gần tương ứng. Khi số client tăng, máy chủ phải quản lý nhiều stack thread, cấu trúc kernel, socket, bộ đệm và trạng thái ứng dụng. Đây là giới hạn chính của mô hình.

## 2. Luồng xử lý của một máy chủ thread-per-connection

### 2.1. Accept loop và tạo worker

Luồng chính thường thực hiện các bước:

1. Tạo listening socket và bind vào địa chỉ/cổng.
2. Gọi `listen()` để bắt đầu nhận kết nối.
3. Lặp gọi `accept()`; thao tác này thường chờ khi chưa có kết nối được chấp nhận.
4. Khi có client, nhận socket mới đại diện cho kết nối đó.
5. Tạo worker thread, chuyển quyền sở hữu socket cho worker.
6. Worker xử lý giao thức cho đến khi kết nối đóng hoặc gặp lỗi.

Listening socket và connected socket có vai trò khác nhau. Listening socket tiếp tục chờ kết nối mới; mỗi lần `accept()` thành công tạo ra một socket riêng để giao tiếp với một client. Một worker xử lý socket đã được chấp nhận không làm mất khả năng accept các client tiếp theo, miễn là luồng accept vẫn tiếp tục chạy.

### 2.2. Ví dụ Java đơn giản

Đoạn mã minh họa ý tưởng tạo một platform thread cho mỗi kết nối:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;

public final class ThreadPerConnectionServer {
    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(8080)) {
            while (!server.isClosed()) {
                Socket client = server.accept();

                Thread worker = new Thread(() -> {
                    try (Socket connection = client) {
                        connection.setSoTimeout(15_000);
                        handleClient(connection);
                    } catch (IOException e) {
                        System.err.println("Connection failed: " + e);
                    }
                });

                worker.start();
            }
        }
    }

    private static void handleClient(Socket client) throws IOException {
        // Đọc request theo framing của giao thức,
        // xử lý nghiệp vụ và gửi response.
    }
}
```

Ví dụ này cố ý giữ phần xử lý giao thức ở dạng khung. Trong chương trình thật, cần xác định framing, giới hạn kích thước request, timeout đọc/ghi, xử lý lỗi, logging, graceful shutdown và chính sách giới hạn số kết nối. Mỗi worker cũng cần bảo đảm socket được đóng khi hoàn tất.

Đoạn mã tạo thread không giới hạn. Nó phù hợp để minh họa mô hình, nhưng nếu client có thể mở rất nhiều kết nối thì server có thể tạo luồng nhanh hơn khả năng tài nguyên cho phép. Không nên đưa nguyên mẫu này vào môi trường tải lớn mà không có admission control và giám sát.

### 2.3. Một luồng cho mỗi kết nối khác một luồng cho mỗi yêu cầu

Hai mô hình dễ bị nhầm:

- **Thread-per-connection:** một worker gắn với kết nối trong phần lớn vòng đời của kết nối. Nếu HTTP keep-alive hoặc giao thức khác giữ socket mở, worker có thể tồn tại ngay cả khi client đang nhàn rỗi.
- **Thread-per-request:** mỗi yêu cầu được giao cho một worker; kết nối có thể được quản lý riêng hoặc tái sử dụng giữa nhiều yêu cầu.

Với giao thức có nhiều request trên một kết nối, thread-per-connection có thể xử lý các request tuần tự trong cùng worker. Thread-per-request có thể cho phép xử lý độc lập hơn, nhưng cần quản lý thứ tự phản hồi, trạng thái phiên và đồng bộ trên cùng kết nối.

Một server dùng thread pool không nhất thiết là thread-per-connection. Pool có số worker giới hạn và phân phối tác vụ; worker có thể xử lý một request rồi quay lại pool, hoặc giữ kết nối trong thời gian dài nếu thiết kế giao thức như vậy. Cần xem đơn vị công việc mà worker sở hữu.

## 3. Vì sao mô hình này dễ lập trình?

### 3.1. Luồng điều khiển tuần tự

Trong worker, logic xử lý có thể viết theo thứ tự tự nhiên:

1. Đọc header.
2. Đọc payload.
3. Kiểm tra thông tin xác thực.
4. Gọi dịch vụ nghiệp vụ.
5. Ghi phản hồi.
6. Chờ yêu cầu tiếp theo hoặc kết thúc kết nối.

Lập trình viên có thể dùng biến cục bộ và call stack riêng cho từng kết nối. Không cần tự quản lý một state machine duy nhất cho hàng nghìn socket như trong một event loop thuần.

### 3.2. Blocking I/O đơn giản về mặt logic

Khi worker gọi `read()` hoặc `recv()` trên socket blocking và chưa có dữ liệu, lời gọi chờ. Khi dữ liệu tới, worker tiếp tục ngay sau dòng lệnh đã chờ. Mã nguồn dễ đọc và các ngoại lệ có thể được xử lý bằng cơ chế thông thường của ngôn ngữ.

Luồng bị block không nhất thiết chiếm trọn một lõi CPU trong thời gian chờ. Hệ điều hành đưa luồng sang trạng thái ngủ/chờ và có thể chạy luồng khác. Chi phí vẫn tồn tại ở bộ nhớ, cấu trúc quản lý luồng, socket và việc đánh thức/lập lịch khi I/O sẵn sàng.

### 3.3. Cô lập trạng thái theo kết nối

Mỗi worker có stack và biến cục bộ riêng. Điều này giúp lưu trạng thái giao thức của một client mà không cần đặt mọi thứ vào một cấu trúc state machine dùng chung.

Tuy vậy, các worker thường chia sẻ cache, connection pool, bộ đếm, cấu hình và dữ liệu nghiệp vụ. Những vùng dùng chung vẫn cần đồng bộ bằng mutex, lock, atomic hoặc cơ chế phù hợp. Thread-per-connection không tự loại bỏ race condition.

## 4. Các giới hạn mở rộng chính

### 4.1. Bộ nhớ cho mỗi luồng

Mỗi OS thread cần cấu trúc quản lý trong kernel và vùng stack cho call frame, biến cục bộ, địa chỉ trả về và trạng thái thực thi. Khi có N kết nối, mô hình có thể cần xấp xỉ N thread, nên chi phí luồng tăng theo số kết nối.

Stack thường có một kích thước dự trữ (reservation) và chỉ một phần trang được commit hoặc chạm tới trong quá trình chạy, tùy hệ điều hành và runtime. Vì vậy, không nên nhân số luồng với kích thước stack cấu hình rồi coi kết quả là RAM thực tế chắc chắn đã sử dụng. Tuy nhiên, reservation vẫn tiêu thụ không gian địa chỉ và mỗi thread còn có chi phí cấu trúc, guard page, kernel stack hoặc metadata tùy nền tảng.

Ngoài stack, mỗi kết nối có thể giữ:

- Socket và cấu trúc quản lý trong kernel.
- Bộ đệm gửi/nhận TCP; kích thước thực tế có thể thay đổi theo hệ điều hành và thuật toán autotuning.
- TLS state nếu dùng HTTPS hoặc giao thức mã hóa.
- Bộ đệm ứng dụng, parser state và dữ liệu phiên.
- Timer, deadline, thống kê và các đối tượng liên quan.

Do đó, tổng bộ nhớ tăng theo cả số kết nối lẫn lượng trạng thái mỗi kết nối. Một kết nối nhàn rỗi vẫn có thể giữ worker thread và các tài nguyên này.

### 4.2. Lập lịch và chuyển ngữ cảnh

Hệ điều hành phải quản lý trạng thái runnable, blocked và sleeping của các luồng. Khi có nhiều luồng runnable, scheduler cần phân phối thời gian CPU, lưu và khôi phục trạng thái, duy trì cấu trúc lập lịch và xử lý chuyển ngữ cảnh.

Cần phân biệt hai trường hợp:

- Nhiều thread đang chờ I/O: chúng không liên tục tiêu thụ CPU như các thread busy-loop, nhưng vẫn chiếm tài nguyên và có chi phí khi được đánh thức.
- Nhiều thread runnable cùng lúc: chúng cạnh tranh CPU. Nếu số thread runnable vượt xa số lõi khả dụng, scheduler phải luân phiên nhiều hơn, làm tăng overhead và có thể giảm cache locality.

Vì vậy, “có nhiều thread” không tự động đồng nghĩa CPU luôn quá tải. Vấn đề phụ thuộc bao nhiêu thread thực sự runnable, tần suất wakeup, thời lượng xử lý và mức cạnh tranh tài nguyên.

### 4.3. Thread creation và teardown

Tạo thread và kết thúc thread có chi phí cấp phát, khởi tạo stack, đăng ký với runtime/kernel và dọn dẹp tài nguyên. Nếu kết nối đến rồi đi với tốc độ cao, tạo mới một thread cho mỗi kết nối có thể trở thành phần chi phí đáng kể.

Một số runtime tái sử dụng worker qua thread pool; một số runtime hỗ trợ lightweight/virtual thread để giảm chi phí mỗi tác vụ. Tuy nhiên, thread pool và virtual thread là các lựa chọn triển khai khác nhau; không nên giả định chúng có cùng giới hạn hoặc ngữ nghĩa.

### 4.4. Giới hạn file descriptor và socket

Mỗi kết nối TCP đã accept thường cần một socket handle hoặc file descriptor trong tiến trình. Tiến trình và hệ điều hành có giới hạn về số descriptor, số socket và tài nguyên mạng.

Trên Linux, các giới hạn có thể liên quan đến `RLIMIT_NOFILE`, giới hạn file descriptor toàn hệ thống và các giới hạn tài nguyên khác. Trên Windows, handle và socket cũng chịu giới hạn hệ thống và tài nguyên. Tăng giới hạn cấu hình không tạo thêm RAM, CPU hoặc băng thông; nó chỉ nới một rào cản cụ thể.

Cũng cần phân biệt số kết nối inbound đã thiết lập với dải ephemeral port của kết nối outbound. Một server có thể nhận nhiều kết nối tới cùng địa chỉ/cổng lắng nghe vì mỗi kết nối được phân biệt bởi bộ địa chỉ/port hai đầu và giao thức. Ephemeral port thường là vấn đề nổi bật hơn với số lượng lớn kết nối outbound từ cùng một địa chỉ nguồn tới cùng đích, tùy mô hình mạng và NAT.

### 4.5. Hàng đợi accept và khả năng tiếp nhận kết nối

Khi client kết nối nhanh hơn khả năng server accept và xử lý, các kết nối mới có thể chờ trong hàng đợi của TCP/listening socket. Tham số backlog và các giới hạn kernel ảnh hưởng khả năng hấp thụ đợt kết nối mới.

Backlog không phải giới hạn tổng số kết nối đã thiết lập. Nó chủ yếu liên quan tới các kết nối đang chờ được accept hoặc trạng thái bắt tay, với chi tiết phụ thuộc hệ điều hành. Nếu accept loop bị chặn bởi công việc nặng hoặc thread creation quá chậm, hàng đợi có thể đầy và client gặp timeout hoặc lỗi kết nối.

Một thiết kế thường giữ accept loop ngắn: accept socket, kiểm tra điều kiện cơ bản, áp dụng giới hạn và chuyển xử lý sang worker phù hợp.

### 4.6. Slow clients và kết nối nhàn rỗi

Một client có thể mở kết nối nhưng gửi dữ liệu rất chậm, gửi header từng byte hoặc giữ kết nối không hoạt động lâu. Với thread-per-connection, worker tương ứng có thể bị giữ ở blocking read trong suốt thời gian đó.

Đây là một rủi ro đáng kể với server công khai. Một số lượng nhỏ client chậm có thể giữ nhiều worker mà không tạo ra nhiều công việc hữu ích. Các kỹ thuật giảm rủi ro gồm:

- Timeout đọc và ghi.
- Deadline tổng cho một request hoặc giai đoạn giao thức.
- Giới hạn thời gian nhận header và body.
- Giới hạn kích thước payload.
- Giới hạn số kết nối trên mỗi IP hoặc danh tính khi phù hợp.
- Rate limiting và cơ chế từ chối sớm.
- Theo dõi kết nối idle và đóng các phiên vượt chính sách.

Timeout đọc từng thao tác không luôn tương đương deadline toàn request. Client có thể gửi một byte trước mỗi timeout để giữ kết nối sống; deadline tổng giúp giới hạn thời gian tối đa của cả giai đoạn.

### 4.7. Lock contention và tài nguyên dùng chung

Khi nhiều worker cùng truy cập cache, cấu trúc phiên, bộ đếm hoặc connection pool, lock có thể trở thành điểm nghẽn. Một worker giữ lock lâu có thể khiến nhiều worker khác chờ, dù chúng đang xử lý các kết nối khác nhau.

Cần tránh giữ lock trong lúc chờ I/O hoặc gọi dịch vụ từ xa. Có thể giảm tranh chấp bằng cách chia shard, dùng cấu trúc dữ liệu phù hợp, giảm vùng critical section hoặc chuyển một số thao tác sang hàng đợi.

## 5. Quan hệ giữa số kết nối, tốc độ đến và thời gian sống

Số kết nối đồng thời không chỉ phụ thuộc số request mỗi giây. Với kết nối được giữ lâu, số kết nối có thể lớn ngay cả khi mỗi client gửi ít dữ liệu.

Theo định luật Little, trong trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- L là số lượng trung bình công việc hoặc đối tượng đang nằm trong hệ thống.
- \(\lambda\) là tốc độ đến trung bình.
- W là thời gian trung bình một đối tượng ở trong hệ thống.

Nếu một server duy trì trung bình 2.000 kết nối mới mỗi giây và mỗi kết nối tồn tại trung bình 10 giây, số kết nối đồng thời trung bình có thể ở khoảng 20.000, nếu giả định hệ thống ổn định và các đại lượng được đo trên cùng phạm vi.

Với thread-per-connection, con số này gần với số worker thread cần duy trì. Nếu kết nối keep-alive sống lâu nhưng phần lớn thời gian nhàn rỗi, worker vẫn tồn tại dù không xử lý request.

Cần đo cả:

- Tốc độ mở kết nối mới.
- Thời gian sống của kết nối.
- Số kết nối đồng thời.
- Số request trên mỗi kết nối.
- Thời gian xử lý và thời gian chờ I/O.
- Tỷ lệ kết nối idle hoặc slow client.

Không thể suy ra số thread cần thiết chỉ từ request/second nếu chưa biết thời gian sống và mô hình tái sử dụng kết nối.

## 6. Giới hạn theo loại tải

### 6.1. I/O-bound workload

Với tải I/O-bound, worker thường dành nhiều thời gian chờ mạng, đĩa hoặc dịch vụ khác. Thread-per-connection giúp mã xử lý đơn giản và cho phép nhiều worker chờ độc lập.

Tuy nhiên, nếu có hàng chục nghìn kết nối lâu dài, mỗi kết nối giữ một OS thread có thể làm chi phí bộ nhớ và quản lý luồng trở nên đáng kể. Các client nhàn rỗi vẫn giữ worker; số luồng lớn có thể làm tăng thời gian khởi tạo, dọn dẹp và áp lực tài nguyên.

### 6.2. CPU-bound workload

Với tải CPU-bound, worker thực hiện nhiều tính toán mà ít chờ I/O. Số thread runnable quá lớn so với số lõi CPU thường không tăng thông lượng; chúng chỉ cạnh tranh thời gian xử lý và làm tăng chuyển ngữ cảnh.

Một thread pool có số worker gần với khả năng CPU thường phù hợp hơn cho phần tính toán. Có thể tách bước nhận/gửi mạng khỏi bước xử lý CPU nặng để không giữ worker kết nối trong lúc tính toán dài.

### 6.3. Mixed workload

Nhiều server vừa chờ I/O vừa xử lý CPU. Nếu một worker thread-per-connection vừa giữ socket vừa thực hiện tính toán nặng, các kết nối khác vẫn có worker riêng nhưng số thread runnable có thể tăng cao.

Một kiến trúc thường dùng là:

- Tầng I/O nhận kết nối và đọc/ghi dữ liệu.
- Tầng worker pool xử lý tác vụ CPU-bound có giới hạn.
- Hàng đợi hữu hạn nối hai tầng.
- Kết quả được trả về đúng kết nối hoặc request ban đầu.
- Có timeout và cancellation để không giữ tài nguyên khi client đã rời đi.

## 7. Các hướng thay thế và bổ sung

### 7.1. Thread pool

Thread pool tạo trước một số worker hữu hạn và tái sử dụng chúng cho nhiều tác vụ. Khi có công việc, tác vụ được đưa vào queue; worker rảnh lấy tác vụ tiếp theo.

Ưu điểm:

- Giới hạn số worker thread và chi phí tạo/hủy liên tục.
- Tái sử dụng worker, giảm overhead khi tác vụ ngắn.
- Có thể kiểm soát mức song song theo CPU và tài nguyên.
- Dễ đặt hàng đợi, giới hạn đồng thời và backpressure.

Giới hạn:

- Nếu một worker blocking trên một kết nối lâu dài, worker đó không thể xử lý tác vụ khác trong thời gian chờ.
- Queue không giới hạn có thể tích tụ công việc và làm tăng độ trễ.
- Cần xử lý fairness, timeout, cancellation và lỗi worker.
- Pool quá nhỏ làm throughput thấp; pool quá lớn lại tái tạo vấn đề oversubscription.

Thread pool phù hợp khi đơn vị công việc có thời lượng hữu hạn, chẳng hạn xử lý từng request hoặc tác vụ nền. Một pool nhỏ dùng để giữ một worker cho từng kết nối lâu dài vẫn có thể cạn worker khi số kết nối vượt kích thước pool.

### 7.2. Event-driven I/O

Mô hình event-driven dùng một hoặc một số event loop để theo dõi nhiều socket. Socket thường được đặt ở chế độ non-blocking. Event loop chờ hệ điều hành thông báo socket nào có thể đọc/ghi hoặc yêu cầu I/O nào đã hoàn tất, sau đó xử lý phần việc sẵn sàng.

Các API thường gặp:

- `select()` và `poll()`: theo dõi tập descriptor.
- `epoll` trên Linux: theo dõi sự kiện trên nhiều descriptor với cơ chế đăng ký.
- `kqueue` trên BSD/macOS: giao diện sự kiện cho socket và các nguồn khác.
- I/O completion ports (IOCP) trên Windows: mô hình thông báo hoàn tất I/O.
- `io_uring` trên Linux: giao diện submission/completion queue cho một số thao tác bất đồng bộ.

Event-driven có thể quản lý nhiều kết nối với ít OS thread hơn vì một event loop phục vụ nhiều socket. Tuy nhiên, nó yêu cầu thiết kế state machine rõ ràng, xử lý partial read/write, cancellation, backpressure và lỗi bất đồng bộ.

Một event loop không nhất thiết là một thread duy nhất cho toàn máy chủ. Server có thể chạy nhiều event loop trên nhiều lõi, mỗi loop sở hữu một nhóm kết nối.

### 7.3. Asynchronous I/O và async/await

Asynchronous I/O cho phép khởi tạo thao tác rồi tiếp tục công việc khác trước khi có kết quả. Khi thao tác hoàn tất, runtime hoặc hệ điều hành thông báo để chương trình tiếp tục.

Cú pháp `async/await` làm luồng logic dễ đọc hơn nhưng không có nghĩa mỗi hàm async tương ứng với một OS thread. Runtime có thể lưu trạng thái coroutine/task và multiplex nhiều task trên một nhóm worker thread.

Một thao tác I/O thực sự bất đồng bộ cần được hỗ trợ bởi runtime, hệ điều hành hoặc một cơ chế nền. Nếu hàm blocking được gọi trực tiếp trong event loop, nó vẫn có thể chặn event loop và làm nhiều kết nối khác bị trì hoãn.

### 7.4. Lightweight thread, virtual thread và goroutine

Một số runtime cung cấp đơn vị thực thi nhẹ hơn OS thread:

- Java virtual threads được runtime lập lịch lên một số lượng platform thread nhỏ hơn trong nhiều trường hợp.
- Goroutine của Go là đơn vị thực thi nhẹ được runtime multiplex lên OS threads.
- Coroutine trong nhiều ngôn ngữ lưu trạng thái tiếp tục và nhường quyền khi chờ bất đồng bộ.

Các mô hình này giúp viết mã gần với phong cách tuần tự trong khi giảm số OS thread cần duy trì. Tuy nhiên, blocking native call, khóa lâu, pinning hoặc tác vụ CPU-bound vẫn có thể làm giảm khả năng multiplex; cần hiểu đặc tính runtime đang dùng.

### 7.5. Kiến trúc lai

Một server có thể kết hợp:

- Event loop hoặc async runtime quản lý socket và kết nối.
- Bounded worker pool xử lý tính toán CPU-bound.
- Queue giới hạn để chuyển tác vụ giữa hai tầng.
- Một số worker blocking cho thư viện cũ hoặc thao tác không hỗ trợ async.
- Giới hạn kết nối, deadline và backpressure xuyên suốt.

Kiến trúc lai giúp dùng mô hình phù hợp cho từng loại công việc. Đổi lại, nó cần quản lý context, cancellation và kết quả bất đồng bộ rõ ràng.

## 8. Bảng so sánh các mô hình

| Tiêu chí | Thread-per-connection | Thread pool / thread-per-request | Event-driven / async |
|---|---|---|---|
| Đơn vị thực thi | Một worker gắn với mỗi kết nối | Worker tái sử dụng cho tác vụ | Event loop hoặc task/coroutine |
| Cách chờ I/O | Thường blocking | Có thể blocking hoặc async tùy thiết kế | Thường non-blocking hoặc completion-based |
| Số OS thread | Tăng gần theo số kết nối | Bị giới hạn theo kích thước pool | Có thể ít hơn nhiều so với số kết nối |
| Độ đơn giản mã | Dễ viết tuần tự | Tương đối đơn giản với task hữu hạn | Cần quản lý state và callback/task |
| Kết nối nhàn rỗi | Vẫn giữ worker | Có thể không giữ worker nếu tách connection state | Có thể giữ state mà không giữ một OS thread riêng |
| Tải CPU-bound | Dễ oversubscribe nếu nhiều worker runnable | Dễ giới hạn song song | Thường cần worker pool riêng |
| Rủi ro chính | Cạn thread/memory, slow clients | Pool starvation, queue growth | Blocking event loop, state/cancellation phức tạp |
| Phù hợp | Quy mô vừa, giao thức blocking, kết nối có thời gian sống hữu hạn | Tác vụ có thời lượng hữu hạn và cần giới hạn song song | Nhiều kết nối đồng thời, I/O chờ nhiều |

Không có một ngưỡng kết nối cố định mà thread-per-connection chắc chắn thất bại. Khả năng thực tế phụ thuộc runtime, cấu hình stack, RAM, giới hạn OS, workload, thời gian sống kết nối và yêu cầu độ trễ. Cần đo trên môi trường gần sản xuất thay vì chọn kiến trúc chỉ theo một con số chung.

## 9. Backpressure và kiểm soát quá tải

### 9.1. Vì sao cần backpressure?

Nếu server accept kết nối nhanh nhưng worker hoặc dịch vụ phía sau xử lý chậm, số worker và yêu cầu chờ có thể tăng không giới hạn. Khi đó, server giữ thêm socket, thread, bộ đệm và trạng thái nhưng không tăng được tốc độ hoàn thành.

**Backpressure** là cơ chế làm chậm, giới hạn hoặc từ chối công việc khi tầng phía sau không thể tiếp nhận thêm. Trong thread-per-connection, các biện pháp có thể gồm:

- Giới hạn số kết nối đồng thời.
- Giới hạn số worker đang hoạt động.
- Dùng semaphore hoặc admission controller trước khi tạo thread.
- Từ chối kết nối mới hoặc đóng sớm khi vượt ngưỡng.
- Giới hạn hàng đợi tác vụ và số request đang xử lý trên mỗi kết nối.
- Rate limit theo IP, tenant hoặc danh tính.
- Dùng timeout và deadline để giải phóng tài nguyên bị giữ quá lâu.

### 9.2. Vì sao queue vô hạn nguy hiểm?

Nếu mọi kết nối đều được accept rồi đưa vào một queue không giới hạn, server chỉ chuyển quá tải từ tầng socket sang tầng queue. Thời gian chờ tăng, bộ nhớ bị chiếm và người dùng nhận phản hồi muộn hơn.

Hàng đợi hữu hạn làm áp lực được truyền ngược tới producer hoặc client. Khi đầy, hệ thống có thể từ chối, giảm tốc, hoặc áp dụng chính sách ưu tiên. Đây thường là hành vi dễ kiểm soát hơn việc tiếp tục nhận công việc cho đến khi cạn tài nguyên.

### 9.3. Giới hạn theo từng lớp

Một hệ thống có thể đặt giới hạn riêng cho:

- Kết nối TCP đã accept.
- Kết nối đang handshake TLS.
- Request đang đọc body.
- Request đang xử lý nghiệp vụ.
- Tác vụ CPU trong worker pool.
- Kết nối tới database hoặc dịch vụ phụ thuộc.
- Hàng đợi phản hồi đang chờ ghi ra socket.

Giới hạn cần phối hợp. Ví dụ, cho phép 50.000 kết nối nhưng chỉ 100 request đồng thời có thể phù hợp với kết nối keep-alive; nhưng nếu mỗi request giữ một worker thread trong suốt thời gian kết nối, giới hạn worker sẽ trở thành nút thắt.

## 10. Ví dụ tính toán năng lực ở mức sơ bộ

Giả sử một server có 8 lõi CPU, nhận 1.000 kết nối mới mỗi giây và mỗi kết nối tồn tại trung bình 20 giây. Theo định luật Little, số kết nối đồng thời trung bình có thể xấp xỉ:

\[
L = 1.000 \times 20 = 20.000
\]

Với thread-per-connection, server có thể cần khoảng 20.000 worker thread trong trạng thái ổn định nếu mọi kết nối đều giữ một thread. Con số này chưa tính đợt tăng đột biến, kết nối chưa hoàn tất handshake, kết nối nội bộ và các thread nền khác.

Nếu mỗi worker giữ trung bình 32 KiB dữ liệu stack đã thực sự chạm tới cùng 20 KiB trạng thái ứng dụng, phần bộ nhớ tương ứng đã khoảng:

\[
20.000 \times (32 + 20)\text{ KiB}
\approx 1.016\text{ MiB}
\]

Đây chỉ là phép tính minh họa với giả định cụ thể, không phải ước lượng tổng RAM của một runtime. Còn phải tính cấu trúc kernel, vùng stack dự trữ, socket buffer, TLS state, heap, cache, allocator và các thành phần khác. Stack reservation cũng không đồng nghĩa toàn bộ vùng đó đã chiếm RAM vật lý.

Nếu server dùng event loop với 8 loop thread, số OS thread quản lý socket có thể thấp hơn đáng kể, nhưng mỗi kết nối vẫn cần trạng thái, bộ đệm và tài nguyên kernel. Event-driven giảm chi phí thread-per-connection chứ không làm số kết nối trở nên miễn phí.

## 11. Đo lường và tìm điểm nghẽn

Khi kiểm tra một server thread-per-connection, cần đo các chỉ số ở cả tầng ứng dụng, runtime và hệ điều hành:

| Nhóm | Chỉ số nên theo dõi | Ý nghĩa |
|---|---|---|
| Kết nối | Active, idle, new connections/s, connection duration | Biết quy mô và vòng đời kết nối |
| Luồng | Thread count, runnable/blocked, thread creation rate | Phát hiện tăng thread và tranh chấp CPU |
| CPU | User/system CPU, context switches, run queue | Phân biệt tải tính toán với overhead lập lịch |
| Bộ nhớ | RSS, virtual size, stack usage, heap, socket memory | Phát hiện chi phí theo kết nối và rò rỉ |
| Socket/OS | File descriptor usage, accept queue, retransmission, socket errors | Tìm giới hạn kernel hoặc mạng |
| Độ trễ | p50/p95/p99, time-to-first-byte, request duration | Phát hiện tail latency và client chậm |
| Quá tải | Queue depth, rejected connections, timeout, rate-limit count | Đánh giá backpressure |

Cách diễn giải ví dụ:

- Thread count tăng cùng active connections, trong khi phần lớn thread blocked: mô hình đang giữ nhiều worker cho kết nối chờ.
- CPU cao, nhiều thread runnable và context switch tăng: có thể đang oversubscribe hoặc có tranh chấp.
- RSS tăng gần tuyến tính theo active connections: cần xem stack đã chạm tới, socket buffer và trạng thái ứng dụng.
- p99 tăng trong khi queue depth tăng: consumer hoặc dịch vụ phụ thuộc có thể không theo kịp.
- Accept queue đầy và connection timeout tăng: accept loop hoặc năng lực xử lý kết nối có thể là điểm nghẽn.

Không nên kết luận chỉ từ một chỉ số. Ví dụ, thread blocked nhiều có thể là bình thường với I/O-bound server; cần đối chiếu số kết nối, memory pressure, latency và tốc độ hoàn thành.

## 12. Các lỗi thiết kế thường gặp

### 12.1. Tạo thread không giới hạn

Mỗi kết nối mới tạo một thread mà không có giới hạn. Khi tải tăng đột biến, server có thể cạn bộ nhớ hoặc chạm giới hạn thread trước khi có cơ hội trả lỗi có kiểm soát.

Giải pháp là giới hạn kết nối/worker, từ chối sớm khi quá tải, dùng pool hoặc chọn mô hình multiplexing phù hợp.

### 12.2. Không đặt timeout cho client

Một client có thể giữ worker mãi bằng cách không gửi đủ request hoặc không đọc response. Cần timeout theo giai đoạn, deadline tổng, giới hạn kích thước và chính sách idle.

### 12.3. Giữ lock trong lúc blocking I/O

Nếu worker giữ mutex rồi gọi `read()` hoặc chờ dịch vụ từ xa, các worker khác cần mutex đó có thể bị chặn dù không liên quan tới socket đang chờ. Hãy chuẩn bị dữ liệu dưới lock, nhả lock trước khi chờ I/O và cập nhật trạng thái sau đó bằng vùng critical section ngắn.

### 12.4. Không giới hạn công việc CPU

Một request có thể kích hoạt nén, mã hóa, truy vấn phức tạp hoặc xử lý ảnh. Nếu mọi worker kết nối đều chạy tính toán nặng đồng thời, CPU có thể bị oversubscribe và các thao tác I/O khác cũng chậm theo. Tách công việc CPU vào pool hữu hạn giúp kiểm soát mức song song.

### 12.5. Đóng socket không đúng vòng đời

Nếu worker kết thúc mà không đóng socket, descriptor và bộ đệm có thể bị giữ lại. Ngược lại, đóng socket trong khi một tác vụ khác vẫn đang dùng có thể gây lỗi hoặc mất dữ liệu. Quyền sở hữu socket và điểm đóng cần được xác định rõ, nhất là khi truyền socket giữa thread hoặc async task.

### 12.6. Giả định một kết nối chỉ có một request

Với HTTP keep-alive hoặc giao thức persistent, một kết nối có thể mang nhiều request. Worker cần đọc framing đúng và quản lý trạng thái qua nhiều request. Nếu giao thức cho phép pipelining hoặc xử lý song song trên một kết nối, cần quy định thứ tự phản hồi và đồng bộ ghi socket.

## 13. Khi nào nên dùng thread-per-connection?

Mô hình này thường phù hợp khi:

- Số kết nối đồng thời ở mức vừa phải và có thể dự đoán.
- Kết nối có thời gian sống hữu hạn, không giữ worker nhàn rỗi quá lâu.
- Giao thức dùng blocking I/O và luồng xử lý tuần tự giúp giảm độ phức tạp.
- Mỗi kết nối cần trạng thái riêng và logic không quá nặng.
- Môi trường runtime và hệ điều hành có đủ tài nguyên thread.
- Đã có giới hạn kết nối, timeout, giám sát và chính sách quá tải.

Nên cân nhắc mô hình khác khi:

- Có rất nhiều kết nối đồng thời nhưng phần lớn idle hoặc chờ mạng.
- Client có thể giữ kết nối lâu hoặc gửi dữ liệu rất chậm.
- Chi phí stack, thread metadata và giới hạn OS trở thành nút thắt.
- Hệ thống cần kiểm soát chặt số worker CPU-bound.
- Runtime đã có event loop, async I/O hoặc lightweight thread phù hợp.

Một lựa chọn thực tế có thể là bắt đầu với thread-per-connection để giữ code đơn giản, đo tải thật, rồi chuyển một số tầng sang thread pool hoặc event-driven khi dữ liệu vận hành cho thấy giới hạn. Không nên chuyển sang kiến trúc phức tạp chỉ vì một ngưỡng kết nối được truyền miệng; cũng không nên giữ mô hình đơn giản nếu số liệu cho thấy nó đã chạm giới hạn.

## 14. Kết nối với nền tảng hệ thống máy tính

Mô hình một luồng mỗi kết nối cho thấy nhiều thành phần nền tảng phối hợp:

- **Tiến trình và luồng:** mỗi kết nối có worker, stack, trạng thái lập lịch và vòng đời riêng.
- **Hệ điều hành:** scheduler quản lý runnable/blocked thread; socket API và kernel buffer điều phối I/O.
- **CPU:** số lõi giới hạn mức song song CPU-bound; context switch và cache locality ảnh hưởng hiệu năng.
- **Bộ nhớ:** stack, heap, socket buffer và TLS state tạo chi phí theo kết nối.
- **Mạng:** TCP keep-alive, timeout, retransmission và thời gian sống kết nối ảnh hưởng số worker cần duy trì.
- **Đồng bộ:** lock contention và race condition xuất hiện khi worker chia sẻ dữ liệu.
- **Ảo hóa/container:** giới hạn CPU, RAM, file descriptor và PID/thread trong container có thể thấp hơn giới hạn host.
- **Quan sát hệ thống:** metric về thread, connection, queue, latency và memory giúp xác định điểm nghẽn trước khi đổi kiến trúc.

Khi đánh giá một server, hãy bắt đầu từ câu hỏi: mỗi kết nối giữ tài nguyên gì trong suốt vòng đời, bao nhiêu kết nối tồn tại đồng thời, worker dành bao nhiêu thời gian chờ I/O so với chạy CPU, và điều gì xảy ra khi client chậm hoặc tải tăng đột biến? Trả lời được các câu hỏi đó giúp xác định thread-per-connection còn phù hợp hay cần thread pool, event loop, async runtime hoặc kiến trúc lai.

