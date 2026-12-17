# Xây dựng Interface hoặc Blocks trong Gradio với hợp đồng component đầu vào đầu ra

> **Trọng tâm bài học:** Xây dựng giao diện Gradio bằng hợp đồng rõ ràng giữa component, giá trị Python và callback, từ lúc nhập bảng đến lúc hiển thị kết quả hoặc báo lỗi. **Nguyên tắc cốt lõi:** Cấu hình giao diện không thay thế xác thực backend; mọi nhánh thành công phải trả đúng số lượng, thứ tự và kiểu giá trị đã công bố.

## Mục tiêu học tập

- Chọn `gr.Interface` hoặc `gr.Blocks` theo luồng tương tác cần xây dựng.
- Ánh xạ component đầu vào vào tham số hàm, kết quả hàm vào component đầu ra.
- Viết hợp đồng bao gồm kiểu dữ liệu, cấu trúc bảng, giá trị thiếu và cách báo lỗi.
- Tách phần xử lý dữ liệu khỏi phần phụ thuộc Gradio để dễ kiểm thử và tái sử dụng.

Một hàm Python lọc bảng dữ liệu có thể chạy đúng trong terminal nhưng vẫn thất bại khi được nối vào giao diện: ô số đang trống, bảng được chuyển thành danh sách thay vì `DataFrame`, hoặc hai kết quả bị trả ngược thứ tự. Để tránh những lỗi này, cần xem mỗi component là một ranh giới dữ liệu có hợp đồng rõ ràng, không chỉ là một phần tử trình bày.

Trong chương **Giao diện dữ liệu** của module **PYTHON_APPLICATION_DEVELOPMENT**, bài này xây dựng một công cụ lọc bảng bằng Gradio. Trọng tâm là nối giao diện web với hàm xử lý Python, xác định kiểu và ý nghĩa của dữ liệu đi qua ranh giới đó, rồi kiểm chứng các trường hợp bình thường, rỗng và sai dữ liệu. Đây là nền tảng để thay hàm xử lý nhỏ bằng một dịch vụ ứng dụng có truy vấn cơ sở dữ liệu hoặc gọi API sau này.

Người học cần biết hàm Python, ngoại lệ và các thao tác cơ bản với pandas.

## 1. Hợp đồng nằm ở đâu trong một ứng dụng Gradio?

### Từ trình duyệt đến hàm Python

Luồng xử lý cơ bản có thể hình dung như sau:

```mermaid
flowchart TD
    A["Thao tác gửi trên trình duyệt"] --> B["Component đầu vào: tiền xử lý"]
    B --> C["Callback nhận giá trị Python"]
    C --> D{"Hợp đồng nghiệp vụ hợp lệ?"}
    D -->|Có| E["Lõi xử lý: lọc và thống kê"]
    E --> F["Tuple kết quả đúng thứ tự outputs"]
    F --> G["Component đầu ra: hậu xử lý"]
    G --> H["Trình duyệt hiển thị kết quả"]
    D -->|Không| I["Adapter phát sinh gr.Error"]
    I --> J["Hiển thị lỗi, không công bố kết quả mới"]
```

Tiền xử lý chuyển dữ liệu giao diện thành giá trị mà callback sử dụng; hậu xử lý chuyển kết quả Python thành dạng trình duyệt hiển thị được. Không nên coi dữ liệu đi qua Gradio là luôn giữ nguyên dạng JSON ban đầu. Các component có quy tắc chuyển đổi riêng. [Giới thiệu component của Gradio](https://gradio.app/docs/gradio/introduction).

Có hai đối tượng rất dễ bị nhầm:

```python
bang = gr.Dataframe(type="pandas")
```

- `bang` là **đối tượng component**, được dùng khi khai báo giao diện và đăng ký sự kiện.
- Tham số mà callback nhận khi sự kiện chạy là **giá trị hiện tại của component**. Với cấu hình trên, đó là một `pandas.DataFrame`, không phải đối tượng `gr.Dataframe`.

Do đó, không lấy `bang.value` để đọc nội dung người dùng vừa chỉnh sửa trong trình duyệt. Hãy đưa `bang` vào `inputs` rồi nhận dữ liệu qua tham số của callback.

### Bốn phần của một hợp đồng

| Phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kiểu Python | Callback nhận và trả đối tượng gì? | Bảng vào là `pd.DataFrame`, số dòng ra là `int` |
| Cấu trúc | Dữ liệu có những trường nào? | Bắt buộc có hai cột `nhom`, `gia_tri` |
| Ý nghĩa và giới hạn | Giá trị nào hợp lệ? | `gia_tri` phải là số hữu hạn; không nhận ô thiếu |
| Hành vi | Rỗng, lỗi và nhiều kết quả được xử lý thế nào? | Không có dòng khớp thì trả bảng rỗng, số dòng bằng 0, trung bình không có giá trị |

Type hint chỉ mô tả ý định. Nó không tự kiểm tra dữ liệu lúc chạy, cũng không thay thế cấu hình `type` của component. Nhãn ô nhập giúp người dùng hiểu, nhưng không bảo đảm dữ liệu gửi tới backend đúng quy tắc nghiệp vụ.

### Một số component và kiểu dữ liệu liên quan

Bảng dưới đây mô tả cấu hình được nêu cụ thể, không phải toàn bộ khả năng của mỗi component.

| Cấu hình | Giá trị callback thường nhận | Điều cần quyết định thêm |
|---|---|---|
| `gr.Textbox()` | Chuỗi văn bản | Có chấp nhận chuỗi rỗng, cần `strip()` hay không |
| `gr.Number()` | Số hoặc `None` khi không có giá trị | Có cho phép âm, số vô hạn, giá trị thiếu hay không |
| `gr.Dropdown(type="value", multiselect=False)` | Giá trị lựa chọn hoặc `None` | Tập lựa chọn hợp lệ; nhãn hiển thị có khác mã xử lý không |
| `gr.Dataframe(type="pandas")` | `pd.DataFrame` | Cột bắt buộc, kiểu dữ liệu từng cột, số dòng tối đa |
| `gr.File(type="filepath", file_count="single")` | Đường dẫn tệp tải lên ở phía máy chủ hoặc `None` | Định dạng, dung lượng, schema bên trong và vòng đời tệp |

`Dropdown(type="index")` đổi hợp đồng sang chỉ số lựa chọn; `multiselect=True` đổi sang danh sách lựa chọn. Không đổi cấu hình này mà vẫn giữ nguyên callback đang chờ một mã chuỗi đơn. Với lựa chọn dạng `(nhãn, giá_trị)`, callback nhận phần giá trị khi dùng `type="value"`. [Tài liệu Dropdown](https://gradio.app/docs/gradio/dropdown).

`Number(precision=0)` có hành vi làm tròn và chuyển thành số nguyên. Nếu nghiệp vụ yêu cầu **từ chối** số lẻ thay vì làm tròn, phải kiểm tra giá trị gốc bằng quy tắc thích hợp; không dùng `precision=0` làm bằng chứng người dùng đã nhập số nguyên. [Tài liệu Number](https://gradio.app/docs/gradio/number).

## 2. Chọn Interface hay Blocks

### Interface: một hàm, một luồng chính

`gr.Interface` phù hợp khi người dùng điền dữ liệu, gửi một lần và nhận kết quả. Ba thành phần chính là `fn`, `inputs` và `outputs`. Với cách truyền danh sách thông thường, thứ tự đầu vào phải khớp tham số hàm; thứ tự đầu ra phải khớp các giá trị trả về. [Tài liệu Interface](https://gradio.app/docs/gradio/interface).

```python
# Sơ đồ ánh xạ, không phải chương trình đầy đủ.
demo = gr.Interface(
    fn=xu_ly,
    inputs=[bang, phep_loc, nguong],
    outputs=[ket_qua, so_dong, trung_binh, thong_bao],
)
```

Hợp đồng tương ứng là:

```text
xu_ly(gia_tri_bang, gia_tri_phep_loc, gia_tri_nguong)
    -> (bang_ket_qua, so_dong, trung_binh, thong_bao)
```

Tên biến giao diện hay nhãn tiếng Việt không quyết định thứ tự truyền tham số. Đổi chỗ `phep_loc` và `nguong` trong danh sách mà không đổi hàm là đổi hợp đồng.

### Blocks: tự thiết kế bố cục và các cạnh sự kiện

`gr.Blocks` phù hợp khi có nhiều nút, nhiều bước hoặc nhiều vùng giao diện. Việc đặt component vào `Row` hay `Column` chỉ quyết định bố cục. Dữ liệu chỉ được nối khi đăng ký sự kiện bằng `.click()` cùng `fn`, `inputs` và `outputs` cụ thể. [Hướng dẫn Blocks và event listener](https://gradio.app/guides/blocks-and-event-listeners).

| Nhu cầu | Lựa chọn khởi đầu |
|---|---|
| Một phép tính hoặc một mô hình, ít tùy chỉnh bố cục | `Interface` |
| Tách vùng nhập liệu và vùng kết quả, có nhiều thao tác | `Blocks` |
| Nạp tệp, chọn cột, phân tích rồi xuất kết quả | Thường thuận tiện hơn với `Blocks` |

Đây là lựa chọn về cách tổ chức tương tác, không phải lựa chọn thuật toán. Một hàm xử lý tốt có thể dùng lại ở cả hai cách dựng giao diện.

## 3. Xác định hợp đồng trước khi viết giao diện

Ta xây dựng công cụ lọc các phép đo không có đơn vị vật lý cụ thể. Mỗi dòng có nhãn `nhom` và một giá trị số `gia_tri`. Người dùng chọn phép so sánh và nhập ngưỡng.

Dữ liệu mẫu:

| nhom | gia_tri |
|---|---:|
| A | 10 |
| B | 20 |
| A | 30 |

### Hợp đồng đầu vào

| Đầu vào | Kiểu và quy tắc |
|---|---|
| Bảng | `pd.DataFrame`, có hai cột `nhom`, `gia_tri`; không có tên cột trùng; tối đa 10.000 dòng và 20 cột |
| `nhom` | Không thiếu; chuyển sang chuỗi, bỏ khoảng trắng hai đầu; sau chuẩn hóa không được rỗng |
| `gia_tri` | Chuyển được sang số thực hữu hạn; không nhận ô thiếu, `NaN` hoặc vô hạn |
| Phép lọc | Mã `ge` nghĩa là `>=`; mã `lt` nghĩa là `<` |
| Ngưỡng | Chuyển được sang số thực hữu hạn; không nhận `None` hoặc giá trị boolean |

Cột phụ được bỏ qua có chủ đích. Bảng không có dòng nhưng vẫn có đúng các cột bắt buộc được chấp nhận. Một dòng có ô trống là dữ liệu thiếu, không tự động tương đương với bảng không có dòng.

Giới hạn 10.000 dòng và 20 cột là giới hạn của ví dụ học tập, không phải giới hạn mặc định của Gradio. Nó được kiểm tra sau khi callback đã nhận bảng, nên không thay thế giới hạn dung lượng yêu cầu hoặc tài nguyên máy chủ.

### Hợp đồng đầu ra

Hàm thành công luôn trả đúng bốn giá trị:

| Vị trí | Giá trị Python | Component nhận |
|---:|---|---|
| 1 | `pd.DataFrame` có cột `nhom`, `gia_tri` | Bảng kết quả, chỉ đọc |
| 2 | `int` là số dòng sau lọc | Ô số dòng |
| 3 | `float` là trung bình sau lọc; `None` nếu không có dòng | Ô trung bình |
| 4 | `str` mô tả kết quả | Ô diễn giải, chỉ đọc |

Không có dòng khớp là kết quả hợp lệ, không phải lỗi. Trung bình của tập rỗng không được gán bằng 0, vì 0 có thể là kết quả thống kê thật. Trường hợp đầu vào không hợp lệ sẽ phát sinh ngoại lệ có kiểm soát thay vì trả một bộ kết quả giả.

## 4. Sản phẩm mẫu: bộ lọc bảng hoàn chỉnh với Interface

### Chuẩn bị môi trường

Tạo môi trường ảo và cài hai phụ thuộc trực tiếp. Chọn phiên bản Python tương thích với bản Gradio bạn sử dụng; cú pháp chú thích kiểu trong ví dụ cần Python 3.10 trở lên.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell dùng: .\.venv\Scripts\Activate.ps1
python -m pip install gradio pandas
```

Lưu chương trình dưới đây thành `app.py`, rồi chạy `python app.py` và mở địa chỉ mà chương trình in ra. Khi đưa vào dự án, hãy khóa các phiên bản phụ thuộc đã kiểm chứng để các máy phát triển và môi trường triển khai dùng cùng một bộ thư viện. Không trộn ví dụ từ nhiều đời API Gradio mà không đối chiếu tài liệu tương ứng.

```python
import logging
import math

import gradio as gr
import pandas as pd


logger = logging.getLogger(__name__)
COT_BAT_BUOC = ["nhom", "gia_tri"]
CAC_PHEP_LOC = [
    ("Lớn hơn hoặc bằng ngưỡng", "ge"),
    ("Nhỏ hơn ngưỡng", "lt"),
]


class DuLieuKhongHopLe(ValueError):
    """Lỗi đầu vào mà người dùng có thể sửa."""


def du_lieu_mau() -> pd.DataFrame:
    # Tạo bảng mới, không dùng bảng toàn cục có thể bị sửa giữa các lượt gọi.
    return pd.DataFrame({"nhom": ["A", "B", "A"], "gia_tri": [10, 20, 30]})


def loc_du_lieu(
    bang: pd.DataFrame,
    phep_loc: str | None,
    nguong: float | None,
) -> tuple[pd.DataFrame, int, float | None, str]:
    """Lõi xử lý; không truy cập component và không phụ thuộc API Gradio."""
    if not isinstance(bang, pd.DataFrame):
        raise DuLieuKhongHopLe("Đầu vào bảng phải là một DataFrame.")
    if len(bang) > 10_000 or len(bang.columns) > 20:
        raise DuLieuKhongHopLe("Chỉ nhận tối đa 10.000 dòng và 20 cột.")
    if bang.columns.has_duplicates:
        raise DuLieuKhongHopLe("Tên cột trong bảng không được trùng nhau.")
    if not set(COT_BAT_BUOC).issubset(bang.columns):
        raise DuLieuKhongHopLe("Bảng cần có đủ hai cột nhom và gia_tri.")
    if phep_loc not in ("ge", "lt"):
        raise DuLieuKhongHopLe("Hãy chọn một phép lọc hợp lệ.")
    if nguong is None or isinstance(nguong, bool):
        raise DuLieuKhongHopLe("Hãy nhập ngưỡng dạng số hữu hạn.")
    try:
        moc = float(nguong)
    except (TypeError, ValueError, OverflowError):
        raise DuLieuKhongHopLe("Ngưỡng không chuyển được thành số.") from None
    if not math.isfinite(moc):
        raise DuLieuKhongHopLe("Ngưỡng phải là số hữu hạn.")

    # Chỉ lấy các cột đã công bố; không sửa bảng đầu vào.
    sach = bang.loc[:, COT_BAT_BUOC].copy()
    nhan = sach["nhom"].fillna("").astype(str).str.strip()
    if nhan.eq("").any():
        raise DuLieuKhongHopLe("Cột nhom có ô thiếu hoặc nhãn rỗng.")

    try:
        gia_tri = pd.to_numeric(sach["gia_tri"], errors="coerce").astype(float)
    except (TypeError, ValueError, OverflowError):
        raise DuLieuKhongHopLe("Cột gia_tri không chuyển được thành số.") from None
    if gia_tri.isna().any() or not gia_tri.map(math.isfinite).all():
        raise DuLieuKhongHopLe("Cột gia_tri chỉ nhận số hữu hạn, không để trống.")

    sach["nhom"] = nhan
    sach["gia_tri"] = gia_tri
    mat_na = gia_tri.ge(moc) if phep_loc == "ge" else gia_tri.lt(moc)
    ket_qua = sach.loc[mat_na].reset_index(drop=True)
    so_dong = len(ket_qua)

    if so_dong == 0:
        return ket_qua, 0, None, "Không có dòng nào thỏa điều kiện."

    trung_binh = float(ket_qua["gia_tri"].mean())
    if not math.isfinite(trung_binh):
        raise DuLieuKhongHopLe("Độ lớn dữ liệu vượt khả năng tính trung bình của ví dụ.")
    return (
        ket_qua,
        so_dong,
        trung_binh,
        f"Giữ {so_dong}/{len(sach)} dòng; thống kê tính trên các dòng đã lọc.",
    )


def goi_tu_giao_dien(bang, phep_loc, nguong):
    """Adapter: chuyển lỗi nghiệp vụ thành thông báo phù hợp với giao diện."""
    try:
        return loc_du_lieu(bang, phep_loc, nguong)
    except DuLieuKhongHopLe as exc:
        raise gr.Error(str(exc)) from None
    except Exception:
        logger.exception("Lỗi ngoài dự kiến khi lọc bảng")
        raise gr.Error("Không thể xử lý bảng lúc này. Hãy thử lại hoặc báo người quản trị.") from None


demo = gr.Interface(
    fn=goi_tu_giao_dien,
    inputs=[
        gr.Dataframe(
            value=du_lieu_mau(),
            headers=COT_BAT_BUOC,
            datatype=["str", "number"],
            type="pandas",
            interactive=True,
            label="Bảng phép đo",
        ),
        gr.Dropdown(
            choices=CAC_PHEP_LOC,
            value="ge",
            type="value",
            multiselect=False,
            label="Phép lọc",
        ),
        gr.Number(value=20, label="Ngưỡng"),
    ],
    outputs=[
        gr.Dataframe(type="pandas", interactive=False, label="Bảng sau lọc"),
        gr.Number(precision=0, interactive=False, label="Số dòng"),
        gr.Number(
            interactive=False,
            placeholder="Không có giá trị",
            label="Trung bình",
        ),
        gr.Textbox(interactive=False, label="Diễn giải"),
    ],
    title="Lọc bảng phép đo",
    description="Hai cột bắt buộc: nhom và gia_tri. Kết quả thuộc lần gửi gần nhất.",
    live=False,
)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    demo.launch(server_name="127.0.0.1", share=False)
```

### Những điểm đáng chú ý

**Lõi và adapter làm hai việc khác nhau.** `loc_du_lieu` không biết người gọi là Gradio, CLI hay một bộ kiểm thử. `goi_tu_giao_dien` hiểu cách chuyển ngoại lệ nghiệp vụ thành lỗi giao diện. `gr.Error` phải được `raise` để dừng nhánh thực thi và hiển thị thông báo. Không `return gr.Error(str(exc))` vào vị trí một bảng hoặc một ô số. [Tài liệu Error](https://gradio.app/docs/gradio/error).

**Quy tắc bảng được kiểm tra ở backend.** `type="pandas"` chọn dạng giá trị Python; `datatype` hỗ trợ cách nhập và trình bày ô. Cả hai không thay thế kiểm tra tên cột, ô thiếu hay tính hữu hạn trong hàm xử lý. `headers` cũng không phải một bộ xác thực schema hoàn chỉnh. [Tài liệu Dataframe](https://gradio.app/docs/gradio/dataframe).

**Mọi nhánh thành công có cùng hình dạng.** Nhánh không có dòng vẫn trả bốn vị trí. Nếu chỉ trả `"Không có dữ liệu"`, các component còn lại không nhận được bộ giá trị đúng hợp đồng.

**Bảng đầu vào không bị sửa tại chỗ.** Hàm chọn cột rồi `.copy()`, sau đó mới chuẩn hóa. Điều này giúp chạy lại với cùng dữ liệu cho kết quả dễ dự đoán, tránh vô tình thay đổi một đối tượng mà phần khác đang dùng.

**Không có kết quả không đồng nghĩa với lỗi.** Khi lọc mẫu với `ge` và ngưỡng `20`, kết quả gồm hai dòng có giá trị `20`, `30`, số dòng bằng `2`, trung bình bằng `25.0`. Với ngưỡng `100`, bảng kết quả rỗng, số dòng bằng `0`, trung bình trả `None` để ô số không giữ thống kê của lượt thành công trước.

**Lỗi không được ngụy trang thành thành công.** Không dùng `except Exception: return bảng_rỗng, 0, 0, "Xong"`. Cách đó khiến lỗi lập trình, lỗi dịch vụ và kết quả rỗng trông giống nhau. Trong ví dụ, lỗi bất ngờ được ghi log phía máy chủ, còn giao diện nhận thông báo chung không chứa traceback hay dữ liệu đầu vào. Khi callback phát sinh lỗi, đừng coi các ô kết quả cũ là kết quả mới; đó vẫn có thể là dữ liệu của lần chạy trước.

`live=False` yêu cầu gửi chủ động thay vì tính lại với mỗi thay đổi đầu vào. Đây là lựa chọn dễ kiểm soát cho ví dụ; không nên tự bật chạy liên tục khi callback thực hiện truy vấn tốn kém hoặc có tác dụng ghi dữ liệu.

## 5. Dựng lại cùng hợp đồng bằng Blocks

Giữ nguyên phần import, hằng số, lớp ngoại lệ và các hàm của ví dụ trước. **Thay toàn bộ phần từ dòng bắt đầu `demo = gr.Interface(` đến hết tệp** bằng đoạn dưới. Không giữ cả hai lệnh `launch()` trong cùng chương trình.

```python
with gr.Blocks() as demo:
    gr.Markdown("# Lọc bảng phép đo")
    gr.Markdown(
        "Nhập bảng, chọn điều kiện rồi bấm **Lọc dữ liệu**. "
        "Các ô kết quả thuộc lần chạy gần nhất."
    )

    with gr.Row():
        with gr.Column():
            bang_nhap = gr.Dataframe(
                value=du_lieu_mau(),
                headers=COT_BAT_BUOC,
                datatype=["str", "number"],
                type="pandas",
                interactive=True,
                label="Bảng phép đo",
            )
            phep_loc = gr.Dropdown(
                choices=CAC_PHEP_LOC,
                value="ge",
                type="value",
                multiselect=False,
                label="Phép lọc",
            )
            nguong = gr.Number(value=20, label="Ngưỡng")
            nut_loc = gr.Button("Lọc dữ liệu")

        with gr.Column():
            bang_ra = gr.Dataframe(
                type="pandas", interactive=False, label="Bảng sau lọc"
            )
            so_dong = gr.Number(
                precision=0, interactive=False, label="Số dòng"
            )
            trung_binh = gr.Number(
                interactive=False,
                placeholder="Không có giá trị",
                label="Trung bình",
            )
            thong_bao = gr.Textbox(interactive=False, label="Diễn giải")

    nut_loc.click(
        fn=goi_tu_giao_dien,
        inputs=[bang_nhap, phep_loc, nguong],
        outputs=[bang_ra, so_dong, trung_binh, thong_bao],
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    demo.launch(server_name="127.0.0.1", share=False)
```

Luồng dữ liệu lúc này là một cạnh sự kiện rõ ràng:

```text
nut_loc.click
    |
    +-- đọc: bang_nhap, phep_loc, nguong
    |
    +-- gọi: goi_tu_giao_dien(bảng, mã_phép_lọc, ngưỡng)
    |
    +-- ghi: bang_ra, so_dong, trung_binh, thong_bao
```

Hàm được truyền dưới dạng `fn=goi_tu_giao_dien`, không phải `fn=goi_tu_giao_dien(bang_nhap, phep_loc, nguong)`. Cách thứ hai gọi hàm ngay lúc dựng ứng dụng bằng các đối tượng component thay vì đăng ký hàm để chạy khi người dùng bấm nút.

Một component có thể là output của sự kiện trước và input của sự kiện sau. Ví dụ, bảng đã làm sạch có thể là đầu vào cho bước vẽ biểu đồ. Tuy vậy, hai nút cùng được tạo trong một `Blocks` không tự tạo thứ tự chạy. Nếu bước sau bắt buộc chờ bước trước, cần mô tả quan hệ phụ thuộc bằng chuỗi sự kiện phù hợp hoặc gom thao tác phụ thuộc vào một callback. Đừng dựa vào vị trí hai nút trên màn hình.

Khi nhiều thao tác cùng ghi vào một vùng kết quả, hãy quyết định rõ kết quả nào còn hợp lệ sau khi đầu vào thay đổi. Với phân tích kéo dài, cần quản lý lượt yêu cầu và điều phối tài nguyên; một kết quả hoàn tất muộn có thể không còn tương ứng với dữ liệu người dùng đang xem.

## 6. Mở rộng hợp đồng mà không làm luồng dữ liệu mơ hồ

### Một output và nhiều output là hai hình dạng khác nhau

Với một component bảng, hãy trả giá trị bảng trực tiếp:

```python
# Đoạn minh họa: chỉ có một output là component bảng.
def chi_tra_bang(bang):
    return bang.head(5)
```

Với nhiều component, dùng một tuple có số phần tử và thứ tự khớp `outputs`. Danh sách các dòng của một bảng vẫn là **một giá trị bảng**, không phải mặc nhiên mỗi dòng là một output. Chọn `pd.DataFrame` trong ví dụ giúp biểu đạt ý định rõ hơn khi kết hợp bảng với các giá trị thống kê.

Không ghép số thành chuỗi để gửi vào `gr.Number`, chẳng hạn `"25 đơn vị"`. Hãy trả `25.0` cho ô số và đặt đơn vị vào `label` hoặc ô diễn giải. Tương tự, một chuỗi JSON không tự biến thành bảng đúng schema chỉ vì được trả cho component bảng.

### Giá trị và cấu hình component không phải một thứ

Giả sử người dùng tải một bảng bất kỳ, rồi ứng dụng cần cập nhật các cột có thể chọn. Trả chuỗi `"gia_tri"` chỉ cập nhật lựa chọn hiện tại; nó không công bố một danh sách lựa chọn mới. Có thể trả một cấu hình `Dropdown` mới về đúng component đích:

```python
# Đoạn mở rộng riêng, chưa được nối vào ứng dụng ở trên.
def cau_hinh_cot(bang: pd.DataFrame):
    cac_cot = [str(cot) for cot in bang.columns]
    return gr.Dropdown(
        choices=cac_cot,
        value=cac_cot[0] if cac_cot else None,
        interactive=bool(cac_cot),
    )

# Trong một Blocks, khi bang_nhap và chon_cot đã được tạo:
# bang_nhap.change(cau_hinh_cot, inputs=bang_nhap, outputs=chon_cot)
```

Đây là cập nhật cấu hình của component có sẵn, không phải tạo một dropdown mới trên bố cục mỗi lần người dùng thao tác. Cần cập nhật cả `choices` lẫn `value` để không giữ lựa chọn đã không còn tồn tại. Nếu chuẩn hóa tên cột thành chuỗi, phải kiểm tra va chạm tên và áp dụng cùng phép chuẩn hóa cho bảng trước khi dùng tên được chọn để truy cập cột. Cách trả cấu hình component được mô tả trong [hướng dẫn cập nhật component](https://gradio.app/guides/blocks-and-event-listeners#updating-component-configurations).

Chọn sự kiện cũng là một phần hợp đồng hành vi: `.click()` đợi thao tác chủ động; `.change()` có thể phản ứng với thay đổi giá trị do người dùng hoặc do một callback khác. Không nối các sự kiện ghi ngược vào nhau mà không xét nguy cơ kích hoạt vòng lặp. Tra danh sách sự kiện của đúng component thay vì giả định component nào cũng có cùng phương thức.

### Khi thêm tệp CSV

`gr.File(type="filepath", file_count="single", file_types=[".csv"])` cung cấp đường dẫn tệp ở phía máy chủ, không phải đường dẫn gốc trên máy người dùng. Với `type="binary"`, hợp đồng chuyển sang bytes; với nhiều tệp, phải xử lý danh sách. Vì vậy không viết callback đòi bytes rồi nối với cấu hình `filepath`. [Tài liệu File](https://gradio.app/docs/gradio/file).

Để mở rộng bài mẫu, hãy thêm một bước chuyển đổi rõ ràng:

```text
File upload -> kiểm tra tệp -> đọc CSV -> DataFrame đúng schema
                                      -> loc_du_lieu(bang, phep_loc, nguong)
```

Bước đọc cần quy định encoding, dấu phân cách, giới hạn số dòng/cột và hành vi khi CSV lỗi. Bộ lọc đuôi `.csv` không chứng minh nội dung hợp lệ. Không đọc toàn bộ một tệp lớn rồi mới mong giới hạn dòng trong hàm lọc bảo vệ được bộ nhớ.

Nếu có output tải xuống, chỉ trả đường dẫn tới tệp do ứng dụng tạo hoặc đã kiểm soát. Không nối một `Textbox` nhận đường dẫn tùy ý của người dùng trực tiếp vào output `File`. Giới hạn `allowed_paths` thật hẹp, đặt giới hạn tải lên như `max_file_size` khi triển khai có upload và có chính sách dọn tệp tạm. Tệp đã được phục vụ qua cache không nên được xem như một kho bí mật riêng của phiên. [Hướng dẫn bảo mật và truy cập tệp](https://gradio.app/guides/file-access).

### Khi cần giữ dữ liệu qua nhiều bước

Bài mẫu tính lại từ toàn bộ đầu vào ở mỗi lần gửi nên không cần trạng thái riêng. Nếu sau này tách thành “Nạp bảng” rồi “Phân tích”, có thể dùng `gr.State` làm đầu vào/đầu ra ẩn giữa các callback. Giá trị trạng thái phải sao chép sâu được; đây không phải nơi đặt một kết nối cơ sở dữ liệu hay một khóa đồng bộ. [Tài liệu State](https://gradio.app/docs/gradio/state).

Không lưu bảng người dùng vừa tải lên vào một biến toàn cục như `bang_hien_tai` rồi mặc định nó thuộc riêng người dùng đó. Biến toàn cục được dùng chung trong tiến trình; session state được phân tách theo phiên và không thay thế cơ sở dữ liệu lưu lâu dài. Với dữ liệu cần tồn tại sau khi phiên kết thúc hoặc cần kiểm soát quyền truy cập, hãy thiết kế lưu trữ phía backend riêng. [Hướng dẫn quản lý trạng thái](https://gradio.app/guides/state-in-blocks).

## 7. Kiểm chứng bằng hợp đồng thay vì chỉ nhìn giao diện

### Kiểm thử lõi độc lập

Có thể kiểm tra hàm xử lý mà không khởi động máy chủ Gradio. Ví dụ dưới đây giả sử các định nghĩa của `app.py` đã có sẵn hoặc đã được import:

```python
mau = du_lieu_mau()
ban_dau = mau.copy(deep=True)

bang, n, tb, mo_ta = loc_du_lieu(mau, "ge", 20)
assert list(bang.columns) == ["nhom", "gia_tri"]
assert bang["gia_tri"].tolist() == [20.0, 30.0]
assert n == 2
assert math.isclose(tb, 25.0)
assert isinstance(mo_ta, str)
pd.testing.assert_frame_equal(mau, ban_dau)

bang, n, tb, _ = loc_du_lieu(mau, "ge", 100)
assert bang.empty
assert n == 0
assert tb is None

rong = pd.DataFrame(columns=["nhom", "gia_tri"])
bang, n, tb, _ = loc_du_lieu(rong, "lt", 0)
assert bang.empty and n == 0 and tb is None

try:
    loc_du_lieu(mau, "khong-hop-le", 20)
except DuLieuKhongHopLe:
    pass
else:
    raise AssertionError("Phải từ chối mã phép lọc không hợp lệ")
```

Các kiểm tra này xác nhận giá trị, schema, nhánh rỗng và việc không làm biến đổi đầu vào. Chúng chưa chứng minh rằng cấu hình component và đăng ký sự kiện đã đúng.

### Kiểm thử nối giao diện

Thực hiện thêm các ca sau trong ứng dụng:

| Thao tác | Kết quả cần quan sát |
|---|---|
| Giữ dữ liệu mẫu, chọn `>=`, ngưỡng `20` | Hai dòng `20`, `30`; số dòng `2`; trung bình `25` |
| Chọn `<`, ngưỡng `20` | Một dòng `10`; trung bình `10` |
| Chọn `>=`, ngưỡng `100` sau một lượt có kết quả | Bảng rỗng; số dòng `0`; ô trung bình không giữ `25` |
| Xóa ngưỡng rồi gửi | Báo cần nhập ngưỡng; không coi dữ liệu cũ là kết quả mới |
| Để trống một nhãn nhóm rồi gửi | Báo nhãn rỗng hoặc thiếu |
| Gửi bảng thiếu `gia_tri` qua phép gọi lõi | Ngoại lệ nghiệp vụ, không tự điền cột bằng 0 |
| Sửa dữ liệu nhưng chưa bấm nút trong Blocks | Chưa chạy lại; phần kết quả vẫn thuộc lượt trước |

Một số ô nhập có thể chặn sớm ký tự sai. Vì thế ca `gia_tri="abc"`, `NaN`, vô hạn, thiếu cột hoặc quá số dòng vẫn cần kiểm tra trực tiếp ở backend. Giao diện không cho gõ một giá trị không có nghĩa backend được miễn xác thực giá trị đó.

Khi thêm trạng thái hoặc tệp, kiểm tra thêm hai phiên độc lập: dữ liệu của phiên thứ nhất không được xuất hiện trong kết quả phiên thứ hai. Khi thêm gọi API hoặc cơ sở dữ liệu, kiểm tra cả lỗi dịch vụ và thời gian chờ; không chỉ kiểm tra một bảng hợp lệ trên máy cá nhân.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể có | Cách sửa theo hợp đồng |
|---|---|---|
| Hàm nhận chuỗi vào vị trí ngưỡng | Thứ tự `inputs` không khớp chữ ký hàm | Dùng thứ tự `[bang, phep_loc, nguong]` khớp chữ ký `loc_du_lieu`; đổi tên tham số không sửa được ánh xạ sai |
| Không gọi được `.columns` | Callback nhận list/array hoặc nhận nhầm component | Đặt `Dataframe(type="pandas")`, truyền component vào `inputs` và nhận giá trị qua tham số thay vì gọi hàm ngay khi dựng UI |
| Gửi dữ liệu nhưng không có gì chạy | Chỉ tạo component, chưa nối sự kiện trong Blocks | Đăng ký `nut_loc.click` với callback, ba component đầu vào và bốn component đầu ra như mục 5; bố cục không tự nối dữ liệu |
| Lỗi xuất hiện ngay lúc khởi động | Gọi hàm thay vì truyền hàm cho `fn` | Sai: `fn=goi_tu_giao_dien(bang_nhap, phep_loc, nguong)`; đúng: `fn=goi_tu_giao_dien` |
| Bảng kết quả hiển thị sai hoặc ô số lỗi | Đảo thứ tự tuple, trả chuỗi vào ô số | Đối chiếu từng vị trí `return` với từng component trong `outputs` |
| Chỉ nhánh rỗng bị lỗi | Nhánh đó trả thiếu giá trị | Giữ cùng số lượng output ở mọi nhánh thành công |
| Dropdown giữ cột không còn tồn tại | Chỉ đổi choices hoặc chỉ đổi value | Cập nhật đồng thời danh sách và lựa chọn hợp lệ |
| Dữ liệu người này ảnh hưởng người khác | Dùng biến toàn cục cho dữ liệu phiên | Truyền dữ liệu rõ ràng hoặc dùng trạng thái theo phiên phù hợp |
| Lỗi lập trình bị hiểu là không có dữ liệu | Bắt mọi ngoại lệ rồi trả kết quả rỗng | Tách lỗi nghiệp vụ và lỗi hệ thống; báo lỗi và ghi log đúng nơi |

Khi tích hợp vào ứng dụng Python lớn hơn, hãy giữ hướng phụ thuộc: giao diện gọi tầng ứng dụng, tầng ứng dụng thực thi nghiệp vụ và truy cập dịch vụ cần thiết. Component không phải mô hình dữ liệu nghiệp vụ, cũng không phải bộ phân quyền. Việc ẩn một nút hoặc đặt output `interactive=False` phục vụ trải nghiệm sử dụng, không thay thế kiểm tra quyền ở backend.

## Bài thực hành

Các bài độc lập với nhau; dùng hợp đồng và các hàm đã công bố trong sản phẩm mẫu, không cần lời giải của bài trước. Những bộ dữ liệu dưới đây chỉ phục vụ kiểm tra hành vi ứng dụng.

### Bài 1 — Đối chiếu ánh xạ trên dữ liệu hợp lệ

Đầu vào là `pd.DataFrame({"nhom": ["A", "B", "A"], "gia_tri": [12, 18, 24]})`, mã phép lọc `"lt"`, ngưỡng `18`. Gọi `loc_du_lieu` và viết các assertion kiểm tra bảng, số dòng, trung bình, thông báo cùng việc bảng đầu vào không bị sửa. Đầu ra cần nộp là đoạn kiểm thử và bảng ánh xạ bốn vị trí trả về sang bốn component tương ứng; không chỉ chụp màn hình kết quả.

### Bài 2 — Phân biệt bảng rỗng và ô thiếu

Xét riêng hai đầu vào: (a) `pd.DataFrame(columns=["nhom", "gia_tri", "ghi_chu"])`; (b) `pd.DataFrame({"nhom": ["A"], "gia_tri": [None]})`. Cả hai dùng phép lọc `"lt"` và ngưỡng `0`. Viết kiểm thử cho từng đầu vào, xác định schema kết quả, số dòng, trung bình hoặc loại ngoại lệ phải nhận. Giải thích vì sao không thể xử lý cả hai bằng cách thay dữ liệu thiếu thành 0.

### Bài 3 — Kiểm tra các ranh giới bị từ chối

Mỗi dòng sau là một ca riêng, không cộng dồn lỗi từ dòng trước:

| Ca | Bảng đầu vào | Phép lọc | Ngưỡng |
|---|---|---|---|
| 1 | `pd.DataFrame({"nhom": ["  "], "gia_tri": [10]})` | `"ge"` | `0` |
| 2 | `pd.DataFrame({"nhom": ["A"], "gia_tri": ["abc"]})` | `"ge"` | `0` |
| 3 | `pd.DataFrame({"nhom": ["A"], "gia_tri": [float("inf")]})` | `"ge"` | `0` |
| 4 | `pd.DataFrame({"nhom": ["A"], "gia_tri": [10]})` | `"ge"` | `None` |
| 5 | `pd.DataFrame({"nhom": ["A"], "gia_tri": [10]})` | `"ge"` | `True` |
| 6 | `pd.DataFrame({"nhom": ["A"], "gia_tri": [10]})` | `"eq"` | `10` |

Đầu ra cần nộp là vòng kiểm thử chứng minh cả sáu lời gọi lõi đều phát sinh `DuLieuKhongHopLe`, kèm giải thích lớp adapter phải làm gì với các lỗi đó. Không bắt `Exception` trong kiểm thử để cho mọi lỗi lập trình vô tình được tính là đạt.

### Bài 4 — Thiết kế Blocks có hai hành động

Dựng một giao diện mới dùng dữ liệu khởi tạo `pd.DataFrame({"nhom": ["C", "D", "C"], "gia_tri": [-5, 0, 5]})`, dropdown mã `"ge"`/`"lt"`, ngưỡng ban đầu `0` và hai nút **Lọc** / **Xóa kết quả**. Nút Lọc gọi adapter đã cho. Nút Xóa kết quả chỉ làm rỗng bảng đầu ra, đặt số dòng `0`, trung bình `None`, diễn giải `"Chưa chạy."`; không thay đổi ba đầu vào.

Đầu ra cần nộp là phần dựng Blocks, callback xóa và hai đăng ký sự kiện, có đủ bốn output theo hợp đồng. Kiểm tra tuần tự: lọc `ge, 0`; xóa; lọc `lt, 0`. Ghi kết quả mong đợi từng bước và chứng minh sửa ô nhập chưa tự gọi hàm. Bài chỉ xét thao tác tuần tự, không giả định nút xóa có thể hủy một yêu cầu đang chạy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chỉ dòng `A, 12` thỏa điều kiện nhỏ hơn `18`; giá trị bằng ngưỡng không được giữ vì phép lọc là `lt`.

```python
du_lieu = pd.DataFrame({"nhom": ["A", "B", "A"], "gia_tri": [12, 18, 24]})
ban_sao = du_lieu.copy(deep=True)
bang, n, tb, mo_ta = loc_du_lieu(du_lieu, "lt", 18)
mong_doi = pd.DataFrame({"nhom": ["A"], "gia_tri": [12.0]})
pd.testing.assert_frame_equal(bang, mong_doi)
assert n == 1
assert math.isclose(tb, 12.0)
assert mo_ta == "Giữ 1/3 dòng; thống kê tính trên các dòng đã lọc."
pd.testing.assert_frame_equal(du_lieu, ban_sao)
```

Ánh xạ lần lượt là `bang → Dataframe`, `n → Number số dòng`, `tb → Number trung bình`, `mo_ta → Textbox diễn giải`. Thứ tự này do `outputs` quy định, không do tên biến Python hay nhãn hiển thị quyết định.

**Bài 2.** Bảng rỗng vẫn có schema hợp lệ; cột phụ bị bỏ qua. Một dòng có `gia_tri=None` lại là một quan sát không hợp lệ, không được tự biến thành phép đo bằng 0.

```python
rong = pd.DataFrame(columns=["nhom", "gia_tri", "ghi_chu"])
bang, n, tb, mo_ta = loc_du_lieu(rong, "lt", 0)
assert list(bang.columns) == ["nhom", "gia_tri"]
assert bang.empty and n == 0 and tb is None
assert mo_ta == "Không có dòng nào thỏa điều kiện."

thieu = pd.DataFrame({"nhom": ["A"], "gia_tri": [None]})
try:
    loc_du_lieu(thieu, "lt", 0)
except DuLieuKhongHopLe as exc:
    assert "số hữu hạn" in str(exc)
else:
    raise AssertionError("Ô thiếu phải bị từ chối")
```

`None` ở đầu ra trung bình diễn đạt không có thống kê; `None` ở đầu vào một phép đo biểu thị thiếu dữ liệu. Hai giá trị giống nhau về biểu diễn nhưng khác vai trò trong hợp đồng.

**Bài 3.** Lần lượt phải từ chối nhãn rỗng sau `strip()`, chuỗi không chuyển được thành số, vô hạn, ngưỡng thiếu, ngưỡng boolean và mã phép lọc ngoài tập cho phép. Có thể biểu diễn sáu ca kiểm thử như sau:

```python
hop_le = pd.DataFrame({"nhom": ["A"], "gia_tri": [10]})
cac_ca = [
    (pd.DataFrame({"nhom": ["  "], "gia_tri": [10]}), "ge", 0),
    (pd.DataFrame({"nhom": ["A"], "gia_tri": ["abc"]}), "ge", 0),
    (pd.DataFrame({"nhom": ["A"], "gia_tri": [float("inf")]}), "ge", 0),
    (hop_le, "ge", None),
    (hop_le, "ge", True),
    (hop_le, "eq", 10),
]
for thu_tu, (bang, phep, moc) in enumerate(cac_ca, start=1):
    try:
        loc_du_lieu(bang, phep, moc)
    except DuLieuKhongHopLe:
        pass
    else:
        raise AssertionError(f"Ca {thu_tu} phải bị từ chối")
```

Adapter bắt đúng lớp lỗi nghiệp vụ rồi `raise gr.Error(str(exc)) from None`. Không trả lỗi vào tuple kết quả, không biến lỗi thành bảng rỗng thành công. Lỗi bất ngờ khác phải được ghi log và hiển thị thông báo chung như sản phẩm mẫu; kiểm thử trên không che giấu những lỗi đó.

**Bài 4.** Giữ phần import, hằng số và các hàm của sản phẩm mẫu; thay phần dựng `demo` và khởi chạy bằng đoạn dưới. Danh sách `dich` chỉ chứa component đích, không chứa dữ liệu dùng chung giữa người dùng.

```python
def xoa_ket_qua():
    return pd.DataFrame(columns=COT_BAT_BUOC), 0, None, "Chưa chạy."


with gr.Blocks() as demo:
    bang_nhap = gr.Dataframe(
        value=pd.DataFrame({"nhom": ["C", "D", "C"], "gia_tri": [-5, 0, 5]}),
        headers=COT_BAT_BUOC,
        datatype=["str", "number"],
        type="pandas",
        interactive=True,
        label="Bảng đầu vào",
    )
    phep = gr.Dropdown(choices=CAC_PHEP_LOC, value="ge", type="value")
    moc = gr.Number(value=0, label="Ngưỡng")
    loc = gr.Button("Lọc")
    xoa = gr.Button("Xóa kết quả")
    bang_ra = gr.Dataframe(type="pandas", interactive=False)
    so_dong = gr.Number(precision=0, interactive=False)
    trung_binh = gr.Number(interactive=False)
    dien_giai = gr.Textbox(interactive=False)
    dich = [bang_ra, so_dong, trung_binh, dien_giai]
    loc.click(
        fn=goi_tu_giao_dien,
        inputs=[bang_nhap, phep, moc],
        outputs=dich,
    )
    xoa.click(fn=xoa_ket_qua, inputs=[], outputs=dich)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    demo.launch(server_name="127.0.0.1", share=False)
```

Lượt `ge, 0` giữ `D, 0` và `C, 5`, số dòng `2`, trung bình `2.5`. Xóa trả bảng rỗng, `0`, `None`, `"Chưa chạy."`, còn bảng nhập và ngưỡng vẫn như cũ vì không nằm trong `outputs` của nút Xóa. Lượt `lt, 0` giữ `C, -5`, số dòng `1`, trung bình `-5.0`. Không có đăng ký `.change()` nên sửa ô nhập không tự chạy lại; chỉ `.click()` kích hoạt xử lý. Với thao tác đồng thời, cần thiết kế điều phối riêng thay vì coi callback xóa là cơ chế hủy tác vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao truyền component trong `inputs` nhưng callback lại không nên truy cập `component.value` để lấy dữ liệu vừa nhập?
2. `gr.Number(precision=0)` có đủ để chứng minh đầu vào gốc là số nguyên theo nghiệp vụ không? Vì sao?
3. Trả `"gia_tri"` và trả `gr.Dropdown(choices=["nhom", "gia_tri"], value="gia_tri")` về một dropdown khác nhau thế nào?
4. Vì sao lỗi phát sinh sau một lượt thành công có thể khiến người dùng đọc nhầm kết quả cũ, dù callback đã dùng `gr.Error`?
5. Kiểm thử lõi thành công có chứng minh được `inputs`/`outputs` trong Blocks đã đúng không? Cần kiểm tra thêm lớp nào?
6. Biến toàn cục, `gr.State` và cơ sở dữ liệu khác nhau thế nào về phạm vi dữ liệu và độ bền lưu trữ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Component là đối tượng khai báo giao diện; giá trị mới được Gradio tiền xử lý và truyền vào tham số callback lúc sự kiện chạy. Đọc thuộc tính khởi tạo không thay thế luồng truyền giá trị đó, nên dễ nhận dữ liệu cũ hoặc sai đối tượng.
2. Không. Cấu hình này có thể làm tròn và chuyển kiểu trước khi callback nhận dữ liệu. Nếu phải từ chối số lẻ, cần giữ được giá trị gốc qua ranh giới đầu vào và kiểm tra tính nguyên trước khi làm tròn.
3. Chuỗi chỉ thay giá trị hiện tại, còn đối tượng cấu hình có thể cập nhật cả tập lựa chọn và giá trị. Khi tập cột đổi, cần đồng bộ `choices` và `value` để không giữ lựa chọn ngoài tập hợp lệ.
4. Phát sinh lỗi không có nghĩa mọi output cũ đã được xóa hoặc tính lại. Giao diện phải phân biệt kết quả của lượt gần nhất thành công với kết quả mới; nếu muốn xóa khi lỗi, phải thiết kế hành vi đó rõ ràng thay vì mặc định `gr.Error` tự làm việc này.
5. Không. Kiểm thử lõi bỏ qua tiền/hậu xử lý và cạnh sự kiện. Cần kiểm thử tích hợp giao diện để xác nhận kiểu thực nhận, thứ tự tham số, thứ tự kết quả, hành vi nút và hiển thị nhánh rỗng/lỗi.
6. Biến toàn cục được chia sẻ trong tiến trình và không riêng cho mỗi phiên. `gr.State` phục vụ trạng thái theo phiên với giá trị sao chép sâu được, không phải lưu trữ bền vững. Cơ sở dữ liệu cung cấp lưu trữ lâu dài khi được thiết kế đúng, nhưng vẫn cần xác thực người dùng và phân quyền từng bản ghi ở backend.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu từng vị trí `inputs` với chữ ký callback; thử cả hai mã `ge` và `lt` để phát hiện ánh xạ sai.
- [ ] Xác nhận `Dataframe(type="pandas")` và kiểm thử backend với sai kiểu, thiếu cột, cột trùng, bảng vượt 10.000 dòng hoặc 20 cột.
- [ ] Kiểm tra nhãn thiếu/rỗng sau chuẩn hóa, giá trị không phải số, `NaN` và vô hạn đều bị từ chối đúng thông báo.
- [ ] Kiểm tra ngưỡng `None`, boolean và vô hạn không được xử lý như ngưỡng hợp lệ.
- [ ] Xác nhận mọi nhánh thành công trả đúng bốn output và đúng kiểu; không sửa bảng đầu vào tại chỗ.
- [ ] Chạy nhánh không có dòng ngay sau nhánh có dữ liệu; bảng phải rỗng, số dòng bằng `0` và trung bình được xóa bằng `None`.
- [ ] Kiểm tra lỗi nghiệp vụ được `raise gr.Error`, lỗi bất ngờ được ghi log; thông báo giao diện không lộ traceback hoặc dữ liệu nhạy cảm.
- [ ] Xác nhận sự kiện nhận đối tượng hàm, chưa gọi hàm lúc dựng giao diện; sửa đầu vào chưa bấm nút không được công bố kết quả mới.
- [ ] Không dùng biến toàn cục cho dữ liệu riêng của người dùng; nếu thêm trạng thái hoặc upload, kiểm thử hai phiên không lẫn dữ liệu và giới hạn truy cập tệp.
- [ ] Ghi nhận bộ phiên bản phụ thuộc đã kiểm chứng; bản học tập mặc định chỉ lắng nghe `127.0.0.1`, không bật liên kết chia sẻ khi chưa đánh giá dữ liệu và quyền truy cập.

## Kết luận

Một giao diện Gradio đáng tin bắt đầu từ hợp đồng dữ liệu: component nào cung cấp giá trị gì, hàm chấp nhận schema nào, từng vị trí kết quả có ý nghĩa gì và lỗi đi theo nhánh nào. `Interface` giúp dựng một luồng xử lý nhanh; `Blocks` cho phép tổ chức nhiều tương tác rõ ràng hơn. Giữ lõi xử lý độc lập, xác thực ở ranh giới backend và trả kết quả nhất quán sẽ giúp cùng một logic Python đi từ bản thử nghiệm đến một thành phần ứng dụng có thể kiểm thử và bảo trì.

## Tài liệu tham khảo

1. [Gradio — Interface](https://gradio.app/docs/gradio/interface): Tra hợp đồng `fn`, danh sách `inputs`/`outputs` và cách tổ chức giao diện một hàm.
2. [Gradio — Blocks and Event Listeners](https://gradio.app/guides/blocks-and-event-listeners): Tra cách đăng ký sự kiện, nối component và cập nhật cấu hình component.
3. [Gradio — Dataframe](https://gradio.app/docs/gradio/dataframe): Tra kiểu dữ liệu tiền/hậu xử lý cùng các cấu hình `type`, `headers` và `datatype` của bảng.
4. [Gradio — Number](https://gradio.app/docs/gradio/number): Tra giá trị đầu vào/đầu ra và tác động của `precision` khi thiết kế hợp đồng số.
5. [Gradio — Error](https://gradio.app/docs/gradio/error): Tra cách phát sinh lỗi có kiểm soát và hiển thị thông báo cho người dùng.
6. [Gradio — File Access](https://gradio.app/guides/file-access): Tra ranh giới phục vụ tệp, đường dẫn được phép và lưu ý bảo mật khi mở rộng ứng dụng có upload/download.
