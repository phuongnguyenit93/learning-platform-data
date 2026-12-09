# Phân biệt mô phỏng lỗi tiến trình và kiểm chứng mất nguồn thực tế

Một bài kiểm thử ghi file có thể vượt qua khi tiến trình bị kill nhưng vẫn thất bại nếu máy mất điện đúng lúc thiết bị đang ghi. Hai tình huống này thường được gọi chung là “crash test”, nhưng chúng kiểm tra các tầng lỗi khác nhau.

Khi một process chết đột ngột, hệ điều hành thường vẫn chạy. Kernel còn giữ page cache, filesystem journal và hàng đợi I/O; dữ liệu mà ứng dụng chưa ghi xuống thiết bị vẫn có thể được flush sau khi process đã kết thúc. Khi mất nguồn, cả kernel, RAM, controller và cache volatile của thiết bị có thể mất trạng thái chưa được commit. Một file đã được write hoặc thậm chí đã đóng có thể chưa bền vững qua lần khởi động lại.

Với module DATA_PERSISTENCE_FILE_PERSISTENCE, cần kiểm chứng các cam kết ghi nguyên tử, FileChannel.force, rename, manifest, WAL, checksum và khôi phục sự cố theo đúng fault model. Mô phỏng process crash rất hữu ích và có thể chạy thường xuyên trong CI. Kiểm chứng mất nguồn thực tế cần môi trường phần cứng được kiểm soát, có thể phá hủy dữ liệu thử nghiệm và phải được thiết kế riêng.

Bài học giúp phân biệt các loại lỗi, xây dựng crash-point test, hiểu giới hạn của force() và atomic rename, thiết kế oracle để xác minh trạng thái sau phục hồi, và tổ chức power-loss testing an toàn trên thiết bị thật.

## 1. Các tầng lỗi không tương đương

Một hệ thống lưu trữ có nhiều tầng: ứng dụng, runtime/JVM, kernel, filesystem, driver, controller, thiết bị lưu trữ và nguồn điện. Mỗi kiểu lỗi làm mất một tập trạng thái khác nhau.

| Fault model | Điều gì dừng hoặc mất trạng thái? | Điều gì thường vẫn còn? |
|---|---|---|
| Exception trong ứng dụng | Một thao tác hoặc luồng xử lý thất bại | JVM, kernel, page cache và thiết bị vẫn chạy |
| Process crash/kill | Một process và các thread của nó kết thúc | Kernel, filesystem, cache và process khác vẫn chạy |
| JVM crash | Runtime/JVM dừng bất thường | Kernel và các I/O đã gửi vẫn có thể tiếp tục |
| OS kernel panic/reboot cưỡng bức | Kernel dừng, RAM mất khi reboot | Dữ liệu đã thực sự xuống thiết bị có thể còn |
| VM hard reset/power-off | Guest OS và trạng thái RAM của VM mất; backend phụ thuộc hypervisor/storage | Host cache hoặc storage backend có thể vẫn còn |
| Mất điện vật lý | CPU, RAM, controller và cache không có nguồn | Chỉ dữ liệu đã được thiết bị bảo vệ/ghi bền vững mới được kỳ vọng còn |
| Thiết bị hỏng hoặc mất volume | Một phần hoặc toàn bộ media không truy cập được | Replica/backup độc lập có thể còn |

Một test chỉ chứng minh hành vi trong fault model mà nó thực sự tạo ra. kill -9 process không chứng minh filesystem chịu được power loss. Tắt một VM bằng lệnh shutdown bình thường cũng không chứng minh dữ liệu sống sót qua mất nguồn vì guest có thời gian flush và hypervisor có thể giữ cache.

### Process crash

Process crash có thể xảy ra khi:

- JVM nhận SIGKILL hoặc bị hệ điều hành kết thúc.
- Container bị kill.
- Runtime.halt() được gọi.
- Native code làm process abort.
- Máy chạy ứng dụng vẫn hoạt động nhưng process bị terminate.

Kernel không bị kill cùng process. Các trang dirty trong page cache có thể tiếp tục được ghi xuống thiết bị. File descriptor của process được kernel đóng, nhưng việc đóng descriptor không đồng nghĩa mọi dữ liệu đã bền vững.

### OS crash và power loss

Kernel panic hoặc hard reset làm mất trạng thái RAM của OS. Power loss còn có thể làm mất cache volatile trong ổ đĩa, RAID controller, USB bridge hoặc hypervisor host. Kết quả phụ thuộc vào toàn bộ stack, không chỉ Java code.

Vì vậy, khi nói “đã kiểm thử crash”, báo cáo cần ghi rõ loại crash, cách tạo lỗi, storage stack, cấu hình cache và oracle dùng để đánh giá.

## 2. Phân biệt write, close, force và atomic rename

Một trong những nguyên nhân gây nhầm lẫn là nhiều thao tác trông giống như “ghi xong” nhưng có mức bảo đảm khác nhau.

### 2.1. write không đồng nghĩa durable

OutputStream.write, FileChannel.write hoặc Files.write có thể chỉ đưa byte vào buffer của ứng dụng hoặc kernel. Khi lời gọi trả về, dữ liệu đã được chấp nhận ở một tầng nào đó, nhưng chưa chắc đã được ghi tới media bền vững.

flush() trên stream thường đẩy buffer của wrapper xuống stream bên dưới; nó không tự động đồng nghĩa với fsync thiết bị.

### 2.2. close không phải cam kết durability phổ quát

Đóng stream/channel là bước giải phóng tài nguyên và có thể khiến implementation flush buffer của nó. Nhưng không nên dùng close() làm bằng chứng rằng dữ liệu sống sót qua mất điện.

Nếu protocol yêu cầu durability, phải dùng API phù hợp như FileChannel.force(true) hoặc cơ chế platform-specific tương đương, rồi kiểm thử trên filesystem và thiết bị mục tiêu.

### 2.3. FileChannel.force

FileChannel.force(false) yêu cầu ghi các thay đổi nội dung file ra storage theo hợp đồng API. force(true) yêu cầu ghi cả nội dung và metadata file liên quan. Phạm vi metadata nào được bảo đảm có thể phụ thuộc provider và nền tảng.

Hợp đồng của FileChannel nêu rõ bảo đảm ghi xuống thiết bị lưu trữ áp dụng cho file trên local storage device; với file trên thiết bị không local, Java không đưa ra cùng bảo đảm. Với NFS, SMB hoặc cloud-mounted filesystem, phải đọc semantics của provider và kiểm chứng riêng trên backend thực tế.

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

Đoạn code yêu cầu force file sau khi ghi. Nó chưa chứng minh rằng directory entry mới, rename, catalog hoặc các file liên quan cũng đã durable. Một transaction nhiều file cần xác định thứ tự force cho từng file và metadata thư mục.

Ví dụ dùng TRUNCATE_EXISTING để làm ngắn code; trong protocol replace thực tế, hãy ghi vào một temp file mới được tạo bằng CREATE_NEW, rồi force và publish temp file. Không mở file active bằng TRUNCATE_EXISTING trước khi có generation thay thế hợp lệ.

### 2.4. Atomic rename và durability là hai thuộc tính khác nhau

Atomic rename thường bảo đảm observer nhìn thấy tên cũ hoặc tên mới thay vì một trạng thái tên bị cập nhật nửa chừng, trong phạm vi semantics của filesystem/provider. Nó không tự bảo đảm nội dung file đã được flush trước rename, cũng không tự bảo đảm rename sẽ còn sau power loss.

Một protocol publish thường cần:

1. Tạo file tạm trong cùng filesystem với destination.
2. Ghi đầy đủ nội dung.
3. Force file tạm.
4. Đổi tên file tạm sang tên đích bằng atomic move nếu được hỗ trợ.
5. Force parent directory nếu nền tảng cung cấp cách thực hiện phù hợp.
6. Chỉ sau đó mới xác nhận commit theo protocol.

StandardCopyOption.ATOMIC_MOVE có thể ném AtomicMoveNotSupportedException; Java NIO không thể hứa atomic move trên mọi filesystem/provider. Không âm thầm coi một move thường là tương đương atomic.

### 2.5. Directory metadata cần được xét riêng

Khi tạo, rename hoặc xóa file, filesystem phải thay đổi directory entry. Force file dữ liệu không nhất thiết force directory entry. Trên một số hệ POSIX, ứng dụng native có thể mở directory và gọi fsync trên directory descriptor. Java NIO không cung cấp một API portable bảo đảm directory fsync hoạt động giống nhau trên mọi OS/provider; mở directory bằng FileChannel có thể không được hỗ trợ hoặc có semantics khác.

Nếu protocol phụ thuộc directory durability, phải xác định implementation theo nền tảng (ví dụ JNI/JNA hoặc một native helper đã được kiểm soát), rồi kiểm thử đúng filesystem mục tiêu. Không tuyên bố directory entry durable chỉ vì file data đã force.

## 3. Write ordering và các điểm có thể crash

Để kiểm tra crash consistency, trước tiên phải viết ra protocol và xác định mọi điểm process có thể chết.

Ví dụ thay thế một snapshot:

~~~text
1. create temp
2. write temp bytes
3. force temp
4. rename temp -> snapshot.current
5. force parent directory
6. update catalog/manifest
7. force catalog
8. acknowledge commit
~~~

Mỗi bước tạo ra một trạng thái có thể quan sát sau khi restart. Cần xác định trạng thái nào được phép và trạng thái nào là corruption.

| Điểm crash | Trạng thái có thể thấy sau restart | Điều cần kiểm chứng |
|---|---|---|
| Trước create temp | Chỉ còn snapshot cũ | Dữ liệu cũ vẫn đọc được |
| Sau create temp | Có temp rỗng hoặc chưa hoàn chỉnh | Không được coi temp là committed |
| Giữa write temp | Temp có prefix dữ liệu | Recovery bỏ qua hoặc dọn temp |
| Sau write, trước force | Kernel có thể còn dirty pages | Không được tuyên bố commit |
| Sau force temp | Nội dung temp đã được yêu cầu durable | Temp có thể phục hồi hoặc được publish |
| Sau rename, trước directory force | Tên mới có thể chưa bền qua power loss | Recovery chấp nhận old/new theo protocol |
| Sau directory force | Namespace change đã được yêu cầu durable | Tên mới cần trỏ tới file hoàn chỉnh |
| Giữa cập nhật catalog | Catalog có thể cũ hoặc mới | Reconcile generation ID |
| Sau catalog force, trước response | Commit có thể thành công dù caller chưa nhận response | Retry phải idempotent |

Crash-point test phải có oracle cho từng điểm. Nếu không biết state hợp lệ nào được phép xuất hiện, test chỉ đang quan sát file mà chưa kiểm chứng consistency.

## 4. Xác định invariant trước khi viết crash test

Invariant là điều kiện phải đúng sau khi recovery hoàn tất, bất kể crash xảy ra ở điểm nào trong protocol.

Ví dụ với snapshot có generation ID và checksum:

- Snapshot active luôn trỏ tới một generation có manifest hợp lệ.
- Checksum nội dung phải khớp manifest đã commit.
- Catalog không được trỏ tới file tạm hoặc generation chưa verify.
- Recovery không được kết hợp manifest của generation mới với data của generation cũ.
- Nếu commit chưa được xác nhận theo protocol, trạng thái sau restart phải là old generation hoặc new generation hợp lệ, không phải hỗn hợp.
- Mọi operation ID đã commit phải cho kết quả idempotent khi retry.
- Temp file không được hiển thị như backup active.
- Không được xóa generation cũ trước khi generation mới và catalog đã commit theo durability protocol.

Với append-only log:

- Mọi record đã được xác nhận commit phải còn nguyên vẹn sau recovery.
- Tail chưa hoàn chỉnh có thể được truncate hoặc bỏ qua theo framing protocol.
- Không chấp nhận record có length, sequence hoặc checksum sai.
- Sequence không được lặp hoặc nhảy theo cách vi phạm protocol.
- Replay cùng một log nhiều lần phải cho cùng trạng thái logic.

Với quota ledger:

- Used bytes/files không được vượt quota.
- Reservation chưa commit phải được release hoặc reconcile sau crash.
- Không được có file đã publish nhưng hoàn toàn mất dấu khỏi catalog.
- Nếu file đã publish mà ledger chưa cập nhật, reconciliation phải phát hiện và sửa trạng thái theo manifest/operation ID.

Hãy viết invariant thành assertion có thể tự động kiểm tra. Không dùng tiêu chí mơ hồ như “file có vẻ ổn” hoặc “ứng dụng khởi động được”.

## 5. Mô phỏng process crash có kiểm soát

Process crash test có thể tự động hóa trong CI vì chỉ cần kết thúc process con. Mục tiêu là xác minh ứng dụng không phụ thuộc vào shutdown hook, finally block hoặc cleanup chạy khi đóng bình thường.

### 5.1. Đặt failpoint tại ranh giới protocol

Tạo một điểm tiêm lỗi trong test build hoặc qua interface được inject:

~~~java
@FunctionalInterface
interface CrashInjector {
    void after(String step);
}

final class NoCrash implements CrashInjector {
    @Override
    public void after(String step) {
        // Không làm gì trong luồng chạy bình thường.
    }
}

final class HaltAtStep implements CrashInjector {
    private final String target;

    HaltAtStep(String target) {
        this.target = target;
    }

    @Override
    public void after(String step) {
        if (target.equals(step)) {
            Runtime.getRuntime().halt(91);
        }
    }
}
~~~

Gọi failpoint sau từng bước quan trọng:

~~~java
writeTemporaryFile(temp, payload);
crashInjector.after("after-write");

forceFile(temp);
crashInjector.after("after-force");

atomicPublish(temp, destination);
crashInjector.after("after-rename");

forceParentDirectoryIfSupported(destination.getParent());
crashInjector.after("after-directory-force");

writeAndForceCatalog(manifest);
crashInjector.after("after-catalog-force");
~~~

Tên step là một phần của test contract. Mỗi failpoint phải nằm sau thao tác đã hoàn thành, không nằm trong vòng lặp ghi nếu mục tiêu là kiểm tra ranh giới sau write. Muốn kiểm tra partial write, thêm failpoint sau một số chunk xác định và ghi rõ byte count.

Runtime.halt kết thúc JVM ngay và bỏ qua shutdown hook. Tuy nhiên, kernel vẫn chạy và có thể tiếp tục flush dữ liệu. Đây là process-crash simulation, không phải power-loss simulation.

### 5.2. Chạy writer trong process con

Parent test khởi chạy một JVM riêng với failpoint được chọn:

~~~java
import java.io.IOException;
import java.time.Duration;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static int runCrashChild(
        String javaExecutable,
        String classPath,
        String failPoint,
        Path testRoot,
        Duration timeout) throws Exception {

    Process process = new ProcessBuilder(
        javaExecutable,
        "-Dcrash.point=" + failPoint,
        "-cp",
        classPath,
        "example.CrashWriterMain",
        testRoot.toString()
    ).redirectErrorStream(true)
     .redirectOutput(testRoot.resolve("child.log").toFile())
     .start();

    boolean exited = process.waitFor(
        timeout.toMillis(),
        TimeUnit.MILLISECONDS
    );

    if (!exited) {
        process.destroyForcibly();
        process.waitFor(5, TimeUnit.SECONDS);
        throw new IOException("Crash child không kết thúc đúng hạn");
    }

    return process.exitValue();
}
~~~

Trong child main, đọc property crash.point, nhận test root từ argument, tạo CrashInjector tương ứng và chạy đúng protocol thật trên thư mục test riêng. Parent xác minh exit code 91 cho failpoint được yêu cầu; exit code khác cần được báo là test harness lỗi hoặc child thất bại vì nguyên nhân khác.

Không chạy test này trên thư mục dữ liệu người dùng. Mỗi test phải tạo một root tạm mới, generation ID riêng và cleanup sau khi oracle đã thu thập đủ bằng chứng.

### 5.3. Ma trận process-crash test

Chạy child crash sau mỗi ranh giới:

- Sau tạo temp.
- Sau chunk đầu tiên và giữa các chunk.
- Sau khi ghi đủ nội dung nhưng trước force.
- Sau force file.
- Sau atomic rename.
- Sau directory force nếu implementation hỗ trợ.
- Sau ghi manifest/catalog.
- Sau force catalog.
- Sau commit nhưng trước khi gửi response.
- Trong recovery hoặc cleanup để kiểm tra idempotency.

Sau mỗi lần kill, parent khởi chạy recovery như một process mới, không reuse object hoặc cache của JVM trước. Kiểm tra invariant trên filesystem sau khi recovery hoàn tất.

### 5.4. Test shutdown hook riêng với crash test

Một process kết thúc bình thường có thể chạy shutdown hook và cleanup file tạm. Điều này hữu ích để kiểm tra graceful shutdown, nhưng không đại diện cho process crash.

Nên có hai nhóm test tách biệt:

- Graceful shutdown: close resource, flush, shutdown hook và cleanup được gọi theo thiết kế.
- Abrupt process termination: Runtime.halt hoặc kill process; không giả định cleanup callback sẽ chạy.

Nếu chỉ test graceful shutdown, một protocol sai có thể được cleanup code che giấu.

## 6. Kiểm chứng crash consistency sau restart

Sau khi child process kết thúc, recovery test cần dùng cùng code path mà ứng dụng thật dùng khi khởi động. Không viết một parser test riêng đơn giản hơn recovery implementation.

### 6.1. Quy trình kiểm tra

1. Ghi nhận generation cũ và checksum trước khi bắt đầu operation.
2. Khởi chạy child với operation ID và failpoint.
3. Chờ child kết thúc bất thường.
4. Đảm bảo child process đã exit; không còn writer nào giữ file.
5. Khởi chạy recovery process mới.
6. Chạy journal replay, manifest scan và reconciliation theo startup protocol.
7. Đọc catalog và xác minh mọi pointer.
8. Tính lại checksum từ byte thực tế.
9. So sánh trạng thái với tập kết quả hợp lệ đã định nghĩa.
10. Kiểm tra retry cùng operation ID không tạo bản sao hoặc record trùng.

Không chỉ kiểm tra exit code. Một process có thể exit đúng mã nhưng test chưa tạo đúng điều kiện lỗi, failpoint có thể không được chạm hoặc recovery có thể không chạy.

### 6.2. Oracle cho atomic replacement

Giả sử file snapshot cũ có generation A và file mới có generation B. Sau recovery, kết quả được phép có thể là:

- A còn nguyên và catalog vẫn trỏ tới A.
- B hoàn chỉnh, checksum hợp lệ và catalog trỏ tới B.

Không được phép:

- Catalog trỏ B nhưng data chỉ có prefix.
- Manifest B đi cùng nội dung A.
- Cả A và B đều bị mất khi operation chưa commit.
- Snapshot current là file tạm chưa verify.
- Generation B được coi ACTIVE dù digest sai.

Nếu protocol đã xác nhận commit trước crash, invariant có thể mạnh hơn: recovery bắt buộc phải thấy B. Nếu crash xảy ra trước điểm commit, protocol có thể cho phép A hoặc B tùy durability boundary đã định nghĩa; phải ghi rõ điều này trong specification.

### 6.3. Retry và idempotency

Một trường hợp quan trọng là commit đã bền vững nhưng response chưa tới caller. Caller retry vì nghĩ request thất bại. Dùng operation ID để nhận diện thao tác:

- Nếu operation ID đã commit, trả lại kết quả đã commit.
- Nếu operation đang dở, recovery tiếp tục hoặc rollback theo protocol.
- Nếu operation chưa tồn tại, thực hiện mới.
- Không tạo hai generation cho cùng một logical operation nếu semantics yêu cầu exactly-once effect.

Exactly-once qua network thường được xây dựng bằng idempotency key và durable operation record, không phải bằng giả định request chỉ đến một lần.

## 7. Kiểm chứng WAL và append-only log

WAL và append-only log có nhiều điểm crash riêng: header, payload, checksum, commit marker và checkpoint.

Một record có framing có thể gồm:

~~~text
[length][sequence][type][payload][checksum][commit marker]
~~~

Recovery cần xác định record nào hoàn chỉnh. Chỉ dựa vào EOF không đủ nếu format cho phép record length hoặc payload tùy ý.

### 7.1. Fault point cho WAL

- Sau khi ghi header.
- Giữa payload.
- Sau payload, trước checksum.
- Sau checksum, trước commit marker.
- Sau commit marker, trước force.
- Sau force WAL, trước khi apply data page.
- Sau apply data, trước force data.
- Sau force data, trước checkpoint.
- Giữa cập nhật checkpoint và catalog.

Nếu protocol write-ahead yêu cầu WAL durable trước data page, test phải xác minh data chưa được coi là committed nếu WAL record chưa được force. Recovery phải replay các record committed và bỏ phần tail chưa hoàn chỉnh theo quy tắc framing.

### 7.2. Record tail không hoàn chỉnh

Một tail bị cắt có thể xảy ra do process crash hoặc power loss. Recovery cần:

1. Đọc record header với bounds check.
2. Xác minh length không âm và không vượt giới hạn.
3. Đọc đủ payload, checksum và commit marker.
4. Kiểm tra sequence và checksum.
5. Nếu tail chưa hoàn chỉnh, truncate tới offset cuối cùng của record hợp lệ hoặc lưu lại phần lỗi để quarantine theo policy.
6. Force log sau khi truncate nếu recovery cần bảo đảm trạng thái sửa chữa bền vững.

Không truncate mọi record checksum sai ở giữa log. Corruption ở giữa có thể cho thấy hỏng storage hoặc lỗi phần mềm; dừng và quarantine để tránh âm thầm mất dữ liệu.

### 7.3. Checkpoint và replay

Test crash khi checkpoint mới đang được ghi. Sau restart, recovery phải dùng checkpoint cũ đã commit hoặc checkpoint mới hoàn chỉnh. Không trộn sequence của checkpoint mới với log segment đã bị cleanup theo checkpoint chưa durable.

Nếu checkpoint và log segment nằm ở nhiều file, cần protocol ordering: force log trước, force checkpoint temp, publish checkpoint, force directory/catalog, rồi mới cleanup log cũ sau khi checkpoint đã được xác minh. Crash-point test cần bao phủ từng ranh giới.

## 8. Vì sao process kill không mô phỏng mất nguồn?

Giả sử ứng dụng thực hiện:

~~~text
write(file)
return success
~~~

Ngay sau đó process bị kill. Kernel vẫn còn sống và có thể ghi dirty page xuống disk sau vài giây. Khi test khởi động lại process, dữ liệu thường vẫn có mặt. Test này chỉ cho thấy dữ liệu không phụ thuộc vào memory của process sau khi write đã được kernel chấp nhận.

Trong power loss, RAM của kernel mất cùng nguồn điện. Nếu write chưa được flush tới vùng lưu trữ bền vững, dữ liệu có thể biến mất hoặc chỉ còn một phần. Thiết bị có thể đã báo hoàn tất trong khi dữ liệu vẫn nằm trong volatile write cache nếu firmware hoặc tầng storage không thực hiện flush đúng.

Các tình huống sau không tương đương với power cut vật lý:

- Gọi System.exit hoặc Runtime.halt.
- Gửi SIGKILL tới JVM.
- Kill container nhưng host kernel vẫn chạy.
- Đóng SSH session hoặc terminal.
- Shutdown OS theo quy trình bình thường.
- Reboot VM theo lệnh guest.
- Tắt ứng dụng rồi khởi động lại trên cùng OS.

Hard reset VM có thể giúp kiểm tra guest filesystem recovery và ordering trong virtual disk. Tuy nhiên, host hypervisor, host page cache, storage controller hoặc remote storage backend vẫn có thể tiếp tục ghi dữ liệu sau khi guest đã tắt. Vì vậy, kết quả VM crash test không tự chứng minh physical power-loss durability.

### Các lớp test bổ sung nhau

| Test | Phát hiện tốt | Không chứng minh được |
|---|---|---|
| Exception/failpoint | Cleanup, rollback, partial operation logic | Process state mất hoàn toàn |
| Process kill | Không phụ thuộc shutdown hook; recovery sau process exit | Kernel page cache và device cache bị mất |
| Kernel panic/VM hard reset | Filesystem journal và recovery sau OS memory loss ở guest | Host/device cache vật lý mất điện |
| Physical power cut | Hành vi của toàn bộ stack khi mất nguồn thật | Thiết bị khác, firmware khác hoặc filesystem khác |
| Device/controller fault injection | Một số lỗi flush, write, media và ordering | Tất cả failure mode ngoài phạm vi mô phỏng |

## 9. Kiểm chứng mất nguồn thực tế trên thiết bị

Power-loss validation cần được thực hiện trên môi trường lab riêng. Nó có thể làm hỏng filesystem hoặc xóa toàn bộ dữ liệu trên thiết bị thử nghiệm.

Không chạy power-cut test trên máy làm việc, ổ dữ liệu người dùng, production host, volume dùng chung hoặc thiết bị đang chứa bản backup duy nhất. Dùng thiết bị, máy và dữ liệu disposable; giữ một bản image/seed để khôi phục lab sau mỗi vòng.

### 9.1. Thành phần của một lab test

Một setup có thể gồm:

- Máy thử nghiệm riêng với filesystem, kernel, JDK và storage stack giống môi trường triển khai.
- SSD/HDD hoặc controller đúng loại và firmware mục tiêu.
- Nguồn có thể ngắt bằng programmable PDU hoặc relay được điều khiển từ bên ngoài.
- Máy điều phối độc lập để ghi thời điểm yêu cầu cắt nguồn.
- Kênh quản trị out-of-band để ghi log test; không lưu log duy nhất trên thiết bị sắp bị cắt điện.
- Dataset có generation ID, sequence number, checksum và expected commit record.
- Công cụ clone/image volume trước và sau test.
- Quy trình boot lại, capture trạng thái filesystem và chạy recovery oracle.

Nếu ứng dụng chạy trên RAID, SAN, NVMe-oF, virtual disk hoặc cloud block storage, test cần phản ánh đúng failure domain và cache layer của hệ thống đó. Một ổ NVMe trực tiếp không đại diện cho RAID controller hoặc remote storage.

### 9.2. Ghi lại cấu hình storage stack

Mỗi kết quả test phải gắn với cấu hình có thể tái lập:

- Model, firmware và serial/asset ID của thiết bị.
- Controller/HBA/RAID firmware và trạng thái battery/flash-backed cache.
- Kernel, filesystem, mount options và phiên bản driver.
- JDK/JVM version, application build và file API được dùng.
- Write cache của thiết bị bật/tắt; flush/FUA policy nếu có thể xác minh.
- Hypervisor, virtual disk mode, host cache policy hoặc storage backend.
- UPS, power supply và power-loss protection của thiết bị.
- Filesystem journal mode, barrier settings và cấu hình liên quan.

Nếu thay firmware, controller, mount option, JDK hoặc storage backend, kết quả cũ có thể không còn đại diện. Quản lý các cấu hình này như một phần của compatibility matrix.

### 9.3. Thiết kế dữ liệu kiểm thử

Tạo một workload có thể xác định chính xác dữ liệu nào đã được xác nhận commit:

~~~text
generationId
operationId
sequenceNumber
payloadLength
payload
checksum
commitMarker
~~~

Mỗi operation có ID duy nhất và checksum được tính trên payload cùng metadata cần bảo vệ. Ghi một commit record sau khi protocol hoàn tất; chỉ khi commit record và force boundary đã thành công mới trả success cho caller.

Bên ngoài máy thử nghiệm, ghi lại operation ID nào đã nhận success. Sau khi cấp nguồn lại:

- Mọi operation đã được xác nhận success phải còn đủ và checksum hợp lệ theo durability contract.
- Operation chưa nhận success có thể còn hoặc không, tùy protocol, nhưng không được tạo trạng thái hỗn hợp.
- Sequence và generation không được trùng hoặc vi phạm ordering.
- Catalog/manifest phải trỏ tới một generation hoàn chỉnh.
- Không được có commit marker hợp lệ cho payload bị cắt.
- Recovery phải chạy xong trước khi oracle đánh giá trạng thái cuối.

Log success phải nằm ở máy điều phối độc lập hoặc một kênh ngoài thiết bị thử nghiệm. Nếu chỉ ghi success log trên cùng volume rồi cắt điện, chính bằng chứng test cũng có thể mất.

### 9.4. Cắt nguồn tại nhiều thời điểm

Cần kiểm tra ít nhất:

1. Trong lúc write chunk.
2. Sau write trả về nhưng trước force.
3. Trong lúc force đang chạy.
4. Ngay sau khi force trả về.
5. Sau force file nhưng trước rename.
6. Trong lúc rename/publish.
7. Sau rename nhưng trước directory durability step.
8. Sau directory force nhưng trước catalog commit.
9. Trong lúc catalog/WAL force.
10. Sau commit bền vững nhưng trước khi caller nhận response.

Không chỉ cắt điện đúng một lần ở một vị trí cố định. Lặp lại nhiều lần với delay ngẫu nhiên quanh ranh giới thao tác, nhiều kích thước payload và nhiều trạng thái cache. Khi cần xác minh cắt đúng lúc force đang diễn ra, dùng tín hiệu điều phối độc lập để kích relay; log timestamp từ ứng dụng một mình không chứng minh nguồn đã bị cắt trong khoảng syscall.

### 9.5. Quy trình sau khi cấp nguồn lại

1. Ghi lại boot log và thông báo filesystem recovery.
2. Không tự động chạy cleanup hoặc repair trước khi đã lưu bằng chứng trạng thái ban đầu.
3. Nếu có thể, tạo image/clone volume để giữ nguyên hiện trạng.
4. Mount theo quy trình lab đã phê duyệt; ghi nhận journal replay hoặc lỗi filesystem.
5. Chạy ứng dụng recovery trên bản sao phù hợp.
6. Xác minh manifest, record, sequence, checksum và commit marker.
7. So sánh với success ledger ngoài máy.
8. Ghi nhận file mất, file hỏng, metadata lệch, recovery time và lỗi thiết bị.
9. Restore baseline trước vòng test kế tiếp.

Nếu filesystem cần repair, giữ image trước khi repair. Công cụ sửa filesystem có thể thay đổi metadata và làm mất bằng chứng cần cho phân tích nguyên nhân.

## 10. Hiểu cache, flush và power-loss protection

Power-loss test thường phát hiện khoảng cách giữa “lệnh ghi đã trả về” và “dữ liệu đã được lưu bền vững”. Cần hiểu những tầng cache có thể tham gia:

~~~text
Java buffer
    |
    v
Kernel page cache
    |
    v
Filesystem journal / block layer
    |
    v
Controller cache
    |
    v
Device volatile write cache
    |
    v
Non-volatile media
~~~

Một force/fsync request cần được truyền qua các tầng liên quan và thiết bị phải thực thi đúng hợp đồng. Nếu một tầng báo flush hoàn tất sai hoặc firmware có bug, ứng dụng không thể sửa bằng cách gọi force thêm nhiều lần.

### 10.1. Write cache và power-loss protection

Thiết bị có thể có volatile write cache để tăng hiệu năng. Nếu mất nguồn trước khi cache được ghi xuống NAND/platter, dữ liệu có thể mất. Một số SSD enterprise có power-loss protection (PLP) để dùng năng lượng dự phòng hoàn tất các thao tác đang chờ; không phải mọi thiết bị đều có khả năng này.

RAID controller cũng có thể cache write. Battery-backed hoặc flash-backed cache có thể bảo vệ dữ liệu qua mất điện, nhưng phải kiểm tra tình trạng pin, firmware, chế độ write-back và cảnh báo degraded. Không suy ra có PLP chỉ từ tên model hoặc thông số marketing.

### 10.2. Flush, barrier và FUA

Filesystem/block layer có thể dùng flush hoặc Force Unit Access (FUA) để yêu cầu ordering/durability. Hành vi cuối cùng phụ thuộc driver, controller và thiết bị. Tắt write cache hoặc bật barrier có thể thay đổi hiệu năng đáng kể; chỉ thay đổi cấu hình sau khi hiểu semantics và kiểm thử.

Không dùng benchmark thông lượng để suy ra durability. Một thiết bị ghi rất nhanh có thể đang xác nhận dữ liệu từ volatile cache. Cần xác minh cấu hình và chạy power-cut test phù hợp.

### 10.3. Force nhiều lần không tự tạo transaction

Gọi force sau mỗi chunk có thể tăng chi phí nhưng không biến một chuỗi nhiều file thành transaction nguyên tử. Cần write ordering và commit protocol:

- Force WAL/record intent trước khi áp dụng data nếu dùng write-ahead logging.
- Force data file trước khi công bố pointer/catalog.
- Force metadata directory theo cơ chế nền tảng khi protocol cần.
- Chỉ xóa old generation sau khi new generation và catalog đã đạt durability boundary.
- Recovery phải phân biệt committed với uncommitted operation.

## 11. OS crash, VM hard reset và fault injection

Physical power cut không phải lựa chọn duy nhất ngoài process kill. Có thể dùng kernel panic, VM hard reset hoặc công cụ fault injection để kiểm tra thêm các tầng.

### 11.1. Kernel panic và hard reset

Một kernel panic hoặc reset cưỡng bức làm mất trạng thái RAM của guest OS, do đó kiểm tra được filesystem journal recovery và thứ tự ghi ở guest. Cần lưu ý:

- Lệnh reboot/shutdown thông thường có thể flush dữ liệu trước khi dừng.
- Hard reset VM thường bỏ qua guest shutdown, nhưng host vẫn hoạt động.
- Hypervisor có thể giữ cache hoặc ghi virtual disk sau khi guest reset.
- Snapshot/revert VM có thể khôi phục trạng thái disk theo cơ chế riêng, không giống ổ vật lý.
- Nếu backend là network storage, cache phía server vẫn có thể tồn tại.

Ghi rõ test dùng hard reset, power-off VM hay snapshot revert. Không gộp các thao tác này vào một nhãn “power failure”.

### 11.2. Fault injection ở tầng I/O

Một số công cụ hoặc filesystem test harness có thể mô phỏng:

- I/O error khi đọc hoặc ghi.
- Write bị short hoặc trả lỗi.
- Flush thất bại.
- I/O timeout hoặc latency kéo dài.
- Block bị corrupt hoặc đọc dữ liệu sai.
- Thiết bị biến mất trong khi file đang mở.
- Filesystem trả ENOSPC hoặc quota exceeded.

Các test này hữu ích để xác minh error handling, retry, rollback và quarantine. Tuy nhiên, lỗi I/O trả về không nhất thiết mô phỏng việc thiết bị đã xác nhận flush rồi mất nguồn và làm mất dữ liệu. Phải phân biệt “I/O báo lỗi” với “I/O báo thành công nhưng volatile cache bị mất”.

### 11.3. Kiểm thử nhiều cấu hình

Một kết quả tốt trên ext4 không chứng minh cùng protocol có durability tương đương trên NTFS, APFS, XFS, ZFS, NFS hoặc cloud block storage. Tạo compatibility matrix theo hệ điều hành, filesystem, mount options, provider và thiết bị mục tiêu.

Nếu ứng dụng hỗ trợ nhiều nền tảng, đánh dấu rõ:
- Các guarantee được Java API cung cấp.
- Các guarantee phụ thuộc filesystem/provider.
- Các bước native cần thiết cho directory durability.
- Các môi trường đã được kiểm thử process crash.
- Các môi trường đã được kiểm thử OS crash hoặc physical power loss.

## 12. Ma trận kiểm thử theo fault model

Mỗi test case cần ghi loại lỗi, điểm lỗi, trạng thái trước test, oracle, kết quả kỳ vọng và cấu hình môi trường.

| Fault model | Cách tạo | Phạm vi xác minh | Tần suất phù hợp |
|---|---|---|---|
| Exception injection | Ném exception sau từng bước | Cleanup, rollback, error path | Mỗi build |
| Process halt | Runtime.halt ở failpoint | Recovery sau process exit, không chạy shutdown hook | Mỗi build/CI |
| External process kill | Parent terminate child | Process supervision và restart | CI hoặc nightly |
| Kernel panic/VM reset | Reset guest không graceful | Filesystem journal và guest recovery | Nightly/lab |
| I/O fault injection | Mô phỏng write/flush error, timeout | Error propagation, retry và quarantine | Nightly/lab |
| Physical power cut | Relay/PDU cắt nguồn thiết bị thật | Durability của toàn storage stack | Lab theo release/hardware change |
| Device failure | Rút/disable thiết bị hoặc volume theo lab protocol | Replica, backup và recovery ngoài thiết bị | Lab định kỳ |

Không chạy toàn bộ physical power-cut matrix cho mọi commit. Process-crash test có thể chạy thường xuyên; power-loss test cần thời gian, phần cứng và quy trình khôi phục lab. Tuy vậy, phải chạy lại sau thay đổi quan trọng ở filesystem, kernel, driver, controller, firmware, mount option hoặc durability protocol.

### Coverage theo thao tác

| Thao tác | Exception | Process kill | OS/power loss |
|---|---:|---:|---:|
| Ghi file mới | Có | Có | Có |
| Replace bằng temp + rename | Có | Có | Có |
| Force file | Có | Có | Có |
| Force directory | Có | Có | Có |
| Append WAL và commit marker | Có | Có | Có |
| Checkpoint và cleanup log cũ | Có | Có | Có |
| Update manifest/catalog | Có | Có | Có |
| Quota reservation và publish | Có | Có | Có |
| Backup generation publish | Có | Có | Có |
| Delete generation nhiều bước | Có | Có | Có |

Một thao tác có thể cần nhiều failpoint. Ví dụ replace file cần kiểm tra sau write, force, rename, directory force và catalog update.

## 13. Xây dựng oracle và báo cáo kết quả

Oracle là bộ quy tắc quyết định dữ liệu sau recovery có hợp lệ hay không. Nó phải độc lập với code path đã ghi dữ liệu càng nhiều càng tốt.

### 13.1. Dữ liệu có thể xác minh

Một fixture test có thể chứa:

- Magic/version.
- Operation ID và generation ID.
- Sequence number tăng đơn điệu.
- Payload length.
- Payload có pattern dễ nhận diện.
- Checksum hoặc digest.
- Commit marker và commit sequence.

Không chỉ kiểm tra file tồn tại. Đọc lại toàn bộ payload, xác minh length, checksum, generation ID, sequence và manifest. Nếu format có checksum theo chunk, kiểm tra từng chunk để xác định vùng hỏng.

### 13.2. Phân loại kết quả

Mỗi operation sau crash nên được phân loại:

| Kết quả | Ý nghĩa |
|---|---|
| Committed and valid | Operation đã được xác nhận và dữ liệu còn nguyên |
| Not committed and absent | Operation chưa commit và không còn dữ liệu active |
| Not committed but recoverable temp | Temp còn nhưng recovery biết chưa commit |
| Committed but missing/corrupt | Vi phạm durability contract |
| Mixed generation | Manifest/catalog/data thuộc các generation khác nhau |
| Unknown | Oracle không đủ dữ liệu để quyết định; test phải fail hoặc điều tra |

Không tự động coi mọi operation chưa nhận response là thất bại. Commit có thể đã durable trước khi process/network chết. Idempotency record và operation ID giúp xác định kết quả thực.

### 13.3. Lưu bằng chứng ngoài thiết bị thử nghiệm

Báo cáo mỗi lần chạy nên lưu:

- Test run ID và random seed.
- Fault model và failpoint.
- Operation IDs đã nhận success.
- Thời điểm gọi write/force/rename và tín hiệu cắt nguồn.
- Thiết bị, firmware, filesystem, kernel, JDK và mount options.
- Boot/recovery logs.
- Oracle result và checksum mismatch nếu có.
- Thời gian phục hồi và thao tác repair.
- Image hoặc snapshot bằng chứng nếu test phát hiện lỗi.

Bằng chứng phải được lưu ở máy điều phối hoặc storage độc lập. Nếu log và expected result cùng nằm trên thiết bị bị cắt nguồn, test có thể mất cả dữ liệu lẫn bằng chứng.

### 13.4. Tiêu chí pass/fail

Test chỉ PASS nếu:

- Mọi operation đã được xác nhận commit đều thỏa durability contract.
- Mọi operation chưa commit được xử lý theo trạng thái cho phép.
- Không có mixed generation hoặc record được xác nhận nhưng sai checksum.
- Recovery hoàn tất trong thời gian mục tiêu đã định.
- Retry không tạo duplicate effect.
- Không có file tạm bị công bố như dữ liệu active.
- Mọi lỗi ngoài dự kiến được ghi nhận, không bị bỏ qua.

Một lần chạy không phát hiện lỗi không chứng minh xác suất lỗi bằng 0. Ghi số lần thử, loại thiết bị, vị trí cắt nguồn và phạm vi test để người đọc hiểu giới hạn của kết luận.

## 14. Ví dụ tổ chức process-crash test trong CI

Một test có thể chạy nhiều lần với cùng protocol nhưng failpoint khác nhau. Mỗi lần dùng root tạm riêng để kết quả không phụ thuộc lần chạy trước.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

static void verifyEveryCrashPoint(
        String javaExecutable,
        String classPath,
        Path testRoot,
        List<String> failPoints) throws Exception {

    for (String failPoint : failPoints) {
        Path runRoot = Files.createTempDirectory(
            testRoot,
            "crash-" + failPoint + "-"
        );

        boolean passed = false;
        try {
            seedOldGeneration(runRoot);

            int exitCode = runCrashChild(
                javaExecutable,
                classPath,
                failPoint,
                runRoot,
                Duration.ofSeconds(30)
            );

            if (exitCode != 91) {
                throw new AssertionError(
                    "Child không dừng tại failpoint "
                    + failPoint + "; exitCode=" + exitCode
                );
            }

            runRecoveryInFreshProcess(javaExecutable, classPath, runRoot);
            assertStoreInvariants(runRoot);
            assertRetryIsIdempotent(runRoot);
            passed = true;
        } finally {
            // Giữ lại run thất bại để điều tra; chỉ cleanup run đã PASS.
            if (passed) {
                deleteTestTree(runRoot);
            }
        }
    }
}

static void seedOldGeneration(Path root) throws Exception {
    // Tạo generation A hợp lệ và catalog trỏ tới A.
}

static void runRecoveryInFreshProcess(
        String javaExecutable,
        String classPath,
        Path root) throws Exception {
    // Chạy recovery main trong JVM mới với root được truyền rõ ràng.
}

static void assertStoreInvariants(Path root) throws Exception {
    // Xác minh manifest, catalog, generation, checksum và operation state.
}

static void assertRetryIsIdempotent(Path root) throws Exception {
    // Retry cùng operation ID; xác minh không tạo duplicate generation/record.
}

static void deleteTestTree(Path root) throws Exception {
    // Dùng cleanup visitor không follow symbolic link.
}
~~~

Đây là skeleton mô tả cấu trúc test; các hàm seed, recovery, assertion và cleanup cần gọi đúng implementation của ứng dụng. Không tạo một recovery giả chỉ để test pass.

Trong runCrashChild, truyền runRoot vào child arguments để writer thao tác đúng thư mục của test. Có thể redirect stdout/stderr vào file log ở testRoot hoặc drain output song song. Không để child ghi lượng log lớn vào pipe mà parent không đọc, vì pipe đầy có thể làm child treo trước khi chạm failpoint.

### 14.1. Chạy toàn bộ failpoint

Ví dụ danh sách:

~~~java
List<String> failPoints = List.of(
    "after-create-temp",
    "after-first-chunk",
    "after-write",
    "after-force",
    "after-rename",
    "after-directory-force",
    "after-catalog-force",
    "after-commit-before-response"
);
~~~

Tên failpoint phải khớp với các hook được đặt trong writer. Nếu failpoint không được gọi, child có thể kết thúc bình thường với exit code 0; test phải coi đó là lỗi cấu hình test, không phải pass.

### 14.2. Chạy external kill

Để test process supervisor hoặc container runtime, có thể để parent đợi child báo một marker qua pipe/socket rồi terminate child từ bên ngoài. Marker chỉ chứng minh child đã tới một điểm trong code; nó không chứng minh data đã durable. Test phải ghi riêng marker “đã tới failpoint” và marker “đã nhận response success” nếu cần so sánh.

Trên Windows, Process.destroyForcibly và trên Unix, SIGKILL có semantics của process termination; cả hai đều không tắt kernel. Không dùng kết quả của test này để kết luận power-loss durability.

## 15. Thiết kế physical power-cut campaign

Power-loss testing nên là một campaign có kế hoạch, không phải một thao tác cắt điện tùy hứng.

### 15.1. Chuẩn bị trước khi chạy

- Xác nhận thiết bị và toàn bộ dữ liệu trên đó có thể bị xóa.
- Dùng một máy thử nghiệm riêng, không có mount hoặc share tới production.
- Ghi baseline image và checksum.
- Xác minh relay/PDU có thể điều khiển độc lập và có nút dừng khẩn cấp.
- Xác minh nguồn đã thực sự ngắt tại thiết bị cần thử; một UPS hoặc battery backup có thể khiến thiết bị vẫn có điện.
- Kiểm tra cách bật lại nguồn và khôi phục filesystem trước khi bắt đầu.
- Ghi rõ người vận hành, test window, thiết bị, firmware và runbook.
- Không thực hiện nếu chưa có cách khôi phục lab hoặc chưa xác định blast radius.

### 15.2. Chọn cửa sổ cắt nguồn

Kết hợp hai phương pháp:

- **Deterministic cut:** ứng dụng phát tín hiệu qua kênh out-of-band khi đến một failpoint đã chọn; controller cắt nguồn ngay sau tín hiệu.
- **Randomized cut:** controller chọn delay ngẫu nhiên trong một khoảng quanh workload để tăng khả năng cắt giữa các thao tác không có hook.

Deterministic cut giúp tái lập lỗi; randomized cut giúp khám phá interleaving chưa dự đoán. Ghi lại delay, thời điểm trigger và thời điểm nguồn thực sự mất. Không suy ra thứ tự chỉ từ timestamp trên máy bị cắt điện vì đồng hồ và log có thể mất hoặc bị lệch.

### 15.3. Số lần lặp và thay đổi biến

Thay đổi có kiểm soát từng yếu tố:

- Payload nhỏ, vừa và lớn.
- Một file, nhiều file và nhiều generation.
- Write cache bật/tắt theo cấu hình được hỗ trợ.
- Thiết bị PLP và non-PLP nếu cần so sánh.
- Filesystem/mount option được hỗ trợ.
- Crash khi đang ghi, force, rename và cập nhật catalog.
- Một writer và nhiều writer theo protocol concurrency.

Không thay đổi nhiều yếu tố cùng lúc nếu mục tiêu là tìm nguyên nhân. Sau khi tìm được lỗi, cố định seed và điều kiện để tái lập trước khi sửa.

### 15.4. Phân tích dữ liệu sau test

Nếu có mismatch:

1. Giữ nguyên image của volume bị lỗi.
2. Giữ external success ledger và relay log.
3. Xác định operation cuối cùng đã nhận success.
4. Xác định failpoint và trạng thái force/rename/catalog.
5. Phân biệt data loss, torn write, metadata loss, ordering violation và filesystem corruption.
6. Kiểm tra log kernel/controller/device.
7. Tái lập trên cùng firmware và cấu hình.
8. Thử nghiệm sửa protocol hoặc thay đổi storage stack.
9. Chạy lại toàn bộ campaign liên quan, không chỉ một seed đã thất bại.

Không xóa bằng chứng bằng cách format lại thiết bị ngay sau một lần thất bại. Clone/image trước, rồi mới restore baseline.

## 16. Lỗi thiết kế thường gặp khi kiểm thử độ bền

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Gọi process kill là power-loss test | Kernel và cache thiết bị vẫn chạy | Ghi rõ fault model; dùng physical cut cho power-loss claim |
| Dùng shutdown bình thường để mô phỏng crash | OS có thời gian flush và unmount | Dùng abrupt termination phù hợp với tầng cần thử |
| Nghĩ close/flush đồng nghĩa durable | Buffer có thể chỉ xuống kernel | Xác định force boundary và kiểm tra trên thiết bị |
| Nghĩ atomic rename đồng nghĩa power-safe | Namespace atomic không tự bảo đảm directory durability | Force data, rename, directory metadata theo protocol |
| Chỉ test sau commit | Bỏ qua partial write và các ranh giới nguy hiểm | Đặt failpoint sau từng bước |
| Không có invariant/oracle | Test chỉ nhìn file tồn tại | Kiểm tra generation, checksum, sequence và catalog |
| Chỉ đọc lại bằng cùng process | Cache/object cũ có thể che lỗi | Restart process mới; với OS crash thì reboot guest/host phù hợp |
| Lưu success log trên volume bị cắt điện | Bằng chứng cũng có thể mất | Ghi ledger ngoài máy thử nghiệm |
| Chỉ test một lần | Không bao phủ timing/interleaving | Lặp nhiều lần, seed và delay có kiểm soát |
| Test trên VM rồi tuyên bố physical durability | Host/backend cache vẫn có thể sống | Giới hạn kết luận hoặc test trên thiết bị thật |
| Chạy power cut trên production | Có thể phá hủy dữ liệu thật | Chỉ dùng lab disposable |
| Chạy fsck/repair trước khi clone | Làm thay đổi bằng chứng | Image volume trước khi sửa |
| Xóa generation cũ ngay sau rename | Catalog/dir entry mới có thể chưa durable | Giữ old generation đến sau commit boundary |
| Không test retry sau response loss | Có thể tạo duplicate operation | Dùng operation ID và idempotency assertion |

## 17. Checklist cho một reliability test report

Một báo cáo đủ để người khác đánh giá cần có:

**Phạm vi**
- Mục tiêu durability và invariant.
- Fault model: exception, process kill, kernel panic, VM reset hay physical power cut.
- Những tầng được bao phủ và những tầng chưa được bao phủ.

**Môi trường**
- OS/kernel, filesystem, mount options.
- JDK/JVM và application build.
- Thiết bị, firmware, controller, cache, PLP.
- Hypervisor hoặc remote storage backend nếu có.
- Test root và cách khôi phục baseline.

**Thực thi**
- Failpoint, random seed và delay.
- Operation ID, generation ID và sequence range.
- Các bước write/force/rename/catalog.
- Cách xác định commit success.
- Số vòng lặp và các biến đã thay đổi.

**Kết quả**
- Recovery result và invariant pass/fail.
- Checksum, sequence, manifest và catalog consistency.
- Operation đã acknowledged nhưng bị mất/hỏng.
- Temp/orphan file và trạng thái reconciliation.
- Filesystem/device error và recovery time.
- Image, kernel log, relay log và external success ledger.

**Kết luận**
- Guarantee đã được kiểm chứng trong fault model nào.
- Cấu hình nào đã được thử.
- Giới hạn chưa được kiểm chứng.
- Regression test cần giữ lại.
- Thay đổi phần mềm hoặc storage stack cần thực hiện.

Không ghi “power-loss safe” chỉ từ một bộ process-crash test. Hãy dùng câu kết luận hẹp, ví dụ “đã vượt qua process-kill matrix trên Linux/ext4 với cấu hình X” hoặc “đã vượt qua power-cut campaign trên thiết bị Y/firmware Z với N lần lặp”.

## 18. Nguyên tắc cần nhớ

- Luôn ghi rõ fault model; process crash, OS crash và physical power loss khác nhau.
- Process kill chỉ kết thúc process; kernel page cache và device cache vẫn có thể tiếp tục flush.
- Runtime.halt bỏ qua shutdown hook nhưng không tắt kernel.
- write, flush, close và force có semantics khác nhau.
- FileChannel.force(true) yêu cầu force data và metadata file theo hợp đồng API; nó không tự commit nhiều file.
- Atomic rename và durability là hai thuộc tính khác nhau.
- Directory entry có thể cần durability step riêng; Java NIO không cung cấp directory fsync portable.
- Viết invariant và oracle trước khi tạo crash-point test.
- Đặt failpoint sau create, chunk write, force, rename, catalog và commit.
- Recovery test phải chạy trong process mới và dùng đúng startup recovery code.
- Retry sau commit-before-response phải idempotent.
- WAL recovery phải phân biệt record committed và tail chưa hoàn chỉnh.
- VM hard reset hữu ích cho guest recovery nhưng host cache có thể còn sống.
- I/O fault injection không tự mô phỏng volatile cache mất nguồn.
- Physical power cut cần lab disposable, relay/PDU độc lập và external success ledger.
- Kiểm tra đúng thiết bị, controller, firmware, filesystem, mount options và cache policy.
- Không chạy power-cut test trên production hoặc volume chứa dữ liệu duy nhất.
- Clone/image bằng chứng trước khi chạy repair.
- Lặp nhiều lần và ghi seed, failpoint, delay, hardware và kết quả.
- Chỉ đưa ra durability claim trong đúng cấu hình/fault model đã kiểm chứng.

## Bài tập tự kiểm tra

1. Vì sao SIGKILL process không mô phỏng mất nguồn?
2. Kernel page cache còn sống ảnh hưởng thế nào tới kết quả sau process crash?
3. write, flush, close và FileChannel.force khác nhau ra sao?
4. force(true) có bảo đảm directory entry mới sau rename đã durable không?
5. Vì sao atomic rename không tự đồng nghĩa power-safe?
6. Những failpoint nào cần đặt trong protocol temp-write-and-rename?
7. Invariant nào chứng minh catalog không trỏ tới generation chưa hoàn chỉnh?
8. Vì sao cần khởi chạy recovery trong JVM mới?
9. Làm thế nào xử lý operation đã commit nhưng caller chưa nhận response?
10. WAL tail chưa hoàn chỉnh khác checksum lỗi ở giữa log như thế nào?
11. VM hard reset có thể kiểm chứng phần nào và không chứng minh điều gì?
12. I/O fault injection khác physical power cut ra sao?
13. Vì sao external success ledger phải nằm ngoài thiết bị thử nghiệm?
14. Cần ghi lại những thuộc tính nào của SSD/controller/filesystem?
15. Vì sao phải clone volume trước khi chạy filesystem repair?
16. Khi nào cần kiểm tra directory durability bằng native helper?
17. Làm sao phân biệt operation committed, uncommitted và trạng thái mixed generation?
18. Những thay đổi phần cứng/phần mềm nào buộc phải chạy lại power-loss campaign?

Kiểm thử độ tin cậy chỉ có ý nghĩa khi kết luận khớp với loại lỗi đã tạo ra. Process-crash test xác minh recovery sau khi một tiến trình biến mất; OS-crash test xác minh thêm hành vi của kernel và filesystem; power-cut test kiểm chứng toàn bộ đường đi dữ liệu tới thiết bị khi nguồn điện bị ngắt. Kết hợp invariant rõ ràng, failpoint có kiểm soát, oracle độc lập và lab phần cứng an toàn sẽ giúp xác định chính xác giới hạn durability của file store.
