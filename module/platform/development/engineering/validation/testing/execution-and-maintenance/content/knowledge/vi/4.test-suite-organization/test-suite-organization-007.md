# Nhận diện dependency giữa test và tránh chuỗi thứ tự ngầm

Một test suite có thể chứa hàng trăm hoặc hàng nghìn test case. Nếu test này vô tình tạo dữ liệu cho test khác, test sau chỉ chạy được khi test trước đã chạy thành công, hoặc kết quả phụ thuộc vào thứ tự file mà runner chọn, suite sẽ trở nên khó tái lập. Chạy tuần tự có thể cho kết quả xanh, nhưng chạy song song, chạy riêng một test hoặc đổi thứ tự có thể làm nhiều test thất bại.

Để suite ổn định, nhóm cần nhận diện rõ **dependency thực sự giữa các test**, loại bỏ những phụ thuộc không cần thiết và khai báo tường minh các phụ thuộc không thể loại bỏ. Mục tiêu là để mỗi test có thể chạy trong điều kiện đã biết, tạo và quản lý dữ liệu của chính nó, đồng thời cho phép runner chọn thứ tự thực thi phù hợp mà không làm thay đổi ý nghĩa kết quả.

## 1. Phân biệt thứ tự bước và dependency giữa test

Trong một test case, các bước thường có thứ tự nghiệp vụ tự nhiên. Ví dụ, để xác minh thanh toán, kịch bản có thể cần tạo giỏ hàng, xác nhận địa chỉ, chọn phương thức thanh toán rồi gửi yêu cầu thanh toán. Các bước này thuộc cùng một hành trình cần được kiểm tra và có thể phụ thuộc kết quả của bước trước.

Dependency giữa hai test case là quan hệ khác. Test B chỉ có thể thực thi hoặc đưa ra kết luận nếu một điều kiện do test A tạo ra đã tồn tại. Ví dụ, `test_checkout` chỉ chạy được sau `test_create_order` vì test checkout sử dụng ID đơn hàng được test create order tạo ra. Đây là phụ thuộc ở cấp test case.

Không phải mọi thứ tự chạy đều là dependency. Hai test có thể thường xuyên chạy theo thứ tự A rồi B do thứ tự khai báo trong file, thứ tự sắp xếp tên, cấu hình runner hoặc lịch sử thực thi. Nếu B không cần đầu ra của A và tự chuẩn bị được điều kiện đầu vào, thứ tự đó chỉ là tình cờ. Khi một test dựa vào tình cờ này, suite có **thứ tự ngầm (implicit ordering)**.

| Khái niệm | Dấu hiệu | Cách tổ chức phù hợp |
|---|---|---|
| Thứ tự bước trong một test | Bước sau sử dụng kết quả của bước trước trong cùng một kịch bản | Giữ các bước trong cùng test hoặc cùng scenario |
| Dependency dữ liệu giữa hai test | Test sau sử dụng dữ liệu chỉ test trước tạo ra | Ưu tiên fixture hoặc bước chuẩn bị dữ liệu độc lập cho từng test |
| Dependency môi trường | Nhiều test cần cùng dịch vụ, cấu hình hoặc tài nguyên bên ngoài | Khai báo điều kiện môi trường ở cấp suite/pipeline và kiểm tra readiness |
| Ràng buộc tài nguyên | Hai test không thể đồng thời sử dụng cùng thiết bị, tài khoản hoặc dữ liệu độc quyền | Dùng phân vùng tài nguyên, lock hoặc lịch chạy có kiểm soát |
| Thứ tự ngầm | Test chỉ chạy được khi một test khác đã tình cờ chạy trước | Loại bỏ trạng thái dùng chung hoặc khai báo dependency thật sự nếu không thể loại bỏ |

Một test suite tốt không nhất thiết không có dependency. Nó cần phân biệt dependency nghiệp vụ có chủ đích với phụ thuộc do cách viết test hoặc cách quản lý dữ liệu tạo ra.

## 2. Các nguồn tạo dependency và thứ tự ngầm

Dependency thường xuất hiện dần trong quá trình phát triển suite. Một test ban đầu tự chuẩn bị dữ liệu, sau đó được tối ưu bằng cách tái sử dụng dữ liệu của test khác. Cách làm có vẻ tiết kiệm thời gian nhưng khiến kết quả của test này trở thành điều kiện ẩn của test khác.

### 2.1. Dùng chung dữ liệu có thể thay đổi

Ví dụ, test tạo khách hàng `customer-01`, test cập nhật hồ sơ sửa địa chỉ của khách hàng đó, còn test thanh toán giả định địa chỉ vẫn giữ nguyên. Khi chạy theo một thứ tự cụ thể, cả suite có thể pass. Khi chạy riêng test thanh toán sau khi test cập nhật hồ sơ đã chạy, dữ liệu không còn như kỳ vọng.

Các nguồn dữ liệu dùng chung thường gặp gồm:

- Bản ghi trong database được tạo hoặc cập nhật bởi test khác.
- Tài khoản, giỏ hàng, đơn hàng hoặc mã giảm giá dùng chung giữa nhiều lần chạy.
- File, thư mục tạm, cache, queue hoặc bucket lưu trữ có tên cố định.
- Biến toàn cục, singleton, static state hoặc object fixture có phạm vi quá rộng.
- Cookie, session, local storage hoặc trạng thái đăng nhập được giữ lại giữa các test.

### 2.2. Dựa vào thứ tự khai báo hoặc thứ tự runner

Một số test framework cho phép runner sắp xếp theo tên, thứ tự thu thập test, plugin hoặc cấu hình tùy chỉnh. Thứ tự đó có thể thay đổi khi thêm file, đổi phiên bản công cụ, chia shard hoặc bật chạy song song. Không nên xem thứ tự hiện tại của runner là một hợp đồng dependency nếu nó chưa được khai báo và kiểm soát.

### 2.3. Phụ thuộc vào kết quả của lần chạy trước

Test có thể để lại dữ liệu, cờ cấu hình, queue message hoặc file rồi lần chạy tiếp theo vô tình sử dụng lại. Một test chỉ pass sau khi suite chạy lần thứ hai có thể đang dựa vào dữ liệu còn sót lại từ lần đầu. Đây là dấu hiệu cần kiểm tra setup và cleanup.

### 2.4. Dùng chung tài khoản hoặc tài nguyên độc quyền

Hai test cùng đăng nhập một tài khoản rồi thay đổi mật khẩu, giỏ hàng hoặc quyền truy cập có thể ảnh hưởng lẫn nhau. Tương tự, hai test cùng sử dụng một thiết bị, một mailbox hoặc một slot môi trường có thể tranh chấp tài nguyên. Đây có thể là ràng buộc đồng thời chứ không phải dependency dữ liệu trực tiếp, nhưng nếu không được quản lý rõ ràng, nó vẫn tạo ra kết quả không ổn định.

### 2.5. Setup hoặc teardown có tác dụng phụ

Hook khởi tạo ở cấp module hoặc session có thể tạo một trạng thái dùng chung mà test không tự nhận biết. Teardown của một test cũng có thể xóa dữ liệu mà test khác đang cần. Cần xác định phạm vi sống của fixture, thời điểm chạy hook và quyền sở hữu dữ liệu để tránh tác dụng phụ xuyên test.

## 3. Lập bản đồ dependency

Trước khi thay đổi suite, hãy xác định các quan hệ cần thiết để thực thi từng test. Có thể bắt đầu từ các câu hỏi sau:

1. Test cần dữ liệu hoặc trạng thái nào trước khi bắt đầu?
2. Điều kiện đó được tạo bởi fixture, setup chung, hệ thống bên ngoài hay một test case khác?
3. Test có tự tạo được dữ liệu cần thiết thông qua API, factory, fixture hoặc bước chuẩn bị chuyên dụng không?
4. Test có thay đổi dữ liệu mà test khác sử dụng không?
5. Có test nào chỉ pass khi chạy sau một test cụ thể hoặc sau toàn bộ suite không?
6. Hai test có tranh chấp tài nguyên hoặc thay đổi cùng một trạng thái dùng chung không?
7. Nếu test tiền điều kiện thất bại, những test nào thực sự không thể tiếp tục?

Biểu diễn dependency bằng đồ thị có hướng. Một cạnh `A → B` nghĩa là A cung cấp một điều kiện thực sự cần thiết trước khi B chạy. Nút có thể đại diện cho test, fixture, bước chuẩn bị môi trường hoặc tác vụ tạo dữ liệu; nên chọn một mức biểu diễn nhất quán để người vận hành hiểu được.

Ví dụ một suite kiểm thử luồng mua hàng:

```mermaid
flowchart TD
    E[Environment ready] --> A[Seed danh mục dùng chung]
    A --> B[Test xem danh mục]
    A --> C[Test tìm kiếm sản phẩm]
    D[Fixture tạo khách hàng riêng] --> F[Test cập nhật hồ sơ]
    G[Fixture tạo đơn hàng riêng] --> H[Test thanh toán]
    G --> I[Test hủy đơn]
```

Trong sơ đồ, `Test xem danh mục` và `Test tìm kiếm sản phẩm` cùng cần dữ liệu danh mục nền, nhưng không cần chạy theo thứ tự với nhau. `Test thanh toán` và `Test hủy đơn` có thể dùng chung một loại fixture tạo đơn hàng, nhưng mỗi test nên nhận một đơn hàng riêng. Nếu `Test hủy đơn` sử dụng đúng đơn hàng do `Test thanh toán` tạo ra, hai test đã có dependency dữ liệu và cần được xem xét tách hoặc khai báo rõ.

### 3.1. Dùng ma trận để rà soát

Với suite nhỏ, ma trận dependency giúp phát hiện quan hệ ẩn nhanh hơn một sơ đồ lớn. Ví dụ:

| Test | Điều kiện đầu vào | Nguồn hiện tại | Có phụ thuộc test khác? | Hướng xử lý |
|---|---|---|---|---|
| `TC-CATALOG-01` | Danh mục có sản phẩm đang bán | Seed dữ liệu chung | Không, nếu seed là tác vụ chuẩn bị riêng | Giữ dependency ở cấp môi trường/fixture |
| `TC-SEARCH-02` | Danh mục có sản phẩm phù hợp từ khóa | Seed dữ liệu chung | Không, nếu dữ liệu được cố định và không bị test khác sửa | Dùng fixture chung chỉ đọc |
| `TC-PROFILE-03` | Khách hàng đã đăng ký | `TC-REGISTER-01` | Có trong thiết kế hiện tại | Tạo khách hàng riêng qua fixture/API |
| `TC-PAYMENT-04` | Đơn hàng ở trạng thái chờ thanh toán | `TC-CREATE-ORDER-02` | Có trong thiết kế hiện tại | Fixture tạo đơn hàng cho từng test |

Ghi cả dependency đã có và dependency dự kiến sau refactor. Không chỉ ghi tên test tiền nhiệm; hãy mô tả trạng thái hoặc tài nguyên mà test sau cần. Điều này giúp người đọc đánh giá liệu dependency có thể được thay bằng fixture độc lập hay không.

## 4. Loại bỏ dependency không cần thiết

Nguyên tắc ưu tiên là **mỗi test tự chuẩn bị điều kiện đầu vào cần thiết và tự quản lý dữ liệu mà nó sở hữu**. Test nên kiểm tra hành vi của chức năng mục tiêu, không dựa vào việc một test khác đã chạy thành công trước đó.

### 4.1. Tạo dữ liệu bằng fixture hoặc factory

Thay vì để một test tạo đơn hàng cho test khác, tạo fixture hoặc factory có thể cấp một đơn hàng riêng cho từng test. Fixture nên thể hiện rõ dữ liệu được tạo, phạm vi sống và cách dọn dẹp.

Ví dụ với pytest:

```python
import pytest

@pytest.fixture
def pending_order(api_client, test_customer):
    order = api_client.create_order(
        customer_id=test_customer.id,
        status="PENDING",
        items=[{"sku": "SKU-001", "quantity": 1}],
    )
    yield order
    api_client.delete_test_order(order.id)

def test_payment_accepts_valid_order(api_client, pending_order):
    result = api_client.pay_order(pending_order.id, method="CARD")
    assert result.status == "PAID"

def test_cancel_pending_order(api_client, pending_order):
    result = api_client.cancel_order(pending_order.id)
    assert result.status == "CANCELLED"
```

Mỗi test nhận một `pending_order` riêng do fixture tạo. Test thanh toán không cần test hủy đơn chạy trước, và test hủy đơn không cần test thanh toán chạy trước. Fixture `test_customer` cũng cần cấp dữ liệu độc lập hoặc dữ liệu chỉ đọc được quản lý an toàn.

Trong hệ thống khó tạo dữ liệu qua API, có thể dùng factory ở tầng database hoặc fixture file đã được kiểm soát. Cách tạo dữ liệu phải phù hợp với mục tiêu kiểm thử: nếu cần xác minh hành vi giao diện đăng ký, hãy thực hiện đăng ký trong test; nếu chỉ cần một khách hàng đã tồn tại để kiểm tra thanh toán, tạo qua API hỗ trợ hoặc fixture có thể hiệu quả hơn.

### 4.2. Dùng dữ liệu riêng cho từng test hoặc từng worker

Khi chạy song song, mỗi test hoặc worker nên có namespace riêng cho các tài nguyên có thể ghi. Ví dụ, thêm `run_id`, `worker_id` hoặc UUID vào email, tên file, queue, bucket key và dữ liệu database. Tránh dùng ID cố định nếu test có thể chạy đồng thời hoặc chạy lại.

Nếu dữ liệu nền được nhiều test đọc nhưng không thay đổi, có thể seed một lần ở cấp môi trường. Hãy bảo vệ dữ liệu đó khỏi các thao tác ghi ngoài dự kiến hoặc cung cấp bản sao riêng cho test cần thay đổi. Không dùng một fixture session-scoped cho dữ liệu mutable nếu các test có thể làm thay đổi lẫn nhau.

### 4.3. Dọn dẹp có phạm vi và an toàn

Teardown chỉ nên xóa tài nguyên do test hoặc fixture hiện tại tạo ra. Tránh lệnh xóa rộng như xóa toàn bộ bảng hoặc dọn toàn bộ bucket dùng chung khi suite chạy song song. Nên dùng ID sở hữu, transaction rollback nếu phù hợp, namespace riêng hoặc TTL cho tài nguyên thử nghiệm.

Việc dọn dẹp cũng cần có tính idempotent: chạy lại nhiều lần không gây hỏng trạng thái hoặc xóa nhầm dữ liệu của lần chạy khác. Nếu test thất bại giữa chừng, quy trình cleanup vẫn nên có thể hoàn tất hoặc để lại dấu vết đủ để tác vụ dọn dẹp độc lập xử lý.

### 4.4. Tách chuẩn bị môi trường khỏi test case

Các điều kiện dùng chung như tạo schema, nạp danh mục nền, khởi động simulator hoặc kiểm tra dịch vụ nên được quản lý như bước chuẩn bị môi trường hoặc pipeline setup. Test case phụ thuộc vào điều kiện môi trường đã được xác minh, nhưng không cần phụ thuộc vào một test case nghiệp vụ khác.

Nếu dữ liệu nền thay đổi theo từng đợt kiểm thử, hãy phiên bản hóa seed hoặc gắn nó với baseline của lần chạy. Khi setup thất bại, pipeline cần báo điều kiện chưa sẵn sàng và chặn đúng nhóm test phụ thuộc.

## 5. Khi nào cần khai báo dependency tường minh?

Một số quy trình kiểm thử thực sự cần kết quả của bước trước. Ví dụ, kiểm tra luồng nâng cấp cần triển khai phiên bản cũ, tạo dữ liệu trên phiên bản cũ rồi nâng cấp và xác minh dữ liệu sau nâng cấp. Các bước này thuộc một scenario có thứ tự rõ ràng. Một số test tích hợp liên hệ thống cũng cần chuẩn bị tài nguyên qua một tác vụ tiền nhiệm không thể thay bằng fixture đơn giản.

Trong các trường hợp đó, dependency nên được khai báo ở cấp workflow, pipeline hoặc test orchestration với thông tin tối thiểu:

- ID của prerequisite và các test hoặc job phụ thuộc.
- Điều kiện thành công để mở khóa bước tiếp theo.
- Hành vi khi prerequisite fail, timeout hoặc bị hủy.
- Chính sách retry và việc retry có an toàn hay không.
- Tài nguyên hoặc dữ liệu được truyền giữa các bước và chủ sở hữu của chúng.
- Cách lưu bằng chứng và liên kết các lần thực thi.

Không nên dùng một test case thông thường làm công cụ setup cho nhiều test khác chỉ vì nó đã có sẵn. Nếu một tác vụ chỉ tạo dữ liệu hoặc chuẩn bị môi trường, hãy biến nó thành fixture, setup job hoặc seed task có tên và trách nhiệm rõ ràng.

### 5.1. Biểu diễn dependency bằng DAG

Đồ thị dependency cần không có chu trình (DAG — directed acyclic graph). Nếu A cần B, B cần C và C lại cần A, runner không thể tìm ra thứ tự hợp lệ. Chu trình thường chỉ ra thiết kế setup chưa rõ, trách nhiệm bị lẫn hoặc các test đang phụ thuộc vòng vào dữ liệu của nhau.

Ví dụ workflow có prerequisite thực sự:

```yaml
jobs:
  prepare_legacy_data:
    command: "seed-legacy-dataset"

  upgrade_application:
    needs:
      - prepare_legacy_data
    command: "deploy-and-upgrade"

  verify_migrated_data:
    needs:
      - upgrade_application
    command: "run-migration-assertions"

  verify_read_only_catalog:
    needs:
      - prepare_legacy_data
    command: "run-catalog-tests"
```

Đây là ví dụ minh họa cú pháp orchestration; schema thực tế phụ thuộc công cụ CI. `verify_read_only_catalog` chỉ cần dữ liệu legacy đã được chuẩn bị, nên có thể chạy song song với `upgrade_application` nếu cả hai không sửa cùng tài nguyên. `verify_migrated_data` phải chờ nâng cấp hoàn tất.

### 5.2. Quy tắc xử lý khi prerequisite thất bại

Nếu prerequisite không đạt, runner cần giữ trạng thái rõ ràng cho các bước phụ thuộc. Tùy quy ước công cụ, các test hạ nguồn có thể được đánh dấu blocked hoặc skipped do dependency. Không đánh dấu chúng failed nếu chúng chưa thực sự thực thi assertion. Các test không phụ thuộc vẫn có thể tiếp tục nếu môi trường và dữ liệu của chúng độc lập.

Khi prerequisite được khôi phục, chỉ chạy lại các bước bị ảnh hưởng theo baseline phù hợp. Không tự động chạy lại toàn bộ suite nếu thay đổi không tác động đến các test độc lập. Giữ liên kết giữa lần chạy bị chặn và lần chạy sau khi mở khóa để báo cáo có thể truy vết.

## 6. Chọn thứ tự thực thi và mức song song

Khi dependency được mô hình hóa thành DAG, runner có thể dùng thứ tự topo (topological order) để đảm bảo prerequisite hoàn tất trước dependent. Trong các nút không có quan hệ phụ thuộc, runner có thể chọn chạy song song nếu tài nguyên cho phép.

Điều này mang lại hai lợi ích: giữ đúng thứ tự ở nơi thực sự cần và tận dụng song song ở các test độc lập. Tuy nhiên, DAG chỉ mô tả dependency logic; nó không tự giải quyết tranh chấp tài nguyên. Hai test không phụ thuộc dữ liệu vẫn có thể không an toàn khi cùng ghi vào một tài khoản hoặc một thiết bị.

Để chạy song song ổn định:

- Cấp dữ liệu và tài khoản riêng cho mỗi test hoặc worker khi có thể.
- Khai báo tài nguyên độc quyền bằng lock, lease hoặc pool có giới hạn.
- Không dùng biến toàn cục mutable giữa các worker.
- Tách log, file output và thư mục tạm theo Test Run ID hoặc worker ID.
- Đảm bảo cleanup của worker này không xóa tài nguyên worker khác.
- Chỉ giới hạn concurrency ở nhóm test thật sự tranh chấp tài nguyên; không tuần tự hóa cả suite để che giấu dependency chưa được xử lý.

Nếu runner không hỗ trợ dependency giữa test case, nên chuyển quan hệ đó lên cấp job hoặc suite orchestration. Tránh tự viết logic dựa vào thứ tự thu thập test nếu công cụ không bảo đảm hợp đồng đó.

## 7. Phát hiện dependency ẩn bằng kiểm tra có chủ đích

Một suite chạy xanh theo lịch thông thường chưa chứng minh các test độc lập. Cần chủ động thay đổi cách thực thi để tìm các giả định ẩn.

### 7.1. Chạy từng test độc lập

Chọn test quan trọng và chạy riêng trong môi trường sạch. Nếu test chỉ pass sau khi chạy toàn suite, kiểm tra dữ liệu còn sót, fixture phạm vi rộng, biến môi trường hoặc trạng thái session. Chạy riêng giúp phát hiện test đang mượn trạng thái của test khác.

### 7.2. Xáo trộn thứ tự

Chạy suite với thứ tự ngẫu nhiên hoặc thứ tự khác giữa các lần chạy. Ghi seed hoặc thứ tự thực tế để có thể tái lập khi phát hiện lỗi. Nếu test chỉ fail khi một test khác chạy trước, tìm thao tác ghi hoặc cleanup đã thay đổi điều kiện đầu vào.

### 7.3. Chạy song song và chia shard

Chạy test trên nhiều worker hoặc chia suite thành shard. Lỗi chỉ xuất hiện khi song song thường gợi ý tranh chấp dữ liệu, tài nguyên dùng chung, tên định danh cố định hoặc cleanup không có phạm vi. Lỗi khi shard riêng thường gợi ý dependency vào một test nằm ở shard khác hoặc setup chỉ chạy ở một nhóm.

### 7.4. Dùng môi trường và dữ liệu mới

Khởi tạo lại database, cache hoặc namespace test trước một lần chạy kiểm tra. Việc này giúp phân biệt test có thể tự chuẩn bị điều kiện cần với test dựa vào dữ liệu còn lại từ lần trước. Cần thực hiện trong môi trường thử nghiệm an toàn và tuân thủ quy trình bảo vệ dữ liệu.

### 7.5. Phân tích lịch sử thực thi

Theo dõi test thường fail sau một test cụ thể, thời gian chạy bất thường, lỗi chỉ xuất hiện ở một worker hoặc tỷ lệ retry cao. Lịch sử không tự chứng minh quan hệ nhân quả, nhưng giúp khoanh vùng test có khả năng tạo hoặc xóa trạng thái dùng chung.

## 8. Ví dụ refactor một chuỗi test phụ thuộc ngầm

Giả sử suite có ba test:

1. `test_register_customer` tạo khách hàng và lưu ID vào biến toàn cục.
2. `test_update_customer` đọc ID đó rồi đổi địa chỉ.
3. `test_checkout` đọc cùng ID và giả định địa chỉ mặc định chưa thay đổi.

Thiết kế này có chuỗi A → B → C dù ba test đang kiểm tra ba hành vi có thể độc lập. Nếu chạy lại `test_checkout` sau khi B đã chạy, kết quả có thể khác. Nếu chạy song song, biến toàn cục có thể chưa được gán hoặc bị ghi đè.

Cách refactor:

- `test_register_customer` tự tạo khách hàng mới và xác minh hành vi đăng ký.
- `test_update_customer` nhận một khách hàng riêng từ fixture rồi xác minh cập nhật địa chỉ.
- `test_checkout` nhận một khách hàng và giỏ hàng riêng từ fixture rồi xác minh thanh toán.
- Mỗi fixture xóa hoặc vô hiệu hóa đúng dữ liệu do nó tạo ra; tên và ID được tạo duy nhất theo lần chạy.

Sau refactor, ba test không cần biết test kia đã chạy hay chưa. Nếu cần xác minh toàn bộ hành trình đăng ký, cập nhật hồ sơ rồi thanh toán, hãy viết một end-to-end scenario riêng thể hiện rõ chuỗi nghiệp vụ đó. Không dùng ba test độc lập làm các bước ẩn của một scenario tổng hợp.

## 9. Tổ chức dependency trong CI/CD và bảo trì suite

Khi đưa suite vào CI/CD, dependency cần được thể hiện trong cấu hình pipeline hoặc cơ chế fixture của framework. Pipeline nên phân biệt các lớp công việc:

- **Chuẩn bị môi trường:** triển khai đúng artifact, kiểm tra dịch vụ và cấu hình.
- **Chuẩn bị dữ liệu nền:** seed dữ liệu chỉ đọc hoặc tài nguyên dùng chung đã được phiên bản hóa.
- **Test độc lập:** chạy song song theo shard hoặc worker với dữ liệu riêng.
- **Workflow có thứ tự:** chạy các scenario thực sự cần dữ liệu từ bước trước.
- **Thu thập và dọn dẹp:** lưu log, report, bằng chứng; dọn tài nguyên thuộc lần chạy.

Khi sửa suite, cần cập nhật đồ thị dependency, fixture và tài liệu chạy. Nếu một test được tách, gộp hoặc đổi cách tạo dữ liệu, hãy xem lại các dependent. Không để một dependency đã xóa vẫn tồn tại trong cấu hình runner hoặc tài liệu vận hành.

Retry cần được thiết kế cùng dependency. Một test có setup idempotent và dữ liệu riêng thường an toàn hơn khi retry. Nếu retry một job tạo tài nguyên dùng chung nhưng lần trước thất bại giữa chừng, có thể tạo dữ liệu trùng hoặc làm hỏng dependent. Cần xác định cách dọn trạng thái dở dang trước khi retry và lưu từng attempt riêng.

Các chỉ số hữu ích để theo dõi sức khỏe tổ chức suite gồm:

- Số test có dependency trực tiếp vào test case khác.
- Số test chạy độc lập được khi chọn ngẫu nhiên hoặc chạy riêng.
- Tỷ lệ test pass/fail thay đổi khi chạy song song so với chạy tuần tự.
- Số blocker do fixture, dữ liệu hoặc môi trường chưa sẵn sàng.
- Số lần retry, lỗi trùng lặp và thời gian chờ tài nguyên độc quyền.
- Thời gian chạy tổng thể và mức song song thực tế của suite.

Không nên tối ưu thời gian bằng cách xóa dependency hợp lệ hoặc bỏ qua setup cần thiết. Hãy giảm thời gian bằng cách tách các test độc lập, chuẩn bị dữ liệu hiệu quả và chỉ tuần tự hóa phần thật sự cần thứ tự.

## 10. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng test A tạo dữ liệu cho test B | B không thể chạy riêng và phụ thuộc thứ tự | Chuyển thao tác tạo dữ liệu sang fixture hoặc setup task |
| Dựa vào thứ tự file hoặc tên test | Thứ tự thay đổi khi runner, shard hoặc cấu hình đổi | Khai báo dependency thật sự hoặc loại bỏ phụ thuộc |
| Dùng chung tài khoản và dữ liệu mutable | Test ghi đè trạng thái của nhau, nhất là khi chạy song song | Cấp dữ liệu riêng hoặc namespace theo lần chạy |
| Dùng fixture phạm vi rộng cho dữ liệu có thể thay đổi | Trạng thái rò rỉ giữa test | Chọn scope phù hợp và cô lập dữ liệu mutable |
| Teardown xóa tài nguyên của test khác | Test đang chạy có thể mất dữ liệu hoặc thất bại ngẫu nhiên | Cleanup theo ID và quyền sở hữu của từng test |
| Khai báo dependency quá rộng | Suite chạy tuần tự không cần thiết và khó mở rộng | Dùng DAG tối thiểu, chỉ nối các prerequisite thực sự |
| Không xử lý chu trình dependency | Runner không thể lập lịch hợp lệ hoặc workflow bị treo | Phát hiện chu trình và tách trách nhiệm setup/test |
| Retry mà không làm sạch trạng thái dở dang | Dữ liệu trùng, kết quả không thể tái lập | Thiết kế setup idempotent và quản lý attempt riêng |
| Chỉ kiểm tra suite ở chế độ tuần tự | Dependency ẩn không được phát hiện | Chạy riêng, xáo trộn thứ tự, song song và trên môi trường sạch |

## 11. Checklist rà soát dependency trước khi phát hành suite

- [ ] Đã xác định đầu vào và trạng thái cần thiết của từng test quan trọng.
- [ ] Đã phân biệt thứ tự bước trong scenario với dependency giữa test case.
- [ ] Đã tìm các test đọc dữ liệu do test khác tạo hoặc thay đổi.
- [ ] Đã kiểm tra biến toàn cục, fixture scope, session, file, cache và tài nguyên dùng chung.
- [ ] Đã chuyển dependency không cần thiết sang fixture, factory hoặc setup task độc lập.
- [ ] Đã khai báo rõ prerequisite cho các workflow thực sự cần thứ tự.
- [ ] Đồ thị dependency không có chu trình và chỉ chứa các cạnh cần thiết.
- [ ] Test có dữ liệu riêng hoặc cơ chế khóa rõ ràng khi dùng tài nguyên độc quyền.
- [ ] Cleanup chỉ tác động đến tài nguyên do test hiện tại sở hữu.
- [ ] Đã thử chạy riêng, xáo trộn thứ tự và chạy song song trên môi trường sạch.
- [ ] Đã xác định cách xử lý dependent khi prerequisite fail hoặc bị chặn.
- [ ] Retry an toàn, có thể tái lập và giữ lịch sử từng attempt.
- [ ] Tài liệu suite và cấu hình CI/CD phản ánh đúng dependency hiện tại.

Khi dependency được nhận diện và quản lý tường minh, test suite có thể chạy riêng, chạy song song và thay đổi thứ tự mà vẫn giữ được ý nghĩa kết quả. Những workflow thực sự cần thứ tự vẫn có thể được điều phối theo đồ thị rõ ràng, trong khi các test độc lập không còn bị ràng buộc bởi trạng thái hoặc lịch sử của test khác.
