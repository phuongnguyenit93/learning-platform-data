# Giới hạn dung lượng upload, download và dữ liệu trung gian

## Vì sao phải giới hạn dung lượng ở nhiều lớp?

Một request upload có thể không chiếm nhiều heap nếu ứng dụng stream dữ liệu theo khối, nhưng vẫn có thể làm đầy volume khi nhiều file được ghi đồng thời. Download hoặc tạo archive có thể tiêu thụ dung lượng đĩa tạm trước khi gửi response. Giải nén, chuyển đổi định dạng, tạo thumbnail hoặc xử lý batch có thể tạo dữ liệu trung gian lớn hơn input ban đầu nhiều lần.

Giới hạn kích thước request ở gateway là cần thiết nhưng chưa đủ. Client có thể không gửi `Content-Length`, gửi transfer-encoding dạng chunked, khai báo sai kích thước hoặc kết nối bị ngắt giữa chừng. Một task có thể tạo nhiều file tạm, nhiều bản sao hoặc nhiều output. Nếu chỉ kiểm tra dung lượng còn trống trước khi bắt đầu, nhiều upload đồng thời có thể cùng nhìn thấy một mức trống rồi cùng ghi vượt quá phần dung lượng còn lại.

Thiết kế an toàn cần phối hợp **giới hạn byte thực tế, reservation dung lượng trước khi ghi, quota theo tenant/volume, giới hạn số file và dữ liệu mở rộng, vòng đời file tạm, cleanup khi lỗi và backpressure khi hết capacity**. Buffer heap, disk space, inode, file descriptor và thời gian xử lý đều là tài nguyên cần giới hạn.

## 1. Phân biệt các loại dung lượng và giới hạn

### 1.1. Free space không phải quota của ứng dụng

Một ứng dụng có thể nhìn thấy volume còn 20 GiB nhưng quota của user hoặc container chỉ còn 500 MiB. Ngược lại, quota ứng dụng có thể còn lớn nhưng volume dùng chung đã gần đầy vì log, image layer, sidecar hoặc process khác.

| Khái niệm | Ý nghĩa | Cách quan sát/kiểm soát |
|---|---|---|
| Filesystem free space | Dung lượng chưa được filesystem sử dụng | `FileStore.getUsableSpace()`, metric của volume |
| Filesystem usable space | Dung lượng có thể cấp cho process hiện tại sau một số giới hạn/quota | `FileStore.getUsableSpace()`; vẫn chỉ là snapshot |
| Application quota | Ngân sách do ứng dụng đặt cho một tenant, user hoặc loại dữ liệu | Quota ledger trong database/service |
| Container ephemeral storage | Dung lượng ghi tạm trên writable layer hoặc ephemeral volume của container | Kubernetes/container metrics và volume quota |
| Inode/file count | Số file/directory mà filesystem hoặc quota cho phép tạo | `df -i`, metric filesystem và quota |
| Memory-backed temp (`tmpfs`) | Tệp tạm lưu trong filesystem dùng RAM/swap | Giới hạn mount và container memory |
| Object storage quota | Giới hạn dung lượng/object theo bucket hoặc tenant | API quota và storage metrics của provider |

`FileStore.getUsableSpace()` hữu ích để kiểm tra nhanh nhưng không khóa dung lượng cho caller. Giá trị có thể thay đổi ngay sau khi đọc vì process khác hoặc upload khác cũng ghi vào volume. Do đó, không dùng phép kiểm tra free space đơn lẻ làm admission control cho nhiều request đồng thời.

### 1.2. Các lớp giới hạn cần có

| Lớp | Giới hạn ví dụ | Mục đích |
|---|---|---|
| Request | Max bytes cho một upload/download | Chặn một request quá lớn |
| Record/chunk | Max bytes mỗi part, frame hoặc record | Ngăn một đơn vị dữ liệu bất thường |
| Tenant/user | Tổng bytes, số file, số upload đồng thời | Ngăn một tenant chiếm hết storage |
| Process/service | Tổng reservation và số I/O in-flight | Giới hạn tải đồng thời |
| Volume | Headroom tối thiểu và quota volume | Bảo vệ filesystem khỏi đầy |
| Intermediate | Max bytes sau giải nén/chuyển đổi, max entries | Ngăn dữ liệu mở rộng vượt kiểm soát |
| Thời gian | Deadline upload/download và thời gian giữ temp | Ngăn tác vụ giữ resource vô hạn |
| File count | Max file/entry và inode budget | Ngăn cạn inode dù byte còn trống |

Một request chỉ được nhận khi thỏa tất cả giới hạn áp dụng. Max upload 100 MiB không có nghĩa tenant được upload vô hạn file 100 MiB; tổng quota và concurrency vẫn phải được kiểm tra.

## 2. Kiểm tra upload: Content-Length chỉ là gợi ý ban đầu

### 2.1. Từ chối sớm khi Content-Length vượt giới hạn

Nếu request có `Content-Length`, gateway hoặc application server có thể từ chối ngay khi giá trị lớn hơn max upload. Điều này tiết kiệm network, CPU và storage.

Tuy nhiên, không phải request nào cũng có `Content-Length`. HTTP/1.1 có thể dùng chunked transfer encoding; HTTP/2/HTTP/3 truyền dữ liệu theo frame. Client cũng không phải nguồn đáng tin để xác định kích thước thực tế. Vì vậy, ứng dụng phải đếm byte trong lúc đọc.

### 2.2. Đếm byte thực tế trong lúc streaming

Ví dụ copy input vào file tạm với giới hạn tổng bytes:

```java
static long copyWithLimit(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Upload exceeds configured limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

Phép so sánh `count > maxBytes - total` tránh cộng trước rồi mới kiểm tra giới hạn. Caller phải đóng input/output bằng `try-with-resources`, xử lý file tạm chưa hoàn chỉnh khi exception và không publish file cho consumer trước khi upload hoàn tất.

### 2.3. Multipart upload

Với multipart/form-data, cần giới hạn riêng:

- Tổng bytes của toàn request.
- Số part tối đa.
- Kích thước tối đa mỗi part/file.
- Kích thước field text và tổng metadata.
- Số file đồng thời đang staging.

Không chỉ kiểm tra từng file. Một request có thể chứa hàng nghìn part nhỏ và làm cạn inode, heap metadata hoặc CPU parser. Framework multipart có thể tự ghi part lớn xuống disk; hãy cấu hình threshold, temp directory, max request size và cleanup policy của đúng phiên bản framework.

## 3. Reservation dung lượng trước khi ghi

### 3.1. Vì sao cần reservation?

Giả sử volume còn 1 GiB và safety reserve là 200 MiB. Hai upload cùng kiểm tra thấy còn 824 MiB usable sau reserve, mỗi upload dự kiến ghi 600 MiB. Cả hai đều được nhận vì cùng đọc một snapshot; khi cùng ghi, tổng 1.200 MiB vượt ngân sách.

Reservation biến kiểm tra dung lượng thành thao tác admission có tính nguyên tử trong phạm vi service/quota ledger:

1. Tính capacity có thể nhận ở volume và quota ứng dụng.
2. Dành trước số byte tối đa mà request có thể ghi.
3. Chỉ cho request bắt đầu ghi khi reservation thành công.
4. Khi hoàn tất, chuyển phần reservation thành dung lượng đã sử dụng thực tế.
5. Khi request thất bại hoặc bị hủy, xóa file tạm rồi giải phóng reservation.
6. Khi file được xóa sau này, giảm phần dung lượng đã commit trong quota ledger.

### 3.2. Tính capacity có thể nhận

Nên kiểm tra hai ngân sách độc lập:

\[
C_{volume}=U_{usable}-R_{safety}-R_{active}
\]

\[
C_{tenant}=Q_{tenant}-D_{committed}-R_{tenant}
\]

Trong đó:

- `U_usable`: usable bytes hiện tại trên volume.
- `R_safety`: dung lượng phải để dành cho log, metadata, cleanup và hoạt động hệ thống.
- `R_active`: reservation đang được giữ trên volume.
- `Q_tenant`: quota tối đa của tenant.
- `D_committed`: bytes tenant đang sử dụng đã được ghi nhận.
- `R_tenant`: reservation đang hoạt động của tenant.

Dung lượng tối đa có thể nhận cho request mới không vượt quá giá trị nhỏ hơn giữa hai ngân sách và các quota khác:

\[
C_{admit}=\max(0,\min(C_{volume},C_{tenant},C_{service}))
\]

Các biến reservation phải được cập nhật nguyên tử trong một ledger có owner rõ ràng. `getUsableSpace()` vẫn chỉ là snapshot; reservation bảo vệ cạnh tranh giữa các request trong cùng hệ thống, còn safety reserve giúp hấp thụ thay đổi do process khác hoặc hệ thống ngoài ledger.

### 3.3. Reservation cho kích thước đã biết và chưa biết

Nếu request có kích thước đã xác thực từ nguồn đáng tin, có thể reserve đúng kích thước đó. Nếu chỉ có giới hạn tối đa, có thể reserve max upload để bảo đảm capacity trước khi bắt đầu; cách này an toàn nhưng có thể giữ chỗ dư khi upload thường nhỏ.

Với stream không biết trước kích thước, có thể dùng incremental reservation theo block, ví dụ mỗi lần ghi thêm 1 MiB phải xin thêm 1 MiB capacity trước. Cần đảm bảo không ghi block vượt phần đã reserve. Khi hoàn tất, commit số byte thực tế và trả phần dư.

Không dựa vào `Content-Length` không đáng tin để reserve ít hơn giới hạn mà vẫn cho phép stream ghi vượt. Byte counter thực tế luôn là hàng rào cuối cùng.

### 3.4. Reservation phải có lease và recovery

Reservation cần có owner/request ID, tenant, volume, byte count, thời điểm tạo, expiry/lease và trạng thái. Nếu process crash, reservation trong memory có thể mất trong khi temp file vẫn tồn tại. Nếu ledger bền vững, reservation có thể bị treo nếu không có recovery.

Thiết kế nên có:

- Lease timeout hoặc heartbeat cho upload dài.
- Trạng thái `RESERVED`, `WRITING`, `COMMITTED`, `RELEASED`.
- Idempotent commit/release theo reservation ID.
- Reconciliation giữa ledger và file thực tế.
- Quy trình startup/background cleanup cho reservation hết hạn.
- Không giải phóng reservation chỉ vì client disconnect nếu worker vẫn đang ghi hoặc cleanup chưa hoàn tất.

## 4. Ghi upload vào file tạm rồi publish

Không ghi trực tiếp vào đường dẫn cuối cùng khi upload chưa hoàn tất. Nếu client ngắt giữa chừng, file đích có thể xuất hiện như một file hợp lệ dù chỉ chứa một phần dữ liệu.

Một quy trình an toàn:

1. Xác thực user/tenant, tên logic, max bytes và quota.
2. Reserve dung lượng.
3. Tạo tên file tạm ngẫu nhiên trong staging directory được kiểm soát.
4. Stream dữ liệu vào file tạm và đếm byte thực tế.
5. Kiểm tra checksum/format và các giới hạn nội dung cần thiết.
6. Đóng file output và flush theo yêu cầu durability.
7. Chuyển file tạm sang vị trí đích bằng atomic move nếu filesystem hỗ trợ.
8. Commit quota/reservation và metadata theo một protocol có thể phục hồi.
9. Nếu bất kỳ bước nào thất bại, xóa file tạm hoặc file đã publish chưa được commit, rồi giải phóng reservation.

### 4.1. Ví dụ tạo file tạm và giới hạn bytes

Ví dụ dưới đây giả định `stagingDirectory` và `target` nằm trên cùng filesystem, target là tên duy nhất chưa tồn tại. Method mượn input stream; caller vẫn chịu trách nhiệm đóng stream trong mọi đường kết thúc:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static long stageAndPublish(
        InputStream input,
        Path stagingDirectory,
        Path target,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    Path temp = Files.createTempFile(stagingDirectory, "upload-", ".part");
    boolean published = false;
    long total = 0;

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > maxBytes - total) {
                    throw new IOException("Upload exceeds configured limit");
                }
                out.write(buffer, 0, count);
                total += count;
            }
        }

        // Atomic move cần cùng filesystem và filesystem/provider hỗ trợ.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
        return total;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Nếu `ATOMIC_MOVE` không được hỗ trợ, `AtomicMoveNotSupportedException` được ném ra và file tạm sẽ được cleanup. Chỉ dùng fallback move không atomic nếu nghiệp vụ chấp nhận khả năng consumer quan sát trạng thái trung gian. Đặt staging directory trên cùng filesystem với target để tránh cross-device move.

Ví dụ này minh họa byte limit và publish; trong production cần kết hợp reservation/quota, checksum, kiểm tra định dạng, timeout/cancellation và metadata commit. Nếu cần thay thế file đã tồn tại, phải xác định rõ semantics overwrite và tính atomic của filesystem/provider; không dựa vào giả định chung cho mọi nền tảng.

### 4.2. Tên file và thư mục staging

Không dùng trực tiếp tên file do client gửi làm path. Tên có thể chứa `..`, dấu phân cách, ký tự đặc biệt hoặc trùng tên file khác. Dùng ID do server tạo, lưu tên gốc như metadata đã được sanitize.

Staging directory cần:

- Quyền truy cập tối thiểu cho process cần ghi.
- Không cho user khác liệt kê/đọc file tạm nếu không cần.
- Không nằm trong web root có thể truy cập trực tiếp.
- Có quota/monitoring riêng.
- Có chính sách cleanup theo owner và trạng thái upload.
- Kiểm soát symlink/path traversal khi tạo hoặc publish file.

## 5. Giới hạn download

Download cũng tiêu thụ tài nguyên dù dữ liệu không được lưu lâu trên server. Một request download có thể giữ file descriptor, buffer, socket và worker trong suốt thời gian client nhận dữ liệu.

### 5.1. Stream trực tiếp thay vì buffer toàn bộ

Với file đã tồn tại, stream từng khối từ file sang response output. Không gọi `readAllBytes()` rồi tạo `byte[]` bằng kích thước file nếu file có thể lớn.

Giới hạn cần xem xét:

- Max bytes cho một download hoặc loại dữ liệu.
- Max download đồng thời theo tenant/user/service.
- Max thời gian giữ file handle và socket.
- Rate limit/bandwidth quota nếu có yêu cầu.
- Số range request và tổng bytes được phục vụ.
- Deadline và cancellation khi client disconnect.

Nếu client ngắt kết nối, dừng đọc file sớm và đóng stream/channel. Không tiếp tục tạo archive hoặc đọc hết file nếu response không còn consumer, trừ khi công việc được chuyển thành một job nền có owner khác.

### 5.2. Content-Length và Range

Nếu biết kích thước file, có thể gửi `Content-Length`; với range request, cần validate start/end và giới hạn số byte được đọc. Không tin range header mà không kiểm tra:

- `start >= 0`.
- `end >= start`.
- `end < fileSize`.
- `end - start + 1` không vượt max bytes cho request.
- Số range trong một request không vượt giới hạn.

Range không được phép làm server mở nhiều file descriptor hoặc tạo nhiều đoạn dữ liệu trung gian không giới hạn. Với nhiều range, cân nhắc giới hạn hoặc từ chối request phức tạp nếu không cần hỗ trợ.

### 5.3. Download được tạo động

Nếu download là archive, report hoặc export được tạo từ dữ liệu, cần giới hạn cả dữ liệu đầu vào và output:

- Max số record được export.
- Max bytes sau serialize/compress.
- Max số entry trong archive.
- Max thời gian tạo.
- Max số export đang chạy.
- Quota cho file tạm và thời gian lưu kết quả.

Nếu cần tạo file hoàn chỉnh trước khi gửi, ghi vào temp file có reservation rồi publish; sau khi download hoàn tất hoặc hết TTL, xóa file và giải phóng quota. Nếu stream trực tiếp, vẫn phải đếm bytes output và hủy pipeline khi vượt limit.

## 6. Giới hạn dữ liệu trung gian và dữ liệu mở rộng

### 6.1. Input nhỏ có thể tạo output rất lớn

Nhiều tác vụ tạo dữ liệu trung gian:

- Giải nén ZIP/GZIP.
- Chuyển đổi ảnh/video/audio.
- Render PDF hoặc report.
- Serialize/deserialze dữ liệu.
- Sort/merge dữ liệu lớn.
- Tạo archive từ nhiều file.
- Import/export và ETL.

Không dùng kích thước input làm đại diện cho output. Ví dụ archive nén 20 MiB có thể giải nén thành nhiều GiB. Cần giới hạn bytes thực tế sau mỗi bước transform.

### 6.2. Giải nén an toàn

Với archive không hoàn toàn tin cậy, đặt giới hạn:

- Tổng bytes giải nén.
- Max bytes mỗi entry.
- Max số entry.
- Max độ sâu thư mục/nesting.
- Max expansion ratio nếu định dạng cung cấp đủ thông tin để tính.
- Max thời gian CPU/I/O.
- Max file count và quota theo tenant.

Không chỉ tin metadata uncompressed size trong header; hãy đếm bytes thực tế khi đọc. Một entry có thể khai báo sai hoặc archive có cấu trúc đặc biệt. Khi vượt limit, dừng giải nén, đóng stream và xóa toàn bộ output staging thuộc job.

### 6.3. Tránh Zip Slip và path traversal

Tên entry trong archive không đáng tin. Không ghép trực tiếp `outputDir.resolve(entry.getName())` rồi ghi mà không kiểm tra. Chuẩn hóa path và xác nhận nó vẫn nằm bên trong thư mục đích:

```java
Path root = outputDirectory.toAbsolutePath().normalize();
Path destination = root.resolve(entry.getName()).normalize();

if (!destination.startsWith(root)) {
    throw new IOException("Archive entry escapes output directory");
}
```

Ví dụ này là kiểm tra path cơ bản; khi làm việc với symlink hoặc filesystem có thể bị thay đổi đồng thời, cần thêm cơ chế tạo file an toàn trong thư mục đã kiểm soát, tránh follow symlink và xác minh quyền truy cập. Không ghi đè file ngoài vùng output.

### 6.4. Pipeline nhiều bước

Nếu một pipeline gồm download → decompress → transform → upload, mỗi stage cần quota riêng hoặc một budget tổng có thể phân bổ. Nếu chỉ giới hạn input và output cuối, file trung gian có thể làm đầy volume trước khi pipeline kết thúc.

Hãy xác định:

- Số bản sao tồn tại đồng thời.
- Max bytes ở từng stage.
- Thời điểm có thể xóa intermediate cũ.
- Stage nào sở hữu file và ai cleanup khi task bị cancel.
- Reservation được chuyển giữa stage hay phải xin thêm capacity.
- Cách phục hồi khi process crash giữa hai stage.

Nếu có thể, stream từ stage này sang stage khác bằng bounded buffer để giảm disk staging. Khi cần random access/retry hoặc consumer chạy độc lập, dùng file trung gian nhưng giới hạn tổng dung lượng và TTL.

## 7. Tệp tạm: ownership, cleanup và crash recovery

### 7.1. Mỗi temp file phải có owner

Một file tạm nên gắn với:

- Job/request ID.
- Tenant/user owner.
- Thời điểm tạo và expiry.
- Trạng thái (`CREATING`, `READY`, `PROCESSING`, `COMPLETED`, `FAILED`).
- Đường dẫn staging do server quản lý.
- Kích thước thực tế và reservation tương ứng.
- Worker/lease đang sở hữu nếu có xử lý bất đồng bộ.

Không xóa chỉ dựa trên tên file hoặc tuổi file nếu worker khác có thể đang ghi. Cleanup phải xác minh lease/owner hết hạn và trạng thái không còn active.

### 7.2. Cleanup theo đường thành công và lỗi

`try-with-resources` đóng stream/channel, nhưng không tự xóa file tạm. Cần `finally` hoặc một cleanup owner riêng để xóa file chưa publish:

```java
Path temp = Files.createTempFile(stagingDirectory, "export-", ".part");
boolean completed = false;
try {
    writeExport(temp);
    validateExport(temp);
    publish(temp, finalPath);
    completed = true;
} finally {
    if (!completed) {
        Files.deleteIfExists(temp);
    }
}
```

Nếu `publish()` move file nên temp path không còn tồn tại, `deleteIfExists()` an toàn cho cleanup path. Trong production, cần xử lý lỗi delete và ghi metric; không nuốt lỗi cleanup mà không có cảnh báo.

### 7.3. Startup janitor và background cleanup

Process có thể crash hoặc container bị kill trước khi `finally` chạy. Vì vậy, cần một janitor định kỳ:

1. Liệt kê đúng staging directory được quản lý.
2. Chỉ chọn file có pattern/metadata do service tạo.
3. Kiểm tra expiry, owner lease và trạng thái job.
4. Tránh file đang active hoặc vừa được gia hạn heartbeat.
5. Xóa file hết hạn và cập nhật quota ledger idempotently.
6. Ghi nhận file không xóa được để retry/cảnh báo.

Nếu nhiều replica cùng chạy janitor, cần claim/lease hoặc phân vùng công việc để tránh hai replica cùng cleanup một job. Xóa file và cập nhật ledger không phải một transaction filesystem/database nguyên tử; cần reconciliation để xử lý crash giữa hai bước.

### 7.4. TTL và quota của temp storage

Đặt TTL theo loại dữ liệu:

- Upload chưa hoàn tất: TTL ngắn, gia hạn khi có tiến triển.
- File export chờ download: TTL theo thời hạn người dùng được phép tải.
- Intermediate của job: xóa sau khi downstream xác nhận hoàn tất.
- File cần retry: TTL và số lần retry hữu hạn.

Temp directory cần quota riêng hoặc giới hạn tổng bytes. Không để file tạm cạnh tranh toàn bộ dung lượng với dữ liệu bền vững, log và hệ thống.

## 8. Memory mapping và dung lượng đĩa

Memory mapping cho phép ánh xạ nội dung file vào không gian địa chỉ tiến trình, ví dụ qua `FileChannel.map()`. Nó có thể giảm copy trong một số workload truy cập file, nhưng không làm biến mất dung lượng file hoặc chi phí bộ nhớ.

### 8.1. Mapping không phải heap buffer thông thường

Mapped region có không gian địa chỉ ảo; các trang được truy cập có thể đi vào resident memory/page cache. File backing vẫn chiếm dung lượng trên filesystem. Vì vậy, khi dùng memory mapping, cần theo dõi:

- Kích thước file và tổng bytes đang map.
- Số mapping và số file descriptor.
- RSS/PSS và page fault.
- File system free space.
- Vòng đời `MappedByteBuffer`/segment và khả năng unmap theo JDK/API.

Không cộng virtual address size trực tiếp với RSS để tính RAM. Không giả định map file lớn là miễn phí vì chỉ chạm một phần trang; workload có thể chạm toàn bộ mapping và gây áp lực page cache/RSS.

### 8.2. Vòng đời mapping

`MappedByteBuffer` được trả về từ `FileChannel.map()` và mapping thường được quản lý theo vòng đời buffer/JVM. API truyền thống không cung cấp một `close()` portable trực tiếp trên `MappedByteBuffer` để unmap ngay lập tức. Việc dựa vào GC để unmap có thể làm file handle/mapping tồn tại lâu hơn mong muốn.

JDK mới có các API Foreign Function & Memory/`MemorySegment` với scope rõ ràng cho một số kiểu mapping, nhưng cần chọn API theo JDK và contract. Không dùng reflection vào API nội bộ để ép unmap. Trên một số hệ điều hành, xóa hoặc thay thế file đang được map có semantics khác nhau; trên Windows, mapping còn hoạt động có thể ngăn xóa file.

### 8.3. Giới hạn mapping

- Đặt max file size được map.
- Giới hạn số mapping/file đồng thời.
- Không map một file lớn cho mọi request nếu có thể dùng streaming.
- Đóng `FileChannel` theo ownership và không giữ mapping vô hạn.
- Theo dõi page fault, RSS/PSS và disk usage.
- Kiểm thử delete/rename trên đúng OS triển khai.

## 9. Container ephemeral storage và tmpfs

Trong container, file ghi vào writable layer, `emptyDir` hoặc volume có thể tiêu thụ ephemeral storage. `emptyDir` mặc định thường nằm trên node filesystem; nếu đặt `medium: Memory`, dữ liệu nằm trong tmpfs và được tính vào memory usage theo cấu hình Kubernetes.

Các điểm cần xác nhận khi triển khai:

- Request/limit ephemeral storage của container/pod.
- Size limit của `emptyDir` nếu có.
- Volume mount mà staging directory thực sự sử dụng.
- Dữ liệu tạm có bị ghi vào writable layer ngoài dự kiến không.
- Log và file crash dump có cùng dùng ephemeral storage không.
- `tmpfs` có làm tăng memory pressure và OOM risk không.

Không giả định `/tmp` luôn là disk riêng hoặc luôn có dung lượng lớn. Trong một số image/container, `/tmp` nằm trên writable layer hoặc tmpfs. Hãy xác minh mount thực tế trong môi trường chạy.

## 10. Xử lý khi hết dung lượng hoặc không tạo được file

### 10.1. Các lỗi thường gặp

| Lỗi/tình huống | Nguyên nhân có thể | Phản ứng phù hợp |
|---|---|---|
| `No space left on device` (`ENOSPC`) | Hết block hoặc inode | Dừng ghi, cleanup temp, báo storage capacity exhausted |
| `FileSystemException: Disk quota exceeded` | Vượt quota user/project/volume | Từ chối hoặc retry sau khi quota được giải phóng |
| `Too many open files` | Cạn FD limit | Đóng resource, kiểm tra leak và concurrency |
| Permission denied | Quyền directory/file không đúng | Báo lỗi cấu hình/quyền; không retry vô hạn |
| Read-only file system | Volume chuyển read-only hoặc mount lỗi | Ngừng ghi và báo vận hành |
| Atomic move unsupported | Filesystem/provider không hỗ trợ | Giữ file staging hoặc dùng fallback đã được chấp thuận rõ |
| Client disconnect | Request bị hủy giữa upload/download | Dừng I/O, đóng resource, xóa partial file và release reservation |
| Process/container crash | `finally` không chạy | Janitor và reconciliation sau restart |

### 10.2. Không retry ghi vô hạn khi ENOSPC

Retry ngay trên cùng volume khi đã hết dung lượng thường chỉ tạo thêm tải và log. Khi gặp ENOSPC:

1. Ngừng ghi chunk mới.
2. Đóng stream/channel.
3. Xóa file tạm không hoàn chỉnh nếu có thể.
4. Release reservation sau khi cleanup đã xử lý.
5. Ghi metric/log có request ID và volume ID.
6. Trả lỗi phù hợp hoặc đưa job về trạng thái retry có backoff nếu capacity có thể phục hồi.

Không xóa dữ liệu người dùng khác để giải phóng chỗ trừ khi có chính sách retention/eviction rõ ràng và owner có quyền.

## 11. Đo lường và cảnh báo

Các metric nên theo dõi theo volume, tenant và service:

| Metric | Mục đích |
|---|---|
| Usable bytes/free bytes | Dung lượng volume còn khả dụng |
| Safety reserve bytes | Phần dung lượng không cho workload sử dụng |
| Reserved bytes | Dung lượng đã hứa cho upload/job đang chạy |
| Committed bytes | Dung lượng đã sử dụng theo quota ledger |
| Temp bytes và temp file count | Quy mô dữ liệu trung gian |
| Oldest temp age | Phát hiện file mồ côi hoặc cleanup chậm |
| Inode available | Phát hiện cạn inode dù còn byte |
| Upload/download bytes | Lưu lượng thực tế và quota usage |
| Rejected by size/quota | Số request bị từ chối theo giới hạn |
| ENOSPC/quota errors | Lỗi storage capacity |
| Cleanup success/failure | Hiệu quả janitor và lỗi xóa |
| I/O latency/throughput | Tình trạng thiết bị và filesystem |
| Active file descriptors | Tài nguyên file/socket đang mở |

Đặt cảnh báo trước khi volume chạm 100%, dựa trên tốc độ tăng dung lượng và thời gian cần để cleanup/mở rộng. Theo dõi cả inode và byte; một workload tạo hàng triệu file nhỏ có thể cạn inode trước khi hết dung lượng.

### 11.1. Tính thời gian còn lại trước khi đầy

Nếu volume có usable bytes `U` và tốc độ tăng dung lượng trung bình `r` bytes/giây, ước lượng thời gian còn lại:

\[
T_{remaining}=\frac{U-R_{safety}}{r}
\]

Đây là ước lượng tuyến tính; burst hoặc workload theo batch có thể làm volume đầy nhanh hơn. Dùng rolling window và percentile cao của tốc độ tăng để đặt cảnh báo, không chỉ dùng trung bình dài hạn.

## 12. Ví dụ tính quota và concurrency upload

Giả sử staging volume có usable space 12 GiB. Vận hành giữ safety reserve 2 GiB cho log, metadata và cleanup. Service đang có 1 GiB reservation cho các upload khác. Tenant có quota 5 GiB, đã commit 3,5 GiB và đang reserve 0,5 GiB. Upload mới có max size 700 MiB.

Ngân sách volume còn có thể nhận:

\[
C_{volume}=12-2-1=9\ GiB
\]

Ngân sách tenant còn có thể nhận:

\[
C_{tenant}=5-3.5-0.5=1\ GiB
\]

Upload 700 MiB có thể được nhận theo hai ngân sách trên, nếu service quota và các giới hạn khác cũng cho phép. Sau khi reserve 700 MiB, một upload khác của cùng tenant không thể dùng lại phần capacity đó.

Nếu upload thực tế chỉ 420 MiB, khi commit phải chuyển 420 MiB thành committed usage và trả 280 MiB reservation dư. Khi file bị xóa theo retention, quota ledger giảm committed usage sau khi xóa thành công hoặc theo một protocol reconciliation có thể phục hồi.

Số liệu chỉ minh họa. Trong triển khai, dùng byte integer (ví dụ `long`) thay vì số GiB dạng floating point; thống nhất đơn vị MiB/GiB và tránh làm tròn xuống khi kiểm tra giới hạn.

## 13. Kiểm thử giới hạn và cleanup

Một bộ kiểm thử nên bao gồm:

1. Upload nhỏ hơn, đúng bằng và lớn hơn max bytes.
2. Upload có `Content-Length`, không có `Content-Length` và chunked transfer.
3. Multipart với quá nhiều part hoặc một part quá lớn.
4. Nhiều upload đồng thời cùng tenant và khác tenant.
5. Reservation thất bại khi volume/quota gần đầy.
6. Disk đầy giữa lúc đang ghi và inode exhaustion.
7. Client disconnect/cancel giữa chunk.
8. Process crash sau khi tạo temp, sau khi ghi xong hoặc giữa publish và quota commit.
9. Download client disconnect và range header bất hợp lệ.
10. Archive có expansion ratio lớn, entry quá nhiều hoặc path traversal.
11. Cleanup janitor chạy đồng thời với worker đang active.
12. Atomic move không được filesystem hỗ trợ.
13. Temp file quá TTL và reservation hết lease.
14. File mapping còn hoạt động khi thử xóa/rename trên OS đích.

Sau test, xác nhận không còn file tạm ngoài dự kiến, quota ledger khớp với file thực tế, reservation không bị rò rỉ, FD count trở về baseline và volume còn safety reserve.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ tin Content-Length | Request không có length hoặc khai báo sai vượt giới hạn | Đếm byte thực tế trong stream |
| Chỉ gọi `getUsableSpace()` trước khi ghi | Nhiều request cùng nhận một capacity snapshot | Reservation nguyên tử và safety reserve |
| Chỉ giới hạn từng file | Tổng quota tenant/service vẫn bị vượt | Quota tổng và in-flight reservation |
| Dùng `/tmp` không kiểm tra mount | Ghi vào tmpfs/writable layer ngoài dự kiến | Xác minh volume và giới hạn thực tế |
| Ghi trực tiếp file đích | Consumer thấy file upload dở | Staging file rồi publish sau validation |
| Không cleanup khi cancel/crash | Temp file mồ côi làm đầy volume | Finally, janitor, TTL và reconciliation |
| Chỉ giới hạn file nén đầu vào | Giải nén tạo output rất lớn | Đếm expanded bytes, entries và ratio |
| Queue export không giới hạn | Nhiều file trung gian cùng chiếm disk | Bounded admission và export quota |
| Cleanup theo tuổi file đơn thuần | Xóa file worker khác đang dùng | Lease/owner/state trước khi xóa |
| Chỉ theo dõi byte, bỏ qua inode | Không tạo được file dù disk còn trống | Theo dõi inode và file count |
| Map file lớn cho mọi request | Tăng mapping/page cache/RSS và FD | Giới hạn mapping, cân nhắc streaming |
| Retry ENOSPC liên tục | Tăng tải khi volume đã đầy | Dừng, cleanup, backoff và cảnh báo |

## 15. Checklist thiết kế dung lượng upload, download và intermediate

Trước khi đưa luồng xử lý vào production, hãy xác nhận:

1. Max bytes cho request, file, part, record và output đã được định nghĩa chưa?
2. Byte thực tế có được đếm trong lúc streaming không?
3. Có giới hạn tổng quota theo user/tenant/service/volume không?
4. Có reservation nguyên tử cho upload/job đang chạy không?
5. Reservation có lease, owner ID, commit/release idempotent và recovery không?
6. Có safety reserve cho log, metadata và process khác không?
7. Temp directory nằm trên volume đã được xác minh và có quota không?
8. File upload được staging rồi publish sau khi hoàn tất/validate chưa?
9. Có xử lý atomic move unsupported và crash giữa publish/quota commit không?
10. Download/export có giới hạn output, concurrency và thời gian giữ file không?
11. Decompression/transform có giới hạn expanded bytes, entries và thời gian không?
12. Cleanup có owner, TTL, lease và janitor an toàn không?
13. Có theo dõi inode, temp bytes, oldest temp age, ENOSPC và cleanup failures không?
14. File descriptor, memory mapping và direct buffer có lifecycle rõ không?
15. Đã kiểm thử disk full, client disconnect, crash, concurrency và quota race chưa?

## Kết luận

Giới hạn dung lượng upload, download và dữ liệu trung gian không thể chỉ dựa vào một con số max request. Cần kiểm tra byte thực tế khi stream, reserve capacity trước khi ghi, áp quota theo tenant/service/volume, giới hạn số file và dữ liệu sau giải nén, đồng thời giữ safety reserve cho hệ thống.

Ghi upload vào file tạm rồi publish sau khi hoàn tất; cleanup file và reservation trong mọi đường lỗi; dùng janitor có owner/lease để xử lý crash; stream download theo khối; giới hạn output và dữ liệu trung gian; theo dõi cả bytes, inode, file descriptor và memory mapping. Khi hết capacity, dừng nhận việc mới và backpressure thay vì retry ghi vô hạn. Các giới hạn này giúp storage không bị một request, tenant hoặc burst đồng thời làm cạn.
