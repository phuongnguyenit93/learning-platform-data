# Dữ liệu phiên cùng hành vi khi một instance bị lỗi

## Mục tiêu và phạm vi

Một cụm Keycloak có nhiều instance không tự bảo đảm mọi request đều thành công khi một instance dừng. Có dữ liệu đã lưu bền, dữ liệu đang nằm trong cache, trạng thái xác thực chưa hoàn tất và response có thể bị mất trên đường về client. Muốn đánh giá HA, cần biết người dùng đang ở bước nào và trạng thái cần cho bước đó được lưu ở đâu.

Bài học thuộc chương **HA và hiệu năng**, giúp bạn:

- Phân biệt phiên xác thực đang diễn ra, phiên SSO, client session, offline session và token tại ứng dụng.
- Giải thích điều kiện để một instance khác tiếp tục xử lý.
- Nhận biết giới hạn của cache, database, cookie định tuyến và sticky session.
- Phân biệt dừng có kiểm soát, lỗi đột ngột và lỗi phụ thuộc dùng chung.
- Thiết kế kiểm thử failover đo cả khả năng phục hồi phiên lẫn lỗi request.

Ví dụ dùng một cụm single-site có ba instance `K1`, `K2`, `K3`, chung endpoint công khai `https://sso.example.org`, database và cấu hình cluster phù hợp. Đây là mô hình phân tích, không thay blueprint HA của một release cụ thể. Nội dung áp dụng cho bảo mật/vận hành chung, độc lập ngôn ngữ hoặc framework ứng dụng.

## 1. “Phiên” có nhiều loại trạng thái

### 1.1. Tách phiên Keycloak khỏi phiên ứng dụng

| Trạng thái | Chức năng | Bên cần nó |
|---|---|---|
| Authentication session | Giữ tiến độ quá trình xác thực, chẳng hạn đang nhập mật khẩu, MFA hoặc chờ callback IdP | Các request của flow đăng nhập |
| User SSO session | Ghi nhận người dùng đã xác thực và có thể tiếp tục SSO theo chính sách | Keycloak và các luồng liên quan |
| Client session | Trạng thái gắn một client với phiên của người dùng | Luồng cấp/refresh token và quản lý client theo giao thức |
| Offline session | Trạng thái phục vụ offline access được cấp | Tác vụ dùng offline token theo chính sách |
| Session ứng dụng | Trạng thái đăng nhập do portal/backend tự quản lý | Chính ứng dụng đó |
| Access token đang cầm | Chứng thực có thời hạn được gửi tới API | API xác minh token |

Một portal tiếp tục hiển thị trang khi `K1` lỗi không chứng minh phiên SSO đã được phục hồi ở `K2`. Portal có thể đang dùng session riêng hoặc access token chưa hết hạn và chưa gọi Keycloak.

### 1.2. Cookie không phải bản sao đầy đủ của trạng thái server

Cookie có thể mang định danh/trạng thái cần cho giao thức hoặc một gợi ý định tuyến. Nó không tự thay thế mọi dữ liệu phía máy chủ.

Nếu cookie còn nhưng trạng thái cần thiết đã mất hoặc hết hạn, một instance khác có thể không tiếp tục được flow. Ngược lại, dữ liệu server còn nhưng cookie không được gửi vì hostname/path/TLS sai cũng có thể làm người dùng phải xác thực lại.

Do vậy, cần kiểm tra cả dữ liệu, khả năng truy cập và cấu hình endpoint/cookie nhất quán.

## 2. Dữ liệu bền và cache trong Keycloak

### 2.1. Chọn mô hình theo phiên bản thực tế

Tài liệu Keycloak hiện hành mô tả user session, client session và các offline session được lưu ở database, với cache phục vụ truy cập nhanh. Authentication session trong mô hình cluster thông thường có trạng thái phân tán riêng. Một số tính năng/chế độ mới thay đổi cách lưu các trạng thái này. Xem [Keycloak: Configuring distributed caches](https://www.keycloak.org/server/caching).

Khi thiết kế, ghi rõ release, feature flags và topology. Không dùng một sơ đồ phiên của bản cũ để khẳng định hành vi của bản mới, hoặc bật một chế độ mới chỉ vì tên nó có vẻ giúp HA.

### 2.2. Phân loại trạng thái để đặt câu hỏi đúng

| Loại dữ liệu | Khi một node mất, câu hỏi chính |
|---|---|
| Realm/client/user được lưu bền và có cache | Node còn lại đọc dữ liệu đúng, nhận invalidation và truy cập database được không? |
| User/client/offline session lưu bền | Dữ liệu cần thiết đã được lưu theo cơ chế của bản triển khai chưa, node khác tải được không? |
| Trạng thái chỉ ở cache phân tán trong chế độ đang dùng | Còn bản sao/owner hợp lệ và cluster có phục hồi được không? |
| Công việc đang chạy trong request | Đã xử lý tới đâu, transaction hoàn tất chưa, response đã tới client chưa? |
| Trạng thái của ứng dụng hoặc IdP ngoài | Bên đó có khả năng tiếp tục và giữ tương quan giao thức không? |

Cache miss khác mất dữ liệu. Với trạng thái có nguồn bền, node khác có thể tải lại; điều đó tăng độ trễ nhưng không nhất thiết làm mất phiên. Với trạng thái chỉ tồn tại trong cache và đã mất mọi bản cần thiết, database không tự tái tạo được nội dung không được lưu ở đó.

### 2.3. Không lấy số node làm số bản sao

Có ba node không đồng nghĩa mỗi entry được lưu trên cả ba. Cache có thể local, replicated hoặc distributed với quy tắc owner khác nhau theo loại và chế độ.

Cũng không nên đồng loạt tăng số owner để “an toàn hơn” mà không hiểu dữ liệu nào đã được lưu bền và chi phí network/bộ nhớ. Dùng tùy chọn hỗ trợ của release; không tự sửa cấu hình nội bộ từ một ví dụ cũ rồi mặc định còn trong phạm vi được hỗ trợ.

Đối với trạng thái phân tán, vị trí owner theo máy/rack/zone cũng quan trọng. Hai bản sao trên cùng máy chủ vật lý không tạo khả năng chịu lỗi máy chủ đó.

## 3. Các điều kiện để request chuyển sang instance khác

```mermaid
flowchart LR
    C[Browser / Client] --> L[Load balancer]
    L --> K1[K1 - bị lỗi]
    L --> K2[K2 - còn hoạt động]
    L --> K3[K3 - còn hoạt động]
    K2 --> D[Database]
    K3 --> D
    K2 <-->|Cluster state / invalidation| K3
```

Để `K2` hoặc `K3` tiếp tục, cần ít nhất:

1. Load balancer phát hiện/loại `K1` và có đường tới node khỏe.
2. Node nhận request có cấu hình, provider, khóa và nguồn bí mật phù hợp cùng triển khai.
3. Node truy cập được database và các thành phần dùng chung cần cho request.
4. Cluster/state store đang dùng cung cấp đúng trạng thái theo kiến trúc.
5. Client gửi tới cùng issuer/endpoint ổn định, giữ đúng cookie và tương quan giao thức.
6. Node còn lại có đủ năng lực nhận phần tải tăng thêm.

Nếu một điều kiện sai, tình huống có thể biểu hiện như “mất phiên” dù dữ liệu chưa hề bị xóa. Ví dụ node `K2` dùng hostname khác làm redirect sai, hoặc thiếu CA để gọi IdP tại bước tiếp theo.

## 4. Hành vi khi lỗi xảy ra ở từng thời điểm

### 4.1. API đang dùng access token có sẵn

Nếu API xác minh JWT cục bộ bằng khóa đã có và token còn hợp lệ, việc `K1` dừng không tự làm token sai chữ ký hoặc hết hạn. API có thể tiếp tục phục vụ mà không cần gọi Keycloak cho request đó.

Nhưng có các ngoại lệ cần kiểm tra:

- API cần introspection hoặc một kiểm tra online.
- API chưa có khóa cho `kid` hiện tại và cần tải JWKS.
- Token hết hạn, ứng dụng cần refresh.
- Chính sách yêu cầu kiểm tra trạng thái phiên/thu hồi ở hệ thống khác.

Khả năng tiếp tục gọi API trong vài phút đầu không chứng minh toàn bộ hệ thống danh tính không bị gián đoạn. Phải thử qua mốc refresh và những luồng cần liên hệ server.

### 4.2. Người dùng đã có phiên SSO

Người dùng quay lại Keycloak qua endpoint ổn định. Nếu phiên còn hiệu lực, dữ liệu cần thiết còn truy cập được và `K2` xử lý đúng, hệ thống có thể tiếp tục SSO mà không yêu cầu nhập lại credential.

Không bảo đảm mọi trường hợp đều không có lỗi HTTP: request đang đi tới `K1` có thể đứt kết nối trước khi load balancer đổi đường. Đây là khác biệt giữa **bảo toàn trạng thái phiên** và **thành công của từng request**.

Nếu phiên đã hết idle/max timeout hoặc chính sách yêu cầu xác thực lại, việc hỏi credential lại là hành vi hợp lệ, không nhất thiết là lỗi failover.

### 4.3. Đang refresh token

Request refresh có thể được chuyển tới node còn lại và xử lý nếu phiên/grant, credential client và phụ thuộc cần thiết vẫn hợp lệ. Refresh token không được coi là chỉ dùng với node đã phát hành nó.

Tuy nhiên, nếu `K1` đã xử lý refresh nhưng response bị mất, client không biết kết quả. Chính sách quay vòng/tái sử dụng refresh token có thể khiến thử lại cùng giá trị thất bại hoặc tạo xung đột. Nhiều worker cùng refresh bằng một bộ token cũng có thể gây lỗi độc lập với HA.

Client cần có cơ chế lưu token trả về an toàn, đồng bộ cập nhật và xử lý lỗi theo giao thức. Không retry vô hạn một lỗi credential hoặc `invalid_grant` như thể đó luôn là lỗi mạng tạm thời.

### 4.4. Login hoặc MFA đang diễn ra

Người dùng có thể vừa nhập mật khẩu và đang chờ OTP khi `K1` mất. Để tiếp tục ở `K2`, trạng thái authentication session và dữ liệu flow cần thiết phải còn và được node mới truy cập.

Nếu các bản trạng thái cần thiết đã mất, người dùng có thể phải bắt đầu lại quá trình xác thực. Điều đó khác với một user session đã hoàn tất và được lưu bền.

Với flow tùy chỉnh, không lưu trạng thái quan trọng chỉ trong bộ nhớ cục bộ của extension rồi kỳ vọng cluster tự sao chép. Phải dùng cơ chế được hỗ trợ, kiểm thử chuyển node và bảo vệ dữ liệu của flow.

### 4.5. Callback từ IdP hoặc trao đổi authorization code

Một callback có thể tới node khác node đã bắt đầu đăng nhập. Flow cần giữ đúng state, nonce và tương quan yêu cầu. Không bỏ kiểm tra những giá trị đó để “sửa failover”.

Authorization code có tính sử dụng một lần theo flow. Nếu server đã xử lý một lần nhưng response mất, replay cùng code có thể không thành công. Khi kết quả không xác định, client phải xử lý theo giao thức, có thể cần bắt đầu lại flow, thay vì yêu cầu server chấp nhận lại code để che lỗi.

Với SAML, cũng phải thử tương quan request/response, thời hạn và replay protection. Thành công của OIDC không chứng minh flow SAML đang dở có cùng hành vi khi chuyển node.

### 4.6. Offline access

Offline session có vòng đời và chính sách riêng. Mất một instance không nên được đánh đồng với việc thu hồi offline grant. Khả năng dùng tiếp phụ thuộc dữ liệu bền, trạng thái grant và credential của client.

Tác vụ offline có thể ít chạy nên lỗi chỉ xuất hiện nhiều ngày sau: node mới thiếu secret, grant đã hết idle timeout hoặc ứng dụng vẫn giữ token cũ. Đưa nó vào kiểm thử, không chỉ thử một browser session hoạt động liên tục.

## 5. Request đang xử lý: không thể hứa “không mất gì” chỉ từ dữ liệu bền

### 5.1. Ba trạng thái nhìn từ client

```text
A. Request chưa được server xử lý.
B. Server đã xử lý, nhưng client chưa nhận được response.
C. Client đã nhận response thành công.
```

Khi kết nối đứt, client có thể không phân biệt được A và B. Đây là lý do HA không tự mang lại ngữ nghĩa “đúng một lần” cho mọi thao tác.

Ví dụ:

| Thao tác | Rủi ro khi retry không hiểu kết quả |
|---|---|
| Đổi credential | Có thể đã đổi nhưng client tưởng chưa đổi |
| Gửi email hành động | Có thể phát sinh nhiều thư hoặc nhiều yêu cầu |
| Trao đổi code | Code có thể đã bị dùng |
| Refresh có rotation | Token cũ có thể không còn dùng được theo chính sách |
| Tạo tài nguyên quản trị | Có thể tạo trùng hoặc nhận lỗi vì tài nguyên đã tồn tại |

Không tự thêm retry cho mọi POST. Cần hiểu tính lặp lại an toàn, khả năng truy vấn kết quả và đường khôi phục của từng thao tác.

### 5.2. Transaction chưa hoàn tất khác dữ liệu đã lưu

Lưu phiên ở database giúp phục hồi trạng thái đã được ghi theo cơ chế của triển khai. Nó không hoàn thành thay một request bị chết giữa chừng, không gửi lại response đã mất và không phục hồi dữ liệu ngoài phạm vi transaction.

Nếu flow gọi IdP, SMTP hoặc hệ thống ngoài, một tác động ngoài có thể đã xảy ra trong khi bước tiếp theo ở Keycloak chưa hoàn tất. Cần kiểm thử và thiết kế quan sát để phân biệt, không quy mọi lỗi sau node crash thành “cache mất dữ liệu”.

## 6. Load balancer, affinity và endpoint ổn định

### 6.1. Sticky routing không phải bản sao dữ liệu

Sticky session có thể định tuyến các request liên quan tới cùng backend theo thiết kế proxy. Nó không tạo bản sao và không cứu được node đã chết. Proxy phải có đường fallback khi backend không còn sẵn sàng.

Khuyến nghị affinity và cách dùng cookie đã thay đổi qua các release. Hướng dẫn proxy hiện hành ưu tiên phân phối tải đều thay vì coi sticky routing là điều kiện bắt buộc; các cấu hình cũ cần đối chiếu phiên bản. Xem [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

Không hardcode việc phân tích một hậu tố node trong cookie mà không xác nhận nó còn được hỗ trợ. Đặc biệt, refresh và các backchannel call thường không dựa vào cookie browser theo cùng cách, nên affinity trình duyệt không quyết định toàn bộ lưu lượng.

### 6.2. Hostname và issuer không đổi theo node

Client nên dùng endpoint logic ổn định đã được cấu hình. Không cho ứng dụng lưu URL của `K1` rồi chỉ thay load balancer cho browser.

Các node phải thống nhất những giá trị cần thiết của cùng deployment: issuer, đường dẫn giao thức, nguồn dữ liệu, khóa/provider và chính sách. Không đặt mỗi node một issuer rồi mong client coi chúng là một cụm chỉ vì database dùng chung.

### 6.3. Đo thời gian phát hiện lỗi

Tách các thành phần để quan sát:

- Thời gian health check/load balancer phát hiện node lỗi.
- Thời gian cập nhật định tuyến và xử lý kết nối keep-alive cũ.
- Thời gian cluster xác định thành viên mất và phục hồi phân phối state.
- Thời gian node sống tải dữ liệu/cold cache từ nguồn bền.
- Thời gian client thử lại hoặc bắt đầu lại flow phù hợp.

Những giai đoạn có thể chồng lấn, không cộng máy móc thành một công thức bảo đảm. Đo từ lúc gây lỗi đến lúc các luồng mục tiêu đạt lại mức dịch vụ mong muốn.

## 7. Health check và dừng có kiểm soát

### 7.1. Liveness khác readiness

- Liveness trả lời tiến trình có cần được khởi động lại theo cơ chế đã thiết kế hay không.
- Readiness trả lời node có sẵn sàng nhận lưu lượng cần thiết hay không.
- Startup check phục vụ giai đoạn khởi tạo nếu nền tảng và phiên bản dùng cơ chế đó.

Không chỉ kiểm tra mở được cổng TCP. Một listener có thể đã mở nhưng node còn khởi tạo hoặc không truy cập được phụ thuộc quan trọng.

Keycloak có hướng dẫn health checks và những điều kiện của từng kiểm tra trong [Tracking instance status with health checks](https://www.keycloak.org/observability/health). Cần cấu hình đúng interface, TLS/mTLS và quyền mạng của probe; không công bố metrics/health nhạy cảm ra Internet chỉ để tiện kiểm tra.

### 7.2. Graceful shutdown khác crash

Trong dừng có kiểm soát, mục tiêu là:

```text
Đánh dấu không nhận request mới
    -> để load balancer cập nhật và drain kết nối
    -> hoàn tất request đang chạy trong giới hạn
    -> cho state/caches ổn định theo cơ chế hỗ trợ
    -> dừng tiến trình
```

Các phiên bản có cơ chế shutdown delay/timeout cần được cấu hình theo thời gian phát hiện của proxy và ngân sách dừng của orchestrator. Hướng dẫn chi tiết nằm trong phần graceful HTTP shutdown của [reverse proxy guide](https://www.keycloak.org/server/reverseproxy).

Không chép một giá trị timeout mặc định vào mọi môi trường. Nếu load balancer cần nhiều chu kỳ kiểm tra hoặc đang dùng TLS passthrough, thời gian drain có thể khác thiết kế proxy được cập nhật tức thì.

### 7.3. Ngân sách dừng và capacity còn lại

Giới hạn kết thúc cưỡng bức của nền tảng phải đủ cho quy trình dừng được chọn, cộng những bước ngoài tiến trình cần thiết. Nếu hết grace period trước khi drain xong, thử nghiệm rollout có thể thực chất trở thành crash test.

Đồng thời, những node còn lại phải có headroom. Ba node đang chạy sát tải tối đa không có nghĩa chịu được mất một node. Request dồn sang hai node có thể làm database/pool/CPU bão hòa và gây lỗi lan rộng.

Không dùng probe quá nhạy để restart hàng loạt node chỉ vì một phụ thuộc chung tạm chậm. Cần thiết kế thresholds theo khả năng phục hồi của kiến trúc.

## 8. Mất một node khác các tình huống lớn hơn

| Tình huống | Điểm cần phân tích |
|---|---|
| Một tiến trình crash | Request đang chạy, định tuyến, state còn ở nguồn bền/cache khác |
| Máy chủ chứa nhiều instance lỗi | Các bản state/instance có thật sự ở failure domain khác không? |
| Toàn cụm restart | Trạng thái nào lưu bền, trạng thái nào chỉ có ở bộ nhớ trong chế độ đó? |
| Database lỗi | Dữ liệu có thể còn nhưng node không đọc/ghi được; nhiều instance cùng bị ảnh hưởng |
| Cluster network partition | Membership, consistency và hành vi topology theo blueprint |
| Mất site/zone | Vị trí bản sao, database, mạng và quy trình failover lớn hơn |
| Node sống nhưng chậm | Timeout, queue và routing có phát hiện tình trạng không phục vụ đúng hạn không? |

Không suy “mất một pod vẫn refresh được” thành “chịu được mất database” hoặc “đa site đã an toàn”. Các failure domain và nguồn state khác nhau.

Cache không phải backup. Persistent sessions không thay backup database. Replica không thay quy trình phục hồi khi dữ liệu bị xóa/cập nhật sai.

## 9. Kế hoạch fault injection có kiểm soát

### 9.1. Chuẩn bị phạm vi và dữ liệu

Dùng môi trường được phép, có tải giới hạn và tài khoản thử. Ghi release/feature flags, số node, topology, nguồn state, phiên bản artifact và cấu hình của proxy.

Chuẩn bị các nhóm:

- Người đã login và có access token.
- Người đang có SSO session nhưng chưa mở client thứ hai.
- Người đang ở giữa bước password/MFA.
- Client đang refresh token theo chính sách thật.
- Flow broker OIDC hoặc SAML nếu đang dùng.
- Tác vụ offline access đại diện.

Không log đầy đủ cookie, authorization code, refresh token hoặc access token. Dùng mã tương quan, node, thời điểm, loại luồng và kết quả.

### 9.2. Thử dừng có kiểm soát trước

1. Thiết lập các phiên/flow thử và ghi trạng thái cơ sở.
2. Cho một node bắt đầu graceful shutdown.
3. Quan sát readiness, quyết định của load balancer và request đang chạy.
4. Thực hiện các bước tiếp theo của từng luồng qua node còn lại.
5. Đo tỷ lệ thành công, số lần phải login lại và thời gian phục hồi.
6. Thêm node mới, kiểm tra nó gia nhập/cấp cấu hình đúng và nhận được tải.

Thử này kiểm chứng quy trình maintenance. Nó chưa thay thế lỗi đột ngột vì node có thời gian drain/chuyển trạng thái.

### 9.3. Thử crash và thời điểm ranh giới

Lặp lại với lỗi đột ngột ở node được chọn, gồm các thời điểm:

| Thời điểm gây lỗi | Điều cần quan sát |
|---|---|
| Trước xử lý một request mới | Proxy chuyển tuyến và client xử lý kết nối lỗi |
| Giữa login/password/MFA | Authentication state có còn, có cần bắt đầu lại không? |
| Trước/sau callback IdP | Tương quan, replay protection và tính hợp lệ flow |
| Trong token refresh | Kết quả không xác định, rotation, lưu token mới và retry |
| Khi người dùng đang có SSO session | Tiếp tục SSO mà không nhập lại khi chính sách cho phép |
| Khi cache vừa lạnh hoặc state owner nằm ở node lỗi | Độ trễ tải lại/phục hồi và áp lực lên database |
| Khi các node sống nhận thêm tải | Queue, pool, CPU và lỗi lan rộng |

Không gây lỗi thêm node khi cụm chưa phục hồi nếu kịch bản chỉ cam kết chịu lỗi một node. Muốn thử nhiều lỗi liên tiếp, phải định nghĩa điều kiện riêng và điểm dừng.

### 9.4. Đánh giá bằng tiêu chí tách biệt

Ví dụ hồ sơ kết quả:

```text
Thời gian loại node lỗi khỏi routing
Tỷ lệ request bị gián đoạn trong cửa sổ chuyển đổi
Tỷ lệ phiên SSO còn dùng được khi lẽ ra còn hạn
Tỷ lệ login đang dở phải bắt đầu lại
Tỷ lệ refresh thành công và lỗi rotation/invalid_grant
Độ trễ p95/p99 của node sống và database
Thời gian trở về mức dịch vụ mục tiêu
Bằng chứng không bỏ kiểm tra state/nonce/MFA/quyền
```

Một thử nghiệm có thể bảo toàn hầu hết phiên nhưng vẫn có vài request lỗi. Hoặc API có thể tiếp tục hoạt động bằng token cũ trong khi refresh đã hỏng. Tách số liệu giúp tránh báo cáo một kết quả “HA đạt” thiếu phạm vi.

## 10. Chẩn đoán triệu chứng “mất phiên”

| Triệu chứng | Câu hỏi cần kiểm tra |
|---|---|
| Chỉ lỗi khi chuyển node | Node có cùng cấu hình, key provider, secret và provider phiên bản không? |
| Browser lặp redirect | Hostname/path/TLS/cookie và forwarded headers có nhất quán không? |
| Login đang dở mất, phiên đã login vẫn còn | Hai loại state nằm ở đâu và cache có giữ được bản cần thiết không? |
| Access token gọi API được nhưng refresh lỗi | API đang xác minh cục bộ; grant/session/credential hoặc routing token endpoint có lỗi gì? |
| Chỉ một client phải login lại | Override timeout, ứng dụng session hoặc flow riêng của client ra sao? |
| Tất cả node lỗi cùng lúc | Database, IdP, LDAP, DNS hoặc nguồn bí mật dùng chung có đang lỗi không? |
| Lỗi bùng lên sau node crash | Capacity còn lại, cold cache, queue và reconnect storm có được tính không? |
| Session bị từ chối sau thời gian dài | Có thực sự hết idle/max/offline timeout thay vì lỗi HA không? |
| Node mới tham gia nhưng không tiếp tục được | Cluster membership, state store và cấu hình có hiệu lực có đúng không? |

Không “sửa” bằng cách kéo dài vô hạn timeout, tắt MFA, bỏ nonce/state hoặc bỏ kiểm tra token. Một thay đổi như vậy có thể làm flow trông thành công nhưng phá thuộc tính an ninh cần giữ trong failover.

## 11. Bài tập áp dụng

Một cụm ba instance dùng database lưu bền phiên theo cấu hình đã chọn. Người vận hành dừng cưỡng bức `K1`. Sau đó:

- Portal vẫn gọi API được trong ba phút.
- Một số người đang nhập OTP phải bắt đầu lại.
- Một client nhận `invalid_grant` sau khi retry refresh.
- Hai node còn lại có độ trễ tăng mạnh.
- Load balancer vẫn gửi request tới `K1` một thời gian vì health check chậm.

**Yêu cầu:** giải thích vì sao những dấu hiệu này không thể gộp thành một nguyên nhân “database không giữ phiên”.

**Hướng phân tích:**

1. Portal có thể dùng access token còn hạn và API xác minh cục bộ. Cần thử refresh và SSO mới để đánh giá Keycloak.
2. Người đang OTP cần authentication session của flow chưa hoàn tất. Phải xem nơi lưu, bản state còn lại và khả năng chuyển node trong chế độ đang dùng.
3. Refresh có thể đã được xử lý nhưng response mất; retry cùng token có thể xung đột chính sách rotation. Cần phân tích timing và hành vi client, không bỏ kiểm soát reuse.
4. Node sống nhận tải tăng và có thể tải dữ liệu vào cache lạnh. Cần đo CPU, database, pool và queue, không chỉ số phiên.
5. Health check chậm tạo cửa sổ request vẫn đi tới backend chết, độc lập với độ bền dữ liệu phiên.
6. Thử graceful shutdown riêng để kiểm chứng drain, sau đó crash test để xác định mức gián đoạn thực tế.

Mẫu bản ghi thiết kế:

```text
Release và feature flags:
Loại phiên/state và nguồn lưu tương ứng:
Cluster/failure domain và chính sách dữ liệu:
Endpoint/issuer/cookie cần giữ nhất quán:
Routing, affinity nếu có và fallback:
Health check, drain và ngân sách shutdown:
Capacity sau mất một node:
Retry/recovery của từng client/flow:
Kịch bản và kết quả fault injection:
Giới hạn đã biết và điều kiện phải login lại:
```

Khả năng chịu lỗi của phiên được xác định bởi **loại trạng thái**, **thời điểm lỗi**, **đường truy cập tới trạng thái** và **hành vi của client**. Thiết kế HA cần bảo toàn cả tính liên tục lẫn các kiểm tra an ninh, đồng thời công bố rõ request nào có thể phải thử lại hoặc bắt đầu lại khi một instance mất.