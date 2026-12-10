# Dependency bắt buộc và dependency có thể suy giảm

Một luồng nghiệp vụ thường gọi nhiều dịch vụ, cơ sở dữ liệu, nhà cung cấp bên ngoài và hệ thống xử lý nền. Khi một dependency gặp sự cố, có luồng phải dừng vì không thể tiếp tục an toàn; có luồng vẫn có thể hoàn thành bằng dữ liệu đã lưu, chức năng thay thế hoặc kết quả tạm thời. Phân biệt hai nhóm này giúp thiết kế khả năng chịu lỗi, giới hạn phạm vi ảnh hưởng và đặt tiêu chí kiểm thử độ tin cậy phù hợp.

**Dependency bắt buộc** là dependency mà kết quả của nó cần có để nghiệp vụ hiện tại tiếp tục đúng theo hợp đồng. Nếu dependency không đáp ứng, hệ thống phải từ chối, tạm hoãn hoặc chuyển sang trạng thái chưa xác định một cách an toàn. **Dependency có thể suy giảm** là dependency mà chức năng phụ thuộc có thể tạm thời bị bỏ qua, trì hoãn hoặc thay thế mà vẫn giữ được kết quả cốt lõi và các bất biến nghiệp vụ.

Phân loại này phụ thuộc vào từng hành trình người dùng và từng thao tác. Một dịch vụ gửi thông báo có thể là tùy chọn đối với việc tạo đơn hàng, nhưng lại là bắt buộc đối với thao tác gửi mã xác thực. Một cache có thể giúp đọc nhanh hơn nhưng không phải nguồn dữ liệu chuẩn; tuy nhiên, nếu nghiệp vụ yêu cầu dữ liệu mới tuyệt đối, không thể dùng cache cũ làm fallback. Vì vậy, không nên gắn nhãn bắt buộc hoặc tùy chọn cho một hệ thống một cách chung chung.

Trong kiểm thử độ tin cậy, nhóm cần lập bản đồ dependency theo từng luồng, xác định hành vi khi dependency lỗi, kiểm tra fallback và degraded mode, rồi chứng minh dữ liệu vẫn đúng sau khi phục hồi. Bài học này tập trung vào cách phân loại dependency, thiết kế hành vi suy giảm có kiểm soát và xây dựng kịch bản kiểm thử tương ứng.

## 1. Dependency trong một luồng nghiệp vụ

Dependency là thành phần hoặc dịch vụ mà một bước nghiệp vụ cần tương tác để tạo ra kết quả. Có thể là:

- Dịch vụ nội bộ qua API hoặc RPC.
- Cơ sở dữ liệu, cache, object storage hoặc search index.
- Message broker, stream platform hoặc hệ thống xử lý nền.
- Nhà cung cấp bên ngoài như cổng thanh toán, dịch vụ định danh hoặc bản đồ.
- Hạ tầng dùng chung như DNS, mạng, secret store, identity provider và cấu hình.

Ví dụ, luồng mua hàng có thể gồm các bước:

~~~mermaid
flowchart LR
    U[Người dùng] --> C[Checkout]
    C --> I[Dịch vụ tồn kho]
    C --> P[Cổng thanh toán]
    C --> D[(Database đơn hàng)]
    D --> O[Outbox]
    O --> Q[Message broker]
    Q --> N[Thông báo]
    C --> R[Recommendation]
    C --> A[Analytics]
~~~

Trong ví dụ này, tồn kho, thanh toán và database đơn hàng thường nằm trên đường đi của kết quả đặt hàng. Recommendation và analytics có thể được bỏ qua hoặc xử lý sau. Thông báo có thể được phát bất đồng bộ sau khi đơn hàng đã commit. Tuy nhiên, cách phân loại cuối cùng phải dựa trên hợp đồng nghiệp vụ: nếu đơn hàng chỉ được xem là hoàn tất khi khách hàng nhận được xác nhận qua một kênh bắt buộc, vai trò của thông báo cần được đánh giá lại.

Một dependency có thể bắt buộc ở một bước nhưng không bắt buộc ở bước khác. Ví dụ:

| Dependency | Thao tác A | Thao tác B | Lý do |
|---|---|---|---|
| Dịch vụ tồn kho | Bắt buộc khi xác nhận đơn hàng | Có thể không cần khi xem lịch sử đơn hàng | Xác nhận đơn mới cần kiểm tra khả năng cung ứng; xem lịch sử dùng dữ liệu đã lưu |
| Cổng thanh toán | Bắt buộc khi thu tiền trực tuyến | Không cần khi xem hóa đơn đã thanh toán | Chỉ luồng tạo thanh toán mới cần nhà cung cấp |
| Recommendation | Có thể suy giảm khi xem sản phẩm | Không ảnh hưởng khi tra cứu đơn hàng | Gợi ý không quyết định kết quả nghiệp vụ cốt lõi |
| Dịch vụ thông báo | Có thể trì hoãn sau khi tạo đơn | Bắt buộc nếu thao tác là gửi mã xác minh | Vai trò phụ thuộc thay đổi theo mục tiêu |
| Cache | Có thể bỏ qua nếu database đáp ứng tải | Có thể không dùng cho dữ liệu cần đọc sau ghi ngay lập tức | Độ mới và khả năng chịu tải quyết định fallback |

## 2. Phân biệt dependency bắt buộc và dependency có thể suy giảm

### 2.1. Dependency bắt buộc

Một dependency là bắt buộc đối với thao tác khi thiếu kết quả của nó có thể khiến hệ thống:

- Vi phạm bất biến nghiệp vụ hoặc quy tắc pháp lý.
- Tạo ra trạng thái sai, không thể đối soát hoặc khó hoàn tác.
- Xác nhận với người dùng một kết quả chưa thực sự xảy ra.
- Tiếp tục xử lý dựa trên dữ liệu không đủ mới hoặc không đáng tin cậy.
- Vượt qua ranh giới bảo mật hoặc quyền hạn đã cam kết.

Ví dụ, dịch vụ thanh toán là bắt buộc khi hệ thống phải xác nhận đã thu tiền trước khi phát hành hàng hóa. Nếu nhà cung cấp không phản hồi và trạng thái giao dịch chưa rõ, checkout không được tự kết luận thanh toán thất bại rồi gửi một khoản thu mới. Hệ thống nên giữ trạng thái chờ xác minh, tra cứu bằng mã giao dịch hoặc idempotency key và chỉ tiếp tục khi có kết quả đáng tin cậy.

Khi dependency bắt buộc không hoạt động, hành vi đúng có thể là từ chối nhanh, trả trạng thái đang xử lý, hoặc đưa giao dịch vào quy trình đối soát. Mục tiêu là giữ đúng dữ liệu và hợp đồng, kể cả khi chức năng tạm thời không khả dụng.

### 2.2. Dependency có thể suy giảm

Dependency có thể suy giảm khi chức năng của nó không quyết định tính đúng đắn của nghiệp vụ cốt lõi và hệ thống có thể:

- Bỏ qua chức năng phụ mà không ảnh hưởng dữ liệu chính.
- Dùng dữ liệu cache hoặc bản sao trong giới hạn độ mới đã cho phép.
- Trả kết quả tối thiểu hoặc một phần có thông báo rõ ràng.
- Ghi nhận công việc để xử lý bất đồng bộ sau.
- Chuyển sang một nhà cung cấp hoặc nguồn dữ liệu dự phòng đã được xác minh.

Ví dụ, recommendation bị lỗi không nhất thiết phải chặn trang sản phẩm. Trang có thể hiển thị thông tin sản phẩm chính và bỏ phần gợi ý. Analytics có thể tạm ngừng nhận sự kiện nếu sự kiện được ghi vào outbox hoặc hàng đợi bền vững để gửi lại sau.

Suy giảm không đồng nghĩa với bỏ qua mọi lỗi. Hệ thống vẫn phải giới hạn thời gian chờ, bảo vệ tài nguyên, thông báo đúng trạng thái và ghi nhận dữ liệu cần xử lý lại.

### 2.3. Bảng quyết định

| Câu hỏi | Nếu câu trả lời là “có” | Hướng phân loại |
|---|---|---|
| Không có kết quả dependency có thể làm sai trạng thái nghiệp vụ? | Có | Bắt buộc hoặc cần trạng thái chờ xác minh |
| Có nguồn dữ liệu thay thế đã được kiểm chứng và đủ mới? | Có | Có thể suy giảm theo điều kiện |
| Chức năng có thể bỏ qua mà người dùng vẫn hoàn tất mục tiêu chính? | Có | Có thể suy giảm |
| Có thể xử lý sau mà không mất sự kiện? | Có | Có thể bất đồng bộ nếu dữ liệu được lưu bền vững |
| Bỏ qua dependency có thể mở quyền truy cập hoặc bỏ qua kiểm tra bảo mật? | Có | Không được fail-open; phải giữ kiểm soát |
| Hệ thống không thể xác định side effect đã xảy ra hay chưa? | Có | Giữ trạng thái chưa xác định và đối soát |

Không dùng một câu hỏi duy nhất để phân loại. Cần đánh giá đồng thời tính đúng đắn, độ mới dữ liệu, bảo mật, trải nghiệm người dùng và khả năng phục hồi.

## 3. Phân loại theo hành trình và hợp đồng nghiệp vụ

Trước khi gắn nhãn dependency, hãy mô tả kết quả mà từng thao tác phải bảo đảm. Một thao tác thường có:

1. Điều kiện đầu vào hợp lệ.
2. Các dữ liệu hoặc xác nhận bắt buộc.
3. Các side effect cần commit.
4. Kết quả được phép trả về người dùng.
5. Trạng thái trung gian và quy trình tiếp tục nếu chưa có kết quả cuối.

Sau đó, với từng dependency, trả lời:

- Dependency cung cấp thông tin hay thực hiện side effect?
- Thông tin đó có thể cũ tối đa bao lâu?
- Có nguồn thay thế nào và nguồn đó có cùng ý nghĩa không?
- Nếu bỏ qua dependency, bất biến nào có thể bị vi phạm?
- Có thể ghi nhận yêu cầu và xử lý sau không?
- Người dùng cần thấy thông báo hoặc trạng thái nào?

Ví dụ với luồng checkout:

| Bước | Dependency | Phân loại | Hành vi khi lỗi |
|---|---|---|---|
| Kiểm tra tồn kho | Inventory service | Bắt buộc với xác nhận tồn kho | Không xác nhận đơn khi chưa có kết quả hợp lệ |
| Thu tiền | Payment provider | Bắt buộc để xác nhận thanh toán | Chuyển sang pending/unknown và đối soát |
| Lưu đơn hàng | Order database | Bắt buộc | Không trả xác nhận tạo đơn nếu chưa commit |
| Gửi email xác nhận | Notification provider | Có thể trì hoãn nếu đơn đã commit | Lưu sự kiện và gửi lại sau |
| Gợi ý sản phẩm | Recommendation service | Có thể suy giảm | Ẩn phần gợi ý hoặc dùng nội dung mặc định |
| Ghi analytics | Analytics pipeline | Có thể bất đồng bộ | Ghi outbox hoặc buffer có giới hạn |

Phân loại cần ghi rõ phạm vi. “Payment provider: required” là chưa đủ nếu thao tác xem lại giao dịch không cần gọi nhà cung cấp. Nên ghi theo cặp hành trình-thao tác, ví dụ “tạo thanh toán trực tuyến” hoặc “xem lịch sử thanh toán”.

## 4. Thiết kế dependency map và đường đi quan trọng

Dependency map thể hiện ai gọi ai, giao thức, dữ liệu trao đổi, tính đồng bộ và mức độ quan trọng. Nên bổ sung:

- Chủ sở hữu dependency và nhóm chịu trách nhiệm tích hợp.
- Timeout, retry, circuit breaker và giới hạn concurrency.
- Nguồn dữ liệu chuẩn, cache và replica.
- Ranh giới transaction và điểm commit.
- Mức độ phụ thuộc vào DNS, mạng, danh tính hoặc vùng dùng chung.
- SLI/SLO liên quan và tín hiệu quan sát.

Có thể biểu diễn dependency map đơn giản:

~~~mermaid
flowchart TD
    subgraph Critical[Đường nghiệp vụ bắt buộc]
        C[Checkout] --> I[Inventory]
        C --> P[Payment]
        C --> DB[(Order DB)]
    end
    subgraph Degradable[Chức năng có thể suy giảm]
        C -.-> R[Recommendation]
        DB -.-> Q[Outbox / Queue]
        Q -.-> N[Notification]
        C -.-> A[Analytics]
    end
~~~

Đường đi quan trọng (critical path) là tập hợp các bước phải hoàn tất để đáp ứng kết quả cốt lõi. Một dependency nằm ngoài critical path vẫn có thể tạo tải hoặc rủi ro gián tiếp. Ví dụ, analytics có thể không bắt buộc cho checkout nhưng nếu ghi analytics đồng bộ và không có timeout, analytics chậm vẫn giữ thread checkout và làm suy giảm luồng chính. Vì vậy, cần kiểm tra cả quan hệ nghiệp vụ lẫn quan hệ tài nguyên.

Đừng chỉ dựa vào sơ đồ kiến trúc tĩnh. Hãy đối chiếu với trace thực tế để tìm lời gọi ẩn, retry do thư viện, DNS lookup, token refresh, feature flag hoặc truy vấn phụ được thực hiện trong request.

## 5. Các mẫu suy giảm có kiểm soát

### 5.1. Bỏ qua chức năng tùy chọn

Nếu dependency chỉ phục vụ một tính năng phụ, hệ thống có thể bỏ qua phần đó khi dependency lỗi. Ví dụ, trang sản phẩm vẫn hiển thị tên, giá và mô tả chính dù recommendation không phản hồi.

Điều kiện:

- Chức năng bị bỏ qua không ảnh hưởng quyết định nghiệp vụ hoặc bất biến.
- Người dùng không bị hiểu nhầm rằng dữ liệu phụ đã được cập nhật.
- Request tới dependency có timeout ngắn và giới hạn tài nguyên.
- Hệ thống ghi nhận số lần fallback để theo dõi chất lượng.

### 5.2. Dùng cache hoặc dữ liệu cũ có giới hạn

Cache có thể giúp hệ thống tiếp tục đọc khi nguồn chính tạm thời không khả dụng. Tuy nhiên, phải xác định:

- TTL và tuổi dữ liệu tối đa được chấp nhận.
- Thao tác nào được phép dùng stale data.
- Cách nhận biết cache miss, cache corruption hoặc dữ liệu hết hạn.
- Khi nào phải từ chối thay vì trả dữ liệu cũ.
- Cách đồng bộ và làm mới cache sau phục hồi.

Ví dụ, trang giới thiệu sản phẩm có thể dùng giá hiển thị đã cache trong thời gian ngắn nếu hợp đồng cho phép. Nhưng khi xác nhận đơn hàng hoặc tính số tiền phải thu, hệ thống cần nguồn dữ liệu chuẩn và giá còn hiệu lực. Không được dùng cache cũ để quyết định giao dịch tài chính nếu điều đó vi phạm hợp đồng.

### 5.3. Trả kết quả một phần

Một API tổng hợp có thể trả dữ liệu cốt lõi cùng trạng thái của từng phần. Ví dụ, dashboard vẫn hiển thị số liệu chính nhưng đánh dấu phần biểu đồ phụ đang tạm thời không có dữ liệu.

Response nên biểu đạt rõ phần nào thành công, phần nào bị thiếu và dữ liệu có thể cũ đến mức nào. Không nên trả HTTP 200 với cấu trúc trông hoàn chỉnh nếu người dùng không thể nhận biết một phần kết quả đã bị bỏ qua.

### 5.4. Xử lý bất đồng bộ

Một tác vụ có thể được ghi vào outbox hoặc hàng đợi bền vững rồi xử lý sau. Cách này phù hợp với thông báo, analytics hoặc tác vụ hậu xử lý nếu nghiệp vụ cho phép độ trễ.

Để an toàn:

- Ghi sự kiện trong cùng ranh giới transaction với thay đổi nghiệp vụ khi cần bảo đảm không mất sự kiện.
- Có event ID và consumer idempotent để xử lý giao lại.
- Đặt giới hạn dung lượng, tuổi sự kiện và thời gian tồn đọng.
- Theo dõi dead-letter và có quy trình xử lý.
- Sau phục hồi, xác nhận backlog được xử lý và dữ liệu hội tụ.

### 5.5. Chuyển sang nguồn dự phòng

Fallback sang nhà cung cấp hoặc replica khác chỉ an toàn khi nguồn thay thế có cùng hợp đồng, dữ liệu đủ mới, quyền truy cập hợp lệ và có khả năng chịu tải. Cần kiểm tra cách chọn nguồn, thời gian chuyển, chống split-brain và điều kiện quay lại nguồn chính.

Một nguồn dự phòng chưa được diễn tập có thể tạo lỗi mới. Không coi việc cấu hình URL thứ hai là bằng chứng đã có failover.

## 6. Giới hạn của fallback và nguyên tắc fail-open/fail-closed

Fallback có thể làm dịch vụ tiếp tục trả lời nhưng vẫn vi phạm an toàn hoặc tính đúng đắn. Cần xác định ranh giới không được vượt qua:

- **Bảo mật và quyền truy cập:** nếu không xác minh được danh tính hoặc quyền, thường phải fail-closed, tức từ chối thao tác cần bảo vệ. Không bỏ qua kiểm tra quyền chỉ để giữ availability.
- **Thanh toán và side effect tài chính:** nếu không biết giao dịch đã được xử lý chưa, giữ trạng thái chưa xác định và đối soát; không tự gửi giao dịch mới.
- **Dữ liệu có yêu cầu độ mới cao:** không dùng bản sao stale nếu thao tác cần dữ liệu mới nhất.
- **Tính duy nhất và giới hạn tồn kho:** không xác nhận nhiều giao dịch cùng sử dụng một tài nguyên hữu hạn nếu chưa có cơ chế giữ chỗ hoặc kiểm soát nhất quán.
- **Quy tắc pháp lý hoặc kiểm soát:** không bỏ qua bước kiểm tra bắt buộc khi dependency kiểm soát không hoạt động.

Fail-open có thể phù hợp với một số chức năng ít rủi ro, nhưng phải được quyết định rõ và có giới hạn. Ví dụ, hệ thống có thể tiếp tục hiển thị nội dung công khai nếu dịch vụ phân tích không hoạt động. Fail-closed phù hợp khi không thể xác minh một điều kiện bảo mật hoặc tính đúng đắn quan trọng.

Không dùng “availability cao hơn” làm lý do chung để bỏ qua kiểm tra. Tiêu chí suy giảm phải xuất phát từ hợp đồng nghiệp vụ và phân tích rủi ro.

## 7. Cơ chế kỹ thuật hỗ trợ dependency degradation

| Cơ chế | Mục đích | Điều cần kiểm thử |
|---|---|---|
| Timeout | Giới hạn thời gian chờ dependency | Timeout phù hợp với deadline đầu cuối và không giữ tài nguyên vô hạn |
| Retry có giới hạn | Thử lại lỗi tạm thời | Chỉ retry lỗi phù hợp, có backoff/jitter và không khuếch đại tải |
| Circuit breaker | Tạm ngừng gọi dependency đang lỗi | Điều kiện mở, half-open, đóng lại và hành vi khi breaker mở |
| Bulkhead | Cô lập pool hoặc tài nguyên theo dependency | Một dependency chậm không làm cạn tài nguyên của luồng khác |
| Rate limiting | Giới hạn tốc độ gọi | Từ chối hoặc trì hoãn có kiểm soát khi vượt ngưỡng |
| Load shedding | Bỏ bớt công việc không thiết yếu | Ưu tiên nghiệp vụ cốt lõi và phản hồi rõ ràng |
| Cache | Phục vụ dữ liệu đã lưu | TTL, stale policy, cache miss và tính đúng đắn sau làm mới |
| Queue / outbox | Tách xử lý phụ khỏi request chính | Độ bền, backlog, retry, deduplication và phục hồi |
| Fallback provider | Chuyển sang nguồn thay thế | Tương thích hợp đồng, đồng bộ dữ liệu và failback |

Các cơ chế này cần phối hợp. Timeout quá dài có thể khiến bulkhead cạn trước khi circuit breaker mở. Retry không giới hạn có thể làm tình trạng dependency xấu hơn. Circuit breaker mở nhưng fallback lại gọi cùng một nguồn lỗi qua đường khác cũng không cô lập được tác động.

### 7.1. Deadline đầu cuối

Timeout của từng dependency phải nằm trong ngân sách thời gian của toàn request. Nếu checkout có deadline 2 giây, không thể đặt ba lời gọi tuần tự mỗi lời gọi timeout 2 giây rồi kỳ vọng luồng hoàn tất trong 2 giây. Cần phân bổ thời gian cho từng bước và giữ phần dự phòng cho xử lý, ghi dữ liệu và phản hồi.

Với lời gọi song song, deadline tổng thể vẫn phải giới hạn thời gian chờ của cả nhóm. Khi request hết deadline, các tác vụ không còn cần thiết nên được hủy hoặc ngừng tiêu thụ tài nguyên nếu công nghệ hỗ trợ.

### 7.2. Retry và idempotency

Chỉ retry lỗi có khả năng tạm thời và khi có thể bảo đảm thao tác lặp không tạo side effect trùng. Dùng backoff và jitter để tránh nhiều client retry cùng lúc. Với thao tác tạo giao dịch, idempotency key hoặc transaction ID cần được truyền xuyên suốt các attempt.

Nếu dependency trả timeout sau khi đã thực hiện side effect, client không thể suy ra kết quả chỉ từ timeout. Cần truy vấn trạng thái hoặc đưa giao dịch vào quy trình đối soát.

### 7.3. Circuit breaker và fallback

Circuit breaker có thể chuyển từ closed sang open khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, rồi sang half-open để thử lại có giới hạn. Cần kiểm tra:

- Request bị chặn khi breaker open có được trả về nhanh không?
- Fallback có thực sự độc lập và đủ an toàn không?
- Probe half-open có bị dồn quá nhiều không?
- Khi dependency phục hồi, breaker đóng lại có gây một đợt tải tăng đột ngột không?
- Metric có phân biệt lỗi dependency với lỗi do breaker chủ động chặn không?

## 8. Thiết kế degraded mode và thông báo cho người dùng

Degraded mode là trạng thái hệ thống cung cấp một phần chức năng khi dependency hoặc tài nguyên không đáp ứng. Nó cần được thiết kế như một trạng thái sản phẩm có hợp đồng rõ, không phải nhánh xử lý lỗi tùy tiện.

Một degraded mode nên xác định:

1. Điều kiện kích hoạt và điều kiện thoát.
2. Chức năng nào tiếp tục, chức năng nào bị tắt hoặc trì hoãn.
3. Dữ liệu nào có thể cũ, thiếu hoặc chưa xác định.
4. Người dùng nhìn thấy thông báo hoặc trạng thái gì.
5. Sự kiện nào cần lưu để xử lý lại.
6. SLI nào dùng để theo dõi chế độ suy giảm.
7. Cách tránh chuyển trạng thái liên tục khi dependency chập chờn.

Ví dụ, khi recommendation không phản hồi, giao diện có thể ẩn vùng gợi ý và tiếp tục hiển thị nội dung chính. Khi notification provider lỗi, đơn hàng vẫn được tạo và trạng thái gửi thông báo được đánh dấu pending. Người dùng không nên nhận thông báo “đã gửi email” nếu email chưa được chấp nhận bởi nhà cung cấp.

Nếu degraded mode ảnh hưởng đến quyết định của người dùng, cần thể hiện giới hạn đó. Ví dụ, dữ liệu báo cáo được cache từ 10 phút trước phải có nhãn thời điểm cập nhật. Không nên hiển thị dữ liệu cũ như dữ liệu trực tiếp.

## 9. Kịch bản kiểm thử dependency bắt buộc

Với dependency bắt buộc, mục tiêu là chứng minh hệ thống không tạo kết quả sai khi không có dữ liệu hoặc xác nhận cần thiết.

| Kịch bản | Fault tạo ra | Hành vi mong đợi | Bằng chứng |
|---|---|---|---|
| Tồn kho không phản hồi | Timeout hoặc từ chối kết nối | Checkout không xác nhận đơn khi chưa kiểm tra tồn kho | Trạng thái đơn, trace, timeout |
| Thanh toán trả kết quả không rõ | Phản hồi bị mất sau khi provider xử lý | Giao dịch chuyển pending/unknown và được đối soát; không thu tiền trùng | Transaction ID, idempotency key, trạng thái provider |
| Database không commit | Gây lỗi ghi trong môi trường thử | Không trả xác nhận tạo đơn nếu commit chưa được xác nhận | Commit log, bản ghi sau kiểm tra, response |
| Identity provider không khả dụng | Timeout xác thực | Thao tác yêu cầu xác thực bị từ chối an toàn | Audit log, quyết định truy cập, response |
| Replica chưa đồng bộ | Tạo replication lag | Thao tác cần dữ liệu mới không đọc stale replica ngoài hợp đồng | Commit timestamp, replication lag, kết quả đọc |

Các tiêu chí cần đo gồm tỷ lệ giao dịch bị từ chối đúng cách, số trạng thái chưa xác định, thời gian phát hiện, thời gian đối soát và số bất biến bị vi phạm. Một kết quả “request trả 503” chưa đủ nếu hệ thống đã tạo side effect hoặc lưu trạng thái không thể đối chiếu.

## 10. Kịch bản kiểm thử dependency có thể suy giảm

Với dependency có thể suy giảm, mục tiêu là chứng minh chức năng cốt lõi vẫn hoạt động và phần bị bỏ qua có thể phục hồi.

| Kịch bản | Fault tạo ra | Hành vi mong đợi | Bằng chứng |
|---|---|---|---|
| Recommendation lỗi | Dịch vụ gợi ý timeout | Trang sản phẩm vẫn hiển thị nội dung chính | Response, trace, SLI trang |
| Notification lỗi | Provider email từ chối kết nối | Đơn hàng commit; sự kiện thông báo được lưu để gửi lại | Outbox, queue, trạng thái notification |
| Analytics chậm | Consumer không xử lý kịp | Request chính không bị giữ; backlog có giới hạn | Latency request, queue age, throughput |
| Cache không khả dụng | Cache timeout hoặc miss | Đọc từ nguồn chuẩn nếu còn khả năng và tải được kiểm soát | Cache metrics, DB load, kết quả đọc |
| Search index trễ | Index không nhận sự kiện mới | Hệ thống hiển thị trạng thái cập nhật trễ hoặc dùng fallback được phép | Index lag, event age, thông báo UI |

Không kết luận đạt chỉ vì request chính trả thành công. Cần kiểm tra phần phụ bị trì hoãn có được ghi nhận bền vững, backlog có giới hạn, và sau phục hồi dữ liệu có được xử lý đầy đủ, không trùng.

## 11. Ví dụ xuyên suốt: checkout khi nhiều dependency có vai trò khác nhau

Giả sử checkout cần xác nhận tồn kho, thanh toán và ghi đơn hàng. Sau khi đơn hàng commit, hệ thống phát sự kiện để gửi email và ghi analytics. Trang checkout cũng có thể tải recommendation.

Phân loại theo thao tác “tạo đơn hàng”:

| Dependency | Vai trò | Chính sách |
|---|---|---|
| Inventory | Bắt buộc | Không xác nhận nếu không kiểm tra hoặc giữ chỗ hợp lệ |
| Payment | Bắt buộc để xác nhận đã thanh toán | Trạng thái không rõ phải được đối soát |
| Order database | Bắt buộc | Chỉ xác nhận đơn sau khi commit được xác nhận |
| Outbox | Bắt buộc cho việc phát sự kiện tin cậy nếu kiến trúc dựa vào outbox | Lưu cùng transaction với đơn hàng |
| Notification | Có thể trì hoãn | Lưu sự kiện và xử lý sau |
| Analytics | Có thể trì hoãn hoặc bỏ trong giới hạn | Buffer có giới hạn, không chặn checkout |
| Recommendation | Có thể suy giảm | Ẩn vùng gợi ý khi lỗi |

### 11.1. Khi inventory lỗi

Checkout không thể xác nhận đơn hàng dựa trên số lượng tồn kho chưa được kiểm tra. Hệ thống trả trạng thái có thể thử lại hoặc thông báo tạm thời không thể xác nhận. Nếu đã tạo reservation trước khi lỗi xảy ra, cần truy vấn reservation bằng mã duy nhất để tránh giữ chỗ trùng hoặc bỏ sót.

### 11.2. Khi notification lỗi

Giao dịch đơn hàng vẫn có thể hoàn tất nếu thông báo không nằm trong điều kiện xác nhận. Outbox ghi sự kiện trong cùng transaction; worker sẽ gửi lại khi provider hoạt động. SLI của checkout có thể vẫn đạt, trong khi SLI độ mới thông báo suy giảm. Hai kết quả cần được báo cáo riêng.

### 11.3. Khi analytics quá tải

Checkout không nên chờ analytics xử lý đồng bộ. Buffer hoặc queue có thể hấp thụ tải trong giới hạn, nhưng phải có backpressure hoặc load shedding khi vượt ngưỡng. Nếu buffer đầy, hệ thống cần có chính sách rõ: giảm hoặc bỏ sự kiện analytics không trọng yếu, đồng thời ghi nhận số sự kiện mất theo quy tắc đã định.

### 11.4. Khi recommendation không hoạt động

Giao diện bỏ vùng gợi ý và vẫn hiển thị thông tin sản phẩm, giỏ hàng và thao tác đặt hàng. Cần bảo đảm timeout recommendation không giữ request hoặc làm cạn thread pool. Khi dependency phục hồi, phần gợi ý xuất hiện lại mà không làm thay đổi giá hoặc trạng thái giỏ hàng.

## 12. Đo lường SLI/SLO cho chế độ suy giảm

Không nên chỉ đo availability tổng thể. Hãy theo dõi cả chất lượng ở chế độ bình thường và chế độ suy giảm:

- Tỷ lệ giao dịch cốt lõi hoàn tất đúng.
- Tỷ lệ request bị chặn do dependency bắt buộc không khả dụng.
- Tỷ lệ request hoàn tất trong degraded mode.
- Tỷ lệ fallback được sử dụng và tỷ lệ fallback thành công.
- Tuổi dữ liệu khi dùng cache hoặc replica dự phòng.
- Số sự kiện đang chờ, tuổi sự kiện cũ nhất và tốc độ xử lý backlog.
- Thời gian từ lúc dependency phục hồi đến khi hệ thống thoát degraded mode.
- Số lần chuyển đổi trạng thái liên tục do dependency chập chờn.

Một hệ thống có thể duy trì SLI checkout nhưng SLI thông báo giảm. Điều này có thể chấp nhận nếu thông báo được lưu bền vững và gửi trong thời hạn đã cam kết. Ngược lại, nếu sự kiện thông báo bị mất, hệ thống không thể xem degraded mode là thành công chỉ vì checkout trả về nhanh.

SLO nên phân biệt chức năng cốt lõi và chức năng phụ khi trải nghiệm hoặc thời hạn khác nhau. Không cộng gộp chúng vào một tỷ lệ khiến suy giảm ở chức năng phụ che khuất lỗi ở chức năng cốt lõi, hoặc ngược lại.

## 13. Tiêu chí phục hồi sau khi dependency hoạt động lại

Phục hồi không chỉ là dependency trả lời lại. Hệ thống cần:

1. Xác nhận health và hợp đồng của dependency đã ổn định.
2. Đóng circuit breaker theo cơ chế có kiểm soát.
3. Làm mới cache hoặc đồng bộ replica nếu dữ liệu có thể stale.
4. Xử lý backlog theo tốc độ không gây quá tải trở lại.
5. Đối soát sự kiện, giao dịch và side effect chưa xác định.
6. Khôi phục các chức năng đã tắt hoặc suy giảm.
7. Xác nhận SLI/SLO trở lại vùng mục tiêu.

Khi notification provider phục hồi, không nên phát lại toàn bộ backlog cùng lúc nếu có thể tạo burst. Dùng giới hạn tốc độ và theo dõi tuổi sự kiện. Khi cache phục hồi, không nên để hàng loạt request đồng thời tải lại cùng một dữ liệu từ database; có thể cần request coalescing hoặc làm nóng cache theo giới hạn.

Với fallback provider, cần có tiêu chí failback rõ ràng. Không chuyển lại nguồn chính chỉ vì một lần health check thành công; cần kiểm tra độ ổn định, dữ liệu và năng lực nhận tải. Việc chuyển đổi qua lại liên tục có thể gây lỗi nhiều hơn trạng thái duy trì một nguồn dự phòng ổn định.

## 14. Checklist thiết kế và kiểm thử dependency

- [ ] Dependency được phân loại theo từng hành trình và thao tác cụ thể.
- [ ] Đã xác định critical path và các quan hệ tài nguyên gián tiếp.
- [ ] Với dependency bắt buộc, đã mô tả hành vi khi không thể xác minh kết quả.
- [ ] Với dependency có thể suy giảm, đã xác định chức năng bị bỏ qua, fallback và giới hạn.
- [ ] Fallback không vi phạm bảo mật, tính toàn vẹn, độ mới hoặc bất biến nghiệp vụ.
- [ ] Timeout và retry nằm trong deadline đầu cuối.
- [ ] Circuit breaker, bulkhead, rate limit và load shedding có tiêu chí rõ.
- [ ] Cache và replica có giới hạn độ mới và chính sách stale data.
- [ ] Công việc bất đồng bộ được lưu bền vững, xử lý idempotent và theo dõi backlog.
- [ ] Người dùng nhận trạng thái đúng với kết quả thực tế.
- [ ] Đã kiểm thử riêng từng dependency lỗi và ghi lại SLI, trace, log, dữ liệu.
- [ ] Sau phục hồi, backlog, cache, replica và giao dịch chưa xác định được đối soát.
- [ ] SLI/SLO của chức năng cốt lõi và chức năng phụ được theo dõi riêng.

Phân biệt dependency bắt buộc và dependency có thể suy giảm giúp hệ thống phản ứng có chủ đích khi một phần kiến trúc gặp lỗi. Dependency bắt buộc cần bảo vệ tính đúng đắn và đưa giao dịch về trạng thái an toàn khi không thể tiếp tục. Dependency có thể suy giảm cần có fallback, giới hạn tài nguyên, lưu công việc để xử lý sau và tiêu chí phục hồi. Kiểm thử phải chứng minh cả hành vi trong lúc lỗi lẫn khả năng hoàn tất công việc còn tồn đọng sau khi dependency hoạt động lại.
