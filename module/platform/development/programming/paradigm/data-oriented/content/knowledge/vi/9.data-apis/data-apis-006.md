# Chọn hợp đồng trả về ảnh chụp, khung nhìn hoặc luồng dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **ảnh chụp dữ liệu (snapshot)**, **khung nhìn dữ liệu (view)** và **luồng dữ liệu (stream)** theo điều mà người gọi có thể quan sát.
- Xác định rõ các cam kết về **thời điểm nhất quán**, **quyền sửa**, **thứ tự**, **vòng đời**, **tái sử dụng** và **xử lý lỗi**.
- Thiết kế API trả về dữ liệu ổn định mà không vô tình làm lộ trạng thái biến đổi của hệ thống.
- Chọn giữa trả về toàn bộ tập, một phần dữ liệu đang sống, các trang kết quả hay một luồng được tiêu thụ dần theo quy mô và kiểu truy cập.
- Phân tích ảnh hưởng của sao chép, cấp phát, tính cục bộ bộ nhớ, xử lý theo lô và áp lực từ bên nhận đối với lựa chọn API.

Bài thuộc chương **API dữ liệu** của **DATA_ORIENTED_PROGRAMMING**. Tư duy lập trình lấy dữ liệu làm trung tâm không yêu cầu tất cả dữ liệu luôn bất biến hoặc mọi API đều trả về mảng. Điều quan trọng là **biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi khó kiểm soát và tách phép xử lý khỏi nơi lưu dữ liệu**. Ba dạng trả về trong bài giải quyết ba nhu cầu khác nhau: làm việc với một phiên bản, quan sát nguồn hiện tại, hoặc xử lý dữ liệu đến dần.

## 1. Cùng một dữ liệu, ba kỳ vọng khác nhau

Giả sử một nền tảng học tập quản lý các khóa học:

- Trang báo cáo cần danh sách khóa học tại thời điểm bắt đầu tạo báo cáo. Nếu có khóa học được thêm sau đó, báo cáo vẫn phải dựa trên cùng phiên bản.
- Màn hình quản trị cần kiểm tra trạng thái danh mục hiện tại mỗi lần mở hoặc làm mới.
- Chức năng xuất dữ liệu cần đọc hàng triệu dòng khóa học mà không giữ toàn bộ dữ liệu trong bộ nhớ cùng lúc.

Nếu một phương thức được đặt tên đơn giản là **getCourses()**, người gọi không biết nó đáp ứng kỳ vọng nào. API cần nói rõ **dữ liệu nào được trả về và giá trị ấy có thể thay đổi, được đọc bao nhiêu lần, có cần đóng và có thể đầy đủ ngay hay không**.

Một cách tách ý nghĩa:

| Hình thức | Câu hỏi của người gọi | Cam kết trọng tâm |
|---|---|---|
| **Snapshot** | “Cho tôi trạng thái ở một mốc nhất định.” | Nội dung của phiên bản được chốt theo hợp đồng |
| **View** | “Cho tôi cách quan sát dữ liệu nguồn.” | Kết quả có thể phụ thuộc trạng thái nguồn khi đọc |
| **Stream** | “Cho tôi từng phần tử theo quá trình tiêu thụ.” | Cách phát phần tử, vòng đời, thứ tự và lỗi khi đang đọc |

**Không nên suy ra hình thức chỉ từ kiểu trả về**. Một **List** có thể là snapshot, một view không cho sửa hoặc một danh sách có thể sửa. Một **Stream** cũng có thể được tạo từ snapshot ổn định, hoặc từ nguồn đang thay đổi. Hợp đồng phải định nghĩa ngữ nghĩa, không chỉ nêu tên kiểu.

## 2. Sáu câu hỏi cốt lõi khi thiết kế hợp đồng

Trước khi chọn snapshot, view hay stream, hãy trả lời:

1. **Tính nhất quán:** Một lần gọi nhìn thấy dữ liệu tại một mốc thời gian, tại các mốc khác nhau, hay không có bảo đảm nhất quán nào?
2. **Quyền sở hữu và thay đổi:** Người gọi có thể sửa kết quả không? Có nơi khác sửa nguồn và làm nội dung kết quả thay đổi được không?
3. **Tính đầy đủ:** Kết quả được nạp toàn bộ, chỉ là một cửa sổ vào nguồn, hay các phần tử đến dần?
4. **Thứ tự:** Có thứ tự được cam kết không? Nếu có, theo khóa hoặc tiêu chí nào?
5. **Vòng đời:** Kết quả dùng lại nhiều lần được không? Có phải đóng tài nguyên, hủy đăng ký hoặc đặt thời hạn hiệu lực không?
6. **Lỗi và áp lực:** Lỗi có thể phát sinh lúc trả về hay giữa lúc đọc? Bên nhận chậm thì bên phát làm gì?

Ngoài sáu điểm trên, còn cần nêu rõ **kiểu phần tử**, trường tùy chọn, ý nghĩa của giá trị thiếu, ràng buộc xác thực và chính sách phân trang. Đó là hợp đồng dữ liệu chung cho cả ba lựa chọn.

## 3. Snapshot: trả về một phiên bản dữ liệu

**Snapshot** là kết quả thể hiện một trạng thái đã được chốt theo một mốc hoặc phiên bản. Khi nguồn thay đổi sau khi chụp, nội dung snapshot đã công bố không thay đổi theo cách làm mất cam kết đó.

Ví dụ: báo cáo tháng cần giá khóa học tại thời điểm chốt dữ liệu. Nếu giá bị sửa trong lúc báo cáo đang chạy, kết quả từ một snapshot hợp lệ vẫn dựa trên trạng thái đã chọn.

### 3.1. Sao chép cấu trúc để chụp trạng thái

Trong Java 17:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("C-101", "C-102"));
List<String> snapshot = List.copyOf(source);

source.add("C-103");

System.out.println(source);   // [C-101, C-102, C-103]
System.out.println(snapshot); // [C-101, C-102]
~~~

**List.copyOf** tạo kết quả không sửa được với tập phần tử và thứ tự tương ứng thời điểm gọi. Thay đổi cấu trúc danh sách nguồn về sau không tác động đến snapshot. API có thể tái sử dụng cấu trúc đầu vào thích hợp trong một số trường hợp; **cam kết cần dựa vào ngữ nghĩa, không dựa vào việc cấp phát đối tượng mới**.

Tuy vậy, sao chép này thường là **sao chép nông**. Nó không tự động tạo bản sao các đối tượng phần tử có thể sửa:

~~~java
StringBuilder title = new StringBuilder("Dữ liệu");
List<StringBuilder> source = new ArrayList<>(List.of(title));
List<StringBuilder> snapshot = List.copyOf(source);

title.append(" nâng cao");
System.out.println(snapshot.get(0)); // Dữ liệu nâng cao
~~~

Vì cả hai danh sách tham chiếu tới cùng **StringBuilder**, nội dung quan sát được vẫn thay đổi. Muốn snapshot thực sự ổn định với miền dữ liệu cần sử dụng **phần tử bất biến**, chuyển đổi phần tử sang giá trị hoặc sao chép những cấp có thể thay đổi theo một chính sách rõ ràng.

### 3.2. Chụp đúng một phiên bản trong môi trường đồng thời

**Không phải cứ gọi List.copyOf là có ảnh chụp nguyên tử**. Nếu một luồng khác đang thay đổi danh sách nguồn trong lúc sao chép, chương trình cần một cơ chế đảm bảo nhất quán: khóa, phân vùng quyền sở hữu, dữ liệu đã chốt hoặc snapshot của hệ thống lưu trữ có hỗ trợ phiên bản.

Ví dụ một danh mục được công bố bằng cách thay toàn bộ snapshot:

~~~java
import java.util.List;

record Course(String id, String title, boolean published) {}

record CatalogSnapshot(long revision, List<Course> courses) {
    CatalogSnapshot {
        courses = List.copyOf(courses);
    }
}

final class Catalog {
    private volatile CatalogSnapshot current =
        new CatalogSnapshot(0, List.of());

    CatalogSnapshot getSnapshot() {
        return current;
    }

    synchronized void publish(List<Course> replacement) {
        CatalogSnapshot old = current;
        CatalogSnapshot next = new CatalogSnapshot(
            old.revision() + 1,
            replacement
        );
        current = next;
    }
}
~~~

Mẫu trên cho thấy:

- Người đọc lấy **một đối tượng CatalogSnapshot** gồm phiên bản và danh sách tương ứng.
- Bản ghi **Course** chứa các giá trị bất biến theo cách biểu diễn của ví dụ; danh sách trong snapshot không được sửa qua API kết quả.
- **publish** chuẩn bị phiên bản mới trước khi thay tham chiếu **current**; việc gán vào biến **volatile** công bố phiên bản cho các lần đọc tiếp theo.
- Người gọi cũ vẫn giữ snapshot của phiên bản trước; không có chuyện danh sách của họ tự đổi thành phiên bản mới.

Mẫu này giả định bên gọi **publish** cung cấp một danh sách ổn định trong suốt lúc tạo bản sao; nếu đầu vào bị sửa đồng thời, phải giải quyết tính nhất quán ở ranh giới đầu vào. Chỉ **volatile** không làm cho phép tạo bản sao từ nguồn bất ổn trở nên nguyên tử.

### 3.3. Snapshot trong cơ sở dữ liệu

Một truy vấn trả về danh sách bản ghi không tự động có nghĩa **nhiều truy vấn** sẽ đọc đúng một phiên bản. Hệ quản trị cơ sở dữ liệu có thể hỗ trợ **MVCC**, snapshot của giao dịch hoặc mức cách ly cụ thể. Ngữ nghĩa thay đổi theo hệ quản trị, mức cách ly và thời điểm bắt đầu giao dịch/statement.

Nếu API phải ghép nhiều bảng thành một báo cáo nhất quán, cần xác định **toàn bộ truy vấn có cùng phạm vi snapshot hay không**. Một snapshot ở tầng ứng dụng không sửa được sau khi dựng vẫn có thể chứa các bản ghi lấy từ **những mốc khác nhau** nếu bước nạp không được thiết kế đúng.

Ví dụ hợp đồng rõ hơn:

> “Kết quả được tính từ dữ liệu catalog ở revision 42; mọi phần của báo cáo sử dụng cùng revision 42.”

Không nên ghi “nhất quán tuyệt đối” nếu cơ sở dữ liệu hoặc cơ chế dựng dữ liệu chưa thực sự bảo đảm điều đó.

### 3.4. Khi nào snapshot phù hợp?

Snapshot thường thích hợp cho:

- Báo cáo cần tái hiện chính xác.
- Tính toán nhiều bước trên cùng trạng thái đầu vào.
- API công bố cấu hình hoặc danh mục thay đổi theo phiên bản.
- Kết quả kiểm thử cần lặp lại.
- Chia sẻ dữ liệu chỉ đọc giữa các luồng sau khi công bố an toàn.

Đổi lại, chụp một bộ sưu tập lớn thường cần duyệt/sao chép các tham chiếu; giữ nhiều phiên bản cũng chiếm bộ nhớ. Nếu snapshot phải bao gồm mọi đối tượng con, chi phí có thể tăng nhiều hơn.

## 4. View: một cửa sổ quan sát dữ liệu

**View** là cách biểu diễn hoặc truy cập dữ liệu dựa trên một nguồn khác. Với **live view**, giá trị thấy được có thể phản ánh các thay đổi của nguồn sau khi view được tạo.

### 4.1. Unmodifiable view không phải snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("C-101"));
List<String> view = Collections.unmodifiableList(source);

source.add("C-102");

System.out.println(view); // [C-101, C-102]
// view.add("C-103"); // ném UnsupportedOperationException
~~~

Người nhận không được sửa danh sách **qua view**; người giữ tham chiếu **source** vẫn được sửa và kết quả đọc từ view có thể đổi. Một view do đó bảo vệ **quyền thao tác ở một đường truy cập**, không bảo đảm trạng thái đứng yên.

Việc bọc bằng **Collections.unmodifiableList** cũng không tự tạo sự đồng bộ giữa các luồng hoặc bảo đảm một lần duyệt nhìn thấy một phiên bản nhất quán khi nguồn bị sửa đồng thời.

### 4.2. View không nhất thiết luôn là “sống”

Từ **view** còn được dùng theo các nghĩa khác nhau:

- **Khung nhìn trực tiếp:** một lớp bọc hoặc vùng con tham chiếu đến nguồn, ví dụ **Collections.unmodifiableList** hoặc **subList** của một danh sách có thể sửa.
- **Khung nhìn chiếu (projection):** chỉ trình bày một số trường hoặc chuyển hình thức dữ liệu. Nó có thể được tính từ nguồn tại mỗi lần đọc, hoặc được vật hóa theo từng phiên bản.
- **Database view:** truy vấn được đặt tên trong SQL; việc dữ liệu được tính lại hay vật hóa phụ thuộc loại view và hệ quản trị.

Vì vậy, hợp đồng API phải chỉ rõ một view có **phản ánh cập nhật từ nguồn không**, có **cần tính lại không**, và **khi nào dữ liệu được đọc**. Chỉ đặt tên phương thức là **getView()** chưa đủ.

### 4.3. Rủi ro của live view và alias

Hai tham chiếu tới cùng nguồn tạo ra **aliasing**. Một nơi sửa có thể khiến một nơi khác nhìn thấy dữ liệu đổi ở giữa một thao tác:

~~~java
List<Integer> original = new ArrayList<>(List.of(10, 20));
List<Integer> view = Collections.unmodifiableList(original);

int before = view.size(); // 2
original.add(30);
int after = view.size();  // 3
~~~

Nếu một thuật toán tính tổng theo **before** rồi truy cập dữ liệu theo **after**, nó phải biết nguồn có thể thay đổi. Khi chỉ cần báo cáo tại một mốc, việc giữ live view làm hợp đồng khó suy luận hơn.

Nhưng live view vẫn hữu ích khi:

- Một bộ điều khiển duy nhất sở hữu nguồn và người nhận chỉ cần đọc.
- Nguồn thay đổi có kiểm soát và người gọi **muốn** thấy cập nhật hiện tại.
- Chi phí tạo snapshot liên tục cao hơn lợi ích nhất quán cần thiết.

Khi nhiều luồng cùng đọc/ghi, cần nêu chính sách khóa, phiên bản, cơ chế quan sát hoặc loại cấu trúc đồng thời phù hợp. Không nên phát live view của một cấu trúc thay đổi tự do rồi mô tả nó là “thread-safe”.

## 5. Stream: tiêu thụ dữ liệu theo tiến trình

**Stream** cung cấp dữ liệu dần cho người nhận, theo một nguồn và mô hình tiêu thụ cụ thể. Nó có thể giảm nhu cầu nạp toàn bộ tập dữ liệu một lần, nhưng không tự bảo đảm tính bất biến hay nhất quán.

Ví dụ cần đọc một tệp rất lớn để đếm dòng khác rỗng:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path input = Path.of("courses.txt");

try (Stream<String> lines = Files.lines(input, StandardCharsets.UTF_8)) {
    long nonEmptyCount = lines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonEmptyCount);
}
~~~

**Files.lines** cho phép duyệt các dòng mà không phải gọi **Files.readAllLines** để giữ toàn bộ tệp. Stream được đóng bằng **try-with-resources** để giải phóng tài nguyên nguồn. Lỗi I/O có thể phát sinh trong lúc tiêu thụ, sau khi đã tạo stream.

### 5.1. Stream trong Java là một pipeline tiêu thụ

Trong Java, **Stream** có những đặc điểm đáng chú ý:

- Thường **lười (lazy)**: các phép **map**, **filter** được thực thi khi có thao tác kết thúc như **count**, **collect**, **forEach**.
- Một stream chỉ dành cho **một lần tiêu thụ**; không dùng lại pipeline đã thực hiện terminal operation.
- Có thể xử lý đồng bộ theo kiểu kéo (pull). Java **Stream** không tự đồng nghĩa với một luồng bất đồng bộ có **backpressure**.
- Nhiều phép toán như **sorted** hoặc một số phép **distinct** có thể cần lưu trạng thái/buffer lớn; “stream” không bảo đảm bộ nhớ O(1).
- Thứ tự chỉ được bảo đảm khi **nguồn** và **phép xử lý** có hợp đồng thứ tự phù hợp. Stream song song có thể thay đổi cách thực thi và cách quan sát thứ tự ở một số thao tác.

Ví dụ không được tái sử dụng:

~~~java
Stream<Integer> numbers = Stream.of(1, 2, 3);
long count = numbers.count();

// numbers.findFirst(); // không được dùng lại sau terminal operation
~~~

Nếu nhiều phép xử lý cần đọc lại dữ liệu, hãy cung cấp **cách tạo stream mới từ nguồn** hoặc snapshot có thể duyệt lại, tùy quy mô và chi phí.

### 5.2. Dữ liệu của stream có thể thay đổi trong khi đọc

Một luồng đọc từ cơ sở dữ liệu, thiết bị hoặc tập sự kiện có thể nhận giá trị phát sinh ở các thời điểm khác nhau. Trừ khi nguồn được **chốt phiên bản**, luồng không nhất thiết thể hiện một snapshot duy nhất.

Ví dụ, một luồng sự kiện khóa học đang cập nhật là “thay đổi theo thời gian”, còn một luồng xuất lịch sử từ revision cố định là “dữ liệu từ một phiên bản được phát dần”. Cả hai đều có thể được gọi là stream, nhưng hợp đồng nhất quán rất khác nhau.

Tránh giả định **Stream** luôn cập nhật theo thời gian thực: stream từ **List.copyOf(source).stream()** chỉ duyệt một snapshot đã có; còn **Files.lines** đọc nội dung tệp khi tiêu thụ. Nguồn nào, thời điểm nào và chính sách thay đổi nào phải được ghi rõ.

### 5.3. Vòng đời và trách nhiệm đóng

Một stream có thể giữ:

- Tệp, socket hoặc con trỏ kết quả cơ sở dữ liệu.
- Bộ nhớ đệm trung gian.
- Kết nối đăng ký sự kiện hoặc bộ đếm trạng thái.

API phải chỉ rõ **ai sở hữu tài nguyên và ai phải đóng**. Nếu phương thức trả về stream gắn với con trỏ cơ sở dữ liệu, kết thúc giao dịch trước khi người gọi tiêu thụ có thể khiến luồng lỗi. Nếu người gọi không đóng, kết nối có thể bị giữ lâu ngoài dự kiến.

Một mẫu hợp đồng rõ ràng:

> “Phương thức trả về stream đọc một lần; bên gọi phải đóng stream sau khi xử lý. Lỗi đọc có thể xảy ra trong lúc duyệt. Thứ tự theo khóa tăng dần và kết quả được lấy từ revision được cung cấp.”

Với nguồn không cần tài nguyên ngoài, chẳng hạn stream từ danh sách, yêu cầu đóng có thể không cần thiết. Không áp dụng một chính sách vòng đời chung cho mọi stream.

### 5.4. Backpressure và bên nhận chậm

Trong hệ thống bất đồng bộ hoặc qua mạng, tốc độ bên phát và bên nhận có thể không bằng nhau. **Backpressure** là cơ chế để bên nhận giới hạn hoặc báo nhu cầu dữ liệu, giúp bên phát không đẩy vô hạn vào hàng đợi.

Nếu một dịch vụ phát 50.000 sự kiện/giây nhưng khách hàng chỉ xử lý được 5.000 sự kiện/giây, cần xác định một chính sách:

1. Làm chậm nguồn phát theo nhu cầu khi giao thức hỗ trợ.
2. Bộ đệm có kích thước giới hạn.
3. Gộp hoặc bỏ bớt sự kiện **chỉ khi miền nghiệp vụ cho phép**.
4. Từ chối, ngắt kết nối hoặc yêu cầu khách hàng tiếp tục bằng cursor sau.

Không thể đồng nhất việc gửi dữ liệu từng phần với có backpressure đầy đủ. **Reactive Streams**, một số giao thức message và cơ chế flow-control có thể hỗ trợ kiểm soát nhu cầu; **Java Stream** thông thường chủ yếu là pipeline pull đồng bộ, còn **SSE** chạy trên HTTP là cơ chế chuyển sự kiện theo một chiều với các hạn chế riêng.

## 6. Bảng chọn nhanh

| Tiêu chí | Snapshot | View | Stream |
|---|---|---|---|
| Dữ liệu ở mốc cố định? | Có, nếu chụp đúng theo hợp đồng | Không nhất thiết, tùy loại view | Không nhất thiết, tùy nguồn |
| Người nhận sửa được? | Nên quy định rõ; thường không sửa được | Có thể chỉ đọc, có thể có view cho phép sửa | Không áp dụng theo cùng nghĩa; thao tác trên nguồn cần API khác |
| Nạp toàn bộ trước khi trả về? | Thường có ở mức cấu trúc kết quả | Không nhất thiết | Thường không; tiêu thụ dần |
| Đọc lặp lại? | Thường có | Thường có, tùy nguồn và vòng đời | Thường phải tạo stream mới |
| Chi phí ban đầu | Có thể sao chép hoặc chốt phiên bản | Thường thấp nếu chỉ tạo lớp bọc | Thường thấp nếu tạo pipeline lười |
| Chi phí trong quá trình dùng | Tốn bộ nhớ giữ kết quả/phiên bản | Phụ thuộc truy cập nguồn | Phụ thuộc tốc độ nguồn, buffer, phép biến đổi, tài nguyên |
| Nguy cơ chính | Snapshot không nhất quán lúc chụp; phần tử còn sửa được | Thay đổi bên ngoài, alias, lỗi đồng thời | Lỗi giữa chừng, vòng đời tài nguyên, tiêu thụ một lần, quá tải |
| Phù hợp điển hình | Báo cáo, tính toán, cấu hình phiên bản | Giao diện đọc dữ liệu hiện tại do nguồn quản lý | Xuất dữ liệu lớn, nhập theo lô, xử lý sự kiện |

Không có cấu trúc “nhanh nhất” cho mọi bài toán. Một snapshot có thể **được phát dưới dạng stream**, hoặc một view có thể **được chụp thành snapshot** ở ranh giới công bố. Đây là các thuộc tính thiết kế có thể kết hợp; khi đặt tên hợp đồng, nên nói rõ cả hai chiều **nhất quán** và **cách tiêu thụ**.

## 7. Thiết kế API Java theo ý nghĩa nghiệp vụ

Giả sử hệ thống có một catalog phiên bản hóa như ví dụ trước. Thay vì một phương thức không rõ nghĩa, API có thể cung cấp:

~~~java
interface CatalogReadApi {
    // Dữ liệu được chốt ở một revision.
    CatalogSnapshot getSnapshot();

    // Đọc theo page trên một revision có sẵn.
    CoursePage getPage(long revision, String afterId, int limit);

    // Luồng dành cho xuất dữ liệu; caller phải đóng.
    Stream<Course> openExportStream(long revision);
}

record CoursePage(
    long revision,
    List<Course> items,
    String nextCursor
) {
    CoursePage {
        items = List.copyOf(items);
    }
}
~~~

Đây là **mô tả hợp đồng**, không phải triển khai đầy đủ. Đặc biệt:

- **getSnapshot** cần nói rõ phiên bản được chọn là thời điểm gọi hay một revision có thể truy xuất lại.
- **getPage** phải bảo đảm cursor và revision thuộc cùng một tập dữ liệu, nếu yêu cầu duyệt đầy đủ mà không bị trùng hoặc sót.
- **openExportStream** phải nêu cách giữ revision trong suốt quá trình đọc, tài nguyên cần đóng và lỗi có thể phát sinh giữa chừng.
- **Course** và các phần tử lồng nhau phải thỏa chính sách bất biến nếu muốn chia sẻ an toàn.

### 7.1. Khi cần view nội bộ

Giữa các thành phần chạy trong cùng tiến trình, một phương thức có thể trả về **view chỉ đọc của nguồn hiện tại**:

~~~java
List<String> mutableStorage = new ArrayList<>();
List<String> liveReadOnlyView =
    Collections.unmodifiableList(mutableStorage);
~~~

Chỉ chọn thiết kế này khi rõ ai sở hữu **mutableStorage**, khi nào nó được thay đổi, người đọc có đồng thời hay không và view sống đến lúc nào. Nếu các module không thể thống nhất những giới hạn đó, snapshot thường là hợp đồng dễ duy trì hơn.

### 7.2. Không để kiểu trả về che khuất ý nghĩa

Hai phương thức đều trả về **List<Course>** nhưng phải có tài liệu khác nhau:

~~~java
List<Course> currentView();     // có thể thay đổi khi nguồn cập nhật
List<Course> immutableCopy();   // cấu trúc không đổi sau khi gọi
~~~

Tên chỉ mang tính gợi ý. Tài liệu vẫn phải định nghĩa: dữ liệu con có thay đổi không, phiên bản của nguồn, thứ tự, quyền sửa và an toàn đồng thời. Nếu yêu cầu công khai nghiêm ngặt, có thể dùng kiểu riêng như **CatalogSnapshot** có trường **revision** để người gọi không quên xử lý phiên bản.

## 8. HTTP API: snapshot, phân trang và luồng

Qua HTTP, một response JSON thông thường là **nội dung đã được truyền trong một lần gọi**. Nó không tự trở thành live view duy trì liên kết tới bộ nhớ máy chủ. Muốn thấy trạng thái mới, khách hàng phải gọi lại, polling, hoặc dùng kênh thông báo thay đổi.

### 8.1. Trả snapshot có phiên bản

Ví dụ hợp đồng HTTP:

~~~http
GET /api/courses/snapshot
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-42"

{
  "revision": 42,
  "items": [
    {"id": "C-101", "title": "Tư duy dữ liệu"},
    {"id": "C-102", "title": "Thiết kế API"}
  ]
}
~~~

Số **revision** giúp xác định phiên bản miền dữ liệu. **ETag** là bộ định danh phiên bản của biểu diễn HTTP dùng cho yêu cầu có điều kiện, ví dụ **If-None-Match** khi kiểm tra thay đổi. Hai giá trị có thể liên quan nhưng không nhất thiết giống nhau: ETag có thể thay đổi vì định dạng trả về, nén, ngôn ngữ hoặc lựa chọn triển khai, dù dữ liệu miền không đổi.

Để cam kết snapshot ổn định, máy chủ cần xác định nguồn dữ liệu và phiên bản dùng khi tạo response. Chỉ gắn nhãn **revision** mà vẫn ghép các phần dữ liệu từ những mốc khác nhau sẽ không tạo ra tính nhất quán mong muốn.

### 8.2. Phân trang không tự bảo đảm cùng một snapshot

Giả sử client gọi:

~~~text
GET /api/courses?offset=0&limit=2   -> [A, B]

Giữa hai lần gọi, có khóa học mới X được chèn trước A.

GET /api/courses?offset=2&limit=2   -> [B, C]
~~~

Client nhìn thấy **B** hai lần; nếu dữ liệu bị xóa giữa các yêu cầu, có thể bị sót phần tử. Phân trang theo **offset** trên tập đang thay đổi có rủi ro trùng/sót.

Khi cần duyệt ổn định, hãy chọn hợp đồng **cursor + revision** hoặc một cơ chế snapshot/pin phiên bản:

~~~json
{
  "revision": 42,
  "items": [
    {"id": "C-101"},
    {"id": "C-102"}
  ],
  "nextCursor": "opaque-cursor-for-revision-42"
}
~~~

**Cursor** nên là token mờ với client; server chịu trách nhiệm mã hóa điều kiện tiếp tục và bảo vệ tính hợp lệ. Nếu revision đã hết thời hạn giữ lại, cần định nghĩa phản hồi cụ thể (ví dụ lỗi “snapshot expired” và cách bắt đầu lại), không âm thầm chuyển sang phiên bản mới nếu hợp đồng yêu cầu tính nhất quán.

Chỉ đổi từ offset sang keyset/cursor **không tự đủ** để bảo đảm snapshot nhất quán khi dữ liệu bị cập nhật hoặc xóa. Cần một phiên bản dữ liệu đã chốt, một truy vấn ổn định hoặc một bảo đảm tương đương.

### 8.3. Phát dữ liệu lớn bằng NDJSON

Nếu xuất hàng triệu khóa học, trả toàn bộ trong một JSON array có thể đòi hỏi máy chủ hoặc client giữ nhiều dữ liệu. Một API có thể phát từng bản ghi dưới dạng **NDJSON (newline-delimited JSON)**:

~~~http
GET /api/courses/export?revision=42
Accept: application/x-ndjson
~~~

~~~text
{"id":"C-101","title":"Tư duy dữ liệu"}
{"id":"C-102","title":"Thiết kế API"}
{"id":"C-103","title":"Tính cục bộ bộ nhớ"}
~~~

Mỗi dòng là một giá trị JSON độc lập. Client có thể xử lý lần lượt thay vì chờ tải đủ toàn bộ danh sách. Nhưng hợp đồng vẫn cần nói rõ:

- Dữ liệu có cố định ở **revision=42** trong suốt lần xuất không?
- Dòng nào là cuối cùng, dữ liệu có thứ tự theo ID hay thời gian?
- Lỗi sau khi đã truyền một số dòng được báo và xử lý thế nào?
- Client ngắt giữa chừng thì có cursor để tiếp tục không?
- Máy chủ có giới hạn bộ đệm và phản ứng với client chậm thế nào?

Truyền dữ liệu theo luồng giúp giảm nhu cầu **vật hóa** toàn bộ kết quả; nó không bảo đảm thao tác phía server ít bộ nhớ nếu xử lý trước đó đã tải toàn bộ.

### 8.4. Luồng sự kiện cập nhật

Đối với màn hình cần biết khóa học vừa đổi, một kênh **Server-Sent Events (SSE)** hoặc cơ chế sự kiện khác có thể phù hợp:

~~~text
id: 418
event: course-updated
data: {"courseId":"C-101","revision":43}

id: 419
event: course-created
data: {"courseId":"C-103","revision":44}

~~~

Các sự kiện mô tả **thay đổi**, không nhất thiết chứa toàn bộ trạng thái. Client có thể lấy snapshot ban đầu rồi áp dụng các sự kiện sau một mốc đã thỏa thuận.

Cần đặc biệt chú ý **khoảng trống giữa bước lấy snapshot và bước đăng ký stream**: nếu sự kiện xảy ra trong khoảng đó, client có thể bỏ sót trừ khi server cho bắt đầu từ offset/revision đã ghi nhận hoặc có cơ chế ghép nhất quán.

Giao thức cũng phải quy định:

- **Thứ tự và khả năng phát lại:** ID sự kiện có tăng đơn điệu và có thể dùng để tiếp tục không?
- **Trùng và mất sự kiện:** khi reconnect, client có thể nhận lại sự kiện nào; có cơ chế chống xử lý lặp không?
- **Chậm và ngắt kết nối:** server lưu được bao nhiêu sự kiện, khi nào yêu cầu client tải snapshot mới?
- **Idempotency:** cập nhật được áp dụng lặp có gây sai kết quả không?

Không nên mặc định SSE, WebSocket hay một hệ thống message bất kỳ tự cung cấp **exactly-once delivery**. Cam kết phân phối phải dựa trên giao thức ứng dụng và cơ chế lưu trữ thực tế.

## 9. Kết hợp snapshot và stream để có cả nhất quán lẫn quy mô

Một mô hình hữu ích cho hệ thống có nhiều thay đổi:

~~~text
1. Client nhận snapshot ở revision R.
2. Client nạp và xử lý toàn bộ snapshot R.
3. Client tiếp tục nhận các sự kiện sau R.
4. Mỗi sự kiện được kiểm tra ID/version để xử lý trùng, thiếu và thứ tự.
5. Nếu khoảng cách sự kiện không thể khôi phục, client tải snapshot mới.
~~~

Điểm khó là **giao điểm** giữa bước 1 và bước 3. Server cần bảo đảm một mốc có thể phát lại, một cơ chế khóa/đăng ký trước khi chụp hoặc giao thức đồng bộ tương đương để không bỏ mất các thay đổi. Chỉ thực hiện hai request độc lập theo thứ tự trên không đủ.

Mô hình này có thể được dùng cho danh mục, quyền truy cập, trạng thái job hoặc một tập component có phiên bản. Khi các sự kiện đến dồn dập, nên xử lý theo lô và chốt phiên bản công bố cho bên đọc để giới hạn số lần cập nhật trạng thái.

## 10. Đánh đổi về tài nguyên và Data-Oriented Programming

### 10.1. Cấp phát và sao chép

Giả sử có **n** phần tử:

- Tạo bản sao cấu trúc danh sách thông thường cần **O(n)** công việc và bộ nhớ chứa các tham chiếu, trừ khi cài đặt có thể tái sử dụng cấu trúc.
- Tạo unmodifiable view trên danh sách sẵn có thường ít công việc ban đầu; các lần đọc tiếp tục phụ thuộc nguồn.
- Tạo pipeline stream lười thường có chi phí khởi tạo nhỏ; tổng công việc nằm trong giai đoạn tiêu thụ.
- Stream có phép **sorted**, **grouping** hoặc vật hóa kết quả có thể phải giữ gần như toàn bộ dữ liệu, tùy phép toán.

Không nên tạo snapshot mới **sau mỗi lần thêm một phần tử** nếu chỉ cần kết quả cuối. Với một lô dữ liệu, có thể xây trong bộ đệm do một nơi sở hữu rồi chụp/công bố một lần.

### 10.2. Tính cục bộ bộ nhớ

Cách trả về không nói trực tiếp dữ liệu được đặt trong RAM thế nào:

- Một snapshot **List<Course>** vẫn có thể chứa nhiều tham chiếu tới đối tượng rời rạc.
- Một view của mảng số liên tục vẫn có thể có tính cục bộ tốt nếu được đọc tuần tự và có hợp đồng ownership phù hợp.
- Một stream đi qua nhiều đối tượng phân tán có thể chịu chi phí cache miss; một stream qua mảng số có thể thuận lợi hơn.

Nếu thuật toán xử lý các cột số **x[]**, **y[]** cho hàng triệu thực thể, **Structure of Arrays (SoA)** và xử lý theo lô có thể tạo điều kiện cho cache và SIMD. Quyền sở hữu mảng trong một pha xử lý có thể cho phép cập nhật tại chỗ, rồi công bố phiên bản ở ranh giới pha. Không có yêu cầu phải sao chép mọi mảng chỉ để gọi API là “bất biến”.

### 10.3. ECS và API dữ liệu

Trong **Entity-Component-System (ECS)**, một system có thể cần đọc các component của đúng một khung hình, system khác cập nhật component cho khung hình kế tiếp. API có thể:

- Cấp **snapshot/phiên bản đọc** cho system cần tính toán ổn định.
- Cấp **view chỉ đọc** trong pha mà quyền sửa nguồn bị khóa theo hợp đồng.
- Cấp **iterator/stream** để duyệt các entity hoặc component theo lô.

Nên chọn theo cách system truy cập dữ liệu. Một API streaming theo từng thực thể không mặc nhiên tối ưu SIMD; nếu phải gọi callback và truy cập ngẫu nhiên cho từng entity, overhead có thể cao hơn một vòng lặp trên khối mảng liên tục.

### 10.4. Đo theo tải công việc thực tế

Khi có nghi ngờ về hiệu năng, hãy đo:

- Số phần tử và kích thước từng phần tử.
- Số lần đọc, số lần cập nhật và số người nhận đồng thời.
- Số byte sao chép, số đối tượng cấp phát và dung lượng heap giữ lại.
- Độ trễ tạo kết quả đầu tiên, tổng thời gian hoàn tất, thông lượng và p95/p99.
- Dung lượng bộ đệm đỉnh, tần suất GC và số kết nối/tài nguyên còn mở.
- Số lần phải tải lại hoặc đồng bộ do dữ liệu nguồn thay đổi.

Snapshot thường có thêm chi phí tạo ban đầu nhưng giúp nhiều lần đọc ổn định; view có thể rẻ lúc tạo nhưng cần chính sách đồng bộ; stream có thể trả phần tử đầu tiên sớm hơn nhưng phải xử lý vòng đời và áp lực tải. Các ưu/nhược này phải được kiểm nghiệm trên trường hợp cụ thể.

## 11. Những lỗi thiết kế thường gặp

### 11.1. Gọi view không sửa được là snapshot bất biến

**Collections.unmodifiableList** từ chối sửa qua view, nhưng không ngăn sửa trên danh sách nền. Người gọi có thể đọc hai giá trị khác nhau ở hai thời điểm. Nếu cần dữ liệu chốt theo phiên bản, hãy dùng snapshot được tạo nhất quán.

### 11.2. Tin rằng snapshot nông làm toàn bộ đồ thị dữ liệu bất biến

Một **List.copyOf** chứa các đối tượng có thể sửa vẫn quan sát được thay đổi bên trong phần tử. Hãy dùng kiểu giá trị bất biến hoặc sao chép/đóng gói dữ liệu con theo hợp đồng.

### 11.3. Trả stream rồi đóng nguồn ngay trong hàm

Nếu hàm trả về stream phụ thuộc một tệp hoặc cursor đã đóng trước lúc người gọi duyệt, stream sẽ không hoạt động đúng. Hợp đồng phải giao quyền đóng tài nguyên cho một nơi rõ ràng hoặc xử lý việc tiêu thụ bên trong phạm vi tài nguyên còn mở.

### 11.4. Phân trang theo offset trên dữ liệu biến động và gọi là “nhất quán”

Nội dung có thể trùng hoặc sót khi có thêm/xóa giữa hai trang. Nếu yêu cầu duyệt nhất quán, sử dụng revision và cơ chế duy trì ảnh chụp phù hợp.

### 11.5. Nghĩ stream có nghĩa là O(1) bộ nhớ hoặc có backpressure

Nhiều phép biến đổi trên stream cần buffer lớn; Java Stream đồng bộ không mang sẵn chính sách backpressure của hệ thống bất đồng bộ. Phải xem nguồn, phép toán và giao thức xử lý.

### 11.6. Bỏ qua lỗi xảy ra sau khi đã trả một phần dữ liệu

Trong xuất dữ liệu theo luồng, máy chủ có thể gửi một số bản ghi rồi gặp lỗi. Client không thể coi response đã nhận một phần là kết quả hoàn chỉnh; cần chính sách kiểm tra hoàn tất, tiếp tục, thử lại hoặc hủy.

### 11.7. Không quy định thứ tự và bản ghi trùng

Một stream sự kiện có thể nhận lại cùng sự kiện sau reconnect; một kết quả phân trang có thể đổi thứ tự nếu sort key không ổn định. Nếu nghiệp vụ cần thứ tự hoặc tính duy nhất, hợp đồng phải xác định khóa và quy tắc xử lý.

## 12. Quy trình quyết định

Khi thiết kế một phương thức mới, hãy đi theo thứ tự:

1. **Mục đích của bên nhận là gì?** Tính toán/báo cáo tại một mốc, xem dữ liệu hiện tại hay xử lý dữ liệu rất lớn?
2. **Đầu vào có thể bị cập nhật trong lúc đọc không?** Nếu có, cần phiên bản, đồng bộ hoặc cam kết rõ về mức nhất quán.
3. **Bên nhận có cần duyệt lại không?** Nếu có, snapshot hoặc nguồn phát lại được thường hợp lý hơn stream một lần.
4. **Có tài nguyên cần đóng hoặc thời hạn hiệu lực không?** Nếu có, mô tả ownership và lifecycle.
5. **Thứ tự và tính đầy đủ quan trọng tới mức nào?** Xác định khóa sắp xếp, cursor và điều kiện kết thúc.
6. **Bên nhận chậm hay đứt kết nối thì xử lý ra sao?** Chọn backpressure/buffering, resume hoặc cơ chế tái tải snapshot.
7. **Có cần tối ưu quy mô lớn không?** Xem xét batching, bố trí mảng, số phiên bản được giữ và đo trên tải thực tế.

Ví dụ tên và hợp đồng API:

| Phương thức | Hợp đồng nên ghi rõ |
|---|---|
| **getCatalogSnapshot()** | Trả snapshot bất biến về cấu trúc kèm revision; phần tử bất biến; lần đọc sau không làm thay đổi kết quả cũ |
| **getLiveCatalogView()** | Trả view chỉ đọc lên nguồn do catalog quản lý; nội dung có thể thay đổi theo lần cập nhật; phải tuân thủ quy tắc đồng thời |
| **openCourseExport(revision)** | Trả stream tiêu thụ một lần từ revision chỉ định; người gọi phải đóng; có thể phát sinh lỗi trong lúc đọc |
| **subscribeCourseChanges(afterEventId)** | Phát sự kiện thay đổi sau một mốc; quy định thứ tự, xử lý trùng, resume và giới hạn backlog |

Điều quan trọng không phải chọn tên hào nhoáng mà là người gọi có thể **dựa vào hợp đồng** để viết logic đúng mà không phải đoán về nguồn dữ liệu.

## 13. Bài tập tự kiểm tra

### Bài 1. Phân biệt snapshot và view

Cho mã Java:

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> first = Collections.unmodifiableList(source);
List<String> second = List.copyOf(source);
source.add("C");
~~~

**Câu hỏi:** Sau khi thêm **C**, **first** và **second** chứa gì? Có thể gọi **add** trên từng kết quả không?

**Gợi ý/đáp án:** **first** chứa **[A, B, C]**; **second** chứa **[A, B]**. Cả hai đều không cho gọi **add** trực tiếp.

### Bài 2. Thiết kế API báo cáo

Hệ thống tạo báo cáo tổng doanh thu từ nhiều bảng trong cơ sở dữ liệu. Trong lúc báo cáo chạy, có những đơn hàng mới phát sinh. Hãy chọn hợp đồng nhất quán phù hợp, nêu cách gắn phiên bản và giải thích vì sao chỉ tạo một danh sách không sửa được sau khi truy vấn chưa chắc đủ.

**Gợi ý:** Cần chốt phạm vi snapshot cho các truy vấn nguồn theo cơ chế cơ sở dữ liệu, sau đó gắn revision/thời điểm có ý nghĩa. Nếu các truy vấn đến từ những mốc khác nhau, danh sách kết quả cuối dù không sửa được vẫn có thể phản ánh dữ liệu không nhất quán.

### Bài 3. Chọn view hay stream

Một màn hình quản trị có 100 khóa học, cần làm mới khi người quản trị nhấn nút. Một công cụ xuất dữ liệu có 20 triệu khóa học, chỉ ghi mỗi dòng ra tệp một lần. Hãy chọn hình thức trả về cho mỗi chức năng và nêu lý do.

**Gợi ý:** Màn hình có thể lấy một snapshot nhỏ tại mỗi lần làm mới; công cụ xuất nên cân nhắc stream hoặc phân trang theo phiên bản để giới hạn bộ nhớ. Live view nội bộ chỉ cần thiết khi có cơ chế giữ liên kết với nguồn và yêu cầu quan sát cập nhật.

### Bài 4. Phân trang và thay đổi nguồn

Client tải hai trang bằng **offset** trên dữ liệu sắp xếp theo thời điểm tạo. Một khóa học mới được chèn vào đầu danh sách trước trang thứ hai. Hãy chỉ ra rủi ro và thiết kế hợp đồng cursor/revision để giảm trùng/sót.

**Gợi ý:** Sử dụng khóa sắp xếp ổn định, token tiếp tục và một cơ chế giữ snapshot khi cần duyệt đầy đủ trên cùng phiên bản; cursor đơn lẻ không tự bảo đảm nếu bản ghi có thể bị cập nhật hoặc xóa.

### Bài 5. Xử lý lỗi khi xuất theo luồng

Server gửi 80.000 trên 100.000 bản ghi NDJSON thì kết nối đứt. Client cần làm gì để không ghi trùng hoặc đánh dấu nhầm dữ liệu xuất đã hoàn tất?

**Gợi ý:** Xác định cursor/offset có thể tiếp tục, revision nguồn, khóa duy nhất cho mỗi bản ghi, dấu hiệu hoàn tất và chính sách thử lại idempotent.

### Bài 6. Luồng sự kiện và đồng bộ trạng thái

Client tải snapshot revision 100, sau đó mở kênh sự kiện và nhận revision 102. Làm thế nào phát hiện có thể đã bỏ lỡ revision 101? Cần hợp đồng gì từ server để xử lý đúng?

**Gợi ý:** Dùng event ID/revision liên tục có thể kiểm tra, cho phép phát lại từ mốc 100 hoặc yêu cầu tải snapshot mới khi không thể phát lại; đồng thời cần quy tắc xử lý sự kiện trùng.

### Bài 7. Đánh đổi hiệu năng theo DOP

Một system ECS cập nhật vị trí hai triệu entity mỗi khung hình. Một phương án tạo một bản sao toàn bộ mảng **x[]**, **y[]** sau từng phép cộng; phương án khác cập nhật bộ đệm thuộc quyền sở hữu của system rồi công bố một phiên bản mỗi khung hình. Hãy phân tích chi phí và yêu cầu an toàn đồng thời.

**Gợi ý:** Phương án thứ nhất sao chép quá nhiều. Phương án thứ hai giảm sao chép và hỗ trợ duyệt tuần tự nhưng phải bảo đảm người đọc không dùng bộ đệm đang được ghi; có thể dùng double buffering hoặc giao thức chuyển quyền sở hữu rõ ràng.

## Tổng kết

**Snapshot** trả về một phiên bản dữ liệu đã chốt, thích hợp khi kết quả phải ổn định và tái hiện được. **View** là cách quan sát nguồn, có thể phản ánh thay đổi và cần hợp đồng rõ về quyền sửa cùng tính nhất quán. **Stream** cho phép tiêu thụ dữ liệu dần, nhưng đòi hỏi quy tắc về một lần đọc, vòng đời tài nguyên, lỗi giữa chừng, thứ tự và áp lực từ bên nhận.

Trong **DATA_ORIENTED_PROGRAMMING**, thiết kế API tốt thể hiện rõ dữ liệu và thời điểm tồn tại của dữ liệu, giảm alias và trạng thái biến đổi ngoài dự kiến, đồng thời chọn chi phí cấp phát, sao chép và truy cập bộ nhớ phù hợp. Có thể kết hợp **snapshot có phiên bản** với **phát dữ liệu theo luồng** để xử lý khối lượng lớn mà vẫn giữ hợp đồng nhất quán. Hãy ưu tiên tính đúng đắn của hợp đồng, sau đó tối ưu bằng đo đạc trên mẫu truy cập thực tế.
