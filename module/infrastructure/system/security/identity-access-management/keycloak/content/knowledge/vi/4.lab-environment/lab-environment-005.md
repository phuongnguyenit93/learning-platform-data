# Khởi tạo user và client tối thiểu

Để bắt đầu kiểm tra đăng nhập qua Keycloak, cần ít nhất hai đối tượng: một người dùng có thể xác thực và một client được phép khởi tạo luồng đăng nhập. Người dùng mô tả chủ thể đang đăng nhập; client mô tả ứng dụng yêu cầu Keycloak cấp bằng chứng danh tính hoặc token. Tạo được cả hai chưa có nghĩa API nghiệp vụ đã được phân quyền, nhưng đó là nền tảng để kiểm tra luồng đầu tiên.

Bài thực hành sử dụng một realm lab riêng, một người dùng thông thường và một public client dùng OpenID Connect Authorization Code Flow với PKCE. Cấu hình này thích hợp để quan sát luồng của ứng dụng chạy trong trình duyệt, độc lập với ngôn ngữ hoặc framework phía ứng dụng.

## 1. Kết quả cần đạt và các giá trị của lab

Giả sử môi trường đã có Keycloak, realm thử nghiệm và một origin HTTPS của ứng dụng:

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Base URL Keycloak | `https://id.auth-lab.test:8443` |
| Realm | `learning-lab` |
| Issuer | `https://id.auth-lab.test:8443/realms/learning-lab` |
| Username | `learner01` |
| Client ID | `lab-web` |
| Loại giao thức | OpenID Connect |
| Loại client | Public, không giữ client secret |
| Origin ứng dụng | `https://app.auth-lab.test:3443` |
| Redirect URI | `https://app.auth-lab.test:3443/callback` |

Nếu môi trường dùng tên hoặc cổng khác, thay đồng bộ trong Keycloak và ứng dụng. Cần có trang HTML tại origin ứng dụng và route `/callback` có thể được mở bằng trình duyệt. Route callback có thể tạm phục vụ một trang HTML trống để quan sát giao thức, miễn nó không chuyển hướng ra ngoài hoặc ghi toàn bộ query nhạy cảm vào log.

Trình duyệt phải tin chứng chỉ HTTPS của các origin. Trang ứng dụng dùng trong bước kiểm tra PKCE cần chạy trong secure context để sử dụng các API mật mã của trình duyệt.

```mermaid
flowchart LR
    U[User learner01]
    C[Public client lab-web]
    K[Realm learning-lab]
    CB[Redirect URI /callback]
    U -->|Sử dụng| C
    C -->|Yêu cầu đăng nhập + PKCE| K
    U -->|Xác thực| K
    K -->|Authorization code qua trình duyệt| CB
    CB -->|Đổi code cùng code_verifier| K
```

## 2. Bước 1: xác nhận đang quản lý đúng realm

Đăng nhập Admin Console bằng hồ sơ quản trị, sau đó chọn `learning-lab`. Kiểm tra lại bộ chọn realm trước khi tạo user và trước khi tạo client.

Không tạo các đối tượng ứng dụng của bài này trong `master`. Tài khoản quản trị nền tảng có thể quản lý realm lab nhờ quyền được cấp, nhưng người dùng ứng dụng không cần trở thành quản trị viên để đăng nhập.

Nếu `learner01` hoặc `lab-web` đã tồn tại, xác định chúng có đúng là đối tượng của bài mình đang làm không. Có thể sử dụng lại đối tượng lab đã biết cấu hình hoặc chọn tên khác và cập nhật toàn bộ ví dụ. Không ghi đè cấu hình của một ứng dụng chưa rõ người sở hữu.

## 3. Bước 2: tạo người dùng tối thiểu

Trong chức năng quản lý người dùng của `learning-lab`:

1. Tạo user mới với username `learner01`.
2. Bật user để có thể đăng nhập.
3. Điền tên hiển thị hoặc email giả nếu bài lab cần quan sát các thuộc tính này.
4. Lưu user và mở lại chi tiết để xác nhận đúng realm.

Có thể dùng email giả như `learner01@example.test` nếu chưa kiểm tra gửi thư. Địa chỉ này không phải hộp thư nhận email xác minh hoặc khôi phục mật khẩu.

### 3.1. Đặt credential

Mở phần credential của user và đặt mật khẩu khởi tạo dành riêng cho lab. Không sử dụng mật khẩu của tài khoản cá nhân thật.

Nếu đánh dấu mật khẩu tạm thời, người dùng sẽ phải hoàn tất bước đổi mật khẩu khi đăng nhập lần đầu. Đây là hành vi dự kiến của required action, không phải lỗi Authorization Code Flow.

| Lựa chọn | Hành vi cần dự kiến |
| --- | --- |
| Mật khẩu tạm thời | Lần đăng nhập đầu yêu cầu cập nhật mật khẩu |
| Mật khẩu không tạm thời trong lab cô lập | Có thể tiếp tục ngay nếu không còn required action khác |
| Chưa có credential hoặc user bị tắt | Không thể hoàn tất xác thực bằng mật khẩu |
| Yêu cầu xác minh email nhưng chưa có dịch vụ thư phù hợp | Luồng có thể dừng ở bước chưa thể hoàn tất |

Với lần thực hành đầu, giữ rõ danh sách required actions và chuẩn bị điều kiện để hoàn thành chúng. Không cấp quyền quản trị, service account hoặc role rộng cho user chỉ để xử lý một lỗi credential.

### 3.2. Chưa cần tạo role tùy chỉnh

Bài này kiểm tra user có thể đăng nhập và client nhận được token. Quyền truy cập API cần được thiết kế sau với audience, scope, role và chính sách tài nguyên.

User hoặc realm có thể đã có các role mặc định do cấu hình Keycloak cung cấp. Điều đó không có nghĩa người dùng đã có quyền nghiệp vụ như đọc hóa đơn hay duyệt hồ sơ. Không thêm một role tên `admin` như bước mặc định của lab.

## 4. Bước 3: tạo OpenID Connect client

Trong chức năng quản lý client của realm:

1. Chọn tạo client.
2. Chọn giao thức OpenID Connect.
3. Nhập Client ID là `lab-web`.
4. Đặt tên hiển thị nếu muốn, ví dụ `Lab Web Application`.
5. Chuyển sang cấu hình khả năng và địa chỉ của client.

Client ID là định danh ứng dụng trong realm, không phải bí mật. Name hoặc mô tả giúp người vận hành đọc cấu hình nhưng không thay thế Client ID trong request.

### 4.1. Cấu hình các khả năng cần thiết

Tên trường có thể thay đổi theo phiên bản giao diện. Cần đạt các thuộc tính sau:

| Khả năng | Giá trị cho `lab-web` | Mục đích |
| --- | --- | --- |
| Client authentication | Tắt | Ứng dụng trình duyệt không thể giữ client secret như một bí mật |
| Standard Flow | Bật | Cho phép Authorization Code Flow |
| Implicit Flow | Tắt | Không dùng luồng trả token trực tiếp trong phản hồi authorization |
| Direct Access Grants | Tắt | Không đưa mật khẩu người dùng vào ứng dụng để đổi token |
| Service account / Client Credentials | Không dùng cho client này | Luồng có người dùng khác danh tính dịch vụ |
| PKCE | Yêu cầu `S256` bằng thiết lập client hoặc chính sách được hỗ trợ | Ràng buộc việc đổi code với bên đã khởi tạo yêu cầu |

Public client vẫn cần kiểm soát redirect URI, PKCE và các kiểm tra OIDC. Việc không có client secret phù hợp với khả năng của môi trường trình duyệt; nó không phải lý do bỏ qua kiểm tra giao thức.

Không nhúng một client secret vào JavaScript rồi chuyển client thành loại có thể giữ bí mật. Mọi giá trị gửi đến trình duyệt đều có thể bị người dùng hoặc mã chạy trong trình duyệt quan sát.

Nếu thiết kế ứng dụng dùng backend giữ secret, đó là một cấu hình client khác cần được lựa chọn và kiểm tra riêng. Không bật đồng thời mọi luồng để làm cho ví dụ nào cũng chạy.

## 5. Bước 4: khai báo redirect URI và origin chính xác

Cấu hình địa chỉ cho client:

```text
Valid Redirect URI:
https://app.auth-lab.test:3443/callback

Web Origin:
https://app.auth-lab.test:3443
```

Có thể đặt Root URL hoặc Home URL nếu giao diện yêu cầu hoặc kiến trúc cần, nhưng chúng không thay thế danh sách redirect URI được cho phép.

### 5.1. Redirect URI bảo vệ đường nhận authorization code

Keycloak chuyển authorization code về redirect URI sau khi hoàn tất xác thực. Danh sách cho phép cần khớp địa chỉ ứng dụng thực sự kiểm soát.

Không dùng wildcard rộng để bỏ qua lỗi redirect. Đặc biệt, không cho phép các tên miền hoặc đường dẫn không thuộc ứng dụng chỉ vì chúng giúp một công cụ thử nghiệm hoạt động.

Các giá trị sau có thể được xử lý như những địa chỉ khác nhau và cần đối chiếu đúng:

```text
https://app.auth-lab.test:3443/callback
https://app.auth-lab.test:3443/callback/
http://app.auth-lab.test:3443/callback
https://localhost:3443/callback
```

Client phải gửi lại cùng `redirect_uri` phù hợp khi đổi authorization code lấy token.

### 5.2. Web Origin phục vụ quy tắc truy cập của trình duyệt

Origin gồm scheme, hostname và cổng. Trong ví dụ, nó không chứa `/callback`.

Web Origins liên quan đến cách Keycloak xử lý các yêu cầu chéo origin được hỗ trợ, chẳng hạn token request từ ứng dụng trình duyệt. Nó không thay thế redirect URI và không tự cho phép API nghiệp vụ ở một origin khác.

API riêng vẫn phải có cấu hình CORS và xác thực riêng nếu kiến trúc cần gọi trực tiếp từ trình duyệt. CORS cũng không phải cơ chế phân quyền người dùng.

### 5.3. Lưu và đọc lại cấu hình

Sau khi lưu, mở lại `lab-web` và xác nhận:

- Client đang bật.
- Client authentication đang tắt cho ví dụ trình duyệt.
- Standard Flow đang bật.
- PKCE yêu cầu `S256`.
- Redirect URI và Web Origin không bị nhầm với cổng Keycloak.
- Không có wildcard hoặc luồng không dùng được bật để xử lý tạm một lỗi.

## 6. Bước 5: kiểm tra metadata trước khi đăng nhập

Mở discovery URL:

```text
https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
```

Xác nhận issuer và các endpoint thuộc đúng realm. Ví dụ:

```text
issuer:
https://id.auth-lab.test:8443/realms/learning-lab

authorization_endpoint:
https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth

token_endpoint:
https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token
```

Nếu thấy `/realms/master`, hãy sửa URL hoặc biến cấu hình của lab trước khi tiếp tục. Không đổi chính sách của API thành chấp nhận mọi issuer để che lỗi chọn nhầm realm.

## 7. Bước 6: quan sát một lần Authorization Code Flow với PKCE

Có thể dùng thư viện OIDC của ứng dụng hoặc một HTTP client có hỗ trợ Authorization Code và PKCE. Khi dùng công cụ, redirect URI của nó phải đúng với URI đã đăng ký; một callback riêng của công cụ không tự khớp `/callback` của ứng dụng.

Các đoạn JavaScript dưới đây là cách quan sát thủ công giao thức trên origin lab do mình kiểm soát. Chúng tạo yêu cầu, kiểm tra `state` rồi đổi code để xác nhận Keycloak cấp token. Chúng chưa tạo một bộ xác minh ID token đầy đủ và không phải mã đăng nhập sẵn sàng cho sản phẩm.

### 7.1. Tạo transaction và chuyển đến Keycloak

Mở một trang tại `https://app.auth-lab.test:3443` bằng hồ sơ người dùng. Trong môi trường JavaScript của chính trang lab, chạy:

```javascript
const b64url = (bytes) =>
  btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");

const randomValue = () =>
  b64url(crypto.getRandomValues(new Uint8Array(32)));

const verifier = randomValue();
const challengeBytes = await crypto.subtle.digest(
  "SHA-256",
  new TextEncoder().encode(verifier)
);

const transaction = {
  state: randomValue(),
  nonce: randomValue(),
  verifier,
  redirectUri: "https://app.auth-lab.test:3443/callback"
};

sessionStorage.setItem("lab.oauth.transaction", JSON.stringify(transaction));

const authorize = new URL(
  "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth"
);
authorize.search = new URLSearchParams({
  client_id: "lab-web",
  response_type: "code",
  redirect_uri: transaction.redirectUri,
  scope: "openid",
  state: transaction.state,
  nonce: transaction.nonce,
  code_challenge: b64url(new Uint8Array(challengeBytes)),
  code_challenge_method: "S256"
}).toString();

location.assign(authorize.toString());
```

Trình duyệt chuyển đến Keycloak. Đăng nhập bằng `learner01`, hoàn thành đổi mật khẩu hoặc required action nếu được yêu cầu, rồi quan sát trình duyệt trở lại `/callback`.

Các giá trị có mục đích khác nhau:

- `state` liên kết phản hồi với transaction mà client đã tạo.
- `code_verifier` là giá trị bí mật tạm dùng trong bước đổi code.
- `code_challenge` là giá trị dẫn xuất được gửi trong authorization request.
- `nonce` phục vụ liên kết và kiểm tra ID token trong OIDC; thư viện OIDC đầy đủ phải kiểm tra nó theo luồng.

Không sao chép nguyên authorization code hoặc verifier sang nhật ký chia sẻ. Chúng chỉ phục vụ transaction hiện tại và không phải giá trị cấu hình cố định.

### 7.2. Kiểm tra state và đổi code

Tại trang callback cùng origin, quan sát query có phản hồi của Keycloak. Đoạn thử nghiệm tiếp theo có thể chạy trong một khối độc lập:

```javascript
{
  const callback = new URL(location.href);
  const saved = sessionStorage.getItem("lab.oauth.transaction");
  if (!saved) throw new Error("Khong co transaction lab dang cho");

  const tx = JSON.parse(saved);
  if (callback.searchParams.get("state") !== tx.state) {
    throw new Error("State khong khop; dung xu ly phan hoi");
  }
  if (callback.searchParams.has("error")) {
    throw new Error("Keycloak tra ve loi authorization; xem ma loi co kiem soat");
  }

  const code = callback.searchParams.get("code");
  if (!code) throw new Error("Khong co authorization code");

  history.replaceState({}, "", location.pathname);
  sessionStorage.removeItem("lab.oauth.transaction");

  const response = await fetch(
    "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code",
        client_id: "lab-web",
        redirect_uri: tx.redirectUri,
        code,
        code_verifier: tx.verifier
      })
    }
  );

  if (!response.ok) {
    throw new Error(`Token endpoint tra HTTP ${response.status}`);
  }

  const tokens = await response.json();
  globalThis.labTokens = tokens;
  console.table({
    token_type: tokens.token_type,
    expires_in: tokens.expires_in,
    co_access_token: Boolean(tokens.access_token),
    co_id_token: Boolean(tokens.id_token)
  });
}
```

Các token được giữ trong biến bộ nhớ của trang để quan sát lab; đoạn mã không in token nguyên bản và không lưu chúng vào local storage. Sau khi kiểm tra, tải lại trang hoặc xóa biến theo cách phù hợp với phiên thực hành.

Authorization code chỉ được dùng trong transaction và theo hiệu lực mà server cho phép. Nếu đã đổi code hoặc transaction thất bại, bắt đầu một luồng mới thay vì liên tục gửi lại cùng code.

### 7.3. Giới hạn của phép thử thủ công

Nhận được token response qua HTTPS xác nhận phần cấp token của lab đã hoạt động. Để ứng dụng thực sự coi người dùng đã đăng nhập, triển khai OIDC phải kiểm tra ID token theo giao thức, gồm chữ ký, issuer, audience, thời hạn, nonce và các điều kiện liên quan.

Trong ứng dụng thực tế, dùng thư viện OIDC phù hợp và được duy trì để quản lý transaction, callback, xác minh token và phiên. Không biến việc giải mã payload JWT thành một quyết định xác thực.

Access token còn cần được resource server kiểm tra riêng. ID token không được dùng thay access token để gọi API.

## 8. Những gì chưa cần bật trong cấu hình tối thiểu

Một cấu hình dễ hiểu chỉ chứa những khả năng đã có mục đích kiểm thử.

| Chức năng | Khi nào mới bổ sung? |
| --- | --- |
| Role và group nghiệp vụ | Khi đã xác định mô hình phân quyền |
| Audience của API riêng | Khi tích hợp resource server và hợp đồng token |
| Service account | Khi có tiến trình máy gọi máy bằng danh tính dịch vụ |
| Client secret | Khi loại client thực sự có khả năng giữ và sử dụng bí mật |
| SAML | Khi ứng dụng dùng giao thức SAML |
| MFA tùy chỉnh | Khi đã kiểm tra luồng cơ bản và có kế hoạch phục hồi phù hợp |
| Token exchange hoặc ủy quyền qua nhiều dịch vụ | Khi có yêu cầu và chính sách cụ thể |

Ví dụ, bật Client Credentials không giúp public client đăng nhập người dùng. Tạo scope có tên giống một API cũng không tự làm access token có audience và quyền đúng cho API đó.

## 9. Chẩn đoán lỗi của user và client

| Biểu hiện | Điều cần kiểm tra trước |
| --- | --- |
| Không tìm thấy client hoặc client không hợp lệ | Client ID, realm trong endpoint và trạng thái client |
| Redirect URI bị từ chối | Scheme, hostname, cổng, đường dẫn và danh sách đã lưu |
| Luồng yêu cầu client secret | Client authentication hoặc công cụ đang dùng sai loại client |
| Token request báo lỗi PKCE | Verifier của transaction, `S256`, challenge và yêu cầu của client |
| Token request bị trình duyệt chặn CORS | Web Origin có đúng origin của trang gọi không |
| Đăng nhập xong dừng ở trang đổi mật khẩu | Mật khẩu tạm hoặc required action đang chờ |
| User không đăng nhập được | Realm chứa user, trạng thái bật, credential và khóa tạm do chính sách |
| Token request báo code không hợp lệ | Code đã dùng, quá hạn, redirect URI khác hoặc transaction sai |
| `crypto.subtle` không có trong môi trường trình duyệt | Secure context, HTTPS và khả năng hỗ trợ của trình duyệt |
| Trang callback không mở được | Listener, route ứng dụng, TLS và URL đã đăng ký |

Không xử lý lỗi bằng cách bật mọi flow, dùng wildcard redirect hoặc cấp role quản trị rộng. Sửa đúng điểm không khớp rồi chạy lại một transaction mới.

Nếu dùng log để điều tra, ghi mã lỗi, thời gian và mã truy vết phù hợp. Giữ password, authorization code, verifier, cookie và token nguyên bản ngoài log chia sẻ.

## 10. Kiểm tra một vài trường hợp phải bị từ chối

Ngoài luồng thành công, có thể kiểm tra có kiểm soát:

- Dùng redirect URI không nằm trong danh sách: Keycloak phải từ chối theo chính sách.
- Đổi code bằng verifier khác: token request phải thất bại.
- Dùng client ID không có trong realm: yêu cầu không được xử lý như client hợp lệ.
- Tắt user lab rồi thử một luồng đăng nhập mới: người dùng không được xác thực như khi đang bật.
- Gửi một transaction không có state khớp về callback: client phải dừng xử lý phản hồi.

Chỉ thực hiện với đối tượng lab do mình kiểm soát, tránh tạo hàng loạt lần đăng nhập sai khiến việc quan sát bị ảnh hưởng bởi cơ chế chống brute force. Sau các phép thử, khôi phục trạng thái dự định dùng cho bài tiếp theo.

## 11. Tiêu chí hoàn thành

Bài lab đạt khi:

- `learner01` tồn tại trong realm thử nghiệm, đang bật và có credential dùng được.
- Các required actions của user được hiểu và hoàn thành theo thiết kế.
- `lab-web` là OIDC public client với Standard Flow và PKCE `S256`.
- Redirect URI và Web Origin được giới hạn đúng địa chỉ lab.
- Không có client secret được nhúng vào mã trình duyệt.
- Có thể quan sát một luồng authorization code và token response thành công.
- Hiểu rằng kiểm tra ID token và xác minh access token ở API là các trách nhiệm tiếp theo.

Hai đối tượng tối thiểu này tạo một đường đi rõ ràng: người dùng xác thực trong đúng realm, client khởi tạo đúng giao thức và Keycloak cấp token theo cấu hình đã chọn. Từ nền tảng đó, các bài tiếp theo có thể thêm role, group, audience và chính sách truy cập mà vẫn phân biệt được lỗi đăng nhập với lỗi phân quyền.