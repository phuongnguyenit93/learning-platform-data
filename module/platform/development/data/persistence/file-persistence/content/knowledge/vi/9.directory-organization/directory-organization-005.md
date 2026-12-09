# Thiết kế tệp kê khai (manifest) cho một thế hệ dữ liệu

Khi ứng dụng lưu nhiều bản ghi thành nhiều tệp, chỉ biết thư mục nào đang chứa dữ liệu là chưa đủ. Sau một lần cập nhật hoặc backup, ứng dụng cần biết chính xác một tập tệp nào thuộc cùng trạng thái dữ liệu, mỗi tệp có kích thước bao nhiêu, được tạo theo schema nào và có còn nguyên vẹn hay không. **Tệp kê khai (manifest)** giải quyết việc đó bằng cách mô tả nội dung của một thế hệ dữ liệu.

Trong bài học này, một **thế hệ dữ liệu (generation)** là một tập dữ liệu được tạo và công bố như một đơn vị. Manifest ghi lại định danh generation, phiên bản định dạng, thời điểm tạo và danh sách các tệp thành viên cùng metadata kiểm tra. Ứng dụng dùng manifest để xác minh dữ liệu, chọn generation đang hoạt động, khôi phục hoặc dọn dẹp các generation cũ.

Thiết kế manifest là một phần của kiến trúc lưu trữ bền vững bằng tệp trong Java. Nó phải phối hợp với Path, Files, định dạng bản ghi, ghi nguyên tử, đồng bộ dữ liệu, khóa giữa các tiến trình, kiểm soát toàn vẹn và backup. Một manifest được ghi dở hoặc trỏ đến những tệp không tồn tại có thể khiến cả generation không thể sử dụng.

Sau bài học, người học có thể:

- Giải thích vai trò của manifest và generation trong một kho dữ liệu dạng tệp.
- Thiết kế cấu trúc thư mục và schema manifest có version.
- Mô tả các tệp bằng đường dẫn tương đối, kích thước và checksum.
- Tạo và công bố generation theo trình tự có thể phục hồi sau sự cố.
- Đọc, xác minh manifest và kiểm tra tính toàn vẹn của các tệp thành viên.
- Xử lý generation chưa hoàn tất, generation cũ và lỗi đường dẫn không an toàn.
- Thiết kế chính sách retention và backup mà không xóa nhầm dữ liệu còn được sử dụng.

## 1. Manifest và generation giải quyết vấn đề gì?

Giả sử ứng dụng lưu mỗi bản ghi khách hàng trong một tệp JSON. Sau nhiều lần cập nhật, thư mục có thể chứa hàng nghìn tệp. Một tác vụ backup cần biết chính xác tệp nào thuộc cùng một lần chụp dữ liệu. Nếu ứng dụng chỉ duyệt thư mục tại thời điểm backup, một tiến trình khác có thể đang thêm, xóa hoặc thay thế tệp trong lúc duyệt. Kết quả có thể là một tập hợp trộn giữa trạng thái trước và sau cập nhật.

Manifest cung cấp một danh mục có chủ đích:

- Generation có một ID riêng.
- Manifest liệt kê các tệp thuộc generation đó.
- Mỗi mục có đường dẫn tương đối và metadata để xác minh.
- Manifest có phiên bản định dạng riêng để bộ đọc biết cách diễn giải.
- Một con trỏ điều khiển như CURRENT xác định generation đã được công bố.

Ví dụ, thay vì coi toàn bộ thư mục records là trạng thái hiện tại, ứng dụng tạo các generation bất biến:

    file-store/
      CURRENT
      LOCK
      staging/
      generations/
        gen-000041/
          manifest.json
          records/
            customer-001.json
            customer-002.json
        gen-000042/
          manifest.json
          records/
            customer-001.json
            customer-002.json
            customer-003.json

CURRENT trỏ đến generation đang hoạt động. Mỗi generation đã công bố không bị sửa tại chỗ; lần cập nhật tiếp theo tạo generation mới. Reader đang dùng generation cũ có thể tiếp tục đọc các tệp của nó trong khi writer chuẩn bị generation mới.

### 1.1. Generation là một đơn vị logic

Một generation không nhất thiết tương ứng với một thư mục duy nhất trong mọi thiết kế, nhưng cần có ranh giới logic rõ ràng. Trong ví dụ của bài, một generation là một thư mục chứa manifest và tất cả tệp dữ liệu mà manifest mô tả.

Generation mẫu được xem là **full snapshot**: manifest liệt kê toàn bộ tệp cần có để đọc generation đó độc lập. Với loại này, parentGenerationId nếu có chỉ ghi nguồn hoặc quan hệ truy vết, không có nghĩa reader phải lấy thêm payload từ generation cha. Nếu chọn mô hình incremental/delta, manifest phải mô tả rõ generation cha, các thay đổi và tombstone biểu thị tệp đã xóa; bộ đọc phải hợp nhất chuỗi generation theo quy tắc cố định. Không trộn full snapshot và delta trong cùng định dạng mà không có trường kind hoặc version phân biệt.

### 1.2. Manifest không phải dữ liệu bản ghi

Manifest mô tả generation; các tệp thành viên chứa dữ liệu nghiệp vụ. Không nên đưa toàn bộ nội dung bản ghi vào manifest nếu mục tiêu là quản lý một kho nhiều tệp. Manifest nên đủ nhỏ để đọc nhanh, kiểm tra và lưu cùng generation.

Manifest cũng không tự bảo đảm dữ liệu bền vững. Nó chỉ có ích khi các tệp được ghi đầy đủ, đồng bộ theo yêu cầu, được xác minh và được công bố theo một trình tự an toàn.

## 2. Trách nhiệm của manifest

Một manifest được thiết kế tốt nên hỗ trợ các công việc sau:

| Trách nhiệm | Thông tin cần có | Mục đích |
| --- | --- | --- |
| Nhận diện generation | Generation ID, loại generation | Xác định tập dữ liệu |
| Tương thích | Manifest format version, data schema version | Chọn bộ đọc phù hợp |
| Kiểm kê | Danh sách đường dẫn, số tệp, tổng byte | Biết generation chứa gì |
| Kiểm tra toàn vẹn | Kích thước và checksum mỗi tệp | Phát hiện thiếu hoặc hỏng dữ liệu |
| Truy vết | Thời điểm tạo, generation cha nếu có | Điều tra và phục hồi |
| Công bố | Con trỏ CURRENT hoặc commit record | Chọn generation đã hoàn tất |
| Bảo trì | Metadata retention hoặc nguồn tạo | Lập kế hoạch backup và dọn dẹp |

Không phải trường nào cũng bắt buộc trong mọi hệ thống. Hãy chọn trường dựa trên cách vận hành và phục hồi thực tế. Các trường cốt lõi như ID, version, danh sách tệp, kích thước và checksum thường có giá trị cao.

## 3. Tổ chức thư mục theo generation

Một cấu trúc tham khảo:

    file-store/
      CURRENT
      LOCK
      staging/
        gen-000043.tmp/
      generations/
        gen-000041/
          manifest.json
          records/
            customer-001.json
        gen-000042/
          manifest.json
          records/
            customer-001.json
            customer-002.json
      backups/

Ý nghĩa:

- CURRENT là con trỏ nhỏ đến generation đang được công bố.
- LOCK là file dùng để phối hợp các writer hoặc reader theo chính sách khóa.
- staging chứa generation đang được xây dựng, chưa được xem là dữ liệu hiện hành.
- generations chứa các generation đã hoàn tất bước xây dựng.
- backups chứa bản sao được quản lý theo chính sách backup; không nhất thiết nằm trên cùng thiết bị với kho chính.

Mỗi generation có thư mục riêng:

    generations/
      gen-000042/
        manifest.json
        records/
        indexes/

manifest.json mô tả các tệp dữ liệu và chỉ mục thuộc generation đó. Manifest không nên tự liệt kê chính nó như một payload entry, vì điều đó tạo ra vấn đề tự tham chiếu khi tính checksum của manifest. Nếu cần xác minh manifest, con trỏ CURRENT có thể lưu checksum của chính file manifest.

### 3.1. Đặt tên generation

Generation ID phải duy nhất và không được tái sử dụng. Có thể dùng UUID, số thứ tự tăng đơn điệu hoặc mã kết hợp thời gian với entropy ngẫu nhiên. Không nên chỉ dùng timestamp đến giây vì hai lần tạo có thể trùng thời điểm.

ID nên là một thành phần tên an toàn, có độ dài giới hạn và không chứa dấu phân cách đường dẫn. Ví dụ:

- gen-000042
- gen-20261209-7f3a9c
- UUID dạng 8f6c...

Không lấy trực tiếp một chuỗi tùy ý từ bên ngoài làm tên thư mục generation. Hãy xác thực theo một tập ký tự được quy định.

### 3.2. Đường dẫn trong manifest là đường dẫn tương đối

Manifest nên ghi đường dẫn tương đối với thư mục gốc của generation, ví dụ:

    records/customer-001.json

Không ghi đường dẫn tuyệt đối của máy tạo generation như D:\... hoặc /var/lib/.... Đường dẫn tuyệt đối làm manifest phụ thuộc máy và gây khó khăn khi di chuyển kho dữ liệu hoặc khôi phục backup sang môi trường khác.

Quy ước đường dẫn tương đối nên thống nhất:

- Dùng dấu / trong chuỗi manifest để có dạng biểu diễn portable.
- Không cho phép đường dẫn tuyệt đối.
- Không cho phép thành phần gồm hai dấu chấm liên tiếp.
- Không cho phép đường dẫn rỗng hoặc chỉ gồm dấu phân cách.
- Chuẩn hóa dấu phân cách và phát hiện đường dẫn trùng.
- Quy định rõ có cho phép symbolic link hay không; với kho dữ liệu thông thường, nên từ chối chúng.

Khi đọc, chuyển đường dẫn tương đối thành Path theo hệ thống hiện tại và xác minh nó vẫn nằm trong thư mục gốc của generation.

## 4. Thiết kế schema manifest

Một schema manifest nên có hai lớp version riêng:

- manifestFormatVersion: phiên bản cấu trúc của chính manifest.
- dataSchemaVersion: phiên bản định dạng nội dung của các tệp dữ liệu.

Hai version này phục vụ hai mục đích khác nhau. Có thể thay đổi cách biểu diễn manifest mà không thay đổi nội dung bản ghi; ngược lại, schema bản ghi có thể được nâng cấp trong khi cấu trúc manifest giữ nguyên.

### 4.1. Ví dụ manifest JSON

    {
      "manifestFormat": "file-store-generation",
      "manifestFormatVersion": 1,
      "generationId": "gen-000042",
      "kind": "FULL",
      "createdAt": "2026-12-09T03:00:00Z",
      "dataSchemaVersion": 3,
      "parentGenerationId": "gen-000041",
      "fileCount": 2,
      "totalBytes": 1842,
      "files": [
        {
          "path": "records/customer-001.json",
          "sizeBytes": 912,
          "sha256": "..."
        },
        {
          "path": "records/customer-002.json",
          "sizeBytes": 930,
          "sha256": "..."
        }
      ]
    }

Giá trị sha256 trong ví dụ được rút gọn để dễ đọc; manifest thực tế phải lưu đủ 64 ký tự hex của SHA-256. Các đường dẫn nên được sắp xếp theo thứ tự từ điển trước khi serialize để kết quả ổn định và dễ so sánh.

### 4.2. Ý nghĩa các trường

| Trường | Kiểu | Ý nghĩa |
| --- | --- | --- |
| manifestFormat | String | Nhận diện loại tài liệu |
| manifestFormatVersion | Integer | Phiên bản cấu trúc manifest |
| generationId | String | ID duy nhất của generation |
| kind | Enum/String | FULL hoặc loại generation khác đã định nghĩa |
| createdAt | Timestamp UTC | Thời điểm tạo manifest |
| dataSchemaVersion | Integer | Phiên bản schema của dữ liệu thành viên |
| parentGenerationId | String/null | Generation nguồn hoặc generation cha nếu có |
| fileCount | Integer | Số entry dữ liệu |
| totalBytes | Integer | Tổng kích thước các entry |
| files | Array | Danh sách tệp thành viên |

Mỗi phần tử trong files tối thiểu nên có:

- path: đường dẫn tương đối trong generation.
- sizeBytes: kích thước chính xác của tệp.
- sha256: checksum nội dung tệp.

Có thể bổ sung mediaType, recordCount, contentVersion hoặc vai trò tệp nếu tác vụ vận hành cần chúng. Tránh đưa dữ liệu có thể suy ra dễ dàng vào manifest nếu nó làm tăng chi phí bảo trì mà không hỗ trợ quyết định nào.

### 4.3. fileCount và totalBytes

fileCount phải bằng số entry trong files. totalBytes phải bằng tổng sizeBytes của các entry. Bên đọc cần tự tính lại và so sánh thay vì tin các giá trị tổng hợp.

Khi cộng kích thước, dùng phép toán có kiểm tra tràn:

    totalBytes = Math.addExact(totalBytes, entry.sizeBytes());

Nếu tổng vượt phạm vi long, manifest phải bị từ chối. Không để phép cộng tràn âm rồi tiếp tục xác minh.

### 4.4. Không dùng checksum của manifest bên trong chính manifest

Nếu manifest chứa checksum của toàn bộ byte của chính nó, giá trị checksum lại làm thay đổi nội dung cần băm. Thiết kế đó tạo ra vòng lặp tự tham chiếu.

Một cách đơn giản là:

1. Serialize manifest thành byte theo một quy tắc ổn định.
2. Tính SHA-256 trên chính byte đó.
3. Ghi checksum vào con trỏ CURRENT cùng generation ID.

Như vậy, con trỏ xác minh được manifest mà không cần manifest tự chứa checksum của mình.

## 5. Chọn định dạng và quy tắc serialize

JSON dễ kiểm tra bằng mắt và thuận tiện cho công cụ vận hành. Tuy nhiên, Java SE không cung cấp API JSON chuẩn tích hợp. Ứng dụng cần chọn thư viện JSON đã được quản lý trong dự án hoặc một định dạng khác có đặc tả rõ.

Nếu dùng JSON:

- Ghi UTF-8.
- Không tạo duplicate key.
- Giữ thứ tự entry ổn định.
- Dùng định dạng timestamp thống nhất, thường là ISO-8601 UTC.
- Giới hạn kích thước manifest và số entry khi đọc.
- Quy định cách xử lý trường chưa biết và version chưa hỗ trợ.

Nếu checksum manifest được lưu trong CURRENT, hãy tính checksum trên đúng byte đã ghi. Không parse rồi serialize lại để tính checksum, vì khoảng trắng, thứ tự trường hoặc cách escape có thể thay đổi.

Với manifest cần ký hoặc so sánh byte giữa nhiều hệ thống, cần một quy tắc canonical serialization cụ thể. Việc chỉ sắp xếp danh sách files chưa đủ nếu serializer có thể thay đổi thứ tự field, cách biểu diễn số hoặc escape chuỗi.

### 5.1. Mô hình dữ liệu Java

Có thể mô hình hóa manifest bằng record:

    public record FileEntry(
        String path,
        long sizeBytes,
        String sha256
    ) {}

    public record GenerationManifest(
        String manifestFormat,
        int manifestFormatVersion,
        String generationId,
        String kind,
        Instant createdAt,
        int dataSchemaVersion,
        String parentGenerationId,
        long fileCount,
        long totalBytes,
        List<FileEntry> files
    ) {}

Đây là mô hình dữ liệu Java, chưa phải bộ serialize. Khi dùng Jackson hoặc thư viện tương tự, cần cấu hình và kiểm thử cách thư viện ánh xạ Instant, record và các trường không biết. Không nên giả định Java tự đọc/ghi JSON chỉ nhờ khai báo record.

## 6. Tạo manifest từ một generation

Một generation nên được tạo từ một tập dữ liệu đã xác định. Không nên duyệt thư mục dữ liệu đang bị sửa liên tục rồi coi kết quả là snapshot nhất quán. Hãy tạo generation trong staging riêng, nơi writer kiểm soát toàn bộ tệp trước khi công bố.

Quy trình tổng quát:

1. Tạo generation ID mới và thư mục staging riêng.
2. Ghi các tệp dữ liệu vào staging theo cấu trúc đã định.
3. Đóng và đồng bộ từng tệp theo yêu cầu độ bền.
4. Tính kích thước và SHA-256 từ nội dung cuối cùng của mỗi tệp.
5. Sắp xếp danh sách entry theo đường dẫn chuẩn.
6. Tính fileCount và totalBytes.
7. Serialize manifest và ghi vào staging.
8. Đồng bộ manifest, đọc kiểm tra lại generation.
9. Công bố thư mục generation và cập nhật con trỏ hiện hành.

### 6.1. Tạo thư mục staging

Thư mục staging nên nằm trên cùng hệ thống tệp với thư mục generation đích nếu cần đổi tên nguyên tử. Tên staging cần duy nhất để hai writer không ghi đè nhau.

    Path storeRoot = configuredRoot.toAbsolutePath().normalize();
    Path stagingRoot = storeRoot.resolve("staging");
    Path generationsRoot = storeRoot.resolve("generations");

    Files.createDirectories(stagingRoot);
    Files.createDirectories(generationsRoot);

    String generationId = "gen-" + UUID.randomUUID();
    Path stagingGeneration = stagingRoot.resolve(generationId + ".tmp");
    Files.createDirectory(stagingGeneration);

createDirectory thất bại nếu tên đã tồn tại, giúp tránh tái sử dụng staging của một lần chạy trước. Khi khởi động, tác vụ recovery có thể xử lý staging cũ theo chính sách tuổi và khóa.

### 6.2. Ghi từng tệp và đồng bộ nội dung

Khi ghi tệp quan trọng, có thể dùng FileChannel để gọi force(true) sau khi ghi xong:

    try (FileChannel channel = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        OutputStream out = Channels.newOutputStream(channel);
        writeRecordBytes(out, record);
        out.flush();
        channel.force(true);
    }

Trong ví dụ, không đóng riêng wrapper OutputStream trước khi gọi force, vì đóng wrapper sẽ đóng channel. Channel được đóng bởi try-with-resources sau khi đồng bộ.

force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của hệ thống. Bảo đảm thực tế còn phụ thuộc nhà cung cấp, hệ điều hành, hệ thống tệp và thiết bị. Việc đồng bộ nội dung tệp không tự đồng bộ metadata của thư mục cha.

### 6.3. Tính SHA-256 và kích thước

Có thể dùng MessageDigest trong JDK để tính SHA-256:

    static String sha256(Path file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 không khả dụng", e);
        }

        try (InputStream in = Files.newInputStream(file);
             DigestInputStream digestIn = new DigestInputStream(in, digest)) {
            byte[] buffer = new byte[64 * 1024];
            while (digestIn.read(buffer) != -1) {
                // DigestInputStream cập nhật digest khi đọc.
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

Đoạn mã dùng HexFormat từ Java 17. Với Java cũ hơn, có thể chuyển mảng digest thành chuỗi hex bằng một hàm riêng.

Các import chính cho hàm trên:

    import java.io.IOException;
    import java.io.InputStream;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.security.DigestInputStream;
    import java.security.MessageDigest;
    import java.security.NoSuchAlgorithmException;
    import java.util.HexFormat;

Sau khi tệp đã được đóng và không còn bị thay đổi, lấy kích thước bằng Files.size(file) và checksum bằng hàm trên. Nếu writer vẫn có thể sửa tệp sau khi tính hash, manifest có nguy cơ mô tả một phiên bản khác với nội dung thực tế. Vì vậy, generation nên bất biến sau bước hoàn tất dữ liệu.

### 6.4. Tạo entry từ đường dẫn tương đối

Khi duyệt staging để lập manifest, chỉ thêm tệp dữ liệu hợp lệ:

- Bỏ qua manifest.json vì manifest không phải payload.
- Bỏ qua file tạm, lock file và marker vận hành.
- Từ chối symbolic link nếu chính sách generation không cho phép.
- Không thêm thư mục vào danh sách files nếu schema chỉ mô tả tệp.
- Chuẩn hóa đường dẫn về dạng / và phát hiện trùng.

Đừng dùng thứ tự liệt kê mặc định của hệ thống tệp. Sắp xếp danh sách theo đường dẫn để manifest ổn định và dễ diff.

## 7. Công bố generation an toàn

Việc tạo xong các tệp chưa có nghĩa generation đã trở thành trạng thái hiện hành. Cần có một bước công bố (publish/commit) rõ ràng để reader chỉ nhìn thấy generation hoàn chỉnh.

Một quy trình tham khảo:

1. Writer giữ khóa độc quyền theo chính sách của kho.
2. Tạo tất cả dữ liệu trong staging/<generation>.tmp.
3. Đồng bộ các tệp dữ liệu.
4. Ghi manifest cuối cùng và đồng bộ manifest.
5. Xác minh lại manifest và các tệp thành viên.
6. Di chuyển thư mục staging sang generations/<generationId>.
7. Ghi con trỏ CURRENT.tmp chứa generation ID và checksum manifest.
8. Đồng bộ CURRENT.tmp, rồi thay thế CURRENT bằng thao tác đổi tên nguyên tử nếu được hỗ trợ.
9. Đồng bộ metadata thư mục cha khi nền tảng hỗ trợ và yêu cầu độ bền sau mất điện.
10. Nhả khóa.

Reader chỉ sử dụng generation được chỉ ra bởi CURRENT. Một thư mục trong staging hoặc một thư mục generation chưa được trỏ tới không được tự động xem là hiện hành.

### 7.1. Đổi tên nguyên tử và cùng hệ thống tệp

Files.move(source, target, StandardCopyOption.ATOMIC_MOVE) yêu cầu thao tác di chuyển nguyên tử theo khả năng của nhà cung cấp. Đặt staging cùng filesystem với đích giúp tăng khả năng thao tác đổi tên nguyên tử được hỗ trợ.

Không phải nhà cung cấp nào cũng hỗ trợ ATOMIC_MOVE. Nếu nhận AtomicMoveNotSupportedException, không được âm thầm coi một thao tác copy rồi delete là tương đương. Chính sách có thể:

- Dừng publish và giữ generation trước làm hiện hành.
- Dùng một cơ chế commit thay thế đã được thiết kế, kiểm thử cho nền tảng đó.
- Chỉ chấp nhận fallback khi reader có cách nhận diện generation chưa hoàn tất và không thể trỏ nhầm vào nó.

Nếu cập nhật CURRENT không nguyên tử, reader có thể thấy nội dung bị cắt hoặc một con trỏ nửa chừng. Vì vậy, khả năng thay thế nguyên tử của con trỏ là một yêu cầu quan trọng của thiết kế.

### 7.2. Nội dung con trỏ CURRENT

CURRENT có thể dùng một định dạng văn bản rất nhỏ, không cần chứa toàn bộ manifest:

    gen-000042
    7d2f...64-hex-characters...

Dòng đầu là generation ID; dòng thứ hai là SHA-256 đầy đủ của byte trong manifest.json. Khi đọc, kiểm tra cú pháp, độ dài checksum và ký tự của generation ID trước khi tạo đường dẫn.

Con trỏ không phải nguồn duy nhất để xác minh dữ liệu. Reader còn phải đọc manifest, xác nhận generationId khớp với con trỏ và xác minh checksum của manifest.

### 7.3. Đồng bộ metadata thư mục

FileChannel.force(true) trên tệp yêu cầu đồng bộ nội dung và metadata của chính tệp. Để tăng độ bền của việc tạo/đổi tên entry thư mục qua sự cố mất điện, một số hệ thống cần đồng bộ cả thư mục cha. Java không cung cấp một cách portable được bảo đảm cho việc mở và force directory trên mọi nền tảng.

Nếu yêu cầu durability nghiêm ngặt, cần kiểm thử hành vi cụ thể của hệ điều hành, hệ thống tệp và thiết bị triển khai. Không nên tuyên bố quy trình đã chống mất điện hoàn toàn chỉ vì đã gọi force(true) trên tệp dữ liệu.

## 8. Khóa writer và tính nhất quán giữa tiến trình

Hai writer cùng tạo generation hoặc cùng thay thế CURRENT có thể làm mất cập nhật hoặc tạo trạng thái không nhất quán. Cần một quy tắc phối hợp writer.

Có thể dùng file lock:

    try (FileChannel lockChannel = FileChannel.open(
            storeRoot.resolve("LOCK"),
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {
        publishGeneration();
    }

File lock của Java thường dựa trên cơ chế khóa của hệ điều hành và có thể mang tính advisory. Mọi writer phải tuân thủ cùng giao thức. Cần xử lý OverlappingFileLockException, IOException, thời gian chờ và hành vi của filesystem dùng chung. Không giả định mọi thiết bị mạng hoặc mọi provider hỗ trợ khóa liên tiến trình giống nhau.

Reader có thể đọc CURRENT mà không cần khóa nếu con trỏ được thay thế nguyên tử và generation đã công bố là bất biến. Tuy nhiên, retention không được xóa generation cũ khi reader vẫn đang sử dụng. Có thể dùng shared lock/lease, tham chiếu đang mở hoặc thời gian giữ tối thiểu dựa trên thời lượng reader. Cơ chế phải hoạt động xuyên tiến trình nếu ứng dụng có nhiều tiến trình.

## 9. Đọc và xác minh manifest

Reader không nên tin manifest chỉ vì file tồn tại. Manifest có thể bị cắt cụt, bị sửa, đến từ phiên bản không hỗ trợ hoặc chứa đường dẫn nguy hiểm.

Trình tự đọc nên là:

1. Đọc CURRENT một lần và phân tích generation ID cùng checksum manifest.
2. Xác thực cú pháp generation ID trước khi ghép đường dẫn.
3. Tìm thư mục generation tương ứng.
4. Đọc byte manifest và tính SHA-256; so sánh với checksum trong CURRENT.
5. Parse manifest theo manifestFormatVersion được hỗ trợ.
6. Xác nhận generationId, kind và các version hợp lệ.
7. Kiểm tra fileCount, totalBytes, đường dẫn không trùng và mọi kích thước hợp lệ.
8. Với từng entry, xác minh đường dẫn nằm trong generation root, loại đối tượng là tệp thông thường, kích thước và SHA-256 khớp.
9. Chỉ cung cấp generation cho tầng nghiệp vụ khi chính sách xác minh đã đạt yêu cầu.

Với kho rất lớn, có thể tách xác minh manifest và xác minh toàn bộ payload thành hai mức:

- **Kiểm tra nhanh:** checksum manifest, cấu trúc, số entry, đường dẫn và metadata cơ bản.
- **Kiểm tra đầy đủ:** đọc mọi tệp và tính lại checksum nội dung.

Tác vụ backup hoặc restore quan trọng nên thực hiện kiểm tra đầy đủ trước khi công bố dữ liệu phục hồi.

### 9.1. Kiểm tra đường dẫn tương đối

Một entry như ../../outside/secret.txt không được phép thoát khỏi generation root. Có thể chuẩn hóa và kiểm tra theo thành phần:

    Path generationRoot = generationDirectory
        .toRealPath();
    Path relative = Path.of(entry.path());

    if (relative.isAbsolute()) {
        throw new IOException("Manifest chứa đường dẫn tuyệt đối");
    }

    Path resolved = generationRoot.resolve(relative).normalize();
    if (!resolved.startsWith(generationRoot)) {
        throw new IOException("Đường dẫn vượt khỏi generation");
    }

Đoạn kiểm tra từ vựng cần được bổ sung chính sách symbolic link. Nếu cho phép một thư mục cha bên trong generation là symbolic link, nó có thể trỏ ra ngoài dù chuỗi đã normalize. Tùy chọn NOFOLLOW_LINKS chỉ áp dụng cho chính entry cuối cùng trong lời gọi kiểm tra; nó không tự ngăn symbolic link ở các thành phần cha. Thiết kế đơn giản hơn là từ chối dấu phân cách ngược, thành phần "." hoặc "..", rồi kiểm tra từng thành phần từ generation root để bảo đảm không có symbolic link.

### 9.2. Kiểm tra duplicate path

Manifest không nên liệt kê cùng một đường dẫn hai lần. Bên đọc cần phát hiện duplicate sau khi chuẩn hóa. Nếu kho cần di chuyển giữa hệ thống phân biệt và không phân biệt chữ hoa thường, nên áp dụng quy tắc tên portable và kiểm tra cả xung đột khi gấp chữ hoa/thường.

Không chỉ kiểm tra duplicate chuỗi thô. Các dạng như records/./a.json và records/a.json có thể trỏ cùng vị trí sau chuẩn hóa. Quy tắc canonical path nên được áp dụng trước khi so sánh.

### 9.3. Xác minh checksum và kích thước

Kích thước giúp phát hiện tệp thiếu hoặc bị cắt; SHA-256 giúp phát hiện nội dung khác với nội dung được manifest mô tả. Cả hai nên được kiểm tra:

    if (Files.size(file) != entry.sizeBytes()) {
        throw new IOException("Sai kích thước: " + entry.path());
    }

    if (!sha256(file).equalsIgnoreCase(entry.sha256())) {
        throw new IOException("Sai checksum: " + entry.path());
    }

Checksum phát hiện hỏng dữ liệu ngoài dự kiến nhưng không chứng minh nguồn dữ liệu đáng tin cậy nếu kẻ tấn công có thể sửa cả tệp lẫn manifest và CURRENT. Nếu cần chống giả mạo, dùng HMAC với khóa bí mật được bảo vệ hoặc chữ ký số, đồng thời quản lý khóa ngoài vùng dữ liệu có thể bị sửa.

## 10. Phục hồi sau sự cố

Một generation có thể ở các trạng thái khác nhau khi ứng dụng khởi động lại sau sự cố:

| Vị trí/trạng thái | Cách diễn giải | Hành động |
| --- | --- | --- |
| Thư mục trong staging không có manifest hoàn chỉnh | Generation đang tạo dở | Không đọc như dữ liệu hiện hành; giữ hoặc dọn theo chính sách |
| Generation hoàn chỉnh nhưng chưa được CURRENT trỏ tới | Đã xây dựng nhưng chưa publish | Không tự động kích hoạt nếu chưa có quy tắc phục hồi |
| CURRENT trỏ tới generation hợp lệ | Generation đã được công bố | Có thể mở sau khi xác minh theo chính sách |
| CURRENT hỏng hoặc manifest checksum sai | Con trỏ hoặc metadata bị lỗi | Dừng ghi, tìm generation tốt đã biết hoặc phục hồi từ backup |
| Generation được trỏ tới nhưng thiếu payload | Dữ liệu không đầy đủ hoặc bị hỏng | Không báo thành công; chuyển sang quy trình phục hồi |

### 10.1. Không chọn thư mục mới nhất một cách mù quáng

Nếu CURRENT bị lỗi, việc chọn thư mục có timestamp hoặc tên lớn nhất không bảo đảm đó là generation đã commit. Một generation mới nhất có thể chỉ mới được tạo dở hoặc chưa được xác minh.

Chính sách phục hồi nên dựa trên bằng chứng commit:

- Một con trỏ CURRENT cũ đã được lưu an toàn.
- Một journal/commit record có checksum và thứ tự rõ ràng.
- Một bản backup đã được xác minh.
- Một thao tác phục hồi do người vận hành chỉ định.

Nếu không xác định được generation hợp lệ, ứng dụng nên báo lỗi và giữ nguyên dữ liệu để điều tra thay vì tự suy đoán.

### 10.2. Generation mồ côi

Generation hoàn chỉnh nhưng không được CURRENT tham chiếu có thể xuất hiện nếu tiến trình dừng sau khi di chuyển thư mục generation nhưng trước khi cập nhật con trỏ. Đây là generation mồ côi (orphan generation).

Không nhất thiết phải xóa ngay. Có thể giữ lại một khoảng thời gian để điều tra, so sánh hoặc phục hồi có kiểm soát. Chỉ dọn sau khi xác nhận không có reader/backup nào đang tham chiếu và generation không nằm trong danh sách retention.

### 10.3. Staging cũ

Thư mục staging có thể còn lại sau khi tiến trình bị dừng đột ngột. Tác vụ recovery cần:

1. Xác nhận không có writer nào đang giữ lock.
2. Xác định tuổi và trạng thái của staging.
3. Kiểm tra xem generation có manifest hoàn chỉnh hay không.
4. Giữ lại, chuyển vào khu vực quarantine hoặc xóa theo chính sách.

Không xóa mọi thư mục staging ngay khi khởi động nếu có thể có một tiến trình khác đang tạo generation.

## 11. Retention, backup và restore

Manifest giúp xác định generation nào chứa tệp nào, nhưng retention phải xét các tham chiếu và reader đang hoạt động.

Một chính sách retention có thể giữ:

- Generation hiện hành.
- Một số generation trước để rollback.
- Generation được đánh dấu là mốc backup.
- Generation đang được reader sử dụng hoặc đang được một tác vụ backup tham chiếu.

Trước khi xóa generation, phải xác minh nó không còn được CURRENT, lease, reader hoặc backup job tham chiếu. Nếu generation là cha của một chuỗi delta, không thể xóa nó cho đến khi các generation con được hợp nhất hoặc có bản base thay thế.

### 11.1. Backup manifest cùng dữ liệu

Backup chỉ sao chép manifest.json mà không sao chép payload sẽ không tạo thành một backup có thể khôi phục. Phải sao lưu tất cả tệp được manifest liệt kê và giữ nguyên cấu trúc đường dẫn tương đối.

Có thể lưu một bản sao manifest cùng backup để xác minh sau khi chuyển sang thiết bị khác. Khi restore:

1. Giải nén hoặc sao chép vào thư mục staging mới.
2. Kiểm tra đường dẫn không thoát khỏi thư mục restore.
3. Xác minh kích thước và checksum tất cả payload.
4. Xác minh version manifest và schema dữ liệu được hỗ trợ.
5. Công bố generation phục hồi bằng cơ chế commit đã định nghĩa.

Không thay thế CURRENT trước khi toàn bộ generation phục hồi đạt mức xác minh bắt buộc.

### 11.2. Checksum không thay thế backup

Checksum chỉ giúp phát hiện dữ liệu không khớp. Nó không khôi phục byte bị mất. Muốn phục hồi, cần một bản sao khác, generation trước hoặc nguồn dữ liệu có thể tái tạo.

Backup nên được lưu trên thiết bị hoặc miền lỗi độc lập nếu cần bảo vệ trước hỏng ổ đĩa, mất máy hoặc sự cố ảnh hưởng toàn bộ filesystem. Cần kiểm tra backup định kỳ bằng cách thực hiện restore thử, không chỉ kiểm tra rằng file backup tồn tại.

## 12. Ví dụ Java: xác minh một entry trong manifest

Đoạn mã sau minh họa các bước cốt lõi khi xác minh một file entry. Nó giả định FileEntry đã được parse từ manifest và generation root đã được xác định:

    static Path resolveAndVerify(
            Path generationDirectory,
            FileEntry entry) throws IOException {

        Path root = generationDirectory.toRealPath();
        if (entry.path() == null || entry.path().isBlank()
                || entry.path().contains("\\")) {
            throw new IOException("Đường dẫn manifest không canonical");
        }
        if (entry.sizeBytes() < 0 || entry.sha256() == null
                || !entry.sha256().matches("[0-9a-fA-F]{64}")) {
            throw new IOException("Metadata entry không hợp lệ");
        }

        Path relative = Path.of(entry.path());

        if (relative.isAbsolute()) {
            throw new IOException("Đường dẫn phải là tương đối");
        }

        if (relative.getRoot() != null) {
            throw new IOException("Đường dẫn có root không hợp lệ");
        }
        Path current = root;
        for (Path part : relative) {
            String name = part.toString();
            if (name.equals(".") || name.equals("..")) {
                throw new IOException("Đường dẫn chứa thành phần không hợp lệ");
            }
            current = current.resolve(part);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Không cho phép symbolic link");
            }
        }

        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root)) {
            throw new IOException("Đường dẫn vượt khỏi generation");
        }

        if (Files.isSymbolicLink(file)
                || !Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Entry không phải tệp thường");
        }

        if (Files.size(file) != entry.sizeBytes()) {
            throw new IOException("Sai kích thước: " + entry.path());
        }

        String actualHash = sha256(file);
        if (!MessageDigest.isEqual(
                actualHash.getBytes(StandardCharsets.US_ASCII),
                entry.sha256().toLowerCase(Locale.ROOT)
                    .getBytes(StandardCharsets.US_ASCII))) {
            throw new IOException("Sai checksum: " + entry.path());
        }

        return file;
    }

Các import liên quan:

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.security.MessageDigest;
    import java.util.Locale;

Hàm cần được mở rộng nếu hệ thống phải chống việc một tiến trình khác thay symbolic link hoặc thay tệp giữa lúc kiểm tra và lúc mở. Trong môi trường có đối tượng không tin cậy cùng ghi vào generation, cần kiểm soát quyền thư mục và dùng thao tác mở an toàn theo khả năng nền tảng; kiểm tra đường dẫn trước rồi mở sau không tự loại bỏ mọi race condition.

## 13. Những giới hạn và quyết định thiết kế cần ghi rõ

Trước khi đưa manifest vào vận hành, cần ghi lại các quyết định:

- Generation là full snapshot hay delta?
- Một generation có bất biến sau publish không?
- Đường dẫn trong manifest dùng separator và quy tắc canonical nào?
- Có cho phép symbolic link không?
- Checksum nào được dùng và checksum bảo vệ trước loại lỗi nào?
- Manifest version và data schema version được nâng cấp ra sao?
- CURRENT được thay thế nguyên tử như thế nào trên từng nền tảng?
- Writer lock hoạt động ra sao với nhiều tiến trình và filesystem mạng?
- Reader được bảo vệ thế nào khỏi retention xóa generation đang dùng?
- Recovery xử lý staging và orphan generation ra sao?
- Bao nhiêu generation được giữ và backup nằm ở miền lỗi nào?

Các quyết định này nên được xem là một phần của đặc tả lưu trữ. Nếu chỉ ghi cấu trúc JSON mà không ghi giao thức commit, lock và recovery, manifest vẫn chưa đủ để bảo đảm một generation nhất quán.

## 14. Nguyên tắc cần ghi nhớ

- Manifest mô tả một generation; payload vẫn nằm trong các tệp thành viên.
- Một generation full snapshot nên độc lập và bất biến sau khi công bố.
- Dùng ID generation duy nhất, không tái sử dụng.
- Lưu đường dẫn tương đối, canonical và không cho phép thoát khỏi generation root.
- Tách manifestFormatVersion khỏi dataSchemaVersion.
- Ghi kích thước và SHA-256 cho từng payload; tự tính lại khi xác minh.
- Không để manifest chứa checksum của chính nó; có thể lưu checksum manifest trong CURRENT.
- Ghi dữ liệu vào staging, đồng bộ, tạo manifest, xác minh rồi mới publish.
- Dùng khóa để phối hợp writer và không xóa generation đang được reader sử dụng.
- Chỉ reader CURRENT đã được xác minh; không tự chọn thư mục mới nhất khi con trỏ hỏng.
- Giữ lại hoặc xử lý có kiểm soát staging và orphan generation sau sự cố.
- Backup phải gồm cả manifest lẫn mọi payload được manifest tham chiếu.
- Checksum phát hiện sai khác nhưng không thay thế backup hoặc chữ ký chống giả mạo.
- Kiểm thử quy trình crash/recovery, restore và retention trên filesystem mục tiêu.

Một manifest được thiết kế rõ ràng giúp ứng dụng biết chính xác generation nào đã được công bố và dữ liệu nào thuộc generation đó. Khi kết hợp manifest với staging, checksum, khóa writer, con trỏ commit và quy trình phục hồi, kho tệp có thể được cập nhật và backup theo từng thế hệ mà vẫn giữ được khả năng kiểm tra và khôi phục dữ liệu.
