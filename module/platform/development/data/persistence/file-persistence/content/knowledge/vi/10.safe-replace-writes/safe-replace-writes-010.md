# Xử lý tệp tạm sót lại và xác định phiên bản đang có hiệu lực

## Mục tiêu của bài học

Khi ứng dụng cập nhật một tệp bằng cách ghi tệp tạm rồi thay thế tệp cũ, tiến trình có thể dừng ở bất kỳ bước nào. Tệp tạm có thể còn sót lại, một generation mới có thể đã được tạo nhưng chưa được công bố, hoặc metadata trỏ tới một phiên bản không còn đầy đủ. Khi khởi động lại, ứng dụng cần xác định dữ liệu nào đã commit và đang có hiệu lực trước khi tiếp tục phục vụ yêu cầu.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, ghi thay thế an toàn là một phần của cơ chế bảo vệ dữ liệu trước crash, mất điện, lỗi I/O và truy cập đồng thời. Một tệp có tên mới hoặc timestamp mới hơn không đồng nghĩa với việc nó đã trở thành phiên bản chính thức. Trạng thái hiệu lực phải được xác định bằng một giao thức commit có thể kiểm tra và phục hồi.

Bài học này tập trung vào:

- Phân biệt tệp tạm, generation đã chuẩn bị, generation đã commit và phiên bản đang có hiệu lực.
- Hiểu các điểm có thể xảy ra crash trong quy trình thay thế.
- Dùng atomic move và metadata công bố phiên bản.
- Xác định phiên bản hiệu lực bằng pointer hoặc manifest có version.
- Phân loại tệp tạm và generation mồ côi khi khởi động.
- Dọn dữ liệu sót lại mà không xóa nhầm dữ liệu đang hoạt động.
- Phối hợp writer, reader và cleanup bằng khóa hoặc lease.
- Thiết kế recovery, backup, quan sát và kiểm thử.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao tệp tạm có thể còn sót lại?

Một quy trình ghi thay thế thường có các bước:

1. Tạo tệp tạm.
2. Ghi nội dung mới vào tệp tạm.
3. Đồng bộ dữ liệu theo yêu cầu.
4. Xác minh nội dung.
5. Di chuyển tệp tạm đến vị trí đích.
6. Dọn phiên bản cũ hoặc metadata không còn cần thiết.

Nếu tiến trình dừng giữa các bước, trạng thái trên đĩa có thể khác với trạng thái mà ứng dụng đang giữ trong bộ nhớ.

Ví dụ:

~~~text
records/
  customer-42.json
  .pending-8f2a.tmp
~~~

Tệp .pending-8f2a.tmp có thể là:

- Tệp đang được một writer hoạt động sử dụng.
- Tệp đã ghi xong nhưng chưa được công bố.
- Tệp ghi dở do tiến trình dừng.
- Tệp đã bị bỏ lại sau một lần thử thất bại.
- Tệp thuộc một phiên bản cũ của ứng dụng hoặc một thao tác đã bị hủy.

Chỉ nhìn tên tệp hoặc thời gian sửa đổi không đủ để biết trường hợp nào đang xảy ra. Cần đối chiếu với lock, journal, manifest, generation pointer và quy tắc commit.

## 2. Phân biệt các trạng thái của dữ liệu

Một thiết kế rõ ràng nên dùng các khái niệm sau:

| Trạng thái | Ý nghĩa | Có được phục vụ reader không? |
|---|---|---|
| Temporary | Tệp đang được tạo hoặc ghi | Không |
| Prepared | Nội dung đã ghi và xác minh, chờ công bố | Chưa |
| Published | Metadata commit đã trỏ tới phiên bản mới | Có, nếu xác minh thành công |
| Active | Phiên bản được giao thức chọn làm phiên bản hiện hành | Có |
| Retired | Phiên bản trước vẫn còn để rollback hoặc reader cũ hoàn tất | Không nhận request mới |
| Orphan | Tệp hoặc generation không còn được metadata commit tham chiếu | Không |
| Quarantined | Dữ liệu có trạng thái không rõ hoặc lỗi toàn vẹn | Không |

Không nên dùng tên file như latest.json, new.json hoặc timestamp để ngầm biểu diễn tất cả trạng thái. Hãy có một quy tắc xác định phiên bản đang hoạt động mà mọi thành phần trong ứng dụng đều hiểu giống nhau.

### Tệp tạm không phải bản backup

Tệp tạm thường được tạo để chuẩn bị một thao tác ghi. Nó có thể chưa đủ byte, chưa có checksum, chưa được đồng bộ hoặc chưa được commit. Không xem tệp tạm là bản dự phòng hợp lệ trừ khi định dạng và manifest xác nhận nó đã hoàn chỉnh.

### Generation đã hoàn chỉnh chưa chắc đã có hiệu lực

Một thư mục generation có thể chứa đủ mọi tệp và manifest hợp lệ nhưng chưa được pointer công bố. Nó vẫn chỉ là candidate đã chuẩn bị. Nếu tiến trình dừng trước bước commit, phiên bản cũ vẫn là phiên bản đang có hiệu lực.

## 3. Tách vùng staging và vùng đã công bố

Một cây thư mục có thể tổ chức như sau:

~~~text
data/
  staging/
    gen-7c2a.tmp/
    .pending-1f9d.tmp
  generations/
    gen-0041/
    gen-0042/
  control/
    CURRENT.A
    CURRENT.B
  quarantine/
  backup/
~~~

Ý nghĩa:

- staging/: nội dung đang được tạo hoặc kiểm tra.
- generations/: các phiên bản bất biến đã được đưa vào vùng lưu trữ.
- control/: metadata xác định generation nào có hiệu lực.
- quarantine/: dữ liệu lỗi hoặc chưa đủ bằng chứng để phân loại.
- backup/: bản backup theo chính sách lưu giữ.

Tên thư mục generation nên chứa ID duy nhất, chẳng hạn UUID, thay vì chỉ dùng tên latest. Tên generation là định danh vật lý; pointer trong control/ mới quyết định generation đang có hiệu lực.

Staging và generations cần nằm trên cùng hệ thống tệp nếu quy trình dùng atomic move để đưa một generation từ vùng chuẩn bị sang vùng đã công bố. Nếu nằm trên các file system khác nhau, thao tác move có thể thất bại hoặc không còn giữ được bảo đảm nguyên tử.

## 4. Quy trình thay thế an toàn cho một tệp đơn

Với một tệp độc lập, quy trình cơ bản là:

1. Tạo tệp tạm duy nhất trong cùng thư mục với tệp đích.
2. Ghi toàn bộ byte, xử lý short write.
3. Gọi force(true) nếu yêu cầu đồng bộ dữ liệu và metadata của tệp.
4. Đọc lại hoặc xác minh checksum nếu cần.
5. Đóng channel.
6. Di chuyển tệp tạm tới vị trí đích bằng ATOMIC_MOVE nếu provider hỗ trợ.
7. Chỉ sau khi công bố thành công mới xem nội dung mới là phiên bản hiện hành.

Sơ đồ:

~~~text
           Ghi nội dung mới
                  |
                  v
          +---------------+
          | Tệp tạm       |
          +---------------+
                  |
          force + verify
                  |
                  v
          +---------------+
          | Prepared      |
          +---------------+
                  |
             atomic move
                  |
                  v
          +---------------+
          | Tệp đích mới  |
          +---------------+
                  |
             commit xong
~~~

Tệp tạm cần có tên không trùng với thao tác khác. Files.createTempFile có thể tạo tên duy nhất trong thư mục được chỉ định.

### Ghi đầy đủ và đồng bộ tệp tạm

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path writeForcedTemp(
        Path parent,
        String prefix,
        byte[] content) throws IOException {

    if (content == null) {
        throw new IllegalArgumentException("Content không được null");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, prefix, ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Ghi tệp tạm không tiến triển");
                }
            }

            channel.force(true);
        }

        return temporary;
    } catch (IOException | RuntimeException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Hàm trả về đường dẫn tệp tạm sau khi đã ghi đủ và đóng channel. Nếu ghi thất bại, hàm cố gắng xóa tệp tạm; nếu xóa cũng thất bại, lỗi dọn dẹp được gắn vào lỗi ban đầu dưới dạng suppressed exception. Tệp vẫn có thể còn lại, vì vậy recovery phải nhận diện được nó theo tiền tố và metadata.

force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của provider. Nó không phải cam kết phổ quát rằng entry thư mục đã được đồng bộ hoặc mọi tầng cache phần cứng đã bảo đảm mất điện. Mức durability cần được kiểm tra trên hệ điều hành và hệ thống tệp mục tiêu.

### Công bố bằng atomic move

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishTemp(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Provider không hỗ trợ atomic move cho vị trí này", e
        );
    }
}
~~~

Không tự động chuyển sang move thông thường rồi xem đó là tương đương nguyên tử. Nếu atomic move không được hỗ trợ, ứng dụng cần một chiến lược khác đã được thiết kế và kiểm thử.

Khi dùng ATOMIC_MOVE, hành vi nếu target đã tồn tại có thể phụ thuộc implementation; các tùy chọn khác có thể không được áp dụng như khi move thông thường. Hãy kiểm thử việc thay thế tệp hiện có trên provider mục tiêu. Với dữ liệu quan trọng hoặc cần giữ rollback, mô hình generation bất biến cùng pointer thường dễ xác định trạng thái hơn việc ghi đè trực tiếp một tệp.

## 5. Vì sao một thao tác rename chưa đủ cho nhiều tệp?

Giả sử một phiên bản dữ liệu gồm ba tệp:

~~~text
database/
  users.json
  orders.json
  settings.json
~~~

Nếu ứng dụng thay từng tệp một, crash có thể để lại trạng thái trộn:

- users.json đã là phiên bản mới.
- orders.json vẫn là phiên bản cũ.
- settings.json chưa được thay.

Mỗi rename có thể nguyên tử riêng lẻ, nhưng cả ba rename không tạo thành một transaction. Reader có thể thấy một tập dữ liệu không nhất quán.

Khi nhiều tệp phải được công bố như một đơn vị, hãy ghi vào một generation mới và dùng một metadata pointer làm điểm commit. Các generation đã công bố nên bất biến để reader không thấy nội dung bị sửa giữa lúc đang đọc.

## 6. Mô hình generation bất biến

Một generation là một tập dữ liệu hoàn chỉnh được tạo cùng nhau. Sau khi đã công bố, không sửa trực tiếp các tệp bên trong generation đó. Mọi cập nhật tạo generation mới.

Ví dụ:

~~~text
data/
  generations/
    gen-000041/
      users.json
      orders.json
      settings.json
      MANIFEST
    gen-000042/
      users.json
      orders.json
      settings.json
      MANIFEST
  control/
    CURRENT.A
    CURRENT.B
~~~

Generation 000041 có thể tiếp tục tồn tại để rollback hoặc cho reader cũ hoàn tất. Generation 000042 chỉ có hiệu lực khi metadata control trỏ tới nó.

Ưu điểm:

- Reader luôn đọc một tập dữ liệu thuộc cùng generation.
- Crash trong lúc tạo generation mới không làm thay đổi generation đang hoạt động.
- Có thể xác minh toàn bộ nội dung trước khi commit.
- Có thể giữ generation trước để rollback.
- Backup có thể sao chép một generation bất biến.

Chi phí là cần thêm dung lượng trong thời gian giữ nhiều generation và có quy trình cleanup khi không còn reader hoặc backup cần phiên bản cũ.

## 7. Manifest mô tả generation

Mỗi generation nên có manifest ghi nhận cấu trúc và nội dung đã tạo.

Ví dụ:

~~~text
formatVersion=1
generationId=gen-000042
createdByOperation=8f9a6a7e
fileCount=3
users.json|1280|sha256:...
orders.json|4096|sha256:...
settings.json|512|sha256:...
~~~

Một manifest có thể chứa:

- Version của định dạng.
- Generation ID.
- ID thao tác tạo generation.
- Số lượng tệp.
- Đường dẫn tương đối của từng tệp.
- Kích thước byte.
- Checksum hoặc digest.
- Metadata nghiệp vụ cần thiết.

Đường dẫn trong manifest phải là đường dẫn tương đối theo định dạng được quy định. Reader cần từ chối đường dẫn tuyệt đối, thành phần .., symbolic link ngoài vùng generation và tên không hợp lệ. Không nối trực tiếp chuỗi manifest vào root mà không kiểm tra.

Manifest nên được ghi sau khi nội dung các tệp đã hoàn tất. Sau đó đồng bộ và xác minh manifest trước khi tạo pointer commit.

## 8. Xác định phiên bản đang có hiệu lực bằng pointer

Không nên chọn generation có timestamp mới nhất hoặc tên lớn nhất. Thời gian sửa đổi có thể thay đổi khi copy/restore, đồng hồ máy có thể lệch và một generation mới có thể chưa commit.

Dùng một pointer rõ ràng để biểu diễn phiên bản hiệu lực:

~~~text
formatVersion=1
sequence=42
generationId=gen-000042
manifestSha256=<digest>
pointerSha256=<digest-cua-cac-truong-tru-pointerSha256>
~~~

Pointer có thể lưu:

- Version của cấu trúc pointer.
- Sequence commit tăng dần.
- Generation ID.
- Digest của manifest.
- Checksum của chính pointer để phát hiện pointer bị hỏng ngoài dự kiến.

Digest của manifest xác nhận manifest được pointer tham chiếu. Manifest lại chứa digest của các tệp trong generation. Chuỗi kiểm tra này giúp phát hiện metadata hoặc payload thay đổi.

SHA-256 không xác thực chống sửa đổi có chủ đích nếu attacker có thể thay cả dữ liệu và digest. Nếu cần chống sửa đổi, pointer hoặc manifest cần HMAC hoặc chữ ký số với khóa được quản lý riêng.

## 9. Dùng hai slot pointer để giữ phiên bản trước

Một cách tổ chức control đơn giản là có hai slot:

~~~text
control/
  CURRENT.A
  CURRENT.B
~~~

Mỗi slot chứa sequence, generation ID và digest manifest. Khi commit phiên bản mới:

1. Đọc và xác minh các slot hiện có.
2. Xác định slot đang có sequence hợp lệ cao nhất.
3. Tạo pointer mới với sequence tăng một đơn vị.
4. Ghi pointer vào tệp tạm trong cùng thư mục control.
5. Đồng bộ và xác minh tệp tạm.
6. Atomic move tệp tạm để thay thế slot còn lại.
7. Giữ slot đang hoạt động trước đó làm bản dự phòng.

Sequence phải tăng đơn điệu và không được quay vòng. Khi tính sequence kế tiếp, dùng phép cộng có kiểm tra tràn như Math.addExact; nếu đạt giới hạn, cần một quy trình nâng version hoặc khởi tạo kho mới có kiểm soát.

Ví dụ trạng thái:

~~~text
CURRENT.A -> sequence 41 -> gen-000041
CURRENT.B -> sequence 42 -> gen-000042
~~~

Nếu CURRENT.B hợp lệ và generation 000042 được xác minh, sequence 42 là phiên bản hiệu lực. Slot A vẫn giữ pointer trước đó để recovery nếu slot B hoặc generation 000042 không còn hợp lệ.

Lần commit tiếp theo ghi sequence 43 vào slot A, sau khi slot B sequence 42 đã được xác minh. Không ghi đè slot duy nhất đang giữ pointer hợp lệ mới nhất trước khi pointer kế tiếp được chuẩn bị xong.

### Quy tắc chọn slot

Khi khởi động:

- Đọc từng slot nếu tồn tại.
- Parse nghiêm ngặt version, sequence, generation ID và digest.
- Xác minh checksum pointer.
- Kiểm tra generation được tham chiếu tồn tại.
- Xác minh manifest khớp digest trong pointer.
- Theo chính sách, kiểm tra checksum của mọi tệp hoặc xác minh đầy đủ trước khi phục vụ.
- Chọn slot hợp lệ có sequence cao nhất.

Nếu hai slot có cùng sequence nhưng trỏ tới hai generation khác nhau, trạng thái bị mâu thuẫn. Không tự chọn theo tên file hoặc timestamp; hãy đưa kho vào trạng thái cần recovery.

Nếu slot sequence cao nhất không hợp lệ, có thể dùng slot thấp hơn nếu slot đó và generation được tham chiếu đều vượt qua xác minh. Nếu cả hai slot không hợp lệ, dừng khởi động kho dữ liệu và chuyển sang quy trình restore hoặc điều tra.

Hai slot giúp giữ một pointer trước đó, nhưng không thay thế backup độc lập. Nếu cả hai slot cùng hỏng hoặc cùng trỏ đến generation đã mất, cần nguồn phục hồi khác.

## 10. Điểm commit và thứ tự ghi

Với generation bất biến và hai slot pointer, quy trình commit có thể là:

1. Lấy khóa writer hoặc khóa kho theo giao thức.
2. Tạo thư mục staging với operation ID duy nhất.
3. Ghi từng tệp dữ liệu vào staging.
4. Gọi force theo yêu cầu durability cho từng tệp.
5. Tính checksum, xác minh kích thước và nội dung.
6. Ghi manifest cuối cùng, đồng bộ và xác minh.
7. Đưa staging thành generation có tên cố định bằng atomic move nếu provider hỗ trợ.
8. Tạo pointer mới tham chiếu generation.
9. Ghi và đồng bộ pointer tạm.
10. Atomic replace slot pointer cũ hơn.
11. Chỉ sau khi pointer mới được công bố mới trả kết quả commit thành công.
12. Giữ generation trước cho rollback và reader đang hoạt động.

Điểm commit logic là thời điểm slot pointer mới được công bố thành công. Generation đã tồn tại trước đó nhưng chưa được pointer tham chiếu chỉ là dữ liệu đã chuẩn bị.

Nếu yêu cầu chống mất điện, cần xem xét đồng bộ metadata thư mục sau rename. Java không cung cấp một bảo đảm portable cho việc fsync thư mục trên mọi provider. Có thể cần API hoặc cơ chế đặc thù nền tảng; không nên khẳng định force(true) trên file tự động làm bền vững mọi thay đổi directory entry.

## 11. Minh họa các trạng thái trong một lần commit

~~~text
              Bắt đầu cập nhật
                     |
                     v
              staging/gen-X.tmp
                     |
             Ghi + force + verify
                     |
                     v
              Generation prepared
                     |
              atomic move directory
                     |
                     v
              generations/gen-X
                     |
              ghi pointer tạm
                     |
               force + verify
                     |
                     v
             atomic replace slot
                     |
                     v
                COMMITTED
                     |
                     v
              Reader chọn gen-X
~~~

Crash trước bước công bố slot pointer: generation cũ vẫn là phiên bản hiệu lực. Crash sau khi pointer mới đã được công bố: generation mới là ứng viên hiệu lực, nhưng khi khởi động vẫn phải xác minh pointer và generation theo quy tắc đã định.

## 12. Phục hồi khi khởi động

Recovery phải chạy trước khi cho phép writer mới hoặc cleanup thay đổi kho. Thông thường, ứng dụng lấy recovery lock độc quyền để tránh hai tiến trình cùng phân loại và dọn tệp.

Một trình tự tham khảo:

1. Mở và lấy recovery lock.
2. Đọc các slot pointer.
3. Xác minh pointer và generation theo thứ tự sequence giảm dần.
4. Chọn pointer hợp lệ cao nhất.
5. Đánh dấu generation được chọn là active trong trạng thái runtime.
6. Quét staging và phân loại tệp tạm.
7. Quét generations để phát hiện generation không được pointer nào tham chiếu.
8. Chuyển dữ liệu mơ hồ vào quarantine hoặc giữ lại để điều tra.
9. Chỉ dọn dữ liệu được chứng minh là không còn sử dụng.
10. Ghi log kết quả recovery và giải phóng khóa.

### Không tự động chọn generation mới nhất trên đĩa

Giả sử thư mục có:

~~~text
generations/
  gen-000041/
  gen-000042/
  gen-000043/
control/
  CURRENT.A -> gen-000041
  CURRENT.B -> gen-000042
~~~

Nếu gen-000043 tồn tại nhưng không được pointer nào tham chiếu, nó có thể là generation được tạo trước khi crash nhưng chưa commit. Chọn gen-000043 chỉ vì số lớn nhất có thể làm ứng dụng công bố dữ liệu chưa được commit.

Pointer đã xác minh mới là bằng chứng commit. Generation không được tham chiếu là candidate hoặc orphan, cần được phân loại theo journal và chính sách recovery.

## 13. Bảng phục hồi theo điểm crash

| Điểm crash | Trạng thái có thể thấy | Hành động recovery |
|---|---|---|
| Trước khi tạo staging | Chỉ generation cũ | Dùng pointer cũ |
| Trong lúc ghi payload | Staging thiếu hoặc dở | Không công bố; quarantine hoặc dọn sau khi xác nhận |
| Sau khi ghi payload, trước manifest | Staging có payload nhưng thiếu manifest | Không xem là generation hoàn chỉnh |
| Trong lúc ghi manifest | Manifest thiếu hoặc checksum sai | Không công bố |
| Sau manifest hợp lệ, trước move generation | Staging hoàn chỉnh | Vẫn chưa commit; giữ hoặc dọn theo journal |
| Sau move generation, trước pointer | Generation mới tồn tại nhưng không được tham chiếu | Giữ làm orphan candidate; không tự kích hoạt |
| Trong lúc ghi pointer tạm | Tệp pointer tạm có thể thiếu | Bỏ qua pointer tạm; dùng slot hợp lệ trước đó |
| Sau atomic replace pointer | Slot mới có thể trỏ tới generation mới | Xác minh slot và generation; chọn sequence hợp lệ cao nhất |
| Sau commit, trước cleanup | Cả generation cũ và mới còn tồn tại | Dùng pointer mới; cleanup sau |
| Trong lúc cleanup | Một số generation cũ đã bị xóa | Không ảnh hưởng active nếu retention/reader rules được tuân thủ |

Bảng này mô tả crash ở mức tiến trình và trạng thái filesystem nhìn thấy khi khởi động. Mất điện hoặc lỗi thiết bị có thể có thêm hành vi liên quan cache và metadata directory; cần kiểm thử durability trên môi trường thật.

## 14. Phân loại tệp tạm sót lại

Tệp tạm cần được phân loại theo nhiều nguồn bằng chứng:

- Tên và định dạng tệp có khớp quy tắc staging không?
- Operation ID có tồn tại trong journal hoặc metadata không?
- Có writer nào đang giữ lock tương ứng không?
- Tệp có manifest hoàn chỉnh không?
- Checksum có khớp không?
- Generation có được pointer slot nào tham chiếu không?
- Tệp có còn được reader hoặc backup tham chiếu không?

Ví dụ:

| Tình huống | Phân loại | Xử lý |
|---|---|---|
| .pending-*.tmp thuộc writer đang giữ lock | Đang hoạt động | Không đụng tới |
| Tệp tạm thiếu byte, operation không còn tồn tại | Incomplete orphan | Quarantine hoặc xóa theo retention |
| Staging có manifest hợp lệ nhưng chưa commit | Prepared orphan | Không tự kích hoạt; giữ hoặc dọn theo chính sách |
| Generation có đủ dữ liệu nhưng không có pointer tham chiếu | Uncommitted generation | Giữ để điều tra hoặc dọn sau thời gian an toàn |
| Generation được pointer hợp lệ tham chiếu | Committed generation | Không xóa |
| Tệp có checksum sai | Corrupt | Quarantine, cảnh báo và phục hồi |
| Trạng thái không thể xác định | Unknown | Giữ nguyên, không xóa tự động |

Không lấy mtime làm bằng chứng duy nhất. Timestamp có thể bị thay đổi khi copy, restore, đồng hồ máy lệch hoặc filesystem có độ phân giải thời gian khác nhau.

## 15. Quy tắc dọn staging an toàn

Cleanup chỉ chạy sau khi đã xác định không có writer đang sử dụng staging đó. Một quy trình có thể là:

1. Lấy recovery/cleanup lock theo phạm vi kho hoặc bucket.
2. Kiểm tra operation ID và trạng thái journal.
3. Kiểm tra writer lock hoặc lease đã hết hiệu lực theo giao thức.
4. Kiểm tra staging có được generation hoặc pointer hợp lệ tham chiếu không.
5. Nếu dữ liệu không cần giữ, di chuyển vào vùng quarantine hoặc xóa theo retention.
6. Ghi log operation ID, path, kích thước và lý do.
7. Giải phóng lock.

Nếu chỉ có mtime cũ mà không có lock, lease hoặc journal, không thể chứng minh writer đã chết. Trong môi trường nhiều tiến trình, một writer có thể bị pause lâu hơn ngưỡng cleanup. Dùng tuổi tệp như một bộ lọc tìm ứng viên, không dùng nó làm điều kiện xóa duy nhất.

### Khi nào nên quarantine thay vì xóa?

Quarantine phù hợp khi:

- Manifest không parse được.
- Checksum không khớp.
- Operation ID không có trong journal.
- Pointer trỏ tới generation không đầy đủ.
- Có hai candidate cùng sequence nhưng nội dung khác nhau.
- Không xác định được tệp còn được sử dụng hay không.

Quarantine giữ lại bằng chứng để điều tra. Nó cần quota và retention riêng để không trở thành một vùng lưu trữ vô hạn.

## 16. Không xóa generation cũ khi reader còn sử dụng

Reader có thể đọc pointer, chọn generation 41 rồi bắt đầu mở nhiều tệp. Trong lúc đó writer commit generation 42. Nếu cleanup xóa generation 41 ngay lập tức, reader cũ có thể thất bại giữa chừng.

Một số cách bảo vệ:

- Reader giữ shared lock trong suốt thời gian sử dụng generation.
- Reader tạo lease có thời hạn và gia hạn khi còn hoạt động.
- Ứng dụng giữ generation cũ trong một khoảng grace period lớn hơn thời gian đọc tối đa.
- Dùng reference tracking trong tiến trình nếu mọi reader đều nằm trong cùng JVM.

Với nhiều tiến trình, reference count chỉ trong bộ nhớ không đủ. Lease cần có quy tắc hết hạn và xử lý clock skew hoặc process pause. Nếu không thể chứng minh generation không còn reader, hãy giữ lại thay vì xóa sớm.

Khi dùng lease, phải tránh khoảng đua giữa lúc reader chọn pointer và lúc lease được tạo. Một giao thức có thể yêu cầu reader giữ shared metadata lock trong khi đọc pointer và tạo lease; cleanup lấy exclusive metadata lock trước khi kiểm tra lease và xóa generation. Nhờ đó cleanup không thể xóa generation trong khoảng reader đã chọn nhưng chưa đăng ký sử dụng.

Cleanup cũng phải xét cả hai slot pointer. Generation được một slot hợp lệ tham chiếu vẫn có thể là bản fallback nếu slot mới hơn bị lỗi. Chỉ xóa generation sau khi không còn slot nào cần giữ nó, không còn reader lease và chính sách rollback cho phép. Nếu cần giải phóng generation cũ, hãy công bố pointer sequence mới để thay thế tham chiếu cũ trước khi dọn dữ liệu.

## 17. Khóa writer, recovery và cleanup

Commit, recovery và cleanup có thể xung đột. Ví dụ cleanup nhìn thấy một staging directory chưa có pointer rồi xóa đúng lúc writer đang chuẩn bị manifest.

Cần một giao thức khóa thống nhất:

| Thao tác | Khóa gợi ý |
|---|---|
| Tạo generation | Writer lock theo kho hoặc partition |
| Commit pointer | Exclusive lock cho control metadata |
| Recovery lúc khởi động | Exclusive recovery lock |
| Cleanup staging | Cleanup lock phối hợp với writer lock |
| Cleanup generation cũ | Lock metadata cộng kiểm tra reader lease |
| Reader chọn pointer | Shared lock ngắn hoặc đọc snapshot pointer nguyên tử |

FileLock trên nhiều nền tảng là advisory. Tất cả tiến trình tham gia phải tuân thủ giao thức. Trong cùng JVM, cần thêm đồng bộ thread vì FileLock không tự xếp hàng các luồng như một ReentrantLock.

Không xóa lock file khi có thể còn tiến trình đang giữ khóa. Việc xóa rồi tạo lại có thể khiến các tiến trình khóa hai file object khác nhau trên một số hệ thống.

## 18. Ghi journal để giải thích trạng thái thao tác

Với quy trình nhiều bước, journal giúp biết thao tác đã đi đến đâu. Một bản ghi journal có thể gồm:

~~~text
operationId=8f9a6a7e
sequence=42
generationId=gen-000042
state=PREPARED
manifestSha256=...
~~~

Các trạng thái có thể gồm:

- STARTED: đã bắt đầu thao tác.
- PREPARED: payload và manifest đã hoàn chỉnh.
- PUBLISHED: generation đã được đưa vào vùng generations.
- COMMITTED: pointer đã được công bố.
- ABORTED: thao tác bị hủy theo quy trình.

Journal cũng cần framing, sequence và checksum để phát hiện bản ghi bị cắt cụt. Nếu journal append-only, chỉ xem record hoàn chỉnh và đã xác minh là hợp lệ. Một trạng thái PREPARED không chứng minh generation đã commit.

Pointer vẫn nên là nguồn quyết định phiên bản active. Journal giải thích lịch sử và hỗ trợ recovery, nhưng không được có hai nguồn chân lý mâu thuẫn mà không có quy tắc ưu tiên.

## 19. Xác minh generation trước khi phục vụ

Trước khi chọn generation, tối thiểu cần kiểm tra:

- Pointer có đúng format version không?
- Sequence có hợp lệ và không bị trùng mâu thuẫn không?
- Generation ID có đúng mẫu cho phép không?
- Thư mục generation có nằm dưới root dữ liệu không?
- Manifest có đúng version và generation ID không?
- Digest manifest có khớp pointer không?
- Danh sách file có nằm trong generation root không?
- File size và checksum có khớp manifest không?

Có thể thực hiện kiểm tra theo nhiều mức:

| Mức | Kiểm tra | Thời điểm |
|---|---|---|
| Structural | Pointer, manifest, path và file tồn tại | Khi khởi động |
| Metadata integrity | Digest manifest, số lượng và kích thước | Khi chọn generation |
| Full integrity | Checksum toàn bộ tệp | Trước phục vụ nếu cần hoặc trong scrub định kỳ |
| Semantic validation | Parse và quy tắc nghiệp vụ | Khi tải record hoặc chạy kiểm tra toàn kho |

Không phải hệ thống nào cũng cần đọc toàn bộ dữ liệu lớn ở mỗi lần khởi động. Có thể xác minh metadata trước, sau đó xác minh từng record trước khi sử dụng và chạy integrity scrub định kỳ. Chính sách cần nói rõ mức nào là điều kiện để phục vụ.

## 20. Backup và rollback

Giữ generation trước giúp rollback nhanh, nhưng không thay thế backup độc lập. Nếu thiết bị lưu trữ bị hỏng hoặc cả cây thư mục bị xóa, mọi generation trên cùng thiết bị có thể mất cùng lúc.

Một chính sách có thể gồm:

- Giữ ít nhất một generation trước đã xác minh.
- Backup manifest và pointer cùng generation.
- Lưu backup ở vùng lỗi hoặc thiết bị độc lập.
- Kiểm tra checksum sau khi backup.
- Thử restore định kỳ vào thư mục khác.
- Chỉ công bố generation restore sau khi đã xác minh nội dung.
- Giữ lại generation hiện tại cho đến khi rollback window kết thúc.

Rollback không nên chỉ đổi tên thư mục. Hãy tạo pointer commit mới có sequence cao hơn, trỏ về generation cũ đã được xác minh. Như vậy lịch sử commit vẫn đơn điệu và reader áp dụng cùng quy tắc chọn active.

## 21. Bảo mật tệp tạm và metadata control

Tệp tạm và pointer có thể ảnh hưởng trực tiếp đến dữ liệu được phục vụ. Cần bảo vệ:

- Chỉ tiến trình ứng dụng được phép ghi vào staging, generations và control.
- Tên tệp tạm được tạo bằng API tạo tên duy nhất.
- Generation ID được kiểm tra theo mẫu hẹp.
- Manifest không được phép tham chiếu ra ngoài generation root.
- Không theo symbolic link nếu không có chính sách rõ ràng.
- Không tin pointer hoặc manifest chỉ vì chúng nằm trong thư mục control.
- HMAC hoặc chữ ký số nếu cần chống sửa đổi có chủ đích.
- Không đưa secret hoặc dữ liệu nhạy cảm vào tên tệp và log.

Nếu kẻ tấn công có quyền ghi cả payload lẫn checksum SHA-256, họ có thể tính digest mới. Hãy dùng HMAC hoặc chữ ký số nếu cần xác thực nguồn gốc và giữ khóa ngoài vùng dữ liệu.

## 22. Quan sát recovery và cleanup

Một hệ thống lưu trữ bền vững cần ghi nhận trạng thái recovery để vận hành có thể giải thích vì sao một generation được chọn hoặc một tệp bị giữ lại.

Các chỉ số hữu ích:

- Số staging directory đang tồn tại.
- Số tệp tạm theo tuổi và trạng thái.
- Số generation được commit, retired và orphan.
- Sequence của pointer active.
- Số lần fallback sang slot trước.
- Số pointer hoặc manifest không hợp lệ.
- Số lỗi checksum.
- Dung lượng staging, quarantine và generation cũ.
- Thời gian recovery.
- Số generation đang được reader lease tham chiếu.
- Số lần cleanup bị trì hoãn do writer hoặc reader còn hoạt động.

Log nên chứa operation ID, generation ID, sequence, lý do quyết định và kết quả xác minh. Tránh log toàn bộ payload hoặc khóa bí mật.

## 23. Ma trận kiểm thử crash và recovery

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Temp write | Dừng giữa lúc ghi payload | Generation cũ vẫn active |
| Temp verify | Checksum staging sai | Không công bố |
| Manifest | Manifest thiếu hoặc sai digest | Generation không hợp lệ |
| Generation move | Dừng sau move nhưng trước pointer commit | Generation mới là orphan, không active |
| Pointer temp | Dừng giữa lúc ghi pointer tạm | Slot cũ vẫn được chọn |
| Pointer replace | Slot mới được thay nguyên tử | Chọn sequence mới nếu generation xác minh đạt |
| Slot corruption | Một slot hỏng | Dùng slot còn lại nếu hợp lệ |
| Both slots invalid | Cả hai pointer không hợp lệ | Dừng và yêu cầu restore/recovery có kiểm soát |
| Sequence conflict | Hai slot cùng sequence nhưng khác generation | Báo trạng thái mâu thuẫn |
| Newest generation corrupt | Pointer mới trỏ tới generation thiếu file | Fallback slot trước nếu chính sách cho phép |
| Orphan temp | Tệp tạm cũ không có writer | Phân loại rồi quarantine/dọn |
| Active temp | Writer đang giữ lock | Cleanup không đụng tới |
| Reader retention | Reader còn dùng generation cũ | Cleanup không xóa generation đó |
| Rollback | Commit pointer mới trỏ về generation trước | Sequence tăng, nội dung được xác minh |
| Restore | Khôi phục backup ở vị trí mới | Manifest, digest và record đều hợp lệ |
| Symbolic link | Manifest tham chiếu ra ngoài generation | Từ chối |
| Power-loss simulation | Mô phỏng mất điện hoặc filesystem crash trên môi trường thử | Kết quả phù hợp durability contract đã công bố |

Ngoài unit test, cần có fault injection để dừng tiến trình sau từng bước commit. Một bài test chỉ ném exception giả lập không thay thế hoàn toàn việc thử crash process hoặc kiểm thử filesystem thực tế.

## 24. Trình tự triển khai

Khi xây dựng cơ chế xử lý tệp tạm và xác định phiên bản hiệu lực, có thể đi theo trình tự:

1. Xác định dữ liệu nào được thay thế đơn lẻ và dữ liệu nào cần commit theo generation.
2. Quy định trạng thái temporary, prepared, committed, active, retired và orphan.
3. Tách staging, generations, control, quarantine và backup.
4. Chọn generation ID duy nhất và format version.
5. Định nghĩa manifest gồm danh sách file, kích thước và checksum.
6. Chọn pointer một slot hoặc hai slot có sequence.
7. Ghi dữ liệu và manifest trước khi công bố pointer.
8. Dùng force và atomic move theo khả năng provider, không âm thầm hạ mức bảo đảm.
9. Xây startup recovery chạy dưới recovery lock.
10. Phân loại tệp tạm và generation không được tham chiếu.
11. Giữ generation cũ cho reader, rollback và backup.
12. Chỉ cleanup khi đã chứng minh không còn writer hoặc reader sử dụng.
13. Kiểm thử crash ở mọi ranh giới và thử restore độc lập.
14. Ghi log, metric và cảnh báo cho mọi lần fallback hoặc integrity failure.

## Checklist thiết kế

Trước khi đưa quy trình thay thế an toàn vào sử dụng, hãy xác nhận:

- Tệp tạm được tạo trong cùng hệ thống tệp với đích cần atomic move chưa?
- Tên tệp tạm có duy nhất và nhận diện được operation ID không?
- Writer có xử lý short write và đồng bộ nội dung theo yêu cầu không?
- Nội dung staging có được xác minh trước khi công bố không?
- Điểm commit có được định nghĩa rõ không?
- Phiên bản active được xác định bằng pointer/manifest hay chỉ bằng timestamp?
- Pointer có sequence, version và digest không?
- Có giữ pointer trước đó để fallback không?
- Generation chưa được pointer tham chiếu có bị xem nhầm là active không?
- Recovery có chạy trước writer và cleanup không?
- Tệp tạm có được kiểm tra lock, journal và trạng thái trước khi xóa không?
- Reader cũ có thể tiếp tục dùng generation đã chọn không?
- Cleanup có giữ generation được reader hoặc backup tham chiếu không?
- Atomic move và force đã được kiểm thử trên filesystem mục tiêu chưa?
- Có quy trình quarantine, backup, rollback và restore không?
- Có fault injection tại từng bước commit không?

## Kết luận

Tệp tạm còn sót lại là trạng thái bình thường có thể xuất hiện sau crash; điều quan trọng là ứng dụng không nhầm chúng với dữ liệu đã commit. Tên file, timestamp hoặc sự tồn tại của một generation mới không đủ để chứng minh phiên bản đó đang có hiệu lực.

Với một tệp đơn, ghi vào tệp tạm, đồng bộ, xác minh rồi công bố bằng atomic move khi provider hỗ trợ. Với nhiều tệp cần nhất quán cùng nhau, dùng generation bất biến và pointer/manifest có sequence làm điểm commit. Khi khởi động, xác minh pointer và generation, chọn phiên bản hợp lệ theo quy tắc rõ ràng, rồi mới phân loại và dọn dữ liệu mồ côi.

Cleanup phải phối hợp với writer, reader và backup. Nếu không thể chứng minh một tệp không còn được sử dụng, hãy giữ lại hoặc đưa vào quarantine thay vì xóa theo tuổi tệp. Kết hợp journal, checksum, khóa, backup và kiểm thử crash sẽ giúp quy trình thay thế có thể phục hồi và giải thích được sau sự cố.

