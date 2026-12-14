# Fixture, bước thiết lập và bước dọn dẹp

## Mục tiêu học tập

Một test case không bắt đầu từ trạng thái trống. Để kiểm tra hành vi có ý nghĩa, test thường cần tài khoản, dữ liệu, quyền, cấu hình hoặc tài nguyên ở một trạng thái đã biết. Sau khi chạy, những tài nguyên đó có thể cần được khôi phục hoặc xóa để không ảnh hưởng đến lần chạy tiếp theo. Nếu phần chuẩn bị không rõ ràng, test dễ phụ thuộc thứ tự chạy, dùng nhầm dữ liệu cũ hoặc thất bại không ổn định. Nếu dọn dẹp thiếu an toàn, test có thể để lại dữ liệu rác hoặc xóa nhầm tài nguyên của test khác.

Fixture, bước thiết lập và bước dọn dẹp tạo thành vòng đời dữ liệu và tài nguyên của một test. Thiết kế tốt giúp test tái lập, cô lập, dễ đọc và có thể chạy độc lập trong suite hoặc pipeline.

Sau bài học, người học có thể:

- Phân biệt fixture, setup, teardown và dữ liệu kiểm thử.
- Xác định tiền điều kiện, tài nguyên cần tạo và hậu điều kiện cần khôi phục.
- Chọn phạm vi fixture phù hợp: theo test, class, module, session hoặc run.
- Thiết kế setup có tính xác định, rõ ràng và có thể chạy lại an toàn.
- Viết teardown theo nguyên tắc chỉ dọn tài nguyên do test sở hữu.
- Xử lý lỗi setup, lỗi test và lỗi cleanup mà không che giấu nguyên nhân ban đầu.
- Cô lập dữ liệu khi test chạy song song, retry hoặc bị hủy giữa chừng.
- Chọn giữa transaction rollback, API cleanup, script seed và disposable environment.
- Đánh giá chất lượng fixture bằng khả năng tái lập, tính độc lập và chi phí bảo trì.

## 1. Fixture, setup và teardown là gì?

Ba khái niệm liên quan nhưng không đồng nghĩa.

**Fixture** là dữ liệu, trạng thái hoặc tài nguyên được chuẩn bị để test sử dụng. Fixture có thể là một đối tượng trong bộ nhớ, một bản ghi database, một tài khoản, một tệp, một queue, một server giả lập hoặc một môi trường được dựng sẵn.

**Setup** là các bước đưa hệ thống vào trạng thái cần thiết trước khi thực thi hành động đang kiểm tra. Setup có thể tạo fixture, cấu hình phụ thuộc, đăng nhập, cấp quyền hoặc xác minh tiền điều kiện.

**Teardown** là các bước kết thúc để giải phóng tài nguyên, xóa dữ liệu tạm, khôi phục cấu hình hoặc đóng kết nối sau khi test hoàn tất hay thất bại.

Ví dụ test kiểm tra khách hàng tạo đơn hàng:

- Fixture: khách hàng thử nghiệm, sản phẩm còn hàng, giỏ hàng và địa chỉ giao hàng.
- Setup: tạo dữ liệu, đăng nhập khách hàng, xác minh sản phẩm còn hàng và mở giỏ hàng.
- Test action: gửi yêu cầu tạo đơn.
- Teardown: xóa đơn và giỏ hàng thử nghiệm, giải phóng dữ liệu hoặc namespace đã cấp.

Một fixture có thể được dùng bởi nhiều test, nhưng không có nghĩa mọi test phải dùng chung một bản ghi mutable. Cách chia sẻ cần dựa trên phạm vi, trạng thái và rủi ro xung đột.

### 1.1. Fixture không chỉ là dữ liệu

Fixture có thể bao gồm:

- Dữ liệu nghiệp vụ: tài khoản, đơn hàng, sản phẩm, số dư.
- Cấu hình: feature flag, locale, timezone, giới hạn quota.
- Danh tính và quyền: user, role, token thử nghiệm.
- Tài nguyên: tệp tạm, thư mục, socket, queue, database schema.
- Phụ thuộc: stub server, fake repository, test container.
- Thời gian và ngẫu nhiên: clock cố định, random seed.

Điểm chung là fixture giúp thiết lập điều kiện có thể biết trước và kiểm soát được.

### 1.2. Setup và teardown thuộc vòng đời test

Một test thường có trình tự:

1. Chuẩn bị môi trường và fixture.
2. Xác minh tiền điều kiện.
3. Thực hiện hành động cần kiểm tra.
4. Quan sát kết quả và đối chiếu expected result.
5. Dọn dẹp hoặc khôi phục trạng thái.

Có thể mô tả theo cấu trúc Arrange–Act–Assert:

- **Arrange:** setup và fixture.
- **Act:** hành động đang kiểm tra.
- **Assert:** kiểm tra actual result với expected result.
- **Cleanup:** teardown và giải phóng tài nguyên.

Cleanup không phải assertion. Test đã FAIL vẫn cần được dọn dẹp nếu có thể; teardown thành công cũng không biến một test FAIL thành PASS.

## 2. Xác định trạng thái cần thiết trước khi viết setup

Setup tốt bắt đầu từ yêu cầu và tiền điều kiện của test, không bắt đầu bằng việc tạo thật nhiều dữ liệu.

### 2.1. Viết rõ tiền điều kiện

Ví dụ yêu cầu: khách hàng chỉ được hủy đơn khi đơn đang ở trạng thái PENDING.

Tiền điều kiện có thể là:

- Đơn hàng tồn tại.
- Đơn thuộc khách hàng đang đăng nhập.
- Đơn ở trạng thái PENDING.
- Đơn chưa được bàn giao cho vận chuyển.
- Người dùng có quyền hủy đơn.

Setup chỉ cần tạo hoặc thiết lập những điều kiện này. Nếu test không kiểm tra email, không nhất thiết phải dựng toàn bộ hệ thống gửi email thật.

### 2.2. Phân biệt tiền điều kiện với hành động kiểm thử

Nếu mục tiêu là kiểm tra hành vi hủy đơn, setup có thể tạo một đơn ở trạng thái PENDING. Không nên gọi chính thao tác hủy trong setup rồi mới tuyên bố test đang kiểm tra hủy đơn.

Nếu mục tiêu là kiểm tra chuyển trạng thái từ CREATED sang PENDING, setup phải tạo đơn ở CREATED; hành động trong test mới thực hiện bước chuyển sang PENDING.

Đặt nhầm hành động cần kiểm tra vào setup sẽ làm test không còn kiểm tra điều cần chứng minh.

### 2.3. Chỉ tạo dữ liệu cần thiết

Dữ liệu dư thừa làm setup chậm và tạo thêm phụ thuộc. Một test kiểm tra quy tắc tính phí có thể chỉ cần một khách hàng, một giỏ hàng và một địa chỉ. Tạo thêm lịch sử mua hàng, thông báo, nhiều sản phẩm không liên quan hoặc các tài khoản phụ có thể khiến test khó hiểu hơn.

Hãy dùng dữ liệu tối thiểu đủ để tạo trạng thái cần thiết, nhưng vẫn giữ các ràng buộc nghiệp vụ bắt buộc.

## 3. Thiết kế fixture rõ ràng và có thể tái lập

Một fixture tốt cho biết dữ liệu đại diện cho tình huống nào và có thể được tạo lại như thế nào.

### 3.1. Đặt tên theo ý nghĩa

Tên fixture nên mô tả trạng thái hoặc mục tiêu:

- customerWithActiveSubscription
- orderPendingPayment
- inventoryAtZero
- couponExpired
- accountWithoutTransferPermission

Tránh tên không mang ý nghĩa như data1, userA, recordTemp nếu người đọc không thể biết trạng thái hoặc mục đích.

### 3.2. Dùng factory hoặc builder

Factory tạo đối tượng theo cấu hình có sẵn; builder cho phép thiết lập một số thuộc tính trong khi các thuộc tính khác dùng mặc định hợp lệ.

Ví dụ khái niệm:

~~~python
def make_customer(**overrides):
    customer = {
        "name": "Test Customer",
        "email": "customer@example.test",
        "status": "ACTIVE",
        "role": "CUSTOMER",
    }
    customer.update(overrides)
    return customer

def make_order(customer_id, **overrides):
    order = {
        "customer_id": customer_id,
        "status": "PENDING",
        "total": 100000,
        "currency": "VND",
    }
    order.update(overrides)
    return order
~~~

Factory giúp tạo dữ liệu nhất quán và giảm lặp. Tuy nhiên, giá trị mặc định phải là hợp lệ theo quy tắc hiện tại. Nếu default âm thầm thay đổi theo thời gian, nhiều test có thể đổi hành vi ngoài ý muốn.

### 3.3. Phân biệt fixture mặc định và fixture đặc biệt

Có thể có một fixture khách hàng mặc định cho phần lớn test và một fixture riêng cho trường hợp khóa tài khoản hoặc thiếu quyền. Không nên sửa fixture mặc định để đáp ứng một test đặc biệt nếu thay đổi đó làm mọi test khác nhận trạng thái khác.

Đối với tình huống đặc biệt, ưu tiên truyền tham số rõ ràng hoặc tạo fixture có tên mô tả mục đích.

### 3.4. Dữ liệu có định danh ổn định

Trong một test đơn lẻ, ID có thể được sinh tự động. Trong replay hoặc kiểm thử tích hợp, có thể cần ID xác định để liên kết log và dữ liệu. Dù chọn cách nào, tránh va chạm giữa các test hoặc run.

Một cách phổ biến là thêm namespace theo test run:

~~~text
runId = RUN-2026-12-14-001
customerId = RUN-2026-12-14-001-CUSTOMER-01
orderId = RUN-2026-12-14-001-ORDER-01
~~~

ID ổn định không đồng nghĩa dữ liệu phải dùng chung. Namespace giúp truy vết và cleanup đúng phạm vi.

## 4. Chọn phạm vi vòng đời fixture

Fixture có thể được tạo một lần cho mỗi test, cho một nhóm test hoặc cho cả phiên chạy. Phạm vi càng rộng thì chi phí setup trung bình có thể thấp hơn, nhưng nguy cơ chia sẻ trạng thái và phụ thuộc thứ tự càng cao.

| Phạm vi | Thời điểm tạo | Khi nào phù hợp | Rủi ro chính |
| --- | --- | --- | --- |
| Function/test | Trước mỗi test | Dữ liệu mutable, cần cô lập cao | Setup lặp lại, chạy chậm hơn |
| Class | Trước nhóm test trong class | Tài nguyên dùng chung, ít thay đổi | Test có thể ảnh hưởng nhau |
| Module/file | Một lần cho nhóm test trong file | Tài nguyên khởi tạo tốn kém, trạng thái ổn định | Cleanup khó nếu một test làm thay đổi |
| Session/run | Một lần cho toàn bộ phiên | Server, container hoặc cấu hình dùng chung | Phạm vi ảnh hưởng lớn, rò rỉ trạng thái |

### 4.1. Ưu tiên phạm vi nhỏ cho dữ liệu mutable

Nếu test thay đổi số dư, trạng thái đơn hàng hoặc quota, fixture theo test thường an toàn hơn. Mỗi test có trạng thái ban đầu riêng và có thể chạy độc lập.

### 4.2. Chia sẻ tài nguyên bất biến

Một binary test, schema đã tạo hoặc server chỉ đọc có thể được chia sẻ nếu không bị test thay đổi. Cần bảo đảm fixture thực sự bất biến trong suốt thời gian dùng chung.

### 4.3. Không dùng phạm vi rộng chỉ để tăng tốc

Nếu dùng một tài khoản chung cho hàng trăm test vì setup tốn thời gian, các test có thể phụ thuộc thứ tự. Khi một test khóa tài khoản hoặc thay đổi quyền, nhiều test sau sẽ fail khó giải thích.

Tối ưu hiệu năng nên bắt đầu từ việc giảm chi phí tạo dữ liệu, dùng container hoặc transaction nhanh, thay vì chia sẻ trạng thái mutable không an toàn.

## 5. Setup có thứ tự và quản lý phụ thuộc

Một setup có thể cần nhiều bước. Thứ tự phải phản ánh quan hệ phụ thuộc.

Ví dụ tạo đơn hàng:

1. Khởi tạo namespace test.
2. Tạo khách hàng.
3. Tạo địa chỉ giao hàng thuộc khách hàng.
4. Tạo sản phẩm và tồn kho.
5. Tạo giỏ hàng tham chiếu khách hàng và sản phẩm.
6. Xác minh tiền điều kiện.

Nếu bước tạo giỏ hàng chạy trước khi khách hàng hoặc sản phẩm tồn tại, setup thất bại vì thứ tự sai.

### 5.1. Mô hình phụ thuộc tường minh

Mỗi fixture nên khai báo những fixture khác mà nó cần. Ví dụ orderFixture phụ thuộc customerFixture, addressFixture và cartFixture. Tránh phụ thuộc ngầm vào việc một test khác đã tạo dữ liệu.

### 5.2. Setup theo từng bước có thể quan sát

Nếu setup thất bại ở bước thứ tư, log nên cho biết bước nào thất bại và tài nguyên nào đã được tạo trước đó. Điều này giúp cleanup một phần và tránh để lại dữ liệu rác.

### 5.3. Xác minh setup

Sau khi tạo fixture, kiểm tra lại các thuộc tính quan trọng:

- ID được tạo và có thể truy cập.
- Trạng thái đúng.
- Quan hệ khóa ngoại hoặc liên kết đúng.
- Quyền và quota đúng.
- Dữ liệu được lưu đúng kiểu và giá trị.

Không chỉ dựa vào thông báo “created” từ helper. Một API setup có thể trả thành công nhưng dữ liệu được xử lý bất đồng bộ; cần đợi hoặc kiểm tra điều kiện sẵn sàng theo cách xác định.

## 6. Teardown an toàn

Teardown cần giải phóng đúng tài nguyên mà test đã tạo hoặc được giao quyền sở hữu. Dọn dẹp thiếu có thể làm test sau sai; dọn dẹp quá rộng có thể xóa dữ liệu của người khác.

### 6.1. Chỉ dọn tài nguyên thuộc test

Mỗi run nên biết tài nguyên nào thuộc về mình:

- Namespace hoặc prefix riêng.
- Danh sách ID được tạo.
- Temporary directory riêng.
- Container hoặc process do test khởi động.
- Queue hoặc topic thử nghiệm riêng.

Cleanup nên dùng danh sách ID hoặc namespace rõ ràng. Tránh lệnh xóa theo điều kiện quá rộng như xóa mọi đơn PENDING trong database test nếu các test khác cũng dùng dữ liệu đó.

### 6.2. Teardown theo thứ tự ngược

Nếu setup tạo A rồi B phụ thuộc A, teardown thường xóa B trước A:

1. Xóa hoặc giải phóng đơn hàng.
2. Xóa giỏ hàng.
3. Xóa địa chỉ.
4. Xóa khách hàng.
5. Xóa sản phẩm hoặc namespace nếu test sở hữu chúng.

Thứ tự ngược giúp tránh vi phạm khóa ngoại hoặc xóa tài nguyên khi còn đối tượng phụ thuộc.

### 6.3. Cleanup phải idempotent

Một cleanup idempotent có thể chạy nhiều lần mà không gây tác động sai. Nếu tài nguyên đã được xóa, lần cleanup tiếp theo nên xử lý an toàn theo hợp đồng.

Ví dụ:

- Xóa tệp nếu tồn tại.
- Đóng kết nối nếu còn mở.
- Thu hồi token thử nghiệm nếu chưa thu hồi.
- Xóa bản ghi theo ID trong namespace riêng.

Không coi mọi lỗi “not found” là lỗi nghiêm trọng nếu mục tiêu cleanup là bảo đảm tài nguyên không còn tồn tại. Nhưng cần phân biệt lỗi không tồn tại với lỗi quyền hoặc lỗi kết nối.

### 6.4. Không che giấu lỗi test bằng lỗi cleanup

Nếu assertion chính thất bại và teardown cũng thất bại, báo cáo phải giữ cả hai thông tin. Không để exception cleanup ghi đè failure ban đầu.

Một cách xử lý tốt:

- Giữ exception hoặc kết quả của test chính.
- Ghi cleanup error riêng.
- Tiếp tục cleanup các tài nguyên độc lập nếu an toàn.
- Đánh dấu run có lỗi cleanup để điều tra.

### 6.5. Cleanup khi setup thất bại một phần

Setup có thể tạo khách hàng rồi thất bại khi tạo địa chỉ. Teardown vẫn cần xóa khách hàng đã tạo. Vì vậy, ghi nhận tài nguyên ngay khi được tạo, không đợi toàn bộ setup hoàn tất mới lưu danh sách.

Nếu framework hỗ trợ finalizer hoặc cleanup callback, đăng ký cleanup ngay sau khi tạo từng tài nguyên.

## 7. Các chiến lược cleanup phổ biến

| Chiến lược | Cách hoạt động | Phù hợp khi | Giới hạn |
| --- | --- | --- | --- |
| Transaction rollback | Chạy test trong transaction rồi rollback | Test database trong cùng transaction boundary | Không hoàn tác side effect ngoài DB hoặc transaction độc lập |
| Xóa theo ID/namespace | Xóa các tài nguyên do run tạo | API test và dữ liệu nghiệp vụ | Cần theo dõi đầy đủ ID và quan hệ |
| Reset fixture | Đưa dữ liệu về trạng thái chuẩn | Dữ liệu dùng lại có kiểm soát | Có thể ảnh hưởng test khác nếu dùng chung |
| Disposable database/container | Hủy toàn bộ môi trường tạm | Integration test cần trạng thái sạch | Chi phí tạo môi trường |
| Temporary directory/file | Tạo và xóa thư mục riêng | Test file và import/export | Cần xử lý file handle còn mở |
| Queue cleanup | Xóa hoặc cô lập message test | Test bất đồng bộ | Xóa nhầm message khác nếu dùng chung queue |

### 7.1. Transaction rollback

Rollback nhanh và sạch cho nhiều test database. Tuy nhiên, nếu code mở transaction riêng, gọi service khác hoặc phát message ra ngoài, rollback ở test runner không thể đảo ngược tất cả side effect.

Không giả định mọi test integration đều có thể rollback toàn bộ. Hãy xác định ranh giới transaction và những tác động bên ngoài.

### 7.2. Xóa theo namespace

Namespace theo run là cách hữu ích khi dữ liệu được tạo qua API hoặc nhiều service. Cleanup có thể tìm các tài nguyên mang namespace đó rồi xóa theo thứ tự phụ thuộc.

Namespace cần được tạo duy nhất và không được dùng lại đồng thời. Ghi lại namespace trong log để có thể dọn thủ công nếu pipeline bị hủy.

### 7.3. Disposable environment

Với test cần database hoặc broker ở trạng thái sạch, tạo container hoặc môi trường tạm rồi hủy sau khi chạy. Cách này giảm rủi ro dữ liệu tồn dư, nhưng cần quản lý thời gian khởi tạo, tài nguyên và artifact cần giữ lại khi failure.

## 8. Xử lý setup và teardown trong framework

Framework thường cung cấp hook hoặc fixture lifecycle. Tên gọi khác nhau nhưng nguyên tắc chung vẫn là chuẩn bị trước, thực thi test và giải phóng sau.

### 8.1. Ví dụ fixture theo test trong pytest

~~~python
import pytest

@pytest.fixture
def customer(api_client):
    created = api_client.create_customer({
        "name": "Test Customer",
        "email": "customer@example.test",
    })

    customer_id = created["id"]
    try:
        yield created
    finally:
        api_client.delete_customer(customer_id)

def test_customer_can_be_read(api_client, customer):
    result = api_client.get_customer(customer["id"])
    assert result["name"] == "Test Customer"
~~~

Fixture tạo khách hàng trước khi test dùng và cleanup trong finally. Nếu assertion thất bại, khối finally vẫn được thực hiện trong các trường hợp exception thông thường.

Ví dụ này giả định API cleanup có thể xóa khách hàng và fixture không tạo side effect không thể đảo ngược. Trong thực tế, cần ghi nhận ID ngay sau khi tạo và xử lý lỗi cleanup riêng.

### 8.2. Setup/teardown theo class hoặc suite

Một số framework hỗ trợ hook như beforeEach/afterEach, setUp/tearDown hoặc beforeAll/afterAll. Hook chạy một lần cho mỗi test giúp cô lập tốt; hook chạy một lần cho suite có thể tiết kiệm chi phí nhưng cần quản lý trạng thái dùng chung.

Tên hook không quyết định phạm vi an toàn. Hãy xem chính xác framework gọi hook khi test fail, bị skip, timeout hoặc worker bị hủy.

### 8.3. Dùng context manager hoặc try/finally

Với file, socket hoặc kết nối, context manager giúp giải phóng tài nguyên ngay cả khi có exception:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

def test_export_creates_file():
    with TemporaryDirectory(prefix="test-export-") as temp_dir:
        output = Path(temp_dir) / "report.csv"
        export_report(output)
        assert output.exists()
        assert output.stat().st_size > 0
~~~

Khi ra khỏi khối with, thư mục tạm được dọn. Không nên ghi output test vào thư mục dùng chung hoặc thư mục người dùng.

## 9. Cô lập fixture khi chạy song song

Test chạy song song có thể cùng tạo, đọc hoặc xóa tài nguyên. Nếu dùng chung ID hoặc namespace, một test có thể làm test khác thất bại.

### 9.1. Mỗi run có namespace riêng

Tạo run ID hoặc worker ID và gắn vào mọi tài nguyên:

~~~text
namespace = "test-" + runId + "-" + workerId
orderId = namespace + "-order-01"
customerId = namespace + "-customer-01"
~~~

Cleanup chỉ xóa tài nguyên trong namespace của run đó.

### 9.2. Tránh dữ liệu dùng chung có thể thay đổi

Một fixture sản phẩm chỉ đọc có thể dùng chung nếu không test nào thay đổi tồn kho hoặc giá. Nếu test thay đổi tồn kho, dùng bản sao riêng hoặc reset transaction.

### 9.3. Đồng bộ tài nguyên giới hạn

Nếu test phải dùng chung một sandbox account hoặc quota giới hạn, cần:

- Cấp phát tài nguyên có khóa hoặc lease.
- Tránh hai test cùng thay đổi một trạng thái.
- Giải phóng lease trong teardown.
- Có cơ chế hết hạn nếu worker bị crash.

Không giải quyết race condition bằng cách tăng sleep tùy tiện. Dùng khóa, barrier hoặc cơ chế điều phối phù hợp.

## 10. Setup bất đồng bộ và tài nguyên có vòng đời dài

Một số fixture được tạo bất đồng bộ: message queue, job nền, email sink hoặc service khởi động. Setup cần đợi điều kiện sẵn sàng có thể quan sát thay vì chờ một khoảng thời gian cố định.

### 10.1. Đợi điều kiện thay vì sleep cố định

Ví dụ sau khi gửi message, test có thể chờ đến khi message xuất hiện hoặc hết timeout:

~~~python
deadline = monotonic_now() + 10
while monotonic_now() < deadline:
    if message_is_available(test_correlation_id):
        break
    wait_briefly()
else:
    raise TimeoutError("Test message was not observed")
~~~

Đoạn mã là pseudocode. Trong dự án, dùng helper đồng bộ của framework và timeout có giới hạn. Ghi correlation ID để chỉ chờ message thuộc test hiện tại.

### 10.2. Teardown khi worker bị dừng

Finally hoặc afterEach không bảo đảm chạy khi process bị kill, máy mất điện hoặc CI runner bị hủy đột ngột. Với tài nguyên tồn tại lâu, cần thêm:

- TTL hoặc lease tự hết hạn.
- Namespace có thời điểm tạo.
- Job cleanup định kỳ trong môi trường test.
- Hướng dẫn dọn thủ công an toàn.
- Theo dõi tài nguyên orphan.

Cleanup định kỳ chỉ được tác động namespace do test quản lý và phải có điều kiện lọc rõ.

### 10.3. Không xóa dữ liệu cần cho điều tra

Khi test fail, có thể cần giữ snapshot hoặc record để debug. Chính sách có thể giữ dữ liệu failure trong thời hạn ngắn, sau đó cleanup. Cần phân biệt artifact cần giữ với tài nguyên chạy cần giải phóng.

## 11. Fixture và cấu trúc test dễ đọc

Fixture nên làm rõ bối cảnh của test thay vì che giấu nó.

### 11.1. Arrange–Act–Assert–Cleanup

Ví dụ:

~~~text
Arrange:
- Tạo khách hàng có quyền hủy đơn.
- Tạo đơn ở trạng thái PENDING.
- Xác minh đơn thuộc khách hàng.

Act:
- Gửi yêu cầu hủy đơn.

Assert:
- Response thành công.
- Đơn chuyển sang CANCELLED.
- Không tạo shipment.

Cleanup:
- Xóa fixture đơn và khách hàng theo namespace của test.
~~~

Người đọc có thể hiểu test đang kiểm tra điều gì và dữ liệu nào tạo điều kiện cho hành vi đó.

### 11.2. Tránh fixture quá thông minh

Fixture có thể tự tạo nhiều đối tượng, gọi nhiều API và thay đổi cấu hình. Nếu một test gọi helper tên createOrder nhưng helper âm thầm tạo customer, address, payment và inventory, người đọc khó biết tiền điều kiện thực tế.

Giữ fixture nhỏ, đặt tên rõ và cho phép xem hoặc truy cập các ID được tạo. Nếu có workflow setup phức tạp, tách thành các bước có tên mô tả.

### 11.3. Tránh setup lặp logic sản phẩm

Không nên tạo dữ liệu bằng cách gọi chính luồng sản phẩm đang được kiểm tra nếu mục tiêu là kiểm tra luồng đó. Ví dụ test tạo đơn không nên gọi API createOrder trong setup rồi kiểm tra đơn vừa tạo.

Có thể dùng factory hoặc API quản trị test để tạo trạng thái ban đầu, nhưng cần biết cơ chế này có bỏ qua validation hay side effect nào. Nếu setup đi qua đường khác với production, ghi rõ giới hạn.

## 12. Xử lý lỗi trong vòng đời fixture

Setup và teardown đều có thể thất bại. Test framework cần giữ được thông tin để nhóm biết lỗi xảy ra ở giai đoạn nào.

### 12.1. Setup thất bại

Nếu setup không tạo được tiền điều kiện, test chưa thực sự chạy. Không ghi FAIL sản phẩm chỉ vì setup lỗi. Phân loại theo nguyên nhân:

- BLOCKED do môi trường hoặc phụ thuộc.
- Setup/testware failure do fixture hoặc script sai.
- FAIL sản phẩm nếu chính thao tác sản phẩm đã chạy trong điều kiện hợp lệ và tạo sai lệch.

### 12.2. Assertion thất bại

Khi assertion fail, teardown vẫn cần được thử nếu an toàn. Lưu actual result, log và ID trước khi xóa dữ liệu cần thiết cho điều tra.

### 12.3. Teardown thất bại

Cleanup failure không nên bị bỏ qua. Nó có thể gây nhiễm dữ liệu cho các test sau hoặc làm lộ tài nguyên. Báo cáo nên giữ:

- Kết quả test chính.
- Kết quả cleanup.
- Tài nguyên chưa giải phóng.
- Cách cleanup lại an toàn.

Nếu test chính PASS nhưng cleanup FAIL, toàn bộ run có thể cần trạng thái riêng hoặc cảnh báo cleanup. Không nên tuyên bố pipeline hoàn toàn sạch.

### 12.4. Cleanup từng phần

Nếu có nhiều tài nguyên độc lập, cleanup nên cố gắng giải phóng các tài nguyên còn lại ngay cả khi một bước thất bại. Ví dụ không để lỗi xóa file ngăn việc đóng socket hoặc thu hồi lease.

Tuy nhiên, không tiếp tục xóa nếu trạng thái không rõ và thao tác có nguy cơ tác động nhầm tài nguyên. Khi đó dừng phần cleanup nguy hiểm, ghi nhận và yêu cầu điều tra.

## 13. Bảo mật và an toàn của fixture

Fixture có thể chứa dữ liệu giống dữ liệu người dùng hoặc bí mật truy cập.

Nguyên tắc:

- Dùng tài khoản và dữ liệu giả lập.
- Không hardcode secret trong source hoặc fixture.
- Lấy credential qua secret store hoặc cơ chế an toàn của môi trường.
- Giới hạn quyền của tài khoản test.
- Không trỏ setup/teardown đến production.
- Không cleanup theo điều kiện rộng hoặc ID không xác minh.
- Che thông tin nhạy cảm trong log và artifact.
- Giới hạn thời gian lưu fixture và snapshot.

Trước khi chạy cleanup, xác minh environment và namespace. Một lệnh xóa đúng trên staging có thể gây mất dữ liệu nếu endpoint vô tình trỏ production.

## 14. Ví dụ xuyên suốt: test hủy đơn hàng

Yêu cầu: khách hàng có quyền được hủy đơn ở trạng thái PENDING. Sau khi hủy thành công, đơn chuyển sang CANCELLED và không có shipment được tạo.

### 14.1. Fixture cần có

| Fixture | Trạng thái cần thiết |
| --- | --- |
| Customer | ACTIVE, có quyền truy cập đơn |
| Order | PENDING, thuộc customer |
| Address | Hợp lệ, liên kết với order |
| Shipment | Chưa tồn tại |
| Auth context | Token test có role phù hợp |

### 14.2. Setup

1. Tạo namespace riêng cho test run.
2. Tạo customer và lưu customer ID.
3. Tạo address thuộc customer.
4. Tạo order ở trạng thái PENDING.
5. Tạo auth context cho customer.
6. Đọc lại order và xác minh trạng thái, chủ sở hữu.
7. Xác minh chưa có shipment.

### 14.3. Hành động và assertion

1. Gửi yêu cầu hủy đơn bằng auth context.
2. Kiểm tra response thành công.
3. Đọc lại order.
4. Xác minh trạng thái CANCELLED.
5. Xác minh không có shipment.
6. Xác minh không phát side effect trái hợp đồng.

### 14.4. Teardown

1. Xóa tài nguyên shipment thử nghiệm nếu có.
2. Xóa order.
3. Xóa address.
4. Xóa customer.
5. Thu hồi token hoặc auth context.
6. Xác minh namespace đã được dọn hoặc ghi lại tài nguyên còn tồn.

Nếu test fail vì đơn không chuyển trạng thái, lưu log và order ID trước cleanup. Nếu cần giữ dữ liệu để điều tra, đánh dấu fixture cần giữ theo chính sách và không xóa thủ công ngoài quy trình.

### 14.5. Test trường hợp setup lỗi

Nếu tạo customer thành công nhưng tạo address thất bại, teardown phải biết customer đã được tạo và xóa nó. Không chờ đến khi toàn bộ fixture hoàn thành mới ghi nhận ID.

## 15. Đánh giá chất lượng fixture

Fixture tốt cần cân bằng độ rõ, độ ổn định, tốc độ và chi phí bảo trì.

| Tiêu chí | Dấu hiệu tốt | Dấu hiệu rủi ro |
| --- | --- | --- |
| Rõ ràng | Tên và trạng thái phản ánh mục tiêu | Helper tạo nhiều dữ liệu ẩn |
| Tái lập | Cùng setup tạo điều kiện tương đương | Phụ thuộc thời gian hoặc dữ liệu bên ngoài |
| Cô lập | Run có namespace và dữ liệu riêng | Nhiều test cùng sửa một bản ghi |
| Đơn giản | Chỉ tạo dữ liệu cần thiết | Setup dựng cả hệ thống không liên quan |
| An toàn | Cleanup chỉ tác động tài nguyên sở hữu | Xóa theo điều kiện rộng |
| Có thể phục hồi | Cleanup idempotent và có TTL | Tài nguyên tồn dư sau crash |
| Có thể quan sát | Log ID, bước setup và kết quả xác minh | Chỉ ghi “setup failed” |
| Bảo trì | Fixture gắn với hợp đồng và version | Default thay đổi âm thầm |

### 15.1. Đo chi phí setup

Nếu setup chiếm phần lớn thời gian suite, hãy đo:

- Thời gian tạo môi trường.
- Thời gian tạo fixture.
- Thời gian chạy hành động test.
- Thời gian cleanup.
- Tỷ lệ lỗi do setup hoặc teardown.

Sau đó tối ưu phần tốn kém nhất. Có thể chia sẻ server bất biến, dùng transaction, tạo fixture theo batch hoặc chạy test song song với namespace riêng.

### 15.2. Theo dõi fixture lỗi thời

Khi schema hoặc API thay đổi, fixture có thể không còn hợp lệ. Dùng contract validation hoặc một nhóm test kiểm tra fixture định kỳ. Không để fixture cũ bị âm thầm chuyển đổi theo default mới khiến ý nghĩa test thay đổi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Setup quá nhiều dữ liệu | Test chậm và khó hiểu | Chỉ tạo dữ liệu cần cho tiền điều kiện |
| Fixture dùng chung mutable | Test phụ thuộc thứ tự và ảnh hưởng lẫn nhau | Fixture theo test hoặc namespace riêng |
| Setup thực hiện luôn hành động đang test | Test không kiểm tra đúng mục tiêu | Đưa hành động cần kiểm tra vào Act |
| Không xác minh fixture sau khi tạo | Test chạy trên trạng thái sai | Đọc lại và kiểm tra tiền điều kiện |
| Teardown xóa theo điều kiện rộng | Có thể xóa dữ liệu của test khác | Xóa theo ID/namespace sở hữu |
| Chỉ cleanup khi test PASS | Failure để lại tài nguyên | Dùng finally/finalizer và cleanup một phần |
| Cleanup che lỗi chính | Mất nguyên nhân failure ban đầu | Báo riêng test error và cleanup error |
| Dùng sleep cố định cho setup async | Flaky và chậm | Đợi điều kiện với timeout |
| Không xử lý worker bị kill | Tài nguyên orphan | TTL, lease và job cleanup |
| Fixture mặc định thay đổi âm thầm | Nhiều test đổi hành vi | Version fixture và review thay đổi |
| Hardcode secret hoặc dữ liệu thật | Rủi ro bảo mật | Secret store và dữ liệu giả lập |
| Chia sẻ tài nguyên để tăng tốc mà không đo rủi ro | Race condition và flaky test | Đo chi phí, cô lập và chia sẻ chỉ tài nguyên bất biến |

## 17. Checklist review setup và teardown

1. **Mục tiêu:** Fixture có phản ánh đúng tiền điều kiện của test không?
2. **Tối thiểu:** Có dữ liệu hoặc tài nguyên nào không cần thiết không?
3. **Rõ ràng:** Tên fixture có mô tả trạng thái và mục đích không?
4. **Phụ thuộc:** Thứ tự setup và teardown có được khai báo rõ không?
5. **Xác minh:** Setup có kiểm tra lại trạng thái sau khi tạo không?
6. **Phạm vi:** Fixture có lifetime nhỏ nhất phù hợp không?
7. **Cô lập:** Test chạy song song có xung đột ID hoặc trạng thái không?
8. **Cleanup:** Chỉ tài nguyên do test sở hữu mới bị xóa không?
9. **Idempotency:** Cleanup chạy lại có an toàn không?
10. **Failure:** Setup thất bại một phần hoặc test bị hủy có được xử lý không?
11. **Bằng chứng:** Cleanup có giữ log và dữ liệu cần cho điều tra không?
12. **Bảo mật:** Fixture có secret hoặc dữ liệu cá nhân không?
13. **Khả năng phục hồi:** Có TTL hoặc cơ chế dọn orphan không?
14. **Bảo trì:** Fixture có version và được kiểm tra khi hợp đồng đổi không?

## 18. Bài tập tự kiểm tra

Một test kiểm tra việc hoàn tiền cho đơn hàng đã thanh toán. Test cần:

- Khách hàng đang hoạt động.
- Đơn hàng ở trạng thái PAID.
- Một payment transaction đã được xác nhận.
- Tài khoản test có quyền hoàn tiền.
- Sau thao tác, đơn chuyển sang REFUNDED và chỉ có một refund record.

Hãy thiết kế fixture, setup, assertion và teardown. Sau đó xem xét tình huống setup tạo đơn thành công nhưng không tạo được payment transaction; và tình huống assertion fail trong khi cleanup xóa refund record thất bại.

<details>
<summary>Gợi ý đáp án</summary>

**Fixture**

- Customer ID riêng theo run, trạng thái ACTIVE.
- Order thuộc customer, trạng thái PAID.
- Payment transaction tham chiếu order, trạng thái SETTLED.
- Auth context có quyền refund.
- Namespace để truy vết order và refund.

**Setup**

1. Tạo namespace.
2. Tạo customer và lưu ID.
3. Tạo order ở trạng thái PAID theo cơ chế seed phù hợp.
4. Tạo payment transaction đã xác nhận.
5. Tạo auth context.
6. Đọc lại order và transaction để xác minh liên kết, trạng thái và số tiền.

Nếu không tạo được transaction, test chưa chạy hành động hoàn tiền. Đánh dấu setup failure hoặc BLOCKED theo nguyên nhân; cleanup customer/order đã tạo theo danh sách tài nguyên thực tế.

**Act và Assert**

- Gửi yêu cầu refund với số tiền và lý do xác định.
- Xác minh response.
- Đọc lại order ở trạng thái REFUNDED.
- Xác minh đúng một refund record và liên kết đúng payment transaction.
- Xác minh không tạo refund trùng.

**Teardown**

- Lưu log, response và ID trước khi cleanup.
- Xóa refund record, transaction, order và customer theo thứ tự phụ thuộc, hoặc rollback/reset namespace.
- Thu hồi auth context.
- Nếu xóa refund thất bại, ghi cleanup error riêng, giữ kết quả assertion ban đầu và đánh dấu tài nguyên còn tồn để xử lý lại. Không chạy lệnh xóa rộng.

</details>

## Ghi nhớ

Fixture mô tả dữ liệu và tài nguyên cần cho test; setup đưa hệ thống vào trạng thái tiền điều kiện; teardown giải phóng hoặc khôi phục những gì test đã tạo. Hãy thiết kế fixture tối thiểu, có tên rõ, phụ thuộc tường minh và phạm vi vòng đời phù hợp. Setup cần xác minh trạng thái thật sau khi tạo. Teardown phải an toàn, idempotent, chỉ dọn tài nguyên thuộc test và không che giấu failure ban đầu. Khi chạy song song hoặc bất đồng bộ, dùng namespace, lease, timeout và cleanup phục hồi để test độc lập, tái lập và dễ điều tra.
