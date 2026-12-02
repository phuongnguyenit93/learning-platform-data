# Thứ tự cập nhật bên cung cấp, bên sử dụng và tác vụ nền

Một hệ thống phân tán hiếm khi chỉ có một phiên bản ứng dụng hoạt động tại một thời điểm. Trong quá trình rolling update, blue-green hoặc nâng cấp từng dịch vụ, phiên bản cũ và mới có thể cùng chạy. Một API provider mới có thể phục vụ consumer cũ; một producer mới có thể phát message mà consumer cũ chưa hiểu; một job nền chạy từ đêm trước có thể tiếp tục ghi dữ liệu sau khi ứng dụng đã được nâng cấp.

Nếu cập nhật sai thứ tự, các thành phần vẫn khỏe ở mức process nhưng không còn hiểu hợp đồng dữ liệu của nhau. Request có thể lỗi do trường bị đổi tên, message bị đưa vào dead-letter queue, job cũ ghi đè kết quả mới hoặc migration làm phiên bản trước không thể khởi động lại.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, tương thích phiên bản cần được thiết kế cho toàn bộ cửa sổ nâng cấp, bao gồm bên cung cấp, bên sử dụng và tác vụ nền. Quy tắc quan trọng là xác định các phiên bản có thể cùng tồn tại, mở rộng hợp đồng trước, chuyển các bên theo thứ tự phù hợp, xử lý dữ liệu tồn đọng rồi mới loại bỏ khả năng tương thích cũ.

## 1. Vì sao thứ tự cập nhật quan trọng?

Trong một release, các thành phần không nhất thiết được thay thế đồng thời. Một số tình huống thường gặp:

- API provider được cập nhật trước trong khi client cũ vẫn gửi request.
- Consumer được cập nhật theo rolling update, nên một nhóm instance đọc message mới trong khi nhóm khác vẫn là phiên bản cũ.
- Producer mới phát message có thêm trường, nhưng queue vẫn còn message cũ.
- Scheduler cũ đã tạo job với payload theo schema cũ; worker mới cần xử lý chúng sau khi deploy.
- Database schema được mở rộng nhưng background job cũ vẫn ghi vào cột cũ.
- Một batch job bắt đầu trước release và hoàn tất sau khi release đã chuyển sang phiên bản mới.

Do đó, “deploy thành công” của từng service không chứng minh toàn hệ thống tương thích. Cần kiểm tra hợp đồng giữa các phiên bản và cả dữ liệu được lưu hoặc truyền qua ranh giới thời gian.

### Compatibility window

**Compatibility window** là khoảng thời gian nhiều phiên bản hoặc nhiều dạng dữ liệu cùng tồn tại. Nó bắt đầu khi thành phần đầu tiên được nâng cấp và kết thúc khi không còn thành phần, message, job hoặc dữ liệu nào cần hỗ trợ phiên bản cũ.

Trong cửa sổ này, hệ thống có thể đồng thời có:

- Provider phiên bản mới và consumer phiên bản cũ.
- Consumer phiên bản mới và message theo schema cũ.
- Producer phiên bản mới phát message schema mới.
- Worker cũ đang drain công việc đã nhận.
- Job được lên lịch từ phiên bản trước.
- Database có cả trường hoặc cấu trúc cũ và mới.

Thiết kế tương thích phải bao phủ toàn bộ tập hợp này, không chỉ cặp phiên bản mới nhất.

## 2. Phân biệt provider, consumer, producer và background job

Một thành phần có thể giữ nhiều vai trò tùy ranh giới tích hợp.

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| API provider | Cung cấp endpoint, schema và hành vi API | orders-service cung cấp GET /orders |
| API consumer/client | Gọi API và diễn giải response | checkout-service gọi orders-service |
| Message producer | Tạo và gửi event/message | orders-service phát OrderCreated |
| Message consumer | Đọc và xử lý event/message | billing-worker nhận OrderCreated |
| Scheduler | Tạo hoặc kích hoạt công việc theo lịch | report-scheduler phát GenerateReport |
| Background worker | Xử lý công việc bất đồng bộ | report-worker tạo file báo cáo |
| Database/schema owner | Quản lý cấu trúc lưu trữ và migration | orders-service quản lý bảng orders |

API provider/consumer và message producer/consumer có quan hệ tương tự nhưng không giống hệt nhau. API thường được gọi đồng bộ và consumer nhận response ngay; message có thể nằm trong queue nhiều giờ hoặc nhiều ngày trước khi được xử lý. Vì vậy, consumer của message phải có khả năng đọc dữ liệu cũ lâu hơn.

Background job cũng là một dạng consumer theo thời gian. Payload được tạo bởi phiên bản trước có thể chỉ được xử lý sau khi worker đã nâng cấp. Không thể giả định mọi job tồn đọng sẽ biến mất khi deploy hoàn tất.

## 3. Hai hướng tương thích cần xem xét

Một thay đổi có thể tương thích với phiên bản trước nhưng không tương thích với phiên bản sau.

- **Backward compatibility:** phiên bản mới tiếp tục chấp nhận dữ liệu hoặc lời gọi được tạo theo hợp đồng cũ.
- **Forward compatibility:** phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu được tạo theo hợp đồng mới.

Ví dụ, thêm một trường tùy chọn vào response JSON thường có thể tương thích ngược nếu client bỏ qua trường chưa biết. Nhưng đổi tên một trường bắt buộc hoặc thay kiểu dữ liệu có thể phá vỡ client cũ.

Với message, consumer mới thường cần đọc được cả schema cũ và mới; producer mới chỉ nên phát schema mới sau khi mọi consumer còn hoạt động đều có thể đọc nó.

### Ma trận tương thích

| Consumer | Payload/API cũ | Payload/API mới |
|---|---|---|
| Consumer cũ | Thường đã hỗ trợ | Chỉ an toàn nếu consumer bỏ qua phần mở rộng và hợp đồng cho phép |
| Consumer mới | Cần hỗ trợ trong giai đoạn chuyển tiếp | Hỗ trợ theo phiên bản mới |

Không nên mặc định consumer cũ luôn forward-compatible. Một số decoder từ chối trường lạ, enum mới hoặc giá trị không nhận diện. Phải kiểm tra hành vi thực tế bằng contract test.

### Quy tắc thay đổi hợp đồng an toàn

Thường an toàn hơn khi:

- Thêm trường tùy chọn có default hợp lý.
- Thêm endpoint mới mà không xóa endpoint cũ.
- Thêm giá trị enum chỉ khi consumer cũ có xử lý unknown value.
- Nới giới hạn theo hướng consumer cũ vẫn hoạt động.
- Giữ nguyên ý nghĩa của trường hiện tại.
- Dùng versioning khi thay đổi không thể mở rộng tương thích.

Thay đổi có rủi ro cao gồm xóa/đổi tên trường, thay kiểu dữ liệu, đổi đơn vị đo, đổi ý nghĩa trạng thái, siết validation, thay thứ tự event hoặc loại bỏ endpoint đang được sử dụng.

## 4. Thứ tự cập nhật API provider và consumer

Với API đồng bộ, một thứ tự thường an toàn là **provider mở rộng trước, consumer chuyển đổi sau, provider loại bỏ hợp đồng cũ cuối cùng**.

Ví dụ provider muốn thay endpoint `/v1/customer-name` bằng `/v2/customer-profile`.

1. Provider triển khai endpoint mới nhưng vẫn giữ endpoint cũ.
2. Provider công bố schema, semantics, timeout và cách xử lý lỗi của endpoint mới.
3. Consumer được cập nhật để có thể gọi endpoint mới, trong khi vẫn giữ khả năng fallback hoặc cấu hình chọn endpoint cũ.
4. Chuyển consumer theo từng nhóm và theo dõi traffic đến hai endpoint.
5. Xác nhận mọi consumer đã chuyển, bao gồm batch job, tích hợp ngoài và client phiên bản cũ còn được hỗ trợ.
6. Ngừng sử dụng endpoint cũ theo chính sách deprecation.
7. Chỉ xóa endpoint cũ sau khi đã xác minh không còn request hợp lệ đến nó.

~~~mermaid
sequenceDiagram
    participant P as API Provider
    participant C as API Consumer
    participant O as Observability
    P->>P: Deploy endpoint mới, giữ endpoint cũ
    P-->>C: Công bố hợp đồng mới
    C->>P: Gọi endpoint cũ
    C->>C: Deploy client hỗ trợ endpoint mới
    C->>P: Chuyển dần sang endpoint mới
    P->>O: Ghi nhận traffic theo endpoint/version
    O-->>C: Xác nhận consumer đã chuyển
    P->>P: Deprecate rồi loại endpoint cũ
~~~

### Khi nào consumer cần cập nhật trước provider?

Một số thay đổi yêu cầu provider phải đợi consumer sẵn sàng. Ví dụ, provider muốn bắt đầu gửi một header bắt buộc, yêu cầu chữ ký mới hoặc chuyển sang một protocol mà client cũ không hỗ trợ. Khi đó:

1. Triển khai provider có khả năng chấp nhận cả cách cũ và mới.
2. Cập nhật consumer để gửi header/protocol mới nhưng chưa bắt buộc trên toàn hệ thống.
3. Xác nhận consumer mới hoạt động.
4. Bật yêu cầu mới ở provider.
5. Sau khi toàn bộ consumer chuyển đổi, loại bỏ đường hỗ trợ cũ.

Nói cách khác, provider thường mở rộng trước, nhưng có thể cần consumer hỗ trợ trước khi provider bắt đầu yêu cầu hoặc phát ra hành vi mới. Cần phân biệt “provider có khả năng mới” với “provider bắt buộc mọi consumer dùng khả năng mới”.

### Consumer bên ngoài và client di động

Không phải mọi consumer đều có thể được nâng cấp đồng thời. Mobile app, đối tác bên ngoài, thiết bị IoT hoặc khách hàng tự vận hành có chu kỳ cập nhật riêng. Provider cần duy trì hợp đồng cũ theo thời hạn hỗ trợ, cung cấp versioned endpoint hoặc có chính sách deprecation công bố trước.

Không thể dùng trạng thái deploy nội bộ để kết luận mọi client bên ngoài đã cập nhật.

## 5. Thứ tự cập nhật message producer và consumer

Với message bất đồng bộ, thứ tự thường an toàn là **consumer hiểu schema mới trước, sau đó producer mới phát schema mới**.

Giả sử producer muốn thêm trường `currency` vào message PaymentRequested.

1. Cập nhật consumer để đọc message cũ không có currency và message mới có currency.
2. Triển khai consumer mới theo rolling update.
3. Xác nhận mọi consumer đang hoạt động đều hỗ trợ schema mới.
4. Cập nhật producer để bắt đầu gửi currency.
5. Theo dõi consumer lag, lỗi deserialize và DLQ.
6. Chờ message cũ được xử lý hết hoặc có kế hoạch migration/replay.
7. Chỉ loại logic đọc schema cũ khi không còn message hoặc producer cũ có thể phát message cũ.

~~~mermaid
flowchart TD
    A[Consumer cũ đọc schema v1] --> B[Deploy consumer hỗ trợ v1 và v2]
    B --> C[Xác nhận toàn bộ consumer tương thích]
    C --> D[Deploy producer phát schema v2]
    D --> E[Queue có thể chứa cả v1 và v2]
    E --> F[Drain/replay message v1]
    F --> G[Xác nhận không còn v1]
    G --> H[Loại hỗ trợ schema v1 ở release sau]
~~~

### Vì sao consumer trước producer?

Nếu producer phát message mới trước khi consumer hỗ trợ schema mới, consumer cũ có thể:

- Từ chối deserialize và liên tục retry.
- Đưa message vào DLQ.
- Bỏ qua trường mới nhưng tính toán sai vì trường đó thực tế là bắt buộc.
- Crash hoặc dừng partition/consumer group.
- Ghi dữ liệu không đầy đủ.

Triển khai consumer trước tạo ra một giai đoạn mà consumer mới đọc được cả dạng cũ và mới. Producer có thể tiếp tục phát dạng cũ cho đến khi mọi consumer sẵn sàng.

### Khi nào thứ tự khác?

Nếu thay đổi chỉ mở rộng message và mọi consumer cũ đã được kiểm chứng bỏ qua trường lạ, producer có thể phát trường mới sớm hơn. Tuy nhiên, đây phải là một đặc tính đã được xác nhận bằng contract test, không phải giả định.

Nếu producer và consumer nằm trong cùng một binary hoặc được nâng cấp nguyên tử, compatibility window có thể ngắn hơn. Nhưng queue vẫn có thể giữ message cũ, nên consumer mới vẫn phải đọc dữ liệu tồn đọng.

## 6. Background job là consumer tồn tại qua thời gian

Một background job thường được tạo tại một thời điểm và thực thi ở một thời điểm khác. Payload có thể nằm trong queue, database, scheduler hoặc workflow engine trong khi ứng dụng đã được nâng cấp nhiều lần.

Ví dụ:

- Scheduler phiên bản 1 tạo job `GenerateInvoice` với trường `customerId`.
- Worker phiên bản 2 được triển khai sau đó.
- Job đã nằm trong queue từ tối hôm trước mới được xử lý vào sáng hôm sau.
- Nếu worker phiên bản 2 chỉ chấp nhận `accountId`, job cũ sẽ lỗi dù scheduler hiện tại đã phát payload mới.

Do đó, job payload cần được xem như một API bền vững. Mỗi job nên có:

- Job type và payload schema version.
- Job ID duy nhất.
- Input bất biến hoặc tham chiếu dữ liệu có version.
- Idempotency key.
- Thời điểm tạo, deadline và retry metadata.
- Quy tắc xử lý khi gặp version không hỗ trợ.
- Cơ chế quan sát, replay và DLQ.

### Thứ tự nâng cấp scheduler và worker

Với thay đổi payload, thứ tự thường an toàn:

1. Nâng cấp worker để đọc cả payload cũ và mới.
2. Xác nhận toàn bộ worker có thể xử lý hai dạng.
3. Nâng cấp scheduler để tạo payload mới.
4. Theo dõi job mới và job tồn đọng.
5. Chờ job cũ hoàn tất hoặc migrate chúng.
6. Loại parser cũ trong một release sau.

Nếu worker cũ vẫn có thể chạy trong lúc rollout, scheduler chưa nên phát payload mà worker cũ không hiểu. Có thể tạm giữ scheduler ở phiên bản cũ, pause tạo job mới hoặc dùng routing theo job version trong thời gian chuyển tiếp.

## 7. Quản lý queue backlog và message tồn đọng

Queue là nơi các phiên bản dữ liệu có thể tồn tại lâu hơn thời gian deploy. Trước khi loại schema cũ, cần biết còn bao nhiêu message cũ và thời gian tối đa chúng có thể nằm trong queue.

Các câu hỏi cần trả lời:

- Queue retention tối đa là bao lâu?
- Có message delayed hoặc scheduled chưa đến thời điểm giao không?
- Consumer lag hiện tại và tốc độ drain là bao nhiêu?
- Có message trong retry queue hoặc DLQ không?
- Có consumer nào offline nhưng vẫn được phép quay lại không?
- Có thể replay message từ archive hoặc event log không?
- Message cũ có được migrate sang schema mới an toàn không?

Không nên xóa code đọc schema cũ chỉ vì queue chính đang rỗng. Retry queue, DLQ, backup, archive hoặc workflow đang chờ có thể vẫn chứa payload cũ.

### Drain backlog trước khi contract

Một quy trình an toàn:

1. Xác định producer nào còn phát schema cũ.
2. Chuyển producer sang schema mới sau khi consumer sẵn sàng.
3. Theo dõi số message cũ còn tồn tại.
4. Xử lý retry và DLQ theo chính sách.
5. Chờ thời gian retention tối đa hoặc migrate dữ liệu cũ.
6. Xác minh không còn producer/consumer cũ có thể quay lại.
7. Chỉ sau đó loại hỗ trợ schema cũ.

Nếu backlog lớn, có thể giữ dual-reader lâu hơn hoặc dùng một worker migration đọc dạng cũ và ghi dạng mới. Việc migration cần idempotent, có checkpoint và có thể tiếp tục sau interruption.

## 8. Thứ tự nâng cấp database schema và ứng dụng

Database schema là hợp đồng dùng chung giữa code và dữ liệu tồn tại. Một migration phá vỡ tương thích có thể khiến phiên bản cũ không hoạt động khi rollback hoặc khi rolling update còn instance cũ.

Mẫu **Expand–Migrate–Contract** chia thay đổi thành các giai đoạn.

### Expand

- Thêm cột, bảng, index hoặc endpoint mới.
- Giữ cấu trúc cũ và default tương thích.
- Tránh rename/drop ngay trong release đầu.
- Đảm bảo code cũ tiếp tục chạy với schema đã mở rộng.

### Migrate

- Deploy code đọc được cả cấu trúc cũ và mới.
- Chuyển ghi sang cấu trúc mới hoặc dual-write có kiểm soát.
- Backfill dữ liệu theo batch và checkpoint.
- So sánh dữ liệu cũ/mới để xác minh.
- Chuyển consumer, worker và báo cáo sang cấu trúc mới.

### Contract

- Xác nhận không còn code hoặc job đọc/ghi cấu trúc cũ.
- Xác nhận rollback window đã kết thúc.
- Xác nhận backup và restore plan đáp ứng yêu cầu.
- Loại bỏ cột, bảng, index hoặc đường tương thích cũ trong một release riêng.

Ví dụ đổi `customer_name` thành `display_name`:

1. Thêm cột display_name, giữ customer_name.
2. Deploy code đọc display_name nếu có, fallback customer_name.
3. Ghi cả hai trường trong thời gian chuyển tiếp nếu cần.
4. Backfill display_name cho bản ghi cũ.
5. Chuyển toàn bộ reader và writer sang display_name.
6. Xác minh không còn truy vấn hoặc job dùng customer_name.
7. Xóa customer_name ở một release sau.

Không nên gộp expand và contract vào cùng một release nếu cần giữ khả năng rollback giữa các phiên bản.

## 9. Thứ tự cập nhật khi có nhiều nhóm consumer

Một hệ thống có thể có nhiều consumer cùng sử dụng một hợp đồng: API client, worker, báo cáo, data pipeline, đối tác và ứng dụng di động. Nâng cấp một nhóm không chứng minh mọi nhóm đã sẵn sàng.

Nên lập danh mục consumer:

| Consumer | Loại | Cách nâng cấp | Bằng chứng tương thích |
|---|---|---|---|
| Web backend | API client | Rolling deploy | Contract test và request telemetry |
| Mobile app | External client | Phát hành theo store/adoption | Version adoption và API usage |
| Billing worker | Message consumer | Rolling deploy, drain | Deserialize test, DLQ và lag |
| Report job | Background task | Chờ lịch hoặc chạy migration | Job version và kết quả đối chiếu |
| Data pipeline | Batch/stream consumer | Deploy theo pipeline window | Schema registry và data quality |
| Partner integration | External consumer | Thông báo và thời hạn deprecation | Partner confirmation và traffic |
| Admin tool | API client | Phát hành nội bộ | Integration test |

### Compatibility inventory

Mỗi hợp đồng nên có owner và danh sách consumer đang sử dụng. Có thể theo dõi bằng service catalog, schema registry, API gateway telemetry hoặc dependency map.

Trước khi loại bỏ một trường hoặc endpoint, phải có bằng chứng consumer nào còn sử dụng. Không nên chỉ hỏi các đội nội bộ nếu hệ thống có client hoặc đối tác bên ngoài.

## 10. Dual-read, dual-write và chuyển đổi dữ liệu

Trong một số migration, code cần đọc cả cấu trúc cũ và mới hoặc ghi đồng thời vào hai nơi.

### Dual-read

Ứng dụng ưu tiên đọc cấu trúc mới, nếu chưa có thì fallback sang cấu trúc cũ. Điều này hỗ trợ backfill dần nhưng cần metric cho biết fallback còn xảy ra bao nhiêu lần.

### Dual-write

Ứng dụng ghi vào cả cấu trúc cũ và mới trong giai đoạn chuyển tiếp. Dual-write có rủi ro hai lần ghi không atomic nếu hai nơi không cùng transaction. Có thể dùng outbox, CDC hoặc một nguồn dữ liệu chuẩn để đồng bộ có thể retry.

Không nên giả định hai lần ghi độc lập luôn thành công cùng nhau. Cần xác định cách phát hiện lệch, reconcile và xử lý khi một bên thất bại.

### Backfill

Backfill dữ liệu cũ sang cấu trúc mới cần:

- Chạy theo batch có giới hạn.
- Checkpoint để tiếp tục sau khi dừng.
- Idempotency để chạy lại không tạo dữ liệu sai.
- Giới hạn tải database.
- Theo dõi số bản ghi đã xử lý và lỗi.
- So sánh checksum/count hoặc quy tắc nghiệp vụ.
- Không ghi đè cập nhật mới hơn bằng dữ liệu cũ.

Khi dữ liệu có thể được cập nhật đồng thời, backfill cần kiểm tra version hoặc timestamp để tránh ghi đè trạng thái mới.

## 11. Rollback trong compatibility window

Rollback không chỉ là đưa artifact cũ trở lại. Phiên bản cũ phải có thể đọc dữ liệu, message, session và trạng thái do phiên bản mới tạo.

Trước khi deploy, lập ma trận:

| Thành phần | Câu hỏi rollback |
|---|---|
| API contract | Provider mới có còn phục vụ endpoint cũ không? |
| Database | Schema mới có tương thích với code cũ không? |
| Message | Consumer cũ có đọc message mới không? |
| Background job | Worker cũ có xử lý job đã được scheduler mới tạo không? |
| Session/token | Phiên bản cũ có xác minh và đọc được session mới không? |
| Cache | Key và value format có tương thích không? |
| External side effect | Có thể đảo hoặc deduplicate giao dịch đã tạo không? |

Nếu code cũ không thể đọc dữ liệu mới, rollback artifact có thể làm gián đoạn dịch vụ. Khi đó có thể cần forward fix, tắt capability, khôi phục dữ liệu hoặc một bridge version có khả năng đọc cả hai dạng.

### Giữ bridge version

Bridge version là phiên bản trung gian hiểu cả hợp đồng cũ và mới. Nó có thể được dùng để:

- Chuyển đổi message.
- Đọc cả hai schema.
- Ghi theo định dạng mới nhưng vẫn phục vụ client cũ.
- Làm adapter giữa API cũ và mới.
- Giữ khả năng rollback trong lúc chuyển đổi.

Bridge code cần có thời hạn và tiêu chí loại bỏ rõ ràng để không trở thành nhánh tương thích vĩnh viễn.

## 12. Tự động hóa thứ tự nâng cấp trong CI/CD

Pipeline nên điều phối thứ tự dựa trên dependency và compatibility gate, thay vì chỉ chạy deploy song song cho tất cả service.

Một workflow mẫu:

~~~mermaid
flowchart TD
    A[Review schema/API change] --> B[Run compatibility tests]
    B --> C{Contract compatible?}
    C -->|No| X[Block release]
    C -->|Yes| D[Deploy consumers/workers dual-compatible]
    D --> E[Verify all active consumers]
    E --> F{Consumer coverage đạt?}
    F -->|No| X
    F -->|Yes| G[Deploy provider/producer new behavior]
    G --> H[Monitor traffic, backlog and errors]
    H --> I{Old payload/contract still used?}
    I -->|Yes| J[Keep compatibility path]
    J --> H
    I -->|No| K[Wait retention and rollback window]
    K --> L[Contract: remove old support]
~~~

### Các gate nên có

- **Schema validation:** schema mới hợp lệ và có version.
- **Backward/forward compatibility test:** kiểm tra cặp producer/consumer cũ-mới.
- **Contract test:** provider và consumer đáp ứng hợp đồng.
- **Deployment gate:** consumer mới đã được triển khai và Ready.
- **Coverage gate:** không còn consumer chưa tương thích trong phạm vi bắt buộc.
- **Backlog gate:** queue, retry, DLQ và scheduled jobs đã được xử lý theo kế hoạch.
- **Data gate:** backfill và đối chiếu dữ liệu đạt.
- **Contract gate:** chỉ cho phép xóa trường/endpoint cũ khi có bằng chứng không còn sử dụng.

Pipeline nên có timeout, trạng thái có thể khôi phục và audit. Nếu pipeline bị gián đoạn giữa bước deploy consumer và producer, lần chạy lại phải đọc trạng thái thực tế thay vì giả định bước trước chưa chạy.

## 13. Ví dụ: đổi schema OrderCreated giữa orders-service và billing-worker

Giả sử message hiện tại:

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-2048",
  "customerId": "CUS-120"
}
~~~

Phiên bản mới muốn thêm accountId và đổi cách biểu diễn khách hàng. Không nên xóa customerId ngay vì billing-worker cũ và message tồn đọng vẫn cần trường này.

Một trình tự an toàn:

**Giai đoạn 1 — Consumer hỗ trợ cả hai:** billing-worker mới đọc eventVersion 1 và 2. Nếu message v1 chỉ có customerId, worker tra cứu accountId từ nguồn dữ liệu tương thích hoặc dùng quy tắc fallback đã định. Consumer được triển khai trước.

**Giai đoạn 2 — Xác minh consumer:** xác nhận mọi worker active, replay worker, DLQ processor và job khôi phục đều hiểu version 2. Contract test chạy với cả hai payload.

**Giai đoạn 3 — Producer chuyển đổi:** orders-service bắt đầu phát eventVersion 2 có accountId. Nếu cần, có thể phát cả hai trường trong thời gian chuyển tiếp.

**Giai đoạn 4 — Drain backlog:** message v1 còn trong queue, retry và DLQ tiếp tục được xử lý bởi worker mới. Dashboard theo dõi số message theo eventVersion và lỗi deserialize.

**Giai đoạn 5 — Contract:** sau khi không còn producer phát v1, queue/backlog v1 đã được xử lý, retention và rollback window kết thúc, nhóm mới xem xét loại fallback cho customerId trong một release riêng.

Nếu worker cũ cần rollback, producer chưa được phát payload mà worker cũ không hiểu hoặc phải có bridge consumer/route để bảo vệ khả năng phục hồi.

## 14. Ví dụ: nâng cấp scheduler và worker cho báo cáo định kỳ

Giả sử report-scheduler phiên bản 1 tạo job payload:

~~~json
{
  "jobType": "GenerateReport",
  "jobVersion": 1,
  "reportId": "RPT-501",
  "format": "csv"
}
~~~

Phiên bản 2 muốn hỗ trợ timezone và output destination.

Trình tự:

1. Nâng cấp report-worker để đọc jobVersion 1 và 2.
2. Chạy test với job cũ được tạo trước release.
3. Triển khai worker mới theo rolling update; worker cũ và mới đều đọc jobVersion 1.
4. Xác nhận toàn bộ worker active hỗ trợ version 2.
5. Nâng cấp scheduler để phát jobVersion 2.
6. Giữ worker hỗ trợ version 1 cho job cũ đang chờ hoặc retry.
7. Theo dõi job success, retry, DLQ và thời gian xử lý.
8. Sau khi backlog cũ hết và không còn scheduler cũ, loại parser version 1 ở release sau.

Nếu scheduler và worker cùng được deploy trong một pipeline, vẫn cần chia bước logic để worker tương thích trước khi scheduler phát payload mới.

## 15. Những lỗi thường gặp

- **Nâng producer trước consumer:** message mới đến consumer cũ và bị từ chối hoặc xử lý sai.
- **Nâng provider bằng cách xóa endpoint cũ ngay:** client chưa kịp chuyển đổi.
- **Chỉ kiểm tra phiên bản service hiện tại:** bỏ qua job và message tồn đọng.
- **Giả định trường JSON lạ luôn được bỏ qua:** decoder có thể strict hoặc enum mới gây lỗi.
- **Xóa schema cũ ngay sau backfill:** batch job hoặc consumer cũ vẫn đang đọc trường đó.
- **Dual-write không có reconciliation:** hai nguồn dữ liệu lệch nhau sau lỗi một phía.
- **Commit offset vượt qua record chưa hoàn tất:** message bị bỏ qua sau restart.
- **Không version hóa job payload:** worker mới không biết cách diễn giải job cũ.
- **Scheduler và worker cùng nâng cấp không theo thứ tự:** scheduler phát dữ liệu mới trước khi worker sẵn sàng.
- **Không kiểm tra consumer ngoài tổ chức:** đối tác hoặc mobile client vẫn dùng hợp đồng cũ.
- **Không giữ bridge version:** rollback cần phiên bản trung gian nhưng không có.
- **Không có metric theo schema version:** nhóm không biết còn dữ liệu cũ hay không.
- **Contract migration quá sớm:** rollback window kết thúc trước khi mọi tác vụ cũ được xử lý.

## 16. Checklist thứ tự nâng cấp provider, consumer và background job

### Trước thay đổi

- [ ] Liệt kê provider, consumer, producer, worker, scheduler và external client.
- [ ] Xác định schema/API version và các phiên bản còn hoạt động.
- [ ] Phân loại thay đổi additive, behavior-changing hoặc breaking.
- [ ] Xác định backward/forward compatibility bằng contract test.
- [ ] Xác định queue retention, retry, DLQ và job tồn đọng.
- [ ] Có owner cho từng hợp đồng và kế hoạch rollback.

### Trong nâng cấp

- [ ] Provider mở rộng hợp đồng trước khi loại bỏ hành vi cũ.
- [ ] Consumer hỗ trợ payload/API mới trước khi producer bắt đầu yêu cầu hoặc phát nó.
- [ ] Worker mới đọc được job và message tồn đọng.
- [ ] Scheduler chỉ phát payload mới sau khi worker coverage đạt.
- [ ] Backfill/dual-write có checkpoint, idempotency và reconciliation.
- [ ] Theo dõi lỗi deserialize, request theo API version, queue lag và job version.

### Trước khi contract

- [ ] Không còn producer phát schema cũ.
- [ ] Không còn consumer/client cần hợp đồng cũ trong phạm vi hỗ trợ.
- [ ] Queue, retry, DLQ và scheduled job cũ đã được xử lý.
- [ ] Backfill và data validation hoàn tất.
- [ ] Rollback window kết thúc hoặc đã có bridge/forward recovery.
- [ ] Có bằng chứng từ telemetry và owner xác nhận trước khi xóa đường tương thích cũ.

## Kết luận

Thứ tự nâng cấp phụ thuộc vào hướng dữ liệu và hợp đồng. Với API, provider thường mở rộng khả năng trước, consumer chuyển đổi sau và provider chỉ loại bỏ hợp đồng cũ khi không còn client sử dụng. Với message, consumer thường cần đọc được schema mới trước khi producer bắt đầu phát nó. Với background job, worker phải hiểu payload mới trước khi scheduler tạo job theo format mới, đồng thời vẫn xử lý được job cũ đang tồn đọng.

Compatibility window chỉ kết thúc khi không còn instance, client, message, job, retry hoặc dữ liệu nào cần đường tương thích cũ. Kết hợp version hóa schema, contract test, expand–migrate–contract, telemetry và rollback plan giúp các thành phần có thể được nâng cấp theo từng bước mà vẫn duy trì hoạt động của toàn hệ thống.

