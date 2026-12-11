# Feature flag, thời điểm bật tắt và vòng đời test tương ứng

Feature flag cho phép thay đổi hành vi ứng dụng bằng cấu hình được đánh giá trong lúc chạy. Nhóm có thể triển khai code trước, chỉ bật chức năng cho nội bộ, mở dần cho một nhóm người dùng, tắt nhanh khi có sự cố rồi loại bỏ nhánh code cũ sau khi rollout hoàn tất. Cách làm này giảm rủi ro triển khai, nhưng tạo thêm nhiều trạng thái cần kiểm thử: flag tắt, flag bật, bật theo cohort, cấu hình chưa đồng bộ, flag hết hạn hoặc bị xóa.

Nếu test chỉ chạy với một trạng thái flag, nhóm có thể bỏ sót lỗi ở nhánh còn lại. Nếu bật/tắt flag thủ công trong lúc test, kết quả có thể thay đổi giữa các lần chạy. Nếu giữ flag lâu sau khi feature đã được phát hành, test suite phải tiếp tục kiểm tra những nhánh không còn cần thiết và tổ chức phải duy trì cấu hình phức tạp.

**Feature flag, thời điểm bật tắt và vòng đời test tương ứng** là cách quản lý cấu hình điều khiển hành vi cùng với chiến lược kiểm thử từ lúc flag được tạo, kiểm tra, rollout, vận hành, tắt cho tới khi xóa. Mỗi giai đoạn cần xác định trạng thái flag, nhóm người dùng áp dụng, hành vi kỳ vọng, bằng chứng cần thu và bộ test phải chạy.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, feature flag ảnh hưởng trực tiếp đến run configuration, test data, isolation, regression và quality gate. Test cần chứng minh cả hành vi khi flag bật và khi flag tắt theo phạm vi yêu cầu; rollout cần có tiêu chí quan sát và rollback; cleanup cần loại bỏ test và nhánh code lỗi thời mà vẫn giữ lại regression coverage cần thiết.

## 1. Feature flag là gì?

Feature flag (còn gọi là feature toggle) là một cơ chế điều khiển để ứng dụng chọn hành vi theo cấu hình hoặc điều kiện tại thời điểm chạy. Một flag thường có:

- Tên hoặc ID ổn định.
- Giá trị bật/tắt hoặc tập giá trị nhiều trạng thái.
- Môi trường áp dụng.
- Điều kiện targeting theo user, tenant, region, cohort hoặc thuộc tính khác.
- Tỷ lệ rollout nếu dùng percentage rollout.
- Giá trị mặc định và hành vi fallback.
- Owner, mục đích, ngày tạo và ngày dự kiến hết hạn.
- Lịch sử thay đổi và người thực hiện.

Ví dụ một ứng dụng có thể triển khai trang thanh toán mới nhưng chỉ bật cho nhân viên nội bộ trước. Code mới đã có trong build, nhưng flag quyết định request nào đi vào luồng mới. Khi dữ liệu quan sát cho thấy hệ thống ổn định, nhóm mở rộng phạm vi rồi bật cho toàn bộ người dùng.

Feature flag không phải là cơ chế phân quyền. Một flag ẩn nút trên giao diện không thay thế kiểm tra authorization ở server. Người dùng vẫn có thể gọi API trực tiếp; server phải thực thi permission và tenant boundary theo policy độc lập.

## 2. Tách trạng thái flag khỏi trạng thái rollout

Một flag có thể có giá trị enabled hoặc disabled cho một context cụ thể, trong khi rollout có tiến độ riêng. Không nên gộp các khái niệm:

- **Flag evaluation:** kết quả đánh giá flag cho một request/user/tenant, ví dụ true hoặc false.
- **Targeting:** quy tắc xác định context nào nhận giá trị nào.
- **Rollout stage:** giai đoạn triển khai như internal, canary, percentage hoặc general availability.
- **Lifecycle status:** trạng thái quản trị của flag như proposed, active, cleanup pending hoặc archived.
- **Application behavior:** nhánh code thực sự được thực thi sau khi nhận evaluation result.

Ví dụ flag có trạng thái quản trị active, rollout ở mức 20%, và chỉ trả true cho 20% cohort đủ điều kiện. Người dùng ngoài cohort vẫn nhận false. Một test chỉ kiểm tra field enabled trong dashboard chưa chứng minh application đã thực thi đúng nhánh.

Test cần xác minh cả kết quả evaluation và hành vi ứng dụng sau evaluation. Khi điều tra failure, ghi context và config revision để biết request nào đã nhận giá trị nào.

## 3. Các loại feature flag và mục tiêu kiểm thử

Các nhóm flag thường gặp:

| Loại flag | Mục đích | Rủi ro cần kiểm thử |
|---|---|---|
| Release flag | Ẩn hoặc mở feature trong quá trình triển khai | Cả nhánh cũ và mới, rollout, cleanup |
| Experiment flag | Phân nhóm để so sánh trải nghiệm hoặc metric | Assignment ổn định, cohort không chồng lấn, metric đúng |
| Operational flag / kill switch | Bật/tắt chức năng khi vận hành hoặc sự cố | Tắt nhanh, fallback an toàn, side effect được kiểm soát |
| Permission/entitlement-related flag | Điều khiển khả năng cung cấp feature theo gói hoặc điều kiện | Đồng bộ entitlement; authorization vẫn phải được kiểm tra độc lập |
| Configuration flag | Chọn thuật toán, provider hoặc cách xử lý | Giá trị hợp lệ, default, tương thích và fallback |

Một flag có thể mang nhiều mục đích, nhưng nên có một purpose chính và owner. Đừng dùng release flag lâu dài để thay thế cấu hình nghiệp vụ hoặc hệ thống permission nếu không có thiết kế và policy rõ ràng.

## 4. Vòng đời quản lý feature flag

Một vòng đời điển hình:

1. **Proposed:** xác định mục đích, owner, phạm vi và kế hoạch xóa.
2. **Created:** tạo flag với key, default, targeting và metadata.
3. **Dark/deployed off:** code được triển khai nhưng flag tắt cho người dùng.
4. **Internal:** bật cho developer, QA hoặc nhóm nội bộ.
5. **Canary:** bật cho một nhóm nhỏ được xác định.
6. **Progressive rollout:** mở rộng theo phần trăm hoặc cohort.
7. **General availability:** bật cho toàn bộ phạm vi được hỗ trợ.
8. **Cleanup pending:** chuẩn bị xóa flag và nhánh cũ.
9. **Removed/archived:** code branch và cấu hình flag không còn được dùng.

Tên stage có thể khác giữa tổ chức. Điều quan trọng là mỗi chuyển trạng thái có điều kiện vào/ra, owner, test tương ứng và bằng chứng. Một flag không nên ở trạng thái active vô thời hạn chỉ vì không ai chịu trách nhiệm cleanup.

## 5. Xác định trạng thái mặc định trước khi viết test

Mỗi flag cần có default rõ ràng cho các tình huống:

- Flag chưa tồn tại trong provider.
- SDK chưa tải được cấu hình.
- Config cache rỗng hoặc hết hạn.
- Context thiếu thuộc tính targeting.
- Flag có giá trị không hợp lệ hoặc schema version không tương thích.
- Provider timeout hoặc mất kết nối.
- Ứng dụng chạy offline hoặc khởi động trước khi config sẵn sàng.

Default phải theo thiết kế sản phẩm và mức độ an toàn. Ví dụ một feature chưa rollout có thể mặc định off; một operational switch bảo vệ chức năng quan trọng có thể có fallback khác. Không tự đặt tất cả flag mặc định false mà không phân tích hậu quả.

Với mỗi trường hợp, ghi rõ:

- Giá trị evaluation.
- Nhánh code được thực thi.
- Có tiếp tục request hay trả lỗi.
- Có dùng local cached value không.
- Có ghi log/metric cảnh báo không.
- Có ảnh hưởng tới dữ liệu hoặc side effect không.

## 6. Ma trận trạng thái flag cần kiểm thử

Một ma trận cơ bản:

| Tình huống | Flag evaluation | Hành vi cần xác minh |
|---|---|---|
| Flag tắt | false | Nhánh cũ hoặc fallback được thực thi |
| Flag bật | true | Nhánh mới được thực thi đúng |
| Flag chưa có | Default theo policy | Hành vi an toàn, có thể quan sát |
| Context thiếu thuộc tính | Default/targeting fallback | Không crash hoặc vô tình mở rộng quyền |
| Provider không truy cập được | Cache/default theo policy | Request xử lý đúng trong điều kiện lỗi |
| Config thay đổi | Giá trị mới theo propagation contract | Thời điểm có hiệu lực được kiểm soát |
| Flag hết hạn hoặc archived | Theo migration/cleanup policy | Không phụ thuộc key đã xóa |
| User ngoài cohort | false hoặc control variant | Không nhận feature ngoài phạm vi |

Không phải flag nào cũng cần mọi trường hợp. Chọn case theo loại flag, kiến trúc provider, risk và contract về propagation.

## 7. Kiểm thử nhánh flag off

Nhánh off thường bị xem nhẹ vì code cũ đã tồn tại trước khi feature mới được thêm. Nhưng code mới có thể tác động tới setup, dependency, schema hoặc shared state ngay cả khi flag false.

Kiểm tra:

- Hành vi cũ vẫn đáp ứng requirement.
- Không gọi dependency mới nếu nhánh off không yêu cầu.
- Không tạo event, record hoặc side effect mới ngoài ý muốn.
- Không làm thay đổi response contract hoặc UI cũ.
- Không làm tăng latency đáng kể do evaluation.
- Data migration và compatibility vẫn đúng.
- Flag false thực sự chọn nhánh cũ, không chỉ ẩn UI.

Nhánh off là lớp regression quan trọng trong giai đoạn dark launch và progressive rollout. Nếu code mới đã được deploy nhưng chưa mở, lỗi trong nhánh cũ vẫn có thể ảnh hưởng toàn bộ người dùng.

## 8. Kiểm thử nhánh flag on

Nhánh on cần kiểm tra behavior mới đầy đủ:

- Preconditions và input hợp lệ/không hợp lệ.
- Business rule và state transition.
- API/UI contract.
- Persistence và transaction.
- Event, notification và side effect.
- Authorization và tenant isolation.
- Error path, timeout và dependency failure.
- Performance và resource usage nếu thay đổi có ảnh hưởng.
- Telemetry và business metric cần theo dõi.

Đừng chỉ assert flag evaluation trả true. Hãy xác minh application thực sự đi qua nhánh mới và tạo kết quả theo expected. Nếu có nhiều service, kiểm tra flag context được truyền hoặc đánh giá nhất quán qua các boundary.

## 9. Kiểm thử targeting theo user, tenant và cohort

Targeting có thể dựa trên:

- User ID hoặc account ID.
- Tenant/organization.
- Role hoặc entitlement.
- Region/country.
- Platform/browser/app version.
- Cohort hoặc experiment assignment.
- Custom attribute được phép dùng.

Với mỗi điều kiện, kiểm tra cả trường hợp match và không match. Ví dụ:

| Context | Rule | Expected |
|---|---|---|
| User nội bộ thuộc allowlist | Match | Flag on |
| User thường ngoài allowlist | Không match | Flag off |
| Tenant được chọn | Match tenant rule | Flag on |
| Tenant khác | Không match | Flag off |
| Context thiếu tenant ID | Không đủ điều kiện | Default an toàn |
| User không đủ entitlement | Không match entitlement rule | Flag không cấp quyền |

Không dùng email hoặc dữ liệu cá nhân thật nếu không cần. Có thể dùng account alias hoặc test identity ổn định.

## 10. Phân biệt targeting với authorization

Targeting quyết định người dùng nào được đưa vào trải nghiệm hoặc rollout. Authorization quyết định actor có được phép thực hiện thao tác trên resource hay không.

Ví dụ một flag bật trang quản lý invoice cho 10% user. User nằm trong cohort vẫn cần permission phù hợp để xem invoice của tenant mình. User không có quyền không được truy cập chỉ vì flag trả true.

Test nên có cả tổ hợp:

- Flag on + actor có quyền.
- Flag on + actor không có quyền.
- Flag off + actor có quyền.
- Flag off + actor không có quyền.

Expected của authorization phải theo security policy. Không để flag evaluation thay thế kiểm tra server-side access control hoặc làm lộ API mới cho actor không được phép.

## 11. Percentage rollout và tính ổn định của cohort

Percentage rollout thường chọn cohort bằng hash hoặc cơ chế assignment ổn định dựa trên một key như user ID. Cần kiểm tra:

- Cùng một subject nhận assignment ổn định theo contract.
- Tăng tỷ lệ rollout không làm cohort đã bật bị đổi ngẫu nhiên ngoài policy.
- User/tenant không bị gán vào nhiều variant không tương thích.
- Hash/bucketing hoạt động đúng ở boundary.
- Assignment không phụ thuộc thứ tự test hoặc worker.
- Context key thiếu hoặc thay đổi được xử lý đúng.
- Phân phối cohort phù hợp với mục tiêu thống kê khi cần.

Không kiểm tra percentage bằng cách kỳ vọng chính xác 20 trong 100 user ở một sample nhỏ. Hash assignment có thể không tạo đúng tỷ lệ trên mẫu nhỏ. Nếu cần kiểm tra phân phối, dùng sample đủ lớn, tolerance và phương pháp thống kê đã thống nhất; test unit cho bucketing nên kiểm tra các boundary xác định.

## 12. Kiểm thử variant trong experiment flag

Experiment flag có thể trả nhiều variant như control, treatment A và treatment B. Test cần xác minh:

- Variant nằm trong tập được cấu hình.
- Assignment ổn định theo experiment contract.
- Control và treatment được phân nhóm đúng.
- Không có assignment ngoài phạm vi eligible.
- Metric event gắn đúng experiment/variant.
- Exposure event không bị ghi trùng hoặc thiếu theo contract.
- Không lộ dữ liệu hoặc thay đổi quyền truy cập do variant.
- Kết quả có thể tái lập trong test bằng fixed assignment.

Không hard-code một user production vào treatment để test. Dùng synthetic identity hoặc test context được kiểm soát. Với experiment chạy thống kê, test integration kiểm tra assignment/telemetry; đánh giá hiệu quả sản phẩm cần phương pháp phân tích riêng.

## 13. Thời điểm bật flag

Flag có thể được bật:

- Ngay sau deployment.
- Theo lịch đã định.
- Khi đạt điều kiện health/metric.
- Sau manual approval.
- Theo cohort hoặc phần trăm rollout.
- Sau khi migration hoặc dependency sẵn sàng.
- Theo event hoặc trạng thái nghiệp vụ.

Test cần xác minh trigger và thời điểm hiệu lực. Nếu flag bật theo lịch, xác định timezone, clock source, boundary inclusive/exclusive và hành vi khi scheduler chạy trễ.

Không giả định thay đổi flag có hiệu lực tức thì nếu provider dùng polling, cache hoặc propagation bất đồng bộ. Expected phải lấy từ contract của flag service và yêu cầu sản phẩm.

## 14. Kiểm thử lịch bật/tắt và boundary thời gian

Với scheduled flag, kiểm tra:

- Trước thời điểm bắt đầu.
- Đúng tại thời điểm bắt đầu theo rule.
- Sau thời điểm bắt đầu.
- Trước thời điểm kết thúc.
- Đúng tại thời điểm kết thúc.
- Sau khi hết hiệu lực.
- Scheduler chạy trễ hoặc chạy lặp.
- Clock lệch hoặc timezone cấu hình sai.

Dùng clock có thể điều khiển trong unit/component test để tránh chờ thời gian thật. Ví dụ:

~~~java
@Test
void featureIsEnabledAtConfiguredStartTime() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-11T10:00:00Z"),
        ZoneOffset.UTC
    );

    FeatureWindow window = new FeatureWindow(
        Instant.parse("2026-12-11T10:00:00Z"),
        Instant.parse("2026-12-12T10:00:00Z")
    );

    assertTrue(window.isActive(clock.instant()));
}
~~~

Đây là ví dụ minh họa. Điều kiện tại đúng boundary phải theo contract, có thể là inclusive hoặc exclusive. Không để test phụ thuộc timezone máy runner.

## 15. Tắt flag và thời điểm rollback

Tắt flag có thể là hành động vận hành để giảm tác động sự cố hoặc là bước kết thúc rollout. Test cần xác minh:

- Giá trị off được phân phối tới các instance.
- Request mới đi vào nhánh fallback đúng.
- Request đang xử lý có được hoàn tất theo policy không.
- Background job/consumer đang chạy được xử lý ra sao.
- Side effect không bị nhân đôi khi chuyển nhánh.
- State do nhánh on tạo ra vẫn tương thích với nhánh off.
- Cache/config refresh không giữ trạng thái cũ quá thời hạn.
- Monitoring xác nhận tỷ lệ request đã chuyển sang nhánh off.

Không giả định tắt flag sẽ undo dữ liệu đã ghi. Nếu feature đã tạo schema, record hoặc event mới, rollback behavior cần có thiết kế riêng như compatibility, compensation hoặc roll-forward.

## 16. Kill switch và operational flag

Kill switch thường dùng để tắt một capability khi có sự cố. Vì tác động có thể lớn, test cần kiểm tra:

- Actor/role được phép bật hoặc tắt.
- Thay đổi có audit record.
- Flag được áp dụng trong thời gian mục tiêu đã quy định.
- Fallback không gây mất dữ liệu hoặc vi phạm invariant.
- Có cảnh báo khi provider/config không hoạt động.
- Có thể bật lại sau khi điều kiện phục hồi.
- Thao tác không vô tình tắt các capability độc lập.

Kiểm thử kill switch nên diễn ra trong môi trường an toàn với dữ liệu giả và dependency thử nghiệm. Không thử tắt chức năng production hoặc thay đổi flag thật khi không có quyền và kế hoạch vận hành được phê duyệt.

## 17. Tách test theo giai đoạn vòng đời flag

Không cần chạy mọi test ở mọi giai đoạn. Một chiến lược mẫu:

| Giai đoạn | Mục tiêu | Test chính |
|---|---|---|
| Created | Cấu hình và default hợp lệ | Unit/config validation, schema, missing key |
| Dark/deployed off | Code mới không ảnh hưởng user | Regression nhánh off, compatibility, no unintended side effect |
| Internal | Nhánh mới hoạt động trong cohort nhỏ | On-path tests, role, data, telemetry |
| Canary | Phát hiện vấn đề ở phạm vi nhỏ | Smoke, integration, health/business metrics |
| Progressive rollout | Mở rộng an toàn | Targeting, cohort stability, performance, error rate |
| General availability | Hành vi mới là mặc định | Full required regression, old path compatibility |
| Cleanup pending | Chuẩn bị loại bỏ flag | Test flag removal và behavior còn lại |
| Removed | Không còn dependency vào flag | Build, static search, regression sau cleanup |

Stage và test set cụ thể tùy risk. Với một flag chỉ đổi nội dung ít ảnh hưởng, bộ kiểm thử có thể nhẹ hơn flag thay đổi payment, authorization hoặc data model.

## 18. Test matrix cho flag lifecycle

Một ma trận cho release flag có thể gồm:

| Test ID | Flag state/context | Hành vi cần xác nhận | Giai đoạn |
|---|---|---|---|
| FF-01 | Off, user thường | Luồng cũ vẫn đúng | Dark |
| FF-02 | On, user nội bộ | Luồng mới đúng | Internal |
| FF-03 | On, user không đủ quyền | Server vẫn từ chối | Internal |
| FF-04 | Missing flag | Default theo policy | Created |
| FF-05 | Provider unavailable | Fallback đúng | Created/Canary |
| FF-06 | Cohort ngoài targeting | Không nhận feature | Canary |
| FF-07 | Config vừa thay đổi | Propagation theo SLA | Progressive |
| FF-08 | Flag off sau khi đã on | State và side effect an toàn | Rollback |
| FF-09 | Flag removed | Không còn dependency key | Cleanup |

Mỗi test case nên ghi requirement, owner, test data, environment và evidence. Một test matrix tốt giúp biết test nào là required cho gate ở từng stage.

## 19. Tránh bùng nổ tổ hợp flag

Khi hệ thống có nhiều flag, số tổ hợp tăng nhanh. Với n flag nhị phân, có thể có 2^n cấu hình. Không nên chạy toàn bộ tổ hợp nếu nhiều flag độc lập hoặc một số kết hợp không được hỗ trợ.

Chọn tổ hợp dựa trên:

- Flag có dependency hoặc mutual exclusion.
- Hai flag cùng tác động một component/state.
- Flag thay đổi API/schema/data.
- Flag liên quan security, payment hoặc permission.
- Lịch sử defect do tương tác flag.
- Tổ hợp production thực tế được phép.
- Tổ hợp default và fallback khi provider lỗi.

Có thể dùng pairwise/combinatorial testing cho các flag độc lập để bao phủ cặp giá trị, nhưng vẫn cần test riêng cho tổ hợp rủi ro cao và invariant quan trọng. Pairwise không đảm bảo phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng xảy ra.

Không tạo tổ hợp không hợp lệ rồi coi failure là product defect. Ghi rõ constraint giữa các flag và kiểm tra validator từ lúc cấu hình.

## 20. Kiểm soát thứ tự và tương tác giữa nhiều flag

Khi nhiều flag điều khiển cùng luồng, cần xác định:

- Flag nào có precedence cao hơn?
- Có flag nào chỉ có hiệu lực khi flag khác bật không?
- Có tổ hợp nào bị cấm?
- Giá trị fallback khi một flag thiếu là gì?
- Flag được đánh giá một lần cho request hay nhiều lần giữa các bước?
- Một request có thể thấy config revision khác nhau giữa các service không?

Ví dụ:

~~~text
new_checkout_enabled = true
new_payment_provider_enabled = false

Expected:
- Checkout uses the new UI.
- Payment remains on the approved provider path.
- No request is sent to the disabled provider.
~~~

Đây là ví dụ minh họa. Dependency và precedence phải được xác định trong design/contract. Nếu hai flag cần chuyển đổi đồng thời, dùng cấu hình version hoặc rollout transaction phù hợp thay vì giả định cập nhật riêng lẻ sẽ luôn đồng bộ.

## 21. Kiểm thử propagation và cache

Flag provider có thể phân phối cấu hình qua polling, streaming, local cache hoặc push notification. Test cần xác định:

- Config revision hiện tại.
- Thời gian tối đa để thay đổi có hiệu lực.
- Hành vi khi một instance nhận config chậm.
- Hành vi khi cache hết hạn.
- Hành vi khi app restart.
- Hành vi khi provider mất kết nối.
- Có đảm bảo một request dùng cùng evaluation snapshot không.
- Có log/metric để xác định instance nào đang dùng config cũ không.

Trong test integration, thay đổi flag qua API/control plane thử nghiệm rồi chờ theo propagation contract. Tránh sleep cố định nếu có thể polling revision hoặc observable state với deadline rõ.

Nếu hệ thống cho phép một khoảng propagation, expected cần nêu khoảng đó. Không yêu cầu mọi instance đổi cùng một mili giây nếu kiến trúc không bảo đảm atomic propagation.

## 22. Giữ evaluation ổn định trong một request

Một request có thể gọi flag provider nhiều lần. Nếu config thay đổi giữa các lần gọi, một luồng có thể chạy nửa nhánh cũ, nửa nhánh mới.

Với những luồng cần consistency, cân nhắc:

- Đánh giá flag một lần ở boundary của request/workflow.
- Truyền evaluation context hoặc immutable snapshot qua các bước.
- Ghi config revision và variant vào trace.
- Xác định behavior khi workflow kéo dài qua lúc flag đổi.
- Đảm bảo background job dùng snapshot hoặc policy đã định nghĩa.

Test nên thay đổi flag trong lúc request đang chạy để kiểm tra consistency nếu đây là rủi ro của hệ thống. Không mặc định mọi flag cần snapshot; lựa chọn phải dựa trên contract và side effect của workflow.

## 23. Deterministic test với flag provider

Test không nên phụ thuộc flag production hoặc dashboard thủ công. Dùng một cơ chế test control được giới hạn trong môi trường test:

- Fake provider trả giá trị xác định.
- In-memory provider với map flag/context.
- Test SDK hoặc test data source được hỗ trợ.
- Dependency injection cho evaluator.
- Config fixture có version và checksum.

Ví dụ pseudocode:

~~~java
@Test
void usesLegacyFlowWhenFlagIsOff() {
    FeatureFlagProvider flags = new InMemoryFlagProvider()
        .with("new-checkout", false);

    CheckoutService service = new CheckoutService(flags, legacyGateway);

    CheckoutResult result = service.checkout(validOrder());

    assertEquals("LEGACY", result.flow());
    verify(legacyGateway).submit(any());
    verifyNoInteractions(newCheckoutGateway);
}
~~~

Đây là ví dụ minh họa, tên class và API tùy framework. Test chứng minh cả kết quả và dependency được gọi. Với test nhánh on, thay evaluation thành true và xác nhận gateway mới được sử dụng.

Không thêm endpoint override flag có thể truy cập từ production chỉ để test. Nếu cần test control, giới hạn bằng environment, identity, network policy và audit; không để người dùng cuối thay đổi behavior tùy ý.

## 24. Kiểm thử với flag service thật

Fake provider kiểm tra logic ứng dụng nhưng không kiểm tra tích hợp với provider thật. Cần có một số integration tests xác minh:

- SDK khởi tạo và tải config.
- Authentication của client/service.
- Flag key và type mapping.
- Targeting context serialization.
- Cache/refresh behavior.
- Provider timeout và retry.
- Evaluation detail/reason nếu được cung cấp.
- Metrics/logging và error handling.

Chạy trên project/environment thử nghiệm tách biệt. Dùng flag test có key riêng, không ghi vào project production. Hạn chế số integration test phụ thuộc mạng để tránh làm toàn bộ suite flaky; unit test vẫn cần dùng provider giả deterministic.

## 25. Quản lý test data theo flag context

Flag targeting có thể phụ thuộc user, tenant, region, role hoặc cohort. Test data phải tái tạo được context:

- User ID/alias ổn định.
- Tenant ID và ownership.
- Role/permission.
- Region/locale.
- App version/platform.
- Cohort/experiment assignment.
- Feature flag config revision.

Không dùng cùng user/tenant mutable cho nhiều test chạy song song nếu việc thay đổi assignment hoặc dữ liệu có thể ảnh hưởng nhau. Tạo namespace hoặc synthetic identity riêng cho từng run/worker.

Nếu provider dùng user ID để hash bucket, không thay ID giữa các attempt khi muốn tái hiện cùng cohort. Nếu cần kiểm tra assignment mới, ghi rõ đây là một test với identity khác.

## 26. Isolation giữa test và giữa worker

Test flag cần kiểm soát cả config và resource:

- Flag key/namespace riêng cho suite hoặc environment.
- Context ID riêng theo run/test khi có thể.
- Không dùng một flag global mà nhiều test bật/tắt đồng thời.
- Không cleanup config do worker khác sở hữu.
- Mỗi test ghi config revision đã dùng.
- Restore state ban đầu sau test.
- Xác minh cleanup thành công.

Nếu test A bật flag trong lúc test B kỳ vọng flag off, kết quả có thể phụ thuộc timing. Có thể chạy test evaluation bằng fake provider hoặc tạo project/namespace riêng cho integration tests.

## 27. Kiểm thử cấu hình sai và giá trị không hợp lệ

Flag configuration có thể sai do typo, type mismatch hoặc targeting rule:

- Key không tồn tại.
- Boolean bị gửi thành string.
- Percentage ngoài khoảng hợp lệ.
- Variant không nằm trong enum.
- Rule thiếu attribute.
- Hai rule có precedence không rõ.
- Environment trỏ nhầm project.
- Config schema version không tương thích.

Test config validation cần từ chối hoặc fallback theo policy, ghi lỗi đủ để điều tra và tránh mở feature ngoài ý muốn. Không để config sai âm thầm được hiểu thành enabled nếu đó không phải behavior đã phê duyệt.

## 28. Kiểm thử khi flag provider lỗi

Failure mode:

- Timeout hoặc network partition.
- Authentication/token hết hạn.
- Rate limit.
- SDK initialization thất bại.
- Config response lỗi schema.
- Local cache stale.
- Provider trả evaluation error.

Expected result cần xác định rõ dùng last-known-good, default hay fail request. Ví dụ với một flag release không critical, có thể tiếp tục bằng cached value; với một operational switch, policy có thể yêu cầu fallback khác. Không áp một fallback cho mọi loại flag.

Test nên xác minh:

- Request có tiếp tục hay bị từ chối.
- Giá trị fallback được chọn.
- Log/metric không làm lộ secret.
- Circuit breaker/retry hoạt động theo policy.
- Khi provider phục hồi, config mới được áp dụng đúng.
- Không tạo side effect lặp khi chuyển fallback.

## 29. Theo dõi flag trong log, trace và metric

Để điều tra, report nên có:

- Flag key hoặc alias.
- Evaluation result/variant.
- Config revision hoặc provider version.
- Environment.
- Context category, tránh ghi dữ liệu cá nhân không cần.
- Reason code nếu SDK hỗ trợ.
- Request/trace ID.
- Timestamp có timezone.

Không ghi raw user attributes, token hoặc secret vào log. Có thể ghi user/tenant alias hoặc hash phù hợp để nối log mà không lộ định danh thật.

Metric rollout nên theo dõi cả technical health và business outcome:

- Error rate, latency và timeout.
- Crash/exception.
- Dependency usage.
- Conversion hoặc completion metric nếu được phê duyệt.
- Data integrity/invariant.
- Cohort size và exposure.

Không kết luận rollout an toàn chỉ vì error rate thấp nếu metric nghiệp vụ hoặc data correctness xấu đi.

## 30. Tiêu chí mở rộng rollout

Trước khi tăng percentage hoặc thêm cohort, xác định:

- Bộ test required đã pass trên đúng build.
- Không có critical defect hoặc hard gate chưa xử lý.
- Error rate/latency nằm trong ngưỡng.
- Business metric và invariant đạt.
- Cohort assignment ổn định.
- Support/operations biết cách quan sát và rollback.
- Có owner chịu trách nhiệm quyết định bước tiếp theo.

Mỗi rollout step cần điều kiện tiếp tục, dừng và rollback. Không tự động tăng rollout chỉ vì đủ thời gian nếu policy yêu cầu metric hoặc approval.

## 31. Tiêu chí dừng rollout và rollback

Dừng mở rộng hoặc tắt flag khi:

- Critical error hoặc security/data integrity signal xuất hiện.
- Error rate/latency vượt ngưỡng đã duyệt.
- Business metric giảm ngoài tolerance.
- Dependency mới gây quá tải hoặc lỗi dây chuyền.
- Cohort/targeting bị áp dụng sai.
- Có dấu hiệu dữ liệu hoặc state không tương thích với fallback.

Trước rollout, xác định:

- Ai có quyền tắt flag.
- Thời gian mục tiêu để propagation hoàn tất.
- Cách xác minh mọi instance đã nhận giá trị mới.
- Request/job đang chạy được xử lý thế nào.
- Data/schema có tương thích khi quay về nhánh cũ không.
- Có cần compensation hoặc roll-forward không.

Rollback bằng flag chỉ đổi đường đi của code. Nó không tự động undo database write, message đã phát hoặc external side effect. Những phần đó cần recovery plan riêng.

## 32. Kiểm thử rollback trước khi cần dùng

Trong môi trường staging hoặc test:

1. Bật flag và thực hiện thao tác tạo state mới.
2. Xác minh state, event và side effect.
3. Tắt flag theo cơ chế vận hành.
4. Gửi request mới và xác minh nhánh fallback.
5. Đọc lại state được tạo khi flag on.
6. Kiểm tra không có duplicate hoặc data loss.
7. Kiểm tra background job đang xử lý.
8. Xác minh telemetry phản ánh trạng thái mới.

Nếu state mới không tương thích với nhánh cũ, không được tuyên bố rollback an toàn chỉ vì flag đã tắt. Cần migration compatibility, compensation hoặc kế hoạch roll-forward.

## 33. Vòng đời test theo vòng đời flag

Test suite cũng cần thay đổi theo flag:

### Khi flag mới được tạo

- Test key/type/default.
- Test targeting và evaluation.
- Test nhánh off.
- Test nhánh on.
- Test missing key/provider failure.
- Test authorization độc lập với flag.

### Khi flag rollout

- Test cohort/percentage và propagation.
- Test config revision.
- Smoke và integration trên cohort.
- Test metric/event instrumentation.
- Test rollback và fallback.

### Khi flag đạt general availability

- Xác nhận behavior mới là behavior mặc định.
- Xác định còn cần giữ nhánh off để rollback trong bao lâu.
- Giữ compatibility tests theo release support policy.
- Đánh giá test matrix có thể thu gọn hay chưa.

### Khi cleanup

- Xác minh flag không còn cần cho rollback.
- Xóa nhánh code cũ theo change review.
- Xóa config và targeting rule.
- Cập nhật test selection và test metadata.
- Giữ regression tests cho behavior mới.
- Kiểm tra không còn reference flag.

Không xóa test nhánh off ngay khi rollout đạt 100%. Có thể cần giữ trong thời gian rollback window hoặc khi release cũ vẫn được hỗ trợ.

## 34. Khi nào có thể xóa flag?

Một flag release thường có thể được cleanup khi:

- Feature đã ổn định và được bật cho toàn bộ phạm vi mục tiêu.
- Rollback window đã kết thúc hoặc có kế hoạch rollback khác.
- Không còn release/client cần nhánh cũ.
- Data/schema tương thích với code mới.
- Product/business owner xác nhận behavior mới là chuẩn.
- Operations xác nhận không cần kill switch đó nữa, hoặc kill switch đã được chuyển sang cơ chế vận hành lâu dài có owner.
- Test suite và dashboard đã được cập nhật.

Không xóa flag chỉ vì ngày expiry đã tới nếu feature chưa hoàn tất rollout. Expiry là tín hiệu cần review, không tự động chứng minh có thể xóa.

## 35. Cleanup code và test sau khi flag bị loại bỏ

Khi flag được xóa:

- Loại bỏ nhánh code obsolete.
- Xóa evaluator/SDK reference nếu không còn flag khác sử dụng.
- Xóa targeting rule và config entry.
- Cập nhật schema/config validation.
- Loại bỏ test chỉ kiểm tra flag key đã xóa.
- Giữ test behavior mới làm baseline.
- Giữ compatibility tests nếu release cũ còn được hỗ trợ.
- Xóa fixture, helper và environment override chỉ dùng cho flag đó.
- Cập nhật docs, runbook, dashboard và owner inventory.

Tìm kiếm key trong source, config, test, CI variables, deployment manifest và observability query. Kiểm tra cả reference gián tiếp và generated configuration.

Không xóa regression test của behavior chỉ vì flag đã bị loại bỏ. Thay vào đó, bỏ phần setup flag và giữ assertion về behavior hiện hành.

## 36. Test flag debt và thời hạn cleanup

Flag debt xuất hiện khi flag tồn tại lâu hơn mục đích ban đầu, không có owner hoặc không ai biết có thể xóa hay không.

Mỗi flag nên có metadata:

- Owner chịu trách nhiệm.
- Purpose/type.
- Created date.
- Expected expiry/review date.
- Rollout stage.
- Environments.
- Related requirement/feature.
- Test coverage và risk tier.
- Cleanup ticket.
- Rollback dependency.

Có thể theo dõi:

- Số flag quá hạn.
- Flag không có owner.
- Flag active không có test.
- Số nhánh code cũ còn tồn tại.
- Số test chỉ phục vụ flag obsolete.
- Số flag có targeting rule phức tạp hoặc không còn dùng.

Không tự động xóa flag dựa trên tuổi. Owner phải đánh giá release support, rollback và data compatibility.

## 37. Phân biệt release flag với operational kill switch lâu dài

Release flag thường tạm thời và cần cleanup sau khi rollout hoàn tất. Operational kill switch có thể tồn tại lâu dài nếu có runbook, owner và quy trình vận hành.

Với kill switch lâu dài:

- Có test cho on/off và fallback.
- Có access control và audit.
- Có alert nếu switch không hoạt động.
- Có runbook và owner trực.
- Có test định kỳ trong môi trường an toàn.
- Có kiểm tra tương thích dữ liệu khi tắt.

Không xóa test kill switch chỉ vì flag đã tồn tại lâu. Đánh giá purpose và operational requirement trước.

## 38. Feature flag trong CI/CD

Pipeline có thể cần nhiều cấu hình:

- PR: chạy nhánh off/on bằng provider giả deterministic.
- Merge: chạy component/contract tests với config revision cố định.
- Nightly: chạy test integration với flag provider sandbox.
- Release candidate: xác minh targeting, rollout config và rollback.
- Deployment: kiểm tra flag state thực tế trước/sau deploy.
- Post-deploy: theo dõi metric theo variant/cohort.

Không để PR test phụ thuộc trạng thái flag thay đổi trong dashboard dùng chung. Pin config fixture hoặc tạo namespace riêng để kết quả tái lập.

## 39. Gắn flag metadata vào test report

Khi test fail, report nên ghi:

- Test ID/name và attempt.
- Flag key/alias.
- Evaluation result và variant.
- Context type hoặc synthetic subject ID.
- Config revision.
- Provider/environment.
- Build/commit.
- Expected behavior và actual.
- Trace/request ID.

Ví dụ:

~~~yaml
test_execution:
  test_id: checkout.new_flow.uses_v2
  run_id: ci-8421
  attempt: 1
  build: 4.8.2-rc.3
  flag:
    key: new-checkout
    value: true
    variant: treatment
    config_revision: cfg-104
    environment: staging
    context_alias: test-user-42
  expected: new checkout flow is selected
  actual: legacy flow was selected
  trace_id: trace-checkout-441
~~~

Đây là schema minh họa. Không đưa raw user attributes, token hoặc dữ liệu nhạy cảm vào report. Context alias và config revision phải đủ để tìm đúng evaluation record trong hệ thống có quyền truy cập.

## 40. Troubleshooting feature flag và test

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Test lúc pass lúc fail | Flag thay đổi giữa các run hoặc shared config | Ghi config revision, pin fixture và cô lập namespace |
| Flag on nhưng code vẫn chạy nhánh cũ | Context không match hoặc config chưa propagate | Kiểm tra evaluation detail, targeting và instance revision |
| Flag off nhưng side effect mới vẫn xảy ra | Code thực hiện side effect trước khi kiểm tra flag | Kiểm tra call path và assertion dependency |
| Một số worker nhận variant khác nhau | Assignment key không ổn định hoặc config lệch | Kiểm tra identity, hash key và config revision |
| Test pass riêng nhưng fail parallel | Các test bật/tắt cùng flag hoặc dùng chung user | Tách namespace, context và cleanup ownership |
| Provider lỗi làm request crash | Fallback chưa được định nghĩa hoặc xử lý sai | Kiểm tra default/cache/retry policy |
| Tắt flag nhưng user vẫn thấy feature | Cache/propagation hoặc session snapshot | Kiểm tra TTL, refresh và thời gian hiệu lực |
| Rollback flag nhưng dữ liệu vẫn không tương thích | Flag không undo persistence/side effect | Kiểm tra migration và recovery plan |
| Flag hết hạn nhưng test vẫn cần | Test phụ thuộc nhánh cũ hoặc cleanup chưa hoàn tất | Xác định release compatibility và cập nhật suite |
| Flag đã xóa nhưng build fail | Còn reference trong test/config/pipeline | Search toàn bộ source và configuration |
| Experiment metric không khớp cohort | Exposure event hoặc assignment sai | Kiểm tra assignment, event deduplication và context |
| Feature bật nhầm cho user không quyền | Dùng flag thay authorization | Sửa server-side permission và test negative path |

## 41. Những anti-pattern cần tránh

- **Chỉ test flag on:** bỏ sót regression ở nhánh off.
- **Chỉ assert evaluation result:** không xác minh application behavior.
- **Bật/tắt flag global trong parallel test:** tạo race và kết quả không deterministic.
- **Dùng dashboard production làm test fixture:** thay đổi ngoài kiểm soát và có rủi ro vận hành.
- **Coi flag là authorization:** có thể mở API hoặc dữ liệu trái phép.
- **Không định nghĩa default:** provider failure tạo hành vi không rõ.
- **Giả định propagation tức thì:** test sai khi cache/instance chưa đồng bộ.
- **Dùng sleep tùy ý cho rollout:** tăng thời gian và vẫn flaky.
- **Xóa nhánh off ngay khi rollout 100%:** bỏ mất rollback window hoặc compatibility.
- **Giữ release flag vô thời hạn:** tăng tổ hợp và chi phí suite.
- **Xóa test cùng lúc với flag mà không giữ regression:** mất lớp bảo vệ behavior mới.
- **Đánh giá percentage trên mẫu nhỏ:** kết luận sai về phân phối cohort.
- **Ghi raw identity/token vào report:** làm lộ dữ liệu nhạy cảm.
- **Tắt flag nhưng không kiểm tra state đã tạo:** bỏ qua data compatibility.
- **Không có owner/expiry:** flag debt không được xử lý.

## 42. Checklist vòng đời feature flag và test

**Khi tạo flag**

- [ ] Có key, purpose, type, owner và ngày review/expiry.
- [ ] Default và fallback được định nghĩa.
- [ ] Targeting context và precedence rõ ràng.
- [ ] Có test flag off, on, missing và provider failure theo risk.
- [ ] Authorization được kiểm tra độc lập.

**Khi bật và rollout**

- [ ] Build/commit được xác minh.
- [ ] Internal/canary cohort được xác định.
- [ ] Percentage assignment ổn định và có thể truy vết.
- [ ] Config propagation có SLA/contract.
- [ ] Technical và business metric có ngưỡng tiếp tục/dừng.
- [ ] Có owner và runbook rollback.

**Khi tắt hoặc rollback**

- [ ] Fallback branch hoạt động.
- [ ] Request/job đang chạy được xử lý theo policy.
- [ ] State, event và side effect vẫn tương thích.
- [ ] Mọi instance đã nhận config mới theo contract.
- [ ] Recovery/compensation được thực hiện nếu cần.

**Khi cleanup**

- [ ] Rollback window và release compatibility đã được review.
- [ ] Flag và nhánh code obsolete được xác định đầy đủ.
- [ ] Test flag-specific được loại bỏ hoặc chuyển đổi có kiểm soát.
- [ ] Regression test cho behavior chuẩn vẫn còn.
- [ ] CI, config, dashboard và docs không còn reference cũ.
- [ ] Owner xác nhận cleanup và lưu decision record.

Quản lý feature flag cùng vòng đời test giúp nhóm triển khai thay đổi từng bước mà vẫn giữ được kết quả kiểm thử tái lập. Hãy xác định default, targeting, thời điểm có hiệu lực và fallback; kiểm tra cả nhánh on/off cùng các trường hợp provider lỗi; dùng config snapshot và context riêng cho test; đặt tiêu chí mở rộng hoặc rollback dựa trên evidence; rồi cleanup flag và nhánh code khi đã hết nhu cầu vận hành. Test suite cần theo sát từng giai đoạn, giữ regression của behavior chuẩn và loại bỏ phần kiểm tra flag đã lỗi thời sau khi có quyết định được xác nhận.
