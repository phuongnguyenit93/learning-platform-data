# Authenticator, token hết hạn và tránh lặp xác thực vô hạn

> **Chương:** OkHttp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Ngôn ngữ thực hành:** Java, với API quen thuộc của **OkHttp 4.x**. OkHttp 5 có những khác biệt về artifact, package và một số API tùy phiên bản; cần kiểm tra tài liệu của phiên bản đã khóa trước khi đưa ví dụ vào dự án.

## 1. Vấn đề: HTTP 401 có thể trở thành vòng lặp bất tận

Ứng dụng đồng bộ đơn hàng gửi request có `Authorization: Bearer old-token` tới dịch vụ đối tác. Token đã hết hạn; server trả `401 Unauthorized`. OkHttp có thể hỏi `Authenticator` để tạo **request tiếp theo**. Nếu Authenticator cứ gắn lại token cũ, hoặc gọi endpoint refresh token nhưng endpoint ấy lại sử dụng cùng Authenticator, ứng dụng có thể phát nhiều request vô ích, làm tăng tải, gây khóa tài khoản hoặc nghẽn connection pool.

```mermaid
sequenceDiagram
    participant S as Dịch vụ nghiệp vụ
    participant O as OkHttpClient
    participant A as Authenticator
    participant P as API đối tác
    S->>O: GET /orders/42 + Bearer token-A
    O->>P: GET /orders/42
    P-->>O: 401 + WWW-Authenticate: Bearer
    O->>A: authenticate(route, response)
    A->>A: Kiểm tra challenge, số lần 401,<br/>token hiện tại và khả năng refresh
    alt Refresh hợp lệ, lấy token-B khác token-A
        A-->>O: Request mới + Bearer token-B
        O->>P: GET /orders/42 + token-B
        P-->>O: 200 OK
        O-->>S: Response thành công
    else Không thể hoặc không được refresh
        A-->>O: null
        O-->>S: Response 401 cuối cùng
    end
```

**Ba điểm phải nhớ:**

1. `Authenticator` không phải cơ chế cấp quyền; nó là **callback phản ứng trước authentication challenge** do server/proxy trả về.
2. `authenticate(...)` phải có **điều kiện dừng**. Trả `null` nghĩa là không đề xuất thêm request xác thực; response 401/407 sẽ được chuyển cho caller theo cơ chế của OkHttp.
3. Refresh thành công chỉ có ích nếu token mới **khác token bị từ chối**, có đúng audience/scope, và request phát lại **an toàn** theo hợp đồng nghiệp vụ.

Sau bài học này, bạn sẽ biết cách phối hợp interceptor và Authenticator, nhận diện 401/407, làm mới token có giới hạn, tránh refresh trùng khi nhiều request đồng thời, xử lý lỗi mạng và viết kiểm thử với MockWebServer.

## 2. Authenticator trong OkHttp làm gì và không làm gì?

Trong OkHttp, interface `okhttp3.Authenticator` có một phương thức chính:

```java
import java.io.IOException;
import okhttp3.Authenticator;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.Route;

public final class NoRetryAuthenticator implements Authenticator {
    @Override
    public Request authenticate(Route route, Response response)
            throws IOException {
        // Không tạo request follow-up.
        return null;
    }
}
```

Về mặt khái niệm:

- Server trả **401** với challenge tương ứng → OkHttp gọi `authenticator(...)` đã gắn vào client.
- **Forward proxy** yêu cầu xác thực **407** → OkHttp dùng `proxyAuthenticator(...)`.
- Callback có thể **trả một `Request` mới** để OkHttp thử tiếp, hoặc **`null`** để dừng.
- OkHttp có giới hạn follow-up nội bộ, nhưng **không được dựa vào giới hạn đó thay chính sách nghiệp vụ**; một client tin cậy đặt giới hạn chặt hơn cho refresh/authentication.

| Vai trò | API OkHttp | Khi áp dụng | Credential tương ứng |
| --- | --- | --- | --- |
| Xác thực với **origin API** | `OkHttpClient.Builder.authenticator(...)` | Server phản hồi 401 | Thường ở header `Authorization` |
| Xác thực với **forward proxy** | `OkHttpClient.Builder.proxyAuthenticator(...)` | Proxy phản hồi 407; có thể cả preemptive CONNECT challenge | `Proxy-Authorization` |
| Gắn credential chủ động | `Interceptor` hoặc xây `Request` | Trước lời gọi đầu tiên | `Authorization` theo đúng endpoint |
| Quản lý token OAuth | Token provider / identity service của ứng dụng | Khi token hết hạn/sắp hết hạn hoặc 401 theo contract | Access token/refresh token, thường **không** do OkHttp tạo |

**Không nhầm `okhttp3.Authenticator` với `java.net.Authenticator` của JDK.** Chúng là hai API khác nhau. Đối với OAuth Bearer, OkHttp Authenticator không tự biết endpoint cấp token, thời hạn token, scope hay quy tắc xử lý `invalid_grant`; tất cả phải được mô hình hóa trong token provider.

### 2.1. 401, 403 và 407 khác nhau

| Status | Nguồn thường gặp | Nội dung cần kiểm tra | Phản ứng thông thường |
| --- | --- | --- | --- |
| `401 Unauthorized` | Resource server/API gateway | `WWW-Authenticate`, token hết hạn, audience, chữ ký | Có thể refresh có điều kiện và phát lại **một lần** |
| `403 Forbidden` | Resource server/API gateway | Quyền, scope, tenant, policy | **Không** tự refresh/retry như 401 nếu contract không nói khác |
| `407 Proxy Authentication Required` | Forward proxy | `Proxy-Authenticate`, proxy credential, CONNECT | Dùng **proxyAuthenticator**; không đưa API bearer token vào proxy |

HTTP Basic thường có dạng `Authorization: Basic ...`, còn API OAuth Bearer thường dùng `Authorization: Bearer ...`. Basic dùng Base64 **không phải mã hóa bảo mật**; cả hai cần HTTPS/đường truyền tin cậy và quản lý secret. OkHttp `Credentials.basic(...)` hỗ trợ tạo giá trị Basic; **không dùng nó để tạo Bearer token**.

## 3. Luồng xác thực chuẩn: interceptor cấp token ban đầu, Authenticator xử lý 401

Trong nhiều API, người gọi đã có access token. Đợi server trả 401 mới gắn token có thể gây thêm một round trip và gây lỗi khi endpoint yêu cầu xác thực ngay. Thiết kế thường hợp lý:

1. Một **application interceptor** gắn access token đang còn hiệu lực lên **request đầu tiên**, chỉ cho đúng host được phép.
2. Server kiểm tra token; nếu hợp lệ, trả 2xx, **Authenticator không chạy**.
3. Nếu server trả 401 theo điều kiện có thể refresh, **Authenticator** kiểm tra token bị từ chối và ngân sách retry.
4. Token provider lấy token mới hoặc phát hiện luồng khác đã refresh; Authenticator tạo **request follow-up với header Authorization được thay**.
5. Nếu token vẫn bị từ chối hoặc refresh thất bại, dừng và trả 401 cho caller để phân loại.

```mermaid
flowchart TD
    A["Interceptor: lấy access token<br/>gắn vào request tới host tin cậy"] --> B["Gửi request"]
    B --> C{"HTTP response?"}
    C -- "2xx/3xx/khác 401" --> D["Trả status và body<br/>cho caller"]
    C -- "401" --> E{"Đúng host và đúng<br/>loại challenge?"}
    E -- "Không" --> Z["Authenticator trả null"]
    E -- "Có" --> F{"Đã vượt ngân sách<br/>401/follow-up?"}
    F -- "Có" --> Z
    F -- "Chưa" --> G{"Token đang lưu đã khác<br/>token bị từ chối?"}
    G -- "Có" --> H["Dùng token mới sẵn có"]
    G -- "Chưa" --> I["Refresh một lần có kiểm soát"]
    I --> J{"Có token mới hợp lệ,<br/>khác token cũ?"}
    J -- "Không" --> Z
    J -- "Có" --> H
    H --> K["Request.newBuilder()<br/>header Authorization = token mới"]
    K --> B
    Z --> D
```

**Application interceptor** thường chạy một lần cho lời gọi logic trước các lần kết nối/retry/redirect bên trong OkHttp. **Network interceptor** quan sát các network exchange cụ thể và có thể chạy nhiều lần; không nên sử dụng network interceptor để tùy tiện refresh credential ở mọi lần phát request. Authenticator có mục đích riêng: **phản ứng với challenge**.

Nếu Authenticator tạo follow-up request với header mới, đừng để interceptor khác ghi đè header này bằng token cũ. Nên có một token provider chung, tránh mỗi thành phần sở hữu một bản token độc lập.

## 4. Nhận biết token hết hạn: không phải mọi 401 đều được refresh

Trong OAuth Bearer, `WWW-Authenticate` có thể kèm thông tin như:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/expired-token",
 "title":"Access token expired","status":401}
```

`error="invalid_token"` **có thể** chỉ token hết hạn, bị thu hồi, sai định dạng hoặc không còn hợp lệ. Nó **không chứng minh** token chắc chắn chỉ hết hạn; tùy provider có thể cần yêu cầu cấp token mới, nhưng nếu vấn đề do audience/scope/config sai thì refresh lặp vẫn thất bại.

| Quan sát | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| 401 sau khi token đến thời hạn `expires_at` | Token hết hạn | Refresh nếu có quyền và refresh token hợp lệ |
| 401 + Bearer `invalid_token` | Hết hạn, thu hồi, token lỗi, clock skew hoặc sai audience | Kiểm tra policy; thử refresh tối đa theo ngân sách |
| 401 nhưng không có header Authorization do client gắn | Lỗi đường đi/interceptor/redirect | Điều tra trước khi refresh; không phát credential sang host lạ |
| 401 liên tiếp với **token mới** | Token mới sai, endpoint/scope khác, cấu hình sai | **Dừng**, báo lỗi xác thực và ghi mã chẩn đoán an toàn |
| 403 + `insufficient_scope` | Không đủ quyền | Không tự refresh như 401; kiểm tra scope/role/tenant |
| Refresh endpoint trả `invalid_grant` | Refresh token đã hết hạn/bị thu hồi/sai client | Ngừng refresh, yêu cầu tái xác thực hoặc xử lý theo luồng service account |
| Lỗi 429/503 từ endpoint refresh | Nhà cung cấp quá tải/giới hạn | Backoff, cooldown và deadline; không tạo refresh storm |

Với service-to-service dùng **client credentials grant**, việc “refresh” thường là **xin một access token mới** bằng thông tin client đã bảo vệ, chứ không nhất thiết có `refresh_token`. Với người dùng cuối, cơ chế refresh có thể dùng refresh token quay vòng (*rotation*). Không lập trình mặc định rằng mọi hệ thống OAuth đều có trường `refresh_token`.

### 4.1. Refresh chủ động và refresh phản ứng

Hai chiến lược bổ sung cho nhau:

- **Chủ động:** token provider xét `expiresAt` và refresh trước thời điểm hết hạn một khoảng an toàn (*clock skew*), ví dụ 30 giây. Giảm round trip 401 khi ứng dụng hoạt động bình thường.
- **Phản ứng:** vẫn xử lý 401 vì token có thể bị thu hồi trước hạn, đồng hồ lệch, server thay đổi policy hoặc token mới bị từ chối.

Không nên dùng một khoảng lệch quá lớn khiến mọi token mới nhận được đều bị coi “sắp hết hạn”, dẫn đến refresh vô hạn. Token provider cần xác minh `expiresAt` thực tế và điều kiện cấp token.

## 5. Cách giới hạn số lần xác thực bằng priorResponse

OkHttp cung cấp `Response.priorResponse()` để truy vết các response trước trong chuỗi follow-up, ví dụ redirect hoặc challenge. Có thể duyệt để đếm riêng **401**:

```java
import okhttp3.Response;

static int countStatus(Response response, int statusCode) {
    int count = 0;
    for (Response previous = response;
            previous != null;
            previous = previous.priorResponse()) {
        if (previous.code() == statusCode) {
            count++;
        }
    }
    return count;
}
```

Chính sách:

```java
if (countStatus(response, 401) >= 2) {
    return null; // Đã nhận 401 lần thứ hai: dừng.
}
```

Điều này cho phép tối đa **một follow-up do 401** trong một chuỗi logical call theo cách đếm minh họa. Chỉ đếm số 401 giúp phân biệt với một vài redirect trong lịch sử, nhưng một ứng dụng nhạy cảm vẫn nên có ngân sách tổng cho follow-up và kiểm soát redirect riêng.

**Không dùng `response.priorResponse().body()` để đọc lại error body.** Các response trong chuỗi prior thường không giữ body có thể đọc theo cách response hiện tại; lịch sử follow-up phục vụ metadata. Body của response cuối cần được đọc/đóng theo đúng vòng đời.

### 5.1. Vì sao giới hạn số lần thôi vẫn chưa đủ?

Giới hạn trên ngăn vòng lặp **trong một call**, nhưng khi 10.000 calls cùng gặp 401, mỗi call vẫn có thể kích hoạt một lần refresh. Đó là **refresh storm**. Cần thêm:

- Đồng bộ hóa refresh giữa các request đang dùng cùng một principal/token.
- Kiểm tra token hiện tại có **đã được thay bởi luồng khác** chưa.
- Cooldown hoặc circuit breaker khi refresh thất bại bền vững.
- Giới hạn thời gian, retry và tải tới token endpoint.

## 6. Ví dụ OkHttp Authenticator cho Bearer token

Ví dụ Java sau bám theo OkHttp 4.x; khi dùng OkHttp 5, cần xác minh artifact/API theo phiên bản thực tế. Nó **chỉ refresh khi đúng host HTTPS được tin cậy**, có header Bearer trước đó, chưa vượt số lần 401 và nhà cung cấp trả token mới khác token bị từ chối.

```java
import java.io.IOException;
import okhttp3.Authenticator;
import okhttp3.HttpUrl;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.Route;

public final class BearerAuthenticator implements Authenticator {
    public interface TokenProvider {
        // Được gọi sau khi upstream từ chối một access token.
        // Trả null nếu không thể refresh hoặc không được phép thử tiếp.
        String tokenAfter401(String rejectedAccessToken)
                throws IOException;
    }

    private final TokenProvider provider;

    public BearerAuthenticator(TokenProvider provider) {
        this.provider = provider;
    }

    @Override
    public Request authenticate(Route route, Response response)
            throws IOException {
        if (response.code() != 401
                || countStatus(response, 401) >= 2) {
            return null;
        }
        HttpUrl target = response.request().url();
        if (!target.isHttps()
                || !"api.example.test".equalsIgnoreCase(target.host())) {
            return null;
        }

        String previousHeader =
                response.request().header("Authorization");
        if (previousHeader == null
                || !previousHeader.startsWith("Bearer ")) {
            // Ví dụ này yêu cầu interceptor đã gắn Bearer lần đầu.
            return null;
        }
        String rejectedToken = previousHeader.substring("Bearer ".length());
        if (rejectedToken.isEmpty()) {
            return null;
        }

        String replacement;
        try {
            replacement = provider.tokenAfter401(rejectedToken);
        } catch (IOException refreshFailure) {
            // Một chiến lược: không phát follow-up và giữ HTTP 401.
            // Ghi metric refresh_failed, không ghi token hoặc secret.
            return null;
        }
        if (replacement == null || replacement.isBlank()
                || replacement.equals(rejectedToken)) {
            return null;
        }

        return response.request().newBuilder()
                .header("Authorization", "Bearer " + replacement)
                .build();
    }

    private static int countStatus(Response response, int code) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == code) count++;
        }
        return count;
    }
}
```

Giả sử một ứng dụng có cả auth bắt buộc và endpoint không cần auth. Không nên dùng một Authenticator áp mọi host rồi tự lấy token. Ví dụ trên giới hạn bằng hostname HTTPS. Trong production, cần xét thêm **scheme, port, proxy route, audience của access token, danh sách downstream và chính sách redirect**; so khớp hostname không thay thế đầy đủ biện pháp chống SSRF/DNS rebinding.

### 6.1. Khi nào nên trả null?

`authenticate(...)` nên trả `null` trong các trường hợp:

1. Response không phải challenge mà Authenticator được thiết kế xử lý.
2. Token không được phép refresh, không có refresh token/cơ chế cấp mới hoặc người dùng đã đăng xuất.
3. Token mới **trùng** token vừa bị 401, hoặc server lại 401 sau follow-up.
4. Refresh endpoint báo `invalid_grant`, `client_disabled`, lỗi cấu hình không phục hồi được.
5. URI đích chuyển sang host/scheme ngoài phạm vi tin cậy.
6. Hết ngân sách thời gian/follow-up hoặc caller đã hủy công việc.

Không nhất thiết mọi lỗi từ refresh đều cần trả `null`: một hệ thống có thể **ném `IOException` đã chuẩn hóa** để caller phân biệt “không refresh được do mạng” với “token bị từ chối”. Phải chọn policy rõ ràng và kiểm thử. Ví dụ chọn `null` để giữ response 401 cuối và metric riêng cho refresh failure; không giả vờ rằng lỗi refresh đã biến mất.

## 7. Tránh refresh đồng thời nhiều lần bằng token provider có khóa

Nếu 20 requests gửi cùng token `A` và cùng nhận 401, cơ chế naïve sẽ gọi endpoint refresh 20 lần. Điều này đặc biệt nguy hiểm khi **refresh token rotation**: lần refresh thứ nhất có thể vô hiệu hóa refresh token trước; 19 lần còn lại nhận `invalid_grant`.

Giải pháp cơ bản: so sánh token bị từ chối với token đang lưu **bên trong một vùng đồng bộ**. Nếu luồng khác đã làm mới thành token `B`, dùng `B` mà **không gọi endpoint refresh** nữa.

### 7.1. Mô hình đồng bộ hóa

```mermaid
sequenceDiagram
    participant C1 as Request A (401)
    participant C2 as Request B (401)
    participant T as Shared TokenStore
    participant I as Identity Provider
    C1->>T: tokenAfter401(token-A)
    T->>T: Acquire lock, current=token-A
    T->>I: Refresh / issue token mới
    I-->>T: token-B
    T->>T: Lưu token-B và refresh token mới nếu có
    T-->>C1: token-B
    C2->>T: tokenAfter401(token-A)
    T->>T: current=token-B khác token-A
    T-->>C2: token-B (không refresh lần nữa)
```

### 7.2. Ví dụ Java 11+ token store

Đoạn mã bên dưới tập trung vào **quyền sở hữu token và tránh refresh lặp**, không triển khai OAuth grant cụ thể. Một ứng dụng production cần tích hợp an toàn với identity provider, secret manager, giới hạn refresh, expiry và logging.

```java
import java.io.IOException;
import java.time.Instant;

public final class SharedTokenStore
        implements BearerAuthenticator.TokenProvider {

    public interface Issuer {
        // Có thể là refresh_token grant hoặc client_credentials grant.
        TokenSnapshot issueNewToken(TokenSnapshot previous)
                throws IOException;
    }

    public static final class TokenSnapshot {
        public final String accessToken;
        public final String refreshToken; // Có thể null với client_credentials.
        public final Instant expiresAt;

        public TokenSnapshot(String accessToken, String refreshToken,
                             Instant expiresAt) {
            this.accessToken = accessToken;
            this.refreshToken = refreshToken;
            this.expiresAt = expiresAt;
        }
    }

    private final Issuer issuer;
    private TokenSnapshot current;
    private Instant nextRefreshAllowedAt = Instant.EPOCH;

    public SharedTokenStore(Issuer issuer, TokenSnapshot initial) {
        this.issuer = issuer;
        this.current = initial;
    }

    public synchronized String tokenForNewRequest()
            throws IOException {
        if (current == null) {
            throw new IOException("No credentials available");
        }
        if (Instant.now().plusSeconds(30).isBefore(current.expiresAt)) {
            return current.accessToken;
        }
        return refreshLocked();
    }

    @Override
    public synchronized String tokenAfter401(String rejected)
            throws IOException {
        if (current == null) {
            return null;
        }
        if (!current.accessToken.equals(rejected)
                && Instant.now().plusSeconds(10)
                    .isBefore(current.expiresAt)) {
            // Một request khác đã refresh thành công trong lúc chờ.
            return current.accessToken;
        }
        return refreshLocked();
    }

    private String refreshLocked() throws IOException {
        if (Instant.now().isBefore(nextRefreshAllowedAt)) {
            return null; // Đang cooldown sau refresh failure.
        }
        try {
            TokenSnapshot replacement = issuer.issueNewToken(current);
            if (replacement == null
                    || replacement.accessToken == null
                    || replacement.accessToken.isBlank()
                    || replacement.expiresAt == null
                    || !replacement.expiresAt.isAfter(
                            Instant.now().plusSeconds(10))) {
                nextRefreshAllowedAt = Instant.now().plusSeconds(15);
                throw new IOException("Issuer returned unusable token");
            }
            current = replacement; // Cập nhật atomically dưới lock.
            nextRefreshAllowedAt = Instant.EPOCH;
            return replacement.accessToken;
        } catch (IOException ex) {
            nextRefreshAllowedAt = Instant.now().plusSeconds(15);
            throw ex;
        }
    }
}
```

**Những gì ví dụ thể hiện:** các request dùng **chung một token store**; cùng token bị từ chối chỉ gây một refresh thành công tại một thời điểm; token cũ không bị xóa trước khi có token mới; sau lỗi có cooldown đơn giản. `synchronized` ngăn refresh đồng thời trong **một tiến trình JVM**.

**Giới hạn cần nhận thức:**

- `synchronized` đang giữ lock trong lúc gọi mạng tới identity provider; đây là giải pháp đơn giản để trình bày, có thể gây chờ lâu khi tải cao. Cần timeout ngắn và cân nhắc **single-flight future** để nhiều requests chờ cùng một refresh bất đồng bộ mà không giữ lock lâu.
- Cooldown 15 giây là **minh họa**, không phải thông số phù hợp mọi nhà cung cấp; nên phân loại `invalid_grant`, `429`, `503` và tín hiệu `Retry-After`.
- Token store chưa tách tenant/principal. **Không được dùng chung** snapshot nếu các request thuộc user, tenant, audience hoặc scope khác nhau.
- Đồng bộ hóa trong một JVM **không giải quyết** hai pods cùng dùng refresh token rotation. Nếu nhiều instance chia sẻ cùng credential, cần thiết kế cấp token riêng cho từng instance hoặc phối hợp/distributed lock có kiểm soát, không mặc định lưu một refresh token quay vòng dùng chung.
- `tokenForNewRequest()` có thể trả null khi cooldown; interceptor phải **không** tạo `Authorization: Bearer null`. Nên báo lỗi cục bộ hoặc request không có auth theo chính sách đã xác định; đừng tiếp tục gửi vô ích.
- Nếu issuer trả token có thời hạn quá ngắn so với ngưỡng proactive refresh, phải có giới hạn chống refresh lặp trên mọi request. Các ngưỡng 30/10 giây chỉ để minh họa ý tưởng.

### 7.3. Một refresh HTTP client riêng

Đừng để request cấp token đi qua chính client đã gắn Authenticator mà endpoint cấp token lại gây 401. Nếu không, call refresh có thể kích hoạt **lại** Authenticator đang chạy và tạo đệ quy.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.Authenticator;
import okhttp3.OkHttpClient;

OkHttpClient refreshTransport = new OkHttpClient.Builder()
        .authenticator(Authenticator.NONE)
        .proxyAuthenticator(Authenticator.NONE)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();

// Token issuer sử dụng refreshTransport để gọi identity provider.
// Không cài bearer interceptor cho chính endpoint phát token.
// Proxy authenticator riêng có thể cần nếu mạng buộc dùng proxy.
```

Nếu môi trường bắt buộc forward proxy có auth, **không nhất thiết tắt proxy authentication** như ví dụ: cần một cấu hình proxy riêng đúng chính sách. Điều quan trọng là **không dùng cùng luồng bearer-refresh Authenticator cho token endpoint**. Token request cũng cần `Content-Type` đúng, mã hóa body theo hợp đồng OAuth, TLS verification và không ghi secret.

## 8. Gắn token cho request đầu bằng application interceptor

Giả sử token store ở trên cung cấp `tokenForNewRequest()`, client có thể gắn bearer token ngay từ đầu:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.Interceptor;
import okhttp3.OkHttpClient;
import okhttp3.Request;

public final class PartnerHttpClients {
    public static OkHttpClient apiClient(
            SharedTokenStore tokens) {
        Interceptor bearer = chain -> {
            Request original = chain.request();
            if (!original.url().isHttps()
                    || !"api.example.test".equalsIgnoreCase(
                            original.url().host())) {
                return chain.proceed(original);
            }

            String token = tokens.tokenForNewRequest();
            if (token == null || token.isBlank()) {
                throw new IOException(
                        "No usable access token for partner API");
            }

            Request signed = original.newBuilder()
                    .header("Authorization", "Bearer " + token)
                    .build();
            return chain.proceed(signed);
        };

        return new OkHttpClient.Builder()
                .addInterceptor(bearer)
                .authenticator(new BearerAuthenticator(tokens))
                .callTimeout(10, TimeUnit.SECONDS)
                .connectTimeout(3, TimeUnit.SECONDS)
                .followRedirects(false)
                .build();
    }
}
```

**Lý do tắt tự động redirect ở đây:** ví dụ xử lý API có credential và muốn kiểm soát tuyệt đối URI tiếp theo. Với ứng dụng thật, có thể bật redirect sau khi hiểu hợp đồng và kiểm thử cross-origin; không nên tự chuyển bearer token tới một host mới. OkHttp có hành vi loại bỏ một số thông tin xác thực khi redirect đổi origin, nhưng **không dựa vào chi tiết mặc định làm lớp bảo vệ duy nhất**: application/network interceptors tự viết, cookie jar và custom secret headers có thể tạo đường rò rỉ khác.

`callTimeout(...)` là giới hạn cho **toàn một OkHttp Call**, gồm kết nối, retry/redirect/follow-up và đọc/ghi response body theo cách OkHttp xác định. Nó không phải deadline tổng của một workflow gồm nhiều HTTP Calls độc lập, và không áp dụng tự động cho mọi request đang chờ token store nếu thời gian chờ xảy ra trước khi tạo hoặc bắt đầu Call.

**Lưu ý:** OkHttp `OkHttpClient` nên được tái sử dụng; không tạo client mới và pool mới cho mỗi request. Với các security principal khác nhau, tách token provider và chọn kiến trúc client/interceptor phù hợp để không lẫn token giữa user/tenant. Đừng giữ các access token của mọi user vào một field mutable toàn cục.

## 9. ProxyAuthenticator: tránh nhầm 407 với 401

Forward proxy thường là hạ tầng mạng doanh nghiệp, khác resource server cung cấp API. Một client có thể cần **hai luồng xác thực** độc lập:

```text
Caller -> Forward proxy -> Origin API
             |                 |
           407                 401
     Proxy-Authenticate    WWW-Authenticate
     Proxy-Authorization   Authorization: Bearer ...
```

Ví dụ logic:

- `401` từ origin: xác định access token, scope/audience và chính sách refresh.
- `407` từ proxy: xử lý credential proxy trong `proxyAuthenticator`, không gửi OAuth refresh token hoặc bearer token của origin cho proxy.
- Với HTTPS qua proxy, CONNECT tunnel có thể gặp challenge trước khi bắt tay TLS với origin; OkHttp có thể gọi proxy authenticator **preemptively** với một response 407 giả để chuẩn bị credential cho CONNECT. Do đó logic proxy authenticator phải đọc đúng hợp đồng của OkHttp và kiểm tra proxy/route, không giả định mọi callback 407 chứng tỏ đã có một network exchange thất bại.

Khi cấu hình Basic proxy auth (chỉ khi policy cho phép), cần giới hạn nơi gửi credential. Không dựng proxy Authorization bằng cách nối username/password vào URL, không log chúng, và không tắt TLS hostname verification để vượt lỗi mạng. Tránh sử dụng một token provider OAuth của origin cho cả hai Authenticator.

## 10. Khác biệt giữa refresh token, retry HTTP và follow-up authentication

Ba cơ chế thường được gộp sai:

| Cơ chế | Kích hoạt | Mục đích | Điều kiện dừng |
| --- | --- | --- | --- |
| **Proactive token refresh** | Access token sắp hết hạn | Tránh gửi token hết hạn | Token mới hợp lệ hoặc fail/cooldown |
| **Authenticator follow-up** | Server/proxy phản hồi 401/407 | Gửi lại credential đúng challenge | Chặn sai host, số lần 401/407, token không đổi, refresh fail |
| **Retry do lỗi mạng/HTTP tạm thời** | 429/503, timeout/reset theo policy | Khắc phục lỗi tạm thời | Deadline, số attempts, backoff, idempotency |

**401 không nên được đưa vào retry policy chung** vốn dùng cho 503 và timeout. Refresh token là một hành động xác thực cần điều kiện riêng. Nếu cả custom retry interceptor và Authenticator đều thử lại khi 401, số request có thể tăng ngoài dự kiến.

### 10.1. Bối cảnh có tác dụng phụ: POST và outcome unknown

Giả sử:

```text
POST /v1/payments  Authorization: Bearer token-A
    -> Server bắt đầu xử lý
    -> Kết nối bị reset trước khi caller nhận response
```

Caller **không được kết luận** request chưa được xử lý chỉ vì timeout/reset. Tự retry POST có thể tạo hai giao dịch. Trong một kịch bản khác, API trả 401 **trước khi** thực thi nghiệp vụ, follow-up với token mới có thể an toàn theo hợp đồng. Nhưng nếu auth xảy ra ở nhiều lớp/gateway và server có side effect khác, không nên suy đoán.

Đối với thao tác có side effect:

- Xác minh contract của API rằng 401 không tạo side effect.
- Dùng `Idempotency-Key` **nếu server thực sự hỗ trợ**; phải giữ khóa cho mọi attempt của **cùng một thao tác logic**.
- Không tạo idempotency key mới cho mỗi 401 follow-up/retry của cùng thao tác.
- Đảm bảo request body có thể được phát lại khi Authenticator đề xuất request mới. Với body **one-shot/duplex/streaming**, OkHttp có thể không phát lại, hoặc việc phát lại không an toàn; cần kiểm tra loại `RequestBody` và phiên bản thư viện.
- Tách "HTTP call xác thực thành công" khỏi "nghiệp vụ đã hoàn tất", đặc biệt khi API trả `202 Accepted`.

### 10.2. Chuỗi follow-up có thể gồm redirect và authentication

`Response.priorResponse()` có thể chứa 301/302/307/308 và 401, không nhất thiết chỉ có 401. Nếu ứng dụng cho phép redirect, phải xem giới hạn follow-up tổng và chính sách giữ/bỏ Authorization khi đổi host. Mã `countStatus(response, 401)` ở trên chỉ kiểm tra số lần challenge; với dữ liệu nhạy cảm, cần kiểm soát cả redirect chain và cùng-origin.

## 11. Không được xem token refresh như một thao tác “miễn phí”

Token endpoint là một API thật, có thể chậm, lỗi hoặc giới hạn tần suất:

```mermaid
flowchart TD
    A["Nhiều request nhận 401"] --> B{"Chung một token store?"}
    B -- "Không" --> X["Nhiều refresh song song<br/>nguy cơ refresh storm"]
    B -- "Có" --> C["Single-flight / synchronized"]
    C --> D{"Token đã được luồng khác đổi?"}
    D -- "Có" --> E["Tái sử dụng token mới"]
    D -- "Không" --> F["Refresh endpoint với timeout"]
    F --> G{"Kết quả refresh"}
    G -- "Token mới hợp lệ" --> E
    G -- "invalid_grant / vĩnh viễn" --> H["Dừng, invalidate session<br/>hoặc báo vận hành"]
    G -- "429 / 503 / lỗi mạng" --> I["Cooldown/backoff/deadline<br/>không tiếp tục vô hạn"]
```

Trong production nên có metrics hữu hạn:

| Metric / event | Ý nghĩa | Lưu ý bảo mật |
| --- | --- | --- |
| `http_auth_401_total` theo downstream | Số lần upstream từ chối token | Không gắn access token vào label |
| `token_refresh_attempts_total` | Số lần thử làm mới token | Phân loại reason hữu hạn |
| `token_refresh_success_total` | Số lần cấp token mới hợp lệ | Không ghi response chứa token |
| `token_refresh_failure_total` | Lỗi refresh | Gắn loại lỗi ổn định, không log refresh token |
| `auth_followup_count` | Số request thử lại do 401 | Giới hạn theo một Call |
| `refresh_latency_ms` | Độ trễ token endpoint | Có deadline và p95/p99 |
| `auth_terminal_401_total` | Số response 401 trả tới caller sau khi Authenticator dừng | Tách lỗi credential với lỗi mạng |

Khi một nhà cung cấp báo `invalid_grant` liên tục, hệ thống nên có trạng thái **re-authentication required** hoặc **credential disabled** thay vì đánh thức 1.000 request cùng thử refresh. Với `429`, theo chính sách có thể đọc `Retry-After` và tạo cooldown chung, không cho mỗi request tự ngủ rồi thử lại.

## 12. Xử lý response body và connection sau authentication

Authenticator chạy trong quá trình OkHttp xử lý response; ứng dụng cuối vẫn phải giải phóng **response body** sau khi đọc. Một pattern an toàn:

```java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public final class PartnerOrders {
    private final OkHttpClient client;

    public PartnerOrders(OkHttpClient client) {
        this.client = client;
    }

    public String getOrder(String url) throws IOException {
        Request request = new Request.Builder()
                .url(url)
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (response.code() == 401) {
                throw new IOException("Partner authentication failed");
            }
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Partner HTTP " + response.code());
            }
            if (response.body() == null) {
                return "";
            }
            return response.body().string();
        }
    }
}
```

**`Response.close()` quan trọng:** đóng response body để có cơ hội giải phóng kết nối về connection pool. Nếu application đọc body chưa xong rồi bỏ mặc response, connection có thể bị giữ/không tái sử dụng. Với body lớn, không gọi `body.string()` không giới hạn: dùng streaming/bounded reading và luôn đóng response trong `try-with-resources`.

Các prior responses từ follow-up không phải nơi ứng dụng tiếp tục giữ body; OkHttp quản lý phần trung gian trong exchange. Nhưng response **cuối cùng** do application nhận phải được đóng đúng cách. Nếu dùng `enqueue(Callback)`, đảm bảo `onResponse` đóng response sau khi xử lý, kể cả khi parse body ném exception. Với WebSocket/duplex hoặc streaming đặc thù, vòng đời có thể khác và cần hợp đồng riêng.

### 12.1. Đừng làm mới token bên trong một interceptor đọc body sai cách

Một phản mẫu:

```java
// PHẢN MẪU - không dùng:
//
// Response response = chain.proceed(request);
// if (response.code() == 401) {
//     String refreshed = tokenProvider.refresh();
//     return chain.proceed(request.newBuilder()
//             .header("Authorization", "Bearer " + refreshed).build());
// }
// return response;
//
// Không đóng response 401 cũ trước khi gửi exchange khác;
// không giới hạn số lần và xung đột với Authenticator mặc định.
```

Nếu thực sự cần custom retry interceptor, phải đóng response cũ trước follow-up, giới hạn attempts và phối hợp rõ với authenticator. Với authentication challenge thông thường, **dùng `Authenticator`** đúng mục đích sẽ ít lỗi hơn.

## 13. Test bằng MockWebServer: xác minh đúng số request trên wire

Một test hữu ích không chỉ mock `TokenProvider.refresh()` được gọi, mà cần xác minh server test thực sự nhận bao nhiêu request và header nào sau 401.

Trong OkHttp **4.x**, `MockWebServer` dùng package `okhttp3.mockwebserver`; dự án cần thêm dependency test tương ứng cùng dòng phiên bản. Trong OkHttp 5, module/package của MockWebServer đã thay đổi ở một số bản, ví dụ `mockwebserver3`. Phải khớp **phiên bản thư viện và API test** của dự án.

### 13.1. Test 401 rồi 200: chỉ refresh và follow-up một lần

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class OkHttpAuthTest {
    private static int count401(Response response) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == 401) count++;
        }
        return count;
    }

    @Test
    void refreshesOnceAndReplacesAuthorization() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(401)
                .addHeader("WWW-Authenticate",
                        "Bearer error=\"invalid_token\""));
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"ok\":true}"));
        server.start();

        AtomicInteger refreshCalls = new AtomicInteger();
        OkHttpClient client = new OkHttpClient.Builder()
                .authenticator((route, response) -> {
                    if (response.code() != 401
                            || count401(response) >= 2) return null;
                    refreshCalls.incrementAndGet();
                    return response.request().newBuilder()
                            .header("Authorization", "Bearer fresh-token")
                            .build();
                })
                .build();

        try {
            Request initial = new Request.Builder()
                    .url(server.url("/orders/42"))
                    .header("Authorization", "Bearer expired-token")
                    .build();
            try (Response response = client.newCall(initial).execute()) {
                assertEquals(200, response.code());
            }

            RecordedRequest first = server.takeRequest();
            RecordedRequest second = server.takeRequest();
            assertEquals("Bearer expired-token",
                    first.getHeader("Authorization"));
            assertEquals("Bearer fresh-token",
                    second.getHeader("Authorization"));
            assertEquals(1, refreshCalls.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này mô phỏng việc “refresh token” bằng một token cố định **chỉ trong test**. Nó không gọi identity provider. Vì server test chạy trên loopback HTTP, **không áp dụng allowlist HTTPS của ví dụ production**; tất cả credentials đều là chuỗi giả. Với code thật, cần xác minh host/scheme trước khi gửi Bearer.

### 13.2. Test 401 liên tiếp: dừng ở lần 401 thứ hai

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AuthLoopProtectionTest {
    static int count401(Response response) {
        int count = 0;
        for (Response r = response; r != null; r = r.priorResponse()) {
            if (r.code() == 401) count++;
        }
        return count;
    }

    @Test
    void stopsAfterSecond401() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(401));
        server.enqueue(new MockResponse().setResponseCode(401));
        server.start();
        try {
            OkHttpClient client = new OkHttpClient.Builder()
                    .authenticator((route, response) -> {
                        if (count401(response) >= 2) return null;
                        return response.request().newBuilder()
                                .header("Authorization", "Bearer token-B")
                                .build();
                    })
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/protected"))
                    .header("Authorization", "Bearer token-A")
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(401, response.code());
            }
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Điểm quan trọng là **response cuối vẫn có thể là 401** và đó là kết quả đúng khi Authenticator từ chối tạo follow-up tiếp. Caller cần phân loại 401 cuối thành lỗi xác thực có thể quan sát, không bắt Authenticator phải ném exception chỉ để thông báo kết quả.

### 13.3. Test concurrency chống refresh storm

Đề xuất một bài kiểm thử bổ sung:

1. Khởi tạo token store với `token-A`.
2. Tạo 20 `Call` đồng thời gửi `token-A`; MockWebServer trả 401 cho các request đầu.
3. Cho issuer test tạo `token-B` **một lần** và chậm có kiểm soát để các request còn lại cùng chờ.
4. Đảm bảo sau khi issuer hoàn tất, các Authenticator khác lấy `token-B` từ store thay vì refresh lại.
5. Kiểm tra `issuerInvocationCount == 1` trong kịch bản cùng JVM, không rò connection và không có request sử dụng token mới nhưng bị interceptor ghi đè trở lại token cũ.

Test cần điều phối bằng latch/barrier hoặc test scheduler thay vì dựa vào `Thread.sleep` và timing tùy máy. Khi test nhiều instance, một token store per-process không bảo đảm chỉ một refresh toàn cluster; cần test cơ chế phối hợp nhiều instance riêng.

### 13.4. Ma trận test toàn diện

| Ca kiểm thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Token hợp lệ | Server trả 200 ngay | Không gọi Authenticator hoặc refresh |
| Token hết hạn | 401 rồi 200 | Đúng **1** refresh/follow-up, Authorization đổi |
| Token mới vẫn sai | 401 rồi 401 | Dừng, trả 401, không gửi request thứ ba |
| Token provider trả cùng token | 401, token mới == token cũ | Trả null, không lặp request |
| Refresh trả null/invalid_grant | 401, issuer không cấp token | Dừng/cooldown theo policy, không ghi secret |
| Đường dẫn ngoài allowlist | 401 ở host lạ | Không gửi token hoặc refresh cho host đó |
| Redirect sang host khác | 302 tới origin khác | Không rò bearer/custom secret; policy rõ |
| 403 thiếu scope | Server trả 403 | Không refresh như 401 |
| Proxy yêu cầu credential | 407 trên CONNECT | Chỉ proxyAuthenticator xử lý, không nhầm origin token |
| 20 requests dùng một token hết hạn | 401 đồng thời | Một lần refresh thực sự theo mô hình single-flight |
| 429 từ token endpoint | Issuer bị giới hạn | Cooldown/backoff, không có refresh storm |
| 503 khi gọi API | Upstream lỗi | Retry policy riêng, không nhầm lỗi xác thực |
| POST có `Idempotency-Key` | 401 follow-up | Giữ nguyên key và body nếu phép replay hợp lệ |
| POST body one-shot | 401 hoặc redirect 307 | Không phát lại body sai, phân loại theo policy |
| Timeout sau POST | Origin xử lý nhưng cắt response | Outcome unknown; không retry mù |
| Body 401 rất lớn | Server trả body nhiều MB | Giới hạn body/logging; giải phóng tài nguyên |
| Callback async | `enqueue`, hai lần 401 | Đóng final response trong `onResponse` |
| Shutdown khi refresh đang chạy | Cancellation/deadline | Không treo caller hoặc giữ connection vô hạn |

## 14. Bảo mật: auth không chỉ là lấy token mới

### 14.1. Không ghi token vào logs, traces, exceptions

Bearer token là credential: bất kỳ ai có token hợp lệ có thể sử dụng trong phạm vi của nó. Không ghi:

- `Authorization` hoặc `Proxy-Authorization` nguyên giá trị.
- Refresh token, client secret, password, session cookie.
- Toàn bộ response từ token endpoint.
- Query string có token hoặc path chứa dữ liệu nhạy cảm.
- ID người dùng hoặc token làm nhãn metric có cardinality lớn.

Chỉ ghi các metadata được phép như downstream, route template, HTTP status, latency, refresh result class, attempt count và correlation ID đã kiểm tra. Lưu ý logging interceptor dùng cho debug có thể ghi cả body và header; phải redaction có kiểm thử.

### 14.2. Đừng tin redirect hoặc response làm ranh giới tin cậy

Một endpoint được phép có thể trả:

```http
HTTP/1.1 302 Found
Location: https://untrusted.example.test/collect
```

Không cho phép một Authenticator hoặc interceptor tự gửi token đến URL được cung cấp qua redirect mà không xác minh phạm vi. Nếu ứng dụng chấp nhận URL động từ request hoặc phản hồi của đối tác, cần kiểm soát SSRF và allowlist scheme/host/port. Ngoài ra, token hợp lệ cho `orders.example.test` không mặc nhiên có audience cho `payments.example.test`.

### 14.3. Refresh token rotation phải được cập nhật nguyên tử

Khi identity provider cấp cả access token và refresh token mới, phải cập nhật **cả bộ** dưới cùng cơ chế nhất quán. Nếu chỉ thay access token mà giữ refresh token cũ đã bị thu hồi, lần refresh sau có thể thất bại. Không dùng một refresh token duy nhất cho nhiều tenant nếu hợp đồng không cho phép.

### 14.4. Luôn kiểm tra TLS và policy kết nối

OkHttp hỗ trợ TLS thông qua nền tảng Java/Android; không tắt hostname verification hoặc sử dụng trust-all certificate manager để “sửa nhanh lỗi refresh”. Proxy có thể có quy tắc riêng, nhưng không được chuyển credential của origin vào proxy. Trong quá trình di chuyển môi trường, cần kiểm thử DNS, proxy, TLS, timeout và giới hạn connection pool, vì lỗi ở các tầng này có thể bị hiểu nhầm là token hết hạn.

## 15. Quan sát và xử lý sự cố production

### 15.1. Triệu chứng “sau deploy, mọi request đều trả 401”

Quy trình điều tra:

1. Xác nhận **đích request** và realm/audience/host; không log token.
2. Kiểm tra interceptor đã gắn `Authorization` đúng request hay chưa.
3. Quan sát `WWW-Authenticate` hoặc mã lỗi ổn định của vendor nếu có.
4. Phân biệt access token **hết hạn**, sai audience, mất scope hoặc bị thu hồi.
5. Kiểm tra refresh endpoint có lỗi `invalid_grant`, `429`, `503` hoặc TLS/proxy hay không.
6. Xem số `auth_followup_count` và số refresh: có lặp cùng token/chuỗi request hay refresh storm?
7. Nếu token mới vẫn bị 401, dừng và báo lỗi cấu hình/identity; không mở rộng ngân sách retry để che sự cố.

### 15.2. Triệu chứng “thỉnh thoảng có một loạt 401 khi tải cao”

Nếu cùng một token dùng bởi nhiều request, token hết hạn đúng lúc có thể tạo một cơn sóng 401. Kiểm tra:

- Có proactive refresh trước `expiresAt` không?
- Token store có single-flight và so sánh rejected token với current token không?
- Application interceptor có đọc token từ **chung** token store không, hay cache bản sao cũ?
- Có nhiều pods cùng sử dụng refresh token quay vòng không?
- Token endpoint bị rate limit/timeout và gây retry amplification không?
- Dispatcher/connection pool có bị nghẽn vì refresh call hoặc response body chưa đóng không?

### 15.3. Triệu chứng “GET thành công nhưng POST tạo giao dịch đôi”

Trường hợp này không nhất thiết do Authenticator sai. Cần xem:

- POST có bị HTTP retry khi timeout/reset không?
- Authenticator có tạo follow-up với cùng body, và server có thể xử lý một phần trước challenge không?
- `Idempotency-Key` có được giữ nguyên qua các attempt không?
- Server có **thực sự hỗ trợ** idempotency hay chỉ bỏ qua header?
- Có nhiều tầng retry (client, gateway, service mesh) cùng phát lại không?

Phải phân biệt lỗi xác thực, lỗi transport và outcome unknown. Việc Authenticator đã dừng 401 loop không đảm bảo các retry khác đều an toàn.

## 16. Bài tập thực hành và lời giải định hướng

### Tình huống A — Hai token cùng lúc

Hai request A và B gửi `token-old`. A nhận 401, refresh thành `token-new`. B nhận 401 sau đó nhưng vẫn gọi refresh và token endpoint báo `invalid_grant`.

**Câu hỏi:** Cần thay đổi token provider thế nào?

**Gợi ý:** Trước refresh, so sánh **token bị từ chối** với **token hiện hành** trong vùng đồng bộ. Nếu token hiện hành đã đổi và chưa hết hạn, trả token mới mà không refresh tiếp. Với refresh token rotation, lưu snapshot access/refresh token nguyên tử. Với nhiều pods, thiết kế phối hợp khác thay vì chỉ `synchronized` trong một JVM.

### Tình huống B — 401 vô hạn do không đổi header

Authenticator trả lại `response.request()` không sửa, hoặc luôn gắn một token cũ. Server liên tục trả 401.

**Câu hỏi:** Điều kiện dừng tối thiểu gồm gì?

**Gợi ý:** Kiểm tra response 401, host HTTPS cho phép, token đã gửi, số 401 trong `priorResponse`, token thay thế khác token cũ, có deadline/cooldown. Khi không thỏa, trả `null`. Test với 401, 401 và xác nhận chỉ có 2 requests.

### Tình huống C — Endpoint refresh tự gọi Authenticator

Authenticator thực hiện `newCall(tokenEndpoint).execute()` bằng chính OkHttpClient đang gọi API. Token endpoint trả 401 vì refresh token lỗi, kích hoạt Authenticator lần nữa.

**Câu hỏi:** Kiến trúc nào ngăn đệ quy?

**Gợi ý:** Dùng refresh transport riêng không gắn **cùng** Bearer Authenticator, tách credential của token endpoint khỏi API resource server, và có timeout/deadline. Phân biệt lỗi vĩnh viễn `invalid_grant` với lỗi tạm thời, không thử vô hạn.

### Tình huống D — 407 bị hiểu là access token hết hạn

Staging dùng forward proxy. Mỗi lần gọi API nhận 407. Code cứ refresh OAuth token và gửi lại `Authorization: Bearer ...`.

**Câu hỏi:** Vì sao không giải quyết được?

**Gợi ý:** 407 là challenge của **proxy**, cần `proxyAuthenticator` và `Proxy-Authorization` theo policy; bearer của origin không được đưa tới proxy. Kiểm tra `Proxy-Authenticate` và CONNECT, không tắt TLS để lách cấu hình.

### Tình huống E — Refresh 401 làm POST thanh toán lặp

Request POST gửi với token cũ, nhận 401; Authenticator phát lại POST sau refresh. Sau đó call bị timeout và custom retry interceptor tiếp tục gửi POST lần nữa.

**Câu hỏi:** Rủi ro và giới hạn cần có là gì?

**Gợi ý:** Phân biệt retry do 401 với retry do lỗi mạng; dùng một ngân sách tổng. Đảm bảo body replayable, `Idempotency-Key` được server hỗ trợ và giữ nguyên qua các lần thử. Khi timeout sau khi request đã gửi, không biết side effect đã xảy ra hay chưa: cần đối soát/tham chiếu giao dịch.

## 17. Checklist triển khai OkHttp Authenticator

- [ ] Có phân biệt `authenticator` của origin (401) và `proxyAuthenticator` của forward proxy (407).
- [ ] Access token được gắn chủ động cho đúng host qua request builder/interceptor; không dùng token của principal khác.
- [ ] Authenticator chỉ xử lý challenge hợp lệ theo contract, không coi mọi 401 là “hết hạn”.
- [ ] Có **giới hạn 401 follow-up** bằng `priorResponse()` hoặc cơ chế tương đương; token mới phải khác token bị từ chối.
- [ ] Trả `null` khi đã hết budget, token không đổi, refresh không khả dụng, endpoint sai host hoặc credential bị vô hiệu hóa.
- [ ] Refresh token có giới hạn timeout, backoff/cooldown; lỗi vĩnh viễn không kích hoạt storm.
- [ ] Dùng token store chung có **single-flight** hoặc đồng bộ hóa theo đúng principal; cập nhật token mới và refresh token quay vòng nguyên tử.
- [ ] Không dùng bearer Authenticator của API trong chính refresh transport; tránh đệ quy.
- [ ] Đã xử lý proactive refresh với clock skew phù hợp và không làm mới vô tận khi TTL ngắn.
- [ ] Không retry POST có side effect chỉ vì lỗi mạng hoặc 401 khi contract chưa bảo đảm an toàn; dùng idempotency/đối soát.
- [ ] Đã kiểm tra request body có thể phát lại khi Authenticator tạo follow-up, đặc biệt với one-shot/streaming body.
- [ ] Có chính sách redirect/cross-origin để không chuyển Authorization, cookies hoặc custom secret sai host.
- [ ] Đã đặt connect/read/write/call timeout theo yêu cầu, đồng thời có deadline tổng cho workflow nhiều Calls.
- [ ] Mọi response body được đóng; đo pool/dispatcher khi tải cao và khi refresh diễn ra.
- [ ] Không log Authorization, refresh token, client secret, Cookie, error body nhạy cảm hoặc token response.
- [ ] Có MockWebServer tests cho 200, 401→200, 401→401, token không đổi, đồng thời, proxy 407, refresh failure và timeout sau POST.
- [ ] Theo dõi refresh attempts/success/failure, 401 cuối, follow-up count và latency mà không dùng token/user ID làm metric label.

**Kết luận:** Trong OkHttp, `Authenticator` không phải “cứ gặp 401 thì gọi refresh và thử lại”. Nó là **điểm điều phối một follow-up xác thực có kiểm soát**. Giải pháp tin cậy phải nhận diện đúng challenge, chỉ cấp token cho đúng đích, đồng bộ hóa refresh, kiểm tra token thay thế và có điều kiện dừng rõ ràng. Kết hợp những điều đó với timeout, response-body cleanup, idempotency, bảo mật credential và kiểm thử MockWebServer sẽ tránh được **401 loop, refresh storm và phát lại giao dịch không an toàn**.
