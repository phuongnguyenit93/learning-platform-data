# Thiết kế thời điểm xác nhận ghi thành công cho bên gọi

Khi ứng dụng ghi dữ liệu vào tệp, câu trả lời “ghi thành công” có thể mang nhiều ý nghĩa. Yêu cầu có thể mới được nhận vào hàng đợi, byte có thể đã rời bộ đệm của Java, dữ liệu có thể đã được hệ điều hành tiếp nhận, hoặc nội dung có thể đã được yêu cầu đồng bộ xuống thiết bị lưu trữ. Với thao tác thay thế tệp, dữ liệu mới còn phải được công bố dưới tên chính thức. Nếu API trả về thành công quá sớm so với mức bảo đảm mà bên gọi mong đợi, một sự cố ngay sau đó có thể làm mất dữ liệu dù caller đã nhận phản hồi thành công.

Vì vậy, thiết kế lưu trữ bền vững cần định nghĩa **điểm xác nhận (acknowledgement point)**: chính xác ở bước nào hệ thống được phép trả lời rằng thao tác đã thành công. Điểm này phải phù hợp với mức độ mất dữ liệu mà nghiệp vụ chấp nhận, chi phí độ trễ, cách phục hồi sau crash và hành vi retry của caller.

Với một hệ thống lưu trữ bằng tệp trong Java, cần phân biệt ít nhất ba khái niệm:

- **Đã nhận (accepted):** hệ thống đã nhận yêu cầu và có thể đã đưa nó vào hàng đợi xử lý.
- **Đã ghi (written):** API ghi đã chấp nhận byte; nếu ứng dụng dùng bộ đệm Java, byte cũng đã được đẩy khỏi bộ đệm đó.
- **Đã bền vững (durable):** hệ thống đã yêu cầu đồng bộ dữ liệu theo hợp đồng đã chọn, thường qua `FileChannel.force()` hoặc `FileDescriptor.sync()`, và đã hoàn tất các bước công bố cần thiết.

Một API có thể hợp lệ khi trả về `ACCEPTED` sớm, nhưng không nên diễn đạt trạng thái đó thành `DURABLE`. Caller cần biết mình đang nhận loại xác nhận nào để quyết định có thể xóa bản nguồn, gửi phản hồi cho khách hàng, đánh dấu đơn hàng đã lưu hay tiếp tục retry.

## Vì sao thời điểm xác nhận quan trọng?

Giả sử ứng dụng nhận yêu cầu cập nhật số dư, ghi một bản ghi vào `account.log`, rồi trả HTTP 200. Nếu phản hồi được gửi ngay sau `OutputStream.write()` nhưng dữ liệu vẫn chỉ nằm trong bộ đệm của Java hoặc page cache của hệ điều hành, mất điện đột ngột có thể làm bản ghi biến mất. Caller đã tin rằng giao dịch hoàn tất, trong khi dữ liệu chưa đạt mức bền vững đã hứa.

Một ví dụ khác là ứng dụng tải tệp lên. Ứng dụng ghi nội dung vào `upload.tmp`, gọi `flush()`, đổi tên thành `document.pdf` và trả thành công. `flush()` chỉ đẩy dữ liệu khỏi bộ đệm Java; nó không tự bảo đảm nội dung đã được lưu bền vững. Nếu quy trình yêu cầu dữ liệu còn sau mất điện, cần thêm bước đồng bộ và xem xét độ bền của metadata thư mục sau rename.

Thời điểm xác nhận ảnh hưởng trực tiếp đến:

- **Tính đúng của nghiệp vụ:** caller có thể dựa vào xác nhận để thực hiện bước không thể đảo ngược.
- **Khả năng phục hồi:** sau crash, ứng dụng phải xác định yêu cầu nào đã commit và yêu cầu nào cần retry.
- **Độ trễ:** đồng bộ xuống thiết bị thường chậm hơn ghi vào bộ đệm.
- **Thông lượng:** đồng bộ sau từng bản ghi có thể tốn kém; group commit có thể gom nhiều bản ghi vào một lần force.
- **Tính nhất quán giữa nhiều thành phần:** chỉ mục, manifest, log và tệp dữ liệu phải được công bố theo thứ tự xác định.

## Các lớp ghi và mốc xác nhận

Một lần ghi có thể đi qua nhiều lớp. Tên gọi dưới đây mô tả mô hình khái niệm; chi tiết thực tế phụ thuộc API, hệ điều hành và thiết bị.

```text
Caller
  |
  | 1. gửi yêu cầu
  v
Application queue / memory
  |
  | 2. serialize và gọi write
  v
Java buffer (nếu có)
  |
  | 3. flush / channel write
  v
OS page cache
  |
  | 4. force / sync
  v
Storage device
  |
  | 5. publish tên / sync metadata khi cần
  v
Caller nhận ACK theo hợp đồng
```

| Mốc | Điều đã xảy ra | Điều chưa được bảo đảm |
|---|---|---|
| Request accepted | Ứng dụng nhận yêu cầu hoặc đưa vào queue | Có thể chưa ghi byte nào xuống tệp |
| Serialized | Dữ liệu đã được chuyển thành byte trong bộ nhớ | Byte chưa chắc đã được ghi ra hệ điều hành |
| `write()` hoàn tất | API ghi đã chấp nhận số byte được báo | Không đồng nghĩa dữ liệu đã bền vững sau mất điện |
| `flush()` hoàn tất | Bộ đệm của stream đã được đẩy xuống tầng bên dưới | Không tương đương `fsync`/`force` |
| `force(false)` hoàn tất | Đã yêu cầu đồng bộ nội dung tệp theo hợp đồng API | Metadata không liên quan có thể chưa được yêu cầu đồng bộ |
| `force(true)` hoàn tất | Đã yêu cầu đồng bộ nội dung và metadata tệp | Độ bền rename/thư mục và bảo đảm phần cứng vẫn phụ thuộc nền tảng |
| Atomic publish hoàn tất | Tên mới được công bố nguyên tử trong phạm vi hệ thống tệp hỗ trợ | Không tự bảo đảm metadata thư mục đã bền vững sau mất điện |
| ACK durable được gửi | Caller nhận phản hồi sau các bước đã định nghĩa | Phản hồi có thể bị mất dù commit đã xảy ra; caller cần retry an toàn |

Không phải mọi ứng dụng đều cần xác nhận ở mốc cuối cùng. Nhật ký telemetry có thể chấp nhận mất một khoảng dữ liệu nhỏ khi crash; giao dịch thanh toán hoặc dữ liệu người dùng vừa được xác nhận thường cần mức bảo đảm cao hơn. Điều quan trọng là API phải nói đúng điều nó đã làm.

## Phân biệt `write()`, `flush()` và `force()`

### `write()`

`OutputStream.write()` hoặc `FileChannel.write()` chuyển byte qua API ghi. Với channel, một lần `write(ByteBuffer)` có thể ghi ít byte hơn lượng còn lại trong buffer; caller phải lặp đến khi buffer được tiêu thụ hết. Khi phương thức trả về, điều đó chỉ cho biết số byte đã được ghi theo hợp đồng của API; nó không xác nhận dữ liệu đã được đồng bộ xuống thiết bị lưu trữ và có thể sống sót sau mất điện.

### `flush()`

`flush()` của `BufferedOutputStream`, `BufferedWriter` hoặc stream tương tự đẩy dữ liệu khỏi bộ đệm ở tầng Java. Nó thường cần thiết để dữ liệu đến stream/channel bên dưới, nhưng không yêu cầu hệ điều hành đồng bộ nội dung xuống thiết bị lưu trữ.

Đóng stream cũng không nên được dùng như một cam kết durability nếu hợp đồng của ứng dụng yêu cầu chịu được mất điện. `close()` giải phóng tài nguyên và có thể flush bộ đệm, nhưng không thay thế thao tác đồng bộ rõ ràng.

### `FileChannel.force()`

`FileChannel.force(boolean metaData)` yêu cầu cập nhật của tệp được ghi xuống thiết bị lưu trữ theo semantics của Java:

- `force(false)` yêu cầu đồng bộ nội dung tệp; metadata không cần thiết để khôi phục nội dung có thể không được yêu cầu đồng bộ.
- `force(true)` yêu cầu đồng bộ cả nội dung và metadata tệp.

Đối với tệp nằm trên thiết bị lưu trữ cục bộ, API được thiết kế để cung cấp yêu cầu đồng bộ mạnh hơn `flush()`. Tuy nhiên, mức bảo đảm cuối cùng còn phụ thuộc hệ điều hành, hệ thống tệp, bộ điều khiển, cache của thiết bị và provider. Với tệp trên hệ thống lưu trữ từ xa hoặc provider không dựa trên thiết bị cục bộ, không thể suy ra cùng một bảo đảm vật lý chỉ từ lời gọi `force()`.

### `FileDescriptor.sync()`

Khi dùng `RandomAccessFile`, có thể gọi `file.getFD().sync()` để yêu cầu đồng bộ các cập nhật của file descriptor. Đây là cách thường dùng khi làm việc với `RandomAccessFile` hoặc `FileOutputStream`. Nó không làm cho một chuỗi nhiều lần ghi trở thành giao dịch nguyên tử.

### Chế độ `rwd` và `rws` của `RandomAccessFile`

`RandomAccessFile` hỗ trợ các mode đồng bộ:

| Mode | Ý nghĩa |
|---|---|
| `r` | Chỉ đọc |
| `rw` | Đọc và ghi thông thường |
| `rwd` | Đọc/ghi; cập nhật nội dung được yêu cầu đồng bộ xuống thiết bị |
| `rws` | Đọc/ghi; cập nhật nội dung và metadata được yêu cầu đồng bộ |

Các mode đồng bộ có thể tăng độ trễ của từng lần ghi. Chúng vẫn không thay thế journal, checksum hoặc giao thức commit nếu một bản ghi gồm nhiều trường và có thể bị dừng giữa chừng.

## Định nghĩa hợp đồng ACK cho caller

Trước khi viết code, hãy định nghĩa API trả về trạng thái nào. Một thiết kế rõ ràng có thể dùng ba mức:

| Trạng thái phản hồi | Hợp đồng | Caller có thể làm gì? |
|---|---|---|
| `ACCEPTED` | Yêu cầu đã được nhận vào hệ thống và sẽ được xử lý bất đồng bộ | Giữ trạng thái pending; không được coi dữ liệu đã bền vững |
| `WRITTEN` | Byte đã được ghi vào tệp qua API ghi, nhưng chưa nhất thiết force | Có thể hiển thị tiến độ ghi; vẫn phải chấp nhận khả năng mất dữ liệu khi crash |
| `DURABLE` | Các bước đồng bộ và commit theo chính sách đã hoàn tất | Có thể coi thao tác đã đạt mức durability được cam kết |

Tên trạng thái là ví dụ; điều quan trọng là định nghĩa chính xác trong tài liệu API. Tránh trả một boolean `success=true` nếu hệ thống có nhiều mức thành công khác nhau.

Một phản hồi durable nên trả thêm ID giao dịch hoặc sequence number để caller tra cứu khi mất phản hồi. Ví dụ:

```json
{
  "requestId": "req-7f2a",
  "recordId": "order-1042",
  "sequence": 9182,
  "status": "DURABLE"
}
```

Nếu API bất đồng bộ, có thể trả `202 Accepted` cùng operation ID trước; caller truy vấn trạng thái cho đến khi operation đạt `DURABLE`. Khi hoàn tất, future hoặc callback cũng cần mô tả nó hoàn tất ở mốc nào: chỉ sau serialize, sau write, hay sau force và publish.

## Chọn điểm ACK theo loại dữ liệu

Không có một mức ACK phù hợp mọi workload. Hãy bắt đầu từ hậu quả nếu dữ liệu mất sau khi caller nhận phản hồi.

| Loại dữ liệu | Mức ACK thường phù hợp | Lý do |
|---|---|---|
| Debug log có thể tái tạo | `ACCEPTED` hoặc `WRITTEN` | Có thể chấp nhận mất một số dòng khi crash |
| Metrics/telemetry | `ACCEPTED` hoặc group commit | Ưu tiên thông lượng; có thể chấp nhận mất một cửa sổ nhỏ |
| Cache có thể rebuild | `WRITTEN` hoặc `DURABLE` tùy chi phí rebuild | Mất cache không làm mất nguồn dữ liệu chuẩn |
| Tệp người dùng vừa upload | `DURABLE` sau verify và publish | Caller có thể xóa bản tạm hoặc báo hoàn tất cho người dùng |
| Đơn hàng hoặc giao dịch nghiệp vụ | `DURABLE` sau commit log/data theo giao thức | Caller có thể kích hoạt bước nghiệp vụ không thể đảo ngược |
| Cấu hình hoặc manifest đang hoạt động | `DURABLE` sau force và publish | Khởi động lại phải thấy phiên bản cũ hoặc mới hợp lệ |

Nếu một thao tác có nhiều tệp liên quan, không được ACK durable sau khi chỉ một tệp đã force. Cần xác định điểm commit chung, chẳng hạn ghi các tệp generation bất biến rồi công bố manifest cuối cùng.

## Ghi nối tiếp: ACK sau `force()`

Với một append-only log đơn giản, có thể ghi một frame hoàn chỉnh rồi gọi `force(true)` trước khi trả `DURABLE`. Frame nên có độ dài và checksum để khi khởi động lại có thể phát hiện bản ghi cuối bị cắt cụt.

Một cấu trúc ví dụ:

```text
[length: 4 bytes][payload: N bytes][crc32: 4 bytes]
```

Ví dụ sau minh họa ghi một frame. Nó dùng khóa trong JVM và `FileLock` để các writer hợp tác không ghi đè cùng offset. Mọi writer của ứng dụng phải tuân thủ cùng giao thức khóa.

Ví dụ giả định thư mục cha đã tồn tại và tệp log đã được tạo theo quy trình khởi tạo an toàn. Nếu đây là lần đầu tạo log và hợp đồng yêu cầu tên tệp mới vẫn tồn tại sau mất điện, cần tính cả việc đồng bộ metadata thư mục chứa log; `force(true)` trên chính tệp không tự cung cấp bảo đảm portable cho entry của thư mục.

```java
private static final ReentrantLock JVM_LOCK = new ReentrantLock();

static long appendDurable(Path path, byte[] payload) throws IOException {
    if (payload.length > 1_000_000) {
        throw new IllegalArgumentException("Payload quá lớn");
    }

    CRC32 crc = new CRC32();
    crc.update(payload);

    ByteBuffer frame = ByteBuffer.allocate(
        Integer.BYTES + payload.length + Integer.BYTES
    ).order(ByteOrder.BIG_ENDIAN);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) crc.getValue());
    frame.flip();

    JVM_LOCK.lock();
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        long start = channel.size();
        channel.position(start);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }

        channel.force(true);
        return start;
    } finally {
        JVM_LOCK.unlock();
    }
}
```

Caller chỉ nên nhận `DURABLE` sau khi `appendDurable()` trả về bình thường. Offset trả về có thể dùng để định vị frame, nhưng trong ứng dụng thực tế nên có sequence number hoặc request ID trong payload để nhận diện retry.

Ví dụ là nền tảng minh họa, chưa phải một log hoàn chỉnh. Khi khởi động, reader cần quét frame, kiểm tra length, CRC và EOF. Nếu frame cuối bị cắt cụt, có thể xác định đó là tail chưa hoàn chỉnh và áp dụng chính sách phục hồi; checksum sai ở giữa tệp nên được xem là hỏng dữ liệu cần điều tra thay vì tự động cắt bỏ. Cần kiểm tra overflow, giới hạn tổng kích thước và quyền truy cập tệp trong ứng dụng thực tế.

`FileLock` thường mang tính advisory và chỉ phối hợp các tiến trình tuân thủ. `ReentrantLock` trong ví dụ xử lý các luồng cùng JVM; nếu dùng nhiều instance writer, cần một đối tượng khóa chung trong tiến trình hoặc một thành phần writer duy nhất. Nếu `FileLock` ném `OverlappingFileLockException`, đó là dấu hiệu vùng khóa chồng lấn trong cùng JVM, không phải lỗi cần bỏ qua.

## Thay thế tệp: ACK sau publish

Với tệp snapshot hoặc cấu hình, hệ thống thường ghi phiên bản mới vào tệp tạm, force tệp đó, rồi move sang tên chính thức. Caller chỉ nên nhận `DURABLE` sau khi bước publish hoàn tất và các yêu cầu đồng bộ metadata cần thiết đã được đáp ứng.

```text
write temp
    |
    v
force(temp, true)
    |
    v
atomic move temp -> current
    |
    v
sync directory metadata (nếu nền tảng hỗ trợ và hợp đồng yêu cầu)
    |
    v
ACK DURABLE
```

`ATOMIC_MOVE` bảo vệ tính nguyên tử của thay đổi tên trong phạm vi provider/hệ thống tệp hỗ trợ. Nó không tự bảo đảm dữ liệu tệp đã được force và không tự đồng bộ metadata thư mục. Java NIO không có một cách portable thống nhất để force thư mục trên mọi nền tảng. Nếu hợp đồng cần chịu được mất điện ngay sau rename, phải kiểm tra khả năng cụ thể của hệ điều hành và provider, hoặc dùng một giao thức generation/manifest phù hợp.

Nếu ứng dụng chỉ force tệp tạm rồi move, nó có thể cam kết rằng nội dung tệp đã được đồng bộ theo khả năng của nền tảng và tên mới đã được công bố trong lúc hệ thống đang hoạt động. Nhưng không nên khẳng định rename chắc chắn sống sót qua mọi tình huống power loss nếu chưa đồng bộ metadata thư mục theo cách nền tảng hỗ trợ.

## Bất định khi ACK bị mất

Một tình huống quan trọng: dữ liệu đã được force thành công, nhưng tiến trình bị dừng hoặc kết nối bị ngắt trước khi caller nhận phản hồi. Caller chỉ thấy timeout và không biết thao tác đã commit hay chưa.

```text
Caller                 Storage service
  |                           |
  |---- write request ------->|
  |                           | append record
  |                           | force(true) succeeds
  |                           | commit is durable
  |<--- response lost --------X process/network fails
  |
  | timeout; caller retries
```

Nếu retry tạo một bản ghi mới, một yêu cầu có thể được thực hiện hai lần. Vì vậy, timeout không đồng nghĩa thao tác thất bại. Hệ thống cần hỗ trợ idempotency:

- Caller gửi một `requestId` duy nhất cho thao tác logic.
- `requestId` được lưu trong bản ghi hoặc journal cùng dữ liệu.
- Khi retry, writer kiểm tra request ID đã commit chưa.
- Nếu đã commit, trả lại kết quả cũ mà không ghi thêm một bản ghi nghiệp vụ mới.
- Nếu chưa commit, thực hiện thao tác và ghi nhận request ID cùng commit.

Để tránh race giữa hai retry đồng thời, việc kiểm tra request ID và ghi bản ghi mới phải nằm trong cùng vùng khóa hoặc cùng giao thức commit. Chỉ giữ một map request ID trong RAM là chưa đủ vì map mất khi tiến trình khởi động lại.

## Group commit: cân bằng độ trễ và thông lượng

Gọi `force(true)` sau mỗi bản ghi tạo ra một điểm xác nhận rõ ràng nhưng có thể làm giảm thông lượng đáng kể. Với workload có nhiều yêu cầu, có thể gom một nhóm bản ghi vào log rồi force một lần. Sau khi force hoàn tất, writer xác nhận durable cho tất cả bản ghi trong nhóm.

```text
Request A --+
Request B --+--> append A, B, C --> force(true) --> ACK A, B, C
Request C --+
```

Nếu một batch gồm 100 yêu cầu, caller đầu tiên có thể phải chờ đến khi batch đầy hoặc hết thời gian gom nhóm. Đổi lại, một lần force phục vụ nhiều bản ghi.

Thiết kế group commit cần quy định:

- Kích thước batch tối đa.
- Khoảng chờ tối đa trước khi force.
- Thứ tự sequence của các bản ghi.
- Thời điểm mỗi future/callback được hoàn tất.
- Hành vi khi force thất bại.
- Cách xử lý khi writer dừng trước khi batch được force.

Chỉ xác nhận `DURABLE` cho các bản ghi thuộc batch sau khi force trả về thành công. Nếu writer trả `ACCEPTED` trước đó, caller phải hiểu rằng yêu cầu còn pending và có thể chưa tồn tại trên đĩa.

Nếu force thất bại, không xác nhận durable cho batch. Một phần byte có thể vẫn được lưu trong page cache hoặc thiết bị; sau restart, reader phải dựa vào framing/checksum/journal để xác định bản ghi hoàn chỉnh. Caller có thể retry bằng cùng request ID để tránh ghi trùng.

## Xử lý lỗi trước và sau điểm commit

Không phải mọi exception đều có nghĩa dữ liệu chắc chắn chưa được ghi. Ví dụ, `force()` có thể báo lỗi sau khi một phần dữ liệu đã được hệ thống tiếp nhận. Một lỗi khi gửi response xảy ra sau commit cũng không đảo ngược dữ liệu đã bền vững.

| Thời điểm lỗi | Trạng thái có thể xảy ra | Cách phản hồi và phục hồi |
|---|---|---|
| Trước khi mở tệp | Chưa ghi dữ liệu | Báo thất bại; caller có thể retry |
| Trong lúc serialize | Chưa có frame hoàn chỉnh trên tệp | Không ACK; ghi log lỗi và giải phóng tài nguyên |
| Trong lúc write | Có thể có frame một phần | Không ACK durable; phục hồi kiểm tra tail và checksum |
| Sau write, trước force | Byte có thể nằm trong OS cache | Chỉ báo `WRITTEN` nếu API định nghĩa rõ; không báo durable |
| Trong lúc force | Kết quả durability có thể không xác định | Không ACK durable; tra cứu theo request ID sau restart hoặc retry idempotent |
| Sau force, trước response | Commit có thể đã bền vững | Caller timeout không chứng minh thất bại; retry cùng request ID |
| Sau atomic move, trước sync thư mục | Tên đã được công bố khi hệ thống chạy; khả năng tồn tại sau power loss tùy nền tảng | Phục hồi kiểm tra manifest/generation; không overpromise |
| Sau ACK durable | Caller đã được xác nhận theo hợp đồng | Khởi động lại phải khôi phục được dữ liệu theo mức đã cam kết |

Điểm khó nhất là trạng thái không xác định. Khi lỗi xảy ra trong hoặc ngay sau `force`, ứng dụng không thể luôn suy ra từ exception rằng không byte nào được lưu. Thiết kế tốt dùng request ID, sequence, journal và quy trình recovery để giải quyết trạng thái này.

## Phục hồi và xác định bản ghi đã commit

Một log có thể dùng sequence number và checksum để nhận diện các bản ghi hoàn chỉnh. Khi khởi động:

1. Đọc header của log và xác minh magic/version.
2. Quét từng frame theo thứ tự.
3. Kiểm tra length nằm trong giới hạn.
4. Đọc đủ payload và checksum.
5. Xác minh checksum và sequence tăng đúng quy tắc.
6. Xác định điểm cuối hợp lệ.
7. Xử lý tail chưa hoàn chỉnh theo chính sách; không tự động bỏ qua lỗi checksum ở giữa log.
8. Dựng lại chỉ mục và tập request ID đã commit.

Nếu mỗi ACK durable chỉ được gửi sau force thành công, mọi bản ghi đã ACK phải xuất hiện trong phần dữ liệu phục hồi được theo hợp đồng của hệ thống lưu trữ. Các bản ghi chưa ACK có thể vẫn xuất hiện nếu force đã thành công nhưng response bị mất; caller phải tra cứu bằng request ID thay vì giả định chúng không tồn tại.

Nếu dùng snapshot và manifest, manifest nên trỏ đến generation đã được ghi và xác minh. Chỉ công bố manifest sau khi tệp dữ liệu generation đã force. Nếu có nhiều tệp liên quan, manifest là điểm commit logic; recovery chọn generation được manifest xác nhận và dọn các generation chưa công bố sau khi kiểm tra chúng không còn được tham chiếu.

## Không xác nhận durable trước khi cập nhật chỉ mục

Giả sử dữ liệu chính nằm trong `records.log` và chỉ mục nằm trong `records.idx`. Nếu writer ghi và force log, rồi ACK durable trước khi cập nhật chỉ mục, caller có thể truy vấn ngay nhưng không tìm thấy bản ghi. Nếu writer cập nhật index trước khi log bền vững, index có thể trỏ đến dữ liệu không tồn tại sau crash.

Một số cách thiết kế:

- Coi log là nguồn sự thật; index có thể tái tạo. ACK sau khi log được force, rồi cập nhật index đồng bộ hoặc bất đồng bộ theo hợp đồng đọc.
- Ghi dữ liệu và index thành generation mới, force cả hai rồi công bố một manifest duy nhất.
- Dùng journal ghi lại thay đổi index để recovery có thể phát lại.

Nếu index có thể trễ, API cần phân biệt “bản ghi đã durable” với “bản ghi đã được lập chỉ mục và có thể truy vấn qua index”. Hai điều này không nhất thiết xảy ra cùng lúc.

## Thiết kế API bất đồng bộ

Với một writer chạy nền, API có thể trả về hai giai đoạn:

```java
CompletionStage<WriteReceipt> submit(WriteRequest request);
```

Hợp đồng cần nói rõ `CompletionStage` hoàn tất ở thời điểm nào. Nếu future hoàn tất ngay sau khi enqueue, nó chỉ đại diện `ACCEPTED`. Nếu future chỉ hoàn tất sau `force(true)` và commit, nó đại diện `DURABLE`.

Một thiết kế minh bạch có thể tách hai future:

```java
record WriteReceipt(
    String requestId,
    long sequence,
    WriteStatus status
) {}

enum WriteStatus {
    ACCEPTED,
    WRITTEN,
    DURABLE
}

record PendingWrite(
    CompletionStage<WriteReceipt> accepted,
    CompletionStage<WriteReceipt> durable
) {}
```

`accepted` hoàn tất khi queue nhận yêu cầu; `durable` hoàn tất sau khi writer đã ghi, force và cập nhật trạng thái commit theo chính sách. Trong nhiều API, chỉ cần một future `durable` là đủ; điều quan trọng là không gọi một future hoàn tất sớm là “write succeeded” nếu caller có thể hiểu nhầm đó là dữ liệu đã bền vững.

Nếu queue đầy hoặc writer dừng, API cần trả lỗi rõ ràng. Nếu caller hủy future sau khi writer đã bắt đầu ghi, việc hủy không tự rollback thao tác tệp. Hợp đồng nên mô tả cancellation chỉ dừng chờ kết quả hay thực sự có thể hủy operation trước điểm commit.

## Đo lường chi phí ACK durable

Để chọn chính sách phù hợp, hãy đo:

- Độ trễ từ lúc nhận request đến `write()` hoàn tất.
- Độ trễ từ lúc nhận request đến `force()` hoàn tất.
- Độ trễ từ lúc nhận request đến publish/manifest commit.
- p50, p95, p99 và p99.9 của ACK durable.
- Số bản ghi mỗi lần force khi dùng group commit.
- Số request pending và thời gian chờ trong queue.
- Tỷ lệ lỗi write, force, move và directory sync.
- Số operation cần recovery sau restart.

Nếu `force()` chiếm phần lớn độ trễ, có thể cân nhắc group commit, gom nhiều bản ghi trong một log hoặc thay đổi kiến trúc lưu trữ. Không nên bỏ force chỉ để cải thiện benchmark nếu nghiệp vụ đã cam kết dữ liệu durable trước khi trả lời caller.

## Kiểm thử hợp đồng xác nhận

Kiểm thử cần xác minh cả nội dung trên đĩa lẫn thời điểm API hoàn tất:

1. Gọi write và kiểm tra future chưa báo `DURABLE` trước khi force hoàn tất.
2. Mô phỏng lỗi trước write, giữa write, trước force và trong force.
3. Dừng tiến trình ngay sau force nhưng trước khi gửi response; khởi động lại và tra cứu bằng request ID.
4. Làm mất response sau commit rồi retry; xác minh không tạo giao dịch trùng.
5. Với atomic replace, dừng tiến trình trước và sau move; xác minh reader thấy phiên bản hợp lệ theo hợp đồng.
6. Với group commit, xác minh tất cả bản ghi trong batch chỉ được ACK durable sau force thành công.
7. Với index bất đồng bộ, xác minh API phân biệt durable với searchable/indexed.
8. Kiểm thử trên hệ thống tệp triển khai thực tế, vì force, rename và metadata durability có thể khác nhau giữa nền tảng.
9. Sau mỗi crash test, quét log, kiểm tra checksum và so sánh các request đã ACK với dữ liệu phục hồi được.

Một test chỉ kiểm tra phương thức trả về `true` là chưa đủ. Cần kiểm tra trạng thái sau khi đóng tiến trình và mở lại tệp; với yêu cầu chịu mất điện, phải thử trên môi trường có khả năng mô phỏng hoặc kiểm tra crash/power loss phù hợp.

## Quy trình chọn điểm xác nhận

Trước khi triển khai, hãy trả lời:

1. **Caller cần biết điều gì?** Yêu cầu đã được nhận, byte đã ghi hay dữ liệu đã bền vững?
2. **Mức mất dữ liệu chấp nhận được là bao nhiêu?** Một số giây telemetry hay không được mất giao dịch đã xác nhận?
3. **Điểm commit nằm ở đâu?** Sau force của log, sau publish snapshot hay sau khi manifest đã được đồng bộ?
4. **Có nhiều tệp hoặc chỉ mục không?** Xác định thứ tự ghi và điểm commit chung.
5. **Nếu response bị mất thì retry thế nào?** Dùng request ID và thao tác idempotent.
6. **Có thể gom nhiều force không?** Chọn group commit với giới hạn thời gian chờ rõ ràng.
7. **Recovery chứng minh điều gì?** Mọi request đã ACK durable phải được phục hồi; request chưa ACK có thể đã commit và phải tra cứu.
8. **Đã đo trên hệ thống tệp thực tế chưa?** Đo latency và kiểm thử crash trên môi trường triển khai.

## Kết luận

Thời điểm xác nhận ghi thành công là một phần của hợp đồng API và chính sách durability. `write()` và `flush()` không đồng nghĩa dữ liệu đã bền vững; với tệp cục bộ, `FileChannel.force()` hoặc `FileDescriptor.sync()` là các cơ chế yêu cầu đồng bộ mạnh hơn, nhưng vẫn cần xem xét atomic publish và metadata thư mục. Hãy chỉ trả `DURABLE` sau khi điểm commit được định nghĩa đã hoàn tất, dùng request ID để xử lý trường hợp commit thành công nhưng response bị mất, và kiểm thử phục hồi sau crash. Nếu ưu tiên thông lượng, group commit có thể giảm số lần force, miễn là caller chỉ được ACK sau khi batch của họ thực sự đạt mức bền vững đã cam kết.
