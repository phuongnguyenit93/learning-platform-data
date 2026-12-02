# Đọc mã, nhận xét mã và phối hợp thay đổi trong nhóm

Đọc mã (code reading), nhận xét mã (code review) và phối hợp thay đổi là ba kỹ năng gắn liền trong phát triển phần mềm. Một lập trình viên cần hiểu chương trình **đang làm gì**, đánh giá thay đổi **có đúng và an toàn không**, rồi trao đổi để cả nhóm tích hợp thay đổi mà vẫn giữ hệ thống hoạt động ổn định.

Chủ đề này liên hệ trực tiếp với nền tảng khoa học máy tính: cấu trúc dữ liệu cho biết thông tin được tổ chức thế nào; luồng điều khiển và logic cho biết điều kiện nào làm một nhánh chạy; thuật toán và độ phức tạp giúp dự đoán hiệu năng; hệ điều hành, mạng và cơ sở dữ liệu giải thích tác động ngoài phạm vi một hàm. Đọc mã tốt là kết nối những khái niệm đó với hành vi thực tế của phần mềm.

## 1. Đọc mã là xây dựng mô hình hành vi

**Đọc mã không đồng nghĩa đọc tuần tự từng dòng.** Mục đích là hình thành mô hình đủ chính xác để trả lời một câu hỏi cụ thể, chẳng hạn: “Vì sao đơn hàng chưa thanh toán vẫn được cộng vào doanh thu?”, “Lời gọi API này có thể thất bại ở đâu?” hoặc “Thay đổi cấu trúc dữ liệu này ảnh hưởng những nơi nào?”.

Nên phân biệt ba lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Dấu hiệu trong mã |
| --- | --- | --- |
| Ý định | Chức năng cần đạt kết quả gì? | Tên hàm, yêu cầu nghiệp vụ, mô tả API, kiểm thử |
| Cơ chế | Chương trình hiện thực ý định bằng cách nào? | Điều kiện, vòng lặp, lời gọi hàm, cấu trúc dữ liệu |
| Hành vi thực tế | Với dữ liệu và môi trường cụ thể, điều gì xảy ra? | Giá trị đầu vào, trạng thái, ngoại lệ, I/O, log, kết quả kiểm thử |

Tên hàm và lời bình luận mô tả *ý định*, nhưng không chứng minh *hành vi*. Ngược lại, một dòng mã có vẻ hợp lý vẫn có thể sai khi đặt trong luồng xử lý lớn hơn. Vì thế, hãy đối chiếu mã với hợp đồng đầu vào–đầu ra và các tình huống biên.

### 1.1. Quy trình đọc mã theo câu hỏi

1. **Xác định mục tiêu đọc.** Viết một câu hỏi có thể kiểm chứng, ví dụ: “Hàm tính tổng chỉ cộng đơn đã trả tiền không?”.
2. **Tìm điểm vào (entry point).** Với ứng dụng web, đó có thể là route/controller; với thư viện là API công khai; với chương trình dòng lệnh là hàm xử lý lệnh.
3. **Khoanh vùng phụ thuộc.** Theo dấu lời gọi đến hàm phục vụ trực tiếp, kiểu dữ liệu, nơi truy cập cơ sở dữ liệu và hệ thống bên ngoài. Chỉ mở rộng phạm vi khi cần.
4. **Theo dấu dữ liệu và điều kiện.** Dữ liệu bắt đầu ở đâu, được biến đổi ra sao, nhánh nào có thể bỏ qua xử lý, nơi nào phát sinh tác dụng phụ?
5. **Xác minh giả thuyết.** Dùng ví dụ nhỏ, kiểm thử hiện có, log phù hợp hoặc chạy từng bước bằng trình gỡ lỗi. Phân biệt quan sát được với điều mới suy đoán.
6. **Ghi lại kết luận.** Nêu đầu vào, điều kiện, kết quả, nơi phát hiện và phần chưa xác minh để người khác có thể tái hiện.

Có thể hình dung đường đi điển hình của một yêu cầu:

```mermaid
flowchart LR
    A[Đầu vào hoặc yêu cầu] --> B[Kiểm tra và phân nhánh]
    B --> C[Biến đổi dữ liệu]
    C --> D[(Cơ sở dữ liệu hoặc dịch vụ)]
    D --> E[Trả kết quả]
    B --> F[Nhánh lỗi]
    D --> F
```

Sơ đồ giúp định vị điểm có thể kiểm thử: giá trị đầu vào, điều kiện lọc, biến đổi dữ liệu, kết quả I/O và cách xử lý lỗi. Trong hệ thống thực tế có thể còn hàng đợi, bộ nhớ đệm, tác vụ bất đồng bộ hoặc nhiều tiến trình; khi đó phải truy dấu cả ranh giới giữa các thành phần.

### 1.2. Những câu hỏi kỹ thuật quan trọng

- **Hợp đồng:** Kiểu dữ liệu và miền giá trị đầu vào là gì? Có thể rỗng, thiếu trường, âm, trùng lặp hoặc sai định dạng không? Đầu ra được đảm bảo điều gì?
- **Bất biến (invariant):** Điều kiện nào phải luôn đúng, chẳng hạn số lượng hàng hóa dương, không truy cập dữ liệu người dùng khác, hoặc số dư không bị tính hai lần?
- **Luồng điều khiển:** Có nhánh `if`, `return` sớm, ngoại lệ hay vòng lặp nào khiến đường đi khác dự kiến?
- **Trạng thái và tác dụng phụ:** Hàm chỉ tính toán hay còn ghi tệp, cập nhật cơ sở dữ liệu, gọi API, tạo log, gửi thông báo?
- **Độ phức tạp:** Nếu dữ liệu tăng 100 lần, chi phí xử lý tăng ra sao? Vòng lặp lồng nhau, tra cứu tuyến tính lặp lại hoặc truy vấn trong vòng lặp có thể làm chậm đáng kể.
- **Đồng thời:** Nhiều yêu cầu chạy song song có tranh chấp trạng thái, cập nhật mất dữ liệu, gọi lại hai lần hay sai thứ tự không?
- **Bảo mật và lỗi:** Đầu vào đã được kiểm tra ở ranh giới tin cậy chưa? Lỗi được xử lý và ghi nhận thế nào? Có vô tình ghi mật khẩu, token hoặc dữ liệu nhạy cảm vào log không?

Ví dụ, tra cứu khóa trong `dict` của Python thường có chi phí trung bình gần `O(1)`, trong khi tìm phần tử bằng cách duyệt một danh sách có chi phí `O(n)`. Nhưng điều đó chỉ có ý nghĩa khi biết quy mô dữ liệu, cách xây dựng từ điển và tần suất thao tác. Không nên đề nghị tối ưu chỉ dựa trên ký hiệu độ phức tạp mà thiếu bằng chứng về nút thắt thực sự.

## 2. Ví dụ xuyên suốt: đọc mã và phát hiện vấn đề

Giả sử nhóm đang xây dựng báo cáo tổng tiền của các đơn hàng **đã thanh toán**. Quy ước đã thống nhất là:

- Chỉ lấy đơn có `status == "paid"`.
- Mỗi mặt hàng có `unit_price` là chuỗi số thập phân không âm và `quantity` là số nguyên dương.
- Kết quả là tổng tiền của các dòng hàng, làm tròn đến hai chữ số thập phân **một lần ở cuối phép tính**.
- Ví dụ này giả định mọi đơn dùng cùng một đơn vị tiền tệ và chưa xét thuế, phí vận chuyển hoặc hoàn tiền.

Đây là đoạn mã được đưa lên để review:

```python
def total_revenue(orders):
    total = 0
    for order in orders:
        if order["status"] != "cancelled":
            for item in order["items"]:
                total += item["unit_price"] * item["quantity"]
    return round(total, 2)
```

Đoạn mã ngắn nhưng cần đặt các câu hỏi sau:

| Quan sát | Tác động | Cách kiểm chứng |
| --- | --- | --- |
| Lọc mọi đơn trừ `cancelled` | Đơn `pending` cũng được tính, sai yêu cầu | Tạo một đơn `pending` và quan sát kết quả |
| `unit_price` theo hợp đồng là chuỗi | Nhân chuỗi với số nguyên trong Python sẽ lặp chuỗi; phép cộng với số gây `TypeError` | Thử `"12.50" * 2` |
| Biến `total` bắt đầu bằng số nguyên; không có quy tắc số tiền | Dễ xảy ra lỗi kiểu hoặc sai khác làm tròn khi chuyển sang số thực | Kiểm thử với số thập phân, đặc biệt giá trị cần làm tròn |
| Không kiểm tra `quantity` | Giá trị 0, âm hoặc kiểu `bool` có thể lọt vào tính tổng | Kiểm thử các trường hợp dữ liệu không hợp lệ |

Theo yêu cầu giả định, một cách sửa minh họa bằng Python là:

```python
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")

def total_revenue(orders: list[dict]) -> Decimal:
    total = Decimal("0")

    for order in orders:
        if order["status"] != "paid":
            continue

        for item in order["items"]:
            raw_price = item["unit_price"]
            quantity = item["quantity"]

            if not isinstance(raw_price, str):
                raise TypeError("unit_price must be a decimal string")

            price = Decimal(raw_price)

            if not price.is_finite() or price < 0:
                raise ValueError("unit_price must be non-negative")
            if type(quantity) is not int or quantity <= 0:
                raise ValueError("quantity must be a positive integer")

            total += price * quantity

    return total.quantize(CENT, rounding=ROUND_HALF_UP)
```

Điểm mấu chốt không phải luôn phải dùng đoạn mã này. Cần kiểm tra xem hợp đồng có thực sự yêu cầu làm tròn ở cuối, xử lý giá trị sai bằng ngoại lệ, và bỏ qua các trạng thái khác `paid` hay không. Chẳng hạn, chính sách làm tròn từng dòng hàng trước khi cộng sẽ cho kết quả khác trong một số trường hợp. Nếu quy tắc chưa rõ, người review cần hỏi người phụ trách nghiệp vụ thay vì tự đoán.

Một vài kiểm thử thể hiện hợp đồng:

```python
from decimal import Decimal
import pytest

def test_only_paid_orders_count():
    orders = [
        {"status": "paid", "items": [
            {"unit_price": "10.25", "quantity": 2}
        ]},
        {"status": "pending", "items": [
            {"unit_price": "99.00", "quantity": 1}
        ]},
    ]
    assert total_revenue(orders) == Decimal("20.50")

def test_empty_orders_total_zero():
    assert total_revenue([]) == Decimal("0.00")

def test_reject_negative_quantity():
    orders = [{"status": "paid", "items": [
        {"unit_price": "3.00", "quantity": -1}
    ]}]
    with pytest.raises(ValueError):
        total_revenue(orders)
```

Kiểm thử giúp xác nhận một số hành vi cụ thể, nhưng không tự chứng minh rằng mọi đầu vào và tích hợp đều đúng. Ở sản phẩm thực, nên có kiểm thử ở ranh giới lấy dữ liệu từ cơ sở dữ liệu hoặc API, đặc biệt khi kiểu dữ liệu đầu vào và chính sách tiền tệ do thành phần khác quyết định.

## 3. Nhận xét mã (code review) đánh giá những gì?

Code review là quá trình một hoặc nhiều người xem xét thay đổi trước khi hợp nhất vào nhánh chung. Nó tạo cơ hội tìm lỗi logic, bảo mật, hiệu năng, khả năng bảo trì và sự lệch nhau giữa yêu cầu với cách cài đặt. Đây cũng là phương thức chia sẻ hiểu biết về hệ thống.

Một review hiệu quả thường trả lời được năm nhóm câu hỏi:

1. **Đúng chức năng:** Thay đổi có đáp ứng yêu cầu, bao gồm dữ liệu biên và luồng lỗi?
2. **Không gây hồi quy:** Phần hành vi đang hoạt động có bị phá vỡ? Có kiểm thử hoặc bằng chứng phù hợp?
3. **Dễ hiểu và bảo trì:** Tên biến, cấu trúc hàm, xử lý lỗi, dữ liệu và ranh giới trách nhiệm có rõ ràng?
4. **Đủ an toàn, đủ hiệu năng:** Quyền truy cập, đầu vào bên ngoài, dữ liệu nhạy cảm, truy vấn và tác vụ đồng thời đã được xem xét theo mức rủi ro?
5. **Phù hợp với hệ thống:** Định dạng API, giao diện dữ liệu, quy tắc nghiệp vụ và cách triển khai có tương thích các thành phần liên quan?

Phân biệt mức độ nhận xét để người sửa biết ưu tiên:

| Mức độ | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| **Blocking / Cần sửa trước khi merge** | Có bằng chứng về lỗi đúng đắn, bảo mật hoặc nguy cơ nghiêm trọng | “Đơn `pending` đang bị cộng vào doanh thu. Cần lọc `paid` và thêm test.” |
| **Suggestion / Đề xuất** | Cải tiến hữu ích nhưng không làm thay đổi bị sai | “Có thể tách phần kiểm tra dữ liệu thành hàm riêng nếu còn nhiều nơi dùng.” |
| **Nit / Chi tiết nhỏ** | Cách đặt tên, trình bày hay phong cách mà công cụ chưa xử lý | “Tên `raw_price` giúp phân biệt dữ liệu thô với `Decimal`.” |
| **Question / Cần làm rõ** | Yêu cầu hoặc quyết định thiết kế chưa đủ rõ | “Quy tắc làm tròn theo từng dòng hay toàn đơn?” |

Không nên dùng nhận xét cá nhân như “Viết khó hiểu quá” hay “Sao lại làm thế này?”. Một nhận xét có ích cần chỉ ra **vị trí, điều kiện tái hiện, hậu quả và hướng xử lý**.

Ví dụ nhận xét trên pull request:

> **Blocking — trong `total_revenue`:** Điều kiện `status != "cancelled"` hiện vẫn cộng các đơn `pending`. Theo yêu cầu báo cáo chỉ tính đơn đã thanh toán, đầu vào gồm một đơn `pending` giá 99.00 sẽ làm tổng tăng sai 99.00. Đề nghị đổi điều kiện sang `status == "paid"` và thêm một kiểm thử cho trường hợp này.

Người viết mã có thể phản hồi bằng bằng chứng:

> Đã đổi điều kiện lọc và thêm `test_only_paid_orders_count`. Kiểm thử mới thất bại với bản cũ và chạy thành công với bản sửa. Nhờ bạn xem lại quy tắc làm tròn trong cùng thay đổi.

Nếu hai người chưa thống nhất vì thiếu yêu cầu, nên chốt hợp đồng với người phụ trách trước rồi mới quyết định cài đặt. Mục tiêu của review là chất lượng sản phẩm và kiến thức chung, không phải thắng một cuộc tranh luận.

### 3.1. Cách đọc một diff để review

Một **diff** cho thấy phần thêm, xóa, sửa giữa hai phiên bản. Nó rất hữu ích để tập trung vào thay đổi nhưng thường thiếu ngữ cảnh; cần mở cả hàm, nơi gọi và kiểm thử liên quan.

Trình tự hợp lý:

1. Đọc tiêu đề và mô tả thay đổi: vấn đề gì được giải quyết, hành vi kỳ vọng và cách kiểm chứng?
2. Xem danh sách tệp bị sửa, tìm các thay đổi ngoài phạm vi hoặc tệp được sinh tự động không mong đợi.
3. Đọc thay đổi ở mức luồng dữ liệu: đầu vào → xử lý → tác dụng phụ → đầu ra.
4. Tìm các nhánh thất bại, biên dữ liệu, tác động tới tính tương thích và quyền truy cập.
5. Đọc kiểm thử mới và đánh giá xem chúng có kiểm chứng yêu cầu thay vì chỉ lặp lại cách cài đặt.
6. Đưa nhận xét có mức độ, giải quyết trao đổi và xác nhận phiên bản cuối cùng trước khi chấp thuận.

Các dòng không thay đổi vẫn có thể chứa nguyên nhân gốc của lỗi. Một thay đổi API có thể yêu cầu sửa mã gọi ở nơi khác, tài liệu hoặc cách xử lý lỗi. Do đó, đừng giới hạn review vào các dòng được tô màu.

## 4. Phối hợp thay đổi qua Git và pull request

Khi nhiều thành viên cùng làm việc, hệ thống quản lý phiên bản như Git lưu lại lịch sử, xác định ai thay đổi phần nào và hỗ trợ tích hợp các nhánh công việc. Pull request (PR) hoặc merge request (MR) tập hợp các thay đổi để nhóm thảo luận và kiểm tra.

Một luồng làm việc phổ biến:

```mermaid
flowchart TD
    A[Nhận yêu cầu và thống nhất phạm vi] --> B[Tạo nhánh công việc]
    B --> C[Thay đổi nhỏ và tự kiểm tra]
    C --> D[Commit và mở PR]
    D --> E[Kiểm tra tự động và review]
    E --> F{Đạt yêu cầu?}
    F -- Chưa --> G[Sửa và phản hồi]
    G --> E
    F -- Rồi --> H[Hợp nhất theo quy tắc nhóm]
    H --> I[Theo dõi sau khi triển khai]
```

Ví dụ các lệnh thường dùng trong thư mục dự án (tên nhánh chỉ mang tính minh họa):

```bash
git switch -c fix/paid-order-total
git status
git diff
git diff --check
# Chạy bộ kiểm thử phù hợp của dự án tại đây
git add path/to/revenue.py path/to/test_revenue.py
git commit -m "Fix revenue calculation for paid orders"
```

`git status` giúp biết các tệp đang thay đổi; `git diff` giúp tự review trước khi gửi; `git diff --check` phát hiện một số lỗi khoảng trắng. Lệnh kiểm thử phụ thuộc vào dự án, ví dụ `pytest` nếu nhóm dùng Python và đã cài đặt pytest. Khi mở PR, mô tả nên nêu tình huống gây lỗi, hành vi trước/sau và kết quả kiểm tra. Không nên đưa dữ liệu cá nhân, token hay bí mật vào commit hoặc log đính kèm.

### 4.1. Chia việc để giảm xung đột

Một nhóm có thể làm song song phần giao diện, xử lý nghiệp vụ và kiểm thử; tuy nhiên nếu cùng sửa một hàm hoặc cùng thay đổi kiểu dữ liệu chung, xung đột vẫn có thể xuất hiện.

Trước khi sửa một giao diện dùng chung, hãy thống nhất:

- **Ai chịu trách nhiệm** cho phần mã và quyết định cuối cùng.
- **Hợp đồng nào thay đổi:** trường dữ liệu, tên hàm, kiểu trả về, mã lỗi, giao thức hay định dạng lưu trữ.
- **Thứ tự tích hợp:** thành phần nào cần cập nhật trước, có phải hỗ trợ tương thích ngược không?
- **Cách kiểm chứng chung:** kiểm thử đơn vị, tích hợp, di trú dữ liệu, kiểm tra triển khai.
- **Cách thông báo:** nêu thay đổi ảnh hưởng người khác và thời điểm nên đồng bộ nhánh.

Ví dụ, nếu `total_revenue` chuyển từ số thực sang `Decimal`, mọi nơi gọi dùng phép toán, tuần tự hóa JSON hoặc ghi cơ sở dữ liệu đều có thể cần cập nhật. Đây là thay đổi giao diện dữ liệu, không chỉ là sửa một dòng code.

### 4.2. Khi có xung đột merge

Xung đột văn bản xảy ra khi Git không tự kết hợp được các thay đổi ở cùng vùng mã. Nhưng **không có xung đột văn bản** cũng không đảm bảo **không có xung đột ngữ nghĩa**. Hai nhánh có thể sửa những hàm khác nhau nhưng tạo ra giả định không tương thích.

Để xử lý:

1. Xác định ý định của cả hai thay đổi và hợp đồng cuối cùng cần giữ.
2. So sánh phiên bản gốc và hai phiên bản đang xung đột; hỏi tác giả khi chưa rõ.
3. Chỉnh mã thành một phiên bản có hành vi nhất quán, thay vì máy móc chọn toàn bộ “ours” hoặc “theirs”.
4. Kiểm tra lại các dấu xung đột, chạy kiểm thử liên quan, rồi để người có thẩm quyền review kết quả tích hợp.

Nếu một nhánh đổi tên trường `price` thành `unit_price`, còn nhánh kia viết báo cáo vẫn đọc `price`, Git có thể merge thành công nhưng chương trình sẽ lỗi. Kiểm thử tích hợp và trao đổi thay đổi hợp đồng giúp phát hiện tình huống này.

## 5. Cách giao tiếp trong quá trình review

Một vòng review tốt cần giữ thời gian phản hồi ngắn và nội dung trao đổi có thể hành động.

**Với người tạo PR:** Hãy giữ thay đổi vừa đủ nhỏ để người khác hiểu, giải thích lý do quyết định khó, gắn yêu cầu hoặc ví dụ tái hiện, mô tả kết quả kiểm thử. Khi nhận nhận xét, xác nhận đã hiểu vấn đề, sửa và trả lời bằng bằng chứng; nếu không đồng ý, nêu ràng buộc kỹ thuật hoặc yêu cầu cụ thể.

**Với người review:** Hãy đọc mục tiêu trước, đặt câu hỏi khi thiếu ngữ cảnh, phân biệt lỗi bắt buộc với sở thích cá nhân, và công nhận phần đã được xử lý. Nếu phát hiện vấn đề ngoài phạm vi PR mà không cản trở việc hợp nhất, có thể đề xuất tạo công việc riêng với người phụ trách.

**Với người điều phối:** Hãy xác định người review có đủ ngữ cảnh, đảm bảo thay đổi ở giao diện chung được các nhóm liên quan xem xét, và có tiêu chí rõ để đóng các nhận xét. Khi có bất đồng kéo dài về nghiệp vụ hoặc kiến trúc, đưa quyết định về đúng người chịu trách nhiệm.

Một trao đổi ngắn, hiệu quả thường theo mẫu:

```text
Quan sát: Đơn pending vẫn đi qua nhánh cộng tiền.
Tác động: Báo cáo doanh thu cao hơn giá trị đã thanh toán.
Bằng chứng: Với 1 đơn pending 99.00, tổng tăng thêm 99.00.
Đề nghị: Chỉ tính status == "paid" và thêm test tương ứng.
Trạng thái: Blocking đến khi hợp đồng và kiểm thử được đáp ứng.
```

Thông tin này đủ để tác giả hiểu, thực hiện và chứng minh đã giải quyết.

## 6. Kiểm chứng thay đổi theo mức rủi ro

Không phải thay đổi nào cũng cần cùng một mức kiểm thử. Sửa tên biến nội bộ khác với sửa phép tính tiền, quy tắc phân quyền hoặc giao diện cơ sở dữ liệu.

| Loại thay đổi | Kiểm chứng phù hợp |
| --- | --- |
| Chỉnh cách tổ chức mã nhưng giữ hành vi | Kiểm thử hành vi hiện có, kiểm tra các nơi gọi |
| Sửa thuật toán hoặc điều kiện nghiệp vụ | Kiểm thử đầu vào điển hình, biên và tái hiện lỗi cũ |
| Đổi cấu trúc dữ liệu hoặc API | Kiểm thử tương thích giữa bên cung cấp và bên sử dụng, định dạng lỗi |
| Truy cập dữ liệu, quyền hạn, thông tin nhạy cảm | Kiểm thử quyền truy cập, dữ liệu không hợp lệ, đường lỗi và log |
| Xử lý bất đồng bộ hoặc nhiều tiến trình | Kiểm thử lặp lại, xung đột cập nhật, tính lặp an toàn và thứ tự xử lý |
| Thay đổi hiệu năng | Đo trước/sau bằng khối lượng dữ liệu đại diện, theo dõi bộ nhớ và thời gian |

**CI** (continuous integration) là cơ chế chạy tự động các bước như xây dựng chương trình, kiểm thử, lint và kiểm tra bảo mật theo cấu hình. CI có thể phát hiện nhiều lỗi sớm nhưng không thay thế việc hiểu yêu cầu và review. Một bộ kiểm thử xanh chỉ nói rằng *các phép kiểm đã chạy* đều đạt, không khẳng định tất cả tình huống đều đúng.

Một quy trình hoàn thành review nên có: yêu cầu được đối chiếu; các vấn đề blocking đã đóng; các kiểm tra cần thiết đạt; thay đổi giao diện được thông báo; phương án theo dõi/khôi phục được tính đến nếu thay đổi có rủi ro lớn.

## 7. Các sai lầm thường gặp và cách tránh

| Sai lầm | Vì sao gây hại | Thói quen thay thế |
| --- | --- | --- |
| Đọc mọi tệp từ đầu mà không có câu hỏi | Tốn thời gian, dễ mất trọng tâm | Bắt đầu từ điểm vào và giả thuyết kiểm chứng |
| Tin tên hàm hoặc bình luận hơn hành vi | Ý định và hiện thực có thể lệch nhau | Truy vết điều kiện, dữ liệu và kiểm thử |
| Chỉ xem diff, bỏ qua các nơi gọi | Bỏ sót tác động liên thành phần | Xem hợp đồng và đường phụ thuộc |
| Chỉ nhận xét định dạng, bỏ sót lỗi logic | Đánh giá sai mức rủi ro | Ưu tiên đúng đắn, bảo mật, dữ liệu, kiểm thử |
| Nhận xét chung chung hoặc mang tính cá nhân | Khó thực hiện, dễ gây tranh cãi | Gắn vị trí, bằng chứng, hậu quả và đề nghị |
| Merge ngay khi CI xanh | CI có thể thiếu trường hợp quan trọng | Kết hợp kiểm thử tự động, review và tiêu chí chấp nhận |
| Sửa xung đột bằng cách chọn một phía | Có thể mất tính năng hoặc làm sai hợp đồng | Hiểu ý định hai phía, xác minh tích hợp |
| Gộp nhiều công việc không liên quan trong một PR | Khó review, khó tìm nguyên nhân hồi quy | Chia thay đổi thành các bước có phạm vi rõ |

## 8. Bài tập thực hành

Hãy thực hiện tình huống sau trên giấy hoặc một dự án thử nghiệm:

**Bối cảnh:** Hàm `total_revenue` ở ví dụ đầu đang được dùng cho báo cáo cuối ngày. Một thành viên thêm trạng thái `refunded` vào dữ liệu đơn hàng. Một thành viên khác đang chỉnh cách hiển thị tổng tiền trên giao diện.

1. Viết hợp đồng mới: đơn `refunded` cần bị loại hoàn toàn hay trừ giá trị hoàn? Hoàn một phần được biểu diễn thế nào? Ghi rõ điều chưa được quyết định.
2. Dựng một bảng tối thiểu gồm các ca `paid`, `pending`, `cancelled`, `refunded`, số lượng âm và giá trị cần làm tròn. Ghi đầu ra kỳ vọng theo hợp đồng đã chọn.
3. Viết hai nhận xét review: một **blocking** có ví dụ tái hiện, một **question** về nghiệp vụ chưa rõ.
4. Chỉ ra nơi giao diện có thể bị ảnh hưởng nếu kiểu trả về đổi thành `Decimal`; đề xuất kiểm thử tích hợp.
5. Mô tả thứ tự trao đổi và hợp nhất thay đổi để hai thành viên không dựa trên hai định dạng dữ liệu khác nhau.

**Tiêu chí tự kiểm:** Người khác có thể đọc hợp đồng, tái hiện lỗi, hiểu vì sao một nhận xét là bắt buộc và xác định các thành phần cần kiểm thử trước khi merge. Nếu còn một quy tắc kinh doanh chưa có câu trả lời, hãy ghi rõ câu hỏi và người cần quyết định thay vì tự suy diễn.

## 9. Ghi nhớ khi làm việc với mã của người khác

Khi nhận một đoạn mã lạ, hãy bắt đầu bằng một câu hỏi và chứng cứ, rồi lần theo dữ liệu, điều kiện và tác dụng phụ. Khi review, tập trung vào việc thay đổi có đáp ứng hợp đồng và không làm hỏng những phần đang phụ thuộc vào nó; diễn đạt nhận xét bằng ví dụ và mức độ ưu tiên. Khi phối hợp, duy trì giao diện thống nhất, thay đổi nhỏ có thể kiểm chứng, và chỉ hợp nhất sau khi những vấn đề quan trọng đã được giải quyết.

Ba kỹ năng này bổ trợ nhau: **đọc mã** tạo hiểu biết, **review** biến hiểu biết thành phản hồi kiểm chứng được, còn **phối hợp thay đổi** giúp cả nhóm đưa giải pháp vào hệ thống một cách nhất quán.
