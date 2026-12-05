# Opaque access token và JWT: Khác nhau về hiệu năng

## 1. Câu hỏi cần trả lời khi thiết kế Resource Server

Khi một API nhận yêu cầu kèm OAuth 2.0 access token, nó phải xác minh token đủ tin cậy, còn hiệu lực và có quyền phù hợp trước khi trả dữ liệu. Có hai mô hình phổ biến:

- **Opaque access token:** token là một chuỗi tham chiếu; Resource Server (RS) không tự suy ra thông tin cấp quyền từ nội dung chuỗi. Trong kiến trúc thường gặp, RS gọi **token introspection endpoint** của Authorization Server (AS), theo RFC 7662, để hỏi trạng thái và các thuộc tính token. RS cũng có thể dùng kết quả introspection đã cache hoặc một cơ chế tra cứu nội bộ đáng tin cậy.
- **JWT access token:** token chứa các claim có cấu trúc, thường được AS ký bằng JWS. RS có thể **xác minh chữ ký và các claim ngay tại chỗ** bằng khóa phù hợp; trong triển khai thông dụng, khóa công khai được lấy và cache qua JWKS. JWT cũng có thể được kiểm tra trạng thái từ xa nếu hệ thống yêu cầu.

Trong bài này, “JWT” chủ yếu chỉ **JWT access token được ký và được RS xác minh cục bộ**; “opaque” chủ yếu chỉ **opaque token được RS xác minh thông qua introspection**. Đó là hai kiến trúc thường được so sánh về hiệu năng. **Định dạng token và cách kiểm tra không phải một cặp ràng buộc tuyệt đối:** opaque có thể xác minh qua kho trạng thái nội bộ, JWT có thể gọi introspection hoặc danh sách thu hồi. OAuth 2.0 không bắt buộc access token phải mang định dạng JWT.

Hiệu năng ở đây không chỉ là tốc độ kiểm tra *một* token. Cần xem xét đồng thời **độ trễ mỗi request, throughput, tải CPU, lưu lượng mạng, cache, tail latency (p95/p99), độ trễ thu hồi và khả năng chịu lỗi**. Nếu API nhanh nhưng vẫn chấp nhận token bị thu hồi lâu hơn giới hạn an toàn, đó chưa phải thiết kế thành công.

## 2. Chi phí phát sinh trên đường đi của mỗi API request

### 2.1. Opaque token: thường cần hỏi AS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache introspection
    participant A as Authorization Server
    C->>R: GET /resource + Bearer opaque-token
    R->>K: Tra kết quả xác minh token
    alt Cache hit hợp lệ
        K-->>R: active + metadata còn hạn
    else Cache miss
        R->>A: POST /introspect (token)
        A-->>R: active, scope, aud, exp, ...
        R->>K: Cache theo TTL chính sách
    end
    R->>R: Kiểm tra hiệu lực, audience, scope, quyền dữ liệu
    R-->>C: Phản hồi API hoặc từ chối
```

Nếu **không có cache**, mỗi request thường đi qua một lượt gọi mạng từ RS tới AS. Chi phí phát sinh gồm thiết lập hoặc tái sử dụng kết nối TLS, truyền request/response, hàng đợi, xử lý introspection tại AS, tra cứu trạng thái token và phân tích kết quả tại RS. Khi AS, RS nằm ở khác vùng mạng, chi phí càng đáng chú ý.

Nếu **có cache**, một cache hit có thể bỏ qua lượt gọi mạng. Tuy nhiên khả năng hit phụ thuộc tỷ lệ token lặp lại, số instance RS, cách phân phối lưu lượng và TTL. Cache miss vẫn cần introspection.

### 2.2. JWT: thường kiểm tra tại RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant J as JWKS/khóa công khai cache
    participant A as Authorization Server
    C->>R: GET /resource + Bearer JWT
    R->>R: Parse header/payload an toàn
    R->>J: Tìm khóa tin cậy theo issuer và kid
    alt Đã có khóa hợp lệ
        J-->>R: Khóa xác minh
    else Chưa có khóa cần thiết
        R->>A: Lấy JWKS từ endpoint đã cấu hình
        A-->>R: Bộ khóa công khai
        R->>J: Cache khóa theo chính sách
    end
    R->>R: Xác minh chữ ký, exp, nbf, iss, aud, scope...
    R->>R: Kiểm tra quyền trên dữ liệu cụ thể
    R-->>C: Phản hồi API hoặc từ chối
```

Khi khóa xác minh đã có sẵn, RS không phải liên lạc với AS trên từng request. Chi phí chính là đọc/giải mã token, kiểm tra chữ ký mật mã, đánh giá các claim và chính sách nghiệp vụ. Lấy JWKS thường diễn ra khi khởi tạo, cache hết hạn hoặc xoay vòng khóa; một RS được cấu hình sai hoặc cache khóa kém vẫn có thể gọi mạng quá thường xuyên.

**Cả hai mô hình đều cần kiểm tra quyền truy cập tài nguyên.** Ví dụ, `scope=orders.read` không mặc nhiên cho phép người gọi xem đơn hàng của một khách hàng bất kỳ. Phần chi phí kiểm tra quyền nghiệp vụ tồn tại ở cả hai và không nên bị tính nhầm thành lợi thế riêng của loại token.

## 3. So sánh theo từng chiều hiệu năng

| Chiều đo | Opaque + introspection | JWT + xác minh cục bộ |
| --- | --- | --- |
| **Độ trễ khi chưa cache** | Thường thêm một vòng gọi mạng đến AS, cộng thời gian AS xử lý | Thường không cần gọi mạng, nhưng tốn CPU để kiểm tra chữ ký và claim |
| **Độ trễ khi cache hit** | Chỉ cần tra cache và kiểm tra chính sách; có thể rất nhanh | Khóa JWKS cache giúp tránh gọi mạng; vẫn phải xác minh chữ ký nếu không cache kết quả kiểm tra |
| **Tải CPU tại RS** | Phân tích metadata và chính sách; có chi phí mạng/cache | Thêm chi phí xác minh chữ ký, phụ thuộc thuật toán và phần cứng |
| **Tải tại AS** | Có thể tăng theo số cache miss và số request; phải phục vụ introspection | Chủ yếu liên quan phát hành token, khóa/JWKS và các cơ chế trạng thái bổ sung |
| **Số byte token gửi qua mạng** | Thường ngắn, vì chỉ là một mã tham chiếu | Thường dài hơn do header, claim và chữ ký |
| **Khả năng mở rộng ngang của RS** | Mỗi instance có thể tạo thêm tải introspection; cache phân tán hoặc địa phương cần cân nhắc | RS mới có thể xác minh độc lập sau khi có khóa |
| **Độ trễ thu hồi** | Có thể phản ánh trạng thái mới tại AS nhanh khi truy vấn lại; cache có thể làm chậm | JWT đã phát hành thường còn hợp lệ tới `exp` nếu chỉ kiểm tra chữ ký; cơ chế thu hồi riêng có thêm chi phí |
| **Phụ thuộc AS lúc AS gặp lỗi** | Cache miss không xác minh được, cần từ chối an toàn | RS có khóa phù hợp có thể tiếp tục xác minh token chưa hết hạn |
| **Độ phức tạp vận hành** | Introspection, cache, SLA AS, xử lý lỗi, giới hạn tải | Quản lý JWKS, xoay vòng khóa, thuật toán ký, claim, chiến lược thu hồi |

Bảng mô tả xu hướng kiến trúc, **không phải một bảng xếp hạng tốc độ tuyệt đối**. Với kết quả introspection được cache tốt, kiểm tra opaque có thể có chi phí cục bộ thấp hơn một phép xác minh chữ ký JWT. Ngược lại, khi nhiều token chỉ được dùng một lần, cache introspection ít hiệu quả và chi phí mạng có thể chi phối.

## 4. Độ trễ trung bình và p95/p99 không nói cùng một điều

Đặt:

- `L_local`: thời gian đọc cache introspection cục bộ và xử lý metadata.
- `L_remote`: thời gian hoàn tất introspection khi cache miss, bao gồm mạng và AS.
- `h`: tỷ lệ cache hit, trong khoảng 0–1.
- `L_jwt`: thời gian kiểm tra JWT với khóa đã cache, gồm đọc token, xác minh chữ ký và kiểm tra claim.

Mô hình xấp xỉ cho **phần kiểm tra token**:

```text
E[L_opaque] ≈ h × L_local + (1 − h) × L_remote
E[L_JWT]    ≈ L_jwt
```

Đây là mô hình trực quan. Độ trễ thực tế còn chịu ảnh hưởng của cache phân tán, contention, hàng đợi, phép kiểm tra nghiệp vụ, kết nối mạng và các trường hợp JWKS cache miss. Không dùng công thức trung bình để suy ra trực tiếp p95/p99.

**Ví dụ giả định, chỉ để minh họa phép tính:** trong một môi trường cụ thể, giả sử:

| Đại lượng | Giá trị giả định |
| --- | ---: |
| Cache hit introspection `h` | 95% |
| Tra cache opaque `L_local` | 0,10 ms |
| Introspection cache miss `L_remote` | 15 ms |
| Xác minh JWT cục bộ `L_jwt` | 0,50 ms |

Khi đó:

```text
E[L_opaque] = 0,95 × 0,10 + 0,05 × 15 = 0,845 ms
E[L_JWT]    = 0,50 ms
```

Ví dụ trên cho thấy JWT có độ trễ trung bình thấp hơn trong **bộ giả định này**. Tuy nhiên, nếu cache hit gần 100%, hoặc tốc độ verify JWT thấp hơn trên phần cứng đang dùng, kết quả có thể đảo chiều. Các con số trên **không phải benchmark, không phải ngưỡng chuẩn của OAuth 2.0**, và không được áp dụng nguyên xi cho môi trường sản xuất.

Điểm dễ bị bỏ sót là **tail latency**: với tỷ lệ cache miss 5%, một tỷ lệ đáng kể request phải chờ introspection. Vì vậy p99 của phần kiểm tra opaque có thể bị chi phối bởi độ trễ mạng và AS, mặc dù phần lớn request chỉ mất thời gian tra cache. Nếu AS bị nghẽn, p99 có thể tăng mạnh ngay cả khi độ trễ trung bình nhìn vẫn chấp nhận được.

## 5. Throughput: có bao nhiêu lượt kiểm tra đi tới Authorization Server?

Giả sử RS nhận `R` request/giây và tỷ lệ cache hit introspection là `h`. Không xét các lượt retry hoặc introspection bổ sung, lượng request gửi tới AS xấp xỉ:

```text
introspection_RPS ≈ R × (1 − h)
```

Ví dụ ở mức **10.000 API request/giây**:

| Cache hit introspection | Introspection tới AS (ước tính) | Ý nghĩa |
| ---: | ---: | --- |
| 0% | 10.000 request/giây | AS phải gánh gần như toàn bộ lưu lượng kiểm tra |
| 90% | 1.000 request/giây | Giảm đáng kể tải AS, nhưng vẫn là dịch vụ trên đường nóng |
| 95% | 500 request/giây | AS chịu tải thấp hơn, các cache miss vẫn ảnh hưởng latency |
| 99% | 100 request/giây | Tải AS nhỏ; cần xác nhận TTL vẫn đáp ứng yêu cầu thu hồi |

**Không suy ra cache hit chỉ từ việc “token còn hạn”.** Một hệ thống có 100.000 người dùng, mỗi người gửi một request trong một khoảng ngắn sẽ có hành vi cache khác hẳn hệ thống có 100 service token được tái sử dụng liên tục. Cùng một token đi qua nhiều instance RS cũng có thể gây miss lặp lại nếu cache tách biệt.

Với JWT xác minh cục bộ, mỗi instance RS chủ yếu gánh chi phí CPU tương ứng với số request mà nó phục vụ. AS thường không phải nhận 10.000 lượt introspection/giây cho trường hợp chỉ xác minh JWT tại chỗ, nhưng RS vẫn phải xử lý chữ ký và các bước kiểm tra bắt buộc **trên từng request**. Khi lưu lượng tăng, số lõi CPU, thuật toán ký, thư viện mật mã và cấu hình ứng dụng sẽ giới hạn throughput.

Nếu kiểm tra JWT theo cách **gọi AS ở mỗi request**, lợi thế giảm lượt gọi mạng không còn. Nếu opaque được đối chiếu với trạng thái tin cậy trong cùng cụm hoặc qua cache, chi phí của nó cũng khác hẳn mô hình introspection liên vùng.

## 6. CPU, kích thước token và chi phí đường truyền

### 6.1. CPU kiểm tra chữ ký JWT

JWT ký thường chứa ba phần `header.payload.signature`. RS phải xác minh chữ ký bằng thuật toán được cho phép (ví dụ RSA, ECDSA hoặc EdDSA, tùy hệ thống), rồi kiểm tra `iss`, `aud`, `exp`, `nbf`, quyền và các ràng buộc khác. Tốc độ xác minh phụ thuộc thuật toán, kích thước khóa, thư viện mật mã, CPU, cách parse JSON và tải đồng thời.

Không kết luận “JWT luôn nhanh hơn” dựa trên việc loại bỏ một round-trip: khi opaque cache hit tại bộ nhớ, thời gian tra cache có thể thấp hơn chi phí xác minh chữ ký JWT. Khi JWT có khóa chưa được cache hoặc cần kiểm tra denylist từ xa, nó cũng phát sinh I/O.

Không được bỏ qua kiểm tra chữ ký chỉ để tăng throughput. Việc cache kết quả xác minh JWT theo token, nếu triển khai, đòi hỏi thiết kế chặt về `exp`, issuer, audience, chính sách mới và thu hồi; không coi cache là bằng chứng vĩnh viễn.

### 6.2. Kích thước bearer token

Opaque token thường có thể là chuỗi tương đối ngắn, còn JWT chứa claim và chữ ký nên có thể dài từ vài trăm đến hàng nghìn ký tự, tùy số claim và thuật toán. Token được gửi lặp lại trong header `Authorization` trên các request.

Tác động thường đáng đo khi:

- Client gửi rất nhiều request nhỏ và phần header chiếm tỷ trọng lớn so với payload.
- Hệ thống qua nhiều proxy, gateway hoặc dịch vụ có giới hạn kích thước header.
- Kết nối di động hoặc liên vùng có băng thông, độ trễ và chi phí truyền dữ liệu đáng kể.
- JWT chứa nhiều claim ít được sử dụng, làm tăng kích thước không cần thiết.

HTTPS/HTTP/2/HTTP/3 và cơ chế nén header có thể thay đổi chi phí truyền thực tế; cách xử lý header nhạy cảm tùy giao thức và stack. Vì vậy hãy **đo số byte truyền trên đường đi thực**, thay vì suy từ độ dài chuỗi token đơn thuần. Không đặt token vào URL hoặc log để “tiện kiểm tra”, vì sẽ tăng nguy cơ rò rỉ.

## 7. Cache giúp opaque nhanh hơn nhưng làm thu hồi chậm hơn

Lợi thế an toàn nổi bật của introspection là AS có thể phản ánh việc thu hồi, khóa Client, hết hạn hoặc thay đổi quyền khi RS hỏi lại. Nếu cache một phản hồi `active: true`, RS có thể chưa nhìn thấy trạng thái mới trong suốt thời gian cache còn hiệu lực.

Ví dụ token opaque bị thu hồi tại thời điểm `t0`, RS đã cache kết quả hợp lệ với TTL 20 giây ngay trước đó. Nếu không có cơ chế invalidation, RS có thể tiếp tục dùng kết quả cũ tới khi TTL hết. **TTL 20 giây là giới hạn cấu hình của ví dụ, không bảo đảm phát hiện thu hồi đúng sau 20 giây trong mọi kiến trúc phân tán.** Độ trễ thực còn phụ thuộc lịch làm mới, đồng hồ, cache nhiều tầng, đồng bộ và việc invalidation có thành công hay không.

Một cách tính TTL cơ bản:

```text
remaining = exp - now                 # nếu AS trả về exp
ttl = min(
    configured_max_ttl,
    remaining,
    other_security_limits
)

if active != true or remaining <= 0:
    reject
else:
    cache_positive_response_for(ttl)
```

Trường hợp AS không cung cấp `exp`, RS phải dựa vào hợp đồng bảo mật đã thống nhất với AS, áp dụng TTL bảo thủ và không tự coi token có hiệu lực vô hạn. Cache cần phân biệt issuer/AS, tenant hoặc đối tượng xác minh khi có nhiều miền tin cậy; tránh làm lộ token thô qua log hoặc chỉ số giám sát.

**JWT chỉ được kiểm tra chữ ký cục bộ** không tự biết token đã bị thu hồi giữa chừng. Thông thường cần token sống ngắn, denylist, trạng thái phiên, đẩy sự kiện thu hồi hoặc introspection bổ sung tùy rủi ro. Mỗi cơ chế thu hồi lại kéo theo **chi phí I/O, bộ nhớ, đồng bộ và vận hành**, làm thay đổi so sánh hiệu năng.

Vì thế không thể tối ưu chỉ theo cache hit. Ví dụ tăng TTL từ 10 giây lên 10 phút có thể giảm đáng kể lượt introspection, nhưng kéo dài thời gian AS và RS có thể bất đồng về quyền bị thu hồi. Chọn TTL cần bắt đầu từ **mức trễ thu hồi chấp nhận được**, sau đó mới tối ưu lưu lượng.

## 8. Tính khả dụng và hành vi khi Authorization Server gặp sự cố

Opaque introspection đặt AS lên đường kiểm tra của các **cache miss**. Nếu AS chậm, lỗi kết nối hoặc quá tải, RS có thể mất khả năng xác minh các token chưa có kết quả cache hợp lệ. Có thể giảm tác động bằng:

1. **Timeout có giới hạn** và retry ít lần với backoff/jitter khi thích hợp, tránh làm tăng tải lên AS đang lỗi.
2. **Connection pool** và tái sử dụng kết nối an toàn tới introspection endpoint.
3. **Cache hợp lệ với TTL ngắn có chủ đích**, cùng cơ chế invalidation nếu AS hỗ trợ.
4. **Gộp các lượt kiểm tra đồng thời cho cùng token** để tránh nhiều instance/thread cùng gọi AS khi cache miss (*cache stampede*).
5. **Rate limit và giới hạn concurrency** ở RS, đồng thời scale AS/introspection tương ứng.
6. **Theo dõi p95/p99, timeout, cache hit, số lượt AS nhận và lỗi từ chối** mà không ghi nguyên access token.

Khi không thể xác minh token và không còn cache hợp lệ, RS cần **không cấp quyền** cho request đó. Có thể báo `503 Service Unavailable` hoặc mã lỗi phù hợp hợp đồng API để phân biệt sự cố hạ tầng với token thật sự không hợp lệ. Không xem lỗi mạng tương đương `active: true`; cũng không tự động kéo dài TTL cache sau khi hết hạn.

JWT có lợi thế về khả dụng khi RS đã cache khóa tin cậy và vẫn có thể kiểm tra token chưa hết hạn: AS tạm ngừng không nhất thiết làm các request hiện tại lỗi. Nhưng khi AS ngừng phát hành token mới, Client không lấy được access token mới; khi khóa xoay vòng mà RS chưa lấy được JWKS mới, một số JWT cũng sẽ không xác minh được. Thông tin về thay đổi quyền hoặc thu hồi thường không lan tức thì nếu chỉ dựa vào chữ ký.

### Quy tắc an toàn không thể hy sinh vì hiệu năng

Dù dùng opaque hay JWT, RS phải kiểm tra chính sách với mỗi request và **fail closed khi thiếu bằng chứng hợp lệ**. Với introspection, câu trả lời `active: true` chỉ là một điều kiện; còn phải xem `aud`, `scope`, thời hạn, issuer (nếu áp dụng), Client/chủ thể và quyền trên tài nguyên. Với JWT, cần kiểm tra chữ ký, thuật toán cho phép, issuer, audience, hạn sử dụng và các ràng buộc ứng dụng; khóa chỉ được lấy từ nguồn tin cậy đã cấu hình, không chạy theo URL tùy ý do token cung cấp.

## 9. Chọn thiết kế theo yêu cầu sản phẩm

| Tình huống | Hướng thiết kế đáng xem xét | Điểm phải đo hoặc kiểm soát |
| --- | --- | --- |
| API cần phản ánh thu hồi hoặc thay đổi quyền nhanh | Opaque với introspection và TTL ngắn, hoặc JWT kèm kiểm tra trạng thái | Giới hạn trễ thu hồi và tải AS trong giờ cao điểm |
| API có lưu lượng rất lớn, độ trễ nghiêm ngặt và khả năng xác minh độc lập | JWT ngắn hạn xác minh cục bộ | CPU verify, p99, xử lý xoay vòng khóa và thu hồi |
| Nhiều request lặp lại cùng token trong vài giây | Opaque có cache introspection cục bộ hoặc chia sẻ | Cache hit theo token, TTL, invalidation và cache stampede |
| Nhiều token duy nhất, ít tái sử dụng | JWT hoặc thiết kế introspection chịu tải cao | Tỷ lệ cache miss thực tế, số QPS tới AS |
| Đường truyền đắt, giới hạn header chặt | Opaque gọn có thể có lợi | Kích thước thực tế trên wire và chi phí introspection |
| AS dễ gián đoạn hoặc kết nối liên vùng yếu | JWT xác minh cục bộ có thể giảm phụ thuộc đường nóng | JWKS cache, xoay vòng khóa, thời hạn token, dự phòng |
| Dữ liệu trong token không nên lộ trực tiếp cho Client | Opaque có thể giảm lộ claim trực tiếp | Bảo vệ endpoint introspection và dữ liệu cache |

Không có lựa chọn “nhanh nhất” cho mọi hệ thống. Cần tính tổng chi phí ở cả **RS, AS, gateway, cache, mạng và quy trình thu hồi**. Nếu yêu cầu bảo mật bắt buộc JWT phải tra trạng thái từ xa ở mọi request, thì lợi thế xác minh cục bộ không còn như trong bảng so sánh cơ bản.

## 10. Benchmark đúng cách: đo gì và thử tình huống nào?

Để đánh giá một hệ thống OAuth 2.0 thực, hãy kiểm tra cùng **khối lượng công việc và chính sách phân quyền**:

| Thử nghiệm | Biến cần thay đổi | Chỉ số cần ghi nhận |
| --- | --- | --- |
| Opaque không cache | Token duy nhất mỗi request; AS gần hoặc xa RS | Thời gian introspection, p50/p95/p99, AS RPS, lỗi |
| Opaque có cache | TTL ngắn/dài; token lặp lại; nhiều instance RS | Cache hit, p99 cache miss, tần suất gọi AS, trễ thu hồi |
| JWT xác minh cục bộ | Thuật toán ký, kích thước claim, phần cứng, concurrency | Thời gian verify, CPU, throughput, p99, kích thước token |
| Xoay vòng khóa | JWT có `kid` mới, JWKS cache miss hoặc endpoint lỗi | Tỷ lệ xác minh thành công, độ trễ cập nhật khóa, lỗi |
| Thu hồi token | Thu hồi khi request vẫn tiếp tục | Thời gian từ thu hồi đến lúc RS từ chối |
| AS chậm hoặc gián đoạn | Timeout, tỉ lệ `5xx`, AS unreachable | Lỗi API, độ trễ, hành vi cache, tải retry |

Quy trình đo đề xuất:

1. **Định nghĩa mục tiêu**: ví dụ p99 cho phần kiểm tra token, RPS mục tiêu, mức trễ thu hồi tối đa, ngưỡng lỗi khi AS gián đoạn.
2. **Khóa biến thí nghiệm**: cùng API, cùng phần kiểm tra quyền trên bản ghi, cùng loại máy và mức đồng thời; tách thời gian xác minh token khỏi thời gian database hoặc logic nghiệp vụ.
3. **Phân bố token thực tế**: đo số token khác nhau và tần suất tái sử dụng; dùng cả dữ liệu “token rất lặp lại” và “token mới thường xuyên”.
4. **Warm-up hợp lý**: đo trạng thái cache đã nóng **và** cache lạnh; tái hiện mất cache, deploy mới, scale thêm RS và xoay vòng khóa.
5. **Đo nhiều mức tải**: tải thấp, tải mục tiêu và tải vượt ngưỡng; ghi p50/p95/p99 cùng tỷ lệ lỗi thay vì chỉ lấy trung bình.
6. **Thử lỗi và thu hồi**: đo khả năng từ chối an toàn khi AS mất kết nối, khi token hết hạn và khi quyền bị rút giữa chừng.

Một bảng quyết định có thể điền bằng số đo của chính hệ thống:

| Chỉ số | Mục tiêu của hệ thống | Opaque + introspection (đo thực) | JWT local (đo thực) |
| --- | --- | --- | --- |
| p99 kiểm tra token | Theo SLA/SLO | Chưa đo | Chưa đo |
| API throughput | Theo tải đỉnh | Chưa đo | Chưa đo |
| CPU RS tại tải đỉnh | Theo ngân sách CPU | Chưa đo | Chưa đo |
| RPS đến AS | Theo năng lực AS | Chưa đo | Chưa đo |
| Trễ thu hồi tối đa | Theo phân loại dữ liệu | Chưa đo | Chưa đo |
| Tỷ lệ lỗi khi AS ngừng 1 phút | Theo yêu cầu khả dụng | Chưa đo | Chưa đo |

Không gắn nhãn “JWT nhanh hơn 10 lần” hoặc “opaque tốn thêm 20 ms” nếu chưa đo trên môi trường tương ứng. Đặc biệt cần phân biệt **thời gian xử lý trung bình**, **độ trễ cuối phân phối**, **thời gian thu hồi**, và **tổng tài nguyên tiêu thụ**: bốn thước đo này có thể dẫn tới bốn kết luận khác nhau.

## 11. Ví dụ ra quyết định cho API đơn hàng

Một hệ thống thương mại có `orders-api`, AS tập trung và ba nhóm lưu lượng:

- **Ứng dụng di động:** mỗi người dùng thường gọi API theo từng đợt; nhiều token khác nhau, kết nối mạng biến động.
- **Dịch vụ báo cáo:** một số token dịch vụ được tái sử dụng với tần suất cao.
- **Ứng dụng quản trị:** lưu lượng thấp nhưng thao tác nhạy cảm, cần phản ánh việc vô hiệu hóa quyền nhanh.

Nếu chọn cùng một chính sách cache opaque cho tất cả, dịch vụ báo cáo có thể đạt hit cao trong khi ứng dụng di động tạo nhiều cache miss; cache dài để tăng hit có thể xung đột với yêu cầu thu hồi nhanh của ứng dụng quản trị.

Phương án cần đánh giá là dùng **chính sách token và cách xác minh theo mức nhạy cảm, mô hình truy cập**: chẳng hạn JWT sống ngắn cho một nhóm API cần xác minh cục bộ, opaque introspection cho quyền cần kiểm soát thu hồi chặt, hoặc opaque có TTL cache ngắn cho dịch vụ nội bộ lặp token nhiều lần. Đây là **gợi ý thiết kế cần kiểm chứng**, không phải quy tắc bắt buộc. Dù chọn cách nào, `orders-api` vẫn cần kiểm tra `aud` đúng API, `scope` phù hợp, thời hạn và quyền trên từng đơn hàng.

## 12. Những kết luận sai cần tránh

1. **“Opaque luôn chậm vì phải gọi AS.”** Không hẳn: cache hoặc xác minh trạng thái nội bộ có thể giảm đáng kể I/O; cần đo tỷ lệ miss thực.
2. **“JWT không bao giờ gọi mạng.”** Khóa JWKS có thể cần tải về; kiểm tra thu hồi hoặc chính sách động cũng có thể yêu cầu I/O.
3. **“Cache càng lâu càng tối ưu.”** Cache kéo dài thời gian sử dụng metadata cũ và có thể làm chậm phát hiện thu hồi.
4. **“Chỉ cần đo throughput và latency trung bình.”** Cần đo p95/p99, outage, cache miss, sự kiện khóa xoay vòng và độ trễ thu hồi.
5. **“JWT đã ký thì không cần kiểm tra audience/scope.”** Chữ ký hợp lệ không đảm bảo token dành cho API hiện tại hoặc đủ quyền thao tác.
6. **“Opaque token bảo mật hơn trong mọi trường hợp.”** Hai dạng đều có nguy cơ bị lạm dụng nếu bearer token bị đánh cắp; an toàn còn phụ thuộc phát hành, vận chuyển, lưu trữ, xác minh và thu hồi.

## 13. Câu hỏi tự kiểm tra

1. Vì sao JWT đã có khóa JWKS trong cache thường tránh được một lượt gọi mạng trên đường kiểm tra token?
2. Với 20.000 API request/giây và cache hit introspection 98%, có khoảng bao nhiêu lượt introspection/giây (bỏ qua retry)?
3. Tại sao p99 của opaque introspection có thể cao dù 95% request được cache?
4. Một hệ thống giảm introspection từ 1.000 xuống 100 request/giây bằng cách tăng TTL. Điều gì phải kiểm tra trước khi xem đó là tối ưu tốt?
5. Khi AS ngừng hoạt động, JWT với khóa đã cache và opaque cache miss có những rủi ro khả dụng khác nhau ra sao?
6. Nếu JWT phải gọi denylist từ xa trên mọi request, so sánh hiệu năng với opaque sẽ thay đổi thế nào?
7. Vì sao API phải kiểm tra quyền trên từng đơn hàng ngay cả khi token hợp lệ, đúng audience và đủ scope?

**Ghi nhớ:** Khác biệt hiệu năng nổi bật giữa **opaque access token qua introspection** và **JWT access token xác minh cục bộ** nằm ở nơi RS phải thực hiện công việc xác minh: *I/O mạng đến AS hoặc thao tác mật mã tại RS*. Cache có thể giảm đáng kể chi phí opaque nhưng tạo đánh đổi về độ trễ thu hồi; JWT giúp giảm phụ thuộc AS trên từng request nhưng đòi hỏi quản lý khóa và giải pháp cho các thay đổi quyền trước khi token hết hạn. Lựa chọn đúng phải dựa vào số đo **latency, p99, throughput, CPU, AS RPS, khả dụng và thời gian thu hồi** trong điều kiện vận hành thực tế.
