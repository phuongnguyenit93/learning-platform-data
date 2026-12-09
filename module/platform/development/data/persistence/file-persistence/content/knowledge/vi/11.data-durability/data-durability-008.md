# Lựa chọn đồng bộ từng bản ghi, từng khối hoặc theo chu kỳ

## 1. Vì sao phải chọn tần suất đồng bộ?

Khi ghi dữ liệu vào tệp, ứng dụng thường có thể hoàn tất nhiều lần write() trước khi yêu cầu hệ điều hành đồng bộ dữ liệu xuống thiết bị lưu trữ. Lệnh đồng bộ như FileChannel.force() có chi phí I/O và độ trễ riêng. Gọi nó sau mọi bản ghi giúp giảm khoảng thời gian dữ liệu chưa được yêu cầu lưu bền vững, nhưng có thể làm giảm throughput đáng kể.

Một log ghi vài nghìn bản ghi mỗi giây có thể tạo ra hàng nghìn lần force nếu đồng bộ từng bản ghi. Nếu gom nhiều bản ghi rồi force một lần, chi phí đồng bộ được chia sẻ cho cả nhóm. Đổi lại, các bản ghi trong nhóm chưa được xác nhận bền vững cho đến khi lần force đó hoàn tất.

Ba chính sách thường gặp:

- **Đồng bộ từng bản ghi:** ghi một bản ghi, force, rồi mới xác nhận bản ghi đã commit.
- **Đồng bộ từng khối (batch/group commit):** ghi một nhóm bản ghi hoặc một lượng byte, force một lần, rồi xác nhận cả nhóm.
- **Đồng bộ theo chu kỳ:** ghi liên tục và force theo khoảng thời gian định trước; bản ghi mới ghi có thể ở trạng thái chờ đồng bộ trong khoảng giữa hai lần force.

Không có chính sách nào tốt nhất cho mọi workload. Lựa chọn cần cân bằng ba yếu tố:

1. Mức mất dữ liệu tối đa nghiệp vụ chấp nhận được.
2. Độ trễ từ lúc ghi đến lúc có thể xác nhận commit.
3. Throughput và chi phí I/O của thiết bị.

## 2. Phân biệt ghi xong, nhìn thấy và commit bền vững

Một lần write() trả về bình thường chỉ cho biết dữ liệu đã được chấp nhận bởi channel theo hợp đồng của API. Nếu đang dùng BufferedOutputStream hoặc BufferedWriter, dữ liệu còn có thể nằm trong bộ đệm Java cho đến khi flush hoặc close.

Sau khi dữ liệu được đẩy xuống hệ điều hành, reader khác trên một hệ thống tệp cục bộ có thể quan sát dữ liệu mới. Tuy nhiên, dữ liệu vẫn có thể nằm trong page cache hoặc cache của thiết bị.

Vì vậy, một repository nên định nghĩa các trạng thái riêng:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Accepted | Ứng dụng đã nhận yêu cầu ghi |
| Written | Byte đã được ghi qua channel, nhưng chưa nhất thiết được force |
| Visible | Reader có thể quan sát dữ liệu theo giao thức của hệ thống |
| Durable | Lần force/sync cần thiết đã hoàn tất theo hợp đồng của nền tảng |
| Committed | Ứng dụng cho phép caller dựa vào bản ghi theo chính sách đã công bố |

Một ứng dụng có thể xác nhận Accepted ngay sau khi đưa yêu cầu vào hàng đợi, nhưng chỉ xác nhận Durable sau khi force thành công. Không nên dùng một boolean success duy nhất nếu caller cần phân biệt hai mốc này.

Ví dụ, khi API trả về “đã lưu thành công”, caller có thể hiểu rằng dữ liệu đã bền vững sau sự cố. Nếu hệ thống chỉ mới enqueue bản ghi hoặc ghi vào page cache, thông báo đó đang hứa mức bảo đảm cao hơn thực tế.

## 3. Các mức đồng bộ trong Java

Các API thường dùng:

| API | Cách hoạt động | Phạm vi |
| --- | --- | --- |
| BufferedWriter.flush() | Đẩy ký tự khỏi buffer của writer | Không yêu cầu đồng bộ vật lý |
| BufferedOutputStream.flush() | Đẩy byte khỏi buffer của stream | Không yêu cầu đồng bộ vật lý |
| FileChannel.force(false) | Yêu cầu đồng bộ nội dung tệp đã thay đổi | Phù hợp khi metadata tệp không cần đồng bộ theo yêu cầu riêng |
| FileChannel.force(true) | Yêu cầu đồng bộ nội dung và metadata của tệp | Dùng khi metadata tệp cũng thuộc hợp đồng durability |
| FileDescriptor.sync() | Yêu cầu đồng bộ dữ liệu và metadata đã sửa của file descriptor | Dùng với các stream dựa trên FileDescriptor |
| StandardOpenOption.DSYNC | Yêu cầu đồng bộ nội dung cho các cập nhật | Đồng bộ theo từng cập nhật ghi |
| StandardOpenOption.SYNC | Yêu cầu đồng bộ nội dung và metadata cho các cập nhật | Đồng bộ theo từng cập nhật ghi |

flush() và close() không thay thế force() hoặc sync(). Khi dùng FileChannel trực tiếp, thường nên chọn force(false) hoặc force(true) theo yêu cầu cụ thể. force(false) chỉ yêu cầu đồng bộ nội dung; metadata như kích thước tệp có thể không được đồng bộ theo cùng yêu cầu. Với log append, kích thước tệp quyết định vị trí EOF và là một phần của khả năng phục hồi, vì vậy ví dụ bên dưới dùng force(true). force(false) phù hợp hơn khi metadata không thuộc hợp đồng commit, chẳng hạn vùng tệp đã được cấp phát trước. Việc tạo entry thư mục vẫn là vấn đề riêng.

DSYNC và SYNC là tùy chọn mở channel. Chúng yêu cầu đồng bộ ở từng thao tác cập nhật, có thể hữu ích khi cần hành vi đồng bộ liên tục. Tuy nhiên, chúng có thể làm mỗi lần write() đắt hơn đáng kể. Chúng cũng không biến một record gồm nhiều lần write thành giao dịch nguyên tử.

## 4. Chính sách 1: đồng bộ từng bản ghi

Với chính sách này, ứng dụng ghi hoàn chỉnh một record rồi gọi force trước khi xác nhận record đó đã bền vững.

~~~text
Ghi record A
    |
    v
force()
    |
    v
Xác nhận A đã durable
    |
    v
Ghi record B
    |
    v
force()
    |
    v
Xác nhận B đã durable
~~~

Ví dụ dùng FileChannel append một record đã được đóng khung (framing):

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendAndForce(
        FileChannel channel,
        byte[] encodedRecord) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("Không có tiến triển khi ghi record");
        }
    }

    // Log append thay đổi cả nội dung và kích thước tệp.
    channel.force(true);
}
~~~

Đoạn mã giả định channel đã được mở với CREATE, WRITE và APPEND, và chỉ có một writer hoặc các writer đã được điều phối bằng một giao thức khóa. encodedRecord phải chứa đầy đủ header, length, payload và checksum nếu định dạng yêu cầu.

force(true) yêu cầu đồng bộ metadata của tệp log cùng nội dung. Nếu đây là lần đầu tạo tệp, entry tên tệp trong thư mục cha vẫn là metadata riêng; yêu cầu durability nghiêm ngặt qua mất điện cần xem xét đồng bộ thư mục bằng cơ chế phù hợp nền tảng.

Caller chỉ nên xác nhận record đã đạt mức durability đã chọn sau khi appendAndForce() trả về bình thường. Nếu force ném IOException, trạng thái thực tế có thể không rõ: một phần hoặc toàn bộ dữ liệu có thể đã được ghi xuống thiết bị, nhưng ứng dụng không có xác nhận thành công. Không nên tự động ghi lại cùng record mà không có ID chống trùng hoặc quy trình phục hồi.

### Ưu điểm

- Cửa sổ dữ liệu chưa được force nhỏ.
- Dễ định nghĩa thời điểm commit: force của record hoàn tất.
- Dễ xác định record nào đã được xác nhận cho caller.
- Phù hợp dữ liệu mà mất một bản ghi đã xác nhận gây hậu quả lớn.

### Hạn chế

- Mỗi record tạo thêm một lần đồng bộ.
- Throughput có thể bị giới hạn bởi độ trễ force của thiết bị.
- Tăng số lần I/O đồng bộ và có thể làm tăng độ trễ p95/p99.
- Khi tải cao, nhiều lần force nhỏ có thể không tận dụng được khả năng gom I/O của hệ thống.

Chính sách này thường phù hợp với giao dịch ít nhưng quan trọng, trạng thái xác nhận thanh toán nội bộ, hoặc nhật ký cần xác nhận từng sự kiện trước khi phản hồi. Cần benchmark vì thiết bị có thể có độ trễ force rất khác nhau.

## 5. Chính sách 2: đồng bộ từng khối hoặc batch

Thay vì force sau từng record, ứng dụng gom nhiều record thành một batch. Batch có thể kết thúc khi đạt một trong các ngưỡng:

- Số bản ghi đạt N.
- Tổng kích thước đạt B byte.
- Thời gian chờ đạt T.
- Caller yêu cầu flush/commit ngay.
- Ứng dụng chuẩn bị đóng hoặc chuyển segment.

~~~text
Record 1 ---+
Record 2    |
Record 3    +--> Ghi batch --> force() --> Xác nhận cả batch
Record 4    |
Record 5 ---+
~~~

Ví dụ ghi một nhóm record rồi force một lần:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.List;

static void appendBatchAndForce(
        FileChannel channel,
        List<byte[]> encodedRecords) throws IOException {

    for (byte[] encodedRecord : encodedRecords) {
        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Không có tiến triển khi ghi batch");
            }
        }
    }

    // Một lần force bao phủ các cập nhật đã ghi qua channel trước đó.
    // Đồng bộ nội dung và metadata của log sau khi ghi hết batch.
    channel.force(true);
}
~~~

Chỉ xác nhận toàn bộ batch đã durable sau khi force trả về bình thường. Nếu force thất bại, không nên xác nhận riêng những record trong batch dựa trên việc write() trước đó đã trả về. Khi phục hồi, hãy quét framing/checksum để tìm record hợp lệ cuối cùng và đối chiếu với trạng thái commit đã lưu.

### Chọn ngưỡng batch

Không nên chỉ dùng số lượng bản ghi. Kích thước payload có thể thay đổi rất lớn. Ví dụ 100 record nhỏ có thể chỉ vài kilobyte, trong khi 100 record lớn có thể chiếm hàng trăm megabyte.

Có thể đặt đồng thời:

- MAX_RECORDS: số bản ghi tối đa trong một batch.
- MAX_BYTES: tổng byte tối đa.
- MAX_WAIT: thời gian chờ tối đa từ bản ghi đầu tiên trong batch.

Khi đạt bất kỳ ngưỡng nào, writer chốt batch và force. Kết hợp ngưỡng kích thước với thời gian chờ giúp tránh trường hợp lưu lượng thấp khiến batch không bao giờ đủ số bản ghi.

### Ưu điểm

- Một lần force có thể xác nhận nhiều bản ghi.
- Tăng throughput khi workload có nhiều lần ghi nhỏ.
- Có thể kiểm soát kích thước I/O và độ trễ bằng các ngưỡng batch.
- Dễ triển khai group commit với một writer duy nhất.

### Hạn chế

- Bản ghi đầu tiên trong batch phải chờ các bản ghi tiếp theo hoặc timeout.
- Nếu sự cố xảy ra trước force, cả batch chưa được xác nhận có thể bị mất.
- Cần quản lý hàng đợi, backpressure và bộ nhớ cho batch.
- Lỗi ở giữa batch có thể để lại record cuối chưa hoàn chỉnh.

## 6. Group commit và xác nhận cho nhiều caller

Group commit là kỹ thuật nhiều yêu cầu ghi chia sẻ cùng một lần đồng bộ. Mỗi caller có thể nhận một sequence number riêng. Writer ghi các record theo thứ tự, gọi force một lần, rồi đánh dấu tất cả sequence đến ranh giới đó là durable.

~~~text
Caller A --> seq 101 --+
Caller B --> seq 102   |
Caller C --> seq 103   +--> Single writer --> force()
Caller D --> seq 104   |                       |
Caller E --> seq 105 --+                       v
                                       durableSequence = 105
                                       hoàn tất future 101..105
~~~

Có thể duy trì hai sequence:

- appendedSequence: sequence cuối đã được ghi qua channel.
- durableSequence: sequence cuối đã nằm trong một batch force thành công.

Invariant quan trọng là durableSequence không được vượt appendedSequence. Chỉ các yêu cầu có sequence nhỏ hơn hoặc bằng durableSequence mới được xác nhận durable.

Một API có thể trả về một receipt:

~~~java
import java.util.concurrent.CompletionStage;

final class AppendReceipt {
    private final long sequence;
    private final CompletionStage<Void> durable;

    AppendReceipt(long sequence, CompletionStage<Void> durable) {
        this.sequence = sequence;
        this.durable = durable;
    }

    long getSequence() {
        return sequence;
    }

    CompletionStage<Void> durable() {
        return durable;
    }
}
~~~

Caller có thể biết yêu cầu đã được tiếp nhận và theo dõi khi nào nó được force. Nếu ứng dụng cần trả lời ngay khi enqueue, cần gọi trạng thái đó là accepted hoặc queued, không gọi là durable.

Khi một lần force thành công, writer hoàn tất các future thuộc batch đó. Khi force thất bại, các future đang chờ phải được hoàn tất exceptionally hoặc chuyển sang trạng thái không xác định để phục hồi; không được để chúng chờ vô hạn.

## 7. Chính sách 3: đồng bộ theo chu kỳ thời gian

Với chính sách này, writer ghi liên tục nhưng chỉ force theo một chu kỳ, ví dụ mỗi 100 ms, 500 ms hoặc 1 giây.

~~~text
Ghi A --- Ghi B --- Ghi C --- force()
                                  |
Ghi D --- Ghi E --- Ghi F --- force()
                                  |
Ghi G --- Ghi H --- Ghi I --- force()
~~~

Một vòng lặp writer đơn luồng có thể triển khai ý tưởng như sau:

~~~text
pending = danh sách record đã ghi nhưng chưa force
deadline = thời điểm force kế tiếp

while ứng dụng còn chạy:
    chờ record mới tối đa đến deadline
    nếu nhận record:
        ghi đầy đủ record vào channel
        thêm receipt vào pending

    nếu đã đến deadline hoặc pending đạt ngưỡng:
        channel.force(true) // nội dung và metadata của log
        nếu thành công:
            đánh dấu mọi receipt trong pending là durable
            xóa pending
        nếu thất bại:
            đánh dấu lỗi cho pending và dừng nhận ghi mới
        đặt deadline tiếp theo
~~~

Dùng một writer loop giúp thao tác ghi, force và cập nhật durableSequence diễn ra theo cùng một thứ tự. Tránh để một scheduler force channel đồng thời với một writer khác mà không có giao thức đồng bộ rõ ràng.

Nếu dùng ScheduledExecutorService, có thể chạy cả tác vụ ghi và tác vụ force trên cùng một executor đơn luồng. Khi đó, tác vụ force được xếp sau các tác vụ ghi đã được nhận trước nó. Cần xử lý hàng đợi quá tải, lỗi I/O và shutdown để không bỏ sót batch cuối.

### Thời gian chờ không phải cam kết cứng

Chu kỳ 500 ms không có nghĩa mọi record chắc chắn được force trong tối đa 500 ms. Thread có thể bị trì hoãn, executor có thể có backlog, force có thể mất nhiều thời gian, hoặc hệ điều hành đang chịu tải.

Khoảng thời gian thực tế giữa hai lần force thành công có thể dài hơn cấu hình. Vì vậy, chu kỳ là mục tiêu vận hành để giới hạn cửa sổ mất dữ liệu trong điều kiện bình thường, không phải một giới hạn tuyệt đối khi hệ thống quá tải hoặc thiết bị gặp lỗi.

### Xác nhận caller trong chế độ periodic

Có hai hợp đồng phổ biến:

1. **Ack khi đã ghi:** caller nhận phản hồi sớm sau khi write hoàn tất. Caller phải biết rằng dữ liệu vẫn đang chờ force và có thể mất nếu sự cố xảy ra.
2. **Ack khi đã force:** caller nhận future/receipt ngay, nhưng chỉ coi thao tác thành công khi future hoàn tất sau lần force kế tiếp.

Hợp đồng thứ hai giữ được ý nghĩa “save thành công nghĩa là durable”, nhưng độ trễ phản hồi phụ thuộc chu kỳ. Hợp đồng thứ nhất giảm độ trễ nhưng đòi hỏi caller chấp nhận trạng thái pending.

## 8. So sánh ba chính sách

| Tiêu chí | Từng bản ghi | Từng batch/khối | Theo chu kỳ |
| --- | --- | --- | --- |
| Số lần force | Gần bằng số record | Một lần mỗi batch | Khoảng một lần mỗi chu kỳ khi có dữ liệu |
| Độ trễ commit | Thấp nếu force nhanh, nhưng phụ thuộc I/O | Chờ batch đầy hoặc timeout | Chờ đến lần force kế tiếp |
| Throughput | Có thể thấp khi nhiều record nhỏ | Thường tốt với tải lớn | Tốt nếu gom được nhiều ghi |
| Cửa sổ mất dữ liệu chưa force | Nhỏ nhất | Tối đa một batch đang chờ | Xấp xỉ chu kỳ cộng độ trễ thực thi |
| Bộ nhớ chờ | Thấp | Cần chứa batch | Cần chứa record trong khoảng chờ |
| Độ phức tạp | Thấp | Trung bình | Trung bình đến cao |
| Phù hợp | Ghi ít, mỗi record quan trọng | Tải cao, batch rõ ràng | Workload liên tục, chấp nhận RPO theo thời gian |

Trong thực tế, nhiều hệ thống kết hợp batch và chu kỳ: force khi đủ N record, đủ B byte hoặc hết T thời gian, tùy điều kiện nào đến trước. Đây thường là điểm cân bằng dễ kiểm soát hơn việc chỉ chọn một ngưỡng.

## 9. Mô hình chi phí và ảnh hưởng đến độ trễ

Giả sử:

- λ là tốc độ ghi, tính bằng record mỗi giây.
- N là số record tối đa trong batch.
- T là chu kỳ force, tính bằng giây.
- L là độ trễ trung bình của một lần force.
- R là kích thước trung bình của một record.

Với force từng record, số lần force xấp xỉ λ lần mỗi giây khi hệ thống có tải liên tục.

Với batch cố định N record, số lần force xấp xỉ λ/N lần mỗi giây nếu batch luôn đầy.

Với periodic interval T, số lần force tối đa theo lịch là khoảng 1/T mỗi giây khi luôn có dữ liệu chờ; nếu không có dữ liệu mới, không cần force.

Đây là mô hình gần đúng. Hệ điều hành, thiết bị, kích thước dữ liệu, cache, mức tải và thời gian force thực tế có thể làm kết quả khác đi.

### Độ trễ của batch

Nếu record đến đều và batch có N record, record đầu tiên có thể phải chờ gần N/λ giây để batch đầy, sau đó cộng thêm thời gian force. Record cuối chờ ít hơn. Khi tải thấp, batch có thể phải chờ timeout.

### Độ trễ của periodic

Với chu kỳ T, một record vừa đến ngay sau lần force có thể chờ gần T giây trong điều kiện bình thường, sau đó cộng thời gian force và độ trễ hàng đợi. Nếu executor bị nghẽn, thời gian có thể dài hơn.

### Throughput

Một lần force có chi phí cố định tương đối lớn so với một lần ghi nhỏ. Gom nhiều record giúp phân bổ chi phí đó cho nhiều record. Tuy nhiên, batch quá lớn làm tăng độ trễ, bộ nhớ và lượng dữ liệu chưa được xác nhận.

Cần đo ít nhất throughput, p50/p95/p99 commit latency và số byte đang chờ force. Không nên chỉ đo thời gian write() vì điều đó bỏ qua phần chi phí đồng bộ quan trọng nhất.

## 10. Chọn ngưỡng theo RPO và SLA

RPO (Recovery Point Objective) là mức dữ liệu tối đa doanh nghiệp chấp nhận mất tính theo thời gian. Nếu chỉ force mỗi T giây, lượng dữ liệu chưa force có thể tương ứng với khoảng thời gian gần T trong điều kiện bình thường.

Tuy nhiên, RPO thực tế có thể lớn hơn T do:

- Scheduler hoặc writer thread bị trì hoãn.
- Hàng đợi ghi quá tải.
- Một lần force kéo dài.
- Thiết bị hoặc hệ thống tệp trả lỗi.
- Ứng dụng tiếp tục nhận ghi trong khi lần force trước chưa hoàn tất.

Nếu RPO yêu cầu rất nhỏ, có thể cần force theo record hoặc batch rất ngắn. Nếu dữ liệu có thể tái tạo, chu kỳ dài hơn có thể hợp lý.

Cũng cần phân biệt RPO của local file với RPO của backup/replication. Force trên một thiết bị không tạo ra bản sao độc lập; nếu thiết bị hỏng hoàn toàn, dữ liệu vẫn có thể mất. Backup và replication cần chính sách riêng.

## 11. Xử lý lỗi khi force thất bại

Một lần force ném IOException có nghĩa ứng dụng không nhận được xác nhận đồng bộ thành công. Không thể kết luận chắc chắn rằng không byte nào đã được ghi xuống thiết bị; một phần hoặc toàn bộ dữ liệu có thể đã tồn tại.

Quy tắc an toàn:

1. Không đánh dấu batch đang chờ là durable.
2. Ngừng nhận hoặc tạm dừng ghi mới theo chính sách lỗi.
3. Ghi log nguyên nhân, sequence range, file path và số byte đã ghi.
4. Khi phục hồi, quét framing và checksum để xác định record hợp lệ cuối.
5. Đối chiếu sequence đã commit với sequence đã ghi.
6. Chỉ retry khi có idempotency key hoặc cơ chế loại bỏ bản ghi trùng.

Nếu write() thất bại giữa một record, tệp có thể kết thúc bằng header hoặc payload chưa đầy đủ. Reader khi khởi động phải phát hiện record dở dang thay vì đọc nó như một bản ghi hợp lệ.

Nếu force thất bại sau khi toàn bộ record đã được ghi, một lần thử force tiếp theo có thể thành công, nhưng phải được điều phối và ghi nhận. Không được gửi ack durable trước khi lần thử thành công.

## 12. Phục hồi sau crash với batch và periodic

Một log append-only nên có framing cho từng record, ví dụ:

~~~text
+--------+---------+----------+----------+----------+
| Magic  | Version | Sequence | Length   | Payload  |
+--------+---------+----------+----------+----------+
| Checksum                                      |
+-----------------------------------------------+
~~~

Khi khởi động:

1. Đọc header và xác minh magic/version.
2. Kiểm tra length không âm và không vượt giới hạn cấu hình.
3. Đọc đủ payload và checksum.
4. Tính lại checksum.
5. Chấp nhận record hợp lệ và tăng sequence.
6. Dừng tại record bị cắt cụt hoặc checksum sai.
7. Áp dụng chính sách: cắt phần đuôi lỗi, lưu vùng lỗi để điều tra hoặc phục hồi từ backup.

Nếu có một checkpoint lưu durableSequence, checkpoint đó cũng phải được ghi bền vững theo giao thức phù hợp. Không nên chỉ cập nhật sequence trong bộ nhớ rồi giả định nó còn sau crash.

Một thiết kế tốt làm cho quá trình phục hồi có thể xác định chính xác record nào được chấp nhận và record nào cần retry. Sequence number và idempotency key giúp tránh xử lý trùng khi caller không biết yêu cầu cuối cùng đã được force hay chưa.

## 13. Điều phối nhiều writer

Nếu nhiều thread cùng ghi một FileChannel, thứ tự các lần write và force phải được định nghĩa. Nếu nhiều process cùng append một tệp, cần khóa liên tiến trình hoặc một writer process duy nhất.

Một kiến trúc phổ biến là:

~~~text
Thread A ----+
Thread B ----+--> Queue --> Single writer --> FileChannel
Thread C ----+                    |
                                  +--> Batch builder
                                  |
                                  +--> force()
                                  |
                                  +--> Complete durable receipts
~~~

Một writer duy nhất giúp:

- Xác định thứ tự record.
- Tạo batch nhất quán.
- Biết chính xác sequence nào được force.
- Tránh hai thread cùng sửa trạng thái pending.
- Đơn giản hóa xử lý lỗi và shutdown.

Nếu dùng FileLock, mọi process phải tuân thủ cùng quy ước khóa. FileLock không tự bảo vệ khỏi chương trình bên ngoài bỏ qua khóa, không thay thế khóa trong bộ nhớ cho các thread và không tự đồng bộ dữ liệu xuống thiết bị.

## 14. Shutdown an toàn và force batch cuối

Khi ứng dụng đóng bình thường, không được bỏ quên các record đang chờ force.

Một trình tự shutdown nên là:

1. Ngừng nhận yêu cầu ghi mới.
2. Đợi các yêu cầu đã được chấp nhận hoàn tất write.
3. Force batch cuối nếu còn dữ liệu pending.
4. Hoàn tất hoặc báo lỗi cho các receipt đang chờ.
5. Đóng FileChannel.
6. Dừng writer thread và giải phóng khóa.

Nếu force batch cuối thất bại, shutdown phải báo lỗi hoặc ghi trạng thái phục hồi cần thiết. Không được âm thầm đóng channel rồi báo thành công.

Shutdown hook không phải bảo đảm cho mất điện hoặc kill -9; hệ điều hành có thể không cho ứng dụng cơ hội chạy hook. Chính sách periodic/batch phải được thiết kế để chịu được việc tiến trình dừng bất ngờ.

## 15. Ví dụ cấu hình chính sách

Có thể biểu diễn chính sách đồng bộ bằng cấu hình:

~~~java
enum SyncMode {
    PER_RECORD,
    PER_BATCH,
    PERIODIC
}

final class SyncPolicy {
    private final SyncMode mode;
    private final int maxRecords;
    private final long maxBytes;
    private final long intervalMillis;

    SyncPolicy(SyncMode mode, int maxRecords, long maxBytes, long intervalMillis) {
        if (maxRecords < 1) {
            throw new IllegalArgumentException("maxRecords phải >= 1");
        }
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes phải >= 1");
        }
        if (intervalMillis < 1) {
            throw new IllegalArgumentException("intervalMillis phải >= 1");
        }

        this.mode = mode;
        this.maxRecords = maxRecords;
        this.maxBytes = maxBytes;
        this.intervalMillis = intervalMillis;
    }
}
~~~

Ví dụ cấu hình:

~~~java
SyncPolicy critical = new SyncPolicy(
        SyncMode.PER_RECORD, 1, 64 * 1024, 1);

SyncPolicy highThroughput = new SyncPolicy(
        SyncMode.PER_BATCH, 500, 4 * 1024 * 1024, 100);

SyncPolicy steadyLog = new SyncPolicy(
        SyncMode.PERIODIC, 1000, 8 * 1024 * 1024, 500);
~~~

Các con số chỉ là điểm bắt đầu để thử nghiệm. Với PER_RECORD, maxRecords và interval không còn là ngưỡng quyết định chính. Với PER_BATCH, cần force khi đạt maxRecords, maxBytes hoặc timeout. Với PERIODIC, cần force theo deadline và có thể thêm ngưỡng maxBytes để tránh batch quá lớn.

Trong hệ thống thực tế, cấu hình nên được xác thực theo giới hạn bộ nhớ, throughput và RPO. Không nên cho phép interval quá dài hoặc maxBytes quá lớn mà không có cảnh báo vận hành.

## 16. Quan sát và đo lường

Để biết chính sách đang hoạt động đúng, nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| append_records_total | Tổng số record đã ghi qua channel |
| force_calls_total | Số lần force được gọi |
| force_errors_total | Số lần force thất bại |
| force_duration_ms | Độ trễ của mỗi lần force |
| pending_records | Số record đang chờ force |
| pending_bytes | Số byte đang chờ force |
| oldest_pending_age_ms | Tuổi của record chờ lâu nhất |
| durable_sequence | Sequence cuối đã được force |
| appended_sequence | Sequence cuối đã ghi |
| commit_latency_ms | Thời gian từ enqueue đến durable |
| batch_records | Số record trong mỗi batch |
| batch_bytes | Kích thước mỗi batch |

Các cảnh báo nên có:

- oldest_pending_age_ms vượt ngưỡng SLA.
- pending_bytes tăng liên tục.
- force_errors_total tăng.
- durable_sequence đứng yên trong khi appended_sequence tiếp tục tăng.
- force_duration_ms tăng đột biến.
- Hàng đợi ghi vượt giới hạn.

Khi hàng đợi quá tải, cần backpressure: chặn caller, từ chối yêu cầu mới hoặc giảm tốc độ nhận. Nếu tiếp tục nhận dữ liệu vô hạn trong khi force chậm, heap có thể tăng đến mức gây lỗi bộ nhớ.

## 17. Kiểm thử chính sách đồng bộ

| Tình huống | Điều cần xác minh |
| --- | --- |
| Force sau từng record | Caller chỉ nhận durable sau force thành công |
| Batch đủ số record | Một force xác nhận đúng toàn bộ batch |
| Batch đủ số byte | Không vượt ngưỡng bộ nhớ và force đúng ranh giới |
| Batch không đủ nhưng hết timeout | Batch vẫn được force |
| Periodic writer bị trễ | Pending age được đo và ack không bị gửi sớm |
| Force ném IOException | Receipt pending thất bại hoặc chuyển trạng thái không xác định |
| Write partial hoặc lỗi giữa record | Recovery phát hiện đuôi record không hoàn chỉnh |
| Crash trước force | Record chưa được ack durable có thể mất |
| Crash sau force | Kiểm tra dữ liệu đã xác nhận sau khi khởi động lại |
| Shutdown có pending | Batch cuối được force trước khi đóng |
| Hàng đợi quá tải | Backpressure giữ bộ nhớ trong giới hạn |
| Nhiều writer/process | Thứ tự và khóa được kiểm tra |

Kill tiến trình chỉ kiểm tra phục hồi sau process crash. Nó không chứng minh power-loss durability vì kernel và cache của thiết bị vẫn có thể tiếp tục hoạt động. Muốn kiểm thử mất điện cần môi trường chuyên dụng, VM hoặc thiết bị thử nghiệm có fault injection phù hợp.

## 18. Cách lựa chọn theo workload

| Workload | Chính sách khởi đầu | Lý do |
| --- | --- | --- |
| Giao dịch ít nhưng mỗi giao dịch quan trọng | Per-record | Mỗi phản hồi thành công gắn với một lần force |
| Nhật ký sự kiện lưu lượng cao | Batch theo count/bytes + timeout | Chia sẻ chi phí force mà vẫn giới hạn độ trễ |
| Telemetry có thể mất một khoảng ngắn | Periodic | Tối ưu throughput, chấp nhận RPO theo thời gian |
| Snapshot cấu hình | Temp + force + atomic publish | Công bố một phiên bản hoàn chỉnh |
| Cache có thể tái tạo | Periodic hoặc best effort | Không cần force quá thường xuyên |
| Queue/job state | Group commit với sequence và idempotency | Tăng throughput và hỗ trợ phục hồi |

Đây là điểm khởi đầu, không phải cấu hình cố định. Hãy dựa vào RPO, SLA, kích thước record và kết quả benchmark trên filesystem/thiết bị thực tế.

## 19. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã định nghĩa Durable/Committed chưa? | Caller hiểu chính xác thời điểm được xác nhận |
| Đã chọn per-record, batch hay periodic chưa? | Chính sách gắn với RPO và SLA |
| Batch có giới hạn count và bytes không? | Bộ nhớ pending có giới hạn |
| Có timeout khi batch chưa đầy không? | Không để record chờ vô hạn khi tải thấp |
| Periodic có đo độ trễ thực tế không? | Có pending age và force duration |
| Có một writer điều phối không? | Thứ tự append/force rõ ràng |
| Có xác nhận sau force không? | Không ack durable trước lần force thành công |
| Force thất bại được xử lý thế nào? | Dừng/đánh dấu lỗi và phục hồi có kiểm soát |
| Record có framing và checksum không? | Có thể nhận diện record dở dang |
| Retry có thể tạo trùng không? | Có sequence hoặc idempotency key |
| Shutdown có force batch cuối không? | Pending được xử lý trước khi đóng |
| Có backpressure không? | Hàng đợi và heap không tăng vô hạn |
| Đã benchmark trên thiết bị thật chưa? | Có throughput và p95/p99 commit latency |
| Đã thử crash và restore chưa? | Có bằng chứng phục hồi theo chính sách |

Lựa chọn đồng bộ từng bản ghi, từng khối hoặc theo chu kỳ là quyết định về hợp đồng commit của hệ thống. Khi xác định rõ mốc durable, giới hạn batch, thời gian chờ, cách xác nhận caller và quy trình phục hồi, ứng dụng có thể cân bằng độ bền, độ trễ và throughput mà không hứa mức bảo đảm vượt quá khả năng của hệ thống lưu trữ.
