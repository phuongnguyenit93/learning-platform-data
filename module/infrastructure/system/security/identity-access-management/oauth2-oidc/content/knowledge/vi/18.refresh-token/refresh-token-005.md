# Phát hiện tái sử dụng và giới hạn theo triển khai

**Refresh token** cho phép OAuth client xin access token mới mà người dùng không phải thực hiện lại toàn bộ quy trình cấp quyền. Vì refresh token thường có thời hạn dài hơn access token và có thể tạo ra nhiều access token tiếp theo, đây là credential có giá trị cao. Nếu refresh token bị đánh cắp, kẻ tấn công có thể tiếp tục xin token mới trong phạm vi grant cho đến khi token bị thu hồi, hết hạn hoặc bị chặn bởi chính sách của Authorization Server (AS).

Một biện pháp quan trọng là **refresh token rotation**: mỗi lần refresh thành công, AS cấp refresh token mới và vô hiệu hóa token vừa dùng. Nếu token cũ đã bị vô hiệu hóa lại xuất hiện, AS có thể phát hiện dấu hiệu replay/reuse và thu hồi cả nhóm token liên quan. Tuy nhiên, rotation cần được triển khai cùng kiểm soát đồng thời ở client, xử lý lỗi mạng và chính sách giới hạn rõ ràng; nếu không, request refresh hợp lệ chạy song song hoặc retry sau timeout có thể bị hiểu nhầm là tấn công.

Bài học thuộc phạm vi OAuth 2.0 và OpenID Connect (OIDC) tổng quát, áp dụng cho web server, SPA, native app, CLI, workload, API và dịch vụ. Các nguyên tắc không phụ thuộc Java, Spring hay một framework cụ thể. Nội dung tập trung vào phát hiện reuse và những giới hạn phụ thuộc cách AS triển khai.

## 1. Vai trò và mức độ nhạy cảm của refresh token

Access token thường có thời hạn ngắn và được gửi đến Resource Server để truy cập API. Refresh token được gửi đến token endpoint của AS để xin access token mới. Hai loại token có mục đích và nơi sử dụng khác nhau.

| Thuộc tính | Access token | Refresh token |
| --- | --- | --- |
| Mục đích | Truy cập tài nguyên/API theo scope và audience. | Xin access token mới theo grant đã được cấp. |
| Nơi gửi | Resource Server/API tương ứng. | Chỉ token endpoint của AS đã cấp token. |
| Thời hạn | Thường ngắn hơn. | Có thể dài hơn, tùy chính sách AS. |
| Giá trị khi bị lộ | Có thể truy cập API cho đến khi hết hạn hoặc bị chặn. | Có thể tạo access token mới nhiều lần nếu vẫn hợp lệ. |
| Cách bảo vệ | Giới hạn audience/scope, thời hạn và bảo vệ khi truyền. | Lưu trữ như credential dài hạn, rotation, reuse detection, sender constraint và revocation. |

Refresh token không phải bằng chứng đăng nhập để hiển thị danh tính, không phải ID token và không được gửi đến API nghiệp vụ. Trong OIDC, ID token cho biết kết quả xác thực người dùng dành cho client; refresh token chỉ dùng với AS theo grant và chính sách được cấp.

### 1.1. Khi nào client nhận refresh token?

AS chỉ cấp refresh token khi chính sách, loại client, grant, scope và consent cho phép. Client không được giả định mọi token response đều có refresh token. Với OIDC, một số OP yêu cầu scope `offline_access` và consent phù hợp để cấp quyền truy cập khi người dùng không hiện diện; quy tắc cụ thể phụ thuộc OIDC profile và nhà cung cấp.

Với public client như SPA hoặc ứng dụng native, refresh token cần được bảo vệ đặc biệt vì client không thể giữ client secret dùng chung. OAuth 2.0 Security Best Current Practice yêu cầu refresh token cho public client phải được sender-constrain hoặc dùng rotation với phát hiện reuse. Việc lựa chọn còn phụ thuộc khả năng AS và nền tảng client.

### 1.2. Refresh token có thể là opaque hoặc có cấu trúc

Refresh token thường là chuỗi opaque ngẫu nhiên. Client không nên giải mã, diễn giải hoặc tự suy luận quyền từ nội dung token. Một số triển khai có thể dùng token có cấu trúc nội bộ, nhưng định dạng đó không làm thay đổi nguyên tắc: chỉ AS có thẩm quyền xác định trạng thái và chấp nhận refresh token.

AS nên tạo token có entropy cao, không thể đoán; lưu bản băm hoặc tham chiếu an toàn thay vì lưu giá trị thô nếu kiến trúc cho phép. Token cần gắn với client, chủ thể/grant, scope, resource/audience và trạng thái vòng đời phù hợp.

## 2. Refresh token rotation hoạt động như thế nào?

Trong rotation, refresh token được sử dụng một lần. Khi client gửi token hiện tại và AS chấp nhận, AS thực hiện một thao tác chuyển trạng thái:

1. Xác minh refresh token, client và grant.
2. Đánh dấu refresh token hiện tại đã được sử dụng/vô hiệu hóa.
3. Cấp access token mới.
4. Cấp refresh token kế tiếp nếu chính sách tiếp tục cho phép refresh.
5. Liên kết token mới với cùng token family/grant để có thể phát hiện reuse về sau.

Ví dụ minh họa một token family:

```text
RT-1 (ACTIVE)
   |
   | refresh thành công
   v
RT-1 (USED) ----> AT-1
   |
   +------------> RT-2 (ACTIVE)
                    |
                    | refresh thành công
                    v
                  RT-2 (USED) ----> AT-2
                    |
                    +------------> RT-3 (ACTIVE)
```

Sau lần refresh thứ hai, `RT-1` và `RT-2` không còn được dùng để refresh. `RT-3` là token hiện tại của family. Nếu `RT-1` xuất hiện lại, AS biết một credential đã bị đánh dấu USED đang được trình ra lần nữa. Đây là tín hiệu có thể chỉ ra token bị sao chép hoặc replay.

### 2.1. Thao tác rotation phải nguyên tử

AS cần cập nhật trạng thái token và phát hành token mới theo cách nhất quán. Nếu hai request đồng thời cùng sử dụng `RT-1`, chỉ một request được phép thắng theo chính sách. Request còn lại không được tạo thêm một nhánh token độc lập mà AS không thể theo dõi.

Việc vô hiệu hóa token cũ và cấp token mới phải được bảo đảm trong cùng ranh giới giao dịch hoặc một cơ chế tương đương. Nếu trạng thái bị cập nhật dở dang, hệ thống có thể phát hành nhiều token đang hoạt động hoặc đánh dấu nhầm token hợp lệ thành reuse.

### 2.2. Token family

Token family là nhóm refresh token nối tiếp nhau qua các lần rotation, thường gắn với một grant hoặc một phiên/thiết bị theo thiết kế AS. Khi phát hiện token cũ trong family bị sử dụng lại, AS có thể thu hồi refresh token hiện hành của family đó để chặn cả kẻ tấn công lẫn client đang dùng credential bị nghi ngờ.

Không có một mô hình family duy nhất bắt buộc cho mọi nhà cung cấp. Một số AS quản lý family theo grant; một số gắn theo client, thiết bị hoặc phiên; một số dùng tên gọi khác. Client và đội vận hành cần đọc rõ semantics của nhà cung cấp, đặc biệt phạm vi bị thu hồi khi reuse được phát hiện.

## 3. Phát hiện refresh token reuse

**Reuse** xảy ra khi refresh token đã bị vô hiệu hóa sau một lần sử dụng lại được gửi đến token endpoint. Với rotation nghiêm ngặt, AS nhận ra token này không còn là token hiện hành của family.

Một kịch bản điển hình:

1. Client hợp lệ nhận `RT-1` và lưu nó.
2. Kẻ tấn công sao chép `RT-1` khỏi thiết bị hoặc bộ nhớ client.
3. Client hợp lệ dùng `RT-1`; AS cấp `RT-2` và đánh dấu `RT-1` đã dùng.
4. Kẻ tấn công dùng bản sao `RT-1`.
5. AS phát hiện token đã dùng xuất hiện lại.
6. AS áp dụng chính sách reuse, thường thu hồi token hiện hành của family và yêu cầu xác thực/cấp quyền lại.

```mermaid
sequenceDiagram
    participant C as Client hợp lệ
    participant AS as Authorization Server
    participant A as Bên có bản sao token

    C->>AS: Refresh bằng RT-1
    AS-->>C: AT-1 + RT-2
    Note over AS: RT-1 chuyển sang USED; RT-2 ACTIVE
    A->>AS: Replay RT-1
    AS->>AS: Phát hiện RT-1 đã USED
    AS->>AS: Áp dụng chính sách reuse cho token family
    AS-->>A: Từ chối refresh
    Note over C,AS: RT-2 có thể bị thu hồi; client phải xác thực lại
```

### 3.1. Vì sao reuse là tín hiệu mạnh?

Nếu rotation được thực hiện đúng, client chỉ nên sử dụng token mới nhất mà AS đã cấp. Một token cũ xuất hiện lại cho thấy có thể đã có bản sao ngoài luồng hợp lệ. Vì AS không thể luôn xác định ai là client thật và ai là kẻ tấn công, chính sách an toàn thường ưu tiên thu hồi family bị ảnh hưởng thay vì cố giữ một nhánh không thể xác định đáng tin cậy.

Tuy nhiên, reuse không phải bằng chứng tuyệt đối rằng có kẻ tấn công. Client có thể gửi hai refresh request đồng thời, retry token cũ sau timeout hoặc khôi phục bản sao lưu cũ. Những trường hợp này cần được xử lý trong thiết kế client và vận hành.

### 3.2. AS có thể phản ứng như thế nào?

Khi phát hiện reuse, AS có thể:

- Từ chối request dùng refresh token cũ.
- Thu hồi refresh token hiện hành hoặc toàn bộ family liên quan.
- Thu hồi grant hoặc phiên tương ứng nếu chính sách quy định.
- Ghi sự kiện bảo mật và phát cảnh báo cho hệ thống giám sát.
- Yêu cầu người dùng xác thực lại và cấp quyền lại.
- Đưa client/device/session vào quy trình đánh giá rủi ro hoặc khóa tạm thời.

Phạm vi hành động là quyết định triển khai. Không được giả định mọi AS đều thu hồi toàn bộ family hoặc mọi access token đã phát hành. Cần xác minh chính sách cụ thể và kiểm thử thực tế.

## 4. Rủi ro request refresh chạy đồng thời

Một trong những nguyên nhân false positive phổ biến là cùng một client gửi nhiều refresh request bằng cùng một token trước khi nhận được response đầu tiên.

Ví dụ, hai tab trình duyệt cùng phát hiện access token sắp hết hạn. Cả hai cùng gửi `RT-1`:

- Request A đến AS trước, rotation `RT-1` thành công và AS trả `RT-2`.
- Request B đến sau, nhưng vẫn gửi `RT-1` vì chưa nhận hoặc chưa chia sẻ trạng thái mới.
- AS thấy `RT-1` đã USED và có thể coi đây là reuse, thu hồi family.

Người dùng bị đăng xuất dù không có token bị đánh cắp. Đây là lỗi phối hợp đồng thời ở client.

### 4.1. Single-flight refresh

Client nên bảo đảm mỗi phiên chỉ có tối đa một refresh request đang chạy. Những request khác cần access token mới nên chờ cùng một thao tác refresh và dùng kết quả mới khi hoàn tất.

Các cách triển khai tùy nền tảng:

- Web server: khóa theo session/grant trong backend hoặc dùng hàng đợi cập nhật session có tính nguyên tử.
- SPA: dùng một promise/lock dùng chung trong ngữ cảnh ứng dụng; nếu có nhiều tab, cần cơ chế phối hợp giữa tab hoặc BFF.
- Native app: dùng khóa trong tiến trình và cập nhật secure storage theo thao tác nguyên tử.
- Workload nhiều instance: dùng distributed lock/lease hoặc một dịch vụ quản lý token tập trung; tránh để mọi instance refresh cùng credential.

Single-flight cần gắn với đúng refresh token family/session. Không dùng một khóa toàn cục khiến các người dùng khác nhau phải chờ nhau.

### 4.2. Cập nhật token mới một cách nguyên tử

Khi nhận response có refresh token mới, client cần lưu token mới trước khi cho các request khác tiếp tục. Sau khi cập nhật thành công, xóa hoặc ghi đè token cũ trong bộ nhớ/kho lưu trữ. Nếu lưu trữ thất bại, client không nên tiếp tục dùng token cũ như thể rotation chưa xảy ra.

Với nhiều tiến trình hoặc tab, cần bảo đảm chúng cùng nhìn thấy token mới nhất hoặc chỉ một thành phần chịu trách nhiệm refresh. Nếu mỗi tiến trình có bản sao độc lập của refresh token, khả năng reuse do race condition sẽ tăng.

## 5. Timeout và mất response sau khi AS đã rotation

Một tình huống khó xử lý xảy ra khi AS đã chấp nhận `RT-1`, đánh dấu nó USED và tạo `RT-2`, nhưng response bị mất trên đường truyền. Client chỉ thấy timeout và vẫn giữ `RT-1`.

Nếu client gửi lại `RT-1`, AS có thể phát hiện reuse và thu hồi family. Đây không nhất thiết là hành vi tấn công; có thể là lỗi mạng khiến client không nhận được token mới.

Client không thể tự biết chắc AS đã commit rotation hay chưa chỉ dựa trên timeout. Vì vậy:

- Không retry vô hạn bằng refresh token cũ sau một timeout không xác định.
- Nếu AS có cơ chế idempotency/recovery chính thức, dùng đúng cơ chế đó.
- Nếu AS có grace period cho token vừa rotation, hiểu rõ khoảng thời gian và tác động bảo mật trước khi bật.
- Nếu không có cơ chế phục hồi an toàn, xử lý như trạng thái không xác định và yêu cầu đăng nhập/cấp quyền lại khi cần.
- Ghi nhận sự kiện timeout không chứa token; đối chiếu log phía AS bằng request ID/correlation ID nếu có.

### 5.1. Grace period và đánh đổi bảo mật

Một số AS cho phép token cũ được chấp nhận trong một khoảng grace period ngắn để xử lý retry hoặc request đến trễ. Điều này giảm lỗi đăng xuất do race/timeout nhưng mở rộng thời gian một bản sao token cũ có thể được chấp nhận.

Grace period không phải yêu cầu chung của OAuth. Nếu dùng, cần:

- Chọn thời gian ngắn theo đặc tính mạng và client.
- Giới hạn số lần dùng lại hoặc chỉ cho phép một lần retry nếu AS hỗ trợ.
- Theo dõi token cũ được dùng lại trong khoảng grace.
- Đánh giá liệu response mới có được trả lại cho cùng client một cách an toàn hay không.
- Có thể tắt hoặc thu hẹp khi mức rủi ro cao.

Không tự tạo grace period ở client bằng cách tiếp tục gửi token cũ. Chỉ AS mới có thể quyết định cách chấp nhận token đã rotation.

## 6. Sender-constrained refresh token

Rotation là một cách phát hiện reuse. Một cách khác là ràng buộc refresh token với một khóa mà chỉ client hợp lệ nắm giữ. Khi token bị sao chép nhưng kẻ tấn công không có khóa tương ứng, việc sử dụng token sẽ thất bại.

Hai cơ chế thường gặp:

- **DPoP (Demonstrating Proof of Possession):** client chứng minh quyền sở hữu khóa bằng một proof được ký cho request theo DPoP.
- **mTLS certificate-bound tokens:** token được ràng buộc với chứng thư client; request cần chứng minh quyền sở hữu private key tương ứng qua TLS.

Sender constraint giảm giá trị của bản sao refresh token đơn lẻ. Nó không loại bỏ nhu cầu bảo vệ khóa, rotation, expiry và giám sát. Nếu attacker chiếm cả token lẫn private key hoặc kiểm soát runtime client, rủi ro vẫn còn.

### 6.1. DPoP

Với DPoP, client giữ private key và gửi proof JWT được ký cho từng request theo quy tắc DPoP. AS ràng buộc refresh token với public key/thumbprint đã đăng ký hoặc ghi nhận. Khi refresh, client phải chứng minh quyền sở hữu khóa tương ứng.

Lợi ích:

- Bản sao refresh token không đủ để sử dụng nếu không có private key.
- Có thể dùng trong một số môi trường public client mà không cần client secret dùng chung.
- Giảm khả năng token bị replay từ thiết bị khác.

Giới hạn:

- Khóa DPoP phải được lưu và bảo vệ an toàn.
- Cần xử lý nonce, thời gian, `jti` và replay theo đặc tả.
- Không bảo vệ nếu kẻ tấn công chiếm được cả tiến trình hoặc khóa trên thiết bị.
- Hỗ trợ DPoP và refresh token binding phụ thuộc AS/client.

### 6.2. mTLS

Với mTLS, AS ràng buộc token với chứng thư client. Client phải trình chứng thư phù hợp khi gọi token endpoint hoặc Resource Server theo cấu hình. Nếu chỉ có refresh token nhưng không có private key chứng thư, kẻ tấn công không thể dùng token đó như một bearer credential thông thường.

mTLS thường phù hợp với workload, backend hoặc môi trường có thể quản lý chứng thư. Với thiết bị người dùng cuối, việc phân phối, bảo vệ và luân chuyển chứng thư có thể phức tạp hơn.

## 7. Giới hạn refresh token theo triển khai

OAuth xác định cách sử dụng refresh token nhưng nhiều chính sách vòng đời và phát hiện reuse phụ thuộc AS. Client cần hiểu rõ giới hạn do OP/AS áp dụng và không mã hóa giả định của một nhà cung cấp vào hành vi chung.

| Giới hạn/chính sách | Câu hỏi cần xác minh | Tác động |
| --- | --- | --- |
| Absolute lifetime | Token family/grant tồn tại tối đa bao lâu kể từ lúc cấp đầu tiên? | Giới hạn thời gian tối đa mà refresh có thể kéo dài quyền truy cập. |
| Inactivity/idle lifetime | Bao lâu không refresh thì token hết hạn? | Thu hồi các grant không còn sử dụng. |
| Rotation | Mỗi lần refresh có cấp refresh token mới không? | Quyết định client phải cập nhật token sau mỗi lần refresh. |
| Reuse detection | AS nhận biết token cũ đã dùng lại bằng cách nào? | Quyết định cách phát hiện và phản ứng khi token bị replay. |
| Family revocation | Khi reuse, AS thu hồi token hiện tại, cả family hay cả grant? | Xác định phạm vi đăng xuất và ảnh hưởng người dùng. |
| Grace period | Token cũ có được chấp nhận lại trong cửa sổ ngắn không? | Giảm false positive nhưng tăng cửa sổ replay. |
| Concurrent refresh | AS xử lý hai request cùng token thế nào? | Ảnh hưởng đến thiết kế single-flight của client. |
| Client binding | Refresh token có ràng buộc client ID hoặc phương thức xác thực không? | Ngăn token được dùng bởi client khác. |
| Sender constraint | AS hỗ trợ DPoP hoặc mTLS cho refresh token không? | Giảm rủi ro token bị sao chép đơn lẻ. |
| Scope/resource restriction | Refresh request có được giảm scope hoặc giới hạn resource không? | Ngăn mở rộng quyền so với grant gốc. |
| Device/session limit | Có giới hạn số phiên, thiết bị hoặc token family trên mỗi tài khoản không? | Kiểm soát số điểm truy cập dài hạn. |
| Revocation propagation | Revoke có ảnh hưởng ngay đến refresh và access token không? | Xác định thời gian thực tế để chặn truy cập. |

### 7.1. Absolute lifetime

Absolute lifetime giới hạn tuổi tối đa của grant hoặc token family, kể cả khi client liên tục refresh. Nó ngăn phiên tồn tại vô hạn chỉ vì ứng dụng hoạt động nền.

Client cần chuẩn bị cho trường hợp refresh token bị từ chối do đạt absolute lifetime và đưa người dùng qua quy trình xác thực/cấp quyền lại. Không tìm cách tự kéo dài thời hạn bằng cách tạo nhiều grant nền nếu không có consent và chính sách hợp lệ.

### 7.2. Inactivity lifetime

Inactivity lifetime giới hạn khoảng thời gian token có thể không được sử dụng. AS có thể thu hồi refresh token nếu không có hoạt động trong một khoảng đã định. Điều này giúp giảm số credential cũ còn tồn tại.

Không nên gửi refresh request định kỳ chỉ để giữ token sống nếu người dùng không sử dụng ứng dụng. Việc refresh nền cần có mục đích, giới hạn và consent phù hợp.

### 7.3. Số thiết bị và phiên đồng thời

Một số AS cho phép giới hạn số phiên/thiết bị đang hoạt động cho một người dùng hoặc client. Khi vượt giới hạn, AS có thể từ chối grant mới hoặc thu hồi phiên cũ theo chính sách. RP nên hiển thị rõ thiết bị nào sẽ bị kết thúc trước khi người dùng xác nhận.

Không giả định một refresh token tương ứng một thiết bị trong mọi triển khai. Cần xác minh token family được gắn theo grant, client, session hay device.

## 8. Giới hạn scope và resource khi refresh

Refresh token không phải cách để client xin quyền cao hơn quyền đã được người dùng hoặc AS cấp. Theo OAuth, scope trong refresh request nếu được gửi phải không vượt quá scope đã được cấp ban đầu. AS có thể cấp scope hẹp hơn hoặc áp dụng chính sách khác theo consent.

Ví dụ request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE&
scope=profile.read
```

Với confidential client, request phải xác thực client theo phương thức đăng ký. Một số AS hỗ trợ tham số resource/audience theo profile hoặc extension; client chỉ được dùng nếu đã đăng ký và được AS hỗ trợ. Không tự thêm resource mới hoặc scope rộng hơn để vượt qua consent.

Nếu cần quyền mới, client phải thực hiện quy trình authorization/consent phù hợp, không cố dùng refresh token hiện tại để nâng quyền âm thầm.

## 9. Lưu trữ refresh token theo loại client

Refresh token là credential dài hạn. Cách lưu trữ phụ thuộc nền tảng và kiến trúc.

| Loại client | Chiến lược lưu trữ | Lưu ý chính |
| --- | --- | --- |
| Web server | Server-side session store/secret store, mã hóa và giới hạn quyền đọc. | Trình duyệt chỉ giữ session cookie opaque; không đưa refresh token vào JavaScript. |
| BFF | Backend giữ refresh token; browser giữ cookie session an toàn. | Chống CSRF, kiểm soát session và không trả refresh token cho SPA. |
| SPA thuần | Ưu tiên kiến trúc giảm lưu credential lâu dài; nếu AS cấp refresh token thì phải tuân theo yêu cầu sender constraint/rotation và cơ chế lưu phù hợp. | XSS có thể lấy token trong runtime hoặc storage; cân nhắc BFF. |
| Native app | Secure storage của hệ điều hành, khóa bảo vệ phần cứng nếu có. | Không lưu trong log, file thường, clipboard hoặc backup không bảo vệ. |
| CLI | Credential store của hệ điều hành hoặc secret store; hạn chế quyền file và user account. | Không lưu trong shell history, terminal output hoặc file cấu hình chia sẻ. |
| Workload/service | Secret manager, HSM/KMS hoặc workload identity. | Tách credential theo workload, môi trường và ranh giới tin cậy. |

### 9.1. Không lưu token ở nơi dễ bị sao chép

Tránh:

- Source code, repository, image container hoặc file cấu hình công khai.
- URL, query string, browser history hoặc Referer.
- Log, tracing, crash dump, analytics, telemetry và ticket hỗ trợ.
- Clipboard, file tạm, shell history hoặc terminal transcript.
- Shared storage giữa các ứng dụng không cùng ranh giới tin cậy.
- Backup không mã hóa hoặc không có kiểm soát quyền truy cập.

Khi client nhận refresh token mới, phải thay thế token cũ trong kho lưu trữ. Nếu AS rotation nhưng client vẫn giữ token cũ do lỗi ghi, lần refresh tiếp theo có thể kích hoạt reuse detection.

## 10. Quy trình refresh an toàn ở client

Một client nên quản lý refresh như một thao tác trạng thái có khóa, không phải request nền tùy ý.

Quy trình gợi ý:

1. Kiểm tra access token hiện tại và thời hạn; chỉ refresh khi cần theo chính sách.
2. Lấy khóa single-flight cho đúng session/token family.
3. Đọc refresh token mới nhất từ kho lưu trữ an toàn.
4. Gửi một request đến token endpoint qua HTTPS, xác thực client hoặc sender proof nếu cần.
5. Nếu thành công và có refresh token mới, lưu token mới một cách nguyên tử.
6. Cập nhật access token và metadata thời hạn/scope.
7. Xóa token cũ và giải phóng khóa để các request chờ tiếp tục.
8. Nếu AS trả lỗi kết thúc như `invalid_grant`, không retry vô hạn; đánh dấu phiên cần đăng nhập lại và xử lý credential theo chính sách.

Ví dụ giả mã:

```text
function getValidAccessToken(session):
    if accessTokenIsValid(session):
        return session.accessToken

    acquireSingleFlightLock(session.id)
    try:
        reloadLatestSessionState(session.id)

        if accessTokenIsValid(session):
            return session.accessToken

        oldRefreshToken = secureStore.read(session.refreshTokenRef)
        response = refreshAtAuthorizationServer(oldRefreshToken)

        if response.success:
            if response.refresh_token exists:
                secureStore.atomicReplace(
                    session.refreshTokenRef,
                    response.refresh_token
                )
            session.accessToken = response.access_token
            session.expiresAt = calculateExpiry(response.expires_in)
            persistSessionMetadata(session)
            return session.accessToken

        if response.error == "invalid_grant":
            markSessionReauthenticationRequired(session)
            clearUnusableRefreshToken(session)
            return REAUTHENTICATION_REQUIRED

        handleTransientFailureWithBoundedRetry(response)
    finally:
        releaseSingleFlightLock(session.id)
```

Đây là giả mã kiến trúc. Client phải xử lý timeout ở trạng thái không xác định theo khả năng AS; không được mặc định gửi lại token cũ nhiều lần.

## 11. Xử lý lỗi và phân biệt nguyên nhân

`invalid_grant` là lỗi thường gặp khi refresh token hết hạn, bị thu hồi, sai client, sai grant hoặc đã bị rotation. Không thể kết luận chỉ từ error code rằng chắc chắn có kẻ tấn công.

| Tình huống | Dấu hiệu | Hành động |
| --- | --- | --- |
| Refresh token hết hạn | `invalid_grant` hoặc lỗi tương đương. | Yêu cầu xác thực/cấp quyền lại. |
| Token bị thu hồi | Refresh request bị từ chối. | Kết thúc phiên liên quan và giải thích cần đăng nhập lại. |
| Token cũ bị reuse | AS ghi nhận token đã USED xuất hiện lại; có thể revoke family. | Đánh dấu phiên nghi ngờ, yêu cầu xác thực lại và điều tra. |
| Hai request đồng thời | Một request thành công, request còn lại bị từ chối; có thể bị ghi nhận reuse. | Sửa single-flight/concurrency và đánh giá family đã bị thu hồi chưa. |
| Response bị mất sau rotation | Client timeout nhưng AS có thể đã cấp token mới. | Dùng recovery chính thức nếu có; nếu không, xử lý trạng thái không xác định và reauthenticate. |
| Client authentication sai | `invalid_client`. | Kiểm tra client credential/method; không nhầm với refresh token reuse. |
| Sender proof không hợp lệ | Lỗi DPoP/mTLS hoặc lỗi xác thực tương ứng. | Kiểm tra khóa/chứng thư và proof; không chuyển sang bearer token yếu hơn. |
| Scope không hợp lệ | `invalid_scope` hoặc lỗi tương đương. | Chỉ yêu cầu scope trong grant; xin consent mới nếu cần quyền bổ sung. |

### 11.1. Không retry vô hạn

Retry liên tục với refresh token không hợp lệ có thể tạo tải, kích hoạt thêm cảnh báo và làm phức tạp điều tra. Client cần phân biệt lỗi tạm thời của mạng/dịch vụ với lỗi kết thúc của grant. Chỉ retry lỗi tạm thời theo backoff có giới hạn; không retry vô hạn `invalid_grant`, `invalid_client` hoặc lỗi sender constraint.

### 11.2. Người dùng cần thấy thông báo gì?

Nếu refresh token bị thu hồi hoặc reuse được phát hiện, client nên thông báo rằng phiên đã hết hiệu lực và người dùng cần đăng nhập lại. Không tiết lộ chi tiết kỹ thuật có thể giúp attacker né phát hiện. Nếu có trang quản lý thiết bị, có thể hiển thị phiên đã bị kết thúc và hướng dẫn kiểm tra hoạt động tài khoản.

## 12. Giám sát reuse và điều tra

AS nên ghi sự kiện phát hiện reuse với thông tin đủ để điều tra nhưng không chứa raw refresh token.

Các trường có thể ghi:

- Thời điểm, request ID/correlation ID và issuer.
- Client ID, grant/session/token family identifier nội bộ.
- Token identifier đã băm hoặc reference nội bộ; không ghi token thô.
- Trạng thái token trước request (`USED`, `REVOKED`, `EXPIRED`, ...).
- Kết quả kiểm tra sender constraint nếu có.
- IP/ASN/vùng mạng ở mức chính sách cho phép.
- Kết quả xử lý: từ chối, revoke family, yêu cầu reauthentication.
- Số lần reuse theo client, tài khoản hoặc family trong cửa sổ thời gian.

Không ghi refresh token trong log, trace, alert hoặc ticket. Nếu cần liên kết sự kiện, dùng token ID nội bộ, hash có kiểm soát hoặc family ID không thể dùng làm credential.

### 12.1. Tín hiệu đáng quan tâm

- Refresh token đã USED xuất hiện lại từ IP/ASN hoặc thiết bị khác.
- Nhiều reuse event trong thời gian ngắn cho cùng client/family.
- Refresh request tăng bất thường hoặc xảy ra ở thời điểm client thường không hoạt động.
- Một family liên tục bị thu hồi ngay sau khi rotation.
- Client có nhiều request refresh đồng thời do nhiều tab/instance.
- Lỗi `invalid_grant` tăng đột biến sau một bản phát hành client.
- Sender proof thất bại hoặc DPoP key/certificate thay đổi ngoài lịch rotation.

Một reuse event có thể do tấn công hoặc lỗi client. Đối chiếu log AS, client, deployment, request ID, thiết bị và thời điểm timeout trước khi kết luận. Nếu có dấu hiệu credential bị đánh cắp, ưu tiên containment và bảo vệ tài khoản.

### 12.2. Metric và cảnh báo

| Metric | Mục đích |
| --- | --- |
| Refresh success/failure rate | Phát hiện sự cố AS hoặc rollout client lỗi. |
| Reuse detection count | Đo số lần token đã dùng xuất hiện lại. |
| Token family revocation count | Theo dõi số family bị thu hồi do reuse hoặc chính sách. |
| Concurrent refresh conflict | Phát hiện nhiều request dùng cùng token trong một phiên. |
| Refresh latency/timeout rate | Nhận diện response bị mất hoặc AS chậm. |
| Reauthentication rate | Theo dõi tác động người dùng sau revoke/rotation. |
| Sender proof failure rate | Phát hiện lỗi khóa DPoP/mTLS hoặc request bất thường. |

Thiết lập baseline theo client, nền tảng và loại workload. Không dùng một ngưỡng cố định cho smart TV, SPA, web server và service-to-service.

## 13. Thu hồi khi reuse được xác nhận

Nếu AS phát hiện reuse, chính sách thường thu hồi token family liên quan để cả token cũ và token mới đều không thể tiếp tục tạo access token. RP/client cần xử lý phản hồi như phiên không còn hợp lệ.

Một quy trình ứng phó có thể gồm:

1. AS từ chối refresh token đã dùng lại và áp dụng family revocation theo chính sách.
2. AS ghi security event với family/client identifier, không ghi raw token.
3. Client nhận lỗi kết thúc, xóa refresh token không còn hợp lệ và chuyển phiên sang trạng thái cần xác thực lại.
4. Nếu có trang quản lý phiên, hiển thị phiên đã kết thúc và cung cấp hành động bảo vệ tài khoản.
5. Nếu nghi ngờ token bị đánh cắp, đánh giá access token đã cấp từ family và áp dụng introspection/denylist/state check nếu kiến trúc hỗ trợ.
6. Kiểm tra nguồn lộ token: storage, XSS, malware, backup, log, thiết bị mất hoặc workload bị xâm nhập.
7. Yêu cầu cấp grant/refresh token mới qua quy trình authorization phù hợp sau khi người dùng xác thực.

Thu hồi refresh token không tự động làm mọi access token tự chứa mất hiệu lực tại Resource Server. Nếu cần chặn tức thì, AS và Resource Server phải có cơ chế kiểm tra trạng thái hoặc denylist được phân phối. Nếu không, token đã cấp có thể còn được chấp nhận đến `exp`.

## 14. Giới hạn và đánh đổi theo triển khai

Các chính sách sau có thể khác nhau đáng kể giữa các AS. Cần xác nhận bằng tài liệu và thử nghiệm thay vì giả định.

| Chính sách | Cấu hình nghiêm ngặt | Cấu hình nới lỏng | Đánh đổi |
| --- | --- | --- | --- |
| Reuse response | Revoke toàn bộ token family ngay khi token USED xuất hiện lại. | Cảnh báo hoặc chỉ revoke một phần theo risk score. | Nghiêm ngặt chặn replay tốt hơn nhưng dễ làm người dùng reauthenticate nếu client có race. |
| Grace period | Không chấp nhận token cũ sau rotation. | Cho phép retry trong cửa sổ ngắn. | Cửa sổ ngắn giảm false positive nhưng tạo thời gian replay. |
| Rotation | Luân chuyển mỗi lần refresh. | Không rotate hoặc rotate theo chu kỳ. | Rotation phát hiện reuse tốt hơn; không rotate cần sender constraint và biện pháp bù. |
| Absolute lifetime | Family có tuổi tối đa cố định. | Refresh có thể kéo dài theo hoạt động. | Tuổi tối đa giảm rủi ro tồn tại lâu nhưng tăng số lần đăng nhập lại. |
| Inactivity timeout | Thu hồi khi không dùng trong thời gian ngắn. | Giữ token lâu dù ít hoạt động. | Timeout ngắn giảm credential tồn đọng nhưng có thể ảnh hưởng trải nghiệm. |
| Số phiên/thiết bị | Giới hạn số family hoạt động. | Không giới hạn hoặc giới hạn cao. | Giới hạn giảm bề mặt tấn công nhưng cần UX quản lý thiết bị tốt. |
| Sender constraint | Bắt buộc DPoP/mTLS. | Bearer refresh token. | Sender constraint giảm replay token đơn lẻ nhưng tăng độ phức tạp quản lý khóa. |
| Revoke propagation | Resource Server kiểm tra trạng thái nhanh. | JWT được xác minh offline đến hết hạn. | Kiểm tra trạng thái tăng khả năng revoke tức thời nhưng thêm độ trễ/phụ thuộc AS. |

### 14.1. Chính sách nên được ghi thành hợp đồng vận hành

Đội phát triển cần biết:

- Rotation có bật cho client này không?
- Refresh token cũ bị vô hiệu hóa ở thời điểm nào?
- Reuse có thu hồi family, grant hay chỉ token được gửi?
- Grace period có tồn tại, dài bao lâu và có giới hạn số lần không?
- Hai refresh request đồng thời được xử lý thế nào?
- Khi response timeout, có API hoặc cơ chế khôi phục nào không?
- Absolute lifetime và inactivity lifetime là bao nhiêu?
- Refresh token có ràng buộc client, device, DPoP key hoặc mTLS certificate không?
- Revoke refresh token có tác động gì đến access token đã phát hành?
- Người dùng có thể xem và thu hồi phiên/thiết bị ở đâu?

Các câu trả lời cần được lưu trong tài liệu triển khai/runbook của từng AS/client. Không dùng một chính sách chung cho mọi client nếu mức rủi ro và khả năng kỹ thuật khác nhau.

## 15. Ví dụ: ứng dụng đa thiết bị

Một người dùng đăng nhập trên laptop và điện thoại. Mỗi thiết bị có RP session và refresh token family riêng. Laptop dùng `RT-L1`; điện thoại dùng `RT-P1`.

| Thiết bị | Token family | Refresh token hiện hành | Trạng thái |
| --- | --- | --- | --- |
| Laptop | `family-L` | `RT-L2` | Hoạt động |
| Điện thoại | `family-P` | `RT-P3` | Hoạt động |

Nếu bản sao `RT-L1` bị dùng lại sau khi laptop đã rotation sang `RT-L2`, AS có thể thu hồi `family-L`. Theo mô hình family tách theo thiết bị, phiên điện thoại `family-P` có thể tiếp tục hoạt động. Nếu AS quản lý cả hai thiết bị trong cùng grant/family, phạm vi thu hồi có thể rộng hơn. RP cần xác minh semantics để giao diện không hứa rằng chỉ một thiết bị bị logout khi AS thực tế thu hồi cả grant.

Khi laptop bị thu hồi, RP nên xóa session laptop, thu hồi refresh token family liên quan và áp dụng kiểm tra trạng thái access token nếu cần. Điện thoại vẫn có thể hoạt động nếu family riêng và chính sách tài khoản không yêu cầu logout tất cả.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng refresh token như access token | Token bị gửi đến API sai mục đích và có thể bị lộ. | Chỉ gửi refresh token đến token endpoint của AS. |
| Lưu refresh token trong log hoặc URL | Credential dài hạn bị lộ qua log/history/analytics. | Redact và dùng header/body đúng giao thức; không ghi token thô. |
| Không lưu refresh token mới sau rotation | Client tiếp tục dùng token cũ và bị reuse detection. | Cập nhật token mới nguyên tử và xóa bản cũ. |
| Nhiều tab/instance refresh cùng lúc | Race condition tạo false positive và family bị thu hồi. | Single-flight hoặc distributed coordination theo session. |
| Retry token cũ sau timeout không rõ trạng thái | AS có thể coi là replay và thu hồi family. | Dùng recovery chính thức nếu có; nếu không, reauthenticate khi cần. |
| Tắt reuse detection để tránh logout | Token bị đánh cắp có thể tiếp tục dùng mà không bị phát hiện. | Sửa concurrency/retry; chỉ thay grace policy sau đánh giá rủi ro. |
| Grace period quá dài | Kẻ tấn công có thêm thời gian dùng bản sao token cũ. | Giới hạn ngắn, theo dõi và đánh giá thường xuyên. |
| Cho refresh scope rộng hơn grant gốc | Có thể vượt qua consent/quyền ban đầu. | Không yêu cầu scope rộng hơn; dùng authorization/consent mới. |
| Không có absolute lifetime | Refresh có thể duy trì phiên quá lâu. | Đặt absolute và inactivity lifetime phù hợp. |
| Giả định revoke refresh làm access token JWT mất hiệu lực ngay | API có thể vẫn chấp nhận JWT đến `exp`. | Dùng introspection, denylist hoặc state check nếu cần. |
| Dùng chung refresh token giữa các thiết bị | Khó xác định thiết bị bị lộ và thu hồi riêng. | Tách token family/session theo thiết bị khi AS hỗ trợ. |
| Không bảo vệ khóa DPoP/mTLS | Token và khóa cùng bị lấy, sender constraint mất tác dụng. | Lưu khóa trong secure storage/HSM và có quy trình rotation. |

## 17. Checklist triển khai và vận hành

**Cấu hình AS**

- [ ] Xác định client nào được cấp refresh token và mục đích sử dụng.
- [ ] Với public client, dùng rotation/reuse detection hoặc sender-constrained refresh token theo OAuth Security BCP.
- [ ] Ghi rõ cách AS vô hiệu token cũ và phạm vi family revocation khi reuse.
- [ ] Đặt absolute lifetime và inactivity lifetime.
- [ ] Xác định grace period, concurrent refresh và recovery behavior nếu có.
- [ ] Ràng buộc refresh token với client/grant/resource/scope phù hợp.
- [ ] Có endpoint/chính sách revocation và kiểm thử propagation.

**Client và lưu trữ**

- [ ] Chỉ gửi refresh token đến token endpoint của AS tin cậy qua HTTPS.
- [ ] Lưu token trong backend secret/session store hoặc secure storage phù hợp.
- [ ] Không ghi token vào log, URL, analytics, clipboard hoặc backup không bảo vệ.
- [ ] Có single-flight refresh cho mỗi session/token family.
- [ ] Lưu refresh token mới một cách nguyên tử sau rotation.
- [ ] Không retry vô hạn token cũ sau timeout hoặc `invalid_grant`.
- [ ] Chỉ yêu cầu scope/resource nằm trong grant; quyền mới phải qua authorization/consent.

**Phát hiện và ứng phó**

- [ ] Ghi reuse event bằng family/token reference, không ghi raw token.
- [ ] Theo dõi reuse count, family revocation, refresh failure, timeout và sender proof failure.
- [ ] Phân biệt reuse thật với race condition, response loss và rollout lỗi.
- [ ] Khi reuse đáng ngờ, thu hồi family/grant theo chính sách và yêu cầu xác thực lại.
- [ ] Đánh giá access token đã phát hành và khả năng Resource Server chặn token cũ.
- [ ] Có quy trình người dùng xem/thu hồi thiết bị và phiên.
- [ ] Kiểm thử các tình huống rotation, replay, timeout, race, grace period và revoke propagation.

Refresh token rotation giúp AS phát hiện một credential cũ bị dùng lại; sender constraint giúp giảm giá trị của bản sao token đơn lẻ. Hai biện pháp cần đi cùng quản lý đồng thời, lưu trữ an toàn, giới hạn tuổi token và giám sát. Khi chọn chính sách, hãy xác định rõ phạm vi token family, hành vi khi reuse, grace period, timeout và độ trễ thu hồi theo đúng khả năng của AS. Client phải giữ duy nhất refresh token mới nhất, tránh request đồng thời và xử lý trạng thái timeout thận trọng để không biến lỗi phối hợp thành một chuỗi logout ngoài ý muốn.
