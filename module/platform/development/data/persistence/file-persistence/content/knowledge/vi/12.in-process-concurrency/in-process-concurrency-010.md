# Xử lý hủy, timeout và lỗi trong vùng giữ khóa

Khi nhiều luồng cùng cập nhật một tệp dữ liệu, khóa giúp bảo vệ thao tác đọc-sửa-ghi khỏi việc các luồng ghi đè kết quả của nhau. Tuy nhiên, giữ khóa cũng tạo ra một vùng mà lỗi, timeout hoặc yêu cầu hủy có thể xảy ra. Nếu luồng thoát khỏi vùng này không đúng cách, khóa có thể bị giữ mãi; nếu luồng dừng giữa lúc cập nhật tệp, dữ liệu có thể ở trạng thái chưa rõ ràng.

Trong Java, hủy tác vụ thường là **hợp tác (cooperative cancellation)**: một luồng gửi tín hiệu ngắt, còn luồng đang chạy phải kiểm tra tín hiệu và quyết định dừng tại những điểm an toàn. Timeout khi chờ khóa cũng khác với timeout của toàn bộ thao tác ghi. Khi đã bắt đầu bước công bố dữ liệu, ứng dụng cần hoàn tất hoặc phục hồi giao dịch, thay vì bỏ dở tùy ý.

Bài học này đặt các vấn đề đó trong bối cảnh lưu trữ dữ liệu bền vững bằng tệp: nhiều luồng có thể cùng đọc và cập nhật bản ghi; thao tác ghi có thể gồm tạo tệp tạm, đồng bộ, xác minh, backup và thay thế tệp đích. Mục tiêu là bảo đảm khóa luôn được giải phóng, lỗi được truyền đạt rõ ràng và dữ liệu có thể phục hồi sau khi tác vụ bị hủy hoặc thất bại.

Sau bài học, người học có thể:

- Giải thích vì sao interrupt không tự giải phóng khóa hoặc dừng một tác vụ an toàn.
- Chọn giữa lock(), lockInterruptibly() và tryLock(timeout, unit).
- Phân biệt timeout chờ khóa với deadline của toàn bộ thao tác.
- Dùng try/finally để luôn giải phóng khóa.
- Xác định điểm có thể hủy an toàn trước và trong vùng giữ khóa.
- Xử lý lỗi I/O, lỗi publish và trạng thái commit chưa xác định.
- Giữ lại journal, tệp tạm hoặc backup cần thiết cho recovery.
- Kiểm thử cancellation, timeout, exception và nhiều writer.

## 1. Vì sao cancellation trong vùng giữ khóa cần được thiết kế?

Giả sử một ứng dụng cập nhật tệp customer-001.json. Một luồng lấy khóa, đọc bản hiện tại, tạo nội dung mới rồi thay thế tệp. Trong lúc đó, một yêu cầu khác muốn hủy tác vụ vì người dùng đã đóng màn hình hoặc hết thời gian chờ.

Nếu luồng cập nhật dừng ngay tại bất kỳ dòng lệnh nào, một số tình huống có thể xảy ra:

- Luồng đã lấy khóa nhưng thoát mà không mở khóa; các luồng khác chờ mãi.
- Tệp tạm đã ghi một phần nhưng chưa được xác minh.
- Backup đã tạo nhưng chưa được đánh dấu hoàn tất.
- Tệp đích đã được thay thế, nhưng journal chưa ghi nhận commit.
- Một ngoại lệ cleanup che mất lỗi I/O ban đầu.
- Timeout chỉ áp dụng cho việc chờ khóa, nhưng ứng dụng lại tưởng toàn bộ thao tác có giới hạn thời gian.

Vì vậy, không thể coi cancellation chỉ là việc gọi Future.cancel(true). Hệ thống phải định nghĩa các điểm an toàn để dừng, các tài nguyên phải đóng, trạng thái giao dịch cần giữ lại và cách phục hồi nếu sự cố xảy ra ở bước commit.

## 2. Khóa phải luôn được giải phóng

Với ReentrantLock, luồng gọi lock() hoặc tryLock() thành công phải gọi unlock() đúng số lần tương ứng. Cách phổ biến là đặt unlock() trong finally:

    private final ReentrantLock lock = new ReentrantLock();

    void updateRecord() throws IOException {
        lock.lock();
        try {
            readModifyWrite();
        } finally {
            lock.unlock();
        }
    }

Khối finally chạy khi phương thức kết thúc bình thường, ném ngoại lệ hoặc trả về sớm. Đây là hàng rào cơ bản để tránh giữ khóa vô hạn do một nhánh xử lý quên mở khóa.

### 2.1. Chỉ unlock khi đã acquire thành công

Không gọi unlock() nếu tryLock() trả về false. Mẫu sau sai:

    if (lock.tryLock()) {
        updateRecord();
    }
    lock.unlock(); // Sai: có thể luồng hiện tại không sở hữu khóa

Phải đặt unlock() trong finally nằm bên trong nhánh đã lấy được khóa:

    if (!lock.tryLock()) {
        return;
    }
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }

ReentrantLock có tính tái nhập: cùng một luồng có thể lấy lại khóa mà nó đang sở hữu. Mỗi lần acquire thành công cần một lần unlock. Không để số lần acquire và unlock mất cân bằng.

### 2.2. synchronized cũng tự nhả monitor

Với synchronized, JVM tự giải phóng monitor khi luồng rời khỏi block hoặc method, kể cả khi có ngoại lệ:

    synchronized (monitor) {
        updateRecord();
    }

Tuy nhiên, synchronized không cung cấp API chờ khóa có timeout hoặc khả năng interruptible khi đang chờ lấy monitor. Interrupt không làm luồng đang chờ monitor tự thoát ra. Nếu cần timeout hoặc hủy khi chờ khóa, Lock như ReentrantLock thường phù hợp hơn.

## 3. Hủy tác vụ trong Java là hủy hợp tác

Thread.interrupt() đặt trạng thái interrupt của luồng hoặc đánh thức một số thao tác chờ có hỗ trợ interrupt. Nó không cưỡng bức dừng luồng tại mọi vị trí.

Ví dụ:

    worker.interrupt();

Lời gọi này gửi tín hiệu. Luồng worker phải:

- Đang ở thao tác blocking có hỗ trợ interrupt; hoặc
- Kiểm tra trạng thái interrupt tại một điểm thích hợp; hoặc
- Gọi một API interruptible như lockInterruptibly().

Nếu luồng đang chạy mã Java thông thường, vòng lặp CPU hoặc một thao tác filesystem không có bảo đảm interrupt, nó có thể tiếp tục cho đến khi tự kiểm tra trạng thái hoặc thao tác kết thúc.

### 3.1. Future.cancel(true) không bảo đảm tác vụ đã dừng

Future.cancel(true) yêu cầu interrupt luồng đang chạy nếu tác vụ đã bắt đầu. Kết quả true có nghĩa yêu cầu hủy được chấp nhận theo trạng thái của Future; không chứng minh rằng mã đang chạy đã dừng hoặc giao dịch đã được rollback.

Ứng dụng không nên xóa tệp tạm, backup hoặc journal chỉ vì cancel(true) trả về true. Cần để tác vụ tự đi đến một điểm dừng an toàn và báo trạng thái cuối cùng.

### 3.2. Không dùng Thread.stop

Không dùng Thread.stop() để hủy tác vụ giữ khóa. Dừng luồng cưỡng bức có thể làm đối tượng ở trạng thái không nhất quán, bỏ qua quy trình cleanup và phá vỡ invariant của ứng dụng. Hãy dùng interrupt, cancellation token hoặc deadline được kiểm tra tại các điểm an toàn.

### 3.3. isInterrupted và interrupted khác nhau

- Thread.currentThread().isInterrupted() kiểm tra trạng thái interrupt mà không xóa nó.
- Thread.interrupted() kiểm tra trạng thái của luồng hiện tại rồi xóa cờ interrupt.

Ví dụ:

    if (Thread.currentThread().isInterrupted()) {
        return CANCELLED;
    }

Kiểm tra này giữ nguyên cờ interrupt. Trong khi đó:

    if (Thread.interrupted()) {
        throw new InterruptedException("Tác vụ bị hủy");
    }

Thread.interrupted() xóa cờ trước khi ném ngoại lệ. Cách này phù hợp với quy ước của một phương thức ném InterruptedException: trạng thái interrupt được biểu diễn bằng ngoại lệ đang truyền lên.

## 4. Chọn cách lấy khóa theo yêu cầu hủy

ReentrantLock có ba cách lấy khóa thường gặp:

| API | Có chờ? | Có timeout? | Có thể hủy khi đang chờ? |
| --- | --- | --- | --- |
| lock() | Có | Không | Không; lời gọi không ném InterruptedException |
| lockInterruptibly() | Có | Không | Có; ném InterruptedException |
| tryLock() | Không | Không | Không chờ nên không cần interrupt để thoát |
| tryLock(time, unit) | Có | Có | Có; ném InterruptedException |

### 4.1. lock()

lock() chờ cho đến khi lấy được khóa. Nếu luồng bị interrupt trong lúc chờ, lời gọi vẫn tiếp tục chờ; khi lấy được khóa, trạng thái interrupt vẫn được giữ. Cách này phù hợp khi không cần hủy quá trình chờ và ứng dụng muốn chờ đến lượt.

Không dùng lock() nếu yêu cầu là người dùng có thể hủy nhanh khi tác vụ đang chờ một writer khác.

### 4.2. lockInterruptibly()

lockInterruptibly() cho phép luồng thoát khỏi quá trình chờ bằng InterruptedException:

    lock.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }

Nếu interrupt xảy ra trước hoặc trong lúc chờ, phương thức ném InterruptedException và không lấy khóa. Vì vậy, khối try/finally chỉ bắt đầu sau khi acquire thành công.

### 4.3. tryLock với timeout

tryLock(timeout, unit) chờ tối đa khoảng thời gian được chỉ định:

    boolean acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return UpdateResult.BUSY;
    }

    try {
        updateRecord();
        return UpdateResult.UPDATED;
    } finally {
        lock.unlock();
    }

Nếu hết thời gian mà chưa lấy được khóa, phương thức trả false. Nếu luồng bị interrupt trong khi chờ, phương thức ném InterruptedException. Khi đã trả false, luồng không sở hữu khóa và không được gọi unlock().

### 4.4. Fair lock không thay thế timeout

Có thể tạo ReentrantLock(true) để yêu cầu chính sách công bằng hơn giữa các luồng đang chờ. Fairness có thể giảm nguy cơ một luồng bị đói, nhưng không bảo đảm thời gian chờ tối đa. Muốn giới hạn thời gian chờ, vẫn cần API timed acquisition.

Ngoài ra, tryLock() không tham gia hàng đợi công bằng theo cùng cách với các phương thức chờ; nếu fairness là yêu cầu, cần hiểu rõ hành vi API đang dùng.

## 5. Timeout chờ khóa khác deadline của thao tác

Một lỗi thiết kế phổ biến là dùng tryLock(1, SECONDS) rồi cho rằng thao tác cập nhật hoàn tất trong một giây. Timeout này chỉ giới hạn thời gian chờ lấy khóa. Sau khi khóa được cấp, đọc tệp, tạo backup, hash, force và publish có thể mất nhiều thời gian hơn.

Phải phân biệt:

- **Lock wait timeout:** giới hạn thời gian chờ quyền vào vùng tới hạn.
- **Operation deadline:** thời điểm cuối cùng mà tác vụ được phép bắt đầu hoặc tiếp tục các bước có thể hủy an toàn.
- **I/O timeout:** giới hạn thời gian một thao tác I/O cụ thể có thể bị chặn; không phải mọi API filesystem đều cung cấp loại timeout này.

### 5.1. Dùng đồng hồ monotonic

Để đo thời lượng và deadline trong cùng tiến trình, dùng System.nanoTime(). Không dùng System.currentTimeMillis() để đo timeout vì đồng hồ hệ thống có thể được chỉnh giờ.

Ví dụ tính thời gian còn lại:

    long deadline = System.nanoTime() + timeoutNanos;

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        return UpdateResult.TIMED_OUT;
    }

Kỹ thuật lấy hiệu giữa deadline và nanoTime() hoạt động với thời lượng thực tế nhỏ hơn khoảng nửa miền số nguyên 64 bit. Trong ứng dụng, timeout nên có giới hạn hợp lý và không kéo dài hàng trăm năm.

### 5.2. Dùng cùng deadline cho nhiều lần chờ

Nếu tác vụ chờ khóa, sau đó chờ một semaphore hoặc chờ retry, không nên cấp lại toàn bộ timeout ban đầu cho từng bước. Tính một deadline duy nhất và truyền thời gian còn lại:

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        return UpdateResult.TIMED_OUT;
    }

    if (!lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
        return UpdateResult.TIMED_OUT;
    }

Nếu mỗi bước được cấp một timeout mới, tổng thời gian có thể vượt xa deadline mà caller đã yêu cầu.

### 5.3. Deadline không tự ngắt I/O

Sau khi lấy khóa, kiểm tra deadline trước các bước có thể hủy an toàn. Tuy nhiên, một lời gọi Files.copy, Files.move hoặc một thao tác filesystem có thể bị chặn lâu hơn dự kiến. Java NIO không cung cấp timeout tổng quát cho mọi thao tác Files.*.

FileChannel triển khai InterruptibleChannel. Nếu luồng bị interrupt khi đang bị chặn trong thao tác I/O trên channel, channel có thể bị đóng và thao tác ném ClosedByInterruptException; cờ interrupt của luồng được đặt. Việc đóng channel cũng có thể làm luồng đang chờ nhận AsynchronousCloseException. Không suy rộng hành vi này cho mọi lời gọi filesystem hoặc mọi provider.

Nếu một thao tác I/O không có bảo đảm interruptible, timeout của ứng dụng chỉ có thể được kiểm tra trước/sau thao tác hoặc dựa trên cơ chế riêng của provider. Không tuyên bố đã hủy I/O chỉ vì caller ngừng chờ kết quả.

## 6. Xác định các điểm hủy an toàn

Trong thao tác cập nhật tệp, không phải thời điểm nào cũng có thể dừng giống nhau. Hãy chia giao dịch thành các giai đoạn và xác định invariant sau mỗi giai đoạn.

| Giai đoạn | Có thể hủy ngay? | Hành động cần làm |
| --- | --- | --- |
| Trước khi lấy khóa | Có | Trả về hoặc ném cancellation |
| Đang chờ khóa interruptible | Có | Để API ném InterruptedException |
| Đã lấy khóa, chưa thay đổi dữ liệu | Có | Thoát qua finally, unlock |
| Đang ghi tệp tạm | Có điều kiện | Đóng tài nguyên, xóa/quarantine temp |
| Tệp tạm đã xác minh, chưa commit | Có | Giữ bản cũ, dọn temp nếu an toàn |
| Đã ghi commit intent hoặc bắt đầu publish | Không nên bỏ dở tùy ý | Hoàn tất bước commit hoặc để recovery phân loại trạng thái |
| Publish đã hoàn tất | Không rollback chỉ vì interrupt đến muộn | Ghi nhận commit, trả trạng thái đã cập nhật |

Điểm chuyển quan trọng là **commit boundary**. Trước ranh giới đó, hủy thường có thể bỏ bản mới và giữ bản cũ. Sau ranh giới, thao tác có thể đã thay đổi trạng thái công khai; phải xác định kết quả thực tế và ghi nhận commit hoặc recovery.

### 6.1. Kiểm tra cancellation trước khi lấy khóa

Nếu yêu cầu đã bị hủy trước khi bắt đầu, đừng tạo tệp tạm hoặc thực hiện I/O không cần thiết:

    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Tác vụ đã bị hủy");
    }

Kiểm tra này không thay thế timed/interruptible lock; nó chỉ tránh bắt đầu công việc khi tín hiệu hủy đã có sẵn.

### 6.2. Kiểm tra sau khi lấy khóa

Một luồng có thể nhận interrupt ngay sau khi lấy khóa. Kiểm tra trước khi bắt đầu thay đổi dữ liệu:

    lock.lockInterruptibly();
    try {
        if (Thread.interrupted()) {
            throw new InterruptedException("Bị hủy trước khi cập nhật");
        }
        prepareAndCommit();
    } finally {
        lock.unlock();
    }

Trong ví dụ, Thread.interrupted() xóa cờ interrupt rồi ném ngoại lệ. Nếu phương thức không ném InterruptedException lên caller, cần cân nhắc khôi phục cờ bằng Thread.currentThread().interrupt() trước khi trả về.

### 6.3. Không kiểm tra cancellation giữa các thao tác commit không thể tách

Không nên thêm kiểm tra interrupt sau mỗi dòng lệnh một cách máy móc. Nếu một chuỗi thao tác cần hoàn tất để giữ invariant, kiểm tra giữa chuỗi có thể làm giao dịch dừng ở trạng thái nửa chừng.

Ví dụ, sau khi ghi journal COMMITTING và bắt đầu thay con trỏ hiện hành, một interrupt đến không nên khiến ứng dụng xóa journal hoặc backup. Hãy hoàn tất commit nếu có thể; nếu thao tác thất bại, giữ lại bằng chứng cho recovery.

## 7. Xử lý InterruptedException đúng cách

Các API như lockInterruptibly(), tryLock(timeout, unit), Thread.sleep() và nhiều thao tác chờ khác ném InterruptedException. Khi ngoại lệ này được ném, trạng thái interrupt thường đã được xóa.

Nếu phương thức có thể truyền ngoại lệ lên, khai báo nó:

    UpdateResult update() throws InterruptedException, IOException {
        lock.lockInterruptibly();
        try {
            return doUpdate();
        } finally {
            lock.unlock();
        }
    }

Nếu không thể truyền ngoại lệ lên, khôi phục trạng thái interrupt:

    try {
        update();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return UpdateResult.CANCELLED;
    }

Không nuốt ngoại lệ rồi tiếp tục công việc như bình thường:

    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        // Sai: bỏ qua tín hiệu hủy
    }

Nếu bỏ qua interrupt, caller có thể nghĩ tác vụ đã hủy trong khi nó vẫn tiếp tục cập nhật tệp.

## 8. Xử lý lỗi khi đang giữ khóa

Một lỗi I/O trong vùng tới hạn không tự giải phóng khóa ReentrantLock. finally vẫn phải gọi unlock(). Đồng thời, ứng dụng cần phân biệt lỗi xảy ra trước commit với lỗi xảy ra sau khi commit bắt đầu.

### 8.1. Lỗi trước commit

Nếu lỗi xảy ra khi đang tạo hoặc xác minh tệp tạm, tệp đích cũ chưa bị thay đổi. Ứng dụng có thể:

1. Đóng stream/channel.
2. Giữ nguyên tệp đích.
3. Xóa hoặc chuyển tệp tạm vào quarantine.
4. Ghi log và trả lỗi cho caller.
5. Giải phóng khóa trong finally.

Không được xóa backup hoặc dữ liệu staging khác nếu chúng cần cho một lần recovery đang diễn ra.

### 8.2. Lỗi trong hoặc sau commit

Nếu Files.move hoặc thao tác publish ném lỗi, không phải lúc nào cũng có thể suy ra trạng thái cuối chỉ từ exception. Provider có thể đã thực hiện một phần thay đổi trước khi lỗi được báo, hoặc caller có thể mất kết nối trong lúc trạng thái được cập nhật.

Hãy giữ journal và các tệp liên quan. Khi có thể, so sánh hash của target với hash cũ và hash mới:

- Target khớp hash cũ: bản cũ vẫn hiện hành.
- Target khớp hash mới: publish đã hoàn tất.
- Target không khớp cả hai: trạng thái không hợp lệ, cần recovery.
- Target không tồn tại nhưng backup hợp lệ: phục hồi hoặc tiếp tục theo journal.

Không tự động xóa temp/backup trong trường hợp trạng thái chưa xác định.

### 8.3. Lỗi cleanup không được che lỗi chính

Giả sử thao tác ghi ném IOException, sau đó Files.deleteIfExists(temp) trong finally cũng ném lỗi. Nếu không xử lý, lỗi cleanup có thể che nguyên nhân ban đầu.

Có thể thêm lỗi cleanup vào danh sách suppressed:

    Throwable failure = null;
    try {
        writeAndPublish();
    } catch (IOException | InterruptedException
             | RuntimeException | Error e) {
        failure = e;
        throw e;
    } finally {
        try {
            cleanupTemporaryFiles();
        } catch (IOException cleanupError) {
            if (failure != null) {
                failure.addSuppressed(cleanupError);
            } else {
                throw cleanupError;
            }
        }
    }

Ví dụ trên giả định cleanupTemporaryFiles() chỉ xóa những tệp chắc chắn không còn cần cho recovery. Nếu giao dịch đã vào trạng thái commit chưa xác định, cleanup phải giữ lại artifacts thay vì xóa.

## 9. Mẫu triển khai: timeout khi chờ khóa

Ví dụ sau giới hạn thời gian chờ khóa. Thời gian xử lý bên trong khóa vẫn có thể lâu hơn:

    UpdateResult updateWithLockTimeout(
            byte[] content,
            long lockWait,
            TimeUnit unit)
            throws IOException, InterruptedException {

        boolean acquired = lock.tryLock(lockWait, unit);
        if (!acquired) {
            return UpdateResult.BUSY;
        }

        try {
            if (Thread.interrupted()) {
                throw new InterruptedException(
                    "Bị hủy sau khi lấy khóa"
                );
            }
            return writeAndPublish(content);
        } finally {
            lock.unlock();
        }
    }

Phương thức trả BUSY khi không lấy được khóa trong thời gian cho phép. Nếu bị interrupt trong khi chờ hoặc trước bước xử lý, nó truyền InterruptedException lên caller. Dù writeAndPublish ném IOException, khóa vẫn được giải phóng.

## 10. Mẫu triển khai: deadline cho các bước có thể hủy

Có thể truyền deadline vào các bước chuẩn bị. Khi hết thời gian, dừng trước commit và giữ nguyên bản cũ:

    static void checkDeadline(long deadlineNanos)
            throws TimeoutException {
        if (System.nanoTime() - deadlineNanos >= 0) {
            throw new TimeoutException("Đã hết thời gian cập nhật");
        }
    }

Một quy trình có thể gọi kiểm tra:

    checkDeadline(deadlineNanos);
    writeTemporaryFile(temp, content);

    checkDeadline(deadlineNanos);
    forceTemporaryFile(temp);

    checkDeadline(deadlineNanos);
    validateTemporaryFile(temp);

    // Từ đây bắt đầu commit; không hủy tùy tiện.
    writeCommitIntent();
    publishNewVersion();
    writeCommitComplete();

Các hàm trên chỉ minh họa thứ tự. Nếu một lời gọi đang chạy bị chặn, deadline không tự cắt ngang nó. Hãy thiết kế I/O, giới hạn kích thước, retry và provider phù hợp để thời gian thực tế có thể kiểm soát.

Nếu TimeoutException xảy ra trước commit, có thể dọn tệp tạm sau khi đóng tài nguyên. Nếu timeout đến sau khi commit intent được ghi hoặc publish đã bắt đầu, không được giả định giao dịch chưa thay đổi dữ liệu; phải đọc journal và xác minh trạng thái.

## 11. Tách chuẩn bị khỏi commit để rút ngắn thời gian giữ khóa

Không nên giữ khóa trong lúc thực hiện công việc CPU hoặc I/O dài nếu có thể tách an toàn. Một cách tổ chức là:

1. Đọc snapshot và version hiện tại.
2. Serialize, kiểm tra schema và tạo tệp tạm riêng bên ngoài khóa.
3. Lấy khóa với timeout.
4. Đọc lại version hiện tại dưới khóa.
5. Nếu version đã đổi, từ chối hoặc xây dựng lại dựa trên dữ liệu mới.
6. Ghi commit intent, publish và xác minh.
7. Nhả khóa.

Tệp tạm phải có tên duy nhất và không được xem là hiện hành. Khi vào vùng khóa, writer phải kiểm tra optimistic version hoặc hash để tránh publish kết quả được tính từ snapshot cũ.

Ví dụ:

    PreparedUpdate prepared = prepareOutsideLock(input);
    try {
        if (!lock.tryLock(250, TimeUnit.MILLISECONDS)) {
            return UpdateResult.BUSY;
        }
        try {
            if (!currentVersion().equals(prepared.expectedVersion())) {
                return UpdateResult.CONFLICT;
            }
            return commitPrepared(prepared);
        } finally {
            lock.unlock();
        }
    } finally {
        prepared.closeIfNotCommitted();
    }

PreparedUpdate là kiểu dữ liệu do ứng dụng định nghĩa để quản lý tệp tạm và metadata. closeIfNotCommitted() chỉ xóa tệp tạm khi chắc chắn nó chưa được chuyển quyền sở hữu cho recovery. Nếu commit có trạng thái chưa xác định, cần đánh dấu artifact được giữ lại.

Tách giai đoạn giúp giảm thời gian khóa nhưng không thể áp dụng mù quáng. Nếu chuẩn bị phụ thuộc vào nội dung bản cũ, cần xác minh version/hash dưới khóa trước khi commit.

## 12. Không giữ khóa trong lúc chờ những việc không cần thiết

Thời gian giữ khóa dài làm tăng tranh chấp và nguy cơ timeout. Tránh:

- Gọi API mạng hoặc chờ phản hồi người dùng trong vùng khóa.
- Gọi Thread.sleep() để retry khi vẫn đang giữ khóa.
- Chờ một Future mà tác vụ đó cần cùng khóa để hoàn tất.
- Thực hiện hash toàn bộ kho dữ liệu khi chỉ cần xác minh một bản ghi.
- Giữ khóa trong lúc nén hoặc truyền backup ra thiết bị từ xa nếu có thể dùng snapshot bất biến.

Nếu cần retry, nhả khóa trước khi backoff rồi thử lại với deadline còn lại. Nếu cần backup nhất quán, tạo snapshot hoặc giữ một version bất biến thay vì khóa toàn bộ kho trong thời gian truyền dữ liệu.

## 13. Deadlock và thứ tự lấy nhiều khóa

Timeout và cancellation không thay thế thiết kế thứ tự khóa. Hai luồng có thể deadlock nếu lấy nhiều khóa theo thứ tự ngược nhau:

- Luồng A lấy khóa khách hàng rồi chờ khóa chỉ mục.
- Luồng B lấy khóa chỉ mục rồi chờ khóa khách hàng.

Để giảm nguy cơ:

- Quy định một thứ tự toàn cục khi lấy nhiều khóa.
- Giữ vùng khóa nhỏ.
- Tránh gọi callback hoặc mã bên ngoài khi đang giữ khóa.
- Dùng timed acquisition khi cần thoát khỏi chờ lâu.
- Ghi nhận thông tin thread và khóa khi phát hiện timeout.

Nếu dùng nhiều khóa, khi không lấy được khóa tiếp theo, giải phóng các khóa đã lấy theo thứ tự ngược rồi retry ngoài vùng khóa. Không tiếp tục chờ trong khi vẫn giữ một phần khóa nếu giao thức có thể tạo chu trình deadlock.

## 14. Khóa trong JVM và khóa liên tiến trình

ReentrantLock chỉ phối hợp các luồng dùng cùng đối tượng khóa trong cùng JVM. Nó không ngăn một tiến trình Java khác hoặc chương trình khác sửa cùng tệp.

FileLock của Java phối hợp truy cập ở mức file theo khả năng của hệ điều hành/provider. File lock có thể là advisory; mọi tiến trình phải tuân thủ cùng giao thức. Một số filesystem mạng có hành vi khóa khác biệt.

Nếu ứng dụng cần bảo vệ dữ liệu trước cả nhiều luồng lẫn nhiều tiến trình, có thể cần hai lớp phối hợp:

1. Khóa trong JVM để điều phối các luồng.
2. File lock hoặc giao thức liên tiến trình để điều phối các process.

Không giữ hai lớp khóa theo thứ tự khác nhau ở các code path. Quy định thứ tự lấy khóa nhất quán để tránh deadlock.

Khi luồng bị interrupt trong lúc chờ FileChannel.lock(), thao tác khóa trên channel có thể ném FileLockInterruptionException và đóng channel theo hợp đồng interruptible của NIO. Cần đóng tài nguyên và xử lý trạng thái lock theo đúng API; không dùng một ReentrantLock như thể nó thay thế được file lock liên tiến trình.

## 15. Kiểm thử cancellation, timeout và lỗi

Kiểm thử nên chứng minh cả trạng thái khóa lẫn trạng thái dữ liệu sau mỗi tình huống.

### 15.1. Kiểm thử chờ khóa

- Một luồng giữ khóa; luồng thứ hai dùng tryLock(timeout) và nhận false.
- Một luồng chờ bằng lockInterruptibly() rồi bị interrupt.
- Một luồng chờ timed lock rồi bị interrupt trước khi timeout.
- Sau mỗi trường hợp, xác minh luồng không lấy khóa không gọi unlock().
- Xác minh luồng sở hữu khóa vẫn giải phóng khóa trong finally.

### 15.2. Kiểm thử lỗi trong vùng khóa

- Đọc tệp ném IOException.
- Ghi tệp tạm thất bại giữa chừng.
- force(true) ném lỗi.
- Parse hoặc checksum tệp tạm thất bại.
- Tạo backup thất bại.
- Publish ném lỗi hoặc kết quả không xác định.
- Cleanup cũng ném lỗi trong khi đã có lỗi chính.

Sau mỗi test, xác minh khóa có thể được luồng khác lấy và tệp đích ở trạng thái hợp lệ hoặc được đánh dấu cần recovery.

### 15.3. Kiểm thử cancellation tại từng điểm

- Trước khi lấy khóa.
- Trong khi chờ khóa.
- Sau khi lấy khóa nhưng trước khi tạo temp.
- Trong lúc ghi temp.
- Sau khi temp đã xác minh nhưng trước commit.
- Sau khi ghi commit intent.
- Trong hoặc ngay sau publish.

Kỳ vọng khác nhau theo điểm hủy. Trước commit, bản cũ phải giữ nguyên. Sau khi commit bắt đầu, journal và hash phải cho phép xác định bản cũ hay bản mới đang hiện hành.

### 15.4. Kiểm thử deadline

- Khóa không được cấp trước lock wait timeout.
- Tác vụ hết deadline trong lúc chuẩn bị; không publish.
- Tác vụ hết deadline sau commit intent; recovery xác định kết quả.
- Nhiều lần retry dùng chung deadline, không reset timeout mỗi lần.
- Một thao tác I/O chậm cho thấy lock timeout không giới hạn thời gian I/O.

### 15.5. Kiểm thử nhiều writer

Chạy hai hoặc nhiều writer cập nhật cùng bản ghi. Xác minh:

- Không có lost update ngoài chính sách.
- Version/hash được kiểm tra lại trước commit.
- Tệp tạm không bị dùng chung.
- Backup không bị ghi đè.
- Lock được giải phóng khi một writer bị interrupt hoặc ném exception.
- Reader không thấy nội dung bị ghi dở.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi unlock() ngoài finally | Exception làm khóa bị giữ | Đặt unlock trong finally sau khi acquire |
| Gọi unlock() khi tryLock() trả false | IllegalMonitorStateException | Chỉ unlock trong nhánh acquire thành công |
| Dùng lock() khi cần hủy lúc chờ | Interrupt không làm lời gọi thoát | Dùng lockInterruptibly() hoặc timed tryLock |
| Nghĩ cancel(true) dừng ngay tác vụ | Tác vụ có thể vẫn tiếp tục | Thiết kế cancellation hợp tác |
| Dùng lock timeout làm operation timeout | I/O có thể chạy quá hạn | Truyền deadline và kiểm tra tại điểm an toàn |
| Bắt rồi bỏ qua InterruptedException | Tác vụ tiếp tục ngoài ý muốn | Truyền lên hoặc khôi phục interrupt |
| Hủy giữa commit | Target/journal có thể không nhất quán | Định nghĩa commit boundary và recovery |
| Xóa temp/backup sau lỗi không rõ trạng thái | Mất bằng chứng phục hồi | Giữ artifacts khi commit chưa xác định |
| Giữ khóa khi sleep/retry | Tăng tranh chấp hoặc deadlock | Nhả khóa trước backoff |
| Dùng ReentrantLock cho nhiều process | Process khác vẫn sửa tệp | Bổ sung file lock hoặc giao thức liên tiến trình |

## 17. Nguyên tắc cần ghi nhớ

- Luôn giải phóng ReentrantLock trong finally sau khi acquire thành công.
- synchronized tự nhả monitor nhưng không hỗ trợ timeout hay interruptible acquisition.
- Interrupt là tín hiệu hợp tác; Future.cancel(true) không chứng minh tác vụ đã dừng.
- Dùng lockInterruptibly() hoặc tryLock(timeout, unit) khi cần hủy trong lúc chờ.
- Timeout lấy khóa chỉ giới hạn thời gian chờ khóa, không giới hạn thời gian I/O.
- Dùng System.nanoTime() để tính deadline và truyền thời gian còn lại qua các bước.
- Kiểm tra cancellation tại điểm an toàn, đặc biệt trước commit.
- Sau khi commit bắt đầu, hoàn tất hoặc để recovery xác định trạng thái; không dọn artifacts mù quáng.
- Truyền InterruptedException lên caller hoặc khôi phục cờ interrupt nếu không thể truyền.
- Giữ lỗi chính và thêm lỗi cleanup dưới dạng suppressed.
- Rút ngắn vùng khóa; chuẩn bị dữ liệu ngoài khóa khi có thể và xác minh version trước commit.
- ReentrantLock bảo vệ trong JVM; FileLock phục vụ phối hợp liên tiến trình theo giới hạn provider.
- Kiểm thử timeout, interrupt, I/O failure, commit ambiguity và nhiều writer.

Xử lý hủy, timeout và lỗi đúng cách giúp vùng giữ khóa luôn có điểm thoát rõ ràng. Khi khóa được giải phóng có kỷ luật, các điểm hủy được đặt theo ranh giới giao dịch và journal hỗ trợ phục hồi, ứng dụng có thể tiếp tục bảo vệ dữ liệu ngay cả khi tác vụ cập nhật không hoàn tất như dự kiến.
