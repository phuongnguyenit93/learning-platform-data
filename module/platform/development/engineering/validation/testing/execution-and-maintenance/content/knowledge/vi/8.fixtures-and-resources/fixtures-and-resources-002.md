# Tách chuẩn bị dữ liệu khỏi hành vi đang được kiểm tra

Một test đáng tin cậy cần cho người đọc biết rõ điều kiện ban đầu, hành động được thực hiện và kết quả cần xác minh. Nếu phần chuẩn bị tài nguyên bị trộn với thao tác nghiệp vụ hoặc assertion, test sẽ khó hiểu và khó xác định nguyên nhân khi thất bại. Một thay đổi nhỏ trong cách tạo tài khoản, khởi động dịch vụ hoặc dựng dữ liệu có thể làm nhiều test hỏng dù hành vi sản phẩm vẫn đúng.

Fixture và cơ chế quản lý tài nguyên giúp chuyển phần chuẩn bị lặp lại ra khỏi thân test. Fixture có thể tạo trạng thái ban đầu, cấp client hoặc kết nối, khởi động dịch vụ giả lập, tạo thư mục tạm và giải phóng những tài nguyên đó sau khi test kết thúc. Khi được thiết kế tốt, fixture làm cho test ngắn gọn hơn nhưng vẫn thể hiện được hành vi cần kiểm tra.

Nguyên tắc quan trọng là **fixture chuẩn bị điều kiện; test thực hiện hành động và xác minh hành vi**. Test vẫn phải cho thấy rõ điều gì đang được kiểm tra. Nếu fixture âm thầm gọi chức năng nghiệp vụ, thay đổi trạng thái cần quan sát hoặc tự đưa ra kết luận thay cho test, ranh giới giữa chuẩn bị và kiểm chứng sẽ bị mờ.

## Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt phần chuẩn bị (Arrange), hành động (Act) và xác minh (Assert) trong một test.
- Xác định phần nào nên đặt trong fixture và phần nào cần giữ rõ trong thân test.
- Quản lý vòng đời tài nguyên bằng setup, teardown và cơ chế cleanup an toàn.
- Thiết kế fixture có trách nhiệm hẹp, phụ thuộc rõ ràng và phạm vi phù hợp.
- Cô lập tài nguyên giữa test, worker và lần chạy CI.
- Xử lý lỗi setup một phần, teardown thất bại và tài nguyên tồn dư.
- Giữ bằng chứng chẩn đoán trước khi giải phóng tài nguyên.

## 1. Vì sao cần tách chuẩn bị khỏi hành vi được kiểm tra?

Một test thường có ba phần logic:

1. **Arrange – chuẩn bị:** tạo trạng thái ban đầu và cung cấp tài nguyên cần thiết.
2. **Act – thực hiện:** gọi hành động hoặc kích hoạt luồng đang được kiểm tra.
3. **Assert – xác minh:** so sánh kết quả thực tế với kỳ vọng.

Ví dụ, khi kiểm tra khách hàng không thể truy cập đơn hàng của người khác:

- Arrange: tạo hai khách hàng và một đơn hàng thuộc khách hàng thứ nhất; cấp phiên đăng nhập cho khách hàng thứ hai.
- Act: khách hàng thứ hai gửi yêu cầu đọc đơn hàng.
- Assert: hệ thống từ chối truy cập theo hợp đồng đã quy định.

Nếu toàn bộ ba phần bị dồn vào một hàm setup lớn, người đọc khó biết test đang kiểm tra quyền truy cập, cách tạo khách hàng hay một quy trình đăng nhập cụ thể. Khi test thất bại, nhóm cũng khó xác định lỗi đến từ khâu chuẩn bị hay hành vi sản phẩm.

Tách riêng các phần giúp:

- **Đọc được ý định:** thân test tập trung vào hành động và kết quả quan trọng.
- **Giảm lặp:** các bước chuẩn bị giống nhau được dùng lại mà không sao chép mã.
- **Khoanh vùng lỗi:** lỗi tạo tài nguyên có thể được phân biệt với lỗi hành vi.
- **Giữ tính độc lập:** mỗi test có thể tự dựng điều kiện cần và không dựa vào test chạy trước.
- **Quản lý vòng đời:** tài nguyên được tạo, sử dụng và giải phóng theo quy tắc nhất quán.
- **Hỗ trợ CI:** môi trường và tài nguyên được chuẩn bị có thể lặp lại trên runner.

Tách phần chuẩn bị không có nghĩa là che giấu mọi chi tiết. Các điều kiện quyết định ý nghĩa của test phải vẫn hiện diện trong test hoặc được thể hiện bằng tên fixture và tham số rõ ràng.

## 2. Fixture và resource trong kiểm thử

Fixture là cơ chế cung cấp một trạng thái hoặc tài nguyên cho test. Resource là thứ mà test cần sử dụng hoặc quản lý trong quá trình thực thi. Resource có thể là:

- Dữ liệu và bản ghi trong cơ sở dữ liệu.
- Tài khoản, phiên đăng nhập hoặc quyền truy cập.
- HTTP client, database connection hoặc message consumer.
- Thư mục tạm, tệp, socket hoặc cổng mạng.
- Browser, browser context, trang hoặc thiết bị giả lập.
- Dịch vụ giả lập, container, queue hoặc test server.
- Đồng hồ giả lập, bộ sinh số ngẫu nhiên hoặc cấu hình runtime.

Fixture thường điều phối vòng đời của một hay nhiều resource. Nó có thể tạo resource trước test, cung cấp handle để test sử dụng, rồi đóng hoặc xóa resource khi test kết thúc.

Ví dụ khái niệm bằng Python và pytest:

~~~python
import pytest

@pytest.fixture
def api_client():
    client = create_test_client()
    yield client
    client.close()

def test_health_endpoint_returns_ok(api_client):
    response = api_client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
~~~

Fixture cấp client và đóng kết nối sau test. Hành vi cần kiểm tra vẫn hiển thị rõ trong test: gọi endpoint health và xác minh phản hồi.

Fixture không nhất thiết phải tạo dữ liệu. Một fixture chỉ cung cấp client, clock hoặc thư mục tạm cũng có giá trị vì nó quản lý một tài nguyên có vòng đời.

## 3. Ranh giới giữa Arrange, Act và Assert

Ranh giới tốt giúp test vừa ngắn vừa có ý nghĩa. Không nên chuyển mọi dòng trước assertion vào fixture một cách máy móc. Hãy quyết định dựa trên việc bước đó có phải là điều kiện chung hay là một phần của hành vi đang được kiểm tra.

### 3.1. Những gì thường thuộc phần chuẩn bị

Các thao tác sau thường phù hợp với fixture hoặc helper setup:

- Tạo client và cấu hình kết nối.
- Khởi động dịch vụ giả lập hoặc môi trường tạm.
- Tạo tài nguyên nền cần thiết để test bắt đầu.
- Cấp danh tính và quyền đã xác định trước.
- Tạo thư mục tạm, tệp đầu vào hoặc queue rỗng.
- Đặt clock về thời điểm cố định.
- Đăng ký cleanup và thu thập thông tin resource.

Các thao tác này nên có kết quả rõ ràng và ít thay đổi giữa các test cùng loại.

### 3.2. Những gì nên giữ trong thân test

Các thao tác sau thường nên được thể hiện trực tiếp:

- Hành động mà test đang xác minh.
- Lệnh gọi chức năng hoặc API trọng tâm.
- Thao tác người dùng trong luồng giao diện cần kiểm tra.
- Assertion về kết quả, trạng thái, side effect hoặc thông báo.
- Các bước đặc thù làm nên điều kiện của riêng test.

Ví dụ, nếu mục tiêu là kiểm tra hành vi đăng nhập với mật khẩu sai, thao tác gửi mật khẩu sai phải nằm trong test. Fixture có thể cung cấp tài khoản đã tồn tại và client, nhưng không nên âm thầm thực hiện lần đăng nhập sai rồi chỉ trả về một cờ kết quả.

### 3.3. Khi nào một bước chuẩn bị thực ra là hành vi cần kiểm tra?

Một thao tác không tự động trở thành setup chỉ vì nó xuất hiện trước assertion. Nếu mục tiêu test là xác minh quy trình tạo đơn hàng, thì gọi API tạo đơn là hành động cần kiểm tra. Fixture có thể tạo khách hàng và sản phẩm, nhưng không nên tạo luôn đơn hàng rồi để test chỉ kiểm tra một thuộc tính không liên quan.

Tương tự:

- Test đăng nhập cần tự thực hiện hành động đăng nhập.
- Test gửi thông báo cần tự kích hoạt hành động gửi.
- Test hủy đơn cần tự gọi thao tác hủy.
- Test cập nhật quyền cần tự thực hiện thay đổi quyền.

Fixture chỉ nên tạo trạng thái ban đầu trước hành động đó. Cách phân biệt này giúp test không vô tình bỏ qua chính chức năng mà nó được viết để kiểm tra.

## 4. Thiết kế fixture có trách nhiệm hẹp

Một fixture tốt có tên mô tả tài nguyên hoặc trạng thái được cấp, có đầu vào rõ và không làm nhiều việc bất ngờ. Tránh fixture khổng lồ vừa tạo tài khoản, tạo đơn, thanh toán, gửi email, thay đổi cấu hình rồi trả về một đối tượng tổng hợp.

### 4.1. Một fixture, một trách nhiệm chính

Ví dụ, có thể tách client, customer và product:

~~~python
@pytest.fixture
def api_client():
    client = create_test_client()
    yield client
    client.close()

@pytest.fixture
def customer(api_client):
    created = api_client.post(
        "/customers",
        json={"name": "Fixture Customer"},
    )
    created.raise_for_status()
    customer_id = created.json()["id"]

    yield {"id": customer_id}

    api_client.delete(f"/customers/{customer_id}")

@pytest.fixture
def product(api_client):
    created = api_client.post(
        "/products",
        json={"name": "Fixture Product", "stock": 5},
    )
    created.raise_for_status()
    product_id = created.json()["id"]

    yield {"id": product_id}

    api_client.delete(f"/products/{product_id}")
~~~

Test cần khách hàng và sản phẩm có thể yêu cầu cả hai fixture. Test chỉ cần kiểm tra danh sách sản phẩm không phải tạo customer. Các trách nhiệm nhỏ cũng giúp xác định fixture nào gây lỗi setup.

### 4.2. Fixture tổng hợp có chủ đích

Đôi khi một trạng thái nghiệp vụ thường dùng cần nhiều resource. Có thể tạo fixture tổng hợp bằng cách kết hợp fixture nhỏ, miễn tên và ý nghĩa rõ ràng.

~~~python
@pytest.fixture
def checkout_context(api_client, customer, product):
    return {
        "client": api_client,
        "customer": customer,
        "product": product,
    }

def test_checkout_creates_order(checkout_context):
    response = checkout_context["client"].post(
        "/orders",
        json={
            "customer_id": checkout_context["customer"]["id"],
            "product_id": checkout_context["product"]["id"],
            "quantity": 1,
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "pending"
~~~

Fixture tổng hợp chỉ gom các điều kiện ban đầu. Hành động tạo đơn vẫn nằm trong test vì đó là hành vi đang được xác minh.

### 4.3. Tham số hóa trạng thái ban đầu

Nếu nhiều test cần cùng một loại resource với một vài biến thể, fixture có thể nhận tham số hoặc dùng factory chuyên biệt. Hãy làm cho biến thể có ý nghĩa đọc được.

~~~python
@pytest.fixture
def customer_builder(api_client):
    def build(status="active", tier="standard"):
        response = api_client.post(
            "/customers",
            json={"status": status, "tier": tier},
        )
        response.raise_for_status()
        return response.json()

    return build

def test_locked_customer_cannot_access_account(customer_builder, api_client):
    customer = customer_builder(status="locked")
    response = api_client.get(
        f"/customers/{customer['id']}/account"
    )

    assert response.status_code == 403
~~~

Ví dụ này minh họa builder được cung cấp qua fixture. Trong dự án thực tế, cần bổ sung cleanup cho các customer được tạo, chẳng hạn fixture quản lý danh sách ID và xóa chúng sau test. Không nên để builder tạo dữ liệu mà không có người chịu trách nhiệm vòng đời.

## 5. Quản lý vòng đời resource

Resource thường có bốn giai đoạn:

1. **Acquire:** lấy hoặc tạo resource.
2. **Use:** cung cấp resource cho test.
3. **Capture:** lưu bằng chứng cần thiết trước khi resource bị thay đổi hoặc giải phóng.
4. **Release:** đóng, xóa hoặc khôi phục resource.

Ví dụ với browser context, fixture có thể mở browser và context, cung cấp page cho test, chụp trace nếu test thất bại, rồi đóng context và browser. Với database, fixture có thể mở transaction, cung cấp connection và rollback khi kết thúc nếu mọi thao tác nằm trong transaction đó.

Không phải resource nào cũng có thể giải phóng bằng cùng một cách. Client cần close; file cần đóng và xóa; container cần stop và remove; bản ghi cần delete hoặc rollback; queue cần drain hoặc reset theo chính sách. Mỗi resource cần có một quy tắc release phù hợp.

### 5.1. Setup và teardown

Setup chuẩn bị tài nguyên; teardown giải phóng tài nguyên. Trong pytest, fixture dùng yield thường đặt phần setup trước yield và teardown sau yield.

~~~python
@pytest.fixture
def temporary_workspace(tmp_path):
    workspace = create_workspace(tmp_path)
    configure_workspace(workspace)

    yield workspace

    close_workspace(workspace)
~~~

Framework thường chỉ chạy phần teardown sau yield nếu fixture đã đi đến yield thành công. Nếu setup tạo một resource rồi thất bại trước yield, code cleanup sau yield có thể không được chạy. Vì vậy, setup nhiều bước cần bảo vệ từng bước đã hoàn tất bằng try/finally, context manager hoặc ExitStack.

### 5.2. Setup thất bại giữa chừng

Giả sử fixture tạo container, mở cổng mạng và khởi tạo client. Nếu mở cổng thất bại sau khi container đã chạy, container vẫn cần được dừng. Không nên đợi setup hoàn tất tất cả bước mới đăng ký cleanup.

Ví dụ khái niệm:

~~~python
from contextlib import ExitStack

@pytest.fixture
def service_environment():
    with ExitStack() as stack:
        container = start_test_container()
        stack.callback(container.stop)
        stack.callback(container.remove)

        endpoint = wait_for_endpoint(container)
        client = create_service_client(endpoint)
        stack.callback(client.close)

        yield {
            "container": container,
            "client": client,
            "endpoint": endpoint,
        }
~~~

ExitStack gọi các callback theo thứ tự ngược với thứ tự đăng ký. Điều này hữu ích khi tài nguyên phụ thuộc nhau: client được đóng trước, sau đó container mới dừng và được xóa. Đây là ví dụ minh họa; cần kiểm tra API và thứ tự cleanup của công cụ thực tế.

### 5.3. Thứ tự teardown

Nếu resource B phụ thuộc resource A, thường phải giải phóng B trước A. Ví dụ:

- Đóng cursor và connection trước khi dừng database container.
- Đóng page và browser context trước khi đóng browser.
- Dừng consumer trước khi xóa queue.
- Xóa order và payment trước khi xóa customer nếu không có cascade phù hợp.

Thứ tự teardown nên phản ánh đồ thị phụ thuộc. Khi framework tự quản lý fixture dependency, cần hiểu thứ tự teardown của nó và không tạo phụ thuộc vòng.

## 6. Chọn phạm vi fixture phù hợp

Fixture có thể sống trong phạm vi một test, một class, một module, một worker hoặc cả session. Phạm vi rộng giảm chi phí setup nhưng làm tăng nguy cơ chia sẻ trạng thái.

| Phạm vi | Khi nào phù hợp | Điều cần cân nhắc |
|---|---|---|
| Function / mỗi test | Dữ liệu hoặc resource có thể bị thay đổi bởi test | Cô lập tốt, nhưng setup lặp lại |
| Class | Một nhóm test dùng chung resource ổn định | Một test không được làm thay đổi trạng thái test khác |
| Module | Khởi tạo tốn kém và resource chỉ đọc hoặc an toàn khi chia sẻ | Test trong module phải tuân thủ cùng hợp đồng sử dụng |
| Worker | Mỗi worker có resource riêng để chạy song song | Namespace và cleanup phải gắn với worker |
| Session | Resource tốn kém, ổn định và thực sự an toàn khi dùng chung | Lỗi hoặc thay đổi trạng thái có thể ảnh hưởng toàn bộ phiên chạy |

Nguyên tắc thực tế là chọn phạm vi nhỏ nhất đáp ứng được hiệu năng. Nếu resource có trạng thái thay đổi, hãy ưu tiên tạo riêng cho test hoặc worker. Chỉ chia sẻ rộng khi có thể chứng minh resource an toàn khi dùng chung, chẳng hạn một cấu hình chỉ đọc hoặc một dịch vụ giả lập không lưu trạng thái.

Không nên tăng scope chỉ để giảm thời gian chạy mà chưa đo chi phí setup và mức độ nhiễm chéo. Nếu setup chậm, hãy xem xét tạo môi trường theo worker, snapshot database hoặc tối ưu quy trình khởi tạo thay vì chia sẻ một trạng thái có thể thay đổi giữa mọi test.

## 7. Cô lập resource giữa test và worker

Một test độc lập khi nó có thể chạy riêng, chạy lại hoặc chạy song song mà không phụ thuộc vào thứ tự hay trạng thái do test khác để lại. Cô lập resource là điều kiện quan trọng để đạt tính độc lập đó.

### 7.1. Namespace theo lần chạy

Khi nhiều job hoặc worker dùng chung một dịch vụ, hãy đặt tên resource theo run ID, worker ID hoặc test ID. Ví dụ:

~~~text
run_id = ci-4821
worker_id = 3
resource_name = ci-4821-worker-3-test-orders
~~~

Namespace giúp cleanup đúng phạm vi và tránh xóa tài nguyên của lần chạy khác. Tên cần được làm sạch ký tự, giới hạn độ dài và không chứa thông tin cá nhân hay secret.

### 7.2. Cơ sở dữ liệu và transaction

Các chiến lược thường dùng gồm:

- Database hoặc schema riêng cho mỗi job.
- Transaction riêng cho test và rollback khi test kết thúc.
- Tenant hoặc namespace riêng cho mỗi worker.
- Tạo bản ghi với ID duy nhất và xóa theo danh sách ID thuộc test.

Rollback chỉ hoàn tác thao tác nằm trong transaction. Nó không tự thu hồi email đã gửi, message đã publish hoặc lời gọi dịch vụ bên ngoài. Những side effect đó cần mock, sandbox, queue test hoặc cơ chế cleanup riêng.

### 7.3. File, port và process

Không dùng tên file hoặc cổng cố định nếu nhiều test có thể chạy đồng thời. Dùng thư mục tạm riêng, cổng động do hệ điều hành cấp hoặc process được quản lý bởi fixture. Khi kết thúc, đóng handle trước khi xóa file hoặc thư mục để tránh lỗi trên hệ điều hành có khóa tệp.

Nếu test khởi chạy process con, fixture cần lưu process handle, dừng process đúng cách và xác nhận nó đã kết thúc. Chỉ gửi tín hiệu dừng mà không chờ process thoát có thể để lại tiến trình nền chiếm tài nguyên.

### 7.4. Browser và dịch vụ giả lập

Browser context riêng giúp cookie, local storage và phiên đăng nhập không rò rỉ giữa test. Một browser process có thể được chia sẻ nếu framework hỗ trợ, nhưng context và page nên có vòng đời phù hợp với test hoặc worker.

Dịch vụ giả lập cần được reset hoặc tạo instance riêng nếu trạng thái request của test này có thể ảnh hưởng test khác. Nếu service dùng chung, phải có API reset an toàn và đồng bộ khi chạy song song.

## 8. Fixture không được che giấu hành vi cần kiểm tra

Một fixture quá thông minh có thể khiến test ngắn nhưng khó biết điều gì đã xảy ra. Những dấu hiệu thường gặp:

- Fixture thực hiện luôn hành động nghiệp vụ mà test được cho là đang kiểm tra.
- Fixture tự gọi assertion hoặc quyết định test đạt/thất bại.
- Fixture tạo nhiều resource không được thể hiện trong tên hoặc tham số.
- Fixture thay đổi trạng thái sau khi test bắt đầu.
- Fixture nuốt lỗi setup và trả về giá trị giả khiến test tiếp tục.
- Fixture dùng dữ liệu chung có thể đã bị test trước sửa đổi.

Ví dụ, nếu test cần xác minh thao tác hủy đơn, fixture chỉ nên tạo đơn đang ở trạng thái có thể hủy. Test phải gọi thao tác hủy và xác minh trạng thái mới. Nếu fixture tự hủy đơn rồi trả về order đã hủy, test không còn kiểm tra hành vi hủy nữa.

Một fixture có thể kiểm tra điều kiện tiên quyết, chẳng hạn xác nhận service đã sẵn sàng trước khi cấp client. Nhưng nó không nên xác minh kết quả nghiệp vụ của test. Nếu precondition không đạt, fixture cần báo lỗi setup rõ ràng thay vì đánh dấu test là passed hoặc skipped một cách mơ hồ.

## 9. Thu thập bằng chứng trước khi cleanup

Cleanup thường làm mất trạng thái cần để điều tra. Ví dụ, teardown xóa bản ghi, dừng container hoặc đóng browser trước khi nhóm thu thập log và trace. Vì vậy, thứ tự capture và release cần được thiết kế rõ.

Khi test thất bại, có thể cần lưu:

- Log ứng dụng và dịch vụ giả lập.
- Ảnh chụp màn hình, video hoặc browser trace.
- Request/response đã loại bỏ dữ liệu nhạy cảm.
- Trạng thái database hoặc các ID bản ghi liên quan.
- Cấu hình resource, phiên bản container và thông tin endpoint không nhạy cảm.
- Kết quả setup, teardown và cleanup.

Một quy trình thường dùng:

1. Test thất bại và framework ghi nhận trạng thái.
2. Hook hoặc fixture finalizer thu thập artifact cần thiết.
3. Resource được đóng và dữ liệu tạm được xóa.
4. Báo cáo gắn artifact với test ID, run ID và worker ID.

Không nên giữ lại mọi dữ liệu sau mỗi lần chạy vì chi phí và rủi ro bảo mật. Chỉ giữ bằng chứng cần thiết theo chính sách lưu trữ; dữ liệu nhạy cảm cần được che hoặc loại bỏ.

## 10. Xử lý cleanup thất bại và resource tồn dư

Cleanup có thể thất bại vì mạng bị ngắt, dịch vụ không phản hồi, quyền truy cập thay đổi hoặc process bị kết thúc đột ngột. Nếu bỏ qua lỗi cleanup, môi trường có thể tích tụ container, file, database tạm hoặc tài khoản không còn dùng.

Nên thiết kế:

- Cleanup idempotent: có thể gọi lại mà không làm hỏng trạng thái.
- Timeout cho thao tác giải phóng.
- Log resource ID và lỗi cleanup mà không lộ secret.
- Cơ chế retry có giới hạn cho lỗi tạm thời.
- TTL hoặc tác vụ sweep định kỳ cho resource tạm.
- Cảnh báo khi resource vượt thời gian tồn tại dự kiến.
- Quyền cleanup giới hạn theo namespace hoặc owner.

Cleanup không nên xóa mọi tài nguyên có cùng loại hoặc cùng trạng thái. Nó chỉ được xóa resource mà test hoặc job sở hữu. Một tác vụ dọn dẹp định kỳ cũng cần xác định owner, thời điểm tạo và TTL để không xóa nhầm tài nguyên của người dùng.

Khi cleanup thất bại, báo cáo cần thể hiện đây là lỗi teardown hoặc resource leak. Không nên che nó bằng cách thay đổi trạng thái test thành passed nếu assertion đã đạt. Kết quả hành vi và trạng thái giải phóng tài nguyên là hai thông tin riêng cần được lưu.

## 11. Ví dụ: kiểm tra upload tệp mà không trộn setup với hành vi

Giả sử mục tiêu là xác minh hệ thống từ chối tệp vượt quá dung lượng cho phép. Test cần một client, một thư mục tạm và một tệp có kích thước vượt ngưỡng. Hành vi cần kiểm tra là gửi tệp và xác minh phản hồi từ chối.

Fixture chuẩn bị client và thư mục:

~~~python
import pytest

@pytest.fixture
def upload_client():
    client = create_upload_client()
    yield client
    client.close()

@pytest.fixture
def upload_workspace(tmp_path):
    workspace = tmp_path / "upload-case"
    workspace.mkdir()
    yield workspace
~~~

Test tạo đầu vào cụ thể, thực hiện upload và xác minh:

~~~python
def test_upload_rejects_file_over_limit(upload_client, upload_workspace):
    oversized_file = upload_workspace / "large.bin"
    oversized_file.write_bytes(b"x" * MAX_UPLOAD_BYTES_PLUS_ONE)

    response = upload_client.upload(oversized_file)

    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"
~~~

Trong ví dụ, fixture chỉ cấp client và workspace tạm. Việc tạo tệp vượt ngưỡng gắn với ý nghĩa của test nên được thể hiện trong test. Lệnh upload và assertion cũng nằm trong test. Thư mục tạm được framework dọn sau khi test kết thúc.

Nếu nhiều test cần cùng một loại tệp đầu vào, có thể tạo helper hoặc factory cho tệp. Tuy nhiên, test vẫn nên cho thấy kích thước hoặc thuộc tính nào làm nên trường hợp đang kiểm tra.

## 12. Ví dụ: kiểm tra xử lý message với queue tạm

Giả sử một worker xử lý message đặt hàng. Test cần queue riêng để không đọc nhầm message từ test khác. Fixture có thể tạo queue với tên duy nhất, cấp producer và consumer, rồi xóa queue sau test.

~~~python
@pytest.fixture
def order_queue(queue_service, run_id, worker_id):
    queue_name = f"test-orders-{run_id}-{worker_id}"
    queue_service.create_queue(queue_name)

    yield queue_service.client(queue_name)

    queue_service.purge(queue_name)
    queue_service.delete_queue(queue_name)

def test_worker_marks_order_as_processed(order_queue, worker):
    order_queue.publish({"order_id": "order-test-17"})

    worker.process_next(order_queue)

    message = order_queue.read_result(timeout=2)
    assert message["order_id"] == "order-test-17"
    assert message["status"] == "processed"
~~~

Fixture chịu trách nhiệm tạo queue riêng và giải phóng nó. Test thực hiện publish, kích hoạt worker và kiểm tra kết quả. Nếu queue service có thể trả về message cũ hoặc xử lý bất đồng bộ, test cần cơ chế correlation ID và chờ điều kiện thay vì dựa vào thời gian cố định.

Trong triển khai thực tế, cleanup cần xử lý trường hợp queue đã bị xóa hoặc tạo queue thất bại một phần. Nếu test cần giữ message lỗi để điều tra, hãy thu thập bằng chứng trước khi purge.

## 13. Đưa fixture và resource vào CI/CD

Trong CI, resource thường được tạo cho từng job hoặc worker. Một pipeline có thể thực hiện:

1. Tạo namespace hoặc môi trường tạm.
2. Khởi động dịch vụ phụ thuộc và chờ readiness.
3. Tạo fixture cần thiết cho test.
4. Chạy hành vi được kiểm tra và thu thập kết quả.
5. Capture log hoặc trace nếu test thất bại.
6. Teardown theo thứ tự phụ thuộc.
7. Kiểm tra resource tồn dư và giải phóng môi trường.

~~~mermaid
flowchart TD
    A["Bắt đầu test"] --> B["Acquire resource"]
    B --> C["Fixture cung cấp trạng thái ban đầu"]
    C --> D["Test thực hiện hành động"]
    D --> E["Test xác minh hành vi"]
    E --> F{"Test thất bại?"}
    F -->|Có| G["Capture log, trace và trạng thái"]
    F -->|Không| H["Hoàn tất kiểm tra"]
    G --> I["Teardown và cleanup"]
    H --> I
    I --> J{"Cleanup thành công?"}
    J -->|Có| K["Ghi nhận kết quả và giải phóng job"]
    J -->|Không| L["Ghi nhận resource tồn dư và cảnh báo"]
    L --> K
~~~

Pipeline cần xử lý job bị timeout hoặc hủy giữa chừng. Teardown trong tiến trình không thể bảo đảm chạy khi runner bị kill đột ngột. Với resource ngoài tiến trình, nên có TTL hoặc một tác vụ sweep độc lập dựa trên owner và run ID. Không dùng cleanup toàn cục vì có thể ảnh hưởng các job đang chạy.

Mỗi job nên ghi nhận resource đã tạo và trạng thái giải phóng. Khi có lỗi, nhóm có thể biết resource nào còn tồn tại, thuộc job nào và có thể xóa an toàn hay không.

## 14. Đo lường chất lượng fixture

Fixture không chỉ được đánh giá bằng số dòng mã giảm đi. Một hệ thống fixture tốt giúp test dễ đọc, ít phụ thuộc, ổn định và không gây chi phí tài nguyên không cần thiết.

Một số tín hiệu nên theo dõi:

- Thời gian setup và teardown của từng fixture.
- Số test phụ thuộc vào fixture dùng chung.
- Tỷ lệ lỗi setup, teardown và cleanup.
- Số resource tồn dư theo run hoặc worker.
- Tỷ lệ test thất bại do dữ liệu hoặc môi trường chuẩn bị.
- Mức độ flaky của test sử dụng resource dùng chung.
- Tần suất fixture thay đổi và số test bị ảnh hưởng.

Nếu một fixture dùng chung khiến nhiều test thất bại khi thay đổi, có thể nó đang có trách nhiệm quá rộng hoặc hợp đồng chưa rõ. Nếu setup chiếm phần lớn thời gian, hãy đo từng bước và tối ưu resource khởi tạo chậm thay vì bỏ qua cleanup hoặc chia sẻ trạng thái không an toàn.

## 15. Những sai lầm thường gặp

- **Đưa hành vi cần kiểm tra vào fixture:** test không còn thực hiện chức năng mà tên test mô tả.
- **Fixture quá lớn:** nhiều resource và side effect bị che giấu trong một bước setup.
- **Fixture có assertion nghiệp vụ:** lỗi setup và lỗi hành vi bị trộn lẫn.
- **Chia sẻ resource có trạng thái:** test phụ thuộc thứ tự và dễ flaky khi chạy song song.
- **Không cleanup khi setup thất bại một phần:** container, file hoặc connection bị bỏ lại.
- **Teardown sai thứ tự:** resource phụ thuộc bị giải phóng trước resource đang sử dụng nó.
- **Cleanup quá rộng:** dữ liệu hoặc resource của job khác bị xóa.
- **Đóng resource trước khi lưu bằng chứng:** log, trace hoặc trạng thái cần điều tra bị mất.
- **Dựa vào sleep cố định:** test chậm và không ổn định khi dịch vụ phản hồi khác nhau.
- **Không có TTL cho resource tạm:** job bị hủy để lại tài nguyên tồn dư.
- **Tăng scope chỉ để chạy nhanh:** trạng thái dùng chung làm giảm tính độc lập.

Khi review fixture, hãy hỏi: tên có nói rõ resource được cấp không? Setup có tạo hành vi nghiệp vụ cần kiểm tra không? Test có thể hiểu điều kiện ban đầu từ tên và tham số không? Cleanup có đúng owner và chạy an toàn khi lỗi không? Các câu hỏi này giúp giữ ranh giới giữa chuẩn bị và kiểm chứng.

## Checklist thiết kế fixture và resource

- [ ] Mục tiêu test được mô tả rõ bằng hành động và kết quả cần xác minh.
- [ ] Fixture chỉ chuẩn bị trạng thái hoặc cung cấp resource cần thiết.
- [ ] Hành vi đang được kiểm tra vẫn hiển thị trong thân test.
- [ ] Fixture có tên, đầu vào và trách nhiệm rõ ràng.
- [ ] Phạm vi fixture phù hợp với yêu cầu cô lập.
- [ ] Phụ thuộc giữa fixture và resource không tạo vòng lặp.
- [ ] Cleanup được đăng ký ngay sau khi acquire resource.
- [ ] Setup thất bại một phần vẫn giải phóng resource đã tạo.
- [ ] Teardown diễn ra theo thứ tự phụ thuộc.
- [ ] Bằng chứng cần thiết được capture trước khi resource bị xóa hoặc đóng.
- [ ] Resource có namespace theo run, worker hoặc test khi cần.
- [ ] Cleanup chỉ tác động resource thuộc quyền sở hữu của test.
- [ ] Có timeout, TTL hoặc sweep cho resource tồn dư.
- [ ] Lỗi teardown được ghi nhận riêng với kết quả assertion.
- [ ] CI/CD lưu trạng thái setup, teardown và cleanup để truy vết.

## Kết luận

Tách chuẩn bị dữ liệu và resource khỏi hành vi đang được kiểm tra giúp test thể hiện rõ ý định, giảm lặp và dễ điều tra khi thất bại. Fixture nên cấp trạng thái ban đầu và quản lý vòng đời tài nguyên; test nên tự thực hiện hành động và xác minh kết quả mà nó được viết để kiểm tra. Khi setup, teardown, cô lập, thu thập bằng chứng và cleanup được thiết kế rõ ràng, test suite sẽ ổn định hơn khi chạy độc lập, song song và trong CI/CD.
