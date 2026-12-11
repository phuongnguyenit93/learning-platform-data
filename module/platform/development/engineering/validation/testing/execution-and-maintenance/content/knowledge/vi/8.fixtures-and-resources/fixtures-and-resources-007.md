# Cân bằng chi phí khởi tạo với mức độ cô lập

Fixture và tài nguyên kiểm thử thường có chi phí khởi tạo rất khác nhau. Một object trong bộ nhớ có thể được tạo gần như tức thời, trong khi database tạm, cluster, tài khoản sandbox hoặc môi trường tích hợp có thể mất nhiều phút và tiêu tốn tài nguyên đáng kể. Nếu tạo mới mọi thứ cho từng test, suite có thể chậm và tốn kém. Nếu dùng chung quá nhiều để tiết kiệm thời gian, test lại có nguy cơ ảnh hưởng lẫn nhau, phụ thuộc thứ tự hoặc khó chạy song song.

Thiết kế fixture tốt cần cân bằng hai mục tiêu: **giảm chi phí chuẩn bị và giữ mức cô lập đủ để kết quả đáng tin cậy**. Quyết định không nên dựa riêng vào thời gian khởi tạo. Cần xem xét trạng thái tài nguyên có thay đổi hay không, test nào sở hữu nó, mức độ tranh chấp, khả năng phục hồi, chi phí cleanup và hậu quả khi một test làm hỏng trạng thái dùng chung.

## 1. Phân biệt fixture và tài nguyên kiểm thử

Fixture là cơ chế chuẩn bị trạng thái hoặc cung cấp phụ thuộc mà test cần. Tài nguyên kiểm thử là đối tượng được fixture tạo, cấu hình, cấp phát hoặc quản lý trong quá trình thực thi. Ví dụ, fixture `test_database` có thể khởi động một database container; tài nguyên là container, database, schema và dữ liệu bên trong.

Một fixture có thể quản lý một hoặc nhiều tài nguyên:

- Dữ liệu trong bộ nhớ như object, collection hoặc cấu hình.
- Tệp tạm, thư mục làm việc, socket hoặc tiến trình con.
- Database, schema, transaction hoặc connection pool.
- Container, service sandbox, queue, cache hoặc object storage.
- Tài khoản thử nghiệm, tenant, mailbox, thiết bị hoặc license.
- Môi trường tích hợp gồm nhiều dịch vụ có quan hệ phụ thuộc.

Fixture thường có ba trách nhiệm: **setup** để tạo điều kiện đầu vào, **expose** để cung cấp tài nguyên cho test và **teardown** để giải phóng hoặc khôi phục trạng thái. Một fixture cũng có thể xác minh readiness trước khi trả tài nguyên cho test. Nếu setup không hoàn tất, test không nên tiếp tục như thể điều kiện đã sẵn sàng.

### 1.1. Phân biệt dữ liệu, fixture và tài nguyên dùng chung

| Thành phần | Ví dụ | Quyết định thiết kế chính |
|---|---|---|
| Fixture | Hàm hoặc extension tạo khách hàng thử nghiệm | Scope, dependency, setup và teardown |
| Test data | Khách hàng, đơn hàng, danh mục sản phẩm | Quyền sở hữu, trạng thái và cách tái tạo |
| Tài nguyên | Database container, browser, mailbox | Cấp phát, cô lập, chia sẻ và cleanup |
| Môi trường | Stack gồm API, database, cache và broker | Phiên bản, readiness, vòng đời và chi phí provision |

Một fixture có scope rộng không có nghĩa dữ liệu mà nó cung cấp cũng phải dùng chung. Ví dụ, database container có thể được dùng chung trong một worker, nhưng mỗi test vẫn tạo transaction hoặc schema riêng. Ngược lại, một fixture function-scoped có thể trả về client kết nối đến dịch vụ dùng chung. Cần phân biệt vòng đời của fixture với phạm vi trạng thái mà fixture quản lý.

## 2. Các mức cô lập thường dùng

Mức cô lập mô tả phạm vi mà test có thể thay đổi tài nguyên mà không ảnh hưởng test khác. Mức cô lập càng hẹp thường giúp test độc lập hơn, nhưng có thể làm tăng chi phí setup và thời gian chạy.

| Mức cô lập | Phạm vi | Ưu điểm | Chi phí hoặc rủi ro |
|---|---|---|---|
| Per-test | Mỗi test có tài nguyên riêng | Cô lập cao, dễ chạy song song và tái lập | Setup/teardown lặp lại, tốn CPU, RAM hoặc quota |
| Per-class/suite | Một nhóm test dùng chung tài nguyên | Giảm chi phí khởi tạo cho nhóm liên quan | Test trong nhóm có thể phụ thuộc trạng thái hoặc thứ tự |
| Per-worker | Mỗi worker có một bộ tài nguyên | Chia sẻ trong worker, tách giữa các worker | Test đồng thời trong cùng worker vẫn có thể tranh chấp |
| Per-run | Một test run dùng chung tài nguyên | Khởi tạo ít lần, dễ gom log và quản lý vòng đời | Phạm vi ảnh hưởng lớn nếu test làm hỏng trạng thái |
| Per-environment | Nhiều test run dùng chung môi trường lâu dài | Chi phí provision thấp, gần với môi trường tích hợp thật | Drift, dữ liệu tồn dư và xung đột giữa các run |

Không có một mức cô lập phù hợp cho mọi loại tài nguyên. Một image container bất biến có thể dùng chung an toàn; database có dữ liệu mutable cần mức cô lập cao hơn. Browser binary có thể được cache trên runner, nhưng browser profile và session thường nên tách theo test hoặc worker.

## 3. Đánh giá chi phí khởi tạo và rủi ro chia sẻ

Trước khi chọn scope, hãy ước lượng cả chi phí trực tiếp và chi phí do trạng thái dùng chung gây ra.

**Chi phí khởi tạo** có thể gồm thời gian tạo, tải image, cài dependency, seed dữ liệu, cấp tài khoản, chờ readiness, dung lượng lưu trữ và quota của dịch vụ. **Chi phí chia sẻ** có thể gồm lock, thời gian chờ, reset trạng thái, điều tra lỗi do nhiễm chéo, retry, cleanup phức tạp và thời gian suite phải chạy tuần tự.

Một cách so sánh đơn giản cho `N` test:

```text
Chi phí tạo riêng ≈ N × (setup + teardown)

Chi phí dùng chung ≈ setup một lần
                  + chi phí reset giữa test
                  + thời gian chờ tranh chấp
                  + chi phí xử lý trạng thái nhiễm chéo
```

Đây là mô hình ước lượng, không phải công thức đo chính xác. Nếu tài nguyên dùng chung không thể reset đáng tin cậy, chi phí điều tra và retry có thể lớn hơn phần thời gian tiết kiệm được khi khởi tạo.

### 3.1. Những câu hỏi cần trả lời

1. Tài nguyên mất bao lâu để tạo và có thể cache hoặc snapshot không?
2. Test có thay đổi trạng thái tài nguyên hay chỉ đọc?
3. Có thể khôi phục trạng thái ban đầu bằng transaction, snapshot, reset API hoặc fixture không?
4. Hai test có thể sử dụng tài nguyên đồng thời mà không tranh chấp không?
5. Khi test fail hoặc worker bị kill, ai chịu trách nhiệm thu hồi tài nguyên?
6. Tài nguyên có quota, license, chi phí theo request hoặc giới hạn số phiên không?
7. Nếu dùng chung, một test lỗi có thể làm hỏng bao nhiêu test khác?

Nếu trạng thái chỉ đọc, bất biến và được bảo vệ, chia sẻ thường tiết kiệm mà vẫn an toàn. Nếu trạng thái mutable và test thay đổi nó theo cách không thể đảo ngược, ưu tiên cô lập hoặc cấp bản sao riêng. Nếu tài nguyên đắt và không thể nhân bản, cân nhắc pool có lease hoặc cơ chế điều phối quyền truy cập.

## 4. Chọn scope fixture phù hợp

Scope quyết định fixture được tạo và hủy khi nào. Chọn scope hẹp nhất đáp ứng yêu cầu hiệu năng và kiến trúc test. Chỉ mở rộng scope khi đã xác định rõ dữ liệu nào được chia sẻ và cơ chế nào bảo vệ trạng thái.

### 4.1. Function-scoped fixture

Function scope tạo fixture cho mỗi test case. Phù hợp với dữ liệu mutable, trạng thái nghiệp vụ cần khởi tạo sạch hoặc tài nguyên rẻ để tạo.

Ví dụ pytest:

```python
import pytest

@pytest.fixture
def pending_order(api_client, test_customer):
    order = api_client.create_order(
        customer_id=test_customer.id,
        status="PENDING",
    )
    yield order
    api_client.delete_order_if_owned(order.id)

def test_order_can_be_cancelled(api_client, pending_order):
    result = api_client.cancel_order(pending_order.id)
    assert result.status == "CANCELLED"

def test_order_can_be_paid(api_client, pending_order):
    result = api_client.pay_order(pending_order.id)
    assert result.status == "PAID"
```

Mỗi test nhận một đơn hàng riêng. Test hủy đơn không thể làm thay đổi đơn hàng mà test thanh toán đang dùng. Đây là lựa chọn phù hợp khi trạng thái đơn hàng bị chuyển đổi trong quá trình kiểm tra.

### 4.2. Session hoặc worker-scoped fixture

Scope rộng hơn phù hợp với tài nguyên tốn thời gian khởi tạo nhưng có thể được chia sẻ an toàn. Ví dụ, một database container được tạo một lần cho mỗi worker, sau đó test tạo schema hoặc transaction riêng.

```python
import pytest

@pytest.fixture(scope="session")
def database_container():
    container = start_pinned_database_image()
    wait_until_database_ready(container)
    yield container
    container.stop()

@pytest.fixture
def database_connection(database_container):
    connection = connect_to_database(database_container.endpoint)
    try:
        yield connection
    finally:
        connection.close()
```

Các hàm `start_pinned_database_image`, `wait_until_database_ready` và `connect_to_database` là placeholder cho cơ chế của dự án. Container được chia sẻ trong phạm vi session của tiến trình; mỗi test vẫn nhận connection riêng. Nếu nhiều worker chạy ở các tiến trình khác nhau, cần xác minh framework tạo một container cho mỗi worker hay một container chung, rồi thiết kế schema/namespace tương ứng.

### 4.3. Module hoặc suite scope

Scope này có thể phù hợp với một nhóm test cùng xác minh một hợp đồng hoặc một trạng thái nền tốn kém để tạo. Ví dụ, một bộ dữ liệu danh mục lớn được seed một lần và chỉ đọc trong suite. Nếu một test cần cập nhật danh mục, hãy cấp bản sao hoặc tách test đó khỏi fixture dùng chung.

Tránh dùng suite scope chỉ vì tạo dữ liệu một lần nhanh hơn. Nếu test A thay đổi dữ liệu mà test B cần ở trạng thái ban đầu, suite đã có dependency ngầm. Cần reset giữa các test hoặc chuyển dữ liệu mutable sang scope hẹp hơn.

## 5. Chia sẻ tài nguyên bất biến, cô lập trạng thái có thể thay đổi

Một nguyên tắc thực tế là chia sẻ phần tốn kém và bất biến, còn cô lập phần mang trạng thái mutable. Cách làm này thường giảm chi phí mà không tạo ra quá nhiều phụ thuộc.

Ví dụ:

- Chia sẻ image container đã pin, nhưng tạo container hoặc namespace riêng nếu test thay đổi cấu hình hệ thống.
- Chia sẻ database engine, nhưng dùng schema/database riêng cho worker hoặc transaction riêng cho test.
- Chia sẻ seed danh mục chỉ đọc, nhưng tạo khách hàng, đơn hàng và phiên đăng nhập riêng.
- Chia sẻ browser binary, nhưng tạo browser context hoặc profile riêng cho test.
- Chia sẻ service mock bất biến, nhưng tạo state store hoặc scenario riêng cho mỗi test.
- Chia sẻ bộ cài dependency đã cache, nhưng chạy test trong workspace riêng nếu test có thể ghi file.

Không nên coi một tài nguyên là bất biến chỉ vì test hiện tại không có ý định sửa nó. Cần dùng quyền, API hoặc cấu trúc lưu trữ để ngăn thay đổi ngoài ý muốn. Nếu không thể bảo vệ, hãy xem nó là mutable và thiết kế mức cô lập tương ứng.

## 6. Các kỹ thuật giảm chi phí mà vẫn giữ cô lập

### 6.1. Cache artifact bất biến

Cache image, package, browser binary hoặc dependency có thể giảm thời gian tải và cài đặt. Cache nên được khóa theo phiên bản hoặc checksum của nội dung. Không dùng cache mutable làm nguồn trạng thái nghiệp vụ giữa các test.

Cache key nên bao gồm các yếu tố làm thay đổi nội dung, ví dụ OS/architecture, runtime version, lockfile hash hoặc image digest. Khi key thay đổi, tạo cache mới. Nếu cache bị lỗi hoặc thiếu file, pipeline cần có cách tải lại từ nguồn tin cậy.

### 6.2. Dùng snapshot hoặc clone nhanh

Snapshot database hoặc clone volume có thể giảm thời gian tạo dữ liệu lớn. Cần xác định snapshot được tạo sau migration nào, có dữ liệu nào, engine version nào và có thể khôi phục đồng thời hay không. Mỗi worker nên có clone riêng nếu cần ghi.

Snapshot không thay thế việc xác minh readiness. Sau khi restore, kiểm tra schema, quyền, sequence, connection và các dịch vụ liên quan. Nếu snapshot chứa trạng thái không còn hợp lệ, tốc độ khởi tạo nhanh cũng không giúp test đáng tin cậy.

### 6.3. Dùng transaction rollback khi phù hợp

Transaction rollback giúp tạo và hủy thay đổi database nhanh chóng. Một fixture có thể mở transaction trước test rồi rollback sau test. Tuy nhiên, kỹ thuật này chỉ hiệu quả khi mọi thao tác cần kiểm tra nằm trong transaction đó và không tạo side effect ngoài transaction.

Transaction rollback có thể không phù hợp khi:

- Ứng dụng dùng connection hoặc transaction khác với test harness.
- Test cần kiểm tra commit, isolation level hoặc concurrency thực tế.
- Dữ liệu được ghi qua service khác hoặc message broker.
- Sequence, large object hoặc thao tác đặc thù không được rollback như kỳ vọng.
- Test chạy nhiều transaction hoặc worker đồng thời trên cùng dữ liệu.

Không dùng rollback để che giấu lỗi quản lý dữ liệu. Với test tích hợp xuyên service, cần dùng namespace hoặc dữ liệu riêng và cleanup có kiểm soát.

### 6.4. Dùng pool và lease cho tài nguyên đắt

Một số tài nguyên có chi phí cao hoặc số lượng giới hạn, như thiết bị thật, browser farm, tài khoản sandbox hoặc môi trường thiết bị di động. Có thể cấp phát từ pool thay vì tạo mới cho từng test.

Pool cần có:

- Cơ chế acquire/release rõ ràng.
- Lease hoặc timeout để tài nguyên không bị giữ mãi khi worker chết.
- Kiểm tra trạng thái trước khi cấp phát.
- Reset hoặc tái tạo tài nguyên sau test.
- Owner/run ID để truy vết người đang sử dụng.
- Cơ chế loại bỏ tài nguyên hỏng khỏi pool.

Nếu không thể reset tài nguyên về trạng thái sạch, không nên trả nó về pool như thể vẫn sẵn sàng. Hãy đánh dấu cần tái tạo hoặc kiểm tra thủ công theo quy trình.

### 6.5. Dùng service virtualization

Service virtualization có thể mô phỏng dịch vụ bên ngoài có chi phí cao hoặc khó kiểm soát. Mỗi test hoặc suite cần scenario/state riêng để response của test này không ảnh hưởng test khác. Giữ một số contract/integration test với sandbox hoặc dịch vụ thật để xác minh mô phỏng không lệch hợp đồng.

## 7. Quản lý dependency giữa fixture

Fixture có thể phụ thuộc vào fixture khác. Ví dụ, fixture đơn hàng cần khách hàng; fixture phiên đăng nhập cần tài khoản; fixture API client cần cấu hình endpoint và token. Đồ thị phụ thuộc cần rõ ràng và không có chu trình.

```mermaid
flowchart TD
    A[Environment session fixture] --> B[Database engine]
    A --> C[API service]
    B --> D[Worker schema]
    D --> E[Test customer fixture]
    E --> F[Per-test pending order]
    C --> G[API client]
    G --> H[Test assertions]
    F --> H
```

Sơ đồ minh họa các lớp tài nguyên. Environment và database engine có thể được khởi tạo ở scope rộng; schema thuộc worker; khách hàng và đơn hàng có scope hẹp. Khi một fixture thất bại, chỉ các test phụ thuộc vào nó bị chặn. Các test độc lập vẫn có thể tiếp tục nếu môi trường chung còn sẵn sàng.

### 7.1. Giữ fixture nhỏ và có trách nhiệm rõ

Một fixture nên có một trách nhiệm dễ hiểu. Fixture `full_application_state` tạo cả tài khoản, đơn hàng, thanh toán, email và dữ liệu báo cáo có thể tiện cho một test, nhưng khó biết thành phần nào gây lỗi setup và khó tái sử dụng. Tách fixture theo thực thể hoặc năng lực, rồi kết hợp ở test cần.

### 7.2. Tránh phụ thuộc vào thứ tự teardown

Nếu fixture B phụ thuộc fixture A, framework thường teardown theo thứ tự ngược với setup. Dù vậy, không nên để teardown của fixture này xóa tài nguyên mà fixture khác vẫn cần. Xác định quyền sở hữu và vòng đời rõ ràng; dùng finalizer hoặc context manager để cleanup đúng tài nguyên đã tạo.

## 8. Cân bằng mức cô lập với chạy song song

Chạy song song làm tăng nhu cầu về tài nguyên và làm lộ các trạng thái dùng chung. Nếu mọi worker dùng chung một database schema hoặc một browser profile, lỗi có thể chỉ xuất hiện khi thời điểm truy cập trùng nhau.

Các lựa chọn thường gặp:

| Tài nguyên | Cách chia sẻ tiết kiệm | Cách cô lập khi có ghi |
|---|---|---|
| Database engine | Một container cho mỗi worker hoặc run | Schema/database riêng, transaction hoặc fixture riêng |
| Browser | Cache binary và driver | Browser context/profile riêng theo test |
| Cache | Một server dùng chung | Prefix/key namespace theo run hoặc worker |
| Message broker | Một broker dùng chung | Topic, queue hoặc consumer group riêng |
| Object storage | Một endpoint dùng chung | Bucket hoặc prefix riêng theo run/worker |
| Tài khoản sandbox | Pool tài khoản có giới hạn | Lease độc quyền và reset trước khi trả về |
| File system | Cache dependency dùng chung chỉ đọc | Workspace và thư mục tạm riêng |

Nếu một tài nguyên không thể cô lập hoàn toàn, dùng lock có phạm vi cụ thể và timeout. Ghi lại thời gian chờ lock để biết liệu pool hoặc tài nguyên dùng chung đang trở thành nút thắt. Lock chỉ giải quyết tranh chấp truy cập; nó không đảm bảo dữ liệu đã được reset đúng trạng thái.

### 8.1. Xác định concurrency an toàn

Số worker tối đa không chỉ phụ thuộc CPU. Cần tính khả năng cấp database connection, memory, browser session, quota sandbox và dung lượng storage. Tăng worker khi fixture hoặc service chưa đủ sức chịu tải có thể làm suite chậm hơn do contention và retry.

Đo thời gian setup, thời gian chờ tài nguyên, thời gian thực thi và cleanup riêng biệt. Nếu setup chiếm phần lớn thời gian, tối ưu cache hoặc snapshot. Nếu thời gian chờ lock cao, tăng pool hoặc cải thiện mức cô lập. Nếu lỗi tăng khi concurrency tăng, điều tra trạng thái dùng chung trước khi tăng thêm worker.

## 9. Xử lý lỗi setup và teardown

Fixture có thể thất bại trước khi test chạy hoặc teardown có thể thất bại sau khi assertion hoàn tất. Cần phân biệt các trường hợp để báo cáo đúng.

- **Setup failure:** không tạo được điều kiện đầu vào; test thường chưa có kết quả chức năng và cần được ghi nhận là lỗi setup/blocked theo quy ước.
- **Test failure:** fixture đã sẵn sàng, test thực thi và assertion không đạt.
- **Teardown failure:** test có thể đã pass hoặc fail, nhưng việc giải phóng tài nguyên không hoàn tất. Cần giữ kết quả test và ghi riêng lỗi cleanup.
- **Resource leak:** tài nguyên tạm còn tồn tại sau khi run kết thúc, thường do tiến trình bị dừng hoặc cleanup không có quyền.

Teardown không nên che lấp exception gốc của test. Ghi nhận cả lỗi assertion và lỗi cleanup nếu cùng xảy ra. Nếu cần giữ tài nguyên để điều tra, đánh dấu trạng thái giữ lại có chủ đích và đặt thời hạn thu hồi.

### 9.1. Cleanup có thể chạy nhiều lần

Cleanup nên idempotent. Nếu tài nguyên đã bị xóa, thao tác cleanup cần kết thúc an toàn theo hợp đồng. Nếu resource ID không tồn tại hoặc quyền sở hữu không khớp, không xóa tài nguyên khác để cố hoàn thành.

### 9.2. Thu hồi tài nguyên khi worker bị dừng

Không thể đảm bảo teardown chạy trong mọi tình huống. Dùng TTL, lease, owner tag và janitor để thu hồi tài nguyên hết hạn. Tác vụ janitor cần xác minh môi trường, owner và thời gian hết hạn trước khi xóa. Giữ lại log và metadata để truy vết tài nguyên bị bỏ lại.

## 10. Ví dụ lựa chọn scope cho một test suite

Giả sử suite kiểm thử một hệ thống đặt hàng gồm API, PostgreSQL, Redis và một browser automation. Database container mất khoảng một phút để khởi động; seed danh mục mất thêm hai mươi giây; tạo khách hàng và đơn hàng qua API chỉ mất vài trăm millisecond. Một thiết kế cân bằng có thể là:

| Thành phần | Scope đề xuất | Lý do |
|---|---|---|
| Database image và binary | Cache theo digest | Tải một lần, nội dung bất biến |
| Database container | Per-worker hoặc per-run | Chi phí khởi tạo cao; worker có schema riêng |
| Seed danh mục | Per-run, chỉ đọc | Dùng chung an toàn nếu không bị sửa |
| Schema/namespace | Per-worker | Cô lập thao tác ghi giữa worker |
| Khách hàng | Per-test | Trạng thái có thể bị cập nhật bởi test |
| Đơn hàng | Per-test | Thanh toán/hủy làm thay đổi trạng thái |
| Redis server | Per-worker hoặc per-run | Chia sẻ server nhưng tách key namespace |
| Browser binary | Cache theo phiên bản | Không chứa trạng thái phiên |
| Browser context | Per-test | Cookie, local storage và session cần sạch |

Thiết kế này tiết kiệm chi phí khởi động database và seed, đồng thời giữ dữ liệu nghiệp vụ riêng cho từng test. Nếu database container dùng chung cho nhiều worker, cần xác minh schema isolation, connection pool và cleanup không tác động schema khác. Nếu việc tạo schema quá tốn kém, có thể cân nhắc transaction hoặc database clone nhanh, nhưng phải kiểm tra các giới hạn của kỹ thuật đó.

## 11. Đo lường và tối ưu chi phí fixture

Không nên tối ưu dựa trên cảm giác. Thu thập số liệu để xác định fixture nào thực sự làm chậm suite hoặc tạo rủi ro.

Các chỉ số hữu ích:

- Thời gian setup và teardown trung vị, p95 theo fixture.
- Tỷ lệ test bị chặn do fixture hoặc tài nguyên không sẵn sàng.
- Thời gian chờ acquire lock hoặc pool resource.
- Tỷ lệ lỗi khi chạy song song so với tuần tự.
- Số tài nguyên bị rò rỉ hoặc phải cleanup thủ công.
- Chi phí CPU, RAM, storage và quota theo test run.
- Tỷ lệ cache hit/miss và thời gian khôi phục snapshot.
- Số lần retry phát sinh do dữ liệu dùng chung hoặc setup không ổn định.

Ưu tiên tối ưu fixture có tổng chi phí cao và ảnh hưởng nhiều test. Có thể cache image hoặc dependency, seed một lần cho dữ liệu chỉ đọc, dùng snapshot để khởi tạo nhanh, hoặc chuyển tài nguyên độc quyền sang pool. Sau mỗi thay đổi, xác minh tính độc lập của test bằng chạy riêng, random order và parallel run.

Không đánh đổi khả năng tái lập để giảm vài giây setup. Một fixture nhanh nhưng làm nhiều test phụ thuộc trạng thái sẽ tạo chi phí điều tra lớn hơn trong dài hạn.

## 12. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng session scope cho dữ liệu mutable | Trạng thái rò rỉ giữa test | Dùng scope hẹp hoặc cấp dữ liệu riêng |
| Tạo lại toàn bộ môi trường cho từng test dù không cần | Suite chậm và tốn tài nguyên | Chia sẻ phần bất biến, cô lập phần mutable |
| Chia sẻ browser profile hoặc session | Cookie và trạng thái đăng nhập ảnh hưởng test khác | Dùng context/profile riêng theo test hoặc worker |
| Dùng chung database schema khi chạy song song | Xung đột dữ liệu, deadlock và kết quả không ổn định | Schema riêng, transaction hoặc dữ liệu per-test |
| Dùng transaction rollback cho side effect ngoài database | Message hoặc request bên ngoài vẫn tồn tại sau rollback | Dùng sandbox, namespace và cleanup riêng cho side effect |
| Cache dữ liệu mutable không có version | Test nhận trạng thái cũ hoặc sai | Cache artifact bất biến và khóa theo version/digest |
| Pool resource không có lease hoặc reset | Tài nguyên bị giữ mãi hoặc mang trạng thái cũ | Lease timeout, health check và reset trước khi trả pool |
| Teardown che mất lỗi gốc | Khó xác định nguyên nhân test fail | Ghi riêng lỗi test và lỗi cleanup |
| Dựa hoàn toàn vào teardown để thu hồi | Resource leak khi runner bị kill | TTL, owner tag và janitor có xác minh |
| Tăng concurrency mà không đo quota | Contention, timeout và retry tăng | Đo capacity và đặt giới hạn worker phù hợp |

## 13. Checklist cân bằng chi phí và mức cô lập

- [ ] Đã phân biệt fixture, dữ liệu và tài nguyên mà fixture quản lý.
- [ ] Đã xác định owner, trạng thái mutable/immutable và vòng đời của từng tài nguyên.
- [ ] Đã chọn scope per-test, suite, worker, run hoặc environment có lý do rõ ràng.
- [ ] Phần bất biến được cache hoặc chia sẻ an toàn theo version/digest.
- [ ] Dữ liệu mutable được cô lập hoặc bảo vệ bằng cơ chế đồng bộ phù hợp.
- [ ] Fixture có setup, readiness, expose và teardown rõ ràng.
- [ ] Dependency giữa fixture không có chu trình và không tạo thứ tự ngầm.
- [ ] Transaction rollback chỉ được dùng khi mọi thay đổi cần hoàn tác nằm trong transaction.
- [ ] Snapshot/clone có version, trạng thái schema và quy trình xác minh.
- [ ] Pool resource có lease, timeout, health check và reset.
- [ ] Cleanup idempotent và chỉ xóa tài nguyên do fixture sở hữu.
- [ ] Có TTL/janitor cho trường hợp worker bị dừng đột ngột.
- [ ] Đã đo setup, teardown, contention, retry và resource leak.
- [ ] Đã kiểm tra suite chạy riêng, random order và parallel sau khi tối ưu.
- [ ] Báo cáo phân biệt setup failure, test failure và teardown failure.

Cân bằng chi phí khởi tạo với mức độ cô lập bằng cách chia sẻ những thành phần bất biến, tốn kém và có thể bảo vệ; đồng thời cấp riêng hoặc reset có kiểm soát cho trạng thái mutable. Khi scope, quyền sở hữu, dependency và cleanup được thiết kế rõ ràng, fixture giúp suite chạy nhanh hơn mà vẫn giữ được tính độc lập, khả năng tái lập và độ tin cậy trong CI/CD.
