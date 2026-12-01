# Thiết kế suy giảm chức năng và phương án dự phòng có giới hạn rõ ràng

Khi một phụ thuộc bị chậm, mất kết nối hoặc quá tải, dịch vụ không phải lúc nào cũng có thể tiếp tục cung cấp đầy đủ mọi chức năng. Thiết kế chịu lỗi tốt xác định trước phần nào phải tiếp tục hoạt động, phần nào có thể giảm chất lượng, phần nào cần tạm dừng và giới hạn nào bảo vệ hệ thống trong thời gian sự cố. Nếu không có quy tắc rõ ràng, fallback có thể trả dữ liệu quá cũ, nhận thêm công việc vượt năng lực, bỏ qua kiểm soát bảo mật hoặc biến một sự cố cục bộ thành lỗi diện rộng.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, suy giảm chức năng có kiểm soát (graceful degradation) và phương án dự phòng (fallback) là một phần của bằng chứng sẵn sàng vận hành. Nhóm cần chứng minh rằng hành trình quan trọng vẫn được bảo vệ, hành vi khi thiếu phụ thuộc có thể dự đoán, mọi fallback có giới hạn về thời gian và tải, người trực biết khi nào kích hoạt hoặc tắt, và dữ liệu được đối soát khi hệ thống trở lại bình thường. Mục tiêu là duy trì giá trị thiết yếu cho người dùng mà không làm tăng rủi ro vượt quá mức đã chấp nhận.

## 1. Suy giảm chức năng và fallback là gì?

**Graceful degradation** là cách dịch vụ tiếp tục cung cấp một tập chức năng nhỏ hơn hoặc chất lượng thấp hơn khi một phần hệ thống không sẵn sàng. Nhóm xác định trước chức năng nào cần được bảo vệ, chức năng nào có thể bị giới hạn và cách thông báo trạng thái cho người dùng.

**Fallback** là phương án thay thế được chọn khi con đường xử lý bình thường không thể đáp ứng. Fallback có thể dùng dữ liệu cache, provider dự phòng, hàng đợi, chế độ chỉ đọc, kết quả đã tính trước hoặc từ chối sớm với thông báo rõ ràng. Fallback không nhất thiết phải tạo ra một kết quả tương đương hoàn toàn với xử lý bình thường.

Hai khái niệm này liên quan nhưng không đồng nhất. Graceful degradation mô tả hành vi tổng thể của dịch vụ khi một phần năng lực bị mất. Fallback là một cơ chế cụ thể được dùng để duy trì một phần hành vi đó.

Ví dụ, một trang thương mại điện tử có thể tiếp tục hiển thị danh mục sản phẩm và giỏ hàng khi dịch vụ gợi ý bị lỗi. Đây là suy giảm chức năng vì phần gợi ý bị tắt. Một dịch vụ đọc có thể dùng cache trong giới hạn tuổi dữ liệu đã được nghiệp vụ chấp nhận; đó là một fallback. Nếu hệ thống không thể xác nhận tồn kho hoặc kết quả thanh toán, nó có thể từ chối bước đặt hàng và hướng dẫn khách hàng thử lại sau. Từ chối có kiểm soát cũng là một cách bảo vệ dịch vụ.

Fallback không phải là cách che giấu lỗi bằng cách luôn trả HTTP 200 hoặc hiển thị thông báo thành công. Nếu công việc chưa được thực hiện, hệ thống phải thể hiện đúng trạng thái để người dùng và hệ thống gọi không hiểu nhầm.

## 2. Bắt đầu từ hành trình nghiệp vụ và chức năng cốt lõi

Không thể quyết định nên suy giảm phần nào nếu chưa biết dịch vụ cần bảo vệ kết quả gì. Hãy bắt đầu từ hành trình người dùng, consumer và kết quả nghiệp vụ.

Với mỗi hành trình quan trọng, mô tả:

- Người dùng hoặc hệ thống nào khởi tạo hành trình.
- Kết quả nào được xem là hoàn tất.
- Những bước nào bắt buộc để bảo đảm tính đúng đắn.
- Những bước nào cải thiện trải nghiệm nhưng có thể tạm bỏ.
- Dữ liệu nào phải mới, chính xác hoặc nhất quán.
- Điều gì xảy ra nếu kết quả không thể xác định.
- Mức gián đoạn hoặc trì hoãn nào có thể chấp nhận.

### Phân nhóm chức năng

Một cách thực tế là chia chức năng thành ba nhóm. Nhóm phải xác nhận phân loại với business owner và owner kỹ thuật, vì chức năng phụ có thể trở thành thiết yếu trong một số sản phẩm.

| Nhóm | Đặc điểm | Hành vi khi có sự cố |
|---|---|---|
| Cốt lõi (essential) | Trực tiếp tạo hoặc bảo vệ kết quả nghiệp vụ, dữ liệu hoặc nghĩa vụ quan trọng | Duy trì trong giới hạn an toàn; nếu không thể bảo đảm đúng đắn thì từ chối có kiểm soát |
| Có thể suy giảm (degradable) | Có ích cho trải nghiệm hoặc hiệu quả nhưng có thể giảm chất lượng/tạm trì hoãn | Dùng fallback đã phê duyệt, giới hạn thời gian, dữ liệu hoặc tải |
| Không thiết yếu (optional) | Không ảnh hưởng đến tính đúng đắn của giao dịch hoặc kết quả chính | Có thể tắt, giảm tần suất hoặc loại khỏi critical path |

Ví dụ với luồng đặt hàng:

| Chức năng | Phân nhóm minh họa | Lý do |
|---|---|---|
| Xác thực người dùng và kiểm tra quyền | Cốt lõi | Không được bỏ qua kiểm soát truy cập |
| Kiểm tra giá và điều kiện bán | Cốt lõi | Tránh ghi nhận giao dịch sai giá |
| Xác nhận tồn kho trước khi cam kết đơn | Cốt lõi trong mô hình bán hàng cần tồn kho chính xác | Dữ liệu cũ có thể tạo oversell |
| Xác nhận kết quả thanh toán | Cốt lõi | Không được giả định giao dịch thành công khi chưa biết kết quả |
| Hiển thị gợi ý sản phẩm | Không thiết yếu | Có thể tắt mà không làm sai đơn hàng |
| Hiển thị đánh giá sản phẩm | Có thể suy giảm | Có thể ẩn hoặc dùng dữ liệu cache nếu chính sách cho phép |
| Gửi email thông báo | Có thể trì hoãn | Có thể đưa vào queue sau khi giao dịch đã được ghi nhận |

Không phân loại chức năng chỉ dựa trên tên kỹ thuật. Notification thường là phần phụ, nhưng trong một số quy trình cảnh báo an toàn hoặc xác nhận bắt buộc, thông báo có thể là một phần của kết quả cốt lõi.

### Xác định mức dịch vụ trong chế độ suy giảm

Với mỗi hành trình, xác định kết quả tối thiểu cần bảo vệ. Có thể đặt mục tiêu riêng cho:

- Tính sẵn sàng của chức năng cốt lõi.
- Độ chính xác và độ mới của dữ liệu.
- Thời gian tối đa được phép trì hoãn.
- Tỷ lệ request được xử lý trong chế độ suy giảm.
- Phạm vi người dùng được phục vụ.
- Khả năng khôi phục về chế độ bình thường.

Không nên dùng một SLO tổng cho toàn bộ trải nghiệm nếu các chức năng có mức quan trọng khác nhau. Một trang vẫn tải được nhưng bước thanh toán thất bại không thể được xem là hành trình thành công chỉ vì HTTP availability cao.

## 3. Chọn loại fallback phù hợp

Fallback phải phù hợp với ngữ nghĩa của thao tác, tính chất dữ liệu và hậu quả nếu kết quả không chính xác. Không có một phương án thay thế nào an toàn cho mọi loại dependency.

| Loại fallback | Có thể phù hợp khi | Rủi ro cần giới hạn |
|---|---|---|
| Cache dữ liệu gần nhất | Chức năng đọc cho phép dữ liệu cũ trong một khoảng thời gian | Tuổi dữ liệu, invalidation, quyền truy cập và tính nhất quán |
| Read-only mode | Đọc dữ liệu vẫn an toàn nhưng ghi không thể xác nhận | Hiển thị rõ không thể ghi; không nhận thao tác ghi giả |
| Queue/deferred processing | Công việc có thể hoàn tất bất đồng bộ và được lưu bền vững | Queue capacity, tuổi message, thứ tự, duplicate và thời hạn xử lý |
| Provider dự phòng | Có nhà cung cấp thay thế tương thích và đủ năng lực | Credential, dữ liệu, quota, tính nhất quán và khả năng chuyển lại |
| Kết quả tính trước | Nội dung hoặc số liệu có thể được chuẩn bị trước | Thời điểm tạo, độ mới, phạm vi và thông báo dữ liệu cũ |
| Tắt tính năng tùy chọn | Tính năng không nằm trên critical path | Phụ thuộc ngầm, giao diện và consumer có giả định tính năng luôn tồn tại |
| Từ chối sớm (fail fast) | Không có kết quả thay thế an toàn | Thông báo, retry của client và nguy cơ tạo tải lặp |
| Chế độ giới hạn | Có thể phục vụ một phần tenant, vùng hoặc loại request | Công bằng, ưu tiên, giới hạn và tránh ảnh hưởng chéo |

### Cache và dữ liệu cũ

Cache có thể duy trì khả năng đọc khi dependency chậm hoặc mất kết nối. Tuy nhiên, cache cần chính sách rõ ràng:

- Loại dữ liệu nào được phép dùng bản cũ?
- Tuổi tối đa (maximum staleness) là bao nhiêu?
- Thời gian được phép ở chế độ stale tối đa là bao lâu?
- Dữ liệu nào cần kiểm tra quyền truy cập lại?
- Khi cache hết hạn mà origin vẫn lỗi, hệ thống sẽ từ chối hay tiếp tục phục vụ?
- Khi origin phục hồi, cách cập nhật và invalidation ra sao?

Độ mới dữ liệu là một phần của hợp đồng nghiệp vụ. Hiển thị thông tin mô tả sản phẩm cũ vài phút có thể chấp nhận; dùng số dư tài khoản hoặc tồn kho cũ để cam kết một giao dịch có thể không an toàn. Nếu dữ liệu không đủ mới để quyết định, hãy dừng thao tác cần độ chính xác thay vì âm thầm dùng cache.

### Read-only mode

Read-only mode hữu ích khi đọc vẫn có thể cung cấp giá trị nhưng ghi không thể bảo đảm được lưu bền vững hoặc nhất quán. Khi kích hoạt, cần:

- Chặn thao tác ghi ở tất cả các đường vào, không chỉ ẩn nút trên giao diện.
- Trả mã lỗi hoặc trạng thái rõ ràng cho API consumer.
- Không báo thành công khi chưa lưu được thay đổi.
- Giữ quyền đọc đúng theo policy hiện hành.
- Xác định dữ liệu đọc có thể stale hay không và hiển thị thời điểm cập nhật nếu cần.
- Có điều kiện thoát chế độ và xác minh trước khi mở ghi trở lại.

### Queue và xử lý trì hoãn

Queue phù hợp khi công việc có thể hoàn thành sau mà không làm sai hợp đồng. Chỉ đưa vào queue sau khi đã lưu bền vững ý định xử lý và trả về một trạng thái có nghĩa như accepted/pending. Cần xác định queue có giới hạn, thời gian lưu, tốc độ xử lý lại, dead-letter handling, idempotency và cách thông báo kết quả cuối.

Không dùng queue để nhận vô hạn công việc khi downstream đã mất khả năng phục vụ. Nếu hàng đợi đầy, từ chối có kiểm soát hoặc áp dụng chính sách ưu tiên đã công bố. Queue chỉ chuyển áp lực từ request path sang một nơi khác; nó không tự tạo thêm capacity.

### Provider dự phòng

Chuyển sang provider thứ hai chỉ an toàn khi hợp đồng, dữ liệu, quyền, quota và hành vi lỗi tương thích. Cần xác minh:

- Provider dự phòng có thể xử lý tải chuyển sang không?
- Credential và certificate đã sẵn sàng, có quyền tối thiểu chưa?
- Dữ liệu có đồng bộ hoặc có cách đối soát không?
- Có thể tránh xử lý trùng nếu request đã tới provider chính nhưng response bị mất không?
- Có giới hạn thời gian và điều kiện dừng chuyển đổi không?
- Chuyển lại provider chính có thể gây split-brain hoặc mất dữ liệu không?

Provider dự phòng chưa từng được thử không nên được xem là phương án phục hồi đã chứng minh.

## 4. Đặt giới hạn rõ ràng cho mọi fallback

Fallback không có giới hạn có thể tạo ra một chế độ lỗi kéo dài và khó kiểm soát. Mỗi phương án cần có phạm vi, điều kiện kích hoạt, giới hạn, owner và điều kiện thoát.

### Các loại giới hạn

| Giới hạn | Câu hỏi cần trả lời | Ví dụ cách quy định |
|---|---|---|
| Thời gian | Fallback được phép hoạt động tối đa bao lâu? | Hết thời hạn thì yêu cầu đánh giá lại hoặc chuyển sang fail-safe |
| Tuổi dữ liệu | Dữ liệu cũ tối đa bao nhiêu? | Chỉ dùng snapshot trong freshness window đã được nghiệp vụ duyệt |
| Tải | Bao nhiêu request hoặc công việc được nhận? | Giới hạn concurrency, request rate và queue capacity |
| Phạm vi | Ai hoặc vùng nào được sử dụng? | Chỉ bật cho một tenant, region hoặc nhóm request đã chọn |
| Loại thao tác | Những thao tác nào được phép? | Chỉ đọc; cấm tạo giao dịch hoặc thay đổi quyền |
| Số lần thử | Có thể retry bao nhiêu lần? | Retry budget theo request và dependency |
| Chi phí | Mức tiêu thụ tài nguyên hoặc chi phí dự phòng tối đa? | Giới hạn provider spend, worker và storage |
| Quyền | Fallback có giữ nguyên xác thực và phân quyền không? | Không bỏ qua authorization; secret/provider có scope giới hạn |
| Tính toàn vẹn | Làm sao chống ghi trùng hoặc mất dữ liệu? | Idempotency key, outbox, deduplication và reconciliation |
| Owner | Ai theo dõi và quyết định gia hạn/tắt? | On-call owner và service owner được chỉ định |

### Hồ sơ tối thiểu cho một fallback

Với mỗi fallback, ghi các trường:

1. **Trigger:** Tín hiệu hoặc sự kiện nào kích hoạt?
2. **Precondition:** Điều kiện nào phải đúng trước khi dùng?
3. **Allowed behavior:** Những chức năng và loại request nào được phép?
4. **Limits:** Thời gian, độ mới dữ liệu, tải, phạm vi và chi phí tối đa.
5. **Forbidden behavior:** Những thao tác không được thực hiện.
6. **Owner:** Ai chịu trách nhiệm giám sát và ra quyết định?
7. **Observability:** Metric, log, trace và cảnh báo nào cho biết fallback đang hoạt động?
8. **Exit criteria:** Điều kiện nào cho phép thoát hoặc buộc phải dừng?
9. **Recovery:** Cách đồng bộ, replay, đối soát và xử lý dữ liệu phát sinh.
10. **Evidence:** Kết quả kiểm thử hoặc diễn tập chứng minh hành vi.

Nếu thiếu giới hạn thời gian hoặc điều kiện thoát, fallback có thể trở thành chế độ vận hành thường trực mà không ai đánh giá lại rủi ro.

## 5. Quyết định fail-open hay fail-closed

Fail-open là tiếp tục cho phép một hành động khi một kiểm soát hoặc phụ thuộc không thể xác minh trạng thái. Fail-closed là từ chối hoặc dừng hành động khi không thể xác minh điều kiện cần thiết. Lựa chọn phải dựa trên hậu quả nghiệp vụ và bảo mật.

| Tình huống | Hướng xử lý thường phù hợp | Lý do |
|---|---|---|
| Không xác minh được quyền truy cập | Fail-closed | Không được cấp quyền chỉ vì identity provider lỗi |
| Không xác minh được kết quả thanh toán | Không báo thành công; giữ trạng thái chưa xác định và đối soát | Tránh giao dịch trùng hoặc ghi nhận sai |
| Dịch vụ gợi ý không hoạt động | Fail-open cho phần gợi ý bằng cách bỏ qua | Chức năng tùy chọn không cần chặn hành trình chính |
| Không lấy được ảnh đại diện | Hiển thị placeholder | Không ảnh hưởng tính đúng đắn |
| Không kiểm tra được tồn kho chính xác | Thường fail-closed cho cam kết đặt hàng, trừ khi có mô hình bán trước được phê duyệt | Tránh oversell |
| Không gửi được email sau khi đơn đã lưu | Queue và xử lý sau | Kết quả đơn hàng đã được ghi nhận độc lập |
| Không kiểm tra được policy bảo mật | Fail-closed | Không hạ thấp kiểm soát bảo mật để duy trì availability |

Fail-closed không có nghĩa toàn bộ dịch vụ phải ngừng. Có thể fail-closed cho một hành động nhạy cảm nhưng tiếp tục cung cấp phần đọc hoặc tính năng không phụ thuộc. Tương tự, fail-open cho một chức năng tùy chọn không có nghĩa bỏ qua xác thực, kiểm tra quyền hoặc validation.

Không được dùng fallback để vô hiệu hóa kiểm soát bảo mật, audit hoặc nghĩa vụ pháp lý. Nếu một chức năng bảo vệ không thể hoạt động, cần chọn hành vi an toàn đã được phê duyệt và chuyển cấp phù hợp.

## 6. Thiết kế thứ tự và điều kiện kích hoạt fallback

Kích hoạt fallback có thể dựa trên tín hiệu tự động, thao tác của người trực hoặc kết hợp cả hai. Tín hiệu cần phản ánh khả năng phục vụ và tác động, không chỉ dựa vào một lỗi đơn lẻ.

### Tín hiệu kích hoạt

- Tỷ lệ timeout hoặc lỗi của dependency vượt ngưỡng trong cửa sổ thời gian xác định.
- Latency p95/p99 vượt ngân sách của hành trình.
- Circuit breaker mở hoặc connection pool/concurrency đạt mức bão hòa.
- Queue age hoặc consumer lag vượt thời gian nghiệp vụ cho phép.
- Provider trả rate limit hoặc thông báo sự cố.
- Health/readiness check cho thấy một vùng hoặc replica không thể phục vụ.
- Người trực kích hoạt theo incident procedure khi có bằng chứng rõ.

Không nên kích hoạt fallback chỉ vì một request lỗi đơn lẻ. Cần kết hợp tỷ lệ lỗi, thời gian, phạm vi, trạng thái dependency và hành trình bị ảnh hưởng. Ngược lại, với tín hiệu có hậu quả nghiêm trọng như xác minh quyền thất bại, hành động bảo vệ có thể cần dừng ngay.

### Tránh chuyển trạng thái liên tục

Nếu hệ thống chuyển giữa normal và degraded mỗi khi metric dao động quanh một ngưỡng, người dùng có thể gặp hành vi không ổn định và dependency bị dồn tải khi bật lại. Dùng:

- Cửa sổ đánh giá đủ dài theo đặc tính lưu lượng.
- Ngưỡng vào và ngưỡng thoát khác nhau (hysteresis).
- Thời gian tối thiểu giữ trạng thái.
- Probe giới hạn trước khi mở lại.
- Rate ramp-up sau phục hồi.
- Quyền override có audit và thời hạn.

Hysteresis giúp hệ thống không đổi trạng thái liên tục quanh cùng một ngưỡng. Ví dụ, vào degraded khi tỷ lệ lỗi vượt ngưỡng A trong một cửa sổ; chỉ thoát khi tỷ lệ lỗi thấp hơn ngưỡng B trong nhiều cửa sổ liên tiếp, với B thấp hơn A.

### State machine tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: Trigger được xác nhận
    Degraded --> RecoveryCheck: Dependency phục hồi
    RecoveryCheck --> Degraded: Probe thất bại
    RecoveryCheck --> Normal: Probe đạt và tải tăng an toàn
    Degraded --> SafeStop: Fallback hết giới hạn hoặc không còn an toàn
    SafeStop --> RecoveryCheck: Owner cho phép kiểm tra phục hồi
    Normal --> [*]
~~~

State machine thực tế có thể có nhiều chế độ hơn, ví dụ read-only, queue-only, provider-secondary hoặc tenant-limited. Cần định nghĩa chuyển trạng thái hợp lệ, người có quyền kích hoạt, log sự kiện và hành vi nếu control plane không sẵn sàng.

## 7. Kết hợp fallback với các cơ chế chịu lỗi

Fallback nên hoạt động cùng timeout, retry, circuit breaker, bulkhead, rate limiting và load shedding. Nếu các cơ chế không thống nhất, chúng có thể tạo ra hành vi trái ngược.

| Cơ chế | Vai trò trong chế độ suy giảm | Giới hạn cần xác định |
|---|---|---|
| Timeout/deadline | Dừng chờ khi kết quả không thể đến đúng thời gian | Deadline tổng và timeout theo dependency |
| Retry/backoff | Thử lại lỗi tạm thời có kiểm soát | Số lần, jitter, retry budget và loại lỗi được retry |
| Circuit breaker | Ngừng gọi dependency đang lỗi | Ngưỡng mở, thời gian mở và half-open probe |
| Bulkhead | Giới hạn tài nguyên dành cho từng dependency/chức năng | Pool size, concurrency và hành vi khi đầy |
| Rate limiting | Giới hạn request vào fallback hoặc provider dự phòng | Rate theo tenant, caller và dependency |
| Load shedding | Bỏ hoặc từ chối công việc ít ưu tiên | Thứ tự ưu tiên và mã lỗi trả về |
| Bounded queue | Hạn chế công việc chờ xử lý | Capacity, TTL, overflow và DLQ |
| Cache | Duy trì đọc trong freshness window | TTL, maximum staleness và invalidation |
| Feature flag | Tắt tính năng tùy chọn hoặc chuyển chế độ | Ai bật/tắt, audit, thời hạn và phạm vi |

Ví dụ, khi Inventory API chậm, circuit breaker có thể ngăn gọi tiếp. Tuy nhiên, nếu fallback dùng cache tồn kho, phải có chính sách tuổi dữ liệu và chỉ áp dụng cho những hành trình cho phép. Nếu dữ liệu cache đã quá cũ, hệ thống phải dừng cam kết đơn thay vì tiếp tục dùng dữ liệu stale.

Không retry đồng thời ở client, gateway, service và provider nếu không có ngân sách tổng. Một fallback có thể làm giảm số request downstream, nhưng nếu client retry vô hạn thì áp lực vẫn quay trở lại.

## 8. Bảo vệ tính đúng đắn của dữ liệu và thao tác ghi

Fallback nguy hiểm nhất thường là fallback làm người dùng nghĩ một thao tác đã hoàn tất trong khi kết quả thực tế chưa được xác định. Với thao tác ghi, cần phân biệt:

- **Chưa gửi:** Có thể thử lại nếu request còn hợp lệ.
- **Đã gửi nhưng chưa biết kết quả:** Không gửi lại mù quáng; cần truy vấn trạng thái hoặc đối soát.
- **Đã được chấp nhận và lưu bền vững:** Có thể trả trạng thái pending nếu xử lý bất đồng bộ.
- **Đã hoàn tất:** Trả kết quả đã xác nhận.
- **Bị từ chối:** Trả lý do phù hợp và không tạo hiệu ứng phụ.

### Idempotency và deduplication

Idempotency key giúp nhiều lần gửi cùng một yêu cầu được xử lý như một thao tác logic, tránh tạo nhiều giao dịch khi client retry hoặc response bị mất. Key cần có phạm vi, thời gian lưu, quy tắc trùng và liên kết với kết quả đã ghi nhận.

Không tái sử dụng cùng một idempotency key cho hai thao tác nghiệp vụ khác nhau. Cũng không được xóa key quá sớm nếu client có thể retry trong khoảng thời gian dài hơn.

### Outbox và xử lý bất đồng bộ

Nếu giao dịch nghiệp vụ cần phát sự kiện nhưng broker tạm thời lỗi, transactional outbox có thể lưu sự kiện cùng transaction với dữ liệu nghiệp vụ. Publisher phát lại khi broker phục hồi. Consumer vẫn cần idempotency vì message có thể được giao nhiều lần.

Hãy giới hạn số bản ghi chờ, tuổi tối đa, tốc độ replay và hành vi khi storage gần đầy. Đặt cảnh báo khi oldest event age vượt thời hạn nghiệp vụ. Nếu không thể lưu bền vững ý định xử lý, không trả accepted/pending.

### Reconciliation sau fallback

Khi dependency trở lại, nhóm phải xác định các giao dịch hoặc trạng thái chưa rõ và đối chiếu nguồn có thẩm quyền. Reconciliation có thể:

- Truy vấn trạng thái giao dịch từ provider.
- So sánh bản ghi outbox với message đã phát.
- Phát hiện và xử lý duplicate.
- Đồng bộ trạng thái tồn kho hoặc đơn hàng.
- Đưa message lỗi vào dead-letter để xử lý thủ công có kiểm soát.
- Thông báo cho người dùng khi kết quả cuối khác trạng thái tạm thời.

Không mở lại mọi thao tác ghi trước khi hoàn thành các kiểm tra cần thiết cho tính toàn vẹn.

## 9. Phục hồi và thoát chế độ suy giảm

Dependency khỏe trở lại không đồng nghĩa dịch vụ có thể lập tức quay về bình thường. Có thể còn backlog, dữ liệu stale, request đang dở, retry đang chờ hoặc trạng thái provider chưa đồng bộ.

### Điều kiện thoát

Xác định điều kiện theo từng fallback:

- Dependency đáp ứng health và latency trong nhiều cửa sổ kiểm tra.
- Circuit breaker cho phép probe thành công.
- Capacity còn lại đủ để nhận lưu lượng dự kiến.
- Queue/backlog nằm trong giới hạn và có kế hoạch xử lý.
- Dữ liệu cần dùng đã được cập nhật hoặc có thể xác định freshness.
- Giao dịch chưa rõ đã được đối soát.
- Người trực hoặc owner xác nhận không còn điều kiện dừng.

### Phục hồi theo từng bước

1. Kiểm tra dependency và đường kết nối.
2. Cho phép một lượng probe hoặc request nhỏ.
3. Xác nhận lỗi, latency và tài nguyên không tăng bất thường.
4. Mở lại một phần lưu lượng theo rate limit.
5. Xử lý backlog theo tốc độ không gây quá tải downstream.
6. Cập nhật cache hoặc dữ liệu đã stale.
7. Đối soát giao dịch và trạng thái chưa xác định.
8. Chuyển về normal, tắt fallback và thông báo cho nhóm liên quan.
9. Theo dõi thêm để phát hiện lỗi tái diễn.

Nếu trong quá trình phục hồi metric xấu đi, quay lại degraded hoặc safe-stop theo state machine. Không cố hoàn tất failback chỉ vì sự cố đã được đánh dấu resolved ở nhà cung cấp.

## 10. Ví dụ: suy giảm có kiểm soát trong luồng đặt hàng

Một cửa hàng trực tuyến có các thành phần: Catalog API, Recommendation API, Inventory API, Order API, Payment Provider và Notification Service.

**Khi Recommendation API lỗi:** Recommendation không nằm trên critical path. Hệ thống tắt vùng gợi ý, hiển thị danh mục và tiếp tục cho khách đặt hàng. Fallback có giới hạn thời gian và không gọi lại recommendation trên từng request trong khi circuit đang mở.

**Khi Notification Service lỗi:** Đơn hàng vẫn có thể được ghi nhận nếu các bước cốt lõi hoàn tất. Sự kiện thông báo được lưu bền vững trong outbox/queue. Queue có capacity và tuổi tối đa; nếu đạt giới hạn, hệ thống cảnh báo và áp dụng chính sách từ chối hoặc giảm nhận công việc phù hợp. Khi notification phục hồi, consumer phát lại có giới hạn tốc độ và chống gửi trùng.

**Khi Inventory API chậm:** Nhóm đánh giá liệu dữ liệu tồn kho cache có đủ mới cho hành trình hay không. Nếu nghiệp vụ cho phép một freshness window, hệ thống có thể dùng dữ liệu trong giới hạn đó và giới hạn số đơn. Khi dữ liệu quá cũ, không xác nhận đơn mới. Với mặt hàng cần tồn kho chính xác, fail-closed cho thao tác cam kết đơn.

**Khi Payment Provider timeout:** Không coi timeout là thất bại hoặc thành công chắc chắn. Order API giữ trạng thái payment-pending/unknown, dùng idempotency key và truy vấn trạng thái provider. Không gửi giao dịch mới cho đến khi kết quả được xác định. Nếu provider dự phòng được sử dụng, phải có cơ chế tránh cùng một giao dịch được xử lý ở cả hai nơi.

| Sự cố | Hành vi degraded | Giới hạn chính | Điều kiện phục hồi |
|---|---|---|---|
| Recommendation lỗi | Tắt gợi ý, giữ catalog và checkout | Không gọi lại liên tục; thời hạn fallback được theo dõi | Probe thành công và tỷ lệ lỗi ổn định |
| Notification lỗi | Queue thông báo | Queue capacity, message age, replay rate và deduplication | Consumer khỏe, backlog giảm an toàn |
| Inventory chậm | Cache có giới hạn hoặc dừng cam kết đơn | Maximum staleness, số đơn/tenant và thời gian degraded | Dữ liệu được làm mới, kiểm tra tồn kho thành công |
| Payment timeout | Giữ trạng thái chưa xác định, đối soát | Không retry giao dịch mù quáng; idempotency | Provider xác nhận trạng thái và reconciliation hoàn tất |

Ví dụ này cho thấy fallback khác nhau theo ngữ nghĩa. Một chức năng gợi ý có thể bị tắt hoàn toàn; thông báo có thể trì hoãn; tồn kho có thể cần freshness window; thanh toán cần bảo vệ trạng thái giao dịch. Dùng cùng một chính sách “retry hoặc cache” cho cả bốn sẽ tạo ra rủi ro dữ liệu và nghiệp vụ.

## 11. Mẫu chính sách fallback có giới hạn

Mẫu dưới đây minh họa cách mô tả một fallback để nhóm phát triển, reviewer và người trực cùng hiểu hành vi. Các giá trị thời gian, số lượng và ngưỡng phải được xác định từ dữ liệu thực tế, SLO, capacity và chấp thuận nghiệp vụ; không sao chép nguyên mẫu vào production.

~~~yaml
fallback_policy:
  service: "Order API"
  dependency: "Inventory API"
  normal_behavior: "Xác nhận tồn kho trực tiếp trước khi cam kết đơn"
  fallback:
    name: "bounded_inventory_read"
    mode: "degraded"
    trigger:
      signals:
        - "dependency_timeout_rate"
        - "dependency_latency"
      evaluation_window: "[approved window]"
      activation_owner: "Application on-call"
    allowed:
      operations:
        - "Đọc thông tin tồn kho để hiển thị"
      data_source: "Inventory cache"
      maximum_data_age: "[business-approved freshness limit]"
    limits:
      maximum_duration: "[approved duration]"
      maximum_request_rate: "[tested rate]"
      maximum_concurrency: "[tested concurrency]"
      scope: "[approved tenant or product scope]"
    forbidden:
      - "Cam kết đơn bằng dữ liệu quá hạn"
      - "Bỏ qua authorization"
      - "Retry không giới hạn"
    exit:
      conditions:
        - "Inventory latency và error rate ổn định"
        - "Cache được làm mới"
      recovery:
        - "Probe giới hạn"
        - "Ramp up traffic"
        - "Đối soát đơn ở trạng thái chưa xác định"
    observability:
      metrics:
        - "fallback_active"
        - "fallback_duration"
        - "cache_age"
        - "rejected_order_attempts"
      alert_owner: "Application on-call"
    approval:
      service_owner: "[role]"
      business_owner: "[role]"
      reviewer: "[role]"
~~~

Một chính sách fallback cần được lưu cùng cấu hình và quy trình vận hành phù hợp. Nếu trigger được tự động hóa, phải có cơ chế audit chuyển trạng thái và bảo vệ khỏi thay đổi trái phép. Nếu cần người trực kích hoạt, runbook phải nêu quyền, bước xác minh và cách tắt.

## 12. Quan sát và cảnh báo khi fallback hoạt động

Nhóm vận hành phải biết dịch vụ đang ở normal hay degraded, fallback nào đang hoạt động, đã kéo dài bao lâu và còn bao nhiêu capacity trong giới hạn.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Fallback active state | Fallback nào đang bật và phạm vi áp dụng |
| Fallback activation count | Tần suất kích hoạt theo dependency hoặc hành trình |
| Fallback duration | Thời gian duy trì chế độ suy giảm |
| Fallback request rate | Số request được xử lý qua fallback |
| Rejected/deferred count | Số request bị từ chối hoặc trì hoãn |
| Cache age / stale response ratio | Tuổi dữ liệu và tỷ lệ response dùng dữ liệu cũ |
| Queue depth / oldest message age | Backlog và thời gian chờ |
| Retry count / circuit state | Mức retry và trạng thái circuit breaker |
| Reconciliation backlog | Giao dịch hoặc trạng thái chưa được đối soát |
| Recovery ramp rate | Tốc độ mở lại lưu lượng |

Dashboard nên kết hợp tín hiệu kỹ thuật với kết quả hành trình. Ví dụ, fallback tồn kho có thể giúp API tiếp tục trả lời nhưng tỷ lệ đơn bị từ chối tăng; fallback notification có thể giữ đơn hàng hoạt động nhưng tuổi queue vượt thời hạn người dùng chấp nhận.

Thiết kế cảnh báo theo hành động:

- Cảnh báo khi fallback được kích hoạt hoặc chuyển sang phạm vi rộng hơn.
- Cảnh báo trước khi fallback chạm giới hạn thời gian, cache age hoặc queue capacity.
- Cảnh báo khi retry/circuit/queue cho thấy sự cố đang lan rộng.
- Cảnh báo khi điều kiện thoát đã đạt nhưng fallback vẫn kéo dài.
- Cảnh báo khi reconciliation backlog hoặc duplicate tăng.

Không chỉ cảnh báo rằng fallback đã bật. Người trực cần biết chức năng nào bị ảnh hưởng, giới hạn còn lại, owner, runbook và hành động tiếp theo.

## 13. Kiểm thử fallback và diễn tập chế độ suy giảm

Fallback cần được kiểm chứng trong tình huống tương ứng với cách nó được kích hoạt. Unit test có thể xác nhận nhánh code nhưng không chứng minh toàn bộ hệ thống xử lý đúng khi dependency chậm, circuit mở, cache hết hạn hoặc queue đầy.

### Các loại kiểm thử

| Kiểm thử | Mục tiêu | Kết quả cần quan sát |
|---|---|---|
| Dependency timeout | Xác nhận deadline và fallback kích hoạt | Request không giữ tài nguyên vô hạn; hành vi đúng hợp đồng |
| Dependency unavailable | Kiểm tra fail-fast/circuit breaker | Không retry storm; người dùng nhận trạng thái rõ |
| Cache stale/expired | Kiểm tra freshness boundary | Dữ liệu quá hạn không được dùng cho thao tác cấm |
| Queue full | Kiểm tra overflow policy | Hệ thống từ chối/giảm nhận có kiểm soát, không mất âm thầm |
| Provider failover | Kiểm tra chuyển provider và chuyển lại | Không giao dịch trùng, đủ capacity và dữ liệu đúng |
| Read-only mode | Xác minh mọi đường ghi bị chặn | API/UI không báo thành công giả |
| Recovery/ramp-up | Kiểm tra thoát degraded | Không tạo retry storm hoặc quá tải sau phục hồi |
| Reconciliation | Kiểm tra trạng thái chưa rõ và duplicate | Dữ liệu cuối cùng nhất quán, có audit |

### Thiết kế bài diễn tập

1. Chọn hành trình và dependency có rủi ro cần kiểm chứng.
2. Viết giả thuyết: khi thành phần X chậm/mất kết nối, chức năng Y phải chuyển sang chế độ Z.
3. Xác định môi trường, phạm vi, thời gian, owner và người giám sát.
4. Đặt tiêu chí thành công, ngưỡng dừng và phương án rollback.
5. Kích hoạt lỗi có kiểm soát hoặc dùng fault injection trong môi trường phù hợp.
6. Quan sát metric, log, trace, cảnh báo và trải nghiệm người dùng.
7. Kiểm tra giới hạn fallback, điều kiện thoát và quá trình phục hồi.
8. Ghi kết quả, sai lệch, owner khắc phục và thời hạn.

Không thực hiện thử nghiệm gây ảnh hưởng rộng trong production nếu chưa có phê duyệt và guardrail phù hợp. Bắt đầu ở môi trường đại diện; chỉ thử production khi tổ chức có thể giới hạn tác động và dừng ngay khi điều kiện an toàn bị vi phạm.

## 14. Runbook cho người trực

Runbook cần chỉ rõ cách xác nhận trạng thái, kích hoạt hoặc tắt fallback, theo dõi giới hạn và phục hồi dữ liệu.

### Khi kích hoạt

- Xác nhận triệu chứng bằng SLI và metric dependency.
- Xác định hành trình, tenant, region và chức năng bị ảnh hưởng.
- Kiểm tra trigger và điều kiện cho phép fallback.
- Kích hoạt bằng cơ chế tự động hoặc quyền được phê duyệt.
- Xác nhận trạng thái fallback và phạm vi thực tế.
- Kiểm tra metric giới hạn: thời gian, cache age, queue, request rate và concurrency.
- Thông báo cho business owner/support nếu hành vi người dùng thay đổi.

### Khi fallback kéo dài

- Theo dõi thời gian còn lại trước khi chạm maximum duration.
- Kiểm tra dữ liệu stale, backlog và capacity.
- Đánh giá có cần thu hẹp phạm vi hoặc chuyển sang safe-stop không.
- Escalate đến service owner hoặc business owner khi cần gia hạn hoặc thay đổi hành vi.
- Ghi quyết định, người chấp nhận rủi ro và thời hạn mới nếu chính sách cho phép.

### Khi phục hồi

- Kiểm tra dependency qua probe.
- Xác nhận capacity và health của thành phần liên quan.
- Mở lưu lượng từng bước.
- Làm mới cache, xử lý queue và reconciliation theo thứ tự.
- Xác minh không có giao dịch trùng hoặc mất dữ liệu.
- Tắt fallback, ghi thời điểm và người thực hiện.
- Theo dõi lỗi tái diễn và đóng incident theo quy trình.

Người trực không nên tự kéo dài fallback vượt giới hạn chỉ vì hệ thống vẫn đang phục vụ. Nếu giới hạn đã hết, cần chuyển sang hành vi an toàn hoặc xin quyết định gia hạn đúng thẩm quyền.

## 15. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh fallback có mục tiêu rõ, không vi phạm hợp đồng nghiệp vụ, có giới hạn và đã được thử. Một tài liệu nói “có cache khi API lỗi” chưa đủ nếu không nêu dữ liệu nào, stale bao lâu và điều gì xảy ra sau khi cache hết hạn.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Critical journey | Hành trình, chức năng cốt lõi/tùy chọn và owner | Phần nào phải được bảo vệ khi suy giảm? |
| Fallback inventory | Danh sách fallback, dependency và failure mode | Mỗi sự cố có hành vi dự phòng đã xác định không? |
| Data correctness | Freshness, consistency, idempotency và reconciliation | Fallback có thể tạo kết quả sai hoặc duplicate không? |
| Limits | TTL, maximum duration, rate, concurrency, queue capacity và scope | Fallback có điểm dừng rõ ràng không? |
| Security | Authorization, audit, secret và policy trong degraded mode | Có kiểm soát nào bị bỏ qua khi dependency lỗi không? |
| Activation | Trigger, threshold, hysteresis và quyền override | Khi nào fallback bật/tắt và ai có quyền? |
| Observability | Dashboard, alert, fallback state và runbook link | Người trực có biết fallback đang hoạt động và còn giới hạn nào? |
| Recovery | Probe, ramp-up, backlog, cache refresh và reconciliation | Có thể quay về normal mà không tạo lỗi thứ cấp không? |
| Testing | Fault injection, queue-full, stale-cache, failover và recovery test | Hành vi thực tế có khớp thiết kế không? |
| Ownership | Service owner, business owner, on-call và risk approver | Ai chịu trách nhiệm khi fallback kéo dài hoặc chạm giới hạn? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao, cần chứng minh:

- Chức năng cốt lõi, có thể suy giảm và tùy chọn được phân loại theo hành trình.
- Mỗi fallback có trigger, precondition, allowed/forbidden behavior và owner.
- Mỗi fallback có giới hạn thời gian, dữ liệu, tải, phạm vi và quyền phù hợp.
- Không dùng dữ liệu stale cho thao tác cần độ chính xác hiện thời nếu chưa được phê duyệt.
- Thao tác ghi có idempotency, trạng thái chưa xác định và reconciliation phù hợp.
- Fallback không bỏ qua authentication, authorization, audit hoặc kiểm soát bắt buộc.
- Có metric và cảnh báo về trạng thái, thời gian, giới hạn và kết quả fallback.
- Có điều kiện thoát, probe, ramp-up và quy trình phục hồi.
- Các kịch bản lỗi quan trọng đã được kiểm thử hoặc diễn tập.
- Runbook, quyền kích hoạt/tắt, owner và escalation đã được bàn giao.
- Rủi ro tồn dư và ngoại lệ có người chấp nhận đúng thẩm quyền.

Nếu fallback chưa được thử hoặc không có giới hạn rõ ràng, hãy ghi đó là khoảng trống readiness. Không xem một nhánh code chưa chạy trong sự cố là bằng chứng về khả năng chịu lỗi.

## 16. Những sai lầm thường gặp

**Fallback luôn trả thành công.** Điều này che giấu trạng thái chưa xác định và có thể làm consumer thực hiện bước tiếp theo sai. Trả trạng thái pending hoặc lỗi có thể xử lý khi chưa có kết quả xác nhận.

**Dùng cache cho mọi thao tác.** Dữ liệu cũ có thể phù hợp với nội dung tham khảo nhưng không phù hợp với số dư, tồn kho hoặc quyền truy cập. Đặt freshness limit theo ngữ nghĩa dữ liệu.

**Queue không giới hạn.** Queue chỉ trì hoãn áp lực và có thể làm cạn storage. Đặt capacity, TTL, overflow policy, oldest-message alert và replay rate.

**Không giới hạn thời gian degraded.** Fallback kéo dài có thể làm dữ liệu cũ, chi phí tăng hoặc rủi ro tích lũy. Đặt maximum duration và người quyết định khi cần gia hạn.

**Tự động chuyển provider nhưng không đối soát.** Request có thể đã tới provider chính trước khi timeout. Dùng idempotency và kiểm tra trạng thái trước khi gửi lại.

**Bỏ qua kiểm soát bảo mật để giữ availability.** Không fail-open cho authorization hoặc policy bắt buộc. Chọn hành vi an toàn và giới hạn chức năng.

**Không có kế hoạch thoát fallback.** Dependency khỏe lại nhưng queue, cache và trạng thái giao dịch vẫn chưa được xử lý. Định nghĩa recovery criteria và thứ tự phục hồi.

**Không theo dõi fallback như một trạng thái riêng.** Người trực không biết dịch vụ đã suy giảm hoặc đã gần chạm giới hạn. Tạo metric, dashboard, alert và runbook link.

**Không phân biệt fallback đã thử với fallback mới được thiết kế.** Chỉ ghi nhận đã kiểm chứng khi có kết quả thử nghiệm đúng phạm vi và phiên bản.

## 17. Checklist kết thúc đánh giá

Trước khi ORR xác nhận thiết kế suy giảm chức năng và fallback sẵn sàng, hãy kiểm tra:

- Hành trình quan trọng và kết quả tối thiểu cần bảo vệ đã rõ.
- Chức năng được phân loại theo mức quan trọng và tác động nghiệp vụ.
- Mỗi failure mode có hành vi degraded/fallback hoặc quyết định fail-safe rõ ràng.
- Fallback có giới hạn thời gian, tuổi dữ liệu, tải, concurrency, queue, phạm vi và chi phí phù hợp.
- Fail-open/fail-closed được chọn theo hậu quả; không bỏ qua bảo mật hoặc quyền truy cập.
- Cache, queue và provider dự phòng giữ đúng ngữ nghĩa dữ liệu và giao dịch.
- Thao tác ghi xử lý an toàn trạng thái chưa xác định, retry và duplicate.
- Trigger, hysteresis, quyền override và điều kiện thoát được xác định.
- Dashboard/cảnh báo thể hiện fallback state, thời gian hoạt động và giới hạn còn lại.
- Runbook có bước kích hoạt, theo dõi, escalation, phục hồi và reconciliation.
- Kịch bản timeout, unavailable, stale data, queue full và recovery đã được kiểm thử theo rủi ro.
- Owner và người chấp nhận rủi ro đã được xác định; ngoại lệ có thời hạn.

Thiết kế suy giảm tốt không cố giữ mọi chức năng bằng mọi giá. Nó bảo vệ kết quả cốt lõi, giảm hoặc tạm dừng phần có thể trì hoãn, giới hạn rõ ràng mọi phương án dự phòng và khôi phục theo thứ tự có kiểm soát. Khi các hành vi này được kiểm thử, quan sát và giao cho đúng owner, dịch vụ có thể tiếp tục cung cấp giá trị trong lúc sự cố mà không che giấu trạng thái hay tạo thêm rủi ro cho production.
