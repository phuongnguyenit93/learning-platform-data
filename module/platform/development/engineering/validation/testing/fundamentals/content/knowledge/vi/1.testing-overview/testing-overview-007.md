# Mối liên hệ giữa yêu cầu, mã nguồn, kiểm thử và sản phẩm bàn giao

> **Bức tranh kiểm thử** — Bài học thuộc mô-đun `VALIDATION_TESTING_FUNDAMENTALS`. Trọng tâm là cách kết nối những gì người dùng cần, những gì đội phát triển hiện thực, những gì kiểm thử xác minh và những gì thực sự được bàn giao. Đây cũng là nền tảng để phân biệt `error`, `defect`, `failure`; thực hiện `verification`, `validation`; lựa chọn cấp độ và loại kiểm thử; thiết kế test case, dữ liệu, môi trường và đánh giá chất lượng theo rủi ro.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **yêu cầu**, **tiêu chí chấp nhận**, **mã nguồn**, **kiểm thử** và **sản phẩm bàn giao** trong cùng một chuỗi tạo giá trị.
2. Truy vết hai chiều từ một yêu cầu đến phần mã thực hiện, test case, kết quả kiểm thử và phiên bản phát hành; đồng thời đi ngược từ một lỗi hoặc một thay đổi mã về yêu cầu liên quan.
3. Thiết kế một bộ kiểm thử có dữ liệu biên, điều kiện ngoại lệ và nhiều cấp độ, thay vì chỉ kiểm tra một ví dụ “chạy được”.
4. Mô tả cách báo cáo defect, đánh giá độ bao phủ theo rủi ro và sử dụng bằng chứng kiểm thử để ra quyết định bàn giao.

## 2. Bốn thành phần liên kết với nhau như thế nào?

Một sản phẩm phần mềm không hình thành đơn giản bằng việc viết mã rồi chạy vài test. Nhóm cần liên tục đối chiếu **nhu cầu thực tế** với **hành vi được mô tả**, **hành vi được hiện thực** và **hành vi quan sát được**.

| Thành phần | Câu hỏi chính | Ví dụ hiện vật / bằng chứng |
| --- | --- | --- |
| **Yêu cầu (requirement)** | Hệ thống phải giải quyết vấn đề gì, cho ai, trong điều kiện nào? | User story, quy tắc nghiệp vụ, yêu cầu phi chức năng, điều kiện chấp nhận |
| **Mã nguồn và cấu hình** | Hành vi đó được hiện thực ở đâu, bằng logic và phụ thuộc nào? | Hàm, API, giao diện, schema dữ liệu, cấu hình, commit, pull request |
| **Kiểm thử (testing)** | Cách hiện thực có đáp ứng những điều đã định nghĩa và nhu cầu sử dụng hay không? | Test case, dữ liệu test, test script, kết quả, log, defect, báo cáo rủi ro |
| **Sản phẩm bàn giao (deliverable)** | Phiên bản nào được chuyển giao hoặc triển khai, có thể vận hành và kiểm chứng ra sao? | Gói build/container, phiên bản, tài liệu hướng dẫn, release notes, kết quả kiểm thử, thông tin triển khai |

Quan hệ không chỉ là một đường thẳng. **Yêu cầu là nguồn gốc để thiết kế kiểm thử**, trong khi **kiểm thử thực thi trên mã nguồn hoặc sản phẩm đang chạy**. Kết quả kiểm thử có thể buộc nhóm sửa mã, làm rõ yêu cầu hoặc thay đổi quyết định phát hành.

```mermaid
flowchart LR
    A["Nhu cầu người dùng"] --> B["Yêu cầu & tiêu chí chấp nhận"]
    B --> C["Thiết kế, mã nguồn & cấu hình"]
    B --> D["Test case & điều kiện kiểm thử"]
    C --> E["Bản build / môi trường chạy"]
    D --> F["Thực thi kiểm thử"]
    E --> F
    F --> G["Bằng chứng, defect & rủi ro còn lại"]
    G -->|Cần sửa hoặc làm rõ| B
    G -->|Cần sửa mã| C
    E --> H["Sản phẩm bàn giao"]
    G -->|Quyết định chất lượng| H
    H --> I["Phản hồi thực tế"]
    I --> B
```

Sơ đồ nhấn mạnh hai điểm:

- Có mã chạy được **chưa đủ** để nói rằng tính năng đáp ứng yêu cầu.
- Có tất cả test “xanh” **cũng chưa đủ** để kết luận sản phẩm phù hợp nhu cầu, nếu yêu cầu hoặc dữ liệu kiểm thử sai, thiếu hoặc không đại diện cho thực tế.

### 2.1. Yêu cầu phải đủ rõ để kiểm chứng

Xét yêu cầu mơ hồ: “Ứng dụng phải tính phí giao hàng hợp lý.” Từ “hợp lý” khiến lập trình viên, tester và người dùng có thể hiểu khác nhau.

Một phiên bản có thể kiểm chứng:

> Với đơn hàng nội địa hợp lệ, nếu tổng tiền hàng **sau giảm giá** từ **500.000 VND trở lên**, phí giao hàng tiêu chuẩn bằng **0 VND**; nếu thấp hơn, phí bằng **30.000 VND**.

Ở đây, nhóm đã xác định phạm vi (đơn nội địa), đơn vị (VND), thời điểm tính (sau giảm giá), ngưỡng, toán tử so sánh và kết quả mong đợi. Tester có thể xây dựng test cho giá trị ngay dưới, đúng và ngay trên ngưỡng.

**Tiêu chí chấp nhận (acceptance criteria)** cần mô tả hành vi quan sát được, không phụ thuộc quá chặt vào cách mã được viết. Ví dụ: “Khi tiền hàng sau giảm giá là 499.999 VND, phí giao hàng tiêu chuẩn hiển thị là 30.000 VND.” Cùng một tiêu chí có thể được chứng minh bằng test API hoặc test giao diện.

### 2.2. Mã nguồn hiện thực quy tắc, nhưng không tự xác định quy tắc đúng

Code review và công cụ phân tích tĩnh có thể phát hiện nhiều vấn đề trong mã; unit test có thể xác nhận kết quả của một hàm. Tuy nhiên, nếu lập trình viên hiểu sai rằng ngưỡng miễn phí phải so với tổng **trước** giảm giá, một hàm có cấu trúc tốt vẫn hiện thực sai nghiệp vụ.

Vì vậy, khi đánh giá chất lượng, phải hỏi đồng thời:

- **Verification — “Có xây dựng đúng theo đặc tả không?”** Ví dụ: code có tính phí đúng theo tiêu chí chấp nhận đã thống nhất không?
- **Validation — “Đặc tả và sản phẩm có giải quyết đúng nhu cầu người dùng không?”** Ví dụ: chính sách miễn phí có đúng với chương trình kinh doanh mà người dùng và chủ sản phẩm cần không?

Verification và validation bổ sung cho nhau. Một phiên bản có thể vượt tất cả test dựa trên đặc tả cũ nhưng vẫn không phù hợp chính sách mới; hoặc giải quyết đúng một tình huống người dùng mà lại vi phạm quy định nghiệp vụ khác.

## 3. Ví dụ xuyên suốt: tính phí giao hàng

Giả sử nhóm đang phát triển chức năng thanh toán cho một cửa hàng trực tuyến. Đây là **tình huống minh họa**, không phải đặc tả của một hệ thống đang vận hành.

### 3.1. Chuyển nhu cầu thành yêu cầu có mã định danh

| ID | Yêu cầu và tiêu chí chấp nhận | Phạm vi cần kiểm tra |
| --- | --- | --- |
| **REQ-SHIP-01** | Với đơn hàng nội địa hợp lệ, lấy `subtotal_vnd - discount_vnd`. Kết quả **≥ 500.000** thì phí tiêu chuẩn là **0 VND**, ngược lại là **30.000 VND**. | Giá trị thông thường, giá trị biên, giảm giá làm vượt xuống dưới ngưỡng |
| **REQ-SHIP-02** | Hai số tiền đầu vào phải là **số nguyên VND không âm** và `discount_vnd ≤ subtotal_vnd`. Đầu vào không hợp lệ phải bị từ chối. | Giá trị âm, giảm giá vượt tổng tiền, kiểu dữ liệu sai |
| **REQ-SHIP-03** | Khi xác nhận đơn, phí giao hàng hiển thị và phí lưu trong đơn phải khớp với **cùng dữ liệu tính giá tại thời điểm xác nhận**. | Giao diện, API, tầng lưu trữ, thay đổi giỏ hàng/giảm giá |

Việc đặt ID cố định giúp người đọc liên kết một thay đổi với các test và hiện vật liên quan ngay cả khi câu chữ của yêu cầu được chỉnh sửa.

Đối với `REQ-SHIP-03`, tester không chỉ gọi hàm tính phí: cần kiểm tra luồng hiển thị và đặt hàng, vì lỗi có thể nằm ở việc giao diện và máy chủ dùng hai giá trị khác nhau.

### 3.2. Minh họa phần mã thực hiện

Ví dụ Python sau biểu diễn **logic lõi** cho `REQ-SHIP-01` và `REQ-SHIP-02`. Dùng số nguyên đơn vị VND để tránh sai số số thực khi so sánh ngưỡng.

```python
# shipping.py
FREE_SHIPPING_THRESHOLD_VND = 500_000
STANDARD_SHIPPING_FEE_VND = 30_000


def calculate_shipping_fee(subtotal_vnd: int, discount_vnd: int) -> int:
    """Tính phí giao hàng tiêu chuẩn cho đơn nội địa hợp lệ."""
    if type(subtotal_vnd) is not int or type(discount_vnd) is not int:
        raise TypeError("Số tiền phải là số nguyên VND")

    if subtotal_vnd < 0 or discount_vnd < 0 or discount_vnd > subtotal_vnd:
        raise ValueError("Số tiền không hợp lệ")

    amount_after_discount = subtotal_vnd - discount_vnd
    if amount_after_discount >= FREE_SHIPPING_THRESHOLD_VND:
        return 0
    return STANDARD_SHIPPING_FEE_VND
```

Hàm trên chủ ý chỉ tính phí: việc xác định đơn có thuộc phạm vi **nội địa**, kiểm tra giỏ hàng có sản phẩm và bảo đảm phí được lưu nhất quán phải do các thành phần phù hợp của hệ thống xử lý. Không nên suy ra rằng một unit test của hàm đã chứng minh toàn bộ yêu cầu giao hàng.

### 3.3. Thiết kế test case từ yêu cầu

Test case cần xác định **đầu vào, điều kiện tiên quyết, bước thực hiện, kết quả mong đợi và liên kết tới yêu cầu**. Bảng dưới tập trung vào các trường hợp của hàm tính phí; “bị từ chối” nghĩa là hàm phát sinh ngoại lệ tương ứng.

| Test ID | Yêu cầu | `subtotal_vnd` | `discount_vnd` | Kết quả mong đợi | Mục đích |
| --- | --- | ---: | ---: | --- | --- |
| TC-01 | SHIP-01 | 500.000 | 0 | 0 VND | Đúng ngưỡng |
| TC-02 | SHIP-01 | 499.999 | 0 | 30.000 VND | Ngay dưới ngưỡng |
| TC-03 | SHIP-01 | 500.001 | 0 | 0 VND | Ngay trên ngưỡng |
| TC-04 | SHIP-01 | 520.000 | 20.000 | 0 VND | Sau giảm giá vẫn bằng ngưỡng |
| TC-05 | SHIP-01 | 520.000 | 20.001 | 30.000 VND | Giảm giá khiến xuống dưới ngưỡng |
| TC-06 | SHIP-02 | 100.000 | 100.001 | `ValueError` | Giảm giá vượt tổng tiền |
| TC-07 | SHIP-02 | -1 | 0 | `ValueError` | Tổng tiền âm |
| TC-08 | SHIP-02 | 100.000 | -1 | `ValueError` | Giảm giá âm |
| TC-09 | SHIP-02 | `500000.0` | 0 | `TypeError` | Không nhận kiểu số thực |

Ví dụ, nếu người viết mã dùng `subtotal_vnd >= 500_000` thay vì dùng số tiền **sau giảm giá**, TC-05 sẽ phát hiện sai khác giữa kết quả thực tế (0 VND) và mong đợi (30.000 VND). Các test chỉ chứa đơn không giảm giá có thể bỏ sót lỗi này.

Một test case đầy đủ cho TC-05 có thể viết như sau:

- **Tiền điều kiện:** áp dụng chính sách giao hàng tiêu chuẩn cho đơn nội địa; tổng tiền hàng trước giảm giá là 520.000 VND; mức giảm hợp lệ là 20.001 VND.
- **Bước thực hiện:** gọi hàm tính phí hoặc nhập dữ liệu tương đương qua API thanh toán.
- **Kết quả mong đợi:** tổng sau giảm giá là 499.999 VND; phí giao hàng là 30.000 VND.
- **Bằng chứng khi chạy:** lưu test ID, mã phiên bản, môi trường, kết quả pass/fail, log hoặc phản hồi API liên quan.

### 3.4. Tự động hóa phần logic ổn định

Với `pytest`, nhóm có thể chạy lại tập test biên ở mỗi lần sửa mã:

```python
# test_shipping.py
import pytest
from shipping import calculate_shipping_fee


@pytest.mark.parametrize(
    ("subtotal", "discount", "expected"),
    [
        (500_000, 0, 0),
        (499_999, 0, 30_000),
        (500_001, 0, 0),
        (520_000, 20_000, 0),
        (520_000, 20_001, 30_000),
    ],
    ids=["TC-01", "TC-02", "TC-03", "TC-04", "TC-05"],
)
def test_shipping_fee_at_boundaries(subtotal, discount, expected):
    assert calculate_shipping_fee(subtotal, discount) == expected


@pytest.mark.parametrize(
    ("subtotal", "discount", "error_type"),
    [
        (100_000, 100_001, ValueError),
        (-1, 0, ValueError),
        (100_000, -1, ValueError),
        (500_000.0, 0, TypeError),
    ],
    ids=["TC-06", "TC-07", "TC-08", "TC-09"],
)
def test_shipping_fee_rejects_invalid_inputs(subtotal, discount, error_type):
    with pytest.raises(error_type):
        calculate_shipping_fee(subtotal, discount)
```

Đoạn code test mô tả cách triển khai và kết quả kỳ vọng; **không mặc định đã được chạy** trong một hệ thống thực tế. Khi thực thi, log CI cần gắn với một commit/build cụ thể để kết quả có giá trị truy vết.

Đối với `REQ-SHIP-03`, nên bổ sung tối thiểu:

1. **IT-SHIP-01 (integration):** tạo đơn qua API với giỏ hàng và mức giảm đã biết, kiểm tra phí trả về và phí lưu trong cơ sở dữ liệu đều là 30.000 VND khi tổng sau giảm là 499.999 VND.
2. **E2E-SHIP-01 (end-to-end):** trên giao diện thanh toán, áp dụng giảm giá, kiểm tra phí trước khi xác nhận, hoàn tất đơn và đối chiếu phí trong trang chi tiết đơn.
3. **IT-SHIP-02 (tình huống thay đổi dữ liệu):** thay đổi mã giảm giá hoặc nội dung giỏ hàng giữa các thao tác phù hợp, kiểm tra hệ thống tính lại hoặc chặn xác nhận theo quy tắc đã thống nhất, tránh lưu phí cũ.

Các test này cần có môi trường API, cơ sở dữ liệu, tài khoản thử nghiệm, giỏ hàng, mã giảm giá và cách kiểm soát trạng thái dữ liệu. Chúng có chi phí thực thi và bảo trì lớn hơn unit test, nhưng phát hiện lỗi liên kết giữa các tầng mà unit test không thấy.

## 4. Truy vết yêu cầu ↔ mã nguồn ↔ kiểm thử ↔ bàn giao

**Truy vết (traceability)** là khả năng lần theo một yêu cầu đến hiện vật liên quan, và lần ngược từ hiện vật trở về lý do nó tồn tại. Quan hệ thường là **nhiều-nhiều**: một yêu cầu có thể được thực hiện bởi nhiều thành phần và được kiểm chứng bởi nhiều test; một test cũng có thể kiểm tra nhiều yêu cầu.

### 4.1. Ma trận truy vết tối thiểu

| Yêu cầu | Phần hiện thực dự kiến | Test / kiểm chứng | Dấu vết trong bản bàn giao |
| --- | --- | --- | --- |
| REQ-SHIP-01 | Hàm `calculate_shipping_fee`, phần cấu hình chính sách phí | TC-01 đến TC-05 | Commit/build chứa quy tắc; kết quả unit test gắn với build |
| REQ-SHIP-02 | Kiểm tra dữ liệu của hàm, kiểm tra yêu cầu đầu vào tại API | TC-06 đến TC-09; test xác thực API | Kết quả test đầu vào sai; mã lỗi/phản hồi API đã thống nhất |
| REQ-SHIP-03 | Dịch vụ tạo đơn, API thanh toán, lưu trữ đơn và UI | IT-SHIP-01, IT-SHIP-02, E2E-SHIP-01 | Kết quả test tích hợp/E2E, ghi chú phát hành, phiên bản triển khai |

**Lưu ý:** các cột “phần hiện thực” và “dấu vết” ở đây là **thiết kế minh họa**. Khi làm việc với dự án thật, thay mô tả chung bằng đường dẫn mã, ID pull request, test run, commit hash hoặc mã build có thể tra cứu được.

Một ma trận có ích phải hỗ trợ cả hai hướng:

- **Xuôi:** `REQ-SHIP-01 → code tính phí → TC-01...TC-05 → kết quả test → build được bàn giao`. Hướng này giúp chứng minh một quy tắc đã được hiện thực và kiểm tra.
- **Ngược:** `Test TC-05 thất bại → code tính phí → REQ-SHIP-01 → người chịu trách nhiệm nghiệp vụ`. Hướng này giúp xác định phải sửa gì và xin xác nhận của ai.

Nếu một test không gắn với yêu cầu nào, không nhất thiết phải xóa: đó có thể là test hồi quy, an toàn, độ tin cậy hoặc một yêu cầu còn chưa được ghi nhận. Nhóm cần giải thích giá trị của test và liên kết với rủi ro/chính sách chất lượng liên quan.

### 4.2. Các lỗ hổng truy vết thường gặp

| Dấu hiệu | Rủi ro | Việc nên làm |
| --- | --- | --- |
| Yêu cầu có code nhưng chưa có test | Lỗi dễ lọt qua khi sửa tính năng | Thiết kế test theo tiêu chí chấp nhận và mức rủi ro |
| Có test nhưng không xác định được yêu cầu hoặc rủi ro | Khó bảo trì, khó biết tác động khi yêu cầu đổi | Bổ sung ID, mục đích và kỳ vọng của test |
| Test pass ở commit cũ, bản phát hành dùng commit mới | Không có bằng chứng trực tiếp cho đúng bản bàn giao | Chạy kiểm tra thích hợp với đúng artifact/commit sẽ phát hành |
| UI đúng nhưng dữ liệu lưu sai | Mất nhất quán, ảnh hưởng đơn hàng và đối soát | Thêm integration test và kiểm tra dữ liệu lưu |
| Yêu cầu thay đổi nhưng test giữ kết quả cũ | Test đúng theo quy tắc đã lỗi thời | Cập nhật baseline yêu cầu, code và test đồng bộ |

Không nhất thiết tạo bảng thủ công cho mọi dòng mã. Có thể lưu liên kết qua công cụ quản lý yêu cầu, nhãn test, pull request và pipeline. Điều quan trọng là **truy ra được lý do, phạm vi ảnh hưởng và bằng chứng** khi cần.

## 5. Kiểm thử là vòng phản hồi giữa yêu cầu và code

### 5.1. Phân biệt error, defect và failure

Ba khái niệm này mô tả các mắt xích khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ ở chức năng giao hàng |
| --- | --- | --- |
| **Error (sai sót của con người)** | Sai lầm khi hiểu, thiết kế hoặc lập trình | Lập trình viên hiểu nhầm rằng ngưỡng phải tính trước giảm giá |
| **Defect / bug (khiếm khuyết)** | Sai lệch tồn tại trong yêu cầu, thiết kế, mã hoặc hiện vật khác | Câu điều kiện dùng `subtotal_vnd` thay cho số tiền sau giảm |
| **Failure (sự cố/hành vi sai khi thực thi)** | Hệ thống thể hiện kết quả khác mong đợi trong điều kiện chạy cụ thể | Với 520.000 VND và giảm 20.001 VND, hệ thống hiển thị 0 VND thay vì 30.000 VND |

Một defect không phải lúc nào cũng tạo failure ở mọi lần chạy. Nếu chỉ test đơn không có giảm giá, sai lệch có thể nằm im. Đây là lý do cần dữ liệu biên, điều kiện tương tác và phân tích rủi ro.

### 5.2. Từ thất bại kiểm thử đến bản sửa có bằng chứng

Ví dụ phiếu lỗi **DEFECT-SHIP-017 (giả định)**:

| Trường | Nội dung |
| --- | --- |
| Tiêu đề | Miễn phí giao hàng sai khi tổng sau giảm giá dưới 500.000 VND |
| Liên kết | REQ-SHIP-01, TC-05 |
| Phiên bản / môi trường | Mã build đang kiểm tra, môi trường kiểm thử và cấu hình chính sách phí |
| Bước tái hiện | Tạo đơn nội địa, tổng hàng 520.000 VND, giảm 20.001 VND; mở thanh toán |
| Kết quả mong đợi | Tổng sau giảm 499.999 VND, phí giao hàng 30.000 VND |
| Kết quả thực tế | Phí giao hàng 0 VND |
| Bằng chứng | Phản hồi API, ảnh chụp UI/log, dữ liệu test và thời điểm chạy |
| Mức ảnh hưởng | Đánh giá theo thiệt hại nghiệp vụ, phạm vi người dùng và khả năng xảy ra |

Quy trình xử lý hợp lý là **tái hiện → tìm nguyên nhân → sửa mã hoặc làm rõ yêu cầu → review → chạy lại test thất bại → chạy hồi quy liên quan → ghi kết quả trên đúng build**. Đừng tự động “sửa test cho xanh” nếu chưa xác minh kỳ vọng với yêu cầu.

## 6. Chọn cấp độ và loại kiểm thử theo loại rủi ro

Cùng một yêu cầu có thể cần nhiều cách kiểm tra, vì mỗi cách quan sát một lớp khác nhau của sản phẩm.

| Cấp độ / hoạt động | Mục tiêu chính | Ví dụ với phí giao hàng |
| --- | --- | --- |
| **Đánh giá tĩnh (review, static analysis)** | Tìm chỗ mơ hồ, thiếu điều kiện, vấn đề mã mà không nhất thiết thực thi | Review công thức “sau giảm giá”, kiểu dữ liệu tiền, quy tắc API |
| **Unit test** | Kiểm tra đơn vị logic nhỏ, có thể cô lập | TC-01 đến TC-09 cho hàm tính phí |
| **Integration test** | Kiểm tra sự phối hợp API, dịch vụ, cơ sở dữ liệu và thành phần ngoài | Phí tính ở API khớp phí lưu trong đơn |
| **System / end-to-end test** | Kiểm tra luồng người dùng trên hệ thống tích hợp | Chọn hàng → áp dụng giảm giá → thanh toán → xem đơn |
| **Acceptance test / UAT** | Xác nhận nghiệp vụ và mức phù hợp với nhu cầu | Đại diện nghiệp vụ chấp nhận chính sách, thông tin hiển thị và quy trình |

Các **loại kiểm thử** mô tả thuộc tính cần đánh giá: kiểm thử chức năng (functional), hiệu năng, bảo mật, khả dụng, tương thích, khả năng truy cập (accessibility), khả năng phục hồi... Chẳng hạn phí giao hàng có thể **đúng giá trị** nhưng API quá chậm, hoặc một người dùng truy cập được đơn của người khác; unit test tính phí sẽ không kiểm chứng các rủi ro đó.

**Kiểm thử hồi quy (regression testing)** là mục tiêu kiểm tra những hành vi cũ còn đúng sau thay đổi; nó có thể diễn ra ở nhiều cấp độ.

### 6.1. Kiểm thử thủ công và tự động hỗ trợ nhau

- **Ưu tiên tự động hóa** phép tính lặp lại, dữ liệu biên và luồng ổn định, có thể kiểm tra kết quả một cách xác định. Unit test của hàm tính phí là ví dụ phù hợp.
- **Ưu tiên kiểm thử thủ công có định hướng hoặc khám phá** khi cần đánh giá trải nghiệm, thông báo lỗi, yêu cầu còn mơ hồ, tình huống mới hoặc rủi ro chưa được mô hình hóa.
- **Kết hợp hai cách** với nghiệp vụ quan trọng: automation chạy hồi quy trên mỗi thay đổi; tester và người sở hữu nghiệp vụ khám phá các kịch bản tương tác, trạng thái bất thường.

Không cần tự động hóa mọi thứ. Giá trị của một test phụ thuộc vào **rủi ro nó phát hiện, độ tin cậy, chi phí bảo trì và tốc độ phản hồi**, không chỉ vào việc test đó có chạy bằng script.

### 6.2. Dữ liệu và môi trường là một phần của bằng chứng

Để kết quả có thể lặp lại, test phải nêu rõ:

1. **Dữ liệu:** tiền hàng, giảm giá, loại địa chỉ, loại tài khoản, trạng thái đơn và ràng buộc dữ liệu; có cả giá trị điển hình, biên, không hợp lệ và tổ hợp quan trọng.
2. **Môi trường:** build/commit, cấu hình miễn phí giao hàng, phiên bản dịch vụ, cơ sở dữ liệu, trình duyệt hoặc thiết bị nếu liên quan.
3. **Phụ thuộc:** API bên ngoài, kho dữ liệu, thời gian hệ thống; dùng mock/stub khi cần cô lập unit test, nhưng phải có kiểm tra tích hợp với phụ thuộc thật hoặc môi trường đại diện theo mức rủi ro.
4. **Khả năng tái tạo:** cách khởi tạo và dọn dữ liệu, tránh phụ thuộc vào trạng thái tồn dư, bảo vệ thông tin nhạy cảm trong dữ liệu kiểm thử.

Một test “pass trên máy của tôi” nhưng không biết chạy từ build nào hoặc dựa vào dữ liệu nào là bằng chứng yếu cho quyết định bàn giao.

## 7. Từ kết quả kiểm thử đến quyết định bàn giao

**Sản phẩm bàn giao** thường bao gồm phần mềm có thể chạy (artifact, container, gói cài đặt hoặc phiên bản triển khai) cùng thông tin để sử dụng, vận hành và kiểm chứng nó. Test script và báo cáo test là **bằng chứng hỗ trợ quyết định**, không phải vật thay thế cho sản phẩm.

Một quy trình phát hành có thể dùng các mốc sau:

| Mốc | Câu hỏi cần trả lời | Bằng chứng điển hình |
| --- | --- | --- |
| Trước khi lập trình | Yêu cầu đã rõ, có tiêu chí chấp nhận và xác định rủi ro quan trọng chưa? | Yêu cầu được thống nhất, ví dụ dữ liệu, review |
| Trước khi gộp mã | Thay đổi có đúng quy tắc, có test liên quan và được review chưa? | Pull request, unit test, static checks, review |
| Trước khi phát hành | Các luồng quan trọng chạy trên đúng bản build chưa, defect còn mở ảnh hưởng thế nào? | Integration/E2E/UAT, danh sách defect, ma trận truy vết |
| Khi bàn giao | Biết chính xác bản nào, cấu hình nào, cách triển khai và khôi phục nếu lỗi không? | Mã phiên bản/commit, release notes, hướng dẫn triển khai và rollback |
| Sau phát hành | Hành vi thực tế có tiếp tục đáp ứng nhu cầu không? | Giám sát, phản hồi người dùng, sự cố, yêu cầu thay đổi |

Một **điều kiện sẵn sàng phát hành (release gate)** có thể quy định: tất cả test bắt buộc cho rủi ro cao phải đạt; lỗi nghiêm trọng còn mở phải được xử lý hoặc được người có thẩm quyền chấp nhận rủi ro rõ ràng; artifact được kiểm tra phải trùng với artifact dự kiến bàn giao. Ngưỡng cụ thể do dự án quyết định, không có một tỷ lệ pass duy nhất phù hợp mọi hệ thống.

### 7.1. Độ bao phủ nào thực sự có ý nghĩa?

Nhóm nên phân biệt:

- **Requirement coverage:** bao nhiêu yêu cầu trong phạm vi có test hoặc hoạt động xác minh gắn với chúng; cần kiểm tra thêm kết quả thực thi và mức đầy đủ của kịch bản.
- **Code coverage:** bao nhiêu dòng/nhánh mã được test thực thi. Đây là tín hiệu về vùng chưa chạy tới, **không chứng minh** test có assertion đúng hoặc yêu cầu đúng.
- **Risk coverage:** các tình huống có tác động lớn và khả năng xảy ra đáng kể đã được kiểm tra đến đâu, có rủi ro nào chưa có bằng chứng.
- **Test pass rate:** tỷ lệ lượt test đạt trên tổng lượt test đã chạy trong một tập cụ thể, với môi trường và phiên bản cụ thể; không đo các tình huống chưa được viết thành test.

Ví dụ, 10/12 yêu cầu có test liên kết tương ứng **83,3% coverage theo số yêu cầu**. Nếu 2 yêu cầu chưa kiểm tra lại liên quan tới tính tiền và quyền truy cập dữ liệu, rủi ro bàn giao vẫn có thể rất cao. Tương tự, **95% code coverage** không bảo đảm REQ-SHIP-03, vì việc ghi vào cơ sở dữ liệu có thể chưa được kiểm tra tính nhất quán.

Thay vì chỉ báo cáo một con số, hãy tổng hợp: **yêu cầu và kịch bản rủi ro cao; test đã chạy trên build nào; kết quả; defect còn mở; giới hạn môi trường; quyết định và người chịu trách nhiệm**.

### 7.2. Khi một yêu cầu thay đổi, những gì phải thay đổi theo?

Giả sử chủ sản phẩm đổi ngưỡng miễn phí từ **500.000 VND** sang **600.000 VND**, giữ nguyên phí 30.000 VND. Một thay đổi được kiểm soát cần:

1. Cập nhật phiên bản của `REQ-SHIP-01` và tiêu chí chấp nhận, làm rõ ngày/điều kiện áp dụng chính sách mới.
2. Xác định vị trí chứa ngưỡng trong cấu hình hoặc mã, cùng những nơi hiển thị nội dung chính sách.
3. Đổi các kỳ vọng test biên thành 599.999, 600.000, 600.001 VND; thêm test cho tác động sau giảm giá; cập nhật integration/E2E nếu cần.
4. Chạy lại test phù hợp trên bản build chứa thay đổi và ghi nhận kết quả, rủi ro còn lại.
5. Cập nhật tài liệu, release notes và thông tin cấu hình/triển khai; đối chiếu artifact bàn giao với kết quả kiểm thử.

Nếu chỉ thay hằng số trong code mà giữ test và tài liệu cũ, test có thể thất bại dù mã đúng theo chính sách mới. Nếu chỉ cập nhật kỳ vọng trong test để test pass mà chưa được chủ sản phẩm xác nhận, nhóm có thể đang hợp thức hóa một thay đổi sai.

## 8. Một chu trình thực hành có thể áp dụng ngay

Với mỗi tính năng nhỏ, có thể dùng chu trình:

1. **Hiểu nhu cầu:** xác định người dùng, mục tiêu, phạm vi, ràng buộc và rủi ro.
2. **Viết yêu cầu kiểm chứng được:** gắn ID, tiêu chí chấp nhận, ví dụ đúng/sai và trường hợp biên.
3. **Thiết kế kiểm thử sớm:** chọn test theo yêu cầu và rủi ro, nêu dữ liệu, môi trường, cấp độ và người chịu trách nhiệm.
4. **Hiện thực và review:** liên kết issue/yêu cầu với mã nguồn, pull request và thay đổi cấu hình.
5. **Thực thi, ghi nhận, sửa lỗi:** lưu kết quả theo test ID và build; tạo defect đủ bước tái hiện; chạy hồi quy sau sửa.
6. **Đối chiếu trước bàn giao:** xác nhận yêu cầu quan trọng đã được kiểm chứng, nhận diện rủi ro chưa giải quyết và chuẩn bị chính xác artifact cùng hướng dẫn sử dụng/triển khai.
7. **Nhận phản hồi sau bàn giao:** dùng lỗi sản xuất và ý kiến người dùng để điều chỉnh yêu cầu, bổ sung test hồi quy và cải thiện vòng tiếp theo.

Một cách ghi nhớ là đặt bốn câu hỏi liên tiếp: **“Cần gì?” → “Đã làm gì?” → “Chứng minh bằng cách nào?” → “Bàn giao đúng phiên bản nào?”**. Nếu thiếu một câu trả lời có thể kiểm tra, chuỗi từ yêu cầu đến sản phẩm còn một mắt xích yếu.

## 9. Bài tập vận dụng và tự kiểm tra

### Bài tập 1: Xây ma trận truy vết

Cho yêu cầu mới: “Đơn nội địa có tổng sau giảm giá từ 500.000 VND được miễn phí giao hàng tiêu chuẩn, nhưng giao hỏa tốc luôn tính phí riêng.”

Hãy phác thảo:

- Hai ID yêu cầu tách biệt cho giao tiêu chuẩn và giao hỏa tốc.
- Ít nhất ba trường hợp biên hoặc trường hợp kết hợp.
- Vị trí code hoặc cấu hình cần quan sát và hai cấp độ kiểm thử phù hợp.
- Bằng chứng cần giữ để chứng minh bản phát hành đã hiện thực cả hai quy tắc.

**Gợi ý đối chiếu:** test đơn 500.000 VND với giao tiêu chuẩn, đơn 499.999 VND với giao tiêu chuẩn, và đơn 500.000 VND với giao hỏa tốc. Chỉ thử ba mức tiền với cùng một loại giao hàng sẽ bỏ qua rủi ro tương tác giữa **loại dịch vụ** và **ngưỡng phí**.

### Bài tập 2: Phân tích failure

Ở môi trường test, một đơn có tổng hàng 520.000 VND, giảm 20.001 VND nhưng API trả về phí 0 VND.

**Câu hỏi:** Hành vi sai là failure hay defect? Cần thêm gì để báo cáo lỗi có thể tái hiện? Test nào trong bảng đã được thiết kế để phát hiện tình huống này?

**Đáp án tham khảo:** kết quả sai quan sát được là **failure**; khi điều tra có thể phát hiện **defect** như điều kiện so sánh tổng trước giảm giá. Cần ID yêu cầu, build, môi trường, dữ liệu, bước tái hiện, kết quả mong đợi/thực tế và log. **TC-05** là test unit phù hợp; nên có thêm test API tương ứng nếu lỗi xuất hiện ở tầng tích hợp.

### Bài tập 3: Quyết định phát hành

Một nhóm báo cáo: “Unit test đạt 100%, code coverage 96%”, nhưng chưa kiểm tra phí lưu vào cơ sở dữ liệu có khớp với phí trên UI không.

**Câu hỏi:** Có đủ bằng chứng để khẳng định REQ-SHIP-03 đạt chưa?

**Đáp án:** **Chưa.** Thông số unit test và code coverage không trực tiếp chứng minh tính nhất quán giữa giao diện, API và dữ liệu lưu. Cần kiểm tra tích hợp hoặc end-to-end trên build định bàn giao và đánh giá ảnh hưởng nếu chưa thể chạy kiểm thử đó.

---

## Tóm tắt kiến thức

**Yêu cầu** xác định hành vi và giá trị mong đợi; **mã nguồn** hiện thực hành vi; **kiểm thử** đối chiếu đặc tả với kết quả chạy và kiểm tra mức phù hợp nhu cầu; **sản phẩm bàn giao** là phiên bản cụ thể đi kèm bằng chứng, tài liệu và thông tin vận hành. Một quy trình kiểm thử có giá trị khi duy trì **truy vết hai chiều**, dùng dữ liệu và môi trường tái tạo được, chọn mức kiểm thử theo **rủi ro**, quản lý defect bằng bằng chứng và gắn kết quả với **đúng phiên bản bàn giao**.
