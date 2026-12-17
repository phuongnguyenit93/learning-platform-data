# Đánh giá thay đổi qua code review, kiểm thử hành vi và tiêu chí có thể bảo trì trước khi tái cấu trúc

> **Trọng tâm bài học:** Kết hợp code review, kiểm thử hành vi và tiêu chí bảo trì để quyết định có đủ bằng chứng bắt đầu tái cấu trúc ứng dụng Python hay chưa. **Nguyên tắc cốt lõi:** Chốt hợp đồng quan sát được trước khi đổi cấu trúc; mã ngắn hơn, coverage cao hơn hay tên đẹp hơn không bù được một sai khác hành vi chưa giải thích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tái cấu trúc với sửa lỗi, thay đổi nghiệp vụ và thay đổi giao diện công khai.
- Đọc một bản thay đổi theo luồng dữ liệu, hợp đồng và rủi ro, thay vì chỉ xem từng dòng có hợp cú pháp không.
- Thiết kế kiểm thử hành vi bao gồm trường hợp thường gặp, biên, lỗi và tác dụng phụ.
- Dùng một bảng tiêu chí có bằng chứng để quyết định: cho phép bắt đầu tái cấu trúc, yêu cầu bổ sung bằng chứng hay tách thay đổi.
- Viết nhận xét review cụ thể, phân biệt lỗi chặn hợp nhất với đề xuất không bắt buộc.

Cần biết hàm, danh sách, lớp dữ liệu, ngoại lệ và cách đọc kiểm thử Python. Các ví dụ dùng cú pháp và thư viện chuẩn được đối chiếu với **Python 3.12**. Đây là mốc tham chiếu cho bài, không phải khẳng định dự án phải nâng cấp lên phiên bản đó.

Một thay đổi làm hàm ngắn hơn vẫn có thể tính sai tiền, đổi loại lỗi hoặc phá cách gọi từ CLI. Ngược lại, một hàm chưa thật đẹp nhưng có hợp đồng rõ ràng và kiểm thử tốt có thể là điểm xuất phát an toàn để cải tiến. Trước khi tái cấu trúc ứng dụng Python, cần trả lời hai câu hỏi độc lập:

1. Hành vi nào phải được giữ nguyên, và bằng chứng nào bảo vệ hành vi đó?
2. Cấu trúc nào đang làm việc đọc, sửa, kiểm thử hoặc phát hành khó hơn, và thay đổi nhỏ nào giải quyết đúng khó khăn ấy?

Bài học thuộc chương **Chất lượng mã**, tập trung vào quyết định trước khi sửa cấu trúc mã. Ví dụ sử dụng ứng dụng báo giá giả lập do nhóm phát triển sở hữu, chỉ xử lý dữ liệu trong bộ nhớ. Không cần tài khoản, mạng, cơ sở dữ liệu thật, thanh toán hay triển khai dịch vụ.

## 1. Ba lớp bằng chứng không thay thế cho nhau

| Lớp đánh giá | Câu hỏi chính | Có thể phát hiện | Không tự chứng minh được |
|---|---|---|---|
| Code review | Mã và thiết kế có phù hợp với ý định không? | Sai điều kiện, phụ thuộc ngược, lỗi thứ tự, phạm vi thay đổi quá rộng | Mọi đường chạy đều đúng trong môi trường thực |
| Kiểm thử hành vi | Với đầu vào và điều kiện này, quan sát được điều gì? | Sai kết quả, sai lỗi, sửa dữ liệu đầu vào, vi phạm hợp đồng đã được kiểm tra | Không còn lỗi ở các trường hợp chưa kiểm tra |
| Đánh giá khả năng bảo trì | Người sửa tiếp có hiểu và thay đổi an toàn được không? | Tên mơ hồ, trách nhiệm trộn lẫn, kiểm thử bám chi tiết nội bộ, khó hoàn tác | Hiệu năng thực tế hoặc tính đúng nghiệp vụ nếu thiếu bằng chứng khác |

Formatter, linter và kiểm tra kiểu tĩnh hỗ trợ cả ba lớp, nhưng không biết chính sách giảm giá phải áp dụng trước hay sau khi xét phí giao hàng. Một bản thay đổi không có cảnh báo vẫn cần được kiểm tra nghiệp vụ.

Hướng dẫn review của Google đề nghị xem thiết kế, chức năng, độ phức tạp và chất lượng kiểm thử; đồng thời tránh chặn thay đổi chỉ vì sở thích phong cách cá nhân. Bài này dùng tinh thần đó, nhưng bảng tiêu chí và ngưỡng quyết định ở phần sau được xây dựng riêng cho tình huống học tập. [Google Engineering Practices: What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html).

### Tái cấu trúc phải giữ điều gì?

Trong bài, **tái cấu trúc** là thay đổi tổ chức bên trong mà giữ nguyên hành vi được thỏa thuận tại ranh giới đang xét. Ranh giới ấy có thể là hàm Python, lệnh CLI, endpoint HTTP hoặc bộ xử lý tác vụ nền.

Không chỉ giá trị trả về mới là hành vi. Cần cân nhắc:

- Chữ ký hàm, tên tham số, tham số chỉ được truyền bằng từ khóa.
- Kiểu và cấu trúc kết quả, quy tắc sắp xếp, đơn vị tiền hoặc thời gian.
- Loại lỗi, điều kiện phát sinh và thông điệp nếu bên gọi đang dựa vào nó.
- Dữ liệu bị sửa, tệp được ghi, giao dịch được xác nhận hoặc sự kiện được phát.
- Thứ tự các tác dụng phụ khi thứ tự ấy có ý nghĩa với bên gọi.
- Những cam kết về tài nguyên hoặc thời gian đáp ứng đã có trong hợp đồng.

Đổi chính sách tính phí, sửa một lỗi nghiệp vụ hay thay schema JSON có thể là việc đúng cần làm, nhưng phải được gọi đúng tên và có tiêu chí chấp nhận riêng. Đừng giấu chúng trong nhãn “dọn mã”.

## 2. Chốt phạm vi trước khi mở trình soạn thảo

Một chu trình chuẩn bị hữu ích gồm sáu bước:

1. **Nêu động cơ bằng khó khăn cụ thể.** Ví dụ: chính sách phí nằm lẫn với việc duyệt dòng hàng, khiến người sửa dễ dùng nhầm số tiền trước giảm giá.
2. **Xác định bên gọi và ranh giới công khai.** Hàm nào được CLI, HTTP adapter hoặc worker gọi? Có ai truyền tham số theo tên không?
3. **Ghi hợp đồng và điều chưa rõ.** Không lấy tên hàm hoặc comment cũ làm nguồn nghiệp vụ duy nhất.
4. **Đọc và bổ sung kiểm thử trên bản hiện tại.** Tách kiểm thử bổ sung khỏi thay đổi cấu trúc để biết bằng chứng bảo vệ cái gì.
5. **Review kế hoạch và đánh giá khả năng bảo trì.** Chọn một cải tiến nhỏ có thể kiểm chứng và hoàn tác.
6. **Chỉ bắt đầu tái cấu trúc sau khi các điều kiện chặn đã được xử lý.** Sau từng bước vẫn phải kiểm tra lại, không đợi đến cuối một lần viết lại lớn.

Sơ đồ sau thể hiện các cổng quyết định, không phải một danh sách công việc cứ đi hết là tự động được duyệt:

```mermaid
flowchart TD
    A["Nêu khó khăn bảo trì cụ thể"] --> B["Chốt bên gọi và hợp đồng"]
    B --> C["Lập ma trận hành vi và đọc kiểm thử"]
    C --> D{"Bằng chứng nền đã rõ?"}
    D -->|Chưa| E["Phân loại lỗi hoặc bổ sung bằng chứng"]
    E --> C
    D -->|Rồi| F["Review phạm vi và rubric bảo trì"]
    F --> G{"Còn điều kiện chặn?"}
    G -->|Có| H["Làm rõ hợp đồng hoặc tách thay đổi"]
    H --> B
    G -->|Không| I["Cho phép bắt đầu một bước tái cấu trúc nhỏ"]
    I --> J["Kiểm tra lại hành vi sau mỗi bước"]
```

Nếu kiểm thử nền đang thất bại, phải phân loại nguyên nhân trước: lỗi hiện hữu, môi trường, dữ liệu không ổn định hay yêu cầu đã đổi. Một lần chạy lại tình cờ thành công không giải thích được kiểm thử chập chờn.

**Kiểm thử mô tả hiện trạng** ghi lại hành vi quan sát được của mã cũ, kể cả hành vi chưa có tài liệu. Nó giúp tránh thay đổi vô tình, nhưng không biến lỗi hiện hữu thành yêu cầu vĩnh viễn. Nếu hiện trạng mâu thuẫn với yêu cầu đã xác nhận, ghi nhận sai khác, quyết định cách sửa và tách sửa lỗi khỏi tái cấu trúc.

## 3. Sản phẩm mẫu: báo giá giỏ hàng trong bộ nhớ

Nhóm sở hữu một hàm được dùng chung bởi CLI và HTTP adapter. Phạm vi bài chỉ là hàm tính toán, chưa bao gồm phân tích JSON, truy cập kho hay thu tiền.

### 3.1. Hợp đồng đã được nhóm xác nhận

- `lines` là một `list[Line]`; thứ tự các dòng do bên gọi cung cấp.
- `sku` là chuỗi; `quantity` và `unit_price_vnd` là số nguyên, không dùng giá trị Boolean thay số nguyên; `member` là Boolean. Adapter chịu trách nhiệm kiểm tra kiểu trước khi gọi. Hàm dưới đây chỉ kiểm tra miền giá trị số.
- Số lượng phải lớn hơn `0`; đơn giá phải không âm. Dòng có đơn giá `0` được chấp nhận.
- Tổng tiền hàng bằng tổng `quantity * unit_price_vnd` của mọi dòng. Hai dòng cùng SKU vẫn là hai dòng, không tự gộp hoặc loại trùng.
- Thành viên được giảm `subtotal // 10` đồng trên **tổng tiền hàng**, không làm tròn riêng từng dòng. Khách thường không được giảm.
- Ngưỡng miễn phí giao hàng là **500.000 đồng sau giảm giá**. Dưới ngưỡng thu **30.000 đồng**.
- Giỏ rỗng trả về `0`, không tính phí. Giỏ có dòng giá `0` không phải giỏ rỗng và vẫn chịu quy tắc phí thông thường.
- Khi dữ liệu sai, duyệt theo thứ tự dòng. Trên mỗi dòng kiểm tra số lượng trước, đơn giá sau; gặp lỗi đầu tiên thì ném `ValueError` với thông điệp như trong mã.
- Không sửa danh sách hoặc các dòng đầu vào; không đọc đồng hồ, biến môi trường, tệp hay mạng. Cùng đầu vào phải cho cùng kết quả hoặc cùng lỗi.
- Kết quả là một `int` biểu diễn đồng Việt Nam. Không bao gồm thuế, hoàn tiền, giới hạn tồn kho hay khuyến mãi khác.

Các lựa chọn như phí cho giỏ giá `0` và thứ tự lỗi là giả định nghiệp vụ **riêng của bài**. Trong dự án thực, cần xác nhận chúng với người chịu trách nhiệm sản phẩm hoặc bên gọi thay vì đoán.

### 3.2. Mã hiện tại làm đối tượng review

Tệp giả định `pricing.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price_vnd: int


def quote_vnd(lines: list[Line], *, member: bool = False) -> int:
    if not lines:
        return 0

    subtotal = 0
    for line in lines:
        if line.quantity <= 0:
            raise ValueError(f"quantity must be positive: {line.sku}")
        if line.unit_price_vnd < 0:
            raise ValueError(
                f"unit_price_vnd must not be negative: {line.sku}"
            )
        subtotal += line.quantity * line.unit_price_vnd

    discount = subtotal // 10 if member else 0
    net = subtotal - discount
    shipping = 0 if net >= 500_000 else 30_000
    return net + shipping
```

`dataclass` giúp tạo các phương thức như khởi tạo và so sánh bằng; `frozen=True` chặn phép gán trường thông thường, không phải lời bảo đảm bất biến sâu cho mọi loại trường có thể thêm sau này. Dataclass cũng không tự kiểm tra kiểu theo annotation. Vì vậy, không thể bỏ kiểm tra dữ liệu ở adapter chỉ vì đã có `Line`. [Tài liệu Python 3.12: dataclasses](https://docs.python.org/3.12/library/dataclasses.html).

Trong miền số nguyên không âm của bài, `subtotal // 10` giữ phần nguyên dưới của mức giảm. Thay nó bằng phép toán số thực hoặc một quy tắc làm tròn khác cần được xem là thay đổi có rủi ro hành vi, không phải chỉnh cách viết tùy ý. [Tài liệu Python 3.12: phép toán trên kiểu số](https://docs.python.org/3.12/library/stdtypes.html#numeric-types-int-float-complex).

### 3.3. Lần theo một ca trước khi đọc kiểm thử

Với một dòng có số lượng `1`, đơn giá `500_000`, khách thành viên:

```text
subtotal = 500.000
mức giảm = 500.000 // 10 = 50.000
net      = 450.000
phí      = 30.000 vì net < 500.000
tổng     = 480.000 đồng
```

Nếu xét miễn phí theo `subtotal`, kết quả sẽ là `450.000`. Chỉ một tên biến trong điều kiện đã làm lệch `30.000` đồng.

### 3.4. Sản phẩm đầu-cuối và lý do thiết kế

Bộ sản phẩm của ca này gồm hàm hoàn chỉnh trong `pricing.py` ở trên, ma trận chấp nhận ở mục 4, tệp `test_pricing.py` hoàn chỉnh ở mục 5 và quyết định review ở mục 9. Với đầu vào cụ thể dưới đây, sản phẩm quan sát được là số nguyên `480000` đồng; đây là kỳ vọng tính từ hợp đồng, chưa phải kết quả thực thi:

```python
lines = [Line("A", 1, 500_000)]
expected_vnd = 480_000
# Lời gọi công khai cần được kiểm tra với expected_vnd:
# quote_vnd(lines, member=True)
```

Luồng đầu-cuối là: adapter đã kiểm tra kiểu tạo danh sách `Line` → hàm kiểm tra miền giá trị theo thứ tự → tính giảm trên tổng → xét phí theo net → bên gọi nhận một số nguyên đồng. Reviewer đối chiếu đầu ra đó với diff ở mục 6, rồi ghi quyết định. Với hồ sơ hiện chỉ có mã minh họa mà chưa có kết quả nền, quyết định hoàn chỉnh phải là **chờ bằng chứng**, không phải “đã kiểm thử đạt”.

Ba lựa chọn thiết kế cần bảo vệ trong review:

1. **Tính toán thuần, tách khỏi adapter:** không cần mạng hay kho dữ liệu để lập luận về giá; kiểm tra kiểu và ánh xạ lỗi vẫn thuộc ranh giới adapter, không bị bỏ quên.
2. **Số nguyên và một điểm tính giảm:** `subtotal // 10` giữ đúng đơn vị đồng và chính sách giảm trên tổng, tránh đổi quy tắc khi tách vòng lặp hoặc helper.
3. **API nhỏ, kỳ vọng độc lập:** giữ tham số chỉ truyền bằng từ khóa `member`, kiểm tra giá trị và lỗi tại `quote_vnd`, không buộc một cách chia helper cụ thể. Nhờ vậy có thể đổi tổ chức bên trong mà không sửa test chỉ vì tên hàm nội bộ thay đổi.

Nhánh ngoại lệ: với `[Line("A", 1, -1), Line("B", 0, 10)]`, kết quả phải là `ValueError("unit_price_vnd must not be negative: A")`, không có số tiền trả về và danh sách không bị sửa. Nhánh biên khác là giỏ rỗng trả `0`, còn một dòng có giá `0` trả `30_000`; cả hai phải được giữ khi tái cấu trúc. Bộ kiểm thử ở mục 5 biểu diễn những điều kiện này bằng assertion cụ thể.

## 4. Chuyển hợp đồng thành ma trận kiểm thử hành vi

Đừng bắt đầu bằng số phần trăm coverage mong muốn. Hãy liệt kê các phân vùng đầu vào và điểm chuyển quyết định, rồi chọn ca phân biệt được cách triển khai đúng với những cách sai có khả năng xuất hiện.

| Ca | Tiền hàng trước giảm | Thành viên | Kỳ vọng tổng, đồng | Điều được bảo vệ |
|---|---:|---|---:|---|
| Danh sách rỗng | 0 | Không | 0 | Nhánh đặc biệt không thu phí |
| Một dòng giá 0 | 0 | Không | 30.000 | Không đánh đồng rỗng với tổng bằng 0 |
| Ngay dưới ngưỡng | 499.999 | Không | 529.999 | Có phí khi nhỏ hơn ngưỡng |
| Đúng ngưỡng | 500.000 | Không | 500.000 | Dùng `>=`, không dùng `>` |
| Ngay trên ngưỡng | 500.001 | Không | 500.001 | Không cộng phí ở phía trên |
| Ngưỡng trước giảm | 500.000 | Có | 480.000 | Xét phí sau giảm |
| Ngay dưới ngưỡng sau giảm | 555.554 | Có | 529.999 | Giảm 55.555, còn 499.999 |
| Đúng ngưỡng sau giảm | 555.555 | Có | 500.000 | Giảm 55.555, còn 500.000 |
| Mức giảm có phần lẻ | 100.009 | Có | 120.009 | Giảm 10.000 đồng, không phải 10.001 |
| Hai dòng cùng SKU, mỗi dòng 9 | 18 | Có | 30.017 | Không loại trùng; giảm trên tổng |

Tổng phải trả có thể giảm đột ngột tại ngưỡng miễn phí. Vì vậy, thuộc tính “tăng tiền hàng luôn làm tổng phải trả tăng” **không đúng** với chính sách này. Chỉ dùng kiểm thử dựa trên thuộc tính sau khi kiểm tra thuộc tính thực sự đúng trong miền áp dụng.

Ngoài các ca số học, cần các nhóm sau:

- Số lượng `0`, số lượng âm và đơn giá âm.
- Một dòng đồng thời sai số lượng lẫn giá để bảo vệ thứ tự kiểm tra trong dòng.
- Hai dòng lỗi khác nhau để bảo vệ thứ tự duyệt.
- Nhiều dòng có số lượng lớn hơn `1`, không chỉ một dòng số lượng `1`.
- Không sửa đầu vào cả khi thành công lẫn khi phát sinh lỗi.
- Gọi lặp lại cùng dữ liệu, đổi cờ thành viên giữa các lần gọi, không để trạng thái rò rỉ.

Miền sai kiểu như `quantity="2"` thuộc kiểm thử adapter trong thiết kế bài. Ghi rõ phần chưa được bộ kiểm thử hàm bao phủ; đừng coi việc không có ca đó là bằng chứng rằng hệ thống đã từ chối đúng mọi đầu vào HTTP.

## 5. Bộ kiểm thử nhỏ, đọc được và không bám cấu trúc nội bộ

Tệp giả định `test_pricing.py` ở cùng thư mục với `pricing.py`:

```python
import unittest

from pricing import Line, quote_vnd


class QuoteBehaviorTests(unittest.TestCase):
    def test_empty_cart_has_no_shipping(self):
        self.assertEqual(quote_vnd([]), 0)
        self.assertEqual(quote_vnd([], member=True), 0)

    def test_totals_at_policy_boundaries(self):
        cases = [
            (0, False, 30_000),
            (499_999, False, 529_999),
            (500_000, False, 500_000),
            (500_001, False, 500_001),
            (500_000, True, 480_000),
            (555_554, True, 529_999),
            (555_555, True, 500_000),
            (100_009, True, 120_009),
        ]
        for price, member, expected in cases:
            with self.subTest(price=price, member=member):
                lines = [Line("A", 1, price)]
                self.assertEqual(
                    quote_vnd(lines, member=member), expected
                )

    def test_quantities_and_multiple_lines(self):
        lines = [Line("A", 2, 100_000), Line("B", 1, 50_000)]
        self.assertEqual(quote_vnd(lines), 280_000)
        self.assertEqual(quote_vnd(lines, member=True), 255_000)

    def test_same_sku_is_not_deduplicated(self):
        lines = [Line("A", 1, 9), Line("A", 1, 9)]
        self.assertEqual(quote_vnd(lines, member=True), 30_017)

    def test_invalid_values_and_first_error(self):
        cases = [
            ([Line("A", 0, 10)], "quantity must be positive: A"),
            ([Line("A", -1, 10)], "quantity must be positive: A"),
            (
                [Line("A", 1, -1)],
                "unit_price_vnd must not be negative: A",
            ),
            ([Line("A", 0, -1)], "quantity must be positive: A"),
            (
                [Line("A", 1, -1), Line("B", 0, 10)],
                "unit_price_vnd must not be negative: A",
            ),
        ]
        for lines, message in cases:
            with self.subTest(lines=lines):
                before = list(lines)
                with self.assertRaises(ValueError) as caught:
                    quote_vnd(lines)
                self.assertEqual(str(caught.exception), message)
                self.assertEqual(lines, before)

    def test_calls_do_not_mutate_or_share_state(self):
        lines = [Line("A", 1, 500_000)]
        before = list(lines)
        self.assertEqual(quote_vnd(lines), 500_000)
        self.assertEqual(quote_vnd(lines, member=True), 480_000)
        self.assertEqual(quote_vnd(lines), 500_000)
        self.assertEqual(lines, before)


if __name__ == "__main__":
    unittest.main()
```

`unittest.TestCase` cung cấp `assertEqual` và `assertRaises`; `subTest` giúp phân biệt dữ liệu của từng lượt kiểm tra trong một phương thức. Việc kiểm tra thông điệp bằng so sánh chuỗi ở đây là có chủ ý, vì tình huống đã chọn giữ nguyên thông điệp lỗi. [Tài liệu Python 3.12: unittest](https://docs.python.org/3.12/library/unittest.html).

Lệnh tham khảo cho người học, nếu tự dựng hai tệp ví dụ trong một thư mục thử nghiệm riêng:

```bash
python -m unittest -v test_pricing
```

Đây là mã và lệnh minh họa, không phải biên bản xác nhận đã thực thi. Khi dùng trong dự án, phải ghi lại phiên bản Python, revision, phạm vi kiểm tra và kết quả thực tế; không điền “PASS” dựa vào việc đọc mã.

### Vì sao các assertion này có giá trị?

- Giá trị kỳ vọng là hằng số đã tính độc lập từ hợp đồng. Test không sao chép công thức của hàm để tự tính `expected`.
- Test gọi `quote_vnd`, không khẳng định một helper nội bộ phải được gọi bao nhiêu lần. Có thể tách hoặc gộp helper mà vẫn giữ ý nghĩa kiểm thử.
- Không mock phép tính thật. Mock toàn bộ hàm tính tiền sẽ làm biến mất chính hành vi cần kiểm tra.
- Mỗi lượt tạo dữ liệu riêng; không phụ thuộc thứ tự chạy test hoặc dữ liệu từ máy khác.
- Bản sao nông `list(lines)` phù hợp với các trường chuỗi và số nguyên của `Line` trong ví dụ. Nếu sau này có trường chứa danh sách có thể sửa, phải xem lại cách chụp trạng thái; bản sao nông không bảo vệ khỏi mọi thay đổi lồng nhau.

Có thể bổ sung kiểm thử so sánh bản cũ và bản mới trên một tập dữ liệu rộng. Cách này hữu ích để phát hiện sai khác, nhưng hai bản có thể cùng sai. Vẫn cần các ca có kết quả kỳ vọng lấy từ hợp đồng đã xác nhận.

## 6. Review một bản sửa “gọn hơn” nhưng đổi hành vi

Giả sử pull request có tiêu đề “Rút gọn phần tính phí” và chỉ thay điều kiện sau:

```diff
     discount = subtotal // 10 if member else 0
     net = subtotal - discount
-    shipping = 0 if net >= 500_000 else 30_000
+    shipping = 0 if subtotal >= 500_000 else 30_000
     return net + shipping
```

Không cần chờ một bộ kiểm thử lớn để nhận ra vấn đề. Reviewer lần theo ca thành viên có tiền hàng `500_000`: điều kiện mới miễn phí trong khi hợp đồng yêu cầu thu `30_000`. Ca `test_totals_at_policy_boundaries` với bộ dữ liệu `(500_000, True, 480_000)` phải phát hiện sai khác nếu được chạy trên bản sửa.

Một nhận xét hữu ích:

> **Chặn hợp nhất:** Điều kiện này đang dùng tiền trước giảm giá. Với thành viên có subtotal 500.000, net là 450.000 nên hợp đồng yêu cầu tổng 480.000; bản sửa trả 450.000. Đề nghị giữ điều kiện theo net và giữ ca kiểm thử này trong bộ hồi quy. Nếu muốn đổi chính sách miễn phí, cần tách yêu cầu nghiệp vụ và cập nhật hợp đồng trước.

Nhận xét có bốn phần: vị trí, sai khác quan sát được, dữ kiện phân biệt và hướng xử lý. Không cần suy đoán năng lực hoặc động cơ của tác giả.

Một nhận xét khác không nên chặn:

> **Gợi ý không bắt buộc:** Tên `net` hiện đã đủ hiểu trong hàm ngắn này. Nếu phần chính sách được tách ra, có thể dùng `net_vnd` để đơn vị rõ hơn ở ranh giới helper.

### Trình tự đọc pull request

1. Đọc mục tiêu và phần “không thay đổi”. Nếu nói “không đổi hành vi”, tìm ngay bằng chứng bảo vệ điều đó.
2. Xem tất cả tệp bị ảnh hưởng, bao gồm kiểm thử, cấu hình, phụ thuộc và tài liệu. Chỉ sửa mã hàm không có nghĩa là chỉ ảnh hưởng một nơi.
3. Lần một đường thành công và một đường lỗi từ đầu vào đến đầu ra.
4. Kiểm tra thứ tự validation, làm tròn, điều kiện biên và tác dụng phụ.
5. Đọc kiểm thử như đọc mã sản phẩm: dữ liệu có phân biệt được lỗi không, assertion có kiểm tra đúng thứ cần kiểm tra không?
6. Xem phần tổ chức mã sau cùng: tên, trách nhiệm, mức trừu tượng, khả năng theo dõi luồng dữ liệu.
7. Tổng kết điều đã kiểm tra, điều chưa có bằng chứng và quyết định rõ ràng.

Không trộn đổi định dạng hàng loạt với sửa nghiệp vụ. Với diff quá rộng, yêu cầu tách phần cơ học và phần hành vi thành các thay đổi có thể xem xét độc lập.

## 7. Bảng tiêu chí bảo trì trước khi tái cấu trúc

Bảng sau là **rubric riêng cho bài học**, không phải chuẩn chứng nhận chất lượng hoặc công thức chung cho mọi tổ chức. Chấm theo bằng chứng hiện có, không chấm theo lời hứa sẽ bổ sung sau.

| Tiêu chí | 0: thiếu hoặc nguy hiểm | 1: đã có nhưng chưa đủ | 2: đủ cho phạm vi đang xét | Bằng chứng nên kèm |
|---|---|---|---|---|
| Hợp đồng và ranh giới | Không biết bên gọi dựa vào điều gì | Có happy path, thiếu lỗi hoặc đơn vị | Đầu vào, đầu ra, lỗi, tác dụng phụ và bên gọi đã rõ | Bản mô tả hợp đồng, danh sách adapter |
| Hàng rào hành vi | Chưa có test hoặc test chỉ kiểm tra không ném lỗi | Có ca thường gặp, thiếu điểm rẽ quan trọng | Có ca biên, lỗi, bất biến và kỳ vọng độc lập | Ma trận ca, tên test, kết quả nền thực tế |
| Trách nhiệm và luồng dữ liệu | Tính toán lẫn I/O hoặc trạng thái ẩn khó kiểm soát | Có ranh giới nhưng còn lý do tách chưa rõ | Chỉ ra được trách nhiệm cần cải tiến và luồng dữ liệu liên quan | Sơ đồ ngắn, ví dụ một lần thay đổi nghiệp vụ |
| Tên và đơn vị | Tên khiến người đọc hiểu sai | Phải tra nhiều nơi mới biết ý nghĩa | Tên và hợp đồng đủ rõ trong phạm vi sử dụng | Tên tham số, kiểu, đơn vị, comment giải thích lý do |
| Phụ thuộc và khả năng kiểm tra | Phải dùng dịch vụ thật để thử logic đơn giản | Đã thay thế được một phần nhưng còn tác dụng phụ mơ hồ | Phần tính toán kiểm tra offline; ranh giới I/O có kế hoạch kiểm tra | Test thuần, danh sách phụ thuộc và điểm nối |
| Phạm vi và khả năng hoàn tác | Viết lại rộng, trộn đổi chính sách hoặc dữ liệu | Có kế hoạch chia nhưng bước đầu vẫn quá lớn | Một động cơ, bước nhỏ, giữ API, có cách bỏ thay đổi an toàn | Kế hoạch commit, phần không thay đổi, tiêu chí dừng |

### Quy tắc quyết định cho bài tập

Không cộng điểm để một mục đẹp bù cho một lỗi tính tiền. Với tình huống báo giá này:

- Chưa bắt đầu tái cấu trúc nếu hợp đồng hoặc hàng rào hành vi chưa đạt mức `2`.
- Bất kỳ lỗi hành vi chưa giải thích được, kiểm thử nền chưa rõ kết quả hoặc thay đổi chính sách chưa được duyệt đều là điều kiện chặn, dù các mục khác đạt `2`.
- Các mục còn lại không được ở mức `0`; nếu ở mức `1`, cần ghi rõ phần thiếu và cách thu hẹp phạm vi để xử lý được.
- Nếu chưa có kết quả thực thi, trạng thái là **chờ bằng chứng kiểm thử**, không tự suy thành “được phép hợp nhất”.

Ví dụ, hàm hiện tại đã tách khỏi I/O và chỉ dài vài chục dòng. Không có lý do tự động để tạo hệ thống plugin chính sách, lớp factory hoặc tầng kế thừa. Chỉ nên tách helper nếu điều đó làm rõ một trách nhiệm hoặc hỗ trợ một thay đổi thực tế đã biết.

Một đề xuất có phạm vi hợp lý có thể là: đặt tên hằng số cho ngưỡng/phí và cân nhắc tách phép xác định phí theo **net** thành helper thuần, giữ nguyên chữ ký `quote_vnd`, thứ tự validation và các kết quả trong ma trận. Cần cân nhắc chi phí phải nhảy qua nhiều hàm so với lợi ích đọc hiểu; không phải đề xuất nào cũng cần được thực hiện.

### Không dùng số đo thay cho lập luận

- Hàm ít dòng hơn nhưng gói ba nhánh nghiệp vụ vào biểu thức khó đọc chưa chắc dễ bảo trì hơn.
- Coverage cao chỉ cho biết mã đã được đi qua theo cách đo đó; không cho biết mọi assertion đúng hoặc mọi yêu cầu đã được bảo vệ.
- Giảm độ phức tạp của một hàm bằng cách chuyển nguyên khối khó hiểu sang hàm khác chưa chắc làm hệ thống dễ hiểu hơn.
- Số lượng class, mock hoặc pattern không phải mục tiêu chất lượng.

Đo lường có ích khi đi kèm câu hỏi cụ thể: phần nào dễ sửa sai, ca nào bảo vệ nó, sau thay đổi người đọc phải giữ bao nhiêu điều kiện trong đầu?

## 8. Mang cách đánh giá này ra ứng dụng Python hoàn chỉnh

Hàm thuần chỉ là một lớp. Khi mã được gọi từ CLI, web hoặc worker, cần kiểm tra ở đúng ranh giới, bằng dữ liệu giả lập hoặc hạ tầng thử nghiệm do nhóm kiểm soát.

| Ranh giới thay đổi | Điều cần chốt trước khi tái cấu trúc | Bằng chứng phù hợp |
|---|---|---|
| CLI | Tên cờ, mặc định, mã thoát, nội dung stdout/stderr nào được cam kết | Kiểm thử lệnh với đầu vào giả, cả lỗi và thành công |
| HTTP API | Kiểu dữ liệu vào, JSON đầu ra, mã trạng thái và ánh xạ lỗi đã công bố | Kiểm thử adapter bằng client thử nghiệm của framework, không gọi dịch vụ thật |
| Repository/cơ sở dữ liệu | Điều kiện ghi, tính nguyên tử, ranh giới commit/rollback, thứ tự kết quả nếu có cam kết | Kiểm thử tích hợp trên cơ sở dữ liệu dùng riêng cho test |
| Tác vụ nền | Dữ liệu đầu vào, trạng thái đầu ra, quy tắc thử lại, xử lý lặp và thời điểm xác nhận tác vụ | Kiểm thử với hàng đợi giả hoặc môi trường cô lập; kiểm tra tác dụng phụ hữu hình |
| WSGI/ASGI và phát hành | Cách nạp ứng dụng, cấu hình, vòng đời tài nguyên và bề mặt tương thích cần giữ | Kiểm tra khởi tạo, đóng tài nguyên và đường yêu cầu đại diện trong môi trường thử |

Không suy rằng kiểm thử hàm tính tiền chứng minh serialization, giao dịch hay xử lý đồng thời đều đúng. Ngược lại, không cần dựng một máy chủ thật để chứng minh `500_000 - 50_000 + 30_000 = 480_000`.

Khi cần test double, thay thế các biên I/O khó kiểm soát thay vì thay thế toàn bộ logic nghiệp vụ. Fake trong bộ nhớ có thể hữu ích nhưng không mô phỏng đầy đủ ràng buộc, khóa hoặc giao dịch của cơ sở dữ liệu thật. Bởi vậy, kiểm thử tích hợp vẫn cần thiết khi bản sửa chạm vào các đặc tính ấy.

Nếu việc tái cấu trúc đòi đổi schema lưu trữ, API công khai hoặc quy tắc xử lý lặp, phải mở rộng kế hoạch tương thích và hoàn tác. Không gọi việc quay lại mã cũ là rollback an toàn nếu dữ liệu đã bị chuyển đổi theo cách mã cũ không đọc được.

## 9. Biến phát hiện thành quyết định có thể hành động

Một tổng kết review tốt không chỉ ghi “cần thêm test”. Nó cho biết thiếu bằng chứng cho rủi ro nào và cần kết quả gì để mở chặn.

Mẫu ghi nhận trước khi sửa cấu trúc:

```text
Mục tiêu:
- Làm rõ chính sách phí sau giảm giá trong hàm báo giá.

Không thay đổi:
- Chữ ký quote_vnd; quy tắc giảm; ngưỡng và phí; lỗi; dữ liệu đầu vào.

Bằng chứng đang có:
- Hợp đồng và ma trận ca đã được viết.
- Mã kiểm thử minh họa đã được chuẩn bị.

Bằng chứng còn thiếu:
- Kết quả chạy kiểm thử nền tại revision và phiên bản Python của dự án.
- Xác nhận các adapter đang ánh xạ lỗi theo hợp đồng của chúng.

Rủi ro ưu tiên:
- Nhầm subtotal với net khi xét miễn phí.
- Đổi phép chia nguyên hoặc thứ tự validation.

Quyết định hiện tại:
- Chờ bằng chứng kiểm thử trước khi bắt đầu tái cấu trúc.
- Không gộp thay đổi chính sách vào cùng bản sửa.
```

Khi đã kiểm tra thật, thay phần còn thiếu bằng dữ kiện thực tế: revision nào, môi trường nào, bộ kiểm tra nào, kết quả gì, giới hạn nào còn lại. Nếu chỉ review tĩnh, nói rõ chỉ review tĩnh. Không viết “mọi hành vi được giữ nguyên” khi mới xem một ca.

Có thể phân loại nhận xét thành:

- **Chặn:** sai hợp đồng, mất dữ liệu, tác dụng phụ ngoài dự kiến hoặc thiếu bằng chứng ở điểm rủi ro cao.
- **Cần làm rõ:** chưa đủ dữ kiện để biết đây là lỗi hay thay đổi có chủ ý; nêu câu hỏi cụ thể.
- **Đề xuất:** cải tiến có ích nhưng không cần để thay đổi hiện tại an toàn.
- **Góp ý nhỏ:** phong cách không bắt buộc, không làm thay đổi quyết định hợp nhất.

Tác giả nên phản hồi bằng mã, kiểm thử hoặc giải thích có dữ kiện. Nếu không thống nhất về chính sách, nhờ người sở hữu hợp đồng quyết định; đừng kéo cuộc trao đổi thành tranh luận tên biến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Duyệt bản sửa vì ít dòng hơn hoặc linter sạch | Đánh đồng phong cách với tính đúng; điều kiện phí sai vẫn qua được kiểm tra cú pháp | Lần ca thành viên có subtotal `500_000`; so đầu ra `480_000` với hợp đồng trước khi góp ý tên hoặc cách xuống dòng |
| Test tự tính `expected` bằng đúng công thức vừa sửa | Test và mã sản phẩm có thể cùng mang một lỗi, nên assertion không phân biệt được hai cách làm | Ghi hằng số kỳ vọng tính độc lập như `120_009` cho ca thành viên giá `100_009`, kèm lý do từ chính sách |
| Ghi “đạt kiểm thử” sau khi chỉ đọc mã hoặc thấy coverage cao | Thiếu kết quả nền và thiếu kiểm tra assertion; reviewer không biết revision nào được bảo vệ | Ghi “chờ bằng chứng kiểm thử”; yêu cầu revision, phiên bản Python, phạm vi, kết quả và giải thích thất bại trước khi mở chặn |
| Gom validation thành hai vòng mà gọi là dọn mã | Chỉ chú ý tập dữ liệu bị từ chối, quên thứ tự lỗi là một phần hợp đồng | Giữ kiểm tra quantity rồi giá trên từng dòng; dùng ca giá A âm và quantity B bằng 0 để đối chiếu đúng lỗi đầu tiên |
| Khẳng định `frozen=True` đủ chứng minh không sửa đầu vào | Đánh đồng chặn gán trường với bất biến sâu; trường lồng có thể vẫn bị sửa khi mô hình mở rộng | Đối chiếu trạng thái trước/sau cả nhánh thành công và lỗi; nếu thêm trường khả biến, thiết kế lại phép chụp trạng thái phù hợp thay vì chỉ sao chép list ngoài |
| Tách hàng loạt class/helper dù chưa nêu khó khăn bảo trì | Tối ưu số dòng hoặc pattern thay vì khả năng đọc; tăng số nơi phải nhảy qua và làm diff khó hoàn tác | Nêu một trách nhiệm cần làm rõ, giới hạn một bước nhỏ giữ API; nếu hàm hiện tại đã rõ thì giữ nguyên và chỉ bổ sung bằng chứng còn thiếu |

## Bài thực hành

Các bài sau chỉ cần đọc, tính tay và viết nhận xét trên ví dụ giả lập. Không cần thực thi mã, gọi API, sửa hệ thống thật hoặc triển khai ứng dụng.

### Đề bài

**Bài A: Kiểm tra một cách “đơn giản hóa”.** Một tác giả muốn thay `discount = subtotal // 10` bằng `discount = round(subtotal * 0.1)` cho thành viên. Dùng ca một dòng số lượng `1`, giá `100_009`, chỉ ra kỳ vọng theo hợp đồng và một sai khác cần nêu trong review.

**Bài B: Chuyển giảm giá xuống từng dòng.** Tác giả muốn cộng mức giảm `line_total // 10` của từng dòng. Với hai dòng cùng SKU, mỗi dòng số lượng `1`, giá `9`, tính tổng phải trả trước và sau đề xuất. Đây có phải tái cấu trúc thuần túy không?

**Bài C: Đảo thứ tự kiểm tra lỗi.** Tác giả gom validation thành hai vòng: vòng đầu kiểm tra toàn bộ số lượng, vòng sau kiểm tra toàn bộ giá. Dùng đầu vào `[Line("A", 1, -1), Line("B", 0, 10)]` để viết một nhận xét chặn hoặc cho phép.

**Bài D: Ra quyết định bằng rubric.** Pull request thêm hằng số đặt tên rõ, giữ API, không trộn thay đổi nghiệp vụ. Kiểm thử chỉ có giỏ `100_000` và giỏ `600_000`, đều khách thường. Tác giả chưa cung cấp kết quả chạy nền. Có đủ điều kiện bắt đầu tái cấu trúc theo quy tắc của bài không? Liệt kê bằng chứng cần bổ sung, không chỉ yêu cầu tăng coverage.

### Đáp án gợi ý

<details>
<summary>Đối chiếu Bài A–D sau khi tự giải</summary>

**A.** Theo hợp đồng, giảm `10_000`, net `90_009`, cộng phí `30_000`, tổng `120_009`. Biểu thức đề xuất làm tròn `10_000.9` thành `10_001`, dẫn tới tổng `120_008` ở ca này. Nhận xét phải nêu việc đổi quy tắc làm tròn; không nên chỉ phản đối vì “không thích float”. Giữ phép chia nguyên để bảo toàn chính sách hiện tại.

**B.** Tổng tiền hàng `18`; giảm trên tổng là `1`, net `17`, tổng phải trả `30_017`. Giảm riêng từng dòng đều bằng `0`, tổng phải trả `30_018`. Đề xuất đổi hành vi và không phải tái cấu trúc thuần túy.

**C.** Mã hiện tại báo `unit_price_vnd must not be negative: A`. Hai vòng mới sẽ gặp số lượng sai của B trước khi kiểm tra giá A, nên báo `quantity must be positive: B`. Theo hợp đồng của bài, đây là sai khác phải chặn. Nếu muốn đổi cách báo nhiều lỗi, cần thiết kế hợp đồng mới thay vì giữ nhãn “không đổi hành vi”.

**D.** Chưa đủ. Hai ca khách thường không bảo vệ giảm giá, thứ tự xét phí, điểm đúng ngưỡng, giỏ rỗng, giá `0`, lỗi hoặc không sửa đầu vào. Cần bổ sung các ca tương ứng, kiểm tra lại bên gọi, cung cấp kết quả nền thực tế và giải thích mọi thất bại trước khi chấm hàng rào hành vi đạt `2`. Tên hằng số tốt không bù được lỗ hổng bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Code review và kiểm thử hành vi trả lời hai câu hỏi khác nhau nào? Vì sao không dùng lớp này để thay hoàn toàn lớp kia?
2. Kiểm thử mô tả hiện trạng ghi nhận một kết quả trái yêu cầu đã xác nhận. Kết quả ấy có trở thành hợp đồng đúng vĩnh viễn không?
3. Tại sao test gọi helper và kiểm tra số lần gọi helper có thể gây khó cho một lần tái cấu trúc đúng?
4. Khi nào một nhận xét về tên biến nên là gợi ý, còn khi nào cần coi là rủi ro phải làm rõ?
5. Bộ kiểm thử hàm báo giá đều đạt có chứng minh CLI giữ nguyên mã thoát và HTTP giữ nguyên mã trạng thái không? Cần thêm bằng chứng ở đâu?
6. Có thể lấy tổng điểm rubric cao để bù cho một điều kiện chặn ở hợp đồng hoặc hàng rào hành vi không? Vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. **Review** xem ý định, thiết kế và cách hiện thực có phù hợp không; **test** kiểm tra quan sát được trên các đầu vào đã chọn. Review có thể bỏ sót đường chạy, còn test có thể thiếu ca hoặc khẳng định sai, nên cần phối hợp thay vì thay thế.
2. **Không.** Test hiện trạng bảo vệ khỏi thay đổi vô tình, không hợp thức hóa lỗi. Ghi sai khác với yêu cầu, xác nhận quyết định sửa và tách sửa lỗi khỏi đổi cấu trúc để từng thay đổi có tiêu chí riêng.
3. Helper là chi tiết nội bộ có thể được tách, gộp hoặc bỏ mà không đổi hành vi công khai. Assertion bám số lần gọi sẽ thất bại vì tổ chức mã, nên ưu tiên đầu ra, lỗi và tác dụng phụ đã cam kết tại ranh giới; chỉ kiểm tra tương tác nếu nó thật sự là hợp đồng cần giữ.
4. Nếu tên hiện đủ rõ và đổi tên chỉ là sở thích, để ở mức gợi ý. Nếu tên che đơn vị hoặc khiến reviewer không biết đang xét subtotal hay net, nêu dữ kiện và yêu cầu làm rõ nguy cơ dùng sai chính sách; không chặn chỉ vì thích tên khác.
5. **Không.** Test hàm không đi qua phân tích tham số CLI, serialization hay ánh xạ lỗi HTTP. Cần kiểm thử adapter với đầu vào giả lập, xác nhận stdout/stderr, mã thoát hoặc JSON/mã trạng thái theo đúng hợp đồng của từng biên.
6. **Không.** Các tiêu chí không hoán đổi cho nhau: tên rõ và phạm vi nhỏ không sửa được kết quả sai hoặc bằng chứng nền thiếu. Chỉ mở chặn khi hợp đồng và hàng rào hành vi đạt mức yêu cầu, mọi sai khác liên quan đã được giải thích.

</details>

## Checklist nghiệm thu

Trước khi cho phép tái cấu trúc, kiểm tra từng điều kiện sau:

- [ ] Có một động cơ bảo trì cụ thể, không chỉ mong mã trông hiện đại hơn.
- [ ] Đã xác định bên gọi, ranh giới và phần không thay đổi.
- [ ] Đã ghi rõ đầu vào, đầu ra, đơn vị, lỗi và tác dụng phụ.
- [ ] Đã phân biệt yêu cầu đúng với hành vi cũ có thể là lỗi.
- [ ] Có ma trận kiểm thử thường gặp, biên, lỗi và bất biến phù hợp.
- [ ] Kỳ vọng trong test được tính độc lập; test không buộc cấu trúc helper.
- [ ] Có kết quả kiểm thử nền thực tế, hoặc trạng thái chờ được ghi rõ.
- [ ] Không có điều kiện chặn bị che bởi tổng điểm hoặc coverage.
- [ ] Kế hoạch thay đổi đủ nhỏ để review, kiểm tra lại và hoàn tác.
- [ ] Nhận xét review nêu dữ kiện, mức độ và hành động cần thiết.

Điểm kết thúc của bước chuẩn bị không phải “đã tìm được một pattern để áp dụng”, mà là “đã biết phải giữ gì, vì sao cần sửa cấu trúc, và bằng chứng nào sẽ phát hiện nếu sửa sai”. Khi chưa trả lời được ba điều đó, bổ sung hiểu biết và kiểm thử thường có giá trị hơn viết lại mã.

## Tài liệu tham khảo

- [Python 3.12: unittest](https://docs.python.org/3.12/library/unittest.html): cách tổ chức test case, assertion, subtest và giao diện chạy kiểm thử.
- [Python 3.12: dataclasses](https://docs.python.org/3.12/library/dataclasses.html): phương thức được sinh, annotation và hành vi của `frozen`.
- [Python 3.12: Built-in Types, Numeric Types](https://docs.python.org/3.12/library/stdtypes.html#numeric-types-int-float-complex): phép toán số, trong đó có phép chia lấy phần nguyên dưới `//`.
- [Google Engineering Practices: What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html): các góc nhìn review thiết kế, chức năng, độ phức tạp và kiểm thử.
