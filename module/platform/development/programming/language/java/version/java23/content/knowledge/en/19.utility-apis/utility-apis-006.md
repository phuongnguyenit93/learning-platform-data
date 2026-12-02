# `WatchService.maxEventsPerPoll` và giới hạn bộ đệm

`WatchService` nhận biết thay đổi trong file system và thông báo cho ứng dụng qua `WatchKey` cùng `WatchEvent`. Khi file system phát sinh sự kiện nhanh hơn tốc độ ứng dụng lấy hoặc xử lý, implementation có thể giới hạn số event đang chờ. Nếu implementation phải loại bỏ event, nó thông báo bằng `StandardWatchEventKinds.OVERFLOW` để ứng dụng đối soát lại trạng thái thực tế.

Trong JDK 27, tài liệu `WatchService` ghi rõ các implementation của JDK mặc định buffer tối đa **512 pending events cho mỗi registered watchable object**. Có thể thay đổi giới hạn này bằng system property `jdk.nio.file.WatchService.maxEventsPerPoll`, với giá trị là số nguyên dương. Đây là **implementation note của JDK**, không phải một bảo đảm dung lượng chung cho mọi `WatchService` provider.

## 1. Trạng thái API và property

`WatchService`, `WatchKey`, `WatchEvent` và `StandardWatchEventKinds` là API Java SE ổn định từ Java 7. Chúng không phải incubator hay preview feature. System property `jdk.nio.file.WatchService.maxEventsPerPoll` được bổ sung trong JDK 23 theo thay đổi JDK-8330077 và vẫn được JDK 27 tài liệu hóa.

| Thành phần | Trạng thái | Phạm vi cam kết |
| --- | --- | --- |
| `WatchService`, `WatchKey`, `WatchEvent` | API Java SE ổn định | Hợp đồng công khai về đăng ký, nhận key, đọc event, reset và overflow. |
| `StandardWatchEventKinds.OVERFLOW` | API Java SE ổn định | Báo rằng event có thể đã mất hoặc bị loại bỏ. |
| Mức mặc định 512 pending events | JDK implementation note | Mô tả các implementation `WatchService` của JDK; không áp dụng bắt buộc cho provider khác. |
| `jdk.nio.file.WatchService.maxEventsPerPoll` | System property của JDK | Điều chỉnh giới hạn buffer trong implementation JDK hỗ trợ property này; không phải tham số của phương thức `WatchService`. |
| Native notification hoặc polling fallback | Phụ thuộc platform/provider | Thời điểm phát hiện, thứ tự và khả năng phát hiện event khác nhau giữa các môi trường. |

Tên `maxEventsPerPoll` dễ gây hiểu nhầm. Property này **không** đặt số lượng event mà một lần gọi `WatchService.poll()` trả về, cũng không giới hạn số `WatchKey` trong hàng đợi. Javadoc JDK 27 mô tả nó là giới hạn pending events cho mỗi watchable object đã đăng ký.

## 2. Phân biệt hàng đợi `WatchKey` và buffer `WatchEvent`

`WatchService` không xếp một key mới vào hàng đợi cho mỗi file event. Mỗi đối tượng được đăng ký có một `WatchKey`; khi phát hiện event, key chuyển sang trạng thái signalled và được đưa vào hàng đợi của service nếu nó chưa ở trạng thái đó.

Trong khi key vẫn signalled, các event tiếp theo được tích lũy trong key. Chúng không làm key được đưa vào hàng đợi thêm lần nữa. Consumer lấy key bằng `take()` hoặc `poll()`, rồi gọi `key.pollEvents()` để lấy và xóa toàn bộ event đang chờ của key đó.

```text
File system phát event cho thư mục
              |
              v
       WatchKey được signal
              |
              v
   Hàng đợi WatchService chứa key
       (mỗi key chỉ cần một lần)
              |
              v
        watcher.take()
              |
              v
      key.pollEvents()
              |
              v
    Xử lý batch WatchEvent
              |
              v
         key.reset()
          /       \
         /         \
  còn event chờ   không còn event
       |                |
       v                v
  key được queue    key về READY
  lại ngay
```

Do đó cần phân biệt hai loại queue/buffer:

| Thành phần | Chứa gì? | Vai trò |
| --- | --- | --- |
| Hàng đợi của `WatchService` | Các `WatchKey` đang signalled | Đánh thức consumer để xử lý một đối tượng được theo dõi. |
| Pending event list của mỗi key | Các `WatchEvent` đã phát hiện cho đối tượng đó | Giữ chi tiết event cho tới khi `pollEvents()` lấy ra. |
| Hàng đợi công việc của ứng dụng (nếu có) | Task do ứng dụng tự tạo từ event | Tách việc đọc event nhanh khỏi xử lý I/O hoặc business logic chậm. |

Giới hạn `maxEventsPerPoll` trong JDK áp dụng cho pending events của từng watchable object, không phải số key mà consumer có thể lấy trong một lần `take()`.

## 3. Mức 512 và cách đặt `maxEventsPerPoll`

Javadoc JDK 27 ghi rõ implementation của JDK buffer tối đa 512 pending events cho mỗi watchable object đã đăng ký. Khi vượt giới hạn, các pending events bị loại bỏ và một event `OVERFLOW` được đưa vào hàng đợi của key. Property cho phép điều chỉnh giới hạn đó bằng một số nguyên dương.

Đặt property khi khởi động JVM:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=4096 -jar app.jar
```

Trong ví dụ này, `4096` là giới hạn pending events được yêu cầu cho mỗi watchable object trong implementation JDK hỗ trợ property. Có thể cấu hình cùng cách khi chạy main class:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=2048 \
  -cp app.jar com.example.DirectoryWatcher
```

Lưu ý khi cấu hình:

- Giá trị phải parse được thành số nguyên dương. Không dùng `0`, số âm hoặc chuỗi không phải số nguyên.
- Property là cấu hình cấp JVM, không phải tham số cho từng lần `register()` hay từng lần `pollEvents()`.
- Đặt property trên command line của JVM chạy ứng dụng để implementation nhận được cấu hình từ lúc khởi động. Không thiết kế ứng dụng dựa trên việc thay đổi property sau khi WatchService/provider đã được khởi tạo; thời điểm implementation đọc property không phải hợp đồng API cho ứng dụng.
- Property chỉ điều chỉnh buffer của implementation JDK mô tả trong Javadoc. Provider bên thứ ba hoặc môi trường khác có thể có giới hạn riêng và không bắt buộc phải tuân theo property này.

Tăng từ 512 lên 2048 hoặc 4096 có thể giúp hấp thụ burst event lâu hơn trước khi JDK phát `OVERFLOW`. Tuy nhiên, giới hạn lớn hơn cũng có thể làm tăng bộ nhớ dùng cho pending events trên mỗi thư mục được đăng ký. Nếu theo dõi hàng nghìn thư mục, tổng chi phí có thể đáng kể.

Tăng buffer không làm consumer xử lý nhanh hơn, không tạo backpressure ngược về ứng dụng ghi file và không bảo đảm tránh mọi overflow. Native file notification facility có thể có giới hạn riêng; property này không cam kết thay đổi queue của kernel hay giới hạn của file system.

## 4. `OVERFLOW` có ý nghĩa gì?

`StandardWatchEventKinds.OVERFLOW` là event đặc biệt cho biết **event có thể đã bị mất hoặc loại bỏ**. Theo hợp đồng `WatchService`, khi implementation biết rằng nó loại bỏ event thì `pollEvents()` phải trả về một phần tử có kind là `OVERFLOW`.

Với implementation JDK được mô tả trong Javadoc, khi giới hạn pending events bị vượt:

1. Các pending events của watchable object bị loại bỏ.
2. Một event `OVERFLOW` được đưa vào hàng đợi của key.
3. Consumer dùng event này làm tín hiệu để kiểm tra lại trạng thái hiện tại của đối tượng, ví dụ quét lại toàn bộ thư mục.

`OVERFLOW` không phải một `ENTRY_CREATE`, `ENTRY_DELETE` hay `ENTRY_MODIFY` cụ thể. Không thể suy ra chính xác file nào đã thay đổi hoặc thứ tự những thay đổi bị mất từ event này.

Không nên kết luận mọi `OVERFLOW` đều do property `maxEventsPerPoll` đạt ngưỡng. Provider hoặc native notification facility có thể có giới hạn riêng; event chỉ cho biết consumer cần đối soát lại vì luồng thông báo có thể không còn đầy đủ.

Một số chi tiết của event:

- `event.kind()` là `StandardWatchEventKinds.OVERFLOW`.
- `event.context()` phụ thuộc implementation và có thể là `null`; không ép kiểu context của `OVERFLOW` thành `Path`.
- `event.count()` có thể lớn hơn `1`; không coi giá trị này là số file đã mất chính xác.
- `OVERFLOW` được đăng ký tự động; không cần truyền nó trong danh sách event của `Path.register(...)`.

## 5. `WatchEvent.count()` không phải nhật ký thay đổi đầy đủ

`WatchEvent` có `kind`, `context` và `count`. `count` cho biết số lần event được quan sát trong một event lặp. Ví dụ `ENTRY_MODIFY` có count từ 1 trở lên; `ENTRY_CREATE` và `ENTRY_DELETE` trong API chuẩn có count luôn bằng 1.

Event count hữu ích để biết một thay đổi cùng loại đã được gộp nhiều lần, nhưng không phải số lần ghi vật lý mà ứng dụng khác đã thực hiện. Provider có thể gộp hoặc phát nhiều event khác nhau cho một thao tác logic.

Ví dụ một chương trình ghi file theo nhiều chunk có thể tạo nhiều `ENTRY_MODIFY`; một lần rename có thể được biểu diễn thành create/delete; một số provider có thể gộp các thay đổi. Vì vậy, dùng event như tín hiệu “cần kiểm tra lại file” thay vì coi chúng là message log chính xác.

## 6. Mẫu xử lý key đúng thứ tự

Mẫu cơ bản là lấy key, đọc toàn bộ batch event, xử lý batch rồi gọi `reset()`:

Ví dụ sau theo dõi một thư mục duy nhất. `reconcileDirectory` là điểm móc để quét lại snapshot; phần tiếp theo cung cấp phần thân minh họa cho hàm này.

```java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

static void watchDirectory(Path directory) throws IOException, InterruptedException {
    try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
        WatchKey registeredKey = directory.register(
            watcher,
            StandardWatchEventKinds.ENTRY_CREATE,
            StandardWatchEventKinds.ENTRY_DELETE,
            StandardWatchEventKinds.ENTRY_MODIFY
        );

        while (registeredKey.isValid()) {
            WatchKey key = watcher.take();
            boolean overflow = false;

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                    overflow = true;
                    continue;
                }

                Path relative = (Path) event.context();
                Path changed = directory.resolve(relative);
                System.out.printf("%s: %s (count=%d)%n",
                    event.kind().name(), changed, event.count());
            }

            if (overflow) {
                reconcileDirectory(directory);
            }

            if (!key.reset()) {
                System.out.println("Watch registration is no longer valid");
                break;
            }
        }
    }
}

static void reconcileDirectory(Path directory) throws IOException {
    // Đọc trạng thái hiện tại của thư mục và cập nhật snapshot của ứng dụng.
}
```

Điểm quan trọng:

- Gọi `pollEvents()` để lấy và xóa tất cả event đang chờ của key.
- Xử lý `OVERFLOW` trước khi giả định mọi event khác trong batch là đầy đủ.
- Gọi `reset()` sau khi đã xử lý batch. Nếu trong lúc xử lý có event mới đến, `reset()` sẽ xếp key lại ngay.
- Kiểm tra giá trị boolean của `reset()`. `false` có nghĩa key không còn hợp lệ, ví dụ thư mục đã bị xóa hoặc WatchService đã đóng.

Nếu có nhiều thread lấy key, cần bảo đảm chỉ một thread xử lý event của cùng key tại một thời điểm. Không gọi `reset()` từ thread khác trước khi batch hiện tại được xử lý xong.

## 7. Khôi phục sau `OVERFLOW` bằng cách đối soát trạng thái

Sau `OVERFLOW`, event list không còn là nguồn sự thật đầy đủ. Cách phục hồi đáng tin cậy là đọc lại trạng thái hiện tại của watchable object và đồng bộ snapshot ứng dụng.

Với một thư mục, có thể thực hiện các bước:

1. Đánh dấu thư mục là `dirty` hoặc `needsRescan`.
2. Quét lại các entry hiện có bằng `Files.newDirectoryStream(...)`, `Files.list(...)` hoặc API phù hợp.
3. So sánh snapshot mới với snapshot đã lưu để phát hiện entry hiện có, entry bị xóa và metadata thay đổi.
4. Cập nhật snapshot theo trạng thái hiện tại.
5. Nếu event mới đến trong lúc quét, key sẽ được xếp lại sau `reset()`; xử lý batch tiếp theo và quét lại nếu tiếp tục thấy `OVERFLOW`.

Ví dụ hàm rescan:

```java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void reconcileDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
        for (Path entry : entries) {
            // Đọc metadata hoặc cập nhật snapshot cho entry hiện tại.
            System.out.println("Current entry: " + entry.getFileName());
        }
    }
}
```

Hàm minh họa chỉ liệt kê trạng thái hiện tại. Ứng dụng thực tế nên lưu snapshot hoặc metadata cần thiết để so sánh, xử lý file biến mất trong lúc scan và tránh giả định rằng thư mục không thay đổi khi đang quét.

Không cố tái tạo event đã mất bằng cách đọc `OVERFLOW.count()` hoặc context. `OVERFLOW` chỉ báo cần đối soát; nó không chứa danh sách những event bị bỏ.

## 8. Backpressure: giữ watcher thread nhẹ

`WatchService` không có API để yêu cầu tiến trình ghi file chậm lại khi consumer bận. Khi consumer không lấy và xử lý key đủ nhanh, pending event list có thể tăng cho tới khi implementation phát `OVERFLOW`.

Vì vậy, watcher thread nên làm công việc ngắn:

- Lấy key và gọi `pollEvents()` sớm.
- Phân loại event, chuẩn hóa đường dẫn và gộp các thay đổi lặp nếu nghiệp vụ cho phép.
- Chuyển batch sang worker queue có giới hạn.
- Gọi `reset()` sau khi batch đã được lấy và bàn giao an toàn.
- Nếu worker queue của ứng dụng đầy, đánh dấu thư mục cần rescan thay vì âm thầm bỏ batch.

Một queue không giới hạn chỉ chuyển vấn đề từ buffer của WatchService sang heap của ứng dụng. Khi producer nhanh hơn consumer trong thời gian dài, queue không giới hạn có thể làm bộ nhớ tăng liên tục.

Mẫu điều phối:

```text
WatchService
     |
     v
Watcher thread: take() + pollEvents()
     |
     +---- event batch ----> bounded application queue ----> workers
     |                              |
     |                              +-- queue full
     |                                      |
     |                                      v
     +------------------------------> mark directory dirty
                                            |
                                            v
                                      full rescan
```

Nếu ứng dụng bỏ event vì queue riêng đã đầy, cần tự đặt cờ rescan. `WatchService` không biết ứng dụng đã làm mất batch ở tầng business nên sẽ không tự phát `OVERFLOW` cho việc đó.

## 9. Gộp event và debounce

Một file có thể nhận nhiều `ENTRY_MODIFY` trong một khoảng thời gian ngắn. Nếu tác vụ đích là đọc lại file hoặc cập nhật index, thường không cần xử lý từng event riêng biệt.

Một số cách giảm tải:

- Gộp theo relative path, giữ một trạng thái “file cần kiểm tra”.
- Debounce trong worker/scheduler để đợi một khoảng ngắn trước khi đọc file, tránh đọc nhiều lần trong một đợt ghi liên tiếp.
- Với `ENTRY_CREATE`/`ENTRY_DELETE`, dùng trạng thái hiện tại của filesystem để quyết định entry còn tồn tại hay không; không giả định một event cũ luôn còn đúng khi worker xử lý.
- Với file được ghi theo nhiều bước, phối hợp với producer bằng atomic rename, marker hoàn tất hoặc giao thức lock phù hợp.

Không debounce bằng cách `Thread.sleep(...)` ngay trong watcher thread. Trong thời gian ngủ, thread không drain event; pending buffer có thể đầy nhanh hơn. Đưa việc debounce sang worker hoặc scheduler riêng.

## 10. `take()`, `poll()` và polling cadence của provider

Ba phương thức nhận key có hành vi khác nhau:

| Phương thức | Hành vi | Dùng khi |
| --- | --- | --- |
| `take()` | Chờ cho tới khi có key hoặc service bị đóng/thread bị interrupt. | Watch loop chạy liên tục, không cần kiểm tra theo chu kỳ. |
| `poll()` | Trả key kế tiếp nếu có, nếu không trả `null` ngay. | Khi ứng dụng đã có event loop riêng và muốn kiểm tra không chặn. |
| `poll(timeout, unit)` | Chờ tối đa thời gian chỉ định để lấy key; trả `null` nếu hết thời gian. | Khi cần kết hợp chờ event với việc kiểm tra shutdown hoặc công việc định kỳ. |

Các phương thức này quy định thời gian **consumer chờ key**, không cấu hình chu kỳ provider quét filesystem.

Provider có thể dùng native event facility của hệ điều hành hoặc dùng cơ chế polling định kỳ nếu native facility không có. Khi provider dùng polling, thời điểm phát hiện thay đổi phụ thuộc implementation; Javadoc không cam kết một chu kỳ cố định. File được tạo rồi xóa rất nhanh giữa hai lần scan có thể không được phát hiện. Thay đổi trên filesystem từ xa cũng không bắt buộc phải được phát hiện.

Không dùng vòng lặp `while (watcher.poll() == null) {}` bận CPU. Hãy dùng `take()` hoặc `poll(timeout, unit)`. Nếu nghiệp vụ cần kiểm tra toàn bộ thư mục định kỳ để chống mất sự kiện, hãy chạy lịch rescan riêng; đừng coi `poll(timeout)` là cách điều khiển chu kỳ scan bên dưới.

## 11. Khác biệt giữa các platform và provider

Javadoc JDK 27 nói rõ các chi tiết phát hiện event, độ trễ và thứ tự event phụ thuộc implementation. Các tình huống cần dự liệu:

| Tình huống | Điều có thể xảy ra | Thiết kế an toàn |
| --- | --- | --- |
| Một file bị sửa nhiều lần | Một hoặc nhiều `ENTRY_MODIFY`; count có thể lớn hơn 1. | Xem event như tín hiệu cần đọc lại file; gộp thay đổi nếu phù hợp. |
| Rename | Có thể quan sát thành create/delete hoặc biểu diễn khác tùy provider. | Đối soát trạng thái thư mục khi cần chính xác. |
| File sống rất ngắn | Provider polling có thể không nhìn thấy file giữa hai lần scan. | Dùng giao thức producer hoặc nguồn sự kiện bền vững nếu không được phép mất thay đổi. |
| Thư mục bị rename/move | Không bảo đảm key bị cancel; `watchable()` có thể không còn trỏ tới path hợp lệ. | Kiểm tra `reset()`, kiểm tra path và đăng ký lại khi cần. |
| Filesystem từ xa | Thay đổi từ máy khác không bắt buộc được phát hiện. | Dùng cơ chế đồng bộ/rescan phù hợp filesystem hoặc dịch vụ. |
| Native queue đầy | Provider có thể có giới hạn riêng; nếu implementation biết đã loại bỏ event thì hợp đồng yêu cầu báo `OVERFLOW`. | Luôn xử lý `OVERFLOW`; tăng JDK property không thay đổi giới hạn native. |

Không suy diễn hành vi giống nhau giữa Windows, Linux, macOS, filesystem ảo, ZIP filesystem hoặc provider do ứng dụng cài đặt. Hãy kiểm thử trên đúng JDK vendor, hệ điều hành, loại filesystem và tải thực tế.

## 12. Khi nào tăng buffer, khi nào phải đổi kiến trúc?

Tăng `maxEventsPerPoll` có thể phù hợp khi:

- Đã xác nhận ứng dụng dùng JDK WatchService implementation có hỗ trợ property.
- Event đến theo burst ngắn nhưng consumer vẫn xử lý kịp sau burst.
- `OVERFLOW` xảy ra do buffer JDK nhỏ hơn đỉnh tải tạm thời.
- Có thể chấp nhận thêm bộ nhớ cho mỗi watchable object.

Tăng buffer không giải quyết được khi:

- Consumer chậm hơn producer trong thời gian dài.
- Native provider/kernel đã mất event trước khi JDK nhận được.
- Filesystem từ xa không cung cấp notification đáng tin cậy.
- Ứng dụng cần một nhật ký event bền vững, không được mất thay đổi.
- Tác vụ xử lý mỗi event làm watcher thread bị chặn lâu.

Trong các trường hợp này, cần tối ưu backpressure, coalescing, worker queue và reconciliation; hoặc dùng message queue/journal/database/change feed có khả năng lưu sự kiện bền vững thay vì dựa duy nhất vào `WatchService`.

## 13. Checklist triển khai

- [ ] Xem `maxEventsPerPoll` là JDK-specific property, không phải giới hạn chuẩn của mọi provider.
- [ ] Nhớ default 512 pending events trên mỗi registered watchable object theo implementation note JDK 27.
- [ ] Đặt property bằng `-D` khi khởi động JVM và chỉ dùng số nguyên dương.
- [ ] Không nhầm giới hạn event với số `WatchKey` trong service queue.
- [ ] Gọi `pollEvents()` để drain batch và chỉ `reset()` sau khi batch đã được xử lý/bàn giao an toàn.
- [ ] Xử lý `OVERFLOW` bằng full rescan/reconciliation; không dựa vào context hoặc count để tái tạo event đã mất.
- [ ] Không giả định event count là số lần ghi vật lý chính xác.
- [ ] Giữ watcher thread nhẹ; dùng queue ứng dụng có giới hạn và cờ rescan khi queue đầy.
- [ ] Dùng `take()` hoặc timed `poll()` thay cho busy loop.
- [ ] Không giả định provider polling cadence, event order hoặc remote filesystem behavior.
- [ ] Kiểm tra `reset()` và đăng ký lại khi key không còn hợp lệ.
- [ ] Benchmark/tải thử trên đúng platform và filesystem sẽ triển khai.

## Tài liệu tham khảo

- [Java SE 27 API – `WatchService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html): hợp đồng overflow, platform dependencies, implementation note 512 và `jdk.nio.file.WatchService.maxEventsPerPoll`.
- [Java SE 27 API – `Watchable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html): đăng ký watch và việc `OVERFLOW` được đăng ký tự động.
- [Java SE 27 API – `WatchKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html): trạng thái signalled, `pollEvents()`, `reset()` và cách xử lý key.
- [Java SE 27 API – `WatchEvent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count` và `context`.
- [Java SE 27 API – `StandardWatchEventKinds`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `OVERFLOW`, `ENTRY_CREATE`, `ENTRY_DELETE` và `ENTRY_MODIFY`.
- [Java SE 27 – System Properties](https://docs.oracle.com/en/java/javase/27/docs/api/system-properties.html): property `jdk.nio.file.WatchService.maxEventsPerPoll` được tham chiếu bởi `WatchService`.
- [Oracle JDK 23 Release Notes – JDK-8330077](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): giới thiệu system property để đặt giới hạn pending event trước khi phát `OVERFLOW`.
