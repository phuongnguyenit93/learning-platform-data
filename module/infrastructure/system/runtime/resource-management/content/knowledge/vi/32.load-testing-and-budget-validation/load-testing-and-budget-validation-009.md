# Kiểm thử thiếu CPU, thiếu bộ nhớ, hết descriptor và hết đĩa

## 1. Mục tiêu của kiểm thử cạn tài nguyên

Một dịch vụ có thể hoạt động bình thường ở tải trung bình nhưng thất bại khi một tài nguyên tiến gần giới hạn. CPU bị tranh chấp làm thread runnable phải chờ; memory pressure khiến GC chạy dày hoặc kernel thu hồi trang; file descriptor cạn làm socket và file mới không mở được; filesystem đầy khiến log, upload hoặc thao tác ghi dữ liệu thất bại.

Kiểm thử cạn tài nguyên chủ động tạo áp lực có kiểm soát để xác nhận bốn điều:

1. Ứng dụng biểu hiện thế nào khi tài nguyên gần hoặc chạm giới hạn.
2. Metric, log, trace và alert có nhận ra đúng loại pressure hay không.
3. Admission control, timeout, backpressure và graceful degradation có bảo vệ phần chức năng quan trọng hay không.
4. Khi áp lực được gỡ, ứng dụng có phục hồi và giải phóng tài nguyên đúng vòng đời hay không.

Mục tiêu không phải làm hệ thống chết. Mục tiêu là tìm ngưỡng vận hành an toàn, xác nhận hành vi khi thiếu tài nguyên và phát hiện lỗi cleanup trước khi sự cố xảy ra ở production.

Bài này tập trung vào CPU starvation, memory pressure, file descriptor exhaustion và disk exhaustion. Các phép thử phải được chạy trong môi trường cô lập có quota, có giới hạn thời gian và có cách dừng/cleanup đã chuẩn bị trước.

## 2. Phạm vi và nguyên tắc an toàn

### 2.1. Chọn môi trường thử nghiệm

Ưu tiên theo thứ tự:

- Local container hoặc disposable VM có resource limit.
- Staging có traffic tổng hợp, dependency riêng và dung lượng được cấp.
- Một canary nhỏ có lịch thử nghiệm, người trực và rollback rõ ràng.

Không chạy phép thử cố ý làm cạn CPU, memory, descriptor hoặc disk trên host production dùng chung. Không ghi file thử nghiệm vào filesystem root, thư mục log thật, volume dữ liệu thật hoặc mount dùng chung với workload khác.

Mỗi test cần có owner và cửa sổ thử nghiệm, target process/container/volume được xác định rõ, CPU/memory/FD/disk quota tối đa, thời lượng và điều kiện dừng, lệnh cleanup, dashboard cùng người theo dõi và xác nhận không có dữ liệu nghiệp vụ thật bị tác động.

### 2.2. Đặt safety envelope

Trước khi chạy, xác định ngưỡng dừng. Ví dụ:

| Tín hiệu | Điều kiện dừng minh họa |
|---|---|
| User impact | Error rate hoặc p99 vượt ngưỡng thử nghiệm trong 2 cửa sổ liên tiếp |
| CPU | Throttling kéo dài hoặc CPU starvation ảnh hưởng workload khác |
| Memory | Cgroup memory headroom dưới 15–20% hoặc PSI tăng mạnh |
| OOM | Có OOM kill ngoài process thử nghiệm |
| File descriptors | Process khác bắt đầu lỗi open/accept hoặc FD usage vượt ngưỡng test |
| Disk | Volume còn dưới 10% hoặc có write failure ngoài test |
| Dependency | Database, broker hoặc downstream latency vượt safety threshold |

Các ngưỡng là ví dụ, phải được hiệu chỉnh theo SLO và quota thực tế. Có thể dừng sớm hơn nếu phát hiện ảnh hưởng ngoài phạm vi thử nghiệm.

### 2.3. Chuẩn bị lệnh dừng và cleanup

Đặt timeout cho tiến trình gây tải. Lưu PID/container ID và mount path. Với file thử nghiệm, tạo trong thư mục riêng trên volume test và xóa trong trap/finalizer. Với descriptor, giữ danh sách handle và đóng trong finally. Với memory, dừng allocator trước khi chạm hard limit.

Nếu test tool bị kill đột ngột, cần biết resource còn được giữ bởi process nào và có cần xóa file còn sót hay không. Cleanup là một phần của bài test, không phải bước tùy chọn.

### 2.4. Không nhầm test process với target process

Nếu chạy stress tool trong cùng container/cgroup với ứng dụng, quota và memory limit được áp dụng cho tổng nhóm process. Nếu chạy trong container khác, nó có thể không tạo áp lực lên cgroup của ứng dụng trừ khi hai container cùng bị ràng buộc bởi một pod/parent cgroup hoặc cùng cạnh tranh node resource.

Ghi rõ test generator nằm cùng cgroup, cùng pod hay trên máy khác. Nếu muốn kiểm tra ứng dụng phản ứng khi bị giới hạn, phải tạo đúng topology giống môi trường mục tiêu.

## 3. Xây dựng baseline và workload đại diện

Trước khi gây áp lực, chạy tải bình thường và ghi lại baseline. Cần đo ít nhất:

- Request rate, concurrency, p50/p95/p99 latency và error rate.
- CPU usage, CPU quota, throttled periods/time và run queue.
- Heap used, after-GC occupancy, allocation rate, GC pause.
- Process RSS, cgroup memory current/limit, memory PSI và OOM events.
- Số thread, pids current/max và lỗi tạo thread.
- FD count, soft/hard limit và phân bố loại descriptor.
- Socket count/state, connection acquisition latency.
- Disk free bytes, inode free, write latency và filesystem errors.
- Queue depth/age, executor active workers và rejected tasks.
- Downstream latency, connection pool waiters và retry rate.

Chạy ít nhất một workload tương tác và một workload nền nếu hệ thống có cả hai. Giữ request mix, payload size và concurrency đủ gần với traffic thực. Nếu chỉ dùng endpoint health rất nhẹ, kết quả không đại diện cho service.

Lưu baseline theo từng pod/container và theo fleet. Một instance đơn lẻ có thể bão hòa trong khi average toàn fleet vẫn thấp.

## 4. Thiết kế phép thử theo từng giai đoạn

Một test resource exhaustion nên có các pha:

1. **Baseline**: tải bình thường, xác nhận metric ổn định.
2. **Ramp-up**: tăng dần một biến để tìm điểm bắt đầu pressure.
3. **Hold**: giữ tải ở mức đã chọn đủ lâu để quan sát xu hướng.
4. **Stress boundary**: tiến gần giới hạn nhưng không vượt safety envelope.
5. **Mitigation**: giảm tải hoặc bật cơ chế bảo vệ để kiểm tra hiệu quả.
6. **Recovery**: dừng generator, theo dõi queue drain và resource release.
7. **Verification**: xác nhận metric quay về baseline và không có leak còn sót.

Thay đổi một biến chính mỗi lần. Nếu đồng thời tăng CPU load, memory allocation và disk writes, sẽ khó xác định nguyên nhân của symptom. Có thể thực hiện chaos combination ở bài kiểm thử riêng sau khi từng resource đã được hiểu rõ.

Đặt thời lượng ngắn trước, sau đó mới tăng dần. Không dùng một bài test kéo dài không giới hạn để tìm ngưỡng.

## 5. Kiểm thử CPU starvation

### 5.1. CPU saturation và CPU starvation

CPU saturation nghĩa là nhu cầu CPU tiến gần hoặc vượt capacity được cấp. CPU starvation là một số thread/task không nhận đủ CPU time để đáp ứng tiến độ dù chúng có công việc runnable.

Trong container, CPU quota giới hạn lượng CPU time trong một period; cpuset giới hạn CPU mà task được phép chạy; CPU weight/share ảnh hưởng mức phân chia tương đối khi tranh chấp. Usage plateau gần quota cùng throttling tăng là bằng chứng mạnh của quota pressure.

CPU usage cao không tự động chứng minh ứng dụng bị starvation. Cần xem runnable queue, scheduling delay, throttling, request latency và CPU profile.

### 5.2. Chuẩn bị giới hạn CPU

Chạy service trong container có CPU limit đã biết, ví dụ 1 CPU. Xác minh quota/cpuset thực tế từ cgroup, vì cấu hình runtime và ancestor có thể tạo thêm giới hạn.

Dùng một CPU burner trong cùng cgroup test để tạo contention. Nếu dùng stress-ng, giới hạn worker và duration rõ ràng:

    timeout 45s stress-ng --cpu 2 --cpu-load 100 --timeout 40s --metrics-brief

Lệnh trên chỉ là ví dụ cho container thử nghiệm có CPU quota thấp và không có workload khác. Không chạy trên host dùng chung. Nếu stress-ng không có sẵn, dùng workload CPU-bound có thời gian kết thúc rõ ràng và giới hạn số worker.

### 5.3. Kịch bản kiểm thử

- Chạy request workload ở mức baseline.
- Bật CPU burner trong cùng cgroup.
- Tăng dần số worker hoặc tỷ lệ CPU load.
- Giữ mỗi mức trong khoảng ngắn để quan sát.
- Dừng burner khi p99/error/throttling chạm safety threshold.
- Lặp lại với background worker bị giới hạn concurrency để xác nhận phần CPU dành cho request được bảo vệ.

Nếu muốn kiểm tra CPU quota riêng của application, đặt load generator ở máy khác và burner trong cgroup ứng dụng. Nếu muốn kiểm tra node contention, chạy workload cạnh tranh có quota riêng trong môi trường lab và theo dõi node-level CPU pressure.

### 5.4. Metric và dấu hiệu mong đợi

| Metric | Dấu hiệu khi CPU pressure tăng |
|---|---|
| CPU usage | Tiến gần quota hoặc cpuset capacity |
| Throttled periods/time | Delta tăng trong cgroup |
| Runnable threads/run queue | Có công việc chờ được schedule |
| CPU PSI | Thời gian task bị stall vì CPU tăng nếu PSI hỗ trợ |
| Request latency | p95/p99 tăng, throughput không tăng tương ứng |
| Executor queue age | Tăng nếu worker không xử lý kịp |
| GC duration | Có thể tăng nếu GC cũng thiếu CPU |
| CPU profile | Cho biết stack nào đang tiêu thụ CPU |

Không diễn giải throttled-period ratio như phần trăm CPU bị mất. Dùng delta cpu.stat, throttled time, CPU usage và latency cùng nhau.

### 5.5. Tiêu chí pass/fail

Pass khi CPU pressure được phát hiện trước khi SLO bị phá vỡ nghiêm trọng, background concurrency hoặc rate được giảm khi cần, request quan trọng vẫn có capacity dự trữ, queue/rejection có giới hạn và sau khi dừng burner throttling/latency trở về baseline.

Fail nếu request p99 tăng mạnh mà không có alert, thread runnable bị đói CPU kéo dài, hoặc mitigation làm queue/backlog tăng không kiểm soát.

## 6. Kiểm thử memory pressure

### 6.1. Heap exhaustion khác container memory pressure

Heap exhaustion xảy ra khi JVM không thể cấp phát object trong heap theo cấu hình/collector. Container memory pressure xảy ra khi tổng memory được tính cho cgroup tiến gần limit. Hai tình huống không giống nhau.

Container còn phải chứa metaspace, code cache, thread stack, direct buffer, JNI/native allocation, mapped pages, page cache và một số kernel memory. Heap có thể còn trống nhưng container vẫn bị OOM kill.

Ngược lại, một test chỉ làm Java heap đầy bằng cách giữ object tới OutOfMemoryError chưa chắc đã kiểm tra native memory hoặc cgroup accounting.

### 6.2. Chọn loại pressure cần kiểm tra

- **Allocation churn**: tạo nhiều object ngắn hạn, kiểm tra GC frequency/pause và CPU.
- **Retained heap**: giữ object trong collection/cache có giới hạn, kiểm tra live set và hành vi khi gần Xmx.
- **Direct/native pressure**: cấp phát direct buffer hoặc native memory có giới hạn, theo dõi RSS và cgroup.
- **Page-cache pressure**: đọc/ghi file trong volume test để quan sát file-backed memory và reclaim.
- **Cgroup pressure**: đưa tổng memory của test container tới ngưỡng high/max để quan sát reclaim, PSI và OOM handling.

Mỗi loại cần phép thử riêng và giới hạn cụ thể. Không dùng một bài heap allocation để kết luận mọi dạng memory pressure đều được xử lý.

### 6.3. Kịch bản memory pressure trong container

Giả sử container test có memory limit 512 MiB. Một bài test có thể dùng stress-ng với lượng cấp phát cố định thấp hơn limit, chẳng hạn 256 MiB, trong thời gian ngắn:

    timeout 35s stress-ng --vm 1 --vm-bytes 256M --vm-keep --timeout 30s --metrics-brief

Chỉ chạy khi container thực sự có memory limit 512 MiB, không có process khác dùng phần headroom và stress-ng đã được xác nhận hoạt động trong cgroup đó. Giá trị 256 MiB là minh họa; chọn từ memory budget và giữ headroom cho JVM, test tool cùng hệ điều hành.

Trước khi chọn lượng cấp phát, dùng ngân sách:

\[
M_{\text{baseline}} + M_{\text{injection}} + M_{\text{headroom}} < M_{\text{limit}}
\]

Trong đó baseline phải bao gồm ứng dụng, sidecar/process cùng cgroup và test tool. Nếu tổng dự kiến vượt limit hoặc không còn headroom cho burst/cleanup, giảm M_injection hoặc chạy trong container test riêng. Không đặt memory injection chỉ bằng cách lấy một tỷ lệ cố định của memory limit mà bỏ qua baseline.

Không dùng phần trăm memory của host để suy ra lượng an toàn trong container. Xác nhận memory.current, memory.max, memory.high và ancestor limit trước khi chạy.

### 6.4. Kiểm thử heap riêng trong JVM

Để kiểm tra GC và heap budget, chạy một test process riêng với Xmx nhỏ, giữ object theo từng bước và dừng trước khi chạm OOM ngoài ý muốn. Ghi heap used, after-GC occupancy, allocation rate, pause và số lần Full GC.

Nếu mục tiêu là xác nhận ứng dụng xử lý OutOfMemoryError, chỉ làm trong disposable process/container và không giả định JVM có thể tiếp tục hoạt động bình thường sau OOM. Nhiều ứng dụng cần restart process sau một số OOM vì trạng thái runtime có thể không còn đáng tin cậy.

### 6.5. Theo dõi memory pressure

| Metric | Ý nghĩa |
|---|---|
| Heap used/after-GC | Mức sử dụng heap và phần còn sống gần đúng |
| Allocation rate | Tốc độ tạo object |
| GC pause/frequency | Chi phí thu hồi |
| RSS | Resident memory của process |
| memory.current/max | Memory cgroup đang dùng và hard limit |
| memory.high/events | Reclaim/throttle và số event vượt ngưỡng |
| memory.pressure | PSI stall vì memory nếu hỗ trợ |
| Direct buffer pool | Direct memory qua BufferPoolMXBean |
| Thread count | Thread stack/native footprint có thể tăng theo |
| OOM kill counter | Bằng chứng cgroup/kernel đã kill process |

Lấy delta của memory.events. Không coi một counter khác 0 từ lần chạy trước là OOM vừa xảy ra.

### 6.6. Tiêu chí pass/fail

Pass khi memory headroom được cảnh báo đủ sớm, admission control giảm tải, cache/queue không tăng vô hạn, ứng dụng từ chối hoặc defer công việc mới có kiểm soát và resource được giải phóng sau test.

Fail nếu container OOM trước khi có cảnh báo, heap ổn định nhưng RSS tăng không được quan sát, hoặc sau khi dừng generator memory không giảm theo xu hướng dự kiến.

## 7. Kiểm thử file descriptor exhaustion

### 7.1. FD là tài nguyên theo process

File descriptor (FD) là handle số nguyên mà process dùng cho file, socket, pipe, eventfd và nhiều loại resource khác. Trên Linux, giới hạn thường gồm soft/hard RLIMIT_NOFILE cho process và một số giới hạn hệ thống khác.

Khi process chạm soft limit, open/accept/socket có thể trả lỗi EMFILE (Too many open files). ENFILE thường biểu thị giới hạn file table toàn hệ thống đã cạn. Hai lỗi cần được phân biệt vì phạm vi và cách khắc phục khác nhau.

### 7.2. Chuẩn bị phép thử

Dùng process con trong container lab, đặt soft limit thấp và mở handle tới một target nhỏ. Ví dụ Bash:

    (
      ulimit -n 64
      python3 - <<'PY'
    import os
    handles = []
    try:
        for _ in range(128):
            try:
                handles.append(os.open("/dev/null", os.O_RDONLY))
            except OSError as error:
                print("open failed:", error)
                break
        print("opened descriptors:", len(handles))
    finally:
        for handle in handles:
            os.close(handle)
    PY
    )

Đây là ví dụ Linux/Bash với Python 3. Process con kế thừa giới hạn FD thấp; số handle mở được có thể nhỏ hơn 64 vì runtime đã dùng một số descriptor. Không chạy trên shell vận hành production; dùng container test và xác nhận toàn bộ handle được đóng.

Đoạn trên chỉ làm cạn FD của process Python con; nó không thay đổi limit của một JVM đang chạy ở process khác. Để kiểm tra đường xử lý thật của ứng dụng, khởi chạy instance test với limit được kế thừa, ví dụ đặt ulimit trong entrypoint của container trước khi exec JVM. Không thay đổi RLIMIT của process production đang chạy. Có thể tạo test worker Java mở file/socket trong vòng lặp có cap, giữ handle trong danh sách và đóng tất cả trong finally. Chỉ sử dụng file tạm hoặc endpoint test, không mở kết nối tới hệ thống nghiệp vụ thật.

### 7.3. Kịch bản ứng dụng

- Ghi baseline FD count và RLIMIT_NOFILE.
- Tạo một nhóm socket/file test có giới hạn.
- Tăng số handle từng bước.
- Gửi request cần mở file hoặc socket mới.
- Quan sát EMFILE, accept failure, connection errors và log.
- Dừng generator, đóng handle, xác nhận FD count giảm.
- Lặp lại để tìm leak: FD count sau mỗi vòng có trở về baseline hay không.

Một FD leak thường có đặc điểm số descriptor tăng theo thời gian và không giảm sau khi operation kết thúc. FD count cao nhưng ổn định dưới limit chưa đủ chứng minh leak.

### 7.4. Metric và tiêu chí pass/fail

Theo dõi process FD count, soft/hard limit, số socket theo state, open/close rate, accept errors và connection pool errors.

Pass khi alert xuất hiện trước khi chạm limit, ứng dụng trả lỗi có kiểm soát hoặc từ chối công việc mới, FD được đóng sau cancellation/shutdown và count trở về baseline.

Fail nếu request path không thể ghi log/đóng socket do FD cạn, health check bị ảnh hưởng ngoài dự kiến hoặc FD count tiếp tục tăng sau khi generator dừng.

## 8. Kiểm thử disk exhaustion

### 8.1. Dung lượng block và inode

Filesystem có ít nhất hai loại capacity cần kiểm tra:

- **Data blocks**: dung lượng byte để lưu file.
- **Inodes**: số lượng metadata entry để tạo file.

Disk có thể còn nhiều byte nhưng hết inode do tạo quá nhiều file nhỏ. Ngược lại, một file lớn có thể làm hết block dù số inode còn nhiều.

Cần theo dõi filesystem mount thực tế mà ứng dụng ghi vào, quota của user/project/container và ephemeral storage limit của orchestrator. Dung lượng host còn trống không chứng minh volume/container còn trống.

### 8.2. Chỉ thử trên volume có quota riêng

Tạo một filesystem/volume dùng riêng cho test, có quota nhỏ và không mount lên thư mục dữ liệu production. Ví dụ volume test 64 MiB. Tạo file đầu 56 MiB rồi thử thêm 16 MiB để quan sát ENOSPC:

    set -e
    TEST_ROOT=/mnt/test-quota
    test -d "$TEST_ROOT" || exit 1
    test "$(realpath "$TEST_ROOT")" = "/mnt/test-quota" || exit 1
    test "$(findmnt -n -o TARGET -T "$TEST_ROOT")" = "$TEST_ROOT" || exit 1
    TEST_DIR=$(mktemp -d "$TEST_ROOT/exhaustion.XXXXXX")
    trap 'rm -rf "$TEST_DIR"' EXIT
    dd if=/dev/zero of="$TEST_DIR/fill-a.bin" bs=1M count=56 conv=fsync
    dd if=/dev/zero of="$TEST_DIR/fill-b.bin" bs=1M count=16 conv=fsync

Lệnh thứ hai dự kiến thất bại hoặc chỉ ghi được một phần khi volume quota không đủ. Chỉ chạy trên filesystem test có quota đã xác nhận; không thay TEST_ROOT bằng /, /var/log hoặc volume dữ liệu thật. Kiểm tra realpath và mountpoint của TEST_ROOT trước khi chạy, vì tên thư mục đúng không tự chứng minh filesystem phía dưới là volume thử nghiệm. mktemp tạo thư mục riêng cho mỗi lần chạy; trap chỉ xóa đúng thư mục vừa tạo khi shell thoát. Sau test vẫn phải xác nhận dung lượng và inode đã được trả lại.

Nếu filesystem hỗ trợ, fallocate có thể cấp trước block nhanh hơn, nhưng semantics phụ thuộc filesystem và quota. Không dùng sparse file để kết luận block đã thực sự bị tiêu thụ.

### 8.3. Kiểm thử inode exhaustion

Trên volume test có inode quota thấp, tạo file nhỏ với số lượng giới hạn và quan sát lỗi tạo file. Dừng trước khi ảnh hưởng filesystem khác. Sau test, xóa toàn bộ file và kiểm tra inode usage trở về baseline.

Không tạo hàng triệu file trên filesystem dùng chung để mô phỏng inode exhaustion. Dùng loop có cap và quota rõ ràng.

### 8.4. Kịch bản ứng dụng

- Ghi baseline free bytes, free inodes và mount path.
- Tạo file test tới gần quota.
- Gọi endpoint ghi upload, export hoặc log vào volume test.
- Quan sát ENOSPC, short write, flush/fsync error và retry.
- Dừng generator, xóa file test.
- Xác nhận ứng dụng xử lý lỗi ghi, không giữ file tạm/FD và có thể ghi lại sau khi dung lượng phục hồi.

Một số API chỉ phát hiện lỗi ở flush/close chứ không phải lúc write đầu tiên. Test phải kiểm tra cả close/fsync và tính toàn vẹn của file.

### 8.5. Tiêu chí pass/fail

Pass khi cảnh báo dung lượng/inode trước khi cạn, ứng dụng từ chối upload/export có thông báo rõ, file tạm được cleanup, dữ liệu đã commit không bị corrupt và sau cleanup khả năng ghi phục hồi.

Fail nếu log hoặc journal lấp đầy volume khiến không thể điều tra, file tạm tồn tại vô hạn, ứng dụng báo thành công dù dữ liệu ghi thiếu hoặc service không phục hồi sau khi giải phóng disk.

## 9. Ma trận kiểm thử bốn loại tài nguyên

| Resource | Cách tạo pressure | Metric xác nhận | Hành vi cần kiểm tra |
|---|---|---|---|
| CPU | Burner có duration/worker cap trong cgroup test | Usage, throttling, run queue, CPU PSI | Giảm concurrency, giữ capacity request |
| Memory | Allocation bounded trong container có memory limit | RSS, memory.current/high/events, GC, PSI | Backpressure, giới hạn cache/queue, cleanup |
| File descriptor | Process con có RLIMIT_NOFILE thấp | FD count/limit, EMFILE, socket states | Đóng handle, reject có kiểm soát, recovery |
| Disk blocks | Ghi file trong volume test có quota | Free bytes, write latency, ENOSPC | Cleanup temp, fail write an toàn |
| Disk inodes | Tạo file nhỏ trong volume inode quota | Free inodes, create errors | Dọn file, không tạo retry storm |

Không gộp tất cả phép thử thành một bài duy nhất ngay từ đầu. Xác nhận từng resource trước, sau đó mới chạy scenario kết hợp như CPU pressure cộng disk I/O hoặc memory pressure cộng FD churn.

## 10. Quan sát và tương quan metric

### 10.1. Dùng metric đúng phạm vi

| Phạm vi | CPU | Memory | Descriptor/disk |
|---|---|---|---|
| JVM | CPU time/thread/GC | Heap, pools, direct buffers | Ít metric FD/disk trực tiếp |
| Process | CPU seconds, runnable state | RSS, virtual memory | FD count, open files |
| cgroup/container | cpu.stat, quota, PSI | memory.current/max/events | pids, I/O stats, ephemeral storage |
| Host/filesystem | CPU contention | RAM pressure | Filesystem blocks/inodes, device latency |

Ghi rõ metric thuộc process, container hay host. Cùng một giá trị có thể mang ý nghĩa khác nhau theo scope.

### 10.2. Event timeline

Ghi các mốc:

1. Test generator bắt đầu.
2. Resource usage bắt đầu tăng.
3. Metric pressure/limit đầu tiên xuất hiện.
4. Application latency/error thay đổi.
5. Alert firing.
6. Mitigation hoặc test stop.
7. Resource được giải phóng.
8. Queue/backlog và service trở về baseline.

Metrics scrape có thể không xác định chính xác thời điểm event xảy ra. Nếu sampling interval là 15 giây, báo mốc dưới dạng khoảng thời gian thay vì một timestamp chính xác giả tạo.

### 10.3. Phân biệt pressure với symptom

- CPU usage cao là utilization; throttling/runnable wait mới cho thấy scheduling pressure.
- Heap used cao là gauge; after-GC live set tăng hoặc allocation stall cho thấy reclaim pressure.
- FD count cao là utilization; EMFILE/accept failure cho thấy limit đã bị chạm.
- Disk free thấp là headroom; ENOSPC hoặc inode exhaustion xác nhận thao tác đã bị từ chối.

Cần ghép capacity, demand và pressure để kết luận resource đã bão hòa.

## 11. Kiểm tra cơ chế bảo vệ và graceful degradation

Với mỗi loại pressure, xác nhận ứng dụng có cơ chế phù hợp:

| Áp lực | Cơ chế bảo vệ cần kiểm tra |
|---|---|
| CPU | Giới hạn background concurrency, rate limit, ưu tiên request quan trọng |
| Memory | Bounded queue, max payload, byte budget, streaming, cache eviction |
| FD | Pool giới hạn, close đúng lifecycle, timeout acquisition, reject connection mới |
| Disk | Quota, log rotation, temp cleanup, giới hạn upload/export, disk reserve |

Kiểm tra hành vi khi tài nguyên gần ngưỡng trước khi lỗi xảy ra. Ứng dụng nên giảm tải hoặc từ chối công việc không thiết yếu thay vì chờ kernel hoặc JVM buộc dừng.

Không retry liên tục các lỗi EMFILE/ENOSPC/OOM. Retry chỉ có ý nghĩa khi tài nguyên có thể được giải phóng và có backoff/deadline. Nếu không, retry làm tăng queue, log và disk pressure.

## 12. Kiểm tra phục hồi và cleanup

Sau khi dừng generator, không chỉ xác nhận process còn sống. Kiểm tra CPU throttling và runnable wait trở về baseline; memory.current/RSS giảm theo kỳ vọng; cache nằm trong budget; GC không tiếp tục chạy dày; FD count giảm; disk bytes/inodes được trả lại; temp files và partial uploads được xử lý; executor queue, retry queue và broker backlog drain xong; connection pool/downstream không còn waiter bất thường; readiness/health trở lại bình thường.

Một số memory allocator giữ lại vùng đã cấp phát để tái sử dụng nên RSS có thể không giảm ngay về mức ban đầu. Phân biệt retained memory có chủ đích với leak bằng heap/native metrics, allocator stats và xu hướng qua nhiều chu kỳ.

## 13. Ví dụ kịch bản kiểm thử end-to-end

Một API upload chạy trong container có CPU limit 1 core, memory limit 512 MiB, process FD limit 128 và volume upload test quota 64 MiB.

Kịch bản được chạy trong staging cô lập:

1. Gửi traffic upload nhỏ ở mức baseline trong 2 phút.
2. Chạy CPU burner tối đa 30 giây trong cùng cgroup; quan sát p99 và throttling.
3. Dừng burner, chờ service hồi phục hoàn toàn.
4. Tạo memory pressure bounded ở mức đã được phê duyệt, giữ headroom cho JVM và test tool; quan sát GC, RSS và cgroup events.
5. Dừng memory generator và xác nhận memory pressure giảm.
6. Chạy process con với RLIMIT_NOFILE thấp, mở descriptor tới cap rồi thử một thao tác mở file/socket trong ứng dụng test.
7. Đóng toàn bộ descriptor và xác nhận FD count phục hồi.
8. Ghi file vào volume quota tới gần ngưỡng, sau đó thử upload vượt phần còn lại để xác nhận ENOSPC được xử lý.
9. Xóa file test, kiểm tra block/inode usage và thử upload nhỏ lại.
10. Đối chiếu timeline, alert và recovery cho từng pha.

Không chạy các pha song song trong lần đầu. Khi từng resource đã có kết quả pass, có thể thử một scenario kết hợp để tìm tương tác giữa chúng.

## 14. Báo cáo kết quả và tiêu chí nghiệm thu

Mỗi phép thử cần ghi:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất của scenario |
| Environment | Cluster, namespace, pod/container, node |
| Resource limit | CPU, memory, FD, disk/inode quota |
| Workload | Request mix, concurrency, payload và duration |
| Baseline | Metric trước test |
| Injection | Tool/command, worker count, byte cap, thời gian |
| First pressure | Metric và timestamp/interval đầu tiên |
| User impact | Latency, error, throughput |
| Protection | Backpressure, reject, timeout, circuit breaker |
| Recovery | Thời gian resource và service về baseline |
| Cleanup | FD/file/temp/buffer/queue còn sót |
| Result | Pass, fail hoặc inconclusive |
| Evidence | Dashboard query, log, trace, event và command output |

Một test chỉ được đánh dấu pass nếu có bằng chứng cho cả phát hiện pressure, hành vi bảo vệ và phục hồi. Nếu test generator không tạo được pressure như thiết kế, kết quả là inconclusive chứ không phải pass.

## 15. Những lỗi thường gặp khi kiểm thử exhaustion

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chạy stress trên host dùng chung | Ảnh hưởng workload ngoài test | Dùng disposable VM/container có quota |
| Chỉ nhìn CPU usage | Bỏ sót throttling và run queue | Đọc cgroup cpu.stat/PSI và latency |
| Dùng host memory để chọn allocation | Có thể OOM container sớm | Tính từ cgroup limit và headroom |
| Coi heap OOM là container OOM | Chẩn đoán sai lớp memory | Đối chiếu heap, RSS và cgroup events |
| Tăng FD limit toàn host để test | Ảnh hưởng process khác | Hạ limit cho process con |
| Mở FD không có cap/cleanup | Làm cạn tài nguyên lab hoặc host | Giới hạn số handle và đóng trong finally |
| Ghi file vào root filesystem | Có thể làm hỏng node/container khác | Dùng volume test có quota riêng |
| Chỉ test block, bỏ qua inode | Không phát hiện lỗi tạo file nhỏ | Kiểm thử cả block và inode |
| Chỉ kiểm tra write(), bỏ qua close/fsync | Bỏ sót lỗi ghi muộn | Xác minh flush, fsync và close |
| Dừng generator nhưng không kiểm tra recovery | Bỏ sót leak hoặc backlog | Theo dõi tới khi metric ổn định |
| Chạy nhiều injection cùng lúc | Không xác định được nguyên nhân | Thử từng resource trước |
| Coi không có alert là pass | Monitoring có thể không thu thập metric | Kiểm tra metric, rule và alert pipeline riêng |

## 16. Checklist trước khi chạy

- [ ] Xác định owner, thời gian và môi trường thử nghiệm.
- [ ] Xác nhận target process/container/cgroup/volume.
- [ ] Xác nhận CPU, memory, FD, block và inode limits.
- [ ] Chọn workload đại diện và lưu baseline.
- [ ] Đặt safety envelope và điều kiện dừng tự động.
- [ ] Có timeout cho mọi stress generator.
- [ ] Có cleanup cho descriptor, file, buffer và process.
- [ ] Dashboard hiển thị metric đúng scope.
- [ ] Có người theo dõi alert và dependency.
- [ ] Chạy từng resource riêng trước scenario kết hợp.
- [ ] Ghi first pressure, user impact và recovery timeline.
- [ ] Xác nhận không còn artifact sau test.
- [ ] Đánh dấu inconclusive nếu chưa tạo được pressure mục tiêu.

## 17. Kết luận

Kiểm thử thiếu CPU, thiếu bộ nhớ, hết descriptor và hết đĩa giúp xác nhận ứng dụng phản ứng đúng khi các budget runtime tiến gần giới hạn. Mỗi loại tài nguyên cần phép thử và metric riêng: CPU cần quota/throttling và scheduling evidence; memory cần heap, RSS và cgroup pressure; descriptor cần process limit và EMFILE; disk cần block/inode quota và ENOSPC.

Một quy trình có thể lặp lại cần:

1. Chạy trong môi trường cô lập với quota và thời lượng giới hạn.
2. Đo baseline trước khi gây áp lực.
3. Tạo pressure từng loại tài nguyên và tăng dần có kiểm soát.
4. Quan sát capacity, demand, pressure và ảnh hưởng tới người dùng.
5. Xác nhận backpressure, rejection, timeout và graceful degradation.
6. Dừng generator, cleanup mọi handle/file và kiểm tra recovery.
7. Lưu timeline, metric, log, kết quả và giới hạn còn chưa được kiểm chứng.

Bài test đạt yêu cầu khi hệ thống phát hiện pressure đủ sớm, bảo vệ được chức năng quan trọng, từ chối công việc vượt capacity có kiểm soát và phục hồi sau khi tài nguyên được giải phóng. Mọi kết luận cần gắn với quota, workload và môi trường cụ thể đã thử nghiệm.

