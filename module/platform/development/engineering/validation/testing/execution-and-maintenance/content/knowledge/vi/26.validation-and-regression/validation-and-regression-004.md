# Chọn vùng hồi quy theo tác động và dependency

Sau mỗi thay đổi, nhóm cần chọn tập kiểm thử hồi quy đủ rộng để phát hiện lỗi lan sang phần liên quan, đồng thời đủ tập trung để phản hồi kịp thời. Chạy toàn bộ test suite cho mọi commit có thể làm CI chậm và khiến kết quả khó phân tích. Chỉ chạy test trực tiếp của module vừa sửa lại có thể bỏ sót consumer, hợp đồng API, schema dùng chung hoặc luồng nghiệp vụ phụ thuộc.

Cách chọn có cơ sở là bắt đầu từ **phạm vi thay đổi**, lần theo **dependency xuôi và ngược**, ánh xạ các thành phần bị ảnh hưởng tới **test có khả năng phát hiện lỗi**, rồi mở rộng theo mức rủi ro và độ không chắc chắn. Kết quả là một vùng hồi quy có lý do rõ ràng: biết test nào được chọn, vì sao được chọn, rủi ro nào được bao phủ và phần nào còn chưa kiểm chứng.

## 1. Vùng hồi quy là gì?

Vùng hồi quy (regression scope) là tập hợp test được chọn để xác nhận một thay đổi không làm hỏng hành vi đã hoạt động trước đó. Phạm vi này có thể gồm:
- Test trực tiếp cho code được sửa.
- Test cho component gọi hoặc được gọi bởi code đó.
- Test cho API, event, schema hoặc data contract có liên quan.
- Test cho luồng nghiệp vụ đi qua nhiều component.
- Test cho cấu hình, migration, quyền truy cập hoặc hạ tầng bị tác động.
- Một nhóm smoke test nền để kiểm tra các đường đi quan trọng.

Vùng hồi quy không đồng nghĩa với toàn bộ test có chữ regression trong tên. Nó phải được chọn dựa trên thay đổi cụ thể và quan hệ giữa các thành phần.

Ví dụ, sửa cách làm tròn tiền trong service tính giá có thể ảnh hưởng đến giỏ hàng, hóa đơn, thanh toán, báo cáo và API hiển thị tổng tiền. Chạy riêng unit test của service có thể xác nhận công thức mới, nhưng không xác nhận các consumer đang diễn giải giá trị theo cùng quy tắc.

## 2. Vì sao phải phân tích tác động và dependency?

Một thay đổi thường có nhiều đường lan truyền:
- **Tác động trực tiếp:** file, method, component hoặc cấu hình được sửa.
- **Tác động qua dependency:** component phụ thuộc vào phần vừa thay đổi.
- **Tác động qua contract:** consumer dùng API, event, schema hoặc message format.
- **Tác động qua dữ liệu:** migration, constraint, index, seed hoặc trạng thái lưu trữ.
- **Tác động lúc chạy:** feature flag, quyền, timeout, retry, transaction và concurrency.
- **Tác động vận hành:** build plugin, container image, runner, secret reference hoặc deployment config.

Dependency có thể tồn tại ở source code, build graph, runtime call graph, data flow, event topology và cấu hình triển khai. Một sơ đồ package đơn giản không thể hiện hết các quan hệ đó. Cần kết hợp nhiều nguồn thông tin và ghi rõ giả định.

Nếu chỉ xét file thay đổi, test có thể bỏ sót consumer. Nếu chọn tất cả test của mọi module có liên quan gián tiếp mà không phân biệt mức tác động, vùng hồi quy sẽ phình to và tốn thời gian. Phân tích tác động giúp chọn đúng những hành vi có khả năng bị ảnh hưởng.

## 3. Xác định phạm vi thay đổi trước khi chọn test

Bước đầu tiên là hiểu chính xác thay đổi gồm những gì. Không nên bắt đầu bằng cách chọn test theo tên file hoặc module rồi mới đoán rủi ro.

Thu thập:
- Commit range hoặc merge base và commit hiện tại.
- File thay đổi, file thêm/xóa/đổi tên.
- Public method, API, event, schema hoặc cấu hình bị đổi.
- Dependency được thêm, nâng cấp hoặc loại bỏ.
- Migration và script dữ liệu.
- Feature flag, permission, timeout, retry và concurrency thay đổi.
- Generated source, annotation processor hoặc build plugin bị tác động.
- Mục tiêu sửa lỗi và hành vi mong đợi sau thay đổi.

Lệnh Git có thể giúp xem phạm vi source:
 
```bash
git diff --stat BASE...HEAD
git diff --name-status BASE...HEAD
git diff --find-renames BASE...HEAD
```

Thay BASE và HEAD bằng revision thực tế của nhánh cần so sánh. Trong pull request, dùng merge base phù hợp; so sánh với một commit tùy ý có thể làm phạm vi thay đổi sai lệch. Nếu working tree có thay đổi chưa commit, ghi nhận riêng staged, unstaged và untracked file.

### 3.1. Phân loại loại thay đổi

| Loại thay đổi | Tác động cần xem xét |
|---|---|
| Logic nội bộ | Caller, callee, nhánh điều kiện và hành vi nghiệp vụ |
| Public API | Tất cả consumer, validation, serialization và compatibility |
| Database schema | Repository, query, migration, transaction và dữ liệu cũ |
| Event/message | Producer, consumer, schema registry, retry và ordering |
| Dependency version | API/behavior thay đổi, transitive dependency và runtime |
| Cấu hình | Mọi component dùng key, profile, flag hoặc default liên quan |
| Security/permission | Endpoint, role, policy, token, tenant và luồng truy cập |
| Build/test tooling | Module, plugin, test discovery, fork và pipeline |
| UI component | Page, state, navigation, accessibility và API phía sau |

Một commit có thể thuộc nhiều loại. Ví dụ nâng cấp thư viện xác thực đồng thời thay đổi API, token validation và dependency graph; cần đánh giá theo cả ba hướng.

## 4. Mô hình hóa dependency bằng đồ thị

Đồ thị dependency biểu diễn các node và quan hệ giữa chúng. Node có thể là:
- Module, package, class hoặc service.
- API endpoint, event type hoặc message schema.
- Database table, view, migration hoặc cache.
- Feature flag, config key hoặc permission.
- Test suite, fixture hoặc test data set.
- External service hoặc hạ tầng.

Một cạnh biểu diễn quan hệ có ý nghĩa, ví dụ A gọi B, service A publish event E, consumer C đọc E, hoặc test T xác minh API A.

### 4.1. Phân biệt dependency xuôi và ngược

Giả sử service Checkout gọi Pricing, Pricing đọc Product Catalog và Checkout ghi Order Database.

```mermaid
flowchart LR
    UI[Checkout UI] --> API[Checkout API]
    API --> CH[Checkout Service]
    CH --> PR[Pricing Service]
    PR --> CAT[Product Catalog]
    CH --> DB[(Order Database)]
    CH --> EVT[OrderCreated Event]
    EVT --> INV[Inventory Consumer]
    EVT --> MAIL[Notification Consumer]
```

Nếu thay đổi Pricing:
- Dependency xuôi từ Pricing đi tới Product Catalog cho biết Pricing cần gì để hoạt động.
- Dependency ngược từ Pricing đi tới Checkout Service và các consumer khác cho biết ai có thể bị ảnh hưởng khi Pricing đổi contract hoặc behavior.

Khi một node bị sửa, vùng ứng viên thường được mở rộng theo **reverse dependency** để tìm consumer. Tuy nhiên, không phải mọi consumer đều cần chạy mọi test. Cần xem loại thay đổi có phá contract hay chỉ đổi implementation nội bộ.

Nếu sửa consumer Checkout, không nhất thiết phải chạy toàn bộ test của Product Catalog. Nhưng vẫn cần kiểm tra contract của Pricing mà Checkout sử dụng và luồng tích hợp liên quan.

### 4.2. Không phải mọi cạnh đều có mức rủi ro như nhau

Ghi loại quan hệ và mức độ phụ thuộc:
- Compile-time dependency: code cần type hoặc module khác để build.
- Runtime dependency: component gọi service, database hoặc thư viện khi chạy.
- Data dependency: cùng đọc/ghi bảng, view, file hoặc cache.
- Contract dependency: cùng tuân thủ API, event hoặc schema.
- Configuration dependency: cùng dùng profile, key, flag hoặc secret reference.
- Operational dependency: cùng runner, image, network, queue hoặc deployment unit.
- Test dependency: test dùng fixture, resource hoặc thứ tự của test khác.

Một cạnh chỉ mang ý nghĩa build-time có thể ít rủi ro runtime hơn cạnh chia sẻ schema hoặc contract. Ngược lại, một thay đổi ở build plugin có thể ảnh hưởng toàn bộ test discovery dù không sửa business code.

## 5. Lần theo blast radius

Blast radius là phạm vi thành phần và hành vi có thể bị ảnh hưởng bởi thay đổi. Có thể xác định theo các lớp:
1. Node được sửa trực tiếp.
2. Caller/consumer trực tiếp.
3. Dependency bắc cầu có đường dữ liệu hoặc contract liên quan.
4. Luồng nghiệp vụ đầu-cuối đi qua các node đó.
5. Hệ thống dùng chung như authentication, configuration, database hoặc event platform.

Không mở rộng đồ thị vô hạn. Chỉ giữ đường đi có quan hệ thực tế với hành vi bị thay đổi. Ví dụ một class dùng chung có thể được hàng chục module import, nhưng nếu chỉ thay comment hoặc implementation private không đổi observable behavior, không cần coi mọi module là rủi ro cao.

### 5.1. Đánh giá mức độ tác động của cạnh

Với mỗi dependency, hỏi:
- Consumer có gọi method/endpoint/contract vừa thay đổi không?
- Consumer có dựa vào side effect, ordering hoặc timing vừa thay đổi không?
- Có dùng chung dữ liệu, transaction hoặc cache không?
- Có parse hoặc serialize cùng message/schema không?
- Có dùng cùng config/feature flag không?
- Có chạy trong cùng process hoặc cùng resource pool không?
- Có thể phát sinh lỗi chỉ khi concurrency hoặc dữ liệu cụ thể không?

Nếu không xác định được câu trả lời, đánh dấu dependency là chưa rõ. Không tự xem dependency chưa rõ là không bị ảnh hưởng.

### 5.2. Tách thay đổi implementation khỏi thay đổi contract

| Thay đổi | Consumer có thể bị ảnh hưởng? | Hướng kiểm tra |
|---|---|---|
| Refactor private method, giữ nguyên behavior | Thường thấp hơn | Unit test và test component trực tiếp |
| Thay thuật toán nhưng giữ output contract | Có thể ảnh hưởng edge case/performance | Boundary, property và consumer test |
| Đổi field API hoặc kiểu dữ liệu | Cao | Contract, serialization và consumer integration |
| Đổi event ordering/delivery | Cao | Producer/consumer, retry và idempotency |
| Đổi schema hoặc constraint | Cao | Migration, repository và dữ liệu cũ |
| Đổi config default | Phụ thuộc consumer dùng key | Config resolution và profile test |
| Đổi permission/auth policy | Rộng | Role matrix, endpoint và negative test |

Đây là hướng đánh giá, không phải quy tắc tuyệt đối. Một refactor private vẫn có thể gây regression nếu thay đổi transaction boundary, exception, timing hoặc side effect.

## 6. Ánh xạ component bị ảnh hưởng tới test

Sau khi xác định vùng component ứng viên, cần biết test nào thực sự kiểm tra hành vi của chúng.

Tạo ma trận ánh xạ:
- Test ID hoặc test class.
- Component/API/schema được kiểm tra.
- Loại test: unit, component, contract, integration, end-to-end.
- Điều kiện dữ liệu và config.
- Dependency thật, mock hoặc stub.
- Lý do chọn test.
- Lần gần nhất test chạy và trạng thái hiện tại.
- Độ tin cậy của mapping.

Ví dụ:

| Thành phần bị ảnh hưởng | Test ứng viên | Mục tiêu |
|---|---|---|
| Pricing calculation | PricingServiceTest | Công thức, boundary và rounding |
| Checkout consumer | CheckoutPricingContractTest | Checkout hiểu response mới |
| Order persistence | OrderRepositoryIT | Transaction và dữ liệu lưu |
| OrderCreated event | OrderEventContractTest | Schema và compatibility |
| Inventory consumer | InventoryEventIT | Xử lý event, retry và idempotency |
| Checkout flow | CheckoutJourneyE2E | Luồng nghiệp vụ quan trọng |

Một test có thể cover nhiều node; một node có thể được kiểm tra ở nhiều tầng. Không đếm số test như thước đo coverage duy nhất. Quan trọng là có test phù hợp để phát hiện loại regression đang xét.

### 6.1. Dùng coverage để tìm test ứng viên

Coverage dữ liệu có thể cho biết test nào đã thực thi method/class/file bị thay đổi. Test impact analysis có thể dùng coverage mapping để chạy lại các test có đường thực thi đi qua code đó.

Tuy nhiên, coverage có giới hạn:
- Coverage cũ có thể không đại diện cho code mới hoặc cấu hình mới.
- Test chạy qua method không có nghĩa nó assertion đúng hành vi bị đổi.
- Reflection, dependency injection, generated code và dynamic dispatch có thể làm mapping thiếu.
- Async callback hoặc consumer chạy ngoài process có thể không nằm trong coverage của test ban đầu.
- Contract/schema/data dependency có thể không thể hiện trong line coverage.
- Test chỉ cover happy path có thể bỏ sót boundary và failure path.

Dùng coverage để tạo danh sách ứng viên, sau đó kiểm tra assertion, dữ liệu và dependency mà test thực sự xác minh.

### 6.2. Kết hợp static và dynamic impact analysis

| Nguồn phân tích | Thông tin cung cấp | Điểm mù |
|---|---|---|
| Static dependency graph | Import, call, module và type reference | Reflection, runtime routing và data flow |
| Build graph | Module/task phụ thuộc để compile/package/test | Runtime dependency không được khai báo |
| Code coverage | Test đã thực thi file/method nào | Assertion và contract không được chứng minh |
| Runtime trace | Service call, request và event thực tế | Chỉ phản ánh scenario đã chạy |
| Contract registry | Producer/consumer và schema | Consumer không đăng ký hoặc registry lỗi thời |
| Ownership/config map | Team, config và resource dùng chung | Quan hệ thực tế có thể khác tài liệu |
| Test metadata | Tag, suite, component và loại test | Tag có thể cũ hoặc quá rộng |

Kết hợp nhiều nguồn làm giảm điểm mù. Khi các nguồn mâu thuẫn, chọn vùng rộng hơn cho tới khi xác minh được mapping.

## 7. Chọn test theo loại rủi ro

Không phải test nào cũng có cùng khả năng phát hiện mọi loại lỗi.

| Rủi ro | Test phù hợp |
|---|---|
| Sai điều kiện hoặc thuật toán | Unit test, property-based test, boundary test |
| Sai phối hợp trong component | Component test với dependency thật cần thiết |
| API/schema không tương thích | Contract test, serialization/deserialization test |
| Sai transaction hoặc persistence | Repository/database integration test |
| Event mất, lặp hoặc sai thứ tự | Producer/consumer integration test |
| Cấu hình/profile sai | Configuration test và deployment smoke |
| Luồng nghiệp vụ liên dịch vụ | End-to-end test có chọn lọc |
| Permission hoặc security policy | Positive/negative authorization test |
| Race condition hoặc shared state | Concurrency/stress test có kiểm soát |
| Build hoặc test discovery bị ảnh hưởng | Build validation và test selection smoke |

Một unit test pass không thay thế contract test khi public schema thay đổi. End-to-end test cũng không thay thế unit test cho boundary condition vì khó xác định chính xác nhánh nào đã được kiểm tra.

## 8. Ưu tiên theo mức rủi ro

Khi danh sách test ứng viên lớn, ưu tiên dựa trên nhiều chiều thay vì chỉ chọn test gần code nhất.

Các chiều nên xem xét:
- **Mức độ ảnh hưởng nghiệp vụ:** lỗi có làm sai tiền, quyền truy cập, dữ liệu hoặc giao dịch quan trọng không?
- **Phạm vi phụ thuộc:** có bao nhiêu consumer hoặc luồng quan trọng phụ thuộc?
- **Mức độ thay đổi contract:** public API, event, schema hay config có thay đổi không?
- **Khả năng phát hiện bằng test hiện có:** mapping và assertion có đáng tin cậy không?
- **Lịch sử lỗi:** component/test từng có regression hoặc flaky failure không?
- **Độ phức tạp thay đổi:** refactor lớn, dependency upgrade hoặc migration làm tăng bất định.
- **Khả năng khôi phục:** lỗi có thể gây mất dữ liệu hoặc side effect khó đảo ngược không?

Có thể dùng mức thấp/trung bình/cao để hỗ trợ quyết định. Không nên coi điểm số là xác suất lỗi chính xác nếu chưa có dữ liệu lịch sử đủ tốt.

### 8.1. Ma trận ưu tiên minh họa

| Tác động | Dependency reach | Ưu tiên |
|---|---|---|
| Cao | Rộng hoặc có shared contract | Chạy test contract, integration và luồng trọng yếu; cân nhắc full suite |
| Cao | Hẹp | Chạy test trực tiếp, boundary và integration liên quan |
| Thấp | Rộng | Xác minh contract/compatibility và smoke của consumer chính |
| Thấp | Hẹp | Test trực tiếp và regression cục bộ phù hợp |

Mức tác động nghiệp vụ có thể cao dù chỉ một consumer, ví dụ payment authorization. Ngược lại, dependency reach rộng không tự động làm mọi test đều có cùng ưu tiên; cần phân biệt component quan trọng với consumer ít sử dụng.

### 8.2. Ví dụ scoring có kiểm soát

Nhóm có thể dùng thang 1–3 cho từng chiều:
- Impact severity: 1 thấp, 2 vừa, 3 cao.
- Dependency reach: 1 cục bộ, 2 nhiều component, 3 nhiều service/contract.
- Change uncertainty: 1 rõ và nhỏ, 2 có một số giả định, 3 lớn hoặc mapping thiếu.
- Failure history: 1 hiếm, 2 đã từng có lỗi, 3 có regression lặp lại.

Tổng điểm có thể giúp sắp xếp review, nhưng không nên dùng một ngưỡng cứng để tự động bỏ test. Ví dụ, thay đổi permission hoặc migration dữ liệu có thể bắt buộc chạy một số test dù tổng điểm thấp. Quy tắc bắt buộc theo loại thay đổi cần được định nghĩa riêng.

## 9. Xây dựng các lớp vùng hồi quy

Một mô hình hữu ích là chia test thành các lớp để CI có phản hồi theo giai đoạn.

```mermaid
flowchart TD
    CH[Change detected] --> A[Direct tests]
    A --> B[Impacted component and contract tests]
    B --> C[Critical journey and integration smoke]
    C --> D[Broader regression suite]
    D --> E[Full suite or release validation]
```

### 9.1. Direct tests

Bao gồm test cho method, class, component hoặc config vừa thay đổi. Lớp này thường chạy nhanh và cung cấp phản hồi đầu tiên.

Không dừng ở đây nếu thay đổi có caller, consumer hoặc shared contract.

### 9.2. Impacted component và contract tests

Bao gồm test của component bị ảnh hưởng theo dependency graph, test producer/consumer và test contract. Đây là lớp quan trọng để bắt lỗi lan qua ranh giới module/service.

### 9.3. Critical journey và integration smoke

Chọn các luồng nghiệp vụ quan trọng nhất đi qua các thành phần liên quan. Ví dụ thay đổi Pricing cần kiểm tra tối thiểu luồng tạo giỏ hàng, tính tổng tiền và tạo đơn nếu các luồng đó phụ thuộc vào giá.

### 9.4. Broader regression và full suite

Mở rộng khi:
- Dependency graph có nhiều đường liên kết hoặc chưa đầy đủ.
- Thay đổi public API, schema, auth hoặc shared library.
- Có migration hoặc thay đổi dữ liệu diện rộng.
- Test impact mapping có độ tin cậy thấp.
- Lỗi lịch sử cho thấy vùng tác động rộng.
- Sắp phát hành hoặc thay đổi có mức rủi ro cao.

Full suite là lớp xác nhận rộng, không nhất thiết phải chạy cho mọi commit. Quyết định bỏ qua phải có lý do và người chịu trách nhiệm rõ ràng.

## 10. Ví dụ: thay đổi contract của Pricing Service

Giả sử Pricing Service đổi trường response từ totalAmount kiểu số nguyên sang decimal có scale cố định. Đây là thay đổi contract và có thể ảnh hưởng nhiều consumer.

```mermaid
flowchart TD
    P[Pricing Service response] --> C[Checkout Service]
    P --> Q[Quote API]
    P --> I[Invoice Service]
    C --> O[Order Service]
    I --> R[Reporting]
    Q --> UI[Web UI]
```

Vùng hồi quy nên xét:
1. Pricing unit test: rounding, scale, currency và boundary.
2. Pricing serialization test: JSON representation và backward compatibility.
3. Contract test cho Checkout, Quote API và Invoice.
4. Integration test cho Checkout -> Order và Invoice -> Reporting nếu mapping giá được dùng.
5. UI/API smoke cho các màn hình hoặc endpoint hiển thị tổng tiền.
6. Test dữ liệu cũ nếu invoice hoặc report đọc record đã lưu theo format trước đó.

Nếu thay đổi chỉ là implementation nhưng response contract giữ nguyên, có thể giảm phạm vi consumer tests sau khi xác nhận serialization và semantic output không đổi. Nếu consumer parse số theo integer hoặc làm tròn lại, cần mở rộng tới các consumer đó.

## 11. Ví dụ: thay đổi database schema

Giả sử đổi cột customer.status từ chuỗi tự do sang enum có constraint. Tác động không chỉ nằm ở migration:
- Repository query và mapping.
- API validation và serialization.
- Batch job hoặc report đọc giá trị cũ.
- Consumer cập nhật trạng thái.
- Fixture, seed và test data.
- Rollback hoặc deploy theo từng phiên bản service.

Chọn test:
- Migration test với database engine tương ứng.
- Test đọc dữ liệu cũ và dữ liệu mới.
- Repository integration test cho mọi query bị ảnh hưởng.
- API/contract test cho giá trị status.
- Consumer test cho các luồng cập nhật.
- Upgrade/rollback test nếu deployment cần hỗ trợ nhiều phiên bản cùng tồn tại.

Nếu migration không tương thích ngược, chạy test với service version cũ và schema mới có thể là yêu cầu bắt buộc của chiến lược deploy. Phạm vi hồi quy phải phản ánh thứ tự triển khai thực tế.

## 12. Xử lý dependency bất đồng bộ và event-driven

Dependency qua event thường khó nhìn thấy trong call graph đồng bộ. Một service publish event rồi consumer xử lý sau; producer có thể pass trong khi consumer fail.

Khi thay đổi event hoặc message:
- Tìm producer, consumer và schema/version.
- Xác định delivery semantics: at-most-once, at-least-once hoặc exactly-once ở mức nghiệp vụ.
- Kiểm tra ordering, duplicate, retry và dead-letter handling.
- Kiểm tra backward/forward compatibility của schema.
- Kiểm tra idempotency và trạng thái khi consumer xử lý lại.
- Xem dữ liệu được cập nhật trước hay sau khi publish.
- Kiểm tra consumer lag và cách test chờ event hoàn tất.

Test ứng viên nên có producer contract, consumer contract, serialization test, integration test với broker và kiểm tra idempotency. End-to-end test chỉ xác nhận luồng tổng thể; nó có thể không chỉ ra consumer nào đã bỏ hoặc xử lý sai message.

## 13. Xử lý dependency dùng chung và shared component

Shared library, authentication service, logging, configuration client, database migration framework hoặc test fixture có thể ảnh hưởng nhiều module.

Khi thay đổi shared component:
1. Xác định phiên bản được từng consumer sử dụng.
2. Lập danh sách consumer trực tiếp và bắc cầu.
3. Kiểm tra API public, default behavior và exception contract.
4. Xem compatibility giữa phiên bản mới và consumer chưa nâng cấp.
5. Chạy test của shared component và test consumer đại diện.
6. Mở rộng đến consumer có mức criticality cao hoặc dùng behavior khác biệt.
7. Xác nhận dependency graph/build graph đã cập nhật.

Không nhất thiết chạy toàn bộ consumer nếu có thể chọn đại diện dựa trên cách sử dụng khác nhau. Tuy nhiên, phải có căn cứ rằng các consumer được gom nhóm thực sự dùng cùng behavior; nếu không, chọn test rộng hơn.

## 14. Đưa vùng hồi quy vào CI/CD

Một pipeline có thể tổ chức các stage:
 
| Stage | Nội dung | Mục tiêu |
|---|---|---|
| Pre-merge fast | Direct unit và static checks | Phản hồi nhanh cho thay đổi nhỏ |
| Impacted regression | Test theo dependency và coverage mapping | Xác minh vùng bị ảnh hưởng |
| Integration smoke | Contract và critical journey | Xác nhận ranh giới component/service |
| Post-merge broader | Regression rộng hơn | Bắt tương tác ngoài vùng chọn ban đầu |
| Release validation | Full hoặc risk-based release suite | Xác nhận build phát hành |

Stage có thể chạy song song nếu test độc lập và dữ liệu được cô lập. Cần bảo đảm một test được chọn không bị bỏ qua do filter sai hoặc test discovery thay đổi.

### 14.1. Gắn metadata cho test

Có thể gắn tag theo component, layer và criticality. Ví dụ JUnit:
 
```java
@Tag("component:pricing")
@Tag("layer:unit")
@Tag("criticality:high")
class PricingCalculatorTest {
    // tests
}
```

Tag cần theo quy ước thống nhất và được duy trì cùng code. Không dùng một tag duy nhất cho quá nhiều ý nghĩa. Có thể lưu metadata trong manifest riêng nếu framework không hỗ trợ tag phù hợp.

### 14.2. Không để filter CI âm thầm bỏ test

Sau khi chọn test theo impact:
- Log danh sách test đã chọn và lý do.
- Log test được phát hiện, test bị loại và filter áp dụng.
- Fail nếu selection rỗng ngoài trường hợp được cho phép rõ ràng.
- Lưu phiên bản impact analyzer và mapping data.
- Theo dõi test bị disable, quarantined hoặc skipped.
- Kiểm tra tổng số test được chọn có bất thường so với lịch sử.
- Có fallback mở rộng nếu mapping hoặc coverage không sẵn sàng.

Một pipeline xanh khi không chạy test nào không phải là bằng chứng hồi quy thành công.

## 15. Khi nào phải mở rộng vùng hồi quy?

Bắt đầu từ tập test nhỏ nhất có thể bảo vệ hành vi bị thay đổi. Sau đó mở rộng khi xuất hiện một trong các điều kiện:
- Thay đổi chạm shared API, schema, event hoặc library.
- Có nhiều consumer chưa được ánh xạ.
- Test coverage không đủ hoặc dữ liệu coverage đã cũ.
- Dependency động, reflection hoặc configuration làm đồ thị thiếu.
- Thay đổi concurrency, transaction hoặc timing.
- Lịch sử có defect lan sang module khác.
- Direct/impacted tests pass nhưng integration smoke fail.
- Có thay đổi security, permission hoặc dữ liệu khó khôi phục.
- Release policy yêu cầu full validation.

Khi mở rộng, ghi rõ điều kiện kích hoạt. Điều này giúp nhóm hiểu tại sao một commit cần chạy nhiều test hơn commit khác.

## 16. Đánh giá chất lượng của vùng hồi quy

Đo hiệu quả bằng nhiều chỉ số:
- Regression escape: defect lọt qua vùng test đã chọn.
- Impacted test recall: tỷ lệ test quan trọng thực sự bị ảnh hưởng đã được chọn.
- Selection precision: tỷ lệ test được chọn có quan hệ hợp lý với thay đổi.
- Runtime: thời gian phản hồi theo từng stage.
- Failure diagnosis time: thời gian tìm được test/component liên quan.
- Flaky rate và retry rate của test trong vùng.
- Mapping freshness: mức cập nhật của dependency/coverage metadata.
- Skipped/disabled rate: test quan trọng bị bỏ qua.

Precision và recall có thể đánh đổi. Chọn quá rộng làm CI chậm; chọn quá hẹp làm tăng defect escape. Đừng tối ưu thời gian chạy bằng cách giảm test nếu chưa theo dõi tác động đến chất lượng.

### 16.1. Review test bị bỏ sót

Sau defect production hoặc defect lọt qua CI:
1. Tìm component và dependency thực tế gây lỗi.
2. Kiểm tra vùng hồi quy đã chọn có chứa node đó không.
3. Xác định mapping bị thiếu hay rule chọn test sai.
4. Thêm test hoặc cập nhật dependency graph.
5. Bổ sung rule bắt buộc cho loại thay đổi tương tự.
6. Đo lại runtime và coverage của vùng hồi quy mới.

Một defect escape là dữ liệu để cải thiện impact analysis, không chỉ là lý do thêm một test riêng lẻ.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ chạy test của file thay đổi | Bỏ sót consumer và contract | Lần theo reverse dependency |
| Chạy mọi test của repository cho mọi commit | CI chậm và nhiều tín hiệu nhiễu | Chia lớp regression theo rủi ro |
| Dựa hoàn toàn vào line coverage | Bỏ sót schema, event và assertion yếu | Kết hợp contract, runtime và data mapping |
| Coi mọi dependency có mức rủi ro như nhau | Chọn test thiếu ưu tiên | Ghi loại cạnh và criticality |
| Không xét dependency bất đồng bộ | Producer pass nhưng consumer lỗi | Ánh xạ event producer/consumer |
| Dùng mapping cũ | Chọn test theo graph không còn đúng | Version hóa và kiểm tra freshness |
| Không lưu danh sách test đã chọn | Không thể audit selection | Lưu test selection manifest |
| Không có fallback khi impact analysis lỗi | Pipeline xanh giả hoặc thiếu test | Mở rộng suite khi mapping không đáng tin |
| Bỏ qua test flaky/quarantined mà không thay thế | Mất coverage quan trọng | Theo dõi trạng thái và test thay thế |
| Không xem xét migration/rollback | Lỗi khi deploy theo nhiều phiên bản | Test compatibility theo rollout plan |

## 18. Quy trình thực hành chọn vùng hồi quy

Dùng quy trình sau cho mỗi thay đổi có ảnh hưởng tới test:
 
1. **Đọc thay đổi.** Xác định source, API, schema, config, dependency và hành vi mong đợi.
2. **Phân loại rủi ro.** Đánh giá impact severity, dependency reach, uncertainty và lịch sử lỗi.
3. **Lập node thay đổi.** Đưa component, contract, data và config bị sửa vào danh sách.
4. **Mở rộng dependency.** Tìm caller/consumer, data flow, event consumer và shared resource.
5. **Ánh xạ test.** Dùng metadata, coverage, contract registry và test ownership.
6. **Chọn direct tests.** Bao phủ code và behavior thay đổi trực tiếp.
7. **Chọn impacted tests.** Bao phủ consumer, contract, schema và integration bị ảnh hưởng.
8. **Thêm critical journey.** Chọn luồng nghiệp vụ quan trọng đi qua vùng thay đổi.
9. **Xem điều kiện mở rộng.** Nếu mapping thiếu hoặc risk cao, thêm broader/full regression.
10. **Ghi selection manifest.** Lưu test được chọn, lý do, test bị loại và giả định.
11. **Chạy và đánh giá.** Kiểm tra discovery, skipped, flaky và kết quả từng stage.
12. **Cập nhật mapping.** Sau defect escape hoặc thay đổi dependency, cập nhật rule và metadata.

## 19. Mẫu manifest cho vùng hồi quy

Một manifest giúp reviewer biết tập test được chọn từ đâu và có thể tái tạo selection:
 
```yaml
change:
  id: PR-4821
  base_revision: 91ab234
  head_revision: 7cd8910
  categories:
    - api-contract
    - business-logic

impact:
  direct_components:
    - pricing-service
  affected_consumers:
    - checkout-service
    - invoice-service
  affected_contracts:
    - pricing-response-v2
  uncertainty: medium

selection:
  direct_tests:
    - PricingCalculatorTest
    - PricingSerializationTest
  impacted_tests:
    - CheckoutPricingContractTest
    - InvoicePricingContractTest
  critical_journeys:
    - CheckoutJourneyE2E
  broader_suite_required: false

evidence:
  dependency_map_version: "2026-12-01"
  coverage_snapshot: "coverage-build-4821"
  selection_rule_version: "3"
```

Đây là cấu trúc minh họa. Giá trị thực phải lấy từ phân tích của pull request và công cụ hiện hành. Nếu không có dependency map hoặc coverage snapshot, ghi rõ missing và tăng phạm vi test theo chính sách; không tự điền version giả.

## 20. Checklist trước khi chốt vùng hồi quy

**Phạm vi thay đổi**
- [ ] Đã xác định base/head revision và file thay đổi.
- [ ] Đã kiểm tra staged, unstaged và untracked changes.
- [ ] Đã phân loại logic, API, schema, event, config và dependency.
- [ ] Đã xác định behavior và contract có thể thay đổi.

**Dependency và tác động**
- [ ] Đã tìm consumer/caller trực tiếp và bắc cầu.
- [ ] Đã xem dependency runtime, data, contract và config.
- [ ] Đã kiểm tra producer/consumer nếu có event bất đồng bộ.
- [ ] Đã đánh giá criticality và blast radius.
- [ ] Dependency chưa rõ đã được đánh dấu và xử lý bằng fallback.

**Test selection**
- [ ] Có test trực tiếp cho behavior thay đổi.
- [ ] Có test consumer/contract/schema cần thiết.
- [ ] Có integration hoặc critical journey cho luồng quan trọng.
- [ ] Đã xem boundary, negative path và failure path.
- [ ] Đã kiểm tra tag/filter không bỏ sót test.
- [ ] Có lý do cho test được chọn và test bị loại.

**CI và bằng chứng**
- [ ] Có selection manifest và phiên bản rule/mapping.
- [ ] Pipeline log danh sách test đã chọn và số test được phát hiện.
- [ ] Có fallback khi mapping không sẵn sàng hoặc không đáng tin.
- [ ] Test skipped, disabled, quarantined và flaky được theo dõi.
- [ ] Kết quả từng stage và runtime được lưu.
- [ ] Defect escape được dùng để cập nhật dependency map và test selection.

Chọn vùng hồi quy theo tác động và dependency giúp tập trung kiểm thử vào các hành vi có khả năng bị ảnh hưởng bởi thay đổi. Bắt đầu từ diff, mở rộng theo consumer và contract, ánh xạ tới test có assertion phù hợp, rồi ưu tiên theo mức độ nghiệp vụ, blast radius và độ không chắc chắn. Lưu selection manifest và kết quả từng stage để quyết định có thể review, lặp lại và cải thiện sau mỗi defect escape.
