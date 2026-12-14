# Phân tích thay đổi để nhận diện phần có thể bị ảnh hưởng

> **Chương:** Mục đích các lượt chạy  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao phải phân tích ảnh hưởng trước khi chọn lượt kiểm thử?

Một nhóm phát triển nền tảng đặt vé xem phim nhận yêu cầu thay đổi: thời gian giữ ghế giảm từ 10 phút xuống 8 phút. Developer sửa hằng số trong booking service và cập nhật đồng hồ đếm ngược trên giao diện. Unit test của hàm thời hạn đều pass.

Liệu nhóm có thể chỉ chạy lại hai unit test vừa sửa rồi phát hành?

Chưa đủ. Thay đổi này có thể ảnh hưởng:
- Quy tắc server xác định thời điểm hết hạn.
- Tiến trình nền giải phóng ghế.
- API trả về thời hạn giữ chỗ.
- Giao diện đếm ngược và thông báo.
- Luồng thanh toán bắt đầu sát thời điểm hết hạn.
- Callback thanh toán đến muộn.
- Báo cáo hỗ trợ khách hàng và quy trình xử lý đơn treo.
- Test data, fixture, tài liệu và acceptance criteria.

Nếu chỉ kiểm tra đoạn mã được sửa trực tiếp, nhóm có thể bỏ sót failure ở thành phần phụ thuộc. Nếu chạy toàn bộ test suite cho mọi thay đổi nhỏ, thời gian và chi phí tăng, phản hồi chậm, nhiều test ít liên quan bị chạy lặp.

**Phân tích ảnh hưởng của thay đổi (change impact analysis)** là hoạt động xác định những hiện vật, chức năng, dữ liệu, thành phần, giao diện, quy trình và rủi ro có thể bị tác động bởi một thay đổi. Kết quả phân tích giúp chọn phạm vi kiểm thử phù hợp: xác nhận phần đã sửa, kiểm tra hồi quy các vùng liên quan và mở rộng khi mức rủi ro yêu cầu.

Mục tiêu không phải đoán chính xác mọi tác động. Mục tiêu là xây dựng một lập luận có căn cứ về:
1. Điều gì thay đổi?
2. Những gì phụ thuộc trực tiếp hoặc gián tiếp?
3. Failure nào có thể xuất hiện?
4. Bằng chứng nào cần thu thập?
5. Lượt kiểm thử nào cần chạy, ở đâu và theo thứ tự nào?
6. Điều gì vẫn chưa được kiểm chứng?

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích mục đích và đầu ra của change impact analysis.
- Phân loại thay đổi về yêu cầu, mã, cấu hình, dữ liệu, dependency và hạ tầng.
- Truy vết từ thay đổi tới thành phần, API, dữ liệu, hành trình và test case có liên quan.
- Phân biệt ảnh hưởng trực tiếp, ảnh hưởng gián tiếp và vùng có rủi ro dù không có liên kết rõ.
- Chọn confirmation test, targeted regression, broader regression hoặc smoke test theo mục tiêu.
- Ưu tiên test theo tác động, khả năng xảy ra, độ không chắc chắn và chất lượng bằng chứng.
- Ghi nhận giả định, vùng không kiểm tra, lý do chọn test và rủi ro tồn dư.

## 2. Change impact analysis là gì và không phải là gì?

Phân tích ảnh hưởng bắt đầu từ một thay đổi đã được mô tả đủ rõ, rồi lần theo các quan hệ có thể làm hành vi hoặc chất lượng sản phẩm thay đổi.

| Hoạt động | Câu hỏi | Ví dụ |
|---|---|---|
| Change analysis | Thay đổi cụ thể là gì và vì sao? | Thời gian giữ ghế đổi từ 10 xuống 8 phút theo quyết định nghiệp vụ. |
| Impact analysis | Những hiện vật và hành vi nào có thể bị ảnh hưởng? | Booking service, scheduler, API, UI, payment callback, báo cáo. |
| Risk assessment | Nếu vùng đó sai, hậu quả và khả năng xảy ra thế nào? | Ghế bị mở sớm, khách mất ghế khi thanh toán, callback tạo trạng thái không nhất quán. |
| Test selection | Bằng chứng nào có thể phát hiện failure liên quan? | Unit test mốc thời gian, integration test hết hạn, system test thanh toán sát hạn. |
| Test execution | Các test được chọn có đạt expected result không? | Ghi pass/fail/blocked/not run theo build và môi trường. |

Change impact analysis **không phải**:
- Chỉ đọc dòng code được sửa.
- Chạy mọi test mà không có lý do hoặc ưu tiên.
- Chỉ dựa vào danh sách file trong commit.
- Khẳng định những vùng không được liệt kê chắc chắn không bị ảnh hưởng.
- Thay thế review yêu cầu, phân tích rủi ro hoặc đánh giá release.
- Một lần làm xong rồi bỏ qua khi có thay đổi mới trong cùng nhánh phát triển.

Phân tích tốt là quá trình lặp: khi review code, test, defect hoặc thay đổi mới tạo thêm thông tin, nhóm cập nhật bản đồ ảnh hưởng và phạm vi kiểm thử.

## 3. Xác định chính xác thay đổi

Trước khi tìm vùng ảnh hưởng, phải hiểu thay đổi. Mô tả “cải thiện quy trình giữ ghế” không đủ để lựa chọn test.

### 3.1. Thông tin cần thu thập

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Change ID | Mã yêu cầu, ticket, pull request hoặc release note nào? |
| Lý do | Nhu cầu người dùng, defect, bảo mật, hiệu năng hay thay đổi kỹ thuật? |
| Hành vi trước/sau | Trước thay đổi hệ thống làm gì, sau thay đổi phải làm gì? |
| Phạm vi | Module, API, nền tảng, tenant, nhóm người dùng nào? |
| Điều kiện | Khi nào hành vi mới được áp dụng? Có feature flag hay cấu hình không? |
| Tương thích | Consumer, dữ liệu hoặc client cũ có tiếp tục hoạt động không? |
| Phụ thuộc | Dịch vụ, thư viện, nhà cung cấp hoặc môi trường nào liên quan? |
| Ràng buộc | Deadline, chính sách, tiêu chuẩn, SLA hoặc yêu cầu pháp lý nào áp dụng? |
| Người xác nhận | Ai sở hữu yêu cầu, thiết kế và quyết định chấp nhận rủi ro? |

### 3.2. So sánh trạng thái trước và sau

Ví dụ change request:

**CR-HOLD-08 — thay thời hạn giữ ghế từ 10 phút thành 8 phút.**

- Trước: server đặt \`expiresAt = heldAt + 10 phút\`.
- Sau: server đặt \`expiresAt = heldAt + 8 phút\`.
- UI hiển thị thời gian còn lại dựa trên thời điểm hết hạn do server trả về.
- Khi hết hạn, ghế có thể được giữ lại theo quy tắc nghiệp vụ.
- Thanh toán đã bắt đầu trước thời hạn cần được xử lý theo chính sách được duyệt.
- Callback thanh toán đến sau thời điểm hết hạn cần có quy tắc rõ ràng.

Câu hỏi còn mở: nếu khách bắt đầu thanh toán ở phút thứ 7:59 nhưng callback thành công ở phút thứ 8:05 thì đơn được xử lý thế nào? Không tự giả định kết quả. Đây là điểm cần người sở hữu nghiệp vụ quyết định trước khi viết expected result.

### 3.3. Phân biệt thay đổi hành vi và thay đổi nội bộ

- **Thay đổi hành vi:** người dùng hoặc consumer quan sát kết quả khác trước.
- **Thay đổi nội bộ:** refactor, tối ưu hoặc thay cấu trúc nhưng mục tiêu là giữ nguyên hành vi bên ngoài.
- **Thay đổi cấu hình:** hành vi có thể thay đổi theo môi trường, tenant, feature flag hoặc giá trị triển khai.
- **Thay đổi dependency:** thư viện, runtime, API đối tác hoặc phiên bản dịch vụ thay đổi.
- **Thay đổi dữ liệu:** schema, migration, dữ liệu mặc định hoặc quy tắc chuyển đổi.
- **Thay đổi hạ tầng:** network, queue, storage, database, container hoặc quyền truy cập.

Một refactor không đổi yêu cầu vẫn có rủi ro regression. Một thay đổi cấu hình không sửa mã ứng dụng vẫn có thể ảnh hưởng rộng tới runtime.

## 4. Những lớp hiện vật cần lần theo

Một thay đổi có thể lan qua nhiều lớp. Hãy lần theo cả chiều từ nhu cầu xuống triển khai và chiều từ thành phần lên hành trình người dùng.

~~~mermaid
flowchart TD
    A["Change request / defect / requirement"] --> B["Yêu cầu và acceptance criteria"]
    B --> C["Thiết kế, kiến trúc, state model"]
    C --> D["Code, module, service, API"]
    D --> E["Cấu hình, dependency, dữ liệu"]
    E --> F["Build, deployment, môi trường"]
    F --> G["Hành trình người dùng và vận hành"]
    G --> H["Test cases, suites, evidence"]
    H --> I["Risk assessment và quyết định test run"]
~~~

Sơ đồ là đường truy vết khái quát. Trong dự án thật, các lớp có thể phụ thuộc qua lại và thay đổi song song.

### 4.1. Yêu cầu và tiêu chí chấp nhận

Kiểm tra:
- Requirement nào được thêm, sửa, xóa hoặc làm rõ?
- Acceptance criteria nào đổi expected result?
- Có use case, quy tắc ngoại lệ hoặc trạng thái mới?
- Có requirement khác dựa trên hành vi cũ không?
- Tài liệu hướng dẫn, hợp đồng và nội dung giao diện có cần cập nhật?

Ví dụ thời hạn giữ ghế giảm xuống 8 phút có thể làm thay đổi tiêu chí “khách có 10 phút hoàn tất thanh toán”, nội dung thông báo, quy trình hỗ trợ và kỳ vọng của đối tác.

### 4.2. Kiến trúc, thành phần và giao diện

Kiểm tra:
- Module gọi trực tiếp thành phần đã đổi.
- Consumer/provider của API hoặc event.
- Interface, schema, payload, error code và version.
- Transaction, retry, timeout, cache và concurrency.
- Luồng đồng bộ/bất đồng bộ và các tác vụ nền.

Ví dụ booking service đổi thời hạn có thể tác động scheduler giải phóng ghế, payment service kiểm tra trạng thái, ticket service nhận event và client sử dụng API.

### 4.3. Mã nguồn và cấu trúc triển khai

Không chỉ nhìn file đã sửa. Kiểm tra:
- Hàm/class/module trực tiếp thay đổi.
- Caller, callee và shared library.
- Feature flag, config key và giá trị mặc định.
- Dependency được nâng phiên bản.
- Build script, container image, migration và deployment manifest.
- Các nhánh xử lý lỗi hoặc fallback.

Một hàm dùng chung có thể được gọi từ nhiều tính năng khác. Thay đổi một shared library có thể ảnh hưởng consumer không nằm trong cùng ticket.

### 4.4. Dữ liệu và trạng thái lưu trữ

Kiểm tra:
- Schema, kiểu dữ liệu, constraint, index và migration.
- Dữ liệu lịch sử có cần chuyển đổi không?
- Giá trị mặc định có thay đổi không?
- Cache, search index, event store hoặc materialized view có thể lỗi thời không?
- Có dữ liệu mới/thiếu/null/biên cần xử lý?
- Rollback có bảo toàn dữ liệu không?

Ví dụ nếu thay đơn vị lưu thời gian từ phút sang timestamp tuyệt đối, cần kiểm tra cả bản ghi cũ, timezone, migration, cache và báo cáo. Không thể chỉ test giá trị mới được tạo.

### 4.5. Giao diện người dùng và quy trình vận hành

Kiểm tra:
- Màn hình, thông báo, email, SMS và tài liệu hỗ trợ.
- Người dùng có thể hiểu trạng thái mới không?
- Nhân viên hỗ trợ có cần hướng dẫn hoặc công cụ tra cứu mới?
- Monitoring/alert có ngưỡng cũ không?
- Runbook, dashboard và quy trình xử lý sự cố có cần cập nhật?
- Thao tác rollback hoặc disable feature có còn phù hợp?

### 4.6. Test asset và bằng chứng

Kiểm tra:
- Test case nào dùng hằng số hoặc expected result cũ?
- Fixture, mock, stub và contract có thời hạn cũ?
- Test data có timestamp hoặc trạng thái phụ thuộc thời gian?
- Automated suite có selector hoặc assertion liên quan UI?
- Test environment có cấu hình/flag khác?
- Report, checklist và tài liệu nghiệm thu có nội dung lỗi thời?

Một test có thể vẫn pass nhưng không còn kiểm tra đúng yêu cầu mới. Vì vậy cần xem cả nội dung test, không chỉ trạng thái lần chạy trước.

## 5. Truy vết phụ thuộc và xác định vùng ảnh hưởng

Impact analysis hiệu quả dựa trên nhiều nguồn thông tin, không chỉ một công cụ.

### 5.1. Nguồn truy vết

- Requirement ID và acceptance criteria.
- Ma trận requirement–risk–test.
- Sơ đồ kiến trúc và dependency.
- API/event contract.
- Code ownership, import/call graph và repository search.
- Pull request, commit diff và release note.
- Schema/migration và cấu hình triển khai.
- Lịch sử defect/incident.
- Monitoring, trace và log ở môi trường đại diện.
- Phản hồi từ developer, QA, product, vận hành và đối tác.

Mỗi nguồn có giới hạn. Code search có thể không tìm được quan hệ qua message broker hoặc reflection; sơ đồ kiến trúc có thể cũ; ma trận truy vết có thể thiếu cập nhật. Hãy đối chiếu nhiều nguồn và ghi độ tin cậy của nhận định.

### 5.2. Ảnh hưởng trực tiếp và gián tiếp

| Loại ảnh hưởng | Mô tả | Ví dụ |
|---|---|---|
| **Trực tiếp** | Thành phần hoặc hành vi được sửa. | Hàm tính \`expiresAt\`. |
| **Phụ thuộc gần** | Thành phần gọi hoặc tiêu thụ kết quả đã đổi. | Booking API trả thời hạn; UI dùng thời hạn đó. |
| **Phụ thuộc xa** | Thành phần ở phía sau luồng hoặc tác vụ nền. | Scheduler, payment callback, ticket delivery. |
| **Dữ liệu/trạng thái** | Dữ liệu được đọc/ghi hoặc chuyển đổi. | Hold record, order status, event timestamp. |
| **Quy trình/người dùng** | Nhiệm vụ, hướng dẫn hoặc quyết định vận hành thay đổi. | Nhân viên hỗ trợ xử lý đơn thanh toán sát hạn. |
| **Rủi ro chưa có liên kết rõ** | Không có quan hệ trực tiếp trong sơ đồ nhưng failure có thể lan tới. | Callback đến trễ hoặc lệch đồng hồ giữa service. |

### 5.3. Đồ thị phụ thuộc minh họa

~~~mermaid
flowchart LR
    CR["CR-HOLD-08<br/>8 phút thay vì 10"] --> SVC["Booking Service"]
    SVC --> API["Booking API"]
    SVC --> JOB["Expiry Scheduler"]
    SVC --> DB[("Hold / Order DB")]
    API --> UI["Web / Mobile"]
    DB --> PAY["Payment Callback"]
    PAY --> TICKET["Ticket Service"]
    DB --> REPORT["Support / Finance Reports"]
    UI --> E2E["Purchase Journey Tests"]
    JOB --> INT["Expiry Integration Tests"]
    PAY --> RETRY["Payment Retry Tests"]
~~~

Đồ thị giúp đặt câu hỏi và tìm test liên quan. Nó không chứng minh mọi quan hệ đã được liệt kê; cần kiểm tra kiến trúc và implementation thực tế.

### 5.4. Gắn mức tin cậy cho kết luận ảnh hưởng

Có thể ghi:
- **Confirmed:** có liên kết trực tiếp được xác minh bằng code, contract hoặc tài liệu hiện hành.
- **Likely:** có quan hệ phụ thuộc hợp lý nhưng chưa xác nhận hết đường đi.
- **Possible:** rủi ro có cơ sở nhưng chưa tìm được liên kết cụ thể.
- **Unknown:** thiếu thông tin hoặc dependency chưa thể kiểm tra.

Đừng loại vùng “possible/unknown” khỏi phạm vi chỉ vì chưa có bằng chứng. Với hậu quả nghiêm trọng, thiếu thông tin có thể là lý do để mở rộng kiểm thử hoặc yêu cầu chuyên gia xác nhận.

## 6. Phân tích theo loại thay đổi

### 6.1. Thay đổi yêu cầu hoặc quy tắc nghiệp vụ

Câu hỏi:
- Tiêu chí nào thay đổi?
- Vai trò và luồng nào chịu ảnh hưởng?
- Có ngoại lệ hoặc quy tắc cũ nào không còn đúng?
- Nội dung UI, thông báo và tài liệu có cần cập nhật?
- Test nào đang xác minh hành vi cũ?

Ví dụ: đổi quy tắc mã giảm giá từ áp dụng trên toàn đơn sang chỉ áp dụng cho một nhóm sản phẩm. Cần xem giá tổng, thuế/phí, checkout, API, báo cáo, hoàn tiền và test tương thích đơn cũ.

### 6.2. Thay đổi mã hoặc refactor

Câu hỏi:
- API/hành vi public có giữ nguyên?
- Hàm dùng chung được gọi ở đâu?
- Kiểu dữ liệu, exception và side effect có thay đổi?
- Có thay đổi thứ tự xử lý hoặc tính đồng thời?
- Có đường đi lỗi mới?

Refactor được tuyên bố “không đổi hành vi” vẫn cần test regression ở vùng sử dụng chung và các invariant quan trọng.

### 6.3. Thay đổi API hoặc event contract

Kiểm tra:
- Request/response/message schema.
- Trường bắt buộc/tùy chọn, kiểu dữ liệu và giá trị mặc định.
- Error code và semantics.
- Versioning, backward compatibility và consumer cũ.
- Retry, idempotency, ordering và duplicate delivery.
- Contract test và integration test của provider/consumer.

Một thay đổi tên trường có thể không ảnh hưởng provider test nhưng làm consumer cũ không parse được. Vì vậy phải xác định tất cả consumer trong phạm vi.

### 6.4. Thay đổi cấu hình hoặc feature flag

Kiểm tra:
- Giá trị mặc định, override theo môi trường/tenant.
- Flag bật/tắt, rollout percentage và trạng thái fallback.
- Secret, quyền, certificate và network policy.
- Khác biệt giữa staging và production.
- Hành vi khi thiếu hoặc sai cấu hình.

Thay đổi config có thể tạo một tổ hợp trạng thái mới mà code test trước đây chưa chạy.

### 6.5. Thay đổi database hoặc dữ liệu

Kiểm tra:
- Migration lên/xuống.
- Dữ liệu cũ và mới cùng tồn tại.
- Null/default, constraint và uniqueness.
- Transaction, locking và isolation.
- Backup/restore và rollback.
- Báo cáo, cache, search index và consumer đọc dữ liệu.

Nếu thay đổi có thể mất hoặc biến đổi dữ liệu, cần kiểm thử migration trên bản sao đại diện và có phương án phục hồi được duyệt.

### 6.6. Thay đổi dependency, runtime hoặc hạ tầng

Kiểm tra:
- API/behavior của thư viện mới.
- Runtime, compiler, browser hoặc OS được hỗ trợ.
- Security advisory và cấu hình mặc định.
- Network, DNS, TLS, storage, queue và resource limits.
- Hiệu năng, timeout, retry và khả năng phục hồi.
- Pipeline, image và deployment.

Nâng phiên bản database driver có thể ảnh hưởng mapping, transaction hoặc pool kết nối dù business code không đổi.

## 7. Từ impact map đến danh sách test cần chạy

Không phải vùng bị ảnh hưởng nào cũng cần cùng một loại test. Chọn test dựa trên câu hỏi, ranh giới và failure cần phát hiện.

### 7.1. Các nhóm lượt chạy

| Lượt kiểm thử | Mục đích | Khi phù hợp |
|---|---|---|
| **Static/review checks** | Phát hiện vấn đề cấu trúc, logic đáng ngờ, contract hoặc cấu hình. | Ngay sau thay đổi yêu cầu/thiết kế/mã/cấu hình. |
| **Confirmation testing / retest** | Xác nhận defect cụ thể đã được sửa. | Sau khi có bản sửa cho failure đã biết. |
| **Targeted regression** | Kiểm tra các hành vi có liên quan trực tiếp/gián tiếp tới thay đổi. | Khi impact map xác định được vùng bị ảnh hưởng. |
| **Broader regression** | Kiểm tra rộng hơn để tìm tác động ngoài dự kiến. | Thay đổi shared component, contract, data model hoặc vùng rủi ro cao. |
| **Smoke/sanity test** | Xác nhận build/môi trường và luồng cốt lõi đủ ổn định để tiếp tục. | Sau deploy, config change hoặc build mới. |
| **Non-functional tests** | Đánh giá hiệu năng, bảo mật, khả năng phục hồi, tương thích. | Khi thay đổi có thể ảnh hưởng thuộc tính chất lượng tương ứng. |
| **Acceptance/validation** | Kiểm tra lại nhiệm vụ và nhu cầu người dùng khi hành vi/luồng thay đổi. | Khi thay đổi tác động UX, chính sách hoặc quy trình nghiệp vụ. |

Các nhóm có thể chồng lấn. Ví dụ một test API vừa là targeted regression vừa cung cấp bằng chứng cho contract; cần ghi mục đích chính và tiêu chí đánh giá.

### 7.2. Phân biệt retest và regression

- **Retest/confirmation:** chạy lại trường hợp đã phát hiện defect để xác nhận lỗi cụ thể không còn.
- **Regression:** chạy test liên quan để kiểm tra thay đổi không gây lỗi mới ở vùng khác.

Ví dụ sửa điều kiện hết hạn:
- Retest: ghế hết hạn đúng theo thời gian mới.
- Regression: ghế đang giữ chưa hết hạn vẫn không bị giải phóng; khách khác không thể giữ trùng; luồng thanh toán và phát hành vé vẫn hoạt động.

Retest pass không tự động chứng minh không có regression.

### 7.3. Chọn cấp độ kiểm thử phù hợp

| Vùng ảnh hưởng | Test level có thể cần | Ví dụ |
|---|---|---|
| Hàm tính thời hạn | Unit/component | Trước, đúng và sau mốc hết hạn. |
| Booking service + database | Integration | Transaction, concurrency, scheduler và trạng thái lưu. |
| Booking–payment–ticket | Integration/system | Callback muộn, retry và đối soát. |
| Hành trình khách mua vé | System/acceptance | Người dùng hiểu trạng thái và hoàn tất mua. |
| Vận hành và hỗ trợ | Operational acceptance | Alert, runbook, tra cứu đơn treo và rollback. |

Không chạy test ở cấp cao chỉ vì thay đổi có vẻ quan trọng. Chọn ranh giới có thể quan sát failure với bằng chứng đáng tin; bổ sung cấp rộng hơn khi có rủi ro tích hợp hoặc trải nghiệm.

## 8. Ưu tiên test theo rủi ro thay đổi

Impact analysis tạo ra danh sách vùng có thể bị ảnh hưởng. Risk assessment giúp quyết định vùng nào cần test trước và mức độ sâu.

### 8.1. Các yếu tố ưu tiên

- **Tác động:** mất tiền, mất dữ liệu, vi phạm quyền, gián đoạn, sai kết quả nghiệp vụ.
- **Khả năng/phơi nhiễm:** tần suất sử dụng, số người dùng, số giao dịch, điều kiện kích hoạt.
- **Độ lan truyền:** số thành phần/consumer phụ thuộc.
- **Độ phức tạp:** concurrency, bất đồng bộ, retry, trạng thái phân tán.
- **Độ mới:** code/dependency/config vừa thay đổi hoặc ít được kiểm chứng.
- **Độ tin cậy bằng chứng:** test cũ có còn phù hợp, môi trường có đại diện, oracle có rõ?
- **Khả năng phát hiện sau phát hành:** monitoring có thể phát hiện sớm và phục hồi không?

Có thể dùng thang High/Medium/Low theo quy ước nhóm. Nếu dùng điểm số, phải thống nhất cách chấm và không xem điểm như xác suất chính xác khi thiếu dữ liệu.

### 8.2. Ma trận ưu tiên minh họa

| Vùng ảnh hưởng | Tác động nếu sai | Độ tin cậy hiện tại | Ưu tiên |
|---|---|---|---|
| Server expiry và giải phóng ghế | Cao: bán trùng hoặc mất ghế | Chưa có test tại mốc 8 phút | Rất cao |
| Payment callback sát thời hạn | Cao: thu tiền/đơn không nhất quán | Quy tắc chưa rõ | Rất cao; làm rõ trước khi chốt expected |
| UI countdown | Trung bình/cao: hiểu sai trạng thái | Có UI test cũ với 10 phút | Cao |
| Báo cáo hỗ trợ | Trung bình: khó xử lý khách | Chưa xác định consumer | Trung bình; điều tra ảnh hưởng |
| Màu sắc biểu tượng ít dùng | Thấp nếu không ảnh hưởng nhận biết | Có regression ổn định | Thấp hơn |

Đây là ví dụ. Nhóm phải dựa vào bối cảnh sản phẩm và dữ liệu thực tế để ưu tiên.

### 8.3. Khi nào nên mở rộng regression?

Cân nhắc broader regression khi:
- Thay đổi shared library hoặc component được nhiều luồng sử dụng.
- API/event contract thay đổi hoặc có consumer chưa xác định.
- Schema/migration ảnh hưởng dữ liệu lịch sử.
- Thay đổi concurrency, transaction, retry hoặc trạng thái bất đồng bộ.
- Impact map có nhiều vùng “possible/unknown”.
- Test hiện tại không đủ bao phủ đường phụ thuộc.
- Defect trước đó cho thấy phạm vi ảnh hưởng đã bị đánh giá thấp.

## 9. Ví dụ hoàn chỉnh: thời hạn giữ ghế giảm từ 10 xuống 8 phút

### 9.1. Change record

**CR-HOLD-08:** đổi thời hạn giữ ghế từ 10 phút thành 8 phút.

**Mục tiêu:** giảm thời gian ghế bị chiếm khi khách không tiếp tục thanh toán.

**Điều kiện nghiệp vụ cần xác nhận:**
- Mốc bắt đầu tính thời hạn là thời điểm server xác nhận giữ thành công.
- Quy tắc tại đúng thời điểm hết hạn.
- Thanh toán đã bắt đầu trước hết hạn nhưng callback đến muộn.
- Hành vi khi server hoặc scheduler chậm.
- Thông tin hiển thị cho khách và nhân viên hỗ trợ.

### 9.2. Bản đồ ảnh hưởng

| Hiện vật/vùng | Quan hệ với thay đổi | Failure có thể xảy ra |
|---|---|---|
| Hold policy/config | Thay đổi trực tiếp | Giá trị vẫn là 10 ở một môi trường. |
| Booking service | Tính expiresAt | Tính sai mốc hoặc timezone. |
| Expiry scheduler | Giải phóng ghế | Giải phóng sớm/muộn hoặc xử lý lặp. |
| Booking API | Trả thời hạn | API trả giá trị không đồng nhất với server. |
| Web/mobile UI | Countdown và thông báo | Hiển thị 8 phút nhưng server dùng 10 phút. |
| Payment callback | Xác nhận giao dịch muộn | Đơn ở trạng thái không nhất quán. |
| Database | Lưu hold/order state | Record hết hạn không được cập nhật hoặc bị ghi đè. |
| Support/report | Tra cứu trạng thái | Nhân viên hiểu sai lý do ghế được mở lại. |
| Test fixture | Timestamp/expected result | Test dùng thời hạn cũ hoặc phụ thuộc đồng hồ thật. |

### 9.3. Danh sách test được chọn

| Test ID | Loại/lượt chạy | Điều kiện | Expected result |
|---|---|---|---|
| HOLD-UNIT-01 | Unit confirmation | Server tạo hold tại T0 | expiresAt bằng T0 + 8 phút theo quy tắc. |
| HOLD-UNIT-02 | Unit boundary | Kiểm tra trước/đúng/sau thời điểm hết hạn | Trạng thái theo chính sách đã duyệt tại từng mốc. |
| HOLD-INT-03 | Integration | Scheduler xử lý hold hết hạn | Ghế được giải phóng đúng một lần, trạng thái nhất quán. |
| HOLD-INT-04 | Integration/concurrency | Hai khách yêu cầu ghế sau khi hold hết hạn | Tối đa một lượt giữ mới hợp lệ. |
| PAY-INT-05 | Integration | Callback thành công đến sát hoặc sau expiry | Xử lý theo quy tắc thanh toán đã được nghiệp vụ xác nhận; không tạo giao dịch/vé trùng. |
| HOLD-API-06 | API regression | Client gọi endpoint giữ ghế | Response và timestamp phản ánh chính sách mới. |
| HOLD-UI-07 | UI regression | Khách xem countdown | UI dùng thời điểm hết hạn từ server, hiển thị rõ chưa thanh toán. |
| HOLD-E2E-08 | System regression | Khách giữ, thanh toán và nhận vé | Hành trình đúng; không mất ghế trước thời điểm hợp lệ. |
| OPS-09 | Operational acceptance | Đơn giữ ghế bị treo | Alert và runbook hỗ trợ tra cứu/đối soát. |

Nếu quy tắc callback muộn chưa được quyết định, HOLD/PAY-INT-05 chưa có expected result đáng tin cậy. Ghi “pending clarification” và làm rõ trước khi đánh dấu pass.

### 9.4. Thứ tự chạy đề xuất

1. Review yêu cầu, config và code diff; làm rõ quy tắc callback.
2. Chạy syntax/build/static checks và unit tests cho tính thời hạn.
3. Chạy integration test scheduler, database và concurrency.
4. Chạy API/UI regression cho thời hạn hiển thị.
5. Chạy system test hành trình mua vé và callback.
6. Chạy operational test nếu alert/runbook bị ảnh hưởng.
7. Tổng hợp defect, test blocked/not run và rủi ro tồn dư trước release review.

Thứ tự có thể điều chỉnh theo dependency và thời gian. Nếu môi trường payment sandbox chưa sẵn sàng, ghi test blocked và xác định phương án kiểm thử đại diện; không biến blocked thành pass.

## 10. Phân tích thay đổi khi không có ma trận truy vết hoàn chỉnh

Không phải dự án nào cũng có dependency graph hoặc traceability cập nhật. Có thể bắt đầu bằng cách thu thập thông tin có cấu trúc:

1. Đọc change request và acceptance criteria.
2. Hỏi developer về module, caller, shared component và dependency.
3. Kiểm tra commit/PR diff để xác định file, symbol và config thay đổi.
4. Tìm các nơi sử dụng API, event, model hoặc key liên quan.
5. Xem lịch sử defect/incident của vùng đó.
6. Hỏi vận hành về job, alert, dashboard và quy trình phụ thuộc.
7. Xác định test case đang dùng hành vi/giá trị cũ.
8. Ghi các liên kết đã xác nhận, giả thuyết và vùng chưa rõ.
9. Chọn test theo rủi ro, rồi cập nhật impact map khi có kết quả.

### 10.1. Không nhầm file diff với phạm vi ảnh hưởng

Một commit sửa một file có thể ảnh hưởng nhiều luồng nếu file đó là shared utility. Ngược lại, một pull request sửa nhiều file tài liệu/generated code có thể chỉ thay đổi một hành vi nhỏ.

Dùng diff như **điểm khởi đầu**, không phải kết luận cuối. Hãy lần theo:
- Ai gọi hàm/API đã đổi?
- Ai tiêu thụ dữ liệu/event?
- Thành phần nào dùng chung config?
- Hành vi nào phụ thuộc giá trị mặc định?
- Test nào mô phỏng dependency đó?
- Người dùng/quy trình nào nhìn thấy kết quả?

### 10.2. Ghi giả định và unknown

Mẫu bảng đơn giản:

| Vùng | Bằng chứng hiện có | Độ tin cậy | Việc cần làm |
|---|---|---|---|
| Booking API | Contract và code diff xác nhận dùng expiresAt | Confirmed | Chạy API regression. |
| Scheduler | Developer xác nhận đọc cùng trường thời hạn | Likely | Review query/job và integration test. |
| Báo cáo tài chính | Chưa tìm thấy consumer trong repository | Unknown | Hỏi owner báo cáo và kiểm tra nguồn dữ liệu. |
| Mobile app cũ | Có thể cache thời hạn trong client | Possible | Kiểm tra phiên bản client và hành vi tương thích. |

Không được bỏ qua unknown chỉ vì không có bằng chứng ngay. Mức độ rủi ro quyết định cần điều tra thêm hay có thể chấp nhận giới hạn.

## 11. Thay đổi khẩn cấp và hotfix

Hotfix thường có thời gian hạn chế, nhưng vẫn cần phân tích ảnh hưởng tối thiểu có căn cứ.

### 11.1. Quy trình rút gọn

- Xác định failure hoặc mục tiêu sửa.
- Xác định thành phần và đường đi trực tiếp.
- Tìm shared dependency, dữ liệu và config liên quan.
- Chọn confirmation test cho defect gốc.
- Chọn targeted regression cho hành vi lân cận.
- Chạy smoke test sau deploy.
- Ghi test chưa chạy và rủi ro còn lại.
- Bố trí monitoring/rollback và người quyết định.

### 11.2. Không bỏ qua tính toàn vẹn dữ liệu và bảo mật

Hotfix sửa một lỗi nhỏ về UI có thể không cần full performance suite. Nhưng hotfix thay transaction, quyền, migration hoặc xử lý tiền cần test tương ứng với hậu quả. “Khẩn cấp” không phải lý do để bỏ qua mọi bằng chứng; nó là lý do phải ưu tiên chính xác và công khai phần chưa kiểm tra.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ chạy test của file vừa sửa | Bỏ sót caller, consumer và hành trình phụ thuộc. | Truy vết dependency trực tiếp/gián tiếp. |
| Chạy toàn bộ suite cho mọi thay đổi | Tốn thời gian, phản hồi chậm, khó ưu tiên. | Chọn test theo impact map và risk. |
| Chỉ dựa vào commit diff | Không thấy cấu hình, consumer ngoài repo, quy trình và dữ liệu. | Kết hợp diff với kiến trúc, contract, traceability và stakeholder. |
| Cho rằng refactor không cần regression | Shared behavior có thể đổi ngoài ý muốn. | Kiểm tra contract và regression vùng sử dụng chung. |
| Không xem test data/fixture | Test vẫn dùng giá trị hoặc trạng thái cũ. | Truy vết cả test asset và dữ liệu. |
| Không làm rõ quy tắc nghiệp vụ | Expected result được đoán, kết luận không đáng tin. | Ghi câu hỏi mở và owner quyết định. |
| Coi vùng không tìm thấy liên kết là không ảnh hưởng | Dependency ẩn hoặc tác động vận hành bị bỏ sót. | Ghi unknown và đánh giá theo hậu quả. |
| Chỉ chạy retest | Defect gốc hết nhưng regression vẫn tồn tại. | Bổ sung targeted regression theo vùng ảnh hưởng. |
| Coi test blocked là đã được kiểm tra | Tạo khoảng trống bằng chứng. | Báo blocked, owner, phương án và điều kiện gỡ chặn. |
| Không cập nhật impact map khi có finding mới | Test plan không theo kịp hiểu biết mới. | Lặp lại phân tích khi có bằng chứng hoặc thay đổi mới. |

## 13. Bài tập thực hành

### Tình huống

Một ứng dụng thương mại điện tử thay đổi cách tính phí giao hàng:
- Trước đây phí cố định 25.000 đồng.
- Sau thay đổi, phí phụ thuộc khu vực, trọng lượng và chương trình miễn phí vận chuyển.
- API checkout được sửa; bảng cấu hình vùng giao hàng được bổ sung.
- UI hiển thị phí trước khi khách xác nhận.
- Đơn cũ vẫn cần giữ nguyên tổng tiền đã chốt.

**Yêu cầu:**

1. Liệt kê các lớp hiện vật cần phân tích ảnh hưởng.
2. Phân biệt vùng ảnh hưởng trực tiếp và gián tiếp.
3. Nêu ít nhất năm failure/rủi ro có thể xảy ra.
4. Chọn test run: confirmation, targeted regression, broader regression, smoke hoặc acceptance.
5. Viết một impact matrix gồm vùng, rủi ro, test và mức ưu tiên.
6. Nêu thông tin còn thiếu cần hỏi product/business trước khi chốt expected result.

### Gợi ý lời giải

Các vùng cần xem:
- Requirement và acceptance criteria về khu vực, trọng lượng, điều kiện miễn phí.
- Pricing/checkout service và API contract.
- Bảng cấu hình vùng, migration và dữ liệu đơn cũ.
- UI hiển thị phí và tổng tiền.
- Payment amount, invoice, báo cáo và hoàn tiền.
- Mobile/web client, cache và feature flag.
- Test fixture, mock và regression suite.

Rủi ro:
- Chọn sai vùng giao hàng.
- Đơn vị trọng lượng hoặc ngưỡng làm tròn không nhất quán.
- Mã miễn phí vận chuyển áp dụng sai điều kiện.
- UI hiển thị một phí nhưng API thu phí khác.
- Đơn cũ bị tính lại theo quy tắc mới.
- Payment/invoice/report không khớp tổng tiền.
- Cache cấu hình vùng khiến môi trường hoặc khách khác nhau có kết quả sai.

Test run:
- Confirmation test cho defect cụ thể nếu thay đổi được thực hiện để sửa lỗi.
- Targeted regression cho phân vùng khu vực, trọng lượng, mã miễn phí và API checkout.
- Broader regression cho payment, invoice, order history và refund nếu shared calculation được dùng ở nhiều luồng.
- Smoke sau deploy để xác nhận checkout cơ bản hoạt động.
- Acceptance test với nghiệp vụ/khách hàng đại diện để xác nhận quy tắc và cách hiển thị dễ hiểu.

Cần làm rõ: định nghĩa trọng lượng tính phí, cách xử lý ngưỡng, khu vực ngoại lệ, thời điểm khóa phí, điều kiện cộng dồn khuyến mãi và cách bảo toàn đơn cũ. Không tự điền expected result khi các quy tắc này chưa được duyệt.

## 14. Mẫu change impact record

~~~text
CHANGE IMPACT RECORD

CHANGE
- Change ID / ticket:
- Lý do và owner:
- Hành vi trước:
- Hành vi sau:
- Phạm vi / release / feature flag:

AFFECTED ITEMS
- Requirement / acceptance criteria:
- Architecture / component / service:
- API / event / dependency:
- Code / config / infrastructure:
- Data / schema / migration:
- UI / user journey / operations:
- Test case / fixture / automation:

IMPACT AND RISK
- Direct impact:
- Indirect impact:
- Possible / unknown areas:
- Failure modes:
- Severity / likelihood / exposure:
- Evidence and confidence:

TEST SELECTION
- Static review/checks:
- Confirmation test:
- Targeted regression:
- Broader regression:
- Smoke / non-functional / acceptance:
- Test data / environment:
- Expected results / oracle:

DECISION
- Tests selected and rationale:
- Tests not selected and rationale:
- Blocked / not run:
- Residual risks:
- Owner / due date:
- Approval / release condition:
~~~

Record này có thể nằm trong ticket, change request hoặc test plan. Không cần tạo thêm file riêng nếu quy trình dự án đã có nơi ghi nhận phù hợp.

## 15. Checklist phân tích ảnh hưởng trước khi chạy test

### Hiểu thay đổi
- [ ] Có change ID, lý do, owner và mô tả trước/sau?
- [ ] Hành vi mới và điều kiện áp dụng đã rõ?
- [ ] Quy tắc nghiệp vụ, ngoại lệ và tương thích đã được xác nhận?

### Tìm vùng ảnh hưởng
- [ ] Đã xem requirement, acceptance criteria và test basis?
- [ ] Đã truy vết module, caller, consumer, API/event và shared dependency?
- [ ] Đã xem config, feature flag, schema, migration và dữ liệu?
- [ ] Đã xem UI, user journey, vận hành, monitoring và tài liệu?
- [ ] Đã xem test case, fixture, mock và automation liên quan?
- [ ] Vùng unknown/possible được ghi rõ?

### Chọn test
- [ ] Có confirmation test cho defect/change cụ thể khi cần?
- [ ] Có targeted regression cho vùng trực tiếp và phụ thuộc?
- [ ] Có broader regression khi dependency/contract/data/risk lan rộng?
- [ ] Có smoke hoặc non-functional/acceptance test phù hợp?
- [ ] Test được ưu tiên theo hậu quả, phơi nhiễm và độ tin cậy bằng chứng?

### Kết luận
- [ ] Expected result có oracle được duyệt?
- [ ] Build, môi trường, dữ liệu và dependency được ghi?
- [ ] Pass/fail/blocked/not run được phân biệt?
- [ ] Lý do không chọn một số test được ghi?
- [ ] Rủi ro tồn dư, owner và điều kiện phát hành rõ?

## 16. Ghi nhớ

**Phân tích ảnh hưởng biến một thay đổi thành bản đồ các vùng có thể bị tác động và bằng chứng cần thu thập.** Hãy bắt đầu từ hành vi trước/sau, lần theo yêu cầu, kiến trúc, code, API, dữ liệu, cấu hình, người dùng, vận hành và test asset. Sau đó phân biệt ảnh hưởng trực tiếp, gián tiếp và vùng chưa rõ; đánh giá rủi ro để chọn confirmation test, targeted regression, broader regression, smoke hoặc acceptance testing.

Không có một danh sách test cố định cho mọi thay đổi. Phạm vi phù hợp phụ thuộc vào mức lan truyền, hậu quả nếu sai, chất lượng truy vết, điều kiện môi trường và độ tin cậy của bằng chứng. Ghi rõ test đã chọn, test chưa chạy, giả định và rủi ro tồn dư để người quyết định hiểu giới hạn của kết luận.

Trước mỗi lượt chạy sau thay đổi, hãy hỏi: **“Thay đổi này có thể tác động tới ai và điều gì, những phụ thuộc nào đã được xác nhận, test nào tạo ra bằng chứng có giá trị nhất và phần nào vẫn chưa được kiểm chứng?”**
