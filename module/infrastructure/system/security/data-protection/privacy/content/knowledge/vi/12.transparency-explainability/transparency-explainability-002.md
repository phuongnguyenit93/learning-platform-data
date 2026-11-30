# Theo dõi dữ liệu đang được dùng vào việc gì

> **Chương:** Minh bạch và giải thích  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; ứng dụng Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, Data Engineering, Backend, Security, Privacy/Legal, QA, Data Governance và Operations.  
> **Đầu ra:** Một cách theo dõi được **ai hoặc hệ thống nào đã sử dụng nhóm dữ liệu nào, vào mục đích gì, theo hoạt động nào, truyền tới đâu, dựa trên chính sách nào và có bằng chứng gì** — đồng thời nhận diện những điều còn chưa quan sát được.

## 1. Câu hỏi khó hơn “Chúng ta có dữ liệu gì?”

Một ứng dụng học trực tuyến thu tiến độ bài học để hiển thị phần học còn dang dở. Sau đó nhóm phân tích sao chép các sự kiện học vào kho dữ liệu để đo tỷ lệ hoàn thành, một nhà cung cấp thông báo dùng tiến độ để gửi lời nhắc, và một nhóm khác thử xây mô hình dự đoán học viên có nguy cơ bỏ học.

**Cùng một loại dữ liệu đã được dùng cho nhiều hoạt động khác nhau.** Biết rằng bảng tiến độ tồn tại là chưa đủ. Người dùng và tổ chức còn cần biết **những lần sử dụng thực tế**: dữ liệu có bị đọc cho quảng cáo không, có được chuyển cho nhà cung cấp mới không, có được đưa vào huấn luyện mô hình không, hay chỉ phục vụ chức năng hiển thị tiến độ?

**Theo dõi dữ liệu đang được dùng vào việc gì** là hoạt động liên tục đối chiếu:

1. **Mục đích được công bố, đánh giá và phê duyệt** (ý định/giới hạn).
2. **Dữ liệu, hệ thống, quyền và luồng xử lý được thiết kế** (khả năng).
3. **Những thao tác xử lý thực sự đã diễn ra và có bằng chứng** (thực tế quan sát được).
4. **Khoảng trống hoặc sai lệch** giữa ý định, thiết kế, hoạt động và thông tin giải thích cho cá nhân.

Mục tiêu không phải ghi lại mọi byte dữ liệu vào một hệ thống giám sát mới. Mục tiêu là tạo **bằng chứng đủ tin cậy, tối thiểu và có thể kiểm tra** để trả lời câu hỏi về mục đích xử lý, giới hạn sử dụng và tác động đối với con người.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **data inventory**, **data flow map**, **data lineage**, **purpose register**, **processing event** và **audit trail**.
- Thiết kế cơ chế gắn mục đích với luồng thu thập, truy vấn, job dữ liệu, chia sẻ, phân tích và sử dụng mô hình.
- Xác định metadata nên ghi để kiểm tra hoạt động mà không sao chép dữ liệu cá nhân vào log.
- So sánh **mục đích đã duyệt** với **mục đích tác vụ khai báo** và **hành vi có thể quan sát**, phát hiện tình trạng *purpose drift*.
- Trình bày cho người dùng ở mức phù hợp: loại dữ liệu nào được dùng, cho mục đích nào, bên nhận nào và cách thực hiện quyền.
- Xây bộ kiểm thử và quy trình vận hành để quản lý ngoại lệ, sai lệch và thay đổi mục đích.

## 2. Ba lớp cần quan sát: khai báo, thực thi và bằng chứng

Một tổ chức có thể có chính sách quyền riêng tư được viết tốt nhưng một SDK vẫn gửi dữ liệu sang bên nhận không được đề cập. Ngược lại, một truy vấn kỹ thuật có vẻ bất thường có thể phục vụ khôi phục dữ liệu, bảo mật hoặc thực hiện quyền của chủ thể theo điều kiện đã được xác minh. Vì vậy, **không kết luận chỉ từ một dòng log hoặc tên job**.

| Lớp | Câu hỏi | Ví dụ nguồn | Điều chưa thể tự kết luận |
| --- | --- | --- | --- |
| **Mục đích và chính sách đã xác định** | Được phép làm gì, với dữ liệu/nhóm người/bên nhận nào? | Purpose register, thông báo quyền riêng tư, quyết định Legal/Privacy, hợp đồng xử lý | Không chứng minh rằng hệ thống đã thực sự làm đúng. |
| **Thiết kế và khả năng kỹ thuật** | Dữ liệu có thể đi đến đâu, ai có khả năng đọc hoặc xuất? | Data inventory, IAM, schema, API, pipeline DAG, hợp đồng bên nhận | Quyền có tồn tại không chứng minh quyền đã được dùng. |
| **Hoạt động được quan sát** | Khi nào hệ thống/nhân sự xử lý dữ liệu, cho hoạt động và đích nào? | Audit log, job log, lineage, network egress, consent decisions, access records | Thiếu sự kiện không chứng minh không có xử lý; log có thể thiếu hoặc sai. |
| **Đối chiếu và điều tra** | Hành vi thực tế có khớp phạm vi đã duyệt và thông báo không? | Kiểm tra policy, kiểm thử chủ động, phân tích sai lệch, bằng chứng từ nhà cung cấp | Cần đánh giá bối cảnh và tính hợp lệ, không chỉ so khớp mã. |

**Phân biệt quan trọng:** Một bản ghi **“job chạy với purpose_id=ANALYTICS”** chỉ là tuyên bố của job nếu không được đối chiếu với cấu hình, đầu vào, quyền, đầu ra và hoạt động thực tế. Mục đích không thể được đảm bảo chỉ bằng một chuỗi ký tự do client hoặc người dùng hệ thống tự khai báo.

## 3. Những khái niệm hỗ trợ việc theo dõi sử dụng dữ liệu

| Khái niệm | Trả lời chủ yếu | Vai trò trong bài |
| --- | --- | --- |
| **Data inventory** | Dữ liệu/tập dữ liệu nào tồn tại, thuộc về ai, ở đâu, có owner nào? | Danh sách đối tượng cần theo dõi và người chịu trách nhiệm. |
| **Purpose register** | Xử lý dữ liệu để đạt kết quả gì; điều kiện, trường và bên nhận được phép là gì? | Chuẩn tham chiếu khi đối chiếu. |
| **Data flow mapping** | Dữ liệu đi qua các hệ thống và bên nhận nào? | Các điểm truyền/nhận cần quan sát. |
| **Data lineage** | Tập dữ liệu dẫn xuất được tạo từ nguồn nào, qua biến đổi gì? | Truy vết hệ quả của việc sử dụng/tái sử dụng và bản sao. |
| **Processing activity** | Hành động thực tế đối với dữ liệu: thu, đọc, xuất, suy luận, xóa... | Đơn vị hoạt động cần mô tả hoặc ghi nhận. |
| **Access audit** | Ai hoặc service nào đã truy cập tài nguyên nào và khi nào? | Bằng chứng kỹ thuật, cần thêm mục đích và bối cảnh. |
| **Consent/choice state** | Hoạt động nhất định có đủ điều kiện theo lựa chọn hiện tại của cá nhân không? | Một đầu vào kiểm soát khi hoạt động dựa trên sự đồng ý. |
| **Explainability** | Vì sao dữ liệu được xử lý, kết quả/quyết định nào có liên quan, có thể giải thích gì? | Đầu ra dành cho chủ thể, người kiểm toán và đội vận hành. |

Một **data catalog** có thể cung cấp schema, chủ sở hữu và lineage; một công cụ SIEM có thể lưu access events; hệ thống quyền riêng tư có thể lưu mục đích và yêu cầu của chủ thể. Không bắt buộc xây “một database khổng lồ chứa mọi thứ”. Hãy **liên kết bằng mã định danh ổn định, phân quyền và bằng chứng**.

## 4. Xác định đơn vị theo dõi: “dữ liệu đang được dùng” là thao tác nào?

Trong đời thực, cùng một trường email có thể xuất hiện trong đăng nhập, gửi vé, hỗ trợ khách hàng, log lỗi, dashboard và file tải về. Để theo dõi, hãy chia hoạt động theo **động từ xử lý và đích đến**.

| Hoạt động | Ví dụ | Dấu vết phù hợp cần xem |
| --- | --- | --- |
| **Thu thập / nhận** | Người dùng gửi email trong form đăng ký | API endpoint, schema input, mục đích, hệ thống đích, phiên bản form |
| **Đọc / tra cứu** | Nhân viên hỗ trợ mở hồ sơ | Actor/service, vai trò, dataset, operation, ticket hoặc yêu cầu nghiệp vụ |
| **Biến đổi / kết hợp** | Ghép tiến độ học với lượt truy cập | Pipeline/job ID, input datasets, output dataset, phép biến đổi |
| **Suy luận / phân loại** | Tạo điểm rủi ro rời bỏ | Mục đích, nhóm đầu vào, model/version, nhóm đầu ra, người hưởng tác động |
| **Xuất / chia sẻ** | Gửi thông tin người nhận cho đơn vị vận chuyển | Recipient ID, data categories, purpose, transfer job, phản hồi |
| **Sử dụng để ra quyết định** | Tự động gợi ý khóa học hoặc hạn chế tài khoản | Decision/process ID, policy/model version, kết quả loại quyết định |
| **Lưu giữ / sao chép** | Backup, cache, data warehouse | Copy relationship, storage location, retention policy, quyền truy cập |
| **Xóa / ẩn danh / hạn chế** | Hết hạn retention hoặc yêu cầu hợp lệ | Dataset, action, phạm vi, trạng thái hoàn thành, nơi cần đối chiếu |

Không cần đưa **nội dung thô của bản ghi** vào audit để biết “job đã đọc bảng tiến độ và tạo một tập dữ liệu mới”. Một mô hình metadata có thể mô tả dataset, danh mục trường, purpose, operation, actor, recipient và bằng chứng.

### Hai mức quan sát

- **Mức hoạt động hoặc tập dữ liệu:** “Job REPORT-17 tổng hợp bảng tiến độ vào số liệu hoàn thành lúc 02:00”. Phù hợp cho quản trị mục đích, lineage, quyền và chia sẻ ở quy mô lớn.
- **Mức liên quan đến một cá nhân:** “Hoạt động nào có thể liên quan đến dữ liệu của học viên A?”. Có thể cần để xử lý quyền hoặc sự cố, nhưng phải có căn cứ, cơ chế xác minh và công cụ tra cứu phù hợp. Không mặc định ghi tên và mã định danh người dùng vào mọi log chỉ để có khả năng tìm kiếm.

## 5. Xây mô hình liên kết mục đích – dữ liệu – hoạt động – bên nhận

Để giải thích dữ liệu đang được dùng vào việc gì, cần liên kết các thực thể sau:

| Thực thể | Metadata cốt lõi | Điều kiện kiểm soát |
| --- | --- | --- |
| **Purpose** | purpose_id, mô tả dễ hiểu, owner, trạng thái duyệt | Căn cứ/điều kiện xử lý, nhóm chủ thể, trường và hoạt động phù hợp |
| **Dataset** | dataset_id, loại dữ liệu, hệ thống, nguồn, owner | Phân loại, retention, phạm vi chủ thể, quyền truy cập |
| **Operation** | operation_id, action, initiator/service, thời điểm | Có nằm trong mục đích và quyền đã duyệt không? |
| **Flow edge** | source, destination, dữ liệu truyền, phương thức | Bên nhận, trường, mục đích và yêu cầu chia sẻ được phép |
| **Derived dataset/model** | output_id, input_ids, transformation/model version | Mục đích đầu ra, rủi ro suy luận, tác động đối với chủ thể |
| **Evidence** | event/correlation ID, policy version, kết quả kiểm tra | Tin cậy, toàn vẹn, truy cập, thời hạn và khả năng kiểm chứng |
| **Data subject linkage** | Cách liên hệ dữ liệu tới nhóm hoặc chủ thể khi cần | Chỉ truy cập định danh thật khi có quyền và mục đích hợp lệ |

Một quan hệ minh họa:

~~~mermaid
flowchart LR
    P["Purpose P-COURSE:<br/>hiển thị tiến độ"] --> O1["Đọc hồ sơ tiến độ"]
    D[("Dataset: course_progress")] --> O1
    O1 --> U["UI học viên"]
    D --> O2["Job thống kê"]
    P2["Purpose P-METRIC:<br/>đếm hoàn thành"] --> O2
    O2 --> R[("Báo cáo tổng hợp")]
    D -.-> O3["Model dự đoán bỏ học"]
    P3["Purpose P-RISK:<br/>chờ review"] -.-> O3
    O3 -.-> X["Không triển khai trước<br/>khi đủ điều kiện"]
~~~

Sơ đồ cho thấy **đọc cùng một dataset không đồng nghĩa cùng một mục đích**. Những job khác nhau có thể cần chính sách, phân quyền, thông báo, retention và đánh giá tác động khác nhau.

## 6. Quy trình tám bước theo dõi mục đích sử dụng thực tế

### Bước 1 — Chọn phạm vi và câu hỏi kiểm chứng

Không bắt đầu bằng “thu mọi log”. Chọn một luồng có ý nghĩa, ví dụ “Tiến độ học được dùng ở những tính năng và dịch vụ nào?”. Xác định những mục đích cần xem, hệ thống thuộc phạm vi và mức chi tiết bằng chứng thực sự cần.

**Đầu ra:** câu hỏi kiểm soát, phạm vi xử lý, chủ sở hữu và những giới hạn quan sát đã biết.

### Bước 2 — Gắn mã mục đích với hoạt động đã duyệt

Product/Business cùng Legal/Privacy xác định từng mục đích cụ thể, nhóm dữ liệu, nhóm chủ thể, bên nhận, cơ sở/điều kiện xử lý và những giới hạn. Đặt purpose_id ổn định và version khi phạm vi thay đổi. Không coi một nhãn tổng quát như “analytics” là đủ nếu nó bao trùm nhiều mục đích khác nhau.

**Đầu ra:** purpose register được duyệt hoặc đánh dấu điểm còn phải xác minh.

### Bước 3 — Đối chiếu inventory và data flow

Engineering/Data truy các bảng, API, topic, queue, SDK, warehouse, log, cache, file xuất, bên thứ ba và nơi lưu dữ liệu dẫn xuất. Một data flow có thể chứa dữ liệu cá nhân ngay cả khi dữ liệu đi qua hệ thống mà không lưu lâu tại điểm nguồn.

**Đầu ra:** danh sách dataset/operation/recipient có ID và sơ đồ luồng; các điểm mù được ghi công khai.

### Bước 4 — Chọn điểm quan sát phù hợp

Thường cần quan sát tại **API/service**, **job scheduler/ETL**, **data access layer/warehouse**, **event producer/consumer**, **luồng export**, **SDK** và **nhà cung cấp**. Không nhất thiết bật ghi mọi thao tác đọc ở mức từng dòng: bắt đầu với thao tác có nguy cơ cao như xuất dữ liệu cá nhân, chạy mô hình, chia sẻ, thay đổi mục đích và sử dụng dữ liệu nhạy cảm.

**Đầu ra:** danh sách điểm quan sát, loại sự kiện, độ bao phủ dự kiến, người vận hành.

### Bước 5 — Ghi metadata xử lý ở mức tối thiểu

Thiết kế một cấu trúc event có operation_id, purpose_id, dataset_ids, action, actor/service, recipient nếu có, policy decision, thời điểm và correlation ID. Giới hạn việc ghi giá trị cá nhân thật; dùng tham chiếu và metadata, kiểm soát quyền/retention của chính audit log.

**Đầu ra:** hợp đồng sự kiện xử lý được quản trị và cơ chế bảo vệ.

### Bước 6 — Đối chiếu sự kiện với chính sách đã duyệt

Không chỉ kiểm tra purpose_id có tồn tại. Đánh giá **operation, data category, subject group, recipient và policy version** có được phép trong mục đích tương ứng không. Xem các luồng không có purpose_id, task tự khai báo sai mục đích, truy cập ngoài vai trò hoặc job dẫn xuất bị thêm nguồn dữ liệu.

**Đầu ra:** kết luận allow/deny/review ở nơi có thể cưỡng chế, cộng các cảnh báo/sai lệch cần điều tra.

### Bước 7 — Điều tra sai lệch và thực thi biện pháp

Phân loại: sai nhãn metadata, thiếu log, thay đổi nghiệp vụ chưa cập nhật, quyền truy cập quá rộng, sử dụng sai mục đích, hoặc sự cố kỹ thuật. Không tự coi mọi khác biệt là vi phạm đã được chứng minh. Nếu có nghi vấn nghiêm trọng, áp dụng cơ chế hạn chế tác vụ/đối tác và quy trình ứng phó phù hợp.

**Đầu ra:** issue có owner, bằng chứng, đánh giá tác động, biện pháp, thời hạn và kiểm tra sau sửa.

### Bước 8 — Chuyển bằng chứng thành minh bạch, quyền và cải tiến

Dùng dữ liệu đã xác minh để cập nhật thông báo quyền riêng tư, data map, retention, đánh giá tác động hoặc giải thích cho cá nhân; chỉ công bố những điều có thể chứng minh và phù hợp luật áp dụng. Khi có feature/SDK/recipient mới, kích hoạt lại các bước liên quan trước phát hành.

**Đầu ra:** mục đích và luồng luôn được cập nhật, có khả năng kiểm toán, đồng thời người dùng nhận được giải thích phù hợp.

~~~mermaid
flowchart TD
    A["Chọn mục đích và phạm vi"] --> B["Purpose register + data inventory"]
    B --> C["Data flow / lineage / bên nhận"]
    C --> D["Quan sát API, job, SDK,<br/>export và truy cập"]
    D --> E["Processing metadata events"]
    E --> F{"Khớp policy, scope,<br/>recipient và quyền?"}
    F -->|"Có"| G["Duy trì bằng chứng<br/>và giám sát"]
    F -->|"Không/chưa rõ"| H["Review, ngăn tác vụ nếu cần,<br/>điều tra và khắc phục"]
    G --> I["Minh bạch, quyền chủ thể,<br/>retention, đánh giá tác động"]
    H --> I
    I --> J{"Có thay đổi xử lý?"}
    J -->|"Có"| B
    J -->|"Không"| G
~~~

## 7. Thiết kế sự kiện theo dõi xử lý mà không tạo kho dữ liệu cá nhân mới

Một sự kiện vận hành nên mô tả **loại thao tác**, không chép dữ liệu người dùng. Ví dụ:

~~~json
{
  "event_id": "proc-2026-example-024",
  "occurred_at": "2026-11-30T10:12:00+07:00",
  "operation_id": "JOB-COURSE-AGGREGATE",
  "action": "AGGREGATE",
  "declared_purpose_id": "P-COURSE-METRICS",
  "policy_version": "scope-4",
  "input_dataset_ids": ["DS-COURSE-PROGRESS"],
  "output_dataset_ids": ["DS-WEEKLY-METRICS"],
  "data_categories": ["learning_progress"],
  "subject_group": "learners",
  "actor_type": "service",
  "actor_ref": "course-metrics-job",
  "recipient_ref": "internal-reporting",
  "policy_decision": "ALLOW",
  "correlation_ref": "run-example-204",
  "verification_status": "observed_by_pipeline"
}
~~~

Trong hệ thống thật, sự kiện này **không nên** chứa danh sách tên/email học viên, dữ liệu tiến độ thô, token truy cập hoặc query chứa thông tin bí mật. Độ chi tiết cần ghi phụ thuộc rủi ro và yêu cầu kiểm toán; một số trường như actor_ref, correlation_ref và thời điểm vẫn có thể liên quan đến cá nhân/nhân viên nên phải được phân quyền và có thời hạn lưu.

### Bốn tính chất của bằng chứng có giá trị

1. **Nguồn đáng tin:** Event được phát từ tầng thực thi hoặc giám sát có kiểm soát, không đơn thuần sao chép mục đích do client tự khai.
2. **Liên kết được:** Có ID để nối với purpose register, dữ liệu, job, thay đổi mã nguồn hoặc yêu cầu nghiệp vụ.
3. **Có khả năng phát hiện thiếu vắng:** Có kiểm kê điểm phải phát sự kiện và phương pháp đối chiếu; không dựa vào giả định “không có event tức không có hành động”.
4. **Có giới hạn:** Metadata/audit không thu rộng hơn nhu cầu, không tiết lộ dữ liệu thô, không lưu vô thời hạn và có người chịu trách nhiệm.

### Hai kiểu sự kiện cần phân biệt

| Sự kiện | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Policy decision** | Một tác vụ được đánh giá có được phép hay không, trước khi chạy | “DENY vì bên nhận không được duyệt”. |
| **Processing observation** | Một tác vụ đã bắt đầu, hoàn thành hoặc tạo đầu ra nào | “Export job hoàn thành, gửi tới recipient X”. |

**Một quyết định ALLOW không chứng minh đã xử lý; một sự kiện COMPLETED không tự chứng minh được phép.** Đối chiếu cả hai mới giúp đánh giá **quy trình kiểm soát** và **hành vi thực tế**. Có thể bổ sung trạng thái FAILED/PARTIAL/CANCELLED để không tuyên bố hoàn tất khi job lỗi.

## 8. Chặn sử dụng sai mục đích: từ quan sát sang thực thi

Theo dõi có giá trị hơn nếu hệ thống có thể **ngăn tác vụ rõ ràng nằm ngoài phạm vi** thay vì chỉ phát hiện sau. Tuy nhiên, không nên biến một sự kiện thiếu metadata thành kết luận pháp lý tự động; cần chính sách và xử lý an toàn theo loại tác vụ.

### 8.1. Chính sách xử lý minh họa

~~~yaml
purpose_id: "P-COURSE-METRICS"
description: "Đo tỷ lệ hoàn thành bài học theo nhóm tổng hợp"
owner: "Learning Product"
legal_privacy_review: "approved_in_training_scenario"
scope_version: "scope-4"
allowed_operations:
  - "AGGREGATE"
allowed_data_categories:
  - "learning_progress"
allowed_sources:
  - "DS-COURSE-PROGRESS"
allowed_destinations:
  - "DS-WEEKLY-METRICS"
allowed_recipients:
  - "internal-reporting"
disallowed_operations:
  - "SEND_TO_ADVERTISER"
  - "TRAIN_BEHAVIORAL_AD_MODEL"
handling_unknown_policy: "REVIEW_AND_BLOCK_FOR_THIS_PURPOSE"
monitoring:
  require_decision_event: true
  require_observation_event: true
  drift_alerts:
    - "new_destination"
    - "new_data_category"
    - "new_recipient"
    - "purpose_mismatch"
review_triggers:
  - "new_source"
  - "changed_transform"
  - "new_recipient"
  - "new_purpose"
~~~

Các giá trị **chỉ mô phỏng cấu trúc chính sách**. Trên sản phẩm thật, Legal/Privacy phải xác minh điều kiện xử lý, chủ thể và tính cần thiết; Product chịu trách nhiệm nhu cầu nghiệp vụ; Engineering/Security quyết định cách triển khai kỹ thuật.

### 8.2. Quyết định trước truy vấn hoặc export

~~~pseudo
function handleProcessingRequest(request):
    actor = authenticateAndAuthorize(request)
    policy = findApprovedPolicy(request.purposeId)
    if policy is missing:
        return blockAndReview()

    data = resolveDatasetMetadata(request.datasetIds)
    recipient = resolveVerifiedRecipient(request.recipientId)
    if not policy.permits(actor, request.operation, data, recipient):
        recordMinimalDecision("DENY", request)
        return deny()

    if not requiredContextAndRightsSatisfied(request, policy):
        recordMinimalDecision("REVIEW", request)
        return blockAndReview()

    decisionId = recordMinimalDecision("ALLOW", request)
    outcome = executeWithApprovedFieldContract(request, policy)
    recordProcessingOutcome(decisionId, outcome.metadataOnly)
    return outcome.approvedResponse
~~~

Đoạn trên là **giả mã**. Khi xử lý thật cần xác thực mạnh, chính sách có phiên bản, transaction, bảo vệ log, kiểm soát lỗi và kiểm tra các điều kiện của từng hoạt động. Nếu chính sách không rõ, một job phụ có thể bị chặn để review; không mặc định dừng mọi hoạt động khác có căn cứ hợp lệ, như bảo vệ tài khoản, đáp ứng quyền hoặc xóa dữ liệu.

### 8.3. Vì sao không tin purpose_id tự khai?

Một người có quyền xem kho tiến độ có thể chạy truy vấn xuất toàn bộ dữ liệu và gắn nhãn P-METRICS. Nhãn này **không biến việc xuất thành tổng hợp**. Cần so khớp: loại truy vấn, dữ liệu đầu ra, lượng trường, người nhận, quyền và đích đến. Với job tự động, kiểm tra pipeline DAG, code review và schema output là cách bổ sung bằng chứng.

## 9. Truy vết dữ liệu dẫn xuất và mô hình suy luận

Việc sử dụng dữ liệu không dừng ở lúc đọc bảng nguồn. Một job có thể tạo tập dữ liệu mới, điểm dự đoán, embedding hoặc báo cáo. Từ góc nhìn minh bạch, cần biết **nguồn nào đã đóng góp, hoạt động nào tạo ra đầu ra, đầu ra có thể còn liên quan đến cá nhân hay không và được dùng tiếp để làm gì**.

| Tài sản | Đầu vào | Hoạt động | Đầu ra | Điều cần xem |
| --- | --- | --- | --- | --- |
| Bảng tiến độ | Bài học đã hoàn thành | Ghi tiến độ | Hồ sơ cá nhân | Mục đích cung cấp chức năng học tập |
| Báo cáo tuần | Nhiều hồ sơ tiến độ | Tổng hợp | Tỷ lệ hoàn thành theo nhóm | Kích thước nhóm, khả năng nhận diện lại, thời hạn |
| Mô hình đề xuất | Tiến độ và chủ đề lựa chọn | Huấn luyện/suy luận | Gợi ý khóa học | Mục đích mới hay cũ, điều kiện, phiên bản mô hình, tác động |
| Điểm rời bỏ | Lịch sử học, hành vi | Chấm điểm | Nhãn rủi ro theo người | Dữ liệu suy luận có thể là dữ liệu cá nhân; ai xem/dùng để quyết định |
| Tập dữ liệu chia sẻ | Một số trường từ tiến độ | Lọc và chuyển | Bản sao nhà cung cấp | Trường thực được gửi, mục đích, quyền và khả năng xóa |

Nếu đã tổng hợp hoặc bút danh hóa, **không tự kết luận vô danh**. Cần đánh giá khả năng xác định cá nhân qua nhóm nhỏ, khóa ánh xạ, dữ liệu khác và bối cảnh. Việc một mô hình được huấn luyện bằng dữ liệu cá nhân không đồng nghĩa mọi trọng số luôn là dữ liệu cá nhân, nhưng cũng không có nghĩa các đầu ra và rủi ro suy luận có thể bỏ qua; cần đánh giá thực tế.

### Lineage có thể giúp gì cho quyền và xóa?

Khi người dùng yêu cầu xóa/hạn chế theo điều kiện áp dụng, sơ đồ lineage giúp tìm những tập dữ liệu dẫn xuất và bên nhận có liên quan. Tuy nhiên, biết tuyến nguồn–đích không có nghĩa mọi bản ghi đầu ra có thể xóa tự động; phải xem khả năng liên hệ đến cá nhân, nghĩa vụ lưu giữ, thiết kế kỹ thuật và những trường hợp không thể xóa chọn lọc ngay. Khi cần, xây kế hoạch xử lý hoặc hạn chế phù hợp và kiểm chứng.

## 10. Theo dõi ở các điểm khó nhìn thấy

### 10.1. SDK, cookie và dữ liệu thu ngầm

SDK có thể tự gửi page URL, IP, mã thiết bị, thời điểm, thuộc tính phiên hoặc sự kiện. Danh mục mục đích nói “thống kê lượt truy cập” không chứng minh SDK chỉ đếm tổng hợp. Cần kiểm tra request thực, cấu hình thu, bên nhận và trạng thái lựa chọn khi có yêu cầu đồng ý; không chỉ đọc tài liệu marketing của công cụ.

### 10.2. SQL thủ công và công cụ BI

Một báo cáo BI có thể xuất dữ liệu chi tiết vượt nhu cầu khi người phân tích thay filter. Xem quyền dataset, truy vấn chạy, số cột/loại dữ liệu, destination và file export. Không nhất thiết lưu nguyên câu SQL nếu nó có thể chứa giá trị cá nhân; có thể giữ query ID, fingerprint, nguồn/đích và bản ghi truy vấn ở kho kiểm soát riêng khi cần.

### 10.3. Hàng đợi, batch và job định kỳ

Sự kiện được đưa vào hàng đợi khi được phép nhưng xử lý sau khi chính sách/consent thay đổi. Với hoạt động có thể bị thu hồi quyền xử lý, consumer cần chính sách kiểm tra cập nhật trước khi thực hiện side effect. Audit cần phân biệt **queued, started, completed, cancelled**, tránh kết luận từ sự kiện đầu vào.

### 10.4. Log, support ticket và tệp xuất

Hỗ trợ khách hàng có thể chép số điện thoại, ảnh giấy tờ hoặc lịch sử giao dịch vào ticket; debugging có thể ghi request body; nhân viên có thể tải CSV về máy cá nhân. Những điểm này vừa có **dữ liệu cá nhân mới**, vừa có **mục đích sử dụng mới hoặc bản sao ngoài luồng**. Đánh giá cách kiểm kê, hạn chế quyền, phát hiện xuất và retention phù hợp.

### 10.5. Nhà cung cấp và xử lý sau khi chuyển

Audit nội bộ có thể chứng minh đã gửi dữ liệu sang bên X, nhưng chưa tự chứng minh bên X đã dùng dữ liệu thế nào hoặc đã xóa khi nào. Cần cơ chế hợp đồng, danh mục bên xử lý phụ, báo cáo, chứng cứ, kiểm tra kỹ thuật hợp lý và quy trình xử lý yêu cầu. Tách rõ **đã gửi**, **đã được nhà cung cấp xác nhận nhận**, **đã xử lý** và **đã xác minh kết thúc**.

### 10.6. Hoạt động không quan sát được

Không có log về việc đọc file PDF không chứng minh chưa ai tải bản sao từ trước. Có thể cần kiểm soát truy cập vào kho gốc, hạn chế export, định dạng có quản lý hoặc quy trình kiểm kê thủ công. Tài liệu phải ghi **giới hạn quan sát** thay vì tuyên bố đã bao phủ toàn bộ.

## 11. Tình huống xuyên suốt: nền tảng học trực tuyến

### 11.1. Các mục đích đã biết

Giả sử nền tảng có các mục đích được đánh giá:

| Mã | Mục đích | Nhóm dữ liệu cần xem | Giới hạn được giả định trong ví dụ |
| --- | --- | --- | --- |
| **P-LEARN** | Hiển thị tiến độ và tiếp tục bài học | Mã học viên, bài đã hoàn tất | Chỉ dịch vụ học và học viên/đầu mối có quyền |
| **P-STATS** | Đo tỷ lệ hoàn thành khóa theo nhóm | Tiến độ ở độ chi tiết phù hợp | Chỉ báo cáo tổng hợp, không xuất hồ sơ định danh |
| **P-NOTIFY** | Gửi nhắc lịch học đã được đánh giá | Kênh liên hệ và lịch phù hợp | Nhà cung cấp thông báo chỉ nhận trường cần |
| **P-RECOMMEND** | Gợi ý khóa học theo sở thích | Tiến độ, chủ đề lựa chọn | Dữ liệu và điều kiện xử lý phải được xác minh riêng |
| **P-ADPROFILE** | Nhắm quảng cáo theo hành vi học | Lịch sử hành vi và định danh | **Chưa được phê duyệt trong tình huống** |

Đây là mô hình giả định để tập luyện kiểm soát, **không phải kết luận rằng các hoạt động trên đều hợp pháp**. Đặc biệt P-RECOMMEND có thể đòi hỏi thêm điều kiện, minh bạch hoặc đánh giá tác động theo khung áp dụng.

### 11.2. Quan sát từ hệ thống

| Event / luồng | Khai báo | Quan sát kỹ thuật | Kết quả kiểm tra |
| --- | --- | --- | --- |
| Job COURSE-REPORT-01 đọc tiến độ và tạo báo cáo tổng | P-STATS | Output là số lượng theo nhóm đủ lớn; không có recipient ngoài | Phù hợp trong giả định; vẫn kiểm tra khả năng tái nhận diện |
| SDK gửi user ID + toàn bộ URL bài học tới analytics | P-STATS | Bên nhận bên ngoài và dữ liệu chi tiết hơn cấu hình mục đích | **Sai lệch cần review**, không tự coi số liệu đã ẩn danh |
| Nhân viên hỗ trợ tra email và tiến độ theo ticket | P-LEARN/SUPPORT | Truy cập từ tài khoản Support, có mã ticket | Xác minh quyền, mục đích hỗ trợ, phạm vi ticket |
| Job thử nghiệm tạo điểm bỏ học từ lịch sử học | P-ADPROFILE | Dẫn xuất dữ liệu mới theo từng người | Chặn/review vì mục đích chưa phê duyệt |
| API gửi email và lịch học cho nhà cung cấp thông báo | P-NOTIFY | Gửi đúng field contract, recipient đã duyệt | Khớp thiết kế nếu điều kiện và bằng chứng đầy đủ |
| Data warehouse tạo file CSV toàn bộ hồ sơ | P-STATS | Bản sao chi tiết, không phải thống kê tổng | Sai lệch cần điều tra; hạn chế export và xử lý file đã tạo |

### 11.3. Phát hiện và xử lý sai lệch SDK

1. **Ghi nhận bằng chứng:** Bản mô tả mục đích, cấu hình SDK, request metadata, loại dữ liệu quan sát, bên nhận và thời điểm (dùng dữ liệu thử).
2. **Đánh giá nguyên nhân:** SDK thêm thuộc tính mặc định, code tự gửi user ID, hay mục đích thực tế đã bị mở rộng mà không review?
3. **Giới hạn hoạt động khi cần:** Chặn trường/luồng vượt phạm vi, tắt tính năng phụ hoặc hoãn gửi cho đến khi có quyết định có thẩm quyền.
4. **Xác định dữ liệu đã chuyển:** Khoảng thời gian, nhóm chủ thể và bên nhận có thể bị tác động; không suy ra số người từ một request mẫu.
5. **Phối hợp:** Product, Privacy/Legal, Engineering/Data, Security và nhà cung cấp rà soát điều kiện, thông báo, sử dụng tiếp, retention và các biện pháp khắc phục.
6. **Xác minh sau sửa:** Dùng network tests và kiểm tra backend/vendor, cập nhật purpose register, data map, checklist thay đổi và bằng chứng.

### 11.4. Giải thích cho người học

Đừng trả người học một đoạn log chứa bảng kỹ thuật khó hiểu hoặc thông tin cá nhân khác. Một lời giải thích có ích có thể ở mức:

> “Tiến độ học được sử dụng để hiển thị các bài bạn đã hoàn thành và tiếp tục khóa học. Thông tin tổng hợp có thể được sử dụng để đánh giá việc hoàn thành các bài học theo mục đích đã được công bố. Nếu dịch vụ gợi ý cá nhân hóa được kích hoạt theo điều kiện áp dụng, một số dữ liệu về tiến độ và chủ đề quan tâm có thể được sử dụng để tạo đề xuất. Bạn có thể xem thông tin về các mục đích, bên nhận và kênh thực hiện quyền trong phần Quyền riêng tư.”

Trong sản phẩm thật, nội dung phải phản ánh **hành vi thực tế đã xác minh**, điều kiện xử lý, bên nhận và lựa chọn liên quan; không được công bố “chỉ dùng báo cáo tổng hợp” khi SDK vẫn gửi user ID. Nếu phát hiện sai lệch, không che giấu bằng câu giải thích chung; chuyển quy trình đánh giá, khắc phục và thông tin theo nghĩa vụ áp dụng.

## 12. Từ theo dõi nội bộ đến minh bạch với chủ thể dữ liệu

Theo dõi dữ liệu không chỉ phục vụ người kiểm toán. Nó giúp tổ chức giải thích một cách có căn cứ:

| Người dùng hỏi | Metadata và bằng chứng cần tìm | Giới hạn khi trả lời |
| --- | --- | --- |
| “Vì sao dịch vụ cần dữ liệu này?” | Purpose, dữ liệu cần, chức năng và căn cứ/điều kiện đã xác minh | Không dùng lý do mơ hồ như “phát triển kinh doanh”. |
| “Thông tin của tôi được dùng cho hoạt động gì?” | Nhóm dữ liệu liên quan, purpose, processing activity và hệ thống xử lý | Không suy đoán lịch sử sử dụng ở cấp cá nhân chỉ từ dữ liệu tổng hợp. |
| “Có chuyển thông tin cho bên ngoài không?” | Data flow, recipient, phạm vi, chứng cứ xuất và hợp đồng | Phân biệt bên nhận dự kiến với lần chuyển thực tế; bảo vệ thông tin người khác. |
| “Tại sao tôi nhận gợi ý này?” | Loại dữ liệu đầu vào, logic/chính sách ở mức giải thích phù hợp, đầu ra | Không đưa ra câu khẳng định nguyên nhân ở cấp cá nhân nếu hệ thống không thể chứng minh. |
| “Tôi có thể thay đổi hoặc xóa gì?” | Data subject linkage, purpose, retention, quyền và ngoại lệ áp dụng | Không hứa xóa hết nếu còn nghĩa vụ lưu hợp lệ; không từ chối chung chung. |
| “Dữ liệu còn ở đâu sau khi đóng tài khoản?” | Hệ thống lưu, bản sao, bên nhận, retention và trạng thái xử lý | Phân biệt lưu để thực hiện nghĩa vụ và sử dụng mới cho mục đích khác. |

### Ba cấp độ giải thích

**Cấp sản phẩm:** Bản thông báo dễ đọc về loại dữ liệu, mục đích, bên nhận và quyền. Đây là thông tin về **cách dịch vụ được thiết kế/xử lý nói chung**.

**Cấp hoạt động:** Mô tả các loại luồng dữ liệu đã được quan sát, kết quả kiểm soát và phạm vi áp dụng cho một tính năng hoặc kỳ báo cáo.

**Cấp cá nhân:** Khi có quyền/điều kiện phù hợp, xác định dữ liệu nào liên quan đến cá nhân cụ thể, mục đích và những sự kiện có thể đối chiếu. Cấp này cần xác minh danh tính, quyền đại diện và bảo vệ dữ liệu của bên thứ ba.

Không đánh đồng ba cấp. Một dashboard ghi “15.000 lượt sử dụng tính năng” không tự cho biết **cá nhân A** đã được dùng vào mô hình B hay chưa. Nếu chỉ có dữ liệu tổng hợp, hãy giải thích giới hạn quan sát thay vì tự tạo một lời khẳng định chi tiết.

## 13. Cách viết thông báo minh bạch dựa trên bằng chứng

Để thông báo không chỉ là văn bản mẫu, hãy liên kết từng câu quan trọng với nơi xác minh:

| Nội dung cần nói | Bằng chứng nội bộ có thể dùng |
| --- | --- |
| Chúng tôi thu những nhóm dữ liệu nào | Inventory, schema, payload, cấu hình SDK |
| Chúng tôi dùng dữ liệu vào mục đích nào | Purpose register, feature spec, job/processing map |
| Chúng tôi chia sẻ cho ai/nhóm bên nhận nào | Data flow, hợp đồng, export logs, vendor inventory |
| Quy trình suy luận, cá nhân hóa hoặc quyết định | Model card, input/output lineage, mục đích và tác động |
| Chúng tôi giữ dữ liệu trong bao lâu | Retention register, job hết hạn, backup policy |
| Người dùng có lựa chọn/quyền gì | Luồng consent/rights, điều kiện áp dụng và kết quả test |

**Ví dụ viết chưa tốt:** “Dữ liệu của bạn chỉ được dùng để cải thiện trải nghiệm” — quá rộng, không xác định được hoạt động thực.

**Ví dụ tốt hơn (cần xác minh với hệ thống):** “Khi bạn hoàn thành bài học, chúng tôi lưu trạng thái hoàn thành để hiển thị tiến độ. Chúng tôi dùng số liệu tổng hợp từ trạng thái này để đo tỷ lệ hoàn thành theo khóa học. Nếu bạn bật gợi ý cá nhân hóa và hoạt động dựa trên lựa chọn đó theo điều kiện áp dụng, hệ thống có thể dùng tiến độ và chủ đề quan tâm để đề xuất bài học tiếp theo.”

Không nên hứa “chúng tôi không bao giờ chia sẻ” nếu doanh nghiệp dùng nhà cung cấp cloud/email; ngược lại cũng không cần công bố chi tiết hạ tầng có nguy cơ gây mất an toàn nếu có cách minh bạch phù hợp quy định. Nội dung phải **đúng, dễ hiểu, đủ cụ thể và được cập nhật khi thực tế thay đổi**.

## 14. Theo dõi không được trở thành giám sát quá mức

Một nghịch lý phổ biến: để chứng minh xử lý dữ liệu đúng mục đích, tổ chức tạo một audit log ghi **toàn bộ thao tác, toàn bộ bản ghi và mọi chi tiết về người dùng**, khiến xuất hiện một kho dữ liệu cá nhân mới còn nhạy cảm hơn kho ban đầu.

### 14.1. Tối thiểu hóa metadata

Ưu tiên **dataset_id, purpose_id, action, service, thời gian, recipient, policy version và kết quả**, thay vì giá trị dữ liệu thô. Nếu bắt buộc có tương quan với cá nhân trong một quy trình quyền, lưu tham chiếu ở lớp được phân quyền, có mục đích và thời hạn riêng. Đừng mặc định log tập trung cần email, số định danh hoặc địa chỉ IP đầy đủ ở mọi sự kiện.

### 14.2. Tách audit của nhân viên với theo dõi hành vi khách hàng

Theo dõi quyền truy cập của nhân viên phục vụ an ninh và trách nhiệm vận hành; nhưng bản thân log về nhân viên cũng có thể là dữ liệu cá nhân, đặc biệt trong bối cảnh giám sát nơi làm việc. Cần xác định mục đích, phân quyền và cách dùng thông tin, không biến công cụ privacy thành công cụ đánh giá năng suất trái phạm vi.

### 14.3. Bảo vệ tính toàn vẹn và quyền đọc

Event giúp điều tra chỉ có giá trị khi được sinh bởi nguồn đáng tin, có khả năng chống sửa/xóa trái phép theo thiết kế phù hợp và người đọc được giới hạn. Dữ liệu audit nên phân lớp: hoạt động thông thường, bảo mật, dữ liệu liên quan cá nhân cụ thể hoặc thông tin về yêu cầu pháp lý có thể cần quyền khác nhau.

### 14.4. Xác định thời hạn lưu audit

Audit log cũng cần retention theo mục đích, nghĩa vụ và mức rủi ro; không tự giữ mãi vì gọi là “bằng chứng”. Khi xóa/ẩn danh log, cân nhắc nhu cầu điều tra, nghĩa vụ giữ và khả năng truy vết phù hợp, có quyết định và cơ chế kiểm chứng.

### 14.5. Không lấy không có bằng chứng thành bằng chứng không có xử lý

Thiếu event có thể do chưa instrument, mất log, hệ thống chạy ngoài chuẩn, đồng hồ sai, tính năng không phát hoặc người dùng truy cập bằng tệp xuất. Kết luận đúng là **“chưa có bằng chứng từ nguồn quan sát này”**, không phải “không có hoạt động xử lý”.

## 15. Mẫu truy vấn đối chiếu phạm vi

Một tổ chức có thể dùng bảng metadata được kiểm soát để phát hiện sai lệch. Ví dụ schema logic:

~~~text
approved_purpose_operations
  purpose_id | operation_id | dataset_id | recipient_id | policy_version

processing_observations
  event_id | occurred_at | purpose_id | operation_id | dataset_id
  recipient_id | status | policy_version | evidence_ref
~~~

### 15.1. Tìm hoạt động không có mục đích tương ứng

Truy vấn dưới đây là SQL **minh họa** cho mô hình một observation tương ứng một dataset và recipient. Hệ thống thực tế có thể có nhiều dataset/recipient cho mỗi event và phải chuẩn hóa hoặc xây logic khác.

~~~sql
SELECT
    o.event_id,
    o.operation_id,
    o.dataset_id,
    o.recipient_id,
    o.purpose_id,
    o.occurred_at
FROM processing_observations AS o
LEFT JOIN approved_purpose_operations AS p
  ON p.purpose_id = o.purpose_id
 AND p.operation_id = o.operation_id
 AND p.dataset_id = o.dataset_id
 AND p.recipient_id = o.recipient_id
 AND p.policy_version = o.policy_version
WHERE o.status = 'COMPLETED'
  AND p.purpose_id IS NULL;
~~~

**Diễn giải:** Kết quả là danh sách **cần review**, không tự động là danh sách vi phạm. Lý do có thể là thiếu bản ghi chính sách, sai phiên bản, một hoạt động bảo mật/quyền chủ thể có đường phê duyệt riêng, hoặc hành vi vượt phạm vi thật.

### 15.2. Kiểm tra đầu ra của luồng tổng hợp

Nếu mục đích là tạo báo cáo tổng, không chỉ kiểm tra quyền đọc bảng tiến độ. Còn phải xác minh **output schema**, có trường định danh hay không, số liệu có nhóm quá nhỏ không, bên nhận thực tế và khả năng tái nhận dạng. Điều này thường đòi metadata của job, kiểm tra schema/lineage và test dữ liệu mô phỏng thay vì một truy vấn đối chiếu duy nhất.

### 15.3. Theo dõi tính đầy đủ của quan sát

Đối chiếu số job thực chạy trong scheduler với số observation nhận được; số phiên bản API đã triển khai với điểm instrument được bật; số lần export theo gateway với event xuất. Đặt mục tiêu **coverage có phạm vi** và xử lý mất event, không tuyên bố bao phủ tuyệt đối khi vẫn có hệ thống thủ công hoặc bên ngoài.

## 16. Phát hiện purpose drift và xử lý sai lệch

**Purpose drift** (mục đích sử dụng bị trôi/mở rộng ngoài phạm vi ban đầu) xảy ra khi dữ liệu được dùng sang hoạt động mới mà tài liệu, điều kiện xử lý, minh bạch hoặc kiểm soát chưa được cập nhật tương xứng.

| Dấu hiệu | Nguy cơ | Hành động đầu tiên |
| --- | --- | --- |
| Job BI bắt đầu xuất các trường nhạy cảm mới | Báo cáo vượt dữ liệu cần thiết | So schema nguồn/đích, purpose, access và nhu cầu nghiệp vụ |
| Nhà cung cấp mới xuất hiện trong luồng egress | Chia sẻ bên nhận ngoài dự kiến | Xác minh tích hợp, field payload, hợp đồng và điều kiện |
| SDK mới gửi mã người dùng ổn định | Theo dõi/nhận diện ngoài mục đích đo lường | Xem request thực, cấu hình, lựa chọn và mục đích đã duyệt |
| Job mô hình dùng thêm nguồn CRM | Suy luận vượt mục đích ban đầu | Kiểm tra feature/data lineage và đánh giá tác động |
| Nhân viên đọc kho dữ liệu không thuộc ticket | Truy cập vượt nhu cầu hoặc quyền | Kiểm tra quyền, ticket, lịch sử thao tác và lý do hợp lệ |
| Log tăng nhiều trường cá nhân sau bản phát hành | Tạo kho dữ liệu thừa | So cấu hình logging, sample metadata và redaction |
| Bên nhận không xác nhận xóa dữ liệu | Tiếp tục xử lý ngoài vòng đời mong muốn | Theo dõi hợp đồng, trạng thái yêu cầu, escalation |
| Chính sách mô tả số liệu tổng nhưng job có output cấp người | Sai lệch giữa thông báo và thực tế | Review mục đích, output và điều kiện; sửa luồng hoặc thông báo sau đánh giá |

### Quy trình xử lý một cảnh báo

1. **Gắn owner và mức ưu tiên** dựa trên dữ liệu, phạm vi người, khả năng lộ và hệ quả.
2. **Giữ bằng chứng an toàn**: event ID, phiên bản cấu hình, bản mô tả luồng, dấu thời gian, không tạo bản sao dữ liệu nhạy cảm ngoài nhu cầu.
3. **Xác minh tính đúng của tín hiệu**: sai nhãn, thiếu mapping, dữ liệu giả, hoạt động hợp lệ nhưng chưa nhập chính sách, hoặc vi phạm phạm vi.
4. **Giảm tác động nếu cần**: dừng job phụ, thu hồi quyền, hạn chế export, sửa cấu hình SDK hoặc yêu cầu bên nhận tạm dừng theo quy trình.
5. **Đánh giá nghĩa vụ**: phối hợp Security, Privacy/Legal và chủ sở hữu để xác định có sự cố, cần thông báo/khắc phục hoặc PIA/DPIA lại không.
6. **Khép vòng**: sửa chính sách/code, kiểm thử, cập nhật inventory/map, đánh giá dữ liệu đã bị xử lý và ghi kết luận có căn cứ.

Không chuyển tự động mọi cảnh báo thành tuyên bố “đã có sự cố pháp lý”; cũng không xem việc cập nhật tài liệu sau khi phát hiện là đủ để hợp thức hóa hoạt động đã xảy ra.

## 17. Quyền chủ thể, retention và đánh giá tác động dựa trên bằng chứng

### 17.1. Khi chủ thể yêu cầu xem dữ liệu

Người yêu cầu có thể muốn biết tổ chức xử lý thông tin nào về họ và vào mục đích gì. Quy trình nên sử dụng inventory để tìm dataset, purpose register để giải thích mục đích, data map/lineage để biết các hệ thống/bên nhận và evidence để xác minh hoạt động liên quan trong phạm vi được phép.

**Không tự gửi toàn bộ audit log**: log có thể chứa thông tin nhân viên, khách khác, thông tin bảo mật hoặc dữ liệu vượt phạm vi quyền. Cần xác minh danh tính, thẩm quyền, điều kiện áp dụng và bảo vệ quyền của các chủ thể khác.

### 17.2. Khi rút lại đồng ý hoặc thay đổi lựa chọn

Đối với hoạt động xử lý dựa trên sự đồng ý, phải kiểm tra điều kiện và phạm vi của sự thay đổi theo luật áp dụng. Sự kiện lựa chọn và các job/recipient liên quan cần được cập nhật để tránh xử lý mới trái phạm vi. Theo dõi metadata giúp phát hiện batch vẫn chạy hoặc nhà cung cấp chưa xác nhận. Không suy ra rút lại có tác dụng xóa tự động mọi dữ liệu thuộc các mục đích khác.

### 17.3. Khi phải xóa hoặc giữ theo nghĩa vụ

Inventory/lineage hỗ trợ tìm kho chính, bản sao, dữ liệu dẫn xuất, cache, log, backup và bên nhận. Theo dõi job hết hạn giúp xác minh tác vụ đã chạy hay chưa. **Một event “delete_requested” khác với “delete_completed”**, và “delete_completed” tại nguồn cũng chưa chứng minh mọi bản sao đã được xử lý.

### 17.4. Khi đánh giá tác động quyền riêng tư

Sự khác biệt giữa xử lý dự kiến và quan sát thực tế là đầu vào quan trọng cho PIA/DPIA. Một tổ chức có thể đã đánh giá dữ liệu tổng hợp nhưng thực tế chạy profiling cấp người. Cần rà soát tính cần thiết, tương xứng, minh bạch, khả năng nhận diện, nhóm chủ thể, tác động của quyết định, quyền truy cập và biện pháp giảm thiểu; việc có cần đánh giá bắt buộc phụ thuộc chế độ pháp lý.

## 18. Phân vai và nhịp vận hành

| Vai trò | Đầu việc chính | Bằng chứng chịu trách nhiệm |
| --- | --- | --- |
| **Product/Business** | Xác định mục đích và hành vi nghiệp vụ được phép; thông báo thay đổi | Purpose statement, feature brief, decision log |
| **Legal/Privacy** | Xác minh căn cứ/điều kiện, minh bạch, quyền, ngoại lệ và tác động | Legal/privacy review, phạm vi có điều kiện, nội dung thông báo |
| **Data Governance** | Quản lý dataset ID, owner, catalog, lineage và quy tắc metadata | Inventory và độ tin cậy mapping |
| **Engineering/Data** | Instrument API, ETL, job, export, schema/lineage, cơ chế hạn chế trường | Processing events, pipeline test, cấu hình thực |
| **Security** | Xác thực, phân quyền, kiểm soát audit và phát hiện truy cập bất thường | IAM review, alert, điều tra và biện pháp |
| **Operations/SRE** | Độ tin cậy của sự kiện, thay đổi hạ tầng, backup, vendor integration | Dashboard, monitoring, runbook, xử lý mất event |
| **QA/Support** | Test mục đích, trả lời yêu cầu có căn cứ, kiểm tra trường hợp không có tài khoản | Test case, ticket và kết quả phản hồi |

### Nhịp phù hợp

**Trước phát hành:** review luồng dữ liệu, mục đích và điểm quan sát, kiểm tra hoạt động chưa phê duyệt, cập nhật thông báo nếu cần.

**Trong vận hành:** cảnh báo khi có bên nhận mới, hoạt động xuất, đổi schema, job không gắn mục đích hoặc mất audit coverage. Ưu tiên theo rủi ro, tránh đếm cảnh báo thuần túy.

**Theo đợt review:** chọn một số dataset/hoạt động rủi ro cao để so inventory với thực tế, truy vấn lineage và xác minh nhà cung cấp. Ghi rõ ngày rà soát và khoảng trống còn tồn tại.

### Chỉ số hữu ích

| Chỉ số | Ý nghĩa | Cần tránh |
| --- | --- | --- |
| Tỷ lệ dataset có owner/purpose map | Mức quản trị dữ liệu | Điền purpose đại cho đủ chỉ tiêu. |
| Tỷ lệ luồng quan trọng có observation | Độ bao phủ khả năng phát hiện | Kết luận bao phủ 100% vì mọi job khai báo có log. |
| Số recipient mới chưa review | Nguy cơ chia sẻ ngoài phạm vi | Chỉ đếm mà không đánh giá mức rủi ro. |
| Thời gian đóng cảnh báo sai lệch | Khả năng xử lý drift | Đóng alert bằng cách tắt cảnh báo. |
| Tỷ lệ job có lineage output | Khả năng truy vết dữ liệu dẫn xuất | Chỉ ghi tên job, không biết output thực. |
| Tỷ lệ thay đổi mục đích được review trước deploy | Tính tích hợp Privacy by Design | Phê duyệt hình thức không kèm kiểm thử. |

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Privacy policy đã nêu mục đích, vậy là theo dõi được.” | Không biết hệ thống có xử lý khác văn bản không. | Liên kết mô tả với event, job, dữ liệu và bên nhận thực. |
| Chỉ có data catalog, không kiểm tra luồng | Biết bảng tồn tại nhưng không biết mục đích đã sử dụng. | Bổ sung purpose map, lineage và operation observations. |
| Tin purpose_id do client tự gửi | Có thể gắn nhãn sai hoặc giả mạo. | Xác minh policy, quyền, action, dữ liệu và output ở nguồn tin cậy. |
| Ghi mọi payload vào audit | Tạo kho dữ liệu cá nhân mới và tăng rủi ro. | Dùng metadata, tham chiếu, phân quyền và retention. |
| Không có log thì kết luận không dùng | Che lấp điểm mù của SDK, file export và bên thứ ba. | Ghi giới hạn coverage và đối chiếu nguồn độc lập. |
| Chỉ theo dõi truy vấn đọc, bỏ qua dữ liệu dẫn xuất | Không biết dữ liệu được dùng tiếp cho mô hình/đối tác. | Theo lineage input–transform–output và mục đích đầu ra. |
| Chỉ ghi mục đích của hệ thống, không theo hoạt động | Một dataset được tái sử dụng cho nhiều mục đích. | Gắn scope ở operation/flow/recipient. |
| Một event ALLOW được xem là chứng cứ hoàn thành | Nhầm quyết định với tác vụ đã diễn ra. | Ghi decision và outcome riêng, đối chiếu. |
| Cảnh báo nào cũng coi là vi phạm luật | Tốn nguồn lực, kết luận sai. | Phân loại kỹ thuật, điều tra bối cảnh và Legal/Privacy review. |
| Dữ liệu đã gửi đối tác thì coi như theo dõi xong | Không biết đối tác dùng/giữ/xóa thế nào. | Theo dõi hợp đồng, xác nhận, quyền và bằng chứng có thể kiểm chứng. |
| Cung cấp nguyên log cho người yêu cầu dữ liệu | Có thể tiết lộ thông tin người khác hoặc bí mật bảo mật. | Xác minh quyền, tổng hợp/giới hạn và rà soát ngoại lệ. |
| Sửa tài liệu để khớp luồng sai mà không sửa luồng | Hoạt động vượt phạm vi có thể tiếp diễn. | Ngăn/điều chỉnh hành vi, review điều kiện rồi mới cập nhật minh bạch. |

## 20. Bài tập thực hành

### Bài tập A — Data warehouse có mục đích bị trôi

Một kho dữ liệu tập trung chứa tài khoản, tiến độ học, lịch sử truy cập và ticket hỗ trợ. Đội báo cáo dùng kho này để đo tỷ lệ hoàn thành khóa học. Gần đây, đội Marketing yêu cầu xuất danh sách học viên “ít tương tác” kèm email để chạy quảng cáo, dù mục đích ban đầu của báo cáo chỉ là số liệu tổng hợp.

**Yêu cầu:**

1. Viết purpose ID và dữ liệu/hoạt động được phép của báo cáo tổng hợp.
2. Xác định điểm có thể phát hiện truy vấn hoặc export email ngoài phạm vi.
3. Đề xuất mô hình processing event không lưu nội dung cá nhân thật.
4. Nêu ba dấu hiệu cần điều tra và biện pháp ngăn luồng xuất trái phạm vi.
5. Mô tả ai phải review mục đích marketing và những điều kiện còn mở.

**Gợi ý đáp án:** Purpose P-METRICS chỉ cho phép nhóm trường và output tổng hợp; kiểm tra BI query/export, schema output, recipient, quyền và lineage. Yêu cầu gửi quảng cáo là mục đích riêng cần review, không tự dựa vào quyền truy cập kho hoặc mục đích thống kê.

### Bài tập B — Tracking SDK ngoài dự kiến

Một web app tuyên bố chỉ ghi tổng số lượt bấm nút. Kiểm thử phát hiện SDK gửi email đã băm, ID thiết bị và URL chi tiết cho nhà cung cấp phân tích.

**Yêu cầu:** (1) Phân biệt điều tổ chức đã nói với hành vi quan sát; (2) nêu khả năng nhận diện gián tiếp; (3) thiết kế thay thế ít dữ liệu hơn; (4) nêu cách kiểm thử sau sửa và rà soát dữ liệu đã chuyển; (5) viết thông báo cập nhật chỉ sau khi có bằng chứng.

**Gợi ý đáp án:** Email băm có thể vẫn liên quan đến cá nhân nếu khả năng đối chiếu tồn tại; SDK không đương nhiên tạo dữ liệu ẩn danh. Cần kiểm tra cả request tự động, bên nhận và điều kiện xử lý, không chỉ các trường do lập trình viên tự gửi.

### Bài tập C — Truy vết việc dùng dữ liệu cho AI

Hệ thống hỗ trợ lưu nội dung chat khách hàng. Nhóm Data sử dụng một phần ticket để huấn luyện mô hình tóm tắt, sau đó thêm lịch sử mua hàng vào tập huấn luyện.

**Yêu cầu:** Vẽ lineage nguồn–tập huấn luyện–mô hình–đầu ra; chỉ ra mục đích và nhóm chủ thể; đề xuất metadata cần ghi khi job training chạy; nêu rủi ro tái sử dụng và điều kiện phải review trước khi thêm lịch sử mua.

**Gợi ý đáp án:** Training là một hoạt động có mục đích, dữ liệu đầu vào, model version và nhóm người bị ảnh hưởng; có thể tạo dữ liệu dẫn xuất. Việc thêm lịch sử mua thay đổi phạm vi xử lý, phải kiểm tra tính cần thiết, căn cứ/điều kiện, bên nhận, retention và đánh giá tác động phù hợp.

### Bài tập D — Người dùng hỏi “Ai đã dùng dữ liệu của tôi?”

Người dùng không có tài khoản đăng nhập cung cấp số điện thoại với tư cách người nhận hàng. Họ hỏi dữ liệu của mình đã được dùng cho việc gì và đã được chia sẻ cho ai.

**Yêu cầu:** Thiết kế quy trình xác minh thích hợp; sử dụng inventory, purpose register, data map và evidence để trả lời; nêu giới hạn của audit; phân biệt thông tin có thể công bố với dữ liệu thuộc người mua và nhân viên hỗ trợ.

**Gợi ý đáp án:** Không buộc người yêu cầu phải sở hữu tài khoản người mua; xác minh liên hệ với dữ liệu bằng phương thức tương xứng, rà soát quyền theo luật áp dụng, cung cấp mô tả có căn cứ về mục đích/bên nhận và bảo vệ thông tin riêng của người khác.

### Bài tập E — Audit log “quá tốt”

Đội Security xây hệ thống theo dõi mọi lần truy cập và ghi cả request body, token đăng nhập, số định danh, địa chỉ và dữ liệu sức khỏe trong log tập trung. Họ cho rằng “càng chi tiết càng minh bạch”.

**Yêu cầu:** Đề xuất schema metadata tối thiểu, phân quyền và retention; xác định khi nào cần điều tra sâu bằng dữ liệu gốc; nêu cách kiểm chứng log không thu dữ liệu nhạy cảm ngoài mục đích.

**Gợi ý đáp án:** Audit nên ghi operation, purpose, dataset, actor/service, recipient, policy/outcome và correlation ID đủ tin cậy; tránh payload/token; khi cần điều tra chi tiết, truy cập kho gốc qua quy trình được duyệt và có dấu vết riêng.

## 21. Checklist cho một tính năng mới

- [ ] Đã viết rõ mục đích và **những hoạt động thực sự được dự kiến**.
- [ ] Mục đích có owner, phạm vi dữ liệu, chủ thể, recipient và điều kiện xử lý được xác minh.
- [ ] Các dataset, API, SDK, ETL, job, model, file export và bên nhận đã được kiểm kê trong phạm vi.
- [ ] Có ID liên kết purpose – dataset – operation – recipient – evidence.
- [ ] Đã xác định điểm quan sát phù hợp, nguồn tin cậy và giới hạn coverage.
- [ ] Processing event chỉ ghi metadata cần thiết, không tạo bản sao dữ liệu cá nhân thừa.
- [ ] Decision event và processing outcome được phân biệt và có thể đối chiếu.
- [ ] Có chính sách/người review khi có purpose mới, dữ liệu mới, model mới hoặc bên nhận mới.
- [ ] Job tổng hợp được kiểm tra output schema và khả năng nhận diện gián tiếp.
- [ ] SDK được kiểm tra request thực, dữ liệu tự động gắn và lựa chọn/điều kiện tương ứng.
- [ ] Có thử nghiệm phát hiện field, truy vấn và export **ngoài phạm vi**.
- [ ] Có quy trình phản hồi cảnh báo, đánh giá tác động, hạn chế và khắc phục với owner rõ.
- [ ] Audit log có phân quyền, độ tin cậy, thời hạn và xử lý dữ liệu nhạy cảm phù hợp.
- [ ] Có quy trình đối chiếu nhà cung cấp, retention/xóa và dữ liệu dẫn xuất.
- [ ] Thông báo và tài liệu giải thích có thể nối tới **bằng chứng thực tế đã được kiểm tra**.
- [ ] Biết rõ những phần **chưa theo dõi được**, không tuyên bố không có xử lý khi thiếu log.

### Tiêu chí “đủ dùng để review”

Một người chưa tham gia dự án có thể chọn ngẫu nhiên một luồng và lần theo:

**Dataset → loại dữ liệu/nhóm chủ thể → purpose đã duyệt → operation → actor/service → recipient/output → decision/outcome evidence → điều kiện/retention → nội dung minh bạch và điểm còn chưa xác minh**.

Nếu không xác định được một mắt xích, phải ghi trạng thái thiếu bằng chứng, mức rủi ro và owner kiểm tra. Checklist không tự chứng nhận tuân thủ pháp lý.

## 22. Câu hỏi tự kiểm tra cuối bài

1. Data inventory và processing observation khác nhau ở câu hỏi nào?
2. Vì sao một purpose_id do job tự ghi chưa đủ chứng minh việc dùng dữ liệu đúng mục đích?
3. Một event ALLOW và một event COMPLETED chứng minh những điều khác nhau thế nào?
4. Những điểm nào cần quan sát nếu dữ liệu đi qua SDK, API, queue, data warehouse và nhà cung cấp?
5. Vì sao không thấy một event không đủ để khẳng định hoạt động không xảy ra?
6. Một mô hình dự đoán được xây từ dữ liệu học viên cần lineage và metadata gì?
7. Nếu mục đích đã duyệt chỉ tạo báo cáo tổng nhưng output chứa email từng người, cần làm gì?
8. Audit log có thể trở thành vấn đề riêng tư mới như thế nào?
9. Khi chủ thể hỏi dữ liệu của họ được dùng vào việc gì, vì sao không gửi nguyên log?
10. Theo dõi dữ liệu liên hệ với quyền xóa, retention và PIA/DPIA ra sao?
11. Một nhà cung cấp xác nhận đã nhận file có đồng nghĩa họ đã xóa đúng hạn không?
12. Khi nào cần cập nhật cả thông báo quyền riêng tư và cơ chế thực thi thay vì chỉ đổi văn bản?

**Gợi ý đối chiếu:** Inventory nói dữ liệu nào tồn tại; observation nói thao tác nào đã được thấy. Purpose ID chỉ có giá trị khi đối chiếu actor, action, dữ liệu, output, quyền và recipient. Decision là kết luận trước xử lý; outcome là kết quả thực hiện. Không có log có thể là điểm mù. Cần truy lineage cho dữ liệu dẫn xuất, xử lý drift bằng rà soát/khắc phục, dùng metadata audit tối thiểu và không tiết lộ dữ liệu bên thứ ba khi giải thích. Xóa và quyền cá nhân cần đánh giá cả bản sao và điều kiện lưu hợp lệ.

## 23. Kết luận

**Minh bạch không chỉ là tuyên bố sẽ dùng dữ liệu vào mục đích tốt; minh bạch cần khả năng giải thích bằng những hoạt động đã được kiểm tra.** Một tổ chức hiểu mình đang làm gì với dữ liệu khi có thể nối mục đích đã duyệt với bảng dữ liệu, job, truy vấn, mô hình, người truy cập, bên nhận và kết quả, đồng thời thẳng thắn chỉ ra điểm nào chưa có bằng chứng.

Trong tính năng tiếp theo, hãy chọn **một tập dữ liệu cá nhân và ba hoạt động đang sử dụng nó**. Tạo bảng purpose–operation–recipient, ghi metadata cho các hoạt động bằng dữ liệu thử, chạy một test sử dụng **sai mục đích**, kiểm tra cả policy decision và processing outcome, rồi thử giải thích kết quả bằng ngôn ngữ dễ hiểu cho người dùng. Đó là cách kết nối *data discovery*, *purpose limitation*, *Privacy by Design* và quyền của chủ thể thành một hệ thống có thể theo dõi, giải thích và cải tiến liên tục.
