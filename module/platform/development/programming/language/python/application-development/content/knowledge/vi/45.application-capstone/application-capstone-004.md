# Chọn phiên bản Python, máy chủ WSGI hoặc ASGI và mô hình đồng thời theo tải cùng tài nguyên

> **Trọng tâm bài học:** chọn runtime, giao diện máy chủ và mức đồng thời bằng đường đi nghiệp vụ cùng ngân sách CPU, RAM và DB, thay vì dùng một công thức worker cố định. **Nguyên tắc cốt lõi:** tính cả trạng thái thay thế worker và tách kết luận thiết kế từ dữ kiện trung bình khỏi bằng chứng tương thích hay phân vị độ trễ đã được xác nhận.

## Mục tiêu học tập

- Chọn một nhánh Python dựa trên vòng đời hỗ trợ, hệ điều hành, phụ thuộc và cách tái tạo môi trường.
- Phân biệt giao diện WSGI/ASGI với framework, máy chủ và mô hình đồng thời.
- Lập ngân sách CPU, bộ nhớ, kết nối cơ sở dữ liệu và thời gian chờ cho một cấu hình cụ thể.
- Giải thích vì sao tăng luồng, tiến trình hoặc coroutine không tạo thêm năng lực cho mọi tài nguyên.
- Viết bản ghi quyết định kiến trúc có giả định, phương án bị loại và điều kiện phải xét lại.

Một quyết định triển khai tốt không bắt đầu bằng câu hỏi “máy có bao nhiêu lõi thì chạy bao nhiêu worker?”. Nó bắt đầu bằng đường đi của một nghiệp vụ: bao lâu thực sự dùng CPU, bao lâu chờ dữ liệu, giữ tài nguyên nào trong lúc chờ và điều gì xảy ra khi một tiến trình được thay thế.

Trong đồ án ứng dụng Python, cùng một miền nghiệp vụ có thể xuất hiện dưới dạng công cụ dòng lệnh, API web và tác vụ nền. Chúng có thể dùng chung quy tắc nghiệp vụ, nhưng không nhất thiết dùng chung tiến trình hoặc ngân sách đồng thời. Bài này lập một quyết định kiến trúc cho nền tảng quản lý công việc nội bộ giả tưởng **Việc Nhỏ**, thuộc quyền sở hữu của nhóm đồ án.

**Kết luận đề xuất của tình huống:** chọn CPython **3.14.11, bản thông thường có GIL**, Django **5.2.20**, máy chủ **Gunicorn 27.0.1**, giao diện **WSGI**, hai tiến trình web, mỗi tiến trình bốn luồng xử lý yêu cầu. Báo cáo dài được giao cho dịch vụ tác vụ nền có tài nguyên riêng. Đây là phương án thiết kế dựa trên dữ kiện tĩnh, không phải chứng nhận hiệu năng hoặc tuyên bố bộ phiên bản đã được chạy cùng nhau.

## 1. Bối cảnh và ranh giới bằng chứng

Có ba loại thông tin trong bài, không được trộn lẫn:

| Loại | Ý nghĩa | Không được suy ra |
|---|---|---|
| Dữ kiện đề bài | Các con số giả lập, cố định để tính trên giấy | Đã đo một hệ thống thật |
| Thông tin tài liệu | Ngữ nghĩa giao diện, tham số và hỗ trợ phiên bản đã đọc từ nguồn chính thức | Mọi phụ thuộc của đồ án đều tương thích |
| Kết luận thiết kế | Suy luận từ hai loại trên | Đã đạt p95, đã sẵn sàng phát hành |

**Mốc đối chiếu tài liệu: 17/12/2026, UTC.** Ngày đối chiếu không phải ngày phát hành phần mềm. Ví dụ, trang phát hành Python 3.14.11 ghi ngày 08/12/2026; đó là một mốc khác. Không coi số phiên bản trong bài là “mới nhất” ở mọi thời điểm. [Trang phát hành Python 3.14.11](https://www.python.org/downloads/release/python-31411/).

Phạm vi thực hành chỉ gồm đọc tài liệu, phân tích dữ liệu cố định và soạn cấu hình dạng văn bản. Không khởi động máy chủ, gửi lưu lượng, dò địa chỉ, chạy thử mạng, tạo tải hoặc tìm giới hạn làm cạn tài nguyên. Tất cả tên ứng dụng, dữ kiện nghiệp vụ và ngân sách dưới đây đều thuộc tình huống học tập giả tưởng.

## 2. Đề bài: hồ sơ của nền tảng Việc Nhỏ

Ứng dụng phục vụ việc tạo công việc, gán người phụ trách, đổi trạng thái và xem danh sách có phân trang. API dùng view đồng bộ và Django ORM đồng bộ. CLI quản trị dùng lại tầng dịch vụ nghiệp vụ; CLI không cần WSGI hay ASGI.

### 2.1. Yêu cầu chức năng và trải nghiệm

- Chưa có WebSocket, thông báo đẩy, long-polling hay luồng phản hồi kéo dài.
- Không gọi dịch vụ bên ngoài trong đường xử lý web của tình huống này.
- Mỗi yêu cầu có tối đa một kết nối đến một cơ sở dữ liệu; không tạo luồng hoặc pool con trong view.
- Danh sách trả tối đa 50 công việc; thân yêu cầu nghiệp vụ tối đa 64 KiB.
- Báo cáo tổng hợp nhận một mã công việc nền thay vì giữ kết nối HTTP chờ kết quả.
- Mục tiêu trải nghiệm: p95 thời gian phản hồi đầu cuối không quá 250 ms cho nhóm API CRUD. Đây là **mục tiêu**, chưa có số liệu xác nhận đạt.

### 2.2. Dữ kiện tĩnh để tính toán

Những số sau là các đại lượng giả lập do đề bài quy định, không phải kết quả đo trong lần soạn bài:

| Đại lượng | Giá trị cố định | Phạm vi |
|---|---:|---|
| Lưu lượng nghiệp vụ ở cửa sổ kế hoạch | 16 yêu cầu/giây | Toàn bộ dịch vụ web, không phải mỗi worker |
| Thời gian trung bình giữ một luồng xử lý | 120 ms/yêu cầu | Từ khi bắt đầu xử lý đến khi hoàn tất; chưa tính chờ trước worker |
| CPU trung bình cho một yêu cầu | 12 ms CPU/yêu cầu | Đã nằm trong 120 ms trên |
| Phần chờ trung bình còn lại | 108 ms/yêu cầu | Đã nằm trong 120 ms trên |
| Thời gian hoạt động DB trung bình | 30 ms/yêu cầu | Là một phần của thời gian xử lý, không cộng thêm vào 120 ms |
| Tài nguyên nhóm tiến trình web | 2 vCPU, 1.024 MiB RAM | Cả master và các web worker |
| Nền bộ nhớ một web worker | 140 MiB | Chưa cộng phần tăng thêm của luồng và yêu cầu |
| Bộ nhớ tăng thêm mỗi luồng xử lý | 3 MiB | Giả định kế hoạch, không phải hằng số của Python |
| Bộ nhớ tăng thêm mỗi yêu cầu đang xử lý | 4 MiB | Đã giả định giới hạn thân, trang kết quả và bộ đệm |
| Ngân sách master | 40 MiB | Một master |
| Dự phòng khác trong nhóm web | 160 MiB | Bộ đệm, thư viện, dao động và chi phí chưa mô hình hóa |
| Ngân sách kết nối DB của toàn ứng dụng | 20 | Gồm web, nền và phần dự phòng |
| Phân bổ DB cho tác vụ nền | Tối đa 2 | Tính cả mọi tiến trình nền cùng lúc |
| Phân bổ DB cho quản trị hoặc migration | Tối đa 2 | Không đồng thời thêm CLI ngoài phân bổ này |
| Ngân sách dịch vụ tác vụ nền | 1 vCPU, 512 MiB | Tách khỏi nhóm web; chỉ một tác vụ tính toán chạy cùng lúc |

Giả định vận hành để xét cấp phát: khi thay thế các worker trong cùng master, có thể tồn tại hai thế hệ worker; tối đa bốn web worker cùng tồn tại. Không mặc định có thêm một bản sao web thứ hai ngoài kế hoạch này. Nếu nền tảng tạo hai container riêng khi triển khai, phải lập ngân sách theo container và theo tổng kết nối DB toàn hệ thống, không áp dụng máy móc phép tính một master dưới đây.

Tình huống chưa cung cấp phân phối độ trễ, độ lệch phân phối yêu cầu giữa worker hoặc chi phí thư viện DB thực tế. Vì vậy không có cơ sở toán học để kết luận p95 đạt 250 ms chỉ từ số trung bình.

## 3. Chọn Python: chọn cả nhánh, bản vá và kiểu build

### 3.1. Bộ lọc trước khi chọn

Một lựa chọn Python cần trả lời được năm câu:

1. Nhánh còn được hỗ trợ trong khoảng thời gian dự án dự kiến sử dụng không?
2. Framework và các phụ thuộc trực tiếp có công bố hỗ trợ nhánh đó không?
3. Phụ thuộc có phần mở rộng C có gói phù hợp với hệ điều hành, kiến trúc CPU và kiểu build không?
4. Môi trường phát triển, CI, CLI, web và tác vụ nền có thể dùng cùng một bộ phiên bản không?
5. Có thể cập nhật bản vá và quay lại artifact trước đó mà không phá khả năng đọc dữ liệu không?

Theo bảng vòng đời được đối chiếu, Python 3.13 đang ở giai đoạn chỉ nhận bản sửa bảo mật, còn 3.14 và 3.15 ở giai đoạn bảo trì lỗi. Vòng đời là thông tin thay đổi theo thời gian, cần kiểm tra lại khi nâng cấp. [Python Developer’s Guide: Status of Python versions](https://devguide.python.org/versions/).

| Ứng viên | Nhận xét cho đồ án | Quyết định |
|---|---|---|
| CPython 3.13 thông thường | Có thể phù hợp khi bộ phụ thuộc đã cố định; nhưng chỉ còn giai đoạn sửa bảo mật theo nguồn trên | Phương án tương thích dự phòng, không chọn làm nhánh khởi đầu của tình huống |
| CPython 3.14 thông thường | Vẫn thuộc giai đoạn bảo trì lỗi; Django 5.2 có công bố hỗ trợ | Chọn cho thiết kế |
| CPython 3.15 | Không được coi là không ổn định chỉ vì mới hơn; nhưng bộ tài liệu Django 5.2 được dùng ở đây không công bố hỗ trợ nhánh này | Chưa chọn, cần một hồ sơ tương thích khác |
| CPython free-threaded | Thay đổi giả định đồng thời và yêu cầu kiểm tra phụ thuộc | Không thuộc cấu hình của bài |

Django 5.2 công bố hỗ trợ Python 3.14 từ bản 5.2.8. Điều này hỗ trợ việc chọn cặp **nhánh** Python/Django; nó không chứng minh driver DB, middleware riêng và mọi thư viện của ứng dụng đều hoạt động. [Ghi chú phát hành Django 5.2, mục Python compatibility](https://docs.djangoproject.com/en/5.2/releases/5.2/).

Bài lấy Python **3.14.11** và Django **5.2.20** làm mốc cụ thể để người học không viết một quyết định mơ hồ như “Python 3”. Ghi chú Django 5.2.20 mang ngày 02/12/2026. Việc thấy trang phát hành không thay thế việc kiểm tra gói cài và artifact. [Django 5.2.20 release notes](https://docs.djangoproject.com/en/5.2/releases/5.2.20/).

### 3.2. GIL không đồng nghĩa “không làm đồng thời được”

Trong CPython thông thường, GIL giới hạn việc thực thi mã Python trong một tiến trình: nhiều luồng không có nghĩa nhiều luồng cùng thực thi bytecode Python trên nhiều lõi. Tuy vậy, luồng vẫn hữu ích khi công việc dành nhiều thời gian chờ I/O. Tiến trình riêng có bộ nhớ và GIL riêng, đổi lại tốn tài nguyên hơn. [Python 3.14: threading](https://docs.python.org/3.14/library/threading.html).

Tình huống có 12 ms CPU trong 120 ms giữ luồng, nên dùng một số luồng hữu hạn là lựa chọn có lý cho phần chờ. Không suy ra rằng bốn luồng làm phần CPU nhanh gấp bốn.

Free-threaded là một lựa chọn build riêng, không phải đặc tính tự động bật cho mọi cài đặt Python 3.14. Một số extension chưa phù hợp có thể bật GIL trở lại. Bài chủ động giữ bản build có GIL để không đổi đồng thời cả mô hình thực thi lẫn hệ phụ thuộc. [Python 3.14: Free-threading Python](https://docs.python.org/3.14/howto/free-threading-python.html).

Dù có GIL, vẫn phải bảo vệ trạng thái dùng chung. Hai yêu cầu đổi cùng một công việc cần quy tắc giao dịch hoặc cập nhật có điều kiện ở DB; một khóa trong bộ nhớ của worker không điều phối được các worker khác.

### 3.3. Ghim môi trường, không chỉ ghim requirements

Hồ sơ phát hành nên ghi đủ:

```text
Interpreter: CPython 3.14.11, standard GIL-enabled build
OS/architecture: Linux x86_64 của tình huống
Web framework: Django 5.2.20
Web server candidate: Gunicorn 27.0.1, gthread
Application interface: WSGI
Dependency lock: phải bao gồm phụ thuộc bắc cầu và hash của artifact
Base image/artifact digest: chưa xác minh trong bài
Database driver/version: chưa chốt, còn là điều kiện chặn phát hành
Compatibility results: chưa thực hiện, không được ghi PASS
```

`venv` tách bộ gói, không thay thế việc quản lý bản Python bên dưới. Khai báo `requires-python` là một ràng buộc tương thích, không tự cài đúng interpreter hoặc khóa phiên bản từng thư viện. Artifact triển khai phải gắn với interpreter, hệ điều hành và lock đã được xác nhận, không dùng một nhãn thay đổi âm thầm.

Nguồn của Gunicorn 27.0.1 khai báo `requires-python >=3.10`, nhưng classifier đọc được chỉ liệt kê đến Python 3.13. Khoảng phiên bản cho phép cài không phải bằng chứng đã kiểm chứng 3.14. Vì vậy Gunicorn là **ứng viên máy chủ đã chọn về kiến trúc**, còn tương thích của cả bộ vẫn là điều kiện phải xác nhận trước phát hành. [Metadata tại tag Gunicorn 27.0.1](https://raw.githubusercontent.com/benoitc/gunicorn/27.0.1/pyproject.toml).

## 4. WSGI và ASGI giải quyết điều gì?

### 4.1. Đừng trộn bốn lớp

| Lớp | Vai trò | Ví dụ trong thiết kế |
|---|---|---|
| Nghiệp vụ/framework | Định tuyến, quyền truy cập, giao dịch, biểu diễn dữ liệu | Django và mã Việc Nhỏ |
| Giao diện ứng dụng | Hợp đồng giữa máy chủ và ứng dụng | WSGI; ASGI là phương án khác |
| Máy chủ ứng dụng | Nạp callable, quản lý vòng đời và chuyển yêu cầu cho ứng dụng | Gunicorn với worker phù hợp |
| Biên dịch vụ | Kết thúc TLS, phục vụ tệp tĩnh, giới hạn thân, quản lý hàng chờ theo hợp đồng | Proxy do nhóm sở hữu, tài nguyên riêng |

**WSGI** mô tả hợp đồng gọi ứng dụng đồng bộ, điển hình là `application(environ, start_response)` trả về iterable chứa các phần thân dạng bytes. WSGI không quy định một tiến trình, một luồng hay số worker bắt buộc. [PEP 3333: WSGI v1.0.1](https://peps.python.org/pep-3333/).

**ASGI 3.0** dùng callable bất đồng bộ nhận `scope`, `receive`, `send`; dữ liệu được trao đổi dưới dạng sự kiện. Nó phù hợp để biểu diễn vòng đời giao thức như HTTP hoặc WebSocket; thời gian sống của scope phụ thuộc giao thức. [Đặc tả ASGI 3.0](https://asgi.readthedocs.io/en/stable/specs/main.html).

Vì thế “chọn ASGI” không có nghĩa “mỗi kết nối có một CPU riêng”, còn “chọn WSGI” không có nghĩa “chỉ phục vụ được một người dùng”. Máy chủ và worker mới quyết định cách thực thi các hợp đồng đó.

### 4.2. Ma trận quyết định theo đường đi nghiệp vụ

| Đặc điểm ứng dụng | WSGI + luồng hữu hạn | ASGI + event loop |
|---|---|---|
| CRUD ngắn, ORM đồng bộ, không streaming | Ít tầng thích nghi, dễ giữ giao dịch đồng bộ | Có thể chạy được, chưa chắc mang lợi ích rõ ràng |
| Chờ nhiều thao tác I/O có thư viện async xuyên suốt | Luồng bị giữ trong lúc chờ | Có cơ sở tận dụng thời gian chờ |
| WebSocket hoặc nhiều kết nối lâu dài | Không phải giao diện phù hợp cho WebSocket | Phù hợp hơn về giao diện |
| Tính toán Python thuần dài | Chiếm tài nguyên xử lý | Vẫn chặn event loop nếu đặt trực tiếp trong coroutine |
| Thư viện đồng bộ không thể thay thế | Dùng trực tiếp với giới hạn luồng | Cần cầu nối/pool hữu hạn; không tự biến thành async |

Bảng là định hướng thiết kế, không phải bảng xếp hạng tốc độ. Với Django 5.2, view async có thể chạy dưới WSGI nhưng không tạo thành một ngăn xếp async đầy đủ. Middleware đồng bộ và các ranh giới ORM cũng phải được xét khi chọn ASGI. [Django 5.2: Asynchronous support](https://docs.djangoproject.com/en/5.2/topics/async/).

**Áp dụng:** Việc Nhỏ hiện không cần kết nối lâu dài, dùng giao dịch đồng bộ và có số yêu cầu đồng thời nhỏ theo dữ kiện. WSGI đáp ứng hợp đồng nghiệp vụ với ít thay đổi nhất. Chọn ASGI chỉ để “hiện đại hơn” sẽ thêm việc quản lý các cầu nối mà chưa có nhu cầu cụ thể bù lại.

Máy chủ ASGI như Uvicorn là một ứng viên cần đánh giá nếu yêu cầu tương lai thực sự chuyển sang xử lý async. Không thay callable WSGI bằng callable ASGI trong cùng một cấu hình worker mà không đổi đúng hợp đồng nạp ứng dụng.

## 5. Chọn mô hình đồng thời: đếm đúng đơn vị

- **Tiến trình web:** một bản runtime và ứng dụng, có bộ nhớ riêng. Hai tiến trình không chia sẻ biến toàn cục nghiệp vụ.
- **Luồng web:** chia sẻ bộ nhớ trong một tiến trình; mỗi luồng xử lý có thể bị giữ khi dùng thư viện I/O đồng bộ.
- **Coroutine/task:** đơn vị được event loop lập lịch hợp tác; phải có điểm nhường điều khiển phù hợp. Số task không phải số lõi.
- **Worker nền:** tiến trình hoặc dịch vụ nhận công việc từ hàng đợi bền vững. Nó không phải một request thread của máy chủ web.

`await` một thao tác không có nghĩa mọi phần phía sau nó đều không chặn. `asyncio.to_thread()` giúp chuyển việc chặn ra luồng, nhưng không tạo giới hạn bộ nhớ hoặc bảo đảm việc CPU thuần Python chạy song song. [Python 3.14: Coroutines and tasks, mục Running in threads](https://docs.python.org/3.14/library/asyncio-task.html#running-in-threads).

### 5.1. Vì sao chọn hai tiến trình, mỗi tiến trình bốn luồng?

Ở mức cấu trúc:

```text
Proxy thuộc nhóm đồ án (ngân sách riêng)
                |
        Gunicorn master
          /           \
     worker A       worker B
     4 luồng        4 luồng
          \           /
          DB: ngân sách chung

Yêu cầu báo cáo -> bản ghi công việc bền vững -> dịch vụ nền riêng
CLI quản trị  -> tầng nghiệp vụ -> DB trong phân bổ quản trị
```

Sơ đồ sau làm rõ quan hệ giữa đường CRUD, đường báo cáo và ngân sách dùng chung; các mũi tên là luồng trách nhiệm, không phải lệnh gửi yêu cầu:

```mermaid
flowchart TD
    U["Nghiệp vụ nội bộ Việc Nhỏ"] --> P["Proxy do nhóm sở hữu"]
    P --> M["Master Gunicorn"]
    M --> A["Worker A: bốn luồng"]
    M --> B["Worker B: bốn luồng"]
    A --> S["Tầng dịch vụ đồng bộ"]
    B --> S
    S --> D["DB với ngân sách chung 20 kết nối"]
    S --> O["Ý định báo cáo lưu bền vững"]
    O --> N["Dịch vụ nền có tài nguyên riêng"]
    N --> D
    C["CLI trong phân bổ quản trị"] --> D
```

Gunicorn có mô hình master quản lý worker; `gthread` dùng thread pool trong mỗi worker. Bài chọn mô hình này cho các view đồng bộ, không dùng greenlet hoặc monkey patch. [Thiết kế tại tag Gunicorn 27.0.1](https://raw.githubusercontent.com/benoitc/gunicorn/27.0.1/docs/content/design.md).

Hai tiến trình tạo hai miền cách ly lỗi tiến trình và có thể sử dụng nhiều hơn một lõi cho các phần CPU. Bốn luồng mỗi tiến trình tạo tám vị trí xử lý ứng dụng đồng thời trong điều kiện bình thường. Đây không phải tám kết nối TCP tối đa, tám người dùng, hay một cam kết tám yêu cầu luôn tiến triển cùng tốc độ.

Nếu chỉ còn một worker, còn bốn vị trí xử lý; không được kết luận mục tiêu p95 vẫn đạt. Hai worker trong cùng nhóm tài nguyên cũng không tạo khả năng chịu lỗi cả máy chủ. Khả dụng nhiều máy là một quyết định khác và làm thay đổi tổng ngân sách DB.

## 6. Tính ngân sách từ dữ kiện cố định

### 6.1. Đồng thời trung bình

Đổi đơn vị trước:

```text
W = 120 ms = 0,120 giây
lambda = 16 yêu cầu/giây
L = lambda × W = 16 × 0,120 = 1,92 yêu cầu
```

Theo quan hệ giữa số công việc trung bình trong hệ thống, tốc độ hoàn tất và thời gian lưu trung bình, kết quả 1,92 chỉ có ý nghĩa với cùng ranh giới và một cửa sổ vận hành ổn định. Ở đây ranh giới là **phần xử lý đang giữ luồng**, không phải toàn bộ thời gian đầu cuối có hàng chờ.

Nếu chọn hai worker `sync`, mỗi worker một yêu cầu, hệ thống chỉ có hai vị trí xử lý. Tỷ lệ sử dụng vị trí theo phép tính lý tưởng là `1,92 / 2 = 96%`, để lại ít dư địa. Với tám vị trí của `gthread`, tỷ lệ tương ứng là `1,92 / 8 = 24%`.

Không được làm tròn 1,92 thành hai rồi coi hai vị trí là đủ cho p95. Cũng không nhân lưu lượng với p95 mục tiêu để tuyên bố đã tìm được phân vị của số yêu cầu đồng thời. Độ biến thiên, tranh chấp khóa và phân phối yêu cầu chưa có trong đề.

### 6.2. CPU

```text
Nhu cầu CPU trung bình = 16 × 0,012 = 0,192 CPU-giây/giây
Tỷ lệ so với ngân sách 2 vCPU = 0,192 / 2 = 9,6%
```

Đây là mức dùng trung bình dự kiến của **phần CPU yêu cầu web theo mô hình**, chưa phải số CPU thực tế của container. Master, thu gom rác, logging và biến động có thể làm con số khác đi. CPU nhẹ không có nghĩa DB hoặc luồng cũng nhẹ.

Một tác vụ báo cáo cần nhiều giây CPU không được cộng vào 12 ms của CRUD rồi bỏ qua. Nó đã được tách sang dịch vụ nền có ngân sách riêng. Không tạo một process pool mới cho từng yêu cầu web; cách đó nhân số tiến trình ngoài bản kế hoạch.

### 6.3. Bộ nhớ, kể cả lúc thay thế worker

Cách tính bảo thủ không dựa vào việc chia sẻ trang nhớ sau fork:

```text
Mỗi worker ở 4 yêu cầu đang xử lý:
140 + (4 × 3) + (4 × 4) = 168 MiB

Bình thường:
40 + (2 × 168) + 160 = 536 MiB
Dư so với 1.024 MiB: 488 MiB

Hai thế hệ worker cùng tồn tại trong một master:
40 + (4 × 168) + 160 = 872 MiB
Dư so với 1.024 MiB: 152 MiB
```

152 MiB là phần dư trong mô hình giả định, không phải giới hạn sai số đã được chứng minh. Nếu mỗi yêu cầu giữ dữ liệu lớn hơn 4 MiB, nếu thư viện bổ sung cache hoặc nếu quy trình triển khai có thêm master, phải lập lại bảng. Không coi bộ nhớ nền 140 MiB là đặc tính cố định của Django.

Phần dữ liệu nằm trong hàng chờ, kết nối giữ sống và bộ đệm phải nằm trong dự phòng hoặc có ngân sách riêng được xác nhận. Do đó cấu hình số luồng chưa đủ: hợp đồng biên phải giới hạn thân yêu cầu, số yêu cầu được nhận xử lý và lượng công việc chờ. Không dùng hàng chờ vô hạn để che một ràng buộc bộ nhớ.

### 6.4. Kết nối DB: tính cả bản sao, không chỉ truy vấn đang chạy

Với giả định mỗi request thread có thể giữ một kết nối đến một DB:

```text
Web bình thường:                  2 × 4 = 8
Web khi có hai thế hệ worker:     4 × 4 = 16
Tác vụ nền:                              2
Quản trị/migration dự phòng:             2
Tổng trường hợp triển khai:       16 + 2 + 2 = 20
```

Django quản lý kết nối theo luồng; khi dùng kết nối duy trì, số kết nối mở có thể lớn hơn số truy vấn đang thực thi. [Django 5.2: Databases, Persistent connections và Caveats](https://docs.djangoproject.com/en/5.2/ref/databases/#persistent-connections).

Phép tính `16 × 0,030 = 0,48` chỉ cho số hoạt động DB trung bình theo dữ kiện, không phải quyền chỉ cấp một kết nối. Một kết nối nhàn rỗi vẫn chiếm một phần ngân sách kết nối.

Ở đây trường hợp triển khai đã dùng hết phân bổ 20, kể cả phần dự phòng hai kết nối. Nếu mở thêm CLI tùy ý hoặc thêm replica, giả định bị vi phạm. Không tăng threads trước khi kiểm lại tổng mọi tiến trình, số DB alias và cấu hình pool. Pool theo tiến trình sẽ bị nhân theo số tiến trình; không coi `pool_size` là giới hạn toàn cụm.

## 7. Cấu hình minh họa phải đọc được bằng lập luận

Đây chỉ là nội dung minh họa của `gunicorn.conf.py`, không phải lệnh khởi chạy hoặc cấu hình phát hành đầy đủ:

```python
# Hợp đồng cấu hình được đối chiếu với Gunicorn 27.0.1.
# Không chạy trong bài thực hành này.
wsgi_app = "viec_nho.wsgi:application"
worker_class = "gthread"
workers = 2
threads = 4

# Theo dõi vòng đời worker, không phải deadline CRUD 250 ms.
timeout = 30
graceful_timeout = 15
keepalive = 2

# Không giả định có lợi ích chia sẻ bộ nhớ từ preload.
preload_app = False
```

Ngữ nghĩa cần đọc đúng: `threads` là số luồng xử lý trong từng worker `gthread`; `timeout` phát hiện worker im lặng, không phải bộ hủy từng request; `graceful_timeout` giới hạn thời gian hoàn tất khi thay worker; `keepalive` áp dụng cho kết nối chờ yêu cầu tiếp theo. Các giá trị giây trong ví dụ là giả định cấu hình, không xuất phát từ phép tính p95. [Mã cấu hình tại tag Gunicorn 27.0.1](https://raw.githubusercontent.com/benoitc/gunicorn/27.0.1/gunicorn/config.py).

**Ví dụ trên chưa giới hạn hàng chờ toàn hệ thống.** Số luồng là giới hạn vị trí thực thi ứng dụng, không tự bảo đảm chỉ có tám yêu cầu được nhận từ mọi tầng. Trước khi phát hành, hồ sơ của proxy và máy chủ phải xác định rõ giới hạn nhận, hàng chờ hữu hạn, thời gian chờ và cách từ chối phần vượt phân bổ. Không suy ra việc chỉ đặt `workers` và `threads` đã kiểm soát mọi bộ đệm.

Django cung cấp callable WSGI trong module `wsgi.py`; tên `viec_nho` ở trên là tên dự án giả định, không phải tên miền hoặc đích mạng. [Django 5.2: How to deploy with WSGI](https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/).

Các quy tắc đi kèm quyết định, không được giao cho tham số `timeout` xử lý thay:

- Truy vấn, giao dịch và việc lấy kết nối cần thời gian chờ hữu hạn theo driver/backend đã chọn.
- Ngân sách các bước bên trong phải nằm trong ngân sách ứng dụng; 250 ms là mục tiêu phân vị trải nghiệm, không phải lý do đặt mọi timeout bằng 250 ms.
- Khi hết phân bổ, trả kết quả từ chối có kiểm soát; không tự nhân bản tác vụ hoặc retry vô hạn.
- Yêu cầu tạo công việc nền cần khóa chống tạo trùng hoặc khóa idempotency gắn với nghiệp vụ.
- Phiên đăng nhập, trạng thái công việc và thông tin phối hợp đặt trong kho dùng chung thích hợp, không đặt riêng trong biến toàn cục một worker.

## 8. Nếu nhu cầu thay đổi sang ASGI

Giả sử ở một phiên bản tương lai, Việc Nhỏ cần cập nhật trạng thái trực tiếp cho người dùng đang mở bảng công việc. Đây là **thay đổi yêu cầu**, không phải dữ kiện hiện tại. Khi đó phải đánh giá lại:

1. Có cần WebSocket, hay truy vấn định kỳ với chu kỳ nghiệp vụ đã đủ?
2. Những thao tác chờ có driver async thật sự không? Middleware có tương thích đường async không?
3. Mỗi tiến trình có bao nhiêu kết nối lâu dài, task đang hoạt động và bộ đệm riêng?
4. Tài nguyên nào dùng chung, tài nguyên nào bị nhân theo số worker và replica?
5. Có đóng kết nối và thu hồi công việc khi người dùng ngắt không?

Trong Django 5.2, giao dịch chưa được hỗ trợ trực tiếp ở chế độ async theo tài liệu đang dùng. Một khối cần giao dịch nên được giữ trong hàm đồng bộ và đi qua cầu nối phù hợp. Kết nối DB duy trì bằng `CONN_MAX_AGE` cũng cần tắt ở chế độ async. [Django 5.2: Queries & the ORM](https://docs.djangoproject.com/en/5.2/topics/async/#queries-the-orm).

Không đổi mọi `def` thành `async def`, rồi gọi I/O đồng bộ trực tiếp trên event loop. Không dùng một semaphore trong mỗi tiến trình để tuyên bố có giới hạn toàn cụm: hai tiến trình có hai semaphore riêng. Kết nối lâu dài đang nhàn rỗi có thể ít dùng CPU nhưng vẫn dùng bộ nhớ và tài nguyên hệ điều hành.

ASGI giúp lựa chọn mô hình phù hợp hơn cho một số đường chờ; nó không giảm thời gian CPU cần cho cùng phép tính Python thuần và không làm DB nhận được nhiều giao dịch hơn ngân sách đã cấp.

## 9. Tác vụ nền và CLI không được phá ngân sách web

Một báo cáo dài nên có vòng đời rõ ràng:

```text
được yêu cầu -> đã lưu bền vững -> đang xử lý -> thành công/thất bại
```

Phần web chỉ nhận đầu vào, kiểm tra quyền và lưu ý định tạo báo cáo. Hệ thống nền nhận một định danh cùng dữ liệu tối thiểu cần thiết. Không truyền đối tượng kết nối DB hoặc request đang mở sang tiến trình khác.

Thiết kế cần giải thích được các điểm sau mà chưa phải chạy dịch vụ:

- Ý định tạo báo cáo và dữ liệu nghiệp vụ có nhất quán khi giao dịch thất bại không? Nếu dùng outbox, bản ghi outbox nằm cùng giao dịch nào?
- Nếu tác vụ được giao lại sau khi worker dừng, việc xử lý có an toàn khi lặp không?
- Hàng đợi có giới hạn nghiệp vụ và cách thông báo chờ không?
- Lỗi vĩnh viễn có dừng retry, lưu trạng thái và cho người dùng biết không?
- Hai kết nối DB cấp cho dịch vụ nền có bao gồm mọi bản sao dịch vụ đó không?

CLI quản trị cũng có thể chiếm CPU và kết nối. Trong đề, nó chỉ được chạy trong phân bổ quản trị/migration đã nêu; không cộng thêm hàng loạt CLI song song rồi vẫn giữ kết luận 20 kết nối.

## 10. Sản phẩm mẫu: hồ sơ quyết định đầu-cuối

### Kịch bản bàn giao tĩnh

Đầu vào là hồ sơ Việc Nhỏ ở mục 2, cấu hình Python nguyên vẹn ở mục 7 và hai dấu vết nghiệp vụ **tổng hợp, cố định** sau. Đây là mô tả để rà soát trên giấy cho ứng dụng giả tưởng do nhóm sở hữu, không phải log thật, kết quả thực thi hay hướng dẫn tạo lưu lượng.

| Mã dấu vết | Đầu vào và đường xử lý được mô tả | Đầu ra cần ghi trong hồ sơ |
|---|---|---|
| VN-CRUD-01 | Người dùng có quyền đổi công việc `VN-0042` từ `MỞ` sang `ĐANG_LÀM`; proxy chuyển cho một luồng WSGI; tầng dịch vụ kiểm tra trạng thái và ghi trong giao dịch DB | Trạng thái mới được lưu bền vững; trả kết quả thành công rồi giải phóng vị trí xử lý; không tạo thread/pool con |
| VN-REPORT-01 | Người dùng có quyền yêu cầu báo cáo; tầng dịch vụ lưu ý định cùng định danh `BC-0007`; dịch vụ nền nhận công việc sau khi ý định được ghi bền vững | Đường web chỉ trả định danh để theo dõi, không giữ luồng chờ tính báo cáo; tài nguyên tính toán thuộc dịch vụ nền |

Để minh họa cách phân rã, đề gán riêng cho VN-CRUD-01: 12 ms CPU và 108 ms chờ, tổng 120 ms; trong dấu vết này giả định toàn bộ 30 ms hoạt động DB nằm trong phần chờ, còn 78 ms chờ chưa phân rã. Đây là **một mẫu tổng hợp được dựng theo số trung bình**, không có nghĩa mọi yêu cầu đều bằng mẫu này hoặc đã biết phân phối p95. Không cộng 30 ms DB lần nữa vào tổng 120 ms.

Sản phẩm bàn giao hoàn chỉnh của bài là **bản nháp `gunicorn.conf.py` ở mục 7 cùng ADR dưới đây**: cấu hình biểu diễn lựa chọn có thể đọc được, ADR giữ giả định, phép tính, phương án loại và điều kiện chặn phát hành. Không cần viết lại ứng dụng CRUD để chứng minh quyết định này; cũng không được coi một cấu hình hợp lệ về hình thức là bằng chứng toàn bộ stack đã chạy được.

Ba điểm phân tích thiết kế cần truy vết từ nghiệp vụ đến cấu hình:

1. **Đường CRUD giữ đồng bộ:** giao dịch và ORM đang đồng bộ nên dùng WSGI với `gthread`; chỉ thêm ASGI khi hợp đồng giao thức hoặc đường I/O đổi, không chỉ vì tên công nghệ mới hơn.
2. **Đồng thời hữu hạn theo nhiều tài nguyên:** `2 × 4` tạo tám vị trí bình thường; dự phòng hai thế hệ worker làm DB tăng đến 16 phía web, tổng 20. Không lấy mức CPU trung bình thấp làm lý do tự tăng luồng.
3. **Báo cáo vượt ranh giới web:** VN-REPORT-01 trả mã theo dõi, dùng ý định bền vững và cơ chế xử lý lặp an toàn; CPU báo cáo và hai kết nối DB của nền không bị giấu trong phép tính CRUD.

**Nhánh ngoại lệ:** nếu VN-CRUD-01 thấy công việc đã đổi trạng thái bởi một yêu cầu khác, tầng giao dịch hoặc cập nhật có điều kiện phải từ chối chuyển trạng thái không còn hợp lệ và trả xung đột nghiệp vụ; không dựa vào khóa trong riêng một worker. Nếu VN-REPORT-01 chưa ghi bền vững được ý định, không trả kết quả “đã nhận báo cáo”; nếu ý định được giao lại, dùng cùng khóa nghiệp vụ để tránh tạo hai kết quả báo cáo.

**Tiêu chí bàn giao:** người rà soát phải tính lại được 1,92 vị trí trung bình, 536/872 MiB RAM và 20 kết nối DB khi thay worker; đồng thời thấy rõ p95, driver DB, lock và artifact vẫn chưa có bằng chứng xác nhận. Hồ sơ đủ để duyệt hướng thiết kế, chưa đủ để cho phép phát hành.

### ADR: mô hình thực thi đầu tiên của Việc Nhỏ

**Bối cảnh:** API CRUD đồng bộ; không có kết nối lâu dài; 16 yêu cầu/giây theo cửa sổ kế hoạch; hai vCPU, 1.024 MiB cho nhóm web; giới hạn DB toàn ứng dụng là 20 kết nối.

**Quyết định:** đề xuất CPython 3.14.11 có GIL, Django 5.2.20, WSGI qua Gunicorn 27.0.1 `gthread`, hai worker với bốn request thread mỗi worker. Tách báo cáo dài sang dịch vụ nền có ngân sách riêng.

**Lý do:** lượng công việc đang giữ vị trí xử lý trung bình theo mô hình là 1,92; tám vị trí tạo dư địa hơn hai worker `sync`. CPU CRUD không phải ràng buộc nổi bật trong dữ kiện. Bộ nhớ kế hoạch là 536 MiB bình thường và 872 MiB khi có hai thế hệ worker trong cùng master. Tổng DB khi thay worker là 20, đã bao gồm nền và phần dự phòng quản trị.

**Phương án không chọn:**

- Hai worker `sync`: chỉ hai vị trí xử lý, tỷ lệ sử dụng vị trí lý tưởng 96%, chưa có dư địa phù hợp trong phân tích này.
- Chuyển ngay sang ASGI: chưa có yêu cầu kết nối lâu dài hoặc đường I/O async xuyên suốt để biện minh phần phức tạp thêm.
- Tăng nhiều tiến trình để “dùng hết CPU”: nhân bộ nhớ và kết nối, không có dữ kiện nghiệp vụ yêu cầu.
- Dùng free-threaded ngay: thêm biến số build và tương thích phụ thuộc, không cần để giải quyết giả định hiện tại.

**Hệ quả chấp nhận:** không có realtime trong phiên bản này; mất cả máy chủ vẫn làm dịch vụ gián đoạn; có thể phải thay phương án nếu phân phối thời gian giữ luồng khác dữ kiện. Hai thế hệ worker đã sát phân bổ DB, nên không tự thêm replica.

**Bằng chứng còn thiếu trước phát hành:** driver DB cụ thể và gói theo nền tảng; kết quả tương thích của toàn bộ lock trên Python 3.14.11; artifact có định danh bất biến; giới hạn nhận/hàng chờ ở biên; số liệu đầu cuối được chủ sở hữu cung cấp. Không mục nào được đánh dấu đã đạt trong bài.

**Điều kiện mở lại quyết định:** có WebSocket hoặc streaming; phần CPU chiếm tỷ trọng lớn hơn; thân/trang dữ liệu vượt giả định; DB thay ngân sách; quy trình triển khai thêm bản sao; phụ thuộc không hỗ trợ Python đã chọn; hoặc bằng chứng vận hành hợp lệ cho thấy mục tiêu trải nghiệm chưa đạt. Không có điều kiện nào cho phép tự ý tạo tải hoặc thử đến cạn tài nguyên.

## Bài thực hành

### Năm bài độc lập trên giấy

Dùng nguyên bộ số liệu ở mục 2 cho từng bài độc lập; không cộng dồn thay đổi giữa các bài. Chỉ viết phép tính, bảng hoặc quyết định, không chạy chương trình, máy chủ, kiểm thử hay tạo lưu lượng.

1. **Cơ bản, đọc đúng đơn vị.** Đầu vào: 16 yêu cầu/giây, 120 ms giữ luồng và 12 ms CPU/yêu cầu, ngân sách hai vCPU. Tính số yêu cầu trung bình giữ luồng và nhu cầu CPU CRUD trung bình. Đầu ra: ba kết quả có đơn vị, ghi rõ ranh giới tính và hai dữ kiện còn thiếu khiến chúng không khẳng định được p95.
2. **Biên tài nguyên khi tăng luồng.** Chỉ đổi thành **hai worker, sáu luồng mỗi worker**; giữ nguyên 140 MiB/worker, 3 MiB/luồng, 4 MiB/yêu cầu, master 40 MiB, dự phòng 160 MiB, RAM 1.024 MiB và DB 20. Tính bộ nhớ thường, bộ nhớ hai thế hệ worker và kết nối DB trong lúc thay worker. Đầu ra: bảng ba phép tính, mức dư/vượt và kết luận phương án có nằm trong mọi phân bổ không.
3. **Phân biệt kết nối với hoạt động DB.** Trở lại hai worker, bốn luồng/worker; 30 ms hoạt động DB/yêu cầu, 16 yêu cầu/giây, mỗi luồng có thể giữ một kết nối, nền hai và quản trị hai kết nối. Đầu ra: số hoạt động DB trung bình, trần kết nối web bình thường/khi thay worker, tổng kết nối cả ứng dụng ở hai trạng thái. Giải thích vì sao không được cấp chỉ một kết nối từ số trung bình.
4. **Thiết kế lại khi đổi giao thức.** Với cùng CPU/RAM/DB nhưng thêm yêu cầu WebSocket, phần nào trong ADR mất hiệu lực? Phần nào vẫn phải giữ khi chuyển sang ASGI? Đầu ra: bản sửa ADR ngắn nêu một giả định bị thay, ít nhất ba quyết định cần xét lại, ba ràng buộc còn giữ và hai dữ kiện phải bổ sung; không tự giả định số kết nối lâu dài.
5. **Tổng hợp hồ sơ tương thích.** Hồ sơ chỉ có `requires-python >=3.10` của Gunicorn, công bố Django 5.2 hỗ trợ nhánh 3.14 và cấu hình mục 7; chưa có driver DB, lock đầy đủ, artifact bất biến hay kết quả tương thích ứng dụng. Có được đánh dấu toàn bộ stack tương thích Python 3.14 không? Đầu ra: quyết định phát hành và bảng ít nhất bốn bằng chứng còn thiếu, mỗi hàng ghi nó chứng minh điều gì. Không tạo bằng chứng bằng cách chạy lệnh trong bài này.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

1. `L = 16 × 0,120 = 1,92`; CPU `16 × 0,012 = 0,192 CPU-giây/giây`, tương ứng 9,6% ngân sách hai vCPU. Đây là các giá trị trung bình từ dữ kiện giả lập, không chứa phân phối độ trễ hoặc thời gian chờ hàng đợi.
2. Mỗi worker: `140 + 6 × 3 + 6 × 4 = 182 MiB`. Bình thường: `40 + 2 × 182 + 160 = 564 MiB`, dư 460 MiB. Hai thế hệ: `40 + 4 × 182 + 160 = 928 MiB`, dư 96 MiB. Bộ nhớ vẫn dưới 1.024 MiB theo mô hình, nhưng DB là `4 × 6 + 2 + 2 = 28`, vượt phân bổ 20 đến tám kết nối. Không chấp nhận chỉ vì RAM còn chỗ; phương án vi phạm ít nhất ngân sách DB.
3. Hoạt động DB trung bình là `16 × 0,030 = 0,48`; trần web bình thường `2 × 4 = 8`, khi thay worker `4 × 4 = 16`. Tổng cả ứng dụng tương ứng `8 + 2 + 2 = 12` và `16 + 2 + 2 = 20`. 30 ms phản ánh khoảng hoạt động trung bình, không phải toàn bộ vòng đời một kết nối mở. Nhiều request thread có thể giữ kết nối riêng, kể cả nhàn rỗi, nên 0,48 không cho phép bỏ qua các trần 8/16.
4. Giả định “không có kết nối lâu dài” bị thay đổi, nên lựa chọn WSGI phải xét lại. ADR sửa cần đánh giá máy chủ/worker ASGI phù hợp, middleware/driver và cầu nối đồng bộ, cách đóng kết nối/thu hồi task khi ngắt. Vẫn phải quản lý CPU, bộ nhớ, DB, số bản sao, hàng chờ và việc tách tác vụ CPU dài. Hai dữ kiện tối thiểu còn thiếu là số/vòng đời kết nối lâu dài cần phục vụ và bộ nhớ/bộ đệm trên mỗi kết nối; chưa có chúng thì không thể chốt mức đồng thời mới.
5. Không. Metadata phiên bản cho phép cài chưa chứng minh hỗ trợ của mọi thành phần hay kết quả chạy cùng nhau trên nền tảng đã chọn. Quyết định là chưa cho phát hành; bốn bằng chứng còn thiếu được phân loại bên dưới, không được ghi PASS chỉ vì đã soạn bảng.

| Bằng chứng còn thiếu ở bài 5 | Nội dung cần xác nhận từ hồ sơ có thẩm quyền |
|---|---|
| Driver DB cùng phiên bản và gói đúng nền tảng/build | Có thành phần DB phù hợp interpreter, hệ điều hành và kiến trúc đã chọn |
| Lock đủ phụ thuộc bắc cầu cùng hash | Bộ gói cần tái tạo là bộ nào, không chỉ các tên phụ thuộc trực tiếp |
| Artifact và base image có định danh bất biến | Bản được duyệt có thể nhận diện, triển khai lại và quay lại đúng bản |
| Kết quả tương thích của chính ứng dụng trên bộ môi trường ấy | Công bố hỗ trợ nhánh không bị nhầm thành bằng chứng các thành phần đã hoạt động cùng nhau |

</details>

## Câu hỏi tự kiểm tra

1. WSGI có bắt buộc ứng dụng chỉ có một tiến trình hoặc một luồng không? Vì sao cần ghi cả giao diện lẫn worker class?
2. Vì sao GIL không bảo đảm hai yêu cầu cập nhật cùng bản ghi nghiệp vụ luôn đúng, kể cả khi chỉ viết mã Python?
3. `timeout = 30` trong cấu hình có nghĩa một yêu cầu CRUD sẽ bị hủy đúng sau 30 giây, hoặc được bảo đảm p95 250 ms không?
4. Tám vị trí xử lý có đồng nghĩa tối đa tám kết nối TCP ở toàn dịch vụ không? Phần giữ sống và hàng chờ thuộc trách nhiệm nào?
5. Vì sao phép tính 872 MiB không được dùng nguyên trạng cho hai container, mỗi container có master riêng?
6. Nếu worker nền nhận lại định danh báo cáo sau khi dừng giữa chừng, vì sao ý định lưu bền vững vẫn chưa đủ để ngăn tạo kết quả trùng?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Không. WSGI quy định hợp đồng gọi ứng dụng, không áp đặt số tiến trình/luồng; worker class mới biểu diễn cách máy chủ tổ chức thực thi nên hồ sơ phải ghi cả hai lớp.
2. GIL không biến chuỗi đọc–kiểm tra–ghi thành một giao dịch nghiệp vụ, và các tiến trình có trạng thái riêng. Cần giao dịch hoặc cập nhật có điều kiện ở kho dùng chung để phối hợp các lần sửa.
3. Không cho cả hai suy luận. Trong cấu hình đang xét, timeout theo dõi worker im lặng, không phải deadline của từng request; p95 là phân vị đầu cuối cần bằng chứng khác, còn các bước DB cần ngân sách chờ riêng.
4. Không. Tám là số vị trí thực thi ứng dụng bình thường. Kết nối giữ sống, yêu cầu chờ và bộ đệm có vòng đời khác, nên proxy/máy chủ phải có hợp đồng giới hạn hữu hạn và cách từ chối vượt phân bổ.
5. Phép tính đó giả định một master và bốn worker cùng ngân sách nhóm web. Hai container có master và dự phòng riêng, đồng thời giới hạn RAM có thể áp dụng riêng từng container; phải tính lại từng nhóm và cộng tổng DB toàn hệ thống, không chuyển máy móc kết quả cũ.
6. Lưu ý định giúp không mất việc nhưng giao lại vẫn có thể lặp thao tác tạo kết quả. Khóa nghiệp vụ/idempotency và cách ghi trạng thái, kết quả nhất quán giúp xử lý lại không tạo báo cáo thứ hai ngoài ý muốn.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / lỗi lập luận | Nguyên nhân và hệ quả thực tế | Cách sửa trong hồ sơ |
|---|---|---|
| “Hai lõi nên mặc định dùng một công thức worker cố định” | Chỉ xét CPU; bỏ sót thời gian chờ và tài nguyên bị nhân nên có thể vượt RAM/DB dù CPU còn dư | Tính thêm thời gian giữ vị trí, bộ nhớ, kết nối và thế hệ triển khai |
| “Có `async def` tức là không chặn” | Cú pháp coroutine không đổi thư viện đồng bộ thành bất đồng bộ; gọi trực tiếp việc chặn có thể giữ event loop | Chỉ rõ driver, middleware và lời gọi đồng bộ ở từng ranh giới |
| “Tám luồng tương đương tám lõi” | Nhầm đồng thời I/O với song song CPU; phần bytecode của build có GIL vẫn bị ràng buộc trong mỗi tiến trình | Tách phần CPU khỏi phần chờ, ghi rõ kiểu build CPython |
| “RAM bình thường đủ nên triển khai chắc chắn đủ” | Chỉ tính hai worker thường trực, bỏ thế hệ cũ/mới chồng nhau nên thiếu dự phòng khi thay thế | Tính cả worker thay thế, master bổ sung nếu có, cache và bộ đệm |
| “Pool mười kết nối nghĩa toàn hệ thống có mười” | Cấu hình pool cục bộ bị nhân ở từng tiến trình/bản sao; DB có thể hết phân bổ | Nhân đúng theo tiến trình, replica, DB alias và pool overflow |
| “Đạt số trung bình nên p95 đạt” | Trung bình không cho biết đuôi phân phối hay hàng chờ; tạo cam kết trải nghiệm chưa có bằng chứng | Giữ mục tiêu p95 ở trạng thái chưa được xác nhận |
| “Bản vá đã ghim thì không cần thay nữa” | Khóa phiên bản giúp tái tạo chứ không kéo dài hỗ trợ; bỏ cập nhật có thể giữ lỗi hoặc nhánh hết hỗ trợ | Ghi ngày đối chiếu, theo dõi vòng đời và xem lại bản vá khi phát hành |
| “Tài liệu nói hỗ trợ tức ứng dụng đã được kiểm thử” | Nhầm phạm vi công bố của một thành phần với cả lock/driver/artifact; phát hành dựa trên chứng cứ thiếu | Tách hỗ trợ được công bố khỏi bằng chứng riêng của artifact |

## Checklist nghiệm thu

- [ ] Ghi rõ interpreter, nhánh/bản vá, kiểu build GIL, hệ điều hành và kiến trúc; không chỉ ghi “Python 3”.
- [ ] Tách công bố hỗ trợ từ tài liệu khỏi kết quả tương thích riêng; phần chưa xác nhận phải được ghi là điều kiện chặn.
- [ ] Ghi cả framework, WSGI/ASGI, máy chủ, worker class và số luồng theo từng tiến trình.
- [ ] Đổi 120 ms và 12 ms sang giây trước khi tính; tái lập được 1,92 vị trí và 0,192 CPU-giây/giây.
- [ ] Tái lập được RAM 536 MiB bình thường, 872 MiB khi thay worker theo đúng giả định một master; không áp dụng cho hai container riêng.
- [ ] Cộng DB của toàn bộ thế hệ worker, nền và quản trị thành 20; không thêm replica, CLI hay pool overflow ngoài phân bổ.
- [ ] Ghi riêng giới hạn thân, trang kết quả, công việc nhận, hàng chờ và thời gian chờ; không coi tám luồng là giới hạn mọi kết nối.
- [ ] Dấu vết CRUD có xử lý xung đột trạng thái ở DB; không dùng biến toàn cục/khóa cục bộ để phối hợp mọi worker.
- [ ] Dấu vết báo cáo chỉ trả mã sau khi ý định được ghi bền vững, có nguyên tắc xử lý lại an toàn và ngân sách nền riêng.
- [ ] Giữ p95 ở trạng thái mục tiêu chưa xác nhận, nêu điều kiện mở lại ADR; sản phẩm bài chỉ là hồ sơ tĩnh, không có lệnh chạy, tạo tải hay kết quả thực thi được suy diễn.

## Tổng kết

Một bài nộp đạt yêu cầu phải để người đọc tính lại được mọi tổng, nhìn thấy giả định tạo ra mỗi tổng và biết chính xác phần nào chưa có bằng chứng. Giá trị của quyết định không nằm ở việc chọn WSGI hay ASGI “đúng xu hướng”, mà ở việc lựa chọn đó phù hợp nghiệp vụ, nằm trong tài nguyên đã cấp và có điều kiện thay đổi rõ ràng.

## Tài liệu tham khảo

- [Python Developer’s Guide: Status of Python versions](https://devguide.python.org/versions/) — Tra cứu giai đoạn hỗ trợ của nhánh Python khi chọn runtime hoặc xem lại quyết định; không suy ra tương thích ứng dụng chỉ từ vòng đời nhánh.
- [Python 3.14: threading](https://docs.python.org/3.14/library/threading.html) — Tra cứu mô hình luồng và giới hạn GIL để phân biệt đồng thời I/O với song song mã Python.
- [PEP 3333: Python Web Server Gateway Interface v1.0.1](https://peps.python.org/pep-3333/) — Tra cứu hợp đồng WSGI giữa máy chủ và ứng dụng, không nhầm giao diện với số worker.
- [ASGI 3.0 specification](https://asgi.readthedocs.io/en/stable/specs/main.html) — Tra cứu callable, scope và trao đổi sự kiện khi đánh giá lại giao thức/kết nối lâu dài.
- [Gunicorn 27.0.1: Design](https://raw.githubusercontent.com/benoitc/gunicorn/27.0.1/docs/content/design.md) — Đối chiếu mô hình master/worker và `gthread` tại đúng tag đã dùng trong hồ sơ, thay vì suy từ một công thức số lõi.
- [Django 5.2: Persistent connections](https://docs.djangoproject.com/en/5.2/ref/databases/#persistent-connections) — Tra cứu vòng đời kết nối và lưu ý theo luồng để tính tổng DB cả khi không có truy vấn đang chạy.
