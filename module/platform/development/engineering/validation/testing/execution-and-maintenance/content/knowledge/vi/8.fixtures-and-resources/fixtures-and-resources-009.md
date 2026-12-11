# Thiết kế fixture nhỏ, rõ ràng và có thể sử dụng độc lập

Fixture là dữ liệu hoặc trạng thái chuẩn bị sẵn để một test bắt đầu từ điều kiện đã biết. Fixture tốt giúp test tập trung vào hành vi cần xác minh, giảm thao tác lặp và làm cho lần chạy có thể tái lập. Nhưng fixture quá lớn, có nhiều side effect hoặc phụ thuộc ngầm vào fixture khác có thể khiến test khó hiểu, khó chạy riêng và dễ thất bại khi chạy song song.

Thiết kế fixture cần cân bằng giữa tái sử dụng và tính độc lập. Một fixture nên có mục đích hẹp, tên phản ánh điều kiện nó tạo ra, đầu vào rõ ràng, vòng đời có thể kiểm soát và cleanup an toàn. Test cần có khả năng yêu cầu đúng những điều kiện nó cần mà không phải biết toàn bộ cơ chế nội bộ của fixture.

Trong vận hành kiểm thử, fixture là một phần của quy trình chuẩn bị dữ liệu và tài nguyên trước khi thực thi. Chất lượng fixture ảnh hưởng trực tiếp đến khả năng tái lập kết quả, thu thập bằng chứng, phân tích thất bại, chạy hồi quy và duy trì test suite trong CI/CD.

## 1. Fixture là gì và giải quyết vấn đề nào?

Fixture là thành phần chuẩn bị, cung cấp hoặc quản lý một điều kiện cần thiết cho test. Fixture có thể là:

- Dữ liệu mẫu như customer, product, order hoặc account.
- Trạng thái ban đầu trong database.
- Một file tạm, thư mục hoặc object storage.
- Một browser session hoặc API client.
- Một server giả lập, stub hoặc mock.
- Một cấu hình hoặc tài nguyên dùng chung trong phạm vi test.
- Một hàm setup và teardown tạo rồi giải phóng tài nguyên.

Fixture giúp test không phải lặp lại cùng một đoạn chuẩn bị. Thay vì mỗi test tự tạo customer, kết nối database và dọn dữ liệu, test có thể yêu cầu một fixture customer đã được chuẩn bị theo quy tắc thống nhất.

Tuy nhiên, fixture không nên che giấu hành vi quan trọng. Khi đọc test, người review vẫn cần hiểu test bắt đầu với trạng thái nào, dữ liệu nào được sử dụng và tài nguyên nào có thể bị thay đổi.

### 1.1. Fixture không đồng nghĩa với mọi loại test data

Các thuật ngữ liên quan có vai trò khác nhau:

| Thành phần | Vai trò chính | Ví dụ |
|---|---|---|
| Fixture | Chuẩn bị và quản lý trạng thái cần cho test. | Tạo customer hoạt động và cleanup sau test. |
| Factory | Tạo đối tượng hoặc bản ghi theo một bộ quy tắc. | CustomerFactory tạo customer hợp lệ. |
| Builder | Cho phép cấu hình đối tượng qua các bước rõ ràng. | OrderBuilder thêm item và địa chỉ. |
| Seed | Nạp một tập dữ liệu nền hoặc trạng thái ban đầu. | Nạp catalog và tax category. |
| Mock | Thay dependency bằng đối tượng có hành vi được lập trình để xác minh tương tác. | Mock payment gateway và kiểm tra lời gọi. |
| Stub | Cung cấp phản hồi cố định hoặc được định nghĩa trước. | Stub API tỷ giá trả về một tỷ giá cụ thể. |
| Fake | Cài đặt đơn giản nhưng có hành vi thực tế ở mức phù hợp. | Fake repository lưu dữ liệu trong bộ nhớ. |
| Resource fixture | Cấp và giải phóng tài nguyên phục vụ test. | Database connection, browser hoặc temporary directory. |

Một fixture có thể sử dụng factory, builder, seed, mock, stub hoặc resource. Fixture là lớp quản lý điều kiện và vòng đời; các thành phần còn lại là cách tạo dữ liệu hoặc mô phỏng dependency.

### 1.2. Fixture tốt giúp test độc lập như thế nào?

Một test độc lập có thể được chạy riêng mà không cần chạy một test khác trước để tạo dữ liệu. Nó tự khai báo những điều kiện cần thiết thông qua fixture hoặc setup rõ ràng.

Ví dụ, test kiểm tra hoàn tiền cần một order đã thanh toán. Test không nên phụ thuộc vào test tạo đơn chạy trước đó. Fixture có thể tạo order và payment state cần thiết, sau đó trả về các định danh để test thực hiện refund.

Độc lập không có nghĩa mỗi test phải tự triển khai lại mọi thứ. Test có thể dùng fixture chung cho database client hoặc reference catalog chỉ đọc. Điều quan trọng là trạng thái có thể thay đổi phải được cô lập và test không phụ thuộc ngầm vào thứ tự chạy.

## 2. Nguyên tắc thiết kế fixture nhỏ và rõ ràng

### 2.1. Một fixture, một mục đích chính

Fixture nên tạo một điều kiện có thể diễn đạt bằng một câu. Ví dụ:

- **active_customer** cung cấp customer đang hoạt động.
- **empty_cart** cung cấp giỏ hàng chưa có item.
- **paid_order** cung cấp order đã thanh toán.
- **temporary_upload_dir** cung cấp thư mục tạm.
- **payment_gateway_stub** cung cấp phản hồi giả lập của payment gateway.

Một fixture tên **full_checkout_environment** nhưng âm thầm tạo customer, catalog, promotion, cart, order, payment và shipment sẽ khó dùng lại. Khi test chỉ cần một order đã thanh toán, nó phải chịu nhiều điều kiện không liên quan và nhiều điểm có thể thất bại.

Có thể tạo fixture cấp cao để ghép các fixture nhỏ khi một kịch bản thực sự cần nhiều thành phần. Fixture cấp cao nên thể hiện rõ thành phần nào được ghép và vì sao.

### 2.2. Khai báo phụ thuộc tường minh

Nếu fixture cần database client, khai báo phụ thuộc đó trong chữ ký hoặc cấu hình fixture. Không tự tìm kết nối qua biến toàn cục hoặc khởi tạo một client ẩn bên trong mỗi lần được gọi.

Phụ thuộc tường minh giúp:

- Người đọc hiểu fixture cần gì.
- Test có thể thay dependency trong unit hoặc integration test.
- Framework quản lý đúng thứ tự setup và teardown.
- Dễ phát hiện vòng phụ thuộc.
- Dễ kiểm tra phạm vi chia sẻ khi chạy song song.

Ví dụ:

~~~python
@pytest.fixture
def customer_record(db_session, customer_factory):
    customer = customer_factory.create(
        db_session,
        status="ACTIVE",
    )
    yield customer
~~~

Ở đây fixture khai báo rõ database session và factory mà nó cần. Cách viết thực tế phụ thuộc framework; ý nghĩa là dependency phải nhìn thấy và có thể quản lý.

### 2.3. Đầu vào cấu hình được, mặc định an toàn

Fixture có thể nhận tham số để phục vụ nhiều trường hợp. Tuy nhiên, không nên biến nó thành một API quá tổng quát với hàng chục tham số tùy chọn.

Một fixture customer có thể nhận status, email hoặc tier nếu đây là những biến thể thường dùng và có ý nghĩa. Nếu test cần một trạng thái rất đặc biệt, có thể dùng builder hoặc factory trực tiếp để thể hiện rõ khác biệt.

Giá trị mặc định nên:

- Tạo trạng thái hợp lệ và dễ hiểu.
- Không phụ thuộc vào dữ liệu đang có trên môi trường dùng chung.
- Không tạo side effect ngoài phạm vi dự kiến.
- Không tự chọn môi trường production hoặc endpoint thật.
- Không làm test mất tính xác định.

### 2.4. Trả về đúng dữ liệu test cần

Fixture nên trả về đối tượng hoặc handle mà test cần sử dụng. Tránh trả về một object khổng lồ chứa nhiều client, record, config, log và callback không liên quan.

Nếu test cần customer và customer ID, trả về customer có ID rõ ràng. Nếu test cần tạo nhiều order, trả factory hoặc builder có interface hẹp thay vì tạo sẵn nhiều order không dùng đến.

### 2.5. Tránh logic nghiệp vụ bị che khuất

Fixture có thể tạo trạng thái nghiệp vụ, nhưng không nên tự thực hiện hành vi mà test đang cần xác minh.

Ví dụ, nếu test kiểm tra chức năng thanh toán, fixture có thể chuẩn bị cart và customer. Nó không nên tự gọi chức năng thanh toán rồi trả về một order đã thanh toán, vì như vậy test không còn kiểm tra hành vi mục tiêu.

Có thể tạo một fixture paid_order cho test hoàn tiền, vì trạng thái đã thanh toán là điều kiện đầu vào của test hoàn tiền. Ranh giới phụ thuộc vào mục tiêu của test.

## 3. Thiết kế fixture độc lập và không phụ thuộc thứ tự

### 3.1. Không dùng test khác làm bước setup

Một anti-pattern là:

1. Test A tạo customer.
2. Test B giả định customer đó đã tồn tại.
3. Test C cập nhật customer do Test B để lại.

Nếu chạy riêng Test B hoặc chạy test theo thứ tự khác, kết quả sẽ sai. Test suite cũng khó chạy song song vì trạng thái dùng chung không được kiểm soát.

Mỗi test cần tự tạo hoặc yêu cầu fixture cho trạng thái nó cần. Nếu cần kiểm tra chuỗi nghiệp vụ xuyên suốt, hãy viết một test scenario rõ ràng hoặc một workflow test có setup riêng, thay vì dựa vào thứ tự ngầm giữa nhiều test độc lập.

### 3.2. Fixture phải có setup xác định

Setup cần tạo trạng thái có thể kiểm tra. Ví dụ, fixture paid_order không chỉ gọi hàm tạo order rồi giả định thanh toán đã hoàn tất. Nó cần xác minh trạng thái payment thực sự là PAID theo cơ chế phù hợp với tầng test.

Nếu trạng thái được tạo bằng stub, ghi rõ đây là trạng thái giả lập. Nếu trạng thái được tạo qua API thật, lưu ID và response metadata. Đừng gọi hai cách đó là tương đương trong báo cáo.

### 3.3. Không dựa vào trạng thái còn sót

Fixture không nên giả định database đã có một account hoặc một product cụ thể từ lần chạy trước. Nó cần:

- Tạo dữ liệu theo run/test namespace.
- Chọn reference data có revision rõ.
- Xác minh dữ liệu trước khi trả cho test.
- Dọn dữ liệu thuộc quyền sở hữu của fixture.
- Không xóa dữ liệu do test khác tạo.

Nếu fixture dùng dữ liệu nền chỉ đọc, ghi rõ revision và tránh sửa đổi nó.

### 3.4. Chạy test theo thứ tự bất kỳ

Một test suite khỏe mạnh nên cho phép test case chạy theo thứ tự khác nhau mà vẫn cho kết quả tương đương, trong phạm vi các điều kiện đã cố định. Đây là cách phát hiện phụ thuộc thứ tự.

Có thể xác minh bằng cách:

- Chạy từng test riêng.
- Xáo trộn thứ tự test.
- Chạy một test nhiều lần liên tiếp.
- Chạy test với worker khác nhau.
- Chạy song song trên namespace riêng.

Nếu một test chỉ Pass khi chạy sau test khác, tìm trạng thái được chia sẻ và đưa setup vào đúng fixture sở hữu nó.

## 4. Phân chia fixture theo phạm vi vòng đời

Fixture thường được tạo một lần cho mỗi test, mỗi class, mỗi module, mỗi worker hoặc toàn bộ session. Phạm vi càng rộng thì chi phí setup có thể giảm, nhưng rủi ro chia sẻ trạng thái và nhiễm dữ liệu càng tăng.

### 4.1. Các phạm vi thường gặp

| Scope | Vòng đời | Dùng phù hợp cho | Rủi ro cần kiểm soát |
|---|---|---|---|
| Function/test | Tạo và dọn cho từng test. | Record có thể thay đổi, namespace riêng, transaction. | Chi phí setup tăng. |
| Class | Dùng chung trong một nhóm test. | Tài nguyên chỉ đọc hoặc trạng thái được quản lý rõ. | Test trong class có thể ảnh hưởng nhau. |
| Module/file | Dùng chung trong một file test. | Catalog snapshot hoặc server test nhẹ. | Phụ thuộc giữa test trong file. |
| Worker | Một instance cho mỗi worker. | Browser hoặc client không thread-safe. | Tài nguyên worker vẫn có thể chứa state tồn dư. |
| Session/job | Dùng trong toàn bộ phiên test. | Connection pool, immutable reference data hoặc service container. | Một lỗi hoặc mutation có thể ảnh hưởng toàn bộ suite. |

Tên scope và hành vi thực tế phụ thuộc framework. Cần kiểm tra chính sách teardown và cách framework xử lý khi test bị hủy.

### 4.2. Chọn scope nhỏ nhất phù hợp

Quy tắc thực tế là dùng scope hẹp nhất bảo đảm tính đúng và thời gian chạy chấp nhận được.

- Dữ liệu có thể bị cập nhật: thường nên ở scope test hoặc namespace riêng.
- Reference data bất biến: có thể dùng chung ở scope rộng hơn.
- Browser session có state: thường cần riêng cho test hoặc worker tùy cách chạy.
- Database connection pool: có thể dùng chung nếu thread/process safety được bảo đảm.
- Temporary file: nên được giới hạn theo test hoặc worker để tránh va chạm.

Không chọn session scope chỉ vì setup đắt. Nếu một test thay đổi dữ liệu dùng chung, tất cả test khác có thể nhận kết quả không xác định.

### 4.3. Phân biệt fixture scope với data lifetime

Fixture có thể kết thúc nhưng dữ liệu do fixture tạo vẫn còn trong database. Ngược lại, fixture scope dài không có nghĩa dữ liệu được phép thay đổi.

Cần ghi riêng:

- Fixture được tạo khi nào và hủy khi nào.
- Dữ liệu được tạo ở đâu và tồn tại đến khi nào.
- Resource được cấp cho ai và ai chịu trách nhiệm giải phóng.
- Cleanup được thực hiện ngay hay theo job định kỳ.
- Dữ liệu thất bại có được giữ lại để điều tra không.

## 5. Setup và teardown an toàn

Fixture có tài nguyên hoặc tạo dữ liệu cần quản lý vòng đời. Setup chuẩn bị tài nguyên; teardown giải phóng tài nguyên và dọn dữ liệu trong phạm vi sở hữu.

### 5.1. Nguyên tắc setup

Setup nên:

- Thực hiện các bước cần thiết theo thứ tự phụ thuộc.
- Kiểm tra kết quả sau khi tạo.
- Ghi lại resource ID và namespace.
- Có timeout và xử lý lỗi rõ ràng.
- Không tạo dữ liệu ngoài mục đích.
- Có thể chạy lại theo chính sách idempotent.

Ví dụ, fixture temporary directory cần tạo đúng một thư mục cho test, kiểm tra thư mục có thể ghi và trả về path. Nó không nên tự tạo thêm file hoặc tải dữ liệu nếu test không yêu cầu.

### 5.2. Nguyên tắc teardown

Teardown nên:

- Chỉ xóa tài nguyên fixture sở hữu.
- Chạy cả khi test thất bại hoặc bị exception.
- Có timeout riêng và ghi lỗi cleanup.
- Có thể được gọi nhiều lần mà không gây lỗi dây chuyền.
- Không che lấp exception gốc của test.
- Ghi trạng thái cleanup thành công hay thất bại.

Nếu cleanup thất bại, báo cáo cần thể hiện riêng test result và cleanup result. Ví dụ, assertion có thể Fail và cleanup cũng Fail; hai vấn đề cần được theo dõi riêng.

### 5.3. Dùng cơ chế đảm bảo giải phóng

Trong code, dùng try/finally, context manager, fixture yield hoặc cơ chế teardown tương đương của framework. Tránh chỉ cleanup ở cuối test vì exception có thể khiến đoạn code đó không chạy.

Ví dụ Python tổng quát:

~~~python
@pytest.fixture
def temporary_resource():
    resource = create_resource()
    try:
        yield resource
    finally:
        delete_resource_if_owned(resource)
~~~

delete_resource_if_owned cần kiểm tra quyền sở hữu hoặc namespace trước khi xóa. Không dùng cleanup rộng kiểu xóa mọi bản ghi có cùng prefix nếu prefix có thể trùng với run khác.

### 5.4. Khi setup thất bại giữa chừng

Một fixture có thể tạo database record thành công nhưng thất bại khi tạo file hoặc đăng ký resource thứ hai. Nếu setup chưa trả về fixture handle, teardown thông thường có thể không biết cần dọn gì.

Thiết kế setup theo các bước có thể rollback:

1. Tạo resource và ghi ID ngay khi tạo.
2. Đăng ký cleanup tương ứng ngay sau mỗi bước thành công.
3. Nếu bước sau thất bại, chạy cleanup các bước đã hoàn tất.
4. Ghi lại resource còn sót nếu rollback không thành công.

Điều này đặc biệt quan trọng với fixture tạo nhiều tài nguyên bên ngoài như cloud resource, queue, bucket hoặc tài khoản test.

## 6. Kết hợp fixture nhỏ bằng composition

Một fixture lớn có thể được thay bằng nhiều fixture nhỏ, mỗi fixture quản lý một phần trạng thái. Fixture cấp cao chỉ ghép chúng cho một kịch bản cụ thể.

### 6.1. Ví dụ ghép fixture

Giả sử test hoàn tiền cần customer, order và payment đã hoàn tất. Có thể tổ chức:

~~~text
db_session
   |
   +--> active_customer
   |
   +--> available_product
              |
              v
         paid_order
              |
              v
        refund_context
              |
              v
        refund test
~~~

- active_customer tạo customer và quản lý cleanup.
- available_product cung cấp product reference chỉ đọc.
- paid_order dùng customer, product và payment setup để tạo order đã thanh toán.
- refund_context ghép các thành phần cần thiết và trả về dữ liệu cho test.

Nếu test chỉ cần paid_order, nó không cần biết cách active_customer được tạo. Nhưng dependency chain vẫn phải rõ qua khai báo fixture.

### 6.2. Tránh fixture phụ thuộc vòng

Fixture A không nên cần B trong khi B lại cần A. Vòng phụ thuộc thường cho thấy trách nhiệm bị trộn hoặc ranh giới setup chưa rõ.

Tách phần dùng chung thành fixture nền có mục đích nhỏ, hoặc chuyển logic ghép sang một fixture cấp cao. Không giải quyết vòng phụ thuộc bằng biến toàn cục hoặc gọi fixture thủ công ngoài cơ chế của framework.

### 6.3. Composition không có nghĩa tạo tất cả mọi thứ

Nếu một fixture cấp cao luôn tạo nhiều tài nguyên mà test không dùng, composition đã trở thành setup quá rộng. Chỉ ghép những fixture cần cho kịch bản và tránh side effect không liên quan.

## 7. Fixture dữ liệu, fixture giả lập và fixture tài nguyên

### 7.1. Fixture dữ liệu

Fixture dữ liệu tạo hoặc cung cấp bản ghi để test sử dụng. Nó nên thể hiện:

- Loại record và trạng thái ban đầu.
- Các trường quan trọng.
- Quan hệ với reference data hoặc record khác.
- ID và namespace.
- Cách cleanup hoặc giữ lại khi thất bại.

Ví dụ, active_customer có thể tạo một customer hợp lệ với email riêng theo run ID. Test nhận customer object và dùng ID để gọi API.

### 7.2. Fixture mock/stub/fake

Fixture mô phỏng dependency giúp test tập trung vào logic đang kiểm tra. Cần phân biệt rõ:

- Mock dùng để kiểm tra tương tác hoặc kỳ vọng lời gọi.
- Stub trả phản hồi đã định.
- Fake có hành vi đơn giản nhưng thực tế hơn mock/stub.

Không dùng mock để tuyên bố đã xác minh tích hợp thật. Báo cáo cần nêu dependency nào được thay thế và giới hạn của kết quả.

Fixture cho mock/stub nên có cấu hình theo test. Ví dụ payment_gateway_stub có thể nhận kết quả APPROVED hoặc DECLINED, nhưng không nên tự quyết định dựa trên trạng thái ngầm của test trước.

### 7.3. Fixture tài nguyên

Tài nguyên có thể là:

- Database connection hoặc transaction.
- HTTP client.
- Browser, page hoặc context.
- Temporary directory hoặc file.
- Message queue consumer/producer.
- Server test hoặc container.
- Port, socket, lock hoặc cloud resource.

Tài nguyên cần được cấp theo scope phù hợp, có timeout, ownership và cleanup. Một browser fixture có thể trả page đã cấu hình; teardown cần đóng page/context/browser theo đúng thứ tự và thu trace trước khi đóng nếu test thất bại.

### 7.4. Fixture cấu hình

Fixture cấu hình cung cấp endpoint, feature flags, timeout hoặc profile cần cho test. Cấu hình nên bất biến trong suốt test trừ khi chính test kiểm tra hành vi thay đổi cấu hình.

Ghi revision và nguồn cấu hình. Không để fixture tự đọc các biến môi trường tùy ý ở nhiều nơi; nên lấy từ config resolver chung để giá trị hiệu lực và provenance có thể truy vết.

## 8. Thiết kế fixture cho chạy song song

Một fixture chạy tốt tuần tự có thể thất bại khi nhiều worker cùng sử dụng. Nguyên nhân thường là dữ liệu hoặc tài nguyên dùng chung không được cô lập.

### 8.1. Tạo namespace theo run, worker hoặc test

Một namespace có thể được tạo từ run ID, worker ID và test ID:

~~~text
namespace = run_id + worker_id + test_id
~~~

Dùng namespace cho database schema, tenant, bucket prefix, temporary directory hoặc test account khi hệ thống hỗ trợ.

Nếu resource không hỗ trợ namespace, cần dùng cơ chế cấp phát riêng hoặc lock có thời hạn. Không giả định một tên tạm dựa trên timestamp là duy nhất.

### 8.2. Phân biệt tài nguyên chỉ đọc và có thể thay đổi

Tài nguyên chỉ đọc và bất biến có thể chia sẻ an toàn hơn. Tài nguyên mutable cần scope riêng hoặc đồng bộ.

Ví dụ:

| Tài nguyên | Chia sẻ an toàn khi | Cần cô lập khi |
|---|---|---|
| Reference catalog | Revision cố định, chỉ đọc. | Test cập nhật catalog. |
| Database session | Driver và transaction hỗ trợ concurrency. | Session giữ state hoặc không thread-safe. |
| Customer record | Test chỉ đọc. | Test cập nhật trạng thái hoặc xóa record. |
| Browser binary | Chỉ dùng file cài đặt. | Browser context/page có state. |
| Temporary directory | Chứa fixture bất biến. | Test ghi file hoặc xóa nội dung. |
| API stub | Response mapping bất biến theo test. | Stub có mutable state hoặc call history riêng. |

### 8.3. Tránh race trong setup và cleanup

Hai worker có thể cùng kiểm tra “record chưa tồn tại” rồi cùng tạo một record. Hoặc một worker cleanup record trong khi worker khác đang sử dụng nó.

Các biện pháp:

- Dùng ID duy nhất hoặc namespace riêng.
- Dùng thao tác create-if-absent/upsert có kiểm soát.
- Khóa phạm vi nhỏ nếu bắt buộc chia sẻ.
- Đăng ký cleanup theo owner và record ID cụ thể.
- Không reset toàn bộ dataset dùng chung trong lúc suite đang chạy.
- Giữ fixture chỉ đọc bất biến.

### 8.4. Xác minh với nhiều mức worker

Kiểm tra fixture ở worker 1 trước, sau đó tăng dần mức song song. Theo dõi duplicate key, cleanup failure, resource leak, thời lượng setup và flaky rate. Nếu chỉ lỗi ở mức song song cao, kiểm tra shared state và capacity trước khi tăng timeout.

## 9. Đặt tên và tổ chức fixture để dễ hiểu

Tên fixture nên mô tả trạng thái hoặc tài nguyên mà test nhận được. Tránh tên quá chung như data, setup, common hoặc environment.

Một số quy tắc hữu ích:

- Dùng danh từ hoặc cụm danh từ thể hiện kết quả: active_customer, paid_order, temporary_upload_dir.
- Nêu trạng thái nghiệp vụ quan trọng: unpaid_order, locked_account.
- Phân biệt thật và giả lập: payment_gateway_stub, real_api_client.
- Phân biệt read-only và mutable nếu có ý nghĩa: reference_catalog_snapshot.
- Tránh nhét implementation detail vào tên nếu nó không giúp người dùng fixture hiểu kết quả.

Tổ chức fixture theo phạm vi nghiệp vụ hoặc loại tài nguyên, nhưng tránh một file fixture khổng lồ chứa mọi thứ. Tách module khi trách nhiệm và dependency khác nhau. Giữ interface fixture ổn định để thay đổi nội bộ không buộc hàng loạt test phải sửa.

## 10. Fixture phải dễ quan sát và hỗ trợ chẩn đoán

Một fixture tốt không chỉ chuẩn bị thành công; nó còn giúp người vận hành hiểu điều gì đã được chuẩn bị khi có lỗi.

### 10.1. Ghi lại metadata cần thiết

Tùy loại fixture, lưu:

- Fixture ID và revision.
- Run ID, attempt ID, test ID và worker ID.
- Resource ID hoặc namespace.
- Nguồn dữ liệu và reference revision.
- Thời điểm tạo và thời điểm cleanup.
- Config hoặc generator version.
- Kết quả setup và teardown.

Không cần in toàn bộ object hoặc payload ra log. Ghi ID và các trường cần chẩn đoán, đồng thời redaction các thông tin nhạy cảm.

### 10.2. Thông báo lỗi có ngữ cảnh

Nếu fixture paid_order thất bại khi tạo payment, thông báo nên nêu bước setup, resource ID, dependency và correlation ID. Tránh chỉ ném lỗi chung như “fixture setup failed”.

Khi cleanup thất bại, ghi rõ resource nào còn tồn tại và hành động cleanup nào không hoàn tất. Nếu test đã Fail, không để lỗi cleanup thay thế mất exception gốc; ghi cả hai lỗi trong báo cáo.

### 10.3. Gắn fixture với bằng chứng lần chạy

Test report hoặc run manifest nên liên kết fixture revision, record IDs, namespace và artifact. Điều này giúp người điều tra khôi phục dữ liệu mà không phải đoán fixture nào đã được sử dụng.

Nếu fixture được tạo động, lưu input parameters hoặc seed cần thiết để tái tạo. Nếu fixture dùng snapshot, lưu snapshot ID, checksum và schema revision.

## 11. Quản lý fixture trong CI/CD

Fixture cần hoạt động nhất quán trên máy local và CI. Khác biệt về runner, đường dẫn, quyền truy cập, concurrency hoặc thời gian có thể làm setup thành flaky.

### 11.1. Chuẩn hóa môi trường

- Dùng đường dẫn tương đối hoặc thư mục tạm do runner cấp.
- Không phụ thuộc vào file nằm trên máy của một kỹ sư.
- Cố định phiên bản runtime và dependency quan trọng.
- Cấp quyền tối thiểu cho database, storage và browser.
- Xác định timeout setup/teardown.
- Xác minh resource và artifact store trước khi chạy suite.

### 11.2. Phân tầng fixture theo pipeline

| Giai đoạn | Fixture thường dùng | Mục tiêu |
|---|---|---|
| Unit test | In-memory object, fake, stub. | Nhanh, cô lập logic. |
| Pull request | Fixture nhỏ, dữ liệu riêng, dependency được kiểm soát. | Phản hồi sớm và ổn định. |
| Integration | Database/schema riêng, reference snapshot, API client. | Xác minh hợp đồng giữa các thành phần. |
| Nightly regression | Dataset versioned, resource có cleanup và concurrency limit. | Bao phủ luồng rộng hơn. |
| Release candidate | Fixture gần production, dữ liệu tổng hợp đại diện, bằng chứng đầy đủ. | Xác minh trước phát hành. |

Không nên dùng một fixture E2E nặng trong mọi unit test. Chọn fixture theo tầng và rủi ro cần xác minh.

### 11.3. Chặn test khi fixture không sẵn sàng

Nếu setup bắt buộc thất bại, test phụ thuộc nên được đánh dấu Blocked hoặc Setup Error theo quy ước, không báo như assertion failure của sản phẩm.

Pipeline cần lưu:

- Fixture nào thất bại.
- Bước setup nào không hoàn tất.
- Dependency và resource liên quan.
- Log và artifact.
- Test nào chưa bắt đầu vì phụ thuộc đó.
- Kết quả cleanup.

Điều này tránh việc một lỗi database setup tạo ra hàng trăm defect giả trong báo cáo.

### 11.4. Quản lý tài nguyên tồn dư

CI runner có thể bị hủy giữa chừng. Cleanup trong process không phải lúc nào cũng chạy. Với cloud resource, container, bucket hoặc test account, cần có cơ chế cleanup định kỳ dựa trên ownership tag, run ID và thời hạn.

Cleanup job không được xóa resource không thuộc quyền sở hữu của run. Dùng tag/namespace rõ, retention và audit record để tránh xóa nhầm tài nguyên dùng chung.

## 12. Tránh những anti-pattern phổ biến

### 12.1. Fixture khổng lồ

Một fixture tạo toàn bộ môi trường nghiệp vụ khiến test phụ thuộc vào nhiều điều kiện không liên quan. Chia thành fixture nhỏ và ghép ở nơi cần.

### 12.2. Fixture có side effect ẩn

Fixture tự gọi API, thay feature flag, cập nhật catalog hoặc tạo nhiều tài khoản mà không thể hiện trong interface sẽ gây khó chẩn đoán. Khai báo phụ thuộc và hành động rõ ràng; tách setup có thể thay đổi hệ thống thành fixture chuyên biệt.

### 12.3. Fixture trả về singleton mutable dùng chung

Nhiều test cùng sửa một object toàn cục có thể làm state rò rỉ giữa test. Dùng instance riêng theo test hoặc fixture immutable nếu có thể chia sẻ.

### 12.4. Fixture phụ thuộc thứ tự

Fixture đọc dữ liệu do một fixture khác tạo nhưng không khai báo dependency, hoặc test dựa vào record của test trước. Khai báo dependency tường minh và setup đầy đủ.

### 12.5. Cleanup không có ownership

Cleanup theo điều kiện quá rộng có thể xóa dữ liệu của worker khác. Mỗi fixture cần biết resource ID và namespace mà nó sở hữu; chỉ cleanup đúng phạm vi đó.

### 12.6. Fixture giả lập bị nhầm với tích hợp thật

Test dùng stub có thể Pass dù dịch vụ thật không hoạt động. Báo cáo cần nêu dependency được thay thế và giữ các integration test phù hợp để xác minh kết nối thật.

### 12.7. Quá nhiều tham số tùy chọn

Một fixture có nhiều boolean như with_payment, with_shipment, with_coupon, with_invoice có thể tạo nhiều tổ hợp khó hiểu. Tách fixture theo trạng thái có ý nghĩa hoặc dùng builder có API rõ ràng.

### 12.8. Dùng fixture để che expected value

Fixture không nên tính expected bằng cùng logic sản phẩm. Test oracle phải độc lập để tránh cùng một defect làm sai cả actual lẫn expected.

## 13. Ví dụ thực tế: fixture cho test hoàn tiền

Giả sử nhóm cần kiểm tra API hoàn tiền. Test cần một order đã thanh toán, customer hợp lệ và payment gateway được kiểm soát.

Có thể thiết kế các fixture:

- db_session: cấp transaction hoặc session riêng cho test.
- active_customer: tạo customer trong namespace của test.
- catalog_product: cung cấp product reference theo revision cố định.
- paid_order: tạo order và trạng thái payment đã xác minh.
- payment_gateway_stub: trả phản hồi đã định cho thao tác refund.
- refund_client: cung cấp API client với endpoint và timeout từ config.
- cleanup_registry: ghi nhận resource do test tạo để cleanup.

Luồng test:

~~~text
db_session
   |
   +--> active_customer
   |
   +--> catalog_product
             |
             v
          paid_order
             |
             +--> payment_gateway_stub
             |
             v
         refund_client
             |
             v
        refund test
             |
             v
       assertions
             |
             v
       cleanup
~~~

Test có thể xác minh:

1. Request hoàn tiền dùng đúng order ID và số tiền.
2. API từ chối số tiền lớn hơn số đã thanh toán.
3. Khi gateway chấp nhận, trạng thái refund được cập nhật theo hợp đồng.
4. Khi gateway từ chối, hệ thống giữ trạng thái nhất quán và ghi nhận lỗi phù hợp.
5. Dữ liệu được cleanup trong namespace của test.

Fixture paid_order nên tạo trạng thái thanh toán cần thiết cho test hoàn tiền, nhưng không nên gọi chính API refund. Fixture payment_gateway_stub phải cho phép test cấu hình phản hồi cụ thể và ghi nhận request để assertion.

Nếu test thất bại, report cần liên kết customer ID, order ID, gateway stub scenario, run ID và trace. Khi test chạy song song, mỗi test có order và namespace riêng để tránh hoàn tiền nhầm dữ liệu của test khác.

## 14. Checklist review fixture

### Mục đích và interface

- [ ] Fixture có một mục đích chính, diễn đạt được bằng một câu.
- [ ] Tên thể hiện trạng thái hoặc tài nguyên mà test nhận.
- [ ] Đầu vào và mặc định rõ ràng.
- [ ] Dependency được khai báo tường minh.
- [ ] Trả về đúng object hoặc handle mà test cần.
- [ ] Không chứa expected logic của hành vi đang kiểm tra.

### Tính độc lập và vòng đời

- [ ] Test có thể chạy riêng mà không cần test khác tạo dữ liệu trước.
- [ ] Không phụ thuộc ngầm vào thứ tự chạy.
- [ ] Scope phù hợp với khả năng thay đổi của dữ liệu/tài nguyên.
- [ ] Setup xác minh trạng thái sau khi tạo.
- [ ] Teardown chạy khi test lỗi hoặc bị hủy.
- [ ] Cleanup chỉ xóa resource thuộc quyền sở hữu.
- [ ] Setup/teardown có timeout và xử lý lỗi.

### Chạy song song và CI/CD

- [ ] Dữ liệu mutable có namespace riêng.
- [ ] Tài nguyên dùng chung là immutable hoặc concurrency-safe.
- [ ] Không có race trong setup/cleanup.
- [ ] Đường dẫn và quyền truy cập hoạt động trên runner.
- [ ] Fixture version và config revision được ghi.
- [ ] Setup failure được báo riêng với assertion failure.
- [ ] Có cách dọn resource tồn dư sau khi job bị hủy.

### Quan sát và bảo mật

- [ ] Run/test/resource IDs được lưu trong metadata.
- [ ] Log có ngữ cảnh nhưng không chứa secret.
- [ ] Artifact liên kết được với test report.
- [ ] Dữ liệu nhạy cảm được tổng hợp hoặc redaction.
- [ ] Retention và owner rõ ràng.
- [ ] Fixture thay đổi có review và regression phù hợp.

## 15. Đo lường sức khỏe của hệ thống fixture

Fixture cũng cần được bảo trì và theo dõi. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Fixture setup failure rate | Tỷ lệ setup thất bại. | Phân loại lỗi fixture, dependency và môi trường. |
| Setup/teardown duration | Chi phí chuẩn bị và cleanup. | Tìm fixture nặng hoặc bước thừa. |
| Cleanup failure rate | Tỷ lệ resource không được giải phóng. | Sửa ownership và teardown, bổ sung cleanup job. |
| Flaky rate theo fixture | Test dùng một fixture có kết quả không ổn định. | Kiểm tra shared state, dữ liệu và race condition. |
| Fixture usage | Số test hoặc suite sử dụng fixture. | Tìm fixture lỗi thời hoặc quá phổ biến, khó thay đổi. |
| Dependency depth | Độ sâu chuỗi fixture phụ thuộc. | Tách fixture quá phức tạp hoặc vòng dependency. |
| Resource leak | Số resource còn tồn tại sau run. | Theo dõi namespace và cleanup. |

Không tối ưu bằng cách chỉ giảm thời gian setup. Một fixture nhanh nhưng chia sẻ state không an toàn sẽ làm tăng flaky test và chi phí triage. Cần đọc chỉ số cùng tỷ lệ Pass/Fail, mức song song và phạm vi test sử dụng fixture.

## Kết luận

Fixture tốt có mục đích hẹp, interface rõ, dependency tường minh, scope phù hợp và vòng đời an toàn. Fixture nhỏ có thể được ghép thành kịch bản lớn khi cần, nhưng mỗi thành phần vẫn nên chạy và được kiểm tra độc lập. Dữ liệu mutable cần được cô lập; tài nguyên phải có owner, timeout và cleanup; mock/stub cần được phân biệt với dependency thật.

Khi fixture được version hóa, ghi metadata theo run/test ID và tích hợp đúng vào CI/CD, nhóm có thể tái lập trạng thái đầu vào, phân biệt lỗi setup với lỗi sản phẩm, phân tích flaky test và duy trì regression suite. Review fixture như một phần của mã kiểm thử giúp test suite tiếp tục dễ hiểu và đáng tin khi hệ thống phát triển.
