# Nhiều yêu cầu làm mới đồng thời và xử lý race

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này giải quyết tình huống nhiều request cùng lúc muốn làm mới access token bằng một refresh token. Tình huống xuất hiện khi nhiều tab browser, nhiều thread, nhiều worker, nhiều instance backend hoặc nhiều request API cùng phát hiện access token sắp hết hạn. Nếu authorization server áp dụng refresh-token rotation, mỗi lần refresh thành công có thể cấp refresh token mới và vô hiệu hóa token cũ. Hai request cùng sử dụng token cũ có thể tạo ra race, khiến một request thành công còn request kia bị từ chối hoặc bị xem là hành vi phát lại token.

Mục tiêu không chỉ là tránh lỗi kỹ thuật. Client phải bảo đảm token mới được lưu bền vững, không để request cũ ghi đè token mới, không phát lại refresh token đã bị xoay vòng và có cách phục hồi khi kết quả của token request không rõ ràng.

Sau bài học, người học có thể:

- Mô tả refresh-token rotation và vì sao token cũ không còn được dùng sau khi xoay vòng.
- Nhận diện race giữa request, tab, process, instance và region.
- Thiết kế single-flight hoặc cơ chế tuần tự hóa theo từng phiên/token family.
- Lưu access token và refresh token mới một cách nguyên tử, có kiểm soát version.
- Xử lý timeout hoặc mất response sau khi authorization server có thể đã xoay vòng token.
- Phân biệt lỗi tạm thời, lỗi invalid_grant và tín hiệu refresh-token reuse.
- Thiết kế retry, re-authentication, logging và kiểm thử concurrency an toàn.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát, áp dụng cho web app, BFF, SPA, mobile/native và dịch vụ. Không phụ thuộc Java, Spring Security hay framework cụ thể.

## 2. Refresh token và refresh-token rotation

Refresh token là credential được authorization server cấp cho client để yêu cầu access token mới khi access token hiện tại hết hạn hoặc không còn phù hợp. Refresh token thường có vòng đời dài hơn access token và phải được bảo vệ như một credential có giá trị cao.

Một request làm mới điển hình:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=CURRENT_REFRESH_TOKEN
    &client_id=registered-client

Với confidential client, request còn phải xác thực client theo phương thức đã đăng ký. Public client phải tuân thủ yêu cầu của authorization server và các biện pháp bảo vệ refresh token áp dụng cho public client.

### 2.1. Rotation hoạt động ra sao?

Với refresh-token rotation, authorization server phát hành một refresh token mới sau khi refresh token hiện tại được sử dụng thành công. Token cũ bị vô hiệu hóa hoặc không còn được chấp nhận theo policy của server.

Chuỗi đơn giản:

    RT-1 --refresh thành công--> AT-2 + RT-2
    RT-1 --không còn hợp lệ----> bị từ chối
    RT-2 --refresh thành công--> AT-3 + RT-3

Server có thể theo dõi một nhóm token liên quan như một token family. Nếu một refresh token cũ đã bị xoay vòng lại xuất hiện, server có thể coi đó là dấu hiệu token bị đánh cắp và thu hồi token family hoặc phiên liên quan. Cách xử lý cụ thể phụ thuộc implementation và policy, nhưng client phải xem refresh-token reuse là sự kiện bảo mật nghiêm trọng.

Không phải mọi authorization server đều dùng rotation theo cùng một cách. Một số server có thể dùng refresh token sender-constrained, grace period ngắn hoặc policy riêng. Client phải theo metadata và hợp đồng của authorization server; không giả định token cũ luôn được chấp nhận hoặc luôn có khoảng dung sai.

### 2.2. Vì sao rotation làm race nguy hiểm?

Giả sử hai request A và B cùng đọc RT-1 từ kho lưu trữ:

1. A gửi RT-1 tới token endpoint.
2. B cũng gửi RT-1 gần như đồng thời.
3. Authorization server xử lý A trước, cấp AT-2 + RT-2 và vô hiệu hóa RT-1.
4. B tới server sau đó với RT-1 đã cũ.
5. B bị từ chối; nếu server có reuse detection, việc dùng lại RT-1 có thể khiến token family bị thu hồi.

Kết quả có thể là người dùng bị đăng xuất, token mới vừa nhận bị vô hiệu hóa hoặc các request API liên tiếp thất bại. Trên một số hệ thống, race không chỉ gây lỗi availability mà còn kích hoạt biện pháp chống trộm token.

## 3. Những nơi race có thể xuất hiện

| Nguồn đồng thời | Ví dụ | Rủi ro |
|---|---|---|
| Nhiều request trong một tab | Nhiều API cùng nhận 401 do access token hết hạn | Mỗi request tự gọi refresh bằng cùng RT |
| Nhiều tab browser | Tab A và tab B cùng mở ứng dụng | Hai tab có bản sao token cũ |
| Nhiều thread trong một process | Nhiều tác vụ nền cùng kiểm tra expiry | Các thread cùng vượt qua điều kiện cần refresh |
| Nhiều instance BFF/backend | Load balancer phân phối request tới instance A và B | Lock trong memory của một instance không bảo vệ instance kia |
| Nhiều worker hoặc job | Scheduler chạy trùng hoặc retry job | Hai worker cùng dùng credential của một session/service |
| Nhiều region | Hai region cùng đọc replica có trạng thái token cũ | Replication delay khiến cả hai cùng refresh |
| Khôi phục ứng dụng mobile | App resume trong khi request cũ vẫn chạy | Refresh mới và request đang bay cùng dùng một token |

Race có thể xuất hiện dù mỗi thành phần riêng lẻ có code đúng. Nếu trạng thái token được chia sẻ, việc đồng bộ phải diễn ra tại đúng ranh giới chia sẻ đó.

## 4. Nguyên tắc: một refresh đang hoạt động cho mỗi token state

Nguyên tắc quan trọng là **không cho nhiều request đồng thời sử dụng cùng một refresh token**. Với mỗi session/token family, client cần có một luồng refresh duy nhất tại một thời điểm.

Mô hình single-flight:

1. Request đầu tiên phát hiện access token sắp hết hạn và trở thành refresh leader.
2. Các request khác không gửi refresh token; chúng chờ kết quả của leader hoặc chờ token state được cập nhật.
3. Leader gửi đúng một token request.
4. Khi nhận response thành công, leader lưu access token và refresh token mới.
5. Sau khi trạng thái mới được lưu bền vững, leader thông báo cho các request đang chờ.
6. Các request chờ đọc lại token state mới nhất và tiếp tục.

Single-flight phải được giới hạn theo session, client, audience và token family phù hợp. Không dùng một lock toàn cục cho tất cả người dùng vì sẽ tạo điểm nghẽn và làm các phiên không liên quan chặn nhau.

### 4.1. Ví dụ trong một process

Một process có thể giữ một promise/future hoặc một refresh task dùng chung cho từng token record. Khi nhiều request cùng gọi hàm lấy access token:

- Nếu token còn đủ thời gian sử dụng, trả token hiện tại.
- Nếu token sắp hết hạn và chưa có refresh đang chạy, tạo một refresh task.
- Nếu refresh đã chạy, các request khác đợi cùng task.
- Khi task hoàn tất, tất cả request đọc cùng kết quả mới.
- Nếu task thất bại, các request nhận cùng trạng thái lỗi; không tự khởi tạo một loạt retry bằng token cũ.

Đây là đồng bộ trong một process. Nó không đủ nếu có nhiều instance hoặc nhiều tab cùng dùng một token state.

## 5. Điều phối giữa nhiều tab browser

Nhiều tab có thể cùng giữ bản sao trạng thái đăng nhập. Nếu mỗi tab tự làm mới, rotation có thể khiến tab thứ hai sử dụng refresh token cũ.

Các hướng thiết kế:

- Dùng BFF để refresh token phía server; browser chỉ giữ cookie phiên ứng dụng.
- Dùng cơ chế điều phối giữa tab như Web Locks API hoặc BroadcastChannel để chỉ một tab thực hiện refresh.
- Sau khi refresh, thông báo cho tab khác rằng token state đã thay đổi; tab khác phải đọc trạng thái mới từ nơi lưu trữ phù hợp.
- Có version/generation cho token state để tab cũ không ghi đè bản mới.
- Nếu không thể đồng bộ đáng tin cậy, yêu cầu tab thực hiện lại luồng xác thực thay vì thử refresh token cũ liên tục.

Không gửi refresh token nguyên vẹn qua broadcast message, URL hoặc log. Nếu nhiều tab cần token, hãy cân nhắc để BFF giữ token server-side. Việc chia sẻ token trong browser làm tăng bề mặt tấn công XSS và yêu cầu thiết kế đồng bộ phức tạp hơn.

Một tab có thể bị treo hoặc mất kết nối sau khi leader refresh thành công. Khi tab hoạt động lại, nó phải kiểm tra version mới nhất thay vì dùng bản refresh token đã cache từ trước.

## 6. Điều phối giữa nhiều backend instance

Lock trong memory chỉ bảo vệ thread trong cùng process. Khi load balancer gửi request tới instance khác, instance đó không biết lock đang tồn tại. Hệ thống phân tán cần một cơ chế điều phối chung.

### 6.1. Distributed lock

Có thể dùng distributed lock theo session/token record:

1. Instance A lấy lock cho token record.
2. A đọc lại token state mới nhất từ kho lưu trữ sau khi lấy lock.
3. Nếu token vẫn cần refresh, A gọi token endpoint.
4. A ghi token response mới vào store.
5. A giải phóng lock.
6. Instance B lấy lock sau đó, đọc lại store và thấy token đã được cập nhật nên không refresh lần nữa.

Lock cần có owner identity, thời hạn/lease, cơ chế gia hạn và giải phóng an toàn. Instance không được giải phóng lock do instance khác sở hữu.

### 6.2. Lease hết hạn và stale writer

Một request token endpoint có thể mất nhiều thời gian hơn dự kiến. Nếu lease hết hạn trong lúc A vẫn đang gọi server, B có thể lấy lock và gửi cùng refresh token. A sau đó nhận response muộn và ghi đè token state mới hơn.

Để giảm rủi ro:

- Chọn lease có thời hạn phù hợp với timeout của token endpoint.
- Gia hạn lease khi request vẫn đang xử lý.
- Dùng fencing token hoặc version tăng đơn điệu để phát hiện writer cũ.
- Dùng compare-and-swap (CAS) khi commit token state.
- Nếu CAS thất bại, không ghi đè bản mới; đọc lại trạng thái hiện tại và xử lý theo kết quả đã được lưu.

Fencing token bảo vệ kho dữ liệu khỏi stale writer, nhưng không tự ngăn authorization server nhận hai request refresh đồng thời. Vì vậy cần tuần tự hóa trước khi gọi token endpoint, không chỉ dựa vào kiểm tra lúc ghi kết quả.

### 6.3. Lock không thay thế atomic persistence

Ngay cả khi chỉ có một refresh leader, server vẫn có thể crash sau khi nhận token response nhưng trước khi lưu token mới. Vì vậy thao tác cập nhật token state phải được thiết kế bền vững và có version.

Nên lưu access token, refresh token mới, expiry, scope/resource và version như một đơn vị cập nhật nguyên tử. Không ghi access token mới trước rồi để refresh token cũ ở lại nếu server đã xoay vòng; cặp token không nhất quán có thể làm phiên không thể refresh tiếp.

## 7. Lưu token mới nguyên tử

Một token record khái niệm:

    token_record:
      session_id
      client_id
      audience
      scope
      access_token_encrypted
      refresh_token_encrypted
      access_expires_at
      token_version
      refresh_state
      updated_at

Khi refresh thành công, cập nhật tất cả trường liên quan trong cùng transaction hoặc thao tác CAS:

    UPDATE token_record
       SET access_token = NEW_ACCESS_TOKEN,
           refresh_token = NEW_REFRESH_TOKEN,
           access_expires_at = NEW_EXPIRY,
           token_version = token_version + 1,
           refresh_state = 'READY'
     WHERE session_id = SESSION
       AND token_version = EXPECTED_VERSION

Nếu cập nhật không khớp version, một writer khác đã thay đổi token state. Writer hiện tại không được ghi đè; phải đọc lại record và đánh giá kết quả.

Refresh token và access token phải được mã hóa khi lưu nếu mô hình đe dọa yêu cầu; khóa mã hóa cần được quản lý riêng. Không log token, không đưa vào metric label và không lưu vào URL. Giới hạn quyền đọc token store cho đúng thành phần cần sử dụng.

## 8. Refresh state machine

Quản lý refresh bằng trạng thái tường minh giúp tránh nhiều request tự suy đoán trạng thái từ việc token còn hay hết hạn.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| READY | Token record nhất quán và có thể dùng | Trả access token nếu còn hiệu lực |
| REFRESH_NEEDED | Access token sắp hết hạn hoặc không còn phù hợp | Một request giành quyền refresh |
| REFRESHING | Có refresh transaction đang chạy | Request khác chờ hoặc đọc kết quả sau |
| COMMITTING | Đã nhận response mới, đang lưu nguyên tử | Chưa phát hành token state mới cho caller cho tới khi commit thành công |
| UNCERTAIN | Không biết authorization server đã xử lý refresh hay chưa | Không phát lại refresh token cũ một cách mù quáng |
| REAUTH_REQUIRED | Refresh token hết hạn, bị thu hồi hoặc không thể phục hồi an toàn | Xóa token state và yêu cầu đăng nhập lại |
| REVOKED | Phiên/token family đã bị thu hồi | Từ chối sử dụng và kết thúc phiên liên quan |

Chuyển trạng thái phải có điều kiện và version để request cũ không thể chuyển record từ REVOKED trở lại READY.

## 9. Race do access token hết hạn cùng lúc

Giả sử access token hết hạn lúc 10:00. Nhiều request được gửi vào lúc 10:00:00 và cùng nhận lỗi token hết hạn. Nếu mỗi request tự refresh, hệ thống tạo burst request tới token endpoint.

Thiết kế tốt hơn:

- Dùng access_expires_at và clock skew để làm mới trước thời điểm hết hạn.
- Chọn ngưỡng refresh hợp lý, tránh refresh quá sớm hoặc quá sát hạn.
- Dùng single-flight để gom các request cùng chờ một lần refresh.
- Sau refresh, chỉ retry request ban đầu khi phù hợp.
- Không retry vô hạn nếu resource server tiếp tục trả 401/invalid_token.

Có thể làm mới trước hạn một khoảng đệm để giảm lỗi do lệch đồng hồ và thời gian truyền mạng. Khoảng đệm cần dựa trên latency thực tế và policy token, không cố định giống nhau cho mọi hệ thống.

Không nên refresh ở mọi request chỉ vì access token còn ít thời gian sống. Cần cache token state và có ngưỡng rõ ràng để tránh tạo tải không cần thiết lên authorization server.

## 10. Race giữa refresh và request API

Một request API có thể đang dùng access token cũ trong khi refresh đã bắt đầu. Điều này không nhất thiết là lỗi: access token cũ có thể vẫn hợp lệ cho tới exp hoặc cho tới khi bị thu hồi.

Các tình huống:

- Request API được gửi trước refresh và hoàn tất sau refresh: có thể chấp nhận nếu token vẫn hợp lệ.
- Request API bị 401 vì token hết hạn: có thể chờ refresh đang chạy rồi retry một lần bằng access token mới.
- Request API bị 403 vì thiếu scope hoặc không đủ quyền: không refresh chỉ để cố vượt qua lỗi authorization.
- Request API timeout: không tự kết luận access token hết hạn; cần xử lý timeout theo chính sách retry của API.

Chỉ refresh khi lỗi cho biết token không hợp lệ/hết hạn hoặc token sắp hết hạn theo thời gian. Không dùng refresh token như cách xử lý chung cho mọi 401, 403 hoặc lỗi mạng.

Khi retry request API, phải xét tính idempotent. Với thao tác tạo thanh toán, chuyển tiền hoặc tạo đơn hàng, retry có thể thực hiện hành động hai lần. Dùng idempotency key và thiết kế retry theo hợp đồng API; refresh token không giải quyết duplicate business operation.

## 11. Timeout hoặc mất response sau khi refresh

Đây là trường hợp khó nhất. Client gửi RT-1, authorization server có thể đã xử lý và xoay vòng sang RT-2, nhưng response bị mất do timeout, kết nối đứt hoặc process crash.

Client không biết chắc:

- Server chưa nhận request.
- Server đã nhận nhưng chưa xử lý.
- Server đã xoay vòng token và response bị mất.
- Server đã trả response nhưng client không lưu được.

Nếu client lập tức gửi lại RT-1, server có thể xem đây là reuse của refresh token cũ và thu hồi token family. Không có một retry mù quáng nào có thể bảo đảm an toàn khi client không biết kết quả server-side.

### 11.1. Xử lý trạng thái UNCERTAIN

Khi không rõ kết quả:

1. Đánh dấu token record là UNCERTAIN và ngăn các request khác sử dụng refresh token cũ.
2. Không ghi đè token state bằng dữ liệu cache cũ.
3. Kiểm tra xem có response mới đã được lưu bởi worker khác hay chưa.
4. Nếu authorization server có cơ chế status/recovery được tài liệu hóa, dùng đúng cơ chế đó.
5. Nếu không có cách xác định kết quả an toàn, yêu cầu người dùng xác thực lại khi không thể tiếp tục phiên.
6. Ghi audit event không chứa token.

Không tự suy đoán rằng timeout có nghĩa request thất bại. Không lặp lại RT-1 vô hạn.

### 11.2. Lưu response trước khi thông báo thành công

Sau khi nhận token response:

- Xác thực response theo hợp đồng token endpoint.
- Ghi cả access token, refresh token mới và expiry vào token store một cách nguyên tử.
- Chỉ sau khi commit thành công mới đánh dấu READY và trả kết quả cho các request đang chờ.
- Nếu commit thất bại, giữ trạng thái UNCERTAIN; không phát hành access token mới cho các caller nếu token state không thể được quản lý nhất quán.

Điều này giảm nguy cơ process trả token mới cho request nhưng mất refresh token mới khi process crash hoặc store không ghi được.

## 12. Xử lý invalid_grant và refresh-token reuse

Token endpoint có thể trả invalid_grant khi refresh token hết hạn, bị thu hồi, không còn hợp lệ, đã được dùng hoặc không thuộc client/grant hiện tại. Ý nghĩa cụ thể cần đọc theo server policy và log vận hành.

Khi nhận invalid_grant:

- Không tiếp tục gửi lại cùng refresh token.
- Đánh dấu token record cần xác thực lại hoặc đã bị thu hồi theo kết quả điều tra.
- Xóa token cũ khỏi cache/store theo quy trình an toàn.
- Kết thúc hoặc yêu cầu tái xác thực phiên ứng dụng phù hợp.
- Thông báo người dùng theo cách không tiết lộ chi tiết nội bộ.
- Ghi nhận sự kiện để phát hiện reuse hoặc credential compromise.

Nếu authorization server có reuse detection và đã thu hồi token family, client phải bỏ toàn bộ refresh token cũ thuộc family đó. Không khôi phục bằng backup hoặc replica cũ; làm vậy có thể phát lại credential đã bị vô hiệu hóa.

Không phải mọi invalid_grant đều chứng minh có kẻ tấn công. Token có thể hết hạn tự nhiên, người dùng revoke consent hoặc quản trị viên thu hồi phiên. Tuy nhiên, client nên xử lý theo hướng fail closed và có telemetry để phân biệt nguyên nhân nếu server cung cấp thông tin an toàn.

## 13. Retry policy

Retry token request cần thận trọng hơn retry một request đọc dữ liệu thông thường vì refresh token có thể là credential dùng một lần.

| Kết quả | Cách xử lý khuyến nghị |
|---|---|
| Thành công và response đầy đủ | Commit token set mới nguyên tử rồi đánh thức request chờ |
| invalid_grant | Không retry cùng refresh token; chuyển sang REAUTH_REQUIRED hoặc điều tra reuse |
| invalid_client | Dừng refresh; kiểm tra client authentication/registration, không lặp nhanh |
| invalid_scope hoặc invalid_request | Dừng và sửa cấu hình/request; retry không thay đổi sẽ không giúp |
| 429 hoặc lỗi server có response rõ ràng | Tuân thủ Retry-After và policy của authorization server; chỉ retry khi biết request chưa tiêu thụ token hoặc server có semantics an toàn |
| Network timeout, connection reset, response bị mất | Đánh dấu UNCERTAIN; không tự gửi lại refresh token cũ nếu không có cơ chế recovery được bảo đảm |
| Lỗi lưu token response | Giữ UNCERTAIN, không ghi đè state cũ; phục hồi theo cơ chế an toàn hoặc yêu cầu re-authentication |

Exponential backoff và jitter giúp tránh nhiều client cùng retry tại một thời điểm, nhưng không tự giải quyết vấn đề token một lần. Backoff chỉ áp dụng sau khi đã xác định việc retry là an toàn theo hợp đồng server.

Không retry vô hạn. Cần giới hạn số lần, tổng thời gian và số request đang chờ; khi vượt ngưỡng, đưa phiên về trạng thái cần xác thực lại.

## 14. Browser, SPA và BFF

### 14.1. BFF

BFF thường là nơi thuận lợi để quản lý refresh token vì token được giữ server-side. BFF có thể:

- Lưu token theo session trong kho bảo vệ.
- Dùng distributed lock hoặc transaction để tuần tự hóa refresh giữa các instance.
- Cập nhật token set bằng CAS/version.
- Giữ browser chỉ với cookie phiên HttpOnly, Secure và SameSite phù hợp.
- Không gửi refresh token xuống JavaScript.

Cookie phiên vẫn phải có CSRF defense. BFF phải xác định đúng session trước khi truy cập token record và không cho một user dùng token của session khác.

### 14.2. SPA giữ token trong browser

Nếu SPA trực tiếp giữ refresh token, nhiều tab có thể cùng dùng một token state. Cần cơ chế điều phối giữa tab và đồng bộ version. Tuy nhiên, việc chia sẻ refresh token qua localStorage hoặc broadcast channel làm tăng bề mặt tấn công và không loại bỏ nguy cơ XSS.

Nếu không thể đảm bảo một refresh duy nhất và đồng bộ token state, cân nhắc BFF. Với public client, authorization server có thể yêu cầu refresh-token rotation hoặc sender-constrained refresh token theo policy hiện hành. Client cần tuân thủ chính sách đó.

Không coi Web Locks API, BroadcastChannel hoặc local storage lock là cơ chế bảo mật tuyệt đối. Tab có thể crash, browser có thể dừng tiến trình và nhiều thiết bị không chia sẻ được lock của nhau.

## 15. Mobile/native và ứng dụng desktop

Ứng dụng native có thể bị pause, terminate hoặc khôi phục từ background trong lúc refresh request đang bay. Khi app resume:

- Đọc token state mới nhất từ secure storage.
- Kiểm tra version và trạng thái refresh transaction.
- Không dùng bản refresh token đã cache trong memory trước khi app bị suspend.
- Nếu trạng thái UNCERTAIN, không thử lại token cũ nếu server không có recovery protocol rõ ràng.
- Xử lý đăng nhập lại khi token family bị thu hồi hoặc không thể phục hồi.

Nếu ứng dụng dùng nhiều process hoặc extension cùng chia sẻ credential, cần một token broker hoặc cơ chế đồng bộ được thiết kế cho nhiều process. Khóa trong memory của một process không bảo vệ process khác.

Secure storage giúp bảo vệ token khi lưu trên thiết bị, nhưng không tự giải quyết race và không ngăn mã độc có quyền chạy trong app sử dụng token. Cần quản lý vòng đời và quyền truy cập của từng thành phần.

## 16. Multi-region và replication

Trong kiến trúc nhiều region, replication delay có thể khiến hai region cùng đọc một refresh token cũ. Nếu mỗi region có distributed lock riêng, hai refresh request vẫn có thể chạy song song.

Biện pháp:

- Chọn một authority/leader duy nhất cho token record hoặc dùng kho dữ liệu có consistency phù hợp.
- Khóa theo token family/session trên phạm vi toàn hệ thống, không chỉ trong một region.
- Dùng version tăng đơn điệu và CAS để ngăn stale write.
- Tránh đọc token state từ replica eventual-consistent ngay trước khi refresh.
- Nếu failover làm mất trạng thái token mới, không khôi phục refresh token cũ một cách mù quáng.
- Đưa session về UNCERTAIN/REAUTH_REQUIRED khi không thể chứng minh trạng thái mới nhất.

Availability không được đánh đổi bằng cách phát lại credential đã xoay vòng. Với refresh-token rotation, failover cần tính đến tính nhất quán của token state và khả năng mất response.

## 17. Pseudocode điều phối refresh

Pseudocode sau minh họa logic tổng quát, không gắn với framework:

    function getUsableAccessToken(sessionId):
        record = tokenStore.read(sessionId)

        if record.state == "REVOKED":
            return REAUTH_REQUIRED

        if record.state == "UNCERTAIN":
            return recoverOrRequireReauth(record)

        if record.accessTokenIsUsableWithSafetyWindow():
            return record.accessToken

        with distributedSingleFlightLock(sessionId):
            latest = tokenStore.read(sessionId)

            if latest.state == "REVOKED":
                return REAUTH_REQUIRED

            if latest.state == "UNCERTAIN":
                return recoverOrRequireReauth(latest)

            if latest.accessTokenIsUsableWithSafetyWindow():
                return latest.accessToken

            markRefreshing(latest.version)

            try:
                response = authorizationServer.refresh(
                    latest.refreshToken
                )
            catch outcomeUnknown:
                tokenStore.compareAndSetState(
                    sessionId,
                    latest.version,
                    "UNCERTAIN"
                )
                return RECOVERY_REQUIRED

            if response.isInvalidGrant():
                markReauthRequiredIfVersionMatches(
                    sessionId,
                    latest.version
                )
                return REAUTH_REQUIRED

            if response.isSuccess():
                committed = tokenStore.atomicCompareAndSet(
                    sessionId,
                    expectedVersion = latest.version,
                    newAccessToken = response.accessToken,
                    newRefreshToken = response.refreshToken,
                    newExpiry = response.expiresAt,
                    newState = "READY"
                )

                if not committed:
                    return tokenStore.readLatestAccessToken(sessionId)

                return response.accessToken

            return classifyAndHandle(response)

Pseudocode cần được bổ sung timeout, lease renewal, fencing/version, xử lý response thiếu refresh token theo policy server và phân loại lỗi thực tế. Điểm bắt buộc là đọc lại state sau khi lấy lock, chỉ một refresh được chạy cho token state đó, commit nguyên tử và không ghi đè phiên bản mới hơn.

## 18. Quan sát và audit

Refresh flow cần telemetry đủ để phân tích race nhưng không làm lộ credential.

Nên ghi:

- Session/token record reference đã được giả danh hóa.
- Client/workload và audience.
- Token version trước/sau, không ghi token value.
- Thời điểm bắt đầu/kết thúc refresh.
- Instance/region thực hiện.
- Kết quả: success, invalid_grant, timeout, uncertain, CAS conflict hoặc reauth required.
- Số request chờ và số lần refresh bị gom bởi single-flight.
- Tần suất reuse detection hoặc refresh-token family revocation nếu server cung cấp.

Không ghi:

- Refresh token hoặc access token nguyên vẹn.
- Client secret, private key hoặc client assertion.
- Authorization code hoặc PKCE verifier.
- Cookie phiên hoặc session identifier nguyên vẹn.

Log cần có correlation ID để nối các request cùng một refresh transaction. Correlation ID không được dùng làm credential và không được chứa token.

## 19. Kiểm thử race và failure mode

Kiểm thử không chỉ xác nhận một refresh request thành công. Cần kiểm tra nhiều request đồng thời và các tình huống lỗi giữa các bước.

| Kịch bản | Kết quả mong đợi |
|---|---|
| 20 request cùng phát hiện token hết hạn trong một process | Chỉ một refresh request được gửi; các request khác dùng kết quả mới |
| Hai tab cùng refresh một session | Có một leader; tab còn lại đọc version mới hoặc chờ |
| Hai backend instance nhận request cùng lúc | Distributed coordination chỉ cho một refresh |
| Leader crash trước khi gửi token request | Lock được giải phóng/hết lease; worker khác đọc state và tiếp tục an toàn |
| Leader crash sau khi authorization server xoay token nhưng trước khi lưu response | Token record thành UNCERTAIN; không phát lại RT cũ mù quáng |
| Response thành công nhưng CAS không khớp version | Không ghi đè token state mới hơn; đọc lại state |
| Hai request gửi cùng refresh token và server phát hiện reuse | Phiên/token family được xử lý theo policy; client chuyển sang re-authentication |
| Access token trả 403 do thiếu scope | Không refresh lặp lại; trả lỗi authorization |
| Resource API timeout | Không mặc định refresh; áp dụng retry policy của API |
| Refresh token bị admin revoke | Client dừng refresh và yêu cầu xác thực lại |
| Region failover đọc replica cũ | Không dùng stale refresh token; kiểm tra authority/version |

Nên dùng fake authorization server hoặc môi trường kiểm thử có rotation và reuse detection để tạo race có kiểm soát. Không thử nghiệm bằng token production hoặc bằng cách ghi token thật vào log.

## 20. Checklist triển khai

- [ ] Có một refresh leader cho mỗi session/token family tại mọi thời điểm.
- [ ] Single-flight bao phủ đúng phạm vi chia sẻ token state.
- [ ] Multi-instance sử dụng coordination chung, không chỉ lock trong memory.
- [ ] Sau khi lấy lock, luôn đọc lại token record mới nhất.
- [ ] Access token và refresh token mới được lưu nguyên tử.
- [ ] Token record có version/generation; stale writer không thể ghi đè bản mới.
- [ ] Lock có lease/renewal và xử lý owner/fencing phù hợp.
- [ ] Timeout hoặc mất response được đánh dấu UNCERTAIN khi kết quả server-side không rõ.
- [ ] Không phát lại refresh token cũ một cách mù quáng sau timeout.
- [ ] invalid_grant không dẫn tới retry vô hạn.
- [ ] Reuse detection được xử lý như sự kiện bảo mật và có thể yêu cầu re-authentication.
- [ ] Request API chờ refresh được retry có giới hạn và xét idempotency.
- [ ] 401, 403 và lỗi mạng được phân loại; không refresh cho mọi lỗi.
- [ ] Browser tabs/mobile processes có cách đồng bộ token version hoặc dùng BFF.
- [ ] Multi-region không đọc token state cũ từ replica eventual-consistent trước khi refresh.
- [ ] Token store được bảo vệ; log không chứa token hoặc session credential.
- [ ] Có telemetry cho refresh success, race, CAS conflict, timeout và invalid_grant.
- [ ] Có kiểm thử concurrency, crash, lost response, reuse và failover.

## 21. Bài tập thực hành

1. Hai request cùng đọc RT-1. Request A thành công và nhận RT-2; request B gửi RT-1 sau đó. Mô tả các kết quả có thể xảy ra khi authorization server bật reuse detection.
2. Một backend có ba instance và mỗi instance dùng mutex trong memory. Giải thích vì sao mutex này không ngăn được race toàn hệ thống.
3. Thiết kế token record có version và mô tả thao tác CAS khi lưu access token/refresh token mới.
4. Authorization server đã xoay RT-1 sang RT-2 nhưng response bị mất. Vì sao gửi lại RT-1 có thể làm token family bị thu hồi? Client nên chuyển sang trạng thái nào?
5. Một request API trả 403 vì thiếu scope. Giải thích vì sao refresh token không giải quyết được lỗi này.
6. Hai tab browser cùng refresh. Đề xuất cách điều phối và nêu giới hạn của BroadcastChannel hoặc Web Locks.
7. Một region failover đọc replica chứa RT cũ. Thiết kế cách tránh stale refresh token được gửi lại.
8. Viết ma trận kiểm thử cho trường hợp leader crash trước request, sau request và sau khi nhận response nhưng trước commit.

## 22. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Refresh token | Credential dùng để yêu cầu access token mới |
| Refresh-token rotation | Cấp refresh token mới và vô hiệu hóa/không chấp nhận token cũ theo policy |
| Token family | Nhóm refresh token có quan hệ qua các lần rotation |
| Reuse detection | Phát hiện refresh token cũ bị sử dụng lại |
| Race condition | Kết quả phụ thuộc thứ tự thực thi của các thao tác đồng thời |
| Single-flight | Gom nhiều yêu cầu đồng thời thành một thao tác đang chạy |
| Distributed lock | Khóa phối hợp giữa nhiều process/instance |
| Lease | Quyền giữ lock trong khoảng thời gian có giới hạn |
| Fencing token | Giá trị tăng đơn điệu giúp từ chối thao tác từ lock holder cũ |
| Compare-and-swap (CAS) | Cập nhật chỉ khi version/trạng thái hiện tại khớp điều kiện mong đợi |
| Stale writer | Thành phần ghi dữ liệu dựa trên trạng thái cũ |
| UNCERTAIN | Trạng thái client không biết chắc authorization server đã xử lý refresh hay chưa |
| invalid_grant | Lỗi token endpoint cho biết grant/refresh token không hợp lệ theo policy |
| Re-authentication | Yêu cầu người dùng xác thực lại để khôi phục phiên |
| Idempotency key | Khóa giúp API nhận diện và tránh thực hiện lặp một thao tác nghiệp vụ |

Khi authorization server xoay vòng refresh token, client phải coi token state là một tài nguyên dùng chung cần được điều phối. Một refresh duy nhất cho mỗi token family, cập nhật token set nguyên tử, version/CAS chống stale writer và trạng thái UNCERTAIN khi mất response là các thành phần quan trọng. Nếu không thể xác định token mới một cách an toàn, yêu cầu xác thực lại tốt hơn việc phát lại refresh token cũ và có nguy cơ kích hoạt reuse detection.
