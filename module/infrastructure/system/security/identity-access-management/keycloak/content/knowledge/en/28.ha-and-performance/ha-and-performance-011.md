# Điều tiết tải, timeout và tránh lỗi dây chuyền

Một hệ thống danh tính có thể suy giảm rất nhanh khi request tới nhiều hơn khả năng xử lý hoặc khi một phụ thuộc trở nên chậm. Request chờ giữ tài nguyên; client và proxy retry; nhiều node tạo thêm kết nối tới cùng database, LDAP hoặc IdP. Cuối cùng, một lỗi cục bộ có thể làm mọi flow cùng thất bại.

Điều tiết tải là kiểm soát lượng công việc được nhận và số công việc được thực hiện đồng thời. Timeout giới hạn thời gian giữ tài nguyên. Chính sách retry quyết định khi nào thử lại có ý nghĩa và khi nào việc lặp lại chỉ làm tăng tải hoặc làm sai ngữ nghĩa giao thức.

Bài học thuộc chương **HA và hiệu năng**, tập trung vào Keycloak, tầng proxy và các client tích hợp OIDC/SAML. Nội dung áp dụng cho nhiều loại ứng dụng và hạ tầng, không phụ thuộc ngôn ngữ hoặc framework.

## 1. Một lỗi dây chuyền hình thành như thế nào?

Giả sử LDAP bắt đầu phản hồi chậm. Mỗi login LDAP giữ tài nguyên lâu hơn. Hàng đợi tăng, proxy hết timeout, ứng dụng thử lại. Trong khi đó, các request ban đầu có thể vẫn đang chờ LDAP.

```mermaid
flowchart LR
    SLOW[Phụ thuộc chậm] --> HOLD[Request giữ tài nguyên lâu]
    HOLD --> QUEUE[Hàng đợi tăng]
    QUEUE --> TIMEOUT[Client hoặc proxy timeout]
    TIMEOUT --> RETRY[Retry tạo thêm request]
    RETRY --> LOAD[Tải tới cùng phụ thuộc tăng]
    LOAD --> SLOW
    QUEUE --> OTHER[Flow khác thiếu tài nguyên]
```

Thêm replica trong lúc này có thể tạo thêm connection và request tới LDAP, khiến vòng phản hồi mạnh hơn. Cần xác định và giới hạn đúng nút thắt trước khi coi scale-out là lời giải.

Mục tiêu không phải nhận mọi request bằng mọi giá. Mục tiêu là giữ được hành vi có kiểm soát, bảo vệ tài nguyên và phục hồi khi nguyên nhân đã hết.

## 2. Phân biệt tốc độ, đồng thời và hàng đợi

| Giới hạn | Điều khiển | Ví dụ ý nghĩa |
|---|---|---|
| Tốc độ request | Số request trong một khoảng thời gian | Hạn chế burst hoặc mức sử dụng theo client/nguồn |
| Số request đồng thời | Công việc đang được thực hiện cùng lúc | Tránh quá nhiều tác vụ cùng chờ một phụ thuộc |
| Độ dài hàng đợi | Công việc được nhận nhưng chưa xử lý | Giới hạn bộ nhớ và thời gian chờ tiềm năng |
| Timeout | Thời gian chờ/thực hiện của một công việc hoặc giai đoạn | Tránh giữ tài nguyên quá lâu |
| Connection pool | Số kết nối tới một tầng khác | Giới hạn mức đồng thời ở database/LDAP/HTTP theo cơ chế hỗ trợ |

Một rate limit hợp lý không bảo đảm concurrency thấp khi mỗi request đột nhiên mất lâu hơn. Ngược lại, một concurrency limit không tự bảo đảm khách hàng được đối xử công bằng theo thời gian.

Cần phối hợp các lớp dựa trên năng lực đã đo, không chọn một giá trị chung cho mọi loại request.

## 3. Hàng đợi lớn có thể làm vấn đề khó thấy hơn

Một hàng đợi hữu hạn có thể hấp thụ burst ngắn, nhưng hàng đợi rất lớn chỉ trì hoãn thời điểm từ chối và làm tăng latency.

Nếu một nhóm xử lý hoàn tất khoảng 200 request/giây và đang có 400 request chờ, riêng lượng chờ đó tương ứng khoảng 2 giây công việc theo ước lượng ổn định đơn giản. Nó chưa bao gồm thời gian xử lý và những biến động ở cuối phân bố.

Nếu client chỉ chờ một khoảng ngắn hơn tổng thời gian cần, nhiều request sẽ hết timeout trước khi được xử lý. Công việc vẫn có thể tiếp tục và gây tác động dù người gọi đã bỏ cuộc.

### Đặt giới hạn theo ngân sách thời gian

Cần biết:

- Burst nào có ý nghĩa cần hấp thụ.
- Thời gian chờ tối đa còn hữu ích với client.
- Bộ nhớ/tài nguyên của request đang đợi.
- Cách từ chối khi hết chỗ và cách client phản ứng.
- Hệ thống có hủy được công việc không còn cần hay không.

Không giả định đóng kết nối HTTP bên ngoài sẽ hủy ngay mọi tác vụ hoặc giao dịch phía sau. Điều này phụ thuộc tầng thực thi và giai đoạn request.

## 4. Điều tiết tại edge và trong server

Tầng edge có thể từ chối lưu lượng trước khi nó tiêu tốn nhiều tài nguyên Keycloak. Server có thể giới hạn công việc bên trong theo các cơ chế mà phiên bản cung cấp. Hai tầng cần bổ sung cho nhau.

| Tầng | Kiểm soát phù hợp cần đánh giá |
|---|---|
| Public edge | Tốc độ, kích thước request, kết nối, route được phép |
| Admin edge | Nguồn truy cập, danh tính, giới hạn riêng phù hợp tác vụ đặc quyền |
| Keycloak HTTP/runtime | Giới hạn xử lý/hàng đợi theo tùy chọn phiên bản hỗ trợ |
| Database/LDAP/HTTP pool | Tổng kết nối và thời gian chờ phụ thuộc |
| Client/ứng dụng | Tái sử dụng token đúng thiết kế, retry có hạn, phân tán lịch tác vụ |

Trong các phiên bản có tùy chọn tương ứng, Keycloak có thể cung cấp cấu hình như `http-max-queued-requests` để giới hạn hàng đợi HTTP. Cần xác minh phạm vi, hành vi từ chối và tương tác với các giới hạn khác của đúng phiên bản.

Không coi một tên option là công thức dung lượng. Giá trị cần dựa trên profile tải, tài nguyên và ngân sách latency của hệ thống.

### Không vô tình bỏ qua lớp edge

Nếu workload có thể gọi thẳng backend bằng một route khác, nó có thể bỏ qua rate/concurrency limit ngoài. Bảo vệ backend và kiểm kê các đường nội bộ, dự phòng, automation.

Đồng thời, không chỉ tin IP client do header tùy ý cung cấp. Proxy phải xác định/ghi đè dữ liệu nguồn theo chuỗi tin cậy đã thiết kế.

## 5. Chọn khóa điều tiết mà không gây tác dụng phụ

Có thể cần kết hợp nhiều tiêu chí như nguồn, realm, client hoặc nhóm flow. Mỗi tiêu chí có giới hạn:

- Nhiều người dùng có thể cùng một IP do NAT.
- Client ID của một public client không phải một bí mật và không tự chứng minh danh tính người gửi.
- Kẻ tấn công có thể thay username hoặc tham số để tạo số lượng khóa rất lớn.
- Một giới hạn theo username có thể bị dùng để gây từ chối dịch vụ cho tài khoản nạn nhân.
- Một khách hàng hợp lệ có burst cần được đánh giá riêng.

Không dùng nhãn metrics/rate-limit chứa toàn bộ token, mật khẩu hoặc URL nhạy cảm. Cũng cần giới hạn cardinality để dữ liệu tùy ý không làm cạn bộ nhớ của hệ thống điều tiết.

Brute-force protection của Keycloak và rate limiting có mục tiêu liên quan nhưng không đồng nhất. Kiểm soát thử sai credential không thay thế bảo vệ tài nguyên cho request chậm hoặc tải máy-máy.

## 6. Ngân sách timeout áp dụng cho một request hoặc giai đoạn

Một login tương tác có thể kéo dài qua nhiều request và thời gian người dùng nhập MFA. Không dùng một HTTP timeout đơn lẻ để đại diện toàn bộ thời gian người dùng hoàn thành flow.

Với một request server-to-server cụ thể, cần xem chuỗi:

```text
Client -> Edge -> Keycloak -> Database / LDAP / IdP
```

Nếu lớp ngoài timeout quá sớm nhưng lớp trong chờ rất lâu, người dùng gặp lỗi trong khi tài nguyên vẫn bị giữ. Nếu mọi lớp đều dùng timeout dài, hệ thống có thể tích tụ hàng loạt request chậm.

Một ngân sách minh họa cho một loại request có thể là:

| Lớp/giai đoạn | Ý định thiết kế |
|---|---|
| Client | Chờ đủ để nhận kết quả hoặc lỗi có kiểm soát |
| Edge | Giới hạn thấp hơn ngân sách ngoài nhưng đủ cho server phản hồi |
| Xử lý server | Chừa thời gian trả lỗi/giải phóng tài nguyên |
| Kết nối/đọc phụ thuộc | Có giới hạn riêng, tổng các bước nằm trong ngân sách request |

Đây là cách lập kế hoạch, không khẳng định Keycloak có một tùy chọn tổng deadline duy nhất cho mọi flow. Tùy chọn connect/read/pool-wait và khả năng hủy cần được xác minh theo từng provider/phiên bản.

### Những thời gian khác nhau cần phân biệt

- DNS lookup và thiết lập kết nối.
- TLS handshake.
- Chờ lấy connection trong pool.
- Chờ response từ phụ thuộc.
- Thời gian xử lý/giao dịch.
- Idle connection timeout và thời gian tồn tại connection.

Đổi một giá trị timeout không chắc tác động tới tất cả các giai đoạn.

## 7. Retry có thể khuếch đại tải theo nhiều tầng

Giả sử client, proxy và một tầng gọi phụ thuộc đều cho tối đa ba lần thử cho mỗi lần gọi ở tầng trên. Trong trường hợp tất cả cùng kích hoạt retry, một yêu cầu ban đầu có thể tạo tới:

```text
3 × 3 × 3 = 27 lần thử ở tầng dưới
```

Đây là trần lý thuyết của ví dụ, nhưng cho thấy vì sao retry cần được điều phối. Mỗi tầng nghĩ mình chỉ thử lại một ít, còn phụ thuộc nhận tải rất lớn.

### Nguyên tắc thiết kế

- Chọn rõ tầng nào chịu trách nhiệm retry cho loại lỗi/thao tác tương ứng.
- Giới hạn số lần, tổng thời gian và tải retry.
- Có khoảng cách và độ lệch ngẫu nhiên phù hợp để tránh nhiều client thử lại cùng lúc.
- Tôn trọng tín hiệu điều tiết như Retry-After khi có ý nghĩa, trong giới hạn ngân sách.
- Không retry lỗi xác thực/quyền/cấu hình như thể đó là lỗi tạm thời.
- Dừng khi không còn đủ thời gian cho một lần thử hữu ích.

Không lưu credential hoặc token vào log mỗi lần retry. Một sự cố tải cao không nên đồng thời tạo sự cố rò rỉ bí mật.

## 8. Ngữ nghĩa OIDC giới hạn việc thử lại

Không phải request token nào cũng có thể được replay an toàn.

| Tình huống | Cách suy xét |
|---|---|
| Kết nối thất bại chắc chắn trước khi gửi request | Có thể đánh giá retry nếu còn ngân sách và giao thức cho phép |
| Response mất sau khi request có thể đã được xử lý | Kết quả không rõ; không giả định chưa có tác động |
| Đổi authorization code | Code thường dùng một lần; lặp lại có thể bị từ chối |
| Refresh token có rotation | Lần trước có thể đã sinh token mới/tiêu thụ trạng thái; replay cần xử lý theo chính sách |
| `invalid_client` | Kiểm tra credential/phương thức/client, không retry vô hạn |
| `invalid_grant` | Điều tra điều kiện grant, hết hạn hoặc đã sử dụng; không lặp mù cùng dữ liệu |
| `429` hoặc `503` | Chỉ retry khi loại thao tác và tín hiệu cho phép; có backoff/budget |
| Lỗi `502/504` ở proxy | Chưa chứng minh backend chưa xử lý request |

Một proxy không biết đầy đủ trạng thái code/refresh token. Vì vậy, không bật retry tự động mọi POST tới token endpoint chỉ dựa trên mã HTTP.

Với flow không còn an toàn để tiếp tục, ứng dụng có thể cần bắt đầu lại một giao dịch đăng nhập theo cách được hỗ trợ thay vì gửi lại token/code cũ nhiều lần.

## 9. Mã giả cho quyết định retry

Mã giả sau mô tả ý định ở phía caller có quyền điều khiển chính sách; nó không phải một cấu hình nội bộ Keycloak:

```text
remaining_budget = request_deadline - now()

if operation_is_single_use_or_outcome_is_unknown:
    use_protocol_specific_recovery()
    stop

for each allowed_attempt:
    if remaining_budget_is_not_enough:
        stop_with_controlled_error()

    result = call_with_bounded_timeouts()

    if result.is_success:
        return result

    if not result.is_retryable_for_this_operation:
        stop_with_controlled_error()

    if shared_retry_budget_is_exhausted:
        stop_with_controlled_error()

    delay = bounded_backoff_with_jitter(result.retry_after)
    if delay_does_not_fit_deadline:
        stop_with_controlled_error()

    schedule_next_attempt(delay)
```

Quyết định “có thể retry” phải dựa trên cả lỗi và thao tác, không chỉ một danh sách status code. Tổng retry của nhiều instance cũng cần nằm trong khả năng phụ thuộc.

## 10. Ngăn một phụ thuộc chậm chiếm hết tài nguyên

LDAP, IdP, database và kho khóa có thể có năng lực/độ tin cậy khác nhau. Cần tránh một nhóm flow giữ toàn bộ connection hoặc công việc xử lý của hệ thống.

Các hướng có thể đánh giá theo khả năng được hỗ trợ:

- Giới hạn đồng thời/pool và thời gian chờ theo nhóm kết nối.
- Tách lịch sync, import và tác vụ quản trị lớn khỏi giờ cao điểm.
- Giới hạn tải từ những client hoặc nhóm công việc cụ thể tại tầng phù hợp.
- Phân tách workload/triển khai khi yêu cầu và mô hình dữ liệu cho phép.
- Tạm từ chối công việc mới khi phụ thuộc rõ ràng không đáp ứng được, theo cơ chế và ngữ nghĩa đã thiết kế.

Không giả định route quản trị riêng tự tạo CPU hoặc pool riêng bên trong Keycloak. Nếu cần khả năng vận hành độc lập trong overload, phải kiểm chứng tài nguyên và đường phụ thuộc thực tế.

Cũng không giả định server có một cấu hình “circuit breaker theo mọi IdP” dùng chung. Chỉ triển khai qua cơ chế được sản phẩm/nền tảng hỗ trợ và kiểm tra tác động tới giao thức.

## 11. Tái sử dụng token và phân tán lịch để giảm tải hợp lệ

Một dịch vụ xin access token mới cho mỗi API call có thể tạo tải không cần thiết. Khi kiến trúc cho phép, caller nên sử dụng token theo vòng đời và quyền của nó, rồi làm mới/cấp lại đúng lúc.

Cần giữ:

- Không dùng token sau khi hết điều kiện chấp nhận.
- Không chia sẻ token qua ranh giới quyền không phù hợp.
- Không kéo dài lifespan tùy ý chỉ để giảm request.
- Không log token khi cache/refresh thất bại.
- Có cách phối hợp để nhiều worker không cùng làm mới một credential ở cùng thời điểm nếu cơ chế yêu cầu.

Các job định kỳ nên có lịch và độ lệch phù hợp, tránh tất cả cùng xin token hoặc đồng bộ vào đầu phút/đầu giờ. Khi scale-out, cân nhắc burst cache lạnh và pool mới.

## 12. Load shedding phải trả lỗi có kiểm soát

Khi hết khả năng nhận thêm việc, từ chối sớm có thể bảo vệ request đang xử lý và giúp hệ thống phục hồi. Nhưng caller phải hiểu rằng request bị từ chối, không nhận một kết quả đăng nhập thành công giả.

Cần xác định:

- Tầng nào từ chối và mã/lỗi nào được sử dụng theo giao thức.
- Có cung cấp Retry-After phù hợp không.
- Client sẽ retry, bắt đầu lại flow hay hiển thị thông báo như thế nào.
- Log/metrics có phân biệt overload với sai credential không.
- Request đã được xử lý một phần hay chưa.

Không dùng trang HTML lỗi chung để thay mọi response JSON của token endpoint nếu điều đó làm client diễn giải sai. Tầng proxy cần giữ hợp đồng giao thức và không làm lộ thông tin nội bộ.

### Giảm chức năng phải giữ nguyên tính đúng của xác thực

Khi IdP hoặc introspection không truy cập được, không tự coi token là hợp lệ hoặc bỏ qua MFA. Nếu có chính sách tiếp tục hoạt động trong một phạm vi, nó phải dựa trên trạng thái đã được tin cậy và một thiết kế an ninh rõ ràng.

API xác thực JWT cục bộ có thể tiếp tục xử lý token còn hợp lệ theo chính sách hiện tại. Điều này khác với kéo dài `exp`, bỏ kiểm tra issuer hoặc chấp nhận chữ ký không xác minh được.

## 13. Health check và autoscaling không được tạo vòng phản hồi xấu

Liveness quá nhạy với lỗi database có thể làm mọi node restart cùng lúc. Khi khởi động lại, chúng mở pool, nạp cache và làm phụ thuộc đang lỗi nhận thêm tải.

Readiness cần phản ánh điều kiện phục vụ phù hợp, còn liveness cần phản ánh điều kiện nên restart theo thiết kế. Không dùng hai mục tiêu này như một phép kiểm tra giống nhau chỉ vì tiện cấu hình.

Autoscaling cũng cần giới hạn:

- Số replica tối đa phải phù hợp tổng pool/quota phụ thuộc.
- Tăng node không giải quyết request đang chờ một dependency bão hòa.
- Startup nhiều node có thể tạo thêm burst.
- Scale-down cần draining và xử lý request đang dở.
- Một đợt latency tăng không luôn là dấu hiệu thiếu CPU server.

Quan sát lỗi, hàng đợi và dependency cùng CPU/bộ nhớ trước khi quyết định tăng tải đồng thời.

## 14. Dấu hiệu và chỉ số cần theo dõi

| Nhóm | Bằng chứng có ích |
|---|---|
| Edge | Tỷ lệ từ chối, request đang mở, timeout, mã lỗi theo nhóm route |
| Keycloak | Tỷ lệ thành công/độ trễ theo flow, saturation và hàng đợi nếu được cung cấp |
| Database | Pool wait, connection count, thời gian giữ, lock và latency |
| LDAP/IdP | Tốc độ thao tác, timeout, rate-limit, connection và lỗi theo loại |
| Caller | Số lần thử trên một thao tác logic, thời gian tổng và lý do retry |
| Phục hồi | Thời gian hàng đợi giảm, lỗi trở về nền và thành công của flow mới |

Tách một thao tác logic khỏi các lần thử để thấy retry amplification. Nếu chỉ đếm request tổng, tải tăng có thể bị hiểu nhầm là nhu cầu người dùng tăng.

Không đưa username, token hoặc request body nhạy cảm vào nhãn metrics. Audit cần đủ để điều tra mà không tạo thêm kho credential.

## 15. Kiểm thử overload và phục hồi

Một kế hoạch thử có thể gồm:

| Tình huống | Điều cần chứng minh |
|---|---|
| Tăng tải dần tới giới hạn | Hành vi từ chối/hàng đợi rõ, không tăng vô hạn |
| Burst ngắn | Hấp thụ hoặc từ chối theo ngân sách, không làm sập mọi flow |
| LDAP/IdP chậm | Tài nguyên giữ lại có giới hạn và flow khác không bị ảnh hưởng ngoài mục tiêu |
| Database gần bão hòa | Không tăng pool/retry thành vòng phản hồi |
| Mất response token | Caller không replay tùy tiện code/refresh token |
| Client bỏ cuộc sớm | Hiểu công việc phía sau còn tồn tại bao lâu |
| Phụ thuộc phục hồi | Không có retry storm, hàng đợi được giải phóng trong giới hạn |
| Scale-out khi quá tải | Tổng connection/quota không vượt thiết kế |
| Scale-down/rollout | Draining không gây lượng retry bất thường |
| Request sai credential hàng loạt | Bị điều tiết nhưng không khóa oan/ảnh hưởng vô hạn người dùng hợp lệ |

Thực hiện trên môi trường và phụ thuộc được phép tạo tải. Với IdP/LDAP dùng chung, cần phối hợp giới hạn để bài kiểm thử không ảnh hưởng hệ thống khác ngoài phạm vi.

Đo cả tính đúng: không có đăng nhập sai, không bỏ kiểm tra token, không ghi trạng thái trái phép. Throughput cao hơn không có giá trị nếu đạt được bằng cách làm yếu xác thực.

## 16. Ví dụ lỗi dây chuyền trong giờ học

Một nền tảng có hàng nghìn người bắt đầu đăng nhập cùng thời điểm. LDAP phản hồi chậm, proxy chờ ngắn hơn timeout LDAP, còn ứng dụng tự thử lại nhiều lần.

Kết quả ban đầu:

- Nhiều request cũ vẫn chờ khi request mới đã tới.
- Queue tăng và các flow local cũng chậm vì tài nguyên chung.
- Autoscaling tạo thêm pool/kết nối LDAP.
- Khi LDAP trở lại, lượng retry đồng loạt làm nó tiếp tục quá tải.

Kế hoạch cải thiện được kiểm thử:

- Điều chỉnh ngân sách timeout theo các giai đoạn thực tế.
- Giới hạn queue/concurrency qua cơ chế được hỗ trợ.
- Giảm retry nhiều tầng, thêm backoff/budget tại caller phù hợp.
- Tính tổng pool theo replica tối đa và năng lực directory.
- Phân tán job đồng bộ và hoạt động cấp token định kỳ.
- Kiểm tra phục hồi, không chỉ thời điểm hệ thống bắt đầu từ chối.

Nhóm cũng kiểm thử token flow có tính dùng một lần để chắc rằng thay đổi proxy không tự replay POST khi response bị mất.

## 17. Tiêu chí hoàn thành

Một thiết kế điều tiết tải và timeout đủ cơ sở vận hành cần có bằng chứng rằng:

- Năng lực và ngân sách latency được xác định theo flow đại diện.
- Tốc độ, đồng thời, queue và pool có giới hạn phối hợp.
- Timeout không để các lớp giữ công việc vô ích ngoài ngân sách.
- Retry dựa trên lỗi cùng ngữ nghĩa thao tác, có giới hạn tổng.
- Một phụ thuộc chậm không chiếm tài nguyên vô hạn của toàn hệ thống.
- Từ chối overload giữ đúng hợp đồng giao thức và ý nghĩa an ninh.
- Probe/autoscaling không tạo restart hoặc retry storm.
- Hệ thống phục hồi về trạng thái ổn định sau khi nguyên nhân hết.

Điều tiết tải tốt giúp Keycloak biết khi nào nhận thêm việc, khi nào từ chối và khi nào thử lại. Giữ công việc trong giới hạn hữu ích là điều kiện để một lỗi phụ thuộc không lan thành sự cố của toàn bộ đường danh tính.