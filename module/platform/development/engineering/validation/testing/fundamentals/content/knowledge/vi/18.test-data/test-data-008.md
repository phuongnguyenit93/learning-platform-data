# Dữ liệu cố định, dữ liệu sinh tự động và khả năng tái hiện

Một nhóm kiểm thử dịch vụ đặt vé chạy test thanh toán trên máy của tester và nhận được kết quả đúng. Khi pipeline CI chạy cùng test, một số lần chạy thất bại vì dữ liệu booking đã tồn tại, mã khuyến mãi đã hết lượt hoặc hai test dùng chung một tài khoản. Nhóm bật cơ chế sinh dữ liệu ngẫu nhiên để tránh trùng, nhưng khi một lần chạy phát hiện lỗi làm tròn tiền, họ không thể tái tạo vì không lưu seed và các giá trị đã sinh.

Tình huống này cho thấy dữ liệu kiểm thử ảnh hưởng trực tiếp đến độ tin cậy của kết quả. Dữ liệu cố định giúp kiểm soát các trường hợp quan trọng và tạo expected rõ ràng. Dữ liệu sinh tự động giúp tạo nhiều biến thể, giảm công chuẩn bị thủ công và hỗ trợ kiểm tra các tổ hợp khó liệt kê. Tuy nhiên, nếu dữ liệu thay đổi ngoài kiểm soát hoặc không thể tái tạo, test có thể flaky và defect khó điều tra.

Bài học thuộc chương **Dữ liệu kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung tập trung vào cách chọn dữ liệu cố định, dữ liệu sinh tự động và cách thiết kế để một lần kiểm thử có thể tái hiện. Người học sẽ biết kết hợp fixture, factory, seed, generator, dữ liệu tổng hợp, reset và metadata của lần chạy để tạo dữ liệu phù hợp với mục tiêu, an toàn và có thể lặp lại.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của test data đối với mục tiêu, expected result và khả năng tái hiện.
2. Phân biệt dữ liệu cố định, dữ liệu sinh tự động, dữ liệu ngẫu nhiên và dữ liệu tổng hợp.
3. Chọn chiến lược dữ liệu theo loại test, rủi ro, tần suất chạy và yêu cầu tái lập.
4. Thiết kế fixture và factory để tạo trạng thái nghiệp vụ nhất quán.
5. Dùng seed và metadata để tái tạo dữ liệu sinh tự động.
6. Kết hợp dữ liệu điển hình, dữ liệu biên, dữ liệu bất thường và dữ liệu khối lượng lớn.
7. Cô lập dữ liệu giữa test, hỗ trợ chạy song song và cleanup an toàn.
8. Bảo vệ dữ liệu cá nhân, bí mật và dữ liệu nghiệp vụ khi chuẩn bị môi trường kiểm thử.
9. Điều tra lỗi bằng cách lưu input, seed, phiên bản generator, trạng thái ban đầu và môi trường.
10. Đánh giá khi nào nên dùng bộ dữ liệu cố định, khi nào nên sinh dữ liệu và cách phối hợp hai phương pháp.

## 2. Vì sao dữ liệu kiểm thử quan trọng?

**Test data (dữ liệu kiểm thử)** là các giá trị, bản ghi, tệp, sự kiện hoặc trạng thái được dùng để thiết lập và thực hiện một phép kiểm thử. Dữ liệu có thể là đầu vào trực tiếp, dữ liệu tham chiếu, dữ liệu đã lưu trong hệ thống hoặc dữ liệu được tạo trong quá trình chạy.

Dữ liệu quyết định những nhánh nào được thực thi và liệu test có thể phân biệt hành vi đúng với hành vi sai hay không. Một test case có expected result đúng nhưng dữ liệu không kích hoạt điều kiện cần kiểm tra vẫn có thể pass mà không cung cấp bằng chứng hữu ích.

Ví dụ, mục tiêu là xác minh mã giảm giá không áp dụng cho phí giao hàng. Nếu phí giao bằng 0, công thức đúng và công thức sai có thể tạo cùng tổng tiền. Dữ liệu đó không phân biệt được hai cách triển khai. Dùng phí giao dương sẽ làm sai lệch dễ lộ hơn.

### 2.1. Dữ liệu phải phục vụ mục tiêu kiểm thử

Trước khi chuẩn bị dữ liệu, hãy trả lời:

- Hành vi, quy tắc hoặc rủi ro nào cần kiểm tra?
- Trạng thái ban đầu nào phải có?
- Giá trị nào làm lộ khác biệt giữa hành vi đúng và sai?
- Expected result được tính hoặc xác nhận từ đâu?
- Dữ liệu cần tồn tại trước test hay được tạo trong test?
- Dữ liệu có thể được dùng lại hay cần duy nhất cho từng lần chạy?
- Có dữ liệu nhạy cảm hoặc tác động ngoài ý muốn không?
- Sau khi test hoàn tất, dữ liệu cần giữ lại, reset hay xóa?

Không nên tạo dữ liệu trước rồi mới tìm cách dùng nó cho test. Bắt đầu từ test condition và expected giúp tránh dữ liệu thừa, thiếu hoặc không phân biệt được lỗi.

### 2.2. Các thuộc tính của dữ liệu kiểm thử tốt

| Thuộc tính | Ý nghĩa |
|---|---|
| **Relevant – phù hợp** | Kích hoạt đúng điều kiện cần kiểm tra |
| **Valid – hợp lệ theo mục đích** | Đáp ứng ràng buộc miền dữ liệu khi test luồng hợp lệ |
| **Discriminating – có khả năng phân biệt** | Làm cho hành vi đúng và sai tạo kết quả khác nhau |
| **Reproducible – tái tạo được** | Có thể tạo lại cùng trạng thái/dữ liệu khi cần |
| **Isolated – cô lập** | Không bị test khác hoặc người dùng khác làm thay đổi ngoài ý muốn |
| **Safe – an toàn** | Không làm phát sinh giao dịch thật, rò rỉ bí mật hoặc ảnh hưởng dữ liệu ngoài phạm vi |
| **Traceable – truy vết được** | Biết dữ liệu đến từ đâu, thuộc test/run nào và được tạo như thế nào |
| **Maintainable – dễ duy trì** | Có thể cập nhật theo schema và quy tắc sản phẩm |

Không phải dữ liệu nào cũng cần mọi thuộc tính ở cùng mức. Ví dụ, exploratory test có thể dùng dữ liệu linh hoạt, nhưng khi phát hiện defect thì cần lưu đủ dữ liệu và điều kiện để tái hiện.

## 3. Phân biệt các loại dữ liệu

Các thuật ngữ “cố định”, “sinh tự động”, “ngẫu nhiên” và “tổng hợp” mô tả các khía cạnh khác nhau. Một tập dữ liệu có thể vừa được sinh tự động, vừa là dữ liệu tổng hợp, vừa có thể tái tạo bằng seed.

| Loại | Mô tả | Ví dụ |
|---|---|---|
| **Fixed/static test data** | Bộ giá trị hoặc fixture được xác định trước và kiểm soát phiên bản | Tài khoản ACTIVE, booking PENDING, giá trị hóa đơn đã biết |
| **Generated test data** | Dữ liệu được tạo bằng code, factory, generator hoặc script | Tạo 500 khách hàng với địa chỉ và đơn hàng hợp lệ |
| **Randomized data** | Dữ liệu được chọn hoặc biến đổi theo cơ chế ngẫu nhiên | Sinh chuỗi Unicode, số tiền hoặc trạng thái ngẫu nhiên |
| **Seeded random data** | Dữ liệu ngẫu nhiên nhưng dùng seed để có thể tái tạo | Generator với seed 84721 tạo cùng chuỗi đầu vào |
| **Synthetic data** | Dữ liệu nhân tạo, không đại diện trực tiếp cho bản ghi cá nhân thật | Khách hàng giả lập với tên, email và giao dịch thử |
| **Masked/anonymized data** | Dữ liệu có nguồn gốc từ dữ liệu thật nhưng đã được biến đổi/ẩn danh theo phương pháp được phê duyệt | Bộ dữ liệu production đã loại bỏ hoặc biến đổi thông tin định danh |
| **Production-like data** | Dữ liệu có cấu trúc/phân bố gần với production, không nhất thiết là dữ liệu thật | Dataset tổng hợp có phân bố đơn hàng theo tháng tương tự |

### 3.1. Dữ liệu cố định (fixed test data)

Dữ liệu cố định là các giá trị hoặc fixture được chuẩn bị trước, có tên/ID rõ và được dùng lại trong những lần chạy có kiểm soát.

Ví dụ:

- customer_active_01: khách hàng đang hoạt động.
- customer_locked_01: khách hàng bị khóa.
- booking_pending_01: booking chưa thanh toán.
- booking_paid_01: booking đã thanh toán.
- coupon_limit_reached: mã khuyến mãi đã hết lượt.
- price_rounding_case_01: bộ dữ liệu dùng để kiểm tra làm tròn.

Ưu điểm:

- Expected dễ xác định và review.
- Kết quả dễ tái tạo.
- Dễ dùng cho test hồi quy quan trọng.
- Phù hợp với các tình huống biên, trạng thái đặc biệt và defect lịch sử.
- Dễ giải thích cho tester và chuyên gia nghiệp vụ.

Hạn chế:

- Có thể thiếu đa dạng nếu chỉ có vài bộ dữ liệu.
- Dễ bị dùng chung và thay đổi giữa các test.
- Có thể lỗi thời khi schema hoặc quy tắc nghiệp vụ thay đổi.
- Có thể không đại diện cho khối lượng/phân bố dữ liệu thực tế.
- Nhiều test chạy song song có thể tranh chấp cùng bản ghi.

### 3.2. Dữ liệu sinh tự động (generated test data)

Dữ liệu sinh tự động được tạo trong quá trình chuẩn bị hoặc thực thi bằng factory, builder, fixture, script, generator hay công cụ chuyên dụng.

Ví dụ:

- Sinh 10.000 booking với phân bố trạng thái xác định.
- Tạo tài khoản mới cho từng test run.
- Sinh địa chỉ, tên, email và số điện thoại giả lập.
- Tạo nhiều dòng hàng với số lượng và giá khác nhau.
- Sinh sự kiện theo thứ tự hoặc thời điểm được điều khiển.

Ưu điểm:

- Tạo được số lượng lớn và nhiều biến thể.
- Giảm phụ thuộc vào dữ liệu dùng chung.
- Dễ tạo dữ liệu theo trạng thái/quan hệ cần thiết.
- Có thể tạo dữ liệu riêng cho từng test và chạy song song.
- Có thể kiểm tra các trường hợp khó liệt kê bằng tay.

Hạn chế:

- Generator có thể tạo dữ liệu không hợp lệ hoặc không đại diện.
- Nếu không lưu seed/input, lỗi khó tái tạo.
- Factory phức tạp có thể che giấu tiền điều kiện.
- Dữ liệu được sinh không có oracle rõ có thể làm test chỉ kiểm tra “không crash”.
- Generator có thể thay đổi kết quả khi nâng cấp phiên bản.

### 3.3. Dữ liệu ngẫu nhiên và dữ liệu có seed

Ngẫu nhiên giúp khám phá nhiều tổ hợp, nhưng mỗi lần chạy có thể tạo input khác nhau. **Seed** là giá trị khởi tạo bộ sinh số ngẫu nhiên. Khi thuật toán, phiên bản generator và seed giống nhau, chuỗi dữ liệu thường có thể tái tạo.

Ví dụ:

~~~python
import random

def generate_amounts(seed: int, count: int) -> list[int]:
    rng = random.Random(seed)
    return [rng.randint(1, 2_000_000) for _ in range(count)]

first = generate_amounts(seed=84721, count=5)
second = generate_amounts(seed=84721, count=5)

assert first == second
~~~

Seed không đủ để tái tạo nếu:

- Thuật toán generator hoặc phiên bản thư viện đã đổi.
- Thứ tự gọi hàm random khác.
- Nhiều worker dùng chung một random generator.
- Các nguồn ngẫu nhiên khác (clock, UUID, hệ thống ngoài) không được kiểm soát.
- Dữ liệu phụ thuộc trạng thái môi trường hoặc thứ tự xử lý.

Vì vậy, khi test fail, cần lưu seed cùng phiên bản code/generator, input thực tế và metadata của run.

### 3.4. Dữ liệu tổng hợp và dữ liệu ẩn danh

**Synthetic data** được tạo nhân tạo để phục vụ test, có thể mô phỏng cấu trúc và phân bố nghiệp vụ mà không cần sao chép hồ sơ cá nhân thật.

**Masked/anonymized data** có thể bắt nguồn từ dữ liệu thật đã được biến đổi. Việc thay thế tên hoặc email không tự động bảo đảm ẩn danh: các trường kết hợp, ID, thời gian và giá trị hiếm vẫn có thể nhận diện một cá nhân.

Ưu tiên dữ liệu tổng hợp khi có thể. Nếu dùng dữ liệu có nguồn gốc production, phải tuân thủ chính sách tổ chức, quyền truy cập, quy trình biến đổi và đánh giá nguy cơ tái nhận diện. Không sao chép dữ liệu nhạy cảm vào môi trường test chỉ vì tiện lợi.

## 4. Khi nào dùng dữ liệu cố định?

Dữ liệu cố định phù hợp khi cần kiểm tra một tập trường hợp có ý nghĩa ổn định và expected result được biết trước.

### 4.1. Các tình huống phù hợp

- Smoke test và regression test quan trọng.
- Giá trị biên đã biết.
- Trạng thái nghiệp vụ đặc biệt.
- Quy tắc tính toán cần expected chính xác.
- Kiểm tra quyền với các vai trò và chủ sở hữu được xác định.
- Tái hiện defect đã xảy ra.
- Bộ dữ liệu tham chiếu/golden dataset.
- Kiểm tra migration hoặc tương thích với dữ liệu cũ.

### 4.2. Ví dụ bộ fixture đặt vé

| Fixture ID | Trạng thái | Mục đích |
|---|---|---|
| customer_active | ACTIVE | Luồng khách bình thường |
| customer_locked | LOCKED | Kiểm tra từ chối truy cập |
| trip_with_seats | Còn ghế | Luồng đặt vé thành công |
| trip_last_seat | Còn đúng một ghế | Kiểm tra tranh chấp tài nguyên |
| booking_pending | PENDING | Thanh toán hoặc hết hạn |
| booking_paid | PAID | Kiểm tra hủy/hoàn theo chính sách |
| coupon_valid | Còn hiệu lực | Kiểm tra giảm giá |
| coupon_exhausted | Hết lượt | Kiểm tra từ chối mã |

Các fixture cần có cách reset. Nếu một test thay đổi trip_last_seat thành hết ghế, test tiếp theo không được giả định fixture vẫn còn một ghế nếu chưa khôi phục.

### 4.3. Ưu điểm của fixture có tên

Tên mô tả trạng thái và mục đích giúp test dễ đọc:

~~~python
def test_locked_customer_cannot_login(api_client, customer_locked):
    response = api_client.login(
        customer_locked.username,
        customer_locked.test_password,
    )

    assert response.status_code == 403
    assert response.access_token is None
~~~

Tên customer_locked diễn đạt tiền điều kiện tốt hơn một ID khó hiểu như user_4821. Tuy nhiên, fixture vẫn cần xác minh trạng thái LOCKED và expected status code phải lấy từ contract thật.

### 4.4. Quản lý thay đổi fixture

Khi quy tắc hoặc schema thay đổi:

1. Xác định test nào dùng fixture.
2. Xác nhận fixture còn phản ánh đúng trạng thái nghiệp vụ.
3. Cập nhật fixture và test basis cùng lúc khi cần.
4. Chạy lại các test liên quan.
5. Version hóa dữ liệu tham chiếu nếu cần giữ khả năng so sánh.

Không âm thầm sửa fixture dùng chung để làm một test pass; việc đó có thể làm thay đổi tiền điều kiện của nhiều test khác.

## 5. Khi nào dùng dữ liệu sinh tự động?

Dữ liệu sinh tự động phù hợp khi cần nhiều biến thể, khối lượng lớn, ID duy nhất hoặc trạng thái phức tạp.

### 5.1. Các tình huống phù hợp

- Performance/load/volume testing.
- Kiểm tra nhiều tổ hợp input.
- Tạo dữ liệu riêng cho mỗi test run.
- Kiểm thử property-based hoặc fuzzing có kiểm soát.
- Tạo dữ liệu cho test song song.
- Sinh chuỗi, tệp hoặc payload lớn.
- Tạo quan hệ nhiều-nhiều hoặc graph dữ liệu.
- Mô phỏng lịch sử giao dịch và phân bố trạng thái.

### 5.2. Data factory

**Factory** là hàm hoặc đối tượng tạo dữ liệu theo một cấu trúc mặc định hợp lệ, cho phép ghi đè các trường cần thiết cho test.

~~~python
from dataclasses import dataclass
from uuid import uuid4

@dataclass
class Customer:
    customer_id: str
    email: str
    status: str

def customer_factory(**overrides):
    data = {
        "customer_id": f"test-{uuid4()}",
        "email": f"{uuid4()}@example.test",
        "status": "ACTIVE",
    }
    data.update(overrides)
    return Customer(**data)

active_customer = customer_factory()
locked_customer = customer_factory(status="LOCKED")
~~~

Factory giúp giảm lặp dữ liệu setup. Nhưng phải bảo đảm các giá trị mặc định hợp lệ theo contract và không tạo tác động bên ngoài. Domain example.test ở ví dụ là tên miền dành cho thử nghiệm; hệ thống thật cần dùng quy tắc địa chỉ và email phù hợp.

### 5.3. Builder cho trạng thái phức tạp

Với object có nhiều quan hệ, builder có thể giúp tạo trạng thái theo ý định:

~~~python
booking = (
    BookingBuilder()
    .for_customer(customer)
    .for_trip(trip_with_seats)
    .with_status("PENDING")
    .with_total(750_000)
    .build()
)
~~~

Đây là pseudocode minh họa. Builder nên thể hiện rõ quan hệ và bất biến. Không nên có một hàm create_everything() âm thầm tạo nhiều đối tượng, gửi email hoặc gọi payment sandbox mà người viết test không nhận ra.

### 5.4. Generator dữ liệu khối lượng lớn

Performance test thường cần lượng dữ liệu lớn hơn nhiều so với fixture thủ công. Generator cần kiểm soát:

- Số lượng bản ghi.
- Phân bố trạng thái và giá trị.
- Quan hệ khóa ngoại.
- Tỷ lệ dữ liệu hiếm/biên.
- Kích thước payload.
- Tính duy nhất của ID.
- Tốc độ tạo và cách dọn dữ liệu.

Một dataset có một triệu bản ghi nhưng tất cả cùng trạng thái có thể không đại diện. Phân bố cần phản ánh workload và câu hỏi performance đang đánh giá.

## 6. Kết hợp dữ liệu cố định và dữ liệu sinh tự động

Trong thực tế, cách hiệu quả thường là **hybrid**: dùng fixture cố định cho trạng thái và expected quan trọng, sau đó sinh các giá trị phụ hoặc số lượng lớn theo quy tắc có kiểm soát.

### 6.1. Ví dụ kết hợp

Mục tiêu: kiểm tra mã giảm giá chỉ áp dụng trên tiền hàng, không áp dụng phí giao.

Phần cố định:

- Mã SAVE10 có quy tắc giảm 10%, trần 100.000đ.
- Phí giao hàng dương.
- Expected được tính độc lập.

Phần sinh tự động:

- Nhiều giá trị tiền hàng.
- Nhiều mức phí giao.
- Số lượng dòng hàng khác nhau.
- Các giá trị gần trần giảm giá.

Nhờ vậy, test có một oracle rõ nhưng vẫn kiểm tra nhiều tổ hợp.

### 6.2. Ví dụ code tạo dữ liệu kết hợp

~~~python
from random import Random

def price_cases(seed: int, count: int):
    rng = Random(seed)
    for _ in range(count):
        item_amount = rng.randint(10_000, 3_000_000)
        shipping_fee = rng.randint(1_000, 100_000)
        yield {
            "item_amount": item_amount,
            "shipping_fee": shipping_fee,
        }

def expected_total(item_amount: int, shipping_fee: int) -> int:
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

Các giá trị được sinh theo seed, còn expected được tính bằng công thức độc lập. Trong hệ thống thật, công thức cần phản ánh quy tắc đã được phê duyệt và cách làm tròn chính xác.

### 6.3. Không để generator tự tạo expected từ actual

Nếu test gọi ứng dụng để tính tổng tiền rồi dùng chính kết quả đó làm expected, test không thể phát hiện lỗi tính tiền. Expected cần được tạo từ oracle độc lập: công thức đã duyệt, bảng tham chiếu, invariant hoặc implementation tham chiếu đã được xác minh.

Với những hệ thống phức tạp không có expected đơn giản, có thể kiểm tra property/invariant, quan hệ giữa các kết quả hoặc đối chiếu với một nguồn tham chiếu đáng tin.

## 7. Seed và khả năng tái tạo dữ liệu ngẫu nhiên

Dữ liệu ngẫu nhiên giúp khám phá nhiều tổ hợp, nhưng cần thiết kế để lỗi tìm được có thể tái hiện.

### 7.1. Seed là gì?

Seed là giá trị khởi tạo cho bộ sinh số giả ngẫu nhiên. Với cùng thuật toán và cùng chuỗi lời gọi, seed thường tạo ra cùng chuỗi kết quả.

Ví dụ:

~~~python
import random

def generate_test_input(seed: int):
    rng = random.Random(seed)
    return {
        "quantity": rng.randint(1, 99),
        "unit_price": rng.randint(1_000, 500_000),
        "coupon_percent": rng.choice([0, 5, 10, 15]),
    }

print(generate_test_input(84721))
~~~

Khi phát hiện lỗi với seed 84721, có thể chạy lại generator với seed đó trong cùng phiên bản và cấu hình để tạo input tương tự.

### 7.2. Vì sao chỉ lưu seed đôi khi chưa đủ?

Kết quả có thể thay đổi nếu:

- Nâng cấp thư viện random hoặc data generator.
- Thay đổi thứ tự gọi hàm sinh ngẫu nhiên.
- Chạy song song nhiều test dùng chung generator.
- Generator thêm/bớt một lần gọi random.
- Một phần dữ liệu được lấy từ clock hoặc UUID.
- Dữ liệu phụ thuộc trạng thái database hoặc thứ tự xử lý.

Vì vậy, khi một test fail, hãy lưu **input thực tế đã sinh** cùng seed. Seed giúp tái tạo quá trình; input là bằng chứng chính xác về dữ liệu đã dùng.

### 7.3. Metadata cần lưu

| Metadata | Vì sao cần |
|---|---|
| Test ID và run ID | Xác định ca và lần chạy |
| Seed | Tái tạo chuỗi ngẫu nhiên |
| Generator version/commit | Biết thuật toán tạo dữ liệu |
| Input snapshot hoặc artifact reference | Khôi phục chính xác giá trị đã dùng |
| Build/version ứng dụng | Biết phiên bản được kiểm tra |
| Environment/config | Tái tạo điều kiện |
| Dataset/fixture version | Biết dữ liệu tham chiếu |
| Clock/timezone | Tái tạo tình huống thời gian |
| Dependency/service versions | Xác định nguồn biến thiên bên ngoài |
| Execution order/concurrency | Tái tạo tương tác và race |

Không ghi password, access token, private key hoặc dữ liệu cá nhân thật vào metadata. Có thể lưu tham chiếu đến secret fixture an toàn thay vì giá trị bí mật.

### 7.4. Lưu input gây lỗi

Khi generator tìm ra defect:

1. Lưu seed và phiên bản generator.
2. Lưu input thực tế đã gây lỗi.
3. Ghi build, environment, config và test run.
4. Giảm input nếu có thể mà vẫn tái hiện defect.
5. Tạo test case cố định từ input tối thiểu.
6. Giữ generator test để tiếp tục khám phá các biến thể.

Việc chuyển input lỗi thành test cố định giúp defect đã tìm được được bảo vệ trong regression suite, trong khi generator vẫn tiếp tục tìm trường hợp mới.

## 8. Property-based testing và sinh dữ liệu theo quy tắc

Property-based testing tạo nhiều input theo một miền hoặc chiến lược xác định, rồi kiểm tra các thuộc tính phải luôn đúng thay vì chỉ kiểm tra một output cụ thể.

### 8.1. Ví dụ property

Với chức năng tính tổng:

- Tổng không âm nếu mọi thành phần đầu vào không âm.
- Số lượng tăng không được làm tổng giảm khi các điều kiện khác giữ nguyên.
- Giảm giá không vượt quá mức trần.
- Phí giao không bị giảm nếu chính sách quy định phí giao nằm ngoài cơ sở giảm.

Property cần có căn cứ nghiệp vụ hoặc toán học. Một property sai có thể khiến test báo lỗi hợp lệ như defect.

### 8.2. Ví dụ với Hypothesis

~~~python
from hypothesis import given, strategies as st

def discount(item_amount: int) -> int:
    return min(item_amount * 10 // 100, 100_000)

@given(st.integers(min_value=0, max_value=10_000_000))
def test_discount_never_exceeds_cap(item_amount):
    result = discount(item_amount)
    assert 0 <= result <= 100_000
    assert result <= item_amount
~~~

Ví dụ này minh họa hai property: mức giảm không âm, không vượt trần và không vượt tiền hàng. Khi dùng thư viện thật, cần cấu hình số lần sinh, chiến lược thu hẹp input và lưu thông tin ví dụ làm fail theo phiên bản công cụ.

### 8.3. Shrinking – thu nhỏ input gây lỗi

Một generator có thể tìm ra input phức tạp gồm nhiều trường. Một số framework hỗ trợ shrinking: tìm input nhỏ hơn vẫn tái hiện lỗi để dễ hiểu nguyên nhân.

Ví dụ một lỗi chỉ xuất hiện với:

- 17 dòng hàng.
- Một dòng có số lượng 0.
- Một mã khuyến mãi cụ thể.
- Phí giao hàng có phần lẻ.

Framework có thể thu nhỏ về một số dòng và giá trị tối thiểu vẫn làm property fail. Input nhỏ giúp chuyển kết quả khám phá thành test case rõ hơn.

### 8.4. Property-based không thay thế test cố định

Property-based testing phù hợp với miền input rộng và invariant. Test cố định vẫn cần cho:

- Quy tắc bắt buộc và ví dụ nghiệp vụ quan trọng.
- Giá trị biên đã biết.
- Defect lịch sử.
- Tình huống có expected cụ thể.
- Smoke/regression cần chạy nhanh và ổn định.

Hai phương pháp bổ sung cho nhau.

## 9. Tạo dữ liệu hợp lệ, dữ liệu biên và dữ liệu bất thường

Không nên chỉ sinh dữ liệu hợp lệ ngẫu nhiên. Chiến lược tốt cần bao gồm các lớp dữ liệu khác nhau theo mục tiêu.

### 9.1. Dữ liệu hợp lệ (valid data)

Đáp ứng schema và quy tắc miền:

- Email đúng định dạng theo contract.
- Số lượng trong miền cho phép.
- Booking có khách, chuyến và ghế hợp lệ.
- Trạng thái chuyển đổi được phép.
- Quan hệ khóa ngoại tồn tại.

Dữ liệu hợp lệ kiểm tra luồng thành công và xử lý nghiệp vụ bình thường.

### 9.2. Dữ liệu không hợp lệ (invalid data)

Vi phạm một hoặc nhiều ràng buộc:

- Trường bắt buộc bị thiếu.
- Sai kiểu dữ liệu.
- Giá trị ngoài miền.
- Mã không tồn tại.
- Quan hệ tham chiếu không hợp lệ.
- Trạng thái không cho phép hành động.

Expected cần mô tả cách từ chối và bảo đảm không tạo side effect ngoài ý muốn.

### 9.3. Dữ liệu biên (boundary data)

Chọn giá trị ngay dưới, tại và ngay trên giới hạn. Nếu số lượng cho phép 1–99:

| Giá trị | Phân loại | Mục tiêu |
|---:|---|---|
| 0 | Dưới biên | Xác minh từ chối hoặc xử lý theo contract |
| 1 | Biên dưới | Xác minh giá trị nhỏ nhất hợp lệ |
| 2 | Gần biên dưới | Kiểm tra hành vi lân cận |
| 98 | Gần biên trên | Kiểm tra trước giới hạn |
| 99 | Biên trên | Xác minh giá trị lớn nhất hợp lệ |
| 100 | Trên biên | Xác minh vượt giới hạn bị xử lý đúng |

### 9.4. Dữ liệu bất thường (edge/unusual data)

- Chuỗi rỗng, khoảng trắng và Unicode.
- Giá trị cực lớn hoặc cực nhỏ.
- Số thập phân, số âm và overflow.
- Ngày cuối tháng, năm nhuận, timezone.
- Ký tự điều khiển hoặc định dạng tệp bất thường.
- Danh sách rỗng, lặp hoặc có phần tử trùng.
- Dữ liệu quan hệ bị thiếu hoặc vòng tham chiếu.

Không phải mọi giá trị bất thường đều phải bị từ chối. Test basis quyết định hệ thống cần chấp nhận, chuẩn hóa hay từ chối.

### 9.5. Dữ liệu có trạng thái

Nhiều test cần tạo object ở trạng thái cụ thể:

- User ACTIVE/LOCKED/DISABLED.
- Booking PENDING/PAID/CANCELLED.
- Payment INITIATED/FAILED/SETTLED/REFUNDED.
- Coupon ACTIVE/EXPIRED/EXHAUSTED.
- Inventory AVAILABLE/HELD/SOLD.

Factory nên tạo được từng trạng thái và quan hệ hợp lệ. Nếu cần trạng thái bất thường để test lỗi, hãy ghi rõ vì sao và dùng cách thiết lập được kiểm soát.

## 10. Cô lập dữ liệu giữa các test

Dữ liệu dùng chung là nguyên nhân phổ biến khiến test pass/fail tùy thứ tự hoặc thời điểm chạy.

### 10.1. Một test thay đổi dữ liệu dùng chung

Ví dụ coupon_valid có giới hạn 10 lượt. Test A dùng mã và làm số lượt còn 9; test B giả định mã còn 10 lượt. Khi chạy riêng, cả hai pass; khi chạy chung, test B có thể fail.

Các chiến lược:

- Tạo coupon riêng cho mỗi test.
- Reset fixture trước mỗi run.
- Dùng transaction rollback nếu phù hợp.
- Tạo namespace dữ liệu theo run ID.
- Chạy trên database/schema riêng cho worker.
- Thiết lập thứ tự có chủ đích khi scenario thực sự phụ thuộc.

### 10.2. Dữ liệu riêng cho từng test run

Một cách tạo định danh:

~~~python
from uuid import uuid4

run_id = uuid4().hex
customer_email = f"customer-{run_id}@example.test"
booking_reference = f"TEST-{run_id[:12]}"
~~~

ID duy nhất giúp tránh trùng giữa các lần chạy. Tuy nhiên, nếu ID xuất hiện trong expected hoặc log, cần lưu nó vào run artifact để tái hiện.

### 10.3. Chạy song song

Để hỗ trợ parallel execution:

- Mỗi worker có namespace hoặc dataset riêng.
- Không dùng một account có trạng thái mutable cho nhiều test đồng thời.
- Dùng khóa/lease khi tài nguyên buộc phải dùng chung.
- Cleanup chỉ xóa dữ liệu thuộc run của mình.
- Tránh phụ thuộc vào sequence ID hoặc thứ tự insert nếu không được bảo đảm.
- Ghi worker ID và run ID trong dữ liệu test.

Một test được chạy tuần tự ổn định chưa chắc chạy song song ổn định. Cần kiểm tra tranh chấp dữ liệu khi pipeline thực tế chạy nhiều worker.

## 11. Setup, fixture, seed và cleanup

### 11.1. Setup

Setup chuẩn bị trạng thái cần có:

- Tạo bản ghi qua API/fixture.
- Seed dữ liệu tham chiếu.
- Tạo tài khoản và role.
- Đặt trạng thái booking hoặc payment.
- Cấu hình clock, locale, feature flag.
- Xác minh trạng thái sau setup trước khi chạy hành động chính.

Nếu setup fail, test cần được đánh dấu blocked/setup failure thay vì báo sản phẩm fail ở assertion chính.

### 11.2. Fixture

Fixture là dữ liệu/trạng thái chuẩn bị sẵn hoặc được tạo tự động để test sử dụng. Fixture nên có:

- Tên và mục đích.
- Schema/quan hệ.
- Cách tạo và phiên bản.
- Trạng thái ban đầu.
- Cách reset hoặc cleanup.
- Owner.

### 11.3. Seed dữ liệu nền

Seed script có thể tạo dữ liệu dùng chung như danh mục, quốc gia, cấu hình hoặc mã tham chiếu. Cần bảo đảm:

- Có thể chạy lặp an toàn (idempotent) hoặc biết rõ khi nào cần reset.
- Không tạo bản ghi trùng ngoài ý muốn.
- Phiên bản schema tương thích.
- Có cách xác minh số lượng và trạng thái sau seed.
- Không chứa dữ liệu bí mật trong repository.

### 11.4. Cleanup

Cleanup cần:

- Chỉ xóa dữ liệu thuộc test/run.
- Không xóa dữ liệu nền dùng chung hoặc dữ liệu của worker khác.
- Xử lý trường hợp test dừng giữa chừng.
- Ghi lỗi cleanup riêng.
- Có cơ chế dọn định kỳ cho dữ liệu orphan.

Không dùng lệnh xóa rộng theo prefix chung nếu prefix có thể trùng dữ liệu của nhóm khác. Namespace nên đủ riêng biệt và có kiểm tra ownership.

## 12. Khả năng tái hiện một lần kiểm thử

**Reproducibility (khả năng tái hiện)** là khả năng lặp lại phép kiểm thử với điều kiện và dữ liệu được kiểm soát để quan sát cùng hiện tượng hoặc hiểu được sự khác biệt. Mục tiêu không phải lúc nào cũng là output giống từng byte; mục tiêu là tái tạo được điều kiện và kết quả có ý nghĩa.

### 12.1. Những yếu tố cần cố định hoặc ghi lại

| Yếu tố | Ví dụ metadata |
|---|---|
| Build ứng dụng | Commit SHA, version, artifact digest |
| Test code | Test suite commit/version |
| Test data | Fixture version, dataset ID, input snapshot |
| Generator | Version, seed, configuration |
| Environment | OS, runtime, browser, database, instance size |
| Configuration | Feature flags, env config version |
| Dependencies | Service/API version, sandbox contract |
| Time | Timestamp, timezone, clock mode |
| Execution | Run ID, worker, order, retries |
| External conditions | Network profile, load, dependency responses |

Không phải mọi phép thử cần ghi mọi trường. Hãy ghi những yếu tố có thể ảnh hưởng mục tiêu và kết quả; với test hiệu năng, environment/workload đặc biệt quan trọng; với test thời gian, clock/timezone quan trọng.

### 12.2. Clock và thời gian

Test phụ thuộc thời hạn, ngày giờ hoặc token expiry nên có cách điều khiển thời gian:

- Dùng fake clock hoặc clock abstraction trong test phù hợp.
- Ghi timezone và timestamp.
- Tránh phụ thuộc thời gian thật khi không cần thiết.
- Kiểm tra thời điểm ngay trước, đúng và sau deadline.
- Đồng bộ clock giữa các service nếu hệ thống dựa vào thời gian phân tán.

Không nên chỉ dùng sleep dài để đợi 10 phút nếu có thể điều khiển clock hoặc trạng thái một cách an toàn. Sleep dài làm suite chậm và vẫn dễ flaky.

### 12.3. UUID, sequence và dữ liệu tự sinh

UUID hoặc sequence tạo giá trị duy nhất nhưng có thể làm snapshot khó so sánh. Cách xử lý:

- Lưu giá trị đã sinh trong run artifact.
- So sánh theo quan hệ/thuộc tính có ý nghĩa thay vì ID cụ thể nếu ID không thuộc expected.
- Có thể inject ID generator giả lập trong unit test.
- Không chuẩn hóa ID nếu mục tiêu đang kiểm tra tính duy nhất hoặc liên kết.

### 12.4. Tái hiện lỗi từ log

Để tái hiện một failure từ CI:

1. Lấy test ID, run ID và build.
2. Lấy input/fixture hoặc artifact dữ liệu.
3. Lấy seed và generator version nếu có.
4. Lấy config, dependency version và environment.
5. Lấy thứ tự thực thi, worker và retry history.
6. Tạo lại trạng thái ban đầu.
7. Chạy lại test và đối chiếu log/trace.

Nếu không thể tái tạo chính xác môi trường production, ghi rõ phần khác biệt và tạo mô phỏng có mục tiêu.

## 13. Xử lý lỗi phát hiện bởi dữ liệu sinh tự động

Khi generator tạo ra một input làm test fail, không nên chỉ lưu dòng log “seed 123 fail”. Cần biến kết quả thành bằng chứng và test có thể duy trì.

### 13.1. Quy trình điều tra

1. Giữ lại input thực tế, seed, version generator và run metadata.
2. Xác định assertion/property nào fail.
3. Tái chạy với input cố định nếu có thể.
4. Tìm tập con tối thiểu gây lỗi.
5. Phân loại: defect sản phẩm, lỗi generator, oracle sai, môi trường hoặc test flaky.
6. Tạo defect report với bước tái hiện.
7. Sau khi sửa, thêm regression test ổn định.
8. Cân nhắc giữ property-based test để tiếp tục khám phá biến thể.

### 13.2. Ví dụ input ngẫu nhiên làm lộ lỗi

~~~json
{
  "item_amount": 999999,
  "shipping_fee": 1,
  "coupon_percent": 10,
  "currency": "VND"
}
~~~

Ứng dụng tính mức giảm vượt trần do áp dụng cap sau khi cộng phí giao. Khi phát hiện:

- Lưu chính xác input trên.
- Lưu seed, generator version và build.
- Xác minh công thức expected từ business rule.
- Tạo test cố định cho tình huống sát trần và phí giao dương.
- Giữ generator để thử các mức tiền khác.

Một test cố định giúp ngăn lỗi đã biết tái diễn; generator giúp tìm thêm lỗi chưa biết.

### 13.3. Khi generator tạo dữ liệu không hợp lệ ngoài ý muốn

Nếu test cần dữ liệu hợp lệ nhưng generator tạo vi phạm khóa ngoại hoặc schema:

- Kiểm tra generator và constraint.
- Xác minh setup đã hoàn tất.
- Đánh dấu lỗi setup/test data, không nhầm với defect sản phẩm.
- Sửa generator và thêm kiểm tra hợp lệ cho dữ liệu tạo ra.

Ngược lại, nếu mục tiêu là robustness/fuzzing, dữ liệu không hợp lệ có thể là đầu vào có chủ đích. Phải phân biệt rõ hai mục tiêu.

## 14. Dữ liệu kiểm thử cho từng loại kiểm thử

### 14.1. Functional testing

Ưu tiên fixture dễ hiểu, dữ liệu hợp lệ/không hợp lệ và expected cụ thể. Mỗi test nên có trạng thái ban đầu được kiểm tra.

### 14.2. Integration/system testing

Chuẩn bị dữ liệu xuyên nhiều thành phần: booking, payment, inventory, notification và đối tác sandbox. Cần kiểm tra quan hệ, trạng thái cuối và tác động phụ.

### 14.3. Performance testing

Dữ liệu cần đủ lớn và có phân bố phù hợp:

- Tỷ lệ bản ghi theo trạng thái.
- Số lượng quan hệ và mức độ liên kết.
- Tần suất truy cập hot/cold.
- Kích thước payload.
- Số lượng người dùng và giao dịch.

Dataset nhỏ hoặc đồng nhất có thể tạo cache hit cao bất thường và làm kết quả không đại diện.

### 14.4. Security testing

Dùng tài khoản/role riêng, dữ liệu giả lập và tài nguyên phân biệt. Cần có cả chủ thể được phép và không được phép. Không dùng credential hoặc dữ liệu cá nhân thật ngoài chính sách.

### 14.5. Compatibility/localization

Tạo dữ liệu theo locale, timezone, currency, định dạng ngày/giờ và ngôn ngữ được hỗ trợ. Ví dụ 01/02/2027 có thể được hiểu khác nhau theo locale; test phải biết format mong đợi.

### 14.6. Recovery/resilience testing

Chuẩn bị snapshot/backup, dữ liệu có thể đối soát, trạng thái trước lỗi và cách phục hồi. Dữ liệu sau restore phải được xác minh về tính toàn vẹn, không chỉ kiểm tra lệnh restore kết thúc thành công.

## 15. An toàn và quản trị dữ liệu kiểm thử

Dữ liệu kiểm thử có thể chứa thông tin cá nhân, bí mật xác thực, dữ liệu tài chính hoặc dữ liệu nội bộ. Quản lý test data cần tuân thủ nguyên tắc tối thiểu và có kiểm soát.

### 15.1. Ưu tiên dữ liệu tổng hợp

- Tạo danh tính giả lập.
- Dùng domain dành cho test.
- Dùng payment sandbox hoặc provider giả lập.
- Tạo dữ liệu giao dịch không có giá trị thật.
- Không gửi thông báo đến khách hàng thật.

### 15.2. Nếu cần dùng dữ liệu có nguồn gốc production

- Chỉ sử dụng khi có cơ sở và phê duyệt phù hợp.
- Áp dụng masking/anonymization theo quy trình đã đánh giá.
- Giới hạn quyền truy cập và thời gian lưu.
- Bảo vệ file, backup và log.
- Xóa dữ liệu theo chính sách sau khi hoàn tất.
- Đánh giá nguy cơ tái nhận diện từ các trường kết hợp.

### 15.3. Quản lý secret

- Không hardcode password, token, API key hoặc private key trong test case.
- Dùng secret store hoặc cơ chế cấp credential cho pipeline.
- Không in secret vào console/log/artifact.
- Thu hồi credential thử khi không còn cần.
- Tách quyền đọc dữ liệu test và quyền quản trị môi trường.

### 15.4. Cleanup và retention

Xác định:

- Dữ liệu nào được giữ để điều tra defect.
- Dữ liệu nào phải xóa sau mỗi run.
- Thời hạn lưu artifact và log.
- Người sở hữu dataset.
- Cách xóa an toàn và xác minh.

Không xóa ngay dữ liệu cần để tái hiện một defect đang điều tra. Hãy giữ artifact tối thiểu, được bảo vệ và có thời hạn rõ.

## 16. Chọn chiến lược dữ liệu theo mục tiêu

Không có một cách tạo dữ liệu phù hợp cho mọi loại test. Ma trận dưới đây là gợi ý:

| Mục tiêu | Chiến lược thường phù hợp | Vì sao |
|---|---|---|
| Smoke test | Fixture cố định, nhỏ và ổn định | Nhanh, dễ chẩn đoán |
| Regression nghiệp vụ quan trọng | Fixture cố định + expected độc lập | Tái lập và bảo vệ quy tắc |
| Kiểm tra nhiều giá trị đầu vào | Generator có seed/parameterized data | Mở rộng biến thể |
| Property-based testing | Generator theo strategy và property | Tìm trường hợp chưa được liệt kê |
| Performance/volume | Dataset sinh tự động, có phân bố | Tạo khối lượng lớn, tái tạo workload |
| Security/authorization | Tài khoản và tài nguyên tổng hợp, cố định theo role | Kiểm tra ranh giới quyền rõ |
| Defect regression | Input tối thiểu cố định từ defect | Bảo vệ chính xác lỗi đã gặp |
| Exploratory testing | Dữ liệu linh hoạt, có thể bổ sung fixture sau khám phá | Hỗ trợ học và khám phá |
| Recovery testing | Snapshot/dataset có phiên bản và checksum | Đối chiếu tính toàn vẹn sau phục hồi |

### 16.1. Câu hỏi chọn phương pháp

- Expected có cần một giá trị chính xác, ổn định không?
- Cần kiểm tra ít trường hợp quan trọng hay nhiều tổ hợp?
- Dữ liệu có quan hệ và trạng thái phức tạp không?
- Có cần tải lớn hoặc phân bố production-like không?
- Có yêu cầu tái hiện một defect cụ thể không?
- Test có chạy song song không?
- Có thể reset dữ liệu an toàn không?
- Generator có thể tạo dữ liệu hợp lệ theo schema và business rule không?

### 16.2. Chiến lược kết hợp được khuyến nghị

Một bộ test trưởng thành thường phối hợp:

1. Fixture cố định cho luồng cốt lõi, giá trị biên và defect lịch sử.
2. Factory để tạo trạng thái nghiệp vụ hợp lệ và dữ liệu riêng.
3. Generator có seed cho nhiều biến thể và kiểm tra property.
4. Dataset lớn có phiên bản cho performance/volume.
5. Input snapshot cho mọi failure quan trọng cần tái hiện.

Điều quan trọng là biết test đang dùng chiến lược nào và cách khôi phục dữ liệu khi cần.

## 17. Ví dụ thực hành: dữ liệu cho hệ thống đặt vé

Giả sử test cần xác minh một booking không thể bán cùng ghế cho hai khách.

### 17.1. Dữ liệu cố định

- Chuyến TRIP-TEST-01.
- Ghế A12.
- Khách CUSTOMER-A.
- Khách CUSTOMER-B.
- Trạng thái ban đầu của ghế: AVAILABLE.
- Môi trường payment/inventory sandbox.

Fixture cố định giúp người đọc hiểu rõ điều kiện và expected.

### 17.2. Dữ liệu sinh tự động

Để chạy nhiều biến thể:

- Sinh các customer ID duy nhất.
- Sinh booking request có cùng trip/seat.
- Sinh correlation ID cho từng request.
- Sinh độ trễ nhỏ có seed để thay đổi thứ tự đến.
- Lặp thử với số lượng cặp request được xác định.

### 17.3. Kiểm tra và tái hiện

Lưu:

- Seed của độ trễ.
- Input request của từng khách.
- Build và cấu hình.
- Số worker và cơ chế đồng bộ.
- Response của từng request.
- Trạng thái inventory, booking và vé cuối.

Nếu phát hiện hai booking cùng thành công, giữ nguyên input/run metadata và chuyển một trường hợp tối thiểu thành regression test cố định. Không chỉ lưu seed rồi bỏ qua response và trạng thái cuối.

## 18. Quy trình chuẩn bị dữ liệu kiểm thử

Một quy trình thực tế có thể gồm:

1. **Đọc test basis:** xác định yêu cầu, rủi ro và trạng thái cần kiểm tra.
2. **Thiết kế dữ liệu:** chọn fixture, factory, generator hoặc dataset.
3. **Xác định expected:** tính độc lập hoặc tham chiếu oracle.
4. **Kiểm tra constraint:** schema, quan hệ, trạng thái và quyền.
5. **Tạo dữ liệu:** qua seed script, API, fixture hoặc công cụ được phép.
6. **Xác minh setup:** kiểm tra dữ liệu thực tế trước khi chạy hành động chính.
7. **Cô lập:** gắn namespace/run ID, tránh tranh chấp.
8. **Thực thi:** ghi input, seed và metadata.
9. **Lưu bằng chứng:** actual, log, trace và trạng thái.
10. **Cleanup/retention:** reset hoặc giữ artifact theo chính sách.
11. **Cập nhật:** bổ sung fixture hoặc regression case khi phát hiện defect.

### 18.1. Data readiness checklist

Trước khi bắt đầu:

- [ ] Dữ liệu đáp ứng tiền điều kiện.
- [ ] Trạng thái ban đầu đã được xác minh.
- [ ] Expected có thể tính/đối chiếu độc lập.
- [ ] Dataset và generator đúng phiên bản.
- [ ] Seed/input snapshot được lưu nếu có ngẫu nhiên.
- [ ] ID và namespace không xung đột.
- [ ] Dữ liệu không chứa bí mật/PII ngoài chính sách.
- [ ] Cleanup và retention được xác định.
- [ ] Có đủ metadata để tái hiện failure.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ dùng một vài fixture cố định | Thiếu đa dạng và bỏ sót tổ hợp | Bổ sung generator có kiểm soát |
| Chỉ dùng dữ liệu ngẫu nhiên | Khó tái hiện và expected yếu | Lưu seed/input, giữ regression fixture |
| Chỉ lưu seed | Không tái tạo được khi generator hoặc thứ tự gọi thay đổi | Lưu input snapshot và generator version |
| Dùng chung dữ liệu mutable | Test phụ thuộc thứ tự và chạy song song bị lỗi | Namespace riêng, reset hoặc transaction |
| Generator không kiểm tra constraint | Test fail do dữ liệu setup sai | Validate dữ liệu sau khi sinh |
| Expected lấy từ actual | Test không phát hiện defect | Dùng oracle độc lập/property |
| Dữ liệu quá nhỏ cho performance test | Kết quả không đại diện | Dùng dataset và phân bố phù hợp |
| Dùng production data tùy tiện | Rò rỉ thông tin và vi phạm chính sách | Ưu tiên synthetic, kiểm soát masking |
| Cleanup quá rộng | Xóa dữ liệu của test/nhóm khác | Cleanup theo ownership và run ID |
| Không lưu trạng thái ban đầu | Không biết test đã thực sự kiểm tra điều gì | Xác minh precondition trước action |
| Không giữ input gây lỗi | Không tái hiện được defect | Lưu artifact, seed và metadata |
| Dùng sleep dài để tạo thời gian | Suite chậm và flaky | Điều khiển clock hoặc trạng thái |

## 20. Bài tập thực hành

### Bài 1 – Chọn dữ liệu cố định hay sinh tự động

Bạn cần kiểm tra quy tắc khóa tài khoản sau số lần đăng nhập sai. Nên dùng chiến lược dữ liệu nào?

**Gợi ý:** Dùng fixture cố định cho tài khoản và trạng thái ban đầu, tham số hóa số lần sai quanh ngưỡng; có thể sinh nhiều tài khoản riêng để chạy song song. Expected lấy từ chính sách khóa đã duyệt.

### Bài 2 – Tìm dữ liệu không phân biệt

Mục tiêu là xác minh phí giao không được giảm. Phí giao bằng 0 có phù hợp không?

**Đáp án:** Không đủ khả năng phân biệt công thức đúng và sai. Dùng phí giao dương và expected tính theo quy tắc nghiệp vụ.

### Bài 3 – Tái hiện lỗi ngẫu nhiên

Property-based test fail với seed 92831. Hãy liệt kê thông tin cần lưu để điều tra.

**Gợi ý:** seed, input snapshot, generator/library version, test code version, build, environment/config, clock/timezone, run ID, worker/order, actual và log/trace.

### Bài 4 – Xử lý dữ liệu dùng chung

Hai test cùng sử dụng mã khuyến mãi có giới hạn lượt. Test đầu làm giảm số lượt còn test sau fail. Hãy đề xuất hai cách sửa.

**Gợi ý:** tạo coupon riêng theo test/run; hoặc reset fixture trong transaction/namespace riêng. Không dựa vào thứ tự chạy ngầm.

### Bài 5 – Phân biệt lỗi sản phẩm và lỗi dữ liệu

Test tạo booking fail vì factory không tạo bản ghi chuyến tàu tham chiếu. Có nên tạo defect sản phẩm không?

**Đáp án:** Chưa. Đây là lỗi setup/test data nếu factory vi phạm constraint. Sửa factory và xác minh lại; chỉ tạo defect sản phẩm nếu hành vi ứng dụng sai khi nhận dữ liệu hợp lệ.

### Bài 6 – Kết hợp fixture và generator

Thiết kế dữ liệu cho test tính giảm giá với mức giảm 10%, tối đa 100.000đ, phí giao không được giảm.

**Gợi ý:** Fixture cố định mã và quy tắc; generator có seed tạo tiền hàng/phí giao; bao gồm trường hợp dưới/trên trần; expected được tính độc lập; lưu input khi fail.

### Bài 7 – Bảo vệ dữ liệu

Nhóm muốn sao chép database production để test performance. Hãy nêu các bước cần xem xét trước.

**Gợi ý:** đánh giá nhu cầu, phê duyệt, chính sách dữ liệu, masking/anonymization, nguy cơ tái nhận diện, quyền truy cập, lưu trữ, retention và cleanup. Ưu tiên synthetic data có phân bố tương đương nếu đáp ứng mục tiêu.

### Bài 8 – Thiết kế khả năng tái hiện

Một test phụ thuộc thời hạn giữ ghế 7 phút. Hãy đề xuất cách kiểm tra trước, đúng và sau deadline mà không làm suite chờ 7 phút mỗi lần.

**Gợi ý:** dùng clock abstraction/fake clock nếu phù hợp, tạo trạng thái thời gian có kiểm soát; ghi timezone và clock; vẫn có system test kiểm tra tích hợp với thời gian thật trong phạm vi cần thiết.

## 21. Checklist dữ liệu cố định, dữ liệu sinh tự động và khả năng tái hiện

- [ ] Dữ liệu được chọn từ mục tiêu, test condition và expected result.
- [ ] Fixture cố định có tên, trạng thái, owner và cách reset rõ.
- [ ] Factory/builder tạo dữ liệu hợp lệ theo schema và business rule.
- [ ] Generator có seed và phiên bản được quản lý.
- [ ] Input thực tế được lưu khi phát hiện failure quan trọng.
- [ ] Dữ liệu bao gồm trường hợp điển hình, biên, bất thường và trạng thái cần thiết.
- [ ] Expected được tính hoặc tham chiếu độc lập, không lấy từ actual.
- [ ] Test data được cô lập theo test/run/worker.
- [ ] Setup xác minh trạng thái trước khi chạy hành động chính.
- [ ] Cleanup chỉ tác động dữ liệu thuộc quyền sở hữu của run.
- [ ] Dataset performance có kích thước và phân bố phù hợp.
- [ ] Clock, timezone, UUID và dependency được kiểm soát/ghi nhận khi liên quan.
- [ ] Metadata đủ để tái tạo: build, test version, data version, seed, config và environment.
- [ ] Dữ liệu tổng hợp/ẩn danh được ưu tiên; dữ liệu nhạy cảm được bảo vệ.
- [ ] Failure từ generator được thu nhỏ và chuyển thành regression test khi phù hợp.
- [ ] Kết quả inconclusive do setup/data được phân biệt với defect sản phẩm.

## 22. Ghi nhớ

**Dữ liệu cố định giúp kiểm soát những trường hợp quan trọng; dữ liệu sinh tự động giúp mở rộng biến thể và khối lượng; khả năng tái hiện giúp biến một kết quả thành bằng chứng có thể điều tra.** Ba yếu tố này cần phối hợp theo mục tiêu và rủi ro của phép thử.

Hãy bắt đầu từ test condition và expected, chọn fixture/factory/generator phù hợp, dùng dữ liệu có khả năng phân biệt hành vi đúng và sai, cô lập dữ liệu giữa các lần chạy và bảo vệ thông tin nhạy cảm. Khi có ngẫu nhiên, lưu seed cùng input thực tế, phiên bản generator và metadata môi trường. Khi phát hiện defect, giữ input gây lỗi, tạo test cố định cho regression và tiếp tục dùng generator để khám phá biến thể.

Một test chỉ đáng tin khi biết dữ liệu nào đã được dùng, trạng thái ban đầu ra sao, expected dựa trên đâu và có thể tái tạo điều kiện gây lỗi. Dữ liệu tốt không chỉ làm test chạy được; nó giúp test chứng minh đúng điều cần kiểm chứng.
