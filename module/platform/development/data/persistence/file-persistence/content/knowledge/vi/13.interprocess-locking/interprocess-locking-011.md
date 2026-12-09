# Kiểm chứng hành vi khóa trên Windows, Linux và hệ thống tệp từ xa

Khóa liên tiến trình giúp nhiều chương trình phối hợp khi cùng truy cập một kho dữ liệu dạng tệp. Java cung cấp FileChannel và FileLock để khóa toàn bộ tệp hoặc một vùng byte. Tuy nhiên, hành vi thực tế phụ thuộc hệ điều hành, filesystem, giao thức mạng, cấu hình mount và cách các chương trình khác truy cập tệp.

Một lời gọi FileChannel.lock() thành công không tự chứng minh mọi tiến trình khác đều bị ngăn ghi dữ liệu. Trên một số hệ thống, khóa là **advisory**: chỉ chương trình chủ động tuân thủ cùng giao thức mới bị phối hợp. Trên hệ thống khác, khóa có thể được hệ điều hành cưỡng chế đối với một số thao tác I/O. NFS và SMB còn có trạng thái khóa do máy chủ quản lý, cache phía client và hành vi phục hồi sau mất kết nối.

Bài học này thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Khóa liên tiến trình phải phối hợp với ghi nguyên tử, kiểm soát toàn vẹn, recovery, backup và kiểm thử. Mục tiêu là xác định chính xác điều gì được bảo đảm trên môi trường triển khai, thay vì suy luận chỉ từ việc API trả về một FileLock.

Sau bài học, người học có thể:

- Mô tả hợp đồng của FileLock, khóa độc quyền, khóa chia sẻ và khóa vùng byte.
- Phân biệt khóa trong JVM với khóa giữa các tiến trình.
- Giải thích các khác biệt thường gặp giữa Windows, Linux, NFS và SMB.
- Thiết kế một lock file ổn định để mọi writer sử dụng cùng một đối tượng tệp.
- Xử lý OverlappingFileLockException, timeout, interrupt và lỗi I/O.
- Xây dựng phép thử bằng nhiều JVM để kiểm tra hành vi khóa thực tế.
- Đánh giá giới hạn của khóa trên filesystem từ xa và lựa chọn cơ chế phối hợp phù hợp.

## 1. Vì sao phải kiểm chứng trên môi trường thật?

Một ứng dụng có thể chạy tốt trên máy phát triển Windows nhưng gặp lỗi khi triển khai lên Linux hoặc thư mục dùng chung qua NFS/SMB. Những khác biệt có thể ảnh hưởng trực tiếp đến tính đúng đắn:

- Một tiến trình không tuân thủ khóa có thể vẫn đọc hoặc ghi vùng đã khóa trên filesystem advisory.
- Hai luồng trong cùng JVM có thể nhận OverlappingFileLockException thay vì chờ nhau.
- Một lock file bị xóa rồi tạo lại có thể trở thành hai đối tượng tệp khác nhau, khiến hai writer khóa hai đối tượng riêng.
- Một kết nối mạng bị ngắt có thể làm trạng thái khóa trên client khác với trạng thái được máy chủ giữ.
- Một shared lock có thể được chuyển thành exclusive lock nếu nền tảng không hỗ trợ khóa chia sẻ.
- Một thao tác rename hoặc delete có thể bị chặn trên Windows nhưng vẫn thành công trên Linux khi tệp đang được mở.

Vì vậy, kiểm chứng khóa cần trả lời hai câu hỏi riêng:

1. **API và provider thực sự làm gì?** Ví dụ, tryLock() trả về null, ném ngoại lệ hay nhận được khóa?
2. **Các tiến trình truy cập dữ liệu có tuân thủ giao thức không?** Ví dụ, writer khác có dùng cùng lock file, cùng vùng byte và cùng thứ tự thao tác không?

Chỉ kiểm tra câu hỏi thứ nhất là chưa đủ. Một ứng dụng có thể lấy khóa thành công nhưng một công cụ khác vẫn sửa tệp trực tiếp mà không xin khóa.

## 2. Hợp đồng của FileLock trong Java

FileLock đại diện cho khóa trên một vùng của tệp được quản lý bởi FileChannel. Vùng khóa được xác định bằng vị trí bắt đầu và độ dài:

    FileLock lock = channel.lock(position, size, shared);

Vùng khóa là khoảng byte bắt đầu tại position và có độ dài size. Các tiến trình muốn phối hợp phải khóa những vùng giao nhau theo cùng một quy ước.

Các phương thức thường dùng:

| API | Hành vi |
| --- | --- |
| channel.lock() | Chờ lấy khóa độc quyền trên toàn bộ vùng mặc định |
| channel.lock(position, size, shared) | Chờ lấy khóa trên vùng chỉ định |
| channel.tryLock() | Thử lấy khóa ngay; không chờ nếu xung đột |
| channel.tryLock(position, size, shared) | Thử khóa vùng chỉ định |
| lock.isValid() | Kiểm tra đối tượng khóa còn hợp lệ theo trạng thái API |
| lock.isShared() | Cho biết khóa thực tế là shared hay exclusive |
| lock.release() | Giải phóng khóa |

tryLock() thường trả về null nếu một chương trình khác đang giữ khóa xung đột. Nếu vùng khóa chồng lấn với khóa đã được giữ trong cùng JVM, lời gọi có thể ném OverlappingFileLockException. Hai trường hợp này khác nhau và cần được xử lý riêng.

Không phải provider nào cũng hỗ trợ khóa tệp. Nếu filesystem không hỗ trợ, lời gọi có thể ném UnsupportedOperationException hoặc IOException tùy API và provider. Shared lock cần channel có quyền đọc; exclusive lock cần channel có quyền ghi. Kiểm tra lỗi mở channel và lỗi lấy khóa như một phần của hợp đồng lưu trữ, không coi việc tạo được lock file là bằng chứng provider hỗ trợ locking.

isValid() cho biết đối tượng FileLock còn hợp lệ theo trạng thái mà JVM/provider quan sát được. Trên filesystem từ xa, giá trị này không phải fencing token và không chứng minh server vẫn đang từ chối mọi writer stale sau một lần mất kết nối. Nếu cần bảo đảm chống client cũ tiếp tục ghi, phải có epoch/fencing được kiểm tra ở nơi nhận thao tác ghi.

### 2.1. Khóa độc quyền và khóa chia sẻ

Khóa độc quyền (exclusive lock) dành cho thao tác cần quyền ghi. Khóa chia sẻ (shared lock) thường dùng cho nhiều reader cùng truy cập dữ liệu:

    try (FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
        if (!lock.isShared()) {
            // Provider đã chuyển yêu cầu shared thành exclusive.
        }
        readSnapshot();
    }

Nếu hệ điều hành hoặc filesystem không hỗ trợ shared lock, yêu cầu có thể được chuyển thành exclusive lock. Vì vậy, kiểm tra isShared() nếu ứng dụng phụ thuộc vào việc nhiều reader có thể đồng thời giữ khóa chia sẻ.

Shared lock không cho phép writer khác lấy exclusive lock trên cùng vùng theo cùng giao thức. Tuy nhiên, nó không bảo đảm mọi chương trình bên ngoài đều bị ngăn đọc hoặc ghi trên mọi filesystem.

### 2.2. Khóa theo vùng byte

Hai khóa không giao nhau có thể cùng tồn tại:

    FileLock first = channel.lock(0, 128, false);
    FileLock second = anotherChannel.lock(128, 128, false);

Ví dụ này minh họa hai vùng byte liền nhau nhưng không chồng lấn. Nếu cả hai writer thực sự cập nhật các record độc lập theo offset đã quy định, khóa vùng có thể tăng mức đồng thời. Nếu dữ liệu có độ dài biến đổi hoặc cần thay đổi cấu trúc toàn tệp, khóa vùng dễ gây lỗi hơn; khóa toàn bộ tệp thường đơn giản và an toàn hơn.

### 2.3. FileLock không thay thế khóa trong JVM

Khóa tệp được giữ thay mặt cho JVM, không phải cơ chế đồng bộ luồng trong một đối tượng Java. Hai luồng trong cùng JVM yêu cầu vùng khóa chồng lấn có thể nhận OverlappingFileLockException, thay vì một luồng tự động chờ luồng kia.

Hãy dùng ReentrantLock, synchronized hoặc một cơ chế đồng bộ trong JVM để điều phối các luồng; sau đó dùng FileLock để phối hợp các tiến trình. Mọi code path phải tuân theo cùng thứ tự lấy khóa.

## 3. Khóa file phải gắn với một đối tượng ổn định

Không nên dùng tệp dữ liệu thường xuyên bị thay thế làm lock file. Khi ứng dụng ghi tệp tạm rồi rename đè lên dữ liệu đích, đối tượng tệp tại đường dẫn có thể thay đổi. Một tiến trình có thể vẫn giữ khóa trên đối tượng cũ, trong khi tiến trình khác mở đường dẫn mới và khóa đối tượng mới.

Hãy dành một lock file ổn định:

    data-store/
      LOCK
      CURRENT
      records/
        customer-001.json
        customer-002.json

LOCK có thể rỗng; sự tồn tại của nó không có nghĩa là đang có khóa. Trạng thái khóa do hệ điều hành và provider quản lý qua channel/handle.

### 3.1. Không xóa hoặc thay thế lock file khi đang sử dụng

Trên Linux, một tiến trình có thể xóa tên tệp trong thư mục trong khi tiến trình khác vẫn đang mở đối tượng tệp đó. Tiến trình thứ ba sau đó có thể tạo một tệp mới cùng tên. Khi ấy:

- Process A khóa inode cũ.
- Đường dẫn LOCK được xóa.
- Process B tạo và mở một LOCK mới.
- Process B khóa inode mới.

Hai process có thể cùng nghĩ rằng mình đã lấy được khóa độc quyền, vì chúng khóa hai đối tượng khác nhau.

Trên Windows, quy tắc chia sẻ handle thường khiến xóa hoặc đổi tên một tệp đang mở khó thực hiện hơn, nhưng không nên dựa vào khác biệt đó để thiết kế. Quy tắc portable là tạo lock file một lần, giữ nguyên nó và không xóa trong vòng đời kho dữ liệu.

### 3.2. Mọi tiến trình phải dùng cùng đường dẫn và cùng giao thức

Các writer cần thống nhất:

- Cùng thư mục gốc và cùng lock file.
- Cùng vùng byte, ví dụ từ byte 0 đến vùng giới hạn đã chọn.
- Cùng loại khóa độc quyền hoặc chia sẻ theo mục đích.
- Cùng thứ tự lấy khóa và cùng chính sách timeout.
- Không có code path ghi dữ liệu mà bỏ qua khóa.

Nếu một tiến trình dùng đường dẫn khác qua symbolic link, mount alias hoặc share khác, cần kiểm tra chúng có thực sự trỏ đến cùng đối tượng tệp và cùng miền khóa hay không. Đừng giả định hai chuỗi đường dẫn giống ý nghĩa nghiệp vụ thì chắc chắn là cùng đối tượng ở cấp filesystem.

## 4. Windows với filesystem cục bộ

Trên Windows, khóa vùng tệp thường được thực thi bởi hệ điều hành thông qua cơ chế khóa byte-range. Với các API file I/O thông thường tôn trọng khóa của hệ điều hành, thao tác đọc/ghi chồng lấn vùng đã khóa thường bị ngăn hoặc thất bại. Đây là hành vi thường được mô tả là khóa có tính cưỡng chế (mandatory).

Tuy nhiên, hợp đồng Java vẫn để một phần hành vi phụ thuộc hệ điều hành và provider. Không nên suy ra mọi đường truy cập đều bị kiểm soát giống nhau, nhất là khi có memory mapping, handle được mở với sharing mode khác, chương trình native hoặc công cụ hệ thống.

### 4.1. Điều cần kiểm tra trên Windows

- Hai JVM độc lập mở cùng lock file và khóa cùng vùng byte.
- tryLock() của JVM thứ hai có nhận null khi JVM thứ nhất đang giữ khóa hay không.
- lock() của JVM thứ hai chờ đến khi khóa được nhả hay nhận lỗi I/O.
- Reader/writer truy cập vùng byte đang khóa nhận kết quả gì qua API được ứng dụng sử dụng.
- Shared lock có được giữ ở dạng shared hay bị chuyển thành exclusive.
- Xóa hoặc đổi tên lock file khi channel đang mở có bị từ chối hay không.
- Khóa được giải phóng sau khi process holder thoát bình thường và sau khi bị kết thúc đột ngột.

### 4.2. Chú ý về rename và handle đang mở

Windows thường áp dụng quy tắc chia sẻ khi mở tệp. Một handle đang mở có thể không cho phép handle khác xóa hoặc đổi tên tệp, tùy cờ chia sẻ và API đã dùng để mở. Vì vậy, thao tác thay thế một tệp dữ liệu đang được reader mở có thể khác Linux.

Không dùng kết quả rename trên một phiên bản Windows làm bảo đảm cho tất cả filesystem hoặc provider. Kiểm thử trên phiên bản Windows, JDK và filesystem sẽ triển khai.

## 5. Linux với filesystem cục bộ

Trên Linux, khóa record thông thường được dùng theo kiểu advisory: kernel ghi nhận vùng khóa, nhưng một chương trình không xin khóa vẫn có thể đọc hoặc ghi dữ liệu nếu nó không tự kiểm tra và tuân thủ giao thức khóa.

Điều này có nghĩa FileLock hữu ích khi mọi writer đều là thành phần hợp tác của ứng dụng. Nó không phải hàng rào bảo vệ trước một chương trình tùy ý sửa trực tiếp các tệp dữ liệu.

### 5.1. Không đồng nhất flock và fcntl

Linux có nhiều họ khóa tệp, bao gồm flock và record locks qua fcntl. Trên filesystem cục bộ, chúng thường có quy tắc và miền khóa riêng; không được giả định một khóa Java sẽ tự động xung đột với khóa được tạo bởi lệnh shell flock, thư viện native hoặc chương trình dùng một họ API khác.

Nếu hệ thống cần phối hợp Java với một tiến trình native, hãy chọn rõ một giao thức khóa chung và kiểm thử cả hai phía. Kiểm thử chỉ bằng hai JVM không chứng minh khả năng tương tác với công cụ dùng API khóa khác.

### 5.2. Đóng file descriptor và vòng đời khóa

Một số loại POSIX record lock truyền thống gắn với process và có quy tắc giải phóng liên quan đến việc đóng file descriptor. Các cơ chế khóa mới như open-file-description locks có quy tắc khác. Chi tiết này đặc biệt quan trọng khi trộn Java với mã native hoặc nhiều thư viện cùng mở một tệp.

Không suy luận vòng đời khóa từ một ví dụ dùng flock hoặc fcntl trong shell. Hãy xác định loại lock mà JDK/provider đang dùng trên phiên bản triển khai và kiểm thử tác động của việc mở/đóng nhiều channel đến cùng tệp.

### 5.3. Advisory lock không chặn writer không hợp tác

Một phép thử hữu ích là:

1. Process A lấy exclusive lock trên LOCK.
2. Process B không xin khóa và ghi trực tiếp vào tệp dữ liệu.
3. Quan sát xem thao tác ghi của B có bị ngăn không.

Trên filesystem advisory, B thường vẫn có thể ghi dữ liệu nếu không sử dụng cùng giao thức. Đây không phải lỗi của FileLock; đó là giới hạn của mô hình khóa. Ứng dụng phải kiểm soát mọi writer và bảo vệ quyền truy cập thư mục/tệp phù hợp.

## 6. NFS: khóa qua mạng và phục hồi trạng thái

NFS không chỉ là một ổ đĩa cục bộ có độ trễ cao. Client và server phối hợp qua giao thức mạng; hành vi khóa phụ thuộc phiên bản NFS, hệ điều hành, mount options và dịch vụ quản lý khóa.

NFSv3 thường phối hợp khóa qua Network Lock Manager (NLM) cùng các thành phần liên quan. NFSv4 tích hợp quản lý trạng thái và khóa trong giao thức. Cách triển khai và phục hồi sau sự cố khác nhau giữa các phiên bản và hệ điều hành.

### 6.1. Các tình huống cần kiểm thử

- Hai client trên hai máy khác nhau cùng khóa một file trên cùng export.
- Một client bị ngắt mạng trong lúc giữ khóa.
- NFS server khởi động lại khi client đang giữ khóa.
- Client reconnect và cố gắng tiếp tục thao tác sau khi server phục hồi.
- Client bị treo lâu hơn thời gian lease hoặc thời gian phục hồi của giao thức.
- Một client mount cùng export với tùy chọn khác hoặc đường dẫn khác.
- Một tiến trình khác ghi dữ liệu mà không tuân thủ lock protocol.

Không giả định server reboot sẽ giải phóng hoặc khôi phục mọi khóa ngay lập tức theo cùng một cách. Một số giao thức có giai đoạn grace/reclaim; client có thể cần khôi phục trạng thái khóa. Ứng dụng nên xử lý lỗi I/O và trạng thái khóa không còn hợp lệ bằng recovery, không tiếp tục ghi như thể khóa chắc chắn vẫn còn.

### 6.2. Cache và độ nhìn thấy dữ liệu

NFS có thể dùng cache ở client cho metadata hoặc nội dung tùy phiên bản, cấu hình và thao tác. Khóa không tự biến mọi lần đọc/ghi thành một giao dịch nhất quán. Cần kiểm tra riêng:

- Thời điểm client khác nhìn thấy nội dung sau khi writer đóng/force tệp.
- Metadata cache ảnh hưởng đến việc nhận diện tệp hoặc kích thước như thế nào.
- Thao tác rename có hiển thị như mong đợi với các client đồng thời không.
- Lock và nội dung được phục hồi thế nào sau reconnect.

### 6.3. Không xem FileLock như cơ chế consensus phân tán

Một lock trên NFS không tự cung cấp fencing token hoặc chứng minh client cũ không còn quyền ghi sau khi mất kết nối. Nếu ứng dụng cần bảo đảm mạnh khi có partition hoặc client stale, cần một cơ chế điều phối có epoch/fencing được kiểm tra tại nơi ghi, hoặc một dịch vụ điều phối/transaction tập trung.

## 7. SMB và Windows file sharing

SMB cho phép client truy cập file trên server và phối hợp khóa qua giao thức. Hành vi thực tế phụ thuộc phiên bản SMB, server, client, cấu hình share, filesystem phía server và cách các ứng dụng mở tệp.

SMB còn có oplock hoặc lease để tối ưu cache và phối hợp truy cập. Khi kết nối bị ngắt, server restart hoặc client reconnect, trạng thái lease/lock có thể cần được phục hồi hoặc bị thu hồi. Các tình huống đó có thể làm thao tác I/O thất bại dù client trước đó đã lấy khóa.

### 7.1. Kiểm thử SMB

- Hai máy Windows cùng truy cập một share và lấy khóa cùng vùng.
- Một client Linux và một client Windows cùng truy cập share SMB.
- Thử shared và exclusive lock.
- Ngắt kết nối mạng của holder rồi kết nối lại.
- Restart SMB server hoặc dịch vụ file server trong môi trường thử nghiệm.
- Thay đổi cấu hình share hoặc phiên bản giao thức và lặp lại test.
- Kiểm tra hành vi rename/delete khi các client đang mở file.

Không giả định khóa Java trên một share SMB sẽ tương tác đúng với mọi chương trình dùng API native hoặc một cơ chế lock khác. Nếu có client ngoài Java, kiểm thử liên vận với đúng ứng dụng đó.

## 8. So sánh hành vi điển hình

Bảng dưới đây là định hướng kiểm thử, không phải cam kết giống nhau cho mọi phiên bản hệ điều hành hoặc filesystem:

| Môi trường | Hành vi khóa thường gặp | Rủi ro cần xác minh |
| --- | --- | --- |
| Windows, NTFS cục bộ | Khóa byte-range thường được hệ điều hành thực thi với I/O file thông thường | Sharing mode, rename/delete khi handle mở, shared lock, API truy cập khác |
| Linux, ext4/XFS cục bộ | Record lock thường mang tính advisory | Writer bỏ qua khóa, khác biệt flock/fcntl, vòng đời descriptor |
| NFS | Khóa được phối hợp qua client/server và phụ thuộc giao thức/mount | Mất mạng, server restart, reclaim/grace, cache và stale state |
| SMB | Server quản lý khóa và trạng thái lease/oplock | Reconnect, server restart, client khác hệ điều hành, cache và rename |
| Thư mục đồng bộ đám mây | Không nhất thiết là filesystem có khóa liên tiến trình đầy đủ | Đồng bộ bất đồng bộ, conflict copy, thay file từ client khác |

Không dùng bảng này để suy ra một filesystem cụ thể hỗ trợ gì. Hãy ghi lại chính xác hệ điều hành, JDK, provider, filesystem, giao thức và cấu hình mount trong kết quả kiểm thử.

## 9. Mẫu dùng FileLock với khóa trong JVM

Ví dụ dưới đây minh họa hai lớp khóa: ReentrantLock điều phối các luồng trong một JVM; FileLock phối hợp các JVM khác cùng dùng lock file.

Các import chính cho hai ví dụ Java ở phần này:

    import java.io.IOException;
    import java.nio.channels.FileChannel;
    import java.nio.channels.FileLock;
    import java.nio.channels.OverlappingFileLockException;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;
    import java.time.Duration;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.locks.LockSupport;
    import java.util.concurrent.locks.ReentrantLock;

    private final ReentrantLock localLock = new ReentrantLock();

    void updateStore(Path lockPath) throws IOException, InterruptedException {
        localLock.lockInterruptibly();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock fileLock =
                channel.lock(0L, Long.MAX_VALUE, false)) {

            if (!fileLock.isValid()) {
                throw new IOException("File lock không còn hợp lệ");
            }

            updateFiles();
        } finally {
            localLock.unlock();
        }
    }

Trong ví dụ, localLock chỉ là một khóa minh họa. Ứng dụng có nhiều kho hoặc nhiều lock file cần quản lý khóa JVM theo đúng phạm vi tài nguyên, tránh dùng một khóa toàn cục gây nghẽn không cần thiết.

Mở channel với CREATE, READ và WRITE cho phép tạo lock file nếu chưa có và đáp ứng yêu cầu truy cập khi xin exclusive lock. Không xóa lock file trong finally; chỉ giải phóng FileLock và đóng channel.

Nếu lock() bị interrupt trong lúc chờ, NIO có thể đóng channel và ném FileLockInterruptionException. try-with-resources đóng các tài nguyên đã mở; caller cần truyền tiếp hoặc xử lý tín hiệu interrupt đúng quy ước. Không bắt rồi bỏ qua lỗi này.

## 10. Timeout khi chờ FileLock

FileChannel.lock() không có tham số timeout. tryLock() không chờ và trả về null nếu một chương trình khác đang giữ khóa xung đột. Muốn giới hạn thời gian chờ, ứng dụng có thể lặp tryLock() với backoff ngắn và deadline dùng System.nanoTime().

    static FileLock acquireWithTimeout(
            FileChannel channel,
            Duration timeout)
            throws IOException, InterruptedException {

        long budget = timeout.toNanos();
        long started = System.nanoTime();

        while (true) {
            if (Thread.interrupted()) {
                throw new InterruptedException("Bị hủy khi chờ file lock");
            }

            try {
                FileLock lock = channel.tryLock(
                    0L,
                    Long.MAX_VALUE,
                    false
                );
                if (lock != null) {
                    return lock;
                }
            } catch (OverlappingFileLockException e) {
                throw new IOException(
                    "JVM hiện tại đã giữ vùng khóa chồng lấn",
                    e
                );
            }

            long remaining = budget - (System.nanoTime() - started);
            if (remaining <= 0) {
                return null;
            }

            LockSupport.parkNanos(
                Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(25))
            );
        }
    }

Hàm này là một mẫu polling đơn giản. Nó cần được gọi sau khi đã lấy khóa trong JVM để tránh OverlappingFileLockException do một luồng khác trong cùng tiến trình giữ vùng đó. Caller phải xử lý null như timeout và không gọi release() khi không nhận được khóa.

Polling không bảo đảm công bằng giữa các tiến trình; một writer khác có thể liên tục lấy khóa trước. Với filesystem mạng, một lần tryLock() hoặc I/O liên quan vẫn có thể bị chậm bởi provider. Timeout của vòng lặp không nhất thiết giới hạn thời gian của một lời gọi hệ thống đang bị chặn.

## 11. Khóa toàn bộ tệp hay khóa vùng byte?

Khóa toàn bộ lock file thường phù hợp với kho dữ liệu nhỏ hoặc thao tác cập nhật nhiều tệp:

    FileLock lock = channel.lock(0L, Long.MAX_VALUE, false);

Ưu điểm:

- Giao thức đơn giản, ít khả năng hai writer khóa nhầm vùng.
- Dễ kiểm tra bằng công cụ đa tiến trình.
- Phù hợp với quy trình đọc-sửa-ghi, manifest hoặc thay thế generation.

Nhược điểm là mọi writer phải chờ nhau dù cập nhật các bản ghi độc lập.

Khóa vùng byte phù hợp khi định dạng có record cố định và offset được xác định rõ. Ví dụ, nếu mỗi record có 128 byte, record thứ n có thể dùng:

    long position = Math.multiplyExact(n, 128L);
    FileLock lock = channel.lock(position, 128L, false);

Phải dùng Math.multiplyExact hoặc kiểm tra tràn khi tính offset. Nếu record có độ dài biến đổi, bị compact hoặc di chuyển, khóa vùng byte dựa trên offset có thể không còn bảo vệ đúng bản ghi.

Mọi tiến trình phải tính cùng một offset và kích thước. Nếu một tiến trình khóa toàn bộ tệp còn tiến trình khác khóa vùng nhỏ, kết quả phụ thuộc vùng giao nhau và semantics provider; hãy chọn một giao thức thống nhất.

## 12. Không dùng PID file thay cho khóa hệ điều hành

Một cách làm dễ gặp là ghi PID vào file LOCK rồi coi file tồn tại là đang có khóa. Cách này không đủ an toàn:

- Process có thể chết trước khi xóa file.
- PID có thể được hệ điều hành tái sử dụng.
- Hai process có thể cùng kiểm tra file chưa tồn tại rồi cùng tạo.
- Máy khác không thể xác định PID đó thuộc máy nào nếu không lưu host.
- Đồng hồ và cache mạng có thể khiến việc kiểm tra stale marker không đáng tin.

Có thể ghi thông tin owner để chẩn đoán, nhưng việc phối hợp phải dựa trên khóa thực sự hoặc một giao thức phân tán có lease/epoch rõ ràng. Đừng xóa lock file chỉ vì PID ghi bên trong không còn chạy.

## 13. Crash, đóng channel và tính hợp lệ của khóa

Trên filesystem cục bộ, khóa do hệ điều hành quản lý thường được giải phóng khi process kết thúc hoặc channel liên quan được đóng. Trong Java, đóng channel sẽ giải phóng các khóa do channel đó giữ; gọi release() cũng giải phóng khóa cụ thể.

Điều này không có nghĩa mọi lỗi đều có thể bỏ qua:

- Nếu channel đóng ngoài dự kiến, FileLock.isValid() có thể trả false.
- Một thao tác I/O có thể ném ClosedChannelException hoặc ngoại lệ liên quan.
- Trên filesystem mạng, client/server có thể cần thời gian phục hồi trạng thái khóa sau khi mất kết nối.
- Nếu process chết giữa lúc ghi dữ liệu, việc khóa được giải phóng không tự khôi phục tệp đã ghi dở.

Khóa chỉ điều phối quyền truy cập; nó không thay thế journal, ghi tệp tạm, checksum hoặc backup. Sau crash, ứng dụng phải kiểm tra trạng thái dữ liệu và recovery theo giao thức đã thiết kế.

## 14. Tích hợp khóa với ghi nguyên tử

Một quy trình cập nhật bản ghi an toàn có thể dùng thứ tự:

1. Lấy khóa JVM cho tài nguyên.
2. Mở lock file ổn định và lấy FileLock.
3. Đọc lại version/hash hiện hành dưới khóa.
4. Ghi dữ liệu mới vào tệp tạm.
5. Force và xác minh tệp tạm.
6. Tạo backup hoặc journal nếu chính sách yêu cầu.
7. Publish bằng cơ chế atomic replacement đã được kiểm thử.
8. Xác minh target và ghi nhận commit.
9. Giải phóng FileLock, đóng channel và nhả khóa JVM.

Không nhả khóa liên tiến trình trước khi trạng thái commit đã rõ ràng. Nếu writer nhả khóa khi journal vẫn ở trạng thái chưa xác định, process khác có thể bắt đầu một giao dịch mới trên dữ liệu đang cần recovery.

### 14.1. Không thay lock file trong lúc publish dữ liệu

Lock file nên tách biệt với file dữ liệu. Nếu dùng chính file dữ liệu làm lock file rồi thay thế nó bằng rename, tiến trình khác có thể khóa một đối tượng tệp khác sau publish. Hãy khóa một file ổn định và thay thế file dữ liệu riêng.

### 14.2. Đừng giữ khóa trong lúc backup từ xa quá lâu

Nếu cần sao chép snapshot sang thiết bị backup từ xa, cân nhắc tạo một generation bất biến dưới khóa, công bố generation, rồi truyền bản snapshot bất biến ra ngoài khóa. Reader/writer tiếp theo có thể làm việc với generation mới mà backup vẫn đọc đúng snapshot cũ.

Nếu không có snapshot bất biến, việc nhả khóa trước khi backup hoàn tất có thể tạo ra backup trộn nhiều trạng thái. Quyết định phải dựa trên semantics của dữ liệu và yêu cầu RPO/RTO.

## 15. Kiểm thử bằng nhiều tiến trình độc lập

Kiểm thử bằng hai luồng trong cùng JVM không chứng minh khóa liên tiến trình hoạt động. Cần chạy ít nhất hai JVM độc lập cùng mở một lock file.

Một chương trình probe đơn giản có thể có hai chế độ:

    public final class LockProbe {
        public static void main(String[] args) throws Exception {
            Path lockPath = Path.of(args[0]);
            String mode = args[1];

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE)) {

                if ("hold".equals(mode)) {
                    try (FileLock lock =
                            channel.lock(0L, Long.MAX_VALUE, false)) {
                        System.out.println("LOCKED");
                        System.out.flush();
                        Thread.sleep(Long.parseLong(args[2]));
                    }
                } else if ("try".equals(mode)) {
                    try (FileLock lock =
                            channel.tryLock(0L, Long.MAX_VALUE, false)) {
                        System.out.println(
                            lock == null ? "BUSY" : "ACQUIRED"
                        );
                    }
                }
            }
        }
    }

Quy trình test:

1. Tạo một thư mục test riêng và một lock file duy nhất.
2. Khởi chạy Process A ở chế độ hold; đợi stdout báo LOCKED.
3. Khởi chạy Process B ở chế độ try; xác nhận kết quả mong đợi là BUSY.
4. Chờ Process A kết thúc và xác nhận Process B có thể lấy khóa.
5. Lặp lại với Process A bị kết thúc đột ngột.
6. Chạy thêm test shared/shared và shared/exclusive nếu ứng dụng dùng shared lock.

Dùng marker hoặc pipe để đồng bộ thời điểm bắt đầu. Tránh chỉ dùng Thread.sleep() ở test driver để đoán rằng process A đã lấy khóa; sleep có thể khiến test chập chờn trên máy chậm.

## 16. Ma trận kiểm thử theo nền tảng

Nên chạy cùng một bộ test trên các môi trường mục tiêu:

| Nhóm test | Windows local | Linux local | NFS | SMB |
| --- | --- | --- | --- | --- |
| Hai JVM khóa cùng vùng | Có | Có | Có, trên hai client | Có, trên hai client |
| Exclusive đối đầu exclusive | Có | Có | Có | Có |
| Shared đối đầu shared | Có | Có | Có | Có |
| Shared đối đầu exclusive | Có | Có | Có | Có |
| Vùng byte giao nhau/không giao nhau | Có | Có | Có | Có |
| Kill process đang giữ khóa | Có | Có | Có | Có |
| Mất mạng hoặc server restart | Không áp dụng cho local | Không áp dụng cho local | Có | Có |
| Xóa/đổi tên lock file đang mở | Có | Có | Có | Có |
| Writer không xin khóa | Có | Có | Có | Có |
| Client khác hệ điều hành | Tùy share | Tùy share | Có thể | Nên có |

Với mỗi test, ghi nhận:

- Hệ điều hành và phiên bản.
- JDK vendor, phiên bản Java và provider.
- Loại filesystem hoặc giao thức (NTFS, ext4, XFS, NFSv3/v4, SMB2/3...).
- Mount options và cấu hình share có liên quan.
- Đường dẫn thực tế của lock file.
- Loại khóa, vị trí và kích thước vùng byte.
- Kết quả API, exception, thời gian chờ và trạng thái isValid().
- Hành vi đọc/ghi của process tuân thủ và process không tuân thủ khóa.
- Trạng thái dữ liệu sau khi process chết hoặc kết nối phục hồi.

Không gộp kết quả của nhiều phiên bản hệ thống vào một nhãn chung như Linux pass. Ghi lại chính xác môi trường để lần nâng cấp JDK, kernel, server hoặc mount options có thể chạy lại cùng bộ kiểm thử.

## 17. Quan sát cấu hình môi trường

Ngoài kết quả test, lưu thông tin nền tảng để giải thích khác biệt:

Trên mọi nền tảng, ghi:

- System.getProperty("os.name")
- System.getProperty("os.version")
- System.getProperty("java.version")
- FileStore.name(), FileStore.type() và thuộc tính hỗ trợ nếu provider công bố.

Trên Linux, ghi thêm mount source, filesystem type và mount options của đường dẫn thử nghiệm. Các công cụ như findmnt hoặc mount có thể giúp xác định cấu hình thực tế; không suy ra filesystem chỉ từ tên thư mục.

Trên Windows, ghi volume/filesystem, đường dẫn local hay UNC share, SMB version và cấu hình share/server liên quan. Một đường dẫn ổ đĩa được map có thể trỏ tới SMB share; đừng xếp nó vào nhóm local chỉ vì nó có ký tự ổ đĩa.

Với NFS/SMB, ghi cả thông tin phía server nếu có thể. Client-side test đơn lẻ không mô tả đầy đủ cấu hình của hệ thống từ xa.

## 18. Cách diễn giải kết quả

Một số kết quả cần được hiểu đúng:

| Kết quả | Diễn giải |
| --- | --- |
| tryLock() trả null | Có khóa xung đột từ chương trình khác theo cơ chế provider |
| tryLock() ném OverlappingFileLockException | JVM hiện tại đã giữ vùng khóa chồng lấn |
| lock() bị chặn rồi tiếp tục sau khi holder nhả khóa | Hai process đang phối hợp qua cùng miền khóa |
| Writer không xin khóa vẫn ghi được | Hành vi phù hợp với khóa advisory hoặc đường truy cập không bị khóa thực thi |
| Shared lock trả về isShared() == false | Yêu cầu shared đã bị chuyển thành exclusive |
| Khóa mất hiệu lực hoặc I/O thất bại sau reconnect | Cần recovery; không tiếp tục dựa trên trạng thái khóa cũ |
| Xóa lock file làm process khác lấy được khóa mới | Giao thức lock file không ổn định; cần giữ nguyên đối tượng tệp |

Một test pass chỉ chứng minh hành vi trong đúng cấu hình và đường truy cập đã kiểm thử. Nó không chứng minh mọi chương trình, mọi mount hoặc mọi phiên bản server đều tuân thủ cùng semantics.

## 19. Những giới hạn mà FileLock không giải quyết

FileLock không cung cấp:

- Một giao dịch nguyên tử bao trùm nhiều tệp.
- Rollback dữ liệu khi process chết giữa lúc ghi.
- Fencing token để ngăn client stale ghi sau khi mất quyền khóa.
- Tính nhất quán cache trên mọi filesystem mạng.
- Tự động phối hợp với chương trình không dùng cùng loại khóa.
- Khóa trong JVM thay cho ReentrantLock hoặc synchronized.
- Timeout tổng quát cho mọi thao tác I/O.

Nếu ứng dụng chạy trên nhiều máy và yêu cầu một writer duy nhất ngay cả khi có network partition, hãy đánh giá một dịch vụ điều phối hoặc kho dữ liệu có transaction. Nếu vẫn dùng filesystem, cần thiết kế fencing/epoch được kiểm tra tại nơi ghi, generation bất biến và quy trình recovery phù hợp.

## 20. Nguyên tắc cần ghi nhớ

- FileLock khóa một vùng byte của một đối tượng tệp; mọi tiến trình phải dùng cùng lock file và cùng giao thức.
- Dùng khóa trong JVM để phối hợp luồng; dùng FileLock để phối hợp process.
- OverlappingFileLockException là xung đột trong cùng JVM, khác với null từ tryLock() khi chương trình khác giữ khóa.
- Shared lock có thể bị chuyển thành exclusive; kiểm tra isShared() nếu cần đồng thời reader.
- Giữ lock file ổn định; không xóa, đổi tên hoặc thay thế nó khi đang được sử dụng.
- Trên Linux, khóa record thường mang tính advisory; writer không hợp tác có thể bỏ qua khóa.
- Trên Windows, khóa vùng thường được hệ điều hành thực thi với I/O file thông thường, nhưng vẫn phải kiểm thử API và provider thực tế.
- NFS và SMB phụ thuộc giao thức, server, mount, cache, lease và phục hồi sau mất kết nối.
- Không giả định flock, fcntl, khóa Java và khóa của ứng dụng native luôn tương thích.
- Process exit thường giải phóng khóa cục bộ, nhưng không tự phục hồi dữ liệu đã ghi dở.
- Kết hợp khóa với tệp tạm, atomic publish, journal, checksum và backup.
- Chạy test bằng nhiều JVM và trên đúng filesystem triển khai; ghi lại đầy đủ cấu hình môi trường.
- Nếu cần bảo đảm phân tán mạnh, đánh giá fencing token hoặc dịch vụ điều phối chuyên dụng.

Kiểm chứng hành vi khóa trên đúng nền tảng giúp ứng dụng biết rõ giới hạn của cơ chế phối hợp. Khi giao thức khóa được dùng thống nhất, lock file ổn định và các kịch bản mất process/mất mạng được thử nghiệm, hệ thống lưu trữ tệp có thể xử lý đồng thời an toàn hơn và phục hồi có kiểm soát khi môi trường không hoạt động như kỳ vọng.
