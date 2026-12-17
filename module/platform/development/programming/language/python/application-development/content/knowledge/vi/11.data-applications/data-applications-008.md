# Xử lý lỗi callback, tác vụ bị hủy và kết quả không khớp component Gradio

> **Trọng tâm bài học:** Phân biệt lỗi callback, lỗi hợp đồng component và yêu cầu hủy để giao diện không trình bày kết quả sai ngữ cảnh. **Nguyên tắc cốt lõi:** Mọi lần cập nhật phải đúng số lượng, thứ tự và kiểu output; yêu cầu dừng không đồng nghĩa với đã dừng hoặc đã hoàn tác tác dụng phụ.

## Mục tiêu học tập

- Phân loại lỗi trước, trong và sau callback dựa trên triệu chứng và log của một lượt chạy.
- Thiết kế thông báo đầu vào và thông báo lỗi hệ thống mà không tiết lộ dữ liệu nhạy cảm.
- Kiểm chứng số lượng, thứ tự và kiểu dữ liệu của mọi nhánh `return` hoặc `yield` so với `outputs`.
- Nối nút dừng với đúng event và giải thích giới hạn của việc hủy generator, coroutine và tác vụ bên ngoài.
- Xây dựng bộ tình huống nghiệm thu để phân biệt kết quả tạm, hoàn tất, thất bại và kết quả thuộc lượt trước.

## Bối cảnh và phạm vi

Một giao diện dữ liệu có thể tính đúng trên một bộ dữ liệu mẫu nhưng vẫn gây hiểu lầm khi người dùng nhập sai, bấm dừng hoặc gửi nhiều yêu cầu liên tiếp. Trong Gradio, điều cần bảo vệ không chỉ là việc hàm Python có chạy hết hay không, mà còn là quan hệ giữa **lượt chạy, kết quả và trạng thái đang hiển thị**.

Bài này tập trung vào lớp giao diện của ứng dụng Python: phân loại lỗi callback, chuyển lỗi thành thông báo hữu ích, tuân thủ hợp đồng đầu ra của component và hiểu đúng giới hạn của thao tác hủy. Người học cần biết hàm Python, ngoại lệ, `try/except/finally` và cách nối một sự kiện trong `gr.Blocks`.

## Nhìn lỗi theo đường đi của một sự kiện

Có thể hình dung một lượt chạy như sau:

```mermaid
flowchart TD
    A["Thao tác trên trình duyệt"] --> B["Gửi yêu cầu và chờ hàng đợi"]
    B --> C["Gradio tiền xử lý input"]
    C --> D["Gọi callback Python"]
    D --> E["Gradio hậu xử lý từng output"]
    E --> F["Truyền kết quả về trình duyệt"]
    F --> G["Component hiển thị"]
    C --> H["Lỗi trước callback"]
    D --> I["Lỗi logic hoặc dịch vụ"]
    E --> J["Lỗi hợp đồng output"]
```

Callback là hàm được đăng ký cho một sự kiện, chẳng hạn `button.click(fn=calculate, inputs=[numerator, denominator], outputs=result)`. Dùng mô hình trên để xác định **lỗi xuất hiện trước, trong hay sau callback** thay vì gom mọi triệu chứng thành “Gradio bị lỗi”.

| Hiện tượng | Điểm cần kiểm tra trước | Cách xử lý phù hợp |
|---|---|---|
| Không thấy log bắt đầu callback | Kết nối, hàng đợi, dữ liệu input hoặc cấu hình sự kiện | Kiểm tra yêu cầu có tới máy chủ và vượt qua tiền xử lý không |
| Traceback chỉ vào phép chia, truy vấn hoặc chuyển kiểu trong hàm | Logic callback hoặc dịch vụ mà nó gọi | Kiểm tra dữ liệu và bắt ngoại lệ có ý nghĩa |
| Hàm đã log kết thúc nhưng UI báo không đủ output | Cấu trúc `return`/`yield` so với `outputs` | Đối chiếu mọi nhánh trả về |
| Hàm trả xong nhưng component không nhận dữ liệu | Kiểu, hình dạng hoặc khả năng tuần tự hóa output | Kiểm tra hợp đồng của chính component |
| Bấm dừng nhưng máy chủ vẫn đang tính | Giới hạn của cơ chế hủy và công việc đang chạy | Thiết kế công việc có điểm dừng, không chỉ đổi chữ trên nút |
| Kết quả cũ xuất hiện dưới bộ lọc mới | Nhiều lượt chạy cạnh tranh cập nhật cùng UI | Theo dõi phiên bản yêu cầu và chính sách nhận kết quả |

Một `try/except` nằm trong callback chỉ bắt được ngoại lệ phát sinh trong phạm vi thực thi của nó. Nó không tự bắt lỗi tiền xử lý xảy ra trước khi hàm được gọi, lỗi hậu xử lý sau khi hàm trả về hoặc lỗi mạng khi gửi kết quả. Vì vậy, log “đã tính xong” chưa đồng nghĩa với “người dùng đã nhận được kết quả hợp lệ”.

## Tách lỗi đầu vào, lỗi hệ thống và yêu cầu hủy

### Lỗi đầu vào cần nói rõ người dùng phải sửa gì

Dữ liệu rỗng, cột bị thiếu, số không hợp lệ và miền giá trị không được hỗ trợ là những trường hợp dự kiến được. Kiểm tra chúng trước khi chạy công việc đắt tiền. Thông báo nên chỉ ra điều kiện bị vi phạm, không đổ toàn bộ traceback lên màn hình.

```python
import gradio as gr


def divide(numerator, denominator):
    if numerator is None or denominator is None:
        raise gr.Error("Nhập đủ tử số và mẫu số.")
    if denominator == 0:
        raise gr.Error("Mẫu số phải khác 0.")
    return numerator / denominator
```

Dùng **`raise gr.Error("Nhập dữ liệu trước khi xử lý.")`**, không phải `return gr.Error("Nhập dữ liệu trước khi xử lý.")`. Cách thứ nhất chấm dứt callback bằng một lỗi có thông điệp dành cho người dùng; cách thứ hai chỉ trả về một đối tượng ngoại lệ và có thể tiếp tục gây lỗi kiểu output. Đây là cơ chế thông báo lỗi được [tài liệu `gr.Error`](https://gradio.app/docs/gradio/error) mô tả.

Giới hạn trên widget chỉ hỗ trợ trải nghiệm nhập liệu. Những điều kiện nghiệp vụ quan trọng vẫn phải được kiểm tra ở phía máy chủ, nhất là khi một sự kiện còn có thể được gọi qua API.

### Lỗi bất ngờ cần mã tra cứu và log phía máy chủ

Không nên biến mọi lỗi thành “Dữ liệu không hợp lệ”. Nếu bảng cơ sở dữ liệu bị đổi tên, đó không phải lỗi người dùng. Một adapter giao diện có thể giữ thông điệp bên ngoài ngắn gọn và ghi chi tiết ở nơi vận hành:

```python
import logging
from uuid import uuid4

import gradio as gr

logger = logging.getLogger(__name__)


def load_report(report_id):
    incident_id = uuid4().hex[:12]
    try:
        # Ví dụ tối giản: thay bằng lời gọi tầng nghiệp vụ trong dự án.
        reports = {"demo": {"total": 120}}
        if report_id not in reports:
            raise ValueError("Không có báo cáo với mã này.")
        return reports[report_id]
    except ValueError as exc:
        raise gr.Error(str(exc)) from None
    except Exception:
        logger.exception("load_report failed incident=%s", incident_id)
        raise gr.Error(
            f"Chưa tải được báo cáo. Mã tra cứu: {incident_id}."
        ) from None
```

Đoạn này minh họa ranh giới giao diện; khi có tầng dịch vụ thật, nên dùng ngoại lệ riêng như `ReportNotFound`, không dùng một `except ValueError` quá rộng để đại diện cho mọi lỗi nghiệp vụ. Một lỗi lập trình bên trong thư viện cũng có thể là `ValueError`.

Không đưa chuỗi kết nối cơ sở dữ liệu, token, đường dẫn nội bộ hay nội dung tài liệu tải lên vào thông báo. Log cũng cần chính sách bảo vệ dữ liệu; `logger.exception()` có traceback nhưng bản thân thông điệp của ngoại lệ từ thư viện vẫn có thể chứa thông tin nhạy cảm.

Có thể dùng `launch(show_error=False)` để không chủ động đưa lỗi nội bộ thông thường ra giao diện. Đây không phải cơ chế làm sạch log, không thay thế xử lý ngoại lệ và không ngăn các thông điệp `gr.Error` mà ứng dụng cố ý phát ra.

### Đừng đánh đồng thất bại với bị hủy

Một lượt chạy có thể kết thúc theo nhiều cách:

```text
CHỜ → ĐANG CHẠY → THÀNH CÔNG
  ↘ HỦY            ↘ THẤT BẠI
                    ↘ DỪNG THEO YÊU CẦU
```

Đây là mô hình trạng thái nghiệp vụ, không phải danh sách tên trạng thái nội bộ của Gradio. Nó giúp lựa chọn câu chữ đúng: “Không kết nối được dịch vụ” khác “Bạn đã yêu cầu dừng”. Không bắt mọi thứ bằng `except:` rồi báo cùng một lỗi. Cũng không bắt `BaseException` chỉ để giữ ứng dụng chạy, vì có thể nuốt cả tín hiệu đóng generator hoặc hủy coroutine.

## Hợp đồng giữa callback và component

Viết trước bảng ánh xạ input/output khi callback có nhiều nhánh. Với cách khai báo theo danh sách, thứ tự là một phần của hợp đồng:

```python
run.click(
    fn=analyze,
    inputs=[source_text, threshold],
    outputs=[result_table, average, message],
)
```

Hàm `analyze(text, limit)` phải hiểu đúng hai giá trị đầu vào theo thứ tự trên. Khi kết thúc bình thường, nó trả về ba giá trị tương ứng: bảng, số trung bình và thông báo. Không phải ba giá trị bất kỳ và cũng không phải ba component mới tạo trong hàm.

### Kiểm tra số lượng trước, sau đó kiểm tra thứ tự và kiểu

```python
# Sai: nhánh rỗng chỉ trả một chuỗi dù sự kiện khai báo ba output.
def bad_analyze(text, limit):
    if not text.strip():
        return "Không có dữ liệu"
    return [[1, 10]], 10.0, "Hoàn tất"


# Nhất quán về cấu trúc: nhánh hợp lệ có ba giá trị,
# nhánh không hợp lệ chủ động phát sinh lỗi.
def analyze(text, limit):
    if not text.strip():
        raise gr.Error("Nhập dữ liệu trước khi phân tích.")
    return [[1, 10]], 10.0, "Hoàn tất"
```

Một `return` không có giá trị hoặc đi hết hàm mà không gặp `return` đều tạo ra `None`. Đây là nguyên nhân phổ biến khi một nhánh `if`, một `except` hoặc nhánh không tìm thấy dữ liệu bị bỏ quên. Không dựa vào việc một phiên bản Gradio có thể bỏ qua hoặc cảnh báo về giá trị dư; hãy trả đúng cấu trúc đã khai báo.

Các ví dụ kiểu dữ liệu thường gặp:

| Component đầu ra | Giá trị nên chuẩn bị | Lỗi dễ mắc |
|---|---|---|
| `gr.Textbox` | Chuỗi đã định dạng cho người đọc | Trả thông điệp lỗi vào vị trí của component số bên cạnh |
| `gr.Number` | `int`, `float` hoặc giá trị rỗng được hỗ trợ | Trả `"Không tính được"` thay cho số |
| `gr.Dataframe` | Ví dụ danh sách các hàng, mỗi hàng là một danh sách | Trả một hàng phẳng hoặc trộn số cột giữa các hàng |
| `gr.JSON` | Dữ liệu chuyển được thành JSON | Trả coroutine, connection hoặc đối tượng nghiệp vụ tùy biến |

Đối với `gr.Dataframe`, kiểu được component chấp nhận và các tùy chọn như `headers`, `datatype`, `type` có ý nghĩa riêng. `type` còn liên quan đến dạng dữ liệu callback nhận khi bảng là input; nó không miễn kiểm tra cấu trúc output. Xem [tài liệu Dataframe](https://gradio.app/docs/gradio/dataframe) theo phiên bản đang cài.

### Phân biệt một giá trị dạng danh sách với nhiều output

Giả sử chỉ có **một** output là bảng:

```python
def one_table():
    rows = [["A", 10], ["B", 20]]
    return rows
```

Nếu có **hai** output là bảng và thông báo:

```python
def table_and_message():
    rows = [["A", 10], ["B", 20]]
    return rows, "Có 2 hàng"
```

Ở trường hợp thứ hai, tuple ngoài cùng phân phối kết quả cho hai component. Bên trong nó, `rows` vẫn là toàn bộ dữ liệu của một bảng. Đừng sửa lỗi số lượng output bằng cách thêm hoặc bớt dấu ngoặc một cách ngẫu nhiên.

Các nguyên tắc ánh xạ đầu ra này được trình bày trong [hướng dẫn Blocks và event listeners](https://gradio.app/guides/blocks-and-event-listeners#function-return-list-vs-dict).

### Giữ nguyên giá trị không đồng nghĩa với trả `None`

Khi không muốn thay một output, hãy biểu đạt ý định đó bằng `gr.skip()`:

```python
def keep_previous_result():
    return gr.skip(), gr.skip(), "Chưa có kết quả mới; đang giữ kết quả trước."
```

Ví dụ này dành cho ba output `[result_table, average, message]`. Ngược lại, `None` là một giá trị rỗng mà component sẽ xử lý theo hợp đồng của nó, có thể làm trống hoặc đặt lại nội dung. Không dùng `None` như cách viết tắt của “không cập nhật”.

Khi nhiều output được cập nhật có điều kiện, có thể trả dictionary lấy **đối tượng component** làm khóa. Những component có thể cập nhật vẫn phải được khai báo trong `outputs`. Dictionary này khác với dữ liệu `{"total": 120}` dành cho một `gr.JSON`: khóa chuỗi dữ liệu không tự trở thành tên component. Việc dùng `gr.skip()` và dictionary theo component được giải thích trong [hướng dẫn cập nhật giá trị của Blocks](https://gradio.app/guides/blocks-and-event-listeners#not-changing-a-components-value).

Nếu chọn giữ kết quả trước sau một lỗi, phải ghi rõ đó là **kết quả trước**, không phải kết quả hợp lệ của bộ lọc hiện tại. Giữ dữ liệu cũ mà vẫn hiển thị “Hoàn tất” là một lỗi giao diện dù không có traceback.

## Generator: mọi lần `yield` đều phải đúng hợp đồng

Generator giúp giao diện nhận dần kết quả thay vì đợi đến cuối. Gradio nhận các giá trị được `yield` theo thời gian; xem [hướng dẫn streaming outputs](https://gradio.app/guides/streaming-outputs). Điều này đưa hợp đồng output từ “kiểm tra một lần ở cuối” thành “kiểm tra ở từng bước”.

```python
# Dành cho outputs=[preview, message].
def stream_rows():
    rows = []
    yield rows, "Đang bắt đầu"
    for index in range(3):
        rows.append([index, index * 10])
        yield [row[:] for row in rows], f"Đã xử lý {index + 1} hàng"
    yield rows, "Hoàn tất"
```

Bốn điểm cần nhớ:

- Mọi nhánh `yield` đều có cùng số output và đúng kiểu tại từng vị trí.
- Trong generator Python, `return result` kết thúc vòng lặp; nó không thay thế lần `yield` cuối để gửi kết quả cho UI.
- Nếu từng lần cập nhật có ý nghĩa là một ảnh chụp dữ liệu, tạo bản sao phù hợp thay vì tiếp tục thay đổi cùng một đối tượng mutable mà không suy nghĩ về quyền sở hữu dữ liệu.
- Kết quả đã được gửi không tự biến mất khi bước sau thất bại. Phải phân biệt kết quả tạm với kết quả hoàn tất.

Không đặt `yield` trong `finally` để cố báo “đã dừng”. Generator có thể đang bị đóng; cố phát tiếp dữ liệu ở thời điểm đó có thể gây lỗi mới. Dùng `finally` cho giải phóng tài nguyên, không dùng nó như kênh cập nhật UI cuối cùng được bảo đảm.

## Hủy sự kiện là một yêu cầu điều khiển, không phải hoàn tác

### Nối nút dừng với đúng event

Giữ lại đối tượng event mà `.click()` trả về, rồi đưa nó vào `cancels` của sự kiện dừng:

```python
running_event = run_button.click(
    fn=long_generator,
    inputs=source,
    outputs=[preview, message],
)

stop_button.click(
    fn=None,
    inputs=None,
    outputs=None,
    cancels=[running_event],
    queue=False,
)
```

`long_generator`, `source` và các component trong đoạn này là các phần đã khai báo ở ứng dụng. `cancels` nhận event, không nhận tên hàm hay nút chạy. `queue=False` giúp thao tác điều khiển không phải đứng chờ trong hàng đợi xử lý nặng.

Theo [tài liệu event listener của Gradio](https://gradio.app/docs/gradio/on), `cancels` có thể hủy công việc chưa chạy hoặc generator đang lặp; hàm thông thường đang thực thi có thể được phép chạy đến hết. Không diễn giải nút Stop thành khả năng cưỡng bức ngắt mọi lệnh Python.

### Xác định thứ gì thực sự dừng lại

| Tình huống | Điều không được mặc định |
|---|---|
| Yêu cầu còn trong hàng đợi | Không giả định đã có tài nguyên được cấp phát trong callback |
| Generator đang tạo từng phần kết quả | Không giả định bước tính hiện tại bị ngắt tức thì |
| Hàm đồng bộ đang gọi một thư viện chặn | Không giả định `cancels` giết được thread đó |
| Callback đã gửi một job sang dịch vụ khác | Không giả định dịch vụ ngoài cũng đã nhận lệnh hủy |
| Callback đã commit dữ liệu | Không giả định dừng UI sẽ rollback lần commit đó |

Thay vì một khối tính kéo dài nhiều phút, có thể chia thành các đơn vị nhỏ có ranh giới kiểm tra dừng. Nếu một đơn vị là lời gọi mạng, cần timeout của client mạng; nếu là job riêng, cần giao thức hủy của hệ thống job. Việc phân đoạn chỉ hữu ích khi kích thước mỗi đoạn thực sự giới hạn được độ trễ dừng.

Với dữ liệu ghi ra ngoài, thiết kế trạng thái và tác dụng phụ một cách rõ ràng: ghi kết quả tạm trước, chỉ công bố khi hoàn tất; dùng transaction cho thay đổi cần nguyên tử; dùng khóa idempotency khi thử lại một thao tác có nguy cơ tạo bản ghi trùng. Hủy là dừng công việc tiếp theo, còn rollback hoặc bù trừ những gì đã làm là trách nhiệm riêng của tầng nghiệp vụ.

### Coroutine bị hủy cần được phép kết thúc đúng cách

Khi dùng `async def`, tránh gọi `time.sleep()` hoặc một client đồng bộ chặn lâu trực tiếp trong event loop. Một callback async cũng phải `await` lời gọi async bên trong, thay vì trả coroutine ra component.

Nếu chính coroutine nhận `asyncio.CancelledError`, hãy dọn tài nguyên rồi phát lại tín hiệu hủy. Python khuyến nghị `try/finally` và không nuốt ngoại lệ hủy; xem [Task cancellation của Python](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation).

```python
import asyncio
import logging

import gradio as gr

logger = logging.getLogger(__name__)


async def slow_lookup():
    # Giả lập một thao tác I/O có thể await.
    await asyncio.sleep(30)
    return {"total": 120}


async def lookup_callback():
    try:
        # asyncio.timeout có từ Python 3.11.
        async with asyncio.timeout(2):
            return await slow_lookup()
    except TimeoutError:
        raise gr.Error("Dịch vụ phản hồi quá lâu. Hãy thử lại sau.") from None
    except asyncio.CancelledError:
        logger.info("lookup coroutine cancelled")
        raise
    finally:
        # Đặt việc đóng tài nguyên thuộc lượt chạy tại đây nếu có.
        logger.info("lookup coroutine ended")
```

Đoạn mã trên minh họa timeout và cách tiếp nhận tín hiệu hủy ở cấp Python. Nó không cam kết rằng mỗi thao tác Stop trong mọi phiên bản Gradio đều hủy cưỡng bức mọi coroutine. Với thread hoặc dịch vụ ngoài tiếp tục chạy, việc caller ngừng chờ chưa đủ để kết luận công việc gốc đã dừng.

## Sản phẩm mẫu: ứng dụng phân tích số có lỗi và yêu cầu dừng

Ứng dụng sau chỉ dùng Gradio và thư viện chuẩn. Nó nhận các số cách nhau bằng khoảng trắng, tạo bảng bình phương từng số và cập nhật trung bình của **phần đã xử lý**. Có nút dừng và tùy chọn giả lập lỗi hệ thống ở bước thứ ba. Tùy chọn giả lập chỉ phục vụ học tập, không nên xuất hiện trong giao diện vận hành.

Mã dùng các API `Blocks`, `cancels` và `.failure()`; đối chiếu tài liệu với phiên bản Gradio của dự án và khóa phiên bản phụ thuộc trước khi phát hành.

**Kịch bản đầu-cuối:** Trong môi trường đã cài Gradio tương thích các API trên, lưu toàn bộ mã bên dưới thành `app.py`, chạy `python app.py` rồi mở địa chỉ mà máy chủ in ra. Nhập `2 4 6`, bỏ chọn giả lập lỗi và bấm “Phân tích”. Sản phẩm hoàn tất là bảng `[[1, 2.0, 4.0], [2, 4.0, 16.0], [3, 6.0, 36.0]]`, trung bình `4.0` và thông báo bắt đầu bằng `HOÀN TẤT`, kèm mã lượt. Các bản cập nhật trước đó chỉ mang nhãn `TẠM`, với trung bình lần lượt là `2.0`, `3.0`, `4.0`.

**Nhánh ngoại lệ:** Với cùng dữ liệu nhưng bật giả lập lỗi, bước thứ ba phát sinh lỗi trước khi thêm hàng; bảng có thể giữ hai hàng tạm và trung bình `3.0`, không được coi là kết quả đủ ba số. Với `2 x 6`, quá trình kiểm tra từ chối trước lần `yield` đầu tiên, nên dữ liệu cũ có thể còn nguyên. Đây là lý do thông báo thất bại phải nói rõ nguồn gốc dữ liệu đang hiển thị.

```python
import logging
import math
import time
from uuid import uuid4

import gradio as gr

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("data_app")


class InputProblem(Exception):
    pass


def parse_values(text):
    if not text or not text.strip():
        raise InputProblem("Nhập ít nhất một số.")
    if len(text) > 10_000:
        raise InputProblem("Nội dung nhập quá dài.")

    tokens = text.split()
    if len(tokens) > 40:
        raise InputProblem("Ví dụ này nhận tối đa 40 số mỗi lượt.")

    values = []
    for position, token in enumerate(tokens, start=1):
        try:
            value = float(token)
        except ValueError:
            raise InputProblem(
                f"Giá trị thứ {position} không phải số. "
                "Dùng dấu chấm cho phần thập phân."
            ) from None
        if not math.isfinite(value) or abs(value) > 1_000_000:
            raise InputProblem(
                f"Giá trị thứ {position} phải hữu hạn và có trị tuyệt đối "
                "không vượt quá 1.000.000."
            )
        values.append(value)
    return values


def analyze_stream(text, simulate_failure):
    run_id = uuid4().hex[:12]
    started = time.monotonic()
    rows = []
    total = 0.0
    logger.info("run=%s started", run_id)

    try:
        values = parse_values(text)
        yield [], None, f"TẠM · lượt {run_id}: bắt đầu xử lý."

        for index, value in enumerate(values, start=1):
            # Chỉ giả lập độ trễ cho ví dụ generator đồng bộ.
            time.sleep(0.25)
            if simulate_failure and index == 3:
                raise RuntimeError("simulated processing failure")

            rows.append([index, value, value * value])
            total += value
            yield (
                [row[:] for row in rows],
                total / index,
                f"TẠM · lượt {run_id}: {index}/{len(values)} số.",
            )

        yield (
            rows,
            total / len(values),
            f"HOÀN TẤT · lượt {run_id}: {len(values)} số.",
        )
        logger.info("run=%s completed rows=%d", run_id, len(rows))

    except InputProblem as exc:
        logger.info("run=%s invalid_input", run_id)
        raise gr.Error(str(exc)) from None
    except GeneratorExit:
        logger.info("run=%s generator_closed", run_id)
        raise
    except Exception:
        logger.exception("run=%s failed", run_id)
        raise gr.Error(
            f"Xử lý thất bại. Mã tra cứu: {run_id}. "
            "Dữ liệu hiển thị có thể chỉ là kết quả tạm."
        ) from None
    finally:
        # Có thể đóng cursor/file riêng của lượt chạy tại đây.
        # Không yield và không coi mọi lần đi qua đây là thành công.
        logger.info(
            "run=%s ended elapsed=%.3f", run_id, time.monotonic() - started
        )


with gr.Blocks() as demo:
    gr.Markdown("# Phân tích từng bước")
    source = gr.Textbox(
        value="2 4 6",
        label="Các số cách nhau bằng khoảng trắng",
        info="Dùng dấu chấm thập phân; tối đa 40 số.",
    )
    simulate_failure = gr.Checkbox(
        value=False,
        label="Giả lập lỗi ở bước thứ ba, chỉ để học",
    )
    with gr.Row():
        run_button = gr.Button("Phân tích", variant="primary")
        stop_button = gr.Button("Yêu cầu dừng", variant="stop")

    table = gr.Dataframe(
        headers=["Thứ tự", "Giá trị", "Bình phương"],
        datatype=["number", "number", "number"],
        interactive=False,
    )
    average = gr.Number(
        label="Trung bình phần đã xử lý",
        interactive=False,
    )
    status = gr.Markdown("Chưa chạy.")

    analysis_event = run_button.click(
        fn=analyze_stream,
        inputs=[source, simulate_failure],
        outputs=[table, average, status],
        trigger_mode="once",
        concurrency_limit=1,
    )

    analysis_event.failure(
        fn=lambda: (
            "THẤT BẠI · Không có kết quả hoàn tất mới. "
            "Bảng và số đang hiển thị có thể thuộc lượt trước hoặc là dữ liệu tạm."
        ),
        inputs=None,
        outputs=status,
        queue=False,
    )

    stop_button.click(
        fn=lambda: (
            "Đã gửi yêu cầu dừng. Dữ liệu tạm không phải kết quả hoàn tất; "
            "nếu lượt chạy đã hoàn tất thì lệnh này không hoàn tác kết quả."
        ),
        inputs=None,
        outputs=status,
        cancels=[analysis_event],
        queue=False,
    )

if __name__ == "__main__":
    demo.queue()
    demo.launch(show_error=False)
```

Đọc ví dụ theo những điểm quan trọng sau:

1. `parse_values()` là logic thuần, không phụ thuộc component. Nó có thể được kiểm thử riêng với dữ liệu rỗng, `nan`, `inf`, số quá lớn và chuỗi không phải số.
2. Generator có đúng ba output ở mỗi lần `yield`. Số trung bình luôn là số, còn thông báo lỗi không bị nhét vào component số.
3. Lượt hợp lệ bắt đầu bằng việc xóa dữ liệu hiển thị cũ; lượt sai đầu vào phát sinh lỗi trước bước này. Vì vậy, thông báo thất bại nhắc rõ khả năng bảng vẫn chứa dữ liệu trước.
4. `finally` ghi thời lượng nhưng không ghi “thành công”. Chỉ nhánh đi tới kết quả cuối mới ghi `completed`.
5. Nút dừng vừa gửi lệnh hủy vừa phản hồi rằng yêu cầu đã được gửi. Dòng phản hồi này không phải xác nhận công việc nền đã dừng tại đúng thời điểm bấm.
6. `.failure()` dùng để phản ánh thất bại của event, không được coi là cơ chế bảo đảm bắt mọi trường hợp hủy, ngắt kết nối hoặc tiến trình máy chủ bị kết thúc.

Ứng dụng này chủ ý giữ cơ chế điều khiển nhỏ để quan sát hành vi. Phản hồi Stop và lần `yield` đang diễn ra có thể cạnh tranh cập nhật ô trạng thái. Nếu cần cam kết “kết quả mới nhất luôn thắng”, phải bổ sung thiết kế quản lý lượt chạy chặt hơn, không chỉ thay thông điệp.

## Tránh kết quả cũ ghi đè kết quả mới

Giả sử người dùng gửi bộ lọc A rồi sửa sang B. B chạy nhanh hơn và hiển thị trước; A hoàn thành sau lại ghi vào cùng bảng. Cả hai callback có thể thành công về mặt Python nhưng UI đang trình bày sai ngữ cảnh.

Cần phân biệt ba lớp kiểm soát:

- **Giới hạn thực thi:** `concurrency_limit` hạn chế số lượt chạy đồng thời của event; các event khác nhau vẫn có thể có tài nguyên riêng hoặc cùng nhóm qua `concurrency_id`. Đây là kiểm soát tải, không tự là một giao thức xác nhận kết quả mới nhất. Xem [hướng dẫn queuing](https://gradio.app/guides/queuing).
- **Giới hạn gửi sự kiện:** chính sách `trigger_mode`, nút bị khóa hoặc chỉ xử lý khi bấm “Áp dụng” giúp giảm yêu cầu trùng. Các biện pháp UI không thay thế kiểm soát ở backend.
- **Quyền công bố kết quả:** gắn mỗi job với phiên, mã yêu cầu và phiên bản bộ lọc. Tầng quản lý job chỉ công bố kết quả nếu job đó còn là lượt được chọn của phiên. Kiểm tra và cập nhật phải nhất quán khi có cạnh tranh.

Không dùng biến toàn cục `cancelled = True` cho mọi người dùng. Một người bấm dừng có thể vô tình tác động tới công việc của người khác. `gr.State` hữu ích cho dữ liệu theo phiên, nhưng một giá trị state được truyền vào callback không tự trở thành kênh tín hiệu trực tiếp: callback đã chạy không nhất thiết nhận được mọi thay đổi state về sau. Một thiết kế hủy hợp tác cần nơi lưu tín hiệu mà công việc thực sự kiểm tra được, có phân quyền và vòng đời rõ ràng.

Với job dài cần sống độc lập với tab trình duyệt, nên đặt công việc trong hệ thống job phía máy chủ, lưu trạng thái và cho UI theo dõi bằng mã job. Đóng tab không nên là giao thức duy nhất để hủy, xác nhận hoàn tất hoặc quyết định có ghi dữ liệu hay không.

Khi nối chuỗi sự kiện, cũng cần chọn nhánh đúng: `.success()` cho bước chỉ hợp lệ sau thành công, `.failure()` cho phản hồi thất bại, `.then()` cho bước tiếp theo không chỉ phụ thuộc vào thành công. Không gắn thông điệp “Đã lưu” hoặc thao tác gửi báo cáo vào `.then()` nếu bước trước có thể lỗi. Và nếu callback bắt lỗi rồi trả về bình thường với `gr.skip()`, event vẫn có thể được coi là thành công về mặt thực thi; trạng thái nghiệp vụ cần được thể hiện riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `return gr.Error("Sai dữ liệu")` | Trả đối tượng ngoại lệ như dữ liệu; component có thể lỗi kiểu thay vì hiện thông báo đúng | Dùng `raise gr.Error("Nhập một số hữu hạn.")` để kết thúc nhánh lỗi. |
| Nhánh rỗng chỉ trả thông báo trong callback có ba output | Thiếu giá trị cho bảng và số; lỗi hợp đồng xuất hiện sau callback | Chọn `raise gr.Error("Nhập dữ liệu trước khi xử lý.")` để từ chối, hoặc trả đủ `[], None, "Không có dữ liệu"` nếu đó là kết quả rỗng hợp lệ. |
| Trả `rows, "Không tính được", 0` cho `[table, average, status]` | Đúng số lượng nhưng đảo kiểu và ý nghĩa; UI có thể từ chối hoặc trình bày sai | Đối chiếu vị trí: trả `rows, None, "Không tính được"`; không dùng chuỗi lỗi ở component số. |
| Trả `None` vì muốn giữ bảng cũ | `None` có thể xóa hoặc đặt lại component, không có nghĩa là bỏ qua cập nhật | Dùng `gr.skip()` ở đúng vị trí và cập nhật trạng thái thành “Đang giữ kết quả trước”. |
| Chỉ kiểm tra lần `yield` cuối hoặc dùng `return rows` trong generator | Một cập nhật giữa chừng vẫn có thể sai kiểu; giá trị `return` không phải bản cập nhật cuối cho UI | Kiểm tra mọi nhánh `yield`; gửi kết quả cuối bằng `yield` đúng hợp đồng rồi kết thúc generator. |
| Nút Stop đặt sau hàng đợi nặng hoặc `cancels=[long_generator]` | Lệnh điều khiển có thể chờ lâu; `cancels` cần event, không phải hàm | Giữ event do `.click()` trả về, truyền `cancels=[running_event]` và đặt sự kiện Stop `queue=False`. |
| Dùng cờ dừng toàn cục hoặc ghi “Đã rollback” ngay sau Stop | Cờ dùng chung có thể ảnh hưởng phiên khác; tác dụng phụ đã commit không tự biến mất | Phân vùng tín hiệu theo phiên và job; thông báo “Đã gửi yêu cầu dừng”, kiểm chứng trạng thái ở hệ thống job trước khi xác nhận dừng hoặc bù trừ. |
| Bắt `BaseException` và luôn trả trạng thái thành công | Có thể nuốt tín hiệu hủy hoặc đóng generator, khiến tài nguyên và trạng thái bị sai | Bắt ngoại lệ nghiệp vụ cụ thể; dọn tài nguyên bằng `finally`; phát lại `CancelledError` hoặc `GeneratorExit` nếu đã bắt chúng. |

## Quy trình chẩn đoán

Khi gặp lỗi, thu nhỏ vấn đề theo thứ tự thay vì thử đổi nhiều tham số cùng lúc:

1. Ghi nhận thao tác tái hiện, kiểu dữ liệu đầu vào và số output mong đợi. Không chép dữ liệu nhạy cảm vào báo cáo lỗi.
2. Kiểm tra phiên bản Gradio, Python và các thư viện liên quan trong môi trường xảy ra lỗi. Đừng trộn ví dụ từ các phiên bản API khác nhau.
3. Thay phần tính nặng bằng một callback trả dữ liệu cố định đúng dạng. Nếu vẫn lỗi, tập trung vào wiring và component.
4. Kiểm tra mọi `return`, mọi `yield`, nhánh rỗng và nhánh ngoại lệ. Lập bảng vị trí output nếu cần.
5. Nếu dữ liệu cố định chạy được, khôi phục dần đọc dữ liệu, chuyển đổi, gọi dịch vụ và xử lý dài. Đặt log tại ranh giới, không chỉ ở đầu hàm.
6. Kiểm tra hủy ở lúc đang chờ, đang xử lý và sát lúc hoàn tất. Quan sát riêng trạng thái UI, log máy chủ và tác dụng phụ phía ngoài.

Đối với ứng dụng mẫu, có thể tự thực hành theo bảng dưới. Đây là các tình huống cần kiểm tra trong môi trường học, không phải tuyên bố rằng chương trình đã được chạy kiểm thử sẵn.

| Thao tác | Điều cần quan sát |
|---|---|
| Chạy `2 4 6`, không giả lập lỗi | Ba hàng với bình phương `4`, `16`, `36`; trung bình cuối là `4`; trạng thái hoàn tất |
| Chạy một chuỗi chỉ chứa khoảng trắng | Thông báo yêu cầu nhập số; không có kết quả hoàn tất mới |
| Chạy `2 x 6` | Thông báo chỉ ra giá trị thứ hai không hợp lệ |
| Chạy `nan`, `inf` hoặc `1000001` | Bị từ chối theo điều kiện miền dữ liệu |
| Chạy `2 4 6` và bật giả lập lỗi | Có thể đã có hai hàng tạm; UI không được gọi đó là kết quả hoàn tất; log có mã lượt và traceback |
| Chạy nhiều số rồi bấm dừng | Quan sát độ trễ dừng; không suy luận đã rollback hay đã dừng dịch vụ ngoài |
| Bấm dừng sau khi đã hoàn tất | Kết quả không bị hoàn tác chỉ vì gửi lệnh dừng |
| Chạy hợp lệ sau một lần lỗi | Giao diện tiếp tục hoạt động và không mang thông báo thành công của lượt trước sang lượt lỗi |

Điểm cốt lõi là giữ ba cam kết: **lỗi được giải thích đúng đối tượng, mỗi cập nhật tuân thủ hợp đồng component, và yêu cầu hủy không bị trình bày như một sự hoàn tác đã được xác nhận**. Khi ba cam kết này rõ ràng, giao diện dữ liệu mới đáng tin cả lúc công việc không đi theo luồng thành công.

## Bài thực hành

### Bài 1 — Hợp đồng ba output

Cho dữ liệu cố định `[["A", 10], ["B", 20]]` và callback `select_records(limit)` gắn với `outputs=[table, average, message]`. Chỉ giữ các hàng có giá trị lớn hơn hoặc bằng `limit`; giả định `limit` luôn là số hợp lệ.

Yêu cầu: viết hàm và ghi chính xác ba giá trị trả về khi `limit=10` và `limit=30`. Khi không có hàng, bảng phải rỗng, số trung bình phải rỗng và thông báo là `Không có hàng phù hợp.`; đây là kết quả tìm kiếm hợp lệ, không phải ngoại lệ. Khi có hàng, thông báo theo mẫu `Có 2 hàng`.

### Bài 2 — Kiểm tra biên mà không phụ thuộc giao diện

Viết `parse_measurements(text)` thuần Python: nhận từ 1 đến 4 số cách nhau bằng khoảng trắng, mỗi số phải hữu hạn và có trị tuyệt đối không vượt quá `100`. Trả danh sách `float`; trường hợp vi phạm phát sinh ngoại lệ riêng `InputProblem` với thông báo cho biết điều kiện sai. Kiểm tra số lượng trước khi chuyển kiểu từng token.

Đầu vào kiểm thử là `"   "`, `"2 x"`, `"nan"`, `"100.1"`, `"-100 0 100"` và `"1 2 3 4 5"`. Đầu ra cần nộp gồm mã hàm và bảng sáu kết quả mong đợi. Lớp giao diện sẽ bắt `InputProblem` rồi `raise gr.Error` với thông điệp tương ứng, không cần tạo `Blocks` trong bài này.

### Bài 3 — Phân biệt lỗi số lượng và lỗi kiểu output

Dùng bản sao học tập của sản phẩm mẫu, đầu vào `2 4 6`, tắt giả lập lỗi. Cố ý bỏ output thứ ba ở lần `yield` khởi tạo, ghi lại lỗi quan sát được rồi khôi phục hợp đồng; tiếp theo đổi số trung bình tại lần đó thành chuỗi `"Không tính được"`. Chỉ thay một yếu tố mỗi lần để phân biệt lỗi **số lượng output** với lỗi **kiểu dữ liệu output**.

Nộp hai dòng `yield` đã sửa sai có chủ ý, vị trí phát hiện lỗi dự kiến và dòng khôi phục. Không yêu cầu chép nguyên thông báo lỗi vì nội dung có thể khác giữa các phiên bản Gradio; phải chỉ ra lần nào không đủ ba giá trị và lần nào đủ ba nhưng không hợp component số.

### Bài 4 — Kết quả tạm và lỗi giữa luồng

Viết generator `stream_batches(fail_at)` xử lý ba giá trị `[10, 20, 30]`, tương ứng hai output `[preview, message]`. `preview` là bảng một cột. Hàm phải gửi bảng rỗng và nhãn `TẠM` khi bắt đầu, sau đó gửi ảnh chụp bảng sau mỗi bước; sau bước cuối gửi thêm nhãn `HOÀN TẤT`. Nếu `fail_at=3`, giả lập lỗi ngay trước khi thêm giá trị thứ ba và chuyển lỗi đó thành `gr.Error` an toàn.

Đầu ra cần nộp: mã generator, danh sách các bản cập nhật khi `fail_at=0` và khi `fail_at=3`, cùng vị trí dọn tài nguyên. Không `yield` trong `finally`. Giải thích vì sao bản cập nhật cuối đã nhận khi lỗi không được gắn nhãn hoàn tất, và vì sao Stop không chứng minh một lời gọi ngoài đã bị hủy.

### Bài 5 — Chính sách công bố kết quả theo phiên

Hệ thống job có hai phiên `S1`, `S2`. Phiên `S1` gửi job `A` với phiên bản bộ lọc `7`, rồi job `B` với phiên bản `8`. Phiên `S2` gửi job `C` với phiên bản `1`. Thứ tự hoàn thành là `B`, `A`, `C`. Sau khi `B` hoàn tất, một lệnh Stop cũ nhắm tới `A` mới đến máy chủ. Giả định job chỉ đọc dữ liệu, chưa có tác dụng phụ cần rollback.

Thiết kế bảng quyết định cho ba kết quả và lệnh Stop đó: chấp nhận hay loại bỏ, kết quả nào được phép hiện ở từng phiên, và trạng thái nào không được thay đổi. Nêu dữ liệu định danh cần lưu và điểm kiểm tra/cập nhật phải nguyên tử. Không dùng một biến `cancelled` chung cho mọi phiên.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

```python
def select_records(limit):
    records = [["A", 10], ["B", 20]]
    rows = [row[:] for row in records if row[1] >= limit]
    if not rows:
        return [], None, "Không có hàng phù hợp."
    average = sum(row[1] for row in rows) / len(rows)
    return rows, average, f"Có {len(rows)} hàng"
```

- `limit=10` trả `([["A", 10], ["B", 20]], 15.0, "Có 2 hàng")`.
- `limit=30` trả `([], None, "Không có hàng phù hợp.")`.

Cả hai nhánh đều trả đủ ba output theo đúng thứ tự. `None` ở đây cố ý xóa số trung bình cũ vì tập kết quả mới rỗng; dùng `gr.skip()` ở vị trí này sẽ giữ một số không còn đúng ngữ cảnh.

### Đáp án Bài 2

```python
import math


class InputProblem(Exception):
    pass


def parse_measurements(text):
    tokens = (text or "").split()
    if not 1 <= len(tokens) <= 4:
        raise InputProblem("Nhập từ 1 đến 4 số.")
    values = []
    for position, token in enumerate(tokens, start=1):
        try:
            value = float(token)
        except ValueError:
            raise InputProblem(
                f"Giá trị thứ {position} không phải số."
            ) from None
        if not math.isfinite(value) or abs(value) > 100:
            raise InputProblem(
                f"Giá trị thứ {position} phải hữu hạn, trị tuyệt đối tối đa 100."
            )
        values.append(value)
    return values
```

| Đầu vào | Kết quả mong đợi và lý do |
|---|---|
| `"   "` | `InputProblem`: không có số, dưới mức tối thiểu 1. |
| `"2 x"` | `InputProblem`: token thứ hai không chuyển được thành số. |
| `"nan"` | `InputProblem`: `float` đọc được nhưng không phải số hữu hạn. |
| `"100.1"` | `InputProblem`: vượt giới hạn trị tuyệt đối 100. |
| `"-100 0 100"` | `[-100.0, 0.0, 100.0]`: hai giá trị biên đều được phép. |
| `"1 2 3 4 5"` | `InputProblem`: có 5 token, bị từ chối trước khi chuyển kiểu. |

Tách hàm thuần giúp kiểm chứng quy tắc mà không cần trình duyệt. Chỉ bắt `InputProblem` tại adapter để tránh gắn nhãn lỗi lập trình hoặc hạ tầng là lỗi nhập liệu.

### Đáp án Bài 3

- Sai số lượng: `yield [], None`. Sự kiện khai báo ba output nhưng chỉ nhận hai giá trị, nên lỗi nằm ở khâu kiểm tra ánh xạ kết quả, không phải phép tính bình phương.
- Sai kiểu: `yield [], "Không tính được", "TẠM: bắt đầu"`. Đã đủ ba giá trị, nhưng chuỗi thứ hai không phải giá trị hợp lệ cho `gr.Number`; kiểm tra hậu xử lý của component số thay vì tiếp tục thêm dấu ngoặc.
- Khôi phục: `yield [], None, f"TẠM · lượt {run_id}: bắt đầu xử lý."`. Bảng và số trung bình được xóa khi lượt hợp lệ mới bắt đầu, còn thông báo nằm ở đúng vị trí thứ ba. Sau mỗi lần khôi phục cần chạy lại ca chuẩn để chắc rằng chỉ còn một biến thay đổi.

Nếu phiên bản đang dùng có thông báo hoặc hành vi ép kiểu khác, vẫn phân loại theo hợp đồng khai báo rồi kiểm tra tài liệu đúng phiên bản, không mặc định mọi chuỗi đều bị mọi component từ chối.

### Đáp án Bài 4

```python
import logging

import gradio as gr

logger = logging.getLogger("batch_example")


def stream_batches(fail_at):
    rows = []
    try:
        yield [], "TẠM: bắt đầu"
        for index, value in enumerate([10, 20, 30], start=1):
            if index == fail_at:
                raise RuntimeError("simulated batch failure")
            rows.append([value])
            yield [row[:] for row in rows], f"TẠM: {index}/3"
        yield [row[:] for row in rows], "HOÀN TẤT: 3/3"
    except RuntimeError:
        logger.exception("batch failed")
        raise gr.Error("Xử lý thất bại; bảng hiện tại chỉ là dữ liệu tạm.") from None
    finally:
        # Đóng tài nguyên riêng của lượt chạy ở đây nếu có.
        logger.info("batch generator ended")
```

Khi `fail_at=0`, lần lượt có 5 cập nhật: `([], "TẠM: bắt đầu")`, `([[10]], "TẠM: 1/3")`, `([[10], [20]], "TẠM: 2/3")`, `([[10], [20], [30]], "TẠM: 3/3")`, `([[10], [20], [30]], "HOÀN TẤT: 3/3")`. Lần cuối xác nhận hoàn tất riêng với bản cập nhật tạm đã đủ hàng.

Khi `fail_at=3`, chỉ có 3 cập nhật đầu, sau đó `gr.Error`. Không có bản cập nhật `HOÀN TẤT`, vì bước thứ ba chưa được thực hiện. `finally` chạy khi luồng Python kết thúc hoặc generator được đóng đúng cách, nhưng không phải bảo đảm dọn dẹp khi tiến trình bị kết thúc đột ngột. Trong ứng dụng thật, gắn generator với event rồi dùng event đó trong `cancels`; một job ở dịch vụ ngoài cần giao thức hủy và kiểm tra trạng thái riêng.

### Đáp án Bài 5

Lưu ít nhất `(session_id, job_id, filter_version)` cùng trạng thái job và con trỏ job hiện hành của mỗi phiên: `S1 → (B, 8)`, `S2 → (C, 1)`. Mỗi yêu cầu đọc hoặc hủy job phải được xác thực quyền sở hữu, không chỉ tin `session_id` do client gửi lên.

| Sự kiện | Quyết định | Trạng thái sau xử lý |
|---|---|---|
| `B` của `S1`, phiên bản `8`, hoàn tất | Chấp nhận vì còn là job hiện hành của `S1` | Công bố kết quả `B` cho `S1`; không cập nhật `S2`. |
| `A` của `S1`, phiên bản `7`, hoàn tất | Loại khỏi đường công bố vì đã lỗi thời | Giữ kết quả `B`; có thể ghi lịch sử rằng `A` đã hoàn tất nhưng không được công bố. |
| `C` của `S2`, phiên bản `1`, hoàn tất | Chấp nhận vì khớp job hiện hành của `S2` | Công bố `C` cho `S2`, giữ nguyên `B` của `S1`. |
| Stop cũ nhắm `A` đến sau khi `B` hoàn tất | Chỉ tác động tới `A` nếu job còn có thể hủy; nếu đã kết thúc thì trả trạng thái cuối của `A` | Không xóa kết quả `B`, không đánh dấu `B` bị hủy, không ảnh hưởng `C`. |

Kiểm tra job hiện hành và ghi kết quả công bố phải nằm trong cùng transaction hoặc vùng khóa theo phiên; nếu kiểm tra xong rồi mới ghi không có bảo vệ, một yêu cầu mới có thể chen vào giữa. Trạng thái phản hồi Stop cũng cần mang mã job để UI bỏ qua phản hồi cũ. Trong nhiều tiến trình, khóa bộ nhớ của một worker không đủ; dùng kho trạng thái chia sẻ với cập nhật có điều kiện. Chính sách này bảo vệ ngữ cảnh kết quả, không khẳng định đã dừng tính toán của job lỗi thời.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `return gr.Error("Sai dữ liệu")` không tương đương với `raise gr.Error("Sai dữ liệu")`?
2. Callback đã ghi log “completed” nhưng UI vẫn báo lỗi. Có thể kết luận tầng Python nghiệp vụ tính sai không? Cần kiểm tra ranh giới nào tiếp theo?
3. Khi nào chọn `gr.skip()` thay vì `None`, và phải thêm thông báo gì nếu giữ kết quả cũ sau lỗi?
4. Trong generator, vì sao `return final_rows` không gửi được bảng cuối cho component? Cần kiểm tra hợp đồng ở bao nhiêu lần cập nhật?
5. Một callback đã commit bản ghi rồi người dùng bấm Stop. Có thể nói bản ghi đã được rollback không? Trách nhiệm nào còn nằm ở tầng nghiệp vụ?
6. Vì sao `concurrency_limit=1` chưa đủ để cam kết “bộ lọc mới nhất luôn có kết quả đúng”, nhất là khi nhiều event cập nhật cùng bảng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `return` đưa đối tượng ngoại lệ vào đường dữ liệu output và có thể gây lỗi hậu xử lý. `raise` phát sinh ngoại lệ để Gradio xử lý thông báo lỗi theo cơ chế của nó, không gửi đối tượng đó như giá trị của component.
2. Không thể kết luận ngay. Kiểm tra cấu trúc output, hậu xử lý component và đường truyền tới trình duyệt, vì các bước này nằm sau điểm callback ghi log; log nên nêu rõ chỉ là đã hoàn thành tính toán ở server.
3. Dùng `gr.skip()` khi cố ý không thay giá trị component; dùng `None` khi muốn gửi giá trị rỗng theo hợp đồng của component. Nếu giữ dữ liệu cũ sau lỗi, phải nói rõ đó là kết quả trước hoặc dữ liệu tạm, không phải kết quả hoàn tất của bộ lọc mới.
4. `return` kết thúc generator; Gradio nhận luồng dữ liệu từ `yield`, không từ giá trị kết thúc đó. Mọi lần `yield`, kể cả bắt đầu, tiến độ và hoàn tất, đều phải đúng số lượng, thứ tự và kiểu output.
5. Không. Stop không tự đảo ngược commit hoặc gọi hủy ở dịch vụ ngoài; tầng nghiệp vụ phải thiết kế transaction trước commit hoặc thao tác bù trừ được cho phép sau commit, cùng cơ chế idempotency để thử lại an toàn.
6. Giới hạn này điều tiết thực thi của event hoặc nhóm tương ứng, không xác minh nguồn gốc kết quả so với lựa chọn hiện hành của phiên. Các event khác vẫn có thể tranh cập nhật, và yêu cầu cũ có thể không còn hợp bộ lọc hiện tại; cần mã job, phiên bản và quyền công bố kết quả có kiểm tra nguyên tử.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra input phía máy chủ, bao gồm chuỗi rỗng, số không hữu hạn, giới hạn số phần tử và giới hạn miền giá trị.
- [ ] Đối chiếu mọi nhánh `return` và mọi lần `yield` với bảng ánh xạ số lượng, thứ tự và kiểu của `outputs`.
- [ ] Thử dữ liệu rỗng và dữ liệu lỗi để xác nhận không đưa thông báo chuỗi vào component số hoặc bảng.
- [ ] Phân biệt rõ việc xóa kết quả bằng giá trị rỗng với giữ nguyên bằng `gr.skip()`; nhãn UI không gán dữ liệu cũ cho lượt mới.
- [ ] Thử lỗi trước lần cập nhật đầu và lỗi giữa luồng; không trường hợp nào được hiển thị là hoàn tất mới.
- [ ] Nối Stop tới đúng event, không xếp thao tác điều khiển sau công việc nặng; kiểm tra lúc chờ, đang chạy và đã hoàn tất.
- [ ] Xác nhận tài nguyên riêng được đóng khi generator hoặc coroutine kết thúc đúng cách; không nuốt tín hiệu hủy, không `yield` trong `finally`.
- [ ] Kiểm tra timeout và giao thức hủy riêng của dịch vụ ngoài; tài liệu vận hành không hứa Stop sẽ rollback dữ liệu đã ghi.
- [ ] Thử hai phiên và hai bộ lọc liên tiếp; cờ hủy, quyền đọc job và kết quả công bố không bị dùng chéo giữa các phiên.
- [ ] Thông báo lỗi hệ thống có mã tra cứu phù hợp, không lộ traceback hay bí mật; log cũng được rà soát dữ liệu nhạy cảm.
- [ ] Khóa phiên bản Gradio và Python của bản phát hành; kiểm tra các API event đang dùng trong chính môi trường đó.
- [ ] Nghiệm thu riêng UI, log máy chủ và tác dụng phụ; không dùng log “completed” hoặc thông báo Stop như bằng chứng duy nhất.

## Tài liệu tham khảo

- [Gradio — Error](https://gradio.app/docs/gradio/error): Tra cách phát sinh lỗi dành cho người dùng bằng `raise gr.Error` và phạm vi của thông điệp lỗi.
- [Gradio — Blocks and Event Listeners](https://gradio.app/guides/blocks-and-event-listeners): Tra ánh xạ output theo danh sách hoặc component, `gr.skip()` và nối chuỗi sự kiện theo kết quả.
- [Gradio — Streaming Outputs](https://gradio.app/guides/streaming-outputs): Tra cơ chế gửi kết quả dần từ generator và lý do phải kiểm tra từng lần `yield`.
- [Gradio — Event Listener với `gr.on`](https://gradio.app/docs/gradio/on): Tra các tham số điều khiển sự kiện, đặc biệt `cancels`, `queue`, `trigger_mode` và giới hạn đồng thời.
- [Gradio — Dataframe](https://gradio.app/docs/gradio/dataframe): Tra kiểu dữ liệu input/output mà bảng hỗ trợ để phân biệt lỗi cấu trúc với lỗi số lượng component.
- [Python 3.12 — Task Cancellation](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation): Tra `CancelledError`, dọn tài nguyên và cách truyền tiếp tín hiệu hủy trong coroutine.
