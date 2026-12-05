# Theo dõi số dư tài nguyên sau lỗi, hủy tác vụ và shutdown

Một bài kiểm thử tải chỉ được xem là hoàn tất khi hệ thống phục hồi về trạng thái tài nguyên có thể giải thích được sau cả tải bình thường lẫn tình huống lỗi. Throughput và latency có thể trở lại mức tốt trong khi thread, connection, buffer, file descriptor hoặc temporary file vẫn bị giữ lại. Nếu chỉ nhìn CPU và request rate, một sự cố rò rỉ chậm có thể bị bỏ sót cho tới lần tải tiếp theo.

Theo dõi số dư tài nguyên nghĩa là đối chiếu lượng resource được tạo hoặc cấp phát với lượng đã được trả lại, đóng hoặc giải phóng, đồng thời nhận diện phần còn sống hợp lệ. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần làm việc này xuyên suốt ba tình huống: operation thất bại, task bị hủy và process graceful shutdown. Mục tiêu là xác nhận mỗi resource có owner, có đường cleanup và cuối cùng đạt trạng thái ổn định trong ngân sách đã định.

## 1. Resource balance là gì?

Với một loại resource có thể đếm được, số dư tại một thời điểm là lượng đã được cấp phát hoặc mượn nhưng chưa được trả lại. Ví dụ:

- Connection đang được caller mượn từ JDBC pool.
- File handle đang mở.
- Socket đang tồn tại.
- Buffer đang được giữ bởi operation.
- Task đã nhận nhưng chưa đi tới trạng thái terminal.
- Temporary file chưa được xóa.
- Thread đang sống và thuộc một executor.

Một cách nhìn đơn giản:

~~~text
outstanding(t)
    = acquired_total(t) - released_total(t)
~~~

Đây là mô hình kế toán cho các event acquire/release cùng một đơn vị. Nó chỉ đúng khi mỗi lần acquire có đúng một release tương ứng, không đếm trùng và hai counter có cùng phạm vi. Với pool, cần phân biệt logical lease được mượn/trả với physical connection được tạo/đóng.

## 2. Phân biệt resource đang sống hợp lệ với resource bị rò rỉ

Không phải mọi resource còn tồn tại sau một request đều là leak. Pool có thể giữ idle connection để tái sử dụng; cache có thể giữ object theo policy; executor có thể giữ worker thread; allocator có thể giữ memory arena.

Một resource được xem là còn sống hợp lệ khi:

- Có owner đang hoạt động hoặc pool có policy giữ lại.
- Có giới hạn capacity và lifecycle rõ ràng.
- Có thể giải thích bằng baseline hoặc workload hiện tại.
- Có thể được giải phóng khi policy yêu cầu.
- Số lượng ổn định khi tải ổn định.

Dấu hiệu đáng điều tra là số dư tăng qua nhiều chu kỳ workload, không trở về plateau dự kiến sau khi tải dừng, hoặc vượt budget dù traffic và concurrency đã giảm.

## 3. Xác định đơn vị và phạm vi đo

Trước khi tạo metric, xác định chính xác đang đếm gì:

| Resource | Đơn vị phù hợp | Phạm vi cần nêu |
|---|---|---|
| JDBC connection | Logical lease hoặc physical connection | Một pool, một datasource, một process |
| File descriptor | Handle đang mở | Một process hoặc container |
| Socket | Socket/connection đang mở | Process, network namespace hoặc remote peer |
| Heap | Byte đang dùng/committed | Một JVM |
| Direct memory | Byte đang cấp phát hoặc dùng | Một JVM, theo allocator nếu có |
| Buffer | Object, reference hoặc byte | Một pool/allocator |
| Task | Task theo state | Một executor hoặc workload |
| Thread | Thread đang sống | Một JVM hoặc executor |
| Temporary file | File và byte | Một volume hoặc workspace |

Không cộng những đại lượng khác đơn vị. Ví dụ, số logical JDBC lease không thể so trực tiếp với số physical TCP socket vì pool có thể tái sử dụng socket.

## 4. Định nghĩa baseline trước khi thử tải

Baseline là trạng thái tài nguyên khi service đã startup, warm-up và đạt steady state với workload đại diện. Nó có thể bao gồm một lượng thread, idle connection, cache entry và direct memory được giữ lại có chủ đích.

Để đo baseline:

1. Khởi động đúng cấu hình production-like.
2. Chờ startup và warm-up hoàn tất.
3. Chạy workload ổn định ở mức đã chọn.
4. Dừng hoặc giảm tải theo cách có kiểm soát.
5. Chờ cleanup và background maintenance hoàn tất.
6. Thu nhiều snapshot cách nhau một khoảng thời gian.
7. Ghi lại median, range và điều kiện tạo baseline.

Không lấy một snapshot ngay sau startup làm baseline cuối cùng nếu cache, pool hoặc JIT còn đang warm-up.

## 5. So sánh theo delta thay vì chỉ nhìn giá trị tuyệt đối

Một service có thể có 40 thread nền ngay sau startup. Giá trị đó không tự nó cho biết có leak. Hãy so sánh số dư sau sự cố với baseline tương ứng.

~~~text
resource_delta = post_event_balance - baseline_balance
recovery_ratio = (peak_balance - current_balance)
                 / (peak_balance - baseline_balance)
~~~

Recovery ratio chỉ có ý nghĩa khi peak lớn hơn baseline và đại lượng đo có thể so sánh. Nếu current vẫn cao hơn baseline, cần xác định phần chênh lệch là cache/pool warm retention hợp lệ hay resource chưa được trả.

Ghi cả baseline, peak, post-event và stable-after-quiescence. Không chỉ ghi một giá trị “sau lỗi”.

## 6. Chụp snapshot theo các mốc sự kiện

Một kịch bản điều tra nên có các mốc thời gian nhất quán:

| Mốc | Thời điểm | Mục đích |
|---|---|---|
| T0 | Trước khi inject lỗi | Baseline ngay trước sự cố |
| T1 | Trong lúc lỗi/tải cao | Quan sát peak và resource contention |
| T2 | Ngay sau khi operation fail/cancel | Xác nhận cleanup đã bắt đầu |
| T3 | Sau drain/cleanup window | Đo số dư còn lại |
| T4 | Sau khi workload quiescent | Xác định plateau ổn định |
| T5 | Sau restart nếu có | Xác nhận process mới và host/container phục hồi |

Dùng timestamp đồng bộ và event ID để nối snapshot với test scenario. Nếu scrape interval lớn hơn thời gian sự cố, có thể bỏ lỡ peak; bổ sung event-based snapshot hoặc high-resolution metrics cho test.

## 7. Phân biệt counter, gauge và histogram

Ba kiểu telemetry có vai trò khác nhau:

- Counter: tổng số lần acquire, release, failure, cancellation hoặc cleanup error.
- Gauge: số resource hiện còn outstanding, active, pending hoặc đang được giữ.
- Histogram/timer: thời gian cleanup, resource hold duration, cancellation lag hoặc shutdown phase duration.

Counter cho biết event đã xảy ra bao nhiêu lần. Gauge cho biết trạng thái hiện tại. Histogram cho biết thời gian phân phối. Không dùng counter thay gauge để khẳng định hiện có bao nhiêu resource đang mở.

Counter thường reset khi process restart. Nếu cần tính số dư từ counter, phải xử lý reset và process identity; tốt hơn là export gauge outstanding từ owner/pool khi có thể.

## 8. Các invariant kế toán cơ bản

Với task có trạng thái loại trừ nhau, có thể dùng invariant:

~~~text
accepted
  = queued + running + succeeded + failed
    + cancelled_before_start + cancelled_after_start
~~~

Các trạng thái phải được định nghĩa để mỗi task chỉ nằm trong đúng một nhóm tại một thời điểm. Rejected task chưa được accepted thì theo dõi riêng. Nếu task bị retry, quyết định rõ đang đếm logical operation hay từng attempt.

Với lease resource:

~~~text
acquired_total
  = released_total + outstanding
~~~

Trong một process không có counter loss/reset, các đẳng thức này giúp phát hiện thiếu release, double release hoặc event bị ghi trùng. Khi có process restart, phải tách theo process instance và bắt đầu epoch kế tiếp.

## 9. Tạo resource ledger cho từng owner

Một resource ledger là bảng hoặc tập metric ghi lại lifecycle theo owner:

| Owner | Resource | Acquire | Release | Outstanding | Cleanup error |
|---|---|---:|---:|---:|---:|
| orders-repository | JDBC lease | 1.250 | 1.248 | 2 | 0 |
| report-worker | Temp file | 85 | 85 | 0 | 0 |
| image-pipeline | Direct buffer | 420 | 414 | 6 | 1 |
| async-consumer | Task | 900 | 870 | 30 | 0 |

Số liệu minh họa. Owner phải là tên component có tập giá trị hữu hạn, không phải user ID hoặc request ID. Ledger nên cho biết resource nào chưa được trả, thời gian giữ và đường code/operation đã tạo ra nó.

## 10. Đo cleanup lag

Cleanup lag là khoảng thời gian từ khi operation đi vào đường kết thúc (success, failure hoặc cancellation) tới khi resource cuối cùng thuộc operation được release.

Nên đo riêng:

- Failure-to-release duration.
- Cancel-request-to-task-exit duration.
- Task-exit-to-resource-release duration.
- Shutdown-start-to-resource-close duration.

Cleanup lag dài có thể do worker không phản ứng với interrupt, network call không có timeout, close operation bị block hoặc cleanup được schedule vào executor đã dừng.

Không đánh đồng thời điểm Future hoàn tất với thời điểm mọi resource đã được trả. Một async child operation có thể còn chạy sau khi parent future đã timeout.

## 11. Theo dõi resource hold duration

Hold duration đo thời gian một owner giữ resource từ acquire tới release. Phân phối hold duration giúp tìm operation giữ resource lâu bất thường.

Ví dụ với connection:

- Acquisition latency: thời gian chờ lấy connection.
- Hold duration: thời gian connection được caller mượn.
- Query duration: thời gian database thực thi query.
- Transaction duration: thời gian transaction tồn tại.

Nếu hold duration dài hơn query duration nhiều, application có thể giữ connection trong lúc xử lý CPU, gọi HTTP hoặc chờ lock. Với buffer, đo thời gian từ retain/allocate tới release; với file, đo từ open tới close.

## 12. Failure path phải có cùng cleanup contract với success path

Một operation thường có nhiều nhánh kết thúc: success, validation failure, database exception, timeout, retry exhaustion hoặc cancellation. Tất cả phải đi qua cleanup path phù hợp.

Với Java resource có AutoCloseable, try-with-resources giúp đóng trong cả success và exception:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
}
~~~

Nếu copy thất bại, Java vẫn gọi close cho các resource đã mở. Nếu close cũng lỗi, exception cleanup có thể được giữ dưới dạng suppressed exception. Hãy log cả lỗi chính lẫn cleanup failure theo cách không làm lộ payload.

## 13. Không che mất lỗi cleanup

Một lỗi cleanup có thể là tín hiệu leak quan trọng. Nếu catch rồi bỏ qua exception từ close, số dư resource có thể tăng mà dashboard không có failure signal.

Ghi nhận tối thiểu:

- Resource type và owner.
- Operation phase.
- Cleanup outcome.
- Exception category.
- Duration.
- Process instance.
- Correlation ID trong log/trace nếu có.

Không dùng exception message tự do làm metric label. Counter cleanup failure nên tăng đúng một lần cho mỗi cleanup attempt thất bại.

## 14. Idempotent release và double-close

Nhiều đường code có thể cùng yêu cầu cleanup: timeout handler, cancellation callback và finally block. Nếu cả ba đều release cùng một permit hoặc buffer, hệ thống có thể double-release.

Dùng một ownership guard hoặc state transition nguyên tử để chỉ một đường thực hiện release:

~~~java
final class ResourceLease implements AutoCloseable {
    private boolean closed;
    private final AutoCloseable resource;

    ResourceLease(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public synchronized void close() throws Exception {
        if (!closed) {
            resource.close();
            closed = true;
        }
    }
}
~~~

Ví dụ minh họa ownership wrapper. Cờ closed chỉ được đặt sau khi close trả về thành công. Nếu close ném lỗi, wrapper chưa xác nhận release; việc thử lại chỉ phù hợp khi contract của resource cho phép retry an toàn, nếu không phải ghi trạng thái cleanup thất bại để điều tra. Với resource có API release khác close, thay bằng đúng contract.

## 15. Cancellation request không phải cancellation completion

Future.cancel(true) yêu cầu hủy computation và có thể interrupt worker nếu task đang chạy. Nó không buộc code đang chạy dừng tức thì. Task có thể:

- Không kiểm tra interrupt.
- Đang trong native call không phản ứng với interrupt.
- Đang block trong I/O không interruptible.
- Bắt InterruptedException rồi tiếp tục sai cách.
- Có async child task chưa bị hủy.
- Đã hoàn tất nhưng resource cleanup chưa xong.

Do đó, xuất riêng các tín hiệu cancel_requested, cancel_acknowledged, task_exited và resources_released. Chỉ ghi cancellation complete khi contract của operation đã đạt terminal state và cleanup đã được xác nhận.

## 16. Xử lý InterruptedException đúng cách

Khi code bắt InterruptedException mà không thể truyền exception lên, thường cần khôi phục interrupt flag để caller/worker loop có thể nhận biết yêu cầu dừng:

~~~java
try {
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không nuốt interruption rồi tiếp tục giữ connection, file hoặc buffer vô thời hạn. Nếu task có resource đang mở, đặt cleanup trong finally hoặc try-with-resources để đóng trước khi thoát.

## 17. Cancellation của task đang chờ và task đang chạy

Task pending trong queue có thể chưa acquire resource, hoặc đã giữ permit/lease từ lúc submit. Task đang chạy có thể đã mở file, mượn connection hoặc allocate buffer.

Theo dõi riêng:

| State | Ý nghĩa | Cleanup cần xác minh |
|---|---|---|
| Queued | Đã nhận, chưa bắt đầu | Permit/lease đặt trước submit |
| Running | Đang thực thi | File, socket, connection, buffer |
| Cancel requested | Đã yêu cầu hủy | Worker đã quan sát cancellation chưa |
| Cancelled before start | Không chạy | Trả mọi reservation đã acquire |
| Cancelled after start | Worker đã dừng | Resource trong finally đã release |
| Terminal with cleanup error | Task kết thúc nhưng cleanup lỗi | Reconcile và alert |

Queue removal không tự trả mọi resource mà task đã reserve. Cần gắn cleanup với owner/lease, không dựa vào việc Runnable bị loại khỏi queue.

## 18. Async operation và child task

Một parent task có thể tạo Future, callback hoặc network request con. Khi parent timeout, child operation có thể vẫn chạy nếu không propagate cancellation.

Thiết kế structured ownership:

- Parent giữ danh sách child operation hoặc cancellation scope.
- Khi parent kết thúc, child được complete hoặc cancel theo policy.
- Mỗi child đóng resource do chính nó sở hữu.
- Parent chỉ ghi cleanup complete khi child cần thiết đã dừng hoặc đã được chuyển ownership rõ ràng.

Không đóng một buffer mà child task vẫn đang đọc. Không trả connection về pool khi async callback còn dùng connection đó.

## 19. JDBC pool balance

Với JDBC, phân biệt logical connection lease và physical connection của pool:

- Active: logical connection đang được caller mượn.
- Idle: physical connection sẵn sàng tái sử dụng.
- Total: physical connection hiện có.
- Pending: caller chờ cấp connection.
- Timeout: acquisition không thành công trong budget.

Sau lỗi/cancel, active lease phải giảm khi caller đóng Connection proxy. Total có thể không giảm vì pool giữ physical connection idle; đó là trạng thái hợp lệ.

Nếu active không giảm sau khi operation terminal, kiểm tra try-with-resources, transaction cleanup, async callback và connection leak detection. Nếu total cao nhưng idle cao, kiểm tra max/min/idle policy thay vì kết luận leak.

## 20. File descriptor và socket balance

Theo dõi open file descriptor ở cấp process cùng các loại handle cần thiết. Một request thất bại có thể để lại:

- FileInputStream hoặc channel chưa close.
- Socket/channel chưa đóng.
- Response body chưa consume/close.
- WatchService hoặc selector chưa shutdown.
- Temp file còn tồn tại dù file descriptor đã đóng.

Số FD giảm không có nghĩa disk file đã được xóa. Số socket giảm không có nghĩa remote peer đã xử lý xong protocol state. Quan sát cả process FD count, socket state, temp bytes và cleanup event.

## 21. Direct buffer và reference-counted buffer

Off-heap buffer cần theo dõi số allocation, bytes, reference count hoặc allocator usage tùy thư viện. Trong Netty, ByteBuf phải được release theo ownership contract; reference count về 0 mới cho phép deallocate/recycle theo allocator.

Một lỗi thường gặp là task bị cancel nhưng callback cuối không release buffer. Ngược lại, release hai lần có thể gây lỗi hoặc use-after-release.

Với buffer reference-counted:

- Xác định ai allocate và ai sở hữu reference ban đầu.
- Mỗi retain phải có release tương ứng.
- Chuyển ownership phải rõ trong callback/handler.
- Error/cancel path phải release.
- Chỉ log cleanup complete sau khi reference ownership của operation kết thúc.

Không suy ra native memory đã trả về OS ngay khi logical buffer được release; allocator có thể giữ arena để tái sử dụng.

## 22. Thread và executor balance

Thread count có thể tăng trong lúc burst do executor mở worker hoặc framework tạo thread. Sau tải, thread pool có thể giữ worker theo keep-alive policy.

Đo:

- Live thread count theo process.
- Worker active/idle.
- Executor queue depth.
- Task accepted, started, completed, failed, cancelled và rejected.
- Thread creation/termination rate.
- Task execution duration và queue wait.
- Worker còn sống sau executor termination deadline.

Một executor còn worker thread không nhất thiết là leak nếu pool được thiết kế giữ core threads. Kiểm tra core/max pool size, keepAliveTime, allowCoreThreadTimeOut và lifecycle owner.

## 23. Heap balance và live-set recovery

Heap used có thể tăng do allocation burst, cache warm-up hoặc object chờ GC. Sau lỗi, không mong heap used lập tức trở về đúng baseline vì GC có lịch chạy và heap có thể giữ committed region.

Để đánh giá recovery:

- Theo dõi allocation rate và promotion rate.
- So sánh old-gen occupancy sau các GC cycle tương đương.
- Theo dõi post-GC live set khi có metric phù hợp.
- Kiểm tra cache/queue/object retention.
- Dùng heap dump hoặc JFR khi plateau tăng liên tục và có giả thuyết cụ thể.

Không gọi System.gc() trong production test chỉ để ép số liệu về baseline. Explicit GC thay đổi hành vi runtime và có thể che lấp vấn đề.

## 24. Temporary disk và artifact balance

Failure path có thể tạo temp file, upload part, heap dump hoặc log artifact. Theo dõi cả file count và bytes vì inode exhaustion có thể xảy ra dù dung lượng byte còn nhiều.

Metrics nên bao gồm:

- Temp files created/deleted.
- Temp bytes created/deleted/current.
- Oldest temp file age.
- Orphan file count.
- Diagnostic artifact size.
- Filesystem free bytes và free inodes.

File descriptor đã close nhưng file còn trên disk vẫn tiêu thụ dung lượng. Cleanup cần xử lý cả handle và path theo owner/policy.

## 25. Shutdown là một lifecycle boundary đặc biệt

Trong graceful shutdown, process có thể tự kết thúc trước khi hệ thống monitoring kịp scrape gauge cuối. Vì vậy, không thể dựa duy nhất vào metrics của process để chứng minh resource đã được trả.

Trước khi process dừng, ghi snapshot cuối cùng gồm:

- Shutdown reason và process instance ID.
- In-flight task/request.
- Active connection lease và pending acquisition.
- Open FD/socket count.
- Buffer/direct memory usage.
- Temp file count/bytes.
- Cleanup pending/failure count.
- Phase duration và remaining shutdown budget.

Sau khi process exit, dùng container/node metrics, orchestrator events và telemetry đã export để xác nhận container/Pod kết thúc. Không diễn giải gauge cuối cùng bị stale như trạng thái hiện tại của process đã chết.

## 26. Phân biệt process resource với host/container resource

Khi process dừng, JVM thread và heap của process không còn tồn tại. Nhưng container hoặc node có thể vẫn giữ volume, log file, socket TIME_WAIT, sidecar hoặc artifact upload.

Phân loại nguồn đo:

| Nguồn | Quan sát |
|---|---|
| JVM | Heap, thread, direct buffer, pool metrics |
| Process OS | FD, socket, RSS, CPU time |
| Container/cgroup | Memory, CPU throttling, ephemeral storage |
| Node | Disk/inode, network, pressure |
| External service | DB sessions, broker leases, remote connection |
| Storage backend | Artifact copies, temp objects, retention |

Một process restart không chứng minh mọi external resource đã được thu hồi. Ví dụ database session có thể còn tới khi server phát hiện socket đóng hoặc timeout hết.

## 27. Restart tạo process epoch mới

Khi JVM restart, các in-process counters reset và process ID có thể thay đổi. Để tính resource balance qua restart, gắn process instance/epoch vào telemetry.

Không cộng counter từ hai process như thể là một counter liên tục nếu không xử lý reset. Không so sánh heap gauge của process cũ với process mới mà không đánh dấu instance.

Một startup snapshot mới cần có baseline riêng. Nếu external resource như DB session, temp object hoặc cloud lease tồn tại qua process exit, theo dõi bằng identifier/owner ở phía external system.

## 28. Cleanup sau partial startup failure

Startup có thể thất bại sau khi một số resource đã được tạo. Ví dụ listener mở thành công nhưng datasource hoặc scheduler không khởi tạo được.

Dùng rollback theo thứ tự ngược với quá trình tạo:

1. Dừng component đã bắt đầu nhận traffic.
2. Hủy task nền đã submit.
3. Đóng resource đã tạo thành công.
4. Xóa temp artifact thuộc startup attempt.
5. Ghi cleanup failures và resource balance cuối.
6. Giữ process state failed để supervisor restart theo policy.

Track resource ownership ngay khi acquire thành công. Không giả định constructor failure có thể tự cleanup mọi resource đã tạo trước đó nếu ownership đã chuyển sang component khác.

## 29. Retry không được nhân đôi resource reservation

Retry sau failure có thể tạo thêm task, connection, buffer hoặc temp file. Nếu attempt cũ chưa cleanup xong, attempt mới có thể chồng lấn và làm số dư tăng.

Một retry policy nên:

- Chờ hoặc xác nhận attempt trước đã release resource cần thiết.
- Dùng deadline và retry budget.
- Dùng backoff/jitter.
- Giới hạn concurrent attempts.
- Dọn partial output trước khi retry.
- Dùng idempotency key cho side effect nghiệp vụ khi phù hợp.

Đếm logical operation và attempt riêng. Một operation có 3 attempts không đồng nghĩa có 3 request nghiệp vụ đã hoàn tất.

## 30. Failure injection phải đặt ở nhiều điểm lifecycle

Để kiểm chứng cleanup, inject lỗi tại các mốc khác nhau:

- Trước khi acquire resource.
- Ngay sau acquire.
- Sau khi mở file/socket.
- Trong lúc đọc/ghi buffer.
- Sau khi submit child task.
- Trong transaction trước commit.
- Sau commit nhưng trước response.
- Trong cleanup/close.
- Khi cancellation đang diễn ra.
- Trong từng phase shutdown.

Mỗi điểm có thể để lại tập resource khác nhau. Một test chỉ ném exception ở đầu method không chứng minh finally/close của các phase sau hoạt động đúng.

## 31. Thử cancellation ở cả queued và running state

Tạo test riêng cho:

- Task bị cancel trước khi worker lấy khỏi queue.
- Task bị cancel ngay khi bắt đầu chạy.
- Task bị cancel trong blocking I/O.
- Task bị cancel khi giữ connection.
- Task có child future đang chạy.
- Task bị interrupt trong cleanup.
- Task không phản ứng với interrupt và vượt shutdown deadline.

Sau mỗi case, kiểm tra task state, outstanding lease, FD/socket, buffer và cleanup lag. Xác minh resource owner cuối cùng đã kết thúc hoặc được ghi nhận là chưa kết thúc.

## 32. Thử shutdown trong lúc có tải và lúc có lỗi

Một shutdown test nên chạy đồng thời workload đại diện và failure injection:

1. Khởi động service và warm-up.
2. Chụp baseline.
3. Tăng tải tới mức mục tiêu.
4. Inject lỗi hoặc bắt đầu cancellation.
5. Gửi tín hiệu graceful shutdown.
6. Đo thời gian stop-accepting, drain và resource close.
7. Chụp snapshot cuối trước khi process exit.
8. Xác minh container/process exit trong grace period.
9. Kiểm tra external resource và artifact sau exit.
10. Restart và so sánh baseline process mới.

Không chỉ test shutdown khi hệ thống idle; thứ tự đóng có thể sai chỉ khi task đang giữ resource.

## 33. Xác định recovery plateau

Sau khi tải dừng, resource balance có thể giảm nhanh rồi chậm lại. Plateau là mức ổn định cuối cùng sau khi cleanup, GC và pool maintenance đã có đủ thời gian.

Một plateau tốt:

- Nằm trong baseline band đã xác định.
- Không tăng qua các chu kỳ thử giống nhau.
- Không có outstanding lease không giải thích được.
- Cleanup failure không tích lũy.
- Pool/allocator giữ lại resource theo đúng policy.
- Temp file và queue backlog trở về mức dự kiến.

Một plateau cao hơn baseline có thể hợp lệ nếu cache đã warm hoặc pool giữ capacity. Cần giải thích bằng policy và chứng cứ, không chỉ đặt ngưỡng rộng để test pass.

## 34. Đặt recovery budget

Recovery budget là giới hạn thời gian và số dư resource sau một event. Ví dụ:

| Tín hiệu | Budget minh họa |
|---|---|
| Cancel request tới task exit | p99 dưới 2 giây |
| Task terminal tới lease release | p99 dưới 500 ms |
| Failure tới active JDBC lease về baseline band | dưới 5 giây sau quiescence |
| Temp artifact cleanup | dưới 30 giây |
| Executor termination sau shutdown | trong phase budget |
| Outstanding task sau drain deadline | 0 hoặc được ghi nhận theo forced-shutdown policy |

Các con số chỉ là ví dụ. Chọn theo SLA, timeout, workload và contract của resource. Tách budget bình thường và budget cho forced shutdown.

## 35. Metrics đề xuất cho resource balance

Một bộ metric gợi ý:

| Metric | Kiểu | Ý nghĩa |
|---|---|---|
| resource_acquired_total | Counter | Số lần acquire |
| resource_released_total | Counter | Số lần release thành công |
| resource_outstanding | Gauge | Số resource còn được giữ |
| resource_cleanup_failures_total | Counter | Cleanup thất bại |
| resource_hold_seconds | Histogram | Thời gian giữ resource |
| resource_cleanup_seconds | Histogram | Thời gian cleanup |
| task_cancel_requested_total | Counter | Yêu cầu cancel |
| task_cancel_completed_total | Counter | Task đã dừng và cleanup xong |
| task_inflight | Gauge | Task queued/running theo state |
| shutdown_phase_seconds | Histogram | Thời gian mỗi phase |
| shutdown_outstanding_resources | Gauge/snapshot | Số dư tại shutdown boundary |

Tên metric là quy ước đề xuất, không phải API chuẩn. Chỉ export metric khi có owner và semantics rõ ràng.

## 36. Cardinality và process identity

Không gắn request ID, trace ID, user ID hoặc resource handle vào metric labels. Chúng tạo cardinality lớn.

Dùng label có tập giá trị hữu hạn như:

- service.
- resource_type.
- owner_component.
- pool_name.
- outcome.
- phase.
- process_instance ở mức cần thiết cho backend và retention.

Trace ID và operation ID phù hợp hơn trong logs/traces. Có thể ghi sample resource lease ID trong log để điều tra một leak cụ thể, nhưng không biến nó thành metric label.

## 37. Alert theo xu hướng số dư và cleanup lag

Alert hữu ích thường kết hợp nhiều tín hiệu:

- Outstanding resource tăng qua nhiều workload cycle.
- Acquire và release counter lệch liên tục.
- Cleanup failure tăng.
- Hold duration p95/p99 vượt budget.
- Cancel requested tăng nhưng cancel completed không theo kịp.
- In-flight task còn lại sau drain deadline.
- Active pool không giảm sau khi workload quiescent.
- FD/socket count tăng qua các lần lặp.
- Temp file age hoặc bytes vượt retention budget.
- Shutdown phase timeout hoặc forced shutdown tăng.

Không alert chỉ vì acquire_total lớn hơn release_total trong một cửa sổ ngắn nếu resource vẫn đang được sử dụng hợp lệ. So sánh outstanding gauge và age distribution để tránh báo động giả.

## 38. Phân biệt leak với cache/pool retention

| Quan sát | Có thể là retention hợp lệ | Dấu hiệu leak |
|---|---|---|
| Idle JDBC connection | Pool giữ theo minimumIdle | Total tăng không giới hạn hoặc vượt max |
| Worker thread | Core thread còn sống theo policy | Thread tăng qua mỗi cycle và không giảm |
| Heap | Cache warm-up hoặc retained live set | Post-GC live set tăng liên tục không giải thích được |
| Direct memory | Allocator giữ arena để tái sử dụng | Outstanding buffer/ref count tăng qua cycle |
| Temp file | Artifact còn trong retention window | Orphan/expired file không được dọn |
| Socket | Keep-alive hoặc connection pool | Socket open tăng dù workload và pool usage giảm |
| Task | Background maintenance đang chạy | Task terminal count không khớp accepted và state |

Điều quan trọng là policy, owner, giới hạn và xu hướng. Một con số cao nhưng ổn định và có budget có thể đúng; một con số thấp nhưng tăng không ngừng vẫn đáng điều tra.

## 39. Runbook khi số dư không trở về baseline

1. Chọn resource type có delta lớn nhất.
2. Xác định owner component và process instance.
3. So sánh acquire/release counter và outstanding gauge.
4. Tìm lease/task có hold duration lâu nhất qua logs/traces.
5. Kiểm tra cancellation state và cleanup failure.
6. Lấy thread dump/JFR/heap dump khi có giả thuyết phù hợp.
7. Kiểm tra external resource ở database, broker, filesystem hoặc remote service.
8. Xác định resource đang được giữ hợp lệ hay không có owner.
9. Khôi phục bằng cleanup path có kiểm soát hoặc restart theo policy.
10. Chạy lại cùng scenario và xác minh plateau.

Restart có thể giải phóng resource process-local nhưng che mất nguyên nhân. Trước restart, thu snapshot và artifact cần thiết nếu chi phí/rủi ro cho phép.

## 40. Checklist xác minh sau failure, cancellation và shutdown

- [ ] Có baseline sau warm-up và steady state.
- [ ] Resource được đo theo đúng đơn vị và scope.
- [ ] Có snapshot trước, trong, ngay sau và sau quiescence.
- [ ] Acquire/release counters và outstanding gauge có semantics rõ.
- [ ] Task state accounting không đếm trùng terminal state.
- [ ] Cancel request được phân biệt với task exit và resource release.
- [ ] Cleanup lag và hold duration có histogram.
- [ ] JDBC logical lease được phân biệt với physical connection.
- [ ] File descriptor được phân biệt với file còn trên disk.
- [ ] Direct buffer allocator retention được phân biệt với outstanding reference.
- [ ] Thread pool idle worker được phân biệt với thread leak.
- [ ] Heap live-set được đánh giá qua GC cycle tương đương.
- [ ] Async child operation có cancellation/ownership contract.
- [ ] Partial startup failure có rollback.
- [ ] Retry không tạo reservation chồng lấn.
- [ ] Shutdown snapshot được ghi trước khi process exit.
- [ ] Process restart tạo epoch mới cho counters và gauges.
- [ ] External DB/socket/storage resources được kiểm tra sau exit.
- [ ] Failure injection bao phủ acquire, execute, cleanup và shutdown.
- [ ] Recovery plateau nằm trong baseline band hoặc có giải thích.
- [ ] Alert có ngưỡng và duration dựa trên recovery budget.
- [ ] Có runbook khi outstanding resource không giảm.

Số dư tài nguyên chỉ có ý nghĩa khi biết ai sở hữu resource, resource được acquire lúc nào, cleanup bắt đầu và hoàn tất khi nào. Hãy đo baseline, peak, outstanding, hold duration và cleanup lag; phân biệt cancellation request với task đã dừng; chụp snapshot cuối trước process exit và xác minh external resource sau shutdown. Một bài load test đạt yêu cầu khi hệ thống không chỉ phục hồi latency mà còn đưa resource balance về plateau đã định, hoặc ghi nhận rõ phần còn lại theo policy forced shutdown.

