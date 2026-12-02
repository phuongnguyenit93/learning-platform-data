# Copy-on-write và mối quan hệ với tạo tiến trình

## 1. Vì sao tạo tiến trình liên quan đến bộ nhớ ảo?

Khi một chương trình cần tạo tiến trình con, hệ điều hành phải cung cấp cho tiến trình mới một môi trường thực thi: trạng thái CPU, không gian địa chỉ, bảng ánh xạ bộ nhớ, thông tin lập lịch và các tài nguyên liên quan. Nếu sao chép ngay toàn bộ nội dung bộ nhớ của tiến trình cha, thao tác tạo tiến trình có thể rất tốn kém, nhất là khi tiến trình đang giữ một heap lớn nhưng tiến trình con chỉ cần gọi một chương trình khác rồi thay thế ảnh bộ nhớ của mình.

**Copy-on-write (CoW, sao chép khi ghi)** giải quyết vấn đề này bằng cách trì hoãn việc sao chép dữ liệu cho đến khi một bên thực sự ghi vào vùng nhớ cần có bản riêng. Sau khi tạo tiến trình, cha và con có thể cùng tham chiếu các trang vật lý ban đầu. Khi một bên ghi vào trang riêng tư đang được chia sẻ, hệ điều hành tạo một bản sao cho bên ghi rồi cập nhật ánh xạ bộ nhớ.

Cơ chế này đặc biệt quan trọng với mô hình tạo tiến trình kiểu Unix, nơi lời gọi **fork()** tạo tiến trình con từ trạng thái của tiến trình cha. Nó cũng được dùng trong các tình huống khác như ánh xạ bộ nhớ riêng tư, snapshot bộ nhớ và một số cơ chế nhân bản dữ liệu.

Trong môn **Computer Science System Foundations**, CoW kết nối bộ nhớ ảo, bảng trang, page fault, tiến trình, system call, cache và hiệu năng. Hiểu CoW giúp giải thích vì sao fork() có thể nhanh hơn nhiều so với sao chép toàn bộ RAM, đồng thời cho thấy vì sao thao tác ghi sau đó vẫn có chi phí.

## 2. fork() tạo tiến trình con như thế nào?

Trên các hệ điều hành kiểu Unix, fork() tạo một tiến trình con gần như là bản sao logic của tiến trình gọi. Sau khi fork() thành công, hai tiến trình tiếp tục thực thi từ vị trí ngay sau lời gọi, nhưng có PID và luồng điều khiển riêng.

Giá trị trả về giúp phân biệt hai phía:

- Trong tiến trình cha, fork() trả về PID của tiến trình con.
- Trong tiến trình con, fork() trả về 0.
- Nếu tạo tiến trình thất bại, tiến trình cha nhận giá trị -1 và errno mô tả lỗi.

Ví dụ:

~~~c
pid_t pid = fork();

if (pid < 0) {
    /* Tạo tiến trình thất bại. */
} else if (pid == 0) {
    /* Nhánh tiến trình con. */
} else {
    /* Nhánh tiến trình cha; pid là PID của con. */
}
~~~

Cha và con có không gian địa chỉ ảo riêng theo ngữ nghĩa tiến trình. Nếu cha gán một biến toàn cục sau fork(), con không tự động nhìn thấy thay đổi đó; nếu con ghi biến của nó, cha cũng không nhìn thấy thay đổi. CoW là cơ chế giúp hiện thực sự độc lập này mà không cần sao chép mọi trang dữ liệu ngay tại thời điểm fork().

Thứ tự chạy của cha và con không được bảo đảm chỉ bởi fork(). Bộ lập lịch có thể cho cha chạy trước, con chạy trước hoặc luân phiên. Nếu cần thứ tự cụ thể, chương trình phải dùng wait(), waitpid(), pipe, signal hoặc cơ chế đồng bộ phù hợp.

## 3. Cách hiểu sai phổ biến: fork() sao chép toàn bộ RAM ngay lập tức

Có thể hình dung đơn giản rằng fork() tạo một bản sao đầy đủ của tiến trình cha. Tuy nhiên, nếu hiểu điều đó là hệ điều hành lập tức sao chép từng byte trong heap, stack và mọi vùng dữ liệu sang vùng RAM mới thì không đúng với cách triển khai CoW phổ biến.

Thay vào đó, hệ điều hành thường:

1. Tạo cấu trúc quản lý tiến trình con.
2. Tạo không gian địa chỉ và các bảng trang riêng cho con.
3. Sao chép hoặc thiết lập các mục ánh xạ trang cần thiết.
4. Cho cha và con cùng tham chiếu các trang vật lý hiện có ở những vùng có thể chia sẻ theo CoW.
5. Đánh dấu các ánh xạ riêng tư có thể ghi theo cách khiến thao tác ghi tiếp theo phát sinh page fault.
6. Chỉ sao chép nội dung trang khi một bên thực sự ghi và trang vẫn đang được chia sẻ.

Như vậy, CoW trì hoãn việc sao chép **nội dung trang dữ liệu**. Nó không có nghĩa fork() hoàn toàn miễn phí hoặc không tạo bất kỳ cấu trúc nào mới. Bảng trang, thông tin tiến trình, trạng thái kernel và các cấu trúc quản lý khác vẫn cần được thiết lập.

## 4. Trang vật lý được chia sẻ sau fork()

Giả sử tiến trình cha có ba trang dữ liệu ảo:

~~~text
Không gian địa chỉ của tiến trình cha
Virtual page       Physical page
+-----------+      +-------------+
|    V0     | ---->|     P0      |
+-----------+      +-------------+
|    V1     | ---->|     P1      |
+-----------+      +-------------+
|    V2     | ---->|     P2      |
+-----------+      +-------------+
~~~

Sau fork(), tiến trình con có không gian địa chỉ riêng. Các ánh xạ tương ứng ban đầu có thể cùng trỏ đến những trang vật lý đó:

~~~text
Tiến trình cha                 Tiến trình con
Virtual -> Physical            Virtual -> Physical
V0 ---------> P0               V0 ---------> P0
V1 ---------> P1               V1 ---------> P1
V2 ---------> P2               V2 ---------> P2

P0, P1, P2 đang được hai tiến trình cùng tham chiếu.
Các trang riêng tư có thể ghi được quản lý theo CoW.
~~~

Hai tiến trình có địa chỉ ảo giống nhau không có nghĩa chúng có cùng không gian địa chỉ. Mỗi tiến trình có bảng trang riêng; hai bảng trang chỉ đang ánh xạ các địa chỉ ảo tương ứng tới cùng trang vật lý.

Đối với trang mã chỉ đọc, chia sẻ trang vật lý là điều bình thường và không cần sao chép khi thực thi. Đối với vùng dữ liệu riêng tư có quyền ghi, hệ điều hành có thể dùng CoW để bảo đảm thay đổi của một tiến trình không ảnh hưởng tiến trình còn lại.

## 5. Bảng trang và quyền ghi trong cơ chế CoW

CPU dịch địa chỉ ảo qua TLB và bảng trang. Một mục bảng trang (page-table entry, PTE) mô tả trang ảo ánh xạ tới frame vật lý nào cùng các quyền như đọc, ghi và thực thi.

Khi cha và con cùng tham chiếu một trang riêng tư có thể ghi, hệ điều hành thường thiết lập ánh xạ theo cách không cho phép ghi trực tiếp vào trang đang chia sẻ. Tùy kiến trúc và hệ điều hành, trạng thái CoW có thể được biểu diễn qua quyền PTE và metadata quản lý trang.

Nếu một tiến trình thử ghi, CPU phát sinh page fault do vi phạm quyền ghi. Kernel kiểm tra nguyên nhân. Nếu đó là lỗi ghi vào trang CoW hợp lệ, kernel xử lý bằng cách cấp trang mới hoặc tối ưu nếu trang đã chỉ còn một người tham chiếu.

Điểm quan trọng: page fault không luôn là lỗi chương trình. Page fault là cơ chế phần cứng thông báo cho kernel rằng cần xử lý một truy cập bộ nhớ; nó có thể là một phần bình thường của demand paging hoặc CoW.

## 6. Điều gì xảy ra khi một bên ghi vào trang CoW?

Giả sử cha và con cùng tham chiếu trang P1. Tiến trình con ghi vào một biến nằm trong trang đó.

Quy trình khái quát:

1. Lệnh ghi của con truy cập địa chỉ ảo nằm trong P1.
2. PTE hiện tại không cho phép ghi trực tiếp vì trang đang được chia sẻ theo CoW.
3. CPU phát sinh page fault và chuyển quyền điều khiển vào kernel.
4. Kernel xác minh đây là một ghi hợp lệ vào vùng nhớ riêng tư CoW.
5. Kernel cấp một frame vật lý mới.
6. Kernel sao chép nội dung trang cũ sang frame mới.
7. Kernel cập nhật PTE của tiến trình con để trỏ tới frame mới và cho phép ghi.
8. Tham chiếu của con tới trang cũ được giảm; cha vẫn trỏ tới trang cũ.
9. Kernel xử lý các yêu cầu nhất quán TLB cần thiết rồi tiếp tục lệnh ghi.

~~~mermaid
flowchart TD
    A["Cha và con cùng ánh xạ trang P1"]
    B["Con thực hiện lệnh ghi"]
    C["Page fault do trang CoW chưa cho ghi"]
    D["Kernel kiểm tra ánh xạ riêng tư"]
    E["Cấp frame mới và sao chép nội dung P1"]
    F["Cập nhật PTE của con sang P1-copy"]
    G["Con ghi vào bản riêng"]
    H["Cha tiếp tục dùng P1 cũ"]
    A --> B --> C --> D --> E --> F --> G
    F --> H
~~~

Sau thao tác này:

~~~text
Tiến trình cha                 Tiến trình con
V1 ---------> P1               V1 ---------> P1-copy

P1       : dữ liệu cũ           P1-copy : bản sao được sửa
~~~

Cha và con nhìn thấy các giá trị riêng của mình. Trang vật lý cũ vẫn được giữ cho đến khi không còn mapping hoặc tham chiếu nào cần nó.

## 7. Nếu chỉ còn một tiến trình tham chiếu trang thì sao?

Không phải mọi page fault ghi CoW đều cần sao chép dữ liệu. Trong khoảng thời gian sau fork(), một tiến trình có thể kết thúc hoặc bỏ mapping, khiến trang chỉ còn một tham chiếu thích hợp.

Nếu kernel xác định trang không còn được chia sẻ với một mapping cần bảo toàn, nó có thể chỉ cập nhật quyền ghi và tiếp tục mà không copy toàn bộ nội dung trang. Đây là một tối ưu quan trọng.

Quyết định cụ thể phụ thuộc metadata quản lý trang, loại mapping và quy tắc của kernel. Không nên giả định mọi page fault CoW luôn tạo một frame mới.

## 8. Độ hạt sao chép: thường là một trang, không phải một byte

CoW bộ nhớ ảo thường hoạt động ở đơn vị trang (page). Kích thước trang phổ biến có thể là 4 KiB trên nhiều cấu hình, nhưng hệ thống có thể hỗ trợ kích thước khác, kể cả huge pages.

Giả sử một trang 4 KiB chứa nhiều biến. Nếu tiến trình chỉ thay đổi một byte trong trang đang chia sẻ, kernel thường phải tách quyền sở hữu ở mức cả trang: cấp một trang mới rồi sao chép nội dung trang cũ trước khi thực hiện ghi.

Vì vậy:

- Ghi một byte có thể gây chi phí copy cả trang.
- Nhiều lần ghi vào cùng trang sau lần tách đầu tiên thường không cần copy lại cho cùng mapping.
- Ghi vào nhiều trang khác nhau có thể tạo nhiều page fault và nhiều lần copy.
- Một vùng dữ liệu lớn nhưng chỉ đọc sau fork() có thể tiếp tục được chia sẻ.

Điều này giải thích tại sao workload chỉ đọc sau fork() thường tận dụng CoW tốt, còn workload ghi rải rác trên phần lớn bộ nhớ có thể nhanh chóng phát sinh nhiều bản sao.

## 9. Cha ghi trước hay con ghi trước đều tuân theo nguyên tắc giống nhau

CoW không dành riêng cho tiến trình con. Sau fork(), cả cha và con đều có thể là bên đầu tiên ghi vào một trang đang được chia sẻ.

Ví dụ:

- Nếu con ghi trước, kernel tạo bản riêng cho con; cha giữ trang cũ.
- Nếu cha ghi trước, kernel tạo bản riêng cho cha; con giữ trang cũ.
- Nếu cả hai lần lượt ghi cùng trang, mỗi bên có thể nhận một bản vật lý riêng.

Ngữ nghĩa mà ứng dụng quan sát là hai không gian bộ nhớ riêng. Thứ tự xảy ra page fault chỉ quyết định trang vật lý nào tiếp tục được dùng chung và bên nào nhận bản sao ở thời điểm đó.

## 10. Ví dụ C: thay đổi biến ở cha và con

Chương trình sau minh họa biến thông thường có giá trị riêng ở mỗi tiến trình sau fork(). Lời gọi fflush trước fork() tránh để dữ liệu còn nằm trong buffer stdout bị nhân đôi khi cả hai tiến trình tiếp tục.

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>

int main(void) {
    int value = 10;

    if (fflush(stdout) == EOF) {
        perror("fflush");
        return 1;
    }

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 20;
        printf("child: value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    value = 30;
    printf("parent: value = %d\n", value);
    return 0;
}
~~~

Kết quả có dạng:

~~~text
child: value = 20
parent: value = 30
~~~

Tiến trình con thay biến thành 20. Tiến trình cha vẫn có bản giá trị riêng và sau đó đặt thành 30. waitpid() khiến cha chờ con kết thúc trước khi in, nên thứ tự hai dòng trong ví dụ được xác định.

Ví dụ minh họa ngữ nghĩa bộ nhớ riêng. Nó không chứng minh toàn bộ biến nằm trên một trang vật lý riêng ngay từ đầu; chính hệ điều hành quyết định ánh xạ và chỉ tách trang khi cần.

## 11. Vì sao fork() thường đi cùng exec()?

Một mẫu sử dụng phổ biến trong shell là:

1. Shell gọi fork() để tạo tiến trình con.
2. Con gọi execve() hoặc một hàm exec* để nạp chương trình mới.
3. Cha tiếp tục quản lý shell và thường gọi waitpid() nếu cần chờ lệnh hoàn tất.

exec() thay thế ảnh bộ nhớ của tiến trình hiện tại bằng chương trình mới: các mapping cũ của tiến trình bị thay thế theo quy tắc exec, stack, heap và vùng mã mới được thiết lập. PID của tiến trình vẫn giữ nguyên.

~~~mermaid
sequenceDiagram
    participant S as Shell (cha)
    participant C as Tiến trình con
    participant K as Kernel

    S->>K: fork()
    K-->>S: PID của con
    K-->>C: Con bắt đầu sau fork()
    C->>K: execve(program, argv, envp)
    K->>K: Thay ảnh bộ nhớ của con
    K-->>C: Bắt đầu chương trình mới
    S->>K: waitpid() (nếu cần chờ)
    C-->>K: exit()
    K-->>S: Trạng thái kết thúc của con
~~~

CoW làm mẫu fork-then-exec hiệu quả hơn: nếu con không sửa các trang dữ liệu được kế thừa trước khi exec, phần lớn nội dung bộ nhớ cũ không cần sao chép. Khi exec thành công, các mapping cũ được thay thế. Dù vậy, fork vẫn có chi phí tạo tiến trình và thiết lập bảng trang.

## 12. CoW không có nghĩa fork() sao chép mọi loại trạng thái theo cùng một cách

fork() tạo một tiến trình con với ngữ nghĩa được quy định cho từng loại tài nguyên. Không phải mọi thứ đều là trang bộ nhớ riêng được xử lý giống heap.

Một số ví dụ:

- **Không gian địa chỉ:** cha và con có mapping riêng theo ngữ nghĩa tiến trình; trang riêng tư có thể dùng CoW.
- **PID:** con có PID khác.
- **File descriptor:** bảng descriptor của con được tạo từ trạng thái của cha, nhưng descriptor tương ứng thường tham chiếu cùng open file description.
- **Current working directory:** trạng thái thư mục làm việc được kế thừa theo quy tắc hệ điều hành.
- **Signal disposition và trạng thái khác:** được kế thừa hoặc điều chỉnh theo quy tắc fork của nền tảng.
- **Luồng:** trong mô hình POSIX, chỉ luồng gọi fork() tồn tại trong tiến trình con.

Vì vậy, không nên diễn đạt rằng fork() chỉ chia sẻ RAM hoặc rằng mọi tài nguyên đều được copy-on-write. CoW chủ yếu nói về cách quản lý các trang bộ nhớ riêng tư.

## 13. File descriptor: bảng được nhân bản nhưng open file description có thể được chia sẻ

Đây là điểm quan trọng khi hiểu ngữ nghĩa fork().

Sau fork(), tiến trình con có các descriptor tương ứng với descriptor của cha. Tuy nhiên, hai descriptor có thể cùng tham chiếu một **open file description** trong kernel. Trạng thái như file offset và một số file status flags được chia sẻ qua open file description.

Ví dụ, nếu cha và con cùng đọc từ một file descriptor kế thừa, thao tác đọc của một bên có thể làm thay đổi file offset mà bên kia sẽ quan sát. Điều này khác với biến C thông thường trong heap hoặc stack, vốn được bảo vệ bằng ngữ nghĩa không gian địa chỉ riêng và CoW.

Nếu cần hai tiến trình đọc độc lập, chương trình có thể mở file riêng cho từng tiến trình hoặc dùng API đọc theo offset tường minh như pread() khi phù hợp.

## 14. mmap(), MAP_PRIVATE và MAP_SHARED

CoW không chỉ xuất hiện khi fork(). Ánh xạ tệp vào bộ nhớ qua mmap() cũng có thể dùng cơ chế tương tự.

- **MAP_PRIVATE:** thay đổi trong mapping là riêng tư đối với tiến trình; ghi vào trang có thể kích hoạt CoW và thay đổi không được các mapping khác nhìn thấy. Trên Linux, thay đổi qua mapping này không được ghi ngược vào tệp gốc; POSIX không quy định chắc chắn việc thay đổi có được truyền tới tệp nền hay không.
- **MAP_SHARED:** các tiến trình cùng ánh xạ vùng chia sẻ có thể quan sát thay đổi theo quy tắc đồng bộ của mapping. Đây là cách dùng bộ nhớ ánh xạ để chia sẻ dữ liệu, không phải CoW riêng tư.

Nếu tiến trình có một vùng MAP_PRIVATE rồi fork(), các mapping riêng tư đó tiếp tục tuân theo ngữ nghĩa riêng tư. Vùng MAP_SHARED vẫn là vùng chia sẻ; ghi vào đó có thể được tiến trình khác nhìn thấy.

Không nên dùng MAP_PRIVATE như cơ chế đồng bộ giữa các tiến trình. Nếu cần chia sẻ trạng thái, hãy chọn MAP_SHARED và thiết kế primitive đồng bộ phù hợp như process-shared mutex hoặc cơ chế atomic mà nền tảng bảo đảm hoạt động liên tiến trình.

## 15. COW và shared memory khác nhau thế nào?

Hai khái niệm có thể cùng dùng trang vật lý chung ban đầu, nhưng mục đích và ngữ nghĩa khác nhau.

| Đặc điểm | Copy-on-write | Shared memory |
|---|---|---|
| Mục tiêu | Duy trì nội dung riêng khi một bên ghi | Cho nhiều bên cùng truy cập vùng dữ liệu |
| Khi đọc | Có thể cùng đọc một trang vật lý | Các bên cùng đọc vùng chia sẻ |
| Khi ghi | Trang riêng tư có thể được tách và sao chép | Ghi thay đổi vùng dùng chung |
| Khả năng quan sát | Bên kia không thấy thay đổi riêng tư | Bên kia có thể thấy thay đổi |
| Đồng bộ | Không cần đồng bộ chỉ để tách bản riêng, nhưng vẫn cần cho tài nguyên khác | Cần đồng bộ khi truy cập đồng thời và có phụ thuộc |

CoW tối ưu việc tạo bản riêng từ dữ liệu ban đầu. Shared memory tối ưu việc trao đổi dữ liệu qua cùng một vùng nhớ. Chọn sai mô hình có thể dẫn đến lỗi logic: ứng dụng mong chia sẻ trạng thái nhưng lại dùng mapping riêng tư, hoặc mong dữ liệu độc lập nhưng lại dùng vùng shared.

## 16. fork() trong chương trình đa luồng

Trong tiến trình đa luồng, fork() có một giới hạn quan trọng theo POSIX: tiến trình con chỉ chứa luồng đã gọi fork(). Các luồng khác không tồn tại trong con, nhưng trạng thái bộ nhớ có thể chứa mutex hoặc cấu trúc đồng bộ đang ở trạng thái dở dang tại thời điểm fork.

Ví dụ, một luồng khác đang giữ mutex của allocator. Sau fork(), luồng giữ mutex không tồn tại trong con, nhưng mutex có thể vẫn mang trạng thái locked. Nếu con gọi malloc() trước exec(), nó có thể bị deadlock.

Vì vậy, trong tiến trình đa luồng, POSIX giới hạn các thao tác an toàn trong child sau fork() cho đến khi exec thành công: về nguyên tắc chỉ nên gọi các hàm async-signal-safe rồi nhanh chóng exec hoặc _exit. Không nên gọi tùy tiện malloc(), printf(), logging hoặc các hàm thư viện có thể dùng lock nội bộ.

Nếu mục tiêu là tạo tiến trình mới để chạy chương trình khác, posix_spawn() thường là lựa chọn thuận tiện hơn vì API này gộp thao tác tạo và nạp chương trình, đồng thời implementation có thể tối ưu theo nền tảng.

## 17. vfork() và vì sao cần thận trọng

Một số hệ thống cung cấp vfork() như một biến thể tạo tiến trình phục vụ trường hợp con sẽ gọi exec() hoặc _exit() ngay sau đó. Trong khoảng thời gian trước khi con kết thúc hoặc exec, cha có thể bị tạm dừng và con dùng chung không gian địa chỉ với cha theo hợp đồng đặc thù của vfork().

Do ngữ nghĩa này rất hạn chế, con không được tùy ý sửa dữ liệu của cha, trả về khỏi hàm chứa lời gọi vfork() hoặc gọi các thao tác không được phép. Dùng sai có thể gây hành vi không xác định theo đặc tả liên quan.

Không nên xem vfork() là cách tổng quát để tạo tiến trình nhanh hơn. Hãy dùng fork() hoặc posix_spawn() theo yêu cầu và tài liệu của nền tảng.

## 18. Chi phí của fork() dù có CoW

CoW giảm lượng dữ liệu phải sao chép ngay lúc fork(), nhưng thao tác vẫn có chi phí:

- Tạo cấu trúc quản lý tiến trình và trạng thái kernel.
- Tạo hoặc nhân bản các cấu trúc bảng trang.
- Duyệt và thiết lập mapping cho không gian địa chỉ.
- Cập nhật quyền PTE để quản lý CoW.
- Quản lý bộ đếm tham chiếu của trang.
- Đồng bộ TLB hoặc cấu trúc liên quan khi cần.
- Tạo bản sao trang khi có ghi.
- Quản lý tài nguyên file descriptor và trạng thái tiến trình.

Với tiến trình có không gian địa chỉ rất lớn hoặc nhiều mapping, chi phí tạo và duyệt bảng trang vẫn có thể đáng kể dù gần như không có trang dữ liệu nào bị copy. Chi phí cụ thể phụ thuộc kernel, kiến trúc, số mapping, số trang và workload.

## 19. Khi nào CoW tiết kiệm bộ nhớ và khi nào không?

CoW có lợi khi nhiều bên đọc cùng dữ liệu và chỉ một phần nhỏ dữ liệu bị sửa. Ví dụ:

- Một tiến trình cha tạo nhiều worker; worker đọc phần lớn dữ liệu khởi tạo chung.
- Một chương trình phân tích có dữ liệu lớn, sau fork() các tiến trình con chỉ đọc.
- Một tiến trình con gọi exec() sớm, thay thế không gian địa chỉ cũ trước khi ghi nhiều.
- Một snapshot bộ nhớ giữ trạng thái ban đầu trong khi một bên tiếp tục cập nhật.

CoW kém lợi khi hầu hết trang được ghi bởi nhiều tiến trình. Khi đó, các trang dần được sao chép, bộ nhớ dùng thực tế có thể tiến gần mức của nhiều bản riêng, cộng thêm chi phí page fault và copy.

Ví dụ, nếu cha và con cùng ghi vào 90% số trang kế thừa, hệ thống có thể phải tạo nhiều bản sao. CoW đã trì hoãn chi phí chứ không loại bỏ chi phí cần thiết để duy trì hai bản dữ liệu độc lập.

## 20. Page fault CoW và hiệu năng

Một page fault CoW thường cần kernel xử lý trước khi lệnh ghi được tiếp tục. Nếu trang đang ở RAM, đây thường là một minor fault: không cần đọc nội dung trang từ thiết bị lưu trữ, nhưng vẫn có chi phí chuyển vào kernel, cấp phát hoặc cập nhật mapping và có thể copy một trang.

Chi phí có thể tăng do:

- Nhiều trang bị ghi lần đầu sau fork().
- Copy page phải tranh chấp băng thông bộ nhớ.
- Áp lực bộ nhớ khiến cấp phát trang khó khăn.
- Nhiều tiến trình cùng làm phát sinh fault trong một thời gian ngắn.
- Cấu trúc huge page cần được xử lý hoặc tách theo chính sách kernel.
- Cập nhật mapping và TLB có chi phí trên hệ thống nhiều lõi.

Không phải mọi page fault đều là CoW fault. Demand paging, truy cập vùng chưa nạp, lỗi quyền hoặc truy cập địa chỉ không hợp lệ có nguyên nhân và cách xử lý khác nhau.

## 21. Huge pages, NUMA và các chi tiết triển khai

Khi hệ thống dùng huge pages hoặc Transparent Huge Pages (THP), đơn vị ánh xạ có thể lớn hơn trang cơ sở. Nếu một vùng huge page bị ghi theo CoW, kernel có thể cần sao chép cả huge page hoặc tách nó thành các trang nhỏ hơn tùy kiến trúc, cấu hình và tình huống.

Trong hệ thống NUMA, trang mới được cấp phát có thể nằm ở node bộ nhớ khác với nơi tiến trình chạy. Điều đó ảnh hưởng locality và băng thông truy cập. Vì thế, một ứng dụng tạo nhiều tiến trình rồi ghi rải rác trên vùng nhớ lớn có thể chịu cả chi phí CoW lẫn chi phí truy cập NUMA.

Đây là chi tiết triển khai, không phải bảo đảm của API fork(). Khi tối ưu, cần đo trên kernel, phần cứng và workload thực tế.

## 22. COW và overcommit bộ nhớ

Một số hệ điều hành cho phép cấp phát không gian địa chỉ ảo lớn hơn lượng RAM vật lý đang có, dựa trên giả định không phải mọi trang đều được sử dụng cùng lúc. fork() với CoW có thể làm việc này hiệu quả hơn vì nhiều trang chỉ được chia sẻ thay vì sao chép ngay.

Nhưng nếu cha và nhiều con cùng ghi vào phần lớn các trang, nhu cầu RAM thực tế có thể tăng nhanh. Hệ thống có thể gặp áp lực bộ nhớ, reclaim, swap hoặc không cấp phát được trang mới. Trên Linux, hành vi overcommit phụ thuộc cấu hình và chính sách kernel; không nên suy ra rằng fork() thành công đồng nghĩa mọi trang CoW trong tương lai chắc chắn có đủ RAM để tách.

Ứng dụng cần xử lý lỗi tài nguyên, giới hạn số tiến trình và kiểm soát mức ghi trên dữ liệu được kế thừa.

## 23. Phân biệt CoW bộ nhớ với reflink của hệ thống tệp

CoW là một ý tưởng rộng: chia sẻ dữ liệu ban đầu và tạo bản riêng khi có thay đổi. Trong bộ nhớ ảo, đơn vị thường là trang và kernel cập nhật page table sau page fault.

Một số hệ thống tệp hỗ trợ reflink hoặc copy-on-write clone. Khi sao chép tệp bằng reflink, hai tệp có thể chia sẻ các extent dữ liệu trên thiết bị lưu trữ; khi một tệp được sửa, filesystem tạo extent riêng cho vùng thay đổi theo cơ chế của nó.

Hai cơ chế cùng ý tưởng nhưng khác tầng:

- CoW bộ nhớ ảo làm việc với page, PTE, frame vật lý và page fault.
- CoW/reflink của filesystem làm việc với block/extent, metadata và thao tác I/O.
- Cả hai đều cần quản lý tham chiếu và xử lý ghi để bảo toàn nội dung riêng.
- Chi phí và độ hạt sao chép khác nhau.

Không nên nhầm reflink với hard link. Hard link là một tên thư mục khác trỏ tới cùng inode; reflink tạo một tệp riêng có thể chia sẻ extent dữ liệu ban đầu.

## 24. Cách quan sát CoW trên Linux

Có thể dùng một số công cụ để quan sát tác động của fork() và bộ nhớ:

| Công cụ | Mục đích |
|---|---|
| ps -o pid,ppid,rss,vsz,stat,comm | Xem PID, quan hệ cha-con và một số số liệu bộ nhớ |
| /proc/PID/smaps | Xem mapping, RSS, PSS và thông tin trang theo từng vùng |
| /proc/PID/status | Xem VmSize, VmRSS và thông tin tiến trình |
| time hoặc perf stat | Đo thời gian và một số bộ đếm hiệu năng |
| strace -f | Quan sát fork/clone, execve, wait và các system call liên quan |

RSS của cha và con có thể cùng tính phần trang vật lý đang được chia sẻ, nên cộng RSS của hai tiến trình có thể đếm trùng. PSS phân bổ phần trang chia sẻ theo tỷ lệ tham chiếu, hữu ích hơn khi ước lượng phần bộ nhớ thực sự quy cho mỗi tiến trình.

Các số liệu trong /proc và perf phụ thuộc kernel, quyền truy cập và cấu hình. Chúng hỗ trợ quan sát, không phải giao diện để ứng dụng dựa vào nhằm suy luận chính xác mọi mapping nội bộ.

## 25. Thí nghiệm: so sánh đọc và ghi sau fork()

Có thể thiết kế thí nghiệm để thấy CoW:

1. Cấp phát một vùng nhớ lớn và ghi dữ liệu để các trang thực sự được chạm tới.
2. Gọi fork().
3. Ở thí nghiệm A, cha và con chỉ đọc vùng dữ liệu.
4. Ở thí nghiệm B, con ghi vào mọi trang trong vùng dữ liệu.
5. Ở thí nghiệm C, cả cha và con ghi vào các trang tương ứng.
6. Đo thời gian, page fault và PSS/RSS trước và sau từng pha.

Dự đoán:

- Thí nghiệm A có thể tiếp tục chia sẻ phần lớn trang vật lý.
- Thí nghiệm B tạo bản riêng cho các trang con ghi.
- Thí nghiệm C có thể tạo bản riêng ở cả hai phía cho những trang bị cả hai cùng ghi.
- Chi phí phụ thuộc kích thước trang, số trang được chạm tới, bộ nhớ sẵn có và chính sách kernel.

Khi đo, cần loại bỏ nhiễu do page cache, swap, compiler optimization và các tiến trình khác. Nên lặp lại nhiều lần, giữ nguyên cấu hình và so sánh cùng workload.

## 26. Lỗi thường gặp khi dùng fork() và CoW

- **Cho rằng fork() sao chép ngay toàn bộ heap:** nội dung trang riêng tư thường được chia sẻ ban đầu theo CoW.
- **Cho rằng fork() không tốn chi phí:** bảng trang và cấu trúc tiến trình vẫn cần thiết lập.
- **Cho rằng cha và con chia sẻ biến thông thường:** chúng có không gian địa chỉ riêng; thay đổi riêng tư không tự truyền sang bên kia.
- **Cho rằng page fault luôn là lỗi nghiêm trọng:** CoW fault có thể là hoạt động bình thường.
- **Cho rằng mọi lần ghi CoW đều copy:** nếu trang chỉ còn một tham chiếu phù hợp, kernel có thể chỉ đổi quyền.
- **Nhầm CoW với shared memory:** CoW tạo bản riêng khi ghi; shared memory cho phép các bên quan sát cùng trạng thái.
- **Nhầm file descriptor với nội dung bộ nhớ:** descriptor được nhân bản nhưng có thể cùng tham chiếu open file description và chia sẻ file offset.
- **Gọi hàm thư viện tùy ý trong child của fork() đa luồng:** lock nội bộ có thể bị giữ bởi luồng không tồn tại trong child.
- **Cho rằng exec() tạo PID mới:** exec thay ảnh chương trình trong cùng tiến trình.
- **Cho rằng vfork() tương đương fork():** vfork có ràng buộc rất chặt về hành vi của child.
- **Bỏ qua áp lực RAM:** nhiều tiến trình cùng ghi có thể làm CoW tạo nhiều bản sao và tăng bộ nhớ thực tế.

## 27. Quy trình lựa chọn và sử dụng cơ chế tạo tiến trình

Khi chương trình cần tạo tiến trình, hãy xác định:

1. Cần một bản sao trạng thái để tiếp tục xử lý hay chỉ cần chạy một chương trình mới?
2. Tiến trình cha có nhiều luồng hay không?
3. Con có cần đọc dữ liệu khởi tạo lớn từ cha không?
4. Con có ghi nhiều vào vùng nhớ được kế thừa không?
5. Các file descriptor kế thừa có thể cùng dùng open file description không?
6. Có cần chia sẻ dữ liệu qua MAP_SHARED hoặc IPC không?
7. Có thể dùng posix_spawn() để đơn giản hóa fork-then-exec không?
8. Có giới hạn số tiến trình và bộ nhớ để tránh áp lực CoW không?
9. Có cần waitpid() để thu hồi trạng thái tiến trình con không?
10. Đã đo page fault, PSS, thời gian tạo tiến trình và chi phí ghi sau fork() chưa?

Dùng fork() khi ngữ nghĩa tạo tiến trình con từ trạng thái hiện tại phù hợp. Dùng exec() khi cần thay ảnh chương trình. Dùng shared memory hoặc IPC khi cần trao đổi dữ liệu có chủ đích. Dùng posix_spawn() khi mục tiêu chính là khởi chạy chương trình khác và API này đáp ứng yêu cầu.

## 28. Ghi nhớ

- fork() tạo tiến trình con với PID và không gian địa chỉ riêng theo ngữ nghĩa tiến trình.
- CoW cho phép cha và con ban đầu cùng tham chiếu các trang vật lý của vùng nhớ riêng tư.
- Bảng trang của mỗi tiến trình vẫn riêng; địa chỉ ảo giống nhau không có nghĩa là chung một không gian địa chỉ.
- Ghi vào trang CoW gây page fault để kernel tách trang khi cần.
- Việc sao chép thường diễn ra theo đơn vị trang, không phải byte.
- Nếu trang chỉ còn một tham chiếu phù hợp, kernel có thể tránh copy và chỉ khôi phục quyền ghi.
- CoW trì hoãn chi phí sao chép dữ liệu, không loại bỏ chi phí tạo tiến trình và bảng trang.
- fork() thường đi cùng exec(); exec thay ảnh bộ nhớ nhưng giữ PID của tiến trình.
- File descriptor của cha và con có thể cùng tham chiếu open file description, vì vậy file offset có thể được chia sẻ.
- MAP_PRIVATE có ngữ nghĩa riêng tư và có thể dùng CoW; MAP_SHARED dùng để chia sẻ thay đổi.
- Sau fork() trong tiến trình đa luồng, child chỉ có luồng gọi fork(); cần tuân thủ giới hạn async-signal-safe cho đến exec hoặc _exit.
- CoW có lợi với dữ liệu đọc nhiều, ghi ít; workload ghi rộng có thể phát sinh nhiều bản sao.
- RSS có thể đếm trùng trang chia sẻ; PSS giúp phân bổ phần bộ nhớ dùng chung.
- CoW bộ nhớ ảo và reflink filesystem cùng ý tưởng nhưng khác tầng, đơn vị dữ liệu và cơ chế triển khai.

