# Nội dung chỉ đọc được một lần và điều kiện gửi lại dữ liệu

## Mục tiêu bài học

Sau khi học bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **request body có thể phát lại** (*replayable body*) và **nguồn dữ liệu chỉ đọc được một lần** (*one-shot source*).
2. Nhận biết vì sao `InputStream`, stream mạng, publisher nóng, tệp có thể thay đổi hoặc bộ tạo multipart có thể khiến HTTP client **không thể gửi lại cùng dữ liệu**.
3. Phân biệt **khả năng gửi lại byte** với **tính an toàn của việc lặp tác dụng nghiệp vụ**: có thể replay không đồng nghĩa được phép retry.
4. Phân tích tác động của connect timeout, write timeout, read timeout, `408`, `502`, `503`, `504`, redirect và xác thực lại đến request body.
5. Chọn cách giữ một **nguồn dữ liệu bất biến**, tái mở stream, buffer có giới hạn, spool ra đĩa, hoặc dùng **giao thức upload có thể tiếp tục** (*resumable upload*).
6. Viết ví dụ Java `HttpClient` với `BodyPublishers.ofString`, `ofByteArray`, `ofFile` và `ofInputStream`; chỉ rõ cách dùng supplier tạo stream mới mỗi lần phát.
7. Thiết kế điều kiện retry cho `PUT` và `POST` theo method, precondition, `Idempotency-Key`, fingerprint, deadline, backoff và kết quả nghiệp vụ chưa xác định.
8. Kiểm thử rằng mọi retry dùng **nội dung đúng** và không gây **tác dụng nghiệp vụ trùng**, kể cả khi response đầu bị mất sau commit.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module hướng tới hiểu toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối; đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải. Ở bài này, chúng ta tập trung vào **điều kiện tiên quyết để một client có thể truyền lại dữ liệu request mà không làm sai nội dung hoặc nghiệp vụ**.

> **Nguyên tắc trung tâm:** Để retry một request có body, cần hai câu trả lời **độc lập**: (1) *Tôi có tái tạo được request body tương đương với lần đầu không?* và (2) *Gửi lại request ấy có an toàn theo HTTP và hợp đồng nghiệp vụ không?* Nếu một trong hai là **không** hoặc **chưa biết**, client không được tự động retry.

---

## 1. Tình huống mở đầu: lần đầu đọc được tệp, lần sau lại gửi body rỗng

Một ứng dụng Java nhận được stream từ một nguồn chỉ cho đọc một lần và dùng nó làm dữ liệu upload:

```text
User chọn một tài liệu
    |
    v
Nguồn InputStream S
    |
    v
PUT /documents/42
    |
    +-- Attempt 1 đọc gần hết S, kết nối bị reset
    |
    +-- Attempt 2 dùng lại S
             |
             +-- S đã ở cuối hoặc đã bị đóng
             +-- Không còn dữ liệu để gửi như ban đầu
```

Bản thân `PUT` có ngữ nghĩa lũy đẳng của HTTP, nhưng **attempt thứ hai không còn giống attempt thứ nhất**. Nếu thư viện không báo lỗi rõ ràng, server có thể nhận một body thiếu byte, sai `Content-Length` hoặc hoàn toàn rỗng.

### Sai lầm quan trọng

```java
InputStream original = openSourceOnce();

// Đây là ý tưởng SAI nếu supplier luôn trả lại
// cùng InputStream đã bị tiêu thụ.
var body = HttpRequest.BodyPublishers.ofInputStream(
    () -> original
);
```

`BodyPublishers.ofInputStream` mong được cung cấp **một stream mới** khi cần truyền nội dung. Trả lại cùng đối tượng `original` không biến nó thành nguồn có thể đọc lại.

### Chỉ cần đổi supplier chưa chắc đã đủ

Nếu nguồn ban đầu là:

- Socket đang nhận dữ liệu thời gian thực.
- Camera/microphone stream.
- Một HTTP response body chỉ đọc một lần.
- Một generator sinh dữ liệu khác mỗi lượt.
- Tệp tạm đã bị xóa hoặc bị ứng dụng khác ghi đè.

thì việc gọi lại một hàm `open()` **không bảo đảm** nội dung được tái tạo chính xác. Ta cần xác định **cách tạo lại cùng dữ liệu**, không chỉ tạo lại một đối tượng stream.

## 2. Ba lớp cần phân biệt: nguồn, biểu diễn và byte trên đường truyền

Trong một HTTP request, có ít nhất ba lớp:

| Lớp | Ví dụ | Rủi ro khi retry |
| --- | --- | --- |
| **Nguồn dữ liệu** | `InputStream`, tệp, `byte[]`, database cursor, reactive publisher | Có thể bị tiêu thụ hoặc thay đổi |
| **Biểu diễn request** | JSON, ảnh, multipart form, dữ liệu nén | Serialize lại có thể khác byte hoặc khác nghĩa |
| **Byte được truyền** | Body octets thực sự gửi qua HTTP, có thể được mã hóa content coding | Lần hai có thể thiếu, dư hoặc khác byte |
| **Ý định nghiệp vụ** | Cập nhật tài liệu, tạo đơn, thu tiền | Có thể bị nhân tác dụng dù byte giống hệt |

Ví dụ cùng một đối tượng Java có thể được serialize thành JSON khác thứ tự field:

```json
{"sku":"BOOK-42","quantity":1}
```

và:

```json
{"quantity":1,"sku":"BOOK-42"}
```

Về mặt dữ liệu JSON, hai đối tượng có thể tương đương. Nhưng **byte khác nhau**. Nếu server chống trùng bằng fingerprint raw bytes, chúng có thể bị coi là **hai payload khác nhau**.

Ngược lại, hai `POST` có byte **giống hệt** vẫn có thể là **hai ý định tạo đơn hàng độc lập**. Vì vậy:

```text
Byte replayability      != Business idempotency
Request fingerprint     != Operation identity
Same content            != Same intended operation
```

## 3. “Đọc được một lần” nghĩa chính xác là gì?

Một nguồn dữ liệu *one-shot* chỉ cho phép tiêu thụ nội dung của nó **một lượt**, hoặc không có cách đáng tin cậy để quay lại điểm bắt đầu.

Ví dụ:

- `InputStream` từ socket: byte đã đọc không tự xuất hiện lại.
- `ServletInputStream` của một HTTP request: thường chỉ có một lượt nhận body.
- Dữ liệu lấy trực tiếp từ `System.in`.
- Generator có trạng thái tiến lên, không lưu lại đầu ra.
- Một reactive **hot publisher** không replay lịch sử cho subscriber mới.
- Tệp hoặc pipe được tạo và xóa ngay sau lần đọc đầu.

### Đọc lại không chỉ là gọi `read()` lần hai

```java
int first = stream.read();  // tiêu thụ một byte
int second = stream.read(); // đọc byte kế tiếp, không phải byte đầu
```

Sau khi stream đi tới cuối, `read()` trả `-1` theo hợp đồng `InputStream`. Một stream đã đóng có thể ném `IOException`.

### `mark/reset` không phải giải pháp phổ quát

Một số `InputStream` có `markSupported() == true`, nhưng:

- Không phải stream nào cũng hỗ trợ.
- `reset()` chỉ có hiệu lực theo quy tắc `readlimit`/implementation.
- Request có thể lớn hơn vùng buffer để reset.
- Stream có thể đã bị đóng trước khi retry.
- Source bên ngoài có thể thay đổi dù object cho phép đọc lại.

**Không mặc định dùng `mark/reset` để bảo đảm retry một upload lớn.**

## 4. Bảng phân loại nguồn dữ liệu theo khả năng phát lại

| Nguồn request body | Có thể phát lại? | Điều kiện bắt buộc |
| --- | --- | --- |
| Chuỗi `String` bất biến | Thường có | Encoding/serialization ổn định |
| `byte[]` được giữ nguyên | Có thể | Không sửa mảng, đủ bộ nhớ |
| Tệp trên đĩa | Có điều kiện | Mở lại được và nội dung không thay đổi |
| Tệp tạm chỉ tồn tại trong attempt đầu | Không mặc định | Cần giữ lại tệp/snapshot |
| `InputStream` đã đọc một phần | Thường không | Phải có nguồn mới tái tạo đầy đủ dữ liệu |
| `ByteArrayInputStream` từ mảng bất biến | Có thể tạo mới | Mở **instance mới** hoặc reset hợp lệ |
| Socket/pipe đang đọc dữ liệu trực tiếp | Thường không | Cần lưu bản sao/buffer trước |
| Reactive cold publisher | Có thể | Mỗi subscription tái tạo cùng dữ liệu |
| Reactive hot publisher | Thường không | Cần replay/buffering theo contract |
| Generator dữ liệu ngẫu nhiên | Không ổn định | Seed/state/snapshot cố định |
| Multipart từ các file ổn định | Có điều kiện | Tất cả part mở lại được, metadata và semantics ổn định |
| Multipart chứa camera stream | Không mặc định | Cần thu mẫu thành snapshot hoặc resumable protocol |
| Gzip tạo lại từ nguồn | Có điều kiện | Nội dung và chính sách fingerprint/encoding thống nhất |

### “Có thể” không đồng nghĩa “luôn đúng”

Một `byte[]` hoàn toàn có thể bị code khác chỉnh sửa giữa attempt thứ nhất và attempt thứ hai. Một tệp có thể bị người dùng ghi lại. Một cold publisher có thể đọc **bản ghi database mới hơn** ở mỗi subscription.

Replayability không chỉ là thuộc tính của **kiểu dữ liệu**; đó còn là bảo đảm về **vòng đời và tính bất biến của nguồn**.

## 5. Tính phát lại và tính lũy đẳng là hai trục độc lập

Xét ma trận:

| Request body có phát lại được? | Thao tác an toàn khi lặp? | Hướng xử lý |
| --- | --- | --- |
| Có | Có | Có thể retry nếu lỗi transient và còn budget |
| Có | **Không** | **Không tự retry**; cần idempotency theo ứng dụng/đối soát |
| **Không** | Có | **Không tự retry**; cần tạo lại body hoặc resume |
| **Không** | **Không** | Dừng, lưu trạng thái chưa rõ và xây quy trình phục hồi |

Ví dụ cụ thể:

- `GET` không body: thường dễ retry khi service tạm lỗi.
- `PUT /documents/42` với body trong mảng bất biến: có thể gửi lại đúng nội dung, method idempotent.
- `PUT /documents/42` dùng socket stream chỉ đọc một lần: method idempotent, **body không replayable**.
- `POST /payments` dùng body JSON có thể đọc lại: body replayable, **nghiệp vụ không mặc định idempotent**.
- `POST /payments` dùng stream thay đổi: thiếu **cả hai bảo đảm**.

### Điểm kiểm tra trước khi retry

```text
MayRetry(operation, observation)
    = FailureMayBeTransient
      AND SafeToRepeatBusinessEffect
      AND RequestBodyReplayable
      AND SameLogicalOperation
      AND WithinAttempts
      AND WithinDeadline
      AND WithinRetryBudget
      AND NotCancelled
```

Đây là biểu thức **khái niệm**. Một SDK có thể có các bước xác thực/redirect/connection retry riêng, nhưng **không được bỏ qua các điều kiện nghiệp vụ** chỉ vì có thể tái tạo byte.

## 6. Ngữ nghĩa HTTP method khi request có body

| Method | Idempotent theo HTTP? | Body và rủi ro retry |
| --- | --- | --- |
| `GET` | Có | Thông thường truy vấn; không dựa vào body của GET để định nghĩa semantics liên thông |
| `HEAD` | Có | Tương tự GET cho metadata |
| `PUT` | Có | Đặt trạng thái tài nguyên đích; **phải phát lại cùng trạng thái mong muốn** |
| `DELETE` | Có | Xóa liên kết tài nguyên đích; status retry có thể khác |
| `POST` | **Không mặc định** | Có thể tạo nhiều tài nguyên/tác dụng cho cùng body |
| `PATCH` | **Không mặc định** | Patch tăng số đếm khác patch đặt giá trị tuyệt đối |
| `OPTIONS` | Có | Thường truy vấn khả năng giao tiếp |
| `TRACE` | Có theo HTTP | Thường bị chặn vì lý do bảo mật |

### Ví dụ `PUT`

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/pdf
Content-Length: 2048

...2048 bytes...
```

Nếu server tuân ngữ nghĩa `PUT`, nhiều request **giống nhau** với cùng tài nguyên đích có tác dụng đặt trạng thái tương đương một lần. Nhưng nếu attempt thứ hai chỉ gửi **1024 byte** vì nguồn stream bị tiêu thụ, đây **không phải request giống nhau**.

### Ví dụ `POST`

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Nếu gửi giống hệt hai lần, server có thể tạo hai đơn. **Giữ byte nguyên vẹn là điều kiện kỹ thuật cần thiết cho retry, không đủ cho chống trùng nghiệp vụ.**

## 7. Một read timeout không chứng minh server chưa đọc hết body

Có nhiều thời điểm lỗi xảy ra:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Server
    participant D as Database
    C->>G: PUT /documents/42 (body stream)
    G->>S: Chuyển body theo phần/chunk
    Note over C,G: Client mất kết nối
    G->>S: Gateway có thể đã buffer/gửi đủ body
    S->>D: Ghi document 42
    D-->>S: COMMIT
    S--xC: Response không tới client
    Note over C: Outcome chưa xác định
```

**Lỗi gửi body và lỗi nhận response là hai chuyện khác nhau**, nhưng từ góc nhìn client đều có thể thiếu thông tin.

| Điểm gặp lỗi | Có biết server đã xử lý? | Kết luận đúng |
| --- | --- | --- |
| Chưa tạo được kết nối, chưa có attempt nào gửi | Có thể suy không gửi trên kết nối đó | Còn phải xét retry ngầm/attempt khác |
| Đã gửi một phần request body | Không chắc | Gateway có thể buffer, server có thể ghi từng phần |
| Đã gửi đủ body, chưa nhận headers response | Không chắc | Server có thể đang xử lý hoặc đã commit |
| Đã nhận response headers, body response lỗi giữa chừng | Tùy status/contract | Có thể thiếu dữ liệu phản hồi nhưng tác dụng đã xong |
| Sau commit, response thất lạc | Server đã có tác dụng | Retry thiếu bảo vệ có thể tạo duplicate |

### Không dùng TCP ACK làm xác nhận nghiệp vụ

TCP ACK xác nhận dữ liệu ở tầng truyền tải được nhận theo protocol. Nó **không xác nhận**:

- HTTP handler đã xử lý xong.
- Database transaction đã commit.
- Payment provider đã thu tiền.
- Email/webhook chỉ được gửi một lần.

Với thao tác ghi, muốn xác nhận phải có **response hợp lệ, operation status hoặc bằng chứng nghiệp vụ**.

## 8. Byte đã gửi một phần không phải “byte còn thiếu để gửi tiếp”

Giả sử đang gửi tệp 10 MiB thì kết nối đứt ở thời điểm client đã viết 7 MiB vào socket.

Client **không thể mặc định**:

```text
Còn 3 MiB -> mở kết nối mới -> chỉ gửi 3 MiB cuối.
```

Vì:

1. Số byte được client ghi không đồng nghĩa số byte server đã lưu bền vững.
2. Gateway có thể nhận và buffer một lượng khác.
3. Server có thể không hỗ trợ thao tác nối thêm dữ liệu.
4. Byte còn lại cần được gắn đúng upload session, offset và checksum.
5. Một request mới có thể bị hiểu là **tài nguyên hoàn toàn mới**.
6. HTTP truyền tải chunked không tự định nghĩa cơ chế upload resume.

**Chỉ gửi phần còn lại khi API có giao thức resume/chunk upload với offset, định danh phiên và quy tắc đối soát chính thức.**

## 9. `Transfer-Encoding: chunked` không biến upload thành resumable

Trong HTTP/1.1, một request có thể truyền body theo chunked transfer coding:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked
Content-Type: application/octet-stream

4
ABCD
3
EFG
0

```

Các con số ở ví dụ chỉ framing minh họa cho các chunk ở **một kết nối**. Khi kết nối hỏng, client **không thể tự động** mở kết nối mới gửi tiếp từ chunk trước đó mà không có protocol ứng dụng hỗ trợ.

HTTP/2 và HTTP/3 có cách framing stream khác; chúng **không dùng `Transfer-Encoding: chunked`** như HTTP/1.1. Tuy vậy, **khả năng phát lại nội dung request và tính lũy đẳng nghiệp vụ vẫn là vấn đề tương tự**.

### `Content-Length` cũng không giải quyết replayability

`Content-Length` mô tả độ dài nội dung theo ngữ nghĩa framing phù hợp, không buộc client lưu bản sao body.

Nếu body thực tế ít hơn độ dài khai báo do stream cạn, server/proxy có thể xem message không hoàn chỉnh hoặc lỗi kết nối. Không phải vì khai báo `Content-Length: 10485760` mà client tự có lại được 10 MiB ban đầu.

## 10. Java `InputStream`: nhìn thấy việc tiêu thụ nguồn

Một ví dụ tối giản:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class OneShotStreamDemo {
    public static void main(String[] args) throws Exception {
        byte[] bytes = "ABCDEF".getBytes(StandardCharsets.UTF_8);
        InputStream stream = new ByteArrayInputStream(bytes);

        System.out.println(new String(
            stream.readAllBytes(), StandardCharsets.UTF_8));
        // "ABCDEF"

        System.out.println(stream.readAllBytes().length);
        // 0: đã ở EOF, không tự quay lại từ đầu.

        // Để đọc lại, có thể tạo instance mới từ byte[] gốc.
        try (InputStream fresh = new ByteArrayInputStream(bytes)) {
            System.out.println(new String(
                fresh.readAllBytes(), StandardCharsets.UTF_8));
            // "ABCDEF"
        }

        stream.close();
    }
}
```

**Nhận xét:**

- `readAllBytes()` tiêu thụ những byte chưa đọc.
- Một số loại stream có hỗ trợ `reset()`, nhưng không thể dùng nó làm bảo đảm chung cho mọi source.
- `ByteArrayInputStream` mở lại từ `byte[]` là ví dụ đơn giản vì dữ liệu đã có trong RAM.
- Một stream từ camera/socket không có sẵn bản sao ấy.

### “Một lần đọc” có thể do chính code tạo ra

Nếu code vô tình đọc body để log rồi đưa **cùng stream** cho HTTP client, lần gửi đầu tiên có thể đã rỗng:

```java
byte[] debug = stream.readAllBytes(); // Tiêu thụ stream!
sendRequest(stream);                  // Không còn dữ liệu
```

Nếu cần debug nội dung, dùng bản snapshot có giới hạn, redact dữ liệu nhạy cảm và cung cấp **stream mới** cho bước gửi. Không log raw body thanh toán/tài khoản trong môi trường thật.

## 11. Java `HttpClient`: những kiểu `BodyPublisher` cần biết

Java 11+ cung cấp `java.net.http.HttpRequest.BodyPublishers`:

| Publisher | Nguồn dữ liệu | Cần chú ý |
| --- | --- | --- |
| `noBody()` | Không có body | Không có dữ liệu cần replay |
| `ofString(String)` | Chuỗi đã có | Giữ chuỗi và charset/payload ổn định |
| `ofByteArray(byte[])` | Mảng byte | Không sửa nội dung giữa attempts |
| `ofFile(Path)` | Tệp | Tệp phải còn, mở lại được và nội dung ổn định |
| `ofInputStream(Supplier<InputStream>)` | Hàm tạo stream | Supplier phải cung cấp stream **mới, đầy đủ** cho mỗi lần cần gửi |
| `fromPublisher(Flow.Publisher)` | Publisher do ứng dụng cung cấp | Phải hiểu publisher có hỗ trợ subscription/replay không |
| `concat(...)` | Ghép các body publisher | **Mọi thành phần** đều phải có thể tái cung cấp dữ liệu |

Không có bảo đảm rằng chỉ cần lưu **đối tượng `HttpRequest`** là mọi nguồn phía dưới tự biến thành replayable. Khả năng đó còn phụ thuộc publisher, file, supplier và trạng thái dữ liệu.

### `ofString` thường đơn giản

```java
String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofString(
        json, java.nio.charset.StandardCharsets.UTF_8);
```

String trong Java bất biến. Nếu dùng cùng `json` và charset, ta có một nguồn có thể tạo lại byte ổn định.

Nhưng nếu tạo `json` từ **giá hiện tại, timestamp hoặc dữ liệu database thay đổi**, cần freeze giá trị **trước attempt đầu**, không serialize lại từ state khác ở mỗi retry.

## 12. Sai và đúng với `BodyPublishers.ofInputStream`

### Sai: supplier luôn trả về stream đã bị dùng

```java
InputStream once = Files.newInputStream(path);

// Sai: cùng object được trả mỗi lần.
// Khi đã đọc hết/đóng, nó không tái tạo dữ liệu.
HttpRequest.BodyPublisher wrong =
    HttpRequest.BodyPublishers.ofInputStream(
        () -> once);
```

### Đúng về kỹ thuật: mỗi lần cung cấp stream mới

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;

public class FreshStreamPublisher {
    public static HttpRequest.BodyPublisher fromFile(Path path) {
        return HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(path); // MỞ MỚI
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
    }
}
```

Khi HTTP client cần gửi body, supplier có thể được gọi để lấy stream. Khi việc phát nội dung cần **lặp lại** (ví dụ một attempt mới hoặc các hành vi client được cho phép), supplier phải trả stream đọc từ **đầu nguồn**.

### Bốn điều vẫn phải kiểm tra

1. **Tệp có còn tồn tại?** Nếu bị xóa sau lần đầu, supplier sẽ không thể mở lại.
2. **Tệp có bị thay đổi?** Mở lại cùng path nhưng byte có thể khác.
3. **Quyền đọc còn không?** File permission/lock có thể thay đổi.
4. **Tác dụng nghiệp vụ có an toàn khi lặp?** Tạo được stream mới không đồng nghĩa được phép retry `POST`.

Một stream supplier đúng chỉ giải quyết **khả năng cung cấp dữ liệu**, không giải quyết **chống trùng server-side**.

## 13. Ví dụ Java đầy đủ: gửi lại `PUT` với tệp bất biến

Ví dụ sau gửi `PUT` tới **một URI tài nguyên cố định**. `PUT` idempotent theo ngữ nghĩa HTTP nếu endpoint thực hiện đúng việc đặt trạng thái tài nguyên đích.

Giả định:

- API thử nghiệm nhận `PUT /documents/doc-1001`.
- Tệp nguồn là **snapshot bất biến** được giữ trong suốt thao tác.
- Client chỉ retry **timeout hoặc `502`/`503`/`504`**.
- Không có một precondition cũ cần hòa giải riêng.
- Tối đa ba attempts, có deadline và backoff.
- Những exception không được phân loại sẽ được truyền ra.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.file.Path;
import java.time.Duration;

public class ReplayablePutFile {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(10).toNanos();

    private static boolean transientStatus(int status) {
        return status == 502 || status == 503 || status == 504;
    }

    public static void main(String[] args) throws Exception {
        Path snapshot = Path.of("document-snapshot.pdf");
        URI uri = URI.create(
            "http://127.0.0.1:8080/documents/doc-1001");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long started = System.nanoTime();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = TOTAL_NS
                - (System.nanoTime() - started);

            if (remaining <= Duration.ofMillis(100).toNanos()) {
                System.out.println("Dừng: hết deadline");
                return;
            }

            // ofFile mở nội dung từ path khi publisher cần phát.
            // Phải giữ file này bất biến giữa các attempt.
            HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Content-Type", "application/pdf")
                .timeout(Duration.ofNanos(Math.min(
                    Duration.ofSeconds(3).toNanos(),
                    remaining
                )))
                .PUT(HttpRequest.BodyPublishers.ofFile(snapshot))
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                System.out.println("Attempt " + attempt + ": " + status);

                if (!transientStatus(status)) {
                    // 200/201/204 là thành công thường gặp.
                    // 400/409/412/... cần xử lý theo API contract.
                    return;
                }
            } catch (HttpTimeoutException ex) {
                System.out.println(
                    "Attempt " + attempt + " timeout.");
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Dừng: hết attempts");
                return;
            }

            long waitMs = attempt == 1 ? 200L : 400L;
            long availableNs = TOTAL_NS
                - (System.nanoTime() - started);

            if (availableNs <= Duration.ofMillis(
                    waitMs + 100L).toNanos()) {
                System.out.println("Dừng: không đủ thời gian retry");
                return;
            }

            Thread.sleep(waitMs);
        }
    }
}
```

### Giới hạn của ví dụ

- `ofFile` không tự tạo **immutable snapshot**. Nếu tệp thay đổi giữa attempt, byte thay đổi. Tên `document-snapshot.pdf` chỉ là quy ước; ứng dụng phải **thực sự giữ bản snapshot ổn định**.
- Ví dụ không parse `Retry-After`; production phải tôn trọng nó nếu áp dụng, không retry `503` sớm hơn chỉ dẫn.
- `Thread.sleep` chặn thread; hệ thống async nên dùng scheduler có cancellation.
- Không có retry budget toàn service, circuit breaker hoặc distributed deadline.
- `HttpRequest.timeout` không phải hard wall-clock guarantee cho mọi bước bên ngoài semantics thư viện.
- Với `PUT` có `If-Match`, retry sau khi request đầu thành công có thể nhận `412`; cần `GET`/đối soát, không tự coi là thất bại.
- Chỉ minh họa một **API test tuân ngữ nghĩa PUT**. Không dùng lại thuật toán này cho `POST /payments` chưa có bảo đảm chống trùng.

### Vì sao tạo publisher mới ở từng attempt?

Cách này làm rõ ý định mở lại nguồn tệp. Việc một `BodyPublisher` của JDK có thể hỗ trợ nhiều subscription không thay thế yêu cầu **file ổn định** và **server hiểu cùng request như cùng trạng thái đích**.

## 14. `BodyPublishers.ofByteArray`: buffer được nhưng có giới hạn

Khi body nhỏ và biết rõ giới hạn, có thể đọc một lần thành mảng byte rồi giữ nguyên mảng để phát lại:

```java
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

byte[] snapshot = "{\"value\":42}"
    .getBytes(StandardCharsets.UTF_8);

// Không sửa snapshot trong thời gian operation còn có thể retry.
HttpRequest.BodyPublisher body =
    HttpRequest.BodyPublishers.ofByteArray(snapshot);
```

### Ưu điểm

- Không phụ thuộc nguồn stream ban đầu còn mở.
- Có thể kiểm tra checksum hoặc so byte giữa attempts.
- Dễ dùng lại với retry/redirect có kiểm soát.
- Phù hợp body JSON nhỏ hoặc dữ liệu metadata.

### Nhược điểm

- Body lớn chiếm RAM.
- Hàng nghìn request đồng thời buffer nhiều MiB có thể gây áp lực heap.
- Mảng byte có thể bị sửa; cần bảo đảm ownership/immutability.
- Dữ liệu nhạy cảm tồn tại trong bộ nhớ và phải được xử lý theo chính sách bảo mật.
- **Buffer đủ byte không tự chống duplicate business effect**.

### Đừng dùng `readAllBytes()` cho nguồn không giới hạn

Một response/input stream lớn hoặc dữ liệu do người dùng tải lên có thể làm hết bộ nhớ nếu đọc toàn bộ vào `byte[]` mà không giới hạn.

Với file lớn, chọn **streaming từ snapshot ổn định** hoặc **spool ra đĩa có quota**, không mặc định dồn mọi thứ vào heap.

## 15. Spool ra đĩa để biến one-shot source thành replayable source

Khi nguồn ban đầu chỉ đọc một lần nhưng cần retry kỹ thuật, có thể:

1. Đọc stream ban đầu **một lần**.
2. Ghi nội dung vào tệp tạm hoặc object storage có kiểm soát.
3. Kiểm tra **kích thước và checksum**.
4. Giữ bản snapshot ổn định cho đến khi thao tác kết thúc hoặc hết thời gian đối soát.
5. Mỗi attempt mở một input stream **mới** từ snapshot đó.
6. Xóa snapshot theo chính sách sau khi thật sự không còn cần retry/đối soát.

```mermaid
flowchart TD
    A[One-shot input stream] --> B[Spool dữ liệu trong giới hạn]
    B --> C{Ghi đủ dữ liệu và checksum hợp lệ?}
    C -- Không --> D[Dừng, không phát body thiếu]
    C -- Có --> E[Snapshot bất biến]
    E --> F[Attempt 1: mở stream mới]
    F --> G{Cần retry và an toàn khi lặp?}
    G -- Có --> H[Attempt 2: mở stream mới từ cùng snapshot]
    G -- Không --> I[Kết thúc hoặc đối soát]
    H --> I
    I --> J[Dọn snapshot theo retention policy]
```

### Các yếu tố vận hành cần thiết

| Yếu tố | Vì sao quan trọng |
| --- | --- |
| Giới hạn kích thước | Tránh nguồn vô hạn làm đầy đĩa |
| Quota theo user/tenant | Tránh một khách hàng chiếm toàn bộ storage |
| Checksum | Phát hiện snapshot bị thiếu/thay đổi |
| Quyền truy cập file | Tránh lộ nội dung upload |
| Mã hóa nếu cần | Bảo vệ dữ liệu nhạy cảm khi lưu tạm |
| Dọn dẹp khi crash | Không để file tạm tồn tại vô hạn |
| Retention | Giữ đủ lâu cho retry, không giữ quá cần thiết |
| Disk-space handling | Không tiếp tục gửi snapshot chưa hoàn tất |
| Atomic finalize | Chỉ đánh dấu snapshot hoàn chỉnh khi ghi đủ |
| Cancellation | Nếu caller hủy, dọn an toàn; chưa chắc server đã rollback |

**Spooling chỉ cải thiện khả năng replay body; nó không giải quyết chính sách retry của `POST` hoặc unknown outcome sau commit.**

## 16. Multipart/form-data: retry còn phải kiểm tra từng part

Ví dụ upload qua multipart:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=BOUNDARY-42

--BOUNDARY-42
Content-Disposition: form-data; name="document"; filename="report.pdf"
Content-Type: application/pdf

...bytes của PDF...
--BOUNDARY-42
Content-Disposition: form-data; name="note"

Quarterly report
--BOUNDARY-42--
```

Body bao gồm **boundary, header của từng part, metadata và nội dung part**.

### Những rủi ro

- Tệp PDF nguồn đã đóng hoặc thay đổi.
- Một part lấy từ stream mạng chỉ đọc một lần.
- Field `note` được lấy từ state mới giữa attempts.
- Bộ tạo multipart tạo **boundary mới**, làm raw bytes khác.
- Thứ tự part thay đổi.
- `Content-Type`/encoding của một part không được giữ nguyên.
- Server dùng fingerprint trên raw bytes nhưng client lại serialize lại khác byte.
- `POST /attachments` mỗi lần có thể tạo một attachment mới.

### Hai chính sách fingerprint khác nhau

**Raw-byte fingerprint:** Server yêu cầu **exact body bytes**. Client phải giữ cả boundary và cách serialize ổn định hoặc snapshot toàn bộ multipart body.

**Semantic fingerprint:** Server so theo **tên field, giá trị và hash nội dung part** sau parse; hai multipart message khác boundary vẫn có thể tương đương theo hợp đồng.

Không mặc định mọi API hỗ trợ semantic fingerprint; với `Idempotency-Key`, phải đọc đúng chính sách server.

### Không chỉ lưu tên tệp

`filename="report.pdf"` không chứng minh nội dung part giống nhau. File có thể bị ghi đè bằng dữ liệu mới trong khi vẫn giữ tên. Dùng byte snapshot hoặc checksum nếu cần xác minh.

## 17. Content coding, nén và checksum

Một request có thể mang:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

...gzip-compressed JSON bytes...
```

Phân biệt:

- `Content-Type` mô tả media type của nội dung, ví dụ JSON.
- `Content-Encoding` mô tả **content coding** đã áp dụng, ví dụ gzip.
- `Accept` mô tả dạng response client chấp nhận, **không làm request body replayable**.
- `Content-Length` (nếu có và hợp lệ với framing) mô tả độ dài byte content được gửi theo context.
- Header checksum tự định nghĩa chỉ có ý nghĩa nếu **API công bố cách tính/kiểm**.

### Cùng JSON nhưng gzip bytes có thể khác

Hai lần nén cùng JSON có thể tạo byte khác nhau nếu compressor thêm metadata hoặc khác cách cấu hình nén. Nếu API fingerprint **raw encoded body bytes**, khác biệt đó có thể khiến cùng key bị từ chối.

Lựa chọn:

1. **Snapshot byte đã nén** rồi gửi lại chính byte đó.
2. Server fingerprint dữ liệu **sau giải mã** theo quy tắc đã công bố.
3. Chuẩn hóa cách nén để tạo byte ổn định, nếu có yêu cầu cụ thể.

Không đoán server hash dữ liệu **trước hay sau** content decoding. Và không dùng checksum để thay thế việc xác thực/quyền truy cập.

### Checksum không bảo đảm không tạo duplicate

Một checksum giúp kiểm tra dữ liệu giống nhau hoặc truyền đầy đủ, nhưng hai `POST` có cùng checksum vẫn có thể là **hai thao tác độc lập hợp lệ**. Cần **operation identity** để chống lặp tác dụng.

## 18. Phân biệt replayability với redirect và authentication challenge

Một request có thể phải **gửi body thêm lần nữa** ngay cả khi ứng dụng không chủ động viết vòng retry.

### `307` và `308` giữ method và body

Ví dụ:

```http
POST /old-upload HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream

...stream data...
```

Server trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-upload
```

Theo ngữ nghĩa `307`, client khi tự động theo redirect **không được đổi method**; nó phải chuẩn bị gửi lại `POST` và body đến target mới. Với one-shot body, HTTP client có thể **không làm được**.

`308 Permanent Redirect` cũng giữ method theo quy tắc tương ứng.

**Không bật auto-follow redirect mà bỏ qua khả năng replay body và chính sách gửi credential đến target mới.**

### `301`, `302` và `303` khác

- Với `301`/`302`, lịch sử triển khai có thể đổi `POST` thành `GET` trong một số trường hợp theo ngữ nghĩa được cho phép.
- `303 See Other` thường hướng client truy cập tài nguyên khác bằng `GET` hoặc `HEAD`.

Do đó không thể xử lý mọi redirect bằng cách “gửi lại y nguyên body”.

### `401`/`407` và yêu cầu xác thực lại

Một HTTP client có thể cần gửi lại request sau challenge xác thực:

- `401 Unauthorized` từ server.
- `407 Proxy Authentication Required` từ proxy.

Ngay cả khi ứng dụng chỉ gọi `send()` một lần, việc auth negotiation có thể làm client phải replay body, tùy thư viện và cách kết nối. Nếu body là one-shot stream, lần phát tiếp có thể lỗi.

### Kiểm tra thiết kế trước khi gửi file lớn

- Có thể gửi authorization từ đầu theo cơ chế an toàn được API cho phép không?
- Endpoint có redirect không?
- Redirect có chuyển sang host khác không? Credential có được chuyển tiếp đúng chính sách không?
- Body publisher có thể cung cấp stream mới khi thư viện cần không?
- Nếu không thể replay, có cho phép tắt redirect tự động và giải quyết thủ công không?

**Không vô hiệu hóa TLS hoặc gửi token sang host lạ chỉ để làm retry/redirect dễ hơn.**

## 19. `Expect: 100-continue` giảm rủi ro gửi thừa, không tạo replayability

Với một số request lớn, client có thể dùng cơ chế `Expect: 100-continue` của HTTP/1.1 để **chờ tín hiệu tạm thời** trước khi gửi body.

```http
POST /uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 10485760
```

Một luồng lý tưởng:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers, Expect: 100-continue
    S-->>C: 100 Continue
    C->>S: Body 10 MiB
    S-->>C: 201 Created hoặc status cuối theo API
```

### Điều `100 Continue` thực sự nói

Nó là **interim response**, không phải xác nhận nghiệp vụ đã hoàn tất. Nó **không**:

- Bảo đảm body được gửi và lưu đủ.
- Bảo đảm request không bị xử lý hai lần.
- Thay thế response cuối `2xx`.
- Làm một stream chỉ đọc một lần có thể mở lại.
- Cho phép retry `POST` sau timeout mà không có idempotency.

HTTP client/server còn có thể áp timeout và cách xử lý `100-continue` khác nhau. Không phụ thuộc vào cơ chế này để bảo vệ giao dịch tài chính.

## 20. Upload có thể tiếp tục: cần protocol ở tầng ứng dụng

Nếu upload lớn và kết nối không ổn định, giải pháp đôi khi tốt hơn “gửi lại toàn file” là **resumable upload**.

Một protocol ứng dụng minh họa:

1. Client tạo upload session `U` và lưu ID.
2. Server công bố tổng kích thước, offset đã nhận và cách kiểm tra checksum.
3. Client gửi từng phần với **định danh part/offset**.
4. Khi timeout, client **truy vấn trạng thái của U**.
5. Client gửi lại đúng phần chưa được xác minh hoặc tiếp tục từ offset tin cậy.
6. Server xác minh đủ byte/checksum trước khi công bố resource hoàn chỉnh.
7. Client hoàn tất/commit bằng một operation có idempotency contract.

### Ví dụ protocol tùy biến, không phải HTTP mặc định

```http
POST /upload-sessions HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: upload-op-1001

{"filename":"report.pdf","size":10485760}
```

Server giả định trả:

```http
HTTP/1.1 201 Created
Location: /upload-sessions/U1001
Content-Type: application/json

{"uploadId":"U1001","receivedBytes":0}
```

Client gửi một part bằng URI ổn định:

```http
PUT /upload-sessions/U1001/parts/0 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
X-Part-SHA256: <sha256-hex>
Content-Length: 1048576

...1 MiB bytes...
```

`X-Part-SHA256` là **header tùy biến của API minh họa**, không phải một header bắt buộc được HTTP tự kiểm tra.

Server có thể:

- Khóa part ID `0` với checksum và byte cố định.
- Gửi lại part `0` với cùng nội dung: không nhân tác dụng.
- Từ chối cùng part ID nhưng checksum khác.
- Trả danh sách/offset các part đã commit.
- Chỉ hoàn tất upload khi đủ part và checksum toàn file khớp.

### Tại sao cần tra cứu offset/part?

Nếu response của `PUT /parts/0` bị mất, client không biết part đã commit chưa. Nó có thể:

- Truy vấn `GET /upload-sessions/U1001` theo API.
- Dùng `PUT` cùng URI part và nội dung nếu endpoint thực hiện idempotent.
- Không tùy tiện dùng `POST /parts` tạo part mới cho cùng dữ liệu.

**Các URI, header và body ở ví dụ này là hợp đồng tự thiết kế, không phải tính năng upload resume tự có của HTTP.**

## 21. Đừng lạm dụng `Content-Range` trên `PUT` như một chuẩn upload resume phổ quát

Có thể bạn thấy `Content-Range` trong response `206 Partial Content` khi tải **một phần** tài nguyên bằng HTTP range request. Điều đó **không có nghĩa** mọi server sẽ chấp nhận `PUT` với `Content-Range` để ghi nối các phần của file.

HTTP chuẩn quy định server **không nên diễn giải `PUT` có `Content-Range` thành cập nhật từng phần một cách tùy tiện**; `PUT` có semantics thay thế trạng thái của target resource, còn partial update cần cơ chế chuyên biệt.

Các lựa chọn thực tế:

- API upload-session với part URI/ID cố định.
- `PATCH` với media type và offset semantics **được endpoint công bố**.
- Protocol resumable upload như **tus** nếu hệ thống chọn triển khai (đây là protocol riêng trên HTTP).
- Giao thức upload nhiều phần của một object storage, với upload ID và part number.

### Phân biệt download range và upload resume

| Hoạt động | HTTP mechanism | Điều cần thêm |
| --- | --- | --- |
| Tải một phần file | `Range`/`206 Partial Content` khi server hỗ trợ | Ghép byte và validator phù hợp |
| Upload lại toàn file | `PUT` hoặc `POST` theo API | Body replayable và idempotency |
| Upload tiếp từ offset | Protocol upload riêng | Upload ID, offset, checksum và đồng bộ trạng thái |
| Gửi lại một part | URI/part ID cố định hoặc mechanism riêng | Dedup và checksum của part |
| Hoàn tất upload | Operation commit | Tránh commit hai lần; tham chiếu bền vững |

**Không được tự chuyển một request upload thường thành request upload tiếp tục khi server không có hợp đồng hỗ trợ.**

## 22. Server có thể xử lý streaming và gây tác dụng từng phần

Một server không nhất thiết phải đợi nhận **toàn bộ body** mới bắt đầu xử lý.

Ví dụ handler stream:

```text
Đọc part 1 -> ghi file tạm
Đọc part 2 -> ghi file tạm
Đọc part 3 -> ghi database metadata
Client mất kết nối trước part cuối
```

Khi đó server có thể để lại:

- File tạm chưa hoàn chỉnh.
- Record upload ở trạng thái `IN_PROGRESS`.
- Một số part đã lưu.
- Log/event đã phát.
- Tài nguyên được commit sớm do lỗi thiết kế.

### Thiết kế server an toàn hơn

1. Phân biệt **RECEIVING**, **VALIDATING**, **COMMITTING**, **COMPLETED**, **FAILED/EXPIRED**.
2. Giới hạn kích thước body, thời gian đọc và số part.
3. Kiểm tra checksum/số byte trước khi công bố tài nguyên hoàn chỉnh.
4. Dùng file tạm và thao tác finalize có kiểm soát.
5. Gắn upload với operation ID/tenant.
6. Dọn bản ghi/file tạm theo retention có bảo mật.
7. Chống đồng thời hai writer vào cùng upload session khi không cho phép.
8. Lưu trạng thái để sau timeout client có thể query và tiếp tục an toàn.

Không đánh đồng “đã nhận 70% byte” với “tài nguyên đã hoàn tất”. Trạng thái nghiệp vụ cuối cần rõ ràng.

### Vì sao server-side cleanup quan trọng?

Nếu một upload bị lỗi ở 90% và client không thể retry, file tạm có thể tồn tại lâu, chiếm đĩa hoặc lộ dữ liệu. Cần cleanup định kỳ, quota và bảo vệ truy cập; việc client đóng connection **không bảo đảm server tự dọn hoàn toàn**.

## 23. `POST` có `Idempotency-Key` vẫn cần body phát lại được

Giả sử server hỗ trợ:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-order-5001

{"sku":"BOOK-42","quantity":1}
```

Server có thể lưu:

```text
scope = tenant-A + POST /orders
key = op-order-5001
fingerprint = hash(request payload theo contract)
state = COMPLETED
resource = /orders/101
```

Nếu response mất, client chỉ có thể gửi retry đúng nghĩa khi:

- Giữ cùng key.
- Giữ payload/fingerprint **tương đương**.
- Giữ scope/account đúng.
- Không vượt TTL và chính sách retry.
- Có nguồn body gửi lại được.
- Server thật sự dedup và trả kết quả đã lưu hoặc reference.

### Khi stream đầu đã mất, key không tái tạo byte

Giả sử `POST` gửi dữ liệu từ camera stream trực tiếp rồi bị timeout. Dù có key, client có thể **không tạo lại cùng video segment**. Server thấy cùng key nhưng body khác sẽ cần từ chối mismatch, không tự coi đó là retry hợp lệ.

**Idempotency key giúp server nhận diện operation, không tạo ra bản sao dữ liệu đã mất.**

### Ngược lại: body replayable nhưng key thay đổi

Nếu client có byte snapshot hoàn chỉnh nhưng sinh key mới mỗi retry, server có thể tạo nhiều order. Hai điều kiện bảo vệ phải đi cùng nhau.

## 24. Tệp thay đổi giữa hai attempt: lỗi khó phát hiện

Một API upload hồ sơ:

```text
t=0s: người dùng chọn report.pdf, 1 MiB
t=1s: attempt đầu bắt đầu gửi report.pdf
t=2s: ứng dụng khác ghi đè report.pdf với nội dung mới
t=3s: attempt đầu timeout
t=4s: retry mở lại cùng path report.pdf
```

Mặc dù path giống nhau, **byte khác**.

### Những cách bảo vệ

- Tạo snapshot bất biến trước attempt đầu.
- Khóa quyền ghi/sở hữu tệp trong lúc upload nếu môi trường cho phép.
- Tính hash trước và sau gửi; nếu hash khác thì **không coi là retry cùng payload**.
- Sử dụng content-addressed temporary storage nếu kiến trúc cho phép.
- Gắn version/ETag của nguồn khi dữ liệu đến từ object storage.
- Với file có thể thay đổi trong lúc đọc, dùng snapshot/copy-on-write hoặc phương án đủ mạnh để tránh TOCTOU.

### Hash trước và sau chưa chắc đã giải quyết TOCTOU hoàn toàn

Một file có thể thay đổi **trong khi** đang được đọc, rồi trở lại trạng thái cũ trước lúc kiểm tra. Với giao dịch quan trọng cần một nguồn dữ liệu thật sự bất biến hoặc cơ chế snapshot hệ thống file/object storage, không chỉ dựa vào hai lần kiểm tra kích thước/mtime.

## 25. Request đã nén, ký số hoặc gắn timestamp

Một request có thể phụ thuộc vào:

- Chữ ký HMAC của **byte body**.
- Timestamp/nonce trong header.
- `Content-Encoding: gzip`.
- Checksum riêng của API.
- Một token hết hạn giữa retry.
- Multipart boundary được tạo ngẫu nhiên.

Khi retry, có hai lớp cần giữ đúng:

1. **Ý định nghiệp vụ và payload** có cùng nghĩa theo hợp đồng.
2. **Thông điệp truyền đi** được ký/mã hóa hợp lệ tại thời điểm gửi.

### Re-sign có thể được phép, đổi ý định thì không

Một API có thể cho client tạo lại chữ ký/timestamp cho retry, trong khi vẫn giữ:

```text
operationId = K
business payload = P
fingerprint(P) = F
```

Nhưng nếu server fingerprint toàn bộ raw request gồm cả timestamp, retry sẽ bị mismatch trừ khi contract có cách loại metadata không liên quan.

Phải phân biệt **header kỹ thuật thay đổi có chủ đích** (chữ ký, trace ID) với **dữ liệu nghiệp vụ cần giữ nguyên** (số tiền, recipient, order quantity).

### Không dùng lại chữ ký đã hết hạn

Nếu chữ ký gắn thời điểm hết hạn, giữ lại raw bytes cùng chữ ký cũ có thể khiến attempt thứ hai bị `401`/`403`. Cần cơ chế ký lại **đúng hợp đồng**, không bỏ xác thực hoặc tự đổi payload.

## 26. Điều kiện retry sau status HTTP và lỗi kết nối

| Status/sự kiện | Có thể thử lại? | Điều kiện liên quan đến body |
| --- | --- | --- |
| `200`/`201`/`204` thành công | Thường dừng | Không gửi thêm |
| `202 Accepted` | Không gửi lại thao tác submit chỉ vì job chưa xong | Poll trạng thái theo contract |
| `400`/`415`/`422` | Thường dừng | Sửa cú pháp/media type/schema |
| `401`/`407` | Tùy auth contract | Body có thể cần phát lại sau challenge |
| `409` | Không retry mù | Có thể là operation đang chạy/ xung đột |
| `412` | Không retry y nguyên | Precondition cũ; cần đối soát |
| `408 Request Timeout` | Có điều kiện | Cần hiểu request đã gửi tới đâu |
| `413 Content Too Large` | Thường dừng | Cần giảm/chia body theo API |
| `429 Too Many Requests` | Có điều kiện | Tôn trọng `Retry-After` và rate-limit scope |
| `500 Internal Server Error` | Chỉ khi có cơ sở | Có thể xảy ra sau commit |
| `502 Bad Gateway` | Có điều kiện | Không suy upstream chưa xử lý |
| `503 Service Unavailable` | Có điều kiện | Backoff, `Retry-After` nếu có |
| `504 Gateway Timeout` | Có điều kiện | Outcome có thể chưa xác định |
| Connect timeout | Có thể | Xét previous attempts/retry ngầm |
| Write timeout giữa body | **Không mặc định** | Server có thể nhận một phần/đủ |
| Read timeout sau body | **Không mặc định** | Server có thể đã commit |
| `307`/`308` redirect | Không phải retry lỗi | Giữ method/body; cần replayable publisher |

**Lỗi transient chỉ là một điều kiện cần.** Với `POST` có side effect, luôn kiểm tra idempotency và business result trước khi tự gửi lại.

## 27. Deadline, `Retry-After` và giới hạn số lần thử

Giả sử:

```text
maxAttempts = 3
overallDeadline = 8 giây
perAttemptTimeout = 2 giây
baseBackoff = 200 ms
maxBackoff = 2 giây
```

Một retry hợp lệ cần:

```text
1. Đã gặp lỗi có thể hồi phục.
2. Cùng operation và an toàn khi lặp.
3. Body phát lại được, không thiếu dữ liệu.
4. Còn attempts.
5. Còn overall deadline.
6. Chưa bị caller hủy.
7. Retry budget/circuit breaker cho phép.
8. Chờ đủ theo backoff + jitter + Retry-After.
```

### `Retry-After` không bảo đảm body có thể phát lại

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

Chờ 5 giây chỉ giải quyết **thời điểm**. Nếu stream đã mất hoặc thao tác không lũy đẳng, client vẫn **không được retry**.

### Cách tính chờ

```text
localDelay = cappedExponentialBackoffWithJitter(retryNumber)
serverDelay = parseRetryAfterIfAny(response)
wait = max(localDelay, serverDelay)

remaining = overallDeadline - elapsed

if wait + minimumUsefulAttemptTime > remaining:
    STOP
else:
    waitCancellably(wait)
    revalidateBodyAndOperation()
    retry()
```

Nếu `Retry-After` dài hơn deadline, không cắt nó xuống để thử lại sớm. Dừng hoặc bàn giao cho workflow nền có thiết kế riêng.

## 28. Khi không replay được body, còn những lựa chọn nào?

| Tình huống | Phương án khả thi | Điều kiện |
| --- | --- | --- |
| JSON nhỏ đã được tạo từ state | Lưu byte snapshot trước attempt đầu | Bộ nhớ đủ, bảo vệ dữ liệu |
| File lớn ổn định | Mở file mới cho mỗi attempt | File không đổi, kiểm tra toàn vẹn |
| Stream chỉ đọc một lần | Spool ra đĩa trước khi gửi | Quota, encryption, cleanup |
| Dữ liệu sự kiện live | Chia thành segment có ID/checksum | Protocol hỗ trợ segment |
| Upload lớn qua mạng không ổn định | Resumable/multipart upload có session ID | Server hỗ trợ offset/part state |
| POST thanh toán với outcome unknown | Tra cứu transaction reference | Nguồn trạng thái đáng tin |
| Không biết server đã tạo tài nguyên chưa | GET/query theo business reference | Endpoint có bảo đảm phù hợp |
| File đã thay đổi | Tạo operation mới sau khi xác nhận trạng thái cũ | Không tráo payload dưới key cũ |
| Không thể tái tạo dữ liệu ban đầu | Dừng và báo trạng thái rõ | Không giả lập request bằng body khác |

### Chọn đúng thông điệp cho người dùng

Nếu upload thất bại và **không có bản sao body**, client nên nói **“không thể tiếp tục truyền dữ liệu từ nguồn cũ; hãy chọn lại tệp”** theo UX thích hợp, thay vì âm thầm gửi body rỗng.

Nếu giao dịch thanh toán timeout nhưng **kết quả chưa biết**, cần thể hiện **“đang kiểm tra trạng thái giao dịch”** hoặc tình trạng tương đương, không vội báo thất bại chắc chắn hay yêu cầu người dùng thanh toán lại.

## 29. Thực hành với `curl`: file và dữ liệu phát lại

Các lệnh giả định bạn có **API thử nghiệm** tại `http://127.0.0.1:8080`. Chúng không khẳng định server đang tồn tại hoặc hỗ trợ dedup/resume.

### 29.1. `PUT` toàn file từ nguồn trên đĩa

```bash
curl -i \
  --request PUT \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@document-snapshot.bin' \
  http://127.0.0.1:8080/documents/doc-1001
```

`--data-binary @file` gửi dữ liệu đọc từ file; khác với các dạng `--data` có thể biến đổi line ending/định dạng khi đọc file. Với HTTP, cần kiểm tra phiên bản và cách curl dựng request.

**Điều kiện retry:** file còn, byte không đổi; server tuân ngữ nghĩa PUT; lỗi tạm thời và còn ngân sách.

### 29.2. `--upload-file` thường dùng PUT

```bash
curl -i \
  --upload-file document-snapshot.bin \
  http://127.0.0.1:8080/documents/doc-1001
```

Lệnh này cũng dựa vào tệp có thể đọc lại. Nếu dùng nguồn từ stdin hoặc pipe chỉ đọc một lần, khả năng phát lại **khác** và phải kiểm tra.

### 29.3. Dùng `POST` với idempotency key nếu API thật sự hỗ trợ

```bash
curl -i \
  --header 'Content-Type: application/json' \
  --header 'Idempotency-Key: order-op-5001' \
  --data-binary '{"sku":"BOOK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
```

Nếu API cam kết dedup:

- Lưu key `order-op-5001` cho **một thao tác logic**.
- Retry phải giữ cùng key và payload.
- Server phải kiểm tra fingerprint/scope/TTL.
- Không mặc định mọi HTTP server hiểu `Idempotency-Key`.

### 29.4. Tránh retry rộng cho upload POST không có chống trùng

```bash
curl -i \
  --form 'document=@document-snapshot.bin' \
  http://127.0.0.1:8080/attachments
```

`curl` có các cờ retry như `--retry`, `--retry-all-errors` và giới hạn thời gian, nhưng **không bật retry quá rộng** cho một `POST` có side effect nếu server không chống trùng.

Với multipart form, mỗi lần tạo form có thể dùng **boundary khác**; nếu API yêu cầu fingerprint raw bytes, cần xem hợp đồng hoặc snapshot chính message body.

### 29.5. stdin/pipe là nguồn cần cân nhắc đặc biệt

```bash
cat document-snapshot.bin | curl -i \
  --data-binary @- \
  http://127.0.0.1:8080/attachments
```

Dữ liệu từ `stdin` được cung cấp thông qua pipe; không mặc định nó còn nguyên để đọc lại sau khi một attempt đã tiêu thụ. Một số tool có thể buffer một phần/toàn bộ input trước khi gửi, nhưng **không được suy một cơ chế retry an toàn chung chỉ từ cách dùng stdin**.

Hãy tự tạo file snapshot nếu cần bảo đảm phát lại và kiểm soát kích thước.

### 29.6. Kiểm tra checksum giữa các attempt

```bash
sha256sum document-snapshot.bin
```

Lệnh trên là ví dụ trong môi trường có `sha256sum`. Trên hệ điều hành khác, dùng công cụ hash tương ứng. Nếu checksum đổi giữa attempts, **không coi đó là retry cùng payload**.

Check hash trước/sau chỉ hữu ích ở mức chẩn đoán; cần nguồn immutable để tránh file thay đổi ngay trong lúc đọc.

## 30. Ma trận 32 tình huống kiểm thử

| Ca | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| T1 | `BodyPublishers.ofString`, chuỗi cố định | Nội dung byte cùng charset giữa attempts |
| T2 | `ofByteArray`, mảng không thay đổi | Body hai attempt giống byte |
| T3 | `ofByteArray`, mảng bị sửa | Test phát hiện thay đổi hoặc ngăn retry |
| T4 | `ofFile`, file bất biến | Mở lại được, checksum đúng |
| T5 | `ofFile`, file bị xóa | Dừng với lỗi nguồn, không gửi body rỗng |
| T6 | `ofFile`, file bị thay đổi | Không coi là retry cùng payload |
| T7 | `ofInputStream` trả cùng object | Attempt sau fail/EOF, không nhận diện là replay hợp lệ |
| T8 | `ofInputStream` mở stream mới | Đọc lại đủ byte từ đầu |
| T9 | Stream mạng chỉ đọc một lần | Không tự retry nếu không có snapshot |
| T10 | Reactive hot publisher | Không giả định subscriber sau nhận lịch sử |
| T11 | Reactive cold publisher đọc data live | Kiểm tra dữ liệu có thực sự bất biến |
| T12 | Multipart có file part thay đổi | Phát hiện mismatch theo fingerprint |
| T13 | Multipart tạo boundary mới | Tuân raw-byte hoặc semantic fingerprint contract |
| T14 | Body gzip khác bytes nhưng cùng JSON | Kiểm tra chính sách canonicalization |
| T15 | Upload bị ngắt sau 70% | Không tự gửi tiếp 30% nếu API không hỗ trợ |
| T16 | HTTP/1.1 chunked transfer bị ngắt | Không nhầm với resumable upload |
| T17 | `100 Continue` rồi timeout | Không suy đã commit hoặc đã có replay |
| T18 | `307` redirect với one-shot body | Không tự follow khi không thể gửi lại body |
| T19 | `401` challenge và body stream | Không replay nguồn đã tiêu thụ |
| T20 | `PUT` thành công response mất | Nếu body replayable, retry vẫn giữ cùng trạng thái đích |
| T21 | `PUT` với `If-Match` retry nhận `412` | Đối soát; không lặp vô hạn |
| T22 | `POST` cùng body, không key | Không tự cho phép retry sau read timeout |
| T23 | `POST` có key nhưng body thay đổi | Server từ chối fingerprint mismatch |
| T24 | `POST` có key, body và scope ổn định | Không tạo tác dụng nghiệp vụ thứ hai |
| T25 | `POST` có key hết TTL | Cần tra cứu/đối soát trước retry muộn |
| T26 | `503 Retry-After: 10`, body non-replayable | Không retry dù đã chờ 10 giây |
| T27 | `429` có retry delay dài hơn deadline | Dừng attempt mới |
| T28 | Caller hủy trong khi đang backoff | Không mở stream hay gửi attempt tiếp |
| T29 | Gateway buffer đủ body trước timeout | Không suy server chưa xử lý |
| T30 | Upload part ID trùng, checksum khớp | Không ghi part hai lần nếu contract idempotent |
| T31 | Upload part ID trùng, checksum khác | Từ chối mismatch, không ghi đè âm thầm |
| T32 | Concurrent retry trên hai instance | Single owner/transaction, không nhân side effects |

### Kiểm tra nhiều lớp, không chỉ status code

Một test đáng tin cần assert:

```text
sameLogicalOperationAcrossAttempts()
sameRequestPayloadOrDocumentedEquivalent()
requestByteCountIsCompleteForEveryAttempt()
resourceVersionMatchesExpectedResult()
businessEffectsForOperation() <= 1
noCrossTenantReplay()
unknownOutcomeIsNotReportedAsCertainFailure()
noRetryWhenBodyCannotBeRecreated()
```

Đây là **giả mã mô tả hành vi**, không phải test framework có sẵn.

### Fault injection nên dùng

- Cắt kết nối sau khi client gửi một phần body.
- Cắt response sau khi server đã commit.
- Kill worker sau khi lưu file tạm nhưng trước finalize.
- Gửi hai retries đồng thời cùng operation key.
- Xóa/thay đổi file nguồn giữa hai attempts trong môi trường test.
- Đổi multipart boundary giữa attempts.
- Cho proxy trả `307` khi body là one-shot stream.
- Giả lập `401` challenge làm client cần phát lại body.
- Giả lập hết deadline hoặc cancel khi body đang truyền.
- Giả lập `429`/`503` cùng `Retry-After` vượt thời gian còn lại.

**Không tạo duplicate payment/order hoặc cắt response trên production thật.**

## 31. Các lỗi thiết kế phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`PUT` idempotent nên retry được dù stream đã hết.” | Phải gửi lại cùng trạng thái và body đầy đủ |
| “Chỉ cần giữ `HttpRequest` là giữ được mọi body.” | Publisher/source bên dưới có thể one-shot |
| “`InputStream` có `reset()` nên luôn retry được.” | Không phải stream nào cũng hỗ trợ và không phải luôn hợp lệ |
| “Supplier trả cùng stream là mở lại dữ liệu.” | Supplier phải tạo stream mới đọc từ đầu |
| “Mở cùng file path sẽ luôn có cùng byte.” | File có thể thay đổi hoặc bị xóa |
| “Đọc hết stream để log rồi gửi vẫn ổn.” | Stream đã bị tiêu thụ trước khi gửi |
| “Body có checksum nên `POST` tự chống lặp.” | Checksum chỉ kiểm tra dữ liệu, không nhận diện ý định |
| “Hai POST cùng JSON là cùng một giao dịch.” | Có thể là hai ý định độc lập |
| “Có `Idempotency-Key` thì server tự nhớ body.” | Server phải triển khai dedup/fingerprint; client vẫn cần replayable body |
| “Chunked transfer nghĩa có thể nối upload.” | Chunking chỉ là framing, không phải resume protocol |
| “Đã gửi 7 MiB thì server chắc chắn lưu đúng 7 MiB.” | Gateway, buffering và server commit có thể khác |
| “Gửi 3 MiB còn lại là retry hợp lệ.” | Cần upload session/offset protocol |
| “`100 Continue` xác nhận tài nguyên đã được tạo.” | Chỉ là interim response |
| “`307` redirect có thể theo với mọi one-shot stream.” | Redirect giữ method/body nên cần khả năng phát lại |
| “`401` rồi refresh token không cần gửi lại body.” | Nhiều flow auth cần truyền lại request |
| “Multipart boundary có thể đổi mà raw fingerprint vẫn khớp.” | Raw bytes có thể khác |
| “`Content-Encoding: gzip` luôn tạo cùng byte.” | Tùy compressor/metadata; phải xác minh |
| “`Content-Range` trên PUT là chuẩn upload resume chung.” | Cần protocol partial-upload được server hỗ trợ |
| “`503` chắc server chưa xử lý gì.” | Có thể đã commit, response bị mất |
| “Backoff/jitter sửa được body không replayable.” | Chúng chỉ quyết định thời điểm retry |
| “Hết deadline nghĩa server đã rollback.” | Deadline client không tự hủy side effects |
| “Buffer mọi upload vào RAM là cách tốt nhất.” | Có rủi ro OOM và bảo mật; cần quota/snapshot |
| “Response giống nhau chứng minh chỉ có một side effect.” | Cần kiểm tra business reference và downstream |
| “File path là định danh bất biến của nội dung.” | Muốn bất biến cần snapshot/version/hash contract |
| “Một file upload thành công nghĩa email/webhook chỉ gửi một lần.” | Downstream event cũng cần chống lặp |
| “Retry luôn xảy ra do code vòng lặp của mình.” | Client có thể replay vì auth/redirect hoặc gateway retry ngầm |

## 32. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao `PUT` idempotent theo HTTP nhưng một upload `PUT` từ `InputStream` đã bị tiêu thụ vẫn không nên retry?

**Câu 2.** `BodyPublishers.ofInputStream(() -> sameStream)` sai ở đâu?

**Câu 3.** Khi nào `BodyPublishers.ofFile(path)` có thể hỗ trợ retry? Chỉ path giống nhau đã đủ chưa?

**Câu 4.** Hai `POST /orders` có byte JSON giống hệt, tại sao server vẫn có thể tạo hai đơn hợp lệ?

**Câu 5.** Ngược lại, cùng `Idempotency-Key` nhưng body đổi số lượng sản phẩm cần xử lý thế nào?

**Câu 6.** Thế nào là *hot publisher* và vì sao subscriber thứ hai có thể không nhận lại dữ liệu đầu?

**Câu 7.** Một client đã ghi 7/10 MiB vào socket rồi mất kết nối. Có được gửi tiếp 3 MiB cuối qua một request mới không?

**Câu 8.** `Transfer-Encoding: chunked` khác resumable upload như thế nào?

**Câu 9.** Vì sao `100 Continue` không chứng minh server đã commit tài nguyên?

**Câu 10.** Một API trả `307 Temporary Redirect` cho `POST` có one-shot body. Điều kiện nào client phải kiểm tra?

**Câu 11.** Request dùng multipart/form-data và boundary thay đổi giữa attempts. Khi nào fingerprint vẫn có thể khớp?

**Câu 12.** Vì sao dữ liệu gzip tạo lại có thể khác byte dù JSON gốc không đổi?

**Câu 13.** Spool một nguồn stream ra đĩa giải quyết vấn đề gì? Nó không giải quyết được vấn đề gì?

**Câu 14.** `PUT` có `If-Match: "v7"` bị timeout, retry nhận `412`. Có thể suy kết luận nào?

**Câu 15.** Server có thể làm gì khi chỉ nhận một phần body upload mà vẫn giữ trạng thái phục hồi an toàn?

**Câu 16.** Một `POST /payments` nhận `503 Retry-After: 5`. Sau 5 giây, body đã có thể replay. Đã đủ an toàn để gửi lại chưa?

**Câu 17.** Một tệp bị sửa giữa attempts. Chọn hai cách giảm rủi ro và giải thích giới hạn của chỉ so mtime.

**Câu 18.** Vì sao không nên dùng `readAllBytes()` không giới hạn với upload lớn?

**Câu 19.** Nêu ít nhất sáu điều kiện phải qua trước một retry request có body.

**Câu 20.** Nêu sáu ca test quan trọng cho một API upload có retry/resume.

### Gợi ý trả lời

1. Method idempotent giả định request giống nhau; stream đã hết không tái cung cấp body, nên attempt thứ hai có thể khác/không hợp lệ.
2. Nó trả cùng object đã bị đọc hoặc đóng. Supplier cần tạo một stream **mới, đầy đủ** cho mỗi lần truyền.
3. Khi file còn và bất biến, có quyền đọc, body được phát lại đúng; cùng path chưa đủ vì nội dung có thể đổi.
4. Hai request có thể là hai **ý định nghiệp vụ** khác nhau; POST không mặc định chống trùng.
5. So fingerprint, từ chối mismatch theo hợp đồng; không âm thầm dùng kết quả cũ hoặc coi là retry hợp lệ.
6. Publisher phát theo dòng sự kiện đang chạy, thường không lưu lịch sử; subscriber mới có thể chỉ thấy dữ liệu tương lai.
7. Không tự động. Phải tra cứu offset/part đã commit và dùng upload protocol có session ID/offset/checksum.
8. Chunked là framing byte trên một kết nối HTTP/1.1; resume là hợp đồng ứng dụng về trạng thái đã nhận.
9. `100` là interim response cho quá trình gửi body, không phải final result.
10. Phải phát lại được body và bảo vệ credential/authorization khi theo Location, vì `307` giữ method.
11. Khi server so nội dung theo quy tắc **semantic fingerprint** đã công bố, không phải raw bytes.
12. Compressor/cách mã hóa/metadata có thể khiến encoded bytes khác; cần snapshot hoặc semantic fingerprint theo contract.
13. Spool tạo nguồn có thể mở lại; **không** tự làm POST idempotent hay xác minh server chưa commit.
14. Có thể attempt đầu thành công làm ETag đổi, hoặc actor khác cập nhật. Cần GET/đối soát thay vì suy chắc thành công/thất bại.
15. Lưu trạng thái upload session và checksum/offset, dùng finalize riêng, ngăn người đọc thấy file chưa hoàn tất, dọn file tạm.
16. Chưa. Cần bảo đảm idempotency server-side hoặc bằng chứng request trước chưa thực hiện; `Retry-After` chỉ là lịch.
17. Tạo immutable snapshot; dùng content hash/version hoặc khóa nguồn. mtime có thể không đổi hoặc bị cập nhật không đồng bộ/không đủ độ phân giải.
18. Nó có thể tiêu thụ toàn bộ RAM và gây OOM; cần quota, stream snapshot hoặc spool có giới hạn.
19. Lỗi transient, method/business safe, nguồn body replayable, cùng operation/key/payload, còn max attempts, còn deadline, retry budget, không cancel, tôn trọng Retry-After.
20. Ví dụ: mất kết nối giữa body, mất response sau commit, cùng part ID bị gửi lại, part ID với checksum khác, thay đổi file giữa retries, hai request đồng thời, hết TTL, gateway 307, auth challenge, cleanup sau crash.

## Ghi nhớ

- **One-shot source không thể tự quay về đầu.** Giữ một đối tượng `InputStream` hay `HttpRequest` không bảo đảm phát lại body.
- **Body replayability và business idempotency là hai điều kiện khác nhau.** Muốn retry an toàn cần **cả hai**, cộng giới hạn attempts/deadline.
- **`BodyPublishers.ofInputStream` cần supplier cung cấp stream mới; `ofFile` cần file bất biến; `ofByteArray` cần mảng byte ổn định.**
- **Gửi một phần body không cho biết server đã commit bao nhiêu.** Gateway có thể buffer, server có thể xử lý dần hoặc commit trước khi response được nhận.
- **HTTP chunked transfer không phải resumable upload.** Muốn resume phải có upload session/offset/part ID/checksum và API contract rõ.
- **`307`/`308`, auth challenge và retry ngầm cũng có thể cần phát lại request body**, ngay cả khi code ứng dụng không chủ động gọi `send()` lần hai.
- **`POST` với key chống trùng vẫn cần payload tương đương**; key không khôi phục dữ liệu đã mất.
- **Spool/snapshot giúp phát lại**, nhưng có chi phí bộ nhớ, storage, bảo mật và dọn dẹp.
- **Backoff, jitter và `Retry-After` chỉ định khi nào thử lại**, không giải quyết nguồn đã cạn hoặc giao dịch chưa rõ kết quả.
- **Khi không thể replay hoặc không chắc an toàn, dừng và đối soát**; không gửi body rỗng hay tạo operation mới để “sửa” timeout.

Khi một HTTP request có body cần được gửi lại, hãy kiểm tra theo chuỗi **nguồn dữ liệu → bản snapshot/representation → byte thực sự có thể phát lại → method và idempotency → trạng thái server chưa chắc chắn → deadline/budget → retry hoặc đối soát**. Chỉ khi các mắt xích này đều được bảo đảm, retry mới vừa đúng dữ liệu vừa đúng ngữ nghĩa nghiệp vụ.
