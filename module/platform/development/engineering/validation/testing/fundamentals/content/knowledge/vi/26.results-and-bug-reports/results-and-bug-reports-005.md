# Ghi nhận bước tái hiện, dữ liệu, phiên bản và môi trường

Một người kiểm thử báo rằng chức năng nộp bài đôi lúc tạo hai bản ghi cho cùng một học viên. Nhà phát triển thử lại trên máy của mình nhưng chỉ thấy một bản ghi. Báo cáo ban đầu ghi “nộp bài bị lỗi”, kèm ảnh chụp màn hình trang thành công. Không có request ID, dữ liệu học viên, thời điểm xảy ra, build, môi trường, thao tác cụ thể hoặc kết quả mong đợi. Nhóm không biết cần bắt đầu điều tra từ đâu; có thể lỗi nằm ở thao tác retry, dữ liệu cũ, phiên bản triển khai, môi trường nhiều worker hoặc một điều kiện đồng thời chưa được tái hiện.

Một defect report có giá trị phải giúp người nhận hiểu **điều gì đã xảy ra, điều gì đáng lẽ phải xảy ra, cách tái hiện, điều kiện đã dùng và bằng chứng hỗ trợ**. Trong đó, bước tái hiện, dữ liệu, phiên bản và môi trường là những thông tin nền tảng. Thiếu một trong các yếu tố này, kết quả kiểm tra có thể không lặp lại được hoặc bị hiểu sai.

**Defect report** là bản ghi có cấu trúc mô tả một sai lệch được phát hiện trong sản phẩm hoặc quy trình. Báo cáo tốt không cần người viết đoán nguyên nhân kỹ thuật. Nó cần trình bày sự kiện đủ rõ để người khác tái hiện, xác nhận, phân loại và điều tra. Báo cáo cũng cần bảo vệ dữ liệu nhạy cảm, giữ nguyên evidence và phân biệt quan sát thực tế với giả thuyết.

Bài học thuộc chương **Kết quả và báo lỗi** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này hướng dẫn cách ghi nhận bước tái hiện, dữ liệu, phiên bản và môi trường để báo cáo có thể tái hiện, kiểm chứng và chuyển giao hiệu quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích và giá trị của defect report.
2. Phân biệt symptom, actual result, expected result, defect và giả thuyết nguyên nhân.
3. Viết tiêu đề và mô tả ngắn gọn, có thể tìm kiếm.
4. Ghi các bước tái hiện tuần tự, chính xác và đủ điều kiện ban đầu.
5. Mô tả test data, tài khoản/role, trạng thái dữ liệu và cách chuẩn bị fixture.
6. Ghi nhận build, commit, artifact, phiên bản ứng dụng và dependency liên quan.
7. Mô tả môi trường, cấu hình, thiết bị, trình duyệt, network và điều kiện thực thi.
8. Thu thập screenshot, video, log, trace, request/response và file evidence an toàn.
9. Ghi mức độ tái hiện, tần suất, phạm vi ảnh hưởng và điều kiện khiến lỗi xuất hiện.
10. Phân biệt severity với priority và hỗ trợ triage bằng bằng chứng.
11. Xử lý lỗi không tái hiện được, lỗi trùng, lỗi intermittent và báo cáo thiếu thông tin.
12. Theo dõi vòng đời defect và xác minh bản sửa bằng regression/retest phù hợp.

## 1. Vì sao cần defect report có cấu trúc?

Defect report là cầu nối giữa người phát hiện và người chịu trách nhiệm xác minh, sửa chữa hoặc ra quyết định. Báo cáo tốt giúp:

- Tái hiện hiện tượng trong điều kiện gần với lúc phát hiện.
- Xác định build và môi trường có liên quan.
- Hiểu mức độ ảnh hưởng đến người dùng hoặc dữ liệu.
- Phân biệt product defect với test setup/environment issue.
- Tránh điều tra lặp lại cùng một hiện tượng.
- Kiểm tra bản sửa có giải quyết đúng vấn đề không.
- Tạo evidence cho release decision và quản lý rủi ro.

### 1.1. Báo lỗi không chỉ là thông báo “có lỗi”

Một thông báo như “API hỏng”, “màn hình sai” hoặc “không hoạt động” không đủ để người khác kiểm tra. Báo cáo cần mô tả một quan sát cụ thể:

- Hành động nào đã thực hiện?
- Với dữ liệu và trạng thái nào?
- Trên phiên bản và môi trường nào?
- Kết quả thực tế là gì?
- Kết quả mong đợi dựa trên yêu cầu nào?
- Có thể tái hiện bao nhiêu lần?
- Evidence nào xác nhận hiện tượng?

### 1.2. Báo cáo tốt không phải báo cáo dài nhất

Mục tiêu là đủ thông tin để người khác tái hiện và phân loại, không phải chép toàn bộ lịch sử thao tác hoặc mọi log của hệ thống. Hãy ưu tiên thông tin có liên quan trực tiếp, đặt dữ liệu chi tiết trong artifact đính kèm khi cần và ghi rõ nơi lấy evidence.

### 1.3. Tách sự kiện khỏi suy đoán

Ví dụ:

- **Quan sát:** Sau lần retry thứ hai, database có hai registration cùng student_id và class_id.
- **Giả thuyết:** Idempotency key có thể không được kiểm tra trong nhánh retry.

Quan sát là điều đã được evidence hỗ trợ. Giả thuyết là hướng điều tra, cần được xác minh. Không viết giả thuyết thành nguyên nhân đã kết luận nếu chưa có bằng chứng.

## 2. Các khái niệm trong một báo cáo lỗi

### 2.1. Symptom – biểu hiện

Symptom là hiện tượng có thể quan sát được, ví dụ:

- Trang hiển thị thông báo lỗi.
- API trả status ngoài expected.
- Bản ghi bị thiếu hoặc trùng.
- Kết quả tính toán sai.
- Job không chạy hoặc chạy hai lần.
- Người dùng không được phép vẫn xem được dữ liệu.

Symptom không nhất thiết chỉ ra root cause. Một symptom có thể do nhiều nguyên nhân khác nhau.

### 2.2. Actual result – kết quả thực tế

Actual result ghi chính xác điều đã quan sát:

- Giá trị, trạng thái hoặc response thực tế.
- Mã lỗi và message.
- Số lượng bản ghi.
- Thời gian hoặc duration.
- Nội dung hiển thị.
- Side effect đã hoặc chưa xảy ra.

Tránh các từ mơ hồ như “sai”, “chậm”, “lúc được lúc không” nếu không có số liệu hoặc ví dụ cụ thể.

### 2.3. Expected result – kết quả mong đợi

Expected result phải dựa trên requirement, acceptance criteria, API contract, business rule hoặc test oracle. Nêu điều kiện cần đạt và điều không được xảy ra.

Ví dụ:

- Expected: một registration CONFIRMED cho một cặp student/class.
- Actual: hai registration CONFIRMED cho cùng cặp đó sau retry.

Nếu expected chưa rõ vì tài liệu mâu thuẫn hoặc requirement chưa định nghĩa, ghi rõ điểm chưa xác định và yêu cầu làm rõ. Không tự đặt expected theo cảm nhận.

### 2.4. Defect – sai lệch trong sản phẩm

Defect là vấn đề trong work product có thể dẫn tới hành vi không đáp ứng yêu cầu. Một test failure là tín hiệu cần điều tra; nó có thể xuất phát từ defect, dữ liệu sai, môi trường, test script hoặc expected không đúng.

Vì vậy, defect report nên lưu evidence đủ để nhóm phân loại:

- Product defect.
- Test script/test data issue.
- Environment/configuration issue.
- Requirement ambiguity.
- Known behavior/by design.
- Inconclusive, cần thêm thông tin.

### 2.5. Root cause – nguyên nhân gốc

Root cause là nguyên nhân được xác định sau điều tra. Người phát hiện không bắt buộc phải tìm ra root cause trước khi mở báo cáo. Báo cáo ban đầu nên tập trung vào symptom, điều kiện, actual/expected và evidence.

## 3. Cấu trúc cơ bản của defect report

Một báo cáo có thể gồm các trường sau. Công cụ quản lý lỗi của tổ chức có thể đặt tên khác, nhưng thông tin cốt lõi tương tự.

| Trường | Nội dung cần ghi |
| --- | --- |
| ID | Mã báo cáo do hệ thống quản lý cấp |
| Title | Thành phần/hành vi + symptom chính + điều kiện nổi bật |
| Summary | Mô tả ngắn ảnh hưởng và sai lệch |
| Preconditions | Trạng thái ban đầu cần có |
| Steps to reproduce | Các bước tái hiện theo thứ tự |
| Test data | Input, account/role, fixture và trạng thái dữ liệu |
| Expected result | Kết quả dựa trên test basis |
| Actual result | Kết quả quan sát được |
| Reproducibility | Tỷ lệ/lần chạy và điều kiện xuất hiện |
| Build/version | Build, commit, artifact và dependency liên quan |
| Environment | Môi trường, OS, browser/device, config và network |
| Evidence | Screenshot, video, log, trace, request/response |
| Impact | Người dùng, dữ liệu, nghiệp vụ hoặc hệ thống bị ảnh hưởng |
| Severity | Mức nghiêm trọng của hậu quả |
| Priority | Mức ưu tiên xử lý |
| Reporter/owner | Người báo cáo và người/nhóm tiếp nhận |
| Status | Trạng thái trong vòng đời defect |
| Related links | Requirement, test case, incident, duplicate hoặc release |

Không phải báo cáo nào cũng cần mọi trường ở mức chi tiết như nhau. Ví dụ lỗi giao diện có thể cần screenshot và viewport; lỗi API cần request/response đã che dữ liệu nhạy cảm; lỗi race condition cần timestamp, request ID và concurrency setup.

## 4. Viết tiêu đề và phần tóm tắt

### 4.1. Tiêu đề mô tả symptom và điều kiện

Tiêu đề nên giúp người đọc nhận ra vấn đề ngay trong danh sách:

**Công thức gợi ý:**

Thành phần/hành vi + symptom + điều kiện quan trọng.

Ví dụ:

- Tốt: “Nộp bài tạo hai submission khi retry cùng idempotency key”.
- Tốt: “Báo cáo tháng thiếu giao dịch tại ranh giới đầu ngày theo timezone tổ chức”.
- Tốt: “Học viên lớp khác xem được file submission qua URL trực tiếp”.
- Chưa tốt: “Lỗi nộp bài”.
- Chưa tốt: “Bug API”.
- Chưa tốt: “Không chạy”.

### 4.2. Summary trả lời ba câu hỏi

Một summary ngắn nên trả lời:

1. Hành vi nào có vấn đề?
2. Điều kiện nổi bật nào làm hiện tượng xuất hiện?
3. Ảnh hưởng chính là gì?

Ví dụ:

“Khi client gửi lại request tạo registration sau khi response đầu bị timeout, API trả thành công nhưng tạo hai registration CONFIRMED cho cùng học viên và lớp. Điều này có thể làm vượt capacity và ghi nhận số lượng đăng ký sai.”

### 4.3. Không nhồi toàn bộ bước vào tiêu đề

Chi tiết tái hiện thuộc phần Steps. Tiêu đề nên đủ ngắn để tìm kiếm và phân loại. Nếu có nhiều điều kiện, chọn điều kiện phân biệt quan trọng nhất.

## 5. Ghi bước tái hiện (steps to reproduce)

### 5.1. Một bước phải là một hành động rõ

Steps cần được đánh số và viết theo thứ tự thực hiện. Mỗi bước nên nói:

- Ai thực hiện (nếu role quan trọng).
- Thực hiện ở đâu.
- Hành động hoặc request nào.
- Dùng dữ liệu nào.
- Kết quả trung gian cần quan sát (nếu có).

Tránh gộp nhiều thao tác thành một câu dài như “đăng nhập, vào lớp, chọn bài rồi nộp và kiểm tra”. Khi người khác tái hiện, họ cần biết điểm nào có thể làm khác.

### 5.2. Tách preconditions khỏi steps

Preconditions là điều kiện phải tồn tại trước khi bắt đầu:

- User đã được tạo và có role.
- Course đang OPEN.
- Assignment có deadline cụ thể.
- Đơn hàng đang ở trạng thái PENDING.
- Fixture đã được nạp.

Steps mô tả hành động làm phát sinh symptom. Không bắt người đọc suy ra trạng thái ban đầu từ bước giữa quy trình.

### 5.3. Steps cần đủ cụ thể nhưng không phụ thuộc máy cá nhân

Với UI, ghi tên màn hình, menu, control và giá trị nhập; tránh mô tả bằng tọa độ chuột nếu locator hoặc nhãn có thể dùng. Với API, ghi method, path, header cần thiết, body đã loại bỏ secret và cách gửi request. Với CLI, ghi command đã chạy và thư mục làm việc nếu có ý nghĩa.

Không ghi thông tin đăng nhập thật. Dùng account/fixture reference được cấp qua cơ chế an toàn.

### 5.4. Ví dụ steps tốt

**Preconditions:**

- Học viên STU-104 ở trạng thái ACTIVE.
- Lớp CLS-21 đang OPEN và còn ít nhất hai chỗ.
- Chưa có registration CONFIRMED của STU-104 trong CLS-21.
- Client được cấu hình dùng idempotency key theo test fixture.

**Steps:**

1. Đăng nhập bằng test account STU-104.
2. Gửi request đăng ký CLS-21 với idempotency key TEST-REG-104.
3. Tại test proxy, cho phép server xử lý request nhưng chặn response trả về client theo kịch bản đã chuẩn bị.
4. Xác minh client nhận timeout.
5. Gửi lại cùng payload và cùng idempotency key TEST-REG-104.
6. Truy vấn registration của STU-104 trong CLS-21 qua nguồn dữ liệu test được phép.

**Expected:** Có đúng một registration CONFIRMED.

**Actual:** Có hai registration CONFIRMED với hai ID khác nhau.

Steps này chỉ rõ điểm tạo lỗi, dữ liệu và cách kiểm tra kết quả.

### 5.5. Không bỏ qua bước trung gian quan trọng

Nếu lỗi chỉ xảy ra sau khi:

- Refresh trang.
- Đổi role.
- Chờ job nền.
- Retry request.
- Mở tab thứ hai.
- Chạy song song hai request.

hãy ghi rõ hành động và thời điểm đó. Không thể tái hiện một lỗi race hoặc async nếu báo cáo chỉ ghi “bấm đăng ký”.

## 6. Mô tả dữ liệu kiểm thử

Dữ liệu thường là điều kiện quyết định defect có xuất hiện hay không. Báo cáo cần chỉ ra dữ liệu nào đã dùng và trạng thái của nó.

### 6.1. Dữ liệu định danh

Ghi các ID giả hoặc ID test được phép:

- User ID.
- Tenant/class/course ID.
- Order/submission/transaction ID.
- File fixture ID.
- Request/correlation/idempotency ID.

ID giúp người khác truy vấn evidence. Không dùng dữ liệu cá nhân thật nếu dữ liệu giả đủ để tái hiện.

### 6.2. Giá trị đầu vào

Ghi giá trị quan trọng:

- Số lượng, tiền, currency.
- Ngày giờ và timezone.
- File type, size và checksum.
- Role và permission.
- State trước thao tác.
- Header hoặc query parameter liên quan.

Không chỉ ghi “dữ liệu hợp lệ”. Nêu giá trị cụ thể hoặc tham chiếu fixture có version.

### 6.3. Trạng thái ban đầu và quan hệ dữ liệu

Ví dụ, lỗi duplicate registration cần biết:

- Student đã có registration chưa?
- Registration trước ở trạng thái nào?
- Capacity ban đầu bao nhiêu?
- Số chỗ đã sử dụng là bao nhiêu?
- Có request nào khác đang chạy?

Nếu chỉ ghi student ID và class ID, người nhận vẫn không biết điều kiện dữ liệu.

### 6.4. Test data fixture và cách chuẩn bị

Ghi:

- Fixture name/version.
- Seed hoặc script tạo dữ liệu (nếu được phép).
- Namespace/tenant.
- Trạng thái trước khi chạy.
- Cách reset/cleanup.
- Có dùng mock/stub/fake không.

Nếu dữ liệu được chuẩn bị bằng thao tác thủ công, mô tả các bước đó hoặc cung cấp reference tới fixture đã quản lý. Không yêu cầu người nhận dùng chung một database mutable nếu có thể tạo dữ liệu riêng.

### 6.5. Dữ liệu nhạy cảm

Không đưa vào defect report:

- Password, access token, refresh token, cookie.
- Private key, API secret, connection string chứa credential.
- Số thẻ thanh toán hoặc dữ liệu tài chính nhạy cảm thật.
- Hồ sơ cá nhân hoặc nội dung học tập riêng tư không cần thiết.

Thay bằng dữ liệu giả, giá trị đã mask hoặc reference tới kho evidence có kiểm soát quyền. Nếu cần điều tra dữ liệu production, làm theo quy trình bảo mật và quyền truy cập của tổ chức.

## 7. Ghi phiên bản và build

Một defect có thể chỉ xuất hiện trên một build hoặc biến mất sau khi deploy bản mới. Vì vậy, “đang test trên staging” là chưa đủ.

### 7.1. Thông tin phiên bản nên ghi

- Product/application version.
- Build number hoặc build ID.
- Commit SHA hoặc source revision khi có.
- Artifact/container image digest.
- Release channel hoặc deployment ID.
- Version của service liên quan.
- Database schema/migration version.
- Client/mobile app version.
- Browser và driver version nếu liên quan.
- Test suite/test script version nếu lỗi do automation.

### 7.2. Tag và artifact digest

Tag như latest, staging hoặc qa có thể được trỏ sang artifact khác theo thời gian. Khi cần tái hiện, build ID và immutable artifact digest đáng tin hơn một tên tag có thể thay đổi.

Ví dụ:

~~~text
Application: enrollment-api
Build: qa-2026.12.14.3
Commit: 4f2a... (short SHA trong ví dụ)
Image digest: sha256:...
Deployment ID: deploy-qa-0182
Schema version: enrollment-v18
~~~

Các giá trị trên là ví dụ minh họa. Báo cáo thật phải lấy từ build/deployment đang chạy, không tự điền theo ngày hoặc tên branch.

### 7.3. Phiên bản nhiều service

Trong hệ thống phân tán, lỗi có thể do không tương thích giữa các phiên bản:

- API service mới gọi worker cũ.
- Event schema đã đổi nhưng consumer chưa cập nhật.
- Frontend dùng API contract khác.
- Database migration chưa chạy.

Ghi version của các thành phần trực tiếp liên quan và deployment topology nếu có thể. Không cần liệt kê mọi service trong hệ thống nếu chúng không ảnh hưởng tới symptom.

### 7.4. Phiên bản dependency và công cụ

Với lỗi liên quan tích hợp hoặc automation, ghi:

- Runtime và framework version.
- SDK/client library.
- Browser/driver.
- Database engine.
- Queue/cache.
- Test runner và plugin.

Thông tin phải vừa đủ để nhận diện khác biệt có khả năng ảnh hưởng.

## 8. Mô tả môi trường thực thi

Môi trường quyết định cách sản phẩm được chạy. Hai môi trường cùng tên staging có thể khác build, cấu hình, dependency, dữ liệu và tài nguyên.

### 8.1. Nhóm thông tin môi trường

| Nhóm | Ví dụ |
| --- | --- |
| Environment identity | dev, integration, staging, UAT; environment ID |
| Deployment | Region, cluster, namespace, deployment ID |
| OS/platform | OS, architecture, container runtime |
| Client | Browser, OS, device model, app version |
| Network | VPN/proxy, DNS, latency, network profile |
| Configuration | Feature flags, timeout, locale, timezone |
| Dependencies | Database, cache, queue, identity provider |
| Data | Dataset, tenant, namespace, seed version |
| Resources | CPU/RAM/quota/replicas khi có liên quan |
| Observability | Log/trace/metric source và thời điểm |

### 8.2. Không ghi “máy bình thường”

Nếu lỗi chỉ xảy ra trên một thiết bị hoặc browser, ghi tên/version cụ thể. Ví dụ:

- OS và version.
- Browser và version.
- Device model hoặc viewport.
- App build.
- Locale/timezone.
- Extensions hoặc proxy nếu có liên quan.

Không cần liệt kê mọi thông số phần cứng khi lỗi không liên quan.

### 8.3. Cấu hình và feature flags

Ghi các flag hoặc cấu hình có thể làm thay đổi behavior:

- New checkout flow bật/tắt.
- Upload limit.
- Retry count.
- Timeout.
- Locale/timezone.
- Tenant policy.
- Authentication mode.

Nếu có nhiều flag, ghi snapshot hoặc reference tới config version đã lưu. Không copy secret value vào báo cáo.

### 8.4. Dependency và trạng thái môi trường

Khi lỗi có thể do service ngoài, ghi health/readiness tại thời điểm test:

- Database migration có đúng không?
- Worker có healthy không?
- Queue có lag không?
- Storage còn quota không?
- Identity provider có sẵn sàng không?
- Có deployment hoặc maintenance song song không?

Đừng kết luận product defect nếu môi trường chưa đáp ứng điều kiện test. Ghi rõ trạng thái dependency để người nhận phân loại.

## 9. Expected result và actual result

### 9.1. Expected phải cụ thể và có căn cứ

Tránh:

- “Phải hoạt động bình thường.”
- “Hiển thị đúng.”
- “Không bị lỗi.”

Thay bằng:

- “API trả status 409 với error code DUPLICATE_REGISTRATION.”
- “Sau retry cùng idempotency key, chỉ tồn tại một registration CONFIRMED.”
- “Người dùng không thuộc lớp nhận 403 và response không chứa dữ liệu bài nộp.”

### 9.2. Actual phải mô tả quan sát, không đánh giá

Tránh:

- “Hệ thống xử lý rất tệ.”
- “Database sai.”
- “API không ổn định.”

Thay bằng:

- “API trả 201 ở cả hai request; database test có hai record khác ID cùng student_id/class_id.”
- “Request mất 8,4 giây và gateway trả 504; trace không có span từ worker.”
- “Response 403 nhưng body vẫn chứa trường submission_url.”

### 9.3. So sánh theo cùng phạm vi

Expected và actual cần cùng đơn vị, timezone, trạng thái và nguồn. Ví dụ:

- So sánh total cùng currency.
- So sánh timestamp sau khi xác định instant/timezone.
- So sánh số lượng bản ghi trong cùng namespace.
- So sánh role và resource cùng tenant.

Nếu expected là “một email được xếp hàng” nhưng actual chỉ quan sát API trả 202, chưa đủ bằng chứng kết luận email đã gửi hoặc chưa gửi. Cần xác định condition đang kiểm tra.

## 10. Tần suất tái hiện và điều kiện xuất hiện

### 10.1. Ghi tỷ lệ tái hiện

Không chỉ ghi “thỉnh thoảng”. Ghi số lần thử và số lần gặp:

- 5/5 lần.
- 2/10 lần.
- 1 lần trong 40 request đồng thời.
- Chỉ xảy ra sau khi deploy build cụ thể.

Nếu số lần thử nhỏ, ghi rõ đó là quan sát ban đầu, không suy rộng thành tỷ lệ thực tế.

### 10.2. Ghi điều kiện kích hoạt

Lỗi có thể phụ thuộc:

- Thứ tự thao tác.
- Số lượng request đồng thời.
- Thời gian chờ.
- Dữ liệu biên.
- Role/permission.
- Tenant.
- Locale/timezone.
- Browser/device.
- Feature flag.
- Dependency degradation.

Ghi điều kiện đã thử và kết quả. Không chỉ ghi điều kiện khiến lỗi xuất hiện mà bỏ qua những lần thử không xuất hiện nếu chúng giúp thu hẹp phạm vi.

### 10.3. Intermittent và race condition

Với lỗi không ổn định:

- Ghi số lần chạy, concurrency và thời lượng.
- Ghi timestamp và request/correlation ID từng lần.
- Lưu seed hoặc input.
- Ghi thứ tự event nếu có.
- Thu trace/log trước khi cleanup.
- Nêu rõ cách tạo tải hoặc đồng bộ request.

Không thêm sleep ngẫu nhiên cho đến khi “thấy lỗi”. Hãy mô tả chính xác cách tạo điều kiện đồng thời và lưu bằng chứng của lần fail.

### 10.4. Tái hiện tối thiểu

Sau khi tái hiện được, thử giảm bớt các bước hoặc dữ liệu không cần thiết nhưng giữ symptom:

1. Loại thao tác không ảnh hưởng.
2. Giảm số fixture.
3. Giảm số dependency khi mục tiêu cho phép.
4. Giữ nguyên điều kiện kích hoạt.
5. Chạy lại để xác nhận symptom vẫn xuất hiện.

Reproduction tối thiểu giúp tìm vùng gây lỗi và giảm chi phí điều tra. Tuy nhiên, không loại bỏ điều kiện concurrency, dữ liệu hoặc cấu hình vốn cần để tạo lỗi.

## 11. Thu thập evidence

Evidence là dữ liệu hỗ trợ xác minh hiện tượng. Mỗi loại lỗi có thể cần loại evidence khác nhau.

### 11.1. Screenshot và video

Phù hợp với:

- Layout hoặc nội dung hiển thị sai.
- Trạng thái control.
- Điều hướng.
- Thông báo.
- Hiện tượng chỉ xảy ra sau chuỗi thao tác UI.

Screenshot nên có context đủ nhận diện màn hình và trạng thái, nhưng không lộ dữ liệu cá nhân hoặc secret. Video cần thể hiện các bước quan trọng, tránh quay toàn bộ desktop có nội dung không liên quan.

### 11.2. Request/response

Với API, lưu:

- Method và endpoint.
- Header liên quan sau khi mask credential.
- Request body đã loại dữ liệu nhạy cảm.
- HTTP status.
- Response body.
- Request ID/correlation ID.
- Thời điểm gửi/nhận.

Không lưu authorization token, cookie hoặc secret trong attachment. Nếu cần người nhận truy cập request, dùng cơ chế chia sẻ an toàn được tổ chức cho phép.

### 11.3. Logs, metrics và traces

Thu evidence theo cùng khoảng thời gian và ID:

- Application logs.
- Gateway/access logs.
- Worker logs.
- Metrics snapshot.
- Distributed trace.
- Queue lag/dead-letter information nếu liên quan.

Ghi nguồn, timezone và khoảng thời gian lấy log. Log timestamp không rõ timezone có thể làm người điều tra ghép sai sự kiện.

### 11.4. Database evidence

Khi cần chứng minh state:

- Ghi entity ID và namespace.
- Ghi query hoặc nguồn read model được phép.
- Chỉ lấy các field cần thiết.
- Ghi timestamp và trạng thái.
- Không đính kèm dump toàn bộ database nếu không cần.

Nếu dùng query nội bộ, nêu rõ đó là evidence phục vụ điều tra; expected của test vẫn phải dựa trên contract hoặc test basis thích hợp.

### 11.5. Evidence integrity

Với file hoặc artifact:

- Giữ file gốc nếu được phép.
- Ghi tên, kích thước và checksum khi hữu ích.
- Không chỉnh sửa nội dung làm mất dấu vết.
- Nếu cần che dữ liệu, giữ bản gốc ở nơi có kiểm soát và tạo bản redacted để chia sẻ.
- Ghi thời điểm thu và người/automation thu thập.

### 11.6. Evidence không thay thế steps

Một video không tự giải thích precondition, dữ liệu hoặc expected. Một log không tự cho biết người kiểm thử đã thực hiện hành động gì. Báo cáo cần liên kết evidence với steps và condition cụ thể.

## 12. Severity và priority

Severity và priority trả lời hai câu hỏi khác nhau:

- **Severity (mức nghiêm trọng):** hậu quả của defect đối với người dùng, dữ liệu, bảo mật, nghiệp vụ hoặc hệ thống lớn đến mức nào?
- **Priority (mức ưu tiên):** nhóm nên xử lý defect vào thời điểm nào so với các công việc khác?

Severity thường dựa trên tác động; priority còn phụ thuộc thời điểm release, phạm vi người dùng, workaround, cam kết kinh doanh và nguồn lực.

### 12.1. Ví dụ phân biệt

| Tình huống | Severity có thể là | Priority có thể là |
| --- | --- | --- |
| Người dùng không thể đăng nhập trên diện rộng | Cao | Cao |
| Một trang phụ hiển thị sai icon nhưng chức năng vẫn dùng được | Thấp | Thấp hoặc trung bình |
| Lỗi bảo mật lộ dữ liệu tenant khác | Rất cao | Khẩn cấp |
| Sai chính tả trên trang chiến dịch sắp phát hành | Thấp | Cao do deadline gần |
| Lỗi báo cáo hiếm gặp ở dữ liệu lịch sử | Trung bình/cao tùy quyết định | Có thể cao nếu báo cáo pháp lý sắp chốt |

Các mức cụ thể phụ thuộc policy của tổ chức. Không tự đặt thang severity/priority nếu dự án đã có định nghĩa.

### 12.2. Các yếu tố đánh giá severity

- Số người dùng hoặc tenant bị ảnh hưởng.
- Mức mất dữ liệu hoặc sai lệch dữ liệu.
- Tác động tới tiền, giao dịch và nghĩa vụ.
- Tác động bảo mật, quyền riêng tư hoặc phân quyền.
- Mức gián đoạn chức năng cốt lõi.
- Khả năng phục hồi và tính bền vững của lỗi.
- Có workaround an toàn hay không.

### 12.3. Các yếu tố đánh giá priority

- Release hoặc deadline gần nhất.
- Có ảnh hưởng tới khách hàng đang sử dụng không.
- Có blocker cho test hoặc phát triển khác không.
- Có workaround và chi phí áp dụng không.
- Rủi ro nếu trì hoãn.
- Phụ thuộc giữa các nhóm và khả năng triển khai bản sửa.

### 12.4. Người báo cáo nên làm gì?

Người phát hiện có thể đề xuất severity/priority và giải thích bằng evidence. Triage owner hoặc nhóm có thẩm quyền xác nhận theo policy. Không hạ severity chỉ vì khó sửa, cũng không nâng priority chỉ vì người báo cáo muốn xử lý nhanh.

## 13. Triage: xác nhận và phân loại báo cáo

Triage là quá trình xem xét báo cáo để quyết định tính hợp lệ, phạm vi, mức độ ảnh hưởng, owner và bước tiếp theo.

### 13.1. Các câu hỏi triage

1. Báo cáo có mô tả symptom cụ thể không?
2. Expected có test basis rõ không?
3. Steps và data có đủ để tái hiện không?
4. Build/version/environment đã xác định chưa?
5. Evidence có hỗ trợ actual result không?
6. Có báo cáo tương tự hoặc known issue không?
7. Có phải test script, fixture hoặc môi trường sai không?
8. Ảnh hưởng và risk là gì?
9. Ai cần điều tra và thời điểm nào cần quyết định?

### 13.2. Kết quả triage thường gặp

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Confirmed defect | Đã xác nhận sản phẩm sai | Gán owner, severity, priority |
| Need more information | Thiếu dữ liệu/evidence | Yêu cầu bổ sung cụ thể |
| Cannot reproduce | Chưa tái hiện được trong điều kiện hiện tại | Giữ report, điều tra khác biệt |
| Duplicate | Cùng defect đã có báo cáo | Liên kết report gốc |
| Environment issue | Điều kiện môi trường không đáp ứng | Chuyển owner môi trường |
| Test issue | Script hoặc expected không đúng | Sửa test basis/script |
| By design | Hành vi đúng theo đặc tả hiện hành | Giải thích bằng nguồn requirement |
| Requirement clarification | Đặc tả chưa đủ rõ hoặc mâu thuẫn | Chuyển người sở hữu requirement |
| Deferred/rejected | Quyết định chưa sửa hoặc không xử lý | Ghi lý do và risk chấp nhận |

Không dùng trạng thái Rejected để loại bỏ báo cáo mà không giải thích. Nếu hành vi là by design, cần chỉ ra requirement hoặc quyết định thiết kế làm căn cứ.

### 13.3. Triage không phải tìm người chịu lỗi

Mục tiêu là xác định điều kiện, risk và hành động cần thiết. Không biến báo cáo thành đánh giá cá nhân hoặc quy kết người viết code. Ngôn ngữ trung lập và evidence cụ thể giúp nhóm tập trung giải quyết vấn đề.

## 14. Xử lý báo cáo không tái hiện được

“Không tái hiện được” là kết quả điều tra ở thời điểm hiện tại, không chứng minh hiện tượng chưa từng xảy ra.

### 14.1. Kiểm tra khác biệt điều kiện

So sánh giữa lần phát hiện và lần thử lại:

- Build, commit và artifact.
- Config và feature flags.
- Browser/device/client.
- Account, role, tenant.
- Dataset và trạng thái ban đầu.
- Timezone, locale và clock.
- Dependency health.
- Request sequence và concurrency.
- Network profile.

Một thay đổi nhỏ ở bất kỳ yếu tố nào cũng có thể làm symptom biến mất.

### 14.2. Giữ nguyên evidence của lần fail

Không chỉ gửi báo cáo sau lần thử lại PASS. Giữ:

- Request/trace ID của lần fail.
- Timestamp và timezone.
- Logs/metrics liên quan.
- Input, seed và fixture reference.
- Screenshot/video.
- Build và environment snapshot.

Lần fail đầu có thể chứa bằng chứng duy nhất của defect.

### 14.3. Thu hẹp phạm vi

Thử tái hiện với:

- Cùng build và fixture.
- Cùng điều kiện nhưng ít bước hơn.
- Một dependency được kiểm soát.
- Tần suất/concurrency được ghi nhận.
- Một môi trường khác có baseline rõ.

Mỗi lần thay đổi một yếu tố chính giúp xác định yếu tố liên quan. Ghi lại kết quả cả khi không tái hiện.

### 14.4. Khi nào cần đóng hoặc tạm dừng?

Theo workflow, report có thể chuyển sang Cannot Reproduce, Need Information hoặc Deferred. Trước khi đóng, cần ghi:

- Những điều kiện đã thử.
- Số lần thử và kết quả.
- Evidence còn lưu.
- Lý do chưa thể tiếp tục.
- Điều kiện để mở lại.

Nếu lỗi có risk cao, cần cân nhắc monitoring hoặc biện pháp giảm thiểu ngay cả khi chưa tái hiện được.

## 15. Duplicate, liên kết và phạm vi defect

### 15.1. Khi nào là duplicate?

Hai báo cáo có thể là duplicate nếu chúng mô tả cùng underlying defect, cùng điều kiện cốt lõi và cùng kết quả sai. Cùng một error message chưa đủ để kết luận duplicate; nhiều nguyên nhân có thể tạo cùng symptom.

### 15.2. Cách xử lý duplicate

- Giữ một report làm bản chính.
- Liên kết các report còn lại với bản chính.
- Giữ evidence và điều kiện riêng của từng lần phát hiện.
- Cập nhật số người dùng/phạm vi nếu báo cáo mới mở rộng impact.
- Không xóa mất thông tin tái hiện độc lập.

### 15.3. Một defect hay nhiều defect?

Ví dụ, API trả 500 và worker không xử lý event có thể là hai symptom của một nguyên nhân chung hoặc hai defect độc lập. Cần trace và điều tra trước khi tách/gộp. Không tạo nhiều ticket chỉ vì có nhiều assertion fail cùng một run; cũng không gộp các lỗi có nguyên nhân và owner khác nhau chỉ vì chúng xuất hiện cùng màn hình.

## 16. Vòng đời defect và xác minh bản sửa

Workflow thực tế khác nhau theo công cụ và tổ chức. Một vòng đời minh họa:

1. **New / Reported:** Báo cáo được tạo, chờ triage.
2. **Triaged / Accepted:** Đã xác nhận cần điều tra hoặc sửa.
3. **Assigned / In Progress:** Có owner và đang xử lý.
4. **Fixed / Ready for Retest:** Bản sửa đã được triển khai vào build cần kiểm tra.
5. **Retest:** Người kiểm thử chạy lại các bước tái hiện trên build mới.
6. **Verified / Closed:** Bản sửa đạt expected và evidence được ghi nhận.
7. **Reopened:** Symptom vẫn còn hoặc tái xuất hiện trong điều kiện được xác nhận.

Các trạng thái như Deferred, Duplicate, Cannot Reproduce hoặc Rejected có thể xuất hiện tùy workflow.

### 16.1. Retest và regression test

- **Retest:** chạy lại các bước cụ thể của defect để xác minh symptom đã được sửa.
- **Regression test:** kiểm tra các hành vi liên quan để phát hiện thay đổi làm hỏng chức năng khác.

Ví dụ sửa lỗi duplicate registration:

- Retest: gửi lại cùng request/idempotency key theo steps cũ, xác minh chỉ có một registration.
- Regression: kiểm tra đăng ký bình thường, retry sau timeout, hai request đồng thời, lớp đầy và các role liên quan.

### 16.2. Xác minh đúng build

Không xác nhận fix chỉ vì môi trường đã được deploy. Ghi:

- Build/commit chứa bản sửa.
- Deployment ID.
- Schema migration nếu có.
- Cấu hình/flag liên quan.
- Environment và fixture.

Nếu test chạy trên build không chứa bản sửa, kết quả không xác minh được fix.

### 16.3. Khi retest vẫn fail

Ghi:

- Steps đã dùng.
- Build mới.
- Actual result.
- Evidence mới.
- Có khác gì so với lần đầu không.

Nếu cùng symptom còn tồn tại, reopen hoặc cập nhật ticket theo workflow. Nếu symptom thay đổi, có thể cần defect riêng hoặc mở rộng phân tích; không tự động kết luận đó là cùng lỗi.

### 16.4. Khi retest PASS

Ghi bằng chứng xác minh, build và phạm vi regression đã chạy. Không xóa report gốc hoặc sửa actual result ban đầu. Lịch sử cần giữ cả failure ban đầu và kết quả sau sửa.

## 17. Mẫu defect report có thể dùng

Mẫu dưới đây là khung nội dung. Điều chỉnh trường theo công cụ quản lý defect và policy của nhóm.

~~~markdown
# [Thành phần] Symptom + điều kiện

## Summary
Mô tả một đến ba câu về hành vi sai và impact.

## Test basis
- Requirement / acceptance criterion:
- Test case:
- Contract / rule:

## Preconditions
- Account/role/tenant:
- Trạng thái dữ liệu:
- Cấu hình/feature flag:
- Dependency:

## Steps to reproduce
1. ...
2. ...
3. ...

## Expected result
- ...

## Actual result
- ...

## Test data
- Fixture/version:
- Entity IDs:
- Input values:
- Namespace:
- Reset/cleanup:

## Build and version
- Application/build:
- Commit/artifact digest:
- Related service versions:
- Schema/migration:
- Test tool/version:

## Environment
- Environment ID:
- OS/browser/device:
- Locale/timezone:
- Network/config:
- Dependency status:

## Reproducibility
- Attempts:
- Failures:
- Trigger conditions:
- Last observed time:

## Impact and classification
- User/business impact:
- Severity proposal:
- Priority proposal:
- Workaround:

## Evidence
- Screenshot/video:
- Request/response:
- Logs/trace:
- Record/query reference:
- Redaction note:

## Notes
- Known differences:
- Hypothesis (clearly labeled):
- Related reports:
~~~

Không điền giá trị mẫu như thể đó là sự kiện thật. Mỗi trường phải lấy từ lần thực thi hoặc nguồn được xác nhận.

## 18. Ví dụ hoàn chỉnh: retry tạo registration trùng

### 18.1. Báo cáo

**Title:** Retry cùng idempotency key tạo hai registration CONFIRMED cho một học viên và lớp.

**Summary:** Khi request đăng ký lớp được server xử lý nhưng response đầu bị mất trước khi tới client, client retry cùng payload và idempotency key. API trả thành công nhưng dữ liệu test có hai registration CONFIRMED cho cùng student/class. Điều này có thể làm vượt capacity và sai số lượng đăng ký.

**Test basis:**

- Quy tắc: một học viên chỉ có tối đa một registration CONFIRMED cho một lớp.
- Quy tắc retry: cùng idempotency key phải đại diện cùng một operation.
- Test case: REG-IDEMP-04.

**Preconditions:**

- STU-104 ở trạng thái ACTIVE.
- CLS-21 ở trạng thái OPEN.
- Capacity ban đầu còn ít nhất hai chỗ.
- Chưa có registration CONFIRMED của STU-104 trong CLS-21.
- Môi trường integration-qa có fault proxy được cấu hình cho test.

**Steps:**

1. Đăng nhập bằng test account STU-104.
2. Gửi request đăng ký CLS-21 với idempotency key TEST-REG-104.
3. Fault proxy cho phép server xử lý nhưng chặn response trả về client.
4. Xác nhận client nhận timeout.
5. Gửi lại cùng request body và cùng idempotency key.
6. Truy vấn registration của STU-104 trong CLS-21 qua test read interface.

**Expected:**

- Chỉ có một registration cho cặp STU-104/CLS-21.
- Trạng thái cuối là CONFIRMED.
- Retry trả về kết quả tương ứng cùng operation.
- Capacity chỉ giảm một chỗ.
- Chỉ có một event xác nhận theo contract.

**Actual:**

- API trả success cho lần retry.
- Hai registration khác ID được tìm thấy cho cùng student/class.
- Cả hai record đều có trạng thái CONFIRMED.
- Hai event xác nhận xuất hiện trong event test view.

**Reproducibility:** 3/5 lần chạy với fault proxy đặt sau khi server đã ghi registration và trước khi response tới client. Không gặp lỗi khi gửi request một lần không retry.

**Build/version:**

- enrollment-api: qa build được ghi trong run artifact.
- Worker: version được ghi trong deployment snapshot.
- Schema: enrollment schema version được ghi trong test manifest.
- Test suite: REG-IDEMP-04 revision được lưu cùng run.

**Environment:**

- Environment ID: integration-qa-01.
- Namespace: defect-reg-2026-104.
- Database và broker: test instances.
- Fault proxy: profile response-loss-after-commit.
- Locale/timezone: vi-VN / Asia/Ho_Chi_Minh.

**Evidence:**

- Request/response đã mask credential.
- Request ID và correlation ID của hai lần gửi.
- Hai registration ID.
- Trace cho lần đầu và lần retry.
- Event records liên quan.
- Test run artifact chứa fixture và deployment snapshot.

**Impact:** Có thể ghi danh trùng, làm sai capacity, báo cáo và trải nghiệm học viên. Cần đánh giá thêm tác động nếu lớp chỉ còn một chỗ.

**Hypothesis:** Có thể nhánh retry không tra cứu operation theo idempotency key trước khi tạo record mới. Đây là giả thuyết, cần xác minh bằng trace/code review.

### 18.2. Vì sao báo cáo này có thể điều tra?

- Nêu rõ điều kiện làm mất response sau khi server xử lý.
- Ghi cùng idempotency key ở hai request.
- Có precondition về trạng thái ban đầu.
- Expected/actual có số lượng và trạng thái cụ thể.
- Có tỷ lệ tái hiện và điều kiện kích hoạt.
- Có build, environment, namespace và evidence reference.
- Tách quan sát khỏi giả thuyết nguyên nhân.

## 19. Bài tập thực hành: hoàn thiện một báo cáo thiếu thông tin

Một tester gửi báo cáo:

> “Upload file lỗi trên staging. Đã thử vài lần. Mong sửa sớm.”

Thông tin bổ sung từ tester:

- Dùng tài khoản học viên ACTIVE.
- Bài tập AS-10 đang OPEN.
- File PDF fixture có kích thước 18 MiB.
- Upload limit theo test plan là 20 MiB.
- Browser là phiên bản đã được pin trong ma trận kiểm thử.
- API trả 413 Payload Too Large.
- Test chỉ tái hiện trên build mới triển khai sáng nay.
- Một số lần chạy thành công, một số lần thất bại.

### Câu hỏi

1. Viết tiêu đề rõ hơn.
2. Cần bổ sung preconditions và steps nào?
3. Expected và actual nên ghi ra sao?
4. Những thông tin build/environment nào cần lấy thêm?
5. Cần evidence nào để phân biệt lỗi API, gateway và storage?
6. Nên ghi reproducibility như thế nào?
7. Có thể kết luận nguyên nhân là upload limit bị cấu hình sai không?

### Lời giải định hướng

**1. Tiêu đề:** “Upload PDF 18 MiB trả 413 không ổn định dù test plan cho phép tới 20 MiB trên build mới”.

**2. Preconditions/steps:** ghi user ID giả, role, assignment state, file fixture ID/checksum, namespace, upload endpoint và cách upload. Steps phải nêu có upload lại cùng file hay file khác, có session mới không và thời điểm từng lần.

**3. Expected:** request với file 18 MiB không vượt giới hạn 20 MiB phải được chấp nhận theo contract, nếu giới hạn tính trên đúng loại kích thước được quy định. Actual: API trả 413 cho một số lần; ghi response body/error code và request ID. Cần xác định 20 MiB là giới hạn file hay toàn request multipart.

**4. Build/environment:** application build/commit/digest, gateway/reverse proxy config, upload service version, storage adapter version, deployment ID, feature flags, browser version, network profile và config snapshot.

**5. Evidence:** request Content-Length và multipart metadata, response headers/body, gateway access log, application log/trace, storage quota/policy và upload limit thực tế tại từng layer. Mask cookie/token.

**6. Reproducibility:** ghi số lần thử và số lần 413, ví dụ 3/10; ghi timestamp, request ID và điều kiện mỗi lần. Không ghi “thỉnh thoảng” đơn thuần.

**7. Chưa thể kết luận:** gateway có thể áp giới hạn khác, multipart overhead có thể làm request vượt 20 MiB, cấu hình có thể không đồng nhất giữa replica hoặc storage có thể từ chối. Cần evidence để phân biệt. Ghi cấu hình sai là hypothesis cho tới khi xác minh.

## 20. Checklist trước khi gửi defect report

### Mô tả vấn đề

- [ ] Tiêu đề mô tả thành phần, symptom và điều kiện nổi bật?
- [ ] Summary nêu hành vi sai và impact?
- [ ] Quan sát thực tế được tách khỏi giả thuyết?
- [ ] Expected có requirement/contract/rule làm căn cứ?
- [ ] Actual có giá trị, trạng thái hoặc mã lỗi cụ thể?

### Tái hiện và dữ liệu

- [ ] Preconditions rõ?
- [ ] Steps được đánh số và có thể làm theo?
- [ ] Mỗi bước có actor, action và input cần thiết?
- [ ] Test data, fixture version, ID và namespace được ghi?
- [ ] Trạng thái dữ liệu ban đầu và cleanup được mô tả?
- [ ] Điều kiện concurrency/timing/retry được ghi nếu liên quan?

### Version và environment

- [ ] Build ID, commit/artifact digest và deployment được xác định?
- [ ] Phiên bản service/dependency liên quan được ghi?
- [ ] Schema/migration version được ghi nếu cần?
- [ ] Environment ID, OS/browser/device và config có liên quan được ghi?
- [ ] Locale/timezone/network và feature flags được ghi khi ảnh hưởng?

### Tái hiện và evidence

- [ ] Số lần thử và số lần gặp được ghi?
- [ ] Trigger condition và lần gần nhất xuất hiện được ghi?
- [ ] Screenshot/video/request/response/log/trace phù hợp được đính kèm?
- [ ] Evidence có request/correlation ID và timestamp?
- [ ] Secret và dữ liệu nhạy cảm đã được mask?
- [ ] Evidence gắn với steps và actual cụ thể?

### Triage và lifecycle

- [ ] Severity và priority được đề xuất theo policy, có lý do?
- [ ] Impact và workaround được mô tả?
- [ ] Đã tìm duplicate/related issue?
- [ ] Owner và trạng thái tiếp theo rõ?
- [ ] Retest sẽ dùng build nào và điều kiện nào?
- [ ] Regression liên quan đã được xác định?

**Ghi nhớ:** một defect report tốt giúp người khác tái hiện và xác minh sai lệch mà không phải đoán. Hãy ghi rõ preconditions, steps, test data, expected/actual, tỷ lệ tái hiện, build/version, environment và evidence. Dùng ID và fixture có thể truy vấn, lưu context của lần fail, mask dữ liệu nhạy cảm và tách sự kiện khỏi giả thuyết. Severity phản ánh hậu quả; priority phản ánh thứ tự xử lý. Khi bản sửa được triển khai, retest trên đúng build và chạy regression theo risk, giữ lại lịch sử evidence ban đầu cùng kết quả xác minh.
