# Graceful shutdown, thời hạn dừng và yêu cầu đang xử lý

> **Trọng tâm bài học:** Thiết kế graceful shutdown để ngừng nhận việc mới, theo dõi công việc đang xử lý và dọn tài nguyên trong một ngân sách hữu hạn. **Nguyên tắc cốt lõi:** Chỉ đóng tài nguyên sau khi xác nhận bên sử dụng đã kết thúc, và không đồng nhất yêu cầu hủy với tác vụ đã dừng hay nghiệp vụ đã được hoàn tác.

## Mục tiêu học tập

- Phân biệt drain, cancellation, cleanup và thời hạn buộc dừng bên ngoài.
- Xác định ranh giới nhận việc và mốc kết thúc của yêu cầu thường, streaming và tác vụ nền.
- Tính ngân sách dừng theo từng pha, sử dụng deadline tuyệt đối để tránh cộng dồn thời gian chờ.
- Phân tích báo cáo dừng của mô hình offline và chọn chính sách cho tác vụ chưa kết thúc hoặc nghiệp vụ đã commit.

Một ứng dụng Python có thể khởi động tốt, trả lời đúng từng API, nhưng vẫn làm hỏng trải nghiệm mỗi lần phát hành nếu tiến trình dừng giữa một phản hồi hoặc đóng kết nối cơ sở dữ liệu khi tác vụ còn cần dùng. Thiết kế vòng đời máy chủ phải trả lời cả hai câu hỏi: **công việc nào được phép hoàn tất** và **hệ thống được chờ đến lúc nào**.

Graceful shutdown là quy trình dừng có phối hợp: ngừng nhận thêm công việc, dành một khoảng hữu hạn cho công việc đã nhận, xử lý phần còn lại theo chính sách rõ ràng, rồi giải phóng tài nguyên. Nó giảm gián đoạn có thể tránh được, không bảo đảm mọi yêu cầu đều thành công hoặc mọi tác động nghiệp vụ đều được hoàn tác.

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python, từ chương trình dòng lệnh có tác vụ nền đến dịch vụ WSGI hoặc ASGI. Ví dụ chỉ mô hình hóa dịch vụ cục bộ do người học sở hữu, dùng đối tượng trong bộ nhớ, không mở cổng, không kết nối API hay cơ sở dữ liệu thật và không gửi tín hiệu đến tiến trình khác. Các đoạn mã là tài liệu để đọc và phân tích; không cần thực thi bài học.

## Nhìn việc dừng như một máy trạng thái

Có thể thiết kế một lượt dừng theo các trạng thái sau:

```mermaid
flowchart TD
    A["RUNNING: nhận và xử lý công việc"] -->|Yêu cầu dừng hợp lệ| B["WITHDRAWING: rút khỏi định tuyến mới"]
    B -->|Đóng cổng nhận việc| C["DRAINING: chờ việc đã nhận"]
    C -->|Hết việc| E["CLEANING: đóng tài nguyên và ghi kết quả"]
    C -->|Hết thời gian drain| D["CANCELLING: yêu cầu hủy phần còn lại"]
    D -->|Đã xác nhận mọi tác vụ kết thúc| E
    E -->|Cleanup hoàn tất và còn hạn| F["EXITED: kết thúc có phối hợp"]
    B -.->|Quá hạn ngoài| G["FORCED EXIT: kết thúc bất thường"]
    C -.->|Quá hạn ngoài| G
    D -.->|Quá hạn ngoài| G
    E -.->|Quá hạn ngoài| G
```

Một thời hạn bên ngoài bao quanh toàn bộ quy trình. Nếu tiến trình không kết thúc trước hạn đó, bộ quản lý tiến trình có thể buộc nó dừng. Đây là đường kết thúc bất thường, không phải một nhánh cleanup thành công.

Các trạng thái mang ý nghĩa thiết kế, không nhất thiết trùng tên hook của thư viện. Chẳng hạn, lớp điều phối có thể ngừng chuyển việc trước khi máy chủ nhận yêu cầu dừng. Ngược lại, khi không có bộ định tuyến bên ngoài, ứng dụng cục bộ có thể chuyển thẳng từ `RUNNING` sang `DRAINING`.

| Khái niệm | Ý nghĩa trong vòng đời | Không nên hiểu thành |
|---|---|---|
| Readiness | Tiến trình còn sẵn sàng nhận công việc mới hay không | Tiến trình đã chết hay toàn bộ việc cũ đã xong |
| Liveness | Tiến trình còn hoạt động theo tiêu chí giám sát hay không | Nó phải nhận thêm yêu cầu trong lúc drain |
| Drain | Cho phép tập công việc đã nhận giảm dần | Ngủ cố định rồi hy vọng mọi việc đã xong |
| Cancellation | Gửi yêu cầu hủy theo cơ chế của tác vụ | Cưỡng bức dừng ngay hoặc rollback tự động |
| Cleanup | Giải phóng tài nguyên mà ứng dụng sở hữu | Đóng mọi tài nguyên ngay khi vừa nhận tín hiệu |
| Hard deadline | Hạn cuối do lớp quản lý bên ngoài cưỡng chế | Một timeout coroutine có thể bảo đảm trong mọi tình huống |

Trong giai đoạn rút khỏi luồng công việc mới, readiness thường chuyển sang không sẵn sàng, còn liveness vẫn phản ánh rằng tiến trình đang thực hiện quy trình dừng hợp lệ. Nếu coi trạng thái drain là lỗi sống còn, bộ giám sát có thể can thiệp sớm và cắt ngắn chính khoảng chờ đã thiết kế.

### Những bất biến cần giữ

- Khi cổng nhận việc đã đóng, không có công việc nghiệp vụ mới nào được ghi nhận là đã nhận.
- Công việc đã nhận có chủ sở hữu và có thể xác định đang chạy, thành công, lỗi hay bị hủy.
- Tài nguyên dùng chung chỉ đóng sau khi các đối tượng phụ thuộc đã ngừng sử dụng nó, hoặc sau khi đã tuyên bố kết thúc bất thường theo chính sách.
- Mỗi giai đoạn dùng phần ngân sách còn lại, không tự tạo một khoảng chờ vô hạn mới.
- Gọi yêu cầu dừng lặp lại không khởi động thêm một chuỗi đóng tài nguyên chạy song song.

Bất biến cuối thường được thực hiện bằng một trạng thái dừng và một tác vụ shutdown duy nhất. Các bên gọi sau chờ cùng kết quả đó. Một chính sách khẩn cấp khác có thể tồn tại ở bộ quản lý tiến trình, nhưng không nên vô tình phát sinh vì một hook bị gọi hai lần.

## Thế nào là một yêu cầu đang xử lý?

Một yêu cầu có thể đi qua nhiều mốc:

```text
kết nối được chấp nhận
    → nhận request/header/body
    → được ứng dụng nhận xử lý
    → thực hiện nghiệp vụ
    → gửi header phản hồi
    → gửi hết body
    → kết thúc công việc gắn với request
```

Đếm số kết nối TCP không đủ để biết số yêu cầu còn chạy. Một kết nối có thể đang nhàn rỗi, đang truyền dữ liệu hoặc phục vụ nhiều yêu cầu theo khả năng của giao thức. Cũng không nên chỉ đếm thời gian hàm endpoint chạy: generator streaming hoặc công việc sau phản hồi có thể còn giữ tài nguyên.

Trước khi triển khai, cần định nghĩa chính xác mốc bắt đầu và kết thúc của bộ đếm `in_flight`. Với một ứng dụng không streaming, có thể bắt đầu khi request vượt qua cổng nhận việc và kết thúc khi toàn bộ xử lý gắn với request đã thoát. Với streaming, việc trả về đối tượng phản hồi chưa phải là hoàn tất gửi nội dung.

### Ranh giới nhận việc phải nhất quán

Giả sử ứng dụng làm như sau:

```text
đọc accepting = true
nhường quyền thực thi
shutdown thấy không còn việc và đóng pool
request mới đăng ký rồi dùng pool đã đóng
```

Đây là một lỗi tranh chấp giữa nhận việc và dừng. Việc kiểm tra cổng và đăng ký công việc phải thuộc cùng một thao tác phối hợp. Trong một event loop, có thể thiết kế đoạn đó không có `await`; trong chương trình đa luồng cần cơ chế đồng bộ phù hợp. Một biến Python trong một worker cũng không tự cập nhật các worker tiến trình khác.

Khi cổng đã đóng nhưng vẫn có yêu cầu đến, chính sách phụ thuộc vào vị trí chặn:

- Lớp định tuyến không chọn instance đó nữa nếu nó đã biết trạng thái mới.
- Máy chủ có thể ngừng lắng nghe kết nối mới theo cơ chế shutdown của nó.
- Nếu yêu cầu vẫn đến được ứng dụng trong cửa sổ chuyển tiếp, ứng dụng có thể từ chối sớm trước khi tạo tác động nghiệp vụ, nếu thiết kế có cổng nhận việc ở lớp đó.

Không cần tự viết lại toàn bộ bộ đếm của máy chủ. Chỉ bổ sung phần máy chủ không sở hữu, ví dụ tác vụ nghiệp vụ độc lập. Phải tránh một bộ đếm phụ báo bằng không trong khi máy chủ hoặc một worker khác vẫn còn việc.

### Thành công ở máy chủ và thành công ở khách là hai mốc khác nhau

Xét một thao tác ghi bản ghi thử nghiệm:

1. Giao dịch đã commit.
2. Tiến trình chưa gửi xong phản hồi.
3. Kết nối bị đóng khi hết thời hạn.

Khách không biết chắc thao tác đã hoàn tất. Nếu gửi lại một cách mù quáng, nó có thể tạo bản ghi trùng. Hủy coroutine sau bước 1 không đảo ngược giao dịch đã commit. Vì vậy, quy trình dừng phải đi cùng thiết kế nghiệp vụ: mã thao tác ổn định, khóa chống trùng được lưu bền vững, khả năng tra cứu kết quả và chính sách thử lại phù hợp. Graceful shutdown không thay thế các cơ chế này.

## Chia ngân sách dừng từ ngoài vào trong

Một cấu hình chỉ có câu “chờ 30 giây” là chưa đủ. Cần biết đồng hồ bắt đầu ở đâu, 30 giây dành cho giai đoạn nào và ai có quyền buộc tiến trình kết thúc.

Gọi:

- `t0`: thời điểm bắt đầu quy trình dừng do lớp điều phối quản lý.
- `G`: tổng ngân sách từ `t0` đến hạn buộc dừng.
- `P`: thời gian dành cho việc rút khỏi luồng định tuyến mới.
- `R`: thời gian dành cho công việc cũ tự hoàn tất.
- `C`: khoảng xử lý hủy và kết thúc phần việc còn lại.
- `F`: đóng tài nguyên, ghi log và flush có giới hạn.
- `E`: phần còn lại để hoàn tất thoát tiến trình.
- `M`: biên dự phòng cho độ trễ lập lịch và sai số đo.

Nếu thiết kế các pha tuần tự, một điều kiện lập ngân sách là:

```text
P + R + C + F + E + M ≤ G
```

Nếu có các pha chạy chồng lên nhau, hãy vẽ dòng thời gian thực tế thay vì cộng hai lần phần chồng lấn. Dù chọn cách nào, các khoảng chờ bên trong vẫn phải kết thúc trước hạn ngoài.

### Ví dụ tính trên giấy

Dịch vụ cục bộ giả định có ngân sách `G = 40 giây`. Đây là số liệu học tập, không phải cấu hình khuyến nghị cho mọi ứng dụng.

| Pha | Ngân sách | Mốc kết thúc tính từ `t0` |
|---|---:|---:|
| Rút khỏi định tuyến mới | 4 giây | 4 giây |
| Drain yêu cầu cũ | 16 giây | 20 giây |
| Yêu cầu hủy và chờ tác vụ kết thúc | 4 giây | 24 giây |
| Đóng tài nguyên | 6 giây | 30 giây |
| Hoàn tất thoát tiến trình | 2 giây | 32 giây |
| Dự phòng | 8 giây | 40 giây |

Kiểm tra: `4 + 16 + 4 + 6 + 2 + 8 = 40`.

Ở ví dụ này, nếu tín hiệu dừng máy chủ chỉ đến sau pha rút định tuyến, các timeout của máy chủ được tính từ những mốc nội bộ sau đó, không nhất thiết từ `t0`. Không được lấy nguyên `40` gán cho từng lớp. Nếu cả drain, hủy và cleanup đều tự chờ thêm 40 giây thì ngân sách tổng đã mất ý nghĩa.

Một yêu cầu còn cần 8 giây khi bắt đầu drain có thể xong trong khoảng 16 giây. Yêu cầu còn cần 19 giây phải đi vào chính sách hết hạn nếu chưa xong tại mốc 20 giây. Không kéo dài hạn chỉ vì ngay trước đó có một request vừa hoàn tất.

### Dùng deadline tuyệt đối để tránh cộng dồn ngoài ý muốn

Trong mã bất đồng bộ, nên tính một hạn tuyệt đối bằng đồng hồ đơn điệu của event loop rồi truyền thời gian còn lại xuống các bước:

```python
# Minh họa cách tính, không khởi động máy chủ.
loop = asyncio.get_running_loop()
deadline = loop.time() + total_budget
remaining = max(0.0, deadline - loop.time())
```

`loop.time()` dùng đồng hồ đơn điệu nội bộ, phù hợp để đo khoảng thời gian mà không phụ thuộc việc điều chỉnh giờ lịch. Xem [tài liệu event loop của Python 3.11](https://docs.python.org/3.11/library/asyncio-eventloop.html#asyncio.loop.time).

Phân biệt các loại timeout:

| Loại giới hạn | Đối tượng được giới hạn | Có thay thế thời hạn shutdown không? |
|---|---|---|
| Timeout kết nối API/DB | Một bước thiết lập kết nối | Không |
| Timeout đọc hoặc truy vấn | Một thao tác I/O, theo định nghĩa của driver | Không |
| Deadline request | Toàn bộ hoặc một phần xử lý một request | Không |
| Keep-alive timeout | Khoảng chờ giữa các lần sử dụng kết nối, theo máy chủ | Không |
| Graceful shutdown timeout | Một phần quy trình dừng do máy chủ quản lý | Chỉ trong phạm vi máy chủ định nghĩa |
| Thời hạn buộc dừng bên ngoài | Toàn bộ tiến trình theo bộ quản lý | Là ranh giới cuối, không tự làm cleanup |

Với một API trả về một phản hồi hữu hạn, có thể chọn deadline nghiệp vụ ngắn hơn thời gian chờ của proxy và khách để ứng dụng còn cơ hội trả lỗi có cấu trúc. Đây là lựa chọn thiết kế cho luồng cụ thể, không phải công thức chung cho streaming. Một thao tác I/O không có timeout vẫn có thể làm toàn bộ kế hoạch dừng thất bại.

## Máy chủ ASGI, WSGI và ứng dụng chia nhau trách nhiệm

Máy chủ quản lý kết nối và các đơn vị công việc nó biết đến. Ứng dụng quản lý trạng thái nghiệp vụ, tài nguyên nó mở và tác vụ nó tự tạo. Bộ quản lý tiến trình quản lý hạn cuối và trạng thái thoát. Không lớp nào có đủ thông tin để tự thay thế hai lớp còn lại.

### ASGI lifespan là nơi đóng tài nguyên, không phải tín hiệu drain sớm

Đặc tả ASGI lifespan quy định sự kiện `lifespan.shutdown` sau khi máy chủ đã ngừng nhận kết nối và đóng các kết nối đang hoạt động. Ứng dụng trả `lifespan.shutdown.complete` khi đã dọn dẹp xong; cũng có thông điệp báo thất bại. Lifespan gắn với từng event loop xử lý request, nên môi trường nhiều tiến trình có các lượt lifespan riêng. Xem [đặc tả ASGI lifespan](https://asgi.readthedocs.io/en/latest/specs/lifespan.html).

Hệ quả thiết kế: nếu muốn readiness thay đổi **trước** khi máy chủ bắt đầu drain, phải có phối hợp sớm ở lớp điều phối hoặc tích hợp vòng đời phù hợp. Chỉ đổi readiness trong hook shutdown cuối đời thường đã quá muộn cho mục tiêu đó. Không mở một endpoint dừng dịch vụ không được bảo vệ để thay thế cơ chế quản trị.

Trong đường dừng bình thường, hook cuối đời phù hợp để đóng HTTP client, pool cơ sở dữ liệu và các tài nguyên ứng dụng đã sở hữu. Khi đã vượt hạn và có tác vụ bị yêu cầu hủy, cần xem xét liệu tác vụ thực sự đã kết thúc trước khi đóng tài nguyên mà nó sử dụng.

### Đối chiếu cụ thể với Uvicorn

Để tránh gộp hành vi từ các phiên bản khác nhau, phần này tham chiếu **Uvicorn 0.30.6**. Đây là mốc tài liệu để phân tích, không phải đề xuất cài phiên bản cũ cho dự án mới.

Theo [tài liệu hành vi máy chủ ở tag 0.30.6](https://github.com/Kludex/uvicorn/blob/0.30.6/docs/server-behavior.md#graceful-process-shutdown), quá trình dừng quan tâm đến hoàn tất phản hồi đang chạy và công việc gắn với các task xử lý. Điều này không có nghĩa mọi task được ứng dụng tùy ý tạo bằng `asyncio.create_task()` đều tự trở thành công việc được máy chủ theo dõi.

Các giá trị minh họa để thảo luận cấu hình, không phải lệnh chạy:

```text
host = 127.0.0.1
workers = 1
timeout_graceful_shutdown = 16
timeout_keep_alive = 5
```

Tùy chọn dòng lệnh tương ứng `--timeout-graceful-shutdown` giới hạn khoảng chờ graceful; `--timeout-keep-alive` có mục đích khác. Đối chiếu [settings ở tag 0.30.6](https://github.com/Kludex/uvicorn/blob/0.30.6/docs/settings.md#timeouts), không suy một timeout request tổng từ hai giá trị này.

Một chi tiết quan trọng khi lập ngân sách: trong [mã nguồn `Server.shutdown()` của Uvicorn 0.30.6](https://github.com/Kludex/uvicorn/blob/0.30.6/uvicorn/server.py), phần chờ kết nối/task được bọc bằng timeout graceful; khi quá hạn, máy chủ yêu cầu hủy các task còn chạy, sau đó mới chờ shutdown lifespan nếu không ở đường force exit. Vì vậy, giá trị graceful không phải cam kết rằng **toàn bộ tiến trình**, bao gồm mọi cleanup của ứng dụng, kết thúc trong đúng từng ấy giây. Cleanup phải có ngân sách riêng, và hạn ngoài phải bao được các pha thực tế. Đây là kết luận từ trình tự mã nguồn của phiên bản đã nêu; cần kiểm tra lại khi đổi phiên bản hoặc cách tích hợp máy chủ.

### Đối chiếu với WSGI và Gunicorn

WSGI không cung cấp cặp thông điệp lifespan như ASGI. Cơ chế kết thúc tiến trình và hook đóng tài nguyên phụ thuộc máy chủ/framework. Với phản hồi iterable, WSGI yêu cầu máy chủ gọi `close()` nếu đối tượng có phương thức này, kể cả khi request kết thúc sớm. Điều đó hỗ trợ giải phóng tài nguyên theo request, không biến một lần buộc dừng tiến trình thành quy trình cleanup bảo đảm. Xem [PEP 3333 về iterable phản hồi](https://peps.python.org/pep-3333/#specification-details).

Ở **Gunicorn 23.0.0**, `graceful_timeout` là thời gian cho worker hoàn tất request trong quá trình graceful restart; worker còn sống sau hạn có thể bị buộc dừng. `timeout` liên quan worker im lặng, không phải một deadline nghiệp vụ thống nhất cho mọi loại worker. Xem [settings tại tag 23.0.0](https://github.com/benoitc/gunicorn/blob/23.0.0/docs/source/settings.rst#graceful-timeout).

Trên hệ thống hỗ trợ các tín hiệu tương ứng, Gunicorn phân biệt `TERM` để graceful shutdown với `QUIT`/`INT` để dừng nhanh. Không nên suy rằng mọi cách bấm dừng đều đi qua cùng một đường xử lý. Xem [tài liệu signals tại tag 23.0.0](https://github.com/benoitc/gunicorn/blob/23.0.0/docs/source/signals.rst#master-process). Trong dịch vụ do máy chủ quản lý, ưu tiên cơ chế vòng đời của máy chủ thay vì tự ghi đè signal handler từ mã endpoint.

Với chương trình Python tự quản lý, signal handler nên chỉ thông báo ý định dừng; công việc đóng tài nguyên diễn ra ở luồng điều khiển thích hợp. Python xử lý signal handler trong main thread và chỉ main thread được cài handler mới. Một số tín hiệu cưỡng bức không thể bắt để chạy `finally`. Xem [tài liệu `signal` của Python](https://docs.python.org/3.11/library/signal.html). Bài học không yêu cầu gửi bất kỳ tín hiệu nào.

## Hủy hợp tác và giới hạn của timeout trong Python

Khi task `asyncio` bị yêu cầu hủy, nó có cơ hội nhận `CancelledError` tại điểm cho phép tiếp tục thực thi. Nên giải phóng tài nguyên cục bộ trong `finally`; nếu bắt riêng lỗi hủy thì thông thường phải phát lại sau cleanup. `asyncio.wait()` trả lại tập task chưa xong khi hết thời gian, không tự hủy chúng. `asyncio.timeout_at()` dùng hạn tuyệt đối và có từ Python 3.11. Xem [tài liệu task và timeout của Python 3.11](https://docs.python.org/3.11/library/asyncio-task.html).

Ba điều cần phân biệt khi đọc mã:

1. Gửi yêu cầu hủy là một hành động của bên quản lý.
2. Task thực sự thoát là một kết quả phải quan sát.
3. Nghiệp vụ đã tạo tác động gì là một vấn đề độc lập phải đối soát.

Một coroutine chạy CPU liên tục không nhường quyền có thể ngăn cả bộ đếm thời gian được xử lý đúng lúc. Một khối cleanup tự chờ vô hạn cũng có thể kéo dài quá hạn. Vì vậy, timeout trong event loop là giới hạn hợp tác, không thay thế cơ chế buộc kết thúc tiến trình bên ngoài.

Đưa thao tác đồng bộ sang thread giúp event loop có thể tiếp tục làm việc, nhưng không tạo ra khả năng giết an toàn thao tác đang chạy. Với executor, `cancel_futures=True` chỉ hủy việc chưa bắt đầu; việc đã chạy không bị hủy bởi tùy chọn đó. Xem [tài liệu `concurrent.futures`](https://docs.python.org/3.11/library/concurrent.futures.html#concurrent.futures.Executor.shutdown). Thiết kế thao tác đồng bộ cần timeout của driver, cờ dừng hợp tác hoặc cách cô lập công việc phù hợp, thay vì chỉ hủy đối tượng chờ ở phía async.

## Sản phẩm mẫu: mô hình offline đóng cổng, drain, hủy, rồi đóng tài nguyên

Mô hình dưới đây dùng thư viện chuẩn **Python 3.11 trở lên**. Nó cố ý không phải máy chủ HTTP và không thay thế logic shutdown của Uvicorn/Gunicorn. Mỗi instance chỉ nhận tối đa bốn request giả; mỗi request chờ một `Event` trong bộ nhớ. Tài nguyên giả chỉ là một cờ, không phải kết nối thật.

Bộ điều khiển dành trước một phần ngân sách cho đóng tài nguyên. Nó không tuyên bố tài nguyên đã đóng nếu còn task chưa kết thúc. Danh sách task được giữ trong suốt mô hình để có thể đọc kết quả, thay vì đánh mất lỗi ở task chạy nền.

**Kịch bản đầu-cuối:** Hai yêu cầu giả A và B đã được nhận; cổng của A mở sẵn, cổng của B chưa mở. Bên điều khiển chờ A hoàn tất, dừng với ngân sách tổng `0.9` giây, drain `0.25` giây và dự phòng đóng tài nguyên `0.2` giây, rồi thử nhận C. Sản phẩm là module dưới đây: hàm `local_scenario()` trả bộ ba gồm báo cáo `StopReport`, kết quả nhận C và nhật ký sự kiện trong bộ nhớ. Không có listener, dịch vụ bên ngoài hay tín hiệu hệ điều hành.

```python
import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class StopReport:
    completed: tuple[str, ...]
    cancelled: tuple[str, ...]
    failed: tuple[str, ...]
    unfinished: tuple[str, ...]
    resource_closed: bool


class LocalServiceModel:
    def __init__(self) -> None:
        self.accepting = True
        self.resource_closed = False
        self.tasks: dict[asyncio.Task, str] = {}
        self.events: list[str] = []
        self._stopping = False

    def submit(self, name: str, release: asyncio.Event):
        # Chỉ dùng trong cùng một event loop, không có await ở đoạn nhận việc.
        if not self.accepting:
            self.events.append(f"rejected:{name}")
            return None
        if len(self.tasks) >= 4:
            raise ValueError("Mô hình chỉ nhận tối đa bốn request")
        task = asyncio.create_task(self._request(name, release))
        self.tasks[task] = name
        return task

    async def _request(self, name: str, release: asyncio.Event) -> None:
        self.events.append(f"started:{name}")
        try:
            await release.wait()
            self.events.append(f"completed:{name}")
        except asyncio.CancelledError:
            self.events.append(f"cancelled:{name}")
            raise
        finally:
            # Không có I/O hay chờ vô hạn trong cleanup cục bộ của mô hình.
            self.events.append(f"released-local:{name}")

    async def shutdown(
        self,
        total: float = 0.9,
        drain: float = 0.25,
        close_reserve: float = 0.2,
    ) -> StopReport:
        if not 0 < close_reserve < total <= 2.0:
            raise ValueError("Ngân sách mô hình không hợp lệ")
        if not 0 <= drain <= total - close_reserve:
            raise ValueError("Drain vượt ngân sách trước cleanup")
        if self._stopping:
            raise RuntimeError("Mô hình chỉ có một bên điều khiển shutdown")

        self._stopping = True
        self.accepting = False
        self.events.append("drain-started")
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + total
        cancel_deadline = deadline - close_reserve
        snapshot = set(self.tasks)
        pending = set()

        if snapshot:
            _, pending = await asyncio.wait(
                snapshot,
                timeout=max(0.0, min(started + drain, cancel_deadline)
                            - loop.time()),
            )

        for task in pending:
            task.cancel()
        if pending:
            await asyncio.wait(
                pending,
                timeout=max(0.0, cancel_deadline - loop.time()),
            )

        completed, cancelled, failed, unfinished = [], [], [], []
        for task, name in self.tasks.items():
            if not task.done():
                unfinished.append(name)
            elif task.cancelled():
                cancelled.append(name)
            elif task.exception() is not None:
                failed.append(name)
            else:
                completed.append(name)

        if not unfinished and loop.time() < deadline:
            try:
                async with asyncio.timeout_at(deadline):
                    # Chỉ mô phỏng một bước đóng tài nguyên có nhường quyền.
                    await asyncio.sleep(0.01)
                    self.resource_closed = True
                    self.events.append("resource-closed")
            except TimeoutError:
                self.events.append("cleanup-deadline-exceeded")
        else:
            self.events.append("cleanup-not-safe-or-no-time")

        return StopReport(
            tuple(completed), tuple(cancelled), tuple(failed),
            tuple(unfinished), self.resource_closed,
        )


async def local_scenario():
    service = LocalServiceModel()
    allow_a = asyncio.Event()
    allow_b = asyncio.Event()
    allow_a.set()
    a = service.submit("A", allow_a)
    service.submit("B", allow_b)
    await a  # Xác định A đã xong trước khi bắt đầu dừng.

    report = await service.shutdown()
    rejected = service.submit("C", asyncio.Event())
    return report, rejected, service.events
```

Ba lựa chọn thiết kế cần lưu ý:

1. **Kiểm tra cổng và đăng ký task không có `await`:** Trong cùng event loop, shutdown không thể chen vào giữa hai bước để đóng tài nguyên trước một request vừa được nhận. Cách này không thay thế khóa đồng bộ cho chương trình đa luồng.
2. **Giữ registry task và đọc kết quả từng task:** Báo cáo phân biệt thành công, lỗi, bị hủy và chưa kết thúc; không coi việc gửi `cancel()` là bằng chứng task đã dừng.
3. **Dùng một deadline và dành trước ngân sách cleanup:** Drain và chờ hủy chỉ dùng phần thời gian trước `cancel_deadline`; tài nguyên chỉ được đóng khi không còn người sử dụng và còn thời gian.

### Đọc kết quả mà không dựa vào thời gian ngủ may rủi

Trong kịch bản này:

- A đã được mở cổng `allow_a`, và bên điều khiển đã chờ A hoàn tất trước shutdown.
- B không được mở cổng, nên không tự hoàn tất trong khoảng drain; bộ điều khiển sẽ yêu cầu hủy B.
- `finally` của B ghi nhận giải phóng phần cục bộ trước khi B kết thúc ở trạng thái bị hủy.
- C đến sau khi đóng cổng, nhận kết quả `None`; không có coroutine request C nào được tạo.
- Nếu event loop được lập lịch bình thường và cleanup còn ngân sách, báo cáo có A trong `completed`, B trong `cancelled`, không có `unfinished`, và `resource_closed=True`.

Đầu ra tương ứng của hai phần đầu trong bộ ba là `StopReport(completed=('A',), cancelled=('B',), failed=(), unfinished=(), resource_closed=True)` và `None`. Phần nhật ký ghi các mốc đã nêu; không giả định một thứ tự tổng cố định giữa các task đồng thời.

Đây là kết quả dự kiến theo logic mô hình, không phải log của một lần thực thi. Không nên khẳng định thứ tự tổng của mọi sự kiện task đồng thời; các quan hệ thứ tự quan trọng là đóng cổng trước khi từ chối C, tác vụ kết thúc trước khi đóng tài nguyên và không đổi trạng thái hủy thành thành công.

Mô hình từ chối lần gọi shutdown thứ hai để giữ ví dụ nhỏ. Một dịch vụ tái sử dụng thực tế nên cho các bên gọi chờ cùng một tác vụ shutdown, thay vì để họ đóng lại pool. Mô hình cũng giả định bên điều khiển không bị hủy giữa chừng. Nếu chính bộ điều khiển có thể bị hủy, cần quy định ai tiếp quản việc chờ và ghi nhận kết quả.

Nếu thay `_request()` bằng mã không hợp tác với hủy, `unfinished` có thể khác rỗng và tài nguyên không được đánh dấu đã đóng. Trả báo cáo không có nghĩa các task ấy đã biến mất; vòng chạy hoặc máy chủ bao ngoài còn phải xử lý chúng và hạn cưỡng chế vẫn thuộc lớp quản lý tiến trình. Không dùng `asyncio.run()` rồi cho rằng phần thu dọn tự động sẽ buộc mọi task thoát đúng hạn.

## Chính sách cho tài nguyên và công việc sống lâu

Thứ tự đóng phải theo quan hệ phụ thuộc. Nếu consumer dùng DB và HTTP client, hãy ngừng nhận thông điệp mới, kết thúc hoặc bàn giao thông điệp đang xử lý, chờ consumer dừng rồi mới đóng hai client. Giữ log hoạt động đến khi đã ghi kết quả các bước đóng khác, sau đó flush với giới hạn riêng.

| Loại công việc | Chính sách dừng cần xác định | Điều dễ bỏ sót |
|---|---|---|
| Giao dịch DB theo request | Hoàn tất trong hạn hoặc rollback giao dịch chưa commit, trả kết nối theo cơ chế driver | Rollback có thể cần thời gian; commit đã xong không bị hủy ngược |
| HTTP gọi dịch vụ khác | Hạn I/O không vượt ngân sách liên quan; đóng client sau người dùng cuối cùng | Khách ngừng chờ không chứng minh bên nhận chưa xử lý |
| Tác vụ nền trong tiến trình | Có registry/chủ sở hữu, lỗi được đọc, có hạn chờ và chính sách hủy | Trả HTTP xong không bảo đảm task đã được lưu bền vững |
| Công việc trong hàng đợi bền vững | Ngừng nhận việc mới; hoàn tất/ghi checkpoint theo giao thức; xác nhận sau mốc bền vững | Xác nhận quá sớm làm mất việc; xử lý lại có thể tạo trùng |
| Streaming hoặc WebSocket | Có điểm kết thúc, quy tắc đóng và cách tiếp tục/kết nối lại | Kết nối có thể không bao giờ tự trở về số không |
| File xuất hoặc bộ đệm | Đóng handle, xử lý bản ghi/file chưa hoàn chỉnh, không báo hoàn tất giả | Chỉ đóng file không đồng nghĩa dữ liệu nghiệp vụ đã sẵn sàng dùng |

Một tác vụ quan trọng cần tồn tại qua lần phát hành không nên chỉ sống trong bộ nhớ của worker web. Có thể dùng hàng đợi bền vững và thiết kế xử lý lại an toàn. Tuy vậy, việc đưa vào hàng đợi phải được ghi nhận thành công trước khi ứng dụng hứa với khách rằng đã nhận việc. Các vấn đề nhất quán giữa DB và hàng đợi cần một thiết kế riêng, chẳng hạn bản ghi công việc trong cùng giao dịch; không giải quyết bằng cách tăng timeout shutdown.

Đối với kết nối dài, không chờ vô hạn để đạt mục tiêu “không rớt kết nối”. Thay vào đó, xác định thời gian tối đa, cách khách kết nối lại và vị trí tiếp tục. Nếu header phản hồi đã gửi, ứng dụng không thể coi việc đổi sang một mã lỗi HTTP mới là cách thay thế phần body bị cắt; phải ghi nhận phản hồi chưa hoàn chỉnh theo khả năng của giao thức và thiết kế khách.

## Quan sát đúng kết quả thay vì chỉ thấy tiến trình đã biến mất

Một lần dừng nên để lại đủ thông tin để trả lời: bắt đầu vì lý do gì, có bao nhiêu công việc, chúng kết thúc theo cách nào và bước nào hết thời gian.

Các trường log/metric hữu ích gồm:

- Mã lượt dừng, mã instance/worker và nguyên nhân dừng.
- Thời điểm chuyển pha cùng thời gian còn lại, dùng khoảng thời gian đơn điệu cho phép tính.
- Số công việc đang chạy lúc bắt đầu drain; số hoàn tất, lỗi, bị hủy và chưa kết thúc.
- Thời lượng từng bước cleanup, bước thất bại và trạng thái tài nguyên cuối cùng.
- Kết quả thoát quan sát được ở lớp quản lý; có bị cưỡng chế hay không.

Không đưa payload, token hay thông tin nhạy cảm của request vào log shutdown. Khi có nhiều worker, số đếm phải kèm worker hoặc được tổng hợp đúng phạm vi. Log “đã nhận yêu cầu dừng” chỉ chứng minh bước đầu, không chứng minh cleanup đã xong.

Một nhật ký giả định có thể là:

```text
shutdown_requested worker=local-1 in_flight=2
admission_closed worker=local-1
request_finished request=A outcome=completed
cancel_requested count=1
request_finished request=B outcome=cancelled
resource_close name=fake-pool outcome=completed
shutdown_finished unfinished=0 cleanup_ok=true
```

Các dòng trên chỉ minh họa tên sự kiện. Nếu một task không kết thúc, báo cáo phải giữ `unfinished > 0`; không đổi nhãn thành “graceful thành công” chỉ để có dòng cuối đẹp.

## Lỗi thường gặp và cách sửa

| Dấu hiệu trong thiết kế hoặc log giả | Nguyên nhân cần xem xét | Hướng sửa |
|---|---|---|
| Pool đã đóng nhưng request còn truy vấn | Đóng tài nguyên trước khi người sử dụng kết thúc | Vẽ đồ thị phụ thuộc, chuyển đóng pool xuống sau drain/hủy đã được xác nhận |
| Shutdown luôn chạm hạn dù request đã hết | Vòng lặp nền hoặc task không có chủ sở hữu | Liệt kê task ứng dụng tạo, quy định cơ chế dừng từng loại |
| Hết timeout nhưng tiến trình vẫn chưa ra | Timeout chỉ bao một pha, cleanup treo, thread còn chạy hoặc task không hợp tác | Đối chiếu phạm vi timeout, dùng ngân sách chung và hạn ngoài |
| Request mới vẫn được nhận sau khi bắt đầu drain | Cổng nhận việc và đăng ký không đồng bộ, hoặc định tuyến chưa cập nhật | Phân biệt cổng ứng dụng, listener và lớp định tuyến; sửa cửa sổ chuyển tiếp |
| Thử lại tạo bản ghi trùng sau lần phát hành | Commit đã xong nhưng phản hồi chưa đến khách | Thêm mã thao tác, kiểm tra trùng và tra cứu kết quả |
| Đã trả phản hồi nhưng việc nền bị mất | Nhầm việc trong bộ nhớ với việc đã được lưu bền vững | Chọn lưu bền vững hoặc công khai rằng công việc chỉ là best-effort |
| Shutdown lặp lại gây lỗi đóng tài nguyên | Nhiều bên cùng sở hữu hoặc nhiều chuỗi cleanup đồng thời | Chỉ định một chủ sở hữu và chia sẻ cùng kết quả shutdown |

## Bài thực hành

Các bài tập dưới đây làm trên giấy hoặc bằng cách đọc mã. Không cần mở máy chủ, tạo tải hay dừng dịch vụ thật.

**Bài 1: Ngân sách không khớp.** Một chương trình có hạn ngoài 24 giây tính từ lúc bắt đầu rút khỏi định tuyến. Nhóm dự kiến dành 3 giây rút định tuyến, 15 giây drain, 3 giây hủy, 4 giây cleanup và 2 giây dự phòng. Đầu ra: tính tổng, mức vượt hạn và drain tối đa nếu giữ nguyên các pha khác.

**Bài 2: Bộ đếm bằng không quá sớm.** Endpoint trả về một generator xuất nội dung và giảm `in_flight` ngay sau khi tạo generator. Shutdown thấy bộ đếm bằng không rồi đóng nguồn dữ liệu. Đầu ra: chỉ ra mốc đếm sai, đề xuất mốc giảm đúng và quy tắc giải phóng nguồn khi khách ngắt stream.

**Bài 3: Hủy sau commit.** Bản ghi thử nghiệm đã được commit, nhưng khách mất kết nối trước khi nhận phản hồi. Đầu ra: đánh giá nhận định “request bị hủy nên chưa tạo bản ghi”, rồi mô tả một giao thức thử lại và tra cứu tránh tạo trùng.

**Bài 4: Chỉnh mô hình offline.** Trên giấy, sửa `local_scenario()` để mở `allow_b` và chờ task B hoàn tất trước khi gọi shutdown. Đầu ra: nêu thay đổi tham chiếu task, viết đủ năm trường dự kiến trong `StopReport` khi cleanup còn ngân sách, và cho biết C có còn bị từ chối không. Không thực thi mã.

**Bài 5: Đặt readiness ở hook cuối đời.** Nhóm muốn bộ định tuyến ngừng chọn instance từ trước khi drain, nhưng chỉ đổi readiness trong xử lý `lifespan.shutdown`. Đầu ra: đánh giá thiết kế và viết một trình tự phối hợp từ rút định tuyến đến đóng tài nguyên, nêu cách xử lý yêu cầu còn đến trong cửa sổ chuyển tiếp.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tổng là `3 + 15 + 3 + 4 + 2 = 27 giây`, vượt 3 giây. Giữ các pha khác thì drain tối đa là `24 - 3 - 3 - 4 - 2 = 12 giây`. Cần kiểm tra 12 giây có đáp ứng loại request thực tế hay phải thay đổi cách xử lý công việc dài.
2. Mốc giảm bộ đếm là sai: trả generator chưa phải gửi hết nội dung. Quyền sở hữu nguồn dữ liệu phải kéo dài đến khi stream hoàn tất hoặc bị đóng. Đặt phần giảm đếm và giải phóng tài nguyên trong đường kết thúc stream, bao gồm trường hợp khách ngắt; với WSGI cần hỗ trợ `close()` của iterable theo hợp đồng máy chủ.
3. Không. Trạng thái giao dịch đã commit độc lập với trạng thái truyền phản hồi. Khách dùng lại một mã thao tác ổn định; máy chủ lưu mã cùng kết quả theo cơ chế bền vững, trả kết quả cũ cho lần gửi trùng và cho phép tra cứu theo mã. Cách này tránh suy kết quả nghiệp vụ từ lỗi kết nối hoặc tạo mã mới cho mỗi lần thử.
4. Giữ tham chiếu `b = service.submit("B", allow_b)`, sau đó thêm `allow_b.set()` và `await b` trước shutdown. Khi cả A và B đã hoàn tất, báo cáo dự kiến là `StopReport(completed=('A', 'B'), cancelled=(), failed=(), unfinished=(), resource_closed=True)`. C vẫn nhận `None` vì cổng nhận việc đã đóng; không phụ thuộc drain còn bao nhiêu task.
5. Chưa đáp ứng vì hook cuối đời không phải thông báo rút định tuyến sớm. Trình tự phù hợp là thông báo không sẵn sàng và phối hợp rút định tuyến, đóng cổng nhận việc, drain việc cũ, yêu cầu hủy và xác nhận task kết thúc nếu hết hạn drain, rồi đóng tài nguyên trong hook cuối đời theo trình tự máy chủ. Trong cửa sổ chuyển tiếp, cổng ứng dụng từ chối sớm trước tác động nghiệp vụ. Các pha vẫn phải nằm trong ngân sách ngoài, không chờ định tuyến vô hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao readiness có thể chuyển sang không sẵn sàng trong khi liveness vẫn đạt?
2. `asyncio.wait()` hết timeout có tự hủy các task chưa xong không? Bên sở hữu phải làm gì tiếp?
3. Vì sao không thể dùng keep-alive timeout làm giới hạn toàn bộ shutdown?
4. Vì sao tính thời gian còn lại bằng đồng hồ đơn điệu thay vì giờ lịch?
5. Nếu hai hook cùng yêu cầu dừng, một dịch vụ tái sử dụng nên chia sẻ kết quả shutdown thế nào? Mô hình bài học khác ở điểm nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Readiness trả lời có nên giao việc mới, còn liveness đánh giá tiến trình còn hoạt động hợp lệ. Khi drain, tiến trình vẫn cần sống để hoàn tất việc cũ; coi nó chết quá sớm sẽ phá ngân sách dừng.
2. Không. `asyncio.wait()` trả tập còn chờ; bên sở hữu phải áp dụng chính sách hủy hoặc bàn giao, chờ có giới hạn và đọc kết quả. Chỉ gọi `cancel()` chưa xác nhận tác vụ đã thoát.
3. Keep-alive timeout giới hạn chờ giữa các lần sử dụng kết nối theo định nghĩa máy chủ, không bao trọn drain, tác vụ nền và cleanup. Các pha dừng cần deadline riêng nằm trong hạn ngoài.
4. Giờ lịch có thể bị điều chỉnh khiến khoảng thời gian tính được nhảy tới hoặc lùi. Đồng hồ đơn điệu phù hợp đo khoảng thời gian; mỗi bước dùng `max(0, deadline - now)` để không nhận lại ngân sách đã tiêu.
5. Chỉ một bên tạo tác vụ shutdown; các bên sau chờ cùng tác vụ hoặc kết quả, tránh đóng pool song song. Mô hình cố ý báo lỗi lần gọi thứ hai để giữ phạm vi nhỏ, không phải mẫu API idempotent hoàn chỉnh cho dịch vụ tái sử dụng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra lớp sở hữu cổng nhận việc, registry tác vụ và hạn buộc dừng; không nhầm phạm vi một worker với toàn bộ dịch vụ.
- [ ] Kiểm tra cổng và ghi nhận việc mới phối hợp nhất quán; sau khi đóng cổng không tạo tác động nghiệp vụ mới.
- [ ] Mốc giảm `in_flight` bao phủ cả kết thúc stream và công việc gắn với request, kể cả đường lỗi hoặc ngắt kết nối.
- [ ] Tính được các mốc pha từ cùng điểm bắt đầu và chứng minh tổng ngân sách không vượt hạn ngoài.
- [ ] Từng bước chờ nhận thời gian còn lại theo đồng hồ đơn điệu; có thời gian dành cho cleanup và dự phòng.
- [ ] Tác vụ được yêu cầu hủy vẫn được theo dõi đến khi kết thúc; báo cáo giữ riêng thành công, lỗi, hủy và chưa xong.
- [ ] Đóng tài nguyên theo thứ tự phụ thuộc; không báo `resource_closed=True` khi còn tác vụ dùng tài nguyên hoặc đóng chưa hoàn tất.
- [ ] Có quy tắc cho gọi dừng lặp lại, tránh hai chuỗi cleanup cùng sở hữu một tài nguyên.
- [ ] Luồng đã commit nhưng mất phản hồi có mã thao tác và cơ chế tra cứu/chống trùng; không giả định hủy tự rollback.
- [ ] Đối chiếu bằng mô hình trong bộ nhớ hoặc nhật ký giả, không mở cổng, gửi tín hiệu hay tác động dịch vụ thật; log không chứa payload hoặc bí mật.

## Kết luận

Một thiết kế dừng tốt có bốn phần gắn nhau: **ranh giới nhận việc rõ ràng, tập công việc có chủ sở hữu, ngân sách dừng có thể tính được và chính sách nghiệp vụ khi không kịp hoàn tất**. Máy chủ có thể hỗ trợ drain kết nối, nhưng ứng dụng vẫn phải quản lý tác vụ nền, giao dịch, tài nguyên và khả năng thử lại. Chỉ coi một lượt dừng là graceful thành công khi công việc và cleanup đã đạt tiêu chí đề ra, không chỉ vì tiến trình cuối cùng đã thoát.

## Tài liệu tham khảo

- [Python 3.11 — Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html): Tra cứu yêu cầu hủy, trạng thái task, `asyncio.wait()` và timeout theo deadline.
- [Python 3.11 — Event Loop](https://docs.python.org/3.11/library/asyncio-eventloop.html#asyncio.loop.time): Tra cứu `loop.time()` để đo ngân sách bằng đồng hồ đơn điệu.
- [ASGI — Lifespan Protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html): Tra cứu thứ tự sự kiện shutdown và thông điệp hoàn tất hoặc thất bại của ứng dụng.
- [Uvicorn 0.30.6 — Server implementation](https://github.com/Kludex/uvicorn/blob/0.30.6/uvicorn/server.py): Đối chiếu phạm vi timeout graceful, yêu cầu hủy task và bước shutdown lifespan trong phiên bản được phân tích.
- [Gunicorn 23.0.0 — Settings](https://github.com/benoitc/gunicorn/blob/23.0.0/docs/source/settings.rst#graceful-timeout): Tra cứu `graceful_timeout` và phân biệt nó với timeout worker im lặng.
- [PEP 3333 — Specification Details](https://peps.python.org/pep-3333/#specification-details): Tra cứu trách nhiệm gọi `close()` của iterable phản hồi WSGI khi kết thúc bình thường hoặc sớm.
