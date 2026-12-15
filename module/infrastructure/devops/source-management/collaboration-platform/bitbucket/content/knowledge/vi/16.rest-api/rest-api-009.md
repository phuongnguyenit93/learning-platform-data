# Xử lý lỗi quyền, giới hạn tần suất và retry có độ trễ

Một tích hợp Bitbucket có thể chạy tốt trong lúc thử nghiệm nhưng thất bại khi số repository, pull request (PR) hoặc pipeline tăng lên. Những lỗi thường gặp nhất không chỉ là lỗi URL: **401/403** cho biết xác thực hoặc quyền chưa đúng; **429** báo đã chạm giới hạn tần suất; **5xx** có thể phản ánh sự cố tạm thời ở dịch vụ hoặc hạ tầng; còn **409** thường yêu cầu đọc lại trạng thái trước khi tiếp tục. Nếu ứng dụng cứ gửi lại request ngay lập tức, nó có thể làm tình trạng xấu hơn, khóa tài khoản hoặc tạo tài nguyên trùng lặp.

Bài học thuộc chương **REST API** của mô-đun **`COLLABORATION_BITBUCKET`**. Trong quá trình tổ chức cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật, một client API tốt phải **phân loại lỗi trước khi retry**, tôn trọng quota của Bitbucket Cloud hoặc chính sách rate limiting của Data Center, và ghi log đủ để điều tra mà không lộ credential.

> **Phạm vi:** Bài đề cập Bitbucket Cloud REST API 2.0 và Bitbucket Data Center REST API. Cloud áp dụng quota theo resource và danh tính xác thực trong cửa sổ thời gian trượt; giới hạn có thể thay đổi. Data Center có thể bật cơ chế rate limiting token bucket do quản trị viên cấu hình. Không có một con số, header hoặc thời gian chờ duy nhất đúng cho mọi endpoint, gói dịch vụ và phiên bản.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi xác thực, lỗi quyền, lỗi request, xung đột trạng thái, rate limit và lỗi máy chủ.
2. Xử lý **401 Unauthorized** và **403 Forbidden** bằng cách kiểm tra credential, scope, quyền repository/project/workspace và chính sách.
3. Nhận diện **429 Too Many Requests**, hiểu cách Bitbucket Cloud tính request và cách Data Center bảo vệ instance.
4. Thiết kế retry có **exponential backoff, jitter, giới hạn số lần thử và thời gian tổng**.
5. Quyết định thao tác nào an toàn để retry, thao tác nào cần đọc lại trạng thái trước khi gửi lại.
6. Giảm request không cần thiết bằng pagination, webhook, cache và điều phối concurrency.
7. Theo dõi response header, log rate-limit và các chỉ số vận hành.
8. Bảo vệ token, pipeline, runner và webhook khi xử lý lỗi API.

## 2. Phân loại lỗi trước khi hành động

HTTP status chỉ là tín hiệu đầu tiên. Luôn đọc **response body, header, endpoint đang gọi, loại credential và quyền của caller** trước khi kết luận.

| Mã/trạng thái | Ý nghĩa thường gặp | Hướng xử lý ban đầu |
| --- | --- | --- |
| **200/201/202/204** | Request thành công; 202 có thể chỉ là đã tiếp nhận xử lý bất đồng bộ. | Xác minh nội dung/trạng thái tài nguyên; không parse body nếu 204. |
| **400 Bad Request** | Thiếu tham số, JSON sai, giá trị không hợp lệ hoặc sai ngữ cảnh. | Sửa request/payload; không gửi lại nguyên xi. |
| **401 Unauthorized** | Credential thiếu, sai, hết hạn hoặc không được chấp nhận. Một số endpoint Data Center có thể dùng 401 cho cả caller đã xác thực nhưng thiếu quyền. | Kiểm tra scheme, token, expiry, endpoint và quyền yêu cầu. |
| **403 Forbidden** | Caller bị từ chối do scope, permission, chính sách hoặc điều kiện sản phẩm. | Xem scope/quyền/plan/branch policy; retry không đổi quyền thường vô ích. |
| **404 Not Found** | Sai endpoint, tài nguyên không tồn tại hoặc không hiển thị với caller. | Kiểm tra host, context path, workspace/project/repository/ID và quyền đọc. |
| **405 Method Not Allowed** | HTTP method không phù hợp endpoint. | Đối chiếu API reference và đổi method. |
| **409 Conflict** | Thao tác xung đột với trạng thái hiện tại. | GET lại tài nguyên, giải quyết trạng thái rồi mới thử thao tác phù hợp. |
| **415 Unsupported Media Type** | Content-Type không được endpoint hỗ trợ. | Dùng định dạng đúng, thường là `application/json` nếu API yêu cầu. |
| **429 Too Many Requests** | Vượt rate limit/quota hoặc bị bộ giới hạn request của instance chặn. | Dừng burst, chờ theo hướng dẫn, giảm tải và retry có kiểm soát. |
| **500/502/503/504** | Lỗi máy chủ, gateway, dịch vụ upstream hoặc quá tải tạm thời. | Retry giới hạn với backoff nếu thao tác an toàn; theo dõi sự cố. |
| **Timeout/DNS/TLS** | Request không nhận được phản hồi đúng hạn hoặc không thiết lập được kết nối. | Xác định request có thể đã tới server hay chưa; không gửi lại lệnh ghi mù quáng. |

### 2.1. Không đồng nhất 401 với 403 ở mọi phiên bản

Với Bitbucket Cloud, **401** thường chỉ credential không hợp lệ/thiếu/hết hạn; **403** thường cho biết caller không có scope/quyền phù hợp hoặc endpoint từ chối phương thức xác thực đó.

Tài liệu REST Data Center mô tả **401** có thể xuất hiện khi chưa xác thực, xác thực thất bại, hoặc người dùng đã xác thực nhưng không có permission cần thiết. **403** cũng được dùng cho hành động bị cấm, ví dụ vi phạm giới hạn license hoặc làm giảm mức quyền của người dùng. Vì vậy, khi vận hành Data Center, cần đọc thông báo trong mảng lỗi và phần Responses của endpoint cụ thể thay vì áp dụng một bảng HTTP tổng quát cho mọi tài nguyên.

Nguồn: [Bitbucket Data Center REST API — Errors & Validation](https://developer.atlassian.com/server/bitbucket/rest/v1004/).

### 2.2. Đọc response body và header an toàn

Một số lỗi Data Center có body dạng:

~~~json
{
  "errors": [
    {
      "context": "name",
      "message": "The name should be between 1 and 255 characters.",
      "exceptionName": null
    }
  ]
}
~~~

Cloud thường có error envelope riêng, ví dụ thông tin loại lỗi và thông báo. Schema cụ thể phụ thuộc endpoint. Hãy log:
- HTTP status và method.
- Endpoint path đã bỏ token, query nhạy cảm và dữ liệu riêng tư.
- Request ID/correlation ID nếu response cung cấp.
- Thời điểm, số lần retry và thời lượng.
- Mã lỗi, context hoặc thông báo đã khử dữ liệu nhạy cảm.

Không ghi Authorization, cookie, API token, webhook secret hoặc toàn bộ payload chứa source/private data vào log.

## 3. Xác thực và quyền: xử lý 401/403

### 3.1. Kiểm tra theo thứ tự

Khi nhận 401/403, lần lượt xác minh:

1. **Đúng sản phẩm và host:** Cloud dùng `https://api.bitbucket.org/2.0/...`; Data Center dùng hostname/context path của instance và endpoint REST tương ứng.
2. **Đúng loại credential:** OAuth Bearer, API token Basic, resource access token, HTTP access token Data Center hoặc cơ chế khác được endpoint hỗ trợ.
3. **Đúng header/scheme:** không gửi API token như OAuth Bearer nếu tài liệu yêu cầu Basic; không gửi token DC tới Cloud.
4. **Token còn hiệu lực:** kiểm tra expiry, revoke, rotation và OAuth refresh.
5. **Scope:** credential có scope cần thiết cho endpoint không?
6. **Quyền tài nguyên:** caller có quyền trên workspace/project/repository/PR đang truy cập không?
7. **Chính sách bổ sung:** branch restrictions, merge checks, license, IP allowlist, SSO hoặc proxy có từ chối không?
8. **Endpoint cụ thể:** tài liệu operation có yêu cầu quyền bổ sung hoặc không hỗ trợ một loại credential không?

### 3.2. Bitbucket Cloud: API token, OAuth và access token

Một số trường hợp thường gặp:

| Credential | Cách gửi phổ biến | Lỗi dễ gặp |
| --- | --- | --- |
| **Atlassian API token** | HTTP Basic: username là email Atlassian, password là API token. | Dùng Bitbucket username, token name hoặc account password thay cho email/token. |
| **OAuth 2.0 access token** | `Authorization: Bearer <access_token>` tới `https://api.bitbucket.org`. | Token hết hạn, refresh không đúng, scope thiếu hoặc gửi tới host không đúng. |
| **Workspace/project/repository access token** | Bearer theo tài liệu token/endpoint, scope và quyền gắn với tài nguyên. | Dùng token sai repository/workspace hoặc scope không đủ. |
| **App password** | Đã ngừng là lựa chọn cho tích hợp mới; từ 09/06/2026 không còn dùng cho Basic REST API theo thông báo Atlassian. | Client cũ vẫn dùng username/app password và nhận 401. |

OAuth access token có thời hạn; với luồng OAuth có refresh token, khi refresh thành công, server cấp **refresh token mới** và token cũ cần được thay thế theo quy trình. Không refresh lặp vô hạn với cùng refresh token đã sử dụng. Nếu dùng API token cá nhân, token hết hạn hoặc bị thu hồi thì cần tạo credential mới theo chính sách; API token không phải OAuth refresh token.

Nguồn: [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/), [Atlassian Support — 401 with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/).

### 3.3. Bitbucket Data Center

Data Center hỗ trợ phương thức xác thực theo phiên bản/cấu hình instance; tài liệu nêu HTTP Basic (khi dùng SSL), OAuth, HTTP cookies và HTTP access tokens. Khi lỗi:
- Kiểm tra token thuộc **đúng instance** và đúng user/project/repository.
- Kiểm tra token còn hiệu lực, không bị revoke.
- Kiểm tra username/scheme theo loại token. Với một số HTTP access token cấp project/repository, hướng dẫn Data Center dùng username `x-token-auth` khi Basic Auth; không suy ra quy tắc này áp dụng cho mọi loại token.
- Xác minh đường dẫn có context path đúng.
- Xem permission của user/token đối với endpoint.
- Kiểm tra log và response lỗi; tránh thử đi thử lại credential sai vì có thể kích hoạt account lockout/captcha theo chính sách bảo vệ instance.

Tài liệu: [Bitbucket Data Center — Authentication](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

### 3.4. Khi nào không nên retry?

- **401:** không gửi lại cùng credential sai. Nếu OAuth token có thể refresh, refresh một lần theo luồng hợp lệ rồi thử lại một lần. Nếu vẫn lỗi, dừng và sửa credential.
- **403:** không retry liên tục; xác minh scope, permission, license, branch policy và loại auth.
- **400/405/415:** sửa request/method/content type trước.
- **404:** xác minh host/path/ID và quyền; request không tồn tại sẽ không tự thành công sau một lần sleep.
- **409:** đọc trạng thái hiện tại và giải quyết conflict; retry request cũ thường vẫn conflict.

## 4. Rate limit là gì?

Rate limiting giới hạn số request trong một khoảng thời gian hoặc giới hạn burst để bảo vệ dịch vụ. Khi vượt giới hạn, Bitbucket có thể trả **429 Too Many Requests**. Điều này không nhất thiết cho biết hệ thống bị hỏng; có thể client gửi quá nhiều request, nhiều worker cùng poll hoặc một token dùng chung cho nhiều tích hợp.

Hai nền tảng có mô hình khác nhau:

| Tiêu chí | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Cơ chế | Quota theo resource và danh tính gọi API trong cửa sổ thời gian trượt. | Có thể bật rate limiter phía instance, thường dùng token bucket. |
| Ai cấu hình? | Atlassian quản lý quota dịch vụ; một số workspace đủ điều kiện có scaled rate limits. | System Admin/Admin cấu hình token bucket và exemptions. |
| Đo request | Anonymous theo IP; authenticated theo user ID, access token hoặc OAuth consumer tùy phương thức. | Với rate limiting HTTP được bật, bucket áp dụng theo user trên instance/node. |
| Dấu hiệu | HTTP 429; một số response có header quota. | HTTP 429; access log có sự kiện rate-limited, giao diện và JMX có thống kê. |
| Cách khắc phục | Giảm polling/concurrency, phân trang, webhook, dùng token phù hợp, chờ quota hồi phục. | Điều tiết burst, tuần tự hóa, quan sát log/JMX và cấu hình instance hợp lý. |

## 5. Bitbucket Cloud: hiểu quota và header

### 5.1. Cửa sổ thời gian trượt

Cloud đo request trong **rolling one-hour window**, không phải reset cố định vào đầu giờ. Cách đo phụ thuộc loại request:

- **Không xác thực:** tính theo địa chỉ IP.
- **Atlassian API token cá nhân:** tính theo user ID.
- **Workspace/project/repository access token:** tính theo từng access token.
- **OAuth:** tính theo OAuth consumer.

Tài liệu Atlassian hiện nêu anonymous request bị giới hạn **60 request/giờ**. Một số nhóm endpoint API có quota cơ sở **1.000 request/giờ**; workspace đủ điều kiện có thể nhận scaled rate limits, với mức tăng theo số paid seats và giới hạn tối đa theo chính sách hiện hành. **Không coi 1.000 là mức cố định cho mọi endpoint**: quota và giới hạn phân trang có thể thay đổi theo resource và chính sách dịch vụ.

Điều kiện scaled rate limits được Atlassian mô tả gồm Standard/Premium, ít nhất 100 paid users và dùng workspace/project/repository access token hoặc Forge programmatic access theo cách được hỗ trợ. Mức tăng được tính thêm theo số paid seats, có trần tối đa. Hãy kiểm tra trang quota mới nhất của workspace thay vì hard-code con số vào ứng dụng.

### 5.2. Header theo dõi quota

Một số endpoint trả thêm các header:

| Header | Ý nghĩa |
| --- | --- |
| `X-RateLimit-Limit` | Tổng số request được phép trong giờ cho resource áp dụng; **không phải** số request còn lại. |
| `X-RateLimit-Resource` | Nhóm resource đang áp dụng scaled rate limit, ví dụ `api`. |
| `X-RateLimit-NearLimit` | `true` khi lượng quota còn lại xuống dưới 20%, nếu endpoint có trả header này. |

Không phải mọi endpoint hoặc loại credential đều trả đủ header. Nếu không có header, không suy đoán quota còn lại bằng cách lấy limit trừ số request mà client đã gửi; server có thể tính theo nhóm resource hoặc danh tính khác.

Nguồn: [Atlassian — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/).

### 5.3. Khi nhận 429

1. Dừng vòng lặp gọi API ngay; không retry tức thì.
2. Đọc body và header response; nếu có `Retry-After`, tuân thủ thời gian server yêu cầu.
3. Nếu không có `Retry-After`, dùng backoff có jitter và giới hạn retry.
4. Giảm số request đồng thời, giảm polling, tăng page length trong giới hạn endpoint.
5. Dùng webhook thay cho polling khi cần nhận sự kiện branch/PR/build.
6. Cache dữ liệu ít thay đổi và chỉ gọi lại khi có event hoặc tới thời điểm cần refresh.
7. Theo dõi `X-RateLimit-NearLimit` và `X-RateLimit-Limit` khi endpoint cung cấp.
8. Nếu lỗi kéo dài, xác định token/user/OAuth consumer đang tiêu thụ quota và kiểm tra các tích hợp khác dùng chung.

Atlassian khuyến nghị giảm polling, dùng pagination, gọi tuần tự thay vì tạo nhiều request đồng thời và thêm khoảng nghỉ vài giây khi gọi thường xuyên. Với các request **mutative** như POST/PUT/DELETE, tài liệu troubleshooting khuyến nghị tối thiểu một giây giữa các thao tác liên tiếp để cải thiện độ ổn định. Đây là hướng vận hành, không phải cam kết quota cố định.

Nguồn: [Atlassian — Bitbucket Cloud Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/).

## 6. Bitbucket Data Center: token bucket và cấu hình quản trị

Data Center có thể bật rate limiting cho HTTP request dùng Basic hoặc Bearer authentication, bao gồm REST API và Git over HTTP. **Git over SSH có cơ chế giới hạn riêng**, không dùng chung bộ đếm HTTP trong tài liệu này.

### 6.1. Token bucket hoạt động ra sao?

Mỗi user có một bucket:
- Bucket chứa tối đa một số token, gọi là **capacity**.
- Mỗi HTTP request tiêu thụ một token.
- Token được bổ sung theo **refill rate**.
- Khi bucket rỗng, request tiếp theo có thể nhận 429 cho tới khi bucket hồi lại.

Tài liệu Bitbucket Data Center 10.3 nêu giá trị mặc định ban đầu khi bật tính năng là **capacity 60** và **refill 5 token/giây**. Đây là ví dụ mặc định của tài liệu phiên bản đó, không phải cấu hình bắt buộc cho mọi bản DC hoặc mọi instance.

### 6.2. Quan sát rate limit

Quản trị viên có thể:
- Xem bảng **Users rate limited in the past 24 hours** trên trang Rate limiting settings.
- Kiểm tra **Bitbucket access log**; mỗi lần user bị giới hạn có event `rate-limited`.
- Dùng JMX metrics để theo dõi số request bị giới hạn và số user trong map.
- Xem token bucket size, refill rate và exemptions đã cấu hình.
- So sánh thời điểm 429 với các đợt chạy automation, import, polling hoặc webhook processing.

Trong cluster, tài liệu 10.3 mô tả bucket của user tồn tại **riêng trên từng node**. Vì vậy, khi request đi qua load balancer, số liệu có thể phân bố theo node; cần đối chiếu log/metrics của cả cluster trước khi kết luận.

### 6.3. Quản trị exemptions thận trọng

Data Center cho phép exemption để đặt bucket riêng hoặc miễn giới hạn cho user. Đây là quyền quản trị nhạy cảm:
- Không whitelist vô hạn một bot chỉ vì nó đang gửi request quá nhiều.
- Trước hết tối ưu client, pagination, queue và concurrency.
- Nếu cần mức riêng, ghi rõ owner, lý do, capacity/refill rate, thời hạn rà soát.
- Kiểm tra tác động trên các node trong cluster.
- Thu hồi exemption khi workload hoặc sự cố kết thúc.

Tắt rate limiting toàn instance hoặc whitelist vô hạn không phải giải pháp mặc định; nó có thể làm giảm khả năng tự bảo vệ của Bitbucket khi automation tạo burst.

Nguồn: [Atlassian — Improving instance stability with rate limiting (Data Center 10.3)](https://confluence.atlassian.com/bitbucketserver103/improving-instance-stability-with-rate-limiting-1822722388.html).

## 7. Retry có độ trễ: exponential backoff và jitter

### 7.1. Exponential backoff

Thay vì thử lại sau mỗi 100 ms, thời gian chờ tăng theo số lần thất bại:

| Lần retry | Ví dụ thời gian chờ cơ sở |
| --- | --- |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |

Đây là ví dụ, không phải thông số bắt buộc. Công thức cơ bản:

`delay = min(maxDelay, baseDelay × 2^attempt)`

### 7.2. Jitter tránh nhiều client thức dậy cùng lúc

Nếu hàng trăm runner cùng nhận 429 rồi chờ đúng 8 giây, chúng có thể gửi lại đồng loạt và tạo burst mới. **Jitter** thêm độ ngẫu nhiên vào thời gian chờ:

`wait = random(0, min(maxDelay, baseDelay × 2^attempt))`

Khi response có `Retry-After`, ưu tiên chờ ít nhất khoảng thời gian server chỉ định; jitter có thể được cộng thêm sau thời điểm đó để tránh đồng bộ các client. Chỉ dùng header này khi nó thực sự xuất hiện và có định dạng hợp lệ; tài liệu rate limit tổng quát không cam kết mọi endpoint luôn trả `Retry-After`.

### 7.3. Đặt giới hạn retry

Một chính sách cần có:
- **Max attempts:** số lần thử lại tối đa.
- **Max elapsed time:** tổng thời gian tối đa cho một request/workflow.
- **Max delay:** trần thời gian chờ.
- **Retryable status:** chỉ những lỗi có thể tạm thời.
- **Safe operation:** thao tác có thể gửi lại mà không tạo tác động trùng.
- **Cancellation:** dừng retry khi job bị hủy hoặc deadline hết.
- **Observability:** log số lần thử, thời gian chờ, status và request ID.

Không retry vô hạn. Một API có thể trả 429 trong thời gian dài hoặc 403 do thiếu quyền; retry mãi chỉ tăng tải và che giấu lỗi cấu hình.

## 8. Quyết định thao tác nào an toàn để retry

Không phải mọi HTTP request đều có thể gửi lại một cách vô điều kiện.

| Thao tác | Retry khi nào? | Cần thận trọng |
| --- | --- | --- |
| **GET** đọc repo/PR/branch | Có thể retry với 429/5xx/timeout theo backoff. | Kết quả có thể thay đổi giữa hai lần đọc; kiểm tra pagination/cursor. |
| **HEAD** | Thường an toàn để thử lại. | Xác nhận endpoint hỗ trợ HEAD. |
| **PUT** cập nhật cùng một giá trị/tài nguyên | Chỉ retry nếu endpoint có semantics idempotent và payload/đích không đổi. | Một số API có side effect; đọc tài liệu endpoint. |
| **DELETE** | Có thể cần đọc lại để xác nhận tài nguyên đã bị xóa. | Retry có thể trả 404 sau khi lần đầu đã thành công. |
| **POST** tạo PR/comment/webhook | Không retry mù khi timeout không rõ server đã tạo hay chưa. | Có thể tạo tài nguyên trùng; GET/list kiểm tra trước. |
| **Merge PR** hoặc hành động workflow | Không retry tự động chỉ vì client timeout. | PR có thể đã merge; đọc trạng thái PR/commit trước khi thao tác lại. |

### 8.1. Xử lý timeout sau request ghi

Ví dụ client gửi POST tạo PR, server có thể đã tạo PR nhưng response bị mất do mạng. Nếu gửi lại POST ngay, có nguy cơ tạo PR thứ hai hoặc nhận lỗi conflict.

Quy trình an toàn:
1. Ghi nhận endpoint, source/destination branch và nội dung request không nhạy cảm.
2. Khi timeout, **không lập tức gửi lại** thao tác tạo.
3. GET/list PR theo repository và kiểm tra PR trùng theo source branch, destination branch và nội dung nhận diện.
4. Nếu PR đã tồn tại, lấy ID/URL của tài nguyên đó.
5. Chỉ gửi lại khi đã xác định request trước chưa tạo tài nguyên và endpoint cho phép.
6. Ghi kết quả đối soát vào log.

Nếu API hỗ trợ idempotency key ở endpoint cụ thể, dùng theo tài liệu. Không tự thêm header `Idempotency-Key` và giả định Bitbucket sẽ hiểu nếu operation không hỗ trợ.

## 9. Mẫu thuật toán retry

Pseudocode sau thể hiện thứ tự quyết định. Các hàm `send`, `refreshCredential`, `retryAfter` và `sleep` là phần triển khai của ứng dụng, không phải API Bitbucket:

~~~text
attempt = 0
credentialRefreshed = false

while attempt <= MAX_RETRIES:
    response = send(request)

    if response is successful:
        return response

    if response.status == 401:
        if credential can refresh and not credentialRefreshed:
            refreshCredential()
            credentialRefreshed = true
            continue
        stop and report authentication failure

    if response.status == 403:
        stop and report scope/permission/policy failure

    if response.status in [400, 404, 405, 409, 415]:
        stop or reconcile state according to endpoint

    if response.status == 429 or response.status in [500, 502, 503, 504]:
        if operation is not safe to retry:
            reconcile server state before another write
            stop if outcome is ambiguous

        delay = retryAfter(response) if present
        otherwise delay = exponentialBackoffWithJitter(attempt)

        if max elapsed time would be exceeded:
            stop and report retry budget exhausted

        wait(delay)
        attempt += 1
        continue

    stop and report unexpected response
~~~

Một client thực tế nên phân biệt:
- OAuth refresh token có thể được sử dụng để cấp access token mới theo đúng flow.
- API token cá nhân hết hạn/đã thu hồi cần được thay theo quy trình quản lý token; không thể refresh như OAuth.
- Data Center HTTP access token cần kiểm tra trạng thái và cách cấp lại theo phiên bản.
- Nếu refresh thất bại, dừng; không gửi request với credential cũ trong vòng lặp.

## 10. Ví dụ xử lý 429 bằng curl để quan sát

Có thể dùng `curl` để ghi header và body riêng khi chẩn đoán trên môi trường được phép:

~~~bash
API_URL="https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api"
HEADER_FILE="response-headers.txt"
BODY_FILE="response-body.json"

curl --silent --show-error \
  --dump-header "$HEADER_FILE" \
  --output "$BODY_FILE" \
  --write-out "HTTP %{http_code}\n" \
  --request GET \
  --url "$API_URL" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

Sau request:
1. Đọc status code.
2. Tìm `X-RateLimit-Limit`, `X-RateLimit-Resource`, `X-RateLimit-NearLimit` nếu endpoint trả.
3. Tìm `Retry-After` nếu có.
4. Đọc thông báo lỗi trong body.
5. Không in token hoặc Authorization header ra terminal log.
6. Nếu 429, giảm tải trước khi thử lại.

Đây chỉ là **request đơn để quan sát**; `curl` ở ví dụ không tự xây một chính sách retry toàn diện. Trong production, nên triển khai retry ở lớp HTTP client để có bounded attempts, jitter, deadline, safe-method checks và log có cấu trúc.

## 11. Giảm request thay vì chỉ tăng retry

Retry xử lý request tạm thời thất bại; tối ưu thiết kế giảm số request ngay từ đầu sẽ bền vững hơn.

### 11.1. Dùng pagination đúng cách

Khi liệt kê repositories, PR hoặc commits:
- Tăng page length trong mức endpoint cho phép.
- Cloud: theo liên kết `next` do server trả về.
- Data Center: dùng `nextPageStart` và `isLastPage`.
- Không gọi lại trang đầu cho mỗi bước xử lý.
- Lưu cursor/điểm tiếp tục khi job cần chạy dài hoặc có thể bị gián đoạn.

### 11.2. Dùng webhook thay cho polling

Nếu tích hợp chỉ cần biết khi PR mở/merge hoặc branch thay đổi:
- Đăng ký webhook đúng event.
- Xác minh chữ ký/secret và nguồn request.
- Xử lý event theo cách idempotent.
- Đưa event vào queue để tránh webhook burst làm downstream quá tải.
- Dùng API GET để lấy chi tiết khi cần, không poll liên tục tất cả repository.

Webhook giảm nhu cầu hỏi API theo chu kỳ, nhưng receiver vẫn phải có kiểm soát retry, duplicate delivery và event ordering.

### 11.3. Cache và đồng bộ gia tăng

- Cache metadata ít thay đổi như repository description hoặc cấu hình.
- Chỉ tải các PR/commit mới hoặc cập nhật kể từ checkpoint hợp lệ.
- Đặt TTL cho dữ liệu hiển thị không cần real-time.
- Dùng ETag/conditional request nếu endpoint hỗ trợ.
- Không tải lại raw file, archive hoặc toàn bộ danh sách khi chỉ cần một resource.
- Tách queue theo workspace/repository để một project quá tải không ảnh hưởng tất cả.

### 11.4. Điều phối concurrency

- Giới hạn số request đồng thời theo credential/resource.
- Dùng queue có rate limiter thay vì nhiều worker tự gọi.
- Với thao tác ghi, áp dụng khoảng nghỉ và kiểm soát thứ tự.
- Dùng webhook để đánh thức worker khi có event.
- Tránh một token cá nhân dùng chung cho hàng chục tích hợp không liên quan; mỗi ứng dụng cần credential có owner và phạm vi riêng.
- Không tạo nhiều danh tính/token chỉ nhằm né quota; dùng loại access token được thiết kế cho ứng dụng, scope tối thiểu và quota hợp lệ.

## 12. Vận hành rate limit trên Data Center

### 12.1. Điều tra 429

Khi Data Center trả 429:
1. Ghi lại user/token đã thực hiện request và thời điểm.
2. Xem bảng rate-limited users trong trang Rate limiting.
3. Kiểm tra access log với nhãn `rate-limited`.
4. Đối chiếu JMX metrics nếu cần phân tích tổng thể.
5. Kiểm tra có nhiều job đồng thời hoặc vòng lặp gọi API liên tục không.
6. Xem bucket capacity/refill rate và exemption của user.
7. Điều tiết client trước khi cân nhắc thay đổi cấu hình instance.

### 12.2. Quản trị viên cần cân nhắc

Rate limiter là một guardrail cho sức khỏe instance. Khi điều chỉnh:
- Đánh giá tải CPU, DB, số node và lượng request hợp lệ.
- Thay đổi capacity/refill rate theo đo lường, không dựa vào một bot duy nhất.
- Không whitelist unlimited cho tài khoản service trừ khi có đánh giá và phê duyệt rõ.
- Kiểm tra tác động trên cluster và từng node.
- Ghi lý do, người duyệt, thời hạn và phương án hoàn nguyên.

**Lưu ý:** Data Center có thể có rate limit riêng cho Git SSH; không suy ra tăng HTTP bucket sẽ thay đổi giới hạn SSH. Tham khảo tài liệu phiên bản đang triển khai.

## 13. Tích hợp Bitbucket Pipelines, runner và webhook

Các tích hợp CI/CD dễ tạo burst:
- Mỗi PR kích hoạt nhiều job, mỗi job gọi API liệt kê repo/PR.
- Runner retry cùng lúc sau khi mạng khôi phục.
- Webhook receiver polling để xác minh sự kiện thay vì đọc event payload.
- Pipeline lặp gọi API trong mỗi vòng test.
- Nhiều repository dùng cùng một OAuth consumer hoặc token.

Biện pháp:
1. Lấy metadata sẵn có từ biến pipeline như commit/repository thay vì GET lại khi không cần.
2. Chỉ gọi endpoint cần cho job, không liệt kê toàn workspace cho mỗi build.
3. Dùng webhook/event để đồng bộ thay đổi.
4. Chia queue theo resource/credential và giới hạn concurrency.
5. Retry theo backoff + jitter; không retry mù POST tạo PR/merge.
6. Bảo vệ token trong secured variables/secret manager; không echo biến.
7. Runner tự quản cần có timeout, giới hạn số worker và kiểm soát network.
8. Khi nhận 429, để job có thể dừng hoặc defer có kiểm soát; không chạy vòng lặp vô hạn làm cạn tài nguyên runner.

Webhook và Pipelines là hai phần của cùng hệ thống sự kiện, nhưng một webhook receiver lỗi cũng có thể gây request burst nếu liên tục gọi API để tìm trạng thái. Thiết kế queue, idempotency và backoff cho cả hai đầu.

## 14. Bài tập thực hành: xử lý 401, 403, 429 và retry

### 14.1. Bối cảnh

Nhóm Payments có workspace `acme-engineering`, repository `payments-api` và một bot đọc PR để cập nhật dashboard. Ban đầu bot dùng credential cá nhân; khi nhiều PR mở cùng lúc, job nhận 401/403/429 và đôi khi tạo comment trùng do retry.

### 14.2. Nhiệm vụ

1. Ghi lại provider, base URL, endpoint, HTTP method và loại credential của bot.
2. Với 401, kiểm tra email/API token hoặc OAuth Bearer, expiry và scope; không log credential.
3. Với 403, kiểm tra repository access, scope, policy và loại endpoint; không retry liên tục.
4. Mô phỏng 429 bằng mock/stub hoặc môi trường test; ghi header và body mà client cần đọc.
5. Thiết kế bounded exponential backoff + jitter và `Retry-After` support nếu có.
6. Tạo GET list PR có pagination và chỉ đi theo cursor/next token đúng API.
7. Thay polling liên tục bằng webhook cho event PR opened/merged.
8. Đưa các request cần xử lý vào queue và giới hạn concurrency.
9. Mô phỏng timeout sau POST tạo comment; đọc lại trạng thái trước khi gửi lại để tránh duplicate.
10. Trên Data Center test instance có rate limiting, kiểm tra log `rate-limited`, token bucket và tác động của burst.
11. Kiểm tra runner không in token và job từ fork không nhận secret không cần thiết.
12. Ghi lại dashboard: 401/403/429/5xx theo endpoint, credential alias, số retry và thời gian chờ.

### 14.3. Ma trận kiểm thử

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Cloud API token sai email hoặc token hết hạn | 401; dừng với credential đó và báo lỗi xác thực. |
| T2 | Token hợp lệ nhưng thiếu scope | 403 hoặc lỗi endpoint tương ứng; hướng dẫn sửa scope/quyền. |
| T3 | OAuth access token hết hạn | Refresh theo flow một lần; thay access/refresh token đã xoay. |
| T4 | Cloud API trả 429 | Dừng burst, tôn trọng Retry-After nếu có, backoff và retry có giới hạn. |
| T5 | Data Center bucket rỗng | 429; log/metrics thể hiện rate-limited. |
| T6 | GET trả 503 tạm thời | Retry có jitter trong ngân sách thời gian. |
| T7 | POST tạo PR timeout | GET đối soát trước khi gửi POST lại. |
| T8 | 409 khi merge PR | Đọc trạng thái PR/branch rồi giải quyết conflict. |
| T9 | 400 do payload thiếu field | Sửa payload; không retry cùng body. |
| T10 | Webhook gửi event lặp | Receiver xử lý idempotent, không tạo hành động trùng. |
| T11 | 100 runner gọi đồng thời | Queue/concurrency limiter giảm burst. |
| T12 | Token bị lộ trong log | Thu hồi/rotate, xử lý log và rà soát phạm vi ảnh hưởng. |

## 15. Chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| 401 sau khi chuyển sang API token | Dùng Bitbucket username thay vì email Atlassian cho Basic Auth API token, hoặc dùng sai token. | Kiểm tra username/email, token và scope. |
| 401 chỉ xuất hiện sau một giờ | OAuth access token hết hạn. | Refresh đúng flow, lưu refresh token mới, không reuse token cũ. |
| 403 dù GET repository thành công | Credential chỉ có read nhưng endpoint cần write/admin, hoặc policy khác. | Kiểm tra scope và permission của đúng operation. |
| 429 theo đợt pipeline | Nhiều job dùng chung user/OAuth consumer/token hoặc polling dày. | Queue, giảm concurrency, webhook, token ứng dụng đúng phạm vi. |
| 429 ngay cả khi tổng request ít | Quota tính theo resource/token/user hoặc có tích hợp khác cùng danh tính. | Kiểm tra resource header, loại credential và nguồn gọi khác. |
| 429 kéo dài sau retry | Client retry quá sớm, retry không giới hạn hoặc quota rolling chưa hồi. | Dừng retry, chờ dài hơn, điều tra mức sử dụng. |
| DC 429 nhưng Cloud không bị | Instance DC bật token bucket riêng; policy và capacity khác Cloud. | Xem trang rate limiting, access log và JMX. |
| 500/502/503 lặp lại | Instance/gateway/database hoặc dịch vụ upstream quá tải. | Giảm tải, retry giới hạn, kiểm tra health/log và liên hệ admin khi kéo dài. |
| POST tạo PR/comment bị lặp | Retry mù sau timeout hoặc response bị mất. | Đối soát tài nguyên trước khi gửi lại; thiết kế idempotent ở client. |
| Pipeline timeout dù API có 200 | Runner/job xử lý response hoặc tải artifact quá lâu. | Phân tách thời gian HTTP và xử lý hậu kỳ; kiểm tra timeout của step. |
| API lỗi sau rotate token | Một worker vẫn dùng secret cũ hoặc secret store chưa cập nhật. | Đồng bộ rotation, restart job/cache và thu hồi credential cũ sau khi xác minh. |
| 404 khi gọi endpoint đúng tên | Sai context path/host hoặc caller không nhìn thấy tài nguyên. | Kiểm tra provider, URL, slug/ID và quyền. |

## 16. Checklist trước khi đưa client REST API vào production

**Xác thực và quyền**
- [ ] Mỗi tích hợp có credential riêng và owner.
- [ ] Dùng đúng auth scheme của Cloud hoặc Data Center.
- [ ] Scope/permission chỉ đủ cho endpoint cần dùng.
- [ ] Có expiry, rotation, revoke và refresh workflow.
- [ ] Không ghi token/cookie/secret vào source, URL hoặc log.

**Rate limiting**
- [ ] Client đọc 429 và header quota khi có.
- [ ] Có backoff, jitter, max attempts và max elapsed time.
- [ ] Có queue/concurrency limit và khoảng nghỉ giữa các request ghi.
- [ ] Dùng pagination, cache và webhook thay polling.
- [ ] Cloud quota được hiểu theo resource/danh tính; DC rate limiter được kiểm tra trên instance.
- [ ] Không tạo nhiều identity/token để né quota hoặc whitelist vô hạn không có phê duyệt.

**Retry và tính nhất quán**
- [ ] Chỉ retry các lỗi tạm thời và thao tác an toàn.
- [ ] 401 refresh tối đa theo flow; 403/400/404 không retry mù.
- [ ] POST/merge/operation ghi có bước đối soát sau timeout.
- [ ] 409 được xử lý bằng đọc lại trạng thái và giải quyết conflict.
- [ ] Có log retry count, wait time, endpoint, status và request ID.

**CI/CD và vận hành**
- [ ] Pipelines/runner không tạo burst không kiểm soát.
- [ ] Webhook receiver xác thực event và xử lý duplicate.
- [ ] Secret không được truyền vào job PR không tin cậy.
- [ ] Có dashboard 401/403/429/5xx và cảnh báo rate-limit.
- [ ] Có hướng dẫn vận hành khi quota bị cạn hoặc instance DC rate-limit user.

## 17. Tài liệu tham khảo Atlassian

1. [Bitbucket Cloud — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/): cách tính request, quota theo resource, rolling window và scaled rate limits.
2. [Bitbucket Cloud — Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/): cách xử lý 429, giảm polling, pagination, webhook, concurrency và header quota.
3. [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/): OAuth 2.0, API token, access token và cách xác thực.
4. [Atlassian Support — 401 with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/): email/API token và lỗi xác thực Cloud.
5. [Bitbucket Data Center — Improving instance stability with rate limiting (10.3)](https://confluence.atlassian.com/bitbucketserver103/improving-instance-stability-with-rate-limiting-1822722388.html): token bucket, 429, access log, JMX và exemptions.
6. [Bitbucket Data Center REST API — Intro and Errors & Validation](https://developer.atlassian.com/server/bitbucket/rest/v1004/intro/): ý nghĩa 400/401/403/404/405/409/415/500 và response lỗi.
7. [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): quản lý token và xác thực HTTP.

## 18. Ghi nhớ

**401/403 là vấn đề xác thực hoặc quyền; 429 là vấn đề giới hạn request; 5xx thường cần xử lý như lỗi tạm thời; còn 409 cần đọc lại trạng thái.** Không dùng một chính sách retry chung cho mọi mã. Với Bitbucket Cloud, quota phụ thuộc resource và loại credential trong rolling window; theo dõi header khi có, dùng pagination/webhook và giảm polling/concurrency. Với Data Center, quản trị viên có thể bật token bucket, quan sát 429 qua access log/JMX và điều chỉnh theo tải instance. Một client an toàn phải **retry có giới hạn, exponential backoff và jitter**, tôn trọng `Retry-After` nếu được trả, chỉ gửi lại thao tác có thể retry an toàn và đối soát các request ghi có kết quả không rõ. Bảo vệ credential, runner và webhook là điều kiện bắt buộc để tích hợp REST API vận hành ổn định.
