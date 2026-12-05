# Giới hạn của deleteOnExit đối với dịch vụ chạy dài

## 1. `deleteOnExit()` giải quyết việc gì?

Java cung cấp `File.deleteOnExit()` để đăng ký một file hoặc directory sẽ được thử xóa khi Java Virtual Machine (JVM) kết thúc bình thường. API này tiện cho chương trình ngắn hạn như một lệnh CLI tạo file tạm rồi muốn dọn file khi tiến trình thoát.

```java
File temp = File.createTempFile("report-", ".tmp");
temp.deleteOnExit();
```

Lệnh `deleteOnExit()` không xóa file ngay. Nó chỉ đăng ký yêu cầu xóa cho giai đoạn shutdown của JVM. File vẫn tồn tại và chiếm dung lượng đĩa trong toàn bộ thời gian còn lại của tiến trình, trừ khi được xóa bằng một thao tác khác.

Điểm này đặc biệt quan trọng với web server, worker, scheduler và batch daemon chạy nhiều ngày hoặc nhiều tháng. Nếu mỗi request tạo một file tạm duy nhất rồi gọi `deleteOnExit()`, các file có thể tích lũy suốt vòng đời process. Dung lượng đĩa, inode và bộ nhớ dùng để lưu danh sách đăng ký đều có thể tăng theo số file đã tạo.

`deleteOnExit()` là cơ chế cleanup cuối vòng đời JVM. Nó không phải cơ chế quản lý file tạm theo vòng đời request, job hoặc transaction.

## 2. Cách hoạt động và các giới hạn quan trọng

### 2.1. Chỉ thử xóa khi JVM kết thúc bình thường

Yêu cầu xóa được thực hiện trong quá trình shutdown bình thường của JVM. Ví dụ, nó có thể chạy khi ứng dụng gọi `System.exit()` hoặc khi JVM kết thúc theo điều kiện shutdown bình thường.

Không thể dựa vào hook này trong các trường hợp tiến trình bị kết thúc đột ngột, chẳng hạn:

- Process bị `SIGKILL` trên Unix/Linux.
- Container bị kernel OOM killer kết thúc.
- Máy hoặc container bị tắt đột ngột.
- JVM crash hoặc process bị terminate cưỡng bức.
- Ứng dụng gọi `Runtime.halt()`.

Trong các tình huống đó, cleanup hook có thể không chạy. File tạm còn lại trên filesystem cần được xử lý bởi một cơ chế recovery/cleanup độc lập.

Các shutdown hook khác cũng có thể chạy đồng thời; không nên giả định hook của ứng dụng sẽ đóng channel hoặc unmap file trước khi hook xóa pathname được thực hiện. Nếu việc xóa phụ thuộc vào thứ tự đóng resource, hãy đóng và cleanup tường minh trước khi JVM bắt đầu shutdown.

### 2.2. Không xóa ngay sau khi dùng

Nếu request tạo file tạm lúc 09:00 và kết thúc lúc 09:01, `deleteOnExit()` vẫn để file tồn tại đến khi JVM shutdown. Với service chạy dài, khoảng thời gian đó có thể là nhiều tuần.

Điều này làm tăng:

- Dung lượng đĩa bị chiếm bởi file đã không còn cần thiết.
- Số inode được sử dụng nếu có rất nhiều file nhỏ.
- Rủi ro vượt quota của filesystem hoặc ephemeral storage trong container.
- Thời gian dọn dẹp khi JVM shutdown nếu có rất nhiều đăng ký.

### 2.3. Không thể hủy đăng ký

Sau khi gọi `deleteOnExit()`, Java không cung cấp API tương ứng để hủy yêu cầu xóa đó. Nếu file được xóa sớm bằng `Files.deleteIfExists()` rồi một file mới được tạo lại tại đúng pathname đó trước khi JVM kết thúc, yêu cầu đã đăng ký vẫn còn và có thể xóa pathname khi shutdown.

Vì vậy, không nên dùng pathname có thể tái sử dụng cho một file khác sau khi đã đăng ký `deleteOnExit()`. Đây là một lý do nữa để chỉ dùng API này cho file một lần trong chương trình ngắn hạn.

### 2.4. Mỗi pathname đăng ký làm tăng trạng thái cần giữ

JVM phải giữ thông tin về những pathname đã đăng ký để xử lý lúc shutdown. Trong các implementation phổ biến, danh sách này được giữ trong bộ nhớ đến khi JVM kết thúc; số pathname duy nhất càng nhiều thì trạng thái đăng ký càng lớn.

Ví dụ một service xử lý 20.000 request mỗi giờ, mỗi request tạo một file tạm có tên khác nhau và gọi `deleteOnExit()`. Sau 24 giờ, service có thể đã đăng ký hàng trăm nghìn pathname, dù mỗi request chỉ cần file đó trong vài giây.

Đây là retention tăng theo số file từng được tạo, không theo số file đang thực sự được sử dụng. Xóa file bằng tay không đồng nghĩa đã xóa entry đăng ký khỏi JVM.

### 2.5. Không phải dịch vụ xóa đệ quy

`deleteOnExit()` đăng ký pathname của file hoặc directory. Một directory còn chứa file con thường không thể xóa bằng một thao tác xóa directory đơn lẻ. Dù API có quy tắc thử xóa theo thứ tự đăng ký ngược, không nên dựa vào đó như một giải pháp recursive cleanup tổng quát.

Muốn xóa một cây thư mục, phải xóa các file và directory con trước, sau đó mới xóa directory cha. Việc duyệt, xử lý lỗi và bảo đảm không còn file đang được sử dụng thuộc trách nhiệm của ứng dụng.

## 3. Vì sao `deleteOnExit()` nguy hiểm trong dịch vụ chạy dài?

### 3.1. File tạm tích lũy đến khi restart

Giả sử một endpoint tạo file tạm để chuyển đổi dữ liệu:

```java
void handleRequest(byte[] payload) throws IOException {
    File temp = File.createTempFile("upload-", ".bin");
    temp.deleteOnExit();

    Files.write(temp.toPath(), payload);
    process(temp.toPath());
}
```

File được đăng ký để xóa khi JVM kết thúc, nhưng request đã hoàn tất mà file vẫn nằm trên đĩa. Nếu endpoint nhận hàng nghìn request mỗi giờ, thư mục tạm có thể tăng liên tục cho đến khi service restart hoặc filesystem hết dung lượng.

Vấn đề còn tồn tại ngay cả khi `process()` không giữ file nữa. Việc file không còn được ứng dụng sử dụng không tự làm `deleteOnExit()` chạy sớm.

### 3.2. Registration giữ bộ nhớ trong JVM

Ngoài dung lượng file trên đĩa, JVM còn phải giữ metadata/pathname đã đăng ký. Một pathname dài hoặc số lượng pathname lớn đều tạo thêm trạng thái cần lưu.

Đây là dạng tăng trưởng có thể xuất hiện dù heap dump không cho thấy object nghiệp vụ lớn. Nếu số file tạm được tạo tăng theo request, heap usage liên quan tới đăng ký xóa cũng có thể tăng theo thời gian.

### 3.3. Shutdown không phải lúc nào cũng diễn ra

Service chạy dài có thể chỉ restart khi deploy, lỗi hoặc bảo trì. Một process khỏe mạnh có thể không shutdown trong nhiều tháng. Khi đó file đã đăng ký vẫn tồn tại và chiếm dung lượng.

Nếu container bị OOMKilled hoặc node bị mất, hook xóa không chạy. Do đó, chỉ dựa vào `deleteOnExit()` vừa không giải quyết được cleanup trong lúc service hoạt động, vừa không bảo đảm cleanup khi process chết bất thường.

### 3.4. Xóa thất bại nhưng ứng dụng không có retry nghiệp vụ

Lúc shutdown, file có thể vẫn đang được mở, directory chưa rỗng, quyền truy cập thay đổi hoặc filesystem gặp lỗi. Trên một số hệ điều hành, đặc biệt khi handle/mapping vẫn còn mở, thao tác xóa có thể thất bại. `deleteOnExit()` không cung cấp cơ chế retry theo từng file với metrics và chính sách phục hồi do ứng dụng kiểm soát.

## 4. So sánh `deleteOnExit()` với cleanup tường minh

| Tiêu chí | `File.deleteOnExit()` | `Files.deleteIfExists()` trong lifecycle |
|---|---|---|
| Thời điểm xóa | Khi JVM shutdown bình thường | Ngay khi code gọi |
| Phù hợp với request/job ngắn trong service dài hạn | Không | Có |
| Có thể xử lý lỗi tại chỗ | Không có kết quả trả về cho từng lần đăng ký | Có thể bắt và xử lý `IOException` |
| Có thể retry theo chính sách ứng dụng | Không trực tiếp | Có |
| Hủy yêu cầu xóa | Không có API hủy | Không có đăng ký; chỉ cần không gọi xóa |
| Phụ thuộc JVM shutdown hook | Có | Không |
| Cleanup khi process bị kill đột ngột | Không bảo đảm | Cũng không tự chạy nếu process chết trước cleanup; cần recovery janitor |
| Phù hợp với temp file tạo/xóa liên tục | Không | Có |

Với file tạm có vòng đời rõ ràng, hãy xóa ngay sau khi hoàn tất công việc. Với file cần tồn tại sau khi process restart, hãy dùng storage bền vững và chính sách retention riêng thay vì file tạm cộng `deleteOnExit()`.

## 5. Dùng try-with-resources để đóng stream và xóa file rõ ràng

Try-with-resources tự đóng stream/channel triển khai `AutoCloseable`, nhưng không tự xóa file. Muốn xóa file tạm, phải gọi `Files.deleteIfExists()` sau khi các stream đã đóng.

```java
void processPayload(byte[] payload) throws IOException {
    Path temp = Files.createTempFile("payload-", ".tmp");

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            out.write(payload);
        }

        processFile(temp);
    } finally {
        Files.deleteIfExists(temp);
    }
}
```

Ở đây output stream được đóng trước khi `processFile()` chạy. Khối `finally` xóa pathname khi operation kết thúc bình thường hoặc ném exception.

Lưu ý: nếu thân `try` ném exception và `deleteIfExists()` trong `finally` cũng ném `IOException`, exception cleanup có thể che exception ban đầu. Với cleanup quan trọng, nên đóng gói file tạm thành một resource `AutoCloseable` và dùng try-with-resources để Java giữ cleanup exception dưới dạng suppressed exception.

## 6. Đóng gói temporary file thành AutoCloseable lease

Một wrapper có thể sở hữu pathname và chịu trách nhiệm xóa file khi đóng:

```java
final class TemporaryFile implements AutoCloseable {
    private final Path path;

    private TemporaryFile(Path path) {
        this.path = path;
    }

    static TemporaryFile create() throws IOException {
        return new TemporaryFile(Files.createTempFile("job-", ".tmp"));
    }

    Path path() {
        return path;
    }

    @Override
    public void close() throws IOException {
        Files.deleteIfExists(path);
    }
}
```

Sử dụng:

```java
void runJob(byte[] input) throws IOException {
    try (TemporaryFile temp = TemporaryFile.create()) {
        try (OutputStream out = Files.newOutputStream(temp.path())) {
            out.write(input);
        }

        transform(temp.path());
    }
}
```

Khi rời block, output stream được đóng trước, sau đó `TemporaryFile.close()` xóa file. Nếu `transform()` ném exception và xóa file cũng thất bại, try-with-resources giữ exception cleanup dưới dạng suppressed exception thay vì âm thầm làm mất lỗi gốc.

Wrapper này thể hiện ownership: component tạo `TemporaryFile` sở hữu pathname và phải đóng lease. Không trả `Path` cho component khác rồi để cả hai bên tự quyết định xóa. Nếu cần chuyển ownership, phải định nghĩa rõ thời điểm chuyển và bên nào sẽ gọi `close()`.

## 7. Quản lý thư mục tạm theo job

Một job có thể tạo nhiều file trung gian. Thay vì gọi `deleteOnExit()` cho từng file, tạo một thư mục riêng cho job rồi xóa toàn bộ thư mục khi job hoàn tất.

```java
Path workDir = Files.createTempDirectory("batch-job-");
try {
    Path inputCopy = workDir.resolve("input.tmp");
    Path intermediate = workDir.resolve("stage-1.tmp");
    Path output = workDir.resolve("output.tmp");

    createInputCopy(inputCopy);
    transform(inputCopy, intermediate);
    buildOutput(intermediate, output);
    publish(output);
} finally {
    deleteTree(workDir);
}
```

Hàm `deleteTree()` phải xóa nội dung trước khi xóa directory cha. Có thể dùng `Files.walkFileTree()`:

```java
static void deleteTree(Path root) throws IOException {
    if (!Files.exists(root, LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException failure) throws IOException {
            if (failure != null) {
                throw failure;
            }
            Files.deleteIfExists(dir);
            return FileVisitResult.CONTINUE;
        }
    });
}
```

`Files.walkFileTree()` mặc định không theo symbolic link nếu không bật `FOLLOW_LINKS`; do đó callback xóa link thay vì đi vào cây đích của link. Đây là hành vi hữu ích khi dọn thư mục job. Trong production, cần xác nhận `root` nằm trong temp root do ứng dụng quản lý, không nhận đường dẫn tùy ý từ request và không để user khác thay thế đường dẫn bằng symlink trong lúc cleanup.

Nếu có nhiều worker cùng sử dụng thư mục job, chỉ xóa sau khi tất cả worker đã dừng và đóng file. Cleanup khi task con vẫn đang ghi có thể gây lỗi hoặc tạo file mới sau khi directory đã được dọn một phần.

## 8. Đóng file trước khi xóa

Luôn đóng stream/channel trước khi xóa pathname để có hành vi nhất quán giữa các hệ điều hành.

Trên Windows, một file đang được mở có thể không xóa được tùy sharing mode và handle đang giữ. Trên Unix/Linux, có thể unlink pathname khi file vẫn mở; tuy nhiên nội dung file có thể tiếp tục chiếm dung lượng cho đến khi descriptor cuối cùng được đóng. Vì vậy, pathname biến mất không đồng nghĩa block đĩa đã được thu hồi ngay.

Điều này cũng quan trọng với memory-mapped file. `deleteOnExit()` chỉ đăng ký xóa pathname lúc shutdown; nó không đóng `FileChannel` và không chủ động unmap `MappedByteBuffer`. Mapping còn sống có thể giữ tài nguyên hoặc làm việc xóa thất bại tùy hệ điều hành. Hãy quản lý channel/mapping theo API và JDK đang dùng, đồng thời không coi `deleteOnExit()` là cơ chế giải phóng off-heap memory.

## 9. Cleanup khi task bị cancel hoặc submit thất bại

File tạm thường được tạo trong pipeline bất đồng bộ. Cần xác định ai sở hữu file ở từng giai đoạn:

| Giai đoạn | Owner | Trách nhiệm |
|---|---|---|
| Trước khi submit task | Caller | Nếu submit thất bại, caller xóa file đã tạo |
| Task đã được nhận và bắt đầu | Task | Task đóng stream và xóa file trong cleanup |
| Task nằm trong queue rồi bị cancel trước khi chạy | Caller/coordinator | Task body không chạy; owner phải xóa file đã chuẩn bị |
| Task đang chạy và nhận interrupt | Task | Dừng an toàn, đóng handle, sau đó xóa file |
| Task dùng file chung với child task | Coordinator/job | Chờ mọi borrower dừng rồi mới xóa thư mục |
| Process chết bất thường | Startup/scheduled janitor | Phát hiện và dọn file mồ côi theo chính sách |

Một lỗi thường gặp là chỉ đặt `deleteIfExists()` trong `finally` của task rồi giả định mọi task đều chạy. Task bị hủy khi còn trong executor queue có thể không bao giờ vào thân `Runnable`, vì vậy `finally` đó không chạy. Tránh tạo file trước khi submit nếu có thể; nếu cần tạo trước, caller giữ ownership cho đến khi xác nhận task đã nhận ownership.

## 10. Xử lý lỗi cleanup mà không che mất lỗi gốc

Xóa file có thể thất bại do permission, file còn mở, filesystem read-only, network storage lỗi hoặc directory còn nội dung. Không nên bỏ qua mọi `IOException` trong cleanup.

Chính sách phù hợp có thể gồm:

- Ghi log pathname/job ID và nguyên nhân xóa thất bại.
- Tăng metric `temp_cleanup_failures_total`.
- Chuyển file sang trạng thái pending cleanup trong registry bền vững nếu cần retry.
- Retry có giới hạn với backoff cho lỗi tạm thời.
- Giữ lại exception cleanup dưới dạng suppressed exception nếu operation chính đã thất bại.
- Không retry vô hạn trong request thread.

Nếu file chứa dữ liệu nhạy cảm, cleanup thất bại cần được xử lý theo mức độ nhạy cảm và quyền truy cập. Hạn chế quyền đọc thư mục temp, không ghi payload nhạy cảm vào log và có retention/incident procedure rõ ràng.

## 11. Dọn file mồ côi sau crash bằng janitor

Cleanup tường minh xử lý tốt các đường kết thúc bình thường, nhưng process vẫn có thể chết trước khi `finally` chạy. Để phục hồi, service có thể dùng một thư mục temp chuyên biệt và một janitor chạy khi startup hoặc theo lịch.

Thiết kế janitor an toàn cần:

1. Dùng một temp root riêng cho ứng dụng hoặc tenant có quyền truy cập được kiểm soát.
2. Tạo thư mục con theo job ID duy nhất và lưu metadata tối thiểu về owner, thời điểm tạo, trạng thái.
3. Xác định tiêu chí stale dựa trên tuổi file lớn hơn thời gian job tối đa cộng grace period.
4. Kiểm tra job còn active trước khi xóa; dùng lease/heartbeat/lock file hoặc registry phù hợp.
5. Xóa cây thư mục theo thứ tự con trước, cha sau.
6. Ghi nhận file không xóa được và retry có giới hạn.
7. Không đi theo symlink ra ngoài temp root.

Không xóa mọi file trong `/tmp` theo một pattern rộng. Một file cũ có thể vẫn thuộc job đang chạy ở instance khác hoặc một process khác. Nếu nhiều replica dùng chung filesystem, registry/lease phải phối hợp giữa các replica; tuổi file đơn thuần không đủ chứng minh file không còn owner.

### 11.1. Ví dụ chính sách stale

Giả sử job bình thường kéo dài tối đa 2 giờ. Janitor có thể chỉ xem xét job directory cũ hơn 3 giờ, sau đó xác minh không còn lease/heartbeat hoạt động trước khi xóa. Thời gian 3 giờ chỉ là ví dụ; cần dựa trên thời gian job cực đại, clock behavior và khoảng grace cho shutdown/restart.

Janitor nên chạy với concurrency hữu hạn và batch size giới hạn để không tạo thêm I/O burst hoặc cạn FD khi xóa hàng chục nghìn file. Có thể giới hạn tổng bytes và số file được dọn trong mỗi lượt.

## 12. Theo dõi dung lượng đĩa, inode và temp directory

Để biết `deleteOnExit()` hoặc cleanup thất bại có gây tích lũy hay không, theo dõi:

| Metric | Ý nghĩa |
|---|---|
| `temp_files_created_total` | Số file tạm đã tạo |
| `temp_files_deleted_total` | Số file tạm đã xóa thành công |
| `temp_cleanup_failures_total` | Số lần cleanup thất bại |
| `temp_files_active` | Số file tạm hiện được job đang hoạt động sở hữu |
| `temp_bytes_active` | Dung lượng file tạm thuộc job đang hoạt động |
| `temp_bytes_stale` | Dung lượng file được janitor phân loại là mồ côi/stale |
| `temp_cleanup_duration` | Thời gian cleanup |
| `filesystem_free_bytes` | Dung lượng còn trống |
| `filesystem_free_inodes` | Số inode còn trống trên filesystem hỗ trợ inode |
| `temp_directory_entries` | Số entry trong temp root |

Không phải mọi filesystem đều có inode theo cùng cách; object storage hoặc một số filesystem phân tán có mô hình quota khác. Theo dõi đúng quota/metric mà nền tảng lưu trữ cung cấp.

Đặt cảnh báo khi dung lượng hoặc inode giảm liên tục, số file stale tăng, cleanup failure kéo dài hoặc chênh lệch giữa file tạo và file xóa tăng ngoài dự kiến. Cần phân biệt file tạm đang active với file mồ côi trước khi tự động xóa.

## 13. Khi nào `deleteOnExit()` vẫn phù hợp?

API này vẫn có chỗ dùng trong các tình huống đơn giản:

- Chương trình CLI chạy ngắn và tạo một vài file tạm.
- Tool phát triển hoặc test tạo một file phụ trợ chỉ cần dọn khi process thoát bình thường.
- Một file tạm duy nhất có vòng đời đúng bằng vòng đời JVM và không cần xóa sớm.

Ngay cả trong các trường hợp đó, cần hiểu cleanup không chạy khi process bị terminate bất thường và không thể hủy registration. Với test, tốt hơn nên dùng thư mục tạm theo test và xóa trong teardown để test độc lập, tránh phụ thuộc shutdown của test JVM.

Không nên dùng `deleteOnExit()` cho:

- Mỗi request của server.
- Mỗi message hoặc task trong worker chạy dài.
- Mỗi chunk/file trong batch lớn.
- Cache hoặc file spool cần eviction theo dung lượng/thời gian.
- Directory có nhiều file con cần cleanup đệ quy.
- File được chia sẻ giữa nhiều task/instance với lifecycle phức tạp.

## 14. Quy trình thay thế `deleteOnExit()` trong service

1. **Tìm nơi đăng ký:** xác định mọi lời gọi `deleteOnExit()` và số pathname duy nhất có thể được đăng ký.
2. **Phân loại lifecycle:** file thuộc request, job, service hay dữ liệu cần lưu lâu dài.
3. **Chọn owner:** mỗi file hoặc temp directory phải có một owner chịu trách nhiệm cleanup.
4. **Mở và đóng rõ ràng:** dùng try-with-resources cho stream/channel.
5. **Xóa đúng thời điểm:** gọi `Files.deleteIfExists()` sau khi không còn handle/mapping cần dùng.
6. **Xử lý cancel/rejection:** cleanup resource nếu task chưa bắt đầu hoặc submit thất bại.
7. **Phục hồi crash:** dùng janitor có lease/age policy trong temp root riêng.
8. **Quan sát:** đo file count, bytes, cleanup failure, disk free và inode/quota.
9. **Kiểm thử:** tạo lỗi giữa chừng, cancel, shutdown và restart bất thường để xác nhận cleanup/recovery.

## 15. Những sai lầm thường gặp

- **Gọi `deleteOnExit()` cho mọi request:** file chỉ được thử xóa lúc JVM shutdown. Dùng cleanup theo request/job.
- **Cho rằng xóa file bằng tay hủy registration:** đăng ký vẫn còn. Tránh tái sử dụng pathname đó cho file khác.
- **Cho rằng shutdown hook luôn chạy:** SIGKILL, crash, halt và OOM kill có thể bỏ qua cleanup. Có janitor phục hồi.
- **Dùng `deleteOnExit()` cho directory không rỗng:** thao tác xóa directory có thể thất bại. Xóa nội dung trước.
- **Quên đóng stream trước khi xóa:** hành vi khác nhau theo OS và handle sharing. Đóng trước rồi xóa.
- **Cho rằng pathname biến mất nghĩa là disk block được trả ngay:** descriptor/mapping còn mở có thể giữ inode và dữ liệu trên Unix.
- **Chỉ đặt cleanup trong thân task:** task cancel trước khi chạy không vào `finally`. Caller/coordinator dọn resource chưa chuyển ownership.
- **Nuốt lỗi cleanup:** file có thể tồn tại mãi. Ghi nhận, retry có giới hạn và cảnh báo.
- **Janitor xóa file chỉ dựa vào tuổi:** job active có thể vẫn dùng file. Kiểm tra lease/heartbeat và temp root.
- **Đọc toàn bộ file vào heap để tránh file tạm:** có thể chuyển vấn đề disk sang heap. Dùng streaming/chunk phù hợp.
- **Dùng `deleteOnExit()` để unmap file:** API chỉ yêu cầu xóa pathname khi shutdown; không giải phóng mapping/off-heap ngay.

## 16. Checklist vận hành

- Service có gọi `deleteOnExit()` theo mỗi request/job hoặc mỗi file batch không?
- Số pathname đăng ký có tăng theo uptime không?
- File tạm có được xóa ngay sau khi job hoàn tất không?
- Stream/channel có được đóng trước khi xóa không?
- Directory cleanup có xóa file con trước directory cha không?
- Task bị cancel trước khi bắt đầu có owner cleanup file đã tạo không?
- Resource dùng chung có được giữ đến khi borrower cuối cùng dừng không?
- Cleanup failure có được log, đếm và xử lý retry không?
- Có temp root riêng và janitor để dọn file mồ côi sau crash không?
- Janitor có kiểm tra lease/heartbeat và không đi theo symlink ra ngoài root không?
- Có theo dõi disk bytes, inode/quota, số file và cleanup failure không?
- Có kiểm thử SIGKILL/restart hoặc mô phỏng process chết trước `finally` không?
- File mapping có được quản lý riêng khỏi pathname deletion không?

## 17. Kết luận

`File.deleteOnExit()` chỉ đăng ký thử xóa file hoặc directory khi JVM kết thúc bình thường. Nó không xóa file ngay, không có API hủy đăng ký, không bảo đảm chạy khi process chết đột ngột và không phải cơ chế xóa đệ quy. Trong dịch vụ chạy dài, gọi API này cho mỗi request hoặc mỗi file batch có thể làm file tạm, dung lượng đĩa, inode và metadata đăng ký tích lũy đến khi restart.

Với file tạm có lifecycle ngắn, hãy dùng owner rõ ràng, try-with-resources để đóng stream, `Files.deleteIfExists()` để xóa ngay sau khi dùng và cleanup cây thư mục theo thứ tự con trước cha. Với file mồ côi sau crash, dùng janitor trong temp root riêng có lease/age policy, giới hạn concurrency và metrics. Đối với memory-mapped file, quản lý mapping riêng vì yêu cầu xóa pathname không đồng nghĩa unmap hay giải phóng off-heap memory. Cách tiếp cận này giữ dung lượng đĩa và trạng thái runtime ổn định trong suốt uptime của service.
