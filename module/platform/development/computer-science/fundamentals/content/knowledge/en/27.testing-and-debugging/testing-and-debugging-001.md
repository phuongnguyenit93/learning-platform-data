# Phân biệt lỗi trong mã, trạng thái sai và thất bại quan sát được

Trong chương **Kiểm thử và gỡ lỗi**, ba khái niệm cần phân biệt là **khiếm khuyết (fault/defect)**, **trạng thái sai (error)** và **thất bại (failure)**. Chúng liên quan với nhau nhưng mô tả những khía cạnh khác nhau của hệ thống:

- **Khiếm khuyết trong mã hoặc thiết kế (fault/defect):** một phần cài đặt, quy tắc hoặc thiết kế có thể khiến chương trình hoạt động sai trong điều kiện nhất định.
- **Trạng thái sai khi thực thi (error state):** một phần trạng thái nội bộ đã lệch khỏi trạng thái đúng theo yêu cầu hoặc đặc tả.
- **Thất bại quan sát được (failure):** dịch vụ hay hệ thống cung cấp hành vi khác với điều đã cam kết tại ranh giới đang xét.

Ví dụ, viết sai dấu so sánh trong điều kiện khuyến mại là **khiếm khuyết**; biến `eligible` nhận giá trị sai trong một lần chạy là **trạng thái sai**; khách hàng nhận tổng tiền không đúng là **thất bại**. Muốn kiểm thử và gỡ lỗi hiệu quả, cần lần ngược từ điều quan sát được đến trạng thái đã sai rồi tới nguyên nhân phát sinh.

Đây cũng là cách tư duy khoa học máy tính được áp dụng trong phần mềm: logic xác định điều kiện đúng–sai; thuật toán và cấu trúc dữ liệu xác định trạng thái biến đổi ra sao; hệ điều hành, mạng và cơ sở dữ liệu tạo thêm những nguồn thay đổi trạng thái hoặc gián đoạn. Cùng một lỗi quan sát được có thể xuất phát từ nhiều lớp khác nhau.

## 1. Ba khái niệm và ranh giới của chúng

| Khái niệm | Trả lời câu hỏi | Nằm ở đâu? | Ví dụ trong ứng dụng bán hàng |
| --- | --- | --- | --- |
| **Fault / defect (khiếm khuyết)** | Cái gì trong thiết kế/cài đặt có khả năng gây sai? | Mã nguồn, đặc tả, cấu hình, cấu trúc dữ liệu hoặc thành phần hệ thống | Dùng `subtotal > 100` dù quy tắc là giảm giá từ 100 trở lên |
| **Error (trạng thái sai)** | Trong lần thực thi cụ thể, thông tin hay trạng thái nào đã lệch? | Trạng thái nội bộ: giá trị biến, bộ nhớ, cơ sở dữ liệu, luồng xử lý | Với `subtotal = 100`, `eligible = False` thay vì `True` |
| **Failure (thất bại)** | Điều sai nào thể hiện ở hành vi dịch vụ so với yêu cầu? | Đầu ra hoặc ranh giới dịch vụ đang quan sát | Hệ thống báo phải trả 100 thay vì 90 |

Trong tiếng Việt, cả ba đôi khi cùng được gọi chung là “lỗi”. Trong tài liệu kỹ thuật, nên nói cụ thể **lỗi trong mã**, **trạng thái sai**, hoặc **thất bại của chức năng** để tránh tranh luận về hai hiện tượng khác nhau.

Một số tài liệu kiểm thử còn dùng từ **error/mistake** cho *sai sót của con người* trong quá trình phân tích, thiết kế hay lập trình. Vì vậy phải đọc định nghĩa trong ngữ cảnh. Trong bài này, **error** được dùng theo nghĩa *trạng thái nội bộ sai* khi bàn về chuỗi **fault → error → failure**; hành động sai của con người sẽ được gọi rõ là **sai sót (human mistake)**.

**Phân biệt quan trọng:** một ngoại lệ như `ValueError`, `TypeError` hoặc thông báo “500 Internal Server Error” là tín hiệu kỹ thuật, chưa tự cho biết đang nói về khiếm khuyết, trạng thái sai hay thất bại. Nếu API được thiết kế để trả mã 400 khi dữ liệu đầu vào không hợp lệ, việc trả 400 đúng hợp đồng có thể là hành vi mong đợi, không phải failure.

### 1.1. Sơ đồ nguyên nhân và sự lan truyền

```mermaid
flowchart TD
    A[Sai sót con người hoặc sự cố bên ngoài] --> B[Fault: khiếm khuyết / nguyên nhân]
    B --> C{Điều kiện kích hoạt xuất hiện?}
    C -- Không --> D[Fault chưa được kích hoạt]
    C -- Có --> E[Error: trạng thái nội bộ lệch]
    E --> F{Sai lệch có lan tới ranh giới dịch vụ?}
    F -- Không --> G[Sai lệch được che giấu, sửa lại hoặc chưa bộc lộ]
    F -- Có --> H[Failure: hành vi quan sát được sai]
```

Sơ đồ nêu một chuỗi thường gặp, **không phải quy luật tất yếu**. Một fault có thể tồn tại lâu mà chưa bị kích hoạt; một trạng thái sai có thể bị phát hiện và xử lý trước khi gây failure. Ngược lại, một failure có thể xảy ra do đứt mạng, hết dung lượng, mất nguồn hoặc thành phần bên ngoài vi phạm hợp đồng, dù phần mã của chức năng đang xét không chứa khiếm khuyết tương ứng.

Khái niệm **ranh giới quan sát** cũng quan trọng. Với một hàm, giá trị trả về sai đã là failure của hàm. Với toàn hệ thống, tầng gọi có thể phát hiện giá trị bất hợp lệ, thử lại hoặc trả phản hồi hợp lệ thay thế; khi ấy chưa chắc người dùng nhìn thấy failure của dịch vụ tổng thể.

## 2. Ví dụ đầy đủ: sai điều kiện giảm giá

Giả sử nghiệp vụ quy định: “Đơn hàng có tổng tạm tính **từ 100.00 trở lên** được giảm 10%; dưới 100.00 không giảm”. Ví dụ dùng Python và `Decimal` để biểu diễn tiền; giả định đầu vào là `Decimal` không âm, có hai chữ số phần thập phân, và chưa xét thuế, phí hay đồng tiền khác.

Đoạn mã ban đầu:

```python
from decimal import Decimal

def amount_due(subtotal: Decimal) -> Decimal:
    eligible = subtotal > Decimal("100.00")  # Khiếm khuyết ở dấu so sánh
    rate = Decimal("0.90") if eligible else Decimal("1.00")
    amount = subtotal * rate
    return amount
```

Theo đặc tả, điều kiện cần là `subtotal >= Decimal("100.00")`. Với trường hợp `subtotal = Decimal("100.00")`, có thể truy vết từng bước:

| Bước | Giá trị mong đợi | Giá trị thực tế trong mã |
| --- | --- | --- |
| Đầu vào `subtotal` | `Decimal("100.00")` | `Decimal("100.00")` |
| `eligible` | `True` | `False` |
| `rate` | `Decimal("0.90")` | `Decimal("1.00")` |
| `amount` | `Decimal("90.0000")` | `Decimal("100.0000")` |
| Kết quả trả về | 90.00 | 100.00 |

Chú ý ba thời điểm khác nhau:

1. **Fault đã tồn tại trong mã** ngay từ lúc viết dấu `>` thay vì `>=`, kể cả khi chưa chạy chương trình.
2. Khi đầu vào bằng đúng 100, điều kiện được đánh giá và biến `eligible` lần đầu nhận giá trị không đúng kỳ vọng. Đó là **error state**; `rate` và `amount` tiếp tục mang sai lệch.
3. Khi hàm trả về 100 thay vì 90, bên sử dụng hàm nhận một kết quả trái với hợp đồng. Đó là **failure của hàm**.

Nếu đầu vào là 120, cả hai điều kiện `>` và `>=` đều đúng. Fault vẫn tồn tại trong mã, nhưng lần chạy đó không gây sai lệch theo quy tắc giảm giá. Đây là lý do một bộ kiểm thử chỉ có các “giá trị thông thường” dễ bỏ lọt lỗi ở biên.

### 2.1. Sửa đúng nguyên nhân

Đối với ví dụ này, sửa trực tiếp điều kiện:

```python
from decimal import Decimal

def amount_due(subtotal: Decimal) -> Decimal:
    eligible = subtotal >= Decimal("100.00")
    rate = Decimal("0.90") if eligible else Decimal("1.00")
    return subtotal * rate
```

Sửa `eligible` tại nguồn tốt hơn việc vá kết quả trả về ở cuối bằng một điều kiện riêng, vì điều kiện sai ban đầu có thể còn ảnh hưởng nhiều nhánh khác. Với hệ thống thật, cần xác nhận quy tắc giảm giá, cách làm tròn, tiền tệ, loại dữ liệu đầu vào và các nơi gọi trước khi tích hợp thay đổi.

### 2.2. Khi nào một fault không tạo ra failure?

Xét ba tình huống:

- **Chưa được kích hoạt:** Hệ thống chỉ nhận đơn từ 120 trở lên trong thời gian kiểm thử; điều kiện sai tại mốc 100 không bộc lộ.
- **Đã gây trạng thái sai nhưng bị che giấu:** Một hàm tính nhầm giá trị trung gian, nhưng một nhánh xử lý tiếp theo bỏ giá trị đó và tính lại đúng trước khi trả kết quả.
- **Sai lệch được khôi phục:** Một dịch vụ con trả dữ liệu không đúng; tầng kiểm tra phát hiện, loại bỏ dữ liệu và lấy nguồn dự phòng phù hợp, nên hợp đồng bên ngoài vẫn được đáp ứng.

Không quan sát thấy failure trong những lần chạy này **không chứng minh phần mềm không có fault**. Ngược lại, thấy failure cũng chưa đủ để khẳng định vị trí fault; cần thêm quan sát và loại trừ giả thuyết.

## 3. Từ thuật toán đến hệ thống: trạng thái sai có thể nằm ở nhiều lớp

Một chương trình không chỉ có biến cục bộ. Tùy ranh giới, trạng thái gồm bộ nhớ, cấu trúc dữ liệu, bộ đệm, hàng đợi, giao dịch, tệp, bộ nhớ đệm, kết nối mạng và thời gian xử lý. Cùng một failure “khách hàng thấy tổng tiền sai” có thể xuất phát từ những nguyên nhân khác nhau.

| Lớp khoa học máy tính | Fault hoặc nguyên nhân tiềm năng | Error state có thể hình thành | Failure có thể quan sát |
| --- | --- | --- | --- |
| **Logic/thuật toán** | Điều kiện `>` sai quy tắc `>=` | Cờ giảm giá sai | Giá thanh toán sai |
| **Cấu trúc dữ liệu** | Cập nhật bản sao nhưng đọc lại dữ liệu cũ | Trạng thái danh sách/bộ đệm lỗi thời | Giao diện hiển thị dữ liệu cũ |
| **Cơ sở dữ liệu** | Thiếu ràng buộc hoặc giao dịch phù hợp | Số lượng tồn kho bị cập nhật không nhất quán | Hai người cùng đặt được một món cuối cùng |
| **Đồng thời** | Thao tác đọc–sửa–ghi không được đồng bộ | Một lần ghi đè mất cập nhật của lần khác | Tổng số lượt sử dụng thấp hơn số yêu cầu thành công |
| **Mạng** | Không kiểm soát timeout hoặc phản hồi lặp | Trạng thái yêu cầu bị nhận nhầm hoặc áp dụng hai lần | Thanh toán bị xử lý lặp nếu không có cơ chế ngăn trùng |
| **Hệ điều hành/tài nguyên** | Không xử lý trường hợp hết dung lượng | Ghi tệp thất bại, dữ liệu chỉ còn trong bộ nhớ | Sau khởi động lại, dữ liệu đã xác nhận không còn |
| **Phân quyền** | Kiểm tra quyền ở giao diện nhưng thiếu ở máy chủ | Xử lý thao tác dù không được phép | API cho truy cập dữ liệu không có quyền |

Đây là các **khả năng cần kiểm chứng**, không phải kết luận tự động cho mọi trường hợp. Ví dụ, mất kết nối mạng không nhất thiết là bug trong mã; nhưng không có chính sách thử lại hoặc tránh xử lý lặp, khi hợp đồng đòi hỏi, có thể là khiếm khuyết trong thiết kế khả năng chịu lỗi.

### 3.1. Sự lan truyền của error state

Một trạng thái sai có thể:

- **Lan truyền:** `eligible = False` làm `rate` sai rồi `amount` sai.
- **Tồn tại tiềm ẩn:** một bản ghi sai được lưu trong cơ sở dữ liệu nhưng vài ngày sau mới tham gia báo cáo.
- **Bị khuếch đại:** một kết quả tính sai được nhiều dịch vụ sao chép, làm tăng số vị trí cần khắc phục.
- **Bị chặn:** kiểm tra bất biến phát hiện trạng thái sai trước khi ghi hoặc trả cho người dùng.
- **Bị che giấu (masking):** nhánh khác làm cho đầu ra vẫn đúng trong một lần chạy, dù trạng thái nội bộ đã từng sai.

Trong hệ thống phân tán, tầng quan sát thay đổi theo người kiểm tra. Dịch vụ A có thể trả một phản hồi sai cho dịch vụ B, là failure của A. B có thể kiểm tra và sửa lại trước khi trả cho khách hàng, nên giao diện người dùng chưa có failure. Khi viết báo cáo lỗi, phải xác định rõ **đầu ra của thành phần nào** đang bị đánh giá.

### 3.2. Thời gian cũng là hành vi

Một failure không nhất thiết là giá trị sai. API trả dữ liệu chính xác sau 30 giây vẫn có thể thất bại nếu hợp đồng yêu cầu trả trong 2 giây. Một chương trình bị treo, không phản hồi, rò rỉ thông tin hoặc mất dữ liệu cũng có thể là failure, tùy yêu cầu được định nghĩa.

Vì vậy cần tách:

- **Lỗi giá trị (value failure):** nội dung trả về sai.
- **Lỗi thời gian (timing failure):** phản hồi quá sớm, quá muộn hoặc không đúng hạn trong hệ thống có ràng buộc thời gian.
- **Lỗi bỏ sót (omission failure):** phản hồi hoặc hành động được yêu cầu không xảy ra.
- **Lỗi trạng thái bền vững (persistence failure):** hệ thống báo đã lưu nhưng dữ liệu không tồn tại như cam kết.
- **Lỗi an toàn/bảo mật:** hệ thống để lộ hoặc xử lý dữ liệu sai phạm vi quyền đã quy định.

Các nhóm này mô tả biểu hiện của failure; một trường hợp thực tế có thể thuộc nhiều nhóm.

## 4. Thế nào là “đúng”? Vai trò của yêu cầu và test oracle

Muốn khẳng định có error hoặc failure, phải biết **trạng thái/hành vi mong đợi**. Nguồn xác định kỳ vọng được gọi là *test oracle* (cơ sở đối chiếu kết quả kiểm thử), có thể là yêu cầu nghiệp vụ đã thống nhất, hợp đồng API, mô hình tham chiếu, công thức toán học, bất biến hoặc bộ dữ liệu chuẩn.

Với hàm giảm giá, oracle là quy tắc “từ 100 trở lên giảm 10%”. Nếu chỉ nhìn mã và tự suy đoán rằng “lớn hơn 100 mới giảm”, người kiểm thử có thể chấp nhận kết quả sai.

| Đầu vào | Kết quả kỳ vọng theo đặc tả | Ý nghĩa kiểm thử |
| --- | --- | --- |
| 0.00 | 0.00 | Trường hợp nhỏ nhất trong miền giả định |
| 99.99 | 99.99 | Ngay dưới ranh giới |
| 100.00 | 90.00 | Đúng ranh giới, kích hoạt fault cũ |
| 100.01 | 90.009 khi chưa làm tròn | Ngay trên ranh giới, đúng logic chọn mức giảm |
| 120.00 | 108.00 | Giá trị thường gặp phía trên ranh giới |

Ở bảng trên, hàm minh họa trả `Decimal` **chưa làm tròn**. Vì thế kết quả của 100.01 được giữ chính xác theo phép nhân. Sản phẩm thực phải quy định thời điểm làm tròn, chế độ làm tròn và số chữ số; sau đó mới xây dựng oracle phù hợp. Không nên tự ý kết luận 90.009 là sai vì giao diện thường hiển thị hai chữ số.

### 4.1. Kiểm thử tái hiện fault

Dùng `unittest` của thư viện chuẩn Python để kiểm chứng:

```python
import unittest
from decimal import Decimal

class TestAmountDue(unittest.TestCase):
    def test_below_threshold(self):
        self.assertEqual(
            amount_due(Decimal("99.99")),
            Decimal("99.99"),
        )

    def test_at_threshold(self):
        self.assertEqual(
            amount_due(Decimal("100.00")),
            Decimal("90.00"),
        )

    def test_above_threshold(self):
        self.assertEqual(
            amount_due(Decimal("120.00")),
            Decimal("108.00"),
        )

if __name__ == "__main__":
    unittest.main()
```

Nếu chạy với mã cũ, **chỉ kiểm thử ở đúng ngưỡng 100.00 thất bại** trong ba trường hợp này; với bản sửa, cả ba đạt. Kiểm thử thất bại không nói chính xác fault nằm ở đâu; nó chứng minh rằng hành vi thực tế không phù hợp với oracle trong ca đã nêu.

Một bộ kiểm thử tốt nên phân biệt các loại điều kiện: giá trị ngay dưới/đúng/trên ranh giới, dữ liệu không hợp lệ, dữ liệu rỗng, thay đổi trạng thái và phụ thuộc bên ngoài. Với phần mềm chạy đồng thời, cần thêm kiểm thử tích hợp có thể tạo ra lịch thực thi gây tranh chấp, vì lỗi đua (race condition) có thể không lộ ở lần chạy đơn.

### 4.2. Khi oracle chưa rõ

Giả sử yêu cầu chỉ ghi “đơn lớn giảm 10%” mà không xác định “lớn” bắt đầu từ bao nhiêu. Không thể kết luận `>` là fault khi thiếu quy tắc. Người kiểm thử cần ghi rõ các giả định và hỏi người có thẩm quyền quyết định.

Tương tự, một `404 Not Found` có thể hoàn toàn đúng khi tài nguyên không tồn tại. Một cảnh báo bảo mật có thể là dấu hiệu kiểm soát đang hoạt động đúng. Cần đối chiếu **hành vi cam kết**, không đánh đồng mọi thông báo bất thường với failure.

## 5. Gỡ lỗi: đi từ triệu chứng trở về nguyên nhân

**Debugging** là quá trình tìm, giải thích và sửa nguyên nhân của hành vi sai. Kiểm thử thường giúp **phát hiện** sự sai khác; gỡ lỗi tìm ra **vì sao** có sự sai khác. Hai hoạt động bổ trợ nhau và có thể đan xen.

Quy trình thực hành:

1. **Ghi nhận failure rõ ràng.** Nêu chức năng, đầu vào, trạng thái môi trường, kết quả mong đợi và kết quả thực tế. Ví dụ: “`amount_due(100.00)` trả 100.00, yêu cầu trả 90.00”.
2. **Tái hiện có kiểm soát.** Tạo ví dụ nhỏ nhất vẫn thấy sai khác. Cố định phiên bản mã, cấu hình, dữ liệu và các yếu tố có thể thay đổi kết quả.
3. **Xác định ranh giới đầu tiên bị lệch.** Theo luồng xử lý từ đầu vào qua các biến trung gian đến đầu ra; sử dụng breakpoint, log đã giới hạn dữ liệu hoặc assertion phù hợp.
4. **Đề xuất giả thuyết về fault.** Ví dụ: điều kiện mốc giảm giá dùng `>` thay vì `>=`.
5. **Kiểm chứng giả thuyết.** Dùng ca tại ngưỡng, đọc hợp đồng, đổi đúng điều kiện và xem lỗi có biến mất không; xác nhận các trường hợp liên quan không bị phá.
6. **Sửa nguyên nhân và bổ sung kiểm thử hồi quy.** Thêm ca từng gây failure để lỗi không dễ quay lại.
7. **Xem lại phạm vi tác động.** Kiểm tra caller, lưu trữ, API, các quy tắc khác có dùng chung logic; theo dõi sau tích hợp nếu hệ thống có rủi ro.

```mermaid
flowchart TD
    A[Quan sát failure] --> B[Tái hiện với đầu vào và oracle]
    B --> C[Tìm trạng thái đầu tiên lệch]
    C --> D[Giả thuyết fault]
    D --> E[Thử nghiệm để phân biệt giả thuyết]
    E --> F{Bằng chứng phù hợp?}
    F -- Không --> C
    F -- Có --> G[Sửa nguyên nhân]
    G --> H[Kiểm thử hồi quy và kiểm tra tác động]
```

Điểm cần tránh là sửa ngay chỗ xuất hiện triệu chứng. Nếu tổng tiền sai vì `eligible` sai, một đoạn mã ở giao diện “nếu tổng bằng 100 thì trừ 10” có thể làm một màn hình đúng tạm thời, nhưng báo cáo hoặc hóa đơn vẫn dùng trạng thái cũ. Chỉnh nguyên nhân ở ranh giới chịu trách nhiệm sẽ nhất quán hơn.

### 5.1. Dùng log, debugger và bất biến

Ba công cụ hỗ trợ nhau:

- **Log/trace:** hữu ích khi lỗi khó tái hiện hoặc xảy ra giữa các dịch vụ. Ghi ID yêu cầu, bước xử lý, kết quả kiểm tra và mã lỗi phù hợp; tránh ghi token, mật khẩu hoặc thông tin cá nhân nhạy cảm.
- **Debugger:** đặt điểm dừng để kiểm tra `subtotal`, `eligible`, `rate`, `amount` ở đúng lần chạy. Cho biết *trạng thái đang là gì*, nhưng không tự xác định trạng thái đúng theo nghiệp vụ.
- **Assertion/bất biến:** giúp phát hiện sớm trạng thái trái ràng buộc. Ví dụ, trong miền dữ liệu đầu vào hợp lệ, có thể kiểm tra `amount <= subtotal` khi chương trình chỉ áp dụng giảm giá không âm. Bất biến này **không phát hiện** mọi lỗi: mã cũ vẫn có `amount == subtotal`, thỏa điều kiện nhưng sai chính sách tại mốc 100.

Nếu đặt kiểm tra bất biến cho dữ liệu từ người dùng, nên dùng cơ chế kiểm tra và xử lý lỗi đầu vào thực sự, vì assertion ngôn ngữ có thể bị tắt trong một số chế độ chạy.

### 5.2. Nguyên nhân gốc và chuỗi nguyên nhân

Khi một báo cáo hiển thị sai, có thể xuất hiện chuỗi:

```text
Báo cáo doanh thu sai (failure của báo cáo)
    <- Đọc bản ghi tổng tiền sai từ cơ sở dữ liệu (error state)
    <- Dịch vụ thanh toán ghi tổng tiền sai (failure của dịch vụ)
    <- Cờ eligible sai tại ngưỡng 100 (error state)
    <- Điều kiện > thay vì >= (fault)
```

Đây là một giả thuyết cần kiểm chứng từ log, dữ liệu và mã. Đôi khi còn có nguyên nhân tổ chức hoặc quy trình: yêu cầu không được đặc tả ở giá trị biên, thiếu kiểm thử hồi quy hoặc thiếu review. Những yếu tố đó giúp ngăn sự cố lặp lại nhưng không thay thế việc xác định điều kiện thực tế đã làm phần mềm sai.

## 6. Phân biệt triệu chứng, tín hiệu phát hiện và nguyên nhân

Khi nhận một bug report, người đọc thường thấy **triệu chứng** trước. Phải tránh nhầm triệu chứng với nguyên nhân:

| Mô tả nhận được | Đây là gì? | Cần kiểm chứng tiếp |
| --- | --- | --- |
| “Màn hình hiển thị 100 thay vì 90” | Failure quan sát được | Dữ liệu trả từ API, quy tắc giảm giá, trạng thái trung gian |
| “Biến `eligible` là `False` tại mốc 100” | Bằng chứng về error state theo đặc tả | Vì sao điều kiện đánh giá sai? |
| “Dòng `subtotal > 100`” | Vị trí fault khả nghi | Đối chiếu yêu cầu có bao gồm mốc 100 không? |
| “Log báo `TimeoutError`” | Tín hiệu kỹ thuật của hoạt động quá hạn | Timeout có vi phạm hợp đồng không, xảy ra ở đâu? |
| “API trả 400 khi gửi số lượng âm” | Có thể là xử lý đầu vào đúng hợp đồng | Đọc đặc tả API và thông báo trả về |
| “CI đỏ sau khi sửa code” | Một phép kiểm đã thất bại | Đó là kiểm thử hành vi, lỗi cấu hình hay môi trường? |

Một số đặc điểm giúp tránh kết luận sai:

- **Một fault có thể gây nhiều failure.** Sai điều kiện giảm giá có thể làm sai thanh toán, email xác nhận và báo cáo.
- **Một failure có thể có nhiều nguyên nhân.** Tổng tiền sai có thể do dữ liệu đầu vào, tính toán, ghi cơ sở dữ liệu, làm tròn hay đọc dữ liệu cũ.
- **Một lỗi không tái hiện ổn định vẫn là vấn đề cần điều tra.** Thời điểm, thứ tự tác vụ, điều kiện mạng hoặc dữ liệu có thể ảnh hưởng việc kích hoạt.
- **Kiểm thử không thấy failure chỉ cung cấp bằng chứng có giới hạn.** Nó không chứng minh mọi trạng thái và đường đi đều đúng.

## 7. Ví dụ hệ thống: sai lệch trạng thái trong xử lý đồng thời

Giả sử hai nhân viên cùng cập nhật số lượng tồn kho cuối cùng của một mặt hàng. Cả hai luồng đều đọc `stock = 1`, cùng kiểm tra “còn hàng”, rồi cùng ghi kết quả giảm tồn kho. Nếu mỗi đơn đều được xác nhận thành công nhưng thực tế chỉ có một mặt hàng, hệ thống có thể vi phạm bất biến “số đơn đã xác nhận không vượt quá hàng có thể cấp”.

Ở đây cần phân biệt:

1. **Fault thiết kế/triển khai:** quy trình đặt hàng thiếu thao tác nguyên tử, khóa, ràng buộc nhất quán hoặc chiến lược xử lý xung đột thích hợp.
2. **Error state:** trạng thái tồn kho, danh sách đặt hàng hoặc dữ liệu xác nhận đã không còn nhất quán với số hàng thực tế.
3. **Failure:** khách nhận xác nhận của đơn không thể thực hiện, hoặc báo cáo tồn kho phản ánh sai thực tế.

Không phải mọi phép đọc đồng thời đều gây failure. Nếu hệ thống có giao dịch, kiểm tra xung đột hoặc phương án đặt trước phù hợp, điều kiện tranh chấp có thể được xử lý mà không vi phạm hợp đồng. Mục tiêu kiểm thử là tạo đủ điều kiện để xác nhận ràng buộc đã được giữ qua các lịch chạy khác nhau.

Ví dụ này cũng cho thấy một “trạng thái sai” không nhất thiết nằm trong một biến đơn; đôi khi nó là **quan hệ không nhất quán giữa nhiều bản ghi** hay giữa các thành phần phân tán. Khi đó, gỡ lỗi cần quan sát giao dịch, phiên bản dữ liệu, lịch sử sự kiện và thứ tự thao tác.

## 8. Bài tập thực hành

### Bài tập A — Phân loại theo chuỗi nhân quả

Ứng dụng tính phí giao hàng: miễn phí từ 500.000 đồng trở lên; dưới mức đó phí là 20.000 đồng. Mã dùng `if subtotal > 500_000`. Trong một lần chạy, `subtotal = 500_000`, biến `free_shipping = False`, và hóa đơn cộng thêm 20.000 đồng.

Hãy ghi rõ:

1. Fault là phần nào và tồn tại từ khi nào?
2. Giá trị nào trở thành error state đầu tiên?
3. Failure quan sát được là gì, quan sát ở ranh giới nào?
4. Nếu `subtotal = 600_000`, tại sao lần chạy đó có thể đúng dù fault chưa sửa?
5. Cần thêm ca kiểm thử ranh giới nào để tái hiện và ngăn lỗi quay lại?

### Bài tập B — Không phải tín hiệu lỗi nào cũng là failure

Một API nhận tuổi không hợp lệ và trả `400 Bad Request`, với thông báo “Tuổi phải là số nguyên không âm”. Hợp đồng API cũng yêu cầu từ chối dữ liệu không hợp lệ. Hãy giải thích vì sao đây là **hành vi đúng** ở ranh giới API. Điều gì sẽ biến tình huống thành failure, ví dụ API trả 200 và lưu tuổi âm?

### Bài tập C — Trạng thái sai chưa lan ra ngoài

Một chương trình tính nhầm `temp = 100` thay vì 90, nhưng trước khi trả kết quả, nó lấy lại giá trị đã kiểm chứng từ cơ sở dữ liệu và trả 90. Hãy xác định thành phần nào có error state, và giải thích vì sao **không quan sát thấy failure ở đầu ra cuối cùng** chưa có nghĩa là mã không có fault. Nếu bản ghi sai đã được ghi xuống cơ sở dữ liệu trước bước sửa, cần kiểm tra thêm điều gì?

### Bài tập D — Lập báo cáo gỡ lỗi

Viết báo cáo ngắn theo mẫu:

```text
Yêu cầu/hợp đồng:
Đầu vào và điều kiện môi trường:
Kết quả mong đợi:
Kết quả thực tế:
Ranh giới quan sát failure:
Trạng thái đầu tiên sai (đã xác minh/chưa xác minh):
Giả thuyết fault:
Thử nghiệm phân biệt giả thuyết:
Cách sửa và kiểm thử hồi quy:
Phần tác động cần kiểm tra thêm:
```

**Tiêu chí tự đánh giá:** Phân biệt được bằng chứng trực tiếp với giả thuyết, nêu được một ca kiểm thử kích hoạt fault và một ca không kích hoạt; mô tả được điều kiện khiến trạng thái sai lan thành failure và biết khi nào cần hỏi lại đặc tả.

## 9. Ghi nhớ

**Fault** mô tả nguyên nhân tiềm năng nằm trong mã, thiết kế hoặc thành phần; **error state** mô tả trạng thái nội bộ sai ở một lần thực thi; **failure** mô tả hành vi của thành phần hoặc dịch vụ lệch khỏi hợp đồng tại ranh giới quan sát. Thường có chuỗi **fault được kích hoạt → trạng thái sai → sai lệch lan truyền → failure**, nhưng từng mắt xích có thể không xảy ra, bị phát hiện, bị che giấu hoặc xuất phát từ môi trường.

Đối với người học khoa học máy tính, tư duy này giúp nối lý thuyết logic, dữ liệu, trạng thái, thuật toán và hệ thống với thực hành kiểm thử. Khi gặp một “lỗi”, đừng vội sửa triệu chứng: hãy xác định hành vi đúng, tái hiện điều sai, tìm trạng thái đầu tiên lệch, kiểm chứng nguyên nhân và bổ sung kiểm thử để bảo vệ hành vi đã được xác nhận.
