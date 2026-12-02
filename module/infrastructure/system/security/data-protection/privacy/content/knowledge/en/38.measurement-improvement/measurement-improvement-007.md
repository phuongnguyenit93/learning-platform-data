# Thời gian hoàn tất xóa dữ liệu: đo đúng, xác minh đủ và cải tiến liên tục

> **Chương:** Đo lường và cải tiến  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **thời gian hoàn tất xóa dữ liệu** theo một phạm vi được xác nhận, có thời điểm bắt đầu/kết thúc và bằng chứng rõ ràng.
2. Phân biệt **thời hạn pháp lý để đáp ứng yêu cầu**, **cam kết vận hành (SLA/SLO)**, thời điểm dữ liệu ngừng được xử lý và thời điểm dữ liệu bị xóa khỏi các bản sao.
3. Lập bản đồ nơi dữ liệu tồn tại: database chính, replica, cache, tìm kiếm, kho phân tích, file xuất, backup, thiết bị và nhà cung cấp.
4. Thiết kế workflow xóa **có thể theo dõi và kiểm chứng**, xử lý hàng đợi, tác vụ lỗi, retry, cơ chế lưu giữ bắt buộc và dữ liệu phát sinh sau khi yêu cầu.
5. Đo các chỉ số **median/p50, p95, p99, tỷ lệ đúng hạn, tồn đọng, quá hạn và tỷ lệ xác minh**, không che giấu những yêu cầu vẫn đang mở.
6. Tạo báo cáo, cảnh báo và kế hoạch cải tiến mà không làm phát sinh kho dữ liệu cá nhân nhạy cảm mới.

## 2. Thời gian hoàn tất xóa dữ liệu đo điều gì?

**Thời gian hoàn tất xóa dữ liệu (deletion completion time)** là khoảng thời gian giữa **một mốc bắt đầu đã định nghĩa trước** và **thời điểm đạt đủ các tiêu chí hoàn tất cho một phạm vi dữ liệu cụ thể**.

Cách diễn đạt tưởng đơn giản nhưng có ít nhất bốn câu hỏi cần thống nhất:

- **Bắt đầu từ khi nào?** Lúc hệ thống nhận yêu cầu, lúc xác minh danh tính, lúc chấp nhận phạm vi hay lúc job xóa bắt đầu?
- **Cần xóa những gì?** Một bản ghi của người dùng, toàn bộ dữ liệu thuộc một mục đích, dữ liệu hết hạn theo chính sách hay tất cả dữ liệu mà một quyền xóa hợp lệ yêu cầu?
- **Xóa ở đâu?** Chỉ trên bảng chính, mọi bản sao hoạt động, kho bên thứ ba, file tạm, log, backup và hàng đợi?
- **Kết thúc lúc nào?** Khi phát lệnh xóa, API trả `200`, job báo thành công, hay khi từng nơi trong phạm vi đã được xác minh xử lý đúng?

Nếu chưa trả lời bốn câu trên, hai nhóm có thể báo “xóa mất 5 phút” và “xóa mất 7 ngày” về cùng một quy trình, nhưng đang đo hai việc khác nhau.

### 2.1. Ví dụ về một lời khẳng định gây hiểu nhầm

Một sản phẩm xóa hồ sơ trên database chính trong 300 ms, sau đó:

- Cache còn giữ đối tượng thêm 30 phút.
- Search index được đồng bộ lại sau 2 giờ.
- Hàng đợi email có bản copy trong 1 ngày.
- Nhà cung cấp analytics phản hồi sau 3 ngày.
- Backup được quản lý theo chu kỳ riêng và vẫn còn dữ liệu cũ trong thời gian kiểm soát lưu giữ.

Kết luận “đã xóa mọi dữ liệu sau 300 ms” không được chứng minh. **Thao tác xóa ở nguồn** chỉ là một chặng, không phải đương nhiên là kết quả xóa đầy đủ.

## 3. Xóa theo yêu cầu khác với xóa theo chính sách lưu giữ

Hai loại công việc thường xuất hiện trong dashboard nhưng có cơ chế kích hoạt và quy tắc khác nhau:

| Loại | Điểm khởi đầu | Phạm vi và bằng chứng |
|---|---|---|
| **Yêu cầu của chủ thể dữ liệu** | Người có thẩm quyền đưa ra yêu cầu; tổ chức ghi nhận và xác thực theo quy định | Xác định quyền được áp dụng, phạm vi dữ liệu, ngoại lệ, thời hạn phản hồi/xử lý và danh sách hệ thống |
| **Xóa theo thời hạn lưu (retention purge)** | Một mục dữ liệu chạm hạn đã xác định trong chính sách lưu giữ | Dữ liệu đến hạn thực sự ngừng tồn tại/không còn được dùng trái chính sách tại các nơi liên quan |
| **Xóa khi kết thúc mục đích** | Tác vụ/quan hệ đã kết thúc và không còn lý do lưu theo mục đích đó | Xóa dữ liệu không còn cần, trừ những phần có căn cứ giữ lại riêng |
| **Xóa theo thay đổi tài khoản** | Tài khoản đóng, ngừng đồng bộ, hoặc thay lựa chọn tùy chọn | Phân biệt xóa dữ liệu gắn với mục đích và dữ liệu cần giữ theo nghĩa vụ khác |
| **Dọn dữ liệu tạm** | Job, phiên xử lý, export hoặc bản ghi cache hết hiệu lực | Xóa tệp tạm, bản nháp, bản sao và các dẫn xuất được tạo ra trong xử lý |

**Không gộp mọi loại thành một “SLA xóa”** nếu thời điểm khởi đầu, nghĩa vụ và phạm vi khác nhau. Có thể tổng hợp ở cấp chương trình nhưng phải phân đoạn theo loại yêu cầu và mức rủi ro.

### 3.1. Không phải mọi yêu cầu xóa đều dẫn đến xóa toàn bộ dữ liệu

Một yêu cầu hợp lệ có thể bị **giới hạn** vì phải giữ một phần dữ liệu để thực hiện nghĩa vụ pháp lý, bảo vệ yêu cầu pháp lý, phát hiện gian lận trong phạm vi phù hợp hoặc vì có ngoại lệ khác được luật áp dụng cho phép. Khi đó cần:

1. Xác định cơ sở giữ lại, tập dữ liệu được giữ và thời hạn/tiêu chí xem lại.
2. Phân tách dữ liệu **phải xóa**, **phải hạn chế xử lý** và **được phép tiếp tục lưu theo căn cứ riêng**.
3. Ghi quyết định có người chịu trách nhiệm và thông báo phù hợp cho người yêu cầu.
4. Không đánh dấu “xóa toàn bộ hoàn tất” nếu còn dữ liệu trong phạm vi được yêu cầu mà chưa xử lý hoặc chưa giải trình.

Quyền xóa và các ngoại lệ phụ thuộc vào quy định áp dụng; không có một mẫu “xóa mọi dữ liệu ngay lập tức” thích hợp cho tất cả trường hợp.

## 4. Phân biệt thời hạn pháp lý, SLA, SLO và số đo thực tế

| Thuật ngữ | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| **Thời hạn theo luật** | Yêu cầu bắt buộc áp dụng trong bối cảnh cụ thể, có thể liên quan phản hồi, xử lý yêu cầu hoặc nghĩa vụ khác | Tự xem một SLO nội bộ như thời hạn pháp luật |
| **SLA** (*Service Level Agreement*) | Cam kết dịch vụ được xác định với khách hàng hoặc đối tác | Hứa thời hạn không có kiểm chứng ở hệ thống bên thứ ba |
| **SLO** (*Service Level Objective*) | Mục tiêu độ tin cậy/vận hành nội bộ, như 95% tác vụ trong 24 giờ | Báo đạt SLO nhưng bỏ qua vài yêu cầu dữ liệu nhạy cảm quá hạn |
| **SLI** (*Service Level Indicator*) | Phép đo được định nghĩa chính xác như “tỷ lệ hoàn tất có chứng cứ trước hạn” | Chỉ đếm job trả trạng thái success |
| **Deadline của một yêu cầu** | Mốc phải hoàn thành một nghĩa vụ hoặc công việc cụ thể | Đổi deadline khi task trễ mà không lưu lịch sử |
| **Thời gian đo được** | Hiệu giữa hai mốc sự kiện theo định nghĩa của chỉ số | Trừ thời gian chờ hoặc reset đồng hồ để làm chỉ số đẹp |

**Ví dụ trong phạm vi GDPR:** Điều 12(3) đặt ra yêu cầu cung cấp thông tin về hành động đối với yêu cầu của chủ thể dữ liệu *không chậm trễ không cần thiết* và trong điều kiện thông thường trong vòng **một tháng kể từ khi nhận được yêu cầu**, có thể kéo dài trong các điều kiện quy định và phải thông báo lý do. Điều này **không có nghĩa mọi bản backup, mọi hệ thống và mọi loại dữ liệu đều có thời hạn xóa kỹ thuật chính xác bằng một tháng**, cũng không miễn tổ chức khỏi xử lý kịp thời.

Các nước và lĩnh vực có quy tắc khác; cần pháp chế xác định mốc bắt đầu, yêu cầu xác minh, tạm dừng/gia hạn hợp lệ, nội dung phản hồi và cách tính ngày. Không tự áp dụng thời hạn GDPR làm quy tắc toàn cầu hoặc đo một tháng thành 30×24 giờ trong mọi trường hợp.

## 5. Định nghĩa thời điểm bắt đầu và kết thúc trước khi xây dashboard

### 5.1. Các mốc nên ghi nhận

| Mốc sự kiện | Ý nghĩa | Dùng để đo điều gì? |
|---|---|---|
| `received_at` | Hệ thống nhận yêu cầu qua kênh hợp lệ hoặc dữ liệu đến hạn xóa | Tổng thời gian từ điểm kích hoạt đã xác định |
| `identity_verified_at` | Đã hoàn tất xác minh danh tính/thẩm quyền nếu cần | Thời gian chờ xác minh, không thay thế `received_at` |
| `scope_decided_at` | Đã kết luận phần dữ liệu phải xóa, phần ngoại lệ, bên nhận | Thời gian phân loại và quyết định |
| `work_queued_at` | Đã tạo lệnh xóa với phạm vi cụ thể | Độ trễ xếp hàng |
| `first_delete_started_at` | Tác vụ đầu tiên bắt đầu thực thi | Thời gian chờ xử lý |
| `primary_deleted_at` | Nguồn dữ liệu chính đã xóa và có chứng cứ | Độ trễ của nguồn chính |
| `replicas_verified_at` | Bản sao hoạt động thuộc phạm vi đã xử lý và xác minh | Độ trễ đồng bộ |
| `vendor_ack_at` | Bên xử lý dữ liệu xác nhận việc họ thực hiện | Độ trễ bên thứ ba, cần đánh giá chất lượng chứng cứ |
| `completed_verified_at` | Tất cả điều kiện hoàn tất **được định nghĩa trong phạm vi** đều đạt và được kiểm tra | Thời gian hoàn tất có thể báo cáo |
| `subject_response_at` | Đã phản hồi người yêu cầu | Thời gian phản hồi quyền của chủ thể |

Một hồ sơ có thể đồng thời có **mốc hoàn tất xóa trong các hệ thống hoạt động**, **mốc purge backup** và **mốc phản hồi người dùng**. Không nên cố gắng ép chúng thành cùng một timestamp nếu thực tế xử lý khác nhau.

### 5.2. Phép đo cơ bản

Giả sử quy trình đã chốt thời điểm bắt đầu là lúc **nhận yêu cầu** và kết thúc là lúc hoàn tất xác minh xóa trong phạm vi:

\[
T_{\text{complete}} = t_{\text{completed\_verified}} - t_{\text{received}}
\]

Nếu yêu cầu tới lúc 09:00 ngày 1/11 và hoàn tất lúc 15:00 ngày 4/11 (cùng múi giờ), thời gian là **3 ngày 6 giờ**, tức **78 giờ**.

Để hiểu phần nào gây chậm, có thể đo thêm:

\[
T_{\text{triage}} = t_{\text{scope\_decided}} - t_{\text{received}}
\]

\[
T_{\text{execution}} = t_{\text{completed\_verified}} - t_{\text{work\_queued}}
\]

Các chỉ số giai đoạn là phép đo bổ sung, **không thay thế tổng thời gian thực tế mà người yêu cầu chờ**. Nếu tổ chức tách thời gian chờ xác minh vì yêu cầu pháp lý hoặc vận hành, cần công bố rõ quy tắc và giữ cả timestamp gốc để tránh thao túng phép đo.

### 5.3. Nguyên tắc về đồng hồ

- Ghi mốc thời gian dưới dạng UTC có timezone rõ ràng; hiển thị theo múi giờ người xem khi cần.
- Đồng bộ đồng hồ các dịch vụ, theo dõi độ lệch; không tự so sánh timestamp từ thiết bị người dùng chưa đáng tin.
- Dùng **event time** khi biết chính xác thời điểm xảy ra, phân biệt với thời điểm hệ thống nhận log (*ingestion time*).
- Duy trì mốc nhận ban đầu qua retry, chuyển hàng đợi, tạo job mới và thay đổi owner.
- Nếu bắt buộc tính theo “ngày làm việc”, “tháng” hoặc ngoại lệ hợp lệ, dùng quy tắc lịch của hệ thống tuân thủ; không đổi tùy tiện thành số giờ.

## 6. Định nghĩa “xóa hoàn tất” theo lớp dữ liệu

Một hoạt động xóa có thể có nhiều phần. Cần xác định những nơi **bắt buộc** phải hoàn tất và nơi có chính sách riêng, kèm chứng cứ cho từng nơi.

| Lớp | Ví dụ | Điều kiện cần kiểm tra |
|---|---|---|
| **Nguồn nghiệp vụ** | Bảng tài khoản, hồ sơ, đơn hàng | Dữ liệu trong phạm vi được xóa/hạn chế theo quyết định; không còn đọc được trái mục đích |
| **Replica/read model** | Database replica, CQRS read model | Không còn dữ liệu cũ sau khi đồng bộ; phép đọc qua API phụ đã kiểm chứng |
| **Cache** | Redis, CDN cache, cache ứng dụng | Key/entry đã vô hiệu hóa hoặc hết hiệu lực đúng giới hạn, không bị tái tạo từ dữ liệu cũ |
| **Tìm kiếm và phân tích** | Search index, feature store, warehouse | Bản index/dataset dẫn xuất được xử lý theo phạm vi |
| **Hàng đợi và job trễ** | Message queue, scheduled email, retry backlog | Không còn tác vụ có thể tái xuất hoặc gửi dữ liệu đã yêu cầu xóa trái chính sách |
| **File và bản xuất** | PDF, CSV, object storage, thumbnail, ảnh xử lý tạm | Các tệp, bản xuất do tổ chức quản lý được xử lý và có chứng cứ |
| **Log và telemetry** | Log truy cập, error trace, analytics event | Xem xét dữ liệu liên quan, chính sách lưu, khả năng khử liên kết/hạn chế và nghĩa vụ giữ riêng |
| **Nhà cung cấp** | CRM, gửi email, hỗ trợ khách hàng, analytics, OCR | Có yêu cầu/cơ chế xóa được theo dõi; trạng thái nhà cung cấp và phạm vi được xác minh |
| **Backup/DR** | Snapshot bất biến, kho phục hồi thảm họa | Theo quy trình lưu giữ và purge phù hợp; có kiểm soát không phục hồi dữ liệu đã xóa vào hệ thống hoạt động |
| **Thiết bị và phiên** | Dữ liệu đồng bộ offline, mobile local cache | Có cơ chế đồng bộ, hết hạn và không “hồi sinh” dữ liệu khi kết nối lại |

**Quan trọng:** Không phải lớp nào cũng có thể được xóa tức thì theo cùng một cơ chế. Phải minh bạch về phạm vi và tình trạng kỹ thuật/pháp lý của từng lớp. Từ “hoàn tất” chỉ được dùng khi đạt những điều kiện đã công bố và được phê duyệt.

### 6.1. Xóa logic, xóa vật lý, vô hiệu hóa và ẩn danh hóa

- **Xóa logic (soft delete):** Đánh dấu không còn hiện trên ứng dụng nhưng bản ghi vẫn tồn tại. Đây không mặc nhiên là xóa dữ liệu cá nhân trong nghĩa cần đánh giá.
- **Xóa vật lý:** Loại dữ liệu khỏi hệ thống/lớp lưu trữ theo phương pháp phù hợp; vẫn cần xét replica, version, backup và dẫn xuất.
- **Hạn chế xử lý:** Dữ liệu còn tồn tại nhưng được cô lập hoặc chỉ dùng trong mục đích được phép; không nên báo là đã xóa.
- **Ẩn danh hóa thực sự:** Dữ liệu được biến đổi không còn liên quan tới cá nhân có thể được nhận diện theo đánh giá thực tế; cần xem khả năng tái nhận diện.
- **Giả danh hóa/token hóa:** Dữ liệu vẫn có thể liên kết lại với cá nhân; không mặc nhiên được coi là đã xóa.
- **Cryptographic erasure:** Vô hiệu hóa/hủy khóa trong những điều kiện thích hợp có thể khiến dữ liệu không còn giải mã được, nhưng phải chứng minh phạm vi khóa, bản sao khóa, cơ chế mã hóa và quy định áp dụng.

Định nghĩa kết thúc khác nhau theo kỹ thuật xử lý. Không chọn tên trạng thái chỉ để biến báo cáo chậm thành báo cáo nhanh.

## 7. Bản đồ phụ thuộc: xóa dữ liệu không chỉ một bảng

Một lệnh xóa trên bảng `users` không nhất thiết xóa:

- Mọi sự kiện analytics mang `user_id` hoặc mã thiết bị.
- Tệp đính kèm, ảnh, bản chép lời, metadata và kết quả OCR.
- Đơn hàng và người nhận hàng khác có thông tin liên quan.
- Bản sao trong data warehouse, chỉ mục tìm kiếm, feature store.
- Backup, log, tệp xuất phục vụ hỗ trợ khách hàng.
- Dữ liệu bên thứ ba đã nhận qua API.
- Hàng đợi gửi notification hoặc tác vụ tạo lại hồ sơ.

Vì vậy, trước khi đo hiệu quả xóa, cần có **data inventory, lineage và bản đồ owner** theo từng lớp. Nếu phát hiện một nơi lưu mới, việc hoàn tất theo phạm vi cũ có thể phải được xem xét lại.

### 7.1. Cần xác định đúng chủ thể và mục đích

Một người có thể có nhiều tài khoản; một tài khoản gia đình có dữ liệu nhiều người; một đơn hàng có cả người mua và người nhận. Quy trình xóa phải tránh:

- **Thiếu xóa:** Bỏ sót bản ghi liên quan vì hệ thống chỉ tìm theo một account ID.
- **Xóa thừa:** Xóa dữ liệu của người khác hoặc dữ liệu cần giữ vì nghĩa vụ hợp lệ.
- **Nhầm tenant:** Xóa dữ liệu của khách hàng/đơn vị khác.
- **Nhầm phạm vi mục đích:** Người dùng rút lại marketing không đồng nghĩa mọi dữ liệu giao dịch cần bị xóa.

Phép đo thời gian chỉ có nghĩa khi **định danh mục tiêu và phạm vi dữ liệu** đã đúng. Một workflow nhanh nhưng xóa sai đối tượng là thất bại nghiêm trọng.

## 8. Kiến trúc tham chiếu cho quy trình xóa có thể đo và kiểm toán

~~~mermaid
flowchart TD
    A["Yêu cầu / dữ liệu tới hạn lưu"] --> B["Ghi nhận timestamp bất biến và mã công việc"]
    B --> C["Xác thực, phân loại phạm vi và ngoại lệ"]
    C --> D["Lập manifest các đích dữ liệu phải xử lý"]
    D --> E["Tạo tác vụ xóa theo đích, phân quyền"]
    E --> F["Database, replica, index, cache, object store"]
    E --> G["Queue, job nền và dẫn xuất"]
    E --> H["Đối tác/nhà cung cấp xử lý"]
    F --> I["Bằng chứng thực thi và kiểm tra độc lập"]
    G --> I
    H --> I
    I --> J{"Mọi điều kiện hoàn tất đã đạt?"}
    J -->|Không| K["Retry an toàn, chuyển cấp, ghi tồn đọng"]
    K --> I
    J -->|Có| L["Ghi completed_verified_at và khóa phiên bản kết luận"]
    L --> M["Phản hồi, dashboard, phân tích nguyên nhân chậm"]
    M --> N["Cải tiến kiểm soát, SLO và kiểm thử"]
~~~

**Manifest xóa** là danh sách có kiểm soát về những nơi cần xử lý trong phạm vi đã xác định, không phải một bản sao toàn bộ dữ liệu cá nhân. Mỗi tác vụ con gắn trạng thái, owner, retry, kết quả xác minh và nguyên nhân nếu không thể xử lý.

### 8.1. Trạng thái tác vụ nên đủ rõ

| Trạng thái | Ý nghĩa |
|---|---|
| `discovered` | Đã xác định dữ liệu/đích thuộc phạm vi |
| `queued` | Chờ thực thi |
| `in_progress` | Đang xử lý |
| `action_reported` | Thành phần báo đã thực hiện, chưa xác minh đầy đủ |
| `verified_deleted` | Điều kiện xóa tại đích đã được kiểm chứng |
| `verified_not_applicable` | Có bằng chứng đích không có dữ liệu thuộc phạm vi tại mốc liên quan |
| `blocked` | Lỗi, thiếu quyền hoặc phụ thuộc chưa giải quyết |
| `retained_with_basis` | Phần dữ liệu được giữ theo căn cứ đã xác định; **không gọi là đã xóa** |
| `pending_backup_purge` | Bản sao dự phòng còn chờ quy trình purge có kiểm soát; cần theo dõi riêng |

**Không** cho một job đang ở `action_reported` tự động trở thành `verified_deleted` chỉ vì HTTP response thành công. Thành phần có thể xử lý bất đồng bộ, không hoàn thành ở replica hoặc gửi thông báo chưa đảm bảo kết quả.

## 9. Khi nào được đặt mốc completed_verified_at?

Một tiêu chí kết thúc cần được định nghĩa theo **phạm vi đã phê duyệt và luật áp dụng**. Ví dụ vận hành:

1. Tất cả các đích **bắt buộc xóa trong phạm vi** đều có kết quả `verified_deleted` hoặc `verified_not_applicable` với chứng cứ phù hợp.
2. Hàng đợi và tác vụ retry không còn khả năng **tái đưa dữ liệu đã xóa trở lại** các đích đang hoạt động.
3. Các phần được giữ lại có **căn cứ, giới hạn mục đích, thời hạn và quyền truy cập** được phê duyệt và được ghi riêng.
4. Các bản backup chưa purge theo chu kỳ được **ghi nhận minh bạch** cùng kiểm soát chống restore dữ liệu đã xóa, thời hạn dự kiến và bằng chứng purge theo chính sách.
5. Bên thứ ba đã đáp ứng tiêu chí xác minh theo hợp đồng và quy trình; phần chưa được xác minh không được tự đánh dấu thành công.
6. Tất cả trạng thái có thể được truy xuất bằng **bằng chứng tối thiểu, có phân quyền**, tránh ghi nội dung PII thô vào job history.

### 9.1. Hai mốc cần tách khi backup không thể xóa từng bản ghi ngay

Với backup bất biến hoặc snapshot được giữ theo nghĩa vụ riêng, có thể theo dõi:

- **Active-systems deletion verified:** Dữ liệu không còn được dùng/truy xuất trong hệ thống đang hoạt động; những phần được giữ hợp lệ được cô lập.
- **Backup purge verified:** Dữ liệu trong bản sao dự phòng đã được loại theo chu kỳ/quy trình được phê duyệt hoặc có biện pháp kỹ thuật đáp ứng tiêu chí đã xác định.

Nếu backup chưa purge, không nên phát biểu **“đã xóa khỏi mọi bản sao”**. Khi phản hồi người dùng, mô tả chính xác cách xử lý backup và ngoại lệ theo nghĩa vụ áp dụng, không tự tuyên bố nghĩa vụ pháp lý đã hoàn tất chỉ dựa trên việc backup chờ hết hạn.

### 9.2. Phát hiện xóa thừa và xóa nhầm

Một lệnh xóa có thể hoàn thành nhanh nhưng sai đối tượng. Cổng xác minh cần kiểm tra mục tiêu thuộc đúng chủ thể/tenant và phạm vi, có sử dụng dữ liệu giả hoặc kiểm soát phù hợp. KPI tốc độ phải luôn được xem cùng **độ chính xác của đối tượng và tính đầy đủ**.

## 10. Ví dụ mẫu trạng thái và điều kiện hoàn tất bằng TypeScript

Đoạn mã sau **minh họa quy tắc đánh giá trạng thái**, không phải hệ thống xóa thực tế. Nó giả định danh sách đích đã được xác lập, bao gồm những nơi cần xử lý. Trạng thái ngoại lệ được xử lý bằng workflow riêng.

~~~ts
type TargetState =
  | "pending"
  | "action_reported"
  | "verified_deleted"
  | "verified_not_applicable"
  | "blocked";

type DeletionTarget = {
  targetId: string;               // Mã đích, không chứa PII
  state: TargetState;
  verifiedAt?: string;            // ISO timestamp
  evidenceRef?: string;           // Vị trí bằng chứng có kiểm soát
};

type CompletionAssessment =
  | { status: "verified_complete"; completedAt: string }
  | { status: "incomplete"; reasons: string[] };

function assessCompletion(targets: DeletionTarget[]): CompletionAssessment {
  if (targets.length === 0) {
    return { status: "incomplete", reasons: ["missing-target-manifest"] };
  }

  const reasons: string[] = [];
  let latestVerification = Number.NEGATIVE_INFINITY;

  for (const target of targets) {
    const terminal =
      target.state === "verified_deleted" ||
      target.state === "verified_not_applicable";

    if (!terminal) {
      reasons.push(`target-not-verified:\${target.targetId}`);
      continue;
    }

    const verifiedMillis = target.verifiedAt
      ? Date.parse(target.verifiedAt)
      : Number.NaN;

    if (!Number.isFinite(verifiedMillis) || !target.evidenceRef) {
      reasons.push(`missing-evidence:\${target.targetId}`);
      continue;
    }

    latestVerification = Math.max(latestVerification, verifiedMillis);
  }

  return reasons.length
    ? { status: "incomplete", reasons }
    : {
        status: "verified_complete",
        completedAt: new Date(latestVerification).toISOString(),
      };
}
~~~

**Cần hiểu giới hạn:** Hàm chỉ xem trạng thái các đích đã liệt kê; nó không tự chứng minh manifest đầy đủ, bằng chứng xác thực, không còn retry, không có dữ liệu tạo mới sau xóa, không có backup chưa xử lý hay rằng ngoại lệ giữ dữ liệu hợp pháp. Những điều kiện này phải được bảo đảm ở orchestration, chính sách và kiểm toán. Trong triển khai thật, timestamp kết thúc phải là sự kiện được tạo từ **bộ điều phối tin cậy sau tất cả kiểm tra**, không lấy ngẫu nhiên từ client.

Một bài kiểm thử tốt sẽ cố ý bỏ một đích bắt buộc khỏi manifest và xác nhận hệ thống **không chốt hoàn tất** nếu danh mục hệ thống nguồn nói rằng đích đó phải tồn tại.

## 11. Độ trễ xóa: dùng đúng percentile và mẫu số

Mức trung bình (*mean*) dễ bị kéo lệch bởi vài yêu cầu rất chậm; median (*p50*) phản ánh giá trị ở giữa; p95/p99 giúp nhìn đuôi phân phối.

| Chỉ số | Trả lời câu hỏi nào? | Lưu ý |
|---|---|---|
| **p50** | Một nửa số yêu cầu đã hoàn tất trong bao lâu? | Có thể che những trường hợp cực kỳ chậm |
| **p95** | Khoảng 95% yêu cầu đã hoàn tất có thời gian không vượt quá mức nào? | Phụ thuộc cách tính percentile và kích thước mẫu |
| **p99** | Đuôi chậm nhất của các yêu cầu hoàn tất ra sao? | Rất nhiễu khi mẫu nhỏ |
| **Trung bình** | Tổng thời lượng chia số yêu cầu hoàn tất | Bị ảnh hưởng mạnh bởi trường hợp ngoại lệ |
| **Tỷ lệ đúng hạn** | Bao nhiêu yêu cầu đạt deadline theo định nghĩa? | Phải tính cả yêu cầu đã hoàn tất muộn, không chỉ chưa xong |
| **Backlog đang mở** | Có bao nhiêu yêu cầu chưa đạt tiêu chí hoàn tất? | Không được ẩn khỏi dashboard thời gian |
| **Tuổi yêu cầu đang mở** | Những yêu cầu đang chờ đã tồn tại bao lâu? | Phát hiện nhóm sắp quá hạn hoặc kẹt |
| **Tỷ lệ có chứng cứ** | Bao nhiêu kết quả tuyên bố xong có đủ xác minh? | Tránh biến trạng thái job thành chứng nhận |

### 11.1. Ví dụ p50 và p95

Giả sử 10 yêu cầu **đã hoàn tất và được kiểm chứng** có thời gian tính theo giờ:

~~~text
2, 4, 6, 9, 12, 20, 24, 48, 60, 72
~~~

Theo cách tính percentile nội suy liên tục thường gặp:

- `p50 = (12 + 20) / 2 = 16 giờ`.
- `p95 ≈ 66,6 giờ` (nội suy giữa 60 và 72 giờ).

Nhưng **10 mẫu quá ít để diễn giải p99 đáng tin**. Và nếu còn ba yêu cầu mở đã chờ 100 giờ, chỉ báo p95 của 10 yêu cầu hoàn tất sẽ **không phản ánh ba trường hợp đó**. Vì vậy luôn xem percentile cùng backlog, tuổi yêu cầu mở và số lượng mẫu.

### 11.2. Không so sánh percentile khác định nghĩa

Một dashboard đo từ `first_delete_started_at` tới `primary_deleted_at` không thể so trực tiếp với dashboard đo từ `received_at` tới `completed_verified_at`. Nếu thay định nghĩa hoặc phạm vi, phải ghi phiên bản metric và chú thích sự thay đổi.

## 12. Công thức các chỉ số vận hành

### 12.1. Tỷ lệ hoàn tất có xác minh

Trong một tập yêu cầu đủ điều kiện đã được định nghĩa:

\[
\text{Verified completion rate}
=
\frac{\text{Số yêu cầu đã đạt đủ tiêu chí xác minh}}
{\text{Tổng yêu cầu thuộc tập đang xét}}
\times 100\%
\]

Không tự loại yêu cầu lỗi, treo hoặc quá hạn ra khỏi mẫu số chỉ vì chúng chưa có timestamp hoàn tất. Tuy nhiên cần phân biệt yêu cầu **bị từ chối hợp lệ**, yêu cầu trùng hoặc không thuộc phạm vi nghĩa vụ, và giữ thống kê riêng có lý do để tránh làm sai mẫu số.

### 12.2. Tỷ lệ đúng hạn

Với một cohort yêu cầu có deadline đã xác định và đã đến thời điểm đánh giá:

\[
\text{On-time rate}
=
\frac{\text{Số yêu cầu được xác minh hoàn tất trước hoặc đúng hạn}}
{\text{Tổng yêu cầu thuộc cohort đủ điều kiện đã đến hạn}}
\times 100\%
\]

Đừng cho một yêu cầu chưa hoàn tất nhưng còn thời gian tới hạn vào nhóm “đúng hạn” như thể đã hoàn thành. Có thể báo tỷ lệ **đã hoàn tất đúng hạn**, **chưa đến hạn**, **quá hạn đang mở** và **hoàn tất muộn** riêng.

### 12.3. Tỷ lệ tồn đọng quá hạn

\[
\text{Overdue open rate}
=
\frac{\text{Yêu cầu đang mở và đã qua deadline}}
{\text{Tổng yêu cầu đang mở}}
\times 100\%
\]

Chỉ số này nên xem cùng **số lượng tuyệt đối** để không bị tỷ lệ phần trăm che khuất khi mẫu số nhỏ. Không bao gồm yêu cầu đã hoàn tất muộn vào tử số *đang mở*, nhưng phải ghi riêng trong chỉ số **late completion**.

### 12.4. Tỷ lệ xác minh tại từng đích

Ví dụ:

\[
\text{Target verification rate}
=
\frac{\text{Đích phải xử lý đã xác minh xong}}
{\text{Tổng đích phải xử lý theo manifest}}
\times 100\%
\]

Đây chỉ là **tỷ lệ các đích**, không phải tỷ lệ **các yêu cầu** được hoàn tất. Một yêu cầu có ba đích, hai đích xong và một đích lỗi vẫn là **chưa hoàn tất**, dù tỷ lệ đích đã xác minh là 66,7%.

## 13. Tránh bẫy thống kê: những yêu cầu chưa hoàn tất cũng phải được thấy

### 13.1. Survivorship bias

Nếu truy vấn percentile chỉ lấy bản ghi có `completed_at IS NOT NULL`, hệ thống có thể trông càng nhanh khi các yêu cầu khó **không bao giờ kết thúc**. Đây là thiên lệch khi chỉ đo các mẫu đã hoàn thành.

Biện pháp:

- Hiển thị **backlog hiện tại** theo tuổi, loại dữ liệu, owner và điểm nghẽn.
- Duy trì **cohort theo ngày/tuần nhận yêu cầu**, không chỉ theo ngày hoàn tất.
- Báo số đã hoàn tất, số đang mở, số quá hạn và số có ngoại lệ cho mỗi cohort.
- Với phân tích thời gian đến sự kiện nâng cao, cân nhắc phương pháp xử lý mẫu **chưa có thời điểm kết thúc (right-censored)**; không trình bày percentile hoàn tất như toàn bộ phân phối nếu chưa xử lý kiểm duyệt.
- Theo dõi sự thay đổi phạm vi và cách phân loại khi quy trình cải tiến.

### 13.2. Không reset đồng hồ qua retry

Nếu một yêu cầu tới ngày 1, job thất bại ngày 2 và được tạo lại ngày 3, hệ thống không được báo thời gian xử lý từ ngày 3 như thể đó là yêu cầu mới. Có thể đo **thời gian lần retry** riêng, nhưng tổng thời gian vẫn bắt đầu từ sự kiện kích hoạt ban đầu theo định nghĩa.

### 13.3. Chia nhỏ một yêu cầu không được làm nhỏ giả tạo thời gian

Một yêu cầu xóa tài khoản có thể sinh 25 tác vụ con. Trung bình thời gian 25 task không tương đương thời gian hoàn tất **một yêu cầu của cá nhân**. Cần có ít nhất hai tầng số liệu: **request-level** và **target/task-level**.

## 14. Ví dụ SQL: đo p50/p95 và quá hạn có tính yêu cầu mở

Ví dụ PostgreSQL giả định bảng:

- `deletion_requests(request_id, request_kind, received_at, due_at, completed_verified_at, disposition)`.
- `disposition = 'in_scope'` là tập yêu cầu được xác định cần xử lý theo phạm vi đánh giá.
- Mốc `:as_of`, `:start_at`, `:end_at` là tham số có kiểu thời gian phù hợp, được cung cấp bởi ứng dụng báo cáo.

~~~sql
-- Ví dụ thống kê theo cohort ngày nhận yêu cầu.
-- Không dùng truy vấn này để tự quyết định nghĩa vụ pháp lý.
WITH cohort AS (
  SELECT
    request_id,
    received_at,
    due_at,
    completed_verified_at
  FROM deletion_requests
  WHERE disposition = 'in_scope'
    AND received_at >= :start_at
    AND received_at < :end_at
    AND received_at <= :as_of
),
durations AS (
  SELECT
    *,
    EXTRACT(EPOCH FROM (completed_verified_at - received_at)) / 3600.0
      AS duration_hours
  FROM cohort
)
SELECT
  COUNT(*) AS cohort_requests,
  COUNT(*) FILTER (
    WHERE completed_verified_at IS NOT NULL
      AND completed_verified_at <= :as_of
  ) AS verified_completed,
  COUNT(*) FILTER (
    WHERE completed_verified_at IS NULL
  ) AS still_open,
  COUNT(*) FILTER (
    WHERE completed_verified_at IS NULL
      AND due_at < :as_of
  ) AS overdue_open,
  COUNT(*) FILTER (
    WHERE completed_verified_at IS NOT NULL
      AND completed_verified_at > due_at
      AND completed_verified_at <= :as_of
  ) AS completed_late,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY duration_hours
  ) FILTER (
    WHERE completed_verified_at IS NOT NULL
      AND completed_verified_at <= :as_of
  ) AS completed_only_p50_hours,
  PERCENTILE_CONT(0.95) WITHIN GROUP (
    ORDER BY duration_hours
  ) FILTER (
    WHERE completed_verified_at IS NOT NULL
      AND completed_verified_at <= :as_of
  ) AS completed_only_p95_hours
FROM durations;
~~~

**Giới hạn bắt buộc ghi cạnh báo cáo:**

1. `completed_only_p95_hours` chỉ tính **các yêu cầu đã hoàn tất**, không bao gồm yêu cầu còn mở.
2. Truy vấn giả định `completed_verified_at` không chứa thời gian tương lai và `disposition` đã được quản trị đúng; nếu có trạng thái hoàn tất lỗi/cần mở lại, phải làm rõ quy tắc.
3. Nếu đã hoàn thành **sau** mốc `:as_of`, truy vấn không được dùng bản ghi cập nhật sau thời điểm đó để mô phỏng dashboard lịch sử. Cần snapshot trạng thái theo thời gian hoặc event log đáng tin cậy; nếu không, phép đếm `still_open` lịch sử có thể sai.
4. `due_at` phải được tính từ quy tắc áp dụng cho từng yêu cầu, không tự suy từ một con số cố định.
5. Nếu có nhiều loại xóa, quốc gia và mức rủi ro khác nhau, nên tách cohort để tránh một tập dễ hoàn thành che khuất tập khó.

Một thiết kế báo cáo tốt có thể tính các mốc trên từ **event ledger bất biến theo phiên bản**, để truy xuất được dashboard tại một ngày quá khứ mà không nhầm với dữ liệu đã được cập nhật sau đó.

## 15. Chỉ tiêu SLO và “error budget” cho quy trình xóa

Ví dụ giả định tổ chức chọn mục tiêu nội bộ:

> “Ít nhất 95% yêu cầu xóa dữ liệu theo chính sách lưu giữ trong nhóm A phải được **xác minh hoàn tất ở các hệ thống hoạt động liên quan** trong 24 giờ kể từ khi đến hạn; không có yêu cầu nào thuộc nhóm có deadline pháp lý bị bỏ qua để đạt mục tiêu đó.”

Đây là **mục tiêu nội bộ minh họa**, không phải thời hạn luật định.

Muốn dùng chỉ tiêu, cần ghi:

- Nhóm yêu cầu nào thuộc mẫu số; có bao gồm dữ liệu nhạy cảm và yêu cầu bên thứ ba không?
- Mốc bắt đầu là `retention_due_at` hay `received_at`?
- Mốc hoàn tất có bao gồm backup hoặc được theo dõi bằng một cam kết riêng?
- Trường hợp giữ lại hợp lệ được phân loại và báo ra sao?
- Khoảng trễ do nhà cung cấp và job lỗi có được tính hay không?
- Nhóm owner nào nhận cảnh báo khi tiến sát hạn?

**Error budget** là phần không đạt mục tiêu SLO mà tổ chức theo dõi để ưu tiên cải tiến, **không phải giấy phép xử lý quá hạn pháp luật hay để tồn tại rủi ro không được phép**. Một ngoại lệ chứa dữ liệu trẻ em hoặc dữ liệu sức khỏe có thể cần chuyển cấp ngay dù tổng tỷ lệ SLO vẫn rất đẹp.

### 15.1. Ưu tiên theo tác động

Không nên chỉ xếp hàng theo thứ tự nhận (*FIFO*) nếu có yêu cầu gần deadline pháp lý, dữ liệu nhạy cảm, dấu hiệu lộ thông tin hoặc một nhà cung cấp không phản hồi. Có thể dùng hàng đợi ưu tiên có kiểm soát, ghi lý do và tránh bỏ đói những yêu cầu bình thường.

### 15.2. Không cải thiện chỉ số bằng cách thay định nghĩa

Các cách “cải thiện” sai:

- Đổi `received_at` thành `work_queued_at`.
- Đưa yêu cầu khó sang trạng thái `excluded` không có căn cứ.
- Đánh dấu hoàn tất ngay khi gửi lệnh tới vendor.
- Xóa tạm bản ghi khỏi UI nhưng giữ mọi bản sao.
- Gộp thời hạn backup chưa purge vào lời khẳng định xóa hoàn tất.
- Chỉ công bố p50 hoặc số job thành công và giấu backlog.

Chỉ số phải giúp **phát hiện sự thật để cải tiến**, không trở thành mục tiêu để chỉnh số liệu.

## 16. Nhà cung cấp và hệ thống ngoài phạm vi quản trị trực tiếp

Xóa dữ liệu trong CRM, công cụ marketing, hỗ trợ khách hàng hoặc hệ thống phân tích bên thứ ba thường có các bước bổ sung:

1. Xác định nhà cung cấp **đã nhận chính xác loại dữ liệu nào**, từ thời điểm nào, theo mục đích nào.
2. Phân biệt dữ liệu nhà cung cấp xử lý **theo chỉ dẫn của tổ chức** với dữ liệu có thể được xử lý theo vai trò/căn cứ khác.
3. Gửi yêu cầu qua kênh được phê duyệt, có mã tham chiếu, phạm vi và thời hạn áp dụng.
4. Ghi `vendor_request_sent_at`, `vendor_action_reported_at` và `vendor_verified_at` riêng.
5. Xác nhận kết quả bằng API hoặc bằng chứng có kiểm soát; một email trả lời “đã nhận” chưa chắc là bằng chứng xóa.
6. Theo dõi ngoại lệ, bản sao, backup và giới hạn mà nhà cung cấp đã công bố; chuyển cấp nếu không có chứng cứ đúng hạn.
7. Cập nhật hợp đồng và yêu cầu kỹ thuật khi phát hiện điểm nghẽn lặp lại.

Nếu đối tác không cung cấp khả năng xóa hoặc xác minh phù hợp mục đích và nghĩa vụ, **rủi ro cần được giải quyết từ lựa chọn nhà cung cấp và kiến trúc**, không chỉ thêm một dòng “vendor pending” vào dashboard vô thời hạn.

## 17. Backup, restore và nguy cơ dữ liệu “hồi sinh”

Backup là phần dễ gây nhầm giữa khả năng phục hồi hệ thống và quyền riêng tư. Một snapshot bất biến có thể không hỗ trợ xóa từng bản ghi mà không phá hỏng khả năng khôi phục hoặc vi phạm một nghĩa vụ giữ lại hợp lệ.

### 17.1. Kiểm soát thường cần xem xét

- Lập danh mục loại backup, nơi lưu, quyền đọc, thời hạn và điều kiện hết hạn.
- Giới hạn truy cập backup; mã hóa và quản lý khóa phù hợp.
- Ngăn việc dùng backup cho mục đích phân tích hoặc truy cập thường ngày ngoài phạm vi.
- Ghi trạng thái xóa/hạn chế theo yêu cầu để **áp lại các quyết định khi phục hồi**, trước khi hệ thống được đưa vào phục vụ hoặc xử lý dữ liệu bình thường.
- Xóa bản sao dự phòng khi đến hạn theo chính sách, có bằng chứng ở mức khả thi.
- Diễn tập **restore rồi tái áp dụng deletion tombstone**, không chỉ diễn tập phục hồi dữ liệu.

### 17.2. Ví dụ rủi ro hồi sinh

~~~text
Ngày 01: Người dùng yêu cầu xóa; dữ liệu được xóa khỏi database chính.
Ngày 03: Replica và index đã được xử lý.
Ngày 10: Hệ thống restore snapshot cũ có hồ sơ người dùng.
Ngày 10: Nếu không tái áp dụng quyết định xóa, hồ sơ có thể xuất hiện lại.
~~~

Không coi “đã xóa ở ngày 03” là bền vững nếu kiến trúc cho phép phục hồi dữ liệu sai mà không có cổng kiểm tra. Cần kiểm tra luồng restore và kiểm soát các job có thể ghi lại dữ liệu.

### 17.3. Báo cáo trung thực về backup

Một mô hình đo lường có thể tách:

- **Thời gian loại khỏi hệ thống hoạt động và chặn xử lý tiếp**.
- **Thời gian đảm bảo backup không thể làm dữ liệu tái xuất** theo kiểm soát khôi phục.
- **Thời gian purge bản sao dự phòng** theo chu kỳ.

Cách giải thích cuối cùng trong thông báo đối với cá nhân phải được đánh giá theo luật áp dụng và khả năng kỹ thuật thực tế; không tự xem việc “còn trong backup” luôn được phép hoặc luôn là vi phạm.

## 18. Hàng đợi, retry, hệ thống offline và dữ liệu được tạo lại

### 18.1. Xóa phải idempotent

Một yêu cầu xóa có thể được gửi lặp lại do timeout. Thao tác nên **idempotent**: lặp lại không tạo lại dữ liệu hoặc phá hỏng trạng thái của chủ thể khác. Khi một đích báo “không còn dữ liệu”, vẫn cần xác minh đó đúng phạm vi và không phải lỗi truy vấn.

### 18.2. Chống xử lý thông điệp cũ sau xóa

Nếu một message `profile-updated` được tạo trước yêu cầu xóa nhưng xử lý sau đó, nó có thể tạo lại hồ sơ. Cần quy tắc thứ tự sự kiện, version hoặc tombstone để chặn việc phục hồi dữ liệu ngoài ý muốn. Dữ liệu tombstone cũng là dữ liệu có thể liên quan tới cá nhân và phải được tối thiểu hóa, quản lý thời hạn và mục đích.

### 18.3. Thiết bị offline

Ứng dụng di động có thể giữ cache hoặc dữ liệu offline. Khi nhận lựa chọn xóa, hệ thống cần quy định việc đồng bộ trạng thái, cơ chế hết hạn và xử lý dữ liệu trên thiết bị mà tổ chức thực sự có thể quản lý. Không hứa “đã xóa trên mọi thiết bị” nếu không thể kiểm chứng một thiết bị không kết nối.

### 18.4. Thao tác thất bại

Khi một đích lỗi, hệ thống nên:

- Ghi mã lỗi kỹ thuật không chứa PII thô.
- Duy trì mốc `received_at` gốc và deadline.
- Retry với backoff và giới hạn hợp lý, tránh liên tục làm tăng tác động.
- Có owner và tuyến chuyển cấp khi lỗi kéo dài.
- Giữ trạng thái yêu cầu là **chưa hoàn tất** trong phạm vi điều kiện còn thiếu.
- Kiểm tra lại sau khi sửa, thay vì chỉ đóng ticket vì retry trả HTTP 202.

## 19. Đo lỗi và kiểm tra tính đúng của thao tác xóa

Tốc độ không được lấn át tính đầy đủ và tính chính xác. Hãy xây ma trận kiểm thử gồm cả happy path và tình huống cạnh tranh.

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| DEL-01 | Một người dùng có dữ liệu ở DB chính và replica | Chỉ hoàn tất khi cả hai đích trong phạm vi được xác minh |
| DEL-02 | Cache giữ bản sao sau khi DB đã xóa | Không thể đọc dữ liệu cũ qua API/cache; nếu còn thì trạng thái chưa hoàn tất |
| DEL-03 | Search index cập nhật chậm | Không báo hoàn tất sớm; theo dõi độ trễ |
| DEL-04 | Vendor trả “đã nhận”, chưa có kết quả xóa | Trạng thái đang chờ; có thời hạn và chuyển cấp |
| DEL-05 | Job lỗi rồi retry | Dùng timestamp gốc; không tạo yêu cầu mới làm nhỏ thời gian |
| DEL-06 | Worker xử lý sự kiện cũ sau khi xóa | Không tái tạo dữ liệu đã xóa trái chính sách |
| DEL-07 | Restore backup cũ | Có cổng tái áp dụng quyết định xóa và xác minh trước khi phục vụ |
| DEL-08 | Người dùng có hai tài khoản | Ánh xạ và phạm vi đúng theo quyền, không xóa thiếu hoặc quá phạm vi |
| DEL-09 | Tài khoản gia đình có nhiều chủ thể | Không xóa nhầm dữ liệu của người không thuộc yêu cầu |
| DEL-10 | Dữ liệu cần giữ theo căn cứ pháp lý riêng | Có quyết định, hạn chế xử lý và phản hồi đúng; không báo xóa toàn bộ |
| DEL-11 | Hai yêu cầu xóa trùng | Idempotent; không nhân đôi bộ đếm hoàn tất |
| DEL-12 | Thiết bị offline gửi đồng bộ cũ | Không làm hồ sơ bị xóa xuất hiện lại trong hệ thống hoạt động |
| DEL-13 | Đến kỳ purge retention hàng loạt | Tính đúng cohort và không bỏ sót object/file dẫn xuất |
| DEL-14 | Yêu cầu hoàn tất sau deadline | Vẫn ghi là hoàn tất muộn trong thống kê, không reset due_at |
| DEL-15 | Truy vấn dashboard chỉ tính các bản ghi đã đóng | Báo cáo vẫn hiện backlog, tuổi yêu cầu đang mở |
| DEL-16 | Bản export/HAR chứa dữ liệu nhạy cảm | Bằng chứng kiểm thử không làm rò dữ liệu thật |

### 19.1. Kiểm thử âm tính quan trọng thế nào?

Một câu lệnh `DELETE` trả “1 row affected” chỉ chứng minh có một hàng bị tác động trong một giao dịch, không chứng minh mọi bản sao/đường truy cập đều đã xử lý. Kiểm thử âm tính nên dùng dữ liệu giả và xác nhận không còn truy xuất được dữ liệu tại các đường đã được liệt kê, trong thời điểm phù hợp với chính sách. Chỉ dựa vào một truy vấn ở DB chính là thiếu.

### 19.2. Đo tính đúng trước khi tối ưu thời gian

Nếu 99% job xong trong 5 phút nhưng 10% người dùng vẫn tìm được dữ liệu ở search index vì manifest thiếu, thì công việc ưu tiên là **sửa độ bao phủ và điều kiện hoàn tất**, không phải tăng số worker để đạt 3 phút.

## 20. Dashboard hiệu quả: trả lời được cả tốc độ lẫn sự thật

Một dashboard vận hành có thể có bốn lớp:

### 20.1. Lớp tổng quan

- Số yêu cầu nhận theo ngày/tuần, tách DSAR và retention.
- Số đã xác minh hoàn tất; số chưa hoàn tất; số từ chối/hạn chế hợp lệ.
- Tỷ lệ đúng hạn, tỷ lệ quá hạn hiện tại và số yêu cầu cần chuyển cấp.
- p50/p95 của **những yêu cầu đã hoàn tất**, kèm kích thước mẫu.

### 20.2. Lớp phân rã

- Thời gian triage, queue, thao tác ở nguồn, đồng bộ replica/index/cache và xác minh vendor.
- Nhóm dữ liệu: hồ sơ, vị trí, sức khỏe, log, hình ảnh và dữ liệu trẻ em.
- Owner/hệ thống: tìm điểm nghẽn theo nhóm chịu trách nhiệm mà không cần tiết lộ danh tính cá nhân.
- Yêu cầu có backup chưa purge và ngày dự kiến xử lý theo chính sách.

### 20.3. Lớp độ tin cậy

- Tỷ lệ tác vụ có bằng chứng, tỷ lệ manifest đầy đủ, kết quả đối soát.
- Tỷ lệ quyền trả về trạng thái `blocked`, retry lặp lại và chờ xác nhận đối tác.
- Số sự cố dữ liệu hồi sinh sau restore hoặc event cũ.
- Phần hệ thống chưa kiểm kê và thay đổi nguồn dữ liệu chưa cập nhật workflow.

### 20.4. Lớp hành động

- Danh sách ticket cần xử lý theo ID nội bộ, tuổi, độ ưu tiên, owner và deadline.
- Cảnh báo sắp đến hạn, quá hạn và vendor không phản hồi.
- Hạng mục cải tiến, biện pháp kiểm chứng và ngày xác nhận hiệu quả.

**Không đưa email, tên, số giấy tờ, tọa độ hoặc nội dung hồ sơ vào bảng tổng quan rộng.** Người điều tra cần chi tiết cá nhân phải tra cứu theo kênh được phân quyền, có audit và chỉ hiện dữ liệu cần thiết.

## 21. Phân tích nguyên nhân gốc và vòng lặp cải tiến

Khi p95 tăng hoặc backlog kéo dài, không nên chỉ tăng cấu hình timeout hoặc số worker rồi coi là xong. Cần phân tích **đích nào làm chậm, lý do nào lặp lại và tác động đến người dùng ra sao**.

Một quy trình cải tiến:

1. **Phát hiện:** Cảnh báo p95 vượt ngưỡng nội bộ, tỷ lệ quá hạn tăng hoặc một vendor còn pending lâu.
2. **Khoanh vùng:** Tách theo loại yêu cầu, cohort nhận, đích, độ nhạy và phiên bản hệ thống.
3. **Đo nguyên nhân:** Chờ xác minh danh tính, thiếu inventory, job bị nghẽn, quyền xóa chưa cấp, API vendor chậm, backup hoặc retry loop?
4. **Tìm thay đổi thiết kế:** Xóa ngay tại nguồn thay vì đợi batch, giảm số bản sao cần tạo, chuẩn hóa API xóa, TTL hợp lý, tách kênh ưu tiên.
5. **Đánh giá rủi ro:** Thay đổi nào có thể xóa nhầm hoặc làm mất bằng chứng phải được rà soát; không đánh đổi tính đúng lấy tốc độ.
6. **Triển khai thử:** Dùng tài khoản và dữ liệu giả, đo trước/sau cùng định nghĩa metric.
7. **Theo dõi:** Kiểm tra cohort mới, backlog cũ, retry và tần suất lỗi.
8. **Tài liệu hóa:** Cập nhật inventory, DPIA/PIA khi cần, chính sách retention, quy trình quyền chủ thể và runbook.

### 21.1. Phân biệt cải tiến thực và “cải tiến trên dashboard”

Nếu tốc độ tốt hơn vì loại yêu cầu chậm khỏi dữ liệu đo, đó không phải cải tiến. Một thay đổi đáng tin phải đồng thời tăng **tỷ lệ hoàn tất đúng, có bằng chứng**, giảm backlog/độ trễ và không tăng các lỗi xóa nhầm, xóa thiếu hoặc dữ liệu hồi sinh.

### 21.2. Kiểm soát thay đổi dữ liệu

Bất cứ khi nào thêm dịch vụ, bảng mới, đối tác hay mô hình AI có thể lưu hoặc suy luận dữ liệu cá nhân, checklist phát hành cần hỏi: **“Đường xóa của dữ liệu mới nằm ở đâu, ai sở hữu, làm thế nào để kiểm chứng và phép đo có bao gồm nó chưa?”** Nếu câu trả lời chưa có, tiêu chí hoàn tất xóa cũ không còn đầy đủ.

## 22. Tình huống thực hành: xóa tài khoản học tập và dữ liệu liên quan

**Bối cảnh giả định:** Một nền tảng học tập hỗ trợ tài khoản người lớn và trẻ em theo phạm vi dịch vụ. Khi có yêu cầu xóa hợp lệ, hệ thống cần đánh giá dữ liệu hồ sơ, lịch sử bài học, event analytics, file bài nộp, email marketing, backup và một nhà cung cấp xử lý file.

### 22.1. Trước khi cải tiến

Nhóm kỹ thuật báo cáo:

> “Thời gian xóa trung bình chỉ 0,8 giây.”

Nhưng phép đo được lấy từ thời gian `DELETE FROM users`. Những điều sau chưa được kiểm tra:

- Search index hiển thị hồ sơ cũ trong vài giờ.
- File bài nộp có thể còn trong object storage.
- Một job marketing đã được xếp lịch tiếp tục gửi thư.
- Nhà cung cấp OCR giữ file và bản trích dữ liệu.
- Backup có khả năng phục hồi hồ sơ đã xóa.
- Một yêu cầu có thể liên quan hồ sơ của trẻ, yêu cầu thẩm quyền và lưu giữ khác.

### 22.2. Thiết kế đo lường mới

Nhóm thống nhất:

- Ghi `received_at` ngay khi nhận yêu cầu, kèm mã công việc không chứa PII.
- Xác thực thẩm quyền và phân loại dữ liệu được yêu cầu, dữ liệu giữ lại hợp lệ.
- Tạo manifest đích: profile DB, learning DB, search, object storage, marketing provider, OCR provider, queue và kiểm soát backup.
- Đo từng `target_verified_at`, lập timeout, retry và chuyển cấp rõ.
- Chỉ chốt `completed_verified_at` cho **phạm vi xóa đã được xác minh**.
- Theo dõi **backup purge** riêng, ghi giới hạn trong phản hồi theo quy định và không hứa “mọi bản sao đã bị xóa” khi chưa có bằng chứng.
- Bảo vệ dữ liệu nhận diện trẻ/người đại diện trong hồ sơ điều tra.

### 22.3. Kết quả minh họa

| Hạng mục | Trước cải tiến | Sau cải tiến |
|---|---|---|
| Thời gian báo cáo | 0,8 giây chỉ tại DB chính | Thời gian end-to-end theo yêu cầu và phạm vi |
| Đích được bao phủ | Một bảng | DB, index, file, queue, vendor và backup workflow |
| Yêu cầu chưa xong | Không xuất hiện trong báo cáo | Hiển thị theo tuổi, owner và deadline |
| Xác nhận vendor | Không có | Có trạng thái chờ, xác nhận và bằng chứng |
| Ngăn dữ liệu hồi sinh | Chưa kiểm tra | Diễn tập restore và replay queue |
| Rủi ro xóa nhầm | Không đo | Kiểm tra tenant, chủ thể và loại dữ liệu |
| Báo cáo quyền riêng tư | “Đã xóa mọi nơi” | Trình bày đúng phạm vi, ngoại lệ và những bản sao còn theo quy trình |

### 22.4. Kết luận tình huống

“0,8 giây” là một chỉ số kỹ thuật hữu ích cho **một thao tác**, nhưng không phải **thời gian hoàn tất xóa dữ liệu**. Sau cải tiến, thời gian công bố có thể tăng lên vì **đo đúng hơn**, đồng thời rủi ro thực tế được kiểm soát tốt hơn. Đây là cải tiến về tính trung thực và trách nhiệm giải trình, không phải suy giảm năng lực.

## 23. Bài tập thực hành

### Bài tập A — Chọn thời điểm kết thúc

Một yêu cầu đến lúc 09:00; DB xóa lúc 09:02; search index cập nhật lúc 10:30; nhà cung cấp xác nhận lúc 17:00; backup chờ purge theo lịch.

**Câu hỏi:** Có thể báo “hoàn tất sau 2 phút” không? Những mốc nào cần công bố và giám sát?

**Gợi ý:** 2 phút chỉ là latency DB chính. Xác minh từng đích, kiểm tra nghĩa vụ và phạm vi, xác định trạng thái backup riêng; chỉ tuyên bố hoàn tất phần được chứng minh, không gộp ngầm các bản sao chưa xử lý.

### Bài tập B — Chỉ số p95 đánh lừa

Có 95 yêu cầu hoàn tất trong 4 giờ; 5 yêu cầu chưa hoàn tất đã quá hạn 10 ngày. Dashboard chỉ báo p95 của yêu cầu hoàn tất là 4 giờ.

**Câu hỏi:** Chỉ số này nói được và không nói được điều gì? Nên thêm chỉ số nào?

**Gợi ý:** Nó phản ánh thời gian của nhóm đã hoàn tất, không phản ánh nhóm mở. Thêm cohort theo ngày nhận, số đang mở, số quá hạn, tuổi yêu cầu mở, trạng thái đích lỗi và tỷ lệ hoàn tất có xác minh.

### Bài tập C — Dữ liệu hồi sinh

Một hệ thống restore backup từ tháng trước và dữ liệu của người đã yêu cầu xóa xuất hiện lại.

**Câu hỏi:** Điểm kiểm soát nào đã thiếu? Điều này ảnh hưởng thế nào đến đánh giá hoàn tất xóa?

**Gợi ý:** Cần quy trình tái áp dụng deletion tombstone và xác minh sau restore trước khi phục vụ; điều tra tác động, sửa runbook, kiểm thử hồi quy và đánh giá lại độ tin cậy của kết luận trước đây.

### Bài tập D — Nhà cung cấp trả email xác nhận

Vendor trả “đã nhận yêu cầu” trong vòng 2 giờ, nhưng không cung cấp thông tin tác vụ xóa hoặc kết quả kiểm tra.

**Câu hỏi:** Có thể dùng timestamp email làm `vendor_verified_at` không? Làm thế nào giảm điểm nghẽn?

**Gợi ý:** Không nên nhầm thời điểm tiếp nhận với bằng chứng hoàn tất; cần định nghĩa acknowledgement đủ mạnh, API kiểm tra, hợp đồng, hạn phản hồi và tuyến chuyển cấp; xem xét thiết kế giảm dữ liệu gửi cho vendor.

### Bài tập E — Yêu cầu có ngoại lệ giữ lại

Một khách hàng yêu cầu xóa toàn bộ dữ liệu, nhưng một phần thông tin giao dịch phải được giữ theo nghĩa vụ phù hợp.

**Câu hỏi:** Ghi kết quả và thời gian ra sao để không nhầm lẫn?

**Gợi ý:** Tách phần được xóa, phần giữ lại có căn cứ và hạn chế xử lý, phản hồi người dùng, lưu bằng chứng quyết định và không dùng trạng thái “đã xóa tất cả”.

## 24. Checklist vận hành và đo lường

- [ ] Đã định nghĩa chính xác yêu cầu nào tính vào metric và mốc thời gian bắt đầu/kết thúc.
- [ ] Tách thời hạn pháp luật, hạn phản hồi, SLA/SLO nội bộ và tuổi tác vụ kỹ thuật.
- [ ] Có inventory, lineage và owner cho database, replica, index, cache, log, file, job, vendor và backup.
- [ ] Mỗi yêu cầu có phạm vi, chủ thể/tenant, mục đích và phần giữ lại hợp lệ được quyết định đúng thẩm quyền.
- [ ] Manifest đầy đủ các đích cần xử lý và có mã đích riêng, không chứa PII thô.
- [ ] `completed_verified_at` chỉ được tạo khi đạt các tiêu chí có chứng cứ cho phạm vi đó.
- [ ] Không coi HTTP 200, xóa khỏi UI hoặc xóa DB chính là bằng chứng xóa mọi nơi.
- [ ] Có kiểm soát retry/idempotency, chống dữ liệu tái xuất qua queue, sync và restore.
- [ ] Backup và các phần được phép giữ lại có trạng thái, kiểm soát, hạn lưu và báo cáo rõ.
- [ ] Có cơ chế xác minh nhà cung cấp, không nhầm nhận yêu cầu với kết quả xóa.
- [ ] Dashboard có p50/p95, số mẫu, số đang mở, tuổi yêu cầu mở, đúng hạn và quá hạn.
- [ ] Dashboard theo cohort nhận yêu cầu, không chỉ theo ngày job hoàn tất.
- [ ] Không reset timestamp gốc hoặc loại yêu cầu khó khỏi mẫu số để đạt SLO.
- [ ] Có cảnh báo gần hạn, quá hạn, tác vụ bị chặn, vendor không phản hồi và dữ liệu hồi sinh.
- [ ] Có kiểm thử xóa nhầm, sai tenant, dữ liệu nhiều tài khoản, ngoại lệ giữ lại và backup restore.
- [ ] Có bảo vệ bằng chứng điều tra; chỉ ghi mã tham chiếu và dữ liệu cần thiết.
- [ ] Có quy trình báo cáo, xử lý và đánh giá lại khi hệ thống thêm nguồn dữ liệu mới.
- [ ] Chủ sở hữu rủi ro, SLA nội bộ và quy trình chuyển cấp đã được xác định.
- [ ] Chỉ báo cáo “đã hoàn tất” trong phạm vi thực sự xác minh, tránh phát biểu vượt bằng chứng.
- [ ] Các cải tiến được đo trước/sau bằng cùng định nghĩa và không làm tăng lỗi xóa thiếu hoặc xóa thừa.

## 25. Ghi nhớ

**Thời gian hoàn tất xóa dữ liệu không phải thời gian chạy một câu lệnh `DELETE`**. Nó là thời gian từ sự kiện kích hoạt phù hợp đến khi hoạt động xử lý và các bản sao **trong phạm vi nghĩa vụ đã xác định** đạt tiêu chí xử lý/xác minh được phê duyệt. Mọi ngoại lệ, bản backup còn chờ purge hoặc nhà cung cấp chưa xác minh phải được ghi riêng và mô tả trung thực.

Đo lường tốt đòi hỏi **đúng định nghĩa, đúng mẫu số, đúng bằng chứng và đúng phạm vi**. Hãy xem p50/p95 cùng backlog, tuổi yêu cầu đang mở, tỷ lệ quá hạn và chất lượng xóa; sau đó dùng các điểm nghẽn để cải thiện kiến trúc, data minimization, quản lý chia sẻ, lưu giữ và thực hiện quyền của chủ thể dữ liệu. Đây là phần thực hành của Privacy by Design và trách nhiệm giải trình trong học phần SECURITY_DATA_PROTECTION_PRIVACY.

### Tài liệu tham khảo định hướng

- **GDPR — Quy định (EU) 2016/679:** Điều 5 (nguyên tắc giới hạn lưu giữ và trách nhiệm giải trình), Điều 12 (minh bạch và thời hạn phản hồi yêu cầu), Điều 17 (quyền xóa và các ngoại lệ), Điều 19 (thông báo cho bên nhận trong trường hợp áp dụng), Điều 25 (theo thiết kế), Điều 28 (bên xử lý dữ liệu). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST Privacy Framework:** quản trị rủi ro quyền riêng tư theo vòng đời dữ liệu. https://www.nist.gov/privacy-framework
- **NIST SP 800-88 — Guidelines for Media Sanitization:** tham khảo phương pháp loại bỏ dữ liệu theo loại phương tiện và bối cảnh; đối chiếu phiên bản đang áp dụng. https://csrc.nist.gov/pubs/sp/800/88/r1/final
- **NIST SP 800-53 — Security and Privacy Controls:** các nhóm kiểm soát quản lý dữ liệu, quyền truy cập, kiểm toán và bảo vệ thông tin. https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
- **Google SRE — Service Level Objectives:** khái niệm SLI/SLO và cách đọc độ tin cậy dịch vụ. https://sre.google/sre-book/service-level-objectives/

Đây là bài học về đo lường, thiết kế và trách nhiệm giải trình, không thay thế tư vấn pháp lý. Điều kiện xóa, lưu giữ, thời hạn thực hiện quyền, các ngoại lệ và cách xử lý backup/bên thứ ba cần được đối chiếu với pháp luật, hợp đồng, chính sách và năng lực kỹ thuật thực tế tại thời điểm triển khai.
