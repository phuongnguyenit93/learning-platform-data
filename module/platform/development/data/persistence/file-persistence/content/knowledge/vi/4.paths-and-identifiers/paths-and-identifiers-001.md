# Phân biệt đường dẫn tuyệt đối và đường dẫn tương đối

Khi ứng dụng Java đọc hoặc ghi một tệp, chương trình phải xác định tệp đó nằm ở đâu. Một đường dẫn có thể mô tả vị trí bắt đầu từ gốc của hệ thống tệp, hoặc mô tả vị trí dựa trên một thư mục tham chiếu. Hai cách biểu diễn này tương ứng với **đường dẫn tuyệt đối** và **đường dẫn tương đối**.

Việc chọn đúng loại đường dẫn ảnh hưởng trực tiếp đến khả năng triển khai ứng dụng trên nhiều máy, cách cấu hình thư mục dữ liệu, khả năng di chuyển dữ liệu và mức độ an toàn khi xử lý tên tệp do bên ngoài cung cấp. Trong Java, nên biểu diễn đường dẫn bằng `Path` của NIO.2 và dùng `Files` để thao tác với hệ thống tệp.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa đường dẫn tuyệt đối và đường dẫn tương đối.
- Xác định thư mục tham chiếu khi Java phân giải một đường dẫn tương đối.
- Tạo và kết hợp đường dẫn bằng `Path.of`, `resolve` và `toAbsolutePath`.
- Phân biệt chuẩn hóa cú pháp với việc lấy đường dẫn thực tế bằng `normalize` và `toRealPath`.
- Chọn cách lưu cấu hình đường dẫn phù hợp cho ứng dụng chạy ở nhiều môi trường.
- Tránh các lỗi phổ biến khi phân giải đường dẫn, đặc biệt là ghi nhầm vị trí và truy cập vượt khỏi thư mục dữ liệu.

## 1. Đường dẫn dùng để làm gì?

Hệ thống tệp tổ chức các đối tượng theo tên và thư mục. Đường dẫn là chuỗi thành phần tên mà hệ điều hành hoặc nhà cung cấp hệ thống tệp dùng để tìm một đối tượng. Ví dụ, một ứng dụng có thể lưu bản ghi tại:

    application-data/
      records/
        customer-001.json

Để truy cập tệp `customer-001.json`, chương trình cần biểu diễn đường đi qua thư mục `application-data` và `records`, sau đó đến tên tệp. Đường dẫn có thể được ghi dưới dạng tương đối hoặc tuyệt đối tùy mục đích.

Đường dẫn chỉ mô tả cách định vị. Nó không nhất thiết là định danh ổn định của dữ liệu và cũng không chứng minh đối tượng đã tồn tại. Có thể tạo một đối tượng `Path` cho tệp chưa được tạo; lỗi chỉ xuất hiện khi thực hiện thao tác hệ thống tệp cần đối tượng đó.

Trong Java, `Path` thuộc gói `java.nio.file`. Nó biểu diễn đường dẫn theo quy tắc của một `FileSystem` cụ thể. Lớp tiện ích `Files` thực hiện các thao tác như tạo thư mục, đọc thuộc tính, đọc hoặc ghi nội dung và liệt kê thư mục.

## 2. Đường dẫn tuyệt đối

Đường dẫn tuyệt đối (absolute path) mô tả vị trí từ gốc của không gian tên hệ thống tệp mà nhà cung cấp sử dụng. Khi đã biết đường dẫn tuyệt đối, việc phân giải nó không cần dựa vào thư mục làm việc hiện tại của tiến trình.

Ví dụ:

| Hệ điều hành hoặc môi trường | Ví dụ đường dẫn tuyệt đối |
| --- | --- |
| Linux | `/var/lib/my-app/records/customer-001.json` |
| macOS | `/Users/appuser/Library/Application Support/MyApp/records/customer-001.json` |
| Windows | `D:\MyApp\data\records\customer-001.json` |
| Windows, đường dẫn UNC | `\\fileserver\shared\my-app\records\customer-001.json` |

Đường dẫn tuyệt đối thường thích hợp khi:

- Quản trị viên hoặc môi trường triển khai cấu hình rõ thư mục lưu dữ liệu.
- Ứng dụng chạy như dịch vụ và cần lưu dữ liệu ở một vị trí ổn định bên ngoài thư mục cài đặt.
- Công cụ vận hành cần hiển thị chính xác vị trí tệp đang được xử lý.
- Một tác vụ cần làm việc với một vị trí đã được xác định từ cấu hình hệ thống.

Tuy nhiên, đường dẫn tuyệt đối có thể gắn với một máy hoặc một cách triển khai cụ thể. Ví dụ, `D:\MyApp\data` không tồn tại trên máy Linux; `/var/lib/my-app` có thể không có quyền ghi trong tài khoản chạy ứng dụng. Vì vậy, không nên ghi cứng đường dẫn tuyệt đối vào mã nguồn nếu ứng dụng cần chạy ở nhiều môi trường.

### 2.1. Gốc đường dẫn phụ thuộc hệ thống tệp

Trên hệ thống kiểu Unix, đường dẫn tuyệt đối thường bắt đầu bằng `/`. Trên Windows, đường dẫn có thể bắt đầu bằng ký tự ổ đĩa như `C:\` hoặc bằng đường dẫn mạng UNC. Một số dạng đường dẫn Windows có ý nghĩa riêng:

- `C:\data\records` là đường dẫn tuyệt đối có gốc ổ đĩa `C:`.
- `C:data\records` là đường dẫn tương đối theo thư mục hiện hành của ổ đĩa `C:`, không tương đương với `C:\data\records`.
- `\data\records` bắt đầu từ gốc của ổ đĩa hiện hành, nhưng không chỉ rõ ký tự ổ đĩa.

Những khác biệt này là lý do không nên tự kiểm tra đường dẫn bằng cách nhìn vào ký tự đầu tiên hoặc tự ghép chuỗi. Hãy để `Path` và nhà cung cấp hệ thống tệp xử lý cú pháp phù hợp.

## 3. Đường dẫn tương đối

Đường dẫn tương đối (relative path) mô tả vị trí dựa trên một thư mục tham chiếu. Bản thân đường dẫn không chỉ ra đầy đủ vị trí trên hệ thống tệp. Muốn tìm đối tượng, chương trình phải kết hợp nó với một đường dẫn gốc hoặc một thư mục làm việc.

Ví dụ:

    records/customer-001.json

Nếu thư mục tham chiếu là `/opt/my-app/data`, đường dẫn tương đối trên được phân giải thành:

    /opt/my-app/data/records/customer-001.json

Nếu thư mục tham chiếu là `/srv/my-app/storage`, cùng chuỗi tương đối sẽ chỉ đến:

    /srv/my-app/storage/records/customer-001.json

Như vậy, một đường dẫn tương đối có thể được tái sử dụng trong nhiều môi trường. Chỉ cần thay đổi thư mục gốc cấu hình, ứng dụng có thể chuyển toàn bộ vùng dữ liệu sang vị trí khác mà không phải sửa từng đường dẫn con.

Đường dẫn tương đối thường phù hợp khi:

- Đường dẫn là thành phần con của một thư mục dữ liệu do ứng dụng quản lý.
- Cấu trúc dữ liệu cần được di chuyển cùng nhau giữa máy phát triển, máy kiểm thử và máy triển khai.
- Một gói dữ liệu hoặc thư mục dự án cần giữ cấu trúc bên trong khi được chuyển sang vị trí mới.
- Mã nguồn cần tránh phụ thuộc vào một ổ đĩa hoặc thư mục cố định.

Điểm quan trọng là phải xác định rõ thư mục tham chiếu. Nếu không, cùng một đường dẫn tương đối có thể dẫn đến các vị trí khác nhau tùy cách khởi chạy chương trình.

## 4. Thư mục làm việc hiện tại

Khi một chương trình Java nhận đường dẫn tương đối và chuyển nó thành tuyệt đối bằng `Path.toAbsolutePath()`, nhà cung cấp hệ thống tệp mặc định thường sử dụng thư mục làm việc hiện tại của tiến trình làm điểm bắt đầu.

Thư mục làm việc hiện tại (current working directory) là thư mục mà tiến trình xem như vị trí làm việc mặc định. Nó thường được thiết lập bởi môi trường khởi chạy, không phải mặc nhiên là thư mục chứa mã nguồn hoặc tệp JAR.

Ví dụ, chương trình có:

    Path config = Path.of("config", "app.properties");
    System.out.println(config.toAbsolutePath());

Nếu tiến trình được khởi chạy với thư mục làm việc `/opt/my-app`, kết quả có thể là:

    /opt/my-app/config/app.properties

Nếu cùng chương trình được khởi chạy với thư mục làm việc `/srv/service`, kết quả có thể là:

    /srv/service/config/app.properties

Các trường hợp có thể làm thư mục làm việc khác nhau:

- Chạy từ terminal đang đứng ở một thư mục khác.
- Chạy từ IDE với cấu hình working directory riêng.
- Chạy bằng dịch vụ hệ thống, tác vụ định kỳ hoặc script triển khai.
- Chạy trong container với `WORKDIR` hoặc thư mục khởi chạy khác.
- Chạy qua công cụ quản lý tiến trình thiết lập thư mục làm việc riêng.

Vì vậy, đường dẫn như `data/records` không có một vị trí cố định nếu chưa xác định thư mục tham chiếu. Khi ứng dụng cần vị trí lưu trữ bền vững, hãy cấu hình thư mục gốc rõ ràng thay vì dựa ngầm vào thư mục làm việc.

## 5. Biểu diễn và phân giải đường dẫn bằng Java Path

### 5.1. Tạo Path

Từ Java 11, có thể tạo đường dẫn bằng `Path.of`. Với các phiên bản Java cũ hơn, dùng `Paths.get`.

    import java.nio.file.Path;

    Path absolute = Path.of("/var/lib/my-app/data");
    Path relative = Path.of("data", "records", "customer-001.json");

    System.out.println(absolute.isAbsolute()); // true trên hệ thống tệp Unix mặc định
    System.out.println(relative.isAbsolute()); // false

Các đối số riêng biệt của `Path.of` được ghép theo quy tắc của nhà cung cấp hệ thống tệp mặc định. Cách này rõ ràng và di động hơn việc tự nối chuỗi bằng dấu `/` hoặc `\`.

Không nên dựa vào một ví dụ đường dẫn của hệ điều hành khác rồi giả định nó có cùng ý nghĩa trên máy hiện tại. Một chuỗi có thể được xem là đường dẫn tuyệt đối trên hệ thống này nhưng lại là đường dẫn tương đối hoặc không hợp lệ trên hệ thống khác.

### 5.2. Kiểm tra đường dẫn có tuyệt đối hay không

Phương thức `Path.isAbsolute()` cho biết đường dẫn có được xem là tuyệt đối theo nhà cung cấp hiện tại hay không:

    Path configured = Path.of("data", "records");

    if (configured.isAbsolute()) {
        System.out.println("Đường dẫn cấu hình là tuyệt đối");
    } else {
        System.out.println("Đường dẫn cấu hình là tương đối");
    }

`isAbsolute()` chỉ phân loại cách biểu diễn. Nó không kiểm tra tệp có tồn tại, có thể đọc hoặc có thể ghi hay không.

### 5.3. Chuyển đường dẫn tương đối thành tuyệt đối

`toAbsolutePath()` tạo một đường dẫn tuyệt đối dựa trên thư mục mặc định của nhà cung cấp. Ví dụ:

    Path relative = Path.of("data", "records");
    Path absolute = relative.toAbsolutePath();

    System.out.println("Đầu vào: " + relative);
    System.out.println("Tuyệt đối: " + absolute);

Phương thức này không tạo thư mục và không yêu cầu đường dẫn đích đã tồn tại. Nó chỉ chuyển cách biểu diễn sang dạng tuyệt đối theo thư mục làm việc hiện tại.

Nếu ứng dụng có thư mục gốc riêng trong cấu hình, nên dùng thư mục gốc đó để phân giải thay vì dùng `toAbsolutePath()` trên mọi đường dẫn tương đối. Cách này giúp hành vi của ứng dụng không thay đổi khi người vận hành khởi chạy tiến trình từ thư mục khác.

### 5.4. Kết hợp đường dẫn với resolve

`resolve` ghép một đường dẫn con vào một đường dẫn gốc:

    Path storageRoot = Path.of("/var/lib/my-app");
    Path recordsDirectory = storageRoot.resolve("records");
    Path recordFile = recordsDirectory.resolve("customer-001.json");

    System.out.println(recordFile);

Với thư mục gốc `/var/lib/my-app`, kết quả là `/var/lib/my-app/records/customer-001.json`.

Nếu đối số truyền vào `resolve` là một đường dẫn tuyệt đối theo nhà cung cấp, kết quả sẽ là chính đường dẫn tuyệt đối đó. Ví dụ:

    Path root = Path.of("/var/lib/my-app");
    Path supplied = Path.of("/tmp/other.json");
    Path result = root.resolve(supplied);

    System.out.println(result); // /tmp/other.json trên hệ thống Unix

Do đó, không được cho rằng `resolve` tự động giữ mọi đầu vào bên trong thư mục gốc. Nếu thành phần con đến từ cấu hình hoặc đầu vào bên ngoài, ứng dụng cần xác thực ranh giới đường dẫn.

### 5.5. Phân giải tương đối bằng relativize

`relativize` tạo đường dẫn tương đối từ một đường dẫn gốc đến đường dẫn đích, khi hai đường dẫn tương thích:

    Path root = Path.of("/var/lib/my-app");
    Path target = Path.of("/var/lib/my-app/records/customer-001.json");

    Path relative = root.relativize(target);
    System.out.println(relative); // records/customer-001.json

Phương thức này hữu ích khi cần lưu một vị trí tương đối bên trong một vùng dữ liệu, ví dụ trong manifest hoặc tệp mô tả backup. Hai đường dẫn phải thuộc cùng nhà cung cấp và có gốc tương thích; nếu không, phép tính có thể thất bại.

Không nên nhầm `relativize` với việc xác minh quyền truy cập. Kết quả chỉ là cách biểu diễn đường đi tương đối theo các thành phần tên.

## 6. Chuẩn hóa đường dẫn và đường dẫn thực tế

Đường dẫn có thể chứa các thành phần đặc biệt như `.` và `..`. Java cung cấp hai thao tác thường gặp là `normalize()` và `toRealPath()`, nhưng chúng có ý nghĩa khác nhau.

### 6.1. normalize chỉ xử lý cú pháp

`normalize()` loại bỏ các thành phần dư thừa và rút gọn các cặp thành phần có thể triệt tiêu theo quy tắc đường dẫn:

    Path path = Path.of("data", "records", ".", "2026", "..", "12");
    Path normalized = path.normalize();

    System.out.println(normalized); // data/records/12

Đây là phép biến đổi từ vựng trên các thành phần tên. Nó không truy cập hệ thống tệp để kiểm tra đối tượng tồn tại và không tự phân giải symbolic link.

Ví dụ, nếu `data/records/2026` là symbolic link trỏ đến một vị trí khác, việc rút gọn `2026/..` theo cú pháp có thể không mô tả cùng đường đi vật lý như khi hệ thống đi qua liên kết. Vì thế, `normalize()` hữu ích để làm sạch cách biểu diễn nhưng không đủ để xác minh ranh giới bảo mật.

### 6.2. toRealPath truy vấn hệ thống tệp

`toRealPath()` lấy đường dẫn thực tế của một đối tượng đã tồn tại. Theo mặc định, thao tác thường phân giải symbolic link và kiểm tra đối tượng thông qua hệ thống tệp:

    Path requested = Path.of("data", "records", "customer-001.json");
    Path real = requested.toRealPath();

Phương thức có thể ném `IOException` nếu đối tượng không tồn tại hoặc không thể truy cập. Có thể truyền `LinkOption.NOFOLLOW_LINKS` khi cần không đi theo symbolic link theo quy tắc của nhà cung cấp, nhưng cần hiểu chính xác hành vi của hệ thống tệp đang dùng.

`toRealPath()` hữu ích khi cần kiểm tra vị trí thực tế của một tệp đã tồn tại. Nó không thể thay thế việc xác thực đường dẫn mới chưa được tạo và cũng không loại bỏ mọi rủi ro khi một tiến trình khác có thể thay đổi thư mục hoặc liên kết sau thời điểm kiểm tra.

### 6.3. So sánh ba thao tác

| Thao tác | Mục đích | Truy cập hệ thống tệp? | Đòi hỏi đích tồn tại? |
| --- | --- | --- | --- |
| `toAbsolutePath()` | Chuyển đường dẫn tương đối thành tuyệt đối theo thư mục làm việc | Có thể cần thông tin thư mục mặc định của nhà cung cấp | Không |
| `normalize()` | Rút gọn các thành phần cú pháp như `.` và `..` | Không | Không |
| `toRealPath()` | Lấy đường dẫn thực tế và xử lý liên kết theo tùy chọn | Có | Thông thường có |

Chọn đúng thao tác giúp tránh nhầm lẫn giữa “đường dẫn có dạng tuyệt đối”, “đường dẫn đã được rút gọn” và “đường dẫn đã được xác minh với hệ thống tệp”.

## 7. Đường dẫn không phải là định danh bản ghi

Trong hệ thống lưu trữ, cần phân biệt **vị trí** với **định danh dữ liệu**.

- Đường dẫn cho biết nơi ứng dụng tìm một đối tượng tại thời điểm hiện tại.
- Định danh bản ghi (record ID) cho biết bản ghi nào trong mô hình nghiệp vụ.

Ví dụ, bản ghi khách hàng có ID `customer-001` có thể đang được lưu tại:

    /var/lib/my-app/records/customer-001.json

Khi chuyển ứng dụng sang máy khác, cùng bản ghi có thể nằm ở:

    E:\ServiceData\MyApp\records\customer-001.json

ID `customer-001` vẫn có thể giữ nguyên dù đường dẫn thay đổi. Nếu dùng đường dẫn tuyệt đối làm định danh bản ghi, thao tác di chuyển thư mục có thể làm hỏng tham chiếu đã lưu trong cấu hình, nhật ký hoặc dữ liệu liên quan.

Một thiết kế thường dùng là:

1. Cấu hình một thư mục gốc lưu trữ.
2. Xác định ID bản ghi theo quy tắc nghiệp vụ.
3. Tạo đường dẫn con từ thư mục gốc và ID đã được kiểm tra.
4. Lưu ID trong quan hệ nghiệp vụ; chỉ lưu đường dẫn khi thật sự cần lưu vị trí vật lý hoặc vị trí tương đối trong một gói dữ liệu.

Ví dụ:

    Path storageRoot = configuredStoragePath.toAbsolutePath().normalize();
    String recordId = "customer-001";
    Path recordFile = storageRoot
        .resolve("records")
        .resolve(recordId + ".json");

Đoạn mã này giả định `recordId` đã được kiểm tra theo quy tắc định danh của ứng dụng. Không nên nối trực tiếp dữ liệu nhập tự do vào đường dẫn.

## 8. Chọn đường dẫn cho ứng dụng lưu trữ dữ liệu bền vững

Một ứng dụng ghi dữ liệu xuống tệp thường cần vị trí lưu trữ tồn tại qua nhiều lần khởi động. Cách tổ chức tốt là cấu hình thư mục gốc một lần, sau đó xây dựng các đường dẫn con từ gốc đó.

### 8.1. Cấu hình thư mục gốc

Thư mục gốc có thể được cung cấp qua tệp cấu hình, tham số dòng lệnh, biến môi trường hoặc cấu hình của môi trường triển khai. Ví dụ:

    APP_DATA_DIR=/var/lib/my-app

Trong Java:

    String configured = System.getenv("APP_DATA_DIR");
    if (configured == null || configured.isBlank()) {
        throw new IllegalStateException("Thiếu cấu hình APP_DATA_DIR");
    }

    Path configuredPath = Path.of(configured);
    if (!configuredPath.isAbsolute()) {
        throw new IllegalStateException(
            "APP_DATA_DIR phải là đường dẫn tuyệt đối"
        );
    }
    Path storageRoot = configuredPath.normalize();

Không nên âm thầm dùng thư mục làm việc làm vị trí lưu dữ liệu quan trọng khi cấu hình bị thiếu. Nếu không xác định được thư mục gốc, ứng dụng nên báo lỗi cấu hình rõ ràng để tránh ghi nhầm vào một thư mục khác. Nếu hệ thống chủ động cho phép cấu hình tương đối, tài liệu triển khai phải nêu rõ thư mục tham chiếu; không để ý nghĩa của cấu hình phụ thuộc ngầm vào nơi tiến trình được khởi chạy.

### 8.2. Tạo thư mục con từ gốc

Sau khi xác định thư mục gốc, tạo các đường dẫn con bằng `resolve`:

    Path recordsDirectory = storageRoot.resolve("records");
    Path temporaryDirectory = storageRoot.resolve("temporary");
    Path backupsDirectory = storageRoot.resolve("backups");

    Files.createDirectories(recordsDirectory);
    Files.createDirectories(temporaryDirectory);
    Files.createDirectories(backupsDirectory);

`Files.createDirectories` tạo cả các thư mục cha còn thiếu. Nếu thư mục đã tồn tại và là thư mục phù hợp, thao tác có thể tiếp tục mà không cần tạo lại.

### 8.3. Khi nào nên lưu đường dẫn tương đối?

Đường dẫn tương đối phù hợp để mô tả vị trí bên trong một gốc đã biết. Ví dụ, manifest backup có thể lưu `records/customer-001.json` thay vì ghi cứng đường dẫn tuyệt đối của máy tạo backup. Khi khôi phục sang máy khác, ứng dụng kết hợp đường dẫn tương đối này với thư mục gốc đích.

Điều kiện quan trọng là ứng dụng phải xác định và kiểm tra thư mục gốc trước khi sử dụng đường dẫn tương đối. Không được lấy một đường dẫn tương đối từ dữ liệu không tin cậy rồi ghép vào một thư mục bất kỳ mà không xác thực.

### 8.4. Khi nào cần đường dẫn tuyệt đối?

Đường dẫn tuyệt đối hữu ích ở ranh giới vận hành, chẳng hạn sau khi đọc cấu hình, ứng dụng chuyển thư mục gốc sang dạng tuyệt đối để log, kiểm tra quyền hoặc truyền cho một thành phần cần vị trí cụ thể. Điều này không có nghĩa mọi đường dẫn con phải được lưu cố định ở dạng tuyệt đối.

Một quy ước thực tế là:

- Cấu hình môi trường xác định một thư mục gốc.
- Ứng dụng chuyển gốc thành tuyệt đối và chuẩn hóa khi khởi tạo.
- Logic nghiệp vụ làm việc với ID bản ghi.
- Lớp lưu trữ tạo `Path` con từ gốc đã cấu hình.
- Tệp manifest hoặc gói backup dùng đường dẫn tương đối trong phạm vi gốc của gói.

## 9. An toàn khi phân giải đường dẫn

Nếu tên tệp hoặc thành phần đường dẫn đến từ người dùng, tệp nhập vào hoặc dữ liệu bên ngoài, ứng dụng phải ngăn đầu vào thoát khỏi vùng lưu trữ được phép. Lỗi này thường được gọi là path traversal.

### 9.1. Kiểm tra ranh giới bằng startsWith

Một bước kiểm tra từ vựng cơ bản:

    Path root = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path candidate = root
        .resolve(untrustedRelativePath)
        .normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Đường dẫn nằm ngoài thư mục dữ liệu");
    }

`startsWith(Path)` so sánh theo thành phần đường dẫn. Cách này chính xác hơn việc dùng `String.startsWith`, vốn có thể nhầm `/data/app-backup` là thư mục con của `/data/app`.

Ví dụ, với gốc `/data/app`, đường dẫn `/data/app/records/a.json` nằm bên dưới gốc; `/data/application-secret/a.json` thì không.

### 9.2. Không bỏ qua symbolic link

Kiểm tra `normalize()` và `startsWith()` chỉ kiểm tra cách biểu diễn. Một thư mục con bên trong gốc có thể là symbolic link trỏ ra ngoài. Khi đó, đường dẫn nhìn trên chuỗi có thể nằm dưới gốc nhưng đối tượng thực tế ở vị trí khác.

Với đường dẫn đã tồn tại, có thể lấy đường dẫn thực tế bằng `toRealPath()` rồi kiểm tra nó vẫn nằm trong vùng được phép. Với tệp mới, cần kiểm tra thư mục cha thực tế và kiểm soát quyền thay đổi cây thư mục.

Nếu một tiến trình không tin cậy có thể thay thế thư mục hoặc symbolic link giữa lúc kiểm tra và lúc mở tệp, vẫn có nguy cơ cạnh tranh thời gian (time-of-check to time-of-use). Trong tình huống nhạy cảm, cần thiết kế quyền hệ thống tệp và thao tác mở tương đối với thư mục an toàn phù hợp nền tảng; một phép kiểm tra chuỗi đơn lẻ không đủ tạo thành ranh giới bảo mật.

### 9.3. Xác thực tên thay vì nhận đường dẫn tùy ý

Đối với bản ghi nghiệp vụ, cách an toàn thường là nhận ID theo một định dạng giới hạn, ví dụ chữ cái ASCII, chữ số và dấu gạch nối; sau đó tạo tên tệp từ ID đó. Không dùng trực tiếp một đường dẫn tùy ý do người dùng gửi lên cho thao tác đọc, ghi hoặc xóa.

    if (!recordId.matches("[A-Za-z0-9-]{1,64}")) {
        throw new IllegalArgumentException("ID bản ghi không hợp lệ");
    }

    Path record = recordsDirectory.resolve(recordId + ".json");

Đây là ví dụ quy tắc ID đơn giản; định dạng thực tế phải theo yêu cầu nghiệp vụ. Việc kiểm tra ID giúp tránh các thành phần đường dẫn như `..`, dấu phân cách thư mục hoặc tên không mong muốn.

## 10. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tệp được tạo sai thư mục | Dùng đường dẫn tương đối nhưng không biết working directory | Log thư mục làm việc hoặc dùng thư mục gốc cấu hình rõ ràng |
| Chạy được trên máy phát triển nhưng lỗi khi triển khai | Ghi cứng đường dẫn tuyệt đối hoặc giả định ổ đĩa/thư mục tồn tại | Đưa vị trí dữ liệu vào cấu hình theo môi trường |
| `NoSuchFileException` | Thư mục cha chưa tồn tại hoặc đường dẫn sai | Tạo thư mục cha bằng `Files.createDirectories` và kiểm tra cấu hình |
| `AccessDeniedException` | Tài khoản chạy ứng dụng không có quyền phù hợp | Kiểm tra quyền trên thư mục gốc và các thư mục cha |
| Đường dẫn tương đối đổi vị trí sau khi đổi cách khởi chạy | Working directory thay đổi | Không phụ thuộc working directory cho dữ liệu bền vững |
| Đường dẫn vượt khỏi thư mục gốc | Đầu vào chứa `..`, đường dẫn tuyệt đối hoặc symbolic link | Phân giải, chuẩn hóa, xác minh ranh giới và kiểm soát quyền |
| Hai đường dẫn trông khác nhau nhưng trỏ cùng đối tượng | Khác cách viết, symbolic link hoặc hard link | Dùng `Files.isSameFile` khi cần so sánh đối tượng hiện hữu |

Khi xử lý lỗi, không nên chỉ bắt `IOException` rồi bỏ qua. Ứng dụng phải phân biệt lỗi cấu hình, lỗi quyền, lỗi không gian lưu trữ và lỗi tạm thời để quyết định dừng, thử lại hay báo cho người vận hành.

## 11. Ví dụ hoàn chỉnh: cấu hình gốc và tạo đường dẫn bản ghi

Ví dụ sau nhận thư mục gốc tuyệt đối từ biến môi trường, xác minh kiểu đường dẫn, chuẩn hóa và tạo thư mục lưu bản ghi. ID được kiểm tra trước khi dùng để tạo tên tệp.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;

    public class RecordPaths {
        private final Path storageRoot;
        private final Path recordsDirectory;

        public RecordPaths(String configuredRoot) throws IOException {
            if (configuredRoot == null || configuredRoot.isBlank()) {
                throw new IllegalArgumentException(
                    "Thư mục dữ liệu chưa được cấu hình"
                );
            }

            Path configuredPath = Path.of(configuredRoot);
            if (!configuredPath.isAbsolute()) {
                throw new IllegalArgumentException(
                    "Thư mục dữ liệu phải là đường dẫn tuyệt đối"
                );
            }
            this.storageRoot = configuredPath.normalize();

            this.recordsDirectory = storageRoot.resolve("records");
            Files.createDirectories(recordsDirectory);
        }

        public Path pathFor(String recordId) {
            if (recordId == null
                    || !recordId.matches("[A-Za-z0-9-]{1,64}")) {
                throw new IllegalArgumentException("ID bản ghi không hợp lệ");
            }

            return recordsDirectory.resolve(recordId + ".json");
        }

        public Path getStorageRoot() {
            return storageRoot;
        }

        public static void main(String[] args) throws IOException {
            String configuredRoot = System.getenv("APP_DATA_DIR");
            RecordPaths paths = new RecordPaths(configuredRoot);

            Path record = paths.pathFor("customer-001");
            System.out.println("Thư mục dữ liệu: " + paths.getStorageRoot());
            System.out.println("Tệp bản ghi: " + record);
        }
    }

Trong ví dụ, `storageRoot` được xác định một lần từ cấu hình. Các đường dẫn con được tạo từ gốc đó nên không phụ thuộc vào thư mục mà người vận hành đang đứng khi khởi chạy tiến trình. Phương thức `pathFor` nhận ID bản ghi và tạo đường dẫn tương ứng; nó không nhận một đường dẫn tùy ý từ bên gọi.

Ví dụ này mới giải quyết việc cấu hình và phân giải vị trí. Khi ghi bản ghi quan trọng, lớp lưu trữ vẫn cần chọn chính sách tạo mới hay cập nhật, ghi tệp tạm, đồng bộ dữ liệu, di chuyển nguyên tử nếu được hỗ trợ, kiểm tra toàn vẹn và phục hồi khi xảy ra sự cố.

## 12. Nguyên tắc lựa chọn và kiểm tra

- Dùng đường dẫn tuyệt đối khi cần một vị trí đầy đủ được cấu hình rõ ràng hoặc cần log vị trí thực tế.
- Dùng đường dẫn tương đối để biểu diễn vị trí con trong một thư mục gốc đã biết, đặc biệt với dữ liệu cần di chuyển cùng nhau.
- Không giả định thư mục làm việc là thư mục chứa mã nguồn hoặc tệp JAR.
- Không ghi cứng đường dẫn tuyệt đối của một máy vào logic nghiệp vụ.
- Dùng `Path.of` hoặc `Paths.get` để tạo đường dẫn; dùng `resolve` để ghép các thành phần.
- Dùng `toAbsolutePath()` để chuyển sang dạng tuyệt đối theo working directory mặc định; dùng `normalize()` để rút gọn cú pháp.
- Dùng `toRealPath()` khi cần xác minh vị trí thực tế của đối tượng đã tồn tại.
- Nhớ rằng `resolve` với một đường dẫn tuyệt đối có thể thay thế đường dẫn gốc.
- Phân biệt vị trí tệp với ID bản ghi. ID nên ổn định ngay cả khi thư mục lưu trữ được di chuyển.
- Xác thực ID và kiểm tra ranh giới thư mục khi xử lý đầu vào bên ngoài.
- Coi symbolic link và thay đổi đồng thời của cây thư mục là một phần của mô hình an toàn.
- Đối với dữ liệu bền vững, cấu hình thư mục gốc rõ ràng và kết hợp việc phân giải đường dẫn với quy trình ghi, đồng bộ, sao lưu và khôi phục.

Hiểu rõ đường dẫn tuyệt đối và tương đối giúp ứng dụng Java hoạt động nhất quán giữa các môi trường triển khai. Khi kết hợp `Path` với một thư mục gốc cấu hình rõ ràng và định danh bản ghi ổn định, hệ thống lưu trữ dễ di chuyển, dễ vận hành và ít có nguy cơ ghi nhầm vị trí hơn.
