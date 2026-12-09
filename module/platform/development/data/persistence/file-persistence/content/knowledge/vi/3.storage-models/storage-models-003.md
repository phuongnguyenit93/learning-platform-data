# Lựa chọn tệp dữ liệu và tệp siêu dữ liệu đi kèm

Một kho lưu trữ bằng tệp thường có ít nhất hai loại thông tin: **dữ liệu chính** mà ứng dụng cần bảo toàn và **siêu dữ liệu** mô tả cách đọc, nhận diện, kiểm tra hoặc quản lý dữ liệu đó. Dữ liệu chính có thể là nội dung tài liệu, bản ghi nghiệp vụ, ảnh, nhật ký hoặc một khối byte. Siêu dữ liệu có thể cho biết định dạng, phiên bản, kích thước, checksum, thời điểm cập nhật, vị trí chỉ mục hoặc trạng thái hoàn tất.

Trong Java, ta có thể đặt hai loại thông tin trong cùng một tệp, hoặc lưu siêu dữ liệu ở một tệp đi kèm (sidecar). Lựa chọn này ảnh hưởng đến cách cập nhật, độ bền, khôi phục sau sự cố, sao lưu và phối hợp nhiều tiến trình. Nếu dữ liệu và siêu dữ liệu được lưu riêng, ứng dụng phải có quy tắc để xác định chúng thuộc về cùng một phiên bản.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, mục tiêu là xây dựng lưu trữ bền vững bằng `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Vì vậy, việc chọn tệp dữ liệu và tệp siêu dữ liệu cần được xem là một phần của thiết kế lưu trữ: ta phải biết dữ liệu nào là nguồn chính, siêu dữ liệu nào có thể tái tạo, cách công bố một phiên bản mới và cách phát hiện một cặp tệp không còn khớp nhau.

## 1. Phân biệt dữ liệu chính và siêu dữ liệu

**Dữ liệu chính** (data file) chứa nội dung mà ứng dụng cần lưu giữ. Nếu đây là một kho tài liệu, dữ liệu chính có thể là byte của tài liệu. Nếu đây là nhật ký, nó có thể là chuỗi bản ghi theo thứ tự. Nếu đây là snapshot của trạng thái ứng dụng, nó có thể là một cấu trúc JSON hoặc định dạng nhị phân.

**Siêu dữ liệu** (metadata) mô tả dữ liệu chính hoặc quy trình quản lý dữ liệu. Ví dụ:

- `formatVersion`: phiên bản cấu trúc để chọn bộ giải mã phù hợp.
- `recordId`: định danh logic của bản ghi.
- `generation`: mã phiên bản của lần ghi cụ thể.
- `length`: kích thước dữ liệu theo byte.
- `checksum`: giá trị kiểm tra để phát hiện dữ liệu bị thay đổi ngoài dự kiến.
- `createdAt`, `updatedAt`: thời điểm do ứng dụng ghi nhận.
- `recordCount`, `indexOffset`: thông tin giúp tìm hoặc duyệt bản ghi nhanh hơn.
- `state`: trạng thái của lần ghi, ví dụ `PREPARED` hoặc `COMMITTED` trong một giao thức nhiều bước.

Không phải thông tin nào cũng nên được gọi là metadata của cùng một loại. Phiên bản định dạng là thông tin cần để diễn giải dữ liệu; checksum hỗ trợ kiểm tra toàn vẹn; chỉ mục giúp tăng tốc truy cập; trạng thái commit hỗ trợ khôi phục. Chúng có vòng đời và mức độ tin cậy khác nhau.

Ví dụ một dữ liệu chính có thể là `customer-42.bin`, còn sidecar là `customer-42.meta`:

```text
customers/
  customer-42.bin
  customer-42.meta
```

Tệp `.bin` chứa payload. Tệp `.meta` mô tả payload đó, chẳng hạn phiên bản định dạng, kích thước, mã phiên bản và checksum. Tên giống nhau giúp con người nhận biết quan hệ, nhưng chỉ tên tệp chưa đủ để chứng minh hai tệp thuộc cùng một lần ghi.

## 2. Chọn lưu chung hay tách sidecar?

Có ba cách tổ chức thường gặp.

### Đưa metadata vào đầu tệp dữ liệu

Tệp bắt đầu bằng một header có cấu trúc, sau đó là payload:

```text
+----------------------+------------------------------+
| Header / metadata    | Payload                     |
+----------------------+------------------------------+
| magic, version, size | bytes của dữ liệu chính     |
+----------------------+------------------------------+
```

Ưu điểm là header và payload thuộc cùng một đối tượng tệp. Một lần mở có thể đọc cả hai; thao tác thay thế toàn bộ tệp bằng một phiên bản mới cũng thay thế cả metadata lẫn payload. Cách này phù hợp khi metadata nhỏ, ít thay đổi độc lập và luôn cần để diễn giải payload.

Đổi lại, ứng dụng phải biết cách tìm payload sau header. Nếu metadata thay đổi kích thước, vị trí payload có thể thay đổi; do đó định dạng cần có quy tắc mã hóa độ dài và phiên bản. Khi cập nhật một trường header bằng thao tác ghi tại chỗ, ứng dụng vẫn có thể tạo ra trạng thái không nhất quán nếu sự cố xảy ra giữa lúc ghi.

### Lưu metadata trong tệp sidecar

Sidecar là một tệp riêng nằm cạnh dữ liệu chính:

```text
customers/
  customer-42.bin
  customer-42.meta
```

Ưu điểm:

- Có thể đọc metadata mà không cần đọc toàn bộ payload, hữu ích với tệp lớn.
- Metadata có thể dùng định dạng văn bản dễ kiểm tra, chẳng hạn Properties, JSON hoặc YAML.
- Có thể thay đổi chỉ mục, trạng thái hoặc thông tin vận hành mà không phải viết lại toàn bộ payload.
- Có thể đặt quyền truy cập, chính sách lưu giữ hoặc quy trình sao lưu riêng nếu yêu cầu thực sự khác nhau.

Nhược điểm:

- Hai tệp có thể bị lệch phiên bản nếu chỉ một tệp được ghi thành công.
- Người đọc phải tìm và xác minh sidecar tương ứng với payload.
- Sao lưu hoặc di chuyển chỉ một trong hai tệp có thể tạo ra một bản dữ liệu không thể diễn giải hoặc xác minh.
- Việc đổi tên/thay thế hai tệp không tạo thành một giao dịch nguyên tử chung trên hệ thống tệp thông thường.

Sidecar phù hợp khi metadata có ích độc lập hoặc có vòng đời khác payload, nhưng cần một giao thức rõ ràng để ghép cặp và công bố phiên bản.

### Lưu metadata trong manifest hoặc chỉ mục riêng

Khi một kho có nhiều tệp dữ liệu, một manifest có thể mô tả tất cả các tệp:

```text
store/
  manifest.json
  objects/
    000041.bin
    000042.bin
    000043.bin
```

Manifest có thể lưu tên tệp, ID logic, kích thước, checksum, phiên bản định dạng và thứ tự bản ghi. Cách này thuận tiện khi cần liệt kê, tìm kiếm hoặc khôi phục toàn bộ kho. Tuy nhiên, manifest trở thành một thành phần quan trọng: nếu manifest hỏng hoặc không khớp với các object, ứng dụng có thể không biết dữ liệu nào đang được công bố.

Chỉ mục có thể được tái tạo từ dữ liệu chính thì nên được xem là dữ liệu dẫn xuất. Ứng dụng cần có cách xây dựng lại chỉ mục khi nó thiếu hoặc hỏng, và tránh để chỉ mục trở thành nguồn sự thật duy nhất nếu payload vẫn còn.

## 3. Tiêu chí quyết định

| Tiêu chí | Metadata trong cùng tệp | Sidecar hoặc manifest riêng |
|---|---|---|
| Metadata nhỏ, luôn cần khi đọc payload | Thường phù hợp | Có thể tạo thêm một bước mở và kiểm tra |
| Metadata lớn hoặc có chỉ mục | Header có thể trở nên phức tạp | Thường phù hợp hơn |
| Metadata thay đổi thường xuyên, payload ít thay đổi | Có thể buộc ghi lại payload hoặc cập nhật tại chỗ | Có thể cập nhật riêng, nhưng cần quản lý phiên bản |
| Cần thay thế toàn bộ payload và mô tả cùng lúc | Một tệp dễ quản lý như một đơn vị | Cần giao thức commit cho nhiều tệp |
| Cần đọc metadata trước khi tải payload lớn | Có thể đọc riêng header | Sidecar cho phép đọc độc lập |
| Cần sao lưu và di chuyển | Một đối tượng dễ đóng gói | Phải bảo đảm sao lưu cùng một snapshot |
| Chỉ mục có thể tái tạo | Có thể lưu trong cùng định dạng | Nên tách như dữ liệu dẫn xuất nếu giúp tái tạo và cập nhật dễ hơn |

Hãy trả lời những câu hỏi sau trước khi chọn:

1. Metadata nào bắt buộc để giải mã payload? Metadata nào chỉ giúp tăng tốc hoặc hỗ trợ vận hành?
2. Payload và metadata có thường được cập nhật cùng lúc không?
3. Có cần đọc metadata mà không tải toàn bộ payload không?
4. Metadata có thể tái tạo từ payload hay nguồn khác không?
5. Nếu chỉ một tệp được ghi thành công, ứng dụng phải nhận biết và phục hồi như thế nào?
6. Khi backup, restore hoặc di chuyển kho dữ liệu, làm sao giữ được quan hệ giữa các tệp?

Nếu metadata nhỏ và luôn gắn chặt với nội dung, header trong cùng tệp thường đơn giản hơn. Nếu metadata lớn, có thể tái tạo hoặc có vòng đời riêng, sidecar/manifest có thể phù hợp hơn. Quyết định cuối cùng phải tính đến quy trình cập nhật và khôi phục, không chỉ cách đọc dữ liệu khi mọi thứ hoạt động bình thường.

## 4. Thiết kế quan hệ giữa payload và sidecar

Khi dùng sidecar, cần ghi đủ thông tin để xác minh rằng sidecar mô tả đúng payload. Một cấu trúc metadata đơn giản có thể như sau:

```properties
formatVersion=1
recordId=customer-42
generation=000043
dataFile=customer-42.bin
length=8192
checksumAlgorithm=SHA-256
checksum=5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef
```

Trong đó:

- `formatVersion` cho biết cấu trúc metadata và cách diễn giải payload.
- `recordId` nhận diện bản ghi ở tầng nghiệp vụ; nó không phải định danh inode hoặc `fileKey()` của hệ thống tệp.
- `generation` liên kết payload và metadata thuộc cùng một lần cập nhật.
- `dataFile` xác định payload mà sidecar mô tả. Nếu đường dẫn này được đọc từ metadata, ứng dụng phải kiểm soát việc phân giải đường dẫn để tránh truy cập ra ngoài thư mục dữ liệu.
- `length` cho phép phát hiện tệp bị cắt cụt hoặc sai kích thước.
- `checksumAlgorithm` và `checksum` cho phép kiểm tra nội dung payload.

Checksum phải được tính trên đúng dãy byte đã quy định. Hai bên cần thống nhất checksum bao gồm header hay chỉ payload, có bỏ qua vùng đệm nào không và dùng thuật toán nào. Nếu dữ liệu bị cắt cụt, thay đổi hoặc ghép nhầm với metadata của phiên bản khác, kiểm tra độ dài, generation và checksum có thể phát hiện vấn đề.

Checksum thông thường như SHA-256 giúp phát hiện thay đổi ngoài dự kiến khi giá trị checksum được tin cậy. Nó không chứng minh nguồn gốc dữ liệu nếu kẻ tấn công có thể sửa cả payload lẫn sidecar. Khi cần xác thực chống giả mạo, phải dùng MAC hoặc chữ ký số và quản lý khóa phù hợp.

Không dùng thời gian sửa đổi của tệp làm bằng chứng duy nhất rằng hai tệp thuộc cùng phiên bản. Đồng hồ hệ thống có thể sai, độ phân giải timestamp khác nhau và thao tác sao chép có thể bảo toàn hoặc thay đổi timestamp theo cách khác nhau.

## 5. Vấn đề cập nhật hai tệp

Giả sử ứng dụng ghi payload mới vào `customer-42.bin`, sau đó cập nhật `customer-42.meta`. Nếu tiến trình dừng giữa hai thao tác, ta có thể gặp các trạng thái:

| Payload | Sidecar | Hệ quả |
|---|---|---|
| Cũ | Cũ | Phiên bản trước vẫn có thể dùng được |
| Mới | Cũ | Sidecar mô tả sai payload; checksum hoặc generation không khớp |
| Cũ | Mới | Metadata tham chiếu payload chưa được công bố; kiểm tra không khớp |
| Mới | Mới | Có thể là phiên bản mới hợp lệ nếu cả hai đã ghi đầy đủ và được công bố đúng cách |

Hai lần `Files.move(...)` riêng biệt không tạo thành một giao dịch nguyên tử chung. `ATOMIC_MOVE` chỉ áp dụng cho một thao tác di chuyển đơn lẻ theo khả năng của provider; nó không làm cho việc thay payload và sidecar trở thành một thao tác không thể chia cắt.

Một quy trình ghi an toàn hơn cần tách **chuẩn bị phiên bản mới** khỏi **công bố phiên bản mới**. Có thể dùng các thư mục generation bất biến:

```text
store/
  generations/
    gen-000042/
      data.bin
      metadata.properties
      COMMITTED
    gen-000043/
      data.bin
      metadata.properties
      COMMITTED
  CURRENT
```

Quy trình tổng quát:

1. Tạo thư mục generation mới với tên duy nhất; không ghi đè generation đang được reader sử dụng.
2. Ghi payload vào tệp tạm trong generation mới, hoàn tất ghi và yêu cầu đồng bộ nội dung khi yêu cầu độ bền cần điều đó.
3. Tính kích thước và checksum từ byte payload đã ghi; tạo metadata chứa cùng generation ID.
4. Ghi metadata vào tệp tạm, hoàn tất ghi và yêu cầu đồng bộ phù hợp.
5. Đổi tên các tệp tạm thành tên cuối cùng trong generation mới. Xác minh cả payload lẫn metadata.
6. Khi yêu cầu độ bền sau sự cố hệ thống, đồng bộ metadata của thư mục generation sau các thao tác đổi tên nếu nền tảng cho phép.
7. Chỉ sau khi generation mới hoàn chỉnh, công bố nó bằng một commit marker có tên duy nhất (được tạo mới như một thao tác riêng) hoặc một con trỏ phiên bản được cập nhật theo cơ chế nguyên tử phù hợp với hệ thống tệp.
8. Khi cần bảo vệ cả thay đổi tên khỏi mất điện, tiếp tục đồng bộ thư mục chứa commit marker hoặc con trỏ theo khả năng nền tảng.
9. Reader chỉ đọc generation đã được công bố và xác minh `generation`, `length`, `checksum` trước khi dùng payload.

Điểm mấu chốt là **không công bố một generation đang ghi dở**. Một commit marker rỗng có tên duy nhất có thể được tạo sau khi tất cả tệp của generation đã hoàn tất; sự tồn tại của marker là điểm công bố theo giao thức và reader bỏ qua thư mục chưa có marker hợp lệ. Nếu marker có nội dung, hãy ghi nội dung vào tệp tạm rồi công bố marker theo một thao tác riêng. Nếu dùng tệp `CURRENT` làm con trỏ, thao tác thay thế con trỏ phải có bảo đảm nguyên tử đã được kiểm tra trên nền tảng triển khai. Nếu không hỗ trợ, ứng dụng cần một chiến lược công bố khác hoặc phải báo lỗi thay vì âm thầm coi thao tác ghi thường là nguyên tử.

Quy trình trên vẫn phải xem xét đồng bộ metadata thư mục và giới hạn của phần cứng/hệ điều hành. `FileChannel.force(true)` có thể yêu cầu đồng bộ nội dung và metadata của tệp, nhưng Java không có API đồng bộ thư mục khả chuyển trên mọi nền tảng. Vì vậy, mức bảo đảm sau mất điện cần được xác định và kiểm thử theo môi trường triển khai.

## 6. Ví dụ Java: ghi payload tạm và tạo sidecar

Ví dụ sau minh họa cách chuẩn bị một cặp payload/metadata. Nó dùng SHA-256 để tính checksum và `FileChannel.force(true)` để yêu cầu đồng bộ nội dung tệp. Đây là phần chuẩn bị của quy trình; việc công bố cặp tệp như một generation hoàn chỉnh cần thực hiện theo giao thức ở mục trước.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Properties;

record PayloadMetadata(
        String recordId,
        String generation,
        long length,
        String checksum) {}

final class SidecarWriter {
    static PayloadMetadata prepare(
            Path generationDirectory,
            String recordId,
            String generation,
            byte[] payload) throws IOException {

        Files.createDirectories(generationDirectory);

        Path dataTemp = generationDirectory.resolve("data.bin.tmp");
        Path metadataTemp = generationDirectory.resolve("metadata.properties.tmp");

        Files.write(dataTemp, payload,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        forceFile(dataTemp);

        String checksum = sha256(dataTemp);
        PayloadMetadata metadata = new PayloadMetadata(
                recordId, generation, Files.size(dataTemp), checksum);

        Properties properties = new Properties();
        properties.setProperty("formatVersion", "1");
        properties.setProperty("recordId", metadata.recordId());
        properties.setProperty("generation", metadata.generation());
        properties.setProperty("dataFile", "data.bin");
        properties.setProperty("length", Long.toString(metadata.length()));
        properties.setProperty("checksumAlgorithm", "SHA-256");
        properties.setProperty("checksum", metadata.checksum());

        try (OutputStream output = Files.newOutputStream(
                metadataTemp,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            properties.store(output, "Payload metadata");
        }
        forceFile(metadataTemp);

        return metadata;
    }

    private static void forceFile(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
    }

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (var input = Files.newInputStream(path)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 không có trong runtime", exception);
        }
    }
}
```

Ví dụ yêu cầu Java 17 vì dùng `record`, `var` và `HexFormat`. `CREATE_NEW` giúp tránh vô tình ghi đè tệp tạm đã tồn tại; generation directory phải là mới hoặc đã được kiểm tra và dọn dẹp theo quy trình riêng. Hàm `prepare` để lại hai tệp `.tmp` và trả metadata cho bước tiếp theo; nó chưa đổi tên chúng, chưa tạo commit marker và chưa công bố generation. Nếu có lỗi, ứng dụng cần giữ generation ở trạng thái chưa công bố để tiến trình phục hồi có thể nhận diện và xử lý.

Trong ứng dụng thật, nên tính checksum trong lúc ghi payload nếu luồng ghi có thể cập nhật `MessageDigest` trực tiếp, tránh phải đọc lại toàn bộ tệp lớn. Ví dụ trên đọc lại để mã nguồn dễ theo dõi và cho thấy checksum được tính từ byte đã lưu.

## 7. Đọc và xác minh một cặp tệp

Reader không nên tin sidecar chỉ vì tệp tồn tại. Một quy trình đọc nên:

1. Xác định generation đã được công bố theo quy tắc của kho.
2. Đọc metadata và kiểm tra `formatVersion`, `recordId`, `generation` cùng tên payload.
3. Kiểm tra payload tồn tại và kích thước thực tế bằng `Files.size(...)` khớp `length`.
4. Tính lại checksum và so sánh với giá trị metadata.
5. Chỉ giải mã và đưa payload vào trạng thái ứng dụng sau khi các kiểm tra bắt buộc đạt.

Nếu bất kỳ bước nào thất bại, hãy đánh dấu generation không hợp lệ và chuyển sang chính sách khôi phục, ví dụ dùng generation đã commit trước đó hoặc khôi phục từ backup đã xác minh. Không tự động tạo sidecar mặc định cho một payload không rõ nguồn gốc; hành động đó có thể che giấu việc ghép nhầm hoặc hỏng dữ liệu.

Một số nguyên tắc khi xác minh:

- Kiểm tra độ dài trước khi cấp phát bộ nhớ theo kích thước do metadata cung cấp; đặt giới hạn tối đa để tránh tệp hỏng gây cấp phát quá lớn.
- Chuẩn hóa và giới hạn đường dẫn payload trong thư mục generation dự kiến. Không cho metadata không tin cậy chỉ định đường dẫn tùy ý.
- Dùng so sánh checksum theo dạng byte hoặc chuỗi hex chuẩn hóa, và quy định chính xác thuật toán.
- Phân biệt lỗi metadata không đọc được, payload thiếu, sai kích thước và checksum không khớp để hỗ trợ chẩn đoán.
- Ghi log đủ generation và đường dẫn logic để có thể điều tra, nhưng tránh ghi nội dung nhạy cảm của payload.

## 8. Metadata nào là nguồn sự thật?

Một hệ thống có thể có nhiều bản metadata: header bên trong payload, sidecar, manifest tổng, chỉ mục và log giao dịch. Nếu không quy định thứ tự ưu tiên, các bản này có thể mâu thuẫn và ứng dụng không biết tin bản nào.

Hãy phân loại:

| Loại metadata | Vai trò | Cách xử lý khi mất hoặc hỏng |
|---|---|---|
| Header định dạng trong payload | Cần để giải mã nội dung | Nếu không thể đọc, payload có thể không sử dụng được |
| Sidecar mô tả generation | Ghép payload với phiên bản và kiểm tra | Có thể khôi phục từ bản sao/manifest nếu có đủ căn cứ; nếu không, đánh dấu generation chưa xác minh |
| Checksum | Phát hiện lỗi nội dung | Có thể tính lại nếu payload được tin cậy và quy tắc checksum đã biết; không thể tự xác nhận payload vốn đúng |
| Index hoặc cache | Tăng tốc tìm kiếm | Thường có thể tái tạo từ dữ liệu chính |
| Commit marker hoặc manifest công bố | Xác định phiên bản được xem là hoàn tất | Phải phục hồi theo journal hoặc generation trước; không tự suy ra từ tên tệp mới nhất |
| Backup catalog | Giúp tìm snapshot sao lưu | Có thể xây dựng lại từ danh sách backup nếu định dạng và quan hệ được xác minh |

Nguồn sự thật nên là phần dữ liệu có thẩm quyền theo thiết kế. Ví dụ, payload là nguồn sự thật của nội dung; metadata là nguồn sự thật của phiên bản định dạng và quy tắc ghép cặp; index chỉ là dữ liệu dẫn xuất. Commit marker xác định generation nào đã được công bố, chứ không chứng minh nội dung không hỏng; reader vẫn phải kiểm tra checksum.

## 9. Khóa và cập nhật đồng thời

Nếu hai tiến trình cùng cập nhật payload và sidecar, cả hai có thể tạo generation hoặc metadata không khớp nếu không phối hợp. Khóa trong một JVM như `synchronized` không điều phối được tiến trình độc lập.

Với kho tệp dùng chung, cần xác định:

- Phạm vi khóa: khóa một bản ghi, một generation hay toàn bộ manifest.
- Thời điểm lấy khóa: trước khi đọc phiên bản nền hay chỉ trước khi công bố.
- Quy tắc ghi: generation mới có tên duy nhất; writer không ghi đè generation đã công bố.
- Xung đột: writer phải kiểm tra phiên bản nền còn là phiên bản mà nó đã đọc hay không.
- Reader: có thể đọc generation bất biến mà không giữ khóa dài, miễn là generation chưa bị thu gom trong khi reader đang dùng.

`FileLock` qua `FileChannel` có thể hỗ trợ khóa liên tiến trình, nhưng hành vi phụ thuộc hệ điều hành và hệ thống tệp; khóa thường mang tính tư vấn. Mọi tiến trình tham gia phải tuân theo cùng giao thức. Nếu có garbage collector dọn generation cũ, nó phải bảo đảm không xóa generation mà reader đang sử dụng; có thể cần khóa, lease, khoảng lưu giữ hoặc cơ chế tham chiếu rõ ràng.

## 10. Backup và khôi phục phải giữ nguyên một snapshot

Khi sidecar và payload thuộc cùng một generation, backup phải sao lưu chúng như một đơn vị logic. Nếu backup payload ở thời điểm T1 và sidecar ở T2 sau khi writer đã công bố phiên bản mới, bản backup có thể ghép hai phiên bản khác nhau.

Các cách giảm rủi ro:

1. Sao lưu generation bất biến đã commit thay vì sao chép các tệp đang được ghi.
2. Ghi nhận generation ID và manifest của snapshot trong backup catalog.
3. Nếu phải sao lưu thư mục đang hoạt động, dùng khóa hoặc snapshot nhất quán do hệ thống lưu trữ hỗ trợ.
4. Sau khi backup, kiểm tra kích thước và checksum; định kỳ thực hiện restore thử vào thư mục riêng.
5. Giữ lại generation trước trong khoảng thời gian đủ để reader và quy trình khôi phục hoàn tất.

Backup chỉ được xem là hữu ích khi có thể khôi phục và xác minh. Một bản sao có đủ tên tệp nhưng thiếu sidecar, thiếu commit marker hoặc không khớp checksum chưa phải một snapshot hợp lệ.

## 11. Tổ chức thư mục và đặt tên

Tên tệp nên thể hiện quan hệ mà không phụ thuộc vào việc tên là bằng chứng duy nhất của phiên bản. Có thể tổ chức theo ID logic và generation:

```text
store/
  objects/
    customer-42/
      generations/
        gen-000042/
          data.bin
          metadata.properties
          COMMITTED
        gen-000043/
          data.bin
          metadata.properties
          COMMITTED
  manifests/
    catalog.json
  temporary/
  backups/
```

Một số quy tắc hữu ích:

- Dùng tên generation duy nhất, không tái sử dụng tên của generation đã từng công bố.
- Đặt tệp tạm cùng filesystem với đích dự kiến để thao tác di chuyển có cơ hội được hỗ trợ nguyên tử.
- Không để tên sidecar được suy ra từ một chuỗi không được kiểm soát mà có thể thoát khỏi thư mục dữ liệu.
- Tách thư mục temporary và backup để quy trình dọn dẹp không xóa nhầm dữ liệu đã công bố.
- Quy định rõ cách nhận diện thư mục chưa commit, generation cũ và backup hết hạn.
- Nếu có manifest tổng, ghi rõ generation được tham chiếu và cách phát hiện manifest hỏng.

## 12. Kiểm thử các tình huống lỗi

Kiểm thử chỉ với trường hợp payload và sidecar đều ghi thành công chưa đủ. Hãy kiểm tra các điểm có thể gián đoạn:

1. Dừng tiến trình khi payload tạm đã ghi xong nhưng metadata chưa ghi.
2. Dừng tiến trình sau khi metadata đã ghi nhưng trước khi generation được commit.
3. Tạo sidecar có generation khác payload.
4. Thay đổi một byte payload để xác minh checksum phát hiện lỗi.
5. Cắt cụt payload hoặc sửa trường `length` để xác minh reader từ chối dữ liệu sai.
6. Xóa sidecar, commit marker hoặc manifest và kiểm tra chính sách phục hồi.
7. Chạy hai writer đồng thời để kiểm tra xung đột generation và công bố.
8. Sao lưu trong lúc có cập nhật, sau đó restore và xác minh snapshot.
9. Mô phỏng hết dung lượng, lỗi quyền và lỗi di chuyển tệp.
10. Kiểm tra hành vi `ATOMIC_MOVE` và đồng bộ tệp trên hệ điều hành, filesystem triển khai thực tế.

Kiểm thử dừng tiến trình không tương đương với thử nghiệm mất điện. Nếu yêu cầu độ bền bao gồm sự cố hệ điều hành hoặc nguồn điện, cần kiểm chứng cả thứ tự đồng bộ và giới hạn của thiết bị lưu trữ.

## 13. Checklist chọn mô hình

- [ ] Xác định payload nào là dữ liệu chính và metadata nào là bắt buộc để giải mã.
- [ ] Phân loại metadata thành header, sidecar, manifest, index, checksum hoặc commit state.
- [ ] Chọn lưu chung khi metadata nhỏ, gắn chặt và luôn cần cùng payload.
- [ ] Chọn sidecar khi metadata có ích độc lập hoặc có vòng đời khác payload.
- [ ] Gắn `recordId` và `generation` để tránh ghép nhầm phiên bản.
- [ ] Kiểm tra `length` và checksum trước khi sử dụng payload quan trọng.
- [ ] Thiết kế một điểm công bố/commit rõ ràng; không coi nhiều lần rename riêng lẻ là một giao dịch chung.
- [ ] Quy định nguồn sự thật và cách tái tạo metadata dẫn xuất.
- [ ] Dùng khóa hoặc cơ chế phối hợp khi có nhiều tiến trình ghi.
- [ ] Backup payload, sidecar và manifest từ cùng một snapshot.
- [ ] Thử restore định kỳ và kiểm tra dữ liệu sau phục hồi.
- [ ] Kiểm thử các điểm gián đoạn và hành vi filesystem trên nền tảng triển khai.

## 14. Tự kiểm tra

1. Khi nào nên đưa metadata vào header của tệp dữ liệu thay vì tạo sidecar?
2. Vì sao hai tệp `data.bin` và `data.meta` có cùng tiền tố tên vẫn có thể thuộc hai generation khác nhau?
3. Checksum có thể phát hiện loại lỗi nào, và vì sao nó không tự chứng minh nguồn gốc dữ liệu?
4. Nếu tiến trình dừng sau khi payload mới được ghi nhưng sidecar vẫn cũ, reader nên làm gì?
5. Vì sao hai thao tác `ATOMIC_MOVE` riêng biệt không tạo thành giao dịch nguyên tử cho một cặp tệp?
6. Commit marker hoặc manifest giúp reader xác định phiên bản hoàn tất như thế nào?
7. Vì sao backup payload và sidecar ở hai thời điểm khác nhau có thể tạo ra snapshot không hợp lệ?

Việc chọn tệp dữ liệu và metadata đi kèm là quyết định về mô hình lưu trữ và quy trình khôi phục. Lưu chung giúp một tệp mang theo thông tin cần thiết để đọc chính nó; sidecar và manifest hỗ trợ quản lý dữ liệu lớn hoặc có metadata độc lập. Khi tách chúng, ứng dụng phải liên kết các tệp bằng ID và generation, xác minh độ dài cùng checksum, và chỉ công bố một phiên bản sau khi mọi thành phần đã sẵn sàng. Thiết kế tốt cho phép phát hiện trạng thái ghi dở, giữ lại phiên bản hợp lệ trước đó và khôi phục dữ liệu theo một quy tắc có thể kiểm thử.
