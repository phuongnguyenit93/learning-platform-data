# Kết hợp phạm vi để phát hiện lỗi và định vị nguyên nhân

> **Chương: Cân bằng phạm vi** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một lỗi có thể xuất hiện ở nhiều lớp của hệ thống: quy tắc nghiệp vụ, cách component phối hợp, adapter database, giao tiếp giữa service hoặc toàn bộ luồng người dùng. Nếu chỉ dùng một loại test, nhóm có thể bỏ sót defect nằm ngoài phạm vi đó hoặc mất nhiều thời gian tìm nguyên nhân khi test fail. Kết hợp unit, component, integration, system và acceptance tests tạo ra các góc quan sát bổ sung: test nhỏ giúp kiểm tra quy tắc nhanh, test tại ranh giới xác minh contract, còn test xuyên hệ thống chứng minh các thành phần phối hợp trong workflow thực tế. Bài học này hướng dẫn cân bằng các phạm vi, đối chiếu bằng chứng từ nhiều điểm quan sát, quản lý fixture dùng chung và thu hẹp vùng lỗi theo một quy trình có thể tái hiện.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích phạm vi của unit, component, integration, system và acceptance tests.
2. Chọn nhiều phạm vi kiểm thử bổ sung cho cùng một rủi ro mà không lặp lại không cần thiết.
3. Xác định test nào chứng minh quy tắc, test nào chứng minh contract và test nào chứng minh workflow.
4. Kết hợp response, state, event, log, trace và UI evidence để xác minh một hành vi.
5. Thiết kế boundary contract tests cho API, repository, event và dependency ngoài.
6. Chia sẻ fixture bất biến an toàn, cô lập fixture mutable và quản lý vòng đời tài nguyên.
7. Dùng kết quả pass/fail giữa các lớp để thu hẹp vị trí có khả năng chứa defect.
8. Thực hiện quy trình debugging theo giả thuyết, evidence và test nhỏ nhất có thể.
9. Tránh suy luận quá mức từ một test double, một log line hoặc một end-to-end failure.
10. Trình bày chiến lược phạm vi kiểm thử theo rủi ro, tốc độ phản hồi và chi phí bảo trì.

## 2. Phạm vi kiểm thử là gì?

Phạm vi kiểm thử (test scope) mô tả phần hệ thống và các ranh giới được đưa vào một lần xác minh. Phạm vi có thể là một hàm, một component, một adapter cùng database, một nhóm service hoặc hành trình người dùng xuyên ứng dụng.

Các phạm vi thường gặp:

| Phạm vi | Đối tượng chính | Câu hỏi điển hình |
| --- | --- | --- |
| Unit | Hàm, class hoặc đơn vị logic nhỏ | Quy tắc này có cho kết quả đúng với input đã xác định không? |
| Component | Một component/service trong ranh giới của nó | Component điều phối logic và dependency theo contract thế nào? |
| Integration | Hai hay nhiều thành phần được nối với nhau | Mapping, protocol, persistence và giao tiếp có tương thích không? |
| System | Hệ thống hoặc luồng xuyên nhiều thành phần | Các service phối hợp để hoàn thành workflow không? |
| Acceptance | Nhiệm vụ/nghiệp vụ người dùng cần đạt | Hệ thống có đáp ứng tiêu chí chấp nhận và nhu cầu đã thống nhất không? |

Tên gọi và cách chia lớp có thể khác giữa các tổ chức. Điều quan trọng là ghi rõ:

- Phần nào chạy thật?
- Phần nào được thay bằng fake, stub hoặc mock?
- Ranh giới nào được kiểm tra?
- Bằng chứng nào được quan sát?
- Claim nào được chứng minh và giới hạn nào còn lại?

### 2.1. Phạm vi nhỏ và phạm vi rộng bổ sung cho nhau

Unit test có thể kiểm tra phép tính phí giao hàng tại đúng ngưỡng. Nó không chứng minh API map đúng trường tổng tiền hoặc database lưu đúng kết quả. Integration test có thể kiểm tra các ranh giới đó, nhưng không nhất thiết chứng minh người dùng có thể hoàn tất quy trình trên UI. Acceptance test quan sát workflow người dùng nhưng thường chậm hơn và ít phù hợp để bao phủ mọi tổ hợp logic.

Không có một cấp độ duy nhất chứng minh mọi thứ. Chọn phạm vi theo vị trí rủi ro và loại bằng chứng cần có.

### 2.2. Phạm vi không đồng nghĩa với độ lớn của test

Một test nhiều bước chưa chắc là system test; một test chạy trong container chưa chắc là integration test. Phạm vi được xác định bởi ranh giới thật và dependency được đưa vào, không chỉ bởi số dòng code, số bước hoặc tên framework.

## 3. Vai trò của từng lớp kiểm thử

### 3.1. Unit tests: xác minh quy tắc và điều kiện biên

Unit test phù hợp để kiểm tra:

- Tính toán và quy tắc nghiệp vụ.
- State transition.
- Validation và invariant.
- Giá trị biên, dữ liệu null/rỗng/sai kiểu.
- Các nhánh xử lý lỗi thuần.

Đặc điểm:

- Chạy nhanh.
- Input và expected result dễ kiểm soát.
- Failure thường khoanh vùng vào một đơn vị logic.
- Có thể dùng test data trực tiếp, không cần I/O.

Giới hạn:

- Không chứng minh SQL, network, serialization hoặc cấu hình thật.
- Mock quá sâu có thể khiến test chỉ xác nhận cách gọi nội bộ.
- Một unit test pass không chứng minh component được tích hợp đúng.

Ví dụ kiểm tra quy tắc phí:

```python
def shipping_fee(region, total_after_discount):
    if region == "LOCAL":
        return 0 if total_after_discount >= 500_000 else 30_000
    return 50_000


def test_local_order_at_free_shipping_threshold():
    assert shipping_fee("LOCAL", 500_000) == 0


def test_local_order_below_threshold():
    assert shipping_fee("LOCAL", 499_999) == 30_000
```

Các giá trị là ví dụ; expected result phải dựa trên chính sách có hiệu lực.

### 3.2. Component tests: xác minh hành vi trong ranh giới component

Component test kiểm tra một service/component như một đơn vị có thể triển khai hoặc vận hành độc lập. Có thể dùng fake repository, stub gateway hoặc in-memory broker để kiểm soát dependency.

Phù hợp để xác minh:

- Orchestration giữa các bước.
- Validation request và mapping model.
- Tương tác có ý nghĩa với port/interface.
- Xử lý lỗi dependency.
- State và side effect trong phạm vi component.

Giới hạn:

- Fake repository không chứng minh query SQL hoặc transaction thật.
- Mock gateway không chứng minh provider nhận request.
- In-memory broker không chứng minh serialization hoặc broker config.

### 3.3. Integration tests: xác minh ranh giới và contract

Integration test đưa các thành phần cần kiểm tra vào cùng một test:

- Repository với database thật/test container.
- HTTP client với mock server hoặc sandbox.
- Producer và broker.
- Consumer với schema/event thực.
- Service và cache.
- Adapter với filesystem/object storage.

Phù hợp để phát hiện:

- Sai mapping field hoặc kiểu dữ liệu.
- Query/schema/migration không tương thích.
- Serialization/deserialization lỗi.
- Header, authentication, URL hoặc protocol sai.
- Transaction/rollback không như mong đợi.
- Event schema và consumer contract không khớp.

Integration test có thể dùng dependency thật trong môi trường kiểm soát hoặc một server giả có contract rõ. Báo cáo cần nói chính xác dependency nào là thật.

### 3.4. System tests: xác minh luồng xuyên hệ thống

System test kiểm tra nhiều thành phần phối hợp:

- Tạo đơn, giữ hàng, thanh toán và phát event.
- Đăng nhập, phân quyền và truy cập tài nguyên.
- Tạo hóa đơn, lưu trữ và gửi thông báo.
- Đồng bộ dữ liệu giữa các service.

System test hữu ích cho lỗi cấu hình, giao tiếp và state xuyên service. Nhưng khi fail, nhiều thành phần cùng tham gia nên việc định vị nguyên nhân có thể khó hơn.

### 3.5. Acceptance tests: xác minh mục tiêu nghiệp vụ

Acceptance test xác minh tiêu chí chấp nhận hoặc nhiệm vụ người dùng:

- Người dùng hoàn tất được thao tác theo quy trình.
- Kết quả hiển thị phù hợp.
- Quy tắc nghiệp vụ đáp ứng điều kiện đã thống nhất.
- Các ràng buộc vận hành hoặc chất lượng cần được chấp nhận.

Acceptance có thể được thực hiện thủ công, tự động qua UI/API hoặc kết hợp. Không phải mọi acceptance test đều cần đi qua UI nếu mục tiêu có thể được xác minh trực tiếp ở một ranh giới phù hợp.

## 4. Kết hợp phạm vi để có bằng chứng bổ sung

Một chiến lược cân bằng không phải là viết lại cùng một assertion ở mọi lớp. Mỗi lớp nên đóng góp bằng chứng khác nhau cho cùng một claim hoặc risk.

### 4.1. Ví dụ: checkout đơn hàng

Yêu cầu minh họa:

- Đơn nội địa giao tiêu chuẩn được miễn phí giao hàng khi tổng sau giảm giá từ 500.000 VND.
- Khi xác nhận đơn hợp lệ, hệ thống lưu đơn, giữ hàng và ghi event OrderConfirmed.
- Payment service nhận yêu cầu với đúng tổng tiền.

Có thể phân bổ bằng chứng:

| Lớp | Test focus | Bằng chứng |
| --- | --- | --- |
| Unit | Quy tắc phí ở dưới/bằng/trên ngưỡng | Kết quả hàm và assertion biên |
| Component | Checkout orchestration | Repository fake, call recorder của inventory/payment/event ports |
| Integration | DB, outbox, broker và API mapping | Read-back record, transaction, schema và message |
| System | Workflow checkout qua các service | Response, state xuyên service, correlation trace |
| Acceptance | Người dùng xác nhận đơn và thấy kết quả đúng | UI/workflow evidence và tiêu chí nghiệp vụ |

Unit test nhanh phát hiện sai phép tính. Integration test phát hiện mapping hoặc persistence sai. System test phát hiện cấu hình hoặc phối hợp service. Acceptance test xác nhận workflow có ý nghĩa với người dùng.

### 4.2. Sơ đồ các lớp và luồng bằng chứng

```mermaid
flowchart TD
    A["Acceptance: người dùng hoàn tất checkout"] --> B["System: workflow qua nhiều service"]
    B --> C["Integration: API, DB, broker, gateway"]
    C --> D["Component: orchestration trong service"]
    D --> E["Unit: quy tắc và điều kiện biên"]
    E --> F["Bằng chứng cụ thể cho từng claim"]
    F --> G["Tổng hợp theo risk và traceability"]
```

Sơ đồ không quy định test phải chạy theo thứ tự từ trên xuống. Các lớp có thể chạy trong pipeline khác nhau; mục đích là bảo đảm mỗi rủi ro có bằng chứng ở ranh giới thích hợp.

### 4.3. Một defect có thể cần nhiều lớp để xác định

Giả sử unit test tính phí pass, nhưng checkout API trả phí sai:

- Unit pass cho thấy hàm tính phí với input đã cho có thể đúng.
- Component test có thể phát hiện service truyền nhầm tổng trước giảm giá.
- Integration test có thể phát hiện JSON field bị map sai.
- System test có thể phát hiện một service khác ghi đè phí sau checkout.

Không nên dừng điều tra ở kết quả unit pass. Cần kiểm tra các ranh giới mà dữ liệu đi qua.

## 5. Evidence triangulation: đối chiếu nhiều nguồn bằng chứng

**Evidence triangulation** là cách đối chiếu các nguồn quan sát độc lập hoặc bổ sung để kiểm tra cùng một claim. Mục tiêu là tránh kết luận dựa trên một tín hiệu đơn lẻ có thể thiếu hoặc gây hiểu lầm.

### 5.1. Các nguồn evidence

| Nguồn | Có thể xác minh | Giới hạn |
| --- | --- | --- |
| API response | Contract phản hồi và dữ liệu trả về | Có thể chưa chứng minh commit hoặc xử lý nền |
| Database/read model | State được lưu và có thể đọc lại | Cần biết transaction, replica lag và đúng nguồn dữ liệu |
| Event/outbox/broker | Event được ghi hoặc message được nhận tại mốc xác định | Không tự chứng minh mọi consumer đã xử lý |
| Log | Sự kiện và lỗi được ghi nhận | Có thể thiếu, trễ, sampling hoặc log sai |
| Distributed trace | Luồng gọi giữa các service và latency | Span có thể không đầy đủ hoặc chưa phản ánh nghiệp vụ đúng |
| UI | Nội dung và trạng thái người dùng nhìn thấy | Không tự chứng minh backend state |
| External provider reference | Provider chấp nhận request/giao dịch trong phạm vi sandbox | Không luôn chứng minh kết quả production hoặc settlement cuối |

### 5.2. Đối chiếu theo cùng một định danh

Khi có thể, liên kết các nguồn bằng:

- Test run ID.
- Request/correlation ID.
- Order ID hoặc transaction reference.
- Event/message ID.
- Trace ID.
- Timestamp và timezone.

Không ghép hai log chỉ vì chúng xuất hiện gần nhau về thời gian. Cần định danh hoặc quan hệ nhân quả đủ chắc.

### 5.3. Ví dụ triangulation cho checkout

Claim: đơn đã được xác nhận và event được ghi đúng.

Evidence:

1. API response trả order ID và trạng thái được công bố.
2. Read-back từ order repository cho thấy đơn ở trạng thái CONFIRMED.
3. Outbox có đúng một event OrderConfirmed với order ID đó.
4. Trace cho thấy request đi qua Checkout Service và Order Repository.

Các nguồn này bổ sung cho nhau. Nếu API trả 200 nhưng database không có đơn, response không đủ để kết luận persistence thành công. Nếu outbox có event nhưng đơn rollback, cần điều tra transaction boundary.

### 5.4. Không đếm nhiều lần cùng một tín hiệu như bằng chứng độc lập

Ba log line được tạo từ cùng một biến trạng thái không phải ba bằng chứng độc lập. Screenshot lấy từ chính response cũng không xác minh persistence độc lập. Hãy phân biệt:

- **Independent evidence:** nguồn có cơ chế quan sát khác nhau, có thể phát hiện lỗi khác nhau.
- **Corroborating evidence:** nguồn bổ sung ngữ cảnh hoặc xác nhận cùng một sự kiện.
- **Derived evidence:** dữ liệu được tạo từ một nguồn khác, không nên coi là xác minh độc lập.

Triangulation giúp tăng độ tin cậy khi các nguồn thực sự bổ sung; nó không có nghĩa thu thập càng nhiều log càng tốt.

## 6. Boundary contracts: kiểm tra tại ranh giới

Boundary contract là thỏa thuận về dữ liệu và hành vi giữa hai thành phần. Nó có thể là API schema, event schema, repository interface, protocol hoặc quy tắc tương tác.

### 6.1. Thành phần của contract

Một contract có thể quy định:

- Tên và kiểu field.
- Field bắt buộc, nullable hoặc optional.
- Enum và giá trị hợp lệ.
- Đơn vị và quy tắc làm tròn.
- Authentication/authorization.
- Error code và cách xử lý lỗi.
- Idempotency key và retry semantics.
- Event type, schema version và ordering guarantees.
- Timeout, SLA hoặc consistency guarantees.

### 6.2. Ví dụ API contract

Giả sử Checkout Service gọi Inventory Service:

```json
{
  "order_id": "ORD-204",
  "items": [
    {
      "product_id": "P-10",
      "quantity": 2
    }
  ],
  "reservation_key": "ORD-204"
}
```

Contract có thể yêu cầu:

- order_id không rỗng.
- quantity là số nguyên dương.
- reservation_key ổn định cho cùng một thao tác logic.
- Response chứa reservation ID và trạng thái.
- Request lặp với cùng key không tạo reservation logic trùng.

Test tại boundary cần xác minh payload thật được serialize đúng và response được map đúng. Unit test chỉ gọi một interface với object trong bộ nhớ chưa chứng minh JSON/HTTP contract.

### 6.3. Contract tests giữa consumer và provider

- Consumer-side contract xác định provider cần đáp ứng điều gì để consumer hoạt động.
- Provider verification kiểm tra implementation provider đáp ứng contract.
- Schema compatibility tests kiểm tra thay đổi field/version không phá vỡ consumer.

Contract test giúp phát hiện incompatibility sớm, nhưng không thay thế system test cho workflow hoàn chỉnh hoặc test non-functional.

### 6.4. Test double phải phản ánh contract

Fake/mock nên tuân thủ cùng contract với dependency thật. Nếu mock trả response không thể xuất hiện trong provider thật, component test có thể pass trên một thế giới giả.

Nên:

- Tái sử dụng schema/contract fixtures.
- Có provider verification hoặc contract test.
- Kiểm tra error mapping và boundary values.
- Giữ mock nhỏ, chỉ mô phỏng hành vi cần thiết.
- Không sao chép implementation của provider vào fake.

## 7. Shared fixtures: chia sẻ cái gì và cô lập cái gì?

Fixture giúp chuẩn bị dữ liệu, dependency và môi trường. Dùng chung fixture có thể giảm thời gian setup, nhưng mutable shared state dễ tạo phụ thuộc thứ tự và làm khó định vị failure.

### 7.1. Phân loại fixture

| Loại fixture | Ví dụ | Cách chia sẻ |
| --- | --- | --- |
| Immutable reference data | Danh sách currency, schema version, cấu hình chỉ đọc | Có thể dùng chung nếu bất biến thật |
| Expensive infrastructure | Test container database, mock server | Có thể dùng chung process/container nhưng mỗi test có data/schema/transaction riêng |
| Mutable business entity | Cart, order, user session | Nên tạo mới cho mỗi test hoặc mỗi scenario |
| External sandbox resource | Merchant, mailbox, subscription | Namespace/ID riêng hoặc khóa theo owner |
| Clock/random generator | Fake clock, seeded generator | Instance/seed riêng theo test hoặc scenario |

### 7.2. Fixture scope rộng không đồng nghĩa state an toàn

Session-scoped database container có thể an toàn nếu mỗi test dùng transaction/schema/record riêng. Ngược lại, một dictionary nhỏ dùng chung module scope có thể gây nhiễm state ngay lập tức.

Đánh giá theo khả năng mutation và ownership, không chỉ theo kích thước tài nguyên.

### 7.3. Ví dụ fixture bất biến và mutable riêng

```python
import pytest


@pytest.fixture(scope="session")
def currency_rules():
    # Dữ liệu chỉ đọc trong toàn bộ test run
    return {
        "VND": {"minor_unit": 0},
        "USD": {"minor_unit": 2},
    }


@pytest.fixture
def cart():
    # State mutable mới cho từng test
    return {"items": [], "status": "OPEN"}


def test_cart_starts_empty(cart, currency_rules):
    assert cart["items"] == []
    assert currency_rules["VND"]["minor_unit"] == 0


def test_adding_item_changes_only_this_cart(cart):
    cart["items"].append({"product_id": "P-10", "quantity": 1})
    assert len(cart["items"]) == 1
```

Ví dụ minh họa. Nếu currency_rules chứa object lồng nhau có thể sửa, cần bảo đảm không test nào mutation; có thể dùng cấu trúc immutable hoặc trả bản sao chỉ đọc.

### 7.4. Cleanup và ownership

- Test tạo resource nào thì chịu trách nhiệm cleanup resource đó.
- Cleanup chỉ xóa theo ID/namespace thuộc test.
- Teardown phải chạy khi assertion fail hoặc test timeout.
- Không reset toàn bộ database/cache/queue dùng chung.
- Ghi nhận cleanup failure vì nó có thể ảnh hưởng test sau.

### 7.5. Fixture dùng chung trong workflow

Một acceptance scenario có thể chia sẻ user/order trong chính scenario đó vì các bước có quan hệ nghiệp vụ. Nhưng một test độc lập khác không được âm thầm dùng lại order đó. Hãy phân biệt fixture scope của scenario với fixture scope của toàn suite.

## 8. Phân bổ test theo rủi ro và chi phí

Không cần nhân bản cùng một test ở mọi tầng. Hãy đặt bằng chứng ở nơi có thể phát hiện lỗi với chi phí và tốc độ phù hợp.

| Rủi ro | Bằng chứng ưu tiên | Bổ sung khi cần |
| --- | --- | --- |
| Sai phép tính/ngưỡng | Unit test với boundary values | Component test xác minh dữ liệu được truyền đúng |
| Sai mapping request/response | Adapter/component test | Contract/integration test với mock server/provider |
| Sai SQL, constraint hoặc transaction | Database integration test | System test cho workflow nhiều service |
| Event schema không tương thích | Contract/schema test | Broker/consumer integration test |
| Sai phối hợp service | System integration test | Unit/component tests để thu hẹp từng service |
| Workflow không đáp ứng nhu cầu | Acceptance test | Unit/integration cho các quy tắc cụ thể |
| Race condition | Concurrency/integration test | Unit test cho invariant và state transition |
| Hiệu năng hệ thống | Performance/load test | Component benchmark để xác định bottleneck |

### 8.1. Chiến lược test pyramid là hướng dẫn, không phải luật cứng

Thường có nhiều unit tests nhanh, ít hơn component/integration tests và một số system/acceptance tests chọn lọc. Nhưng tỷ lệ cụ thể phụ thuộc kiến trúc và rủi ro:

- Hệ thống nhiều protocol cần nhiều contract/integration evidence.
- Domain logic phức tạp cần nhiều unit/property tests.
- Workflow người dùng trọng yếu cần acceptance coverage.
- Hệ thống phân tán cần kiểm tra retry, consistency và failure modes.

Không chạy theo hình dạng pyramid mà bỏ qua rủi ro thật.

### 8.2. Tránh trùng lặp assertion

Nếu unit test đã kiểm tra đầy đủ 20 giá trị biên, không nhất thiết chạy cả 20 trường hợp qua UI. Có thể chọn một số smoke/acceptance cases đại diện để xác minh dữ liệu đi xuyên qua workflow. Các test rộng nên kiểm tra thêm điều unit test không thể chứng minh.

## 9. Định vị nguyên nhân bằng kết quả giữa các lớp

Khi một system test fail, không kết luận ngay service nào có lỗi. Dùng kết quả của các test nhỏ và evidence tại ranh giới để thu hẹp vùng nghi ngờ.

### 9.1. Ma trận pass/fail theo lớp

| Unit | Component | Integration | System | Gợi ý điều tra |
| --- | --- | --- | --- | --- |
| Fail | Chưa cần diễn giải | Chưa cần diễn giải | Có thể fail | Bắt đầu từ logic/điều kiện nhỏ nhất |
| Pass | Fail | Có thể fail | Có thể fail | Orchestration hoặc interaction trong component |
| Pass | Pass | Fail | Có thể fail | Adapter, schema, DB, protocol hoặc boundary contract |
| Pass | Pass | Pass | Fail | Cấu hình, phối hợp nhiều service, dữ liệu xuyên hệ thống, async hoặc environment |
| Pass | Pass | Pass | Pass nhưng acceptance fail | UX, requirement interpretation, dữ liệu thực tế hoặc tiêu chí acceptance |

Ma trận là gợi ý khoanh vùng, không phải phép chứng minh tuyệt đối. Unit tests có thể thiếu case; integration test có thể không chạy cùng config production; system test có thể có test harness defect.

### 9.2. Bắt đầu từ failure có phạm vi nhỏ nhất

Khi system test fail:

1. Xác nhận test setup và actual result.
2. Tìm test nhỏ nhất có thể tái hiện cùng claim.
3. Kiểm tra unit logic với đúng input đã ghi.
4. Kiểm tra component orchestration và collaborator calls.
5. Kiểm tra request/response tại boundary.
6. Đọc state persistence và event theo cùng correlation ID.
7. Mở rộng sang trace xuyên service và environment.

Nếu unit test không có case tương ứng, việc unit suite xanh không cung cấp bằng chứng cho input đó.

### 9.3. Dùng evidence để xác định ranh giới cuối cùng đúng

Ví dụ API trả total 530.000 VND nhưng service inventory nhận request có total 500.000 VND:

- Có thể lỗi ở mapping giữa checkout API và application service.
- Nếu application service nhận đúng 530.000 nhưng domain function nhận 500.000, lỗi nằm giữa orchestration và core.
- Nếu domain function nhận đúng 530.000 nhưng trả kết quả sai, tập trung vào business rule.
- Nếu domain output đúng nhưng DB read-back sai, kiểm tra repository mapping/transaction.

Theo dõi giá trị tại boundary giúp xác định đoạn chuyển đổi nơi dữ liệu bị thay đổi.

## 10. Quy trình debugging có hệ thống

```mermaid
flowchart TD
    A["System / acceptance failure"] --> B["Xác nhận build, input, expected và actual"]
    B --> C["Gắn correlation ID và dựng timeline"]
    C --> D["Kiểm tra state và evidence tại boundary"]
    D --> E["Tạo test nhỏ tái hiện cùng claim"]
    E --> F{"Unit logic fail?"}
    F -->|Có| G["Khoanh vùng business rule/input"]
    F -->|Không| H{"Component fail?"}
    H -->|Có| I["Khoanh vùng orchestration/interaction"]
    H -->|Không| J{"Integration/contract fail?"}
    J -->|Có| K["Khoanh vùng adapter/schema/DB/protocol"]
    J -->|Không| L["Kiểm tra phối hợp service, config, async và environment"]
    G --> M["Sửa nguyên nhân và thêm regression test ở đúng layer"]
    I --> M
    K --> M
    L --> M
    M --> N["Chạy lại test nhỏ, integration và workflow liên quan"]
```

### 10.1. Bước 1 — Xác nhận failure

Ghi lại:

- Build/commit và environment.
- Test ID, run ID và test data.
- Expected result và oracle version.
- Actual result và observation point.
- Request/correlation/transaction ID.
- Tần suất và điều kiện tái hiện.

Đảm bảo failure không phải do test setup sai hoặc evidence gắn nhầm run.

### 10.2. Bước 2 — Dựng timeline

Sắp xếp các sự kiện theo cùng request/correlation ID:

1. Request vào API.
2. Application service bắt đầu.
3. Domain calculation hoàn tất.
4. Repository ghi dữ liệu.
5. Event/outbox được tạo.
6. Publisher gửi message.
7. Consumer xử lý.
8. UI/read model hiển thị trạng thái.

Timeline giúp xác định failure xuất hiện trước hay sau một boundary. Nếu clock các service lệch nhau, ưu tiên trace/span relation và sequence metadata thay vì so timestamp thô.

### 10.3. Bước 3 — Kiểm tra input/output tại boundary

Với mỗi boundary, so sánh:

- Input thực tế.
- Contract/schema.
- Output hoặc acknowledgement.
- Mapping sang mô hình nội bộ.
- Error handling và retry.

Tìm điểm đầu tiên mà dữ liệu hoặc trạng thái không còn phù hợp expected. Đây thường là vùng đáng điều tra nhất.

### 10.4. Bước 4 — Tạo test nhỏ tái hiện

Từ system failure, rút ra input tối thiểu và điều kiện cần:

- Cùng giá trị biên.
- Cùng trạng thái entity.
- Cùng role/tenant.
- Cùng request sequence.
- Cùng dependency response nếu cần.

Không sao chép toàn bộ workflow nếu chỉ cần một component để xác định lỗi mapping. Nhưng cũng không loại bỏ điều kiện gây lỗi, ví dụ concurrency hoặc transaction.

### 10.5. Bước 5 — Xác định nguyên nhân, không chỉ vị trí biểu hiện

Nơi phát hiện failure có thể khác nơi tạo defect:

- UI hiển thị sai do API mapping sai.
- API response sai do domain input sai.
- Database state sai do transaction boundary.
- Consumer lỗi do producer gửi schema không tương thích.

Ghi riêng:

- **Detection point:** nơi test phát hiện sai lệch.
- **Fault location:** vị trí code/config có defect.
- **Root cause:** lý do defect được tạo ra.
- **Impact scope:** những luồng/đối tượng bị ảnh hưởng.

### 10.6. Bước 6 — Bổ sung regression test ở nhiều phạm vi phù hợp

Sau khi sửa:

- Unit test bảo vệ quy tắc hoặc mapping nhỏ nhất.
- Component test bảo vệ orchestration liên quan.
- Integration/contract test bảo vệ boundary đã lỗi.
- System/acceptance test bảo vệ workflow quan trọng.

Không cần thêm cùng một assertion vào mọi tầng. Thêm bằng chứng tại tầng có thể phát hiện defect tái diễn với chi phí phù hợp.

## 11. Ví dụ debugging có hướng dẫn: đơn được xác nhận nhưng thiếu event

### 11.1. Hiện tượng

Checkout API trả HTTP 201 và response chứa order ID. Người dùng thấy đơn ở trạng thái CONFIRMED, nhưng downstream fulfillment không nhận được event OrderConfirmed.

### 11.2. Claim và expected result

Requirement minh họa:

- Đơn hợp lệ được lưu ở trạng thái CONFIRMED.
- Event OrderConfirmed được ghi trong outbox cùng transaction với state change.
- Publisher chuyển event tới broker theo cơ chế retry.

Các claim này khác nhau. Cần xác định đang điều tra:

- Đơn đã commit chưa?
- Outbox record đã được commit chưa?
- Publisher đã gửi message chưa?
- Broker đã nhận chưa?
- Consumer đã xử lý chưa?

### 11.3. Bằng chứng ban đầu

| Observation point | Kết quả |
| --- | --- |
| Checkout API | HTTP 201, order ID ORD-204 |
| Order read API | Order ORD-204 có status CONFIRMED |
| Outbox query | Không tìm thấy OrderConfirmed cho ORD-204 |
| Broker | Không có message với correlation ID tương ứng |
| UI | Người dùng thấy đơn đã xác nhận |

Không nên kết luận broker lỗi khi outbox chưa có record. Điểm sai lệch đầu tiên có thể nằm ở transaction tạo outbox hoặc điều kiện phát event.

### 11.4. Thu hẹp theo lớp

**Unit test**

- Kiểm tra transition từ PENDING_CONFIRMATION sang CONFIRMED.
- Kiểm tra domain event được tạo cho transition hợp lệ.
- Nếu unit test fail, xem business rule hoặc event generation.

**Component test**

- Dùng fake repository/outbox recorder.
- Xác minh application service gọi lưu state và ghi event theo contract.
- Nếu unit pass nhưng component fail, kiểm tra orchestration và điều kiện gọi port.

**Integration test**

- Dùng database thật/test container.
- Thực hiện transaction tạo đơn và outbox.
- Đọc lại cả order và outbox sau commit.
- Kiểm tra rollback không để lại một phần state.
- Nếu component pass nhưng integration fail, tập trung vào transaction, mapping hoặc schema.

**System integration test**

- Chạy publisher với broker test.
- Theo dõi correlation ID từ outbox đến broker.
- Kiểm tra acknowledgement, retry và consumer offset.
- Nếu integration DB pass nhưng system fail, kiểm tra publisher configuration, broker credentials, routing key và retry.

**Acceptance test**

- Xác minh người dùng tạo được đơn.
- Xác minh downstream fulfillment nhận và xử lý event nếu đó là tiêu chí nghiệp vụ.
- Kiểm tra trạng thái cuối có thể quan sát qua workflow.

### 11.5. Worked debugging path

1. Xác nhận build và correlation ID của ORD-204.
2. Đọc order state và outbox trong cùng database/transaction context.
3. Tạo integration test nhỏ gọi cùng application operation với dữ liệu tương đương.
4. Test cho thấy order commit nhưng outbox record không xuất hiện.
5. Unit test domain event pass; component test recorder cũng pass.
6. Đối chiếu integration configuration và phát hiện adapter ghi outbox dùng transaction manager khác.
7. Xác minh giả thuyết bằng test rollback/commit: order transaction commit nhưng outbox write bị rollback riêng.
8. Sửa transaction boundary để order và outbox cùng commit.
9. Bổ sung integration test bảo vệ atomicity.
10. Chạy system test để xác minh publisher/broker/consumer và acceptance workflow.

Đây là kịch bản minh họa. Kết luận nguyên nhân chỉ hợp lệ sau khi test và cấu hình thực tế xác nhận; không suy ra transaction manager khác nhau chỉ từ việc thiếu message.

## 12. Worked debugging path thứ hai: API và UI hiển thị khác nhau

### 12.1. Hiện tượng

API trả tổng đơn 530.000 VND nhưng UI hiển thị 500.000 VND.

### 12.2. Cách khoanh vùng

| Điểm kiểm tra | Kết quả giả định | Diễn giải |
| --- | --- | --- |
| Unit: tính tổng | 530.000 | Core calculation có thể đúng với input |
| Component: checkout response model | 530.000 | Orchestration tạo output đúng |
| API response | 530.000 | Server contract đúng tại boundary này |
| Browser network response | 530.000 | Dữ liệu tới client không sai |
| UI view model | 500.000 | Sai lệch xuất hiện trong mapping/client state |
| DOM/rendered text | 500.000 | Người dùng nhìn thấy giá trị sai |

### 12.3. Quy trình

1. Dùng cùng order ID và correlation ID để xác minh API response.
2. So sánh JSON field với UI view model.
3. Kiểm tra selector/mapping giữa total_before_discount và total_after_discount.
4. Tạo component test cho client mapping.
5. Tạo UI acceptance regression test cho hiển thị tổng tiền.

Unit test backend pass không chứng minh UI mapping đúng. Ngược lại, chỉ sửa UI assertion mà không kiểm tra API có thể bỏ sót lỗi dữ liệu từ server.

## 13. Chia sẻ fixture qua các phạm vi

Một workflow nhiều tầng có thể dùng chung dữ liệu logic, nhưng không nhất thiết dùng chung cùng một mutable object hoặc database record cho mọi test.

### 13.1. Fixture factory và dữ liệu chuẩn

Nên tạo factory tạo entity theo tham số:

```python
def make_order(
    order_id,
    region="LOCAL",
    total_after_discount=500_000,
    status="PENDING_CONFIRMATION",
):
    return {
        "order_id": order_id,
        "region": region,
        "total_after_discount": total_after_discount,
        "status": status,
    }


def test_order_factory_allows_boundary_case():
    order = make_order(
        order_id="ORD-TEST-001",
        total_after_discount=499_999,
    )
    assert order["total_after_discount"] == 499_999
```

Factory tạo dữ liệu có cấu trúc nhất quán, nhưng mỗi test vẫn nên có ID và state riêng.

### 13.2. Chia sẻ immutable fixture

Có thể chia sẻ:

- Schema version.
- Currency rules chỉ đọc.
- Static reference data đã version.
- Test container/database server nếu mỗi test có namespace/transaction riêng.

Không chia sẻ trực tiếp:

- Mutable cart/order/session.
- Một mock có call history bị test khác thay đổi.
- Fake clock mà test khác advance.
- Consumer offset hoặc queue state.

### 13.3. Cùng test data giữa các tầng?

Có thể dùng cùng một bộ dữ liệu logic để đảm bảo các tầng kiểm tra cùng scenario, nhưng cần phân biệt:

- Fixture definition dùng chung.
- Resource instance riêng cho mỗi test.
- State transition được tạo lại ở mỗi scope.
- ID/correlation ID riêng theo run.

Không lấy output của unit test rồi dùng làm trạng thái tồn tại sẵn cho integration test; integration test nên tự tạo tiền điều kiện phù hợp với ranh giới của nó.

### 13.4. Cleanup và test ownership

- Unit: giải phóng object/patch/clock trong scope test.
- Component: reset fake/spy hoặc tạo instance mới.
- Integration: transaction rollback, schema hoặc record namespace riêng.
- System: tạo tenant/account/order riêng, cleanup theo API hoặc quy trình được phép.
- Acceptance: dùng test account và dữ liệu được quản lý, tránh xóa dữ liệu của scenario khác.

Nếu cleanup thất bại, ghi nhận và xử lý rác tài nguyên; không để test sau âm thầm dùng lại state cũ.

## 14. Thiết kế test matrix để cân bằng phạm vi

Test matrix liên kết risk/claim với các lớp test và evidence.

| Claim/Risk | Unit | Component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- | --- |
| Phí giao hàng tại ngưỡng | Chính | Truyền đúng input | Mapping config/rule nếu có | Luồng checkout đại diện | Một số luồng người dùng quan trọng |
| Lưu đơn và outbox atomic | Invariant/event creation | Orchestration | Chính | Workflow xác nhận đơn | Nếu thuộc tiêu chí nghiệp vụ |
| Payment request đúng amount | Mapping rule | Call contract | Gateway contract/sandbox | Payment workflow | Hành trình thanh toán |
| UI hiển thị tổng đúng | Không phù hợp trực tiếp | Client view model | API contract | Browser/service flow | Chính |
| Race giữ hàng cuối | Invariant cơ bản | Điều phối request | DB locking/transaction | Chính | Luồng người dùng khi cần |

Ma trận không yêu cầu mọi ô đều có test. Ghi N/A khi một phạm vi không phù hợp; ghi gap khi rủi ro cần bằng chứng nhưng chưa có test.

### 14.1. Chọn test bổ sung theo khoảng trống bằng chứng

Ví dụ:

- Unit pass, integration thiếu: bổ sung test adapter/contract.
- Integration pass, system fail: thêm trace và test orchestration xuyên service.
- System pass, acceptance fail: kiểm tra usability, tiêu chí người dùng và dữ liệu thực tế.
- Acceptance pass nhưng rủi ro security chưa được kiểm tra: thêm security tests chuyên biệt.

Không thêm test chỉ để lấp đủ cột. Test phải chứng minh claim hoặc giảm một rủi ro cụ thể.

## 15. Anti-pattern khi kết hợp phạm vi

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ có end-to-end tests | Chậm, failure khó định vị | Bổ sung unit/component/integration ở ranh giới |
| Chỉ có unit tests | Bỏ sót mapping, config và protocol | Thêm contract/integration/system evidence |
| Lặp cùng assertion ở mọi tầng | Suite chậm và dư thừa | Mỗi tầng xác minh một phần claim khác nhau |
| Mock toàn bộ dependency | Không kiểm tra integration thật | Dùng test double có chọn lọc và adapter tests |
| Dùng log duy nhất để kết luận | Log có thể thiếu hoặc không phải nguồn chuẩn | Triangulate state, response, event và trace |
| Chia sẻ mutable fixture giữa test | Order dependency và flaky behavior | Factory/instance riêng, immutable shared data |
| Dùng cùng resource ID ở mọi test | Va chạm state và cleanup | ID/namespace theo test/run |
| Cho rằng unit pass nghĩa là system phải pass | Bỏ qua boundary và configuration | Kiểm tra dữ liệu qua từng boundary |
| Cho rằng system fail chứng minh service cuối cùng có lỗi | Detection point khác fault location | Dựng timeline và thu hẹp bằng test nhỏ |
| Thêm system test nhưng không có correlation ID | Khó liên kết evidence | Truyền correlation/test run ID qua workflow |
| Tuần tự hóa suite để che shared state | Giảm tốc độ và che race | Cô lập resource, chỉ lock khi có lý do |
| Bỏ qua test cleanup fail | Nhiễm state sang run sau | Theo dõi cleanup như một kết quả cần xử lý |

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Chọn phạm vi

Một hàm tính thuế trả sai khi giá trị chịu thuế đúng tại ngưỡng. API integration và UI test đều fail.

**Câu hỏi:** Nên bắt đầu ở phạm vi nào và bổ sung phạm vi nào?

**Đáp án gợi ý:** Bắt đầu bằng unit test với input biên để xác minh quy tắc. Sau đó component test kiểm tra application service truyền đúng amount; integration test nếu dữ liệu/config được lấy từ DB/API; giữ một system/acceptance case đại diện để chứng minh workflow.

### Bài tập 2 — Evidence triangulation

API trả HTTP 201, database có order, nhưng downstream không nhận event.

**Câu hỏi:** Cần kiểm tra những điểm nào theo thứ tự?

**Đáp án gợi ý:** Đọc order state và outbox cùng correlation/transaction ID; kiểm tra event type/schema; sau đó publisher, broker acknowledgement, routing và consumer. Không kết luận broker lỗi trước khi biết outbox có event hay không.

### Bài tập 3 — Boundary contract

Consumer mong field quantity là integer dương, provider gửi string "2".

**Câu hỏi:** Unit test nào có thể pass nhưng integration vẫn fail? Bằng chứng nào cần?

**Đáp án gợi ý:** Unit test domain có thể truyền integer trực tiếp và pass. Contract/integration test cần xác minh JSON serialization/deserialization, schema và validation tại boundary. Ghi request payload và provider response.

### Bài tập 4 — Shared fixture

Một session-scoped fixture tạo order mutable. Unit, component và integration tests cùng sửa status của object này.

**Câu hỏi:** Rủi ro và cách tổ chức lại?

**Đáp án gợi ý:** Các test nhiễm state và phụ thuộc thứ tự. Chỉ chia sẻ factory hoặc reference data bất biến; tạo order instance riêng cho từng test/scope. Integration test tự seed DB record riêng, không dùng object đã bị unit test thay đổi.

### Bài tập 5 — Định vị lỗi

Unit và component tests pass. Integration test database fail vì đọc lại order thiếu shipping_fee. System test cũng fail.

**Câu hỏi:** Vùng nghi ngờ đầu tiên là gì?

**Đáp án gợi ý:** Kiểm tra repository mapping, schema/migration, column mapping, transaction commit và read model. So sánh object được gửi vào repository với row được ghi và row được đọc. Không bắt đầu bằng UI vì integration đã tái hiện sai lệch tại persistence boundary.

### Bài tập 6 — System test fail nhưng các lớp nhỏ pass

Unit, component và contract tests pass; system test chỉ fail trên staging.

**Câu hỏi:** Cần xem xét điều gì?

**Đáp án gợi ý:** Deployment/config/feature flag, service discovery, credentials, routing, async timing, data state, environment drift và topology. Dùng correlation trace và cùng test input; xác minh contract tests thực sự dùng đúng version/config như staging.

### Bài tập 7 — Phân biệt detection point và root cause

UI hiển thị sai tổng tiền. Network response đúng, client view model sai.

**Câu hỏi:** Detection point, fault location và regression scope là gì?

**Đáp án gợi ý:** Detection point là UI rendered value; fault location nhiều khả năng ở client mapping/view model sau response; cần xác nhận bằng trace/debug. Thêm unit/component test cho mapping và một acceptance regression test cho hiển thị tổng.

### Bài tập 8 — Lập test matrix

Workflow tạo invoice gồm validate amount, sinh ID, lấy thời gian, lưu DB và phát event.

**Câu hỏi:** Phân bổ bằng chứng theo lớp?

**Đáp án gợi ý:**

- Unit: amount validation và invoice state với ID/time đầu vào.
- Component: application orchestration, repository/event ports.
- Integration: SQL mapping, transaction, outbox schema.
- System integration: publisher, broker và consumer.
- Acceptance: người dùng tạo và xem invoice theo workflow.

### Bài tập 9 — Một log line có đủ không?

Log ghi “OrderConfirmed published”, nhưng consumer không thấy message.

**Câu hỏi:** Evidence nào cần đối chiếu?

**Đáp án gợi ý:** Xác định log được ghi trước hay sau broker acknowledgement; kiểm tra outbox, publish attempt, broker ack, routing key/topic, consumer group/offset, correlation ID và retry/dead-letter queue. Log line đơn lẻ không chứng minh message đã được broker nhận.

## 17. Checklist xây dựng chiến lược phạm vi

### Risk và claim

- [ ] Mỗi test gắn với requirement/risk hoặc claim cụ thể.
- [ ] Oracle và expected result có nguồn/version.
- [ ] Đã xác định boundary nơi defect có thể xuất hiện.
- [ ] Đã ghi phần chưa có bằng chứng.

### Phân bổ lớp

- [ ] Unit tests bao phủ logic, invariant và boundary values.
- [ ] Component tests bao phủ orchestration và interaction có ý nghĩa.
- [ ] Integration tests kiểm tra adapter, schema, protocol, persistence và transaction.
- [ ] System tests kiểm tra phối hợp service và workflow.
- [ ] Acceptance tests xác minh tiêu chí nghiệp vụ/người dùng quan trọng.
- [ ] Không lặp assertion rộng ở mọi tầng nếu không tạo bằng chứng mới.

### Evidence triangulation

- [ ] Response, state, event, log/trace và UI được chọn theo claim.
- [ ] Các nguồn được liên kết bằng ID/correlation phù hợp.
- [ ] Phân biệt independent, corroborating và derived evidence.
- [ ] Không suy diễn vượt quá observation point.

### Fixture và cô lập

- [ ] Shared fixture bất biến thật hoặc có ownership rõ.
- [ ] Mutable state được tạo riêng theo test/scenario.
- [ ] Resource ID/namespace không va chạm.
- [ ] Cleanup đúng ownership và có xử lý failure.
- [ ] Integration/system tests có dữ liệu và môi trường đại diện.

### Debugging và bảo trì

- [ ] Có thể thu hẹp failure từ system xuống boundary/component/unit.
- [ ] Có test nhỏ tái hiện cùng claim.
- [ ] Detection point được phân biệt với fault location/root cause.
- [ ] Regression test được đặt ở tầng có khả năng phát hiện lỗi tái diễn.
- [ ] Test matrix được cập nhật khi risk/contract thay đổi.

---

## Ghi nhớ

Kết hợp phạm vi kiểm thử giúp tạo bằng chứng bổ sung: unit tests xác minh quy tắc, component tests xác minh orchestration, integration tests xác minh boundary contracts và persistence, system tests xác minh phối hợp service, acceptance tests xác minh mục tiêu nghiệp vụ. Đối chiếu response, state, event, log, trace và UI theo cùng định danh để tránh kết luận từ một tín hiệu đơn lẻ. Chia sẻ fixture bất biến khi an toàn, tạo state mutable riêng và cleanup theo ownership. Khi failure xuất hiện, bắt đầu từ claim và evidence, dựng timeline, kiểm tra boundary, tạo test nhỏ và thu hẹp vùng lỗi; detection point không tự động là root cause. **Một chiến lược tốt không chạy mọi test ở mọi tầng, mà đặt đúng bằng chứng tại đúng ranh giới để vừa phát hiện defect vừa định vị nguyên nhân với chi phí hợp lý.**
