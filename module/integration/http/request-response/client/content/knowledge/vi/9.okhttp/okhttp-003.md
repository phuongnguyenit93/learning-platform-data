# RequestBody, ResponseBody và đóng body đúng thời điểm

Với **OkHttp**, gửi một request thành công chỉ là nửa đầu của một lời gọi HTTP. Phần còn lại là xử lý đúng vòng đời dữ liệu đi ra (`RequestBody`) và dữ liệu đi vào (`ResponseBody`). Một `ResponseBody` chưa được tiêu thụ hoặc đóng có thể tiếp tục giữ tài nguyên kết nối; một `RequestBody` được tạo từ luồng chỉ đọc một lần có thể khiến retry gửi lại dữ liệu sai hoặc thất bại. Lỗi quản lý body thường chỉ xuất hiện khi tải tăng, khi response lớn, khi hủy tác vụ hoặc khi mạng bất thường.

Bài thuộc chương **OkHttp** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Chủ đề kết nối thiết kế URI, header, phương thức và phản hồi với xác thực, timeout, retry, quản lý kết nối và kiểm thử. Người học cần phân biệt **body do ứng dụng gửi**, **body do mạng trả về** và **trách nhiệm đóng tài nguyên tại từng điểm**.

## 1. Tình huống xuyên suốt: giữ một sản phẩm trong kho

Ứng dụng bán hàng gọi API giữ hàng:

~~~http
POST /api/reservations HTTP/1.1
Host: inventory.example
Authorization: Bearer <access-token>
Content-Type: application/json; charset=utf-8
Idempotency-Key: order-682-reservation-1

{"orderId":"682","sku":"SKU-42","quantity":1}
~~~

Dịch vụ kho có thể trả 201 cùng JSON, 409 khi đơn đã được xử lý, 503 khi quá tải hoặc cắt kết nối trước khi gửi hết response. Ở mỗi trường hợp, **request body và response body có vòng đời khác nhau**:

- Ứng dụng tạo `RequestBody` để OkHttp truyền JSON sang server.
- OkHttp nhận status và headers rồi cung cấp `ResponseBody` để ứng dụng đọc dữ liệu server trả.
- Ứng dụng phải xử lý status và giải phóng `ResponseBody` dù HTTP là 2xx, 4xx hay 5xx.
- Nếu request có tác dụng phụ bị timeout, việc đóng response hoặc hủy call **không chứng minh** server chưa giữ hàng. Chính sách retry phải xét idempotency.

Tên miền `inventory.example` chỉ dùng cho ví dụ; mã không gửi được tới một API thật nếu chưa thay bằng endpoint hoạt động.

## 2. Bốn đối tượng và quyền sở hữu tài nguyên

| Thành phần | Chức năng | Ai quản lý vòng đời? |
| --- | --- | --- |
| `OkHttpClient` | Chứa dispatcher, connection pool, cấu hình TLS, timeout, interceptor, cache nếu có | Tạo và tái sử dụng theo vòng đời ứng dụng |
| `Request` / `RequestBody` | Mô tả URI, method, header và dữ liệu **gửi đi** | Ứng dụng xây dựng; OkHttp gọi `RequestBody.writeTo(...)` khi thực thi call |
| `Call` | Một lần thực thi request bằng `execute()` hoặc `enqueue()`, có thể `cancel()` | Mỗi lần gửi cần một `Call` mới; không thực thi lại cùng `Call` |
| `Response` / `ResponseBody` | Status/header và luồng dữ liệu **nhận về** | Code nhận response phải đọc/đóng body đúng cách |

`Request` là mô tả bất biến sau khi build; `Call` chỉ thực thi một lần. Nếu muốn thử lại, tạo một call mới, hoặc dùng cơ chế retry của OkHttp theo chính sách của nó. Trường hợp body chỉ đọc được một lần cần được đánh dấu đúng để tránh truyền lại dữ liệu đã tiêu thụ.

**Quy tắc cốt lõi:** một response network được nhận qua `Call.execute()` hoặc `Callback.onResponse()` có tài nguyên cần được đóng. `Response.close()` sẽ đóng `ResponseBody` tương ứng. Việc chỉ đọc `response.code()` hoặc `response.headers()` **không giải phóng body**.

~~~mermaid
flowchart TD
    A["Ứng dụng xây Request + RequestBody"] --> B["client.newCall(request)"]
    B --> C{"Cách thực thi?"}
    C -->|execute đồng bộ| D["Caller nhận Response"]
    C -->|enqueue bất đồng bộ| E["Callback.onResponse nhận Response"]
    D --> F["Đọc status, headers, body nếu cần"]
    E --> F
    F --> G["Đóng Response/ResponseBody trong finally hoặc try"]
    G --> H["OkHttp có thể reuse connection hoặc đóng theo trạng thái"]
    C -->|Lỗi trước khi có response| I["IOException / onFailure"]
    I --> J["Không có Response trong nhánh này để đóng"]
~~~

Sơ đồ trình bày quyền sở hữu, không bảo đảm một socket luôn được tái sử dụng: server, proxy, HTTP/1.1 hay HTTP/2 và trạng thái đường truyền quyết định việc đó.

## 3. RequestBody mô tả dữ liệu được gửi như thế nào?

`RequestBody` đại diện cho nội dung HTTP request, đặc biệt với POST/PUT/PATCH. Các khái niệm chính:

| Phương thức / thuộc tính | Ý nghĩa |
| --- | --- |
| `contentType()` | Media type của dữ liệu, ví dụ `application/json; charset=utf-8` |
| `contentLength()` | Số byte sẽ ghi nếu biết; `-1` nghĩa là chưa biết trước độ dài |
| `writeTo(BufferedSink)` | Ghi bytes vào sink do OkHttp cung cấp khi thực hiện request |
| `isOneShot()` | Thông báo body chỉ gửi được tối đa một lần, ví dụ stream không thể tua lại |
| `isDuplex()` | Trường hợp đặc biệt có thể gửi body và nhận response đan xen; đòi hỏi HTTP/2 và server hỗ trợ |

**Không nhầm tạo request body với việc đã gửi bytes.** Xây `RequestBody` và `Request` chưa kích hoạt I/O mạng. Bytes thực sự được ghi khi call chạy và request body được transport sử dụng.

### 3.1. Gửi JSON từ một chuỗi

Ví dụ Java sử dụng API phổ biến trên OkHttp 4.x và OkHttp 5.x JVM; khi áp dụng cần cố định phiên bản dependency và đối chiếu overload theo phiên bản đang dùng.

~~~java
import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;
import java.time.Duration;

public final class ReservationClient {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .connectTimeout(Duration.ofSeconds(2))
            .readTimeout(Duration.ofSeconds(4))
            .writeTimeout(Duration.ofSeconds(4))
            .callTimeout(Duration.ofSeconds(8))
            .build();

    public String reserve(String token, String idempotencyKey)
            throws IOException {
        String json = "{\"orderId\":\"682\",\"sku\":\"SKU-42\",\"quantity\":1}";
        MediaType jsonType = MediaType.get(
                "application/json; charset=utf-8");
        RequestBody requestBody = RequestBody.create(json, jsonType);

        Request request = new Request.Builder()
                .url("https://inventory.example/api/reservations")
                .header("Authorization", "Bearer " + token)
                .header("Idempotency-Key", idempotencyKey)
                .post(requestBody)
                .build();

        // Phạm vi try đóng Response kể cả khi parse hay kiểm tra status lỗi.
        try (Response response = client.newCall(request).execute()) {
            ResponseBody body = response.body();
            String payload = body == null ? "" : body.string();
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Inventory HTTP " + response.code());
            }
            return payload;
        }
    }
}
~~~

Trong ứng dụng thật, tạo `OkHttpClient` **một lần và chia sẻ** thay vì tạo client mỗi lần gọi. Mã ví dụ chủ đích tập trung vào quản lý body: cần truyền dữ liệu nghiệp vụ đã validate, parse JSON sang DTO, xử lý từng status và áp dụng idempotency đúng contract. Không ghi Bearer token hoặc body nhạy cảm vào log. `response.body().string()` đọc toàn bộ response vào memory, nên chỉ dùng khi API giới hạn kích thước JSON hợp lý.

Chú ý `Content-Type` cho request thường được suy ra từ `RequestBody.contentType()`; `Accept: application/json` là thông tin khác, mô tả kiểu response mong đợi và có thể được thêm rõ ràng vào request.

### 3.2. Request body từ bytes, file và multipart

| Nguồn dữ liệu | Cách tạo body | Rủi ro / lưu ý |
| --- | --- | --- |
| Chuỗi UTF-8 | `RequestBody.create(json, mediaType)` | Dữ liệu đã nằm trong RAM; dễ gửi lại nếu content bất biến |
| Byte array | `RequestBody.create(bytes, mediaType)` | Giới hạn độ lớn để tránh giữ nhiều RAM |
| File trên đĩa | `RequestBody.create(file, mediaType)` | Có thể đọc theo luồng; phải bảo đảm file còn tồn tại và nội dung ổn định khi call gửi |
| Form text | `FormBody.Builder` | Tạo `application/x-www-form-urlencoded`, URL-encode tên/giá trị phù hợp |
| Form chứa file | `MultipartBody.Builder` | Đặt part headers/media type phù hợp, kiểm soát file lớn |
| Nguồn stream tự tạo | Subclass `RequestBody` và override `writeTo` | Xác định ownership của stream, `contentLength`, `isOneShot` và logic khi lỗi |

Ví dụ multipart tải file:

~~~java
import java.io.File;
import okhttp3.MediaType;
import okhttp3.MultipartBody;
import okhttp3.RequestBody;

File attachment = new File("report.pdf");
RequestBody fileBody = RequestBody.create(
        attachment, MediaType.get("application/pdf"));

RequestBody multipart = new MultipartBody.Builder()
        .setType(MultipartBody.FORM)
        .addFormDataPart("orderId", "682")
        .addFormDataPart("attachment", attachment.getName(), fileBody)
        .build();
~~~

`attachment` trong ví dụ phải trỏ đến file thật do ứng dụng kiểm soát. Tránh để người dùng tự do quyết định đường dẫn tệp máy chủ; luôn xác thực quyền truy cập và giới hạn kích thước. Với dữ liệu file nhạy cảm, xác định chính sách mã hóa và retention ở cả client lẫn server.

## 4. RequestBody có thể gửi lại được không?

Đây là khác biệt quan trọng giữa **body có thể tái phát (repeatable)** và **body chỉ dùng một lần (one-shot)**.

Giả sử ứng dụng đọc từ một socket bên thứ ba rồi gửi dữ liệu đó tới kho. Sau khi các bytes đã được tiêu thụ, không thể đọc lại từ đầu chỉ bằng cách gọi `writeTo` lần hai. Một custom `RequestBody` như vậy nên override `isOneShot()` trả `true` để OkHttp nhận biết không thể truyền lại an toàn ở tầng transport.

~~~java
// Minh họa ý tưởng custom body dùng một nguồn chỉ đọc một lần.
// source là InputStream do phần gọi cung cấp.
RequestBody oneShotBody = new RequestBody() {
    private boolean used;

    @Override
    public MediaType contentType() {
        return MediaType.get("application/octet-stream");
    }

    @Override
    public long contentLength() {
        return -1L; // Không biết trước số byte.
    }

    @Override
    public boolean isOneShot() {
        return true;
    }

    @Override
    public void writeTo(okio.BufferedSink sink) throws IOException {
        if (used) {
            throw new IOException("Body source already consumed");
        }
        used = true;
        byte[] buffer = new byte[8192];
        int n;
        while ((n = source.read(buffer)) != -1) {
            sink.write(buffer, 0, n);
        }
    }
};
~~~

Đoạn trên là **mã minh họa ý tưởng**, không phải class độc lập: `source` cần được khai báo và sở hữu trong cấu trúc bao ngoài; một body có thể bị gọi bởi nhiều thread nếu ứng dụng dùng sai cách, nên custom body thực tế phải thiết kế rõ trạng thái/đồng bộ và đóng nguồn kể cả khi `writeTo` không bắt đầu. Thường nên ưu tiên factory từ chuỗi, bytes hoặc file hơn là tự viết streaming body.

**`isOneShot() == true` không giải quyết idempotency nghiệp vụ.** Nó giúp client tránh phát lại body khi nguồn đã tiêu thụ, nhưng server vẫn có thể đã xử lý một phần hoặc toàn bộ request trước khi kết nối đứt. Với POST tạo đơn hoặc chuyển tiền, dùng `Idempotency-Key` theo contract server hoặc tra cứu trạng thái trước khi tạo lại.

`isDuplex()` phục vụ giao tiếp hai chiều xen kẽ request/response, thường chỉ hữu ích cho giao thức thiết kế riêng như một số trường hợp gRPC. Nó đòi hỏi HTTP/2; không bật cho upload JSON thông thường.

## 5. ResponseBody là luồng một lần, gắn với tài nguyên mạng

Khác với `RequestBody` mô tả dữ liệu **sẽ gửi**, `ResponseBody` biểu diễn bytes **đang được nhận hoặc còn phải đọc**. Với một response từ mạng, body có thể được hỗ trợ bởi socket đang hoạt động; với response cache, nó có thể giữ tài nguyên file. Vì thế:

1. `ResponseBody` phải được đóng khi không dùng nữa.
2. `ResponseBody` về bản chất là nguồn **one-shot**: không thể đọc lại từ đầu lần hai.
3. Phần lớn API của body **không tự nạp toàn bộ response** ngay khi nhận headers; `source()`/`byteStream()` cho phép streaming.
4. `string()` hoặc `bytes()` sẽ **tiêu thụ toàn bộ body** và giải phóng body sau khi đọc; chúng cũng có thể chiếm rất nhiều bộ nhớ.

### 5.1. Các cách đọc và trách nhiệm đóng

| Cách sử dụng | Có đọc toàn bộ vào RAM? | Quy tắc đóng |
| --- | --- | --- |
| `response.body().string()` | Có, tạo chuỗi | Tiêu thụ/đóng body; vẫn dùng `try (Response ...)` để phòng trường hợp lỗi trước khi đọc |
| `response.body().bytes()` | Có, tạo mảng byte | Tương tự, tránh response lớn |
| `response.body().byteStream()` | Không bắt buộc; đọc từng phần | Đóng stream hoặc đóng `Response` trong `finally`/try-with-resources |
| `response.body().source()` | Không bắt buộc; Okio `BufferedSource` | Đóng source hoặc response khi hoàn tất |
| `response.body().charStream()` | Reader ký tự | Đóng reader hoặc response khi hoàn tất |
| Chỉ dùng `response.code()` | Không đọc body | **Vẫn phải đóng response** |
| Chuyển body sang luồng xử lý khác | Phụ thuộc consumer | Chuyển ownership rõ ràng; đóng **sau khi consumer thực sự hoàn tất** |

Đóng `Response` tương đương đóng body của response đó. Không cần gọi liên tiếp `response.body().close()`, `source.close()` rồi `response.close()` chỉ để “chắc hơn”; một cơ chế ownership rõ ràng dễ kiểm chứng hơn.

> **Quy tắc mặc định cho network response: `try (Response response = call.execute()) { ... }`.** Với callback, đóng trong `onResponse` hoặc bàn giao ownership có kiểm soát cho nơi tiêu thụ body.

### 5.2. Không thể đọc cùng một body hai lần

~~~java
try (Response response = client.newCall(request).execute()) {
    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }
    String first = body.string();
    // Sai: body.string() một lần nữa không đọc lại cùng dữ liệu.
    // String second = body.string();
    System.out.println(first);
}
~~~

Nếu cần vừa log, vừa parse JSON, hãy đọc **một lần** thành chuỗi trong giới hạn dung lượng rồi dùng chuỗi đó cho các bước tiếp theo. Nếu response lớn, dùng stream/JSON parser streaming; chỉ log thông tin có kiểm soát như status, route mẫu, số bytes, một phần body đã ẩn dữ liệu nhạy cảm.

**Không dùng `Content-Length` làm đảm bảo tuyệt đối về kích thước body.** Header có thể thiếu, không phản ánh kích thước đã giải nén hoặc body thực tế bị ngắt giữa chừng. Với input không tin cậy, giới hạn số bytes ứng dụng chấp nhận trong lúc đọc.

## 6. Đóng Response đúng lúc với lời gọi đồng bộ execute()

`Call.execute()` chặn thread gọi cho đến khi nhận được response headers hoặc gặp lỗi. **Có Response không có nghĩa toàn bộ response body đã được đọc**. Thời gian đọc body có thể kéo dài đáng kể nếu server gửi chậm hoặc payload rất lớn.

Đây là mẫu quản lý tài nguyên an toàn:

~~~java
public String fetchStock(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            // Dù bỏ qua error body, try vẫn đóng Response.
            throw new IOException("Inventory HTTP " + response.code());
        }

        ResponseBody body = response.body();
        if (body == null) {
            throw new IOException("Response body is absent");
        }
        return body.string();
    }
}
~~~

Nếu body chứa dữ liệu sai JSON, parser ném exception hoặc code xử lý status ném lỗi, `try-with-resources` vẫn đóng `Response`. Với Java, đây là cách đơn giản nhất để tránh bỏ quên `close()` trên đường lỗi.

**Đóng body lúc nào?** Khi phần code **sở hữu response** đã đọc xong hoặc quyết định không sử dụng thêm nội dung. Đừng đóng ngay sau khi lấy `InputStream` nếu phần code khác còn cần stream. Đừng chờ tới khi GC chạy: GC không phải một cơ chế quản lý vòng đời kết nối đáng tin cậy.

### Anti-pattern: chỉ lấy status mà không đóng response

~~~java
// SAI: body/connection có thể bị giữ lại.
Response response = client.newCall(request).execute();
if (response.code() == 200) {
    return true;
}
return false;
~~~

Sửa thành:

~~~java
try (Response response = client.newCall(request).execute()) {
    return response.code() == 200;
}
~~~

Việc đóng một body chưa được đọc hết có thể khiến OkHttp phải **loại bỏ kết nối** thay vì tái sử dụng, tùy giao thức và trạng thái đường truyền. Điều này vẫn tốt hơn rò rỉ body. Với body lỗi nhỏ và an toàn, có thể tiêu thụ đầy đủ trước khi đóng nếu thực sự cần; không cố đọc vô hạn chỉ để tái sử dụng socket.

## 7. Đóng Response trong Callback.onResponse() của enqueue()

`Call.enqueue(callback)` thực thi request bất đồng bộ theo dispatcher của OkHttp. Callback có hai nhánh cần xử lý riêng:

- `onResponse(Call, Response)`: đã nhận HTTP response. **Caller của callback sở hữu Response** và phải đóng nó sau khi xử lý. HTTP 404/429/503 vẫn có thể đi vào nhánh này, vì chúng là response HTTP hợp lệ.
- `onFailure(Call, IOException)`: lời gọi không cung cấp response hoàn chỉnh theo hợp đồng callback, có thể do timeout, DNS, TLS, socket reset hoặc cancel. Không có `Response` được trao cho handler này để đóng.

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public void fetchStockAsync(OkHttpClient client, Request request) {
    client.newCall(request).enqueue(new Callback() {
        @Override
        public void onFailure(Call call, IOException error) {
            // Báo lỗi vận chuyển/cancellation tới tầng ứng dụng.
            reportFailure(error);
        }

        @Override
        public void onResponse(Call call, Response response) {
            // onResponse phải xử lý quyền đóng dù status là 404/503.
            try (Response ignored = response) {
                ResponseBody body = response.body();
                if (body == null) {
                    reportFailure(new IOException("Missing response body"));
                    return;
                }

                String payload = body.string(); // Chỉ dùng cho body nhỏ.
                if (!response.isSuccessful()) {
                    reportHttpError(response.code());
                    return;
                }
                reportSuccess(payload);
            } catch (IOException error) {
                reportFailure(error);
            }
        }
    });
}
~~~

Ví dụ giả định `reportFailure`, `reportHttpError`, `reportSuccess` là các hàm của ứng dụng; cần triển khai chúng sao cho không làm hỏng callback, đồng thời giấu dữ liệu nhạy cảm. Đọc `body.string()` trong callback tiện cho JSON nhỏ; khi body lớn hoặc parse tốn CPU, nên bàn giao sang bounded worker executor/consumer thích hợp.

### Khi chuyển body sang thread khác, ai đóng?

Đừng làm như sau:

~~~java
// SAI: response bị đóng trước khi worker sử dụng body.
try (Response response = obtainResponse()) {
    executor.execute(() -> parseStream(response.body().byteStream()));
}
~~~

Sau khi rời `try`, response đã đóng; worker có thể thấy stream bị đóng hoặc đọc lỗi. Với xử lý bất đồng bộ, cần **chuyển quyền sở hữu** sang worker, sau đó worker đóng response trong `finally` hoặc `try` của chính worker. Nếu không giao được tác vụ vì executor từ chối, phía bàn giao phải đóng response ngay để tránh leak.

~~~java
// Minh họa chuyển quyền sở hữu response từ callback sang worker.
try {
    executor.execute(() -> {
        try (Response owned = response) {
            parseAndStore(owned.body().byteStream());
        } catch (IOException error) {
            reportFailure(error);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    response.close(); // Worker chưa nhận quyền sở hữu.
    reportFailure(new IOException("Worker queue full", rejected));
}
~~~

Đây là **đoạn minh họa**, giả định `response` có body, `executor`, `parseAndStore` và `reportFailure` đã tồn tại. Trong code thật, xử lý body nullable và ngoại lệ unchecked phù hợp; worker phải đảm bảo đóng `response` kể cả khi parser gặp lỗi. Không chia sẻ một `ResponseBody` cho nhiều consumer đọc song song khi không có cơ chế đồng bộ/tee rõ ràng.

## 8. Streaming response lớn: đọc từng phần và đóng ở cùng scope

Khi tải báo cáo 500 MB, `body.bytes()` hoặc `body.string()` có thể làm bộ nhớ tăng đột biến. Dùng `byteStream()` hoặc `source()` để tiêu thụ theo luồng, có giới hạn kích thước và thời gian.

Ví dụ Java tải dữ liệu về một file tạm, chỉ công bố file đích khi quá trình hoàn tất:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public void downloadReport(
        OkHttpClient client, Request request, Path destination)
        throws IOException {
    Path parent = destination.toAbsolutePath().getParent();
    Path temporary = Files.createTempFile(
            parent, "download-", ".part");
    long maxBytes = 100L * 1024L * 1024L; // Ví dụ: giới hạn 100 MiB.

    try {
        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Report HTTP " + response.code());
            }
            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Missing response body");
            }

            try (InputStream input = body.byteStream();
                 OutputStream output = Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[8192];
                long received = 0L;
                int n;
                while ((n = input.read(buffer)) != -1) {
                    received += n;
                    if (received > maxBytes) {
                        throw new IOException("Response exceeds size limit");
                    }
                    output.write(buffer, 0, n);
                }
            }
        }

        Files.move(temporary, destination,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        Files.deleteIfExists(temporary); // Xóa file dang dở khi lỗi.
    }
}
~~~

Ví dụ có giả định `destination` là đường dẫn đích hợp lệ do ứng dụng kiểm soát, thư mục cha tồn tại và code được phép ghi file. `Files.move` ở đây không cam kết tính atomic trên mọi filesystem; nếu cần tính atomic, dùng chính sách và `ATOMIC_MOVE` khi môi trường hỗ trợ. Thêm giới hạn download phù hợp với yêu cầu thực, kiểm tra checksum/media type, và cân nhắc dung lượng đĩa, quota, quyền truy cập.

**Đóng trước khi đọc hết có sao không?** Có thể làm kết nối không được reuse, nhưng là hành động đúng khi người dùng hủy, body vượt giới hạn, parser lỗi hoặc không cần thêm dữ liệu. Cố đọc hết một response không tin cậy chỉ để tái sử dụng kết nối có thể gây tấn công cạn tài nguyên.

### Đọc chuỗi, charset và dữ liệu nén

`ResponseBody.string()` giải mã bytes theo charset xác định từ body/content type hoặc quy tắc mặc định phù hợp của thư viện; không nên tự suy rằng mọi response đều là JSON UTF-8 chỉ vì server thông thường trả như vậy. OkHttp có thể tự xử lý gzip trong điều kiện cấu hình thích hợp; kích thước thực tế sau giải nén có thể lớn hơn rất nhiều so với bytes nén. Đặt giới hạn **kích thước dữ liệu thực đọc**, kể cả khi header `Content-Length` nhỏ.

Khi cần xem trước một đoạn nhỏ để chẩn đoán, ưu tiên cơ chế peek có giới hạn dung lượng (chẳng hạn `Response.peekBody(maxByteCount)`) và luôn ẩn token, thông tin cá nhân, nội dung nhạy cảm. Peek cũng có chi phí đọc/buffer và không thay thế việc đóng response gốc.

## 9. Các lỗi vòng đời hay gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đọc status rồi return | Body không được đóng, connection pool mất khả năng reuse | Dùng `try (Response ...)` hoặc `finally` |
| Đọc `string()` hai lần | Lần hai không còn stream ban đầu | Đọc một lần, lưu kết quả nếu nhỏ |
| Trả `ResponseBody` ra khỏi `try` đã đóng | Caller nhận stream không thể đọc | Trả DTO/bytes đã xử lý hoặc chuyển ownership có kiểm soát |
| Chuyển stream sang worker nhưng đóng ở callback | Worker đọc lỗi do response đã đóng | Đóng tại worker sau khi hoàn tất |
| Callback không đóng body ở 4xx/5xx | Leak xuất hiện mạnh khi upstream lỗi nhiều | Đóng ở mọi nhánh của `onResponse` |
| Dùng `bytes()` cho file nhiều GB | Cạn heap, ứng dụng bị OOM | Stream với buffer và giới hạn bytes |
| Tạo `OkHttpClient` mới mỗi lần gọi | Lãng phí pool/dispatcher/socket | Tái sử dụng client theo chính sách ứng dụng |
| Tự viết `RequestBody` từ stream một lần nhưng cho phép replay | Retry có thể gửi rỗng hoặc dữ liệu sai | `isOneShot()` đúng, xử lý ownership nguồn |
| Log toàn bộ body JSON nhạy cảm | Lộ token/thông tin khách hàng, tốn RAM | Log route/status/size, redact hoặc giới hạn mẫu |
| Hủy call rồi mặc định retry POST | Có thể tạo tác dụng phụ trùng | Dùng idempotency/đối soát trước khi gửi lại |

Người đọc có thể ghi nhớ một phép kiểm đơn giản: **nếu một hàm đã nhận `Response`, ở đâu có đảm bảo rằng `close()` được gọi dù có exception, return sớm, hủy hoặc lỗi parse?**

## 10. Lỗi HTTP, lỗi I/O và timeout ảnh hưởng tới body

`Response.isSuccessful()` biểu thị status 2xx; nó không thay việc xác minh JSON và các điều kiện nghiệp vụ. Trong OkHttp:

| Tình huống | Code nhận gì? | Hành động với body |
| --- | --- | --- |
| 200/201 và JSON hợp lệ | `Response` từ `execute`/`onResponse` | Đọc/parse và đóng |
| 204 No Content | `Response` nhưng không có nội dung hữu ích | Không cố parse JSON; đóng |
| 400/401/409/429/503 | `Response` có status lỗi | Đọc error body khi cần và trong giới hạn, luôn đóng |
| DNS/TLS/connect thất bại | `IOException` hoặc `onFailure`, chưa có `Response` | Không có response body để đóng; quản lý request-side resource |
| Server reset giữa lúc đọc body | `IOException` khi đang đọc stream | `finally`/try đóng response và file tạm |
| Tác vụ bị cancel | `Call.cancel()`, callback có thể báo lỗi | Đóng response nếu đang sở hữu; xem kết quả server là chưa chắc chắn |
| Parse JSON ném exception | Có thể đã nhận 200 | Vẫn đóng response, báo `InvalidResponse` |

### Các loại timeout liên quan

| Timeout | Đặt trên OkHttpClient | Phần thường bảo vệ |
| --- | --- | --- |
| `connectTimeout` | Builder | Thời gian mở kết nối TCP |
| `readTimeout` | Builder | Thời gian chờ dữ liệu trong một lần đọc mạng |
| `writeTimeout` | Builder | Thời gian chờ một lần ghi mạng |
| `callTimeout` | Builder hoặc call trong API hỗ trợ | Hạn thời gian cho **toàn bộ call** từ đầu đến cuối, kể cả redirect/retry của OkHttp |

Trong OkHttp, `Call.execute()` trả response sau khi có headers; nếu app giữ `ResponseBody.byteStream()` lâu, thời gian đọc body vẫn thuộc vòng đời call và các cơ chế timeout có thể tác động. Lưu ý `callTimeout` của một call không bao trùm **nhiều call riêng** do ứng dụng tự tạo để retry, cũng không bao trùm công việc nghiệp vụ sau khi body đã xử lý; cần deadline end-to-end ở gateway.

**Hủy call không hủy giao dịch ở server một cách chắc chắn.** Nếu server đã commit POST nhưng response không đến, ứng dụng vẫn không biết liệu reservation đã tạo. Khi phải retry, contract phải hỗ trợ idempotency key hoặc thao tác tra cứu/đối soát kết quả.

## 11. Retry, chuyển hướng và request body có tác dụng phụ

OkHttp có một số cơ chế tự phục hồi kết nối, đi theo redirect và xử lý authentication challenge tùy cấu hình, loại request và body. Không giả định các trường hợp này giống một chính sách retry nghiệp vụ.

Với body:

- **Repeatable body** (bytes, chuỗi bất biến, file giữ nguyên) có thể tái phát bytes khi transport cho phép, nhưng **không bảo đảm nghiệp vụ an toàn** nếu server đã tạo trạng thái.
- **One-shot body** không thể tự phát lại chính xác sau khi đã tiêu thụ, cần đánh dấu `isOneShot()` hoặc thiết kế lại nguồn; nếu retry thì phải tạo nguồn/body mới theo policy.
- **Duplex body** có semantics đặc biệt và không dùng lại như body thường.
- Với `Idempotency-Key`, dùng cùng key cho cùng thao tác xuyên suốt các attempts chỉ khi API đích có cam kết idempotency và thời hạn lưu key rõ ràng.

~~~text
POST /reservations -> request body được gửi hết
   |
   +-- Server commit reservation
   |
   +-- TCP reset trước response
   |
   v
Client không biết kết quả
   |
   +-- Có idempotency theo contract? -> Gửi lại cùng key trong giới hạn
   |
   +-- Không? -> Tra cứu trạng thái / đối soát trước khi tạo mới
~~~

Trong hệ thống production, giới hạn max attempts, exponential backoff có trần, jitter, `Retry-After` hợp lệ, circuit breaker/bulkhead khi cần và deadline nghiệp vụ. Retry có thể khuếch đại tải tại upstream khi connection pool và dispatcher đã bão hòa.

## 12. Quan sát và kiểm thử vòng đời body

Nên đo cả **pha gửi body** và **pha đọc body**, chứ không chỉ thời điểm nhận headers. Một request nhận headers nhanh nhưng đọc body 20 giây vẫn là vấn đề vận hành.

| Tín hiệu | Câu hỏi giúp trả lời |
| --- | --- |
| Lượng request in-flight / dispatcher queued calls | Có gửi quá nhiều lời gọi đồng thời không? |
| Request body bytes, upload duration | Upload bị chậm hoặc phải ghi lại nhiều lần? |
| Response body bytes, download duration | Đọc body lớn hay server gửi chậm? |
| Timeout theo pha | Chậm connect, đọc hay ghi? |
| Connection reuse/new connection, pool size | Có nhiều body bị đóng sớm hoặc bị leak? |
| Status/nhóm lỗi, retry attempt | Lỗi 5xx có khiến leak tăng vọt không? |
| Parse/validation errors | HTTP 2xx nhưng dữ liệu không đáp ứng contract? |

OkHttp cung cấp `EventListener` để quan sát những mốc của lời gọi, bao gồm thời gian thực thi và các pha gửi/nhận phù hợp với phiên bản đang dùng. Không ghi credential hoặc raw body vào trace/log; dùng service name, method, route mẫu, status, duration và correlation ID đã kiểm soát.

### Ma trận kiểm thử

| Ca thử | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| 200 JSON | Mock server trả JSON hợp lệ | Body đọc đúng một lần; response đóng |
| 204 | Trả status không có body | Không parse như JSON, response đóng |
| 400/503 có body | Server trả error JSON | Error body được xử lý trong giới hạn và đóng |
| Trả sớm sau khi đọc status | Bỏ qua error body | `try-with-resources` vẫn đóng response |
| Body dài nhưng chậm | Delay giữa các chunk | Read/call timeout hoạt động, không leak |
| Ngắt giữa response | Server đóng socket sau một phần body | Có IOException; stream/file tạm và response được đóng |
| Body cực lớn | Trả payload vượt maxBytes | Hủy đọc an toàn, xóa file tạm, không giữ payload trong heap |
| Callback onResponse ném lỗi | Giả lập parser exception | Response vẫn đóng trên mọi nhánh |
| Worker queue đầy | Executor từ chối callback handoff | Response được đóng ở callback khi bàn giao thất bại |
| 100 lời gọi đồng thời | Upstream delay và giới hạn tải | Không tăng vô hạn connection/dispatcher pending |
| Upload one-shot gặp reset | Cắt socket khi đang gửi | Body không bị phát lại sai; báo trạng thái chưa xác định |
| POST commit rồi mất response | Server commit rồi ngắt kết nối | Không tạo reservation trùng khi app quyết định retry |
| Call bị cancel | Hủy giữa download | Không giữ response/file/socket; phân loại cancellation |

### Thực hành với MockWebServer

OkHttp cung cấp **MockWebServer** để chạy HTTP server cục bộ và kiểm soát response, độ trễ, headers, body cũng như quan sát request gửi lên. Package và API thay đổi theo phiên bản: ví dụ OkHttp 4.x thường dùng `okhttp3.mockwebserver.MockWebServer`, còn OkHttp 5.x có module `mockwebserver3`. Khi lập test, chọn đúng artifact và import của dependency đang sử dụng.

Một bài kiểm thử tối thiểu:

1. Tạo mock server và enqueue response 200 kèm JSON ngắn.
2. Tạo `OkHttpClient` dùng chung, request trỏ tới URL mock.
3. Chạy `execute` trong `try (Response response = ...)`; xác minh status và body.
4. Chạy nhánh 503, 204 và exception khi parser lỗi; bảo đảm response vẫn đóng.
5. Thêm response chậm, socket reset, body lớn; đo số call, timeout và cleanup.
6. Đối với POST, kiểm tra request body thực gửi và idempotency key, sau đó mô phỏng server commit nhưng không trả response.

**Lưu ý:** unit test chỉ kiểm tra rằng code có gọi `close()` chưa đủ để chứng minh không leak. Nên có integration test qua HTTP transport thật, nhiều request đồng thời và metric pool/dispatcher khi thử nghiệm tải.

## 13. Bài thực hành tổng hợp: ReservationGateway an toàn tài nguyên

Xây dựng một `ReservationGateway` gồm hai phương thức:

- `reserve(orderId, sku, quantity)`: POST JSON bằng `RequestBody` có thể đọc lại, kèm `Idempotency-Key` từ hợp đồng nghiệp vụ.
- `downloadReservationReport(reportId, destination)`: GET response lớn, đọc bằng stream vào file tạm và giới hạn kích thước.

**Yêu cầu:**

1. Tái sử dụng `OkHttpClient` theo vòng đời ứng dụng, tạo `Call` mới cho từng lần thực thi.
2. Đặt `Content-Type` phù hợp body, bảo vệ token và correlation ID trong headers, kiểm tra host đích.
3. Xử lý `Response` bằng `try-with-resources` khi đồng bộ, và bằng ownership rõ ràng khi callback/handoff bất đồng bộ.
4. Phân loại HTTP 200/201/204, 400/401/409/429/503 và lỗi I/O; không coi mọi phản hồi khác 2xx là lỗi kết nối.
5. Khi đọc response lớn, không dùng `string()`/`bytes()`; giới hạn số byte, xóa file tải dở khi lỗi/hủy.
6. Với body phát sinh từ stream một lần, đánh dấu `isOneShot()` và kiểm thử tình huống transport cần phát lại.
7. Thiết kế timeout và deadline end-to-end; không retry POST khi không xác định được kết quả mà thiếu idempotency/đối soát.
8. Kiểm tra với MockWebServer và nhiều request đồng thời để phát hiện leak, nghẽn dispatcher hoặc pool.

| Thử nghiệm | Status/error | Số bytes thực nhận | Body đã đóng? | Kết quả nghiệp vụ | Ghi chú |
| --- | --- | ---: | --- | --- | --- |
| POST thành công | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* | *(điền)* |
| POST mất response | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* | *(điền)* |
| Download hoàn tất | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* | *(điền)* |
| Download bị cắt | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* | *(điền)* |
| Worker từ chối nhận response | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* | *(điền)* |

**Tiêu chí hoàn thành:** người học chứng minh được body luôn có một chủ sở hữu rõ ràng, đọc response đúng một lần, không quên `close()` ở các nhánh success/error/cancellation, không tạo đột biến bộ nhớ với payload lớn, và không gửi lại thao tác có tác dụng phụ khi kết quả chưa xác định.

### Câu hỏi tự kiểm tra

1. `RequestBody` và `ResponseBody` khác nhau ở quyền sở hữu dữ liệu và khả năng đọc lại ra sao?
2. Vì sao `response.code()` không tự giải phóng tài nguyên kết nối?
3. Khi `ResponseBody.string()` đã đọc toàn body, có thể gọi `string()` lần nữa để log không?
4. Vì sao đặt `Response` trong `try-with-resources` an toàn hơn chỉ gọi `close()` cuối hàm?
5. Trong `enqueue()`, nhánh `onResponse` nhận 503 có phải đóng body không?
6. Nếu chuyển `byteStream()` cho worker, response nên đóng ở callback hay worker?
7. `isOneShot()` bảo vệ điều gì, và vì sao nó không thay thế idempotency?
8. Tại sao `Content-Length` không phải giới hạn tin cậy cho dữ liệu giải nén?
9. Khi hủy một call sau khi POST request body đã gửi hết, có thể biết server chưa commit không?
10. Vì sao cần kiểm thử số connection/dispatcher pending bên cạnh assert status code?

## 14. Tài liệu tham khảo

- [OkHttp — trang dự án và hướng dẫn cơ bản](https://okhttp.org/): các đối tượng `OkHttpClient`, `Request`, `Call` và `Response`, hành vi đọc/đóng body.
- [OkHttp ResponseBody API và quy tắc đóng body](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.14.9/okhttp3/ResponseBody.html): trách nhiệm đóng, one-shot và lưu ý bộ nhớ (tài liệu 3.x, nguyên tắc cơ bản vẫn hữu ích).
- [OkHttp RequestBody API](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.14.9/okhttp3/RequestBody.html): `contentLength`, `writeTo`, `isOneShot` và `isDuplex` (kiểm tra version khi áp dụng).
- [OkHttp — mã nguồn và release](https://github.com/square/okhttp): đối chiếu API, MockWebServer và thay đổi giữa OkHttp 4.x/5.x.

Để tránh sai khác overload hoặc package, khóa phiên bản OkHttp của dự án và dùng đúng documentation tương ứng. Đặc biệt khi chuyển OkHttp 4 sang 5, xác minh cấu hình dependency JVM/Android, constructor và import của MockWebServer, cũng như Java/Kotlin interop.
