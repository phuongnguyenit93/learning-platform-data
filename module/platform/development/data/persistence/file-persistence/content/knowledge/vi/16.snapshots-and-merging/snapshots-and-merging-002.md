# Chọn thời điểm tạo bản chụp nhất quán

Bản chụp (snapshot) lưu trạng thái dữ liệu tại một thời điểm logic để ứng dụng có thể khởi động nhanh, đọc dữ liệu ổn định hoặc hợp nhất các thay đổi mà không phải dựng lại toàn bộ lịch sử. Tuy nhiên, snapshot chỉ hữu ích khi mọi thành phần của nó phản ánh cùng một điểm trong lịch sử. Nếu một phần dữ liệu được chụp trước khi ghi mới, còn phần khác được chụp sau khi ghi đó, snapshot có thể chứa trạng thái chưa từng tồn tại trong hệ thống.

Vì vậy, câu hỏi quan trọng không chỉ là khi nào chạy tác vụ snapshot, mà là làm thế nào chốt một điểm nhất quán S. Với append-only log, S thường là sequence cuối đã commit cùng offset ngay sau frame tương ứng. Snapshot phải bao gồm mọi thay đổi đã commit đến S và không bao gồm thay đổi sau S. Khi khởi động, ứng dụng nạp snapshot rồi replay log từ S+1.

Có nhiều cách lấy snapshot nhất quán: tạm dừng writer để chốt trạng thái, đặt barrier trong hàng đợi single-writer, dùng copy-on-write/MVCC để giữ một phiên bản bất biến, hoặc dùng checkpoint/manifest theo generation. Cách phù hợp phụ thuộc kích thước dữ liệu, độ trễ có thể chấp nhận, tốc độ ghi và yêu cầu durability.

## Snapshot nhất quán nghĩa là gì?

Một snapshot nhất quán là ảnh chụp của trạng thái kho dữ liệu tại một điểm logic duy nhất. Nếu một giao dịch cập nhật nhiều trường hoặc nhiều tệp, snapshot phải phản ánh toàn bộ giao dịch hoặc không phản ánh giao dịch đó. Nó không được lấy một nửa trước commit và nửa còn lại sau commit.

Ví dụ, một đơn hàng gồm trạng thái đơn và tổng tiền:

~~~text
Trạng thái trước:
  order.status = PENDING
  order.total  = 100

Giao dịch T:
  order.status = PAID
  order.total  = 100
~~~

Nếu snapshot đọc status trước khi T commit nhưng đọc total sau một cập nhật khác, nó có thể lưu một tổ hợp không tương ứng với bất kỳ trạng thái đã commit nào. Đây là snapshot không nhất quán.

Với log tuần tự, một snapshot nhất quán tại sequence S có thể được định nghĩa:

- Mọi event có sequence nhỏ hơn hoặc bằng S và đã commit đều được áp dụng.
- Không event nào có sequence lớn hơn S được áp dụng.
- Checkpoint lưu sequence S và vị trí byte chính xác sau frame S.
- Các index, tombstone, version và metadata liên quan đều phản ánh cùng prefix log đó.

~~~text
records.log
  seq 100  CREATE A
  seq 101  UPDATE B
  seq 102  UPDATE A
  seq 103  DELETE C
  seq 104  CREATE D
  seq 105  UPDATE B
              |
              +---- checkpoint S = 103

snapshot S chứa trạng thái sau seq 103
startup replay tiếp seq 104, 105, ...
~~~

Snapshot không nhất thiết được tạo đúng vào thời điểm event S vừa ghi xong. Nó có thể được tạo sau đó, miễn là ứng dụng tái tạo được chính xác trạng thái tại S và không trộn event sau S vào ảnh chụp.

## Phân biệt thời điểm chạy snapshot và điểm nhất quán

Một tác vụ snapshot có thể mất vài giây hoặc vài phút. Trong thời gian đó, writer vẫn có thể tiếp tục nhận yêu cầu. Do đó cần phân biệt:

- **Trigger time:** thời điểm scheduler quyết định bắt đầu snapshot.
- **Capture point:** điểm logic S mà snapshot đại diện.
- **Copy interval:** khoảng thời gian dữ liệu được đọc và ghi sang snapshot mới.
- **Publish time:** thời điểm snapshot mới được công bố để startup sử dụng.

Bốn thời điểm này có thể khác nhau. Ví dụ scheduler bắt đầu lúc 10:00:00, barrier chốt S=500.000 lúc 10:00:01, snapshot được ghi xong lúc 10:00:08 và manifest được công bố lúc 10:00:09. Snapshot vẫn đại diện trạng thái tại S, dù nó được công bố muộn hơn.

Không dùng thời điểm đồng hồ làm điểm nhất quán duy nhất. Timestamp có thể trùng, đồng hồ hệ thống có thể nhảy và thứ tự timestamp không nhất thiết bằng thứ tự commit. Dùng sequence, log offset, transaction ID hoặc generation được writer cấp.

## Chốt điểm S với single writer và barrier

Nếu chỉ có một writer thread sở hữu log, cách dễ hiểu là đặt một barrier vào cùng write queue. Mọi request trước barrier được xử lý xong trước khi writer chốt S; mọi request sau barrier thuộc phần log sau S.

~~~text
Write queue:
  [event A] [event B] [BARRIER] [event C] [event D]
       |         |        |          |        |
       v         v        v          v        v
  append A   append B  capture S  append C  append D
                       snapshot S
~~~

Quy trình:

1. Gửi barrier vào queue theo thứ tự FIFO.
2. Writer xử lý và commit mọi request đứng trước barrier.
3. Writer ghi nhận sequence cuối đã commit là S và offset sau frame S.
4. Writer tạo một view bất biến hoặc bản sao trạng thái index tại S.
5. Writer tiếp tục xử lý request sau barrier.
6. Snapshot worker ghi view đã chốt ra tệp tạm, xác minh và publish.

Ưu điểm là điểm S rõ ràng và thời gian dừng ghi có thể rất ngắn nếu chỉ cần sao chép reference hoặc tạo immutable view. Nếu bước sao chép toàn bộ map diễn ra ngay trong writer thread, barrier có thể làm tăng latency đáng kể. Vì vậy, thường nên chốt một snapshot view nhanh rồi serialize ở worker riêng.

Barrier chỉ có ý nghĩa nếu tất cả writer đều đi qua cùng queue. Nếu có một thread khác ghi trực tiếp vào channel, nó có thể append trong lúc snapshot chốt S và phá vỡ thứ tự.

### Ví dụ pseudo-code cho barrier

~~~java
sealed interface WriterCommand permits AppendCommand, SnapshotBarrier {}

record AppendCommand(LogEvent event,
                     CompletableFuture<WriteReceipt> result)
        implements WriterCommand {}

record SnapshotBarrier(
    CompletableFuture<SnapshotView> result
) implements WriterCommand {}

record SnapshotView(
    long sequence,
    long endOffset,
    ImmutableIndex state
) {}
~~~

Writer xử lý command tuần tự:

~~~text
while command = queue.take():
    if command is AppendCommand:
        append and force according to commit policy
        update in-memory index
        complete request

    if command is SnapshotBarrier:
        S = lastCommittedSequence
        O = endOffsetAfterLastCommittedFrame
        view = immutableViewOfIndexAt(S)
        complete barrier with (S, O, view)
~~~

Snapshot worker nhận SnapshotView, ghi snapshot mà không cần giữ writer ở trạng thái dừng. Nếu ImmutableIndex chỉ là wrapper quanh map mutable đang tiếp tục thay đổi, nó không phải snapshot thật. View phải bất biến hoặc có copy-on-write/versioning bảo đảm các giá trị tại S không đổi.

## Tạm dừng writer trong thời gian chụp

Cách đơn giản nhất là dừng mọi writer, chốt trạng thái, sao chép dữ liệu rồi mở ghi trở lại. Đây thường được gọi là stop-the-world snapshot hoặc pause-the-writer snapshot.

~~~text
RUNNING
   |
   v
STOP accepting writes
   |
   v
WAIT for in-flight writes to finish
   |
   v
CAPTURE sequence, offset and state
   |
   v
WRITE snapshot
   |
   v
RESUME writers
~~~

Ưu điểm:

- Dễ giải thích và triển khai.
- Không cần giữ nhiều phiên bản dữ liệu trong RAM.
- Có thể dùng cho kho nhỏ, ít ghi hoặc công cụ quản trị.
- Dễ bảo đảm tất cả index và tệp liên quan cùng một trạng thái nếu toàn bộ writer được dừng đúng cách.

Nhược điểm:

- Thời gian không nhận ghi tăng theo thời gian copy và force.
- Snapshot lớn có thể tạo khoảng dừng dài.
- Request đến trong thời gian pause phải chờ hoặc bị từ chối.
- Nếu quên dừng một đường ghi phụ, snapshot vẫn có thể không nhất quán.

Không chỉ khóa file log rồi đọc index trong RAM. Nếu index được cập nhật qua một luồng khác, cần dừng hoặc chụp đồng thời cả hai. Điểm S phải bao phủ tất cả dữ liệu cấu thành trạng thái.

## Copy-on-write và MVCC

Nếu ứng dụng cần tiếp tục ghi trong khi snapshot chạy, có thể dùng copy-on-write hoặc multi-version concurrency control (MVCC). Ý tưởng là snapshot giữ một phiên bản bất biến tại S, trong khi writer tạo phiên bản mới cho các thay đổi sau S.

Với copy-on-write:

- Snapshot giữ reference đến các page/node hiện tại.
- Khi writer sửa một page đã được snapshot tham chiếu, writer tạo bản page mới thay vì sửa tại chỗ.
- Snapshot worker đọc các page cũ bất biến.
- Sau khi snapshot hoàn tất và không còn reader tham chiếu, page cũ có thể được giải phóng.

Với MVCC:

- Mỗi phiên bản dữ liệu có sequence hoặc commit timestamp.
- Snapshot đọc phiên bản mới nhất có commit sequence không vượt quá S.
- Writer có thể commit phiên bản mới hơn S mà không làm thay đổi kết quả đọc snapshot.
- Garbage collector chỉ xóa phiên bản cũ khi không còn snapshot/reader cần nó.

~~~text
                    Snapshot reader at S=500
                             |
                             v
Page P version 500 ---------+
       |
       | writer updates after S
       v
Page P version 501 (new copy) ----> active state

Snapshot continues reading version 500.
Normal readers may see version 501.
~~~

Copy-on-write/MVCC giảm thời gian dừng ghi, nhưng tăng độ phức tạp quản lý version và bộ nhớ. Nếu snapshot kéo dài, các phiên bản cũ phải được giữ lâu hơn, làm tăng dung lượng RAM hoặc disk. Cần theo dõi oldest active snapshot, số page copy-on-write và lượng version đang chờ thu gom.

## Chụp nhiều tệp cùng một điểm

Một kho dữ liệu có thể gồm:

- Append-only log.
- Hash/sorted index.
- Tệp metadata hoặc manifest.
- Snapshot payload.
- Tombstone hoặc journal phụ.

Nếu chụp từng tệp độc lập mà không có protocol chung, các tệp có thể đại diện các sequence khác nhau. Ví dụ index chốt tại S=1000 nhưng log copy chứa đến S=1050; nếu checkpoint ghi nhầm 1050, startup có thể bỏ qua 50 event chưa có trong index.

Cần một điểm điều phối chung:

1. Chốt S và các offset/generation liên quan.
2. Tạo view nhất quán của tất cả cấu trúc tại S.
3. Ghi các tệp snapshot vào generation mới.
4. Force và xác minh từng tệp.
5. Công bố một manifest duy nhất tham chiếu đến toàn bộ generation.
6. Chỉ sau publish manifest mới xem snapshot set là active.

Manifest là điểm công bố logic cho nhiều tệp. Reader không tự tìm file mới nhất theo tên hoặc timestamp; reader đọc manifest và mở đúng generation được chỉ định.

## Thứ tự durability khi tạo snapshot

Một snapshot mới chỉ nên được công bố sau khi nội dung của nó đã hoàn chỉnh và được xác minh. Trình tự tổng quát:

~~~text
1. Chốt S và immutable view
2. Ghi snapshot-42.tmp
3. force(snapshot-42.tmp)
4. Đọc lại/xác minh header, checksum và checkpoint
5. Rename thành snapshot-42.bin
6. Ghi manifest.tmp trỏ đến snapshot-42
7. force(manifest.tmp)
8. Publish manifest atomically
9. Sync directory metadata nếu nền tảng và hợp đồng yêu cầu
10. Dọn generation cũ sau khi chắc chắn không còn được tham chiếu
~~~

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp. Nó không tự đồng bộ metadata thư mục sau rename. Độ bền của directory entry sau mất điện phụ thuộc hệ điều hành, hệ thống tệp và khả năng cụ thể của nền tảng; Java NIO không cung cấp một cách portable để force thư mục trên mọi provider.

Atomic move bảo vệ việc đổi tên trong phạm vi hệ thống tệp hỗ trợ. Nó không thay thế force của nội dung snapshot, không tạo transaction giữa nhiều tệp và không bảo đảm metadata thư mục bền vững sau mọi tình huống power loss.

## Chọn thời điểm snapshot theo tải và ngưỡng

Snapshot có thể được kích hoạt theo:

- Số event kể từ checkpoint gần nhất.
- Số byte log mới.
- Thời gian từ snapshot trước.
- Kích thước index hoặc số entry.
- Tỷ lệ log suffix so với snapshot.
- Cửa sổ tải thấp hoặc lịch bảo trì.

Ví dụ, hệ thống có thể tạo snapshot khi có thêm 100.000 event hoặc 256 MiB log kể từ checkpoint. Nếu log tăng nhanh, ngưỡng byte có thể đạt trước ngưỡng thời gian; nếu ít ghi, lịch định kỳ giúp giới hạn tuổi snapshot.

Không nên tạo snapshot mới chỉ vì một timer vừa chạy nếu snapshot trước vẫn đang thực hiện. Nên có một checkpoint coordinator bảo đảm chỉ có một snapshot generation đang được tạo cho cùng store, hoặc quản lý rõ nhiều generation đồng thời.

Nếu snapshot trước kéo dài hơn chu kỳ, có thể:

- Bỏ qua trigger mới và ghi nhận checkpoint đang chạy.
- Yêu cầu snapshot tiếp theo sau khi generation hiện tại publish.
- Chụp một S mới sau khi snapshot trước hoàn tất.

Không xếp hàng vô hạn các tác vụ snapshot vì chúng có thể cùng giữ view cũ và làm tăng bộ nhớ.

## Snapshot khi writer đang hoạt động: ví dụ Java

Ví dụ dưới đây minh họa barrier trong một single-writer queue. Writer xử lý append và barrier theo FIFO. Barrier trả về một snapshot view bất biến với sequence và offset đã chốt; worker khác có thể serialize view sau đó.

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.io.IOException;

sealed interface Command permits Append, Capture {}

record Append(LogEvent event,
              CompletableFuture<WriteReceipt> result) implements Command {}

record Capture(CompletableFuture<SnapshotView> result) implements Command {}

record SnapshotView(long sequence,
                    long endOffset,
                    ImmutableIndex state) {}

final class SnapshotCoordinator {
    private final BlockingQueue<Command> queue = new LinkedBlockingQueue<>();
    private long lastCommittedSequence;
    private long endOffset;
    private MutableIndex currentIndex;

    void runWriter() throws IOException, InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            Command command = queue.take();
            if (command instanceof Append append) {
                try {
                    WriteReceipt receipt = appendAndCommit(append.event());
                    currentIndex.apply(append.event());
                    lastCommittedSequence = receipt.sequence();
                    endOffset = receipt.endOffset();
                    append.result().complete(receipt);
                } catch (IOException | RuntimeException e) {
                    append.result().completeExceptionally(e);
                    throw e;
                }
            } else if (command instanceof Capture capture) {
                SnapshotView view = new SnapshotView(
                    lastCommittedSequence,
                    endOffset,
                    currentIndex.immutableSnapshot()
                );
                capture.result().complete(view);
            }
        }
    }

    CompletableFuture<SnapshotView> captureAtCurrentCommit() {
        CompletableFuture<SnapshotView> result = new CompletableFuture<>();
        queue.add(new Capture(result));
        return result;
    }
}
~~~

Đây là khung minh họa; appendAndCommit, MutableIndex và ImmutableIndex là thành phần của storage engine. Trong triển khai thực tế:

- Queue phải có giới hạn và chính sách backpressure.
- Tất cả thao tác ghi phải đi qua cùng writer.
- appendAndCommit chỉ trả sau khi đạt commit policy đã chọn.
- immutableSnapshot() phải tạo bản sao bất biến hoặc một view MVCC thực sự.
- Nếu copy toàn bộ index trong writer thread, barrier có thể kéo dài; hãy cân nhắc persistent data structure hoặc copy-on-write.
- Writer cần xử lý lỗi và shutdown để mọi future được hoàn tất.

LinkedBlockingQueue trong ví dụ không đặt capacity nên chỉ dùng để làm rõ luồng điều khiển. Hệ thống thực tế nên dùng queue có giới hạn, chẳng hạn ArrayBlockingQueue, hoặc truyền capacity vào constructor của LinkedBlockingQueue. Lệnh capture được sắp thứ tự tại thời điểm được enqueue; nếu cần barrier đồng thời đóng admission để xác định rõ nhóm request trước/sau, hãy bảo vệ cả thao tác submit và enqueue barrier bằng cùng một admission gate.

## Ví dụ Java: ghi snapshot generation và manifest

Sau khi có SnapshotView bất biến, worker snapshot có thể ghi generation mới. Ví dụ sau chỉ minh họa trình tự ghi một tệp snapshot tạm và công bố manifest nhỏ; format thực tế cần bổ sung header, checksum, store ID và checkpoint.

~~~java
static void publishSnapshot(
        Path directory,
        long generation,
        SnapshotView view,
        byte[] encodedSnapshot) throws IOException {

    Path snapshotTemp = Files.createTempFile(
        directory, ".snapshot-", ".tmp");
    Path snapshotFinal = directory.resolve(
        "snapshot-" + generation + ".bin");
    boolean snapshotPublished = false;

    try {
        try (FileChannel channel = FileChannel.open(
                snapshotTemp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encodedSnapshot);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        verifySnapshot(snapshotTemp, view.sequence(), view.endOffset());
        Files.move(snapshotTemp, snapshotFinal,
            StandardCopyOption.ATOMIC_MOVE);
        snapshotPublished = true;
    } finally {
        if (!snapshotPublished) {
            Files.deleteIfExists(snapshotTemp);
        }
    }

    byte[] manifest = encodeManifest(
        generation, view.sequence(), view.endOffset());
    writeManifestAtomically(directory.resolve("snapshot.manifest"), manifest);
}
~~~

Manifest nên được công bố sau snapshot generation. Generation phải là ID mới, duy nhất và không tái sử dụng; không ghi đè snapshot generation còn được manifest hoặc reader tham chiếu. Nếu crash trước manifest publish, generation mới là orphan; manifest cũ vẫn trỏ đến snapshot cũ. Nếu crash sau publish, startup đọc manifest và xác minh generation được tham chiếu. Ví dụ là method fragment nên các import và phần triển khai verifySnapshot, encodeManifest, writeManifestAtomically được lược bớt; các hàm này phải xác minh checkpoint/checksum và dùng cùng quy trình temp, force, publish.

Không xóa snapshot cũ ngay sau khi ghi generation mới. Giữ lại ít nhất generation đang được manifest tham chiếu và generation dự phòng theo chính sách retention. Khi cần xóa, xác minh manifest active và mọi reader đã đóng generation cũ.

## Snapshot nhất quán với log segment và compaction

Khi log chia thành segment, checkpoint không chỉ là một offset. Nó cần segment ID/generation và offset trong segment, hoặc một global sequence có thể định vị segment. Snapshot phải xác định chính xác segment cuối đã được áp dụng.

Compaction thường loại bỏ các segment cũ sau khi snapshot mới đã chứa trạng thái tương ứng. Thứ tự an toàn:

1. Chốt S tại ranh giới frame/segment.
2. Tạo snapshot đại diện mọi event đến S.
3. Force và xác minh snapshot.
4. Publish manifest tham chiếu snapshot và checkpoint S.
5. Kiểm tra backup/retention theo chính sách.
6. Xóa segment cũ hơn S mà không còn được snapshot hoặc reader nào tham chiếu.

Nếu xóa segment trước khi snapshot và manifest mới được công bố, crash có thể làm mất cả nguồn dữ liệu để rebuild lẫn snapshot chưa hoàn chỉnh. Đây là lỗi thứ tự nghiêm trọng.

Nếu reader đang đọc segment cũ, cần cơ chế pin/reference count hoặc lease để compactor không xóa segment khi còn reader. Với process khác nhau, reference count trong RAM của một JVM không đủ; cần giao thức lease liên tiến trình hoặc chỉ xóa khi mọi process đã xác nhận generation mới.

## Crash recovery theo từng điểm

| Điểm crash | Trạng thái có thể còn lại | Hành động khi khởi động |
|---|---|---|
| Trước khi chốt S | Chỉ có log cũ và snapshot cũ | Dùng snapshot cũ rồi replay log |
| Sau khi chốt S, trước khi ghi temp | Không có snapshot mới | Dùng snapshot cũ; tạo lại khi cần |
| Trong khi ghi snapshot temp | Tệp temp dở dang | Bỏ qua hoặc cách ly temp; giữ snapshot active cũ |
| Sau force temp, trước publish generation | Tệp temp đầy đủ nhưng chưa được tham chiếu | Xác minh rồi dọn hoặc tiếp tục publish theo journal |
| Sau publish generation, trước manifest | Generation mới chưa active | Manifest cũ vẫn là nguồn chỉ định |
| Trong khi ghi manifest temp | Manifest temp dở dang | Dùng manifest active cũ |
| Sau publish manifest | Generation mới được chọn | Xác minh snapshot và replay suffix |
| Sau manifest, trước dọn segment | Snapshot mới active và segment cũ còn | Dọn sau theo retention |
| Trong lúc dọn segment | Có thể còn một phần segment cũ | Đối chiếu manifest và inventory, không xóa nhầm segment đang tham chiếu |

Startup không nên chọn snapshot có số generation lớn nhất chỉ dựa trên tên file. Manifest hoặc journal commit mới xác định generation nào đã được công bố.

Nếu manifest hỏng, có thể kiểm tra các generation snapshot còn giữ, xác minh checksum/checkpoint và đối chiếu log/backup để chọn generation hợp lệ. Không suy ra generation active chỉ từ timestamp sửa file.

## Snapshot nhiều nguồn và tính nhất quán giao dịch

Nếu một snapshot gồm nhiều tệp hoặc nhiều partition, chốt S riêng cho từng phần có thể tạo một trạng thái không nhất quán toàn cục. Có ba chiến lược:

- **Global barrier:** dừng hoặc barrier tất cả writer, chốt một sequence/epoch chung, rồi tạo snapshot.
- **Coordinated epoch:** coordinator phát epoch E; mỗi partition chốt state tại E và báo hoàn tất; manifest chỉ publish khi mọi partition đã sẵn sàng.
- **Consistent cut:** với hệ phân tán không có một đồng hồ chung, dùng vector watermark/causal metadata để xác định tập event không vi phạm quan hệ nhân quả.

Nếu giao dịch có thể cập nhật nhiều partition, snapshot phải bảo đảm hoặc bao gồm toàn bộ giao dịch hoặc loại toàn bộ giao dịch. Một epoch coordinator cần chờ transaction in-flight hoàn tất hoặc ghi transaction marker để replay xác định commit.

Đừng cộng các sequence cục bộ của nhiều partition rồi coi đó là global sequence. Sequence chỉ có ý nghĩa trong phạm vi mà nó được cấp. Manifest nhiều partition có thể lưu vector checkpoint:

~~~text
epoch = 44
partition-0 -> sequence 920
partition-1 -> sequence 811
partition-2 -> sequence 1,205
~~~

Reader chỉ sử dụng manifest sau khi mọi partition snapshot đã được xác minh và quan hệ giao dịch giữa chúng được bảo toàn.

## Chọn chiến lược theo workload

| Điều kiện | Chiến lược phù hợp | Đánh đổi |
|---|---|---|
| Kho nhỏ, ít ghi, có thể dừng ngắn | Pause writer | Đơn giản nhưng tạo khoảng dừng |
| Single writer queue, snapshot map vừa phải | Barrier rồi immutable copy | Chốt S nhanh; copy cần RAM |
| Dữ liệu lớn, ghi liên tục | MVCC/copy-on-write | Ít pause hơn nhưng quản lý version phức tạp |
| Nhiều tệp phải publish cùng nhau | Generation + manifest | Công bố logic nhất quán, cần retention |
| Nhiều partition độc lập | Coordinated epoch/vector checkpoint | Tăng khả năng song song, phức tạp khi có giao dịch xuyên partition |
| Log chia segment và cần compaction | Snapshot tại ranh giới segment | Dễ loại segment cũ sau publish |

Không chọn MVCC chỉ vì nó hiện đại hơn. Nếu snapshot diễn ra hiếm và dữ liệu nhỏ, barrier đơn giản có thể dễ kiểm chứng hơn. Ngược lại, nếu pause writer ảnh hưởng trực tiếp latency của giao dịch, cần xem xét immutable view hoặc copy-on-write.

## Đo chi phí và chọn thời điểm

Các chỉ số cần đo:

- Thời gian chờ barrier.
- Thời gian writer bị pause.
- Thời gian tạo immutable view.
- Số byte và số page phải copy.
- Thời gian serialize và force snapshot.
- Thời gian publish manifest.
- Số event replay sau checkpoint.
- Dung lượng version cũ được giữ trong MVCC/COW.
- Thời gian startup trước và sau snapshot.
- Số snapshot bị bỏ dở hoặc bị từ chối khi recovery.

Nếu snapshot gây pause dài, tách capture point khỏi serialization: chốt S nhanh, tạo immutable view, sau đó ghi ở background. Nếu COW giữ quá nhiều page cũ, giảm thời gian snapshot, tăng tốc serialize hoặc điều chỉnh chu kỳ checkpoint. Nếu startup vẫn replay nhiều event, checkpoint thường xuyên hơn hoặc cải thiện snapshot format.

Không tạo snapshot quá thường xuyên nếu chi phí force và copy làm giảm throughput của writer. Ngưỡng phải dựa trên latency startup mục tiêu, tốc độ tăng log, dung lượng còn lại và thời gian snapshot thực tế.

## Kiểm thử thời điểm snapshot

Các bài kiểm thử nên bao gồm:

1. Gửi nhiều event trước và sau barrier; snapshot chỉ chứa event đến S.
2. Ghi mới trong lúc snapshot serialize; xác minh snapshot không bị thay đổi bởi writer.
3. Cập nhật nhiều trường trong cùng transaction; snapshot không chứa trạng thái nửa giao dịch.
4. Crash trước capture, trong copy, sau force, sau generation publish và sau manifest publish.
5. Snapshot và checkpoint không khớp sequence/offset; startup phải từ chối.
6. Manifest tham chiếu thiếu một partition hoặc một generation; startup không công bố trạng thái partial.
7. Compaction chạy trong lúc có reader; segment chưa được xóa khi còn được tham chiếu.
8. Snapshot worker chậm hơn chu kỳ trigger; không tạo backlog snapshot không giới hạn.
9. MVCC/COW giữ version cũ trong lúc reader còn hoạt động; garbage collector chỉ xóa sau khi an toàn.
10. So sánh trạng thái sau restart từ snapshot + suffix với replay toàn bộ log.

Kiểm thử phải tạo process mới và đọc dữ liệu từ đĩa. Kiểm tra object trong RAM ngay sau snapshot không chứng minh dữ liệu đã được force hoặc manifest đã được công bố bền vững.

## Quy trình chọn thời điểm tạo snapshot

1. **Xác định nguồn dữ liệu:** log, index, segment và manifest nào cấu thành trạng thái?
2. **Chọn điểm logic:** sequence, offset, generation hoặc epoch nào xác định snapshot?
3. **Chọn cơ chế capture:** pause writer, barrier, immutable copy, MVCC hay COW?
4. **Chốt giao dịch in-flight:** transaction nào phải hoàn tất trước S và transaction nào thuộc sau S?
5. **Tạo view nhất quán:** mọi index và tệp liên quan phải phản ánh cùng S.
6. **Ghi snapshot generation:** dùng tệp tạm, giới hạn kích thước và checksum.
7. **Force và xác minh:** chỉ publish khi mọi snapshot thành phần hợp lệ.
8. **Công bố manifest:** manifest là điểm chọn generation active.
9. **Giữ dữ liệu cũ:** không xóa segment/generation còn cần cho recovery hoặc reader.
10. **Đo và kiểm thử:** kiểm tra pause, startup, replay suffix và mọi điểm crash.

## Kết luận

Thời điểm tạo snapshot nhất quán phải được xác định bằng một điểm logic như sequence S, offset hoặc epoch, không chỉ bằng thời gian scheduler bắt đầu. Single-writer barrier hoặc pause writer giúp chốt S rõ ràng; immutable view, copy-on-write và MVCC cho phép snapshot tiếp tục trong khi writer nhận thay đổi mới. Với snapshot nhiều tệp, hãy ghi các generation riêng, force và xác minh từng thành phần rồi công bố một manifest chung. Chỉ sau khi snapshot mới được công bố và backup/retention đáp ứng yêu cầu mới được dọn log hoặc generation cũ. Thiết kế này giúp startup và compaction nhanh hơn mà vẫn giữ trạng thái có thể phục hồi sau crash.
