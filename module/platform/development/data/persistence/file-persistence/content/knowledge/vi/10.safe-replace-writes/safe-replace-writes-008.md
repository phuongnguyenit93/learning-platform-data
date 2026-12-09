# Bảo vệ bản cũ khi bản mới ghi thất bại

Khi ứng dụng cập nhật một tệp dữ liệu, cách ghi trực tiếp vào tệp đích có thể phá hủy bản đang dùng trước khi bản mới hoàn chỉnh. Nếu tiến trình dừng giữa chừng, ổ đĩa hết dung lượng hoặc thao tác ghi gặp lỗi, tệp đích có thể chỉ còn một phần nội dung. Dữ liệu cũ đã bị cắt cụt, trong khi dữ liệu mới cũng chưa dùng được.

Muốn bảo vệ bản cũ, ứng dụng phải tách quá trình **chuẩn bị nội dung mới** khỏi thời điểm **công bố nội dung mới**. Bản hiện tại tiếp tục tồn tại trong lúc ghi tệp tạm. Chỉ sau khi bản mới được ghi đủ, đóng, đồng bộ theo yêu cầu và xác minh thành công, ứng dụng mới thay thế tệp đích. Nếu cần khả năng khôi phục sau lỗi hoặc sự cố máy, phải giữ một bản backup đã được xác minh trước khi công bố.

Bài học này thuộc phạm vi lưu trữ dữ liệu bền vững bằng tệp trong Java. Các quyết định về Path, Files, FileChannel, ghi nguyên tử, force, khóa liên tiến trình, checksum và recovery phải phối hợp thành một quy trình nhất quán.

Sau bài học, người học có thể:

- Giải thích vì sao ghi đè trực tiếp có thể làm mất bản dữ liệu đang hợp lệ.
- Tổ chức quy trình ghi tệp tạm, xác minh, backup và publish.
- Phân biệt tính nguyên tử, độ bền và khả năng rollback.
- Dùng FileChannel để ghi đủ byte và yêu cầu đồng bộ nội dung.
- Xử lý giới hạn của ATOMIC_MOVE và hành vi khi tệp đích đã tồn tại.
- Thiết kế phương án dự phòng khi filesystem không hỗ trợ atomic replacement.
- Phục hồi sau lỗi ghi, lỗi publish hoặc tiến trình dừng đột ngột.
- Kiểm thử để chứng minh bản cũ vẫn có thể được khôi phục.

## 1. Rủi ro khi ghi trực tiếp vào tệp đích

Giả sử ứng dụng đang có tệp customer-001.json chứa bản ghi hợp lệ. Một lần cập nhật gọi:

    Files.writeString(
        target,
        newJson,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );

TRUNCATE_EXISTING làm nội dung cũ bị cắt về độ dài bằng không khi mở tệp để ghi. Nếu quá trình ghi sau đó thất bại, tệp có thể rỗng hoặc chỉ chứa một phần JSON. Ứng dụng không còn bản cũ tại đường dẫn chính để tiếp tục phục vụ.

Các tình huống có thể gây lỗi:

- Tiến trình bị dừng hoặc máy mất điện khi đang ghi.
- Thiết bị lưu trữ hết dung lượng hoặc phát sinh lỗi I/O.
- Dữ liệu mới không hợp lệ nhưng chỉ được phát hiện sau khi ghi.
- Một tiến trình khác đọc tệp trong lúc nội dung đang thay đổi.
- Tệp tạm hoặc backup được tạo nhưng chưa ghi đủ hoặc chưa đồng bộ.
- Hai writer cập nhật cùng một tệp và ghi đè kết quả của nhau.

Điểm cốt lõi là không để thao tác chuẩn bị bản mới làm thay đổi bản cũ. Nếu tệp cũ vẫn nguyên vẹn trong suốt giai đoạn chuẩn bị, ứng dụng còn một trạng thái hợp lệ để tiếp tục hoặc phục hồi.

## 2. Ba bảo đảm cần phân biệt

Một quy trình thay thế an toàn thường cần ba loại bảo đảm:

| Bảo đảm | Câu hỏi cần trả lời | Cơ chế thường dùng |
| --- | --- | --- |
| Tính nguyên tử (atomicity) | Reader thấy toàn bộ bản cũ hay toàn bộ bản mới? | Ghi tệp tạm rồi đổi tên nguyên tử |
| Độ bền (durability) | Dữ liệu đã được yêu cầu đồng bộ có tồn tại sau sự cố không? | FileChannel.force(true) và đồng bộ metadata thư mục theo nền tảng |
| Khả năng rollback/recovery | Nếu bản mới không dùng được, có thể quay lại bản cũ không? | Backup đã xác minh, journal hoặc các phiên bản bất biến |

Ba khái niệm này liên quan nhưng không thay thế nhau:

- Đổi tên nguyên tử không tự bảo đảm nội dung tệp đã được ghi bền vững xuống thiết bị.
- Gọi force(true) không làm một chuỗi thao tác nhiều tệp trở thành giao dịch nguyên tử.
- Có backup không tự bảo đảm backup hoàn chỉnh hoặc có thể khôi phục.

Một thiết kế phải nêu rõ mức bảo đảm cần đạt và kiểm thử trên filesystem mục tiêu. Không nên gọi một quy trình là “an toàn tuyệt đối” chỉ vì đã dùng một API đơn lẻ.

## 3. Quy trình thay thế an toàn

Với một tệp đích, quy trình tổng quát có thể chia thành các giai đoạn:

1. Giữ khóa để các writer không cập nhật cùng lúc.
2. Tạo tệp tạm mới trong cùng thư mục hoặc cùng filesystem với tệp đích.
3. Ghi toàn bộ nội dung mới vào tệp tạm.
4. Đồng bộ và đóng tệp tạm.
5. Đọc hoặc kiểm tra tệp tạm để xác nhận nội dung hợp lệ.
6. Nếu tệp đích đang tồn tại, tạo backup và xác minh backup.
7. Công bố tệp mới bằng cơ chế thay thế phù hợp.
8. Xác minh trạng thái đích sau publish.
9. Chỉ dọn tệp tạm và backup cũ theo chính sách retention.
10. Nhả khóa.

Nếu tệp đích chưa tồn tại, bước backup bản cũ có thể bỏ qua. Tuy nhiên, các bước ghi tạm, xác minh và publish vẫn cần thiết để tránh tạo một tệp đích bị ghi dở.

## 4. Tạo tệp tạm cùng filesystem

Tệp tạm nên nằm cùng thư mục với tệp đích hoặc ít nhất trên cùng filesystem. Điều này tăng khả năng đổi tên nguyên tử được hỗ trợ và tránh thao tác copy qua filesystem khác.

Ví dụ tạo tệp tạm:

    Path target = storeRoot.resolve("records/customer-001.json");
    Path parent = target.toAbsolutePath().normalize().getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
        parent,
        ".customer-001.",
        ".tmp"
    );

Files.createTempFile tạo tên duy nhất và tạo luôn tệp. Không tự ghép một tên tạm cố định như customer-001.tmp, vì hai lần chạy có thể xung đột hoặc một lần chạy có thể ghi đè tệp tạm của lần khác.

Tệp tạm cần nằm trong thư mục được kiểm soát quyền. Không đặt tệp tạm vào thư mục dùng chung mà người dùng không tin cậy có thể thay thế hoặc đọc nội dung nhạy cảm.

### 4.1. Không dùng tên đích làm tệp tạm

Không mở tệp đích bằng TRUNCATE_EXISTING để biến nó thành nơi ghi tạm. Mục tiêu của tệp tạm là giữ nguyên bản cũ cho đến khi bản mới hoàn chỉnh.

### 4.2. Dọn tệp tạm khi thất bại

Nếu bước ghi hoặc xác minh thất bại, ứng dụng có thể xóa tệp tạm vì nó chưa được công bố:

    try {
        writeAndValidate(temp, newContent);
        publish(temp, target);
    } finally {
        Files.deleteIfExists(temp);
    }

Trong triển khai thật, cần ghi nhận trạng thái publish trước khi quyết định xóa. Nếu thao tác move đã thành công, đường dẫn tạm không còn tồn tại; nếu tiến trình dừng đột ngột, tệp tạm có thể còn lại để recovery xử lý. Không xóa một tệp tạm mà writer khác vẫn đang sử dụng.

## 5. Ghi đủ nội dung và đồng bộ tệp tạm

FileChannel.write(ByteBuffer) có thể ghi ít byte hơn số byte còn lại. Cần lặp cho đến khi buffer được tiêu thụ hết. Sau khi ghi, gọi force(true) nếu yêu cầu độ bền cần đồng bộ nội dung và metadata của tệp.

Ví dụ:

    static void writeAndForce(Path temp, byte[] content)
            throws IOException {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }

            channel.force(true);
        }
    }

Tệp tạm đã được tạo trước đó, vì vậy TRUNCATE_EXISTING trong ví dụ chỉ áp dụng cho tệp tạm. Nếu cần bảo vệ trước việc mở nhầm một đường dẫn đã tồn tại, có thể dùng một tệp mới được tạo bằng CREATE_NEW và không tái sử dụng đường dẫn.

force(true) yêu cầu hệ thống đồng bộ nội dung cùng metadata của tệp theo khả năng của provider và thiết bị. Nó không bảo đảm mọi thiết bị lưu trữ đều thực hiện đúng như kỳ vọng nếu phần cứng hoặc bộ điều khiển báo hoàn tất sớm. Cũng không tự đồng bộ entry thư mục chứa tệp.

### 5.1. Khi nào cần force(false) hoặc force(true)?

force(false) yêu cầu đồng bộ nội dung tệp; force(true) yêu cầu đồng bộ cả nội dung và metadata của tệp. Với tệp mới hoặc quy trình thay thế cần giữ thông tin tệp, force(true) thường là lựa chọn dễ giải thích hơn. Chi phí và mức hỗ trợ cụ thể phụ thuộc hệ thống.

### 5.2. Đóng tài nguyên đúng cách

Dùng try-with-resources để channel luôn được đóng. Nếu dùng Channels.newOutputStream(channel), cần lưu ý đóng wrapper sẽ đóng channel. Khi cần gọi force, hãy ghi và flush wrapper trước, gọi force trên channel, rồi để khối try đóng channel.

Không xem việc close() thành công là bằng chứng duy nhất rằng dữ liệu đã bền vững theo yêu cầu. Hãy xác định rõ chính sách đồng bộ và kiểm tra lỗi từ force.

## 6. Xác minh bản mới trước khi thay thế

Không nên công bố tệp mới chỉ vì thao tác ghi không ném ngoại lệ. Tệp có thể chứa dữ liệu sai schema, checksum không đúng hoặc bản ghi thiếu trường.

Các bước xác minh có thể gồm:

- Kiểm tra kích thước nằm trong giới hạn.
- Parse tệp bằng đúng bộ đọc của định dạng.
- Kiểm tra trường bắt buộc, kiểu dữ liệu và version.
- Kiểm tra checksum hoặc hash nếu định dạng có quy định.
- Đọc lại toàn bộ dữ liệu hoặc ít nhất phần cấu trúc bắt buộc.
- So sánh ID bản ghi và metadata với yêu cầu cập nhật.

Ví dụ:

    static void validateRecordFile(Path file) throws IOException {
        long size = Files.size(file);
        if (size == 0 || size > MAX_RECORD_BYTES) {
            throw new IOException("Kích thước bản ghi không hợp lệ");
        }

        try (InputStream in = Files.newInputStream(file)) {
            Record record = decodeRecord(in);
            validateRecord(record);
        }
    }

decodeRecord và validateRecord đại diện cho bộ giải mã và quy tắc nghiệp vụ của ứng dụng. Chúng phải từ chối dữ liệu thiếu, sai version hoặc không hợp lệ. Nếu xác minh thất bại, xóa tệp tạm và giữ nguyên tệp đích.

Việc đọc lại tệp tạm giúp xác minh byte thực tế được lưu, thay vì chỉ xác minh object trong bộ nhớ trước khi serialize.

## 7. Tạo backup bản cũ trước khi publish

Nếu ứng dụng cần rollback sau khi bản mới được công bố nhưng phát hiện lỗi, phải có một bản backup cũ độc lập với tệp đích. Không nên chỉ đổi tên tệp đích sang .bak rồi coi đó là backup duy nhất nếu quy trình tiếp theo có thể làm hỏng hoặc xóa nó.

Một cách là tạo backup có tên riêng theo generation hoặc ID giao dịch:

    backups/
      customer-001/
        customer-001-20261209T030000Z-a81f.json
        customer-001-20261210T091500Z-b2c4.json

Backup có tên duy nhất giúp giữ được nhiều bản cũ và tránh ghi đè bản phục hồi tốt gần nhất.

### 7.1. Quy trình tạo backup

1. Xác nhận tệp đích hiện tại là tệp thường và không bị một writer khác thay đổi.
2. Sao chép byte hiện tại sang một tệp backup tạm.
3. Đồng bộ tệp backup.
4. So sánh kích thước và checksum backup với tệp đích.
5. Đổi tên backup tạm sang tên backup cuối cùng.
6. Chỉ đánh dấu backup sẵn sàng khi mọi bước đều thành công.

Nếu tạo hoặc xác minh backup thất bại, hủy lần cập nhật và giữ tệp đích cũ. Không tiếp tục publish nếu chính sách yêu cầu có rollback mà backup chưa sẵn sàng.

### 7.2. Ví dụ sao chép và xác minh backup

    static Path createVerifiedBackup(
            Path target,
            Path backupDirectory,
            String transactionId) throws IOException {

        Files.createDirectories(backupDirectory);
        Path backupTemp = Files.createTempFile(
            backupDirectory,
            ".backup-",
            ".tmp"
        );
        Path backupFinal = backupDirectory.resolve(
            target.getFileName() + "." + transactionId + ".bak"
        );

        try {
            Files.copy(
                target,
                backupTemp,
                StandardCopyOption.REPLACE_EXISTING
            );

            try (FileChannel channel = FileChannel.open(
                    backupTemp,
                    StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            if (Files.size(target) != Files.size(backupTemp)
                    || !sha256(target).equals(sha256(backupTemp))) {
                throw new IOException("Backup không khớp bản gốc");
            }

            Files.move(
                backupTemp,
                backupFinal,
                StandardCopyOption.ATOMIC_MOVE
            );
            return backupFinal;
        } finally {
            Files.deleteIfExists(backupTemp);
        }
    }

Ví dụ dùng sha256(Path) là hàm tính SHA-256 đã được xây dựng ở tầng lưu trữ. Trong hệ thống thật, transactionId phải được xác thực và không trùng; backup cuối nên được tạo mới, không ghi đè một backup đã tồn tại.

Files.copy mặc định sao chép nội dung. Metadata như quyền, ACL, owner hoặc timestamp cần được xử lý riêng theo yêu cầu của ứng dụng; COPY_ATTRIBUTES cũng phụ thuộc provider và không bảo đảm mọi loại metadata đều được giữ. Nếu tệp đích có thể bị sửa đồng thời trong lúc copy, cần giữ khóa writer hoặc dùng một cơ chế snapshot nhất quán.

### 7.3. Backup cùng filesystem và backup độc lập

Backup gần tệp đích giúp rollback nhanh, nhưng nếu ổ đĩa hoặc filesystem bị hỏng, cả tệp đích và backup có thể mất cùng lúc. Cần phân biệt:

- **Bản backup rollback cục bộ:** giúp khôi phục nhanh sau lỗi cập nhật; thường nằm gần kho dữ liệu.
- **Bản backup chống thảm họa:** được sao chép sang thiết bị, máy hoặc miền lỗi độc lập.

Một bản backup chỉ tồn tại trên cùng ổ đĩa không đủ bảo vệ trước hỏng ổ đĩa.

## 8. Publish bản mới bằng atomic move

Sau khi tệp tạm đã được ghi, đồng bộ, xác minh và backup cũ đã sẵn sàng, ứng dụng có thể thử thay thế đích bằng Files.move với ATOMIC_MOVE:

    Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE
    );

Đặt tệp tạm cùng thư mục với đích giúp tăng khả năng provider hỗ trợ thao tác nguyên tử. Nếu thao tác thành công theo hợp đồng của provider, reader quan sát entry đích sẽ không thấy một phần nội dung được copy dần từ tệp tạm.

### 8.1. Hành vi khi target đã tồn tại

Đây là chi tiết cần chú ý của Java NIO.2: khi truyền ATOMIC_MOVE, các tùy chọn move khác bị bỏ qua. Nếu đích đã tồn tại, việc provider thay thế tệp đích hay từ chối thao tác là hành vi phụ thuộc implementation.

Do đó, không thể suy ra rằng kết hợp ATOMIC_MOVE với REPLACE_EXISTING sẽ có cùng hành vi trên mọi filesystem. Cần kiểm thử đúng provider, hệ điều hành và kiểu lưu trữ triển khai. Nếu provider không hỗ trợ atomic replacement của một tệp đang tồn tại, không được xóa tệp cũ trước rồi mới thử move bản mới.

### 8.2. Xử lý AtomicMoveNotSupportedException

Nếu provider không hỗ trợ atomic move, Java có thể ném AtomicMoveNotSupportedException. Khi đó:

- Giữ tệp đích cũ.
- Giữ backup đã xác minh.
- Ghi nhận lần publish thất bại.
- Chọn một phương án thay thế đã được thiết kế và kiểm thử, hoặc báo lỗi để vận hành xử lý.

Không tự động fallback bằng cách copy nội dung mới trực tiếp vào target, vì thao tác đó có thể tái tạo chính rủi ro ghi dở ban đầu.

### 8.3. Xác minh sau publish

Sau move, đọc lại tệp đích và so sánh với hash của bản mới đã xác minh. Nếu tệp đích không khớp, không xóa backup. Ghi nhận lỗi và chuyển sang recovery.

Nếu lời gọi move ném exception, trạng thái thực tế cần được kiểm tra trước khi quyết định rollback. Đặc biệt khi có lỗi I/O từ provider, không nên giả định mọi thứ chắc chắn chưa thay đổi. So sánh target với hash cũ và hash mới giúp phân loại trạng thái.

## 9. Khi không thể thay thế nguyên tử: hai phương án

Không phải mọi filesystem đều hỗ trợ atomic replacement của tệp đã tồn tại. Nếu ứng dụng phải chạy trên provider có giới hạn đó, cần chọn một giao thức khác.

### 9.1. Đổi tên bản cũ sang backup rồi đưa bản mới vào

Sau khi đã có backup độc lập và xác minh:

1. Đổi tên target hiện tại sang một tên tạm cũ hoặc tên backup.
2. Đổi tên tệp mới sang target.
3. Xác minh target.
4. Nếu bước 2 hoặc 3 thất bại, khôi phục backup về target.
5. Chỉ dọn tên tạm cũ sau khi commit được ghi nhận.

Ưu điểm là không cần atomic replace trên một target đang tồn tại; thao tác rename có thể chỉ cần tạo entry mới ở vị trí đang trống. Nhược điểm là có một khoảng thời gian target không tồn tại. Nếu tiến trình dừng giữa hai lần đổi tên, ứng dụng cần recovery để khôi phục từ backup.

Không nên dùng phương án này nếu reader yêu cầu đường dẫn luôn tồn tại và không có cơ chế phối hợp hoặc retry. Cần có journal để biết giao dịch đang ở bước nào.

### 9.2. Lưu phiên bản bất biến và thay con trỏ

Một thiết kế mạnh hơn là không ghi đè file dữ liệu đang hoạt động. Mỗi lần cập nhật tạo một file phiên bản mới:

    records/
      customer-001/
        versions/
          v-000041.json
          v-000042.json
        CURRENT

Quy trình:

1. Ghi v-000042.json mới, force và xác minh.
2. Giữ v-000041.json nguyên vẹn.
3. Ghi con trỏ CURRENT.tmp chứa tên version mới.
4. Force con trỏ tạm.
5. Thay CURRENT bằng thao tác nguyên tử đã được xác minh trên provider.
6. Reader đọc CURRENT một lần rồi mở file phiên bản bất biến tương ứng.

Reader đã mở version cũ có thể tiếp tục đọc nó. Nếu publish con trỏ thất bại, CURRENT vẫn trỏ tới version cũ. Retention chỉ xóa version cũ sau khi chắc chắn không còn reader hoặc backup tham chiếu.

Phương án này chuyển thao tác thay thế từ tệp dữ liệu lớn sang một con trỏ nhỏ. Nó vẫn cần atomic replacement của con trỏ hoặc một cơ chế commit tương đương; nhưng nếu provider hỗ trợ đổi tên nguyên tử của tệp mới vào tên con trỏ, giao thức dễ kiểm soát hơn. Đây cũng là mô hình phù hợp khi cần nhiều reader và rollback nhanh.

## 10. Journal và recovery sau crash

Khi quy trình gồm nhiều bước như tạo backup, di chuyển target cũ và publish target mới, một tiến trình có thể dừng ở bất kỳ điểm nào. Journal ghi nhận ý định và tiến độ để lần khởi động sau phân biệt giao dịch hoàn tất với giao dịch còn dang dở.

Một journal tối thiểu có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| transactionId | ID duy nhất của lần cập nhật |
| target | Đường dẫn đích đã được xác thực |
| temp | Tệp mới đang chuẩn bị |
| backup | Bản backup của tệp cũ |
| oldHash | Hash nội dung cũ |
| newHash | Hash nội dung mới |
| state | Trạng thái giao dịch |

Các trạng thái tham khảo:

- PREPARING: đang ghi tệp tạm.
- PREPARED: tệp tạm đã được force và xác minh.
- BACKUP_READY: backup cũ đã được tạo và xác minh.
- PUBLISHING: bắt đầu thay thế.
- COMMITTED: target khớp hash mới.
- ROLLED_BACK: target đã được khôi phục về hash cũ.

Journal cũng phải được ghi bằng quy trình an toàn: tạo tệp journal tạm, force, rồi công bố. Nếu journal bị ghi dở, không dùng nó làm bằng chứng commit.

### 10.1. Bảng quyết định recovery

| Trạng thái quan sát | Cách xử lý gợi ý |
| --- | --- |
| Target khớp oldHash, temp khớp newHash | Publish chưa xảy ra; có thể tiếp tục hoặc hủy theo chính sách |
| Target khớp newHash | Publish đã hoàn tất; ghi nhận commit nếu journal chưa kịp cập nhật |
| Target không tồn tại, backup khớp oldHash | Khôi phục bản cũ hoặc tiếp tục publish theo trạng thái journal |
| Target không khớp cả hai hash, backup hợp lệ | Coi target hỏng; phục hồi backup và báo lỗi |
| Target và backup đều không hợp lệ | Dừng tự động ghi; yêu cầu phục hồi từ backup độc lập |
| Chỉ còn temp chưa xác minh | Không công bố; giữ hoặc xóa theo chính sách staging |

Không chọn bản mới nhất chỉ dựa trên timestamp hoặc tên file. Quyết định recovery phải dựa trên hash, journal hợp lệ và trạng thái commit.

### 10.2. Không xóa backup quá sớm

Backup phải còn nguyên trong toàn bộ thời gian cần xác minh bản mới và ghi nhận commit. Nếu ứng dụng xóa backup ngay sau khi move nhưng trước khi xác minh target, một lỗi phát hiện muộn có thể không còn đường rollback.

Giữ lại ít nhất một số bản tốt theo retention. Với dữ liệu quan trọng, cần kiểm tra khả năng đọc backup định kỳ thay vì chỉ kiểm tra sự tồn tại của file.

## 11. Khóa writer và tránh cập nhật mất dữ liệu

Hai writer cùng đọc bản cũ rồi tạo bản mới có thể gây lost update: writer thứ hai thay thế kết quả của writer thứ nhất dù nó được tạo từ trạng thái cũ hơn.

Có thể dùng FileChannel.lock() để phối hợp writer:

    try (FileChannel lockChannel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {
        updateAndReplace();
    }

Khóa nên bao phủ toàn bộ chuỗi đọc bản cũ, tạo backup, publish và cập nhật journal. Nếu chỉ khóa riêng thao tác move, hai writer vẫn có thể chuẩn bị dữ liệu từ cùng một phiên bản cũ rồi thay thế lẫn nhau.

File lock thường là advisory; mọi tiến trình ghi phải tuân thủ giao thức. Cần xử lý OverlappingFileLockException, lỗi I/O và hành vi của filesystem mạng. Không giả định khóa liên tiến trình hoạt động giống nhau trên mọi provider.

Nếu cần phát hiện cập nhật dựa trên bản cũ, lưu oldHash hoặc version đọc ban đầu và so sánh lại trước publish. Nếu target đã đổi, từ chối cập nhật hoặc tính lại bản mới dựa trên trạng thái mới nhất.

## 12. Ví dụ tổng hợp: thay tệp khi có backup

Đoạn mã sau thể hiện cấu trúc chính của quy trình. Các hàm createVerifiedBackup, validateRecordFile và sha256 phải được triển khai theo hợp đồng ở các phần trước.

    static void replaceRecord(
            Path target,
            Path backupDirectory,
            String transactionId,
            byte[] newContent) throws IOException {

        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
            parent,
            "." + absoluteTarget.getFileName() + ".",
            ".tmp"
        );
        boolean published = false;
        boolean preserveTempForRecovery = false;

        try {
            writeAndForce(temp, newContent);
            validateRecordFile(temp);
            String newHash = sha256(temp);

            if (Files.exists(absoluteTarget, LinkOption.NOFOLLOW_LINKS)) {
                if (!Files.isRegularFile(
                        absoluteTarget, LinkOption.NOFOLLOW_LINKS)) {
                    throw new IOException("Target không phải tệp thường");
                }
                createVerifiedBackup(
                    absoluteTarget,
                    backupDirectory,
                    transactionId
                );
            }

            try {
                Files.move(
                    temp,
                    absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE
                );
            } catch (AtomicMoveNotSupportedException e) {
                preserveTempForRecovery = true;
                throw new IOException(
                    "Filesystem không hỗ trợ atomic move; giữ bản cũ",
                    e
                );
            } catch (IOException e) {
                preserveTempForRecovery = true;
                throw e;
            }

            validateRecordFile(absoluteTarget);
            if (!newHash.equals(sha256(absoluteTarget))) {
                throw new IOException("Target sau publish không khớp bản mới");
            }
            published = true;
        } finally {
            if (!published && !preserveTempForRecovery) {
                Files.deleteIfExists(temp);
            }
        }
    }

Ví dụ giả định hàm được gọi trong phạm vi writer lock. Trong triển khai thật, cần ghi journal và xác minh target theo hash cũ/mới nếu provider trả lỗi trong hoặc sau thao tác publish. Hành vi ATOMIC_MOVE khi target đã tồn tại phụ thuộc provider; phải kiểm thử trước khi chọn thuật toán này cho môi trường triển khai.

Nếu thao tác move trả lỗi, ví dụ giữ lại tệp tạm cùng backup để recovery có thể đối chiếu hash và xác định trạng thái thực tế. Không tự xóa tệp tạm khi chưa biết provider đã thực hiện move hay chưa. Đoạn mã minh họa thứ tự và ranh giới trách nhiệm, không phải một thư viện thay thế hoàn chỉnh. Nó cũng chưa xử lý journal bền vững, đồng bộ metadata thư mục cha, quyền/ACL, retention hoặc race condition với tiến trình không tuân thủ khóa.

## 13. Xử lý lỗi theo từng giai đoạn

| Giai đoạn | Ví dụ lỗi | Hành động bảo vệ |
| --- | --- | --- |
| Tạo temp | Không tạo được thư mục hoặc hết dung lượng | Không chạm target; báo lỗi |
| Ghi temp | IOException, hết dung lượng, tiến trình dừng | Xóa hoặc quarantine temp; giữ target |
| Force temp | Lỗi đồng bộ | Không publish; giữ target và báo lỗi |
| Validate temp | JSON sai, checksum sai, schema không hợp lệ | Bỏ temp; giữ target |
| Tạo backup | Copy lỗi, backup thiếu byte hoặc hash sai | Hủy publish; giữ target |
| Publish | Atomic move không hỗ trợ hoặc target conflict | Giữ backup; recovery theo journal |
| Verify target | Target không khớp hash mới | Không xóa backup; khôi phục hoặc báo lỗi |
| Cleanup | Không xóa được temp/backup cũ | Ghi nhận để dọn sau; không ảnh hưởng commit đã xác minh |

Không nên bắt mọi IOException rồi chỉ ghi log và tiếp tục như thể cập nhật thành công. Tầng lưu trữ phải trả kết quả rõ ràng: chưa publish, đã publish, đã rollback hoặc trạng thái chưa xác định cần recovery.

Nếu trạng thái chưa xác định, tránh tiếp tục ghi lần khác lên cùng target cho đến khi recovery xác định được bản hiện hành. Nếu không, lỗi mới có thể phá hủy bằng chứng cần cho việc phục hồi.

## 14. Metadata, quyền truy cập và symbolic link

Nội dung tệp không phải metadata duy nhất. Khi thay tệp bằng một tệp tạm mới, các thuộc tính như permission, owner, ACL, timestamp hoặc extended attributes có thể khác bản cũ.

Trước khi publish, cần quyết định:

- Có cần giữ quyền đọc/ghi của bản cũ không?
- Tệp tạm cần được tạo với quyền hạn chế ngay từ đầu không?
- Có cần sao chép ACL hoặc owner theo chính sách triển khai không?
- Tệp mới có cần giữ timestamp hay đặt timestamp mới?
- Backup có cần giữ metadata để phục hồi chính xác không?

Không giả định Files.copy hoặc Files.move giữ mọi metadata giống nhau trên mọi provider. Nếu metadata là một phần của hợp đồng lưu trữ, hãy sao chép và xác minh riêng.

Nếu target có thể là symbolic link, cần xác định ứng dụng thay liên kết hay thay tệp mà liên kết trỏ tới. Một đường dẫn đã được chuẩn hóa không tự loại bỏ rủi ro symbolic link hoặc race condition. Với kho dữ liệu riêng của ứng dụng, thường nên từ chối symbolic link trong các vị trí dữ liệu và kiểm soát quyền ghi thư mục.

## 15. Kiểm thử bảo vệ bản cũ

Một quy trình thay thế chỉ đáng tin khi có kiểm thử chứng minh bản cũ còn nguyên trong các tình huống lỗi. Nên kiểm thử theo từng điểm có thể thất bại, không chỉ kiểm tra trường hợp thành công.

### 15.1. Kiểm thử thành công

- Tệp cũ tồn tại và hợp lệ.
- Tệp mới được ghi đủ, force và xác minh.
- Backup có cùng kích thước và hash với tệp cũ.
- Publish thành công.
- Target cuối khớp hash của bản mới.
- Backup cũ vẫn đọc được.

### 15.2. Kiểm thử lỗi trước publish

- Ghi temp thất bại giữa chừng.
- Force temp thất bại.
- Validate temp phát hiện dữ liệu sai.
- Backup copy thất bại hoặc checksum backup không khớp.

Trong các trường hợp này, target phải giữ nguyên hash cũ. Nếu temp còn sót, nó không được xuất hiện như bản hiện hành.

### 15.3. Kiểm thử lỗi publish và recovery

- Provider không hỗ trợ ATOMIC_MOVE.
- Target đã tồn tại nhưng provider từ chối atomic replacement.
- Tiến trình dừng sau khi backup hoàn tất nhưng trước publish.
- Tiến trình dừng sau khi target được thay thế nhưng trước khi journal ghi COMMITTED.
- Fallback hai bước dừng sau khi target cũ được chuyển sang backup.
- Target mới bị phát hiện sai hash sau publish.

Sau recovery, hệ thống phải xác định rõ target đang là bản cũ hay bản mới hợp lệ. Không được trả về thành công nếu trạng thái vẫn chưa xác định.

### 15.4. Kiểm thử nhiều writer

- Hai writer cùng cập nhật một target.
- Writer thứ hai bắt đầu khi writer thứ nhất đang tạo backup.
- Writer thứ nhất mất lock hoặc gặp lỗi I/O.
- Reader mở tệp trong khi publish.

Kiểm tra không có lost update ngoài chính sách, không có backup bị ghi đè và reader không nhận nội dung bị cắt cụt. Hành vi reader trong lúc rename cần được kiểm thử trên từng hệ điều hành và provider.

### 15.5. Fault injection

Có thể bọc thao tác filesystem trong một interface để test double cố ý ném IOException tại từng bước. Với kiểm thử tích hợp, có thể dùng filesystem thử nghiệm hoặc tiến trình con để dừng ở các điểm commit đã định nghĩa.

Không nên mô phỏng mất điện chỉ bằng cách ném exception trong Java rồi kết luận đã kiểm thử durability. Độ bền sau crash cần được đánh giá trên nền tảng và thiết bị thực tế theo mức bảo đảm hệ thống yêu cầu.

## 16. Checklist trước khi đưa vào vận hành

- [ ] Tệp đích không bị mở để truncate trong giai đoạn chuẩn bị bản mới.
- [ ] Tệp tạm có tên duy nhất và nằm trong vùng được kiểm soát.
- [ ] Ghi lặp đến khi hết buffer; không giả định một lần write ghi đủ.
- [ ] Tệp tạm được force, đóng và xác minh trước publish.
- [ ] Backup cũ được tạo, force và xác minh trước khi thay thế nếu rollback là yêu cầu.
- [ ] Backup không bị ghi đè bởi giao dịch khác.
- [ ] Hành vi ATOMIC_MOVE khi target tồn tại đã được kiểm thử trên provider triển khai.
- [ ] Không xóa target cũ trước khi có phương án backup/recovery đã xác minh.
- [ ] Journal đủ thông tin để nhận diện bản cũ, bản mới và trạng thái giao dịch.
- [ ] Writer lock bao phủ toàn bộ chuỗi đọc-sửa-ghi.
- [ ] Target sau publish được đọc lại và kiểm tra hash.
- [ ] Backup chỉ được dọn theo retention sau khi commit đã xác minh.
- [ ] Recovery xử lý được temp, backup và journal còn lại sau crash.
- [ ] Metadata và quyền truy cập được xử lý theo yêu cầu.
- [ ] Backup chống thảm họa nằm ở miền lỗi độc lập và có kiểm thử restore.

## 17. Nguyên tắc cần ghi nhớ

- Không ghi trực tiếp nội dung mới lên tệp duy nhất đang chứa bản hợp lệ.
- Chuẩn bị bản mới trong tệp tạm; giữ bản cũ nguyên vẹn cho đến khi publish.
- Ghi đủ byte, force, đóng và xác minh tệp tạm trước khi thay thế.
- Nếu cần rollback, tạo backup độc lập và xác minh backup trước publish.
- ATOMIC_MOVE có giới hạn theo provider; khi target đã tồn tại, hành vi thay thế không được bảo đảm đồng nhất.
- Không fallback bằng cách xóa target trước rồi copy bản mới vào.
- Nếu dùng quy trình đổi tên hai bước, phải có journal và recovery cho khoảng thời gian target không tồn tại.
- Phiên bản bất biến cùng con trỏ CURRENT là lựa chọn phù hợp khi cần nhiều reader và rollback rõ ràng.
- Giữ khóa writer xuyên suốt thao tác đọc bản cũ, backup và publish.
- Sau publish, xác minh target trước khi đánh dấu commit và dọn backup.
- Phân biệt atomicity, durability và rollback; kiểm thử riêng từng bảo đảm.
- Giữ backup chống thảm họa ở miền lỗi độc lập và thực hiện restore thử định kỳ.

Bảo vệ bản cũ đòi hỏi ứng dụng chỉ công bố bản mới sau khi đã chuẩn bị và xác minh đầy đủ. Khi kết hợp tệp tạm, backup có kiểm tra, publish có kiểm soát, khóa writer và recovery theo journal, một lần ghi thất bại sẽ không buộc hệ thống phải đánh đổi bản dữ liệu đang hợp lệ.
