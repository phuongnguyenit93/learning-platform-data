# Quan sát page fault, copy-on-write và áp lực bộ nhớ

Trong module **Computer Science System Foundations**, bộ nhớ ảo kết nối nhiều cơ chế của CPU và hệ điều hành: địa chỉ ảo, bảng trang, TLB, page fault, cấp phát trang vật lý, tiến trình và quản lý RAM. Những cơ chế này thường được học riêng, nhưng khi một chương trình cấp phát bộ nhớ, tạo tiến trình con rồi ghi vào vùng nhớ được chia sẻ ban đầu, chúng xuất hiện cùng lúc.

Bài thực hành này theo dõi một vùng nhớ anonymous được chạm đến theo từng trang, sau đó tạo tiến trình con bằng `fork()`. Ban đầu, cha và con cùng tham chiếu các trang vật lý nhờ **copy-on-write (COW)**. Khi con ghi vào từng trang, CPU phát sinh page fault do quyền ghi của ánh xạ được bảo vệ; kernel tạo bản sao riêng rồi cho phép lệnh ghi tiếp tục. Ta quan sát số minor/major fault, RSS/PSS, trạng thái page cache và các chỉ số áp lực bộ nhớ để hiểu vì sao page fault không đồng nghĩa với lỗi chương trình hay luôn đồng nghĩa với đọc đĩa.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả đường đi từ truy cập địa chỉ ảo đến page table và trang vật lý.
- Phân biệt page fault hợp lệ, minor fault, major fault và lỗi truy cập dẫn đến `SIGSEGV`.
- Giải thích cách `fork()` dùng copy-on-write để chia sẻ trang giữa cha và con.
- Dự đoán điều gì xảy ra khi con chỉ đọc hoặc ghi vào các trang sau `fork()`.
- Đo page fault bằng `getrusage()`, `/usr/bin/time` hoặc `perf`.
- Đọc RSS, PSS, shared/private pages và swap trong `/proc`.
- Giải thích tác động của working set lớn, reclaim, swap và memory pressure.
- Quan sát giới hạn bộ nhớ và sự kiện OOM qua cgroup v2.
- Thiết kế thí nghiệm có kiểm soát, đọc kết quả và tránh kết luận từ một chỉ số đơn lẻ.

## 1. Bối cảnh thí nghiệm

Ta dùng một chương trình C thực hiện các bước:

1. Tạo vùng nhớ anonymous bằng `mmap()` với `MAP_PRIVATE`.
2. Ghi một byte vào mỗi trang để các trang được cấp phát và có nội dung riêng của tiến trình cha.
3. Gọi `fork()` để tạo tiến trình con.
4. Tiến trình con chờ một khoảng ngắn để ta quan sát trạng thái hai tiến trình khi các trang còn được chia sẻ.
5. Con ghi vào từng trang. Những trang được ghi sẽ được tách riêng theo cơ chế COW.
6. Con in chênh lệch số minor/major page fault rồi chờ thêm để ta quan sát RSS/PSS.
7. Cha thu nhận con bằng `waitpid()`.

```mermaid
flowchart TD
    A[Cha mmap vùng anonymous] --> B[Cha ghi một byte mỗi trang]
    B --> C[fork]
    C --> D[Cha và con cùng tham chiếu trang]
    D --> E[Quan sát RSS/PSS trước COW]
    E --> F[Con ghi vào từng trang]
    F --> G[Write fault trên trang COW]
    G --> H[Kernel cấp trang riêng và sao chép dữ liệu]
    H --> I[Quan sát minor faults và PSS sau COW]
    I --> J[Con kết thúc, cha waitpid]
```

Thí nghiệm tập trung vào Linux và các giao diện phổ biến trên Unix-like. Số liệu chính xác phụ thuộc kiến trúc CPU, kích thước trang, Transparent Huge Pages (THP), kernel, cấu hình overcommit và môi trường chạy.

## 2. Page fault không nhất thiết là lỗi

CPU dùng địa chỉ ảo. Khi một lệnh đọc hoặc ghi địa chỉ, MMU tra TLB; nếu không có ánh xạ phù hợp, phần cứng hoặc kernel tra cứu bảng trang. Nếu ánh xạ chưa sẵn sàng hoặc quyền truy cập cần được xử lý, CPU phát sinh **page fault** để kernel quyết định cách tiếp tục.

Page fault là một ngoại lệ phần cứng có thể được kernel xử lý bình thường. Ví dụ:

- Trang anonymous chưa có trang vật lý; kernel cấp trang mới và thường zero-fill.
- Trang của file chưa có trong RAM; kernel có thể đọc dữ liệu vào page cache.
- Trang anonymous đã bị swap ra; kernel cần đưa dữ liệu từ swap trở lại.
- Trang COW đang được chia sẻ; thao tác ghi cần một bản sao riêng.
- Chương trình truy cập địa chỉ không hợp lệ hoặc vi phạm quyền; kernel có thể gửi `SIGSEGV` hoặc tín hiệu/lỗi tương ứng.

Vì vậy, nhìn thấy page fault trong bộ đếm không có nghĩa chương trình bị crash. Nhiều page fault là một phần bình thường của demand paging và quản lý bộ nhớ ảo.

### Minor fault và major fault

Trên Linux, thống kê thường phân biệt:

- **Minor page fault:** kernel xử lý fault mà không cần chờ đọc dữ liệu từ thiết bị lưu trữ. Ví dụ: cấp trang zero-fill, thiết lập ánh xạ đã có dữ liệu trong RAM hoặc xử lý COW khi trang nguồn đang resident.
- **Major page fault:** việc xử lý fault cần I/O để lấy dữ liệu, thường là đọc trang từ file hoặc swap. Thao tác có thể phải chờ thiết bị hoặc backend lưu trữ.

Minor fault vẫn tiêu tốn CPU và có thể cần cấp phát trang, cập nhật page table hoặc sao chép dữ liệu. Major fault thường có độ trễ lớn hơn vì có I/O, nhưng cách hạch toán cụ thể phụ thuộc kernel và loại backing store.

### Page fault khác segmentation fault

Một write fault trên trang COW có thể được kernel xử lý: kernel sao chép trang, cập nhật page table và chạy lại lệnh ghi. Nếu chương trình ghi vào vùng `PROT_READ` không có cơ chế COW hợp lệ, hoặc truy cập địa chỉ không được ánh xạ, kernel có thể gửi `SIGSEGV`. Một page fault vì thế có thể được giải quyết thành công hoặc trở thành lỗi quan sát được ở ứng dụng.

## 3. Copy-on-write sau `fork()`

`fork()` tạo tiến trình con với không gian địa chỉ logic ban đầu giống cha. Nếu kernel sao chép ngay mọi trang vật lý, chi phí tạo tiến trình sẽ lớn, đặc biệt khi cha có nhiều dữ liệu nhưng con chỉ cần đọc hoặc thay một phần nhỏ.

Với COW, kernel cho cha và con cùng tham chiếu các trang vật lý ban đầu. Các page table entry được thiết lập để ngăn ghi trực tiếp vào trang còn chia sẻ. Khi một tiến trình ghi vào trang đó:

1. CPU phát sinh page fault do thao tác ghi không được phép trên ánh xạ hiện tại.
2. Kernel xác định đây là trường hợp COW hợp lệ.
3. Kernel cấp một trang vật lý mới cho tiến trình ghi.
4. Nội dung trang cũ được sao chép sang trang mới.
5. Page table của tiến trình ghi được cập nhật sang trang riêng với quyền phù hợp.
6. Lệnh ghi được thực hiện lại và tiếp tục bình thường.

Tiến trình còn lại tiếp tục dùng trang gốc. Nếu con chỉ đọc, không cần tạo bản sao chỉ vì thao tác đọc. Nếu con ghi vào 10% số trang, COW chủ yếu tạo bản sao cho những trang được ghi đó.

### Ví dụ trực quan

Giả sử cha đã ghi dữ liệu vào ba trang A, B và C trước `fork()`:

```text
Ngay sau fork:
Parent page table ──┐
                    ├──> Trang A (vật lý)
Child page table ───┘

Parent page table ──┐
                    ├──> Trang B (vật lý)
Child page table ───┘

Parent page table ──┐
                    ├──> Trang C (vật lý)
Child page table ───┘

Sau khi child ghi vào B:
Parent ───────────────> Trang B gốc
Child  ───────────────> Bản sao B'
```

Sơ đồ đơn giản hóa các tham chiếu; chi tiết page table, quyền và đồng bộ TLB tùy kiến trúc. COW giúp tiết kiệm bộ nhớ khi dữ liệu chủ yếu được đọc hoặc ít thay đổi, nhưng nếu cả hai tiến trình ghi hầu hết trang, kernel cuối cùng vẫn phải tạo các bản sao.

### COW không áp dụng giống nhau cho mọi mapping

Vùng `MAP_PRIVATE` có ngữ nghĩa copy-on-write khi thay đổi riêng. Vùng `MAP_SHARED` được thiết kế để các tiến trình nhìn thấy cập nhật chung theo quy tắc chia sẻ; ghi vào vùng này không tạo bản sao COW theo cùng cách. Các mapping đặc biệt, shared memory, huge pages và trang được pin có thể có hành vi riêng.

## 4. Chương trình C quan sát COW

Chương trình dưới đây dùng 64 MiB để thí nghiệm tương đối nhỏ. Nó ghi vào mỗi trang trước `fork()`, chờ 10 giây sau khi tạo con, rồi con ghi lại từng trang và in chênh lệch page fault. Sau khi ghi, con chờ 15 giây để ta đọc `/proc`.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    const size_t length = 64UL * 1024 * 1024;
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }

    volatile unsigned char *region = mmap(
        NULL, length, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (region == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    size_t pages = 0;
    for (size_t offset = 0; offset < length; offset += (size_t)page_size) {
        region[offset] = 1;
        pages++;
    }

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap((void *)region, length);
        return 1;
    }

    if (pid == 0) {
        struct rusage before, after;

        sleep(10); /* Thời gian quan sát hai tiến trình trước khi child ghi. */

        if (getrusage(RUSAGE_SELF, &before) == -1) {
            perror("getrusage before");
            _exit(2);
        }

        for (size_t offset = 0; offset < length; offset += (size_t)page_size) {
            region[offset] = (unsigned char)(region[offset] + 1);
        }

        if (getrusage(RUSAGE_SELF, &after) == -1) {
            perror("getrusage after");
            _exit(3);
        }

        printf("child pid=%ld, pages=%zu\n", (long)getpid(), pages);
        printf("minor faults delta=%ld\n", after.ru_minflt - before.ru_minflt);
        printf("major faults delta=%ld\n", after.ru_majflt - before.ru_majflt);
        fflush(stdout);

        sleep(15); /* Thời gian quan sát sau khi child đã ghi các trang. */
        _exit(0);
    }

    printf("parent pid=%ld, child pid=%ld, page_size=%ld, pages=%zu\n",
           (long)getpid(), (long)pid, page_size, pages);
    printf("Child waits 10 seconds before writing, then stays alive 15 seconds.\n");
    fflush(stdout);

    int status;
    pid_t result;
    do {
        result = waitpid(pid, &status, 0);
    } while (result == -1 && errno == EINTR);

    if (result == -1) {
        perror("waitpid");
        munmap((void *)region, length);
        return 1;
    }

    munmap((void *)region, length);
    if (WIFEXITED(status)) {
        printf("child exit status=%d\n", WEXITSTATUS(status));
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        printf("child terminated by signal=%d\n", WTERMSIG(status));
    }
    return 1;
}
```

Biên dịch trên Linux:

```bash
cc -O2 -Wall -Wextra cow_demo.c -o cow_demo
./cow_demo
```

Chương trình chỉ ghi một byte trên mỗi trang. Từ `page_size` và `pages`, ta biết gần đúng số trang được chạm đến. Với trang 4 KiB và vùng 64 MiB, số trang thường là 16.384. Nếu hệ thống dùng kích thước trang cơ bản khác, con số sẽ thay đổi.

Chạy chương trình trong VM hoặc môi trường thử nghiệm có đủ RAM. Không tăng vùng nhớ quá lớn trên máy dùng chung hoặc production; cấp phát và chạm vào vùng anonymous có thể gây reclaim hoặc OOM.

## 5. Quan sát hai giai đoạn trước và sau COW

Khi chạy chương trình, nó in PID cha và PID con. Dùng hai PID đó trong các lệnh sau. Đường dẫn `/proc` và các trường thống kê dưới đây dành cho Linux.

### Giai đoạn A: sau fork, trước khi con ghi

Trong khoảng 10 giây đầu, child đang ngủ và chưa ghi vào vùng nhớ. Đọc số liệu của cả cha và con:

```bash
cat /proc/PARENT_PID/smaps_rollup
cat /proc/CHILD_PID/smaps_rollup
```

Thay `PARENT_PID` và `CHILD_PID` bằng PID thực tế. Có thể xem nhanh các trường chính:

```bash
grep -E 'VmRSS|RssAnon|RssFile|VmSwap' /proc/PARENT_PID/status
grep -E 'VmRSS|RssAnon|RssFile|VmSwap' /proc/CHILD_PID/status
```

Ngay sau `fork()`, hai tiến trình có thể đều hiển thị RSS đáng kể vì RSS tính các trang resident được ánh xạ vào từng tiến trình. Tuy nhiên, nhiều trang đang được chia sẻ. PSS phân bổ phần trang chia sẻ theo tỷ lệ giữa các tiến trình, nên thường phản ánh tổng bộ nhớ vật lý công bằng hơn khi so sánh.

Trong `smaps_rollup`, chú ý:

- `Rss`: tổng dung lượng trang resident được ánh xạ.
- `Pss`: proportional set size; trang chia sẻ được chia phần giữa các tiến trình.
- `Shared_Clean` và `Shared_Dirty`: trang chia sẻ sạch/dirty.
- `Private_Clean` và `Private_Dirty`: trang chỉ thuộc riêng tiến trình.
- `Anonymous`: lượng bộ nhớ anonymous được ánh xạ.
- `Swap` và `SwapPss`: thông tin trang đang ở swap, nếu có.

Các giá trị là thống kê kernel tại thời điểm đọc; việc cập nhật và cách tính có thể chịu ảnh hưởng của kernel, THP và hoạt động đồng thời.

Nếu kernel không cung cấp `smaps_rollup`, có thể đọc `/proc/PID/smaps` và tổng hợp các mapping cần quan tâm. Việc đọc `smaps` có thể tốn chi phí hơn trên tiến trình có rất nhiều mapping.

### Giai đoạn B: sau khi con ghi

Sau 10 giây, child ghi vào từng trang, in số fault rồi ngủ thêm 15 giây. Khi thấy dòng `minor faults delta=...`, đọc lại `smaps_rollup` của cả hai tiến trình.

Kết quả thường có xu hướng:

- RSS của từng tiến trình có thể vẫn gần với giai đoạn trước, vì mỗi tiến trình đều ánh xạ một vùng có cùng kích thước.
- PSS của cha và con tăng tổng cộng vì nhiều trang trước đây được chia sẻ nay đã thành hai bản riêng.
- `Private_Dirty` của child tăng khi các trang COW được tạo và ghi.
- Minor fault của child tăng đáng kể do các write fault được xử lý bằng COW.
- Major fault thường thấp hoặc bằng 0 trong thí nghiệm này vì các trang anonymous đã resident và không cần đọc từ thiết bị lưu trữ.

Không kỳ vọng số minor fault bằng chính xác số trang. Stack, thư viện, page table, THP, kernel và các thao tác phụ đều có thể ảnh hưởng số đếm. Nếu THP được dùng, một fault có thể xử lý vùng lớn hơn trang cơ bản hoặc kernel có thể split huge page.

## 6. Đo page fault bằng các công cụ khác

### `getrusage()`

Chương trình dùng `getrusage(RUSAGE_SELF, ...)` để lấy số `ru_minflt` và `ru_majflt`. Lấy hai snapshot trước/sau một đoạn công việc rồi tính chênh lệch giúp tập trung vào giai đoạn cần đo. Đây là cách đo trong tiến trình và không cần quyền quản trị.

`RUSAGE_CHILDREN` có ý nghĩa khác: nó cung cấp tài nguyên đã được thu nhận từ các tiến trình con đã kết thúc và được chờ. Không nhầm nó với số liệu của tiến trình đang chạy.

### `/usr/bin/time -v`

Có thể chạy:

```bash
/usr/bin/time -v ./cow_demo
```

GNU `time` thường hiển thị số minor page faults, major page faults và maximum resident set size. Số liệu là tổng quan cho lệnh được đo theo cách công cụ thu thập; nếu cần phân biệt cha/con hoặc từng giai đoạn, dùng `getrusage()` trong chương trình hoặc quan sát PID riêng.

### `perf stat`

Trên hệ thống hỗ trợ các event tương ứng:

```bash
perf stat -e page-faults,minor-faults,major-faults ./cow_demo
```

Tên event và quyền truy cập phụ thuộc phiên bản `perf`, kernel và chính sách `perf_event_paranoid`. Nếu một event không được hỗ trợ, xem `perf list` để tìm event khả dụng. Đo tổng tiến trình không thay thế việc phân tích riêng từng PID.

### Theo dõi liên tục

```bash
pidstat -r -p PARENT_PID 1
pidstat -r -p CHILD_PID 1
vmstat 1
```

`pidstat -r` có thể hiển thị RSS và tốc độ page fault của tiến trình theo chu kỳ. `vmstat 1` cho cái nhìn hệ thống như bộ nhớ khả dụng, swap in/out và số tiến trình chờ. Cần phân biệt fault của một tiến trình với áp lực bộ nhớ toàn máy.

## 7. RSS, PSS và vì sao một con số không đủ

Các công cụ thường hiển thị nhiều loại bộ nhớ:

| Chỉ số | Ý nghĩa | Giới hạn khi diễn giải |
|---|---|---|
| VSZ/VmSize | Không gian địa chỉ ảo được ánh xạ hoặc dành chỗ | Không đồng nghĩa lượng RAM đang dùng |
| RSS/VmRSS | Trang resident đang được ánh xạ vào tiến trình | Có thể đếm trang chia sẻ trong RSS của nhiều tiến trình |
| PSS | Trang chia sẻ được chia tỷ lệ giữa các tiến trình | Là ước lượng kế toán, cần xem đúng thời điểm và mapping |
| Private_* | Trang chỉ được tiến trình đó ánh xạ theo phân loại smaps | Có thể thay đổi do COW, reclaim và mapping |
| Shared_* | Trang được chia sẻ với mapping khác | Không nhất thiết tất cả mapping đều thuộc cùng ứng dụng |
| VmSwap/SwapPss | Trang của tiến trình được tính đang ở swap | Cách hiển thị phụ thuộc kernel và loại mapping |

Ngay sau `fork()`, RSS của cha và con có thể trông như hai vùng nhớ lớn riêng biệt dù vật lý đang chia sẻ. PSS giúp tránh cộng đôi toàn bộ trang chia sẻ. Sau khi con ghi, các trang tách ra làm tổng PSS tăng vì hệ thống cần giữ hai bản dữ liệu.

Với ứng dụng thực tế, không nên chỉ nhìn RSS để kết luận COW có tiết kiệm bộ nhớ hay không. Hãy xem PSS, private/shared pages, số fault, swap và thời gian chạy.

## 8. Áp lực bộ nhớ là gì?

**Memory pressure** xuất hiện khi nhu cầu dùng RAM vượt khả năng đáp ứng thoải mái của hệ thống hoặc một memory cgroup. Kernel phải thu hồi trang có thể reclaim, ghi dữ liệu dirty, swap trang anonymous nếu được phép hoặc trì hoãn tiến trình để tìm thêm bộ nhớ.

Không phải mọi RAM đang dùng đều là vấn đề. Linux tận dụng RAM trống làm page cache và cache có thể được thu hồi khi ứng dụng cần. `MemAvailable` thường hữu ích hơn chỉ số `MemFree` khi đánh giá khả năng đáp ứng yêu cầu cấp phát.

### Các loại trang và khả năng reclaim

- **File-backed clean pages:** có thể bỏ khỏi RAM và đọc lại từ file khi cần.
- **File-backed dirty pages:** cần writeback trước khi có thể bỏ an toàn.
- **Anonymous pages:** dữ liệu không có bản sao file trực tiếp; có thể cần swap nếu hệ thống bật và chính sách cho phép.
- **Kernel memory/slab:** một phần có thể reclaim, phần khác bị giữ bởi cấu trúc kernel hoặc đang được sử dụng.
- **Pinned pages:** trang bị pin cho DMA hoặc mục đích đặc biệt có thể khó hoặc không thể reclaim cho đến khi được unpin.

Khi áp lực tăng, kernel có thể reclaim page cache, swap anonymous pages, compact bộ nhớ hoặc trì hoãn cấp phát. Nếu không thể đáp ứng, hệ thống có thể kích hoạt OOM killer hoặc OOM handling trong cgroup.

### Áp lực bộ nhớ và COW

COW tránh sao chép trang không bị ghi. Nhưng khi child ghi vào nhiều trang, kernel cần cấp trang mới và sao chép dữ liệu. Nếu RAM đang căng, các lần COW có thể tốn thời gian hơn vì phải reclaim trang khác, chờ cấp phát hoặc đưa trang từ swap về. Trong trường hợp cực đoan, cấp phát có thể thất bại hoặc một tiến trình bị OOM killer kết thúc.

Nếu trang nguồn đã bị swap out, thao tác ghi có thể cần đưa dữ liệu về trước khi tạo bản sao; khi đó fault có thể liên quan I/O và được tính là major tùy đường xử lý. Vì vậy, cùng một chương trình COW có thể có nhiều minor fault trên máy đủ RAM nhưng độ trễ cao hơn khi memory pressure xuất hiện.

## 9. Quan sát áp lực bộ nhớ trên Linux

### Thống kê toàn hệ thống

```bash
free -h
grep -E 'MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|SwapFree' /proc/meminfo
vmstat 1
```

- `MemAvailable` ước lượng bộ nhớ có thể cấp phát cho ứng dụng mà không cần swap mạnh.
- `si` và `so` trong `vmstat` thể hiện swap in và swap out theo chu kỳ.
- `r` và `b` giúp quan sát tiến trình runnable và blocked.
- Cache lớn không tự động đồng nghĩa máy thiếu RAM; cần xem khả năng reclaim và latency.

### Pressure Stall Information (PSI)

Linux cung cấp PSI để đo thời gian tác vụ bị stall do thiếu tài nguyên:

```bash
cat /proc/pressure/memory
```

Các dòng `some` và `full` biểu diễn thời gian bị stall do áp lực bộ nhớ: `some` ghi nhận khoảng thời gian có ít nhất một tác vụ không-idle bị stall; `full` ghi nhận khoảng thời gian tất cả tác vụ không-idle trong phạm vi đo đều bị stall đồng thời. Các trường `avg10`, `avg60`, `avg300` là trung bình theo cửa sổ thời gian, còn `total` là thời gian tích lũy. PSI giúp phát hiện áp lực có ảnh hưởng đến tiến trình, ngay cả khi máy chưa hết RAM hoàn toàn.

### Kernel log và OOM

Nếu tiến trình bất ngờ bị kết thúc do thiếu bộ nhớ, có thể kiểm tra log kernel theo quyền hệ thống:

```bash
dmesg -T | grep -i -E 'out of memory|oom-kill|killed process'
```

Log có thể bị giới hạn bởi quyền, journald hoặc chính sách bảo mật. Trong container, OOM ở cgroup có thể giết tiến trình bên trong mà không làm toàn host hết RAM; cần kiểm tra cgroup events thay vì chỉ dựa vào `free -h` trên host.

## 10. Memory cgroup v2: giới hạn và quan sát theo nhóm

Một máy có thể còn RAM nhưng một container hoặc service vẫn chạm giới hạn bộ nhớ riêng. Linux cgroup v2 cung cấp bộ điều khiển memory để theo dõi và giới hạn nhóm tiến trình.

Trong thư mục cgroup áp dụng cho tiến trình, các file thường gặp:

| File | Nội dung |
|---|---|
| `memory.current` | Lượng bộ nhớ hiện tại của cgroup và các descendant theo cách tính của controller |
| `memory.high` | Ngưỡng áp lực; vượt ngưỡng có thể kích hoạt reclaim/throttling |
| `memory.max` | Giới hạn cứng; nếu không thể reclaim để đáp ứng, OOM handling có thể xảy ra trong cgroup |
| `memory.swap.current` | Lượng swap hiện dùng bởi cgroup |
| `memory.swap.max` | Giới hạn swap của cgroup |
| `memory.events` | Bộ đếm sự kiện như `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Phân loại sử dụng như anonymous, file cache, kernel và slab |
| `memory.pressure` | PSI cho áp lực bộ nhớ của cgroup |

Đường dẫn cgroup thực tế phụ thuộc mount namespace, systemd, container runtime và quyền truy cập. Xác định cgroup của tiến trình bằng:

```bash
cat /proc/PID/cgroup
```

Sau đó tìm thư mục tương ứng dưới mountpoint cgroup v2, thường là `/sys/fs/cgroup`, rồi đọc các file memory ở thư mục đó. Trong container, đường dẫn hiển thị có thể đã được namespace hóa; không giả định thư mục gốc luôn là cgroup của tiến trình.

### Phân biệt `memory.high` và `memory.max`

- Vượt `memory.high` khiến cgroup chịu reclaim và throttling để giảm sử dụng; đây là cơ chế tạo áp lực có kiểm soát, không phải giới hạn cứng trực tiếp gây OOM.
- Vượt `memory.max` và không thể thu hồi đủ bộ nhớ có thể dẫn đến OOM handling trong cgroup.

Đây là công cụ hữu ích để kiểm tra memory pressure mà không cần làm cạn RAM toàn máy. Tuy vậy, việc thay đổi cgroup limit cần quyền quản trị hoặc cấu hình của runtime; bài thực hành chỉ yêu cầu quan sát các giá trị hiện có.

## 11. Thực hành tích hợp theo từng bước

Thực hiện trong VM hoặc container thử nghiệm có giới hạn tài nguyên phù hợp. Không cố tình làm cạn RAM của máy dùng chung.

### Bước 1: ghi nhận cấu hình nền

```bash
getconf PAGESIZE
free -h
grep -E 'MemTotal|MemAvailable|SwapTotal|SwapFree' /proc/meminfo
cat /proc/pressure/memory
```

Ghi lại kích thước trang, RAM khả dụng, swap và PSI trước thí nghiệm.

### Bước 2: biên dịch và chạy chương trình

```bash
cc -O2 -Wall -Wextra cow_demo.c -o cow_demo
./cow_demo
```

Ghi lại PID cha, PID con, kích thước trang, số trang và chênh lệch minor/major fault mà child in ra.

### Bước 3: quan sát khi trang còn chia sẻ

Trong 10 giây đầu sau khi chương trình in PID, đọc `smaps_rollup` của cha và con. So sánh RSS, PSS, Shared và Private. Dự đoán phần lớn vùng anonymous vừa chạm được tính là shared giữa hai tiến trình.

### Bước 4: quan sát sau khi child ghi

Khi child in số fault, nó còn sống thêm 15 giây. Đọc lại `smaps_rollup`. So sánh PSS và `Private_Dirty` với giai đoạn trước. Xem số minor fault tăng bao nhiêu và major fault có thay đổi không.

### Bước 5: đo bằng công cụ hệ thống

Chạy lại trong các lượt riêng với `/usr/bin/time -v`, `perf stat` hoặc `pidstat -r`. Mỗi công cụ đo ở một phạm vi khác nhau; ghi rõ công cụ, PID, thời điểm và workload để so sánh.

### Bước 6: quan sát memory pressure

Đọc `memory.current`, `memory.high`, `memory.max`, `memory.events`, `memory.stat` và `memory.pressure` của cgroup nếu có quyền. Nếu môi trường đã được cấu hình giới hạn, quan sát khi chạy chương trình có working set gần ngưỡng. Không tự ý giảm giới hạn hoặc chạy tải đủ lớn để kích hoạt OOM trên máy đang phục vụ công việc khác.

### Bảng ghi kết quả

| Giai đoạn | RSS cha/con | PSS cha/con | Private_Dirty | Minor faults | Major faults | Ghi chú |
|---|---|---|---|---|---|---|
| Sau khi chạm trang, trước fork | Ghi số đo | Chưa có con | Ghi số đo | Ghi số đo | Ghi số đo | Cha sở hữu trang anonymous |
| Sau fork, trước child write | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Trang chủ yếu được chia sẻ |
| Sau child write | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | COW tạo trang riêng cho child |
| Khi có memory pressure | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Theo dõi reclaim, swap và PSI |

Không điền số liệu giả định vào bảng. Hãy ghi kết quả từ lần chạy thực tế và lưu lại cấu hình kernel, kích thước trang, trạng thái THP và giới hạn cgroup để người khác có thể tái lập.

## 12. Cách diễn giải kết quả

Một kết quả hợp lý thường có các đặc điểm:

- Trước `fork()`, lần đầu ghi từng trang có thể tạo nhiều minor fault do demand allocation/zero-fill.
- `fork()` tạo thêm page table và chia sẻ trang; không nhất thiết sao chép ngay toàn bộ dữ liệu vật lý.
- Sau `fork()` nhưng trước khi ghi, RSS của mỗi tiến trình có thể lớn trong khi PSS chia phần trang chung.
- Khi child ghi vào từng trang, minor fault tăng vì kernel xử lý COW; `Private_Dirty` và tổng PSS có xu hướng tăng.
- Major fault thường không tăng nhiều trong bài COW cơ bản vì dữ liệu đã resident.
- Khi áp lực bộ nhớ tăng, reclaim, swap và PSI có thể tăng; thời gian thao tác có thể dài hơn dù số lượng byte ghi không đổi.

Nếu kết quả khác dự đoán, kiểm tra:

- Chương trình có thực sự ghi vào từng trang hay compiler đã loại bỏ thao tác? Dùng `volatile` và xác nhận số trang.
- Kernel có dùng THP hoặc kích thước trang khác không?
- Có tiến trình khác đang tạo áp lực bộ nhớ không?
- Mapping có phải `MAP_PRIVATE` anonymous như ví dụ không?
- Số liệu đang lấy ở đúng khoảng thời gian trước/sau child write không?
- Công cụ đang đếm fault của cha, con hay toàn lệnh?
- Cgroup hoặc container có giới hạn bộ nhớ/swap riêng không?

## 13. Phân biệt COW, demand paging và swap

Ba cơ chế có thể cùng xuất hiện nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Khi nào xảy ra? | Công việc kernel thực hiện |
|---|---|---|
| Demand paging | Trang được truy cập lần đầu hoặc chưa resident | Tạo/đọc trang và thiết lập page table |
| Copy-on-write | Tiến trình ghi vào trang đang chia sẻ theo COW | Cấp trang riêng, sao chép dữ liệu và cập nhật ánh xạ |
| Swap-in | Tiến trình truy cập trang anonymous đã bị swap ra | Đọc trang từ swap trở lại RAM và cập nhật ánh xạ |

Demand paging có thể tạo minor fault nếu trang được tạo zero-fill hoặc dữ liệu đã có trong RAM; có thể tạo major fault nếu cần đọc file. COW thường tạo minor fault nếu trang nguồn đang resident, nhưng có thể gặp I/O nếu dữ liệu liên quan không còn resident. Swap-in thường cần I/O và có thể được tính là major fault.

## 14. Các đánh đổi và tối ưu liên quan

### COW tiết kiệm bộ nhớ khi nào?

COW hữu ích khi tiến trình con đọc phần lớn dữ liệu được kế thừa, chẳng hạn `fork()` rồi nhanh chóng `exec()` chương trình mới. Nhiều trang có thể được bỏ qua hoặc dùng chung cho đến khi thay đổi. Nếu cả cha và con ghi gần như toàn bộ vùng nhớ, lợi ích giảm vì kernel phải tạo nhiều bản sao.

### THP và kích thước trang

Transparent Huge Pages có thể ánh xạ vùng lớn bằng trang lớn, giảm áp lực TLB và số mục page table. Nhưng kích thước COW và số fault quan sát được có thể khác so với trang cơ bản. Kernel có thể split huge page hoặc sao chép ở granularity lớn hơn tùy trường hợp. Khi phân tích, kiểm tra `AnonHugePages` trong `smaps` hoặc cấu hình THP nếu cần.

### Overcommit và cấp phát lười

`mmap()` hoặc `malloc()` thành công không nhất thiết có nghĩa toàn bộ RAM vật lý đã được cấp ngay. Linux có thể overcommit và chỉ cấp trang khi chương trình chạm đến. Vì vậy, đo sau lời gọi cấp phát nhưng trước khi ghi có thể cho thấy VSZ tăng mà RSS chưa tăng tương ứng.

### Tránh tối ưu theo một con số

Giảm minor fault không luôn đồng nghĩa chương trình nhanh hơn; có thể đánh đổi bằng bộ nhớ lớn hơn. Giảm RSS có thể làm tăng page fault nếu working set liên tục bị reclaim. Tăng page size có thể giảm TLB miss nhưng làm tăng lãng phí hoặc chi phí COW. Hãy đo latency, throughput, PSS, swap, PSI và fault cùng nhau.

## 15. Lỗi thường gặp khi thực hành

**Cho rằng `mmap()` đã cấp toàn bộ RAM.** Ánh xạ địa chỉ ảo có thể được thiết lập trước; trang vật lý thường được cấp khi chạm đến.

**Cho rằng `fork()` sao chép toàn bộ vùng nhớ ngay lập tức.** Kernel thường dùng COW để trì hoãn sao chép đến lần ghi đầu tiên.

**Cho rằng mọi page fault đều là lỗi.** Demand paging và COW tạo page fault hợp lệ được kernel xử lý.

**Cho rằng minor fault không tốn chi phí.** Minor fault không cần I/O lưu trữ nhưng vẫn cần xử lý kernel, cập nhật page table hoặc sao chép trang.

**Cho rằng major fault luôn là lỗi phần cứng.** Major fault là cách thống kê fault cần I/O để xử lý; nó có thể là hành vi bình thường khi nạp file hoặc swap.

**Cho rằng RSS của cha và con cộng lại là lượng RAM vật lý thực tế.** Trang chia sẻ có thể bị tính trong RSS của cả hai; PSS hữu ích hơn để phân bổ.

**Cho rằng mọi COW fault đều bằng một trang 4 KiB.** THP và kích thước trang của kiến trúc có thể thay đổi granularity.

**Cho rằng `free` thấp luôn đồng nghĩa sắp OOM.** Linux dùng RAM làm cache; cần xem `MemAvailable`, PSI, swap, reclaim và giới hạn cgroup.

**Cho rằng OOM chỉ xảy ra khi toàn host hết RAM.** Memory cgroup có thể kích hoạt OOM trong một nhóm tiến trình dù host vẫn còn bộ nhớ.

## 16. Quy trình điều tra khi ứng dụng tăng bộ nhớ bất thường

Khi một service tăng RSS hoặc chậm do memory pressure, hãy lần theo quy trình:

1. **Xác định phạm vi:** một tiến trình, một container/cgroup hay toàn host?
2. **Xem mapping:** kiểm tra `/proc/PID/maps`, `smaps` hoặc `smaps_rollup` để phân loại anonymous, file-backed, shared và private.
3. **Đo fault:** dùng `getrusage()`, `pidstat`, `perf` hoặc `/usr/bin/time -v`; tách minor và major.
4. **Kiểm tra fork/COW:** xác định có tạo tiến trình con sau khi giữ vùng nhớ lớn không và con ghi bao nhiêu trang.
5. **Kiểm tra reclaim/swap:** xem `vmstat`, `/proc/meminfo`, `VmSwap` và cgroup memory stats.
6. **Đo PSI:** xác định tiến trình có bị stall do áp lực bộ nhớ không.
7. **Kiểm tra giới hạn:** đọc `memory.high`, `memory.max`, `memory.events` của cgroup tương ứng.
8. **Đối chiếu thời gian:** ghép sự kiện page fault, I/O và scheduler với latency ứng dụng.
9. **Thử thay đổi trong môi trường kiểm soát:** giảm working set, điều chỉnh cách tạo worker hoặc giới hạn bộ nhớ rồi đo lại.

Mục tiêu là xác định liệu vấn đề đến từ cấp phát lần đầu, COW sau fork, working set vượt RAM, swap, giới hạn cgroup hay một nguyên nhân khác. Không nên tắt swap, thay THP hoặc thay giới hạn bộ nhớ trên production chỉ dựa vào một lần đo.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `fork()` có thể tạo tiến trình con nhanh hơn việc sao chép toàn bộ RAM ngay lập tức?
2. Nếu child chỉ đọc các trang được kế thừa, vì sao COW thường không cần tạo bản sao dữ liệu?
3. Vì sao một write fault trên trang COW có thể được xử lý mà không gửi `SIGSEGV`?
4. Tại sao minor fault có thể tăng mạnh trong thí nghiệm nhưng major fault vẫn gần bằng 0?
5. Vì sao RSS của cha và con có thể cộng thành một con số lớn hơn lượng RAM vật lý mà vùng dữ liệu thực sự chiếm?
6. PSS thay đổi như thế nào khi trang chia sẻ được tách thành hai trang riêng?
7. `memory.high` khác `memory.max` ở điểm nào?
8. Vì sao `MemAvailable` và PSI thường hữu ích hơn chỉ nhìn `MemFree`?
9. Một major page fault có nhất thiết là lỗi ứng dụng không? Giải thích.
10. Nếu COW làm tăng PSS và minor fault, điều đó có đủ để kết luận `fork()` là nguyên nhân duy nhất gây chậm không?

### Gợi ý trả lời

- COW trì hoãn sao chép đến khi có ghi, nhờ đó các trang chỉ đọc có thể được chia sẻ.
- Read không vi phạm quyền COW; write kích hoạt fault để kernel tạo bản sao.
- COW trên trang resident thường được xử lý bằng cấp phát/copy trong RAM nên là minor fault.
- RSS tính trang chia sẻ cho từng tiến trình; PSS chia phần trang chia sẻ theo tỷ lệ.
- `memory.high` tạo áp lực reclaim/throttling; `memory.max` là giới hạn cứng có thể dẫn đến OOM khi không thể thu hồi đủ.
- Major fault có thể là hoạt động demand paging hoặc swap-in bình thường; cần xem nguyên nhân và độ trễ.
- Cần đối chiếu working set, swap, PSI, I/O, scheduler và workload trước khi quy kết nguyên nhân hiệu năng.

## Ghi nhớ

Page fault là cơ chế để kernel xử lý ánh xạ bộ nhớ chưa sẵn sàng hoặc quyền truy cập cần thay đổi; nó không mặc định là lỗi chương trình. Minor fault thường được giải quyết không cần I/O lưu trữ, còn major fault thường cần đọc dữ liệu từ file hoặc swap. Sau `fork()`, copy-on-write cho phép cha và con chia sẻ trang cho đến khi một bên ghi; write fault hợp lệ khiến kernel tạo bản sao riêng và cập nhật page table. RSS có thể đếm trang chia sẻ ở nhiều tiến trình, trong khi PSS phân bổ phần dùng chung. Khi bộ nhớ chịu áp lực, kernel reclaim page cache, swap anonymous pages, trì hoãn cấp phát hoặc kích hoạt OOM theo phạm vi host/cgroup. Muốn hiểu đúng hành vi, hãy kết hợp số fault, RSS/PSS, swap, PSI, cgroup events và thời gian thực thi trong một thí nghiệm có kiểm soát.
