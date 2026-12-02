# Yêu cầu đang chạy hoặc làm mới token sau thao tác đăng xuất

Người dùng vừa bấm **Đăng xuất**, nhưng một request lấy dữ liệu vẫn trả về, hoặc một request làm mới token hoàn tất sau đó. Nếu ứng dụng xử lý các phản hồi như lúc còn đăng nhập, thông tin cá nhân có thể xuất hiện lại trên giao diện, token có thể được ghi trở lại bộ nhớ và ứng dụng trông như đã tự đăng nhập lại.

Đây là vấn đề thứ tự xử lý giữa nhiều tác vụ bất đồng bộ. Để giải quyết, cần phối hợp trạng thái ứng dụng, vòng đời token, phiên tại Keycloak và cách API xử lý các công việc đã nhận. Không có một lệnh xóa token ở trình duyệt nào tự động dừng mọi việc đang diễn ra trên server.

Bài học áp dụng cho các ứng dụng dùng Keycloak làm nền tảng quản lý danh tính tập trung. Các ví dụ dùng JavaScript, HTTP và pseudocode để mô tả cơ chế chung, không phụ thuộc một framework backend.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao request hoặc refresh có thể hoàn tất sau khi người dùng bắt đầu logout.
- Phân biệt hủy việc chờ phản hồi, loại bỏ kết quả cũ và hủy một thao tác nghiệp vụ trên server.
- Chặn request mới, refresh tự động và retry sau khi logout bắt đầu.
- Dùng phiên bản ngữ cảnh xác thực để từ chối phản hồi thuộc phiên cũ.
- Xử lý an toàn refresh đồng thời và cập nhật token ở backend có phiên.
- Thiết kế kiểm thử có chủ đích cho các thứ tự logout, refresh và phản hồi API.

## 2. Logout có nhiều mốc thời gian

Giả sử ứng dụng dùng:

- Access token để gọi API.
- Refresh token để xin access token mới.
- Phiên SSO tại Keycloak.
- Trạng thái đăng nhập và dữ liệu người dùng trong bộ nhớ ứng dụng.

Khi bấm logout, các mốc sau không nhất thiết trùng nhau:

| Mốc | Ý nghĩa |
| --- | --- |
| L1 | Người dùng bày tỏ ý định logout |
| L2 | Ứng dụng chặn tác vụ có xác thực mới và xóa trạng thái cục bộ |
| L3 | Keycloak tiếp nhận yêu cầu logout |
| L4 | Keycloak xử lý chấm dứt phiên trong phạm vi được yêu cầu |
| L5 | Các ứng dụng liên quan cập nhật phiên cục bộ của chúng |
| L6 | Một request đã gửi trước L1 trả về trình duyệt |

Một thiết kế tốt đặt L2 ngay khi bắt đầu xử lý ý định logout, sau khi đã chuẩn bị dữ liệu cần thiết cho yêu cầu logout. Không chờ đến khi Keycloak chuyển hướng về mới chặn refresh ở ứng dụng.

Mốc L6 có thể xuất hiện trước hoặc sau L4. Việc người dùng nhìn thấy giao diện đã đăng xuất không chứng minh mọi request trước đó đã dừng chạy.

## 3. Ba cuộc đua thường gặp

### 3.1. Phản hồi dữ liệu đến muộn

```text
10:00:00.000  Gửi GET /api/me bằng token của người dùng A
10:00:00.100  Người dùng bấm Đăng xuất
10:00:00.120  Giao diện xóa tên và ảnh đại diện
10:00:00.400  GET /api/me trả về thành công
10:00:00.410  Callback cũ ghi lại tên và ảnh vào giao diện
```

Lỗi nằm ở việc callback chỉ kiểm tra `response.ok`, không kiểm tra phản hồi còn thuộc ngữ cảnh đăng nhập hiện tại hay không.

Nếu người dùng B đã đăng nhập vào cùng ứng dụng trước khi phản hồi của A đến, hậu quả còn nghiêm trọng hơn: dữ liệu của A có thể xuất hiện trong phiên giao diện của B.

### 3.2. Refresh thành công sau khi ứng dụng đã xóa token

```text
10:00:00.000  Bộ hẹn giờ bắt đầu refresh bằng R1
10:00:00.050  Người dùng bấm Đăng xuất
10:00:00.060  Ứng dụng xóa access token và refresh token
10:00:00.200  Refresh trả về access token A2 và có thể có refresh token R2
10:00:00.210  Callback refresh ghi A2/R2 trở lại bộ nhớ
```

Xóa token một lần không đủ nếu vẫn còn một tác vụ có quyền ghi token trở lại sau đó. Cần thu hồi quyền áp dụng kết quả của tác vụ cũ.

### 3.3. Phản hồi lỗi kích hoạt tự đăng nhập lại

Một interceptor có thể áp dụng quy tắc:

```text
Nếu API trả 401 → refresh → gửi lại request.
Nếu refresh thất bại → chuyển tới trang đăng nhập.
```

Nếu quy tắc này vẫn hoạt động sau khi logout bắt đầu, một request cũ trả `401` có thể kích hoạt một luồng xác thực mới. Khi phiên SSO hoặc phiên upstream còn tồn tại, người dùng có thể quay lại ứng dụng trong trạng thái đã đăng nhập mà không nhập mật khẩu.

Đây có thể là một luồng đăng nhập mới do ứng dụng tự kích hoạt, không nhất thiết là phiên cũ chưa bị xóa. Cần xem dấu thời gian và luồng điều hướng để phân biệt.

## 4. Các nguyên tắc trạng thái cần bảo đảm

Thiết kế nên xác định các điều kiện luôn phải đúng:

1. Khi logout bắt đầu, không khởi động thêm request có xác thực từ ngữ cảnh đang bị kết thúc.
2. Refresh đang chạy có thể hoàn tất về mặt mạng, nhưng kết quả cũ không được trở thành token của ứng dụng hiện tại.
3. Phản hồi dữ liệu cũ không được ghi vào store, cache hay giao diện của phiên mới.
4. Lỗi của request cũ không được tự khởi động đăng nhập sau ý định logout.
5. Hủy request ở client không được diễn giải thành hủy thành công nghiệp vụ ở server.
6. Kết quả logout tập trung cần được theo dõi riêng với việc ứng dụng đã đóng ngữ cảnh xác thực cục bộ.

Một mô hình trạng thái tối thiểu:

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Active: Đăng nhập được xác minh
    Active --> LoggingOut: Bắt đầu logout và tăng phiên bản ngữ cảnh
    LoggingOut --> SignedOut: Kết thúc xử lý cục bộ
    SignedOut --> Active: Người dùng chủ động đăng nhập lại
```

Các phản hồi refresh hoặc API cũ không có quyền tạo chuyển tiếp từ `LoggingOut` hay `SignedOut` sang `Active`.

Nếu logout tập trung thất bại, ứng dụng có thể giữ thông tin “chưa xác nhận kết thúc phiên SSO” để người dùng thử lại. Không khôi phục token cũ như một cách xử lý lỗi logout.

## 5. Đóng ngữ cảnh cục bộ trước khi tiếp tục tác vụ mạng

Quy trình đề xuất:

1. Chuẩn bị thông tin cần cho yêu cầu logout, chẳng hạn ID Token hint và URL quay về hợp lệ.
2. Đánh dấu ứng dụng đang logout và tăng phiên bản ngữ cảnh xác thực.
3. Dừng bộ hẹn giờ refresh, polling, hàng đợi retry và các tác vụ tự gọi API.
4. Hủy các request có thể hủy và loại bỏ dữ liệu nhạy cảm khỏi state/cache.
5. Xóa hoặc tách thông tin xác thực cục bộ khỏi các tác vụ mới.
6. Thực hiện logout tại backend và/hoặc Keycloak theo kiến trúc ứng dụng.
7. Hiển thị trang công khai sau logout và chỉ khởi động đăng nhập mới khi có chủ đích.

Cần chuẩn bị hint trước khi xóa ID Token. Đồng thời, không đợi vô hạn để mọi request đang chạy kết thúc rồi mới cho người dùng logout.

Nếu dùng cơ chế hủy tập trung, request logout phải có kênh điều khiển riêng. Một lỗi dễ gặp là thêm request logout vào cùng tập request rồi gọi “hủy tất cả”, khiến chính yêu cầu chấm dứt phiên bị hủy.

## 6. Hủy request và loại bỏ phản hồi là hai việc bổ sung

### 6.1. Dùng AbortController để giảm công việc ở trình duyệt

Một request có thể được gắn tín hiệu hủy:

```javascript
const controller = new AbortController();

const pendingRequest = fetch('/api/profile', {
  signal: controller.signal,
  headers: { Authorization: `Bearer ${accessToken}` }
});

// Khi ngữ cảnh xác thực bị đóng:
controller.abort();
```

Fetch hỗ trợ cơ chế abort, nhưng cách bắt lỗi phải dựa trên cơ chế API đang dùng và lý do hủy. Không biến việc abort do logout thành thông báo “lỗi đăng nhập” rồi tự refresh. [Fetch Standard của WHATWG](https://fetch.spec.whatwg.org/).

### 6.2. Abort không bảo đảm server chưa xử lý

Một request có thể đã tới server, được kiểm tra quyền và ghi dữ liệu trước khi trình duyệt gọi abort. Ví dụ:

```text
Trình duyệt gửi POST /api/orders
Server tạo đơn hàng
Người dùng bấm Đăng xuất và hủy việc chờ phản hồi
```

Đơn hàng không tự biến mất vì trình duyệt ngừng chờ. Khi người dùng đăng nhập lại, ứng dụng cần có cách xem trạng thái nghiệp vụ hoặc tra cứu kết quả, thay vì tự gửi lại thao tác tạo đơn hàng.

Với các thao tác có tác dụng phụ, cần thiết kế idempotency, truy vấn trạng thái và hủy nghiệp vụ riêng khi có yêu cầu. HTTP request cancellation không thay thế các cơ chế đó.

### 6.3. Vẫn cần chặn phản hồi cũ

Hủy có thể đến quá muộn, thư viện có thể không hỗ trợ hủy đầy đủ, hoặc tác vụ đã chuyển sang giai đoạn xử lý JSON. Vì vậy, trước mỗi lần ghi dữ liệu hoặc token, ứng dụng vẫn phải kiểm tra ngữ cảnh xác thực.

## 7. Dùng phiên bản ngữ cảnh để vô hiệu hóa kết quả cũ

Một kỹ thuật đơn giản là giữ một số tăng dần, gọi là `generation`. Mỗi lần bắt đầu một ngữ cảnh đăng nhập mới hoặc đóng ngữ cảnh cũ, tăng số này.

Tác vụ chụp `generation` khi bắt đầu. Khi hoàn tất, nó chỉ được áp dụng kết quả nếu:

```text
Tác vụ thuộc generation hiện tại
VÀ ứng dụng vẫn ở trạng thái được phép dùng kết quả
```

Ví dụ:

```text
Người dùng A đăng nhập: generation = 7
Request của A bắt đầu: giữ generation = 7
Bắt đầu logout: generation = 8
Người dùng B đăng nhập: generation = 9
Request của A hoàn tất: 7 khác 9 → loại bỏ kết quả
```

Chỉ kiểm tra `isLoggedIn === true` sẽ không đủ ở ví dụ này, vì khi B đăng nhập biến đó lại là `true`.

### 7.1. Ví dụ chặn request và phản hồi cũ

Đoạn mã dưới đây mô tả tầng điều phối của ứng dụng. `readAccessToken()`, `clearPrivateCaches()` và các hàm giao diện là những điểm nối do ứng dụng cung cấp, không phải API của Keycloak.

```javascript
let generation = 0;
let authMode = 'signed-out';
const ordinaryRequests = new Set();

function requireActive(expectedGeneration) {
  if (authMode !== 'active' || generation !== expectedGeneration) {
    throw new Error('AUTH_CONTEXT_CLOSED');
  }
}

function acceptVerifiedLogin() {
  generation += 1;
  authMode = 'active';
}

function beginLocalLogout() {
  if (authMode !== 'active') return;

  generation += 1;
  authMode = 'logging-out';

  stopRefreshAndRetrySchedulers();
  for (const controller of ordinaryRequests) controller.abort();
  ordinaryRequests.clear();
  clearPrivateCaches();
  clearLocalCredentials();
}

async function loadPrivateJson(url) {
  const requestGeneration = generation;
  requireActive(requestGeneration);

  const controller = new AbortController();
  ordinaryRequests.add(controller);

  try {
    const accessToken = await readAccessToken();
    requireActive(requestGeneration);

    const response = await fetch(url, {
      signal: controller.signal,
      headers: { Authorization: `Bearer ${accessToken}` }
    });

    requireActive(requestGeneration);
    if (!response.ok) throw new Error(`HTTP_${response.status}`);

    const data = await response.json();
    requireActive(requestGeneration);
    return { generation: requestGeneration, data };
  } finally {
    ordinaryRequests.delete(controller);
  }
}
```

`acceptVerifiedLogin()` chỉ được gọi sau khi luồng đăng nhập đã được xác minh đầy đủ. Không gọi nó từ một callback refresh cũ.

Trước khi ghi dữ liệu lên giao diện, kiểm tra thêm ở điểm commit:

```javascript
const result = await loadPrivateJson('/api/profile');

requireActive(result.generation);
renderProfile(result.data);
```

Nếu sau đó còn một `await` hoặc một công việc được xếp vào hàng đợi trước khi commit, cần kiểm tra lại sau điểm chờ. Điều kiện quan trọng nằm ngay trước nơi dữ liệu được ghi, không chỉ ở đầu hàm.

Các cache hoặc thư viện truy vấn có thể tự ghi dữ liệu trước callback của ứng dụng. Khi tích hợp, cần kiểm soát cả nơi ghi cache: dùng khả năng hủy/xóa query, khóa cache theo ngữ cảnh người dùng và ngăn kết quả cũ đi vào cache của phiên mới.

## 8. Điều phối refresh đang chạy

### 8.1. Một refresh tại một thời điểm cho cùng ngữ cảnh

Nhiều request cùng thấy access token sắp hết hạn có thể đồng thời gọi refresh. Điều này làm tăng số request và gây vấn đề khi bật refresh token rotation.

Ứng dụng thường nên chia sẻ một tác vụ refresh đang chạy cho cùng ngữ cảnh xác thực. Các request khác chờ cùng kết quả, sau đó từng request kiểm tra lại ngữ cảnh trước khi gửi API.

Keycloak có tùy chọn liên quan đến thu hồi/thay thế refresh token sau khi dùng. Hành vi còn tùy cấu hình client và phiên bản; không giả định mọi phản hồi refresh luôn có một refresh token mới. [Hướng dẫn Keycloak về refresh token grant và rotation](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc).

### 8.2. Chỉ commit token nếu ngữ cảnh còn hiệu lực

Pseudocode cho một tầng quản lý token mà ứng dụng kiểm soát:

```text
refreshForCurrentContext():
    require authMode == ACTIVE
    capturedGeneration = generation

    if currentRefresh belongs to capturedGeneration:
        return currentRefresh.promise

    oldRefreshToken = currentTokenSet.refreshToken
    task = requestRefreshWithoutMutatingApplicationState(oldRefreshToken)
    currentRefresh = task tagged with capturedGeneration

    when task completes successfully with newTokenResponse:
        if authMode != ACTIVE or generation != capturedGeneration:
            discard newTokenResponse
            fail as CONTEXT_CLOSED

        merge newTokenResponse into currentTokenSet
        return currentTokenSet.accessToken

    when task finishes:
        clear currentRefresh only if it is still this exact task
```

Hai điểm quan trọng:

- Hàm gửi refresh trong pseudocode chưa tự ghi token vào state trước khi kiểm tra.
- Một tác vụ cũ không được xóa con trỏ refresh mới trong khối `finally` của nó.

Nếu thư viện tự ghi token bên trong trước khi Promise resolve, chỉ kiểm tra `generation` ở ngoài Promise chưa bảo vệ được trạng thái nội bộ của thư viện. Cần dùng cơ chế vòng đời/hủy mà thư viện hỗ trợ, tách instance theo ngữ cảnh hoặc điều phối ở đúng nơi có quyền commit. Không giả định một wrapper ngoài cùng đã chặn mọi side effect bên trong SDK.

### 8.3. Bỏ phản hồi ở client không thu hồi token phía server

Nếu Keycloak đã cấp token mới trước khi xử lý logout, việc client bỏ phản hồi chỉ ngăn ứng dụng sử dụng nó. Nó không phải thao tác thu hồi token tại Keycloak.

Do đó, cần đồng thời hoàn tất logout/thu hồi trong phạm vi thích hợp ở phía nhà cung cấp danh tính. Với token đã cấp, mức độ API còn chấp nhận phụ thuộc cơ chế kiểm tra của API và chính sách thu hồi.

## 9. Khi dùng keycloak-js

Trong `keycloak-js`, `updateToken(minValidity)` trả Promise cho biết token có được làm mới hay không. `clearToken()` dọn trạng thái xác thực cục bộ; nó không đồng nghĩa một yêu cầu logout tập trung đã được thực hiện. Thư viện còn có các callback liên quan token hết hạn, refresh thành công/thất bại và logout. [Tài liệu Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Khi tích hợp adapter, cần rà soát:

- `onTokenExpired` có tự gọi refresh sau khi người dùng bấm logout không?
- Interceptor API có kiểm tra trạng thái ứng dụng trước và sau `updateToken()` không?
- Callback refresh có cập nhật store hoặc phát sự kiện đăng nhập thành công khi generation cũ đã đóng không?
- Tác vụ refresh đã chạy có thể ghi token vào instance đang dùng không?
- Trang sau logout có tự khởi tạo `login-required` và bắt đầu một lần đăng nhập mới không?

Không ghi thêm một token manager song song cùng adapter mà không có chủ đích rõ ràng. Việc có hai nơi độc lập giữ token, refresh và phát sự kiện làm tăng số cuộc đua. Nên xác định một nơi sở hữu thông tin xác thực và một cơ chế điều phối vòng đời nhất quán.

Phiên bản adapter có thể có vòng phát hành khác server. Kiểm thử theo đúng cặp phiên bản đang dùng, đặc biệt khi ứng dụng dựa vào hành vi hủy hoặc callback để xử lý logout.

## 10. Chính sách xử lý lỗi và retry

Một quy tắc retry an toàn cần xét cả loại request và ngữ cảnh:

| Trạng thái | Hành vi đề xuất |
| --- | --- |
| Đang active, API báo token không còn hợp lệ | Có thể thử refresh có giới hạn nếu loại request cho phép |
| Đang logout hoặc đã signed-out | Không refresh và không tự khởi động đăng nhập từ lỗi request cũ |
| Refresh trả lỗi cuối cùng như `invalid_grant` của ngữ cảnh hiện tại | Đóng ngữ cảnh theo chính sách; tránh vòng lặp refresh |
| Refresh timeout hoặc lỗi mạng | Phân biệt với lỗi thông tin xác thực; retry có giới hạn nếu vẫn active |
| Request thuộc generation cũ | Loại bỏ kết quả và mọi hành động xác thực đi kèm |
| Request bị hủy do logout | Xử lý như kết thúc tác vụ theo chủ đích, không báo lỗi nghiệp vụ giả |

Không gửi lại vô hạn một request chỉ vì liên tục nhận `401`. `403` cũng không mặc nhiên là lý do refresh: người dùng có thể đã được xác thực nhưng không có quyền thực hiện thao tác.

Với POST, PATCH hoặc các hành động có tác dụng phụ, chỉ tự retry nếu hợp đồng API cho phép. Nếu dùng idempotency key, cần giữ đúng key cho cùng một thao tác và xác định rõ người thực hiện. Không tiếp tục một giao dịch của người dùng A bằng token mới của người dùng B.

Refresh token rotation giúp hạn chế phát lại và có các yêu cầu quản lý vòng đời riêng. Nó không thay thế việc chặn tác vụ cũ sau logout. [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

## 11. Backend giữ token cũng gặp cuộc đua tương tự

Trong kiến trúc backend giữ token, trình duyệt chỉ có cookie phiên của ứng dụng. Refresh diễn ra tại server, nhưng vẫn có thể xảy ra thứ tự:

```text
Worker 1 đọc phiên S và bắt đầu refresh
Worker 2 xử lý logout, vô hiệu hóa phiên S
Worker 1 nhận token mới
Worker 1 ghi lại dữ liệu phiên S từ bản sao cũ
```

Nếu bước cuối ghi theo kiểu tạo lại bản ghi khi không thấy tồn tại, phiên đã logout có thể bị hồi sinh trong kho phiên của ứng dụng.

### 11.1. Dùng kiểm tra phiên bản trước khi ghi

Một cách thiết kế là lưu:

```text
session_id
status
version
token_set
```

Refresh đọc phiên ở `version = 41`. Khi commit, chỉ cập nhật nếu bản ghi còn `ACTIVE` và vẫn có version mong đợi:

```sql
UPDATE application_sessions
SET token_set = :new_token_set,
    version = version + 1
WHERE session_id = :session_id
  AND status = 'ACTIVE'
  AND version = :expected_version;
```

Đây là SQL minh họa cho kho phiên của ứng dụng, không phải lệnh sửa cơ sở dữ liệu nội bộ Keycloak. Không nên giữ token thô không được bảo vệ trong cột này; cách mã hóa và quản lý bí mật cần tuân theo thiết kế lưu trữ của hệ thống.

Nếu số hàng được cập nhật bằng 0, worker không được tạo lại phiên một cách mặc định. Nó phải phân biệt phiên đã bị đóng với một refresh đồng thời đã thay đổi version.

Logout cần đánh dấu trạng thái không còn hoạt động hoặc xóa phiên bằng cơ chế bảo đảm các tác vụ cũ không được ghi lại. Có thể dùng dấu hiệu thu hồi tồn tại đủ lâu để chặn các tác vụ đến muộn, tùy cách lưu trữ và thời hạn công việc.

### 11.2. Nhiều instance cần phối hợp ở nơi dùng chung

Một biến `isLoggingOut` trong RAM của một server không bảo vệ các instance khác. Kho phiên, cơ chế compare-and-set hoặc khóa phân tán phải phù hợp mô hình triển khai.

Khóa refresh chỉ giải quyết một phần bài toán. Logout và refresh cần có quy tắc cạnh tranh chung, và phải kiểm tra lại trạng thái trước khi commit. Không giữ khóa vô thời hạn trong lúc chờ mạng.

### 11.3. Phản hồi Set-Cookie đến muộn

Một response cũ có thể gia hạn hoặc xoay cookie sau khi response logout đã gửi lệnh xóa cookie. Thứ tự response tới trình duyệt không nhất thiết giống thứ tự request bắt đầu.

Hệ thống cần bảo đảm cookie cũ hoặc cookie do response muộn đặt lại không thể khôi phục một phiên server đã thu hồi. Việc tạo phiên mới, xoay session ID và gia hạn cookie cần được ràng buộc với trạng thái/phiên bản hiện hành. Khi có đăng nhập mới, còn phải tránh để response của phiên trước ghi đè cookie của phiên mới.

## 12. Nhiều tab, worker và kết nối dài

### 12.1. Đồng bộ ý định logout giữa các tab

Mỗi tab có thể có bộ nhớ và timer riêng. Tab A logout nhưng tab B vẫn polling hoặc refresh nếu chưa nhận biết thay đổi.

Ứng dụng có thể phát thông báo cùng origin bằng một cơ chế như `BroadcastChannel`. Thông điệp chỉ cần thể hiện một ngữ cảnh đã đóng; không phát access token hoặc refresh token giữa các tab để giải quyết vấn đề này.

Cần xử lý idempotent: tab nhận thông điệp thì đóng ngữ cảnh cục bộ, tránh phát lặp vô hạn hoặc mỗi tab lại khởi động một luồng điều hướng logout riêng. Cơ chế thông báo trình duyệt hỗ trợ đồng bộ giao diện, không thay thế xác minh phiên phía server.

### 12.2. Web Worker, Service Worker và tác vụ nền

Nếu token hoặc hàng đợi request nằm trong worker, xóa state của cửa sổ chính chưa đủ. Worker cần có giao thức dừng tác vụ, vô hiệu hóa ngữ cảnh và loại bỏ kết quả cũ.

Đối với hàng đợi đồng bộ ngoại tuyến, cần xác định chính sách cho các thao tác tạo trước logout. Không tự gửi lại dữ liệu cá nhân của người dùng trước đó khi một người khác đăng nhập vào cùng trình duyệt.

### 12.3. WebSocket và Server-Sent Events

Một kết nối đã xác thực khi mở có thể tiếp tục tồn tại sau logout nếu ứng dụng không đóng nó hoặc server không kiểm tra trạng thái tiếp theo. Cần đóng kết nối phía client, loại bỏ sự kiện của generation cũ và có cơ chế phía server phù hợp để kết thúc hoặc từ chối hoạt động của phiên đã bị thu hồi.

Việc đóng kết nối cũng không thu hồi các sự kiện đã được xử lý thành thay đổi dữ liệu. Những thay đổi đó thuộc quy tắc nghiệp vụ tương ứng.

## 13. Token còn dùng được sau logout có phải lỗi không?

Cần xem token thuộc loại nào và được kiểm tra ở đâu.

- Một refresh thường gắn với user/client session có thể bị từ chối sau khi phiên tương ứng kết thúc.
- Offline access có vòng đời riêng; cần kiểm tra đúng phạm vi thao tác logout/thu hồi đã dùng.
- Access token JWT được API xác minh ngoại tuyến có thể vẫn được chấp nhận tới khi hết hạn nếu API không kiểm tra trạng thái thu hồi bổ sung.
- Một response refresh thành công có thể đã được tạo trước khi logout hoàn tất, dù đến client muộn hơn.

Nếu hệ thống có yêu cầu thu hồi gần như tức thời, cần thiết kế cơ chế kiểm tra trạng thái tại API, thời hạn token và xử lý thông báo phù hợp. Không chỉ dựa vào việc UI đã xóa token.

Chuẩn thu hồi token cũng thừa nhận có thể tồn tại độ trễ lan truyền trạng thái trong thực tế. Đây không phải cơ sở cho phép client tiếp tục chủ động sử dụng token đã thu hồi; client phải ngừng dùng token theo kết quả thu hồi. RP-Initiated Logout và token revocation là hai cơ chế cần phân biệt khi phân tích. [OAuth 2.0 Token Revocation, RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html).

Một phép đo hữu ích là ghi riêng thời điểm server xử lý refresh, thời điểm logout được xử lý và thời điểm client nhận response. Chỉ nhìn timestamp của trình duyệt có thể dẫn tới kết luận sai về thứ tự thực thi phía server.

## 14. Quan sát và chẩn đoán

Ghi các giá trị hỗ trợ liên kết sự kiện:

```json
{
  "event": "REFRESH_RESULT_DISCARDED",
  "requestId": "request-1042",
  "capturedGeneration": 7,
  "currentGeneration": 8,
  "authMode": "logging-out",
  "reason": "CONTEXT_CLOSED"
}
```

Đây là ví dụ log của ứng dụng. Không ghi token, cookie, client secret hoặc nguyên response token vào log.

Các chỉ số nên phân biệt:

| Chỉ số | Ý nghĩa khi điều tra |
| --- | --- |
| Request bị hủy do logout | Hoạt động dừng theo chủ đích, không đồng nhất với lỗi mạng |
| Phản hồi bị bỏ do generation cũ | Bằng chứng bộ chặn phản hồi muộn đã hoạt động |
| Refresh được khởi động sau logout | Dấu hiệu timer, interceptor hoặc worker chưa bị chặn |
| Ghi phiên thất bại do version thay đổi | Có cạnh tranh cần phân loại, không tự động tạo lại phiên |
| Đăng nhập mới tự khởi động sau logout | Có thể là vòng lặp auth guard hoặc interceptor |
| API chấp nhận token cũ sau khi phiên kết thúc | Cần đối chiếu chính sách xác minh và độ trễ thu hồi |

Việc có nhiều `REFRESH_RESULT_DISCARDED` sau một đợt mạng chậm không tự chứng minh hệ thống bị xâm nhập. Ngược lại, không có log nào cũng không chứng minh không có cuộc đua nếu các điểm commit chưa được quan sát.

## 15. Kiểm thử bằng thứ tự có kiểm soát

Không chỉ chạy thử trên mạng nhanh rồi bấm logout vài lần. Cần chủ động giữ request ở các điểm chờ bằng mock, proxy thử nghiệm hoặc cơ chế đồng bộ trong bộ kiểm thử.

### 15.1. Các thứ tự cốt lõi

| Ca | Thứ tự tạo ra | Điều phải giữ đúng |
| --- | --- | --- |
| A | API bắt đầu → logout → API thành công | Dữ liệu không quay lại UI/cache của ngữ cảnh đã đóng |
| B | Refresh bắt đầu → logout → refresh thành công | Token không được commit vào ngữ cảnh hiện tại |
| C | Logout bắt đầu → timer refresh đến hạn | Không tạo refresh mới |
| D | Logout → API cũ trả 401 | Không refresh, retry hay đăng nhập lại từ callback cũ |
| E | A logout → B đăng nhập → response của A đến | Không trộn dữ liệu hoặc token của A vào phiên B |
| F | Hai request cần refresh cùng lúc | Cơ chế điều phối không ghi đè sai token hoặc tạo vòng lặp |
| G | Refresh cũ kết thúc sau refresh của ngữ cảnh mới | `finally` cũ không xóa trạng thái tác vụ mới |
| H | Request nghiệp vụ commit → client abort | Không báo nghiệp vụ đã bị hủy nếu server đã hoàn thành |
| I | Logout backend → worker refresh cố ghi phiên | Không hồi sinh phiên đã thu hồi |
| J | Tab A logout → tab B nhận thông báo muộn | Tab B dừng tác vụ và bỏ kết quả thuộc ngữ cảnh đã đóng |
| K | Response gia hạn cookie đến sau response logout | Cookie đặt lại không phục hồi phiên server đã đóng |
| L | Logout Keycloak gặp lỗi mạng | Ứng dụng giữ ngữ cảnh cục bộ đã đóng và báo đúng trạng thái SSO chưa được xác nhận |

### 15.2. Kiểm tra tại điểm commit

Với ca refresh đến muộn:

1. Đăng nhập và ghi nhận generation hiện tại.
2. Bắt đầu refresh nhưng giữ phản hồi chưa giao cho ứng dụng.
3. Kích hoạt logout và xác minh ứng dụng đã chặn request mới.
4. Cho phản hồi refresh thành công được giao tới client.
5. Xác minh không có token nào được ghi trở lại nơi sở hữu xác thực hiện tại.
6. Xác minh callback thành công không đổi trạng thái sang active.
7. Xác minh UI không phát sinh request có xác thực mới do phản hồi này.

Với backend, kiểm thử phải quan sát kho phiên sau khi worker refresh hoàn tất. Chỉ kiểm tra response logout trả thành công chưa đủ.

### 15.3. Tách phép kiểm tra UI và quyền truy cập thực

Một bộ kiểm thử cần quan sát cả:

- Store và cache không còn dữ liệu của ngữ cảnh cũ.
- Token manager hoặc adapter instance hiện tại không bị ghi lại bởi tác vụ cũ.
- Không có refresh, polling hay retry mới từ ngữ cảnh đã đóng.
- Phiên tại backend và Keycloak được xử lý đúng phạm vi.
- API thực hiện đúng chính sách đối với token đã cấp và công việc đang chạy.

Logout đáng tin cậy cần đóng quyền sử dụng kết quả của ngữ cảnh cũ, đồng thời xử lý phiên ở phía server. Cách phối hợp này ngăn ứng dụng tự hồi sinh trạng thái đăng nhập mà vẫn mô tả chính xác những công việc đã được server chấp nhận trước khi logout.