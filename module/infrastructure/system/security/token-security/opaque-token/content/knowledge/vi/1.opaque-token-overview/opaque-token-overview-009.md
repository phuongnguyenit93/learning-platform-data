# Giới hạn của opaque token

> **Phạm vi bài học:** Chương **Tổng quan opaque token** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module tập trung vào cơ chế opaque access token trong OAuth 2.0, sự khác biệt với JWT, introspection tại Resource Server, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài này đi sâu vào **những giới hạn và chi phí phải chấp nhận khi chọn opaque token**, cùng cách kiểm soát chúng trong hệ thống thực tế.

## 1. Opaque token giải quyết điều gì, và giới hạn bắt đầu ở đâu?

**Opaque access token** là giá trị mà bên nhận không được dựa vào cấu trúc bên trong để tự suy ra danh tính, quyền hạn hay thời gian hết hạn. Một giá trị minh họa như **R7Pq9...** chỉ có ý nghĩa sau khi được hệ thống cấp token xác nhận. Nó có thể là một chuỗi ngẫu nhiên hoặc một định dạng riêng của Authorization Server (AS); tính chất *opaque* nằm ở hợp đồng sử dụng: **Resource Server (RS) xem token là dữ liệu không thể tự diễn giải**.

Trong OAuth 2.0, Client gửi access token khi gọi API. RS cần biết token còn hiệu lực và có được dùng cho API, thao tác, đối tượng tài nguyên đang yêu cầu hay không. Với kiến trúc opaque token phổ biến, RS gọi **token introspection endpoint** của AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), hoặc tra cứu một kho trạng thái đáng tin cậy do hệ thống kiểm soát. Introspection thường trả về trường **active** cùng một số metadata như **scope**, **aud**, **sub**, **client_id**, **iss**, **exp**; ngoài **active**, các trường này không phải đều bắt buộc có mặt theo RFC 7662.

Ví dụ, một phản hồi introspection có thể là:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Thông tin trên chỉ có giá trị khi đến từ **AS hoặc thành phần xác minh tin cậy**, qua kết nối được bảo vệ, cho đúng token và đúng ngữ cảnh được phép tra cứu. RS còn phải áp chính sách riêng: audience có phù hợp API này không, scope có đủ cho hành động không, người dùng có quyền trên bản ghi cụ thể không.

**Giới hạn cốt lõi:** sự linh hoạt về thu hồi và quản trị tập trung của opaque token thường phải đổi lấy truy vấn trạng thái ở phía máy chủ, chi phí vận hành và quyết định rõ ràng khi kết nối xác minh gặp lỗi. Opaque token **không tự động** an toàn hơn mọi JWT, cũng không tự động bảo đảm thu hồi có hiệu lực ngay lập tức.

## 2. Các giới hạn chính và tác động

| Giới hạn | Hệ quả trực tiếp | Biện pháp kiểm soát |
|---|---|---|
| Không tự xác thực được chỉ từ chuỗi token | RS phụ thuộc introspection, API Gateway hoặc kho trạng thái được tin cậy | Thiết kế đường xác minh ổn định, xác thực RS khi introspect |
| Độ trễ mạng trên đường xử lý yêu cầu | Mỗi lần cache miss có thể tăng thời gian phản hồi API | Cache có giới hạn, kết nối tái sử dụng, timeout có ngân sách |
| Phụ thuộc khả dụng của dịch vụ xác minh | AS hoặc mạng lỗi có thể khiến API phải từ chối yêu cầu | AS HA, giới hạn tải, circuit breaker, quy tắc fail-closed |
| Cache có thể giữ trạng thái đã cũ | Token bị thu hồi vẫn được chấp nhận trong cửa sổ cache | TTL ngắn theo rủi ro, invalidation nếu có, đo độ trễ thu hồi |
| Metadata và quyền cần được trả về/tra cứu | Chỉ biết **active = true** không đủ cấp quyền | Kiểm tra audience, scope và quyền tài nguyên; từ chối khi thiếu dữ liệu bắt buộc |
| Điểm tập trung về hạ tầng và bí mật | Sai cấu hình introspection có thể ảnh hưởng hàng loạt API | Phân quyền endpoint, luân chuyển secret, HA, giám sát |
| Opaque không chống được đánh cắp bearer token | Kẻ cầm token hợp lệ có thể phát lại trong thời hạn hiệu lực | TLS, bảo vệ token, hạn chế phạm vi, cân nhắc token ràng buộc người gửi |
| Khó quan sát trực tiếp giá trị và nguồn gốc token | Debug, kiểm thử và phân tích sự cố phải dựa vào công cụ AS | Log metadata đã lọc, trace an toàn, thống kê trạng thái xác minh |

Những điểm này phụ thuộc quy mô và mục tiêu hệ thống. Một API nội bộ có thể xác minh token qua kho dữ liệu cục bộ; mô hình đó không bắt buộc gửi HTTP introspection cho mọi yêu cầu, nhưng vẫn phải giải quyết bài toán đồng bộ trạng thái, cấp quyền truy cập kho và lỗi xác minh.

## 3. Phụ thuộc introspection và độ trễ xử lý

### 3.1. Không có dữ liệu để RS tự kiểm tra offline

Một JWT access token được ký đúng chuẩn có thể cho phép RS kiểm tra chữ ký, issuer, audience, expiry và các claim tại chỗ nếu có khóa và chính sách cần thiết. Ngược lại, với opaque token, việc nhìn vào chuỗi token không thể xác minh các thuộc tính đó. RS cần một nguồn thông tin ngoài chuỗi token.

Ví dụ: dịch vụ **orders-api** nhận token từ ứng dụng web. Nếu token đã được thu hồi, bản thân chuỗi opaque ở API vẫn giống hệt trước lúc thu hồi. Chỉ có dữ liệu trạng thái từ AS hoặc kho tin cậy mới phản ánh được thay đổi.

Điều này hạn chế những kiến trúc yêu cầu **xác minh hoàn toàn offline**, chẳng hạn các hệ thống chạy ở vùng mạng thường xuyên tách rời AS. Nếu kiến trúc bắt buộc xác thực offline, cần đánh giá định dạng và cơ chế khác hoặc chấp nhận một kho trạng thái đáng tin cậy được đồng bộ đến vùng đó, cùng giới hạn của đồng bộ.

### 3.2. Introspection trở thành một bước trên đường phản hồi API

Khi cache miss, API phải thực hiện thêm một lượt I/O. Tổng thời gian phản hồi khi đó chịu ảnh hưởng của thời gian thiết lập hoặc tái sử dụng kết nối, độ trễ mạng, hàng đợi phía AS và thời gian xử lý introspection.

Giả sử **orders-api** nhận 1.000 request/giây:

- **Không cache:** có thể phát sinh gần 1.000 lượt introspection/giây nếu mỗi request đều cần xác minh qua HTTP.
- **Cache 20 giây; 200 cặp token/ngữ cảnh được sử dụng đều:** ở trạng thái ổn định, số lần kiểm tra có thể giảm xuống mức xấp xỉ 200 / 20 = **10 lần/giây**, nếu các token được tái sử dụng liên tục.
- **1.000 token mới khác nhau mỗi giây:** cache gần như không giúp giảm số lượt kiểm tra lần đầu. Nếu nhiều entry hết hạn đồng thời, còn có nguy cơ tạo đỉnh tải.

Các số trên chỉ là mô hình minh họa, **không phải cam kết hiệu năng**. Tỷ lệ trùng token, tenant, audience, cách thiết kế cache key, thời gian sống và độ phân tán yêu cầu quyết định hiệu quả thật.

Khi thiết kế, cần dự kiến **introspection QPS**, p95/p99 latency, tỷ lệ cache miss và chi phí quá tải của AS. Nếu introspection có latency 40 ms, một cache miss có thể làm đường xử lý yêu cầu dài thêm đáng kể; tác động đối với hệ thống yêu cầu p99 thấp thường lớn hơn tác động lên tốc độ trung bình.

### 3.3. Nguy cơ điểm nghẽn tập trung

Nhiều RS cùng gọi một AS có thể tạo áp lực trên cùng một endpoint. Một sự cố hoặc quá tải tại AS có thể lan sang các API khác dù logic nghiệp vụ của chúng vẫn khỏe.

Các biện pháp điển hình gồm triển khai AS sẵn sàng cao, chia tải cho introspection, connection pooling, timeout rõ ràng, rate limiting, phân bổ quota hợp lý và giám sát độc lập **lỗi xác minh** so với **lỗi nghiệp vụ**. Không nên mở rộng thời gian cache vô hạn để che giấu nghẽn cổ chai vì như vậy sẽ làm tăng thời gian token bị thu hồi vẫn được chấp nhận.

## 4. Khả năng chịu lỗi: AS chậm hoặc mất kết nối thì sao?

Sự khác nhau giữa **token không hợp lệ** và **không xác minh được token** là rất quan trọng:

- **Token không hợp lệ:** AS trả **active = false**, hoặc dữ liệu đã xác minh cho thấy token hết hạn, sai audience hay không đủ quyền.
- **Không xác minh được:** introspection timeout, mất kết nối, lỗi 5xx, lỗi TLS hoặc cấu hình xác thực endpoint bị hỏng. Chưa có bằng chứng rằng token hợp lệ hay không.

Với hệ thống bảo vệ dữ liệu, cách xử lý mặc định an toàn là **fail closed**: khi không xác minh được và không có kết quả cache còn hiệu lực theo chính sách, RS không cho truy cập. API có thể trả **503 Service Unavailable** hoặc mã lỗi hạ tầng phù hợp trong trường hợp hệ thống xác minh tạm thời không sẵn sàng; không nên tự coi mọi lỗi của AS thành **401 Unauthorized** vì điều đó gây hiểu nhầm rằng token sai.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server

    C->>R: GET /orders (Bearer opaque token)
    R->>K: Tra cứu trạng thái theo token và ngữ cảnh
    alt Cache hit, entry còn hợp lệ
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc entry hết hạn
        R->>A: POST /introspect (RS xác thực với AS)
        alt AS trả phản hồi hợp lệ
            A-->>R: active và metadata
            R->>K: Cache có TTL theo chính sách
        else Timeout / lỗi hạ tầng
            A--xR: Không có kết quả đáng tin cậy
            R-->>C: 503 / lỗi tạm thời (fail closed)
        end
    end
    opt Có metadata hợp lệ
        R->>R: Kiểm tra active, exp, aud, scope, quyền dữ liệu
        R-->>C: 200 hoặc 401/403 theo kết quả
    end
~~~

**Không nên dùng fail open** theo kiểu “AS lỗi thì cho tất cả request đi qua”, vì kẻ dùng token giả, đã hết hạn hoặc bị thu hồi có thể lợi dụng đúng lúc xác minh gián đoạn. Nếu kiến trúc nghiệp vụ có ngoại lệ sử dụng trạng thái cũ, đó phải là quyết định rủi ro tường minh: giới hạn loại thao tác, thời gian gia hạn tối đa, điều kiện cảnh báo và chủ thể phê duyệt. Đối với thao tác nhạy cảm như chuyển tiền hay đổi quyền, ưu tiên từ chối khi thiếu bằng chứng xác minh còn hiệu lực.

Cần cấu hình timeout thấp hơn ngân sách thời gian phản hồi của API, retry có giới hạn và backoff nếu thích hợp, circuit breaker tránh dồn tải, cùng cơ chế ngăn nhiều request đồng thời introspect lại **cùng một cache key** (single-flight). Retry không giới hạn có thể khiến AS đang suy yếu càng quá tải.

## 5. Thu hồi token và nghịch lý của caching

### 5.1. “Thu hồi được” không đồng nghĩa “chặn ngay lập tức”

Opaque token thường được chọn khi muốn AS thay đổi trạng thái token hoặc thu hồi trước thời điểm **exp**. Tuy nhiên, nếu RS đã cache **active = true**, RS có thể tiếp tục chấp nhận kết quả cũ mà không biết AS vừa thu hồi.

Ví dụ:

| Thời điểm | Sự kiện | Trạng thái tại RS |
|---|---|---|
| 12:00:00 | Introspection trả **active = true**; RS cache 30 giây | Cache còn hạn đến 12:00:30 |
| 12:00:03 | Người dùng đăng xuất; AS thu hồi token | Cache tại RS vẫn còn bản ghi trước thu hồi |
| 12:00:10 | Kẻ giữ token gửi request | RS có thể chấp nhận nếu chỉ dựa trên cache còn hạn |
| 12:00:30 | Cache hết hạn; lần kiểm tra tiếp trả **active = false** | RS từ chối |

Trong ví dụ, cửa sổ chấp nhận sau thu hồi khoảng **27 giây**. Trên thực tế, còn có thể có độ trễ cập nhật giữa các nút AS, cache nhiều tầng và chênh lệch đồng hồ. Vì vậy, yêu cầu “thu hồi trong tối đa 5 giây” cần được đo và kiểm chứng **đầu cuối**, không thể suy ra chỉ từ việc dùng opaque token.

### 5.2. Đặt TTL theo ngân sách rủi ro

Một quy tắc thực dụng cho cache tích cực (**active = true**) là:

~~~text
effective_TTL = min(
    TTL_tối_đa_theo_chính_sách,
    thời_gian_còn_lại_đến_exp_nếu_có
)
~~~

Cần tính cả chênh lệch đồng hồ và không cache quá **exp**. Nếu phản hồi không có **exp**, nên dùng TTL ngắn và chính sách rõ ràng, không suy đoán token còn sống vô thời hạn. Trường **exp** trong RFC 7662 là tùy chọn, nên RS phải xác định dữ liệu nào là bắt buộc đối với chính sách kiểm soát truy cập của mình.

- **Tác vụ ít rủi ro:** có thể dùng TTL ngắn đến vài chục giây nếu mức trễ thu hồi đó được chấp nhận.
- **Tác vụ rất nhạy cảm:** có thể yêu cầu xác minh mới hoặc TTL sát 0, đồng thời chấp nhận tăng tải và phụ thuộc vào AS.
- **Cần thu hồi nhanh:** xem xét cơ chế chủ động xóa cache khi thu hồi, nhưng phải chứng minh cơ chế đó giao nhận tin cậy; nếu mất sự kiện, hệ thống vẫn cần TTL làm giới hạn dự phòng.

**Negative caching** với **active = false** có thể giảm lặp lại truy vấn token sai, nhưng cũng cần TTL ngắn, chống lạm dụng cache và không để trạng thái false cũ làm ảnh hưởng token mới được cấp có giá trị trùng khớp trong một hệ thống thiết kế yếu. Không nên lưu nguyên chuỗi bearer token trong cache key dễ đọc hoặc log.

### 5.3. Tính đúng đắn của cache key

Cache key cần phân biệt token và ngữ cảnh xác minh. Một thiết kế minh họa có thể kết hợp **HMAC của token với khóa nội bộ**, định danh AS/issuer tin cậy, RS hoặc audience đang yêu cầu, phiên bản chính sách và tenant nếu có. Không nên dùng tiền tố token hay vài ký tự đầu làm khóa: có nguy cơ trùng, lộ dữ liệu và trả sai quyền.

Có thể cache **kết quả introspection đã xác minh**, sau đó **kiểm tra chính sách phân quyền cho từng request**. Không được cache nhầm quyết định “được đọc đơn hàng 123” để áp dụng cho đơn hàng 456. Đối với nhiều RS hoặc tenant, cần chứng minh rằng một introspection response không bị tái sử dụng vượt quá phạm vi được AS cho phép.

## 6. Metadata thiếu hoặc không đúng ngữ cảnh: active chưa đủ để cấp quyền

**active = true** chỉ cho biết AS xác nhận token đang hoạt động theo logic của AS và theo ngữ cảnh introspection. Nó không chứng minh rằng Client được làm mọi hành động trên mọi API.

Xét token đã xác minh có:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Một số kết luận đúng:

1. **GET /orders** có thể được phép khi chính sách API yêu cầu **orders:read**, token còn hạn, audience phù hợp và người gọi có quyền đọc đúng các đơn hàng đó.
2. **POST /orders** phải bị từ chối nếu yêu cầu **orders:write** nhưng token chỉ mang **orders:read**.
3. **GET /payments** không được dùng token này nếu **payments-api** không thuộc audience được phép, kể cả **active = true**.
4. Ngay cả với **orders:read**, không được cho **user-42** đọc đơn hàng của người khác nếu quyền trên tài nguyên không cho phép.

**Scope** thường thể hiện loại thao tác mà token được cấp; **audience** thể hiện nơi token dự kiến được chấp nhận; **quyền trên từng bản ghi** thường còn cần chính sách nghiệp vụ (RBAC/ABAC, ownership, tenant isolation). Các lớp kiểm tra này bổ sung cho nhau.

Theo RFC 7662, nhiều trường metadata như **scope**, **aud**, **iss** và **exp** là tùy chọn. Nếu hệ thống bắt buộc audience nhưng endpoint introspection không cung cấp **aud**, RS cần có một ràng buộc đáng tin cậy khác, ví dụ endpoint được bảo vệ và được AS cấu hình chỉ trả trạng thái active cho token cấp đúng RS. Nếu chưa có bảo đảm đó, **không được mặc nhiên bỏ qua kiểm tra audience**. Tương tự, không nên tự diễn dịch thiếu scope thành “mọi quyền”.

Cũng cần xác định **AS nào được tin cậy**. Không nên gửi token bất kỳ đến một URL introspection do Client chỉ định, hay tin một phản hồi không được xác thực chỉ vì JSON chứa **active = true**.

## 7. Opaque không giải quyết mọi rủi ro bảo mật

### 7.1. Token bị đánh cắp vẫn có thể bị phát lại

Phần lớn access token mặc định trong OAuth 2.0 là **bearer token**: ai giữ được giá trị token hợp lệ có thể sử dụng nó trong phạm vi được cấp. Opaque token giúp che nội dung metadata khỏi bên nhìn vào chuỗi nhưng **không ngăn replay** khi token bị lộ qua log, trình duyệt, thiết bị bị chiếm quyền hay đường truyền không được bảo vệ.

Các biện pháp cần cân nhắc:

- Dùng HTTPS/TLS cho đường Client–RS và RS–AS; không đặt bearer token trong URL hoặc log.
- Cấp scope và audience hẹp, thời hạn phù hợp, bảo vệ token ở Client và thu hồi khi có sự cố.
- Với rủi ro phát lại cao, cân nhắc **sender-constrained access token**, chẳng hạn **mTLS** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) hoặc **DPoP** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449). RS phải xác minh bằng chứng ràng buộc tương ứng; việc chỉ introspect token là chưa đủ.

### 7.2. “Không đọc được” không đồng nghĩa “khó đoán”

Opaque token vẫn phải được tạo bằng nguồn ngẫu nhiên mật mã phù hợp hoặc thiết kế có độ khó giả mạo tương đương. Token tuần tự, thời gian hệ thống hay định danh dễ đoán có thể bị dò thử ngay cả khi người dùng không đọc hiểu nội dung. Đối với token tham chiếu ngẫu nhiên, **ít nhất khoảng 128 bit entropy không thể dự đoán** thường là mốc thiết kế hợp lý; hệ thống có yêu cầu cao có thể dùng 256 bit và áp dụng giới hạn tốc độ chống đoán.

Khi AS cần lưu token để tra cứu, cần bảo vệ kho lưu trữ, quản lý vòng đời và tránh để lộ giá trị gốc không cần thiết. Tùy thiết kế, AS có thể lưu **hash/HMAC hoặc định danh dẫn xuất có tính chống dò tìm** thay vì lưu plaintext token. Không nên suy rằng mọi triển khai opaque đều lưu dữ liệu y hệt nhau: có hệ thống dùng reference token, có hệ thống dùng dạng mã hóa hoặc cách quản lý riêng.

### 7.3. Introspection tạo bề mặt tấn công và dữ liệu nhạy cảm bổ sung

Introspection endpoint phải kiểm soát **ai được hỏi**, **hỏi token nào**, **được xem metadata gì**. Nếu endpoint bị mở công khai hoặc phản hồi quá nhiều trường, kẻ tấn công có thể thử token hàng loạt và thu thập subject, client hoặc scope.

Cần xác thực và phân quyền RS khi gọi introspection bằng cơ chế AS hỗ trợ (ví dụ client authentication hoặc mTLS), hạn chế dữ liệu phản hồi, rate limit, ghi nhận sự kiện truy cập endpoint và mã hóa truyền tải. Bảo vệ secret của RS và có kế hoạch luân chuyển khi bị lộ. Không đưa toàn bộ phản hồi chứa danh tính người dùng vào log phổ thông.

## 8. Vận hành ở quy mô lớn và nhiều vùng địa lý

Opaque token thường cần nhiều thành phần phối hợp hơn so với xác minh JWT cục bộ:

- **AS và dữ liệu trạng thái:** triển khai chịu lỗi, kiểm soát tải, nhân bản hoặc phân vùng nếu cần, và bảo đảm tính nhất quán phù hợp với yêu cầu thu hồi.
- **RS và API Gateway:** quản lý thông tin xác thực introspection, ánh xạ trạng thái lỗi, giới hạn kết nối đồng thời, timeout, retry và cache tách biệt theo phạm vi.
- **Giám sát:** theo dõi introspection QPS, cache hit/miss, p95/p99, timeout, lỗi 4xx/5xx, số token inactive, tỷ lệ từ chối sai ngữ cảnh và thời gian thu hồi thực tế.
- **Triển khai nhiều region:** kết nối RS–AS xuyên region có thể tăng latency; phản bản dữ liệu hoặc đặt endpoint gần RS giảm độ trễ nhưng tạo bài toán đồng bộ và thu hồi liên vùng.
- **Khả năng khắc phục sự cố:** khi token opaque không có claim đọc trực tiếp, đội vận hành cần công cụ tra cứu được bảo vệ, trace ID, audit sự kiện cấp/thu hồi và cơ chế kiểm tra mà không in nguyên token.

Một AS khả dụng 99,9% không tự động khiến các API phụ thuộc đạt mục tiêu khả dụng cao hơn. Cần đo xác suất lỗi của toàn bộ đường xác minh, có xét cache, mạng, secret, DNS, TLS và sự cố chung giữa các vùng.

## 9. Minh họa cách xác minh và xử lý lỗi

Ví dụ minh họa kiến trúc: RS nhận **GET /orders**, cần audience **orders-api** và scope **orders:read**. Đoạn mã giả dưới đây thể hiện các điều kiện cần kiểm tra; tên hàm là quy ước, không phải thư viện OAuth sẵn có.

~~~python
def authorize_get_orders(bearer_token, now):
    if not bearer_token:
        return deny(401, "missing_token")

    # Cache key phải bao gồm ngữ cảnh; token không được ghi vào log.
    key = cache_key_hmac(
        bearer_token, issuer="trusted-as",
        audience="orders-api", policy_version="v1"
    )
    info = introspection_cache.get_valid(key, now)

    if info is None:
        try:
            info = trusted_as.introspect(
                bearer_token,
                timeout_ms=200,
                authenticate_resource_server=True
            )
        except (Timeout, TransportError, ServerError):
            return deny(503, "token_validation_unavailable")

        if not valid_introspection_response(info):
            return deny(503, "invalid_introspection_response")

        introspection_cache.put(
            key, info,
            ttl_seconds=bounded_ttl(info.get("exp"), now, policy_max=20)
        )

    if info.get("active") is not True:
        return deny(401, "invalid_token")

    # Chính sách này bắt buộc AS phải trả aud và exp.
    if info.get("exp") is None or info["exp"] <= now:
        return deny(401, "expired_or_unverifiable_token")

    if "orders-api" not in normalize_aud(info.get("aud")):
        return deny(401, "invalid_audience")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return deny(403, "insufficient_scope")

    # Quyền đọc từng đơn hàng còn được kiểm tra ở tầng nghiệp vụ.
    return allow(subject=info.get("sub"))
~~~

Lưu ý: **200 ms** và **20 giây** chỉ là ví dụ, phải đặt theo SLO và yêu cầu thu hồi của hệ thống. Mã giả cố ý yêu cầu **exp** để minh họa một chính sách chặt; RFC 7662 không bắt buộc phản hồi introspection luôn có **exp**. Nếu AS không phát hành trường này, nhóm thiết kế phải định nghĩa điều kiện xác minh tương đương và TTL được phép thay vì dùng nguyên mã trên.

Cần tách việc xác minh **token hợp lệ cho RS** khỏi việc xác minh **người dùng được truy cập tài nguyên cụ thể**. Ví dụ **GET /orders/123** phải kiểm tra chủ sở hữu hoặc tenant của đơn hàng 123 sau các bước xác minh token.

| Tình huống | Hành vi kỳ vọng |
|---|---|
| Thiếu token, token hết hạn, **active = false** | **401**, kèm thông tin **WWW-Authenticate: Bearer** phù hợp |
| Token active nhưng sai audience | Từ chối dùng token cho API này, thường **401 invalid_token** |
| Token active, audience đúng nhưng thiếu scope yêu cầu | **403 insufficient_scope** |
| Token active, scope đúng nhưng người dùng không có quyền với dữ liệu | Từ chối theo chính sách tài nguyên, thường **403** hoặc **404** để tránh lộ sự tồn tại |
| AS timeout/5xx, không có cache hợp lệ | **503** hoặc lỗi hạ tầng tương đương, không cấp quyền |
| Cache có bản ghi active còn hạn nhưng AS đã thu hồi | Có thể còn cho qua đến khi TTL hết; phải được tính vào mục tiêu thu hồi |

Các hành vi đối với Bearer token và mã lỗi có thể đối chiếu [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750). Nếu cần API luôn trả mã 401/403 đúng nhất quán, cần kiểm thử cả API Gateway, middleware và RS để tránh một tầng xử lý làm sai ý nghĩa lỗi.

## 10. So sánh giới hạn với JWT access token

| Tiêu chí | Opaque access token, thường xác minh bằng introspection | JWT access token ký số, RS tự kiểm tra |
|---|---|---|
| Kiểm tra hiệu lực | Cần AS, kho trạng thái hoặc cache đáng tin cậy | Có thể kiểm tra chữ ký/claim cục bộ nếu đủ khóa và metadata |
| Độ trễ trên mỗi request | Có thêm I/O khi cache miss | Thường thấp hơn nếu không cần gọi dịch vụ phụ trợ |
| Thu hồi trước hạn | AS có thể đổi trạng thái trung tâm; cache làm chậm nhận biết | Token tự xác minh thường vẫn hợp lệ đến **exp**, trừ khi thêm danh sách chặn hoặc kiểm tra trạng thái |
| Nội dung lộ ra ở Client/log | Không mặc định lộ claim thông qua chuỗi opaque | Payload JWT ký nhưng không mã hóa có thể đọc được; tránh nhúng bí mật |
| Độ phức tạp chính | Hạ tầng introspection, sẵn sàng cao, cache, bí mật RS | Quản lý khóa ký, xác minh issuer/audience/thuật toán, vòng đời khóa, kích thước token |
| Phù hợp xác minh offline | Hạn chế nếu chưa có kho trạng thái cục bộ đáng tin cậy | Thuận lợi hơn khi có khóa và chính sách xác minh tại chỗ |
| Chống đánh cắp bearer token | Không tự giải quyết | Không tự giải quyết |

JWT cũng có thể được kết hợp với tra cứu trạng thái; opaque cũng có thể được dùng với token ràng buộc người gửi. **Định dạng token không quyết định toàn bộ mức an toàn**. Sự khác biệt thực chất nằm ở nguồn sự thật về trạng thái token, cách phân phối quyền và ngân sách độ trễ/khả dụng mà kiến trúc chịu được.

## 11. Khi nào giới hạn trở thành lý do đổi thiết kế?

**Opaque token thường hợp lý** khi cần quản trị token tập trung, khả năng thu hồi, nội dung token không lộ claim cho Client, và RS có thể gọi hạ tầng xác minh tin cậy với độ trễ cho phép.

Cần cân nhắc kiến trúc khác hoặc bổ sung thành phần nếu:

1. **RS phải hoạt động offline lâu dài:** không thể trông cậy introspection đồng bộ ở mỗi lần cache hết hạn.
2. **Tải cực lớn, token có tỷ lệ tái sử dụng thấp:** cache không giúp đáng kể, chi phí introspection có thể chi phối thông lượng.
3. **Yêu cầu sẵn sàng rất cao nhưng AS chưa đạt mức tương ứng:** lỗi xác minh sẽ làm gián đoạn nghiệp vụ.
4. **Thu hồi phải có hiệu lực gần tức thì:** cần thiết kế đồng bộ trạng thái và loại bỏ cache phù hợp, kèm số đo thời gian chặn thực tế.
5. **Nhiều tenant hoặc RS có ranh giới tin cậy khác nhau:** phải có ràng buộc audience, issuer, context và chính sách cách ly đủ rõ; tránh dùng chung cache hoặc metadata sai phạm vi.

Trong những trường hợp đó, phương án có thể là cải thiện introspection/AS, đưa gateway xác minh đến gần RS, dùng JWT ký số với thời hạn ngắn cho tuyến cần offline, hoặc kết hợp các cơ chế theo từng loại API. Mỗi phương án đưa vào một dạng đánh đổi mới, nhất là giữa **khả năng thu hồi**, **độ trễ** và **độ phụ thuộc vào trạng thái trung tâm**.

## 12. Checklist trước khi đưa vào production

- [ ] Chỉ tin các AS/issuer được cấu hình cố định; RS được xác thực và phân quyền ở introspection endpoint.
- [ ] Xác minh audience, scope, hạn sử dụng và quyền nghiệp vụ theo từng request; không cấp quyền chỉ dựa vào **active = true**.
- [ ] Thiết kế cache key theo token **và ngữ cảnh**, không lưu/log giá trị bearer token ở dạng dễ đọc.
- [ ] Xác định TTL tối đa theo rủi ro; không cache vượt **exp**; kiểm chứng độ trễ thu hồi thực tế.
- [ ] Có timeout, retry giới hạn, circuit breaker, chống đồng loạt cache miss và kiểm soát introspection QPS.
- [ ] Có quy tắc fail-closed cho lỗi xác minh, ánh xạ lỗi 401/403/503 rõ ràng và kịch bản sự cố AS.
- [ ] Bảo vệ token và endpoint bằng TLS, kiểm soát secret, giới hạn tốc độ và dữ liệu trả về.
- [ ] Giám sát p95/p99 introspection, cache hit/miss, lỗi hạ tầng và propagation delay khi thu hồi.
- [ ] Kiểm thử token sai audience, thiếu scope, revoked-but-cached, AS timeout và truy cập chéo tenant.
- [ ] Đánh giá rủi ro replay; bổ sung mTLS/DPoP nếu có yêu cầu ràng buộc token với Client.

## Tình huống tổng hợp

Một hệ thống thương mại điện tử dùng opaque token cho **orders-api** và **payments-api**. Cả hai xác minh qua cùng AS; mỗi API cache introspection 60 giây. Khi tài khoản bị khóa, AS đặt token thành không hoạt động ngay, nhưng payments-api vẫn có thể dùng kết quả cache cũ để xử lý một số yêu cầu.

Lỗi thiết kế cần nhận diện không phải “AS không hỗ trợ thu hồi” mà là **ngân sách thu hồi không phù hợp với TTL ở RS**. Nhóm thiết kế cần đo từ thời điểm khóa tài khoản đến request đầu tiên bị chặn; đặt TTL khác nhau cho thao tác đọc đơn hàng và thanh toán; xem xét invalidation có bảo đảm; đánh giá tác động tăng tải introspection; đồng thời kiểm tra audience để token dành cho orders-api không được dùng tại payments-api. Nếu payments-api không còn xác minh được và cache hết hạn, phải từ chối theo chính sách chịu lỗi thay vì tự cho phép.

**Thông điệp cần ghi nhớ:** opaque token có lợi thế vì RS dựa vào trạng thái do AS kiểm soát. Cái giá là hạ tầng xác minh, độ trễ, khả dụng và khả năng thấy trạng thái mới nhất. Thiết kế an toàn phải xem **introspection, audience/scope, TTL, thu hồi và fail-closed** như một chuỗi quyết định thống nhất, thay vì chỉ lựa chọn một định dạng access token.

### Tài liệu tiêu chuẩn để tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint introspection, trường **active**, metadata và quyền truy cập endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sử dụng bearer token và lỗi xác thực/phân quyền HTTP.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): cơ chế thu hồi token tại AS; không thay thế bài toán trạng thái cache tại RS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn phạm vi sử dụng access token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): các lựa chọn giảm nguy cơ phát lại bearer token.
