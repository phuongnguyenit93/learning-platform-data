# Mối liên hệ giữa biểu diễn dữ liệu, bố cục tệp và khả năng phục hồi

Khi một ứng dụng lưu dữ liệu xuống đĩa, dữ liệu phải đi qua một chuỗi quyết định: mô hình trong bộ nhớ được chuyển thành byte như thế nào, các byte được chia thành bản ghi ra sao, bản ghi nằm trong những tệp và thư mục nào, và ứng dụng nhận biết trạng thái đã ghi thành công bằng cách nào. Ba quyết định này gắn chặt với nhau. Một định dạng dễ đọc nhưng không có ranh giới bản ghi rõ ràng có thể khó phục hồi sau khi ghi dở. Một bố cục thư mục có nhiều bản sao nhưng không có quy tắc xác định bản nào đã được xác nhận có thể khiến ứng dụng khôi phục nhầm trạng thái.

Trong Java, `Path` biểu diễn vị trí tệp và thư mục, còn `Files` cùng các API trong `java.nio.channels` hỗ trợ đọc, ghi, di chuyển và đồng bộ dữ liệu. Những API này cung cấp công cụ để xây dựng lưu trữ bền vững; độ tin cậy cuối cùng vẫn phụ thuộc vào định dạng, thứ tự thao tác, hệ thống tệp và quy tắc phục hồi mà ứng dụng thiết kế.

## 1. Ba lớp của một lần lưu dữ liệu

Có thể nhìn một lần lưu dữ liệu qua ba lớp liên tiếp:

1. **Biểu diễn trong ứng dụng:** đối tượng và quy tắc nghiệp vụ, chẳng hạn một tài khoản có mã định danh, số dư và phiên bản cập nhật.
2. **Biểu diễn trên đĩa:** cách chuyển đối tượng thành byte, chẳng hạn JSON mã hóa UTF-8, CSV hoặc bản ghi nhị phân.
3. **Bố cục lưu trữ:** cách tổ chức byte thành tệp, thư mục, ảnh chụp trạng thái, nhật ký và bản sao lưu.

Khả năng phục hồi xuất hiện khi cả ba lớp cung cấp đủ thông tin để phân biệt dữ liệu hợp lệ, dữ liệu ghi dở và dữ liệu đã được xác nhận. Ví dụ, nếu một tệp chứa nhiều bản ghi nhưng không có dấu phân cách hoặc trường độ dài, chương trình có thể không biết phải dừng ở đâu khi bản ghi cuối bị cắt cụt. Nếu mỗi bản ghi có độ dài, số thứ tự và mã kiểm tra, chương trình có cơ sở để xác định bản ghi nào còn nguyên vẹn.

| Lớp | Câu hỏi thiết kế | Ảnh hưởng đến phục hồi |
|---|---|---|
| Mô hình nghiệp vụ | Trạng thái nào được xem là hợp lệ? | Xác định các bất biến cần kiểm tra sau khi đọc |
| Định dạng byte | Bản ghi bắt đầu, kết thúc và được phiên bản hóa ra sao? | Xác định khả năng phát hiện dữ liệu thiếu, sai định dạng hoặc sai thứ tự |
| Bố cục tệp | Tệp nào là trạng thái đã xác nhận, tệp nào là tạm hoặc bản sao? | Xác định nguồn dữ liệu có thể dùng khi khởi động lại |

Vì vậy, không nên chọn định dạng chỉ dựa trên việc nó dễ đọc hay ngắn gọn. Cần chọn theo đơn vị dữ liệu muốn ghi, đơn vị muốn phục hồi và loại lỗi ứng dụng phải chịu được.

## 2. Biểu diễn dữ liệu quyết định đơn vị phục hồi

### Tệp JSON chứa toàn bộ trạng thái

Một tệp JSON có thể chứa toàn bộ trạng thái của một đối tượng hoặc một tập dữ liệu nhỏ. Cách này dễ đọc, dễ kiểm tra bằng công cụ thông thường và phù hợp với ảnh chụp trạng thái (*snapshot*). Khi cập nhật, ứng dụng tạo nội dung mới hoàn chỉnh rồi thay thế tệp cũ bằng quy trình ghi tệp tạm và di chuyển nguyên tử.

Ưu điểm là trạng thái được đọc như một đơn vị. Nếu tệp mới hợp lệ, ứng dụng dùng toàn bộ trạng thái mới; nếu thao tác công bố tệp mới chưa xảy ra, tệp cũ vẫn có thể còn nguyên. Nhược điểm là một lỗi cú pháp hoặc một đoạn byte bị hỏng có thể khiến toàn bộ tệp không đọc được. Với dữ liệu lớn, mỗi lần cập nhật cũng có thể phải tuần tự hóa và ghi lại nhiều dữ liệu không thay đổi.

Nên đưa phiên bản định dạng vào nội dung, ví dụ:

```json
{
  "formatVersion": 2,
  "sequence": 120,
  "accounts": [
    { "id": "acct-17", "balance": 250000, "revision": 8 }
  ]
}
```

`formatVersion` cho biết cấu trúc dữ liệu được diễn giải theo quy tắc nào. `sequence` giúp xác định thứ tự ảnh chụp hoặc đối chiếu với nhật ký. Khi đọc, ứng dụng cần kiểm tra phiên bản, trường bắt buộc, kiểu dữ liệu và các bất biến nghiệp vụ trước khi coi nội dung là trạng thái hợp lệ.

### Tệp JSON Lines hoặc định dạng mỗi dòng một bản ghi

JSON Lines (thường dùng phần mở rộng `.jsonl`) lưu một đối tượng JSON trên mỗi dòng. Cấu trúc này thuận tiện cho nhật ký chỉ ghi nối tiếp: chương trình có thể đọc từng bản ghi, xử lý tuần tự và giới hạn phần dữ liệu phải đọc lại.

Ranh giới dòng giúp nhận biết bản ghi cuối chưa hoàn chỉnh. Chẳng hạn, nếu mỗi bản ghi được kết thúc bằng ký tự xuống dòng, quá trình phục hồi có thể xác định dòng cuối thiếu dấu kết thúc hoặc không phân tích được. Tuy nhiên, cần quy định rõ chính sách: bỏ phần đuôi chưa hoàn chỉnh, cắt tệp về byte cuối cùng của bản ghi hợp lệ, hay đưa tệp vào khu vực cách ly để kiểm tra. Không nên âm thầm bỏ qua một bản ghi lỗi nằm giữa tệp vì những bản ghi sau có thể phụ thuộc vào nó.

Một dòng JSON có thể chứa ký tự xuống dòng được escape bên trong chuỗi, nhưng bộ ghi vẫn phải tạo đúng một dòng vật lý cho mỗi bản ghi. Nếu cần phát hiện lỗi bit hoặc phân biệt một dòng bị cắt với một dòng hợp lệ nhưng thiếu trường, có thể bổ sung số thứ tự và mã kiểm tra cho từng bản ghi.

### CSV

CSV phù hợp khi dữ liệu có dạng bảng và cần trao đổi với bảng tính hoặc hệ thống khác. Tuy vậy, dấu phẩy, dấu nháy kép và xuống dòng bên trong trường văn bản đều phải được escape theo một quy tắc thống nhất. Chỉ dùng `split(",")` để đọc CSV là không đủ. CSV cũng không tự mô tả kiểu dữ liệu, phiên bản schema hay ý nghĩa của giá trị rỗng; những thông tin đó cần được quy định riêng, chẳng hạn bằng một tệp schema hoặc một phần header có phiên bản.

### Định dạng nhị phân có trường độ dài

Với nhật ký lớn hoặc dữ liệu cần đọc tuần tự hiệu quả, định dạng nhị phân có thể đóng gói mỗi bản ghi theo cấu trúc:

```text
+----------+---------+--------+----------+---------+------------+
| magic    | version | length | sequence | payload | checksum   |
+----------+---------+--------+----------+---------+------------+
```

- `magic` giúp nhận diện đúng loại tệp hoặc bản ghi.
- `version` xác định cách diễn giải các trường.
- `length` cho biết số byte của phần dữ liệu theo quy ước đã chọn.
- `sequence` xác định thứ tự bản ghi.
- `payload` chứa dữ liệu đã tuần tự hóa.
- `checksum` giúp phát hiện byte bị thay đổi hoặc bản ghi bị cắt.

Trường độ dài phải tính theo **byte**, không phải số ký tự. UTF-8 dùng số byte thay đổi theo ký tự nên hai đại lượng này không thể thay thế cho nhau. Khi đọc, cần kiểm tra độ dài tối thiểu, giới hạn độ dài tối đa, số byte thực tế còn lại và mã kiểm tra trước khi cấp phát bộ nhớ hoặc xử lý payload. Giới hạn độ dài cũng ngăn một giá trị hỏng khiến chương trình cố cấp phát bộ nhớ quá lớn.

### Phiên bản hóa và tương thích

Định dạng lưu trữ thường tồn tại lâu hơn một phiên bản chương trình. Vì vậy, hãy xác định cách xử lý khi chương trình mới gặp tệp cũ hoặc khi chương trình cũ gặp trường mới. Một chiến lược phổ biến là:

- Gắn `formatVersion` cho toàn bộ tệp hoặc từng loại bản ghi.
- Cho phép bỏ qua trường tùy chọn chưa biết nếu định dạng quy định điều đó.
- Đặt giá trị mặc định rõ ràng cho trường mới có thể thiếu.
- Viết hàm chuyển đổi từ phiên bản cũ sang phiên bản hiện tại và chỉ công bố dữ liệu sau khi chuyển đổi thành công.
- Từ chối phiên bản không được hỗ trợ thay vì diễn giải byte theo cấu trúc gần giống.

Nếu cần giữ nguyên dữ liệu gốc trong quá trình nâng cấp, hãy tạo tệp chuyển đổi mới, xác minh tệp đó rồi mới cập nhật tham chiếu đến trạng thái đang dùng. Việc ghi đè trực tiếp tệp duy nhất trong lúc chuyển đổi có thể biến một lỗi chuyển đổi thành mất dữ liệu.

## 3. Bố cục thư mục thể hiện vòng đời dữ liệu

Một bố cục tệp tốt cho biết dữ liệu nào đang được sử dụng, dữ liệu nào đang chờ công bố và dữ liệu nào chỉ dùng để phục hồi. Với một kho dữ liệu có ảnh chụp trạng thái và nhật ký, có thể tổ chức như sau:

```text
store/
├── manifest.json
├── snapshots/
│   └── snapshot-000120.json
├── journal/
│   └── segment-000121.log
├── backups/
│   └── snapshot-000100.json
├── quarantine/
└── locks/
    └── store.lock
```

Ý nghĩa của từng phần:

- `manifest.json` ghi tên ảnh chụp đang được chọn, phiên bản định dạng và số thứ tự cuối cùng đã áp dụng.
- `snapshots/` chứa các ảnh chụp trạng thái đã hoàn tất.
- `journal/` chứa các thay đổi phát sinh sau ảnh chụp.
- `backups/` giữ những bản sao đã xác minh để phục hồi khi dữ liệu chính bị hỏng.
- `quarantine/` giữ tệp lỗi hoặc tệp chưa xác định để điều tra, thay vì xóa ngay.
- `locks/` chứa tệp khóa ổn định để phối hợp các tiến trình cùng truy cập kho dữ liệu.

Đây là một ví dụ tổ chức, không phải cấu trúc bắt buộc cho mọi ứng dụng. Một ứng dụng nhỏ chỉ lưu một cấu hình có thể chỉ cần một tệp trạng thái, một tệp tạm và một vài bản sao lưu. Nhật ký giao dịch chỉ cần thiết khi ứng dụng cần ghi nhiều thay đổi nối tiếp hoặc phục hồi đến trạng thái gần nhất mà không phải ghi lại toàn bộ dữ liệu.

Tên tệp nên ổn định và có thể sắp xếp, chẳng hạn dùng mã định danh hoặc số thứ tự thay vì tên hiển thị do người dùng nhập. Nếu một thành phần đường dẫn đến từ đầu vào bên ngoài, cần chuẩn hóa và kiểm tra nó vẫn nằm trong thư mục gốc được phép. Không ghép trực tiếp chuỗi đầu vào vào đường dẫn rồi mặc nhiên coi đó là an toàn.

Tệp tạm nên được tạo trên cùng hệ thống tệp với tệp đích. Cách đơn giản là tạo tệp tạm trong chính thư mục cha của tệp đích. Điều này giúp tránh trường hợp di chuyển phải đi qua hai hệ thống tệp, nơi thao tác nguyên tử thường không được hỗ trợ.

## 4. Ghi tệp an toàn: ghi xong rồi mới công bố

Ghi trực tiếp lên tệp đang được sử dụng có rủi ro lớn. Nếu tiến trình dừng giữa chừng, tệp có thể chỉ còn một phần nội dung mới, trong khi nội dung cũ đã bị ghi đè. Một quy trình phổ biến cho ảnh chụp trạng thái là:

1. Tuần tự hóa trạng thái thành byte và kiểm tra dữ liệu trước khi ghi.
2. Tạo một tệp tạm duy nhất trong cùng thư mục với tệp đích.
3. Ghi hết byte vào tệp tạm; không giả định một lần gọi `write` luôn ghi hết bộ đệm.
4. Gọi `FileChannel.force(true)` để yêu cầu đồng bộ nội dung và metadata của tệp.
5. Di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu hệ thống tệp hỗ trợ.
6. Chỉ sau khi công bố thành công mới coi ảnh chụp mới là trạng thái hiện hành.

Ví dụ sau minh họa phần ghi và công bố một tệp. Phần tuần tự hóa và kiểm tra dữ liệu được thực hiện trước khi gọi hàm:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "write-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

Đoạn mã thể hiện ba điểm quan trọng: tệp tạm nằm cạnh tệp đích, vòng lặp ghi đến khi bộ đệm hết dữ liệu, và nội dung tệp tạm được yêu cầu đồng bộ trước khi di chuyển. Trong triển khai thực tế, ứng dụng còn phải xác định quyền truy cập, quyền sở hữu và thuộc tính tệp cần giữ lại khi thay thế tệp cũ.

`ATOMIC_MOVE` chỉ có hiệu lực khi nhà cung cấp hệ thống tệp hỗ trợ. Nếu không hỗ trợ, Java có thể ném `AtomicMoveNotSupportedException`; khi yêu cầu tính nguyên tử là bắt buộc, ứng dụng nên báo lỗi và giữ nguyên trạng thái cũ thay vì tự động chuyển sang thao tác sao chép rồi xóa. Theo hợp đồng của Java NIO, khi dùng `ATOMIC_MOVE`, cách xử lý nếu đích đã tồn tại phụ thuộc vào nhà cung cấp hệ thống tệp; cần kiểm thử hành vi thay thế trên môi trường triển khai thực tế.

`FileChannel.force(true)` yêu cầu đồng bộ nội dung và metadata của tệp, nhưng mức bảo đảm cuối cùng còn phụ thuộc vào hệ điều hành, thiết bị lưu trữ và loại hệ thống tệp. Việc đổi tên tệp cũng làm thay đổi metadata thư mục. Nếu yêu cầu phải chịu được cả mất điện ngay sau khi đổi tên, hệ thống có thể cần đồng bộ thư mục cha bằng cơ chế phù hợp với nền tảng; Java NIO không cung cấp một cách đồng bộ thư mục di động và đồng nhất trên mọi hệ điều hành.

Một tệp tạm đã được ghi đầy đủ vẫn chưa phải dữ liệu đã công bố. Nếu tiến trình dừng trước thao tác di chuyển, lần khởi động sau phải tiếp tục dùng tệp đích cũ và xem tệp tạm là dữ liệu chưa xác nhận. Chỉ dựa vào tên tệp hoặc thời gian sửa đổi để chọn tệp mới nhất là không đủ.

## 5. Phân biệt tính nguyên tử, độ bền, nhất quán và toàn vẹn

Các thuộc tính sau giải quyết những vấn đề khác nhau:

| Thuộc tính | Ý nghĩa | Cơ chế thường dùng |
|---|---|---|
| Nguyên tử (*atomicity*) | Người đọc không quan sát một nửa nội dung của một lần công bố | Ghi tệp tạm rồi di chuyển nguyên tử |
| Độ bền (*durability*) | Dữ liệu đã xác nhận vẫn còn sau sự cố theo mức bảo đảm đã chọn | `force`, đồng bộ metadata cần thiết và thiết bị lưu trữ đáng tin cậy |
| Nhất quán (*consistency*) | Trạng thái sau phục hồi vẫn thỏa mãn quy tắc nghiệp vụ | Kiểm tra schema, bất biến và thứ tự giao dịch |
| Toàn vẹn (*integrity*) | Có thể phát hiện byte bị thiếu hoặc thay đổi | Độ dài, checksum hoặc hash |
| Loại trừ đồng thời | Các tiến trình không ghi đè cập nhật của nhau | Khóa tiến trình và khóa trong JVM |
| Khả năng khôi phục | Có nguồn dữ liệu hợp lệ để quay lại sau lỗi | Nhật ký, snapshot, backup và quy trình phục hồi |

Một lần di chuyển nguyên tử không tự bảo đảm dữ liệu đã được ghi bền xuống thiết bị. `force` không ngăn hai tiến trình ghi đè nhau. Checksum phát hiện hỏng dữ liệu nhưng không tự sửa được dữ liệu. Backup tạo thêm nguồn phục hồi nhưng không giúp ích nếu chưa từng thử khôi phục và bản sao cũng bị hỏng. Thiết kế đáng tin cậy cần phối hợp các cơ chế theo loại lỗi cần xử lý.

## 6. Nhật ký bản ghi và quy tắc phục hồi

Khi ứng dụng thường xuyên cập nhật một tập dữ liệu lớn, ghi lại toàn bộ snapshot cho mỗi thay đổi có thể tốn kém. Một lựa chọn là ghi thay đổi vào nhật ký (*journal* hoặc *write-ahead log*), sau đó định kỳ tạo snapshot mới.

Một bản ghi nhật ký có thể gồm số thứ tự, độ dài, payload và checksum. Với giao dịch cần xác nhận, nhật ký còn có bản ghi commit riêng. Quy trình đơn giản có thể là:

1. Cấp số thứ tự tăng dần cho thay đổi.
2. Ghi đầy đủ các bản ghi mô tả thay đổi.
3. Ghi bản ghi commit xác nhận giao dịch.
4. Gọi `force` tại ranh giới commit đã chọn.
5. Chỉ trả kết quả thành công cho bên gọi sau khi đạt mức xác nhận mà ứng dụng cam kết.

Khi khởi động, ứng dụng đọc nhật ký từ vị trí hợp lệ đã biết. Với từng bản ghi, nó kiểm tra magic, phiên bản, độ dài, số thứ tự và checksum. Chỉ những giao dịch có đủ dữ liệu và bản ghi commit hợp lệ mới được áp dụng. Nếu phần cuối tệp bị cắt cụt, ứng dụng có thể dừng tại bản ghi hợp lệ cuối cùng và cắt bỏ phần đuôi chưa hoàn tất sau khi đã lưu thông tin chẩn đoán.

Nếu phát hiện lỗi ở giữa nhật ký, không nên bỏ qua tùy tiện rồi áp dụng các bản ghi phía sau. Những thay đổi phía sau có thể phụ thuộc vào trạng thái đã bị mất. Hãy dừng phục hồi tại điểm lỗi, giữ nguyên tệp lỗi trong khu vực cách ly và chuyển sang nguồn snapshot hoặc backup đã được xác minh theo chính sách.

Một nhật ký cần quy tắc áp dụng lặp an toàn. Nếu chương trình có thể chạy lại cùng một bản ghi sau khi khởi động lại, số thứ tự hoặc mã giao dịch phải giúp nhận biết thay đổi đã được áp dụng hay chưa. Nếu không, một lần phục hồi lặp có thể cộng tiền, trừ tồn kho hoặc gửi một thay đổi nghiệp vụ hai lần.

### Tạo snapshot và rút gọn nhật ký

Giả sử snapshot hiện tại đã chứa các thay đổi đến số thứ tự 120. Nhật ký giữ các thay đổi từ 121 trở đi. Khi tạo snapshot mới đến số thứ tự 150:

1. Dựng snapshot mới từ trạng thái đã áp dụng đến 150.
2. Ghi và xác minh snapshot mới bằng quy trình tệp tạm.
3. Cập nhật `manifest` để trỏ đến snapshot mới và ghi số thứ tự 150 bằng một thao tác công bố an toàn.
4. Chỉ sau khi manifest mới đã được xác nhận theo mức độ bền đã chọn mới xóa các đoạn nhật ký không còn cần thiết.

Nếu ứng dụng dừng trước bước 3, manifest cũ vẫn là điểm bắt đầu phục hồi; snapshot mới có thể được xem là tệp chưa được tham chiếu. Nếu ứng dụng dừng sau bước 3, snapshot mới đã là điểm bắt đầu và nhật ký chỉ cần phát lại phần sau số thứ tự 150. Thứ tự này giúp tránh xóa nhật ký trước khi snapshot mới được công bố.

Với ứng dụng nhỏ, một snapshot được ghi nguyên tử cùng backup đã xác minh có thể đủ. Không cần thêm nhật ký giao dịch nếu chi phí và độ phức tạp của việc replay không mang lại lợi ích cho yêu cầu thực tế.

## 7. Khóa khi nhiều luồng hoặc tiến trình cùng ghi

Hai tiến trình có thể cùng đọc một trạng thái cũ, mỗi tiến trình tính ra một trạng thái mới rồi lần lượt ghi đè tệp của nhau. Kết quả là cập nhật của tiến trình ghi sau có thể làm mất cập nhật của tiến trình ghi trước. Ghi nguyên tử chỉ bảo vệ từng lần công bố tệp; nó không tự giải quyết xung đột nghiệp vụ giữa nhiều người ghi.

Có thể dùng tệp khóa ổn định và `FileChannel.lock()` để phối hợp các tiến trình:

```java
import java.nio.channels.FileLock;

try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateStore();
}
```

Tất cả tiến trình ghi vào cùng kho phải tuân theo cùng giao thức khóa. Không nên xóa hoặc thay thế tệp khóa trong khi các tiến trình có thể đang khóa nó, vì một tiến trình có thể giữ khóa trên đối tượng tệp cũ còn tiến trình khác mở một tệp mới cùng tên.

Khóa tệp có giới hạn phụ thuộc nền tảng. Hành vi khóa có thể mang tính tư vấn (*advisory*) và hệ thống tệp mạng có thể có ngữ nghĩa khác hệ thống tệp cục bộ. Trong cùng một JVM, các vùng khóa chồng lấn có thể làm phát sinh `OverlappingFileLockException` thay vì khiến luồng thứ hai chờ như một hàng đợi thông thường. Ứng dụng nhiều luồng nên phối hợp thêm bằng khóa trong JVM, chẳng hạn `ReentrantLock`, rồi mới lấy khóa liên tiến trình.

Nếu nhiều tiến trình không thể tuân thủ cùng một giao thức khóa, cần một cơ chế điều phối khác hoặc thiết kế dữ liệu theo cách tránh ghi cạnh tranh. Chỉ đặt tên tệp khác nhau cho mỗi tiến trình không giải quyết được xung đột khi các thay đổi cần cập nhật chung một trạng thái.

## 8. Kiểm tra toàn vẹn và quản lý backup

Checksum như CRC32C phù hợp để phát hiện lỗi byte ngẫu nhiên trong tệp hoặc bản ghi. Hash như SHA-256 có thể dùng để nhận diện nội dung và kiểm tra bản sao. Tuy nhiên, checksum hay hash không chứng minh nguồn dữ liệu là đáng tin cậy nếu người có thể sửa tệp cũng có thể sửa giá trị kiểm tra. Khi cần phát hiện hành vi sửa đổi có chủ đích, phải cân nhắc HMAC hoặc chữ ký số cùng cách quản lý khóa phù hợp.

Khi tạo backup, nên ghi bản sao vào tệp mới, xác minh có thể đọc và kiểm tra checksum, rồi mới đưa bản sao vào danh sách backup hợp lệ. Backup nên có chính sách giữ nhiều thế hệ và, với dữ liệu quan trọng, nên nằm trên thiết bị hoặc vị trí lưu trữ độc lập với dữ liệu chính. Nếu tất cả bản sao cùng nằm trên một thiết bị, hỏng thiết bị có thể làm mất cả dữ liệu chính lẫn backup.

Đừng chỉ kiểm tra rằng tệp backup tồn tại. Cần định kỳ thực hiện bài kiểm tra khôi phục trong môi trường thử nghiệm: đọc bản sao, xác minh checksum, giải mã theo đúng phiên bản và kiểm tra các bất biến nghiệp vụ. Một bản backup chưa từng khôi phục thành công chưa phải bằng chứng rằng ứng dụng có thể phục hồi.

## 9. Trình tự khởi động và phục hồi tham khảo

Một quy trình khởi động có thể thực hiện theo thứ tự sau:

1. Lấy khóa độc quyền của kho dữ liệu để tránh hai tiến trình phục hồi đồng thời.
2. Đọc manifest; kiểm tra phiên bản, tên tệp được tham chiếu và checksum nếu có.
3. Mở snapshot được tham chiếu, kiểm tra định dạng, độ dài, checksum và bất biến nghiệp vụ.
4. Nếu snapshot không hợp lệ, tìm backup gần nhất đã được xác minh theo chính sách phục hồi; ghi nhận nguồn đã chọn.
5. Đọc và phát lại các giao dịch nhật ký hợp lệ sau số thứ tự snapshot.
6. Xử lý phần đuôi ghi dở theo quy tắc đã định; giữ lại dữ liệu lỗi cần điều tra.
7. Chỉ mở dịch vụ cho thao tác ghi sau khi trạng thái trong bộ nhớ đã vượt qua kiểm tra nhất quán.

Nếu không tìm được snapshot hoặc backup hợp lệ, ứng dụng nên dừng với lỗi rõ ràng và bảo toàn các tệp hiện có để điều tra. Tự tạo một kho dữ liệu rỗng trong tình huống này có thể khiến hệ thống trông như khởi động thành công nhưng thực tế đã bỏ mất dữ liệu cũ.

Quy trình phục hồi cần ghi lại snapshot nào đã dùng, số thứ tự nhật ký cuối cùng đã áp dụng, bản ghi nào bị loại bỏ và lý do. Thông tin này giúp người vận hành phân biệt một lần khởi động bình thường với một lần khôi phục sau sự cố.

## 10. Kiểm thử theo điểm có thể xảy ra sự cố

Kiểm thử lưu trữ không nên chỉ kiểm tra trường hợp ghi thành công. Hãy xác định các điểm mà tiến trình hoặc máy có thể dừng, rồi kiểm tra trạng thái sau khi khởi động lại.

| Tình huống | Điều cần xác minh |
|---|---|
| Dừng trước khi tạo tệp tạm | Tệp đang dùng vẫn đọc được |
| Dừng giữa lúc ghi tệp tạm | Tệp đích cũ vẫn được chọn; tệp tạm không bị coi là đã commit |
| Ghi xong và `force` nhưng chưa di chuyển | Tệp đích cũ vẫn là trạng thái hiện hành |
| Di chuyển hoàn tất rồi tiến trình dừng | Lần khởi động sau đọc được một trạng thái hoàn chỉnh theo giao thức đã chọn |
| Hết dung lượng hoặc mất quyền ghi | Ứng dụng báo lỗi và không công bố dữ liệu dở |
| Atomic move không được hỗ trợ | Ứng dụng tuân thủ chính sách lỗi đã định |
| Bản ghi cuối bị cắt cụt | Phục hồi dừng ở ranh giới hợp lệ và xử lý phần đuôi có kiểm soát |
| Checksum sai ở giữa nhật ký | Không áp dụng tùy tiện các thay đổi phía sau |
| Hai tiến trình cùng cập nhật | Không mất cập nhật do ghi đè cạnh tranh |
| Backup bị hỏng | Hệ thống loại bản sao không hợp lệ và thử nguồn dự phòng khác theo chính sách |

Nên dùng thư mục tạm do bài kiểm thử tạo ra để không làm ảnh hưởng dữ liệu thật. Có thể chèn các điểm gây lỗi có kiểm soát sau từng bước ghi, hoặc chạy tiến trình con rồi dừng nó tại một điểm xác định. Kiểm thử theo điểm dừng giúp xác nhận quy trình phục hồi dựa trên trạng thái tệp thực tế, thay vì chỉ dựa vào đường chạy thành công.

## 11. Chọn thiết kế theo yêu cầu phục hồi

Trước khi quyết định định dạng và bố cục, hãy trả lời các câu hỏi sau:

- **Đơn vị cập nhật là gì?** Một cấu hình, toàn bộ trạng thái hay một bản ghi độc lập?
- **Đơn vị phục hồi là gì?** Toàn bộ snapshot, một dòng nhật ký hay một giao dịch gồm nhiều bản ghi?
- **Khi nào được coi là đã xác nhận?** Sau khi ghi vào bộ đệm, sau `force`, hay sau khi công bố manifest?
- **Có bao nhiêu bên ghi?** Một luồng, nhiều luồng trong JVM hay nhiều tiến trình?
- **Lỗi nào cần chịu được?** Tiến trình dừng, hệ điều hành khởi động lại, mất điện, hỏng byte hay hỏng toàn bộ thiết bị?
- **Có thể mất tối đa bao nhiêu dữ liệu?** Câu trả lời này quyết định tần suất snapshot, đồng bộ nhật ký và vị trí backup.
- **Phải phục hồi trong bao lâu?** Dung lượng nhật ký, số thế hệ backup và cách kiểm tra dữ liệu ảnh hưởng trực tiếp đến thời gian phục hồi.

Hai chỉ số thường dùng để diễn đạt yêu cầu là **RPO** (*Recovery Point Objective*), lượng dữ liệu tối đa có thể chấp nhận mất, và **RTO** (*Recovery Time Objective*), thời gian mục tiêu để khôi phục dịch vụ. RPO thấp thường đòi hỏi xác nhận ghi thường xuyên và có thể làm tăng chi phí I/O. RTO thấp thường đòi hỏi snapshot phù hợp, nhật ký có giới hạn và quy trình phục hồi đã được kiểm thử.

Ví dụ, một tệp cấu hình nhỏ có thể dùng JSON phiên bản hóa, ghi tệp tạm, đồng bộ, di chuyển nguyên tử và giữ một số backup đã xác minh. Một kho sự kiện cần ghi nối tiếp có thể dùng bản ghi có độ dài, số thứ tự, checksum, dấu commit và snapshot định kỳ. Một kho có nhiều tiến trình cập nhật cần thêm giao thức khóa hoặc cơ chế điều phối phù hợp.

Biểu diễn dữ liệu xác định cách nhận biết bản ghi hợp lệ; bố cục tệp xác định nơi tìm trạng thái đã xác nhận; thứ tự ghi và quy tắc phục hồi xác định cách quay lại trạng thái đó sau sự cố. Khi thiết kế ba phần này cùng nhau, `Path`, `Files`, `FileChannel`, khóa và backup mới tạo thành một cơ chế lưu trữ bền vững có thể giải thích, kiểm tra và phục hồi một cách có kiểm soát.
