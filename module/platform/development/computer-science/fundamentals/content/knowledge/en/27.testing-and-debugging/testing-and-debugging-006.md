# Kiểm thử hồi quy và bảo vệ hành vi đã được xác nhận

Trong phát triển phần mềm, một thay đổi có thể sửa được lỗi hiện tại nhưng vô tình làm hỏng chức năng đã hoạt động trước đó. **Kiểm thử hồi quy (regression testing)** là hoạt động kiểm tra xem những hành vi vốn đã được xác nhận có còn đúng sau khi mã nguồn, cấu hình, dữ liệu, thư viện hoặc môi trường thay đổi hay không. Mục tiêu không chỉ là tìm lỗi mới: đó còn là lưu giữ bằng chứng về những cam kết mà hệ thống cần tiếp tục đáp ứng.

Chủ đề này thuộc chương **Kiểm thử và gỡ lỗi** của nền tảng khoa học máy tính. Các kiểm thử hồi quy dựa trên logic điều kiện, cách biểu diễn dữ liệu, thuật toán và bất biến; ở mức tích hợp, chúng còn kiểm chứng giao tiếp với hệ điều hành, mạng, cơ sở dữ liệu và các thành phần khác. Vì vậy, hiểu hành vi cần bảo vệ quan trọng không kém việc biết chạy một bộ kiểm thử tự động.

## 1. Hồi quy là gì và vì sao có thể xảy ra?

**Hồi quy (regression)** xảy ra khi một thay đổi khiến một hành vi trước đó đúng theo yêu cầu trở nên sai, hoặc làm suy giảm một thuộc tính đã được cam kết như quyền truy cập, tính toàn vẹn dữ liệu hay thời gian phản hồi.

Ví dụ:

- Một lần tối ưu tìm kiếm làm kết quả không còn giữ thứ tự ưu tiên đã quy định.
- Sửa lỗi giảm giá khiến đơn hàng đúng ngưỡng không còn được miễn phí vận chuyển.
- Nâng phiên bản thư viện làm API trả `null` thay vì danh sách rỗng.
- Thay đổi cấu trúc cơ sở dữ liệu khiến báo cáo bỏ sót một số giao dịch cũ.
- Thêm bộ nhớ đệm làm người dùng thấy thông tin đã lỗi thời.
- Cập nhật logic phân quyền làm tài khoản không có quyền lại đọc được dữ liệu riêng tư.

Một thay đổi có thể **đúng ở phần vừa sửa** nhưng vẫn tạo ra hồi quy ở nơi khác. Nguyên nhân thường nằm ở hợp đồng chưa được ghi rõ, phụ thuộc ẩn, giả định giữa các thành phần, phạm vi kiểm thử thiếu hoặc dữ liệu biên chưa được xét.

### 1.1. Phân biệt các hoạt động kiểm thử dễ nhầm

| Hoạt động | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Retesting / confirmation testing** | Lỗi đã biết có thực sự được sửa? | Ca đơn 500.000 đồng trước đây tính phí sai, sau sửa đã miễn phí chưa? |
| **Regression testing** | Những hành vi đúng trước đó có bị thay đổi làm hỏng không? | Đơn dưới ngưỡng vẫn tính 20.000 đồng? Giao hàng nhanh vẫn có phí? |
| **Smoke testing** | Bản xây dựng có đủ ổn định để tiếp tục kiểm thử? | Ứng dụng khởi động và API chính phản hồi? |
| **Integration testing** | Các thành phần giao tiếp và phối hợp đúng? | API đặt hàng lấy phí vận chuyển rồi lưu tổng tiền đúng? |
| **End-to-end testing** | Luồng người dùng qua hệ thống hoạt động đúng? | Từ giỏ hàng đến xác nhận thanh toán hiển thị đúng tổng? |

Các khái niệm này **không loại trừ nhau**. Một bài kiểm thử tích hợp hoặc end-to-end có thể nằm trong bộ kiểm thử hồi quy; một ca retest từng bắt lỗi có thể được giữ lại để bảo vệ khỏi lỗi tái xuất.

### 1.2. Kiểm thử hồi quy dựa trên hợp đồng hành vi

Một hành vi đã được xác nhận cần có **cơ sở đối chiếu (test oracle)**, chẳng hạn yêu cầu nghiệp vụ, hợp đồng API, quy tắc toán học, bất biến hoặc kết quả được người phụ trách xác nhận. Không nên mặc định rằng “phiên bản cũ chạy như vậy” đồng nghĩa “hành vi đó đúng”.

Có thể mô tả một hợp đồng bằng:

```text
Điều kiện đầu vào + trạng thái ban đầu
    -> kết quả đầu ra
    -> thay đổi trạng thái / tác dụng phụ
    -> đặc tính phi chức năng cần đáp ứng
```

Một phép kiểm chỉ so sánh giá trị trả về có thể bỏ sót việc ghi dữ liệu hai lần, gửi thông báo thừa, thay đổi quyền truy cập hoặc phá vỡ hiệu năng. Ngược lại, kiểm tra quá sát từng bước cài đặt làm kiểm thử dễ hỏng khi refactor, dù hành vi bên ngoài không đổi.

## 2. Ví dụ xuyên suốt: bảo vệ quy tắc phí vận chuyển

Giả sử hệ thống bán hàng có hợp đồng nghiệp vụ đã thống nhất:

1. Tổng tiền hàng (`subtotal`) là giá trị `Decimal` không âm và hữu hạn.
2. **Giao hàng tiêu chuẩn:** đơn **từ 500.000 đồng trở lên** được miễn phí; dưới mức đó tính 20.000 đồng.
3. **Giao hàng nhanh:** luôn có phí 40.000 đồng, không áp dụng ngưỡng miễn phí.
4. Giá trị `express` là Boolean; dữ liệu sai miền phải được từ chối rõ ràng.
5. Hàm chỉ tính phí, không ghi cơ sở dữ liệu hay gọi dịch vụ bên ngoài.

Từ hợp đồng này ta viết một triển khai minh họa bằng Python:

```python
from decimal import Decimal

FREE_THRESHOLD = Decimal("500000")
STANDARD_FEE = Decimal("20000")
EXPRESS_FEE = Decimal("40000")

def shipping_fee(subtotal: Decimal, *, express: bool = False) -> Decimal:
    if not isinstance(subtotal, Decimal) or not subtotal.is_finite():
        raise ValueError("subtotal must be a finite Decimal")
    if subtotal < 0:
        raise ValueError("subtotal must be non-negative")
    if not isinstance(express, bool):
        raise TypeError("express must be bool")

    if express:
        return EXPRESS_FEE
    if subtotal >= FREE_THRESHOLD:
        return Decimal("0")
    return STANDARD_FEE
```

Dùng `Decimal` tránh sai số biểu diễn nhị phân thường gặp khi dùng `float` cho số tiền. Ví dụ trên giả định tiền đồng có giá trị nguyên và không bàn đến thuế, mã giảm giá hay chi phí từ bên vận chuyển; các quy tắc đó cần được mô tả riêng nếu hệ thống có sử dụng.

### 2.1. Chọn ca kiểm thử từ hợp đồng

| Tình huống | `subtotal` | `express` | Phí mong đợi | Lý do |
| --- | ---: | :---: | ---: | --- |
| Đơn rất nhỏ | 0 | `False` | 20.000 | Miền hợp lệ, chưa đạt ngưỡng |
| Ngay dưới ngưỡng | 499.999 | `False` | 20.000 | Kiểm tra nhánh trước ranh giới |
| Đúng ngưỡng | 500.000 | `False` | 0 | Chặn lỗi đổi `>=` thành `>` |
| Ngay trên ngưỡng | 500.001 | `False` | 0 | Kiểm tra nhánh sau ranh giới |
| Giao hàng nhanh | 700.000 | `True` | 40.000 | Đảm bảo chính sách nhanh không bị miễn phí |
| Tổng âm | -1 | `False` | `ValueError` | Không cho trạng thái tiền không hợp lệ |
| Tổng không hữu hạn | `NaN` | `False` | `ValueError` | Từ chối đầu vào đặc biệt |
| Cờ sai kiểu | 200.000 | `"yes"` | `TypeError` | Không âm thầm diễn giải chuỗi là `True` |

Một trường hợp sát biên có thể phát hiện bug mà hàng chục ca giá trị thông thường không thấy. Những ca sai miền cũng bảo vệ cách hệ thống **từ chối dữ liệu**: hành vi lỗi được mong đợi là một phần hợp đồng.

### 2.2. Viết bộ kiểm thử hồi quy bằng `unittest`

Các kiểm thử sau dùng thư viện chuẩn Python, có thể đặt cạnh mã cài đặt trong dự án minh họa:

```python
import unittest
from decimal import Decimal

class TestShippingFee(unittest.TestCase):
    def test_standard_shipping_boundary(self):
        cases = [
            ("0", "20000"),
            ("499999", "20000"),
            ("500000", "0"),
            ("500001", "0"),
        ]
        for subtotal, expected in cases:
            with self.subTest(subtotal=subtotal):
                actual = shipping_fee(Decimal(subtotal))
                self.assertEqual(actual, Decimal(expected))

    def test_express_keeps_its_fee_above_threshold(self):
        actual = shipping_fee(Decimal("700000"), express=True)
        self.assertEqual(actual, Decimal("40000"))

    def test_rejects_negative_subtotal(self):
        with self.assertRaises(ValueError):
            shipping_fee(Decimal("-1"))

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            shipping_fee(Decimal("NaN"))

    def test_rejects_non_boolean_express_flag(self):
        with self.assertRaises(TypeError):
            shipping_fee(Decimal("200000"), express="yes")

if __name__ == "__main__":
    unittest.main()
```

Kiểm thử được viết theo **đầu vào và đầu ra đã cam kết**, nên có thể giữ nguyên khi chuyển từ câu lệnh `if` sang bảng quy tắc, tách hàm hoặc tối ưu cấu trúc dữ liệu. Nếu cần đổi chính sách miễn phí, phải cập nhật hợp đồng và điều chỉnh kỳ vọng bằng một quyết định có thể truy vết.

### 2.3. Lỗi tái xuất sau khi refactor

Một lập trình viên rút gọn điều kiện:

```python
# Đoạn thay đổi có lỗi:
if subtotal > FREE_THRESHOLD:
    return Decimal("0")
```

Với `subtotal = Decimal("500000")`, hàm mới trả 20.000 thay vì 0. Ca `test_standard_shipping_boundary` ở giá trị đúng ngưỡng báo thất bại. Đây là **regression được kiểm thử phát hiện**: một hành vi đã đúng ở phiên bản trước trở thành sai sau thay đổi.

Ca kiểm thử tốt không chỉ ghi lại “đã từng có bug”. Nó cho người sửa biết **điều kiện nào bị vi phạm** và cung cấp ví dụ tái hiện đủ nhỏ để tìm nguyên nhân.

## 3. Từ phát hiện lỗi tới kiểm thử hồi quy bền vững

Khi phát hiện một lỗi, cách làm đáng tin cậy là biến tình huống đó thành một kiểm thử có thể lặp lại:

```mermaid
flowchart TD
    A[Nhận báo cáo lỗi hoặc rủi ro] --> B[Xác nhận hợp đồng và ví dụ tái hiện]
    B --> C[Viết kiểm thử thể hiện hành vi mong đợi]
    C --> D{Kiểm thử bắt được lỗi ở bản cũ?}
    D -- Chưa --> E[Chỉnh ca kiểm thử hoặc làm rõ oracle]
    E --> C
    D -- Có --> F[Sửa nguyên nhân]
    F --> G[Kiểm thử lỗi cũ đạt]
    G --> H[Chạy kiểm thử hồi quy liên quan]
    H --> I{Có ảnh hưởng ngoài ý muốn?}
    I -- Có --> F
    I -- Không --> J[Giữ test trong CI và review thay đổi]
```

Trong thực tế, không phải lúc nào cũng chạy được bản lỗi cũ (ví dụ lỗi hiếm ở môi trường sản xuất). Nhưng nếu có thể, việc thấy kiểm thử **đỏ trước sửa và xanh sau sửa** là bằng chứng rất mạnh rằng kiểm thử thực sự bảo vệ hành vi cần thiết. Một kiểm thử chỉ xanh ở cả bản lỗi và bản đã sửa có thể chưa kiểm tra đúng tình huống.

Quy trình chi tiết:

1. **Ghi lại hiện tượng:** dữ liệu, thao tác, phiên bản, trạng thái hệ thống, kết quả mong đợi và thực tế.
2. **Kiểm tra oracle:** xác nhận với yêu cầu hoặc người quyết định nghiệp vụ rằng kỳ vọng là đúng.
3. **Thu nhỏ đầu vào:** giữ lại tối thiểu những yếu tố gây lỗi để kiểm thử nhanh và dễ hiểu.
4. **Đưa ca tái hiện vào lớp kiểm thử thích hợp:** ưu tiên mức thấp nhất có thể bộc lộ lỗi; nếu lỗi nằm ở ranh giới nhiều thành phần, cần test tích hợp.
5. **Sửa nguyên nhân:** không vá một đường đi riêng nếu logic chung vẫn sai.
6. **Chạy kiểm thử liên quan và mở rộng theo rủi ro:** tìm nhánh lân cận, nơi gọi, API, dữ liệu có thể bị ảnh hưởng.
7. **Lưu kiểm thử và lý do tồn tại:** tên test, mô tả ngắn hoặc liên kết yêu cầu/issue giúp bảo trì về sau.

Một thay đổi đúng có thể làm nhiều test đỏ vì kỳ vọng cũ **đã không còn hợp lệ**. Khi đó hãy cập nhật test theo hợp đồng mới, cùng bằng chứng phê duyệt. Không nên sửa assertion để “làm xanh CI” trước khi xác định hành vi đúng.

## 4. Bảo vệ hành vi, tránh khóa chặt cách cài đặt

Tính bền vững của bộ kiểm thử phụ thuộc cách thiết kế. Một kiểm thử hồi quy nên thất bại khi **hành vi cần giữ** thay đổi sai, nhưng không nên thất bại chỉ vì người viết đổi tên biến, chuyển từ vòng lặp sang phép ánh xạ hoặc tách một hàm thành hai.

### 4.1. Test theo đầu ra thay vì chi tiết nội bộ

Ví dụ kiểm thử tốt:

```python
self.assertEqual(
    shipping_fee(Decimal("500000")),
    Decimal("0"),
)
```

Nó mô tả quy tắc nghiệp vụ. Trái lại, một kiểm thử buộc hàm phải gọi đúng ba hàm phụ theo đúng thứ tự, dù thứ tự đó không ảnh hưởng kết quả hay tác dụng phụ đã cam kết, sẽ dễ hỏng khi refactor.

Tuy nhiên, **thứ tự cũng có thể là hợp đồng**. Chẳng hạn, yêu cầu phải kiểm tra quyền trước khi truy vấn dữ liệu nhạy cảm; ở tình huống đó kiểm tra thứ tự là hợp lý. Tiêu chí không phải “tránh mock hoàn toàn”, mà là test có chứng minh một cam kết thật hay không.

### 4.2. Những loại hành vi đáng bảo vệ

| Loại hợp đồng | Ví dụ kiểm thử |
| --- | --- |
| Giá trị và kiểu kết quả | Hàm trả `Decimal("0")` tại ngưỡng miễn phí |
| Miền hợp lệ và lỗi | Đầu vào âm bị từ chối đúng cách |
| Tác dụng phụ | Đơn hàng chỉ ghi một lần, không gửi hai email |
| Trạng thái | Đặt hàng thành công giảm tồn kho đúng số lượng |
| Tính tương thích | API vẫn hỗ trợ trường bắt buộc cho ứng dụng cũ |
| Phân quyền | Người dùng A không đọc được hóa đơn của B |
| Tính thời gian | Thao tác đáp ứng giới hạn độ trễ đã xác định |
| Tính chịu lỗi | Gọi lại sau timeout không nhân đôi giao dịch |

Không nhất thiết kiểm tra tất cả loại ở mức unit test. Hãy chọn ranh giới quan sát phù hợp và dùng tầng tích hợp khi hành vi cần nhiều thành phần thật để được kiểm chứng.

### 4.3. Bất biến và kiểm thử dựa trên thuộc tính

Ngoài các trường hợp cụ thể, có thể bảo vệ **bất biến** hoặc **thuộc tính**. Với phí vận chuyển tiêu chuẩn ở ví dụ:

- Phí chỉ nằm trong tập `{0, 20000}` với đầu vào hợp lệ.
- Khi `subtotal >= 500000`, phí tiêu chuẩn luôn bằng 0.
- Khi `0 <= subtotal < 500000`, phí tiêu chuẩn luôn bằng 20.000.
- Phí tiêu chuẩn không tăng khi tổng tiền hàng tăng.
- Phí giao hàng nhanh luôn bằng 40.000, bất kể `subtotal` hợp lệ là bao nhiêu.

Có thể viết thêm kiểm thử đại diện:

```python
def test_standard_shipping_never_increases_with_subtotal(self):
    values = ["0", "100", "499999", "500000", "900000"]
    fees = [shipping_fee(Decimal(value)) for value in values]
    self.assertTrue(
        all(left >= right for left, right in zip(fees, fees[1:]))
    )
```

Bộ kiểm thử dựa trên thuộc tính có thể sinh nhiều đầu vào tự động để tìm phản ví dụ. Tuy vậy, một thuộc tính **quá yếu** có thể vẫn đúng khi mã bị lỗi: điều kiện `>` thay `>=` vẫn giữ tính “phí không tăng”. Vì thế, cần kết hợp thuộc tính tổng quát với các ví dụ biên cụ thể và oracle chính xác.

### 4.4. Kiểm thử đặc trưng (characterization test)

Với hệ thống cũ thiếu tài liệu, đôi khi cần **ghi nhận hành vi hiện tại** trước khi refactor. Characterization test hoặc golden master/snapshot có thể giúp nhận ra sự khác biệt giữa hai phiên bản.

Nhưng dữ liệu hiện tại có thể chứa lỗi lịch sử. Không nên coi mọi đầu ra được chụp lại là đúng về nghiệp vụ. Quy trình hợp lý là:

1. Ghi nhận hành vi hiện tại trên bộ dữ liệu đại diện.
2. Phân loại hành vi đã được xác nhận, hành vi chưa rõ và hành vi biết là sai.
3. Chỉ đưa hành vi được xác nhận vào hợp đồng bảo vệ; hành vi chưa rõ cần hỏi người phụ trách.
4. Khi thay đổi có chủ đích, đánh giá và phê duyệt khác biệt thay vì cập nhật snapshot hàng loạt một cách máy móc.

Snapshot phù hợp với đầu ra lớn, ổn định, có thể review khác biệt. Với một quy tắc ngắn như ngưỡng 500.000, assertion trực tiếp rõ ràng hơn snapshot.

## 5. Chọn phạm vi hồi quy theo mức tác động

Không thể luôn chạy mọi kiểm thử sau mỗi lần sửa. Cần cân bằng **mức rủi ro**, thời gian phản hồi và khả năng phát hiện lỗi. Có thể phân lớp bộ kiểm thử:

| Mức kiểm thử | Mục tiêu | Độ nhanh và độ cô lập thường thấy |
| --- | --- | --- |
| **Unit** | Kiểm chứng hàm và thuật toán nhỏ | Thường nhanh, ít phụ thuộc |
| **Component/service** | Kiểm chứng một dịch vụ cùng phụ thuộc cục bộ | Trung bình, bám hợp đồng thành phần |
| **Integration/contract** | Kiểm chứng ranh giới API, cơ sở dữ liệu, hàng đợi | Chậm hơn, cần môi trường hoặc phụ thuộc |
| **End-to-end (E2E)** | Kiểm chứng hành trình quan trọng của người dùng | Thường tốn chi phí và dễ bị ảnh hưởng môi trường |
| **Phi chức năng** | Hiệu năng, độ tin cậy, bảo mật, khả năng phục hồi | Cần tải hoặc điều kiện chuyên biệt |

Tốc độ không quyết định giá trị của test. Một số lỗi, như giao dịch mất cập nhật khi hai yêu cầu chạy đồng thời, chỉ xuất hiện ở mức tích hợp. Ngược lại, không cần khởi động toàn bộ ứng dụng để kiểm chứng dấu `>=` trong một hàm thuần túy.

### 5.1. Ma trận tác động của thay đổi

| Thay đổi | Hồi quy cần ưu tiên |
| --- | --- |
| Chỉnh nhánh điều kiện, thuật toán | Unit test của hàm, test biên và các nơi gọi chính |
| Thay đổi kiểu dữ liệu/định dạng API | Contract test, consumer test, tuần tự hóa và dữ liệu cũ |
| Thay đổi truy vấn hoặc schema | Kiểm thử tích hợp dữ liệu, di trú, tính toàn vẹn và hiệu năng |
| Thay đổi cache/đồng thời | Kiểm thử nhất quán, race condition, idempotency và thứ tự sự kiện |
| Thay đổi phân quyền | Ma trận vai trò–hành động, kiểm thử truy cập trái phép |
| Nâng thư viện hoặc runtime | Tập trung luồng dùng thư viện, hành vi hệ thống, môi trường triển khai |
| Thay đổi cấu hình vận hành | Smoke test, tích hợp, kiểm thử ranh giới và quan sát thực tế |

Một nguyên tắc thực dụng là **chạy kiểm thử gần nơi sửa trước, sau đó mở rộng theo đồ thị phụ thuộc và mức hậu quả**. Với thay đổi lớn, khó định vị ảnh hưởng, hoặc hệ thống có yêu cầu an toàn cao, cần mở rộng phạm vi dù tốn thời gian hơn.

### 5.2. Mô hình chọn kiểm thử

```mermaid
flowchart TD
    A[Nhận thay đổi] --> B[Xác định hợp đồng và thành phần bị ảnh hưởng]
    B --> C[Chạy unit / kiểm thử tái hiện gần thay đổi]
    C --> D{Kết quả đạt?}
    D -- Không --> E[Điều tra và sửa]
    E --> C
    D -- Có --> F[Chạy integration / contract test liên quan]
    F --> G{Thay đổi có rủi ro rộng?}
    G -- Có --> H[Chạy toàn bộ regression suite và test phi chức năng phù hợp]
    G -- Không --> I[Chạy kiểm thử luồng quan trọng theo quy định CI]
    H --> J[Đánh giá kết quả để quyết định tích hợp]
    I --> J
```

**Chọn lọc không có nghĩa bỏ vĩnh viễn các test ít liên quan.** Các dự án thường chạy nhóm nhanh trên mỗi pull request và chạy bộ đầy đủ theo lịch hoặc trước phát hành. Cách phân chia phải dựa trên rủi ro thực tế, chất lượng khả năng phát hiện và thời gian phản hồi mong muốn.

## 6. Kiểm thử hồi quy trong CI và quy trình thay đổi

**Continuous integration (CI)** giúp chạy kiểm thử có thể lặp lại mỗi khi thay đổi được đưa lên nhánh hoặc pull request. Một pipeline minh họa:

```text
Thay đổi mã
  -> kiểm tra định dạng và phân tích tĩnh
  -> chạy unit test
  -> chạy integration / contract test liên quan
  -> đánh giá coverage và lỗi kiểm thử
  -> review thay đổi
  -> quyết định tích hợp hoặc yêu cầu sửa
```

Khi tích hợp với quá trình phát hành, có thể bổ sung smoke test sau triển khai, kiểm tra số liệu vận hành, canary hoặc rollback nếu có sự cố.

### 6.1. Làm cho kết quả đáng tin cậy

Một test tự động chỉ hữu ích khi kết quả của nó đáng tin:

- **Quyết định (deterministic):** cùng mã, dữ liệu và môi trường kiểm soát được thì kết quả nhất quán.
- **Cô lập:** test không dựa vào dữ liệu bị test khác thay đổi, thứ tự chạy hoặc trạng thái còn sót lại.
- **Có khả năng tái hiện:** khi thất bại, log và đầu vào đủ để người khác điều tra.
- **Nhanh ở mức thích hợp:** test gần mã chạy thường xuyên; test nặng được lên kế hoạch hợp lý.
- **Độc lập với thời điểm:** nếu xử lý ngày giờ, tiêm đồng hồ giả hoặc cố định thời gian trong test.
- **Có kiểm soát mạng/tài nguyên:** dùng môi trường kiểm thử, dữ liệu giả hay dịch vụ mô phỏng khi phù hợp; dùng tích hợp thật ở những phép kiểm cần xác nhận hợp đồng thực tế.

Ví dụ, test phụ thuộc trực tiếp vào thời gian hiện tại có thể chạy đúng vào buổi sáng nhưng sai sau nửa đêm, dù mã không đổi. Cách sửa là kiểm soát đầu vào thời gian và bổ sung test riêng cho chuyển ngày hoặc múi giờ.

### 6.2. Khi có flaky test

**Flaky test** là kiểm thử đôi lúc đạt, đôi lúc thất bại dù không có thay đổi thích hợp trong mã hoặc hợp đồng. Nguyên nhân có thể là bất đồng bộ, tranh chấp tài nguyên, đồng hồ, môi trường mạng, dữ liệu dùng chung hoặc assertion phụ thuộc thứ tự.

Quy trình điều tra nên gồm:

1. Ghi nhận phiên bản, dữ liệu đầu vào, môi trường, thời điểm và tần suất thất bại.
2. Tái hiện có kiểm soát; tìm các yếu tố không ổn định và chạy song song có liên quan.
3. Sửa cơ chế đồng bộ, làm sạch fixture hoặc ổn định điều kiện chạy.
4. Chỉ dùng retry có kiểm soát khi phù hợp và tiếp tục theo dõi tỷ lệ lỗi; không coi “chạy lại thì xanh” là bằng chứng mã đúng.
5. Nếu cần tạm cách ly test, ghi rõ trách nhiệm và kế hoạch khôi phục khả năng bảo vệ.

Một test thỉnh thoảng thất bại có thể đang phát hiện **lỗi đua thật của sản phẩm**. Không nên mặc định nguyên nhân nằm ở test.

### 6.3. Coverage không bằng chất lượng

Coverage như line coverage hoặc branch coverage cho biết những phần mã nào đã được thực thi bởi test. Nó **không bảo đảm các kỳ vọng đã đúng**. Test chạy qua điều kiện `>=` nhưng chỉ kiểm tra đầu vào 700.000 vẫn có thể bỏ lọt sai lệch tại đúng mốc 500.000.

Có thể kết hợp:

- **Bảng ca kiểm thử theo hợp đồng:** các nhánh, giá trị biên và điều kiện lỗi.
- **Coverage:** tìm vùng mã có nguy cơ chưa được kiểm tra.
- **Mutation testing:** chủ động tạo thay đổi nhỏ, như `>=` thành `>`, rồi xem test có phát hiện không.
- **Kiểm thử tích hợp và quan sát thực tế:** bù cho những lỗi vượt khỏi ranh giới unit test.

Không nên chạy mutation testing chỉ để đạt chỉ số cao; hãy dùng kết quả để tìm các assertion thiếu tác dụng.

## 7. Hồi quy với cơ sở dữ liệu, API và hệ thống phân tán

Một ứng dụng thường phụ thuộc vào dữ liệu được lưu bền vững và những dịch vụ khác. Ở đó, hành vi cần bảo vệ bao gồm cả **khả năng tương thích theo thời gian** và **tính nhất quán giữa thành phần**.

### 7.1. Khi thay đổi schema hoặc API

Giả sử API trước đây trả:

```json
{"order_id": "A01", "shipping_fee": 20000}
```

Phiên bản mới dự định trả `shipping_fee` dưới dạng chuỗi để hỗ trợ biểu diễn số tiền chính xác. Dù phép tính nội bộ không sai, ứng dụng cũ có thể thất bại nếu đang mong trường là số. Cần xác nhận hợp đồng tương thích, phiên bản API và quy tắc chuyển đổi; kiểm thử phía người dùng (consumer contract) giúp kiểm chứng tác động.

Với cơ sở dữ liệu, ngoài cấu trúc mới còn cần kiểm tra dữ liệu cũ sau di trú, ràng buộc khóa, giá trị mặc định, giao dịch chưa hoàn tất và khả năng đọc/ghi trong giai đoạn triển khai từng phần. Đặc biệt tránh giả định mọi thành phần cùng cập nhật tức thì.

### 7.2. Khi giao dịch có thể lặp lại

Ví dụ dịch vụ thanh toán nhận cùng một yêu cầu hai lần vì phía gọi timeout rồi thử lại. Nếu hợp đồng đòi xử lý **một lần về mặt nghiệp vụ**, kiểm thử hồi quy nên kiểm tra khóa định danh yêu cầu (idempotency key) và trạng thái dữ liệu sau hai lần gửi.

Kiểm thử phù hợp cần bao gồm:

- Gửi lần đầu tạo đúng một giao dịch.
- Gửi lại cùng khóa và cùng nội dung không trừ tiền lần thứ hai.
- Trả lỗi nhất quán nếu dùng cùng khóa nhưng nội dung khác theo chính sách đã định.
- Kiểm tra tác dụng phụ như hóa đơn, email hoặc sự kiện xuất bản không bị nhân đôi.
- Xác minh hành vi khi request timeout hoặc được giao lại qua hàng đợi.

Một unit test chỉ đếm lời gọi của hàm con chưa đủ để xác minh tính nhất quán khi dữ liệu nằm trong hệ thống lưu trữ thật. Vì vậy cần test ở tầng dữ liệu và tích hợp thích hợp.

### 7.3. Khi thay đổi hiệu năng

Hồi quy có thể biểu hiện qua thời gian phản hồi hoặc mức sử dụng bộ nhớ. Một thuật toán chuyển từ `O(n)` sang `O(n²)` có thể chạy đủ nhanh với dữ liệu nhỏ nhưng chậm rõ rệt khi tập dữ liệu lớn. Cần sử dụng kích thước đầu vào đại diện, đo nhiều lần trong môi trường đủ ổn định và đối chiếu với ngưỡng đã thống nhất.

Đo hiệu năng không nên phụ thuộc vào một con số thời gian cứng trên máy phát triển không kiểm soát được, vì tải CPU và môi trường gây biến động. Với yêu cầu nghiêm ngặt, nên có phép đo chuyên dụng và ngưỡng được hiệu chỉnh theo môi trường.

## 8. Kỹ thuật thiết kế và bảo trì bộ kiểm thử

### 8.1. Đặt tên phản ánh hợp đồng

Tên như `test_case_17` khó nói được điều gì bị phá khi thất bại. Tên như `test_standard_shipping_is_free_at_threshold` hoặc `test_retry_does_not_duplicate_payment` truyền tải hành vi cần giữ. Khi test thất bại, người đọc có thể liên hệ ngay tới nghiệp vụ.

### 8.2. Fixture nhỏ và có chủ đích

Fixture là dữ liệu, trạng thái hoặc môi trường chuẩn bị cho test. Nên đặt dữ liệu cần thiết sát bài kiểm tra, tránh tạo cả một hệ thống giả quá lớn chỉ để kiểm chứng một điều kiện. Với test tích hợp, nên dùng bộ dữ liệu có thể khởi tạo và dọn dẹp xác định, không dựa vào trạng thái lâu dài của môi trường dùng chung.

### 8.3. Phân biệt thay đổi hợp lệ với regression

Một tính năng có thể chủ động đổi hợp đồng: ví dụ quy tắc miễn phí chuyển từ 500.000 sang 600.000 đồng, hiệu lực từ ngày cụ thể. Khi đó, test cũ ở mốc 500.000 cần được đánh giá lại. Cách làm:

1. Ghi rõ yêu cầu, thời điểm hiệu lực, dữ liệu và khách hàng bị ảnh hưởng.
2. Cập nhật test để mô tả hợp đồng mới, giữ thêm test tương thích hoặc dữ liệu lịch sử nếu cần.
3. Review các assertion đã thay đổi; tránh chấp nhận cập nhật snapshot hàng loạt mà không hiểu khác biệt.
4. Chạy cả ca cho điều kiện mới và các hành vi vẫn phải giữ nguyên.
5. Theo dõi hậu triển khai để nhận diện hồi quy ngoài phạm vi kiểm thử.

Không phải mọi thay đổi kết quả đều là bug; điều quyết định là **hành vi mới có khớp hợp đồng đang có hiệu lực không**.

### 8.4. Kỹ thuật chia bộ kiểm thử

Một cấu trúc thực dụng là:

- **Bộ nhanh cho mỗi commit/PR:** unit test, kiểm thử tái hiện bug, contract test trọng yếu.
- **Bộ tích hợp trước hợp nhất hoặc triển khai:** truy vấn cơ sở dữ liệu, hàng đợi, API liên quan.
- **Bộ hồi quy đầy đủ theo lịch hoặc mốc phát hành:** các luồng quan trọng, các nền tảng và cấu hình cần hỗ trợ.
- **Bộ chuyên sâu theo rủi ro:** bảo mật, chịu tải, đồng thời, khôi phục sau sự cố, di trú dữ liệu.

Đây là các nhóm mục đích kiểm thử, không phải cấu hình cứng cho mọi dự án. Dự án nhỏ có thể chạy tất cả sau mỗi lần sửa; dự án lớn phải quản lý thời gian và tài nguyên nhiều hơn.

## 9. Bài tập thực hành

**Bối cảnh:** Đội ngũ sửa logic phí vận chuyển. Trước đây đơn tiêu chuẩn từ 500.000 đồng được miễn phí. Yêu cầu mới chỉ thay đổi cách hiển thị tiền trên giao diện; quy tắc tính phí phải giữ nguyên.

**Bài tập A — Xác định regression.** Một PR thay `subtotal >= FREE_THRESHOLD` bằng `subtotal > FREE_THRESHOLD`. Hãy ghi đầu vào tái hiện tối thiểu, kết quả trước và sau thay đổi, và tên bài kiểm thử có thể phát hiện. Giải thích vì sao chỉ kiểm tra đơn 600.000 không đủ.

**Bài tập B — Chọn hợp đồng cần bảo vệ.** Liệt kê ít nhất năm hành vi của `shipping_fee`, gồm đầu vào sai, đúng ngưỡng và giao hàng nhanh. Đánh dấu hành vi nào có thể kiểm chứng bằng unit test, hành vi nào cần tích hợp với API đặt hàng để đảm bảo tổng tiền được lưu đúng.

**Bài tập C — Lập ma trận tác động.** Giả sử dự án chuyển trường `shipping_fee` trong API từ số sang chuỗi, nhưng logic tính phí không đổi. Xác định consumer có thể bị ảnh hưởng và đề xuất ít nhất ba ca kiểm thử hồi quy cho dữ liệu cũ, dữ liệu mới và tính tương thích.

**Bài tập D — Điều tra test không ổn định.** Một test gửi hai yêu cầu thanh toán song song đôi khi thấy hai giao dịch, đôi khi chỉ một. Hãy mô tả cách tái hiện, thông tin cần ghi nhận và lý do không được bỏ qua test chỉ vì chạy lại đã xanh.

**Bài tập E — Thay đổi hợp đồng có chủ đích.** Doanh nghiệp xác nhận ngưỡng miễn phí mới là 600.000 từ một ngày cụ thể. Nêu các ca test phải cập nhật, ca nào giữ nguyên, và cách review để phân biệt yêu cầu mới với hồi quy ngoài ý muốn.

**Tiêu chí tự đánh giá:** Người khác đọc bộ test có thể hiểu hành vi nào được bảo vệ, biết vì sao đầu vào được chọn, và xác minh rằng test thất bại khi một quy tắc quan trọng bị phá. Nếu test chỉ xác nhận cách cài đặt hoặc phụ thuộc môi trường ngẫu nhiên, cần cải thiện trước khi dùng làm hàng rào hồi quy.

## 10. Checklist trước khi hợp nhất thay đổi

1. **Hợp đồng:** Đã xác định rõ hành vi nào được thay đổi có chủ đích và hành vi nào phải giữ?
2. **Tái hiện:** Bug đã sửa có ca kiểm thử đủ cụ thể; khi có thể đã chứng minh ca đó bắt được lỗi cũ?
3. **Biên và trường hợp lỗi:** Có kiểm tra ngưỡng, dữ liệu rỗng/sai miền, nhánh ngoại lệ và tác dụng phụ phù hợp?
4. **Phạm vi:** Đã đánh giá các caller, API, cơ sở dữ liệu và thành phần phụ thuộc có thể bị ảnh hưởng?
5. **Kết quả:** Kiểm thử liên quan đạt; test đỏ được điều tra hoặc giải thích bằng thay đổi hợp đồng được duyệt?
6. **Độ tin cậy:** Test có thể chạy lại, dữ liệu được cô lập và kết quả không phụ thuộc ngẫu nhiên vào thứ tự chạy?
7. **Tích hợp:** Các rủi ro về tương thích, đồng thời, bảo mật, hiệu năng hoặc triển khai đã có bằng chứng phù hợp?
8. **Theo dõi:** Với thay đổi rủi ro cao, đã định nghĩa tín hiệu quan sát và phương án xử lý khi hành vi ngoài thực tế khác kỳ vọng?

Checklist là công cụ hỗ trợ quyết định; nó không thay thế review nội dung và đánh giá rủi ro của người chịu trách nhiệm.

## 11. Ghi nhớ

**Kiểm thử hồi quy bảo vệ các hợp đồng hành vi đã được xác nhận qua những lần thay đổi phần mềm.** Một regression test tốt có oracle rõ ràng, đầu vào có chủ đích, assertion gắn với kết quả hoặc tác dụng phụ cần giữ, và được tự động chạy ở thời điểm phù hợp. Những ca từng phát hiện bug nên được lưu lại để ngăn lỗi tái xuất, song cũng cần bảo vệ các luồng lân cận có thể chịu tác động.

Giá trị của bộ kiểm thử không nằm ở số lượng test hay tỷ lệ coverage đơn thuần, mà ở khả năng **phát hiện thay đổi làm sai hành vi cần giữ** trong khi vẫn cho phép cải tiến cách cài đặt. Khi hợp đồng thay đổi có chủ đích, kiểm thử phải được cập nhật cùng yêu cầu; khi mã được refactor, kiểm thử hành vi đáng tin cậy giúp nhóm tự tin thay đổi mà không đánh mất những điều hệ thống đã làm đúng.
