# Xác định phạm vi giao dịch và khả năng thành công một phần

Một thao tác lưu dữ liệu thường được mô tả bằng một câu ngắn như “cập nhật hồ sơ người dùng”. Nhưng để hoàn tất thao tác đó, ứng dụng có thể phải ghi tệp hồ sơ, cập nhật chỉ mục, tăng số phiên bản, ghi nhật ký và tạo dấu mốc cho lần khôi phục tiếp theo. Nếu ứng dụng dừng sau khi chỉ ghi được một vài thành phần, dữ liệu có thể ở trạng thái mà từng tệp riêng lẻ đều đọc được nhưng toàn bộ hệ thống lại không nhất quán.

Vì vậy, khi thiết kế lưu trữ bằng tệp, cần xác định **phạm vi giao dịch**: tập hợp thay đổi nào phải được xem là một đơn vị logic. Cần biết trạng thái nào được phép xuất hiện sau thành công, sau lỗi thông thường và sau khi tiến trình hoặc máy bị dừng đột ngột. Đây là nền tảng để chọn cách ghi, khóa, ghi nhật ký, khôi phục và kiểm thử.

## 1. Giao dịch là một đơn vị thay đổi logic

Một giao dịch (transaction) là một đơn vị công việc có ranh giới bắt đầu và kết thúc rõ ràng. Ở góc độ ứng dụng, giao dịch thường phải bảo vệ một hoặc nhiều bất biến dữ liệu.

Ví dụ, một ứng dụng quản lý kho có hai tệp:

```text
data/
  products/
    product-42.json
  indexes/
    products.idx
```

Khi đổi mã phân loại của sản phẩm `42`, ứng dụng có thể phải cập nhật nội dung hồ sơ và chỉ mục để tìm kiếm. Bất biến là chỉ mục phải phản ánh cùng một phiên bản hồ sơ. Nếu hồ sơ đã đổi nhưng chỉ mục vẫn giữ dữ liệu cũ, thao tác chỉ hoàn thành một phần.

Phạm vi giao dịch phải bao gồm mọi thay đổi cần thiết để giữ bất biến đó. Nếu một nghiệp vụ thay đổi ba tệp và cả ba phải cùng có hiệu lực, coi mỗi lần ghi tệp là một giao dịch riêng sẽ tạo ra khe hở giữa các lần ghi. Ngược lại, không nên gộp các thay đổi không có quan hệ nhất quán vào một giao dịch lớn không cần thiết, vì phạm vi càng lớn thì việc khóa, phục hồi và kiểm thử càng phức tạp.

### Các thuộc tính cần xem xét

Khi nói một thao tác “thành công”, hãy làm rõ thành công ở mức nào:

- **Tính nguyên tử (atomicity):** người đọc quan sát toàn bộ thay đổi hoặc không quan sát thay đổi nào của giao dịch. Không để lộ trạng thái trung gian như hồ sơ mới đi với chỉ mục cũ.
- **Tính nhất quán (consistency):** sau khi giao dịch hoàn tất, các bất biến của dữ liệu vẫn đúng. Ví dụ, mọi mục trong chỉ mục đều trỏ tới hồ sơ tồn tại.
- **Cô lập (isolation):** các thao tác đồng thời không nhìn thấy hoặc ghi đè trạng thái trung gian theo cách làm hỏng kết quả. Mức cô lập phụ thuộc giao thức khóa và cách đọc.
- **Độ bền (durability):** khi ứng dụng đã xác nhận commit, dữ liệu vẫn còn sau các loại sự cố nằm trong mục tiêu bảo vệ đã định nghĩa.

Đây là các thuộc tính thường được nhắc đến cùng giao dịch cơ sở dữ liệu. Khi lưu bằng tệp, ứng dụng phải tự xây dựng nhiều phần của giao thức đó; một lời gọi `Files.write` không tự cung cấp đầy đủ các thuộc tính.

## 2. Thành công một phần xuất hiện như thế nào?

Một thao tác có thể thất bại sau khi đã tạo ra tác dụng phụ. Ví dụ, `Files.write` có thể mở tệp, cắt nội dung cũ rồi ghi được một phần dữ liệu trước khi gặp lỗi. Nếu chương trình ghi hồ sơ trước rồi ghi chỉ mục sau, lỗi ở lần ghi thứ hai khiến hai tệp không còn cùng phiên bản.

Các tình huống thường gặp:

| Điểm xảy ra lỗi | Trạng thái có thể còn lại | Rủi ro |
|---|---|---|
| Trong lúc ghi trực tiếp một tệp | Tệp đích bị cắt cụt hoặc chỉ chứa một phần nội dung mới | Không còn bản cũ hợp lệ để đọc |
| Sau khi ghi hồ sơ, trước khi ghi chỉ mục | Hồ sơ mới, chỉ mục cũ | Truy vấn trả kết quả sai hoặc không tìm thấy bản ghi |
| Sau khi ghi vài tệp trong một nhóm | Một số tệp mới, một số tệp cũ | Trạng thái hỗn hợp vi phạm bất biến |
| Sau khi ghi dữ liệu nhưng trước khi ghi dấu commit | Dữ liệu mới chưa được xác nhận | Lần khởi động sau không biết nên giữ hay loại bỏ dữ liệu |
| Sau khi xác nhận thành công nhưng trước khi dữ liệu bền vững | Ứng dụng đã báo thành công nhưng dữ liệu có thể mất sau sự cố nguồn điện | Mất cập nhật đã được xác nhận |
| Khi hai tiến trình cùng cập nhật | Ghi đè thay đổi hoặc kết hợp dữ liệu từ hai phiên bản | Mất cập nhật và hỏng chỉ mục |

Điểm quan trọng là **một ngoại lệ không đồng nghĩa với không có thay đổi nào xảy ra**. Sau một lỗi I/O, ứng dụng cần xác định những gì đã được ghi, những gì còn thiếu và có thể khôi phục an toàn bằng cách nào. Không nên chỉ bắt `IOException`, ghi log rồi tiếp tục như thể dữ liệu chưa thay đổi.

### Lỗi thông thường và sự cố đột ngột

Lỗi thông thường là tình huống tiến trình vẫn chạy và nhận được kết quả lỗi, chẳng hạn hết dung lượng hoặc không đủ quyền. Ứng dụng có thể thực hiện dọn dẹp hoặc bù trừ nếu biết trạng thái đã thay đổi đến đâu.

Sự cố đột ngột gồm tiến trình bị kill, JVM crash, hệ điều hành khởi động lại, mất điện hoặc thiết bị lưu trữ lỗi. Khi đó, khối `finally` có thể không chạy, bộ đệm có thể chưa được đẩy xuống thiết bị và một số thao tác metadata có thể chưa bền vững. Quy trình phục hồi phải dựa vào trạng thái còn lại trên đĩa, không dựa vào biến trong bộ nhớ của tiến trình cũ.

## 3. Chọn phạm vi giao dịch phù hợp

Trước khi chọn API, hãy xác định đơn vị dữ liệu và bất biến nghiệp vụ:

| Phạm vi | Ví dụ | Câu hỏi thiết kế |
|---|---|---|
| Một tệp | Ghi lại một tệp cấu hình | Người đọc có thể thấy tệp bị ghi dở không? |
| Nhiều tệp cùng một bản ghi logic | Hồ sơ và chỉ mục của hồ sơ | Làm sao công bố cả hai như một phiên bản nhất quán? |
| Nhiều bản ghi | Chuyển hàng giữa hai kho | Làm sao tránh chỉ trừ tồn kho ở kho nguồn mà chưa cộng kho đích? |
| Nhiều tiến trình | Hai worker cập nhật cùng dữ liệu | Ai được quyền commit và cách phát hiện xung đột là gì? |
| Nhiều volume hoặc backend | Ghi dữ liệu chính và bản sao sang ổ khác | Làm sao xử lý khi một nơi thành công còn nơi kia thất bại? |
| Dữ liệu chính và backup | Tạo snapshot để khôi phục | Snapshot có đại diện cho một thời điểm nhất quán không? |

Một giao dịch không nhất thiết phải bao gồm mọi bản sao lưu. Có thể coi việc ghi dữ liệu chính là giao dịch, còn backup là quy trình đồng bộ có độ trễ và có trạng thái riêng. Điều cần thiết là quy định rõ khi nào bản ghi được coi là đã commit, backup chậm bao lâu là chấp nhận được và cách phát hiện bản sao chưa hoàn tất.

Nếu nghiệp vụ cần cập nhật nhiều bản ghi cùng lúc, cần cân nhắc cơ sở dữ liệu. Hệ thống tệp phổ thông không cung cấp một API Java portable để commit nguyên tử một tập hợp nhiều tệp trên nhiều thư mục hoặc nhiều volume.

## 4. Giao dịch một tệp: ghi tệp tạm rồi thay thế

Với một tệp độc lập, mẫu phổ biến là:

1. Tuần tự hóa dữ liệu mới vào bộ nhớ hoặc luồng đầu ra.
2. Tạo tệp tạm trong cùng thư mục với tệp đích.
3. Ghi đầy đủ dữ liệu vào tệp tạm.
4. Gọi `FileChannel.force(true)` nếu yêu cầu độ bền cần đồng bộ nội dung và metadata của tệp.
5. Di chuyển tệp tạm thành tệp đích bằng `ATOMIC_MOVE` nếu provider hỗ trợ.
6. Xử lý tệp tạm còn sót lại khi giao dịch chưa hoàn tất.

```mermaid
flowchart TD
    A[Bắt đầu cập nhật] --> B[Tuần tự hóa dữ liệu mới]
    B --> C[Tạo tệp tạm cạnh tệp đích]
    C --> D[Ghi hết byte vào tệp tạm]
    D --> E[force nội dung và metadata tệp]
    E --> F{Atomic move được hỗ trợ?}
    F -- Có --> G[Di chuyển tệp tạm thành tệp đích]
    G --> H[Commit ở mức thay thế tệp]
    F -- Không --> I[Áp dụng chính sách lỗi hoặc dự phòng đã định nghĩa]
    D --> J{Gặp lỗi?}
    E --> J
    J -- Có --> K[Giữ tệp đích cũ, dọn tệp tạm nếu có thể]
```

Ví dụ Java:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceOneFile(Path target, byte[] bytes) throws IOException {
    Path destination = target.toAbsolutePath();
    Path parent = destination.getParent();
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(parent, ".write-", ".tmp");
    boolean committed = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        committed = true;
    } finally {
        if (!committed) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

Đây là ví dụ cho một tệp độc lập. `ATOMIC_MOVE` có thể không được hỗ trợ; Java có thể ném `AtomicMoveNotSupportedException`. Khi yêu cầu nguyên tử là bắt buộc, ứng dụng nên báo lỗi và giữ nguyên tệp cũ thay vì tự chuyển sang copy rồi delete mà vẫn tuyên bố thành công. Khi đích đã tồn tại, hành vi thay thế cùng `ATOMIC_MOVE` có thể phụ thuộc provider; cần kiểm thử trên hệ thống tệp thực tế.

`force(true)` yêu cầu hệ điều hành đồng bộ nội dung và metadata của tệp qua kênh. Nó không tự đảm bảo metadata của thư mục chứa tệp đã bền vững trên mọi nền tảng. Java không cung cấp một cách portable duy nhất để đồng bộ thư mục trên tất cả hệ điều hành và provider. Vì vậy, mức bảo đảm sau mất điện phải được xác định theo nền tảng triển khai, không suy ra chỉ từ việc gọi `force(true)`.

Mẫu trên cũng cần phối hợp khóa nếu có nhiều writer. Nếu hai tiến trình cùng tạo tệp tạm rồi lần lượt thay thế đích, cả hai lần move có thể thành công nhưng cập nhật của tiến trình sau có thể ghi đè kết quả tiến trình trước. Atomic replace giải quyết việc công bố một tệp hoàn chỉnh, không tự giải quyết xung đột nghiệp vụ.

## 5. Giao dịch nhiều tệp: vì sao khó hơn?

Giả sử một giao dịch cần cập nhật hai tệp `account-A.json` và `account-B.json` để chuyển số dư. Ghi tệp A trước rồi tệp B sau tạo ra khoảng thời gian mà số dư đã bị trừ ở A nhưng chưa được cộng ở B. Nếu ứng dụng dừng trong khoảng đó, dữ liệu còn lại vi phạm bất biến tổng số dư.

Đổi từng tệp bằng `ATOMIC_MOVE` chỉ làm cho mỗi lần thay thế riêng lẻ có tính nguyên tử. Hai lần thay thế không tự trở thành một giao dịch nguyên tử chung. Một người đọc có thể quan sát trạng thái sau lần move thứ nhất và trước lần move thứ hai.

Các chiến lược phổ biến để xử lý bài toán nhiều tệp:

### Một tệp chứa toàn bộ đơn vị giao dịch

Nếu dữ liệu đủ nhỏ và cách truy cập phù hợp, có thể lưu các bản ghi liên quan trong cùng một snapshot hoặc container file. Khi đó, một lần thay thế tệp có thể công bố cả nhóm dữ liệu như một phiên bản. Cách này đơn giản hóa commit nhưng có thể làm tăng chi phí ghi, đọc và tranh chấp khi dữ liệu lớn.

### Thư mục thế hệ và manifest công bố phiên bản

Một cách khác là ghi toàn bộ dữ liệu mới vào một thư mục thế hệ riêng, ví dụ `generation-00042/`. Sau khi mọi tệp trong thế hệ mới đã ghi và kiểm tra xong, ứng dụng cập nhật một tệp manifest nhỏ để trỏ sang thế hệ mới. Người đọc đọc manifest một lần rồi chỉ đọc các tệp trong thế hệ được chỉ định.

```text
store/
  CURRENT                  # chứa generation-00041
  generation-00041/
    account-A.json
    account-B.json
    index.json
  generation-00042/
    account-A.json
    account-B.json
    index.json
```

Trình tự commit:

1. Tạo thư mục thế hệ mới với tên duy nhất.
2. Ghi mọi tệp dữ liệu và chỉ mục vào thư mục đó.
3. Đồng bộ các tệp theo yêu cầu độ bền; xác minh checksum, số lượng và các bất biến.
4. Ghi một manifest tạm chỉ ra thế hệ mới.
5. Đồng bộ tệp manifest tạm rồi thay thế `CURRENT` bằng thao tác nguyên tử nếu được hỗ trợ.
6. Chỉ sau khi `CURRENT` được công bố mới coi thế hệ mới là phiên bản hiện hành.

Nếu tiến trình dừng trước bước 5, `CURRENT` vẫn trỏ tới thế hệ cũ; thế hệ mới chỉ là dữ liệu chưa được công bố và có thể được dọn sau khi kiểm tra. Nếu dừng sau bước 5, người đọc mới sẽ chọn thế hệ mới. Các thế hệ cũ cần được giữ lại đủ lâu để người đọc đang sử dụng manifest cũ hoàn tất; không xóa ngay khi vừa đổi `CURRENT` nếu reader có thể vẫn đang mở tệp trong thế hệ cũ.

Mẫu này giúp công bố một nhóm tệp thông qua một điểm chuyển đổi nhỏ. Nó vẫn cần khóa writer, quy tắc dọn thế hệ cũ, kiểm tra dữ liệu và chiến lược phục hồi. Độ bền của thao tác đổi `CURRENT` sau mất điện còn phụ thuộc việc đồng bộ metadata thư mục trên nền tảng cụ thể.

### Nhật ký ghi trước (write-ahead log)

Một hệ thống có thể ghi mô tả giao dịch vào nhật ký trước khi áp dụng thay đổi dữ liệu. Bản ghi nhật ký thường có mã giao dịch, loại thao tác, dữ liệu cần thay đổi, độ dài và checksum. Sau khi bản ghi được ghi đầy đủ và đồng bộ theo chính sách, ứng dụng áp dụng thay đổi vào các tệp dữ liệu rồi ghi dấu commit.

Khi khởi động lại, chương trình đọc nhật ký để xác định giao dịch nào đã commit, giao dịch nào còn dang dở và cần redo hoặc undo. Nhật ký cần có định dạng có thể phát hiện bản ghi cuối bị cắt cụt. Một cách là dùng độ dài bản ghi, số thứ tự và checksum; phần đuôi không hoàn chỉnh có thể được bỏ qua hoặc cắt bỏ theo quy tắc đã định nghĩa.

Write-ahead log có thể hỗ trợ phục hồi nhiều tệp, nhưng giao thức phải quy định chính xác thứ tự ghi log, đồng bộ, áp dụng thay đổi và ghi commit. Nếu thứ tự này sai, nhật ký có thể tuyên bố giao dịch đã commit trong khi dữ liệu cần thiết chưa bền vững. Đây là một cơ chế phức tạp cần kiểm thử crash ở từng ranh giới.

### Giao dịch bù trừ (compensation)

Trong một số nghiệp vụ, không thể làm cho nhiều hệ thống cùng commit nguyên tử. Khi đó, ứng dụng có thể dùng các bước bù trừ: nếu bước sau thất bại, chạy một thao tác khác để đưa nghiệp vụ về trạng thái chấp nhận được. Ví dụ, nếu đã giữ chỗ hàng nhưng thanh toán thất bại, hệ thống phát lệnh giải phóng giữ chỗ.

Bù trừ không giống rollback nguyên tử. Trong khoảng thời gian giữa hành động ban đầu và hành động bù trừ, trạng thái trung gian có thể đã được quan sát. Bản thân thao tác bù trừ cũng có thể thất bại, nên cần ghi trạng thái tiến trình, retry có kiểm soát và đảm bảo mỗi bước có thể thực hiện lặp an toàn.

## 6. Giao thức commit và phục hồi cần được mô tả rõ

Một giao thức lưu trữ nhiều tệp nên định nghĩa các trạng thái có thể quan sát. Ví dụ:

| Trạng thái | Ý nghĩa | Hành động khi khởi động lại |
|---|---|---|
| `PREPARING` | Đang tạo dữ liệu mới, chưa công bố | Kiểm tra và dọn dữ liệu tạm hoặc thế hệ chưa hoàn tất |
| `PREPARED` | Dữ liệu mới đã ghi và xác minh, chưa commit | Có thể tiếp tục commit hoặc hủy theo chính sách |
| `COMMITTED` | Điểm commit đã được ghi nhận | Chọn phiên bản mới làm hiện hành |
| `ABORTED` | Giao dịch bị hủy | Giữ nguyên phiên bản trước, dọn dữ liệu không còn cần thiết |

Tên trạng thái có thể khác nhau, nhưng ý nghĩa phải nhất quán giữa mã ghi và mã phục hồi. Tránh suy luận commit chỉ từ sự tồn tại của một tệp dữ liệu; tệp có thể được tạo ra trước khi giao dịch hoàn tất.

### Một quy trình khởi động phục hồi

1. Lấy khóa độc quyền dành cho quá trình phục hồi hoặc bảo đảm không có writer nào chạy đồng thời.
2. Đọc manifest hoặc nhật ký bằng parser có kiểm tra phiên bản, độ dài và checksum.
3. Xác định giao dịch cuối cùng đã commit theo giao thức.
4. Kiểm tra mọi tệp mà phiên bản đã commit tham chiếu tới.
5. Nếu phát hiện giao dịch dang dở, redo, undo, tiếp tục commit hoặc hủy theo chính sách đã thiết kế.
6. Ghi lại trạng thái phục hồi và giải phóng khóa.

Không nên tự động chọn tệp có thời gian sửa đổi mới nhất làm dữ liệu đúng. Timestamp có thể bị thay đổi, đồng hồ hệ thống có thể lệch và một tệp mới hơn có thể thuộc giao dịch chưa commit. Cần dùng sequence number, generation ID hoặc trạng thái commit do ứng dụng quản lý.

## 7. Khóa và cập nhật đồng thời

Phạm vi giao dịch cũng xác định phạm vi khóa. Nếu một giao dịch cập nhật hồ sơ và chỉ mục, khóa phải bảo vệ cả hai thay đổi hoặc một cơ chế khác phải bảo đảm reader không thấy trạng thái hỗn hợp.

Java cung cấp `FileLock` qua `FileChannel` để yêu cầu khóa vùng tệp. Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runAsSingleWriter(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        // Thực hiện giao dịch lưu trữ trong vùng được bảo vệ.
        // Các writer khác phải tuân thủ cùng giao thức khóa.
    }
}
```

Một số giới hạn cần nhớ:

- Khóa tệp có ngữ nghĩa phụ thuộc hệ điều hành và provider. Trên một số nền tảng, khóa mang tính advisory: tiến trình khác vẫn có thể ghi nếu không tuân thủ giao thức.
- Khóa có thể hoạt động khác nhau trên NFS, SMB hoặc hệ thống tệp phân tán. Không suy ra bảo đảm liên tiến trình chỉ từ việc đoạn mã chạy thành công trên máy phát triển.
- Trong cùng JVM, yêu cầu khóa chồng lấn có thể gây `OverlappingFileLockException`; khóa tệp không thay thế hoàn toàn đồng bộ hóa giữa các luồng Java.
- Khóa không tạo ra rollback và không tự làm dữ liệu bền vững. Nó chỉ là một phần của giao thức phối hợp.
- Cần định nghĩa thứ tự lấy nhiều khóa để tránh deadlock và quy tắc xử lý tiến trình chết khi đang giữ khóa.

Nếu nhiều tiến trình có thể ghi cùng dữ liệu, hãy kiểm thử bằng nhiều JVM độc lập trên đúng loại file store triển khai. Kiểm thử nhiều thread trong một JVM không đủ để chứng minh khóa liên tiến trình hoạt động đúng.

## 8. Retry, idempotency và kết quả không chắc chắn

Một tình huống khó là ứng dụng gửi lệnh ghi, chờ phản hồi nhưng bị dừng trước khi biết thao tác đã commit hay chưa. Sau khi khởi động lại, ứng dụng không biết nên thực hiện lại hay bỏ qua. Nếu thực hiện lại một thao tác không an toàn, dữ liệu có thể bị áp dụng hai lần.

**Idempotency** là thuộc tính mà việc thực hiện cùng một yêu cầu nhiều lần tạo ra cùng kết quả logic như thực hiện một lần. Có thể hỗ trợ idempotency bằng:

- Mã giao dịch duy nhất (`transactionId`) được ghi trong journal hoặc manifest.
- Sequence number tăng đơn điệu để phát hiện yêu cầu cũ hoặc trùng lặp.
- Lưu kết quả đã commit theo mã yêu cầu để lần retry trả về kết quả trước đó.
- Thiết kế thao tác theo kiểu đặt giá trị đích thay vì cộng/trừ lặp lại khi phù hợp.
- Đánh dấu từng bước của workflow để có thể tiếp tục hoặc bù trừ sau khởi động lại.

Không nên hứa hẹn “exactly once” chỉ vì đã dùng khóa tệp hoặc ghi một cờ `done`. Ứng dụng cần xác định điểm commit và cách xử lý trường hợp phản hồi bị mất sau commit. Thực tế thường dùng retry có kiểm soát kết hợp idempotency để đạt hiệu quả tương đương một lần trong phạm vi nghiệp vụ.

## 9. Backup và snapshot phải nhất quán với giao dịch

Sao chép lần lượt nhiều tệp trong khi writer vẫn đang cập nhật có thể tạo ra một backup gồm một số tệp từ phiên bản cũ và một số tệp từ phiên bản mới. Từng tệp có thể hợp lệ, nhưng cả bộ backup không đại diện cho một trạng thái nhất quán.

Các cách giảm rủi ro:

- Tạm dừng writer hoặc lấy khóa phù hợp trong lúc tạo snapshot.
- Dùng mô hình thư mục thế hệ bất biến: sau khi thế hệ được công bố, không sửa các tệp trong đó; backup một generation hoàn chỉnh.
- Dùng snapshot của volume hoặc hệ thống lưu trữ nếu nền tảng hỗ trợ và đã xác minh ngữ nghĩa nhất quán.
- Ghi manifest cho backup, gồm generation ID, danh sách tệp, kích thước và checksum để xác minh sau khi sao chép.
- Kiểm thử phục hồi trên một thư mục hoặc môi trường độc lập, không chỉ kiểm tra rằng tệp backup tồn tại.

Backup là một phần của kế hoạch khôi phục, không phải thay thế cho commit. Một bản backup nhất quán nhưng quá cũ vẫn có thể làm mất các giao dịch mới hơn; cần xác định mục tiêu điểm khôi phục (RPO) và thời gian khôi phục (RTO) phù hợp.

## 10. Khi nào nên dùng cơ sở dữ liệu?

Tự xây dựng giao dịch trên tệp có thể phù hợp với cấu hình, snapshot, dữ liệu cục bộ nhỏ hoặc một writer có giao thức đơn giản. Khi yêu cầu gồm nhiều bản ghi, nhiều writer, truy vấn phức tạp, ràng buộc và giao dịch đồng thời, chi phí tự xây dựng journal, recovery, locking, indexing và backup có thể vượt quá lợi ích.

| Yêu cầu | Lưu trữ tệp tự quản lý | Cơ sở dữ liệu giao dịch |
|---|---|---|
| Thay thế một tệp cấu hình | Thường phù hợp với temp + atomic move | Có thể quá mức cần thiết |
| Công bố một snapshot bất biến | Phù hợp với generation + manifest | Có thể lưu snapshot dưới dạng bản ghi hoặc blob |
| Cập nhật nhiều bản ghi cùng lúc | Cần journal hoặc giao thức commit tự xây dựng | Có transaction và recovery tích hợp |
| Nhiều writer đồng thời | Cần khóa và xử lý xung đột phức tạp | Có cơ chế khóa, MVCC hoặc điều phối tương ứng |
| Truy vấn và chỉ mục đa dạng | Phải tự xây dựng, đồng bộ và kiểm tra | Có chỉ mục và ngôn ngữ truy vấn |
| Khôi phục sau crash | Phải tự thiết kế journal và kiểm thử | Thường có log và quy trình phục hồi được triển khai sẵn |

Lựa chọn phải dựa trên yêu cầu thực tế và chi phí vận hành. Một cơ sở dữ liệu vẫn cần backup, giám sát và kiểm thử khôi phục; lợi ích là các cơ chế giao dịch và truy vấn cốt lõi đã được cung cấp bởi hệ quản trị.

## 11. Kiểm thử thành công một phần

Một bài kiểm thử chỉ ghi rồi đọc lại thành công không đủ để chứng minh giao dịch có khả năng phục hồi. Cần kiểm thử tại các điểm mà tiến trình có thể dừng:

1. Sau khi tạo tệp tạm nhưng trước khi ghi byte.
2. Sau khi ghi một phần dữ liệu.
3. Sau khi ghi hết byte nhưng trước `force`.
4. Sau `force` nhưng trước thao tác công bố hoặc rename.
5. Sau khi thay thế một tệp nhưng trước khi cập nhật tệp liên quan.
6. Sau khi ghi commit nhưng trước khi trả kết quả cho caller.
7. Trong lúc hai writer cùng cập nhật và trong lúc reader đọc snapshot.
8. Khi hết dung lượng, mất quyền, volume read-only hoặc file store mạng mất kết nối.

Với mỗi điểm dừng, xác định trạng thái mong đợi sau khởi động lại:

| Tình huống | Kết quả phục hồi mong đợi |
|---|---|
| Tệp tạm chưa hoàn tất | Tệp đích cũ vẫn hợp lệ; tệp tạm được nhận diện và dọn theo chính sách |
| Dữ liệu mới hoàn tất nhưng chưa công bố | Reader vẫn dùng phiên bản đã commit trước đó |
| Đã công bố generation mới | Reader dùng generation mới đầy đủ |
| Nhật ký có bản ghi cuối bị cắt cụt | Parser nhận ra bản ghi không hoàn chỉnh và xử lý theo quy tắc |
| Writer chết khi giữ khóa | Writer khác có thể tiếp tục sau khi hệ điều hành giải phóng khóa; recovery kiểm tra trạng thái trước khi ghi |
| Caller không nhận được phản hồi sau commit | Retry với cùng transaction ID không áp dụng nghiệp vụ lần thứ hai |

Có thể tiêm lỗi bằng cách chạy tiến trình con và dừng nó tại các hook kiểm thử được đặt giữa các bước. Với kiểm thử mất điện hoặc độ bền phần cứng, việc kill tiến trình chỉ mô phỏng được một phần; cần môi trường thử nghiệm phù hợp để đánh giá tầng hệ điều hành và thiết bị.

## 12. Checklist thiết kế giao dịch

Trước khi triển khai, hãy ghi lại câu trả lời cho các câu hỏi sau:

- Giao dịch bảo vệ bất biến nghiệp vụ nào?
- Tập hợp tệp hoặc bản ghi nào thuộc cùng một giao dịch?
- Điểm commit chính xác là thao tác nào và khi nào caller được báo thành công?
- Sau mỗi điểm có thể phát sinh lỗi, trạng thái nào còn lại trên đĩa?
- Dữ liệu cũ được giữ lại đến khi nào và ai được phép dọn nó?
- Có nhiều reader hoặc writer không? Phạm vi và giao thức khóa ra sao?
- Làm thế nào nhận diện giao dịch đã commit khi phản hồi bị mất?
- Recovery dùng manifest, journal, generation ID hay quy tắc nào?
- Dữ liệu nào cần `force`, và giới hạn đồng bộ thư mục trên nền tảng đích là gì?
- Backup có nhất quán không và đã diễn tập restore chưa?
- Đã kiểm thử dừng tiến trình tại từng ranh giới ghi và commit chưa?

## Kết luận

Phạm vi giao dịch được xác định bởi những thay đổi phải cùng bảo vệ một bất biến dữ liệu. Một tệp có thể được công bố bằng tệp tạm và atomic move; nhiều tệp cần một giao thức ở cấp ứng dụng như generation + manifest, write-ahead log hoặc bù trừ. Trong mọi trường hợp, phải xác định điểm commit, trạng thái sau thành công một phần, cách khóa, retry, phục hồi và backup. Khi yêu cầu giao dịch vượt quá khả năng của một giao thức tệp đơn giản, nên dùng hệ quản trị cơ sở dữ liệu để có cơ chế commit và recovery phù hợp.
