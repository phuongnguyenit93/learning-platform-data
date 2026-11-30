# Chia sẻ bộ nhớ và truyền thông điệp trong tính toán song song

Một chương trình song song chia công việc thành nhiều phần để thực thi đồng thời trên nhiều lõi CPU, nhiều bộ xử lý hoặc nhiều máy tính. Các phần công việc cần phối hợp: chúng có thể đọc cùng dữ liệu, cập nhật kết quả chung hoặc gửi dữ liệu cho nhau. Cách tổ chức giao tiếp giữa các phần ảnh hưởng trực tiếp đến độ đúng, khả năng mở rộng và hiệu năng của chương trình.

Hai mô hình giao tiếp nền tảng là **shared memory (chia sẻ bộ nhớ)** và **message passing (truyền thông điệp)**. Trong mô hình chia sẻ bộ nhớ, nhiều luồng hoặc tiến trình truy cập một vùng địa chỉ chung và phối hợp bằng khóa, biến nguyên tử hay hàng rào đồng bộ. Trong mô hình truyền thông điệp, mỗi tiến trình có vùng nhớ riêng và trao đổi dữ liệu bằng các thao tác gửi/nhận tường minh.

Hai mô hình có thể được dùng riêng hoặc kết hợp. Một máy nhiều lõi thường chạy nhiều luồng chia sẻ bộ nhớ; một cụm máy thường chạy nhiều tiến trình trao đổi thông điệp qua mạng. Ứng dụng hiệu năng cao cũng có thể dùng nhiều tiến trình MPI trên các node, mỗi tiến trình lại tạo nhiều luồng OpenMP bên trong node.

## 1. Vì sao chương trình song song cần giao tiếp?

Giả sử cần tính tổng một mảng lớn. Có thể chia mảng thành nhiều đoạn, mỗi worker tính tổng một đoạn rồi cộng các tổng con lại. Công việc đọc và cộng từng phần tử có thể thực hiện độc lập, nhưng kết quả cuối cần được kết hợp.

Một chương trình song song thường có ba loại hoạt động:

- **Phân chia công việc:** quyết định worker nào xử lý phần dữ liệu hoặc tác vụ nào.
- **Giao tiếp:** chuyển dữ liệu hoặc thông báo giữa các worker.
- **Đồng bộ:** bảo đảm các worker phối hợp đúng thứ tự và không làm hỏng trạng thái dùng chung.

Ví dụ tổng mảng:

```text
Mảng:       [a0 a1 a2 a3 | a4 a5 a6 a7]
Worker 0:    tính tổng đoạn 0       -> s0
Worker 1:                     tính tổng đoạn 1 -> s1
Kết hợp:    total = s0 + s1
```

Nếu cả hai worker ghi trực tiếp vào cùng biến `total` mà không đồng bộ, cập nhật có thể bị mất. Nếu mỗi worker giữ một tổng cục bộ rồi kết hợp ở cuối, phần lớn giao tiếp được giảm xuống một bước reduction.

## 2. Mô hình chia sẻ bộ nhớ (shared-memory model)

Trong mô hình shared-memory, nhiều luồng thực thi nhìn thấy cùng một không gian địa chỉ. Một luồng có thể ghi dữ liệu vào vùng nhớ chung và luồng khác đọc dữ liệu đó thông qua cùng địa chỉ.

Trên một tiến trình đa luồng, các luồng thường chia sẻ:

- Mã chương trình và vùng dữ liệu toàn cục.
- Heap và các đối tượng được cấp phát động.
- File descriptor và một số trạng thái tiến trình theo quy tắc của hệ điều hành.

Mỗi luồng thường có stack, thanh ghi và trạng thái lập lịch riêng. Việc một vùng nhớ được chia sẻ không có nghĩa mọi truy cập đều an toàn; các luồng vẫn cần phối hợp khi truy cập dữ liệu có thể thay đổi.

```mermaid
flowchart TD
    P[Tiến trình đa luồng] --> T1[Thread 0]
    P --> T2[Thread 1]
    P --> T3[Thread 2]
    T1 --> S[Không gian địa chỉ chung]
    T2 --> S
    T3 --> S
    S --> G[Global data]
    S --> H[Heap / shared objects]
    T1 --> A[Stack riêng]
    T2 --> B[Stack riêng]
    T3 --> C[Stack riêng]
```

Mô hình này thuận tiện vì worker có thể truyền cho nhau con trỏ tới dữ liệu trong cùng không gian địa chỉ. Không cần tuần tự hóa dữ liệu thành thông điệp cho mọi lần trao đổi. Đổi lại, việc chia sẻ con trỏ và trạng thái có thể tạo ra race condition, deadlock và tranh chấp cache.

### Shared memory giữa các tiến trình

Shared memory không chỉ giới hạn trong một tiến trình đa luồng. Trên cùng một máy, hai tiến trình độc lập có thể ánh xạ cùng một vùng nhớ vật lý vào không gian địa chỉ riêng của mỗi tiến trình bằng các cơ chế IPC như POSIX shared memory (`shm_open()` và `mmap()`) hoặc System V shared memory.

Hai tiến trình có thể nhìn vùng nhớ đó tại các địa chỉ ảo khác nhau. Vì vậy, nếu vùng nhớ chứa cấu trúc dữ liệu có con trỏ, con trỏ tuyệt đối có thể không dùng được giữa hai tiến trình; thiết kế IPC thường dùng offset tương đối hoặc định dạng dữ liệu không phụ thuộc địa chỉ.

Các tiến trình vẫn cần cơ chế đồng bộ liên tiến trình, chẳng hạn process-shared mutex/semaphore hoặc atomic operations được hỗ trợ phù hợp. Chỉ ánh xạ cùng một vùng nhớ không tự tạo ra thứ tự thực thi hay bảo đảm an toàn dữ liệu.

## 3. Mô hình truyền thông điệp (message-passing model)

Trong mô hình message passing, mỗi tiến trình có không gian địa chỉ riêng. Tiến trình không đọc trực tiếp biến nội bộ của tiến trình khác; thay vào đó, nó gửi một thông điệp tới tiến trình đích. Tiến trình nhận lấy thông điệp và xử lý dữ liệu được gửi.

Một thông điệp thường có:

- **Payload:** dữ liệu cần truyền.
- **Source và destination:** bên gửi và bên nhận.
- **Tag hoặc loại thông điệp:** giúp bên nhận phân biệt mục đích dữ liệu trong một số API.
- **Communicator hoặc channel:** phạm vi giao tiếp và nhóm tiến trình được phép trao đổi.

```mermaid
flowchart LR
    subgraph A[Process 0 - address space riêng]
        D0[Dữ liệu cục bộ]
        S0[Send message]
    end
    subgraph B[Process 1 - address space riêng]
        R1[Receive message]
        D1[Dữ liệu cục bộ]
    end
    D0 --> S0
    S0 -->|Thông điệp qua runtime / transport| R1
    R1 --> D1
```

Thông điệp có thể đi qua shared-memory transport khi hai tiến trình nằm trên cùng máy hoặc qua mạng khi chúng nằm trên các máy khác nhau. Mô hình lập trình vẫn là gửi/nhận tường minh, dù lớp truyền tải bên dưới có thể tối ưu bằng cách không sao chép dữ liệu trong một số trường hợp.

Message passing giúp ranh giới sở hữu dữ liệu rõ ràng hơn: tiến trình gửi giữ dữ liệu của mình, tiến trình nhận tạo hoặc cập nhật dữ liệu riêng sau khi nhận. Tuy nhiên, lập trình viên phải xác định thông điệp nào được gửi, gửi khi nào, nhận ở đâu và xử lý trường hợp một bên chậm hoặc lỗi.

## 4. So sánh hai mô hình

| Khía cạnh | Shared memory | Message passing |
| --- | --- | --- |
| Cách giao tiếp | Đọc/ghi vùng nhớ chung | Gửi và nhận thông điệp |
| Không gian địa chỉ | Các worker nhìn thấy vùng địa chỉ chung hoặc vùng được ánh xạ chung | Mỗi tiến trình giữ không gian địa chỉ riêng |
| Đồng bộ | Mutex, spinlock, atomic, condition variable, barrier | Send/receive, collective, barrier và giao thức ứng dụng |
| Chia sẻ dữ liệu | Dễ chia sẻ con trỏ và cấu trúc dữ liệu trên cùng máy | Thường cần đóng gói/biểu diễn dữ liệu thành thông điệp |
| Lỗi phổ biến | Race condition, deadlock, false sharing | Deadlock giao tiếp, mismatch send/receive, message ordering hoặc payload sai |
| Mở rộng qua nhiều máy | Cần cơ chế distributed shared memory đặc biệt; không phải shared address space vật lý tự nhiên | Phù hợp với cụm máy và mạng |
| Chi phí | Có thể thấp khi dữ liệu nằm gần CPU, nhưng cache coherence và contention có chi phí | Có chi phí latency, băng thông, đóng gói và đồng bộ thông điệp |
| Công cụ tiêu biểu | Pthreads, C++ threads, OpenMP, POSIX shared memory | MPI, sockets, actor/message queue |

Không có mô hình nào luôn nhanh hơn. Shared memory thuận tiện khi các worker cần truy cập cấu trúc dữ liệu chung trên một máy, nhưng có thể bị giới hạn bởi tranh chấp khóa và băng thông bộ nhớ. Message passing có thể mở rộng qua nhiều node, nhưng chi phí trao đổi dữ liệu qua mạng thường lớn hơn truy cập RAM cục bộ.

## 5. Race condition trong shared memory

**Race condition** xảy ra khi kết quả phụ thuộc vào thứ tự hoặc thời điểm xen kẽ của các thao tác đồng thời. Một trường hợp quan trọng là data race: hai luồng truy cập cùng một vị trí nhớ, có ít nhất một thao tác ghi, và không có đồng bộ thích hợp.

Ví dụ:

```c
int counter = 0;

void *worker(void *arg)
{
    for (int i = 0; i < 100000; ++i) {
        counter++;
    }
    return NULL;
}
```

Nếu nhiều thread chạy `worker()` cùng lúc, `counter++` không nhất thiết là một thao tác nguyên tử. Nó thường gồm đọc giá trị, cộng 1 rồi ghi lại. Hai thread có thể cùng đọc giá trị 10, cùng tính 11 và cùng ghi 11; một lần tăng bị mất.

Trong C và C++, data race trên biến không atomic là hành vi không xác định (undefined behavior), không chỉ đơn thuần là kết quả đếm thiếu. Compiler có thể tối ưu dựa trên giả định không có data race.

### Dùng mutex để bảo vệ vùng tới hạn

Mutex bảo đảm tại một thời điểm chỉ một luồng được vào vùng tới hạn bảo vệ bởi mutex đó:

```c
#include <pthread.h>

static long counter = 0;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg)
{
    for (int i = 0; i < 100000; ++i) {
        pthread_mutex_lock(&lock);
        counter++;
        pthread_mutex_unlock(&lock);
    }
    return NULL;
}
```

Mutex sửa race condition trong ví dụ, nhưng khóa/mở khóa ở mỗi lần tăng có thể tạo contention và làm giảm khả năng song song. Một cách tốt hơn cho phép tính tổng là mỗi thread tính kết quả cục bộ rồi chỉ khóa khi kết hợp, hoặc dùng reduction.

### Dùng atomic operation

Nếu chỉ cần cập nhật một biến đếm độc lập, atomic operation có thể phù hợp:

```c
#include <stdatomic.h>

static atomic_long counter = 0;

void increment_many(void)
{
    for (int i = 0; i < 100000; ++i) {
        atomic_fetch_add(&counter, 1);
    }
}
```

Atomic bảo đảm thao tác trên đối tượng nguyên tử theo memory order được chọn. Nó không tự bảo vệ một cấu trúc dữ liệu nhiều trường hoặc một chuỗi thao tác phức tạp. Khi cần invariant gồm nhiều biến, thường cần mutex hoặc giao thức đồng bộ phù hợp.

## 6. Đồng bộ và thứ tự bộ nhớ

Khi một luồng ghi dữ liệu rồi thông báo cho luồng khác, chương trình cần bảo đảm luồng nhận nhìn thấy dữ liệu đã được ghi trước khi xử lý. Trình biên dịch và CPU có thể sắp xếp lại thao tác trong giới hạn mô hình bộ nhớ; cache của các lõi cũng có thể giữ bản sao dữ liệu.

Các primitive đồng bộ như mutex, semaphore, condition variable, barrier và atomic memory order xác định quan hệ thứ tự cần thiết.

- **Mutex:** bảo vệ vùng tới hạn và thường cung cấp quan hệ release/acquire khi unlock/lock tương ứng.
- **Condition variable:** cho phép một luồng ngủ tới khi điều kiện dùng chung có thể đúng; luôn kiểm tra predicate trong vòng lặp khi thức dậy.
- **Semaphore:** quản lý số lượng quyền truy cập hoặc tín hiệu đếm.
- **Barrier:** buộc các worker trong nhóm chờ tới khi tất cả thành viên tới điểm đồng bộ.
- **Atomic:** hỗ trợ thao tác không thể bị quan sát ở trạng thái trung gian; memory order quyết định mức bảo đảm thứ tự.

Không nên dùng `volatile` trong C/C++ như một cách thay thế mutex hoặc atomic để đồng bộ giữa các thread. `volatile` chủ yếu ảnh hưởng cách compiler thực hiện truy cập volatile; nó không tạo phép toán nguyên tử và không thiết lập quan hệ happens-before cho dữ liệu thông thường.

### Producer-consumer

Một ví dụ phổ biến là producer tạo dữ liệu và consumer xử lý dữ liệu. Với shared memory, hai bên có thể dùng một hàng đợi chung cùng mutex và condition variable.

```text
Producer:
  tạo item
  lock(queue_mutex)
  while queue đầy:
      wait(not_full, queue_mutex)
  enqueue(item)
  signal(not_empty)
  unlock(queue_mutex)

Consumer:
  lock(queue_mutex)
  while queue rỗng:
      wait(not_empty, queue_mutex)
  item = dequeue()
  signal(not_full)
  unlock(queue_mutex)
  xử lý item
```

Điều kiện hàng đợi đầy/rỗng được kiểm tra trong `while`, vì condition variable có thể thức dậy giả (spurious wakeup) hoặc một thread khác thay đổi điều kiện trước khi thread được đánh thức giành lại mutex.

## 7. Cache coherence và false sharing

Trên CPU nhiều lõi, mỗi lõi có thể có cache riêng. Nếu nhiều lõi cùng lưu bản sao của một cache line và một lõi ghi vào dữ liệu trên line đó, phần cứng cần duy trì tính nhất quán của các bản sao theo giao thức cache coherence.

Cache coherence giúp các lõi quan sát việc ghi dữ liệu theo quy tắc kiến trúc, nhưng không thay thế đồng bộ ở cấp chương trình. Nó không làm `counter++` trở thành atomic và không bảo đảm chuỗi thao tác phức tạp an toàn.

**False sharing** xảy ra khi hai thread cập nhật các biến khác nhau nhưng những biến đó nằm trên cùng một cache line. Dù không có data race trên cùng biến, cache line vẫn bị chuyển quyền sở hữu qua lại giữa các lõi, làm giảm hiệu năng.

Ví dụ, hai thread tăng hai bộ đếm độc lập đặt cạnh nhau trong một struct. Nếu chúng cùng nằm trên một cache line, việc ghi của thread này có thể làm cache line của thread kia bị invalidated. Căn chỉnh hoặc padding dữ liệu theo cache line có thể giảm false sharing, nhưng cần đo đạc trước vì kích thước cache line phụ thuộc CPU.

## 8. NUMA và vị trí dữ liệu

Máy chủ nhiều socket thường dùng kiến trúc **NUMA (Non-Uniform Memory Access)**. Mỗi socket có bộ điều khiển bộ nhớ và vùng RAM gần nó. Một CPU có thể truy cập RAM thuộc socket khác, nhưng độ trễ và băng thông thường không giống truy cập RAM local.

Với shared memory trên máy NUMA, nhiều thread có thể cùng nhìn thấy một địa chỉ nhưng chi phí truy cập phụ thuộc vị trí trang vật lý và CPU đang chạy thread. Nếu thread liên tục truy cập dữ liệu nằm xa socket, hiệu năng có thể giảm.

Các kỹ thuật thường dùng:

- Gắn thread với CPU hoặc node NUMA phù hợp (CPU affinity).
- Khởi tạo dữ liệu trên node nơi nó sẽ được dùng (first-touch policy trên một số hệ điều hành).
- Chia dữ liệu theo vùng để mỗi thread/socket xử lý phần local.
- Hạn chế cập nhật một cấu trúc toàn cục từ mọi socket.

Shared memory vì thế không đồng nghĩa với mọi lần truy cập có chi phí như nhau. Vị trí dữ liệu là một yếu tố quan trọng khi tối ưu ứng dụng đa socket.

## 9. Message passing với MPI

**MPI (Message Passing Interface)** là chuẩn giao diện lập trình truyền thông điệp phổ biến trong tính toán hiệu năng cao. Một chương trình MPI thường chạy nhiều process (rank). Mỗi rank có vùng nhớ riêng và nhận một rank ID trong communicator.

Các thao tác cơ bản:

- `MPI_Init()` khởi tạo môi trường MPI.
- `MPI_Comm_rank()` lấy rank của tiến trình trong communicator.
- `MPI_Comm_size()` lấy số tiến trình trong communicator.
- `MPI_Send()` gửi thông điệp tới rank đích.
- `MPI_Recv()` nhận thông điệp từ rank nguồn.
- `MPI_Finalize()` kết thúc môi trường MPI.

Ví dụ gửi một số nguyên từ rank 0 tới rank 1:

```c
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    int rank, value;
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);

    if (rank == 0) {
        value = 42;
        MPI_Send(&value, 1, MPI_INT, 1, 7, MPI_COMM_WORLD);
    } else if (rank == 1) {
        MPI_Recv(&value, 1, MPI_INT, 0, 7,
                 MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        printf("received: %d\n", value);
    }

    MPI_Finalize();
    return 0;
}
```

Ví dụ giả định chạy với ít nhất hai MPI process. `count` là số phần tử, `datatype` mô tả kiểu phần tử, `dest/source` là rank và `tag` giúp khớp thông điệp. Trong chương trình thực tế, cần xử lý lỗi trả về và bảo đảm các rank có luồng điều khiển tương thích.

### Blocking send/receive

Các hàm `MPI_Send()` và `MPI_Recv()` là các thao tác blocking theo định nghĩa API, nhưng không nên hiểu rằng `MPI_Send()` luôn đợi bên nhận xử lý xong thông điệp. Standard-mode send có thể hoàn tất sau khi dữ liệu được sao chép vào buffer nội bộ hoặc khi đã được nhận, tùy triển khai và kích thước thông điệp. Sau khi hàm gửi trả về, buffer gửi có thể được tái sử dụng theo quy tắc MPI.

`MPI_Recv()` thường chờ tới khi có thông điệp khớp với source, tag và communicator. Nếu hai bên gọi send/receive theo thứ tự không tương thích, chương trình có thể deadlock.

### Deadlock giao tiếp

Giả sử hai rank đều gọi một lệnh gửi blocking trước khi nhận:

```text
Rank 0: MPI_Send(to rank 1) -> chờ
Rank 1: MPI_Send(to rank 0) -> chờ
```

Nếu implementation không thể hoàn tất các send bằng buffering và cả hai chờ một receive chưa được gọi, chương trình có thể deadlock. Không nên dựa vào việc thông điệp nhỏ được buffer để xem một thứ tự giao tiếp không an toàn là đúng.

Có thể thiết kế thứ tự send/receive không đối xứng, dùng `MPI_Sendrecv()` hoặc dùng nonblocking communication rồi hoàn tất các request theo đúng quy tắc.

## 10. Nonblocking communication

MPI cung cấp các thao tác nonblocking như `MPI_Isend()` và `MPI_Irecv()`. Chúng khởi tạo thao tác giao tiếp và trả quyền điều khiển về chương trình trước khi toàn bộ giao tiếp hoàn tất.

```c
MPI_Request req;
MPI_Isend(buffer, count, MPI_DOUBLE, peer, tag,
          MPI_COMM_WORLD, &req);

/* Có thể làm công việc độc lập với buffer gửi. */
compute_other_work();

MPI_Wait(&req, MPI_STATUS_IGNORE);
/* Sau khi request hoàn tất, buffer gửi có thể được dùng lại. */
```

Với nonblocking send, ứng dụng không được sửa hoặc tái sử dụng vùng buffer gửi cho tới khi request hoàn tất. Với nonblocking receive, không được đọc vùng buffer nhận như dữ liệu đã hoàn chỉnh trước khi request hoàn tất.

Nonblocking communication có thể chồng lấp tính toán với giao tiếp, nhưng không bảo đảm luôn nhanh hơn. Mức overlap thực tế phụ thuộc MPI implementation, mạng, tiến trình tiến triển giao tiếp (progress) và loại workload.

## 11. Collective communication

MPI cung cấp các thao tác tập thể để nhiều rank phối hợp:

- **Broadcast (`MPI_Bcast`):** một rank phát dữ liệu tới tất cả rank trong communicator.
- **Scatter (`MPI_Scatter`):** chia dữ liệu từ root thành các phần gửi tới các rank.
- **Gather (`MPI_Gather`):** thu thập dữ liệu từ các rank về root.
- **Allgather (`MPI_Allgather`):** thu thập dữ liệu và phân phối kết quả tới tất cả rank.
- **Reduce (`MPI_Reduce`):** kết hợp các giá trị bằng phép toán như sum, min hoặc max và trả kết quả về root.
- **Allreduce (`MPI_Allreduce`):** kết hợp giá trị và cung cấp kết quả cho mọi rank.
- **Barrier (`MPI_Barrier`):** các rank trong communicator chờ tới khi tất cả cùng tới điểm barrier.

```mermaid
flowchart TD
    R[Root rank] -->|Broadcast dữ liệu| P0[Rank 0]
    R -->|Broadcast dữ liệu| P1[Rank 1]
    R -->|Broadcast dữ liệu| P2[Rank 2]
    P0 -->|Partial result| G[Reduce / Allreduce]
    P1 -->|Partial result| G
    P2 -->|Partial result| G
    G --> O[Kết quả tổng hợp]
```

Các rank trong communicator phải gọi collective tương thích theo cùng thứ tự. Nếu một rank bỏ qua collective hoặc gọi collective khác tại cùng vị trí, chương trình có thể treo hoặc có hành vi không hợp lệ theo MPI. Collective không nhất thiết được triển khai bằng một thông điệp duy nhất; thư viện có thể dùng cây, ring hoặc thuật toán khác tùy số rank và kích thước dữ liệu.

## 12. So sánh shared-memory và message-passing qua ví dụ tổng mảng

Giả sử cần tính tổng một mảng `N` phần tử trên `P` worker. Mỗi worker xử lý khoảng `N/P` phần tử.

### Shared-memory approach

Các thread nhận con trỏ tới mảng chung, mỗi thread tính tổng cục bộ trên một đoạn. Sau đó kết hợp tổng con bằng mutex hoặc reduction:

```text
shared array[N]
partial[P]

parallel for worker i in 0..P-1:
    begin = i * N / P
    end   = (i + 1) * N / P
    local = sum(array[begin:end])
    partial[i] = local

total = sum(partial[0:P])
```

Mỗi worker ghi một phần tử `partial[i]` riêng nên không cần khóa cho bước ghi đó nếu các phần tử không bị chia sẻ đồng thời theo cách gây data race. Bước cuối có thể do một thread thực hiện sau barrier, hoặc dùng reduction của OpenMP.

Ví dụ OpenMP:

```c
long long total = 0;

#pragma omp parallel for reduction(+:total)
for (long i = 0; i < n; ++i) {
    total += array[i];
}
```

OpenMP tạo nhóm thread và thực hiện reduction theo quy tắc của runtime. Mỗi thread có giá trị reduction riêng trong vùng song song, sau đó runtime kết hợp thành kết quả cuối.

### Message-passing approach

Trong MPI, mỗi rank thường giữ phần mảng của riêng mình. Root phân phối dữ liệu bằng scatter, các rank tính tổng cục bộ rồi reduce:

```text
MPI_Scatter(full_array, local_count, ..., local_array, ...)

local_sum = sum(local_array)

MPI_Reduce(&local_sum, &global_sum, 1,
           MPI_LONG_LONG, MPI_SUM, root, MPI_COMM_WORLD)
```

Với cách này, rank không cần truy cập vùng nhớ của rank khác. Dữ liệu được phân phối qua collective và kết quả được kết hợp ở root. Nếu dữ liệu đã phân tán từ trước, có thể bỏ bước scatter và chỉ thực hiện local computation cùng reduction.

## 13. Mô hình hybrid: shared memory trong node, message passing giữa node

Trong cụm máy hiện đại, một cách tổ chức phổ biến là **hybrid MPI + threads**:

- Mỗi node chạy một hoặc vài MPI process.
- Mỗi MPI process tạo nhiều thread để tận dụng các lõi trong node.
- Các thread chia sẻ vùng nhớ của process.
- Các process trao đổi dữ liệu với nhau bằng MPI qua shared-memory transport hoặc network transport.

```mermaid
flowchart LR
    subgraph N1[Node 1]
        M0[MPI rank 0]
        M0 --> T00[Thread 0]
        M0 --> T01[Thread 1]
        M0 --> T02[Thread 2]
        T00 --- S0[Shared memory]
        T01 --- S0
        T02 --- S0
    end
    subgraph N2[Node 2]
        M1[MPI rank 1]
        M1 --> T10[Thread 0]
        M1 --> T11[Thread 1]
        M1 --> T12[Thread 2]
        T10 --- S1[Shared memory]
        T11 --- S1
        T12 --- S1
    end
    M0 <-->|MPI messages| M1
```

Hybrid có thể giảm số MPI rank và lượng dữ liệu cần trao đổi giữa node. Tuy nhiên, nó đưa thêm vấn đề đồng bộ thread bên trong từng process và yêu cầu MPI thread support phù hợp.

MPI định nghĩa các mức hỗ trợ thread qua `MPI_Init_thread()`:

- `MPI_THREAD_SINGLE`: chỉ một thread thực thi.
- `MPI_THREAD_FUNNELED`: chỉ thread gọi `MPI_Init_thread()` được gọi MPI.
- `MPI_THREAD_SERIALIZED`: nhiều thread có thể gọi MPI nhưng không đồng thời; ứng dụng tự bảo đảm tuần tự hóa.
- `MPI_THREAD_MULTIPLE`: nhiều thread có thể gọi MPI đồng thời.

Ứng dụng phải kiểm tra mức hỗ trợ thực tế được trả về. Yêu cầu `MPI_THREAD_MULTIPLE` có thể làm tăng chi phí nội bộ ở một số implementation; chỉ nên dùng khi thiết kế thật sự cần.

## 14. Hiệu năng: latency, bandwidth và lượng dữ liệu trao đổi

Giao tiếp song song có chi phí. Một mô hình đơn giản cho thời gian truyền một thông điệp là:

\[
T_{message} \approx \alpha + \beta n
\]

Trong đó:

- `α` là chi phí cố định hoặc latency khởi tạo giao tiếp.
- `n` là kích thước payload tính theo byte.
- `β` là chi phí truyền trên mỗi byte, liên quan tới băng thông.

Với thông điệp nhỏ, latency có thể chiếm phần lớn thời gian. Với thông điệp lớn, bandwidth và chi phí sao chép dữ liệu trở nên đáng kể. Mô hình này chỉ là xấp xỉ; hệ thống thật còn có chi phí đóng gói, giao thức, tranh chấp mạng, tiến triển giao tiếp và đồng bộ.

Trong shared memory, một lần đọc/ghi có thể không cần đóng gói thông điệp, nhưng vẫn chịu latency RAM, cache miss, cache coherence, khóa và contention. Một biến toàn cục được nhiều thread cập nhật liên tục có thể trở thành điểm nghẽn dù tất cả dữ liệu nằm trên cùng máy.

### Giảm giao tiếp và tăng tính cục bộ

Một số nguyên tắc tối ưu:

- Tính toán trên dữ liệu cục bộ càng lâu càng tốt trước khi trao đổi.
- Gom nhiều dữ liệu nhỏ thành một thông điệp lớn khi phù hợp để giảm số lần trả latency.
- Dùng reduction hoặc collective thay vì tự gửi từng giá trị nhỏ.
- Phân vùng dữ liệu để giảm truy cập chéo socket và false sharing.
- Tránh khóa toàn cục; dùng dữ liệu cục bộ theo worker rồi kết hợp ở cuối.
- Chồng lấp communication và computation bằng nonblocking operations khi workload cho phép.
- Đo đạc trên hệ thống mục tiêu; số worker tăng không bảo đảm tốc độ tăng tuyến tính.

## 15. Deadlock, livelock và mất cân bằng tải

Giao tiếp và đồng bộ có thể gây các vấn đề ngoài race condition:

- **Deadlock:** các worker chờ lẫn nhau và không worker nào có thể tiếp tục. Có thể xảy ra khi khóa được lấy sai thứ tự hoặc giao thức send/receive không tương thích.
- **Livelock:** các worker vẫn hoạt động nhưng liên tục phản ứng hoặc thử lại mà không hoàn thành tiến triển hữu ích.
- **Starvation:** một worker hoặc tác vụ không được cấp tài nguyên trong thời gian dài do chính sách ưu tiên hoặc tranh chấp.
- **Load imbalance:** một số worker có nhiều việc hơn, khiến các worker khác phải chờ ở barrier hoặc collective.

Trong message passing, nếu một rank hoàn thành sớm và các rank khác còn tính toán, rank đó có thể chờ tại collective. Trong shared memory, thread hoàn tất sớm có thể chờ ở barrier trong khi thread khác xử lý một partition lớn hơn. Phân chia dữ liệu hợp lý và phân phối động công việc có thể giảm mất cân bằng.

## 16. Lựa chọn mô hình theo bài toán

Shared memory thường phù hợp khi:

- Worker chạy trên cùng máy hoặc cùng node.
- Dữ liệu chung có thể truy cập hiệu quả qua một không gian địa chỉ.
- Công việc cần trao đổi trạng thái thường xuyên và dữ liệu chia sẻ có cấu trúc rõ.
- Có thể kiểm soát đồng bộ và tranh chấp bộ nhớ.

Message passing thường phù hợp khi:

- Tính toán phân tán trên nhiều máy với bộ nhớ vật lý riêng.
- Muốn ranh giới dữ liệu và quyền sở hữu rõ giữa các process.
- Dữ liệu có thể phân vùng và trao đổi theo các bước xác định.
- Cần mở rộng qua mạng và dùng thư viện như MPI.

Hybrid phù hợp khi cụm có nhiều node đa lõi: MPI quản lý giao tiếp giữa node, còn thread/OpenMP quản lý song song bên trong node.

Không nên chọn mô hình chỉ dựa trên số dòng code. Hãy xem xét kích thước dữ liệu, tần suất giao tiếp, topology phần cứng, mức độ độc lập của các tác vụ, độ phức tạp đồng bộ và yêu cầu khả năng mở rộng.

## 17. Công cụ quan sát và gỡ lỗi

Một số công cụ giúp phát hiện lỗi và đo hiệu năng:

- **ThreadSanitizer (TSan):** phát hiện nhiều data race trong chương trình hỗ trợ.
- **Helgrind/DRD:** phân tích lỗi đồng bộ trong một số chương trình đa luồng.
- **MPI correctness tools:** kiểm tra một số lỗi giao tiếp, deadlock tiềm tàng hoặc sử dụng API sai, tùy công cụ.
- **Profiler:** đo thời gian CPU, lock contention, cache miss và thời gian chờ giao tiếp.
- **Tracing/log có rank và thread ID:** giúp ghép các sự kiện theo thứ tự và xác định worker bị chậm.

Khi gỡ lỗi chương trình song song, nên ghi nhận input, số worker, rank/thread ID, phase và thời gian. Log cần tránh tạo contention quá lớn hoặc thay đổi timing tới mức che mất lỗi race.

## 18. Các hiểu nhầm thường gặp

- **“Shared memory tự đồng bộ dữ liệu.”** Vùng nhớ chung chỉ cho phép truy cập cùng dữ liệu; vẫn cần khóa, atomic hoặc primitive đồng bộ để bảo đảm đúng.
- **“Cache coherence loại bỏ data race.”** Coherence quản lý bản sao cache line giữa lõi; nó không biến thao tác nhiều bước thành atomic và không thay thế memory ordering.
- **“Message passing chỉ dùng qua mạng.”** MPI hoặc IPC message passing có thể dùng transport shared-memory trên cùng máy.
- **“MPI_Send luôn đợi bên nhận xử lý xong.”** Hoàn tất standard-mode send chỉ bảo đảm buffer gửi có thể được tái sử dụng theo API; nó không đồng nghĩa ứng dụng nhận đã xử lý payload.
- **“Nonblocking send có thể sửa buffer ngay sau khi gọi.”** Buffer gửi phải giữ nguyên cho tới khi request hoàn tất.
- **“Barrier làm chương trình nhanh hơn.”** Barrier chỉ đồng bộ; nó có thể tạo thời gian chờ nếu tải giữa worker không cân bằng.
- **“Nhiều thread/process hơn luôn nhanh hơn.”** Giao tiếp, contention, context switch và giới hạn băng thông có thể làm hiệu năng giảm.
- **“Một chương trình phải chọn duy nhất một mô hình.”** Có thể dùng shared memory trong node và message passing giữa node.

## 19. Quy trình thiết kế chương trình song song

1. Xác định phần việc có thể chạy độc lập và phần dữ liệu cần chia sẻ.
2. Chọn đơn vị thực thi: thread, process/rank hoặc kết hợp.
3. Xác định quyền sở hữu dữ liệu: dữ liệu chung, dữ liệu riêng hay dữ liệu cần gửi/nhận.
4. Chọn cơ chế giao tiếp: shared objects, queue, send/receive hoặc collective.
5. Xác định điểm đồng bộ và quan hệ thứ tự cần thiết; tránh khóa quá rộng.
6. Phân vùng dữ liệu để giảm contention, false sharing và truy cập NUMA xa.
7. Xử lý lỗi, timeout, worker chậm và thứ tự kết thúc.
8. Đo thời gian tính toán, thời gian giao tiếp, thời gian chờ và mức sử dụng CPU.
9. Tăng dần số worker để xác định điểm bão hòa và nút thắt cổ chai.

## Ghi nhớ

- Shared memory cho phép nhiều worker truy cập vùng dữ liệu chung; message passing trao đổi dữ liệu qua thông điệp giữa các tiến trình có không gian địa chỉ riêng.
- Shared memory cần đồng bộ để tránh data race; mutex, atomic, condition variable và barrier giải quyết các nhu cầu khác nhau.
- Cache coherence giúp duy trì nhất quán cache line nhưng không thay thế đồng bộ ở cấp chương trình; false sharing có thể làm giảm hiệu năng.
- NUMA khiến chi phí truy cập bộ nhớ phụ thuộc vị trí CPU và trang vật lý.
- MPI cung cấp point-to-point communication và collective operations; nonblocking request cần được hoàn tất trước khi tái sử dụng buffer.
- Giao tiếp blocking không tự động bảo đảm bên nhận đã xử lý thông điệp; thứ tự send/receive sai có thể gây deadlock.
- Hybrid MPI + threads dùng message passing giữa node và shared memory bên trong node.
- Hiệu năng phụ thuộc latency, bandwidth, lượng dữ liệu trao đổi, contention, load balance và chi phí đồng bộ.
- Chọn mô hình theo topology, quyền sở hữu dữ liệu và cấu trúc workload; đo đạc để xác nhận hiệu quả.
