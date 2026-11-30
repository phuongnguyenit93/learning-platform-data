# Vòng đời tiến trình và các trạng thái chạy, sẵn sàng, chờ

## Tiến trình là gì?

Khi người dùng mở trình duyệt, chạy một lệnh trong terminal hoặc khởi động một dịch vụ nền, hệ điều hành tạo và quản lý các **tiến trình** (*processes*). Tiến trình là một chương trình đang thực thi cùng với trạng thái và các tài nguyên mà hệ điều hành cấp cho nó. Một tệp chương trình nằm trên đĩa chỉ là mã và dữ liệu tĩnh; khi được nạp và bắt đầu chạy, nó trở thành một tiến trình có ngữ cảnh thực thi riêng.

Một tiến trình thường có:

- **Không gian địa chỉ ảo:** vùng địa chỉ mà tiến trình sử dụng cho mã lệnh, dữ liệu, heap và stack. Hệ điều hành cùng bộ quản lý bộ nhớ ánh xạ các địa chỉ này đến RAM hoặc các vùng lưu trữ hỗ trợ.
- **Ngữ cảnh CPU:** bộ đếm chương trình (program counter), các thanh ghi và trạng thái xử lý cần thiết để tiếp tục thực thi.
- **Tài nguyên hệ điều hành:** định danh tiến trình (PID), các tệp đang mở, socket, quyền truy cập, thông tin tài khoản, bộ xử lý tín hiệu và các đối tượng kernel liên quan.
- **Quan hệ quản lý:** thông tin về tiến trình cha, tiến trình con, nhóm tiến trình hoặc phiên, tùy hệ điều hành.

Hệ điều hành dùng tiến trình làm đơn vị quản lý và bảo vệ tài nguyên. Mỗi tiến trình có không gian địa chỉ riêng theo mô hình thông thường; một tiến trình không được tùy ý đọc hoặc ghi bộ nhớ của tiến trình khác. Khi cần trao đổi dữ liệu, các tiến trình có thể dùng cơ chế giao tiếp liên tiến trình (*inter-process communication – IPC*) như pipe, shared memory, message queue, socket hoặc tín hiệu.

Trong module COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, vòng đời tiến trình kết nối kiến thức CPU, bộ nhớ, hệ điều hành, I/O và đồng bộ. CPU chỉ thực thi một số luồng tại một thời điểm trên mỗi lõi; bộ lập lịch quyết định tiến trình/luồng nào được chạy; thao tác I/O có thể khiến một tiến trình phải chờ; còn bộ quản lý bộ nhớ duy trì không gian địa chỉ và bảo vệ giữa các tiến trình.

## Phân biệt chương trình, tiến trình và luồng

Ba khái niệm này liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Chương trình (program) | Tập lệnh và dữ liệu được lưu trữ, chưa nhất thiết đang chạy | Tệp thực thi của trình soạn thảo |
| Tiến trình (process) | Một phiên thực thi được hệ điều hành quản lý, có không gian địa chỉ và tài nguyên | Một phiên trình soạn thảo đang mở |
| Luồng (thread) | Đơn vị thực thi được lập lịch trong tiến trình | Luồng giao diện và luồng xử lý nền của ứng dụng |

Một tiến trình có thể có một hoặc nhiều luồng. Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên như tệp mở, nhưng mỗi luồng có stack, thanh ghi và bộ đếm chương trình riêng. Tiến trình cung cấp ranh giới tài nguyên và bảo vệ; luồng cung cấp các luồng thực thi có thể chạy đồng thời hoặc song song.

Ví dụ, một trình duyệt có thể dùng nhiều tiến trình cho các tab hoặc thành phần khác nhau, đồng thời mỗi tiến trình lại có nhiều luồng cho giao diện, mạng, giải mã và kết xuất. Cách tổ chức cụ thể tùy sản phẩm. Dù mô hình nào, hệ điều hành vẫn phải theo dõi trạng thái thực thi và quyết định khi nào một luồng được cấp CPU.

## Mô hình trạng thái tiến trình cơ bản

Một mô hình giáo khoa phổ biến mô tả vòng đời tiến trình bằng năm trạng thái: **New**, **Ready**, **Running**, **Waiting/Blocked** và **Terminated**. Mô hình này giúp hiểu các sự kiện khiến tiến trình bắt đầu chạy, bị tạm dừng, chờ sự kiện hoặc kết thúc.

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Được tạo và nhận vào hệ thống
    Ready --> Running: Được bộ lập lịch dispatch
    Running --> Ready: Bị preempt / hết quantum
    Running --> Waiting: Chờ I/O hoặc sự kiện
    Waiting --> Ready: I/O / sự kiện hoàn tất
    Running --> Terminated: exit hoặc bị kết thúc
    Terminated --> [*]
~~~

Sơ đồ là mô hình khái niệm. Hệ điều hành thực tế có thể có thêm trạng thái tạm dừng, ngủ không thể ngắt, zombie, stopped hoặc các trạng thái nội bộ khác. Ngoài ra, trên CPU đa lõi, nhiều luồng có thể ở trạng thái Running đồng thời, mỗi luồng trên một CPU logic khác nhau.

### 1. New — mới được tạo

New là trạng thái tiến trình vừa được tạo nhưng chưa sẵn sàng thực thi trên CPU. Hệ điều hành đang thiết lập các cấu trúc quản lý cần thiết, chẳng hạn định danh, thông tin bảo vệ, không gian địa chỉ, tài nguyên ban đầu và quan hệ cha-con.

Tạo tiến trình không nhất thiết có nghĩa mọi trang bộ nhớ của chương trình đã được nạp vào RAM ngay lập tức. Nhiều hệ điều hành dùng nạp theo nhu cầu (*demand paging*): trang mã hoặc dữ liệu chỉ được đưa vào bộ nhớ vật lý khi cần truy cập. Vì vậy, việc tạo tiến trình và việc nạp toàn bộ chương trình vào RAM là hai việc khác nhau.

Sau khi được khởi tạo và được hệ thống chấp nhận, tiến trình chuyển sang Ready để chờ được cấp CPU. Một số hệ thống còn có chính sách giới hạn số tiến trình hoặc mức tải, khiến tiến trình chưa được đưa vào tập có thể lập lịch ngay.

### 2. Ready — sẵn sàng chạy

Ready nghĩa là tiến trình có đủ điều kiện tiếp tục thực thi nhưng hiện chưa được cấp CPU. Nó thường đang nằm trong hàng đợi sẵn sàng (*ready queue*) hoặc một cấu trúc dữ liệu tương đương của bộ lập lịch.

Điểm dễ nhầm là **Ready không phải Waiting**. Tiến trình Ready không chờ I/O hoặc một sự kiện bên ngoài; nó chỉ chờ đến lượt được CPU phục vụ. Nếu CPU đang chạy tiến trình khác, tiến trình Ready vẫn có thể được chọn ở lần lập lịch tiếp theo.

Ví dụ, khi người dùng mở nhiều ứng dụng hơn số lõi CPU, các luồng có thể cùng ở trạng thái Ready. Bộ lập lịch luân phiên cấp CPU theo chính sách ưu tiên, thời lượng lát cắt (*time quantum*) hoặc thuật toán phù hợp.

### 3. Running — đang chạy

Running nghĩa là một luồng của tiến trình đang được thực thi trên CPU. Trong mô hình một CPU, tại một thời điểm chỉ có một luồng chạy trên CPU đó. Trên máy đa lõi, nhiều luồng có thể thực sự chạy song song trên các lõi khác nhau.

Khi Running, luồng có thể tiếp tục cho đến khi hoàn thành, tự nhường CPU, cần chờ một sự kiện hoặc bị bộ lập lịch thu hồi CPU. Hệ điều hành thường dùng ngắt đồng hồ, sự kiện phần cứng và điểm vào kernel để lấy lại quyền điều khiển và thực hiện lập lịch.

Một tiến trình nhiều luồng không nhất thiết có một trạng thái Running duy nhất cho toàn bộ tiến trình. Một luồng có thể đang chạy trong khi luồng khác cùng tiến trình đang chờ khóa hoặc chờ I/O. Các mô hình trạng thái tiến trình đơn giản thường dùng một đơn vị thực thi đại diện để giải thích; bộ lập lịch thực tế chủ yếu lập lịch luồng.

### 4. Waiting / Blocked — chờ sự kiện

Waiting (còn gọi là Blocked) nghĩa là tiến trình/luồng chưa thể tiếp tục vì đang chờ một sự kiện hoặc tài nguyên. Nó không thể tiến triển chỉ bằng cách được cấp CPU ngay lúc đó.

Các nguyên nhân thường gặp:

- chờ đọc dữ liệu từ đĩa hoặc thiết bị;
- chờ gói tin đến socket;
- chờ người dùng nhập dữ liệu;
- chờ khóa (*mutex*) hoặc semaphore do luồng khác đang giữ;
- chờ một tiến trình con kết thúc;
- chờ bộ định thời hoặc một sự kiện kernel.

Khi sự kiện xảy ra, hệ điều hành đánh thức tiến trình và đưa nó về Ready. Nó không nhất thiết chuyển thẳng sang Running, vì CPU có thể đang phục vụ một luồng khác.

Ví dụ, một chương trình gọi thao tác đọc tệp đồng bộ. Nếu dữ liệu chưa sẵn sàng, luồng có thể bị block. Khi thiết bị hoàn tất thao tác và kernel nhận được thông báo, luồng được đánh thức, trở lại Ready và tiếp tục khi bộ lập lịch cấp CPU.

### 5. Terminated / Exit — kết thúc

Terminated nghĩa là tiến trình đã kết thúc thực thi, do chạy xong, gọi hàm thoát, gặp lỗi không thể phục hồi hoặc bị hệ thống/người quản trị kết thúc. Hệ điều hành thu hồi phần lớn tài nguyên của tiến trình như không gian địa chỉ, bộ nhớ, tệp và đối tượng kernel liên quan.

Tuy nhiên, một số hệ điều hành giữ lại một bản ghi nhỏ về tiến trình sau khi nó kết thúc để tiến trình cha có thể đọc mã thoát và trạng thái kết thúc. Trên Unix-like, tiến trình con đã kết thúc nhưng chưa được cha thu nhận trạng thái thường được gọi là **zombie**. Zombie không còn thực thi và không chiếm CPU; nó giữ một mục thông tin trong bảng tiến trình cho đến khi cha gọi wait()/waitpid() hoặc hệ thống xử lý theo quy tắc tương ứng.

## Các chuyển trạng thái quan trọng

Vòng đời không phải một đường đi duy nhất. Tiến trình có thể chuyển qua lại giữa Ready, Running và Waiting nhiều lần trước khi kết thúc. Các chuyển trạng thái phản ánh tương tác giữa tiến trình, bộ lập lịch và các sự kiện của hệ thống.

### New → Ready: hệ thống chấp nhận tiến trình

Sau khi hệ điều hành tạo cấu trúc tiến trình và thiết lập ngữ cảnh ban đầu, tiến trình được đưa vào hàng đợi sẵn sàng. Nó đã có thể được chọn để chạy, nhưng chưa nhất thiết được cấp CPU ngay.

### Ready → Running: dispatch

Bộ lập lịch ngắn hạn chọn một luồng Ready và bộ điều phối (*dispatcher*) chuyển CPU sang luồng đó. Hệ điều hành khôi phục thanh ghi và ngữ cảnh cần thiết, chuyển về chế độ thực thi thích hợp và tiếp tục từ vị trí chương trình đã lưu.

Quá trình chọn luồng và chuyển CPU thường được gọi chung là lập lịch và dispatch. Bộ lập lịch quyết định **ai** được chạy; dispatcher thực hiện việc chuyển quyền điều khiển sang luồng đã chọn.

### Running → Ready: preemption hoặc nhường CPU

Một luồng đang chạy có thể trở lại Ready khi:

- hết time quantum trong hệ thống chia sẻ thời gian;
- một luồng có mức ưu tiên cao hơn trở nên sẵn sàng và chính sách cho phép preempt;
- luồng chủ động nhường CPU;
- hệ điều hành cần chuyển CPU sang công việc khác.

Khi bị preempt, luồng không mất tiến độ. Hệ điều hành lưu ngữ cảnh để nó có thể tiếp tục sau này. Luồng chờ trong Ready cho đến khi được dispatch lại.

### Running → Waiting: chờ I/O hoặc sự kiện

Nếu luồng yêu cầu một thao tác chưa thể hoàn thành ngay, chẳng hạn đọc dữ liệu từ thiết bị hoặc chờ khóa, hệ điều hành chuyển luồng sang trạng thái chờ. CPU được giải phóng để chạy luồng khác.

Không phải mọi lời gọi I/O đều làm block. I/O bất đồng bộ, non-blocking socket, polling hoặc hoàn tất qua callback/event loop có thể cho phép luồng tiếp tục làm việc khác thay vì chuyển sang Waiting. Cách hoạt động phụ thuộc API và mô hình I/O.

### Waiting → Ready: sự kiện hoàn tất

Khi dữ liệu đã đến, I/O hoàn tất, khóa được nhả hoặc sự kiện mong đợi xảy ra, kernel đánh thức luồng. Luồng trở lại Ready. Nó chỉ trở thành Running khi được bộ lập lịch chọn.

### Running → Terminated: kết thúc thực thi

Luồng hoặc tiến trình kết thúc bình thường, gọi hàm thoát, trả về từ hàm chính hoặc bị kết thúc do tín hiệu/lỗi. Hệ điều hành thu hồi tài nguyên và ghi nhận trạng thái kết thúc để tiến trình cha hoặc hệ thống quản lý có thể xử lý.

Tiến trình cũng có thể bị yêu cầu kết thúc khi đang ở Ready hoặc Waiting, chẳng hạn người quản trị gửi tín hiệu kết thúc. Sơ đồ cơ bản chỉ vẽ nhánh kết thúc từ Running để dễ theo dõi; khi hủy một tiến trình đang chờ, kernel cũng phải loại nó khỏi cấu trúc chờ liên quan và thu hồi tài nguyên phù hợp.

## Hàng đợi tiến trình và vai trò của bộ lập lịch

Hệ điều hành không chỉ giữ một danh sách tiến trình. Nó tổ chức các tiến trình/luồng theo trạng thái và sự kiện cần chờ. Các cấu trúc thường gặp gồm:

- **Job queue:** tập các công việc/tiến trình được hệ thống theo dõi, bao gồm các tiến trình chưa chạy hoặc chưa được nhận vào bộ lập lịch tùy mô hình.
- **Ready queue:** các luồng đủ điều kiện chạy và đang chờ CPU.
- **Waiting/device queues:** các luồng chờ một thiết bị, I/O, khóa hoặc sự kiện cụ thể.

~~~mermaid
flowchart TD
    NEW["Tiến trình mới"] --> ADMIT["Hệ thống chấp nhận"]
    ADMIT --> READY["Ready queue"]
    READY --> SCHED["CPU scheduler"]
    SCHED --> RUN["CPU: Running"]
    RUN -->|Preempt / yield| READY
    RUN -->|I/O hoặc chờ sự kiện| WAIT["Waiting queue"]
    WAIT -->|Sự kiện hoàn tất / wakeup| READY
    RUN -->|Exit| DONE["Terminated"]
~~~

Một tiến trình chờ đọc đĩa có thể nằm trong hàng đợi chờ của thiết bị lưu trữ; tiến trình chờ dữ liệu mạng có thể được đánh thức khi socket trở nên sẵn sàng; tiến trình chờ khóa được đánh thức khi khóa được giải phóng. Trong hệ điều hành hiện đại, các hàng đợi có thể được triển khai bằng danh sách, cây, heap, cấu trúc theo CPU hoặc các cấu trúc tối ưu khác; tên “queue” mô tả vai trò logic chứ không bắt buộc dùng một hàng đợi FIFO đơn giản.

### Ba cấp bộ lập lịch thường gặp

Trong mô hình hệ điều hành truyền thống, có thể phân biệt ba loại bộ lập lịch:

1. **Long-term scheduler (bộ lập lịch dài hạn):** quyết định công việc nào được đưa vào hệ thống để thực thi. Nó ảnh hưởng mức độ đa chương trình (*degree of multiprogramming*), tức số tiến trình được giữ trong hệ thống ở trạng thái có thể cạnh tranh tài nguyên.
2. **Short-term scheduler (bộ lập lịch ngắn hạn/CPU scheduler):** chọn luồng Ready tiếp theo để cấp CPU. Nó được gọi thường xuyên, nên phải hoạt động nhanh.
3. **Medium-term scheduler (bộ lập lịch trung hạn):** có thể tạm đưa tiến trình ra khỏi bộ nhớ chính hoặc tạm dừng nó, rồi đưa trở lại sau. Kỹ thuật này thường được mô tả là swapping hoặc suspended-state management trong các mô hình hệ thống phù hợp.

Không phải hệ điều hành nào cũng có một thành phần tách biệt tương ứng với cả ba loại. Đây là cách phân loại chức năng để hiểu các quyết định quản lý tải, CPU và bộ nhớ.

### Preemptive và non-preemptive scheduling

- **Preemptive scheduling:** hệ điều hành có thể thu hồi CPU từ luồng đang chạy, ví dụ khi hết time quantum hoặc khi luồng ưu tiên cao hơn sẵn sàng. Cách này giúp chia sẻ CPU và tăng khả năng phản hồi, nhưng cần xử lý đồng bộ và chi phí chuyển ngữ cảnh.
- **Non-preemptive scheduling:** luồng tiếp tục giữ CPU cho đến khi tự kết thúc, block hoặc nhường CPU. Cách này đơn giản hơn nhưng một tác vụ dài có thể làm các tác vụ khác phải chờ lâu.

Các thuật toán phổ biến gồm First-Come, First-Served (FCFS), Shortest Job First (SJF), Round Robin, Priority Scheduling và các biến thể đa cấp. Mỗi thuật toán có trade-off về thời gian chờ, thời gian phản hồi, công bằng và thông lượng. Hệ điều hành hiện đại thường dùng chính sách phức tạp hơn, có điều chỉnh theo mức ưu tiên và hành vi tương tác.

## Context switch — chuyển ngữ cảnh

Khi CPU chuyển từ một luồng sang luồng khác, hệ điều hành phải lưu trạng thái của luồng hiện tại và khôi phục trạng thái của luồng được chọn. Quá trình đó gọi là **context switch**.

Một context switch khái niệm thường gồm:

1. CPU đi vào kernel do ngắt, system call, exception hoặc điểm lập lịch.
2. Kernel lưu các thanh ghi và trạng thái cần thiết của luồng đang chạy vào cấu trúc quản lý của nó.
3. Bộ lập lịch cập nhật trạng thái luồng cũ, chọn luồng tiếp theo từ tập Ready.
4. Kernel thiết lập không gian địa chỉ và trạng thái bảo vệ cần thiết cho luồng mới.
5. Kernel khôi phục thanh ghi, program counter và các trạng thái thực thi khác.
6. CPU quay lại chế độ chạy luồng mới.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant K as Kernel / Scheduler
    participant B as Luồng B
    A->>K: Ngắt hoặc system call
    K->>K: Lưu ngữ cảnh A
    K->>K: Cập nhật trạng thái và chọn B
    K->>B: Khôi phục ngữ cảnh B
    B->>B: Tiếp tục thực thi
~~~

Context switch có chi phí: CPU phải chạy mã kernel để lưu/khôi phục trạng thái, cache và TLB có thể bị ảnh hưởng, dữ liệu nóng của luồng trước có thể không còn hữu ích với luồng sau. Nếu chuyển ngữ cảnh quá thường xuyên, phần thời gian dành cho quản lý có thể làm giảm thời gian thực hiện công việc hữu ích.

Cần phân biệt **context switch** với **mode switch**. Mode switch là chuyển giữa chế độ người dùng và kernel, chẳng hạn khi gọi system call; một mode switch không nhất thiết đổi luồng. Context switch đổi luồng đang chạy và thường kéo theo thay đổi ngữ cảnh bảo vệ, nhưng không phải mọi lần vào kernel đều gây context switch.

Chuyển giữa hai luồng cùng một tiến trình có thể không cần đổi không gian địa chỉ tiến trình, trong khi chuyển giữa hai tiến trình khác nhau thường cần cập nhật ánh xạ bộ nhớ và trạng thái bảo vệ tương ứng. Chi phí cụ thể tùy kiến trúc CPU và hệ điều hành.

## Ví dụ vòng đời: tiến trình đọc tệp

Giả sử một chương trình mở tệp và đọc dữ liệu:

1. Người dùng chạy chương trình. Hệ điều hành tạo tiến trình, cấp PID và thiết lập không gian địa chỉ: trạng thái New.
2. Tiến trình được đưa vào hàng đợi sẵn sàng: Ready.
3. Bộ lập lịch chọn tiến trình và cấp CPU: Running.
4. Chương trình gọi thao tác đọc tệp đồng bộ. Nếu dữ liệu chưa có sẵn, luồng bị block: Waiting.
5. Trong lúc thiết bị đọc dữ liệu, CPU chạy các luồng Ready khác.
6. Khi dữ liệu được đưa vào bộ đệm và thao tác đọc hoàn tất, kernel đánh thức luồng: Waiting → Ready.
7. Khi được cấp CPU, luồng tiếp tục sau lời gọi đọc: Ready → Running.
8. Chương trình xử lý dữ liệu rồi kết thúc: Running → Terminated.

Điểm quan trọng là trong thời gian tiến trình chờ đĩa, CPU không cần ngồi chờ cùng nó. Bộ lập lịch có thể dùng CPU để chạy tiến trình khác. Đây là một lý do hệ điều hành hỗ trợ đa chương trình và lập lịch luồng.

## Ví dụ POSIX: tiến trình cha chờ tiến trình con

Trên hệ thống Unix-like, fork() tạo một tiến trình con từ tiến trình cha. Tiến trình con có PID riêng và bắt đầu từ trạng thái thực thi được thiết lập bởi kernel. Cha có thể gọi waitpid() để chờ con kết thúc và thu nhận trạng thái thoát.

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        /* Tiến trình con */
        execlp("sleep", "sleep", "2", (char *)NULL);
        perror("execlp");
        _exit(127);
    }

    /* Tiến trình cha */
    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("Child exited with code %d\n", WEXITSTATUS(status));
    }

    return 0;
}
~~~

Trong ví dụ:

- fork() tạo tiến trình con. Giá trị trả về giúp phân biệt nhánh cha và nhánh con.
- execlp() thay thế ảnh chương trình của tiến trình con bằng chương trình sleep; PID của tiến trình con vẫn giữ nguyên.
- Tiến trình con thực thi khoảng hai giây rồi kết thúc.
- waitpid() khiến tiến trình cha chờ nếu con chưa kết thúc. Khi đó, cha có thể ở trạng thái Waiting; CPU được dùng cho công việc khác.
- Khi con kết thúc, kernel đánh thức cha. Cha trở lại Ready, sau đó được lập lịch để chạy tiếp và đọc mã thoát.

Đây là ví dụ dành cho POSIX, cần biên dịch trên hệ thống Unix-like. Một số chi tiết như cách tạo tiến trình trên Windows khác với fork()/exec().

## Trạng thái mở rộng và cách hệ điều hành biểu diễn

Mô hình năm trạng thái giúp học nguyên lý nhưng không thể hiện mọi tình huống vận hành. Một số hệ điều hành bổ sung trạng thái tạm dừng hoặc biểu diễn nhiều loại chờ khác nhau.

### Suspended — tạm dừng

Một tiến trình có thể bị tạm dừng theo yêu cầu quản trị, debugger hoặc chính sách quản lý bộ nhớ. Nó không được chọn để chạy cho đến khi được tiếp tục. Một số mô hình phân biệt:

- **Ready Suspended:** đủ điều kiện chạy nhưng đang bị đưa ra khỏi tập sẵn sàng hoạt động, ví dụ bị swap ra ngoài.
- **Blocked Suspended:** vừa đang chờ sự kiện, vừa bị tạm dừng.

Khi sự kiện I/O hoàn tất trong lúc tiến trình bị suspended, nó có thể chuyển từ Blocked Suspended sang Ready Suspended, rồi chỉ được đưa về Ready khi được resume và có đủ điều kiện.

Không phải mọi hệ điều hành đều triển khai đúng hai tên trạng thái này. Đây là mô hình giúp mô tả mối quan hệ giữa chờ sự kiện và tạm dừng.

### Các trạng thái thường thấy trong Linux

Lệnh ps trên Linux có thể hiển thị cột trạng thái (STAT). Một số ký hiệu thường gặp:

| Ký hiệu | Tên thường dùng | Ý nghĩa khái quát |
|---|---|---|
| R | Running / Runnable | Đang chạy hoặc có thể chạy, gồm cả luồng đang chờ CPU |
| S | Interruptible sleep | Ngủ chờ sự kiện và thường có thể được đánh thức bởi tín hiệu |
| D | Uninterruptible sleep | Chờ không thể ngắt trong một số đường xử lý kernel, thường liên quan I/O |
| T | Stopped | Bị dừng bởi tín hiệu hoặc debugger |
| Z | Zombie | Đã kết thúc nhưng chưa được tiến trình cha thu nhận trạng thái |
| X | Dead | Trạng thái kết thúc nội bộ, hiếm khi quan sát được |

Các ký hiệu trên là cách Linux biểu diễn trạng thái, không phải tên trạng thái phổ quát cho mọi hệ điều hành. Đặc biệt, R có nghĩa runnable nên có thể bao gồm cả luồng Ready và luồng đang thực sự chạy; không thể chỉ dựa vào R để kết luận luồng đang chiếm CPU ở đúng thời điểm quan sát.

Có thể quan sát tiến trình bằng:

~~~bash
ps -eo pid,ppid,stat,comm
~~~

Trong đó PID là định danh tiến trình, PPID là PID của tiến trình cha, STAT là trạng thái và COMM là tên lệnh. Trạng thái thay đổi nhanh, vì vậy một lần chạy ps chỉ là ảnh chụp tại thời điểm quan sát.

## Thời gian lập lịch: waiting time, response time và turnaround time

Khi đánh giá bộ lập lịch, cần phân biệt các loại thời gian:

- **Arrival time:** thời điểm tiến trình được đưa vào hệ thống hoặc hàng đợi cần xét.
- **CPU burst:** khoảng thời gian tiến trình cần CPU liên tục trước khi block, nhường CPU hoặc kết thúc.
- **Waiting time:** tổng thời gian tiến trình nằm trong hàng đợi Ready để chờ CPU. Nó không bao gồm thời gian Blocked chờ I/O.
- **Response time:** thời gian từ khi tiến trình đến đến lần đầu tiên nó được cấp CPU hoặc tạo ra phản hồi đầu tiên, tùy định nghĩa của bài toán.
- **Turnaround time:** thời gian từ khi tiến trình đến đến khi hoàn tất.

Trong mô hình bài tập CPU scheduling đơn giản, nếu tiến trình không bị tạm dừng ngoài hệ thống:

\[
\text{Turnaround time} = \text{Completion time} - \text{Arrival time}
\]

Waiting time có thể tính từ turnaround time sau khi trừ tổng thời gian CPU burst và thời gian I/O đã biết:

\[
\text{Waiting time} =
\text{Turnaround time} - \text{CPU time} - \text{I/O time}
\]

Công thức thứ hai phụ thuộc cách đề bài định nghĩa các khoảng thời gian và không áp dụng máy móc khi có nhiều loại chờ, thời gian tạm dừng hoặc nhiều luồng. Trong các bài toán cơ bản không xét I/O, thường dùng:

\[
\text{Waiting time} = \text{Turnaround time} - \text{Burst time}
\]

### Ví dụ Round Robin

Giả sử có ba tiến trình đến cùng lúc, CPU burst lần lượt là P1 = 5 ms, P2 = 3 ms và P3 = 1 ms. Round Robin dùng time quantum = 2 ms, bỏ qua chi phí context switch.

Lịch CPU:

~~~text
Thời gian: 0---2---4--5---7--8-9
CPU:      | P1 | P2 |P3| P1 |P2|P1|
~~~

| Khoảng thời gian | Tiến trình | CPU còn lại sau lượt |
|---|---|---:|
| 0–2 ms | P1 | 3 ms |
| 2–4 ms | P2 | 1 ms |
| 4–5 ms | P3 | 0 ms |
| 5–7 ms | P1 | 1 ms |
| 7–8 ms | P2 | 0 ms |
| 8–9 ms | P1 | 0 ms |

Completion time: P1 = 9 ms, P2 = 8 ms, P3 = 5 ms. Vì cả ba đến lúc 0 và không có I/O, turnaround time tương ứng là 9, 8 và 5 ms. Waiting time bằng turnaround trừ CPU burst: P1 = 4 ms, P2 = 5 ms, P3 = 4 ms.

Ví dụ cho thấy một tiến trình có thể chuyển Running → Ready nhiều lần khi hết quantum. Round Robin giúp các tiến trình sẵn sàng lần lượt có cơ hội dùng CPU, nhưng quantum quá nhỏ làm tăng chi phí chuyển ngữ cảnh; quantum quá lớn khiến thuật toán gần với FCFS.

## Nguyên nhân tiến trình chờ và cách tránh block không cần thiết

Một tiến trình ở Waiting có thể đang chờ tài nguyên mà tiến trình khác cần giải phóng. Nếu chờ khóa, ví dụ, luồng có thể không chạy cho đến khi luồng đang giữ khóa nhả nó. Nếu chờ I/O, luồng được đánh thức khi thao tác hoàn tất.

Các nguyên nhân phổ biến:

- **I/O-bound:** phần lớn thời gian chờ đọc/ghi thiết bị hoặc mạng, xen kẽ các CPU burst ngắn.
- **CPU-bound:** cần nhiều thời gian CPU, có ít lần block do I/O.
- **Lock contention:** nhiều luồng tranh chấp cùng khóa, làm một số luồng phải chờ.
- **Event wait:** chờ timer, tín hiệu, thông điệp hoặc điều kiện đồng bộ.
- **Page fault:** truy cập trang chưa có trong RAM có thể khiến luồng chờ quá trình nạp trang; page fault không phải lúc nào cũng gây block vì trang có thể đã sẵn trong bộ nhớ hoặc được xử lý nhanh.

Thiết kế ứng dụng có thể giảm chờ không cần thiết bằng cách dùng I/O bất đồng bộ, gom nhóm thao tác I/O, giảm vùng khóa, tránh giữ khóa trong lúc gọi dịch vụ chậm và dùng cơ chế đồng bộ phù hợp. Tuy nhiên, không nên loại bỏ mọi lần chờ: block là cách hệ điều hành giải phóng CPU cho công việc khác thay vì để một luồng liên tục polling và tiêu tốn chu kỳ CPU.

## Các lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| Ready và Waiting đều là “đang chờ” nên giống nhau | Ready chờ CPU; Waiting chờ I/O, khóa hoặc sự kiện |
| Tiến trình ở Waiting vẫn đang dùng CPU | Nó không được thực thi cho đến khi sự kiện chờ xảy ra và được đánh thức |
| Waiting hoàn tất thì tiến trình chạy ngay | Nó chuyển về Ready, sau đó còn phải được bộ lập lịch chọn |
| Một tiến trình chỉ có thể có một luồng | Tiến trình có thể chứa nhiều luồng; mỗi luồng có trạng thái lập lịch riêng |
| Context switch xảy ra mỗi khi gọi system call | System call gây chuyển sang kernel mode; chỉ khi đổi luồng mới là context switch |
| Nhiều tiến trình Ready đồng nghĩa nhiều tiến trình chạy song song | Chúng có thể chỉ đang chờ; song song thực sự cần nhiều CPU logic khả dụng |
| Tiến trình Terminated lập tức biến mất hoàn toàn | Hệ điều hành có thể giữ thông tin kết thúc để cha thu nhận, như zombie trên Unix-like |
| Block luôn là lỗi hiệu năng | Block đúng lúc giúp CPU chạy công việc khác; chỉ chờ kéo dài hoặc tranh chấp quá mức mới cần điều tra |

## Ghi nhớ

Tiến trình là một chương trình đang thực thi cùng ngữ cảnh và tài nguyên do hệ điều hành quản lý. Mô hình năm trạng thái thường dùng gồm **New**, **Ready**, **Running**, **Waiting/Blocked** và **Terminated**. Tiến trình được tạo rồi đưa vào Ready; bộ lập lịch dispatch nó sang Running; khi bị preempt nó trở lại Ready; khi chờ I/O hoặc sự kiện nó chuyển sang Waiting; khi sự kiện hoàn tất nó trở lại Ready; khi kết thúc nó chuyển sang Terminated.

Sự khác nhau giữa Ready và Waiting đặc biệt quan trọng: Ready chỉ chờ CPU, còn Waiting chờ điều kiện bên ngoài. Bộ lập lịch, các hàng đợi và context switch giúp hệ điều hành chia sẻ CPU giữa nhiều tiến trình/luồng. Hiểu vòng đời này giúp giải thích hiệu năng, khả năng phản hồi, hoạt động I/O, đồng bộ và cách hệ điều hành quản lý tài nguyên.

