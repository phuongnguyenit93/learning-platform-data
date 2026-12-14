# Cấp độ kiểm thử, phạm vi kiểm thử và mục tiêu cần phân biệt

> **Chương: Cấp độ và phạm vi** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Khi lập kế hoạch kiểm thử, ba câu hỏi thường bị trộn lẫn: **kiểm thử ở cấp độ nào**, **phạm vi nào đang được đưa vào kiểm tra**, và **hoạt động đó nhằm đạt mục tiêu gì**. Một unit test có thể nhắm vào tính đúng của công thức; một integration test có thể kiểm tra tính nhất quán giữa đơn hàng và thanh toán; một acceptance test có thể xác nhận nhân viên hoàn thành quy trình nghiệp vụ. Các cấp độ này mô tả nơi kiểm thử tập trung, còn phạm vi xác định ranh giới và mục tiêu giải thích lý do thực hiện. Phân biệt đúng giúp chọn test phù hợp, tránh bỏ trống rủi ro và báo cáo bằng chứng chính xác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **cấp độ kiểm thử (test level)**, **phạm vi kiểm thử (test scope)** và **mục tiêu kiểm thử (test objective)**; phân biệt chúng với loại kiểm thử.
2. Mô tả mục tiêu, đối tượng và bằng chứng thường gặp ở unit/component, component integration, system, system integration và acceptance testing.
3. Chọn cấp độ phù hợp cho một rủi ro, đồng thời nhận ra một yêu cầu có thể cần bằng chứng ở nhiều cấp.
4. Xác định rõ nội dung **in scope**, **out of scope**, ranh giới hệ thống, giao diện, dữ liệu, môi trường và giả định của một đợt kiểm thử.
5. Phân biệt kiểm thử chức năng, phi chức năng, cấu trúc và kiểm thử liên quan đến thay đổi với cấp độ kiểm thử.
6. Thiết kế ví dụ kiểm thử theo cùng một luồng nghiệp vụ từ hàm nhỏ tới hệ thống và nghiệm thu.
7. Dùng rủi ro, test basis, traceability và tiêu chí bắt đầu/kết thúc để lập kế hoạch và báo cáo kiểm thử.

## 2. Ba câu hỏi khác nhau: level, scope và objective

Trong cuộc họp lập kế hoạch, câu “Chúng ta sẽ test thanh toán” chưa đủ để hiểu nhóm định làm gì. Cần tách ba chiều:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Test level – Cấp độ** | Đang kiểm tra một thành phần, sự phối hợp giữa thành phần, toàn hệ thống hay mức chấp nhận nghiệp vụ? | Unit test hàm tính tổng tiền; integration test giữa Order Service và Payment Gateway |
| **Test scope – Phạm vi** | Những thành phần, hành vi, phiên bản, dữ liệu, giao diện và điều kiện nào được bao gồm hoặc loại trừ? | Chỉ kiểm tra luồng thanh toán thẻ trên staging; không kiểm tra hoàn tiền hoặc thanh toán qua ví |
| **Test objective – Mục tiêu** | Muốn thu thập bằng chứng gì hoặc giảm rủi ro nào? | Xác minh không thu tiền hai lần khi callback lặp |

Ba chiều này độc lập nhưng liên quan:

- **Cấp độ** định vị đối tượng và ranh giới kiểm tra.
- **Phạm vi** xác định phần cụ thể được đưa vào một hoạt động/đợt kiểm thử.
- **Mục tiêu** giải thích vì sao kiểm thử và kết luận nào cần hỗ trợ.

Ví dụ, cùng mục tiêu “không tạo giao dịch thanh toán trùng” có thể được kiểm tra ở nhiều cấp:

- Unit test kiểm tra hàm xử lý idempotency key.
- Component/integration test kiểm tra Payment Service ghi nhận callback lặp.
- System test kiểm tra toàn luồng đặt hàng khi cổng thanh toán gửi callback hai lần.
- Acceptance test xác nhận người mua chỉ thấy một đơn và một khoản thanh toán logic.

Phạm vi của từng hoạt động vẫn có thể khác nhau: một đợt test chỉ dùng sandbox và một phương thức thanh toán; đợt khác kiểm tra nhiều phương thức và cấu hình triển khai.

### 2.1. Không nhầm cấp độ với loại kiểm thử

**Cấp độ** mô tả nơi hoặc ranh giới kiểm thử tập trung. **Loại kiểm thử (test type)** mô tả thuộc tính hoặc đặc tính được đánh giá. Một loại kiểm thử có thể xuất hiện ở nhiều cấp độ:

| Loại kiểm thử | Unit/component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- |
| **Chức năng** | Hàm tính phí đúng quy tắc | Dịch vụ tạo đơn phối hợp kho | Luồng mua hàng từ đầu đến cuối | Người mua hoàn thành nhiệm vụ đặt hàng |
| **Hiệu năng** | Đo hàm tính toán nếu có lý do | Đo độ trễ giao tiếp giữa dịch vụ | Tải toàn hệ thống | Xác nhận khả năng đáp ứng nhu cầu vận hành trong điều kiện đã thỏa thuận |
| **Bảo mật** | Kiểm tra hàm kiểm tra quyền hoặc validation đầu vào | Kiểm tra xác thực/ủy quyền giữa dịch vụ | Kiểm thử bề mặt tấn công của ứng dụng | Xác nhận quy trình và quyền sử dụng phù hợp |
| **Khả năng sử dụng** | Thường không phải mục tiêu chính của unit test | Có thể kiểm tra thông báo hoặc contract | Đánh giá luồng UI | Người dùng đại diện thực hiện nhiệm vụ |
| **Khả năng phục hồi** | Kiểm tra logic retry cô lập | Kiểm tra retry giữa dịch vụ | Kiểm tra hệ thống khi phụ thuộc gián đoạn | Xác nhận quy trình phục hồi và tiếp tục công việc |

Vì vậy, câu “chúng ta đã làm system test” chưa nói rõ đã kiểm tra **chức năng, hiệu năng, bảo mật hay khả năng phục hồi**. Báo cáo cần nêu cả cấp độ, loại, phạm vi và mục tiêu.

## 3. Các cấp độ kiểm thử thường gặp

Một mô hình phổ biến chia hoạt động thành bốn cấp chính: **component/unit**, **component integration**, **system** và **acceptance**. Trong hệ thống phân tán, nhóm thường bổ sung hoặc nhấn mạnh **system integration testing** để kiểm tra kết nối với hệ thống ngoài. Tên gọi và ranh giới có thể thay đổi theo tổ chức; điều quan trọng là nêu rõ đối tượng được kiểm tra.

```mermaid
flowchart TD
    A["Unit / Component Testing"] --> B["Component Integration Testing"]
    B --> C["System Testing"]
    C --> D["System Integration Testing"]
    D --> E["Acceptance Testing"]
    A -. "feedback sớm" .-> A
    E -. "phản hồi yêu cầu / sản phẩm" .-> A
```

Sơ đồ biểu diễn một cách tổ chức thường gặp, **không phải quy định mọi dự án phải đi đúng thứ tự tuyến tính**. Nhóm có thể thực hiện các cấp song song, lặp lại hoặc theo lát cắt tính năng trong mô hình Agile/continuous delivery.

### 3.1. Unit / Component Testing — kiểm thử đơn vị hoặc thành phần

**Đối tượng:** một đơn vị nhỏ hoặc một thành phần có ranh giới được xác định. Đơn vị có thể là hàm, lớp, module, component hoặc service cô lập tùy kiến trúc.

**Mục tiêu thường gặp:**

- Kiểm tra logic và phép tính với đầu vào hợp lệ, biên và bất hợp lệ.
- Kiểm tra điều kiện, nhánh, xử lý ngoại lệ và quy tắc trạng thái.
- Phát hiện lỗi sớm, cung cấp feedback nhanh cho developer.
- Giữ hành vi ổn định khi refactor hoặc thay đổi.

**Ví dụ:** hàm tính phí giao hàng nhận tổng tiền sau giảm giá và trả mức phí theo ngưỡng. Unit test có thể kiểm tra 499.999, 500.000 và 500.001 VND.

**Đặc điểm:**

- Thường chạy nhanh và có thể tự động hóa nhiều.
- Nên cô lập phụ thuộc để kết quả lặp lại; có thể dùng fake, stub hoặc mock khi phù hợp.
- Không cần dựng toàn bộ ứng dụng hoặc kết nối dịch vụ thật cho mọi test.
- Có thể kiểm tra trực tiếp đầu ra hoặc hậu điều kiện của thành phần.

**Giới hạn:** unit test không chứng minh API, DB, hàng đợi, giao diện hay dịch vụ ngoài tích hợp đúng. Một hàm tính đúng vẫn có thể được gọi sai, truyền sai đơn vị hoặc kết quả bị ghi sai ở tầng khác.

Ví dụ:

```python
# shipping.py
def shipping_fee(amount_after_discount_vnd: int) -> int:
    if amount_after_discount_vnd < 0:
        raise ValueError("Tổng tiền không được âm")
    return 0 if amount_after_discount_vnd >= 500_000 else 30_000
```

```python
# test_shipping.py
import pytest
from shipping import shipping_fee


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (0, 30_000),
        (499_999, 30_000),
        (500_000, 0),
        (500_001, 0),
    ],
)
def test_shipping_fee_at_boundaries(amount, expected):
    assert shipping_fee(amount) == expected


def test_negative_amount_is_rejected():
    with pytest.raises(ValueError):
        shipping_fee(-1)
```

Đây là ví dụ minh họa test ở cấp đơn vị, không phải bằng chứng đã chạy trên dự án thật. Quy tắc phí và cách xử lý tổng tiền âm phải được xác định trong yêu cầu trước khi dùng làm oracle chính thức.

### 3.2. Component Integration Testing — kiểm thử tích hợp thành phần

**Đối tượng:** giao tiếp và tương tác giữa hai hoặc nhiều component/module trong cùng một hệ thống hoặc một ranh giới dịch vụ được chọn.

**Mục tiêu thường gặp:**

- Kiểm tra dữ liệu truyền giữa các thành phần có đúng cấu trúc, kiểu và ý nghĩa.
- Xác minh lời gọi, thứ tự, xử lý lỗi và kết quả khi thành phần phối hợp.
- Phát hiện lỗi contract, mapping dữ liệu, transaction, event hoặc trạng thái.
- Kiểm tra việc một component sử dụng đúng kết quả của component khác.

**Ví dụ:** Order Service gọi Inventory Service để giữ hàng. Nhóm kiểm tra:

1. Đơn đủ điều kiện tạo yêu cầu giữ hàng với đúng product ID và số lượng.
2. Inventory Service báo hết hàng thì Order Service không xác nhận đơn.
3. Inventory Service timeout thì Order Service xử lý theo chính sách retry/timeout đã định nghĩa.
4. Giữ hàng thành công nhưng lưu đơn thất bại thì trạng thái giữ hàng được giải phóng hoặc bù trừ theo thiết kế.

**Đặc điểm:** thường cần một số component thật kết hợp với test double cho phần phụ thuộc chưa cần kiểm tra. Test nên xác minh contract và hậu điều kiện ở ranh giới.

**Giới hạn:** nếu Inventory Service được thay bằng mock, test không chứng minh dịch vụ thật, schema thật, cấu hình mạng hoặc dữ liệu tích hợp hoạt động đúng. Nếu tất cả phụ thuộc đều được giả lập, đó có thể gần với component test hơn là integration test với hệ thống thật; cần gọi đúng phạm vi.

### 3.3. System Testing — kiểm thử hệ thống

**Đối tượng:** hệ thống hoàn chỉnh hoặc một hệ thống con được xác định như một đơn vị kiểm thử, đã tích hợp các thành phần cần thiết.

**Mục tiêu thường gặp:**

- Đánh giá hệ thống có đáp ứng yêu cầu chức năng và phi chức năng hay không.
- Kiểm tra luồng xuyên nhiều thành phần, dữ liệu và trạng thái.
- Đánh giá hành vi từ giao diện hoặc API công khai tới kết quả hệ thống.
- Kiểm tra quyền, xử lý lỗi, hiệu năng, độ tin cậy, khả năng phục hồi và các thuộc tính trong phạm vi.

**Ví dụ:** người mua đăng nhập, chọn sản phẩm, áp mã, xác nhận đơn, thanh toán qua sandbox và nhận trạng thái đơn. System test quan sát toàn luồng:

- Tổng tiền và phí được tính đúng.
- Đơn được tạo với trạng thái phù hợp.
- Giao dịch thanh toán được liên kết với đúng đơn.
- Không tạo đơn hoặc khoản thu trùng khi người dùng gửi lại request theo điều kiện đã định.
- Giao diện và API phản ánh cùng trạng thái.

**Đặc điểm:** cần môi trường và dữ liệu gần với cách hệ thống hoạt động thực tế hơn unit test; có thể bao gồm nhiều loại kiểm thử khác nhau.

**Giới hạn:** một system test thành công không chứng minh mọi hệ thống ngoài đều hoạt động đúng trong mọi điều kiện, đặc biệt nếu phụ thuộc vẫn được giả lập hoặc chỉ một số cấu hình được kiểm tra.

### 3.4. System Integration Testing — kiểm thử tích hợp hệ thống

**Đối tượng:** giao tiếp giữa hệ thống đang kiểm thử với hệ thống, dịch vụ hoặc đối tác bên ngoài.

**Mục tiêu thường gặp:**

- Xác minh hợp đồng và luồng dữ liệu qua ranh giới tổ chức/kỹ thuật.
- Kiểm tra xác thực, quyền, schema, mã phản hồi, timeout, retry, rate limit và phiên bản API.
- Đánh giá đồng bộ/bất đồng bộ, event, callback, dữ liệu trùng và thứ tự thông điệp.
- Kiểm tra tương thích với cấu hình và môi trường của hệ thống đối tác.

**Ví dụ:** cửa hàng trực tuyến tích hợp cổng thanh toán. Test cần xác minh:

- Request tạo thanh toán có đúng số tiền, đơn vị và mã tham chiếu.
- Callback thành công/thất bại được xác thực và ánh xạ đúng vào đơn.
- Callback lặp không tạo khoản thu hoặc đơn trùng.
- Timeout không khiến hệ thống tự kết luận thanh toán thất bại nếu trạng thái thực tế chưa rõ.
- Secret, chứng thư, endpoint và cấu hình sandbox được sử dụng đúng.

**Đặc điểm:** cần phối hợp với chủ sở hữu dịch vụ ngoài, sandbox hoặc môi trường tích hợp được cấp phép; có thể dùng contract test, simulator và test double.

**Giới hạn:** sandbox không nhất thiết giống production; test contract không thay thế hoàn toàn kiểm tra vận hành thực tế. Phải ghi rõ những gì được giả lập và những gì đã được xác minh với hệ thống thật.

### 3.5. Acceptance Testing — kiểm thử chấp nhận

**Đối tượng:** giải pháp hoặc hệ thống trong bối cảnh sử dụng dự kiến, đối chiếu với nhu cầu, quy tắc và tiêu chí chấp nhận đã thống nhất.

**Mục tiêu thường gặp:**

- Xác nhận sản phẩm đáp ứng nhu cầu và mục tiêu nghiệp vụ trong phạm vi.
- Kiểm tra quy trình đầu cuối với vai trò, dữ liệu và ngữ cảnh sử dụng đại diện.
- Cung cấp bằng chứng cho quyết định nghiệm thu, pilot hoặc bàn giao.
- Xác nhận điều kiện vận hành/người dùng nếu nằm trong tiêu chí chấp nhận.

**Ví dụ:** nhân viên CSKH thực hiện nhiệm vụ tìm đúng đơn và trả lời trạng thái cho khách trong quy trình hỗ trợ đã thống nhất. Acceptance test có thể đánh giá tỷ lệ hoàn thành, độ chính xác và thời gian trong các điều kiện thử được xác định.

**Các dạng acceptance thường gặp:**

- **User Acceptance Testing (UAT):** người dùng/nghiệp vụ đại diện xác nhận giải pháp phục vụ công việc.
- **Operational Acceptance Testing (OAT):** đánh giá readiness vận hành như backup/restore, monitoring, alerting, triển khai và phục hồi.
- **Contractual / regulatory acceptance:** đối chiếu điều kiện hợp đồng hoặc yêu cầu tuân thủ khi có.
- **Alpha/Beta testing:** thử nghiệm có kiểm soát bởi nhóm nội bộ hoặc nhóm người dùng bên ngoài theo mô hình phát hành.

Tên gọi và quy trình phê duyệt khác nhau theo tổ chức. Người dùng tham gia UAT không nhất thiết phải tự đánh giá kỹ thuật; các yêu cầu bảo mật, hiệu năng và vận hành vẫn cần bằng chứng chuyên môn phù hợp.

**Giới hạn:** acceptance pass trong một nhóm người dùng và tập kịch bản không chứng minh mọi nhóm, mọi dữ liệu hoặc mọi môi trường đều phù hợp. Cần ghi rõ phạm vi, người tham gia, tiêu chí và giới hạn suy rộng.

## 4. Cùng một tính năng được kiểm tra ở nhiều cấp

Xét luồng mua hàng trực tuyến với quy tắc:

> **REQ-ORDER-01:** Khi đơn hợp lệ được xác nhận, hệ thống phải giữ đủ tồn kho, ghi nhận đơn và chỉ xác nhận thanh toán theo kết quả hợp lệ từ cổng thanh toán. Một giao dịch logic không được tạo đơn hoặc khoản thu trùng khi callback được gửi lặp.

Một yêu cầu như vậy không thể được chứng minh bằng một test duy nhất. Có thể phân rã:

| Cấp độ | Đối tượng | Ví dụ test | Bằng chứng mong đợi |
| --- | --- | --- | --- |
| Unit | Hàm tính tổng, kiểm tra điều kiện và xử lý idempotency | Cùng khóa idempotency trả cùng kết quả logic | Giá trị/đầu ra đúng, không tạo kết quả khác khi lặp |
| Component integration | Order Service phối hợp Inventory Service | Giữ hàng thất bại thì không xác nhận đơn | Trạng thái đơn và giữ hàng nhất quán |
| System | Ứng dụng mua hàng đã tích hợp | Người mua hoàn thành đặt hàng | UI/API, đơn và trạng thái thanh toán đồng bộ |
| System integration | Ứng dụng với cổng thanh toán | Callback lặp, callback đến trễ, timeout | Contract, chữ ký, trạng thái và xử lý retry đúng |
| Acceptance | Quy trình mua hàng theo mục tiêu người dùng | Người mua đặt hàng và tra cứu trạng thái | Hoàn thành nhiệm vụ đúng, thông tin dễ hiểu, phù hợp tiêu chí |

### 4.1. Minh họa ranh giới qua sơ đồ thành phần

```mermaid
flowchart LR
    UI["Web / Mobile UI"] --> API["Order API"]
    API --> ORD["Order Service"]
    ORD --> INV["Inventory Service"]
    ORD --> PAY["Payment Adapter"]
    PAY --> EXT["External Payment Gateway"]
    ORD --> DB[("Order DB")]
    INV --> STOCK[("Inventory DB")]
    EXT --> CB["Payment Callback"]
    CB --> API
```

Tùy cách tổ chức:

- Kiểm tra logic trong `Order Service` có thể là unit/component testing.
- Kiểm tra `Order Service` gọi `Inventory Service` đúng contract có thể là component integration.
- Kiểm tra toàn luồng UI/API/DB là system testing.
- Kiểm tra `Payment Adapter` với cổng thanh toán bên ngoài là system integration testing.
- Kiểm tra nhân viên/người mua hoàn thành quy trình là acceptance/validation.

Một nhóm có thể chọn ranh giới khác theo kiến trúc thực tế. Hãy ghi rõ **thành phần thật, thành phần giả lập, điểm vào và điểm quan sát**, tránh chỉ đặt tên test theo cảm tính.

## 5. Phân biệt phạm vi kiểm thử với phạm vi sản phẩm

**Phạm vi sản phẩm** mô tả tính năng hoặc giải pháp được xây dựng. **Phạm vi kiểm thử** mô tả phần nào của sản phẩm và điều kiện nào được đưa vào một hoạt động kiểm thử cụ thể. Hai phạm vi có thể không giống nhau:

- Sản phẩm có cả thanh toán thẻ, ví điện tử và chuyển khoản; đợt system test này chỉ kiểm tra thanh toán thẻ.
- Một service có nhiều API; test component chỉ kiểm tra API tạo đơn và cập nhật trạng thái.
- Một release có thay đổi ở phí giao hàng; regression test mở rộng sang giỏ hàng, mã giảm giá và hoàn tiền vì các luồng này có thể bị ảnh hưởng.

### 5.1. Những gì cần xác định trong test scope

| Thành phần phạm vi | Câu hỏi cần trả lời |
| --- | --- |
| **Đối tượng/hành vi** | Module, service, API, chức năng, luồng nghiệp vụ nào được kiểm tra? |
| **Ranh giới** | Điểm vào/ra nào, phụ thuộc nào thật hay giả lập? |
| **Yêu cầu/test basis** | ID và phiên bản yêu cầu nào nằm trong phạm vi? |
| **Loại kiểm thử** | Chức năng, hiệu năng, bảo mật, khả năng phục hồi hay loại khác? |
| **Dữ liệu** | Dữ liệu hợp lệ, biên, bất hợp lệ, lịch sử và dữ liệu nhạy cảm nào được dùng? |
| **Môi trường** | Local, CI, test, staging, sandbox hay môi trường production-like? |
| **Cấu hình/phiên bản** | Build, feature flag, trình duyệt, thiết bị, cấu hình và dependency nào? |
| **Vai trò** | Người dùng, quyền, tenant, tổ chức và tài khoản thử nào? |
| **Thời gian/tải** | Múi giờ, thời lượng, tải, số luồng và điều kiện mạng nào? |
| **Ngoại lệ/giới hạn** | Tình huống nào không thử, vì sao, rủi ro còn lại và ai chấp nhận? |

### 5.2. In scope và out of scope phải viết rõ

Ví dụ test plan cho thay đổi phí giao hàng:

**In scope**

- API tính phí giao tiêu chuẩn nội địa.
- Ngưỡng miễn phí dựa trên tổng sau giảm giá theo REQ-SHIP-01.
- Các giá trị biên 499.999, 500.000 và 500.001 VND.
- Tích hợp giữa Cart Service và Shipping Service trong môi trường staging.
- Kiểm tra phí được ghi vào đơn và hiển thị nhất quán.

**Out of scope**

- Phí giao quốc tế, vì thay đổi này không tác động và có bộ kiểm thử riêng.
- Đối soát thanh toán với ngân hàng thật, vì đợt này dùng sandbox.
- Kiểm thử tải toàn nền tảng, vì được quản lý trong đợt performance test riêng.

**Điều kiện và rủi ro cần ghi**

- Dữ liệu thử dùng sản phẩm và mã giảm giả lập.
- Dịch vụ tính phí giao hàng dùng phiên bản staging đã ghi nhận.
- Chưa có bằng chứng cho tích hợp với hãng vận chuyển thật.
- Người có thẩm quyền chấp nhận hay không chấp nhận rủi ro còn lại phải được ghi theo quy trình release.

Out of scope không phải cách “xóa” một rủi ro. Nếu phần bị loại trừ quan trọng, cần ghi **lý do, tác động và quyết định chấp nhận rủi ro**.

## 6. Phân biệt phạm vi, test basis và test coverage

Ba thuật ngữ này liên quan nhưng không đồng nghĩa:

- **Test basis:** thông tin dùng để thiết kế test, chẳng hạn yêu cầu, user story, tiêu chí chấp nhận, thiết kế, contract API hoặc rủi ro.
- **Test scope:** phần test basis, hệ thống, cấu hình, dữ liệu và điều kiện mà hoạt động kiểm thử dự kiến bao phủ.
- **Test coverage:** mức độ các phần tử đã chọn trong phạm vi được thực sự kiểm tra theo một tiêu chí đo.

Ví dụ:

| Khái niệm | Ví dụ |
| --- | --- |
| Test basis | REQ-SHIP-01 quy định miễn phí từ 500.000 VND sau giảm giá |
| Scope | Phí giao tiêu chuẩn nội địa qua Cart API và Shipping Service trên staging |
| Coverage | Đã test 3/3 giá trị biên đã lập; chưa test phí giao quốc tế; chưa kiểm tra hãng vận chuyển thật |

Không nên báo “coverage 100%” mà không nêu mẫu số và định nghĩa. 100% branch coverage của hàm tính phí không có nghĩa 100% yêu cầu phí giao hàng đã được kiểm tra; 100% requirement coverage không có nghĩa mọi giá trị đầu vào đã được thử.

### 6.1. Traceability từ yêu cầu tới bằng chứng

Ma trận truy vết đơn giản:

| Requirement ID | Rủi ro | Test ID | Cấp độ | Kết quả / bằng chứng |
| --- | --- | --- | --- | --- |
| REQ-SHIP-01 | Sai phí tại ngưỡng | TC-SHIP-01, 02, 03 | Unit | Kết quả từng giá trị biên |
| REQ-SHIP-01 | API dùng sai tổng tiền | TC-SHIP-04 | Component integration | Request/response giữa Cart và Shipping |
| REQ-SHIP-01 | UI và đơn lưu không đồng nhất | TC-SHIP-05 | System | UI, API và bản ghi đơn |
| REQ-ORDER-01 | Thanh toán/callback trùng | TC-PAY-07 | System integration | Trace callback và số giao dịch |
| Mục tiêu nghiệp vụ | Người mua hoàn thành đặt hàng | AT-ORDER-01 | Acceptance | Kết quả nhiệm vụ và phản hồi người dùng |

Ma trận này giúp trả lời: yêu cầu nào chưa có test, rủi ro nào chưa có bằng chứng, test nào bị ảnh hưởng khi yêu cầu thay đổi. Liên kết không tự chứng minh chất lượng test; cần review nội dung và oracle.

## 7. Chọn cấp độ theo loại rủi ro

Không phải rủi ro nào cũng nên kiểm tra ở cùng cấp độ. Cần đặt câu hỏi **lỗi có thể nằm ở đâu và bằng chứng nào có thể phát hiện nó?**

| Rủi ro | Cấp độ nên cân nhắc | Lý do |
| --- | --- | --- |
| Công thức tính phí sai tại biên | Unit/component | Có thể kiểm tra nhanh với nhiều dữ liệu |
| Order Service gửi sai product ID sang Inventory Service | Component integration | Lỗi nằm ở contract và mapping giữa hai component |
| UI hiển thị trạng thái khác DB | System | Cần quan sát toàn luồng từ giao diện tới dữ liệu |
| Callback từ cổng thanh toán bị xử lý hai lần | System integration | Phụ thuộc contract và hành vi hệ thống ngoài |
| Nhân viên không hoàn thành nhiệm vụ tra cứu | Acceptance/validation | Cần người dùng đại diện và ngữ cảnh nghiệp vụ |
| Backup không thể khôi phục sau sự cố | Operational acceptance/system-level recovery | Cần đánh giá quy trình vận hành và dữ liệu phục hồi |

### 7.1. Rủi ro có thể cần nhiều cấp

Rủi ro “không thu tiền hai lần” cần nhiều bằng chứng:

1. **Unit:** cùng idempotency key được nhận diện nhất quán.
2. **Component integration:** Payment Service lưu kết quả và callback trong cùng logic xử lý.
3. **System integration:** cổng thanh toán gửi callback lặp hoặc đến trễ.
4. **System:** người mua gửi lại thao tác sau timeout và toàn luồng vẫn có một giao dịch logic.
5. **Acceptance:** người mua thấy trạng thái thanh toán và đơn hàng nhất quán; không bị yêu cầu trả tiền lần nữa cho cùng đơn.

Một cấp không thể chứng minh tất cả khía cạnh. Unit test có thể chứng minh hàm xử lý khóa đúng trong điều kiện test, nhưng không chứng minh gateway thực sự gửi callback theo hợp đồng hoặc database đảm bảo tính duy nhất.

### 7.2. Rủi ro không nên đẩy hết lên system test

Nếu một lỗi phép tính đơn giản chỉ được phát hiện ở end-to-end, việc điều tra có thể khó vì phải đi qua nhiều thành phần. Phát hiện lỗi sớm ở unit/component giúp định vị nguyên nhân. Ngược lại, nếu chỉ có unit test, nhóm không biết các thành phần có phối hợp đúng không.

Một chiến lược hợp lý thường phân bố test theo nhiều cấp, với nhiều test nhỏ ở nơi phù hợp và ít test đầu cuối hơn nhưng nhắm vào luồng quan trọng. Đây là gợi ý thiết kế, không phải tỷ lệ test cứng áp dụng cho mọi dự án.

## 8. Phân biệt system test, integration test và acceptance test

Ba cấp này dễ bị nhầm vì đều có thể chạy trên môi trường gần thực tế:

| Câu hỏi | Integration testing | System testing | Acceptance testing |
| --- | --- | --- | --- |
| Đối tượng chính? | Giao tiếp giữa các component/hệ thống | Hệ thống hoàn chỉnh trong ranh giới đã xác định | Giải pháp trong bối cảnh sử dụng/tiêu chí chấp nhận |
| Mục tiêu? | Tìm lỗi giao diện, contract, dữ liệu, phối hợp | Xác minh yêu cầu hệ thống và thuộc tính chất lượng | Xác nhận nhu cầu và điều kiện chấp nhận |
| Người tham gia? | Developer, tester, chuyên gia tích hợp | Tester/QA, developer hỗ trợ | PO/SME, người dùng đại diện, tester hỗ trợ |
| Bằng chứng? | Contract, trace, dữ liệu qua ranh giới | Kết quả xuyên hệ thống, log, dữ liệu và chỉ số | Kết quả nhiệm vụ, tiêu chí nghiệm thu, quyết định |
| Ví dụ? | Order Service gọi Payment Adapter | Người mua hoàn tất đơn từ UI tới DB | Người mua/nhân viên thực hiện quy trình mua hàng phù hợp nhu cầu |

Acceptance test không nhất thiết là “test UI bằng tay”; có thể tự động hóa qua API nếu tiêu chí và mục tiêu phù hợp. System test cũng không mặc định bao gồm mọi thuộc tính phi chức năng; cần nêu rõ loại và phạm vi.

## 9. Mô hình chiến lược kiểm thử và test pyramid

Test pyramid là một mô hình tư duy phổ biến để cân nhắc số lượng và chi phí bảo trì test:

```mermaid
flowchart TD
    A["Acceptance / E2E: ít hơn, luồng giá trị cao"] --> B["System / API / Integration: kiểm tra ranh giới và phối hợp"]
    B --> C["Unit / Component: nhiều test nhỏ, feedback nhanh"]
```

Ý nghĩa thường gặp:

- Unit/component tests có chi phí thực thi thấp và giúp khoanh vùng lỗi tốt.
- Integration/API tests kiểm tra contract và phối hợp thật giữa một số thành phần.
- E2E/acceptance tests xác minh luồng có giá trị cao, nhưng thường chậm, dễ phụ thuộc dữ liệu và môi trường hơn.

**Không nên biến kim tự tháp thành luật về số lượng.** Một hệ thống event-driven, phần mềm nhúng hoặc sản phẩm có UI phức tạp có thể cần phân bố khác. Quan trọng là mỗi test ở đúng cấp, có mục tiêu rõ và tạo bằng chứng bổ sung, không lặp lại cùng một assertion ở nhiều lớp mà không thêm giá trị.

### 9.1. Test ở cấp thấp và test ở cấp cao bổ sung nhau

Ví dụ phí giao hàng:

- Unit test kiểm tra hàng trăm giá trị đầu vào ở logic tính phí.
- API/component test kiểm tra Cart Service truyền đúng tổng sau giảm giá.
- System test kiểm tra giao diện, đơn lưu và tổng tiền hiển thị.
- Acceptance test kiểm tra người mua hiểu được phí và hoàn thành quy trình đặt hàng.

Nếu chỉ dùng E2E, mỗi test có thể tốn thời gian và khó chẩn đoán; nếu chỉ dùng unit, không phát hiện được lỗi mapping hoặc UI. Chọn mức thấp nhất có thể phát hiện rủi ro, rồi bổ sung cấp cao cho các rủi ro tích hợp và sử dụng thực tế.

## 10. Cấp độ và phạm vi trong các mô hình SDLC khác nhau

### 10.1. Mô hình tuần tự

Trong mô hình tuần tự, các cấp kiểm thử thường được lên kế hoạch sau những hoạt động phát triển tương ứng:

- Component test sau khi component được xây dựng.
- Integration test khi các component được ghép.
- System test khi hệ thống tích hợp đủ.
- Acceptance test khi giải pháp sẵn sàng để người dùng/nghiệp vụ đánh giá.

Ưu điểm là có thể tổ chức các cổng và tài liệu rõ. Hạn chế là nếu tester chỉ tham gia muộn, các vấn đề yêu cầu và thiết kế có thể phát hiện sau khi chi phí sửa đã tăng.

### 10.2. Agile / iterative / continuous delivery

Trong Agile hoặc phát triển lặp:

- Test ở nhiều cấp có thể chạy trong mỗi iteration hoặc mỗi pull request.
- Acceptance criteria được làm rõ trong refinement.
- Unit và integration tests chạy tự động trong CI.
- System/E2E và acceptance tests được chọn cho lát cắt tính năng.
- Regression được chạy theo thay đổi và rủi ro.
- Validation và phản hồi người dùng có thể diễn ra liên tục sau pilot/phát hành.

Các cấp độ không biến mất trong Agile; chúng được tổ chức **liên tục và lặp lại**. “Test sớm” không có nghĩa chỉ unit test; yêu cầu, thiết kế, bảo mật và vận hành cũng có thể được review sớm.

### 10.3. Shift-left và shift-right

- **Shift-left:** đưa hoạt động kiểm tra và phòng ngừa sớm hơn trong SDLC, như review yêu cầu, phân tích rủi ro, unit tests và contract tests.
- **Shift-right:** thu thập bằng chứng từ môi trường gần hoặc sau phát hành như monitoring, canary, telemetry, kiểm tra phục hồi và phản hồi người dùng.

Shift-right không thay thế kiểm thử trước phát hành. Mục tiêu là nhận biết hành vi thực tế và rủi ro còn lại trong vận hành, với kiểm soát phù hợp. Không dùng người dùng thật làm đối tượng thử nghiệm thiếu kiểm soát cho rủi ro có thể phòng tránh.

## 11. Tiêu chí bắt đầu và kết thúc cho từng hoạt động

Một test level hoặc test scope cần có **entry criteria** và **exit criteria** phù hợp. Đây là điều kiện hỗ trợ quyết định bắt đầu/dừng, không phải bảo đảm tuyệt đối về chất lượng.

### 11.1. Entry criteria — điều kiện bắt đầu

Ví dụ cho system testing:

- Build/artifact đúng phiên bản đã bàn giao.
- Các component và dịch vụ phụ thuộc cần thiết đã triển khai.
- Môi trường, cấu hình, feature flag và quyền truy cập sẵn sàng.
- Dữ liệu thử có thể tái tạo; có cách reset sau test.
- Test basis và acceptance criteria có phiên bản rõ.
- Smoke test xác nhận hệ thống có thể khởi động và các điểm vào chính hoạt động.
- Defect chặn nghiêm trọng ở cấp trước đã được xử lý hoặc có quyết định rõ.

### 11.2. Exit criteria — điều kiện kết thúc

Ví dụ:

- Các test thuộc phạm vi và mức ưu tiên đã định đã được thực thi hoặc có lý do chưa chạy.
- Kết quả pass/fail/blocked được ghi nhận cùng build và môi trường.
- Defect quan trọng được phân loại, có owner và quyết định xử lý.
- Rủi ro chưa kiểm tra được mô tả, có người chấp nhận hoặc kế hoạch giảm thiểu.
- Bằng chứng traceability và báo cáo được lưu.
- Các cổng bắt buộc về bảo mật, vận hành hoặc nghiệp vụ đã được hoàn tất nếu áp dụng.

Không nên đặt exit criterion chỉ là “100% test pass” nếu test chưa bao phủ rủi ro chính hoặc một số test bị bỏ qua. Tương tự, 100% coverage một loại không chứng minh mọi loại chất lượng đều đạt.

## 12. Ví dụ lập kế hoạch kiểm thử cho một thay đổi

Giả sử release thay đổi cách áp dụng mã khuyến mãi và tính tổng đơn.

### 12.1. Mục tiêu

1. Xác minh quy tắc giảm giá và phí giao hàng đúng tại các giá trị biên.
2. Xác minh Cart Service truyền đúng dữ liệu sang Order Service.
3. Xác minh tổng tiền và trạng thái đơn nhất quán trên UI/API/DB.
4. Đánh giá rủi ro thanh toán trùng khi request được gửi lại.
5. Xác nhận người mua có thể hoàn thành quy trình đặt hàng theo tiêu chí chấp nhận.

### 12.2. Phạm vi

**In scope**

- Mã giảm cố định và điều kiện áp dụng một mã.
- Tổng tiền sau giảm và phí giao tiêu chuẩn nội địa.
- Order API, Cart Service, Payment Adapter trong sandbox.
- UI desktop và mobile web theo cấu hình đã nêu.
- Callback thành công và callback lặp trong môi trường tích hợp.

**Out of scope**

- Khuyến mãi dành riêng cho khách doanh nghiệp.
- Thanh toán tiền mặt khi nhận hàng.
- Đối soát ngân hàng thật.
- Hiệu năng toàn nền tảng dưới tải cực đại, vì có đợt kiểm thử riêng.

### 12.3. Cấp độ, loại và bằng chứng

| Test ID | Cấp độ | Loại | Mục tiêu/bằng chứng |
| --- | --- | --- | --- |
| TC-PRICE-01 | Unit | Functional | Giá trị dưới/bằng/trên ngưỡng tính phí đúng |
| TC-PROMO-02 | Unit | Functional | Mã hết hạn không được áp dụng |
| TC-CART-03 | Component integration | Functional | Cart truyền đúng tổng sau giảm sang Order |
| TC-ORDER-04 | System | Functional | UI/API/DB phản ánh cùng tổng và trạng thái |
| TC-PAY-05 | System integration | Functional/reliability | Callback lặp không tạo giao dịch logic trùng |
| TC-SEC-06 | System/API | Security | Người không đủ quyền không xem/sửa đơn |
| AT-ORDER-07 | Acceptance | Business validation | Người mua hoàn thành nhiệm vụ đặt hàng và hiểu tổng tiền |

### 12.4. Điều kiện và giới hạn

- Build, commit, schema và cấu hình được ghi rõ.
- Dữ liệu test dùng tài khoản/sản phẩm giả lập.
- Sandbox thanh toán không chứng minh đối soát với ngân hàng thật.
- Hiệu năng toàn nền tảng chưa thuộc scope; rủi ro này cần được quản lý riêng.
- Test blocked do chưa có chính sách phải được nêu, không tính là pass.

Kế hoạch này cho biết **đã kiểm tra gì, ở đâu, nhằm mục tiêu nào và chưa kiểm tra gì**. Đây là cơ sở tốt hơn câu báo cáo “đã test chức năng thanh toán”.

## 13. Các lỗi thường gặp khi xác định level và scope

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Gọi mọi test API là integration test | Không rõ có bao nhiêu component thật được tích hợp | Ghi rõ ranh giới và phụ thuộc thật/giả lập |
| Gọi mọi test UI là acceptance test | UI test kỹ thuật có thể không đánh giá nhu cầu nghiệp vụ | Nêu mục tiêu và người dùng/tiêu chí chấp nhận |
| Chỉ ghi “test hệ thống” | Không biết loại, dữ liệu, cấu hình hoặc rủi ro | Mô tả level, type, scope và objective |
| Scope chỉ liệt kê tính năng | Bỏ sót dữ liệu, vai trò, môi trường, phiên bản và phụ thuộc | Mở rộng scope theo các chiều liên quan |
| Out of scope không có lý do | Rủi ro bị che giấu | Ghi lý do, tác động và người chấp nhận |
| Dùng mock ở mọi cấp | Không có bằng chứng với hệ thống thật | Ghi mock/fake và bổ sung test tích hợp phù hợp |
| Chỉ test ở E2E | Chậm, khó chẩn đoán, dễ phụ thuộc môi trường | Phân bổ test xuống unit/component/integration |
| Chỉ test unit | Bỏ sót contract, cấu hình, UI và quy trình | Bổ sung integration, system và acceptance |
| Dùng coverage như mục tiêu duy nhất | Tối ưu số đo thay vì rủi ro và chất lượng | Kết hợp coverage, defect, risk và bằng chứng |
| Không cập nhật scope khi thay đổi | Bỏ sót vùng ảnh hưởng | Đánh giá impact và regression mỗi lần đổi |

## 14. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân biệt level, scope và objective

Một nhóm kiểm tra chức năng đăng nhập:

- Chỉ kiểm tra API đăng nhập trên staging.
- Dùng tài khoản hoạt động và tài khoản bị khóa.
- Mục tiêu là xác minh tài khoản bị khóa không được cấp token.

**Câu hỏi:** Level, scope và objective là gì?

**Đáp án gợi ý:** Level có thể là system/API testing hoặc integration tùy ranh giới và các thành phần thật được đưa vào; chỉ gọi “API” chưa đủ để kết luận cấp độ. Scope là API đăng nhập trên staging với hai trạng thái tài khoản và các cấu hình đã nêu. Objective là xác minh chính sách khóa tài khoản và không cấp token.

### Bài tập 2 — Chọn cấp độ phù hợp

Lỗi: khi Order Service nhận thông báo hết hàng từ Inventory Service, đơn vẫn chuyển sang CONFIRMED.

**Câu hỏi:** Nên kiểm tra ở cấp nào?

**Đáp án gợi ý:** Unit test kiểm tra logic xử lý kết quả hết hàng; component integration test kiểm tra contract và mapping giữa Order/Inventory; system test kiểm tra luồng mua hàng và hậu điều kiện không tạo đơn xác nhận. Nhiều cấp bổ sung bằng chứng khác nhau.

### Bài tập 3 — Phân biệt integration và system integration

Một ứng dụng gọi hai thành phần nội bộ Order Service và Inventory Service; đồng thời gọi cổng thanh toán do nhà cung cấp bên ngoài vận hành.

**Câu hỏi:** Test nào thuộc component integration, test nào thuộc system integration?

**Đáp án gợi ý:** Kiểm tra giao tiếp Order–Inventory thường là component integration; kiểm tra ứng dụng với cổng thanh toán bên ngoài thường là system integration. Ranh giới cụ thể phụ thuộc cách hệ thống tổ chức và đơn vị được kiểm thử; phải ghi rõ thành phần thật và contract.

### Bài tập 4 — Viết scope

Một release chỉ thay đổi tính phí giao tiêu chuẩn nội địa, nhưng regression có thể ảnh hưởng Cart và Order.

**Nhiệm vụ:** Nêu ba nội dung in scope, hai nội dung out of scope và một rủi ro cần ghi.

**Đáp án gợi ý:** In scope: giá trị biên phí, Cart–Shipping integration, tổng tiền UI/đơn lưu. Out of scope: phí giao quốc tế, đối soát ngân hàng thật nếu không bị ảnh hưởng và có test riêng. Rủi ro: chưa kiểm tra tích hợp hãng vận chuyển thật; cần ghi owner và quyết định chấp nhận.

### Bài tập 5 — Nhận diện test type

Một test kiểm tra người không có quyền không thể xem đơn hàng qua API.

**Câu hỏi:** Đây là level hay type? Có thể chạy ở cấp nào?

**Đáp án gợi ý:** “Bảo mật/phân quyền” là loại/mục tiêu kiểm thử. Có thể kiểm tra ở unit (logic authorization), integration (dịch vụ truyền identity/role), system/API và acceptance quy trình truy cập. Level phụ thuộc đối tượng/ràng giới kiểm tra.

### Bài tập 6 — Đọc báo cáo coverage

Nhóm báo “100% unit tests pass, 95% branch coverage” cho thay đổi thanh toán. Chưa có test callback lặp từ cổng thanh toán.

**Câu hỏi:** Có thể kết luận điều gì, chưa thể kết luận điều gì?

**Đáp án gợi ý:** Có thể kết luận tập unit tests đã chạy đều đạt và công cụ đo branch coverage là 95% theo phạm vi báo cáo. Chưa thể kết luận tích hợp thanh toán đúng hoặc không tạo giao dịch trùng. Cần system integration test với callback lặp và kiểm tra hậu điều kiện dữ liệu.

### Bài tập 7 — Phân biệt acceptance và demo

PO xem developer trình diễn một luồng đặt hàng thành công và nói “đạt”.

**Câu hỏi:** Đã đủ bằng chứng acceptance chưa?

**Đáp án gợi ý:** Chưa chắc. Cần đối chiếu tiêu chí chấp nhận, người dùng/ vai trò, dữ liệu, ngoại lệ, kết quả và phạm vi. Demo có hướng dẫn chỉ cho thấy một đường đi; UAT/acceptance cần nhiệm vụ và bằng chứng phù hợp với mục tiêu.

### Bài tập 8 — Chọn nhiều cấp cho một rủi ro

Rủi ro: cùng một request thanh toán được gửi lại sau timeout và tạo hai khoản thu.

**Nhiệm vụ:** Đề xuất ít nhất ba test ở các cấp khác nhau.

**Đáp án gợi ý:**

1. Unit: cùng idempotency key không tạo hai kết quả logic.
2. Component/system integration: Payment Service xử lý callback lặp từ gateway.
3. System: người mua gửi lại thao tác sau timeout; đơn và giao dịch chỉ có một bản ghi logic.
4. Acceptance: người mua không bị yêu cầu thanh toán lại và thấy trạng thái nhất quán.

## 15. Checklist lập kế hoạch cấp độ và phạm vi

- [ ] Mục tiêu kiểm thử được phát biểu rõ: muốn chứng minh, khám phá hoặc giảm rủi ro nào?
- [ ] Cấp độ được chọn phù hợp với vị trí lỗi có thể phát sinh.
- [ ] Đã phân biệt cấp độ với loại kiểm thử và kỹ thuật kiểm thử.
- [ ] Ranh giới component/system và điểm tích hợp được ghi rõ.
- [ ] In scope và out of scope có lý do, phạm vi và người chấp nhận rủi ro.
- [ ] Test basis có nguồn, ID và phiên bản.
- [ ] Dữ liệu, vai trò, cấu hình, môi trường, build và dependency được xác định.
- [ ] Đã nêu phần thật, phần mock/fake/simulator và giới hạn của môi trường.
- [ ] Test case có expected result, oracle và hậu điều kiện phù hợp.
- [ ] Có traceability từ yêu cầu/rủi ro tới test và bằng chứng.
- [ ] Entry/exit criteria không chỉ dựa vào số test pass.
- [ ] Báo cáo nêu rõ phần đã kiểm tra, chưa kiểm tra và rủi ro còn lại.

---

## Ghi nhớ

**Cấp độ kiểm thử** cho biết đang đánh giá đơn vị/thành phần, sự tích hợp, toàn hệ thống hay khả năng chấp nhận trong bối cảnh sử dụng. **Phạm vi kiểm thử** xác định phần nào, phiên bản nào, dữ liệu, môi trường và điều kiện nào được đưa vào hoặc loại trừ. **Mục tiêu kiểm thử** giải thích bằng chứng và rủi ro cần xử lý. Chúng khác với **loại kiểm thử** như chức năng, hiệu năng hay bảo mật; một loại có thể xuất hiện ở nhiều cấp. Hãy chọn cấp độ theo nơi rủi ro có thể phát sinh, xác định scope minh bạch, liên kết test với yêu cầu và báo cáo giới hạn. Một unit test pass không chứng minh tích hợp đúng; một system test pass không tự chứng minh người dùng chấp nhận; một acceptance test đạt trong phạm vi nhỏ không chứng minh mọi cấu hình đều an toàn. Chất lượng cần bằng chứng bổ sung ở đúng cấp và đúng mục tiêu.
