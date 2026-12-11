# Connect, read, write, call timeout và hủy Call

## 1. Tình huống thực tế và mục tiêu

Ứng dụng Đặt hàng dùng **OkHttp** để gọi API Tồn kho qua HTTPS. Trong một lần gọi, hệ thống có thể gặp các hiện tượng rất khác nhau:

- Kết nối TCP không thiết lập được vì mạng hoặc máy chủ đích không phản hồi.
- Đã kết nối nhưng server không gửi response kịp thời.
- Server đọc request body rất chậm, khiến client khó hoàn tất upload.
- Server gửi một lượng nhỏ dữ liệu đều đặn; mỗi lần đọc đều thành công nhưng **toàn bộ lời gọi kéo dài ngoài ngân sách nghiệp vụ**.
- Người dùng đóng màn hình hoặc yêu cầu tổng đã hết hạn, nên ứng dụng muốn **hủy request đang chạy**.

Đặt một giá trị `timeout = 5 giây` không thể giải quyết chính xác tất cả các trường hợp trên. OkHttp phân biệt **connect timeout**, **read timeout**, **write timeout**, **call timeout** và API **`Call.cancel()`**. Mỗi cơ chế tác động lên một phần khác nhau của vòng đời HTTP.

Trong chương **OkHttp** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, chúng ta học cách thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI, header, phương thức và response đến xác thực, timeout, retry, kết nối, quan sát và kiểm thử lỗi mạng. Bài này tập trung trực tiếp vào **cách cấu hình timeout và hủy `Call`**, đồng thời gắn chúng với tính đúng đắn nghiệp vụ.

Sau bài học, bạn có thể:

1. Phân biệt bốn timeout của OkHttp theo **phạm vi, thời điểm áp dụng và giới hạn**.
2. Tạo `OkHttpClient` dùng lại, đặt timeout phù hợp và thực thi `Call.execute()` hoặc `Call.enqueue()`.
3. Đọc **status/headers/body** và đóng `Response` đúng lifecycle kể cả khi gặp lỗi.
4. Hủy `Call` một cách có kiểm soát, phân biệt hủy chủ động với timeout hoặc lỗi mạng.
5. Xác định rủi ro retry/gửi trùng khi một request đã đến server nhưng response bị mất.
6. Thiết kế ma trận kiểm thử cho connect stall, read stall, write stall, call deadline và cancellation.

> **Lưu ý phiên bản:** Ví dụ Java sử dụng các API phổ biến của **OkHttp 4.x/5.x** như `OkHttpClient.Builder`, `Request`, `Call`, `Callback` và `Response`. Tên artifact, phụ thuộc Kotlin và một số API mở rộng có thể thay đổi theo phiên bản. Kiểm tra đúng tài liệu và cấu hình dependency mà dự án đang khóa trước khi build. Bài học không giả định một phiên bản OkHttp cụ thể được cài sẵn.

## 2. Đặt các timeout vào vòng đời lời gọi

```mermaid
flowchart LR
    A["Ứng dụng tạo Call"] --> B["DNS, proxy và lấy kết nối"]
    B --> C["TCP connect và TLS nếu cần"]
    C --> D["Gửi headers/body"]
    D --> E["Chờ response headers"]
    E --> F["Đọc response body"]
    F --> G["Đóng Response"]
    H["callTimeout: ngân sách toàn lời gọi"] -.-> B
    H -.-> F
    I["connectTimeout"] -.-> C
    J["writeTimeout"] -.-> D
    K["readTimeout"] -.-> E
    K -.-> F
```

Sơ đồ mô tả đường đi khái quát khi client cần mở kết nối mới. Với kết nối đã được tái sử dụng, nhiều bước có thể không diễn ra lại. Với proxy, TLS, HTTP/2 multiplexing hoặc redirect, cấu trúc thực tế có thể phức tạp hơn.

| Cơ chế | Đo/giới hạn điều gì? | Không phải là |
| --- | --- | --- |
| **`connectTimeout`** | Thời gian kết nối **TCP socket** cho một attempt kết nối | Deadline bao gồm mọi DNS, TLS, request và response |
| **`readTimeout`** | Khoảng chờ cho **mỗi thao tác đọc I/O** từ nguồn socket | Giới hạn tuyệt đối cho toàn bộ thời gian download |
| **`writeTimeout`** | Khoảng chờ cho **mỗi thao tác ghi I/O** ra sink/socket | Giới hạn tuyệt đối cho tổng thời gian upload |
| **`callTimeout`** | **Ngân sách thời gian cho toàn bộ `Call`**, từ thực thi đến khi xử lý response body hoàn tất theo lifecycle | Chỉ là một read timeout khác hoặc bảo đảm rollback ở server |
| **`Call.cancel()`** | Yêu cầu OkHttp **dừng/hủy I/O của Call** khi có thể | Bảo đảm server chưa xử lý request hoặc đã hoàn tác giao dịch |

Điểm mấu chốt: **connect/read/write timeout thường hạn chế sự chờ đợi của một thao tác**, còn **call timeout hạn chế tổng thời gian** của lời gọi, gồm cả các bước liên tiếp và những retry/redirect được OkHttp thực hiện trong phạm vi lời gọi đó.

## 3. `connectTimeout`: chờ TCP connect

Giả sử ứng dụng muốn gọi `https://inventory.example.com`. Nếu chưa có kết nối có thể tái sử dụng, transport phải kết nối tới một địa chỉ/port thích hợp. Khi đường mạng làm kết nối TCP không hoàn tất trong giới hạn, **connect timeout** có thể làm attempt đó thất bại.

```java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .build();
```

**Không nhầm `connectTimeout` với các bước khác:**

- **DNS lookup:** phân giải hostname có thể cần thời gian riêng. `connectTimeout` không phải một deadline bao trùm toàn bộ DNS và kết nối.
- **TLS handshake:** xảy ra sau khi socket TCP được kết nối; các giới hạn I/O và `callTimeout` có thể liên quan tùy phiên bản/transport. Không giả định tăng connect timeout là cách sửa TLS handshake chậm.
- **Connection reuse:** nếu pool đã có một kết nối phù hợp, request có thể **không cần TCP connect mới**, nên connect timeout không phải đồng hồ có hiệu lực trên mọi request.
- **Nhiều địa chỉ/proxy/route:** client có thể thử địa chỉ hoặc tuyến kết nối khác nhau; một attempt timeout không chứng minh toàn bộ `Call` đã vượt deadline.

Một kết nối bị từ chối ngay (*connection refused*) có thể thất bại nhanh hơn connect timeout. Timeout không có nghĩa phải đợi đủ thời lượng cấu hình mới trả lỗi.

### 3.1. Ví dụ chẩn đoán

Nếu client trả lỗi connect sau khoảng hai giây nhưng server không có access log, hãy kiểm tra DNS, firewall, port đích, forward proxy và tuyến mạng. Nếu gateway **đã gửi HTTP `504`**, đây là một **HTTP response** từ trung gian, không phải connect timeout do OkHttp ném.

## 4. `readTimeout`: chờ dữ liệu khi đọc

**Read timeout** hạn chế một hoạt động đọc chờ dữ liệu từ kết nối. Nó thường bộc lộ khi server không gửi response headers đúng lúc hoặc gửi headers rồi dừng giữa response body.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(3, TimeUnit.SECONDS)
        .build();
```

Một điểm dễ hiểu sai: **read timeout 3 giây không có nghĩa tải cả file phải kết thúc trong 3 giây**.

Ví dụ server gửi mỗi giây 1 KiB:

```text
Giây 1:  nhận 1 KiB
Giây 2:  nhận 1 KiB
Giây 3:  nhận 1 KiB
...
Giây 60: nhận 1 KiB
```

Nếu mỗi thao tác đọc nhận dữ liệu trong thời gian ngắn hơn read timeout, toàn bộ download vẫn có thể kéo dài một phút hoặc hơn. **`callTimeout`** mới là công cụ để giới hạn thời lượng toàn bộ lời gọi khi contract yêu cầu.

### 4.1. Điều cần nhớ khi streaming

- `ResponseBody` có thể được đọc sau khi `execute()` đã trả `Response` hoặc sau khi `onResponse()` nhận response.
- Một thao tác đọc body đang chờ dữ liệu có thể bị ảnh hưởng bởi `readTimeout`.
- Khi ứng dụng đã nhận status `200` nhưng đọc body bị timeout, **nội dung vẫn chưa hoàn chỉnh**. Không đánh dấu download hoặc xử lý nghiệp vụ thành công.
- Nếu không cần body, phải đóng `Response`/`ResponseBody` đúng cách để giải phóng tài nguyên.

## 5. `writeTimeout`: chờ ghi request body

**Write timeout** hạn chế thao tác ghi dữ liệu xuống transport. Nó quan trọng khi client gửi JSON rất lớn, upload file hoặc truyền stream đến server/proxy không đọc dữ liệu đủ nhanh.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .writeTimeout(4, TimeUnit.SECONDS)
        .build();
```

Ví dụ một `POST` có body lớn đi qua proxy đang bị nghẽn. Socket send buffer có thể đầy; một thao tác ghi phải đợi network/peer tiêu thụ dữ liệu. Nếu chờ quá thời gian cho phép, write timeout có thể làm request thất bại.

**Write timeout không phải tổng thời gian upload.** Một chuỗi nhiều thao tác ghi, mỗi thao tác hoàn tất trong giới hạn, có thể kéo dài lâu hơn giá trị write timeout. Với upload lớn, đặt `callTimeout` theo ngân sách tổng của operation và kiểm soát kích thước/tốc độ/khả năng hủy ở tầng ứng dụng.

### 5.1. Write timeout khó tạo bằng server ngủ bình thường

Một test server chỉ **ngủ trước khi gửi response** thường tạo **read timeout**, không nhất thiết tạo write timeout. Để kiểm tra write timeout có ý nghĩa, phải khiến peer/proxy **không tiêu thụ request body** hoặc tiêu thụ rất chậm, đồng thời client gửi đủ dữ liệu để việc ghi thực sự bị chặn. Test cần có giới hạn tài nguyên; không cố gửi body vô hạn.

Với HTTP/2, cơ chế flow control, multiplexing và cách OkHttp triển khai timeout có thể khác I/O socket blocking đơn giản; hãy kiểm thử trên HTTP protocol và phiên bản thực tế.

## 6. `callTimeout`: deadline toàn bộ một Call

`callTimeout` giới hạn **thời gian của cả lời gọi**: DNS, kết nối, TLS, gửi request, server xử lý, nhận và đọc body. Nó cũng bao trùm những **redirect/retry được thực hiện trong cùng `Call`** theo cơ chế của OkHttp.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(4, TimeUnit.SECONDS)
        .callTimeout(8, TimeUnit.SECONDS)
        .build();
```

Trong ví dụ này:

- Nếu TCP connect bị treo, connect timeout 2 giây có thể kích hoạt trước.
- Nếu đã kết nối nhưng một read operation đứng yên, read timeout 3 giây có thể kích hoạt.
- Nếu mỗi lần đọc đều có dữ liệu nhưng toàn bộ response kéo dài, call timeout 8 giây có thể kích hoạt.
- Khi có redirect hoặc retry nội bộ, chúng **không được mặc nhiên cấp thêm một ngân sách 8 giây mới** cho cùng một `Call`.

### 6.1. callTimeout không tương đương transaction timeout

Một lời gọi HTTP là một phần của nghiệp vụ lớn hơn. Đặt hàng có thể gọi tồn kho, giá, thanh toán và ghi dữ liệu. `callTimeout` chỉ bao trùm **một `Call`**, không tự giới hạn tổng thời gian của **toàn workflow** hay toàn bộ những `Call` mới mà ứng dụng tự tạo khi retry.

Ví dụ:

```text
Ngân sách nghiệp vụ:          10 giây
Kiểm tra tồn kho (Call A):     3 giây
Lấy giá (Call B):              2 giây
Tạo đơn hàng (Call C):         4 giây
Khoảng dự phòng:               1 giây
```

Các con số minh họa là **ngân sách cấp thiết kế**, chưa bao gồm tất cả độ trễ ngoài HTTP. Khi phân bổ timeout, cần tính thời gian ở queue, bộ lập lịch, logic nghiệp vụ và các attempt khác. Không đặt mỗi `Call` timeout 10 giây rồi kỳ vọng cả chuỗi vẫn kết thúc trong 10 giây.

### 6.2. Giá trị bằng 0

Trong API builder OkHttp, giá trị `0` cho các timeout thông dụng có nghĩa **không đặt giới hạn timeout tương ứng**. Không dùng số 0 như cách nói “timeout ngay lập tức”. Tắt giới hạn chỉ nên làm khi đã có cơ chế deadline/giới hạn khác đủ mạnh, chẳng hạn một luồng sự kiện sống lâu được quản lý lifecycle và hủy rõ ràng.

## 7. So sánh ba tình huống có cùng biểu hiện “chậm”

| Tình huống thực tế | Timer liên quan trực tiếp | Kết quả nên quan sát |
| --- | --- | --- |
| Không hoàn tất TCP connect đến IP đích | `connectTimeout` | Exception transport, thường không có HTTP status |
| Server không gửi byte nào khi client đang đọc | `readTimeout` | Lỗi read I/O; có thể đã nhận headers trước đó |
| Upload bị nghẽn vì peer không đọc | `writeTimeout` | Lỗi write I/O; server có thể đã nhận một phần body |
| Stream nhỏ giọt, tổng thời gian quá dài | `callTimeout` | Toàn bộ `Call` bị giới hạn dù mỗi lần đọc không timeout |
| Người dùng bấm “Hủy” | `Call.cancel()` | Call được yêu cầu hủy; không bảo đảm server dừng thao tác |
| Server trả `503 Service Unavailable` | **HTTP status**, không phải timeout | Có `Response`; đọc headers/error body, xét retry policy |
| Gateway trả `504 Gateway Timeout` | Timeout ở gateway/upstream | Client nhận **HTTP `504`**, không nhất thiết là exception timeout cục bộ |

Không xác định lỗi chỉ bằng **số giây trôi qua**. Log/metrics cần cho thấy lỗi có HTTP response hay không, hoạt động đang ở pha nào và ai đặt deadline.

## 8. Tạo một OkHttpClient tái sử dụng

OkHttpClient quản lý **connection pool**, **dispatcher**, TLS, proxy và các policy HTTP. Thay vì tạo một client trong mỗi request, hãy giữ một client **theo lifecycle của ứng dụng hoặc adapter**, với cấu hình ổn định.

Ví dụ Java:

```java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

public final class HttpTransport {
    private HttpTransport() {}

    public static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS)
            .writeTimeout(4, TimeUnit.SECONDS)
            .callTimeout(8, TimeUnit.SECONDS)
            .followRedirects(false)
            .build();
}
```

`followRedirects(false)` ở đây để **dễ thấy status và `Location`** khi kiểm thử; đó không phải yêu cầu phải tắt redirect trong mọi hệ thống. Khi bật redirect, cần kiểm tra chính sách truyền credential sang đích khác và tác động của redirect lên tổng thời gian.

Một số lưu ý kiến trúc:

- `OkHttpClient` có thể được chia sẻ giữa nhiều thread trong phạm vi sử dụng bình thường.
- `Request` là mô tả HTTP request; mỗi lần gọi `client.newCall(request)` tạo ra **một `Call` mới**.
- `Call` là thao tác **dùng một lần**: không gọi `execute()` hoặc `enqueue()` lần thứ hai trên cùng `Call`.
- Muốn chính sách timeout khác cho nhóm endpoint, có thể dùng `client.newBuilder().readTimeout(...).build()` để tạo client cấu hình khác mà tận dụng các thành phần chia sẻ phù hợp. Không mặc định mọi cấu hình sau khi sao chép đều hoàn toàn cách ly.
- Với Spring, nếu OkHttp được dùng qua một integration/adapter cụ thể, cấu hình timeout vẫn nên được đánh giá ở transport thực tế; **`RestClient`/`WebClient` không tự biến mọi HTTP stack thành OkHttp**.

## 9. Java thực hành: `execute()` đồng bộ, đọc status và đóng Response

Ví dụ dưới đây tạo request GET và đọc đủ status/headers/body. URI là **địa chỉ minh họa**, không phải endpoint bảo đảm tồn tại.

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;

public final class InventorySync {
    private final OkHttpClient client;

    public InventorySync(OkHttpClient client) {
        this.client = client;
    }

    public String getStock(String sku) throws IOException {
        // Ví dụ cố định để tập trung vào timeout và response.
        Request request = new Request.Builder()
                .url("https://inventory.example.com/v1/stocks/SKU-42")
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service")
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            int status = response.code();
            String requestId = response.header("X-Request-ID");

            if (status == 204) {
                return ""; // Contract ví dụ cho phép không có nội dung.
            }
            if (status != 200) {
                throw new IOException(
                        "Inventory API HTTP " + status
                        + ", requestId=" + requestId);
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Thiếu response body");
            }
            return body.string();
        }
    }
}
```

Trong ví dụ, `sku` là tham số phương thức nhưng URI đang cố định để học về transport; bản production phải **mã hóa `sku` như một path segment theo URI contract**, không nối chuỗi đầu vào tùy tiện. `body.string()` đọc **toàn bộ body vào bộ nhớ** và chỉ đọc một lần: phù hợp với JSON nhỏ, không phù hợp cho tệp lớn hoặc server không tin cậy nếu thiếu giới hạn kích thước.

**Điểm bắt buộc:** `try (Response response = ...)` bảo đảm response được đóng ngay cả khi status không phải `200` hoặc parser ném lỗi. Nếu không đóng response/body, kết nối hoặc buffer có thể bị giữ lại, dẫn đến pool cạn và hệ thống trễ hơn, khiến timeout xuất hiện dây chuyền.

### 9.1. Status lỗi không tự biến thành IOException

`OkHttpClient.newCall(request).execute()` có thể trả `Response` chứa `404`, `429`, `500` hoặc `503`. OkHttp không tự xem **mọi status HTTP lỗi** là exception I/O. Trong ví dụ, **chính ứng dụng** kiểm tra `response.code()` và ném `IOException` khi status không mong muốn.

Vì vậy phải phân biệt:

- **HTTP error:** Có `Response`, status và có thể có `Retry-After` hoặc error body.
- **Transport/I/O error:** Không tạo được response hoàn chỉnh hoặc lỗi xảy ra trong lúc đọc body; cần xem nguyên nhân, không gán status giả.
- **Business/contract error:** Response có thể là `200` nhưng JSON không đúng schema hoặc số lượng tồn kho không hợp lệ.

## 10. Java thực hành: `enqueue()` bất đồng bộ và Callback

`Call.enqueue(callback)` thực thi lời gọi bất đồng bộ; callback có hai nhánh:

- `onResponse(Call, Response)`: đã có HTTP response; **status 4xx/5xx vẫn vào nhánh này**.
- `onFailure(Call, IOException)`: lỗi I/O hoặc request bị hủy trước khi callback nhận response hoàn chỉnh.

Ví dụ chuyển kết quả từ callback sang `CompletableFuture<String>` để caller phối hợp:

```java
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;

public final class InventoryAsync {
    private final OkHttpClient client;

    public InventoryAsync(OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> getStock() {
        Request request = new Request.Builder()
                .url("https://inventory.example.com/v1/stocks/SKU-42")
                .header("Accept", "application/json")
                .get()
                .build();

        CompletableFuture<String> result = new CompletableFuture<>();
        Call call = client.newCall(request);

        call.enqueue(new Callback() {
            @Override
            public void onFailure(Call failedCall, IOException error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onResponse(Call completedCall, Response response) {
                try (Response safeResponse = response) {
                    int status = safeResponse.code();
                    if (status != 200) {
                        result.completeExceptionally(
                                new IOException("Inventory HTTP " + status));
                        return;
                    }
                    ResponseBody body = safeResponse.body();
                    if (body == null) {
                        result.completeExceptionally(
                                new IOException("Thiếu response body"));
                        return;
                    }
                    result.complete(body.string());
                } catch (IOException error) {
                    result.completeExceptionally(error);
                }
            }
        });

        // Hủy future không mặc nhiên hủy Call nếu thiếu liên kết này.
        result.whenComplete((value, error) -> {
            if (result.isCancelled()) {
                call.cancel();
            }
        });
        return result;
    }
}
```

Đây là **adapter minh họa**: `CompletableFuture` không tự đồng nhất với `Call`. Dòng `whenComplete` có chủ đích nối yêu cầu hủy future với `Call.cancel()`. Khi `result.cancel(true)` được gọi, callback hủy cố gắng dừng network operation; việc `onFailure` đến sau có thể không đổi trạng thái future vì future đã bị hủy.

Khi production cần chia sẻ response metadata, nên trả một **kiểu kết quả có status, headers, body hoặc lỗi có cấu trúc** thay vì chỉ `String`. Nếu `body.string()` ném IOException giữa chừng thì exception phải được chuyển cho caller; không nuốt lỗi rồi trả chuỗi chưa đủ.

**Không để callback làm công việc CPU nặng hoặc blocking kéo dài.** Với JSON lớn, hãy giới hạn body và chuyển việc parse CPU nặng sang executor được quản lý, vì dispatcher của OkHttp có giới hạn tài nguyên và callback cần kết thúc kịp thời. Không gọi `execute()` bên trong `onResponse` mà không kiểm soát việc chặn thread.

## 11. `Call.cancel()`: hủy chủ động là gì?

OkHttp cung cấp:

```java
Call call = client.newCall(request);

// Có thể được gọi từ thread khác khi người dùng không cần kết quả nữa.
call.cancel();

boolean canceled = call.isCanceled();
boolean executed = call.isExecuted();
```

**Ý nghĩa:**

- `cancel()` yêu cầu hủy `Call`. Nếu request đang chờ hoặc đang chạy, OkHttp cố gắng chấm dứt hoạt động, chẳng hạn làm hỏng/đóng luồng I/O tương ứng.
- `isCanceled()` phản ánh trạng thái hủy của Call, **không xác nhận server đã dừng xử lý**.
- `isExecuted()` cho biết Call đã được đánh dấu thực thi, **không có nghĩa xử lý thành công hay response body đã đọc xong**.
- Một `Call` không được sử dụng lại sau khi đã chạy hoặc hủy. Nếu contract cho phép thực hiện lần gọi mới, dùng `client.newCall(request)` để tạo `Call` mới; với request body đặc biệt, còn phải bảo đảm body có thể phát lại.

### 11.1. Hủy khi người dùng rời trang

Giả sử màn hình tìm kiếm sản phẩm gửi request A. Người dùng đổi từ khóa trước khi A hoàn tất và gửi request B. Kết quả của A không còn cần thiết; gọi `callA.cancel()` giúp giảm công việc và tránh A ghi đè dữ liệu mới khi callback về muộn.

Ứng dụng vẫn phải dùng **ID truy vấn/generation** hoặc kiểm tra lifecycle màn hình trước khi cập nhật UI, vì cancellation có thể cạnh tranh với callback đã hoàn tất. Không chỉ dựa vào `isCanceled()` để đảm bảo không bao giờ nhận callback.

### 11.2. Hủy khi deadline của service hết

Một HTTP request lớn có thể bị hủy vì **deadline tổng thể của nghiệp vụ** đã hết, dù read timeout chưa chạm ngưỡng. Khi đó:

1. Đánh dấu nguyên nhân trong application context (ví dụ `USER_CANCEL` hoặc `DEADLINE_EXCEEDED`).
2. Gọi `Call.cancel()` cho request không còn cần.
3. Chờ hoặc xử lý callback theo lifecycle phù hợp; bảo đảm response/body được đóng nếu đã nhận.
4. Không tự đánh dấu thao tác ghi đã rollback; nếu request có side effect, chuyển sang quy trình kiểm tra trạng thái/idempotency.

### 11.3. Canceled, timed out và failed không hoàn toàn giống nhau

OkHttp có thể báo `IOException` cho nhiều tình huống và quá trình timeout có thể dẫn đến hủy transport ở mức nội bộ. **Không chỉ dựa vào chuỗi của exception** như `"Canceled"` để phân loại nguyên nhân nghiệp vụ. Nếu ứng dụng tự gọi `cancel()`, hãy lưu lý do đó trong state do ứng dụng quản lý; đồng thời ghi rõ lớp lỗi I/O, trạng thái Call và số attempt.

## 12. Timeout và cancel có bảo đảm server chưa xử lý POST không?

**Không.** Đây là nguyên tắc quan trọng nhất khi tích hợp hệ thống có tác dụng phụ.

```mermaid
sequenceDiagram
    participant Client as OkHttp client
    participant Server as Payment API
    Client->>Server: POST /v1/payments
    Server->>Server: Ghi giao dịch thành công
    Note over Client,Server: Mạng đứt trước khi response tới client
    Client--xServer: callTimeout / cancel / lỗi I/O
    Note over Client: Không biết chắc giao dịch đã được ghi hay chưa
```

Nếu client gặp timeout sau khi server đã xử lý, tự tạo `Call` mới và gửi `POST` lần nữa có thể gây **hai khoản thanh toán**. Hủy không phải giao thức rollback và không cung cấp bảo đảm atomic transaction giữa client và server.

Thiết kế đáng tin cậy nên:

- Dùng **idempotency key** nếu API thanh toán **công bố và thực thi** cơ chế đó.
- Giữ **cùng key** khi retry **cùng thao tác logic**; thao tác mới phải có key phù hợp khác.
- Có API **tra cứu trạng thái**, webhook hoặc quy trình đối soát khi kết quả ban đầu chưa xác định.
- Chỉ retry theo chính sách dựa trên method, trạng thái gửi, contract, ngân sách tổng và số attempt.
- Phối hợp retry của OkHttp, proxy, gateway và service mesh; tránh retry nhiều tầng làm khuếch đại số request.

**Không đánh đồng `retryOnConnectionFailure(true)` với bảo đảm mọi request an toàn để phát lại.** Tùy lỗi, phiên bản và request body, OkHttp có cơ chế phục hồi tự động giới hạn; ứng dụng vẫn phải hiểu endpoint có tác dụng phụ hay không và kiểm soát các retry do chính mình tạo.

## 13. Thời gian chờ và retry: cộng dồn hay nằm trong một ngân sách?

Ví dụ đặt `callTimeout(8s)`, server chuyển hướng qua hai URL trước khi nhận dữ liệu. Nếu redirect được OkHttp thực hiện trong **cùng một `Call`**, những bước nối tiếp vẫn chịu **ngân sách tám giây chung** theo chính sách call timeout.

Ngược lại:

```java
// Mỗi lần newCall là một Call mới.
Call first = client.newCall(request);
Call second = client.newCall(request);
```

Nếu mã ứng dụng thực thi `first` rồi, sau thất bại, thực thi `second`, thì **mỗi Call có timeout riêng**. Không có gì trong `callTimeout` tự tạo deadline chung cho cả hai. Ví dụ ứng dụng thử ba lần, mỗi lần tối đa tám giây: tổng thời gian có thể vượt đáng kể tám giây, cộng cả backoff/queue.

**Cách thiết kế:** đặt deadline tại operation level, tính thời gian còn lại trước từng attempt và tránh bắt đầu attempt mới nếu ngân sách không đủ. Giá trị timeout của từng Call có thể được lựa chọn theo thời gian còn lại hoặc theo cấu hình endpoint. Cần kiểm thử cả trường hợp máy chủ trả chậm và gateway tự retry.

### 13.1. Retry-After là header của response, không phải timeout của OkHttp

Khi nhận `429 Too Many Requests` hoặc `503 Service Unavailable`, server **có thể** gửi `Retry-After` là số giây hoặc HTTP-date. Không được chỉ vì có header này mà lập tức retry `POST` có tác dụng phụ. Hãy tôn trọng hợp đồng idempotency, giới hạn số lần retry và deadline tổng.

## 14. Cấu hình timeout khác nhau cho từng API

Một dịch vụ có thể gọi API nội bộ nhanh và API báo cáo mất nhiều thời gian. Không nên đặt tất cả endpoint vào cùng một ngân sách nếu SLA khác nhau.

| Nhóm lời gọi | Cách cân nhắc cấu hình | Lưu ý |
| --- | --- | --- |
| GET tồn kho nhanh | Connect ngắn, read hợp lý, call deadline theo SLA | Có thể retry giới hạn khi an toàn |
| GET báo cáo lớn | Read timeout phù hợp khoảng chờ byte, call timeout đủ cho tổng tải | Cần stream và giới hạn dung lượng |
| POST giao dịch | Deadline rõ, idempotency/đối soát | Timeout không chứng minh server chưa commit |
| Upload file | Write timeout hợp lý, call timeout theo size/network | Upload có thể cần resumable protocol theo API |
| SSE/long-lived stream | Phân biệt giới hạn đọc/idle và lifecycle stream | Không tắt timeout bừa bãi; cần heartbeat/cancel/monitor |

Nếu cần các policy theo endpoint, tạo client phụ từ client chung:

```java
OkHttpClient reportClient = baseClient.newBuilder()
        .readTimeout(15, TimeUnit.SECONDS)
        .callTimeout(60, TimeUnit.SECONDS)
        .build();
```

`baseClient` là client có sẵn. `newBuilder()` giúp sao chép và chỉnh policy, có thể chia sẻ những thành phần transport như pool/dispatcher với client gốc. Đây không phải cách để **thay đổi một `Call` đã bắt đầu**. Các giá trị là minh họa, cần chọn dựa trên SLA, loại body, ràng buộc upstream và test tải.

Ngoài ra, OkHttp cung cấp `Call.timeout()` cho việc truy cập timeout của một Call. Nếu thay đổi timeout trên từng Call, phải làm điều đó **trước khi thực thi** và xác minh API/version cụ thể; sử dụng client phụ cho một nhóm endpoint thường dễ kiểm soát hơn khi vận hành.

## 15. ResponseBody và đóng tài nguyên khi timeout/cancel

`Response` là tài nguyên cần đóng. Điều này đặc biệt quan trọng khi:

- Chỉ đọc headers/status nhưng không cần body.
- Nhận error status và không parse error body.
- Đọc body lớn dạng stream, quyết định dừng giữa chừng.
- Hủy Call sau khi response headers đã về.
- Parser ném exception trước khi đọc hết dữ liệu.

Với `execute()`, dùng **try-with-resources**. Với `enqueue()`, đóng `Response` trong callback, bao gồm cả nhánh status lỗi.

**Không đọc `ResponseBody.string()` hai lần**: body là nguồn dữ liệu tiêu thụ một lần. Đối với file/stream, dùng `ResponseBody.byteStream()` hoặc sink phù hợp, áp giới hạn byte và đóng stream/response đúng cách. Đừng giữ một response mở qua nhiều request nghiệp vụ chỉ để “tận dụng kết nối”; làm vậy thường khiến connection pool thiếu connection để cấp tiếp.

### 15.1. Lỗi sau khi đã có headers

Với `enqueue()`, callback `onResponse` có thể được gọi sau khi headers đến, **trước khi callback đọc toàn bộ body**. Nếu read timeout hoặc call timeout xảy ra **khi đọc body bên trong `onResponse`**, lỗi có thể phát sinh tại `body.string()`/stream read. Không suy luận rằng `onFailure` luôn được gọi thêm cho cùng lỗi đó. Vì thế ví dụ bất đồng bộ đã **bắt IOException ngay trong `onResponse`** và hoàn tất future ngoại lệ.

Một response HTTP `200` với body bị cắt vẫn là **thất bại đối với nhiệm vụ cần body hoàn chỉnh**, dù status đã được ghi nhận.

## 16. Connection pooling, dispatcher và timeout chờ lượt

OkHttp tái sử dụng kết nối khi phù hợp và quản lý lịch chạy các lời gọi bất đồng bộ qua **Dispatcher**. Trong ứng dụng có nhiều request đồng thời, cần phân biệt:

- **Đang đợi được dispatcher chạy:** request bất đồng bộ có thể đang ở hàng đợi do số Call đang chạy đã đạt giới hạn.
- **Đang thiết lập kết nối:** có thể chịu connect timeout.
- **Đang gửi hoặc nhận byte:** chịu write/read timeout.
- **Đã vượt ngân sách toàn Call:** liên quan call timeout và vòng đời request.

```mermaid
flowchart TD
    A["Nhiều Call.enqueue()"] --> B["Dispatcher"]
    B --> C["Queued calls"]
    B --> D["Running calls"]
    D --> E["Connection pool / transport"]
    E --> F["Upstream API"]
```

Một số cấu hình Dispatcher phổ biến:

```java
OkHttpClient client = new OkHttpClient.Builder()
        .build();

client.dispatcher().setMaxRequests(64);
client.dispatcher().setMaxRequestsPerHost(8);
```

Hai giá trị trên **minh họa cấu hình**: chính sách thực tế phải dựa trên quota, đặc tính HTTP/2, tải và khả năng server. Giới hạn Dispatcher liên quan số lời gọi bất đồng bộ đang thực thi, **không phải rate limit requests/second**. Đối với `execute()` đồng bộ, Dispatcher không giới hạn đồng thời theo cách tương tự `enqueue()`; cần thêm cơ chế kiểm soát nếu ứng dụng tự tạo quá nhiều thread gọi đồng bộ.

**Đừng cho rằng việc đợi trong hàng đợi, DNS, connect, TLS và body luôn có timeout riêng hoàn toàn độc lập**. Hãy đo thời gian từ lúc enqueue đến callback, cấu hình tổng `callTimeout` phù hợp và kiểm thử trên phiên bản OkHttp/Dispatcher đang sử dụng.

## 17. Proxy, gateway, HTTP/2 và TLS có thể thay đổi điểm phát sinh lỗi

Đường đi thực tế có thể là:

```text
Order app / OkHttp
  -> HTTP forward proxy (CONNECT nếu cần)
  -> API gateway / load balancer
  -> service mesh
  -> Inventory service
```

Ở từng chặng, timeout riêng có thể được áp dụng:

- **Forward proxy** không kết nối được target: client có thể thấy lỗi proxy/CONNECT thay vì connect timeout tới service trực tiếp.
- **Gateway** có upstream timeout ngắn hơn call timeout: client có thể nhận **HTTP `504`** kèm body lỗi trước khi timer của client hết.
- **Load balancer** đóng connection rảnh: một request sau idle có thể gặp reset và cần chính sách phục hồi phù hợp.
- **Mesh** có thể tự retry: số attempt tới backend có thể cao hơn số `Call` ứng dụng tạo.
- **HTTP/2** chia sẻ một TCP connection cho nhiều stream, có flow control; read/write stall không luôn tương đương một socket độc lập cho mỗi request.
- **TLS handshake** và kiểm tra chứng chỉ là bước bảo mật: không bỏ xác thực hostname hoặc trust manager để “giải quyết timeout”.

Để chẩn đoán, cần kết hợp **exception cục bộ**, **HTTP status nếu có**, **trace qua các hop** và **thời gian ở từng pha**. Không tự coi `504` là `SocketTimeoutException` của OkHttp hay kết luận `401` là lỗi connect.

## 18. EventListener: quan sát các pha trong vòng đời Call

OkHttp cung cấp **`EventListener`** để quan sát các sự kiện của lời gọi, chẳng hạn bắt đầu/kết thúc Call, phân giải DNS, connect, TLS, request/response headers/body và lỗi.

```mermaid
flowchart LR
    A["callStart"] --> B["dnsStart / dnsEnd"]
    B --> C["connectStart / connectEnd"]
    C --> D["requestHeaders / requestBody"]
    D --> E["responseHeaders / responseBody"]
    E --> F["callEnd hoặc callFailed"]
```

Không phải mọi Call đều phát sinh mọi event. Nếu kết nối tái sử dụng, có thể không có DNS/connect mới; nếu lỗi xảy ra trước connect, sẽ không có event nhận response. Các event có thể được quan sát từ nhiều thread hoặc gắn với nhiều attempt do redirect/retry.

**Khuyến nghị vận hành:**

1. Đo độ trễ connect, request-body, response-body và thời gian toàn Call khi các callback tương ứng tồn tại.
2. Ghi status HTTP từ response ở tầng xử lý response, **không tự bịa status nếu chỉ có `IOException`**.
3. Gắn correlation/trace ID an toàn với request; tránh dùng URI có dữ liệu người dùng làm metric label.
4. Không log nguyên `Authorization`, `Cookie`, body thanh toán hoặc thông tin nhạy cảm.
5. Quan sát số request đang queued/running, số retry và số thao tác bị hủy; phân biệt **hủy do người dùng** với **hết deadline** trong state ứng dụng.

`EventListener` là công cụ quan sát, không phải nơi nên thêm retry hay thay đổi request body theo tác dụng phụ.

## 19. Kiểm thử có kiểm soát từng timeout

Để biết cấu hình thực sự có tác dụng, hãy dùng **HTTP test server** như MockWebServer (nếu phiên bản/dependency dự án hỗ trợ) hoặc một server thử nghiệm có khả năng **trì hoãn, throttle, giữ kết nối, đóng socket và đếm request**.

Không chỉ dùng một endpoint Internet thật: độ trễ Internet dao động, khó tạo tình huống write stall hoặc server xử lý thành công nhưng response bị mất. Kiểm thử cục bộ nên lặp lại được và có giới hạn thời gian an toàn.

| Kịch bản | Cách tạo điều kiện | Kỳ vọng |
| --- | --- | --- |
| **GET bình thường** | `200` + JSON nhỏ | `execute`/`enqueue` thành công; status, headers, body được đọc và đóng |
| **Connect bị từ chối** | Cổng localhost không có server lắng nghe | Thất bại nhanh; không khẳng định đây là timeout |
| **Connect treo** | Mạng/test harness trì hoãn TCP handshake | Connect timeout có thể kích hoạt; không có HTTP status |
| **DNS chậm** | DNS test double hoặc resolver có kiểm soát | Không coi `connectTimeout` là ngân sách toàn DNS; `callTimeout` giới hạn Call |
| **Read timeout trước headers** | Server nhận request rồi giữ im lặng | Lỗi read timeout trong giới hạn phù hợp |
| **Read timeout giữa body** | Server gửi headers + một phần body rồi dừng | Body đọc thất bại; không đánh dấu download thành công |
| **Slow drip** | Server gửi byte đều trước mỗi read timeout | Read timeout có thể không kích hoạt; `callTimeout` chặn tổng thời gian |
| **Write timeout** | Peer ngừng đọc body trong khi client upload dữ liệu đủ lớn | Write operation bị chặn và timeout theo cấu hình |
| **Call timeout qua nhiều pha** | DNS/connect/response đều chậm nhưng từng pha chưa vượt timeout riêng | Tổng Call vẫn bị giới hạn |
| **Redirect nhiều lần** | Test server trả redirect theo chuỗi | Một Call không tự có ngân sách mới sau mỗi redirect |
| **HTTP `429`/`503`** | Server trả status và `Retry-After` | Có response; không coi là IOException mặc định |
| **Gateway `504`** | Proxy trả `504` trước deadline client | Nhận HTTP status từ gateway, không nhận timeout cục bộ |
| **Cancel trước khi gửi** | Cancel Call trước `execute/enqueue` | Call bị hủy; không thực thi lại cùng Call |
| **Cancel trong khi đọc body** | Response chậm rồi gọi `cancel()` | Read bị ngắt/thất bại hoặc Call kết thúc theo implementation; response được đóng |
| **POST đã commit, mất response** | Server ghi giao dịch rồi đóng kết nối | Không tạo trùng; idempotency/tra cứu trạng thái được sử dụng |
| **Body không được đóng** | Bỏ quên `Response` ở nhánh lỗi test | Phát hiện rò rỉ/tắc kết nối; sửa bằng try-with-resources |
| **Nhiều Call đồng thời** | Hàng đợi Dispatcher đạt giới hạn | Quan sát queued/running, tổng latency và ngân sách request |

### 19.1. Cách thiết kế test không bị phụ thuộc may rủi

- Dùng **latch/barrier hoặc điều phối request có kiểm soát** để biết server đã nhận headers/body trước khi thử hủy.
- Khi test write timeout, bảo đảm request body đủ lớn và peer thực sự dừng đọc; ngủ vài giây trước response **không phải** test write timeout.
- Xác nhận **số request server thực nhận**, không chỉ số callback ở client, vì redirect/retry có thể tạo nhiều upstream attempt.
- Dùng khoảng dung sai đo thời gian hợp lý thay vì yêu cầu một timer chính xác tới từng mili giây.
- Tách kiểm thử **thao tác HTTP** khỏi kiểm thử **workflow nghiệp vụ**: một Call timeout 8 giây không bảo đảm ba Call nối tiếp kết thúc trong 8 giây.

## 20. Một chiến lược timeout mẫu theo SLA

Giả sử API tra cứu tồn kho nội bộ có mục tiêu trả kết quả trong khoảng 1–2 giây ở điều kiện bình thường. Nhóm phát triển có thể **bắt đầu thử nghiệm** với:

| Thành phần | Giá trị minh họa | Lý do |
| --- | --- | --- |
| Connect timeout | 500 ms | Tránh đợi quá lâu khi endpoint nội bộ không thể kết nối |
| Read timeout | 1.000 ms | Phát hiện chặng không gửi dữ liệu |
| Write timeout | 1.000 ms | GET body nhỏ, ít kỳ vọng bị nghẽn ghi |
| Call timeout | 2.000 ms | Ngân sách tổng cho một Call |
| Retry | 0–1 lần theo contract và ngân sách còn lại | Không biến lỗi nhỏ thành bão request |
| Concurrency | Giới hạn theo quota, đo p95/p99 và pool | Tránh gửi quá nhiều request đồng thời |

**Đây không phải giá trị chuẩn cho mọi dịch vụ.** Với API qua mạng xa, upload lớn, cold start, proxy doanh nghiệp hoặc server streaming, các giới hạn trên có thể không phù hợp. Giá trị đúng phải dựa trên SLA/SLI, phân bố độ trễ, timeout ở gateway, tần suất retry và rủi ro nghiệp vụ.

Trước khi tăng timeout vì nhiều lỗi, cần hỏi **lỗi đang xảy ra ở bước nào**. Nếu read timeout lặp lại do backend xử lý quá chậm, tăng thời gian chờ có thể làm số request đang in-flight tăng và đẩy áp lực sang upstream. Nếu nhiều timeout xảy ra do DNS hoặc pool/dispatcher, tăng `readTimeout` gần như không giúp.

## 21. Checklist triển khai production

Trước khi phát hành adapter dùng OkHttp, kiểm tra:

1. **Phạm vi client:** `OkHttpClient` được tái sử dụng theo lifecycle ứng dụng; không tạo client/pool mới mỗi request.
2. **Timeout đúng vai trò:** connect cho kết nối TCP, read/write cho từng hoạt động I/O, call cho tổng lời gọi; giá trị 0 có chủ đích.
3. **Ngân sách operation:** nhiều Call/attempt có tổng deadline và phương án kết thúc rõ ràng, không cộng dồn vô hạn.
4. **Một Call một lần chạy:** không tái thực thi `Call`; tạo `newCall` khi contract cho phép attempt mới.
5. **Đọc đầy đủ response:** status, headers và body; `429`/`503` là HTTP response, không mặc nhiên là IOException.
6. **Đóng tài nguyên:** mọi nhánh đồng bộ dùng try-with-resources; callback `onResponse` luôn đóng response và xử lý lỗi đọc body.
7. **Hủy an toàn:** caller có reference tới Call; hủy future và hủy Call được nối rõ; cancellation không được coi là rollback ở server.
8. **Chính sách retry:** biết OkHttp/proxy/mesh có retry không; thao tác ghi có idempotency và cơ chế đối soát.
9. **Bảo mật:** TLS được xác thực đúng, token không tràn sang redirect khác host, log không lộ credential/body nhạy cảm.
10. **Quan sát và test:** đo DNS/connect/read/write/call latency theo khả năng, phân loại IOException/status, test stream, timeout, cancellation và số request backend nhận.

## 22. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| “`connectTimeout` 2 giây nghĩa là cả lời gọi tối đa 2 giây.” | Chỉ giới hạn một giai đoạn kết nối TCP; không phải deadline toàn Call. |
| “`readTimeout` 3 giây nghĩa là tải tệp phải xong trong 3 giây.” | Timeout liên quan mỗi thao tác đọc; server gửi dữ liệu nhỏ giọt có thể kéo dài. |
| “`writeTimeout` 4 giây nghĩa là mọi upload phải xong trong 4 giây.” | Timeout liên quan thao tác ghi, không đảm bảo thời lượng tổng. |
| “`callTimeout` 8 giây áp dụng cho mọi retry do ứng dụng tự tạo.” | Mỗi `newCall` là một Call mới; cần deadline operation riêng. |
| “Timeout đặt bằng 0 nghĩa là timeout tức thì.” | Trong các API timeout này, 0 thường có nghĩa là không giới hạn theo cơ chế tương ứng. |
| “HTTP `504` tức OkHttp bị call timeout.” | `504` là HTTP status do gateway/upstream trả; timeout client thường là lỗi I/O. |
| “`Call.cancel()` đồng nghĩa server đã ngừng hoặc rollback POST.” | Cancel chỉ là yêu cầu hủy phía client, không bảo đảm trạng thái nghiệp vụ server. |
| “Gọi `cancel()` xong có thể chạy lại cùng Call.” | Một `Call` chỉ thực thi một lần; attempt mới cần `newCall` và kiểm tra retry an toàn. |
| “Nhận `onResponse` tức body đã tải và parse xong.” | Callback có thể nhận headers trước khi đọc body; đọc body vẫn có thể timeout. |
| “`onFailure` luôn chạy nếu parse body lỗi trong `onResponse`.” | Lỗi đọc body trong callback phải được xử lý ngay tại đó. |
| “`execute()` tự ném IOException cho status `404` hoặc `500`.” | HTTP response có status lỗi vẫn có thể được trả bình thường; ứng dụng tự phân loại. |
| “Không đóng Response chỉ làm tăng dùng bộ nhớ.” | Còn có thể giữ connection/buffer và làm cạn pool, gây timeout dây chuyền. |
| “Tăng mọi timeout giúp hệ thống đáng tin cậy.” | Cần xác định pha lỗi, SLA, concurrency, retry và deadline tổng; tăng bừa bãi có thể làm tình hình tệ hơn. |

## 23. Tổng kết

OkHttp phân biệt rõ **`connectTimeout`**, **`readTimeout`**, **`writeTimeout`** và **`callTimeout`**: giới hạn thời gian kết nối TCP, chờ từng lần đọc, chờ từng lần ghi và ngân sách cho toàn bộ `Call`. **`Call.cancel()`** phục vụ hủy chủ động khi caller không còn cần kết quả hoặc deadline nghiệp vụ kết thúc, nhưng **không thể bảo đảm server đã dừng hoặc hoàn tác side effect**.

Trong ứng dụng tích hợp tin cậy, hãy dùng `OkHttpClient` tái sử dụng; xử lý cả `execute()` và `enqueue()` đúng lifecycle; kiểm tra **status, headers, body**; đóng `Response`; quản lý timeout theo SLA và phối hợp retry/idempotency. Những lỗi mạng khó thấy như server không đọc upload, response nhỏ giọt, gateway trả `504` hoặc POST đã commit nhưng mất response cần được kiểm thử có kiểm soát. Chỉ khi phân biệt được **lỗi ở pha nào** và **request có thể đã đến server chưa**, bạn mới có thể chọn cách xử lý đúng thay vì đơn thuần tăng timeout.
