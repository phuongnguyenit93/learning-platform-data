# Điều tra event loop bị chặn bằng độ trễ tác vụ, trace và vị trí thao tác đồng bộ trong endpoint bất đồng bộ

> **Trọng tâm bài học:** Ghép độ trễ tiếp tục tác vụ, span và stack đúng worker/loop/thread để định vị thao tác đồng bộ trong endpoint bất đồng bộ. **Nguyên tắc cốt lõi:** Chỉ chọn ranh giới refactor khi đường gọi và nơi thực thi đã được chứng minh; thời gian endpoint dài không tự chứng minh event loop bị chặn.

## Mục tiêu học tập

- Phân biệt thời gian endpoint, độ trễ tiếp tục tác vụ, thời gian span và thời gian đợi thread bằng định nghĩa đo cụ thể.
- Tính các khoảng thời gian từ một timeline tổng hợp cùng miền đồng hồ mà không cộng trùng các độ trễ chồng lấp.
- Ghép trace, stack và mã nguồn để chỉ ra cạnh gọi đồng bộ đang thực thi trên thread event loop.
- Lựa chọn giữa giao diện I/O bất đồng bộ, adapter chuyển thread, endpoint đồng bộ và snapshot dựa trên hợp đồng công việc.
- Thiết kế refactor bảo toàn đầu ra, giới hạn dữ liệu, quyền sở hữu tài nguyên và hành vi lỗi; nêu rõ phần chưa được xác minh bằng thực thi.

Một endpoint khai báo `async def` vẫn có thể giữ luồng event loop trong một thao tác đồng bộ. Khi đó, tác vụ khác đã đến lúc tiếp tục nhưng chưa được chạy. Cần nối ba loại bằng chứng: **tác vụ trễ bao lâu**, **luồng event loop đang ở đâu**, và **đường gọi mã nguồn nào đưa thao tác đồng bộ vào luồng đó**.

Trong phạm vi xây dựng ứng dụng Python, bài học tập trung vào khả năng bảo trì một dịch vụ web ASGI dùng FastAPI và `asyncio`. Một hàm đọc dữ liệu vốn phù hợp với công cụ dòng lệnh không nhất thiết phù hợp khi được gọi trực tiếp trong endpoint bất đồng bộ. Các tích hợp cơ sở dữ liệu, API và tác vụ nền cũng cần được xét tại ranh giới tương tự, nhưng không phải mọi trường hợp phản hồi chậm đều có cùng nguyên nhân.

Bài dùng mã nguồn minh họa, trace tĩnh và mốc thời gian **hoàn toàn tổng hợp**. Không có dữ liệu từ hệ thống thật; không cần khởi động máy chủ, gửi yêu cầu, tạo tải hoặc chạy lại tình huống. Mã Python dưới đây dành cho đọc và thảo luận thiết kế, không phải bài thực hành thực thi. Các API Python được đối chiếu với tài liệu Python 3.12; khi áp dụng vào dự án, phải đối chiếu phiên bản đã khóa của dự án đó.

## 1. Mô hình thực thi cần hiểu trước khi đọc số liệu

Trong một luồng event loop, các Task thực thi theo cơ chế cộng tác, không tự ngắt nhau như các luồng hệ điều hành. Một đoạn mã đồng bộ giữ quyền điều khiển cho tới khi nó trả về. Không nên gọi công việc chặn trực tiếp trên luồng này. Đây là cơ sở để điều tra, không phải một quy tắc rằng mọi hàm `def` đều chậm. [Tài liệu Python: concurrency và blocking code](https://docs.python.org/3.12/library/asyncio-dev.html#concurrency-and-multithreading).

Cần phân biệt **khai báo bất đồng bộ** với **điểm thực sự nhường quyền**. `await` một coroutine khác không tự động chuyển nội dung của coroutine đó sang thread. Nếu coroutine con chỉ gọi hàm đồng bộ rồi trả về, đường gọi vẫn có thể không nhường quyền trong suốt thao tác ấy. [Tài liệu Python: coroutine và Task](https://docs.python.org/3.12/library/asyncio-task.html#coroutines).

Với FastAPI, endpoint `def` và dependency `def` do framework gọi được chuyển sang thread pool. Hàm tiện ích `def` mà mã ứng dụng tự gọi trực tiếp không được tự động chuyển như vậy. Vì thế phải đọc **ai gọi hàm**, không chỉ nhìn từ khóa trước tên hàm. [FastAPI: path operation functions và other utility functions](https://fastapi.tiangolo.com/async/#very-technical-details).

Ví dụ về bốn câu hỏi khi duyệt một đường gọi:

| Câu hỏi | Bằng chứng nên tìm |
|---|---|
| Endpoint thực thi trên luồng nào? | Loại endpoint, adapter của framework, định danh thread trong hồ sơ quan sát |
| Trước điểm chờ kế tiếp có làm gì đồng bộ? | Đọc tệp, gọi driver, khóa, định dạng dữ liệu hoặc handler ghi log |
| Thao tác đang chờ I/O hay đang tính toán? | Mẫu stack, CPU theo process và khoảng thời gian cùng phạm vi |
| Có chuyển việc sang nơi khác thật không? | Ranh giới adapter cụ thể và stack của thread thực hiện, không chỉ tên hàm có hậu tố `_async` |

Một thao tác I/O có thể giải phóng GIL trong lúc chờ nhưng luồng gọi nó vẫn chưa trở về vòng lặp. Đừng dùng lập luận “đã nhả GIL nên event loop không bị giữ” để bỏ qua vị trí gọi. GIL và quyền điều khiển vòng lặp là hai vấn đề khác nhau.

### Sơ đồ ghép bằng chứng trước khi refactor

```mermaid
flowchart TD
    A["Chọn hồ sơ tĩnh cùng worker và loop"] --> B["Tính độ trễ từ hạn hẹn và lúc chạy tiếp"]
    B --> C["Đặt độ trễ cạnh span thao tác"]
    C --> D["Gắn mẫu stack vào đúng thread"]
    D --> E["Đọc đường gọi và adapter thực tế"]
    E --> F{"Đủ bằng chứng thao tác đồng bộ trên loop?"}
    F -->|Có| G["Chọn ranh giới refactor và hợp đồng lỗi"]
    F -->|Chưa| H["Ghi phần chưa biết và đối chiếu giả thuyết khác"]
    G --> I["Rà soát tĩnh đầu ra và vòng đời tài nguyên"]
    H --> C
```

Nhánh “Chưa” chỉ yêu cầu đối chiếu hồ sơ đã cung cấp, không yêu cầu thu thập thêm bằng cách gửi yêu cầu hay tạo tải. Stack nằm ở thread phụ phải được giải thích theo nhánh khác, không gán cho thread event loop.

## 2. Định nghĩa đúng độ trễ đang điều tra

### Thời gian xử lý không đồng nghĩa độ trễ được lập lịch

Trong bài này, **độ trễ tiếp tục tác vụ** là khoảng từ lúc tác vụ đáng lẽ có thể tiếp tục tới lúc nó thực sự được chạy tiếp:

```text
resume_delay_ms = actual_resume_ms - planned_resume_ms
```

Mốc `planned_resume_ms` là hạn hẹn của tác vụ trong mô hình, không phải thời điểm một yêu cầu đến proxy. Một phép đo event-loop lag cũng dùng ý tưởng đối chiếu thời điểm hẹn với thời điểm thực thi, nhưng chi tiết phụ thuộc cách thu thập. Không gán nhãn mọi thời gian chờ của Task là event-loop lag.

| Đại lượng | Câu hỏi trả lời | Không tự chứng minh được |
|---|---|---|
| Thời gian endpoint | Từ lúc endpoint bắt đầu tới lúc kết thúc mất bao lâu? | Trong khoảng đó event loop có được rảnh không |
| Độ trễ tiếp tục tác vụ | Tác vụ tới hạn nhưng phải chờ thêm bao lâu? | Dòng mã nào gây trễ |
| Thời gian span thao tác | Khoảng mã được đánh dấu kéo dài bao lâu? | Toàn bộ thời gian là CPU hay I/O |
| Thời gian đợi thread | Từ lúc giao việc tới lúc thread bắt đầu | Luồng event loop có bị giữ hay không |
| Mẫu stack của thread | Tại thời điểm lấy mẫu, thread ở đường gọi nào? | Thread ở đó liên tục bao lâu |

Các phép trừ phải dùng cùng miền đồng hồ và cùng đơn vị. `loop.time()` dùng đồng hồ đơn điệu nội bộ của event loop; mốc tuyệt đối của nó không phải thời gian lịch để đem trừ trực tiếp với timestamp trên máy khác. [Python: scheduling delayed callbacks và `loop.time()`](https://docs.python.org/3.12/library/asyncio-eventloop.html#scheduling-delayed-callbacks).

Trong hồ sơ chẩn đoán nên có process/worker, loop, thread, phiên bản triển khai và mã tương quan đã ẩn danh. Hai tác vụ ở hai worker khác nhau không cùng tranh quyền trên một event loop. Một giá trị trung bình gộp nhiều worker có thể che mất trường hợp chỉ một worker bị ảnh hưởng.

## 3. Hồ sơ tổng hợp: đọc cấu hình đồng bộ trong endpoint

### Dữ kiện và giả định

Một dịch vụ có endpoint đọc bản cấu hình hiển thị. Nhóm phát triển tái sử dụng hàm từng được gọi từ CLI. Trong tình huống này:

- Worker `w1`, loop `L1` và thread `T-loop-w1` là phạm vi đang xét.
- Tệp cấu hình do ứng dụng quản lý, đường dẫn cố định, dữ liệu hợp lệ và không quá 4 KiB.
- Đọc tệp là phần chờ đáng kể; phân tích JSON và tạo kết quả rất nhỏ trong ca này.
- Các mốc bên dưới tính bằng mili giây, cùng một gốc đồng hồ đơn điệu giả định.
- Không suy ra đặc tính của mọi hệ thống tệp từ ca tổng hợp này.

Mã trước sửa, chỉ để kiểm tra đường gọi:

```python
import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
SETTINGS_PATH = Path("fixtures/display-settings.json")


def read_display_settings_sync() -> dict[str, str]:
    # A: đọc tệp đồng bộ, sau đó giải mã dữ liệu nhỏ trong ví dụ.
    text = SETTINGS_PATH.read_text(encoding="utf-8")
    data = json.loads(text)
    return {"theme": data["theme"]}


@router.get("/display-settings")
async def display_settings() -> dict[str, str]:
    # B: lời gọi trực tiếp, không có adapter chuyển thread.
    return read_display_settings_sync()
```

`Path.read_text()` mở, đọc nội dung văn bản rồi đóng tệp. Nó không phải một hàm bất đồng bộ để endpoint tự `await`. [Python: `Path.read_text()`](https://docs.python.org/3.12/library/pathlib.html#pathlib.Path.read_text).

Điểm cần sửa không phải chữ `def` ở hàm đọc cấu hình. Đó là **ranh giới B**, nơi endpoint bất đồng bộ gọi trực tiếp một chuỗi thao tác có thể chờ. Chuyển phần thân hàm đọc vào một `async def` khác mà vẫn gọi `read_text()` trực tiếp không thay đổi ranh giới thực thi.

### Trục thời gian được cung cấp sẵn

| Mốc hoặc khoảng | Sự kiện tổng hợp trên `w1/L1` |
|---|---|
| 100 | Task endpoint `E` sẵn sàng |
| 102 | `E` bắt đầu chạy endpoint |
| 105 | `E` vào hàm đọc đồng bộ; bắt đầu span `settings.read_sync` |
| 120 | Tác vụ `B` tới hạn tiếp tục |
| 150 | Mẫu stack thứ nhất của `T-loop-w1` ở thao tác đọc tệp |
| 200 | Tác vụ `C` tới hạn tiếp tục |
| 300 | Mẫu stack thứ hai của `T-loop-w1` vẫn ở đường gọi đọc tệp |
| 385 | Hàm đồng bộ trả về; kết thúc span `settings.read_sync` |
| 390 | Endpoint `E` kết thúc |
| 392 | `B` thực sự chạy tiếp |
| 393 | `C` thực sự chạy tiếp |
| 400 → 402 | Tác vụ `D` tới hạn rồi chạy tiếp |

Các bản ghi tương quan tĩnh, rút gọn để đọc:

```text
worker=w1 loop=L1 task=E span=endpoint.display_settings
start_ms=102 end_ms=390 duration_ms=288

worker=w1 loop=L1 task=E span=settings.read_sync
start_ms=105 end_ms=385 duration_ms=280

worker=w1 loop=L1 task=B planned_ms=120 actual_ms=392 delay_ms=272
worker=w1 loop=L1 task=C planned_ms=200 actual_ms=393 delay_ms=193
worker=w1 loop=L1 task=D planned_ms=400 actual_ms=402 delay_ms=2
```

Phép tính:

- Endpoint chạy trong `390 − 102 = 288 ms`. Nếu tính từ lúc `E` sẵn sàng thì là `290 ms`; phải ghi rõ định nghĩa.
- Span đồng bộ kéo dài `385 − 105 = 280 ms`.
- `B` trễ `392 − 120 = 272 ms`; `C` trễ `393 − 200 = 193 ms`.
- `D` chỉ trễ `2 ms`, sau khi khoảng đọc đã kết thúc.

Endpoint minh họa không có điểm nhường quyền trong phần thân, nên `B` và `C` chỉ tiếp tục sau khi endpoint đã trả về. Không cộng `272 + 193` để kết luận event loop bị giữ `465 ms`. Hai độ trễ chồng lấp trên cùng một khoảng. Cũng không đòi độ trễ của `B` phải bằng `280 ms`: nó tới hạn sau khi đoạn đọc đã bắt đầu và còn có sai khác lập lịch nhỏ khi vòng lặp hoạt động trở lại.

### Trace và stack nói những điều khác nhau

Trace của endpoint cho biết quan hệ cha–con giữa endpoint và thao tác đọc. Hai mẫu stack giả định có cùng hình dạng sau:

```text
Mẫu tĩnh tại 150 ms và 300 ms
process=w1, thread=T-loop-w1, role=event-loop-thread

  display_settings
    -> read_display_settings_sync
      -> pathlib.Path.read_text
        -> TextIOWrapper.read  [ranh giới I/O minh họa]
```

Đây là **sơ đồ stack tổng hợp**, không phải đầu ra nguyên dạng của một profiler hay traceback lỗi. Nó không chứa số dòng hoặc chi tiết nội bộ được giả làm kết quả thu thập thật.

Chuỗi lập luận cho ca này:

1. `B` và `C` cùng loop bị trễ trong khoảng span đọc của `E`.
2. Mẫu stack đặt **thread event loop**, không phải một thread phụ, trong đường đọc đồng bộ.
3. Mã B xác nhận không có ranh giới chuyển việc sang thread khác.
4. Sau khoảng ấy, độ trễ của `D` nhỏ hơn rõ rệt trong bộ dữ kiện này.

Vì vậy, dữ kiện **ủng hộ mạnh** chẩn đoán: lời gọi đọc đồng bộ trực tiếp đang giữ quyền điều khiển loop trong ca minh họa. Tuy nhiên, chưa đủ dữ kiện để nói ổ đĩa hỏng, hệ thống tệp có vấn đề cụ thể, hoặc việc phân tích JSON luôn không đáng kể trong mọi phiên bản dữ liệu. Hai mẫu stack không tự chứng minh một khoảng liên tục; kết luận dựa trên việc ghép mẫu stack với trục thời gian và đường gọi.

## 4. Quy trình điều tra từ bằng chứng sẵn có

### Bước 1: chốt phạm vi trước khi quy trách nhiệm

Ghi rõ endpoint, phiên bản mã, worker/loop/thread, khoảng thời gian và cách đo. Đối chiếu mã nguồn đúng bản triển khai thay vì một nhánh mới hơn. Với dữ liệu thật, ưu tiên hồ sơ quan sát đã có và đã được phép truy cập; không tạo thêm lưu lượng chỉ để tìm bằng chứng.

Đừng bỏ qua middleware, dependency, bước mã hóa phản hồi và ghi log. Khoảng giữ loop có thể nằm ngoài phần thân endpoint. Một span chỉ bao quanh truy vấn không giải thích phần thời gian chưa được đánh dấu trước hoặc sau nó.

### Bước 2: đặt độ trễ tác vụ cạnh span

Dùng bảng cùng đơn vị như hồ sơ tổng hợp. Tìm các tác vụ **đã đủ điều kiện** nhưng tiếp tục muộn trong cùng loop. Nếu chỉ biết lúc tạo Task mà chưa biết nó đang chờ gì, không được coi toàn bộ tuổi của Task là độ trễ lập lịch.

Một trace ứng dụng trống đoạn không đồng nghĩa CPU đang bận ở đó. Đoạn trống cũng có thể là chờ I/O, thiếu instrumentation hoặc process không được hệ điều hành cấp CPU. Cần ghi phần chưa biết, không tự điền nguyên nhân.

### Bước 3: gắn stack vào đúng thread

Phân biệt ba loại hồ sơ:

- **Span phân tán:** mô tả thời gian và quan hệ các công việc; không tự nêu trạng thái thực thi của thread.
- **Stack thread:** giúp định vị đường gọi tại thời điểm lấy mẫu.
- **Stack Task:** hữu ích cho coroutine đang tạm dừng, không thay thế stack thread đang thực hiện thao tác đồng bộ.

`Task.get_stack()` có giới hạn, đặc biệt chỉ trả một frame cho coroutine đang bị treo chờ. Một tác vụ chẩn đoán chạy ngay trên loop đang bị giữ cũng chưa được chạy cho tới khi loop trở lại. Không diễn giải việc nó không ghi được mẫu đúng lúc là “không có vấn đề”. [Python: `Task.get_stack()`](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.Task.get_stack).

### Bước 4: dùng cảnh báo chậm như một đầu mối

Trong chế độ debug của `asyncio`, callback vượt ngưỡng được ghi log; tài liệu Python 3.12 nêu mặc định `100 ms`, có thể điều chỉnh bằng `loop.slow_callback_duration`. Cảnh báo không phải phân rã từng dòng của endpoint. [Python: debug mode](https://docs.python.org/3.12/library/asyncio-dev.html#debug-mode).

Không bật debug hoặc log chi tiết trên toàn hệ thống chỉ vì đọc bài này. Việc thay đổi quan sát cần phạm vi, chi phí và quyền phù hợp. Trong hồ sơ sẵn có, cảnh báo phát ra sau một đoạn chạy dài có thể bổ trợ timeline, nhưng tên Task trong log chưa đủ xác định thao tác con nào gây chờ.

### Bước 5: đọc xuyên qua các lớp bọc

Từ endpoint đi theo hàm thực sự được gọi, tới thao tác I/O hoặc tính toán bên trong. Với mỗi cạnh, ghi:

```text
caller -> callee -> nơi thực thi -> có thể chờ gì -> bằng chứng
```

Áp vào tình huống:

```text
display_settings -> read_display_settings_sync
-> thread event loop -> đọc tệp -> mã B + hai mẫu stack
```

Việc tìm từ khóa `async` không thay thế bước này. Tên repository, service hoặc SDK không bảo đảm tính bất đồng bộ. Một wrapper trả về coroutine vẫn có thể che lời gọi đồng bộ ở sâu bên trong.

### Kiểm tra các giải thích cạnh tranh

| Giả thuyết | Dấu hiệu có thể gặp | Phần cần kiểm tra thêm từ hồ sơ phù hợp |
|---|---|---|
| I/O đồng bộ giữ loop | Lag cùng loop tăng; stack loop ở lời gọi đồng bộ; CPU có thể thấp | Đường gọi có adapter hay không, khoảng chờ thuộc thao tác nào |
| I/O bất đồng bộ chậm | Endpoint lâu nhưng tác vụ độc lập vẫn tiếp tục gần hạn | Span chờ downstream và bằng chứng về driver thực dùng |
| Chờ thread thực hiện | Thời gian giao việc → bắt đầu thread dài; loop vẫn có thể đáp ứng | Hàng đợi, thời gian phục vụ và năng lực thread thực tế |
| Công việc CPU trên loop | Stack lặp lại ở xử lý dữ liệu; CPU của process có thể tăng | Phạm vi dữ liệu, chi phí tính toán, thời gian CPU so với thời gian trôi qua |
| Process bị tạm dừng hoặc thiếu CPU | Nhiều hoạt động của process cùng có khoảng ngắt | Telemetry hệ điều hành/container, không chỉ trace endpoint |
| Khóa đồng bộ hoặc handler log | Stack loop ở chỗ chờ khóa/ghi log | Ai giữ khóa, handler nào được gọi, phạm vi đồng bộ |

Bảng này hướng dẫn loại trừ, không phải bộ quy tắc kết luận tự động. Ví dụ CPU thấp không loại trừ việc luồng event loop đang chờ một thao tác đồng bộ. Ngược lại, chỉ có lag cao cũng chưa xác định được thao tác đồng bộ nào.

## 5. Chọn ranh giới sửa thay vì sửa tên hàm

### Quyết định theo bản chất công việc

| Điều kiện đã xác nhận | Hướng thiết kế để xem xét |
|---|---|
| Thư viện có giao diện bất đồng bộ thực, phù hợp vòng đời ứng dụng | Dùng giao diện ấy và chờ đúng hợp đồng của thư viện |
| Hàm cũ chủ yếu chờ I/O, cần tiếp tục dùng và phù hợp chạy ở thread | Đặt ranh giới chuyển thread rõ ràng quanh phần đồng bộ |
| Toàn bộ endpoint là công việc đồng bộ trong FastAPI | Cân nhắc endpoint `def` để framework điều phối, sau khi kiểm tra dependency và hợp đồng |
| Chi phí chính là tính toán Python lớn | Thiết kế lại cách xử lý; cân nhắc process hoặc job độc lập với đầu vào và vòng đời rõ ràng |
| Dữ liệu cấu hình ít thay đổi, không cần đọc lại mỗi lần | Xem xét snapshot/cache có quy tắc làm mới và tính nhất quán cụ thể |

Không đổi toàn bộ ứng dụng sang `def` chỉ vì một lời gọi sai vị trí. Cũng không thay driver cơ sở dữ liệu chỉ từ một bảng độ trễ: trước hết phải xác nhận driver nào đang chạy và tài nguyên nào thuộc thread/loop nào.

### Refactor khái niệm cho hồ sơ đang xét

Với giả định dữ liệu nhỏ, chỉ đọc, và phần đáng kể là chờ tệp, có thể giữ nguyên hàm đồng bộ và sửa ranh giới endpoint:

```python
import asyncio


@router.get("/display-settings")
async def display_settings() -> dict[str, str]:
    # Thay cho lời gọi trực tiếp ở B; giữ các định nghĩa khác của ví dụ.
    return await asyncio.to_thread(read_display_settings_sync)
```

Đây là **đoạn thay thế** cho endpoint cũ, không phải đăng ký thêm một endpoint trùng đường dẫn. Nó minh họa việc chuyển hàm đồng bộ sang thread; chưa phải cấu hình đầy đủ cho phát hành.

`asyncio.to_thread()` phù hợp để đưa công việc I/O đồng bộ ra thread. Với CPython có GIL, không mặc định xem nó là giải pháp cho tính toán Python nặng; cần xét riêng thư viện có nhả GIL hoặc mô hình thực thi khác. [Python: running in threads](https://docs.python.org/3.12/library/asyncio-task.html#running-in-threads).

Sửa này nhằm giảm việc giữ loop, **không làm thao tác đọc tệp tự nhanh hơn**. Thread có thể còn phải chờ được nhận việc. Giữ nguyên tên span đọc dữ liệu và thêm khả năng phân biệt thời gian đợi trước khi thread bắt đầu với thời gian thao tác thực hiện để không mất khả năng giải thích.

### Những điều kiện phòng vệ còn phải thiết kế

- **Giới hạn công việc:** giả định tệp không quá 4 KiB trong đề bài phải trở thành hợp đồng được thực thi nếu dùng ngoài bài học. Giới hạn lượng đọc trước khi phân tích, kiểm tra schema và quy định cách xử lý dữ liệu sai. Không đọc toàn bộ rồi mới coi kiểm tra kích thước là hàng rào bộ nhớ.
- **Quyền sở hữu tài nguyên:** hàm đọc có thể tạo và đóng handle tệp trong chính thread của nó. Không suy rộng thành quyền dùng chung một database session, client hoặc đối tượng gắn với event loop giữa các thread.
- **Năng lực hữu hạn:** đặt chính sách tiếp nhận và thời gian đợi công việc phù hợp. Không dồn vô hạn lời gọi vào hàng đợi hoặc tự tạo thread cho từng lần gọi.
- **Lỗi và vòng đời:** bảo toàn hợp đồng lỗi của endpoint, không trả thành công khi đọc thất bại; không để thông báo lỗi lộ đường dẫn hoặc nội dung cấu hình. Xác định hành vi khi ứng dụng dừng mà thao tác vẫn còn chạy.
- **Tính nhất quán dữ liệu:** nếu chọn cache/snapshot, định nghĩa ai cập nhật, khi nào bản mới có hiệu lực và khi làm mới thất bại thì dùng bản nào. Cache là quyết định nghiệp vụ, không chỉ là mẹo giảm độ trễ.

Starlette dùng `anyio.to_thread.run_sync` cho các trường hợp đồng bộ do framework điều phối và có giới hạn năng lực dùng chung với các tác vụ liên quan. Không giả định adapter `asyncio` trong đoạn thay thế có cùng chính sách giới hạn với adapter của framework, cũng không tăng số thread theo cảm tính. [Starlette: thread pool và concurrency limitations](https://starlette.dev/threadpool/).

### Timeout không phải nút dừng thread

Một coroutine thôi chờ kết quả không đồng nghĩa thao tác đồng bộ đang chạy trong thread đã dừng. Theo hợp đồng `concurrent.futures`, một Future đại diện công việc đã chạy không hủy được bằng `cancel()`. [Python: `Future.cancel()`](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Future.cancel).

Hệ quả thiết kế cho ca này:

1. Không quảng bá timeout ở tầng endpoint thành thời hạn cứng cho thao tác đọc.
2. Nếu thao tác có hỗ trợ timeout riêng, phải cấu hình ở đúng thư viện; không giả định mọi I/O tệp đều có timeout như một HTTP client.
3. Nếu dùng bộ giới hạn, phải theo dõi vòng đời **công việc còn thực sự chạy**, không chỉ số coroutine còn chờ. Coroutine bị hủy và nhả một semaphore sớm có thể làm số công việc nền thực tế vượt dự tính.
4. Không tự động lặp lại thao tác chỉ vì người chờ đã hết hạn, nhất là với công việc có tác dụng ghi dữ liệu.

Với các tác vụ nền, chuyển việc ra sau phản hồi không tự giải quyết vị trí thực thi hoặc quyền sở hữu tài nguyên. Vẫn phải kiểm tra adapter, giới hạn và cơ chế theo dõi lỗi.

## 6. Sản phẩm mẫu: bản refactor hoàn chỉnh để duyệt tĩnh

### Từ dữ kiện tới sản phẩm đầu ra

Tiếp tục hồ sơ `w1/L1` ở mục 3: đầu vào là tệp cấu hình do ứng dụng quản lý tại đường dẫn cố định, chứa JSON UTF-8 như dưới đây, không quá 4 KiB. Đường gọi cũ đã được xác định là gọi trực tiếp I/O đồng bộ trên loop; lựa chọn ở đây là giữ bộ đọc đồng bộ và đặt ranh giới chuyển thread ở endpoint. Không thay dữ kiện timeline thành kết quả thực nghiệm mới.

```json
{"theme": "dark"}
```

Sản phẩm dưới đây là **toàn bộ nội dung một mô-đun** `display_settings_app.py`, không ghép thêm vào router đã đăng ký ở mục 3. Mã có đủ import, ứng dụng, bộ đọc và endpoint để duyệt đường đi đầu-cuối. Trong bài này chỉ đọc mã, không lưu thành tệp bổ sung, không chạy ứng dụng, kiểm thử hay gửi yêu cầu.

```python
import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException

app = FastAPI()
SETTINGS_PATH = Path("fixtures/display-settings.json")
MAX_SETTINGS_BYTES = 4 * 1024


class SettingsFormatError(ValueError):
    pass


def read_display_settings_sync() -> dict[str, str]:
    # Handle được tạo, dùng và đóng trong cùng lời gọi ở thread phụ.
    with SETTINGS_PATH.open("rb") as stream:
        raw = stream.read(MAX_SETTINGS_BYTES + 1)
    if len(raw) > MAX_SETTINGS_BYTES:
        raise SettingsFormatError("settings too large")

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SettingsFormatError("invalid settings encoding or JSON") from exc

    if not isinstance(data, dict):
        raise SettingsFormatError("settings must be an object")
    theme = data.get("theme")
    if not isinstance(theme, str) or not theme.strip() or len(theme) > 40:
        raise SettingsFormatError("theme must be a non-empty short string")
    return {"theme": theme}


@app.get("/display-settings")
async def display_settings() -> dict[str, str]:
    try:
        return await asyncio.to_thread(read_display_settings_sync)
    except (OSError, SettingsFormatError):
        raise HTTPException(
            status_code=503,
            detail="Cấu hình tạm thời không khả dụng",
        ) from None
```

Đầu ra nghiệp vụ suy ra bằng đọc mã khi bộ đọc hoàn tất thành công là JSON `{"theme":"dark"}` với trạng thái `200`. Với tệp không tồn tại, lỗi đọc, JSON sai, dữ liệu quá lớn hoặc `theme` sai schema, đầu ra theo hợp đồng là trạng thái `503` và JSON `{"detail":"Cấu hình tạm thời không khả dụng"}`. Đây là kết quả dự kiến theo nhánh mã, không phải phản hồi đã quan sát từ máy chủ.

### Phân tích thiết kế và nhánh biên

1. **Ranh giới thực thi rõ ràng:** endpoint chỉ điều phối và chờ `asyncio.to_thread`; cả mở tệp, đọc và giải mã nằm trong hàm đồng bộ. Nhờ đó không để sót thao tác mở/đọc tệp trên loop, cũng không cần đổi tên helper để giả lập tính bất đồng bộ.
2. **Giới hạn trước khi giải mã:** bộ đọc chỉ yêu cầu tối đa `4 KiB + 1 byte`; byte dư dùng để phát hiện vượt hợp đồng. Không đọc toàn bộ một tệp tùy ý rồi mới so kích thước. Giới hạn này cũng giữ giả định dữ liệu phân tích nhỏ của case study.
3. **Quyền sở hữu tài nguyên:** `with` đóng handle kể cả khi đọc thất bại; không truyền handle hay client dùng chung từ loop sang thread. Đường dẫn cố định do ứng dụng quản lý, không lấy từ đầu vào endpoint.
4. **Hợp đồng kết quả và lỗi tách biệt:** kiểm tra object JSON và chuỗi `theme` trước khi trả về; không biến dữ liệu sai thành cấu hình rỗng thành công. Lỗi bên ngoài dùng thông báo chung, không lộ đường dẫn hay nội dung tệp.

| Nhánh biên cho việc đọc tĩnh | Đầu ra dự kiến | Lý do |
|---|---|---|
| Tệp đúng 4 KiB, JSON hợp lệ và `theme` đạt schema | `200`, object chỉ có `theme` | Giới hạn là bao gồm 4 KiB; trường phụ không được đưa vào kết quả |
| Bộ đọc nhận 4 KiB + 1 byte | `503`, thông báo chung | Từ chối trước bước giải mã JSON |
| `{"theme": null}` hoặc JSON gốc là một danh sách | `503`, thông báo chung | Không thỏa hợp đồng object có chuỗi `theme` |
| Tệp không có hoặc thao tác đọc phát sinh `OSError` | `503`, thông báo chung | Không có cấu hình hợp lệ để trả thành công |

Mã mẫu không tự giải quyết năng lực thread, thời hạn cứng cho I/O tệp, thay đổi cấu hình đồng thời hay công việc còn chạy khi coroutine bị hủy. Những phần này phải nằm trong bản duyệt vòng đời ở mục 5 và checklist; không được coi đoạn mã là cấu hình phát hành đã nghiệm thu. Không có retry tự động hoặc khẳng định thao tác thread dừng khi người gọi thôi chờ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi helper thành `async def` rồi vẫn gọi `Path.read_text()` trực tiếp bên trong | Wrapper không tự chuyển thread; endpoint vẫn giữ loop trong thao tác đồng bộ | Giữ helper đồng bộ và đặt `await asyncio.to_thread(helper)` tại ranh giới gọi, hoặc dùng giao diện I/O bất đồng bộ thực phù hợp |
| Cộng độ trễ `B` và `C` thành thời gian loop bị giữ | Hai tác vụ chờ qua các đoạn chồng lấp nên bị đếm lặp | Tính từng `actual − planned`, đặt cạnh span cùng loop; ghi `272 ms` và `193 ms`, không kết luận khoảng giữ là `465 ms` |
| Thấy stack đọc tệp ở bất kỳ thread nào rồi quy cho loop | Thao tác có thể đã được chuyển sang thread phụ; nhầm chủ thể làm sai chẩn đoán | Đối chiếu worker, loop, định danh và vai trò thread trước khi ghép mẫu vào timeline |
| Endpoint vẫn gần `290 ms` nên tuyên bố adapter thất bại | Thời gian I/O có thể giữ nguyên trong khi tác vụ độc lập được tiếp tục đúng hạn | Đánh giá riêng thời gian endpoint và độ trễ tác vụ; dùng bảng giả định trước/sau với cùng định nghĩa |
| Bắt mọi lỗi cấu hình rồi trả `{"theme":""}` với trạng thái thành công | Che mất lỗi đọc/schema, phía dùng không phân biệt được cấu hình hợp lệ và dữ liệu thay thế | Chốt schema và nhánh lỗi riêng; mẫu hoàn chỉnh trả `503` với thông báo chung khi không có cấu hình hợp lệ |
| Coi timeout của coroutine là bằng chứng thread đã dừng rồi lập tức nhận lại một công việc thay thế | Công việc đang chạy có thể tiếp tục sau khi bên chờ rời đi; số công việc thực tăng ngoài dự tính | Theo dõi hoàn tất thực tế, không retry mặc định; rà soát cơ chế giới hạn theo vòng đời công việc thay vì chỉ đếm coroutine đang chờ |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ dùng dữ kiện tĩnh. Đầu ra là phép tính, sơ đồ đường gọi hoặc bản duyệt bằng văn bản; không chạy mã, không tạo lưu lượng và không dùng hệ thống thật.

### Bài 1 — Tính và chú thích một timeline

Đầu vào tổng hợp cùng `w2/L2`: endpoint chạy từ `10` tới `96 ms`; span đọc từ `12` tới `92 ms`; `P` tới hạn `30`, tiếp tục `98`; `Q` tới hạn `60`, tiếp tục `99`; `R` tới hạn `120`, tiếp tục `121`. Tất cả dùng cùng đồng hồ đơn điệu.

Đầu ra: bảng gồm thời gian endpoint, thời gian span và ba độ trễ; kèm hai câu giải thích tại sao không dùng tổng độ trễ `P + Q` làm thời gian loop bị giữ và phần dữ kiện nào còn thiếu để xác nhận đường gọi.

### Bài 2 — Rà soát wrapper và chọn refactor

Đầu vào: endpoint `async def label()` gọi `await load_label_async()`. Hàm `load_label_async()` cũng là `async def`, nhưng bên trong chỉ gọi `Path.read_text()` và trả chuỗi. Tệp do ứng dụng quản lý, hợp lệ, không quá 3 KiB; việc đọc là phần chờ chính. Mẫu stack được gán đúng thread loop ở lời gọi đọc.

Đầu ra: vẽ chuỗi ba cạnh từ endpoint tới thao tác đọc, chỉ ra nơi thiếu ranh giới điều phối; nêu hai phương án sửa hợp lệ và chọn một phương án với lý do. Phải chỉ rõ thao tác mở/đọc thực sự nằm ở đâu sau sửa, không chỉ thay tên hàm.

### Bài 3 — Lập bảng hợp đồng lỗi

Đầu vào là bộ đọc trong sản phẩm mẫu, với bốn ca độc lập: (a) `{"theme":"light"}`, (b) `{"theme":null}`, (c) bộ đọc nhận `4097` byte, (d) mở tệp phát sinh `FileNotFoundError`. Không cần nội dung thật của bất kỳ tệp nào.

Đầu ra: bảng bốn dòng ghi nhánh xử lý, trạng thái, JSON trả về theo mã; giải thích ca nào bị từ chối trước phân tích JSON và tại sao không đưa đường dẫn tệp vào JSON lỗi.

### Bài 4 — Tổng hợp hồ sơ có thread phụ và hủy chờ

Đầu vào tổng hợp `w5/L5`: span endpoint `105–405 ms`; giao việc lúc `110`, thread phụ bắt đầu `150`, hoàn tất `400`; tác vụ độc lập `U` tới hạn `120`, tiếp tục `122`. Mẫu stack lúc `210` đặt thao tác đọc trên `T-bg`, không phải `T-loop`. Một tác vụ người chờ khác thôi chờ kết quả của công việc này ở mốc `200`; hồ sơ vẫn ghi nhận thread hoàn tất ở `400`.

Đầu ra: tính thời gian endpoint, đợi thread, thực hiện thao tác và độ trễ `U`; viết bản duyệt bốn ý tách chẩn đoán loop, vấn đề hàng đợi, vòng đời khi bên chờ rời đi và kết luận chưa thể xác nhận. Không đề xuất tạo thêm yêu cầu để kiểm tra.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** endpoint `96 − 10 = 86 ms`; span `92 − 12 = 80 ms`; độ trễ `P = 68 ms`, `Q = 39 ms`, `R = 1 ms`. Tổng `107 ms` của `P + Q` đếm lặp phần chờ chồng lấp, không phải một khoảng giữ loop liên tục. Timeline chưa cho biết thread đang ở thao tác nào hoặc có adapter hay không, nên còn cần stack đúng thread và đường gọi mã nguồn để quy nguyên nhân.
2. **Bài 2:** `label → load_label_async → Path.read_text → thao tác đọc đồng bộ`; cạnh vào thao tác đọc chưa có adapter, còn `await` wrapper không tự tạo I/O bất đồng bộ. Có thể thay bằng một giao diện đọc bất đồng bộ thực, hoặc gom mở/đọc vào helper đồng bộ rồi gọi `await asyncio.to_thread(helper)` từ endpoint. Chọn phương án thứ hai khi cần tái sử dụng bộ đọc nhỏ này: handle và thao tác đọc đều ở thread phụ, endpoint chỉ chờ kết quả. Dữ liệu nhỏ không bảo đảm lời gọi đồng bộ luôn trả nhanh, nên không bỏ qua ranh giới chỉ vì 3 KiB.
3. **Bài 3:** (a) đạt schema, `200`, `{"theme":"light"}`; (b) `SettingsFormatError`, `503`, `{"detail":"Cấu hình tạm thời không khả dụng"}`; (c) vượt `4096` byte, cùng trạng thái và JSON lỗi như (b); (d) `FileNotFoundError` thuộc `OSError`, cùng trạng thái và JSON lỗi. Ca (c) bị loại ngay sau đọc hữu hạn và trước giải mã/phân tích. Không trả đường dẫn vì phía dùng chỉ cần biết cấu hình chưa dùng được, không cần chi tiết triển khai nội bộ.
4. **Bài 4:** endpoint `300 ms`; đợi thread `40 ms`; thao tác `250 ms`; `U` trễ `2 ms`. Bản duyệt: (i) stack ở `T-bg` và `U` gần hạn không ủng hộ chẩn đoán thao tác đọc giữ loop trong đoạn quan sát; (ii) `40 ms` là thời gian đợi trước khi thread bắt đầu, không gộp vào `250 ms` thực hiện; (iii) người chờ rời ở `200` không dừng công việc đang chạy tới `400`, nên không coi vị trí trống phía người chờ là năng lực thread đã được giải phóng; (iv) một ca chưa chứng minh năng lực toàn dịch vụ hay không có khoảng giữ loop nào khác. Chỉ ghi phần chưa biết, không suy ra số thread cần tăng hoặc hiệu quả phát hành.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Chỉ dùng hồ sơ tổng hợp ở mục 3, không thực thi mã:

1. Tính thời gian endpoint, thời gian span đọc và độ trễ của `B`, `C`, `D`. Vì sao tổng độ trễ của `B` và `C` không phải thời gian loop bị giữ?
2. Chỉ ra cạnh trong đường gọi cần refactor. Nếu đổi `read_display_settings_sync` thành `async def` nhưng giữ thao tác đọc bên trong, điều gì chưa được giải quyết?
3. Hai mẫu stack có đủ để quy lỗi cho thiết bị lưu trữ không? Thêm loại bằng chứng nào sẽ giúp phân biệt chờ I/O với process thiếu CPU?
4. Giả sử một hồ sơ khác cho thấy endpoint vẫn mất gần `290 ms`, nhưng `B` và `C` chỉ trễ `2 ms`. Có được kết luận việc sửa thất bại chỉ vì endpoint chưa nhanh hơn không?
5. Nếu cả endpoint chỉ dùng mã đồng bộ, vì sao khai báo endpoint `def` có ý nghĩa khác việc tự gọi một helper `def` trong endpoint `async def` của FastAPI?
6. Nêu hai việc cần giải quyết trước khi dùng đoạn thay thế với một client cơ sở dữ liệu dùng chung.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Endpoint `288 ms`, span đọc `280 ms`; độ trễ lần lượt `272`, `193`, `2 ms`. `B` và `C` cùng chờ qua một phần khoảng thời gian, nên cộng chúng sẽ đếm lặp.
2. Cạnh endpoint → hàm đọc tại B là ranh giới trực tiếp. Wrapper mới vẫn chưa chuyển thao tác sang nơi thực thi khác và chưa tạo điểm chờ I/O bất đồng bộ thực.
3. Chưa đủ. Cần đối chiếu các khoảng CPU/được lập lịch của process và hồ sơ I/O liên quan, trong cùng phạm vi. Không tự gán nguyên nhân vật lý cho tệp từ một stack.
4. Không. Mục tiêu của thay đổi là khả năng tiếp tục của tác vụ độc lập; thời gian thao tác nghiệp vụ có thể gần như giữ nguyên hoặc tăng nhẹ do điều phối thread. Vẫn phải đánh giá cả hai mục tiêu, không đổi tên một mục tiêu thành mục tiêu khác.
5. Framework quyết định cách gọi endpoint `def`; còn helper tự gọi trực tiếp thì chạy theo luồng gọi hiện tại. Chỉ nhìn cách khai báo helper sẽ bỏ qua khác biệt này.
6. Kiểm tra tính an toàn/giới hạn thread của client và quyền sở hữu session/transaction; đồng thời xác định giới hạn công việc, timeout và đóng tài nguyên. Không chuyển client sang thread mà chưa kiểm tra hợp đồng của nó.

</details>

### Bảng sau sửa chỉ là giả định để diễn giải

Bảng này không phải benchmark hay kết quả kiểm thử đã chạy. Giả sử thao tác đọc được giao lúc `105 ms`, thread bắt đầu lúc `108 ms`, kết thúc lúc `388 ms`, endpoint kết thúc lúc `392 ms`:

| Đại lượng trong cùng ca | Trước sửa tổng hợp | Sau sửa giả định |
|---|---:|---:|
| Thời gian endpoint từ 102 ms | 288 ms | 290 ms |
| Thời gian thao tác đọc thực hiện | 280 ms | 280 ms |
| Đợi trước khi thread bắt đầu | Không áp dụng | 3 ms |
| Độ trễ `B` với hạn 120 ms | 272 ms | 2 ms, tiếp tục lúc 122 ms |
| Độ trễ `C` với hạn 200 ms | 193 ms | 2 ms, tiếp tục lúc 202 ms |
| Độ trễ `D` với hạn 400 ms | 2 ms | 2 ms, tiếp tục lúc 402 ms |

Cách đọc đúng: khả năng tiếp tục của `B`, `C` được cải thiện trong giả định; thời gian đọc vẫn như cũ. Không suy ra p95, p99, thông lượng hoặc năng lực phục vụ từ vài mốc tổng hợp.

## 7. Hoàn tất chẩn đoán và chuẩn bị thay đổi có thể bảo trì

Một bản ghi kết luận hữu ích cần tách **đã biết**, **suy luận** và **chưa xác minh**:

> Trong hồ sơ tổng hợp của `w1/L1`, tác vụ `B` và `C` trễ trong span đọc đồng bộ 280 ms. Mẫu stack đặt thread event loop ở đường đọc tệp; mã endpoint gọi trực tiếp helper tại B. Bằng chứng ủng hộ lời gọi đồng bộ giữ loop. Đề xuất đưa ranh giới I/O ra thread hoặc thay đổi cách cung cấp snapshot. Chưa xác định nguyên nhân độ trễ của hệ thống tệp và chưa có kết quả đo sau sửa.

Trước khi đưa một thay đổi tương tự vào chu trình kiểm thử và đóng gói ứng dụng, bản duyệt nên trả lời được:

## Checklist nghiệm thu

- [ ] Bản duyệt chỉ rõ dòng gọi và toàn bộ phần đồng bộ cần tách, kể cả thao tác ẩn sau wrapper; đối chiếu được với phiên bản mã đang xét.
- [ ] Hướng sửa ghi rõ công việc là I/O hay CPU và vì sao phù hợp framework/loop thực dùng, không chỉ dựa vào tên hàm.
- [ ] Có bảng đầu ra thành công và nhánh lỗi đọc/schema, bảo toàn dữ liệu và hợp đồng trả về đã chọn; không trả cấu hình lỗi như thành công.
- [ ] Tài nguyên có nơi tạo, sử dụng và đóng xác định; công việc còn chạy sau khi người chờ bị hủy không bị bỏ khỏi bản duyệt vòng đời.
- [ ] Hợp đồng nêu giới hạn đầu vào trước phân tích, số công việc, hàng đợi và thời gian chờ; phân biệt phần đã có trong mã với phần còn phải thiết kế.
- [ ] Kế hoạch kiểm tra hồi quy sau này tách tính đúng đắn nghiệp vụ khỏi khả năng tiếp tục của tác vụ độc lập; không ghi kế hoạch thành kết quả đã chạy.
- [ ] Kế hoạch phát hành sau này giữ các chiều quan sát worker/loop và có điều kiện quay về phiên bản trước nếu lỗi dữ liệu hoặc hàng đợi xấu đi.
- [ ] Mọi phép trừ timeline dùng cùng đơn vị và miền đồng hồ; các độ trễ chồng lấp không được cộng thành thời gian giữ loop.
- [ ] Stack dùng để quy trách nhiệm đã được gắn đúng thread event loop; stack thread phụ và span chờ thread được diễn giải riêng.
- [ ] Kết luận tách đã biết, suy luận và chưa xác minh; toàn bộ số trước/sau trong bài vẫn được ghi là tổng hợp hoặc giả định, không có tuyên bố đã chạy dịch vụ hay tạo tải.

Ở bài này, các bước xác minh chỉ là đọc mã và phân tích bộ dữ kiện tĩnh. Không có kiểm thử endpoint, phép đo hiệu năng hay xác nhận triển khai nào đã được thực hiện. Khi cần xác minh trong dự án thực, đó là công việc riêng trong phạm vi được phép, với tiêu chí chấp nhận và môi trường phù hợp; không biến chẩn đoán thành việc tạo thêm lưu lượng ngoài yêu cầu.

Điểm cốt lõi là **chứng minh ranh giới thực thi**: tác vụ nào bị trễ, trên loop nào, trong khoảng nào, và đường gọi nào giữ thread đó. Từ ranh giới đã được chứng minh mới chọn refactor, rồi đánh giá riêng tính đúng đắn, khả năng đáp ứng và vòng đời tài nguyên.

## Tài liệu tham khảo

1. [Python 3.12 — Developing with asyncio](https://docs.python.org/3.12/library/asyncio-dev.html#concurrency-and-multithreading): Tra nguyên tắc không gọi trực tiếp công việc chặn trên thread event loop và cách phân biệt chờ I/O với công việc cần đưa ra nơi khác.
2. [Python 3.12 — Coroutines and Tasks, running in threads](https://docs.python.org/3.12/library/asyncio-task.html#running-in-threads): Tra hợp đồng `asyncio.to_thread()`, phạm vi công việc I/O và giới hạn liên quan đến GIL; đối chiếu ranh giới refactor trong bài.
3. [Python 3.12 — Event Loop, scheduling delayed callbacks](https://docs.python.org/3.12/library/asyncio-eventloop.html#scheduling-delayed-callbacks): Tra `loop.time()` và miền đồng hồ đơn điệu khi diễn giải hạn hẹn của tác vụ.
4. [FastAPI — Concurrency and async/await, technical details](https://fastapi.tiangolo.com/async/#very-technical-details): Tra khác biệt giữa endpoint/dependency `def` do framework điều phối và helper `def` do ứng dụng tự gọi trực tiếp.
5. [Starlette — Thread Pool](https://starlette.dev/threadpool/): Tra cơ chế `anyio.to_thread.run_sync` và giới hạn năng lực dùng chung; tránh mặc định mọi adapter thread có cùng chính sách.
6. [Python 3.12 — concurrent.futures, Future.cancel()](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Future.cancel): Tra vì sao việc hủy chờ không bảo đảm dừng một công việc thread đã bắt đầu.
