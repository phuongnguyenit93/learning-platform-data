# Viết báo cáo lỗi với điều kiện, bước tái hiện và kết quả thực tế

Một báo cáo lỗi tốt giúp người nhận hiểu chính xác điều gì sai, trong điều kiện nào lỗi xuất hiện và cách tái hiện mà không phải hỏi lại người báo cáo nhiều lần. Một dòng “API bị lỗi”, ảnh chụp màn hình không có ngữ cảnh hoặc stack trace đơn lẻ thường chưa đủ để điều tra. Người xử lý cần biết hệ thống được chạy ở phiên bản nào, dữ liệu nào được dùng, thao tác nào đã thực hiện, kết quả thực tế là gì và kết quả mong đợi dựa trên yêu cầu nào.

Báo cáo lỗi là cầu nối giữa phát hiện trong kiểm thử và công việc sửa chữa. Nó cần đủ chi tiết để kỹ sư tái hiện, xác định phạm vi ảnh hưởng, tìm nguyên nhân và viết regression test. Nội dung phải chính xác, trung lập, có thể kiểm chứng và bảo vệ dữ liệu nhạy cảm.

Bài viết hướng dẫn xây dựng defect report với trọng tâm là **điều kiện tiên quyết, bước tái hiện, expected result và actual result**. Các phần tiếp theo trình bày cách ghi môi trường, tần suất, test data, evidence, mức độ ảnh hưởng, ví dụ theo API/UI/database/asynchronous flow, mẫu báo cáo và tiêu chí xác minh sau khi sửa.

## 1. Mục tiêu của báo cáo lỗi

Báo cáo lỗi cần giúp nhóm trả lời nhanh các câu hỏi:

- Điều gì đang hoạt động sai?
- Behavior nào được mong đợi và căn cứ vào đâu?
- Lỗi xuất hiện khi nào, trên phiên bản và môi trường nào?
- Cần những điều kiện gì trước khi tái hiện?
- Phải thực hiện thao tác nào, theo đúng thứ tự nào?
- Kết quả thực tế khác expected ở điểm nào?
- Lỗi xảy ra thường xuyên đến mức nào?
- Có bằng chứng nào hỗ trợ kết luận?
- Ai cần xử lý và mức độ ưu tiên ra sao?

Một report tốt không cần dài bằng mọi giá. Nó cần đủ thông tin để người khác thực hiện lại scenario và quan sát cùng sai lệch.

### 1.1. Report khác với log

Log là dữ liệu thô được hệ thống ghi trong lúc chạy. Report chọn lọc và sắp xếp bằng chứng để mô tả một defect. Không nên dán toàn bộ log vào phần mô tả rồi yêu cầu người nhận tự tìm vấn đề.

Một report có thể tham chiếu log, trace, screenshot hoặc video bằng Artifact ID/link nội bộ. Phần mô tả vẫn phải nêu symptom, precondition, reproduction steps, expected và actual.

### 1.2. Report khác với incident report

Defect report tập trung vào một behavior hoặc điều kiện sản phẩm/test không đạt. Incident report tập trung vào sự kiện vận hành, phạm vi ảnh hưởng, timeline, mitigation và phục hồi dịch vụ. Một defect có thể là nguyên nhân của incident; hai hồ sơ nên liên kết nhưng không nhất thiết thay thế nhau.

### 1.3. Report là tài liệu có thể cập nhật

Trong quá trình điều tra, giả thuyết ban đầu có thể thay đổi. Ghi rõ điều gì đã được xác nhận, điều gì mới là giả thuyết và ai cập nhật. Không sửa lặng lẽ kết quả ban đầu khiến lịch sử phát hiện bị mất.

## 2. Cấu trúc tối thiểu của một defect report

Một report thường có các trường sau:

| Trường | Nội dung | Vì sao cần |
|---|---|---|
| Title | Component + symptom ngắn gọn | Tìm kiếm và phân loại nhanh. |
| Summary | Mô tả một hoặc hai câu về defect | Người đọc hiểu vấn đề trước khi xem chi tiết. |
| Preconditions | Điều kiện trước khi thực hiện | Thiết lập đúng trạng thái ban đầu. |
| Environment | Build, version, OS, runtime, browser, config | Biết nơi lỗi xuất hiện. |
| Test data | Fixture, input, account/namespace đã redaction | Tái tạo cùng dữ liệu. |
| Steps to reproduce | Các thao tác có thứ tự, đủ cụ thể | Thực hiện lại được. |
| Expected result | Kết quả đúng theo requirement/contract | Có tiêu chuẩn đối chiếu. |
| Actual result | Kết quả quan sát được | Chứng minh sai lệch. |
| Frequency | Tần suất và số lần thử | Đánh giá tính ổn định. |
| Evidence | Log, trace, screenshot, report, IDs | Hỗ trợ xác minh. |
| Impact | User, workflow, data, release bị ảnh hưởng | Đánh giá mức độ. |
| Severity/Priority | Mức độ nghiêm trọng và thứ tự xử lý | Điều phối công việc. |
| Owner/Links | Team, component, requirement, related issue | Quản lý trách nhiệm và liên kết. |

Không phải công cụ quản lý defect nào cũng có trường riêng cho tất cả mục trên. Nếu thiếu field, đặt nội dung trong phần mô tả theo heading thống nhất để vẫn có thể tìm và đọc.

## 3. Viết title rõ và có thể tìm kiếm

Title nên mô tả component và symptom quan sát được. Tránh title chung chung như “Bug login”, “API lỗi”, “Test fail” hoặc “Không chạy được”.

### 3.1. Mẫu title

Có thể dùng cấu trúc:

~~~text
[Component/Workflow] + [Observed symptom] + [Relevant condition]
~~~

Ví dụ:

- [Orders API] Tạo hai order khi client retry sau response timeout.
- [Checkout UI] Tổng tiền không cập nhật sau khi đổi số lượng sản phẩm.
- [User import] Bản ghi có email trùng bị chấp nhận thay vì trả validation error.
- [JUnit suite] Request context của test trước còn sót trên worker thread.
- [Report export] File CSV bị thiếu dòng khi dataset có ký tự Unicode.

Title mô tả điều quan sát được, không kết luận root cause khi chưa có bằng chứng. Nếu nguyên nhân đã xác nhận, có thể bổ sung trong phần analysis.

### 3.2. Một report cho một defect có thể hành động

Nếu một lần chạy phát hiện nhiều lỗi độc lập, tạo report riêng cho từng defect và liên kết chúng với cùng run. Không gộp lỗi đăng nhập, lỗi export và lỗi quyền truy cập vào một ticket chỉ vì chúng xuất hiện cùng lúc.

Có thể dùng parent issue hoặc incident để nhóm các defect có chung nguyên nhân.

### 3.3. Tránh từ ngữ kết luận hoặc cảm tính

Dùng “response trả status 500 sau thao tác lưu” thay cho “API rất tệ”. Dùng “tái hiện 4/5 lần” thay cho “lúc nào cũng lỗi” nếu chưa đo đủ. Mô tả dữ kiện để người đọc tự đánh giá.

## 4. Ghi điều kiện tiên quyết (preconditions)

Preconditions mô tả trạng thái phải tồn tại trước khi bắt đầu các bước tái hiện. Nếu thiếu điều kiện này, người khác có thể thực hiện đúng thao tác nhưng không gặp lỗi.

### 4.1. Điều kiện về tài khoản và quyền

Ghi vai trò, quyền hoặc trạng thái account cần thiết:

- User thuộc tenant nào.
- Role hoặc permission liên quan.
- Account active, locked hay pending.
- Authentication mode.
- Feature flag hoặc entitlement cần bật.

Dùng account test hoặc định danh giả lập. Không ghi password, access token, cookie hoặc secret trong report.

### 4.2. Điều kiện về dữ liệu

Ghi dữ liệu cần có trước khi chạy:

- Loại record và trạng thái.
- Quan hệ giữa các record.
- Số lượng hoặc điều kiện lọc.
- Fixture/dataset version.
- Namespace hoặc tenant.
- Seed nếu dữ liệu được sinh ngẫu nhiên.

Ví dụ: “Có một order trạng thái CONFIRMED, thuộc customer test trong tenant qa-run-42, có hai order line và currency VND.” Điều này hữu ích hơn “đã chuẩn bị dữ liệu”.

### 4.3. Điều kiện về hệ thống

Nêu trạng thái service và dependency nếu ảnh hưởng scenario:

- Provider/service đang chạy.
- Database schema hoặc migration version.
- Broker/topic có sẵn.
- Cache đã warm hoặc empty nếu cần.
- Browser/session đã đăng nhập.
- Background job hoặc consumer đã hoạt động.

Chỉ ghi các điều kiện liên quan. Không biến report thành bản kê khai mọi service trong hệ thống.

### 4.4. Điều kiện về thời gian và môi trường

Với lỗi phụ thuộc thời gian, timezone, lịch hoặc trạng thái bất đồng bộ, ghi:

- Thời điểm hoặc khoảng thời gian xảy ra.
- Timezone.
- Clock/fake clock nếu test dùng.
- Deadline hoặc timeout cấu hình.
- Locale nếu format/parsing liên quan.
- Thời gian chờ trước khi quan sát.

Nếu lỗi phụ thuộc thứ tự hoặc chạy song song, ghi execution order, worker count, shard và concurrency.

### 4.5. Preconditions phải có thể kiểm tra

Nếu có thể, viết precondition thành điều kiện có thể xác minh. Ví dụ “database chứa đúng một record với status=PENDING” có thể kiểm tra bằng query; “database ở trạng thái tốt” quá mơ hồ.

## 5. Ghi môi trường và phiên bản

Cùng một test có thể cho kết quả khác trên các build, runtime hoặc dependency version khác nhau. Môi trường phải đủ chi tiết để xác định đúng tổ hợp đã được kiểm tra.

### 5.1. Thông tin build

Ghi:

- Application/service name.
- Version hoặc build number.
- Commit SHA hoặc artifact digest.
- API/protocol version.
- Database schema/migration version.
- Feature flag/config revision.
- Dependency version nếu có liên quan.

Không chỉ ghi “bản mới nhất” vì nhãn đó có thể thay đổi sau khi report được tạo.

### 5.2. Runtime và runner

Tùy loại test, ghi:

- OS hoặc container image digest.
- JDK/.NET/Node/Python runtime version.
- Test framework và plugin version.
- Browser và driver version.
- Locale, timezone và charset.
- CPU/memory class hoặc runner type nếu lỗi liên quan resource.

### 5.3. Môi trường triển khai

Phân biệt local, CI, test, staging và production-like. Ghi region/cluster/namespace ở mức cần thiết nhưng không tiết lộ endpoint hoặc topology nhạy cảm trong ticket có quyền rộng.

### 5.4. Cấu hình liên quan

Ghi tên và giá trị không nhạy cảm của cấu hình ảnh hưởng behavior. Với secret, chỉ ghi rằng secret reference/version được nạp hoặc kiểm tra thành công; không ghi giá trị.

### 5.5. Ví dụ environment block

~~~text
Environment
  Service: orders-api
  Build: 4.2.1+build.1842
  Commit: 8f21c9a
  API contract: v3
  Runtime: JDK 21
  Database: PostgreSQL 16
  Schema revision: 2026.12.04-02
  Runner: linux-container, image digest sha256:...
  Test framework: JUnit Jupiter 5.x
  Environment: integration / namespace qa-run-42
  Timezone: UTC
~~~

Giá trị trong ví dụ chỉ minh họa cách trình bày. Report thực tế phải lấy từ manifest của lần chạy.

## 6. Viết bước tái hiện (steps to reproduce)

Steps cần mô tả thao tác theo thứ tự đủ chính xác để người khác thực hiện lại. Mỗi bước nên chứa một hành động rõ ràng và tránh gộp nhiều thao tác khác nhau.

### 6.1. Nguyên tắc viết steps

- Đánh số theo thứ tự.
- Dùng động từ cụ thể: mở, chọn, nhập, gửi, chờ, tải, truy vấn.
- Nêu dữ liệu nhập nếu ảnh hưởng kết quả.
- Nêu điều kiện cần quan sát sau bước quan trọng.
- Không bỏ qua thao tác chuẩn bị đã thực hiện.
- Không đưa kết luận hoặc giả thuyết vào steps.
- Ghi rõ thao tác được thực hiện qua UI, API, CLI hay database.

### 6.2. Steps tốt và steps mơ hồ

| Mơ hồ | Cụ thể |
|---|---|
| Đăng nhập và tạo order. | Đăng nhập bằng account có role ORDER_EDITOR trong tenant qa-run-42. |
| Nhập dữ liệu rồi lưu. | Nhập quantity=2, currency=VND và nhấn Save một lần. |
| Chờ một lúc. | Chờ tối đa 10 giây đến khi status badge chuyển sang CONFIRMED. |
| Mở report. | Mở Reports → Monthly → chọn kỳ 2026-11 → nhấn Export CSV. |
| Gửi request. | Gửi POST /orders với payload đã đính kèm và header X-Correlation-ID đã ghi trong report. |

### 6.3. Bước phải đủ độc lập

Không giả định người đọc biết dữ liệu nào đang mở hoặc session nào đã đăng nhập. Nếu cần thao tác trước đó, đưa vào preconditions hoặc ghi rõ trong steps.

### 6.4. Ghi thao tác gây trigger

Nếu lỗi chỉ xảy ra sau thao tác cụ thể như refresh, double-click, back navigation, retry hoặc cancel, mô tả đúng cách kích hoạt. Không thay double-click thành single click trong report vì có thể thay đổi nguyên nhân.

### 6.5. Không chèn workaround vào reproduction

Workaround có thể ghi riêng. Steps phải mô tả con đường dẫn tới lỗi ban đầu, không tự thêm bước refresh hoặc retry để “làm cho nó xảy ra” trừ khi đó chính là trigger.

## 7. Expected result và actual result

Đây là hai phần quan trọng nhất để chứng minh sai lệch.

### 7.1. Expected result phải có căn cứ

Expected cần xuất phát từ:

- Requirement hoặc acceptance criteria.
- API/schema/consumer contract.
- Business rule.
- Design specification đã duyệt.
- Behavior được hỗ trợ trong support policy.
- Invariant dữ liệu hoặc security policy.

Nếu expected chỉ là giả định của người test, ghi rõ và xác nhận với product owner trước khi kết luận defect.

### 7.2. Actual result phải là quan sát cụ thể

Ghi chính xác:

- Status code hoặc error code.
- Field/giá trị sai.
- UI state hoặc message hiển thị.
- Record được tạo/không tạo.
- Event được phát/không phát.
- Thời gian hoàn thành hoặc timeout.
- Số lượng side effect.
- Artifact ID hỗ trợ quan sát.

Tránh các từ “sai”, “không đúng”, “không hoạt động” nếu chưa nêu biểu hiện cụ thể.

### 7.3. Đặt expected và actual cạnh nhau

~~~text
Expected:
  Khi gửi cùng idempotency key cho cùng một ý định tạo order,
  hệ thống chỉ tạo một order và trả lại kết quả của operation đó.

Actual:
  Lần gọi đầu bị timeout ở client. Khi gửi lại cùng business request,
  hệ thống tạo thêm một order thứ hai với ID khác.
~~~

Cặp mô tả này cho thấy invariant bị vi phạm mà không cần suy đoán nguyên nhân.

### 7.4. Ghi cả kết quả phụ

Một thao tác có thể trả response đúng nhưng tạo side effect sai. Ví dụ API trả 200 nhưng database tạo hai record. Ghi cả response lẫn trạng thái cuối nếu chúng khác nhau.

### 7.5. Ghi rõ “không quan sát được”

Nếu test không thể xác minh một kết quả, đừng diễn giải nó thành không xảy ra. Ví dụ “không nhận được event trong cửa sổ quan sát 10 giây” khác với “event không được publish”. Câu đầu là quan sát; câu sau là kết luận cần thêm evidence.

## 8. Ghi tần suất và khả năng tái hiện

Tần suất giúp phân biệt lỗi ổn định với flaky behavior và đánh giá mức độ ảnh hưởng.

### 8.1. Ghi số lần thử

Dùng dạng:

~~~text
Reproduction rate: 4/5 attempts
Observed on: CI worker-3 and worker-5
Not observed: local run, 3 attempts
First observed: run ci-8421
~~~

Không dùng “luôn luôn” hoặc “thỉnh thoảng” nếu chưa có số liệu hoặc phạm vi quan sát.

### 8.2. Phân biệt tần suất và tỷ lệ ảnh hưởng

Một test tái hiện 5/5 lần không đồng nghĩa 100% người dùng bị ảnh hưởng. Ghi riêng:

- Reproduction rate trong điều kiện test.
- Tỷ lệ request/user bị ảnh hưởng nếu có telemetry.
- Số tenant, workflow hoặc phiên bản liên quan.
- Khoảng thời gian quan sát.

### 8.3. Ghi điều kiện khiến lỗi xuất hiện

Ví dụ:

- Chỉ xảy ra khi chạy 8 worker trở lên.
- Chỉ xảy ra trên Firefox phiên bản được pin.
- Chỉ xảy ra khi record có Unicode combining character.
- Chỉ xảy ra khi response đầu bị mất sau commit.
- Chỉ xảy ra sau test khác thay đổi system timezone.

Điều kiện này giúp thu hẹp phạm vi tái hiện.

### 8.4. Với lỗi không ổn định

Ghi attempt pass và fail, seed, worker, execution order và retry history. Không chỉ đính kèm attempt cuối cùng đã Pass.

## 9. Chuẩn bị và mô tả test data

Dữ liệu cần đủ cụ thể để tạo lại precondition nhưng không làm lộ thông tin nhạy cảm.

### 9.1. Dùng fixture ID hoặc data namespace

Ghi fixture version, dataset ID, namespace, tenant và seed. Nếu dữ liệu nằm trong database, dùng record ID giả lập hoặc key đã redaction để người có quyền có thể tìm đúng record.

### 9.2. Mô tả dữ liệu tối thiểu cần thiết

Không cần đưa cả dataset vào ticket. Nêu field liên quan và giá trị cần để tái hiện:

~~~json
{
  "customerRef": "customer-test-42",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-100",
      "quantity": 2,
      "unitPrice": 150000
    }
  ]
}
~~~

Payload này là ví dụ minh họa. Nếu dữ liệu thực tế nhạy cảm, dùng dữ liệu tổng hợp có cùng đặc tính gây lỗi.

### 9.3. Ghi schema và trạng thái dữ liệu

Nêu schema revision, migration version và trạng thái record. Một ID không đủ nếu record đã thay đổi giữa hai lần chạy.

### 9.4. Ghi seed cho dữ liệu ngẫu nhiên

Nếu test dùng random generator, lưu seed và generator version. Với property-based test, lưu shrunk counterexample hoặc input tối thiểu đã gây lỗi.

### 9.5. Bảo vệ dữ liệu

Không ghi password, token, cookie, session ID, private key, dữ liệu thanh toán hoặc PII thật. Dùng placeholder có ý nghĩa và Artifact ID có quyền truy cập phù hợp.

## 10. Thu thập evidence và liên kết artifact

Evidence cần hỗ trợ từng nhận định trong report.

### 10.1. Artifact phù hợp theo loại lỗi

| Loại lỗi | Evidence hữu ích |
|---|---|
| API | Request/response đã redaction, status, headers liên quan, trace ID. |
| UI | Screenshot, video, DOM snapshot, browser console, network log. |
| Database | Query kết quả có giới hạn, row ID, transaction/operation ID. |
| Async/event | Message ID, correlation ID, consumer log, offset/state. |
| Performance | Latency histogram, resource metrics, trace và load profile. |
| Infrastructure | Health probe, runner log, container event, CPU/memory/disk. |
| Security | Access decision, policy result, audit record đã kiểm soát quyền. |

### 10.2. Gắn artifact với đúng attempt

Mỗi artifact cần liên kết run ID, test ID, execution ID và attempt ID. Khi retry, không ghi đè screenshot hoặc log của attempt đầu.

### 10.3. Chọn đoạn evidence có giá trị

Trong report, chỉ ra timestamp, trace span, log line range hoặc screenshot cụ thể. Không yêu cầu người đọc tải hàng trăm MB log nếu có thể trỏ tới một đoạn liên quan.

### 10.4. Kiểm tra link trước khi gửi

Xác nhận artifact đã upload, link phân giải được với người nhận dự kiến và quyền truy cập đúng. Link local trên worker không dùng được sau khi job kết thúc.

### 10.5. Redaction và retention

Redact secret/PII trước khi lưu hoặc chia sẻ. Dùng kho evidence có retention và access control; không đính kèm raw production data vào ticket có quyền rộng.

## 11. Phân loại lỗi và mô tả mức độ ảnh hưởng

Report nên ghi category sơ bộ và độ chắc chắn. Không cần đợi biết root cause hoàn chỉnh mới tạo ticket, nhưng phải phân biệt fact và hypothesis.

### 11.1. Category ban đầu

- Product: behavior vi phạm requirement/contract trong điều kiện hợp lệ.
- Test: assertion, synchronization, mock, harness hoặc isolation sai.
- Data: fixture, seed, schema state hoặc record không đúng precondition.
- Infrastructure: runner, network, dependency, resource hoặc environment không sẵn sàng.
- Unknown: evidence chưa đủ để xác định.

Có thể có primary category và contributing category. Ví dụ network interruption là trigger, nhưng thiếu idempotency là product defect.

### 11.2. Severity và priority

Severity mô tả mức độ tác động; priority mô tả thứ tự cần xử lý. Hai giá trị không nhất thiết giống nhau.

Đánh giá severity theo:

- Mức ảnh hưởng user hoặc workflow.
- Mất/sai dữ liệu.
- Security/privacy impact.
- Phạm vi service/tenant.
- Có workaround hay không.
- Tính toàn vẹn của giao dịch.
- Khả năng phát hành hoặc rollback.

Priority còn phụ thuộc deadline, release window, số người bị chặn và nguồn lực xử lý.

### 11.3. Ghi phạm vi ảnh hưởng bằng dữ kiện

Thay vì “ảnh hưởng toàn bộ người dùng”, ghi “đã quan sát trên 3 tenant test với provider build X; chưa có production telemetry trong report này”. Không mở rộng kết luận vượt quá bằng chứng.

## 12. Ví dụ report cho API defect

Tình huống: client gửi request tạo order, server commit nhưng response bị mất. Retry có thể tạo duplicate.

~~~text
Title:
[Orders API] Tạo hai order khi retry sau response timeout

Summary:
Cùng một ý định tạo order được gửi lại sau khi client timeout.
Hệ thống tạo hai order với ID khác nhau.

Preconditions:
- Provider build: 4.2.1
- API contract: v3
- Database schema: revision 2026.12.04-02
- Tenant: qa-run-42
- Client gửi idempotency key K-test-8421
- Không có order nào mang business reference này trước khi chạy
- Có proxy fault-injection để drop response đầu tiên sau khi upstream đã commit.

Steps:
1. Gửi POST /orders với payload trong Artifact art-request-1.
2. Cho phép server xử lý và commit transaction.
3. Dùng proxy fault-injection để drop response đầu tiên sau khi server commit; xác minh commit bằng trace hoặc record evidence.
4. Client gửi lại cùng payload và cùng idempotency key.
5. Truy vấn order theo business reference đã dùng.

Expected:
Chỉ có một order. Retry cùng idempotency key trả về kết quả của
operation ban đầu hoặc trạng thái tương đương theo API contract.

Actual:
Có hai order ID khác nhau cho cùng business reference.

Frequency:
Tái hiện 3/3 lần trong integration environment.

Evidence:
- Run: ci-8421
- Trace: trace-91ab
- Request artifact: art-request-1
- Response/timeout log: art-client-2
- Record IDs: order-1001, order-1002

Impact:
Có nguy cơ tạo đơn hàng trùng khi response bị mất sau commit.

Category:
Primary: Product (idempotency behavior)
Contributing: Network interruption

Environment:
Provider 4.2.1, JDK 21, PostgreSQL 16, integration namespace qa-run-42
~~~

Report không kết luận cơ chế nội bộ nếu chưa có trace/database evidence. Nếu mới biết client timeout và nhìn thấy hai record, ghi đúng hai sự kiện đó rồi bổ sung analysis sau.

## 13. Ví dụ report cho UI defect

Tình huống: tổng tiền không cập nhật sau khi thay quantity.

~~~text
Title:
[Checkout UI] Tổng tiền không cập nhật sau khi quantity thay đổi

Preconditions:
- User có role CUSTOMER.
- Cart chứa SKU-100, quantity=1.
- Unit price hiển thị là 150000 VND.
- Browser và viewport được ghi trong environment manifest.

Steps:
1. Đăng nhập bằng account test.
2. Mở cart có SKU-100.
3. Thay quantity từ 1 thành 2.
4. Chờ tối đa 5 giây để cart cập nhật.
5. Quan sát line total và order total.

Expected:
Line total và order total cập nhật theo quantity=2; với unit price
150000 VND và không có discount/tax bổ sung, tổng dòng là 300000 VND.

Actual:
Quantity hiển thị là 2 nhưng line total vẫn giữ 150000 VND.

Frequency:
Tái hiện 5/5 lần trên Chromium build được ghi trong run.

Evidence:
Screenshot trước/sau, browser console, request trace và response
của endpoint recalculation được liên kết bằng Artifact ID.

Impact:
Người dùng có thể xác nhận đơn hàng với tổng tiền hiển thị sai.
~~~

Nếu backend trả total đúng nhưng UI giữ giá trị cũ, evidence giúp khoanh vùng rendering/state update. Nếu API cũng trả sai, defect có thể nằm ở service pricing hoặc contract giữa UI và API.

## 14. Ví dụ report cho dữ liệu và asynchronous processing

### 14.1. Fixture thiếu precondition

~~~text
Title:
[User search test] Không tìm thấy user do fixture tạo trạng thái DISABLED

Preconditions:
Dataset fixture-users-v7, namespace qa-run-51.

Steps:
1. Chạy setup fixture create-user-42.
2. Gọi GET /users?status=ACTIVE.
3. Tìm user test-42 trong response.

Expected:
User test-42 xuất hiện vì scenario yêu cầu trạng thái ACTIVE.

Actual:
Fixture record có status=DISABLED nên query không trả user.

Evidence:
Fixture setup log, sanitized row snapshot và test report.

Category:
Data (primary), Test setup assertion (contributing).
~~~

### 14.2. Event chưa xuất hiện trong thời hạn quan sát

~~~text
Title:
[Order projection] Read model chưa phản ánh order sau 10 giây

Preconditions:
Order được tạo thành công và API trả operation ID.
Contract quy định read model phải phản ánh trạng thái CONFIRMED trong tối đa 5 giây.

Steps:
1. Tạo order bằng business reference BR-42.
2. Lưu operation ID từ response.
3. Poll read model mỗi 250 ms trong tối đa 10 giây.
4. Kiểm tra trạng thái order theo operation ID.

Expected:
Read model chuyển sang CONFIRMED trong tối đa 5 giây theo contract.

Actual:
Hết 10 giây, read model vẫn trả PENDING.

Frequency:
Tái hiện 2/5 lần; ba lần còn lại cập nhật trong 2 giây.

Evidence:
Producer trace, event ID, consumer log, read-model query và timestamps.

Category:
Chưa kết luận; cần kiểm tra consumer lag, poison message và projection logic.
~~~

Không ghi “event không được publish” nếu chỉ quan sát thấy read model chưa cập nhật. Cần kiểm tra producer, broker và consumer để xác định event bị mất, chậm hay xử lý thất bại.

## 15. Ví dụ report cho flaky hoặc infrastructure failure

### 15.1. Flaky test

~~~text
Title:
[Payment UI test] Submit button đôi lúc bị click trước khi enabled

Preconditions:
Payment form có một payment method hợp lệ; chạy trên runner image đã pin.

Steps:
1. Mở payment form.
2. Chọn payment method đã chuẩn bị.
3. Chờ form validation hoàn tất theo test hiện tại.
4. Click Submit.
5. Quan sát trạng thái submit và kết quả tạo payment.

Expected:
Nút chỉ được click khi enabled; một payment được tạo.

Actual:
Trong một số attempt, click xảy ra khi nút vẫn disabled;
test nhận timeout hoặc không có payment.

Frequency:
Fail 2/20 attempts; chỉ quan sát trên shard 3.

Evidence:
Video và DOM snapshot của attempt fail, test log, worker ID,
validation request trace và attempt history.

Category:
Chưa kết luận; giả thuyết là synchronization trong test hoặc
validation latency của sản phẩm.
~~~

### 15.2. Infrastructure failure

~~~text
Title:
[Integration runner] Database container restart trong lúc suite chạy

Preconditions:
CI run ci-8422, shard 4, runner image digest đã ghi.

Steps:
1. Khởi chạy integration suite.
2. Test bắt đầu tạo fixture trong PostgreSQL container.
3. Quan sát container restart event.
4. Các test tiếp theo nhận connection refused.

Expected:
Database duy trì healthy trong execution window theo cấu hình runner.

Actual:
Container restart; 18 test không thể hoàn tất setup.

Frequency:
Quan sát 1 lần trong run này; chưa đủ dữ liệu kết luận tỷ lệ lặp.

Evidence:
Container event, runner metrics, database startup log và test report.

Category:
Infrastructure (provisional).
~~~

Với lỗi hạ tầng, ghi số test bị ảnh hưởng và phase bị chặn. Không tạo 18 product defect riêng nếu tất cả failure cùng do một database restart.

## 16. Ghi reproduction rate, môi trường và evidence có thể kiểm tra

Một report có giá trị khi người nhận có thể xác minh từng phần.

### 16.1. Reproduction rate có mẫu số

Ghi số lần thử, điều kiện và kết quả. Ví dụ “3/10 lần trên worker Linux, 0/5 lần local” hữu ích hơn “thỉnh thoảng xảy ra”.

Nếu thay đổi môi trường giữa các lần thử, tách kết quả theo môi trường thay vì gộp thành một tỷ lệ.

### 16.2. Ghi attempt và thứ tự

Với retry, parallel test hoặc race, lưu attempt ID, worker ID, shard, execution order và seed. Không xóa attempt đầu sau khi lần retry Pass.

### 16.3. Evidence phải hỗ trợ claim

Nếu report nói database tạo hai record, đính kèm row IDs hoặc query evidence đã redaction. Nếu nói browser không gửi request, cần network log hoặc trace phù hợp. Screenshot chỉ chứng minh trạng thái hiển thị, không chứng minh backend không xử lý.

### 16.4. Thời gian và correlation

Ghi timestamp kèm timezone và correlation/operation ID. Khi service chạy trên nhiều host, clock skew có thể làm thứ tự timestamp không chính xác; dùng trace parent/child hoặc sequence ID khi có.

## 17. Từ report đến triage, fix và xác minh

Báo cáo lỗi không kết thúc khi ticket được tạo. Cần theo dõi tới khi nguyên nhân được xử lý và behavior được xác minh.

### 17.1. Trạng thái xử lý

Một workflow tham khảo:

~~~text
NEW
 |
 v
TRIAGED
 |
 +----> NEEDS_INFO
 |
 +----> DUPLICATE
 |
 +----> NOT_A_DEFECT
 |
 v
ASSIGNED
 |
 v
IN_PROGRESS
 |
 v
FIX_READY
 |
 v
VERIFICATION
 |
 +----> REOPENED
 |
 v
CLOSED
~~~

Tên trạng thái tùy công cụ. Điều quan trọng là có owner, lý do chuyển trạng thái và lịch sử.

### 17.2. Khi cần thêm thông tin

Nếu không tái hiện được, yêu cầu thông tin cụ thể: fixture ID, build, step nào chưa rõ, evidence nào thiếu. Không trả “cannot reproduce” mà không ghi môi trường và số lần đã thử.

### 17.3. Khi xác định duplicate

Liên kết report với defect gốc và giữ evidence riêng của lần phát hiện mới nếu nó bổ sung điều kiện hoặc phạm vi. Duplicate không có nghĩa lần chạy mới không quan trọng.

### 17.4. Xác minh fix

Sau khi fix:

- Chạy reproduction steps trên build chứa fix.
- Xác minh expected result.
- Chạy regression test liên quan.
- Kiểm tra các version/configuration trong support policy.
- Kiểm tra side effect và dữ liệu.
- Lưu evidence sau fix.
- Ghi build, run ID và reviewer.

### 17.5. Đóng defect có điều kiện

Không đóng chỉ vì một lần chạy Pass. Nếu lỗi không ổn định, cần số lần lặp phù hợp, chạy ở concurrency hoặc environment từng gây lỗi và kiểm tra telemetry sau deploy nếu cần.

## 18. Mẫu báo cáo lỗi và checklist

### 18.1. Mẫu defect report có thể sao chép

~~~text
TITLE:
[Component] Symptom observed under relevant condition

SUMMARY:
Mô tả ngắn behavior sai và phạm vi đã quan sát.

CATEGORY:
Primary:
Contributing:
Confidence: Confirmed / Probable / Unknown

PRECONDITIONS:
- Account/role/tenant:
- Required data and state:
- Service/dependency state:
- Feature flags/configuration:
- Other relevant conditions:

ENVIRONMENT:
- Environment:
- Build/version/commit:
- Runtime/OS/container:
- Browser/driver (if relevant):
- Database/schema:
- Dependency/API version:
- Locale/timezone:
- Runner/worker/shard:

TEST DATA:
- Fixture/dataset version:
- Seed:
- Namespace:
- Sanitized input or Artifact ID:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
Nêu behavior đúng và nguồn requirement/contract.

ACTUAL RESULT:
Nêu chính xác status, field, UI state, record hoặc side effect quan sát được.

FREQUENCY:
- Attempts:
- Failures:
- Reproduction rate:
- Conditions where not observed:

IMPACT:
- Affected workflow/users/tenants:
- Data/security/release impact:
- Workaround:

EVIDENCE:
- Run/test/execution/attempt ID:
- Logs/traces/screenshots:
- Correlation/operation ID:
- Artifact links:

SEVERITY:
PRIORITY:
OWNER:
RELATED REQUIREMENT/CONTRACT:
RELATED DEFECT/INCIDENT:

NOTES:
Tách fact, hypothesis và câu hỏi còn mở.
~~~

### 18.2. Checklist trước khi gửi report

- [ ] Title mô tả component và symptom.
- [ ] Summary ngắn gọn, không kết luận vượt evidence.
- [ ] Preconditions đủ để thiết lập trạng thái ban đầu.
- [ ] Build, version, environment và config được ghi.
- [ ] Test data/fixture/seed có thể nhận diện.
- [ ] Steps được đánh số, cụ thể và đúng thứ tự.
- [ ] Expected result có nguồn requirement/contract.
- [ ] Actual result mô tả quan sát cụ thể.
- [ ] Frequency có số lần thử và mẫu số.
- [ ] Evidence liên kết đúng run/test/attempt.
- [ ] Impact, severity và priority được phân biệt.
- [ ] Secret và dữ liệu cá nhân đã được redaction.
- [ ] Owner và liên kết liên quan được xác định.
- [ ] Có thể tái hiện hoặc đã ghi rõ giới hạn tái hiện.

### 18.3. Checklist khi xác minh và đóng

- [ ] Reproduction steps không còn tái hiện defect trên build đã fix.
- [ ] Regression test kiểm tra đúng invariant.
- [ ] Các precondition và environment quan trọng được giữ.
- [ ] Attempt history và evidence sau fix được lưu.
- [ ] Side effect/dữ liệu được xác minh.
- [ ] Defect liên kết commit/build/run chứa fix.
- [ ] Reviewer hoặc owner chấp nhận kết quả.

## Kết luận

Một defect report có thể hành động phải mô tả được điều kiện trước khi chạy, các bước kích hoạt, expected result có căn cứ và actual result có thể kiểm chứng. Môi trường, phiên bản, fixture, tần suất và evidence giúp người nhận tái hiện đúng hoàn cảnh thay vì phải đoán. Report nên phân biệt fact với hypothesis, symptom với root cause và severity với priority.

Khi report có cấu trúc nhất quán, artifact được liên kết đúng run/attempt, dữ liệu nhạy cảm được bảo vệ và quá trình xác minh sau fix được ghi lại, nhóm có thể rút ngắn thời gian triage, giảm trao đổi thiếu thông tin và biến mỗi failure thành một regression case có giá trị cho các lần kiểm thử tiếp theo.
