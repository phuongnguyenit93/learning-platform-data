# Đọc theo dòng để giới hạn bộ nhớ và nhận dữ liệu sớm

Một HTTP response không nhất thiết phải được tải hết rồi client mới bắt đầu xử lý. Khi phần thân gồm nhiều bản ghi độc lập được phân tách bằng dòng, client có thể **đọc từng dòng ngay khi dữ liệu đến**, xử lý bản ghi hiện tại và tiếp tục chờ bản ghi tiếp theo. Cách làm này đặc biệt hữu ích cho nhật ký, kết quả truy vấn lớn, luồng tiến độ công việc và sự kiện theo thời gian thực.

Trong hành trình HTTP request–response, kỹ thuật này liên quan trực tiếp đến **status code, header, body, cách đóng khung thông điệp và kết nối**. Client vẫn cần đọc status và header trước để hiểu body; nhưng thay vì giữ toàn bộ body trong bộ nhớ, nó tiêu thụ một luồng byte theo từng phần và tự xác định ranh giới dòng ở tầng nội dung.

> Ý chính: **Ranh giới dòng là quy ước của dữ liệu ứng dụng, không phải ranh giới gói TCP, chunk HTTP/1.1 hay frame HTTP/2/HTTP/3.** Một lần đọc từ mạng có thể chứa nửa dòng, nhiều dòng hoặc một phần ký tự UTF-8. Reader phải ghép byte thành ký tự rồi mới nhận diện dòng hoàn chỉnh.

## 1. Khi nào nên đọc theo dòng?

Hãy tưởng tượng client gọi **GET /api/export/books** để nhận một triệu bản ghi sách. Nếu server xuất từng bản ghi dưới dạng một dòng JSON độc lập, client có hai lựa chọn:

| Cách xử lý | Thời điểm xử lý bản ghi đầu | Bộ nhớ liên quan đến body | Trường hợp phù hợp |
|---|---|---|---|
| **Nhận toàn bộ body rồi mới parse** | Sau khi toàn bộ body đã được nhận | Thường tăng theo kích thước toàn bộ response | Body nhỏ, cần xử lý như một đơn vị. |
| **Đọc và xử lý từng dòng** | Khi dòng hoàn chỉnh đầu tiên đến và được giải mã | Chủ yếu theo kích thước dòng lớn nhất, bộ đệm và công việc đang xử lý | Nhiều bản ghi độc lập, xuất dữ liệu, log, tiến độ, sự kiện. |

Giả sử server gửi header ở mốc 80 ms, dòng đầu tiên ở 120 ms, dòng thứ hai ở 350 ms và hoàn tất response ở giây thứ 5:

~~~text
Thời gian       0      80 ms   120 ms       350 ms                  5 s
                |-------|--------|------------|------------------------|
HTTP            GET   Headers  Dòng 1       Dòng 2                Kết thúc

Đọc cả body     ....................................................Xử lý
Đọc từng dòng                Xử lý 1      Xử lý 2                 Hoàn tất
~~~

Với dữ liệu đúng định dạng và các tầng mạng cho phép truyền sớm, client có thể hiển thị dòng đầu sau khoảng 120 ms thay vì chờ 5 giây. Đây là cải thiện **thời gian đến kết quả hữu ích đầu tiên**; không có nghĩa thời gian hoàn tất toàn bộ response nhất thiết giảm.

**Mục tiêu sau bài học:**

- Phân biệt việc HTTP truyền body theo phần với việc ứng dụng đọc dữ liệu theo dòng.
- Hiểu vì sao chỉ đọc từng dòng **chưa đủ** để bảo đảm giới hạn bộ nhớ nếu mỗi dòng hoặc hàng đợi xử lý có thể phình to vô hạn.
- Dùng Java **HttpClient** và **BufferedReader** để xử lý phản hồi theo dòng, đóng luồng đúng cách, kiểm tra status và content encoding.
- Phân biệt **NDJSON** với **Server-Sent Events (SSE)** và biết khi nào phải chờ dòng trống mới có một sự kiện hoàn chỉnh.
- Phân tích độ trễ, buffering, timeout, lỗi mạng và tính toàn vẹn của luồng.

## 2. Bốn tầng cần phân biệt: mạng, HTTP, ký tự và dòng

Khi client nhận một phản hồi văn bản, dữ liệu trải qua nhiều tầng:

~~~mermaid
flowchart LR
    A["TCP byte stream / QUIC stream"] --> B["HTTP message framing<br/>Content-Length, chunked hoặc DATA frames"]
    B --> C["Representation bytes<br/>giải Content-Encoding nếu có"]
    C --> D["Giải mã ký tự<br/>UTF-8, ..."]
    D --> E["Ghép dòng<br/>LF, CRLF theo giao thức dữ liệu"]
    E --> F["Xử lý bản ghi<br/>NDJSON / SSE / log"]
~~~

### 2.1. Ranh giới truyền tải khác ranh giới bản ghi

Trong **HTTP/1.1**, body có thể có **Content-Length**, dùng **Transfer-Encoding: chunked**, hoặc theo quy tắc kết thúc thông điệp tương ứng. Với **HTTP/2** và **HTTP/3**, body đi qua các frame dữ liệu của từng stream; ứng dụng không cần và không nên tự phân tích chunk HTTP/1.1 ở đây.

Ví dụ dữ liệu ứng dụng cần đọc:

~~~text
{"id":1,"name":"HTTP"}
{"id":2,"name":"Cache"}
~~~

Server có thể truyền thành ba phần bất kỳ:

~~~text
Phần truyền 1: {"id":1,"na
Phần truyền 2: me":"HTTP"}\n{"id":2,
Phần truyền 3: "name":"Cache"}\n
~~~

Hoặc gộp cả hai dòng vào một lần truyền. Client **không thể** dựa vào số lần gọi hàm đọc socket hay ranh giới chunk/frame để kết luận có bao nhiêu bản ghi. Nó cần tìm ký tự phân tách dòng sau khi giải mã đúng charset.

**Content-Length có thể tồn tại trên response được đọc dần**: biết tổng kích thước không bắt buộc client chờ toàn bộ body. Ngược lại, không có Content-Length cũng không chứng minh body đang được server đẩy đến theo từng bản ghi. Trong HTTP/1.1, **chunked** giúp biểu diễn body chưa biết trước độ dài, nhưng **chunk** không tương ứng với **dòng**.

### 2.2. Giải mã byte trước khi cắt dòng

Với văn bản UTF-8, một ký tự tiếng Việt có thể gồm nhiều byte. Nếu lần nhận dữ liệu bị chia ngay giữa các byte của ký tự, việc chuyển riêng từng mảng byte thành chuỗi có thể làm hỏng chữ. **InputStreamReader** hoặc bộ giải mã ký tự có trạng thái giúp ghép đúng các byte trước khi **BufferedReader** xử lý dòng.

Về dấu kết thúc dòng:

- Dữ liệu kiểu **NDJSON / JSON Lines** thường tách bản ghi bằng **LF (\n)**, và có thể gặp **CRLF (\r\n)**.
- **BufferedReader.readLine()** nhận diện LF, CR hoặc CRLF; dấu kết thúc dòng không nằm trong chuỗi trả về.
- Các giao thức dòng khác có thể quy định cách kết thúc riêng. Client phải đọc theo hợp đồng của **Content-Type**, không mặc định mọi response text đều là “mỗi dòng một bản ghi”.

### 2.3. Một lần đọc dòng có thể phải chờ

Nếu server đã gửi 20 KB nhưng chưa gửi dấu xuống dòng, lời gọi **readLine()** thường vẫn chờ tới khi nhận dấu kết thúc dòng hoặc hết stream. Tương tự, server có thể ghi một dòng nhưng chưa **flush**, hoặc một proxy/compressor có thể buffer dữ liệu trước khi chuyển tiếp. Vì vậy “streaming” ở cấp API chỉ tạo **khả năng** xử lý sớm; độ trễ thực tế phụ thuộc cả chuỗi server → proxy → mạng → client.

## 3. Định dạng ứng dụng quyết định ý nghĩa của dòng

### 3.1. NDJSON: một JSON object/value trên một dòng

**Newline Delimited JSON (NDJSON)** dùng một JSON text hoàn chỉnh trên mỗi dòng. Một response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store

{"id":101,"title":"HTTP fundamentals"}
{"id":102,"title":"Status codes"}
{"id":103,"title":"Content negotiation"}
~~~

Ở đây nội dung minh họa là body dạng văn bản. Khi chạy thật, các byte được truyền theo cơ chế framing của phiên bản HTTP được dùng. **application/x-ndjson** là media type được sử dụng phổ biến cho định dạng này; client và server cần cùng thống nhất hợp đồng dữ liệu.

Ưu điểm: khi đọc xong một dòng, client có thể parse độc lập thành một đối tượng JSON, xử lý rồi giải phóng tham chiếu đến nó. Nếu dòng thứ 15.000 lỗi định dạng, cần xác định rõ chính sách: bỏ qua và ghi nhận, dừng và báo lỗi, hay yêu cầu server gửi lại từ vị trí hợp lệ. Đừng tùy tiện coi lỗi parse là bản ghi rỗng.

**Không nhầm NDJSON với JSON array tiêu chuẩn:**

~~~json
[
  {"id":101},
  {"id":102}
]
~~~

Đây là một tài liệu JSON chứa mảng, có thể trải trên nhiều dòng nhưng **một dòng chưa chắc là JSON hoàn chỉnh**. Muốn xử lý JSON array rất lớn theo luồng, cần parser JSON streaming có trạng thái (như parser token của thư viện thích hợp), không thể chỉ gọi readLine và parse riêng từng dòng.

### 3.2. SSE: nhiều dòng cấu thành một sự kiện

**Server-Sent Events (SSE)** dùng **Content-Type: text/event-stream** cho một luồng sự kiện một chiều từ server đến client. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

event: progress
id: 71
data: {"percent":20}

event: progress
id: 72
data: {"percent":80}

: heartbeat

event: done
id: 73
data: {"percent":100}

~~~

Với SSE, **một dòng trống kết thúc một khối sự kiện**; các dòng **event:**, **id:**, **data:** và **retry:** có ý nghĩa riêng, còn dòng bắt đầu bằng dấu hai chấm là comment. Nhiều dòng **data:** trong một sự kiện được ghép với ký tự xuống dòng theo quy tắc SSE. Do đó không được dùng mỗi dòng **data:** như một sự kiện độc lập.

Trình duyệt thường dùng **EventSource**, vốn tự phân tích SSE và có cơ chế kết nối lại. Khi kết nối lại, **Last-Event-ID** có thể hỗ trợ tiếp tục từ sự kiện đã nhận; cách lưu sự kiện, chống trùng và gửi lại vẫn phải được ứng dụng/server thiết kế rõ ràng.

~~~javascript
const stream = new EventSource("/events");

stream.addEventListener("progress", (event) => {
  const progress = JSON.parse(event.data);
  console.log("Tiến độ:", progress.percent);
});

stream.addEventListener("done", () => {
  stream.close();
});

// Khi không còn cần theo dõi, gọi stream.close() để giải phóng kết nối.
~~~

SSE thích hợp cho thông báo tiến độ, cập nhật trạng thái, bảng theo dõi. Nếu cần client và server gửi thông điệp chủ động hai chiều liên tục, hãy cân nhắc công nghệ giao tiếp hai chiều khác theo yêu cầu hệ thống.

### 3.3. Log/plain text và các định dạng khác

**text/plain** có thể gồm nhiều dòng nhưng không hứa “mỗi dòng là một bản ghi nghiệp vụ”. Một thông điệp log lỗi Java có thể trải trên nhiều dòng stack trace. Ngược lại, một bản ghi CSV hợp lệ có thể chứa newline bên trong trường có dấu nháy. Đọc theo dòng vẫn hữu ích để hiển thị, nhưng **parse nghiệp vụ** phải tuân theo đặc tả định dạng chứ không suy ra từ mỗi newline.

## 4. Đọc một HTTP response theo dòng trong Java

### 4.1. Vì sao BodyHandlers.ofString() chưa đủ?

Java **HttpClient** có nhiều **BodyHandler**. Hai cách nhìn:

~~~java
// Chờ và tạo toàn bộ String trước khi tiếp tục xử lý.
HttpResponse<String> whole =
    client.send(request, HttpResponse.BodyHandlers.ofString());

// Nhận InputStream và tiêu thụ body dần.
HttpResponse<InputStream> streaming =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());
~~~

Nếu gọi **whole.body().lines()**, các dòng được tách từ **String đã nằm trong bộ nhớ**; cách này không biến một response tải hết thành đọc mạng theo luồng. Trái lại, **ofInputStream()** cho phép đọc dữ liệu sau khi nhận response headers, không cần tích lũy toàn bộ body trong một String.

Java cũng có **HttpResponse.BodyHandlers.ofLines()**, trả một **`Stream<String>`** để tiêu thụ từng dòng. Cách này ngắn gọn; khi cần **giới hạn kích thước mỗi dòng** và kiểm soát rõ cách giải mã, mẫu **ofInputStream() + BufferedReader** cho phép triển khai kiểm tra cụ thể.

### 4.2. Ví dụ tự chứa: NDJSON với giới hạn độ dài mỗi dòng

Mã dưới đây dùng **Java 11+**, giả định endpoint trả NDJSON UTF-8 không nén. Nó:

1. Gửi **GET** với **Accept** phù hợp, yêu cầu biểu diễn không nén để minh họa.
2. Kiểm tra **status** và **Content-Encoding** trước khi diễn giải body.
3. Dùng **BufferedReader** giải mã UTF-8 và đọc dần.
4. Giới hạn một dòng ở **16.384 đơn vị char UTF-16**; dòng quá dài sẽ gây lỗi thay vì tăng bộ nhớ vô hạn.
5. Đóng reader để đóng underlying response body cả khi thành công lẫn khi có ngoại lệ.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class ReadNdjson {
    private static final int MAX_LINE_CHARS = 16_384;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/stream/books"))
                .header("Accept", "application/x-ndjson")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

        // BufferedReader.close() cũng đóng InputStream response.body().
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(response.body(), StandardCharsets.UTF_8))) {

            if (response.statusCode() != 200) {
                throw new IOException("HTTP " + response.statusCode());
            }
            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException("Chưa hỗ trợ encoding: " + contentEncoding);
            }

            String line;
            while ((line = readBoundedLine(reader, MAX_LINE_CHARS)) != null) {
                if (line.isBlank()) {
                    continue; // Tùy hợp đồng NDJSON: có thể cần báo lỗi dòng rỗng.
                }
                processRecord(line); // Trong thực tế: parse JSON, xử lý, không gom tất cả.
            }
        }
    }

    // Giới hạn bộ nhớ dùng cho một dòng; xử lý LF và CRLF.
    // Không dùng cho protocol chỉ dùng CR làm dấu kết thúc dòng.
    private static String readBoundedLine(BufferedReader reader, int maxChars)
            throws IOException {
        StringBuilder line = new StringBuilder(Math.min(maxChars, 1024));
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                return withoutTrailingCR(line);
            }
            if (line.length() >= maxChars) {
                throw new IOException("Dòng vượt giới hạn " + maxChars + " char");
            }
            line.append((char) ch);
        }
        return line.length() == 0 ? null : withoutTrailingCR(line);
    }

    private static String withoutTrailingCR(StringBuilder line) {
        int size = line.length();
        if (size > 0 && line.charAt(size - 1) == '\r') {
            line.setLength(size - 1);
        }
        return line.toString();
    }

    private static void processRecord(String jsonText) {
        // Thay bằng JSON parser/logic nghiệp vụ cho từng bản ghi.
        System.out.println(jsonText);
    }
}
~~~

**Điều kiện vận hành cần giữ rõ:**

- **Accept-Encoding: identity** diễn đạt mong muốn nhận nội dung không nén, nhưng client vẫn phải kiểm tra response thực tế. Nếu server trả **Content-Encoding: gzip**, cần giải nén bằng lớp phù hợp (ví dụ **GZIPInputStream**) *trước* khi giải mã thành UTF-8. Mã minh họa chủ động từ chối content encoding khác identity.
- Bài toán giả định hợp đồng **UTF-8**. Nếu endpoint khai báo charset khác, phải thống nhất hoặc chọn đúng charset; không được chuyển byte tùy tiện.
- Ví dụ đọc **LF/CRLF** và giới hạn theo **char UTF-16**, không phải số byte UTF-8. Nếu yêu cầu bảo vệ theo **byte**, cần bổ sung giới hạn tại tầng byte và bộ giải mã.
- Hàm **readBoundedLine** trả cả phần còn lại khi gặp EOF dù thiếu newline cuối. Với giao thức yêu cầu dấu kết thúc bắt buộc, hãy kiểm tra tính hoàn chỉnh đó hoặc dùng marker **end**/số bản ghi kỳ vọng; EOF một mình không khẳng định một quá trình xuất dữ liệu đã thành công.
- **processRecord** trong ví dụ ghi ra console để dễ quan sát. Với ứng dụng thật, nên parse và xử lý từng bản ghi, đặt hạn mức cho độ sâu/cấu trúc JSON, theo dõi lỗi, và tránh giữ bản ghi đã xử lý trong một danh sách không giới hạn.

### 4.3. Cách viết ngắn với BodyHandlers.ofLines()

Nếu hợp đồng dữ liệu bảo đảm mỗi dòng đủ nhỏ và không cần kiểm soát giới hạn tại chỗ:

~~~java
HttpResponse<java.util.stream.Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("HTTP " + response.statusCode());
    }
    lines.forEach(ReadNdjson::processRecord);
}
~~~

Ở đây giả định **client**, **request** và hàm **processRecord** như ví dụ trên; đoạn code chỉ minh họa biến thể đọc line. **Stream<String> phải được đóng**, kể cả nếu chỉ đọc vài phần tử. **forEach** không yêu cầu lưu toàn bộ dòng, nhưng xử lý chậm sẽ khiến quá trình tiêu thụ kéo dài; **collect(toList())** lại đưa dữ liệu vào bộ nhớ và làm mất lợi ích bộ nhớ của streaming.

Khi kết thúc sớm, ví dụ chỉ cần 100 bản ghi đầu, hãy **đóng stream/body** trong **finally** hoặc **try-with-resources**. Đọc dở và đóng sớm có thể khiến thư viện phải hủy phần còn lại của response; khả năng tái sử dụng kết nối phụ thuộc client, giao thức và tình trạng nhận dữ liệu.

## 5. Giới hạn bộ nhớ: không chỉ là gọi readLine()

Nếu tổng response dài \(N\) byte, đọc toàn bộ vào **String** hoặc mảng byte có thể dùng bộ nhớ tăng theo \(N\). Với đọc từng dòng và xử lý ngay, bộ nhớ làm việc thường phụ thuộc:

\[
M \approx M_{\text{buffer}} + M_{\text{line}} + M_{\text{record}} + M_{\text{queue}}
\]

Trong đó:

- **buffer**: bộ đệm nhận và giải mã của HTTP/client/reader;
- **line**: một dòng đang tích lũy;
- **record**: đối tượng tạm thời sau khi parse;
- **queue**: những bản ghi chưa xử lý nếu client chuyển việc cho thread/worker khác.

Muốn bộ nhớ không tăng theo số bản ghi đã nhận, cần **giới hạn độ dài dòng, kích thước record và số việc đang chờ**, đồng thời giải phóng tham chiếu sau xử lý. Nếu mỗi dòng có thể dài hàng trăm MB, **BufferedReader.readLine()** thông thường vẫn có thể dùng rất nhiều bộ nhớ dù không đọc cả response vào một String. Nếu mọi dòng được đẩy vào một **List** hoặc hàng đợi vô hạn, bộ nhớ lại tăng theo số dòng.

### Backpressure: khi bên đọc chậm hơn bên gửi

Giả sử server gửi 5.000 dòng/giây nhưng logic xử lý chỉ theo kịp 500 dòng/giây. Nếu client thêm tất cả dòng vào một hàng đợi không giới hạn, hàng đợi sẽ phình to dù khâu nhận mạng dùng streaming.

Có ba hướng thường dùng:

- **Xử lý tuần tự** từng dòng nếu tốc độ đủ đáp ứng, giữ một lượng dữ liệu nhỏ đang hoạt động.
- **Hàng đợi có giới hạn** và cơ chế chờ/throttle khi đầy; phải xác định cách hủy/đóng luồng khi không theo kịp.
- **Lưu đệm có kiểm soát** xuống tệp hoặc hệ thống lưu trữ khi nghiệp vụ cần tiếp nhận nhanh nhưng xử lý chậm, đi kèm giới hạn dung lượng và cơ chế phục hồi.

TCP, HTTP/2 và thư viện client có các cơ chế điều tiết luồng riêng; tuy nhiên không được giả định chúng tự động giới hạn một hàng đợi ứng dụng mà mình tạo ra. Proxy, thư viện và server có thể có thêm vùng đệm. Hãy đo lượng RAM, kích thước queue và tốc độ nhận/xử lý dưới tải thực.

## 6. Làm sao để server và các tầng trung gian thật sự gửi sớm?

Mã client có thể đọc dần nhưng nếu server sinh toàn bộ báo cáo xong mới ghi body thì không có “kết quả sớm”. Một server phát NDJSON từng bản ghi thường làm như sau:

~~~text
1. Gửi status và Content-Type phù hợp.
2. Khi có bản ghi, serialize thành một JSON text.
3. Ghi JSON + ký tự xuống dòng vào output stream.
4. Flush theo nhịp phù hợp để đẩy dữ liệu đã có.
5. Lặp lại; đóng stream khi hoàn tất hoặc khi có lỗi/hủy.
~~~

Ví dụ dạng giả mã:

~~~java
for (Book book : source) {
    writer.write(toJson(book));
    writer.write('\n');
    writer.flush(); // Có thể gom vài dòng trước khi flush nếu cân bằng throughput.
}
~~~

**Flush ở tầng ứng dụng không bảo đảm từng dòng lập tức xuất hiện phía client.** Web server, framework, reverse proxy, CDN, bộ nén, TLS và bộ đệm mạng đều có thể ảnh hưởng thời điểm byte đến nơi. Nén thường cải thiện tổng byte nhưng nếu compressor giữ dữ liệu trước khi flush, thời gian đến dòng đầu có thể tăng. Thử nghiệm cần đi qua **đúng chuỗi hạ tầng sản xuất**.

Khi streaming không biết trước độ dài, HTTP/1.1 thường dùng **Transfer-Encoding: chunked** cho body phù hợp; HTTP/2 và HTTP/3 dùng framing/stream của giao thức tương ứng. Không tự thêm header **Transfer-Encoding: chunked** vào HTTP/2 hoặc HTTP/3. Nếu đã biết Content-Length, vẫn có thể ghi dần miễn đáp ứng quy tắc đóng khung và số byte chính xác.

Với SSE, server thường gửi comment heartbeat, ví dụ **: ping**, tiếp theo là dòng trống, để giữ hoạt động và phát hiện một số kết nối không còn phản hồi. Tuy vậy heartbeat **không loại bỏ** timeout hoặc giới hạn kết nối do proxy/nhà cung cấp áp dụng. Server phải có chính sách cho client ngắt kết nối và tránh giữ mãi tài nguyên của yêu cầu đã hủy.

## 7. Status, header, kết nối và xử lý lỗi

### 7.1. Đọc status/header trước khi parse body

Luồng bình thường bắt đầu bằng response headers. Client phải phân nhánh theo status và media type:

| Phản hồi | Xử lý hợp lý |
|---|---|
| **200 OK + application/x-ndjson** | Có thể đọc từng dòng như NDJSON theo hợp đồng. |
| **200 OK + text/event-stream** | Parse theo quy tắc SSE; event kết thúc ở dòng trống. |
| **200 OK + application/json** | Không tự suy ra là NDJSON; có thể là một JSON document. |
| **204 No Content** | Không có body để đọc thành dòng. |
| **304 Not Modified** | Không có body response để stream; sử dụng cache theo ngữ nghĩa điều kiện. |
| **4xx/5xx** | Xử lý lỗi theo status; body có thể là JSON lỗi, HTML hoặc định dạng khác. |
| **3xx redirect** | Xem chính sách redirect của client và header Location; endpoint sau redirect mới có thể là stream cần đọc. |

**Content-Encoding** là mã hóa representation như gzip/br; cần giải mã đúng trước khi tách dòng. **Content-Type** mô tả định dạng và có thể kèm charset. **Transfer-Encoding** hoặc DATA frames chỉ mô tả cách vận chuyển thông điệp. Nhầm các tầng này có thể dẫn đến parse hỏng hoặc chờ vô hạn.

### 7.2. Body đang mở không đồng nghĩa kết nối TCP phải kết thúc

Ở HTTP/1.1, một response có thể kết thúc mà kết nối TCP vẫn được giữ để phục vụ request tiếp theo, tùy framing và khả năng tái sử dụng. Với HTTP/2/HTTP/3, kết thúc một **stream** không có nghĩa toàn bộ kết nối mạng phải đóng. Đọc đến EOF của response body là hoàn thành **luồng response hiện tại**, không phải kết luận TCP/QUIC connection đã bị đóng.

Ngược lại, khi ứng dụng không cần body nữa, phải đóng stream/reader. Giữ nhiều stream dở dang có thể làm cạn tài nguyên, slot kết nối hoặc khả năng xử lý đồng thời.

### 7.3. Timeout, hủy và hoàn tất

Luồng SSE có thể tồn tại lâu; một luồng xuất dữ liệu có thể chạy nhiều phút. Do đó cần phân biệt:

- **Connect timeout**: giới hạn thời gian thiết lập kết nối.
- **Thời gian chờ response headers / request**: giới hạn cho giai đoạn tương ứng theo cách thư viện định nghĩa.
- **Idle timeout / timeout giữa các bản ghi**: phát hiện thời gian không có dữ liệu hữu ích vượt ngưỡng nghiệp vụ.
- **Tổng thời gian xử lý và hủy**: dừng công việc khi người dùng rời màn hình hoặc hệ thống không còn cần kết quả.

Không mặc định chỉ đặt **connectTimeout** hoặc **HttpRequest.timeout** là đủ để xử lý đúng mọi trường hợp response streaming kéo dài; hành vi timeout phụ thuộc body handler, phiên bản thư viện và chính sách của hệ thống. Nếu cần deadline/idle timeout nghiêm ngặt, phải thiết kế cơ chế theo dõi và hủy luồng phù hợp với API đang sử dụng.

**HTTP 200 chỉ xác nhận giai đoạn phản hồi ban đầu thành công**, không chứng minh toàn bộ luồng dữ liệu đã hoàn tất đúng. Nếu mạng đứt sau 300/1.000 bản ghi, client có thể đã xử lý 300 bản ghi rồi mới gặp lỗi. Trong hệ thống cần độ tin cậy, nên có cơ chế **marker kết thúc**, **số lượng bản ghi**, **checksum**, **cursor/sequence ID**, hoặc giao thức tiếp tục và xử lý trùng, tùy bài toán.

Khi có retry, thao tác đọc lại có thể tạo bản ghi trùng. Nếu mỗi dòng kích hoạt một hành động có tác dụng phụ, sử dụng **ID bản ghi**, xử lý **idempotent** hoặc lưu tiến độ để tránh áp dụng hai lần.

## 8. Quan sát thực tế bằng curl và trình duyệt

**curl** có thể hiển thị body đang đến theo thời gian:

~~~bash
# -N / --no-buffer: tắt buffering đầu ra của chính curl.
curl -i -N -H 'Accept: application/x-ndjson' \
  https://api.example.com/stream/books

# Xem SSE theo thời gian, giữ nguyên các dòng event/data/comment.
curl -i -N -H 'Accept: text/event-stream' \
  https://api.example.com/events
~~~

Các URL trên chỉ là ví dụ; cần thay bằng endpoint thật. Trên Windows PowerShell, có thể dùng **curl.exe** và điều chỉnh cú pháp xuống dòng. **-N** không vô hiệu hóa buffering ở server/proxy: nó chỉ hạn chế việc công cụ curl tự đợi trước khi in dữ liệu ra màn hình.

Trong DevTools **Network**, kiểm tra:

1. **Request**: URL, method (thường GET), Accept, Accept-Encoding, Authorization nếu có.
2. **Response headers**: status, Content-Type, Content-Encoding, Cache-Control, Content-Length hoặc framing phù hợp.
3. **Timing**: thời gian có headers/byte đầu và thời gian có bản ghi đầu; nếu công cụ không hiển thị từng mốc, ghi log timestamp ở ứng dụng client.
4. **Cỡ dữ liệu, bộ nhớ và độ trễ**: response có thể chưa hoàn tất khi một số bản ghi đã được xử lý; cần đo riêng **time to first useful record** và **total completion time**.
5. **Tầng trung gian**: thử trực tiếp origin và qua proxy/CDN để phát hiện việc gom buffer, ngắt kết nối hoặc giới hạn thời gian.

Một thử nghiệm đơn giản: server phát một dòng NDJSON mỗi giây trong 10 giây. Nếu curl với **-N** thấy dòng xuất hiện từng giây nhưng Java chỉ hiển thị sau 10 giây, kiểm tra cách client đọc/parse. Nếu cả curl lẫn Java đều đợi đến cuối khi đi qua CDN nhưng đọc trực tiếp origin thì nhận sớm, hãy kiểm tra buffering/cấu hình của tầng trung gian.

## 9. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Đọc theo dòng nhưng RAM vẫn tăng liên tục | Dùng **collect(toList())**, danh sách hoặc queue không giới hạn | Xử lý và giải phóng từng record; đặt giới hạn queue, kích thước dòng và record. |
| Một dòng rất dài làm ứng dụng tốn RAM | **readLine()** tự tích lũy cho tới newline/EOF | Áp dụng giới hạn dòng, kích thước payload và timeout theo nhu cầu. |
| Đợi lâu mới có dòng đầu dù đã dùng stream | Server chưa flush, proxy buffering, gzip buffering, chưa có newline | Đo timestamp từng tầng, kiểm tra line terminator và đường truyền thực tế. |
| Chuỗi tiếng Việt bị lỗi ký tự | Cắt byte UTF-8 theo từng mảng rồi decode riêng, hoặc charset sai | Dùng decoder có trạng thái và charset phù hợp với representation. |
| Client parse JSON lỗi ngay dòng đầu | Server trả JSON array, HTML lỗi hoặc body nén chưa giải mã | Kiểm tra **status**, **Content-Type**, **Content-Encoding** và byte thực tế. |
| SSE hiện từng dòng **data:** nhưng không phát sự kiện | Thiếu dòng trống kết thúc event hoặc client tự parse SSE sai | Tuân theo framing SSE; dùng **EventSource** khi phù hợp. |
| Client bị treo sau khi chỉ đọc vài dòng | Bỏ quên việc đóng body hoặc đợi EOF của luồng dài hạn | Đóng stream khi kết thúc sớm; thiết kế hủy và deadline. |
| Mạng ngắt giữa chừng nhưng hệ thống báo đã hoàn tất | Dựa vào status **200** hoặc EOF mà không có dấu xác nhận hoàn tất | Dùng marker hoàn tất, đếm/cursor/checksum và xử lý lỗi truyền tải. |
| Retry khiến dữ liệu xử lý hai lần | Thiếu ID/cursor và cơ chế xử lý trùng | Dùng bản ghi định danh, checkpoint và logic idempotent. |

## 10. Thực hành tư duy: chọn chiến lược cho từng endpoint

Một hệ thống quản lý khóa học có ba endpoint:

**A. GET /api/courses/42** trả JSON 2 KB chứa thông tin một khóa học. Với body nhỏ, **ofString()** hay parse JSON theo cách thông thường có thể đơn giản hơn; không nhất thiết phải chuyển sang NDJSON.

**B. GET /api/courses/export** trả 800.000 bản ghi, mỗi bản ghi JSON một dòng LF, dài tối đa 8 KB. Dùng **NDJSON**, **ofInputStream() + BufferedReader**, giới hạn dòng 8–16 KB theo hợp đồng, xử lý tuần tự hoặc hàng đợi hữu hạn. Tránh gom toàn bộ kết quả trước khi ghi xuống tệp hay cơ sở dữ liệu.

**C. GET /api/jobs/458/events** gửi cập nhật tiến độ theo phút. Dùng **SSE**, giữ kết nối mở khi cần, gửi heartbeat, cho phép client hủy và cân nhắc **event ID** để tiếp tục sau reconnect. Client không coi từng dòng **data:** là một event hoàn chỉnh nếu chưa có dòng trống kết thúc.

Mỗi lựa chọn dựa trên **hợp đồng biểu diễn và cách tiêu thụ body**, chứ không dựa riêng vào HTTP version. HTTP/1.1, HTTP/2 và HTTP/3 đều có thể mang body được tiêu thụ dần.

## 11. Tự kiểm tra kiến thức

**Câu 1.** Server truyền một bản ghi NDJSON thành ba phần TCP, trong đó phần đầu kết thúc ở giữa ký tự UTF-8 và phần thứ hai chưa có newline. Client nên parse khi nào?

**Đáp án:** Sau khi decoder ghép đúng ký tự và nhận được **dòng hoàn chỉnh** theo quy ước dữ liệu. Không parse theo từng gói/part mạng.

**Câu 2.** Một endpoint stream có Content-Length: 1000000. Client có bắt buộc phải đọc đủ 1.000.000 byte vào RAM trước khi xử lý không?

**Đáp án:** Không. **Content-Length** giúp xác định độ dài body ở tầng HTTP; client vẫn có thể đọc từng phần bằng InputStream nếu công cụ hỗ trợ.

**Câu 3.** Tại sao dùng BufferedReader.readLine() vẫn có thể gây tràn bộ nhớ?

**Đáp án:** Một dòng có thể cực dài hoặc không có newline. **readLine()** sẽ tiếp tục tích lũy; cần giới hạn kích thước dòng và số việc chờ xử lý.

**Câu 4.** Response SSE có hai dòng **data:** và một dòng trống. Có bao nhiêu sự kiện?

**Đáp án:** Thông thường là **một sự kiện** với các đoạn data được ghép lại theo quy tắc SSE, không phải hai sự kiện.

**Câu 5.** Server gửi đầy đủ 10 dòng sau 10 giây, dù client đọc từng dòng và dùng curl -N. Vì sao không thấy dữ liệu sớm?

**Đáp án:** Cần kiểm tra server có sinh/flush từng dòng hay không, có đủ dấu newline không và các tầng proxy/compression có buffer hay không. Đọc theo dòng ở client không buộc server hoặc trung gian gửi ngay.

**Câu 6.** Client nhận status 200 và 90/100 bản ghi rồi mất kết nối. Có thể tự kết luận tác vụ xuất thành công không?

**Đáp án:** Không. **200** không chứng minh stream đã hoàn tất. Cần phát hiện lỗi hoặc thiếu bản ghi và dựa trên hợp đồng hoàn tất (marker, count, cursor, checksum...) trước khi đánh dấu thành công.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, Content-Type, Content-Encoding và ngữ nghĩa biểu diễn.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cách đóng khung thông điệp, Content-Length và chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): framing và stream theo phiên bản giao thức.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): cấu trúc SSE và EventSource.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): các phương thức nhận body như ofString, ofInputStream và ofLines.
- [NDJSON specification](https://github.com/ndjson/ndjson-spec): quy ước các JSON text được phân tách bằng newline.

**Ghi nhớ:** Đọc theo dòng giúp giảm bộ nhớ và nhận kết quả sớm **khi** server cung cấp một định dạng có ranh giới dòng rõ ràng, dữ liệu được truyền/flush kịp thời, client xử lý từng bản ghi và giới hạn lượng dữ liệu đang giữ. Kiểm tra status, Content-Type, charset, Content-Encoding, framing, timeout và cách đóng body là những phần không thể tách rời của một HTTP client streaming đúng ngữ nghĩa.
