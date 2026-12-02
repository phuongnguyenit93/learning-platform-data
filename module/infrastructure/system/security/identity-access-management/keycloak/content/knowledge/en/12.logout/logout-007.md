# Xóa token và cookie ở ứng dụng đúng thời điểm

Một luồng đăng xuất có thể gọi đúng endpoint Keycloak nhưng vẫn để người dùng tiếp tục thao tác, hoặc xóa sạch token quá sớm rồi không còn dữ liệu để hoàn tất yêu cầu logout. Vấn đề nằm ở thứ tự xử lý và ranh giới giữa trạng thái ứng dụng, trạng thái trình duyệt và phiên SSO.

Nguyên tắc thực hành là: **chặn việc tiếp tục sử dụng phiên ngay khi bắt đầu đăng xuất; chuẩn bị dữ liệu giao thức cần thiết trước khi loại bỏ nó; sau đó hủy trạng thái xác thực đúng nơi đang quản lý**. Không đợi đến khi trình duyệt quay về từ Keycloak mới bắt đầu bảo vệ phiên cục bộ.

Bài học này thuộc chương Đăng xuất của Keycloak. Các ví dụ áp dụng cho ứng dụng web, SPA và backend ở nhiều ngôn ngữ; không phụ thuộc một framework bảo mật cụ thể.

## 1. Kiểm kê dữ liệu trước khi quyết định xóa

Từ “token” thường bị dùng như một tên gọi chung, nhưng những dữ liệu sau có vai trò khác nhau:

| Dữ liệu | Mục đích | Lưu ý khi logout |
|---|---|---|
| Access token | Gọi API được bảo vệ | Ngừng gửi và xóa bản sao do ứng dụng quản lý |
| Refresh token | Xin token mới | Chặn tác vụ refresh, xóa bản sao; thu hồi nếu chính sách yêu cầu |
| ID token | Mô tả kết quả xác thực OIDC | Có thể cần làm `id_token_hint` khi chuẩn bị yêu cầu logout |
| Cookie phiên ứng dụng | Đưa định danh phiên tới backend | Hủy phiên máy chủ và gửi cookie hết hạn đúng phạm vi |
| Bản ghi phiên phía máy chủ | Quyết định cookie còn được chấp nhận không | Vô hiệu hóa tại nguồn sự thật của ứng dụng |
| Cookie Keycloak | Giúp Keycloak nhận diện trạng thái đăng nhập | Do Keycloak xử lý; ứng dụng không tự xóa cookie khác origin |
| Dữ liệu người dùng trên giao diện | Hiển thị hồ sơ, quyền, tài nguyên đã tải | Dọn để tránh tiếp tục hiển thị hoặc dùng nhầm tài khoản |
| Giao dịch logout | Liên kết yêu cầu logout với callback | Ngắn hạn, tách khỏi phiên đăng nhập vừa bị hủy |

Không phải ứng dụng nào cũng giữ tất cả dữ liệu trong bảng. Với backend-for-frontend, token thường nằm ở backend và trình duyệt chỉ có cookie phiên. Với SPA, token có thể nằm trong bộ nhớ của thư viện OIDC.

Tài liệu JavaScript adapter của Keycloak mô tả access token và refresh token được giữ trong bộ nhớ, không được lưu bền vững; cũng cung cấp `logout()`, `createLogoutUrl()` và `clearToken()` với mục đích khác nhau. Không nên tạo thêm bản sao trong localStorage chỉ để thuận tiện cho logout. [Tài liệu JavaScript adapter Keycloak](https://www.keycloak.org/securing-apps/javascript-adapter).

Trước khi triển khai, hãy lập bản đồ nơi dữ liệu thực sự nằm: thư viện OIDC, kho trạng thái giao diện, cookie, kho phiên backend, cache phía máy chủ hay tác vụ nền. Xóa một trường `accessToken` trong component không tác động đến bản sao ở các nơi khác.

## 2. Xóa bản sao, hủy phiên và thu hồi là ba thao tác riêng

**Xóa bản sao** khiến ứng dụng không còn giữ thông tin xác thực tại vị trí lưu trữ đó. Ví dụ, gán tham chiếu token trong bộ nhớ thành rỗng và bỏ token khỏi kho trạng thái.

**Hủy phiên ứng dụng** khiến cơ chế xác thực của ứng dụng ngừng chấp nhận phiên hiện tại. Nếu backend có kho phiên, cần sửa hoặc xóa bản ghi ở kho đó. Chỉ xóa cookie trên trình duyệt không làm một bản sao cookie đã bị lấy cắp mất hiệu lực ở máy chủ.

**Thu hồi tại máy chủ danh tính** thay đổi hiệu lực thông tin xác thực hoặc phiên theo cơ chế được hỗ trợ. Xóa refresh token khỏi trình duyệt không tương đương gửi yêu cầu thu hồi thành công đến nhà cung cấp danh tính.

Từ đó có ba hệ quả quan trọng:

1. Xóa token ở ứng dụng không tự kết thúc phiên SSO Keycloak.
2. Kết thúc phiên SSO không tự dọn toàn bộ dữ liệu giao diện và cache riêng của ứng dụng.
3. Xóa mọi bản sao mà ứng dụng biết không thể chứng minh rằng bản sao đã bị lộ ở nơi khác cũng bị xóa.

Access token dạng JWT còn có giới hạn riêng: một API chỉ kiểm tra chữ ký và thời hạn có thể tiếp tục chấp nhận token cũ đến khi hết hạn nếu không có thông tin thu hồi bổ sung. Khi yêu cầu nghiệp vụ là “ngừng mọi quyền truy cập ngay”, cần thiết kế cả điểm quyết định truy cập của API, không chỉ hàm xóa token phía client.

## 3. Thứ tự xử lý nên bắt đầu từ một rào chắn logout

Luồng hợp lý có thể được tổ chức thành các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Authenticated
    Authenticated --> LoggingOut: Người dùng yêu cầu logout
    LoggingOut --> LocalSignedOut: Hủy phiên và dọn thông tin cục bộ
    LocalSignedOut --> SSOLogoutPending: Chuyển sang Keycloak nếu cần
    SSOLogoutPending --> SignedOut: Hoàn tất hoặc quay về trang công khai
    SSOLogoutPending --> LocalOnly: Không xác nhận được kết thúc SSO
    LocalOnly --> SignedOut: Xử lý tiếp theo chính sách
```

Tên trạng thái là lựa chọn thiết kế của ứng dụng. Điều cần bảo đảm là từ lúc vào `LoggingOut`, các luồng cũ không được tiếp tục tạo trạng thái đăng nhập mới ngoài ý muốn.

### Bước 1: Ngăn hoạt động có thể làm phiên sống lại

Ngay khi nhận yêu cầu logout hợp lệ:

- Ngừng cho tạo yêu cầu API mới dưới danh tính hiện tại.
- Dừng bộ hẹn giờ tự refresh và các cơ chế thử lại dùng thông tin xác thực.
- Đánh dấu kết quả bất đồng bộ thuộc phiên cũ là không còn được phép cập nhật trạng thái đăng nhập.
- Điều phối các tab hoặc worker có dùng chung trạng thái theo thiết kế ứng dụng.

Không cần chờ phản hồi mạng từ Keycloak mới làm các việc này. Nếu mạng chậm, người dùng đã bấm logout nhưng hệ thống vẫn refresh liên tục thì phiên cục bộ đang được kéo dài trái với ý định của người dùng.

### Bước 2: Chuẩn bị dữ liệu tối thiểu cho luồng logout

Nếu thực hiện OIDC RP-Initiated Logout, ứng dụng có thể cần ID token để gửi `id_token_hint`. Endpoint logout được lấy từ `end_session_endpoint` trong discovery; `post_logout_redirect_uri` cần được đăng ký, còn `state` liên kết lượt quay về với giao dịch logout. [Đặc tả RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Do đó, chuẩn bị request hoặc lời gọi thư viện trong khi dữ liệu cần thiết vẫn còn. Nếu xóa ID token trước rồi mới gọi một API thư viện vốn cần ID token, hành vi có thể khác dự kiến, chẳng hạn mất ngữ cảnh xác định phiên hoặc xuất hiện thêm bước xác nhận.

Chỉ giữ dữ liệu cần cho một giao dịch đang thực hiện. Không giữ toàn bộ phiên đăng nhập và mọi token chỉ vì “có thể cần lại sau logout”.

### Bước 3: Vô hiệu hóa phiên ứng dụng và dọn thông tin xác thực

Ở phía máy chủ, thay đổi nguồn sự thật để phiên cũ không còn được chấp nhận. Ở phía client, xóa các bản sao do ứng dụng quản lý và đưa giao diện về trạng thái chưa đăng nhập.

Nếu chính sách yêu cầu gửi yêu cầu thu hồi thông tin xác thực, phải chuẩn bị dữ liệu cho thao tác đó trước khi quên bản sao cuối cùng. Việc giữ tạm dữ liệu để thực hiện một thao tác cần thiết phải có phạm vi, thời hạn và cơ chế bảo vệ rõ ràng. Lỗi thu hồi không phải lý do khôi phục phiên cục bộ.

### Bước 4: Điều hướng tới Keycloak nếu cần kết thúc SSO

Với luồng dựa trên trình duyệt, đưa trình duyệt tới luồng logout chuẩn đã chọn. Request nền của backend hoặc `fetch()` từ SPA không tự có tác dụng giống một lượt điều hướng có ngữ cảnh cookie tương ứng.

Ứng dụng cần phân biệt “đã logout cục bộ” với “đã xác nhận xong bước logout SSO”. Nếu Keycloak tạm thời không truy cập được, giữ trạng thái cục bộ đã đăng xuất và thông báo kết quả đúng mức đã biết.

### Bước 5: Xử lý callback và dọn dữ liệu giao dịch

Trang nhận callback phải hoạt động khi người dùng chưa đăng nhập. Kiểm tra và tiêu thụ giao dịch logout, dọn dữ liệu tạm theo chính sách và hiển thị trạng thái công khai.

Không tự gọi chức năng đăng nhập chỉ vì không còn token. Quy tắc “không có token thì tự login” dùng chung cho mọi route có thể khiến trang sau logout đưa người dùng trở lại SSO ngay lập tức.

## 4. Luồng backend-for-frontend: hủy phiên trước khi mất người dùng

Giả sử token được giữ tại backend, trình duyệt mang cookie `APP_SESSION`. Người dùng gửi yêu cầu logout đến backend của ứng dụng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant A as Backend ứng dụng
    participant S as Kho phiên
    participant K as Keycloak
    U->>B: Bấm Đăng xuất
    B->>A: POST /logout có bảo vệ CSRF
    A->>A: Chuẩn bị dữ liệu giao thức và giao dịch logout
    A->>S: Vô hiệu hóa phiên hiện tại
    A->>A: Dọn token và trạng thái gắn với phiên
    A-->>B: Set-Cookie hết hạn và 303 tới Keycloak
    B->>K: Điều hướng tới logout endpoint
    K->>K: Xử lý phiên và cookie thuộc Keycloak
    K-->>B: Quay về trang công khai theo luồng logout
```

Trong một phản hồi HTTP, backend có thể vừa gửi `Set-Cookie` làm cookie ứng dụng hết hạn, vừa gửi `Location` để điều hướng. Không cần giữ nguyên phiên ứng dụng cho đến callback mới xóa cookie.

Giả mã phía máy chủ:

```text
POST /logout:
    xác nhận yêu cầu logout hợp lệ và bảo vệ CSRF
    lấy dữ liệu cần thiết từ phiên hiện tại
    chuẩn bị yêu cầu logout theo thư viện OIDC
    tạo giao dịch logout ngắn hạn độc lập với phiên đăng nhập

    vô hiệu hóa bản ghi phiên trong kho dùng chung
    xóa token/cache/tác vụ gắn với phiên

    gửi cookie phiên hết hạn đúng phạm vi
    gửi Cache-Control: no-store
    chuyển hướng tới luồng logout Keycloak
```

Nếu phiên được cache ở nhiều instance, bước vô hiệu hóa phải có hiệu lực theo cam kết của hệ thống. Xóa bản ghi trung tâm nhưng để instance khác tiếp tục tin cache phiên trong thời gian dài sẽ làm thứ tự trên không đạt mục đích.

Một lỗi khác là lưu `state` chỉ trong bản ghi phiên vừa bị xóa. Khi callback quay về, ứng dụng không còn dữ liệu để đối chiếu. Giải pháp là kho giao dịch logout ngắn hạn hoặc một cơ chế tách biệt có bảo vệ phù hợp, không phải giữ nguyên phiên đăng nhập ACTIVE.

## 5. Xóa cookie phải khớp cookie đã tạo

Cookie không chỉ có tên. Việc xóa phải nhắm đúng phạm vi của cookie. RFC 6265 mô tả cách làm hết hạn cookie bằng `Set-Cookie`; tên, Domain và Path phải khớp cookie cần thay thế. Cookie có thuộc tính HttpOnly không được JavaScript truy cập như cookie thông thường. [RFC 6265 về quản lý cookie](https://www.rfc-editor.org/rfc/rfc6265.html).

### Ví dụ cookie host-only

Giả sử ứng dụng tại `https://learn.example.test` tạo cookie:

```http
Set-Cookie: APP_SESSION=session-value; Path=/portal; Secure; HttpOnly; SameSite=Lax
```

Cookie này không có thuộc tính Domain trong lúc tạo. Phản hồi logout từ origin thích hợp có thể gửi:

```http
Set-Cookie: APP_SESSION=; Path=/portal; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Điểm cần quan sát là `Path=/portal`. Nếu logout chỉ gửi một cookie hết hạn cùng tên nhưng `Path=/`, cookie cũ dưới `/portal` có thể vẫn tồn tại.

### Ví dụ cookie có Domain

Nếu thiết kế ban đầu dùng:

```http
Set-Cookie: APP_SESSION=session-value; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

thì thao tác làm hết hạn cần nhắm lại phạm vi Domain và Path tương ứng. Không tự thêm Domain chỉ vì thấy các ứng dụng có chung hậu tố hostname; hãy dùng định nghĩa cookie thật của ứng dụng.

Một trình duyệt có thể có nhiều cookie cùng tên nhưng khác phạm vi. Việc nhìn thấy “APP_SESSION đã rỗng” ở một hàng trong DevTools chưa chứng minh tất cả cookie cùng tên đã bị xử lý. Cần kiểm tra domain, path và cookie thực sự được gửi trong request tiếp theo.

### Những điểm không được suy diễn

- `document.cookie` không liệt kê cookie HttpOnly, nên không nhìn thấy không có nghĩa cookie không tồn tại.
- Xóa cookie ở ứng dụng không xóa cookie đăng nhập của Keycloak trên origin khác.
- Xóa cookie ứng dụng không đồng nghĩa bản ghi phiên phía máy chủ đã mất hiệu lực.
- Cookie có prefix hoặc cơ chế phân vùng riêng cần được xử lý theo cấu hình và quy tắc tương ứng của nó; không tự làm mất những thuộc tính bắt buộc khi gửi header.

Ứng dụng nên dùng cùng một nơi định nghĩa thuộc tính cookie khi tạo và khi làm hết hạn. Việc chép tay tên, path và domain ở nhiều module dễ làm hai thao tác lệch nhau sau khi cấu hình thay đổi.

## 6. SPA: tránh để refresh hoàn tất sau khi đã xóa token

Một lỗi thời điểm phổ biến có trình tự như sau:

```text
T0  Tác vụ refresh bắt đầu
T1  Người dùng bấm logout
T2  Ứng dụng xóa token khỏi kho trạng thái
T3  Phản hồi refresh thành công quay về
T4  Callback lưu token mới, đánh dấu người dùng đã đăng nhập
```

Ở T2, thao tác xóa thực sự đã chạy. Lỗi nằm ở việc một kết quả cũ vẫn có quyền ghi trạng thái mới tại T4.

Có thể dùng một thế hệ xác thực để từ chối kết quả thuộc vòng đời cũ. Ví dụ dưới đây minh họa tầng điều phối của ứng dụng; `requestRefresh()` và `installTokens()` là các hàm giả định, không phải API của Keycloak:

```javascript
let authGeneration = 0;
let authState = "AUTHENTICATED";

async function refreshForCurrentSession() {
  const generationAtStart = authGeneration;
  const nextTokens = await requestRefresh();

  if (
    authState !== "AUTHENTICATED" ||
    generationAtStart !== authGeneration
  ) {
    return;
  }

  installTokens(nextTokens);
}

function enterLogoutBarrier() {
  if (authState !== "AUTHENTICATED") return false;

  authState = "LOGGING_OUT";
  authGeneration += 1;
  stopRefreshTimer();
  stopAuthenticatedRetries();
  return true;
}
```

Sau khi vào rào chắn, ứng dụng chuẩn bị yêu cầu logout theo luồng thư viện hỗ trợ, rồi dọn trạng thái và điều hướng. Đăng nhập mới phải mở một vòng đời xác thực mới theo chính sách rõ ràng.

Nếu SDK tự cập nhật kho token nội bộ trước khi trả kết quả, chỉ kiểm tra thế hệ ở callback ứng dụng chưa đủ. Cần phối hợp với cơ chế logout, hủy hoặc kiểm soát cập nhật của SDK đang dùng. Không sao chép giả mã này rồi giả định nó ngăn được mọi thay đổi trong thư viện.

`AbortController` có thể giúp ngừng chờ một số request nhưng không chứng minh phía máy chủ chưa xử lý request đó. Rào chắn trạng thái vẫn cần thiết để kết quả cũ không khôi phục giao diện hoặc phiên.

Cùng nguyên tắc này áp dụng cho các phản hồi dữ liệu: một request tải hồ sơ bắt đầu trước logout không được điền lại tên, quyền hoặc dữ liệu riêng tư lên màn hình sau logout.

## 7. Dọn dữ liệu giao diện và bộ nhớ theo chủ sở hữu

Sau logout, cần xem xét cả dữ liệu xác thực và dữ liệu riêng tư đã được tải. Những nơi thường bị bỏ sót gồm:

| Nơi lưu | Việc cần xem xét |
|---|---|
| Bộ nhớ thư viện OIDC | Dùng cơ chế dọn trạng thái của thư viện |
| Kho trạng thái giao diện | Bỏ thông tin người dùng, quyền và dữ liệu gắn tài khoản |
| Cache truy vấn | Hủy yêu cầu đang chờ, xóa cache riêng của tài khoản |
| localStorage/sessionStorage | Xóa những khóa do ứng dụng sở hữu nếu đã dùng |
| IndexedDB | Xử lý bản ghi gắn tài khoản hoặc thông tin xác thực theo thiết kế |
| Service worker/cache ứng dụng | Tránh trả dữ liệu riêng của phiên cũ cho phiên mới |
| Kết nối WebSocket hoặc stream | Kết thúc hoặc tái xác thực theo vòng đời phiên |
| Tác vụ nền | Ngừng tác vụ đại diện cho người dùng đã logout |

Không gọi `localStorage.clear()` một cách tùy ý nếu nhiều phần của sản phẩm cùng dùng một origin. Nó có thể xóa cấu hình hoặc dữ liệu của chức năng không thuộc phiên đang logout. Nên có danh sách khóa, namespace và cơ chế dọn do ứng dụng quản lý.

Chỉ xóa cache API ở client cũng chưa đủ nếu backend hoặc proxy trả nội dung riêng tư từ cache không phân biệt người dùng. Chính sách cache cho phản hồi có dữ liệu cá nhân phải phù hợp với cách xác thực, bên cạnh việc dọn trạng thái khi logout.

Dữ liệu đã hiển thị trước đó có thể vẫn xuất hiện khi dùng Back hoặc cơ chế khôi phục trang. Cần xử lý vòng đời trang và chính sách cache thích hợp. Tiêu chí bảo vệ tài nguyên là yêu cầu mới không được dùng phiên cũ, đồng thời giao diện không tiếp tục lộ dữ liệu riêng tư ngoài chính sách sản phẩm.

Việc xóa tham chiếu trong JavaScript không tạo ra bảo đảm ghi đè vật lý bộ nhớ ngay lập tức. Mục tiêu thực tế là ứng dụng và thư viện không còn dùng hoặc giữ thông tin xác thực ngoài vòng đời đã định, đồng thời hạn chế ghi token ra các nơi bền vững hoặc log.

## 8. Nhiều tab: một tab logout không tự dọn mọi tab

Hai tab cùng origin có thể dùng chung một số nơi lưu trữ nhưng có vùng nhớ JavaScript riêng. Xóa token trong bộ nhớ tab A không xóa token đang nằm trong bộ nhớ tab B.

Một cơ chế điều phối có thể gửi sự kiện logout qua kênh phù hợp như BroadcastChannel hoặc thông báo thay đổi trạng thái do ứng dụng thiết kế. Thông báo giữa tab chỉ cần mang tín hiệu và thông tin điều phối tối thiểu, không nên phát token thô.

```text
Tab A:
  vào rào chắn logout
  phát sự kiện logout cho phiên/thế hệ hiện tại
  chuẩn bị và thực hiện luồng logout
  dọn trạng thái của A

Tab B:
  nhận tín hiệu hợp lệ theo mô hình ứng dụng
  tăng thế hệ xác thực cục bộ
  dừng refresh và retry
  dọn trạng thái của B
  chuyển về giao diện chưa đăng nhập
```

Các tab đang ngủ hoặc đã bị trình duyệt tạm dừng có thể xử lý tín hiệu muộn. Vì vậy, khi tab hoạt động lại, cần kiểm tra tình trạng phiên theo cơ chế của ứng dụng, thay vì chỉ tin biến `isLoggedIn` được đặt từ trước.

Cũng cần tránh để mọi tab nhận tín hiệu đều đồng thời khởi tạo logout SSO mới. Một tab có thể điều phối luồng tương tác, các tab khác chỉ thực hiện dọn trạng thái cục bộ. Dù lựa chọn cơ chế nào, thông báo cũ không được hủy nhầm trạng thái của một lần đăng nhập mới ngoài phạm vi thiết kế.

Không dựa vào việc tự đọc cookie nội bộ của Keycloak để đồng bộ. Đó là chi tiết do Keycloak quản lý và không thuộc hợp đồng lưu trữ của ứng dụng.

## 9. Xử lý lỗi mà không phục hồi phiên ngoài ý muốn

### Không liên lạc được với Keycloak

Nếu đã hủy phiên cục bộ nhưng chưa hoàn tất bước SSO, giao diện cần phản ánh đúng phần đã làm được. Có thể hiển thị trạng thái đã logout ứng dụng và cung cấp hành động tiếp tục kết thúc SSO theo chính sách.

Không lấy token từ một bản sao dự phòng rồi cài lại vào kho xác thực chỉ để đưa màn hình về trạng thái trước đó. Người dùng đã bày tỏ ý định kết thúc phiên.

### Backend logout bị lỗi

Nếu trình duyệt không liên lạc được với backend đang giữ phiên, client có thể dọn dữ liệu do nó sở hữu nhưng không được khẳng định phiên máy chủ đã bị hủy. Đặc biệt, JavaScript không có cách tự xóa cookie HttpOnly.

Cần phân biệt lỗi này với lỗi chỉ xảy ra ở bước Keycloak sau khi backend đã hủy phiên thành công. Hai trạng thái có mức hoàn tất khác nhau và cần thông tin quan sát khác nhau.

### Callback không quay về

Người dùng có thể đóng tab ngay sau khi sang Keycloak. Thiết kế tốt không phụ thuộc callback mới bắt đầu vô hiệu hóa phiên ứng dụng. Dữ liệu giao dịch ngắn hạn còn lại phải tự hết hạn hoặc được dọn theo cơ chế vận hành.

### Nhận callback lặp hoặc muộn

Callback lặp không được tạo phiên mới hoặc khôi phục token. Nếu người dùng đã đăng nhập bằng tài khoản khác, một callback logout cũ cũng không được tự ý xóa trạng thái mới chỉ vì nó truy cập cùng một URL.

Cần ràng buộc giao dịch, thời hạn, trạng thái đã tiêu thụ và vòng đời phiên. Cách xử lý cụ thể phụ thuộc giao thức và thư viện, nhưng phải được kiểm thử trong tình huống cạnh tranh.

## 10. Thứ tự nào nên tránh?

| Trình tự hoặc cách làm | Vấn đề | Cách tổ chức phù hợp hơn |
|---|---|---|
| Xóa mọi token rồi mới chuẩn bị yêu cầu logout | Mất dữ liệu giao thức cần thiết | Chuẩn bị request hoặc dùng workflow logout của SDK trước khi loại bỏ dữ liệu cần thiết |
| Gọi logout Keycloak, chờ callback rồi mới hủy phiên ứng dụng | Phiên cục bộ có thể tiếp tục hoạt động khi luồng bị gián đoạn | Hủy phiên cục bộ trước hoặc trong phản hồi bắt đầu điều hướng |
| Xóa token nhưng để refresh chạy | Phản hồi cũ có thể ghi lại token mới | Có rào chắn và kiểm soát vòng đời bất đồng bộ |
| Chỉ xóa cookie trình duyệt | Cookie bị sao chép có thể còn dùng được ở backend | Vô hiệu hóa phiên tại máy chủ |
| Chỉ hủy phiên máy chủ mà không xử lý cookie | Trình duyệt tiếp tục mang định danh cũ và giao diện dễ hiểu sai | Gửi cookie hết hạn đúng phạm vi |
| Dùng JavaScript xóa cookie HttpOnly | Thao tác không đạt mục đích | Để máy chủ sở hữu cookie gửi Set-Cookie thích hợp |
| Xóa cookie Keycloak theo tên dự đoán | Sai origin và phụ thuộc chi tiết nội bộ | Đi qua cơ chế logout của Keycloak |
| Tự login mỗi khi token rỗng | Trang sau logout lập tức đăng nhập lại | Tách route công khai sau logout khỏi luồng yêu cầu đăng nhập |
| Đưa token vào URL nội bộ hoặc log để tiện retry | Tăng nơi lưu thông tin xác thực | Giao dịch tối thiểu, được bảo vệ, ngắn hạn và không log token |

Một điểm thực hành hữu ích là đặt logic hủy phiên và dọn dữ liệu vào một thành phần có chủ sở hữu rõ ràng. Các màn hình có thể gọi nó, nhưng không nên mỗi màn hình tự viết một phiên bản xóa token, cookie và cache khác nhau.

## 11. Kiểm thử đúng các mốc thời gian

Bộ kiểm thử logout cần chủ động làm chậm, ngắt hoặc đảo thứ tự phản hồi. Nếu chỉ thử mạng nhanh trong một tab, nhiều lỗi thứ tự sẽ không xuất hiện.

| Ca kiểm thử | Điều cần quan sát |
|---|---|
| Bấm logout khi không có request đang chạy | Token, phiên, cookie và giao diện chuyển đúng trạng thái |
| Refresh bắt đầu trước logout, hoàn tất sau logout | Không cài lại token và không khôi phục trạng thái đăng nhập |
| API trả dữ liệu sau logout | Không điền lại dữ liệu riêng lên giao diện |
| Đóng tab sau khi sang Keycloak | Phiên ứng dụng đã bị vô hiệu hóa, không chờ callback |
| Keycloak không truy cập được | Giữ kết quả logout cục bộ và phản ánh đúng bước chưa xác nhận |
| Backend không truy cập được | Không khẳng định đã hủy phiên máy chủ chỉ vì client đã dọn màn hình |
| Cookie được tạo với Path khác `/` | Cookie cũ thực sự bị làm hết hạn đúng phạm vi |
| Có hai cookie cùng tên khác phạm vi | Không bỏ sót cookie thực sự được dùng |
| Dùng cookie cũ gửi yêu cầu trực tiếp | Backend từ chối phiên đã hủy |
| Tab B đang có refresh hoặc tác vụ nền | Dừng hoặc bỏ kết quả theo vòng đời logout |
| Tab B hoạt động lại sau khi ngủ | Không chỉ dựa vào trạng thái đăng nhập cũ trong bộ nhớ |
| Logout rồi đăng nhập tài khoản khác | Không hiển thị hồ sơ hoặc dữ liệu cache của tài khoản trước |
| Callback logout cũ quay về sau đăng nhập mới | Không vô tình phục hồi hoặc hủy sai phiên mới |
| Dùng nút Back sau logout | Tài nguyên mới bị bảo vệ đúng và dữ liệu giao diện theo chính sách cache |

Khi xác minh, kết hợp trạng thái trong DevTools với hành vi máy chủ. Cookie biến mất không chứng minh kho phiên đã hủy; kho phiên đã hủy không chứng minh cache giao diện đã sạch; Keycloak ghi sự kiện logout cũng không thay thế hai kiểm tra ấy.

Thời điểm xóa đúng là thời điểm hệ thống đã giữ đủ dữ liệu để hoàn tất giao thức nhưng đã ngăn mọi luồng cũ tiếp tục sử dụng danh tính. Một triển khai nhất quán cần phối hợp rào chắn logout, chuẩn bị request, vô hiệu hóa phiên, dọn token, làm hết hạn cookie và xử lý callback như các bước có trách nhiệm rõ ràng.