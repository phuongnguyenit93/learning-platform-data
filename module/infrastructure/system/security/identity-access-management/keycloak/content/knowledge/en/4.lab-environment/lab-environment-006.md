# Đăng nhập lần đầu và quan sát phiên

## 1. Mục tiêu: nhìn thấy trạng thái phía sau màn hình đăng nhập

Một lần đăng nhập Keycloak không chỉ là gửi tên người dùng và mật khẩu rồi đổi sang trang mới. Trình duyệt đi qua một giao dịch xác thực, Keycloak tạo hoặc tái sử dụng phiên người dùng, client nhận kết quả giao thức và giao diện tiếp tục hoạt động dựa trên trạng thái đó.

Bài thực hành này sử dụng Account Console có sẵn trong một realm để quan sát:

- Trình tự chuyển hướng khi chưa đăng nhập.
- Sự khác nhau giữa giao dịch xác thực tạm thời và phiên SSO đã được thiết lập.
- Cookie ở trình duyệt, token của client và bản ghi phiên tại Keycloak.
- Điều gì xảy ra khi tải lại trang, mở tab khác, đăng nhập ở hồ sơ trình duyệt khác và đăng xuất.
- Vì sao một giao diện còn hiển thị tên người dùng chưa đủ chứng minh phiên phía máy chủ còn hợp lệ.

Account Console giúp kiểm tra một client thực tế mà chưa cần tự xây ứng dụng. Bài học không yêu cầu framework, ngôn ngữ backend hoặc thư viện bảo mật của một hệ sinh thái cụ thể.

## 2. Chuẩn bị môi trường quan sát

Giả sử Keycloak lab đang chạy tại:

```text
http://localhost:8080
```

Chuẩn bị các đối tượng sau:

| Đối tượng | Giá trị lab | Yêu cầu |
|---|---|---|
| Realm | `learning-lab` | Tách khỏi realm quản trị `master` |
| Người dùng | `learner01` | Đang bật, có mật khẩu đã biết |
| Client quan sát | Account Console của realm | Chưa bị sửa cấu hình mặc định theo cách làm hỏng đăng nhập |
| Hồ sơ quản trị | Profile A của trình duyệt | Có quyền xem phiên của người dùng lab |
| Hồ sơ người học thứ nhất | Profile B | Ban đầu chưa có phiên đăng nhập vào realm lab |
| Hồ sơ người học thứ hai | Profile C, dùng ở bước sau | Tách kho cookie khỏi Profile B |

Nếu realm hoặc tài khoản chưa có, tạo chúng qua giao diện quản trị trước khi thực hiện. Chỉ dùng dữ liệu giả. Để tránh phát sinh bước ngoài bài, có thể đặt mật khẩu không tạm thời và chưa bắt buộc xác minh email cho người dùng lab. Nếu vẫn bật required action hoặc MFA, hãy ghi nhận chúng như các bước thêm của flow thay vì xem đó là lỗi phiên.

Địa chỉ Account Console:

```text
http://localhost:8080/realms/learning-lab/account/
```

Nếu môi trường dùng hostname hoặc cổng khác, thay nhất quán toàn bộ địa chỉ trong bài. `localhost` và `127.0.0.1` không phải cùng hostname đối với cookie và origin. Đừng chuyển qua lại giữa hai cách gọi khi đang đối chiếu kết quả.

### Vì sao cần hồ sơ trình duyệt riêng?

Một tab mới thường dùng chung cookie với các tab trong cùng hồ sơ. Hai cửa sổ riêng tư của cùng trình duyệt cũng có thể thuộc cùng ngữ cảnh riêng tư, tùy trình duyệt và thời điểm mở. Vì vậy, muốn kiểm tra hai kho cookie độc lập, nên dùng hai browser profile riêng hoặc hai trình duyệt có kho lưu trữ tách biệt.

Giữ giao diện quản trị trong Profile A, còn thao tác của `learner01` trong Profile B/C. Cách bố trí này giảm nhầm lẫn và tránh vô tình ghi lại thông tin xác thực của tài khoản quản trị khi quan sát mạng.

## 3. Ba loại trạng thái cần phân biệt

| Trạng thái | Thời điểm xuất hiện | Vai trò |
|---|---|---|
| Authentication session/giao dịch đăng nhập | Khi bắt đầu flow và đang đi qua các bước xác thực | Theo dõi tiến trình đăng nhập chưa hoàn tất |
| User session của Keycloak | Sau khi người dùng được xác thực theo flow | Thể hiện phiên người dùng trong realm và nền tảng cho SSO |
| Client session và trạng thái client | Khi client tham gia vào phiên/giao thức | Liên hệ phiên với client và hỗ trợ vòng đời token của client |

Authentication session không phải user session đã đăng nhập. Việc thấy cookie phục vụ flow ở màn hình nhập mật khẩu không chứng minh người dùng đã xác thực thành công.

Trong một hệ thống ứng dụng có backend, còn có thể có **phiên ứng dụng** do backend tạo riêng. Account Console trong lab là một client giao diện của Keycloak; kết quả quan sát của nó không có nghĩa mọi ứng dụng bên ngoài đều lưu trạng thái giống hệt.

Cookie và token cũng không phải cùng một thứ:

- Cookie được trình duyệt gửi theo quy tắc domain, path, Secure, SameSite và các thuộc tính liên quan.
- Access token được client dùng để gọi tài nguyên theo cơ chế được thiết kế, thường qua header `Authorization`.
- ID token cung cấp kết quả xác thực OIDC cho client.
- Refresh token, nếu được cấp, phục vụ yêu cầu cấp token mới theo chính sách phiên.

Một token có thể hết hạn trong khi phiên SSO vẫn còn. Một phiên ứng dụng có thể hết trong khi Keycloak vẫn nhận ra người dùng. Bài lab sẽ giúp tách các tầng này thay vì gọi tất cả là “session”.

## 4. Mở công cụ phát triển trước lần đăng nhập đầu

Trong Profile B:

1. Mở một trang trống hoặc trang Account Console của realm lab.
2. Mở Developer Tools của trình duyệt.
3. Chọn thẻ Network.
4. Bật giữ log qua điều hướng, thường có tên Preserve log hoặc tương đương.
5. Nếu cần quan sát các yêu cầu tải trang rõ hơn, bật tắt cache trong lúc DevTools đang mở theo chức năng trình duyệt.
6. Mở khu vực xem cookie/storage, thường nằm ở Application hoặc Storage.

Không cần xóa cookie của toàn bộ trình duyệt. Nếu cần làm sạch, chỉ xử lý dữ liệu của origin lab trong đúng profile đang dùng, sau khi xác nhận không còn dữ liệu cần giữ.

### Bảo vệ dữ liệu quan sát

Network log có thể chứa mật khẩu gửi từ form, authorization code, token và cookie. Dù là lab, không xuất HAR nguyên trạng, sao chép toàn bộ header hoặc chụp màn hình chứa các giá trị này để chia sẻ.

Mục tiêu là ghi lại tên endpoint, mã trạng thái, thứ tự và thuộc tính bảo mật. Trong bảng kết quả, dùng các ký hiệu như `<đã che>` cho code, token, cookie, `state` và thông tin định danh cần bảo vệ.

Không đưa token vào trang giải mã JWT công cộng. Nếu cần xem claim, chỉ dùng công cụ cục bộ đáng tin cậy và hiểu rằng giải mã payload chưa phải xác minh chữ ký.

## 5. Thực hiện lần đăng nhập đầu tiên

### 5.1. Mở Account Console khi chưa có phiên

Trong Profile B, truy cập:

```text
http://localhost:8080/realms/learning-lab/account/
```

Nếu chưa có trạng thái đăng nhập phù hợp, Account Console sẽ bắt đầu luồng đăng nhập và trình duyệt được đưa đến trang xác thực của realm.

Trong Network, tìm yêu cầu đến authorization endpoint, thường có đường dẫn dạng:

```text
/realms/learning-lab/protocol/openid-connect/auth
```

Quan sát cấu trúc tham số, không sao chép giá trị nhạy cảm:

| Tham số | Điều cần nhận biết |
|---|---|
| `client_id` | Client đang xin đăng nhập; với Account Console thường là client tương ứng của console |
| `redirect_uri` | Nơi client nhận kết quả sau khi hoàn thành flow |
| `response_type` | Loại phản hồi được yêu cầu, thông thường là code trong luồng hiện đại |
| `scope` | Các phạm vi yêu cầu; OIDC cần `openid` |
| `state` | Dữ liệu tương quan yêu cầu và callback |
| `nonce` | Liên kết yêu cầu OIDC với kết quả ID token khi được dùng |
| Tham số PKCE | Challenge và phương thức nếu client đang dùng PKCE |

Không thêm hoặc sửa redirect URI của client có sẵn chỉ để thử làm mất lỗi. Nếu client Account Console đã bị thay đổi trước đó, cần khôi phục theo quy trình của môi trường lab hoặc dùng một realm thử nghiệm sạch.

### 5.2. Nhập tài khoản người học

Đăng nhập bằng `learner01` và mật khẩu lab. Nếu có bước required action, hoàn thành hoặc ghi nhận đúng chính sách đang áp dụng.

Có thể quan sát thêm các yêu cầu xử lý form và flow, nhưng không cần học thuộc đường dẫn nội bộ hoặc các tham số tạm thời của giao diện. Chúng không phải API ổn định để một ứng dụng bên ngoài tự động hóa việc nhập mật khẩu.

Khi đăng nhập thành công, trình duyệt quay lại Account Console và hiển thị thông tin tài khoản phù hợp.

### 5.3. Quan sát vòng trở về client

Một trình tự khái niệm:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant C as Account Console
    participant K as Dịch vụ xác thực Keycloak
    B->>C: Mở Account Console
    C-->>B: Bắt đầu yêu cầu đăng nhập
    B->>K: Authorization request
    K-->>B: Trang xác thực
    B->>K: Gửi thông tin đăng nhập
    K->>K: Xác thực và thiết lập user session
    K-->>B: Trả kết quả về redirect URI
    B->>C: Tiếp tục tại client
    C->>K: Đổi code theo cơ chế của client
    K-->>C: Token và kết quả hợp lệ
    C-->>B: Hiển thị khu vực tài khoản
```

Account Console và dịch vụ xác thực có thể cùng nằm dưới một origin trong lab. Việc sơ đồ tách chúng nhằm thể hiện trách nhiệm client và trách nhiệm xác thực, không khẳng định chúng là hai máy chủ độc lập.

Tùy response mode và cách client triển khai, `code` và `state` có thể xuất hiện ở query hoặc fragment của URL callback rồi được client xử lý rất nhanh. Fragment sau ký tự `#` không được trình duyệt gửi như một phần request HTTP đến máy chủ. Vì vậy, đừng kết luận “không có callback” chỉ vì không thấy code trong query của một request Network.

Nếu client thực hiện trao đổi token trong trình duyệt, có thể thấy POST đến token endpoint. Nếu một ứng dụng khác dùng backend để đổi code, bước trao đổi đó sẽ không xuất hiện như yêu cầu từ trình duyệt. Đây là khác biệt kiến trúc, không phải dấu hiệu giao thức bị thiếu.

## 6. Quan sát cookie trước và sau đăng nhập

Trong khu vực cookie của origin lab, ghi lại các thuộc tính thay vì giá trị:

```text
Tên cookie
Domain
Path
Expires hoặc Max-Age
Secure
HttpOnly
SameSite
Thời điểm xuất hiện hoặc được thay đổi
```

Tên cookie có thể khác theo phiên bản và chức năng. Trong một số triển khai có thể thấy những tên như `AUTH_SESSION_ID`, `KEYCLOAK_IDENTITY` hoặc `KEYCLOAK_SESSION`, nhưng không dùng danh sách này như hợp đồng cố định cho mọi phiên bản.

Những nhóm cần hiểu là:

| Nhóm | Vai trò quan sát |
|---|---|
| Cookie phục vụ giao dịch xác thực | Giúp Keycloak theo dõi flow trước khi hoàn tất đăng nhập |
| Cookie phục vụ nhận diện/SSO | Giúp trình duyệt quay lại Keycloak với ngữ cảnh phiên phù hợp |
| Cookie giao diện hoặc tùy chọn | Có thể phục vụ ngôn ngữ hay trạng thái UI, không chứng minh danh tính |

### Ý nghĩa của các thuộc tính

`HttpOnly` giới hạn việc JavaScript truy cập một cookie. Không thấy cookie qua `document.cookie` không có nghĩa cookie không tồn tại; trình duyệt vẫn có thể gửi nó theo yêu cầu phù hợp.

`Secure` liên quan đến việc gửi cookie qua kết nối được trình duyệt xem là phù hợp với thuộc tính này. Lab HTTP local có điều kiện khác hệ thống HTTPS công khai. Không dùng quan sát ở localhost để suy ra rằng có thể bỏ HTTPS trong môi trường thật.

`SameSite` ảnh hưởng việc gửi cookie trong ngữ cảnh site. Lab cùng origin không kiểm tra đầy đủ tình huống ứng dụng và Keycloak ở những site khác nhau, iframe hoặc callback dùng POST.

Cookie không có ngày hết hạn cố định thường được xem là cookie phiên trình duyệt. Việc trình duyệt khôi phục tab/phiên có thể ảnh hưởng trải nghiệm khi đóng rồi mở lại. Không dùng thao tác đóng cửa sổ như một phép chứng minh chắc chắn rằng phiên phía Keycloak đã chấm dứt.

### Không suy ra danh tính bằng cách đọc cookie thủ công

Giá trị cookie là dữ liệu của cơ chế phiên, không phải nơi ứng dụng bên ngoài tự đọc để tin một người dùng. Ứng dụng phải hoàn tất OIDC hoặc SAML và xác minh kết quả của giao thức.

Tương tự, xóa một cookie ở trình duyệt có thể làm trình duyệt mất khả năng tái sử dụng phiên nhưng chưa chắc đã thu hồi bản ghi phiên hoặc token đã được cấp. Cần quan sát cả phía máy chủ.

## 7. Đối chiếu phiên trong giao diện quản trị

Chuyển sang Profile A, giữ Profile B đang đăng nhập.

Trong realm `learning-lab`, tìm khu vực Sessions hoặc trang người dùng `learner01` rồi xem các phiên của tài khoản. Vị trí và tên trường có thể khác theo phiên bản và quyền quản trị.

Các thông tin hữu ích có thể gồm:

- Người dùng gắn với phiên.
- Thời điểm bắt đầu và lần hoạt động liên quan.
- Địa chỉ nguồn mà hệ thống ghi nhận.
- Các client tham gia phiên.
- Định danh phiên và thao tác kết thúc phiên.

Ghi kết quả theo mẫu đã che dữ liệu không cần thiết:

| Quan sát | Kết quả lab |
|---|---|
| User | `learner01` |
| Realm | `learning-lab` |
| Số phiên đang thấy | Ghi số thực tế |
| Client quan sát | Account Console hoặc định danh hiển thị tương ứng |
| Thời gian bắt đầu | Ghi nhận có múi giờ |
| Địa chỉ nguồn | Ghi theo môi trường, có thể che một phần |

Địa chỉ IP có thể là địa chỉ proxy, gateway hoặc mạng container tùy triển khai. Nó không tự chứng minh địa chỉ vật lý của thiết bị người dùng. Nhiều người cũng có thể cùng xuất hiện dưới một địa chỉ NAT.

Không dùng một lần nhìn danh sách làm bằng chứng mọi dữ liệu đã cập nhật tức thì. Làm mới trang khi cần và đối chiếu thời gian. Thông tin “last access” cũng có thể chịu cơ chế cập nhật/caching, không phải bộ đếm chính xác cho từng request trình duyệt.

### User session và client session không phải hai lần đăng nhập bắt buộc

Một phiên người dùng có thể liên quan đến nhiều client khi người dùng dùng SSO trong cùng phạm vi phù hợp. Client session biểu diễn quan hệ với client, không có nghĩa người dùng phải nhập lại mật khẩu cho từng client.

Trong lab này, ta chủ yếu quan sát Account Console. Mở lại cùng console chỉ chứng minh khả năng tái sử dụng trạng thái với client đó. Muốn chứng minh SSO giữa hai ứng dụng độc lập, cần một client thứ hai được cấu hình và một luồng đăng nhập tương ứng; không suy ra điều đó chỉ từ hai tab cùng một URL.

## 8. Thử tải lại trang và mở tab mới

### 8.1. Tải lại trong Profile B

Tải lại Account Console. Quan sát:

- Có bị yêu cầu nhập lại mật khẩu không?
- Có một vòng kiểm tra/điều hướng ngắn không?
- Có yêu cầu token hoặc gọi API tài khoản không?
- Danh sách user session có thay đổi theo cách nào?

Một lần tải lại không nhất thiết tạo user session mới. Client có thể tái khởi tạo trạng thái rồi dựa vào phiên Keycloak đang còn hiệu lực để tiếp tục. Cách trao đổi cụ thể phụ thuộc client và phiên bản.

Không cần mọi request đều giống hệt lần đầu. Kết quả quan trọng là hiểu thành phần nào cung cấp trạng thái còn hiệu lực.

### 8.2. Mở tab mới trong cùng Profile B

Mở cùng Account Console ở tab khác. Vì hai tab dùng chung kho cookie của profile, Keycloak có thể nhận ra phiên hiện có.

Ghi lại liệu có nhập mật khẩu hay không và đối chiếu số user session. Không giả định một tab tương ứng một user session. Tùy client, mỗi tab có thể có trạng thái JavaScript và token riêng trong khi vẫn dựa trên cùng phiên SSO.

Đóng một tab rồi quay lại tab còn lại cũng không phải thao tác logout. Tab đóng không tự gửi một thông điệp kết thúc phiên đáng tin cậy cho mọi kiến trúc.

## 9. Đăng nhập ở hồ sơ trình duyệt độc lập

Trong Profile C chưa có cookie lab, mở Account Console và đăng nhập cùng `learner01`.

Với tài khoản cục bộ và flow của lab không có cơ chế xác thực ngoài tự động, Profile C thường phải thực hiện xác thực vì không có cookie phiên của Profile B. Sau khi hoàn tất, quay sang Profile A và xem danh sách phiên.

Có thể thấy hai phiên tương ứng hai ngữ cảnh trình duyệt. Ghi nhận theo kết quả thực tế thay vì yêu cầu một số lượng tuyệt đối trong mọi môi trường, vì tài khoản có thể đã có các phiên khác từ trước.

Bài thử làm rõ:

- Cùng username không có nghĩa mọi thiết bị/profile dùng chung một cookie.
- Phiên được phân biệt theo ngữ cảnh đăng nhập, không chỉ theo user ID.
- Chính sách quản trị có thể áp dụng ở một phiên hoặc toàn bộ các phiên của người dùng.

Nếu Profile C vẫn tự đăng nhập, kiểm tra xem nó có thực sự độc lập hay không, có phiên từ trước hay có một cơ chế xác thực ngoài tham gia. Không kết luận Keycloak đã chia sẻ cookie giữa các hồ sơ khi chưa có bằng chứng.

## 10. Quan sát token và thời hạn mà không làm lộ token

Trong Network của Profile B, có thể tìm yêu cầu đến token endpoint hoặc các lệnh gọi có header xác thực của client. Chỉ quan sát trong lab của mình và không lưu bản sao giá trị.

Các trường phản hồi token thường hữu ích:

| Trường | Cách hiểu |
|---|---|
| `access_token` | Token cho tài nguyên, cần được giữ kín |
| `expires_in` | Khoảng thời gian sống của access token được phản hồi |
| `refresh_token`, nếu có | Thông tin nhạy cảm để xin token mới |
| `refresh_expires_in`, nếu có | Thông tin thời hạn theo phản hồi và chính sách liên quan |
| `id_token`, nếu có | Kết quả xác thực OIDC cho client |

Một payload minh họa đã thay dữ liệu:

```json
{
  "iss": "http://localhost:8080/realms/learning-lab",
  "sub": "SYNTHETIC_USER_ID",
  "aud": "SYNTHETIC_AUDIENCE",
  "iat": 1796000000,
  "exp": 1796000300
}
```

Đây không phải token sử dụng được. `exp - iat` trong ví dụ là 300 giây, nhưng thời gian còn lại tại một thời điểm phải được tính từ `exp` so với thời gian hiện tại. Không lấy con số minh họa làm giá trị mặc định của mọi realm.

Giải mã một payload chỉ giúp đọc dữ liệu; API vẫn phải kiểm tra chữ ký, issuer, audience, thời gian và các điều kiện chấp nhận khác.

### Access token hết hạn chưa chắc yêu cầu nhập lại mật khẩu

Client có thể dùng refresh token nếu được cấp và còn hợp lệ, hoặc bắt đầu lại flow dựa trên phiên SSO còn hiệu lực. Vì vậy, một access token ngắn hạn không đồng nghĩa cứ hết hạn là người dùng phải gõ mật khẩu.

Nếu quan sát được yêu cầu `grant_type=refresh_token`, hãy ghi thời điểm và kết quả, không ghi giá trị refresh token. Client có thể chỉ làm mới khi chuẩn bị gọi API hoặc theo cơ chế riêng; không thấy request refresh trong vài giây không chứng minh tính năng bị hỏng.

Không có token trong Local Storage cũng không có nghĩa client không dùng token. Token có thể nằm trong bộ nhớ tiến trình trình duyệt hoặc được quản lý theo kiến trúc khác. Không suy luận cơ chế lưu từ một ô storage trống.

## 11. Thử đăng xuất từ Account Console

Trong Profile B, chọn thao tác đăng xuất của Account Console.

Quan sát cả ba góc nhìn:

1. **Network:** có các yêu cầu/điều hướng liên quan kết thúc đăng nhập hay không?
2. **Trình duyệt:** giao diện chuyển về trạng thái nào, cookie liên quan có thay đổi không?
3. **Quản trị:** phiên tương ứng còn xuất hiện sau khi làm mới hay không?

Sau đó mở lại Account Console trong Profile B. Nếu phiên đã kết thúc đúng phạm vi, người dùng sẽ cần một kết quả xác thực mới trước khi tiếp tục. Trong lab tài khoản cục bộ không có nguồn SSO ngoài, điều này thường dẫn đến màn hình đăng nhập.

Không yêu cầu mọi cookie đều biến mất. Một số cookie giao diện có thể còn tồn tại và không chứng minh người dùng vẫn đăng nhập.

Profile C có thể vẫn đang đăng nhập nếu thao tác chỉ kết thúc phiên của Profile B. Muốn kết thúc mọi phiên, cần một thao tác có phạm vi tương ứng. Ghi nhận phạm vi logout theo kết quả thực tế và khả năng của phiên bản/giao diện.

### Logout không tự sửa mọi bản sao access token

API xác minh JWT tại chỗ có thể tiếp tục chấp nhận một access token chưa hết hạn nếu nó chỉ dựa vào chữ ký và các claim hợp lệ, không thực hiện kiểm tra trạng thái phiên/thu hồi bổ sung. Kết thúc phiên SSO không viết lại nội dung token đã phát hành.

Refresh token và các thao tác cần phiên có thể bị từ chối khi phiên đã kết thúc, nhưng không nên đánh đồng điều đó với việc mọi API ở mọi nơi lập tức từ chối mọi token cũ. Chính sách token, cơ chế thu hồi và cách xác minh của API quyết định hành vi cuối cùng.

## 12. Thử kết thúc một phiên từ phía quản trị

Dùng một phiên của `learner01` đang hoạt động, ví dụ trong Profile C. Ở Profile A:

1. Chọn đúng realm `learning-lab`.
2. Tìm đúng người dùng `learner01`.
3. Xác định phiên lab định kết thúc bằng thông tin thời gian/ngữ cảnh có sẵn.
4. Dùng thao tác kết thúc riêng phiên đó nếu giao diện hỗ trợ.
5. Làm mới danh sách và quan sát lại ở Profile C.

Chỉ thao tác trên tài khoản thử nghiệm của bài. Phân biệt rõ nút kết thúc một phiên với thao tác đăng xuất toàn bộ phiên của người dùng hoặc toàn realm.

Ở Profile C, không kết luận ngay dựa trên nội dung trang đang được vẽ. Một giao diện đã tải có thể vẫn hiển thị dữ liệu cũ. Thực hiện một hành động cần máy chủ, tải lại trang hoặc chờ cơ chế kiểm tra/làm mới của client.

Kết quả có thể biểu hiện qua việc refresh thất bại, chuyển về đăng nhập hoặc yêu cầu xác thực lại. Cách hiển thị và thời điểm nhận biết phụ thuộc client. Ghi lại sự khác nhau giữa **phiên máy chủ đã bị kết thúc** và **client đã phát hiện sự kiện đó**.

## 13. Ma trận ghi nhận kết quả

Dùng một bảng riêng cho lượt thực hành, không cần lưu token hay cookie:

| Thao tác | Có nhập mật khẩu? | Quan sát Network | Quan sát user session | Giải thích |
|---|---|---|---|---|
| Mở console ở Profile B sạch | Ghi thực tế | Authorization và xử lý đăng nhập | Xuất hiện phiên sau xác thực | Bắt đầu phiên trong ngữ cảnh mới |
| Tải lại ở Profile B | Ghi thực tế | Khởi tạo lại client/kiểm tra trạng thái | Đối chiếu với phiên trước | Có thể tái sử dụng phiên |
| Tab mới cùng Profile B | Ghi thực tế | Quan sát request mới | Không đồng nhất tab với phiên | Chia sẻ kho cookie |
| Đăng nhập ở Profile C | Ghi thực tế | Flow trong profile riêng | Có thể thêm phiên riêng | Kho cookie độc lập |
| Đóng một tab | Không áp dụng | Có thể không có logout | Kiểm tra phiên vẫn tồn tại | Đóng tab khác kết thúc phiên |
| Logout ở Profile B | Ghi khi mở lại | Quan sát end-session và trở về | Kiểm tra đúng phiên | Phạm vi logout cần được hiểu |
| Quản trị kết thúc phiên C | Ghi khi thử lại | Client phát hiện ở request phù hợp | Phiên bị loại khỏi danh sách | Phía client có thể nhận biết muộn |

Các kết quả có thể khác nếu realm dùng MFA, broker, chính sách giới hạn phiên hoặc client đã được tùy chỉnh. Khi báo cáo khác biệt, ghi các điều kiện đó thay vì cố sửa môi trường để giống một ảnh chụp mẫu.

## 14. Những kết luận sai thường gặp

**“Có cookie nghĩa là đã đăng nhập.”** Cookie có thể chỉ phục vụ flow tạm thời, ngôn ngữ hoặc UI. Phải xét loại trạng thái và bằng chứng phía máy chủ.

**“Không nhập mật khẩu ở lần hai nghĩa là bỏ qua xác thực.”** Keycloak có thể đang tái sử dụng phiên SSO hợp lệ, hoặc client vẫn giữ trạng thái còn hiệu lực.

**“Mỗi tab là một phiên riêng.”** Các tab trong cùng profile thường chia sẻ cookie; quan hệ giữa tab, token và user session không phải một-một.

**“Xóa cookie là đã logout ở mọi nơi.”** Xóa trạng thái cục bộ khác với kết thúc bản ghi phiên và thu hồi quyền sử dụng token theo thiết kế.

**“Admin đã kết thúc phiên thì mọi màn hình phải biến mất ngay.”** Giao diện có thể còn dữ liệu đã tải và chỉ phát hiện khi cần máy chủ.

**“Hai tab Account Console đã chứng minh SSO giữa mọi ứng dụng.”** Bài thử đó chưa có client thứ hai và không bao phủ các điều kiện realm/site của một hệ thống nhiều ứng dụng.

**“Access token còn hạn thì user session chắc chắn còn.”** Một token đã được phát hành có thể còn nằm trong client dù phiên đã bị kết thúc; bên nhận cần cơ chế xác minh phù hợp.

**“Cookie trên localhost đủ để kết luận về production.”** HTTPS, domain, site, proxy và chính sách trình duyệt trong môi trường thật có thể làm hành vi khác.

## 15. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành khi giải thích và đối chiếu được các bằng chứng sau:

- Thấy authorization request và kết quả quay về Account Console của đúng realm.
- Phân biệt cookie của giao dịch xác thực với trạng thái SSO đã được thiết lập.
- Tìm được phiên của `learner01` phía Keycloak và nhận ra client liên quan.
- Mô tả khác biệt giữa tải lại trang, tab cùng profile và profile độc lập.
- Quan sát logout từ client và kết thúc phiên từ phía quản trị mà không thao tác nhầm tài khoản.
- Phân biệt thời hạn access token, khả năng làm mới và thời gian sống của phiên.
- Ghi lại kết quả mà không sao chép bí mật từ Network hoặc Storage.

Lần đăng nhập đầu tạo ra một chuỗi bằng chứng ở nhiều nơi: request trong trình duyệt, cookie, kết quả token và bản ghi phiên của Keycloak. Đọc các bằng chứng cùng nhau giúp hiểu đúng SSO, quản trị phiên và hành vi đăng xuất trước khi tích hợp ứng dụng riêng.