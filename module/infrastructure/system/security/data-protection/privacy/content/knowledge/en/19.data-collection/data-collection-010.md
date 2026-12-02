# Kiểm thử dữ liệu được thu thập thực tế

## 1. Vì sao phải kiểm tra dữ liệu thực sự được thu, thay vì chỉ đọc tài liệu?

Một nền tảng học trực tuyến có thể công bố rằng biểu mẫu đăng ký chỉ cần email và tên hiển thị. Trong code, nhóm sản phẩm cũng chỉ khai báo hai trường này. Tuy nhiên, một thư viện phân tích được tích hợp sẵn có thể âm thầm gửi **địa chỉ IP, user agent, URL đầy đủ, mã thiết bị, nội dung truy vấn, dấu thời gian và sự kiện hành vi** đến bên thứ ba ngay khi người dùng mở trang. Backend có thể ghi toàn bộ request body vào log; một hàng đợi offline có thể tiếp tục phát sự kiện sau khi người học tắt lựa chọn phân tích.

Sự khác biệt giữa **“chúng tôi dự định thu gì”** và **“hệ thống thực tế thu gì”** là lý do phải kiểm thử thu thập dữ liệu trên những đường đi và trạng thái thật của ứng dụng.

**Kiểm thử dữ liệu được thu thập thực tế (actual data collection testing)** là hoạt động quan sát, đo, đối chiếu và xác nhận **những dữ liệu cá nhân thực sự được tạo, truy cập, thu nhận, truyền, lưu đệm hoặc chuyển cho bên nhận** khi sản phẩm chạy, so với mục đích, điều kiện pháp lý, thiết kế và data contract đã được phê duyệt.

Bài này thuộc chương **Thu thập dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Nó nối các nguyên tắc của học phần vào hoạt động kỹ thuật có thể kiểm chứng: **xác định mục đích trước khi thu, giảm dữ liệu tại nguồn, minh bạch về luồng thực, Privacy by Design, giới hạn chia sẻ, retention/xóa, quyền của chủ thể và đánh giá tác động quyền riêng tư**.

### Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Giải thích vì sao kiểm tra schema hoặc privacy notice **không đủ** để biết dữ liệu đang được thu thực tế.
2. Phân biệt **dữ liệu nhập chủ động, dữ liệu quan sát tự động, metadata, dữ liệu dẫn xuất và dữ liệu gửi tới nhà cung cấp**.
3. Thiết kế phạm vi kiểm thử bao phủ **web, mobile, backend, SDK, API, cookies, log, trace, queue, batch job và server-to-server**.
4. Tạo **expected collection contract** theo mục đích, trường dữ liệu, thời điểm, tần suất, độ chính xác, nguồn và bên nhận.
5. Dùng dữ liệu **tổng hợp/giả lập** để quan sát request/response, storage và kết quả thu mà không làm lộ dữ liệu thật.
6. Kiểm tra các trạng thái lựa chọn, bao gồm **chưa có lựa chọn, từ chối, chấp nhận, rút lại, offline, đăng xuất và phiên mới**.
7. Viết test cases có tiêu chí **PASS/FAIL**, bằng chứng, độ bao phủ và giới hạn kết luận.
8. Tổ chức **CI/CD, kiểm tra runtime và quy trình xử lý sai lệch** khi dữ liệu được thu ngoài thiết kế.
9. Phối hợp product, privacy, security, engineering, QA và vendor owner để giữ kiểm thử có hiệu lực khi hệ thống thay đổi.

> **Phạm vi pháp lý:** GDPR, đặc biệt các nguyên tắc Điều 5, quy định minh bạch, căn cứ xử lý, đồng ý khi áp dụng và data protection by design/default theo Điều 25, được dùng làm ví dụ để hiểu cách kiểm thử. Pháp luật Việt Nam và từng quốc gia có quy tắc, khái niệm, điều kiện, quyền và thời hạn riêng. Một phép thử thu thập đạt yêu cầu kỹ thuật **không tự chứng minh xử lý đã hợp pháp**; cần kết luận theo hoạt động và luật đang áp dụng.

## 2. Phân biệt “được phép thu”, “có ý định thu” và “đã thu”

Một đợt kiểm thử có ích cần giữ ba tập thông tin riêng biệt:

| Tập thông tin | Nguồn hình thành | Ý nghĩa |
| --- | --- | --- |
| **Allowed / Approved** | Quyết định mục đích, căn cứ/điều kiện, data contract, chính sách và đánh giá rủi ro | Phạm vi được phép theo kết luận đang có |
| **Expected / Designed** | Thiết kế UX, schema, sự kiện, SDK settings, data flow | Hành vi mà đội sản phẩm cho rằng hệ thống sẽ thực hiện |
| **Observed / Actual** | Request thực, payload, cookies, storage, log, queue, dữ liệu tại vendor, kiểm thử runtime | Những gì đã thực sự xảy ra trong phạm vi quan sát |

Có thể xảy ra bốn kết quả:

1. **Approved = Expected = Observed:** có bằng chứng phù hợp trong phạm vi đã kiểm tra.
2. **Observed chứa trường không có trong Expected:** có thể do auto-collect, log, SDK hoặc lỗi tích hợp.
3. **Expected đã vượt Approved:** thiết kế gốc thu quá mức dù triển khai đúng code.
4. **Observed không chứa dữ liệu Expected:** có thể là cải tiến giảm thu, nhưng cũng có thể là lỗi chức năng hoặc observer chưa nhìn được luồng đó.

**Đừng coi “khớp tài liệu” là luôn an toàn.** Nếu tài liệu cho phép một trường không cần thiết, kiểm thử khớp tài liệu chỉ chứng minh hệ thống đã thu đúng **cái đã thiết kế sai**.

### 2.1. Câu hỏi trung tâm

Với mỗi hoạt động thu dữ liệu, hãy hỏi:

- **Vì sao** dữ liệu này được cần tới?
- **Ai** là chủ thể dữ liệu, có người thứ ba liên quan không?
- **Trường gì** được tạo hoặc tiếp nhận?
- **Độ chi tiết** tới đâu, bao gồm vị trí và thời gian?
- **Khi nào** phát sinh, có tự động chạy không?
- **Bao nhiêu lần** trong một nhiệm vụ hoặc phiên?
- **Dữ liệu được liên kết** với ID cá nhân/thiết bị/tenant nào?
- **Ai nhận**, có phải bên thứ ba hoặc subprocessor không?
- **Dữ liệu đi đâu tiếp**, được log, xếp hàng, lưu hay tạo suy diễn?
- **Khi người dùng không chọn/rút lựa chọn**, luồng có dừng đúng điều kiện không?
- **Khi mục đích hết**, dữ liệu và bản sao được xử lý ra sao?

## 3. Phạm vi “thu thập” rộng hơn trường form

Một chương trình chỉ kiểm tra dữ liệu người dùng gõ vào biểu mẫu sẽ bỏ qua nhiều nguồn.

| Nguồn | Ví dụ dữ liệu | Điểm dễ bỏ sót |
| --- | --- | --- |
| Form/web UI | Email, tên, câu trả lời, file upload | Trường ẩn, autosave, draft, ghi dữ liệu trước khi gửi |
| Browser telemetry | URL, referrer, user agent, IP ở bên nhận, click | Tự gửi khi page load |
| Cookie/local storage | Session ID, visitor ID, preferences | Được tạo trước khi người dùng hoàn tất lựa chọn |
| Mobile SDK | Advertising/app ID, device info, crash events | Chạy khi app khởi tạo hoặc ở background |
| API/backend | Headers, body, path, query, IP, authentication context | Middleware và reverse proxy log tự động |
| Event collector/queue | Topic, payload, retry metadata | Bản ghi tồn tại ngay cả khi downstream drop |
| Observability | Traces, errors, metrics, replay | Captured body, form text, URL có token |
| Third-party widget | Chat, video, bản đồ, CDN, captcha | Yêu cầu mạng trực tiếp từ thiết bị tới nhà cung cấp |
| Data warehouse | Raw events, joins, derived identifiers | Bản sao và dữ liệu suy diễn |
| AI/ML | Prompts, embeddings, feature logs, output | Huấn luyện, đánh giá, profiling ngoài mục đích |
| Support/CRM | Ticket, email, log trao đổi | Nhân viên tự nhập dữ liệu của người khác |
| Export/backup | Bản lưu, snapshot, debug dump | Dữ liệu chỉ tồn tại trong nơi tạm/không hiển thị |

**Điểm quan trọng:** Một request được gửi nhưng bị chặn trước khi vào database chính vẫn có thể đã **được tiếp nhận hoặc truyền** tại một thành phần khác. Cần mô tả chính xác vị trí dữ liệu đã đi qua và kết luận tương ứng.

## 4. Định nghĩa quan sát: thu tại nguồn, truyền, nhận và lưu là các sự kiện khác nhau

~~~mermaid
flowchart LR
    A[Người dùng/thiết bị] --> B[App tạo event]
    B --> C[Buffer/SDK]
    C --> D[Network request]
    D --> E[Gateway/Collector]
    E --> F[Queue hoặc DB]
    F --> G[Warehouse/AI]
    E --> H[Vendor/processor]
    F --> I[Log/backup/export]
~~~

Một bài kiểm thử cần nêu **vị trí quan sát**. Ví dụ:

- Kiểm tra UI: form không có trường ngày sinh.
- Kiểm tra client: trình duyệt không tạo event có ngày sinh.
- Kiểm tra network: không thấy trường ngày sinh trên những request quan sát được.
- Kiểm tra backend: collector không tiếp nhận/lưu ngày sinh.
- Kiểm tra vendor: API hoặc giao diện đối tác không nhận ngày sinh trong phạm vi có thể kiểm chứng.

Không được suy ra toàn bộ chuỗi chỉ từ một điểm. **Không thấy field trong Network tab không chứng minh server không gửi field đó sang vendor** qua tích hợp server-to-server.

### 4.1. Ba câu phát biểu mức chứng minh

**Yếu:** “Không thấy dữ liệu cá nhân được thu.”

**Tốt hơn:** “Trong các luồng web đã thử với tài khoản giả lập, không quan sát thấy trường email trong payload gửi tới những đích được liệt kê.”

**Mạnh hơn khi có đủ bằng chứng:** “Bộ test client, backend collector, job queue và đích nhà cung cấp được kiểm chứng đều không phát hiện email trong event X cho trạng thái Y, theo bản build Z và data contract phiên bản N.”

Phát biểu thứ ba vẫn **giới hạn theo những đường và trạng thái đã test**; không nên tuyên bố chắc chắn không có bất kỳ bản sao nào ở hệ thống chưa quan sát.

## 5. Nguyên tắc thiết kế một cuộc kiểm thử quyền riêng tư

Một chiến dịch kiểm thử thu thập thực tế nên có những nguyên tắc:

1. **Purpose-first:** xác định mục đích và dữ liệu cần trước khi đo.
2. **Evidence-driven:** dựa vào hành vi thực, không chỉ vào tài liệu vendor.
3. **Source-first:** ưu tiên kiểm soát tại nơi dữ liệu phát sinh.
4. **Multi-layer:** quan sát cả client, network, server và downstream.
5. **Negative testing:** thử trạng thái từ chối, rút, lỗi và thiếu quyền.
6. **Representative:** kiểm tra các nền tảng, trạng thái và hành vi có ý nghĩa.
7. **Safe fixtures:** dùng tài khoản/dữ liệu giả lập; không thu thập thêm dữ liệu thật chỉ để kiểm thử.
8. **Reproducible:** ghi bản build, environment, test scenario, thời điểm và kết quả.
9. **Risk-based:** tăng chiều sâu với dữ liệu nhạy cảm, trẻ em và bên nhận mới.
10. **Continuous:** kiểm thử lại khi SDK, feature, purpose hoặc vendor đổi.

### 5.1. Không dùng kiểm thử như giấy phép thu dữ liệu thừa

Việc hệ thống cần gửi payload tới collector để nhóm QA nhìn thấy không có nghĩa được đưa thông tin người học thật vào môi trường test. Hãy tạo **dữ liệu giả lập** phản ánh hình thức/đặc tính nguy cơ, bảo vệ log và tệp bằng chứng.

## 6. Lập Data Collection Test Plan trước khi mở ứng dụng

Tài liệu kiểm thử tối thiểu nên nêu:

| Mục | Nội dung |
| --- | --- |
| Feature và Purpose ID | Tính năng/mục đích được kiểm |
| Legal/condition reference | Căn cứ và điều kiện đã được nhóm có thẩm quyền đánh giá |
| Data contract version | Những field được phép |
| Subject persona | Người học mới, trẻ em nếu hợp lệ theo môi trường giả lập, admin, phụ huynh |
| Platform | Web, iOS, Android, app version, browser |
| Entry points | Đăng ký, mở bài, tải tài liệu, xem video, hỗ trợ |
| State matrix | Chưa chọn, từ chối, chấp thuận, rút lại, offline, phiên cũ |
| Trigger | Page load, click, crash, background, retry |
| Expected events | Tên sự kiện, trường, tần suất, điểm đến |
| Forbidden data | Field hoặc lớp thông tin không được xuất hiện |
| Observation points | Browser, proxy, gateway, queue, warehouse, vendor |
| Evidence | Payload được giảm nhạy cảm, test logs, kết quả đối chiếu |
| PASS/FAIL | Điều kiện cụ thể và quy trình phân loại sai lệch |
| Owner/reviewer | Ai thực hiện và ai quyết định xử lý |
| Retest trigger | Release, SDK update, vendor change, notice/consent change |

### 6.1. Xây ma trận trước khi chạy

~~~text
Test Plan ID: COLLECT-LEARNING-001
Feature: lưu tiến độ bài
Purpose: resume_learning
Persona: người học đã xác thực
Trigger: tiến độ đạt checkpoint hợp lệ
Expected fields: lesson_id, checkpoint, updated_at cần thiết
Expected recipient: progress service được duyệt
Forbidden fields: email, health_note, exact_gps, raw_text, auth_token
Expected frequency: theo checkpoint đã thiết kế
Observed at: mobile/browser -> gateway -> progress DB -> logs
States: online, offline, session switch, logout, retry
PASS: đúng mục đích/trường/phạm vi và không lộ vào log/vendor
~~~

Đây là ví dụ mang tính đào tạo. **updated_at**, checkpoint frequency và những điều kiện khác cần được đánh giá theo chức năng thật chứ không tự xem là phù hợp với mọi sản phẩm.

## 7. Data Collection Contract: đặc tả điều được phép quan sát

Một **collection contract** nên cụ thể hơn tên bảng hoặc tên event. Nó phải cho biết dữ liệu được **thu khi nào, qua đâu, với độ chính xác nào, từ ai, đến đâu và trong điều kiện gì**.

~~~yaml
# Ví dụ học tập, không phải cấu hình sản xuất sẵn dùng.
collection_contract_id: lesson_progress_v1
owner: learning_product
purpose_id: resume_last_checkpoint
data_subject_scope:
  - authenticated_learner
collection_sources:
  - first_party_web
  - first_party_mobile
trigger:
  - meaningful_progress_checkpoint
  - on_pause_if_necessary
allowed_fields:
  lesson_id:
    type: string
    reason: identify_lesson
  checkpoint:
    type: number
    reason: resume_from_position
  updated_at:
    type: timestamp
    reason: synchronize_if_needed
identity:
  account_reference: resolved_in_authenticated_backend
forbidden_fields:
  - email
  - exact_location
  - health_data
  - raw_page_text
  - device_fingerprint
  - access_token
precision_and_frequency:
  timestamp_precision: approved_by_owner
  checkpoint_interval: validated_against_resume_quality
recipients:
  - first_party_progress_service
processing_conditions:
  - authenticated_and_authorized
  - purpose_condition_satisfied
local_buffer:
  ttl: approved_by_owner
storage:
  retention: mapped_to_progress_policy
  deletion_and_rights: supported_by_inventory
evidence_required:
  - network_payload_test
  - backend_schema_test
  - log_redaction_test
  - offline_retry_test
review_triggers:
  - new_field
  - changed_frequency
  - new_sdk_or_vendor
  - new_persona
  - purpose_change
~~~

Các giá trị **approved_by_owner** và **validated_against_resume_quality** là công việc chưa hoàn tất, không được bỏ nguyên trong production rồi tuyên bố tuân thủ.

### 7.1. Cần phân biệt input contract với output và destination contract

Một endpoint có thể chỉ nhận hai field nhưng middleware tự thêm **IP, user agent, session reference** vào sự kiện gửi tới warehouse. Vì vậy cần kiểm tra cả:

- Input: request từ thiết bị.
- Enrichment: trường server/SDK thêm.
- Output: bản ghi hoặc message sau xử lý.
- Destination: những bên nhận thực sự.
- Retention: bản sao sau khi được thu.

## 8. Phân loại dữ liệu quan sát được

Trong test report, không chỉ lưu danh sách key. Cần phân loại:

| Nhóm | Ví dụ | Điều cần cân nhắc |
| --- | --- | --- |
| Định danh trực tiếp | Email, tên, số điện thoại | Có cần cho mục đích này không? |
| Định danh gián tiếp | User ID, cookie ID, device ID | Có thể liên kết người dùng qua phiên hoặc nhiều dịch vụ |
| Dữ liệu hành vi | Bài đã mở, thời gian xem, click | Có cần chi tiết/tần suất như vậy? |
| Dữ liệu thiết bị/mạng | IP, user agent, OS, thông tin kết nối | Có được bên nhận lưu/đối chiếu? |
| Vị trí | GPS, khu vực, vị trí suy ra từ IP | Độ chính xác và thời lượng thu |
| Dữ liệu nhạy cảm | Hồ sơ sức khỏe, hỗ trợ tiếp cận, nội dung riêng tư | Điều kiện đặc biệt, hậu quả khi lộ |
| Nội dung tự do | Chat, bài nộp, note, query | Có thể chứa dữ liệu không dự đoán được |
| Dữ liệu dẫn xuất | Điểm rủi ro, segment, embedding | Có tạo hồ sơ về cá nhân không? |
| Bí mật bảo mật | Token, password, OTP, API key | Không ghi/tiết lộ trong test evidence |
| Metadata kỹ thuật | Timestamp, route, referrer, lỗi | Vẫn có thể là dữ liệu cá nhân khi liên kết |

### 8.1. Hash không đương nhiên làm dữ liệu vô danh

Hash email hoặc thay user ID bằng mã có thể vẫn cho phép liên kết, đối chiếu hoặc tái nhận dạng. Khi quan sát, cần ghi **cách hình thành, khả năng liên kết và mục đích**, không bỏ qua chỉ vì field tên “hashed_id”.

### 8.2. Không suy ra nhạy cảm từ tên field duy nhất

Một key **health_status** có thể chứa dữ liệu giả lập vô hại trong QA, nhưng ngoài thực tế phải đánh giá dữ liệu thật của hoạt động. Ngược lại, key **notes** hoặc **event_property** có thể chứa bệnh án hoặc thông tin trẻ em dù tên trung tính. Kiểm tra **nội dung mẫu an toàn, schema và nguồn phát sinh**.

## 9. Chuẩn bị môi trường kiểm thử để không gây rò rỉ mới

Kiểm thử quyền riêng tư bản thân nó cũng là **hoạt động xử lý dữ liệu**. Việc tạo HAR hoặc capture payload có thể lưu cookie, token và thông tin cá nhân nếu không chuẩn bị.

### 9.1. Nguyên tắc thực hành an toàn

- Tạo **tài khoản thử** trên hệ thống được phép, với thông tin giả như learner-a@example.invalid.
- Chỉ kiểm tra ứng dụng, tenant và endpoint thuộc phạm vi được ủy quyền.
- Đánh dấu rõ tài khoản và tổ chức giả lập.
- Không dùng mật khẩu, token hay giấy tờ của người thật trong screenshot/HAR.
- Tách môi trường thử với môi trường sản xuất khi khả thi.
- Kiểm tra đích gửi **thật** của SDK thử nghiệm để tránh đưa dữ liệu giả có cấu trúc nhạy cảm vào tài khoản vendor sản xuất không mong muốn.
- Giới hạn quyền truy cập capture, thời hạn lưu và chia sẻ báo cáo.
- Dùng mô phỏng/adapter giả khi cần tránh truyền request ra nhà cung cấp thật.
- Có kế hoạch xóa tài khoản thử, bản export và evidence không còn cần.
- Không chạy thử gây mất dữ liệu hoặc gián đoạn cho người dùng thật.

### 9.2. Về kiểm thử trên production

Trong một số hệ thống, chỉ production mới bộc lộ cấu hình CDN, vùng xử lý, SDK hay vendor thực. Nếu cần xác minh production, ưu tiên **kiểm tra cấu hình, metadata, thử nghiệm được phê duyệt với tài khoản thử và dữ liệu ít rủi ro**, không tự thu thập payload của người dùng thật hoặc tấn công các endpoint ngoài phạm vi.

### 9.3. Không đẩy HAR thô lên công cụ không được phép

Tệp HAR có thể chứa **cookie, bearer token, URL cá nhân, request body, response body và header**. Phải giảm nhạy cảm trước khi chia sẻ, kiểm tra kỹ file thành phẩm và giữ bản gốc bảo mật nếu cần bằng chứng theo chính sách.

## 10. Web: quan sát request bằng Browser Developer Tools

Một quy trình thủ công hữu ích với ứng dụng web:

1. Mở phiên trình duyệt thử sạch, dùng đúng môi trường/tài khoản thử.
2. Mở Developer Tools, tab **Network**, chọn chế độ ghi log request.
3. Bật **Preserve log** nếu cần kiểm tra redirect và tải trang đầu.
4. Kiểm tra các bộ lọc Fetch/XHR, Doc, Script, Img, Beacon/WebSocket và request khác nếu công cụ hỗ trợ.
5. Tải lại trang từ đầu, ghi **request khởi tạo trước khi tương tác**.
6. Thực hiện từng hành động có ý nghĩa: mở bài, bắt đầu video, kết thúc, mở form, gửi form.
7. Với mỗi request, xem **URL/hostname đích, method, query, headers, payload, cookies, timing, initiator**.
8. Tách first-party, CDN và third-party theo **vai trò thực** chứ không chỉ domain.
9. Thay trạng thái consent/choice, đăng nhập/đăng xuất, kiểm tra request có đổi đúng không.
10. Xuất bằng chứng đã giảm nhạy cảm, ghi bản build và các điều kiện tái lập.

**Ghi nhớ:** DevTools chỉ thấy luồng từ trình duyệt và một phần storage phía client. Nó **không thấy trực tiếp server-to-server calls, log ở reverse proxy hoặc bản sao trong data warehouse**.

### 10.1. Network không chỉ là Fetch/XHR

Một SDK có thể gửi qua:

- Image/pixel request.
- Navigation URL có query.
- WebSocket.
- Beacon hoặc request khi trang đóng.
- Third-party iframe.
- Service worker.
- Tệp script hoặc tài nguyên gắn thông số nhận dạng.
- Form submit hoặc redirect.

Nếu chỉ lọc XHR, tester có thể bỏ sót hoạt động gửi bằng beacon hoặc pixel.

### 10.2. Kiểm tra trang trước khi nhấn nút

Một bài kiểm thử quan trọng là **người dùng vừa mở trang, chưa tương tác**. Cookies và telemetry có thể được khởi tạo ở thời điểm này. Không bắt đầu capture sau khi đăng nhập hoặc sau khi đã bấm “Tôi đồng ý”, vì đã bỏ lỡ quá trình cần xác minh.

### 10.3. Referrer và URL query

Ngay cả khi request body không chứa email, URL hoặc **Referer header** đôi khi có thông tin cá nhân/đường dẫn nhạy cảm. Cần xem cấu hình link, referrer policy, chuyển hướng và request ra third party. Không ghi URL kèm token vào báo cáo không được bảo vệ.

## 11. Web: kiểm tra cookies và các kho trên thiết bị

Ngoài Network, kiểm tra **Application/Storage**:

- Cookies: tên, domain, thuộc tính, thời hạn và mục đích.
- Local Storage và Session Storage.
- IndexedDB hoặc client-side database.
- Cache Storage.
- Service worker registration và queue liên quan.
- Những giá trị được tạo trước/sau lựa chọn.
- Các dấu định danh có thể được tái tạo khi xóa cookie hoặc đăng xuất.

### 11.1. Test cookie ở trạng thái chưa lựa chọn

Chạy với phiên mới:

1. Xóa trạng thái thử trước đó trong đúng môi trường được phép.
2. Mở trang, không chấp thuận tracking tùy chọn.
3. Ghi những cookie/storage được tạo.
4. Phân loại **thiết yếu**, tùy chọn, bảo mật, phân tích, tiếp thị theo mục đích đã được đánh giá.
5. Kiểm tra các cookie thuộc mục đích tùy chọn có bị tạo sai điều kiện không.

**Không suy luận rằng mọi cookie đều cần đồng ý** hay mọi cookie là không được phép nếu trước consent. Điều kiện phụ thuộc luật, mục đích và vai trò; kiểm thử xác nhận hệ thống tuân theo **kết luận đã được đánh giá**.

### 11.2. Xóa cookie chưa đủ để chứng minh dừng thu

Có thể hệ thống vẫn gửi **device ID, server ID hoặc event từ queue**. Cần kiểm tra luồng truyền và xử lý sau thao tác từ chối/rút, không chỉ trạng thái một cookie.

## 12. Mobile: kiểm tra SDK và hệ thống thu chạy nền

Trên iOS/Android, dữ liệu có thể phát sinh từ app code, SDK analytics, SDK crash, push notifications, các dịch vụ quảng cáo, OS APIs và background jobs.

### 12.1. Ma trận mobile nên bao gồm

| Trạng thái | Hành động | Điều cần quan sát |
| --- | --- | --- |
| First install | Mở app lần đầu | SDK nào khởi tạo, ID nào được tạo |
| Not authenticated | Xem màn hình công khai | Có gửi visitor/device identifier không |
| Before optional choice | Chưa đưa ra lựa chọn | Event nào được phát sinh hoặc gửi |
| Denied | Từ chối tracking tùy chọn | Có dừng đúng mục đích không |
| Granted | Cho phép theo điều kiện | Chỉ event/field đã duyệt |
| Withdrawn | Tắt lựa chọn | Dừng hoạt động tương lai phù hợp |
| Background | Chuyển app sang nền | Tiếp tục sensor/tracking hay queue nào |
| Force close/relaunch | Đóng rồi mở lại | Trạng thái lựa chọn và queue |
| Offline → online | Mất mạng và kết nối lại | Replay có hợp lệ, đúng ID và scope không |
| Logout/account switch | Chuyển tài khoản | Không gửi event A dưới danh tính B |
| Update version | Nâng bản SDK/app | Có auto-collect trường mới không |
| Crash | Mô phỏng lỗi bằng dữ liệu thử | Crash report có chứa form/secret không |

### 12.2. Công cụ và quyền kiểm thử

Có thể quan sát traffic bằng công cụ network được phê duyệt, test builds có logging tối thiểu, API giả và dashboard nhà cung cấp. **Chỉ cấu hình quan sát traffic trên thiết bị/môi trường kiểm thử thuộc quyền quản lý**, không can thiệp thiết bị người khác hoặc cố vượt cơ chế bảo vệ ứng dụng bên ngoài.

### 12.3. Certificate pinning và traffic mã hóa

Một số app không cho xem payload thông qua proxy thông thường. Không vì thế kết luận “không có dữ liệu”. Trong môi trường được phép, nhóm có thể dùng **test build có instrumentation, mock destination, SDK debug mode hoặc kiểm tra server/vendor ingress**. Tránh tự ý vô hiệu hóa cơ chế bảo mật ở production.

### 12.4. SDK documentation là đầu vào, không phải kết quả

Nhà cung cấp có thể mô tả rằng SDK “không thu PII tùy chỉnh”, nhưng một trường email có thể bị developer vô tình thêm thành **custom property**. Ngược lại, SDK có thể tự bổ sung IP hoặc metadata ngoài những tham số mà app gửi. Phải kiểm tra cả **cấu hình và payload thực**.

## 13. Backend ingress: dữ liệu được nhận ở gateway và middleware

Đừng dừng quan sát tại trình duyệt. Backend có thể tự ghi/biến đổi dữ liệu.

Các nơi cần xem:

- API gateway và reverse proxy.
- Authentication middleware.
- Request/response interceptors.
- Form/file upload handlers.
- Event collector.
- WAF/security logging trong giới hạn chính sách.
- Application logs và error handlers.
- Dead-letter queue và retry storage.
- Data transformation/enrichment jobs.
- Exports và debug endpoints.

### 13.1. Ví dụ request tưởng tối thiểu

~~~json
{
  "lesson_id": "lesson-8",
  "checkpoint": 0.8
}
~~~

Request body chỉ có hai trường, nhưng server vẫn có thể xử lý:

- IP, user agent và request timestamp.
- ID người dùng từ session.
- Tên tenant và role từ authentication context.
- Correlation ID.
- Headers của client hoặc proxy.

Những metadata này **có thể cần cho xác thực, bảo mật hoặc vận hành**, nhưng cần được phân loại, có mục đích và thời hạn; không mặc định vô hại.

### 13.2. Một phép thử server-side tối thiểu

Tạo hai request giống nhau, một request có field thêm **health_note** giả lập và một request đúng schema. Xác nhận:

1. Backend từ chối/loại field không được duyệt theo thiết kế.
2. Không log giá trị field bị cấm.
3. Không forward field tới queue, warehouse hoặc vendor.
4. Có sự kiện chẩn đoán **không chứa nội dung nhạy cảm** để tìm lỗi cấu hình.
5. Request hợp lệ vẫn hoàn thành chức năng.

### 13.3. Từ chối sớm hơn thường tốt hơn

Nếu gateway chấp nhận mọi payload và backend drop sau khi đã log thô, trường bị cấm **đã đi qua môi trường tiếp nhận**. Ưu tiên giới hạn ngay ở client và lớp ingress thích hợp, với nhiều lớp phòng ngừa bổ sung.

## 14. Third-party direct-to-vendor và server-to-server

Có hai luồng khác nhau:

~~~mermaid
flowchart TD
    A[Web/mobile] --> B[First-party API]
    B --> C[Vendor API - server-to-server]
    A --> D[Vendor SDK/API - direct-to-vendor]
    B --> E[First-party DB/logs]
    C --> F[Vendor storage/subprocessor]
    D --> F
~~~

Một kiểm thử phía browser thấy request đến **api.mycompany.example** nhưng không thấy request từ server tới vendor. Ngược lại, server logs có thể không thấy luồng SDK gửi thẳng sang đối tác.

### 14.1. Cần bằng chứng cho cả hai

- **Client-side:** network/SDK và đích đến.
- **Server-side:** egress logs với metadata vừa đủ, connector configuration, test từ backend.
- **Vendor:** workspace test, bản ghi nhận, cấu hình auto-enrichment, retention và hỗ trợ xóa.
- **Contract:** trường, mục đích và bên nhận được phê duyệt.

### 14.2. Kiểm tra thông tin tự bổ sung

Ngay cả khi gửi một request tối thiểu, bên nhận có thể quan sát IP, thời gian, client metadata và tự gắn visitor ID. Nhóm privacy cần xem **những loại dữ liệu bên nhận thực tế có thể xử lý**, không chỉ custom JSON của ứng dụng.

### 14.3. Không suy rằng first-party domain đồng nghĩa first-party processing

Một subdomain do công ty sở hữu có thể proxy tới vendor; một dịch vụ vận hành dưới domain của tổ chức có thể do processor xử lý. Phân loại vai trò dựa trên **mục đích, kiểm soát và quan hệ thực**, không chỉ tên miền.

## 15. Kiểm thử dữ liệu trong logs, metrics và traces

Log và observability thường tạo bản sao dữ liệu không có trong schema nghiệp vụ.

### 15.1. Mẫu cần phát hiện

| Nơi | Tình huống | Test phù hợp |
| --- | --- | --- |
| Access log | Ghi URL chứa token/email | Dùng URL giả có marker; kiểm tra log đã giảm nhạy cảm |
| App log | Ghi toàn bộ request body | Gửi field giả bị cấm và tìm theo marker có kiểm soát |
| Error tracker | Ghi stack kèm input tự do | Tạo lỗi thử với nội dung giả |
| APM trace | Gắn user ID/email vào span attributes | Quan sát trace từ tài khoản thử |
| Metrics | Đưa email vào label | Kiểm tra label cardinality và contract |
| Session replay | Ghi văn bản trong form nhạy cảm | Kiểm tra masking/thu trước consent theo điều kiện |
| Debug dump | Lưu bản sao payload | Kiểm tra điều kiện tạo, quyền và TTL |
| Security log | Ghi quá nhiều metadata | Đối chiếu mục đích và retention, không tắt log thiết yếu |

### 15.2. Marker giả lập

Dùng giá trị như:

~~~text
email: qa-person-041@example.invalid
text_input: SYNTHETIC_PRIVATE_MARKER_041
token_example: FAKE_TOKEN_DO_NOT_USE
note: SYNTHETIC_HEALTH_FIELD_041
~~~

Sau đó tìm trong **nguồn kiểm thử đã được phép**, tránh in nguyên nội dung capture lên màn hình công cộng hoặc dán vào ticket mở rộng. Marker giúp xác định đường đi nhưng không được dùng như một chuỗi bí mật thật.

### 15.3. Tập trung vào nguyên nhân thu

Nếu marker xuất hiện trong error tracker, đừng chỉ xóa thủ công một event. Cần sửa **log instrumentation**, cập nhật allowlist và kiểm thử lại toàn bộ đường. Việc xóa bản sao đã có là bước khắc phục riêng theo điều kiện áp dụng.

## 16. Consent, choice và các trạng thái cần thử

Một trong những kiểm thử quan trọng là hệ thống có thực sự tôn trọng trạng thái lựa chọn cho **từng mục đích** hay không.

### 16.1. Ma trận trạng thái

| Trạng thái | Tình huống | Kỳ vọng cần kiểm chứng theo điều kiện đã duyệt |
| --- | --- | --- |
| **Unknown/not chosen** | Người dùng chưa có lựa chọn | Không khởi tạo/thu mục đích tùy chọn nếu điều kiện chưa đủ |
| **Denied** | Người dùng từ chối | Không gửi sự kiện cho mục đích bị từ chối |
| **Granted** | Người dùng cho phép hợp lệ | Chỉ thu những trường và tần suất đã duyệt |
| **Partial** | Chỉ cho phép analytics, không marketing | Không gộp hai mục đích |
| **Withdrawn** | Người dùng rút đồng ý | Dừng xử lý tương lai phụ thuộc consent đã rút theo luật |
| **Re-granted** | Lựa chọn thay đổi trở lại | Không tự phát lại mọi sự kiện cũ nếu không đủ điều kiện |
| **Expired/invalid state** | Phiên bản/purpose không còn hiệu lực | Có quy tắc xử lý rõ và không fail-open |
| **Device/account switch** | A sang B | Không áp trạng thái/ID A sai cho B |
| **Offline** | Trạng thái thay đổi khi mất mạng | Đồng bộ và xử lý queue không gửi dữ liệu trái phạm vi |
| **Browser refresh/reinstall** | Phiên mới hoặc app mới | Không tự bật tracking ngoài điều kiện |

### 16.2. Lưu ý về căn cứ

Không phải mọi hoạt động dựa trên **đồng ý**. Một số hoạt động có mục đích/căn cứ khác, như vận hành chức năng cốt lõi hoặc an toàn bảo mật, cần giới hạn riêng. Test phải kiểm tra **đúng purpose gate**, không tự cho rằng từ chối marketing phải tắt cả đăng nhập hoặc log an toàn.

### 16.3. Đo thực tế ở cả nguồn và đích

Một UI có công tắc OFF không đủ. Kiểm tra:

- SDK không tạo sự kiện thuộc mục đích bị tắt khi không cần.
- Request không đến collector hoặc bị chặn đúng điểm.
- Event cũ không được replay trái điều kiện.
- Vendor không nhận sự kiện ngoài phạm vi.
- Runtime logs không có bản ghi thừa.
- Người dùng vẫn dùng được chức năng không phụ thuộc mục đích tùy chọn.

## 17. State machine cho thu thập có điều kiện

~~~mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Denied: Từ chối
    Unknown --> Granted: Đồng ý hợp lệ
    Denied --> Granted: Thay đổi lựa chọn hợp lệ
    Granted --> Withdrawn: Rút
    Withdrawn --> Granted: Chọn lại hợp lệ
    Granted --> Restricted: Điều kiện/policy thay đổi
    Restricted --> Granted: Được phép trở lại
    Denied --> Denied: Mở lại ứng dụng
    Withdrawn --> Withdrawn: Mở lại ứng dụng
~~~

Một state machine là **mô hình thử**; quy định pháp lý có thể yêu cầu thông tin, cách ghi bằng chứng và cách thực hiện khác nhau.

### 17.1. Các điểm chuyển trạng thái nguy hiểm

- SDK đã init trước khi trạng thái được tải.
- Chọn “Từ chối” nhưng request đang ở hàng đợi vẫn gửi.
- Người dùng thay thiết bị làm trạng thái mất đồng bộ.
- App khởi chạy lại và default thành “Granted”.
- Một phiên bản purpose mới được map nhầm sang consent cũ.
- Người dùng A logout, sự kiện A bị phát dưới ID B.

### 17.2. Kiểm thử chuyển trạng thái, không chỉ từng màn hình

Cùng một màn hình “analytics OFF” có thể xuất hiện khi người dùng **chưa chọn** và khi họ **đã rút**. Các event từ phiên trước, retry và cache có thể khác. Cần kiểm tra **lịch sử chuyển trạng thái**.

## 18. Offline queue, retry và background jobs

Dữ liệu có thể được **thu trong lúc offline**, lưu cục bộ rồi gửi khi có mạng. Nếu không kiểm thử, công tắc privacy có thể chỉ ngừng tạo event mới nhưng không xử lý những event cũ.

### 18.1. Kịch bản thử

1. Cài app bản test, đặt lựa chọn hợp lệ cho mục đích tùy chọn.
2. Chuyển thiết bị sang offline.
3. Tạo một số thao tác bằng dữ liệu giả lập.
4. Thay/rút lựa chọn theo cách app hỗ trợ offline.
5. Đăng xuất hoặc chuyển tài khoản thử nếu liên quan.
6. Kết nối lại mạng.
7. Quan sát event nào được gửi, gắn với ID nào và căn cứ/phiên bản trạng thái nào.
8. Kiểm tra dead-letter và retry ở backend, không chỉ ở client.
9. Xác nhận event ngoài phạm vi bị xử lý theo quy tắc đã được duyệt.
10. Ghi rõ chính sách áp dụng cho **event đã thu trước khi rút** và **xử lý tương lai**.

### 18.2. Không có một quy tắc “mọi event cũ đều xóa” áp dụng cho mọi trường hợp

Xử lý dữ liệu đã thu trước khi rút đồng ý, nghĩa vụ retention hoặc các căn cứ khác cần đánh giá theo luật. Nhưng hệ thống không được tùy tiện tiếp tục **hoạt động phụ thuộc vào consent đã rút** hoặc tự mở rộng mục đích.

### 18.3. Test khi job trễ

Một job server-to-server có thể hoàn thành sau khi user delete/account close. Cần kiểm tra **phê duyệt, phiên bản trạng thái, subject, tenant, mục đích và thời điểm thực thi** theo chính sách trước khi gửi tiếp.

## 19. Kiểm thử tần suất và thời lượng thu

Một dataset có thể chỉ chứa ba trường nhưng vẫn quá mức nếu được thu **mỗi giây, liên tục nhiều tháng**.

### 19.1. Phân biệt các đại lượng

- **Collection frequency:** hệ thống tạo event bao nhiêu lần.
- **Transmission frequency:** có bao nhiêu lần request mạng; có thể một lần gửi cả lô.
- **Sampling rate:** bao nhiêu event được giữ hoặc gửi sau lấy mẫu.
- **Collection window:** giai đoạn chức năng thật sự cần dữ liệu.
- **Precision:** số chữ số thập phân, độ chính xác GPS hoặc timestamp.
- **Retention:** dữ liệu sau khi tạo còn tồn tại bao lâu.
- **Identifier scope:** theo một request, phiên, tài khoản hay nhiều ứng dụng.

### 19.2. Ví dụ bài học video

Mục đích: cho người học tiếp tục bài sau khi mất kết nối.

Các phương án:

1. Thu checkpoint mỗi giây.
2. Thu khi pause/seek/kết thúc và một khoảng định kỳ đã kiểm thử.
3. Chỉ thu khi kết thúc bài.
4. Tính tiến độ cục bộ và đồng bộ theo điều kiện.

Kiểm thử phải so sánh **khả năng khôi phục tiến độ, số event, dung lượng, độ chính xác và hậu quả riêng tư**, không chọn phương án ít event nhất bằng mọi giá nếu làm mất chức năng thiết yếu.

### 19.3. Cách ghi kết quả

~~~text
Scenario: Video playback 10 phút, một lần pause và một lần kết thúc
Expected: 3-5 meaningful checkpoint events (ví dụ giả lập theo thiết kế)
Observed: 604 progress events
Variance: ngoài ngân sách thu được duyệt
Investigation: interval handler chạy mỗi giây dù feature không yêu cầu
Action: dừng cơ chế thừa, thay bằng trigger có nghĩa, test crash/recovery
~~~

Các con số chỉ là **ví dụ**, không phải hạn mức mặc định cho mọi hệ thống.

### 19.4. Test sensor theo vòng đời

Với microphone/camera/GPS, quan sát **điều kiện bắt đầu, điều kiện dừng, quyền OS, trạng thái background, thời điểm app đóng và bản ghi cục bộ**. Việc sensor ngừng gửi request không chứng minh sensor ngừng thu tại thiết bị.

## 20. Độ chính xác của dữ liệu cũng phải được kiểm thử

Ví dụ mục đích chỉ cần thành phố để tìm trung tâm học, nhưng request gửi GPS chính xác sáu chữ số thập phân. Dù mục đích đúng, **precision vượt cần thiết**.

| Mục đích | Thông tin có thể đủ | Dữ liệu cần xem xét có quá chi tiết? |
| --- | --- | --- |
| Tìm trung tâm theo khu vực | Tên quận/thành phố do người dùng chọn | GPS liên tục, lịch sử di chuyển |
| Xác định hoàn thành ngày nào | Ngày hoàn thành | Timestamp đến mili giây nếu không cần |
| Biết người dùng đủ điều kiện tuổi | Trạng thái ngưỡng tuổi phù hợp | Ngày sinh đầy đủ lưu vô thời hạn |
| Đo độ trễ API | Histogram theo route | Mọi ID cá nhân và URL có query |
| Gợi ý nội dung học | Chủ đề tự chọn, bài đã hoàn thành | Toàn bộ lịch sử web ngoài ứng dụng |

Không tự coi “ít chính xác” luôn an toàn. Dữ liệu khu vực của một nhóm rất nhỏ vẫn có thể suy ra danh tính khi kết hợp thông tin khác.

## 21. Phát hiện tự thu thập khi người dùng chưa hành động

Các thao tác dễ tạo dữ liệu tự động:

- First page load.
- App initialization.
- Consent manager loading.
- Chat widget injection.
- Analytics auto pageview.
- Session replay initialization.
- Crash/error reporting startup.
- A/B testing assignment.
- Push notification token registration.
- Third-party media embed.
- Preload/prefetch resources.

### 21.1. Thiết kế “zero-action test”

**Kịch bản:** Mở ứng dụng và đứng yên trong một khoảng quan sát phù hợp; không đăng nhập, không bấm nút, không đưa ra lựa chọn tùy chọn.

**Quan sát:** Những request, cookies, visitor IDs, payloads, bên nhận và sensor được khởi tạo.

**Kết luận:** Phân loại theo mục đích và điều kiện. Hỏi liệu thông tin có **cần cho việc hiển thị/hoạt động cơ bản** hay đã tạo luồng tùy chọn ngoài ý định.

### 21.2. Không giả định mọi request tải tài nguyên là analytics

Tải CSS, font hoặc video có thể phục vụ tính năng nhưng vẫn cho bên nhận thấy IP/metadata. Cần xem **điểm đến, vai trò nhà cung cấp, nội dung request và mục đích**. Không được tự đánh dấu tất cả request third-party là vi phạm; cũng không bỏ qua chúng chỉ vì “tải tài nguyên”.

## 22. Forms, autosave và dữ liệu chưa được gửi chính thức

Một người dùng có thể nhập thông tin nhạy cảm vào form rồi đóng mà không bấm Submit. Những cơ chế như **autosave, session replay, input telemetry hoặc error reporting** có thể đã thu phần văn bản.

### 22.1. Kịch bản thử

1. Mở form với tài khoản test.
2. Nhập marker giả lập có hình thức dữ liệu nhạy cảm.
3. Không bấm Submit.
4. Chuyển tab, kích hoạt validation error, refresh hoặc đóng trang.
5. Kiểm tra network, local storage, session replay, error report và draft server.
6. So sánh với mục đích đã được thông báo, dữ liệu cần thiết và quy tắc giữ bản nháp.
7. Kiểm tra dừng thu/xóa draft theo chính sách.

### 22.2. Rich text, file upload và metadata

Tệp tải lên có thể chứa metadata tác giả, GPS trong ảnh hoặc tài liệu có thông tin người thứ ba. Test nên xem **phạm vi file được nhận, bước xử lý, bản xem trước, thumbnail, virus scan, logs và storage**, không chỉ tên tệp.

### 22.3. Không làm thử với dữ liệu sức khỏe của người thật

Dùng tệp và văn bản tổng hợp. Nếu cần mô phỏng ảnh có EXIF, tạo mẫu giả trong môi trường kiểm soát và xóa sau khi kiểm thử.

## 23. Kiểm tra dữ liệu trong cookies, URL và HTTP headers

Dữ liệu cá nhân không nhất thiết nằm trong JSON body.

### 23.1. Những nơi cần tìm

- Query string như email, student_id hoặc token.
- Path chứa ID người dùng.
- Cookies và Set-Cookie.
- Referer header.
- Authorization header và session context.
- Custom headers chứa user ID.
- IP và các thông tin kết nối tại server/vendor.
- WebSocket handshake và message.
- Redirect Location.
- Error URLs và diagnostic links.

### 23.2. Bảo vệ bí mật trong evidence

Một tệp HAR chứa cookie phiên thật có thể cho phép người khác sử dụng phiên nếu còn hiệu lực. Không đưa vào tài liệu đào tạo, chat mở hoặc kho ticket rộng. Có thể lưu **tên header/field và cờ phát hiện**, không cần lưu giá trị bí mật.

### 23.3. Phân loại server metadata

Địa chỉ IP có thể cần cho kết nối mạng hoặc an toàn dịch vụ nhưng vẫn cần đánh giá **việc ghi lại, thời hạn lưu, bên nhận và khả năng liên kết**. Không suy luận “không thu IP” từ việc app không có một biến code gọi là ip_address.

## 24. Thu thập qua AI, chatbot và hệ thống gợi ý

Một người học hỏi chatbot: “Tôi không hiểu bài này”. Những dữ liệu có thể bị gửi:

- Câu hỏi hiện tại.
- Toàn bộ lịch sử cuộc trò chuyện.
- Tên, email và ID tài khoản.
- Bài học, kết quả điểm số.
- Context retrieval từ tài liệu riêng.
- System metadata, device info, request IDs.
- Các kết quả model/embedding và log.

### 24.1. Chia các mục đích để kiểm thử

| Hoạt động | Dữ liệu cần quan sát | Câu hỏi |
| --- | --- | --- |
| Trả lời câu hỏi hiện tại | Prompt và context tối thiểu | Có gửi toàn bộ profile không cần thiết? |
| Lưu lịch sử để người học xem lại | Conversation records | Có giới hạn và lựa chọn đúng không? |
| Giám sát an toàn | Log/flag theo policy | Có thu nội dung thừa không? |
| Cải thiện mô hình chung | Training/evaluation data | Có mục đích/điều kiện khác không? |
| Gợi ý bài học | Features/embeddings | Có suy luận hoặc giữ nhãn nhạy cảm không? |
| Chia sẻ cho model provider | Request payload, bên nhận, retention | Provider có mục đích thứ cấp không? |

### 24.2. Không chỉ test input

Model có thể tạo **điểm suy diễn, nhãn tâm lý, đánh giá năng lực**, lưu vào profile hoặc gửi cho giảng viên. Kiểm thử thu thập cần ghi **dữ liệu phát sinh mới** nếu hệ thống lưu/xử lý như dữ liệu cá nhân.

### 24.3. Kiểm thử RAG và multi-tenant

Một lỗi retrieval có thể đưa tài liệu của người học khác vào prompt dù người hỏi chưa yêu cầu. Test phải xác minh **subject/tenant authorization trước retrieval**, giảm context và không log prompt thô ngoài mục đích.

## 25. Trẻ em, dữ liệu nhạy cảm và người dễ bị tổn thương

Kiểm thử tăng cường nên xem các trường hợp:

- Tài khoản trẻ em và các điều kiện/đại diện theo luật.
- Người học sử dụng công nghệ hỗ trợ tiếp cận.
- Form hỗ trợ có thông tin sức khỏe.
- Bài nhóm chứa thông tin người khác.
- Nội dung giáo dục có thể tiết lộ đặc điểm riêng tư.
- Vị trí chính xác hoặc microphone/camera.
- Hành vi bị suy diễn thành nhãn tiêu cực.

### 25.1. Dữ liệu nhạy cảm có thể xuất hiện gián tiếp

Một event tên **lesson_opened** có thể chứa tên bài “Hỗ trợ sức khỏe cá nhân”, từ đó tiết lộ nội dung quan tâm. Một URL có tham số tìm kiếm có thể bộc lộ chủ đề người học không định chia sẻ.

### 25.2. Test người đại diện và ranh giới truy cập

Phụ huynh hoặc giáo viên có thể có quyền xem một số dữ liệu theo bối cảnh, không mặc nhiên được nhận mọi event về trẻ. Quan sát **ai nhận được thông tin, theo loại tài khoản nào**, không chỉ dữ liệu được thu tại app.

### 25.3. Tối thiểu hóa cả dữ liệu kiểm thử fairness

Nếu kiểm tra tác động khác biệt theo nhóm, không tự tạo một kho mới chứa thuộc tính nhạy cảm của mọi người chỉ để đo. Cần chọn **phương pháp, điều kiện pháp lý, quyền và bảo vệ** phù hợp.

## 26. Kiểm thử định danh, session và nhiều tenant

Một event có thể chứa các field hợp lệ nhưng bị gắn **sai tài khoản hoặc tenant**, khiến tổ chức thu một hồ sơ hành vi sai chủ thể hoặc tiết lộ sang nơi khác.

### 26.1. Những tình huống cần kiểm tra

1. A đăng nhập, mở bài, logout; B đăng nhập trên cùng thiết bị.
2. Event của A được tạo offline rồi B đăng nhập trước khi kết nối lại.
3. Người dùng đổi email, ID và liên kết dữ liệu có còn đúng?
4. Hai người có tên giống nhau.
5. Admin trường X và admin trường Y.
6. Người đại diện của trẻ với quyền giới hạn.
7. Tài khoản bị hủy hoặc consent state thay đổi.
8. Dữ liệu từ processor trả về theo identifier không ổn định.

### 26.2. Bất biến minh họa

~~~text
For every collected_event:
    event.subject_reference == verified_source_subject_when_required
    event.tenant_scope == authorized_tenant
    event.purpose == approved_purpose
    event.fields subset_of approved_fields
    event.recipient in approved_recipients
    event.collection_state == allowed_under_current_rules
~~~

**Lưu ý:** Không phải mọi metric tổng hợp đều cần mang subject ID; bất biến định danh chỉ áp dụng khi mục đích cần liên kết. Không được tạo ID người dùng mới chỉ để test một sự kiện có thể giữ ở mức tổng hợp.

### 26.3. Backend phải kiểm tra lại

Frontend gửi user_id có thể bị sửa. Khi một API cần liên kết dữ liệu với tài khoản, backend nên lấy định danh từ **ngữ cảnh đã xác thực**, kiểm tra quyền và tenant; không tin mỗi chuỗi ID được gửi từ client.

## 27. Kiểm thử bên nhận, quốc gia xử lý và các bản sao

Một contract nói “chỉ gửi tới analytics provider A” nhưng SDK có thể gọi thêm **subprocessor, crash service hoặc endpoint vùng khác**.

### 27.1. Bản đồ đích thực tế

Ghi:

| Thuộc tính | Ví dụ cần điền |
| --- | --- |
| Domain/endpoint | Điểm nhận quan sát được |
| Entity/role | First-party, processor, controller khác, subprocessor |
| Purpose | Chức năng nào được phục vụ |
| Fields/metadata | Payload và metadata đáng chú ý |
| Trigger | Page load, submit, error, background |
| Consent/condition | Trạng thái được phép |
| Region/transfer | Địa điểm lưu/truy cập và điều kiện liên quan |
| Retention | Chính sách và khả năng xác minh |
| Evidence | Network request, server egress, vendor confirmation |

### 27.2. Không suy ra nơi lưu từ URL duy nhất

Một domain có thể đi qua CDN hoặc định tuyến tới khu vực khác. Kiểm thử network giúp biết **đích kỹ thuật**, nhưng việc xác định nơi lưu, remote access và chuyển quốc tế còn cần kiến trúc/hợp đồng và bằng chứng vendor.

### 27.3. Cẩn thận khi kiểm tra bên nhận bằng tài khoản chung

Một vendor workspace test có thể dùng cấu hình khác production. Khi mô tả kết quả, ghi rõ **workspace, account, môi trường, SDK version và phạm vi**; không áp kết quả staging cho toàn bộ production khi chưa đối chiếu.

## 28. Chuỗi test theo sự kiện từ trang đầu tới kết thúc tài khoản

Một bộ test end-to-end nên đi qua các điểm chính:

~~~mermaid
flowchart TD
    A[First visit, chưa lựa chọn] --> B[Đăng ký/đăng nhập]
    B --> C[Học và lưu checkpoint]
    C --> D[Chọn hoặc từ chối analytics]
    D --> E[Offline, background, replay]
    E --> F[Rút hoặc đổi lựa chọn]
    F --> G[Chat/support hoặc upload nếu dùng]
    G --> H[Đăng xuất/chuyển tài khoản]
    H --> I[Yêu cầu truy cập/xóa theo điều kiện]
    I --> J[Kiểm tra bản sao và vendor]
~~~

Không phải mọi feature cần chạy tất cả bước trong mỗi release. Có thể chọn **kịch bản theo rủi ro** và dùng các regression suites chuyên biệt, nhưng phải tránh khoảng trống như không ai kiểm tra sau khi rút consent hoặc sau khi app update.

## 29. Ma trận kiểm thử thực tế mẫu

| ID | Trạng thái / thao tác | Điểm quan sát | Kết quả mong đợi |
| --- | --- | --- | --- |
| COL-01 | First page, chưa lựa chọn | Browser Network + storage | Không auto-track tùy chọn ngoài điều kiện |
| COL-02 | Đăng ký chỉ email/nickname | API/gateway/log | Không thu ngày sinh/GPS ngoài yêu cầu |
| COL-03 | Nhập form rồi bỏ dở | Network/local draft/replay | Không thu nội dung tự do ngoài phạm vi |
| COL-04 | Lưu checkpoint | Client/backend/event | Đúng schema, tần suất và subject |
| COL-05 | Từ chối optional analytics | SDK/network/vendor | Không event tùy chọn bị cấm |
| COL-06 | Cho phép một mục đích | Collector | Không kích hoạt các mục đích khác |
| COL-07 | Rút consent khi online | Client/server/queue | Ngừng hoạt động phụ thuộc vào consent theo luật |
| COL-08 | Offline rồi reconnect sau rút | Local queue/server/vendor | Không replay ngoài điều kiện |
| COL-09 | Logout A, login B | Queue/identity mapping | Không trộn định danh |
| COL-10 | App chạy nền | Sensor/network | Không thu vượt thời lượng cần |
| COL-11 | Mở trang có third-party widget | Browser/third-party | Không tự truyền thông tin không được duyệt |
| COL-12 | Error/crash giả lập | APM/error tracker | Không lưu raw form/secret |
| COL-13 | Gửi request thêm health_note | API/log/queue | Không thu/lưu/forward trường bị cấm |
| COL-14 | Hai tenant X/Y | Collector/DB | Không gắn event sang tenant khác |
| COL-15 | Mở file PDF upload giả | Upload/storage/metadata | Chỉ nhận/lưu thông tin theo thiết kế |
| COL-16 | Chatbot với dữ liệu thử | AI request/log/vendor | Context tối thiểu, đúng subject và purpose |
| COL-17 | Cập nhật SDK | Client egress/vendor | Không tự thêm field/đích ngoài contract |
| COL-18 | Job retry và dead-letter | Queue/log/warehouse | Không nhân bản hoặc phát lại sai trạng thái |
| COL-19 | Xóa tài khoản thử | DB/warehouse/vendor | Dữ liệu được xử lý theo kết luận quyền/retention |
| COL-20 | Restore môi trường thử | DB/queue/rights state | Không tái kích hoạt tracking hoặc bản ghi phải dừng |
| COL-21 | URL chứa marker riêng tư | Referrer/access log | Không phát tán query nhạy cảm ngoài phạm vi |
| COL-22 | Metric latency | Metrics store | Không thêm email/user ID khi không cần |
| COL-23 | Download dữ liệu cá nhân | Package/log | Không thu thêm dữ liệu thừa, đúng recipient |
| COL-24 | Feature flag tắt analytics | All routes | Không đường thu nào tiếp tục ngoài điều kiện |

Ma trận chỉ là **mẫu ban đầu**. Các giá trị PASS cần gắn với **hợp đồng dữ liệu và quy định thực tế**; không tự đặt mọi event là sai hoặc mọi log là không được phép.

## 30. Viết test cases bằng Given–When–Then

Một test tốt phải chỉ rõ môi trường, dữ liệu giả, hành vi, điểm đo và tiêu chí.

### 30.1. Ví dụ kiểm thử thu thập ngoài mục đích

~~~gherkin
Feature: Optional analytics must follow the approved collection state

Scenario: A new learner has not given the required optional choice
  Given a fresh test account without the optional analytics condition
  And the approved contract allows no optional analytics events
  When the learner opens the home page and starts the first lesson
  Then no optional analytics event is created or sent in tested paths
  And no optional visitor identifier is persisted outside approved rules
  And core learning functions still work
~~~

### 30.2. Ví dụ dữ liệu bị cấm trong payload

~~~gherkin
Scenario: Unapproved health-related field is not accepted
  Given the progress API contract forbids health_note
  When a synthetic request includes health_note with a fake marker
  Then the unapproved field is rejected or removed according to policy
  And it is not written to application logs, queue or vendor payload
  And the approved progress fields can still be processed
~~~

### 30.3. Ví dụ rút lựa chọn trong lúc offline

~~~gherkin
Scenario: Optional events do not bypass withdrawal through offline replay
  Given a synthetic learner using optional analytics under prior valid state
  And the device is offline
  When the learner withdraws the applicable choice
  And the device reconnects
  Then processing follows the current legally reviewed state rules
  And prohibited optional events are not sent by retry or background jobs
  And the evidence identifies queued, discarded and delivered event counts
~~~

Dùng BDD không thay thế việc xác định **luật và điều kiện nào chi phối từng mục đích**, cũng không thay việc kiểm tra bản build thật.

## 31. Tự động hóa quan sát request trên web

Có thể dùng công cụ test trình duyệt được tổ chức phê duyệt để thu **metadata và danh sách trường** khi chạy thao tác giả lập.

### 31.1. Pseudocode minh họa

~~~javascript
// Pseudocode minh họa, không phải test script chạy ngay.
const observed = [];

page.on("request", (req) => {
  observed.push({
    destination: classifyDestination(req.url()),
    method: req.method(),
    fieldNames: safelyExtractFieldNames(req),
    time: testClock(),
    scenarioId: currentScenarioId()
  });
});

// Chạy với tài khoản và marker tổng hợp.
await openFreshPageWithNoOptionalChoice();
await performApprovedLearningActions();

// So sánh tên trường và đích đến, không log raw body.
const unexpected = compareAgainstApprovedContract(observed, contract);
assert(unexpected.length === 0);
~~~

**Cảnh báo:** Hàm **safelyExtractFieldNames** phải được triển khai cẩn thận để tránh vô tình ghi lại giá trị, token hoặc file. Mẫu chỉ minh họa logic; một test framework có thể không truy cập được mọi request hoặc dữ liệu nội bộ của SDK.

### 31.2. Rủi ro của việc dùng route interception

Nếu test can thiệp network để chặn request tới vendor, nó có thể che việc SDK thực tế sẽ thu dữ liệu và gửi nếu không có interception. Cần phân biệt **test mô phỏng hành vi** với **test quan sát đích thực trong môi trường được phép**.

### 31.3. Chỉ đếm request không đủ

Một request có thể mang **100 event**, còn 10 request có thể mỗi request chỉ mang một event. Khi đánh giá tần suất và lượng dữ liệu, cần phân biệt **số network calls, số event, field count và kích thước payload**.

## 32. Tự động hóa đối chiếu theo field–purpose–destination

Một bảng kết quả có thể chuẩn hóa thành:

~~~json
{
  "scenario_id": "COL-05",
  "build": "test-build-v4",
  "platform": "web",
  "state": "optional_analytics_denied",
  "observed": {
    "event": "lesson_opened",
    "destination_class": "first_party_progress_api",
    "field_names": ["lesson_id", "request_ref"]
  },
  "contract": {
    "purpose": "core_learning",
    "allowed_fields": ["lesson_id", "request_ref"]
  },
  "outcome": "PASS",
  "limitations": [
    "server_to_server_egress_requires_separate_validation"
  ]
}
~~~

Đây là **bản ghi kết quả giả lập**. Trong triển khai thật cần phân biệt event nghiệp vụ với metadata network, quyền và điều kiện xử lý từng trường.

### 32.1. Luật đối chiếu

~~~text
For each observed collection record:
    assert purpose is known_and_reviewed
    assert source is approved_for_purpose
    assert fields subset_of approved_fields_for_source
    assert precision <= allowed_precision_when_defined
    assert frequency is within approved_behavior
    assert collection_state satisfies purpose_conditions
    assert destination is approved_for_purpose
    assert subject_and_tenant_bindings are correct_when_needed

If any assertion fails:
    register_policy_to_observation_gap()
    attach_minimal_evidence()
    assign_owner_and_risk_tier()
~~~

**Không biến dữ liệu suy luận từ request thành kết luận pháp lý tự động**. Một rule PASS chỉ cho biết các tiêu chí đã được mã hóa phù hợp với bằng chứng quan sát; review chuyên môn vẫn cần khi hợp đồng hoặc mục đích có vấn đề.

## 33. Negative tests: những gì phải bị chặn

Đội kỹ thuật thường kiểm tra luồng “đăng ký thành công”, “video phát được”, “analytics hiện dashboard”. Để kiểm thử privacy cần thử **những đầu vào và điều kiện bị cấm**.

### 33.1. Các nhóm negative test

1. Gửi field chưa duyệt.
2. Gửi ID người học khác.
3. Gửi tenant không có quyền.
4. Gửi event thuộc purpose tùy chọn khi chưa đủ điều kiện.
5. Gửi event sau khi rút lựa chọn.
6. Replay job cũ với policy mới.
7. Khởi tạo SDK trước consent initialization.
8. Thu GPS khi người dùng không chọn tính năng.
9. Log token ở error path.
10. Bật session replay ở form nhạy cảm.
11. Thêm vendor domain không trong allowlist.
12. Cập nhật SDK tự đổi default behavior.
13. Gửi thông tin người khác trong upload hoặc bài nhóm.
14. Giữ bản ghi trong queue khi chính sách yêu cầu dọn.
15. Chuyển tài khoản mà queue vẫn giữ subject cũ.
16. API tự bổ sung enrichment field không thuộc contract.

### 33.2. Phân loại lỗi cho đúng

Một request được chặn ở collector nhưng **đã gửi raw email tới vendor proxy trước đó** không nên được đánh dấu PASS chỉ vì database không lưu. Ghi **vị trí ngăn thành công và nơi đã tiếp nhận**.

## 34. Thiết lập CI/CD gates cho data collection

~~~mermaid
flowchart TD
    A[Thay code/SDK/schema/feature] --> B[Phát hiện thay đổi dữ liệu]
    B --> C[Data Need/Purpose review khi cần]
    C --> D[Contract version]
    D --> E[Unit + integration + network tests]
    E --> F{PASS toàn bộ điều kiện bắt buộc?}
    F -->|Không| G[Chặn release, mở gap và owner]
    F -->|Có| H[Phê duyệt theo rủi ro]
    H --> I[Deploy đúng artifact/policy version]
    I --> J[Runtime collection monitoring]
    J --> K[Reassess khi drift hoặc incident]
~~~

### 34.1. Các thay đổi nên tự kích hoạt review

- Thêm hoặc đổi trường trong event.
- Cài/cập nhật SDK.
- Thêm analytics destination hoặc subprocessor.
- Thay consent manager hoặc default lựa chọn.
- Thêm field tự do, upload hoặc session replay.
- Thay frequency sensor, log payload, trace attributes.
- Thêm feature AI hoặc nguồn dữ liệu huấn luyện.
- Thay phạm vi tenant, ID linking hoặc profiling.
- Thay thời hạn lưu/queue/cache.
- Mở rộng phạm vi người dùng tới trẻ em hoặc nhóm nhạy cảm.

### 34.2. Không chỉ lint tên field

Tên field **custom_property** có thể chứa email hoặc sức khỏe. CI nên có contract, data classification và thử payload có cấu trúc; review bằng con người vẫn cần với content tự do và suy diễn.

### 34.3. Release phải gắn với bằng chứng

Test pass ở bản staging **v3.4** không xác nhận production **v3.5** có SDK khác. Bằng chứng phải ghi **build hash/version, policy version, config, test dataset và thời điểm**; có điều kiện tái thử với cấu hình production.

## 35. Runtime monitoring: phát hiện thu thập ngoài contract

Một hệ thống có thể vượt test release nhưng phát sinh dữ liệu ngoài phạm vi khi:

- SDK cập nhật cấu hình từ xa.
- Vendor bật một trường mặc định mới.
- Feature flag thay ở production.
- Một team thêm event không qua schema registry.
- Server middleware đổi cách log.
- Job retry hoặc dead-letter replay.
- Một campaign marketing sử dụng ID từ hệ thống khác.
- Model AI dùng thêm dữ liệu hội thoại.
- Cơ chế A/B test tạo phân nhóm nhận dạng mới.

### 35.1. Monitor bằng metadata khi có thể

| Chỉ số | Điều phản ánh |
| --- | --- |
| Tỷ lệ event có trường ngoài contract | Data creep |
| Số destination chưa duyệt | Nguy cơ chia sẻ ngoài phạm vi |
| Số lần purpose gate từ chối | Enforcement và cấu hình |
| Tần suất event mỗi nhiệm vụ | Thu quá nhiều |
| Tỷ lệ event có định danh cá nhân | Mức liên kết |
| Thời gian sensor/background hoạt động | Thu ngoài cửa sổ mục đích |
| Tỷ lệ log chứa key bị cấm | Rủi ro log thừa |
| Số bản ghi queue quá hạn | Bản sao thừa |
| Tỷ lệ case xóa có adapter thất bại | Khó quản trị dữ liệu đã thu |
| Số SDK/config drift incidents | Hành vi thực lệch thiết kế |

### 35.2. Không tạo hệ thống giám sát mới quá mức

Để phát hiện **tên trường bị cấm**, thường không cần lưu toàn bộ giá trị của mọi request. Dùng schema validation, thống kê theo control ID, sampling an toàn khi phù hợp và truy cập sự kiện chi tiết có phê duyệt khi thực sự cần.

### 35.3. Phải thấy cả false negatives

Nếu một monitor chỉ đứng ở first-party API, nó không phát hiện SDK direct-to-vendor. Cần ghi rõ **coverage map** của hệ thống monitor và bổ sung test ở những đường không quan sát liên tục.

## 36. Bằng chứng kiểm thử: đủ tin cậy nhưng không giữ PII thừa

Một **evidence package** nên có:

- Test plan ID, mục đích và control reference.
- Contract/notice/config version tương ứng.
- Build, OS/browser, feature flags và môi trường.
- Persona/tài khoản **giả lập** đã dùng.
- Kịch bản, trạng thái lựa chọn, ngày và điều kiện.
- Điểm quan sát (client, network, server, vendor…).
- Danh sách trường/destination, số lượng và kết quả theo ngưỡng.
- PASS/FAIL, sai lệch và giới hạn kết luận.
- Bản chụp đã giảm nhạy cảm hoặc hash/tham chiếu an toàn khi cần.
- Người thực hiện, reviewer, owner khắc phục và ngày test lại.

### 36.1. Mẫu báo cáo ngắn

~~~yaml
test_run: privacy-collection-regression-example
feature: optional_learning_analytics
build: test-v5
contract: optional_analytics_contract_v2
environment: isolated_staging
persona: synthetic_learner_a
scenario: consent_withdrawal_offline_reconnect
observation_points:
  - mobile_sdk_test_egress
  - first_party_collector
  - vendor_test_workspace
expected:
  optional_events_after_withdrawal: none_under_defined_policy
observed:
  optional_events_after_withdrawal: 2
finding:
  result: FAIL
  category: stale_offline_queue
  severity: pending_harm_assessment
  evidence: sanitized_capture_reference
owner: mobile_engineering
remediation:
  action: revalidate_purpose_state_before_replay
  retest: required
limitations:
  - production_vendor_config_not_yet_verified
~~~

Các giá trị trong ví dụ **không phải sự kiện thật**. Khi xử lý sản xuất, phải đảm bảo token và thông tin cá nhân không bị ghi trực tiếp vào tệp báo cáo.

### 36.2. Không lưu HAR thô vô thời hạn

Cần retention theo mục đích, quyền hạn, nơi lưu riêng và cơ chế xóa. Nếu có nghĩa vụ giữ bằng chứng sự cố, xử lý trong phạm vi đó, không tự lưu dữ liệu nhạy cảm không giới hạn.

## 37. Phân biệt lỗi thật với kết quả quan sát chưa đủ

Không phải cứ thấy một request tới domain bên thứ ba là vi phạm. Không phải cứ không thấy request là an toàn.

### 37.1. Một số false positives

- Request phục vụ tải font hoặc CDN hợp lệ, không phải analytics.
- Một event cốt lõi vẫn chạy sau khi người dùng từ chối marketing; có thể có căn cứ và mục đích độc lập.
- Test tự tạo request giả mà production không thực hiện.
- Payload chứa marker giả, nhưng test framework đã thêm marker chứ không phải app.
- Một domain là first-party proxy có hợp đồng/role phù hợp, không tự là “đích xấu”.

### 37.2. Một số false negatives

- Observer mở Network sau khi SDK đã gửi sự kiện khởi tạo.
- Filter chỉ Fetch/XHR bỏ qua Beacon/WebSocket/pixel.
- Request bị batch và gửi sau khi tester dừng capture.
- Job server-to-server không xuất hiện ở browser.
- SDK gửi khi app chạy background hoặc sau khi reconnect.
- Test workspace vendor khác config production.
- Tệp raw bị log trước khi bộ lọc ở collector xóa field.
- Dữ liệu nằm ở queue hoặc crash dump, không ở DB chính.

### 37.3. Cách viết kết luận thận trọng

“PASS trong 18 kịch bản web/mobile đã test theo contract v2; hai luồng server-to-server và retention ở subprocessor cần xác minh riêng” tốt hơn “Không có rủi ro thu thập dữ liệu”.

## 38. Khi kiểm thử phát hiện thu ngoài phạm vi: xử lý thế nào?

Một phát hiện không nên kết thúc bằng việc ghi một dòng vào spreadsheet. Cần đánh giá **tác động với cá nhân** và ngăn tái diễn.

### 38.1. Quy trình khắc phục

~~~mermaid
flowchart TD
    A[Phát hiện field/event/destination ngoài contract] --> B[Giảm thiểu: chặn luồng khi phù hợp]
    B --> C[Giữ evidence tối thiểu an toàn]
    C --> D[Xác định dữ liệu, đối tượng, thời gian, bên nhận]
    D --> E[Privacy/security/legal đánh giá mục đích và tác động]
    E --> F[Khắc phục tại nguồn, queue, log, vendor]
    F --> G[Đánh giá dữ liệu đã thu và nghĩa vụ liên quan]
    G --> H[Kiểm thử regression nhiều tầng]
    H --> I[Đóng gap kèm bằng chứng và update policy/notice nếu cần]
~~~

### 38.2. Chặn sớm nhưng không phá chứng cứ

Khi phát hiện SDK gửi dữ liệu nhạy cảm ngoài phạm vi, có thể cần **tắt hoặc hạn chế luồng ngay** theo quy trình ứng phó. Đồng thời giữ các bằng chứng cần thiết một cách an toàn cho điều tra. Không xóa indiscriminately dữ liệu thuộc nghĩa vụ giữ/hồ sơ sự cố mà chưa đánh giá.

### 38.3. Kiểm tra dữ liệu đã đến bên nhận

Rollback code ngăn **thu mới**, không lấy lại bản sao đã gửi. Cần xem vendor/processor, dữ liệu trong log, queue, backup và các bên liên quan; có thể phải yêu cầu hạn chế/xóa theo điều kiện pháp lý và hợp đồng.

### 38.4. Nghĩa vụ thông báo

Một hoạt động thu/chia sẻ ngoài phạm vi có thể dẫn tới nhiều nghĩa vụ pháp lý khác nhau, và nếu là sự cố vi phạm dữ liệu cá nhân thì phải đánh giá nghĩa vụ thông báo theo luật áp dụng. Không tự kết luận **mỗi failed collection test đều là personal data breach**, cũng không bỏ qua rủi ro chỉ vì không có tấn công mạng.

## 39. Quyền của chủ thể dữ liệu và vòng đời dữ liệu đã thu

Kiểm thử thu thực tế hỗ trợ:

- Minh bạch: thông báo đúng loại dữ liệu và bên nhận.
- Quyền truy cập: tìm dữ liệu ở những nguồn thực đã tiếp nhận.
- Quyền chỉnh sửa: nhận biết dữ liệu dẫn xuất hoặc hồ sơ gắn sai.
- Quyền xóa/hạn chế: biết nơi thực thi và ngoại lệ phù hợp.
- Rút đồng ý/phản đối: kiểm tra **dừng những luồng tương ứng**.
- Data portability trong điều kiện áp dụng: xác định dữ liệu thực liên quan.
- Data security: ngăn log, export và cache chứa dữ liệu thừa.

### 39.1. Thu ít hơn giảm gánh nặng thực hiện quyền

Nếu không thu full clickstream hoặc không gửi dữ liệu cho nhiều vendor, hệ thống có ít nơi phải điều phối truy cập/xóa hơn. Tuy nhiên, **không thu quá ít định danh cần thiết** tới mức không thể tìm đúng hồ sơ hoặc bảo vệ quyền; thiết kế phải cân bằng với mục đích và nghĩa vụ thực tế.

### 39.2. Retention không thay thế quyết định có nên thu

Một event được xóa sau một ngày vẫn có thể là **thu thừa** nếu không có mục đích/căn cứ/điều kiện phù hợp. Ngược lại, event cần cho chức năng có thể cần lịch lưu riêng. Test phải đánh giá **thu tại nguồn** và **vòng đời sau thu** như hai lớp liên quan.

### 39.3. Truy vết dữ liệu suy diễn

Một mô hình có thể tạo điểm/nhãn từ event đã thu. Những dữ liệu đầu ra có thể cần được đưa vào inventory và quy trình quyền theo luật; kiểm thử không dừng ở raw events.

## 40. Tổ chức trách nhiệm và SoD trong kiểm thử dữ liệu

| Vai trò | Trách nhiệm gợi ý |
| --- | --- |
| **Product owner** | Nêu mục đích, output và mức dữ liệu cần |
| **Data owner** | Duyệt trường, nguồn, bên nhận và lịch lưu trong thẩm quyền |
| **Privacy/legal/DPO phù hợp** | Đánh giá nghĩa vụ, điều kiện, transparency và rủi ro |
| **Frontend/mobile engineer** | Kiểm soát SDK, UI, sensor, client buffer |
| **Backend/data engineer** | Schema ingress, enrichment, queue, warehouse và job |
| **Security/IAM** | Quyền, tenant, audit và kỹ thuật bảo vệ |
| **QA/test engineer** | Thiết kế test, thu evidence an toàn, regression |
| **Vendor/processor owner** | Kiểm tra cấu hình, hợp đồng và dữ liệu bên nhận |
| **Compliance/audit** | Kiểm tra độc lập hiệu lực control theo phân công |
| **Incident owner** | Điều phối khắc phục khi có sai lệch đáng kể |

### 40.1. Không để developer tự tuyên bố “PASS toàn bộ privacy” khi chỉ test module mình

Một kỹ sư có thể cung cấp bằng chứng API không thu field bị cấm, nhưng **SDK, warehouse, vendor hoặc notice** cần nhóm tương ứng kiểm chứng. Với luồng có rủi ro cao, cần review độc lập theo chính sách.

### 40.2. Không buộc mọi test nhỏ phải qua nhiều tầng thủ công

Một regression test về schema có thể tự động chạy mỗi PR. Vai trò con người tập trung vào **đánh giá nhu cầu/mục đích, thay đổi rủi ro, ngoại lệ và quyết định phát hành**.

## 41. PIA/DPIA: khi nào kết quả kiểm thử cần được đưa vào đánh giá rủi ro?

Dữ liệu thực tế thu khác thiết kế có thể làm đổi giả định của **Privacy Impact Assessment (PIA)** hoặc, khi điều kiện luật yêu cầu, **Data Protection Impact Assessment (DPIA)**.

### 41.1. Các dấu hiệu cần tăng mức đánh giá

- Thu/chia sẻ dữ liệu nhạy cảm chưa được xem xét.
- Liên quan trẻ em hoặc người dễ bị tổn thương.
- Theo dõi hành vi liên tục, diện rộng hoặc nhiều thiết bị.
- Thu vị trí chính xác ngoài mục đích.
- Có liên kết dữ liệu xuyên nguồn hoặc tạo nhãn suy diễn.
- Vendor nhận dữ liệu ngoài phạm vi đã duyệt.
- Dữ liệu được giữ ở queue/log dài hơn đáng kể.
- Hệ thống dùng dữ liệu cho AI/decision có ảnh hưởng đáng kể.
- Hoạt động đã xảy ra ở quy mô lớn.
- Không có khả năng tìm/xóa dữ liệu khỏi một số bản sao.

### 41.2. Viết kịch bản tổn hại

**Không đủ:** “SDK thu sai trường email.”

**Tốt hơn:** “SDK phân tích đã gửi email và nội dung bài học nhạy cảm cho nhà cung cấp ngoài mục đích được đánh giá. Bên nhận có thể liên kết hoạt động học với tài khoản cá nhân, tạo rủi ro tiết lộ sở thích/hoàn cảnh riêng tư và sử dụng thứ cấp.”

Rủi ro cần đánh giá theo **người bị ảnh hưởng, loại dữ liệu, bên nhận, khả năng truy cập/dùng lại, thời gian, khả năng thu hồi và hậu quả**.

### 41.3. Test pass không loại bỏ nhu cầu DPIA

Một hệ thống thu đúng theo thiết kế nhưng thiết kế vốn chứa **theo dõi quy mô lớn hoặc suy diễn đặc điểm nhạy cảm** vẫn có thể cần đánh giá tác động. Kiểm thử kỹ thuật hỗ trợ DPIA, không thay đánh giá tính cần thiết và tương xứng.

## 42. Case study: nền tảng LearnCloud phát hiện thu nhiều hơn công bố

### 42.1. Bối cảnh giả định

Nền tảng **LearnCloud** có web và mobile, phục vụ ba trường học. Các chức năng chính: đăng nhập, lưu tiến độ video, hỗ trợ học tập, gửi bản tin tùy chọn, đề xuất bài và thống kê hiệu quả.

Thông báo hiện mô tả:

- Tài khoản: email và tên hiển thị.
- Tiến độ: bài và checkpoint.
- Analytics tùy chọn: sự kiện hoàn thành bài ở mức cần thiết.
- Hỗ trợ: nội dung do người học chủ động gửi.
- Không yêu cầu GPS để học bài.
- Không chia sẻ dữ liệu hỗ trợ riêng cho marketing.

Đội QA kiểm thử trên ba trạng thái: chưa chọn analytics, chấp thuận và rút lại.

### 42.2. Những phát hiện giả định

| ID | Phát hiện | Vì sao đáng chú ý |
| --- | --- | --- |
| F-01 | SDK gửi pageview khi mới mở trang, trước lựa chọn | Có thể ngoài trạng thái cho phép của mục đích tùy chọn |
| F-02 | Event lesson_completed kèm email và full URL | Thu vượt contract, URL có thể nhạy cảm |
| F-03 | Mobile ghi GPS chính xác khi chỉ mở trang khóa học | Không có mục đích cần vị trí ở hành vi này |
| F-04 | Chọn “rút” nhưng 12 event offline vẫn được gửi | Retry không kiểm tra lại trạng thái |
| F-05 | A logout, B login; event cuối của A gắn user ID B | Sai hồ sơ, rủi ro phân biệt và lộ thông tin |
| F-06 | Backend log toàn bộ request body support form | Bản sao nội dung riêng tư ngoài điểm lưu chính |
| F-07 | Crash SDK tự upload một số trường nhập form | Đường thu tự động dễ bị bỏ sót |
| F-08 | Kho warehouse còn raw events không có lịch retention | Tăng vòng đời dữ liệu và gánh nặng quyền |
| F-09 | Vendor nhận visitor ID liên kết nhiều phiên | Có nguy cơ profiling vượt kỳ vọng |
| F-10 | API DSAR chỉ xuất dữ liệu account/progress, không liệt kê analytics | Inventory chưa đủ, khó thực hiện quyền |

### 42.3. Chuỗi điều tra

~~~mermaid
flowchart TD
    A[Contract và notice] --> B[Test web/mobile với tài khoản giả]
    B --> C[Capture network + local storage]
    C --> D[Backend collector/queue/log verification]
    D --> E[Vendor test workspace và warehouse]
    E --> F[So sánh mục đích/trường/trạng thái/recipient]
    F --> G[Risk triage và owner]
    G --> H[Fix tại nguồn + xử lý dữ liệu đã thu]
    H --> I[Retest E2E + monitoring]
~~~

### 42.4. Hướng khắc phục

**F-01:** Thay trình tự SDK init; chỉ cho hoạt động cần điều kiện khi trạng thái đủ. Test trang mới, refresh, app launch.

**F-02:** Bỏ email và URL đầy đủ khỏi contract, kiểm tra event producer/collector, log và vendor.

**F-03:** Ngắt sensor ngoài tính năng tìm trung tâm; cho người học nhập khu vực hoặc chỉ dùng vị trí theo yêu cầu phù hợp.

**F-04:** Định nghĩa rõ xử lý event trước/sau withdrawal theo luật; kiểm tra trạng thái tại queue/replay và không gửi event ngoài điều kiện.

**F-05:** Khóa subject và session binding; xử lý event cũ, kiểm thử account switch và tenant.

**F-06:** Thay log contract; không ghi raw support form, thiết lập quyền và retention phù hợp, đánh giá bản ghi đã có.

**F-07:** Cấu hình crash reporting để loại nội dung form, test các đường lỗi và trạng thái.

**F-08:** Lập retention register, TTL/purge cho warehouse, queue, export và backup tương ứng.

**F-09:** Đánh giá mục đích, khả năng liên kết, vai trò nhà cung cấp, giới hạn ID và thông báo.

**F-10:** Cập nhật inventory và DSAR adapters theo nguồn thực; kiểm tra quyền, ngoại lệ và khả năng phản hồi an toàn.

### 42.5. Phát hành lại có điều kiện gì?

- Các field/luồng bị cấm không còn xuất hiện trong test đa tầng theo contract đã duyệt.
- Không có đường SDK ngoài điều kiện trong các trạng thái quan trọng.
- Offline replay và account switch đạt kiểm thử.
- Backend, warehouse và vendor được xem trong phạm vi kiểm chứng.
- Bản sao đã thu ngoài phạm vi được đánh giá xử lý.
- Các quyết định pháp lý/minh bạch/PIA/DPIA khi liên quan được cập nhật.
- Có owner, evidence, monitoring và trigger đánh giá lại.

Không chỉ đổi dòng privacy notice rồi gọi mọi phát hiện là “đã xử lý”.

## 43. Case phụ: trình duyệt không thấy request, nhưng server vẫn thu

Một nhóm kiểm thử kết luận tính năng gợi ý không gửi dữ liệu cho bên thứ ba vì **Network tab chỉ thấy request tới API nội bộ**. Tuy nhiên backend gọi một vendor AI với toàn bộ lịch sử chat để tạo gợi ý.

### 43.1. Điều gì đã bị bỏ sót?

- Server-to-server egress.
- Dữ liệu enrichment từ backend/warehouse.
- Bên nhận và mục đích nhà cung cấp.
- Log/prompt retention.
- Dữ liệu suy diễn được tạo và lưu lại.

### 43.2. Cách sửa test plan

Bổ sung **backend connector tests, egress metadata, payload inspection với dữ liệu giả, vendor test workspace, model/prompt logs và data-flow verification**. Không tự tuyên bố “không gửi ra ngoài” chỉ từ một lớp quan sát.

## 44. Case phụ: không thấy PII vì đã đổi thành hash

Một SDK gửi event với trường **hashed_email** và **device_id**, được dùng để nối hoạt động qua nhiều ứng dụng.

### 44.1. Sai lầm dễ gặp

Một báo cáo viết “không có email dạng rõ, nên event đã vô danh”. Điều này bỏ qua khả năng **đối chiếu hash, liên kết qua ID thiết bị và dữ liệu bên nhận có sẵn**.

### 44.2. Bài kiểm tra đúng hơn

- Có cần liên kết theo người cho mục đích này không?
- Hash có cố định, có thể so khớp giữa nhiều tập không?
- Bên nhận có thông tin bổ trợ nào?
- Có cách tổng hợp hoặc ID ngắn hạn theo mục đích không?
- Có điều kiện/căn cứ và giới hạn người nhận không?
- Dữ liệu được giữ và dùng lại bao lâu?

Kết quả có thể là **dữ liệu cá nhân được giả danh**, không phải dữ liệu đã ẩn danh hiệu quả. Kiểm thử phải phân loại theo thực chất.

## 45. Checklist kiểm thử dữ liệu được thu thập thực tế

### A. Chuẩn bị phạm vi

- [ ] Mục đích và data contract đã được đánh giá/phê duyệt.
- [ ] Có danh sách trường được phép và trường cần cấm.
- [ ] Có mô tả precision, tần suất, thời lượng và đối tượng.
- [ ] Có map web, mobile, API, SDK, log, queue, warehouse và vendor.
- [ ] Có trạng thái consent/choice và các điều kiện pháp lý liên quan.
- [ ] Có tài khoản, dữ liệu và endpoint thử an toàn.
- [ ] Có owner và quyền quan sát hệ thống được phê duyệt.

### B. Thu thập thực tế

- [ ] Đã kiểm tra first load trước mọi thao tác.
- [ ] Đã kiểm tra form trước Submit, autosave và error path.
- [ ] Đã xem request query, headers, body, cookies và referrer.
- [ ] Đã kiểm tra pixel/beacon/WebSocket/iframe và SDK direct-to-vendor.
- [ ] Đã kiểm tra local storage, IndexedDB, service worker/queue.
- [ ] Đã kiểm tra mobile background/offline/relaunch.
- [ ] Đã kiểm tra backend ingress và server-to-server egress.
- [ ] Đã kiểm tra enrichment, log, metric, trace và crash reports.
- [ ] Đã xem data warehouse, export, backup và processor ở phạm vi cần.
- [ ] Đã kiểm tra dữ liệu dẫn xuất, AI prompt/output nếu tính năng có.

### C. State và negative testing

- [ ] Unknown/denied/granted/partial/withdrawn/re-granted được thử khi phù hợp.
- [ ] Đã thử chuyển trạng thái giữa online/offline.
- [ ] Đã thử logout/login người khác và multi-tenant.
- [ ] Đã thử trường ngoài schema.
- [ ] Đã thử phiên lỗi, app crash và job retry.
- [ ] Đã thử thiết bị/SDK update, feature flag và ngữ cảnh mới.
- [ ] Đã so sánh số event/tần suất với nhu cầu chức năng.
- [ ] Đã kiểm tra dữ liệu nhạy cảm và người thứ ba theo rủi ro.

### D. Đối chiếu và bằng chứng

- [ ] PASS/FAIL gắn với contract version và môi trường.
- [ ] Bằng chứng thể hiện điểm quan sát và giới hạn.
- [ ] Không đưa token, session cookie hoặc raw PII vào evidence.
- [ ] Sai lệch có owner, mức tác động và kế hoạch khắc phục.
- [ ] Đã kiểm tra dữ liệu đã gửi sang vendor và bản sao khi có sự cố.
- [ ] Đã retest cả client–server–vendor với luồng liên quan.
- [ ] Đã cập nhật data inventory và notice khi cần theo luật.
- [ ] Có CI regression, runtime monitoring và trigger thay đổi.
- [ ] Có retention cho evidence và dữ liệu thử.
- [ ] Đã sàng lọc PIA/DPIA hoặc quy trình incident khi rủi ro tăng.

## 46. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Form không có trường đó nên hệ thống không thu.” | SDK, headers, telemetry, log và backend có thể tự tạo/nhận dữ liệu. |
| “Không thấy trong Network là không gửi.” | Server-to-server, background, queue và đường khác có thể ngoài quan sát. |
| “Cập nhật privacy notice là đủ.” | Hành vi thực phải có mục đích, điều kiện và kiểm soát phù hợp. |
| “Bên thứ ba chỉ nhận những field tôi tự truyền.” | IP, user agent và SDK auto-enrichment cũng cần xem. |
| “Không có email dạng rõ là đã vô danh.” | Hash/ID thiết bị vẫn có thể liên kết và tái nhận dạng. |
| “Một request bằng một event.” | Request có thể batch nhiều event. |
| “Mạng offline nghĩa là không thu.” | App có thể ghi cục bộ rồi replay. |
| “Tắt SDK ở UI nghĩa là không còn dữ liệu.” | Queue, background hoặc session replay có thể tiếp tục. |
| “Collector drop là chưa từng thu.” | Dữ liệu có thể đã đi qua client, gateway hoặc proxy và bị log. |
| “Test staging pass thì production chắc chắn pass.” | Feature flag, SDK, vendor và infra configs có thể khác. |
| “Dữ liệu giả thì khỏi bảo vệ evidence.” | Capture vẫn có thể chứa token/metadata thật của môi trường. |
| “Dùng DLP regex đã bảo đảm không có PII.” | DLP không nhận mọi dạng suy diễn, free text và định danh gián tiếp. |
| “Thu ít field là đủ tối thiểu.” | Cần xét tần suất, precision, thời lượng, linkage và bên nhận. |
| “Cookie bị xóa là đã rút đồng ý.” | Phải xem hành vi xử lý, SDK và queue trong từng purpose. |
| “Mọi cookie trước consent là vi phạm.” | Phụ thuộc mục đích, điều kiện và luật áp dụng. |
| “Mọi request tới bên ngoài là vi phạm.” | Cần phân loại mục đích, bên nhận, dữ liệu và điều kiện. |
| “Data warehouse không thuộc kiểm thử thu.” | Nó có thể nhận, kết hợp và giữ dữ liệu từ các luồng thu. |
| “Chỉ cần test happy path.” | Nhiều lỗi xảy ra ở retry, logout, exception và trạng thái rút. |
| “Test pass là DPIA không cần.” | Tính cần thiết, tác động và nghĩa vụ DPIA phải đánh giá riêng. |
| “Rollback đã xử lý dữ liệu gửi nhầm.” | Bản sao và vendor có thể vẫn giữ dữ liệu đã được chuyển. |
| “Không thấy lỗi khi người dùng A dùng app là đủ.” | Có thể phát sinh trộn ID/tenant khi chuyển tài khoản hoặc offline. |
| “Xóa sau một ngày biện minh được mọi thu thập.” | Tính cần thiết và điều kiện xử lý phải có ngay khi thu. |

## 47. Câu hỏi tự kiểm tra

**Câu 1.** Một trang không có biểu mẫu nhập ngày sinh nhưng analytics SDK gửi ngày sinh từ một data layer. Có phải dữ liệu vẫn được thu không?

**Gợi ý:** Có thể có. Cần xem payload, data layer, nơi SDK nhận giá trị và bên nhận; form không phải điểm thu duy nhất.

**Câu 2.** Vì sao cần chụp network từ trước khi trang hoàn tất tải?

**Gợi ý:** Nhiều SDK tạo visitor ID, pageview hoặc cookie ở giai đoạn khởi tạo.

**Câu 3.** Có thể kết luận không có luồng dữ liệu server-to-server nếu trình duyệt không thấy request sang vendor không?

**Gợi ý:** Không. Cần kiểm tra backend egress, connector, queue và vendor ingress.

**Câu 4.** Khi người dùng từ chối analytics, vì sao hệ thống vẫn có thể gửi log bảo mật?

**Gợi ý:** Log bảo mật có thể thuộc mục đích/căn cứ và giới hạn riêng; test theo từng purpose, không gộp tất cả thành tracking tùy chọn.

**Câu 5.** Nếu thu GPS mỗi giây rồi upload mỗi mười phút, tần suất thu có phải là mười phút một lần không?

**Gợi ý:** Không. Transmission frequency khác collection frequency.

**Câu 6.** Một field hashed_email có luôn là dữ liệu vô danh không?

**Gợi ý:** Không. Cần xem khả năng đối chiếu/liên kết và dữ liệu bổ trợ.

**Câu 7.** Một request có field nhạy cảm bị API gateway loại bỏ nhưng gateway log lưu request đầy đủ. Test có thể PASS không?

**Gợi ý:** Không nên PASS toàn bộ; một bản sao thừa vẫn đã được thu và log.

**Câu 8.** Tại sao phải kiểm tra trạng thái rút đồng ý khi đang offline?

**Gợi ý:** Event có thể được lưu rồi replay khi kết nối lại, vượt điều kiện xử lý tương lai.

**Câu 9.** Tại sao chỉ kiểm tra tên event không đủ?

**Gợi ý:** Properties, headers, query, metadata, tần suất, người nhận và dữ liệu dẫn xuất cũng quan trọng.

**Câu 10.** Một event thu đúng field và đúng thời điểm nhưng gắn nhầm tenant. Có phải dữ liệu được thu đúng không?

**Gợi ý:** Không. Subject/tenant binding là một phần ranh giới xử lý; có thể tạo hồ sơ và chia sẻ sai.

**Câu 11.** DLP scan trả về không tìm thấy email. Có thể tuyên bố “không có dữ liệu cá nhân” không?

**Gợi ý:** Không. ID gián tiếp, thiết bị, hành vi và suy diễn có thể là dữ liệu cá nhân; scan có giới hạn.

**Câu 12.** Vì sao evidence phải ghi build và contract version?

**Gợi ý:** Test pass trên một cấu hình không chứng minh release hoặc SDK version khác có cùng hành vi.

**Câu 13.** Một bản test có payload marker giả nhưng file HAR lại chứa cookie session thật. Có thể gửi file HAR vào nhóm chat rộng không?

**Gợi ý:** Không. Cần bảo vệ, giảm nhạy cảm và kiểm tra bằng chứng trước chia sẻ.

**Câu 14.** Khi phát hiện vendor đã nhận dữ liệu ngoài contract, chỉ rollback ứng dụng có đủ không?

**Gợi ý:** Không. Phải kiểm tra dữ liệu đã gửi, bản sao, nghĩa vụ bên nhận và điều kiện khắc phục/thông báo.

**Câu 15.** Mục đích lưu checkpoint cần một số timestamp chính xác. Có thể xóa mọi timestamp để đạt minimization không?

**Gợi ý:** Không nên giảm mù quáng. Cần lượng dữ liệu tối thiểu đáp ứng đồng bộ/khôi phục hợp lệ, với độ chính xác và retention được biện minh.

## 48. Bài tập thực hành: kiểm tra luồng thu của nền tảng EduTrace

**Bối cảnh giả định:** **EduTrace** là nền tảng học tập có web, iOS và Android. Một người học có thể tạo tài khoản, xem video, làm bài, chat hỗ trợ, xin chứng chỉ và dùng gợi ý AI. Tính năng thống kê tùy chọn tích hợp SDK của đối tác. Hệ thống dùng API gateway, queue, warehouse, error tracking, email provider và backup.

Nhóm sản phẩm công bố trong tài liệu kỹ thuật:

- Tài khoản chỉ thu email và nickname.
- Tiến độ chỉ lưu bài, checkpoint và thời gian cần thiết.
- Analytics tùy chọn không phát event khi chưa đủ điều kiện.
- Không dùng GPS cho chức năng học cơ bản.
- Chat hỗ trợ không tự đẩy nội dung tới marketing.
- Nhà cung cấp AI chỉ nhận đoạn context cần thiết.
- Không log password, token và toàn bộ văn bản riêng tư.
- Dữ liệu có retention và quyền truy cập/xóa theo luật.

Qua kiểm tra sơ bộ, các nhóm nghi ngờ:

- Web tạo visitor ID từ lần tải trang đầu.
- Mobile tự gửi session events qua SDK sau khi app đóng.
- Queue replay event đã tạo trước khi rút lựa chọn.
- Một API nhận full user object rồi bỏ field ở service.
- Gateway log query có email.
- Vendor AI nhận toàn bộ lịch sử chat.
- Event progress được ghi mỗi giây thay vì theo checkpoint.
- Một báo cáo analytics kết hợp ID thiết bị với vị trí khu vực.
- Người học A logout nhưng offline event còn chờ khi B đăng nhập.
- Warehouse không có quyền và lịch retention đầy đủ.

### Nhiệm vụ

1. **Dựng inventory:** Liệt kê nguồn, field, chủ thể, mục đích, bên nhận, log, queue, storage và bản sao.
2. **Viết approved contract:** Chọn hai luồng, ví dụ lưu tiến độ và analytics tùy chọn; mô tả trường, trigger, precision, frequency, destination và state.
3. **Vẽ data flow:** Thể hiện cả direct-to-vendor và server-to-server.
4. **Lập test matrix:** Tối thiểu 15 kịch bản gồm first load, form chưa submit, denied/granted/withdrawn, offline, app background, crash và logout/login.
5. **Tạo dữ liệu thử:** Tài khoản, tenant và marker giả lập, không có dữ liệu người thật.
6. **Chọn điểm quan sát:** Browser Network, storage, mobile test instrumentation, gateway, queue, warehouse, vendor test workspace.
7. **Kiểm tra headers và URL:** Phát hiện query/referrer/token bị gửi hoặc log ngoài phạm vi.
8. **Kiểm tra tần suất:** Đo sự kiện progress trong một phiên giả lập, so với mức đã được sản phẩm đánh giá.
9. **Kiểm tra identity:** Chứng minh event A không bị ghi dưới tài khoản B và không vượt tenant.
10. **Kiểm tra consent:** Mô tả kết quả mong đợi trong từng trạng thái và cách queue xử lý.
11. **Kiểm tra AI:** So sánh context cần thiết và prompt thực, bao gồm metadata/log/vendor.
12. **Viết negative tests:** Gửi field bị cấm, đổi ID, đổi destination, thiếu trạng thái hoặc event trễ.
13. **Đối chiếu approved–expected–observed:** Lập bảng sai lệch có ID, impact và owner.
14. **Đánh giá rủi ro:** Mô tả tối thiểu năm tổn hại đối với người học, không chỉ số byte.
15. **Đề xuất khắc phục:** Chặn tại nguồn, sửa SDK, queue gate, log contract, vendor payload, retention.
16. **Thiết kế CI/CD:** Những thay đổi nào kích hoạt contract check và privacy review.
17. **Thiết kế monitoring:** Tối thiểu tám chỉ số gắn control ID, không tạo tracking mới quá mức.
18. **Bằng chứng:** Soạn report PASS/FAIL có build, environment, state, điểm quan sát và giới hạn.
19. **Quản trị:** Phân vai product, privacy/legal, engineering, QA, security và vendor owner.
20. **Go/no-go:** Nêu trường hợp không phát hành dù những test chức năng đều PASS.

### Tiêu chí đạt

Bài làm phải chứng minh **dữ liệu nào thực tế được thu, từ nguồn nào, khi nào, được gửi tới đâu và trong điều kiện nào**, với bằng chứng kiểm thử an toàn. Kết luận **không được dựa duy nhất vào UI, privacy notice, cấu hình SDK hoặc Network tab**. Những sai lệch phải dẫn tới hành động ở đúng nơi phát sinh, xử lý những bản sao đã có và test lại. Phương án tốt ưu tiên **không thu dữ liệu không cần thiết ngay từ đầu** thay vì chỉ lọc hoặc xóa sau.

## 49. Ghi nhớ

**Kiểm thử dữ liệu được thu thập thực tế** là bước biến Privacy by Design và chính sách quyền riêng tư thành bằng chứng quan sát được. Cần so sánh **điều được phép, điều được thiết kế và điều đã xảy ra**, từ form và SDK tới network, backend, log, queue, warehouse, AI và nhà cung cấp. Phải kiểm tra cả **nội dung, định danh, độ chính xác, tần suất, thời lượng, trạng thái lựa chọn, bên nhận và các bản sao**.

Một bài kiểm thử đạt yêu cầu luôn chỉ rõ **phạm vi quan sát, PASS/FAIL, giới hạn kết luận, bản build, contract, bằng chứng an toàn và người chịu trách nhiệm**. Khi phát hiện dữ liệu thừa, cần ngăn tại nguồn, đánh giá tổn hại và dữ liệu đã gửi, khắc phục đúng các đường và kiểm thử lại. **Điều quan trọng không phải hệ thống nói rằng mình chỉ thu dữ liệu cần thiết, mà là tổ chức chứng minh được hệ thống thực sự làm như vậy trong các tình huống đã được kiểm chứng.**
