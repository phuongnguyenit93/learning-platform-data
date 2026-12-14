# Tách tính toán nghiệp vụ khỏi I/O và tài nguyên bên ngoài

> **Chương: Khả năng kiểm thử** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một quy tắc nghiệp vụ thường bị khó kiểm thử khi nó vừa tính toán vừa đọc database, gọi API, lấy thời gian hệ thống, sinh số ngẫu nhiên hoặc ghi file. Test khi đó phải chuẩn bị nhiều tài nguyên, phụ thuộc môi trường và khó xác định nguyên nhân khi thất bại. Cách thiết kế hiệu quả là tách phần quyết định nghiệp vụ khỏi phần giao tiếp với thế giới bên ngoài. Phần tính toán nhận dữ liệu rõ ràng và trả kết quả có thể kiểm tra độc lập; phần I/O chịu trách nhiệm lấy dữ liệu, gọi dịch vụ và lưu tác động. Bài học này giải thích cách phân chia trách nhiệm, sử dụng dependency injection và ports/adapters, kiểm thử logic thuần, kiểm thử orchestration và xác minh integration mà không tạo ra abstraction không cần thiết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao I/O và tài nguyên bên ngoài làm test khó tái hiện, chậm và dễ flaky.
2. Phân biệt logic nghiệp vụ, orchestration và adapter thực hiện I/O.
3. Nhận diện các phụ thuộc như database, network, filesystem, clock, random, environment variables và message broker.
4. Tách phép tính và quyết định nghiệp vụ thành hàm/component nhận đầu vào rõ ràng, trả kết quả xác định.
5. Sử dụng dependency injection hoặc ports/adapters để kiểm soát dependency trong test.
6. Viết unit test cho logic thuần và test orchestration với fake/mock ở ranh giới phù hợp.
7. Bổ sung integration test để xác minh database, API, filesystem hoặc broker thật.
8. Tránh abstraction quá mức, mock implementation detail và chuyển I/O vào một lớp khác mà vẫn giữ phụ thuộc ẩn.
9. Đánh giá khả năng kiểm thử của thiết kế qua độ xác định, khả năng quan sát, cô lập và chi phí chuẩn bị.

## 2. Vì sao I/O làm giảm khả năng kiểm thử?

**I/O (Input/Output)** là hoạt động trao đổi dữ liệu với một tài nguyên hoặc hệ thống bên ngoài phạm vi tính toán hiện tại. Ví dụ:

- Đọc/ghi database.
- Gọi HTTP API hoặc RPC.
- Đọc/ghi file và object storage.
- Gửi email, SMS hoặc push notification.
- Gửi/nhận message từ queue hoặc event broker.
- Đọc biến môi trường, cấu hình hệ thống.
- Lấy thời gian hiện tại hoặc số ngẫu nhiên từ nguồn toàn cục.
- Truy cập cache, process, thiết bị hoặc hệ điều hành.

Các hoạt động này có thể phụ thuộc vào:

- Network, DNS, firewall, TLS và trạng thái dịch vụ.
- Credential, quyền truy cập và secret.
- Dữ liệu đang có trong database hoặc file.
- Thời gian, múi giờ và lịch chạy.
- Tải hệ thống, concurrency, timeout và retry.
- Phiên bản dependency và cấu hình môi trường.

Khi logic nghiệp vụ gọi trực tiếp các tài nguyên đó, test thường phải dựng nhiều điều kiện trước khi có thể kiểm tra một phép tính nhỏ. Failure có thể đến từ logic, database, network, dữ liệu, credential hoặc môi trường; việc chẩn đoán trở nên khó hơn.

### 2.1. Ví dụ về trách nhiệm bị trộn lẫn

Giả sử cần tính phí giao hàng theo tổng tiền đơn và khu vực:

```python
import requests


def calculate_shipping_fee(order_id):
    response = requests.get(
        "https://shipping.example.test/orders/" + order_id
    )
    response.raise_for_status()
    order = response.json()

    if order["region"] == "LOCAL":
        return 0 if order["total"] >= 500_000 else 30_000
    return 50_000
```

Hàm trên vừa:

- Gọi HTTP API.
- Chuyển response thành dữ liệu.
- Đọc các trường từ payload.
- Quyết định quy tắc tính phí.

Muốn kiểm tra quy tắc ngưỡng 500.000 VND, test phải kiểm soát HTTP response hoặc gọi API thật. Một lỗi network có thể làm test fail dù phép tính đúng. Đồng thời, nếu test chỉ mock response mà không kiểm tra contract, lỗi mapping dữ liệu có thể bị bỏ sót.

### 2.2. Mục tiêu của việc tách

Tách trách nhiệm để:

- Quy tắc nghiệp vụ được kiểm tra bằng input/output rõ ràng.
- I/O có thể thay bằng fake/stub trong test logic.
- Adapter thật được kiểm tra riêng bằng integration/contract tests.
- Failure có phạm vi rõ: logic, orchestration hay tích hợp.
- Test chạy nhanh và ổn định hơn.
- Thay đổi database/API ít làm thay đổi test cho quy tắc nghiệp vụ.

Tách không có nghĩa loại bỏ mọi I/O hoặc mock tất cả. Mục tiêu là đặt I/O tại ranh giới có thể quan sát và kiểm soát.

## 3. Phân biệt logic nghiệp vụ, orchestration và adapter

Một cách phân chia hữu ích gồm ba phần:

### 3.1. Business logic — logic nghiệp vụ

Phần này quyết định điều gì phải xảy ra theo quy tắc:

- Tính tổng tiền, thuế, phí hoặc chiết khấu.
- Xác định một tài khoản có đủ điều kiện không.
- Chọn trạng thái tiếp theo của workflow.
- Kiểm tra giới hạn, bất biến và điều kiện hợp lệ.
- Xác định chính sách hoàn tiền hoặc phân loại đơn.

Logic nên nhận các dữ liệu cần thiết qua tham số hoặc object đầu vào. Khi cùng input và cùng quy tắc, kết quả nên xác định, không phụ thuộc network, database hay đồng hồ thật.

### 3.2. Orchestration — điều phối quy trình

Phần điều phối gọi các thành phần theo trình tự cần thiết:

- Đọc đơn từ repository.
- Gọi logic tính toán.
- Yêu cầu giữ hàng.
- Lưu trạng thái.
- Phát event hoặc gọi payment gateway.

Orchestration có thể có side effect, nhưng nên phụ thuộc vào interface/port rõ ràng để có thể thay dependency trong test.

### 3.3. Adapter — bộ chuyển đổi I/O

Adapter triển khai giao tiếp với công nghệ cụ thể:

- SQL repository.
- HTTP client.
- Filesystem storage.
- Message broker publisher.
- System clock.
- Random generator.
- Email provider.

Adapter chịu trách nhiệm chuyển dữ liệu giữa mô hình của ứng dụng và giao thức/công nghệ bên ngoài.

### 3.4. Sơ đồ phân tách

```mermaid
flowchart LR
    A["HTTP / CLI / Job"] --> B["Application service"]
    B --> C["Business rules"]
    B --> D["Ports / Interfaces"]
    D --> E["Database adapter"]
    D --> F["HTTP/API adapter"]
    D --> G["Clock / File / Queue adapter"]
    E --> H[("Database")]
    F --> I["External service"]
    G --> J["System resources"]
```

Business rules không cần biết đang dùng PostgreSQL, REST hay một fake repository. Application service kết nối quy tắc với các port; adapter thực hiện giao tiếp cụ thể.

## 4. Functional core và imperative shell

Một mô hình thiết kế thường dùng là **functional core, imperative shell**:

- **Functional core:** phần tính toán/quyết định, nhận dữ liệu và trả kết quả; hạn chế side effect.
- **Imperative shell:** phần điều phối I/O, đọc dữ liệu, gọi dependency và áp dụng kết quả.

Đây là cách tổ chức trách nhiệm, không bắt buộc phải dùng ngôn ngữ lập trình hàm.

### 4.1. Ví dụ: tính phí giao hàng

Quy tắc giả định:

- Đơn giao tiêu chuẩn trong khu vực LOCAL được miễn phí khi tổng sau giảm giá từ 500.000 VND trở lên.
- Nếu thấp hơn ngưỡng, phí là 30.000 VND.
- Khu vực OTHER có phí 50.000 VND.

Phần core:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ShippingInput:
    region: str
    total_after_discount: int
    delivery_type: str


def calculate_shipping_fee(data: ShippingInput) -> int:
    if data.delivery_type != "STANDARD":
        raise ValueError("Unsupported delivery type")

    if data.region == "LOCAL":
        return 0 if data.total_after_discount >= 500_000 else 30_000

    return 50_000
```

Phần này không đọc database, không gọi API và không lấy thời gian hệ thống. Test có thể kiểm tra trực tiếp các lớp dữ liệu và ngưỡng.

### 4.2. Phần shell đọc dữ liệu và điều phối

```python
class CheckoutService:
    def __init__(self, order_repository):
        self.order_repository = order_repository

    def quote_shipping(self, order_id):
        order = self.order_repository.get(order_id)
        if order is None:
            raise LookupError("Order not found")

        data = ShippingInput(
            region=order.region,
            total_after_discount=order.total_after_discount,
            delivery_type=order.delivery_type,
        )
        fee = calculate_shipping_fee(data)

        self.order_repository.update_shipping_fee(order_id, fee)
        return fee
```

Service này:

1. Lấy dữ liệu qua repository.
2. Chuyển dữ liệu thành input cho business rule.
3. Gọi phép tính thuần.
4. Lưu kết quả qua repository.

Test logic không cần dựng repository. Test service cần fake repository để kiểm tra điều phối và persistence request. Adapter SQL thật cần integration test riêng.

## 5. Viết unit test cho logic thuần

Logic thuần phù hợp với unit tests vì:

- Không cần network hoặc database.
- Input được khai báo trực tiếp.
- Output có thể so sánh với expected result.
- Có thể kiểm tra nhiều trường hợp nhanh.
- Failure thường chỉ ra rõ quy tắc nào sai.

### 5.1. Kiểm tra các lớp dữ liệu

```python
import pytest


@pytest.mark.parametrize(
    ("region", "total", "delivery_type", "expected"),
    [
        ("LOCAL", 499_999, "STANDARD", 30_000),
        ("LOCAL", 500_000, "STANDARD", 0),
        ("LOCAL", 500_001, "STANDARD", 0),
        ("OTHER", 100_000, "STANDARD", 50_000),
    ],
)
def test_shipping_fee_by_region_and_threshold(
    region, total, delivery_type, expected
):
    data = ShippingInput(
        region=region,
        total_after_discount=total,
        delivery_type=delivery_type,
    )

    assert calculate_shipping_fee(data) == expected
```

Test bao phủ dưới, bằng và trên ngưỡng, cùng một khu vực khác. Expected result cần dựa trên chính sách đã được phê duyệt; các con số trên chỉ minh họa.

### 5.2. Kiểm tra dữ liệu không hợp lệ

```python
def test_shipping_fee_rejects_unsupported_delivery_type():
    data = ShippingInput(
        region="LOCAL",
        total_after_discount=600_000,
        delivery_type="EXPRESS",
    )

    with pytest.raises(ValueError, match="Unsupported"):
        calculate_shipping_fee(data)
```

Nếu EXPRESS là loại giao hợp lệ trong sản phẩm thật, không được dùng expected này. Phải cập nhật rule theo yêu cầu thay vì giữ ví dụ minh họa.

### 5.3. Kiểm tra bất biến và property

Ngoài các ví dụ cụ thể, có thể kiểm tra thuộc tính:

- Phí không âm.
- Tổng sau giảm giá tăng qua ngưỡng không làm phí tăng nếu chính sách quy định đơn điệu.
- Cùng input luôn cho cùng output.
- Mọi khu vực/loại giao hợp lệ đều có kết quả xác định.

Property-based testing có thể sinh nhiều input để kiểm tra các bất biến. Cần viết property dựa trên quy tắc thật; một property sai vẫn có thể làm hàng nghìn trường hợp pass mà không tạo giá trị.

## 6. Tách clock và thời gian hệ thống

Lấy thời gian hiện tại trực tiếp bên trong logic làm kết quả phụ thuộc đồng hồ máy:

```python
from datetime import datetime, timezone


def is_coupon_valid(coupon):
    now = datetime.now(timezone.utc)
    return coupon.starts_at <= now < coupon.expires_at
```

Test có thể flaky ở thời điểm bắt đầu/hết hạn và khó mô phỏng ngày trong quá khứ hoặc tương lai.

### 6.1. Truyền thời gian vào như dữ liệu

```python
def is_coupon_valid_at(coupon, now):
    return coupon.starts_at <= now < coupon.expires_at
```

Giờ hiện tại trở thành input tường minh. Test có thể kiểm tra:

- Trước thời điểm bắt đầu.
- Đúng thời điểm bắt đầu.
- Trong khoảng hiệu lực.
- Đúng thời điểm hết hạn.
- Sau thời điểm hết hạn.

### 6.2. Dùng clock abstraction ở orchestration

Khi application service cần lấy thời gian, có thể inject clock:

```python
from datetime import datetime, timezone


class SystemClock:
    def now(self):
        return datetime.now(timezone.utc)


class CouponService:
    def __init__(self, coupon_repository, clock):
        self.coupon_repository = coupon_repository
        self.clock = clock

    def validate(self, coupon_id):
        coupon = self.coupon_repository.get(coupon_id)
        if coupon is None:
            return False
        return is_coupon_valid_at(coupon, self.clock.now())
```

Trong unit test, dùng fake clock có thời điểm cố định. Integration test cần xác minh adapter clock nếu có logic đặc thù về timezone hoặc đồng bộ thời gian.

## 7. Tách random và nguồn không xác định

Random có thể cần cho:

- Mã định danh.
- Phân bổ thử nghiệm.
- Chọn mẫu.
- Backoff jitter.
- Sinh dữ liệu test.

Nếu logic nghiệp vụ gọi random toàn cục, test khó tái hiện. Hãy truyền generator hoặc giá trị đã tạo từ bên ngoài vào:

```python
def assign_bucket(random_value, bucket_count):
    if bucket_count <= 0:
        raise ValueError("bucket_count must be positive")
    if not 0 <= random_value < 1:
        raise ValueError("random_value must be in [0, 1)")
    return int(random_value * bucket_count)
```

Phần shell có thể lấy số ngẫu nhiên từ generator được inject rồi truyền vào core. Test core kiểm tra các giá trị 0, gần 1 và biên; test adapter/generator nếu có yêu cầu riêng.

Không nên mock random ở mọi nơi nếu có thể truyền input rõ ràng. Một tham số tường minh thường dễ hiểu và ổn định hơn một patch global.

## 8. Tách filesystem và thao tác file

### 8.1. Không trộn đọc file với quyết định nghiệp vụ

Ví dụ chưa tốt:

```python
import json


def is_customer_eligible(file_path):
    with open(file_path, encoding="utf-8") as file:
        customer = json.load(file)
    return customer["age"] >= 18 and customer["status"] == "ACTIVE"
```

Hàm này vừa đọc file vừa quyết định eligibility. Test logic phải tạo file, kiểm tra encoding và xử lý lỗi filesystem dù mục tiêu chỉ là kiểm tra quy tắc.

### 8.2. Tách parser và business rule

```python
def parse_customer(payload):
    return {
        "age": int(payload["age"]),
        "status": str(payload["status"]),
    }


def is_customer_eligible(customer):
    return customer["age"] >= 18 and customer["status"] == "ACTIVE"
```

Adapter đọc file và parse nội dung; business rule nhận object đã chuẩn hóa. Có thể kiểm thử riêng:

- Parser: dữ liệu thiếu, sai kiểu, encoding và format.
- Business rule: tuổi, trạng thái và điều kiện biên.
- Adapter: đọc đúng path, quyền và lỗi filesystem.

Tách parser không có nghĩa bỏ qua kiểm thử format. Cần kiểm tra ranh giới dữ liệu thực tế để đảm bảo mapping đúng.

## 9. Tách network và dịch vụ bên ngoài

Business logic không nên tự tạo HTTP client hoặc tự chọn URL production. Hãy định nghĩa một port thể hiện khả năng cần dùng:

```python
class TaxCalculator:
    def calculate(self, region, taxable_amount):
        raise NotImplementedError


class CheckoutService:
    def __init__(self, tax_calculator):
        self.tax_calculator = tax_calculator

    def quote(self, region, subtotal):
        tax = self.tax_calculator.calculate(region, subtotal)
        return {
            "subtotal": subtotal,
            "tax": tax,
            "total": subtotal + tax,
        }
```

TaxCalculator là port ở mức ứng dụng. Một HTTP adapter có thể gọi dịch vụ thuế thật; fake hoặc stub có thể cung cấp giá trị xác định cho unit test.

### 9.1. Test logic và orchestration

Test logic quote:

```python
def test_quote_adds_tax_to_subtotal():
    calculator = FixedTaxCalculator()
    service = TaxQuoteService(calculator)
    result = service.quote("LOCAL", 100_000)

    assert result["total"] == result["subtotal"] + result["tax"]
    assert result == {
        "subtotal": 100_000,
        "tax": 8_000,
        "total": 108_000,
    }
```

Trong dự án thực tế, gọi CheckoutService với fake TaxCalculator và kiểm tra output. Test này xác minh cách service kết hợp kết quả theo contract.

### 9.2. Test adapter riêng

Adapter HTTP cần kiểm tra:

- URL/path và method.
- Header, authentication và payload.
- Mapping response thành model ứng dụng.
- HTTP error, timeout và malformed response.
- Retry/backoff theo chính sách.
- TLS/certificate và cấu hình endpoint trong môi trường phù hợp.

Dùng mock HTTP client để kiểm tra mapping ở unit/component level; dùng sandbox hoặc contract/integration test để xác minh giao tiếp thật. Không coi mock HTTP là bằng chứng provider hoạt động.

## 10. Dependency injection và ports/adapters

**Dependency injection (DI)** là cách cung cấp dependency từ bên ngoài thay vì để component tự tạo và quản lý mọi dependency cụ thể.

Ví dụ:

```python
class InvoiceService:
    def __init__(self, repository, clock, id_generator):
        self.repository = repository
        self.clock = clock
        self.id_generator = id_generator

    def create(self, customer_id, amount):
        invoice = {
            "id": self.id_generator.new_id(),
            "customer_id": customer_id,
            "amount": amount,
            "created_at": self.clock.now(),
        }
        self.repository.save(invoice)
        return invoice
```

Production composition có thể cung cấp SQL repository, system clock và ID generator thật. Test có thể cung cấp fake repository, fixed clock và deterministic ID generator.

### 10.1. Constructor injection

Dependency được truyền qua constructor:

- Dễ thấy component cần gì.
- Dễ tạo test fixture.
- Không cần patch global.
- Có thể kiểm tra thiếu dependency ngay khi khởi tạo.

Đây thường là lựa chọn rõ ràng khi dependency là bắt buộc.

### 10.2. Function parameter injection

Với hàm nhỏ, có thể truyền trực tiếp dữ liệu hoặc function cần thiết:

```python
def create_expiry(now, lifetime):
    return now + lifetime
```

Không cần tạo interface/class chỉ để truyền một giá trị nếu tham số đơn giản đã đủ.

### 10.3. Ports and adapters

Trong kiến trúc ports/adapters:

- Port mô tả khả năng mà ứng dụng cần.
- Adapter triển khai port bằng công nghệ cụ thể.
- Core phụ thuộc abstraction/contract, không phụ thuộc chi tiết database hoặc HTTP library.

Ví dụ:

```mermaid
flowchart TB
    A["Application / domain core"] --> B["OrderRepository port"]
    A --> C["PaymentGateway port"]
    A --> D["Clock port"]
    B --> E["SQL adapter"]
    C --> F["HTTP payment adapter"]
    D --> G["System clock adapter"]
    B -. test .-> H["Fake repository"]
    C -. test .-> I["Stub / mock gateway"]
    D -. test .-> J["Fixed clock"]
```

Mục tiêu là tạo ranh giới thay thế được. Không cần xây dựng framework dependency injection phức tạp cho một ứng dụng nhỏ.

## 11. Kiểm thử orchestration với fake và mock

Sau khi logic được tách, application service vẫn cần test vì nó điều phối các bước.

### 11.1. Fake repository

Fake repository có thể giữ dữ liệu trong bộ nhớ để kiểm tra:

- Service đọc đúng entity.
- Service gọi business rule với dữ liệu phù hợp.
- Kết quả được gửi tới repository để lưu.
- Trường hợp không tìm thấy entity được xử lý đúng.

Giới hạn: fake không chứng minh SQL, transaction, constraint hoặc concurrency của database thật.

### 11.2. Mock collaborator khi tương tác là contract

Mock phù hợp khi cần xác minh:

- Payment gateway nhận đúng amount/currency.
- Email service không được gọi nếu validation fail.
- Publisher nhận event với đúng định danh.
- Repository được yêu cầu lưu kết quả theo contract.

Không mock mọi method chỉ để test cấu trúc gọi hàm. Ưu tiên state khi kết quả đủ chứng minh hành vi.

### 11.3. Ví dụ service với fake dependency

```python
class FakeOrderRepository:
    def __init__(self, orders=None):
        self.orders = dict(orders or {})
        self.updated_fees = {}

    def get(self, order_id):
        return self.orders.get(order_id)

    def update_shipping_fee(self, order_id, fee):
        self.updated_fees[order_id] = fee


class FixedTaxCalculator:
    def calculate(self, region, taxable_amount):
        return 8_000


class TaxQuoteService:
    def __init__(self, tax_calculator):
        self.tax_calculator = tax_calculator

    def quote(self, region, subtotal):
        tax = self.tax_calculator.calculate(region, subtotal)
        return {
            "subtotal": subtotal,
            "tax": tax,
            "total": subtotal + tax,
        }


def test_checkout_service_persists_calculated_fee():
    order = {
        "region": "LOCAL",
        "total_after_discount": 500_000,
        "delivery_type": "STANDARD",
    }
    repository = FakeOrderRepository({"ORD-200": order})
    service = CheckoutService(repository)

    fee = service.quote_shipping("ORD-200")

    assert fee == 0
    assert repository.updated_fees["ORD-200"] == 0
```

Ví dụ minh họa giả định CheckoutService chỉ cần repository cho thao tác này. Trong code thực tế, không truyền dependency không sử dụng; cấu trúc constructor nên phản ánh đúng trách nhiệm.

## 12. Integration tests vẫn cần thiết

Tách logic khỏi I/O giúp unit test dễ hơn, nhưng không loại bỏ nhu cầu kiểm tra adapter và tích hợp thật.

### 12.1. Những rủi ro unit test không chứng minh

- SQL query sai hoặc mapping ORM sai.
- Migration thiếu hoặc schema không tương thích.
- Transaction không rollback/commit như mong đợi.
- HTTP serialization hoặc authentication sai.
- TLS, DNS, network và timeout cấu hình sai.
- Broker không nhận message hoặc consumer không xử lý.
- Filesystem permission hoặc encoding khác môi trường.

### 12.2. Phân bổ bằng chứng

| Loại test | Phần chạy thật | Phần có thể thay thế | Mục tiêu |
| --- | --- | --- | --- |
| Unit | Business logic | Không cần I/O | Quy tắc và biên |
| Component | Application service | Fake/mock ports | Orchestration và interaction |
| Adapter integration | Adapter + dependency test | Hạ tầng ngoài không thuộc scope | Mapping, query, protocol và config |
| System integration | Nhiều service | Sandbox cho provider ngoài | Contract và luồng tích hợp |
| System/acceptance | Luồng ứng dụng đại diện | Chỉ simulator ở nơi cần kiểm soát | Hành vi end-to-end |

Đặt test ở cấp thấp nhất có thể chứng minh claim ổn định, nhưng bổ sung integration tests cho rủi ro tại ranh giới.

## 13. Các dấu hiệu thiết kế chưa dễ kiểm thử

Một component có thể khó kiểm thử nếu:

- Hàm nghiệp vụ tự mở kết nối database hoặc HTTP client.
- Constructor tự tạo nhiều dependency cụ thể.
- Hàm đọc clock hoặc random toàn cục ở nhiều nơi.
- Logic phụ thuộc biến môi trường mà không có cấu hình tường minh.
- Một hàm vừa parse, validate, tính toán, ghi file và gửi event.
- Side effect không có ranh giới hoặc không có điểm quan sát.
- Test cần khởi động toàn bộ hệ thống chỉ để kiểm tra một quy tắc nhỏ.
- Test phải patch nhiều module hoặc singleton để kiểm soát đầu vào.
- Không thể tái tạo dữ liệu/trạng thái đã gây ra failure.

### 13.1. Câu hỏi review testability

- Có thể gọi logic với dữ liệu trong bộ nhớ mà không cần network không?
- Cùng input có cho cùng kết quả không?
- Có thể kiểm soát clock, random và ID generator không?
- Dependency có được nhìn thấy qua constructor/parameter không?
- Có thể thay adapter bằng fake ở test component không?
- Side effect có thể quan sát và xác minh tại một boundary rõ không?
- Có integration test cho adapter thật không?

## 14. Tránh abstraction quá mức

Tách trách nhiệm không có nghĩa tạo interface cho mọi class hoặc wrapper cho mọi phép tính.

### 14.1. Khi abstraction có ích

- Dependency là tài nguyên bên ngoài hoặc có thể thay đổi theo môi trường.
- Cần fake/stub để kiểm soát hành vi trong test.
- Có nhiều implementation hợp lệ.
- Ranh giới cần được contract-test.
- Việc thay thế giúp cô lập side effect và tăng khả năng chẩn đoán.

### 14.2. Khi abstraction không cần thiết

- Một hàm thuần nhận input và trả output đơn giản.
- Một giá trị có thể truyền qua tham số.
- Wrapper không thêm contract hoặc khả năng thay thế.
- Interface chỉ có một implementation và không tạo ranh giới có ý nghĩa.
- Test mock một lớp nội bộ chỉ để xác minh cách nó gọi lớp nội bộ khác.

Ưu tiên thiết kế nhỏ và dễ hiểu. Chỉ thêm port/interface khi nó tạo ra ranh giới thực sự có ích cho kiến trúc, thay thế dependency hoặc kiểm thử.

## 15. Ví dụ tổng hợp: tạo hóa đơn

Yêu cầu minh họa:

- Hóa đơn có mã duy nhất.
- Ngày tạo lấy theo thời điểm UTC.
- Số tiền phải lớn hơn 0.
- Hóa đơn được lưu trước khi trả kết quả.

### 15.1. Tách quy tắc nghiệp vụ

```python
def validate_invoice_amount(amount):
    if amount <= 0:
        raise ValueError("Invoice amount must be positive")


def build_invoice(invoice_id, customer_id, amount, created_at):
    validate_invoice_amount(amount)
    return {
        "id": invoice_id,
        "customer_id": customer_id,
        "amount": amount,
        "created_at": created_at,
        "status": "DRAFT",
    }
```

### 15.2. Điều phối dependency

```python
class InvoiceApplicationService:
    def __init__(self, repository, clock, id_generator):
        self.repository = repository
        self.clock = clock
        self.id_generator = id_generator

    def create(self, customer_id, amount):
        invoice = build_invoice(
            invoice_id=self.id_generator.new_id(),
            customer_id=customer_id,
            amount=amount,
            created_at=self.clock.now(),
        )
        self.repository.save(invoice)
        return invoice
```

### 15.3. Test logic

```python
def test_build_invoice_creates_draft_with_expected_values():
    created_at = "2026-12-01T10:00:00Z"

    invoice = build_invoice(
        invoice_id="INV-001",
        customer_id="CUS-001",
        amount=250_000,
        created_at=created_at,
    )

    assert invoice == {
        "id": "INV-001",
        "customer_id": "CUS-001",
        "amount": 250_000,
        "created_at": created_at,
        "status": "DRAFT",
    }
```

### 15.4. Test orchestration

Fake repository, fixed clock và deterministic ID generator có thể xác minh:

- Service lấy ID từ generator.
- Service lấy thời gian từ clock.
- Service lưu invoice đúng một lần theo contract.
- Kết quả trả về tương ứng với invoice được tạo.

### 15.5. Integration test

Với repository SQL thật, kiểm tra:

- Mapping field và kiểu dữ liệu.
- Constraint/unique ID.
- Transaction commit.
- Truy vấn đọc lại.
- Migration tương ứng.

Như vậy, mỗi cấp test có mục tiêu riêng; không cần khởi động database thật cho mọi trường hợp kiểm tra phép tính.

## 16. Quy trình cải thiện một component khó kiểm thử

1. **Xác định hành vi:** viết rõ quy tắc nghiệp vụ và tác động phụ cần có.
2. **Lập danh sách I/O:** database, network, file, clock, random, queue, environment và provider.
3. **Tìm logic thuần:** xác định phép tính/quyết định có thể nhận input rõ và trả output.
4. **Tách ranh giới:** chuyển I/O sang adapter hoặc application shell.
5. **Làm dependency tường minh:** truyền qua constructor, parameter hoặc port phù hợp.
6. **Viết unit tests:** kiểm tra logic, biên, negative cases và invariant.
7. **Viết component tests:** dùng fake/mock để xác minh orchestration và tương tác có ý nghĩa.
8. **Viết integration tests:** xác minh adapter, protocol, persistence và transaction thật.
9. **Đánh giá độ phức tạp:** bỏ abstraction không tạo giá trị; giữ ranh giới có ích.
10. **Theo dõi:** xem test có nhanh, ổn định, dễ chẩn đoán và bảo trì không.

## 17. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Business function tự gọi database | Unit test cần database hoặc patch phức tạp | Truyền dữ liệu qua input/repository port |
| Lấy clock thật trong logic | Test phụ thuộc thời điểm và timezone | Truyền thời gian hoặc inject clock |
| Gọi random toàn cục | Failure khó tái hiện | Inject generator/seed hoặc truyền giá trị |
| Hàm vừa parse vừa tính vừa ghi file | Nhiều loại lỗi trộn lẫn | Tách parser, core rule và adapter |
| Mock mọi dependency | Không còn kiểm tra tích hợp cần thiết | Chọn fake/mock theo mục tiêu, thêm integration tests |
| Không có integration test | Adapter sai nhưng unit tests vẫn pass | Kiểm tra DB/API/broker thật ở ranh giới |
| Tạo interface cho mọi hàm | Tăng độ phức tạp không cần thiết | Chỉ abstraction tại boundary có ý nghĩa |
| Chuyển I/O sang wrapper nhưng giữ global dependency | Test vẫn khó cô lập | Làm dependency tường minh và kiểm soát lifecycle |
| Test chỉ kiểm tra lời gọi repository | Không biết dữ liệu/quy tắc cuối có đúng không | Kiểm tra state/hậu điều kiện phù hợp |
| Dùng fake thay cho database rồi tuyên bố transaction đúng | Bằng chứng vượt phạm vi | Integration test với database/transaction thật |

## 18. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Nhận diện I/O

Một hàm tính hạn thanh toán vừa đọc invoice từ DB, lấy giờ hiện tại, tính số ngày còn lại và gửi email nhắc.

**Câu hỏi:** Có những trách nhiệm nào? Nên tách ra sao?

**Đáp án gợi ý:** Tách repository đọc invoice, clock cung cấp thời điểm, hàm thuần tính hạn/còn bao lâu, application service quyết định có gửi nhắc, notification adapter gửi email. Test logic kiểm tra biên thời gian; component test kiểm tra điều phối; integration test kiểm tra DB/provider khi cần.

### Bài tập 2 — Tách logic tính phí

Một service gọi API shipping để lấy đơn rồi tính phí theo khu vực và tổng tiền.

**Câu hỏi:** Phần nào là core, phần nào là adapter/orchestration?

**Đáp án gợi ý:** API client là adapter; service đọc dữ liệu và chuyển thành input là orchestration; quy tắc phí là core function. Test core dùng input trực tiếp; test adapter xác minh HTTP mapping; test service dùng fake repository/client.

### Bài tập 3 — Clock

Test coupon hết hạn lúc nửa đêm nhưng kết quả thay đổi theo máy chạy CI.

**Câu hỏi:** Cách sửa bền vững?

**Đáp án gợi ý:** Dùng UTC và truyền thời điểm vào hàm kiểm tra; hoặc inject clock. Viết test trước/bằng/sau thời điểm hết hạn theo quy tắc biên. Không dùng sleep chờ tới thời điểm thật.

### Bài tập 4 — Database

Unit test tính tổng tiền phải khởi động database và seed 100 bản ghi.

**Câu hỏi:** Thiết kế có vấn đề gì?

**Đáp án gợi ý:** Logic tính tổng đang phụ thuộc dữ liệu persistence không cần thiết. Đọc dữ liệu qua repository ở application layer, truyền danh sách dòng hàng vào hàm thuần. Giữ integration test riêng để xác minh truy vấn và mapping.

### Bài tập 5 — Dependency injection

Một class tự tạo HTTP client và đọc URL từ biến môi trường trong constructor.

**Câu hỏi:** Vì sao khó kiểm thử? Có thể thay đổi thế nào?

**Đáp án gợi ý:** Class bị gắn với network/config cụ thể và khó thay dependency. Tạo HTTP adapter ở composition root, truyền port/client qua constructor; kiểm tra logic với fake và adapter riêng với HTTP test/sandbox.

### Bài tập 6 — Abstraction quá mức

Một hàm cộng hai số được bọc qua bốn interface chỉ để mock.

**Câu hỏi:** Có cần giữ cấu trúc đó không?

**Đáp án gợi ý:** Không nếu không có ranh giới hoặc khả năng thay thế thực sự. Giữ hàm thuần đơn giản và test trực tiếp. Abstraction chỉ nên xuất hiện khi có dependency hoặc contract đáng quản lý.

### Bài tập 7 — Side effect

Unit test dùng mock repository và xác minh save được gọi, nhưng không có test đọc lại dữ liệu từ database.

**Câu hỏi:** Bằng chứng còn thiếu là gì?

**Đáp án gợi ý:** Chưa chứng minh adapter SQL mapping, constraint, transaction và query hoạt động. Bổ sung integration test với database phù hợp; không cần chuyển toàn bộ unit suite sang DB thật.

### Bài tập 8 — Phân chia test level

Một chức năng tạo hóa đơn cần mã duy nhất, thời gian UTC, lưu DB và phát event.

**Câu hỏi:** Phân bổ kiểm thử thế nào?

**Đáp án gợi ý:**

- Unit: validate amount và build invoice với ID/time đầu vào.
- Component: orchestration dùng fake repository, fixed clock và ID generator; xác minh publish request.
- Integration: repository SQL, transaction và outbox.
- System integration: broker/consumer nhận event theo contract.
- Acceptance: người dùng tạo và xem hóa đơn trong workflow.

## 19. Checklist đánh giá testability

### Logic nghiệp vụ

- [ ] Quy tắc có thể gọi với input tường minh.
- [ ] Cùng input/quy tắc cho kết quả xác định.
- [ ] Không tự truy cập database, network hoặc filesystem.
- [ ] Không đọc clock/random/global state một cách ẩn.
- [ ] Có thể kiểm tra biên, negative cases và invariant trực tiếp.

### Ranh giới I/O

- [ ] Dependency được nhìn thấy qua parameter, constructor hoặc port.
- [ ] Adapter chịu trách nhiệm giao thức và mapping.
- [ ] Side effect có điểm quan sát rõ.
- [ ] Có thể thay dependency bằng fake/stub trong test component.
- [ ] Adapter thật có integration/contract tests phù hợp.

### Chất lượng kiểm thử

- [ ] Unit test tập trung vào business rule.
- [ ] Component test kiểm tra orchestration và interaction có ý nghĩa.
- [ ] Integration test xác minh persistence/protocol/transaction.
- [ ] Test data và clock có thể kiểm soát, tái tạo.
- [ ] Failure có thể phân loại theo logic, orchestration, adapter hoặc môi trường.

### Độ đơn giản của thiết kế

- [ ] Không tạo interface/wrapper chỉ để mock mà không có lợi ích rõ.
- [ ] Không mock chi tiết nội bộ không thuộc contract.
- [ ] Không đưa logic nghiệp vụ vào adapter.
- [ ] Không diễn giải fake test thành bằng chứng tích hợp thật.

---

## Ghi nhớ

Tách tính toán nghiệp vụ khỏi I/O giúp quy tắc trở nên xác định, dễ quan sát và dễ kiểm thử. Business logic nên nhận dữ liệu rõ ràng và trả kết quả; application service điều phối; adapter xử lý database, network, file, queue, clock và tài nguyên cụ thể. Dependency injection và ports/adapters tạo ranh giới để thay dependency bằng fake hoặc stub trong test. Unit tests kiểm tra logic và biên; component tests kiểm tra orchestration; integration tests xác minh adapter và tài nguyên thật. Đừng mock mọi thứ hoặc tạo abstraction không cần thiết: hãy giữ thiết kế nhỏ, làm dependency tường minh và đặt bằng chứng ở đúng cấp độ. **Một thiết kế dễ kiểm thử là thiết kế cho phép xác minh quy tắc mà không phải dựng cả thế giới bên ngoài, đồng thời vẫn có test riêng cho những ranh giới I/O thật.**
