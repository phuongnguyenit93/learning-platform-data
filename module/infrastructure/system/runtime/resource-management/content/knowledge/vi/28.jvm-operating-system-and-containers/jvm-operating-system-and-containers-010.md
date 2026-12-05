# Quản lý ephemeral storage, volume và dung lượng tệp chẩn đoán

Ứng dụng Java trong container không chỉ tiêu thụ heap và CPU. Nó còn ghi file tạm, log, heap dump, GC log, JFR recording, thread dump, cache trên đĩa và dữ liệu trong các volume được mount. Những dữ liệu này có thể làm đầy writable layer của container hoặc ephemeral storage của node, khiến Pod bị eviction, thao tác ghi thất bại hoặc ứng dụng không thể tạo thêm file chẩn đoán đúng lúc xảy ra sự cố.

Quản lý ephemeral storage cần xác định file được ghi ở đâu, ai sở hữu, sống bao lâu, giới hạn dung lượng nào áp dụng và khi nào phải xóa hoặc chuyển sang nơi lưu trữ lâu dài. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là quản lý vòng đời file và volume cùng với thread, heap, socket, connection pool và buffer để dung lượng đĩa không trở thành một nguồn nghẽn hoặc lỗi dây chuyền.

## 1. Ephemeral storage là gì?

Ephemeral storage là dung lượng lưu trữ tạm thời gắn với vòng đời của container, Pod hoặc node. Dữ liệu có thể tồn tại trong lúc workload chạy nhưng không được đảm bảo tồn tại sau khi container/Pod bị thay thế hoặc node bị mất.

Trong môi trường container, các nguồn phổ biến gồm:

- Writable layer của container image.
- File log do container runtime thu thập.
- Volume dạng emptyDir dùng đĩa node.
- Thư mục tạm như /tmp.
- File cache, spool, upload tạm và file trung gian.
- Heap dump, GC log, JFR và các artifact chẩn đoán khác.

Ephemeral không có nghĩa là file tự xóa ngay khi request kết thúc. Ứng dụng vẫn phải quản lý lifecycle, retention và cleanup.

## 2. Phân biệt writable layer, emptyDir, tmpfs và persistent volume

Các loại storage có vòng đời và cách tính tài nguyên khác nhau:

| Loại | Vị trí/đặc điểm | Vòng đời điển hình |
|---|---|---|
| Container writable layer | Lớp ghi của container image | Mất khi container được tạo lại |
| emptyDir trên disk | Thư mục volume tạm trên node | Tồn tại theo Pod, bị xóa khi Pod rời node |
| emptyDir medium Memory | tmpfs dùng RAM | Tồn tại theo Pod, tiêu thụ memory |
| PersistentVolume (PV/PVC) | Storage được provision hoặc gắn từ backend | Có thể tồn tại qua lần tạo lại Pod tùy reclaim policy |
| HostPath | Đường dẫn trực tiếp trên node | Theo lifecycle và quản trị của node |

Không coi các loại này thay thế nhau. File tạm có thể dùng emptyDir; dữ liệu cần tồn tại qua Pod replacement nên dùng persistent storage hoặc object storage theo contract.

## 3. Writable layer không phải nơi lưu dữ liệu lâu dài

Container image thường được xây từ các layer chỉ đọc. Runtime thêm một writable layer cho các thay đổi trong container.

Ghi nhiều file vào writable layer có thể:

- Tăng dung lượng local storage của node.
- Tạo I/O và copy-on-write overhead.
- Làm container vượt ephemeral-storage limit.
- Làm dữ liệu mất khi container được thay thế.
- Khiến việc điều tra khó hơn nếu artifact biến mất sau restart.

Ứng dụng nên ghi dữ liệu tạm vào thư mục hoặc volume được thiết kế rõ ràng, thay vì ghi tùy tiện vào working directory. Dữ liệu cần giữ lại nên được chuyển tới PV hoặc object storage có retention policy.

## 4. Vòng đời của emptyDir

emptyDir được tạo khi Pod được gán tới node và có thể được mount vào một hoặc nhiều container trong cùng Pod.

Các đặc điểm quan trọng:

- File vẫn tồn tại khi một container trong Pod restart, miễn Pod còn trên node.
- File bị xóa khi Pod bị loại khỏi node.
- Các container mount cùng emptyDir có thể chia sẻ file theo quyền filesystem.
- emptyDir trên disk dùng local ephemeral storage.
- emptyDir medium Memory dùng tmpfs và tiêu thụ memory.

emptyDir phù hợp cho file trung gian, scratch data hoặc artifact chỉ cần tồn tại trong vòng đời Pod. Không dùng nó làm nơi lưu dữ liệu cần sống qua việc Pod bị reschedule.

## 5. tmpfs và emptyDir medium Memory

Khi cấu hình emptyDir với medium Memory, Kubernetes tạo filesystem trong bộ nhớ (tmpfs) cho volume đó. File ghi vào đây tiêu thụ memory thay vì local disk.

Điều này hữu ích khi cần scratch file có độ trễ thấp hoặc muốn tránh ghi xuống disk, nhưng có các rủi ro:

- Dữ liệu cạnh tranh với heap, direct memory và native memory.
- Có thể làm container vượt memory limit.
- Tạo memory pressure và kích hoạt OOM kill.
- Dữ liệu vẫn có vòng đời ephemeral theo Pod.

Khi dùng tmpfs, cần đặt sizeLimit và tính dung lượng file vào memory budget. Không coi tmpfs là dung lượng miễn phí ngoài heap.

## 6. PersistentVolume khác ephemeral storage

PersistentVolume có thể được cung cấp bởi network storage, block storage hoặc hệ thống lưu trữ khác. Dữ liệu có thể tồn tại qua Pod replacement tùy loại volume, reclaim policy và cách claim được quản lý.

PV phù hợp cho dữ liệu ứng dụng cần tồn tại lâu hơn Pod, nhưng không tự động giải quyết mọi vấn đề:

- Backend vẫn có capacity và quota.
- IOPS, throughput và latency có thể giới hạn.
- Nhiều Pod có thể không được phép mount read-write cùng lúc tùy access mode.
- PVC có thể đầy dù node ephemeral storage còn trống.
- Cleanup và retention vẫn là trách nhiệm của ứng dụng hoặc hệ thống vận hành.

Không lưu heap dump hoặc log vô thời hạn trên PV chỉ vì nó persistent. Artifact chẩn đoán cần retention và chuyển lưu trữ riêng.

## 7. Kubernetes ephemeral-storage request và limit

Kubernetes cho phép khai báo ephemeral-storage request và limit trong resources của từng container. Kubelet cũng theo dõi tổng usage của Pod, gồm các phần storage được tính cho những container và volume trong Pod.

- Request giúp scheduler tính nhu cầu local ephemeral storage khi đặt Pod.
- Limit xác định ngưỡng usage mà kubelet có thể dùng để quyết định eviction.
- Node cũng có allocatable ephemeral storage và eviction thresholds.
- Tổng usage có thể gồm writable layer, container logs và disk-backed emptyDir theo cách kubelet đo lường.

Ephemeral-storage limit thường được thực thi qua cơ chế giám sát và eviction của kubelet, không giống một filesystem quota cứng luôn chặn chính xác từng write. Thời điểm phát hiện và eviction phụ thuộc node filesystem layout, kubelet configuration và cách đo usage.

Ví dụ cấu hình minh họa:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-worker
spec:
  containers:
    - name: app
      image: example/runtime-app:1.0
      resources:
        requests:
          ephemeral-storage: "2Gi"
        limits:
          ephemeral-storage: "5Gi"
      volumeMounts:
        - name: scratch
          mountPath: /work
        - name: diagnostics
          mountPath: /diagnostics
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "2Gi"
    - name: diagnostics
      emptyDir:
        sizeLimit: "1Gi"
~~~

Đây là ví dụ minh họa, không phải sizing mặc định. Phải tính cả writable layer, logs, scratch files và diagnostics; tổng giới hạn từng volume không thay thế Pod/container ephemeral-storage limit.

## 8. Đặt request, limit và sizeLimit có chủ đích

Ba cấu hình có vai trò khác nhau:

| Cấu hình | Ý nghĩa |
|---|---|
| ephemeral-storage request | Mức nhu cầu dùng cho scheduling |
| ephemeral-storage limit | Ngưỡng usage có thể dẫn đến Pod/container bị eviction |
| emptyDir.sizeLimit | Giới hạn dung lượng của volume emptyDir đó |

Nếu request quá thấp, scheduler có thể đặt quá nhiều Pod lên node so với nhu cầu storage thực tế. Nếu limit quá cao, một Pod có thể chiếm nhiều local storage và làm node chịu disk pressure. Nếu sizeLimit quá nhỏ, thao tác ghi scratch hoặc diagnostic file có thể thất bại sớm.

Chọn các giá trị từ đo đạc tải thật, burst, artifact lớn nhất và retention period; không sao chép cùng một con số cho mọi workload.

## 9. Disk-backed emptyDir được tính vào ephemeral storage

emptyDir mặc định thường dùng disk-backed storage. Dữ liệu trong volume này là một phần của local ephemeral storage mà kubelet có thể theo dõi.

Nếu application ghi file tạm vào emptyDir mà không dọn, usage tăng theo thời gian dù heap và CPU bình thường. Một Pod có thể bị eviction vì ephemeral storage trước khi memory limit bị chạm.

Cần theo dõi riêng từng volume nếu có thể, đặc biệt các thư mục scratch, upload staging và diagnostics. Tổng usage mới là con số quyết định limit, nhưng breakdown giúp tìm owner gây tăng dung lượng.

## 10. Container log cũng tiêu thụ local storage

stdout/stderr thường được container runtime ghi thành log file trên node. Vì vậy, log quá nhiều có thể làm cạn ephemeral storage dù application không tự tạo file log trong container.

Các nguồn tăng log thường gặp:

- Debug log bật lâu trong production.
- Stack trace lặp lại trong retry loop.
- Access log ghi toàn bộ request.
- Payload hoặc body lớn bị log.
- Health check hoặc polling tạo log quá dày.
- Nhiều replica cùng ghi log trong một sự cố.

Dùng log level phù hợp, sampling, rate limit cho lỗi lặp và log rotation/retention ở nền tảng. Không giả định log stdout không tiêu thụ disk.

## 11. java.io.tmpdir và thư mục tạm của JVM

Java thường dùng system property java.io.tmpdir để xác định thư mục tạm mặc định cho một số API. Giá trị thực tế có thể được cấu hình bằng system property hoặc môi trường/container image.

Kiểm tra từ chính process:

~~~java
String tempDir = System.getProperty("java.io.tmpdir");
logger.info("java.io.tmpdir={}", tempDir);
~~~

Đừng giả định thư mục luôn là /tmp hoặc nằm trên disk-backed storage. Trong container, /tmp có thể thuộc writable layer, emptyDir hoặc tmpfs tùy image và mount.

Nên cấu hình đường dẫn tạm rõ ràng theo workload và mount volume có quota phù hợp.

## 12. Tạo và xóa temp file đúng lifecycle

Files.createTempFile() tạo file tạm duy nhất, nhưng file không tự bị xóa chỉ vì stream hoặc channel được đóng.

~~~java
Path temp = Files.createTempFile(
        Path.of(System.getProperty("java.io.tmpdir")),
        "runtime-",
        ".tmp"
);

try {
    Files.write(temp, payload);
    process(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

Ví dụ cần bảo đảm payload có kích thước được giới hạn và process() không giữ file sau khi return. Nếu cần chuyển file sang owner khác, hãy chuyển ownership rõ ràng thay vì xóa trong finally.

Dùng try-with-resources cho stream/channel và finally cho file deletion. Close handle và delete file là hai thao tác khác nhau.

## 13. DeleteOnExit không thay thế cleanup chủ động

File.deleteOnExit() đăng ký file để xóa khi JVM kết thúc bình thường. Nó không giải quyết cleanup kịp thời trong một process sống lâu.

Các hạn chế:

- File vẫn chiếm disk trong toàn bộ thời gian JVM chạy.
- Registry nội bộ giữ tên file đã đăng ký và có thể tăng theo số file.
- Không bảo đảm cleanup khi process bị kill -9, node crash hoặc container bị dừng đột ngột.
- Không phù hợp cho hàng triệu temp file được tạo trong workload dài hạn.

Dùng deleteIfExists() hoặc cleanup coordinator theo lifecycle. Có thể có startup janitor để xóa file cũ trong thư mục riêng sau khi xác minh owner và tuổi file.

## 14. Dùng thư mục riêng cho từng loại file

Không đặt tất cả file vào một thư mục chung rồi xóa theo wildcard rộng. Tách thư mục theo chức năng giúp đặt quota, retention và quyền truy cập:

- /work: file trung gian của request hoặc batch.
- /cache: cache có thể tái tạo.
- /diagnostics: heap dump, JFR, thread dump và GC log.
- /uploads: file đang nhận hoặc chờ xử lý.
- /logs: chỉ khi ứng dụng tự quản lý file log.

Mỗi thư mục cần owner, cleanup policy, maximum size, maximum age và metric riêng. Tránh để một cleanup job xóa nhầm artifact đang được một task khác sử dụng.

## 15. Ghi file an toàn và atomic

Nếu ghi file cần được consumer khác đọc, tránh để consumer nhìn thấy file đang ghi dở. Một pattern phổ biến là ghi vào temp file trong cùng filesystem rồi atomic move sang tên cuối khi hoàn tất.

~~~java
Path directory = Path.of("/work");
Path temp = Files.createTempFile(directory, "result-", ".part");
Path target = directory.resolve("result.bin");

boolean published = false;
try {
    Files.write(temp, resultBytes);
    Files.move(
            temp,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
    );
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
~~~

ATOMIC_MOVE chỉ được hỗ trợ khi filesystem/provider đáp ứng contract; move qua filesystem khác có thể thất bại hoặc không atomic. Tạo temp file trong cùng directory/filesystem với target nếu cần atomic rename.

Nếu file phải sống qua crash hoặc power loss, cần cân nhắc flush/fsync và durability semantics của filesystem/storage backend; atomic rename đơn lẻ không đồng nghĩa dữ liệu đã bền vững trên thiết bị.

## 16. Cleanup file sau lỗi và cancellation

Một request có thể bị timeout trong lúc đang ghi file. Cleanup cần biết task đã dừng ghi hay chưa.

Quy trình an toàn:

1. Task tạo temp file và giữ ownership.
2. Task ghi dữ liệu.
3. Nếu thành công, publish file và chuyển ownership cho consumer.
4. Nếu lỗi/cancel trước publish, task đóng stream/channel rồi xóa temp file.
5. Nếu cancellation tới trong khi I/O còn chạy, chờ owner dừng truy cập trước khi xóa.
6. Nếu process bị kill, startup janitor hoặc platform cleanup xử lý orphan file theo policy.

Không xóa file từ timeout callback trong khi worker vẫn đang ghi. Trên một số hệ điều hành, xóa file đang mở có semantics khác nhau; trên Linux, directory entry có thể biến mất trong khi file vẫn chiếm disk cho đến khi handle cuối đóng.

## 17. Heap dump có thể rất lớn

Heap dump ghi lại object graph trong heap và có thể gần bằng lượng heap đang sử dụng hoặc lớn hơn/nhỏ hơn tùy format, compression và nội dung. Kích thước thực tế không thể suy ra chính xác chỉ từ Xmx.

Một heap dump có thể:

- Tiêu thụ nhiều disk.
- Tạo I/O lớn và làm tăng latency.
- Làm đầy diagnostics volume hoặc ephemeral storage.
- Chứa dữ liệu nhạy cảm như token, email, payload hoặc credential.
- Không hoàn tất nếu process/node hết dung lượng hoặc bị kill.

Chỉ tạo heap dump khi có disk budget, path writable, quyền truy cập hạn chế và kế hoạch chuyển/lưu trữ an toàn.

## 18. Bật heap dump khi OutOfMemoryError

HotSpot hỗ trợ các flags thường dùng:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
~~~

Đường dẫn cần tồn tại hoặc có thể được JVM tạo theo contract của version, mount phải writable và volume phải có đủ dung lượng. Kiểm tra trước trong image production thay vì đợi OOM mới phát hiện path không hợp lệ.

Heap dump có thể không được tạo nếu filesystem đầy, process bị kill trước khi dump hoàn tất hoặc lỗi xảy ra ở trạng thái JVM không thể xử lý. Đây không phải cơ chế bảo đảm artifact luôn tồn tại.

## 19. Dùng volume riêng cho diagnostics

Không để heap dump cạnh file tạm thông thường nếu chúng có retention khác nhau. Có thể mount một diagnostics volume riêng với sizeLimit hoặc quota độc lập trong giới hạn Pod.

Thiết kế cần xác định:

- Dung lượng tối đa cho một dump.
- Số dump được phép giữ.
- Có cho phép dump đồng thời không.
- Ai có quyền đọc artifact.
- Thời gian giữ và cách xóa.
- Cách chuyển artifact ra object storage hoặc hệ thống phân tích.
- Hành vi khi volume đầy.

Một volume riêng giúp quan sát và quản lý retention dễ hơn, nhưng nếu đó là disk-backed emptyDir thì vẫn tiêu thụ local ephemeral storage của node.

## 20. GC log cần rotation và retention

GC log có thể tăng liên tục nếu không bật rotation. Với JDK 9 trở lên, unified logging có thể cấu hình file count và maximum size:

~~~text
-Xlog:gc*:file=/diagnostics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Ví dụ giữ khoảng năm file xoay vòng, mỗi file tối đa khoảng 20 MB theo cơ chế logging của JVM. Cú pháp và chi tiết hỗ trợ cần xác minh theo JDK version.

Với JDK 8, logging flags khác nhau theo update/vendor; không sao chép nguyên cú pháp unified logging của JDK 9+ sang mọi JDK 8.

Rotation giới hạn file log do JVM quản lý. Nếu log collector hoặc sidecar sao chép file ra nơi khác, retention của bản sao cần được quản lý riêng.

## 21. JFR recording cũng cần giới hạn dung lượng

Java Flight Recorder có thể ghi recording ra file để phân tích CPU, allocation, lock contention và runtime events. Recording dài hoặc nhiều event có thể tạo artifact lớn.

Ví dụ cấu hình recording có giới hạn:

~~~text
-XX:StartFlightRecording=filename=/diagnostics/runtime.jfr,maxsize=256m,maxage=1h,dumponexit=true
~~~

Các option và khả năng ghi liên tục phụ thuộc JDK/JFR version. Kiểm tra bằng jcmd JFR.help hoặc tài liệu đúng runtime.

Đặt maxsize/maxage phù hợp, tránh ghi payload nhạy cảm và xác định cách export recording trước khi Pod bị xóa. Recording lưu trong emptyDir có thể biến mất cùng Pod.

## 22. Thread dump và diagnostic snapshot

Thread dump thường nhỏ hơn heap dump nhưng có thể được tạo lặp lại trong một incident. Nhiều snapshot có timestamp khác nhau có thể tích lũy nếu không cleanup.

Các công cụ như jcmd Thread.print hoặc jstack có thể tạo thread dump. Cần ghi file vào diagnostics path có giới hạn và không ghi một file mới mỗi vài giây vô thời hạn.

Thread dump có thể chứa tên thread, stack trace, tên class, SQL hoặc thông tin endpoint. Xem nó như artifact nội bộ cần access control và retention.

## 23. Diagnostic dump phải có admission control

Hai request cùng lúc yêu cầu heap dump có thể tạo I/O và disk usage rất lớn. Một cách bảo vệ là chỉ cho phép một diagnostic capture nặng chạy tại một thời điểm, đồng thời kiểm tra free space trước khi bắt đầu.

Có thể dùng Semaphore hoặc diagnostic coordinator để giới hạn:

- Số heap dump đồng thời.
- Tổng bytes đang ghi.
- Số JFR recording.
- Số thread dump giữ lại.
- Số lần capture trong một cửa sổ thời gian.

Nếu hết diagnostics capacity, từ chối hoặc defer capture và ghi nhận lý do. Không để diagnostic endpoint có thể bị gọi tự do bởi mọi user hoặc tenant.

## 24. Disk full và inode exhaustion là hai vấn đề khác nhau

Filesystem có thể hết block data hoặc hết inode:

- Hết block: không còn dung lượng byte để ghi file.
- Hết inode: không thể tạo thêm file dù vẫn còn byte trống.

Một workload tạo hàng triệu file nhỏ có thể hết inode trước khi đầy dung lượng. Một heap dump lớn có thể làm hết block dù số file rất ít.

Trên Linux, kiểm tra:

~~~text
df -h
df -i
du -xhd1 /path
~~~

df -h cho biết dung lượng block; df -i cho biết inode. du giúp tìm thư mục chiếm nhiều dung lượng nhưng cần chạy trên filesystem phù hợp và có thể tốn I/O.

## 25. File đã xóa nhưng vẫn chiếm disk

Trên Unix-like systems, unlink file xóa directory entry nhưng dung lượng file có thể vẫn được giữ cho đến khi process đóng file descriptor cuối cùng.

Điều này thường xảy ra khi log rotation xóa/rename file nhưng process vẫn ghi vào handle cũ. du có thể không còn thấy file, trong khi df vẫn báo filesystem đầy.

Có thể dùng công cụ như lsof để tìm file đã unlink nhưng còn mở, nếu quyền và công cụ có sẵn. Cách xử lý thường là yêu cầu process reopen log hoặc restart theo runbook; không xóa handle từ bên ngoài.

## 26. Dung lượng file descriptor khác dung lượng disk

File descriptor là handle process dùng để truy cập file, socket, pipe và một số resource khác. Disk capacity là số block/inode của filesystem.

Một process có thể còn nhiều disk nhưng hết file descriptor; ngược lại, process có ít file descriptor nhưng filesystem đầy.

Theo dõi riêng:

- Open file descriptors và giới hạn ulimit.
- Số socket và connection.
- Disk bytes/inodes.
- Số file trong thư mục temp/log.
- Số handle đang giữ file đã unlink.

Không dùng disk free metric để kết luận process còn khả năng mở file hoặc socket.

## 27. Dọn file cũ bằng policy có giới hạn

Một janitor có thể xóa file tạm quá tuổi trong thư mục chuyên dụng. Policy nên dựa trên:

- Prefix/namespace do ứng dụng sở hữu.
- Tuổi tối đa.
- Trạng thái task/lease.
- Owner process hoặc job ID.
- Maximum bytes và file count.
- Exclusion cho file đang được consumer sử dụng.

Không xóa file chỉ dựa trên tên hoặc wildcard rộng trong thư mục dùng chung. Dùng lock/lease marker hoặc atomic rename vào thư mục quarantine trước khi xóa nếu có race với consumer.

Janitor phải có giới hạn tốc độ để cleanup không tạo I/O spike và không cạnh tranh với workload chính.

## 28. Startup cleanup và orphan files

Nếu process bị kill hoặc node restart, finally block có thể không chạy. Temp file và artifact chưa publish có thể còn lại nếu volume sống lâu hơn container, chẳng hạn emptyDir trong Pod khi một container restart.

Một startup cleanup có thể xóa file orphan nếu:

- Directory chỉ dành riêng cho ứng dụng hoặc workload.
- File có naming convention và metadata nhận diện owner.
- File vượt age threshold.
- Không có active task/lease sở hữu file.
- Cleanup không đụng file diagnostic cần giữ.

Không xóa toàn bộ diagnostics directory khi container restart nếu cần giữ heap dump từ lần chạy trước trong cùng Pod. Tách scratch và diagnostic retention path.

## 29. Copy artifact có thể tạm thời nhân đôi dung lượng

Khi chuyển heap dump từ local volume sang object storage, cách copy thông thường có thể giữ cả bản nguồn và bản đích trong một khoảng thời gian. Nếu copy qua thư mục staging khác filesystem, có thể cần thêm dung lượng cho bản trung gian.

Cần tính peak disk usage:

- Artifact gốc.
- Bản staging hoặc compressed copy.
- File đang ghi dở.
- GC log và JFR đang hoạt động.
- Application logs và temp files.
- Safety reserve.

Chỉ xóa bản gốc sau khi upload đã hoàn tất, checksum/size được xác minh và retention policy cho phép. Nếu upload thất bại, giữ artifact trong giới hạn retry và dung lượng đã cấp.

## 30. Sizing diagnostics storage

Có thể ước lượng dung lượng tối thiểu:

~~~text
diagnostics budget
    >= max concurrent heap dumps
       x estimated maximum dump size
       + retained JFR files
       + rotated GC logs
       + thread dumps
       + staging/temporary copies
       + safety reserve
~~~

Heap dump size nên dựa trên thử nghiệm với heap occupancy và format thực tế. Nếu không thể ước lượng đáng tin cậy, dùng volume có quota đủ lớn và chỉ cho phép một dump tại một thời điểm, đồng thời có headroom cho application logs/temp.

Không dùng toàn bộ ephemeral-storage limit làm diagnostics budget. Phải dành phần cho writable layer, logs và scratch data.

## 31. Quyền truy cập và bảo vệ dữ liệu chẩn đoán

Heap dump, JFR và thread dump có thể chứa thông tin nhạy cảm. Volume diagnostics cần:

- Chỉ cho service account hoặc operator được cấp quyền truy cập.
- Quyền filesystem tối thiểu.
- Không mount read-write cho container không cần thiết.
- Mã hóa khi lưu hoặc truyền nếu policy yêu cầu.
- Retention và xóa an toàn theo chính sách.
- Audit việc tạo, tải xuống và xóa artifact.
- Tránh upload công khai hoặc ghi vào bucket không kiểm soát.

Chạy container non-root khi có thể. Cấu hình runAsUser, runAsGroup và fsGroup phù hợp với volume driver; không dùng chmod 777 làm cách sửa quyền mặc định.

## 32. Read-only root filesystem và writable mount

Một số workload bật readOnlyRootFilesystem để giảm bề mặt ghi. Khi đó, ứng dụng không thể ghi tùy ý vào root filesystem.

Cần mount writable volume rõ ràng cho các đường dẫn cần ghi:

- Temp directory.
- Application scratch.
- Diagnostics.
- File log nếu không dùng stdout/stderr.
- Cache nếu cache được phép ghi ra disk.

Ví dụ security context có thể bật read-only root filesystem và mount emptyDir vào /tmp hoặc /diagnostics. Mỗi mount cần sizeLimit và quyền owner phù hợp.

Không tắt read-only root filesystem chỉ để sửa lỗi ghi file nếu có thể cấu hình mount đúng.

## 33. Theo dõi ephemeral storage trong Kubernetes

Khi Pod bị disk pressure hoặc eviction, kiểm tra trạng thái Pod, Events và node conditions.

Các thông tin hữu ích:

- Pod status/reason có thể cho biết Evicted và ephemeral-storage usage.
- Node condition DiskPressure.
- Container writable layer usage.
- Container log size.
- emptyDir usage.
- Node filesystem available bytes và inodes.
- Kubelet eviction events và threshold configuration.

Lệnh chẩn đoán minh họa:

~~~text
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Cần quyền Kubernetes API phù hợp. Output phụ thuộc cluster version và runtime. Đừng chỉ xem Pod log; eviction có thể xảy ra trước khi ứng dụng kịp ghi log cuối cùng.

## 34. Metrics cần theo dõi

Một dashboard storage nên có:

| Metric | Ý nghĩa |
|---|---|
| container_fs_usage_bytes | Dung lượng filesystem container đang dùng |
| container_fs_limit_bytes | Giới hạn filesystem được báo cáo |
| pod_ephemeral_storage_usage_bytes | Ephemeral storage usage theo Pod |
| node_filesystem_avail_bytes | Block còn trống trên filesystem node |
| node_filesystem_files_free | Inode còn trống |
| emptydir_volume_usage_bytes | Usage của emptyDir nếu có exporter |
| temp_files_count | Số temp file do ứng dụng quản lý |
| temp_files_bytes | Tổng byte temp file |
| diagnostic_artifact_bytes | Dung lượng artifact chẩn đoán |
| diagnostic_capture_total | Số lần capture theo loại |
| diagnostic_capture_failures_total | Lỗi tạo dump/recording |
| diagnostic_upload_pending_bytes | Dung lượng artifact chờ upload |
| cleanup_deleted_bytes_total | Tổng byte đã cleanup |
| cleanup_failures_total | Lỗi cleanup |
| log_bytes_written_total | Log bytes được ghi |

Tên metric tùy exporter và instrumentation. Phân biệt bytes, file count và inode. Dùng label cardinality thấp như volume, artifact type và workload class; không dùng file path đầy đủ hoặc tenant ID tùy ý làm label.

## 35. Cảnh báo trước khi storage đầy

Alert không nên chỉ bắn khi filesystem đã 100%. Cần ngưỡng theo cả phần trăm và dung lượng tuyệt đối, cùng tốc độ tăng.

Ví dụ tín hiệu:

- Free bytes dưới reserve trong nhiều chu kỳ.
- Free inode thấp.
- Ephemeral storage tăng nhanh hơn cleanup rate.
- Diagnostics pending vượt quota.
- Heap dump/JFR capture thất bại vì I/O.
- Pod bị eviction hoặc node DiskPressure.
- Log rotation không chạy hoặc file log tăng liên tục.
- File đã unlink còn mở khiến df và du lệch nhau.

Đặt ngưỡng dựa trên tốc độ ghi và thời gian cần để operator phản ứng. Nếu file tăng 1 GiB mỗi phút, cảnh báo ở 95% có thể đã quá muộn.

## 36. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghi file tạm vào writable layer không kiểm soát | Container local storage tăng | Dùng volume scratch có sizeLimit |
| Coi emptyDir Memory là disk | Memory limit bị vượt | Tính vào memory budget |
| Coi emptyDir là persistent | Mất dữ liệu khi Pod bị xóa | Dùng PV/object storage |
| Không giới hạn diagnostics | Heap dump/JFR làm đầy node | Dedicated volume, quota và retention |
| Chỉ bật HeapDumpOnOutOfMemoryError | Dump thất bại khi path/volume đầy | Kiểm tra path, capacity và permissions |
| GC log không rotation | Log tăng vô hạn | filecount/filesize hoặc log platform |
| Dùng deleteOnExit cho temp file | File tồn tại suốt lifetime JVM | Explicit cleanup |
| Chỉ đóng stream mà không xóa file | Temp file tích lũy | Delete theo owner lifecycle |
| Cleanup wildcard thư mục chung | Xóa nhầm artifact đang dùng | Directory riêng và ownership marker |
| Không kiểm tra inode | Không tạo được file dù disk còn | Theo dõi df -i |
| Dùng du để kết luận toàn bộ disk usage | Bỏ sót deleted-open files | So sánh df, du và lsof |
| Copy dump không tính staging | Peak storage vượt limit | Tính cả source, copy và reserve |
| Ghi diagnostics world-readable | Lộ dữ liệu nhạy cảm | Quyền tối thiểu và access control |
| Không có storage request/limit | Pod chiếm node disk ngoài dự kiến | Khai báo và kiểm thử ephemeral-storage budget |

## 37. Quy trình thiết kế storage lifecycle cho JVM container

1. **Lập bản đồ đường dẫn:** xác định java.io.tmpdir, working directory, logs, cache, scratch và diagnostics.
2. **Phân loại dữ liệu:** ephemeral, persistent, reconstructable hay diagnostic evidence.
3. **Chọn volume:** writable layer, disk-backed emptyDir, tmpfs, PV hoặc object storage.
4. **Đặt quota:** request/limit, emptyDir sizeLimit, file count và byte budget.
5. **Định nghĩa owner:** component tạo file chịu trách nhiệm close handle và delete/chuyển giao.
6. **Đặt retention:** age, maximum count, maximum bytes và startup janitor.
7. **Giới hạn diagnostics:** số dump đồng thời, max JFR/GC log và upload queue.
8. **Bảo vệ dữ liệu:** quyền filesystem, non-root, encryption và audit.
9. **Quan sát:** bytes, inode, file count, cleanup rate, DiskPressure và eviction.
10. **Kiểm thử sự cố:** disk full, inode full, process kill, upload failure, Pod replacement và diagnostics capture.

## 38. Checklist review

- [ ] Đã phân biệt writable layer, emptyDir disk, tmpfs và persistent volume.
- [ ] Đã xác định java.io.tmpdir và mọi đường dẫn file runtime.
- [ ] File tạm có owner và cleanup path rõ.
- [ ] Đã phân biệt close stream với delete file.
- [ ] Không dựa vào deleteOnExit cho cleanup dài hạn.
- [ ] Temp file được tạo trong thư mục riêng và giới hạn kích thước.
- [ ] Cancellation không xóa file khi worker vẫn đang ghi.
- [ ] emptyDir có sizeLimit phù hợp.
- [ ] tmpfs được tính vào memory budget.
- [ ] Pod/container có ephemeral-storage request và limit.
- [ ] Container logs có rotation và retention.
- [ ] Heap dump path tồn tại, writable và có đủ dung lượng.
- [ ] GC log có rotation.
- [ ] JFR có maxsize/maxage.
- [ ] Diagnostic capture có concurrency cap và access control.
- [ ] Upload/staging tính cả dung lượng peak.
- [ ] Cleanup không xóa artifact đang được sử dụng.
- [ ] Theo dõi cả disk bytes và inode.
- [ ] Có quy trình điều tra deleted-open files và DiskPressure.
- [ ] Đã kiểm thử disk full, inode full, process kill và Pod replacement.

Ephemeral storage là một phần của ngân sách runtime giống heap, thread và connection. Hãy đặt từng loại file vào volume có lifecycle phù hợp, giới hạn dung lượng và thời gian giữ, cleanup theo ownership, đồng thời dành quota riêng cho diagnostics. Heap dump, GC log và JFR chỉ hữu ích khi chúng có thể được ghi an toàn trong sự cố; vì vậy cần kiểm tra trước đường dẫn, quyền, dung lượng, rotation, upload và retention thay vì chờ đến lúc node hết disk mới xử lý.

