# Session và token sau sự cố

Một hệ thống có thể khôi phục cơ sở dữ liệu, khởi động lại API và định tuyến lưu lượng sang vùng dự phòng nhưng vẫn **chưa an toàn để phục vụ** nếu phiên đăng nhập và token cũ còn được chấp nhận sai cách. Khi tài khoản bị chiếm, khóa ký bị lộ, hệ thống xác thực gặp sự cố hoặc dữ liệu được phục hồi từ bản sao lưu cũ, câu hỏi quan trọng là: **ai còn được truy cập, với bằng chứng nào, trong bao lâu và theo trạng thái thu hồi nào?**

**Session và token sau sự cố** thuộc chương **Resilience và recovery** của module **Secure Design Principles**. Chủ đề kết hợp tính sẵn sàng với các nguyên tắc thiết kế an toàn: **đặc quyền tối thiểu**, **mặc định từ chối**, **phòng vệ chiều sâu**, **xác định ranh giới tin cậy**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ hệ thống**. Mục tiêu không chỉ đưa dịch vụ hoạt động trở lại mà còn ngăn sự cố làm hồi sinh quyền truy cập đã bị thu hồi.

> **Nguyên tắc cốt lõi:** khôi phục hạ tầng không tự đồng nghĩa với khôi phục độ tin cậy của mọi session, access token, refresh token hoặc khóa đã tồn tại trước sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt session phía server, cookie phiên, access token, refresh token, ID token và token định danh workload trong quá trình ứng cứu và khôi phục.
2. Chọn chiến lược **giữ hiệu lực, thu hồi có chọn lọc, yêu cầu đăng nhập lại hoặc vô hiệu hóa hàng loạt** theo mức độ và phạm vi sự cố.
3. Thiết kế nguồn trạng thái thu hồi, cơ chế thay đổi phiên bản phiên và đồng bộ giữa cache, vùng triển khai, API Gateway, resource server và Identity Provider (IdP).
4. Giải thích giới hạn thu hồi của JWT tự kiểm chứng, luồng xoay vòng refresh token và xử lý khóa ký bị lộ.
5. Thiết kế hành vi an toàn khi IdP, kho session, dịch vụ introspection, JWKS hoặc mạng liên vùng không khả dụng.
6. Kiểm thử phục hồi từ backup, chuyển vùng, concurrent refresh, token replay và audit để bảo đảm quyền đã bị hủy không được cấp lại ngoài ý muốn.

## 1. Một sự cố thường ảnh hưởng nhiều lớp trạng thái xác thực

Xét một nền tảng thương mại điện tử có khách hàng đăng nhập qua IdP, Gateway tiếp nhận request, các API kiểm tra access token và BFF lưu session. Sau một sự cố, đội vận hành chuyển traffic sang vùng dự phòng bằng dữ liệu backup tạo trước sự cố 20 phút.

Trước khi chuyển vùng, đội bảo mật đã thu hồi phiên của tài khoản `user-42` vì nghi bị chiếm và thay đổi quyền của `operator-9`. Nếu vùng dự phòng chỉ khôi phục snapshot session/quyền cũ, tài khoản đã bị khóa có thể **đăng nhập trở lại bằng cookie cũ** hoặc token cũ dù cơ sở dữ liệu nghiệp vụ đã phục hồi thành công.

| Thành phần | Trạng thái cần phân biệt | Rủi ro sau sự cố |
|---|---|---|
| **Session phía server** | Session ID, subject, trạng thái thu hồi, thời điểm tạo, cấp xác thực, hết hạn | Backup cũ làm sống lại session đã hủy; session fixation |
| **Cookie phiên** | Bằng chứng tham chiếu tới session, thuộc tính bảo vệ | Cookie bị lấy cắp tiếp tục dùng nếu server còn chấp nhận |
| **Access token** | Chủ thể, audience, scope, issuer, thời hạn, bằng chứng sở hữu khóa nếu có | JWT cũ vẫn hợp lệ theo chữ ký; token bị lộ tiếp tục gọi API |
| **Refresh token** | Grant/session liên quan, token family, lịch sử rotation, trạng thái thu hồi | Bản sao cũ được dùng để phát access token mới sau khi đã thu hồi |
| **ID token** | Bằng chứng xác thực cho OIDC client, không phải quyền gọi API | Bị dùng sai làm bearer token của resource server |
| **Khóa ký và JWKS** | Phiên bản khóa, trạng thái tin cậy, thời điểm công bố/thu hồi | Resource server tiếp tục tin khóa đã lộ hoặc không nhận khóa mới |
| **Token workload/service** | Danh tính máy, scope, certificate/credential, TTL | Service bị chiếm tiếp tục thay mặt workload đã phục hồi |
| **Cache chính sách/quyền** | Roles, groups, revocation marker, policy version | Cho phép dựa trên thông tin lỗi thời |

**Không đánh đồng thời điểm hết hạn của token với trạng thái an toàn của tài khoản.** Một JWT chưa hết hạn có thể phải bị từ chối ngay vì đã lộ; một cookie chưa hết hạn có thể tham chiếu tới session đã bị hủy. Ngược lại, nếu IdP tạm mất kết nối, các session đã được xác thực vẫn có thể tiếp tục trong một thời gian giới hạn **chỉ khi chính sách và cơ chế kiểm tra còn đáng tin**.

## 2. Phân biệt các loại bằng chứng và cách thu hồi

| Loại | Ai phát hành / lưu? | Resource server kiểm chứng ra sao? | Cơ chế thu hồi cần tính đến |
|---|---|---|---|
| Session ID trong cookie | Ứng dụng/BFF; trạng thái nằm phía server | Tìm session, kiểm tra hạn, thu hồi, principal, mức xác thực | Xóa/invalidate bản ghi session hoặc tăng version bảo mật |
| JWT access token | Authorization Server/IdP | Kiểm tra chữ ký, issuer, audience, thời gian, scope và chính sách | TTL ngắn; revocation state/epoch/introspection nếu cần thu hồi trước hạn |
| Opaque access token | Authorization Server | Tra introspection hoặc trạng thái từ nguồn có thẩm quyền | Authorization Server có thể đánh dấu inactive; cần cơ chế kiểm tra đủ mới |
| Refresh token | Authorization Server | Chỉ gửi tới token endpoint đúng client/grant | Thu hồi grant/token family, rotation và replay detection |
| ID token | OpenID Connect Provider | Client kiểm tra theo OIDC, audience là client | Không dùng để gọi API; kiểm soát session đăng nhập riêng |
| Client credentials / workload token | IdP/workload issuer | Xác thực identity workload, audience, scope, TTL | Thu hồi credential/quyền, khóa/certificate, token đang còn hạn |

**Logout, revoke và expire là ba việc khác nhau.** Người dùng bấm logout làm ứng dụng kết thúc phiên đã biết; thu hồi là quyết định phía hệ thống không còn chấp nhận bằng chứng; hết hạn là ranh giới thời gian đã được phát hành. Một thao tác logout ở BFF không tự động khiến JWT đã phát hành cho API bên thứ ba mất hiệu lực, trừ khi có cơ chế liên kết/thu hồi hỗ trợ.

### 2.1. Đường đi của một request sau khi phục hồi

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as BFF / Session PEP
    participant S as Session Store
    participant A as Resource API
    participant R as Revocation / Policy State
    U->>B: Cookie session + yêu cầu
    B->>S: Tra phiên, expiry, revoked, auth epoch
    S-->>B: Trạng thái hiện tại đáng tin
    alt Session bị hủy, quá hạn hoặc không xác minh được
        B-->>U: Từ chối / yêu cầu xác thực lại
    else Session hợp lệ
        B->>A: Access token đúng audience qua TLS
        A->>A: Kiểm tra issuer, signature, exp, aud, scope
        A->>R: Kiểm tra trạng thái thu hồi nếu policy yêu cầu
        R-->>A: Epoch / trạng thái / quyền hiện hành
        alt Bằng chứng còn hợp lệ và đủ quyền
            A-->>B: Kết quả theo quyền
            B-->>U: Phản hồi
        else Token bị thu hồi hoặc không đủ điều kiện
            A-->>B: 401 / 403
            B-->>U: Đăng nhập lại / từ chối
        end
    end
```

Sơ đồ là một **phương án kiến trúc**. Hệ thống khác có thể dùng opaque token và introspection, hoặc token kiểm chứng cục bộ kết hợp dữ liệu thu hồi được đồng bộ. Điểm bắt buộc là **trạng thái tin cậy sau sự cố không được bị thay thế bằng snapshot cũ mà không có kiểm soát**.

## 3. Phân loại sự cố trước khi quyết định giữ hay thu hồi phiên

Không phải mọi lần deploy lỗi đều cần buộc toàn bộ khách hàng đăng nhập lại. Ngược lại, không thể chỉ restart service sau khi khóa ký token bị lộ.

| Loại sự cố | Nguy cơ với phiên/token | Hướng xử lý ban đầu |
|---|---|---|
| API hoặc vùng hạ tầng ngừng hoạt động, không có bằng chứng lộ danh tính | Thường là mất khả năng kiểm tra hoặc đồng bộ | Giữ các session hợp lệ nếu trạng thái xác thực/thu hồi còn tin cậy; kiểm tra nhất quán trước nhận traffic |
| Mất/khôi phục session store từ backup | Snapshot có thể chứa session đã bị thu hồi | Đối chiếu revocation/epoch và không cho snapshot lỗi thời tạo lại quyền |
| Một tài khoản bị chiếm hoặc cookie/session bị lấy cắp | Bằng chứng cụ thể bị lộ | Thu hồi session/grant của tài khoản; yêu cầu tái xác thực, đánh giá thiết bị và token liên quan |
| Refresh token reuse/replay được phát hiện | Một nhánh token family có thể bị lấy cắp | Thu hồi token family/grant liên quan theo chính sách, bắt đăng nhập lại |
| Khóa ký access token hoặc IdP bị xâm phạm | Có thể phát hành token giả thuộc phạm vi khóa | Cô lập nguồn phát hành, thay khóa, ngừng tin khóa lộ theo kế hoạch khẩn, thu hồi/sàng lọc token chịu ảnh hưởng |
| Bí mật/certificate workload bị lộ | Service giả mạo máy hoặc leo thang quyền | Thu hồi/thay credential, giảm quyền workload, kiểm tra token đã cấp và tác động |
| Thay đổi quyền/khóa tài khoản trước failover | Dữ liệu quyền ở vùng dự phòng có thể cũ | Ưu tiên trạng thái quyền/thu hồi mới nhất hoặc từ chối thao tác nhạy cảm khi không xác định được |
| Mất IdP/introspection/revocation store | Không xác minh được một số bằng chứng/điều kiện | Chính sách suy giảm có hạn cho luồng ít rủi ro; từ chối các thao tác cần quyết định mới |

**Chọn phạm vi nhỏ nhất vẫn bảo đảm an toàn**: có thể chỉ vô hiệu hóa một session, toàn bộ phiên của một user, một OAuth grant, tất cả token ký bằng một khóa hoặc tất cả phiên của một hệ thống, tùy bằng chứng. Phạm vi quá rộng ảnh hưởng tính sẵn sàng; phạm vi quá hẹp để lại truy cập trái phép.

## 4. Mô hình thu hồi phiên phía server

Với session lưu tại server, cookie thường chứa một **session ID ngẫu nhiên khó đoán**, còn server giữ trạng thái xác thực. Tại mỗi điểm quyết định, service cần kiểm tra:

1. Session ID có tồn tại và còn trong giới hạn thời gian không?
2. Session có bị đánh dấu `revoked`, `disabled` hoặc `locked` không?
3. User/workload chủ sở hữu có còn active và có quyền hiện hành với hành động này không?
4. Session có còn đáp ứng yêu cầu `auth_time` và mức MFA cho thao tác nhạy cảm không?
5. Phiên có hợp lệ với **security epoch/session version** đang áp dụng không?

### 4.1. Security epoch để vô hiệu hóa toàn bộ phiên cũ

Một thiết kế là lưu tại nguồn tin cậy:

```text
UserSecurityState:
  userId = "user-42"
  sessionEpoch = 12
  accountDisabled = false

Session:
  sessionIdHash = "<hash-identifier>"
  userId = "user-42"
  issuedEpoch = 11
  expiresAt = "<trusted-expiry>"
  revoked = false
```

Ngay cả khi session được phục hồi với `revoked=false`, nó vẫn bị từ chối vì `issuedEpoch != sessionEpoch`. Khi cần vô hiệu hóa toàn bộ phiên của user, tăng epoch bằng thao tác nguyên tử trong **nguồn có thẩm quyền**, không phụ thuộc vào việc tìm và xóa hết từng session rải rác.

**Điều kiện then chốt:** epoch phải được giữ bền vững và không được **giảm xuống do restore**. Nếu kho epoch cũng được khôi phục từ cùng bản sao cũ, kỹ thuật này không có tác dụng; cần log/nguồn thu hồi được bảo vệ độc lập, checkpoint mới hơn hoặc quyết định bắt đăng nhập lại cho phạm vi không thể xác minh.

### 4.2. Các lớp bảo vệ cookie phiên

- Cookie nhạy cảm cần `Secure` và `HttpOnly`; đặt `SameSite` phù hợp luồng xác thực và CSRF defense.
- Chỉ đưa định danh phiên vào cookie, hạn chế dữ liệu cá nhân/role tự khai; kiểm tra phiên phía server.
- Đổi session ID sau đăng nhập, nâng quyền hoặc sự kiện thay đổi độ tin cậy để giảm *session fixation*; invalidation ID cũ có kiểm chứng.
- Dùng timeout không hoạt động và thời hạn tuyệt đối phù hợp rủi ro; không coi việc gia hạn cookie trên trình duyệt là đủ nếu session đã bị thu hồi phía server.
- Khi logout hoặc thu hồi, vô hiệu hóa phía server và xóa cookie ở client. Xóa cookie **đơn lẻ** không ngăn một bản cookie bị lấy cắp tiếp tục được gửi.
- Giới hạn session song song nếu chính sách yêu cầu; log sự kiện session mới, hủy và bất thường mà không log cookie hoặc session ID thô.

Cookie chống CSRF và SameSite không thay authentication/authorization. Cơ chế chống CSRF cần phù hợp luồng ứng dụng và không được giảm vì dịch vụ vừa phục hồi sau sự cố.

## 5. Access token: vì sao hết hạn ngắn vẫn chưa phải thu hồi tức thời?

Một JWT access token thường tự chứa `iss`, `sub`, `aud`, `exp` và quyền/claim. Nếu Resource API chỉ kiểm tra chữ ký và thời hạn thì token bị lộ có thể tiếp tục được dùng đến `exp`. Logout hoặc gỡ quyền tại IdP **không tự sửa nội dung JWT đã phát hành**.

Phải chọn rõ một trong các cơ chế:

| Cơ chế | Lợi ích | Giới hạn/cái giá |
|---|---|---|
| Access token sống ngắn, không có kiểm tra thu hồi trực tuyến | Resource server kiểm chứng cục bộ, latency thấp | Không thu hồi ngay trước `exp` nếu không bổ sung kiểm soát khác |
| Introspection/opaque token | Trạng thái có thể được Authorization Server kiểm tra tại thời điểm gọi | Phụ thuộc mạng và độ sẵn sàng của Authorization Server; cache phải có TTL |
| Revocation list theo `jti`/grant/session | Từ chối token cụ thể trước hạn | Cần bảo vệ, đồng bộ và giới hạn thời gian cache của trạng thái thu hồi |
| Epoch/`valid_after` theo user/grant | Vô hiệu hóa nhóm token phát hành trước mốc | Cần claim tương thích (`iat` hoặc version), bảo vệ clock/epoch, truy vấn trạng thái có thẩm quyền |
| Token ràng buộc người gửi (mTLS/DPoP khi hỗ trợ) | Giảm khả năng dùng token bị lộ mà thiếu khóa của client | Không giải quyết khóa client bị lộ; phụ thuộc xác minh đúng giao thức và ràng buộc |

Với token mang quyền nhạy cảm, hệ thống cần xác định **khoảng thu hồi tối đa chấp nhận được**. Nếu yêu cầu thu hồi trong vài giây, một JWT tự kiểm chứng sống 1 giờ **không đáp ứng** trừ khi Resource API có cơ chế thu hồi/chính sách bổ sung đủ mới.

### 5.1. Thứ tự xác minh JWT ở resource server

Trước khi dùng claim để cấp quyền:

1. Kiểm tra token đúng loại được chấp nhận; chỉ dùng issuer/thuật toán/khóa công khai **đã cấu hình tin cậy**.
2. Kiểm tra chữ ký và thuật toán được phép, xử lý `kid` qua bộ khóa tin cậy; không tải khóa tùy ý từ URL do token chỉ định.
3. Kiểm tra `iss`, `aud` dành riêng cho API, `exp`, `nbf` nếu có, và các ràng buộc profile như `typ` khi yêu cầu.
4. Kiểm tra scope/role cùng quyền trên tài nguyên, tenant và trạng thái user/workload.
5. Áp dụng revocation/session epoch hoặc introspection nếu chính sách yêu cầu; kiểm tra trạng thái có đủ mới.
6. Chỉ khi hoàn thành tất cả điều kiện mới tạo principal và thực thi hành động.

**Giải mã JSON payload không phải xác minh JWT.** Một token có chữ ký hợp lệ nhưng `aud` dành cho API khác cũng phải bị từ chối.

## 6. Refresh token sau sự cố và nguy cơ replay

Refresh token có thể tồn tại lâu hơn access token và cho phép phát hành token mới; vì vậy, nó là tài sản có giá trị cao khi tài khoản bị chiếm hoặc hệ thống phục hồi từ snapshot.

### 6.1. Rotation và token family

Với client và loại token phù hợp, **refresh token rotation** hoạt động theo nguyên tắc:

1. Client dùng refresh token `RT-1` tại token endpoint.
2. Authorization Server phát `RT-2` và **vô hiệu hóa `RT-1`** theo giao thức/thiết kế.
3. Nếu `RT-1` bị dùng lại trái quy tắc, hệ thống đánh dấu hành vi replay; tùy chính sách, thu hồi token family hoặc toàn bộ grant và yêu cầu tái xác thực.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant Store as Token Family Store
    C->>AS: Refresh với RT-1
    AS->>Store: Kiểm tra active + rotate nguyên tử
    Store-->>AS: RT-1 consumed, RT-2 active
    AS-->>C: Access token mới + RT-2
    Note over AS,Store: RT-1 không còn dùng được
    C->>AS: RT-1 bị gửi lại / attacker replay
    AS->>Store: Detect reuse theo token family
    Store-->>AS: Replay / compromised
    AS-->>C: Từ chối; thu hồi grant theo policy
```

Phải thiết kế cạnh tranh đồng thời: hai request refresh gần như cùng lúc cần được xử lý **nguyên tử**. Khi mạng mất phản hồi, client có thể không biết lần rotate đầu đã thành công; hệ thống cần quy định cụ thể cách xử lý retry/grace phù hợp giao thức mà không biến khoảng chấp nhận thành cửa sổ replay không kiểm soát.

### 6.2. Restore không được phục sinh refresh token

Giả sử `RT-1` đã bị tiêu thụ và `RT-2` đã cấp, nhưng vùng dự phòng khôi phục snapshot thời điểm `RT-1` còn active. Nếu không có trạng thái rotation/thu hồi mới hơn, `RT-1` lại được chấp nhận và kẻ tấn công có thể xin token mới.

Giải pháp thiết kế:

- Lưu trạng thái token family/grant ở kho nhất quán và có độ bền, sao chép giữa failure domain theo RPO có thể chấp nhận.
- Không sử dụng bản sao chỉ có khả năng *đọc* cũ làm authority cho thao tác phát hành refresh token mới.
- Giữ được sequence/version hoặc log sự kiện rotation và revocation có thể đối soát sau phục hồi.
- Nếu mất chuỗi trạng thái và không thể chứng minh token còn hợp lệ, **thu hồi phạm vi bị ảnh hưởng và yêu cầu đăng nhập lại**, thay vì cho phép token cũ dựa trên backup lỗi thời.
- Đánh giá cả trường hợp token còn sống trong cache, message, log và bản sao dữ liệu trước khi mở lại token endpoint.

Refresh token không nên được chuyển qua chuỗi microservice, ghi log, đưa vào URL hoặc hàng đợi công việc.

## 7. Sự cố khóa ký: thay khóa và ngừng tin khóa bị lộ

Khóa ký token là ranh giới tin cậy đặc biệt: nếu **private signing key** bị lộ, attacker có thể tạo token có chữ ký hợp lệ trong phạm vi mà resource server tin khóa đó. Chỉ đổi mật khẩu người dùng hoặc restart IdP không đủ.

### 7.1. Xoay khóa định kỳ khác với xử lý khóa bị lộ

| Tình huống | Hướng triển khai |
|---|---|
| **Rotation theo kế hoạch**, khóa cũ còn tin cậy | Công bố public key mới trước, phát token bằng key mới, giữ key cũ trong khoảng cần kiểm chứng token hợp lệ, rồi nghỉ khóa cũ theo lịch |
| **Khóa nghi bị lộ**, chưa rõ phạm vi | Cô lập việc ký, điều tra phạm vi và giảm thời gian chấp nhận khóa theo rủi ro; chuẩn bị chuyển sang key mới |
| **Khóa đã xác nhận bị lộ** | Ngừng tin khóa bị lộ theo quy trình khẩn, vô hiệu hóa token chịu ảnh hưởng hoặc yêu cầu re-auth, phát khóa mới; dự kiến ảnh hưởng khả dụng |

Khi xử lý khẩn cấp, **không giữ khóa đã lộ chỉ vì access token chưa hết hạn**. Phải có khả năng đẩy thay đổi trust sang Gateway, API và cache JWKS, đồng thời biết TTL/chính sách refresh thực tế của từng verifier. Nếu resource server vẫn dùng public key cũ từ cache quá lâu, việc đổi khóa ở IdP chưa ngăn token giả.

### 7.2. Quy trình khôi phục khóa an toàn

1. **Xác định phạm vi** issuer, `kid`, ứng dụng, environment, audience, thời gian phát hành và nơi lưu private key; đánh giá nguy cơ credential khác bị lộ cùng lúc.
2. **Ngừng quyền ký của thành phần bị chiếm**, thu hồi truy cập vào secret manager/KMS, khóa pipeline bị lợi dụng và cô lập tác nhân.
3. **Phát sinh khóa mới trong vùng tin cậy** phù hợp và quản lý quyền ký riêng; không copy private key mới qua ticket/chat.
4. **Công bố trust set mới** có xác thực nguồn; kiểm tra các verifier nhận đúng khóa, không chấp nhận thuật toán yếu hoặc URL khóa tùy ý.
5. **Vô hiệu hóa khóa lộ** ở verifier khi chiến lược khẩn yêu cầu; xác định danh sách token/grant/session cần hủy hoặc xác thực lại.
6. **Khôi phục phát hành** token bằng khóa mới, giám sát tỷ lệ xác thực thất bại và kiểm thử token giả/khóa cũ bị từ chối.
7. **Kiểm tra hậu sự cố**: log ký, quyền KMS, lịch sử deploy, đường phân phối JWKS, cache và khả năng tái phát.

Việc phát hành token mới cần tuân theo chính sách cấp quyền đang hiệu lực; **không cấp lại toàn bộ quyền cũ theo snapshot** nếu quyền đã bị thu hồi trong sự cố.

## 8. Khi IdP, session store hoặc revocation service không sẵn sàng

Khả năng phục hồi là một quyết định thiết kế có điều kiện. “Cho đăng nhập tạm bằng token không kiểm chứng” có thể biến lỗi hạ tầng thành leo thang quyền, trong khi “xóa mọi phiên khi có một request timeout” có thể gây gián đoạn toàn hệ thống.

### 8.1. Quyết định theo loại thao tác và độ tin cậy còn lại

| Hoạt động | Phụ thuộc cần thiết | Hành vi khi thiếu nguồn tin cậy |
|---|---|---|
| Đăng nhập mới | IdP/nguồn danh tính, cơ chế MFA khi cần | Không tự phát session giả; trả lỗi tạm thời và hướng dẫn thử lại |
| Refresh token mới | Token endpoint + trạng thái grant/rotation | Không phát token mới nếu không kiểm tra được token family/grant |
| Xem nội dung rủi ro thấp với session đã xác thực | Session còn hạn + revocation state đủ mới theo policy | Có thể tiếp tục trong cửa sổ suy giảm **đã phê duyệt** nếu kiểm chứng được và không vi phạm yêu cầu thu hồi |
| Đọc dữ liệu nhạy cảm, export, thay thông tin bảo mật | Principal, quyền hiện hành, session/revocation còn tin cậy | Từ chối nếu không xác minh được yêu cầu bắt buộc |
| Thay đổi IAM, cấp quyền admin, xóa dữ liệu | Xác thực mạnh và quyết định quyền mới | Fail closed; không tự bỏ qua MFA/PDP |
| Thao tác khôi phục hạ tầng | Quyền quản trị/break-glass đã chuẩn bị | Dùng đường khẩn có kiểm soát, ghi nhận và đối soát sau sự cố |

**Fail closed** nghĩa là không thực thi hành động chưa được chứng minh có quyền. Với request đã xác thực và chính sách cho phép sử dụng dữ liệu cache, cần quy định **độ mới tối đa** và hành động nào được phép; cache quá hạn không trở thành bằng chứng quyền vĩnh viễn.

### 8.2. Cache trạng thái thu hồi

Một API dùng revocation cache có thể giảm độ trễ và tránh gọi IdP mỗi request, nhưng cần xác định:

- Tính mới tối đa của trạng thái và thời gian chấp nhận dữ liệu lỗi thời theo từng loại thao tác.
- Cơ chế invalidation khi user bị khóa, token family bị thu hồi hoặc security epoch thay đổi.
- Phân biệt “không thấy token trong danh sách thu hồi **đã cập nhật**” với “không truy cập được danh sách thu hồi”.
- Khi cache trống hoặc hết hạn, hệ thống nào được phép từ chối, truy vấn lại hoặc suy giảm theo policy.
- Đồng bộ giữa nhiều Gateway, resource API, BFF và các vùng dự phòng để tránh khu vực A từ chối nhưng khu vực B vẫn cho vào.

Không bao giờ coi lỗi mạng khi tra revocation là câu trả lời “token hợp lệ” nếu cơ chế thu hồi là điều kiện bắt buộc của hành động.

## 9. Disaster recovery và tính nhất quán trạng thái danh tính

Mục tiêu khôi phục gồm cả **RTO** (thời gian khôi phục mục tiêu) lẫn **RPO** (mức mất dữ liệu chấp nhận được). Nhưng với trạng thái xác thực, cần thêm câu hỏi: **RPO có cho phép phục sinh session/token đã thu hồi hay không?**

Trong một số hệ thống, mất vài phút dữ liệu phân tích là chấp nhận được; mất vài phút **revocation events** có thể làm phát lại quyền truy cập trái phép. Vì vậy, yêu cầu RPO của trạng thái bảo mật có thể **nghiêm ngặt hơn** RPO của dữ liệu nghiệp vụ thông thường.

### 9.1. Những nguồn phải kiểm tra trước failover

| Trạng thái | Cần bảo đảm sau khôi phục |
|---|---|
| Khóa tài khoản, mức MFA, trạng thái active | Không phục hồi về phiên bản trước khi khóa hoặc giảm xác thực |
| Session revoked, session epoch | Giữ thay đổi cuối cùng hoặc vô hiệu hóa phạm vi không thể xác minh |
| Refresh token family và grant revoked | Không phát hành token từ refresh token đã dùng/hủy |
| JWKS và trust status khóa ký | Không khôi phục private key đã lộ, không tái tin khóa đã bị loại |
| Quản lý quyền/role/policy | Quyền admin đã bị gỡ không xuất hiện lại |
| Clock và cấu hình TTL | Không chấp nhận token quá hạn do lệch giờ lớn |
| Audit và incident markers | Có thể phân biệt hành động trước/sau failover |

### 9.2. Một trình tự chuyển vùng an toàn

```mermaid
flowchart TD
    A["Sự cố / quyết định failover"] --> B["Cô lập nguồn bị nghi ngờ"]
    B --> C["Khôi phục identity + revocation + key trust"]
    C --> D{"Đã xác định được trạng thái tin cậy?"}
    D -->|Không| E["Vô hiệu hóa phạm vi chưa tin cậy, re-auth"]
    D -->|Có| F["So epoch, grant, policy, key version"]
    E --> G["Kiểm thử từ chối token/session cũ"]
    F --> G
    G --> H{"Kiểm tra đạt?"}
    H -->|Không| I["Giữ chặn / điều tra và sửa"]
    H -->|Có| J["Mở traffic theo giai đoạn"]
    J --> K["Giám sát auth, revocation, lỗi và replay"]
```

Không mở toàn bộ traffic chỉ vì DB và API đã lên. Cần chạy **negative tests**: cookie đã thu hồi phải bị từ chối; refresh token cũ sau rotation không phát token mới; token ký bằng khóa đã loại bỏ không được chấp nhận.

### 9.3. Active-active: nhất quán và phân vùng mạng

Trong mô hình nhiều vùng, mỗi vùng có thể có session cache và verifier riêng. Nếu liên kết mạng giữa các vùng bị cắt:

- Không tự cấp phát một `sessionEpoch` thấp hơn hoặc ghi đè mốc thu hồi mới từ vùng khác.
- Các thay đổi làm tăng quyền hoặc phát refresh token mới cần chiến lược đồng bộ/quorum phù hợp chính sách.
- Dùng version/sequence có nguồn authority rõ; khi gặp dữ liệu xung đột hoặc không xác định trạng thái thu hồi, không tự ưu tiên trạng thái cho phép.
- Nếu phải tiếp tục các request rủi ro thấp với dữ liệu cục bộ, giới hạn thời gian, loại action và khả năng phục hồi khi kết nối lại.
- Tránh cache trạng thái không có expiry; giám sát độ trễ replication và **revocation propagation lag**.

**Không có một lựa chọn nhất quán nào đúng cho mọi endpoint**. Nhưng mọi trường hợp đều phải nêu rõ ranh giới rủi ro và các thao tác không được phục vụ khi chưa thể khẳng định quyền.

## 10. Mã giả: kiểm chứng session với security epoch

Mã TypeScript dưới đây minh họa **cơ chế kiểm tra**, không phải thư viện hoàn chỉnh. Session, user security state và cache phải đến từ các nguồn có thẩm quyền đã được bảo vệ.

```typescript
type Action = "profile.read" | "orders.read" | "orders.export" | "iam.update";

async function requireSession(request, action: Action) {
  const sessionId = parseSecureSessionCookie(request);
  if (!sessionId) throw new Unauthorized("NO_SESSION");

  // Hash khóa tra cứu nếu lưu session ID hash; không log ID thô.
  const session = await sessionStore.readVerifiedSession(sessionId);
  if (!session) throw new Unauthorized("INVALID_SESSION");

  const now = trustedClock.now();
  if (session.revoked || now >= session.expiresAt) {
    throw new Unauthorized("SESSION_EXPIRED_OR_REVOKED");
  }
  if (now - session.lastActivityAt > session.idleTimeoutMs) {
    throw new Unauthorized("SESSION_IDLE_TIMEOUT");
  }

  // Security state phải có độ mới phù hợp với loại action.
  const security = await identityState.getCurrentState({
    subjectId: session.subjectId,
    freshness: requiredFreshness(action)
  });

  // Không xác định trạng thái => không cho hành động cần kiểm tra.
  if (!security || !security.trusted) {
    throw new ServiceUnavailable("SECURITY_STATE_UNAVAILABLE");
  }
  if (security.accountDisabled || session.issuedEpoch !== security.sessionEpoch) {
    throw new Unauthorized("REAUTH_REQUIRED");
  }

  if (requiresRecentMfa(action) &&
      !meetsMfaFreshness(session.authTime, session.amr, now)) {
    throw new Unauthorized("STEP_UP_REQUIRED");
  }

  // Kiểm tra quyền cụ thể với tài nguyên thực ở nơi thực thi.
  return {
    subjectId: session.subjectId,
    tenantId: security.tenantId,
    authTime: session.authTime,
    securityEpoch: security.sessionEpoch
  };
}
```

Đoạn mã giả này **chưa** kiểm tra CSRF, principal-to-resource authorization, session rotation, race khi phiên bị hủy giữa lúc kiểm tra và thao tác, hoặc chính sách ghi cookie. Chúng phải được triển khai tại đúng điểm thực thi. Quan trọng là không đọc `userId`, `tenantId` hoặc `role` do client tự gửi để thay cho dữ liệu đã xác thực.

### 10.1. Thu hồi toàn bộ phiên với thao tác nguyên tử

Một thiết kế khái niệm:

```sql
-- Tăng epoch tại kho authoritative; kèm audit trong transaction.
UPDATE user_security_state
SET session_epoch = session_epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :verified_subject_id;
```

Sau commit, hệ thống phát sự kiện invalidation cho cache/vùng còn lại và xác nhận độ trễ đồng bộ. **Epoch chỉ có tác dụng nếu mọi PEP quan trọng kiểm tra đúng giá trị mới**; cần hạn chế việc cache cũ tiếp tục tạo quyền trong khoảng không được chính sách cho phép.

Nếu dùng JWT chứa `iat` hoặc session version, có thể thiết kế mốc `valid_after` hoặc version để so sánh với trạng thái mới, nhưng phải kiểm soát độ lệch thời gian, giá trị phát hành có nguồn tin cậy và cách xử lý so sánh ở ranh giới. Epoch nguyên tăng thường tránh một phần lỗi do thời gian so với mốc timestamp.

### 10.2. Kiểm tra trạng thái thu hồi trước thao tác nhạy cảm

Một thao tác như xuất dữ liệu hoặc đổi quyền quản trị cần thực hiện authorization với **principal, action, resource và ngữ cảnh hiện hành**, kể cả khi token đã vượt qua xác thực chữ ký. Nếu PDP/identity state không sẵn sàng, không được trả Permit theo một cache quá hạn.

## 11. Các tình huống dễ tạo lỗ hổng trong lúc khôi phục

| Sai sót | Điều gì xảy ra? | Cách xử lý |
|---|---|---|
| Restore session DB mà không áp sự kiện revoke mới | Session cũ hoạt động trở lại | Epoch/revocation log có authority; invalidate khi không chắc chắn |
| Chỉ xóa cookie ở browser khi logout | Kẻ có cookie bị đánh cắp vẫn sử dụng được | Vô hiệu hóa session phía server |
| Dùng access JWT sống dài mà không có cơ chế thu hồi | Token bị lộ còn dùng đến hết hạn | TTL phù hợp, revocation/introspection/epoch theo yêu cầu |
| Cho phép refresh từ snapshot token family cũ | Replay refresh token đã bị rotate | Đồng bộ durable state hoặc bắt re-auth khi mất dữ liệu |
| Đổi signing key nhưng verifier cache vẫn tin khóa lộ | Token giả vẫn vượt qua signature verification | Kế hoạch phân phối trust và xác nhận verifier đã loại khóa |
| Bỏ kiểm tra `aud` vì IdP đang gặp lỗi | Token dành cho service khác có thể gọi API | Không bypass validation |
| Cho session cache tồn tại vô hạn khi IdP down | Quyền/khóa tài khoản mới không có hiệu lực | Freshness/TTL theo hành động; deny khi hết cửa sổ |
| Rehydrate token từ queue hoặc log sau restart | Credential lộ hoặc được tái sử dụng trái phép | Không lưu token trong message, không log credential |
| Khôi phục tài khoản admin với role cũ | Quyền đã thu hồi xuất hiện lại | Khôi phục policy và audit đáng tin; xác minh trước mở control plane |
| Mở traffic khi đồng hồ vùng dự phòng sai | Token hết hạn hoặc chưa hiệu lực bị chấp nhận | Đồng bộ đồng hồ, kiểm tra `exp`/`nbf` và skew nhỏ có chủ đích |
| Luồng failover dùng credential chung không có TTL | Đường khẩn trở thành tài khoản đặc quyền thường trực | Break-glass giới hạn, audit, rotation sau sử dụng |
| Không phân biệt `401` và `503` | Khó chẩn đoán IdP outage, client retry/login ồ ạt | Báo lỗi đúng nguyên nhân và dùng backoff có giới hạn |

## 12. Quy trình ứng cứu theo giai đoạn

Đối với sự cố ảnh hưởng session/token, một runbook có thể tổ chức như sau:

### Giai đoạn 1 — Khoanh vùng và chặn lạm dụng

1. Xác định **tài sản bị ảnh hưởng**: client, user, tenant, IdP, issuer, signing key, token endpoint, session store, vùng triển khai.
2. Ghi nhận mốc thời gian phát hiện, dấu hiệu lộ token/khóa, phạm vi có thể phát hành token giả hoặc refresh token replay.
3. Cô lập credential/endpoint bị chiếm quyền, hủy hoặc thu hẹp các phiên/grant đã xác định; giảm bề mặt tấn công.
4. Giữ bằng chứng điều tra theo quyền và quy trình thích hợp, **không ghi thêm secret vào ticket hoặc log**.

### Giai đoạn 2 — Khôi phục authority

1. Khôi phục nguồn xác thực danh tính, revocation state, grant/token family và policy từ nguồn có thể kiểm chứng.
2. Nếu có khóa bị lộ, xoay và ngừng tin khóa theo mức độ sự cố; kiểm tra verifier/JWKS/cache.
3. Xác định những phiên không thể chứng minh còn hợp lệ và chuẩn bị re-auth ở phạm vi cần thiết.
4. Kiểm tra trạng thái quyền admin, credential workload và đường break-glass, không dùng snapshot quyền lỗi thời.

### Giai đoạn 3 — Khôi phục phục vụ có kiểm soát

1. Kiểm thử **positive**: phiên mới với quyền hợp lệ truy cập đúng API và tenant.
2. Kiểm thử **negative**: phiên đã hủy, refresh token replay, token sai audience, khóa bị loại, quyền đã thu hồi đều bị từ chối.
3. Mở traffic theo giai đoạn; quan sát tỷ lệ `401/403/503`, token exchange/refresh, latency của revocation và replay detection.
4. Tránh để client tự refresh/login đồng loạt gây quá tải IdP; áp dụng rate limit, retry budget, exponential backoff và hướng dẫn người dùng phù hợp.

### Giai đoạn 4 — Đối soát và cải tiến

1. Đối chiếu các phiên/token được dùng trong cửa sổ nghi vấn với audit sự kiện nghiệp vụ.
2. Xác định có truy cập trái phép, thao tác thay đổi quyền hoặc export dữ liệu nào cần điều tra thêm.
3. Kiểm chứng backup/restore, RPO của trạng thái bảo mật, thời gian lan truyền revoke và khả năng xoay khóa thực đo.
4. Cập nhật playbook, test và quyền hệ thống; đóng các đường được phát hiện đã bỏ qua kiểm tra.

Không xem việc người dùng đăng nhập lại thành công là bằng chứng toàn bộ sự cố đã kết thúc: token workload, tài khoản API, webhook và các token còn sống ở hệ thống phụ thuộc cần được đánh giá riêng.

## 13. Quan sát và audit sau sự cố

Các tín hiệu quan trọng:

| Nhóm | Chỉ số/sự kiện nên theo dõi | Lý do |
|---|---|---|
| Session | Số phiên active/revoked, force logout, session epoch mismatch | Phát hiện phiên cũ còn được chấp nhận |
| Token | Refresh success/failure, reuse detection, grant revoked | Phát hiện replay và lỗi rotation |
| Trust/key | Issuer/kid đang dùng, lỗi JWKS, verifier còn tin khóa cũ | Kiểm tra xoay khóa có thực sự hoàn tất |
| Authorization | `401`/`403` theo action, tenant, hệ thống | Phân biệt authn/authz và ảnh hưởng tới người hợp lệ |
| Dependency | IdP latency, token endpoint error, introspection fail, revocation store lag | Phát hiện nguồn quyết định không đủ mới |
| Recovery | Thời gian đồng bộ trạng thái giữa vùng, phiên bị từ chối do snapshot cũ | Đo rủi ro phục hồi quyền đã hủy |
| Abuse | Token dùng từ nơi bất thường, refresh song song, cùng credential ở nhiều vị trí | Ưu tiên điều tra chiếm quyền |

Log nên chứa **subject ID, session/grant identifier đã được giảm nhạy cảm, issuer, `kid`, action, resource, policy version, decision, trace ID và thời điểm** khi phù hợp. Không lưu raw cookie, refresh token, access token, private key hoặc mã MFA. Các định danh có thể liên kết người dùng vẫn cần được phân quyền, lưu giữ và bảo vệ theo chính sách dữ liệu.

Nếu sự cố liên quan đến IdP hoặc quyền audit, cần bảo vệ và đối soát log độc lập đủ để không cho attacker có quyền cao xóa hết dấu vết. Chính sách bảo vệ log không được trở thành nguồn gián đoạn mới trong quá trình phục hồi.

## 14. Bài tập kiến trúc: failover sau khi phát hiện refresh token bị lộ

**Bối cảnh:** một SaaS có hai vùng A và B. Vùng A là nguồn ghi chính của refresh token family; vùng B sao chép dữ liệu mỗi phút. Lúc 10:03 hệ thống phát hiện `RT-17` của khách hàng Lan bị replay, thu hồi token family và tăng `sessionEpoch` từ 7 lên 8 ở A. Lúc 10:03:30 vùng A mất điện. Vùng B được phục hồi từ snapshot lúc 10:02:30 nên vẫn lưu `RT-17` là active và `sessionEpoch=7`.

**Câu hỏi:** Nếu DNS được chuyển sang B ngay, chuyện gì xảy ra khi kẻ tấn công dùng `RT-17`? Hệ thống phải làm gì để ngăn việc này mà không yêu cầu toàn bộ khách hàng đăng nhập lại khi chưa cần?

Một phương án:

1. Không đưa token endpoint và API nhạy cảm của B vào phục vụ đầy đủ khi trạng thái grant/epoch **chưa được xác minh là mới**.
2. Đọc sự kiện thu hồi từ kho/nhật ký authority độc lập hoặc nguồn replication đã được xác nhận; bảo đảm sự kiện 10:03 đã có ở B.
3. Nếu không thể phục hồi phần trạng thái liên quan Lan, thu hồi grant/session của Lan và yêu cầu tái xác thực; giữ các phiên khác nếu có căn cứ tin cậy độc lập.
4. Từ chối `RT-17` và các refresh token thuộc family đã hủy, dù snapshot B còn ghi active; xác định quyền của user theo epoch mới nhất.
5. Kiểm thử negative trong vùng B trước khi mở traffic; giám sát refresh reuse và độ trễ revoke sau khi chuyển vùng.

**Điểm học:** khôi phục từ backup có thể làm giảm tuổi của dữ liệu bảo mật. Quy trình failover cần **chứng minh tính mới của revocation state hoặc thu hồi phạm vi không chắc chắn**.

### 14.1. Ma trận kiểm thử tối thiểu

| Ca thử | Kích thích | Kỳ vọng |
|---|---|---|
| Session còn hợp lệ | Session active, epoch đúng, quyền còn hiệu lực | Cho phép đúng phạm vi |
| Session bị thu hồi | Cookie còn hạn nhưng `revoked=true` | Từ chối |
| Epoch thay đổi | Session epoch 7, authority epoch 8 | Từ chối, yêu cầu re-auth |
| Backup cũ | Restore session `revoked=false` từ snapshot trước sự cố | Không tự phục hồi quyền |
| JWT hết hạn | JWT có chữ ký đúng nhưng `exp` đã qua | Từ chối |
| Sai audience | Token dành cho API A gọi API B | Từ chối |
| Khóa bị lộ | Token ký bằng `kid` đã loại ở resource server | Từ chối |
| Key rotation hợp lệ | Token mới ký bằng khóa mới đã được tin | Cho phép nếu mọi claim/quyền hợp lệ |
| JWKS lỗi | Verifier chưa có khóa tin cậy hoặc cache hết thời hạn | Không tự cho phép token chưa xác minh |
| Logout | Browser xóa cookie, attacker giữ bản cookie cũ | Session cũ bị từ chối phía server |
| Refresh rotation | `RT-1` đổi thành `RT-2` | `RT-1` không được phát token tiếp |
| Refresh replay | `RT-1` bị dùng lại sau rotation | Phát hiện và xử lý token family theo policy |
| Hai refresh đồng thời | Hai request cùng token tại hai vùng | Không tạo hai nhánh token family hợp lệ ngoài thiết kế |
| Khôi phục refresh store | Vùng B dùng snapshot trước lần rotate | Không phát token từ trạng thái cũ |
| IdP outage | Không thể đăng nhập mới | Không phát session mới giả hoặc bỏ MFA |
| Revocation timeout | API nhạy cảm không biết token đã bị hủy chưa | Không thực thi action cần quyết định mới |
| Cache stale | Một vùng chưa nhận event tăng epoch | Bị chặn khi quá freshness hoặc được invalidation theo policy |
| Clock drift | Đồng hồ vùng phục hồi lệch lớn | Không chấp nhận token quá hạn hoặc chưa hiệu lực |
| Cookie fixation | Dùng session ID trước và sau login | ID cũ không thành phiên mới |
| Quyền admin bị gỡ | Restore role từ backup cũ | Không được cấp lại quyền admin |
| Token workload lộ | Credential service bị thu hồi | Không gọi API quản trị bằng credential cũ |
| Quan sát | Force logout/refresh reuse/key change | Có audit an toàn, không log raw token |
| Retry storm | Nhiều client đăng nhập lại sau failover | Rate/backoff/queue bảo vệ IdP |

### 14.2. Câu hỏi phản biện khi review

- Mỗi loại session/token có **nguồn authority** ở đâu? Nguồn đó được sao chép/backup với RPO nào?
- Một user bị thu hồi ở vùng A, vùng B biết sau bao lâu? Khi mất liên vùng, action nào được tiếp tục?
- Resource API kiểm tra JWT tự chứa thì làm sao từ chối token trước `exp`?
- Khi signing key lộ, bao lâu tất cả verifier ngừng chấp nhận khóa cũ? Có test chứng minh không?
- Refresh token rotation có nguyên tử và phát hiện reuse trên **nhiều vùng** không?
- Khi restore snapshot cũ, có thể làm giảm epoch, phục sinh session/grant hoặc quyền admin đã hủy không?
- Nếu IdP lỗi, những thao tác nào được phép với phiên cũ, trong bao lâu, với rủi ro gì?
- Có đủ audit để điều tra token replay và truy cập trái phép mà không làm lộ thêm credential không?
- Break-glass và sự cố SSO có được mô phỏng để bảo đảm quy trình khôi phục thực sự hoạt động không?

## 15. Checklist trước triển khai

- [ ] Phân biệt rõ session, cookie, access/refresh/ID token, workload token và khóa ký.
- [ ] Có chính sách thu hồi từng session, theo user, theo grant/family, theo key và theo phạm vi sự cố.
- [ ] Session phía server kiểm tra revocation, idle/absolute expiry và security epoch khi cần.
- [ ] Mọi API kiểm tra issuer, audience, chữ ký, thời gian, scope và quyền trên tài nguyên; không tin token chỉ vì parse thành công.
- [ ] Có cơ chế thu hồi access token trước hạn nếu nghiệp vụ đòi thời gian thu hồi ngắn.
- [ ] Refresh rotation/reuse detection nguyên tử, có xử lý retry và mất đồng bộ liên vùng.
- [ ] Trạng thái revoke/epoch/token family và trust set không bị rollback bởi snapshot cũ; có phương án khi không khôi phục được.
- [ ] Có quy trình thay khóa, loại key lộ và đo propagation của JWKS/verifier cache.
- [ ] Có policy rõ khi IdP, introspection, session store hoặc revocation source mất kết nối.
- [ ] Session cookie được bảo vệ, session ID được rotate và logout vô hiệu hóa ở server.
- [ ] Control plane và workload credential có phương án thu hồi riêng, không cấp lại đặc quyền do restore.
- [ ] Có kiểm thử negative trước mở traffic sau failover, đặc biệt session/token bị hủy.
- [ ] Có giám sát auth errors, revocation lag, token reuse, key status và login/refresh storm.
- [ ] Có RTO/RPO riêng cho trạng thái bảo mật, runbook diễn tập và audit không chứa raw credential.

## Ghi nhớ

**Session và token sau sự cố** là bài toán **phục hồi độ tin cậy của danh tính và quyền truy cập**. Hệ thống phải biết bằng chứng nào còn hợp lệ, bằng chứng nào cần hủy và liệu vùng/backup phục hồi có đang dùng trạng thái cũ hay không. Cookie, JWT, refresh token, session store, kho quyền, khóa ký và cache đều cần chính sách nhất quán. Việc phục hồi được xem là an toàn khi **những quyền đã bị thu hồi vẫn bị từ chối sau failover**, các request hợp lệ được phục vụ trong phạm vi đã kiểm chứng và đội vận hành có thể đo, kiểm thử, đối soát quá trình này.
