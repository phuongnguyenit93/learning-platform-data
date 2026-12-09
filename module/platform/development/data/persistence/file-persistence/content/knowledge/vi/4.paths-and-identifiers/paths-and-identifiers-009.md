# Phân biệt so sánh tên đường dẫn và kiểm tra cùng một tệp

Hai đường dẫn có thể viết khác nhau nhưng cùng dẫn đến một tệp. Ngược lại, hai đường dẫn có vẻ giống nhau vẫn có thể được hệ thống tệp xem là hai mục khác nhau. Khi làm việc với Java NIO, cần phân biệt **so sánh giá trị đường dẫn** với **kiểm tra danh tính tệp trên hệ thống tệp**.

`Path.equals()` và `Path.compareTo()` so sánh cách biểu diễn đường dẫn theo quy tắc của provider. Chúng không đọc nội dung tệp và không xác minh hai đường dẫn có cùng đối tượng lưu trữ hay không. `Files.isSameFile()` thực hiện kiểm tra ở mức hệ thống tệp để xác định hai đường dẫn có cùng trỏ đến một tệp hay không, bao gồm các trường hợp liên kết tượng trưng hoặc liên kết cứng khi provider hỗ trợ.

Phân biệt này quan trọng khi ứng dụng kiểm tra trùng lặp, tránh xử lý một tệp nhiều lần, xác định đường dẫn an toàn, quản lý backup hoặc cập nhật dữ liệu bền vững. Nếu dùng phép so sánh chuỗi thay cho kiểm tra đúng tầng, ứng dụng có thể bỏ sót alias, xử lý trùng một đối tượng hoặc đưa ra quyết định bảo mật sai.

## Hai khái niệm khác nhau: đường dẫn và tệp

`Path` mô tả cách định vị một mục trong một `FileSystem`. Nó gồm root (nếu có) và các thành phần tên. Ví dụ:

```java
Path first = Path.of("data", "orders.json");
Path second = Path.of("data", ".", "orders.json");
```

Hai đối tượng này biểu diễn hai chuỗi thành phần có cách viết khác nhau. Chúng có thể được rút gọn về cùng dạng cú pháp bằng `normalize()`, nhưng điều đó chưa nói gì về đối tượng thực tế trên đĩa.

Một mục tên trong thư mục có thể dẫn đến dữ liệu theo nhiều cách:

- Một tên thông thường trỏ đến một tệp thông thường.
- Một symbolic link chứa đường dẫn đến mục khác; khi đi theo link, ứng dụng truy cập đích.
- Nhiều hard link là nhiều tên khác nhau cùng trỏ trực tiếp đến một đối tượng tệp.
- Các bí danh của hệ thống tệp, cách viết hoa/thường hoặc quy tắc chuẩn hóa Unicode có thể khiến những đường dẫn khác chuỗi vẫn định vị cùng một mục, tùy nền tảng.

Vì vậy, cần xác định câu hỏi đang muốn trả lời:

- Hai đối tượng `Path` có cùng cách biểu diễn theo provider không?
- Hai đường dẫn có cùng dạng cú pháp sau khi rút gọn không?
- Hai đường dẫn có cùng đường dẫn tuyệt đối hoặc đường dẫn thực không?
- Hai đường dẫn hiện đang xác định cùng một đối tượng tệp trên hệ thống tệp không?

Mỗi câu hỏi cần API khác nhau.

## So sánh giá trị bằng `Path.equals()`

`Path.equals()` kiểm tra hai đối tượng đường dẫn có bằng nhau theo quy tắc của provider hay không. Phép so sánh này làm việc trên cấu trúc đường dẫn, không cần đọc tệp hoặc kiểm tra tệp có tồn tại.

```java
Path a = Path.of("data", "orders.json");
Path b = Path.of("data", "orders.json");
Path c = Path.of("data", ".", "orders.json");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // thường là false trước khi normalize
System.out.println(a.normalize().equals(c.normalize())); // true
```

Ví dụ minh họa cách biểu diễn đường dẫn theo provider mặc định. Quy tắc chi tiết về chữ hoa/thường, dấu phân cách hoặc thành phần tên có thể khác giữa các provider và hệ thống tệp.

Những điều `equals()` không làm:

- Không kiểm tra tệp có tồn tại.
- Không đi theo symbolic link.
- Không phát hiện hard link.
- Không xác minh hai đường dẫn nằm trên cùng một đối tượng lưu trữ.
- Không so sánh nội dung của hai tệp.

Nếu hai đường dẫn khác nhau về cú pháp nhưng cùng trỏ đến một tệp, `equals()` có thể trả về `false`. Chẳng hạn, một đường dẫn có thể đi qua symbolic link, hoặc hai tên có thể là hard link của nhau.

## Thứ tự từ điển bằng `Path.compareTo()`

`Path.compareTo()` so sánh đường dẫn theo thứ tự tự nhiên do provider định nghĩa. Nó hữu ích khi cần sắp xếp danh sách đường dẫn hoặc dùng cấu trúc dữ liệu có thứ tự. Kết quả âm, bằng không hoặc dương thể hiện thứ tự tương đối giữa hai giá trị đường dẫn.

```java
List<Path> paths = new ArrayList<>(List.of(
    Path.of("data", "b.json"),
    Path.of("data", "a.json"),
    Path.of("data", "c.json")
));

Collections.sort(paths);
```

`compareTo()` không phải phép kiểm tra danh tính tệp. Kết quả so sánh bằng không chỉ có ý nghĩa theo quy tắc so sánh của `Path`; không nên dùng nó để phát hiện hai tên khác nhau có cùng inode hoặc cùng đối tượng tệp.

Chỉ so sánh các đường dẫn tương thích với cùng provider. Theo hợp đồng của `Path.compareTo()`, so sánh hai đường dẫn không cùng kiểu/provider có thể ném `ClassCastException`. Thứ tự cũng không nhất thiết là thứ tự nghiệp vụ mong muốn: tên `file-10` có thể đứng trước `file-2` theo thứ tự chuỗi.

## Chuẩn hóa cú pháp trước khi so sánh

`normalize()` loại bỏ các thành phần `.` và rút gọn một số cặp thành phần với `..` theo cú pháp đường dẫn. Nó không truy cập hệ thống tệp và không phân giải symbolic link.

```java
Path a = Path.of("data", "customers", "..", "orders.json");
Path b = Path.of("data", "orders.json");

boolean sameSyntaxAfterNormalization =
    a.normalize().equals(b.normalize());
```

Đây là phép kiểm tra hữu ích nếu ứng dụng muốn loại bỏ khác biệt cú pháp trước khi so sánh. Tuy nhiên, nó chỉ chứng minh hai đường dẫn rút gọn thành cùng cách biểu diễn theo provider. Nó không chứng minh tệp tồn tại hoặc hai đường dẫn đang trỏ đến cùng đối tượng.

### Vì sao `normalize()` không phát hiện alias?

Giả sử `data/current` là symbolic link đến `data/releases/v5`. Hai đường dẫn sau có thể truy cập cùng một tệp:

```text
data/current/settings.json
data/releases/v5/settings.json
```

`normalize()` không biết `current` là symbolic link nên hai kết quả chuẩn hóa vẫn có thể khác nhau. Tương tự, hai hard link có tên khác nhau không thể được nhận diện bằng cách rút gọn thành phần `.` và `..`.

Không dùng `normalize().equals()` làm thay thế cho `Files.isSameFile()` khi câu hỏi là hai đường dẫn có cùng đối tượng tệp hay không.

## Chuyển sang đường dẫn tuyệt đối hoặc đường dẫn thực

`toAbsolutePath()` chuyển đường dẫn tương đối thành đường dẫn tuyệt đối theo thư mục làm việc hiện tại và quy tắc provider. Nó không yêu cầu mục cuối tồn tại và không mặc định phân giải symbolic link.

`toRealPath()` truy cập hệ thống tệp để phân giải đường dẫn thực. Theo mặc định, phương thức đi theo symbolic link và yêu cầu đường dẫn có thể phân giải được. Hai đường dẫn trỏ qua symbolic link có thể cho cùng kết quả `toRealPath()`.

```java
Path requested = Path.of("data", "current", "settings.json");
Path absolute = requested.toAbsolutePath();
Path real = requested.toRealPath();
```

Không nên xem `toRealPath()` là cách duy nhất để nhận biết cùng một tệp. Hai hard link có thể cho hai đường dẫn thực khác nhau vì chúng là hai tên riêng biệt của cùng đối tượng. Trong trường hợp này, `Files.isSameFile()` có thể trả về `true` dù `toRealPath()` trả về hai giá trị khác nhau.

| Phép so sánh | Điều được xác định | Có phát hiện hard link? | Có theo symbolic link? |
|---|---|---:|---:|
| `Path.equals()` | Giá trị đường dẫn theo provider | Không | Không |
| `Path.compareTo()` | Thứ tự đường dẫn theo provider | Không | Không |
| `normalize().equals()` | Cùng biểu diễn sau rút gọn cú pháp | Không | Không |
| `toAbsolutePath().equals()` | Cùng biểu diễn tuyệt đối | Không | Không mặc định |
| `toRealPath().equals()` | Cùng đường dẫn thực đã phân giải | Không bảo đảm | Có, mặc định |
| `Files.isSameFile()` | Cùng đối tượng tệp hiện tại | Có, nếu provider hỗ trợ | Có, theo cách phân giải của provider |

## Kiểm tra cùng một tệp bằng `Files.isSameFile()`

Khi cần biết hai đường dẫn có xác định cùng một tệp hay không, dùng `Files.isSameFile(path1, path2)`:

```java
Path first = Path.of("data", "orders.json");
Path alias = Path.of("data", "orders-copy.json");

if (Files.isSameFile(first, alias)) {
    System.out.println("Hai đường dẫn cùng trỏ đến một tệp");
} else {
    System.out.println("Hai đường dẫn xác định các tệp khác nhau");
}
```

Phương thức kiểm tra ở mức hệ thống tệp. Nó có thể nhận biết hai hard link là cùng tệp, và một symbolic link với đích của nó là cùng tệp khi link được phân giải. Khả năng và chi phí cụ thể phụ thuộc provider cùng hệ thống tệp.

Một số điểm cần lưu ý:

- Nếu hai `Path` bằng nhau theo `equals()`, API có thể trả về `true` mà không cần xác minh mục có tồn tại.
- Với các đường dẫn khác nhau, provider có thể cần truy cập hệ thống tệp để xác định danh tính.
- Với hai đường dẫn khác nhau, nếu một hoặc cả hai mục không tồn tại thì kết quả có thể là `false`; lỗi truy cập hoặc lỗi I/O có thể làm phương thức ném `IOException`.
- Nếu hai đường dẫn thuộc provider khác nhau, API trả về `false` theo hợp đồng của `Files.isSameFile()`.
- Phương thức không so sánh nội dung. Hai tệp có byte giống hệt nhau nhưng là hai đối tượng độc lập vẫn có thể cho kết quả `false`.
- Kết quả phản ánh trạng thái tại thời điểm kiểm tra. Tên hoặc đối tượng có thể bị thay thế sau đó.

### Phân biệt cùng tệp và cùng nội dung

Đây là hai câu hỏi hoàn toàn khác nhau:

**Cùng tệp:** hai đường dẫn định vị cùng một đối tượng lưu trữ. Hard link là ví dụ điển hình.

**Cùng nội dung:** hai đối tượng khác nhau có cùng dãy byte tại thời điểm đọc. Có thể so sánh kích thước và checksum, hoặc đọc từng byte để xác minh. Checksum có xác suất va chạm nên nếu yêu cầu chắc chắn tuyệt đối, cần so sánh nội dung đầy đủ sau khi dùng checksum để lọc nhanh.

```java
boolean sameFile = Files.isSameFile(pathA, pathB);
boolean sameSize = Files.size(pathA) == Files.size(pathB);
```

Hai biến trên trả lời hai câu hỏi khác nhau. Cùng kích thước không chứng minh cùng nội dung; cùng checksum không chứng minh cùng đối tượng tệp; cùng đối tượng tệp thì nội dung được chia sẻ tại thời điểm truy cập, nhưng có thể thay đổi khi một tên khác ghi vào.

## Ví dụ nhận biết symbolic link và hard link

Giả sử có ba tên:

```text
data/
  report.bin          (tên gốc)
  report-hard.bin     (hard link của report.bin)
  report-link.bin     (symbolic link đến report.bin)
```

Có thể kiểm tra:

```java
Path original = Path.of("data/report.bin");
Path hard = Path.of("data/report-hard.bin");
Path symbolic = Path.of("data/report-link.bin");

System.out.println(Files.isSameFile(original, hard));
System.out.println(Files.isSameFile(original, symbolic));
System.out.println(Files.isSymbolicLink(symbolic));
```

Nếu hệ thống tệp và quyền truy cập hỗ trợ các liên kết này, hai phép `isSameFile` có thể trả về `true`, trong khi `isSymbolicLink(symbolic)` trả về `true` chỉ với mục link. `isSameFile` trả lời về đối tượng đích; `isSymbolicLink` trả lời về loại mục tên.

Muốn đọc thuộc tính của chính link thay vì đích, dùng `NOFOLLOW_LINKS`:

```java
BasicFileAttributes linkAttributes = Files.readAttributes(
    symbolic,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

System.out.println(linkAttributes.isSymbolicLink());
```

Khi dùng `Files.readAttributes` mặc định, symbolic link thường được theo đến đích. Với dangling link, việc đọc thuộc tính theo mặc định có thể thất bại vì đích không tồn tại; đọc với `NOFOLLOW_LINKS` cho phép kiểm tra mục link còn tồn tại hay không theo hỗ trợ của provider.

## `fileKey()` và giới hạn của định danh tệp

`BasicFileAttributes.fileKey()` có thể trả về một đối tượng dùng để nhận dạng tệp trên hệ thống tệp. Trên một số nền tảng, khóa này có thể dựa trên thông tin như device và inode; trên nền tảng khác, cách biểu diễn khác nhau.

```java
BasicFileAttributes attributes = Files.readAttributes(
    path,
    BasicFileAttributes.class
);

Object fileKey = attributes.fileKey();
```

Không nên xem `fileKey()` như ID toàn cục hoặc định danh vĩnh viễn:

- Provider có thể không hỗ trợ và trả về `null`.
- Giá trị là opaque; không nên phân tích cấu trúc nội bộ hoặc phụ thuộc vào định dạng chuỗi.
- Khóa có thể chỉ có ý nghĩa trong một hệ thống tệp hoặc trong khoảng thời gian nhất định.
- Sau khi tệp bị xóa, hệ thống có thể tái sử dụng định danh nội bộ cho tệp khác.
- Di chuyển, sao chép, khôi phục hoặc thay thế tệp có thể tạo ra khóa khác.

Nếu cần ID nghiệp vụ ổn định, hãy lưu ID do ứng dụng tạo trong metadata hoặc nội dung bản ghi. Dùng `fileKey()` như tín hiệu kỹ thuật tạm thời khi provider hỗ trợ, không thay thế ID nghiệp vụ.

## Tính chất nền tảng ảnh hưởng đến so sánh

Hai đường dẫn giống nhau về mặt chữ có thể được xử lý khác nhau tùy hệ thống tệp:

- **Phân biệt chữ hoa/thường:** một hệ thống tệp có thể xem `Report.txt` và `report.txt` là hai tên khác nhau; hệ thống khác có thể xem chúng là cùng tên.
- **Unicode:** cùng một ký tự hiển thị có thể có biểu diễn Unicode dạng dựng sẵn hoặc dạng ký tự cơ sở cộng dấu kết hợp. Provider hoặc hệ thống tệp có thể chuẩn hóa hoặc so sánh chúng theo quy tắc riêng.
- **Tên bí danh và short name:** một số nền tảng có thể cung cấp nhiều cách biểu diễn tên cho cùng mục, chẳng hạn tên ngắn tương thích cũ.
- **Mount point và volume:** một thư mục có thể là điểm gắn một hệ thống tệp khác. Hai đường dẫn có vẻ gần nhau trong cây thư mục không nhất thiết thuộc cùng volume.
- **Provider Java khác nhau:** `Path` từ default file system và `Path` từ một provider tùy chỉnh, ZIP hoặc bộ nhớ ảo không nhất thiết có thể so sánh trực tiếp.

Vì vậy, không tự chuyển tất cả tên thành chữ thường, không tự bỏ dấu và không chuẩn hóa chuỗi theo locale mặc định rồi coi kết quả là định danh tệp. Những phép biến đổi đó có thể làm hai tên hợp lệ khác nhau trở thành cùng một chuỗi hoặc khiến ứng dụng không tìm thấy mục trên hệ thống tệp phân biệt chữ hoa/thường.

## Chọn API theo câu hỏi cần trả lời

| Câu hỏi | API phù hợp | Ghi chú |
|---|---|---|
| Hai đối tượng Path có cùng biểu diễn không? | `Path.equals()` | Không kiểm tra sự tồn tại |
| Cần sắp xếp các đường dẫn? | `Path.compareTo()` hoặc `Comparator` | Thứ tự theo provider, không phải thứ tự nghiệp vụ mặc định |
| Khác biệt chỉ do `.` hoặc `..`? | `normalize()` rồi `equals()` | Chỉ so sánh cú pháp |
| Cần đường dẫn tuyệt đối? | `toAbsolutePath()` | Dựa trên working directory, không phân giải link |
| Cần đường dẫn đã phân giải trên đĩa? | `toRealPath()` | Mặc định theo symbolic link; cần mục có thể phân giải |
| Hai đường dẫn có cùng tệp hiện tại? | `Files.isSameFile()` | Truy cập hệ thống tệp; có thể phát hiện hard link |
| Mục có phải symbolic link? | `Files.isSymbolicLink()` hoặc attributes với `NOFOLLOW_LINKS` | Kiểm tra mục link, không chỉ đích |
| Cần khóa nhận dạng do provider cung cấp? | `BasicFileAttributes.fileKey()` | Có thể null, opaque và không bền vững |
| Hai tệp có cùng nội dung? | So sánh byte hoặc checksum rồi xác minh | Không phải kiểm tra danh tính tệp |

## Những lỗi thường gặp

1. **Dùng `Path.equals()` để phát hiện hard link.** Hai tên hard link khác nhau thường không bằng nhau về giá trị đường dẫn. Dùng `Files.isSameFile()`.
2. **Dùng `toRealPath().equals()` để thay cho `isSameFile()`.** Cách này có thể nhận ra alias qua symbolic link, nhưng không nhận ra hai hard link có đường dẫn thực khác nhau.
3. **Dùng so sánh chuỗi để so sánh đường dẫn.** Chuỗi bỏ qua quy tắc provider, root, thành phần đường dẫn và khác biệt nền tảng.
4. **Cho rằng cùng kích thước hoặc checksum là cùng tệp.** Những phép kiểm tra đó nói về nội dung, không nói về danh tính đối tượng.
5. **Lưu `fileKey()` như định danh lâu dài.** Khóa có thể không được hỗ trợ hoặc thay đổi sau khi thay thế, di chuyển hay khôi phục.
6. **Dùng kết quả `isSameFile()` như bảo đảm cho thao tác sau đó.** Một tiến trình khác có thể đổi tên hoặc thay thế mục sau khi kiểm tra.

## Ảnh hưởng đến lưu trữ dữ liệu bền vững

Khi lưu dữ liệu bằng tệp, cùng một đối tượng có thể được truy cập qua nhiều tên. Nếu ứng dụng lập chỉ mục theo đường dẫn, nó có thể vô tình lập chỉ mục cùng dữ liệu nhiều lần. Nếu ứng dụng dùng `Path.equals()` để loại trùng, các alias qua symbolic link hoặc hard link vẫn có thể lọt qua.

Một số tình huống thực tế:

- **Tránh xử lý trùng:** công cụ quét thư mục có thể cần nhận biết các đường dẫn khác nhau nhưng cùng tệp để tránh đọc hoặc băm cùng dữ liệu nhiều lần.
- **Backup:** cần quyết định giữ cấu trúc link, sao chép nội dung đích hay tạo bản sao độc lập. `isSameFile()` giúp phát hiện alias tại thời điểm kiểm tra nhưng không thay thế chính sách backup.
- **Atomic replacement:** khi thay thế một tên hard link bằng tệp tạm, tên đó có thể tách khỏi các hard link còn lại. Các tên còn lại vẫn trỏ đến dữ liệu cũ.
- **Khóa:** khóa theo chuỗi đường dẫn có thể không phối hợp được nếu hai tiến trình dùng hai alias khác nhau của cùng tệp. Cần quy ước khóa ổn định hoặc cơ chế điều phối phù hợp.
- **Kiểm soát truy cập:** so sánh đường dẫn không chứng minh đối tượng nằm trong thư mục cho phép. Phải xét symbolic link, quyền thư mục và rủi ro TOCTOU.

Đặc biệt, `Files.isSameFile()` là một phép kiểm tra trạng thái hiện tại, không phải khóa đối tượng hoặc giao dịch. Nếu cần đọc hoặc ghi nhất quán, hãy mở tệp bằng channel/stream phù hợp, phối hợp khóa và thiết kế vòng đời tên tệp để tránh thay thế không kiểm soát trong khi thao tác đang diễn ra.

## Ví dụ hàm kiểm tra an toàn có xử lý lỗi

Một hàm tiện ích có thể trả về kết quả cùng trạng thái lỗi thay vì giả định mọi đường dẫn đều truy cập được:

```java
static boolean sameFile(Path first, Path second) throws IOException {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    return Files.isSameFile(first, second);
}
```

Đoạn mã minh họa giữ nguyên lỗi I/O để caller xử lý theo nghiệp vụ. Theo hợp đồng API, hai đường dẫn thuộc provider khác nhau cho kết quả `false`. Không nên bắt mọi ngoại lệ rồi trả về `false`, vì khi đó lỗi quyền hoặc lỗi thiết bị sẽ bị hiểu nhầm thành hai tệp khác nhau.

## Quy trình ra quyết định

Trước khi so sánh hai đường dẫn, hãy xác định mục tiêu:

1. **So sánh cách viết?** Dùng `Path.equals()`; nếu muốn bỏ thành phần cú pháp dư thừa, chuẩn hóa cả hai trước.
2. **Sắp xếp danh sách đường dẫn?** Dùng `compareTo()` hoặc comparator theo tên/metadata nghiệp vụ; đừng diễn giải thứ tự đó là danh tính.
3. **So sánh vị trí sau khi phân giải symbolic link?** Dùng `toRealPath()` rồi so sánh, nhưng nhớ rằng hard link vẫn có thể có hai real path khác nhau.
4. **Xác định hai tên có cùng đối tượng tệp?** Dùng `Files.isSameFile()` và xử lý trường hợp không tồn tại, lỗi I/O hoặc provider không hỗ trợ.
5. **So sánh dữ liệu?** Đọc nội dung hoặc dùng checksum có bước xác minh phù hợp; không dùng `isSameFile()`.
6. **Dùng kết quả cho quyết định bảo mật hoặc cập nhật?** Tính đến symbolic link, quyền thư mục và thay đổi đồng thời; một lần kiểm tra không loại bỏ TOCTOU.

## Kết luận

`Path.equals()` và `compareTo()` so sánh cách biểu diễn đường dẫn theo provider; `normalize()` chỉ rút gọn cú pháp; `toRealPath()` phân giải đường dẫn trên hệ thống tệp nhưng không hợp nhất các hard link thành một tên duy nhất. Khi cần biết hai đường dẫn có cùng đối tượng tệp hiện tại hay không, dùng `Files.isSameFile()`. Khi cần biết nội dung có giống nhau hay không, so sánh byte hoặc checksum. Chọn đúng phép kiểm tra giúp ứng dụng tránh xử lý trùng, quản lý alias và bảo vệ dữ liệu tệp đáng tin cậy hơn.
