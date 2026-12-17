# Event loop, coroutine, task và phối hợp bằng await

> **Trọng tâm bài học:** Phân biệt event loop, coroutine và task để xác định công việc nào đã được lên lịch và công việc nào mới chỉ được mô tả. **Nguyên tắc cốt lõi:** Chỉ chồng lấp các nhánh độc lập, không chặn event loop và luôn có bên chịu trách nhiệm chờ kết quả, xử lý lỗi hoặc xác nhận hủy task.

## Mục tiêu học tập

- Phân biệt coroutine function, coroutine object, task và kết quả nhận qua `await`.
- Giải thích khi nào `await` tạm dừng task và khi nào hai thao tác vẫn chạy tuần tự.
- Phối hợp các nhánh độc lập bằng `TaskGroup`, đồng thời chọn đúng giữa `await`, `create_task()` và `gather()`.
- Xử lý ngoại lệ, timeout và hủy task mà không bỏ quên việc dọn dẹp.
- Kiểm chứng giới hạn đồng thời, thứ tự kết quả và vòng đời task bằng ví dụ hữu hạn, ngoại tuyến.

## 1. Đồng thời không đồng nghĩa với song song

Một ứng dụng Python có thể phải chờ nhiều việc: cơ sở dữ liệu trả kết quả, dữ liệu đến từ kết nối, một hàng đợi có phần tử mới hoặc một tác vụ nền hoàn tất. Nếu các lần chờ độc lập được bố trí hợp lý, ứng dụng có thể phục vụ công việc khác thay vì đứng yên trong lúc chờ.

`asyncio` cung cấp mô hình bất đồng bộ dựa trên event loop. Để sử dụng đúng, cần phân biệt bốn khái niệm: **event loop điều phối**, **coroutine mô tả công việc có thể tạm dừng**, **task quản lý việc thực thi coroutine**, còn **`await` biểu đạt quan hệ chờ kết quả**. Việc thêm `async` và `await` không tự biến mọi lời gọi thành công việc chạy đồng thời.

Bài học tập trung vào cơ chế và cách phối hợp các công việc trong một ứng dụng Python. Các ví dụ đều hữu hạn, chạy ngoại tuyến và dùng `asyncio.sleep()` để mô phỏng thời gian chờ; chúng không tạo kết nối mạng, không cần cơ sở dữ liệu hay máy chủ thật. Những ví dụ dùng `TaskGroup` và `asyncio.timeout()` yêu cầu Python 3.11 trở lên.

Giả sử một yêu cầu cần đọc hồ sơ người dùng và cấu hình hiển thị. Nếu hai lần đọc không phụ thuộc nhau, có thể bắt đầu cả hai rồi chờ chúng hoàn tất. Trong lúc lần đọc thứ nhất đang chờ dữ liệu, event loop có thể cho công việc thứ hai tiến triển.

Đây là **đồng thời**: nhiều công việc còn đang dang dở và có thể xen kẽ tiến triển. Nó không nhất thiết là **song song**: nhiều phép tính thực sự thực thi cùng một thời điểm trên nhiều lõi CPU.

Trong cách dùng `asyncio` thông thường, một event loop chạy trong một luồng. Tại một thời điểm, chỉ một task thực thi mã Python trên luồng đó. Khi task hiện tại tạm dừng, event loop mới có cơ hội chạy task khác hoặc xử lý sự kiện đã sẵn sàng.

Vì vậy:

- Chờ I/O bằng thư viện hỗ trợ bất đồng bộ là tình huống phù hợp với mô hình này.
- Một vòng lặp tính toán dài vẫn có thể làm mọi task khác chậm lại.
- Một hàm đồng bộ chặn luồng không trở thành không chặn chỉ vì được gọi bên trong `async def`.
- Các bước có quan hệ phụ thuộc vẫn phải chờ đúng thứ tự. Không thể ghi kết quả tổng hợp trước khi có đủ dữ liệu đầu vào.

Trong dịch vụ ASGI, một yêu cầu chặn event loop còn ảnh hưởng đến yêu cầu khác dùng chung loop. Với ứng dụng WSGI đồng bộ, việc có một hàm `async def` trong mã nguồn không đồng nghĩa máy chủ sẽ tự điều phối nó như một dịch vụ ASGI. Cần xác định thành phần nào thực sự chạy và sở hữu event loop.

## 2. Bốn khái niệm và vai trò của chúng

| Khái niệm | Vai trò | Điều cần tránh nhầm |
| --- | --- | --- |
| Event loop | Điều phối callback, theo dõi các thao tác chờ và cho task sẵn sàng tiếp tục | Không phải một luồng mới cho mỗi coroutine |
| Coroutine function | Hàm khai báo bằng `async def` | Gọi hàm chưa có nghĩa thân hàm đã chạy |
| Coroutine object | Đối tượng được tạo khi gọi coroutine function | Cần được chờ hoặc đưa vào task; không phải kết quả cuối cùng |
| Task | Đối tượng lên lịch và theo dõi việc chạy một coroutine | Có vòng đời, kết quả, ngoại lệ và khả năng yêu cầu hủy |
| `await` | Chờ một đối tượng awaitable hoàn tất và lấy kết quả hoặc nhận ngoại lệ | Không tự tạo task mới cho mọi coroutine được chờ |

Một **awaitable** là đối tượng có thể dùng sau `await`. Trong `asyncio`, các nhóm thường gặp là coroutine, task và future. `Future` biểu diễn một kết quả sẽ có trong tương lai, thường xuất hiện ở tầng tích hợp callback hoặc thư viện. Khi viết mã ứng dụng, thường dùng coroutine và task thay vì tự tạo future.

Luồng quan hệ cơ bản:

```mermaid
flowchart TD
    A["Coroutine function (async def)"] --> B["Gọi hàm tạo coroutine object"]
    B --> C{"Cách giao việc"}
    C -->|"await trực tiếp"| D["Task hiện tại chạy coroutine tới await"]
    C -->|"create_task"| E["Task mới được lên lịch"]
    E --> F["Event loop chạy task sẵn sàng tới await"]
    D --> G{"Awaitable đã hoàn tất?"}
    F --> G
    G -->|"Chưa"| H["Task tạm dừng, loop xử lý việc khác"]
    H -->|"Điều kiện chờ sẵn sàng"| F
    G -->|"Rồi"| I["Nhận kết quả hoặc ngoại lệ"]
```

Việc `await` trực tiếp một coroutine làm coroutine đó thực thi trong ngữ cảnh task hiện tại. Nếu muốn hai nhánh công việc có thể tiến triển độc lập, phải dùng cơ chế lên lịch như `create_task()`, `TaskGroup` hoặc một API phối hợp có thực hiện việc lên lịch.

## 3. Từ coroutine object đến thực thi

### 3.1. Gọi `async def` không giống gọi hàm thường

```python
import asyncio


async def build_message(name: str) -> str:
    await asyncio.sleep(0.02)
    return f"Xin chào {name}"


async def main() -> None:
    message = await build_message("An")
    print(message)


if __name__ == "__main__":
    asyncio.run(main())
```

`build_message("An")` tạo coroutine object. Biểu thức `await` đưa việc thực thi coroutine vào luồng công việc hiện tại và trả lại chuỗi sau khi nó hoàn tất. Trong thời gian `asyncio.sleep()` đang chờ, loop có thể xử lý công việc khác.

`asyncio.run(main())` là điểm vào phù hợp cho chương trình dòng lệnh thông thường: nó tạo và quản lý loop, chạy coroutine chính rồi dọn dẹp trước khi trả quyền điều khiển cho mã đồng bộ bên ngoài.

Đoạn sau không in lời chào và không thực hiện trọn vẹn công việc mong muốn:

```python
# Ví dụ lỗi: coroutine được tạo nhưng không được chờ hoặc lên lịch.
# build_message("An")
```

Nếu một coroutine object bị bỏ quên, Python thường phát cảnh báo rằng coroutine chưa từng được chờ. Cách sửa không phải tắt cảnh báo mà là xác định ai chịu trách nhiệm thực thi nó.

Một coroutine object cũng không phải công thức có thể chờ lại tùy ý. Sau khi đã được thực thi xong, không tái sử dụng chính coroutine object đó để chạy lần nữa. Muốn một lần thực thi mới, gọi coroutine function để tạo đối tượng mới. Một task đã hoàn tất thì có thể được nhiều bên chờ để đọc lại cùng kết quả hoặc nhận cùng ngoại lệ; điều đó không chạy lại coroutine của task.

### 3.2. `await` có thể tạm dừng, không bắt buộc luôn nhường lượt

Khi task gặp `await`, nó làm việc với awaitable đang được chờ:

1. Nếu awaitable chưa thể hoàn tất, task tạm dừng và trả quyền điều khiển về loop.
2. Loop chọn công việc đã sẵn sàng khác, hoặc chờ sự kiện cần thiết.
3. Khi điều kiện chờ được thỏa mãn, task trở lại trạng thái có thể tiếp tục.
4. Khi được điều phối tiếp, biểu thức `await` trả kết quả hoặc phát sinh ngoại lệ.

Không nên diễn giải thành “cứ có một chữ `await` là task khác chắc chắn đã chạy”. Awaitable có thể hoàn tất ngay, chẳng hạn một task đã xong hoặc một coroutine không cần tạm dừng.

```python
async def immediate_value() -> int:
    return 42


async def use_value() -> int:
    value = await immediate_value()
    return value + 1
```

`await immediate_value()` không tạo ra công việc nền và không cung cấp một khoảng chờ I/O. Ngược lại, `await asyncio.sleep(0)` là cách chủ động nhường cơ hội thực thi cho các công việc khác. Nó không phải phương pháp tăng tốc tính toán CPU hay thay thế thiết kế giới hạn tải.

## 4. Chờ tuần tự và lên lịch đồng thời

### 4.1. Hai `await` liên tiếp vẫn có thể hoàn toàn tuần tự

```python
import asyncio


async def read_part(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"dữ liệu:{name}"


async def main() -> None:
    profile = await read_part("hồ sơ", 0.03)
    preferences = await read_part("tùy chọn", 0.02)
    print(profile, preferences)


if __name__ == "__main__":
    asyncio.run(main())
```

Lần gọi thứ hai chỉ bắt đầu sau khi lần thứ nhất trả kết quả. Hai khoảng chờ không chồng lấp. Bản thân `main()` vẫn là bất đồng bộ và có thể nhường loop cho task khác, nhưng hai thao tác **bên trong nó** đang được phối hợp tuần tự.

Khi bước sau cần kết quả của bước trước, đây chính là cách viết đúng:

```python
# Sơ đồ mã, không phải ví dụ độc lập để chạy:
# user_id = await find_user_id()
# profile = await load_profile(user_id)
```

Không nên thay mọi chuỗi `await` bằng chạy đồng thời. Hãy tìm các nhánh thực sự độc lập trước.

### 4.2. Tạo cả hai task trước khi chờ

```python
import asyncio


async def read_part(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"dữ liệu:{name}"


async def main() -> None:
    profile_task = asyncio.create_task(
        read_part("hồ sơ", 0.03), name="read-profile"
    )
    preferences_task = asyncio.create_task(
        read_part("tùy chọn", 0.02), name="read-preferences"
    )

    profile = await profile_task
    preferences = await preferences_task
    print(profile, preferences)


if __name__ == "__main__":
    asyncio.run(main())
```

Hai coroutine đã được lên lịch trước khi `main()` chờ kết quả đầu tiên. Vì thế, trong lúc task hồ sơ đang chờ, task tùy chọn cũng có thể tiến triển.

Việc chờ `profile_task` trước không bắt `preferences_task` phải đợi đến lượt mới được chạy. **Thứ tự lấy kết quả không đồng nhất với thứ tự hoàn tất.** Đầu ra ở đây vẫn được in theo vị trí `profile`, `preferences` do mã quy định.

```text
Tuần tự:    [chờ hồ sơ       ][chờ tùy chọn]
Đồng thời:  [chờ hồ sơ       ]
            [chờ tùy chọn]
                              -> dùng đủ hai kết quả
```

Nếu phần lớn thời gian là chờ, thời gian của hai công việc đồng thời thường gần khoảng chờ dài hơn, cộng chi phí điều phối, thay vì tổng hai khoảng chờ. Đây chỉ là mô hình giải thích, không phải cam kết thời gian thực. Ví dụ dùng độ trễ nhỏ không phải phép đo hiệu năng ứng dụng.

Ví dụ `create_task()` trên minh họa cơ chế khi cả hai công việc thành công. Nếu một công việc thất bại, cần có chính sách xử lý task còn lại. Phần tiếp theo dùng `TaskGroup` để ràng buộc vòng đời các công việc cùng một nhóm.

## 5. Ví dụ hoàn chỉnh: tổng hợp số bản ghi bằng `TaskGroup`

Một tác vụ ứng dụng thường cần nhiều kết quả để tạo thành một kết quả chung. `TaskGroup` giúp biểu đạt rõ phạm vi sở hữu: các task được tạo trong nhóm phải được giải quyết trước khi thoát khỏi khối.

Một lệnh báo cáo cần số bản ghi từ ba nguồn mô phỏng: cửa hàng A có `12`, B có `8`, C có `5`; độ trễ lần lượt là `0.03`, `0.01`, `0.02` giây. Các nguồn độc lập, nhưng báo cáo chỉ hợp lệ khi đủ cả ba. Sản phẩm là hàm trả các dòng theo thứ tự A–B–C và tổng `25`, cùng điểm vào CLI in tổng đó; số đếm âm phải làm báo cáo thất bại thay vì xuất dữ liệu thiếu.

```python
import asyncio


async def count_records(source: str, delay: float, count: int) -> dict[str, object]:
    if count < 0:
        raise ValueError(f"{source}: số bản ghi phải không âm")
    await asyncio.sleep(delay)
    return {"source": source, "count": count}


async def build_summary() -> dict[str, object]:
    async with asyncio.TaskGroup() as group:
        first = group.create_task(
            count_records("cửa hàng A", 0.03, 12), name="count-a"
        )
        second = group.create_task(
            count_records("cửa hàng B", 0.01, 8), name="count-b"
        )
        third = group.create_task(
            count_records("cửa hàng C", 0.02, 5), name="count-c"
        )

    rows = [first.result(), second.result(), third.result()]
    total = sum(int(row["count"]) for row in rows)
    return {"rows": rows, "total": total}


async def main() -> None:
    try:
        summary = await build_summary()
    except* ValueError:
        print("không xuất báo cáo: dữ liệu nguồn không hợp lệ")
    else:
        print(summary["total"])


if __name__ == "__main__":
    asyncio.run(main())
```

Kết quả tổng là `25`. Thứ tự các dòng được giữ theo danh sách task mà ứng dụng tự chọn, không dựa trên độ trễ hoàn tất. Ba nguồn là tên giả lập; không có yêu cầu gửi dữ liệu tới dịch vụ bên ngoài.

**Phân tích thiết kế:**

- Tạo cả ba nhánh bằng `group.create_task()` trước khi chờ vì chúng không phụ thuộc dữ liệu của nhau; chờ ngay từng nguồn sẽ làm mất khả năng chồng lấp các khoảng chờ.
- Chọn `TaskGroup` vì báo cáo cần đủ ba nguồn, không chấp nhận tổng thành công một phần. Danh sách `rows` lấy task theo A–B–C để thứ tự đầu ra ổn định, không phụ thuộc nguồn nào xong trước.
- Phạm vi `async with` buộc task cha chờ các task con kết thúc, nhờ đó không trả báo cáo trong khi nhánh con còn dang dở.
- Chỉ khi thoát khối bình thường mới đọc `.result()` như trên. Gọi `.result()` trên task chưa xong gây `InvalidStateError`; nó không tự chờ như `await`.
- Nếu một task phát sinh ngoại lệ khác `CancelledError`, nhóm yêu cầu hủy các task còn lại và chờ chúng kết thúc trước khi báo lỗi ra ngoài.
- Các ngoại lệ thông thường từ nhiều nhánh có thể được đưa ra dưới dạng `ExceptionGroup`. Chúng không nhất thiết xuất hiện như một ngoại lệ đơn lẻ của task đầu tiên được tạo.

**Nhánh ngoại lệ và biên:** Đổi số đếm của cửa hàng C từ `5` thành `-5` để đi vào nhánh dữ liệu lỗi: `ValueError` làm nhóm hủy các nhánh chưa xong, chờ chúng kết thúc rồi chuyển lỗi nhóm ra ngoài. `except* ValueError` xử lý các lỗi tương ứng trong nhóm, chỉ in thông báo không xuất báo cáo; không đọc `.result()` hoặc công bố tổng thiếu. Số đếm `0` vẫn hợp lệ vì có nguồn chưa có bản ghi.

Đây là cách tổ chức có cấu trúc: một phạm vi công việc sở hữu các nhánh con, và không giả định nhánh con vẫn sống âm thầm sau khi phạm vi cha kết thúc.

Không dùng `.result()` trong nhánh lỗi với giả định mọi task đã thành công. Một task có thể đã lỗi hoặc bị hủy. Ở tầng gọi, hãy quyết định rõ “thiếu một nguồn thì toàn bộ kết quả thất bại” hay “có thể trả một phần dữ liệu”. Hai chính sách đó dẫn tới cách xử lý lỗi khác nhau.

## 6. Chọn giữa `await`, `create_task()`, `TaskGroup` và `gather()`

| Nhu cầu | Công cụ thường phù hợp | Lưu ý |
| --- | --- | --- |
| Bước B chỉ chạy sau kết quả A | `result = await operation()` | Không cần tạo task riêng chỉ để chờ ngay |
| Nhiều nhánh cùng thuộc một lần xử lý | `asyncio.TaskGroup()` | Quản lý vòng đời nhóm và hủy các nhánh còn lại khi có lỗi thông thường |
| Một công việc cần được bắt đầu và theo dõi riêng | `asyncio.create_task()` | Phải giữ tham chiếu, thu kết quả và quản lý kết thúc |
| Gom kết quả nhiều awaitable theo thứ tự đầu vào | `asyncio.gather()` | Cần hiểu chính sách lỗi, không coi nó giống `TaskGroup` |

Ví dụ `gather()` hữu hạn:

```python
import asyncio


async def double_after_wait(value: int) -> int:
    await asyncio.sleep(0.01)
    return value * 2


async def main() -> None:
    results = await asyncio.gather(
        double_after_wait(2),
        double_after_wait(3),
        double_after_wait(4),
    )
    print(results)  # [4, 6, 8]


if __name__ == "__main__":
    asyncio.run(main())
```

Khi nhận coroutine, `gather()` tự đưa chúng vào lịch thực thi. Danh sách kết quả đi theo thứ tự đầu vào, không theo thứ tự hoàn tất.

Khác biệt về lỗi cần nhớ:

- Với mặc định `return_exceptions=False`, ngoại lệ đầu tiên được phát hiện được truyền tới nơi đang chờ `gather()`. Các awaitable khác **không tự bị hủy chỉ vì lỗi đó**; chúng có thể tiếp tục chạy.
- Nếu chính `gather()` chưa hoàn tất bị hủy, yêu cầu hủy được truyền tới các công việc con chưa xong.
- Với `return_exceptions=True`, ngoại lệ được đưa vào danh sách kết quả. Người gọi phải kiểm tra từng phần tử thay vì coi tất cả là dữ liệu hợp lệ.
- Nếu một công việc con bị hủy, điều đó không có nghĩa đối tượng `gather()` tự bị đánh dấu là đã bị hủy. Không nên suy luận chính sách hủy nhóm chỉ từ tên hàm.

Với một nhóm công việc phải cùng thành công trong một yêu cầu, `TaskGroup` thường diễn đạt ý định rõ hơn. Với công việc cho phép thành công một phần, hãy thiết kế dạng kết quả và cách ghi nhận lỗi một cách có chủ đích, thay vì bật `return_exceptions=True` rồi bỏ qua lỗi.

## 7. Vòng đời task và trách nhiệm của bên tạo

Một mô hình trạng thái đơn giản:

```text
được tạo/lên lịch
       |
       v
   đang chờ chạy <---- điều kiện chờ đã sẵn sàng
       |                         ^
       v                         |
    đang chạy ---- await ------> chờ kết quả/sự kiện
       |
       +---- return -----------> hoàn tất có kết quả
       +---- raise ------------> hoàn tất có ngoại lệ
       +---- chấp nhận hủy ----> hoàn tất do bị hủy
```

Đây là sơ đồ tư duy, không phải danh sách đầy đủ các giá trị trạng thái nội bộ của API. Các phương thức công khai hữu ích gồm:

- `task.done()`: task đã kết thúc, dù thành công, lỗi hay bị hủy.
- `task.cancelled()`: task đã kết thúc do bị hủy.
- `task.result()`: lấy kết quả của task đã xong, hoặc phát sinh ngoại lệ của nó. Nếu bị hủy, phương thức này phát sinh `CancelledError`.
- `task.exception()`: kiểm tra ngoại lệ của task đã xong; cũng không phải thao tác chờ, và vẫn có thể phát sinh `CancelledError` nếu task đã bị hủy.
- `task.cancel()`: gửi yêu cầu hủy, không phải bảo đảm task đã kết thúc tại thời điểm lời gọi trả về.

Không nên dùng vòng lặp liên tục kiểm tra `done()` để chờ kết quả. `await task` đã làm đúng việc đó mà không chiếm loop bằng việc thăm dò bận.

Mã tạo task cần trả lời ba câu hỏi:

1. Ai giữ tham chiếu đến task trong suốt thời gian nó cần sống?
2. Ai nhận kết quả hoặc xử lý ngoại lệ?
3. Khi phạm vi cha kết thúc, task được chờ hoàn tất hay được hủy và chờ dọn dẹp?

`asyncio` chỉ giữ tham chiếu yếu tới task ở những chỗ nhất định; không dùng `create_task()` rồi quên nó như một bảo đảm chạy nền đáng tin cậy. Với công việc nằm trong một yêu cầu, ưu tiên nhóm có phạm vi rõ ràng. Với tác vụ sống cùng ứng dụng, dùng cơ chế khởi động, theo dõi lỗi và tắt ứng dụng do framework cung cấp hoặc tự quản lý rõ ràng.

Task trong bộ nhớ không phải hàng đợi bền vững. Nó không bảo đảm tiếp tục sau khi tiến trình dừng, máy chủ khởi động lại hoặc worker bị thay thế. Nếu công việc cần tồn tại qua các sự kiện đó, bài toán đã bao gồm lưu trạng thái và hệ thống tác vụ nền, không chỉ còn là `create_task()`.

## 8. Hủy và thời hạn chờ là một phần của phối hợp

### 8.1. Hủy có tính hợp tác

Yêu cầu hủy thường được chuyển thành `asyncio.CancelledError` tại một điểm mà coroutine có thể tiếp tục từ trạng thái tạm dừng. Nếu một task chạy vòng lặp CPU dài mà không nhường loop, task khác trên cùng loop không thể chạy để gọi `cancel()` ngay lập tức.

Dùng `finally` để dọn tài nguyên. Nếu bắt `CancelledError` để ghi nhận hoặc dọn thêm, thường phải phát sinh lại lỗi đó để cơ chế điều phối biết tác vụ đã bị hủy.

```python
import asyncio


async def make_report(started: asyncio.Event) -> str:
    try:
        started.set()
        await asyncio.sleep(0.05)
        return "báo cáo hoàn tất"
    finally:
        print("đã dọn trạng thái báo cáo tạm")


async def main() -> None:
    started = asyncio.Event()
    task = asyncio.create_task(make_report(started), name="make-report")
    await started.wait()

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("đã xác nhận hủy báo cáo")


if __name__ == "__main__":
    asyncio.run(main())
```

`Event` giúp ví dụ đợi đến khi coroutine đã vào phần công việc cần quản lý, thay vì đoán bằng một khoảng ngủ ở task cha. Sau `cancel()`, task cha vẫn `await task` để xác nhận task kết thúc và có cơ hội thực hiện `finally`.

`CancelledError` kế thừa `BaseException`, không phải `Exception`. Đừng dùng cách bắt lỗi quá rộng để vô tình nuốt tín hiệu hủy. Việc bỏ qua tín hiệu này có thể làm sai hành vi của `TaskGroup` hoặc cơ chế timeout.

### 8.2. Đặt giới hạn chờ ở đúng phạm vi

```python
import asyncio


async def slow_preview() -> str:
    await asyncio.sleep(0.05)
    return "xem trước"


async def main() -> None:
    try:
        async with asyncio.timeout(0.01):
            preview = await slow_preview()
    except TimeoutError:
        print("không có bản xem trước trong thời hạn")
    else:
        print(preview)


if __name__ == "__main__":
    asyncio.run(main())
```

Khối timeout giới hạn thời gian chờ của đoạn xử lý. Trong ví dụ này, nếu vượt thời hạn trong lúc chờ, coroutine được chờ nhận yêu cầu hủy; khi thoát khỏi context manager, tín hiệu hủy do timeout được chuyển thành `TimeoutError` để bắt ở **bên ngoài** khối.

Timeout không phải công tắc cưỡng chế dừng mọi tác dụng phụ. Một thao tác ghi có thể đã xảy ra trước lúc hết hạn; một lời gọi đồng bộ chặn loop có thể làm việc phát hiện timeout bị trễ. Nếu công việc đã được chuyển sang luồng bằng `asyncio.to_thread()`, hủy bên đang chờ cũng không tự dừng hàm đồng bộ đang chạy trong luồng đó.

Trong ứng dụng có ghi dữ liệu hoặc gửi yêu cầu ra ngoài, phải kết hợp timeout với thiết kế giao dịch, tính lặp lại an toàn và cơ chế xác định kết quả. Chỉ dùng timeout không đủ để khẳng định “thao tác chắc chắn chưa diễn ra”.

## 9. Những thứ làm event loop bị chặn

### 9.1. Hàm đồng bộ vẫn là hàm đồng bộ

Các công việc sau có thể giữ luồng của loop quá lâu:

- `time.sleep()`.
- Truy cập tệp hoặc cơ sở dữ liệu qua API đồng bộ có thời gian chờ đáng kể.
- Gọi HTTP bằng thư viện đồng bộ.
- Tính toán CPU dài, dù không có I/O.

Đổi `time.sleep()` thành `await asyncio.sleep()` phù hợp khi mục đích là trì hoãn mà không chặn. Nó không làm các lệnh I/O đồng bộ khác tự trở thành bất đồng bộ.

Khi tích hợp mã đồng bộ phục vụ I/O, có thể dùng `asyncio.to_thread()` để chuyển lời gọi đó ra khỏi luồng event loop. Ví dụ ngoại tuyến:

```python
import asyncio
import time


def legacy_lookup(code: str) -> str:
    time.sleep(0.02)  # mô phỏng một API đồng bộ đang chờ I/O
    return f"mặt hàng:{code}"


async def main() -> None:
    value = await asyncio.to_thread(legacy_lookup, "A01")
    print(value)


if __name__ == "__main__":
    asyncio.run(main())
```

Hàm đồng bộ được gọi trong một worker thread; loop có thể tiếp tục phục vụ công việc khác. Cần truyền **hàm và đối số**, không gọi hàm trước rồi truyền kết quả. `await asyncio.to_thread(legacy_lookup("A01"))` là sai: lời gọi đồng bộ đã chặn loop trước khi `to_thread()` được sử dụng, và kết quả trả về cũng không phải hàm cần chạy.

Không chuyển tùy tiện đối tượng không an toàn luồng sang worker thread. Ví dụ, kết nối cơ sở dữ liệu có thể có ràng buộc về luồng sử dụng. Đồng thời cũng cần giới hạn số công việc, thời gian chờ và vòng đời tài nguyên.

### 9.2. Async không tự giải quyết công việc CPU

`async def` chứa một triệu phép tính liên tiếp mà không có điểm tạm dừng vẫn giữ loop trong khoảng tính đó. Chèn `await asyncio.sleep(0)` định kỳ có thể cải thiện khả năng đáp ứng khi thiết kế thuật toán cho phép chia nhỏ, nhưng không tạo thêm năng lực xử lý CPU.

Với tính toán nặng, cần cân nhắc tối ưu thuật toán, mã thư viện giải phóng GIL, hoặc tách sang tiến trình/dịch vụ xử lý thích hợp. Không giả định `to_thread()` sẽ tăng tốc mọi mã Python thuần tính toán CPU. Quyết định phụ thuộc vào công việc thực tế và cách thư viện thực thi.

## 10. Giới hạn đồng thời và dữ liệu dùng chung

### 10.1. Không tạo nhiều công việc hơn khả năng phục vụ

Mô hình bất đồng bộ làm cho việc khởi tạo nhiều công việc trở nên dễ dàng, nhưng cơ sở dữ liệu, bộ nhớ và dịch vụ phụ thuộc vẫn có giới hạn. Ví dụ dưới đây xử lý đúng năm mã và chỉ cho tối đa hai công việc vào vùng chờ mô phỏng cùng lúc:

```python
import asyncio


async def fetch_local_value(code: int, limit: asyncio.Semaphore) -> int:
    async with limit:
        await asyncio.sleep(0.01)
        return code * 10


async def main() -> None:
    limit = asyncio.Semaphore(2)
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_local_value(code, limit))
            for code in range(1, 6)
        ]

    values = [task.result() for task in tasks]
    print(values)  # [10, 20, 30, 40, 50]


if __name__ == "__main__":
    asyncio.run(main())
```

Semaphore giới hạn số task đang ở trong vùng được bảo vệ, không giới hạn tổng số task đã tạo. Ví dụ chỉ có năm task nên số lượng đã hữu hạn. Với đầu vào rất lớn hoặc một luồng dữ liệu liên tục, tạo sẵn task cho mọi phần tử rồi bắt chúng chờ semaphore vẫn có thể tiêu tốn nhiều bộ nhớ. Khi đó cần hàng đợi có giới hạn và một số worker cố định để tạo áp lực ngược về bên sản xuất dữ liệu.

### 10.2. Một luồng vẫn có thể có lỗi xen kẽ

Không có hai task cùng thực thi mã Python trên một loop tại cùng thời điểm, nhưng một thao tác nghiệp vụ nhiều bước vẫn có thể bị task khác chen vào khi gặp điểm tạm dừng:

```python
# Ví dụ mô tả một cập nhật không an toàn khi có nhiều task cùng sửa.
async def unsafe_increment(state: dict[str, int]) -> None:
    old_value = state["count"]
    await asyncio.sleep(0)
    state["count"] = old_value + 1
```

Hai task có thể cùng đọc một giá trị cũ, cùng nhường lượt, rồi cùng ghi cùng một giá trị mới. Một lần tăng bị mất mặc dù không có đa luồng.

Có thể tránh bằng cách không chia sẻ trạng thái ghi, gom kết quả rồi cập nhật ở một nơi, hoặc dùng `asyncio.Lock` cho vùng cần bảo vệ:

```python
import asyncio


async def safe_increment(
    state: dict[str, int], lock: asyncio.Lock
) -> None:
    async with lock:
        old_value = state["count"]
        await asyncio.sleep(0)  # chỉ để minh họa vùng nhiều bước
        state["count"] = old_value + 1


async def main() -> None:
    state = {"count": 0}
    lock = asyncio.Lock()
    async with asyncio.TaskGroup() as group:
        for _ in range(5):
            group.create_task(safe_increment(state, lock))
    print(state["count"])  # 5


if __name__ == "__main__":
    asyncio.run(main())
```

Trong thực tế, giữ vùng khóa ngắn và tránh chờ không cần thiết trong đó. `asyncio.Lock` điều phối các task dùng cùng loop; nó không phải khóa liên tiến trình, không bảo vệ được dữ liệu trước các worker máy chủ khác và không thay thế giao dịch cơ sở dữ liệu.

## 11. Đặt ranh giới event loop trong ứng dụng

### Công cụ dòng lệnh

Tổ chức phần xử lý bất đồng bộ dưới `async def main()`, rồi gọi `asyncio.run(main())` ở điểm vào đồng bộ. Giữ việc cấu hình, xử lý tham số và trả mã thoát rõ ràng. Thường chỉ cần một lần chạy loop cho toàn bộ vòng đời lệnh, thay vì mở rồi đóng loop cho từng thao tác nhỏ.

### Dịch vụ web và môi trường đã có loop

Một máy chủ ASGI thường quản lý loop và gọi coroutine của ứng dụng. Trong một endpoint bất đồng bộ, dùng `await` hoặc nhóm task phù hợp; không gọi `asyncio.run()` lồng bên trong loop đang chạy trên cùng luồng.

Một số notebook hoặc môi trường tương tác đã hỗ trợ `await` ở cấp cao nhất. Nếu gặp `RuntimeError: asyncio.run() cannot be called from a running event loop`, hãy kiểm tra ai đang sở hữu loop thay vì thêm vòng lặp mới một cách máy móc. Trong môi trường có hỗ trợ đó, gọi `await main()` thay cho điểm vào dành cho script.

Tài nguyên gắn với loop, như client bất đồng bộ hoặc một số primitive đồng bộ hóa, nên được tạo, sử dụng và đóng trong vòng đời phù hợp của ứng dụng. Đừng dùng lại chúng qua nhiều lần `asyncio.run()` độc lập nếu thư viện không hỗ trợ việc đó.

### Tác vụ nền của ứng dụng

Một task khởi tạo từ request có thể sống lâu hơn request, nhưng ai sẽ xử lý lỗi của nó, giữ tài nguyên và dừng nó khi ứng dụng tắt? Nếu không có câu trả lời, đó là công việc bị bỏ rơi chứ chưa phải một thiết kế nền hoàn chỉnh.

Với các công việc hữu hạn gắn với kết quả request, chờ chúng trong phạm vi có cấu trúc. Với công việc sống cùng ứng dụng, gắn chúng vào vòng đời khởi động/tắt và có giám sát. Với công việc cần lưu bền và thử lại sau khi tiến trình chết, chuyển sang cơ chế hàng đợi phù hợp thay vì dựa vào task trong bộ nhớ.

## 12. Chẩn đoán và kiểm thử không dựa vào may rủi thời gian

Có thể bật chế độ debug ở điểm vào script bằng `asyncio.run(main(), debug=True)` khi phát triển. Đặt tên task giúp gắn lỗi với công việc cụ thể. Tuy nhiên, log hoặc công cụ debug chỉ hỗ trợ quan sát; chúng không thay thế việc sở hữu và chờ task đúng cách.

Khi kiểm thử, ưu tiên xác nhận kết quả, sự truyền lỗi và dọn dẹp hơn là khẳng định “phải xong trong đúng 20 mili giây”. Máy CI có thể bận, nên những phép so thời gian quá chặt dễ gây kiểm thử chập chờn. Dùng `Event` hoặc primitive phù hợp khi cần kiểm soát trình tự giữa các task.

Ví dụ kiểm thử ngoại tuyến bằng thư viện chuẩn:

```python
import asyncio
import unittest


async def calculate(value: int) -> int:
    await asyncio.sleep(0)
    if value < 0:
        raise ValueError("value phải không âm")
    return value * 2


class CalculateTests(unittest.IsolatedAsyncioTestCase):
    async def test_collects_results_in_input_order(self) -> None:
        results = await asyncio.gather(calculate(3), calculate(1))
        self.assertEqual(results, [6, 2])

    async def test_propagates_error(self) -> None:
        with self.assertRaises(ValueError):
            await calculate(-1)

    async def test_cancellation_runs_cleanup(self) -> None:
        started = asyncio.Event()
        cleaned = asyncio.Event()
        release = asyncio.Event()

        async def operation() -> None:
            try:
                started.set()
                await release.wait()
            finally:
                cleaned.set()

        task = asyncio.create_task(operation())
        try:
            await asyncio.wait_for(started.wait(), timeout=1)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        self.assertTrue(cleaned.is_set())


if __name__ == "__main__":
    unittest.main()
```

`IsolatedAsyncioTestCase` cung cấp loop cho từng phương thức kiểm thử bất đồng bộ; không gọi thêm `asyncio.run()` bên trong chúng. Ví dụ kiểm thử hủy dùng một sự kiện thay cho khoảng ngủ để biết coroutine đã bắt đầu. Giới hạn một giây là chốt chặn cho bước đợi tín hiệu, không phải tiêu chí đo hiệu năng. Task được hủy và chờ kết thúc trong `finally`, tránh để lại công việc khi bước chờ thất bại.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Cảnh báo coroutine chưa được chờ | Gọi `async def` rồi bỏ đối tượng trả về nên công việc chưa được thực thi | Trong hàm async, dùng `value = await operation()`; nếu cần nhiều nhánh độc lập, tạo task trong `TaskGroup` |
| `Task exception was never retrieved` | Task lỗi nhưng không có bên nhận ngoại lệ nên nơi gọi không xử lý được thất bại | `await task` trong nhánh xử lý lỗi hoặc tạo task trong `TaskGroup`; không chỉ tạo task rồi bỏ tham chiếu |
| Mọi request cùng chậm trong khi một tác vụ chạy | Hàm đồng bộ hoặc đoạn CPU dài giữ luồng event loop | Đổi trì hoãn `time.sleep()` thành `await asyncio.sleep()`; chuyển I/O đồng bộ phù hợp sang `to_thread(hàm, đối_số)` và tách xử lý CPU nặng khỏi loop |
| Tạo nhiều task nhưng tổng thời gian vẫn như tuần tự | Tạo rồi chờ từng task ngay trong cùng vòng lặp, hoặc tài nguyên bị tuần tự hóa | Với nhánh độc lập, tạo đủ task trước khi chờ bằng `TaskGroup`; kiểm tra cả khóa và giới hạn kết nối, không tháo giới hạn an toàn chỉ để tăng đồng thời |
| `asyncio.run()` báo loop đang chạy | Gọi điểm vào của script từ một endpoint hoặc môi trường đã sở hữu loop | Trong hàm async dùng `await main()`; giữ `asyncio.run(main())` ở điểm vào đồng bộ của script |
| Công việc con chưa xong khi CLI kết thúc | `main()` trả về quá sớm; bước dọn dẹp của `asyncio.run()` hủy các task còn dang dở | Chờ nhóm `TaskGroup` hoàn tất trong `main()` trước khi trả về; nếu chủ động dừng sớm, hủy rồi `await` task để dọn dẹp |

## Bài thực hành

Mỗi bài là một chương trình độc lập dùng thư viện chuẩn, Python 3.11 trở lên. Dữ liệu nằm trong bộ nhớ; không truy cập mạng, tệp hay cơ sở dữ liệu thật. Các độ trễ chỉ mô phỏng chờ, không dùng làm tiêu chí đo tốc độ.

1. **Thu đủ kết quả độc lập.** Đầu vào là ba cặp `(giá trị, độ trễ)`: `(7, 0.03)`, `(11, 0.01)`, `(4, 0.02)`. Viết coroutine chờ rồi trả giá trị; dùng `TaskGroup` để khởi tạo cả ba trước khi thu kết quả. Đầu ra phải là danh sách `[7, 11, 4]` theo thứ tự đầu vào và tổng `22`.
2. **Từ chối dữ liệu lỗi.** Đầu vào gồm `("A", 9)`, `("B", -1)`, `("C", 6)`. Mỗi coroutine chờ `0.01` giây rồi kiểm tra số đếm, phát sinh `ValueError` nếu âm. Dùng `TaskGroup` với chính sách đủ tất cả hoặc thất bại. Đầu ra là `INVALID` và `True` xác nhận mọi task đã kết thúc khi xử lý lỗi; không xuất tổng thành công một phần, không bắt buộc mọi task còn lại đều mang trạng thái bị hủy.
3. **Xác nhận hủy và dọn dẹp.** Tạo một worker đặt sự kiện `started` rồi chờ sự kiện `release` chưa được đặt. Trong `finally`, worker đặt `cleaned`. Task cha phải đợi `started` với chốt chặn một giây, sau đó yêu cầu hủy và chờ worker kết thúc, kể cả khi bước đợi có lỗi. Đầu ra thành công là `True True` tương ứng `task.cancelled()` và `cleaned.is_set()`; không dùng khoảng ngủ để đoán worker đã bắt đầu.
4. **Tổng hợp có giới hạn và quan sát vòng đời.** Đầu vào là năm mã `[1, 2, 3, 4, 5]`; mỗi mã vào vùng semaphore, chờ `0.01` giây rồi trả `mã * 10`. Thiết kế `TaskGroup` và semaphore giới hạn `2`, theo dõi `active` cùng đỉnh `peak` của số công việc trong vùng. Đầu ra cần có `[10, 20, 30, 40, 50]`, tổng `150`, điều kiện `0 < peak <= 2` đúng và `active == 0` sau khi nhóm kết thúc. Giải thích vì sao cách tạo sẵn năm task này chưa phải giải pháp cho đầu vào vô hạn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

```python
import asyncio


async def read(value: int, delay: float) -> int:
    await asyncio.sleep(delay)
    return value


async def main() -> None:
    inputs = [(7, 0.03), (11, 0.01), (4, 0.02)]
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(read(value, delay)) for value, delay in inputs]
    values = [task.result() for task in tasks]
    print(values, sum(values))  # [7, 11, 4] 22


if __name__ == "__main__":
    asyncio.run(main())
```

Cả ba task được lên lịch trước khi nhóm chờ chúng hoàn tất. Lấy kết quả từ danh sách task gốc giữ thứ tự đầu vào, không phải thứ tự hoàn tất.

### Bài 2

```python
import asyncio


async def read(source: str, count: int) -> int:
    await asyncio.sleep(0.01)
    if count < 0:
        raise ValueError(f"{source}: số đếm âm")
    return count


async def main() -> None:
    inputs = [("A", 9), ("B", -1), ("C", 6)]
    tasks = []
    try:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(read(source, count)) for source, count in inputs]
    except* ValueError:
        print("INVALID")
        print(all(task.done() for task in tasks))  # True
    else:
        print(sum(task.result() for task in tasks))


if __name__ == "__main__":
    asyncio.run(main())
```

`TaskGroup` đã giải quyết vòng đời các task trước khi chuyển lỗi ra ngoài, nên mọi task đều `done()`. Một task khác có thể đã thành công trước khi nhóm nhận biết lỗi; do đó không khẳng định tất cả đều `cancelled()`. Nhánh `else` không chạy khi dữ liệu B lỗi, tránh công bố tổng thiếu.

### Bài 3

```python
import asyncio


async def main() -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    cleaned = asyncio.Event()

    async def worker() -> None:
        try:
            started.set()
            await release.wait()
        finally:
            cleaned.set()

    task = asyncio.create_task(worker(), name="controlled-worker")
    try:
        await asyncio.wait_for(started.wait(), timeout=1)
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    print(task.cancelled(), cleaned.is_set())  # True True


if __name__ == "__main__":
    asyncio.run(main())
```

`started` xác nhận worker đã vào phạm vi có `finally`; worker không thể hoàn tất bình thường vì `release` chưa được đặt. Task cha bắt `CancelledError` của worker tại nơi đã yêu cầu hủy, sau khi chờ việc dọn dẹp. Chốt chặn một giây bảo vệ bước đợi tín hiệu, không phải yêu cầu về hiệu năng.

### Bài 4

```python
import asyncio


async def main() -> None:
    limit = asyncio.Semaphore(2)
    active = 0
    peak = 0

    async def read(code: int) -> int:
        nonlocal active, peak
        async with limit:
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0.01)
                return code * 10
            finally:
                active -= 1

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(read(code)) for code in [1, 2, 3, 4, 5]]
    values = [task.result() for task in tasks]
    print(values, sum(values), 0 < peak <= 2, active)
    # [10, 20, 30, 40, 50] 150 True 0


if __name__ == "__main__":
    asyncio.run(main())
```

Semaphore giới hạn vùng hoạt động, còn `finally` cân bằng bộ đếm ngay cả khi task bị hủy trong lúc chờ. Các cập nhật bộ đếm ở đây không có `await` xen giữa và chỉ chạy trên cùng loop, nên không cần khóa bổ sung. Năm task là hữu hạn; với đầu vào không giới hạn phải dùng hàng đợi có dung lượng hữu hạn và số worker cố định, không tạo trước toàn bộ task.

</details>

## Câu hỏi tự kiểm tra

1. Với coroutine function `load` trả về một số, hãy phân biệt `load`, `load()` và `asyncio.create_task(load())`. Đối tượng nào là kết quả dữ liệu cuối cùng?
2. Hai thao tác độc lập đều chỉ chờ I/O. Vì sao `a = await first(); b = await second()` chưa cho hai thao tác đó chồng lấp thời gian chờ?
3. Trong một nhóm có ba task, một task phát sinh `ValueError`. So sánh chính sách mặc định của `TaskGroup` và `gather()` đối với các task còn lại.
4. Vì sao thêm `await asyncio.sleep(0)` vào một vòng lặp tính toán không biến nó thành tính toán song song? Có phải mọi biểu thức `await` đều chắc chắn nhường lượt không?
5. Một hàm gọi `task.cancel()` rồi trả về ngay. Còn thiếu trách nhiệm gì nếu task đó đang giữ tài nguyên?
6. Giới hạn semaphore là `4`, nhưng chương trình tạo task cho một triệu phần tử ngay từ đầu. Bộ nhớ đã được giới hạn bởi `4` hay chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `load` là coroutine function; `load()` là coroutine object; `create_task(load())` trả task khi được gọi trong loop đang chạy. Cả ba không phải dữ liệu cuối cùng của `load`. Dùng `await` để lấy dữ liệu hoặc nhận ngoại lệ vì việc mô tả/lên lịch công việc khác với việc nhận kết quả.
2. Coroutine thứ hai chỉ được gọi sau khi lần chờ thứ nhất xong. Cần đưa cả hai vào lịch trước khi chờ đủ kết quả nếu chúng thực sự độc lập; `await` trực tiếp không tự tạo task mới.
3. `TaskGroup` yêu cầu hủy các task chưa xong rồi chờ nhóm kết thúc trước khi truyền lỗi nhóm ra ngoài. `gather()` mặc định truyền ngoại lệ đầu tiên tới bên chờ nhưng không tự hủy các công việc còn lại chỉ vì ngoại lệ đó. Khác biệt này quyết định ai phải quản lý phần công việc vẫn tiếp tục.
4. `sleep(0)` nhường cơ hội cho task khác chạy trên loop, không tạo thêm lõi CPU hay thực thi song song phép tính hiện tại. Không phải mọi `await` đều nhường lượt: một awaitable đã hoàn tất hoặc coroutine trả ngay có thể không tạm dừng.
5. Phải chờ task kết thúc, xử lý `CancelledError` đúng chỗ và bảo đảm việc dọn dẹp hoàn tất. Gửi yêu cầu hủy chưa phải xác nhận hủy; bên trong worker thường dùng `finally` và không nuốt tín hiệu hủy.
6. Chưa. Semaphore chỉ giới hạn vùng công việc hoạt động, không ngăn việc tạo một triệu task đang chờ. Cần giới hạn cả lượng công việc đã đưa vào hệ thống bằng hàng đợi hữu hạn và số worker cố định để giới hạn bộ nhớ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận môi trường dùng Python 3.11 trở lên khi có `TaskGroup` hoặc `asyncio.timeout()`.
- [ ] Chỉ rõ chủ sở hữu loop; không gọi `asyncio.run()` trong loop đang chạy trên cùng luồng.
- [ ] Mọi coroutine object đều được `await` hoặc giao cho task có bên giữ tham chiếu và nhận lỗi.
- [ ] Các nhánh độc lập được lên lịch trước khi chờ; bước phụ thuộc vẫn nhận đủ đầu vào rồi mới bắt đầu.
- [ ] Chỉ đọc `.result()` khi task đã xong; không coi thoát nhóm do lỗi là mọi kết quả đều hợp lệ.
- [ ] Nhánh dữ liệu âm không xuất tổng thiếu; xác nhận các task con đã kết thúc trước khi trả lỗi.
- [ ] Sau yêu cầu hủy, chờ task kết thúc và kiểm chứng `finally` thực hiện dọn dẹp; không nuốt tín hiệu hủy trong worker.
- [ ] Không dùng lời gọi đồng bộ chặn loop; khi dùng `to_thread()`, truyền hàm và đối số thay vì gọi hàm trước.
- [ ] Giới hạn cả vùng hoạt động và tổng công việc đã tạo; không nhầm semaphore với giới hạn số task trong bộ nhớ.
- [ ] Kiểm tra kết quả, truyền lỗi và dọn dẹp bằng dữ liệu ngoại tuyến; không khẳng định thứ tự hoàn tất hoặc thời gian chính xác từ độ trễ mô phỏng.

## Kết luận

Hãy đọc mã bất đồng bộ theo ba câu hỏi: **công việc nào đã được lên lịch, task hiện tại đang chờ điều gì, và ai sở hữu vòng đời các task con?**

Event loop điều phối khi các task có cơ hội nhường quyền; coroutine biểu đạt công việc có thể tạm dừng; task theo dõi một lần thực thi; `await` nối quan hệ phụ thuộc và truyền kết quả hoặc lỗi. Khi hiểu đúng bốn vai trò này, việc phối hợp truy vấn, gọi API và tác vụ nền trong ứng dụng Python trở nên rõ ràng hơn: chồng lấp những lần chờ độc lập, giữ thứ tự cho những bước phụ thuộc, không chặn loop và luôn xử lý đến nơi đến chốn phần công việc đã tạo.

## Tài liệu tham khảo

- [Python 3.11: Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html): Tra cứu coroutine, task, `await`, `TaskGroup`, `gather()`, hủy và timeout cùng chính sách truyền lỗi.
- [Python 3.11: Event Loop](https://docs.python.org/3.11/library/asyncio-eventloop.html): Tra cứu vai trò điều phối của loop và ranh giới giữa API cấp cao dành cho ứng dụng với API cấp thấp.
- [Python 3.11: Developing with asyncio](https://docs.python.org/3.11/library/asyncio-dev.html): Tra cứu chế độ debug, phát hiện coroutine chưa được chờ, ngoại lệ chưa được nhận và tác hại của mã chặn loop.
- [Python 3.11: IsolatedAsyncioTestCase](https://docs.python.org/3.11/library/unittest.html#unittest.IsolatedAsyncioTestCase): Tra cứu cách viết kiểm thử bất đồng bộ với loop được quản lý riêng cho từng ca kiểm thử.
