# Quản lý DirectoryStream, Files.list và Files.walk

## Mục tiêu

Java NIO cung cấp nhiều cách đọc nội dung thư mục và duyệt cây thư mục. DirectoryStream cho phép duyệt trực tiếp các entry trong một thư mục; Files.list trả về Stream cho các entry cấp một; Files.walk tạo Stream duyệt đệ quy qua cây thư mục. Các API này thuận tiện nhưng đều có thể giữ file descriptor hoặc handle của hệ điều hành trong lúc duyệt.

Vấn đề thường gặp là code chỉ đóng stream sau khi xử lý thành công, trả stream ra khỏi phương thức rồi quên ownership, hoặc dùng thao tác terminal ngắn mạch mà tưởng rằng tài nguyên đã tự đóng. Với thư mục lớn, duyệt sâu hoặc nhiều tác vụ đồng thời, các lỗi này có thể làm cạn file descriptor, tăng số handle đang mở và khiến thao tác mở file mới thất bại.

Sau bài học, người học có thể:

- Phân biệt DirectoryStream, Files.list và Files.walk.
- Xác định tài nguyên hệ điều hành được giữ trong suốt quá trình duyệt.
- Dùng try-with-resources để đóng đúng lúc kể cả khi có exception.
- Hiểu tính lazy, giới hạn và hành vi lỗi của các Stream từ Files.
- Kiểm soát độ sâu, symbolic link, vòng lặp và thứ tự duyệt.
- Chọn Files.walkFileTree khi cần xử lý từng entry hoặc kiểm soát traversal chi tiết.
- Tránh giữ quá nhiều directory handle và file descriptor trong tác vụ đồng thời.

Các ví dụ dùng Java NIO.2 và giả định ứng dụng đã có quyền truy cập đường dẫn tương ứng. Tên hàm như processEntry() hoặc recordFailure() là phần logic minh họa cần thay bằng implementation của ứng dụng.

## 1. File descriptor và directory handle trong quá trình duyệt

Trên hệ điều hành, một file descriptor hoặc handle đại diện cho một tài nguyên đang được process mở. Tùy nền tảng, việc đọc một thư mục có thể cần giữ directory handle trong thời gian lặp qua các entry.

Các API Java NIO có thể che giấu chi tiết hệ điều hành, nhưng không loại bỏ vòng đời tài nguyên:

- DirectoryStream mở một luồng duyệt thư mục và phải được đóng.
- Files.list trả về Stream lazy gắn với nội dung thư mục; Stream phải được đóng.
- Files.walk trả về Stream lazy duyệt cây thư mục; Stream phải được đóng.
- Một lần duyệt có thể mở thêm directory handle khi đi xuống các thư mục con.

Không nên xem các API này như một collection đã nằm sẵn trong heap. Trước khi terminal operation hoàn tất hoặc stream được đóng, nguồn dữ liệu và tài nguyên nền có thể vẫn còn mở.

## 2. DirectoryStream: duyệt entry trực tiếp

DirectoryStream là API có thể đóng, dùng để duyệt các entry trực tiếp trong một thư mục. Nó không tự đệ quy xuống thư mục con.

Ví dụ:

~~~java
Path directory = Path.of("/var/app/data");

try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
}
~~~

Khi rời khỏi khối try, DirectoryStream được đóng dù vòng lặp kết thúc bình thường hay ném exception. Đây là cách sử dụng mặc định nên chọn.

### Lọc entry ngay khi mở stream

Có thể truyền glob pattern:

~~~java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory, "*.log")) {
    for (Path entry : entries) {
        processLog(entry);
    }
}
~~~

Hoặc truyền DirectoryStream.Filter:

~~~java
DirectoryStream.Filter<Path> regularFiles =
    entry -> Files.isRegularFile(entry);

try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory, regularFiles)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
}
~~~

Filter được áp dụng trong lúc duyệt. Nó có thể ném IOException; khi đó thao tác iteration có thể ném DirectoryIteratorException để bọc lỗi I/O. Không nên thực hiện công việc nặng hoặc gọi dịch vụ từ xa trong filter vì việc lọc sẽ kéo dài thời gian giữ directory handle.

### Giới hạn của DirectoryStream

- Chỉ cung cấp entry trực tiếp trong thư mục đã mở.
- Chỉ cho phép lấy một iterator; không dùng nhiều iterator độc lập trên cùng một DirectoryStream.
- Thứ tự trả về không được bảo đảm.
- Tập entry có thể thay đổi trong lúc duyệt; không xem kết quả như snapshot nhất quán.
- Phải đóng DirectoryStream sau khi sử dụng.

DirectoryStream phù hợp khi chỉ cần lặp qua một thư mục, muốn lọc ngay tại nguồn hoặc muốn kiểm soát vòng đời bằng một đối tượng AutoCloseable rõ ràng.

## 3. Files.list: Stream của các entry cấp một

Files.list(directory) trả về Stream<Path> chứa các entry trực tiếp trong thư mục. Stream được tạo lazy và gắn với một directory handle; vì vậy caller phải đóng Stream.

Ví dụ:

~~~java
try (Stream<Path> entries = Files.list(directory)) {
    entries.forEach(this::processEntry);
}
~~~

Không cần tự tạo DirectoryStream bên trong. Files.list cung cấp abstraction Stream, nhưng trách nhiệm đóng tài nguyên vẫn thuộc caller.

### Chỉ lấy file thường

~~~java
try (Stream<Path> entries = Files.list(directory)) {
    List<Path> files = entries
        .filter(Files::isRegularFile)
        .toList();

    files.forEach(this::processFile);
}
~~~

Ví dụ này materialize kết quả thành List trước khi thoát khối try. Stream được đóng sau đó. List giữ các Path trong heap nhưng không giữ directory stream mở.

Nếu thư mục có hàng triệu entry, việc toList() có thể tiêu thụ nhiều heap. Khi chỉ cần xử lý tuần tự, hãy xử lý từng entry trong khối try thay vì tích lũy toàn bộ.

### Files.list không đệ quy

Files.list chỉ liệt kê nội dung của thư mục được truyền vào. Nếu một entry là thư mục, stream trả về Path của thư mục đó nhưng không tự đi vào bên trong.

Muốn duyệt cây thư mục, dùng Files.walk hoặc Files.walkFileTree.

## 4. Files.walk: Stream lazy duyệt cây thư mục

Files.walk(root) tạo Stream<Path> bắt đầu từ root và duyệt các entry bên dưới theo chiều sâu. Root cũng là một phần tử của stream. Duyệt được thực hiện lazy khi stream được tiêu thụ.

Ví dụ:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(this::processPath);
}
~~~

Stream phải được đóng kể cả khi terminal operation dừng sớm hoặc xử lý một entry ném exception. Try-with-resources bảo đảm đóng nguồn traversal.

### Chỉ lấy file thường

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(this::processFile);
}
~~~

Files.isRegularFile mặc định kiểm tra thuộc tính của symbolic link đích. Nếu cần phân biệt chính symbolic link với file đích, dùng LinkOption.NOFOLLOW_LINKS hoặc đọc BasicFileAttributes với tùy chọn phù hợp.

### Giới hạn độ sâu

Overload Files.walk(root, maxDepth) giới hạn số cấp tính từ root:

~~~java
try (Stream<Path> paths = Files.walk(root, 2)) {
    paths.forEach(this::processPath);
}
~~~

maxDepth bằng 0 chỉ duyệt root. Giá trị 1 bao gồm root và các entry trực tiếp. Giới hạn độ sâu giúp tránh quét quá sâu hoặc vô tình đi vào vùng dữ liệu lớn hơn phạm vi cần thiết.

## 5. Lazy evaluation và thời điểm phát sinh lỗi

Files.list và Files.walk trả về Stream trước khi toàn bộ nội dung được đọc. Việc tạo stream có thể thất bại ngay với IOException nếu không mở được thư mục gốc. Nhưng lỗi xảy ra trong lúc duyệt có thể xuất hiện muộn hơn, khi terminal operation tiêu thụ dữ liệu.

Với Files.list và Files.walk:

- IOException lúc mở hoặc khởi tạo traversal được ném trực tiếp từ lời gọi tạo Stream.
- IOException phát sinh khi stream đang được tiêu thụ thường được bọc trong UncheckedIOException.
- RuntimeException từ callback hoặc filter vẫn có thể thoát ra như exception runtime thông thường.
- Lỗi khi đóng tài nguyên có thể xuất hiện trong quá trình close; try-with-resources giữ lỗi chính và ghi lỗi đóng bổ sung dưới dạng suppressed exception.

Ví dụ xử lý lỗi:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(path -> {
        try {
            processPath(path);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    });
} catch (UncheckedIOException e) {
    IOException cause = e.getCause();
    reportTraversalFailure(cause);
}
~~~

Trong ví dụ, IOException từ processPath được chuyển thành UncheckedIOException để đi qua Consumer. Lỗi I/O do traversal cũng có thể được bọc tương tự. Nếu cần tiếp tục xử lý khi một file riêng lẻ bị lỗi, bắt lỗi ngay quanh thao tác của entry đó, ghi nhận rồi tiếp tục theo chính sách nghiệp vụ.

Không bắt mọi Exception bên ngoài rồi bỏ qua. Cần phân biệt lỗi không đọc được một file với lỗi không thể tiếp tục duyệt thư mục.

## 6. Luôn đóng Stream dù terminal operation dừng sớm

Các thao tác như findFirst(), anyMatch(), limit() hoặc một callback ném exception có thể làm pipeline ngừng tiêu thụ dữ liệu trước khi duyệt hết.

Short-circuit terminal operation không thay thế việc đóng Stream.

Ví dụ:

~~~java
Optional<Path> firstLog;
try (Stream<Path> entries = Files.list(directory)) {
    firstLog = entries
        .filter(path -> path.toString().endsWith(".log"))
        .findFirst();
}
~~~

Khi tìm thấy entry đầu tiên, stream không cần đọc các entry còn lại. Nhưng directory stream vẫn phải được đóng bằng try-with-resources.

Tương tự:

~~~java
boolean containsConfig;
try (Stream<Path> paths = Files.walk(root)) {
    containsConfig = paths.anyMatch(
        path -> path.getFileName().toString().equals("config.yml")
    );
}
~~~

Nếu trả về trực tiếp kết quả terminal operation từ trong khối try, kết quả như Optional hoặc boolean vẫn hợp lệ sau khi Stream đã đóng. Không trả Stream ra ngoài nếu tài nguyên nền đã được đóng cùng phương thức.

## 7. Không trả Stream đã mất ownership

Mẫu dễ gây lỗi:

~~~java
public Stream<Path> listFiles(Path directory) throws IOException {
    return Files.list(directory);
}
~~~

Mẫu này chuyển ownership cho caller nhưng không nói rõ caller phải đóng Stream. Nếu caller quên close, directory handle có thể bị giữ lâu.

Có hai hướng thiết kế rõ ràng:

### Hướng 1: phương thức tiêu thụ và đóng Stream

~~~java
public List<Path> listFiles(Path directory) throws IOException {
    try (Stream<Path> paths = Files.list(directory)) {
        return paths.filter(Files::isRegularFile).toList();
    }
}
~~~

Caller nhận collection đã materialize, không nhận tài nguyên đang mở. Cách này phù hợp khi số lượng kết quả có giới hạn.

### Hướng 2: chuyển ownership có ghi rõ hợp đồng

~~~java
public Stream<Path> openPaths(Path root) throws IOException {
    return Files.walk(root);
}
~~~

Nếu API thực sự cần trả Stream, tài liệu phương thức phải nói caller sở hữu Stream và bắt buộc đóng nó bằng try-with-resources. Caller phải đóng kể cả khi xử lý ngắn mạch hoặc lỗi.

Khi thiết kế thư viện nội bộ, ưu tiên callback hoặc visitor nếu muốn giữ quyền kiểm soát vòng đời tài nguyên ở phía cung cấp API.

## 8. Symbolic link và vòng lặp thư mục

Mặc định, Files.walk không theo symbolic link. Nó có thể trả về Path của symbolic link như một entry nhưng không đi vào thư mục đích thông qua link đó.

Muốn theo symbolic link, truyền FileVisitOption.FOLLOW_LINKS:

~~~java
try (Stream<Path> paths = Files.walk(
        root,
        FileVisitOption.FOLLOW_LINKS)) {
    paths.forEach(this::processPath);
}
~~~

Theo link có thể làm traversal đi ra ngoài cây thư mục dự kiến hoặc tạo chu trình. Ví dụ một thư mục chứa symbolic link trỏ ngược về thư mục cha.

Khi FOLLOW_LINKS được bật, API có cơ chế phát hiện vòng lặp và có thể ném FileSystemLoopException. Lỗi có thể xuất hiện trong lúc tiêu thụ Stream và được bọc thành UncheckedIOException.

### Chỉ theo link khi có yêu cầu rõ ràng

Trước khi bật FOLLOW_LINKS, xác định:

- Có cần đọc nội dung đích của symbolic link không?
- Có được phép đi ra ngoài root không?
- Có cần chặn link tới mount hoặc volume khác không?
- Cách xử lý vòng lặp và lỗi quyền truy cập là gì?
- Có giới hạn depth hoặc số entry để tránh traversal quá lớn không?

Nếu yêu cầu bảo mật là chỉ duyệt trong một vùng gốc, chỉ kiểm tra đường dẫn chuẩn hóa có thể chưa đủ để chống thay đổi symlink đồng thời (TOCTOU). Với dữ liệu không tin cậy, cần thiết kế kiểm soát quyền truy cập và thao tác file phù hợp với filesystem, tránh dựa vào một phép kiểm tra Path đơn lẻ.

## 9. Files.walk và Files.find

Files.find tương tự Files.walk nhưng cho phép predicate nhận cả Path và BasicFileAttributes:

~~~java
try (Stream<Path> matches = Files.find(
        root,
        5,
        (path, attrs) ->
            attrs.isRegularFile()
                && attrs.size() > 1024 * 1024)) {
    matches.forEach(this::processLargeFile);
}
~~~

Predicate nhận thuộc tính đã được đọc trong quá trình traversal. Điều này có thể tránh việc gọi thêm Files.size() hoặc Files.isRegularFile() cho từng Path, giảm một số thao tác metadata lặp lại.

Files.find vẫn trả Stream cần đóng. Nó cũng có thể phát sinh IOException lúc traversal và bọc thành UncheckedIOException trong quá trình tiêu thụ.

Chọn Files.find khi điều kiện lọc phụ thuộc vào BasicFileAttributes. Chọn Files.walk khi cần pipeline Stream linh hoạt hoặc chỉ lọc theo Path.

## 10. Khi nào dùng Files.walkFileTree?

Files.walkFileTree dùng FileVisitor để duyệt cây thư mục theo callback. API này phù hợp khi cần kiểm soát rõ hành vi trước/sau khi vào thư mục, xử lý lỗi riêng cho từng entry hoặc kết thúc traversal theo điều kiện.

Ví dụ:

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult visitFile(
            Path file,
            BasicFileAttributes attrs) {
        if (attrs.isRegularFile()) {
            processFile(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file,
            IOException exc) {
        recordUnreadablePath(file, exc);
        return FileVisitResult.CONTINUE;
    }
});
~~~

walkFileTree chạy traversal trong lời gọi phương thức và không trả Stream để caller quản lý. Nó vẫn thực hiện I/O và mở tài nguyên nền trong quá trình duyệt, nhưng API quản lý vòng đời traversal bên trong lời gọi.

Các callback chính:

- preVisitDirectory: gọi trước khi xử lý entry trong một thư mục.
- visitFile: gọi cho file hoặc entry không được mở như thư mục.
- visitFileFailed: gọi khi không thể truy cập entry.
- postVisitDirectory: gọi sau khi duyệt xong nội dung thư mục hoặc khi có lỗi duyệt.

FileVisitResult cho phép:

- CONTINUE: tiếp tục duyệt.
- SKIP_SUBTREE: bỏ qua nội dung thư mục hiện tại trong callback phù hợp.
- SKIP_SIBLINGS: bỏ qua các entry cùng cấp còn lại.
- TERMINATE: dừng toàn bộ traversal.

### Ví dụ bỏ qua thư mục cache

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<>() {
    @Override
    public FileVisitResult preVisitDirectory(
            Path dir,
            BasicFileAttributes attrs) {
        if (dir.getFileName() != null
                && dir.getFileName().toString().equals("cache")) {
            return FileVisitResult.SKIP_SUBTREE;
        }
        return FileVisitResult.CONTINUE;
    }
});
~~~

### Ví dụ giới hạn độ sâu

~~~java
Files.walkFileTree(
    root,
    EnumSet.noneOf(FileVisitOption.class),
    3,
    new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) {
            processEntry(file);
            return FileVisitResult.CONTINUE;
        }
    }
);
~~~

walkFileTree phù hợp khi cần maxDepth, FileVisitResult, xử lý visitFileFailed, before/after directory hoặc kiểm soát lỗi traversal chi tiết hơn Stream pipeline.

## 11. Đóng tài nguyên và xử lý exception

Try-with-resources là cách đơn giản nhất để bảo đảm DirectoryStream và Stream được đóng:

~~~java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        processEntry(entry);
    }
} catch (IOException | DirectoryIteratorException e) {
    reportDirectoryReadFailure(e);
}
~~~

Với Files.list và Files.walk:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.forEach(this::processPath);
} catch (IOException e) {
    reportOpenFailure(e);
} catch (UncheckedIOException e) {
    reportTraversalFailure(e.getCause());
}
~~~

IOException có thể được ném trực tiếp khi tạo Stream, chẳng hạn lúc mở thư mục gốc. Stream.close() không khai báo checked IOException; lỗi I/O từ close handler của stream được truyền dưới dạng unchecked, thường là UncheckedIOException. Lỗi I/O trong lúc traversal cũng được bọc trong UncheckedIOException. Với DirectoryStream, close() khai báo IOException và try-with-resources có thể giữ lỗi chính, đồng thời gắn lỗi đóng bổ sung dưới dạng suppressed exception.

Không đặt close() trong một nhánh thành công riêng. Nếu callback ném exception, stream vẫn phải được đóng.

## 12. Tài nguyên và độ sâu traversal

Files.walk duyệt lazy, nhưng traversal sâu có thể giữ một số directory handle trong quá trình đi xuống cây. Số tài nguyên thực tế phụ thuộc implementation, filesystem và trạng thái traversal; không nên giả định một lần walk chỉ dùng một descriptor cố định.

Nếu mở nhiều Files.walk đồng thời trên nhiều root, số directory handle có thể tăng theo số tác vụ và độ sâu. Những pattern nguy hiểm:

- Mở một stream cho mỗi request rồi giữ trong collection.
- Tạo stream và không bao giờ gọi close.
- Duyệt nhiều cây sâu song song mà không giới hạn concurrency.
- Trong callback của một traversal, mở thêm traversal khác rồi giữ cả hai.
- Dùng parallel stream mà không đo số lượng I/O và handle đang hoạt động.

Giải pháp:

- Đóng stream càng sớm càng tốt.
- Giới hạn số traversal đồng thời.
- Dùng maxDepth nếu nghiệp vụ không cần duyệt toàn bộ cây.
- Xử lý entry theo luồng thay vì materialize toàn bộ.
- Tránh lồng nhiều traversal đang mở.
- Theo dõi số file descriptor/handle và thời gian giữ stream.

## 13. Không nhầm số Path trong heap với số file đang mở

Một Path là đối tượng mô tả vị trí trong filesystem; bản thân Path không đồng nghĩa với một file descriptor đang mở.

Tuy nhiên, Stream từ Files.list hoặc Files.walk có thể giữ directory handle trong khi được tiêu thụ. Nếu chuyển các Path vào List rồi đóng Stream, các Path vẫn còn dùng được để thực hiện thao tác filesystem sau đó, nhưng thao tác mở file có thể thất bại nếu file bị xóa, đổi tên hoặc quyền truy cập thay đổi.

Nếu cần đọc nội dung file, hãy mở và đóng từng file theo vòng đời riêng:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(path -> {
             try (BufferedReader reader =
                      Files.newBufferedReader(path)) {
                 processContents(reader);
             } catch (IOException e) {
                 recordFileFailure(path, e);
             }
         });
}
~~~

Ở ví dụ này, reader được đóng cho từng file trước khi callback xử lý file tiếp theo kết thúc. Stream traversal bên ngoài được đóng khi hoàn tất.

Không giữ nhiều reader hoặc input stream trong một collection nếu không có giới hạn concurrency và ownership rõ ràng.

## 14. Hiệu năng và thứ tự xử lý

Files.list và Files.walk không cam kết thứ tự entry. Nếu nghiệp vụ yêu cầu thứ tự ổn định, cần sort rõ ràng:

~~~java
try (Stream<Path> paths = Files.list(directory)) {
    paths.sorted(Comparator.comparing(
        path -> path.getFileName().toString()))
        .forEach(this::processEntry);
}
~~~

Sort yêu cầu giữ dữ liệu để sắp xếp, vì vậy tiêu thụ thêm heap và không phù hợp với thư mục cực lớn nếu không có chiến lược phân trang hoặc external sort.

### Parallel stream

Có thể gọi parallel() trên Stream, nhưng không nên mặc định rằng parallel traversal sẽ nhanh hơn:

- Filesystem có thể bị giới hạn bởi I/O, metadata lookup hoặc storage latency.
- Nhiều callback đồng thời có thể mở thêm file và connection.
- Thứ tự xử lý không được bảo đảm.
- Exception từ worker có thể làm pipeline thất bại trong khi các tác vụ khác đã bắt đầu.
- Khó giới hạn chính xác số handle nếu callback tự mở tài nguyên.

Nếu xử lý song song, dùng executor có giới hạn concurrency rõ ràng và bảo đảm mỗi callback đóng tài nguyên của nó. Benchmark với filesystem và kích thước cây dữ liệu thực tế.

## 15. Duyệt thư mục thay đổi trong lúc chạy

DirectoryStream, Files.list và Files.walk không cung cấp snapshot nhất quán của filesystem. Nếu tiến trình khác tạo, xóa hoặc đổi tên entry trong lúc duyệt, kết quả có thể phản ánh trạng thái tại các thời điểm khác nhau.

Do đó:

- Một entry có thể biến mất sau khi được liệt kê nhưng trước khi mở.
- Thuộc tính file có thể thay đổi giữa lúc đọc metadata và lúc xử lý.
- Một thư mục mới có thể không xuất hiện trong kết quả đang duyệt.
- Quyền truy cập có thể thay đổi giữa traversal.

Thiết kế xử lý theo hướng chịu được race: kiểm tra và mở file trong cùng phạm vi xử lý, bắt NoSuchFileException hoặc AccessDeniedException theo chính sách, và không giả định listing là bằng chứng file vẫn tồn tại.

Nếu cần snapshot nhất quán, phải dùng cơ chế của filesystem hoặc ứng dụng như snapshot volume, manifest/version hoặc khóa phối hợp; các API traversal thông thường không tự cung cấp snapshot đó.

## 16. Đường dẫn lớn, quyền truy cập và giới hạn vận hành

Traversal có thể gặp:

- AccessDeniedException khi không có quyền đọc thư mục hoặc entry.
- NoSuchFileException khi entry biến mất.
- FileSystemLoopException khi theo symbolic link tạo vòng lặp.
- IOException do thiết bị lưu trữ, mount hoặc filesystem gặp lỗi.
- SecurityException từ security manager hoặc provider trong môi trường có áp dụng.
- UncheckedIOException khi lỗi I/O xuất hiện trong lúc Stream đang được tiêu thụ.

Đặt giới hạn vận hành:

- Root path được cấu hình rõ ràng và kiểm tra quyền truy cập.
- Max depth phù hợp.
- Giới hạn thời gian hoặc số entry nếu có thể.
- Giới hạn số traversal đồng thời.
- Chính sách cho lỗi permission và file biến mất.
- Metric cho số entry, duration, lỗi và tài nguyên mở.

Không ghi log stack trace lặp vô hạn cho từng entry bị từ chối trong một cây lớn. Có thể tổng hợp số lỗi theo loại và chỉ log mẫu, đồng thời giữ đủ thông tin để điều tra.

## 17. Chẩn đoán file descriptor và directory handle bị giữ

Khi số file descriptor hoặc handle tăng liên tục, kiểm tra cả số lượng tài nguyên mở và nơi tạo ra chúng. Một lần quan sát tại một thời điểm có thể bỏ sót leak tăng chậm; nên so sánh nhiều mẫu theo thời gian và theo tải.

Trên Linux:

~~~bash
lsof -p <pid>
ls -l /proc/<pid>/fd
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

lsof giúp xem loại file, socket hoặc pipe đang mở. Thư mục /proc/<pid>/fd liệt kê descriptor của process; đếm entry có thể giúp theo dõi xu hướng. Quyền truy cập và công cụ có thể khác nhau theo container, namespace hoặc cấu hình hệ thống.

Trên Windows, có thể xem Handle Count của process bằng Performance Monitor hoặc công cụ Process Explorer. Handle count là tổng nhiều loại handle, không chỉ file; cần đối chiếu loại handle và stack hoặc hoạt động của ứng dụng trước khi kết luận là leak file.

Trong ứng dụng, nên ghi nhận:

- Số traversal đang hoạt động và thời gian sống của mỗi traversal.
- Root path và độ sâu lớn nhất đang duyệt.
- Số entry đã xử lý và số lỗi theo loại.
- Số file/socket/connection do callback mở đồng thời.
- Thời gian từ lúc mở tới lúc đóng stream hoặc reader.
- Số lần cancellation hoặc exception xảy ra trước cleanup.

Nếu số descriptor tăng cùng số request đang chạy rồi giảm khi tải hạ, đó có thể là concurrency bình thường. Nếu số descriptor không giảm sau khi công việc hoàn tất, kiểm tra Stream không được đóng, callback giữ reader, traversal bị lưu trong collection hoặc tác vụ bị bỏ quên.

Không đóng cưỡng bức descriptor từ bên ngoài process để xử lý leak. Việc đó có thể làm hỏng trạng thái của ứng dụng; sửa ownership và đường cleanup tại nơi mở tài nguyên.

## 18. Mẫu API bao bọc traversal an toàn

Nếu nhiều thành phần cần xử lý cây thư mục, tạo phương thức callback để giữ ownership trong cùng một scope:

~~~java
public void forEachRegularFile(
        Path root,
        Consumer<Path> action) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        paths.filter(Files::isRegularFile)
             .forEach(action);
    } catch (UncheckedIOException e) {
        throw e.getCause();
    }
}
~~~

Ví dụ chuyển UncheckedIOException về IOException cho caller. Consumer không khai báo checked exception, vì vậy nếu action cần I/O thì phải xử lý lỗi bên trong callback hoặc dùng một functional interface riêng có throws IOException.

Một lựa chọn khác là dùng FileVisitor khi muốn callback có checked IOException và chính sách lỗi từng entry rõ ràng. Không thiết kế một API trả Stream mà không nói rõ ai phải đóng nó.

## 19. Chọn API theo yêu cầu

| Nhu cầu | API phù hợp | Lý do |
| --- | --- | --- |
| Duyệt entry trực tiếp và quản lý vòng đời tường minh | DirectoryStream | Iterator và close rõ ràng |
| Dùng Stream cho nội dung một thư mục | Files.list | Pipeline Stream, không đệ quy |
| Duyệt cây thư mục với pipeline Stream | Files.walk | Lazy traversal và filter/map/limit |
| Lọc dựa trên BasicFileAttributes | Files.find | Predicate nhận cả Path và attributes |
| Kiểm soát callback, lỗi từng entry, skip subtree hoặc terminate | Files.walkFileTree | FileVisitor và FileVisitResult |
| Cần xử lý số lượng rất lớn mà không giữ toàn bộ kết quả | DirectoryStream, Files.walk hoặc walkFileTree theo cách streaming | Xử lý từng entry, đóng tài nguyên sớm |

Không có API nào tự loại bỏ nhu cầu quản lý file descriptor. Khác biệt chính là abstraction, khả năng điều khiển traversal và cách ownership được thể hiện.

## 20. Checklist vận hành

- [ ] DirectoryStream luôn nằm trong try-with-resources.
- [ ] Files.list và Files.walk Stream luôn được đóng.
- [ ] Short-circuit operation như findFirst hoặc anyMatch vẫn nằm trong khối đóng Stream.
- [ ] Không trả Stream đã đóng hoặc không chuyển ownership rõ ràng cho caller.
- [ ] Không materialize toàn bộ cây thư mục nếu số lượng entry không có giới hạn.
- [ ] Dùng maxDepth khi không cần duyệt sâu toàn bộ.
- [ ] Hiểu mặc định không theo symbolic link của Files.walk.
- [ ] Chỉ bật FOLLOW_LINKS khi có yêu cầu và xử lý FileSystemLoopException.
- [ ] Bắt UncheckedIOException trong quá trình tiêu thụ Stream.
- [ ] Phân biệt lỗi traversal với lỗi xử lý từng file.
- [ ] Đóng reader/input stream của từng file trong callback.
- [ ] Giới hạn số traversal đồng thời và thời gian giữ handle.
- [ ] Không giả định thứ tự entry hoặc snapshot nhất quán.
- [ ] Dùng walkFileTree khi cần skip subtree, xử lý visitFileFailed hoặc điều khiển traversal chi tiết.
- [ ] Có metric cho số entry, duration, lỗi và file descriptor/handle.

DirectoryStream, Files.list và Files.walk đều cần quản lý vòng đời tài nguyên. DirectoryStream phù hợp cho một thư mục; Files.list cung cấp Stream cho entry cấp một; Files.walk duyệt cây thư mục lazy và phải được đóng ngay cả khi pipeline dừng sớm. Khi cần xử lý lỗi từng entry hoặc điều khiển nhánh traversal, Files.walkFileTree cung cấp FileVisitor rõ ràng hơn. Đóng đúng lúc, giới hạn độ sâu và concurrency, cùng với ownership minh bạch giúp tránh giữ file descriptor hoặc directory handle quá lâu.
