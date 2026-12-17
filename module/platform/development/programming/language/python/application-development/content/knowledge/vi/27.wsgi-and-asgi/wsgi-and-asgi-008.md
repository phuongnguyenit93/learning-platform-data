# Lựa chọn worker, thread và mô hình đồng thời theo giao thức

> **Trọng tâm bài học:** Chọn giao thức và mô hình thực thi từ loại công việc, không suy khả năng đồng thời chỉ từ số `workers`. **Nguyên tắc cốt lõi:** Mỗi worker, thread pool và event loop phải nằm trong ngân sách tài nguyên của toàn bộ triển khai, kể cả lúc thay phiên bản.

## Mục tiêu học tập

- Phân biệt web worker process, request thread, event loop và background task worker.
- Chọn mô hình WSGI hoặc ASGI phù hợp với I/O đồng bộ, I/O async và kết nối dài.
- Tính trần kết nối DB theo replica, worker và pool, gồm cả giai đoạn deploy chồng.
- Xác định lời gọi chặn event loop và đề xuất cách offload có giới hạn.
- Đối chiếu cấu hình server với giao thức, vòng đời tài nguyên và giới hạn thực tế.

Một ứng dụng Python có thể xử lý HTTP đúng chức năng nhưng vận hành kém vì chọn sai cách chạy. API dùng trình điều khiển cơ sở dữ liệu đồng bộ, dịch vụ WebSocket và endpoint tạo báo cáo nặng CPU có những điểm nghẽn khác nhau. Tăng cùng một tham số `workers` cho cả ba không giải quyết được cùng một vấn đề.

Bài học này trình bày cách nối **giao thức ứng dụng → đặc điểm công việc → mô hình đồng thời → ngân sách tài nguyên**. Phạm vi là lựa chọn cách phục vụ ứng dụng Python khi phát hành, không phải tìm một cấu hình nhanh nhất cho mọi hệ thống. Các con số và lệnh bên dưới là ví dụ học tập nhỏ trên máy cá nhân, không phải kết quả đo hay khuyến nghị năng lực production.

## 1. Phân biệt những đơn vị thường bị gọi chung là “worker”

| Khái niệm | Ý nghĩa trong bài | Điều không nên suy ra |
| --- | --- | --- |
| Tiến trình quản lý | Khởi tạo, giám sát và dừng các tiến trình phục vụ | Bản thân nó không nhất thiết xử lý nghiệp vụ HTTP |
| Web worker process | Một tiến trình chạy ứng dụng và phục vụ yêu cầu hoặc kết nối | Một worker không đồng nghĩa một người dùng |
| Request thread | Luồng hệ điều hành thực thi một lượt xử lý đồng bộ | Có thêm thread không có nghĩa thêm lõi CPU |
| Event loop | Vòng lặp điều phối các tác vụ bất đồng bộ trong một luồng | Không tự biến lời gọi thư viện đồng bộ thành không chặn |
| Coroutine/task | Công việc bất đồng bộ được điều phối, có thể tạm nhường khi chờ | Không phải một thread riêng cho từng yêu cầu |
| Thread pool phụ trợ | Nhóm thread dành cho đoạn mã chặn được chuyển ra khỏi event loop | Không nhất thiết trùng với `--threads` của web server |
| Background task worker | Tiến trình nhận công việc từ hàng đợi riêng | Không phải web worker của Gunicorn hoặc Uvicorn |

**Đồng thời** là nhiều công việc cùng đang tiến triển trong một khoảng thời gian. **Song song** là nhiều công việc thực sự được thực thi cùng lúc, chẳng hạn trên nhiều lõi. Một luồng có thể xử lý đồng thời nhiều tác vụ đang chờ I/O, nhưng không thể thực hiện hai đoạn mã Python cùng một thời điểm trong chính luồng đó.

Cũng cần tách **kết nối**, **yêu cầu** và **tác vụ**:

- Kết nối HTTP keep-alive có thể còn mở dù không có yêu cầu đang xử lý.
- HTTP/2 có thể có nhiều stream trên một kết nối. Số socket không đại diện trực tiếp cho số lượt nghiệp vụ đang chạy.
- Một yêu cầu có thể tạo nhiều tác vụ gọi dịch vụ khác. Giới hạn 20 yêu cầu không tự động giới hạn còn 20 lời gọi ra ngoài.
- Một WebSocket thường tồn tại qua nhiều lần trao đổi thông điệp, thay vì kết thúc sau một phản hồi.

Khi đọc thông số server, hãy hỏi rõ nó đếm **đơn vị nào**, trên **mỗi tiến trình** hay **toàn bộ hệ thống**.

## 2. Giao thức quyết định giao diện, worker quyết định cách thực thi

### 2.1. WSGI: lời gọi đồng bộ theo chu kỳ yêu cầu và phản hồi

Giao diện WSGI có dạng:

```python
def application(environ, start_response):
    body = b"ok\n"
    start_response(
        "200 OK",
        [("Content-Type", "text/plain"), ("Content-Length", str(len(body)))],
    )
    return [body]
```

Ứng dụng nhận `environ`, gọi `start_response` và trả về iterable chứa các khối `bytes`. WSGI cho phép server dùng nhiều tiến trình hoặc nhiều thread; các cờ `wsgi.multiprocess` và `wsgi.multithread` mô tả cách server có thể gọi ứng dụng. Vì vậy, **WSGI không đồng nghĩa toàn hệ thống chỉ xử lý tuần tự**. Ngược lại, việc iterable sinh dữ liệu từng phần không làm giao diện này trở thành ASGI. Xem [PEP 3333](https://peps.python.org/pep-3333/).

Với mô hình một thread xử lý đồng bộ, thread bị chiếm trong khi thực hiện lời gọi cơ sở dữ liệu hoặc chờ SDK đồng bộ trả kết quả. Một generator phản hồi dài cũng có thể giữ tài nguyên xử lý lâu hơn một phản hồi ngắn. Cách server ghi dữ liệu ra mạng và buffering còn ảnh hưởng thời gian tài nguyên bị chiếm.

### 2.2. ASGI: trao đổi sự kiện bất đồng bộ

Giao diện ASGI hiện đại có dạng:

```python
async def application(scope, receive, send):
    if scope["type"] != "http":
        raise RuntimeError("Vi du chi ho tro HTTP")
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok\n"})
```

`scope` mô tả ngữ cảnh; `receive` và `send` trao đổi thông điệp. Với HTTP, scope của ứng dụng gắn với một yêu cầu. Với WebSocket, scope tồn tại trong thời gian kết nối. Đây là lý do cần xem thời gian sống của giao thức trước khi chọn cách phục vụ. ASGI mô tả giao diện, không bắt buộc một số worker hay một thread pool cố định. Xem [đặc tả ASGI](https://asgi.readthedocs.io/en/latest/specs/main.html).

Đổi chữ `def` thành `async def` chưa đủ. Chuỗi xử lý phải sử dụng thao tác chờ tương thích bất đồng bộ hoặc chuyển đoạn chặn sang nơi khác có kiểm soát. Một lời gọi chặn ngay trong event loop vẫn có thể làm các yêu cầu khác trên loop đó chậm theo.

### 2.3. Tên server không thay thế việc kiểm tra worker class

Gunicorn là ví dụ về bộ quản lý dùng mô hình pre-fork. Worker `sync` xử lý một yêu cầu tại một thời điểm trên mỗi worker; `gthread` dùng nhóm thread trong mỗi tiến trình. Các worker ASGI dùng mô hình khác. Luôn kiểm tra **worker class thực tế**, thay vì kết luận chỉ từ tên lệnh `gunicorn`. Xem [thiết kế Gunicorn](https://gunicorn.org/design/).

Uvicorn có thể tự quản lý nhiều tiến trình bằng `--workers`; bộ quản lý đa tiến trình của nó dùng `spawn`. Khi kết hợp Gunicorn với Uvicorn worker, Gunicorn quản lý tiến trình và worker tích hợp thực thi ASGI. Không chạy hai lớp quản lý số worker lồng nhau một cách vô thức. Xem [triển khai Uvicorn](https://uvicorn.dev/deployment/).

## 3. Chọn mô hình từ kiểu công việc

### 3.1. Nhiều tiến trình đồng bộ

Mỗi tiến trình có bộ nhớ và trạng thái ứng dụng riêng. Khi một tiến trình đang thực hiện công việc, tiến trình khác có thể phục vụ yêu cầu khác. Đây là lựa chọn dễ phân tích khi đường xử lý chủ yếu đồng bộ và cần cách ly giữa các tiến trình.

Đổi lại, thêm tiến trình thường kéo theo thêm bộ nhớ, pool kết nối, client và thời gian khởi động. Biến toàn cục không tự đồng bộ giữa các worker. Một bộ đếm lưu trong RAM có thể cho kết quả khác nhau tùy yêu cầu đến tiến trình nào; nó không phù hợp để làm tồn kho hoặc hạn mức toàn hệ thống.

Với `W` worker đồng bộ kiểu một yêu cầu tại một thời điểm, có thể hình dung khoảng `W` lượt xử lý ứng dụng đồng thời. Đây là mô hình để lập luận, không phải số kết nối tối đa hay cam kết số yêu cầu hoàn tất mỗi giây.

### 3.2. Nhiều thread trong mỗi tiến trình

Thread phù hợp khi ứng dụng đồng bộ dành nhiều thời gian chờ I/O và thư viện cho phép sử dụng đồng thời an toàn. Trong CPython có GIL, thread thường không làm tính toán thuần Python sử dụng nhiều lõi hiệu quả như nhiều tiến trình. Extension có thể nhả GIL; các bản Python free-threaded cũng cần được đánh giá riêng, không được mặc định mọi môi trường đều có cùng hành vi. Xem [tài liệu threading](https://docs.python.org/3/library/threading.html).

Nếu mỗi worker có `T` thread xử lý yêu cầu, `W × T` là số vị trí thực thi đồng bộ lý thuyết của mô hình đó. Nó không tính thread giám sát, thread thư viện hay hàng đợi chờ trước thread pool.

Trước khi tăng thread, cần trả lời:

1. Client cơ sở dữ liệu và SDK có được dùng chung giữa các thread không?
2. Transaction/session có thuộc riêng từng yêu cầu không?
3. Có mutable global hoặc đoạn mã đọc rồi cập nhật mà thiếu đồng bộ không?
4. Pool kết nối có đáp ứng được số thread thực sự cần kết nối không?
5. Thư viện tính toán có tự tạo thread nội bộ, khiến tổng số thread tăng ngoài dự kiến không?

Một khóa toàn cục quanh toàn bộ nghiệp vụ có thể làm cấu hình nhiều thread trở lại gần như tuần tự. GIL không phải cơ chế bảo vệ bất biến nghiệp vụ hoặc transaction cơ sở dữ liệu.

### 3.3. Event loop và I/O bất đồng bộ

Trong mô hình hợp tác, tác vụ nhường quyền khi gặp thao tác chờ thực sự tạm dừng. Khi A đợi dữ liệu, loop có thể phục vụ B. Khi A chạy một vòng tính toán dài không nhường, B vẫn phải chờ.

Sơ đồ sau minh họa vòng điều phối, không theo tỷ lệ thời gian. Khi một task thực sự chờ I/O async, loop có thể chọn task khác đã sẵn sàng; một thread đồng bộ đang chờ I/O không tự làm việc đó cho yêu cầu khác.

```mermaid
flowchart TD
    R["Các task sẵn sàng"] --> L["Event loop chọn một task"]
    L --> S{"Task đang làm gì?"}
    S -->|Chờ I/O async| W["Task tạm nhường luồng"]
    W --> L
    W --> I["I/O hoàn tất: task sẵn sàng trở lại"]
    I --> R
    S -->|CPU hoặc lời gọi chặn| B["Giữ luồng: task khác chưa chạy được"]
    B --> S
    S -->|Hoàn thành| F["Gửi phản hồi và dọn tài nguyên"]
    F --> L
```

Vì thế, ASGI thường hợp với nhiều yêu cầu chờ I/O hoặc kết nối sống lâu, khi thư viện và framework phù hợp. Mỗi tác vụ vẫn cần RAM; mỗi socket vẫn cần tài nguyên; cơ sở dữ liệu vẫn có giới hạn. “Không tạo một thread cho mỗi kết nối” không có nghĩa “số kết nối không giới hạn”.

### 3.4. Greenlet không phải coroutine ASGI

Một số worker phục vụ ứng dụng đồng bộ bằng greenlet và I/O hợp tác. Chúng có thể cần thay thế hành vi I/O của thư viện bằng monkey patching. Đây là mô hình khác với `asyncio` và `await`; đổi tên worker không bảo đảm mọi driver đều tương thích. Chỉ chọn khi đã kiểm tra tổ hợp server, driver, framework và thứ tự khởi tạo. [Gunicorn mô tả các worker greenlet trong tài liệu thiết kế](https://gunicorn.org/design/).

Không chọn greenlet chỉ để tránh sửa một lời gọi chặn chưa được hiểu rõ. Nếu một thư viện vẫn chặn cả luồng thực thi bên dưới, nhiều greenlet không giải quyết được điểm nghẽn ấy.

### 3.5. Công việc nặng CPU và công việc cần bền vững

Với tính toán thuần Python kéo dài, cân nhắc tiến trình xử lý riêng hoặc hàng đợi tác vụ. Web worker nên xác thực, tiếp nhận và trả kết quả phù hợp với hợp đồng API. Nếu dùng mẫu trả mã công việc để truy vấn sau, phải thiết kế lưu trạng thái, retry và chống thực hiện trùng.

Một task tạo trong RAM của web worker không bền vững qua restart. Tăng `--workers` cũng không biến nó thành hàng đợi tác vụ. Không khởi chạy scheduler “chỉ một lần” trong mỗi worker rồi kỳ vọng công việc chỉ chạy một lần toàn dịch vụ.

Cũng phải tính tổng tài nguyên: nếu mỗi web worker tự tạo một process pool riêng, số tiến trình con tăng theo số web worker. Việc tách công việc CPU khỏi event loop chỉ có ích khi pool đó có giới hạn và không làm cạn CPU của phần phục vụ web.

## 4. Ma trận lựa chọn theo giao thức và đường xử lý

| Tình huống | Điểm xuất phát hợp lý | Điều kiện và giới hạn cần kiểm tra |
| --- | --- | --- |
| WSGI, yêu cầu ngắn, đường xử lý đơn giản | Một số ít worker đồng bộ | Thời gian chiếm worker, RAM và chờ cơ sở dữ liệu |
| WSGI, nhiều I/O đồng bộ | Worker có thread pool hữu hạn | Thread safety, pool kết nối, timeout của driver |
| ASGI, HTTP với driver async xuyên suốt | ASGI worker và event loop | Độ trễ loop, lượng tác vụ, giới hạn dịch vụ phụ thuộc |
| ASGI, còn SDK đồng bộ | ASGI cùng cơ chế offload hữu hạn | SDK có hỗ trợ gọi từ thread không, pool phụ trợ có bị nghẽn không |
| WebSocket | Tổ hợp server, worker và framework hỗ trợ WebSocket | RAM/kết nối, hàng đợi thông điệp, ngắt kết nối và tái kết nối |
| Streaming hoặc SSE | Mô hình hỗ trợ nhiều phản hồi sống lâu | Buffering của proxy, client chậm, backpressure và timeout |
| Endpoint nặng CPU | Giới hạn công việc, cân nhắc tiến trình hoặc dịch vụ tác vụ riêng | CPU quota, chi phí truyền dữ liệu, hàng đợi và thời hạn |

Các lựa chọn trong bảng là **suy luận từ đặc điểm công việc**, không phải bảng bảo đảm hiệu năng của sản phẩm.

### HTTP thường không bắt buộc ASGI

Một dịch vụ CRUD chủ yếu dùng ORM đồng bộ vẫn có thể hoạt động tốt với WSGI và thread hợp lý. Chuyển sang ASGI có ý nghĩa khi cần khả năng của mô hình đó và có thể quản lý đường biên đồng bộ/bất đồng bộ, không chỉ vì API có nhiều người dùng.

### WebSocket không được tạo ra bằng cách tăng thread WSGI

WSGI chuẩn không cung cấp luồng sự kiện WebSocket. Một extension riêng của server không tương đương khả năng di chuyển giữa các triển khai WSGI chuẩn. Với tính năng mới cần WebSocket, chọn rõ một stack hỗ trợ giao thức đó. Một adapter WSGI sang ASGI chỉ thay giao diện bao ngoài, không tự chuyển nghiệp vụ WSGI thành xử lý WebSocket. Cách ASGI biểu diễn scope và sự kiện được nêu trong [đặc tả chính thức](https://asgi.readthedocs.io/en/latest/specs/main.html).

### SSE vẫn là HTTP nhưng có thời gian chiếm tài nguyên khác

Một luồng sự kiện mở lâu có thể giữ một vị trí thực thi đồng bộ lâu hơn nhiều so với API trả JSON. Khi lập ngân sách, tách số luồng dài khỏi số yêu cầu ngắn. Với mô hình async, cần giới hạn buffer khi người nhận đọc chậm; không tạo hàng đợi vô hạn cho từng kết nối.

HTTP/2, WebSocket và ASGI cũng không phải các tên có thể thay thế cho nhau. Khả năng hỗ trợ ở proxy, server và framework phải khớp toàn tuyến. Một proxy nhận HTTP/2 bên ngoài có thể chuyển tiếp HTTP/1.1 đến ứng dụng bên trong.

## 5. Lập ngân sách trước khi tăng worker hoặc thread

### 5.1. Ước lượng nhu cầu đồng thời từ thời gian xử lý

Trong một hệ thống ổn định, có thể dùng quan hệ trung bình:

```text
L = λ × R

L: số yêu cầu trung bình đang ở trong hệ thống
λ: tốc độ yêu cầu hoàn tất trung bình, đơn vị yêu cầu/giây
R: thời gian trung bình trong hệ thống, đơn vị giây
```

Đây là quan hệ để kiểm tra tính hợp lý của số liệu. Ranh giới đo phải nhất quán: nếu `R` gồm thời gian chờ hàng đợi, `L` cũng phải gồm các yêu cầu đang chờ trong cùng ranh giới. Không dùng p95 thay cho trung bình rồi gọi đó là phép tính chính xác theo quan hệ này.

Ví dụ giả định một luồng HTTP ngắn ổn định ở 20 yêu cầu/giây và thời gian trung bình 0,15 giây:

```text
L = 20 × 0,15 = 3 yêu cầu
```

Kết quả không nói rằng đặt đúng 3 worker là đủ. Nó chưa tách thời gian chờ, CPU, phân bố thời gian xử lý hoặc lưu lượng bùng lên. Nó chỉ giúp nhận ra cấu hình một vị trí xử lý đồng bộ cần được xem xét kỹ nếu mỗi yêu cầu chiếm vị trí đó suốt 0,15 giây.

### 5.2. CPU là ngân sách riêng

Nếu mỗi yêu cầu dùng trung bình 0,02 giây CPU tại cùng lưu lượng 20 yêu cầu/giây, nhu cầu tính toán lý tưởng là:

```text
20 × 0,02 = 0,4 giây CPU mỗi giây
```

Đây là xấp xỉ bỏ qua chi phí quản lý và biến động. Nó giúp phân biệt một yêu cầu mất 0,15 giây phần lớn để chờ với một yêu cầu dùng CPU liên tục trong 0,15 giây. Chọn nhiều thread cho trường hợp thứ hai có thể chỉ tăng tranh chấp.

Dựa vào CPU quota mà container hoặc tiến trình thực sự được cấp. Số lõi của máy chủ vật lý có thể không phải số lõi mà ứng dụng được sử dụng. Công thức dạng `2 × cores + 1` chỉ có thể là điểm thử của một bối cảnh, không thay thế ngân sách RAM và giới hạn dịch vụ phụ thuộc.

### 5.3. Kết nối cơ sở dữ liệu thường nhân theo tiến trình

Giả sử tự thiết kế một dịch vụ có:

- 2 replica;
- mỗi replica có 2 web worker;
- mỗi worker có pool tối đa 5 kết nối, đã tính cả phần overflow;
- dành 8 kết nối riêng cho quản trị và tác vụ nền;
- cơ sở dữ liệu cho phép ứng dụng sử dụng tối đa 40 kết nối trong ví dụ này.

Khi đó:

```text
Web tối đa       = 2 × 2 × 5 = 20 kết nối
Tổng đã dự trù   = 20 + 8    = 28 kết nối
Phần còn lại     = 40 - 28   = 12 kết nối
```

Pool có thể mở lười nên đây là trần dự trù, không phải số kết nối đang dùng. Nếu deploy chồng thêm một replica trong lúc thay phiên, trần tạm thời thành `3 × 2 × 5 + 8 = 38`. Tăng lên 3 worker/replica trong trạng thái chồng ba replica sẽ thành `3 × 3 × 5 + 8 = 53`, vượt ngân sách 40.

Một pool 5 kết nối không giới hạn toàn ứng dụng còn 5 kết nối khi có nhiều tiến trình. Nếu một yêu cầu mở nhiều kết nối hoặc nhiều engine, phải bổ sung vào phép tính. Không giữ transaction trong khi chờ một API khác hoặc gửi dữ liệu lâu cho client nếu nghiệp vụ không thật sự cần.

### 5.4. RAM, file descriptor và giới hạn chờ

Có thể lập bảng dự trù như sau:

```text
RAM cần xét ≈ nền ứng dụng theo worker
            + dữ liệu của yêu cầu đang xử lý
            + buffer và trạng thái kết nối dài
            + thread/executor và thư viện
            + phần dự phòng khi restart/deploy
```

Đây không phải công thức đo RAM chính xác. Cơ chế chia sẻ trang nhớ và cách tính RSS/PSS làm phép cộng đơn giản khác thực tế. Điều quan trọng là kiểm tra cấu hình ở điều kiện tiến trình đã khởi tạo đủ tài nguyên, không chỉ khi vừa import ứng dụng.

Duy trì giới hạn độc lập cho:

- Số yêu cầu được tiếp nhận và số tác vụ gọi ra ngoài.
- Số kết nối trong pool, thời gian chờ lấy kết nối và thời gian truy vấn.
- Số thread offload và số công việc đang đợi thread.
- Số thông điệp hoặc byte đệm trên từng kết nối dài.
- Thời gian tổng thể của yêu cầu và từng thao tác phụ thuộc.

Tăng backlog chỉ dời chỗ chờ; tăng pool chỉ dời điểm nghẽn nếu cơ sở dữ liệu đã bão hòa. Giới hạn đồng thời và giới hạn tốc độ cũng khác nhau: một cái đếm công việc đang tồn tại, một cái đếm số lần trong một khoảng thời gian.

## 6. Sản phẩm mẫu: đối chiếu WSGI và ASGI cục bộ

Các đoạn mã không truy cập dịch vụ bên ngoài, không dùng dữ liệu thật và không phải bài đo tải. Nếu tự thử, dùng thư mục học tập riêng, môi trường ảo và phiên bản phụ thuộc đã được dự án lựa chọn. Không dùng server phát triển để suy ra năng lực production. Các ví dụ minh họa cú pháp Python 3.12; lệnh Gunicorn dành cho môi trường Unix phù hợp.

**Kịch bản đầu-cuối:** Nhóm cần chọn cách phục vụ một endpoint HTTP chẩn đoán chỉ đọc. Đầu vào là một yêu cầu `GET /` cục bộ; endpoint chờ cố định 50 ms, rồi trả danh tính tiến trình, thêm tên thread ở bản WSGI. Sản phẩm gồm hai tệp hoàn chỉnh dưới đây và các lệnh cấu hình thay thế: WSGI cho đường xử lý đồng bộ, ASGI cho đường chờ không chặn. Mục tiêu là giải thích đường thực thi, chưa quyết định cấu hình production từ thời gian phản hồi demo.

### 6.1. Cùng một ứng dụng WSGI, hai cách bố trí tài nguyên

Tệp minh họa `demo_wsgi.py`:

```python
import os
import threading
import time


def app(environ, start_response):
    if environ["REQUEST_METHOD"] != "GET":
        body = b"method not allowed\n"
        start_response(
            "405 Method Not Allowed",
            [("Allow", "GET"), ("Content-Length", str(len(body)))],
        )
        return [body]

    # Chờ cố định 50 ms để minh họa một thao tác chặn ngắn.
    # Đây không phải truy vấn DB và không đại diện thời gian I/O thực tế.
    time.sleep(0.05)
    body = (
        f"pid={os.getpid()} thread={threading.current_thread().name}\n"
    ).encode("utf-8")
    start_response(
        "200 OK",
        [
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ],
    )
    return [body]
```

Chọn **một lệnh mỗi lần**, dừng bằng `Ctrl+C` trước khi đổi cấu hình trên cùng cổng:

```bash
# Hai tiến trình, mỗi tiến trình xử lý đồng bộ một yêu cầu một lúc.
# Tổng số vị trí xử lý ứng dụng của mô hình: 2.
gunicorn demo_wsgi:app --bind 127.0.0.1:8000 --workers 2 --worker-class sync
```

```bash
# Một tiến trình, hai thread xử lý yêu cầu.
# Tổng số vị trí xử lý ứng dụng của mô hình: cũng là 2.
gunicorn demo_wsgi:app --bind 127.0.0.1:8000 --workers 1 --worker-class gthread --threads 2
```

Hai cấu hình có cùng số vị trí lý thuyết nhưng khác mức chia sẻ bộ nhớ và cách ly tiến trình. Một yêu cầu lẻ không đủ để so sánh thông lượng. PID/thread chỉ giúp đọc đường thực thi; không có bảo đảm yêu cầu tiếp theo sẽ đến worker khác.

`--threads` của Gunicorn có tác dụng với `gthread`; khi chọn `sync` mà đặt số thread lớn hơn 1, Gunicorn chuyển sang `gthread`. Vì vậy nên ghi tường minh worker class. Tham số này không phải nút tăng khả năng đồng thời cho mọi worker ASGI. Xem [Gunicorn Settings](https://gunicorn.org/reference/settings/#threads).

### 6.2. ASGI nhường quyền khi chờ

Tệp minh họa `demo_asgi.py`:

```python
import asyncio
import os


async def app(scope, receive, send):
    if scope["type"] != "http":
        raise RuntimeError("Demo chi ho tro HTTP")

    if scope["method"] != "GET":
        status, body = 405, b"method not allowed\n"
    else:
        # Chờ hữu hạn, không tạo kết nối hay tác vụ nền.
        await asyncio.sleep(0.05)
        status, body = 200, f"pid={os.getpid()}\n".encode("utf-8")

    headers = [
        (b"content-type", b"text/plain; charset=utf-8"),
        (b"content-length", str(len(body)).encode("ascii")),
    ]
    if status == 405:
        headers.append((b"allow", b"GET"))
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": headers,
    })
    await send({"type": "http.response.body", "body": body})
```

Lệnh cho ví dụ HTTP tối giản:

```bash
uvicorn demo_asgi:app --host 127.0.0.1 --port 8001 --workers 1 --lifespan off --limit-concurrency 8
```

`--lifespan off` chỉ dùng vì demo này không cài đặt startup/shutdown hay tài nguyên cần đóng. Không sao chép tùy chọn ấy vào ứng dụng cần mở pool lúc startup và đóng pool lúc shutdown. Server thực tế cần quản lý đúng vòng đời tài nguyên trên từng worker.

Ở Uvicorn chạy trực tiếp, `--workers` là số tiến trình, còn `--limit-concurrency` giới hạn kết nối hoặc task đồng thời trước khi trả HTTP 503. Giá trị 8 ở đây được chọn để minh họa một giới hạn nhỏ, không phải mặc định của server hay cam kết có đúng 8 nghiệp vụ chạy cùng lúc. `--reload` và `--workers` không dùng chung. Xem [Uvicorn Settings](https://uvicorn.dev/settings/).

Nếu chỉ muốn xác nhận ứng dụng trả HTTP, một yêu cầu cục bộ hữu hạn là đủ:

```bash
curl --max-time 2 http://127.0.0.1:8001/
```

Lệnh này không kiểm chứng đồng thời, khả năng chịu tải hoặc độ ổn định. Không cần tạo một loạt yêu cầu để hiểu cấu hình trong bài. Hai ứng dụng demo không hỗ trợ WebSocket và không triển khai xử lý request body nghiệp vụ.

### 6.3. Khi nền tảng đã chọn Gunicorn để quản lý ASGI

Một phương án tích hợp dùng gói `uvicorn-worker`, với worker class theo README của chính dự án:

```bash
gunicorn demo_asgi:app --bind 127.0.0.1:8002 --workers 1 --worker-class uvicorn_worker.UvicornWorker
```

Lệnh giả định Gunicorn, Uvicorn và gói `uvicorn-worker` tương thích đã có trong môi trường ảo. Giao thức lifespan ở chế độ tự phát hiện có thể báo demo không hỗ trợ lifespan; ứng dụng thật nên cài đặt đầy đủ thay vì dựa vào demo này. Xem [README uvicorn-worker](https://github.com/Kludex/uvicorn-worker).

Tài liệu Uvicorn cảnh báo module cũ `uvicorn.workers` đã deprecated và hướng sang gói riêng. Không sao chép đường dẫn class cũ chỉ vì còn xuất hiện trong một ví dụ. Đồng thời, tùy chọn CLI của Uvicorn không tự động thành tùy chọn Gunicorn; đặc biệt không ghép `--limit-concurrency 8` vào lệnh Gunicorn trên rồi cho rằng có cùng giới hạn. Xem [mục tích hợp Gunicorn](https://uvicorn.dev/deployment/#gunicorn).

Các phiên bản server có thể bổ sung worker và tùy chọn mới. Khi phát hành, kiểm tra tài liệu đúng phiên bản đã khóa và cấu hình thực tế trong môi trường đích. Không coi các lệnh minh họa trên là danh sách đầy đủ các server hoặc worker có thể dùng.

### 6.4. Đầu ra, phân tích thiết kế và nhánh biên

Sau khi lưu đúng tệp và chọn một lệnh tương ứng, đầu ra theo hợp đồng là:

| Đầu vào | Mã HTTP và body dự kiến | Ý nghĩa |
| --- | --- | --- |
| `GET /` tới bản WSGI | `200`, `pid=<số tiến trình> thread=<tên thread>` và xuống dòng | PID/thread là giá trị runtime, không cố định giữa các lần chạy |
| `GET /` tới bản ASGI | `200`, `pid=<số tiến trình>` và xuống dòng | `asyncio.sleep` nhường loop khi đang chờ |
| Phương thức khác `GET`, chẳng hạn `POST /` không body | `405`, `method not allowed` và xuống dòng; header `Allow: GET` | Nhánh biên trả lỗi rõ ràng thay vì xử lý nhầm như GET |

Đây là đầu ra suy ra từ mã, không phải kết quả chạy hay số liệu đo. Nếu tự kiểm tra bản WSGI bằng một yêu cầu, dùng `curl --max-time 2 http://127.0.0.1:8000/`; với bản ASGI dùng lệnh cục bộ ở trên. Sau đó dừng server bằng `Ctrl+C`. Không tạo vòng lặp gửi yêu cầu hoặc suy ra thông lượng từ lần xác nhận này.

Ba quyết định thiết kế cần giữ khi đối chiếu:

1. **Cùng thời gian chờ, khác cơ chế chờ:** `time.sleep` giữ request thread; `asyncio.sleep` nhường event loop. Không thêm DB hay API thật để tránh trộn điểm nghẽn bên ngoài vào ví dụ lựa chọn worker.
2. **Giới hạn phạm vi và tài nguyên:** Chỉ bind `127.0.0.1`, dùng ít worker/thread và giới hạn nhỏ ở Uvicorn trực tiếp. Đây là cấu hình học tập hữu hạn; số vị trí WSGI không thể so sánh một-một với giới hạn kết nối/task ASGI.
3. **Không dựa vào trạng thái toàn cục:** Mỗi phản hồi được tạo từ dữ liệu cục bộ của lượt gọi, nên hai worker riêng không phải đồng bộ bộ đếm RAM. Khi ứng dụng thật có pool hoặc startup/shutdown, phải thiết kế vòng đời riêng từng worker thay vì giữ `--lifespan off` của demo.

## 7. Đường biên đồng bộ và bất đồng bộ

Một lỗi thường gặp:

```python
import time


async def wrong_place():
    time.sleep(0.05)  # Chặn luồng event loop dù đang ở trong async def.
    return "done"
```

Nếu thao tác chỉ là chờ trong demo, dùng `await asyncio.sleep(0.05)`. Với I/O thật, ưu tiên client async được thư viện hỗ trợ. Khi bắt buộc dùng hàm đồng bộ, có thể cân nhắc `await asyncio.to_thread(func, *args, **kwargs)` cho I/O, với `func` và đối số cụ thể của ứng dụng. `to_thread` chuyển hàm sang thread; nó không làm hàm trở thành async nguyên bản và không phải cách tổng quát để tăng tốc CPU thuần Python. Xem [asyncio: chạy trong thread](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.to_thread).

Offload phải đi kèm chính sách:

- Chỉ truyền đối tượng mà thư viện cho phép dùng trên thread đích. Không mang một connection có ràng buộc thread sang tùy ý.
- Giới hạn công việc được gửi vào executor, không chỉ số thread đang chạy.
- Đặt timeout ở driver hoặc SDK. Việc coroutine chờ bị hủy không bảo đảm hàm đồng bộ đang chạy trong thread cũng dừng.
- Trả lại connection và dọn tài nguyên trong nhánh lỗi/hủy.
- Biết framework đã offload đoạn nào. Không mặc định mọi hàm `def` được gọi từ `async def` đều tự chạy trong thread pool.

Thread pool của framework, executor mặc định của `asyncio`, thread trong SDK và `gthread` có thể là những pool khác nhau. Đếm chúng riêng khi dự trù tài nguyên. Đừng tăng `--threads` để chữa một executor không liên quan đang bão hòa.

## 8. Chọn cấu hình bằng bằng chứng và giữ khả năng quay lại

### 8.1. Ghi một quyết định ngắn trước khi chỉnh số

Một ghi chú phát hành hữu ích cần có:

```text
Ứng dụng: HTTP WSGI, ORM và SDK đều đồng bộ.
Giả thuyết: thời gian chờ I/O chiếm phần lớn đường xử lý.
Lựa chọn ban đầu: worker có thread pool nhỏ, khai báo worker class rõ ràng.
Ràng buộc: RAM, CPU quota, số kết nối DB toàn cụm và replica khi deploy.
Cần quan sát: thời gian chờ pool, p95, lỗi timeout, CPU, RAM.
Quay lại: cấu hình trước đó và tiêu chí dừng thay đổi.
```

Một dịch vụ WebSocket có thể chọn ASGI ngay từ yêu cầu giao thức, nhưng vẫn cần ghi ngân sách kết nối dài, buffer và cách dọn khi client rời đi. Một dịch vụ HTTP async dùng SDK đồng bộ cần ghi rõ pool offload, không chỉ tên ASGI server.

### 8.2. Chọn thông số nhỏ và thay một trục mỗi lần

Quy trình lập luận:

1. Xác định entry point WSGI hay ASGI và các giao thức cần hỗ trợ.
2. Liệt kê đoạn chặn, thư viện async, công việc CPU và phần chạy nền.
3. Chọn worker class phù hợp; xác định thread pool và event loop nằm ở đâu.
4. Tính ngân sách theo toàn bộ replica, kể cả giai đoạn chuyển phiên bản.
5. Đặt deadline, giới hạn pool và chính sách khi hết khả năng tiếp nhận.
6. Khi có quy trình đánh giá riêng được cho phép, so sánh trong môi trường kiểm soát và giữ cấu hình quay lại.

Không thay số worker, số thread, pool DB và timeout cùng một lúc rồi kết luận tham số nào đã giúp. Bài này không yêu cầu chạy bài đo tải, gửi tải đến dịch vụ thật hay thay cấu hình production.

p95 là mốc mà 95% mẫu không vượt quá, không phải trung bình. Nên xem đồng thời thông lượng hoàn tất, độ trễ, tỷ lệ lỗi và thời gian chờ tài nguyên. Một cấu hình trả lỗi nhanh hơn không tự động tốt hơn chỉ vì thời gian phản hồi giảm.

### 8.3. Phân biệt các loại timeout

Timeout chờ pool, kết nối mạng, đọc dữ liệu, truy vấn và deadline toàn yêu cầu có mục đích khác nhau. Khi đặt ngân sách, tính cả thời gian retry; không để mỗi lần retry được cấp lại toàn bộ thời gian của yêu cầu ban đầu.

Ở Gunicorn, `timeout` gắn với việc worker im lặng và có thể bị khởi động lại; với worker không đồng bộ nó không đồng nghĩa thời gian tối đa của từng yêu cầu. `graceful_timeout` dành cho giai đoạn restart, còn keep-alive dành cho kết nối nhàn. Xem [Gunicorn Settings](https://gunicorn.org/reference/settings/#timeout).

Vì vậy, không dùng timeout giám sát tiến trình thay cho deadline nghiệp vụ. Khi phát hành, cần ngừng nhận việc mới, cho công việc đang chạy một khoảng kết thúc hữu hạn và đóng pool đúng vòng đời. Công việc cần bền vững phải có cơ chế phục hồi khi tiến trình không kết thúc kịp.

## Lỗi thường gặp và cách sửa

Đọc triệu chứng trước khi chọn nút chỉnh. Các giả thuyết dưới đây cần được xác nhận bằng log và số liệu được phép thu thập, không phải chẩn đoán chắc chắn chỉ từ một dấu hiệu.

| Biểu hiện hoặc cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| CPU cao, độ trễ tăng; tiếp tục thêm task async hoặc thread không giới hạn | Endpoint nặng CPU, quota nhỏ hoặc thư viện tự tạo nhiều thread; tăng đồng thời chỉ tăng tranh chấp | Xác định đoạn dùng CPU và quota; giới hạn công việc, cân nhắc tiến trình/tác vụ riêng với ngân sách hữu hạn |
| CPU thấp, chờ connection lâu; tăng web worker ngay | Truy vấn chậm hoặc transaction giữ lâu; mỗi worker mới lại nhân pool DB và có thể làm DB quá tải | Kiểm tra thời gian chờ pool/truy vấn, rút ngắn transaction, đặt timeout lấy connection; tính lại tổng pool cả khi deploy trước khi tăng worker |
| Các endpoint cùng chậm trên một ASGI worker; chỉ tăng keep-alive timeout | Lời gọi chặn hoặc đoạn CPU dài giữ loop; keep-alive không làm đoạn mã ấy nhường quyền | Dùng driver async cho I/O hoặc offload vào executor hữu hạn có timeout ở SDK; tách CPU dài khỏi loop |
| RAM tăng theo kết nối dài; vẫn nhận thêm kết nối mà không giới hạn buffer | Client chậm làm tích thông điệp hoặc trạng thái kết nối không được dọn; bộ nhớ có thể cạn | Đặt trần số thông điệp/byte đệm mỗi kết nối, chính sách ngắt client chậm và dọn trạng thái khi disconnect |
| Worker restart hoặc bị dừng; tắt mọi timeout để che triệu chứng | Thiếu RAM, healthcheck thất bại hoặc worker bị chặn; bỏ giám sát chỉ giữ tiến trình lỗi lâu hơn | Đối chiếu log dừng/restart, RAM và healthcheck; sửa rò rỉ/điểm chặn, giữ timeout hữu hạn và cấu hình graceful shutdown phù hợp |
| Tác vụ chạy trùng sau khi thêm worker; dùng biến toàn cục làm khóa toàn cụm | Scheduler hoặc startup side effect chạy ở mỗi tiến trình; RAM riêng không cung cấp khóa dùng chung | Tách scheduler khỏi web worker, lưu nhận việc bền vững và chống xử lý trùng bằng cơ chế dùng chung phù hợp nghiệp vụ |

## Bài thực hành

Các tình huống dưới đây độc lập và hoàn toàn giả định. Không cộng gộp tài nguyên giữa các tình huống, không cần chạy server hoặc tạo tải.

### Đề bài

**Bài 1 (A).** Một ứng dụng WSGI có ORM đồng bộ, nhiều thời gian chờ cơ sở dữ liệu và một client đã được nhà cung cấp xác nhận dùng chung an toàn giữa các thread. Nhóm đang cân nhắc `2 sync worker` và `1 gthread worker × 2 thread`. Hai phương án giống và khác nhau ở đâu? Vì sao chưa thể chọn chỉ từ số 2? Đầu ra: bảng so sánh số vị trí xử lý, chia sẻ RAM và cách ly tiến trình; liệt kê ít nhất ba kiểm tra còn thiếu để chọn.

**Bài 2 (B).** Một ứng dụng ASGI dùng driver async nhưng trong endpoint có lời gọi SDK đồng bộ mất tối đa 200 ms theo giả định đề bài. CPU thấp mà các endpoint khác trên cùng loop cũng bị trễ. Nên kiểm tra và thay đổi điều gì trước khi tăng worker? Đầu ra: một giả thuyết vị trí chặn, một phương án sửa và hai giới hạn phải giữ nếu dùng offload.

**Bài 3 (C).** Một dịch vụ có 3 replica, mỗi replica 2 web worker, mỗi worker có trần pool DB là 4 kết nối, đã gồm overflow. Dành riêng 6 kết nối cho tác vụ nền và quản trị. Tổng ngân sách là 36. Hãy tính trần dự trù bình thường và khi deploy chồng thêm 1 replica. Có nên kết luận phần dư là đủ cho mọi đợt tăng tải không? Đầu ra: hai phép tính, mức dư/vượt và một phương án điều chỉnh không tăng ngân sách DB.

**Bài 4 (D).** Một nhóm muốn dùng 8 thread WSGI để triển khai tính năng WebSocket chuẩn, đồng thời tạo một coroutine trong RAM để gửi thông báo quan trọng sau phản hồi. Có hai nhầm lẫn nào cần sửa? Đầu ra: quyết định kiến trúc ngắn, tách đường WebSocket khỏi xử lý thông báo bền vững và nêu cách tránh gửi trùng khi retry.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 (A).**

| Tiêu chí | `2 sync worker` | `1 gthread worker × 2 thread` |
| --- | --- | --- |
| Vị trí xử lý đồng bộ lý thuyết | 2 | 2 |
| RAM và trạng thái | Riêng từng tiến trình | Chia sẻ trong một tiến trình |
| Cách ly khi tiến trình chết | Worker còn lại có thể tiếp tục | Cả hai thread mất cùng tiến trình |

Cần thêm RAM thực tế, khả năng đồng thời an toàn của cả ORM/session, hành vi lỗi và giới hạn pool. Một client thread-safe không chứng minh toàn bộ ứng dụng thread-safe, nên số vị trí bằng nhau chưa đủ để chọn.

**Bài 2 (B).** Tìm điểm chặn loop và xác nhận SDK chạy ở đâu. Ưu tiên SDK async nếu có; nếu cần offload, giới hạn số công việc nhận vào executor và đặt timeout ở SDK, kèm cơ chế dọn tài nguyên. SDK gọi trực tiếp trên loop có thể giữ cả loop suốt thời gian chờ. Thêm worker có thể giảm phạm vi ảnh hưởng nhưng không sửa lời gọi chặn và có thể nhân số kết nối.

**Bài 3 (C).** Bình thường: `3 × 2 × 4 + 6 = 30` kết nối, dư 6. Khi chồng một replica: `4 × 2 × 4 + 6 = 38`, vượt ngân sách 2 kết nối. Phần dư bình thường không đủ ngay cả cho kịch bản deploy đã nêu. Một phương án trên giấy là giảm trần pool mỗi worker xuống 3: khi chồng replica cần `4 × 2 × 3 + 6 = 30`, dư 6. Phải đánh giá thêm thời gian chờ pool và các client khác trước khi áp dụng; phép tính không bảo đảm độ trễ khi tăng tải.

**Bài 4 (D).** Thêm thread không bổ sung giao thức WebSocket vào WSGI chuẩn. Cần stack hỗ trợ WebSocket phù hợp, thường là ASGI cho thiết kế mới. Coroutine trong RAM có thể mất khi worker dừng; thông báo quan trọng cần cơ chế lưu nhận việc và xử lý lại có kiểm soát, không dựa vào sự sống của web worker. Tách worker nhận thông báo từ hàng đợi bền vững; dùng mã thông báo duy nhất và cơ chế xử lý idempotent ở nơi gửi hoặc nơi nhận hỗ trợ. Retry không tự bảo đảm chỉ gửi một lần, nên phải xử lý cả trường hợp đã gửi nhưng chưa ghi nhận thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số kết nối keep-alive đang mở không cho biết số yêu cầu nghiệp vụ đang thực thi?
2. Vì sao `async def` chưa chứng minh đường xử lý không chặn event loop?
3. `--threads 4` của Gunicorn có giới hạn mọi thread của worker ASGI, SDK và framework không?
4. Điều gì có thể xảy ra với hàm đồng bộ trong thread khi coroutine chờ `to_thread` bị hủy?
5. Vì sao timeout giám sát worker không thay thế deadline truy vấn hoặc deadline nghiệp vụ?
6. Có thể thay thời gian trung bình bằng p95 trong `L = λ × R` rồi coi là phép tính trung bình chính xác không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không phải kết nối nào cũng có yêu cầu đang chạy: keep-alive có thể nhàn; HTTP/2 lại có thể có nhiều stream trên một socket. Cần đo đúng đơn vị yêu cầu đang thực thi thay vì đếm socket.
2. Thân hàm vẫn có thể gọi SDK đồng bộ hoặc tính toán dài không nhường. Loop chỉ phục vụ task khác khi task hiện tại thực sự nhường quyền; từ khóa khai báo không tự chuyển đoạn chặn sang thread.
3. Không. Thiết lập này dành cho `gthread`; executor của `asyncio`, pool framework và thread nội bộ SDK có thể độc lập. Phải cấu hình và lập ngân sách từng pool thay vì suy từ một tham số.
4. Hàm đồng bộ đã chạy có thể vẫn tiếp tục dù coroutine không còn chờ nó. Cần timeout ở driver/SDK và cơ chế dọn phù hợp vì hủy coroutine không cưỡng bức dừng thread an toàn.
5. Giám sát worker xét sức sống của tiến trình theo server/worker class, không phải hợp đồng thời gian cho từng thao tác. Deadline nghiệp vụ phải tính toàn bộ chờ, thực thi và retry của yêu cầu.
6. Không. Quan hệ nêu trong bài dùng các giá trị trung bình trong cùng ranh giới hệ thống ổn định; p95 là phân vị. Có thể theo dõi p95 để đánh giá trải nghiệm nhưng không đánh tráo nó thành trung bình trong phép tính này.

</details>

## Checklist trước khi xuất bản

- [ ] Entry point được xác định là WSGI hay ASGI và khớp worker class đã chọn.
- [ ] Các giao thức HTTP, WebSocket hoặc streaming cần dùng được hỗ trợ toàn tuyến.
- [ ] Mỗi lời gọi SDK/driver đồng bộ trong đường async đã có cách xử lý không chặn loop phù hợp.
- [ ] Số worker/thread và mọi pool offload có trần; công việc chờ cũng được giới hạn.
- [ ] Session/connection tuân thủ quy tắc thread safety và được trả lại khi lỗi hoặc hủy.
- [ ] Trần kết nối DB đã tính toàn bộ replica, overflow và phần deploy chồng, không vượt ngân sách.
- [ ] Ngân sách CPU/RAM dựa trên quota thực tế, tính cả buffer kết nối dài và tiến trình con.
- [ ] Timeout driver, deadline yêu cầu và thời gian graceful shutdown được tách rõ, đều hữu hạn.
- [ ] Tác vụ cần bền vững không chỉ sống trong RAM web worker; retry có cách chống xử lý trùng.
- [ ] Lệnh demo chỉ bind loopback; việc xác nhận chức năng không bị mô tả thành bằng chứng chịu tải.
- [ ] Phiên bản server đã khóa được đối chiếu tài liệu chính thức; có cấu hình quay lại và tiêu chí dừng thay đổi.

## Kết luận

Chọn giao thức và worker class trước khi chọn số lượng. Dùng thread để chồng lấp những thao tác I/O đồng bộ phù hợp; dùng event loop cho I/O hợp tác và giao thức có thời gian sống dài; tách hoặc giới hạn công việc CPU và tác vụ cần bền vững. Mọi lựa chọn đều phải nằm trong ngân sách CPU, RAM, connection pool và hàng đợi của **toàn bộ** lần triển khai. Cấu hình tốt là cấu hình giải thích được, kiểm chứng được trong phạm vi được phép và có đường quay lại khi giả thuyết không đúng.

## Tài liệu tham khảo

- [PEP 3333: Python Web Server Gateway Interface](https://peps.python.org/pep-3333/)  
  Tra giao diện WSGI, iterable `bytes`, `wsgi.multithread` và `wsgi.multiprocess`.
- [Đặc tả ASGI 3.0](https://asgi.readthedocs.io/en/latest/specs/main.html)  
  Tra callable bất đồng bộ, scope và thông điệp giữa server với ứng dụng.
- [Gunicorn Settings](https://gunicorn.org/reference/settings/)  
  Tra `worker_class`, phạm vi `threads`, timeout giám sát worker và graceful restart theo phiên bản.
- [Uvicorn Settings](https://uvicorn.dev/settings/)  
  Tra `workers`, `lifespan`, `limit-concurrency`, HTTP 503 và các tùy chọn chạy trực tiếp.
- [Uvicorn Deployment](https://uvicorn.dev/deployment/)  
  Tra mô hình `spawn`, tích hợp Gunicorn, cảnh báo `uvicorn.workers` deprecated và giới hạn chuyển đổi tùy chọn CLI.
