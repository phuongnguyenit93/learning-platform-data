# Ghép và phân giải đường dẫn bằng Path

Trong ứng dụng Java lưu dữ liệu bằng tệp, đường dẫn xác định vị trí của dữ liệu, cấu hình, bản xuất, nhật ký và thư mục tạm. Nếu xây dựng đường dẫn bằng cách nối chuỗi, chương trình dễ phụ thuộc vào dấu phân cách của một hệ điều hành, tạo ra đường dẫn sai hoặc vô tình cho phép đầu vào đi ra ngoài thư mục được phép. Java cung cấp **Path** để biểu diễn và thao tác với đường dẫn theo quy tắc của hệ thống tệp đang sử dụng.

Path là một đối tượng mô tả đường dẫn. Nó không tự tạo tệp hay xác nhận rằng tệp tồn tại. Các thao tác thực tế như tạo thư mục, đọc nội dung, ghi tệp, kiểm tra thuộc tính và xóa được thực hiện qua **Files**. Hiểu rõ cách ghép và phân giải Path giúp tổ chức thư mục lưu trữ nhất quán, viết mã chạy được trên nhiều hệ điều hành và kiểm soát tốt hơn các đường dẫn do người dùng cung cấp.

## 1. Path biểu diễn điều gì?

Path thuộc gói java.nio.file. Một Path có thể biểu diễn:

- Đường dẫn tuyệt đối, có điểm bắt đầu từ root của hệ thống tệp, chẳng hạn một đường dẫn bắt đầu từ ổ đĩa trên Windows hoặc từ dấu gạch chéo gốc trên Unix.
- Đường dẫn tương đối, được hiểu dựa trên thư mục làm việc hiện tại của tiến trình hoặc dựa trên một Path khác mà ứng dụng dùng làm thư mục gốc.
- Đường dẫn tới một tệp hoặc thư mục, dù bản thân Path không cho biết đối tượng đó có tồn tại hay không.

Ví dụ:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

Path relative = Paths.get("data", "inventory.json");
Path absolute = Paths.get(
        System.getProperty("user.home"),
        ".inventory-app",
        "data",
        "inventory.json");
~~~

Phương thức Paths.get nhận các thành phần đường dẫn và tạo Path bằng provider mặc định. Từ Java 11, có thể dùng Path.of với cách gọi tương tự:

~~~java
Path file = Path.of("data", "inventory.json");
~~~

Path là bất biến: các phương thức như resolve, normalize và relativize trả về một Path mới, không thay đổi đối tượng ban đầu. Vì thế có thể tái sử dụng một Path gốc để tạo ra nhiều đường dẫn con:

~~~java
Path appData = Path.of(
        System.getProperty("user.home"), ".inventory-app", "data");

Path inventoryFile = appData.resolve("inventory.json");
Path ordersFile = appData.resolve("orders.jsonl");
Path backupDir = appData.resolve("backup");
~~~

Trong ứng dụng lưu trữ bền vững, nên xác định một hoặc một số thư mục gốc theo vai trò, ví dụ thư mục dữ liệu, thư mục cấu hình và thư mục xuất. Những vị trí này nên lấy từ cấu hình triển khai hoặc một quy tắc rõ ràng của ứng dụng. Không nên để mỗi lớp tự tạo đường dẫn tương đối theo thư mục làm việc ngẫu nhiên.

## 2. Ghép đường dẫn bằng resolve

Phương thức **resolve** ghép một Path khác vào cuối Path hiện tại. Đây là cách thông dụng để đi từ thư mục gốc đến tệp hoặc thư mục con.

~~~java
Path storageRoot = Path.of("var", "inventory-app");
Path dataDir = storageRoot.resolve("data");
Path inventoryFile = dataDir.resolve("inventory.json");

System.out.println(inventoryFile);
~~~

Kết quả được biểu diễn theo quy tắc của provider hệ thống tệp hiện hành. Trên Windows, dấu phân cách hiển thị có thể là dấu gạch chéo ngược; trên Linux hoặc macOS, thường là dấu gạch chéo xuôi. Không nên dựa vào chuỗi in ra để tự tách đường dẫn hoặc ghép thêm các thành phần.

Một điểm quan trọng: nếu đối số của resolve là đường dẫn tuyệt đối, kết quả sẽ là chính đường dẫn tuyệt đối đó thay vì nối vào Path gốc. Ví dụ:

~~~java
Path root = Path.of("app", "data");
Path child = root.resolve("orders.jsonl");
Path absoluteInput = Path.of("/tmp/external.txt");
Path result = root.resolve(absoluteInput);

System.out.println(child);         // app/data/orders.jsonl
System.out.println(result);        // /tmp/external.txt trên provider Unix
~~~

Đây là lý do không nên dùng resolve rồi mặc định cho rằng kết quả luôn nằm bên trong thư mục gốc. Khi thành phần đường dẫn đến từ bên ngoài, cần kiểm tra nó có phải đường dẫn tuyệt đối hay không và xác minh đường dẫn cuối cùng vẫn thuộc phạm vi cho phép.

### resolveSibling

Khi cần tạo một đường dẫn khác nằm cạnh tệp hiện tại, có thể dùng **resolveSibling**:

~~~java
Path current = Path.of("data", "inventory.json");
Path temporary = current.resolveSibling("inventory.json.pending");
Path checksum = current.resolveSibling("inventory.json.sha256");
~~~

Ví dụ, tệp tạm được đặt cùng thư mục với tệp chính để quy trình ghi thay thế có thể yêu cầu đổi tên trong cùng hệ thống tệp. Tuy nhiên, việc hai đường dẫn có cùng thư mục cha không tự bảo đảm thao tác đổi tên nguyên tử; điều đó còn phụ thuộc provider và hệ thống tệp thực tế.

## 3. Các thành phần của một Path

Path cung cấp những phương thức để phân tích đường dẫn mà không cần tự thao tác chuỗi:

| Phương thức | Ý nghĩa |
|---|---|
| getRoot() | Lấy thành phần root nếu đường dẫn có root |
| getFileName() | Lấy thành phần cuối cùng |
| getParent() | Lấy đường dẫn cha |
| getNameCount() | Đếm số thành phần tên |
| getName(index) | Lấy thành phần theo vị trí |
| subpath(begin, end) | Lấy một đoạn thành phần tên |
| isAbsolute() | Cho biết đường dẫn có tuyệt đối hay không |
| toString() | Chuyển Path thành chuỗi biểu diễn |

Ví dụ:

~~~java
Path path = Path.of("data", "backup", "inventory.json");

System.out.println(path.getFileName()); // inventory.json
System.out.println(path.getParent());   // data/backup
System.out.println(path.getNameCount()); // 3
System.out.println(path.getName(0));    // data
System.out.println(path.getName(1));    // backup
System.out.println(path.isAbsolute());  // false
~~~

getRoot có thể trả về null với đường dẫn tương đối. getParent cũng có thể trả về null nếu Path không có thành phần cha, chẳng hạn một đường dẫn chỉ gồm một tên tệp. Vì vậy, cần kiểm tra null trước khi gọi tiếp:

~~~java
Path parent = path.getParent();
if (parent != null) {
    Files.createDirectories(parent);
}
~~~

Các chỉ số trong getName và subpath dựa trên các thành phần tên, không tính root. Với subpath, beginIndex phải nhỏ hơn endIndex và các chỉ số phải nằm trong phạm vi hợp lệ; nếu không, phương thức sẽ ném ngoại lệ chỉ số.

## 4. Chuẩn hóa đường dẫn bằng normalize

Đường dẫn có thể chứa thành phần dấu chấm và dấu chấm kép:

~~~java
Path input = Path.of("data", "backup", "..", "inventory.json");
Path normalized = input.normalize();

System.out.println(normalized); // data/inventory.json
~~~

**normalize** loại bỏ các thành phần dư thừa theo quy tắc từ vựng của Path. Thành phần dấu chấm được bỏ; một thành phần tên đứng trước dấu chấm kép có thể bị loại bỏ cùng dấu chấm kép đó. Việc này không cần truy cập hệ thống tệp.

Điều cần nhớ là normalize chỉ xử lý cấu trúc đường dẫn, không xác nhận đường dẫn có tồn tại, không kiểm tra quyền và không đi theo symbolic link. Nó cũng không thể luôn quyết định ý nghĩa thực tế của dấu chấm kép nếu có liên kết tượng trưng ở giữa đường dẫn.

Ví dụ:

~~~java
Path root = Path.of("app", "data");
Path path = root.resolve("orders", "..", "inventory.json");
Path clean = path.normalize();

System.out.println(path);  // app/data/orders/../inventory.json
System.out.println(clean); // app/data/inventory.json
~~~

Normalize hữu ích để chuẩn hóa cách biểu diễn và thực hiện kiểm tra phạm vi ở mức từ vựng. Đối với thao tác an toàn với hệ thống tệp, vẫn cần hiểu sự khác nhau giữa đường dẫn từ vựng và vị trí thực tế sau khi phân giải symbolic link.

## 5. Chuyển đường dẫn tương đối thành tuyệt đối

**toAbsolutePath** chuyển một Path tương đối thành đường dẫn tuyệt đối dựa trên thư mục làm việc hiện tại của tiến trình. Nếu Path đã tuyệt đối, phương thức trả về đường dẫn tuyệt đối tương ứng.

~~~java
Path relative = Path.of("data", "inventory.json");
Path absolute = relative.toAbsolutePath();

System.out.println(absolute);
~~~

Thư mục làm việc có thể khác nhau khi chạy từ IDE, terminal, dịch vụ hệ thống, tác vụ định kỳ hoặc container. Vì vậy, cùng một đường dẫn tương đối có thể trỏ đến các vị trí khác nhau tùy cách khởi chạy ứng dụng. Với dữ liệu cần lưu lâu dài, nên dùng thư mục gốc cấu hình rõ ràng thay vì dựa vào thư mục làm việc hiện tại.

Có thể kết hợp toAbsolutePath và normalize để có một đường dẫn tuyệt đối đã được chuẩn hóa về mặt từ vựng:

~~~java
Path absoluteNormalized = relative.toAbsolutePath().normalize();
~~~

Kết quả này vẫn chưa phải đường dẫn thực đã phân giải symbolic link.

## 6. Tính đường dẫn tương đối bằng relativize

**relativize** tạo đường dẫn tương đối từ một Path này đến một Path khác. Hai Path phải thuộc cùng provider và tương thích về root. Nếu một đường dẫn tuyệt đối còn đường dẫn kia tương đối, hoặc hai đường dẫn tuyệt đối nằm trên các root khác nhau, thao tác có thể ném IllegalArgumentException.

~~~java
Path base = Path.of("/srv/inventory");
Path target = Path.of("/srv/inventory/data/orders.jsonl");

Path relative = base.relativize(target);
System.out.println(relative); // data/orders.jsonl
~~~

Nếu đích nằm ngoài thư mục gốc, kết quả có thể chứa thành phần dấu chấm kép:

~~~java
Path base = Path.of("/srv/inventory/data");
Path target = Path.of("/srv/shared/archive.bin");

Path relative = base.relativize(target);
System.out.println(relative); // ../../shared/archive.bin
~~~

Điều này có ý nghĩa khi tạo đường dẫn tương đối để lưu trong manifest hoặc hiển thị quan hệ giữa các thư mục. Tuy nhiên, không được mặc định rằng kết quả relativize luôn là đường dẫn con an toàn. Nếu cần bảo đảm đích nằm dưới base, hãy kiểm tra riêng bằng startsWith trên các Path đã chuẩn hóa.

## 7. Kiểm tra một đường dẫn có nằm trong thư mục gốc không

Trong ứng dụng lưu trữ tệp, một chức năng có thể nhận tên tệp từ người dùng, ví dụ người dùng yêu cầu mở một bản backup theo tên. Nếu nối đầu vào trực tiếp với thư mục dữ liệu, đầu vào chứa dấu chấm kép có thể khiến đường dẫn thoát khỏi thư mục dự kiến.

Không nên kiểm tra bằng phép so sánh chuỗi như startsWith trên chuỗi đường dẫn. Ví dụ, thư mục /srv/app/data-old có chung tiền tố ký tự với /srv/app/data nhưng không phải thư mục con của nó. Hãy dùng các phương thức của Path:

~~~java
import java.nio.file.Path;

static Path resolveUnderRoot(Path root, String userInput) {
    Path base = root.toAbsolutePath().normalize();
    Path supplied = Path.of(userInput);

    if (supplied.isAbsolute()) {
        throw new IllegalArgumentException(
                "Chỉ chấp nhận đường dẫn tương đối");
    }

    Path candidate = base.resolve(supplied).normalize();
    if (!candidate.startsWith(base)) {
        throw new IllegalArgumentException(
                "Đường dẫn nằm ngoài thư mục được phép");
    }
    return candidate;
}
~~~

Phương thức startsWith(Path) so sánh theo thành phần đường dẫn của provider, không phải theo tiền tố ký tự của chuỗi. Ví dụ trên chặn đường dẫn tương đối như **../../secrets.txt** và từ chối đầu vào tuyệt đối. Nó là kiểm tra containment ở mức từ vựng.

### Symbolic link và đường dẫn thực

Kiểm tra từ vựng chưa đủ nếu thư mục con được phép chứa symbolic link trỏ ra ngoài. Ví dụ, **data/exports** có thể là một symbolic link tới một thư mục bên ngoài cây dữ liệu. Khi đó candidate có vẻ nằm dưới base sau normalize nhưng thao tác thực tế có thể đi theo liên kết ra vị trí khác.

**toRealPath** trả về đường dẫn thực bằng cách phân giải các thành phần của đường dẫn trên hệ thống tệp. Mặc định, phương thức yêu cầu đường dẫn tồn tại và xử lý symbolic link theo quy tắc mặc định. Có thể dùng LinkOption.NOFOLLOW_LINKS khi cần không đi theo symbolic link cuối cùng, nhưng điều đó không đồng nghĩa toàn bộ đường dẫn cha đã được bảo vệ khỏi liên kết.

Ví dụ kiểm tra một tệp đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path verifyExistingFile(Path root, Path candidate)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path realCandidate = candidate.toRealPath();

    if (!realCandidate.startsWith(realRoot)) {
        throw new SecurityException(
                "Tệp thực nằm ngoài thư mục lưu trữ");
    }
    return realCandidate;
}
~~~

Nếu tệp đích chưa tồn tại, không thể gọi toRealPath trực tiếp trên tệp đó. Có thể phân giải thư mục cha đã tồn tại bằng toRealPath, xác minh thư mục cha nằm trong root thực, rồi ghép tên tệp cuối vào. Cách này vẫn cần cân nhắc symbolic link và thay đổi đồng thời của cây thư mục.

Đối với thao tác nhạy cảm trước đối thủ có thể thay đổi symbolic link đồng thời, kiểm tra rồi mở tệp có thể gặp lỗi TOCTOU (time-of-check to time-of-use): đường dẫn bị thay đổi sau bước kiểm tra nhưng trước lúc mở. Khi cần mức bảo vệ cao, nên giới hạn quyền sửa cây thư mục, tránh cho người không tin cậy tạo symbolic link trong vùng lưu trữ, và cân nhắc SecureDirectoryStream nếu provider hỗ trợ. Không có một phép normalize đơn lẻ nào giải quyết đầy đủ bài toán này.

## 8. Tổ chức thư mục lưu trữ bằng Path

Một ứng dụng lưu trữ bằng tệp có thể tạo các thư mục theo vai trò:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void createStorageLayout(Path configuredRoot)
        throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();

    Files.createDirectories(root.resolve("data"));
    Files.createDirectories(root.resolve("config"));
    Files.createDirectories(root.resolve("exports"));
    Files.createDirectories(root.resolve("logs"));
    Files.createDirectories(root.resolve("temp"));
    Files.createDirectories(root.resolve("backup"));
}
~~~

Files.createDirectories tạo các thư mục cha còn thiếu và không thất bại chỉ vì thư mục đã tồn tại. Tuy vậy, nếu một thành phần trên đường dẫn đã tồn tại nhưng là tệp thường thay vì thư mục, thao tác sẽ thất bại. Ứng dụng nên báo lỗi rõ ràng để người vận hành biết vị trí gây xung đột.

Có thể tách một lớp chịu trách nhiệm tạo và cung cấp các Path đã được cấu hình:

~~~java
import java.nio.file.Path;

final class StoragePaths {
    private final Path root;

    StoragePaths(Path configuredRoot) {
        this.root = configuredRoot.toAbsolutePath().normalize();
    }

    Path dataDirectory() {
        return root.resolve("data");
    }

    Path inventoryFile() {
        return dataDirectory().resolve("inventory.json");
    }

    Path backupDirectory() {
        return root.resolve("backup");
    }

    Path exportDirectory() {
        return root.resolve("exports");
    }
}
~~~

Lớp này tập trung quy tắc đặt đường dẫn, giúp các thành phần đọc/ghi không tự ghép chuỗi theo cách riêng. Trước khi sử dụng, ứng dụng vẫn phải tạo thư mục cần thiết, kiểm tra quyền truy cập và áp dụng chính sách bảo vệ đường dẫn đầu vào.

## 9. Khác biệt giữa các hệ điều hành và provider

Không nên tự ghép dấu phân cách:

~~~java
// Không nên:
String root = "app";
String fileName = root + "\\" + "data" + "\\" + "inventory.json";

// Nên:
Path rootPath = Path.of("app");
Path file = rootPath.resolve("data").resolve("inventory.json");
~~~

Path sử dụng provider của hệ thống tệp. Provider mặc định phản ánh hệ điều hành và hệ thống tệp đang chạy; ngoài ra Java còn có thể làm việc với provider khác, chẳng hạn hệ thống tệp ZIP. Một Path thuộc provider này không nhất thiết có thể ghép hoặc so sánh với Path thuộc provider khác.

Một số điểm cần chú ý:

- Windows có khái niệm ổ đĩa, root và đường dẫn UNC; Unix thường dùng một root duy nhất. Không tự giả định mọi đường dẫn tuyệt đối đều có cùng dạng.
- Quy tắc phân biệt chữ hoa/chữ thường phụ thuộc hệ thống tệp. Không tự chuyển toàn bộ đường dẫn thành chữ thường để so sánh.
- Ký tự hợp lệ trong tên tệp khác nhau giữa các hệ điều hành. Nếu ứng dụng nhận tên tệp từ người dùng, cần có quy tắc đặt tên tương thích và từ chối ký tự không hợp lệ.
- Dấu phân cách hiển thị từ toString không nên dùng làm giao thức lưu trữ lâu dài. Nếu cần lưu đường dẫn trong cấu hình, hãy xác định định dạng và cách chuyển đổi phù hợp.
- Một Path có thể không tồn tại hoặc không truy cập được. Kiểm tra và thao tác trên hệ thống tệp có thể thất bại do quyền, trạng thái thiết bị hoặc thay đổi đồng thời.

Khi cần chuyển đổi Path thành URI, dùng **toUri** thay vì tự tạo chuỗi URL. Khi nhận URI để tạo Path, dùng provider phù hợp, ví dụ Path.of(uri) với provider mặc định hoặc FileSystems.newFileSystem cho một loại hệ thống tệp khác.

## 10. Lỗi thường gặp khi ghép và phân giải đường dẫn

- **Nối chuỗi bằng dấu phân cách cố định:** tạo mã phụ thuộc Windows hoặc Unix. Dùng resolve và các thành phần Path.
- **Nghĩ resolve luôn ghép vào cuối:** nếu đối số là tuyệt đối, nó có thể thay thế đường dẫn gốc. Kiểm tra isAbsolute và containment.
- **Coi normalize là kiểm tra an toàn hoàn chỉnh:** normalize chỉ xử lý thành phần từ vựng, không xác minh symbolic link hoặc quyền truy cập.
- **Dùng startsWith trên chuỗi:** có thể chấp nhận nhầm một thư mục chỉ trùng tiền tố ký tự. Dùng startsWith(Path).
- **Cho rằng đường dẫn tương đối luôn tính từ thư mục dự án:** nó thường được giải thích theo working directory của tiến trình. Hãy cấu hình root rõ ràng.
- **Bỏ qua null từ getParent hoặc getRoot:** các phương thức này có thể không có kết quả với một số đường dẫn. Kiểm tra trước khi sử dụng.
- **Cho rằng Path chứng minh tệp tồn tại:** Path chỉ mô tả đường dẫn. Dùng Files để truy cập và xử lý IOException.
- **Chỉ kiểm tra đường dẫn rồi mở sau:** cây thư mục có thể thay đổi giữa hai bước. Với dữ liệu nhạy cảm, kiểm soát quyền trên thư mục và cân nhắc thao tác tương đối với directory handle an toàn.

## 11. Quy trình đề xuất khi nhận một đường dẫn đầu vào

Khi một chức năng cần đọc hoặc ghi một tệp dựa trên tên do người dùng cung cấp, có thể áp dụng quy trình:

1. Lấy thư mục gốc từ cấu hình tin cậy của ứng dụng.
2. Chuyển root thành đường dẫn tuyệt đối và normalize.
3. Phân tích đầu vào thành Path; từ chối đường dẫn tuyệt đối nếu chức năng chỉ cho phép tên tương đối.
4. Resolve đầu vào vào root, normalize và kiểm tra startsWith(root).
5. Với tệp đã tồn tại, phân giải toRealPath và kiểm tra lại containment theo root thực.
6. Kiểm tra loại đối tượng, quyền truy cập và các ràng buộc nghiệp vụ bằng Files.
7. Thực hiện đọc/ghi bằng API phù hợp; với dữ liệu quan trọng, phối hợp khóa, ghi an toàn và kiểm tra toàn vẹn.
8. Xử lý IOException và các trường hợp tệp bị thay đổi đồng thời; không trả về thành công chỉ vì bước kiểm tra đường dẫn đã qua.

Các bước này là nền tảng cho cả đọc tệp dữ liệu, nạp cấu hình, tạo bản xuất và quản lý backup. Việc xác thực đường dẫn cần được đặt gần thao tác truy cập tệp và áp dụng nhất quán cho mọi chức năng nhận đầu vào bên ngoài.

## Kết luận

Path giúp Java biểu diễn và ghép đường dẫn theo provider thay vì dựa vào nối chuỗi thủ công. Dùng resolve để tạo đường dẫn con, resolveSibling để tạo tệp cạnh nhau, normalize để chuẩn hóa từ vựng, toAbsolutePath để chuyển sang đường dẫn tuyệt đối và relativize để tính đường dẫn tương đối. Khi giới hạn truy cập trong một thư mục lưu trữ, hãy kết hợp isAbsolute, startsWith(Path), toRealPath và các biện pháp kiểm soát symbolic link phù hợp. Kết hợp Path với Files đúng cách giúp tổ chức dữ liệu bền vững, giảm lỗi khác biệt hệ điều hành và tránh truy cập ngoài phạm vi cho phép.
