# Hiểu giới hạn khi bọc hoặc chuyển tiếp ứng dụng giữa WSGI và ASGI

> **Trọng tâm bài học:** Phân biệt khả năng mà adapter WSGI/ASGI có thể ánh xạ với khả năng phải giữ ở ứng dụng và hạ tầng gốc. **Nguyên tắc cốt lõi:** Bọc giao diện không biến I/O đồng bộ thành bất đồng bộ; mỗi tuyến phải có hợp đồng về giao thức, tài nguyên và vòng đời được kiểm chứng riêng.

## Mục tiêu học tập

- Phân biệt chuyển đổi giao diện trong cùng tiến trình với chuyển tiếp HTTP giữa hai dịch vụ.
- Giải thích vì sao WSGI được bọc bởi ASGI vẫn tiêu thụ năng lực xử lý đồng bộ.
- Liệt kê giới hạn về WebSocket, lifespan, streaming, hủy yêu cầu và trạng thái gắn với luồng của một phương án ghép.
- Chọn được phép thử ngoại tuyến phù hợp thay vì chỉ nhìn mã trạng thái `200`.
- Đề xuất đường chuyển đổi có thể quay lui, với phạm vi và điều kiện chấp nhận rõ ràng.

## Bài toán: chạy được chưa có nghĩa là giữ nguyên mọi khả năng

Một dịch vụ Python cũ cung cấp trang quản trị qua WSGI. Nhóm phát triển muốn bổ sung API bất đồng bộ và một kênh cập nhật thời gian thực, nhưng không muốn viết lại trang quản trị ngay. Có hai hướng dễ nhầm với nhau: đặt ứng dụng WSGI trong một bộ chuyển đổi ASGI, hoặc giữ hai máy chủ riêng rồi phân tuyến ở phía trước. Cả hai đều có thể hữu ích; không hướng nào tự biến mã xử lý đồng bộ thành mã bất đồng bộ.

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python: lựa chọn điểm vào của dịch vụ web, quản lý phụ thuộc của bộ chuyển đổi, giữ đúng vòng đời kết nối cơ sở dữ liệu, đánh giá tác vụ nền và đặt điều kiện kiểm thử trước khi đóng gói phát hành. Trọng tâm là **những gì được bảo toàn, bị thay đổi hoặc không thể đi qua ranh giới giao diện**, không phải cấu hình một máy chủ cụ thể.

Kiến thức đầu vào: hàm Python, iterator, `async`/`await`, HTTP request/response và khái niệm process, thread, event loop. Các ví dụ chỉ dùng dữ liệu giả nhỏ trong bộ nhớ, không cần mở cổng mạng hay truy cập dịch vụ thật.

## 1. Hai hợp đồng khác nhau ở đâu?

### 1.1. WSGI là lời gọi đồng bộ và một iterable phản hồi

Hình dạng thường gặp:

```python
def application(environ, start_response):
    body = b"ok"
    start_response("200 OK", [
        ("Content-Type", "text/plain"),
        ("Content-Length", str(len(body))),
    ])
    return [body]
```

Ứng dụng nhận dữ liệu yêu cầu qua `environ`, đọc body từ `wsgi.input`, gọi `start_response`, rồi trả về iterable sinh các khối `bytes`. Nếu iterable có `close()`, bên phục vụ phải gọi nó khi hoàn tất hoặc kết thúc sớm. WSGI có thể sinh phản hồi từng phần; không được đồng nhất WSGI với việc bắt buộc gom toàn bộ phản hồi vào RAM. Đây là hợp đồng của [PEP 3333](https://peps.python.org/pep-3333/).

### 1.2. ASGI là lời gọi bất đồng bộ với luồng sự kiện

Hình dạng ASGI 3:

```python
async def application(scope, receive, send):
    if scope["type"] != "http":
        raise ValueError("This minimal example supports HTTP only")
    await send({"type": "http.response.start", "status": 204, "headers": []})
    await send({"type": "http.response.body", "body": b""})
```

`scope` mô tả ngữ cảnh giao thức; `receive` nhận sự kiện; `send` gửi sự kiện. Scope HTTP tương ứng một yêu cầu, không phải toàn bộ thời gian sống của kết nối TCP keep-alive. Scope WebSocket có thời gian sống khác. `http`, `websocket` và `lifespan` không phải ba URL, mà là những loại giao thức ứng dụng phải phân biệt. Xem [đặc tả nền ASGI 3.0](https://asgi.readthedocs.io/en/stable/specs/main.html).

Một bộ chuyển đổi không chỉ sửa số đối số của hàm. Nó còn phải đổi cách biểu diễn dữ liệu, điều phối nơi thực thi, đợi bên kia và chuyển trạng thái kết thúc. Vì vậy, hai biểu thức sau không tương đương:

```text
Đổi giao diện gọi ứng dụng ≠ viết lại cách ứng dụng làm I/O
Chuyển async function thành sync callable ≠ chuyển cả giao thức ASGI thành WSGI
```

`sync_to_async` và `async_to_sync` là cầu nối lời gọi hàm, không tự xây `environ`, dịch header hay quản lý đầy đủ sự kiện HTTP. Muốn bọc ứng dụng phải dùng adapter dành cho giao thức, thay vì chỉ đặt một decorator quanh điểm vào. Sự phân biệt này cũng được phản ánh trong [các nhóm tiện ích của asgiref](https://github.com/django/asgiref).

## 2. Bọc trong tiến trình và chuyển tiếp qua mạng

### 2.1. Bọc bằng adapter

```mermaid
flowchart TD
    S["Máy chủ ASGI"] --> R["Router theo scope và tuyến"]
    R -->|HTTP cũ| A["Adapter WSGI sang ASGI"]
    A --> T["Executor chạy mã đồng bộ"]
    T --> L["Ứng dụng WSGI và thư viện đồng bộ"]
    R -->|HTTP mới hoặc WebSocket| N["Ứng dụng ASGI gốc"]
    R -->|lifespan| V["Lớp quản lý vòng đời được cấu hình riêng"]
```

Sơ đồ là phương án phân trách nhiệm, không phải cam kết router tự truyền lifespan cho mọi ứng dụng con. Nhánh WSGI chỉ nhận HTTP đã được định tuyến; tài nguyên async thuộc lớp quản lý vòng đời được chọn rõ ràng.

Mũi tên trong tên “WSGI → ASGI” chỉ việc **ứng dụng đầu vào WSGI được trình bày ra ngoài như một ứng dụng ASGI**. Máy chủ phía ngoài gọi ASGI; adapter phía trong gọi WSGI. Hãy ghi rõ cả “ứng dụng gốc” và “giao diện phía ngoài” để tránh chọn nhầm chiều.

Ở chiều ngược lại:

```text
WSGI server
    → adapter ASGI → WSGI
        → phần HTTP tương thích của ứng dụng ASGI
```

Hai ứng dụng chia sẻ tài nguyên tiến trình khi được ghép trong cùng worker. Lỗi nghiêm trọng, mức dùng bộ nhớ hoặc tắc nghẽn tài nguyên của một nhánh có thể ảnh hưởng nhánh còn lại. Đổi lại, việc triển khai ban đầu có thể ít thành phần hơn.

### 2.2. Chuyển tiếp HTTP hoặc phân tuyến đến hai dịch vụ

```text
Bộ phân tuyến phía trước
    ├── /admin/*  → WSGI server → ứng dụng quản trị cũ
    └── /api/*    → ASGI server → API mới
```

Đây là ghép dịch vụ qua giao thức mạng, không phải đổi callable. Mỗi dịch vụ có worker, phụ thuộc và vòng đời riêng. Nếu cần WebSocket, tuyến đó phải đi tới dịch vụ và các tầng trung gian hỗ trợ WebSocket; đẩy nó đến nhánh WSGI không giải quyết được sự khác biệt giao thức.

Có thể triển khai bộ chuyển tiếp ngay trong một ứng dụng ASGI, nhưng khi đó ứng dụng ấy trở thành một HTTP client ở phía đi ra. Nó phải quản lý pool kết nối, hạn chờ, streaming, đóng phản hồi khi khách rời đi và quy tắc chuyển tiếp header. Nếu dùng HTTP client đồng bộ ngay trên event loop, chính lớp chuyển tiếp có thể trở thành điểm nghẽn.

| Tiêu chí | Adapter cùng tiến trình | Hai dịch vụ sau bộ phân tuyến |
|---|---|---|
| Ranh giới | Lời gọi Python và chuyển đổi giao diện | Giao tiếp mạng |
| Phụ thuộc | Cần tương thích trong môi trường chạy chung | Có thể tách môi trường và lockfile |
| Tăng năng lực nhánh cũ/mới | Có thể bị ràng buộc bởi worker chung | Có thể tăng riêng từng nhóm worker |
| Truyền trạng thái | Cần hiểu thread, context và cơ chế middleware | Cần hợp đồng header/token; không truyền đối tượng Python |
| Chi phí bổ sung | Chuyển ngữ cảnh và hàng đợi nội bộ | Kết nối, truyền dữ liệu và vận hành nhiều dịch vụ |
| Quay lui | Khôi phục entry point hoặc cách ghép cũ | Khôi phục tuyến về dịch vụ trước đó |

Đây là bảng cân nhắc kiến trúc, không phải kết luận rằng một cách luôn nhanh hơn. Một lớp proxy cũng có thể buffer dữ liệu và giữ kết nối lâu; tách tiến trình không tự loại bỏ giới hạn tài nguyên.

## 3. Ma trận khả năng qua ranh giới

Bảng dưới mô tả kỳ vọng thiết kế. “Có thể” luôn cần đối chiếu với adapter, framework và phiên bản cụ thể.

| Khả năng cần giữ | WSGI gốc bọc thành ASGI | ASGI gốc bọc thành WSGI |
|---|---|---|
| HTTP request/response thông thường | Thường phù hợp với mục tiêu chuyển tiếp | Phần HTTP có thể được ánh xạ |
| Mã I/O đồng bộ bên trong | Vẫn đồng bộ, phải bố trí nơi chạy phù hợp | WSGI worker vẫn có thể phải chờ lời gọi hoàn tất |
| WebSocket ASGI nguyên bản | Không được sinh ra cho ứng dụng WSGI | Không biểu diễn được bằng hợp đồng WSGI chuẩn |
| Lifespan ASGI | Không có callback WSGI tương đương | Không được mặc định coi là tự động hoạt động |
| Streaming phản hồi | Có thể giữ một phần; phụ thuộc đường dữ liệu | Có thể giữ một phần; phụ thuộc hàng đợi và worker |
| Streaming request theo sự kiện | Có thể bị chuyển thành stream đọc đồng bộ hoặc buffer | Nguồn đầu vào vẫn là `wsgi.input` và khả năng của WSGI server |
| Sự kiện ngắt kết nối/hủy | Không tương đương với dừng ngay hàm đồng bộ | Không suy ra đầy đủ ngữ nghĩa chỉ từ iterable WSGI |
| Extension riêng của máy chủ | Phải xác minh riêng | Phải xác minh riêng |

Cơ sở của giới hạn giao thức là WSGI gắn với chu kỳ HTTP request/response, còn ASGI mô tả cả giao thức dựa trên sự kiện. Bọc ứng dụng không thay đổi hợp đồng mà ứng dụng gốc hiểu. [Đặc tả ASGI](https://asgi.readthedocs.io/en/stable/specs/main.html) xác định sự khác biệt này.

**Không suy luận sai về HTTP/2:** một bộ phục vụ phía trước có thể tiếp nhận HTTP/2 rồi ánh xạ các yêu cầu phù hợp tới ứng dụng WSGI. Điều đó không làm ứng dụng WSGI điều khiển được từng đặc tính của tầng truyền tải. Cần tách khả năng của máy chủ với khả năng mà giao diện ứng dụng cung cấp.

**Không suy luận sai về SSE:** Server-Sent Events dùng phản hồi HTTP kéo dài, không phải WebSocket. Một đường WSGI streaming có thể phục vụ SSE trong cấu hình thích hợp, nhưng có thể giữ một slot xử lý lâu. Câu hỏi đúng là chi phí và độ trễ từng phần trên toàn tuyến, không chỉ tên giao diện.

## 4. Giới hạn thực thi: event loop rảnh không đồng nghĩa nhánh WSGI rảnh

### 4.1. Adapter chuyển nơi chờ, không xóa việc chờ

Khi gọi thư viện đồng bộ trong một thread, thời gian chờ cơ sở dữ liệu vẫn tồn tại. Event loop có thể phục vụ công việc khác, nhưng thread hoặc slot dành cho nhánh WSGI còn bận. Các yêu cầu mới có thể phải xếp hàng.

Ngoài ra, không phải adapter nào cũng dùng cùng số thread hoặc cùng cách phân phối công việc. `WsgiToAsgi` trong mã nguồn asgiref 3.8.1 dùng `sync_to_async` cho phần chạy WSGI. Chế độ nhạy với luồng của cầu nối này có thể chọn executor một luồng trong một số ngữ cảnh; không nên mặc định rằng cứ có nhiều coroutine là có nhiều lời gọi WSGI chạy song song. Đối chiếu [cơ chế chọn executor ở asgiref 3.8.1](https://raw.githubusercontent.com/django/asgiref/3.8.1/asgiref/sync.py).

Ngược lại, tài liệu do dự án a2wsgi công bố mô tả `WSGIMiddleware` với các tham số điều chỉnh `workers` và `send_queue_size`. Đây là tính chất của adapter đó, không phải lời hứa chung của ASGI. [Tài liệu a2wsgi 1.10.3](https://pypi.org/project/a2wsgi/1.10.3/).

### 4.2. Ước lượng một giới hạn đơn giản

Tình huống giả định độc lập: nhánh đồng bộ có đúng 4 slot thật sự có thể hoạt động song song; mỗi yêu cầu chiếm slot 0,12 giây. Bỏ qua mọi chi phí khác:

```text
Trần lý tưởng của nhánh = số slot / thời gian chiếm slot
                       = 4 / 0,12
                       ≈ 33,3 yêu cầu/giây
```

Nếu mỗi yêu cầu mất 0,8 giây thì cùng giả định cho kết quả `4 / 0,8 = 5 yêu cầu/giây`. Đây chỉ là mô hình minh họa, không phải số đo của thư viện. Nó không tính hàng đợi, tranh chấp khóa, pool cơ sở dữ liệu hay nhiều process.

Nếu adapter thực tế tuần tự hóa lời gọi WSGI, giả định “4 slot” đã sai ngay từ đầu. Nếu chỉ có 2 kết nối cơ sở dữ liệu phục vụ được loại công việc đó, tăng thread cũng không bảo đảm tăng thông lượng. Cần đo riêng thời gian xếp hàng và thời gian xử lý để biết nút thắt ở đâu.

### 4.3. Cơ sở dữ liệu và ngữ cảnh không tự an toàn

Một connection hoặc session tạo ở thread A có thể không dùng được ở thread B. Một pool async tạo trong event loop A có thể không dùng được trong loop B. Adapter không phải giấy phép chia sẻ các đối tượng đó tùy ý.

Nguyên tắc thiết kế cho ứng dụng ghép:

- Tạo, dùng và giải phóng session theo mô hình mà thư viện cơ sở dữ liệu hỗ trợ.
- Đặt ranh giới giao dịch trong một đơn vị công việc rõ ràng; không truyền connection sống qua nhiều cầu nối.
- Truyền mã định danh hoặc dữ liệu đơn giản thay vì request object hay session object giữa các lớp.
- Kiểm chứng request ID, thông tin xác thực và context trong chính tổ hợp middleware đang dùng.
- Không tắt cơ chế nhạy với luồng chỉ vì muốn tăng tốc mà chưa xác minh các thư viện bên trong.

Một cầu nối có thể hỗ trợ truyền `contextvars`, nhưng điều đó không chứng minh mọi `threading.local`, biến toàn cục hoặc proxy request của framework đều có cùng ngữ nghĩa. Hãy kiểm tra riêng từng loại trạng thái, nhất là khi mã cũ từng dựa vào giả định “mọi thứ nằm cùng một thread”.

## 5. Giới hạn đường dữ liệu: buffer, streaming và thông tin bị thu hẹp

### 5.1. Request body có thể được nhận hết trước khi vào mã cũ

Một số adapter chuyển sự kiện body ASGI thành đối tượng đọc đồng bộ. Trong mã nguồn `WsgiToAsgi` của asgiref 3.8.1, adapter nhận hết chuỗi `http.request` vào tệp tạm có cơ chế spool trước khi gọi ứng dụng WSGI. Vì vậy, không được dùng chính đường này để khẳng định mã cũ có thể xử lý ngay từng mẩu upload vừa đến. Đây là chi tiết của phiên bản được đối chiếu, không phải yêu cầu bắt buộc của mọi adapter. [Mã nguồn WsgiToAsgi 3.8.1](https://raw.githubusercontent.com/django/asgiref/3.8.1/asgiref/wsgi.py).

Hệ quả thiết kế là cần hỏi: dữ liệu chờ ở đâu, thuộc ngân sách tài nguyên nào, được giải phóng khi nào? Dùng tệp tạm không đồng nghĩa “không có chi phí”; dung lượng đĩa tạm và thời gian I/O cũng là tài nguyên của dịch vụ.

### 5.2. Response streaming có nhiều tầng

Một generator WSGI sinh ba khối không chứng minh khách nhận được ba lần cập nhật kịp thời. Giữa generator và khách có thể có adapter, hàng đợi, middleware nén và bộ chuyển tiếp. Mỗi tầng có thể làm thay đổi cách gom hoặc đẩy dữ liệu.

Backpressure là việc bên tiêu thụ chậm khiến bên tạo dữ liệu phải giảm nhịp hoặc chờ. Nếu một tầng chỉ nối thêm dữ liệu vào hàng đợi không giới hạn, nó có thể che giấu sự chậm trễ cho tới khi tài nguyên cạn. Nếu hàng đợi có giới hạn, bộ nhớ dễ kiểm soát hơn, nhưng producer hoặc thread có thể bị giữ lâu hơn.

Với endpoint tải tệp hoặc SSE, tiêu chí chấp nhận nên bao gồm thời gian đến khối đầu, tiến độ các khối tiếp theo, mức tài nguyên khi phía nhận chậm và việc đóng nguồn dữ liệu khi không còn người nhận. Không đánh đồng ranh giới khối trong Python với ranh giới gói mạng.

### 5.3. Header và đường dẫn không chỉ là phép đổi tên

WSGI dùng các khóa môi trường dạng CGI, trong khi ASGI biểu diễn header bằng danh sách cặp byte. Việc chuyển sang cấu trúc chỉ có một giá trị cho mỗi tên có thể làm mất thông tin. Đặc biệt, không được gom nhiều `Set-Cookie` thành một giá trị phân tách bằng dấu phẩy. ASGI cũng phân biệt `path`, `raw_path`, `query_string` và `root_path`; không nên tự suy rằng mọi giá trị gốc đều khôi phục được sau một vòng chuyển đổi. [Đặc tả HTTP của ASGI](https://asgi.readthedocs.io/en/stable/specs/www.html).

Một bộ kiểm tra tương thích nên dùng dữ liệu vô hại như:

- Đường dẫn ASCII dưới tiền tố `/legacy`, rồi thêm một ca tên có dấu.
- Query có hai giá trị cùng tên, chẳng hạn hai bộ lọc sản phẩm.
- Hai cookie phản hồi độc lập.
- Yêu cầu `HEAD`, phản hồi rỗng và phản hồi không có `Content-Length` khi hợp lệ.
- URL chuyển hướng phải giữ đúng scheme và tiền tố công khai.

Khi chuyển tiếp qua proxy, cần định nghĩa ai chịu trách nhiệm bỏ hoặc giữ tiền tố, xác định scheme và diễn giải thông tin từ proxy đáng tin cậy. Không sửa `root_path` hoặc `SCRIPT_NAME` theo kiểu thử cho tới khi hết lỗi: hãy ghi rõ đường dẫn công khai và đường dẫn mà ứng dụng con phải nhìn thấy.

## 6. Vòng đời, ngắt kết nối và tác vụ nền

### 6.1. Không có sự tương ứng tự nhiên cho lifespan trong WSGI

ASGI lifespan dành cho khởi tạo và đóng tài nguyên trong ngữ cảnh event loop xử lý yêu cầu. Ví dụ điển hình là pool async. Các tài nguyên đó cần được tạo và sử dụng trong vòng đời phù hợp; đặc tả yêu cầu xem xét từng event loop và từng process, không chỉ một lần cho cả hệ thống. [ASGI Lifespan Protocol](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

Ở chiều WSGI → ASGI, adapter HTTP có thể không nhận scope lifespan. Ở chiều ASGI → WSGI, ứng dụng gốc có thể trông chờ startup để tạo pool nhưng môi trường WSGI không tự cung cấp chuỗi sự kiện đó. Một thư viện có thể bổ sung cơ chế riêng, nhưng phải được xác minh và tích hợp rõ ràng.

Vì vậy:

- Không trả startup thành công nếu việc khởi tạo tài nguyên bắt buộc chưa thành công.
- Không tắt lifespan để che lỗi rồi coi ứng dụng đã sẵn sàng.
- Không mặc định startup của router ngoài đã khởi động mọi ứng dụng con.
- Xác định ai đóng pool, client và executor khi dừng worker.

Trong một hệ ghép, nên chỉ có một lớp chịu trách nhiệm điều phối vòng đời của mỗi tài nguyên, thay vì nhiều wrapper cùng khởi tạo hoặc cùng đóng nó.

### 6.2. Hủy coroutine không đồng nghĩa dừng hàm đồng bộ

Khách rời kết nối, hạn chờ hết và ứng dụng hoàn tất là ba sự kiện khác nhau. Một hàm đang chặn trong thread có thể vẫn tiếp tục sau khi bên ngoài không còn đợi kết quả. Không dùng việc hủy lớp async như bằng chứng rằng giao dịch bên dưới đã rollback hoặc một thao tác ghi chưa xảy ra.

Với công việc có tác dụng phụ, cần quy tắc nghiệp vụ riêng: giao dịch ngắn, timeout của thư viện I/O, thao tác có thể nhận biết yêu cầu lặp và đường phục hồi khi kết quả chưa rõ. Adapter không thay thế những quy tắc đó.

Lỗi trước khi gửi phản hồi và lỗi sau khi đã bắt đầu gửi phản hồi cũng khác nhau. Sau khi header đã được chuyển đi, không thể coi như chưa gửi gì để tùy ý thay bằng một phản hồi hoàn toàn mới. Kiểm thử cần quan sát cả kết thúc body và giải phóng tài nguyên, không chỉ status đầu tiên.

### 6.3. Tác vụ sau phản hồi không phải hàng đợi bền vững

Một số framework cho phép thực hiện công việc sau khi gửi body. Qua adapter, thời điểm hoàn tất phía WSGI và thời điểm coroutine ASGI kết thúc có thể khác nhau. Với `ASGIMiddleware`, tài liệu a2wsgi 1.10.3 mô tả việc chờ phần công việc nền; `wait_time` giới hạn khoảng chờ sau phản hồi và khi hết thời gian thư viện thử hủy tác vụ. Đây **không phải** timeout tổng cho mọi giai đoạn của request. [Tài liệu phát hành a2wsgi 1.10.3](https://pypi.org/project/a2wsgi/1.10.3/).

Nếu công việc phải được thực hiện ngay cả khi worker web khởi động lại, hãy thiết kế một hàng đợi công việc bền vững cùng trạng thái xử lý phù hợp. Việc đổi WSGI sang ASGI không tự tạo ra cam kết giao hàng, retry hoặc lưu trữ kết quả.

## 7. Sản phẩm mẫu: bọc một ứng dụng WSGI nhỏ và kiểm tra ngoại tuyến

Đoạn sau minh họa API `WsgiToAsgi`, đối chiếu với asgiref 3.8.1. Phiên bản này là mốc đọc mã nguồn, không phải khẳng định đó là bản mới nhất hay khuyến nghị dùng nguyên phiên bản cho sản xuất. Dự án thật cần khóa phiên bản được hỗ trợ và kiểm tra lại hợp đồng khi thay phụ thuộc.

Ứng dụng chỉ phục vụ dữ liệu học tập nhỏ, giới hạn nội dung mà nó đọc ở 16 byte. Nó không có cơ sở dữ liệu, không có tác vụ nền và không có phần khởi tạo tài nguyên async.

```python
from asgiref.wsgi import WsgiToAsgi


def legacy_app(environ, start_response):
    size = int(environ.get("CONTENT_LENGTH") or "0")
    if not 0 <= size <= 16:
        body = b"too large"
        status = "413 Content Too Large"
    else:
        body = b"echo:" + environ["wsgi.input"].read(size)
        status = "200 OK"

    start_response(status, [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Set-Cookie", "theme=light; Path=/"),
        ("Set-Cookie", "view=compact; Path=/"),
    ])
    return [body]


asgi_app = WsgiToAsgi(legacy_app)
```

Giới hạn trong `legacy_app` không phải giới hạn upload đầy đủ của toàn hệ thống: với adapter nhận body trước, tài nguyên có thể đã được tiêu thụ trước khi ứng dụng kiểm tra `size`. Ví dụ cố ý không trình bày nó như một lớp kiểm soát đầu vào sản xuất.

### Bộ kiểm tra trong bộ nhớ và đầu ra nghiệm thu

Đặt đoạn này cùng ngữ cảnh mã ở trên để đọc luồng xử lý. Nó mô phỏng đúng hai sự kiện request, tổng cộng 4 byte; không khởi chạy HTTP server, không gọi mạng và không dùng dữ liệu thật. Mã được cung cấp để học và tự kiểm tra trong môi trường riêng, không phải báo cáo một lần thực thi hay benchmark.

```python
import asyncio
from collections import deque


async def check_http_roundtrip():
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/echo",
        "raw_path": b"/echo",
        "root_path": "",
        "query_string": b"",
        "headers": [
            (b"host", b"example.invalid"),
            (b"content-type", b"text/plain"),
            (b"content-length", b"4"),
        ],
        "server": ("example.invalid", 80),
        "client": ("127.0.0.1", 12345),
    }
    incoming = deque([
        {"type": "http.request", "body": b"pi", "more_body": True},
        {"type": "http.request", "body": b"ng", "more_body": False},
    ])
    outgoing = []

    async def receive():
        if not incoming:
            raise AssertionError("Unexpected receive in this bounded case")
        return incoming.popleft()

    async def send(event):
        outgoing.append(dict(event))

    await asyncio.wait_for(asgi_app(scope, receive, send), timeout=2.0)

    starts = [e for e in outgoing if e["type"] == "http.response.start"]
    chunks = [e for e in outgoing if e["type"] == "http.response.body"]
    assert not incoming
    assert len(starts) == 1
    assert outgoing[0]["type"] == "http.response.start"
    assert starts[0]["status"] == 200
    assert b"".join(e.get("body", b"") for e in chunks) == b"echo:ping"
    assert chunks and not chunks[-1].get("more_body", False)
    cookies = [v for k, v in starts[0]["headers"] if k.lower() == b"set-cookie"]
    assert cookies == [b"theme=light; Path=/", b"view=compact; Path=/"]


# Điểm gọi tùy chọn trong bài tự kiểm tra riêng:
# asyncio.run(check_http_roundtrip())
```

Kỳ vọng khi hợp đồng được đáp ứng: body hai phần trở thành dữ liệu mà WSGI đọc được; phản hồi có một lần bắt đầu, nội dung `echo:ping`, hai cookie riêng và dấu kết thúc body. Thời hạn 2 giây chỉ ngăn bài tự kiểm tra chờ vô hạn ở lớp coroutine, không chứng minh có thể cưỡng bức dừng mọi thread bên trong.

Phép thử này **không** xác nhận WebSocket, lifespan, tải lớn, số yêu cầu song song, cookie request lặp của HTTP/2, đóng iterable tùy chỉnh hay hành vi của proxy. Không có socket thật nên cũng không chứng minh độ trễ streaming mà khách ngoài mạng quan sát.

### Phân tích thiết kế và trường hợp biên

Đầu vào cụ thể là `POST /echo`, hai phần `b"pi"` và `b"ng"`, tổng 4 byte; đầu ra là chuỗi sự kiện phản hồi HTTP chứa `echo:ping` và hai `Set-Cookie`. Hai khối mã trên ghép thành một ví dụ hoàn chỉnh khi có phụ thuộc asgiref; không cần thêm máy chủ hoặc HTTP client. Các assertion mô tả tiêu chí nghiệm thu, không phải kết quả đã chạy trong bài.

1. **Chọn đúng adapter giao thức:** `WsgiToAsgi` đảm nhiệm `environ`, `start_response` và sự kiện ASGI; dùng riêng `sync_to_async` sẽ thiếu các bước ánh xạ đó.
2. **Giữ header dưới dạng danh sách:** hai cookie được ghi và kiểm tra riêng, tránh mất một giá trị khi đổi thành dictionary.
3. **Giới hạn fixture và quan sát kết thúc:** chỉ hai sự kiện, 4 byte và một hạn chờ hữu hạn; kiểm tra body đã kết thúc chứ không chỉ có status. Cách này tách tính đúng đắn của hợp đồng khỏi phép đo tải hay mạng.

**Biên của cùng kịch bản:** nếu fixture có đúng 17 byte, khai báo `Content-Length: 17`, ứng dụng mẫu chọn `413` với body `b"too large"` thay vì đọc body tại lớp WSGI. Tuy nhiên asgiref 3.8.1 đã nhận body trước khi gọi nó, nên phép thử này chỉ xác nhận nhánh nghiệp vụ của mẫu, không chứng minh giới hạn tiếp nhận upload. Mẫu chỉ giả định độ dài khai báo hợp lệ do lớp HTTP cung cấp; khi mở rộng xử lý dữ liệu lỗi, phải có quy tắc riêng thay vì để `int()` phát sinh ngoại lệ ngoài ý muốn.

## 8. Chiều ASGI → WSGI: dùng được phần HTTP, không giữ nguyên cả nền tảng

Ví dụ độc lập sau chỉ tạo một điểm vào WSGI cho ứng dụng ASGI HTTP tối giản. API và ý nghĩa `wait_time` được đối chiếu với tài liệu a2wsgi 1.10.3 đã dẫn; không dùng đoạn này để kết luận tương thích cho một framework có startup, WebSocket hoặc tài nguyên phức tạp.

```python
from a2wsgi import ASGIMiddleware


async def asgi_http(scope, receive, send):
    if scope["type"] != "http":
        raise ValueError("This demonstration supports HTTP only")
    body = b"asgi-ok"
    await send({
        "type": "http.response.start",
        "status": 200,
        "headers": [
            (b"content-type", b"text/plain"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
    })
    await send({"type": "http.response.body", "body": body})


wsgi_app = ASGIMiddleware(asgi_http, wait_time=1.0)
```

Điểm khác với một ứng dụng ASGI thực tế là đoạn này không cần lifespan, không đọc body và không có công việc sau phản hồi. Vì thế, một kiểm tra HTTP thành công cho đoạn mẫu có giá trị hẹp. Nếu thay `asgi_http` bằng một API dựa vào pool async khởi tạo lúc startup, cần giải quyết vòng đời trước khi cân nhắc phát hành.

Ngoài ra, WSGI worker đang phục vụ iterable không được coi là đã rảnh chỉ vì coroutine bên trong dùng `await`. Adapter có thể tổ chức event loop ở nơi khác, nhưng năng lực phục vụ phía WSGI vẫn do mô hình worker và đường chờ thực tế quyết định.

## 9. Thiết kế kiểm tra tương thích trước khi phát hành

Nên lập một bảng hợp đồng cho từng tuyến, chẳng hạn “trang quản trị HTTP ngắn”, “tải báo cáo”, “kênh cập nhật”. Không ghi chung rằng toàn bộ ứng dụng “đã hỗ trợ ASGI” khi mới thử một URL.

| Ca kiểm tra ngoại tuyến | Dữ liệu giả có giới hạn | Điều cần quan sát |
|---|---|---|
| HTTP cơ bản | Body 0 byte và 4 byte | Status, header, nội dung và kết thúc phản hồi |
| Ánh xạ đường dẫn | Một tiền tố, một tên có dấu | Ứng dụng con nhìn đúng đường dẫn; URL tạo ra đúng tiền tố |
| Header phản hồi lặp | Hai `Set-Cookie` | Hai giá trị còn độc lập |
| Body chia phần | Hai phần, mỗi phần 2 byte | Đúng thứ tự; không mất hoặc nhân đôi dữ liệu |
| Iterable có `close()` | Hai khối nhỏ và cờ ghi nhận đóng | Đóng đúng khi hoàn tất và khi kết thúc sớm |
| Ngắt kết nối mô phỏng | Một sự kiện ngắt ở vị trí đã định | Hành vi được ghi nhận; tài nguyên không bị bỏ quên |
| Producer/consumer lệch nhịp | Tối đa 3 khối cố định | Hàng đợi có ranh giới; không đòi khẳng định về mạng thật |
| Scope không hỗ trợ | Một scope WebSocket hoặc lifespan giả | Từ chối hoặc định tuyến có chủ đích, không treo chờ |
| Lỗi ứng dụng | Lỗi trước và sau khi bắt đầu phản hồi | Không báo thành công giả; đóng tài nguyên phù hợp |

Đây là danh sách thiết kế kiểm thử, không phải khẳng định mọi adapter đều vượt qua. Với ca không được hỗ trợ, kết quả tốt có thể là phát hiện rõ giới hạn rồi chọn đường triển khai khác. Riêng iterable và `close()`, hãy dùng hợp đồng WSGI làm chuẩn, không lấy hành vi vô tình của một bản adapter làm chuẩn thay thế. [PEP 3333](https://peps.python.org/pep-3333/).

Sau kiểm tra trong bộ nhớ, kế hoạch phát hành còn cần kiểm tra tích hợp trên môi trường riêng được phép sử dụng. Những mục nên ghi nhận gồm:

- Phiên bản Python, framework, adapter và máy chủ đã khóa trong gói triển khai.
- Giới hạn worker, executor, hàng đợi, pool cơ sở dữ liệu và tài nguyên tạm.
- Thời gian xếp hàng, thời gian xử lý, độ trễ phản hồi và số công việc đang chờ.
- Số kết nối còn mở, lỗi startup/shutdown và lỗi ở phần công việc sau phản hồi.
- Điều kiện quay lui được xác định trước, thay vì chỉ nói “nếu có vấn đề”.

Không ghi body yêu cầu, cookie phiên hoặc thông tin xác thực vào log chỉ để quan sát adapter. Với dữ liệu học tập, dùng mã tương quan giả và dấu mốc giai đoạn là đủ để phân tích đường đi.

## 10. Chọn hướng chuyển đổi và tự đối chiếu

### Tình huống A: trang quản trị cũ chỉ dùng HTTP

Trang quản trị giả định chỉ trả HTML ngắn, dùng thư viện cơ sở dữ liệu đồng bộ và không cần WebSocket. Nhóm muốn đưa thêm API ASGI vào cùng bản triển khai.

**Hướng cân nhắc:** adapter WSGI → ASGI có thể là cầu nối chuyển đổi. Điều kiện là kiểm tra cookie, tiền tố URL, session, thread và năng lực nhánh đồng bộ. Không ghi vào tiêu chí nghiệm thu rằng “toàn bộ mã cũ đã trở thành non-blocking”. Nếu cần tách môi trường phụ thuộc hoặc tăng worker riêng, hai dịch vụ có thể dễ vận hành hơn.

### Tình huống B: API mới bắt buộc có WebSocket và startup pool async

Môi trường cũ chỉ cung cấp điểm vào WSGI. Nhóm đề nghị bọc toàn bộ API mới thành WSGI để không thay hạ tầng.

**Hướng cân nhắc:** không chấp nhận đây là phép thay thế tương đương. WebSocket không có biểu diễn trong WSGI chuẩn; pool dựa vào lifespan cần được quản lý đúng. Hướng hợp lý là cấp môi trường ASGI cho các tuyến đó, hoặc tách chúng thành dịch vụ ASGI phía sau bộ phân tuyến có khả năng tương ứng. Chỉ bọc phần HTTP độc lập nếu phạm vi ấy thực sự đáp ứng yêu cầu.

### Tình huống C: xuất báo cáo lớn nhưng không cần tương tác hai chiều

Nhóm giả định đổi tên entry point sang ASGI là đủ để tải báo cáo không tốn worker.

**Hướng cân nhắc:** kiểm tra nơi tạo báo cáo, nơi giữ dữ liệu và nơi chờ khách đọc. Có thể cải thiện đường streaming hoặc tách công việc tạo báo cáo thành tác vụ nền rồi cung cấp kết quả. Nhưng adapter không tự giải phóng slot của mã đồng bộ, và ASGI không tự làm cho công việc tính toán nặng trở nên rẻ hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi `def` thành `async def` rồi gọi trực tiếp WSGI trên event loop | Chưa dịch giao thức; I/O đồng bộ còn chặn luồng chạy loop | Giữ callable WSGI và dùng adapter HTTP phù hợp; định tuyến scope ngoài HTTP sang nhánh khác |
| Bọc API có WebSocket thành WSGI vì trang thử trả `200` | WSGI chuẩn không biểu diễn phiên WebSocket; một ca HTTP không chứng minh toàn ứng dụng tương thích | Tách tuyến WebSocket sang ASGI gốc và lập bảng khả năng cho từng tuyến |
| Tăng coroutine hoặc tắt `thread_sensitive` để tăng thông lượng | Slot thực thi và pool dữ liệu vẫn hữu hạn; đối tượng phụ thuộc luồng có thể bị dùng sai nơi | Xác minh executor của phiên bản đã khóa, đo thời gian chờ và giữ connection/session trong đơn vị công việc được thư viện hỗ trợ |
| Gom header phản hồi vào `dict`, chỉ còn một cookie | Tên header có thể lặp; mất trạng thái phản hồi | Giữ danh sách cặp header và kiểm tra cả hai `Set-Cookie` trong fixture 4 byte |
| Đặt giới hạn 16 byte trong ứng dụng rồi coi là chặn upload toàn tuyến | Adapter có thể đã buffer dữ liệu trước khi WSGI được gọi | Ghi rõ giới hạn này chỉ ở mẫu nghiệp vụ; đặt giới hạn tiếp nhận và ngân sách tệp tạm ở lớp sở hữu đầu vào trong hệ thống thật |
| Khách ngắt thì coi như công việc trong thread đã rollback | Hủy chờ coroutine không đồng nghĩa dừng I/O đồng bộ hay đảo ngược thao tác ghi | Dùng timeout I/O, giao dịch rõ ràng và mã yêu cầu chống xử lý lặp; kiểm tra kết quả nghiệp vụ trước khi thử lại |
| Tắt lifespan để hết lỗi khởi động rồi phát hành | Tài nguyên async bắt buộc có thể chưa được tạo hoặc đóng đúng loop | Chỉ định một chủ sở hữu startup/shutdown; chặn sẵn sàng khi khởi tạo tài nguyên bắt buộc thất bại |

## Bài thực hành

Các bài độc lập, chỉ phân tích trên giấy hoặc soạn fixture trong bộ nhớ; không cần chạy server, tải thử hay gửi dữ liệu tới hệ thống thật.

1. **Cơ bản, xác định phạm vi:** Cho ba yêu cầu độc lập: A là trang HTML WSGI dùng I/O đồng bộ; B là API ASGI HTTP cần pool tạo lúc lifespan; C là kênh WebSocket ASGI. Hạ tầng ngoài hiện chỉ gọi WSGI. Lập bảng ba hàng ghi khả năng bọc thành WSGI có đáp ứng đầy đủ không, giới hạn chính và một hướng triển khai phù hợp.
2. **Năng lực hữu hạn:** Một nhánh giả định có 3 slot đồng bộ thực sự chạy song song, mỗi yêu cầu chiếm 0,15 giây, bỏ qua chi phí khác. Tính trần lý tưởng, rồi tính lại nếu thời gian chiếm slot là 0,6 giây. Đầu ra gồm hai kết quả có đơn vị và lý do không được áp thẳng kết quả đó cho mọi bản `WsgiToAsgi`.
3. **Biên của bộ kiểm tra trong bộ nhớ:** Với ứng dụng mẫu mục 7, lập ba fixture độc lập: body rỗng khai báo 0 byte; hai phần `b"a" * 8` và `b"b" * 8` khai báo 16; một phần `b"x" * 17` khai báo 17. Đầu ra là bảng status, body và `Content-Length` phản hồi kỳ vọng cho từng ca, cùng ba assertion về cookie và kết thúc phản hồi. Không thay fixture này thành phép thử tải.
4. **Thiết kế chuyển đổi có quay lui:** Một hệ thống giả định có `/admin` là WSGI đồng bộ với hai cookie và tiền tố công khai `/legacy`; `/api` là ASGI HTTP cần lifespan; `/updates` là WebSocket ASGI. Nhóm cần tách phụ thuộc và tăng worker riêng cho nhánh cũ. Đầu ra là bảng phân tuyến với ba hàng, chủ sở hữu tài nguyên của mỗi nhánh, ba ca nghiệm thu ngoại tuyến hữu hạn và một quy tắc quay lui cụ thể không chuyển WebSocket vào WSGI.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Bảng quyết định cho hạ tầng ngoài WSGI:

   | Ca | Đáp ứng đầy đủ qua WSGI? | Giới hạn chính và hướng phù hợp |
   |---|---|---|
   | A | Có, ứng dụng đã là WSGI | Giữ đường WSGI hiện có; I/O vẫn đồng bộ, không có lợi ích khi bọc chỉ để đổi tên entry point |
   | B | Chưa, nếu chỉ ánh xạ HTTP | Cần quản lý pool qua lifespan đúng loop; chọn môi trường ASGI gốc thay vì mặc định adapter tự lo vòng đời |
   | C | Không qua WSGI chuẩn | Cần dịch vụ ASGI và tuyến hỗ trợ WebSocket vì giao thức này không biểu diễn được trong WSGI |

   Tách giao thức khỏi hình dạng callable giúp tránh kết luận tương thích từ một phản hồi HTTP.
2. `3 / 0,15 = 20 yêu cầu/giây`; `3 / 0,6 = 5 yêu cầu/giây`. Đây là trần mô hình, chưa gồm hàng đợi, pool hay khóa. `WsgiToAsgi` có thể chạy qua executor nhạy với luồng có năng lực khác, nên phải kiểm chứng giả định ba slot trước khi dùng phép chia.
3. Kỳ vọng khi hợp đồng được đáp ứng:

   | Fixture | Status | Body | `Content-Length` phản hồi |
   |---|---|---|---|
   | 0 byte | 200 | `b"echo:"` | `5` |
   | 16 byte, dùng `b"a" * 8` và `b"b" * 8` | 200 | `b"echo:" + b"a" * 8 + b"b" * 8` | `21` |
   | 17 byte, dùng `b"x" * 17` | 413 | `b"too large"` | `9` |

   Mỗi ca có đúng một `http.response.start`; danh sách cookie phải bằng `[b"theme=light; Path=/", b"view=compact; Path=/"]`; sự kiện body cuối có `more_body` vắng hoặc bằng `False`. Ba điều kiện này kiểm tra thứ tự bắt đầu, tính toàn vẹn header lặp và kết thúc phản hồi, không chỉ tổng nội dung. Ca 17 byte không chứng minh bảo vệ tài nguyên trước adapter vì body đã được tiếp nhận.
4. Chọn hai dịch vụ để đáp ứng yêu cầu tách phụ thuộc và tăng worker riêng:

   | Tuyến công khai | Đích | Chủ sở hữu tài nguyên |
   |---|---|---|
   | `/legacy/admin` | Dịch vụ WSGI cũ | Worker WSGI và lớp truy cập dữ liệu đồng bộ quản lý session; ánh xạ `SCRIPT_NAME=/legacy`, đường dẫn ứng dụng `/admin` theo hợp đồng mount |
   | `/api` | Dịch vụ ASGI mới | Lifespan của ứng dụng ASGI quản lý pool cùng loop |
   | `/updates` | Dịch vụ ASGI hỗ trợ WebSocket | Ứng dụng ASGI quản lý phiên; router phía trước hỗ trợ nâng cấp giao thức |

   Ba ca nghiệm thu thiết kế: fixture HTTP 4 byte kiểm tra đủ hai cookie và URL có tiền tố; mô phỏng startup/shutdown hữu hạn ghi nhận pool tạo/đóng đúng một lần cho mỗi loop được thử; một scope WebSocket giả được router chọn đúng nhánh ASGI, không gọi adapter WSGI. Nếu mất cookie hoặc sai tiền tố trong kiểm tra phát hành, không đưa tuyến admin mới vào sử dụng và khôi phục tuyến admin về cấu hình WSGI trước đó đã được xác nhận; giữ `/api` và `/updates` ở ASGI hoặc dừng cung cấp chúng có chủ đích nếu chưa đạt nghiệm thu. Không có bước quay lui nào cố ép WebSocket vào WSGI.

</details>

## Câu hỏi tự kiểm tra

1. Một wrapper `async def` chỉ gọi trực tiếp hàm WSGI có đủ để biến một ứng dụng WSGI thành ASGI không?
2. Một phản hồi `200` sau adapter chứng minh được gì và chưa chứng minh được gì?
3. Vì sao tăng số coroutine có thể không tăng thông lượng nhánh WSGI?
4. Khi khách ngắt kết nối, có thể kết luận một thao tác ghi trong thread đã bị hủy không?
5. Nếu adapter phải nhận hết body trước khi gọi WSGI, ứng dụng cũ có còn xử lý upload ngay khi phần đầu đến không?
6. Khi nào nên chọn hai dịch vụ thay vì ghép cùng tiến trình?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Thiếu chuyển dữ liệu, điều phối thực thi và chuyển chuỗi sự kiện/phản hồi đúng hợp đồng.
2. Chỉ chứng minh ca HTTP cụ thể đã đạt một phần hợp đồng. Chưa chứng minh streaming, vòng đời, hủy, tài nguyên hay năng lực đồng thời.
3. Số slot đồng bộ, cơ chế thread-sensitive, pool dữ liệu và khóa nội bộ có thể giới hạn năng lực thật.
4. Không. Cần xác định kết quả nghiệp vụ và cơ chế dừng/rollback của thư viện phía dưới.
5. Không trên đường chuyển đổi đã mô tả; mã WSGI chỉ được gọi sau giai đoạn nhận body của adapter.
6. Khi cần tách phụ thuộc, vòng đời, ngân sách tài nguyên hoặc tăng năng lực độc lập; đổi lại phải quản lý hợp đồng mạng và nhiều thành phần triển khai hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ callable gốc và giao diện ngoài của từng adapter, không chỉ dùng mũi tên không chú giải.
- [ ] Phân tuyến `http`, `websocket`, `lifespan` có chủ đích; scope không hỗ trợ không rơi vào nhánh WSGI.
- [ ] Khóa phiên bản adapter và đối chiếu lại các tính chất buffer, executor, hàng đợi khi đổi phiên bản.
- [ ] Fixture HTTP 0 byte, 4 byte và biên 16/17 byte có kết quả mong đợi về status, body, độ dài và kết thúc.
- [ ] Hai `Set-Cookie` phản hồi còn độc lập; tiền tố công khai, scheme và URL chuyển hướng được kiểm tra riêng.
- [ ] Có ngân sách slot đồng bộ, pool cơ sở dữ liệu, hàng đợi và tệp tạm; không suy ra song song chỉ từ số coroutine.
- [ ] Session/connection không truyền qua thread hoặc loop trái hợp đồng; có chủ sở hữu giải phóng rõ ràng.
- [ ] Startup thất bại không bị che giấu; tài nguyên async được tạo và đóng trong vòng đời tương ứng.
- [ ] Kế hoạch kiểm tra có đóng iterable, kết thúc sớm và lỗi trước/sau header, không coi một status `200` là đủ.
- [ ] Định nghĩa hành vi sau ngắt kết nối và việc lặp lại thao tác ghi; không đồng nhất timeout với rollback.
- [ ] Có tiêu chí quay lui theo tuyến; nhật ký không chứa body, cookie phiên hoặc thông tin xác thực.

## Kết luận

Bộ chuyển đổi là công cụ tương thích và di chuyển từng phần, không phải phép nâng cấp mọi khả năng của ứng dụng. Với mỗi tuyến, hãy xác định giao thức cần giữ, nơi công việc đồng bộ chạy, ai quản lý vòng đời và cách quan sát kết thúc thực sự. Chỉ chọn bọc hoặc chuyển tiếp sau khi đã có hợp đồng kiểm thử và đường quay lui cho đúng phạm vi đó.

## Tài liệu tham khảo

- [PEP 3333 — Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/): Tra hợp đồng `environ`, `start_response`, iterable phản hồi, `close()` và quy tắc streaming của WSGI.
- [ASGI 3.0 — Đặc tả nền](https://asgi.readthedocs.io/en/stable/specs/main.html): Tra callable bất đồng bộ, scope và sự kiện để phân biệt chuyển giao thức với cầu nối hàm.
- [ASGI HTTP & WebSocket Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html): Tra ánh xạ HTTP/WSGI, header lặp, đường dẫn và kết thúc phản hồi; phiên bản giao thức con khác phiên bản ASGI nền.
- [ASGI Lifespan Protocol 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): Tra trách nhiệm startup/shutdown và yêu cầu tài nguyên thuộc đúng event loop.
- [asgiref 3.8.1 — Mã nguồn adapter WSGI](https://raw.githubusercontent.com/django/asgiref/3.8.1/asgiref/wsgi.py) và [cầu nối sync/async cùng phiên bản](https://raw.githubusercontent.com/django/asgiref/3.8.1/asgiref/sync.py): Kiểm chứng riêng cơ chế nhận body và chọn executor của phiên bản được dùng làm mốc trong bài.
- [a2wsgi 1.10.3 — Tài liệu do dự án công bố trên PyPI](https://pypi.org/project/a2wsgi/1.10.3/): Tra chiều chuyển đổi, `workers`, `send_queue_size` và phạm vi chờ công việc sau phản hồi của `wait_time`.
