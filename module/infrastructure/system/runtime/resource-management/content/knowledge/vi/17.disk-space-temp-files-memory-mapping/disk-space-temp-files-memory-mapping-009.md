# Hành vi xóa hoặc thay thế tệp đang mở theo hệ điều hành

## 1. Vì sao xóa một tệp đang mở lại khác nhau giữa các hệ điều hành?

Ứng dụng có thể mở một tệp để đọc, ghi hoặc ánh xạ vào bộ nhớ. Trong lúc một thread vẫn giữ stream, channel hoặc mapping, một thread khác có thể muốn xóa tệp, đổi tên hoặc thay thế nội dung tại cùng đường dẫn. Kết quả phụ thuộc hệ điều hành, filesystem, cách handle được mở và API đang sử dụng.

Trên Unix/Linux, tên tệp trong thư mục và đối tượng file đang được process mở là hai khái niệm riêng. unlink() có thể gỡ tên khỏi thư mục trong khi descriptor hoặc memory mapping vẫn giữ đối tượng file sống. Process đang giữ descriptor tiếp tục truy cập nội dung; dung lượng chỉ được giải phóng khi không còn hard link, descriptor hay mapping giữ file.

Trên Windows, thao tác xóa và đổi tên chịu ảnh hưởng bởi share mode của các handle đang mở. Nếu handle không cho phép chia sẻ quyền delete, thao tác có thể thất bại. Khi việc xóa được chấp nhận trong khi handle khác còn mở, file có thể ở trạng thái chờ xóa cho tới khi các reference liên quan được đóng. Memory mapping cũng có thể ảnh hưởng tới khả năng xóa hoặc thay thế.

Trong module RUNTIME_RESOURCE_MANAGEMENT, hành vi này liên quan tới file descriptor, disk space, temporary files, memory mapping và vòng đời I/O. Bài này giải thích:

- Khác biệt giữa directory entry, file object và open handle.
- unlink, rename và replace trên POSIX.
- Delete sharing, delete-pending và handle trên Windows.
- Hành vi của Java Files.delete(), Files.move() và FileChannel.
- Ảnh hưởng của memory-mapped file và file đã bị xóa khỏi tên.
- Cách thay thế file an toàn bằng temporary file.
- Cách kiểm thử portable và chẩn đoán file vẫn chiếm dung lượng.

## 2. Tách biệt tên tệp và đối tượng file

Một đường dẫn như /var/data/config.json là tên dùng để tìm một directory entry. Khi process mở tệp, kernel tạo hoặc tham chiếu trạng thái mở và trả về descriptor/handle cho process.

Có thể hình dung:

    Directory entry
      "config.json"
            |
            v
       File object
       / inode
            ^
            |
    Open descriptor / handle
            |
            v
       Application

Tên trong thư mục có thể bị đổi hoặc gỡ trong khi một process vẫn giữ reference tới file object. Vì vậy, ba câu hỏi khác nhau cần được trả lời riêng:

1. Đường dẫn còn tồn tại để process mới mở không?
2. Process hiện tại còn descriptor/handle hoặc mapping tới file object không?
3. Các block dữ liệu trên đĩa đã được giải phóng chưa?

Một lệnh delete thành công thường trả lời câu hỏi đầu tiên. Nó không tự động chứng minh câu hỏi thứ hai và thứ ba cũng đã chuyển sang trạng thái đã đóng/đã giải phóng.

### 2.1. Hard link và symbolic link

Một file có thể có nhiều hard link trỏ tới cùng inode trên filesystem POSIX. Xóa một tên chỉ giảm số hard link; dữ liệu vẫn tồn tại nếu còn hard link khác hoặc reference đang mở.

Symbolic link là một directory entry chứa đường dẫn đích. Trên POSIX, unlink symbolic link thường xóa chính link, không xóa file đích. Java Files.delete(path) cũng xóa đối tượng được chỉ định tại path, và với symbolic link sẽ xóa link thay vì đi theo link tới đích.

Test cleanup cần biết path là file thường hay symbolic link. Nếu ứng dụng vô tình resolve link trước khi xóa, nó có thể xóa nhầm đích ngoài thư mục tạm dự kiến.

### 2.2. Một đường dẫn có thể trỏ tới file mới sau khi replace

Khi một file được thay thế bằng một file khác cùng path, descriptor cũ có thể tiếp tục trỏ tới file object cũ, còn lần mở mới theo path nhận file object mới. Vì vậy, hai reader cùng dùng tên config.json có thể đọc hai phiên bản khác nhau nếu một reader mở trước và reader kia mở sau thao tác replace.

Đây là hành vi có thể được dùng để triển khai cấu hình hoặc artifact theo kiểu atomic replacement, nhưng cần hiểu reader nào đang giữ phiên bản cũ và khi nào phiên bản cũ được giải phóng.

## 3. POSIX unlink: xóa tên nhưng giữ file đang mở

Trên POSIX, unlink() xóa một directory entry. Nếu đó là tên cuối cùng của file nhưng process vẫn giữ descriptor đang mở, file object và nội dung vẫn tồn tại cho tới khi reference cuối cùng được đóng.

Ví dụ trên Linux:

    int fd = open("report.tmp", O_RDONLY);
    unlink("report.tmp");

Sau unlink():

- Tên report.tmp không còn xuất hiện trong directory.
- Process đang giữ fd vẫn có thể đọc file.
- Process khác không thể mở file bằng tên đã bị xóa.
- Dữ liệu vẫn chiếm block trên filesystem khi descriptor còn giữ file.
- Khi descriptor cuối cùng và mọi hard link còn lại được đóng/xóa, filesystem mới có thể thu hồi inode và block dữ liệu.

Đây là lý do một process có thể làm đầy disk dù file không còn xuất hiện trong thư mục.

### 3.1. File đã xóa nhưng vẫn mở

Trên Linux, /proc/<pid>/fd có thể hiển thị descriptor trỏ tới file có hậu tố deleted. Công cụ lsof thường có thể liệt kê các file đã unlink nhưng vẫn đang được mở.

Một log file được rotate bằng cách rename/unlink trong khi JVM vẫn giữ stream cũ là ví dụ thường gặp. JVM tiếp tục ghi vào file object cũ, trong khi path log hiện tại có thể trỏ tới file mới. Nếu logger không reopen đúng cách, dữ liệu tiếp tục đi vào file đã bị unlink và disk space không được thu hồi.

### 3.2. Dung lượng chỉ được thu hồi khi reference cuối cùng biến mất

Để block dữ liệu được giải phóng, cần không còn hard link và không còn descriptor, mapping hoặc reference kernel giữ file object. Đóng một descriptor không đủ nếu descriptor khác được tạo bằng dup(), process con kế thừa hoặc memory mapping vẫn tồn tại.

Vì vậy, khi điều tra disk space, cần tìm cả FD đang mở và mapping, không chỉ tìm tên file trong thư mục.

## 4. POSIX rename và thay thế file đang mở

Trên POSIX, rename() thay đổi directory entry. Khi thay một file đích đã tồn tại bằng file nguồn trên cùng filesystem, thao tác rename thường có tính atomic đối với việc tra cứu tên: process quan sát path sẽ thấy file cũ hoặc file mới, không thấy trạng thái trung gian là path bị xóa rồi mới tạo lại.

Ví dụ:

    write("config.json.tmp");
    fsync(temp_fd);
    rename("config.json.tmp", "config.json");

Sau khi rename thành công:

- Path config.json trỏ tới file mới.
- Descriptor đã mở config.json trước đó vẫn tham chiếu file cũ.
- Reader mở config.json sau rename sẽ nhận file mới.
- File cũ được thu hồi khi không còn descriptor, mapping hoặc hard link giữ nó.

Atomic rename không có nghĩa mọi reader đang chạy tự chuyển sang file mới. Reader cũ vẫn đọc file object cũ.

### 4.1. Cùng filesystem là điều kiện quan trọng

Atomic rename POSIX thường yêu cầu nguồn và đích nằm trên cùng filesystem. Nếu temporary file nằm ở filesystem khác, rename có thể thất bại với EXDEV. Khi đó ứng dụng phải copy sang filesystem đích rồi publish theo một quy trình khác; copy không có cùng tính atomic với rename.

Vì vậy, nếu cần atomic replacement, tạo temporary file trong cùng directory hoặc ít nhất cùng filesystem với target.

### 4.2. Atomic visibility khác với crash durability

Rename atomic giúp reader không thấy file đích ở trạng thái ghi dở. Nó không tự bảo đảm dữ liệu sẽ tồn tại sau mất điện hoặc kernel crash.

Nếu yêu cầu durability nghiêm ngặt trên POSIX, quy trình thường cần flush dữ liệu file tạm xuống storage trước khi rename, rồi đồng bộ directory metadata theo yêu cầu filesystem/platform. FileChannel.force(true) hoặc fsync() có vai trò riêng; đồng bộ directory không có API portable giống nhau trong mọi runtime.

Không đánh đồng atomic visibility với durable commit.

## 5. Windows: share mode và delete-pending

Trên Windows, khi mở file, caller chỉ định các quyền chia sẻ cho những handle khác, thường gồm FILE_SHARE_READ, FILE_SHARE_WRITE và FILE_SHARE_DELETE. Nếu một handle đang mở không cho phép chia sẻ quyền delete, thao tác xóa hoặc đổi tên từ process khác có thể thất bại với lỗi sharing violation hoặc access denied.

Điều này khác với mô hình POSIX nơi unlink một file đang mở thường được phép.

### 5.1. FILE_SHARE_DELETE

Nếu các handle liên quan được mở với quyền chia sẻ delete, hệ điều hành có thể chấp nhận yêu cầu xóa trong khi handle khác còn mở. Việc xóa thực tế có thể được trì hoãn cho tới khi các handle và mapping liên quan được đóng.

Chi tiết phụ thuộc API, filesystem, sharing flags và các handle đang tồn tại. Không nên giả định mọi file mở trên Windows đều có thể xóa ngay hoặc mọi file đang mở đều không thể xóa.

### 5.2. Delete-pending

Một file có thể được đánh dấu chờ xóa. Trong trạng thái này, path có thể không còn sử dụng được cho việc mở mới theo cách thông thường, nhưng object vẫn tồn tại cho các handle đã mở cho tới khi điều kiện xóa được hoàn tất.

Nếu ứng dụng nhận lỗi khi xóa file đang mở trên Windows, cần kiểm tra:
- Handle nào đang giữ file?
- Handle đó có cho phép FILE_SHARE_DELETE không?
- Có memory-mapped view hoặc section object còn tồn tại không?
- Antivirus, indexer hoặc process khác có đang mở file không?
- API đang dùng có yêu cầu đóng handle trước khi rename/delete không?

Không dùng retry vô hạn để che giấu sharing violation. Đóng resource do ứng dụng sở hữu, retry có giới hạn nếu lỗi được xác định là tạm thời, và ghi nhận handle còn giữ file.

### 5.3. Không áp dụng semantics POSIX cho Windows

Một thiết kế dựa vào việc unlink file đang mở rồi tiếp tục đọc qua descriptor có thể hoạt động trên Linux nhưng thất bại trên Windows. Nếu ứng dụng cần portable, phải thiết kế lifecycle để đóng handle trước khi xóa/replace hoặc có chiến lược riêng theo nền tảng.

## 6. Hành vi của Java Files.delete() và deleteIfExists()

Java NIO cung cấp:

    Files.delete(path);
    boolean deleted = Files.deleteIfExists(path);

delete() ném IOException nếu không thể xóa. deleteIfExists() trả false khi path không tồn tại, nhưng vẫn có thể ném IOException khi thao tác thất bại.

Java không đảm bảo mọi filesystem provider có cùng hành vi đối với file đang mở. Hành vi phụ thuộc OS và provider. Trên POSIX, delete có thể gỡ tên trong khi descriptor vẫn mở. Trên Windows, thao tác có thể thất bại nếu sharing mode của handle không cho phép delete.

### 6.1. File.delete() và Files.delete()

File.delete() trả boolean, thường cung cấp ít thông tin lỗi hơn. Files.delete() dùng exception có thể giúp phân loại NoSuchFileException, DirectoryNotEmptyException, AccessDeniedException hoặc lỗi I/O khác.

Với code cần xử lý lỗi production, ưu tiên API NIO và ghi nhận nguyên nhân cụ thể. Đừng chuyển mọi IOException thành “file không tồn tại”.

### 6.2. Xóa directory khác xóa regular file

Directory thường chỉ xóa được khi rỗng theo API/filesystem semantics. Nếu còn entry bên trong, Files.delete() có thể ném DirectoryNotEmptyException. Việc xóa đệ quy cần xác định symlink semantics để không đi theo link ra ngoài cây temporary directory.

### 6.3. deleteOnExit không phải cleanup production

File.deleteOnExit() đăng ký xóa khi JVM kết thúc bình thường. Nó không giải quyết cleanup khi process bị kill, crash hoặc host mất điện; các đăng ký cũng có thể tích lũy trong process lâu sống. Không dùng deleteOnExit làm cơ chế quản lý temp file cho server có tải liên tục.

Ưu tiên try-with-resources, cleanup trong finally và một cơ chế dọn orphan temp file có kiểm soát khi startup hoặc theo lịch.

## 7. Java Files.move() và atomic replacement

Java NIO dùng Files.move() để đổi tên hoặc chuyển file:

    Files.move(source, target, StandardCopyOption.REPLACE_EXISTING);

REPLACE_EXISTING yêu cầu thay target nếu target tồn tại, trong phạm vi provider hỗ trợ. Trên Windows, thao tác có thể thất bại nếu target hoặc source đang được mở theo sharing mode không cho phép thay thế.

Có thể yêu cầu atomic move:

    Files.move(
        temporary,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );

### 7.1. ATOMIC_MOVE có giới hạn portability

Nếu provider không hỗ trợ atomic move, Java có thể ném AtomicMoveNotSupportedException. Khi ATOMIC_MOVE được chỉ định, các option khác bị bỏ qua theo hợp đồng API và hành vi khi target đã tồn tại phụ thuộc implementation: provider có thể thay target hoặc từ chối.

Vì vậy, không giả định kết hợp ATOMIC_MOVE và REPLACE_EXISTING luôn thay target giống nhau trên mọi provider. Cần kiểm thử trên filesystem triển khai và xác định fallback rõ ràng.

### 7.2. Fallback không được âm thầm phá atomicity

Nếu atomic move không được hỗ trợ, fallback copy rồi delete có thể để reader nhìn thấy file đích ghi dở. Nếu tính đúng đắn yêu cầu atomic visibility, hãy báo lỗi hoặc dùng cơ chế publish khác có semantics được chấp nhận; không âm thầm hạ guarantee.

### 7.3. Metadata của file mới

Khi thay target bằng file tạm, file mới có thể mang permission, owner, ACL, timestamp hoặc metadata khác file cũ. Nếu ứng dụng yêu cầu giữ metadata, phải sao chép/thiết lập theo policy trước khi publish.

Cũng cần cân nhắc file watcher, backup agent và process đang đọc file cũ. Atomic replacement chỉ đổi path entry; không tự cập nhật cache hoặc handle đang mở.

## 8. Memory-mapped file và xóa/thay thế

Memory mapping ánh xạ nội dung file vào không gian địa chỉ của process. Trong Java, FileChannel.map() trả về MappedByteBuffer.

Một đặc điểm quan trọng của FileChannel mapping là mapping đã được thiết lập không phụ thuộc vào FileChannel đã tạo ra nó; đóng channel không tự động làm mapping mất hiệu lực. Mapping có lifetime riêng và buffer có thể tiếp tục giữ file mapping sau khi channel đóng.

### 8.1. POSIX mapping sau unlink

Trên Unix/Linux, một file đã unlink vẫn có thể được truy cập qua memory mapping đang tồn tại. Tên file đã mất nhưng mapping giữ các page/file object cần thiết. Block dữ liệu chỉ được thu hồi khi mapping và các reference khác không còn.

Do đó, đóng FileChannel mà vẫn giữ MappedByteBuffer không đảm bảo disk space được giải phóng.

### 8.2. Windows mapping và delete/replace

Trên Windows, file mapping/section và các handle đang mở có thể ngăn xóa hoặc thay thế file, tùy share mode và API. Có thể cần đóng mọi view và handle liên quan trước khi delete/rename thành công.

Ứng dụng portable nên quản lý mapping như một resource độc lập: xác định owner, thời điểm không còn thread truy cập, cách unmap/close theo API đang dùng và thứ tự trước khi xóa file.

### 8.3. Giải phóng MappedByteBuffer

Các JDK truyền thống không cung cấp API public, portable để unmap mọi MappedByteBuffer ngay lập tức. Mapping thường được giải phóng khi buffer và reference liên quan trở nên unreachable và được runtime thu hồi; thời điểm không xác định.

Một số JDK mới cung cấp API mapping gắn với Arena/MemorySegment trong Foreign Function & Memory API, cho phép quản lý lifetime theo arena. Khả năng và API cụ thể phụ thuộc phiên bản JDK; chỉ dùng khi runtime mục tiêu hỗ trợ.

Không dùng reflection vào cleaner nội bộ của JDK như một giải pháp portable. Nếu cần xóa/replace file ngay lập tức trên Windows, hãy thiết kế mapping lifecycle và API unmap phù hợp với JDK được hỗ trợ.

## 9. Temporary file và chiến lược publish an toàn

Một mẫu phổ biến để cập nhật file là tạo temp file, ghi hoàn chỉnh, đóng/flush rồi thay thế target.

    Path temporary = Files.createTempFile(
        target.getParent(),
        "config-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeContent(channel, data);
            channel.force(true);
        }

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }

Đây là skeleton; cần điều chỉnh option theo cách tạo temp file, quyền truy cập, provider và yêu cầu durability. Nếu atomic move không hỗ trợ, xử lý rõ thay vì tự động copy không atomic.

### 9.1. Tạo temp file cùng filesystem

Đặt temp file trong cùng directory với target giúp tăng khả năng source và target nằm cùng filesystem, điều kiện thường cần cho atomic rename. Không tạo temp trong thư mục hệ thống khác filesystem rồi kỳ vọng rename atomic.

### 9.2. Đóng writer trước khi move

Đóng stream/channel trước khi publish giúp flush buffer của wrapper và tránh handle của chính writer cản trở replace trên một số nền tảng. Nếu yêu cầu dữ liệu bền vững, force/sync trước khi move theo contract của storage.

### 9.3. Cleanup khi publish thất bại

Nếu ghi hoặc move thất bại, temp file cần được xóa. Nhưng cleanup cũng có thể thất bại do sharing violation, permission hoặc disk/filesystem issue. Ghi nhận lỗi cleanup và giữ đường dọn orphan file về sau.

Không xóa file tạm chỉ dựa trên tên prefix nếu process khác có thể đang sử dụng file đó. Cơ chế scavenger cần nhận diện owner, age threshold, lock/lease hoặc metadata để tránh xóa nhầm temp file đang hoạt động.

## 10. Log rotation và file đang được ghi

Log rotation là ví dụ thực tế của file đang mở bị đổi tên hoặc thay thế.

Trên Linux, một process có thể tiếp tục ghi vào file đã được rename hoặc unlink qua FD cũ. Tạo file mới cùng path không tự chuyển logger sang FD mới. Nếu logger không được signal hoặc cấu hình để reopen, log tiếp tục đi vào file cũ và dung lượng có thể không giảm.

Trên Windows, rename/delete log có thể thất bại nếu logger giữ handle không cho chia sẻ delete. Framework logging thường có cơ chế rolling riêng; cần dùng lifecycle và policy của framework thay vì tự xóa file đang mở.

Sau rotation, xác minh:
- Logger đã chuyển sang file mới.
- FD/handle cũ đã đóng.
- Không còn file deleted chiếm disk.
- Retention policy không xóa file còn được reader hoặc backup process sử dụng.
- Retry khi file bị giữ có giới hạn và có metric.

## 11. Ảnh hưởng của open handle tới disk space

Một file đã bị unlink/đánh dấu xóa vẫn có thể chiếm dung lượng khi handle hoặc mapping còn sống. Trên Linux, điều này có thể làm:

- du không tính file vì tên không còn trong cây thư mục.
- df vẫn báo filesystem đã sử dụng block.
- lsof hiển thị file deleted còn mở.
- /proc/<pid>/fd có symlink tới deleted file.

Đây là một nguyên nhân phổ biến khiến df và du khác nhau.

### 11.1. Cách điều tra trên Linux

Một số lệnh hữu ích:

    lsof +L1
    lsof -p <pid>
    ls -l /proc/<pid>/fd
    df -h
    du -xhd1 /var

lsof +L1 tìm file có link count thấp/đã unlink nhưng còn mở theo cách công cụ hỗ trợ. So sánh process, FD, kích thước và thời gian mở. Đóng đúng owner hoặc restart có kiểm soát sau khi xác định nguyên nhân.

### 11.2. Disk space không nhất thiết giảm ngay sau close

Filesystem có thể dùng delayed allocation, journal hoặc snapshot. Dung lượng hiển thị có thể cập nhật theo cơ chế riêng. Hard link khác vẫn giữ file; snapshot hoặc filesystem feature có thể giữ block. Hãy xác định nguyên nhân trước khi kết luận descriptor chưa đóng.

### 11.3. Container và volume

Trong container, file tạm có thể nằm trên writable layer, tmpfs hoặc mounted volume. Giới hạn và cách accounting dung lượng khác nhau. Xóa file trong container không chắc giải phóng dung lượng ở host ngay nếu volume, overlay layer hoặc snapshot còn reference.

Theo dõi cả filesystem của container, mount và node. Đặt quota/ephemeral-storage budget cho temp file; tránh để tác vụ upload hoặc mapping tạo file không giới hạn.

## 12. Kiểm thử hành vi theo hệ điều hành

Không viết một test duy nhất giả định Linux và Windows có semantics xóa giống nhau. Chia test thành hai nhóm:

- **Portable contract tests:** kiểm tra ứng dụng đóng resource theo ownership, xử lý IOException và cleanup temp file theo API Java.
- **Platform behavior tests:** kiểm tra file đang mở có xóa/rename được không, mapping giữ file ra sao và provider trả lỗi nào trên OS cụ thể.

### 12.1. Test POSIX unlink

Trên Linux, test có thể:
1. Tạo file và mở FileChannel.
2. Xóa path bằng Files.delete().
3. Xác nhận path không còn tồn tại.
4. Đọc tiếp qua channel đang mở.
5. Đóng channel.
6. Kiểm tra descriptor/file object được giải phóng qua process-level instrumentation khi phù hợp.

Không dùng Files.exists(path) để suy ra descriptor đã đóng; path có thể không tồn tại trong khi channel còn hoạt động.

### 12.2. Test Windows sharing behavior

Trên Windows, tạo handle với share mode phù hợp rồi thử delete/rename. Java Files API không cho caller điều khiển mọi share flag một cách portable, nên test có thể cần native helper hoặc test riêng theo provider/runtime.

Không assert cứng rằng mọi FileChannel đang mở đều chặn delete, vì provider có thể mở handle với sharing mode khác nhau. Test cần cố định cách mở và môi trường.

### 12.3. Test memory mapping

Test mapping nên xác nhận:
- Mapping còn được dùng sau khi FileChannel đóng theo contract.
- File deletion/replace behavior được kiểm tra theo OS.
- Mapping được giải phóng khi owner đóng/unmap theo API khả dụng.
- Không có test dựa vào GC chạy ngay để giải phóng mapping.
- Không xóa temp directory trước khi mapping được cleanup trên nền tảng yêu cầu.

### 12.4. Test atomic replacement

Dùng reader thread liên tục mở path trong lúc writer tạo temp file và replace. Reader chỉ nên thấy phiên bản cũ hoặc mới hoàn chỉnh nếu provider thực sự hỗ trợ atomic move theo contract được kiểm thử.

Chạy test trên filesystem triển khai thực tế; filesystem network, container volume và provider khác có thể có semantics khác local filesystem.

## 13. Race giữa reader, writer và delete

Một số race cần được thiết kế rõ:

- Reader mở file ngay trước replace: reader giữ phiên bản cũ.
- Reader mở file ngay sau replace: reader nhận phiên bản mới.
- Delete chạy khi writer còn mở: kết quả phụ thuộc OS/share mode.
- Cleanup temp chạy trong lúc async writer còn ghi: có thể xóa thất bại hoặc operation lỗi.
- Hai writer cùng publish: cần versioning, lock hoặc atomic compare-and-swap ở tầng ứng dụng.

Atomic rename không giải quyết xung đột logic giữa hai writer. Nếu cả hai cùng ghi temp và replace, writer hoàn tất sau có thể ghi đè phiên bản mới hơn dù dữ liệu cũ hơn. Cần kiểm soát version, lock hoặc serialization.

### 13.1. Không dùng path existence làm lock

Kiểm tra Files.exists() rồi tạo/xóa file không phải thao tác nguyên tử và có race. Dùng CREATE_NEW, file lock hoặc cơ chế coordination phù hợp nếu cần quyền tạo độc quyền.

File lock có semantics khác nhau giữa OS và filesystem; không dùng advisory lock như bảo đảm nếu mọi participant không tuân thủ.

## 14. Quy trình vận hành khi delete/replace thất bại

Khi xóa hoặc thay thế file đang mở thất bại:

1. Ghi nhận path, operation, OS, filesystem/provider và exception/error code.
2. Xác định process/handle đang giữ file.
3. Kiểm tra file có mapping, stream, channel, log writer hoặc backup reader không.
4. Xác định sharing mode nếu trên Windows.
5. Đóng resource do ứng dụng sở hữu theo lifecycle.
6. Nếu operation có thể retry, dùng retry có giới hạn, backoff và deadline.
7. Nếu file đã bị unlink nhưng disk không giảm trên Linux, tìm FD/mapping còn giữ.
8. Nếu temp file còn lại sau crash, xác định nó có đang được process khác dùng không trước khi cleanup.
9. Ghi metric số file tạm, dung lượng temp, delete failure và thời gian cleanup.
10. Chỉ tăng disk quota hoặc thay đổi policy sau khi hiểu nguyên nhân.

Không xóa cưỡng bức handle của process khác hoặc xóa toàn bộ temp directory khi chưa xác định ownership. Có thể làm hỏng tác vụ đang chạy hoặc dữ liệu đang được publish.

## 15. Những lỗi thường gặp

1. Cho rằng xóa path đồng nghĩa file object và dung lượng được giải phóng ngay.
2. Áp dụng POSIX unlink semantics cho Windows.
3. Nghĩ close FileChannel sẽ tự unmap MappedByteBuffer.
4. Dùng deleteOnExit làm cleanup chính cho server lâu sống.
5. Đặt temp file ở filesystem khác rồi kỳ vọng atomic rename.
6. Giả định ATOMIC_MOVE luôn thay target tồn tại trên mọi provider.
7. Fallback copy/delete nhưng vẫn tuyên bố atomic visibility.
8. Không đóng writer trước khi move/replace.
9. Xóa temp file đang được async task sử dụng.
10. Không xử lý suppressed exception khi cleanup thất bại.
11. Dùng Files.exists() như khóa đồng bộ.
12. Bỏ qua hard link, descriptor dup hoặc process con.
13. Thấy df và du khác nhau rồi tăng disk ngay mà không kiểm tra deleted-open file.
14. Retry sharing violation vô hạn.
15. Quên metadata/ACL của file mới sau atomic replacement.
16. Cho rằng file watcher và reader tự chuyển sang file mới sau rename.

## 16. Checklist review và kiểm thử

Trước khi triển khai logic xóa hoặc thay thế file, hãy xác nhận:

- Owner của stream, channel và mapping được xác định.
- Mọi đường success/error/cancel đều đóng resource theo contract.
- Code phân biệt path, directory entry và file object.
- POSIX behavior được kiểm thử riêng với Windows behavior.
- Hard link, symbolic link và descriptor duplication được cân nhắc.
- FileChannel close không bị nhầm với mapping release.
- Temp file được tạo trên cùng filesystem khi cần atomic move.
- ATOMIC_MOVE unsupported và target-exists behavior có policy rõ.
- Metadata, permission và ACL của file mới được thiết lập đúng.
- Writer được flush/force và đóng trước khi publish.
- Cleanup temp file có finally và cơ chế scavenger an toàn.
- Async operation kết thúc trước khi channel/mapping bị đóng.
- Log rotation reopen file mới và đóng FD cũ.
- Linux có chẩn đoán /proc, lsof và df/du khi file deleted vẫn chiếm dung lượng.
- Windows có kiểm tra sharing violation và handle/mapping.
- Test dùng latch/barrier để điều khiển race giữa read, write, cancel và delete.
- Có metric cho temp disk usage, open handle, delete failure và cleanup latency.

Hành vi xóa hoặc thay thế file đang mở phụ thuộc cách hệ điều hành quản lý tên tệp, handle và mapping. POSIX thường cho phép gỡ tên trong khi descriptor tiếp tục giữ file sống; Windows có thể từ chối hoặc trì hoãn delete tùy sharing mode và mapping. Hãy thiết kế ownership rõ, dùng temporary file cùng filesystem khi cần atomic replacement, và kiểm thử riêng trên nền tảng triển khai để tránh FD leak, disk space bị giữ và lỗi publish dữ liệu.

