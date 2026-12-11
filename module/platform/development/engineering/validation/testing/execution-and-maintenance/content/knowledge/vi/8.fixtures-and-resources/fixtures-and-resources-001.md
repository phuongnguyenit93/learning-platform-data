# Vai trò của setup, teardown và phạm vi sống của fixture

Fixture là cơ chế chuẩn bị và quản lý những điều kiện mà test cần để thực thi. Một fixture có thể tạo dữ liệu mẫu, mở kết nối cơ sở dữ liệu, khởi tạo API client, đăng nhập bằng tài khoản kiểm thử, chạy container phụ thuộc hoặc tạo thư mục tạm. Sau khi test kết thúc, fixture chịu trách nhiệm giải phóng hoặc đưa tài nguyên về trạng thái có thể sử dụng an toàn.

Trong một đợt kiểm thử, setup xác lập điều kiện ban đầu; test thực hiện hành vi cần xác minh; teardown thu hồi tài nguyên và dọn trạng thái phát sinh. Phạm vi sống (scope) xác định fixture được tạo khi nào, dùng chung cho bao nhiêu test và kết thúc lúc nào. Ba khái niệm này liên kết chặt chẽ: setup và teardown mô tả vòng đời tài nguyên, còn scope xác định độ dài và ranh giới của vòng đời đó.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, fixture giúp các lần chạy có thể tái lập và tránh phụ thuộc vào trạng thái còn sót lại. Nếu setup không chuẩn bị đúng dữ liệu, test có thể thất bại vì môi trường. Nếu teardown không giải phóng tài nguyên, các lần chạy sau có thể xung đột. Nếu scope quá rộng, nhiều test có thể dùng chung trạng thái có thể thay đổi; nếu scope quá hẹp, pipeline tạo và hủy tài nguyên lặp lại, làm tăng thời gian chạy.

## 1. Fixture giải quyết vấn đề gì?

Một test hiếm khi chỉ cần gọi một hàm rồi so sánh kết quả. Test tích hợp có thể cần ứng dụng đang hoạt động, một tài khoản có vai trò cụ thể, dữ liệu đã seed, một dịch vụ phụ thuộc và một nơi lưu bằng chứng. Những điều kiện này phải được chuẩn bị nhất quán cho mỗi test run.

Không có fixture, phần chuẩn bị thường bị lặp lại trong từng test. Khi đó:

- Các test có cách tạo dữ liệu và xử lý lỗi khác nhau.
- Một test có thể quên đóng kết nối hoặc xóa tài nguyên.
- Thứ tự chạy ảnh hưởng kết quả vì test trước để lại trạng thái.
- Thay đổi cách khởi tạo tài khoản hoặc client buộc sửa nhiều test.
- Người đọc khó phân biệt logic kiểm thử với mã vận hành môi trường.

Fixture gom phần chuẩn bị và quản lý tài nguyên thành các đơn vị có tên, có quan hệ phụ thuộc và có vòng đời rõ. Test khai báo fixture cần dùng, sau đó tập trung vào hành vi và assertion.

Ví dụ, test kiểm tra người dùng chỉ đọc không được tạo đơn hàng có thể cần API client đã cấu hình endpoint và timeout, tài khoản reader, dữ liệu sản phẩm hợp lệ và một đơn vị dữ liệu độc lập. Fixture có thể cấp các điều kiện đó và thu hồi token hoặc xóa dữ liệu sau test.

## 2. Setup, test và teardown trong một vòng đời

Một vòng đời fixture điển hình có ba giai đoạn:

- **Setup:** cấp phát hoặc chuẩn bị tài nguyên, xác minh điều kiện ban đầu và cung cấp đối tượng cho test.
- **Test execution:** test sử dụng tài nguyên, thực hiện hành động và thu thập kết quả.
- **Teardown:** đóng kết nối, đăng xuất, xóa dữ liệu tạm, dừng dịch vụ hoặc trả tài nguyên về pool.

~~~mermaid
flowchart TD
    A["Bắt đầu test"] --> B["Setup fixture"]
    B --> C{"Setup thành công?"}
    C -- "Không" --> D["Báo lỗi chuẩn bị"]
    C -- "Có" --> E["Chạy test và assertion"]
    E --> F["Teardown fixture"]
    F --> G["Ghi nhận kết quả và giải phóng tài nguyên"]
    D --> H["Teardown các fixture đã setup thành công"]
    H --> I["Kết thúc"]
    G --> I
~~~

Setup cần thất bại sớm nếu điều kiện tiên quyết không đạt. Ví dụ, nếu endpoint không healthy hoặc tài khoản không có vai trò mong đợi, fixture nên báo lỗi chuẩn bị có nguyên nhân rõ ràng. Không nên để test tiếp tục rồi trả về một assertion failure gây hiểu nhầm là defect sản phẩm.

Teardown cần được thiết kế để chạy sau cả test PASS lẫn FAIL. Assertion thất bại không phải lý do để bỏ qua việc đóng kết nối hoặc xóa dữ liệu tạm.

Teardown không thể được bảo đảm trong mọi tình huống. Nếu tiến trình bị kill cưỡng bức, máy runner mất điện hoặc hạ tầng bị hủy đột ngột, mã cleanup trong tiến trình có thể không chạy. Với tài nguyên bên ngoài, cần thêm cơ chế hết hạn, TTL hoặc job dọn dẹp định kỳ.

## 3. Phân biệt fixture, setup hook và teardown hook

Các framework có thể dùng tên gọi khác nhau, nhưng có thể phân biệt như sau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Fixture | Định nghĩa tài nguyên hoặc điều kiện có thể tái sử dụng, có dependency và scope | API client, user account, database |
| Setup hook | Hook được framework gọi tại một mốc trong vòng đời test | Trước mỗi test hoặc trước mỗi suite |
| Teardown hook | Hook được framework gọi sau một mốc trong vòng đời test | Sau mỗi test hoặc sau suite |
| Factory/helper | Hàm tạo dữ liệu hoặc tài nguyên theo yêu cầu | Tạo order với dữ liệu riêng |
| Context manager | Gom thao tác mở và đóng tài nguyên trong một khối | Mở file, transaction hoặc lock |

Fixture thường mô tả rõ test cần phụ thuộc vào điều gì. Hook phù hợp với hành động chung của framework, chẳng hạn gắn metadata hoặc thu thập log cho mọi test. Không nên dùng một hook toàn cục để tạo mọi loại dữ liệu và tài khoản vì các phụ thuộc trở nên ẩn, khó điều chỉnh theo test.

Helper hoặc factory có thể được gọi từ fixture hoặc từ test để tạo nhiều đối tượng. Tuy nhiên, nếu tài nguyên cần cleanup, fixture nên giữ quyền sở hữu vòng đời hoặc trả về một factory có cleanup rõ ràng.

## 4. Scope xác định phạm vi sống của fixture

Scope là ranh giới xác định fixture được tạo và hủy theo chu kỳ nào. Scope rộng giúp tái sử dụng tài nguyên và giảm chi phí setup; scope hẹp tăng khả năng cô lập và làm cho trạng thái mỗi test dễ dự đoán.

Các scope phổ biến trong pytest:

| Scope | Thời điểm tạo | Thời điểm teardown | Phạm vi sử dụng thường gặp |
|---|---|---|---|
| function | Trước mỗi test function cần fixture | Sau test function đó | Dữ liệu riêng, transaction, object mutable |
| class | Trước test đầu tiên trong class cần fixture | Sau test cuối cùng trong class | Tài nguyên chỉ dùng trong một nhóm test |
| module | Trước test đầu tiên trong module cần fixture | Sau test cuối cùng trong module | Server hoặc dữ liệu dùng chung trong một file |
| package | Khi package bắt đầu dùng fixture | Sau khi package hoàn tất | Tài nguyên dùng chung trong một package |
| session | Khi test session bắt đầu cần fixture | Khi pytest session kết thúc | Kết nối hoặc dịch vụ đắt tiền, ổn định và an toàn khi chia sẻ |

Mặc định của pytest là function. Scope càng rộng, tài nguyên càng được tái sử dụng lâu. Nhưng một fixture session có thể được nhiều test sử dụng; nếu một test sửa trạng thái chung, các test khác có thể phụ thuộc vào thứ tự chạy.

Hãy chọn scope theo vòng đời thực tế của tài nguyên:

- Dữ liệu mà test có thể sửa thường nên dùng function.
- Transaction cơ sở dữ liệu thường nên có phạm vi function.
- API client bất biến, thread-safe và không giữ trạng thái người dùng có thể dùng session.
- Browser hoặc container dùng chung cần đánh giá kỹ tính cô lập, khả năng chạy song song và chi phí khởi tạo.
- Tài khoản có trạng thái thay đổi nên được tách theo test hoặc worker nếu nhiều test có thể ghi đồng thời.

## 5. Cách chọn scope: cân bằng tốc độ và cô lập

Không có một scope tối ưu cho mọi fixture. Hãy đánh giá theo bốn câu hỏi:

1. Setup tài nguyên tốn bao lâu và chi phí cấp phát là bao nhiêu?
2. Tài nguyên có giữ trạng thái thay đổi giữa các test không?
3. Nhiều test hoặc worker có thể sử dụng đồng thời không?
4. Có thể reset tài nguyên về trạng thái sạch một cách tin cậy không?

| Loại tài nguyên | Scope thường phù hợp | Điều kiện cần xem xét |
|---|---|---|
| Chuỗi cấu hình đã xác thực | session | Không chứa secret trong object log và không bị sửa |
| API client stateless | session hoặc module | Client thread-safe, không giữ token theo người dùng |
| Tài khoản có quyền cố định, chỉ đọc | session hoặc worker | Không test nào thay đổi trạng thái tài khoản |
| Tài khoản có thể ghi | function hoặc worker | Có cơ chế reset và không xung đột |
| Transaction database | function | Rollback được sau mỗi test |
| Bản ghi test riêng | function | Có ID riêng và cleanup |
| Container dùng chung | session hoặc worker | Có health check, cô lập dữ liệu và giới hạn song song |
| Thư mục tạm | function | Xóa sau test hoặc giữ lại có kiểm soát khi debug |

Nếu fixture chỉ đọc và bất biến, scope rộng thường hợp lý. Nếu fixture tạo hoặc thay đổi trạng thái, scope hẹp thường dễ kiểm soát hơn. Khi phải dùng tài nguyên đắt tiền ở scope rộng, hãy tạo fixture con có phạm vi hẹp để cấp dữ liệu hoặc transaction riêng cho mỗi test.

## 6. Setup và teardown bằng yield trong pytest

Với pytest, fixture có thể dùng yield để phân tách phần setup và teardown. Các câu lệnh trước yield tạo tài nguyên; giá trị được yield trả về cho test; các câu lệnh sau yield thực hiện cleanup.

~~~python
import pytest

@pytest.fixture
def temporary_order(api_client):
    order = api_client.create_order(
        customer="fixture-customer",
        items=[{"sku": "SKU-TEST-01", "quantity": 1}],
    )

    yield order

    api_client.delete_order(order["id"])
~~~

Test sử dụng fixture:

~~~python
def test_order_can_be_read(api_client, temporary_order):
    result = api_client.get_order(temporary_order["id"])

    assert result["id"] == temporary_order["id"]
    assert result["status"] == "pending"
~~~

Fixture chỉ tạo đơn khi test yêu cầu temporary_order. Sau test, phần sau yield xóa đơn. Điều này làm rõ quyền sở hữu: fixture tạo đơn thì fixture cũng chịu trách nhiệm dọn đơn.

Teardown nên xử lý trường hợp tài nguyên đã bị xóa hoặc không còn tồn tại. Nếu API delete trả về 404 khi tài nguyên đã được xóa trước đó, cleanup có thể coi đó là trạng thái đã sạch. Các lỗi cleanup khác cần được ghi nhận để không che giấu rò rỉ tài nguyên.

## 7. Đăng ký cleanup ngay khi tài nguyên được tạo

Một lỗi thường gặp là fixture tạo nhiều tài nguyên trước yield. Nếu bước setup thứ hai thất bại, phần teardown sau yield không được chạy vì fixture chưa đi đến yield. Tài nguyên được tạo ở bước đầu có thể bị bỏ lại.

Ví dụ có rủi ro:

~~~python
@pytest.fixture
def test_environment():
    database = start_database()
    service = start_service(database)  # Nếu bước này lỗi, code sau yield không chạy.

    yield {"database": database, "service": service}

    stop_service(service)
    stop_database(database)
~~~

Có thể đăng ký finalizer ngay sau khi từng tài nguyên được tạo:

~~~python
import pytest

@pytest.fixture
def test_environment(request):
    database = start_database()
    request.addfinalizer(lambda: stop_database(database))

    service = start_service(database)
    request.addfinalizer(lambda: stop_service(service))

    return {"database": database, "service": service}
~~~

Finalizer được thêm sau khi database đã được tạo, vì vậy database vẫn có cleanup nếu start_service thất bại. Khi nhiều finalizer được đăng ký, pytest chạy chúng theo thứ tự ngược với thứ tự đăng ký. Trong ví dụ, service dừng trước database, đúng với thứ tự phụ thuộc.

Một lựa chọn khác là dùng contextlib.ExitStack để quản lý nhiều context manager và bảo đảm tài nguyên đã mở được đóng khi bước setup sau đó phát sinh lỗi.

~~~python
from contextlib import ExitStack
import pytest

@pytest.fixture
def test_environment():
    with ExitStack() as stack:
        database = stack.enter_context(start_database_context())
        service = stack.enter_context(start_service_context(database))
        yield {"database": database, "service": service}
~~~

Các hàm start_database_context và start_service_context là ví dụ về context manager. Khi rời khỏi khối with, ExitStack gọi cleanup theo thứ tự ngược với thứ tự tài nguyên được đăng ký.

## 8. Thứ tự phụ thuộc và thứ tự teardown

Fixture có thể phụ thuộc fixture khác. Ví dụ, authenticated_client cần api_client và test_account; temporary_order cần authenticated_client.

~~~mermaid
flowchart TD
    A["run_config"] --> B["api_client"]
    A --> C["test_account"]
    B --> D["authenticated_client"]
    C --> D
    D --> E["temporary_order"]
    E --> F["test"]
~~~

Khi fixture phụ thuộc nhau, framework tạo fixture nền trước fixture sử dụng nó. Khi teardown, thứ tự được đảo ngược để tài nguyên ở tầng trên được giải phóng trước, sau đó mới giải phóng tài nguyên nền.

Ví dụ:

~~~python
@pytest.fixture
def api_client(run_config):
    client = ApiClient(run_config.api_base_url)
    yield client
    client.close()

@pytest.fixture
def authenticated_client(api_client, test_account):
    token = api_client.login(test_account.username, test_account.password)
    client = api_client.with_token(token)

    yield client

    api_client.revoke_token(token)
~~~

authenticated_client phụ thuộc api_client, nên nó được teardown trước. Token được thu hồi khi client vẫn còn sẵn sàng, sau đó api_client mới đóng kết nối.

Hãy khai báo dependency bằng tham số fixture rõ ràng. Không dựa vào thứ tự tên fixture, thứ tự định nghĩa trong file hoặc side effect ẩn để điều khiển setup. Dependency graph rõ giúp nhóm hiểu tài nguyên nào phải tồn tại trước tài nguyên nào.

## 9. Fixture function scope cho dữ liệu độc lập

Dữ liệu test thường cần độc lập để test có thể chạy riêng, chạy lại hoặc chạy song song. Một fixture function có thể tạo dữ liệu riêng cho từng test và xóa sau khi hoàn tất.

~~~python
import uuid
import pytest

@pytest.fixture
def test_customer(api_client):
    customer = api_client.create_customer({
        "name": "QA Customer",
        "external_ref": "test-" + uuid.uuid4().hex,
    })

    yield customer

    api_client.delete_customer(customer["id"])
~~~

Mỗi lần fixture được yêu cầu, external_ref mới được tạo. Điều này tránh xung đột khi nhiều test chạy đồng thời hoặc khi lần chạy trước để lại dữ liệu.

Dữ liệu fixture nên có định danh riêng, có thể liên kết với run ID hoặc test ID; chứa giá trị tối thiểu để test tập trung vào hành vi; có trạng thái ban đầu rõ ràng; không dựa vào dữ liệu do test khác tạo ra; có cleanup idempotent và có thể truy vết; dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách.

Không nên dùng timestamp đơn lẻ làm khóa duy nhất nếu nhiều test có thể tạo dữ liệu trong cùng đơn vị thời gian. UUID hoặc ID do hệ thống cấp thường phù hợp hơn.

## 10. Transaction và fixture cơ sở dữ liệu

Fixture database thường mở kết nối, bắt đầu transaction, cung cấp session cho test và rollback sau đó. Rollback giúp mỗi test có trạng thái ban đầu độc lập.

~~~python
import pytest

@pytest.fixture
def db_session(database_engine):
    connection = database_engine.connect()
    transaction = None
    session = None

    try:
        transaction = connection.begin()
        session = create_session(bind=connection)
        yield session
    finally:
        try:
            if session is not None:
                session.close()
        finally:
            try:
                if transaction is not None:
                    transaction.rollback()
            finally:
                connection.close()
~~~

Ví dụ này minh họa transaction ở một connection. Với ORM hoặc database cụ thể, cách gắn session và nested transaction có thể khác. Cần xác minh rằng mọi thao tác của test thực sự nằm trong transaction được rollback.

Một số tác vụ như gửi message ra broker, gọi API ngoài hoặc commit qua connection khác không thể tự động được rollback cùng transaction. Nếu test tạo side effect bên ngoài, fixture phải có cơ chế cleanup riêng hoặc sử dụng mock/sandbox.

Không chia sẻ một session ORM mutable giữa nhiều test chỉ vì engine hoặc connection pool có thể được dùng chung. Có thể dùng engine ở scope rộng và tạo session/transaction mới ở scope function.

## 11. Scope rộng cho tài nguyên đắt tiền

Một số tài nguyên mất nhiều thời gian để khởi động, ví dụ container database, browser driver hoặc server tích hợp. Có thể đặt chúng ở scope session hoặc module để giảm chi phí, rồi cung cấp fixture con ở scope hẹp cho dữ liệu và trạng thái của từng test.

~~~python
import pytest

@pytest.fixture(scope="session")
def database_container():
    container = start_test_database()
    wait_until_healthy(container)

    yield container

    container.stop()

@pytest.fixture
def db_session(database_container):
    connection = connect(database_container.connection_url)
    transaction = connection.begin()

    try:
        yield create_session(connection)
    finally:
        transaction.rollback()
        connection.close()
~~~

Container sống trong một test session, nhưng mỗi test có transaction riêng. Cách chia này giữ chi phí khởi động thấp và vẫn giới hạn thay đổi dữ liệu giữa các test.

Scope rộng chỉ an toàn khi tài nguyên nền có thể được chia sẻ theo cách đã thiết kế. Nếu container hoặc server chứa dữ liệu mutable dùng chung, cần namespace, schema hoặc database riêng cho mỗi worker. Không để test phụ thuộc vào thứ tự thực thi.

## 12. Session scope không đồng nghĩa dùng chung toàn bộ CI

Trong pytest, session là phạm vi của một tiến trình pytest. Khi dùng pytest-xdist hoặc chia test thành nhiều job CI, mỗi worker hoặc job thường có session riêng và có thể khởi tạo lại fixture session.

Vì vậy:

- Không giả định session fixture chỉ chạy một lần trên toàn bộ pipeline.
- Không dùng session fixture làm khóa phân tán hoặc cơ chế singleton toàn hệ thống.
- Nếu cần tài nguyên dùng chung giữa worker, phải dùng cơ chế điều phối bên ngoài như service được quản lý, lock có TTL hoặc tài nguyên có định danh duy nhất.
- Gắn namespace dữ liệu với worker ID hoặc run ID.
- Bảo đảm teardown của một worker không xóa tài nguyên worker khác đang dùng.

Nếu cần khởi tạo một tài nguyên đúng một lần cho nhiều job, hãy giao việc đó cho pipeline orchestration hoặc một dịch vụ quản lý tài nguyên có cơ chế đồng bộ và cleanup. Scope của fixture chỉ kiểm soát vòng đời trong phạm vi framework, không thay thế cơ chế phối hợp phân tán.

Một fixture có scope rộng cũng không thể phụ thuộc fixture có scope hẹp hơn. Ví dụ, fixture session không thể yêu cầu fixture function vì tài nguyên ngắn hạn sẽ không tồn tại đủ lâu cho fixture session. Pytest báo ScopeMismatch trong tình huống này. Hãy nâng scope của dependency nếu hợp lý hoặc tách dependency thành fixture có vòng đời phù hợp.

## 13. Autouse fixture và những tác động ẩn

Trong pytest, fixture có autouse=True được áp dụng tự động cho các test trong phạm vi của nó, ngay cả khi test không khai báo tên fixture trong tham số.

~~~python
@pytest.fixture(autouse=True)
def reset_feature_state(feature_service):
    feature_service.reset_test_state()
    yield
    feature_service.reset_test_state()
~~~

Autouse hữu ích cho điều kiện nền thực sự áp dụng cho mọi test trong một nhóm, chẳng hạn reset một trạng thái global nhẹ hoặc gắn context ID. Tuy nhiên, nó cũng có thể làm tăng thời gian chạy và tạo phụ thuộc khó nhìn thấy.

Chỉ dùng autouse khi mọi test trong scope đều cần hành vi đó. Với tài nguyên đắt tiền, tài khoản hoặc dữ liệu nghiệp vụ, nên khai báo fixture tường minh để người đọc biết test phụ thuộc điều gì.

Nếu autouse fixture làm test thất bại, thông báo cần chỉ rõ fixture và bước setup/teardown đã lỗi. Tránh để một hook ẩn làm hàng trăm test thất bại mà không có thông tin nguyên nhân.

## 14. Fixture factory cho nhiều tài nguyên trong một test

Một test đôi khi cần tạo nhiều đối tượng cùng loại, ví dụ hai khách hàng, nhiều đơn hàng hoặc nhiều tài khoản với vai trò khác nhau. Thay vì tạo fixture riêng cho từng đối tượng, fixture có thể cung cấp factory và lưu danh sách tài nguyên đã tạo để cleanup.

~~~python
import uuid
import pytest

@pytest.fixture
def customer_factory(api_client):
    created_ids = []

    def create_customer(name="QA Customer"):
        customer = api_client.create_customer({
            "name": name,
            "external_ref": "test-" + uuid.uuid4().hex,
        })
        created_ids.append(customer["id"])
        return customer

    yield create_customer

    for customer_id in reversed(created_ids):
        api_client.delete_customer(customer_id)
~~~

Test có thể tạo đúng số lượng đối tượng cần thiết:

~~~python
def test_customer_records_are_isolated(customer_factory, api_client):
    first = customer_factory("Customer A")
    second = customer_factory("Customer B")

    assert first["id"] != second["id"]
    assert api_client.get_customer(first["id"])["name"] == "Customer A"
~~~

Factory hữu ích khi số lượng hoặc dữ liệu đầu vào chỉ được xác định trong test. Fixture vẫn giữ trách nhiệm cleanup tất cả tài nguyên do factory tạo ra. Nếu một lần tạo thất bại giữa chừng, danh sách đã tạo vẫn cho phép teardown xử lý những đối tượng thành công trước đó.

## 15. Quản lý lỗi setup và teardown

Setup và teardown đều có thể thất bại. Cần phân biệt lỗi chuẩn bị môi trường, lỗi assertion của test và lỗi cleanup để báo cáo chính xác.

**Lỗi setup** có thể do endpoint không reachable, secret không đọc được, tài khoản bị khóa, container không healthy hoặc dữ liệu seed thất bại. Test chưa thực sự được đánh giá; framework nên báo lỗi fixture/setup hoặc trạng thái tương đương, không phân loại nhầm thành assertion failure.

**Lỗi trong test** xảy ra sau khi setup thành công, khi hành vi thực tế không đáp ứng mong đợi hoặc test phát sinh exception. Teardown vẫn cần được chạy để thu hồi tài nguyên.

**Lỗi teardown** xảy ra khi đóng kết nối, xóa dữ liệu, thu hồi token hoặc dừng container thất bại. Lỗi này cần được ghi nhận riêng. Không nên nuốt lỗi cleanup một cách im lặng vì tài nguyên có thể còn tồn tại và ảnh hưởng lần chạy sau.

Các nguyên tắc xử lý:

1. Đăng ký cleanup ngay sau khi cấp phát từng tài nguyên.
2. Cleanup theo thứ tự ngược với thứ tự tạo và phụ thuộc.
3. Làm cho thao tác cleanup idempotent: chạy lặp lại không gây hỏng trạng thái.
4. Có timeout cho thao tác teardown để pipeline không treo vô hạn.
5. Ghi resource ID và lỗi cleanup, nhưng không ghi secret.
6. Không để lỗi cleanup che mất nguyên nhân assertion ban đầu; báo cáo cần giữ cả hai.
7. Nếu cleanup không thể hoàn tất, tạo dấu vết để job dọn dẹp bên ngoài xử lý.

Một cleanup tốt có thể được gọi nhiều lần. Ví dụ, xóa một bản ghi đã không còn tồn tại nên được xem là hoàn tất; dừng một container đã dừng cũng không nên tạo lỗi nghiêm trọng.

## 16. Teardown khi runner bị dừng bất thường

yield, finally và finalizer xử lý tốt các luồng kết thúc bình thường hoặc exception mà framework kiểm soát. Chúng không bảo đảm chạy khi tiến trình bị kill cưỡng bức, máy runner mất kết nối hoặc hạ tầng bị hủy đột ngột.

Với tài nguyên tồn tại bên ngoài tiến trình, cần thêm biện pháp:

- Gắn TTL hoặc expiration time cho namespace, database, account và cloud resource tạm.
- Gắn nhãn tài nguyên bằng run ID, worker ID và owner.
- Có scheduled janitor để tìm và xóa tài nguyên quá hạn.
- Dùng lease hoặc lock có thời hạn thay vì khóa vô hạn.
- Ghi lại resource ID ngay sau khi tạo để có thể dọn sau khi runner chết.
- Dùng môi trường ephemeral có thể hủy toàn bộ theo run.
- Đặt giới hạn chi phí và quota cho tài nguyên tạm.

Không nên phụ thuộc duy nhất vào teardown của test framework để dọn cloud resource, tài khoản hoặc dịch vụ có vòng đời dài. Cleanup trong fixture là tuyến xử lý chính; TTL và janitor là cơ chế phục hồi khi tiến trình không thể hoàn tất teardown.

## 17. Fixture cho browser, API và tài khoản

Fixture có thể kết hợp thành một chuỗi tài nguyên có trách nhiệm rõ ràng.

Ví dụ browser fixture:

~~~python
import pytest
from selenium import webdriver

@pytest.fixture
def browser():
    driver = webdriver.Chrome()

    try:
        driver.set_window_size(1440, 900)
        yield driver
    finally:
        driver.quit()
~~~

Ví dụ API client fixture:

~~~python
@pytest.fixture(scope="session")
def api_client(run_config):
    client = ApiClient(
        base_url=run_config.api_base_url,
        timeout=run_config.request_timeout_seconds,
    )

    yield client

    client.close()
~~~

Ví dụ account fixture:

~~~python
@pytest.fixture
def authenticated_user(request, api_client, account_provider):
    account = account_provider.acquire(role="buyer")
    request.addfinalizer(lambda: account_provider.release(account))

    token = api_client.authenticate(account)
    request.addfinalizer(lambda: api_client.revoke(token))

    yield {"account": account, "token": token}
~~~

Trong thực tế, cần bảo đảm token được thu hồi trước khi account được trả về pool. Nếu account provider cấp tài khoản dùng riêng theo test, teardown có thể xóa hoặc reset tài khoản thay vì release. Nếu API client được dùng chung ở scope session, không lưu token của một người dùng vào trạng thái mutable dùng chung giữa các test.

## 18. Phạm vi sống và dữ liệu có thể thay đổi

Scope rộng có thể tạo ra trạng thái chia sẻ. Trạng thái đó bao gồm cả dữ liệu trong bộ nhớ, cookie, token, browser session, cache, feature flag và bản ghi database.

Ví dụ, một fixture session tạo browser đã đăng nhập bằng tài khoản buyer. Nếu nhiều test dùng chung browser, test đầu có thể đổi giỏ hàng hoặc đăng xuất; test sau sẽ nhận trạng thái khác với dự kiến.

| Tính chất | Cách chọn scope |
|---|---|
| Bất biến, chỉ đọc, thread-safe | Có thể dùng scope rộng |
| Mutable nhưng có reset đáng tin cậy | Có thể dùng scope rộng cho container, scope hẹp cho state |
| Mutable và không reset độc lập được | Ưu tiên scope hẹp hoặc cô lập worker |
| Chứa credential/session theo người dùng | Không chia sẻ giữa test không cùng danh tính |
| Có side effect bên ngoài | Phải có cleanup và định danh riêng |

Không dùng fixture rộng để truyền một object mutable cho nhiều test rồi hy vọng mỗi test tự khôi phục trạng thái. Nếu cần tái sử dụng kết nối, chia sẻ connection pool hoặc client bất biến, sau đó tạo transaction, session hoặc request context riêng cho mỗi test.

## 19. Parametrize fixture và quản lý nhiều cấu hình

Fixture có thể được tham số hóa để cùng một test chạy với nhiều cấu hình, ví dụ nhiều browser, role hoặc loại backend.

~~~python
import pytest

@pytest.fixture(params=["reader", "buyer"], ids=["read-only", "buyer"])
def account_role(request, account_provider):
    account = account_provider.acquire(role=request.param)

    yield account

    account_provider.release(account)
~~~

Test khai báo fixture sẽ chạy với từng role:

~~~python
def test_account_can_access_profile(api_client, account_role):
    result = api_client.get_profile(account_role)

    assert result.status_code == 200
~~~

Mỗi giá trị tham số tạo một lần setup và teardown tương ứng theo scope. Khi số lượng tham số nhân với số test tăng, số lần tạo tài nguyên cũng tăng. Cần tính chi phí và quota trước khi áp dụng cho tài khoản, container hoặc dịch vụ bên ngoài.

Đặt ids dễ đọc để báo cáo thể hiện cấu hình nào thất bại. Không đưa secret hoặc dữ liệu nhận dạng nhạy cảm vào ID của test.

## 20. Các nguyên tắc thiết kế fixture dễ bảo trì

Một fixture tốt nên có phạm vi trách nhiệm nhỏ và tên mô tả tài nguyên mà nó cung cấp.

- **Một trách nhiệm rõ:** fixture api_client tạo client; fixture buyer_account cấp tài khoản buyer; fixture temporary_order tạo và xóa đơn.
- **Dependency tường minh:** khai báo fixture phụ thuộc qua tham số, tránh side effect ẩn.
- **Scope có lý do:** chọn scope theo tính mutable, chi phí và khả năng chia sẻ.
- **Setup có kiểm tra:** xác minh endpoint, quyền và trạng thái ban đầu trước khi test.
- **Teardown có thể lặp:** cleanup không gây lỗi nếu tài nguyên đã được xóa hoặc giải phóng.
- **Không chia sẻ trạng thái ngoài ý muốn:** dữ liệu mutable có định danh riêng.
- **Log có thể truy vết:** ghi run ID và resource ID, không ghi credential.
- **Thất bại có ngữ cảnh:** lỗi setup và teardown nêu fixture, bước và tài nguyên liên quan.
- **Tương thích chạy song song:** không giả định session fixture là singleton của toàn pipeline.
- **Có cơ chế phục hồi:** TTL hoặc janitor xử lý tài nguyên còn sót sau sự cố runner.

Tránh fixture quá lớn làm nhiều việc không liên quan, fixture autouse khởi tạo tài nguyên nặng cho mọi test, hoặc fixture session chứa trạng thái người dùng mutable. Khi fixture trở nên khó hiểu, hãy tách nó thành các fixture nhỏ có quan hệ phụ thuộc rõ.

## 21. Những lỗi thường gặp

**Không có teardown:** kết nối, container hoặc bản ghi test còn tồn tại và ảnh hưởng lần chạy sau. Bổ sung cleanup cho mọi tài nguyên fixture tạo ra.

**Teardown chỉ chạy khi test PASS:** test FAIL sẽ để lại dữ liệu hoặc session. Thiết kế teardown để chạy sau cả PASS lẫn FAIL.

**Setup nhiều tài nguyên rồi mới đăng ký cleanup:** setup giữa chừng thất bại có thể làm rò rỉ tài nguyên trước đó. Đăng ký finalizer ngay sau từng lần cấp phát hoặc dùng ExitStack.

**Chọn session scope chỉ vì setup chậm:** trạng thái mutable có thể rò giữa test. Chia sẻ tài nguyên nền và tạo state riêng ở scope function.

**Dùng chung tài khoản ghi giữa worker:** test tranh chấp hồ sơ hoặc phiên. Cấp account theo worker/run hoặc khóa tài nguyên có TTL.

**Phụ thuộc vào thứ tự test:** test sau chỉ chạy đúng nếu test trước đã chuẩn bị dữ liệu. Mỗi test cần tự khai báo fixture và điều kiện đầu vào.

**Autouse làm quá nhiều việc:** mọi test phải chờ khởi tạo dịch vụ không liên quan. Giữ autouse cho setup nhẹ, thực sự áp dụng toàn scope.

**Cleanup nuốt mọi exception:** pipeline báo xanh dù tài nguyên chưa được giải phóng. Ghi nhận lỗi teardown và cung cấp resource ID cho bước phục hồi.

**Giả định teardown luôn chạy khi CI bị kill:** tài nguyên cloud có thể tồn tại lâu dài. Dùng TTL, lease và janitor để xử lý sự cố bất thường.

**Chia sẻ token hoặc browser session giữa test:** trạng thái xác thực có thể bị thay đổi ngoài ý muốn. Tách session theo người dùng hoặc test.

## 22. Checklist vận hành fixture

**Trước khi chạy**

- [ ] Liệt kê tài nguyên mà mỗi test cần.
- [ ] Xác định fixture nào sở hữu việc tạo và cleanup từng tài nguyên.
- [ ] Chọn scope theo chi phí, tính mutable và khả năng chia sẻ.
- [ ] Khai báo dependency tường minh.
- [ ] Xác minh endpoint, account role và dữ liệu ban đầu trong setup.
- [ ] Xác định namespace riêng cho run/worker khi chạy song song.
- [ ] Đăng ký cleanup ngay sau khi cấp phát tài nguyên.
- [ ] Đặt timeout cho thao tác setup và teardown.

**Trong khi chạy**

- [ ] Ghi run ID, test ID và resource ID cần truy vết.
- [ ] Không log password, token, cookie hoặc private key.
- [ ] Giữ trạng thái mutable riêng cho từng test hoặc worker.
- [ ] Báo rõ lỗi fixture/setup thay vì gán nhầm thành assertion failure.
- [ ] Tiếp tục teardown sau khi test phát sinh exception.
- [ ] Theo dõi thời gian setup và cleanup để nhận diện fixture chậm.

**Sau khi chạy**

- [ ] Xác nhận tài nguyên tạm đã được giải phóng.
- [ ] Ghi nhận mọi lỗi teardown và resource ID còn tồn tại.
- [ ] Dọn tài nguyên mồ côi theo TTL hoặc janitor.
- [ ] Kiểm tra không có dữ liệu hoặc session rò sang test run tiếp theo.
- [ ] Đánh giá lại scope nếu test phụ thuộc thứ tự hoặc flaky.
- [ ] Giữ bằng chứng cleanup khi tài nguyên có chi phí hoặc tác động đáng kể.

## 23. Nguyên tắc cần duy trì

Setup, teardown và scope của fixture cần được thiết kế như một hợp đồng vòng đời tài nguyên:

1. **Setup xác lập điều kiện:** test chỉ bắt đầu khi tài nguyên và dữ liệu cần thiết đã sẵn sàng.
2. **Fixture sở hữu vòng đời:** nơi tạo tài nguyên phải xác định được trách nhiệm cleanup.
3. **Teardown luôn được chuẩn bị:** cleanup chạy sau test PASS hoặc FAIL trong các luồng kết thúc mà framework kiểm soát.
4. **Scope phù hợp với trạng thái:** dữ liệu mutable được cô lập; tài nguyên bất biến mới nên chia sẻ rộng.
5. **Dependency có thứ tự:** setup theo quan hệ phụ thuộc và teardown theo thứ tự ngược.
6. **Cleanup an toàn:** thao tác dọn dẹp có thể lặp lại, có timeout và có log truy vết.
7. **Chạy song song có cô lập:** scope session không thay thế cơ chế chia sẻ giữa worker hoặc job.
8. **Có phương án phục hồi:** TTL, lease và janitor xử lý tài nguyên còn sót khi runner dừng bất thường.

Khi fixture quản lý đúng vòng đời và scope, mỗi test nhận được điều kiện đầu vào có thể dự đoán, tài nguyên được sử dụng trong thời gian phù hợp và trạng thái được dọn sau khi hoàn tất. Điều này giúp test suite chạy độc lập, an toàn khi song song, dễ tái lập và ít bị ảnh hưởng bởi dữ liệu còn sót giữa các lần chạy.

