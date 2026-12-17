# Phối hợp sự kiện, trạng thái phiên, hàng đợi và giới hạn đồng thời trong Gradio

> **Trọng tâm bài học:** Phối hợp luồng sự kiện, dữ liệu riêng của phiên và công việc đang chờ để kết quả hiển thị đúng với ý định của người dùng. **Nguyên tắc cốt lõi:** Mọi thao tác ghi vào cùng trạng thái hoặc dùng chung tài nguyên phải chịu một chính sách phối hợp nhất quán; giới hạn hàng đợi không thay thế giới hạn đồng thời hay giao dịch dữ liệu.

## Mục tiêu học tập

- Phân biệt giá trị đầu vào của một lượt xử lý với thành phần giao diện, trạng thái phiên và dữ liệu dùng chung.
- Thiết kế hợp đồng `inputs`/`outputs` và chuỗi sự kiện theo quan hệ thành công hoặc thất bại.
- Cấu hình `trigger_mode`, `max_size`, `concurrency_limit` và `concurrency_id` theo từng yêu cầu tiếp nhận và bảo vệ tài nguyên.
- Kiểm chứng lịch sử riêng của hai phiên, lỗi dữ liệu đầu vào và tình huống xóa khi công việc chưa kết thúc.
- Lựa chọn cơ chế tuần tự hóa, kiểm tra phiên bản hoặc hàng đợi tác vụ bền vững theo vòng đời công việc.

Một ứng dụng dữ liệu không chỉ nhận đầu vào rồi trả về một biểu đồ. Người dùng có thể bấm tính hai lần, sửa bộ lọc khi lần tính trước chưa xong, mở thêm tab hoặc xóa dữ liệu trong lúc máy chủ đang tạo báo cáo. Nếu chỉ xem từng hàm xử lý riêng lẻ, chương trình có thể cho kết quả đúng. Khi các thao tác xen kẽ nhau, kết quả cũ có thể ghi đè kết quả mới hoặc lịch sử của người này có thể lọt sang người khác.

Trong phạm vi xây dựng và phát hành ứng dụng Python, bài này dùng `gr.Blocks` để thiết kế một giao diện dữ liệu có nhiều thao tác nhưng vẫn kiểm soát được luồng xử lý. Trọng tâm là bốn câu hỏi:

- **Sự kiện:** khi nào một công việc được yêu cầu và nó đọc, ghi những thành phần nào?
- **Trạng thái phiên:** dữ liệu nào cần giữ lại giữa các lần thao tác của cùng một phiên?
- **Hàng đợi:** công việc mới phải chờ hay bị từ chối khi hệ thống bận?
- **Giới hạn đồng thời:** những công việc nào không được cùng sử dụng một tài nguyên?

Người học cần biết hàm Python, danh sách, từ điển, ngoại lệ và cách tạo một giao diện Gradio cơ bản. Sau bài học, bạn có thể giải thích vòng đời một yêu cầu, tổ chức trạng thái riêng cho từng phiên, cấu hình nhóm công việc dùng chung tài nguyên và nhận ra khi nào cần chuyển công việc sang một hệ thống tác vụ nền độc lập.

## 1. Từ thao tác trên giao diện đến một công việc trên máy chủ

Xét giao diện phân tích doanh thu với một ô nhập dữ liệu, nút tính tổng, nút tính trung bình và nút xóa phiên. Có thể hình dung một lượt tính như sau:

```mermaid
flowchart TD
    A["Người dùng bấm nút"] --> B["Gửi sự kiện và đầu vào"]
    B --> C{"Hàng đợi còn chỗ?"}
    C -->|Không| D["Thông báo hàng đợi đầy"]
    C -->|Có| E["Chờ suất của nhóm tài nguyên"]
    E --> F["Đọc đầu vào và trạng thái phiên"]
    F --> G{"Dữ liệu hợp lệ?"}
    G -->|Không| H["Báo lỗi, không tạo trạng thái mới"]
    G -->|Có| I["Tính toán và tạo trạng thái mới"]
    I --> J["Cập nhật các đầu ra đã đăng ký"]
```

Đối tượng `Textbox`, `Button` hay `State` trong mã khai báo giao diện là **thành phần**, không phải giá trị hiện tại của một người dùng. Hàm nhận giá trị thông qua `inputs` và gửi giá trị mới qua `outputs`. Với danh sách đầu vào, thứ tự thành phần phải khớp thứ tự tham số; với nhiều đầu ra, thứ tự giá trị trả về phải khớp danh sách đầu ra. Đây là cơ sở để đọc đồ thị dữ liệu của ứng dụng. [Hướng dẫn Blocks và sự kiện](https://gradio.app/guides/blocks-and-event-listeners).

Ví dụ về hợp đồng dữ liệu:

```python
def format_total(amounts, currency):
    return f"{sum(amounts)} {currency}"

# amounts_component phải cung cấp danh sách số phù hợp.
# currency_component phải cung cấp chuỗi đơn vị tiền tệ.
# button.click(
#     fn=format_total,
#     inputs=[amounts_component, currency_component],
#     outputs=summary_component,
# )
```

Không nên đọc `textbox.value` bên trong hàm rồi giả định đó là nội dung đang có trong trình duyệt. Cũng không nên gọi trực tiếp `button.click(fn=calculate())`: biểu thức `calculate()` chạy ngay khi đăng ký. Cần truyền chính hàm bằng `fn=calculate`.

### Chọn đúng nguồn kích hoạt

| Nguồn kích hoạt | Ý định phù hợp trong giao diện dữ liệu |
|---|---|
| Nút `.click()` | Người dùng chủ động xác nhận tính toán hoặc xuất báo cáo |
| Ô nhập `.submit()` | Gửi biểu mẫu bằng Enter khi thành phần hỗ trợ |
| Thành phần `.input()` | Phản ứng với thay đổi do người dùng nhập |
| Thành phần `.change()` | Phản ứng cả với thay đổi đầu vào và cập nhật giá trị từ hàm |
| `demo.load()` | Khởi tạo dữ liệu khi giao diện được tải |

Sự khác biệt giữa `.input()` và `.change()` quan trọng khi một hàm cũng ghi ngược vào ô nhập. Ví dụ, chuẩn hóa chuỗi rồi trả lại chính ô đó có thể kích hoạt thêm luồng `.change()` khác. Hãy vẽ các cạnh đọc, ghi trước khi nối nhiều bộ xử lý tự động. [Tài liệu Textbox](https://gradio.app/docs/gradio/textbox).

Với phép tính tốn tài nguyên, nút xác nhận thường dễ kiểm soát hơn chạy lại sau từng ký tự. Với phép kiểm tra nhẹ như đếm ký tự hoặc báo thiếu cột, cập nhật theo đầu vào giúp người dùng sửa lỗi sớm.

## 2. Chọn nơi lưu trạng thái theo vòng đời và người sở hữu

Giả sử ứng dụng cần lưu bộ lọc hiện tại, năm kết quả gần nhất và một mô hình dùng chung. Ba loại dữ liệu này không nên có cùng nơi lưu.

| Nơi lưu | Phạm vi nên dùng | Ví dụ trong ứng dụng |
|---|---|---|
| Biến cục bộ của hàm | Một lượt xử lý | Danh sách số vừa phân tích từ văn bản |
| `gr.State` | Nhiều thao tác trong một phiên | Lịch sử tính toán đang xem |
| Biến toàn cục của tiến trình | Tài nguyên chủ ý dùng chung | Mô hình đã tải, cấu hình chỉ đọc |
| `gr.BrowserState` | Dữ liệu lưu phía trình duyệt | Tùy chọn hiển thị không nhạy cảm |
| Cơ sở dữ liệu hoặc kho ngoài | Dữ liệu cần bền vững, kiểm soát quyền | Báo cáo đã lưu của tài khoản |

Theo mô hình trạng thái của Gradio, `gr.State` giữ dữ liệu qua nhiều sự kiện trong một phiên; làm mới trang đặt lại trạng thái phiên. `BrowserState` dùng bộ nhớ cục bộ của trình duyệt và có vòng đời khác. Biến toàn cục được chia sẻ giữa người dùng đi qua cùng tiến trình. [Hướng dẫn quản lý trạng thái](https://gradio.app/guides/state-in-blocks).

Một biến toàn cục như sau là lựa chọn sai cho lịch sử riêng:

```python
# Không dùng cho lịch sử riêng của người dùng.
history = []


def remember_result(result):
    history.append(result)
    return history
```

Đặt `history` trong module làm nó trở thành nơi tích lũy chung, không phải dữ liệu được tự động phân chia theo người dùng. Khi ứng dụng chạy nhiều tiến trình, mỗi tiến trình còn có bản riêng, khiến giá trị vừa không riêng tư vừa không nhất quán toàn hệ thống.

### Đọc và trả lại `gr.State` một cách rõ ràng

```python
import gradio as gr


def initial_history():
    return []


def add_label(label, previous):
    clean = label.strip()
    if not clean:
        raise gr.Error("Hãy nhập một nhãn.")
    updated = (previous + [clean])[-5:]
    return updated, updated


with gr.Blocks() as small_demo:
    session_history = gr.State(value=initial_history)
    label = gr.Textbox(label="Nhãn kết quả")
    visible_history = gr.JSON(label="Năm nhãn gần nhất")
    add = gr.Button("Ghi nhớ")
    add.click(
        fn=add_label,
        inputs=[label, session_history],
        outputs=[session_history, visible_history],
        concurrency_limit=1,
    )
```

Ở đây `session_history` là đầu vào để đọc giá trị trước, đồng thời là đầu ra để lưu giá trị mới. `visible_history` chỉ phục vụ hiển thị. Việc ghi vào một thành phần JSON không thay thế nghĩa vụ cập nhật `State`.

Giá trị trong `gr.State` cần sao chép sâu được. Danh sách, từ điển và số thường phù hợp; khóa luồng, kết nối cơ sở dữ liệu hoặc một đối tượng mô hình nặng không phải lựa chọn tốt để nhét trực tiếp vào trạng thái phiên. `State` cũng có `time_to_live` và `delete_callback` để hỗ trợ thu hồi tài nguyên. [Tài liệu State](https://gradio.app/docs/gradio/state).

Trong mã nghiệp vụ, ưu tiên tạo giá trị mới thay vì sửa trực tiếp danh sách cũ. Cách này làm điểm cập nhật dễ thấy và hạn chế thay đổi ngoài ý muốn. Tuy vậy, tạo bản mới **không tự giải quyết cập nhật đồng thời**. Hai công việc vẫn có thể cùng đọc một phiên bản cũ rồi ghi hai phiên bản mới khác nhau.

Một số quy tắc thực dụng:

- Giữ trong phiên những gì thật sự cần, chẳng hạn mã dữ liệu và năm kết quả gần nhất, thay vì sao chép cả tập dữ liệu lớn sau mỗi thao tác.
- Dùng cơ sở dữ liệu nếu người dùng cần quay lại báo cáo sau khi tải lại trang hoặc máy chủ khởi động lại.
- Không coi một mã phiên là danh tính đăng nhập. Kiểm tra quyền truy cập dữ liệu ở phía máy chủ.
- Tùy chọn lưu trong trình duyệt không phải nơi cất khóa API, thông tin đăng nhập hoặc dữ liệu riêng cần bảo vệ.

## 3. Tách chính sách tiếp nhận khỏi năng lực thực thi

Ba yêu cầu có thể cùng tồn tại: không cho một người gửi lặp vô ý, không cho máy chủ chạy quá nhiều phép tính nặng và không cho hàng đợi kéo dài vô hạn. Chúng cần ba lớp kiểm soát khác nhau.

### 3.1. Chính sách gửi lặp của một sự kiện

`trigger_mode` điều khiển cách nhận thêm lượt kích hoạt khi một lượt của sự kiện còn đang chờ hoặc xử lý:

- `"once"`: không nhận thêm lượt trong thời gian sự kiện đang có lượt chưa kết thúc.
- `"multiple"`: cho phép nhiều lượt được gửi.
- `"always_last"`: giữ ý định cập nhật cuối để chạy tiếp sau lượt đang xử lý, thay vì cố tính mọi trạng thái trung gian.

Đây không phải giới hạn tổng số công việc của mọi người dùng. Cũng không nên dùng nó thay cho chống gửi trùng ở lớp nghiệp vụ. [Tham số sự kiện Button](https://gradio.app/docs/gradio/button).

Với một bộ lọc kéo liên tục, người dùng thường quan tâm vị trí cuối. Với việc ghi nhận một giao dịch, mỗi lần gửi có thể có ý nghĩa riêng. Không áp dụng chính sách bỏ bớt yêu cầu của giao diện tìm kiếm cho thao tác ghi dữ liệu quan trọng.

### 3.2. Giới hạn số lượt thực thi

`concurrency_limit` đặt giới hạn thực thi của sự kiện hoặc nhóm đồng thời liên quan; `default_concurrency_limit` trong `demo.queue()` đặt giá trị mặc định cho các sự kiện dùng `"default"`. `None` nghĩa là không đặt trần ở cơ chế này, không có nghĩa máy chủ có tài nguyên vô hạn. [Hướng dẫn hàng đợi](https://gradio.app/guides/queuing).

```python
# Những hàm và thành phần dưới đây là tên minh họa.
# Giới hạn riêng của listener:
# run.click(calculate, inputs=data, outputs=result,
#           concurrency_limit=2)

# Mặc định cho các listener không đặt giới hạn riêng:
# demo.queue(default_concurrency_limit=1, max_size=12)
```

Giới hạn bằng `1` không có nghĩa một người dùng được một suất riêng. Nếu nhiều phiên cùng dùng một nhóm công việc trong tiến trình ứng dụng, họ cùng tranh các suất của nhóm đó. Đây là lựa chọn phù hợp để bảo vệ một tài nguyên không an toàn khi dùng song song, nhưng có thể tạo thời gian chờ dài.

### 3.3. Giới hạn số yêu cầu đang chờ

`max_size` trong `demo.queue()` đặt trần kích thước hàng đợi. Khi đầy, yêu cầu mới không được thêm và người dùng nhận thông báo hàng đợi đầy. Nó khác với số công việc đang chạy. [Tài liệu Blocks, phương thức queue](https://gradio.app/docs/gradio/blocks).

Ví dụ thiết kế, không phải kết quả đo: một công việc chiếm tài nguyên khoảng 4 giây, nhóm cho chạy 2 công việc đồng thời. Năng lực lý tưởng của nhóm là khoảng `2 / 4 = 0,5` công việc mỗi giây. Nếu đầu vào duy trì 2 công việc mỗi giây, hàng đợi sẽ tăng dù bạn nâng `max_size`. Tăng trần chờ chỉ trì hoãn lúc báo quá tải.

Cần đo ít nhất thời gian chờ và thời gian thực thi riêng. Khi chờ lâu nhưng thực thi vẫn ổn định, hãy xem xét giảm lượng yêu cầu, tái sử dụng kết quả hoặc thêm năng lực. Khi mỗi công việc cũng chậm dần, tăng đồng thời có thể đang làm CPU, bộ nhớ hoặc dịch vụ bên ngoài bị tranh chấp.

## 4. Nhóm các sự kiện theo tài nguyên dùng chung

Giả sử hai hàm `build_summary` và `build_forecast` đều dùng cùng một mô hình chỉ cho phép một lượt suy luận tại một thời điểm. Nếu mỗi listener có `concurrency_limit=1` nhưng chúng thuộc hai nhóm khác nhau, một lượt của mỗi listener vẫn có thể chạy cùng nhau.

Hãy khai báo cùng `concurrency_id` khi chúng cần chia sẻ hạn mức. Các sự kiện trong cùng nhóm chịu giới hạn nhỏ nhất được đặt trong nhóm. Để cấu hình dễ đọc, ví dụ dưới đây đặt cùng một giá trị ở cả hai chỗ. [Tài liệu giới hạn và nhóm đồng thời](https://gradio.app/docs/gradio/button).

```python
# Đoạn đăng ký minh họa trong một Blocks đã có các thành phần.
# summarize.click(
#     build_summary, dataset, summary,
#     concurrency_id="shared_model",
#     concurrency_limit=1,
# )
# forecast.click(
#     build_forecast, dataset, prediction,
#     concurrency_id="shared_model",
#     concurrency_limit=1,
# )
```

Tên nhóm nên biểu thị **tài nguyên**, chẳng hạn `shared_model` hay `report_engine`, thay vì đặt tên theo giao diện như `left_button`. Nếu hai nút ở hai tab khác nhau vẫn gọi cùng một tài nguyên, chúng vẫn cần cùng chính sách bảo vệ.

Đừng coi nhóm đồng thời là giao dịch bao trùm một chuỗi sự kiện. Nếu A xong rồi mới kích hoạt B, suất của A được giải phóng giữa hai bước. Một công việc khác có thể xen vào. Nếu bất biến nghiệp vụ phải được giữ xuyên suốt hai bước, hãy đưa phần cần nguyên tử vào một hàm hoặc dùng cơ chế giao dịch, khóa hay kiểm tra phiên bản tại nơi lưu dữ liệu.

## 5. Ví dụ hoàn chỉnh: tính doanh thu và giữ lịch sử riêng của phiên

Ứng dụng dưới đây nhận các khoản doanh thu nguyên không âm, mỗi dòng một số VND. Nó không đọc tệp, không dùng cơ sở dữ liệu và không gọi dịch vụ bên ngoài. `sleep(2)` chỉ mô phỏng một bộ máy báo cáo chậm để quan sát thời gian chờ; không phải cách thực hiện công việc nền trong sản phẩm.

Hai phép tính và thao tác xóa cùng dùng nhóm `report_engine`, giới hạn bằng `1`. Cách thiết kế bảo thủ này giúp việc xóa không chạy xen giữa một phép tính đang cập nhật lịch sử. Đổi lại, tất cả phiên trong tiến trình phải chia sẻ một suất. Đây là sự đánh đổi có chủ ý của ví dụ, không phải cấu hình tối ưu cho mọi ứng dụng.

Có thể cài `gradio` trong môi trường ảo của dự án rồi lưu đoạn mã sau thành `app.py`. Khóa phiên bản phụ thuộc sau khi xác nhận ứng dụng trên môi trường phát triển và dùng cùng phiên bản khi phát hành. Các ví dụ dùng API `concurrency_limit` và `default_concurrency_limit`, không dùng `concurrency_count` của API cũ. [Ghi chú thay đổi Gradio](https://gradio.app/changelog).

```bash
python -m pip install gradio
python app.py
```

```python
from decimal import Decimal
from time import sleep

import gradio as gr


MAX_ROWS = 1000
MAX_AMOUNT = 1_000_000_000


def new_session():
    return {"runs": 0, "history": []}


def parse_amounts(raw):
    lines = raw.splitlines()
    if len(lines) > MAX_ROWS:
        raise gr.Error(f"Chỉ nhận tối đa {MAX_ROWS} dòng.")

    values = []
    for line_number, line in enumerate(lines, start=1):
        item = line.strip()
        if not item:
            continue
        # Quy ước: chữ số ASCII, không dấu nhóm nghìn hoặc thập phân.
        if not item.isascii() or not item.isdecimal() or len(item) > 10:
            raise gr.Error(
                f"Dòng {line_number}: hãy nhập số nguyên không âm, "
                "không có dấu phân cách."
            )
        amount = int(item)
        if amount > MAX_AMOUNT:
            raise gr.Error(
                f"Dòng {line_number}: giá trị không được vượt {MAX_AMOUNT} VND."
            )
        values.append(amount)

    if not values:
        raise gr.Error("Hãy nhập ít nhất một khoản doanh thu.")
    return values


def calculate(raw, previous, operation):
    values = parse_amounts(raw)
    sleep(2)  # Mô phỏng tài nguyên xử lý báo cáo dùng chung.

    total = sum(values)
    if operation == "sum":
        title = "Tổng doanh thu"
        rendered = f"{total} VND"
    elif operation == "mean":
        title = "Doanh thu trung bình"
        mean = Decimal(total) / Decimal(len(values))
        rendered = f"{mean:.2f} VND"
    else:
        raise ValueError("Phép tính nội bộ không hợp lệ")

    run_number = previous["runs"] + 1
    entry = {
        "lan": run_number,
        "phep_tinh": title,
        "so_khoan": len(values),
        "ket_qua": rendered,
    }
    updated = {
        "runs": run_number,
        "history": (previous["history"] + [entry])[-5:],
    }
    message = f"{title}: {rendered}. Đã xử lý {len(values)} khoản."
    return updated, message, updated["history"]


def calculate_sum(raw, previous):
    return calculate(raw, previous, "sum")


def calculate_mean(raw, previous):
    return calculate(raw, previous, "mean")


def reset_session():
    return new_session(), "Phiên đã được xóa.", []


with gr.Blocks() as demo:
    gr.Markdown("# Báo cáo doanh thu theo phiên")
    gr.Markdown(
        "Mỗi dòng là một số nguyên VND không âm. "
        "Chỉ giữ năm kết quả gần nhất của phiên hiện tại."
    )
    session = gr.State(value=new_session)
    raw = gr.Textbox(
        label="Các khoản doanh thu (VND)",
        value="120000\n85000\n95000",
        lines=8,
    )
    with gr.Row():
        sum_button = gr.Button("Tính tổng")
        mean_button = gr.Button("Tính trung bình")
        reset_button = gr.Button("Xóa phiên")
    summary = gr.Textbox(label="Kết quả", interactive=False)
    history = gr.JSON(label="Năm kết quả gần nhất của phiên")

    sum_button.click(
        fn=calculate_sum,
        inputs=[raw, session],
        outputs=[session, summary, history],
        queue=True,
        trigger_mode="once",
        concurrency_id="report_engine",
        concurrency_limit=1,
    )
    mean_button.click(
        fn=calculate_mean,
        inputs=[raw, session],
        outputs=[session, summary, history],
        queue=True,
        trigger_mode="once",
        concurrency_id="report_engine",
        concurrency_limit=1,
    )
    reset_button.click(
        fn=reset_session,
        inputs=[],
        outputs=[session, summary, history],
        queue=True,
        trigger_mode="once",
        concurrency_id="report_engine",
        concurrency_limit=1,
    )

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=1, max_size=8)
    demo.launch()
```

### Đọc thiết kế qua các bất biến

1. **Lịch sử không dùng biến toàn cục.** Mỗi phiên làm việc với giá trị của `session` do Gradio quản lý.
2. **Chỉ cập nhật sau khi kiểm tra và tính xong.** `parse_amounts()` báo lỗi trước khi tạo bản trạng thái mới. Nhập sai không được tính là một lần chạy thành công.
3. **Mỗi kết quả có cùng nguồn dữ liệu.** Thông báo, bản ghi lịch sử và trạng thái đều được tạo từ `values` của chính lượt xử lý đó.
4. **Lịch sử có giới hạn.** `runs` đếm số lần thành công trong phiên, còn `history` chỉ giữ năm bản ghi cuối.
5. **Mọi nơi ghi cùng trạng thái đều tham gia cùng chính sách.** Nút xóa cũng vào nhóm với các phép tính, không được lách qua bằng `queue=False`.

Với dữ liệu mặc định, tổng là `300000 VND`, trung bình là `100000.00 VND`. Nếu bấm tổng rồi trung bình sau khi lần đầu hoàn tất, lịch sử có hai bản ghi. Nếu xóa phiên sau đó, bộ đếm và lịch sử trở về giá trị ban đầu; ô nhập doanh thu vẫn giữ nguyên vì nó không nằm trong các giá trị được hàm xóa thay đổi.

### Nghiệm thu kịch bản đầu-cuối và nhánh lỗi

Khởi động `app.py`, dùng dữ liệu mặc định `120000`, `85000`, `95000` trên ba dòng và thực hiện từng thao tác sau khi thao tác trước hoàn tất:

| Bước | Thao tác | Đầu ra phải quan sát được |
|---|---|---|
| 1 | Bấm **Tính tổng** trong phiên mới | Kết quả `300000 VND`; lịch sử có bản ghi `lan=1`, `so_khoan=3` |
| 2 | Bấm **Tính trung bình** | Kết quả `100000.00 VND`; lịch sử có hai bản ghi với lần mới là `lan=2` |
| 3 | Thay dữ liệu bằng hai dòng `120000` và `-1`, rồi bấm **Tính tổng** | Thông báo lỗi ở dòng 2; không có bản ghi thành công mới, `runs` vẫn bằng 2 |
| 4 | Bấm **Xóa phiên** | Thông báo phiên đã xóa, lịch sử hiển thị `[]`, `runs` trở về 0; ô nhập không bị xóa |
| 5 | Nhập riêng `0` rồi bấm **Tính trung bình** | Kết quả `0.00 VND`, có một bản ghi mới mang `lan=1` |

Nhánh lỗi không ghi đè kết quả thành công trước đó bằng kết quả mới: hàm ném `gr.Error` trước khi trả các đầu ra. Vì vậy, khi nhập sai, phần kết quả cũ có thể vẫn còn trên giao diện; người dùng phải dựa vào thông báo lỗi để biết lượt vừa gửi không thành công. Trong sản phẩm cần phân biệt rõ kết quả trước và trạng thái của yêu cầu hiện tại, thay vì coi chuỗi đang hiển thị là bằng chứng lượt mới đã tính xong.

Ngoài số âm, chỉ có dòng trắng cũng phải báo lỗi vì không có khoản doanh thu nào. Ngược lại, số `0` là khoản hợp lệ và vẫn được tính vào mẫu số khi lấy trung bình. Giới hạn số dòng và giá trị mỗi khoản chặn đầu vào quá lớn trước bước mô phỏng xử lý chậm; lịch sử cắt còn năm bản ghi giúp bộ nhớ phiên không tăng theo mọi lần bấm.

Nút xóa trong ví dụ là **một công việc tuần tự**, không phải lệnh hủy. Nếu có việc đang chạy, người dùng phải chờ. Nhãn và hướng dẫn giao diện cần phản ánh đúng điều này, tránh khiến người dùng tin rằng bấm xóa sẽ dừng ngay việc đang thực hiện.

## 6. Nối bước xử lý mà không nhầm quan hệ thành công

Khi giao diện phức tạp hơn, có thể cần tách kiểm tra, tính toán và thông báo. Các bước không tự chạy theo thứ tự vì chúng được viết cạnh nhau trong mã nguồn. Hai lần đăng ký `.click()` độc lập không diễn đạt quan hệ “bước sau chờ bước trước”.

Phương thức `event.then()` chạy sau sự kiện trước, kể cả khi sự kiện trước báo lỗi; `event.success()` chỉ chạy khi bước trước thành công; `event.failure()` chạy khi bước trước thất bại. Khi gọi các phương thức này, truyền hàm, đầu vào và đầu ra của bước kế tiếp. [Hướng dẫn nối sự kiện](https://gradio.app/guides/blocks-and-event-listeners).

Ví dụ độc lập dưới đây kiểm tra chuỗi trước rồi mới tính tổng. Không cần chạy cùng ví dụ doanh thu:

```python
import gradio as gr


def validate(raw):
    tokens = raw.split()
    if not tokens or len(tokens) > 20:
        raise gr.Error("Hãy nhập từ 1 đến 20 số nguyên cách nhau bởi khoảng trắng.")
    try:
        return [int(token) for token in tokens]
    except ValueError:
        raise gr.Error("Có phần tử không phải số nguyên.") from None


def summarize(values):
    return f"Tổng: {sum(values)}"


with gr.Blocks() as chain_demo:
    raw = gr.Textbox(value="1 2 3", label="Dãy số")
    validated = gr.State(value=[])
    output = gr.Textbox(label="Kết quả", interactive=False)
    notice = gr.Textbox(label="Thông báo", interactive=False)
    run = gr.Button("Kiểm tra và tính")

    checked = run.click(
        fn=validate, inputs=raw, outputs=validated,
        concurrency_limit=1,
    )
    checked.success(
        fn=summarize, inputs=validated, outputs=output,
        concurrency_limit=1,
    )
    checked.failure(
        fn=lambda: "Kiểm tra thất bại. Kết quả trước đó không phải kết quả mới.",
        inputs=[], outputs=notice, queue=False,
    )

if __name__ == "__main__":
    chain_demo.queue(max_size=8).launch()
```

Nếu nối `summarize` qua `.then()` thay vì `.success()` với cùng đầu vào và đầu ra, bước tính có thể chạy dù kiểm tra thất bại và `validated` vẫn còn dữ liệu của lần trước. Đây là lỗi ngữ nghĩa, không phải lỗi cú pháp.

Chuỗi ví dụ phục vụ học cách nối sự kiện, không cung cấp giao dịch xuyên suốt toàn chuỗi. Nếu người dùng được phép gửi nhiều yêu cầu chồng nhau, cần gắn mã yêu cầu với dữ liệu đã kiểm tra hoặc gộp kiểm tra và tính trong một hàm như ví dụ chính. Không để nhiều chuỗi độc lập chia sẻ một ô trạng thái tạm rồi giả định ô đó luôn thuộc đúng lượt tính.

Ngoài ra, trả về chuỗi `"Lỗi"` từ hàm không đồng nghĩa hàm đã phát sinh ngoại lệ. Khi cần `.failure()` phản ứng, phải có lỗi thực sự; khi cố ý trả về một kết quả nghiệp vụ thất bại, hãy mô hình hóa cờ trạng thái và nhánh xử lý một cách rõ ràng.

## 7. Kết quả từng phần, hủy công việc và kết quả đến muộn

### Hiển thị từng phần

Một hàm generator có thể `yield` nhiều giá trị để cập nhật kết quả dần, thay vì chỉ `return` một kết quả cuối. [Hướng dẫn đầu ra dạng luồng](https://gradio.app/guides/streaming-outputs).

Ví dụ độc lập sau minh họa một công việc có nhiều bước và một nút yêu cầu hủy:

```python
from time import sleep

import gradio as gr


def build_preview():
    for step in range(1, 11):
        sleep(0.5)
        yield f"Đã tạo {step}/10 phần xem trước"


with gr.Blocks() as stream_demo:
    output = gr.Textbox(label="Tiến độ", interactive=False)
    start = gr.Button("Tạo bản xem trước")
    stop = gr.Button("Yêu cầu dừng")
    job = start.click(
        fn=build_preview,
        inputs=[],
        outputs=output,
        concurrency_limit=1,
        trigger_mode="once",
    )
    stop.click(
        fn=None,
        inputs=[],
        outputs=[],
        cancels=[job],
        queue=False,
    )

if __name__ == "__main__":
    stream_demo.queue(max_size=8).launch()
```

`cancels` nhận sự kiện đã đăng ký, chẳng hạn `job`, không phải đối tượng nút. Cơ chế này hủy công việc chưa chạy và hỗ trợ dừng generator đang lặp; hàm thông thường đang chạy được phép hoàn tất. Không xem đây là khả năng ngắt tức thì bất kỳ lệnh Python hay yêu cầu dịch vụ ngoài nào. [Tài liệu hủy sự kiện](https://gradio.app/docs/gradio/button).

Trong sản phẩm, chia công việc thành các đoạn hữu hạn và kiểm tra tín hiệu dừng giữa các đoạn nếu thư viện tính toán hỗ trợ. Đặt thời gian chờ cho lời gọi mạng. Việc đóng trình duyệt không bảo đảm công việc phía máy chủ đã dừng, và hủy giao diện không hoàn tác một lần ghi cơ sở dữ liệu đã thành công.

### Ngăn kết quả cũ trở thành kết quả hiện tại

Giả sử người dùng yêu cầu báo cáo A rồi chuyển sang bộ lọc B. Nếu A kết thúc muộn, giao diện không nên hiển thị A như báo cáo của B. Có hai hướng thiết kế:

- **Tuần tự hóa:** chỉ cho một công việc liên quan đến trạng thái đó chạy, đồng thời kiểm soát các thao tác xóa, đổi dữ liệu và tính lại.
- **Cho phép chồng lấp có kiểm soát:** mỗi yêu cầu mang `request_id` hoặc phiên bản bộ lọc; trước khi công bố kết quả, kiểm tra nó còn là yêu cầu hiện hành tại nơi lưu trạng thái có hỗ trợ cập nhật nguyên tử.

Chỉ truyền một số phiên bản vào `gr.State`, rồi để mỗi hàm tự đọc bản chụp của mình, chưa đủ để bảo đảm kiểm tra nguyên tử. Khi có nhiều tiến trình hoặc có ghi dữ liệu quan trọng, việc đối chiếu và cập nhật cần diễn ra ở kho dữ liệu hoặc bộ điều phối chung.

Tương tự, `always_last` giảm lượng tính toán cho một số luồng tương tác nhưng không tự bảo vệ mọi đầu ra khỏi mọi kết quả đến muộn. Hãy xác định chính xác sự kiện nào còn có quyền ghi vào cùng vùng hiển thị.

## 8. Từ ví dụ một tiến trình đến ứng dụng được phát hành

Các cấu hình giao diện cần đi cùng chính sách tài nguyên phía sau. Một thiết kế hợp lý có thể tách:

```mermaid
flowchart LR
    A["Phiên giao diện"] --> B["State: tùy chọn và lịch sử ngắn"]
    A --> C["Listener cho phép tính nhẹ"]
    A --> D["Tạo mã tác vụ dài"]
    D --> E["Hàng đợi tác vụ bền vững"]
    E --> F["Worker tính toán"]
    F --> G["Cơ sở dữ liệu hoặc kho kết quả"]
    A --> H["Tra cứu bằng mã tác vụ và kiểm tra quyền"]
    G --> H
```

Hàng đợi gắn với ứng dụng Gradio phù hợp để điều tiết tương tác của giao diện. Không mặc nhiên xem nó là nơi bảo đảm tác vụ tồn tại sau khi tiến trình bị khởi động lại. Với báo cáo chạy lâu, cần tiếp tục dù người dùng đóng trang hoặc cần thử lại có kiểm soát, một hệ thống tác vụ nền riêng giúp tách vòng đời tính toán khỏi kết nối giao diện.

Các điểm cần quyết định trước khi mở rộng:

- **Nhiều tiến trình:** không giả định `concurrency_id="gpu"` ở hai tiến trình tạo thành một khóa phân tán. Nếu tất cả cùng truy cập một GPU hoặc một dịch vụ có hạn mức chung, cần bộ điều phối tài nguyên chung.
- **Trạng thái phiên:** định tuyến và nơi lưu trạng thái phải phù hợp khi có nhiều bản sao ứng dụng. Không dựa vào một từ điển toàn cục để chia sẻ dữ liệu giữa các bản sao.
- **Bộ nhớ:** 200 phiên, mỗi phiên giữ 20 MB dữ liệu, đã tương đương khoảng 4.000 MB chỉ cho phần dữ liệu ấy, chưa tính bản sao trung gian và mô hình. Lưu mã tham chiếu thường tốt hơn giữ mọi bản dữ liệu trong phiên.
- **Hạn mức dịch vụ ngoài:** giới hạn 2 yêu cầu đang chạy không có nghĩa tối đa 2 yêu cầu mỗi giây. Với thời gian xử lý 0,1 giây, tốc độ lý thuyết có thể tới 20 yêu cầu mỗi giây. Cần bộ hạn tốc theo thời gian nếu nhà cung cấp đặt hạn mức kiểu đó.
- **Hàm bất đồng bộ:** `async def` không biến phép tính CPU nặng thành công việc miễn phí. Tránh chặn vòng lặp sự kiện bằng mã đồng bộ lâu; lựa chọn worker phù hợp với loại tải.
- **An toàn dữ liệu:** kiểm tra quyền đọc báo cáo phía máy chủ, giới hạn kích thước đầu vào, không ghi toàn bộ dữ liệu người dùng hoặc bí mật vào log.

Ghi log theo mã yêu cầu sẽ dễ chẩn đoán hơn chỉ ghi “đã bắt đầu” và “đã xong”. Những thông tin hữu ích gồm tên tác vụ, nhóm tài nguyên, thời gian chờ, thời gian chạy, trạng thái hoàn tất hoặc lỗi và kích thước đầu vào đã được lược bỏ nội dung riêng tư. Không dùng thông báo chi tiết về đường dẫn máy chủ hoặc khóa truy cập làm thông báo lỗi cho người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `history = []` ở cấp module cho lịch sử người dùng | Mọi phiên trong cùng tiến trình dùng chung danh sách, có thể lộ dữ liệu; nhiều tiến trình lại có bản khác nhau | Chuyển lịch sử ngắn sang `gr.State(value=new_session)` và đăng ký nó ở cả `inputs` lẫn `outputs`; lịch sử bền vững lưu theo tài khoản đã xác thực |
| Viết `fn=calculate()` hoặc đọc `textbox.value` để lấy giá trị hiện tại | Hàm chạy lúc dựng giao diện hoặc đọc cấu hình thành phần thay vì dữ liệu của lượt gửi | Truyền đối tượng hàm `fn=calculate_sum`, nhận chuỗi qua `inputs=[raw, session]`; đối chiếu thứ tự tham số và đầu ra |
| Hai nút cùng dùng mô hình nhưng đặt hai `concurrency_id` riêng, mỗi nút giới hạn 1 | Hai nhóm có thể thực thi cùng lúc, vượt khả năng của tài nguyên dùng chung | Gắn cả hai vào `concurrency_id="report_engine"`, đặt `concurrency_limit=1` nhất quán, kể cả các thao tác khác cùng chạm tài nguyên |
| Tăng `max_size` để chữa tình trạng hai công việc chạy đồng thời | Trần hàng đợi chỉ giới hạn chỗ chờ, không thay số suất thực thi; tăng chờ còn có thể làm phản hồi chậm hơn | Sửa `concurrency_limit` hoặc nhóm tài nguyên trước; chọn `max_size` theo mức chờ chấp nhận được và đo tải thực tế |
| Cho nút xóa chạy `queue=False` trong khi phép tính còn chạy | Phép tính cũ có thể trả trạng thái sau lệnh xóa, khiến lịch sử xuất hiện lại | Với ví dụ một tiến trình, cho xóa vào cùng nhóm tuần tự; nếu cần xóa ngay, thiết kế kiểm tra phiên bản nguyên tử để từ chối kết quả cũ |
| Nối bước tính bằng `.then()` dù bước kiểm tra có thể lỗi | `.then()` vẫn chạy sau lỗi, có thể tính trên `State` của lần trước | Dùng `.success()` cho bước phụ thuộc kiểm tra thành công, `.failure()` để báo thất bại; gộp thành một hàm khi cần bất biến xuyên suốt |
| Đổi nhãn thành “Hủy” rồi cho rằng hàm thường hoặc lần ghi dữ liệu đã dừng | Nhãn không hủy sự kiện; `cancels` cũng không ngắt tức thì hàm thường đang chạy và không hoàn tác dữ liệu | Truyền đối tượng sự kiện vào `cancels`, giải thích giới hạn hủy; dùng chia đoạn, thời gian chờ và cơ chế bù trừ nghiệp vụ nếu cần |

## Bài thực hành

Dùng ứng dụng doanh thu ở mục 5 làm cơ sở. Các yêu cầu sau độc lập, không cần cộng dồn thay đổi giữa các bài tập.

### Bài tập 1: trạng thái riêng của phiên

Mở ứng dụng trong hai ngữ cảnh trình duyệt riêng, cả hai đều nhập ba dòng `120000`, `85000`, `95000`. Ở phiên thứ nhất, tính tổng hai lần, chờ mỗi lượt hoàn tất. Ở phiên thứ hai, chỉ tính trung bình một lần.

- Dự đoán giá trị `runs` và số bản ghi lịch sử của từng phiên.
- Làm mới phiên thứ nhất và giải thích dữ liệu nào còn, dữ liệu nào được khởi tạo lại.
- Nếu cần lịch sử dùng được vào ngày hôm sau, đề xuất nơi lưu và khóa định danh phù hợp.
- Nộp bảng đầu ra của hai phiên trước và sau làm mới, kèm đề xuất lưu trữ trong hai câu.

### Bài tập 2: kiểm tra biên và giới hạn lịch sử

Với mỗi ca sau, bắt đầu từ phiên mới và bấm **Tính trung bình** đúng một lần: (a) hai dòng trắng; (b) hai dòng `0` và `100`; (c) một dòng `1000000001`; (d) 1.001 dòng, mỗi dòng là `1`. Sau đó dùng một phiên mới khác, nhập `10`, tính tổng thành công sáu lần liên tiếp rồi gửi dữ liệu `abc` một lần.

- Lập bảng ca, thành công hoặc lỗi, kết quả nếu có và giá trị `runs` sau lượt gửi.
- Với phiên sáu lượt thành công, ghi rõ số bản ghi còn lại và các giá trị `lan` sau lượt nhập sai.
- Giải thích vì sao số `0`, đầu vào rỗng và vượt số dòng phải được kiểm tra theo các điều kiện khác nhau.

### Bài tập 3: một tài nguyên, hai nút

Giả sử thay `sleep(2)` bằng lời gọi tới cùng một mô hình chỉ được xử lý một báo cáo mỗi lúc. Một người sửa mã để hai nút tính dùng hai `concurrency_id` khác nhau, mỗi nút vẫn có `concurrency_limit=1`.

- Điều gì có thể xảy ra khi hai người bấm hai nút khác nhau cùng lúc?
- Cần sửa cấu hình nào để bảo vệ mô hình?
- Vì sao chỉ tăng hoặc giảm `max_size` không sửa được vấn đề ấy?
- Viết lại hai đoạn đăng ký `.click()` với tên hàm và thành phần của ví dụ chính; chỉ ra số lượt tối đa được cùng dùng mô hình trong tiến trình.

### Bài tập 4: xóa trong khi đang tính

Đổi riêng nút xóa thành `queue=False`, không thay hai nút tính. Bắt đầu với phiên mới, dùng ba khoản mặc định của ví dụ chính. Xét thứ tự: một phép tính tổng bắt đầu, người dùng xóa phiên, phép tính kết thúc.

- Vì sao dữ liệu có thể xuất hiện trở lại sau khi đã xóa?
- Hãy nêu một giải pháp tuần tự hóa và một giải pháp dựa trên phiên bản yêu cầu.
- Nếu chỉ đổi chữ trên nút thành “Hủy”, hành vi phía máy chủ có thay đổi không?
- Đầu ra cần nộp: bảng ba thời điểm với trạng thái có thể quan sát, đoạn đăng ký nút xóa đã sửa và mô tả điều kiện từ chối kết quả cũ trong phương án phiên bản.

### Bài tập 5: thiết kế phát hành với nhiều tiến trình

Một dịch vụ dự kiến chạy ba tiến trình giao diện nhưng chỉ có một bộ máy báo cáo dùng chung, tối đa một tác vụ tại một thời điểm. Mỗi tác vụ mất khoảng 30 giây; người dùng cần lấy lại kết quả sau khi đóng trình duyệt và đăng nhập lại ngày hôm sau. Dữ liệu báo cáo chỉ được xem bởi tài khoản sở hữu.

- Vẽ luồng từ gửi yêu cầu đến tra cứu kết quả và nêu nơi lưu mã tác vụ, trạng thái, kết quả và danh tính chủ sở hữu.
- Chỉ ra cơ chế bảo vệ bộ máy báo cáo trên cả ba tiến trình, không chỉ trên từng giao diện.
- Nêu kết quả mong đợi khi giao diện khởi động lại và khi tài khoản khác thử tra cứu cùng mã tác vụ. Không cần triển khai một hệ thống hàng đợi mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài tập 1.** Trước khi làm mới, phiên thứ nhất có `runs=2`, hai bản ghi tổng `300000 VND`; phiên thứ hai có `runs=1`, một bản ghi trung bình `100000.00 VND`. Tải lại phiên thứ nhất khởi tạo `runs=0` và lịch sử rỗng, không xóa trạng thái phiên thứ hai. Đây là dữ liệu phiên, không phải lịch sử theo tài khoản. Muốn xem ngày hôm sau, lưu ngoài vào cơ sở dữ liệu với khóa người dùng đã xác thực và kiểm tra quyền khi đọc; không chỉ dùng mã tab hoặc mã phiên làm danh tính.

**Bài tập 2.** Kết quả dự kiến của từng phiên độc lập:

| Ca | Trạng thái và kết quả | `runs` |
|---|---|---|
| a | Lỗi vì không có khoản nào sau khi bỏ dòng trắng | 0 |
| b | Thành công, trung bình `50.00 VND` của hai khoản | 1 |
| c | Lỗi dòng 1 vì vượt `MAX_AMOUNT` | 0 |
| d | Lỗi vượt `MAX_ROWS` trước khi duyệt các khoản | 0 |

Trong phiên riêng của sáu lượt thành công, `runs=6`, lịch sử có năm bản ghi mang `lan` từ 2 đến 6. Nhập `abc` phát sinh lỗi, không tạo bản ghi thứ bảy và không đổi `runs`; việc kiểm tra xảy ra trước cập nhật. Số `0` là khoản hợp lệ, rỗng là không có mẫu để tính, còn giới hạn dòng nhằm chặn khối lượng đầu vào, nên ba điều kiện có mục đích khác nhau.

**Bài tập 3.** Hai nhóm khác nhau có thể cùng chiếm mô hình, với tối đa một lượt từ mỗi nhóm, tức hai lượt trong tình huống đề bài. Đăng ký lại bằng cùng mã nhóm:

```python
sum_button.click(
    fn=calculate_sum,
    inputs=[raw, session],
    outputs=[session, summary, history],
    concurrency_id="report_engine",
    concurrency_limit=1,
    trigger_mode="once",
)
mean_button.click(
    fn=calculate_mean,
    inputs=[raw, session],
    outputs=[session, summary, history],
    concurrency_id="report_engine",
    concurrency_limit=1,
    trigger_mode="once",
)
```

Nhóm này chỉ cấp một suất thực thi trong tiến trình. `max_size` điều tiết chỗ chờ, không tạo loại trừ lẫn nhau giữa hai nhóm. Các listener khác dùng mô hình, nếu có, cũng phải tham gia cùng chính sách.

**Bài tập 4.** Một diễn tiến thể hiện lỗi ghi đè có thể là:

| Thời điểm | Trạng thái hoặc đầu ra có thể quan sát |
|---|---|
| Phép tính bắt đầu | Hàm giữ trạng thái cũ với `runs=0`, lịch sử rỗng; giao diện đang chờ |
| Lệnh xóa chạy ngoài hàng đợi | Thông báo phiên đã xóa, lịch sử rỗng; hàm tính cũ vẫn chạy |
| Phép tính cũ hoàn tất | Kết quả tổng `300000 VND`, lịch sử lại có một bản ghi `lan=1` |

Lệnh xóa không vô hiệu hóa bản chụp trạng thái mà công việc đang chạy giữ. Giải pháp bảo thủ là đăng ký xóa cùng nhóm, để nó đợi công việc đang chạy hoàn tất:

```python
reset_button.click(
    fn=reset_session,
    inputs=[],
    outputs=[session, summary, history],
    queue=True,
    trigger_mode="once",
    concurrency_id="report_engine",
    concurrency_limit=1,
)
```

Đây là thay thế đăng ký cũ, không đăng ký thêm listener xóa thứ hai. Nếu cần xóa ngay, lệnh xóa tăng phiên bản hiện hành tại kho có cập nhật nguyên tử; kết quả chỉ được công bố khi phiên bản yêu cầu vẫn bằng phiên bản hiện hành. Chỉ so sánh hai bản chụp cũ trong `gr.State` không đủ. Đổi nhãn nút không tạo cơ chế hủy.

**Bài tập 5.** Luồng phù hợp: giao diện xác thực → tạo bản ghi tác vụ có chủ sở hữu → hàng đợi bền vững → worker báo cáo → kho kết quả → giao diện tra cứu có kiểm tra quyền. Lưu mã tác vụ, chủ sở hữu, trạng thái và tham chiếu kết quả trong kho ngoài; `State` chỉ giữ mã đang xem. Một worker chuyên dụng thực thi tuần tự hoặc bộ điều phối tài nguyên chung phải bảo vệ bộ máy báo cáo; ba `concurrency_id` cục bộ cùng tên không phải một khóa phân tán. Sau khi giao diện khởi động lại, tác vụ và kết quả vẫn phải tra cứu được từ kho ngoài theo tài khoản; tài khoản khác bị từ chối dù biết mã, vì mã tác vụ không thay thế quyền truy cập. Thiết kế cũng cần xử lý thử lại sao cho không công bố hai kết quả thành công mâu thuẫn cho cùng tác vụ.

</details>

## Câu hỏi tự kiểm tra

1. `Textbox` được khai báo trong `Blocks` khác chuỗi mà hàm nhận qua `inputs` như thế nào?
2. Vì sao `trigger_mode="once"` không bảo đảm hai nút khác nhau không cùng dùng một mô hình?
3. Phân biệt `max_size`, `concurrency_limit` và hạn tốc theo số yêu cầu mỗi giây.
4. Tại sao tạo danh sách lịch sử mới thay vì sửa danh sách cũ vẫn chưa loại bỏ cập nhật bị mất?
5. Điều gì xảy ra với bước `.then()` và `.success()` khi bước trước phát sinh `gr.Error`? Trả chuỗi `"Lỗi"` có tương đương không?
6. Vì sao nút dùng `cancels` không bảo đảm một lần ghi cơ sở dữ liệu đã diễn ra sẽ được hoàn tác?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thành phần là đối tượng mô tả giao diện; chuỗi trong tham số là giá trị của lượt gửi cụ thể. Nhận dữ liệu qua `inputs` giúp hàm làm việc với đúng lượt thay vì đọc cấu hình ban đầu.
2. Chính sách này kiểm soát việc gửi lặp của listener liên quan, không gom hai listener vào một hạn mức tài nguyên. Muốn bảo vệ mô hình dùng chung trong tiến trình, cần cùng `concurrency_id` với giới hạn thích hợp.
3. `max_size` giới hạn số yêu cầu chờ; `concurrency_limit` giới hạn số lượt đang thực thi trong nhóm; hạn tốc giới hạn số yêu cầu theo khoảng thời gian. Công việc ngắn có thể tạo tốc độ rất cao ngay cả khi chỉ cho một lượt chạy đồng thời.
4. Hai công việc có thể cùng đọc một lịch sử cũ, mỗi việc tạo bản mới riêng rồi lần trả sau ghi đè kết quả lần trước. Cần phối hợp mọi nơi ghi bằng tuần tự hóa hoặc kiểm tra phiên bản nguyên tử, không chỉ thay cách tạo danh sách.
5. `.then()` vẫn được kích hoạt sau bước trước thất bại, còn `.success()` chỉ được kích hoạt khi bước trước thành công. Trả chuỗi `"Lỗi"` vẫn là một lần trả về bình thường, nên không tự kích hoạt nhánh `.failure()` như phát sinh ngoại lệ.
6. Hủy sự kiện điều khiển công việc còn chờ hoặc generator theo khả năng hỗ trợ, không phải giao dịch hoàn tác. Hàm thường đang chạy có thể tiếp tục và dữ liệu đã ghi cần cơ chế giao dịch hoặc bù trừ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu từng `inputs` và `outputs` với thứ tự tham số và số lượng giá trị trả về của hàm tương ứng.
- [ ] Kiểm tra mọi lịch sử riêng nằm trong `gr.State`, không tích lũy ở biến module dùng chung giữa người dùng.
- [ ] Mở hai phiên độc lập và xác nhận kết quả, bộ đếm, lịch sử của phiên này không xuất hiện trong phiên kia.
- [ ] Xác nhận mọi listener dùng cùng tài nguyên được gắn cùng nhóm và hạn mức nhất quán; nút xóa không đi vòng qua chính sách ghi trạng thái.
- [ ] Thử đầu vào rỗng, số âm, số 0, vượt giá trị và vượt số dòng; xác nhận lỗi không làm tăng bộ đếm thành công.
- [ ] Chạy sáu lượt thành công và kiểm tra chỉ còn năm bản ghi cuối nhưng bộ đếm vẫn bằng sáu.
- [ ] Thử thao tác xóa khi công việc đang chạy; xác nhận hành vi đúng với nhãn và hướng dẫn về chờ hoặc hủy.
- [ ] Kiểm tra nhánh thành công và thất bại của chuỗi sự kiện; bước phụ thuộc không dùng lại dữ liệu kiểm tra cũ sau lỗi.
- [ ] Thử tải vượt sức tiếp nhận để xác nhận hàng đợi có trần, thông báo quá tải rõ ràng và có số đo riêng cho thời gian chờ, thời gian chạy.
- [ ] Khóa phiên bản Gradio đã kiểm tra trong cấu hình phụ thuộc và dùng cùng phiên bản khi triển khai.
- [ ] Với nhiều tiến trình hoặc tác vụ dài, xác nhận nơi lưu bền vững, bộ điều phối tài nguyên chung và kiểm tra quyền tra cứu phía máy chủ.
- [ ] Rà log và thông báo lỗi để không lộ nội dung dữ liệu riêng, khóa truy cập hoặc đường dẫn nội bộ.

## Tổng kết

Thiết kế Gradio vững bắt đầu từ việc xác định ai sở hữu dữ liệu và công việc nào có thể xen kẽ. Sự kiện mô tả luồng, trạng thái giữ ngữ cảnh, hàng đợi hấp thụ tải ngắn hạn, còn giới hạn đồng thời bảo vệ tài nguyên. Chỉ khi bốn phần được thiết kế cùng nhau, giao diện dữ liệu mới giữ được hành vi dễ hiểu khi có nhiều người sử dụng.

## Tài liệu tham khảo

- [Gradio — Blocks and Event Listeners](https://gradio.app/guides/blocks-and-event-listeners): Tra cứu liên kết đầu vào, đầu ra và cách nối listener theo kết quả xử lý.
- [Gradio — State in Blocks](https://gradio.app/guides/state-in-blocks): Đối chiếu vòng đời trạng thái toàn cục, trạng thái phiên và trạng thái phía trình duyệt.
- [Gradio — Queuing](https://gradio.app/guides/queuing): Tra cứu giới hạn đồng thời và cách nhóm sự kiện sử dụng chung tài nguyên.
- [Gradio — Button](https://gradio.app/docs/gradio/button): Tra cứu tham số sự kiện như `trigger_mode`, `concurrency_limit`, `concurrency_id` và `cancels`.
- [Gradio — State](https://gradio.app/docs/gradio/state): Kiểm tra yêu cầu sao chép sâu, khởi tạo trạng thái, thời gian sống và hàm dọn dẹp.
- [Gradio — Blocks](https://gradio.app/docs/gradio/blocks): Tra cứu `queue()`, `max_size` và cấu hình ứng dụng trước khi chạy máy chủ.
