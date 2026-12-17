# Xử lý tệp tải lên, kiểm tra đầu vào và hiển thị kết quả hoặc lỗi trong Streamlit

> **Trọng tâm bài học:** Xây dựng luồng nhận CSV trong Streamlit, từ kiểm tra byte và hợp đồng dữ liệu đến hiển thị kết quả gắn với đúng lần xác nhận. **Nguyên tắc cốt lõi:** Chỉ tính toán khi toàn bộ tệp hợp lệ; tách lỗi dữ liệu khỏi lỗi hệ thống và không để kết quả cũ gây hiểu nhầm khi đầu vào mới bị từ chối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bộ lọc chọn tệp với kiểm tra nội dung thực sự ở phía ứng dụng.
- Đọc `UploadedFile` mà không phụ thuộc vị trí con trỏ của luồng.
- Thiết kế hợp đồng CSV và kiểm tra đầu vào theo nhiều lớp.
- Dùng biểu mẫu và trạng thái phiên để kiểm soát thời điểm xử lý, tránh hiển thị nhầm kết quả cũ.
- Tách lỗi dữ liệu có thể sửa khỏi lỗi hệ thống, không đưa traceback hay nội dung nhạy cảm lên giao diện.
- Kiểm thử hàm phân tích dữ liệu bằng các mẫu thông thường, độc lập với giao diện web.

## 1. Luồng xử lý và hợp đồng dữ liệu

Một ứng dụng dữ liệu không chỉ cần đọc được CSV. Nó cần nói rõ nhận loại dữ liệu nào, từ chối dữ liệu không hợp lệ trước khi tính toán, và giúp người dùng phân biệt kết quả mới với kết quả của lần nhập trước. Trong Streamlit, điều này còn gắn với cơ chế chạy lại kịch bản khi người dùng tương tác.

Bài học xây dựng một màn hình nhập đơn hàng bằng CSV: nhận tệp, kiểm tra cấu trúc và từng bản ghi, tính doanh thu, rồi hiển thị bảng xem trước hoặc thông báo cần sửa. Đây là một lát cắt của việc xây dựng và phát hành ứng dụng Python: giao diện không được tách rời quy tắc dữ liệu, giới hạn tài nguyên, kiểm thử và cách xử lý lỗi khi triển khai.

Luồng của một lần xác nhận nên có ranh giới rõ ràng:

```mermaid
flowchart TD
    A["Chọn tệp và số bản ghi xem trước"] --> B["Xác nhận biểu mẫu"]
    B --> C["Xóa kết quả cũ trong phiên"]
    C --> D{"Có tệp trong giới hạn byte?"}
    D -->|Có| E["Giải mã UTF-8 và đọc CSV"]
    D -->|Không| X["Thông báo cần sửa; không có kết quả"]
    E --> F{"Cấu trúc và mọi bản ghi hợp lệ?"}
    E -->|Lỗi mã hóa hoặc CSV| X
    F -->|Không| X
    F -->|Có| G["Tính tổng trên toàn bộ bản ghi"]
    G --> H["Tạo bảng xem trước và lưu kết quả gọn"]
    H --> I["Hiển thị tên tệp, thời điểm và kết quả"]
```

Nếu một lớp kiểm tra thất bại, dừng tại lớp đó và không thực hiện phép tính nghiệp vụ trên dữ liệu chưa đạt. Bài này chọn chính sách **nhận toàn bộ hoặc từ chối toàn bộ**, không âm thầm bỏ các dòng sai rồi báo thành công.

### Hợp đồng CSV của ví dụ

| Thành phần | Quy định |
|---|---|
| Định dạng | CSV, dấu phân cách là dấu phẩy, có hàng tiêu đề |
| Mã hóa | UTF-8; chấp nhận UTF-8 có BOM |
| Kích thước ứng dụng chấp nhận | Tối đa 1 MiB, tức 1.048.576 byte |
| Số bản ghi | Từ 1 đến 5.000 bản ghi dữ liệu, không tính tiêu đề |
| Tiêu đề | Chính xác `ngay,mat_hang,so_luong,don_gia`, đúng thứ tự |
| `ngay` | Ngày tồn tại, dạng `YYYY-MM-DD` |
| `mat_hang` | Chuỗi không rỗng, tối đa 80 ký tự, chỉ gồm ký tự có thể in |
| `so_luong` | Số nguyên từ 1 đến 100.000 |
| `don_gia` | Số nguyên từ 1 đến 1.000.000.000, đơn vị đồng Việt Nam |

Các ô dữ liệu được bỏ khoảng trắng ở đầu và cuối. Tiêu đề không được tự sửa, không tự đổi tên và không tự đổi thứ tự. Số nguyên phải viết bằng chữ số ASCII, tối đa 10 chữ số, không dùng dấu phân nhóm hay phần thập phân. Dòng trống nằm trong dữ liệu là bản ghi không hợp lệ; dấu xuống dòng kết thúc tệp bình thường không tạo thêm bản ghi CSV.

Giá trị tiền được lưu bằng `int`, vì hợp đồng dùng số đồng nguyên. Không cần chuyển qua `float`, tránh đưa sai số số thực vào phép cộng tiền. Nếu nghiệp vụ cần phần lẻ, phải thay hợp đồng và dùng kiểu biểu diễn phù hợp, chẳng hạn `Decimal` với quy tắc làm tròn rõ ràng.

### Mẫu dữ liệu hợp lệ

Lưu nội dung sau thành một tệp UTF-8, chẳng hạn `don-hang.csv`:

```csv
ngay,mat_hang,so_luong,don_gia
2025-03-01,Sổ tay,2,45000
2025-03-01,Bút mực,3,12000
2025-03-02,"Bìa kẹp, khổ A4",1,24000
```

Dấu phẩy trong tên mặt hàng được bao bằng dấu nháy kép theo quy tắc CSV. Tổng tiền mong đợi là `2 × 45.000 + 3 × 12.000 + 1 × 24.000 = 150.000 đồng`, trên 3 bản ghi và 3 tên mặt hàng khác nhau.

Trong ví dụ, tên mặt hàng được so sánh đúng theo chuỗi sau khi bỏ khoảng trắng hai đầu. Ứng dụng không tự gộp khác biệt hoa/thường, không loại bản ghi trùng và không suy đoán đơn vị tiền.

## 2. Nhận tệp trong Streamlit: các giới hạn cần hiểu

### `st.file_uploader` trả về gì?

Khi chỉ nhận một tệp, widget trả về `None` nếu chưa có tệp, hoặc một đối tượng `UploadedFile`. Đối tượng này cung cấp các thông tin như `name`, `size`, `type` và hành vi đọc giống luồng nhị phân.

```python
uploaded = st.file_uploader("Chọn CSV", type=["csv"])

if uploaded is not None:
    raw = uploaded.getvalue()
```

`getvalue()` lấy toàn bộ byte, không phụ thuộc vị trí con trỏ hiện tại. Nếu dùng `read()` nhiều lần trên cùng luồng, lần sau có thể trả về dữ liệu rỗng vì lần trước đã đọc tới cuối; khi đó cần quản lý con trỏ bằng `seek(0)`. Chọn một cách đọc thống nhất và chuyển byte vào hàm phân tích sẽ dễ kiểm thử hơn.

Việc lấy toàn bộ byte chỉ phù hợp khi kích thước đã bị giới hạn đủ nhỏ. Nó không phải thiết kế để xử lý tệp nhiều gigabyte.

### Tên, phần mở rộng và MIME không phải bằng chứng nội dung

`type=["csv"]` giúp người dùng chọn đúng tệp nhưng không thay thế việc giải mã và phân tích CSV. Tên tệp và thông tin MIME không bảo đảm dữ liệu bên trong đúng hợp đồng. Với CSV, kiểm tra hữu ích chính là đọc được văn bản theo mã hóa đã công bố, đọc được cấu trúc CSV và xác nhận từng trường nghiệp vụ.

Không dùng tên tệp tải lên để tạo đường dẫn lưu trữ. Ví dụ này chỉ xử lý dữ liệu trong bộ nhớ, không ghi tệp theo tên do trình duyệt gửi. Nếu cần lưu lâu dài, thiết kế định danh phía máy chủ, quyền truy cập, thời hạn lưu và nơi lưu riêng; không thêm thao tác ghi tùy tiện vào hàm đọc CSV.

### Giới hạn phía máy chủ và phía ứng dụng phục vụ hai việc khác nhau

Có hai lớp cần phối hợp:

1. Giới hạn tải lên của Streamlit và hạ tầng phía trước, giúp chặn yêu cầu quá lớn trước khi ứng dụng xử lý.
2. Giới hạn nghiệp vụ trong code, xác nhận tệp thực tế nằm trong ngân sách mà màn hình này cho phép.

Chẳng hạn, cấu hình triển khai có thể đặt giới hạn Streamlit là 2 MB, trong khi màn hình này chỉ nhận tối đa 1 MiB:

```toml
# Ví dụ nội dung .streamlit/config.toml của dự án triển khai
[server]
maxUploadSize = 2
```

Đơn vị cấu hình trên là MB; hằng số `MAX_BYTES` trong code tính bằng byte. Không mặc nhiên coi các cách ghi đơn vị là tương đương. Kiểm tra `.size` trước `getvalue()` giúp tránh tạo thêm bản sao byte của tệp quá giới hạn ứng dụng, nhưng tệp đã đi qua bước tải lên của Streamlit. Vì vậy kiểm tra trong Python không thay thế giới hạn ở máy chủ hoặc reverse proxy.

## 3. Tách hàm kiểm tra khỏi giao diện

Hàm phân tích dưới đây nhận `bytes` và trả về dữ liệu đã có kiểu, hoặc ném một ngoại lệ nghiệp vụ chứa danh sách thông báo an toàn cho người dùng. Hàm không gọi `st.*`, không đọc trạng thái phiên, không ghi cơ sở dữ liệu và không ghi tệp.

Tạo `app.py` trong dự án thực hành. Đoạn mã ở mục này là phần đầu của tệp; phần giao diện ở mục tiếp theo nối ngay sau nó.

```python
import csv
import io
import logging
import re
import uuid
from datetime import date, datetime, timezone
from typing import TypedDict

import streamlit as st


MAX_BYTES = 1_048_576
MAX_ROWS = 5_000
MAX_ERRORS = 20
EXPECTED_HEADER = ["ngay", "mat_hang", "so_luong", "don_gia"]
RESULT_KEY = "orders_last_accepted_result"
logger = logging.getLogger(__name__)


class Order(TypedDict):
    ngay: date
    mat_hang: str
    so_luong: int
    don_gia: int
    thanh_tien: int


class InputProblem(Exception):
    def __init__(self, messages: list[str]) -> None:
        super().__init__("Dữ liệu đầu vào không hợp lệ")
        self.messages = messages


def bounded_integer(text: str, minimum: int, maximum: int) -> int:
    # Giới hạn chiều dài trước khi chuyển kiểu, không nhận số thập phân.
    if re.fullmatch(r"[0-9]{1,10}", text) is None:
        raise ValueError("invalid_integer")
    value = int(text)
    if not minimum <= value <= maximum:
        raise ValueError("integer_out_of_range")
    return value


def parse_orders(raw: bytes) -> list[Order]:
    if not raw:
        raise InputProblem(["Tệp đang rỗng. Hãy tải CSV có tiêu đề và dữ liệu."])
    if len(raw) > MAX_BYTES:
        raise InputProblem(["Tệp vượt quá giới hạn 1 MiB của màn hình này."])

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputProblem([
            "Không đọc được mã hóa. Hãy xuất lại tệp dưới dạng CSV UTF-8."
        ]) from exc

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    accepted: list[Order] = []
    problems: list[str] = []
    record_count = 0

    try:
        header = next(reader, None)
        if header != EXPECTED_HEADER:
            raise InputProblem([
                "Tiêu đề phải đúng thứ tự: ngay,mat_hang,so_luong,don_gia."
            ])

        for record_count, cells in enumerate(reader, start=1):
            if record_count > MAX_ROWS:
                raise InputProblem([
                    "Tệp có quá 5.000 bản ghi. Hãy chia thành các tệp nhỏ hơn."
                ])

            prefix = f"Bản ghi dữ liệu {record_count}"
            row_problems: list[str] = []

            if len(cells) != len(EXPECTED_HEADER):
                row_problems.append(f"{prefix}: phải có đúng 4 cột.")
            else:
                day_text, product, qty_text, price_text = (
                    cell.strip() for cell in cells
                )

                day = None
                quantity = None
                unit_price = None

                try:
                    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day_text) is None:
                        raise ValueError("invalid_date_format")
                    day = date.fromisoformat(day_text)
                except ValueError:
                    row_problems.append(
                        f"{prefix}: ngay phải là ngày tồn tại dạng YYYY-MM-DD."
                    )

                if not product or len(product) > 80 or not product.isprintable():
                    row_problems.append(
                        f"{prefix}: mat_hang cần 1–80 ký tự có thể in."
                    )

                try:
                    quantity = bounded_integer(qty_text, 1, 100_000)
                except ValueError:
                    row_problems.append(
                        f"{prefix}: so_luong phải là số nguyên từ 1 đến 100.000."
                    )

                try:
                    unit_price = bounded_integer(price_text, 1, 1_000_000_000)
                except ValueError:
                    row_problems.append(
                        f"{prefix}: don_gia phải là số nguyên từ 1 đến "
                        "1.000.000.000 đồng."
                    )

                if not row_problems:
                    # Chỉ tạo bản ghi có kiểu sau khi cả bốn trường đều đạt.
                    assert day is not None
                    assert quantity is not None
                    assert unit_price is not None
                    accepted.append({
                        "ngay": day,
                        "mat_hang": product,
                        "so_luong": quantity,
                        "don_gia": unit_price,
                        "thanh_tien": quantity * unit_price,
                    })

            if row_problems:
                room = MAX_ERRORS - len(problems)
                problems.extend(row_problems[:room])
                if len(problems) >= MAX_ERRORS:
                    raise InputProblem(problems + [
                        "Đã dừng ở 20 lỗi đầu tiên; phần còn lại chưa được kiểm tra."
                    ])

    except csv.Error as exc:
        raise InputProblem([
            "Không đọc được cấu trúc CSV hoặc có trường quá dài. "
            "Hãy kiểm tra dấu phân cách, dấu nháy kép và xuất lại tệp."
        ]) from exc

    if record_count == 0:
        raise InputProblem(["Tệp mới có tiêu đề, chưa có bản ghi dữ liệu."])
    if problems:
        raise InputProblem(problems)
    return accepted


def build_result(
    rows: list[Order], filename: str, preview_count: int
) -> dict:
    preview = [
        {
            "Ngày": row["ngay"].isoformat(),
            "Mặt hàng": row["mat_hang"],
            "Số lượng": row["so_luong"],
            "Đơn giá (đ)": row["don_gia"],
            "Thành tiền (đ)": row["thanh_tien"],
        }
        for row in rows[:preview_count]
    ]
    return {
        "filename": filename[:120],
        "accepted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "row_count": len(rows),
        "product_count": len({row["mat_hang"] for row in rows}),
        "total_vnd": sum(row["thanh_tien"] for row in rows),
        "preview": preview,
    }
```

### Vì sao kiểm tra theo thứ tự này?

- **Byte trước nội dung:** từ chối dữ liệu rỗng hoặc quá lớn trước khi giải mã và tạo thêm cấu trúc trong bộ nhớ.
- **Mã hóa trước CSV:** không thử tuần tự nhiều bảng mã để “đọc được bằng mọi giá”. Việc đoán có thể làm sai tên hàng mà không phát sinh lỗi rõ ràng.
- **CSV trước nghiệp vụ:** dùng `csv.reader` để xử lý dấu nháy và dấu phân cách, không tự `split(",")` từng dòng.
- **Cấu trúc trước chuyển kiểu:** chỉ truy cập bốn ô khi đã biết bản ghi có đúng bốn cột.
- **Kiểu trước tính toán:** chỉ nhân số lượng với đơn giá sau khi cả hai đạt kiểm tra định dạng và miền giá trị.
- **Giới hạn số lỗi:** không tạo một danh sách lỗi khổng lồ. Khi dừng sớm, thông báo phải nói rõ chưa kiểm tra hết.

`strict=True` giúp bộ đọc báo một số lỗi cú pháp CSV, nhưng không thay thế kiểm tra tiêu đề và từng trường. Thư viện CSV cũng có giới hạn kích thước trường riêng; lỗi từ giới hạn đó được trả về dưới nhóm lỗi cấu trúc hoặc trường quá dài.

Số trong thông báo “Bản ghi dữ liệu 2” là thứ tự bản ghi sau tiêu đề, không phải số dòng vật lý trong trình soạn thảo. CSV có thể chứa trường được đặt trong dấu nháy trải qua nhiều dòng. Hợp đồng của ví dụ không chấp nhận ký tự xuống dòng trong tên hàng sau khi chuẩn hóa, và vẫn cần cách đánh số không gây nhầm lẫn khi đọc CSV.

Hàm có thể tạm tích lũy những bản ghi tốt trong khi tìm lỗi ở các bản ghi khác, nhưng nếu có bất kỳ lỗi nào thì nó ném `InputProblem`, không trả về danh sách đó. Vì vậy lớp gọi không thể nhầm dữ liệu một phần là tệp đã được chấp nhận.

Các câu `assert` chỉ mô tả điều kiện nội bộ sau nhánh kiểm tra; chúng không phải hàng rào xác thực đầu vào. Bỏ `assert` khi chạy Python ở chế độ tối ưu cũng không làm các phép kiểm tra phía trên biến mất.

## 4. Nối biểu mẫu, trạng thái phiên và kết quả

Streamlit thường chạy lại kịch bản từ đầu khi widget bên ngoài biểu mẫu thay đổi. Biến cục bộ không phải nơi lưu kết quả giữa các lần chạy lại. `st.form` gom các thay đổi đầu vào và chỉ gửi chúng khi người dùng bấm nút xác nhận; `st.session_state` giữ kết quả được chấp nhận trong phiên tương ứng.

Nối đoạn sau vào cuối `app.py`:

```python
def show_input_problem(problem: InputProblem) -> None:
    st.error("Chưa nhận tệp. Hãy sửa các mục dưới đây rồi tải lại.")
    for message in problem.messages:
        # Hiển thị văn bản, không ghép dữ liệu tải lên vào HTML.
        st.text(message)


def main() -> None:
    st.set_page_config(page_title="Kiểm tra đơn hàng CSV", layout="wide")
    st.title("Kiểm tra đơn hàng CSV")
    st.write(
        "Nhận CSV UTF-8, tối đa 1 MiB và 5.000 bản ghi. "
        "Chỉ tạo kết quả khi toàn bộ tệp hợp lệ."
    )
    st.caption(
        "Tiêu đề bắt buộc: ngay,mat_hang,so_luong,don_gia. "
        "Đơn giá tính bằng đồng nguyên; xem quy tắc trước khi tải lên."
    )

    with st.form("orders_upload_form"):
        uploaded = st.file_uploader(
            "Tệp đơn hàng",
            type=["csv"],
            accept_multiple_files=False,
            help="Xuất CSV UTF-8, dùng dấu phẩy, có đúng bốn cột quy định.",
        )
        preview_count = st.number_input(
            "Số bản ghi xem trước",
            min_value=1,
            max_value=100,
            value=10,
            step=1,
        )
        submitted = st.form_submit_button("Kiểm tra và tạo kết quả")

    if submitted:
        # Xóa trước khi xử lý: tệp sai không được để lại kết quả thành công cũ.
        st.session_state.pop(RESULT_KEY, None)

        if uploaded is None:
            st.warning("Bạn chưa chọn tệp CSV.")
        elif not 1 <= preview_count <= 100:
            st.error("Số bản ghi xem trước phải từ 1 đến 100.")
        elif uploaded.size > MAX_BYTES:
            st.error("Tệp vượt quá giới hạn 1 MiB của màn hình này.")
        else:
            try:
                with st.spinner("Đang kiểm tra dữ liệu..."):
                    raw = uploaded.getvalue()
                    rows = parse_orders(raw)
                    result = build_result(rows, uploaded.name, int(preview_count))
                    st.session_state[RESULT_KEY] = result
                st.success("Tệp hợp lệ. Kết quả của lần xác nhận này đã được tạo.")
            except InputProblem as problem:
                show_input_problem(problem)
            except Exception as exc:
                # Biên giao diện: ghi sự kiện chẩn đoán tối thiểu, không ghi CSV.
                error_id = uuid.uuid4().hex[:12]
                logger.error(
                    "orders_upload_failed id=%s type=%s",
                    error_id,
                    type(exc).__name__,
                )
                st.error(
                    "Có lỗi hệ thống khi xử lý. Vui lòng thử lại hoặc gửi "
                    f"mã {error_id} cho người vận hành."
                )

    if st.button("Xóa kết quả đang lưu trong phiên"):
        st.session_state.pop(RESULT_KEY, None)

    result = st.session_state.get(RESULT_KEY)
    if result is None:
        st.info("Chưa có kết quả được chấp nhận trong phiên này.")
        return

    st.subheader("Kết quả của lần xác nhận hợp lệ gần nhất")
    st.caption(
        "Chọn tệp khác chưa làm thay đổi kết quả này. "
        "Hãy bấm Kiểm tra và tạo kết quả để xác nhận đầu vào mới."
    )
    st.text(f"Tệp: {result['filename']}")
    st.text(f"Thời điểm chấp nhận, UTC: {result['accepted_at']}")

    count_col, product_col, total_col = st.columns(3)
    count_col.metric("Bản ghi hợp lệ", result["row_count"])
    product_col.metric("Tên mặt hàng khác nhau", result["product_count"])
    total_col.metric("Tổng tiền (đồng)", f"{result['total_vnd']:,}")

    st.caption(
        f"Đang hiển thị {len(result['preview'])} trên "
        f"{result['row_count']} bản ghi. Tổng tiền tính trên toàn bộ tệp. "
        "Dấu phẩy trong chỉ số tổng tiền là dấu phân nhóm hàng nghìn."
    )
    st.dataframe(result["preview"], hide_index=True)


if __name__ == "__main__":
    main()
```

### Chọn chính sách rõ ràng cho kết quả cũ

Biểu mẫu không gửi thay đổi ngay khi người dùng chọn một tệp khác. Trong khoảng chưa xác nhận, kết quả trước vẫn có thể hiện trên màn hình. Ví dụ xử lý việc này bằng cách:

- Luôn gọi phần kết quả là “lần xác nhận hợp lệ gần nhất”.
- Hiển thị tên tệp và thời điểm chấp nhận cùng kết quả.
- Xóa kết quả cũ ngay khi nhận lần xác nhận mới, kể cả khi đầu vào mới sai.
- Không lấy tên tệp đang chọn để gắn nhãn cho bảng đã tính trước đó.

Nút xóa chỉ xóa kết quả trong `session_state`, không xóa lựa chọn tệp ở widget và không phải cơ chế xóa tệp khỏi hệ thống lưu trữ. Ví dụ này không tạo bản lưu tệp lâu dài. Trạng thái phiên không phải cơ sở dữ liệu: không dựa vào nó để bảo đảm dữ liệu sống qua việc tải lại trang, mất kết nối hoặc khởi động lại ứng dụng.

### Không dùng cache chỉ để tránh chạy lại

`st.session_state` phù hợp cho kết quả riêng của phiên. Không đặt bộ nhớ đệm toàn cục chứa “tệp gần nhất” bằng biến module. Cũng không thêm `st.cache_data` một cách máy móc quanh hàm nhận dữ liệu tải lên: cache có thể được dùng chung qua các phiên khi khóa đầu vào khớp nhau, và có vòng đời khác với trạng thái phiên.

Nếu cần cache, phải xét loại dữ liệu, quyền của người dùng, khóa cache, thời gian sống và cách xóa. Với tệp nhỏ trong ví dụ, chỉ phân tích khi xác nhận biểu mẫu đã đủ; không cần lưu raw byte hay toàn bộ bản ghi trong trạng thái phiên. Code chỉ lưu bảng xem trước tối đa 100 dòng cùng các số tổng hợp.

## 5. Hiển thị lỗi để người dùng biết phải làm gì

Không phải mọi trường hợp chưa có kết quả đều là lỗi hệ thống.

| Tình huống | Phản hồi phù hợp | Hướng xử lý |
|---|---|---|
| Chưa chọn tệp | `st.warning` sau khi xác nhận | Yêu cầu chọn tệp |
| Tệp sai mã hóa, sai tiêu đề, sai ngày hoặc số | `st.error` và danh sách lỗi cụ thể | Nêu trường, thứ tự bản ghi và quy tắc cần sửa |
| Đang phân tích | `st.spinner` | Báo đang làm việc, không báo thành công sớm |
| Toàn bộ tệp đạt | `st.success`, chỉ số và bảng | Nêu rõ phạm vi của số tổng hợp và số dòng xem trước |
| Chưa có kết quả hợp lệ | `st.info` | Hướng người dùng đến lần xác nhận đầu vào |
| Lỗi ngoài dự kiến | Thông báo ngắn kèm mã sự kiện | Tra cứu vận hành, không đổ traceback ra trình duyệt |

Thông báo “Có lỗi” không giúp sửa tệp. “Bản ghi dữ liệu 2: so_luong phải là số nguyên từ 1 đến 100.000” cho biết vị trí và yêu cầu. Ngược lại, không cần chép nguyên giá trị ô bị lỗi lên giao diện hoặc log, nhất là khi dữ liệu thật có thể chứa thông tin cá nhân.

`st.text` được dùng cho tên tệp và thông báo thuần văn bản; `st.dataframe` hiển thị bảng mà không tự ghép chuỗi HTML từ dữ liệu. Không bật `unsafe_allow_html=True` để trình bày tên tệp, tên hàng hoặc thông báo lấy từ nội dung tải lên.

Ngoại lệ `InputProblem` là lỗi dự kiến. Lớp `except Exception` chỉ đặt ở biên giao diện nhằm ngăn lỗi nội bộ hiển thị trực tiếp cho người dùng; không dùng nó để trả dữ liệu giả, bỏ dòng lỗi hay coi mọi thất bại là thành công. Đoạn log minh họa chỉ chứa mã sự kiện và loại ngoại lệ. Khi cần thêm chẩn đoán trong hệ thống thật, dùng kênh giám sát có kiểm soát truy cập và chính sách che dữ liệu; không ghi toàn bộ tệp hay chia sẻ traceback cho người dùng cuối.

## 6. Chạy và kiểm thử bằng dữ liệu thông thường

Dùng Python 3.10 trở lên trong một môi trường ảo của dự án. Cài Streamlit và pytest, rồi chạy ứng dụng bằng trình chạy Streamlit thay vì gọi `python app.py`:

```bash
python -m venv .venv
# Kích hoạt môi trường ảo theo hệ điều hành và shell của bạn.
python -m pip install streamlit pytest
python -m streamlit run app.py
```

Trong dự án phát hành thực tế, ghi lại và khóa các phiên bản phụ thuộc đã kiểm thử. Các lệnh trên tạo môi trường thực hành, không thay cho quy trình đóng gói và triển khai của dự án.

### Kiểm thử hàm phân tích

Phần sau minh họa `test_app.py` nằm cạnh `app.py`. Các mẫu đều là dữ liệu nghiệp vụ đơn giản. Việc import `app` không chạy `main()` nhờ điều kiện `if __name__ == "__main__"`.

```python
import pytest

import app


VALID_CSV = """ngay,mat_hang,so_luong,don_gia
2025-03-01,Sổ tay,2,45000
2025-03-01,Bút mực,3,12000
2025-03-02,"Bìa kẹp, khổ A4",1,24000
"""


def test_valid_data_and_total():
    rows = app.parse_orders(VALID_CSV.encode("utf-8"))
    assert len(rows) == 3
    assert rows[2]["mat_hang"] == "Bìa kẹp, khổ A4"
    assert sum(row["thanh_tien"] for row in rows) == 150_000


def test_utf8_bom_is_accepted():
    rows = app.parse_orders(VALID_CSV.encode("utf-8-sig"))
    assert len(rows) == 3


@pytest.mark.parametrize("raw", [
    b"",
    b"ngay,mat_hang,so_luong,don_gia\n",
    b"ngay,mat_hang,so_luong\n2025-03-01,But,1\n",
])
def test_empty_or_wrong_structure_is_rejected(raw):
    with pytest.raises(app.InputProblem):
        app.parse_orders(raw)


@pytest.mark.parametrize("row", [
    "2025-02-30,Sổ tay,2,45000",  # Ngày không tồn tại.
    "2025-03-01,Sổ tay,0,45000",  # Số lượng dưới giới hạn.
    "2025-03-01,Sổ tay,2,12.5",   # Không phải số đồng nguyên.
    "2025-03-01,,2,45000",        # Thiếu tên mặt hàng.
])
def test_invalid_business_values_are_rejected(row):
    text = "ngay,mat_hang,so_luong,don_gia\n" + row + "\n"
    with pytest.raises(app.InputProblem):
        app.parse_orders(text.encode("utf-8"))


def test_non_utf8_is_rejected():
    text = "ngay,mat_hang,so_luong,don_gia\n2025-03-01,Café,1,12000\n"
    with pytest.raises(app.InputProblem):
        app.parse_orders(text.encode("cp1252"))


def test_byte_limit(monkeypatch):
    raw = VALID_CSV.encode("utf-8")
    monkeypatch.setattr(app, "MAX_BYTES", len(raw) - 1)
    with pytest.raises(app.InputProblem):
        app.parse_orders(raw)


def test_row_limit(monkeypatch):
    monkeypatch.setattr(app, "MAX_ROWS", 2)
    with pytest.raises(app.InputProblem):
        app.parse_orders(VALID_CSV.encode("utf-8"))


def test_preview_does_not_change_total():
    rows = app.parse_orders(VALID_CSV.encode("utf-8"))
    result = app.build_result(rows, "don-hang.csv", 1)
    assert len(result["preview"]) == 1
    assert result["row_count"] == 3
    assert result["total_vnd"] == 150_000
```

Chạy kiểm thử:

```bash
python -m pytest -q
```

Các kiểm thử này xác nhận quy tắc phân tích và tổng hợp, không xác nhận giao diện, cấu hình máy chủ hay phân quyền triển khai. `monkeypatch` hạ giới hạn trong từng kiểm thử rồi tự khôi phục, giúp kiểm tra ranh giới bằng fixture nhỏ thay vì tạo tệp lớn.

### Kiểm tra luồng giao diện

Thực hiện các bước sau trên ứng dụng đang chạy:

1. Bấm xác nhận khi chưa chọn tệp: có cảnh báo, không có kết quả.
2. Tải mẫu hợp lệ, chọn xem trước 1 bản ghi và xác nhận: tổng tiền là `150,000`, số bản ghi là 3, bảng chỉ có 1 bản ghi.
3. Chọn một bản CSV khác nhưng chưa xác nhận: phần kết quả vẫn ghi rõ là lần hợp lệ trước, không tự đổi nhãn tệp.
4. Xác nhận CSV có ngày `2025-02-30`: kết quả cũ biến mất, lỗi nêu trường `ngay`, không có tổng tiền mới.
5. Sửa ngày và xác nhận lại: kết quả mới xuất hiện cùng thời điểm chấp nhận mới.
6. Bấm xóa kết quả: bảng và các chỉ số biến mất; lựa chọn tệp trong widget có thể vẫn còn.

Có thể bổ sung kiểm thử tự động giao diện bằng công cụ kiểm thử Streamlit phù hợp với phiên bản dự án, nhưng không bỏ kiểm thử hàm thuần. Hai lớp bắt được các loại sai khác nhau.

## 7. Những thay đổi cần cân nhắc trước khi phát hành

### Ngân sách tài nguyên và công việc dài

Giới hạn tệp 1 MiB không có nghĩa mỗi lượt chỉ dùng đúng 1 MiB RAM. Còn có bộ đệm tải lên, bản sao byte, chuỗi Unicode, danh sách bản ghi, dữ liệu hiển thị và nhiều phiên chạy đồng thời. Số bản ghi và độ dài trường cũng cần giới hạn; sau đó đo lại thời gian và bộ nhớ với dữ liệu thông thường sát ngưỡng dự kiến.

Khi công việc quá dài cho tương tác đồng bộ, có thể chuyển sang tác vụ nền: lưu đầu vào ở nơi được cấp quyền, tạo mã công việc, rồi hiển thị trạng thái chờ, đang chạy, hoàn tất hoặc thất bại. Không chỉ thêm spinner và coi đó là khả năng xử lý nền. Quy trình nền cần giới hạn hàng đợi, thời hạn, chính sách thử lại và kiểm tra người dùng có quyền xem kết quả.

### Xác thực dữ liệu không thay thế phân quyền

Một CSV hợp lệ về định dạng không có nghĩa người tải có quyền nhập vào mọi kho dữ liệu. Nếu kết quả được ghi vào cơ sở dữ liệu hoặc gửi sang API, dịch vụ nhận vẫn phải kiểm tra quyền, quy tắc nghiệp vụ và ràng buộc dữ liệu của nó. Không dựa riêng vào `min_value`, `max_value` trên widget hoặc `type` của bộ chọn tệp.

Trong ví dụ, việc bấm nút chỉ phân tích và hiển thị. Nếu sau này thêm nút “Ghi đơn hàng”, hãy tách bước xác nhận ghi, dùng giao dịch và cơ chế chống ghi lặp phù hợp. Một lần rerun hoặc một lần bấm lại không nên tạo hai lần dữ liệu nghiệp vụ. Có thể nhận diện một lô nhập, nhưng tên tệp đơn thuần không đủ làm khóa chống trùng.

### Hạn chế loại tệp và đường đi dữ liệu

Chỉ nhận CSV vì đó là nhu cầu hiện tại. Không tự mở rộng sang tệp nén, bảng tính có nội dung thực thi hay đối tượng Python được tuần tự hóa. Nếu cần định dạng khác, xây dựng bộ phân tích và hợp đồng riêng, dùng thư viện phù hợp, rồi đánh giá tài nguyên và chính sách lưu trữ của định dạng đó.

Không đưa dữ liệu tải lên vào trình thông dịch, câu lệnh hệ điều hành hoặc đường dẫn do người dùng quyết định. Không lưu log nội dung CSV để “tiện gỡ lỗi”. Nếu cho xuất dữ liệu về phần mềm bảng tính, cần một chính sách xuất riêng cho các ô văn bản; kiểm tra nhập CSV và hiển thị bằng `st.dataframe` không tự giải quyết mọi cách phần mềm bên ngoài diễn giải tệp xuất.

Chốt rõ ai có thể tải tệp, ai có thể xem kết quả, dữ liệu tồn tại bao lâu và được xóa ở đâu. `session_state` chỉ hỗ trợ vòng đời giao diện, không phải một cơ chế bảo mật hay bằng chứng dữ liệu đã được xóa ở mọi lớp hạ tầng.

## 8. Sản phẩm mẫu: nghiệm thu màn hình nhập đơn hàng

Một nhân viên cần kiểm tra tệp `don-hang.csv` gồm ba bản ghi mẫu ở mục 1 trước khi nhập vào hệ thống bán hàng. Nhân viên chọn xem trước 1 bản ghi rồi bấm **Kiểm tra và tạo kết quả**. Sản phẩm hoàn chỉnh là tệp `app.py` ghép nguyên phần hàm ở mục 3 với phần giao diện ở mục 4, chạy bằng lệnh ở mục 6; không cần thêm bước ghi dữ liệu hoặc dịch vụ bên ngoài.

Đầu vào có `Sổ tay` với số lượng 2 và đơn giá 45.000 đồng, `Bút mực` với số lượng 3 và đơn giá 12.000 đồng, cùng `Bìa kẹp, khổ A4` với số lượng 1 và đơn giá 24.000 đồng. Sau khi xác nhận, màn hình cần có đủ các đầu ra sau:

| Thành phần đầu ra | Giá trị nghiệm thu |
|---|---|
| Thông báo | Tệp hợp lệ, đã tạo kết quả cho lần xác nhận này |
| Nhãn tệp | `don-hang.csv`, không lấy nhãn từ một lựa chọn chưa xác nhận khác |
| Thời điểm | Thời điểm chấp nhận thực tế ở UTC; không dùng thời điểm cố định trong mẫu |
| Số bản ghi hợp lệ | 3 |
| Số tên mặt hàng khác nhau | 3 |
| Tổng tiền toàn bộ tệp | `150,000` đồng |
| Phạm vi bảng | 1 trên 3 bản ghi, với `2025-03-01`, `Sổ tay`, số lượng 2, đơn giá 45.000, thành tiền 90.000 đồng |

Ba quyết định thiết kế tạo nên kết quả này:

1. **Hàm phân tích độc lập giao diện:** `parse_orders(bytes)` tạo bản ghi có kiểu sau khi kiểm tra xong từng trường. Vì không đọc widget hoặc phiên, hàm có thể được kiểm thử bằng fixture nhỏ và không cần mở trình duyệt.
2. **Tổng hợp trước khi cắt bảng:** `build_result` tính tổng từ toàn bộ `rows`, nhưng chỉ giữ phần xem trước trong kết quả. Nhờ đó thay số bản ghi xem trước không thay đổi số tiền, đồng thời hạn chế dữ liệu phải giữ trong phiên.
3. **Kết quả gắn với lần xác nhận:** nhãn tệp và thời điểm nằm cùng đối tượng kết quả; xóa kết quả trước lần xử lý kế tiếp. Nhờ vậy một lựa chọn chưa gửi không thay nhãn của kết quả cũ, còn một lần gửi sai không giữ lại thông báo thành công cũ.

**Nhánh ngoại lệ:** nhân viên thay ngày của bản ghi 2 bằng `2025-02-30` rồi xác nhận lại. `parse_orders` trả lỗi nghiệp vụ, không trả các bản ghi còn tốt; giao diện nêu bản ghi 2 và trường `ngay`, không hiển thị tổng 150.000 đồng của lần trước. Khi sửa về `2025-03-01` và xác nhận, ba chỉ số cùng bảng xuất hiện lại với thời điểm chấp nhận mới. Nếu chỉ chọn tệp sửa mà chưa bấm xác nhận, kết quả trước vẫn mang nhãn “lần xác nhận hợp lệ gần nhất”, đúng chính sách biểu mẫu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ đặt `type=["csv"]` rồi coi tệp đã hợp lệ | Bộ lọc chọn tệp không xác nhận mã hóa, tiêu đề hay giá trị; dữ liệu sai vẫn lọt vào phép tính | Luôn chuyển byte qua `parse_orders`; chỉ gọi `build_result` khi hàm trả về thành công |
| Đọc cùng một `UploadedFile` hai lần bằng `read()` và lần sau nhận dữ liệu rỗng | Con trỏ đã ở cuối luồng; tệp tốt có thể bị báo rỗng | Dùng `getvalue()` nhất quán sau kiểm tra `.size`, hoặc chủ động `seek(0)` nếu chọn cách đọc luồng |
| Tách mỗi dòng bằng `split(",")` | Dấu phẩy trong `"Bìa kẹp, khổ A4"` bị coi là cột mới, làm lệch dữ liệu | Dùng `csv.reader` với quy tắc dấu nháy; kiểm tra tiếp đúng 4 cột và tiêu đề đúng thứ tự |
| Dùng `float` cho số đồng hoặc chấp nhận `12.5` làm đơn giá | Trái hợp đồng số đồng nguyên và có nguy cơ đưa sai số số thực vào tiền | Kiểm tra chữ số và miền giá trị trước `int`; nếu cần tiền lẻ, đổi hợp đồng và quy tắc làm tròn trước khi đổi kiểu |
| Tính tổng từ `rows[:preview_count]` | Nhầm bảng xem trước với tập dữ liệu đã nhận; giảm số dòng xem trước làm giảm tổng | Tính tổng từ toàn bộ `rows`, chỉ cắt ở bước tạo `preview`; kiểm thử cùng tổng với hai kích thước xem trước |
| Lần gửi mới bị lỗi nhưng bảng thành công cũ vẫn hiện không có nhãn rõ ràng | Trạng thái phiên chưa được xóa hoặc nhãn lấy từ widget hiện tại; người dùng có thể tin đã nhận tệp mới | Xóa `RESULT_KEY` trước mỗi lần xử lý đã xác nhận; lưu tên tệp và thời điểm cùng kết quả, không ghép nhãn từ lựa chọn chưa gửi |
| In traceback hoặc nguyên ô lỗi ra màn hình, ghi toàn bộ CSV vào log | Trộn lỗi dữ liệu với chẩn đoán hệ thống, làm lộ dữ liệu không cần thiết | Với `InputProblem`, chỉ hiện thông báo trường và thứ tự bản ghi; với lỗi bất ngờ, hiện mã sự kiện và ghi log tối thiểu như mẫu |

## Bài thực hành

### Bài 1. Tổng hợp đúng khi giới hạn bảng xem trước

Cho tệp UTF-8 sau, dùng hợp đồng bốn cột gốc:

```csv
ngay,mat_hang,so_luong,don_gia
2025-04-01,Vở,4,15000
2025-04-02,Thước,2,8000
```

Viết kiểm thử gọi `parse_orders` và `build_result` với số bản ghi xem trước bằng 1. Đầu ra cần kiểm tra: số bản ghi, số tên mặt hàng khác nhau, tổng tiền toàn bộ tệp, số bản ghi trong bảng và thành tiền của dòng đầu. Không tính tổng bằng cách cộng bảng đã cắt.

### Bài 2. Phân biệt lỗi cấu trúc và lỗi giá trị

Xét ba tệp độc lập dưới đây. Mỗi dòng trong bảng là một tệp riêng, không ghép thành một lô nhập:

| Tệp | Nội dung sau tiêu đề `ngay,mat_hang,so_luong,don_gia` |
|---|---|
| A | Không có bản ghi dữ liệu |
| B | `2025-04-01,Vở,0,15000` |
| C | `2025-04-01,Vở,4` |

Viết ba kiểm thử mong đợi `InputProblem` và kiểm tra thông báo phù hợp: thiếu bản ghi, trường `so_luong`, hoặc cần đúng 4 cột. Giải thích vì sao không tệp nào được phép tạo tổng tiền. Các fixture chỉ cần nội dung nhỏ nêu trên.

### Bài 3. Kiểm chứng vòng đời kết quả trong phiên

Trong một phiên mới, dùng ba tệp UTF-8 có tiêu đề bốn cột gốc: `don-hang.csv` chứa ba bản ghi mẫu ở mục 1; `sai.csv` chỉ có bản ghi `2025-04-01,Vở,0,15000`; `don-hang-moi.csv` có nội dung giống `don-hang.csv`. Thực hiện lần lượt: (a) xác nhận `don-hang.csv`, xem trước 1; (b) chọn `sai.csv` nhưng chưa xác nhận; (c) xác nhận `sai.csv`; (d) xác nhận `don-hang-moi.csv`, đổi xem trước thành 2; (e) bấm nút xóa kết quả. Lập bảng năm bước ghi rõ nhãn tệp, tổng tiền hoặc trạng thái không có kết quả, và cảnh báo/lỗi nếu có. Nêu thêm một kiểm tra để bảo đảm không giữ byte CSV trong đối tượng `RESULT_KEY`.

### Bài 4. Mở rộng hợp đồng theo cửa hàng

Từ ứng dụng đã có, thêm một cột bắt buộc `cua_hang` ngay sau `ngay`, với các quy tắc:

- Tiêu đề mới là `ngay,cua_hang,mat_hang,so_luong,don_gia`.
- Cửa hàng chỉ nhận hai giá trị `HN` hoặc `HCM`, sau khi bỏ khoảng trắng hai đầu; không tự đổi chữ thường thành chữ hoa.
- Nếu bất kỳ bản ghi nào có mã cửa hàng khác hai giá trị này, từ chối toàn bộ tệp.
- Hiển thị tổng tiền theo từng cửa hàng bên cạnh tổng toàn bộ tệp. Số dòng xem trước vẫn không ảnh hưởng đến các tổng tiền.
- Giữ nguyên giới hạn byte, số bản ghi, số lỗi và cách xóa kết quả cũ khi xác nhận lại.

Dữ liệu thực hành:

```csv
ngay,cua_hang,mat_hang,so_luong,don_gia
2025-03-01,HN,Sổ tay,2,45000
2025-03-01,HCM,Bút mực,3,12000
2025-03-02,HN,"Bìa kẹp, khổ A4",1,24000
```

Bổ sung kiểm thử cho một mã cửa hàng thông thường nhưng không được hỗ trợ, chẳng hạn `DN`, và kiểm thử tổng khi chỉ xem trước 1 dòng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Tệp có 2 bản ghi, 2 tên hàng, tổng `4 × 15.000 + 2 × 8.000 = 76.000 đồng`. Bảng có 1 bản ghi với thành tiền 60.000 đồng. Có thể dùng kiểm thử sau; phần tổng cố ý không được lấy từ `preview`:

```python
def test_two_orders_with_one_preview():
    raw = (
        "ngay,mat_hang,so_luong,don_gia\n"
        "2025-04-01,Vở,4,15000\n"
        "2025-04-02,Thước,2,8000\n"
    ).encode("utf-8")
    result = app.build_result(app.parse_orders(raw), "thang-tu.csv", 1)
    assert result["row_count"] == 2
    assert result["product_count"] == 2
    assert result["total_vnd"] == 76_000
    assert len(result["preview"]) == 1
    assert result["preview"][0]["Thành tiền (đ)"] == 60_000
```

**Bài 2.** A thiếu bản ghi dù tiêu đề đúng; B có số lượng dưới miền cho phép; C thiếu cột nên phải dừng trước chuyển kiểu. Cả ba đều vi phạm hợp đồng nhận toàn bộ hoặc từ chối toàn bộ, vì vậy không được trả danh sách đã nhận hoặc tính tổng:

```python
@pytest.mark.parametrize("body, expected", [
    ("", "chưa có bản ghi"),
    ("2025-04-01,Vở,0,15000\n", "so_luong"),
    ("2025-04-01,Vở,4\n", "đúng 4 cột"),
])
def test_three_rejections(body, expected):
    raw = ("ngay,mat_hang,so_luong,don_gia\n" + body).encode("utf-8")
    with pytest.raises(app.InputProblem) as caught:
        app.parse_orders(raw)
    assert any(expected in message for message in caught.value.messages)
```

Hai đoạn kiểm thử trên dùng các import `pytest` và `app` như `test_app.py` ở mục 6; không thay hợp đồng của ứng dụng bằng hợp đồng năm cột của Bài 4.

**Bài 3.** Bảng mong đợi như sau:

| Bước | Nhãn và kết quả mong đợi | Lý do |
|---|---|---|
| a | `don-hang.csv`, 150.000 đồng, bảng 1/3 bản ghi | Lần xác nhận thành công lưu kết quả cùng nhãn và thời điểm |
| b | Vẫn `don-hang.csv`, 150.000 đồng, mang nhãn lần hợp lệ gần nhất | Biểu mẫu chưa gửi lựa chọn `sai.csv`, nên không thay kết quả đã chấp nhận |
| c | Không còn bảng/tổng; lỗi `so_luong` ở bản ghi 1 và trạng thái chưa có kết quả | Kết quả bị xóa trước xử lý; CSV sai không tạo kết quả mới |
| d | `don-hang-moi.csv`, 150.000 đồng, bảng 2/3 bản ghi | Một lần xác nhận hợp lệ mới lưu nhãn mới, tổng toàn bộ và phần xem trước tương ứng |
| e | Không có kết quả; lựa chọn tệp có thể vẫn còn | Nút xóa chỉ xóa đối tượng kết quả, không đặt lại widget |

Kiểm tra cấu trúc đối tượng kết quả chỉ có các khóa `filename`, `accepted_at`, `row_count`, `product_count`, `total_vnd`, `preview`; `preview` không quá số dòng yêu cầu và tối đa 100. Không thêm khóa raw byte hay toàn bộ `rows`. Đây là kiểm tra đối tượng ứng dụng lưu trong phiên, không phải khẳng định bộ đệm tải lên của hạ tầng đã được xóa.

**Bài 4.** Cần thay đồng bộ `EXPECTED_HEADER`, số cột mong đợi, phép tách ô, `Order`, nhánh tạo bản ghi đã nhận và bảng xem trước. Thêm trường kiểu `str` cho `cua_hang`; sau khi bỏ khoảng trắng, chỉ chấp nhận `store in {"HN", "HCM"}`. Thêm lỗi vào `row_problems` nếu mã không đạt và chỉ tạo bản ghi khi cả năm trường đều đúng. Không chỉ thêm cột vào giao diện vì hàm phân tích vẫn là ranh giới xác thực.

Trong `build_result` phiên bản năm cột, cộng theo cửa hàng từ toàn bộ `rows` trước khi tạo bảng xem trước:

```python
totals_by_store = {"HN": 0, "HCM": 0}
for row in rows:
    totals_by_store[row["cua_hang"]] += row["thanh_tien"]
```

Thêm `totals_by_store` vào dict trả về, thêm `Cửa hàng` vào từng dòng xem trước, rồi hiển thị hai tổng từ dict đã lưu. Đoạn trên chỉ là phần bổ sung cho mô hình đã được đổi sang năm cột, không chạy với `Order` bốn cột gốc. Kết quả mẫu phải là `HN = 114.000`, `HCM = 36.000`, tổng toàn bộ `150.000 đồng`, kể cả khi xem trước 1 dòng. Kiểm thử `HN` có khoảng trắng hai đầu vẫn được nhận; `hn` và `DN` đều bị từ chối vì không tự chuẩn hóa chữ hoa/thường. Khi một mã là `DN`, `parse_orders` phải ném `InputProblem`; không cửa hàng nào được coi là đã nhập và kết quả cũ phải biến mất sau xác nhận. Giữ lại các kiểm thử giới hạn byte, số bản ghi và bổ sung kiểm thử giới hạn số lỗi để việc mở rộng không nới lỏng hợp đồng cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `type=["csv"]` và MIME chưa đủ chứng minh tệp đáp ứng hợp đồng dữ liệu?
2. `getvalue()` khác `read()` ở điểm nào liên quan đến vị trí con trỏ, và vì sao vẫn phải giới hạn kích thước?
3. `strict=True` của `csv.reader` có thay thế được kiểm tra ngày và miền số lượng không? Vì sao?
4. Điều gì xảy ra với kết quả cũ khi người dùng chỉ chọn tệp khác, so với khi họ xác nhận một tệp sai?
5. Vì sao không dùng `st.cache_data` thay cho `st.session_state` một cách máy móc để lưu kết quả tải lên riêng của người dùng?
6. Vì sao giới hạn 1 MiB trong `parse_orders` chưa đủ thay cho giới hạn tải lên của máy chủ và hạ tầng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đây là thông tin hỗ trợ lựa chọn hoặc mô tả từ phía tải lên, không phải phép xác thực nội dung. Vẫn phải kiểm tra byte, mã hóa, cấu trúc, tiêu đề và từng trường trước khi tính toán.
2. `getvalue()` lấy byte không phụ thuộc vị trí con trỏ; `read()` đọc từ vị trí hiện tại nên lần đọc tiếp có thể rỗng. Lấy toàn bộ byte vẫn tốn bộ nhớ và có thể tạo thêm bản sao, nên cần giới hạn trước khi đọc và kiểm tra lại trong hàm phân tích.
3. Không. `strict=True` hỗ trợ phát hiện một số lỗi cú pháp CSV; ngày tồn tại, cột bắt buộc và miền số lượng là quy tắc nghiệp vụ do ứng dụng kiểm tra riêng.
4. Khi mới chọn, biểu mẫu chưa gửi nên vẫn hiện kết quả hợp lệ trước với nhãn cũ rõ ràng. Khi xác nhận tệp sai, code xóa `RESULT_KEY` trước xử lý rồi hiển thị lỗi; không còn bảng hoặc tổng của lần trước.
5. Cache có cách chia sẻ theo khóa và vòng đời khác trạng thái phiên. Đưa dữ liệu riêng tư vào cache mà chưa xét quyền, khóa và xóa dữ liệu có thể tạo hành vi không đúng mong đợi; ví dụ chỉ cần giữ kết quả gọn của phiên và xử lý khi xác nhận.
6. Kiểm tra Python diễn ra sau khi tệp đã qua bước tải lên; nó không chặn lượng dữ liệu hạ tầng đã phải nhận. Ngoài byte gốc còn có bộ đệm, chuỗi và bản ghi trong bộ nhớ, nên cần phối hợp giới hạn máy chủ, giới hạn ứng dụng và số phiên đồng thời.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố đúng mã hóa UTF-8, tiêu đề, đơn vị tiền, giới hạn 1 MiB và tối đa 5.000 bản ghi trên giao diện.
- [ ] Cấu hình giới hạn tải lên của Streamlit và hạ tầng phía trước, đồng thời giữ kiểm tra `.size` và `len(raw)` trong ứng dụng.
- [ ] Chấp nhận mẫu UTF-8 có và không có BOM; mẫu ba bản ghi cho tổng đúng 150.000 đồng.
- [ ] Từ chối tệp rỗng, chỉ có tiêu đề, sai số cột, ngày không tồn tại và số ngoài miền bằng `InputProblem`.
- [ ] Kiểm tra ranh giới byte và bản ghi bằng fixture nhỏ với giới hạn được hạ trong kiểm thử; không cần tạo tệp lớn.
- [ ] Xác nhận danh sách lỗi bị giới hạn; khi dừng ở 20 lỗi có thông báo phần còn lại chưa được kiểm tra.
- [ ] Đổi kích thước xem trước không đổi tổng tiền hoặc số bản ghi hợp lệ; kết quả lưu tối đa 100 dòng xem trước.
- [ ] Thử chọn tệp mới chưa xác nhận, xác nhận tệp sai và xóa kết quả; nhãn và bảng đều theo đúng chính sách phiên.
- [ ] Hiển thị dữ liệu tải lên bằng thành phần văn bản/bảng; không ghép HTML và không dùng tên tệp làm đường dẫn lưu.
- [ ] Không đưa CSV, nguyên ô lỗi hoặc traceback lên log/giao diện; lỗi hệ thống có mã sự kiện tra cứu được.
- [ ] Khóa phiên bản phụ thuộc đã kiểm thử, chạy bộ kiểm thử hàm và rà soát riêng luồng giao diện trước khi phát hành.

## Tổng kết

Điểm cốt lõi của một màn hình tải tệp đáng tin cậy là ranh giới chấp nhận dữ liệu. Tệp chỉ trở thành đầu vào nghiệp vụ sau khi qua đủ kiểm tra; kết quả chỉ được gắn với lần xác nhận đã hoàn tất; lỗi phải giúp sửa dữ liệu mà không làm lộ thông tin nội bộ.

## Tài liệu tham khảo

- [Streamlit: st.file_uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader): tra cứu kiểu `UploadedFile`, cách lấy byte, bộ lọc loại tệp và giới hạn tải lên.
- [Streamlit: Using forms](https://docs.streamlit.io/develop/concepts/architecture/forms): tra cứu cơ chế gom thay đổi widget và gửi biểu mẫu khi xác nhận.
- [Streamlit: st.session_state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state): tra cứu cách lưu/xóa kết quả theo phiên và giới hạn vòng đời trạng thái.
- [Python: csv — CSV File Reading and Writing](https://docs.python.org/3/library/csv.html): tra cứu `csv.reader`, dấu nháy, `strict`, xử lý xuống dòng và ngoại lệ `csv.Error`.
- [pytest: How to monkeypatch/mock modules and environments](https://docs.pytest.org/en/stable/how-to/monkeypatch.html): tra cứu thay hằng số trong phạm vi kiểm thử và khôi phục tự động để kiểm tra giới hạn bằng fixture nhỏ.
