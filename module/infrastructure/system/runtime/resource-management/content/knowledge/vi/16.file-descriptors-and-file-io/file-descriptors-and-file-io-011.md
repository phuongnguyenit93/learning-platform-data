# Kiểm thử đóng tệp trên đường lỗi và hủy tác vụ

## 1. Vì sao phải kiểm thử việc đóng tệp?

Mở tệp, tạo stream hoặc mở channel làm tiến trình giữ một tài nguyên của hệ điều hành. Tài nguyên đó có thể tiêu thụ file descriptor (FD), handle, kernel memory và trạng thái I/O. Nếu ứng dụng chỉ đóng tệp khi xử lý thành công, một exception, timeout hoặc cancellation có thể bỏ qua lệnh close và làm tài nguyên tồn tại lâu hơn vòng đời của tác vụ.

Một lỗi nhỏ trong mỗi request có thể tích lũy thành FD leak. Khi process chạm giới hạn mở tệp, thao tác mở log, đọc cấu hình, tạo socket hoặc nhận kết nối mới cũng có thể thất bại. Vì vậy, kiểm thử file I/O phải chứng minh resource được đóng trên mọi đường kết thúc, không chỉ xác nhận dữ liệu đầu ra đúng.

Trong module RUNTIME_RESOURCE_MANAGEMENT, việc đóng tệp liên quan tới quản lý file descriptor, socket, connection pool, thread, heap và off-heap. Bài này tập trung vào kiểm thử vòng đời file resource trong các tình huống:

- Xử lý thành công, exception khi đọc/ghi và lỗi trong lúc close.
- Khởi tạo nhiều resource nhưng thất bại giữa chừng.
- Task bị interrupt hoặc Future bị cancel trước và trong I/O.
- Async operation còn dùng file sau khi caller timeout.
- Executor từ chối task hoặc hủy task khi task chưa bắt đầu.
- Xác minh close đúng một lần và FD không tăng qua nhiều vòng lặp.
- Phân biệt file đã xóa khỏi filesystem với descriptor đã thực sự đóng.

Mục tiêu kiểm thử là xác nhận ownership và cleanup theo hợp đồng của ứng dụng. Một test chỉ kiểm tra file tạm đã bị xóa không đủ chứng minh FD đã đóng.

## 2. Định nghĩa rõ resource ownership trước khi viết test

Mỗi stream, reader, writer hoặc channel cần có một owner chịu trách nhiệm đóng. Một component khác có thể mượn resource, nhưng phải biết rõ nó có quyền close hay chỉ được sử dụng trong một khoảng thời gian.

Ví dụ về ownership:

| Tình huống | Owner thường gặp | Trách nhiệm |
|---|---|---|
| Mở stream bên trong method | Method đó | Đóng trước khi method kết thúc |
| Nhận stream từ caller | Caller, trừ khi API nói rõ chuyển ownership | Method không tự ý đóng stream được mượn |
| Tạo FileChannel trong service | Service tạo channel | Đóng khi service dừng hoặc operation kết thúc |
| Nhận response body từ HTTP client | Caller nhận body | Consume và close theo hợp đồng client |
| Async task mở file | Task hoặc component quản lý task | Đóng sau khi operation hoàn tất/hủy an toàn |
| Pool giữ file/channel lâu dài | Pool | Đóng khi eviction hoặc pool shutdown |

Test cần phản ánh đúng hợp đồng này. Nếu method được thiết kế để mượn InputStream từ caller, test không nên kỳ vọng method đóng stream. Ngược lại, nếu method tự mở file, test phải xác nhận method đóng file kể cả khi có lỗi.

### 2.1. Phân biệt close và ownership transfer

Một API có thể trả về resource để caller nhận ownership. Khi đó component tạo resource không được đóng trước khi caller sử dụng xong. Nếu ownership chuyển qua callback hoặc executor, test phải chứng minh resource chỉ đóng sau completion cuối cùng.

Không suy ra ownership chỉ từ việc một object có phương thức close(). Ghi rõ trong API contract: ai tạo, ai đóng, có chuyển giao không, close có idempotent không và operation đang chạy xử lý ra sao khi owner muốn đóng.

## 3. try-with-resources là nền tảng cho cleanup xác định

Với resource triển khai AutoCloseable hoặc Closeable, Java nên dùng try-with-resources:

    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    }

Java gọi close() khi rời block, dù process() trả về bình thường hay ném exception. Với nhiều resource, chúng được đóng theo thứ tự ngược với thứ tự khai báo.

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

Trong ví dụ này, output được đóng trước, sau đó input. Thứ tự ngược thường phù hợp với resource lồng nhau: resource được tạo sau có thể phụ thuộc resource được tạo trước.

### 3.1. Exception chính và suppressed exception

Nếu body ném exception và close() cũng ném exception, exception từ body vẫn là exception chính; lỗi close được gắn vào suppressed exceptions. Điều này giúp giữ cả lỗi xử lý và lỗi cleanup.

Test có thể xác nhận:

- Exception từ body được truyền ra.
- close() đã được gọi.
- Lỗi close xuất hiện trong getSuppressed().
- Không có lỗi cleanup bị nuốt im lặng.

Ví dụ một resource test:

    final class FailingCloseInputStream extends InputStream {
        private boolean closed;

        @Override
        public int read() throws IOException {
            return -1;
        }

        @Override
        public void close() throws IOException {
            closed = true;
            throw new IOException("close failed");
        }

        boolean isClosed() {
            return closed;
        }
    }

Khi body ném IOException("read failed"), test có thể kiểm tra lỗi chính là read failed và suppressed exception có close failed. Tên và loại exception cụ thể tùy code test, nhưng cần xác minh cả hai sự kiện.

### 3.2. close() không đồng nghĩa dữ liệu đã bền vững trên đĩa

Đóng stream thường flush buffer của wrapper theo hợp đồng API, nhưng không nhất thiết bảo đảm dữ liệu đã được ghi bền vững xuống thiết bị. Nếu yêu cầu durability, cần hiểu semantics của FileChannel.force(), FileDescriptor.sync() hoặc API tương ứng.

Test cleanup cần tách hai điều:

- Resource đã được đóng và FD được giải phóng.
- Dữ liệu đã được flush/force theo yêu cầu durability.

Không dùng một assertion về nội dung file để thay cho assertion về close.

## 4. Tạo resource có thể quan sát để kiểm thử

Một cách ổn định là dùng resource test double có bộ đếm close. Nó giúp kiểm tra số lần close mà không phụ thuộc vào OS.

    final class TrackingInputStream extends ByteArrayInputStream {
        private int closeCount;

        TrackingInputStream(byte[] data) {
            super(data);
        }

        @Override
        public void close() throws IOException {
            closeCount++;
            super.close();
        }

        int closeCount() {
            return closeCount;
        }
    }

Test có thể dùng resource này để xác nhận closeCount bằng 1 sau success hoặc exception. Nếu contract yêu cầu close idempotent, gọi close nhiều lần và xác nhận hành vi đó riêng.

Với API nhận resource từ bên ngoài, test có thể inject TrackingInputStream. Với API tự mở file bằng Files.newInputStream(), nên tách factory hoặc opener để có thể inject resource kiểm thử mà không phải mock toàn bộ filesystem.

### 4.1. Không dùng mock để thay thế mọi kiểm thử I/O thật

Mock giúp tạo lỗi đọc, lỗi ghi và lỗi close có thể lặp lại. Nhưng nó không kiểm tra được FD của OS, semantics của file channel, file locking hoặc hành vi filesystem.

Dùng kết hợp:

- Unit test với TrackingInputStream/OutputStream để kiểm tra đường code.
- Integration test với temporary directory và file thật.
- Test ở Linux/Windows nếu sản phẩm hỗ trợ nhiều nền tảng.
- Process-level test để quan sát FD/handle trong tình huống lặp và tải cao.

## 5. Kiểm thử đường thành công và đường exception

Một test cơ bản nên chứng minh resource được đóng cả khi công việc thành công và khi body ném exception.

### 5.1. Success path

Các assertion thường cần:

- Nội dung đọc/ghi đúng.
- Resource close được gọi đúng một lần.
- Không còn stream/channel được giữ trong registry.
- File có thể được mở lại hoặc đổi tên/xóa theo semantics của OS và API.
- Không có exception cleanup ngoài dự kiến.

### 5.2. Read failure

Inject InputStream ném IOException sau một số byte. Xác nhận:

- Method truyền hoặc chuyển đổi lỗi theo contract.
- close() vẫn được gọi.
- Dữ liệu đọc dở không bị coi là hoàn tất.
- Temporary output hoặc partial file được xử lý theo chính sách.
- Không giữ FD sau khi method kết thúc.

Ví dụ stream lỗi:

    final class FailingInputStream extends InputStream {
        private int remaining = 3;
        private boolean closed;

        @Override
        public int read() throws IOException {
            if (remaining-- > 0) {
                return 'x';
            }
            throw new IOException("simulated read failure");
        }

        @Override
        public void close() {
            closed = true;
        }

        boolean isClosed() {
            return closed;
        }
    }

### 5.3. Write failure

Inject OutputStream hoặc channel có thể ném IOException sau một số lần ghi. Kiểm tra:

- Resource output được đóng.
- Input resource cũng được đóng nếu cùng operation sở hữu nó.
- File đích được giữ, xóa hoặc đổi tên theo contract.
- Partial output không bị công bố như file hoàn chỉnh.
- Lỗi ghi gốc vẫn được báo cáo.

Nếu ghi file theo kiểu atomic publish, có thể ghi vào file tạm rồi rename sau khi hoàn tất. Test lỗi giữa chừng cần xác nhận file đích cũ vẫn nguyên vẹn và file tạm được cleanup.

### 5.4. Close failure

Một số resource có thể ném IOException khi close. Test cần xác định ứng dụng:

- Truyền close exception nếu không có lỗi khác.
- Giữ lỗi body làm primary và gắn close exception thành suppressed.
- Ghi metric/log và đánh dấu resource hỏng khi phù hợp.

Không bắt IOException từ close rồi bỏ qua nếu điều đó có thể làm mất dữ liệu hoặc che giấu resource không được giải phóng.

## 6. Kiểm thử lỗi trong lúc khởi tạo nhiều resource

Một lỗi phổ biến xảy ra trước khi try-with-resources được thiết lập đầy đủ. Ví dụ mở input thành công, nhưng mở output thất bại:

    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target);

Nếu dòng tạo output ném exception, input đã mở nhưng chưa nằm trong try-with-resources và có thể bị leak.

Dùng khai báo resource trong try:

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

Nếu khởi tạo output thất bại, Java vẫn đóng resource input đã được khởi tạo thành công.

Test nên inject factory để lần mở thứ nhất thành công và lần mở thứ hai thất bại. Sau đó xác nhận resource đầu tiên đã được close. Đây là một trong những test quan trọng nhất cho partial initialization.

### 6.1. Nhiều resource có phụ thuộc thứ tự

Nếu resource B phụ thuộc resource A, hãy khai báo theo thứ tự tạo A rồi B; Java đóng B trước A. Test có thể ghi lại thứ tự close để xác nhận dependency được đóng an toàn.

Ví dụ, writer có thể phụ thuộc channel; wrapper cần đóng trước underlying channel theo contract. Không đóng channel trước khi flush/close writer.

### 6.2. Khởi tạo thất bại trước khi ownership được chuyển

Nếu method tạo resource rồi trả về cho caller, nhưng bước cấu hình sau khi tạo bị lỗi, method tạo vẫn phải đóng resource vì ownership chưa chuyển thành công. Chỉ sau khi trả object thành công theo contract mới chuyển trách nhiệm close cho caller.

## 7. Kiểm thử hủy tác vụ: hiểu cancellation trước khi kiểm tra close

Hủy Future không tự động chứng minh resource đã được đóng. Với task chạy trên thread, cancel(true) thường yêu cầu interrupt thread thực thi. Task cần phản hồi interrupt và thoát qua finally hoặc try-with-resources.

Một số điểm cần phân biệt:

- Task bị hủy trước khi bắt đầu: body có thể chưa chạy, nên finally bên trong body cũng chưa chạy.
- Task đang chờ ở API interruptible: API có thể ném InterruptedException.
- Task đang chạy CPU: phải tự kiểm tra interrupt hoặc cancellation token.
- Task đang block trong I/O: hành vi phụ thuộc API, channel và provider.
- Task dùng native call không hỗ trợ cancellation: interrupt có thể không dừng operation.
- Future báo cancelled: không đồng nghĩa mọi cleanup đã hoàn tất.

Test phải chờ tín hiệu cleanup thực sự, không chỉ kiểm tra Future.isCancelled().

## 8. Kiểm thử cancellation trong blocking file I/O

Java NIO InterruptibleChannel có semantics interruption riêng. Khi thread bị interrupt trong khi chờ I/O trên một InterruptibleChannel, channel có thể bị đóng và thao tác ném ClosedByInterruptException; interrupt status được đặt. AsynchronousFileChannel và các API khác có contract khác, vì vậy cần đọc tài liệu API đang dùng.

Không giả định mọi InputStream hoặc thư viện file đều được đánh thức chỉ bằng Thread.interrupt(). Với I/O không hỗ trợ interruption, có thể cần:

- Socket/channel close từ owner để đánh thức operation.
- Timeout trên API.
- Cancellation API riêng của thư viện.
- Một thread điều phối chịu trách nhiệm đóng resource khi task bị hủy.
- Process isolation nếu native call có thể treo và không có cơ chế dừng an toàn.

Test cần sử dụng đúng API production. Một test với ByteArrayInputStream không mô phỏng được hành vi blocking của FileChannel hoặc socket.

### 8.1. Không đóng resource quá sớm khi operation vẫn đang dùng

Nếu một thread timeout và gọi close trong khi thread khác đang đọc, hành vi phụ thuộc loại resource và API. Có thể gây IOException, cancellation hoặc race. Contract phải quy định ai được đóng và operation xác nhận kết thúc như thế nào.

Đừng trả permit hoặc xóa file tạm trước khi worker đã dừng sử dụng nó. Dùng latch, completion stage hoặc state machine để xác định thời điểm ownership kết thúc.

## 9. Kiểm thử task bị cancel trước khi bắt đầu

Nếu resource được mở bên ngoài rồi mới submit task:

    InputStream input = Files.newInputStream(path);
    Future<?> future = executor.submit(() -> process(input));

    future.cancel(true);

Nếu task bị hủy trước khi executor chạy body, try-with-resources nằm trong body không được vào và input có thể không được đóng.

Thiết kế tốt hơn là mở resource bên trong task:

    Future<?> future = executor.submit(() -> {
        try (InputStream input = Files.newInputStream(path)) {
            process(input);
        }
    });

Khi task chưa bắt đầu, chưa có resource được mở. Khi task bắt đầu, nó sở hữu resource và đóng trong mọi đường thoát.

Nếu bắt buộc phải mở trước submit, caller vẫn là owner cho tới khi task bắt đầu và ownership transfer hoàn tất. Cần xử lý executor rejection và cancel-before-start để caller đóng resource nếu task không nhận ownership.

### 9.1. Executor rejection cũng là một đường lỗi

Executor có thể từ chối task vì shutdown hoặc queue đầy. Nếu resource đã mở trước submit, code phải đóng nó khi submit ném RejectedExecutionException.

Không chỉ kiểm tra cancel. Test cần cover cả rejection đồng bộ, cancel trước start và shutdown race giữa submit với execution.

## 10. Thiết kế test cancellation xác định bằng latch

Không nên dựa vào Thread.sleep() để đoán task đã vào I/O hoặc đã cleanup. Dùng CountDownLatch hoặc Phaser để điều khiển các mốc.

Ví dụ khung test:

    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch cleanupDone = new CountDownLatch(1);
    AtomicBoolean closed = new AtomicBoolean();

    Future<?> future = executor.submit(() -> {
        try (InputStream input = new TrackingInputStream(data)) {
            started.countDown();
            new CountDownLatch(1).await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            closed.set(true);
            cleanupDone.countDown();
        }
    });

    assertTrue(started.await(2, TimeUnit.SECONDS));
    future.cancel(true);

    assertTrue(cleanupDone.await(2, TimeUnit.SECONDS));
    assertTrue(closed.get());

Đây là skeleton minh họa. Trong test thật, TrackingInputStream cần expose trạng thái close an toàn giữa các thread; không nên dùng biến không volatile hoặc không đồng bộ để đọc trạng thái từ thread khác.

Điểm quan trọng là cleanupDone xác nhận finally đã chạy. Future.cancel(true) chỉ gửi yêu cầu hủy và thay đổi trạng thái Future; nó không thay thế assertion về cleanup.

### 10.1. Đừng để test tự treo

Mọi latch.await trong test nên có timeout. Nếu assertion thất bại, test phải shutdown executor trong finally để không để worker sống làm treo suite.

Khi test bị fail, thu thập thread dump hoặc trạng thái latch có thể giúp tìm task đang block. Không dùng timeout quá ngắn khiến test flaky trên CI chậm.

## 11. Async operation và ownership của file

Với asynchronous file operation, method khởi tạo có thể trả về trước khi I/O hoàn tất. Channel hoặc stream phải còn sống tới khi completion handler kết thúc.

Ví dụ khung:

    AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(path, StandardOpenOption.READ);

    try {
        channel.read(buffer, 0, null, new CompletionHandler<Integer, Void>() {
            @Override
            public void completed(Integer count, Void attachment) {
                finishRead(count);
            }

            @Override
            public void failed(Throwable error, Void attachment) {
                recordFailure(error);
            }
        });
    } catch (RuntimeException submitFailure) {
        channel.close();
        throw submitFailure;
    }

Trong code production, owner phải đóng channel sau completion hoặc cancellation đã được xác nhận theo contract. Không đóng ngay sau khi submit vì callback có thể chưa đọc xong.

### 11.1. Timeout của caller không phải completion của I/O

Caller có thể ngừng chờ sau deadline trong khi I/O vẫn chạy. Nếu timeout chỉ hủy Future wrapper mà không hủy operation underlying, channel vẫn cần được giữ sống.

Test cần phân biệt:
- Caller timeout.
- Cancellation request được gửi tới operation.
- Operation báo completion/cancel.
- Channel được đóng.
- Callback không còn sử dụng buffer hoặc channel.

Chỉ khi operation kết thúc và không còn consumer mới có thể giải phóng resource an toàn.

### 11.2. Callback phải đóng đúng một lần

Nếu success callback, failure callback và timeout handler có thể chạy đua, chúng không được cùng đóng hoặc giải phóng resource theo cách gây double close hoặc double release ngoài contract.

Có thể dùng một state machine hoặc AtomicBoolean để chuyển trạng thái từ OPEN sang CLOSING/CLOSED. Việc close idempotent nên được bảo đảm ở owner wrapper nếu nhiều đường kết thúc có thể gọi cleanup.

## 12. Test file thật với temporary directory

Unit test dùng test double không đủ để kiểm tra filesystem. Tạo temporary directory và file thật trong test:

    Path directory = Files.createTempDirectory("file-io-test");
    Path source = directory.resolve("source.bin");
    Path target = directory.resolve("target.bin");

    try {
        Files.write(source, payload);
        copyFile(source, target);
        assertArrayEquals(payload, Files.readAllBytes(target));
    } finally {
        deleteRecursively(directory);
    }

Trong test production, dùng @TempDir của JUnit hoặc fixture tương đương để tự cleanup sau test. Đảm bảo cleanup chạy ngay cả khi assertion fail.

Test thật nên cover:
- File rỗng và file lớn.
- Path không tồn tại hoặc không có quyền.
- Disk full hoặc lỗi ghi mô phỏng.
- File bị xóa/rename trong khi đang mở nếu nền tảng hỗ trợ.
- Nhiều lần mở/đóng liên tiếp.
- Concurrent read/write theo contract.
- Cancellation khi operation đang chờ hoặc đang xử lý.

Không dùng test permission dựa trên chmod nếu suite chạy với user có quyền cao khiến permission denial không xảy ra. Kiểm tra môi trường test hoặc inject lỗi filesystem.

## 13. Xác minh FD đã đóng trên hệ điều hành

Trên Linux, FD của process có thể quan sát qua:

    ls -1 /proc/<pid>/fd | wc -l
    ls -l /proc/<pid>/fd

Có thể dùng lsof -p <pid> để xem descriptor và target. Với test process riêng, ghi baseline trước workload, chạy nhiều lần mở/đóng, chờ mọi task hoàn tất rồi so sánh số FD.

### 13.1. Đếm FD là kiểm tra tích hợp, không phải unit assertion tuyệt đối

JVM, test framework, logging, JIT, profiler và thư viện có thể mở/đóng FD trong lúc test. Vì vậy, số FD có thể dao động dù code đúng.

Cách làm đáng tin cậy hơn:

- Chạy test trong process riêng.
- Tắt hoặc ổn định các background component không liên quan.
- Ghi baseline sau warm-up.
- Chạy cùng workload nhiều vòng.
- Chờ task và cleanup hoàn tất.
- So sánh xu hướng và loại FD, không chỉ một con số duy nhất.
- Khi tăng bất thường, xem symlink trong /proc/PID/fd hoặc lsof để xác định owner.

Không kết luận leak từ một snapshot duy nhất.

### 13.2. Xóa file không chứng minh descriptor đã đóng

Trên Unix/Linux, unlink() có thể xóa tên file khỏi directory trong khi file vẫn mở; dung lượng và open-file description chỉ được giải phóng khi reference cuối cùng đóng. Vì vậy, test xóa được file không chứng minh FD đã được close.

Trên Windows, việc xóa hoặc rename file đang mở phụ thuộc sharing flags và API; test có thể có hành vi khác. Viết test portable dựa trên contract Java, còn test FD/handle cụ thể nên tách theo nền tảng.

## 14. Lặp lại test để phát hiện leak tích lũy

Một FD leak thường không xuất hiện ở một lần chạy. Chạy vòng lặp với số lượng đủ lớn:

    for (int i = 0; i < 10_000; i++) {
        service.processFile(path);
    }

Sau mỗi batch, chờ operation kết thúc và ghi số FD, heap, thread count cùng số resource đang mở. Nếu FD tăng gần tuyến tính theo số vòng lặp, tìm đường open không có close tương ứng.

Không nhất thiết mọi chỉ số phải quay về đúng baseline ngay sau mỗi batch. Pool hoặc runtime có thể giữ resource hợp lệ để tái sử dụng. Cần phân biệt pool retention có giới hạn với tăng trưởng không giới hạn.

### 14.1. Soak test và tải đồng thời

Soak test chạy workload trong thời gian dài để tìm leak chậm. Stress test tăng concurrency để tìm race giữa cancel, close và callback.

Quan sát:
- Open count và close count.
- FD count theo loại.
- Số task active, queued và cancelled.
- Thời gian từ cancel tới cleanup.
- Số channel/stream đang mở.
- Connection pool active/idle/pending.
- Heap và RSS nếu wrapper/resource retention tăng.

## 15. Test cancellation, shutdown và cleanup race

Một số race cần có test riêng:

| Tình huống | Điều cần xác nhận |
|---|---|
| Cancel trước khi task bắt đầu | Không mở resource hoặc caller cleanup resource đã reserve |
| Cancel ngay sau khi task bắt đầu | Task thoát và close chạy |
| Cancel trong read/write | API phản hồi theo contract; resource được đóng đúng lúc |
| Timeout và completion đồng thời | Chỉ một owner kết thúc lifecycle |
| Executor reject khi submit | Resource mở trước submit được đóng |
| shutdownNow khi task đang chạy | Task phản hồi interrupt hoặc timeout |
| shutdown khi callback còn pending | Channel không bị đóng trước completion |
| close ném exception | Lỗi được ghi nhận, lỗi chính không bị mất |
| Nhiều task dùng chung resource | Owner không đóng khi consumer khác còn dùng |

### 15.1. Dùng barrier để điều khiển race

Đặt latch ngay trước thao tác read/write hoặc callback. Test thread có thể:
1. Chờ worker báo đã tới điểm kiểm soát.
2. Gửi cancel hoặc timeout.
3. Cho worker tiếp tục hoặc để interrupt đánh thức.
4. Chờ cleanup signal.
5. Xác minh close count và resource state.

Không dùng sleep dài để tạo race vì thứ tự thread phụ thuộc scheduler và tải CI. Latch/barrier tạo thứ tự có thể lặp lại.

### 15.2. Không giải phóng resource khi consumer vẫn dùng

Nếu một channel được chia sẻ cho nhiều operation, cần reference count, lease hoặc owner coordinator. Test phải xác nhận một consumer bị cancel không đóng channel của consumer khác.

Một close duy nhất là đúng khi owner cuối cùng kết thúc; close ngay ở từng caller có thể là lỗi ownership.

## 16. Những sai lầm thường gặp khi kiểm thử

1. Chỉ test đường thành công.
2. Chỉ assert nội dung file và bỏ qua close.
3. Assert Future.isCancelled() rồi coi cleanup đã xong.
4. Dùng Thread.sleep() thay cho latch để đồng bộ test.
5. Mở resource trước submit nhưng không test rejection và cancel-before-start.
6. Giả định mọi InputStream đều dừng khi thread bị interrupt.
7. Đóng channel ngay khi caller timeout dù async I/O còn chạy.
8. Không kiểm tra suppressed exception khi body và close cùng lỗi.
9. Dùng xóa file làm bằng chứng FD đã đóng trên Linux.
10. Đếm FD trong JVM test mà không warm-up hoặc cô lập process.
11. Dùng mock cho toàn bộ test và không có integration test filesystem.
12. Không test partial initialization khi resource thứ hai mở thất bại.
13. Không test close failure hoặc close nhiều lần.
14. Không kiểm tra ThreadLocal/callback giữ resource sau cancellation.
15. Để test executor sống sau assertion fail, làm suite treo.
16. Giả định cancel(true) cưỡng bức dừng native I/O.

## 17. Checklist review và kiểm thử

Trước khi release code file I/O có cancellation, hãy xác nhận:

- Ownership của stream/channel/file được ghi rõ.
- Resource do method tự mở được đóng bằng try-with-resources hoặc finally.
- Resource mượn từ caller không bị đóng ngoài contract.
- Partial initialization failure đóng mọi resource đã tạo thành công.
- Body exception và close exception được giữ đúng quan hệ primary/suppressed.
- Success, read failure, write failure và close failure đều có test.
- Cancel-before-start và executor rejection không làm leak resource đã reserve.
- Cancel-while-running có cleanup signal riêng và có timeout.
- Blocking API được kiểm tra theo semantics thực tế.
- Async channel sống tới khi operation/callback kết thúc.
- Timeout của caller được phân biệt với cancellation của I/O underlying.
- Không close resource đang được consumer khác sử dụng.
- File thật được test trong temporary directory.
- FD/handle count được kiểm tra trong process-level test khi phù hợp.
- Repeated-load/soak test không cho thấy FD tăng không giới hạn.
- Test dùng latch/barrier thay cho sleep để điều khiển race.
- Executor và temporary resource được cleanup ngay cả khi test fail.
- Có metric/log cho open, close, cancellation, cleanup duration và lỗi I/O.

Kiểm thử đóng tệp phải chứng minh resource được giải phóng trên mọi đường kết thúc của tác vụ. Dùng try-with-resources để bảo vệ đường đồng bộ, xác định owner khi chuyển sang async, và kiểm tra cancellation bằng tín hiệu cleanup thực tế. Kết hợp unit test có thể inject lỗi, integration test với file thật và process-level FD monitoring để phát hiện leak tích lũy trước khi nó làm process cạn descriptor.

