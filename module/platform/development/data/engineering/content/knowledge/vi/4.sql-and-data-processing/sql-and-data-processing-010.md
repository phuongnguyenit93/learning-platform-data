# Tách logic nghiệp vụ khỏi mã kết nối và thao tác hạ tầng

Một pipeline dữ liệu thường phải kết nối nguồn, đọc dữ liệu, chuẩn hóa, tính chỉ số, ghi kết quả và cập nhật trạng thái vận hành. Nếu tất cả nằm trong một đoạn mã, sửa cách kết nối có thể vô tình thay đổi công thức; kiểm tra quy tắc nghiệp vụ lại đòi tài khoản truy cập hệ thống thật.

Tách trách nhiệm giúp người đọc nhận ra **dữ liệu được tính như thế nào** và **dữ liệu được vận chuyển, thực thi, công bố ra sao**. Mục tiêu là tạo những ranh giới đủ rõ để thay đổi và kiểm tra, phù hợp với độ lớn của pipeline. Không cần dựng một bộ khung nhiều tầng cho mọi truy vấn đơn giản.

Trong chương SQL và xử lý dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân loại logic nghiệp vụ, kết nối, điều phối và thao tác hạ tầng.
- Thiết kế đầu vào, đầu ra của bước biến đổi có thể kiểm chứng.
- Tổ chức SQL và mã xử lý để tránh phụ thuộc ẩn vào môi trường.
- Hiểu ranh giới giữa tái sử dụng logic và khác biệt bộ máy thực thi.
- Thiết kế ghi, retry và checkpoint mà không che mất tác động dữ liệu.
- Áp dụng cách tách phù hợp với dbt, Spark và quy trình DataOps.

## 1. Nhận diện các loại trách nhiệm

| Loại trách nhiệm | Ví dụ | Câu hỏi chính |
| --- | --- | --- |
| Nghiệp vụ và ngữ nghĩa | Chọn đơn đủ điều kiện, tính giá trị theo ngày, áp dụng đơn vị | Kết quả có nghĩa gì và được tính theo quy tắc nào? |
| Kết nối và biểu diễn | Mở kết nối, phân trang API, đọc tệp, giải mã kiểu | Lấy hoặc ghi dữ liệu bằng giao diện nào? |
| Điều phối ứng dụng | Chọn phạm vi chạy, gọi đọc-biến đổi-kiểm tra-công bố | Những bước nào diễn ra và theo điều kiện nào? |
| Hạ tầng | Cấp tài nguyên, cấu hình môi trường, bí mật, mạng | Mã chạy ở đâu và có năng lực gì? |
| Vận hành | Retry, giám sát, lần chạy, checkpoint, khôi phục | Khi lỗi thì tiếp tục hoặc phục hồi thế nào? |

Một thao tác có thể chứa cả phần kỹ thuật và ngữ nghĩa. Ví dụ, đọc timestamp là chuyển biểu diễn; xác định ngày nghiệp vụ theo múi giờ nào là quyết định ngữ nghĩa. Chuyển số từ chuỗi sang kiểu số là kỹ thuật, còn biết nguồn dùng VND hay nghìn VND là một phần hợp đồng dữ liệu.

Không nên gom mọi phép chuyển kiểu vào một vùng mang tên “hạ tầng” rồi làm mất dấu những quy tắc có ảnh hưởng đến số liệu.

## 2. Vấn đề của một pipeline trộn mọi thứ

Xét một luồng khái niệm:

```text
Mở kết nối bằng thông tin ghi trong mã
    -> Đọc dữ liệu với điều kiện ngày phụ thuộc giờ máy chạy
    -> Trong vòng lặp, bỏ đơn hủy và nhân số tiền theo một hệ số
    -> Gửi từng dòng vào đích
    -> Khi có lỗi, bắt mọi ngoại lệ và thử lại toàn bộ
    -> Ghi checkpoint
```

Các câu hỏi khó trả lời gồm:

- Hệ số nhân là đổi đơn vị, quy đổi tiền tệ hay sửa dữ liệu nguồn?
- Thử lại có ghi trùng những dòng đã thành công không?
- Ngày chạy lại tuần trước có lấy cùng phạm vi như lần đầu không?
- Có thể kiểm tra cách loại đơn hủy mà không kết nối nguồn không?
- Checkpoint đại diện cho đã đọc, đã ghi hay đã công bố?
- Thông tin xác thực có bị đưa vào log hoặc kho mã không?

Ngay cả khi công việc nhỏ, tách phần biến đổi thành một truy vấn hoặc hàm rõ đầu vào-đầu ra đã giúp giải quyết nhiều vấn đề. Chỉ thêm lớp trừu tượng khi nó làm rõ một ranh giới hoặc một nhu cầu thay đổi thực tế.

## 3. Một cấu trúc trách nhiệm đơn giản

Có thể hình dung một pipeline như sau:

```mermaid
flowchart LR
    A[Đặc tả lần chạy: phạm vi, mốc dữ liệu, phiên bản quy tắc] --> B[Điều phối]
    B --> C[Adapter đọc nguồn]
    C --> D[Đầu vào theo hợp đồng]
    D --> E[Biến đổi nghiệp vụ]
    E --> F[Kiểm tra kết quả]
    F --> G[Adapter ghi và công bố]
    G --> H[Trạng thái lần chạy và tiến độ]
    I[Môi trường, quyền, bí mật, tài nguyên] -.-> C
    I -.-> G
    I -.-> B
```

Các ranh giới quan trọng:

- Biến đổi dựa trên dữ liệu và tham số được cung cấp rõ ràng.
- Adapter chịu trách nhiệm về cách giao tiếp với một công nghệ hoặc hệ thống.
- Điều phối quyết định phạm vi, thứ tự và điều kiện chuyển bước.
- Cơ chế ghi quyết định cách tạo đầu ra bền vững, xử lý ghi lại và công bố.
- Môi trường cung cấp thông tin kết nối và tài nguyên phù hợp.

Những phần này có thể nằm trong cùng một chương trình nhỏ nhưng được tổ chức thành các hàm hoặc mô-đun riêng. Không bắt buộc mỗi ô trở thành dịch vụ mạng.

## 4. Thiết kế hợp đồng cho bước biến đổi

Một bước biến đổi nên mô tả được:

1. Grain, khóa và lược đồ đầu vào.
2. Đơn vị, múi giờ và ngữ nghĩa giá trị thiếu.
3. Trạng thái đầu vào: lịch sử, thay đổi tăng dần hay trạng thái hiện hành.
4. Quy tắc và tham số có ảnh hưởng tới kết quả.
5. Grain, trường và điều kiện chất lượng của đầu ra.
6. Hành vi khi dữ liệu vi phạm hợp đồng.

Ví dụ, hàm tính tổng đơn theo ngày có thể nhận bảng **một dòng mỗi đơn hiện hành tại mốc chốt**. Nó không nhận những lần thay đổi thô rồi tự đoán đâu là trạng thái mới nhất.

Bước dựng trạng thái hiện hành có thể là một biến đổi riêng, chịu trách nhiệm về phiên bản, gửi lại, xóa và trạng thái nền. Cách chia này giúp mỗi quy tắc có vị trí cùng kiểm tra rõ ràng.

### 4.1. Biến đổi thuần và phụ thuộc rõ ràng

Một hàm biến đổi thuần nhận dữ liệu cùng tham số và trả kết quả, không tự mở kết nối, ghi đích hoặc đọc đồng hồ hiện tại. Với cùng đầu vào và quy tắc, kết quả theo hợp đồng có thể được kiểm chứng lại.

Không phải mọi biến đổi dữ liệu lớn đều được triển khai thành hàm thuần trên bộ nhớ. SQL và các phép biến đổi phân tán vẫn có I/O do bộ máy thực hiện. Nguyên tắc cần giữ là phần định nghĩa tính toán không bị trộn với cách cấp kết nối, cấp tài nguyên và thực hiện tác dụng ghi ngoài ý muốn.

Các giá trị như ngày nghiệp vụ, mốc chốt, tỷ giá hoặc phiên bản danh mục nên đi vào qua tham số hoặc dữ liệu có phiên bản cần thiết. Không nên gọi “ngày hôm nay” hoặc “danh mục mới nhất” ở nhiều điểm mà không thể xác định lại khi chạy quá khứ.

## 5. Ví dụ: tính giá trị đơn hiện đang thanh toán

Tình huống sau là giả định học tập. Quy tắc sản phẩm đã được thống nhất:

- Một dòng đầu vào là trạng thái hiện hành của một đơn tại mốc chốt được cung cấp.
- `order_id` bắt buộc và duy nhất trong phạm vi đầu vào.
- `order_business_date` đã được xác định theo múi giờ nghiệp vụ.
- `amount_vnd` là số tiền đã biết, không âm, kiểu số chính xác; ví dụ không có hoàn tiền.
- Trạng thái cho phép là `CREATED`, `PAID` hoặc `CANCELLED`.
- Chỉ đơn `PAID` đóng góp vào chỉ số.
- Đầu ra có một dòng mỗi ngày có ít nhất một đơn `PAID` trong phạm vi.

Đây là chỉ số giá trị đơn theo quy tắc đã nêu, không tự được xem là định nghĩa doanh thu kế toán. Một sản phẩm khác có thể dùng trạng thái, đơn vị hoặc chính sách tiền thiếu khác.

### 5.1. Biến đổi bằng SQL

Giả sử quan hệ logic `input_current_orders` đã đáp ứng hợp đồng trên:

```sql
SELECT
    order_business_date,
    COUNT(*) AS paid_order_count,
    SUM(amount_vnd) AS paid_order_value_vnd
FROM input_current_orders
WHERE status = 'PAID'
GROUP BY order_business_date;
```

Truy vấn thể hiện công thức mà không chứa mật khẩu, tên máy chủ, cấp cụm tính toán hoặc thao tác công bố kết quả. Một lớp thực thi cung cấp quan hệ đầu vào phù hợp môi trường và phạm vi chạy.

Kiểm tra đầu vào cần diễn ra theo thiết kế; truy vấn `SUM` tự bỏ qua số tiền `NULL` không có nghĩa hợp đồng đã được đáp ứng. Nếu bỏ bước kiểm tra, pipeline có thể trả tổng một phần mà không báo lỗi.

### 5.2. Không thay đổi ngầm tập đầu vào

Nếu connector chỉ đọc các bản ghi thay đổi hôm nay, nó không thể đặt tên đầu ra là `input_current_orders` rồi xem như toàn bộ đơn hiện hành. Phải có bước kết hợp với trạng thái nền và diễn giải thay đổi trước khi dùng công thức trên.

Tương tự, nếu phạm vi chạy là các ngày nghiệp vụ bị ảnh hưởng, adapter phải cung cấp đủ các đơn cần tính lại cho những ngày đó. Chỉ cộng thêm tiền của bản ghi mới sẽ không xử lý đúng đơn bị hủy hoặc thay đổi số tiền.

## 6. Ví dụ hàm nghiệp vụ độc lập với kết nối

Đoạn Python sau minh họa cùng quy tắc trên một tập nhỏ. Nó dùng thư viện chuẩn, không mở kết nối và không phải cách đề xuất đưa một bảng lớn về bộ nhớ của tiến trình điều phối.

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable


@dataclass(frozen=True)
class CurrentOrder:
    order_id: str
    order_business_date: date
    status: str
    amount_vnd: Decimal


@dataclass(frozen=True)
class DailyMetric:
    order_business_date: date
    paid_order_count: int
    paid_order_value_vnd: Decimal


class DataContractError(ValueError):
    pass


def build_daily_metrics(
    orders: Iterable[CurrentOrder],
) -> tuple[DailyMetric, ...]:
    allowed_statuses = {'CREATED', 'PAID', 'CANCELLED'}
    seen_order_ids: set[str] = set()
    counts: dict[date, int] = {}
    totals: dict[date, Decimal] = {}

    for order in orders:
        if not order.order_id or order.order_id in seen_order_ids:
            raise DataContractError('Missing or duplicate order_id')
        seen_order_ids.add(order.order_id)

        if order.status not in allowed_statuses:
            raise DataContractError('Unsupported order status')
        if not isinstance(order.amount_vnd, Decimal):
            raise DataContractError('Expected Decimal amount in VND')
        if not order.amount_vnd.is_finite() or order.amount_vnd < 0:
            raise DataContractError('Invalid amount')

        if order.status != 'PAID':
            continue

        day = order.order_business_date
        counts[day] = counts.get(day, 0) + 1
        totals[day] = totals.get(day, Decimal('0')) + order.amount_vnd

    return tuple(
        DailyMetric(day, counts[day], totals[day])
        for day in sorted(totals)
    )
```

Kiểu và cấu trúc ngày phải được kiểm tra khi tạo `CurrentOrder` theo hợp đồng đầu vào; khai báo kiểu Python không tự xác thực mọi giá trị lúc chạy. Ví dụ chỉ nêu các kiểm tra liên quan trực tiếp đến công thức và tính duy nhất.

Các điểm tách trách nhiệm:

- Không lấy URL, tên bảng hoặc thông tin xác thực từ bên trong hàm.
- Không đọc thời gian hệ thống để tự chọn ngày.
- Không tự sửa số tiền thiếu thành 0.
- Không xử lý retry hay cập nhật checkpoint.
- Không sửa đầu vào rồi ghi ngược vào nguồn.
- Trả kết quả để lớp gọi quyết định cách kiểm tra và công bố.

### 6.1. Dữ liệu đối chiếu

Tại một mốc chốt giả định, tập đầu vào của ngày 20/10/2026 gồm:

| order_id | status | amount_vnd |
| --- | --- | ---: |
| O01 | PAID | 100 |
| O02 | CANCELLED | 70 |
| O03 | PAID | 50 |
| O04 | CREATED | 20 |

Kết quả mong đợi là hai đơn và `100 + 50 = 150 VND`. Nếu O01 xuất hiện hai lần, hàm báo vi phạm grain thay vì tự đoán nên giữ bản nào.

Nếu một ví dụ khác có toàn bộ đơn không phải `PAID`, hàm trả tập kết quả rỗng theo hợp đồng. Điều này có hệ quả quan trọng với cách ghi: sản phẩm cũ trong phạm vi chạy vẫn cần được thay thế hoặc xóa đúng quy tắc, không phải giữ nguyên vì không có dòng mới.

## 7. Adapter chịu trách nhiệm về giao tiếp và biểu diễn

Adapter là phần chuyển giữa một giao diện cụ thể và hợp đồng mà pipeline dùng. Nó có thể là vài hàm, một lớp hoặc một mô-đun tùy độ phức tạp.

### 7.1. Adapter đọc

Những công việc thường thuộc adapter đọc:

- Nhận kết nối đã được cấu hình theo cơ chế môi trường.
- Gửi truy vấn hoặc gọi API với tham số phù hợp.
- Xử lý phân trang, đọc tệp và biểu diễn dữ liệu.
- Chuyển kiểu theo schema đã thống nhất, không làm mất độ chính xác tiền.
- Cung cấp dữ liệu cùng metadata cần thiết cho kiểm tra.
- Phân loại lỗi truy cập, lỗi định dạng và dữ liệu vi phạm hợp đồng.

Một connector không nên tự cộng tiền, lọc trạng thái kinh doanh hoặc đổi đơn vị theo một hệ số không được ghi lại. Nếu chuyển đơn vị là cần thiết ở ranh giới nguồn, hãy hiện thực hóa thành bước chuẩn hóa có tên, hợp đồng và kiểm tra rõ ràng.

Với SQL, giá trị điều kiện cần dùng cơ chế tham số hóa của driver hoặc nền tảng. Tên bảng và cột thường không được truyền như tham số giá trị; nếu cần thay theo môi trường, phải dùng ánh xạ đã kiểm soát hoặc cơ chế template an toàn, không nối tùy ý chuỗi đầu vào.

### 7.2. Adapter ghi

Adapter ghi cần có hợp đồng về tác dụng:

- Ghi thêm, cập nhật theo khóa hay thay thế một phạm vi?
- Phạm vi nào bị tác động kể cả khi kết quả mới rỗng?
- Khi ghi một phần thất bại, trạng thái nào còn nhìn thấy được?
- Thực hiện lại cùng yêu cầu có tạo trùng không?
- Khi nào đầu ra được coi là đã công bố?
- Trả lại mã hoặc metadata nào để theo dõi lần công bố?

Không nên thiết kế một hàm tên `save(data)` mà không rõ nó append hay replace. Đối với dữ liệu tài liệu hóa theo grain và phạm vi, tên như `publish_replacement(scope, rows)` có thể diễn đạt tác dụng rõ hơn, miễn là cơ chế thực tế thực hiện được hợp đồng đó.

## 8. Lớp điều phối nhận đặc tả lần chạy rõ ràng

Lớp điều phối chọn phạm vi, gọi các trách nhiệm theo thứ tự và xử lý trạng thái vận hành. Một đặc tả lần chạy có thể gồm:

```text
run_id                 định danh lần thực hiện
business_date_start    ngày nghiệp vụ đầu tiên, bao gồm điểm đầu
business_date_end      ngày nghiệp vụ kết thúc, không bao gồm điểm cuối
source_cutoff          mốc nguồn hoặc thời điểm chốt theo hợp đồng
rule_version           phiên bản quy tắc cần thực hiện
publish_target         sản phẩm hoặc giao diện công bố được cho phép
```

Thông tin kết nối và bí mật không cần nằm trong đặc tả nghiệp vụ hoặc log của nó. Môi trường cung cấp chúng bằng cơ chế riêng.

Một luồng khái niệm:

```text
Xác minh đặc tả và quyền thực hiện
    -> Đọc đủ trạng thái đầu vào theo phạm vi và mốc
    -> Kiểm tra hợp đồng đầu vào
    -> Tính kết quả theo phiên bản quy tắc
    -> Kiểm tra đầu ra và đối soát
    -> Ghi, công bố theo phạm vi đã định
    -> Ghi nhận kết quả lần chạy
```

Phần tính toán không nên tự quyết định “nếu đang là Chủ nhật thì đọc thêm một nguồn khác” trừ khi đó là một quy tắc đã được biểu diễn rõ. Quy tắc lịch và phạm vi phải có nơi sở hữu, có tham số hoặc dữ liệu cần thiết và kiểm tra tương ứng.

### 8.1. Tách đọc không đồng nghĩa tải hết dữ liệu về điều phối

Với dữ liệu lớn, lớp điều phối nên yêu cầu bộ máy thực hiện biến đổi tại vị trí phù hợp. Adapter có thể cung cấp quan hệ, DataFrame hoặc tham chiếu snapshot thay vì danh sách mọi dòng.

Trong Spark, những thao tác kéo toàn bộ kết quả lớn về tiến trình điều khiển có thể tạo vấn đề tài nguyên. Trong kho dữ liệu, chuyển dữ liệu ra ứng dụng để tính một phép tổng hợp SQL đơn giản cũng có thể làm tăng vận chuyển và công việc vận hành.

Ranh giới trách nhiệm có thể giữ nguyên trong khi cách thực thi là SQL đẩy xuống bộ máy hoặc phép biến đổi phân tán.

## 9. Retry, giao dịch và checkpoint là trách nhiệm có ngữ nghĩa dữ liệu

### 9.1. Không bắt mọi lỗi rồi coi là dữ liệu rỗng

Ví dụ, lỗi mất kết nối không có nghĩa là nguồn không có đơn. Nếu adapter trả danh sách rỗng sau mọi ngoại lệ, bước ghi thay thế có thể xóa kết quả hợp lệ và báo thành công.

Cần phân biệt tối thiểu:

| Loại tình trạng | Phản ứng phù hợp tùy hợp đồng |
| --- | --- |
| Không có bản ghi nhưng truy vấn hoàn tất đúng | Trả tập rỗng kèm phạm vi và trạng thái phù hợp |
| Lỗi truy cập hoặc vận chuyển | Không coi là đầu vào hoàn tất; áp dụng retry khi phù hợp |
| Payload không đọc được | Ghi nhận lỗi định dạng hoặc cách ly có truy vết |
| Vi phạm khóa, đơn vị hoặc trạng thái | Xử lý như lỗi hợp đồng hoặc ngoại lệ được định nghĩa |
| Kiểm tra nghiệp vụ thất bại | Ngăn công bố như dữ liệu đạt yêu cầu hoặc đi theo quy tắc ngoại lệ |

Retry có thể phù hợp với một số lỗi tạm thời, nhưng không tự sửa một giá trị tiền không hợp lệ hay định nghĩa sai.

### 9.2. Ghi thành công một phần rồi retry

Nếu adapter đã append một số dòng trước khi lỗi, chạy lại có thể tạo trùng. Cần cơ chế phù hợp như khóa idempotency, cập nhật theo khóa và phiên bản, thay thế phạm vi hoặc công bố một phiên bản đã kiểm tra.

Khả năng thực hiện phụ thuộc đích ghi. Không nên che khác biệt giữa đích có giao dịch phù hợp và một tập tệp đang được cập nhật bằng cách đặt chúng sau cùng một tên hàm rồi hứa bảo đảm giống nhau mà chưa có cơ chế thực tế.

### 9.3. Checkpoint không chỉ là một giá trị kỹ thuật

Checkpoint biểu thị tiến độ nào phải được xác định rõ: nguồn đã đọc đến đâu, dữ liệu đã ghi bền vững đến đâu hay một sản phẩm đã xử lý đến đâu.

Nếu tiến checkpoint trước khi dữ liệu tương ứng được lưu theo thiết kế khôi phục, lỗi ghi có thể làm mất phần đã bỏ qua. Nếu ghi thành công nhưng checkpoint chưa tiến, lần sau có thể đọc lại; pipeline cần xử lý việc lặp đúng hợp đồng.

Cần phối hợp giữa nguồn, trạng thái và đích phù hợp cơ chế hệ thống. Một hàm điều phối gọi `write()` rồi `save_checkpoint()` không tự tạo ra giao dịch nguyên tử giữa hai hệ thống độc lập. Thiết kế phải mô tả tình huống lỗi giữa hai bước và cách tiếp tục.

## 10. Phân biệt cấu hình môi trường và quy tắc nghiệp vụ

| Loại thông tin | Ví dụ | Cách quản lý cần xem xét |
| --- | --- | --- |
| Môi trường và kết nối | Tên endpoint, catalog, môi trường đích | Cấu hình triển khai theo môi trường |
| Bí mật | Mật khẩu, token, khóa truy cập | Cơ chế quản lý bí mật và quyền phù hợp |
| Vận hành | Mức retry, thời gian chờ, tài nguyên | Cấu hình vận hành có phiên bản khi cần |
| Quy tắc nghiệp vụ | Trạng thái được tính, ngày nghiệp vụ, chính sách hủy | Mã hoặc dữ liệu quy tắc được quản lý và chấp nhận |
| Dữ liệu tham chiếu | Tỷ giá, danh mục, ánh xạ có hiệu lực | Tập dữ liệu có định nghĩa, thời gian và nguồn gốc |

Đưa công thức vào biến môi trường không khiến nó trở thành một chi tiết hạ tầng. Nếu biến đó thay đổi số liệu, cần kiểm soát thay đổi và truy vết như một phần logic.

Tương tự, một cờ bật/tắt nhánh xử lý có thể làm thay đổi hợp đồng sản phẩm. Phải biết ai được thay đổi, phạm vi áp dụng và cách xác định giá trị được dùng trong một lần chạy quá khứ.

### 10.1. Tránh phụ thuộc ẩn

Những phụ thuộc ẩn thường gặp gồm:

- Đọc ngày hiện tại trong nhiều mô-đun khác nhau.
- Dùng múi giờ mặc định của máy chạy.
- Lấy tỷ giá “mới nhất” trong lúc tính lại lịch sử.
- Dựa vào thứ tự dòng không được bảo đảm.
- Dùng cấu hình toàn cục có thể bị thay đổi giữa lần chạy.
- Đọc một tệp ánh xạ thủ công mà không ghi phiên bản.

Hãy chuyển những yếu tố ảnh hưởng kết quả thành tham số, dữ liệu hoặc phiên bản có thể xác định lại. Mức lưu giữ phụ thuộc cần phù hợp cam kết tính lại hoặc tái hiện của sản phẩm.

## 11. Tổ chức SQL và mã theo mức phức tạp phù hợp

Một cấu trúc minh họa cho dự án có thể là:

```text
project/
  transforms/
    daily_paid_orders.sql
    current_order_rules.py
  adapters/
    source_orders.py
    target_metrics.py
  jobs/
    publish_daily_orders.py
  contracts/
    orders_contract.yml
  checks/
    accepted_business_examples.md
  deployment/
    environment_configuration...
```

Đây là ví dụ tổ chức, không phải danh sách tệp bắt buộc. Một dự án SQL nhỏ có thể chỉ cần mô hình, kiểm tra và cấu hình nguồn tách rõ; một nền tảng có nhiều nguồn và đích có thể cần giao diện phong phú hơn.

Tránh một thư mục `utils` chứa cả công thức, mở kết nối, cấp quyền và gửi cảnh báo. Tên mô-đun nên thể hiện trách nhiệm để người sửa biết ảnh hưởng của thay đổi.

### 11.1. Đừng tạo giao diện chung che mất khác biệt quan trọng

Một giao diện tốt giới hạn phụ thuộc nhưng vẫn thể hiện khả năng có liên quan: đọc snapshot nào, có hỗ trợ xóa hay không, kiểu ghi nào được bảo đảm.

Nếu hai nguồn khác nhau về ý nghĩa sự kiện, không nên ép chúng thành cùng cấu trúc bằng cách bỏ trường cần thiết. Nếu hai đích khác nhau về cập nhật đồng thời, cần công khai giới hạn hoặc dùng adapter có cơ chế bổ sung được kiểm chứng.

Tách trách nhiệm không đồng nghĩa làm mọi công nghệ trông giống hệt nhau.

## 12. Áp dụng trong dbt và Spark

### 12.1. Với dbt

Trong môi trường được hỗ trợ, có thể tách phần cấu hình nguồn và kết nối khỏi mô hình biến đổi, dùng các quan hệ logic để biểu diễn nguồn cùng phụ thuộc. Các mô hình chuẩn hóa, nghiệp vụ và phục vụ có trách nhiệm riêng; kiểm tra và tài liệu được đặt cạnh những hợp đồng tương ứng.

Cần nhớ rằng loại lưu kết quả, phạm vi tăng dần và cơ chế cập nhật không chỉ là hình thức triển khai. Chúng quyết định cách dữ liệu cũ được thay thế, cách xóa được phản ánh và liệu chạy lại có đúng hay không. Phải thiết kế chúng cùng hợp đồng mô hình, không coi là cấu hình có thể đổi tùy ý mà không kiểm tra.

SQL được biên dịch và thực thi bởi nền tảng có thể có khác biệt về kiểu, `NULL`, timestamp hoặc các hàm. Đưa logic vào mô hình không tự bảo đảm tính tương đương khi đổi bộ máy.

### 12.2. Với Spark

Có thể tổ chức những hàm nhận DataFrame cùng tham số và trả DataFrame, giữ thao tác đọc, ghi và cấu hình phiên ở ranh giới phù hợp. Phần biến đổi diễn đạt công thức và grain; lớp điều phối quyết định đầu vào, hành động thực thi và công bố.

Tuy nhiên, DataFrame có schema không đồng nghĩa dữ liệu đã đáp ứng hợp đồng nghiệp vụ. Cần kiểm tra khóa, đơn vị, phiên bản và độ đầy đủ theo nhu cầu. Với thực thi trì hoãn, lỗi có thể xuất hiện khi một hành động thực sự chạy; cơ chế quan sát và phân loại lỗi phải xét toàn bộ lần thực hiện.

Cấu hình phân vùng, trạng thái và ghi có thể ảnh hưởng tài nguyên hoặc ngữ nghĩa kết quả. Chúng nên được quản lý bởi trách nhiệm phù hợp và không bị giấu trong một hàm tính chỉ số khó tìm.

## 13. Kiểm tra theo từng ranh giới

| Loại kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Quy tắc nghiệp vụ | Với đầu vào đã xác định, kết quả có đúng không? | Đơn hủy bị loại; ngày và tiền đúng; trạng thái thiếu có phản ứng đã định |
| Hợp đồng adapter | Dữ liệu đi qua giao diện có giữ đúng nghĩa không? | Decimal không thành số gần đúng; timestamp và đơn vị được diễn giải đúng |
| Tích hợp | Các bước có phối hợp đúng không? | Phạm vi đọc khớp phạm vi thay thế, quyền đủ, công bố có thể truy vấn |
| Phục hồi | Lỗi giữa chừng có được xử lý an toàn không? | Ghi thành công rồi mất xác nhận; retry không cộng trùng |
| Hiệu năng và vận hành | Có đáp ứng tải và khả năng hỗ trợ không? | Không kéo bảng lớn về điều phối, có quan sát và runbook phù hợp |

Bộ dữ liệu nhỏ có thể chứa một đơn `PAID`, một đơn hủy, một ngày không có đơn đủ điều kiện, tiền thiếu và khóa trùng. Mục đích là kiểm tra quyết định nghiệp vụ cùng ranh giới tác dụng, không chỉ xác nhận các hàm được gọi đúng thứ tự như mã đã viết.

Không nhất thiết có cùng số kiểm tra cho mọi adapter hoặc mô hình. Ưu tiên những khác biệt có thể làm sai kết quả, mất dữ liệu hoặc gây hành vi vận hành không thể chấp nhận.

## 14. Chuyển một pipeline hiện có sang cấu trúc rõ hơn

Một trình tự thực tế:

1. Ghi lại grain, quy tắc và tác dụng hiện tại, phân biệt hành vi đúng với lỗi đã biết.
2. Chọn những ví dụ nghiệp vụ đại diện và kết quả được chấp nhận.
3. Tách công thức thành truy vấn hoặc hàm có đầu vào-đầu ra rõ ràng.
4. Đưa thông tin kết nối, bí mật và thao tác mở-đóng tài nguyên về adapter hoặc môi trường.
5. Đưa phạm vi, mốc chốt và phiên bản quy tắc vào đặc tả lần chạy.
6. Làm rõ kiểu ghi, tập rỗng, retry, checkpoint và trạng thái công bố.
7. Đối soát đầu ra cũ-mới trong cùng điều kiện; phân biệt phần khác do sửa lỗi được chấp nhận.
8. Triển khai với quan sát, hướng dẫn vận hành và kế hoạch xử lý khi không đạt.

Nếu chỉ đổi cấu trúc, cần kiểm tra bảo toàn hành vi đúng. Nếu đồng thời sửa công thức, nên mô tả rõ phần thay đổi ngữ nghĩa và có tiêu chí riêng để người xem xét hiểu kết quả mong muốn.

DataOps giúp quản lý phiên bản mã, cấu hình và hợp đồng; triển khai có kiểm tra; ghi nhận lần chạy; quan sát sau thay đổi. Lineage cùng metadata giúp biết phần logic được tách đang phục vụ những sản phẩm nào và người dùng nào bị ảnh hưởng khi quy tắc đổi.

## 15. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Hàm tính chỉ số tự mở kết nối | Khó kiểm tra và khó thay môi trường | Nhận dữ liệu hoặc quan hệ qua giao diện rõ |
| Connector tự điền số tiền thiếu bằng 0 | Che mất giả định nghiệp vụ | Chuẩn hóa và xử lý thiếu bằng quy tắc được công bố |
| Gọi giờ hiện tại ở nhiều nơi | Chạy lại có phạm vi hoặc kết quả khác | Truyền mốc và quy ước thời gian rõ ràng |
| Mọi ngoại lệ đều trả tập rỗng | Dữ liệu thiếu bị coi là hợp lệ | Phân biệt không có dữ liệu với đọc thất bại |
| Retry luôn append lại | Tạo trùng sau lỗi một phần | Thiết kế tác dụng idempotent theo khả năng đích |
| Không ghi gì khi kết quả rỗng | Giữ lại số liệu cũ đã không còn đúng | Phạm vi thay thế độc lập với số dòng đầu ra |
| Tưởng gọi ghi rồi checkpoint là nguyên tử | Có khoảng lỗi gây mất hoặc nhận lại | Mô tả giao thức cùng đường phục hồi thực tế |
| Đưa mọi logic về bộ nhớ ứng dụng | Tăng vận chuyển và có thể hết tài nguyên | Giữ ranh giới logic nhưng thực thi ở bộ máy phù hợp |
| Tạo quá nhiều tầng cho công việc đơn giản | Khó tìm quy tắc và tăng công việc bảo trì | Tách theo những trách nhiệm và thay đổi thực sự cần thiết |

## 16. Bài tập tự đánh giá

Một tác vụ hiện có tự đọc ngày hệ thống, kết nối nguồn, lọc đơn `PAID`, thay tiền thiếu bằng 0 và append tổng theo ngày vào đích. Khi lỗi, tác vụ thử lại toàn bộ. Nếu không đọc được nguồn, nó trả tập rỗng. Nếu kết quả rỗng, không ghi gì. Người dùng báo rằng chạy lại đôi khi tăng tổng, ngày đã hủy hết đơn vẫn còn số cũ và chưa thể xác định một lần chạy quá khứ đã dùng mốc nào.

Hãy thực hiện:

1. Phân loại các trách nhiệm đang bị trộn.
2. Viết hợp đồng đầu vào và đầu ra cho bước tính chỉ số.
3. Nêu những quy tắc cần chủ sở hữu xác nhận trước khi thay đổi.
4. Đề xuất đặc tả lần chạy và hợp đồng ghi.
5. Giải thích cách xử lý đầu vào rỗng hợp lệ khác với đọc nguồn thất bại.
6. Chọn ba tình huống kiểm tra có khả năng phát hiện các lỗi đã nêu.

**Gợi ý tự đối chiếu:** cần tách kết nối và chuyển biểu diễn khỏi định nghĩa trạng thái, tiền thiếu và ngày nghiệp vụ; đưa phạm vi cùng mốc chốt vào dữ liệu đầu vào của lần chạy. Hợp đồng ghi phải nói rõ thay thế phạm vi hay cập nhật theo khóa và xử lý được kết quả rỗng. Append lại không có nhận diện phiên bản dễ làm tăng tổng; bỏ qua phạm vi khi rỗng có thể giữ dữ liệu cũ. Lỗi đọc không được giả làm một tập đã đọc thành công nhưng không có dòng. Các tình huống nên bao gồm chạy lại sau ghi một phần, toàn bộ đơn trong ngày chuyển sang hủy và nguồn không khả dụng; kết quả mong đợi phải gắn với quy tắc đã được chấp nhận, không tự coi tiền thiếu là 0.
