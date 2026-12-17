# Lựa chọn Streamlit hoặc Gradio và tái sử dụng lớp nghiệp vụ độc lập với giao diện

> **Trọng tâm bài học:** Chọn Streamlit cho luồng khám phá dữ liệu hoặc Gradio cho luồng đầu vào/đầu ra dựa trên thao tác chính của người dùng, rồi gắn giao diện vào cùng một nghiệp vụ báo cáo CSV. **Nguyên tắc cốt lõi:** Kiểm tra dữ liệu và tính doanh thu trong mô-đun Python không phụ thuộc widget, để cùng quy tắc được kiểm thử và tái sử dụng từ giao diện, CLI hoặc API.

## Mục tiêu học tập

- Phân biệt luồng chạy lại của Streamlit với luồng callback của Gradio để chọn cách dựng giao diện phù hợp.
- Thiết kế hợp đồng `ReportRequest`/`Report` và ranh giới giữa giao diện, bộ chuyển đổi, nghiệp vụ.
- Xây dựng hai giao diện gọi chung một hàm báo cáo mà không sao chép công thức doanh thu.
- Kiểm chứng kết quả tính tay, khoảng ngày, lỗi CSV và báo cáo rỗng bằng kiểm thử không cần khởi động giao diện.
- Xử lý kết quả cũ, trạng thái theo phiên và tác dụng phụ khi ứng dụng được chạy lại hoặc phục vụ nhiều người dùng.

Một ứng dụng dữ liệu thường bắt đầu bằng một hàm Python hữu ích: đọc dữ liệu, tính chỉ số, dự đoán hoặc tạo báo cáo. Khi cần cho người khác sử dụng, ta phải bổ sung biểu mẫu, nút chạy, bảng kết quả và cách xử lý lỗi. Streamlit và Gradio giúp xây dựng phần giao diện này mà không phải tự viết toàn bộ ứng dụng phía trình duyệt.

Trong phạm vi xây dựng và phát hành ứng dụng Python, điều quan trọng không chỉ là tạo được một màn hình. Ta cần giữ quy tắc tính toán, kiểm tra dữ liệu và quyền truy cập đủ độc lập để sau này sử dụng lại từ công cụ dòng lệnh, API, tác vụ nền hoặc một giao diện khác. Nếu phép tính doanh thu chỉ tồn tại bên trong callback của nút bấm, việc chuyển giao diện sẽ trở thành viết lại ứng dụng.

Bài này dùng một bài toán xuyên suốt: tải CSV bán hàng, chọn khoảng ngày và tính doanh thu theo nhóm. Hai giao diện sẽ dùng chung một lớp nghiệp vụ, cùng quy tắc kiểm tra và cùng cấu trúc kết quả. Ví dụ chạy trên Python 3.10 trở lên; toàn bộ mã nghiệp vụ chỉ dùng thư viện chuẩn.

## 1. Chọn theo luồng sử dụng, không chỉ theo ảnh chụp giao diện

### Streamlit: người dùng khám phá một tập dữ liệu

Streamlit thường phù hợp khi màn hình giống một trang phân tích: người dùng điều chỉnh bộ lọc, xem chỉ số, đọc bảng, xem biểu đồ rồi tiếp tục thay đổi góc nhìn. Cách viết gần với một tập lệnh Python mô tả trang từ trên xuống dưới.

Ví dụ điển hình:

- Một nhóm vận hành tải dữ liệu và xem các chỉ số theo ngày, cửa hàng, loại sản phẩm.
- Một nhà phân tích cần trình bày bảng, giải thích và biểu đồ trên cùng một trang.
- Một công cụ nội bộ có nhiều bộ lọc và phần kết quả phụ thuộc lẫn nhau.

Điểm cần hiểu ngay là vòng chạy lại: tương tác với widget thông thường có thể khiến tập lệnh chạy lại từ đầu. Không nên đặt mọi truy vấn, lần gọi API trả phí hoặc thao tác ghi dữ liệu trực tiếp ở cấp đầu tập lệnh mà không có điều kiện rõ ràng.

### Gradio: người dùng đưa đầu vào và nhận đầu ra

Gradio thường phù hợp với một thao tác có hợp đồng vào/ra dễ mô tả: nhập văn bản để phân loại, tải ảnh để nhận kết quả, gửi âm thanh để phiên âm, hoặc tải CSV để nhận bảng tổng hợp. `Interface` thích hợp với hàm đơn giản; `Blocks` hỗ trợ bố cục và liên kết nhiều sự kiện linh hoạt hơn.

Ví dụ điển hình:

- Trình diễn một mô hình nhận dạng ảnh cho nhóm đánh giá.
- Một công cụ chuyển đổi nội dung có nút chạy, tiến độ và đầu ra cụ thể.
- Một luồng thử nghiệm cần ghép nhiều kiểu dữ liệu như tệp, văn bản, âm thanh.

Ở đây ta suy nghĩ theo sự kiện: nút nào gọi hàm nào, hàm nhận giá trị của những thành phần nào và trả kết quả cho thành phần nào. Không nên đưa đối tượng thành phần giao diện vào lớp tính toán chỉ vì callback có thể truy cập chúng.

### Bảng quyết định thực dụng

| Câu hỏi về ứng dụng | Nghiêng về Streamlit | Nghiêng về Gradio |
|---|---|---|
| Người dùng làm gì nhiều nhất? | Khám phá bảng, lọc, so sánh chỉ số | Gửi đầu vào và đánh giá kết quả của một thao tác |
| Bố cục chính là gì? | Trang phân tích với nhiều phần liên quan | Các khối đầu vào/đầu ra và luồng sự kiện |
| Đầu vào đa phương thức có quan trọng không? | Có thể làm, cần xem thành phần cụ thể | Thường thuận tiện cho mẫu thử văn bản, ảnh, âm thanh |
| Đội ngũ quen cách viết nào? | Tập lệnh dựng trang và trạng thái chạy lại | Hàm callback, sự kiện, hợp đồng đầu vào/đầu ra |
| Rủi ro cần xử lý sớm? | Chạy lại phép tính, trạng thái và cache | Hàng đợi, đồng thời, kết quả cũ và callback có tác dụng phụ |

Đây không phải ranh giới cứng: Gradio cũng hiển thị bảng, Streamlit cũng chạy mô hình. Với báo cáo CSV nhiều bộ lọc, có thể chọn Streamlit làm giao diện chính. Nếu trọng tâm là một nút “Phân tích tệp” hoặc trình diễn một mô hình, Gradio là lựa chọn hợp lý. Hãy làm thử luồng quan trọng nhất bằng dữ liệu đại diện thay vì quyết định chỉ từ số lượng widget.

Nếu sản phẩm đòi hỏi giao diện tùy biến sâu, quy trình phân quyền phức tạp, tích hợp nhiều hệ thống hoặc trải nghiệm công khai được thiết kế riêng, cần đánh giá thêm kiến trúc web chuyên dụng. Không có công cụ nào trong hai lựa chọn này tự thay thế việc thiết kế bảo mật, lưu trữ và vận hành.

## 2. Ranh giới giữa nghiệp vụ và giao diện

Kiến trúc tối thiểu nên có hướng phụ thuộc như sau:

```mermaid
flowchart TD
    S["Streamlit: UploadedFile và bộ lọc"] --> A["Bộ chuyển đổi: byte, mã hóa và ngày"]
    G["Gradio: byte và sự kiện click"] --> A
    A --> Q["ReportRequest"]
    Q --> B["build_report: kiểm tra toàn tệp rồi lọc và tổng hợp"]
    B --> R["Report: số dòng, sản phẩm và doanh thu"]
    R --> SU["Streamlit: metric và bảng"]
    R --> GU["Gradio: JSON và bảng"]
    A --> E["ValidationError"]
    B --> E
    E --> U["Giao diện báo lỗi và xóa kết quả cũ"]
```

Các trách nhiệm cần phân biệt:

| Lớp | Nên làm | Không nên làm |
|---|---|---|
| Giao diện | Thu thập đầu vào, gọi xử lý khi có sự kiện, hiển thị trạng thái và kết quả | Tự quyết định công thức doanh thu hoặc bỏ qua dòng sai |
| Bộ chuyển đổi | Đọc byte từ tệp, giải mã, chuyển chuỗi ngày thành `date` | Phụ thuộc vào widget của cả hai framework |
| Nghiệp vụ | Kiểm tra hợp đồng, lọc dữ liệu, áp dụng quy tắc, trả kết quả có cấu trúc | Gọi `st.error`, `gr.Warning`, đọc session hoặc khởi động máy chủ |
| Hạ tầng khi cần | Đọc cơ sở dữ liệu, lưu tệp, gọi dịch vụ ngoài | Che giấu việc ghi dữ liệu trong một hàm tưởng chỉ tính toán |

“Độc lập với giao diện” không có nghĩa là một hàm không được báo lỗi. Hàm nghiệp vụ có thể ném ngoại lệ riêng; giao diện quyết định biến ngoại lệ ấy thành thông báo nào. Cũng không có nghĩa là mọi ứng dụng phải chia thành hàng chục lớp. Với bài toán nhỏ, vài mô-đun có trách nhiệm rõ đã đủ.

Một dấu hiệu kiểm tra nhanh: có thể gọi lớp nghiệp vụ từ bài kiểm thử mà không phải khởi động trình duyệt, Streamlit hay Gradio không? Nếu chưa, ranh giới có thể đang bị đặt sai.

## 3. Định nghĩa hợp đồng dữ liệu trước khi dựng màn hình

CSV của ví dụ phải dùng UTF-8, có đúng bốn cột theo thứ tự:

```csv
date,category,quantity,unit_price_vnd
2025-01-02,Cà phê,2,45000
2025-01-10,Trà,3,30000
2025-02-03,Cà phê,1,50000
```

Quy ước nghiệp vụ:

- Mỗi dòng là một dòng bán hàng, không phải một hóa đơn riêng biệt. Vì không có mã hóa đơn, không được gọi số dòng là “số đơn hàng”.
- Ngày có dạng `YYYY-MM-DD`; khoảng lọc bao gồm cả ngày đầu và ngày cuối. Để trống một đầu thì không giới hạn phía đó.
- Số lượng là số nguyên dương. Đơn giá là số nguyên không âm, đơn vị đồng Việt Nam. Không chấp nhận dấu phân cách hàng nghìn, dấu thập phân hoặc ký hiệu tiền tệ trong ô số.
- Doanh thu một dòng bằng `quantity * unit_price_vnd`. Đây là doanh thu theo dữ liệu đầu vào, chưa xử lý thuế, giảm giá hoặc hoàn tiền.
- Nhóm được bỏ khoảng trắng hai đầu nhưng giữ nguyên chữ hoa, chữ thường và dấu tiếng Việt. `Trà` và `trà` vẫn là hai nhóm khác nhau.
- Tệp được kiểm tra toàn bộ trước khi lọc. Một dòng sai, kể cả nằm ngoài khoảng ngày, làm lần phân tích thất bại; ứng dụng không âm thầm bỏ dữ liệu.
- Tệp có dữ liệu hợp lệ nhưng không có dòng nào trong khoảng lọc trả báo cáo bằng không. Tệp chỉ có tiêu đề là lỗi đầu vào.
- Ví dụ giới hạn 10.000 dòng dữ liệu. Bộ chuyển đổi cũng giới hạn tải lên 2 MiB; đây là giới hạn của mẫu học tập, không phải cấu hình vận hành chung cho mọi hệ thống.

Quy ước dùng số nguyên đồng giúp tránh sai số biểu diễn tiền bằng `float`. Nếu ứng dụng thực tế dùng đơn vị tiền có phần lẻ, cần thiết kế lại kiểu tiền, quy tắc làm tròn và thời điểm làm tròn, chẳng hạn với `Decimal`, chứ không đổi tùy tiện sang số thực.

Cấu trúc dự án minh họa:

```text
project/
├── sales_app/
│   ├── __init__.py
│   ├── domain.py
│   └── ui_inputs.py
├── streamlit_app.py
├── gradio_app.py
└── tests/
    └── test_domain.py
```

`__init__.py` có thể để trống. Những tệp dưới đây là mã để người học đặt vào dự án của mình; hai ứng dụng được chạy riêng, không khởi động cả hai máy chủ trong cùng một tập lệnh.

## 4. Sản phẩm mẫu: lớp nghiệp vụ dùng chung cho hai giao diện

### Kịch bản đầu-cuối

Nhóm vận hành có ba dòng bán hàng trong CSV ở mục 3, cần báo cáo tháng 1/2025 và muốn thử cả hai cách dựng màn hình trước khi chọn. Sản phẩm của kịch bản gồm `sales_app/domain.py`, `sales_app/ui_inputs.py`, hai tệp giao diện và bộ kiểm thử được cung cấp đầy đủ ở mục 4–7; không có hai bản công thức doanh thu khác nhau.

Luồng nghiệm thu:

1. Tạo cấu trúc dự án ở mục 3, đặt mã các mục 4–7 vào đúng tệp và cài phụ thuộc trong môi trường ảo theo mục 6.
2. Lưu CSV mẫu thành `sales.csv` với UTF-8. Chạy kiểm thử theo mục 7 trước khi mở giao diện.
3. Khởi động một trong hai giao diện, tải `sales.csv`, nhập `2025-01-01` và `2025-01-31`, rồi bấm “Phân tích”.
4. Đối chiếu kết quả đầy đủ dưới đây. Sau đó dừng máy chủ đó và chạy giao diện còn lại với cùng đầu vào; các giá trị nghiệp vụ phải giống nhau dù cách trình bày khác nhau.

```json
{
  "line_count": 2,
  "unit_count": 5,
  "revenue_vnd": 180000,
  "by_category": [
    {"category": "Cà phê", "revenue_vnd": 90000},
    {"category": "Trà", "revenue_vnd": 90000}
  ]
}
```

Đây là biểu diễn dữ liệu của `Report` để đối chiếu, không phải cam kết rằng giao diện xuất nguyên JSON này. Streamlit hiển thị tổng và bảng; Gradio hiển thị JSON tổng hợp với nhãn tiếng Việt cùng bảng nhóm. Tổng tháng 1 là `2 × 45.000 + 3 × 30.000 = 180.000` đồng; khi bằng doanh thu, `Cà phê` đứng trước `Trà` theo quy tắc sắp xếp tên.

**Nhánh biên và ngoại lệ:** Với cùng tệp hợp lệ nhưng lọc tháng 3/2025, nhận số dòng, số sản phẩm và doanh thu đều bằng `0`, danh sách nhóm rỗng. Nếu thêm dòng `2024-12-01,Trà,0,30000`, lần phân tích tháng 1 phải báo lỗi số lượng dù dòng sai nằm ngoài khoảng lọc; sau lỗi, giao diện không được giữ bảng thành công cũ như kết quả mới. Mã dưới đây thực hiện quy tắc này; các điểm phân tích thiết kế nằm ngay sau lớp nghiệp vụ.

Nội dung `sales_app/domain.py`:

```python
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date


class ValidationError(ValueError):
    """Lỗi dữ liệu có thể giải thích trực tiếp cho người sử dụng."""


FIELDS = ["date", "category", "quantity", "unit_price_vnd"]
MAX_ROWS = 10_000


@dataclass(frozen=True)
class ReportRequest:
    csv_text: str
    start_date: date | None = None
    end_date: date | None = None


@dataclass(frozen=True)
class Sale:
    sold_on: date
    category: str
    quantity: int
    unit_price_vnd: int


@dataclass(frozen=True)
class CategoryTotal:
    category: str
    revenue_vnd: int


@dataclass(frozen=True)
class Report:
    line_count: int
    unit_count: int
    revenue_vnd: int
    by_category: tuple[CategoryTotal, ...]


def parse_iso_date(value: str, label: str) -> date:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValidationError(f"{label}: cần ngày dạng YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"{label}: ngày không tồn tại.") from exc


def _parse_integer(value: str, label: str, minimum: int) -> int:
    value = value.strip()
    # Giới hạn độ dài trước khi chuyển đổi số để chặn đầu vào bất thường.
    if len(value) > 12 or not re.fullmatch(r"[0-9]+", value):
        raise ValidationError(f"{label}: cần số nguyên không âm, tối đa 12 chữ số.")
    result = int(value)
    if result < minimum:
        raise ValidationError(f"{label}: phải từ {minimum} trở lên.")
    return result


def _read_sales(csv_text: str) -> list[Sale]:
    reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
    sales: list[Sale] = []
    try:
        if reader.fieldnames != FIELDS:
            raise ValidationError("Tiêu đề CSV phải là: " + ",".join(FIELDS))

        for row in reader:
            location = f"Dòng CSV kết thúc tại dòng {reader.line_num}"
            if len(sales) >= MAX_ROWS:
                raise ValidationError(f"Tệp vượt giới hạn {MAX_ROWS} dòng dữ liệu.")
            if None in row or any(value is None for value in row.values()):
                raise ValidationError(f"{location}: số cột không đúng.")

            category = row["category"].strip()
            if not category or len(category) > 80:
                raise ValidationError(f"{location}: nhóm cần từ 1 đến 80 ký tự.")

            sales.append(
                Sale(
                    sold_on=parse_iso_date(row["date"], f"{location}, date"),
                    category=category,
                    quantity=_parse_integer(
                        row["quantity"], f"{location}, quantity", minimum=1
                    ),
                    unit_price_vnd=_parse_integer(
                        row["unit_price_vnd"],
                        f"{location}, unit_price_vnd",
                        minimum=0,
                    ),
                )
            )
    except csv.Error as exc:
        raise ValidationError("Không đọc được cấu trúc CSV.") from exc

    if not sales:
        raise ValidationError("CSV không có dòng bán hàng.")
    return sales


def build_report(request: ReportRequest) -> Report:
    if (
        request.start_date is not None
        and request.end_date is not None
        and request.start_date > request.end_date
    ):
        raise ValidationError("Ngày bắt đầu phải không lớn hơn ngày kết thúc.")

    sales = _read_sales(request.csv_text)
    totals: dict[str, int] = {}
    line_count = 0
    unit_count = 0
    revenue_vnd = 0

    for sale in sales:
        if request.start_date is not None and sale.sold_on < request.start_date:
            continue
        if request.end_date is not None and sale.sold_on > request.end_date:
            continue

        line_revenue = sale.quantity * sale.unit_price_vnd
        line_count += 1
        unit_count += sale.quantity
        revenue_vnd += line_revenue
        totals[sale.category] = totals.get(sale.category, 0) + line_revenue

    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return Report(
        line_count=line_count,
        unit_count=unit_count,
        revenue_vnd=revenue_vnd,
        by_category=tuple(
            CategoryTotal(category=name, revenue_vnd=amount)
            for name, amount in ordered
        ),
    )
```

Những lựa chọn kiến trúc đáng chú ý:

- `build_report()` nhận đối tượng dữ liệu Python, không nhận `UploadedFile`, thành phần `gr.File` hay đường dẫn do trình duyệt gửi lên.
- Kết quả mang tên trường và đơn vị rõ ràng. Lớp nghiệp vụ không trả câu HTML, chuỗi đã định dạng tiền hoặc lời gọi hiển thị.
- Thứ tự nhóm được xác định: doanh thu giảm dần, sau đó tên nhóm tăng dần. Không để thứ tự ngẫu nhiên làm bảng kiểm thử và giao diện thay đổi khó hiểu.
- Hàm không sửa tệp, không ghi cơ sở dữ liệu, không gửi email. Cùng đầu vào hợp lệ sẽ cho cùng kết quả và có thể gọi lại an toàn.
- `frozen=True` cùng tuple đầu ra giúp tránh vô tình sửa báo cáo sau khi đã tính. Đây không phải cơ chế bảo mật hay cơ chế lưu trữ bền vững.

Việc đọc CSV và tổng hợp đang nằm chung một mô-đun nhỏ để dễ theo dõi. Khi phải hỗ trợ thêm Excel, cơ sở dữ liệu hoặc API, có thể tách bộ đọc nguồn thành các adapter riêng, chuyển về các `Sale` rồi dùng chung quy tắc tổng hợp. Không cần đưa thư viện giao diện vào lõi khi mở rộng.

### Chuyển dữ liệu tải lên thành yêu cầu nghiệp vụ

Nội dung `sales_app/ui_inputs.py`:

```python
from .domain import ReportRequest, ValidationError, parse_iso_date


MAX_UPLOAD_BYTES = 2 * 1024 * 1024


def request_from_upload(
    payload: bytes | None,
    start_text: str,
    end_text: str,
) -> ReportRequest:
    if payload is None or not payload:
        raise ValidationError("Hãy chọn một tệp CSV không rỗng.")
    if len(payload) > MAX_UPLOAD_BYTES:
        raise ValidationError("Tệp vượt giới hạn 2 MiB.")
    try:
        # utf-8-sig cũng đọc được UTF-8 có BOM ở đầu tệp.
        csv_text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("Tệp cần được lưu bằng mã hóa UTF-8.") from exc

    start_date = (
        parse_iso_date(start_text, "Ngày bắt đầu")
        if start_text.strip()
        else None
    )
    end_date = (
        parse_iso_date(end_text, "Ngày kết thúc")
        if end_text.strip()
        else None
    )
    return ReportRequest(csv_text, start_date, end_date)
```

Đây là mã chuyển đổi dùng chung, vẫn không phụ thuộc Streamlit hoặc Gradio. Giới hạn số byte được kiểm tra trước khi giải mã, nhưng tệp đã được framework tiếp nhận vào bộ nhớ. Trong triển khai thực tế còn cần giới hạn tải lên ở tầng máy chủ hoặc proxy; đoạn kiểm tra này không thay thế lớp chặn trước khi tải xong.

## 5. Gắn cùng nghiệp vụ vào Streamlit

Nội dung `streamlit_app.py`:

```python
import streamlit as st

from sales_app.domain import ValidationError, build_report
from sales_app.ui_inputs import request_from_upload


st.title("Báo cáo doanh thu CSV")
st.caption("Đơn giá và doanh thu tính bằng đồng Việt Nam.")

with st.form("sales_report_form"):
    uploaded = st.file_uploader("CSV bán hàng", type=["csv"])
    start_text = st.text_input("Từ ngày, YYYY-MM-DD; có thể để trống")
    end_text = st.text_input("Đến ngày, YYYY-MM-DD; có thể để trống")
    submitted = st.form_submit_button("Phân tích")

if submitted:
    try:
        payload = uploaded.getvalue() if uploaded is not None else None
        request = request_from_upload(payload, start_text, end_text)
        with st.spinner("Đang tính báo cáo..."):
            report = build_report(request)
    except ValidationError as exc:
        # Không để báo cáo thành công trước đó bị hiểu là kết quả lần chạy lỗi.
        st.session_state.pop("sales_report", None)
        st.error(str(exc))
    else:
        st.session_state["sales_report"] = report

report = st.session_state.get("sales_report")
if report is not None:
    st.caption(
        "Kết quả của lần phân tích thành công gần nhất. "
        "Sau khi đổi đầu vào, hãy bấm Phân tích để cập nhật."
    )
    st.metric("Doanh thu (VND)", f"{report.revenue_vnd:,}")
    st.write(f"Dòng bán hàng: {report.line_count}; sản phẩm: {report.unit_count}")
    st.dataframe(
        {
            "Nhóm": [item.category for item in report.by_category],
            "Doanh thu (VND)": [item.revenue_vnd for item in report.by_category],
        },
        hide_index=True,
    )
```

Biểu mẫu gom các đầu vào để chỉ gọi tính toán khi người dùng bấm “Phân tích”. Các lệnh dựng giao diện vẫn được thực thi theo vòng chạy của Streamlit; biểu mẫu không biến cả chương trình thành một tiến trình chỉ chạy đúng một lần.

`st.session_state` giữ báo cáo cho phiên giao diện hiện tại để kết quả không biến mất ngay sau một lần chạy lại. Không dùng biến toàn cục `last_report` vì nó không phải ranh giới riêng tư theo người dùng. Session cũng không phải cơ sở dữ liệu: mất kết nối, khởi động lại hoặc thay đổi cách triển khai có thể khiến trạng thái không còn.

Dùng `uploaded.getvalue()` lấy nội dung đầy đủ, tránh phụ thuộc vị trí con trỏ của đối tượng tệp sau những lần đọc trước đó. Tuy vậy, không nên giữ thêm nhiều bản sao của tệp lớn trong session. Ví dụ chỉ lưu báo cáo tổng hợp, không lưu CSV gốc vào session.

## 6. Gắn cùng nghiệp vụ vào Gradio

Nội dung `gradio_app.py`:

```python
import gradio as gr

from sales_app.domain import ValidationError, build_report
from sales_app.ui_inputs import request_from_upload


def analyze(payload: bytes | None, start_text: str, end_text: str):
    try:
        request = request_from_upload(payload, start_text, end_text)
        report = build_report(request)
    except ValidationError as exc:
        # Trả đầu ra rỗng để không để lại bảng cũ sau lần phân tích lỗi.
        return {"Lỗi": str(exc)}, []

    summary = {
        "Dòng bán hàng": report.line_count,
        "Số sản phẩm": report.unit_count,
        "Doanh thu (VND)": report.revenue_vnd,
    }
    rows = [
        [item.category, item.revenue_vnd]
        for item in report.by_category
    ]
    return summary, rows


with gr.Blocks() as demo:
    gr.Markdown("# Báo cáo doanh thu CSV")
    gr.Markdown(
        "Ngày dùng YYYY-MM-DD; có thể để trống hai đầu khoảng lọc. "
        "Kết quả là của lần bấm Phân tích gần nhất."
    )
    uploaded = gr.File(label="CSV bán hàng", file_types=[".csv"], type="binary")
    with gr.Row():
        start_text = gr.Textbox(label="Từ ngày", value="")
        end_text = gr.Textbox(label="Đến ngày", value="")
    submit = gr.Button("Phân tích")
    summary = gr.JSON(label="Tổng hợp hoặc lỗi đầu vào")
    by_category = gr.Dataframe(
        headers=["Nhóm", "Doanh thu (VND)"],
        datatype=["str", "number"],
        interactive=False,
    )
    submit.click(
        fn=analyze,
        inputs=[uploaded, start_text, end_text],
        outputs=[summary, by_category],
    )


if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", share=False)
```

`type="binary"` là lựa chọn quan trọng trong hợp đồng của adapter này: callback nhận byte của tệp thay vì phải đoán đó là đường dẫn, đối tượng tệp hay byte. Nếu đổi cấu hình `gr.File`, phải đổi phần chuyển đổi tương ứng, không sửa lõi nghiệp vụ để chấp nhận tùy tiện mọi kiểu.

Danh sách `inputs` xác định thứ tự đối số của `analyze()`. Danh sách `outputs` yêu cầu callback trả đúng hai kết quả: dữ liệu cho JSON và các dòng cho bảng. Nếu tính toán đúng nhưng callback trả sai số lượng kết quả, đó vẫn là lỗi adapter, không phải lỗi công thức doanh thu.

Ví dụ chủ động trả thông báo lỗi đầu vào cùng bảng rỗng. Một lựa chọn giao diện khác là ném `gr.Error`, nhưng cần kiểm tra cách đầu ra cũ được giữ lại để không khiến người dùng hiểu nhầm. Lỗi bất ngờ của hệ thống không nên được biến thành “CSV không hợp lệ” bằng `except Exception`; hãy ghi log phía máy chủ và hiển thị thông báo chung phù hợp.

Việc giữ `demo` ở cấp mô-đun không chứa dữ liệu báo cáo của người dùng. Ngược lại, đặt một danh sách báo cáo hoặc một biến “người dùng hiện tại” ở cấp mô-đun sẽ tạo trạng thái dùng chung nguy hiểm. Nếu cần bước tương tác nhiều giai đoạn, xem xét trạng thái theo phiên, nhưng vẫn giữ quy tắc nghiệp vụ bên ngoài các thành phần giao diện.

### Chạy từng giao diện trong môi trường phát triển

Từ thư mục `project/`, tạo và kích hoạt môi trường ảo rồi cài các phụ thuộc cần dùng:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install streamlit gradio pytest
```

Trên Windows, dùng lệnh kích hoạt tương ứng của shell, ví dụ PowerShell là `.venv\Scripts\Activate.ps1`. Trong dự án phát hành, khai báo phụ thuộc và khóa các phiên bản đã kiểm thử; lệnh cài không chỉ định phiên bản ở đây chỉ phục vụ việc dựng ví dụ.

Chạy Streamlit:

```bash
python -m streamlit run streamlit_app.py
```

Hoặc chạy Gradio:

```bash
python gradio_app.py
```

Không dùng đường dẫn chia sẻ công khai cho dữ liệu thật chỉ để thuận tiện kiểm thử. `share=False` và địa chỉ loopback trong ví dụ Gradio phù hợp cho thử trên chính máy đang chạy; chúng không phải một cấu hình triển khai phục vụ người dùng từ xa.

## 7. Kiểm thử quy tắc trước, kiểm thử adapter sau

Khi nghiệp vụ không phụ thuộc giao diện, có thể kiểm thử với dữ liệu nhỏ và kết quả tính tay. Nội dung `tests/test_domain.py`:

```python
from datetime import date

import pytest

from sales_app.domain import ReportRequest, ValidationError, build_report
from sales_app.ui_inputs import request_from_upload


CSV_TEXT = """date,category,quantity,unit_price_vnd
2025-01-02,Cà phê,2,45000
2025-01-10,Trà,3,30000
2025-02-03,Cà phê,1,50000
"""


def test_january_report():
    report = build_report(
        ReportRequest(CSV_TEXT, date(2025, 1, 1), date(2025, 1, 31))
    )
    assert report.line_count == 2
    assert report.unit_count == 5
    assert report.revenue_vnd == 180_000
    assert [(x.category, x.revenue_vnd) for x in report.by_category] == [
        ("Cà phê", 90_000),
        ("Trà", 90_000),
    ]


def test_no_matching_rows_is_a_valid_empty_report():
    report = build_report(
        ReportRequest(CSV_TEXT, date(2025, 3, 1), date(2025, 3, 31))
    )
    assert report.line_count == 0
    assert report.unit_count == 0
    assert report.revenue_vnd == 0
    assert report.by_category == ()


def test_reversed_range_is_rejected():
    with pytest.raises(ValidationError, match="Ngày bắt đầu"):
        build_report(
            ReportRequest(CSV_TEXT, date(2025, 2, 1), date(2025, 1, 1))
        )


def test_invalid_row_outside_filter_is_still_rejected():
    invalid = CSV_TEXT + "2024-12-01,Trà,0,30000\n"
    with pytest.raises(ValidationError, match="quantity"):
        build_report(
            ReportRequest(invalid, date(2025, 1, 1), date(2025, 1, 31))
        )


def test_shared_input_adapter_handles_utf8_bom():
    request = request_from_upload(
        CSV_TEXT.encode("utf-8-sig"), "2025-01-01", "2025-01-31"
    )
    assert build_report(request).revenue_vnd == 180_000


def test_header_only_is_not_an_empty_filtered_report():
    with pytest.raises(ValidationError, match="không có dòng bán hàng"):
        build_report(ReportRequest("date,category,quantity,unit_price_vnd\n"))
```

Chạy kiểm thử từ gốc dự án:

```bash
python -m pytest -q
```

Với CSV mẫu và tháng 1, phép đối chiếu là `2 × 45.000 + 3 × 30.000 = 180.000` đồng. Không lọc ngày thì có ba dòng, sáu sản phẩm và tổng `230.000` đồng. Hãy kiểm tra hai giao diện cùng hiển thị các kết quả này.

Kiểm thử đơn vị chưa chứng minh giao diện hoạt động. Một vòng kiểm tra tương tác tối thiểu còn cần:

1. Không chọn tệp rồi bấm chạy: nhận thông báo rõ ràng, không có traceback nội bộ.
2. Tải đúng CSV mẫu, lọc tháng 1: đúng tổng, đơn vị, hai nhóm và thứ tự.
3. Đổi đầu vào nhưng chưa chạy: hiểu rõ đó vẫn là kết quả lần chạy trước.
4. Chạy thành công rồi tải tệp sai: không còn bảng cũ bị hiểu là kết quả mới.
5. Mở hai phiên người dùng độc lập: kết quả và tệp không bị lẫn.
6. Gửi lại cùng yêu cầu: kết quả không đổi và không sinh thêm bản ghi, email hay tác vụ ngoài ý muốn.

Với hệ thống thực tế, bổ sung ca ngày không tồn tại, sai mã hóa, thiếu/thừa cột, tệp quá giới hạn, nhiều nhóm có tổng bằng nhau và hai đầu khoảng ngày. Kiểm thử quy tắc nghiệp vụ không cần nhập thư viện giao diện; kiểm thử sự kiện, thành phần và trải nghiệm lỗi thuộc một lớp riêng.

## 8. Giữ được ranh giới khi ứng dụng lớn hơn

### Chạy lại không được tạo tác dụng phụ ngoài ý muốn

Hàm tính báo cáo trong bài là phép đọc và tính toán, nên gọi lại không làm thay đổi thế giới bên ngoài. Nếu thay nó bằng thao tác “chốt báo cáo”, “gửi email” hoặc “ghi hóa đơn”, một lần bấm lại, gửi lại yêu cầu hoặc thử lại sau lỗi mạng có thể tạo bản sao.

Khi có thao tác ghi, tách rõ “xem trước” khỏi “xác nhận”, dùng giao dịch và cơ chế chống trùng ở tầng nghiệp vụ/lưu trữ. Khóa một nút trên giao diện không bảo đảm chỉ có một yêu cầu được thực hiện. Quyền thực hiện thao tác cũng phải được kiểm tra phía máy chủ, không chỉ bằng cách ẩn nút.

### Cache không phải session và session không phải kho dữ liệu

| Nhu cầu | Cách suy nghĩ phù hợp | Điều cần tránh |
|---|---|---|
| Giữ báo cáo đang xem của một phiên | Trạng thái theo phiên | Biến toàn cục chứa báo cáo người dùng |
| Tăng tốc phép tính thuần được phép dùng chung | Cache với khóa gồm đầy đủ dữ liệu và tham số ảnh hưởng kết quả | Khóa chỉ theo tên tệp hoặc bỏ qua quyền truy cập |
| Tái sử dụng mô hình nặng hoặc kết nối | Tài nguyên quản lý vòng đời rõ ràng, xem xét an toàn đồng thời | Giả định mọi đối tượng dùng chung đều an toàn khi nhiều yêu cầu đến |
| Lưu báo cáo để mở lại ngày mai | Cơ sở dữ liệu hoặc kho đối tượng có chính sách truy cập | Trông chờ session hoặc cache sống mãi |

Streamlit có các cơ chế cache dữ liệu và tài nguyên, nhưng không nên thêm chúng vào ví dụ một cách máy móc. Cache có thể được dùng chung giữa nhiều phiên tùy cơ chế; dữ liệu nhạy cảm đòi hỏi phân tích phạm vi chia sẻ, thời gian lưu và cách vô hiệu hóa. Không dùng cache như một lớp phân quyền. Trong Gradio cũng không dùng biến Python dùng chung như một cách “cache tạm” cho tệp riêng của từng người.

### Cơ sở dữ liệu, mô hình và tác vụ nền

Khi báo cáo cần truy vấn cơ sở dữ liệu, lớp nghiệp vụ nên nhận một đối tượng cung cấp dữ liệu hoặc một dịch vụ có giao diện rõ. Lệnh SQL, cấu hình kết nối và bí mật truy cập thuộc tầng hạ tầng, không bị sao chép vào cả hai giao diện. Người dùng hiện tại hoặc phạm vi tổ chức phải được xác định từ phiên đã xác thực phía máy chủ, không tin một ô nhập `user_id` trên màn hình.

Với công việc lâu, hàng đợi sự kiện của giao diện có thể giúp điều tiết tương tác nhưng không mặc nhiên thay thế hệ thống tác vụ nền bền vững. Nếu công việc cần tiếp tục sau khi người dùng đóng tab hoặc máy chủ khởi động lại, hãy tạo công việc ở máy chủ, trả mã công việc rồi truy vấn trạng thái từ nơi lưu bền vững. Chính hàm nghiệp vụ hoặc dịch vụ ứng dụng ấy vẫn phải có thể gọi từ worker mà không cần trình duyệt.

Tương tự, sau này có thể bọc `build_report()` bằng một HTTP API. Bộ chuyển đổi HTTP sẽ xác thực, đọc yêu cầu và chuyển về `ReportRequest`, rồi chuyển `Report` thành phản hồi. Không import ngược `streamlit_app.py` hoặc `gradio_app.py` từ API. Không tùy tiện tăng số tiến trình nếu tài nguyên mô hình không đủ bộ nhớ hoặc thư viện mô hình không an toàn khi chạy đồng thời.

### Đóng gói và phát hành

Hai framework có cách khởi động máy chủ riêng. Không giả định một tệp Streamlit hoặc đối tượng Gradio bất kỳ là ứng dụng WSGI có thể đưa thẳng cho mọi lệnh máy chủ. Nếu tích hợp với một dịch vụ ASGI, cần dùng cơ chế tích hợp được framework và phiên bản đã chọn hỗ trợ.

Trước khi đưa dữ liệu thật vào ứng dụng, cần hoàn thiện ít nhất:

- Môi trường và phụ thuộc tái tạo được; kiểm thử trên đúng phiên bản sẽ phát hành.
- Xác thực, phân quyền, HTTPS, giới hạn tải lên và số yêu cầu đồng thời phù hợp.
- Không ghi toàn bộ CSV hoặc thông tin nhạy cảm vào log; thông báo lỗi cho người dùng khác với log chẩn đoán nội bộ.
- Vòng đời tệp tải lên, chính sách xóa, quota bộ nhớ và xử lý tệp bất thường.
- Theo dõi thời gian chạy, lỗi và tài nguyên; kiểm thử nhiều người dùng chứ không chỉ một phiên trên máy phát triển.

Bộ lọc phần mở rộng `.csv` trên thành phần tải tệp chỉ hỗ trợ trải nghiệm chọn tệp; nó không chứng minh nội dung là CSV hợp lệ. Giới hạn, giải mã và kiểm tra cấu trúc vẫn phải thực hiện phía máy chủ như trong ví dụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `build_report()` gọi `st.error()` hoặc nhận thẳng đối tượng `gr.File`. | Nghiệp vụ bị buộc vào framework; CLI và kiểm thử phải kéo theo giao diện. | Sai: trả widget hoặc gọi lệnh hiển thị trong lõi. Đúng: adapter tạo `ReportRequest`; lõi trả `Report` hoặc ném `ValidationError`; UI tự hiển thị. |
| Đổi bộ lọc lại gửi thêm email hoặc ghi thêm hóa đơn. | Đặt tác dụng phụ ở cấp tập lệnh hoặc coi một lần bấm là bảo đảm thực thi duy nhất; chạy lại/thử lại tạo bản sao. | Tách tính báo cáo khỏi thao tác ghi; yêu cầu xác nhận riêng và chống trùng bằng khóa nghiệp vụ hoặc ràng buộc duy nhất tại nơi lưu. Không chỉ khóa nút phía UI. |
| Phiên B nhìn thấy báo cáo gần nhất của phiên A. | Dùng `last_report` toàn cục hoặc cache thiếu phạm vi truy cập; dữ liệu riêng bị dùng chung. | Giữ báo cáo trong session tương ứng; không cache dữ liệu nhạy cảm dùng chung chỉ theo tên tệp. Kiểm tra bằng hai phiên trình duyệt độc lập. |
| Callback Gradio tính đúng nhưng lỗi kiểu đầu vào hoặc không cập nhật đủ đầu ra. | Cấu hình `gr.File` không khớp adapter, hoặc thứ tự/số lượng giá trị trả về không khớp `outputs`. | Với mẫu này đặt `type="binary"`, nhận `bytes`, dùng `inputs=[uploaded, start_text, end_text]` và trả đúng cặp `summary, rows`; nếu đổi sang đường dẫn, sửa adapter tương ứng. |
| CSV chứa dòng sai ngoài tháng được chọn nhưng vẫn cho báo cáo thành công. | Lọc trước khi kiểm tra làm âm thầm chấp nhận một tệp không hợp lệ. | Đọc và kiểm tra toàn tệp trước, chỉ lọc các `Sale` đã hợp lệ; thêm kiểm thử dòng `quantity=0` nằm ngoài khoảng lọc. |
| Lần chạy lỗi vẫn để bảng thành công cũ dưới thông báo mới. | Đường xử lý lỗi không xóa đầu ra đã lưu; người dùng có thể đem số cũ đi sử dụng. | Trong Streamlit xóa `sales_report` khỏi session khi lỗi; trong Gradio trả thông báo cùng `[]` cho bảng. Kiểm tra chuỗi thao tác thành công → tệp sai. |

## Bài thực hành

Các bài độc lập, tăng dần từ kiểm chứng dữ liệu đến mở rộng adapter. Nếu dùng kiểm thử, đặt chúng trong dự án mẫu; không cần khởi động giao diện để kiểm thử nghiệp vụ.

### Bài 1 — Đối chiếu báo cáo cơ bản

Dùng đúng CSV ba dòng ở mục 3. Gọi `build_report()` cho hai trường hợp: lọc `2025-01-01` đến `2025-01-31` và không lọc ngày. Ghi rõ `line_count`, `unit_count`, `revenue_vnd` và thứ tự toàn bộ nhóm ở mỗi kết quả; viết ít nhất một phép kiểm tra tổng doanh thu bằng `assert` cho mỗi trường hợp.

### Bài 2 — Tệp sai khác báo cáo rỗng

Dùng CSV mẫu làm dữ liệu nền. Viết bốn ca kiểm thử độc lập: (a) thêm `2024-12-01,Trà,0,30000` rồi lọc tháng 1/2025; (b) ngày đầu `2025-02-01`, ngày cuối `2025-01-01`; (c) chỉ giữ dòng tiêu đề; (d) giữ CSV hợp lệ nhưng lọc `2025-03-01` đến `2025-03-31`. Đầu ra cần ba ca đầu nhận `ValidationError` với lý do phù hợp, ca cuối nhận báo cáo bằng không và tuple nhóm rỗng.

### Bài 3 — Thêm cách trình bày mà không đổi nghiệp vụ

Đầu vào là CSV mẫu, lọc tháng 1/2025. Thêm một cách hiển thị doanh thu từng nhóm dạng chuỗi có đơn vị `VND` trong giao diện bạn chọn. Đầu ra phải có `Cà phê: 90,000 VND` và `Trà: 90,000 VND`; `Report.revenue_vnd` vẫn là số nguyên `180000`. Chỉ sửa adapter hiển thị, giữ nguyên `domain.py`, và nêu cách xác nhận giao diện còn lại không đổi kết quả.

### Bài 4 — Chứng minh quy tắc chuẩn hóa đã có

Dùng CSV riêng sau, không lọc ngày:

```csv
date,category,quantity,unit_price_vnd
2025-01-02, Trà ,2,30000
2025-01-10,Trà,1,30000
2025-01-11,trà,1,10000
```

Yêu cầu nhóm chỉ khác khoảng trắng hai đầu phải được gộp, nhưng giữ phân biệt chữ hoa/chữ thường. Trước khi sửa lõi, xác định quy tắc này đã có hay chưa. Viết kiểm thử với tổng doanh thu, số dòng, số sản phẩm và toàn bộ nhóm mong đợi; chỉ đổi nghiệp vụ nếu thực sự thiếu quy tắc.

### Bài 5 — Tái sử dụng qua CLI

Thiết kế `report_cli.py` nhận đường dẫn CSV và hai tùy chọn ngày. Lệnh `python report_cli.py sales.csv --start 2025-01-01 --end 2025-01-31` với CSV mẫu phải in JSON đủ các trường của `Report`, mã thoát `0`. Khi ngày đảo ngược hoặc không đọc được tệp, in lỗi ngắn ra stderr và thoát `2`, không hiện traceback nội bộ. Lệnh phải đọc byte, dùng `request_from_upload()` rồi `build_report()`; không sao chép phép tính và không cần cài Streamlit/Gradio để chạy.

## Câu hỏi tự kiểm tra

1. Với trang có nhiều bộ lọc và biểu đồ liên quan, bạn thử framework nào trước? Với một thao tác nhận âm thanh và trả văn bản thì sao? Vì sao đây không phải ranh giới tuyệt đối?
2. Vì sao ném `ValidationError` từ nghiệp vụ vẫn giữ được tính độc lập, còn gọi `st.error()` ở đó thì không?
3. Trạng thái theo phiên, cache và kho lưu bền vững khác nhau thế nào về mục đích? Vì sao cache không thể thay lớp phân quyền?
4. Đặt đầu vào trong `st.form` có nghĩa là tập lệnh chỉ chạy đúng một lần không? Điều gì quyết định lúc gọi `build_report()` trong mẫu?
5. Vì sao thay `gr.File(type="binary")` bằng một chế độ trả đường dẫn cần xem lại adapter, dù nội dung CSV không thay đổi?
6. Nếu người dùng đóng tab mà công việc vẫn phải hoàn tất sau khi máy chủ khởi động lại, hàng đợi sự kiện giao diện đã đủ chưa? Cần lưu thông tin gì ở đâu?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

**Bài 1.** Tháng 1 có `line_count=2`, `unit_count=5`, `revenue_vnd=180000`, nhóm `[('Cà phê', 90000), ('Trà', 90000)]`. Không lọc có `line_count=3`, `unit_count=6`, `revenue_vnd=230000`, nhóm `[('Cà phê', 140000), ('Trà', 90000)]`. Dòng tháng 2 thêm một sản phẩm và `50000` đồng cho Cà phê; khi doanh thu bằng nhau dùng tên để sắp xếp ổn định.

```python
january = build_report(
    ReportRequest(CSV_TEXT, date(2025, 1, 1), date(2025, 1, 31))
)
all_dates = build_report(ReportRequest(CSV_TEXT))
assert january.revenue_vnd == 180_000
assert all_dates.revenue_vnd == 230_000
```

Đoạn đối chiếu trên dùng các import và `CSV_TEXT` đã khai báo trong `tests/test_domain.py` ở mục 7.

**Bài 2.** Các ca (a), (b), (c) lần lượt lỗi số lượng, khoảng ngày đảo và không có dòng bán hàng. Ca (d) hợp lệ vì tệp vẫn có dữ liệu đúng, chỉ không có dòng thỏa bộ lọc. Có thể thêm các kiểm thử sau vào tệp kiểm thử mục 7:

```python
@pytest.mark.parametrize(
    "csv_text,start,end,message",
    [
        (
            CSV_TEXT + "2024-12-01,Trà,0,30000\n",
            date(2025, 1, 1), date(2025, 1, 31), "quantity",
        ),
        (
            CSV_TEXT,
            date(2025, 2, 1), date(2025, 1, 1), "Ngày bắt đầu",
        ),
        (
            "date,category,quantity,unit_price_vnd\n",
            None, None, "không có dòng bán hàng",
        ),
    ],
)
def test_rejected_inputs(csv_text, start, end, message):
    with pytest.raises(ValidationError, match=message):
        build_report(ReportRequest(csv_text, start, end))


def test_valid_file_with_no_selected_sales():
    report = build_report(
        ReportRequest(CSV_TEXT, date(2025, 3, 1), date(2025, 3, 31))
    )
    assert (report.line_count, report.unit_count, report.revenue_vnd) == (0, 0, 0)
    assert report.by_category == ()
```

**Bài 3.** Với Streamlit, thêm đoạn sau vào nhánh `if report is not None`, sau lời gọi hiển thị bảng. Chỉ chuyển số thành chuỗi tại nơi hiển thị; lõi và kiểm thử số nguyên không thay đổi.

```python
for item in report.by_category:
    st.write(f"{item.category}: {item.revenue_vnd:,} VND")
```

Chạy lại bộ kiểm thử, rồi mở Gradio với cùng CSV và khoảng ngày để đối chiếu tổng `180000` cùng hai nhóm `90000`. Giao diện mới không được làm thay đổi dữ liệu dùng bởi giao diện kia.

**Bài 4.** `_read_sales()` đã dùng `.strip()` cho nhóm nên không cần sửa nghiệp vụ. Dữ liệu riêng của bài này phải cho ba dòng, bốn sản phẩm, tổng `100000` đồng; `Trà` có `90000`, `trà` có `10000`. Giữ riêng chữ hoa/chữ thường vì hợp đồng chưa cho phép gộp chúng.

```python
def test_category_whitespace_without_case_folding():
    csv_text = (
        "date,category,quantity,unit_price_vnd\n"
        "2025-01-02, Trà ,2,30000\n"
        "2025-01-10,Trà,1,30000\n"
        "2025-01-11,trà,1,10000\n"
    )
    report = build_report(ReportRequest(csv_text))
    assert (report.line_count, report.unit_count, report.revenue_vnd) == (3, 4, 100_000)
    assert [(x.category, x.revenue_vnd) for x in report.by_category] == [
        ("Trà", 90_000), ("trà", 10_000)
    ]
```

**Bài 5.** Một adapter dòng lệnh hoàn chỉnh là:

```python
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from sales_app.domain import ValidationError, build_report
from sales_app.ui_inputs import request_from_upload


def main() -> int:
    parser = argparse.ArgumentParser(description="Báo cáo doanh thu CSV")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--start", default="")
    parser.add_argument("--end", default="")
    args = parser.parse_args()
    try:
        payload = args.csv_path.read_bytes()
        request = request_from_upload(payload, args.start, args.end)
        report = build_report(request)
    except (OSError, ValidationError) as exc:
        parser.exit(2, f"Lỗi: {exc}\n")
    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

CLI chỉ làm chuyển đổi tệp/tham số thành hợp đồng chung rồi đổi kết quả sang JSON. `parser.exit()` ghi thông báo lỗi vào stderr và dừng với mã đã chỉ định, nên không chạy tiếp tới biến `report` khi thất bại. Môi trường chỉ cần thư viện chuẩn và các mô-đun `sales_app` để chạy CLI; các framework chỉ cần khi chạy giao diện tương ứng. Như bộ chuyển đổi UI, bản CLI học tập đọc hết byte trước khi kiểm tra 2 MiB; với nguồn tệp không tin cậy cần giới hạn đọc ngay ở adapter.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Thử Streamlit trước cho trang khám phá dữ liệu, Gradio trước cho thao tác âm thanh → văn bản. Đây là điểm khởi đầu theo luồng sử dụng, không phải giới hạn khả năng; cần thử luồng chính vì cả hai có thể dựng nhiều loại màn hình.
2. `ValidationError` là hợp đồng lỗi Python mà mọi adapter có thể xử lý. `st.error()` đòi hỏi API hiển thị của Streamlit và quyết định luôn cách trình bày, khiến CLI/API phải phụ thuộc giao diện không cần thiết.
3. Session giữ trạng thái tương tác của một phiên; cache tái sử dụng kết quả hoặc tài nguyên theo điều kiện đã thiết kế; kho bền vững lưu dữ liệu qua vòng đời tiến trình. Cache không xác minh quyền chỉ vì khóa khớp, nên vẫn phải kiểm tra phạm vi truy cập trước khi trả dữ liệu.
4. Không. Biểu mẫu gom thay đổi đầu vào và gửi khi bấm nút; chương trình vẫn tuân theo vòng chạy của Streamlit. Trong mẫu, `if submitted` quyết định có gọi chuyển đổi và `build_report()` hay không, còn kết quả hiển thị lấy từ session.
5. Adapter hiện nhận `bytes` để kiểm tra kích thước và giải mã. Đường dẫn là chỉ dẫn tới tệp, không phải nội dung tệp; phải đọc nó ở adapter với giới hạn phù hợp trước khi tạo yêu cầu, không sửa công thức trong nghiệp vụ.
6. Chưa đủ vì trạng thái chờ trong tiến trình có thể mất khi máy chủ dừng. Cần lưu mã công việc, đầu vào hoặc tham chiếu nguồn được phép truy cập, trạng thái và kết quả tại nơi lưu bền vững, rồi dùng worker có cơ chế nhận lại/thử lại phù hợp; UI chỉ truy vấn trạng thái bằng mã đó.

</details>

## Checklist trước khi xuất bản

- [ ] Import `sales_app.domain` và `sales_app.ui_inputs` trong môi trường không cài Streamlit/Gradio vẫn được; CLI không import hai tệp giao diện.
- [ ] Cùng CSV mẫu và tháng 1/2025 cho `2` dòng, `5` sản phẩm, `180000` đồng và đúng thứ tự hai nhóm ở cả hai UI.
- [ ] Tiêu đề, số cột, UTF-8/BOM, ngày không tồn tại và kiểu số sai được kiểm tra bằng dữ liệu cụ thể.
- [ ] Dòng sai ngoài khoảng ngày vẫn bị từ chối; không âm thầm bỏ lỗi bằng bộ lọc.
- [ ] Tệp chỉ có tiêu đề bị từ chối nhưng tệp hợp lệ không khớp bộ lọc trả báo cáo bằng không; hai đầu ngày được tính bao gồm.
- [ ] Tệp vượt 2 MiB và CSV vượt 10.000 dòng bị từ chối ở lớp tương ứng; có giới hạn tiếp nhận ở tầng máy chủ/proxy khi triển khai.
- [ ] Giá trị tiền trong nghiệp vụ vẫn là số nguyên VND; nhãn “dòng bán hàng” không bị đổi thành “số đơn hàng”.
- [ ] Đường lỗi ở mỗi UI xóa bảng cũ; thay bộ lọc mà chưa phân tích có thông báo rõ về kết quả lần trước.
- [ ] Hai phiên độc lập không thấy tệp/báo cáo của nhau; không có biến toàn cục hoặc cache dùng chung sai phạm vi.
- [ ] Gửi lại cùng yêu cầu tính toán không ghi dữ liệu/gửi email; thao tác ghi bổ sung có xác nhận và cơ chế chống trùng phía máy chủ.
- [ ] Môi trường phụ thuộc đã khóa phiên bản và bộ kiểm thử vượt qua trên phiên bản phát hành; callback Gradio trả đúng hai đầu ra.
- [ ] Trước khi nhận dữ liệu thật đã kiểm tra xác thực, phân quyền, HTTPS, vòng đời tệp và log không chứa toàn bộ CSV; không mở liên kết chia sẻ công khai để thử dữ liệu riêng.

## Tổng kết

Quyết định chọn Streamlit hay Gradio nên xuất phát từ trải nghiệm cần phục vụ. Quyết định giữ nghiệp vụ độc lập thì nên có từ đầu: giao diện có thể thay đổi, nhưng quy tắc dữ liệu, cách kiểm thử và hợp đồng đầu ra không nên bị kéo theo mỗi lần đổi công cụ dựng màn hình.

## Tài liệu tham khảo

- [Streamlit Documentation](https://docs.streamlit.io/): Tra cứu mô hình chạy lại, Forms, Session State, tải tệp và phạm vi cache trước khi triển khai trang dữ liệu.
- [Gradio Documentation](https://www.gradio.app/docs/): Tra cứu `Blocks`, `File`, hợp đồng sự kiện `click`, thành phần đầu ra và cấu hình khởi động máy chủ.
- [Python Standard Library — csv](https://docs.python.org/3/library/csv.html): Đối chiếu cách dùng `DictReader`, `newline`, chế độ đọc nghiêm ngặt và ngoại lệ `csv.Error` của bộ đọc dữ liệu.
- [pytest Documentation](https://docs.pytest.org/): Tra cứu assertion, `pytest.raises` và kiểm thử tham số hóa cho hợp đồng nghiệp vụ độc lập với giao diện.
