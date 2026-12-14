# Không đồng nhất mọi kiểm thử qua HTTP hoặc cơ sở dữ liệu với một cấp độ cố định

## 1. Giao thức và công nghệ không tự quyết định cấp độ kiểm thử

Một nhóm phát triển API đặt hàng có ba bài kiểm thử:

1. Bài thứ nhất gửi request HTTP đến route tạo báo giá. Các dependency được thay bằng fake, dữ liệu được chuẩn bị trong bộ nhớ và test chỉ kiểm tra response của thành phần pricing.
2. Bài thứ hai cũng gửi HTTP request đến route đó, nhưng sử dụng database test thật để kiểm tra transaction, constraint và dữ liệu được lưu.
3. Bài thứ ba dùng trình duyệt thực hiện hành trình từ đăng nhập, chọn sản phẩm, thanh toán sandbox đến xem đơn hàng; phía sau có nhiều service và database.

Cả ba bài đều có thể gửi HTTP request. Tuy nhiên, chúng kiểm tra những phạm vi rất khác nhau: bài đầu tập trung vào một component có ranh giới kiểm soát; bài thứ hai kiểm tra tương tác giữa ứng dụng và persistence; bài thứ ba kiểm tra một hành trình hệ thống rộng hơn.

Tương tự, một bài kiểm thử có thể truy vấn database nhưng vẫn chỉ kiểm tra một adapter hoặc một component. Một bài khác có thể kiểm tra toàn bộ hành trình người dùng và dùng database thật như một phần của hệ thống. Chỉ nhìn thấy từ khóa HTTP, SQL, database, REST hoặc browser không đủ để xác định cấp độ.

**Cấp độ kiểm thử được xác định chủ yếu bởi đối tượng/phạm vi đang được đánh giá, ranh giới thành phần được đưa vào, các tương tác cần xác minh và mục tiêu của phép thử.** HTTP và database là giao diện, công nghệ hoặc phương tiện thực thi; chúng không tự động gán nhãn unit, component, integration hay system.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá coverage theo rủi ro. Bài học thuộc chương **Cấp độ và phạm vi**, tập trung vào cách phân loại kiểm thử chính xác khi test đi qua HTTP hoặc database.

Sau bài học, bạn có thể:

- Phân biệt cấp độ kiểm thử với loại kiểm thử, giao thức và công cụ thực thi.
- Xác định phạm vi unit, component, integration, system và acceptance testing.
- Phân loại một bài test HTTP hoặc database theo ranh giới và mục tiêu thực tế.
- Giải thích vì sao cùng một endpoint hoặc truy vấn SQL có thể được kiểm tra ở nhiều cấp độ.
- Thiết kế ví dụ unit, component, integration và system test cho cùng một quy tắc nghiệp vụ.
- Chọn database, test double, HTTP client và môi trường phù hợp với bằng chứng cần thu thập.
- Tránh gắn nhãn test sai, báo coverage sai hoặc bỏ sót rủi ro ở ranh giới tích hợp.

## 2. Phân biệt cấp độ, loại, kỹ thuật và phương tiện kiểm thử

Những khái niệm này liên quan nhưng không thay thế nhau:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cấp độ kiểm thử (test level)** | Phạm vi/đối tượng nào đang được kiểm tra? | Unit, component, integration, system, acceptance |
| **Loại kiểm thử (test type)** | Đặc tính hoặc rủi ro nào đang được đánh giá? | Functional, performance, security, usability, reliability |
| **Kỹ thuật kiểm thử (test technique)** | Test được thiết kế dựa trên phương pháp nào? | Equivalence partitioning, boundary value analysis, decision table, state transition |
| **Giao diện/giao thức** | Các thành phần trao đổi qua đâu? | HTTP, REST, GraphQL, gRPC, SQL, message queue |
| **Công cụ/phương tiện** | Dùng gì để thực thi hoặc quan sát? | API client, browser automation, test runner, database client |
| **Môi trường** | Test chạy ở đâu và với phụ thuộc nào? | Process nội bộ, container, test DB, staging, sandbox |

Ví dụ: một bài kiểm thử **performance** có thể chạy ở cấp component để đo service tính giá, hoặc cấp system để đo toàn bộ checkout. Một bài kiểm thử **security** có thể kiểm tra policy function ở cấp unit, quyền truy cập API ở cấp integration hoặc hành trình hệ thống ở cấp system. Giao thức HTTP không quyết định test đó là functional, security hay performance.

### 2.1. Một test case có thể mang nhiều nhãn

Ví dụ:

> Gửi HTTP request đến API tạo đơn, dùng database test thật, gửi hai request đồng thời với cùng idempotency key và xác minh chỉ có một đơn được tạo.

Có thể mô tả bài test bằng nhiều thuộc tính:

- Cấp độ: integration test nếu mục tiêu chính là kiểm tra tương tác giữa API/service và database dưới điều kiện đồng thời.
- Loại: functional, concurrency hoặc reliability tùy câu hỏi chính.
- Giao diện: HTTP.
- Phụ thuộc: database thật trong môi trường test.
- Kỹ thuật: concurrency test, state/invariant checking.

Việc gắn nhiều nhãn giúp báo cáo chính xác hơn. Không cần ép mọi bài test chỉ có một nhãn duy nhất, nhưng cần nêu rõ **cấp độ chính và mục tiêu chính** để tránh đếm coverage trùng hoặc gây hiểu lầm.

## 3. Các cấp độ kiểm thử thường gặp

Các tổ chức có thể dùng tên và ranh giới hơi khác nhau. Một cách phân biệt thực dụng:

| Cấp độ | Đối tượng/phạm vi | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| **Unit testing** | Đơn vị nhỏ hoặc logic có trách nhiệm rõ | Logic cục bộ có đúng với đầu vào/trạng thái xác định không? | Hàm kiểm tra idempotency key hoặc tính phí |
| **Component testing** | Một thành phần có ranh giới, gồm các phần bên trong phối hợp | Thành phần có thực hiện đúng hợp đồng và hành vi không? | Pricing component gồm validator, calculator và mapper |
| **Integration testing** | Giao tiếp/tương tác giữa các thành phần hoặc hệ thống | Các phần kết nối và phối hợp đúng không? | API service ghi dữ liệu vào database test thật |
| **System testing** | Hệ thống tích hợp như một sản phẩm | Hệ thống đáp ứng yêu cầu chức năng và phi chức năng không? | Hành trình checkout qua nhiều service |
| **Acceptance testing** | Sản phẩm/khả năng theo tiêu chí chấp nhận và mục tiêu người dùng/nghiệp vụ | Bên chấp nhận có đủ bằng chứng để chấp nhận không? | UAT cho quy trình đặt hàng và hoàn tiền |

### 3.1. Unit testing

Unit test tập trung vào một đơn vị nhỏ, thường cô lập collaborator bên ngoài để kiểm tra logic và hợp đồng cục bộ. Nó thường nhanh, dễ lặp và cho biết rõ khu vực gây lỗi.

Ví dụ: hàm \`calculate_shipping_fee(tier, net_amount)\` nhận hạng thành viên và tổng tiền sau giảm giá, rồi trả phí vận chuyển. Test có thể kiểm tra các giá trị ngay dưới, đúng và trên ngưỡng mà không gọi HTTP hoặc database.

Unit test không cần phải tuyệt đối không có framework hoặc không có object khác. Điều quan trọng là phạm vi logic được xác định và các phụ thuộc không làm test vô tình kiểm tra một hệ thống lớn hơn mục tiêu.

### 3.2. Component testing

Component test kiểm tra một thành phần gồm các đơn vị nội bộ phối hợp. Thành phần có thể cung cấp API, module hoặc interface riêng. Các phần nội bộ thường chạy thật; phụ thuộc bên ngoài có thể được thay thế hoặc cấu hình có kiểm soát.

Ví dụ: test Pricing Component qua route nội bộ hoặc adapter HTTP trong process, với promotion provider được stub và repository fake. Test xác minh validation, quy tắc thành viên, giảm giá, phí giao hàng và response mapping phối hợp đúng.

### 3.3. Integration testing

Integration test tập trung vào ranh giới giữa các thành phần, nơi contract, serialization, transaction, cấu hình hoặc timing có thể sai.

Ví dụ: API tạo đơn gọi repository thực, ghi transaction vào PostgreSQL test và phát event tới message broker test. Test xác minh schema, transaction và dữ liệu giữa các thành phần nhất quán.

### 3.4. System testing

System test kiểm tra sản phẩm đã tích hợp trong phạm vi hệ thống. Nó có thể dùng HTTP API, browser, database và nhiều dịch vụ, nhưng mục tiêu là hành vi toàn hệ thống theo yêu cầu.

Ví dụ: khách đăng nhập, chọn sản phẩm, nhập voucher, checkout qua payment sandbox, nhận xác nhận và xem lịch sử đơn.

### 3.5. Acceptance testing

Acceptance test đánh giá sản phẩm theo tiêu chí chấp nhận của người dùng/nghiệp vụ/hợp đồng/vận hành. Nó có thể thực thi qua giao diện, API hoặc một quy trình nghiệp vụ. Việc test gọi HTTP không khiến nó tự động là acceptance test; cần có tiêu chí và mục tiêu chấp nhận rõ ràng.

## 4. Vì sao HTTP không đồng nghĩa với integration testing?

HTTP là giao thức truyền thông. Một test gửi HTTP request có thể kiểm tra một hàm xử lý trong process, một component, nhiều service tích hợp hoặc cả hệ thống. Cần xem điều gì thực sự nằm trong phạm vi.

### 4.1. Các tình huống HTTP khác nhau

| Tình huống | Thành phần được đưa vào | Cấp độ phù hợp thường gặp | Lý do |
| --- | --- | --- | --- |
| Gọi trực tiếp function xử lý request với dependency fake | Một handler/logic nhỏ | Unit | Không kiểm tra giao tiếp qua HTTP thực sự; mục tiêu là logic |
| Dùng in-process test client gọi route, dependency ngoài được fake | Router, middleware cần thiết và component | Component | Kiểm tra component qua interface HTTP trong process |
| Gọi API service và database test thật | API, service, persistence adapter, DB | Integration | Kiểm tra ranh giới ứng dụng–database và tác dụng phụ |
| Gọi API qua gateway, auth service và nhiều backend | Nhiều dịch vụ và giao tiếp thật | Integration hoặc system tùy phạm vi | Nếu mục tiêu là contract giữa service thì integration; nếu đánh giá sản phẩm tổng thể thì system |
| Dùng browser thực hiện hành trình người dùng qua HTTP backend | UI, API, service, database và có thể provider sandbox | System/E2E | Phạm vi là hành trình hệ thống hoàn chỉnh |
| Người dùng nghiệp vụ thực hiện kịch bản chấp nhận qua UI/API | Quy trình và tiêu chí chấp nhận | Acceptance/UAT | Mục tiêu là quyết định chấp nhận theo nhu cầu/tiêu chí |

### 4.2. HTTP test trong process có thể là component test

Một framework có thể cung cấp test client gửi request đến router mà không mở socket hoặc không khởi động server độc lập. Request vẫn đi qua route, middleware, serialization và handler. Nếu các phần này cùng tạo thành một component có ranh giới, test có thể được phân loại là component test.

Ví dụ pseudocode:

~~~python
def test_quote_endpoint_returns_pricing_breakdown(test_client):
    response = test_client.post(
        "/quotes",
        json={
            "tier": "Gold",
            "gross_amount_vnd": 410_000,
            "discount_vnd": 10_000,
        },
    )

    assert response.status_code == 200
    assert response.json()["net_amount_vnd"] == 400_000
    assert response.json()["shipping_fee_vnd"] == 0
~~~

Đây là minh họa. Nếu \`test_client\` chạy router trong process và các phụ thuộc bên ngoài được fake, test chủ yếu kiểm tra component qua HTTP adapter. Nó chưa chứng minh server thật, network, gateway hoặc database thật hoạt động đúng.

### 4.3. HTTP test có thể là integration test

Nếu test khởi động API service, dùng HTTP client và kết nối database thật trong môi trường test, phạm vi đã đi qua nhiều ranh giới. Khi mục tiêu là xác minh API và persistence phối hợp, đây là integration test phù hợp.

~~~python
def test_create_order_persists_order(api_client, test_database):
    response = api_client.post(
        "/orders",
        json={"customer_id": "cust-test-01", "items": [{"sku": "A-01", "qty": 1}]},
    )

    assert response.status_code == 201
    order_id = response.json()["order_id"]
    saved = test_database.fetch_order(order_id)
    assert saved.status == "PENDING_PAYMENT"
~~~

Điều quyết định là test kiểm tra contract API và database thực, không phải việc request có header HTTP.

### 4.4. HTTP test có thể là system hoặc acceptance test

Nếu test bao gồm nhiều dịch vụ và hành trình người dùng, mục tiêu có thể là system testing. Nếu người dùng đại diện thực hiện nhiệm vụ và đánh giá tiêu chí chấp nhận, đó có thể là UAT. Cùng một giao thức HTTP có thể xuất hiện ở nhiều cấp độ.

**Câu hỏi phân loại:** Nếu bỏ HTTP và gọi trực tiếp function, test còn kiểm tra được mục tiêu chính không? Nếu không, HTTP interface có thể là một phần quan trọng của contract. Nhưng điều đó vẫn chưa cho biết cấp độ; cần xem số lượng/range thành phần và mục tiêu của test.

## 5. Vì sao truy vấn database không tự động là system testing?

Database là nơi lưu trữ hoặc quản lý trạng thái. Test có thể truy cập database ở nhiều cấp độ, từ kiểm tra một repository đến kiểm tra toàn bộ hành trình sản phẩm.

### 5.1. Các tình huống database khác nhau

| Tình huống | Mục tiêu | Cấp độ phù hợp thường gặp |
| --- | --- | --- |
| Unit test logic domain dùng fake repository, không truy cập DB | Kiểm tra quy tắc cục bộ | Unit |
| Test một repository/DAO với DB test thật để xác minh SQL, mapping và constraint | Kiểm tra adapter persistence | Component hoặc integration tùy ranh giới đã định nghĩa |
| Test service cùng transaction, repository và DB | Kiểm tra tương tác service–persistence | Integration |
| Test migration từ schema cũ sang mới trên DB tạm | Kiểm tra migration/schema và tương thích | Component hoặc integration |
| Kiểm tra DB trong hành trình checkout qua UI và nhiều service | Đánh giá toàn hệ thống và dữ liệu cuối | System/E2E |
| Đối soát dữ liệu sau quy trình nghiệp vụ với tiêu chí bàn giao | Đánh giá kết quả được chấp nhận | Acceptance hoặc system tùy người tham gia và mục tiêu |

### 5.2. Unit test không cần database thật để kiểm tra mọi quy tắc

Giả sử service có nhiệm vụ xác định đơn có thể hủy hay không. Unit test có thể truyền trạng thái và thời gian trực tiếp:

~~~python
def test_paid_order_can_be_cancelled_before_dispatch():
    policy = CancellationPolicy()
    decision = policy.can_cancel(
        order_status="PAID",
        dispatched=False,
    )
    assert decision.allowed is True
~~~

Test này kiểm tra quy tắc domain. Nó không cần DB nếu mục tiêu không phải xác minh SQL, transaction hay mapping.

### 5.3. Test SQL hoặc repository với database thật thường kiểm tra ranh giới persistence

Nếu mục tiêu là xác minh truy vấn SQL, index, constraint, isolation hoặc transaction, cần dùng database có semantics phù hợp. Một fake in-memory không chứng minh được những hành vi này.

Ví dụ:

~~~python
def test_order_repository_enforces_unique_external_payment_id(test_db):
    repository = OrderRepository(test_db)
    repository.save(order_with_payment_id("pay-001"))

    with raises(UniqueConstraintViolation):
        repository.save(another_order_with_payment_id("pay-001"))
~~~

Đây là pseudocode. Tùy phạm vi, test có thể được gọi là repository component test hoặc integration test giữa repository và database. Cần ghi rõ DB engine/version và ranh giới đang kiểm tra.

### 5.4. DB thật không tự động làm test thành system test

Một test có thể khởi động PostgreSQL container nhưng chỉ kiểm tra một repository. Phạm vi vẫn hẹp hơn toàn hệ thống. Ngược lại, một system test có thể chỉ kiểm tra qua API và không trực tiếp query DB; điều đó không làm nó mất tính system nếu mục tiêu là hành vi toàn hệ thống.

Điều quan trọng là tránh dùng database như oracle duy nhất nếu yêu cầu nói về hành vi người dùng. Một bản ghi có thể được lưu đúng cấu trúc nhưng giao diện vẫn hiển thị sai hoặc quy trình nghiệp vụ không hoàn tất.

## 6. Ma trận ví dụ: cùng một yêu cầu, nhiều cấp độ

Xét yêu cầu minh họa:

> “Một idempotency key chỉ tạo tối đa một đơn hàng cho cùng một ý định checkout.”

| Cấp độ | Test object / phạm vi | Phép thử | Bằng chứng |
| --- | --- | --- | --- |
| Unit | Hàm kiểm tra hoặc xử lý key trong domain | Cùng key đã tồn tại thì trả quyết định không tạo mới | Kết quả hàm và trạng thái domain |
| Component | Checkout component gồm validator, order builder và idempotency handler | Gọi component hai lần với cùng key, dependency ngoài được fake | Một order trong fake repository, response nhất quán |
| Integration | Checkout service + DB transaction/unique constraint | Gửi hai request song song với cùng key vào service và DB test | Số bản ghi, transaction outcome, lỗi constraint |
| System | UI/API và các service liên quan | Khách bấm đặt, response bị mất, tải lại/trả lại cùng key | Hành trình không tạo đơn trùng, trạng thái truy vấn được |
| Acceptance | Người dùng/nghiệp vụ đánh giá hành vi khi checkout chưa rõ kết quả | Thực hiện kịch bản mất kết nối và xem hướng dẫn tiếp theo | Nhiệm vụ hoàn thành, người dùng hiểu trạng thái và tiêu chí chấp nhận |

Mỗi cấp độ cung cấp bằng chứng khác nhau. Unit test có thể chứng minh logic key đúng, nhưng không chứng minh unique constraint hoặc transaction ở DB. Integration test có thể xác minh DB không ghi trùng, nhưng chưa chắc người dùng hiểu thông báo. Acceptance test có thể kiểm tra trải nghiệm, nhưng không thay thế test concurrency kỹ thuật sâu.

### 6.1. Một rủi ro cần nhiều cấp độ

~~~mermaid
flowchart TD
    R["Rủi ro: cùng ý định checkout tạo nhiều đơn"]
    R --> U["Unit: logic idempotency"]
    R --> C["Component: checkout component"]
    R --> I["Integration: service + DB + transaction"]
    R --> S["System: UI/API + các service"]
    R --> A["Acceptance: khách hiểu và xử lý retry an toàn"]
    U --> E["Bằng chứng tổng hợp theo rủi ro"]
    C --> E
    I --> E
    S --> E
    A --> E
~~~

Không cần viết mọi cấp độ cho mọi rủi ro. Chọn các cấp độ mang lại bằng chứng cần thiết, cân bằng mức độ nghiêm trọng, xác suất xảy ra, khả năng phát hiện và chi phí test.

## 7. Phân loại test theo câu hỏi, không theo từ khóa

Khi review một test case, hãy trả lời lần lượt:

1. **Mục tiêu:** Test cần chứng minh điều gì?
2. **Test object:** Thành phần hoặc hệ thống nào là đối tượng chính?
3. **Ranh giới:** Những thành phần nào chạy thật bên trong phạm vi?
4. **Tương tác:** Test có kiểm tra giao tiếp giữa các thành phần không?
5. **Phụ thuộc:** Database, network, service ngoài là thật, fake, stub hay mock?
6. **Oracle:** Expected result đến từ requirement, contract, invariant hay tiêu chí nào?
7. **Môi trường:** Test chạy trong process, container, staging hay production?
8. **Giới hạn:** Điều gì chưa được test này chứng minh?

### 7.1. Cây quyết định tham khảo

~~~mermaid
flowchart TD
    A["Bắt đầu: test case cần phân loại"] --> B["Mục tiêu chính là logic của một đơn vị nhỏ?"]
    B -->|Có| C["Unit test"]
    B -->|Không| D["Mục tiêu là hành vi của một component có ranh giới?"]
    D -->|Có| E["Component test"]
    D -->|Không| F["Mục tiêu là giao tiếp giữa các thành phần?"]
    F -->|Có| G["Integration test"]
    F -->|Không| H["Đánh giá hệ thống tích hợp như sản phẩm?"]
    H -->|Có| I["System test"]
    H -->|Không| J["Đánh giá tiêu chí chấp nhận/người dùng/nghiệp vụ?"]
    J -->|Có| K["Acceptance test"]
    J -->|Không| L["Làm rõ mục tiêu và phạm vi trước khi gắn nhãn"]
~~~

Đây là hướng dẫn tư duy, không phải cây phân loại bắt buộc. Một bài test có thể nằm ở ranh giới component/integration hoặc system/acceptance tùy mục tiêu và cách tổ chức. Nếu hai cấp độ cùng mô tả được, hãy ghi nhãn chính, nhãn phụ và lý do.

### 7.2. Ví dụ phân loại nhanh

| Mô tả test | Không nên kết luận chỉ từ | Cách phân loại cần xem xét |
| --- | --- | --- |
| Gọi route HTTP với fake repository | HTTP | Component test nếu kiểm tra router + component; unit nếu chỉ gọi logic trực tiếp |
| Query DB để kiểm tra unique constraint | SQL/DB | Component/repository hoặc integration tùy ranh giới |
| Gọi REST API qua gateway và hai service | REST | Integration nếu mục tiêu là giao tiếp; system nếu mục tiêu là hành vi toàn hệ thống |
| Dùng browser automation tạo đơn | Browser | System/E2E; acceptance nếu người dùng/tiêu chí chấp nhận là mục tiêu chính |
| Chạy SQL migration và đối chiếu schema | Database | Component/integration theo phạm vi migration và các thành phần liên quan |
| Gọi API 1000 lần đo latency | HTTP | Performance test; cấp độ component hoặc system tùy phạm vi tải |

## 8. Chọn test double và phụ thuộc theo cấp độ

Test double giúp cô lập phần nằm ngoài ranh giới. Nhưng thay thế quá nhiều phụ thuộc có thể khiến test không kiểm tra được chính tương tác đang là rủi ro.

### 8.1. Bảng lựa chọn

| Phụ thuộc | Unit test | Component test | Integration test |
| --- | --- | --- | --- |
| HTTP client/service ngoài | Stub/mock để kiểm soát phản hồi | Fake/stub nếu nằm ngoài component | Có thể gọi service sandbox hoặc contract-compatible test service |
| Database | Thường fake repository hoặc in-memory state | Có thể dùng fake nếu persistence ngoài component | Dùng DB test phù hợp để xác minh SQL/transaction/schema |
| Clock | Fixed clock hoặc injectable time provider | Fixed clock khi cần tái hiện trạng thái | Kiểm tra timezone/clock behavior với cấu hình tích hợp phù hợp |
| Message broker | Fake publisher/consumer | Có thể dùng in-memory adapter | Broker test thật hoặc container khi rủi ro nằm ở delivery/ordering |
| File system | Fake abstraction hoặc temp file | Temp directory nếu component xử lý file | Kiểm tra quyền, encoding, storage adapter thực |

Không có một công thức cố định. Chọn phụ thuộc dựa trên mục tiêu. Nếu cần kiểm tra query SQL, fake repository làm mất bằng chứng. Nếu chỉ kiểm tra quy tắc giảm giá, kết nối database thật tạo chi phí mà không tăng giá trị.

### 8.2. Ghi rõ ranh giới trong tên và metadata test

Ví dụ:

~~~text
TC-PRICE-UNIT-01
  Mục tiêu: logic ngưỡng phí vận chuyển
  Phụ thuộc: không có DB/network; input trực tiếp

TC-PRICE-COMP-02
  Mục tiêu: pricing component và response mapping
  Phụ thuộc: fake customer repository, stub promotion provider

TC-PRICE-INT-03
  Mục tiêu: API pricing ghi/đọc dữ liệu qua PostgreSQL
  Phụ thuộc: API process + PostgreSQL test thật

TC-CHECKOUT-SYS-04
  Mục tiêu: hành trình checkout toàn hệ thống
  Phụ thuộc: browser + API + services + payment sandbox
~~~

ID chỉ là ví dụ. Metadata nên ghi ranh giới, dependency mode, môi trường và oracle để người khác hiểu test thực sự chứng minh điều gì.

## 9. Lựa chọn cấp độ theo rủi ro và chi phí

Không phải lúc nào test càng rộng càng tốt. Test rộng thường cung cấp bằng chứng gần thực tế hơn nhưng setup, thời gian và chẩn đoán có thể tốn kém. Test hẹp thường nhanh và rõ nguyên nhân nhưng có giới hạn về tương tác.

### 9.1. Cân nhắc theo loại rủi ro

| Rủi ro | Cấp độ thường có giá trị | Vì sao |
| --- | --- | --- |
| Công thức tính giá sai | Unit + component | Kiểm tra nhiều biên nhanh và phối hợp quy tắc |
| API serialize sai trường | Component/API contract + integration | Kiểm tra adapter, schema và tương thích |
| Transaction không nguyên tử | Integration | Cần DB/transaction semantics phù hợp |
| Hai service bất đồng trạng thái | Integration + system | Cần kiểm tra giao tiếp và luồng tổng thể |
| Người dùng hiểu sai trạng thái đơn | Acceptance/UAT + system | Cần quan sát nhiệm vụ và thông điệp |
| Latency toàn checkout quá cao | System performance | Nhiều service và phụ thuộc ảnh hưởng kết quả |
| Phân quyền truy cập dữ liệu | Unit policy + API integration + system/security | Cần kiểm tra logic và ranh giới bảo vệ thật |

### 9.2. Dùng nhiều cấp độ nhưng tránh trùng lặp vô ích

Một quy tắc quan trọng có thể được kiểm tra ở nhiều cấp độ với mục đích khác nhau:

- Unit test bao phủ nhiều tổ hợp dữ liệu và biên.
- Component test xác minh các phần nội bộ phối hợp.
- Integration test kiểm tra DB, API hoặc message contract thật.
- System test xác minh hành trình và tác dụng phụ.
- Acceptance test xác minh người dùng/nghiệp vụ đạt mục tiêu.

Không nên sao chép nguyên một kịch bản giống hệt ở mọi cấp độ nếu nó không bổ sung bằng chứng. Cũng không nên bỏ test ở ranh giới có rủi ro chỉ vì unit test đã pass.

### 9.3. Tối ưu feedback loop

Một bộ test hợp lý thường chạy:

- Unit test nhanh và component test phù hợp trong vòng phản hồi thường xuyên.
- Integration test theo thay đổi và trên CI.
- System/E2E và acceptance test ở các mốc phù hợp, hoặc cho hành trình rủi ro cao.
- Performance, security, resilience test theo kế hoạch và tác động thay đổi.

Đây là gợi ý tổ chức, không phải lịch bắt buộc. Hệ thống event-driven hoặc có nhiều database có thể cần integration test nhiều hơn; thư viện thuật toán có thể dựa nhiều vào unit/property-based test.

## 10. Coverage: phân loại đúng để không báo cáo sai

Nếu một nhóm gọi tất cả test HTTP là integration test, số lượng integration test có thể bị thổi phồng. Nếu tất cả test có DB là system test, báo cáo không còn cho thấy ranh giới nào đã được xác minh.

### 10.1. Coverage theo cấp độ và theo rủi ro là hai chiều khác nhau

| Góc nhìn | Câu hỏi |
| --- | --- |
| Unit coverage | Logic/đơn vị nào có test? Các nhánh và biên nào đã chạy? |
| Component coverage | Thành phần/hợp đồng nào đã được kiểm tra? |
| Integration coverage | Ranh giới giao tiếp nào đã được kiểm tra với phụ thuộc phù hợp? |
| System coverage | Hành trình hoặc yêu cầu hệ thống nào đã được kiểm tra? |
| Acceptance coverage | Tiêu chí chấp nhận/người dùng nào đã có bằng chứng? |
| Risk coverage | Rủi ro quan trọng nào có test phù hợp và kết quả hiện tại? |

Một risk ID có thể được bảo vệ bởi nhiều cấp độ. Hãy báo cáo theo rủi ro và mô tả bằng chứng ở từng cấp độ, không cộng số test của mọi cấp để tạo một tỷ lệ tổng không có ý nghĩa.

### 10.2. Ví dụ báo cáo

Giả sử có 12 test:

- 5 unit test: 5 PASS.
- 3 component test: 2 PASS, 1 FAIL.
- 2 integration test: 1 PASS, 1 BLOCKED.
- 1 system test: PASS.
- 1 acceptance test: NOT RUN.

Báo cáo phù hợp phải nêu từng nhóm và trạng thái. Không nên viết “11/12 test đã đạt” vì BLOCKED, NOT RUN và FAIL không cùng ý nghĩa. Cũng không nên kết luận hệ thống đạt vì 8 test PASS nếu test quan trọng ở integration và acceptance còn thiếu.

### 10.3. Coverage không phải bằng chứng duy nhất

Một component có 100% line coverage nhưng chưa test với database thật vẫn có thể có lỗi transaction. Một integration test PASS có thể chỉ kiểm tra happy path, không có concurrency. Một system test PASS không chứng minh mọi vai trò và dữ liệu biên. Coverage cần gắn với oracle, điều kiện, build, môi trường và rủi ro.

## 11. Quy trình phân loại một test mới hoặc test hiện có

1. **Đọc test basis:** xác định requirement, risk và hành vi cần chứng minh.
2. **Xác định test object:** function, component, API adapter, service, hệ thống hay quy trình nghiệp vụ.
3. **Vẽ ranh giới:** liệt kê phần chạy thật và phần được thay thế.
4. **Xác định mục tiêu tương tác:** test có kiểm tra contract giữa các phần không?
5. **Ghi môi trường và giao thức:** HTTP/SQL/message queue, process/container, DB thật/fake.
6. **Chọn cấp độ chính:** dựa trên scope và mục tiêu, không dựa trên từ khóa.
7. **Gắn loại/kỹ thuật phụ:** functional, security, performance, boundary, concurrency...
8. **Xác định oracle và bằng chứng:** kết quả nào chứng minh hành vi?
9. **Ghi giới hạn:** test chưa chứng minh điều gì?
10. **Review phân loại:** đảm bảo tên test, metadata và báo cáo phản ánh đúng phạm vi.

### 11.1. Mẫu mô tả test scope

~~~text
Test ID: TC-ORDER-INT-07
Mục tiêu: Xác minh API tạo đơn và database giữ trạng thái nhất quán
Cấp độ chính: Integration
Loại: Functional + concurrency
Test object: Order service và persistence adapter
Ranh giới chạy thật: HTTP API, service, repository, PostgreSQL test
Phụ thuộc thay thế: Payment provider stub
Điều kiện: Hai request cùng idempotency key gửi đồng thời
Oracle: Một đơn được tạo; response theo contract; DB không có bản ghi trùng
Evidence: Request ID, response, transaction/query result
Giới hạn: Chưa kiểm tra gateway thật hoặc hành trình UI
~~~

Mẫu này giúp người review hiểu test đang làm gì và không suy luận sai chỉ từ tên file hoặc framework.

## 12. Sai lầm thường gặp

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Test gọi HTTP luôn là integration test.” | HTTP là giao thức; test có thể chỉ kiểm tra component qua adapter | Xem ranh giới và tương tác thật |
| “Test query DB luôn là system test.” | Có thể chỉ kiểm tra một repository hoặc migration | Xác định test object và phạm vi |
| “Có database thật thì test càng tốt.” | DB thật tăng độ thực tế nhưng không cần thiết cho mọi mục tiêu | Dùng DB thật khi cần kiểm tra semantics/persistence |
| “Mock database nghĩa là unit test.” | Test có thể vẫn kiểm tra cả component | Xem mục tiêu và phạm vi bên trong |
| “Test API chỉ cần assert status code.” | Status code không chứng minh body, dữ liệu và tác dụng phụ đúng | Kiểm tra contract và invariant cần thiết |
| “Component test và integration test luôn tách biệt tuyệt đối.” | Ranh giới phụ thuộc kiến trúc và quy ước | Mô tả rõ mục tiêu, thành phần và dependency |
| “Browser test là acceptance test.” | Browser là công cụ; test có thể là system/E2E kỹ thuật | Acceptance cần tiêu chí/người dùng/nghiệp vụ làm mục tiêu |
| “Một test có một cấp độ duy nhất trong mọi ngữ cảnh.” | Test có thể kiểm tra nhiều mục tiêu hoặc ranh giới | Ghi cấp độ chính và nhãn phụ cùng lý do |
| “Tất cả test phải theo test pyramid cố định.” | Kiến trúc và rủi ro khác nhau | Phân bổ theo giá trị, chi phí và feedback |
| “Test PASS nghĩa là toàn bộ tích hợp production đúng.” | Môi trường và phụ thuộc có thể khác | Nêu giới hạn, bổ sung contract/production observability |

## 13. Bài tập thực hành

### Bài 1 — Phân loại test HTTP

Một test dùng in-process test client gọi endpoint \`POST /quotes\`. Database và dịch vụ voucher được fake. Test kiểm tra validation, tính phí và JSON response.

**Câu hỏi:** Đây là cấp độ nào? Nó chưa chứng minh điều gì?

**Gợi ý:** Thường là component test nếu route, middleware cần thiết và pricing logic được kiểm tra như một component; có thể là test hẹp hơn nếu chỉ kiểm tra một handler. Chưa chứng minh DB thật, network/gateway, voucher provider hoặc hành trình hệ thống.

### Bài 2 — Phân loại test database

Một test khởi động PostgreSQL container, chạy repository thật và kiểm tra unique constraint ngăn hai bản ghi cùng external payment ID.

**Câu hỏi:** Có thể gọi đây là system test không? Vì sao?

**Gợi ý:** Không nhất thiết. Nếu chỉ kiểm tra repository và DB contract, thường là repository component hoặc integration test. Nó chưa kiểm tra toàn bộ hệ thống.

### Bài 3 — Cùng yêu cầu, nhiều cấp độ

Yêu cầu: “Một idempotency key chỉ tạo một đơn.”

Hãy thiết kế một unit test, một component test, một integration test và một system test. Với mỗi test, nêu ranh giới, dependency và oracle.

**Gợi ý:** Unit kiểm tra logic key; component kiểm tra checkout component với fake repository; integration kiểm tra service + DB transaction; system thực hiện retry qua UI/API trên các service. Oracle chung là không tạo đơn/tác dụng phụ trùng, nhưng evidence khác nhau theo cấp độ.

### Bài 4 — Nhận diện nhãn sai

Một nhóm báo cáo “80 integration tests” vì 80 test đều dùng HTTP client. Khi review, 50 test gọi router trong process với fake dependencies, 20 test dùng DB test thật và 10 test đi qua gateway cùng nhiều service.

Hãy đề xuất cách phân loại lại và thông tin cần bổ sung.

**Gợi ý:** 50 có thể là component/API adapter test; 20 thường là integration nếu kiểm tra service–DB; 10 là integration hoặc system tùy mục tiêu. Cần ghi test object, ranh giới, dependency, oracle và cấp độ chính.

### Bài 5 — Chọn cấp độ theo rủi ro

Rủi ro: “Hai nhân viên xác nhận cùng một suất cuối cùng và hệ thống tạo hai lịch.”

**Câu hỏi:** Unit test có đủ không? Cần test nào khác?

**Gợi ý:** Unit test có thể kiểm tra quy tắc capacity, nhưng chưa đủ để xác minh concurrency/transaction. Cần integration test với database/locking phù hợp, có thể thêm system test cho luồng nhân viên và kiểm tra trạng thái hiển thị.

### Bài 6 — Viết mô tả scope rõ ràng

Chọn một test hiện có trong dự án của bạn. Viết lại theo mẫu ở mục 11.1, nêu rõ:

- Test object và cấp độ chính.
- HTTP/SQL/message queue có được sử dụng không.
- Dependency nào chạy thật, dependency nào được thay thế.
- Oracle và evidence.
- Giới hạn chưa được chứng minh.

**Gợi ý:** Nếu chỉ ghi “API test” hoặc “DB test”, mô tả chưa đủ. Hãy nói test đang kiểm tra contract nào, ranh giới nào và kết luận nào có thể rút ra.

## 14. Checklist review cấp độ và phạm vi

- [ ] Mục tiêu kiểm thử được viết rõ, không chỉ nêu công cụ hoặc giao thức.
- [ ] Test object và ranh giới thành phần được xác định.
- [ ] Phân biệt cấp độ kiểm thử với loại, kỹ thuật và phương tiện.
- [ ] Các dependency chạy thật/fake/mock được ghi nhận.
- [ ] HTTP request không tự động bị gán nhãn integration.
- [ ] Truy vấn database không tự động bị gán nhãn system.
- [ ] Nếu test dùng DB thật, đã xác định mục tiêu là query, transaction, schema hay toàn hệ thống.
- [ ] Nếu test dùng HTTP, đã xác định phạm vi là route/component, service integration hay system journey.
- [ ] Oracle có nguồn và assertion đủ mạnh.
- [ ] Coverage được tính theo cấp độ và rủi ro với mẫu số rõ.
- [ ] Kết quả gắn với build, môi trường và evidence.
- [ ] Giới hạn của test được nêu để tránh suy rộng kết luận.

## 15. Ghi nhớ

**HTTP và database mô tả cách các phần mềm trao đổi hoặc lưu trữ dữ liệu; chúng không tự xác định cấp độ kiểm thử.** Một test HTTP có thể là component, integration, system hoặc acceptance test. Một test database có thể là component/repository test, integration test hoặc một phần của system test. Cấp độ phụ thuộc vào test object, ranh giới, tương tác và mục tiêu bằng chứng.

Khi phân loại, hãy bắt đầu từ câu hỏi cần chứng minh, xác định phần nào chạy thật và phần nào được thay thế, rồi mới chọn nhãn. Cách làm này giúp nhóm thiết kế đúng test, đọc đúng coverage, tìm đúng khoảng trống và tránh kết luận quá mức từ một bài test chỉ kiểm tra một phần của hệ thống.
