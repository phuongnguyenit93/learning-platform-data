# Loại bỏ fixture, dữ liệu và giả lập đã lỗi thời

Test suite thường tích lũy fixture, bộ dữ liệu, mock, stub và service giả lập qua nhiều năm phát triển. Ban đầu chúng giúp test chạy nhanh và độc lập, nhưng khi sản phẩm thay đổi, các thành phần này có thể không còn phản ánh hợp đồng hiện tại. Fixture cũ có thể tạo trạng thái không còn hợp lệ; dữ liệu test có thể chứa field hoặc quan hệ đã bị loại bỏ; mock có thể mô phỏng API theo phiên bản cũ; stub có thể trả kết quả không còn xảy ra trong thực tế. Nếu tiếp tục sử dụng, chúng làm test mất giá trị, tạo false positive hoặc che giấu regression.

Loại bỏ thành phần lỗi thời là một phần của bảo trì test suite. Công việc này cần xác định chính xác thứ gì không còn được sử dụng hoặc không còn đại diện, kiểm tra các phụ thuộc, chuẩn bị thay thế, cập nhật test và bằng chứng, rồi mới xóa. Xóa quá sớm có thể làm mất coverage hoặc phá vỡ test của nhóm khác; giữ quá lâu lại làm tăng chi phí bảo trì và giảm độ tin cậy của kết quả.

## 1. Phân biệt fixture, test data, mock và stub

Các thành phần này có thể được dùng cùng nhau nhưng giải quyết những nhu cầu khác nhau.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Fixture | Chuẩn bị và dọn trạng thái mà test cần | Tạo user, database transaction hoặc browser session |
| Test data | Dữ liệu đầu vào và trạng thái dùng để xác minh hành vi | Đơn hàng, tài khoản, bản ghi, file mẫu |
| Mock | Đối tượng giả lập có thể xác minh cách hệ thống tương tác | Kiểm tra service gọi payment client với tham số nào |
| Stub | Thành phần trả phản hồi định trước để điều khiển tình huống test | API giả luôn trả HTTP 503 hoặc một payload mẫu |
| Fake | Triển khai đơn giản nhưng có hành vi thực thi được | Repository trong bộ nhớ thay cho database thật |
| Simulator | Mô hình hóa hành vi của một hệ thống hoặc thiết bị phức tạp | Giả lập thiết bị IoT hoặc bộ điều khiển mạng |
| Factory/builder | Tạo dữ liệu test theo cấu trúc và mặc định được kiểm soát | Tạo đơn hàng hợp lệ với các field tùy chỉnh |

Một fixture có thể gọi factory để tạo test data, rồi cấu hình mock cho dependency. Khi đánh giá lỗi thời, hãy xác định thành phần nào thực sự không còn phù hợp. Không nên xóa cả fixture chỉ vì một mock bên trong đã cũ nếu phần chuẩn bị dữ liệu vẫn có ích.

## 2. Vì sao thành phần test trở nên lỗi thời?

Các nguyên nhân thường gặp:

- **Hợp đồng sản phẩm thay đổi:** API thêm trường bắt buộc, đổi trạng thái hoặc thay quy tắc xác thực nhưng fixture vẫn tạo dữ liệu theo schema cũ.
- **Mô hình dữ liệu thay đổi:** quan hệ, constraint, enum, migration hoặc default value không còn giống dữ liệu mẫu.
- **Dependency được thay thế:** service mới, SDK mới hoặc nhà cung cấp mới khiến mock/stub cũ mô phỏng sai giao thức.
- **Hành vi đã bị loại bỏ:** test vẫn chuẩn bị trạng thái cho một feature flag, endpoint hoặc luồng nghiệp vụ không còn tồn tại.
- **Dữ liệu bị sao chép lâu ngày:** file mẫu hoặc snapshot không được cập nhật theo thay đổi schema và nghiệp vụ.
- **Mock quá chi tiết:** test phụ thuộc vào thứ tự gọi nội bộ hoặc cách triển khai thay vì hợp đồng bên ngoài.
- **Fixture dùng chung quá rộng:** fixture session hoặc global state mang dữ liệu cũ sang nhiều test, gây phụ thuộc thứ tự.
- **Test được thay thế nhưng không dọn phần cũ:** test mới tồn tại song song với helper, factory và dataset không còn được gọi.

Một thành phần cũ không tự động là thành phần cần xóa. Bộ dữ liệu lịch sử có thể vẫn cần để kiểm thử tương thích; mock của một lỗi cũ có thể vẫn hữu ích để xác minh cách hệ thống phục hồi. Cần xác định mục đích hiện tại trước khi quyết định.

## 3. Nhận diện ứng viên cần loại bỏ

Không dựa duy nhất vào tên có chữ legacy, old hoặc deprecated. Hãy kết hợp tìm kiếm mã nguồn, dữ liệu sử dụng, lịch sử thay đổi và hành vi thực thi.

Các dấu hiệu ứng viên:

- Không có tham chiếu từ test đang hoạt động hoặc chỉ được gọi bởi helper khác cũng không còn dùng.
- Chỉ được dùng trong test đã bị xóa, skip lâu dài hoặc không còn nằm trong pipeline.
- Dữ liệu có field, enum hoặc trạng thái không còn tồn tại trong schema hiện tại.
- Mock trả response không khớp API contract hoặc version đang triển khai.
- Stub không còn đại diện cho lỗi/phản hồi mà hệ thống thực tế có thể tạo.
- Fixture tạo trạng thái bất khả thi hoặc vi phạm constraint mới.
- Dataset trùng lặp với factory/builder hiện tại nhưng không có khác biệt về mục tiêu kiểm thử.
- Test cần nhiều bước sửa dữ liệu sau khi fixture chạy mới đạt trạng thái hợp lệ.
- Thay đổi gần đây khiến một nhánh setup hoặc teardown không còn được thực thi.

Các công cụ và nguồn bằng chứng hữu ích:

1. Tìm tham chiếu trong repository và các package test.
2. Kiểm tra danh sách test được thu thập trong CI, không chỉ tìm trong một thư mục.
3. Xem coverage hoặc runtime instrumentation để hiểu helper nào được gọi.
4. Kiểm tra lịch sử commit, pull request và ticket liên quan.
5. So sánh fixture với schema, API specification và dữ liệu seed hiện tại.
6. Tìm test bị skip, xfail, quarantine hoặc không còn được trigger.
7. Kiểm tra import động, plugin registration, reflection và cấu hình có thể tham chiếu gián tiếp.

Không có tham chiếu tĩnh chưa đủ để chứng minh một fixture không dùng. Một số test được nạp theo tên, marker, entry point hoặc cấu hình; cần xem cả đường chạy động trước khi xóa.

## 4. Đánh giá mức độ lỗi thời và phạm vi ảnh hưởng

Trước khi thay đổi, lập hồ sơ cho từng ứng viên:

| Câu hỏi | Ý nghĩa |
|---|---|
| Thành phần được dùng ở đâu? | Xác định test, package, workflow và người sở hữu bị ảnh hưởng |
| Có mục tiêu kiểm thử nào chỉ thành phần này bao phủ? | Tránh xóa dữ liệu cho một trường hợp biên vẫn cần thiết |
| Nó có còn khớp schema/hợp đồng hiện tại không? | Phát hiện dữ liệu hoặc mock sai |
| Nó được gọi trực tiếp hay gián tiếp? | Tránh bỏ sót dependency qua factory, plugin hoặc fixture khác |
| Có thể thay bằng thành phần hiện tại không? | Chọn chiến lược chuyển đổi |
| Xóa nó có thay đổi kết quả test hoặc coverage không? | Đánh giá tác động |
| Ai sở hữu thành phần và test liên quan? | Xác định người review và xác minh |

Phân loại ứng viên thành các nhóm:

- **Unused:** không còn đường sử dụng đã xác minh; có thể loại bỏ sau khi kiểm tra tham chiếu gián tiếp.
- **Outdated but needed:** vẫn cần mục tiêu kiểm thử nhưng nội dung phải cập nhật.
- **Duplicated:** trùng chức năng với fixture/factory/dataset khác; cần hợp nhất có kiểm soát.
- **Misleading:** mô phỏng hành vi không còn đúng; cần thay thế trước khi tiếp tục dùng.
- **Historical/compatibility:** cố ý giữ để kiểm tra nâng cấp hoặc tương thích; cần ghi rõ phạm vi.

## 5. Kiểm tra fixture với schema và vòng đời dữ liệu

Fixture cần tạo trạng thái hợp lệ theo mô hình dữ liệu hiện tại và dọn dẹp an toàn sau test. Khi schema thay đổi, rà soát:

- Field bắt buộc, kiểu dữ liệu, enum và default value.
- Quan hệ khóa ngoại, unique constraint và cascade behavior.
- Quy tắc trạng thái nghiệp vụ và chuyển trạng thái hợp lệ.
- Thời gian, timezone, locale và giá trị mặc định.
- Quyền, tenant, ownership và dữ liệu phân tách theo người dùng.
- Transaction, rollback và cleanup khi test lỗi hoặc bị hủy.
- Các migration và version dữ liệu cần hỗ trợ.

Không sửa fixture bằng cách thêm các giá trị tùy tiện chỉ để test qua. Dữ liệu cần thể hiện một trạng thái nghiệp vụ hợp lệ. Nếu test cần một trạng thái bất thường, hãy ghi rõ vì sao trạng thái đó có thể xuất hiện và cách tạo nó một cách có chủ đích.

Ví dụ fixture pytest cũ tạo một đơn hàng mà không thiết lập currency:

~~~python
import pytest

@pytest.fixture
def legacy_order(db):
    order = Order(status="confirmed", total=1200)
    db.add(order)
    db.commit()
    return order
~~~

Nếu schema mới yêu cầu currency và tenant, hãy cập nhật fixture theo mô hình hiện tại và bảo đảm dữ liệu được cô lập:

~~~python
import pytest

@pytest.fixture
def order_factory(db):
    created_ids = []

    def create_order(**overrides):
        values = {
            "status": "confirmed",
            "currency": "VND",
            "tenant_id": "test-tenant",
            "total": 1200,
        }
        values.update(overrides)
        order = Order(**values)
        db.add(order)
        db.flush()
        created_ids.append(order.id)
        return order

    yield create_order

    if created_ids:
        db.query(Order).filter(Order.id.in_(created_ids)).delete(
            synchronize_session=False
        )
        db.commit()
~~~

Đây là ví dụ khái niệm; cách cleanup cần phù hợp với transaction fixture và ORM của dự án. Nếu test dùng transaction rollback, không nên xóa thủ công cùng dữ liệu đã được rollback. Tránh cleanup xóa bản ghi của test khác hoặc dữ liệu dùng chung.

## 6. Chuẩn hóa test data bằng factory và builder

Factory hoặc builder giúp tạo dữ liệu hợp lệ với mặc định tập trung. Khi schema thay đổi, nhóm có thể cập nhật một nơi thay vì sửa hàng chục file fixture rời rạc.

Một factory tốt cần:

- Tạo trạng thái hợp lệ theo schema và quy tắc nghiệp vụ hiện tại.
- Cho phép override rõ ràng cho trường hợp biên.
- Tạo định danh riêng để test song song không ghi đè nhau.
- Không tự gọi service ngoài hoặc tạo side effect không mong muốn.
- Có cleanup hoặc tích hợp với transaction/fixture quản lý vòng đời.
- Cho biết dữ liệu được tạo từ phiên bản schema hoặc factory nào khi cần tái lập.

Không biến factory thành một lớp trừu tượng quá phức tạp. Nếu một test cần hiểu nhiều cờ ẩn hoặc phải ghi đè hầu hết giá trị mặc định, factory có thể không còn phù hợp. Khi đó nên có builder theo ngữ cảnh nghiệp vụ hoặc fixture chuyên biệt.

Ví dụ builder đơn giản:

~~~python
def an_order(**overrides):
    data = {
        "status": "draft",
        "currency": "VND",
        "items": [{"sku": "SKU-TEST", "quantity": 1, "price": 1000}],
    }
    data.update(overrides)
    return data

def test_confirmed_order_cannot_be_confirmed_again(api_client):
    order = an_order(status="confirmed")
    response = api_client.post("/orders/confirm", json=order)
    assert response.status_code == 409
~~~

Builder chỉ tạo dữ liệu đầu vào; nó không nhất thiết phải lưu database. Giữ ranh giới rõ giữa dữ liệu thuần, fixture khởi tạo hạ tầng và thao tác qua API giúp test dễ đọc, ít phụ thuộc.

## 7. Rà soát và thay thế mock, stub, fake

Mock/stub lỗi thời thường xuất hiện khi API hoặc dependency thay đổi nhưng test vẫn dùng response cũ. Rà soát:

- Method, endpoint, HTTP status và header có khớp hợp đồng hiện tại không?
- Payload có field bắt buộc, kiểu dữ liệu và error schema đúng không?
- Timeout, retry, pagination và authentication có mô phỏng đúng không?
- Mock có trả phản hồi không thể xảy ra trong thực tế không?
- Test có xác minh chi tiết triển khai nội bộ thay vì hành vi quan sát được không?
- Có contract test hoặc integration test xác nhận mock còn khớp service thật không?

Ưu tiên mock ở ranh giới hệ thống ngoài hoặc dependency khó kiểm soát. Tránh mock quá sâu các lớp nội bộ trong cùng module; nếu implementation thay đổi mà behavior vẫn đúng, test không nên thất bại chỉ vì thứ tự gọi private method thay đổi.

Ví dụ stub API cũ:

~~~python
def fake_payment_response():
    return {
        "approved": True,
        "transaction": "T-123",
    }
~~~

Nếu API mới trả cấu trúc versioned với status và transaction ID, stub cần phản ánh contract mới:

~~~python
def fake_payment_response(status="approved"):
    return {
        "status": status,
        "transaction_id": "test-txn-123",
        "currency": "VND",
    }
~~~

Không chỉ đổi payload để test đạt. Hãy kiểm tra API specification hoặc contract test, sau đó cập nhật assertion theo ý nghĩa nghiệp vụ. Nếu service thật có thể trả nhiều trạng thái, tạo các stub riêng cho approved, declined, timeout và malformed response.

## 8. Khi nào nên dùng mock, fake hay dependency thật?

Chọn mức giả lập dựa trên mục tiêu kiểm thử:

| Mục tiêu | Lựa chọn thường phù hợp | Lưu ý |
|---|---|---|
| Kiểm tra logic thuần | Không cần mock hoặc chỉ mock ranh giới ngoài | Giữ test đơn giản và nhanh |
| Kiểm tra cách gọi dependency | Mock có assertion tương tác | Chỉ xác minh tương tác có ý nghĩa với hợp đồng |
| Kiểm tra phản hồi từ API ngoài | Stub response có cấu trúc và case rõ | Cập nhật theo contract/version |
| Kiểm tra logic lưu trữ | Fake repository hoặc database test thật | Fake cần mô phỏng đúng semantics quan trọng |
| Kiểm tra migration/query/transaction | Database thật trong môi trường cô lập | Mock database không chứng minh SQL hoặc constraint hoạt động |
| Kiểm tra tích hợp service | Service thật hoặc contract test | Cân nhắc chi phí, độ ổn định và quyền truy cập |

Fake có thể hữu ích nhưng dễ trở thành một implementation thứ hai cần bảo trì. Nếu fake tự mô phỏng transaction, isolation hoặc query semantics quá đơn giản, test có thể đạt trong khi production thất bại. Giữ fake nhỏ và xác minh contract với dependency thật ở một tầng test phù hợp.

## 9. Phát hiện dữ liệu mẫu trùng lặp và dữ liệu không còn dùng

Dataset có thể tồn tại dưới dạng JSON, YAML, CSV, SQL seed, file ảnh, snapshot hoặc fixture code. Rà soát theo:

- Tên, checksum và nội dung tương tự để tìm file trùng.
- Test nào đọc từng dataset và trong workflow nào.
- Ngày cập nhật, nguồn tạo và phiên bản schema.
- Field hoặc giá trị không còn hợp lệ.
- Dữ liệu chứa thông tin thật, secret hoặc dữ liệu cá nhân.
- Dataset có thể được sinh từ factory thay vì lưu bản sao tĩnh không.

Không xóa dataset chỉ vì không tìm thấy tham chiếu bằng tìm kiếm văn bản. Đường dẫn có thể được tạo động, đọc từ biến môi trường hoặc được nạp bởi plugin. Hãy kiểm tra cách test runner thu thập test và các file được đóng gói trong CI.

Với dataset lớn, có thể thay bản sao lặp lại bằng một nguồn seed có version và factory tạo biến thể. Tuy nhiên, snapshot lớn vẫn có giá trị nếu mục tiêu là kiểm tra migration, tương thích hoặc hiệu năng với phân bố dữ liệu thực tế. Quyết định giữ hay sinh mới phải dựa trên mục đích kiểm thử và khả năng tái lập.

## 10. Bảo vệ dữ liệu và quản lý vòng đời

Test data không nên trở thành bản sao không kiểm soát của dữ liệu production. Khi làm mới hoặc loại bỏ dữ liệu, cần:

- Ưu tiên dữ liệu tổng hợp hoặc đã khử nhận dạng.
- Loại bỏ token, mật khẩu, cookie, khóa API và thông tin xác thực.
- Kiểm tra dữ liệu tự do trong log, file đính kèm và snapshot.
- Giới hạn quyền truy cập kho dữ liệu test.
- Ghi nguồn, ngày tạo, schema version và thời hạn lưu.
- Có quy trình xóa dữ liệu hết hạn hoặc không còn mục đích.
- Giữ seed và cách sinh dữ liệu để có thể tái tạo bộ test.

Nếu cần dữ liệu production-like, hãy tạo dữ liệu tổng hợp có phân bố và quan hệ tương đương, đồng thời đánh giá nguy cơ tái nhận dạng. Không đưa dữ liệu thật vào repository chỉ để fixture dễ sử dụng.

## 11. Kế hoạch loại bỏ theo từng giai đoạn

Không nên xóa hàng loạt fixture và mock trong một thay đổi lớn nếu chưa biết phạm vi ảnh hưởng. Quy trình theo giai đoạn giúp dễ phát hiện nguyên nhân khi test bị hỏng.

1. **Inventory:** lập danh sách fixture, dataset, mock/stub và các test sử dụng.
2. **Classify:** đánh dấu unused, outdated, duplicated, misleading hoặc historical.
3. **Confirm ownership:** xác định owner của test, component và dữ liệu.
4. **Define replacement:** chọn factory, dataset mới, contract stub hoặc dependency thật.
5. **Migrate consumers:** cập nhật một nhóm test nhỏ và chạy kiểm tra liên quan.
6. **Compare behavior:** xác nhận expected result, coverage và side effect không đổi ngoài chủ đích.
7. **Remove obsolete assets:** xóa thành phần cũ sau khi không còn consumer.
8. **Verify CI:** chạy suite liên quan, suite đầy đủ và các workflow đóng gói dữ liệu.
9. **Document:** cập nhật hướng dẫn tạo fixture/dataset và ghi nhận thay đổi có ảnh hưởng.

Nếu có nhiều package dùng chung fixture, có thể đánh dấu deprecated trước, thông báo thời hạn chuyển đổi và theo dõi consumer còn lại. Chỉ xóa sau khi đã xác minh các nhóm phụ thuộc chuyển sang cách mới.

## 12. Thay đổi fixture mà không làm mất tính độc lập của test

Fixture dùng chung có thể làm test phụ thuộc lẫn nhau nếu giữ state quá lâu. Khi thay thế, xem xét scope phù hợp:

- Function scope cho dữ liệu cần riêng từng test.
- Class/module scope khi các test thật sự chia sẻ tài nguyên chỉ đọc và có cleanup rõ.
- Session scope cho dependency tốn thời gian khởi động nhưng không mang trạng thái mutable giữa test.
- Transaction hoặc database schema riêng khi test ghi dữ liệu.

Không tăng scope chỉ để test chạy nhanh nếu điều đó tạo state leakage. Với test song song, tên resource, schema, tenant, file và queue cần có namespace riêng theo run/worker/test.

Ví dụ fixture cung cấp client dùng chung nhưng không chia sẻ dữ liệu mutable:

~~~python
import pytest

@pytest.fixture(scope="session")
def api_client_factory():
    def create_client(base_url):
        return ApiClient(base_url=base_url)
    return create_client

@pytest.fixture
def isolated_order(api_client_factory, test_base_url):
    client = api_client_factory(test_base_url)
    order_id = client.create_order(test_data=an_order())
    yield client, order_id
    client.delete_order(order_id)
~~~

Đây là minh họa; nếu cleanup thất bại, cần ghi log và cơ chế thu hồi dữ liệu còn sót. Nếu API không hỗ trợ xóa, có thể dùng tenant/schema riêng hoặc reset snapshot theo chiến lược của dự án.

## 13. Kiểm tra tác động sau khi thay thế

Sau mỗi nhóm thay đổi, chạy các kiểm tra có liên quan:

- Test trực tiếp dùng fixture hoặc dataset đã thay.
- Test ở cùng module và test có dependency gián tiếp.
- Test chạy tuần tự và song song.
- Contract test cho API/service được mock.
- Integration test xác minh database, transaction và constraint thật.
- Test migration hoặc tương thích nếu dữ liệu/schema thay đổi.
- CI workflow xác minh file data được đóng gói và đường dẫn đúng.
- Kiểm tra coverage và test discovery để phát hiện test vô tình biến mất.

So sánh trước/sau về số test được thu thập, pass/fail/skip, thời gian, retry, coverage và các assertion quan trọng. Nếu số test giảm, phải biết test nào bị loại và lý do. Không coi suite xanh là đủ nếu một nhóm test không còn được thu thập.

## 14. Ví dụ chuyển từ mock cũ sang contract test

Giả sử test gọi PaymentClient đang dùng mock tự viết. Mock luôn trả approved nhưng API thật đã bổ sung trạng thái declined và yêu cầu currency. Test cũ có thể tiếp tục đạt dù code không gửi currency hoặc xử lý sai decline.

Kế hoạch chuyển đổi:

1. Kiểm tra API contract hiện tại và xác định request/response bắt buộc.
2. Cập nhật mock theo contract, tạo case approved, declined và timeout.
3. Bổ sung contract test xác minh adapter gửi đúng field và đọc đúng response.
4. Thêm một integration test có giới hạn với sandbox hoặc service test thật.
5. Chạy test suite và so sánh các nhánh behavior trước/sau.
6. Xóa mock cũ sau khi không còn consumer và ghi nhận thay đổi.

Ví dụ kiểm tra contract ở mức adapter:

~~~python
def test_payment_client_sends_currency(http_mock):
    http_mock.expect(
        method="POST",
        path="/payments",
        json={"amount": 1200, "currency": "VND"},
    ).respond(
        status=201,
        json={"status": "approved", "transaction_id": "txn-test-1"},
    )

    result = payment_client.create_payment(
        amount=1200,
        currency="VND",
    )

    assert result.status == "approved"
    assert result.transaction_id == "txn-test-1"
    http_mock.assert_all_called()
~~~

API của thư viện mock trong ví dụ chỉ mang tính minh họa. Trong repository thực, dùng thư viện hiện có và kiểm tra rằng assertion xác minh contract có ý nghĩa, không gắn chặt vào chi tiết nội bộ không cần thiết.

## 15. Ghi nhận thay đổi và trách nhiệm bảo trì

Một thay đổi loại bỏ test asset nên ghi:

- Thành phần đã xóa hoặc thay thế và lý do.
- Test/module/workflow bị ảnh hưởng.
- Nguồn thay thế và contract/schema version.
- Thay đổi về coverage hoặc phạm vi test.
- Kết quả xác minh tuần tự, song song và CI.
- Các dữ liệu được xóa, di chuyển hoặc giữ lại có chủ đích.
- Owner của factory, dataset hoặc mock mới.

Nên chỉ định owner cho các fixture và dataset dùng chung. Owner chịu trách nhiệm cập nhật khi schema/API thay đổi, xem xét pull request tác động và xử lý dữ liệu lỗi thời. Với tài sản dùng chung rộng, có thể yêu cầu reviewer từ nhóm sở hữu test infrastructure.

## 16. Checklist loại bỏ fixture, dữ liệu và giả lập lỗi thời

- [ ] Đã lập danh sách ứng viên và xác định consumer trực tiếp/gián tiếp.
- [ ] Đã phân loại unused, outdated, duplicated, misleading hoặc historical.
- [ ] Đã kiểm tra schema, API contract và quy tắc nghiệp vụ hiện tại.
- [ ] Đã xác định owner và phạm vi test bị ảnh hưởng.
- [ ] Có phương án thay thế bằng fixture, factory, dataset, mock hoặc dependency phù hợp.
- [ ] Test data có tính hợp lệ, cô lập và có thể tái tạo.
- [ ] Mock/stub phản ánh đúng contract và các trạng thái quan trọng.
- [ ] Không làm mất coverage hoặc bỏ qua test discovery ngoài chủ đích.
- [ ] Cleanup an toàn khi test pass, fail, timeout hoặc bị hủy.
- [ ] Dữ liệu nhạy cảm đã được loại bỏ hoặc bảo vệ.
- [ ] Đã chạy test liên quan, suite tuần tự/song song và CI phù hợp.
- [ ] Đã xác nhận không còn consumer trước khi xóa thành phần cũ.
- [ ] Owner và tài liệu của thành phần thay thế đã được cập nhật.

## Kết luận

Loại bỏ fixture, dữ liệu và giả lập lỗi thời giúp test suite tiếp tục phản ánh schema, hợp đồng và hành vi hiện tại của sản phẩm. Cần tìm consumer trực tiếp lẫn gián tiếp, phân biệt thành phần không dùng với dữ liệu lịch sử còn có mục đích, chọn thay thế phù hợp và chuyển đổi theo từng bước. Sau khi xóa, phải xác minh test discovery, coverage, tính độc lập, cleanup và kết quả CI. Khi các fixture, dataset và mock dùng chung có owner rõ ràng cùng quy trình cập nhật, test suite sẽ ít phụ thuộc giả tạo, dễ bảo trì và đáng tin cậy hơn.
