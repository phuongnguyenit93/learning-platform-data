# Tệp, thư mục, đường dẫn và mục thư mục

Khi một ứng dụng lưu dữ liệu xuống đĩa, dữ liệu không nằm trong một khoảng trống vô danh. Hệ điều hành cung cấp một hệ thống tệp để đặt tên, tổ chức, tìm kiếm và truy cập các đối tượng lưu trữ. Ứng dụng dùng đường dẫn để chỉ ra vị trí cần thao tác; thư mục tạo nên cấu trúc phân cấp; mục thư mục liên kết tên với đối tượng tương ứng; còn tệp thông thường chứa nội dung mà ứng dụng cần bảo toàn.

Trong Java, các lớp `Path` và `Files` thuộc NIO.2 là giao diện chính để làm việc với đường dẫn và hệ thống tệp. Hiểu đúng các khái niệm này giúp chương trình chọn được vị trí lưu trữ ổn định, tránh phụ thuộc vào hệ điều hành, xử lý lỗi chính xác và xây dựng những thao tác ghi dữ liệu đáng tin cậy.

Sau bài học, người học có thể:

- Phân biệt tệp, thư mục, mục thư mục và đường dẫn.
- Giải thích đường dẫn tuyệt đối, đường dẫn tương đối và thư mục làm việc.
- Tạo, phân giải, chuẩn hóa và kiểm tra đường dẫn bằng `Path`.
- Tạo thư mục, đọc thuộc tính và liệt kê nội dung bằng `Files`.
- Nhận biết các khác biệt giữa những hệ thống tệp và các lỗi thường gặp khi truy cập.
- Tổ chức cây thư mục phù hợp cho dữ liệu bền vững của một ứng dụng Java.

## 1. Hệ thống tệp tổ chức dữ liệu như thế nào?

Hệ thống tệp là cơ chế mà hệ điều hành và thiết bị lưu trữ phối hợp để quản lý dữ liệu. Nó cung cấp không gian tên để ứng dụng tham chiếu đến đối tượng, quy tắc đặt tên, thông tin mô tả đối tượng và các thao tác đọc, ghi, tạo, đổi tên hoặc xóa.

Một ứng dụng lưu trữ dữ liệu bằng tệp thường làm việc qua nhiều lớp:

1. **Ứng dụng** quyết định dữ liệu nào cần lưu, cách mã hóa và cách tổ chức bản ghi.
2. **API hệ thống tệp** nhận đường dẫn và yêu cầu thao tác. Trong Java, phần lớn thao tác thông dụng nằm trong `Path` và `Files`.
3. **Hệ điều hành và hệ thống tệp** kiểm tra quyền, quản lý tên và thuộc tính, rồi chuyển yêu cầu đến thiết bị lưu trữ hoặc lớp lưu trữ tương ứng.

Ví dụ, ứng dụng có thể lưu một bản ghi JSON tại `data/records/2026/12/customer-001.json`. Tên đường dẫn mô tả cách tìm bản ghi trong cây thư mục. Nội dung JSON là dữ liệu của ứng dụng; các thư mục `data`, `records`, `2026` và `12` tạo cấu trúc để quản lý dữ liệu đó.

Không nên đồng nhất việc một lời gọi ghi dữ liệu trả về thành công với mọi mức độ bảo đảm về độ bền. Dữ liệu có thể còn nằm trong bộ đệm của thư viện, hệ điều hành hoặc thiết bị. Các kỹ thuật như ghi tệp tạm, đồng bộ dữ liệu xuống thiết bị và đổi tên nguyên tử sẽ được dùng khi cần tăng khả năng phục hồi sau sự cố.

## 2. Tệp, thư mục và mục thư mục

### 2.1. Tệp

Tệp là một đối tượng mà ứng dụng có thể truy cập bằng tên trong hệ thống tệp. Với tệp thông thường, nội dung thường được xem như một dãy byte. Ứng dụng tự quy định cách diễn giải dãy byte đó: văn bản UTF-8, JSON, CSV, ảnh, dữ liệu nhị phân hoặc một định dạng bản ghi riêng.

Một tệp thường có các thuộc tính như:

- Kích thước nội dung, thường được biểu diễn bằng byte.
- Thời điểm sửa đổi gần nhất.
- Quyền truy cập hoặc thông tin chủ sở hữu, tùy hệ thống.
- Loại đối tượng và các thuộc tính khác do hệ thống tệp cung cấp.

Tên tệp và phần mở rộng như `.json`, `.log` hoặc `.dat` thường là quy ước của ứng dụng. Phần mở rộng có thể giúp con người nhận biết định dạng, nhưng tự nó không chứng minh nội dung tệp thực sự có định dạng đó.

### 2.2. Thư mục

Thư mục là một đối tượng dùng để tổ chức các mục có tên. Một thư mục có thể chứa mục trỏ đến tệp, thư mục con hoặc liên kết. Các thư mục tạo thành cấu trúc phân cấp bắt đầu từ một hoặc nhiều thư mục gốc, tùy hệ điều hành và cách gắn hệ thống tệp.

Ví dụ:

    data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
      temporary/
      backup/

Trong ví dụ này, `data` là thư mục gốc do ứng dụng chọn; `records`, `2026` và `12` là các thư mục con; hai tệp JSON là nơi lưu nội dung bản ghi. `temporary` có thể chứa dữ liệu đang được chuẩn bị, còn `backup` có thể chứa bản sao phục vụ khôi phục.

Thư mục giúp chia dữ liệu theo loại, thời gian, phạm vi hoặc nhóm định danh. Cấu trúc hợp lý làm cho việc tìm kiếm, sao lưu, kiểm tra và dọn dẹp dễ kiểm soát hơn.

### 2.3. Mục thư mục

Mục thư mục (directory entry) là liên kết tên trong một thư mục với một đối tượng của hệ thống tệp. Khi người dùng nhìn thấy một tên như `customer-001.json`, đó là tên của một mục trong thư mục. Mục này cho phép hệ thống phân giải tên để truy cập đối tượng tương ứng.

Phân biệt mục thư mục với nội dung tệp rất quan trọng:

- Đổi tên tệp thường thay đổi tên mục thư mục, không có nghĩa là ứng dụng đã thay đổi nội dung byte bên trong.
- Xóa một mục thư mục loại bỏ tên đó khỏi thư mục. Thời điểm dữ liệu thực sự được giải phóng còn phụ thuộc vào việc đối tượng có được tham chiếu bằng mục khác hoặc còn đang được mở hay không.
- Một đối tượng có thể có nhiều tên thông qua hard link trên các hệ thống hỗ trợ. Symbolic link là một đối tượng liên kết riêng chứa thông tin đường dẫn đích.

Vì vậy, một đường dẫn là cách định vị qua các tên, không phải lúc nào cũng là định danh duy nhất, bất biến của nội dung. Nếu cần so sánh hai đường dẫn có cùng trỏ đến một tệp hay không, Java cung cấp `Files.isSameFile`, với điều kiện hệ thống có thể xác định điều đó.

### 2.4. Một số loại đối tượng thường gặp

| Loại | Ý nghĩa | Lưu ý khi ứng dụng làm việc |
| --- | --- | --- |
| Tệp thông thường | Chứa dãy byte của dữ liệu | Có thể đọc, ghi và lấy kích thước |
| Thư mục | Chứa các mục có tên | Có thể liệt kê và tạo mục con |
| Symbolic link | Trỏ đến một đường dẫn khác | Có thể trỏ ra ngoài cây thư mục dự kiến |
| Đối tượng đặc biệt | Ví dụ thiết bị hoặc pipe trên một số hệ thống | Không nên mặc định xử lý như tệp dữ liệu thông thường |

Các hệ thống tệp khác nhau có thể hỗ trợ tập loại đối tượng và thuộc tính khác nhau. Ứng dụng Java nên dựa vào API và xử lý trường hợp hệ thống không hỗ trợ một thuộc tính hoặc thao tác cụ thể.

## 3. Đường dẫn là gì?

Đường dẫn (path) là chuỗi thành phần tên dùng để định vị một đối tượng trong hệ thống tệp. Ví dụ:

- `data/records/customer-001.json`
- `/var/lib/my-app/records/customer-001.json`
- `D:\my-app\data\records\customer-001.json`

Cách viết dấu phân cách và ký hiệu thư mục gốc thay đổi theo hệ điều hành và nhà cung cấp hệ thống tệp. Vì vậy, trong Java nên thao tác với `Path` thay vì tự nối chuỗi bằng dấu `/` hoặc `\`.

### 3.1. Đường dẫn tuyệt đối

Đường dẫn tuyệt đối mô tả vị trí bắt đầu từ gốc của hệ thống tệp hoặc một không gian tên gốc mà nhà cung cấp xác định. Nó không cần dựa vào thư mục làm việc hiện tại của tiến trình để được diễn giải.

Ví dụ trên Windows có thể là `D:\my-app\data\records`; trên Linux có thể là `/var/lib/my-app/data/records`.

Đường dẫn tuyệt đối hữu ích khi ứng dụng cần dùng một vị trí cấu hình rõ ràng. Tuy nhiên, ghi cứng đường dẫn tuyệt đối vào mã nguồn làm giảm khả năng triển khai trên máy khác. Vị trí lưu dữ liệu thường nên được lấy từ cấu hình, biến môi trường hoặc thư mục dữ liệu do môi trường triển khai cung cấp.

### 3.2. Đường dẫn tương đối

Đường dẫn tương đối được diễn giải dựa trên một thư mục gốc tham chiếu. Khi Java gọi `Path.toAbsolutePath()` trên đường dẫn tương đối, thư mục làm việc hiện tại của tiến trình thường được dùng làm điểm bắt đầu.

Ví dụ, nếu thư mục làm việc là `/opt/my-app`, đường dẫn tương đối `data/records` có thể được diễn giải thành `/opt/my-app/data/records`.

Thư mục làm việc phụ thuộc cách khởi chạy ứng dụng. Chạy từ IDE, từ dịch vụ hệ thống, từ container hoặc từ một terminal khác có thể tạo ra kết quả khác nhau. Vì thế, không nên giả định thư mục làm việc luôn là thư mục chứa tệp JAR hoặc thư mục mã nguồn.

### 3.3. Thành phần của đường dẫn

Một đường dẫn thường gồm:

- Thành phần gốc, nếu có.
- Các tên thư mục trung gian.
- Tên mục cuối cùng, thường là tên tệp hoặc thư mục đích.

Với đường dẫn `data/records/2026/customer-001.json`, các thành phần tương đối là `data`, `records`, `2026` và `customer-001.json`. Java cho phép truy cập tên cuối bằng `getFileName()`, thư mục cha bằng `getParent()` và các thành phần bằng `getName(int)`.

Một `Path` có thể biểu diễn đường dẫn đến đối tượng chưa tồn tại. Việc tạo được đối tượng hay không chỉ được xác định khi thực hiện thao tác hệ thống tệp phù hợp.

## 4. Làm việc với đường dẫn bằng Java Path

`Path` thuộc gói `java.nio.file`. Đây là đối tượng biểu diễn đường dẫn theo quy tắc của một `FileSystem` cụ thể. `Path` không tự chứa nội dung tệp và việc tạo một `Path` không đồng nghĩa với việc đối tượng tương ứng đã tồn tại.

Từ Java 11, có thể tạo đường dẫn bằng `Path.of`. Với các phiên bản cũ hơn, có thể dùng `Paths.get`.

    import java.nio.file.Path;

    Path relative = Path.of("data", "records", "customer-001.json");
    Path absolute = relative.toAbsolutePath();
    Path normalized = absolute.normalize();

    System.out.println("Tương đối: " + relative);
    System.out.println("Tuyệt đối: " + absolute);
    System.out.println("Đã chuẩn hóa: " + normalized);

Các đối số riêng biệt của `Path.of` được ghép theo quy tắc của nhà cung cấp hệ thống tệp hiện tại. Cách này giúp tránh tự xử lý dấu phân cách.

### 4.1. resolve: ghép đường dẫn

`resolve` nối một đường dẫn con vào đường dẫn gốc:

    Path dataRoot = Path.of("data");
    Path records = dataRoot.resolve("records");
    Path record = records.resolve("customer-001.json");

Kết quả có cấu trúc tương đương `data/records/customer-001.json` trên hệ thống tệp tương ứng. Nếu đối số được phân giải là một đường dẫn tuyệt đối, kết quả của `resolve` là đường dẫn tuyệt đối đó. Vì vậy, không được coi `resolve` là một cách tự động ép mọi đầu vào nằm bên trong thư mục gốc.

### 4.2. normalize: chuẩn hóa về mặt từ vựng

`normalize()` loại bỏ các thành phần dư thừa như `.` và xử lý các cặp tên có thể rút gọn bằng `..` theo quy tắc đường dẫn. Ví dụ:

    Path path = Path.of("data", "records", ".", "2026", "..", "2025");
    Path normalized = path.normalize();

Đường dẫn sau chuẩn hóa có thể được biểu diễn thành `data/records/2025`.

Đây là phép biến đổi trên các thành phần tên. Nó không truy cập hệ thống tệp để xác nhận đối tượng có tồn tại, cũng không tự giải quyết symbolic link. Nếu một thành phần là symbolic link, việc bỏ qua `..` theo cú pháp có thể không tương đương với đường đi thực tế qua liên kết đó.

### 4.3. toAbsolutePath và toRealPath

Hai phương thức có mục đích khác nhau:

| Phương thức | Chức năng | Có cần đối tượng tồn tại? |
| --- | --- | --- |
| `toAbsolutePath()` | Chuyển đường dẫn tương đối thành tuyệt đối dựa trên thư mục làm việc | Không |
| `toRealPath()` | Lấy đường dẫn thực tế theo hệ thống tệp, thường phân giải symbolic link và kiểm tra đối tượng | Có |

`toRealPath()` có thể ném `IOException` nếu đối tượng không tồn tại hoặc không thể truy cập. Khi cần giữ nguyên symbolic link cuối đường dẫn, có thể truyền `LinkOption.NOFOLLOW_LINKS`; cần hiểu rõ hành vi của nhà cung cấp hệ thống tệp trước khi dựa vào kết quả này cho logic bảo mật.

### 4.4. So sánh và lấy thành phần

Một số phương thức hữu ích:

- `getFileName()` lấy thành phần tên cuối.
- `getParent()` lấy đường dẫn cha, có thể trả về `null` nếu không có cha.
- `getRoot()` lấy thành phần gốc nếu đường dẫn có gốc.
- `getNameCount()` trả về số thành phần tên.
- `startsWith()` và `endsWith()` so sánh theo thành phần đường dẫn.
- `relativize()` tạo đường dẫn tương đối từ một đường dẫn gốc đến đường dẫn khác khi hai đường dẫn tương thích.

Không nên so sánh đường dẫn bằng cách chỉ so sánh chuỗi rồi kết luận hai đường dẫn trỏ đến cùng một đối tượng. Khác biệt về chữ hoa/chữ thường, symbolic link, mount point hoặc quy tắc của nhà cung cấp có thể làm cho phép so sánh chuỗi không phản ánh danh tính đối tượng. Khi cần kiểm tra cùng tệp, dùng `Files.isSameFile` và xử lý lỗi phát sinh.

## 5. Thao tác hệ thống tệp bằng Files

`Files` là lớp tiện ích tĩnh trong `java.nio.file`, cung cấp các thao tác tạo, kiểm tra, đọc, ghi, sao chép, di chuyển, xóa và liệt kê đối tượng. Hầu hết thao tác có thể thất bại vì đường dẫn không hợp lệ, đối tượng không tồn tại, quyền truy cập không đủ hoặc trạng thái hệ thống tệp thay đổi.

### 5.1. Tạo thư mục

`Files.createDirectory(path)` tạo đúng một thư mục cuối. Thư mục cha phải tồn tại. `Files.createDirectories(path)` tạo cả các thư mục cha còn thiếu.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;

    Path recordsDirectory = Path.of("data", "records", "2026", "12");

    try {
        Files.createDirectories(recordsDirectory);
    } catch (IOException e) {
        System.err.println("Không thể tạo thư mục: " + e.getMessage());
        throw e;
    }

`createDirectories` phù hợp khi ứng dụng chuẩn bị cây thư mục lưu trữ trong lần khởi động. Nếu đường dẫn đã tồn tại dưới dạng thư mục, thao tác thường không gây lỗi. Nếu một thành phần đã tồn tại nhưng không phải thư mục phù hợp, thao tác sẽ thất bại.

### 5.2. Tạo tệp và ghi nội dung

Với dữ liệu văn bản, nên chỉ rõ bộ mã ký tự để kết quả nhất quán giữa các môi trường:

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;

    Path record = Path.of("data", "records", "customer-001.json");
    String json = "{\"id\":\"customer-001\",\"active\":true}";

    Files.writeString(
        record,
        json,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

`CREATE_NEW` yêu cầu tạo tệp mới và thất bại nếu tên đã được sử dụng. Điều này hữu ích khi không muốn vô tình ghi đè một bản ghi hiện có. Nếu dùng `CREATE` cùng `TRUNCATE_EXISTING`, nội dung cũ có thể bị xóa trước khi nội dung mới được ghi. Hãy chọn các tùy chọn mở tệp theo đúng ngữ nghĩa của nghiệp vụ.

Đối với dữ liệu nhị phân, có thể dùng `Files.write` với mảng byte hoặc các luồng và kênh như `InputStream`, `OutputStream`, `FileChannel`. Khi ghi dữ liệu lớn, nên cân nhắc xử lý theo luồng để tránh tải toàn bộ nội dung vào bộ nhớ.

### 5.3. Kiểm tra đối tượng

Các phương thức thường dùng gồm:

- `Files.exists(path)` kiểm tra đường dẫn có thể tồn tại.
- `Files.notExists(path)` kiểm tra đường dẫn chắc chắn không tồn tại.
- `Files.isRegularFile(path)` kiểm tra đối tượng có phải tệp thông thường.
- `Files.isDirectory(path)` kiểm tra đối tượng có phải thư mục.
- `Files.isReadable(path)` và `Files.isWritable(path)` kiểm tra khả năng đọc hoặc ghi tại thời điểm kiểm tra.

Các phép kiểm tra này hữu ích để hiển thị trạng thái hoặc chọn cách xử lý, nhưng không bảo đảm thao tác tiếp theo sẽ thành công. Đối tượng có thể bị xóa, thay thế hoặc thay đổi quyền ngay sau khi kiểm tra. Đặc biệt, `Files.exists` có thể trả về `false` khi hệ thống không xác định được sự tồn tại do lỗi truy cập; không nên luôn diễn giải kết quả đó là “chắc chắn không có tệp”.

Với một số thao tác, cách an toàn hơn là thực hiện trực tiếp thao tác mong muốn và xử lý ngoại lệ cụ thể, thay vì kiểm tra trước rồi mới thực hiện.

### 5.4. Đọc nội dung

Với tệp văn bản nhỏ, có thể dùng `Files.readString` và chỉ rõ charset:

    String json = Files.readString(record, StandardCharsets.UTF_8);

Với tệp lớn, hãy dùng luồng hoặc `FileChannel` để đọc theo từng phần. Trước khi đọc, ứng dụng cần xác định giới hạn kích thước hợp lý nếu dữ liệu có thể đến từ nguồn không tin cậy. Đọc toàn bộ một tệp rất lớn vào bộ nhớ có thể làm cạn bộ nhớ heap.

### 5.5. Sao chép, di chuyển và xóa

Các thao tác tương ứng là `Files.copy`, `Files.move` và `Files.delete` hoặc `Files.deleteIfExists`.

- Sao chép tạo một mục đích mới từ nội dung hoặc đối tượng nguồn, tùy tùy chọn và hệ thống tệp.
- Di chuyển thường thay đổi vị trí hoặc tên mục thư mục. Nếu hai vị trí thuộc các hệ thống tệp khác nhau, thao tác có thể cần cách xử lý khác và không nhất thiết có tính nguyên tử.
- Xóa thất bại nếu đối tượng không thể xóa, chẳng hạn thư mục vẫn còn mục con hoặc quyền không cho phép.

Không nên giả định mọi thao tác đều có cùng hành vi trên mọi hệ điều hành. Hãy đọc hợp đồng API, chọn tùy chọn phù hợp và xử lý các ngoại lệ như `NoSuchFileException`, `FileAlreadyExistsException`, `DirectoryNotEmptyException` và `AccessDeniedException`.

## 6. Liệt kê nội dung thư mục

Ứng dụng lưu dữ liệu theo nhiều tệp thường cần liệt kê thư mục để tìm bản ghi, chạy tác vụ bảo trì hoặc tạo bản sao lưu.

### 6.1. Dùng Files.list

`Files.list(directory)` trả về một `Stream<Path>` gồm các mục trực tiếp trong thư mục. Luồng này không tự liệt kê đệ quy các thư mục con và phải được đóng sau khi dùng.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    Path directory = Path.of("data", "records");

    try (Stream<Path> entries = Files.list(directory)) {
        entries
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .sorted()
            .forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Không thể liệt kê thư mục: " + e.getMessage());
    }

Ví dụ này chỉ lấy các tệp thông thường trực tiếp trong thư mục và không coi symbolic link là tệp thông thường. Việc sắp xếp được thêm vào để kết quả hiển thị ổn định; thứ tự gốc do hệ thống tệp trả về không được bảo đảm.

### 6.2. Dùng Files.walk

`Files.walk(start)` duyệt cây thư mục từ vị trí bắt đầu và trả về luồng đường dẫn. Theo mặc định, phương thức không đi theo symbolic link. Nếu bật chế độ theo symbolic link, ứng dụng phải tính đến vòng lặp liên kết và khả năng đi ra ngoài cây thư mục dự kiến.

    try (Stream<Path> paths = Files.walk(directory)) {
        paths
            .filter(Files::isRegularFile)
            .forEach(System.out::println);
    }

Với cây thư mục lớn, nên cân nhắc giới hạn độ sâu hoặc dùng `FileVisitor` để kiểm soát cách xử lý từng thư mục và tệp. Luôn đóng stream trong khối try-with-resources để giải phóng tài nguyên hệ thống.

### 6.3. Dùng DirectoryStream

`DirectoryStream` cho phép lặp qua các mục trong một thư mục và lọc theo mẫu tên. Đây là lựa chọn hữu ích khi muốn duyệt từng mục mà không cần xây dựng một stream pipeline:

    import java.nio.file.DirectoryStream;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.json")) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    }

Không nên mặc định thứ tự liệt kê là thứ tự tạo, thứ tự sửa đổi hoặc thứ tự tên. Nếu nghiệp vụ cần thứ tự, hãy sắp xếp rõ ràng theo tiêu chí và xử lý trường hợp thuộc tính thay đổi trong lúc duyệt.

## 7. Đọc thuộc tính và nhận diện tệp

`Files.readAttributes` có thể lấy một nhóm thuộc tính cùng lúc. Với các thuộc tính cơ bản, Java cung cấp `BasicFileAttributes`:

    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.attribute.BasicFileAttributes;

    Path record = Path.of("data", "records", "customer-001.json");
    BasicFileAttributes attributes =
        Files.readAttributes(record, BasicFileAttributes.class);

    System.out.println("Là tệp thường: " + attributes.isRegularFile());
    System.out.println("Là thư mục: " + attributes.isDirectory());
    System.out.println("Kích thước: " + attributes.size());
    System.out.println("Sửa đổi: " + attributes.lastModifiedTime());

Các thuộc tính phổ biến gồm loại đối tượng, kích thước, thời điểm truy cập, thời điểm sửa đổi, thời điểm tạo và thông tin định danh do nhà cung cấp hỗ trợ. Không phải hệ thống nào cũng cung cấp đầy đủ hoặc cập nhật các thuộc tính theo cùng một cách.

Thuộc tính được đọc tại một thời điểm. Một tiến trình khác có thể thay đổi tệp ngay sau đó. Vì vậy, không nên dùng kích thước hoặc thời gian sửa đổi như bằng chứng duy nhất rằng nội dung đã được ghi đầy đủ hoặc không bị hỏng. Để kiểm soát tính toàn vẹn dữ liệu, ứng dụng có thể cần checksum, mã phiên bản, định dạng bản ghi có kiểm tra hoặc cơ chế xác thực riêng.

Khi cần so sánh hai đường dẫn có cùng trỏ đến một đối tượng, có thể gọi:

    boolean same = Files.isSameFile(pathA, pathB);

Lời gọi này có thể cần truy cập hệ thống tệp và có thể ném `IOException`. Nó cũng không thay thế cho một định danh nghiệp vụ ổn định. Trong ứng dụng lưu trữ, ID bản ghi do ứng dụng quản lý thường phù hợp hơn để nhận diện dữ liệu qua các lần đổi tên hoặc di chuyển.

## 8. Tổ chức cây thư mục cho dữ liệu bền vững

Một cây thư mục tốt cần phản ánh cách ứng dụng tạo, truy xuất, sao lưu và phục hồi dữ liệu. Cấu trúc nên đủ rõ để vận hành, nhưng không nên tạo quá nhiều tầng hoặc phụ thuộc vào tên do người dùng nhập.

Ví dụ một cấu trúc đơn giản:

    application-data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
      indexes/
      temporary/
      backups/

Ý nghĩa các vùng:

- `records` chứa dữ liệu chính của ứng dụng.
- Các thư mục theo năm và tháng chia nhỏ tập bản ghi theo thời gian, giúp giới hạn phạm vi tìm kiếm và thuận tiện cho chính sách lưu trữ.
- `indexes` chứa dữ liệu hỗ trợ tra cứu nếu ứng dụng cần.
- `temporary` chứa tệp trung gian trong quá trình chuẩn bị một thay đổi.
- `backups` chứa bản sao phục vụ khôi phục, nếu chính sách triển khai chọn lưu tại đây.

Đây chỉ là một ví dụ. Với tập dữ liệu nhỏ, một thư mục có thể đủ dùng. Với số lượng tệp lớn, có thể chia thư mục theo nhóm ID, ngày hoặc phân vùng. Quyết định cần dựa trên quy mô dữ liệu, đặc tính hệ thống tệp, cách truy xuất và quy trình vận hành thực tế.

### 8.1. Tách vị trí lưu trữ khỏi mã nguồn

Không nên rải các đường dẫn tuyệt đối khắp mã nguồn. Hãy gom vị trí gốc vào cấu hình, sau đó tạo các đường dẫn con từ một `Path` đã được chuẩn hóa:

    Path storageRoot = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path recordsDirectory = storageRoot.resolve("records");
    Path temporaryDirectory = storageRoot.resolve("temporary");

    Files.createDirectories(recordsDirectory);
    Files.createDirectories(temporaryDirectory);

Nhờ vậy, môi trường phát triển, kiểm thử và triển khai có thể chọn các thư mục lưu trữ khác nhau mà không phải sửa logic nghiệp vụ.

### 8.2. Dùng tên ổn định

Tên tệp nên dựa trên định danh ổn định do ứng dụng quản lý, chẳng hạn ID bản ghi hoặc mã đã được kiểm tra. Tránh dùng trực tiếp tên hiển thị, nội dung nhập tự do hoặc dữ liệu cá nhân làm tên tệp. Những giá trị này có thể chứa ký tự đặc biệt, dấu phân cách, tên dành riêng của hệ điều hành hoặc thông tin không nên lộ ra trong danh sách thư mục.

Nếu cần chia thư mục theo ID, có thể dùng một phần của ID đã chuẩn hóa để phân vùng. Cần bảo đảm quy tắc tạo đường dẫn là xác định, có thể đảo ngược khi tra cứu và không cho phép dữ liệu đầu vào tự quyết định đường dẫn tùy ý.

### 8.3. Đặt tệp tạm gần tệp đích

Khi cập nhật một tệp quan trọng, ứng dụng thường ghi nội dung mới vào tệp tạm rồi đổi tên tệp tạm thành tệp đích. Tệp tạm thường nên nằm cùng thư mục với tệp đích để giảm nguy cơ thao tác di chuyển phải đi qua hai hệ thống tệp khác nhau.

Đổi tên nguyên tử, nếu hệ thống tệp và nhà cung cấp hỗ trợ, giúp người đọc quan sát tên đích ở trạng thái cũ hoặc trạng thái mới thay vì một tệp đích bị ghi dở. Tuy nhiên, tính nguyên tử của thao tác đổi tên và độ bền sau khi mất điện là hai vấn đề riêng. Muốn bảo đảm dữ liệu qua sự cố, ứng dụng còn phải cân nhắc đồng bộ nội dung tệp, metadata thư mục và giới hạn của nền tảng.

## 9. Lỗi, cạnh tranh truy cập và an toàn đường dẫn

### 9.1. Không dựa vào kiểm tra trước để bảo đảm thao tác sau

Một mẫu dễ mắc lỗi là:

    if (!Files.exists(record)) {
        Files.writeString(record, json);
    }

Giữa lúc kiểm tra và lúc ghi, một tiến trình khác có thể tạo tệp. Đây là tình huống kiểm tra rồi mới thao tác (time-of-check to time-of-use). Nếu yêu cầu là chỉ tạo khi chưa tồn tại, hãy dùng `CREATE_NEW` để hệ thống tệp thực hiện việc kiểm tra và tạo trong cùng thao tác mở tệp.

Tương tự, việc `Files.isWritable(path)` trả về `true` không bảo đảm một lần ghi sau đó chắc chắn thành công. Quyền, dung lượng đĩa, trạng thái mount và sự tồn tại của đối tượng đều có thể thay đổi.

### 9.2. Xử lý ngoại lệ theo nguyên nhân

Các lỗi thường gặp:

| Ngoại lệ | Tình huống thường gặp |
| --- | --- |
| `NoSuchFileException` | Một thành phần đường dẫn không tồn tại |
| `FileAlreadyExistsException` | Tạo mới nhưng tên đã được sử dụng |
| `AccessDeniedException` | Tiến trình không có quyền cần thiết |
| `DirectoryNotEmptyException` | Xóa thư mục vẫn còn mục con |
| `NotDirectoryException` | Một thành phần trung gian phải là thư mục nhưng không phải |
| `FileSystemException` | Lỗi hệ thống tệp cụ thể, có thể kèm đường dẫn và lý do |

Nhiều API khai báo `IOException`. Ứng dụng nên quyết định lỗi nào có thể thử lại, lỗi nào cần báo cho người vận hành và lỗi nào phải làm giao dịch nghiệp vụ thất bại. Không nên bắt mọi ngoại lệ rồi bỏ qua, vì khi đó ứng dụng có thể báo thành công dù dữ liệu chưa được lưu.

### 9.3. Ngăn đường dẫn thoát khỏi thư mục gốc

Nếu một phần đường dẫn đến từ đầu vào bên ngoài, cần ngăn người gọi dùng `..` hoặc đường dẫn tuyệt đối để truy cập ngoài vùng lưu trữ được phép. Có thể bắt đầu bằng cách phân giải và chuẩn hóa:

    Path root = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path candidate = root.resolve(userSuppliedName).normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Đường dẫn nằm ngoài vùng lưu trữ");
    }

`startsWith(Path)` so sánh theo thành phần đường dẫn, phù hợp hơn so sánh tiền tố chuỗi. Ví dụ, thư mục `/data/app` không nên được coi là cha của `/data/application-secret` chỉ vì chuỗi thứ hai bắt đầu bằng cùng ký tự.

Kiểm tra trên vẫn chưa đủ trong mọi tình huống bảo mật. Một thành phần bên trong cây thư mục có thể là symbolic link trỏ ra ngoài vùng gốc; ngoài ra, một tiến trình khác có thể thay đổi liên kết sau khi kiểm tra. Với đường dẫn đã tồn tại, có thể dùng `toRealPath()` rồi kiểm tra lại vị trí thực tế. Với đường dẫn mới, cần xác minh thư mục cha thực tế và áp dụng cơ chế hạn chế truy cập phù hợp với nền tảng, đặc biệt khi có đối tượng không tin cậy cùng ghi vào cây thư mục.

Không nhận một đường dẫn tùy ý từ người dùng rồi dùng trực tiếp cho thao tác đọc, ghi hoặc xóa. Nên nhận một ID nghiệp vụ, kiểm tra định dạng ID, sau đó tự xây dựng đường dẫn từ thư mục gốc đã cấu hình.

### 9.4. Quyền truy cập và môi trường triển khai

Một đường dẫn hợp lệ về cú pháp vẫn có thể không truy cập được. Tài khoản chạy ứng dụng cần quyền đi qua các thư mục cha và quyền phù hợp trên tệp hoặc thư mục đích. Trong môi trường container, thư mục có thể chưa được mount hoặc chỉ được mount ở chế độ đọc. Trên máy chủ, phân vùng có thể hết dung lượng hoặc chuyển sang trạng thái chỉ đọc.

Khi khởi động, ứng dụng nên kiểm tra khả năng sử dụng của thư mục lưu trữ bằng một thao tác thực tế phù hợp, ghi log rõ đường dẫn cấu hình và nguyên nhân lỗi, đồng thời dừng hoặc chuyển sang trạng thái không phục vụ ghi nếu không thể bảo đảm lưu dữ liệu.

## 10. Liên hệ giữa đường dẫn và độ bền dữ liệu

Đường dẫn cho biết nơi đặt dữ liệu; nó không tự bảo đảm nội dung được ghi hoàn chỉnh, không bị thay thế sai hoặc có thể phục hồi sau sự cố. Khi thiết kế lưu trữ bền vững bằng tệp, cần kết hợp quản lý đường dẫn với quy trình ghi và khôi phục.

Một quy trình cập nhật tệp thường có các bước:

1. Xác định thư mục gốc và đường dẫn đích từ cấu hình cùng ID bản ghi đã được kiểm tra.
2. Tạo thư mục cha nếu cần.
3. Tạo tệp tạm duy nhất trong cùng thư mục với tệp đích.
4. Ghi toàn bộ nội dung vào tệp tạm và kiểm tra lỗi ghi.
5. Khi yêu cầu độ bền cao, yêu cầu hệ điều hành đồng bộ nội dung tệp xuống thiết bị bằng cơ chế thích hợp, chẳng hạn `FileChannel.force`.
6. Di chuyển tệp tạm sang tên đích, yêu cầu `ATOMIC_MOVE` nếu nền tảng hỗ trợ và xử lý trường hợp không hỗ trợ.
7. Khi cần bảo đảm phục hồi qua sự cố mất điện, đánh giá thêm việc đồng bộ thay đổi thư mục và giới hạn riêng của hệ điều hành, hệ thống tệp và thiết bị.

Không phải mọi nhà cung cấp đều hỗ trợ `ATOMIC_MOVE`. Tính nguyên tử có thể không khả dụng khi nguồn và đích nằm trên các hệ thống tệp khác nhau. Ngay cả khi đổi tên nguyên tử thành công, điều đó cũng không tự chứng minh dữ liệu đã được ghi bền vững xuống thiết bị. Cần phân biệt:

- **Tính toàn vẹn của nội dung:** dữ liệu đọc lại có đúng với dữ liệu dự kiến hay không.
- **Tính nguyên tử của cập nhật:** người đọc có thể quan sát trạng thái ghi dở hay không.
- **Độ bền sau sự cố:** dữ liệu và tên tệp có còn sau khi tiến trình, hệ điều hành hoặc thiết bị gặp sự cố hay không.
- **Khả năng khôi phục:** ứng dụng có thể phát hiện trạng thái không hoàn chỉnh và phục hồi từ bản sao hoặc nhật ký hay không.

Sao lưu cũng cần được thiết kế ở cấp ứng dụng và vận hành. Một thư mục `backups` trên cùng thiết bị có thể giúp xử lý một số lỗi thao tác, nhưng không bảo vệ đầy đủ trước hỏng thiết bị hoặc sự cố ảnh hưởng toàn bộ phân vùng. Bản sao lưu cần có chính sách vị trí, lịch chạy, kiểm tra tính toàn vẹn và thử phục hồi định kỳ.

## 11. Ví dụ tổng hợp: chuẩn bị thư mục và liệt kê bản ghi

Ví dụ sau gom các thao tác cơ bản vào một đoạn chương trình. Chương trình nhận thư mục gốc từ cấu hình, tạo thư mục lưu bản ghi, ghi một tệp mới bằng UTF-8 và liệt kê các tệp JSON trực tiếp trong thư mục.

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;
    import java.util.stream.Stream;

    public class FileCatalogExample {
        public static void main(String[] args) throws IOException {
            Path storageRoot = Path.of("application-data")
                .toAbsolutePath()
                .normalize();

            Path recordsDirectory = storageRoot.resolve("records");
            Files.createDirectories(recordsDirectory);

            String recordId = "customer-001";
            Path recordPath = recordsDirectory.resolve(recordId + ".json");
            String json = "{\"id\":\"customer-001\",\"active\":true}";

            Files.writeString(
                recordPath,
                json,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );

            try (Stream<Path> entries = Files.list(recordsDirectory)) {
                entries
                    .filter(path ->
                        Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
                    .filter(path ->
                        path.getFileName().toString().endsWith(".json"))
                    .sorted()
                    .forEach(System.out::println);
            }
        }
    }

Đoạn mã minh họa các thao tác nền tảng, chưa phải một bộ lưu trữ hoàn chỉnh. Trong ứng dụng thực tế, ID phải được xác thực trước khi tạo tên tệp; lỗi trùng tên cần được xử lý theo nghiệp vụ; thao tác cập nhật cần có chiến lược tránh ghi dở; và dữ liệu quan trọng cần cơ chế kiểm tra toàn vẹn, đồng bộ, sao lưu và khôi phục tương ứng.

## 12. Những nguyên tắc cần ghi nhớ

- Dùng `Path` để biểu diễn và kết hợp đường dẫn; tránh tự nối chuỗi bằng dấu phân cách của một hệ điều hành cụ thể.
- Phân biệt đường dẫn tương đối với tuyệt đối. Thư mục làm việc có thể thay đổi theo cách khởi chạy ứng dụng.
- `normalize()` chỉ chuẩn hóa các thành phần tên; nó không xác minh đối tượng tồn tại và không tự giải quyết symbolic link.
- Dùng `Files.createDirectories()` khi cần tạo cả cây thư mục cha.
- Chọn tùy chọn mở tệp có chủ đích. `CREATE_NEW` giúp tránh ghi đè khi tạo mới; `TRUNCATE_EXISTING` có thể xóa nội dung cũ.
- Đóng stream và các tài nguyên hệ thống bằng try-with-resources.
- Không dựa vào thứ tự liệt kê mặc định của thư mục.
- Xem thuộc tính tệp là thông tin tại một thời điểm; trạng thái có thể thay đổi ngay sau khi đọc.
- Thực hiện thao tác và xử lý lỗi thay vì dựa vào kiểm tra trước như một lời bảo đảm.
- Kiểm tra đầu vào đường dẫn, symbolic link và ranh giới thư mục gốc khi có dữ liệu không tin cậy.
- Phân biệt việc ghi thành công, tính nguyên tử, độ bền sau sự cố và khả năng khôi phục.

Khi nắm vững tệp, thư mục, mục thư mục và đường dẫn, người học có nền tảng để xây dựng cấu trúc lưu trữ Java dễ triển khai và bảo trì. Đây cũng là bước đầu để thiết kế các quy trình ghi nguyên tử, đồng bộ dữ liệu, khóa giữa nhiều tiến trình, kiểm soát toàn vẹn và khôi phục sự cố.
