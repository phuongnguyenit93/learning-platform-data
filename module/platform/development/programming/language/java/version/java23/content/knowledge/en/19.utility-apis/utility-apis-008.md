# Không coi `WatchService` là nhật ký sự kiện bảo đảm đầy đủ

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích `WatchService` là cơ chế thông báo thay đổi best-effort, không phải nhật ký lưu lại mọi thao tác trên file system.
- Hiểu cách `WatchKey` được queue, giữ trạng thái signalled và reset sau khi xử lý.
- Diễn giải đúng `WatchEvent.count()` và hiện tượng coalescing của event.
- Phát hiện `OVERFLOW` và thực hiện rescan để đồng bộ lại trạng thái thực tế.
- Nhận biết khác biệt về thời điểm, thứ tự và khả năng phát hiện event giữa các provider và file system.
- Thiết kế rescan định kỳ, polling hoặc journal riêng khi yêu cầu nghiệp vụ cần tính đầy đủ.
- Tránh xử lý một event như bằng chứng rằng file đã sẵn sàng hoặc một thao tác ghi đã hoàn tất.

## `WatchService` dùng để thông báo thay đổi

`java.nio.file.WatchService` cho phép đăng ký một đối tượng `Watchable`, thường là thư mục, để nhận thông báo khi file system phát hiện thay đổi. Các loại event chuẩn gồm:

- `ENTRY_CREATE`: một entry được tạo hoặc được đổi tên vào thư mục đang theo dõi.
- `ENTRY_DELETE`: một entry bị xóa hoặc được đổi tên ra khỏi thư mục.
- `ENTRY_MODIFY`: một entry được sửa đổi.
- `OVERFLOW`: có thể đã có event bị mất hoặc bị loại bỏ.

`WatchService` phù hợp để đánh thức ứng dụng khi có khả năng trạng thái thư mục đã thay đổi, ví dụ cập nhật giao diện file manager, kích hoạt đồng bộ hoặc đưa một file vào hàng đợi xử lý.

Tuy nhiên, Javadoc Java SE 27 nêu rõ file system có thể phát event nhanh hơn tốc độ consumer xử lý; provider có thể giới hạn số event được tích lũy, gộp các event lặp lại, phát event trễ hoặc không phát hiện một số thay đổi. Chi tiết phát hiện, thời điểm và thứ tự event phụ thuộc implementation. Vì vậy, **không dùng `WatchService` làm audit log, message queue hoặc nguồn dữ liệu duy nhất để bảo đảm không bỏ sót mọi thao tác file**.

## Cách `WatchService`, `WatchKey` và `WatchEvent` phối hợp

Một thư mục được đăng ký với watch service bằng `Path.register(...)`. Kết quả là một `WatchKey` đại diện cho đăng ký đó. Khi provider phát hiện thay đổi, key được đánh dấu signalled và đưa vào hàng đợi của `WatchService` nếu key chưa ở trạng thái signalled.

Consumer gọi `take()` hoặc `poll()` để lấy key, sau đó gọi `pollEvents()` để lấy các event đã tích lũy. Sau khi xử lý event, consumer gọi `reset()` để đưa key về trạng thái sẵn sàng nhận thông báo tiếp theo.

```mermaid
flowchart TD
    A[Đăng ký Path với WatchService] --> B[WatchKey ở trạng thái ready]
    B --> C[Provider phát hiện thay đổi]
    C --> D[Key được đánh dấu signalled]
    D --> E[Key được queue nếu chưa signalled]
    E --> F[Consumer gọi take hoặc poll]
    F --> G[WatchKey.pollEvents lấy event đang chờ]
    G --> H[Xử lý event hoặc lên lịch reconcile]
    H --> I[WatchKey.reset]
    I -->|Còn hợp lệ| B
    I -->|Không còn hợp lệ| J[Đăng ký lại hoặc ngừng theo dõi]
```

Một điểm quan trọng: trong khi key đang signalled, các thay đổi mới vẫn có thể được tích lũy, nhưng key không được đưa lại vào queue cho đến khi được reset. Vì vậy, key trong queue không tương ứng một-một với thao tác tạo, sửa hoặc xóa file. `pollEvents()` trả về tất cả event hiện đang tích lũy cho key và loại chúng khỏi hàng chờ của key.

## Event coalescing và ý nghĩa của `count()`

`WatchEvent` có ba thông tin chính:

- `kind()`: loại event.
- `context()`: context liên quan, thường là `Path` tương đối so với thư mục đã đăng ký.
- `count()`: số lần event cùng loại được quan sát và biểu diễn trong event đó.

API cho phép biểu diễn các event lặp lại một cách gọn hơn. Khi `count()` lớn hơn 1, event là một repeated event. Ví dụ, một file có thể bị ghi nhiều lần trước khi consumer lấy event; provider có thể biểu diễn thông báo lặp lại bằng một event có count lớn hơn 1.

| Loại event | Quy tắc `count()` theo JDK 27 |
|---|---|
| `ENTRY_CREATE` | Luôn bằng `1`. |
| `ENTRY_DELETE` | Luôn bằng `1`. |
| `ENTRY_MODIFY` | Có thể bằng `1` hoặc lớn hơn `1`. |
| `OVERFLOW` | Có thể lớn hơn `1`; context phụ thuộc implementation và có thể là `null`. |

Không diễn giải `count()` là số lần ghi vật lý, số lần gọi `Files.write`, số transaction hoặc số thay đổi đã xảy ra chắc chắn. Đây là số lần event được provider quan sát và biểu diễn trong notification. Những thay đổi không được phát hiện hoặc đã bị loại bỏ không thể khôi phục bằng cách cộng các giá trị count.

Ví dụ xử lý count để chẩn đoán:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    System.out.printf("kind=%s, count=%d, context=%s%n",
            event.kind(), event.count(), event.context());
}
```

Đoạn mã này hữu ích khi quan sát hành vi provider. Không dùng count để quyết định số lần chạy một nghiệp vụ không idempotent, chẳng hạn trừ tiền, gửi email hoặc ghi nhận một giao dịch.

## `OVERFLOW` nghĩa là có thể đã mất event

`StandardWatchEventKinds.OVERFLOW` là event đặc biệt báo rằng event có thể đã bị mất hoặc bị loại bỏ. `context()` của event này phụ thuộc implementation và có thể là `null`; `count()` có thể lớn hơn 1.

Khi nhận `OVERFLOW`, consumer không thể biết chính xác file nào đã thay đổi hoặc có bao nhiêu thao tác bị bỏ sót. Cách xử lý đúng là xem notification như tín hiệu rằng trạng thái đã biết có thể không còn chính xác, rồi **quét lại đối tượng đang theo dõi để dựng lại trạng thái thực tế**.

Ví dụ:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
        reconcileDirectory(watchedDirectory);
        continue;
    }

    Path relativePath = (Path) event.context();
    Path affectedPath = watchedDirectory.resolve(relativePath);
    scheduleReconciliation(affectedPath);
}
```

`reconcileDirectory` và `scheduleReconciliation` là hàm nghiệp vụ của ứng dụng. Khi `OVERFLOW` xuất hiện, nên quét toàn bộ thư mục đã đăng ký (hoặc phạm vi cây thư mục tương ứng), không chỉ cố xử lý event có context vì context có thể là `null`.

Javadoc JDK 27 có implementation note rằng các implementation `WatchService` của JDK đệm tối đa 512 event đang chờ cho mỗi watchable đã đăng ký; khi vượt giới hạn, event đang chờ bị loại bỏ và `OVERFLOW` được đưa vào queue. System property `jdk.nio.file.WatchService.maxEventsPerPoll` có thể thay đổi giới hạn mặc định bằng một số nguyên dương. Đây là chi tiết implementation của JDK, không phải bảo đảm portable của API và không thay thế rescan. Tăng buffer chỉ có thể giảm nguy cơ overflow trong một số workload; nó không biến WatchService thành nhật ký đầy đủ.

## Khác biệt giữa provider và nền tảng

Javadoc JDK 27 mô tả implementation có thể ánh xạ trực tiếp sang cơ chế thông báo native của hệ điều hành khi có sẵn, hoặc dùng cơ chế đơn giản như polling khi không có native facility phù hợp. Vì vậy, các chi tiết sau phụ thuộc provider và nền tảng:

- Thời điểm event được phát so với lúc thao tác file xảy ra.
- Event có được gộp hay phát thành nhiều event hay không.
- Thứ tự event có được giữ nguyên hay không.
- File tồn tại rất ngắn có được phát hiện hay không.
- Thay đổi trên file system từ xa có được quan sát hay không.
- Việc đăng ký, modifier và số lượng watch có giới hạn ra sao.

Ví dụ được nêu trong Javadoc: một lần sửa file có thể tạo một `ENTRY_MODIFY` ở implementation này nhưng nhiều event ở implementation khác. File được tạo rồi xóa rất nhanh có thể không được implementation dùng polling phát hiện. Thay đổi trên hệ thống file từ xa cũng không bắt buộc phải được phát hiện.

`FileSystem.newWatchService()` là optional operation. Với default file system provider, phương thức được hỗ trợ; provider khác có thể ném `UnsupportedOperationException`. Nếu ứng dụng dùng ZIP file system, cloud/object-store provider hoặc provider tùy biến, hãy kiểm tra khả năng hỗ trợ và hợp đồng của provider cụ thể.

Không viết logic dựa trên giả định Linux luôn phát một chuỗi event nhất định, Windows luôn giữ một thứ tự cụ thể hoặc macOS luôn có cùng số lượng notification. Hãy kiểm thử trên đúng OS, filesystem, container mount và provider triển khai.

## Event không bảo đảm file đã ghi xong

Javadoc `WatchService` cảnh báo rằng khi nhận event báo file được sửa đổi, không có bảo đảm chương trình tạo hoặc sửa file đã hoàn tất thao tác. Consumer có thể nhận `ENTRY_MODIFY` trong lúc writer vẫn đang ghi dữ liệu.

Vì vậy, tránh mở file và parse ngay lập tức chỉ vì vừa nhận `ENTRY_CREATE` hoặc `ENTRY_MODIFY`. Consumer có thể đọc phải file chưa đầy đủ, nhận lỗi định dạng hoặc xử lý dữ liệu dở dang.

Nếu kiểm soát được producer, một mẫu phổ biến là ghi vào file tạm, flush/close file, sau đó move sang tên chính thức. Có thể yêu cầu `StandardCopyOption.ATOMIC_MOVE` nếu filesystem hỗ trợ:

```java
Path temporary = directory.resolve("report-001.tmp");
Path ready = directory.resolve("report-001.csv");

writeCompleteReport(temporary);

Files.move(temporary, ready, StandardCopyOption.ATOMIC_MOVE);
```

`writeCompleteReport` đại diện cho bước ghi và đóng file hoàn chỉnh; ví dụ giả định tên đích chưa tồn tại. `ATOMIC_MOVE` là tùy chọn phụ thuộc filesystem; nếu không được hỗ trợ, thao tác có thể ném `AtomicMoveNotSupportedException`. Khi chỉ định `ATOMIC_MOVE`, các tùy chọn move khác bị bỏ qua và cách xử lý nếu target đã tồn tại phụ thuộc implementation. Khi không thể dùng atomic move, cần một giao thức hoàn tất riêng như ready marker, manifest có checksum, lock hoặc trạng thái trong database. Consumer vẫn nên xác thực nội dung trước khi commit kết quả xử lý.

Nếu producer là chương trình bên ngoài mà ứng dụng không kiểm soát, có thể debounce và thử đọc lại sau một khoảng thời gian, kiểm tra size/mtime ổn định hoặc dùng lock giao tiếp nếu hai bên hỗ trợ. Những cách này chỉ giảm race condition, không chứng minh tuyệt đối rằng writer đã hoàn tất. Một giao thức producer-consumer rõ ràng đáng tin cậy hơn.

## Xử lý key đúng cách

Mẫu cơ bản theo API:

```java
try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
    directory.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_DELETE,
        StandardWatchEventKinds.ENTRY_MODIFY
    );

    while (!Thread.currentThread().isInterrupted()) {
        WatchKey signalledKey = watcher.take();
        boolean overflow = false;

        for (WatchEvent<?> event : signalledKey.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                overflow = true;
                continue;
            }

            Path relative = (Path) event.context();
            Path affected = directory.resolve(relative);
            scheduleReconciliation(affected);
        }

        boolean valid = signalledKey.reset();

        if (!valid) {
            // Thư mục không còn được theo dõi hoặc key đã bị hủy.
            break;
        }

        if (overflow) {
            scheduleFullRescan(directory);
        }
    }
}
```

Trong ứng dụng thật, cần xử lý `InterruptedException` từ `take()`, đóng WatchService khi dừng và xác định chính sách khi key không còn hợp lệ. Các hàm `scheduleReconciliation` và `scheduleFullRescan` nên đưa công việc nặng sang executor; tránh thực hiện xử lý file lâu ngay trong vòng lặp nhận event. Nếu consumer xử lý quá chậm, event có thể tích lũy và gây `OVERFLOW`.

`reset()` phải được gọi sau khi các event của key đã được xử lý hoặc đã được chuyển an toàn vào hàng đợi xử lý của ứng dụng. Nếu có nhiều consumer lấy key từ cùng WatchService, cần bảo đảm chỉ một consumer xử lý event của một watchable tại một thời điểm và chỉ reset sau khi xử lý xong. Nếu `reset()` trả về `false`, key đã không còn hợp lệ; ứng dụng cần ngừng theo dõi hoặc đăng ký lại đối tượng thích hợp.

## Rescan và polling để khôi phục trạng thái

Khi cần đồng bộ trạng thái file, nên coi event là gợi ý để biết lúc nào cần reconcile. Một thiết kế phổ biến là kết hợp event-driven notification với full scan định kỳ.

### 1. Lưu snapshot trạng thái hiện tại

Ứng dụng giữ một snapshot theo dõi các file cần quan tâm, chẳng hạn relative path, file key, size, last-modified time và checksum nếu yêu cầu cần phát hiện thay đổi nội dung. Snapshot là trạng thái ứng dụng đã quan sát, không phải nhật ký thao tác.

### 2. Dùng event để kích hoạt reconciliation sớm

Khi nhận create/delete/modify, đánh dấu path hoặc thư mục cần kiểm tra lại. Có thể gộp nhiều notification cùng một path thành một công việc reconcile vì mục tiêu là đồng bộ trạng thái cuối cùng, không xử lý từng notification như một transaction riêng.

### 3. Khi `OVERFLOW`, rescan toàn bộ phạm vi liên quan

Đọc lại thư mục hoặc cây thư mục, so sánh với snapshot và cập nhật trạng thái. Nếu cần, tạo công việc xử lý cho file mới hoặc file đã thay đổi; xóa trạng thái của file không còn tồn tại.

### 4. Rescan định kỳ kể cả khi không thấy `OVERFLOW`

Do khả năng phát hiện phụ thuộc provider và file system, một số thay đổi có thể không được quan sát mà không có tín hiệu overflow tương ứng. Với yêu cầu đồng bộ dài hạn, hãy chạy full scan định kỳ hoặc incremental scan có checkpoint độc lập.

### 5. Xử lý race trong lúc scan

Đăng ký thư mục trước khi bắt đầu scan để giảm khoảng trống không quan sát; sau scan, xử lý các key/event đã tích lũy và chạy một lượt reconcile nữa nếu cần. Với cây thư mục đệ quy, phải đăng ký từng thư mục hiện có; khi phát hiện thư mục mới, đăng ký thư mục đó và scan nội dung của nó. Một file được tạo bên trong thư mục mới trước khi thư mục được đăng ký có thể không tạo event riêng cho consumer, nên scan thư mục mới là bước cần thiết.

Sơ đồ luồng:

```mermaid
flowchart TD
    A[Khởi động watcher] --> B[Đăng ký thư mục]
    B --> C[Full scan tạo snapshot]
    C --> D[Nhận WatchKey và pollEvents]
    D --> E{Có OVERFLOW?}
    E -->|Có| F[Full rescan phạm vi theo dõi]
    E -->|Không| G[Đánh dấu path cần reconcile]
    F --> H[Cập nhật snapshot và xử lý idempotent]
    G --> H
    H --> I[Reset WatchKey]
    I --> J[Đến lịch rescan định kỳ?]
    J -->|Có| F
    J -->|Không| D
```

Rescan có thể tốn I/O và CPU khi thư mục rất lớn. Có thể phân trang, so sánh metadata, giới hạn concurrency và chỉ tính checksum cho file cần thiết. Nhưng không bỏ rescan chỉ vì muốn tiết kiệm tài nguyên nếu yêu cầu nghiệp vụ là phát hiện mọi trạng thái thay đổi.

## Khi cần đầy đủ từng sự kiện: dùng journal riêng

Có những bài toán cần biết chính xác mỗi thao tác đã xảy ra, ví dụ:

- Mỗi file upload tương ứng một hồ sơ cần xử lý đúng một lần theo nghiệp vụ.
- Hệ thống kiểm toán cần lưu ai tạo, sửa hoặc xóa dữ liệu và thời điểm thực hiện.
- Pipeline cần đảm bảo không bỏ sót lệnh import, kể cả khi watcher hoặc service restart.
- Hệ thống đồng bộ cần replay lại các thay đổi sau khi consumer bị gián đoạn.

`WatchService` không cung cấp sequence number bền vững, cursor để đọc lại event đã mất, hoặc cơ chế xác nhận consumer đã xử lý transaction. Khi cần các đặc tính đó, hãy thiết kế một nguồn sự kiện bền vững độc lập:

- **Application journal hoặc database outbox:** producer ghi một record có ID/sequence, loại thao tác, đối tượng và trạng thái xử lý trong transaction nghiệp vụ phù hợp.
- **Message broker bền vững:** dùng offset/acknowledgement, retention và retry theo hợp đồng của broker.
- **Manifest hoặc ready marker:** producer tạo metadata hoàn tất sau khi ghi file; consumer đọc manifest và xác minh checksum.
- **Native filesystem journal:** nếu cần quan sát mọi thay đổi do nhiều chương trình tạo ra, có thể dùng API journal riêng của hệ điều hành/filesystem, nhưng đây là giải pháp phụ thuộc nền tảng, quyền truy cập và retention; không có API Java WatchService portable thay thế nó.

Một kiến trúc thực tế có thể kết hợp journal làm nguồn sự thật và WatchService làm cơ chế đánh thức consumer:

```mermaid
flowchart LR
    A[Producer] --> B[Durable journal / outbox]
    A --> C[File system]
    C --> D[WatchService notification]
    D --> E[Wake consumer]
    B --> F[Consumer đọc từ checkpoint]
    E --> F
    F --> G[Idempotent processing]
    G --> H[Commit checkpoint / acknowledgement]
```

Nếu producer không thể ghi journal cùng transaction với thay đổi file, cần xác định rõ khoảng lỗi giữa hai thao tác và cơ chế reconciliation. Không thể tự động đạt atomicity giữa database và filesystem chỉ bằng cách thêm một WatchService.

## Các giới hạn và tình huống cần nhớ

| Tình huống | Hành vi hoặc giới hạn | Thiết kế phù hợp |
|---|---|---|
| Một file bị sửa nhiều lần nhanh | Có thể nhận một event hoặc nhiều event; `count()` có thể lớn hơn 1. | Reconcile trạng thái cuối; không coi count là số transaction. |
| Consumer xử lý chậm | Key vẫn signalled; event tiếp tục tích lũy; buffer có thể tràn. | Giữ vòng lặp nhận event nhẹ, dispatch công việc và rescan khi overflow. |
| Event buffer vượt giới hạn | Provider có thể loại event và phát `OVERFLOW`. | Full rescan phạm vi đã đăng ký. |
| File được tạo rồi xóa rất nhanh | Provider dùng polling có thể không quan sát được. | Journal hoặc giao thức producer bền vững nếu cần ghi nhận thao tác. |
| File trên remote filesystem | Provider không bắt buộc phát hiện thay đổi từ xa. | Polling/rescan hoặc API của hệ thống lưu trữ. |
| Rename | Có thể được biểu diễn như entry rời thư mục và entry vào thư mục; thứ tự không được bảo đảm portable. | Reconcile path hoặc snapshot; không suy ra rename transaction từ một cặp event. |
| Thư mục bị xóa hoặc đổi tên | Key có thể bị hủy hoặc path cũ không còn hợp lệ; việc tự hủy key phụ thuộc implementation. | Kiểm tra `reset()`/`isValid()`, đăng ký lại theo cây thư mục hiện tại. |
| Provider không hỗ trợ watch | `newWatchService()` có thể là optional operation và ném `UnsupportedOperationException`. | Fallback sang polling hoặc provider khác đã kiểm tra hợp đồng. |

## Lỗi thường gặp

- **Coi mỗi event là một thao tác nghiệp vụ:** event có thể được gộp, lặp hoặc bị mất. Dùng journal nếu cần từng thao tác.
- **Coi `count()` là số lần file được ghi chính xác:** count chỉ mô tả event lặp được provider quan sát và biểu diễn.
- **Bỏ qua `OVERFLOW`:** trạng thái nội bộ có thể đã lệch; cần rescan để đồng bộ.
- **Chờ `OVERFLOW` mới rescan:** provider hoặc filesystem có thể bỏ sót thay đổi mà không phát hiện được. Dùng rescan định kỳ khi cần đồng bộ dài hạn.
- **Giả định event được phát theo đúng thứ tự thao tác:** thứ tự là implementation-specific. Reconcile trạng thái thực tế thay vì xây dựng state machine dựa trên thứ tự event không được bảo đảm.
- **Đọc file ngay khi nhận `ENTRY_CREATE` hoặc `ENTRY_MODIFY`:** writer có thể vẫn đang ghi. Dùng giao thức hoàn tất và xác minh nội dung.
- **Quên `WatchKey.reset()`:** key vẫn ở trạng thái signalled và có thể không được queue lại cho event tiếp theo.
- **Xử lý file quá lâu trước khi reset:** event tích lũy lâu hơn và tăng nguy cơ overflow. Dispatch công việc nặng sang executor.
- **Theo dõi đệ quy chỉ bằng cách register root:** WatchService không tự động đăng ký mọi thư mục con mới. Phải register từng thư mục và scan thư mục vừa tạo.
- **Dựa vào hành vi một hệ điều hành:** provider khác nhau có thể có timing, ordering, coalescing và khả năng phát hiện khác nhau.
- **Tăng buffer rồi coi là bảo đảm đầy đủ:** `jdk.nio.file.WatchService.maxEventsPerPoll` là implementation detail của JDK, không thay thế journal hoặc reconciliation.

## Kết luận

`WatchService` là cơ chế notification best-effort giúp ứng dụng phản ứng nhanh khi file system có thay đổi. `WatchKey` có thể chỉ được queue một lần trong lúc signalled, các event lặp có thể được coalesce và `count()` không phải số thao tác nghiệp vụ chính xác. `OVERFLOW` báo rằng event có thể đã mất; provider còn khác nhau về timing, ordering, polling fallback và khả năng theo dõi filesystem từ xa. Vì vậy, hãy dùng event để kích hoạt reconciliation, rescan khi overflow và định kỳ nếu cần đồng bộ trạng thái. Nếu yêu cầu phải ghi nhận đầy đủ từng thao tác hoặc replay sau restart, hãy dùng journal bền vững, outbox, broker hoặc API filesystem đặc thù; không dùng WatchService làm nguồn sự thật duy nhất.

## Tài liệu tham khảo

- [Java SE 27 API — `WatchService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html) — giới hạn event, `OVERFLOW`, platform dependencies, timing, ordering, remote filesystem và implementation note về buffer của JDK.
- [Java SE 27 API — `WatchKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html) — trạng thái signalled, queue, `pollEvents()`, `reset()` và hủy registration.
- [Java SE 27 API — `WatchEvent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html) — `kind()`, `count()`, `context()` và repeated events.
- [Java SE 27 API — `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html) — `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY` và `OVERFLOW`.
- [Java SE 27 API — `FileSystem.newWatchService()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html#newWatchService()) — tạo WatchService và khả năng operation không được provider hỗ trợ.
- [Java SE 27 API — `Path.register()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html#register(java.nio.file.WatchService,java.nio.file.WatchEvent.Kind...)) — đăng ký path với WatchService.
