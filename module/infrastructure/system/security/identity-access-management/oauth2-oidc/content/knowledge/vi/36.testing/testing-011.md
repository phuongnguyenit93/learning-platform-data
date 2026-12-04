# Kiểm thử gián đoạn provider, timeout và rate limit

OAuth 2.0 và OpenID Connect (OIDC) phụ thuộc vào authorization server hoặc OpenID Provider (OP) trong nhiều thời điểm của vòng đời phiên. Người dùng có thể không đăng nhập được khi authorization endpoint ngừng hoạt động; backend có thể không đổi được authorization code khi token endpoint quá tải; resource server có thể không xác minh được JWT mới khi JWKS endpoint không truy cập được; API có thể từ chối opaque token khi introspection endpoint bị gián đoạn.

Các lỗi này cần được kiểm thử có chủ đích. Một hệ thống có thể hoạt động tốt khi provider bình thường nhưng thất bại dây chuyền khi độ trễ tăng, kết nối bị ngắt, phản hồi 429 xuất hiện hoặc nhiều request cùng retry. Ngược lại, một cơ chế fallback quá rộng có thể giữ dịch vụ hoạt động bằng cách bỏ qua xác minh token hoặc chấp nhận quyền đã hết hiệu lực.

Kiểm thử resilience phải trả lời đồng thời hai câu hỏi: hệ thống duy trì được chức năng nào khi provider suy giảm, và những kiểm soát bảo mật nào vẫn phải được giữ nguyên? Bài học tập trung vào kiểm thử gián đoạn provider, timeout và rate limit trong ứng dụng web, mobile, backend và resource server.

Sau bài học, người học có thể:

- Lập bản đồ các endpoint OAuth/OIDC và xác định tác động khi từng endpoint bị gián đoạn.
- Thiết kế fault injection cho timeout, connection reset, DNS/TLS failure, HTTP 5xx và rate limit 429.
- Phân biệt lỗi hạ tầng tạm thời với OAuth error không thể khắc phục bằng retry.
- Chọn timeout, deadline, retry, backoff và jitter theo semantics của từng endpoint.
- Kiểm thử JWKS cache, introspection cache, circuit breaker và bulkhead.
- Xử lý an toàn authorization code dùng một lần và refresh token rotation khi response bị mất.
- Xác nhận hệ thống giữ nguyên xác minh token và authorization khi provider không sẵn sàng.
- Đo lường, ghi log và diễn tập quy trình xử lý sự cố mà không làm lộ credential.

## 1. Bản đồ phụ thuộc provider

Không phải mọi request trong một ứng dụng OAuth/OIDC đều cần gọi provider. Trước khi kiểm thử, cần xác định endpoint nào được gọi ở thời điểm nào và thành phần nào chịu trách nhiệm gọi.

| Endpoint hoặc thành phần | Thành phần gọi | Chức năng | Tác động khi gián đoạn |
|---|---|---|---|
| Discovery metadata | OAuth client hoặc backend | Lấy issuer, endpoint và capability | Không thể bootstrap cấu hình hoặc làm mới metadata |
| Authorization endpoint | Browser/external user-agent | Đăng nhập và consent | Người dùng không bắt đầu hoặc hoàn tất login |
| Token endpoint | Client/backend | Đổi code, refresh token hoặc thực hiện grant | Không nhận được token mới |
| JWKS endpoint | Client hoặc resource server | Lấy public key xác minh JWT | Có thể không xác minh được token dùng khóa chưa cache |
| Introspection endpoint | Resource server | Kiểm tra trạng thái opaque token | Không xác định được trạng thái token khi cache không còn đủ mới |
| Revocation endpoint | Client/backend | Yêu cầu thu hồi token | Không xác nhận được việc thu hồi từ authorization server |
| UserInfo endpoint | OIDC client | Lấy claim hồ sơ | Chức năng phụ thuộc UserInfo có thể suy giảm |
| Logout endpoint | Browser/client | Kết thúc phiên tại OP | Phiên SSO có thể vẫn tồn tại |

Một số hệ thống còn có gateway, service mesh, DNS resolver, proxy hoặc kho cache ở giữa. Bản đồ phụ thuộc cần ghi rõ nguồn gọi, hostname đích, môi trường, timeout, cơ chế xác thực, cache và chủ sở hữu vận hành.

### 1.1. Phân biệt chức năng tương tác và chức năng API

Authorization endpoint thường được gọi trong browser hoặc external user-agent. Khi endpoint này ngừng hoạt động, người dùng có thể không đăng nhập mới được, nhưng một phiên ứng dụng hiện tại có thể vẫn hoạt động nếu session và access token còn hợp lệ theo chính sách.

Token endpoint ảnh hưởng tới việc đổi code hoặc làm mới token. Nếu access token hiện tại còn hạn, ứng dụng có thể tiếp tục gọi API cho đến khi token hết hạn, miễn là resource server xác minh token theo cơ chế tin cậy mà không cần gọi provider cho từng request.

JWKS endpoint và introspection endpoint ảnh hưởng khác nhau:

- Với JWT, resource server có thể xác minh chữ ký bằng khóa đã cache nếu khóa đó thuộc issuer tin cậy và còn được phép sử dụng theo chính sách. Token dùng kid chưa biết không thể được chấp nhận nếu không lấy được khóa đáng tin cậy.
- Với opaque token, resource server thường cần introspection. Nếu không có kết quả active còn đủ mới theo chính sách, resource server phải từ chối request hoặc áp dụng trạng thái suy giảm đã được phê duyệt rõ ràng.

Không nên coi “provider đang lỗi” là lý do để chấp nhận token chưa xác minh, bỏ qua audience hoặc dùng dữ liệu quyền do client tự gửi.

## 2. Mục tiêu và nguyên tắc kiểm thử

Một đợt kiểm thử cần có mục tiêu rõ ràng, chẳng hạn:

- Đo thời gian người dùng nhận được thông báo khi login provider không sẵn sàng.
- Xác nhận API đang dùng JWT có khóa đã cache vẫn hoạt động theo chính sách khi JWKS tạm ngừng.
- Xác nhận API từ chối token có khóa chưa biết khi không thể tải JWKS.
- Đo tỷ lệ lỗi và thời gian phục hồi khi token endpoint trả 429.
- Kiểm tra refresh token rotation không bị phá vỡ bởi nhiều request đồng thời.
- Xác nhận logout cục bộ hoàn tất ngay cả khi revocation endpoint không phản hồi.
- Xác nhận retry không khuếch đại tải khi provider đang quá tải.

Các nguyên tắc cần giữ:

1. Dùng môi trường kiểm thử, tenant thử nghiệm và tài khoản giả lập; không gây tải phá hoại lên provider production.
2. Định nghĩa mức lỗi, thời gian fault injection, lưu lượng thử và điều kiện dừng trước khi chạy.
3. Chỉ làm hỏng đúng dependency đang kiểm thử để kết quả có thể giải thích.
4. Đo cả hành vi của client, gateway, authorization server và resource server.
5. Không vô hiệu hóa signature validation, TLS validation, audience validation hoặc authorization để làm test pass.
6. Kiểm tra cả phục hồi sau khi provider hoạt động lại, không chỉ hành vi trong lúc lỗi.
7. Không đưa access token, refresh token, authorization code, client secret hoặc private key vào test report và log.

### 2.1. Phân loại lỗi cần mô phỏng

| Loại lỗi | Ví dụ | Mục tiêu kiểm thử |
|---|---|---|
| Latency | Provider phản hồi chậm hơn bình thường | Timeout, deadline và giới hạn tài nguyên |
| Timeout | Không có response trước deadline | Xử lý trạng thái không chắc chắn và retry |
| Connection failure | DNS failure, refused, reset | Phân biệt lỗi kết nối và lỗi giao thức |
| TLS failure | Certificate invalid, handshake failure | Giữ nguyên xác minh TLS |
| Server failure | HTTP 500, 502, 503, 504 | Backoff và phục hồi |
| Rate limit | HTTP 429 và Retry-After | Tôn trọng giới hạn, tránh retry storm |
| Partial failure | Token endpoint hoạt động nhưng JWKS lỗi | Cô lập dependency và chức năng |
| Bad response | JSON lỗi, thiếu trường, issuer sai | Từ chối response không hợp lệ |
| Key rotation | kid mới xuất hiện trong lúc JWKS lỗi | Cache và xác minh chữ ký an toàn |
| Recovery | Provider hoạt động trở lại | Xóa trạng thái breaker, refresh cache và phục hồi tải |

## 3. Chuẩn bị môi trường fault injection

Có thể dùng một provider giả lập, một tenant thử nghiệm của provider thật hoặc một proxy kiểm thử có khả năng tạo lỗi có kiểm soát. Mỗi cách phù hợp với mục tiêu khác nhau.

**Provider giả lập** phù hợp để kiểm tra response OAuth/OIDC cụ thể, ví dụ 429, invalid_grant, JWKS thiếu khóa hoặc metadata sai issuer. Nó giúp tạo test lặp lại được và không phụ thuộc trạng thái nhà cung cấp bên ngoài.

**Test tenant của provider thật** phù hợp để xác nhận tương tác thực tế như discovery, TLS, client authentication, rate limit được công bố và hành vi refresh token. Cần tuân thủ giới hạn thử nghiệm của provider.

**Fault-injection proxy** phù hợp để thêm độ trễ, reset kết nối hoặc chặn một hostname cụ thể. Proxy phải đặt trong môi trường thử nghiệm và giới hạn đúng luồng được giao.

### 3.1. Kiểm soát trước khi chạy

Trước khi tạo lỗi, ghi nhận baseline:

- Tỷ lệ thành công của login, token exchange, refresh và API request.
- Độ trễ p50, p95, p99 của từng endpoint.
- Số request đồng thời và throughput.
- JWKS/introspection cache hit ratio.
- Số token validation failure theo nguyên nhân.
- Số lần retry và số request thực sự tới provider.
- Tình trạng đồng bộ thời gian và kết nối mạng.

Định nghĩa trước:

- Thời lượng fault injection.
- Tỷ lệ request bị lỗi hoặc mức latency được thêm vào.
- Lưu lượng tối đa.
- SLO hoặc ngưỡng dừng.
- Người chịu trách nhiệm quan sát và khôi phục.
- Cách xác nhận không còn credential thử nghiệm hoặc dữ liệu giả bị bỏ sót.

Không tạo outage đồng thời trên nhiều endpoint nếu mục tiêu chỉ là xác định ảnh hưởng của một endpoint. Sau khi từng lỗi riêng lẻ đã được hiểu, mới kiểm thử một số tổ hợp có kiểm soát.

## 4. Kiểm thử gián đoạn theo từng endpoint

### 4.1. Authorization endpoint

Mô phỏng authorization endpoint trả 503, timeout, DNS failure hoặc TLS handshake failure.

Kiểm tra:

- Browser hiển thị thông báo đăng nhập tạm thời không khả dụng.
- Client không tạo phiên đăng nhập thành công khi chưa có kết quả xác thực hợp lệ.
- Người dùng có thể thử lại sau khi provider phục hồi.
- Nút đăng nhập không tạo nhiều authorization transaction không cần thiết.
- State, nonce và PKCE verifier của giao dịch thất bại được tiêu thụ hoặc xóa theo chính sách.
- Một phiên ứng dụng hiện tại không bị đăng xuất ngoài ý muốn chỉ vì login mới thất bại.
- Client không chuyển sang một issuer khác hoặc một trang đăng nhập không tin cậy mà không có lựa chọn và cấu hình rõ ràng.

Không tự động chuyển sang tài khoản nội bộ yếu hơn khi SSO gặp sự cố nếu điều đó có thể vượt qua chính sách xác thực của tenant. Fallback identity provider phải là một phương án được cấu hình và kiểm thử riêng, có xác minh issuer, audience và policy tương đương.

### 4.2. Token endpoint

Token endpoint có thể bị chậm, trả 429, 5xx hoặc đóng kết nối sau khi nhận request.

Kiểm tra hai trường hợp riêng:

**Authorization code exchange:** Code thường có thời hạn ngắn và chỉ dùng một lần. Nếu client timeout sau khi gửi token request, server có thể đã tiêu thụ code và phát token nhưng response bị mất. Client không thể biết chắc code còn dùng được hay không.

- Không retry mù cùng authorization code.
- Nếu transport chứng minh request chưa được gửi, có thể xử lý theo logic kết nối cụ thể.
- Nếu không xác định được server đã xử lý hay chưa, coi trạng thái là không chắc chắn; xử lý lỗi và khởi động authorization transaction mới khi cần.
- Không tạo application session cho đến khi có token response hợp lệ và hoàn tất xác minh.
- Không ghi code hoặc token response vào log để điều tra.

**Refresh token exchange:** Với refresh token rotation, một lần refresh có thể làm token cũ mất hiệu lực và trả token mới. Nếu response bị mất sau khi server đã xoay vòng, gửi lại refresh token cũ có thể bị xem là reuse và dẫn tới thu hồi token family theo chính sách của provider.

- Đồng bộ các request refresh để chỉ có một refresh đang diễn ra cho mỗi phiên.
- Lưu token mới theo thứ tự an toàn khi nhận được response hợp lệ.
- Không cho nhiều thread hoặc tab dùng cùng refresh token đồng thời.
- Nếu kết quả refresh không xác định, không retry liên tục token cũ; áp dụng quy trình recovery hoặc yêu cầu đăng nhập lại theo phản hồi và chính sách của authorization server.

### 4.3. JWKS endpoint

Mô phỏng JWKS endpoint timeout, trả 5xx, DNS failure hoặc trả bộ khóa thiếu kid cần thiết.

Kiểm tra:

- Token có kid đã cache vẫn được xác minh theo chính sách cache.
- Token có kid mới kích hoạt một lần refresh có kiểm soát.
- Nhiều request cùng gặp unknown kid không tạo request storm tới JWKS.
- Nếu không lấy được khóa đáng tin cậy, token bị từ chối.
- Không lấy khóa từ URL tùy ý trong JWT header.
- Không dùng khóa từ issuer khác chỉ vì trùng kid.
- Khi provider phục hồi, cache được cập nhật và token dùng khóa mới được xử lý đúng.

Một điểm cần kiểm tra riêng là tình huống issuer loại bỏ một khóa do sự cố bảo mật. Cache dài có thể giữ khóa cũ sau khi issuer muốn ngừng tin cậy nó. Cần có cơ chế emergency key distrust hoặc invalidation phù hợp, không chỉ dựa vào TTL thông thường.

### 4.4. Introspection endpoint

Với opaque access token, mô phỏng introspection endpoint chậm, trả 429/5xx hoặc không kết nối được.

Kiểm tra:

- Resource server dùng kết quả cache còn trong thời hạn cho phép nếu chính sách cho phép.
- Cache không kéo dài trạng thái active vượt quá giới hạn được phê duyệt.
- Khi cache hết hạn và introspection không sẵn sàng, request bị từ chối an toàn.
- Resource server không tự coi opaque token là JWT hoặc cố giải mã token.
- Response introspection sai issuer, thiếu active hoặc sai audience không được chấp nhận.
- Khi endpoint phục hồi, cache và request được làm mới mà không tạo đột biến tải.

Nếu sản phẩm cho phép một khoảng hoạt động suy giảm dựa trên kết quả introspection cache, cần xác định rõ TTL tối đa, loại endpoint được phép, độ nhạy dữ liệu và nguy cơ token đã bị thu hồi trong khoảng đó. Đây là quyết định chính sách, không phải fallback tự động.

### 4.5. Revocation endpoint

Mô phỏng revocation endpoint timeout, trả 429 hoặc 5xx khi người dùng đăng xuất hoặc quản trị viên thu hồi token.

Kiểm tra:

- Ứng dụng vô hiệu hóa phiên cục bộ ngay theo thiết kế.
- Credential cục bộ được xóa khỏi vùng lưu trữ phù hợp.
- Hệ thống không tuyên bố remote revocation đã thành công khi chưa có kết quả xác nhận.
- Nếu có retry hoặc hàng đợi phía server, credential được bảo vệ và retry bị giới hạn.
- Trạng thái pending revocation được quan sát và cảnh báo.
- API tiếp tục áp dụng thời hạn token, introspection hoặc cơ chế thu hồi đã thiết kế.

Đăng xuất cục bộ và thu hồi token ở authorization server là hai hành động khác nhau. Nếu revocation endpoint không sẵn sàng, ứng dụng vẫn cần kết thúc phiên cục bộ theo chính sách và thông báo rõ khi cần rằng việc thu hồi phía provider chưa được xác nhận.

### 4.6. Discovery metadata và UserInfo

Với discovery metadata, kiểm thử cache hợp lệ, timeout khi refresh, metadata thay đổi endpoint và metadata có issuer không khớp. Client không được dùng metadata mới chỉ vì tải được; trường issuer và endpoint phải thỏa cấu hình tin cậy.

Với UserInfo, kiểm thử timeout hoặc rate limit riêng. Nếu ứng dụng đã có các claim tối thiểu từ ID token đã xác minh và không cần UserInfo cho quyết định hiện tại, có thể giữ chức năng không phụ thuộc UserInfo. Nếu policy yêu cầu dữ liệu UserInfo mới nhất, phải xử lý lỗi theo policy và không tự dùng hồ sơ cũ như thể vừa được xác minh.

## 5. Timeout và deadline

Timeout xác định thời gian một thao tác chờ phản hồi. Deadline giới hạn tổng thời gian cho toàn bộ chuỗi xử lý, kể cả các lần retry và thời gian chờ giữa chúng.

Một token request có thể gồm:

1. DNS resolution.
2. TCP connection.
3. TLS handshake.
4. Gửi request.
5. Chờ response.
6. Parse và xác minh response.

Nếu chỉ cấu hình một timeout tổng quá dài, thread có thể bị giữ lâu và làm cạn connection pool. Nếu timeout quá ngắn, request hợp lệ có thể bị hủy khi provider đang có tải bình thường.

### 5.1. Tách timeout theo giai đoạn

Có thể cấu hình riêng:

- DNS timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout.
- Tổng request deadline.
- Authorization transaction timeout ở cấp trải nghiệm người dùng.

Giá trị cụ thể cần dựa trên latency baseline, SLO, vị trí mạng và giới hạn của provider. Không có một con số chung phù hợp cho mọi hệ thống.

### 5.2. Deadline xuyên suốt request

Một thao tác có thể đi qua nhiều service. Nếu mỗi service tự đặt timeout lớn, tổng thời gian chờ có thể vượt xa deadline của request ban đầu.

Ví dụ, browser chờ BFF, BFF gọi token endpoint và gateway gọi thêm service nội bộ. Cần truyền hoặc tính deadline còn lại để các lớp phía sau không tiếp tục chờ khi caller đã hết thời gian.

Khi deadline hết:

- Hủy công việc có thể hủy an toàn.
- Giải phóng connection và thread.
- Ghi nhận timeout theo endpoint và giai đoạn.
- Không tự suy luận rằng provider chưa xử lý request.
- Với thao tác one-time hoặc rotation, xử lý trạng thái không chắc chắn theo giao thức.

### 5.3. Kiểm thử timeout ở ranh giới

Kiểm thử các trường hợp:

- Response đến ngay trước deadline.
- Response đến ngay sau deadline.
- DNS thành công nhưng TCP timeout.
- TCP thành công nhưng TLS handshake timeout.
- Request đã gửi nhưng response bị ngắt.
- Response nhận đủ nhưng parse lỗi.
- Một node chậm trong khi các node khác bình thường.
- Caller hết deadline nhưng downstream vẫn tiếp tục chạy.

Đặc biệt kiểm tra tài nguyên sau timeout: connection pool, worker thread, pending future, retry queue và transaction record không được tăng vô hạn.

## 6. Retry, backoff và jitter

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không phù hợp có thể khuếch đại sự cố. Khi provider quá tải, hàng nghìn client cùng retry ngay lập tức có thể làm tải tăng thêm và kéo dài outage.

### 6.1. Exponential backoff có giới hạn

Một chiến lược phổ biến tăng khoảng chờ theo số lần retry:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
actual_delay = random(0, delay)
~~~

Jitter ngẫu nhiên giúp các client không retry đồng loạt. Cần có:

- Số lần retry tối đa.
- Tổng deadline.
- Giới hạn max delay.
- Jitter.
- Ngân sách retry theo endpoint hoặc client.
- Hành vi dừng khi lỗi không thể khắc phục bằng retry.

Không retry vô hạn và không để mỗi tầng tự retry độc lập mà không có ngân sách chung. Nếu client, gateway và service cùng retry ba lần, một request ban đầu có thể tạo nhiều request tới provider.

### 6.2. Phân biệt lỗi có thể retry

| Kết quả | Hướng xử lý thường gặp |
|---|---|
| DNS timeout tạm thời | Retry giới hạn với backoff nếu còn deadline |
| Connection reset trước khi gửi request | Có thể retry theo semantics và bằng chứng transport |
| HTTP 429 | Tôn trọng Retry-After nếu có, giảm tốc độ và giới hạn retry |
| HTTP 500/502/503/504 | Retry có kiểm soát nếu thao tác cho phép |
| TLS certificate invalid | Không retry mù; xử lý chứng thư hoặc trust configuration |
| Hostname mismatch | Không bỏ hostname verification |
| HTTP 400 invalid_request | Sửa request; không retry nguyên trạng |
| invalid_client | Kiểm tra client authentication và cấu hình |
| invalid_grant | Kiểm tra code/refresh token, expiry, reuse và transaction; không retry mù |
| invalid_scope | Sửa scope hoặc policy; không retry nguyên trạng |
| access_denied | Tôn trọng quyết định từ chối; không tự động gửi lại |
| Response không đúng schema | Từ chối và điều tra; không diễn giải trường thiếu thành quyền mặc định |

Bảng này là hướng dẫn vận hành; quyết định cuối cùng cần xét endpoint, HTTP method và semantics của giao thức.

### 6.3. Authorization code không phải request retry thông thường

Authorization code thường chỉ được đổi một lần. Khi token endpoint timeout sau khi nhận code, client không biết chắc server đã tiêu thụ code chưa.

Không gửi lại code theo vòng lặp retry chung. Nếu không thể xác định request chưa được gửi, xử lý như giao dịch có kết quả không chắc chắn và bắt đầu authorization flow mới khi cần. Việc tạo session chỉ được thực hiện sau khi nhận và xác minh token response hợp lệ.

### 6.4. Refresh token rotation cần single-flight

Nếu nhiều request cùng phát hiện access token sắp hết hạn, chúng có thể đồng thời dùng cùng refresh token. Với rotation, chỉ một request có thể thành công; request khác dùng token cũ có thể bị coi là reuse.

Cách kiểm soát:

- Khóa hoặc điều phối refresh theo phiên/credential.
- Một refresh request đang chạy; các request khác chờ kết quả.
- Cập nhật access token và refresh token mới như một thao tác nhất quán.
- Không cho tab hoặc worker khác dùng token cũ sau khi rotation hoàn tất.
- Khi kết quả không chắc chắn, áp dụng recovery theo chính sách provider thay vì retry mù.
- Ghi metric về refresh collision và reuse detection mà không log token.

## 7. Kiểm thử rate limit và HTTP 429

Rate limit giới hạn tốc độ hoặc số lượng request mà client có thể gửi tới provider. Provider có thể áp dụng quota theo client, IP, user, tenant, endpoint hoặc một tổ hợp các chiều.

Khi bị giới hạn, server có thể trả HTTP 429 Too Many Requests và có thể kèm Retry-After. Client cần tôn trọng phản hồi này, giảm tốc độ và tránh gửi lại ngay.

### 7.1. Các tình huống rate limit cần mô phỏng

- Một client vượt quota token endpoint.
- Nhiều người dùng cùng tenant đồng thời refresh.
- Một resource server tạo quá nhiều introspection request.
- Nhiều instance cùng refresh JWKS khi gặp unknown kid.
- Một client gửi nhiều authorization request do người dùng nhấn nút nhiều lần.
- Một hệ thống retry đồng loạt sau khi provider phục hồi.
- Một client bị giới hạn nhưng các client khác vẫn còn quota.

### 7.2. Retry-After

Nếu response có Retry-After, client nên tôn trọng thời gian server yêu cầu trong giới hạn deadline và chính sách retry. Giá trị có thể biểu diễn khoảng giây hoặc một HTTP-date.

Kiểm thử:

- Retry-After hợp lệ dạng số giây.
- Retry-After hợp lệ dạng HTTP-date.
- Header thiếu hoặc không parse được.
- Thời gian chờ lớn hơn deadline caller.
- Nhiều client nhận cùng Retry-After.
- Đồng hồ client lệch khi xử lý HTTP-date.

Không retry sớm hơn thời gian provider yêu cầu chỉ vì UI đang chờ. Nếu thời gian chờ vượt deadline, trả trạng thái tạm thời cho caller hoặc đưa tác vụ vào quy trình phù hợp.

### 7.3. Giới hạn concurrency và request rate

Rate limit không chỉ là số request mỗi giây. Một provider có thể giới hạn số kết nối đồng thời hoặc số lần gọi một endpoint nhạy cảm. Hệ thống có thể dùng:

- Token bucket hoặc leaky bucket để kiểm soát tốc độ.
- Semaphore để giới hạn request đồng thời.
- Queue có giới hạn để hấp thụ burst ngắn.
- Single-flight để gộp các request refresh giống nhau.
- Cache để giảm discovery, JWKS hoặc introspection call theo chính sách.
- Fairness theo tenant/client để một tenant không chiếm toàn bộ quota.

Queue phải có giới hạn. Khi đầy, hệ thống cần từ chối hoặc trì hoãn có kiểm soát thay vì giữ request vô hạn trong bộ nhớ.

### 7.4. Tránh retry storm và thundering herd

Sau khi provider phục hồi, nhiều client có thể cùng thử lại. Để tránh đợt tải tăng đột biến:

- Dùng exponential backoff và jitter.
- Giới hạn số request đồng thời.
- Phân tán thời điểm refresh token và cache.
- Gộp request JWKS refresh theo issuer.
- Không retry cùng lỗi ở mọi tầng.
- Có retry budget và circuit breaker.
- Theo dõi số request retry so với request gốc.

Một chỉ số hữu ích là retry amplification:

~~~text
retry_amplification =
    total_provider_requests / original_logical_requests
~~~

Nếu chỉ số này tăng mạnh trong lúc provider suy giảm, retry policy đang làm tải nặng thêm.

## 8. Circuit breaker, bulkhead và cache

Các cơ chế resilience giúp giới hạn ảnh hưởng khi provider không ổn định. Chúng cần được cấu hình theo từng dependency và không được thay thế xác minh bảo mật.

### 8.1. Circuit breaker

Circuit breaker có thể có ba trạng thái:

- **Closed:** request được phép đi qua; hệ thống theo dõi lỗi.
- **Open:** tạm ngừng gọi dependency sau khi vượt ngưỡng lỗi.
- **Half-open:** cho một số request thử nghiệm để xác định provider đã phục hồi chưa.

Một luồng minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Probe thành công
    HalfOpen --> Open: Probe thất bại
~~~

Cần kiểm thử:

- Ngưỡng lỗi và cửa sổ đo.
- Thời gian open.
- Số probe ở half-open.
- Hành vi khi nhiều instance cùng mở breaker.
- Phân loại lỗi: 429, 5xx, timeout và lỗi cấu hình không nên bị gộp tùy tiện.
- Recovery không tạo request burst.

Circuit breaker không có nghĩa token được chấp nhận khi provider không sẵn sàng. Nếu không có bằng chứng xác minh hợp lệ, request vẫn phải bị từ chối.

### 8.2. Bulkhead

Bulkhead tách tài nguyên theo dependency để sự cố một endpoint không chiếm hết thread hoặc connection pool của toàn ứng dụng.

Ví dụ:

- Pool riêng cho token endpoint.
- Pool riêng cho introspection.
- Giới hạn riêng cho JWKS refresh.
- Queue riêng cho revocation hoặc tác vụ nền.
- Giới hạn số request login đồng thời.

Kiểm thử khi introspection bị treo để xác nhận token endpoint và API khác không bị cạn thread. Cũng kiểm tra pool riêng không quá nhỏ tới mức tạo timeout giả khi provider bình thường.

### 8.3. JWKS cache

JWKS cache có thể giúp resource server xác minh JWT khi JWKS endpoint tạm thời không sẵn sàng, nhưng cần phân biệt:

- kid đã có trong cache và khóa vẫn được phép tin cậy theo chính sách.
- kid chưa biết, cần refresh.
- Khóa đã bị issuer loại bỏ khẩn cấp.
- Metadata hoặc JWKS cache đã quá hạn.

Không dùng khóa không rõ nguồn gốc. Nếu khóa mới không thể lấy và chữ ký không thể xác minh, từ chối token. Cần có đường xử lý emergency key distrust khi issuer thông báo khóa bị xâm phạm.

### 8.4. Introspection cache

Introspection cache có thể giảm tải provider, nhưng cache active có thể tiếp tục cho phép token đã bị thu hồi trong khoảng TTL.

Cần định nghĩa:

- TTL tối đa cho kết quả active.
- Có cache kết quả inactive hay không.
- Cache key có gắn issuer, token fingerprint và resource context phù hợp không.
- Cách invalidation khi có revocation event.
- Hành vi khi cache hết hạn và introspection endpoint lỗi.
- Endpoint hoặc hành động nhạy cảm nào cần kiểm tra trạng thái mới nhất.

Không lưu token nguyên vẹn làm cache key nếu có thể dùng fingerprint an toàn. Không trả kết quả active chỉ vì cache backend lỗi hoặc dữ liệu cache bị thiếu.

## 9. Fail-safe khi provider không sẵn sàng

Tính sẵn sàng không được đạt bằng cách bỏ qua kiểm soát xác thực hoặc authorization. Cần xác định trước chức năng nào có thể tiếp tục và điều kiện nào phải từ chối.

| Tình huống | Hành vi có thể chấp nhận theo policy | Hành vi phải tránh |
|---|---|---|
| Authorization endpoint down | Báo login tạm thời không khả dụng; giữ phiên hiện tại còn hợp lệ | Tạo phiên đăng nhập không có xác thực |
| Token endpoint down | Dùng access token hiện tại còn hợp lệ theo policy; yêu cầu login lại khi cần | Cấp token giả hoặc retry code vô hạn |
| JWKS down, kid đã cache | Xác minh bằng khóa đã cache nếu vẫn được tin cậy và policy cho phép | Bỏ qua chữ ký |
| JWKS down, kid chưa biết | Từ chối token | Tin payload đã giải mã |
| Introspection down | Dùng cache còn mới nếu policy cho phép; nếu không thì từ chối | Coi opaque token là active mặc định |
| Revocation down | Kết thúc phiên cục bộ; ghi nhận remote revocation chưa xác nhận | Báo đã thu hồi thành công khi chưa có xác nhận |
| UserInfo down | Tiếp tục nếu claim cần thiết đã có và được xác minh, nếu policy cho phép | Dùng claim cũ như dữ liệu vừa được xác minh |
| Rate limit | Giảm tốc độ, tôn trọng Retry-After, trả trạng thái tạm thời | Retry liên tục hoặc chuyển sang issuer không tin cậy |

Đối với JWT, việc xác minh cục bộ có thể giảm phụ thuộc vào provider trong thời gian ngắn, nhưng chữ ký, issuer, audience, thời hạn và policy vẫn phải được kiểm tra. Đối với opaque token, nếu không có introspection result hoặc cache active còn hợp lệ, resource server không có đủ căn cứ để chấp nhận.

## 10. Test matrix cho timeout, outage và rate limit

Một test matrix giúp bảo đảm từng dependency và từng loại credential được kiểm tra riêng.

| Endpoint | Fault injection | Kết quả mong đợi |
|---|---|---|
| Authorization | 503 | Login thất bại có thông báo; không tạo session |
| Authorization | Timeout sau khi user đã xác thực | Client xử lý transaction hết hạn hoặc trạng thái chưa rõ; không tạo phiên giả |
| Token | 429 + Retry-After | Retry có giới hạn, tôn trọng thời gian chờ |
| Token | Timeout sau khi gửi code | Không retry mù code; không tạo session khi thiếu token response |
| Token | 5xx trong refresh rotation | Không tạo refresh storm; xử lý trạng thái không chắc chắn |
| JWKS | Timeout, kid đã cache | Xác minh theo policy cache |
| JWKS | Timeout, kid mới | Từ chối vì không xác minh được |
| JWKS | 429 | Gộp refresh, backoff và giới hạn concurrency |
| Introspection | 503 | Cache active còn hợp lệ có thể dùng theo policy; hết hạn thì từ chối |
| Introspection | 429 | Giảm tốc độ và không tạo request storm |
| Revocation | Timeout | Logout cục bộ; remote status pending/unknown |
| Discovery | Metadata sai issuer | Từ chối metadata và không đổi endpoint tin cậy |
| UserInfo | Timeout | Chức năng phụ thuộc UserInfo suy giảm có kiểm soát |
| Network | DNS failure | Báo lỗi dependency; không fallback sang hostname không tin cậy |
| TLS | Certificate invalid | Từ chối kết nối; không tắt validation |

Ngoài từng dòng, cần kiểm tra khôi phục: provider phục hồi, breaker đóng lại, cache được làm mới, queue được xử lý có giới hạn và request mới không bị ảnh hưởng bởi trạng thái lỗi cũ.

## 11. Kiểm thử end-to-end và pseudo-test

Một bài test end-to-end có thể mô phỏng provider trả 429 ở token endpoint trong lúc nhiều người dùng hoàn tất login.

~~~text
test_token_endpoint_rate_limit_does_not_create_retry_storm:

    provider.token_endpoint = respond_429(
        retry_after = 5 seconds,
        for_first = configured_request_count
    )

    start_concurrent_authorization_code_exchanges(test_users)

    assert client_respects_retry_after()
    assert retry_count_is_bounded()
    assert total_deadline_is_respected()
    assert no_unbounded_queue_growth()
    assert no_duplicate_application_sessions()
    assert authorization_codes_are_not_retried_blindly()
    assert no_tokens_or_codes_are_written_to_logs()

    provider.token_endpoint = healthy()

    assert circuit_breaker_recovers()
    assert request_rate_ramps_up_gradually()
    assert new_authorization_transactions_succeed()
~~~

Một test khác cho JWKS:

~~~text
test_unknown_kid_fails_closed_when_jwks_is_unavailable:

    cache.store(trusted_key(kid = "known-key"))

    provider.jwks_endpoint = timeout()

    knownToken = signToken(kid = "known-key")
    unknownToken = signToken(kid = "new-key")

    assert verify(knownToken) == according_to_cache_policy
    assert verify(unknownToken) == rejected
    assert signature_validation_is_never_skipped()
    assert jwks_refresh_is_coalesced()
    assert no_untrusted_key_is_loaded()
~~~

Pseudo-test cần được chuyển thành test thực tế ở các tầng phù hợp. Với test token rotation, dùng provider giả lập có trạng thái refresh token để kiểm tra reuse detection và response bị mất; không chỉ mock một HTTP 500 tĩnh.

### 11.1. Kiểm tra trạng thái ứng dụng sau lỗi

Không chỉ kiểm tra HTTP status. Cần xác nhận:

- Không có application session được tạo khi token exchange chưa hoàn tất.
- Authorization transaction lỗi đã hết hạn hoặc bị tiêu thụ đúng cách.
- Không có token cũ bị ghi đè bởi response lỗi.
- Không có refresh token mới bị mất do race condition.
- Queue và cache không giữ credential quá thời hạn.
- Người dùng nhận được trạng thái có thể hành động, ví dụ thử lại sau hoặc đăng nhập lại.
- Tenant và issuer context không bị đổi trong lúc retry.

## 12. Quan sát và chỉ số resilience

Để biết retry và fallback có hoạt động đúng, cần đo cả lỗi lẫn tải phát sinh.

Các chỉ số nên có:

| Nhóm | Metric gợi ý |
|---|---|
| Availability | Success/error rate theo endpoint và issuer |
| Latency | p50, p95, p99; DNS/connect/TLS/response duration |
| Timeout | Timeout count và giai đoạn xảy ra |
| Rate limit | 429 count, Retry-After distribution |
| Retry | Retry count, retry budget consumed, retry amplification |
| Circuit breaker | State, transition count, open duration, probe result |
| Cache | JWKS/introspection hit ratio, age, refresh failure |
| Token | Validation failure theo signature, issuer, audience, exp, nbf |
| Refresh | Refresh collision, rotation failure, reuse detection |
| Resource | Thread/connection pool usage, queue depth, rejected work |
| User experience | Login completion rate, time to login, reauthentication rate |

### 12.1. Log an toàn

Có thể ghi:

- Correlation ID hoặc transaction ID không mang khả năng xác thực.
- Endpoint name, issuer ID theo cấu hình và environment.
- HTTP status, OAuth error code và duration.
- Retry attempt, backoff duration và circuit breaker state.
- Cache hit/miss, kid hoặc fingerprint public key theo policy.
- Kết quả token validation dưới dạng nhóm lỗi.
- Số lần refresh collision hoặc transaction bị tiêu thụ.

Không ghi:

- Authorization code.
- Access token, refresh token hoặc ID token nguyên vẹn.
- Client secret hoặc private key.
- PKCE verifier, session cookie hoặc recovery code.
- DPoP proof có thể bị phát lại.
- Toàn bộ callback URL chứa code hoặc state.
- Introspection request/response chứa token nguyên vẹn.

Log phải cho phép liên kết sự kiện mà không trở thành kho credential thứ hai.

## 13. Quy trình diễn tập và xử lý sự cố

Một diễn tập tốt gồm chuẩn bị, tạo lỗi, quan sát, khôi phục và đánh giá.

1. Chọn một dependency và một kịch bản lỗi cụ thể.
2. Xác định tenant, client, lưu lượng và thời gian thử nghiệm.
3. Ghi baseline và thông báo cho người quan sát.
4. Bật fault injection theo mức đã định.
5. Theo dõi client, provider mock, gateway và resource server.
6. Xác nhận các hành vi bảo mật vẫn được giữ.
7. Tắt fault injection và quan sát quá trình phục hồi.
8. Kiểm tra cache, queue, connection pool và breaker.
9. Đối chiếu metric/log và xác định nguyên nhân nếu có sai lệch.
10. Cập nhật runbook và test tự động.

### 13.1. Ví dụ: token endpoint bị rate limit

Một đợt phát hành ứng dụng làm nhiều phiên cùng refresh gần thời điểm. Provider trả 429 với Retry-After. Client cũ lập tức retry, khiến số request tăng và provider tiếp tục giới hạn.

Nhóm vận hành:

- Dừng retry không giới hạn.
- Bật giới hạn concurrency theo client.
- Tôn trọng Retry-After và thêm jitter.
- Gộp refresh đồng thời theo session.
- Giữ access token hiện tại chỉ tới thời hạn và theo policy.
- Không cấp quyền mới hoặc kéo dài token cũ ngoài cơ chế được provider hỗ trợ.
- Theo dõi 429, retry amplification và refresh collision.
- Tăng tải trở lại từ từ khi provider phục hồi.

Test được coi là đạt khi hệ thống giảm tải trong lúc bị giới hạn, không tạo nhiều refresh request cho cùng phiên, không làm lộ token và phục hồi mà không có login session trùng hoặc sai chủ thể.

### 13.2. Ví dụ: JWKS endpoint không sẵn sàng

Issuer bắt đầu ký token bằng khóa mới nhưng resource server không thể truy cập JWKS. Các token dùng khóa cũ đã có trong cache vẫn có thể được xác minh nếu cache còn được phép dùng. Token mới dùng kid chưa biết phải bị từ chối cho đến khi có public key tin cậy.

Nhóm kiểm thử cần xác nhận:

- Request dùng key đã cache tuân thủ cache policy.
- Request dùng unknown kid không được chấp nhận.
- Nhiều request không tạo hàng loạt JWKS fetch.
- Không lấy khóa từ JWT header.
- Khi JWKS phục hồi, key mới được tải và token hợp lệ được xác minh.
- Nếu key cũ bị issuer thu hồi khẩn cấp, emergency invalidation có hiệu lực.

## 14. Checklist trước khi phát hành

| Khu vực | Câu hỏi cần xác nhận |
|---|---|
| Dependency map | Đã liệt kê discovery, authorization, token, JWKS, introspection, revocation và UserInfo? |
| Fault injection | Có thể tạo timeout, reset, 429, 5xx, DNS/TLS failure trong môi trường an toàn? |
| Timeout | DNS, connect, TLS, response và total deadline được cấu hình? |
| Retry | Có retry budget, backoff, jitter và phân loại lỗi? |
| Authorization code | Không retry mù code khi trạng thái exchange không chắc chắn? |
| Refresh rotation | Có single-flight và xử lý response bị mất/reuse detection? |
| JWKS | Cache, refresh coalescing, unknown kid và emergency key distrust đã được kiểm thử? |
| Introspection | Cache active có TTL giới hạn và fail-safe khi hết hạn? |
| Rate limit | Tôn trọng Retry-After và giới hạn concurrency/queue? |
| Circuit breaker | Có ngưỡng, half-open probe và recovery có kiểm soát? |
| Bulkhead | Sự cố một endpoint không làm cạn tài nguyên toàn hệ thống? |
| Fail-safe | Không bỏ qua chữ ký, issuer, audience, thời hạn hoặc authorization? |
| Logout | Local logout và remote revocation được phân biệt rõ? |
| Observability | Có metric cho latency, timeout, 429, retry, cache và breaker? |
| Secret handling | Log và report không chứa token, code, secret hoặc verifier? |

## 15. Tự kiểm tra

**Tình huống 1:** Token endpoint timeout sau khi client đã gửi authorization code. Có nên retry code ba lần với exponential backoff không?

Không. Server có thể đã tiêu thụ code và phát token nhưng response bị mất. Client cần xử lý trạng thái không chắc chắn; nếu không xác định request chưa được gửi, có thể phải bắt đầu authorization transaction mới. Không tạo session khi chưa có token response hợp lệ.

**Tình huống 2:** Provider trả 429 cùng Retry-After là 10 giây. Client nên retry ngay vì người dùng đang chờ không?

Không. Client cần tôn trọng thời gian server yêu cầu trong giới hạn deadline. Nếu không thể chờ, trả trạng thái tạm thời hoặc hướng dẫn thử lại; không gửi request dồn dập.

**Tình huống 3:** JWKS endpoint không truy cập được nhưng JWT dùng kid đã cache. Có phải từ chối mọi token ngay lập tức không?

Không nhất thiết. Có thể xác minh bằng khóa tin cậy đã cache nếu cache còn hợp lệ và policy cho phép. Tuy nhiên, token dùng kid chưa biết hoặc khóa đã bị distrust phải bị từ chối.

**Tình huống 4:** Introspection endpoint lỗi, opaque token không có kết quả cache active còn mới. Resource server có thể coi token hợp lệ vì client đã đăng nhập trước đó không?

Không. Nếu không có bằng chứng trạng thái token đủ tin cậy theo policy, resource server phải từ chối. Không tự coi opaque token là active.

**Tình huống 5:** Hai request cùng refresh một refresh token có rotation. Cả hai nhận response lỗi hoặc một request thành công, request kia bị invalid_grant. Có nên retry token cũ không?

Không nên retry mù. Cần single-flight để ngăn race; nếu đã xảy ra, xác định token nào là token mới được cấp và xử lý reuse theo policy của provider. Có thể cần yêu cầu đăng nhập lại.

**Tình huống 6:** Revocation endpoint timeout khi người dùng logout. Ứng dụng có nên giữ phiên cục bộ cho đến khi revocation thành công không?

Không. Ứng dụng nên kết thúc phiên cục bộ và xóa credential theo thiết kế. Cần ghi nhận remote revocation chưa xác nhận, không tuyên bố đã thu hồi phía provider.

**Tình huống 7:** Circuit breaker mở vì introspection endpoint lỗi. Có thể cho phép mọi request để giữ availability không?

Không. Circuit breaker chỉ ngăn gọi dependency đang lỗi. Nó không tạo bằng chứng token hợp lệ. Dùng cache active còn trong policy nếu có; nếu không, từ chối an toàn.

**Tình huống 8:** Provider phục hồi sau một phút outage. Hệ thống có nên cho toàn bộ client retry cùng lúc không?

Không. Dùng jitter, giới hạn concurrency, retry budget và ramp-up để tránh thundering herd.

## 16. Nguyên tắc cần ghi nhớ

- Kiểm thử riêng từng endpoint OAuth/OIDC vì outage của authorization, token, JWKS, introspection và revocation gây tác động khác nhau.
- Fault injection phải có phạm vi, lưu lượng và điều kiện dừng rõ ràng.
- Timeout cần tách theo giai đoạn và có total deadline; timeout không chứng minh server chưa xử lý request.
- Retry cần phân loại lỗi, giới hạn số lần, backoff, jitter và retry budget.
- Authorization code dùng một lần không được retry mù sau timeout.
- Refresh token rotation cần single-flight và xử lý trạng thái không chắc chắn/reuse.
- HTTP 429 cần tôn trọng Retry-After và giới hạn concurrency để tránh retry storm.
- JWKS cache chỉ được dùng theo policy; unknown key không thể xác minh thì phải từ chối.
- Introspection cache phải có TTL rõ; opaque token không có bằng chứng active thì không được chấp nhận.
- Circuit breaker, bulkhead và cache tăng khả năng phục hồi nhưng không thay thế xác minh token và authorization.
- Local logout cần hoàn tất dù remote revocation gặp lỗi; trạng thái remote phải được báo đúng.
- Đo lường latency, timeout, 429, retry amplification, cache và breaker để cải thiện resilience mà không làm suy yếu bảo mật.

