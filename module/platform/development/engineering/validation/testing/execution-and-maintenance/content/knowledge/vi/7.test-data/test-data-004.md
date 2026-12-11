# Dữ liệu theo test, theo lớp và dùng chung cho cả suite

Dữ liệu kiểm thử ảnh hưởng trực tiếp tới tính độc lập, độ ổn định và khả năng tái lập của test. Một test có thể tạo dữ liệu riêng rồi xóa sau khi chạy; một nhóm test trong cùng lớp có thể dùng chung dữ liệu nền đã chuẩn bị; cả suite cũng có thể đọc một bộ dữ liệu tham chiếu ít thay đổi. Chọn phạm vi dữ liệu không phù hợp dễ gây lỗi phụ thuộc thứ tự, xung đột khi chạy song song hoặc làm test chậm vì tạo lại những tài nguyên đắt đỏ.

**Dữ liệu theo test (per-test), theo lớp (per-class) và dùng chung cho suite (suite-wide)** mô tả phạm vi sở hữu và vòng đời của dữ liệu trong quá trình thực thi. Quyết định quan trọng không chỉ là dữ liệu được tạo lúc nào, mà còn là ai được phép thay đổi nó, trạng thái được khôi phục ra sao và test khác có thể quan sát thay đổi đó hay không.

## 1. Ba phạm vi dữ liệu thường dùng

### Dữ liệu theo từng test

**Per-test data** được tạo mới hoặc khôi phục về trạng thái ban đầu cho mỗi test case. Test sở hữu dữ liệu đó trong suốt lần thực thi và phải dọn dẹp hoặc rollback sau khi kết thúc.

Ví dụ: test kiểm tra tạo đơn hàng tạo một khách hàng, giỏ hàng và đơn hàng riêng; sau assertion, fixture xóa dữ liệu hoặc rollback transaction. Test kế tiếp tạo bộ dữ liệu mới nên không phụ thuộc kết quả của test trước.

Phạm vi này phù hợp với dữ liệu có thể bị thay đổi trong test, các scenario ghi/xóa, kiểm tra trạng thái và những test cần chạy độc lập. Đổi lại, việc tạo dữ liệu mới có thể tốn thời gian hoặc làm tăng số lượng bản ghi nếu cleanup không hiệu quả.

### Dữ liệu dùng chung trong một lớp test

**Per-class data** được chuẩn bị một lần cho một lớp test và được các test method trong lớp cùng sử dụng. Dữ liệu này thường là trạng thái nền tương đối tốn công khởi tạo, chẳng hạn tenant thử nghiệm, tài khoản có vai trò cố định hoặc một tập bản ghi tham chiếu.

Ví dụ: lớp `OrderPermissionTests` dùng chung một tenant và một tài khoản chỉ đọc. Mỗi test kiểm tra một hành động khác nhau trên cùng danh tính. Nếu các test chỉ đọc hoặc mỗi test tạo tài nguyên con riêng, việc chia sẻ có thể an toàn. Nếu một test thay đổi quyền, xóa tenant hoặc cập nhật cùng bản ghi, các test còn lại có thể bị ảnh hưởng.

Per-class data giảm chi phí setup khi nhiều test trong cùng lớp cần cùng một trạng thái nền. Tuy nhiên, cần quy định rõ phần dữ liệu nào bất biến, phần nào được phép thay đổi và cách khôi phục sau từng test.

### Dữ liệu dùng chung cho toàn bộ suite

**Suite-wide data** được chuẩn bị ở phạm vi rộng hơn một lớp test, thường là một module, package hoặc một lần chạy test suite. Dữ liệu thường dùng để tham chiếu hoặc phục vụ nhiều nhóm test: danh mục sản phẩm chuẩn, mã quốc gia, cấu hình thuế giả lập, schema đã migrate hoặc tài khoản chỉ đọc.

Ví dụ: nhiều lớp test cùng đọc danh mục tiền tệ và danh sách loại sản phẩm đã seed. Bộ dữ liệu này được nạp một lần khi bắt đầu suite và không bị test thay đổi. Mỗi test tạo bản ghi nghiệp vụ riêng dựa trên các mã tham chiếu đó.

Suite-wide data có thể giảm thời gian khởi tạo, nhưng phạm vi ảnh hưởng khi dữ liệu bị thay đổi cũng lớn hơn. Nếu một test cập nhật bản ghi dùng chung, kết quả của nhiều lớp có thể thay đổi theo thứ tự chạy. Vì vậy, dữ liệu dùng chung nên ưu tiên bất biến hoặc chỉ đọc; dữ liệu có trạng thái thay đổi cần được phân vùng hoặc sao chép cho từng test.

## 2. So sánh vòng đời và mức cô lập

| Tiêu chí | Theo test | Theo lớp | Dùng chung cho suite |
|---|---|---|---|
| Thời điểm tạo | Trước mỗi test case | Trước test đầu tiên của lớp | Trước phạm vi suite/module/session |
| Thời điểm dọn | Sau từng test | Sau khi lớp hoàn tất; có thể reset giữa các method | Sau khi suite hoặc session kết thúc |
| Mức cô lập | Cao | Trung bình; phụ thuộc cách chia sẻ và reset | Thấp hơn nếu dữ liệu có thể thay đổi |
| Chi phí setup | Có thể cao do tạo lặp lại | Được chia sẻ trong lớp | Thấp trên mỗi test nếu dữ liệu dùng lại được |
| Rủi ro chính | Setup/cleanup chậm hoặc thất bại | Rò rỉ trạng thái giữa các method | Phụ thuộc thứ tự, tranh chấp và ảnh hưởng lan rộng |
| Phù hợp với | Dữ liệu ghi/xóa, scenario độc lập | Trạng thái nền của một nhóm test liên quan | Dữ liệu tham chiếu bất biến, seed dùng chung |

Không có phạm vi nào luôn tốt nhất. Hãy chọn theo khả năng thay đổi dữ liệu, chi phí tạo mới, yêu cầu độc lập, cách chạy song song và khả năng khôi phục. Nếu chưa chắc dữ liệu có bị thay đổi hay không, bắt đầu với phạm vi nhỏ hơn; chỉ mở rộng chia sẻ khi có bằng chứng rằng trạng thái được kiểm soát.

## 3. Nguyên tắc chọn phạm vi dữ liệu

Trước khi tạo fixture hoặc seed, trả lời các câu hỏi sau:

1. **Test có thay đổi dữ liệu không?** Nếu có, dữ liệu nên thuộc riêng test hoặc có cơ chế rollback/reset rõ ràng.
2. **Nhiều test có cần đúng cùng một trạng thái nền không?** Nếu có, có thể chia sẻ dữ liệu bất biến hoặc chỉ đọc.
3. **Chi phí tạo dữ liệu là bao nhiêu?** Nếu khởi tạo đắt đỏ, cân nhắc chia sẻ phần nền và tạo phần biến đổi theo test.
4. **Test có chạy song song không?** Nếu có, phải cô lập namespace, tenant, schema hoặc tài nguyên ghi.
5. **Có thể khôi phục trạng thái không?** Cần biết cách xóa, rollback, reset hoặc tạo lại dữ liệu khi test fail.
6. **Dữ liệu có phụ thuộc thời gian hoặc thứ tự không?** Nếu có, cố định clock, seed random và trạng thái ban đầu để tránh kết quả thay đổi ngoài ý muốn.
7. **Ai sở hữu dữ liệu?** Phải xác định rõ fixture nào tạo, test nào được sửa và thành phần nào chịu trách nhiệm cleanup.

Một cách tổ chức hiệu quả là chia dữ liệu thành hai lớp: **nền dùng chung, chỉ đọc** và **dữ liệu scenario thuộc từng test**. Ví dụ, cả suite có thể dùng chung danh mục sản phẩm chuẩn; mỗi test tạo giỏ hàng và đơn hàng riêng từ các sản phẩm đó. Cách này tận dụng chi phí seed một lần mà vẫn giữ trạng thái nghiệp vụ độc lập.

## 4. Tách dữ liệu tham chiếu khỏi dữ liệu có trạng thái

Không nên coi mọi dữ liệu đều có cùng yêu cầu vòng đời. Phân loại theo khả năng thay đổi giúp chọn phạm vi phù hợp.

| Loại dữ liệu | Ví dụ | Phạm vi thường phù hợp |
|---|---|---|
| Dữ liệu tham chiếu ổn định | Mã tiền tệ, loại sản phẩm, danh mục quốc gia giả lập | Suite-wide, chỉ đọc |
| Danh tính và quyền nền | Tài khoản reader, tenant quản trị thử nghiệm | Per-class hoặc suite-wide nếu không bị thay đổi; tách account khi chạy song song |
| Dữ liệu scenario | Đơn hàng, giỏ hàng, hóa đơn, hồ sơ người dùng | Per-test |
| Dữ liệu trạng thái chuyển tiếp | Tài khoản bị khóa, phiên hết hạn, job đang chờ | Per-test hoặc per-class có reset rõ ràng |
| Dữ liệu lớn, tốn chi phí tạo | Tập file mẫu, catalog lớn, snapshot database | Có thể dùng chung dạng bất biến; tạo namespace/copy-on-write cho phần test thay đổi |
| Dữ liệu từ dịch vụ ngoài | Webhook, sandbox payment, queue/topic | Tách theo run/test bằng correlation ID hoặc namespace |

Dữ liệu tham chiếu dùng chung vẫn cần phiên bản. Nếu quy tắc giá hoặc danh mục thay đổi, test phải biết đang đọc phiên bản seed nào. Không cập nhật ngầm bộ dữ liệu dùng chung giữa một run vì các test trong cùng suite có thể quan sát các trạng thái khác nhau.

## 5. Dùng fixture để quản lý vòng đời dữ liệu

Fixture là cơ chế chuẩn bị và cung cấp tài nguyên cho test, đồng thời thực hiện cleanup khi test kết thúc. Một fixture tốt nên có trách nhiệm rõ ràng, tạo dữ liệu tối thiểu cần thiết và dọn đúng phần dữ liệu mà nó sở hữu.

Với pytest, fixture có các scope thường gặp:

| Pytest scope | Vòng đời điển hình | Cách dùng thường gặp |
|---|---|---|
| `function` | Mỗi test function | Dữ liệu scenario mới cho từng test. |
| `class` | Một lớp test | Trạng thái nền dùng trong các method của lớp. |
| `module` | Một file test module | Dữ liệu tham chiếu chỉ đọc cho các test trong file. |
| `package` | Một package test | Tài nguyên nền dùng chung trong package. |
| `session` | Một lần chạy pytest process | Seed hoặc dependency tốn chi phí, chỉ dùng khi được cô lập và bất biến. |

Scope là vòng đời của fixture trong framework, không tự bảo đảm dữ liệu an toàn. Một fixture `session` tạo bản ghi có thể sửa vẫn có nguy cơ làm test phụ thuộc thứ tự. Ngược lại, một fixture `function` có thể trả về dữ liệu tham chiếu bất biến đã nạp từ file mà không cần tạo lại trong database.

### Fixture theo test

Ví dụ pytest tạo một đơn hàng riêng và xóa sau test:

```python
import pytest


@pytest.fixture
def order(api_client, test_namespace):
    created = api_client.create_order(
        namespace=test_namespace,
        customer_ref="customer-test",
        items=[{"sku": "SKU-BOOK-01", "quantity": 1}],
    )
    yield created
    api_client.delete_order(created["id"])


def test_new_order_starts_as_pending(order):
    assert order["status"] == "pending"
```

Fixture mặc định có scope `function`, vì vậy mỗi test nhận một đơn hàng riêng. Trong mã thực tế, cleanup nên chạy trong `finally` hoặc phần teardown của fixture và xử lý trường hợp tạo dữ liệu thất bại giữa chừng. Nếu API delete có thể thất bại, cần ghi lại lỗi cleanup mà không làm mất exception gốc của test.

### Fixture theo lớp

Ví dụ tạo một tenant và account nền cho một lớp:

Giả định `api_client` là fixture có scope `class` hoặc rộng hơn. Pytest không cho fixture scope `class` phụ thuộc vào fixture scope `function`; nếu client hiện tại có scope hẹp hơn, hãy tạo client phù hợp cho lớp hoặc điều chỉnh cách cấp phát tài nguyên.

```python
import pytest


@pytest.fixture(scope="class")
def readonly_workspace(api_client):
    workspace = api_client.create_workspace(name="readonly-test-workspace")
    reader = api_client.create_user(
        workspace_id=workspace["id"],
        role="reader",
    )
    yield {"workspace": workspace, "reader": reader}
    api_client.delete_workspace(workspace["id"])


class TestReadonlyPermissions:
    def test_reader_can_list_documents(self, readonly_workspace, api_client):
        reader = readonly_workspace["reader"]
        assert api_client.list_documents(as_user=reader)["status"] == 200

    def test_reader_cannot_delete_document(self, readonly_workspace, api_client):
        reader = readonly_workspace["reader"]
        result = api_client.delete_document("doc-seed-01", as_user=reader)
        assert result["status"] == 403
```

Ví dụ giả định các test không sửa workspace và tài liệu seed. Nếu test cần tạo hoặc xóa tài liệu, hãy tạo tài liệu riêng theo test và cleanup sau từng method. Fixture class nên dọn cả user lẫn workspace; xóa workspace chỉ đủ nếu API bảo đảm cascade delete và điều đó được kiểm chứng.

### Fixture dùng chung cho suite

Ví dụ nạp bộ dữ liệu tham chiếu từ file một lần trong session:

```python
import json
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def product_catalog():
    path = Path("tests/fixtures/product-catalog.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_catalog_contains_supported_currency(product_catalog):
    currencies = {item["currency"] for item in product_catalog}
    assert "VND" in currencies
```

Fixture này trả về dữ liệu trong bộ nhớ và các test chỉ đọc. Nếu test sửa object Python được chia sẻ, test sau có thể thấy thay đổi. Hãy dùng cấu trúc bất biến, copy dữ liệu cho test cần sửa hoặc không cung cấp quyền ghi đối với fixture dùng chung.

## 6. Chia sẻ phần nền, tạo phần thay đổi theo test

Một mô hình hữu ích là kết hợp nhiều scope thay vì chọn duy nhất một loại cho mọi dữ liệu:

```text
Suite/session:
  - image hoặc dependency đã khởi chạy
  - danh mục tham chiếu bất biến
  - schema đã migrate

Class:
  - tenant hoặc account role dùng chung trong lớp
  - cấu hình nền không bị test thay đổi

Per-test:
  - customer/cart/order/document riêng
  - dữ liệu biên hoặc dữ liệu lỗi
  - token/phiên có thời hạn
  - tài nguyên cần cleanup sau assertion
```

Ví dụ các test thanh toán cùng dùng chung danh mục tiền tệ và một payment sandbox đã khởi động. Mỗi test tạo một payment intent riêng với idempotency key riêng, kiểm tra kết quả và thu hồi fixture của chính nó. Không dùng chung một payment intent rồi để test này capture, test khác cancel; kết quả sẽ phụ thuộc thứ tự thực thi.

## 7. Dữ liệu dùng chung phải bất biến hoặc được kiểm soát

Chia sẻ dữ liệu giúp giảm setup nhưng tạo ra một điểm ảnh hưởng chung. Có ba cách quản lý an toàn thường dùng:

1. **Chỉ đọc:** các test có quyền đọc nhưng không được cập nhật/xóa dữ liệu. Phù hợp với danh mục, cấu hình và snapshot tham chiếu.
2. **Bản sao riêng:** tạo bản copy hoặc namespace riêng cho test trước khi thay đổi. Phù hợp với dữ liệu lớn có thể clone nhanh hoặc copy-on-write.
3. **Reset có kiểm soát:** cho phép test thay đổi một trạng thái nền, nhưng reset về baseline trước khi test tiếp theo chạy. Cần bảo đảm reset hoàn tất và có thể xác minh.

Không nên dựa vào giả định “test hiện tại không sửa dữ liệu” nếu API client hoặc helper có thể thực hiện side effect. Xác định rõ quyền của account, thao tác được phép và dữ liệu thuộc sở hữu của fixture. Với dữ liệu trong bộ nhớ, cân nhắc dùng tuple, frozen dataclass hoặc deep copy nếu test có thể sửa object lồng nhau.

## 8. Giao dịch database và chiến lược khôi phục

Với test truy cập database, transaction rollback có thể là cách nhanh để cô lập dữ liệu theo test. Test bắt đầu trong transaction, thực hiện insert/update/delete và rollback khi kết thúc. Cách này hiệu quả khi toàn bộ thao tác diễn ra trong cùng transaction và không có thành phần khác cần nhìn thấy dữ liệu đã commit.

Transaction rollback không giải quyết mọi trường hợp:

- Ứng dụng dùng connection khác với connection của test; transaction của test không bao quanh thao tác ứng dụng.
- Job bất đồng bộ hoặc worker đọc dữ liệu sau khi transaction của test chưa commit.
- Test cần xác minh hành vi commit, isolation level hoặc xử lý transaction thực tế.
- Dữ liệu nằm ngoài database như object storage, broker, email sink hoặc cache.
- Sequence, external side effect hoặc hệ thống không hỗ trợ rollback có thể vẫn để lại trạng thái.

Trong các trường hợp đó, dùng database/schema riêng cho run, transaction do ứng dụng quản lý, cleanup theo namespace hoặc khôi phục snapshot phù hợp. Với test migration, cần giữ được dữ liệu trước migration để xác minh quá trình nâng cấp; rollback transaction đơn giản có thể không mô phỏng đúng vòng đời phát hành.

Ví dụ khái niệm với pytest và SQLAlchemy:

```python
import pytest


@pytest.fixture
def db_session(session_factory):
    connection = session_factory.engine.connect()
    transaction = connection.begin()
    session = session_factory(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
```

Ví dụ này chỉ phù hợp khi code được test dùng cùng connection/transaction được truyền vào session. Nếu service tự mở connection hoặc commit độc lập, fixture trên không tự rollback được những thay đổi đó. Hãy xác minh cách ứng dụng quản lý transaction trước khi áp dụng.

## 9. Tạo dữ liệu bằng factory và builder

Factory hoặc builder giúp tạo dữ liệu hợp lệ với giá trị mặc định rõ ràng, đồng thời cho phép test chỉ thay đổi những thuộc tính liên quan tới scenario. Cách này tránh lặp lại payload dài và giảm lỗi do thiếu trường bắt buộc.

Ví dụ:

```python
from uuid import uuid4


def build_customer(**overrides):
    customer = {
        "external_ref": f"customer-{uuid4().hex[:10]}",
        "email": f"qa-{uuid4().hex[:10]}@example.test",
        "status": "active",
        "country": "VN",
    }
    customer.update(overrides)
    return customer


def test_disabled_customer_cannot_create_order(api_client):
    customer = api_client.create_customer(
        **build_customer(status="disabled")
    )
    result = api_client.create_order_for(customer["id"])

    assert result["status"] == 403
```

Địa chỉ `.example.test` là dữ liệu giả. Trong thực tế, factory nên tạo dữ liệu theo schema hiện tại và không tạo giá trị ngẫu nhiên khó truy vết. Có thể dùng seed cố định hoặc gắn run ID vào external reference để tái lập và tìm dữ liệu khi cần điều tra. UUID ngẫu nhiên phù hợp để tránh trùng lặp, nhưng cần lưu giá trị đã tạo trong test result hoặc log đã làm sạch nếu nó là bằng chứng quan trọng.

Factory không nên tự gọi dịch vụ ngoài hoặc ẩn nhiều side effect khó đoán. Tách bước build object khỏi bước persist dữ liệu để test có thể kiểm tra payload mà không phải khởi tạo môi trường.

## 10. Cô lập dữ liệu khi chạy song song

Khi nhiều worker chạy đồng thời, dữ liệu theo test vẫn có thể va chạm nếu factory tạo mã cố định hoặc nhiều test dùng chung account, tenant, queue hay bản ghi tham chiếu có thể sửa.

Để giảm tranh chấp:

- Tạo namespace riêng theo run và worker, ví dụ `run-8421-shard-2`.
- Dùng external ID hoặc idempotency key duy nhất cho từng test attempt.
- Chia database/schema hoặc tenant theo worker khi có thể.
- Không dùng chung tài khoản có trạng thái thay đổi; cấp account theo worker hoặc serialize nhóm test phải dùng account độc quyền.
- Đặt tên queue/topic/bucket theo namespace và dọn theo owner.
- Nếu dùng fixture session trong mỗi worker process, hiểu rằng mỗi process có session riêng; nó không phải một fixture toàn cục cho mọi worker phân tán.
- Khi phải dùng tài nguyên chung, dùng lock có timeout, lease hoặc cơ chế phân vùng và ghi rõ giới hạn song song.

Không chỉ dựa vào tên test để phân biệt dữ liệu. Retry có thể chạy lại cùng test; cần có attempt ID hoặc chiến lược idempotency để lần chạy lại không vô tình dùng dữ liệu còn sót của lần trước.

## 11. Tránh phụ thuộc thứ tự và rò rỉ trạng thái

Test suite nên cho kết quả giống nhau dù các test được chạy riêng, theo thứ tự khác hoặc song song (trong phạm vi tài nguyên hỗ trợ). Một số dấu hiệu rò rỉ trạng thái:

- Test B chỉ pass nếu Test A chạy trước để tạo dữ liệu.
- Test A pass riêng nhưng fail khi chạy sau một test khác.
- Chạy lại suite cho kết quả khác dù build và cấu hình không đổi.
- Test thay đổi danh mục dùng chung hoặc trạng thái account mà không reset.
- Test fail giữa chừng và bỏ lại bản ghi khiến lần chạy sau bị trùng unique key.
- Cleanup chỉ chạy khi assertion pass, nên dữ liệu còn lại sau exception.

Để phát hiện và xử lý:

1. Chạy test độc lập và đảo thứ tự các test liên quan.
2. Chạy lặp lại cùng test trên dữ liệu mới để xác định tính ổn định.
3. Ghi nhận ID tài nguyên do fixture tạo và trạng thái cleanup.
4. Dùng teardown luôn chạy, kể cả khi setup hoặc assertion lỗi.
5. Reset dữ liệu dùng chung về baseline và xác minh sau reset.
6. Tách test nếu chúng đang kiểm tra nhiều trạng thái có phụ thuộc lẫn nhau.

Không sửa lỗi phụ thuộc thứ tự bằng cách ép thứ tự chạy lâu dài. Thứ tự cố định có thể che lỗi cô lập và làm suite khó mở rộng song song.

## 12. Dọn dẹp an toàn và xử lý cleanup thất bại

Cleanup là một phần của hợp đồng fixture. Nó chỉ được xóa dữ liệu mà fixture hoặc test run sở hữu. Một câu lệnh xóa theo điều kiện quá rộng có thể làm mất dữ liệu của test khác hoặc môi trường dùng chung.

Nên gắn ownership metadata vào tài nguyên được tạo, chẳng hạn:

```yaml
test_resource:
  run_id: "ci-8421"
  worker_id: "shard-2"
  test_id: "test_disabled_customer_cannot_create_order"
  resource_type: "customer"
  external_ref: "ci-8421-shard-2-customer-01"
  created_by_fixture: "customer"
```

Ví dụ chỉ minh họa metadata truy vết; không đưa thông tin cá nhân thật hoặc secret vào trường này. Cleanup có thể tìm tài nguyên theo run ID/namespace và xác minh owner trước khi xóa.

Nếu cleanup thất bại, cần ghi lại resource ID, lỗi và hành động khôi phục. Tránh che exception gốc của test bằng lỗi teardown; có thể báo cả hai lỗi trong report. Với tài nguyên ngoài hệ thống như queue, bucket hoặc sandbox payment, cần cơ chế dọn riêng vì rollback database không thu hồi chúng.

## 13. Dữ liệu theo lớp trong JUnit

Khái niệm scope không chỉ có trong pytest. Với JUnit 5, `@BeforeEach` và `@AfterEach` thường dùng cho dữ liệu theo test; `@BeforeAll` và `@AfterAll` dùng cho tài nguyên chung của lớp. Vòng đời instance của test class cũng ảnh hưởng tới cách chia sẻ state.

Ví dụ:

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderValidationTest {
    static TestWorkspace workspace;
    Order order;

    @BeforeAll
    static void createWorkspace() {
        workspace = TestWorkspace.create("order-validation");
    }

    @BeforeEach
    void createOrderForThisTest() {
        order = workspace.createOrder();
    }

    @AfterAll
    static void removeWorkspace() {
        if (workspace != null) {
            workspace.delete();
        }
    }

    @Test
    void newOrderStartsPending() {
        assertEquals("PENDING", order.status());
    }
}
```

`workspace` là tài nguyên dùng chung của lớp; mỗi test tạo `order` riêng. `TestWorkspace` là lớp minh họa cho API tạo/xóa tài nguyên. Nếu test thay đổi workspace hoặc chạy song song trên cùng workspace, cần reset hoặc cấp workspace riêng theo test/worker. `@BeforeAll` không có nghĩa dữ liệu dùng chung cho mọi lớp trong toàn bộ suite.

## 14. Báo cáo phạm vi dữ liệu và khả năng tái lập

Khi một test fail, cần biết dữ liệu nào được dùng và ai tạo ra nó. Không cần lưu toàn bộ dữ liệu nhạy cảm; chỉ lưu metadata đủ để tái lập.

Thông tin hữu ích gồm:

- Test ID, test run ID, class/module và attempt.
- Fixture hoặc factory đã tạo dữ liệu, phiên bản seed/baseline.
- Scope của tài nguyên: function, class, module, session hoặc namespace tương đương.
- Run ID, worker/shard và tenant/schema namespace.
- ID tài nguyên giả lập, trạng thái trước/sau và kết quả cleanup.
- Build, config revision và thời điểm thực thi.
- Liên kết tới log hoặc test result đã che dữ liệu nhạy cảm.

Không lưu password, token, cookie, dữ liệu cá nhân thật hoặc payload nhạy cảm trong report. Nếu cần giữ request/response, hãy lọc trường bí mật và tuân thủ chính sách truy cập artifact.

## 15. Ví dụ xuyên suốt: suite kiểm thử đơn hàng

Giả sử một suite kiểm tra tạo đơn, quyền truy cập đơn hàng và quy tắc tính phí. Các test cần cùng một danh mục sản phẩm chuẩn, một số role và nhiều đơn hàng ở trạng thái khác nhau.

1. **Suite-wide:** trước khi suite bắt đầu, seed danh mục tiền tệ và sản phẩm tham chiếu. Các test chỉ đọc dữ liệu này; phiên bản seed được gắn với run.
2. **Per-class:** lớp `OrderPermissionTests` tạo tenant và account reader một lần. Các test trong lớp chỉ đọc tài nguyên nền, còn mỗi hành động xóa hoặc cập nhật được thực hiện trên bản ghi riêng.
3. **Per-test:** test tạo đơn hàng sinh customer/cart/order riêng, dùng factory để tạo dữ liệu hợp lệ, sau đó xóa hoặc rollback dữ liệu do test tạo.
4. **Parallel:** mỗi worker nhận namespace và tenant hoặc schema riêng nếu test có ghi. Nếu danh mục tham chiếu dùng chung, quyền ghi bị giới hạn.
5. **Cleanup:** fixture xóa dữ liệu theo test; fixture lớp xóa account và tenant; teardown suite thu hồi seed hoặc môi trường do run sở hữu.
6. **Evidence:** report ghi test ID, run ID, seed version, namespace, resource IDs đã làm sạch và trạng thái cleanup.

Nếu test tính phí chỉ đọc danh mục sản phẩm nhưng test tạo đơn thay đổi trạng thái order, hai nhóm có thể chia sẻ phần danh mục bất biến mà không chia sẻ order. Nếu một test sửa giá sản phẩm trong danh mục, nó phải dùng bản sao riêng hoặc reset về baseline trước khi test khác đọc. Việc chọn scope theo khả năng thay đổi giúp vừa tiết kiệm setup vừa tránh rò rỉ trạng thái.

## 16. Những sai lầm thường gặp

- **Dùng dữ liệu theo suite cho mọi scenario:** một test thay đổi bản ghi dùng chung có thể làm sai kết quả của nhiều test khác.
- **Tạo lại mọi dữ liệu ở mỗi test dù không cần:** tăng thời gian chạy và tải lên môi trường; hãy chia sẻ phần nền bất biến.
- **Cho rằng scope class/session tự cô lập dữ liệu:** scope chỉ điều khiển vòng đời fixture, không ngăn test sửa object hoặc record được chia sẻ.
- **Dùng chung account có trạng thái thay đổi:** test khóa tài khoản, đổi quyền hoặc logout có thể làm test khác thất bại.
- **Dùng ID cố định khi chạy song song:** nhiều worker có thể tạo trùng dữ liệu hoặc xóa tài nguyên của nhau.
- **Cleanup quá rộng:** xóa theo tenant hoặc điều kiện không có ownership có thể ảnh hưởng tài nguyên ngoài test.
- **Chỉ cleanup khi test pass:** exception hoặc timeout để lại dữ liệu làm nhiễu run sau.
- **Giả định rollback bao phủ mọi side effect:** transaction database không tự thu hồi message, file, email hoặc request tới dịch vụ ngoài.
- **Dựa vào thứ tự chạy:** che giấu phụ thuộc và làm suite không ổn định khi parallelize.
- **Không ghi seed/config revision:** khó tái lập dữ liệu đã dùng khi lỗi xuất hiện.

## 17. Checklist chọn và quản lý phạm vi dữ liệu

**Trước khi viết test**

- [ ] Phân loại dữ liệu tham chiếu, dữ liệu nền và dữ liệu scenario.
- [ ] Xác định test có đọc, tạo, cập nhật hay xóa từng loại dữ liệu.
- [ ] Chọn scope function/test, class, module hoặc suite theo vòng đời cần thiết.
- [ ] Xác định owner, namespace và cách tạo ID duy nhất.
- [ ] Chọn fixture/factory và cách reset hoặc rollback.

**Trong khi chạy**

- [ ] Không để test sửa dữ liệu dùng chung nếu không có cơ chế kiểm soát.
- [ ] Dùng dữ liệu riêng cho các thao tác có side effect.
- [ ] Cô lập tenant/schema/account/queue khi chạy song song.
- [ ] Ghi nhận seed version, run ID và resource ID cần truy vết.
- [ ] Bảo đảm teardown chạy khi test fail hoặc timeout.

**Sau khi chạy**

- [ ] Xác minh tài nguyên theo test đã được dọn.
- [ ] Reset hoặc thu hồi dữ liệu theo lớp và theo suite đúng owner.
- [ ] Kiểm tra không còn trạng thái rò rỉ ảnh hưởng run sau.
- [ ] Lưu report đã loại bỏ secret và dữ liệu nhạy cảm.
- [ ] Có thể tái lập dữ liệu từ factory, seed version và run metadata.

Phạm vi dữ liệu nên phản ánh đúng phạm vi sở hữu và khả năng thay đổi của test. Dữ liệu scenario thường cần riêng cho từng test; trạng thái nền có thể chia sẻ trong lớp khi được kiểm soát; dữ liệu tham chiếu ổn định có thể dùng chung cho suite dưới quyền chỉ đọc. Kết hợp fixture có vòng đời rõ ràng, namespace riêng khi chạy song song, cleanup an toàn và metadata truy vết giúp test độc lập, nhanh và tái lập hơn trong CI/CD.
