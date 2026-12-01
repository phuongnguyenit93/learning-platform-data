# Xử lý nhiều tab và trạng thái authentication session

Người dùng mở hai ứng dụng dùng chung Keycloak trong hai tab. Cả hai cùng chuyển sang trang đăng nhập. Sau khi người dùng đăng nhập ở tab thứ nhất, tab thứ hai có thể tự tiếp tục mà không hỏi lại mật khẩu. Trong tình huống khác, tab thứ hai lại báo phiên xác thực đã hết hạn hoặc ứng dụng từ chối callback vì không tìm được state.

Các kết quả này liên quan đến nhiều lớp trạng thái khác nhau. Muốn xử lý đúng, cần phân biệt **lượt xác thực đang diễn ra tại Keycloak**, **phiên SSO đã đăng nhập**, **giao dịch OIDC tại ứng dụng** và **phiên ứng dụng sau đăng nhập**.

Nhiều tab cần được xem như một tình huống bình thường của nền tảng danh tính tập trung. Giải pháp là quản lý đúng phạm vi giao dịch và vòng đời trạng thái, không phải bỏ kiểm tra callback để làm thông báo lỗi biến mất.

## 1. Authentication session khác với phiên SSO

Một authentication session lưu trạng thái cần thiết khi quá trình xác thực còn đang diễn ra. Nó có thể chứa ngữ cảnh yêu cầu, client liên quan, bước đang chờ tương tác hoặc tiến độ xử lý của lượt xác thực.

Phiên SSO là trạng thái cho phép Keycloak nhận diện người dùng đã đăng nhập và tiếp tục xác thực các yêu cầu phù hợp mà không phải lặp toàn bộ thông tin xác thực.

| Loại trạng thái | Câu hỏi nó giải quyết |
|---|---|
| Authentication session | Lượt xác thực này đang ở bước nào và thuộc yêu cầu nào? |
| Authentication sub-session | Nhánh trạng thái của lượt đăng nhập ở tab/ngữ cảnh tương ứng là gì? |
| Phiên SSO người dùng | Người dùng đã có phiên đăng nhập trung tâm phù hợp chưa? |
| Giao dịch OIDC ở client | Callback này có thuộc đúng yêu cầu do ứng dụng khởi tạo không? |
| Phiên ứng dụng | Request hiện tại được ứng dụng chấp nhận dưới danh tính nào? |
| Access token | API có thể chấp nhận thông tin xác thực đã phát hành này theo chính sách không? |

Một người dùng có thể đang có SSO hợp lệ nhưng một trang login cũ đã mất authentication session. Ngược lại, một người chưa đăng nhập thành công vẫn có thể có authentication session trong lúc nhập mật khẩu hoặc OTP.

Do đó, lỗi “phiên xác thực hết hạn” không tự chứng minh người dùng đã bị đăng xuất khỏi mọi ứng dụng. Cũng không nên kết luận tài khoản đã đăng nhập chỉ vì trình duyệt đang giữ trạng thái cho một form login chưa hoàn tất.

## 2. Phiên gốc và sub-session theo tab

Keycloak mô tả việc tạo authentication session khi trang đăng nhập được mở, rồi tạo authentication sub-session cho lượt đăng nhập ở tab khác trong cùng trình duyệt. Mô hình này giúp giữ tiến độ riêng cho các lượt xác thực đang đồng thời diễn ra. [Authentication sessions của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Có thể hình dung:

```text
Ngữ cảnh trình duyệt dùng chung cookie
└── Authentication session gốc
    ├── Sub-session A
    │   ├── Client: learning-portal
    │   └── Đang chờ: form mật khẩu
    └── Sub-session B
        ├── Client: exam-console
        └── Đang chờ: bước xác thực của yêu cầu B
```

Đây là sơ đồ khái niệm, không phải định dạng export hoặc cấu trúc dữ liệu để ứng dụng tự sửa.

Sub-session riêng không làm mỗi tab thành một trình duyệt độc lập. Các tab cùng hồ sơ vẫn có thể chia sẻ cookie Keycloak và cùng chịu ảnh hưởng của việc tạo, thay đổi hoặc kết thúc phiên SSO.

### Mở lượt đăng nhập mới khác với sao chép trang đang dở

Hai thao tác cần được kiểm thử riêng:

- Tab A và tab B bắt đầu từ hai yêu cầu đăng nhập mới do ứng dụng tạo.
- Người dùng sao chép một URL ở giữa luồng hoặc nhân đôi trang login đang dở.

Một URL tương tác ở giữa flow có thể tham chiếu cùng trạng thái và bước đang chờ. Sao chép URL đó không bảo đảm đã tạo ra một giao dịch mới độc lập.

Không hướng dẫn người dùng bookmark form nhập OTP hoặc URL hành động trung gian để dùng lại sau này. Điểm vào bền vững nên là URL ứng dụng hoặc chức năng bắt đầu đăng nhập, từ đó thư viện tạo một yêu cầu mới hợp lệ.

## 3. Khi tab đầu đăng nhập xong, tab khác có thể tự tiếp tục

Tài liệu Keycloak mô tả việc các trang đăng nhập ở tab khác tự khởi động lại xác thực sau khi một tab đã đăng nhập thành công. Khi đó, SSO vừa được tạo thường giúp các yêu cầu còn lại hoàn tất và quay về client. Các trường hợp như `prompt=login`, yêu cầu step-up mạnh hơn hoặc authentication session đã hết hạn có thể tạo hành vi khác. [Đăng nhập trên nhiều tab trong Keycloak](https://www.keycloak.org/docs/26.7.0/server_admin/).

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant T1 as Tab A
    participant T2 as Tab B
    participant K as Keycloak
    T1->>K: Yêu cầu đăng nhập A
    K-->>T1: Trang login cho lượt A
    T2->>K: Yêu cầu đăng nhập B
    K-->>T2: Trang login cho lượt B
    U->>T1: Hoàn tất xác thực
    T1->>K: Gửi dữ liệu bước cuối
    K->>K: Tạo hoặc hoàn tất phiên SSO phù hợp
    K-->>T1: Kết quả cho client A
    T2->>K: Tiếp tục hoặc restart theo cơ chế trang login
    K->>K: Xét SSO và yêu cầu riêng của B
    K-->>T2: Kết quả hoặc challenge mà B còn cần
```

Không nên hiểu cơ chế này thành “mọi tab dùng chung một callback” hoặc “tab B được miễn mọi yêu cầu riêng”. Mỗi client vẫn cần xử lý đúng kết quả của yêu cầu do nó khởi tạo. Nếu B yêu cầu độ mới xác thực hoặc mức bảo đảm cao hơn, SSO hiện có chưa chắc đáp ứng.

Nếu theme đăng nhập hoặc lớp tích hợp đã được tùy biến, hành vi nhiều tab cũng cần được kiểm thử. Không mặc định một trang tự dựng chỉ giữ giao diện giống Keycloak sẽ giữ nguyên mọi cơ chế tương tác của trang được hỗ trợ.

## 4. Ứng dụng vẫn cần một giao dịch riêng cho mỗi yêu cầu

Keycloak quản lý trạng thái ở phía nhà cung cấp danh tính. Ứng dụng cũng phải quản lý trạng thái mà nó dùng để kiểm tra lượt quay về.

Trong OIDC Authorization Code Flow, các dữ liệu giao dịch thường cần quan tâm gồm:

| Dữ liệu | Vai trò |
|---|---|
| `state` | Liên kết yêu cầu và callback theo thiết kế an toàn của client |
| `nonce`, nếu được sử dụng | Liên kết kết quả ID token với giao dịch tương ứng |
| PKCE `code_verifier` | Chứng minh client đang đổi code theo challenge của giao dịch |
| Issuer và client dự kiến | Ngăn áp dụng kết quả vào sai nhà cung cấp hoặc client |
| Redirect URI | Ngữ cảnh callback đã được cấu hình cho yêu cầu |
| Thời điểm và trạng thái giao dịch | Giới hạn vòng đời và ngăn xử lý lại |
| Trang đích nội bộ | Đưa người dùng trở về chức năng phù hợp sau thành công |

Các giá trị bảo vệ phải được tạo, lưu và kiểm tra theo thư viện và profile giao thức đang dùng. RFC 9700 yêu cầu PKCE challenge hoặc nonce dùng cho việc ràng buộc giao dịch phải đặc thù cho từng giao dịch và được gắn an toàn với client cùng ngữ cảnh người dùng đã bắt đầu nó. [OAuth Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

Không coi mã nhận diện tab trong URL nội bộ của Keycloak, nếu có, là vật thay thế cho `state`, `nonce` hoặc PKCE của ứng dụng. Các định danh đó phục vụ những phạm vi và cơ chế khác nhau.

## 5. Lỗi ghi đè một ô state dùng chung

Xét một ứng dụng lưu duy nhất các giá trị `currentState` và `currentVerifier` cho toàn bộ trình duyệt:

```text
T0  Tab A bắt đầu login A
    currentState = state-A
    currentVerifier = verifier-A

T1  Tab B bắt đầu login B
    currentState = state-B
    currentVerifier = verifier-B

T2  Callback A quay về trước
    Ứng dụng so state-A với currentState đang là state-B
    → không khớp
```

Keycloak có thể xử lý đúng cả hai lượt. Lỗi nằm ở việc client đã làm mất trạng thái của A.

Một biến toàn cục trong backend session, một khóa localStorage cố định hoặc một cookie chỉ chứa “giao dịch mới nhất” đều có thể gây ra kiểu xung đột này. Nó có thể xuất hiện ngay cả khi chỉ có một ứng dụng và một client ID.

### Mô hình lưu theo giao dịch

Thay vì một ô dùng chung, cần cơ chế có thể phân biệt từng giao dịch đang chờ, ví dụ:

```text
Các giao dịch được ràng buộc với ngữ cảnh trình duyệt
├── state-A → transaction A
│   ├── issuer/client dự kiến
│   ├── nonce và PKCE context tương ứng
│   └── trạng thái PENDING, thời hạn riêng
└── state-B → transaction B
    ├── issuer/client dự kiến
    ├── nonce và PKCE context tương ứng
    └── trạng thái PENDING, thời hạn riêng
```

Đây là mô hình thiết kế, không phải khuyến nghị tự triển khai OIDC từ đầu. Nên dùng cơ chế quản lý giao dịch của thư viện đã được kiểm chứng và xác minh nó hỗ trợ số lượng yêu cầu đồng thời mà sản phẩm cho phép.

Nếu kiến trúc cố ý chỉ cho một giao dịch đăng nhập hoạt động tại một thời điểm, ứng dụng phải điều phối hoặc hủy giao dịch cũ rõ ràng. Không để chính sách “giao dịch mới nhất thắng” trở thành hệ quả tình cờ của việc ghi đè dữ liệu.

### Cẩn thận khi chọn nơi lưu

- Bộ nhớ JavaScript thường thuộc từng tab và mất khi ngữ cảnh bị tải lại.
- sessionStorage thường có phạm vi riêng theo ngữ cảnh duyệt, nhưng việc nhân đôi hoặc mở tab từ tab khác có thể có chi tiết sao chép ban đầu cần kiểm thử.
- localStorage được chia sẻ theo origin nên dễ tạo xung đột nếu dùng khóa cố định.
- Cookie và backend session có thể được nhiều tab cùng dùng, nên bên trong vẫn cần mô hình phân biệt giao dịch.

Không có nơi lưu nào tự làm dữ liệu an toàn chỉ vì tên nó có chữ “session”. Phải xem vòng đời, khả năng truy cập, phạm vi chia sẻ và cách thư viện liên kết với người dùng.

## 6. Callback phải xử lý đúng một lần và đúng ngữ cảnh

Một callback có thể bị tải lại, gửi lặp, mở ở tab khác hoặc quay về sau khi người dùng đã bắt đầu một lượt đăng nhập mới. Client cần có quy tắc cho tất cả tình huống ấy.

Ví dụ giả mã về trách nhiệm, không thay thế xử lý OIDC của thư viện:

```text
handleCallback(response):
    tìm giao dịch bằng giá trị liên kết đã nhận
    kiểm tra giao dịch thuộc đúng ngữ cảnh trình duyệt/client/issuer
    kiểm tra giao dịch chưa hết hạn và chưa bị hủy
    chiếm quyền xử lý giao dịch bằng thao tác nguyên tử

    xử lý phản hồi giao thức theo thư viện OIDC
    dùng đúng nonce và PKCE context của giao dịch
    không sử dụng token trước khi các kiểm tra bắt buộc thành công

    kiểm tra kết quả còn phù hợp với vòng đời phiên ứng dụng hiện tại
    thiết lập phiên theo chính sách xử lý đồng thời
    đánh dấu hoàn tất và dọn dữ liệu tạm cần thiết
```

Nếu hai request cùng nhận callback của một giao dịch, chỉ một request được phép thực hiện phần thiết lập kết quả. “Đọc trạng thái chưa xử lý rồi ghi sau” có thể không đủ khi hai instance chạy đồng thời; cần cơ chế claim hoặc giao dịch dữ liệu phù hợp.

### Không lấy dữ liệu gần giống để chữa state mismatch

Khi không tìm được giao dịch, không thử lần lượt verifier của mọi tab cho đến khi một giá trị hoạt động. Không chấp nhận callback dựa vào email người dùng hoặc tên client nhìn có vẻ đúng. Cũng không bỏ kiểm tra `state` chỉ vì SSO đã tồn tại.

Ứng dụng cần từ chối kết quả không liên kết được, dọn đúng phần dữ liệu liên quan nếu xác định được, rồi cung cấp cách bắt đầu một yêu cầu mới an toàn.

Nếu có lỗi mạng khi đổi code, có thể chưa biết bên phát hành đã tiêu thụ code hay chưa. Không phát lại vô hạn callback cũ để che lỗi. Khi cần khởi động lại, tạo giao dịch mới với ngữ cảnh bảo vệ mới theo cơ chế thư viện.

### Chỉ dọn giao dịch đã kết thúc

Hoàn tất A không có nghĩa được xóa tất cả giao dịch PENDING của B, C. Một lệnh dọn toàn bộ kho OIDC sau mỗi callback có thể tái tạo xung đột nhiều tab dù bước lưu ban đầu đã đúng.

Các giao dịch bỏ dở cần được dọn theo thời hạn hoặc trạng thái hủy, với giới hạn số lượng hợp lý để tránh tích lũy không kiểm soát.

## 7. Phân biệt các loại timeout

Nhiều thông báo liên quan thời gian có thể bị gọi chung là “hết phiên”, nhưng nguyên nhân khác nhau:

| Mốc thời gian | Phạm vi cần xem |
|---|---|
| Login timeout | Tổng thời gian dành cho quá trình đăng nhập |
| Login action timeout | Thời gian dành cho một trang hoặc hành động trong quá trình xác thực theo cấu hình |
| Hạn giao dịch tại ứng dụng | Thời gian client còn chấp nhận dữ liệu liên kết của lượt login |
| Hạn authorization code | Thời gian có thể đổi code theo giao thức |
| SSO Session Idle/Max | Vòng đời phiên người dùng đã đăng nhập |
| Hạn access token | Thời gian token đã phát hành có thể còn được chấp nhận |

Keycloak tách Login timeout và Login action timeout với các giới hạn phiên và token khác. Vì vậy, tăng hạn access token không phải cách sửa trực tiếp một trang OTP đã mất lượt xác thực đang chờ. [Các timeout của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

Ví dụ:

```text
Tab B mở trang login rồi bị để đó quá lâu.
Tab A hoàn tất đăng nhập và có SSO.
Tab B cố tiếp tục trạng thái xác thực cũ.
Authentication session của B có thể không còn dùng được.
```

Lúc này, cần tạo hoặc khởi động lại yêu cầu xác thực phù hợp, chứ không coi form cũ là bằng chứng còn một giao dịch hợp lệ.

Client cũng có thể hết hạn dữ liệu giao dịch trước khi Keycloak trả kết quả. Nếu thời hạn ở hai phía không phù hợp trải nghiệm cần hỗ trợ, người dùng sẽ gặp lỗi sau một hành động hợp lệ nhưng kéo dài. Cần xem cả hai phía và tránh tăng timeout một cách không giới hạn.

## 8. Restart an toàn thay vì lặp chuyển hướng vô hạn

Keycloak mô tả khả năng client nhận lỗi authentication session hết hạn rồi gửi lại yêu cầu OIDC/SAML. SSO đã được tạo ở tab khác có thể giúp yêu cầu mới hoàn tất mà người dùng không nhập lại thông tin. Một số tích hợp được hỗ trợ có xử lý trường hợp này sẵn. [Xử lý phiên xác thực hết hạn khi dùng nhiều tab](https://www.keycloak.org/docs/latest/server_admin/).

Ứng dụng tự có tầng điều phối cần giữ các nguyên tắc:

1. Chỉ xử lý restart cho tình huống được nhận diện và hỗ trợ.
2. Tạo một giao dịch mới, không tái dùng tùy ý state hoặc PKCE context đã mất hiệu lực.
3. Giới hạn số lần thử tự động trong cùng một lần tương tác.
4. Giữ trang đích sau login bằng dữ liệu nội bộ đã được kiểm soát.
5. Nếu tiếp tục thất bại, dừng vòng lặp và hiển thị hành động đăng nhập lại rõ ràng.

Không diễn giải mọi lỗi thành “gửi lại login ngay”. Lỗi client, redirect URI, cấu hình issuer, người dùng hủy hoặc lỗi chính sách có thể không được giải quyết bằng retry.

Một vòng lặp thường gặp:

```text
Callback không tìm được state
        ↓
Ứng dụng tự login
        ↓
Tab khác ghi đè state
        ↓
Callback lại không tìm được state
```

Tăng số lần retry không sửa được nguyên nhân ghi đè. Cần sửa mô hình giao dịch và quyền cập nhật trạng thái.

## 9. Đăng nhập đồng thời và thay đổi danh tính

Các tab cùng hồ sơ có thể chia sẻ trạng thái SSO của realm. Vì vậy, không dùng nhiều tab cùng hồ sơ như cách bảo đảm hai tài khoản độc lập hoàn toàn.

Giả sử:

- Tab A đang có phiên ứng dụng dưới người dùng U1.
- Tab B bắt đầu thao tác chuyển tài khoản và xác thực dưới U2.
- Một callback cũ từ A quay về muộn.

Ứng dụng cần có chính sách cho việc kết quả muộn có được thay đổi phiên hiện tại không. Đặc biệt, backend session cookie dùng chung giữa tab có thể làm tác động của một callback lan tới tab khác dù giao dịch OIDC đã được phân biệt đúng.

Các lựa chọn thiết kế có thể gồm:

| Chính sách | Điều phải thể hiện rõ |
|---|---|
| Chấp nhận lần hoàn tất đầu tiên | Kết quả muộn không được tự ý đổi danh tính đã thiết lập |
| Cho phép chuyển tài khoản có chủ đích | Giao dịch chuyển tài khoản có ngữ cảnh và xác nhận phù hợp |
| Chỉ cho một lượt tương tác hoạt động | Tab khác được điều phối hoặc thông báo trạng thái thay vì âm thầm ghi đè |

Không có một lựa chọn mặc định phù hợp mọi ứng dụng. Điều không nên xảy ra là “callback đến cuối tự thắng” chỉ vì mọi request cùng ghi một trường `currentUser`.

Nếu cần hai tài khoản hoạt động độc lập để kiểm thử hoặc vận hành, dùng các hồ sơ trình duyệt, ngữ cảnh cách ly hoặc thiết bị phù hợp. Sau khi chuyển danh tính, các cache giao diện và dữ liệu gắn với tài khoản cũ cũng phải được xử lý.

## 10. Logout trong khi tab khác vẫn đang login

Đây là một trường hợp cạnh tranh khác với việc hai login cùng diễn ra:

```text
T0  Tab A bắt đầu login, còn đang chờ phản hồi.
T1  Tab B thực hiện logout và dọn phiên ứng dụng.
T2  Callback login cũ của A quay về.
T3  Nếu ứng dụng chấp nhận vô điều kiện, phiên có thể xuất hiện lại.
```

Cần có ranh giới vòng đời ở ứng dụng. Một giao dịch được tạo trước khi người dùng chủ động logout có thể phải bị hủy hoặc không còn được phép thiết lập phiên, tùy chính sách sản phẩm.

Một cách biểu diễn là thế hệ xác thực:

```text
Giao dịch A được tạo ở thế hệ 7.
Logout làm thế hệ hiện tại chuyển sang 8.
Kết quả của A quay về với thế hệ 7.
Ứng dụng không dùng nó để khôi phục phiên của thế hệ 8.
```

Đây là kiểm soát của client/ứng dụng, không phải thay thế kiểm tra giao thức. Nếu nhiều instance backend cùng xử lý, thế hệ hoặc trạng thái hủy cần được chia sẻ theo mô hình nhất quán.

Thông báo giữa tab như BroadcastChannel có thể giúp đồng bộ giao diện, nhưng không phải bằng chứng đủ để backend tin một phiên đã bị hủy. Nên truyền tín hiệu tối thiểu, tránh phát token, code hoặc verifier giữa các tab chỉ để làm trạng thái giống nhau.

## 11. Quan sát và chẩn đoán đúng lớp lỗi

| Triệu chứng | Lớp trạng thái cần kiểm tra |
|---|---|
| Callback báo state mismatch khi mở hai tab | Kho giao dịch OIDC có bị ghi đè hoặc xóa toàn bộ không? |
| Code không đổi được ở tab thứ hai | Có dùng sai verifier, code đã bị dùng hoặc giao dịch đã hết hạn không? |
| Tab cũ báo phiên xác thực hết hạn | Authentication session và thời gian của trang/flow |
| Tab khác tự hoàn tất login sau tab đầu | Cơ chế restart và SSO có đang hoạt động đúng không? |
| Tab khác vẫn yêu cầu yếu tố bổ sung | Có prompt hoặc yêu cầu step-up riêng không? |
| Đăng nhập lại sau logout ngoài ý muốn | Callback cũ còn quyền thiết lập phiên hay route tự login không? |
| Danh tính thay đổi giữa các tab | Cookie phiên dùng chung và chính sách chuyển tài khoản |
| Chỉ một số instance gặp lỗi callback | Kho giao dịch, cấu hình và khả năng chia sẻ trạng thái giữa instance |
| Nhân đôi tab gây lỗi nhưng mở từ ứng dụng thì không | Hai tab có đang dùng lại cùng URL hành động trung gian không? |

Log nên có mã tương quan đã được bảo vệ, client, issuer dự kiến, trạng thái giao dịch, thời điểm tạo/hết hạn, instance xử lý và kết quả phân loại. Không ghi code, verifier, token hoặc URL hành động chứa dữ liệu nhạy cảm nguyên vẹn.

Các giá trị như state có vai trò bảo vệ giao dịch; nếu cần tương quan log, dùng dạng băm hoặc định danh nội bộ phù hợp. Không biến dữ liệu tương quan thành một tập bản sao đầy đủ của mọi yêu cầu xác thực.

Không dùng IP hoặc User-Agent làm định danh duy nhất của tab. Nhiều tab cùng thiết bị có thể giống nhau hoàn toàn ở các thuộc tính này; nhiều người dùng cũng có thể dùng chung địa chỉ mạng.

## 12. Ma trận kiểm thử nhiều tab

Các ca sau nên được chạy trên môi trường có thể quan sát và khôi phục trạng thái rõ ràng:

| Kịch bản | Tiêu chí cần xác minh |
|---|---|
| Hai tab cùng client bắt đầu login mới | Mỗi callback dùng đúng giao dịch, không ghi đè state/verifier |
| Hai tab thuộc hai client | Kết quả không bị áp dụng sang sai client hoặc redirect context |
| Tab A hoàn tất trước B | B tiếp tục theo SSO và yêu cầu riêng, không dùng callback của A |
| Tab B có `prompt=login` | Không suy SSO ở A luôn đủ để B bỏ tương tác |
| Tab B yêu cầu mức xác thực cao hơn | Nghĩa vụ bổ sung của B còn được thực thi |
| Tab B bị bỏ dở quá timeout | Có đường restart an toàn hoặc thông báo rõ ràng |
| Callback A quay về sau khi B tạo giao dịch mới | Không lấy giao dịch mới nhất để xác minh A |
| Tải lại callback đã dùng | Không đổi code hay thiết lập phiên lặp ngoài ý muốn |
| Hai instance nhận cùng callback | Chỉ một lần xử lý được quyền hoàn tất giao dịch |
| Nhân đôi tab login đang dở | Xử lý trạng thái dùng lại an toàn, không giả định đó là yêu cầu mới |
| Logout trong lúc tab khác còn login | Kết quả cũ không tự khôi phục phiên ngoài chính sách |
| Hai tab thử hai tài khoản | Hành vi danh tính và cookie dùng chung đúng chính sách sản phẩm |
| Đóng tab rồi quay lại từ lịch sử | Không tin URL cũ như một giao dịch còn hiệu lực |
| Mất mạng khi đổi code | Không lặp callback vô hạn hoặc bỏ kiểm tra liên kết |
| Hoàn tất A trong khi B vẫn PENDING | Việc dọn A không xóa nhầm dữ liệu giao dịch B |

Một tích hợp nhiều tab đúng cần giữ độc lập **giao dịch đang chờ**, đồng thời thừa nhận sự chia sẻ **cookie và SSO của trình duyệt**. Khi phân biệt được hai phạm vi ấy, đội phát triển có thể giải thích được việc tab khác tự đăng nhập, xử lý lỗi hết hạn bằng yêu cầu mới và ngăn callback muộn thay đổi phiên ngoài ý định.