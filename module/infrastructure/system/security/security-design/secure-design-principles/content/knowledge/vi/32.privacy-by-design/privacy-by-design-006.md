# Right to delete và retention: Thiết kế quyền xóa dữ liệu và thời hạn lưu giữ an toàn

## 1. Bài toán: dữ liệu không nên tồn tại mãi chỉ vì hệ thống có thể lưu

Một khách hàng đóng tài khoản và yêu cầu xóa dữ liệu cá nhân. Ứng dụng xóa hàng trong bảng người dùng, trả thông báo “Đã xóa thành công”. Tuy nhiên, email của khách vẫn tồn tại trong hệ thống tìm kiếm, hồ sơ phân tích, log ứng dụng, bản xuất CSV, kho dữ liệu và bản backup. Một tháng sau, đội vận hành khôi phục snapshot cũ, vô tình đưa một phần hồ sơ đã xóa trở lại hệ thống.

Trường hợp này cho thấy **quyền yêu cầu xóa (right to delete / right to erasure)** và **giới hạn lưu giữ (retention / storage limitation)** cần được thiết kế xuyên suốt vòng đời dữ liệu. Một câu lệnh DELETE trong database không đủ chứng minh quyền riêng tư đã được thực thi.

Trong module **Secure Design Principles**, nội dung này là một bài toán **privacy by design** kết hợp với **least privilege, secure defaults, defense in depth, ranh giới tin cậy, giảm bề mặt tấn công và fail secure**. Thiết kế đúng giúp:

- Chỉ thu thập và lưu dữ liệu có mục đích được xác định.
- Có quy tắc hết hạn, xóa hoặc ẩn danh ngay từ khi tạo dữ liệu.
- Cho phép người có quyền yêu cầu xóa, được xác thực và xử lý theo quy định áp dụng.
- Tránh giữ bản sao không được quản lý hoặc làm dữ liệu đã xóa xuất hiện lại.
- Có thể chứng minh quá trình xử lý mà không tạo thêm kho dữ liệu cá nhân nhạy cảm.

**Lưu ý phạm vi:** quyền xóa không phải quyền tuyệt đối trong mọi pháp luật hoặc mọi hoàn cảnh. Có thể tồn tại nghĩa vụ giữ tài liệu, bảo toàn chứng cứ, xử lý tranh chấp, bảo mật hệ thống hoặc các căn cứ xử lý dữ liệu còn hiệu lực. Bài này trình bày phương pháp thiết kế kỹ thuật; thời hạn và ngoại lệ cụ thể cần được bộ phận pháp lý/chính sách xác định theo sản phẩm, khu vực pháp lý và loại dữ liệu.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt xóa theo yêu cầu với xóa theo lịch retention, xóa logic, xóa vật lý, ẩn danh và crypto-erasure.
2. Xây dựng bản đồ dữ liệu, chính sách giữ/xóa và điều kiện ngoại lệ có kiểm soát.
3. Thiết kế quy trình yêu cầu xóa an toàn, xử lý nhiều hệ thống và xác minh kết quả.
4. Giải quyết xung đột giữa quyền xóa, backup, phục hồi sau thảm họa, audit và nghĩa vụ giữ dữ liệu.
5. Nhận diện rủi ro rò rỉ, xóa nhầm, xóa chưa đủ và tái xuất hiện dữ liệu qua đồng bộ hoặc khôi phục.

## 2. Các khái niệm không thể đánh đồng

| Khái niệm | Ý nghĩa | Hệ quả thiết kế |
| --- | --- | --- |
| **Right to delete / erasure** | Yêu cầu xóa dữ liệu gắn với một chủ thể trong điều kiện được áp dụng | Cần intake, xác minh, quyết định, thực thi và phản hồi |
| **Retention** | Quy định giữ một loại dữ liệu vì mục đích cụ thể trong khoảng thời gian hoặc đến một sự kiện | Cần policy, mốc bắt đầu, ngày hết hạn và cơ chế thực thi tự động |
| **Storage limitation** | Không giữ dữ liệu định danh lâu hơn mức cần thiết cho mục đích hợp lệ | Phải đánh giá cả bản sao, bản xuất, metadata và dữ liệu dẫn xuất |
| **Data minimization** | Chỉ thu thập dữ liệu cần thiết, với mức chi tiết phù hợp | Giảm số vị trí và số bản ghi cần xóa về sau |
| **Soft delete** | Đánh dấu bản ghi không còn được phục vụ | Không đồng nghĩa dữ liệu đã bị xóa khỏi lưu trữ |
| **Hard delete** | Loại bỏ dữ liệu trong kho đích theo cơ chế của hệ thống | Có thể còn snapshot, bản sao, log, version hoặc backup |
| **Anonymization** | Biến đổi khiến dữ liệu không còn gắn với cá nhân bằng phương tiện nhận diện hợp lý | Phải xem xét nguy cơ tái nhận diện thực tế |
| **Pseudonymization** | Thay định danh bằng mã thay thế nhưng còn khả năng liên kết lại | Thường vẫn cần quản lý như dữ liệu cá nhân |
| **Crypto-erasure** | Làm mất khả năng giải mã bằng cách hủy khóa có phạm vi phù hợp | Chỉ hiệu quả nếu mọi bản sao liên quan đều phụ thuộc khóa không thể phục hồi |
| **Legal hold / retention exception** | Tạm giữ một tập dữ liệu theo yêu cầu hợp lệ dù lịch xóa thông thường đã đến | Cần phạm vi, căn cứ, chủ sở hữu, thời điểm rà soát và quyền hạn riêng |

Hai luồng hoạt động song song: **xóa do chủ thể yêu cầu** và **xóa tự động khi hết thời gian giữ**. Cả hai đều đi qua cùng danh mục dữ liệu, cơ chế quyết định chính sách, hành động xử lý và chứng cứ.

### Quyền xóa khác với việc thu hồi đồng ý

Một người rút lại đồng ý nhận thông tin marketing có thể cần được ngừng gửi ngay theo chính sách. Nhưng dữ liệu hóa đơn phát sinh từ giao dịch có thể phải tiếp tục được giữ theo nghĩa vụ độc lập. Hệ thống phải xác định **mục đích, căn cứ và tập dữ liệu** thay vì suy ra rằng một thao tác “Rút đồng ý” có thể xóa toàn bộ tài khoản ngay lập tức.

Tương tự, người dùng có thể yêu cầu xóa tài khoản nhưng vẫn là một bên của các giao dịch với người khác. Hệ thống có thể cần xóa định danh không còn cần thiết, tách liên kết, hạn chế truy cập phần còn giữ và thông báo rõ phần nào chưa thể xóa. Cách xử lý cuối cùng phụ thuộc chính sách áp dụng, không do một endpoint tự quyết định.

## 3. Retention là chính sách thiết kế, không phải công việc dọn rác cuối kỳ

Một chính sách lưu giữ hữu ích phải trả lời đủ:

1. **Loại dữ liệu**: hồ sơ người dùng, địa chỉ giao hàng, nhật ký truy cập, hóa đơn, bản ghi chat, dữ liệu phân tích...
2. **Mục đích xử lý**: cung cấp dịch vụ, bảo mật, kế toán, hỗ trợ, nghiên cứu hoặc nghĩa vụ hợp lệ khác.
3. **Căn cứ và người phê duyệt**: chính sách nào cho phép hoặc yêu cầu giữ.
4. **Điểm bắt đầu đếm thời gian**: khi thu thập, khi giao dịch kết thúc, khi đóng tài khoản hay khi đóng vụ việc.
5. **Điều kiện kết thúc**: mốc thời gian cụ thể hoặc một sự kiện nghiệp vụ đã được xác minh.
6. **Hành động tại hạn**: xóa, ẩn danh có kiểm chứng, tách định danh hoặc chuyển sang kho giữ có hạn chế truy cập.
7. **Ngoại lệ**: legal hold, tranh chấp, điều tra, quy định giữ tối thiểu hoặc rủi ro bảo mật đã được phê duyệt.
8. **Phạm vi thực thi**: tất cả hệ thống và bản sao cần xử lý, kể cả bên xử lý thay.
9. **Chứng cứ**: kết quả, lỗi, trạng thái ngoại lệ và khả năng audit.

### Bảng chính sách minh họa

Các khoảng thời gian sau chỉ là **giả định cho một sản phẩm mẫu**, không phải thời hạn pháp luật hoặc khuyến nghị áp dụng mặc định:

| Nhóm dữ liệu | Mục đích | Sự kiện bắt đầu | Quy tắc mẫu | Kết quả ở hạn |
| --- | --- | --- | --- | --- |
| Hồ sơ người dùng không còn cần cho dịch vụ | Quản lý tài khoản | Tài khoản đóng hợp lệ | Xóa theo luồng, cửa sổ xử lý nội bộ 30 ngày | Xóa hoặc xử lý ngoại lệ có giải thích |
| Log lỗi chứa ID định danh | Vận hành và phát hiện lỗi | Ngày tạo log | Giữ 30 ngày nếu chính sách cho phép | Hết hạn và tự purge/giảm định danh |
| Dữ liệu phân tích chi tiết | Cải thiện sản phẩm | Ngày thu thập | Giữ 90 ngày nếu còn mục đích | Xóa hoặc tổng hợp không thể tái nhận diện |
| Bản backup thông thường | DR và khắc phục sự cố | Ngày snapshot | Chu kỳ quay vòng 45 ngày | Hết vòng đời và purge theo khả năng nền tảng |
| Hóa đơn, chứng từ giao dịch | Nghĩa vụ tài chính | Sự kiện do chính sách quy định | Theo yêu cầu pháp lý được xác minh, không ấn định trong ví dụ | Giữ có giới hạn rồi xóa đúng hạn |
| Tài liệu đang có legal hold | Bảo toàn chứng cứ được phép | Khi hold được phê duyệt | Đến khi hold được giải tỏa và đánh giá lại | Xóa phần hết căn cứ giữ |

Không nên suy ra “thời hạn 30 ngày” từ một ví dụ rồi áp dụng cho mọi quốc gia, mọi bản ghi hoặc mọi khách hàng. **Policy phải có phiên bản và chủ sở hữu**; khi chính sách thay đổi, cần xác định dữ liệu cũ bị ảnh hưởng thế nào và có được áp dụng hồi tố hay không.

### Những lỗi mốc thời gian dễ bỏ qua

- Dùng thời điểm đăng ký tài khoản làm mốc cho mọi dữ liệu, dù hóa đơn hoặc giao dịch được tạo sau đó.
- Để một trường thời gian không bao giờ cập nhật khiến dữ liệu không bao giờ hết hạn.
- “Gia hạn retention” tự động sau mỗi lần đọc dữ liệu mà không có lý do đã được phê duyệt.
- Không chuẩn hóa múi giờ và sự kiện, dẫn đến xóa sớm hoặc giữ quá hạn.
- Đặt thời gian TTL của bản sao, cache và object storage dài hơn policy chính mà không theo dõi ngoại lệ.
- Mỗi microservice tự chọn một thời hạn và cách diễn giải khác nhau.

Nên lưu mốc sự kiện theo chuẩn thời gian thống nhất, policy version và nguyên nhân retention, sau đó tính ngày hết hạn bằng hàm chính sách được kiểm thử. **Đừng cho phép client tự gửi một ngày hết hạn tùy ý rồi coi đó là quyết định retention đáng tin.**

## 4. Data inventory: không thể xóa thứ mình không biết đang ở đâu

Bước đầu tiên của kiến trúc quyền xóa là lập **bản đồ dòng dữ liệu (data lineage)**. Theo một định danh người dùng, dữ liệu có thể xuất hiện tại:

- Cơ sở dữ liệu giao dịch, bảng quan hệ và JSON trong trường tự do.
- Search index, cache, CDN, session store, object storage và nội dung tải về.
- Event bus, message queue, dead-letter queue, replay log và các dịch vụ tiêu thụ dữ liệu.
- Kho phân tích, data lake, bảng staging, mô hình dự báo, feature store và dữ liệu dùng huấn luyện.
- APM, tracing, metrics, log ứng dụng, audit log, dịch vụ hỗ trợ hoặc công cụ giám sát.
- Backup, snapshot, replica, môi trường DR và bản xuất thủ công.
- Nhà cung cấp bên thứ ba, đối tác tích hợp hoặc subprocessors xử lý dữ liệu theo hợp đồng.
- Thiết bị đầu cuối, bộ nhớ offline và đồng bộ từ client đã lâu không kết nối.

Không phải tất cả các nơi đều chứa dữ liệu cá nhân có thể nhận diện. Nhưng phải **kiểm tra có hệ thống**, vì một IP, ID thiết bị, định danh băm, kết hợp thuộc tính hoặc log request có thể vẫn liên kết được đến một người.

### Mẫu danh mục dữ liệu

| Trường danh mục | Ví dụ nội dung |
| --- | --- |
| Data set / owner | customer_profile — nhóm Accounts |
| Chủ thể và khóa tra cứu | account_id; các bảng ánh xạ subject_id liên quan |
| Mục đích / căn cứ | Cung cấp tài khoản, hỗ trợ khách hàng, bảo mật |
| Nơi lưu / bản sao | primary DB, replica, search, analytics, backup |
| Bên xử lý thay | Hệ thống email và đơn vị hỗ trợ theo hợp đồng |
| Phân loại | PII, nhạy cảm hay bản ghi đã tổng hợp |
| Hạn lưu giữ | Policy ID, version, sự kiện kích hoạt và deadline |
| Công cụ xóa | API, purge job, TTL, xử lý thủ công có kiểm soát |
| Xác minh | Kiểm tra không còn truy vấn được, log kết quả, đối soát |
| Ngoại lệ / rủi ro | Hồ sơ tranh chấp, backup chưa hết vòng đời, thiết bị offline |

**Điểm yếu phổ biến:** chỉ lưu một bảng mapping trực tiếp account_id → profile, nhưng email còn trong bảng đơn hàng, một ID giả trong sự kiện phân tích và dữ liệu thô đã được sao sang warehouse. Kiến trúc xóa cần chỉ ra tất cả các đường dẫn liên kết đến cùng chủ thể, đồng thời không cho phép một người xóa dữ liệu của chủ thể khác.

## 5. Mô hình hóa vòng đời dữ liệu từ lúc tạo

Khi tạo dữ liệu mới, hệ thống nên biết **mục đích, thời hạn và hành động khi hết hạn**. Điều đó làm giảm số bản ghi “mồ côi” chỉ vì chưa ai xây batch job.

~~~mermaid
flowchart TD
    A["Thu thập có mục đích và chính sách"] --> B["Lưu dữ liệu + metadata retention"]
    B --> C["Sử dụng đúng phạm vi, giám sát truy cập"]
    C --> D{"Yêu cầu xóa hoặc hết hạn?"}
    D -->|"Chưa"| C
    D -->|"Có"| E["Xác minh và đánh giá căn cứ giữ"]
    E --> F{"Có ngoại lệ được duyệt?"}
    F -->|"Có"| G["Giữ phần bắt buộc, hạn chế truy cập, ghi hạn rà soát"]
    G --> H["Rà soát hoặc giải tỏa hold"]
    H --> E
    F -->|"Không"| I["Xóa/ẩn danh theo phạm vi và fan-out"]
    I --> J["Xác minh từng nơi + ghi kết quả"]
    J --> K["Đóng yêu cầu khi tiêu chí được đáp ứng"]
~~~

Một cách triển khai là gắn vào metadata dữ liệu các thuộc tính như:

~~~json
{
  "data_category": "profile_contact",
  "subject_reference": "subject-ref-8fa7",
  "purpose": "account_service",
  "policy_id": "POL-PROFILE-4",
  "policy_version": 3,
  "retention_trigger": "account_closure",
  "triggered_at": "2026-10-01T10:00:00Z",
  "eligible_for_deletion_at": "2026-10-31T10:00:00Z",
  "exception_reference": null
}
~~~

Đây là ví dụ mô hình, không phải schema chung. Các giá trị ngày giả định chỉ phục vụ minh họa. Không nên đưa toàn bộ lịch sử mục đích và dữ liệu định danh vào một bản ghi metadata công khai. **Metadata cũng có thể là dữ liệu cá nhân** nếu dùng để liên kết đến một chủ thể.

### Sự khác biệt giữa thời hạn đủ điều kiện và thời điểm xóa thực tế

**Eligible for deletion** là thời điểm không còn căn cứ giữ theo chính sách. **Deletion completed** là lúc các hành động liên quan đã thực sự hoàn thành hoặc được phân loại thành ngoại lệ hợp lệ, với giới hạn và chứng cứ rõ ràng. Hai thời điểm không giống nhau: job có thể chậm, hệ thống bên ngoài có thể lỗi hoặc backup chỉ được xử lý theo chu kỳ riêng.

Hệ thống cần theo dõi độ trễ này và không biến “job đã nhận” thành lời khẳng định “dữ liệu đã biến mất ở mọi nơi”.

## 6. Thiết kế quy trình xử lý một yêu cầu xóa

Đường đi tổng quát:

~~~mermaid
flowchart TB
    User["Chủ thể hoặc đại diện hợp lệ"] --> Portal["Kênh yêu cầu xóa"]
    Portal --> Verify["Xác thực và xác minh thẩm quyền"]
    Verify --> Case["Case manager: mã yêu cầu, mục đích và thời hạn"]
    Case --> Policy["Policy / legal exception evaluator"]
    Policy --> Decision{"Quyết định cho từng nhóm dữ liệu"}
    Decision -->|"Xóa"| Orchestrator["Deletion orchestrator + durable work queue"]
    Decision -->|"Tiếp tục giữ có căn cứ"| Hold["Kho hạn chế quyền + lịch rà soát"]
    Decision -->|"Cần thêm thông tin"| Pending["Trạng thái chờ, yêu cầu bổ sung hợp lý"]
    Orchestrator --> DB["Primary DB / object storage"]
    Orchestrator --> Search["Search / cache / CDN"]
    Orchestrator --> Analytics["Warehouse / derived data"]
    Orchestrator --> Partners["Processors / đối tác"]
    Orchestrator --> Backup["Backup expiry + replay safeguards"]
    DB --> Receipt["Bằng chứng / trạng thái từng hệ thống"]
    Search --> Receipt
    Analytics --> Receipt
    Partners --> Receipt
    Backup --> Receipt
    Receipt --> Case
    Hold --> Case
    Pending --> Case
    Case --> Response["Phản hồi chính xác cho người yêu cầu"]
~~~

Các thành phần chính:

1. **Intake:** nhận yêu cầu trên kênh được hỗ trợ, tạo mã theo dõi và thời điểm ghi nhận.
2. **Identity/authority verification:** xác minh người yêu cầu là chủ thể hoặc đại diện hợp lệ mà không thu thập thêm giấy tờ nhạy cảm quá mức.
3. **Policy decision:** xác định dữ liệu nào có thể xóa, phần nào cần giữ, căn cứ và người phê duyệt ngoại lệ.
4. **Deletion orchestration:** gửi yêu cầu đến từng data store và bên xử lý thay; có retry và trạng thái độc lập.
5. **Verification:** thu bằng chứng rằng bước xử lý ở hệ thống đích đã hoàn thành đúng phạm vi.
6. **Communication:** thông báo kết quả, phần còn giữ, phần đang chờ và cơ chế khiếu nại/tiếp tục theo chính sách.

Không nên đặt tất cả logic trong một endpoint đồng bộ có timeout ngắn. Quy trình có thể mất nhiều bước, cần **durable workflow**, trạng thái nhất quán và khả năng retry không tạo tác dụng phụ sai.

## 7. Trạng thái yêu cầu xóa và cách phản hồi

Một mô hình trạng thái minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Received: Nhận yêu cầu
    Received --> Verification: Xác minh thẩm quyền
    Verification --> Rejected: Không hợp lệ / không đủ quyền
    Verification --> PolicyReview: Xác minh thành công
    PolicyReview --> NeedsInfo: Cần thêm thông tin hợp lý
    NeedsInfo --> PolicyReview: Thông tin đủ
    PolicyReview --> Processing: Có phần dữ liệu phải xóa
    PolicyReview --> RetentionException: Chỉ có phần được phép giữ
    Processing --> Verifying: Các hệ thống đã phản hồi
    Verifying --> Processing: Còn retry / chưa đạt
    Verifying --> Completed: Đã đạt tiêu chí hoàn thành
    Verifying --> Partial: Còn ngoại lệ hoặc hệ thống chưa xử lý xong
    RetentionException --> Partial: Có thông báo và lịch rà soát
    Partial --> Processing: Ngoại lệ hết hiệu lực / retry thành công
    Rejected --> [*]
    Completed --> [*]
~~~

Trạng thái kỹ thuật phải được định nghĩa rõ:

| Trạng thái | Ý nghĩa | Điều được phép thông báo |
| --- | --- | --- |
| Received | Yêu cầu đã được nhận và lưu bền vững | “Đã nhận yêu cầu” |
| Verification | Đang xác minh người yêu cầu và phạm vi | “Cần xác minh” |
| PolicyReview | Đang xét các mục đích và ngoại lệ | “Đang đánh giá” |
| Processing | Hành động xóa đang chạy tại các hệ thống | “Đang xử lý; chưa hoàn thành” |
| Verifying | Đang đối chiếu việc xóa và phản hồi đối tác | “Đang xác minh kết quả” |
| Partial / Exception | Một phần đã xóa; một phần còn giữ hoặc chưa hoàn tất | “Đã xử lý một phần”, nêu phần còn lại ở mức phù hợp |
| Completed | Các tiêu chí được định nghĩa cho yêu cầu đã đáp ứng | “Đã hoàn thành phạm vi xử lý đã thông báo” |
| Rejected | Không đáp ứng điều kiện đã được đánh giá | Nêu lý do phù hợp và đường khiếu nại |

Một yêu cầu có thể có nhiều trạng thái con theo hệ thống/loại dữ liệu. Không nên ép mọi trường hợp vào cờ boolean is_deleted vì sẽ không diễn tả được legal hold, backup đang chờ hết vòng đời hay đối tác chưa xác nhận.

## 8. Xác minh danh tính và phạm vi trước khi xóa

Việc xóa có thể không đảo ngược được. Nếu người yêu cầu giả mạo chủ thể, hệ thống có thể phá hủy dữ liệu của người khác. Do đó, quy trình xóa phải kiểm tra **ai có quyền yêu cầu xóa dữ liệu nào**.

Thiết kế cần:

- Dùng danh tính phiên đã xác thực khi có thể, nhưng yêu cầu step-up đối với hành động có tác động cao.
- Có đường xác minh riêng cho yêu cầu từ người không còn truy cập được tài khoản; tránh tự động từ chối mọi trường hợp này.
- Kiểm tra quan hệ chủ thể–dữ liệu–tenant; không tin subject_id hoặc tenant_id do client khai báo.
- Với đại diện, kiểm tra cơ sở đại diện và phạm vi ủy quyền theo chính sách.
- Chống enumeration và rò rỉ trạng thái tài khoản trong câu trả lời công khai.
- Giới hạn tần suất, giám sát lạm dụng và bảo vệ khỏi CSRF/đánh cắp phiên tùy kênh.
- Thu thập bằng chứng danh tính **ít nhất đủ dùng**; đặt retention ngắn, giới hạn quyền và xóa giấy tờ xác minh khi hết mục đích.

### Ví dụ ranh giới tin cậy

Người dùng A gửi yêu cầu chứa subject_id của người dùng B. Nếu server đọc subject_id từ body rồi fan-out xóa, đây là lỗ hổng authorization nghiêm trọng. Server phải giải quyết **subject scope** từ danh tính và mối quan hệ đáng tin; với nhân viên hỗ trợ, cần chính sách đặc quyền, approval và audit riêng.

Với tài khoản doanh nghiệp, người quản trị tenant có quyền xóa dữ liệu doanh nghiệp nào không đồng nghĩa với quyền xóa mọi dữ liệu cá nhân gắn với tài khoản nhân viên trong các sản phẩm khác. Cần xác định ranh giới theo vai trò và dữ liệu thực tế.

## 9. Đánh giá ngoại lệ retention một cách kiểm chứng được

**Không xóa** một tập dữ liệu cần giữ theo nghĩa vụ hợp lệ có thể là quyết định đúng; **giữ vô hạn** toàn bộ tài khoản vì một hóa đơn cần bảo toàn thường là thiết kế quá rộng.

Một bộ máy quyết định nên đánh giá theo **dataset/purpose/record**, không chỉ tài khoản:

| Câu hỏi | Quyết định cần ghi |
| --- | --- |
| Dữ liệu còn cần để cung cấp dịch vụ đã yêu cầu không? | Có/không, mục đích nào |
| Có nghĩa vụ giữ theo chính sách áp dụng? | Loại chứng từ, căn cứ, thời hạn, owner |
| Có legal hold hoặc tranh chấp hợp lệ? | Case ID, phạm vi, người duyệt, lịch rà soát |
| Có thể xóa định danh không cần thiết và giữ bản ghi nghiệp vụ? | Trường nào xóa, thay thế bằng gì |
| Có thể hạn chế truy cập khi chưa được xóa? | Quyền nào được phép, hệ thống nào |
| Phần còn giữ sẽ hết hạn khi nào? | Trigger và hành động sau khi điều kiện kết thúc |

Ví dụ: một khách hàng đóng tài khoản, nhưng hệ thống cần giữ chứng từ giao dịch theo nghĩa vụ được xác nhận. Có thể xóa số điện thoại dùng marketing và token phiên, loại bỏ hồ sơ gợi ý sản phẩm, giữ chứng từ trong miền quyền hạn chế và lưu thông tin cần thiết cho mục đích đó. Cần thông báo phần giữ lại bằng ngôn ngữ dễ hiểu, không tiết lộ dữ liệu của người khác.

**Legal hold không phải cờ giữ mãi mãi.** Phải có người chịu trách nhiệm, phạm vi tối thiểu, thời điểm rà soát và luồng giải tỏa; khi hold kết thúc phải áp dụng lại chính sách xóa đang có.

## 10. Các kỹ thuật xóa: chọn dựa trên khả năng bảo đảm

| Phương án | Cách hoạt động | Giới hạn cần hiểu |
| --- | --- | --- |
| **Soft delete / tombstone** | Đánh dấu dữ liệu không được phục vụ và kích hoạt purge | Bản gốc vẫn có thể tồn tại, cần lịch purge và kiểm soát truy cập |
| **Hard delete** | Xóa bản ghi hoặc object qua API của storage | Snapshot, phiên bản, bản sao và tầng lưu trữ bên dưới có lifecycle riêng |
| **TTL / lifecycle expiration** | Tự hết hạn theo chính sách được cấu hình | Có độ trễ, không luôn bảo đảm xóa tức thì hoặc bao phủ mọi bản sao |
| **Field-level deletion** | Xóa các thuộc tính định danh không còn mục đích | Dữ liệu còn lại có thể vẫn tái nhận diện nếu liên kết với nguồn khác |
| **Anonymization** | Loại bỏ khả năng xác định chủ thể bằng phương tiện hợp lý | Cần đánh giá nguy cơ tái nhận diện, dữ liệu nhỏ/hiếm dễ rủi ro |
| **Crypto-erasure** | Hủy khóa giải mã với phạm vi phù hợp | Nếu khóa còn backup hoặc bản plaintext ở nơi khác, xóa không hiệu quả |
| **Partition/table expiration** | Xóa cả tập dữ liệu theo mốc | Phải bảo đảm không xóa nhầm bản ghi chưa đến hạn/đang có hold |

### Soft delete chỉ là bước trung gian

Ví dụ: đặt deleted_at và chặn mọi truy vấn phục vụ, sau đó phát lệnh purge tới các hệ thống. Soft delete hữu ích để giới hạn truy cập ngay và cho phép xử lý bất đồng bộ, nhưng không phải bằng chứng rằng dữ liệu đã bị xóa. Nếu backend quên lọc deleted_at, dữ liệu có thể lộ lại. Cần default query scope, row-level security hoặc cách ly dữ liệu, test xuyên tầng và tiến trình purge có giám sát.

### Anonymization khác pseudonymization

Thay email bằng hash ổn định không tự động biến dữ liệu thành vô danh. Nếu cùng hash có thể được tạo lại từ email, hoặc các trường như ngày sinh, mã vùng và thời gian giao dịch có thể kết hợp để xác định người, dữ liệu vẫn có nguy cơ liên kết. Cần đánh giá hoàn cảnh, các tập dữ liệu liên quan, kích thước nhóm, khả năng join và công nghệ tái nhận diện có thể dùng.

Nếu chưa đủ cơ sở chứng minh tính vô danh, tiếp tục quản lý bản ghi như **dữ liệu cá nhân** và gắn retention.

### Crypto-erasure có điều kiện chặt chẽ

Hủy khóa mã hóa theo từng chủ thể hoặc nhóm dữ liệu có thể là cách loại bỏ khả năng đọc ciphertext trong backup khó sửa. Tuy nhiên, cần chứng minh:

1. Mọi bản sao cần xử lý thực sự được mã hóa bằng khóa nằm trong phạm vi bị hủy.
2. Không có bản plaintext, bản xuất, cache hoặc khóa dự phòng có thể khôi phục khả năng giải mã.
3. Khóa không dùng chung cho dữ liệu của người khác vẫn phải được giữ.
4. Quá trình hủy không vi phạm retention hoặc legal hold hợp lệ.
5. Cơ chế lưu trữ không còn đường phục hồi khóa qua HSM/KMS hoặc backup.

Không thể gọi việc đổi alias, disable khóa tạm thời hoặc xóa một key reference là crypto-erasure khi vật liệu khóa vẫn có thể phục hồi.

## 11. Xóa xuyên hệ thống: tính nhất quán và khả năng retry

Một người có thể xuất hiện trong hàng chục hệ thống. Không nên yêu cầu mỗi đội nhận email rồi xóa thủ công không có tiêu chí đối soát. Một **deletion orchestrator** thường phải:

- Xác định phạm vi dữ liệu từ inventory và policy version đã chốt.
- Gửi thông điệp có định danh yêu cầu, loại dữ liệu, phạm vi chủ thể và hành động được duyệt.
- Đảm bảo retry với **idempotency** để không tạo tác dụng phụ sai.
- Theo dõi trạng thái từng đích: pending, in progress, completed, exception, failed.
- Phát hiện chậm hoặc thất bại, escalations tới người có trách nhiệm.
- Đối chiếu kết quả bằng kiểm tra phù hợp tại đích.
- Ngăn một service xóa nhầm dữ liệu của tenant khác.

### Ví dụ về thông điệp điều phối

~~~json
{
  "request_id": "delreq-2026-000184",
  "action": "delete_subject_data",
  "policy_version": 6,
  "scope": {
    "tenant_ref": "tenant-42",
    "subject_ref": "subject-internal-ref-84",
    "dataset": "customer_profile"
  },
  "decision_reference": "decision-495",
  "issued_at": "2026-12-03T04:00:00Z"
}
~~~

Mẫu này dùng định danh nội bộ. Bản thân subject_ref vẫn có thể là dữ liệu cá nhân khi có thể liên kết với chủ thể; do đó hàng đợi và audit cần quyền, mã hóa và retention phù hợp. Không gửi email, địa chỉ, giấy tờ tùy thân hoặc nội dung hồ sơ vào sự kiện nếu đích chỉ cần khóa nội bộ để xóa.

### Không đồng nhất “đã nhận message” với “đã xóa”

Một consumer ACK message khi vừa nhận nhưng chưa commit thao tác xóa có thể khiến điều phối đánh dấu sai là hoàn thành. Mỗi service cần định nghĩa **completion contract**: hành động đã thực hiện, bản ghi/partition nào, các bản phụ thuộc nào, phiên bản dữ liệu nào, kiểm tra nào đã qua và bằng chứng nào được lưu.

Sự kiện duplicate hoặc out-of-order không được phép tái tạo dữ liệu. Cần lưu idempotency key và trạng thái xử lý ở kho bền vững, thiết kế phục hồi sau crash, có dead-letter queue được giám sát, và tránh đưa dữ liệu nhạy cảm vào DLQ.

## 12. Đối phó với dữ liệu tái xuất hiện từ stream và bản sao

**Resurrection** xảy ra khi dữ liệu đã xóa bị đưa trở lại bởi job ETL, replay event, thiết bị offline hoặc bản restore cũ.

Các nguồn điển hình:

1. CDC đọc lại sự kiện insert/update cũ và tạo lại bản ghi.
2. Warehouse dựng lại từ raw data lake vẫn còn PII.
3. Search index được rebuild từ bản snapshot trước khi xóa.
4. Một client offline đồng bộ dữ liệu đã lưu sau khi tài khoản đóng.
5. Bản sao khu vực DR được promote mà không chạy lại deletion journal.
6. Một đối tác trả lại kết quả định danh đã được gửi trước yêu cầu xóa.

### Chiến lược ngăn resurrection

- Có **tombstone hoặc suppression marker** ở đường nhập dữ liệu, đủ bền để chặn replay còn khả năng xảy ra.
- Theo dõi generation/version hoặc event timestamp nhằm từ chối sự kiện cũ hơn quyết định xóa; tránh tin timestamp client có thể sửa.
- Khi rebuild index/warehouse, áp dụng tập các deletion decisions hợp lệ trước khi phục vụ.
- Khi backup/DR restore, thực hiện **reconciliation** với nhật ký xóa được bảo vệ và xác minh trước khi mở quyền truy cập.
- Hạn chế đồng bộ từ client offline khi subject đã đóng; không tái tạo tài khoản chỉ vì có thao tác cũ.
- Đặt retention của deletion marker phù hợp với cửa sổ replay/snapshot; **không lưu marker mãi mãi theo mặc định**.

Tombstone chứa định danh liên kết được đến cá nhân vẫn có thể là dữ liệu cá nhân. Thiết kế chống resurrection phải chọn **lượng metadata tối thiểu**, có căn cứ giữ, giới hạn truy cập và quy tắc hết hạn rõ, tránh tạo một kho “danh sách người từng bị xóa” vĩnh viễn.

## 13. Backup và disaster recovery: xóa là một phần của restore

Backup thường bất biến trong một chu kỳ hoặc khó chỉnh sửa từng bản ghi. Việc cam kết “mọi byte trong mọi bản backup đã biến mất ngay” có thể không đúng với khả năng nền tảng.

Một chính sách xử lý backup cần xác định:

| Thành phần | Quy tắc cần thiết |
| --- | --- |
| **Backup lifecycle** | Thời gian tồn tại, quyền truy cập, cơ chế hết hạn và kiểm chứng purge |
| **Quyền truy cập backup** | Chỉ người/hệ thống DR có thẩm quyền; hạn chế dùng backup để tra cứu thường xuyên |
| **Restore gating** | Môi trường restore phải cách ly cho đến khi áp dụng lại các quyết định xóa còn hiệu lực |
| **Deletion journal** | Đủ dữ liệu tối thiểu để tái áp dụng xóa, không làm rò rỉ nội dung được xóa |
| **DR test** | Diễn tập restore rồi xác minh dữ liệu đã xóa không quay lại dịch vụ |
| **Vendor behavior** | Hiểu đúng khả năng loại bỏ snapshot, object version và sao lưu của dịch vụ đích |
| **Ngoại lệ** | Bảo đảm phần được giữ theo căn cứ hợp lệ cũng được xử lý đúng |

### Ví dụ phục hồi an toàn

~~~mermaid
flowchart TD
    A["Sự cố dữ liệu / cần khôi phục"] --> B["Restore snapshot vào môi trường cách ly"]
    B --> C["Nạp policy và deletion journal đáng tin cậy"]
    C --> D["Áp dụng lại quyết định xóa/giữ theo phạm vi"]
    D --> E["Rebuild search, cache, warehouse phụ thuộc"]
    E --> F{"Kiểm tra không resurrection và đúng tenant?"}
    F -->|"Không"| G["Dừng mở dịch vụ, xử lý sai lệch"]
    F -->|"Có"| H["Mở dịch vụ có kiểm soát + audit"]
~~~

Khôi phục tính sẵn sàng và đáp ứng quyền riêng tư phải được kiểm tra cùng nhau. Nếu snapshot cũ chứa thông tin cần xóa, quy trình phải ngăn nó trở lại production trước khi đối soát. Cũng cần bảo toàn dữ liệu bắt buộc còn giữ; “xóa lại mọi thứ” có thể sai về nghiệp vụ và nghĩa vụ pháp lý.

### Không coi mã hóa backup là bằng chứng xóa

Mã hóa giúp bảo vệ tính bí mật nếu backup bị lấy cắp. Nếu khóa vẫn còn và dữ liệu có thể phục hồi, backup chưa thể được xem là đã xóa theo nghĩa kỹ thuật. Crypto-erasure chỉ có tác dụng khi kiến trúc khóa và bản sao đáp ứng điều kiện đã nêu, đồng thời phù hợp chính sách hủy.

## 14. Log, audit và bằng chứng không được tạo thêm rủi ro riêng tư

Một luồng xóa cần khả năng chứng minh **yêu cầu nào được xử lý, ai duyệt, hệ thống nào hoàn tất, còn ngoại lệ gì**. Nhưng lưu bản sao hồ sơ cá nhân trong ticket, log hoặc email xác nhận sẽ vô tình tạo kho mới khó xóa.

Chứng cứ nên ưu tiên:

- Request ID, policy version, data category, thời điểm nhận và quyết định.
- Vai trò của người phê duyệt, cơ sở ngoại lệ, tập đích, trạng thái và thời điểm xác minh.
- Kết quả kiểm tra hoặc checksum/manifest phù hợp, không chứa plaintext dữ liệu đã yêu cầu xóa.
- Chỉ số tổng hợp: số đích đã hoàn tất, chậm, lỗi hoặc còn hold.
- Mã liên kết chủ thể tối thiểu cần để kiểm toán, được bảo vệ và có retention riêng.

**Không** ghi toàn bộ nội dung tài liệu, email, địa chỉ, token hay secret vào nhật ký chỉ để chứng minh rằng một API đã xóa. Nếu cần dữ liệu gốc làm bằng chứng trong một trường hợp đặc biệt, phải có căn cứ, tách quyền và thời hạn xác định.

Audit log cũng là một loại dữ liệu cần đánh giá privacy và retention. Tính bất biến của log có thể cần thiết cho chống gian lận nhưng không tự động cho phép giữ mọi trường định danh vô thời hạn.

## 15. API và điều phối xóa: ví dụ thiết kế

API nhận yêu cầu nên làm việc nhanh và trả trạng thái chính xác. Xử lý nhiều hệ thống cần tiến trình nền có lưu trạng thái bền vững, hoạt động theo policy.

### Giao diện minh họa

~~~http
POST /v1/privacy/deletion-requests
Authorization: Bearer <session-token>
Idempotency-Key: delreq-client-opaque-key
Content-Type: application/json

{
  "scope": "my_account_data",
  "reason": "account_closure"
}
~~~

Phản hồi hợp lý sau khi **ghi nhận yêu cầu thành công**, trước khi thực thi:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "delreq-2026-000184",
  "status": "received",
  "message": "Da nhan yeu cau; dang xac minh va xu ly."
}
~~~

Mã 202 cho biết yêu cầu đã được nhận để xử lý; **không đồng nghĩa dữ liệu đã bị xóa**. Trạng thái cuối cần API tra cứu hoặc thông báo qua kênh được phép. Quy trình cũng nên có cơ chế tiếp nhận hợp lý cho người không đăng nhập được, với xác minh riêng, tránh ép họ truy cập tài khoản đã khóa.

### Pseudocode xử lý phía server

~~~typescript
type DeletionInput = {
  scope: "my_account_data";
  reason?: "account_closure" | "privacy_request";
  idempotencyKey: string;
};

async function requestDeletion(
  actor: AuthenticatedUser,
  input: DeletionInput
): Promise<{ requestId: string; status: "received" }> {
  // Subject và tenant phải xác định từ danh tính đã xác thực,
  // không lấy từ một subject_id tùy ý trong request của client.
  const subject = await resolveSubjectOwnedBy(actor);
  if (!subject) throw new SafeAuthorizationError();

  validateRequestShape(input);
  // Tạo case và outbox event trong cùng transaction, chống gửi trùng.
  const deletionCase = await transaction(async (tx) => {
    return tx.upsertDeletionCaseAndOutbox({
      actorId: actor.id,
      subjectRef: subject.internalRef,
      tenantRef: subject.tenantRef,
      scope: input.scope,
      reason: input.reason ?? "privacy_request",
      idempotencyKey: input.idempotencyKey
    });
  });

  return { requestId: deletionCase.id, status: "received" };
}

async function processDeletionCase(caseId: string) {
  const deletionCase = await loadDeletionCase(caseId);
  const decision = await evaluatePolicyAndRetention(deletionCase);
  // Policy error => chưa thể xóa; trạng thái chờ với kiểm soát
  // thời hạn/escalation, không tự bỏ qua ngoại lệ hoặc tuyên bố xong.
  if (decision.kind === "unavailable") {
    await markCasePendingReview(caseId);
    return;
  }
  const tasks = await createIdempotentTargetTasks(caseId, decision);
  await dispatchTasksReliably(tasks);
  await updateCaseFromVerifiedTargetResults(caseId);
}
~~~

Đây là **pseudocode kiến trúc**, không phải sản phẩm hoàn chỉnh. Triển khai thực cần xử lý xác minh đại diện, chính sách cho từng data set, race giữa thay đổi quyền và xóa, delivery guarantee, outbox, retry, giới hạn quyền của worker, rate limit, kiểm toán và điều kiện kết thúc.

### Các điều kiện quan trọng khi thiết kế worker

1. Worker chỉ có quyền xóa **đúng tập dữ liệu** của miền mình quản lý; không cấp quyền admin toàn nền tảng cho một job.
2. Policy decision gắn request ID và version; worker không tự diễn giải mở rộng phạm vi.
3. Mỗi đích xử lý idempotent và xác minh tenant/subject tại ranh giới thực thi.
4. Khi service lỗi, case giữ ở pending/retry có giám sát; không đánh dấu completed.
5. Nếu có legal hold mới trong lúc xóa, cần cơ chế khóa phiên bản và quyết định theo chính sách để tránh xóa trái yêu cầu.
6. Không dùng một trạng thái “success” nếu các bản sao hoặc đối tác quan trọng vẫn chưa phản hồi.
7. Không để webhook đối tác không xác thực có khả năng đánh dấu hoàn tất giả.

## 16. Bảo mật chính đường xóa dữ liệu

Một API xóa sai có thể bị dùng để phá hoại hoặc gây mất dữ liệu không thể phục hồi. Tính riêng tư không cho phép bỏ qua xác thực và kiểm soát toàn vẹn.

### Threat model rút gọn

| Đối thủ/sự cố | Mục tiêu hoặc lỗi | Kiểm soát |
| --- | --- | --- |
| Kẻ chiếm phiên người dùng | Xóa hồ sơ nạn nhân hoặc dò tồn tại tài khoản | Xác thực, step-up, chống CSRF, cảnh báo, rate limit |
| Người dùng vượt tenant | Gửi subject ID của người khác | Resolve subject từ danh tính đáng tin, authorization theo tenant |
| Insider có quyền cao | Xóa hàng loạt hoặc sửa audit | JIT privilege, phê duyệt, tách quyền, audit bất biến có kiểm soát |
| Consumer lỗi | Xóa nhầm bản ghi của người khác | Validate phạm vi, idempotency, transaction, canary test |
| Đối tác không đáng tin | Trả ACK giả hoặc chậm | Xác thực webhook, chữ ký/cơ chế tin cậy, đối soát và escalation |
| Backup cũ | Khôi phục dữ liệu đã xóa | Restore gating, reapply deletion journal, test DR |
| Job replay | Nhập lại bản ghi cũ | Tombstone/suppression marker có vòng đời và version check |
| Policy engine lỗi | Xóa dữ liệu đang cần giữ hoặc giữ mãi không lý do | Dừng các thao tác chưa được duyệt, ghi pending, xử lý SLA |

### Hai loại an toàn cần cân bằng

- **Chống xóa sai:** không thực thi xóa nếu chưa xác minh chủ thể, phạm vi và điều kiện chính sách; không tin client hay worker vượt quyền.
- **Chống bỏ sót xóa:** không làm rơi yêu cầu, không trả thành công giả, không để pending vô hạn; có deadline, cảnh báo, người chịu trách nhiệm và đường giải quyết ngoại lệ.

“Fail secure” trong trường hợp này nghĩa là **không thực hiện thao tác không được ủy quyền**, đồng thời bảo toàn yêu cầu hợp lệ và minh bạch về độ trễ. Nó không có nghĩa là bỏ qua vô thời hạn quyền của người yêu cầu chỉ vì một dịch vụ chính sách đang lỗi.

## 17. Phối hợp với bên xử lý thay và dữ liệu xuất ra

Ứng dụng chính có thể tích hợp email marketing, CRM, thanh toán, hỗ trợ, phân tích và nhiều bên xử lý thay khác. Việc nhấn “Xóa tài khoản” không tự động xóa dữ liệu đã chuyển cho họ.

Thiết kế cần:

1. Inventory cho biết đối tác nào nhận loại dữ liệu gì và vai trò xử lý theo hợp đồng.
2. Hợp đồng/quy trình quy định yêu cầu xóa, giữ, phản hồi, thời hạn và ngoại lệ áp dụng.
3. Có cơ chế gửi yêu cầu xác thực theo định danh dữ liệu thích hợp; không lộ thông tin quá mức.
4. Ghi trạng thái và bằng chứng phản hồi; phân biệt ACK nhận yêu cầu với hoàn tất xử lý.
5. Có escalation khi đối tác không phản hồi, thay đổi API hoặc không thể xóa một bản sao.
6. Khi ngừng tích hợp, có kế hoạch xử lý dữ liệu tồn dư thay vì để dữ liệu tại tài khoản vendor không còn được quản lý.

Đối với bản tải xuống trên thiết bị người dùng hoặc bản đã chia sẻ cho một bên độc lập, tổ chức có thể không kiểm soát được mọi bản sao. Phải đánh giá trách nhiệm và khả năng thực tế theo chính sách pháp lý, **không hứa xóa được dữ liệu ở nơi mình không có khả năng thực thi**.

## 18. Thiết kế trải nghiệm người yêu cầu

Privacy by design không chỉ là batch job. Người dùng cần biết mình đang yêu cầu điều gì, hệ quả đến dịch vụ và cách theo dõi.

### Những yếu tố giao diện nên có

- Nút hoặc đường dẫn yêu cầu xóa dễ tìm; không tạo dark pattern buộc người dùng qua nhiều vòng vô ích.
- Mô tả phạm vi: tài khoản, dữ liệu hồ sơ, dữ liệu hoạt động, bản sao liên quan và phần có thể cần giữ.
- Cho biết điều gì có thể không đảo ngược, đặc biệt dữ liệu và tính năng mất sau khi xóa.
- Xác minh danh tính tương xứng, có đường cho trường hợp mất quyền truy cập tài khoản.
- Xác nhận đã **nhận yêu cầu** với mã và kênh tra cứu; nêu thời hạn xử lý theo chính sách thực tế.
- Báo trạng thái và kết quả bằng ngôn ngữ dễ hiểu; giải thích ngoại lệ cụ thể ở mức phù hợp.
- Có kênh liên hệ, phản đối hoặc bổ sung thông tin theo yêu cầu áp dụng.

**Tránh thông báo:** “Chúng tôi đã xóa toàn bộ dữ liệu khỏi hệ thống và tất cả bản sao” khi các đích còn pending hoặc backup đang chờ hết vòng đời. Nếu đang xử lý, hãy nói “Yêu cầu đã được ghi nhận; một số hệ thống vẫn đang thực thi theo chính sách.”

### Người dùng cần quyết định một lần hay nhiều lần?

Với thao tác khó đảo ngược, nên đưa ra xác nhận có ngữ cảnh. Nhưng bắt người dùng liên tục đọc cùng một cảnh báo không nâng cao bảo mật. Chọn ma sát theo rủi ro, tránh động cơ gây khó khăn cho người muốn thực thi quyền hợp lệ.

## 19. Kiểm chứng hệ thống: quan sát kết quả thay vì tin HTTP 200

Một job trả thành công chỉ chứng minh một đoạn mã đã chạy. Để kiểm tra quyền xóa và retention cần kiểm chứng cả các bản sao, những điều kiện ngoại lệ và khả năng chống tái xuất hiện.

### Bộ kịch bản test nên có

1. **Yêu cầu hợp lệ:** chủ thể được xác minh, phần dữ liệu được phép xóa biến mất khỏi đường phục vụ và nguồn lưu.
2. **Yêu cầu giả mạo:** A gửi subject ID của B; không xóa, không rò rỉ B có tồn tại hay không.
3. **Retention exception:** một chứng từ được giữ hợp lệ nhưng thông tin marketing không còn cần phải xóa.
4. **Nhiều phiên bản dữ liệu:** record version, search index, cache, object versions và warehouse không còn phục vụ dữ liệu bị xóa.
5. **Retry và duplicate:** cùng request gửi nhiều lần không gây xóa chéo hoặc sinh case mâu thuẫn.
6. **Lỗi giữa chừng:** một service mất kết nối, case vẫn pending, có retry và escalation.
7. **Backup restore:** khôi phục snapshot cũ trong môi trường cách ly và chứng minh deletion journal ngăn resurrection.
8. **Event replay:** phát lại bản ghi cũ; tombstone/version check ngăn tái tạo thông tin đã xóa.
9. **Legal hold hết hạn:** dữ liệu hết hold được đánh giá và xóa theo policy mới, không giữ vô hạn.
10. **Xóa theo lịch:** dữ liệu đến hạn tự purge cả khi không có yêu cầu từ người dùng.
11. **Đối tác:** nhận phản hồi đáng tin; trạng thái không bị ACK giả đánh dấu complete.
12. **Kiểm tra privacy của audit:** log không tái lưu email, secret hoặc hồ sơ đã xóa.

### Một số chỉ số hữu ích

| Chỉ số | Ý nghĩa |
| --- | --- |
| Deletion completion latency | Từ khi yêu cầu hợp lệ được ghi nhận đến khi phạm vi xử lý đạt tiêu chí hoàn tất |
| Retention expiry lag | Độ trễ từ thời điểm đủ điều kiện xóa đến khi hoàn tất |
| Pending/failed targets | Số đích chưa xử lý, quá hạn hoặc lỗi |
| Verified coverage | Tỷ lệ data store có đường xóa và kiểm chứng được diễn tập |
| Resurrection incidents | Số lần dữ liệu đã xóa tái xuất hiện sau replay/restore |
| Valid exceptions under review | Số ngoại lệ đang được giữ và đã được rà soát đúng hạn |
| Data minimization drift | Dữ liệu thu thập mới hoặc bản sao mới chưa gắn retention policy |

Đo độ trễ theo **các phân vị** và phân nhóm hệ thống, loại dữ liệu, căn cứ giữ thay vì chỉ dùng một con số trung bình. Một job kéo dài bất thường trong một kho ít được dùng vẫn có thể tạo rủi ro đáng kể. Các hạn bắt buộc cần được thiết lập theo chính sách thực tế, không suy ra từ số liệu thử nghiệm.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Chỉ xóa database chính | PII tồn tại trong search, analytics, backup | Data lineage và orchestration theo từng đích |
| Soft delete rồi coi như đã xóa | Dữ liệu tiếp tục hiện diện trong lưu trữ | Purge thực tế, kiểm tra truy cập và retention |
| Một cờ deleted chung cho mọi dữ liệu | Không diễn tả phần giữ theo nghĩa vụ | Quyết định theo dataset, mục đích và ngoại lệ |
| Không lưu policy version | Không giải thích được vì sao bản ghi còn/đã xóa | Policy có owner, version và evidence |
| Giữ dữ liệu “đề phòng” vô thời hạn | Vi phạm mục tiêu giảm dữ liệu, tăng ảnh hưởng khi lộ | Thiết kế retention theo mục đích và đánh giá định kỳ |
| Không xử lý replay và DR | Dữ liệu xuất hiện lại sau restore | Deletion journal, restore gating và test |
| Xóa dữ liệu đang có hold hợp lệ | Mất chứng cứ hoặc dữ liệu bắt buộc giữ | Kiểm tra phạm vi hold trong policy decision |
| Lưu bản sao hồ sơ trong audit/ticket | Tạo kho PII mới không được quản lý | Bằng chứng tối thiểu, bảo vệ và TTL |
| Tin subject ID từ client | Xóa dữ liệu của người khác | Authorization tại server theo chủ thể/tenant |
| ACK khi chỉ vừa nhận message | Báo hoàn thành sai | Completion contract và verification tại đích |
| Hash email rồi gọi vô danh | Có thể tái nhận diện, tiếp tục liên kết | Đánh giá anonymization thực tế |
| Giữ tombstone vĩnh viễn | Biến danh sách đã xóa thành kho định danh lâu dài | Retention theo replay window, quyền và mục đích |
| Không nói rõ dữ liệu không thể xóa | Hứa sai với người dùng, khó kiểm toán | Công khai phạm vi, ngoại lệ và tình trạng xử lý |

## 21. Tình huống ứng dụng tổng hợp

### Tình huống A — SaaS đóng tài khoản nhưng hóa đơn cần giữ

**Bối cảnh:** Người dùng yêu cầu xóa tài khoản. Profile, marketing preferences, invoices và log bảo mật cùng tồn tại.

**Thiết kế:** dùng policy decision cho từng nhóm. Xóa profile và thông tin marketing không còn mục đích; vô hiệu session/token; hạn chế hóa đơn theo căn cứ giữ hợp lệ; giảm định danh trong log nếu có thể; đặt thời hạn rà soát cho phần còn giữ. Phản hồi rõ phần hoàn tất và phần giữ lại.

**Bẫy:** xóa toàn bộ hóa đơn chỉ vì nút “Xóa tài khoản” được bấm; hoặc dùng lý do có hóa đơn để giữ toàn bộ profile vô thời hạn.

### Tình huống B — Rebuild kho dữ liệu từ nguồn thô

**Bối cảnh:** Dữ liệu khách đã xóa trong OLTP nhưng một job data warehouse chạy lại các file sự kiện raw chứa ID cũ.

**Thiết kế:** theo dõi data lineage, đưa deletion decisions vào pipeline rebuild, lọc/tái xử lý dataset còn thuộc phạm vi xóa, bảo đảm tombstone và version logic ngăn replay cũ. Sau rebuild, kiểm tra theo tập subject test có kiểm soát.

**Bẫy:** chỉ xóa bảng warehouse hiện tại mà không xử lý nguồn thô và bản rebuild.

### Tình huống C — Khôi phục sau ransomware

**Bối cảnh:** Đội DR dùng backup từ tuần trước. Trong tuần đó có nhiều yêu cầu xóa đã hoàn thành.

**Thiết kế:** phục hồi vào vùng cách ly, áp dụng lại deletion journal được bảo vệ, dựng lại các index/caches, xác nhận không còn dữ liệu thuộc yêu cầu xóa đã hoàn tất rồi mới mở dịch vụ.

**Bẫy:** ưu tiên RTO bằng cách mở cho truy cập ngay từ snapshot, vô tình tái công khai hồ sơ đã xóa.

### Tình huống D — Bộ dữ liệu dùng phát triển mô hình

**Bối cảnh:** Dữ liệu hành vi người dùng được sao vào bộ huấn luyện và các tập đánh giá. Người dùng yêu cầu xóa sau khi dữ liệu đã tham gia pipeline.

**Thiết kế:** inventory nguồn dữ liệu và phiên bản dataset, chính sách loại trừ khỏi các vòng huấn luyện tiếp theo, xóa hoặc xử lý bản sao trong phạm vi kiểm soát, đánh giá các tác động còn lại theo công nghệ và nghĩa vụ áp dụng. Nếu một mô hình đã huấn luyện không có khả năng xóa ảnh hưởng của từng chủ thể một cách bảo đảm, không tuyên bố “đã xóa khỏi mô hình” khi chưa có phương pháp đánh giá phù hợp.

**Bẫy:** đồng nhất xóa row trong bảng training với việc loại bỏ mọi ảnh hưởng từ mô hình đã được huấn luyện.

## 22. Checklist đánh giá kiến trúc trước triển khai

- [ ] Đã biết mục đích, căn cứ, chủ sở hữu và phạm vi cho từng nhóm dữ liệu cá nhân.
- [ ] Có inventory và data lineage đến các kho phụ thuộc, đối tác, backup và môi trường DR.
- [ ] Mỗi nhóm dữ liệu có trigger retention, policy version, hành động hết hạn và người phê duyệt.
- [ ] Quyền yêu cầu xóa có kênh dễ tiếp cận, xác minh danh tính tương xứng, ngăn xóa vượt tenant.
- [ ] Xử lý theo dataset/purpose; ngoại lệ có căn cứ, phạm vi tối thiểu và lịch rà soát.
- [ ] Soft delete không được coi là bằng chứng purge; có lịch xóa vật lý hoặc cơ chế phù hợp.
- [ ] Anonymization/pseudonymization và crypto-erasure được đánh giá theo khả năng tái nhận diện và phục hồi thực.
- [ ] Có durable orchestration, retry, idempotency, trạng thái từng đích và completion contract.
- [ ] Search, cache, CDN, log, warehouse, event streams và bên xử lý thay được xem xét đầy đủ.
- [ ] Replay, offline sync và restore không làm dữ liệu đã xóa xuất hiện lại.
- [ ] Backup lifecycle và quy trình phục hồi đáp ứng chính sách, không tuyên bố xóa khi còn đường giải mã.
- [ ] Người vận hành deletion chỉ có quyền cần thiết; authorization không dựa vào client.
- [ ] Phản hồi người dùng phân biệt nhận yêu cầu, đang xử lý, hoàn tất và ngoại lệ.
- [ ] Audit đủ chứng minh xử lý nhưng không lưu lại bản sao PII dư thừa.
- [ ] Có kiểm thử xóa theo yêu cầu, xóa theo lịch, legal hold, failure, cross-tenant và restore.
- [ ] Đã thiết lập người chịu trách nhiệm, tiêu chí hoàn tất, deadline và giám sát backlog.

## 23. Bài tập thiết kế

**Bối cảnh:** Một nền tảng thương mại điện tử có các kho:

- OLTP lưu tài khoản, địa chỉ, giỏ hàng, hóa đơn.
- Search lưu tên, email và lịch sử sản phẩm xem gần đây.
- Event bus giữ sự kiện đơn hàng và hành vi người dùng.
- Warehouse cập nhật mỗi đêm, có dataset cho phân tích.
- Backup mỗi ngày, giữ theo chu kỳ nội bộ 45 ngày (giả định).
- Vendor email marketing và vendor hỗ trợ khách hàng.

Một khách hàng yêu cầu xóa dữ liệu trong khi đang có tranh chấp về một đơn hàng. Nhóm vận hành muốn đóng ticket ngay khi lệnh xóa account trong OLTP trả thành công.

### Câu hỏi

1. Dữ liệu nào cần phân loại riêng? Điều kiện tranh chấp ảnh hưởng phần nào?
2. Những hệ thống nào có thể giữ bản sao sau khi OLTP xóa?
3. Làm sao ngăn warehouse hoặc backup tái tạo dữ liệu?
4. Khi nào được trả trạng thái completed và thông báo nội dung gì?
5. Cần kiểm soát gì để một request giả mạo không xóa tài khoản khác?

### Gợi ý lời giải

**Bước 1 — Xây ma trận quyết định.** Tách profile, địa chỉ giao hàng, marketing, giỏ hàng, hóa đơn, giao dịch tranh chấp, log và sự kiện phân tích. Xác định mục đích, căn cứ, trigger, exception, thời hạn và chủ sở hữu cho từng tập. Chỉ giữ phần tranh chấp/chứng từ thực sự cần theo quyết định hợp lệ, hạn chế truy cập.

**Bước 2 — Tạo case xóa.** Xác minh yêu cầu, giải quyết subject/tenant từ danh tính đáng tin, quyết định theo policy version và tạo công việc idempotent cho OLTP, search, event/warehouse, vendor và các cơ chế backup phù hợp.

**Bước 3 — Loại bỏ hoặc giới hạn.** Vô hiệu token và đường truy cập thông thường; xóa hoặc xử lý các dữ liệu hết mục đích; giữ phần liên quan tranh chấp trong miền quyền riêng, có lịch rà soát. Không xóa hóa đơn hợp lệ chỉ bằng một cờ account_deleted.

**Bước 4 — Ngăn xuất hiện lại.** Áp dụng deletion decisions khi warehouse rebuild và event replay. Với backup, thiết lập vòng đời và restore gating; thử nghiệm khôi phục snapshot trước yêu cầu xóa rồi chạy reconciliation ở môi trường cách ly.

**Bước 5 — Kiểm chứng và phản hồi.** Xác minh kết quả theo từng đích, phân biệt phần còn giữ và đang chờ. Nếu vendor chưa xác nhận, không tuyên bố hoàn thành toàn bộ. Khi phần dữ liệu còn được giữ đã hết căn cứ, hệ thống phải khởi động lại đánh giá để xóa đúng hạn.

### Tiêu chí đạt

Lời giải phải đáp ứng **hai mặt**: không xóa nhầm hoặc xóa dữ liệu phải giữ, đồng thời không giữ quá mức phần dữ liệu được phép xóa. Có chứng cứ cho từng đích, cơ chế ngăn resurrection và thông báo trung thực cho người yêu cầu. Các giả định về thời hạn pháp lý phải được xác minh, không lấy từ ví dụ làm quy định.

## 24. Kết luận

**Right to delete** và **retention** là hai khả năng kiến trúc gắn liền với toàn bộ vòng đời dữ liệu. Quyền xóa cần một quy trình xác minh, đánh giá căn cứ, fan-out xử lý, đối soát và phản hồi; retention cần policy rõ mục đích, thời hạn, ngoại lệ và cơ chế hết hạn tự động. Cả hai phải bao phủ các bản sao, hệ thống dẫn xuất, đối tác và khả năng khôi phục sau sự cố.

Thiết kế an toàn không chỉ hỏi “có lệnh DELETE hay không” mà phải hỏi: **Dữ liệu tồn tại để làm gì, đến khi nào, ở những đâu, ai có quyền quyết định giữ/xóa, hệ thống chứng minh hoàn tất như thế nào và điều gì ngăn dữ liệu quay trở lại?** Khi câu trả lời được hiện thực bằng nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và các thử nghiệm tin cậy, quyền riêng tư mới trở thành tính chất thực sự của sản phẩm.
