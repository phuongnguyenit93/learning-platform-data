# Tạo dữ liệu bằng fixture, factory hoặc seed script

Chất lượng của một lần kiểm thử phụ thuộc đáng kể vào dữ liệu được dùng để kiểm tra. Một test có thể viết đúng nhưng vẫn thất bại ngẫu nhiên nếu dữ liệu thay đổi giữa các lần chạy, dùng chung với test khác hoặc không phản ánh trạng thái mà kịch bản cần. Ngược lại, dữ liệu được chuẩn bị có chủ đích giúp test dễ đọc, tái lập và khoanh vùng nguyên nhân khi có lỗi.

Ba cách thường dùng để chuẩn bị dữ liệu là **fixture**, **factory** và **seed script**. Fixture cung cấp một trạng thái hoặc tập dữ liệu đã định nghĩa để test sử dụng. Factory tạo đối tượng hoặc bản ghi theo mẫu, cho phép tùy chỉnh thuộc tính theo từng tình huống. Seed script nạp một tập dữ liệu ban đầu vào môi trường, thường phục vụ kiểm thử tích hợp, kiểm thử thủ công hoặc môi trường dùng chung. Mỗi cách phù hợp với phạm vi và vòng đời khác nhau; một dự án có thể kết hợp cả ba.

Trong hoạt động vận hành kiểm thử, dữ liệu cần được tạo đúng thời điểm, cô lập giữa các lần chạy, có thể khôi phục và không làm lộ thông tin thật. Nhóm cũng cần biết dữ liệu đến từ đâu, phiên bản nào đã tạo ra nó và cách dọn dẹp khi test kết thúc. Những nguyên tắc này giúp kết quả kiểm thử có thể tái lập và truy vết trong CI/CD.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vai trò và vòng đời của fixture, factory và seed script.
- Phân biệt khi nào nên dùng từng cách tạo dữ liệu.
- Thiết kế dữ liệu kiểm thử rõ ràng, tối thiểu và phù hợp với kịch bản.
- Tạo dữ liệu có quan hệ và trạng thái hợp lệ mà không phụ thuộc vào thứ tự chạy test.
- Cô lập dữ liệu giữa test, worker và lần chạy CI.
- Quản lý cleanup, reset, tính xác định và khả năng tái lập.
- Tránh đưa dữ liệu nhạy cảm hoặc dữ liệu production chưa được bảo vệ vào môi trường kiểm thử.

## 1. Vì sao cần chuẩn bị dữ liệu có chủ đích?

Dữ liệu kiểm thử là các bản ghi, tệp, thông điệp, tài khoản, cấu hình hoặc trạng thái hệ thống được dùng làm đầu vào hay điều kiện ban đầu cho một trường hợp kiểm thử. Dữ liệu có thể được tạo trực tiếp trong test, nạp từ tệp, sinh bởi công cụ, lấy từ dịch vụ giả lập hoặc chuẩn bị sẵn trong môi trường.

Ví dụ, để kiểm tra quy trình thanh toán, test có thể cần:

- Một khách hàng đang hoạt động và có quyền đặt hàng.
- Một giỏ hàng có sản phẩm còn tồn kho.
- Một mã giảm giá còn hạn và đáp ứng điều kiện áp dụng.
- Một phương thức thanh toán giả lập có thể trả về thành công hoặc từ chối.
- Một đơn hàng ở trạng thái xác định để kiểm tra hoàn tiền.

Nếu dữ liệu không được quản lý tốt, các vấn đề thường gặp là:

- **Phụ thuộc dữ liệu tồn tại sẵn:** test chỉ chạy được trên một máy hoặc sau khi ai đó tạo bản ghi thủ công.
- **Nhiễm chéo giữa test:** một test thay đổi hoặc xóa dữ liệu mà test khác đang sử dụng.
- **Không tái lập:** cùng một test cho kết quả khác nhau vì dữ liệu, thời gian hoặc thứ tự chạy thay đổi.
- **Dữ liệu không hợp lệ:** bản ghi thiếu quan hệ hoặc vi phạm ràng buộc khiến test thất bại trước khi đến hành vi cần kiểm tra.
- **Khó dọn dẹp:** dữ liệu tích tụ qua nhiều lần chạy, gây chậm môi trường và làm kết quả khó hiểu.
- **Rủi ro bảo mật:** dữ liệu thật, thông tin cá nhân hoặc thông tin xác thực bị sao chép vào môi trường không phù hợp.

Chuẩn bị dữ liệu tốt giúp test tập trung vào hành vi cần xác minh. Người đọc có thể hiểu trạng thái ban đầu, các điều kiện được kiểm soát và kết quả mong đợi mà không phải truy tìm những thao tác thủ công bên ngoài.

## 2. Fixture là gì?

Fixture là một cơ chế cung cấp trạng thái, tài nguyên hoặc dữ liệu đã chuẩn bị cho một test hoặc một nhóm test. Fixture có thể tạo bản ghi trong cơ sở dữ liệu, khởi tạo đối tượng trong bộ nhớ, dựng dịch vụ giả lập, mở kết nối hoặc tạo thư mục tạm. Tùy framework, fixture có thể chạy trước test, sau test hoặc theo phạm vi như function, class, module, session hay worker.

Một fixture thường mô tả hai phần:

1. **Setup:** tạo hoặc cung cấp trạng thái mà test cần.
2. **Teardown:** giải phóng tài nguyên, xóa dữ liệu hoặc khôi phục trạng thái sau khi test kết thúc.

Ví dụ khái niệm bằng Python và pytest:

~~~python
import pytest

@pytest.fixture
def customer(api_client):
    response = api_client.post(
        "/customers",
        json={"name": "Test Customer", "status": "active"},
    )
    response.raise_for_status()
    customer_id = response.json()["id"]

    yield {"id": customer_id}

    api_client.delete(f"/customers/{customer_id}")
~~~

Fixture trên tạo một khách hàng trước test và xóa khách hàng sau khi test hoàn tất. Ví dụ chỉ minh họa cách tổ chức; dự án thực tế cần xử lý quyền truy cập, lỗi cleanup và cách quản lý dữ liệu phù hợp với API của mình.

### 2.1. Phạm vi fixture

Fixture có thể sống trong các phạm vi khác nhau. Phạm vi càng rộng thì chi phí setup có thể giảm, nhưng nguy cơ chia sẻ trạng thái và phụ thuộc giữa test càng tăng.

| Phạm vi | Thời điểm tạo | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|---|
| Mỗi test / function | Trước từng test | Dữ liệu cần độc lập, test có thể chạy song song | Setup lặp lại có thể tốn thời gian |
| Mỗi class | Trước nhóm test trong class | Các test cùng dùng một tài nguyên ổn định và không làm thay đổi lẫn nhau | Một test có thể ảnh hưởng trạng thái test khác |
| Mỗi module | Trước các test trong một module | Tài nguyên khởi tạo chậm và có thể dùng chung an toàn | Phạm vi ảnh hưởng lớn hơn khi setup sai |
| Mỗi session hoặc worker | Một lần cho phiên chạy hoặc worker | Dịch vụ, schema hoặc tài nguyên tốn kém | Dữ liệu dùng chung dễ gây race condition và khó cleanup |

Không nên chọn phạm vi rộng chỉ để giảm thời gian. Nếu test cập nhật trạng thái bản ghi, xóa dữ liệu hoặc phụ thuộc vào thứ tự, fixture dùng chung có thể làm kết quả không ổn định. Hãy chọn phạm vi nhỏ nhất đáp ứng được hiệu năng và yêu cầu cô lập.

### 2.2. Fixture phụ thuộc fixture khác

Fixture có thể nhận tài nguyên do fixture khác cung cấp. Ví dụ, fixture order phụ thuộc vào customer và product; fixture authenticated_client phụ thuộc vào user và token. Việc thể hiện phụ thuộc giúp setup có cấu trúc và tránh lặp lại.

~~~python
@pytest.fixture
def customer(api_client):
    return create_customer(api_client)

@pytest.fixture
def product(api_client):
    return create_product(api_client, stock=10)

@pytest.fixture
def order(api_client, customer, product):
    return create_order(
        api_client,
        customer_id=customer["id"],
        product_id=product["id"],
        quantity=1,
    )
~~~

Fixture nên có trách nhiệm rõ ràng và tên phản ánh tài nguyên được cung cấp. Tránh tạo một fixture khổng lồ dựng cả khách hàng, sản phẩm, đơn hàng, thanh toán và lịch sử giao dịch nếu phần lớn test chỉ cần một trong các tài nguyên đó. Có thể tạo fixture nhỏ rồi kết hợp ở test cần trạng thái phức tạp.

### 2.3. Teardown và cleanup

Cleanup là một phần của thiết kế fixture, không phải thao tác phụ tùy chọn. Nếu test thất bại giữa chừng, teardown vẫn cần được thực hiện theo cơ chế của framework. Với tài nguyên cần đóng, hãy dùng cơ chế đảm bảo giải phóng trong mọi đường đi, chẳng hạn context manager, try/finally hoặc yield fixture.

Một số nguyên tắc:

- Chỉ xóa tài nguyên do chính test hoặc fixture tạo ra.
- Lưu ID hoặc khóa định danh để cleanup đúng bản ghi.
- Không xóa theo điều kiện quá rộng như toàn bộ khách hàng có trạng thái active.
- Cleanup cần an toàn khi tài nguyên đã bị xóa hoặc setup mới chỉ hoàn thành một phần.
- Nếu cleanup thất bại, lưu bằng chứng và thông báo rõ để môi trường không âm thầm tích tụ dữ liệu.
- Với tài nguyên dùng chung, không cleanup trước khi tất cả test phụ thuộc đã kết thúc.

Trong một số môi trường, xóa từng bản ghi có thể không phù hợp. Có thể dùng transaction rollback, schema riêng, database riêng theo worker hoặc môi trường tạm thời. Lựa chọn phụ thuộc vào cách hệ thống quản lý transaction và các dịch vụ bên ngoài.

## 3. Factory là gì?

Factory là một hàm, lớp hoặc thư viện tạo đối tượng hay bản ghi theo một mẫu có sẵn. Factory thường cung cấp các giá trị mặc định hợp lệ và cho phép ghi đè thuộc tính cần thiết cho từng test.

Ví dụ, một customer factory có thể mặc định tạo khách hàng đang hoạt động, có email duy nhất và thuộc một nhóm cơ bản. Test cần khách hàng bị khóa có thể truyền trạng thái locked mà không phải khai báo lại toàn bộ thuộc tính.

~~~python
def customer_factory(repository, **overrides):
    values = {
        "name": "Test Customer",
        "email": unique_test_email(),
        "status": "active",
        "tier": "standard",
    }
    values.update(overrides)
    return repository.create_customer(**values)

active_customer = customer_factory(repository)
locked_customer = customer_factory(repository, status="locked")
vip_customer = customer_factory(repository, tier="vip")
~~~

Factory có thể tạo đối tượng thuần trong bộ nhớ, bản ghi qua repository, hoặc một nhóm tài nguyên có quan hệ. Nó thường phù hợp khi test cần nhiều biến thể dữ liệu nhưng vẫn muốn giữ cách tạo nhất quán.

### 3.1. Giá trị mặc định và khả năng tùy chỉnh

Factory nên cung cấp mặc định tối thiểu nhưng hợp lệ. Các giá trị mặc định cần giúp test dễ đọc, không che giấu điều kiện quan trọng.

Ví dụ:

~~~python
def order_factory(repository, customer, product, **overrides):
    values = {
        "customer_id": customer.id,
        "product_id": product.id,
        "quantity": 1,
        "status": "pending",
        "currency": "VND",
    }
    values.update(overrides)
    return repository.create_order(**values)

order = order_factory(repository, customer, product)
cancelled_order = order_factory(
    repository,
    customer,
    product,
    status="cancelled",
)
~~~

Test nên thể hiện rõ thuộc tính làm nên tình huống cần kiểm tra. Ví dụ, test hoàn tiền nên khai báo đơn hàng ở trạng thái đã thanh toán thay vì dựa vào một trạng thái mặc định khó nhận biết. Mặc định của factory không nên làm mất ý nghĩa của kịch bản.

### 3.2. Factory có quan hệ

Nhiều miền nghiệp vụ có các bản ghi liên kết. Một order cần customer và product; một payment cần order; một ticket có thể cần người tạo và người phụ trách. Factory có thể tạo các phụ thuộc này hoặc nhận chúng từ bên gọi.

Có hai cách thường gặp:

- **Tạo phụ thuộc tự động:** factory order tự tạo customer và product nếu người gọi không truyền vào.
- **Nhận phụ thuộc tường minh:** người gọi truyền customer và product đã tạo.

Cách thứ hai giúp test kiểm soát tốt hơn trạng thái và tránh tạo dữ liệu không cần thiết. Cách thứ nhất tiện cho test đơn giản nhưng có thể che giấu chi phí và số lượng bản ghi được tạo. Nên quy định rõ hành vi, tránh factory âm thầm tạo một cây dữ liệu lớn.

### 3.3. Tính duy nhất và dữ liệu ngẫu nhiên

Factory thường cần tạo email, mã đơn hoặc tên không trùng. Có thể dùng bộ đếm theo lần chạy, UUID hoặc giá trị ngẫu nhiên có seed. Dữ liệu cần duy nhất trong phạm vi mà hệ thống yêu cầu, nhưng vẫn phải tái lập khi cần điều tra.

Nếu dùng dữ liệu ngẫu nhiên, hãy ghi seed hoặc mã định danh của lần chạy. Khi lỗi xảy ra, có thể dùng lại seed để tạo cùng dữ liệu. Không nên dùng random không kiểm soát trong test mà không lưu thông tin cần thiết để tái hiện.

Factory cũng cần tránh tạo giá trị trông như dữ liệu thật có thể bị gửi ra ngoài. Email nên thuộc miền dành cho kiểm thử, số điện thoại và định danh nên dùng dải dữ liệu giả lập được quy định, còn endpoint gửi thông báo nên trỏ đến dịch vụ giả lập hoặc sink.

## 4. Seed script là gì?

Seed script là chương trình hoặc lệnh nạp một tập dữ liệu ban đầu vào cơ sở dữ liệu hay môi trường. Seed thường tạo trạng thái dùng chung cho một môi trường hoặc một nhóm kiểm thử, chẳng hạn danh mục sản phẩm mẫu, vai trò người dùng, cấu hình hệ thống hoặc dữ liệu tham chiếu.

Seed script phù hợp khi:

- Môi trường cần một bộ dữ liệu cơ sở trước khi nhiều nhóm bắt đầu kiểm thử.
- Dữ liệu có cấu trúc lớn hoặc gồm nhiều quan hệ.
- Test thủ công cần những tài khoản và kịch bản có tên ổn định.
- Môi trường CI cần được khởi tạo trước khi chạy một nhóm test tích hợp.
- Dữ liệu tham chiếu thay đổi ít và được quản lý theo phiên bản.

Ví dụ seed script có thể nạp các vai trò và nhóm sản phẩm:

~~~sql
INSERT INTO roles (code, display_name)
VALUES
  ('customer', 'Customer'),
  ('support', 'Support'),
  ('admin', 'Administrator')
ON CONFLICT (code) DO UPDATE
SET display_name = EXCLUDED.display_name;

INSERT INTO product_categories (code, name)
VALUES
  ('books', 'Books'),
  ('accessories', 'Accessories')
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name;
~~~

Ví dụ dùng cú pháp của PostgreSQL để minh họa tính idempotent. Cú pháp và chính sách cập nhật cần điều chỉnh theo hệ quản trị cơ sở dữ liệu. Seed script nên chạy được nhiều lần mà không tạo bản ghi trùng hoặc làm dữ liệu lệch trạng thái ngoài dự kiến.

### 4.1. Seed idempotent

Một seed script idempotent có thể chạy lặp lại mà kết quả cuối vẫn nhất quán. Để đạt điều đó, có thể:

- Dùng khóa nghiệp vụ hoặc mã cố định để nhận diện bản ghi.
- Dùng upsert hoặc kiểm tra tồn tại trước khi tạo.
- Định nghĩa rõ trường nào được cập nhật khi bản ghi đã có.
- Tránh phụ thuộc vào ID tự tăng được giả định cố định.
- Chạy seed trong transaction nếu phù hợp.
- Phiên bản hóa dữ liệu seed và ghi nhận phiên bản đã áp dụng.

Idempotent không có nghĩa là seed có thể ghi đè mọi dữ liệu. Nếu một người kiểm thử đã chỉnh sửa bản ghi mẫu để phục vụ tình huống riêng, seed chạy lại có thể xóa thay đổi đó. Cần xác định seed chỉ quản lý dữ liệu tham chiếu hay có quyền reset toàn bộ tập dữ liệu. Các thao tác reset phải được giới hạn trong môi trường kiểm thử và có kiểm tra target.

### 4.2. Seed dữ liệu tham chiếu và dữ liệu kịch bản

Nên phân biệt:

- **Dữ liệu tham chiếu:** vai trò, trạng thái, loại sản phẩm, mã tiền tệ hoặc danh mục ổn định.
- **Dữ liệu kịch bản:** đơn hàng cụ thể, tài khoản bị khóa, giao dịch chờ hoặc bản ghi dùng để kiểm tra một tình huống.

Dữ liệu tham chiếu thường phù hợp với seed script vì nhiều test có thể dùng chung và ít thay đổi. Dữ liệu kịch bản thường phù hợp hơn với fixture hoặc factory vì mỗi test cần trạng thái riêng và cleanup rõ ràng.

Không nên biến seed script thành nơi tạo mọi biến thể dữ liệu cho từng test. Điều đó khiến môi trường phụ thuộc vào một tập dữ liệu lớn, khó reset và khó biết test nào đang sử dụng bản ghi nào.

### 4.3. Phiên bản và môi trường của seed

Seed script cần có tên, phiên bản hoặc revision, môi trường mục tiêu và hướng dẫn chạy. Nếu dữ liệu thay đổi theo thời gian, cần biết phiên bản seed nào đã được áp dụng. Một seed phù hợp cho môi trường local có thể không phù hợp với CI hoặc staging vì khác quy mô, quyền truy cập hoặc chính sách dữ liệu.

Không chạy seed có thao tác xóa hoặc reset trên production. Nếu công cụ có thể kết nối nhiều môi trường, nên kiểm tra target và từ chối những target không nằm trong allowlist trước khi thực hiện lệnh ghi dữ liệu.

## 5. So sánh fixture, factory và seed script

| Tiêu chí | Fixture | Factory | Seed script |
|---|---|---|---|
| Mục đích chính | Cung cấp trạng thái hoặc tài nguyên cho test | Sinh đối tượng/bản ghi theo mẫu có thể tùy chỉnh | Nạp dữ liệu ban đầu cho môi trường |
| Phạm vi thường dùng | Một test, nhóm test hoặc worker | Nhiều test cần các biến thể dữ liệu | Môi trường, suite hoặc nhóm kiểm thử |
| Thời điểm | Setup trước test, teardown sau test | Khi test cần tạo đối tượng | Trước khi test hoặc trước khi nhóm bắt đầu dùng môi trường |
| Khả năng tùy chỉnh | Qua tham số fixture hoặc fixture phụ thuộc | Thường cao qua thuộc tính override | Thường theo tập dữ liệu và cấu hình seed |
| Cleanup | Thường gắn với vòng đời fixture | Thường do caller hoặc fixture quản lý | Có thể cần reset hoặc script cleanup riêng |
| Điểm mạnh | Quản lý vòng đời tài nguyên rõ | Tạo nhiều biến thể với ít mã lặp | Chuẩn bị dữ liệu chung, ổn định và có phiên bản |
| Rủi ro | Chia sẻ trạng thái quá rộng | Mặc định che giấu dữ liệu hoặc tạo quá nhiều quan hệ | Dữ liệu cũ, ghi đè ngoài ý muốn hoặc reset sai môi trường |

Ba cách không loại trừ nhau. Một cách kết hợp phổ biến:

1. Seed script tạo dữ liệu tham chiếu như vai trò và danh mục.
2. Factory tạo customer và order riêng cho một kịch bản.
3. Fixture gọi factory để setup trước test và cleanup sau test.

Sự phân chia này giúp dữ liệu nền ổn định, dữ liệu kịch bản linh hoạt và vòng đời được quản lý gần test sử dụng nó.

## 6. Chọn phương pháp phù hợp

Hãy bắt đầu từ câu hỏi dữ liệu được dùng ở phạm vi nào và thay đổi thường xuyên ra sao.

| Nhu cầu | Cách phù hợp thường gặp | Lý do |
|---|---|---|
| Một test cần một tài khoản riêng và xóa sau khi chạy | Fixture kết hợp factory | Vòng đời gắn với test, dữ liệu được cô lập |
| Nhiều test cần khách hàng với trạng thái khác nhau | Factory | Tạo biến thể bằng thuộc tính tùy chỉnh |
| Môi trường cần danh mục, vai trò và cấu hình tham chiếu | Seed script | Dữ liệu dùng chung, ổn định và có thể phiên bản hóa |
| Test cần nhiều dịch vụ giả lập hoặc thư mục tạm | Fixture | Có setup và teardown cho tài nguyên |
| Một kịch bản cần cây dữ liệu nghiệp vụ phức tạp | Factory kết hợp fixture | Factory tạo quan hệ, fixture quản lý vòng đời |
| Nhóm thủ công cần tài khoản mẫu ổn định | Seed script hoặc fixture môi trường | Tài khoản được chuẩn bị và tài liệu hóa |
| CI tạo môi trường mới cho mỗi job | Seed script cho dữ liệu nền, factory/fixture cho dữ liệu test | Tách khởi tạo môi trường khỏi trạng thái từng test |

Không nên chọn công cụ chỉ vì framework hỗ trợ. Hãy xem xét chi phí setup, độ cô lập, khả năng cleanup, tốc độ, tính dễ đọc và cách nhóm sẽ điều tra khi dữ liệu sai.

## 7. Thiết kế dữ liệu kiểm thử đáng tin cậy

### 7.1. Dữ liệu tối thiểu cần thiết

Chỉ tạo những thuộc tính cần cho tình huống. Nếu test kiểm tra quyền truy cập, nó có thể chỉ cần hai người dùng với vai trò khác nhau và một tài nguyên thuộc một người dùng. Việc tạo thêm nhiều đơn hàng, địa chỉ và thanh toán không liên quan sẽ làm test chậm và khó đọc.

Dữ liệu tối thiểu giúp:

- Làm rõ điều kiện đầu vào.
- Giảm số quan hệ có thể gây lỗi.
- Giảm thời gian setup và cleanup.
- Dễ nhận diện nguyên nhân khi assertion thất bại.

Tuy nhiên, tối thiểu không có nghĩa là dữ liệu phi thực tế. Nếu nghiệp vụ yêu cầu đơn hàng phải có ít nhất một dòng hàng và một phương thức thanh toán hợp lệ, factory cần tạo đủ các quan hệ đó.

### 7.2. Dữ liệu hợp lệ và dữ liệu biên

Nên có cả dữ liệu hợp lệ và dữ liệu có chủ đích không hợp lệ. Factory thường tạo trạng thái hợp lệ mặc định; test có thể override một trường để kiểm tra giá trị biên hoặc trạng thái lỗi. Fixture có thể cung cấp một tập dữ liệu chuyên biệt cho trường hợp biên.

Ví dụ cho trường số lượng:

- Giá trị hợp lệ nhỏ nhất.
- Giá trị thông thường.
- Giá trị tối đa được phép.
- Giá trị vượt giới hạn.
- Giá trị bằng 0 hoặc âm nếu API có thể nhận.
- Thiếu trường hoặc sai kiểu.

Không nên để factory tự động sửa mọi giá trị sai thành giá trị hợp lệ, vì điều đó có thể khiến test âm tính không thực sự gửi dữ liệu cần kiểm tra. Cần có cách tạo dữ liệu không hợp lệ tường minh và chỉ dùng ở test phù hợp.

### 7.3. Quan hệ và ràng buộc dữ liệu

Khi tạo dữ liệu có quan hệ, cần tuân thủ khóa ngoại, quy tắc nghiệp vụ và thứ tự phụ thuộc. Ví dụ, order cần customer; order line cần order và product; payment cần order. Cleanup thường thực hiện theo thứ tự ngược hoặc dựa trên cascade đã được hiểu rõ.

Nên tạo dữ liệu thông qua factory hoặc API của ứng dụng khi mục tiêu là kiểm tra hành vi nghiệp vụ. Ghi trực tiếp vào database có thể bỏ qua validation, event hoặc side effect của ứng dụng. Seed script có thể dùng SQL trực tiếp cho dữ liệu tham chiếu, nhưng cần biết rõ những cơ chế nào sẽ không được kích hoạt.

### 7.4. Dữ liệu thời gian và múi giờ

Test liên quan đến hạn sử dụng, lịch hẹn, thanh toán hoặc thời gian chờ cần kiểm soát clock. Tránh dựa vào ngày hiện tại không cố định nếu kết quả mong đợi phụ thuộc vào thời gian. Có thể dùng clock giả lập, thời gian cố định hoặc tạo dữ liệu tương đối theo thời điểm bắt đầu test.

Nếu dùng thời gian cố định, hãy ghi rõ timezone và cách ứng dụng lưu timestamp. Nếu dùng thời gian tương đối, hãy tránh các khoảng quá sát ranh giới khiến test thất bại do độ trễ hoặc khác biệt múi giờ.

### 7.5. Dữ liệu lớn và phân bố đại diện

Kiểm thử hiệu năng hoặc xử lý dữ liệu cần tập dữ liệu đủ lớn và có phân bố phù hợp. Một vài bản ghi seed không thể đại diện cho hàng triệu bản ghi. Hãy xác định số lượng, độ lệch phân bố, quan hệ và trạng thái dữ liệu cần mô phỏng. Ghi lại cách sinh dữ liệu, seed ngẫu nhiên và phiên bản dataset để lần chạy sau có thể tái lập.

## 8. Cô lập dữ liệu giữa các test và worker

Test độc lập khi kết quả của nó không phụ thuộc vào test khác đã chạy trước đó. Để đạt điều này, dữ liệu cần có phạm vi sở hữu rõ ràng.

Một số chiến lược:

- Tạo dữ liệu riêng cho từng test và cleanup khi kết thúc.
- Dùng namespace riêng theo run ID, worker ID hoặc test ID.
- Dùng database, schema hoặc tenant riêng cho mỗi worker nếu hạ tầng hỗ trợ.
- Dùng transaction rollback khi mọi thao tác liên quan nằm trong cùng transaction.
- Dùng API hoặc factory để tạo bản ghi có mã định danh duy nhất.
- Tránh test sửa bản ghi seed dùng chung nếu test khác cũng phụ thuộc vào bản ghi đó.

Ví dụ namespace:

~~~text
run_id = ci-4821
worker_id = 3
test_namespace = ci-4821-worker-3-checkout
~~~

Tên hoặc ID namespace cần được giới hạn độ dài, làm sạch ký tự và tránh chứa thông tin cá nhân. Khi chạy song song, mỗi worker nên có dữ liệu riêng hoặc cơ chế đồng bộ rõ ràng.

Transaction rollback hữu ích với kiểm thử database, nhưng không tự hoàn tác side effect bên ngoài transaction như email, message queue hoặc lời gọi dịch vụ. Cần dùng mock, sandbox, outbox test hoặc cleanup riêng cho các side effect đó.

## 9. Tái lập và truy vết dữ liệu

Một lần chạy có thể thất bại vì dữ liệu khác nhau dù mã không thay đổi. Để điều tra, nhóm cần lưu đủ thông tin để dựng lại trạng thái ban đầu.

Thông tin hữu ích gồm:

- ID của lần chạy, test, worker và namespace dữ liệu.
- Phiên bản fixture, factory, seed script hoặc dataset.
- Tham số tạo dữ liệu và seed ngẫu nhiên nếu có.
- Target, môi trường, schema và phiên bản ứng dụng.
- ID các bản ghi được tạo hoặc tham chiếu.
- Kết quả setup, teardown và cleanup.
- Log, trace và artifact liên quan đã loại bỏ dữ liệu nhạy cảm.

Không cần ghi toàn bộ nội dung dữ liệu nếu chứa thông tin nhạy cảm. Có thể ghi ID giả lập, loại dữ liệu, số lượng bản ghi, checksum hoặc metadata đủ để tái tạo. Với dữ liệu sinh ngẫu nhiên, lưu seed và thuật toán sinh; nếu dùng UUID, lưu ID đã tạo khi cần điều tra.

## 10. Bảo mật và quyền riêng tư của dữ liệu kiểm thử

Dữ liệu kiểm thử cần an toàn như các tài sản khác của hệ thống. Không sao chép dữ liệu cá nhân, thông tin thanh toán hoặc thông tin xác thực thật vào môi trường kiểm thử nếu chưa có cơ sở và biện pháp bảo vệ được phê duyệt.

Các nguyên tắc:

- Ưu tiên dữ liệu tổng hợp (synthetic data) được tạo cho mục đích kiểm thử.
- Nếu phải dùng dữ liệu từ nguồn thật, cần quy trình phê duyệt, giảm thiểu và ẩn danh phù hợp.
- Không dùng email, số điện thoại hoặc địa chỉ thật của người không liên quan.
- Không lưu mật khẩu, token hoặc secret trong fixture, factory, seed file hoặc log.
- Giới hạn quyền truy cập vào database và artifact kiểm thử.
- Dọn dẹp hoặc hết hạn dữ liệu theo chính sách lưu giữ.
- Không để seed hoặc cleanup có thể tác động nhầm đến production.

Ẩn danh cần được đánh giá kỹ. Thay tên nhưng giữ nguyên số định danh, địa chỉ hoặc các thuộc tính có thể liên kết lại vẫn có thể làm lộ danh tính. Dữ liệu tổng hợp thường an toàn và dễ tái lập hơn nếu được thiết kế đủ đại diện.

## 11. Tổ chức dữ liệu trong CI/CD

Một pipeline có thể quản lý dữ liệu theo các bước:

1. Tạo môi trường hoặc database tạm cho job.
2. Áp dụng migration để tạo schema đúng phiên bản.
3. Chạy seed script cho dữ liệu tham chiếu cần thiết.
4. Khởi chạy test; fixture và factory tạo dữ liệu riêng cho từng kịch bản.
5. Thu thập báo cáo, log và metadata dữ liệu.
6. Chạy teardown và cleanup.
7. Hủy môi trường tạm hoặc đánh dấu tài nguyên cần xử lý nếu cleanup thất bại.

~~~mermaid
flowchart TD
    A["Khởi tạo job kiểm thử"] --> B["Tạo môi trường / database tạm"]
    B --> C["Migration schema"]
    C --> D["Seed dữ liệu tham chiếu"]
    D --> E["Test setup bằng fixture"]
    E --> F["Factory tạo dữ liệu kịch bản"]
    F --> G["Thực thi test và thu thập bằng chứng"]
    G --> H["Fixture teardown / cleanup"]
    H --> I{"Cleanup thành công?"}
    I -->|Có| J["Hủy hoặc giải phóng môi trường"]
    I -->|Không| K["Ghi nhận tài nguyên tồn dư và cảnh báo"]
    K --> J
~~~

Pipeline nên có cơ chế timeout và xử lý khi job bị hủy giữa chừng. Nếu chỉ cleanup khi test kết thúc bình thường, runner bị dừng đột ngột có thể để lại dữ liệu. Với môi trường tạm, có thể đặt TTL hoặc một tác vụ dọn dẹp định kỳ theo namespace và thời điểm tạo.

Seed script cần chạy trước các test phụ thuộc vào dữ liệu tham chiếu. Fixture và factory thường chạy sát thời điểm test để giữ dữ liệu kịch bản riêng. Nếu nhiều job dùng chung database, phải có chiến lược namespace hoặc cô lập để tránh xung đột.

## 12. Ví dụ kết hợp seed, factory và fixture

Giả sử hệ thống bán hàng có vai trò người dùng, sản phẩm, đơn hàng và thanh toán. Mục tiêu là kiểm tra rằng khách hàng không thể thanh toán một đơn đã bị hủy.

**Seed script** nạp vai trò customer, support và admin cùng các loại sản phẩm tham chiếu. Đây là dữ liệu ổn định mà nhiều test cần.

**Factory** tạo một customer riêng, một product còn tồn kho và một order. Factory cho phép thay đổi trạng thái đơn hoặc số lượng để tạo các kịch bản khác nhau.

**Fixture** kết hợp factory để setup trước test, rồi xóa các bản ghi được tạo sau test. Test chỉ cần nhận order và payment client mà không phải biết chi tiết mọi bước tạo dữ liệu.

Ví dụ giả mã:

~~~python
@pytest.fixture
def cancelled_order(order_factory):
    order = order_factory(status="cancelled")
    yield order
    order.cleanup()

def test_cancelled_order_cannot_be_paid(cancelled_order, payment_client):
    response = payment_client.post(
        "/payments",
        json={"order_id": cancelled_order.id},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "ORDER_NOT_PAYABLE"
~~~

Test tập trung vào hành vi cần xác minh. Dữ liệu tham chiếu được seed trước pipeline; order riêng được factory tạo; fixture quản lý vòng đời. Trong triển khai thực tế, cleanup cần xử lý cả bản ghi liên quan và lỗi phát sinh khi setup chỉ hoàn tất một phần.

## 13. Những lỗi thường gặp khi tạo dữ liệu

- **Dùng dữ liệu seed chung cho mọi test:** một test thay đổi dữ liệu có thể làm hỏng test khác.
- **Fixture có phạm vi quá rộng:** trạng thái bị chia sẻ giữa test và gây phụ thuộc thứ tự.
- **Factory tạo quá nhiều dữ liệu ngầm:** test chậm và người đọc không biết những bản ghi nào thực sự được tạo.
- **Không cleanup khi test thất bại:** dữ liệu tồn dư ảnh hưởng lần chạy sau.
- **Seed không idempotent:** chạy lặp tạo bản ghi trùng hoặc trạng thái khác nhau.
- **Dùng ID cố định không được đảm bảo:** test phụ thuộc vào thứ tự insert hoặc trạng thái database cũ.
- **Dùng random không lưu seed:** lỗi khó tái hiện.
- **Tạo dữ liệu không tuân thủ quan hệ:** test thất bại ở ràng buộc database thay vì hành vi mục tiêu.
- **Dùng dữ liệu thật không được bảo vệ:** có nguy cơ lộ thông tin cá nhân hoặc bí mật.
- **Cleanup quá rộng:** xóa nhầm dữ liệu do test khác hoặc người dùng khác tạo.
- **Không quản lý dữ liệu song song:** worker ghi đè hoặc đọc trạng thái của nhau.
- **Không ghi phiên bản seed:** nhóm không biết dataset nào đã tạo ra kết quả.

Để tránh các vấn đề này, hãy xác định chủ sở hữu dữ liệu, phạm vi fixture, quy tắc factory, chính sách seed và cách cleanup trước khi mở rộng suite. Khi có lỗi, báo cáo nên chỉ ra dữ liệu đầu vào, namespace và phiên bản công cụ tạo dữ liệu.

## 14. Checklist thiết kế và vận hành dữ liệu kiểm thử

- [ ] Mỗi test xác định rõ dữ liệu và trạng thái ban đầu cần thiết.
- [ ] Fixture có phạm vi phù hợp và có teardown an toàn.
- [ ] Factory có mặc định hợp lệ, tên rõ và chỉ tạo quan hệ cần thiết.
- [ ] Seed script có phiên bản, target rõ và có thể chạy lặp an toàn.
- [ ] Dữ liệu tham chiếu được tách khỏi dữ liệu kịch bản.
- [ ] Dữ liệu có khóa duy nhất hoặc namespace riêng theo run/worker/test.
- [ ] Test không phụ thuộc vào thứ tự chạy hoặc dữ liệu do người khác tạo.
- [ ] Giá trị biên và dữ liệu không hợp lệ được tạo có chủ đích.
- [ ] Cleanup chỉ xóa tài nguyên thuộc quyền sở hữu của test.
- [ ] Có cách xử lý tài nguyên tồn dư khi job bị hủy.
- [ ] Dữ liệu ngẫu nhiên có seed hoặc thông tin tái lập.
- [ ] Dữ liệu nhạy cảm được thay thế, ẩn danh và kiểm soát truy cập.
- [ ] Seed, fixture và factory được kiểm thử hoặc rà soát khi thay đổi.
- [ ] CI/CD ghi nhận phiên bản dữ liệu, namespace và kết quả cleanup.

## Kết luận

Fixture quản lý trạng thái và vòng đời tài nguyên cho test; factory tạo các đối tượng hoặc bản ghi theo mẫu có thể tùy chỉnh; seed script nạp dữ liệu nền cho môi trường hoặc nhóm kiểm thử. Kết hợp đúng cách giúp tách dữ liệu tham chiếu ổn định khỏi dữ liệu kịch bản riêng, giảm phụ thuộc giữa test và hỗ trợ chạy song song. Dữ liệu cần được tạo có chủ đích, cô lập, cleanup an toàn, bảo vệ khỏi lộ lọt và gắn với thông tin phiên bản để kết quả kiểm thử có thể tái lập và truy vết.
