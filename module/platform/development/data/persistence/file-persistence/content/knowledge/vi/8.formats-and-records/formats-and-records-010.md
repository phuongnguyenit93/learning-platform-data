# Phát hiện bản ghi chưa ghi xong và vùng dữ liệu chưa sử dụng

Trong một kho dữ liệu dựa trên tệp, không phải mọi byte trong tệp đều thuộc về một bản ghi hợp lệ. Ứng dụng có thể bị dừng khi đang ghi, để lại một phần header hoặc payload chưa hoàn chỉnh. Tệp cũng có thể chứa slot đã xóa, vùng dự phòng, khoảng trống được tạo khi mở rộng tệp hoặc các trang chưa được sử dụng. Nếu đọc mọi byte như thể chúng đều là dữ liệu hợp lệ, ứng dụng có thể trả về bản ghi sai, làm hỏng chỉ mục hoặc ghi đè lên dữ liệu còn cần thiết.

Thiết kế định dạng bản ghi vì thế phải trả lời hai câu hỏi: làm sao nhận biết một bản ghi đã được ghi hoàn chỉnh, và làm sao phân biệt vùng dữ liệu đang sử dụng với vùng trống có thể tái sử dụng. Với Java, có thể xây dựng các quy tắc này trên Path, Files, FileChannel và ByteBuffer, kết hợp header, độ dài, checksum, sequence number, commit marker, bitmap hoặc free list.

Bài học này trình bày cách nhận diện bản ghi bị ghi dở, phân biệt phần đuôi chưa hoàn chỉnh với dữ liệu hỏng ở giữa tệp, và quản lý vùng chưa sử dụng một cách nhất quán khi ứng dụng cập nhật hoặc phục hồi dữ liệu.

## 1. Vì sao tệp có thể chứa dữ liệu chưa hoàn chỉnh?

Một lần ghi bản ghi thường gồm nhiều bước: ghi header, ghi payload, ghi checksum, rồi cập nhật thông tin xác nhận bản ghi đã hoàn tất. Nếu tiến trình bị dừng, máy mất điện hoặc thiết bị lưu trữ gặp lỗi giữa các bước, tệp có thể chỉ chứa một phần bản ghi.

Ví dụ, định dạng bản ghi gồm độ dài và payload:

~~~text
+----------------+---------------------------+
| Length: 4 byte | Payload: N byte           |
+----------------+---------------------------+
~~~

Giả sử header khai báo payload dài 100 byte, nhưng tiến trình chỉ ghi được 42 byte trước khi bị dừng. Tệp vẫn có header hợp lệ về hình thức, nhưng không có đủ 100 byte payload. Reader phải nhận ra rằng bản ghi chưa hoàn chỉnh và dừng tại ranh giới hợp lệ trước đó.

Các nguyên nhân thường gặp:

- Tiến trình bị kết thúc khi đang ghi.
- Máy mất điện hoặc hệ điều hành gặp sự cố.
- Thiết bị lưu trữ báo lỗi hoặc hết dung lượng.
- Ứng dụng ghi header và payload qua nhiều lần gọi I/O.
- Nhiều tiến trình cùng ghi mà không phối hợp.
- Một tác vụ bảo trì hoặc compaction bị gián đoạn.

Đóng stream hoặc channel giúp giải phóng tài nguyên, nhưng không biến một chuỗi thao tác ghi nhiều phần thành một giao dịch nguyên tử. Với dữ liệu quan trọng, định dạng phải có cách nhận diện bản ghi hoàn chỉnh và quy trình phục hồi sau khi khởi động lại.

## 2. Thiết kế khung bản ghi có thể kiểm tra

Một bản ghi tuần tự nên có cấu trúc đủ để reader xác định ranh giới, giới hạn kích thước và kiểm tra tính toàn vẹn. Ví dụ:

~~~text
+----------+----------+------------+------------------+----------+------------+
| Magic    | Length   | Sequence   | Payload          | CRC32C   | Commit     |
| 4 byte   | 4 byte   | 8 byte     | N byte           | 4 byte   | 4 byte     |
+----------+----------+------------+------------------+----------+------------+
~~~

Ý nghĩa các trường:

| Trường | Vai trò |
|---|---|
| Magic | Nhận diện loại khung và giúp phát hiện lệch ranh giới |
| Length | Cho biết số byte payload; phải có giới hạn tối đa |
| Sequence | Xác định thứ tự hoặc phiên bản bản ghi |
| Payload | Nội dung nghiệp vụ |
| CRC32C | Phát hiện nhiều dạng hỏng byte trong header và payload |
| Commit marker | Dấu hiệu bổ sung cho biết quy trình ghi đã tới bước công bố |

Định dạng thực tế cần quy định rõ checksum bao phủ những byte nào, thứ tự byte, phiên bản khung, giá trị magic và commit marker. Reader không được tin length trước khi kiểm tra nó không âm, không vượt giới hạn cấu hình và không làm tràn phép tính kích thước khung.

CRC32C phát hiện lỗi ngẫu nhiên nhưng không phải cơ chế chống giả mạo. Nếu dữ liệu có thể bị sửa có chủ đích, cần dùng MAC hoặc chữ ký số với khóa được bảo vệ. Commit marker cũng không tự làm cho cả bản ghi trở thành một thao tác ghi nguyên tử; nó chỉ là một phần của giao thức phát hiện và phục hồi.

## 3. Thế nào là bản ghi hoàn chỉnh?

Một bản ghi chỉ được xem là hợp lệ khi thỏa tất cả điều kiện mà định dạng quy định. Với khung ở trên, reader có thể kiểm tra theo thứ tự:

1. Có đủ byte để đọc toàn bộ header cố định.
2. Magic đúng và version được hỗ trợ.
3. Length nằm trong miền cho phép.
4. Phép tính tổng kích thước khung không tràn số.
5. Toàn bộ payload, checksum và commit marker nằm trong phạm vi tệp.
6. Checksum khớp với dữ liệu được bảo vệ.
7. Commit marker đúng giá trị quy định.
8. Sequence number và các ràng buộc nghiệp vụ không vi phạm quy tắc của kho dữ liệu.

Không nên chỉ dựa vào một dấu hiệu. Tệp có đủ byte chưa chắc dữ liệu đúng; checksum đúng chưa chắc giao dịch đã được công bố; commit marker đúng nhưng header sai cũng không tạo thành bản ghi hợp lệ.

Với bản ghi cố định, kích thước khung có thể biết trước. Với bản ghi biến độ dài, phải đọc và kiểm tra length trước khi cấp phát buffer hoặc tính vị trí kết thúc.

## 4. Phân biệt phần đuôi ghi dở với dữ liệu hỏng ở giữa tệp

Khi quét một tệp tuần tự, có hai tình huống rất khác nhau:

- **Phần đuôi chưa hoàn chỉnh:** reader gặp một header bị cắt ở cuối tệp, hoặc header hợp lệ khai báo một khung dài hơn số byte còn lại. Đây có thể là hậu quả của lần append bị gián đoạn.
- **Lỗi ở giữa tệp:** reader gặp magic, length, checksum hoặc marker không hợp lệ tại một vị trí mà phía sau vẫn còn dữ liệu. Đây có thể là hỏng dữ liệu, ghi đè sai offset hoặc lỗi định dạng.

Không được tự động cắt tệp tại bất kỳ vị trí lỗi nào. Nếu lỗi nằm ở giữa, truncate tại đó có thể xóa nhiều bản ghi hợp lệ ở phía sau. Ngay cả lỗi checksum của khung cuối có đủ byte cũng không chứng minh chắc chắn đó chỉ là một lần ghi dở; nguyên nhân có thể là hỏng lưu trữ hoặc lỗi phần mềm.

Một chính sách thận trọng:

| Tình huống | Phân loại ban đầu | Hành động |
|---|---|---|
| Không đủ byte cho header cuối | Đuôi chưa hoàn chỉnh | Ghi nhận offset cuối hợp lệ; xử lý theo chính sách phục hồi |
| Header cuối hợp lệ nhưng chưa đủ payload hoặc trailer | Đuôi chưa hoàn chỉnh | Không áp dụng bản ghi; cân nhắc truncate sau khi khóa và xác minh |
| Header đầy đủ nhưng magic hoặc length sai | Định dạng hỏng hoặc lệch ranh giới | Dừng, giữ bằng chứng và điều tra |
| Khung đầy đủ nhưng checksum sai | Dữ liệu không hợp lệ | Không âm thầm bỏ qua; phục hồi từ journal/backup hoặc quy trình chuyên biệt |
| Commit marker sai ở khung cuối | Bản ghi chưa được xác nhận hoặc bị hỏng | Kiểm tra giao thức commit; không mặc định xóa nếu chưa có bằng chứng |
| Lỗi checksum ở giữa tệp | Hỏng dữ liệu nghiêm trọng | Dừng quét và phục hồi theo chính sách |

Reader nên trả về trạng thái rõ ràng như COMPLETE, INCOMPLETE_TAIL hoặc CORRUPT_RECORD thay vì chỉ trả về một boolean. Nhờ vậy, lớp phục hồi có thể quyết định việc nào được phép thực hiện.

## 5. Quét bản ghi và ghi nhận offset cuối hợp lệ

Khi khởi động, ứng dụng có thể quét journal từ một checkpoint hoặc từ đầu tệp. Mỗi khi một khung vượt qua tất cả kiểm tra, reader cập nhật offset cuối hợp lệ và sequence number cuối cùng. Nếu phần đuôi không đầy đủ, ứng dụng biết vùng nào có thể cần xử lý.

~~~text
Offset 0
  |
  v
+-----------+-----------+-----------+------------------+
| Header    | Record 1  | Record 2  | Record 3 dở      |
| hợp lệ    | hợp lệ    | hợp lệ    | thiếu payload    |
+-----------+-----------+-----------+------------------+
                         ^
                         |
                  validEnd: ranh giới
                  sau Record 2
~~~

Thuật toán khái quát:

1. Lấy kích thước tệp tại thời điểm bắt đầu quét và phối hợp khóa hoặc snapshot để tránh writer thay đổi phần đang đọc.
2. Bắt đầu tại offset hợp lệ đã biết, thường từ header hoặc checkpoint đã xác thực.
3. Đọc đủ header khung; nếu EOF xuất hiện giữa header cuối, đánh dấu đuôi chưa hoàn chỉnh.
4. Kiểm tra magic, version, length và giới hạn kích thước trước khi cấp phát payload.
5. Tính kích thước khung bằng phép toán có kiểm tra tràn.
6. Nếu khung vượt quá kích thước tệp đã chụp, đánh dấu đuôi chưa hoàn chỉnh.
7. Đọc phần còn lại, kiểm tra checksum và commit marker.
8. Chỉ khi khung hợp lệ mới cập nhật validEnd và sequence cuối.
9. Nếu phát hiện lỗi trong một khung đã nằm trọn trong tệp, phân loại là lỗi dữ liệu cần điều tra; không tự động bỏ qua để tiếp tục.

Ví dụ, phần kiểm tra độ dài trước khi cấp phát:

~~~java
static final int HEADER_BYTES = 16;
static final int TRAILER_BYTES = 8;
static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

static long frameEnd(long offset, int payloadLength) throws IOException {
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Độ dài payload không hợp lệ");
    }

    try {
        long frameBytes = Math.addExact(
                Math.addExact((long) HEADER_BYTES, payloadLength),
                TRAILER_BYTES);
        return Math.addExact(offset, frameBytes);
    } catch (ArithmeticException e) {
        throw new IOException("Kích thước khung bị tràn", e);
    }
}
~~~

Hàm này chỉ tính ranh giới khung sau khi header đã được đọc. Nó chưa xác nhận checksum, marker hoặc nội dung payload. Các bước đó phải được thực hiện trước khi bản ghi được đưa vào trạng thái nghiệp vụ.

## 6. Ghi bản ghi theo giao thức commit

Một cách tổ chức append log là ghi phần thân trước, đồng bộ, rồi ghi marker công bố sau. Trình tự khái quát:

1. Ghi header, sequence và payload.
2. Ghi checksum của phần được bảo vệ.
3. Gọi force(true) để yêu cầu đồng bộ phần thân và metadata cần thiết.
4. Ghi commit marker tại cuối khung.
5. Gọi force(true) lần nữa theo yêu cầu độ bền.
6. Chỉ sau khi quy trình hoàn tất mới báo bản ghi đã commit cho caller.

Sơ đồ:

~~~text
Ghi header + payload + checksum
              |
              v
          force(true)
              |
              v
       Ghi commit marker
              |
              v
          force(true)
              |
              v
       Công bố bản ghi
~~~

Việc đồng bộ phần thân trước marker giúp reader không nhìn thấy marker đã được yêu cầu ghi bền vững trước phần dữ liệu mà marker xác nhận. Tuy nhiên, FileChannel.force không tạo ra bảo đảm tuyệt đối trước mọi lỗi phần cứng, bộ điều khiển, firmware hoặc hệ thống tệp. Một marker nhiều byte cũng không được mặc định là thao tác ghi nguyên tử trên mọi thiết bị.

Commit marker cần được kiểm tra cùng checksum, length và sequence. Nếu marker không đúng, bản ghi không được áp dụng. Nếu marker đúng nhưng checksum sai, bản ghi vẫn không hợp lệ.

Ví dụ ghi một phần dữ liệu rồi force trước khi ghi marker:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(
        FileChannel channel, ByteBuffer source, long position)
        throws IOException {
    long offset = position;
    while (source.hasRemaining()) {
        int written = channel.write(source, offset);
        if (written <= 0) {
            throw new IOException("Ghi tệp không tiến triển");
        }
        offset = Math.addExact(offset, written);
    }
}

static void appendFrame(
        FileChannel channel,
        ByteBuffer body,
        int commitMarker) throws IOException {
    long start = channel.size();
    int bodyLength = body.remaining();
    writeFully(channel, body, start);
    channel.force(true);

    ByteBuffer marker = ByteBuffer.allocate(Integer.BYTES);
    marker.putInt(commitMarker);
    marker.flip();
    writeFully(channel, marker, Math.addExact(start, bodyLength));
    channel.force(true);
}
~~~

Đây là khung minh họa cho thứ tự thao tác, không phải một định dạng hoàn chỉnh. Caller phải bảo đảm body chứa đúng header, payload và checksum, bodyLength là số byte còn lại cần ghi trước marker, marker nằm đúng offset và mọi writer tuân thủ cùng giao thức khóa. Cần kiểm tra rằng offset marker không chồng lấn hoặc bỏ khoảng trống ngoài ý muốn.

Nếu dùng channel chung, việc lấy channel.size(), ghi thân và ghi marker phải nằm trong cùng vùng khóa để hai writer không chọn cùng vị trí cuối tệp. Một writer duy nhất thường dễ kiểm soát hơn.

## 7. Khôi phục phần đuôi chưa hoàn chỉnh

Sau khi quét, nếu phần đuôi được xác định là một lần append chưa hoàn tất, ứng dụng có thể:

- Giữ nguyên tệp và bỏ qua phần đuôi khi đọc, nếu định dạng cho phép append tiếp ở vị trí khác hoặc có cơ chế phân đoạn.
- Cắt phần đuôi về validEnd sau khi có khóa độc quyền, xác nhận checkpoint và backup phù hợp.
- Chuyển phần đuôi sang tệp quarantine để phục vụ điều tra, sau đó tạo lại journal sạch từ vùng hợp lệ.

Nếu chọn truncate:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

static void truncateIncompleteTail(
        FileChannel channel, long validEnd) throws IOException {
    if (validEnd < 0 || validEnd > channel.size()) {
        throw new IOException("Offset phục hồi không hợp lệ");
    }

    channel.truncate(validEnd);
    channel.force(true);
}
~~~

Chỉ gọi phương thức này sau khi đã xác định phần đuôi thực sự không hoàn chỉnh, giữ khóa ngăn writer khác hoạt động và tuân thủ chính sách lưu giữ bằng chứng. Truncate chỉ rút ngắn tệp; nó không phải thao tác xóa một vùng tùy ý ở giữa tệp.

Không truncate chỉ vì reader gặp một checksum sai. Nếu dữ liệu lỗi nằm ở cuối nhưng khung có đủ byte, cần phân tích nguồn gốc và đối chiếu backup hoặc journal. Nếu lỗi nằm giữa, truncate có thể loại bỏ dữ liệu tốt phía sau.

## 8. Vùng dữ liệu chưa sử dụng là gì?

Vùng chưa sử dụng là vùng byte hoặc slot hiện không chứa bản ghi nghiệp vụ đang hoạt động. Nó có thể xuất hiện trong nhiều mô hình:

- Slot trống trong tệp bản ghi cố định.
- Slot đã xóa nhưng được giữ lại để tái sử dụng.
- Khoảng trống giữa các bản ghi sau khi bản ghi biến độ dài bị xóa.
- Trang dự phòng để phục vụ cập nhật hoặc copy-on-write.
- Vùng sparse hole do tệp được mở rộng hoặc ghi tại offset xa cuối tệp.
- Padding/reserved bytes trong header hoặc bản ghi để dành cho phiên bản tương lai.

Không phải mọi vùng byte bằng 0 đều là slot trống. Giá trị 0 có thể là dữ liệu hợp lệ trong ID, số lượng, payload hoặc checksum. Cũng không phải mọi vùng trống đều an toàn để ghi đè; một vùng có thể đang được chỉ mục hoặc giao dịch khác tham chiếu.

Ứng dụng phải có metadata riêng để mô tả trạng thái vùng dữ liệu: bitmap, free list, trạng thái slot, generation, high-water mark hoặc page header. Không nên suy luận trạng thái chỉ từ nội dung byte ngẫu nhiên.

## 9. Slot trống, tombstone và free list

Với bản ghi cố định, cách đơn giản là chia tệp thành các slot cùng kích thước. Mỗi slot có một trường trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| FREE | Slot có thể được cấp cho bản ghi mới |
| ACTIVE | Slot chứa bản ghi hiện hành |
| DELETED | Bản ghi đã bị xóa về mặt logic, chờ tái sử dụng hoặc compaction |
| RESERVED | Slot dành cho mục đích đặc biệt hoặc đang được một quy trình giữ chỗ |

**Tombstone** là dấu đánh dấu bản ghi đã bị xóa về mặt logic. Tombstone giúp reader và chỉ mục biết bản ghi không còn hoạt động, đồng thời cho phép quá trình compaction hoặc tái sử dụng xử lý sau. Không nên xóa bản ghi khỏi chỉ mục trước khi trạng thái xóa được ghi bền vững theo giao thức của kho dữ liệu.

Một **free list** lưu danh sách slot có thể tái sử dụng. Khi xóa bản ghi, ứng dụng đánh dấu slot là DELETED; sau khi xác nhận trạng thái và cập nhật chỉ mục nhất quán, slot có thể được đưa vào free list. Khi thêm bản ghi mới, ứng dụng lấy một slot từ danh sách, ghi nội dung mới và chuyển trạng thái thành ACTIVE.

Free list có thể được lưu trong header, trong một tệp metadata riêng hoặc trong các slot đặc biệt của chính tệp dữ liệu. Dù chọn cách nào, cần bảo vệ cập nhật giữa slot và free list. Nếu tiến trình dừng sau khi đánh dấu slot FREE nhưng trước khi xóa tham chiếu cũ trong chỉ mục, hai cấu trúc có thể mâu thuẫn.

Các lựa chọn để giữ nhất quán:

- Ghi journal mô tả thay đổi slot và free list trước khi áp dụng.
- Lưu bitmap/free list có checksum và generation, rồi công bố phiên bản mới bằng ghi thay thế.
- Có thể tái tạo free list bằng cách quét trạng thái của toàn bộ slot sau sự cố.
- Dùng một writer duy nhất và khóa khi cấp phát hoặc giải phóng slot.

## 10. Bitmap và high-water mark

Bitmap dùng một bit cho mỗi slot để biểu diễn slot đang dùng hay đang trống. Ví dụ, bit 1 là ACTIVE và bit 0 là FREE:

~~~text
Slot:    0 1 2 3 4 5 6 7
Bitmap:  1 1 0 1 0 0 1 0
         | |   |     |
         đang dùng

Slot trống: 2, 4, 5, 7
~~~

Bitmap nhỏ gọn hơn free list khi cần quản lý nhiều slot, nhưng tìm bit trống có thể tốn thời gian nếu phải quét từ đầu. Có thể duy trì gợi ý vị trí tìm kiếm hoặc phân cấp bitmap để tăng tốc. Bitmap phải có kích thước, version và checksum hoặc cơ chế xác thực phù hợp.

**High-water mark** là offset hoặc số slot cao nhất mà tệp đã sử dụng. Với tệp slot cố định, nó giúp phân biệt phần đã được cấp phát về mặt logic với vùng nằm sau điểm sử dụng hiện tại. Nếu một slot ở giữa được giải phóng, high-water mark không tự giảm; vùng đó có thể được tái sử dụng qua bitmap hoặc free list.

High-water mark không đồng nghĩa kích thước tệp. Tệp có thể chứa phần dự phòng sau high-water mark, hoặc đã được mở rộng về mặt logic nhưng chưa có bản ghi hợp lệ tại mọi offset. Header phải quy định rõ high-water mark được tính theo byte, số slot hay sequence.

## 11. Sparse hole và kích thước tệp

Một số hệ thống tệp hỗ trợ sparse file: khi ghi tại một offset xa cuối tệp, vùng không được ghi ở giữa có thể được biểu diễn như các hole thay vì cấp phát block vật lý cho toàn bộ khoảng đó. Khi đọc hole, hệ thống thường trả về byte 0 theo ngữ nghĩa hệ thống tệp.

Điều này tạo ra một khác biệt quan trọng:

- **Logical file size:** kích thước tệp mà API như Files.size báo cáo.
- **Physical allocation:** lượng block thực tế được hệ thống tệp cấp phát.
- **Unused record slot:** vùng mà định dạng ứng dụng xác định là chưa có bản ghi hoạt động.

Ba khái niệm này không tương đương. Một tệp có thể có logical size lớn nhưng dùng ít block vật lý do sparse hole. Một vùng có byte 0 có thể là hole, slot trống hoặc dữ liệu hợp lệ do ứng dụng ghi.

Java NIO không cung cấp một API di động để hỏi chính xác mọi vùng sparse hole hoặc để punch hole trên tất cả hệ thống tệp. Việc cấp phát vật lý trước (preallocation) cũng phụ thuộc provider và nền tảng. Ghi một byte ở offset cuối có thể làm tăng logical size, nhưng không bảo đảm toàn bộ dung lượng đã được dự trữ vật lý.

Vì vậy, không dùng Files.size như số byte vật lý đã chiếm, và không dùng byte 0 làm bằng chứng duy nhất rằng một vùng chưa sử dụng.

## 12. Reserved bytes và padding

Định dạng nhị phân thường dành một số byte chưa dùng trong header hoặc bản ghi để hỗ trợ mở rộng tương lai. Ví dụ, header hiện tại có thể sử dụng 20 byte trong một vùng 32 byte; 12 byte còn lại được dành làm reserved.

Quy tắc nên được ghi rõ:

- Reader phiên bản hiện tại có thể yêu cầu reserved bytes bằng 0, hoặc bỏ qua chúng theo quy định định dạng.
- Writer phải ghi giá trị xác định vào toàn bộ vùng reserved để tránh để lại byte cũ từ slot đã tái sử dụng.
- Phiên bản tương lai có thể định nghĩa ý nghĩa mới cho reserved bytes nhưng phải tăng version và quy định khả năng tương thích.
- Không để reader cũ diễn giải tùy tiện các byte mới nếu điều đó có thể làm sai trạng thái nghiệp vụ.

Padding để căn chỉnh dữ liệu cũng phải có kích thước và quy tắc rõ ràng. Không được để phép tính offset phụ thuộc vào cách compiler hoặc JVM sắp xếp trường của một object trong bộ nhớ; định dạng tệp phải được serialize tường minh.

## 13. Tái sử dụng vùng trống an toàn

Trước khi ghi bản ghi mới vào slot trống, cần bảo đảm slot thực sự đã được giải phóng và không còn tham chiếu đang hoạt động. Một quy trình thường dùng:

1. Khóa metadata cấp phát và vùng slot theo giao thức chung.
2. Xác nhận slot có trạng thái FREE và generation phù hợp.
3. Ghi đầy đủ bản ghi mới, gồm trạng thái, ID, version, payload và checksum; ghi cả padding/reserved bytes theo quy tắc.
4. Đồng bộ dữ liệu theo yêu cầu độ bền.
5. Cập nhật bitmap hoặc free list để đánh dấu slot ACTIVE.
6. Ghi journal hoặc công bố metadata mới theo một quy trình có thể phục hồi.
7. Nhả khóa sau khi trạng thái nhất quán.

Thứ tự chính xác giữa ghi slot và cập nhật bitmap phụ thuộc giao thức phục hồi. Nếu crash sau khi ghi slot nhưng trước khi cập nhật bitmap, slot có thể chứa dữ liệu mới nhưng vẫn được đánh dấu FREE. Nếu crash sau khi đánh dấu ACTIVE nhưng trước khi dữ liệu hoàn chỉnh, reader có thể nhìn thấy slot dở. Journal, generation hoặc hai bản metadata luân phiên giúp phát hiện và phục hồi các trạng thái trung gian.

Không được chỉ ghi đè payload mà bỏ qua trường trạng thái, độ dài hoặc checksum cũ. Một slot tái sử dụng phải được ghi lại đầy đủ theo định dạng hiện tại để byte sót lại từ bản ghi trước không bị diễn giải nhầm.

## 14. Xóa dữ liệu và bảo mật vùng trống

Đánh dấu một slot là DELETED chỉ xóa dữ liệu về mặt logic. Byte cũ có thể vẫn còn trong tệp cho tới khi slot được ghi đè hoặc tệp được compact. Nếu dữ liệu nhạy cảm, cần xác định rõ chính sách:

- Có cần ghi đè nội dung bằng giá trị trung tính trước khi tái sử dụng không?
- Có cần mã hóa dữ liệu và hủy khóa để giảm khả năng đọc lại không?
- Backup, snapshot, journal và bản sao ngoài hệ thống có cùng chính sách xóa không?
- Ai được quyền đọc vùng dữ liệu đã giải phóng?

Ghi số 0 vào một vùng không bảo đảm xóa an toàn trên SSD, thiết bị có wear leveling, hệ thống copy-on-write hoặc snapshot. Bản sao dữ liệu có thể còn tồn tại ở nơi khác. Nếu yêu cầu secure erase, phải dùng cơ chế được nền tảng lưu trữ hỗ trợ và kiểm chứng theo chính sách bảo mật; không tuyên bố một vòng ghi đè bằng Java là bảo đảm xóa vật lý.

Ngay cả khi không có yêu cầu bảo mật đặc biệt, ghi lại toàn bộ slot khi tái sử dụng giúp tránh rò rỉ dữ liệu cũ qua các trường reserved hoặc payload không được khởi tạo.

## 15. Compaction để thu hồi vùng không còn dùng

Trong tệp có bản ghi biến độ dài, xóa nhiều bản ghi có thể để lại các khoảng trống nằm giữa dữ liệu còn hoạt động. Free list cho phép tái sử dụng các khoảng này, nhưng tệp vẫn có thể phân mảnh và chỉ mục phức tạp dần.

Compaction tạo một tệp mới chỉ chứa các bản ghi đang hoạt động, đồng thời xây dựng lại chỉ mục và metadata cấp phát:

~~~text
Trước compaction:
+------+--------+------+--------+------+
| Live | Tomb.  | Live | Free   | Live |
+------+--------+------+--------+------+

Sau compaction:
+------+-------+------+
| Live | Live  | Live |
+------+-------+------+
       |
       +--> chỉ mục mới trỏ tới offset mới
~~~

Quy trình an toàn thường gồm:

1. Chụp hoặc khóa một trạng thái nhất quán của dữ liệu nguồn.
2. Duyệt các bản ghi, xác thực checksum và chỉ sao chép bản ghi ACTIVE hợp lệ.
3. Ghi tệp mới cùng chỉ mục mới và metadata version/generation.
4. Force nội dung tệp mới, đọc kiểm tra lại và xác nhận các bản ghi mong đợi.
5. Công bố tệp mới bằng cơ chế thay thế hoặc manifest/pointer có thể phục hồi.
6. Chỉ xóa tệp cũ sau khi phiên bản mới được công bố và backup/chính sách lưu giữ cho phép.

Nếu ứng dụng tiếp tục ghi trong lúc compaction, cần journal các thay đổi mới hoặc tạm dừng writer trong giai đoạn chốt. Nếu không, bản ghi được tạo sau snapshot có thể bị bỏ sót khi chuyển sang tệp mới.

## 16. Kiểm thử bản ghi dở và vùng trống

Một bộ kiểm thử cần chủ động tạo ra các trạng thái trung gian:

- Cắt tệp ở giữa header, giữa payload, giữa checksum và giữa commit marker.
- Tạo khung có length âm, vượt giới hạn, hoặc làm tràn phép tính tổng kích thước.
- Sửa magic, sequence, checksum hoặc marker ở bản ghi cuối và ở giữa tệp.
- Kiểm tra reader chỉ công nhận các bản ghi hoàn chỉnh trước phần đuôi lỗi.
- Xác minh lỗi ở giữa tệp không bị tự động truncate như một tail chưa hoàn chỉnh.
- Tạo slot FREE, ACTIVE, DELETED và RESERVED; xác nhận reader xử lý từng trạng thái đúng.
- Làm hỏng bitmap/free list hoặc metadata generation; kiểm tra khả năng tái tạo hoặc phục hồi.
- Tái sử dụng slot có payload cũ và xác nhận toàn bộ trường được ghi lại.
- Dừng tiến trình giữa lúc ghi slot, cập nhật free list và công bố metadata.
- Chạy compaction đồng thời với reader/writer theo giao thức đã thiết kế.
- Kiểm tra logical size, dung lượng trống của FileStore và hành vi trên hệ thống tệp triển khai.

Kiểm thử crash nên chạy trên môi trường đại diện cho hệ thống tệp thật. Mô phỏng ném IOException trong unit test không tái tạo đầy đủ thứ tự ghi của hệ điều hành, cache thiết bị hoặc hành vi sau mất điện.

## 17. Quy trình xử lý khi ứng dụng khởi động

Một ứng dụng lưu trữ tệp có thể thực hiện quy trình khởi động như sau:

1. Lấy khóa phục hồi để ngăn tiến trình khác đồng thời sửa journal hoặc metadata.
2. Đọc header, xác minh magic, version, kích thước và checksum.
3. Nạp checkpoint hoặc metadata cấp phát đã được xác thực.
4. Quét các bản ghi kể từ checkpoint, kiểm tra length, ranh giới, checksum, commit marker và sequence.
5. Ghi nhận validEnd, sequence cuối và trạng thái slot/free list.
6. Nếu chỉ có phần đuôi chưa hoàn chỉnh, áp dụng chính sách giữ lại, quarantine hoặc truncate sau khi đủ điều kiện.
7. Nếu có lỗi giữa tệp hoặc metadata mâu thuẫn, dừng khởi động ở chế độ an toàn và yêu cầu quy trình phục hồi chuyên biệt.
8. Xác minh chỉ mục và free list; tái tạo từ bản ghi hợp lệ nếu thiết kế cho phép.
9. Chỉ mở dịch vụ ghi sau khi dữ liệu và metadata đã nhất quán.

Việc từ chối ghi khi chưa xác định được trạng thái giúp tránh biến một lỗi có thể phục hồi thành mất dữ liệu lớn hơn.

## Kết luận

Phát hiện bản ghi chưa ghi xong cần dựa trên cấu trúc khung, length có giới hạn, checksum, sequence và commit marker. Phần đuôi thiếu byte có thể là lần append bị gián đoạn; lỗi nằm giữa tệp hoặc khung đầy đủ nhưng sai checksum cần được coi là dấu hiệu hỏng dữ liệu và điều tra riêng. Vùng chưa sử dụng phải được quản lý bằng trạng thái slot, tombstone, bitmap, free list hoặc metadata tương đương, không suy luận chỉ từ byte 0 hay kích thước tệp. Khi kết hợp giao thức commit, khóa, phục hồi, tái sử dụng slot và compaction, ứng dụng Java có thể duy trì ranh giới bản ghi rõ ràng và bảo vệ dữ liệu trước các lần ghi bị gián đoạn.
