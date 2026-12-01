# RP-Initiated Logout và điều kiện redirect sau đăng xuất

Trong một hệ thống dùng Keycloak làm nền tảng quản lý danh tính tập trung, nút **Đăng xuất** phải giải quyết hai việc khác nhau: chấm dứt quyền truy cập trong ứng dụng và yêu cầu chấm dứt phiên đăng nhập tập trung tương ứng. Sau đó, trình duyệt mới có thể trở về một trang đã được cho phép của ứng dụng.

**RP-Initiated Logout** là cơ chế OpenID Connect cho phép ứng dụng chủ động yêu cầu nhà cung cấp danh tính đăng xuất người dùng. Bài học tập trung vào cách tạo yêu cầu này với Keycloak, điều kiện cho phép chuyển hướng sau đăng xuất và cách xử lý phiên ở phía ứng dụng. Các ví dụ dùng HTTP và JavaScript phổ thông, áp dụng cho nhiều nền tảng triển khai.

## 1. Mục tiêu và các thành phần tham gia

Sau bài học, người học có thể:

- Phân biệt đăng xuất cục bộ, đăng xuất phiên SSO và chuyển hướng sau đăng xuất.
- Tạo yêu cầu logout với `id_token_hint`, `client_id`, `post_logout_redirect_uri` và `state`.
- Cấu hình đúng danh sách địa chỉ được phép trở về trong Keycloak.
- Thiết kế trang kết thúc logout và xử lý lỗi mà không làm xuất hiện vòng lặp đăng nhập.
- Kiểm tra logout trong hệ thống nhiều ứng dụng, nhiều realm hoặc nhiều tenant.

Ba vai trò chính:

| Thành phần | Vai trò trong ví dụ |
| --- | --- |
| Relying Party, viết tắt RP | Ứng dụng `learning-web`, nơi người dùng bấm Đăng xuất |
| OpenID Provider, viết tắt OP | Keycloak tại `https://sso.example.test`, realm `training` |
| User Agent | Trình duyệt đang giữ cookie phiên của ứng dụng và của Keycloak |

Trong Keycloak, RP thường được biểu diễn bằng một **OIDC client** trong realm. Trình duyệt có thể đang tham gia cùng một phiên SSO với nhiều client, chẳng hạn ứng dụng học tập, diễn đàn và trang quản trị khóa học.

RP-Initiated Logout thuộc giao thức OIDC. Một ứng dụng SAML dùng cơ chế Single Logout của SAML với các thông điệp và endpoint tương ứng; không chuyển các tham số OIDC trong bài sang một yêu cầu SAML.

## 2. Ba kết quả cần kiểm tra riêng

### 2.1. Phiên của ứng dụng đã kết thúc

Ứng dụng ngừng chấp nhận cookie phiên hiện tại, xóa thông tin xác thực đang giữ ở phía trình duyệt và dừng các tác vụ tự động làm mới token. Với ứng dụng có backend, chỉ xóa cookie trên trình duyệt là chưa đủ nếu bản ghi phiên trên server vẫn còn hiệu lực.

Nếu chỉ thực hiện bước này trong khi phiên SSO còn tồn tại, lần truy cập trang được bảo vệ tiếp theo có thể đưa trình duyệt tới Keycloak rồi quay lại trong trạng thái đã đăng nhập, không cần nhập lại mật khẩu.

### 2.2. Phiên SSO tương ứng tại Keycloak đã kết thúc

Keycloak xử lý yêu cầu đăng xuất của phiên mà yêu cầu đang nhắm tới. Đây không phải lời hứa rằng mọi phiên của cùng tài khoản trên mọi thiết bị đều bị xóa. Chức năng “đăng xuất khỏi tất cả thiết bị” cần thiết kế và quyền quản trị riêng.

Các ứng dụng khác có thể giữ phiên riêng. Việc chúng cập nhật trạng thái phụ thuộc tích hợp thông báo logout, cơ chế kiểm tra phiên và cách chúng kiểm tra token. Trong thiết kế kiểm thử, phải quan sát trực tiếp trạng thái của từng ứng dụng quan trọng.

### 2.3. Trình duyệt được đưa về đúng trang

`post_logout_redirect_uri` chỉ định nơi ứng dụng muốn trình duyệt trở về sau logout. Nó không thay thế việc xóa phiên cục bộ và không phải địa chỉ để Keycloak gọi webhook.

Ví dụ trang kết thúc:

```text
https://learn.example.test/auth/logged-out
```

Trang này nên truy cập được khi người dùng chưa đăng nhập. Nếu nó bắt buộc xác thực ngay khi tải trang, thao tác logout có thể kết thúc bằng một luồng đăng nhập mới.

## 3. Lấy logout endpoint từ discovery

Endpoint discovery của realm ví dụ:

```http
GET /realms/training/.well-known/openid-configuration HTTP/1.1
Host: sso.example.test
```

Ứng dụng đọc trường `end_session_endpoint`. Một phần phản hồi minh họa:

```json
{
  "issuer": "https://sso.example.test/realms/training",
  "end_session_endpoint": "https://sso.example.test/realms/training/protocol/openid-connect/logout"
}
```

Cần sử dụng issuer đã được cấu hình tin cậy cho ứng dụng, rồi lấy metadata từ issuer đó. Không nhận một issuer hay logout endpoint tùy ý từ query string do người dùng truyền vào. Với Keycloak đứng sau reverse proxy, địa chỉ công khai, scheme và đường dẫn có thể khác địa chỉ nội bộ của tiến trình server. Discovery giúp tránh gắn cứng một đường dẫn suy đoán. [Tài liệu các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Yêu cầu logout dựa trên trình duyệt cần điều hướng trình duyệt tới endpoint này. Một lệnh `fetch()` gọi ngầm không tương đương điều hướng toàn trang: nó không cung cấp cùng trải nghiệm xác nhận, cookie và chuyển hướng cuối cùng cho người dùng.

## 4. Ý nghĩa các tham số và cách phối hợp

| Tham số | Cách dùng trong thiết kế |
| --- | --- |
| `id_token_hint` | ID Token Keycloak đã cấp cho chính client và phiên cần logout; giúp nhận diện ngữ cảnh |
| `client_id` | Định danh client; hữu ích khi không còn ID Token để gửi |
| `post_logout_redirect_uri` | Địa chỉ quay về sau logout, phải nằm trong danh sách đã đăng ký của client được nhận diện |
| `state` | Giá trị ngẫu nhiên để liên kết yêu cầu với lần trở về tương ứng |
| `ui_locales` | Gợi ý ngôn ngữ giao diện nếu cần; không ảnh hưởng quyền được redirect |

Không dùng access token hoặc refresh token thay cho `id_token_hint`. Một JWT bất kỳ có thể giải mã được không đồng nghĩa nó là ID Token phù hợp.

Nếu gửi cả `client_id` lẫn `id_token_hint`, hai giá trị phải chỉ cùng một client. `client_id` là định danh công khai, không phải bằng chứng sở hữu client hay bằng chứng người dùng đã đồng ý logout. Một ID Token không hợp lệ cũng không trở nên hợp lệ chỉ vì thêm `client_id` đúng.

Chuẩn khuyến nghị dùng `id_token_hint`; khi thiếu hoặc không khớp phiên hiện tại, OP phải có bước xác nhận phù hợp. `state` được trả lại trong redirect để RP đối chiếu giao dịch. [Đặc tả OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

### 4.1. Không xóa ID Token trước khi chuẩn bị yêu cầu

Một lỗi triển khai thường gặp là xóa toàn bộ trạng thái đăng nhập rồi mới tìm ID Token để tạo URL logout. Lúc đó ứng dụng mất dữ liệu cần thiết để gửi hint.

Trình tự thiết kế hợp lý:

1. Lấy ID Token từ ngữ cảnh đăng nhập đang được ứng dụng quản lý.
2. Tạo yêu cầu logout và dữ liệu giao dịch cần dùng sau khi quay về.
3. Vô hiệu hóa phiên cục bộ, dừng làm mới token và xóa token khỏi bộ nhớ ứng dụng.
4. Điều hướng trình duyệt sang Keycloak.

Không giữ lại phiên đã xác thực chỉ để chờ callback. Nếu người dùng đóng tab ở bước 4, phiên cục bộ vẫn cần ở trạng thái đã đăng xuất.

### 4.2. Không tự xem `exp` là toàn bộ quyết định logout

Đừng dùng chính sách “ID Token hết hạn thì luôn bỏ hint” như một quy tắc giao thức. Logout có cách xem xét ngữ cảnh phiên riêng; khả năng chấp nhận hint còn phụ thuộc issuer, client, phiên và triển khai OP. Ngược lại, ứng dụng cũng không được giả định mọi ID Token cũ đều được chấp nhận. Khi kiểm thử, cần có trường hợp hint hết hạn, phiên đã hết hạn và hint thuộc phiên khác.

## 5. Điều kiện để redirect sau đăng xuất

Trong Keycloak, khi gửi `post_logout_redirect_uri`, cần gửi ít nhất `client_id` hoặc `id_token_hint` để nhận diện client. Địa chỉ quay về phải phù hợp với **Valid Post Logout Redirect URIs** của client đó. Nếu có tùy chọn **Logout confirmation** và đang bật, Keycloak có thể hiển thị trang đã đăng xuất kèm nút tiếp tục thay vì tự động redirect. [Hướng dẫn quản trị Keycloak về OIDC logout](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc-logout).

Một cách rà soát yêu cầu là đi qua từng câu hỏi sau:

| Câu hỏi | Ví dụ cần kiểm tra |
| --- | --- |
| Đã tới đúng realm chưa? | Token được cấp bởi realm `training`, yêu cầu cũng tới realm này |
| Client có được nhận diện không? | `learning-web` tồn tại trong realm được gọi |
| Hint có nhất quán không? | ID Token của `learning-web`, không phải của `forum-web` |
| Có yêu cầu địa chỉ quay về không? | Có tham số `post_logout_redirect_uri` đúng tên |
| Địa chỉ đó đã được cho phép chưa? | Khớp địa chỉ cụ thể đã đăng ký cho logout |
| Có bước xác nhận nào không? | Người dùng còn phải đồng ý logout hoặc bấm tiếp tục |
| Trang đích có tự chuyển tiếp tiếp không? | RP phải kiểm soát cả chuyển hướng sau khi trở về |

Không xem bảng này là danh sách mã lỗi nội bộ của Keycloak. Nó là thứ tự điều tra giúp tìm nơi sai trong một luồng cụ thể.

### 5.1. Phân biệt ba loại cấu hình dễ nhầm

| Cấu hình | Mục đích |
| --- | --- |
| Valid Redirect URIs | Kiểm soát các địa chỉ callback của luồng đăng nhập |
| Valid Post Logout Redirect URIs | Kiểm soát địa chỉ trở về được yêu cầu sau logout |
| Web Origins | Phục vụ các ràng buộc truy cập liên quan origin/CORS của client; không thay thế allowlist logout |

Thiết kế nên khai báo rõ địa chỉ logout cần dùng, kể cả khi một phiên bản hoặc cấu hình hỗ trợ dùng lại danh sách redirect khác. Đừng sửa Web Origins thành `*` để chữa lỗi địa chỉ quay về bị từ chối.

### 5.2. Đăng ký địa chỉ cụ thể

Với client `learning-web` trong realm `training`, cấu hình địa chỉ sau ở trường dành cho logout:

```text
https://learn.example.test/auth/logged-out
```

Sau đó request cũng dùng đúng giá trị ấy. Dùng URL tuyệt đối, HTTPS và một endpoint ổn định là lựa chọn dễ kiểm soát.

Trong bài này, các ví dụ giả định allowlist chỉ chứa URL cụ thể, không có wildcard:

| Địa chỉ được gửi | Đánh giá thiết kế |
| --- | --- |
| `https://learn.example.test/auth/logged-out` | Đúng địa chỉ đã chọn |
| `https://learn.example.test/auth/logged-out/` | Có thêm dấu `/`; không tự coi là cùng giá trị |
| `http://learn.example.test/auth/logged-out` | Khác scheme và hạ mức bảo vệ đường truyền |
| `https://learn.example.test:8443/auth/logged-out` | Khác cổng |
| `https://learn.example.test/auth/logged-out?next=/courses` | Có thêm query; tránh phụ thuộc việc server bỏ qua hay chuẩn hóa query |
| `https://other.example.test/auth/logged-out` | Khác host |

Chuẩn OIDC yêu cầu địa chỉ quay về khớp giá trị đã đăng ký. Keycloak có các tùy chọn matching theo cấu hình và phiên bản; để tránh lệ thuộc vào các ngoại lệ đó, ứng dụng nên phát ra đúng một URL cố định đã đăng ký. Không mở rộng allowlist chỉ để che một lỗi nối chuỗi hoặc sai scheme ở reverse proxy.

### 5.3. Hai thời điểm xuất hiện giao diện xác nhận

Cần phân biệt:

- **Trước khi kết thúc phiên:** Keycloak yêu cầu người dùng xác nhận ý định đăng xuất, thường liên quan việc thiếu hint phù hợp.
- **Sau khi kết thúc phiên:** một cấu hình có thể hiển thị trang thông báo đã đăng xuất và đường dẫn tiếp tục.

Hai trường hợp có thể cùng khiến người dùng nói “tôi chưa được đưa về ứng dụng”, nhưng trạng thái phiên khác nhau. Hãy quan sát nội dung trang và trạng thái phiên thay vì chỉ dựa vào việc có hay không có HTTP redirect ngay lập tức. Vị trí, tên tùy chọn và giao diện cần được đối chiếu với bản Keycloak thực tế đang chạy.

## 6. Luồng HTTP hoàn chỉnh

Ví dụ yêu cầu minh họa, giá trị ID Token đã được thay bằng ký hiệu:

```http
GET /realms/training/protocol/openid-connect/logout?client_id=learning-web&id_token_hint=ID_TOKEN_DA_MA_HOA_URL&post_logout_redirect_uri=https%3A%2F%2Flearn.example.test%2Fauth%2Flogged-out&state=GIA_TRI_NGAU_NHIEN HTTP/1.1
Host: sso.example.test
```

Không chép nguyên placeholder vào môi trường thật. `post_logout_redirect_uri` là một URL nằm bên trong query của URL khác, nên phải mã hóa đúng một lần.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant RP as Ứng dụng
    participant KC as Keycloak
    U->>B: Bấm Đăng xuất
    B->>RP: Yêu cầu logout cục bộ
    RP->>RP: Chuẩn bị hint và giao dịch state
    RP->>RP: Vô hiệu hóa phiên cục bộ
    RP-->>B: Điều hướng tới logout endpoint
    B->>KC: Gửi yêu cầu RP-Initiated Logout
    opt Cần xác nhận ý định
        KC-->>B: Hiển thị trang xác nhận
        U->>B: Đồng ý đăng xuất
        B->>KC: Tiếp tục logout
    end
    KC->>KC: Xử lý phiên và thông báo logout đã cấu hình
    KC-->>B: Redirect hoặc trang có nút tiếp tục
    B->>RP: GET /auth/logged-out?state=...
    RP->>RP: Đối chiếu và tiêu thụ state
    RP-->>B: Trang công khai sau đăng xuất
```

Sơ đồ thể hiện trường hợp hoàn tất bình thường. Nếu người dùng hủy xác nhận, đóng tab hoặc mất mạng, phần quay về có thể không xảy ra. Vì vậy, callback không được là nơi duy nhất vô hiệu hóa phiên cục bộ.

## 7. Ví dụ JavaScript xây dựng URL an toàn

Ví dụ dưới đây dùng cấu hình do ứng dụng kiểm soát. `endSessionEndpoint` được lấy từ discovery của issuer tin cậy; `idToken` là ID Token đang có trong bộ nhớ. Hàm `clearLocalAuthentication()` là chỗ nối vào cơ chế dọn phiên thực tế của ứng dụng, không phải API của Keycloak.

```javascript
async function beginLogout({ endSessionEndpoint, clientId, idToken }) {
  const callbackUrl = 'https://learn.example.test/auth/logged-out';
  const transactionKey = 'learning.logout.transaction';

  const randomBytes = crypto.getRandomValues(new Uint8Array(32));
  const state = Array.from(randomBytes, byte =>
    byte.toString(16).padStart(2, '0')
  ).join('');

  const logoutUrl = new URL(endSessionEndpoint);
  logoutUrl.searchParams.set('client_id', clientId);
  logoutUrl.searchParams.set('post_logout_redirect_uri', callbackUrl);
  logoutUrl.searchParams.set('state', state);

  if (idToken) {
    logoutUrl.searchParams.set('id_token_hint', idToken);
  }

  // Chỉ lưu dữ liệu giao dịch; không lưu ID Token vào sessionStorage.
  sessionStorage.setItem(transactionKey, JSON.stringify({
    state,
    expiresAt: Date.now() + 5 * 60 * 1000
  }));

  // Hàm của ứng dụng: dừng refresh và xóa dữ liệu xác thực.
  // Hàm này cần giữ lại mục giao dịch logout vừa tạo.
  await clearLocalAuthentication();

  window.location.assign(logoutUrl.toString());
}
```

`URL` và `URLSearchParams` xử lý mã hóa query giúp tránh lỗi ghép bằng `&` thủ công. Nếu xóa phiên cục bộ thất bại, ứng dụng cần thông báo hoặc thực hiện đường xử lý lỗi đã thiết kế; không hiển thị thông báo đã hoàn tất toàn bộ logout khi chưa làm được việc đó.

`sessionStorage` trong ví dụ dùng để liên kết giao dịch trong cùng tab. Đây không phải hướng dẫn lưu token ở đó. Với ứng dụng có backend, có thể lưu giao dịch logout ở server và dùng cookie giao dịch ngắn hạn, tách khỏi cookie phiên đã xác thực. Cookie giao dịch cần cấu hình để có thể được gửi ở lần điều hướng quay về theo mô hình triển khai.

Nếu dùng `keycloak-js`, thư viện có API điều hướng logout:

```javascript
await keycloak.logout({
  redirectUri: 'https://learn.example.test/auth/logged-out'
});
```

Tên option của thư viện là `redirectUri`; tham số giao thức dùng cho đích sau logout là `post_logout_redirect_uri`. Không suy ra rằng cần gửi tham số legacy `redirect_uri` tới logout endpoint từ tên option này. Tránh tự xóa token của adapter trước khi gọi API logout của nó. [Tài liệu API của Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

## 8. Thiết kế endpoint quay về và kiểm tra state

Trang `/auth/logged-out` là một điểm kết thúc công khai. Nó có thể hiển thị “Đã kết thúc phiên trên ứng dụng” cùng nút **Đăng nhập lại** do người dùng chủ động bấm.

Mã dưới đây minh họa đối chiếu giao dịch trong cùng tab:

```javascript
function consumeLogoutTransaction() {
  const key = 'learning.logout.transaction';
  const raw = sessionStorage.getItem(key);
  const callback = new URL(window.location.href);
  const states = callback.searchParams.getAll('state');

  sessionStorage.removeItem(key);

  let expected = null;
  try {
    expected = raw ? JSON.parse(raw) : null;
  } catch {
    return false;
  }

  const matched = Boolean(
    expected &&
    typeof expected.state === 'string' &&
    Number.isFinite(expected.expiresAt) &&
    expected.expiresAt > Date.now() &&
    states.length === 1 &&
    states[0] === expected.state
  );

  // Dọn tham số giao dịch khỏi thanh địa chỉ sau khi xử lý.
  callback.searchParams.delete('state');
  history.replaceState(null, '', callback.pathname + callback.search);

  return matched;
}
```

Nếu `state` không khớp hoặc đã hết hạn, không thực hiện hành động hậu logout có đặc quyền và không sử dụng tham số trả về để chọn một URL tùy ý. Có thể hiển thị trang công khai thông thường với thông báo trung tính. Người dùng mở trực tiếp trang này không nên bị báo rằng hệ thống đã chứng minh logout tập trung thành công.

`state` liên kết một lần điều hướng với giao dịch do RP tạo. Nó không phải chứng thư rằng mọi ứng dụng đã hủy phiên, mọi access token đã bị vô hiệu hóa hoặc mọi IdP liên kết đều đã logout. Endpoint quay về cũng không phải nơi khôi phục phiên đăng nhập cũ.

Với backend, endpoint khởi động logout có thể là một POST nội bộ được bảo vệ CSRF. Sau khi chuẩn bị giao dịch và hủy phiên ứng dụng, backend trả một redirect cho trình duyệt tới Keycloak. Không truyền `client_secret` qua URL trình duyệt, kể cả khi client là confidential.

## 9. Bảo vệ địa chỉ quay về trong hệ thống đa tenant

Giả sử có hai tenant:

```text
Tenant A: https://tenant-a.example.test/auth/logged-out
Tenant B: https://tenant-b.example.test/auth/logged-out
```

Ứng dụng nên lấy tenant, realm, client và callback từ ngữ cảnh cấu hình đáng tin cậy của phiên đang logout. Một bản ghi cấu hình có thể ghép chúng thành một đơn vị:

```json
{
  "tenant": "tenant-a",
  "issuer": "https://sso.example.test/realms/tenant-a",
  "clientId": "learning-web",
  "postLogoutRedirectUri": "https://tenant-a.example.test/auth/logged-out"
}
```

Đây là ví dụ cấu hình của ứng dụng, không phải định dạng import client của Keycloak.

Thiết kế cần phòng các lỗi sau:

- Dùng ID Token của realm A nhưng gửi logout tới realm B.
- Lấy `client_id` đúng nhưng callback thuộc một ứng dụng hoặc tenant khác.
- Ghép callback từ `Host` hoặc forwarded header chưa được proxy tin cậy kiểm soát.
- Đăng ký một wildcard quá rộng bao gồm host không còn được tổ chức quản lý.
- Cho phép trang kết thúc logout tiếp tục chuyển tới `next=https://...` mà không kiểm tra.

Nếu cần nhớ nơi người dùng sẽ đi sau logout, hãy lưu một mã lựa chọn hoặc đường dẫn nội bộ đã kiểm tra trong giao dịch của RP. Không cần mở rộng callback được đăng ký thành hàng trăm URL tùy ý. Ví dụ, callback vẫn là `/auth/logged-out`, còn RP chỉ cho phép nút tiếp tục tới `/` hoặc `/catalog`.

## 10. Token, ứng dụng khác và IdP liên kết

Logout phải được kiểm thử cùng cơ chế xác thực API. Một API xác minh JWT ngoại tuyến có thể tiếp tục chấp nhận access token chưa hết hạn nếu nó không kiểm tra trạng thái phiên hoặc cơ chế thu hồi bổ sung. Chuyển trình duyệt về trang đã đăng xuất không tự thay đổi cách API đó xác minh token.

Với hệ thống có yêu cầu ngừng truy cập nhanh, nhóm thiết kế cần xác định rõ độ trễ chấp nhận được, tuổi thọ token và cơ chế kiểm tra trạng thái phù hợp. Không kết luận “logout hỏng” chỉ từ một request API dùng token cũ mà chưa xem chính sách xác minh API.

Tương tự, nếu Keycloak làm broker tới một IdP khác, khả năng kết thúc phiên upstream phụ thuộc giao thức và cấu hình liên kết. Một lần đăng nhập mới không hỏi mật khẩu có thể do phiên upstream còn tồn tại, ngay cả khi phiên Keycloak trước đó đã kết thúc. Cần quan sát riêng các tầng thay vì mở rộng allowlist redirect để sửa một vấn đề phiên.

Bài này không thay thế cấu hình front-channel hay back-channel logout cho các RP khác. Những cơ chế đó giải quyết việc lan truyền thông báo và chấm dứt phiên tại các ứng dụng liên quan; chúng có điểm tích hợp và điều kiện hoạt động riêng.

## 11. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Nguyên nhân nên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Keycloak từ chối redirect | Thiếu cả hint và client; sai client hoặc callback | Kiểm tra query thực tế và allowlist của đúng client |
| Địa chỉ trông giống nhau nhưng vẫn lỗi | Scheme, port, dấu `/`, path hoặc mã hóa không đúng | So sánh URL đã giải mã một lần với giá trị cấu hình |
| Không tự quay về nhưng trang nói đã logout | Trang thông báo sau logout đang được bật | Xem tùy chọn xác nhận và nút tiếp tục |
| Người dùng phải xác nhận | Không có hint phù hợp hoặc ngữ cảnh phiên cần xác nhận | Giữ đúng ID Token khi chuẩn bị yêu cầu; không bỏ qua cơ chế bằng tham số tự chế |
| Vừa logout đã được đưa về trang login | Callback hoặc layout tự chạy luồng bắt buộc đăng nhập | Dùng trang công khai và chỉ đăng nhập khi người dùng chủ động |
| Chỉ logout ở ứng dụng hiện tại | Chỉ dọn phiên RP hoặc chưa tới đúng endpoint Keycloak | Theo dõi điều hướng toàn trang và phiên SSO |
| Ứng dụng khác vẫn hiển thị người dùng | Phiên riêng chưa được cập nhật hoặc dữ liệu UI đã cache | Kiểm tra thông báo logout và thử request được bảo vệ |
| Lỗi sau khi thay reverse proxy | Discovery hoặc URL công khai không đúng scheme/host | Kiểm tra cấu hình hostname/proxy và giá trị metadata công khai |
| Callback có state không khớp | Sai tab, giao dịch bị xóa hoặc callback được gọi trực tiếp | Không coi là hoàn tất giao dịch hợp lệ; giữ ứng dụng ở trạng thái chưa xác thực |

Khi điều tra, ghi realm, client, loại lỗi, thời điểm và mã giao dịch nội bộ nếu có. Tránh ghi nguyên URL logout vào access log hoặc hệ thống phân tích vì URL có thể chứa ID Token. ID Token cũng có thể chứa thông tin cá nhân. Cần cân nhắc bộ lọc log, chính sách referrer và việc dùng form POST theo khả năng thư viện/OP khi mô hình triển khai phù hợp.

Không gửi token thật vào ticket công khai hay ảnh chụp màn hình để minh họa. Dùng dữ liệu đã che và giữ nguyên cấu trúc tham số cần chẩn đoán.

## 12. Bài thực hành và ma trận kiểm thử

### 12.1. Thiết lập

Dùng một môi trường thử nghiệm có realm `training`, client `learning-web`, ứng dụng tại `https://learn.example.test` và callback công khai `/auth/logged-out`.

1. Đăng ký đúng URL callback logout ở client.
2. Đăng nhập vào ứng dụng bằng OIDC và giữ ID Token theo cơ chế an toàn của ứng dụng.
3. Bấm Đăng xuất; quan sát ứng dụng dọn phiên trước khi điều hướng đi.
4. Theo dõi yêu cầu tới Keycloak bằng công cụ mạng của trình duyệt.
5. Hoàn thành bước xác nhận nếu có và kiểm tra trang quay về.
6. Mở lại tài nguyên được bảo vệ của ứng dụng bằng request mới.
7. Kiểm tra lại phiên SSO và một ứng dụng thứ hai nếu có.

Không dùng việc trang cũ còn xuất hiện khi bấm Back làm bằng chứng duy nhất. Nội dung có thể đến từ lịch sử hoặc cache. Cần thử một thao tác mới đòi hỏi xác thực, đồng thời kiểm tra cách cache dữ liệu nhạy cảm của ứng dụng.

### 12.2. Các ca cần có

| Ca | Biến thể | Điều cần xác minh |
| --- | --- | --- |
| A | Hint đúng, client đúng, callback đã đăng ký | Luồng hoàn tất; state khớp; RP không còn xác thực |
| B | Chỉ có client và callback | Client được nhận diện; xử lý xác nhận phù hợp trước khi tiếp tục |
| C | Callback có nhưng thiếu hint và client | Không chuyển hướng tới URL tùy ý |
| D | Hint thuộc client khác với `client_id` | Không bỏ qua sự bất nhất để redirect |
| E | Callback ngoài allowlist | Trình duyệt không bị chuyển tới host ngoài phạm vi |
| F | Hint hết hạn hoặc phiên đã hết hạn | Ghi nhận hành vi đúng phiên bản; RP không khôi phục phiên cũ |
| G | Người dùng hủy xác nhận hoặc đóng tab | Phiên cục bộ đã được xử lý theo thiết kế; không giả định có callback |
| H | Callback có state giả hoặc lặp lại | Giao dịch không được công nhận nhiều lần |
| I | Trang thông báo sau logout được bật | Người dùng có thể tiếp tục tới URL đã được kiểm tra |
| J | Hai ứng dụng dùng chung SSO | Kiểm tra độc lập phiên và truy cập được bảo vệ ở từng ứng dụng |
| K | Người dùng đăng nhập qua IdP upstream | Phân biệt phiên Keycloak với phiên của upstream |
| L | Tenant A cố dùng callback tenant B | Không trộn cấu hình realm, client và địa chỉ quay về |

Kết quả kiểm thử nên ghi phiên bản Keycloak, cấu hình client có liên quan, đường đi của trình duyệt và trạng thái phiên trước/sau. Các thông tin này giúp phân biệt sai cấu hình redirect, hành vi xác nhận theo phiên bản và lỗi đồng bộ phiên giữa ứng dụng.

## 13. Các nguyên tắc cần ghi nhớ

- Tạo yêu cầu logout từ đúng ngữ cảnh realm, client và phiên đang sử dụng.
- Chuẩn bị hint và giao dịch trước khi xóa thông tin xác thực cục bộ.
- Dùng `post_logout_redirect_uri` cố định đã đăng ký; không lấy URL tùy ý từ đầu vào người dùng.
- Dùng `state` để đối chiếu lần trở về và tiêu thụ giao dịch một lần.
- Giữ trang sau logout ở chế độ công khai, tránh tự khởi động đăng nhập lại.
- Đánh giá riêng phiên RP, phiên SSO, phiên upstream và khả năng tiếp tục dùng token tại API.

Một luồng logout đáng tin cậy có điểm khởi đầu rõ ràng ở ứng dụng, cấu hình đích quay về chặt chẽ tại Keycloak và hành vi kết thúc phiên có thể kiểm chứng ở từng thành phần tham gia.