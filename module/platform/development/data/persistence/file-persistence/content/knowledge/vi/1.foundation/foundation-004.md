# Phân biệt tệp dữ liệu, tệp cấu hình, tệp xuất và nhật ký ứng dụng

Một ứng dụng Java có thể tạo ra nhiều loại tệp trong suốt quá trình chạy. Nhìn bên ngoài, chúng đều là dữ liệu được lưu trên đĩa và có thể cùng dùng những định dạng quen thuộc như TXT, JSON, CSV hoặc XML. Tuy nhiên, mỗi tệp có một vai trò khác nhau. Tệp lưu trạng thái nghiệp vụ cần được bảo vệ để ứng dụng khôi phục sau khi tắt; tệp cấu hình quyết định cách ứng dụng hoạt động; tệp xuất là sản phẩm được tạo ra để trao đổi hoặc xem báo cáo; còn nhật ký ghi lại diễn biến vận hành để hỗ trợ chẩn đoán.

Phân loại đúng ngay từ đầu giúp chọn cách đặt thư mục, quyền truy cập, cách ghi, chính sách sao lưu và thời hạn lưu phù hợp. Nếu trộn lẫn các vai trò, ứng dụng có thể vô tình ghi đè dữ liệu thật bằng một bản xuất, làm mất thiết lập của người dùng khi cập nhật, hoặc để thông tin bí mật xuất hiện trong nhật ký.

## 1. Bốn loại tệp theo mục đích sử dụng

### Tệp dữ liệu: trạng thái mà ứng dụng phải giữ lại

Tệp dữ liệu chứa thông tin mà ứng dụng quản lý và cần đọc lại ở những lần chạy sau. Đây thường là nơi lưu trạng thái nghiệp vụ hoặc trạng thái nội bộ có ý nghĩa lâu dài, chẳng hạn danh sách sản phẩm, đơn hàng, hồ sơ người dùng, tiến độ học tập hay trạng thái đồng bộ.

Đặc điểm thường gặp:

- Ứng dụng là bên sở hữu và cập nhật nội dung trong suốt vòng đời sử dụng.
- Nội dung có thể thay đổi nhiều lần; các lần ghi phải tránh làm mất bản hợp lệ trước đó khi xảy ra lỗi giữa chừng.
- Ứng dụng cần kiểm tra cấu trúc, kiểu dữ liệu, phiên bản lược đồ và các ràng buộc nghiệp vụ khi đọc.
- Tệp có thể cần sao lưu, khôi phục, kiểm tra tính toàn vẹn và phối hợp truy cập khi nhiều luồng hoặc nhiều tiến trình cùng sử dụng.

Ví dụ, một ứng dụng quản lý kho có thể lưu số lượng hiện tại của từng mặt hàng trong **data/inventory.json**. Nếu ứng dụng tắt đột ngột, lần chạy sau phải khôi phục được số lượng đã xác nhận. Vì vậy, đây là dữ liệu chuẩn của ứng dụng, không phải một báo cáo có thể tạo lại tùy ý.

Khi thiết kế tệp dữ liệu, cần quyết định rõ định dạng và quy tắc phiên bản. JSON dễ đọc và phù hợp với cấu trúc lồng nhau; CSV thuận tiện cho dữ liệu dạng bảng nhưng hạn chế với quan hệ phức tạp; JSON Lines phù hợp khi mỗi dòng là một bản ghi độc lập. Dù chọn định dạng nào, ứng dụng vẫn cần xử lý trường hợp tệp rỗng, thiếu trường, dữ liệu sai kiểu, phiên bản cũ hoặc nội dung bị cắt cụt.

### Tệp cấu hình: các tham số điều khiển hành vi

Tệp cấu hình mô tả ứng dụng nên hoạt động như thế nào trong một môi trường cụ thể. Nội dung thường là đường dẫn thư mục, cổng dịch vụ, giới hạn xử lý, mức ghi log, cờ bật/tắt tính năng hoặc giá trị mặc định có thể thay đổi mà không cần sửa mã nguồn.

Ví dụ, **config/application.properties** có thể chứa:

~~~properties
storage.directory=/var/lib/inventory/data
export.directory=/var/lib/inventory/exports
inventory.low-stock-threshold=5
logging.level=INFO
~~~

Các giá trị này ảnh hưởng đến cách ứng dụng vận hành, nhưng bản thân chúng không phải các đơn hàng hay số lượng tồn kho đã phát sinh. Thay đổi ngưỡng cảnh báo từ 5 thành 8 không có nghĩa là sửa dữ liệu tồn kho.

Một số nguyên tắc quan trọng:

- Phân biệt cấu hình mặc định đi kèm chương trình với cấu hình triển khai hoặc cấu hình do người vận hành chỉnh sửa.
- Xác định thứ tự ưu tiên khi có nhiều nguồn, chẳng hạn mặc định, tệp cấu hình, biến môi trường và tham số dòng lệnh.
- Kiểm tra kiểu, miền giá trị và tính hợp lệ của cấu hình khi khởi động; báo lỗi rõ ràng nếu giá trị bắt buộc bị thiếu hoặc không hợp lệ.
- Không ghi đè cấu hình do người dùng quản lý trong quá trình cập nhật ứng dụng.
- Không lưu mật khẩu, khóa API hoặc thông tin xác thực nhạy cảm dưới dạng văn bản thuần nếu có thể dùng kho bí mật hoặc cơ chế quản lý thông tin xác thực của môi trường. Nếu buộc phải lưu cục bộ, cần giới hạn quyền đọc và có chính sách bảo vệ phù hợp.

Cấu hình có thể được đọc lúc khởi động hoặc nạp lại khi có thay đổi. Nếu hỗ trợ nạp lại, ứng dụng phải xác định thời điểm áp dụng, cách xử lý giá trị không hợp lệ và liệu thao tác thay đổi có cần đồng bộ với các luồng đang chạy hay không.

### Tệp xuất: bản kết quả được tạo ra để sử dụng bên ngoài

Tệp xuất là sản phẩm được sinh từ dữ liệu hoặc trạng thái hiện có nhằm phục vụ con người, hệ thống khác hoặc một quy trình trao đổi. Ví dụ gồm báo cáo doanh thu CSV, danh sách sản phẩm JSON, bảng điểm PDF hoặc bản tổng hợp cuối ngày.

Thông thường, tệp xuất có các đặc điểm:

- Được tạo theo yêu cầu hoặc theo lịch; ứng dụng có thể tạo lại từ dữ liệu nguồn.
- Có thể được tải xuống, gửi cho đối tác hoặc mở bằng công cụ khác.
- Thường là ảnh chụp dữ liệu tại một thời điểm, vì vậy có thể cũ hơn trạng thái hiện tại.
- Có chính sách đặt tên, thời hạn lưu và quyền chia sẻ riêng.

Ví dụ, **exports/inventory-2026-12-09.csv** là bản danh sách tồn kho tại thời điểm xuất. Nếu số lượng hàng thay đổi sau đó, tệp CSV không tự cập nhật. Khi cần số liệu mới, ứng dụng tạo một bản xuất mới.

Không nên xem tệp xuất là nguồn dữ liệu chuẩn duy nhất. Nếu xóa một báo cáo CSV mà ứng dụng có thể tạo lại từ dữ liệu gốc thì đó thường là thao tác dọn dẹp đầu ra. Ngược lại, nếu xóa tệp dữ liệu chuẩn thì có thể mất trạng thái nghiệp vụ không thể tái tạo.

Tệp sao lưu cũng cần được phân biệt với tệp xuất. Tệp xuất thường tối ưu cho việc đọc, chia sẻ hoặc trao đổi; bản sao lưu phải phục vụ khôi phục và cần giữ đủ dữ liệu, cấu trúc, thông tin phiên bản cùng các yếu tố cần thiết để phục hồi. Một báo cáo CSV không mặc nhiên là bản sao lưu hợp lệ.

Khi tạo tệp xuất, nên ghi vào tệp tạm rồi công bố tên tệp hoàn chỉnh sau khi tạo thành công. Cách này giúp người nhận tránh đọc phải một tệp đang được ghi dở. Nếu tên tệp phải duy nhất, có thể thêm thời điểm tạo hoặc mã lần xuất và dùng tùy chọn tạo mới để tránh ghi đè ngoài ý muốn.

### Tệp nhật ký: lịch sử sự kiện phục vụ vận hành

Nhật ký ứng dụng ghi lại những sự kiện xảy ra trong quá trình chạy: ứng dụng khởi động, nạp cấu hình, xử lý yêu cầu, hoàn tất tác vụ, gặp lỗi hoặc kết nối lại với dịch vụ. Nhật ký giúp người phát triển và vận hành tìm hiểu điều gì đã xảy ra, vào thời điểm nào và trong ngữ cảnh nào.

Ví dụ, một dòng log có thể ghi thời gian, mức độ, tên thành phần, mã yêu cầu và thông điệp:

~~~text
2026-12-09T09:15:30+07:00 INFO InventoryService requestId=ab12 Đã cập nhật mặt hàng
~~~

Nhật ký thường được ghi nối tiếp, có mức độ như DEBUG, INFO, WARN và ERROR. Khối lượng log có thể tăng liên tục, vì vậy cần cấu hình xoay vòng tệp, giới hạn dung lượng, thời hạn lưu và nơi tập trung log nếu ứng dụng chạy trên nhiều máy.

Không nên dùng log làm nơi lưu dữ liệu nghiệp vụ chuẩn. Một dòng log có thể bị xoay vòng hoặc xóa theo chính sách lưu trữ; thứ tự và tính đầy đủ của log cũng có thể không đáp ứng yêu cầu giao dịch. Nếu hệ thống cần nhật ký kiểm toán có giá trị chứng minh, phải thiết kế riêng về quyền ghi, chống sửa đổi, đồng bộ thời gian, lưu giữ và truy vết. Log vận hành thông thường không tự động đáp ứng các yêu cầu đó.

Không ghi mật khẩu, token, khóa bí mật hoặc toàn bộ dữ liệu cá nhân vào log. Chỉ ghi những trường cần thiết để chẩn đoán; che hoặc loại bỏ dữ liệu nhạy cảm trước khi ghi.

## 2. So sánh nhanh

| Tiêu chí | Tệp dữ liệu | Tệp cấu hình | Tệp xuất | Tệp nhật ký |
|---|---|---|---|---|
| Mục đích | Giữ trạng thái ứng dụng | Điều khiển hành vi | Trao đổi hoặc trình bày kết quả | Theo dõi hoạt động và lỗi |
| Nguồn tạo nội dung | Tác vụ nghiệp vụ của ứng dụng | Nhà phát triển, người vận hành hoặc người dùng được phép | Chức năng xuất hoặc tác vụ theo lịch | Thành phần chạy của ứng dụng |
| Cách thay đổi | Cập nhật theo nghiệp vụ | Thay khi điều chỉnh môi trường hoặc hành vi | Tạo bản mới theo yêu cầu | Thường ghi nối tiếp |
| Có phải nguồn dữ liệu chuẩn? | Thường có | Không phải dữ liệu nghiệp vụ | Thường không | Không |
| Khi mất tệp | Có thể mất trạng thái và cần khôi phục | Có thể không khởi động hoặc chạy sai cấu hình | Thường có thể tạo lại | Mất dấu vết chẩn đoán trong khoảng thời gian đó |
| Chính sách cần chú ý | Toàn vẹn, ghi an toàn, khóa, sao lưu | Xác thực giá trị, quyền truy cập, bảo vệ bí mật | Định dạng, quyền chia sẻ, thời hạn lưu | Xoay vòng, dung lượng, thời hạn lưu, che dữ liệu nhạy cảm |

Phần mở rộng hoặc định dạng không quyết định vai trò của tệp. Một tệp JSON có thể là dữ liệu chuẩn, cấu hình hoặc bản xuất. Hãy phân loại dựa trên mục đích, chủ sở hữu, vòng đời và cách ứng dụng sử dụng nó.

## 3. Tổ chức thư mục theo vai trò

Một cấu trúc đơn giản cho ứng dụng lưu trữ bằng tệp có thể như sau:

~~~text
inventory-app/
├── config/
│   └── application.properties
├── data/
│   ├── inventory.json
│   └── orders.jsonl
├── exports/
│   └── inventory-2026-12-09.csv
├── logs/
│   └── application.log
└── temp/
~~~

Trong ứng dụng thực tế, thư mục cài đặt chương trình và thư mục dữ liệu người dùng nên có vòng đời riêng. Cập nhật hoặc cài lại chương trình không nên vô tình xóa dữ liệu và cấu hình của người dùng. Với ứng dụng máy chủ, các thư mục dữ liệu, xuất và log thường được đặt trên vùng lưu trữ hoặc volume do môi trường triển khai quản lý.

Trong Java, dùng **Path** để biểu diễn đường dẫn và **Files** để thao tác với hệ thống tệp. Nên xây dựng đường dẫn từ một thư mục gốc đã được cấu hình thay vì rải đường dẫn tuyệt đối trong mã nguồn:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

Path appHome = Paths.get(System.getProperty("user.home"), ".inventory-app");
Path configDir = appHome.resolve("config");
Path dataDir = appHome.resolve("data");
Path exportDir = appHome.resolve("exports");
Path logDir = appHome.resolve("logs");

Files.createDirectories(configDir);
Files.createDirectories(dataDir);
Files.createDirectories(exportDir);
Files.createDirectories(logDir);
~~~

**resolve** giúp ghép các thành phần đường dẫn theo quy tắc của hệ điều hành. **createDirectories** tạo cả các thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đã tồn tại. Trong ứng dụng máy chủ, giá trị **appHome** nên lấy từ cấu hình triển khai hoặc biến môi trường thay vì mặc định dùng thư mục cá nhân.

Nếu một phần đường dẫn đến từ đầu vào bên ngoài, chẳng hạn tên tệp do người dùng nhập, cần kiểm tra để ngăn đường dẫn thoát khỏi thư mục được phép. Có thể chuẩn hóa đường dẫn rồi kiểm tra nó vẫn nằm bên dưới thư mục gốc đã định. Không nối chuỗi đầu vào trực tiếp thành đường dẫn rồi tin rằng nó luôn an toàn.

## 4. Một số thao tác Java theo đúng vai trò

### Đọc cấu hình

Với tệp properties, có thể dùng **Properties** và **Files.newBufferedReader**. Ví dụ sau đọc cấu hình bằng UTF-8:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties loadConfig(Path configFile) throws IOException {
    Properties properties = new Properties();
    try (Reader reader = Files.newBufferedReader(
            configFile, StandardCharsets.UTF_8)) {
        properties.load(reader);
    }
    return properties;
}
~~~

Sau khi đọc, cần chuyển đổi và xác thực từng giá trị trước khi dùng. Ví dụ, cổng mạng phải nằm trong miền hợp lệ; ngưỡng tồn kho không được âm; thư mục lưu trữ phải có thể truy cập. Không nên âm thầm thay mọi lỗi đọc cấu hình bằng một cấu hình rỗng vì điều đó có thể khiến ứng dụng chạy sai mà khó phát hiện.

### Ghi dữ liệu theo cách hạn chế tệp bị ghi dở

Nếu ghi đè trực tiếp lên tệp dữ liệu, thao tác xóa nội dung cũ có thể xảy ra trước khi nội dung mới được ghi đầy đủ. Khi tiến trình bị dừng hoặc máy mất điện ở giữa thao tác, tệp có thể bị rỗng hoặc chỉ còn một phần nội dung.

Một mẫu thường dùng là ghi nội dung mới vào tệp tạm trong cùng thư mục, yêu cầu hệ điều hành đẩy nội dung tệp xuống thiết bị lưu trữ, sau đó đổi tên tệp tạm thành tệp đích:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "tmp-", ".pending");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        moved = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Hệ thống tệp không hỗ trợ đổi tên nguyên tử cho tệp này", e);
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Tệp tạm được tạo trong cùng thư mục để tăng khả năng thao tác đổi tên diễn ra trên cùng hệ thống tệp. **force(true)** yêu cầu ghi nội dung và metadata của tệp qua bộ đệm xuống thiết bị lưu trữ. **ATOMIC_MOVE** yêu cầu thao tác đổi tên nguyên tử; nếu hệ thống tệp không hỗ trợ, ví dụ trên báo lỗi để bên gọi quyết định cách xử lý.

Đổi tên nguyên tử và độ bền sau sự cố là hai thuộc tính liên quan nhưng không đồng nhất. Hành vi thay thế khi tệp đích đã tồn tại có thể phụ thuộc nhà cung cấp hệ thống tệp; việc đồng bộ metadata thư mục sau khi đổi tên cũng không có API Java di động thống nhất cho mọi nền tảng. Ứng dụng cần kiểm thử trên hệ thống tệp triển khai thực tế và không nên xem một lệnh **force** là bảo đảm tuyệt đối trước mọi loại lỗi phần cứng.

Mẫu này cũng chưa giải quyết việc hai tiến trình cùng cập nhật một tệp. Khi có nhiều bên ghi, cần thêm cơ chế khóa hoặc thiết kế một tiến trình chịu trách nhiệm ghi, đồng thời xác định cách tránh cập nhật dựa trên phiên bản dữ liệu cũ.

### Tạo tệp xuất

Tệp xuất thường được tạo thành một bản mới. Có thể dùng **Files.newBufferedWriter** với **CREATE_NEW** để tránh ghi đè lên bản xuất đã tồn tại:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void createExport(Path exportFile) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            exportFile,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writer.write("sku,name,quantity");
        writer.newLine();
        writer.write("P-001,Keyboard,25");
        writer.newLine();
    }
}
~~~

Ví dụ minh họa cách tạo tệp và ghi văn bản; chức năng xuất CSV hoàn chỉnh còn phải xử lý dấu phẩy, dấu ngoặc kép và ký tự xuống dòng bên trong giá trị trường. Với tệp lớn hoặc được người khác đọc ngay khi tạo, hãy ghi ra tệp tạm rồi công bố tệp hoàn chỉnh sau khi đóng writer thành công.

### Ghi nhật ký

Trong ứng dụng Java, nên dùng thư viện logging như **java.util.logging**, **SLF4J** kết hợp với backend phù hợp, hoặc cơ chế logging do nền tảng triển khai cung cấp. Ví dụ tối giản với API có sẵn của JDK:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

class InventoryService {
    private static final Logger LOGGER =
            Logger.getLogger(InventoryService.class.getName());

    void updateInventory(String sku) {
        LOGGER.info("Bắt đầu cập nhật mặt hàng: " + sku);
        try {
            // Thực hiện cập nhật dữ liệu.
        } catch (RuntimeException e) {
            LOGGER.log(Level.SEVERE,
                    "Không thể cập nhật mặt hàng: " + sku, e);
            throw e;
        }
    }
}
~~~

Trong hệ thống thực tế, cần cấu hình handler, định dạng, mức log và xoay vòng tệp phù hợp. Tránh tự tạo nhiều luồng ghi log vào cùng một tệp bằng các lệnh ghi tệp rời rạc; thư viện logging giúp quản lý định dạng và đồng bộ tốt hơn. Mã mặt hàng trong ví dụ chỉ phù hợp khi nó không phải dữ liệu nhạy cảm trong bối cảnh ứng dụng.

## 5. Luồng xử lý một tệp nhập và một tệp xuất

Một tệp người dùng tải lên ban đầu chưa phải dữ liệu chuẩn của ứng dụng. Nên coi nó là đầu vào cần kiểm tra:

1. Lưu tệp vào vùng tạm hoặc thư mục nhập riêng, giới hạn kích thước và loại tệp được chấp nhận.
2. Đọc bằng encoding và định dạng đã xác định; kiểm tra cấu trúc, kiểu dữ liệu và các quy tắc nghiệp vụ.
3. Báo rõ các dòng hoặc bản ghi không hợp lệ; không âm thầm bỏ qua lỗi nếu điều đó làm thay đổi ý nghĩa dữ liệu.
4. Chỉ sau khi xác thực thành công mới áp dụng vào dữ liệu chuẩn bằng một quy trình ghi có thể khôi phục.
5. Lưu lại thông tin lần nhập cần thiết để truy vết, nhưng tránh đưa toàn bộ nội dung nhạy cảm vào log.

Ở chiều ngược lại, chức năng xuất đọc dữ liệu chuẩn, tạo một bản kết quả theo định dạng yêu cầu và lưu vào thư mục xuất. Việc tạo hoặc xóa bản xuất không nên làm thay đổi dữ liệu chuẩn.

## 6. Những nhầm lẫn thường gặp

- **Dùng một tệp cho mọi mục đích:** cấu hình, dữ liệu và log có quy tắc ghi và quyền truy cập khác nhau. Tách vai trò giúp kiểm soát từng loại.
- **Coi bản xuất là dữ liệu gốc:** báo cáo có thể cũ, thiếu trường hoặc đã được định dạng cho người đọc. Muốn cập nhật trạng thái phải qua quy trình nhập có xác thực.
- **Đặt cấu hình trong thư mục dữ liệu rồi ghi đè khi khởi động:** việc khởi động ứng dụng không nên tự xóa thiết lập người dùng.
- **Ghi log mọi thứ:** log quá nhiều gây tốn dung lượng; log chứa bí mật hoặc dữ liệu cá nhân tạo rủi ro khi chia sẻ và lưu trữ.
- **Dùng phần mở rộng để suy ra mục đích:** JSON không mặc nhiên là dữ liệu chuẩn và CSV không mặc nhiên là bản xuất.
- **Dùng đường dẫn tương đối mà không xác định thư mục làm việc:** cùng một đường dẫn có thể trỏ tới vị trí khác nhau khi chạy từ IDE, dịch vụ hệ thống hoặc tác vụ định kỳ.
- **Xóa thư mục theo mẫu quá rộng:** thao tác dọn dẹp cần giới hạn đúng thư mục và loại tệp, có kiểm tra thời hạn và trạng thái trước khi xóa.

## 7. Cách quyết định một tệp thuộc loại nào

Khi thiết kế một chức năng mới, hãy tự hỏi:

1. Ứng dụng có phải đọc lại và cập nhật nội dung này để tiếp tục nghiệp vụ sau khi khởi động lại không? Nếu có, nhiều khả năng đây là tệp dữ liệu.
2. Nội dung có mô tả cách ứng dụng nên hoạt động trong một môi trường không? Nếu có, đây là tệp cấu hình.
3. Nội dung có được tạo từ dữ liệu khác để xem, tải xuống hoặc trao đổi không? Nếu có, đây là tệp xuất.
4. Nội dung có ghi lại sự kiện, thời điểm và lỗi trong quá trình chạy không? Nếu có, đây là tệp nhật ký.

Sau khi phân loại, hãy xác định thêm ai được đọc và ghi, tệp có thể tạo lại hay không, khi nào được xóa, cách bảo vệ dữ liệu nhạy cảm và điều gì xảy ra nếu thao tác ghi bị gián đoạn. Những câu hỏi này dẫn trực tiếp đến cách tổ chức thư mục và thiết kế API lưu trữ.

## 8. Kiểm tra thiết kế trước khi đưa vào sử dụng

- **Dữ liệu:** thử đọc tệp hợp lệ, tệp rỗng, tệp sai định dạng và tệp của phiên bản cũ; mô phỏng lỗi khi đang ghi; xác minh bản hợp lệ trước đó vẫn có thể khôi phục; kiểm tra sao lưu và phục hồi.
- **Cấu hình:** thử thiếu khóa bắt buộc, giá trị sai kiểu, đường dẫn không có quyền truy cập và cấu hình có giá trị mặc định; bảo đảm thông báo lỗi chỉ rõ khóa gây vấn đề.
- **Tệp xuất:** kiểm tra encoding, ký tự đặc biệt, dữ liệu rỗng, tên tệp trùng và trường hợp tiến trình dừng giữa lúc tạo; xác minh xuất không làm thay đổi dữ liệu nguồn.
- **Nhật ký:** kiểm tra mức log, xoay vòng, giới hạn dung lượng, thời hạn lưu và việc che thông tin nhạy cảm; xác minh lỗi vẫn có đủ ngữ cảnh cần thiết để chẩn đoán.
- **Toàn hệ thống:** kiểm tra đường dẫn trên hệ điều hành đích, quyền truy cập thư mục, tình huống nhiều tiến trình và quy trình dọn dẹp.

Ví dụ, khi kiểm thử ứng dụng quản lý kho, có thể xác nhận rằng cập nhật số lượng làm thay đổi **data/inventory.json**; thay đổi ngưỡng cảnh báo chỉ làm thay đổi cấu hình; xuất báo cáo tạo một CSV mới; còn một lỗi đọc tệp được ghi vào log. Bốn thao tác có mục đích và vòng đời riêng, vì thế cũng cần được kiểm thử riêng.

## Kết luận

Hãy phân loại tệp theo vai trò của nó trong vòng đời ứng dụng: dữ liệu giữ trạng thái cần khôi phục, cấu hình điều khiển hành vi, tệp xuất cung cấp bản kết quả để trao đổi, còn nhật ký ghi lại sự kiện vận hành. Khi mỗi loại có thư mục, quyền truy cập, quy tắc ghi và chính sách lưu giữ phù hợp, ứng dụng Java sẽ dễ bảo trì hơn và giảm nguy cơ mất dữ liệu khi xảy ra lỗi.
