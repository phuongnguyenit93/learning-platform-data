# Lưu bằng chứng về cấu hình và mức bảo đảm độ bền đã kiểm chứng

Một ứng dụng có thể gọi FileChannel.force(true), dùng ATOMIC_MOVE, khóa tệp và sao lưu định kỳ, nhưng chỉ liệt kê các API đó trong tài liệu chưa chứng minh dữ liệu thực sự được bảo vệ trong môi trường triển khai. Kết quả còn phụ thuộc JDK, filesystem provider, loại hệ thống tệp, mount options, thiết bị lưu trữ, bộ điều khiển, cấu hình ảo hóa và cách ứng dụng phối hợp các thao tác.

Muốn vận hành một kho dữ liệu dựa trên tệp an toàn, cần lưu lại **bằng chứng về cấu hình thực tế và các mức bảo đảm đã được kiểm chứng**. Hồ sơ này cho biết ứng dụng đã chạy trên môi trường nào, cấu hình nào được khai báo, thuộc tính nào quan sát được, phép thử nào đã thực hiện, kết quả ra sao và kết luận áp dụng trong phạm vi nào.

Bằng chứng không phải một lời cam kết chung rằng “dữ liệu luôn an toàn”. Một lần kiểm thử thành công chỉ hỗ trợ một kết luận có phạm vi cụ thể. Ví dụ, thử nghiệm process crash trên một máy ảo không chứng minh hệ thống chịu được mất điện đột ngột trên mọi thiết bị. Bài học này trình bày cách thiết kế evidence record có thể truy vết, kiểm tra và cập nhật khi môi trường thay đổi.

## 1. Vì sao cần lưu bằng chứng độ bền?

Độ bền dữ liệu (durability) là khả năng giữ lại những thay đổi đã được xác nhận sau các sự cố nằm trong phạm vi bảo đảm của hệ thống. Với lưu trữ bằng tệp, nhiều lớp tham gia vào kết quả:

- Ứng dụng quyết định thứ tự ghi, force, rename, cập nhật journal và trả kết quả cho caller.
- JDK và filesystem provider chuyển các lời gọi Java thành thao tác hệ điều hành.
- Hệ điều hành và filesystem quản lý cache, metadata, journal và thứ tự ghi.
- Driver, bộ điều khiển, thiết bị và cache phần cứng quyết định byte được giữ lại như thế nào khi mất nguồn.
- Nền tảng triển khai như container, volume, network filesystem hoặc máy ảo có thể thêm một lớp lưu trữ khác.

Nếu chỉ lưu cấu hình ứng dụng, người vận hành chưa biết filesystem nào thực sự được dùng hoặc thiết bị có đáp ứng chính sách đồng bộ hay không. Nếu chỉ lưu kết quả test, người đọc không biết test đã chạy trên môi trường nào. Vì vậy, evidence record phải liên kết cấu hình, môi trường, thao tác kiểm chứng và kết luận.

Ví dụ, một báo cáo có câu “atomic replace đã được kiểm chứng” cần trả lời:

1. Tệp nguồn và đích nằm trên cùng filesystem hay không?
2. Có dùng đúng provider và mount giống môi trường production không?
3. Đích đã tồn tại khi thử hay chưa?
4. Có quan sát được reader trong lúc replace không?
5. Test kiểm tra atomicity của namespace hay khả năng sống sót sau mất điện?
6. Kết quả có log, mã test, thời gian và định danh môi trường để truy vết không?

Nếu thiếu những thông tin đó, kết luận rất dễ bị áp dụng rộng hơn bằng chứng thực tế.

## 2. Phân biệt cấu hình khai báo, trạng thái quan sát và bảo đảm đã kiểm chứng

Hồ sơ nên tách ít nhất bốn loại thông tin:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Declared configuration | Cấu hình mà ứng dụng hoặc hạ tầng khai báo | Chính sách gọi force(true), volume dự kiến, backup schedule |
| Observed environment | Giá trị đọc được từ môi trường tại thời điểm thu thập | JDK version, provider scheme, FileStore type |
| Tested behavior | Hành vi được quan sát qua một phép thử cụ thể | Atomic move test PASS trên thư mục thử |
| Verified claim | Kết luận giới hạn được hỗ trợ bởi cấu hình và test | Process-crash recovery PASS trên build và filesystem đã ghi nhận |

Không gộp các loại này thành một trường boolean như durable=true. Một cấu hình có thể được khai báo nhưng chưa triển khai; một phép thử có thể PASS trong môi trường staging nhưng không chạy trên production; một API có thể trả về bình thường nhưng chưa được kiểm chứng qua mất điện.

Nên dùng trạng thái tường minh:

- DECLARED: có trong cấu hình hoặc thiết kế.
- OBSERVED: đã thu thập được từ môi trường.
- TESTED_PASS: phép thử đã chạy và đạt tiêu chí.
- TESTED_FAIL: phép thử đã chạy và không đạt.
- NOT_TESTED: chưa có bằng chứng.
- INCONCLUSIVE: phép thử không đủ dữ liệu để kết luận.
- EXPIRED: bằng chứng đã quá hạn theo chính sách hoặc môi trường đã thay đổi.

Các trạng thái trên là quy ước nội bộ cho catalog bằng chứng, không phải chứng nhận tiêu chuẩn bên ngoài. Mỗi kết luận phải chỉ rõ nguồn và phạm vi.

## 3. Những cấu hình cần ghi nhận

Không phải mọi hệ thống đều cần lưu cùng một tập thuộc tính. Với kho dữ liệu Java dựa trên tệp, một hồ sơ nền tảng thường ghi:

| Nhóm | Thông tin nên ghi |
|---|---|
| Ứng dụng | Tên service, build ID, commit/version, cấu hình lưu trữ đang dùng |
| Runtime | JDK vendor, Java version, runtime version, JVM flags liên quan |
| Hệ điều hành | Tên, phiên bản, kernel/build và kiến trúc |
| Java filesystem | Provider scheme, loại FileSystem, đường dẫn root logic |
| FileStore | Name, type, read-only và các attribute view được hỗ trợ |
| Volume | ID logic, loại volume, encryption policy, nơi lưu trữ |
| Mount | Filesystem type, mount options và chính sách cache nếu có |
| Thiết bị | Loại media/controller và thông tin liên quan đến write cache nếu được quản trị |
| Giao thức ghi | Tùy chọn open, buffer, force policy, atomic replace protocol |
| Đồng thời | FileLock hoặc lock manager, phạm vi khóa và quy tắc writer |
| Backup | Lịch chạy, retention, nơi lưu bản sao và kết quả restore gần nhất |
| Kiểm chứng | Test ID, thời điểm, kết quả, log/artifact và người hoặc pipeline thực hiện |

Một số thông tin như mount options, loại thiết bị và chính sách cache không có API Java portable để đọc đầy đủ. Phải thu thập chúng từ cấu hình hệ điều hành, nền tảng triển khai hoặc hệ thống quản trị hạ tầng. Không suy đoán mount options chỉ từ FileStore.type().

Chỉ lưu các thông tin cần cho kiểm chứng. Tránh ghi password, token, private key, credential, nội dung tệp khách hàng hoặc đường dẫn tuyệt đối chứa thông tin nhạy cảm vào evidence record. Có thể dùng root ID hoặc volume ID đã được chuẩn hóa thay cho đường dẫn thật.

## 4. Thu thập thông tin runtime và FileStore bằng Java

Java có thể thu thập một phần cấu hình quan sát được. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.Path;

static void printStorageEnvironment(Path storageRoot)
        throws IOException {
    Path root = storageRoot.toAbsolutePath().normalize();
    FileSystem fileSystem = root.getFileSystem();
    FileStore store = Files.getFileStore(root);

    System.out.println("java.version="
            + System.getProperty("java.version"));
    System.out.println("java.vendor="
            + System.getProperty("java.vendor"));
    System.out.println("os.name="
            + System.getProperty("os.name"));
    System.out.println("os.version="
            + System.getProperty("os.version"));
    System.out.println("os.arch="
            + System.getProperty("os.arch"));

    System.out.println("filesystem.provider="
            + fileSystem.provider().getScheme());
    System.out.println("filesystem.class="
            + fileSystem.getClass().getName());
    System.out.println("filestore.name=" + store.name());
    System.out.println("filestore.type=" + store.type());
    System.out.println("filestore.readOnly=" + store.isReadOnly());
    System.out.println("posix.attributes="
            + store.supportsFileAttributeView("posix"));
    System.out.println("dos.attributes="
            + store.supportsFileAttributeView("dos"));
}
~~~

Ví dụ này thu thập giá trị do JVM và provider báo cáo. FileStore.name() và type() là mô tả của provider, không phải định danh ổ đĩa bất biến. Chúng có thể thay đổi sau khi mount hoặc nâng cấp hệ thống. supportsFileAttributeView chỉ cho biết provider hỗ trợ view thuộc tính; nó không chứng minh khả năng atomic move, force hay durability.

Đường dẫn root phải tồn tại và có thể truy cập khi gọi Files.getFileStore. Nếu root chưa được tạo, ứng dụng cần xác định volume từ thư mục cha đã tồn tại hoặc thực hiện bước provision trước khi thu thập.

Runtime.version() có từ Java 9. Nếu cần ghi chi tiết runtime trong ứng dụng chạy Java 9 trở lên, có thể thêm:

~~~java
System.out.println("runtime.version=" + Runtime.version());
~~~

Không dùng các thuộc tính trên như bằng chứng đầy đủ về hạ tầng. Chúng chỉ là một phần của evidence record và cần liên kết với manifest triển khai hoặc dữ liệu do quản trị viên cung cấp.

## 5. Ghi nhận chính sách ghi và đồng bộ

Evidence record nên mô tả giao thức ghi đang được triển khai, không chỉ tên API:

- Tệp được mở với READ, WRITE, CREATE, CREATE_NEW, APPEND hay TRUNCATE_EXISTING.
- Buffer có được flush và stream/channel có được đóng trong mọi nhánh hay không.
- Thời điểm gọi FileChannel.force(false) hoặc force(true).
- Có ghi tệp tạm trong cùng thư mục với target hay không.
- Có dùng StandardCopyOption.ATOMIC_MOVE hay không.
- Cách xử lý AtomicMoveNotSupportedException.
- Cách cập nhật metadata hoặc manifest sau khi replace.
- Có khóa writer và reader theo giao thức nào.
- Khi lỗi xảy ra, operation được đánh dấu retry, conflict hay needs-reconciliation ra sao.

Không ghi đơn giản force=true rồi kết luận dữ liệu bền vững. Cần mô tả force được gọi trên channel nào, sau thao tác nào, trước hay sau rename và có bao phủ metadata cần thiết hay không.

FileChannel.force(true) yêu cầu cập nhật nội dung và metadata của tệp được ghi tới thiết bị lưu trữ theo hợp đồng API. Với tệp trên bộ nhớ cục bộ, API mô tả bảo đảm cho những cập nhật được thực hiện qua channel; với thiết bị không phải local storage, Java không đưa ra cùng một bảo đảm. Hành vi cuối cùng còn phụ thuộc hệ điều hành, filesystem và phần cứng.

## 6. Thiết kế evidence record

Một record nên chứa metadata đủ để truy vết, kết quả test và giới hạn:

~~~json
{
  "schemaVersion": 1,
  "evidenceId": "durability-2026-0042",
  "collectedAt": "2026-12-09T03:00:00Z",
  "service": "DATA_PERSISTENCE_FILE_PERSISTENCE",
  "applicationBuild": "build-8f31c2",
  "environmentId": "storage-prod-a",
  "scope": {
    "rootId": "primary-data",
    "fileStoreType": "example-fs",
    "providerScheme": "file"
  },
  "runtime": {
    "javaVersion": "21",
    "os": "Linux",
    "architecture": "x86_64"
  },
  "declared": {
    "forcePolicy": "force(true) after data write",
    "replacePolicy": "same-directory temp and atomic move",
    "backupPolicy": "daily with restore verification"
  },
  "tests": [
    {
      "testId": "atomic-replace-01",
      "result": "TESTED_PASS",
      "testedAt": "2026-12-08T22:00:00Z",
      "artifact": "test-run-991/atomic-replace.log"
    }
  ],
  "limitations": [
    "Power-loss test not performed",
    "Directory metadata durability not independently verified"
  ],
  "revalidateOn": [
    "JDK upgrade",
    "filesystem or mount change",
    "storage controller change"
  ]
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Không được sao chép chúng thành kết quả thực tế nếu chưa thu thập. Evidence record cần ghi nguồn của từng thông tin, chẳng hạn runtime API, deployment manifest, hệ điều hành hoặc test pipeline.

Nên phân biệt:

- collectedAt: lúc thu thập hồ sơ.
- testedAt: lúc phép thử cụ thể chạy.
- validFor: môi trường hoặc build mà bằng chứng áp dụng.
- expiresAt hoặc revalidateOn: thời điểm hoặc thay đổi làm bằng chứng cần kiểm tra lại.

Không nên ghi một trường verified=true cho cả hồ sơ nếu một số test chưa chạy hoặc đã hết hạn. Trạng thái nên gắn với từng claim hoặc từng test.

## 7. Ánh xạ claim với phép thử và artifact

Mỗi claim về durability phải truy ngược được tới một hoặc nhiều phép thử:

| Claim | Bằng chứng cần có | Kết luận không được suy rộng |
|---|---|---|
| Tệp tạm được ghi đầy đủ trước công bố | Kiểm tra byte/length/digest và thứ tự force | Không chứng minh mất điện không làm mất rename |
| Atomic replace được hỗ trợ | Test move trên cùng FileStore và quan sát reader | Không chứng minh force hay power-loss durability |
| Lock ngăn writer hợp tác ghi chồng | Test nhiều tiến trình dùng cùng lock protocol | Không bảo vệ trước chương trình bỏ qua lock |
| Journal phục hồi được process crash | Fault injection và restart test | Không tương đương mất điện hoặc lỗi thiết bị |
| Backup có thể khôi phục | Restore test và kiểm tra digest/metadata | Không chứng minh mọi bản backup trong tương lai đều hợp lệ |
| Force được gọi đúng thứ tự | Trace/log hoặc test kiểm tra giao thức | Không chứng minh thiết bị thật đã lưu mọi byte sau power loss |

Artifact nên bao gồm test ID, mã nguồn hoặc version test, log, cấu hình test, kết quả assertion và checksum của artifact. Nếu artifact lưu ở nơi khác, record phải giữ một định danh ổn định và quyền truy cập để người kiểm tra có thể mở lại.

Một kết quả PASS không có log hoặc không biết build nào đã chạy sẽ khó dùng trong audit. Ngược lại, một log dài không có test ID, tiêu chí pass/fail và môi trường cũng khó chứng minh điều gì.

## 8. Kiểm chứng atomic move trên đúng filesystem

Khả năng atomic move phụ thuộc provider và hệ thống tệp. Một test hữu ích cần tạo source và target trong cùng thư mục thử, trên cùng FileStore mà ứng dụng sẽ dùng:

1. Tạo tệp đích với nội dung phiên bản cũ.
2. Tạo tệp tạm với nội dung mới đã xác minh.
3. Chạy một hoặc nhiều reader liên tục mở target và xác minh mỗi nội dung quan sát được là phiên bản cũ hoặc mới hoàn chỉnh.
4. Thực hiện move với ATOMIC_MOVE.
5. Ghi nhận exception, trạng thái source/target và digest cuối.
6. Lặp lại với target tồn tại và target chưa tồn tại theo các trường hợp provider hỗ trợ.
7. Ghi FileStore, provider, OS, JDK, test ID và artifact.

Không dùng một thư mục ở filesystem khác để tạo source rồi move sang target nếu muốn kiểm tra atomic move cùng filesystem. Cũng không suy luận rằng một lần test trên ổ local chứng minh hành vi giống hệt trên NFS, SMB, volume container hoặc filesystem ảo.

Test atomic move xác nhận hành vi namespace trong điều kiện test. Nó không kiểm tra khả năng sống sót của rename sau mất điện và không chứng minh metadata thư mục đã bền vững.

## 9. Kiểm chứng force và thứ tự ghi

Một test giao thức ghi nên xác nhận thứ tự:

~~~text
Ghi dữ liệu vào temp
        |
        v
Force dữ liệu temp
        |
        v
Move temp -> target
        |
        v
Ghi nhận commit
        |
        v
Xác minh target
~~~

Có thể dùng fault injection để dừng tiến trình sau từng bước:

- Sau khi ghi một phần dữ liệu.
- Sau khi ghi đủ dữ liệu nhưng trước force.
- Sau force nhưng trước move.
- Sau move nhưng trước khi ghi COMMITTED.
- Sau commit nhưng trước cleanup.

Sau mỗi lần restart, kiểm tra target, temp, journal và digest. Mục tiêu là xác nhận recovery không báo commit sai, không xóa phiên bản hợp lệ và có thể chạy lặp lại.

Process kill chỉ kiểm tra một lớp sự cố. Dữ liệu trong page cache của hệ điều hành vẫn có thể tồn tại sau khi tiến trình chết. Vì vậy, process-crash test không chứng minh khả năng chịu OS crash hoặc power loss.

Để đánh giá power-loss durability, cần môi trường kiểm thử có khả năng ngắt nguồn hoặc mô phỏng mất điện ở lớp hạ tầng phù hợp, thiết bị đại diện, tiêu chí phục hồi và kiểm tra sau khởi động. Kết quả chỉ áp dụng cho cấu hình đã thử; không suy rộng sang phần cứng hoặc firmware khác.

## 10. Kiểm chứng khóa liên tiến trình

FileLock không tự bảo vệ dữ liệu nếu writer khác không tuân thủ cùng giao thức. Evidence record nên mô tả:

- Khóa trên lock file riêng hay vùng byte của data file.
- Khóa shared hay exclusive.
- Phạm vi khóa theo tệp, record hoặc operation.
- Hành vi khi tiến trình chết.
- Cách xử lý OverlappingFileLockException trong cùng JVM.
- Filesystem local hay network.
- Các tiến trình ngoài ứng dụng có được phép ghi trực tiếp hay không.

Test nhiều tiến trình nên chạy đồng thời trên cùng thư mục lưu trữ:

1. Khởi chạy writer A và lấy khóa.
2. Khởi chạy writer B, xác nhận nó chờ hoặc nhận trạng thái xung đột theo thiết kế.
3. Cho A ghi, force và giải phóng khóa.
4. Cho B tiếp tục, ghi một operation khác.
5. Xác minh sequence, checksum và nội dung cuối không bị xen kẽ.
6. Dừng cưỡng bức A khi đang giữ khóa; xác minh B có thể phục hồi khóa sau khi hệ điều hành giải phóng tài nguyên.

Lặp lại trên đúng loại filesystem triển khai. Khóa trên network filesystem có thể có đặc tính khác với local filesystem. FileLock thường mang tính advisory trên nhiều nền tảng; một chương trình không dùng khóa vẫn có thể sửa tệp.

## 11. Kiểm chứng backup và restore

Có backup không đồng nghĩa đã có khả năng phục hồi. Bằng chứng backup nên bao gồm:

- Nguồn dữ liệu và generation hoặc thời điểm snapshot.
- Phương thức tạo bản sao và cách bảo đảm snapshot nhất quán.
- Nơi lưu bản backup và mức độc lập với storage gốc.
- Checksum hoặc manifest của từng tệp hoặc từng segment.
- Retention, encryption và quyền truy cập.
- Thời điểm restore test gần nhất.
- Kết quả đọc lại, checksum, số bản ghi và kiểm tra nghiệp vụ sau restore.

Restore test phải thực sự khôi phục vào một vị trí thử độc lập, không ghi đè dữ liệu production. Sau khi restore, kiểm tra:

1. Số lượng tệp và tổng dung lượng.
2. Checksum của các tệp quan trọng.
3. Header, version, journal và chỉ mục.
4. Khả năng mở dữ liệu bằng đúng phiên bản ứng dụng.
5. Các truy vấn hoặc thao tác nghiệp vụ đại diện.
6. Thời gian phục hồi và lượng dữ liệu có thể mất theo mục tiêu RPO/RTO.

Một backup có checksum đúng vẫn có thể không dùng được nếu thiếu manifest, khóa giải mã, schema hoặc metadata cần thiết. Vì thế, restore test cần bao phủ toàn bộ tập phụ thuộc để khởi động dịch vụ.

## 12. Phân biệt các cấp độ kiểm thử

Để tránh hiểu nhầm, evidence catalog có thể dùng các cấp kiểm chứng nội bộ:

| Cấp nội bộ | Phạm vi | Ví dụ |
|---|---|---|
| E0 - Configured | Đã ghi nhận cấu hình khai báo | Ứng dụng cấu hình gọi force(true) |
| E1 - API observed | Đã kiểm tra lời gọi và kết quả API | Move với ATOMIC_MOVE thành công trong test |
| E2 - Process recovery | Đã thử dừng tiến trình và khởi động lại | Journal và target phục hồi đúng |
| E3 - Host/storage fault | Đã thử OS reboot hoặc fault ở lớp lưu trữ đại diện | Kiểm tra dữ liệu sau reboot hoặc power cut có kiểm soát |
| E4 - Restore validated | Đã phục hồi bản backup và xác minh nghiệp vụ | Restore độc lập, checksum và truy vấn đều đạt |

Đây là thang phân loại do ứng dụng tự định nghĩa để tổ chức bằng chứng, không phải chứng nhận tiêu chuẩn hoặc bảo đảm phổ quát. Không phải mọi hệ thống đều cần E3, nhưng nếu yêu cầu nghiệp vụ bao gồm mất điện hoặc lỗi thiết bị thì E0-E2 không đủ để tuyên bố đã kiểm chứng kịch bản đó.

E4 là kiểm chứng khả năng restore, một chiều đánh giá riêng chứ không phải bước cao hơn E3 trong một thang tuyến tính. Một hệ thống có thể đạt cấp khác nhau cho từng claim. Ví dụ atomic move đạt E1, process recovery đạt E2, backup restore đạt E4, còn power-loss durability chưa kiểm thử. Không gộp tất cả thành một cấp chung.

Phải ghi rõ loại sự cố mà test mô phỏng:

| Loại sự cố | Ví dụ | Điều test có thể chứng minh |
|---|---|---|
| Process failure | Kill tiến trình hoặc ném lỗi tại điểm ghi | Recovery sau khi một process dừng |
| OS/host failure | Reboot cưỡng bức hoặc kernel crash | Trạng thái sau khi hệ điều hành khởi động lại |
| Power loss | Ngắt nguồn có kiểm soát trên thiết bị đại diện | Hành vi lưu trữ trong kịch bản mất điện đã thử |
| Device/media failure | Thiết bị lỗi hoặc mất một volume | Khả năng phát hiện lỗi và phục hồi từ bản sao khác |
| Site/zone failure | Mất vùng hạ tầng hoặc storage domain | Khả năng phục hồi từ bản sao ở miền độc lập |

Một test process failure không mô phỏng OS failure. Một test reboot bình thường cũng không nhất thiết tương đương power cut vì hệ điều hành có thể flush dữ liệu trước khi tắt. Ghi đúng fault model giúp người đọc hiểu test đã và chưa bao phủ điều gì.

## 13. Lưu bằng chứng một cách bền vững

Evidence record cũng là dữ liệu cần bảo vệ. Nếu chỉ lưu bằng chứng trong cùng một thư mục với dữ liệu mà nó mô tả, một lỗi filesystem có thể làm mất cả dữ liệu lẫn bằng chứng. Hãy cân nhắc:

- Ghi record theo append-only hoặc snapshot versioned.
- Mỗi record có schemaVersion, sequence, timestamp và checksum.
- Dùng manifest để xác định generation hiện hành.
- Sao lưu evidence sang miền lưu trữ độc lập.
- Hạn chế quyền sửa/xóa và ghi lại người hoặc pipeline tạo bằng chứng.
- Giữ artifact test, log và cấu hình gắn với evidence ID.
- Dùng chữ ký số hoặc MAC nếu cần phát hiện sửa đổi có chủ đích.

Một checksum đơn thuần chỉ phát hiện hỏng ngoài ý muốn nếu checksum không bị sửa cùng dữ liệu. Nếu audit yêu cầu tính xác thực, phải bảo vệ khóa ký riêng với vùng lưu trữ bằng chứng.

Không sửa record cũ để thay kết quả test. Hãy tạo evidence record mới liên kết tới record trước, nêu lý do chạy lại và kết quả thay thế. Lịch sử giúp người vận hành biết một claim từng được hỗ trợ bởi môi trường nào và khi nào nó hết hiệu lực.

## 14. Khi nào phải kiểm chứng lại?

Bằng chứng gắn với một cấu hình cụ thể. Cần đánh dấu hết hạn hoặc yêu cầu kiểm tra lại khi có thay đổi ảnh hưởng tới đường đi dữ liệu:

- Nâng cấp JDK, thay đổi JVM hoặc filesystem provider.
- Thay đổi OS, kernel, filesystem type hoặc mount options.
- Di chuyển từ local disk sang NFS, SMB, cloud volume hoặc container volume.
- Thay đổi storage controller, firmware, write cache hoặc chính sách power-loss protection.
- Thay đổi mã ghi, thứ tự force, rename, journal hoặc lock.
- Thay đổi cấu trúc backup, encryption key hoặc công cụ restore.
- Thay đổi topology replication hoặc snapshot của nền tảng.
- Phát hiện lỗi dữ liệu, restore thất bại hoặc sự cố storage.

Không phải mọi thay đổi đều bắt buộc chạy lại mọi test. Hãy lập ma trận phụ thuộc: thay đổi nào ảnh hưởng claim nào, rồi chọn bộ test tương ứng. Ví dụ đổi giao diện người dùng không tác động tới atomic move; đổi filesystem hoặc mount options thì có thể tác động trực tiếp.

## 15. Thiết kế manifest bằng chứng có version

Một manifest tổng hợp có thể tham chiếu nhiều evidence record:

~~~json
{
  "manifestVersion": 1,
  "environmentId": "storage-prod-a",
  "activeEvidenceGeneration": 17,
  "claims": {
    "atomicReplace": {
      "status": "TESTED_PASS",
      "evidenceId": "atomic-move-2026-17"
    },
    "processCrashRecovery": {
      "status": "TESTED_PASS",
      "evidenceId": "crash-recovery-2026-09"
    },
    "powerLossDurability": {
      "status": "NOT_TESTED",
      "evidenceId": null
    },
    "backupRestore": {
      "status": "TESTED_PASS",
      "evidenceId": "restore-drill-2026-04"
    }
  }
}
~~~

Manifest giúp dashboard hoặc công cụ vận hành hiển thị claim hiện hành mà không phải đọc toàn bộ artifact. Mỗi evidence ID phải trỏ tới record bất biến có checksum và metadata môi trường.

Khi tạo manifest mới:

1. Ghi các evidence record mới vào generation riêng.
2. Xác minh schema và checksum.
3. Kiểm tra mọi evidence ID được tham chiếu đều tồn tại.
4. Ghi manifest mới vào tệp tạm.
5. Force nội dung theo chính sách.
6. Công bố manifest bằng giao thức thay thế đã được kiểm chứng.
7. Giữ manifest cũ cho đến khi manifest mới được đọc lại và xác minh.

Việc công bố manifest cũng cần evidence về atomic move và durability. Không để manifest là điểm lỗi đơn mà không có bản trước hoặc khả năng tái tạo.

## 16. Ví dụ mô hình dữ liệu Java cho một test result

Một mô hình đơn giản có thể biểu diễn kết quả kiểm chứng:

~~~java
import java.time.Instant;
import java.util.List;

enum EvidenceStatus {
    DECLARED,
    OBSERVED,
    TESTED_PASS,
    TESTED_FAIL,
    NOT_TESTED,
    INCONCLUSIVE,
    EXPIRED
}

record TestEvidence(
        String testId,
        EvidenceStatus status,
        Instant testedAt,
        String applicationBuild,
        String environmentId,
        String artifactId,
        List<String> limitations) {
    TestEvidence {
        limitations = List.copyOf(limitations);
    }
}
~~~

Record trên yêu cầu Java 16 trở lên; List.copyOf có từ Java 10. Với Java 8 hoặc Java 9, có thể dùng class bất biến và sao chép danh sách trong constructor. Với Java 10 hoặc Java 11, có thể giữ record thay bằng class nhưng vẫn dùng List.copyOf. Trước khi serialize, cần validate rằng testId, build, environment và artifactId không rỗng; status phải là giá trị được hỗ trợ; limitations phải được lưu đầy đủ.

Không để trường status=TESTED_PASS tự xuất hiện chỉ vì test process trả exit code 0. Pipeline phải xác nhận test đã chạy đúng môi trường, artifact đã được tạo, assertions cần thiết đã thực thi và kết quả không bị đánh dấu skipped.

## 17. Quy trình tạo evidence record

Một quy trình có thể thực hiện theo thứ tự:

1. Xác định claim cần chứng minh, ví dụ atomic replace, process recovery hoặc backup restore.
2. Chốt scope: build, root/volume, filesystem, provider, OS và JDK.
3. Thu thập cấu hình khai báo và metadata quan sát được.
4. Chọn test tương ứng với claim và mức lỗi cần kiểm tra.
5. Chạy test trong môi trường có định danh rõ ràng.
6. Thu thập log, kết quả assertion, artifact và checksum.
7. Ghi hạn chế, điều kiện không được kiểm thử và các giả định.
8. Gán trạng thái cho từng claim, không gán một kết quả chung cho toàn hệ thống.
9. Lưu evidence record bất biến và cập nhật manifest.
10. Đặt điều kiện revalidate khi cấu hình hoặc hạ tầng thay đổi.

Nếu test không thể chạy vì môi trường không hỗ trợ, ghi NOT_TESTED hoặc INCONCLUSIVE. Không chuyển thành PASS chỉ vì API không ném exception.

## 18. Những sai lầm thường gặp

- **Chỉ lưu cấu hình mà không lưu test result:** biết ứng dụng định làm gì nhưng không biết hành vi đã được kiểm chứng.
- **Chỉ lưu PASS mà không lưu môi trường:** kết quả không thể áp dụng chắc chắn cho production.
- **Coi FileStore.type là mount configuration:** FileStore không cung cấp đầy đủ mount options hay thiết bị vật lý.
- **Coi force(true) là chứng minh mất điện không mất dữ liệu:** API call không thay thế power-loss test trên thiết bị đại diện.
- **Coi atomic move là durability:** atomic namespace update và persistence sau crash là hai thuộc tính khác nhau.
- **Dùng process kill để kết luận power-loss recovery:** page cache của OS vẫn có thể còn nguyên sau khi tiến trình chết.
- **Coi backup job thành công là restore đã được kiểm chứng:** phải khôi phục và kiểm tra dữ liệu thật.
- **Không lưu artifact hoặc build ID:** không thể truy vết chính xác test đã chạy.
- **Sửa evidence cũ bằng kết quả mới:** mất lịch sử và không biết claim đã thay đổi khi nào.
- **Không đặt hạn kiểm chứng lại:** bằng chứng cũ tiếp tục được dùng sau khi JDK, filesystem hoặc thiết bị đã đổi.
- **Lưu credential trong evidence:** tạo thêm một bản sao bí mật khó kiểm soát.

## 19. Kiểm thử và rà soát hồ sơ bằng chứng

Định kỳ rà soát:

- Mọi claim đang hiển thị PASS có evidence ID hợp lệ.
- Artifact có thể đọc được và checksum khớp.
- Build ID, JDK, OS, filesystem và volume đúng với môi trường đang chạy.
- Test không bị skipped hoặc chạy trên một filesystem tạm khác.
- Kết quả process crash, host crash và power loss được phân biệt.
- Restore test đã kiểm tra nội dung và thao tác nghiệp vụ.
- Những claim chưa test vẫn hiển thị NOT_TESTED.
- Bằng chứng hết hạn được đánh dấu EXPIRED.
- Manifest hiện hành không tham chiếu tới generation chưa hoàn tất.
- Không có credential hoặc dữ liệu nhạy cảm trong record và log.

Nên kiểm tra cả đường phục hồi của chính evidence catalog: giả lập manifest hỏng, artifact thiếu, checksum sai và lần ghi evidence bị gián đoạn. Nếu không thể đọc hồ sơ, công cụ vận hành phải báo UNKNOWN hoặc INCONCLUSIVE, không tự suy ra PASS.

## 20. Ví dụ báo cáo độ bền có giới hạn

Một báo cáo tốt nên nêu rõ cả điều đã biết và điều chưa biết:

~~~text
Environment: storage-prod-a
Application build: build-8f31c2
JDK: 21.x
OS/filesystem: collected from deployment inventory
Java provider: file

Claim: Atomic replace
Result: TESTED_PASS
Scope: same-directory move on the recorded FileStore
Evidence: atomic-move-2026-17
Limit: does not establish power-loss durability

Claim: Process crash recovery
Result: TESTED_PASS
Scope: injected process termination at recorded write stages
Evidence: crash-recovery-2026-09
Limit: does not simulate host power loss

Claim: Power-loss durability
Result: NOT_TESTED
Reason: no controlled power-cut test on representative hardware

Claim: Backup restore
Result: TESTED_PASS
Scope: restore drill on isolated target, checksums and application read test
Evidence: restore-drill-2026-04
~~~

Đây là mẫu trình bày, không phải kết quả đã thực hiện. Báo cáo nêu rõ phạm vi và giới hạn giúp người vận hành quyết định có cần test bổ sung hay không, thay vì tạo cảm giác an toàn từ một nhãn PASS chung.

## Kết luận

Muốn chứng minh mức bảo đảm độ bền, hãy lưu bằng chứng liên kết giữa cấu hình khai báo, môi trường quan sát được, phép thử, artifact và giới hạn của kết luận. Ghi rõ JDK, provider, FileStore, filesystem/mount, thiết bị và giao thức ghi; phân biệt atomicity, force, process recovery, power-loss recovery và restore. Mỗi claim phải có trạng thái riêng, phạm vi áp dụng và điều kiện kiểm chứng lại. Hồ sơ bằng chứng cũng cần version, checksum, quyền truy cập và backup độc lập để bản thân nó có thể được tin cậy và phục hồi.
