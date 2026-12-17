# Triển khai ứng dụng web cùng WSGI hoặc ASGI server phù hợp

> **Trọng tâm bài học:** Chọn WSGI hoặc ASGI bằng hợp đồng ứng dụng, phụ thuộc, nguồn lực và vòng đời, rồi thể hiện quyết định trong hồ sơ bàn giao ngoại tuyến. **Nguyên tắc cốt lõi:** Chỉ chấp nhận một phương án khi từng điều kiện bắt buộc có bằng chứng phù hợp; tên server, nhãn async hay startup thành công không thay thế được bằng chứng đó.

Một bản phát hành web Python chỉ có ý nghĩa khi mã ứng dụng, giao diện WSGI hoặc ASGI, máy chủ ứng dụng và các phụ thuộc vận hành tương thích với nhau. Chọn đúng giao diện giúp tránh một lỗi thiết kế phổ biến: đổi máy chủ nhưng vẫn giữ nguyên giả định về đồng thời, vòng đời tài nguyên hoặc cách xử lý tác vụ của môi trường phát triển.

Bài này tập trung vào **thiết kế triển khai và bàn giao có kiểm soát**. Các hồ sơ, nhật ký và số liệu dưới đây đều là dữ liệu tổng hợp, thuộc tình huống học tập do nhóm sở hữu. Người học phân tích ngoại tuyến, không cài đặt hay khởi chạy dịch vụ, không mở cổng, không gửi yêu cầu mạng và không thao tác trên hệ thống thật. Những bảng YAML trong bài là phiếu thiết kế, không phải cấu hình có thể đưa thẳng cho một máy chủ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hợp đồng WSGI, ASGI và vai trò của máy chủ ứng dụng.
- Chọn nhóm máy chủ dựa trên loại ứng dụng, nền tảng và phụ thuộc thực tế.
- Lập ngân sách tiến trình, bộ nhớ, tài nguyên dữ liệu và thời gian dừng.
- Đánh giá khả năng cùng tồn tại của hai bản phát hành, kể cả dữ liệu và tác vụ nền.
- Viết hồ sơ bàn giao nêu rõ bằng chứng, điều kiện chấp nhận và giới hạn quay lui.

Kiến thức nên có: hàm và đối tượng callable trong Python, mô-đun/gói, môi trường phụ thuộc, xử lý yêu cầu web, khái niệm coroutine và giao dịch dữ liệu. Không cần một tài khoản dịch vụ hay một hạ tầng đang hoạt động để hoàn thành bài.

## 1. Đặt đúng ranh giới giữa ứng dụng và hạ tầng

Trong triển khai web, có thể tách trách nhiệm thành các lớp:

```text
Chính sách tiếp nhận công việc của nền tảng
                    |
          Bộ quản lý tiến trình
                    |
       Máy chủ ứng dụng WSGI / ASGI
                    |
          Middleware và framework
                    |
            Nghiệp vụ Python
                    |
     Kho dữ liệu / tác vụ nền / tài nguyên
```

Đây là sơ đồ trách nhiệm, không phải sơ đồ kết nối mạng. Mỗi lớp cần một người chịu trách nhiệm và một hợp đồng bàn giao rõ ràng.

Sơ đồ quyết định dưới đây bổ sung mạch rà soát hồ sơ. Các nhánh thể hiện điều kiện duyệt trên giấy, không phải thao tác với dịch vụ:

```mermaid
flowchart TD
    A["Yêu cầu và giao diện ứng dụng"] --> B["Đối chiếu server, middleware và nền tảng"]
    B --> C{"Hợp đồng tương thích?"}
    C -->|Không| H["Dừng chuyển tiếp và sửa thiết kế"]
    C -->|Có| D["Tính đỉnh tài nguyên khi hai bản cùng tồn tại"]
    D --> E["Đối chiếu vòng đời, dữ liệu và tác vụ nền"]
    E --> F{"Đủ bằng chứng và đạt mọi cổng?"}
    F -->|Thiếu bằng chứng| I["Giữ hồ sơ chờ review"]
    F -->|Có điều kiện không đạt| H
    F -->|Đạt| G["Bàn giao thiết kế cho người có thẩm quyền"]
```

| Lớp | Trách nhiệm chính | Bằng chứng cần có trong hồ sơ |
|---|---|---|
| Sản phẩm phát hành | Mã, gói cài đặt, tài nguyên đi kèm và định danh bản dựng | Mã bản dựng, dấu vân tay, nguồn của gói |
| Môi trường Python | Phiên bản trình thông dịch, thư viện, phụ thuộc hệ thống | Bản kê phiên bản đã chốt và nền tảng mục tiêu |
| Máy chủ ứng dụng | Gọi ứng dụng theo đúng giao diện, quản lý vòng đời xử lý | Giao diện, mô hình worker, hành vi dừng đã xác minh |
| Bộ quản lý tiến trình | Theo dõi vòng đời tiến trình và chính sách thay thế | Chủ sở hữu duy nhất của mỗi tầng quản lý |
| Ứng dụng | Nghiệp vụ, quản lý tài nguyên, xử lý lỗi | Hợp đồng đầu vào/đầu ra, lỗi và tài nguyên |
| Dữ liệu và công việc nền | Tính bền vững, tương thích định dạng, xử lý lặp | Ma trận đọc/ghi và chính sách phục hồi |

Máy chủ phát triển ưu tiên tiện sửa mã. Máy chủ phục vụ một bản phát hành cần được chọn theo yêu cầu ổn định và quản lý tài nguyên. Tài liệu Flask nhấn mạnh rằng ngay cả ứng dụng chỉ phục vụ riêng cũng không nên dùng development server cho production. [Flask: Deploying to Production](https://flask.palletsprojects.com/en/stable/deploying/).

Một container hay một gói wheel không tự giải quyết các hợp đồng này. Chúng là phương tiện đóng gói. Bên trong vẫn phải có đối tượng ứng dụng đúng loại, tài nguyên đúng vòng đời và quy trình dừng phù hợp.

## 2. Hiểu hợp đồng trước khi chọn server

### 2.1. WSGI: hợp đồng gọi đồng bộ

Ở mức khái niệm, WSGI có dạng:

```text
application(environ, start_response) -> iterable chứa các khối bytes
```

`environ` chứa thông tin yêu cầu. Ứng dụng dùng `start_response` để khai báo trạng thái và header, rồi cung cấp phần thân qua iterable. Nếu iterable có `close()`, phía server phải gọi khi kết thúc xử lý, kể cả kết thúc sớm. Các chi tiết này thuộc hợp đồng WSGI, không phụ thuộc tên framework. [PEP 3333](https://peps.python.org/pep-3333/).

Hệ quả thiết kế: đừng chỉ kiểm tra “hàm đã trả về”. Với phản hồi dạng luồng, dữ liệu còn có thể được tạo trong lúc duyệt iterable; tài nguyên gắn với luồng phải có đường giải phóng đúng lúc. Không được đóng tài nguyên quá sớm hoặc giữ nó vô hạn.

WSGI không quy định rằng toàn bộ hệ thống chỉ được có một tiến trình hay một luồng. Khả năng xử lý nhiều công việc phụ thuộc máy chủ, loại worker và ứng dụng. Vì vậy, ghi “WSGI” trong hồ sơ vẫn chưa đủ để kết luận năng lực đồng thời.

### 2.2. ASGI: hợp đồng coroutine và thông điệp

ASGI 3 dùng dạng khái niệm:

```text
await application(scope, receive, send)
```

`scope` mô tả ngữ cảnh giao thức; `receive` và `send` trao đổi thông điệp bất đồng bộ. Với HTTP, scope tương ứng một yêu cầu; với WebSocket, scope gắn với vòng đời phiên kết nối. Cùng một ứng dụng có thể phải phân biệt nhiều loại scope. [ASGI: Main Specification](https://asgi.readthedocs.io/en/stable/specs/main.html).

Điều này cho phép biểu diễn các tương tác dài hạn, nhưng không biến mọi thư viện thành bất đồng bộ. Nếu coroutine gọi một thao tác chặn trực tiếp, event loop có thể không có cơ hội phục vụ các công việc khác trong thời gian đó.

### 2.3. So sánh theo quyết định cần đưa ra

| Câu hỏi thiết kế | WSGI | ASGI |
|---|---|---|
| Ranh giới ứng dụng | Callable đồng bộ và iterable phản hồi | Callable bất đồng bộ cùng scope/thông điệp |
| Ứng dụng HTTP đồng bộ đã ổn định | Thường là lựa chọn đơn giản | Có thể phù hợp nhưng cần lý do và lớp tương thích rõ ràng |
| Yêu cầu WebSocket | Không phải khả năng của hợp đồng WSGI | Cần ASGI app và stack thực sự hỗ trợ loại tương tác này |
| Tài nguyên dùng lâu dài | Hook vòng đời của framework/server, phải xác minh cụ thể | Có thể quản lý qua lifespan nếu stack hỗ trợ |
| Nguồn lực giới hạn | Worker, luồng, bộ nhớ và tài nguyên phụ thuộc | Các giới hạn đó, cộng thêm quản lý event loop và tác vụ |

**Không suy từ từ khóa `async` ra giao diện triển khai.** Flask vẫn là ứng dụng WSGI khi có async view. Tài liệu Flask mô tả mỗi yêu cầu loại này vẫn chiếm một worker trong chu kỳ xử lý; lợi ích của async bên trong view không đồng nghĩa tăng số yêu cầu cùng lúc của mô hình đó. [Flask: Using async and await](https://flask.palletsprojects.com/en/stable/async-await/).

### 2.4. Tách các lớp phiên bản

Một hồ sơ ASGI nên phân biệt:

- Phiên bản gói server.
- Phiên bản giao diện ASGI mà app và server hỗ trợ.
- Phiên bản đặc tả con HTTP/WebSocket.
- Các phần mở rộng mà ứng dụng thực sự cần.

Đặc tả HTTP/WebSocket 2.5 là một đặc tả con, không phải “ASGI 2.5”, cũng không phải phiên bản HTTP. Không dùng tính năng chỉ có ở đặc tả con mới khi server chỉ công bố bản cũ. [ASGI: HTTP & WebSocket Message Format](https://asgi.readthedocs.io/en/stable/specs/www.html).

## 3. Quy trình chọn máy chủ phù hợp

### 3.1. Bắt đầu từ yêu cầu hiện tại

Dùng chuỗi câu hỏi sau khi lập phiếu quyết định:

1. **Ứng dụng xuất ra giao diện nào?** Xác định callable, factory nếu có, và chuỗi middleware bọc ngoài.
2. **Công việc chủ đạo là gì?** HTTP ngắn, phản hồi luồng, phiên dài hạn, I/O chờ đợi hay tính toán nặng CPU?
3. **Phụ thuộc có tương thích mô hình đó không?** Kiểm tra driver dữ liệu, ORM, thư viện tệp, bộ mã hóa, extension và middleware.
4. **Nền tảng mục tiêu hỗ trợ gì?** Hệ điều hành, trình thông dịch, thư viện nhị phân và các hook vòng đời.
5. **Có đủ nguồn lực cho cả giai đoạn chuyển tiếp không?** Tính cả bản cũ và bản mới.
6. **Đội vận hành có thể giải thích cách dừng và phục hồi không?** Một phương án nhanh hơn nhưng không bàn giao được vẫn chưa đạt.

### 3.2. Một số ứng viên theo giao diện

| Nhu cầu | Ứng viên để đánh giá | Điều phải ghi rõ |
|---|---|---|
| WSGI trên môi trường Unix phù hợp | Gunicorn | Loại worker và mô hình tiến trình được chọn |
| WSGI cần hỗ trợ Windows trực tiếp | Waitress | Luồng xử lý, an toàn khi dùng chung trạng thái |
| Ứng dụng ASGI | Uvicorn | Hỗ trợ giao thức cần dùng và lifespan |
| Django có đầu vào ASGI | Uvicorn, Daphne hoặc Hypercorn | Tính tương thích toàn bộ stack, không chỉ tên server |

Tài liệu Flask mô tả Gunicorn là WSGI server và không hỗ trợ Windows trực tiếp, còn Waitress hỗ trợ Windows và dùng nhiều luồng trong một tiến trình. Không áp dụng cấu hình worker của sản phẩm này cho sản phẩm khác chỉ vì cùng là WSGI. [Flask: Gunicorn](https://flask.palletsprojects.com/en/stable/deploying/gunicorn/), [Flask: Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/).

Django có cả đầu vào WSGI và ASGI; tài liệu Django 5.2 liệt kê các ASGI server ở bảng trên. Việc chọn entry point phải đi cùng giao diện server dự kiến. [Django 5.2: WSGI](https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/), [Django 5.2: ASGI](https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/).

Bảng là danh sách ứng viên, không phải khuyến nghị mọi ứng dụng đều phải chuyển sang một công cụ cụ thể. Trước khi chốt bản triển khai thật, nhóm cần lưu tài liệu đúng với **phiên bản gói đã chọn**, không sao chép mặc định từ một bài hướng dẫn cũ.

### 3.3. Ba tình huống lựa chọn

**Tình huống A: danh mục hàng mẫu đồng bộ.** Ứng dụng xử lý biểu mẫu, dùng lớp truy cập dữ liệu đồng bộ, phản hồi ngắn và không cần WebSocket. Giữ WSGI là lựa chọn dễ giải thích. Cần giải quyết giới hạn worker và giao dịch dữ liệu trước khi cân nhắc chuyển giao diện.

**Tình huống B: bảng sự kiện mô phỏng dài hạn.** Ứng dụng vốn có đầu vào ASGI, cần phiên tương tác dài và các phụ thuộc I/O có giao diện async tương thích. ASGI là ứng viên hợp lý, nhưng kế hoạch phải bao gồm tuổi thọ phiên, tài nguyên mỗi phiên và chính sách kết thúc khi thay bản.

**Tình huống C: tạo báo cáo nặng CPU.** Chuyển handler thành `async def` không làm giảm lượng tính toán phải thực hiện. Thiết kế phù hợp thường tách phần tính toán dài khỏi vòng đời phản hồi, đặt giới hạn và quản lý công việc bền vững riêng. Chọn WSGI hay ASGI cho phần web là quyết định tiếp theo, không thay thế quyết định này.

### 3.4. Adapter chỉ là cầu nối có giới hạn

Một adapter có thể làm cho WSGI app tương tác với ASGI server trong phạm vi được hỗ trợ. Nó không tự tạo nghiệp vụ WebSocket, không chuyển driver đồng bộ thành async và không loại bỏ chi phí chuyển ngữ cảnh. Nếu dùng adapter, coi nó là một phụ thuộc chính thức: phiên bản, vùng hỗ trợ, giới hạn, cách dọn tài nguyên và bằng chứng tương thích đều phải có trong hồ sơ.

Tài liệu Uvicorn hiện đánh dấu triển khai WSGI tích hợp sẵn là deprecated. Vì vậy, không chọn chế độ này chỉ dựa trên hướng dẫn cũ; với bài toán WSGI thuần, trước tiên hãy đánh giá WSGI server phù hợp. [Uvicorn: Application Interface](https://uvicorn.dev/settings/#application-interface).

## 4. Ma trận tương thích trước phát hành

Tạo ma trận theo **một sản phẩm cụ thể trên một nền tảng cụ thể**. “Đã dùng thư viện này ở máy phát triển” không thay thế được thông tin đó.

| Thành phần | Câu hỏi cần trả lời | Ví dụ bằng chứng ngoại tuyến |
|---|---|---|
| Trình thông dịch | Phiên bản và kiến trúc nào được chốt? | Bản kê môi trường của bản dựng |
| Gói ứng dụng | Đã có đủ mã và tệp tài nguyên trong artifact chưa? | Danh mục nội dung artifact |
| Phụ thuộc | Phiên bản trực tiếp và gián tiếp có tái lập được không? | Hồ sơ khóa phụ thuộc, dấu vân tay |
| Thư viện nhị phân | Có phù hợp hệ điều hành/kiến trúc không? | Metadata wheel và nền tảng mục tiêu |
| Điểm vào | Là app callable hay factory tạo app? | Phiếu mô tả điểm vào đã được review |
| Middleware | Hỗ trợ sync, async hay cần chuyển đổi? | Ma trận năng lực theo đúng phiên bản |
| Truy cập dữ liệu | Đồng bộ/async, yêu cầu luồng hay event loop nào? | Tài liệu driver và hợp đồng sử dụng |
| Tài nguyên trạng thái | Tồn tại ở đâu và có dùng chung được không? | Sơ đồ chủ sở hữu tài nguyên |
| Công việc nền | Bản mới đọc được công việc do bản cũ tạo không? | Bộ bản ghi tác vụ tổng hợp |
| Dừng | Ai phát lệnh dừng, ai chờ, ai kết luận hoàn tất? | Kịch bản vòng đời và thời hạn |

Ở Django 5.2, lợi ích của chuỗi xử lý async còn phụ thuộc middleware. Middleware đồng bộ có thể buộc framework dùng luồng để thích nghi; các phần đồng bộ cần được gọi qua ranh giới thích hợp theo tài liệu framework. Do đó, “server đã là ASGI” chưa đủ chứng minh toàn bộ stack không chặn. [Django 5.2: Asynchronous support](https://docs.djangoproject.com/en/5.2/topics/async/).

Hai thói quen có ích khi thiết kế điểm vào:

- Không gắn kết quả khởi tạo tài nguyên ngoài tiến trình với thời điểm import một cách ngầm định. Hãy mô tả bước tạo và bước đóng tài nguyên rõ ràng.
- Không giả định factory có cùng cú pháp cấu hình trên mọi server. Phiếu thiết kế ghi loại điểm vào; cách ánh xạ sang cấu hình thuộc tài liệu đúng sản phẩm và phiên bản ở bước triển khai được phê duyệt riêng.

Cấu hình ứng dụng và chính sách máy chủ cũng cần được tách về trách nhiệm. Hồ sơ học tập chỉ ghi tên nhóm cấu hình, kiểu dữ liệu, yêu cầu bắt buộc và người quản lý. Không đưa thông tin xác thực hay giá trị riêng tư vào artifact, ví dụ hoặc nhật ký.

## 5. Thiết kế đồng thời bằng ngân sách tài nguyên

### 5.1. Phân biệt các đơn vị

- **Bản sao ứng dụng:** một đơn vị được nền tảng quản lý độc lập.
- **Worker process:** một tiến trình Python thực thi ứng dụng.
- **Thread:** một luồng trong tiến trình; một số trạng thái được chia sẻ với các luồng cùng tiến trình.
- **Coroutine/task:** đơn vị công việc được event loop điều phối hợp tác.
- **Pool:** nhóm tài nguyên có giới hạn, chẳng hạn số phiên truy cập dữ liệu.

Không cộng các đại lượng này như thể chúng là một. Bốn coroutine chờ trên một pool đã hết chỗ vẫn phải đợi. Bốn worker có thể tạo bốn pool riêng. Bộ nhớ toàn cục của một worker cũng không phải kho phiên dùng chung giữa các worker.

Với mã đồng bộ, cần biết các tài nguyên dùng chung có an toàn luồng không. Với mã async, cần biết thao tác nào nhường quyền điều khiển và thao tác nào chặn. Với tính toán nặng, cần ngân sách CPU riêng thay vì kỳ vọng đổi giao diện sẽ tự tăng thông lượng.

### 5.2. Tính cả giai đoạn hai bản cùng tồn tại

Xét hồ sơ tổng hợp sau, chỉ dùng để tính toán thiết kế:

| Dữ kiện | Giá trị giả định |
|---|---:|
| Bộ nhớ dành cho nhóm tiến trình ứng dụng | 800 MiB |
| Bộ nhớ dự trù cho mỗi worker | 160 MiB |
| Phần dự trù cho quản lý và chi phí khác | 100 MiB |
| Worker bản cũ trong giai đoạn chuyển tiếp | 2 |
| Worker bản mới dự kiến | 2 |
| Trần pool dữ liệu mỗi worker | 6 |
| Tài nguyên dữ liệu dành riêng cho thành phần khác | 8 |
| Ngân sách tài nguyên dữ liệu của tình huống | 40 |

Tính đỉnh chuyển tiếp:

```text
Bộ nhớ = (2 cũ + 2 mới) × 160 + 100 = 740 MiB
Biên bộ nhớ = 800 − 740 = 60 MiB

Tài nguyên dữ liệu = (2 cũ + 2 mới) × 6 + 8 = 32
Biên tài nguyên dữ liệu = 40 − 32 = 8
```

Phương án nằm trong hai ngân sách giả định. Tuy nhiên, 60 MiB chỉ là biên số học; nếu dữ liệu đỉnh chưa đủ đại diện, chưa có cơ sở kết luận biên đó an toàn.

Nếu tăng bản mới lên ba worker:

```text
Bộ nhớ = (2 + 3) × 160 + 100 = 900 MiB > 800 MiB
Tài nguyên dữ liệu = (2 + 3) × 6 + 8 = 38 ≤ 40
```

Phương án bị loại vì bộ nhớ dù ngân sách dữ liệu vẫn đạt. Không dùng việc một chỉ số đạt để bù cho một chỉ số vượt trần.

Các công thức này là mô hình học tập, không phải dự đoán hiệu năng. Không suy ra số yêu cầu mỗi giây từ số worker nếu chưa có bằng chứng phù hợp. Với hệ thống thật, còn phải xét bộ nhớ thay đổi theo tải, giới hạn tệp, số phiên dài hạn và các thành phần ngoài mô hình.

### 5.3. Giới hạn và chống dồn việc

Kế hoạch phải nêu điều gì xảy ra khi hết năng lực: chờ có giới hạn, từ chối có kiểm soát hay chuyển sang hàng đợi công việc đã thiết kế. Không để mọi hàng đợi và mọi pool đều “không giới hạn”. Đồng thời, không nhầm cơ chế giới hạn đồng thời của server với một hàng đợi công việc bền vững.

Với Uvicorn, tài liệu phân biệt giới hạn đồng thời ở lớp ứng dụng với backlog ở lớp hệ điều hành; công việc bị từ chối bởi giới hạn đồng thời không được chuyển sang backlog để chờ xử lý. Bài này chỉ dùng sự phân biệt đó trong thiết kế, không đề xuất giá trị cấu hình cụ thể. [Uvicorn: Concurrency and backlog](https://uvicorn.dev/server-behavior/#concurrency-and-backlog).

## 6. Vòng đời tài nguyên và dừng có kiểm soát

### 6.1. Tài nguyên phải có chủ sở hữu

| Tài nguyên | Phạm vi thường cần xem xét | Quy tắc bàn giao |
|---|---|---|
| Pool bất đồng bộ | Event loop tạo ra nó | Không chuyển sang loop khác theo suy đoán |
| Pool của một worker | Tiến trình tương ứng | Tính số lượng theo tổng worker đang tồn tại |
| Giao dịch dữ liệu | Một đơn vị nghiệp vụ | Hoàn tất hoặc hủy rõ ràng |
| Tài nguyên phản hồi luồng | Đến khi kết thúc luồng | Dọn cả khi hoàn tất lẫn kết thúc sớm |
| Công việc cần sống qua thay bản | Kho công việc bền vững riêng | Có định danh, trạng thái và quy tắc xử lý lại |

ASGI lifespan cung cấp thông điệp startup/shutdown trong event loop. Đặc tả yêu cầu lifespan gắn với từng event loop xử lý yêu cầu; tài nguyên như pool cần ở đúng loop đó. Uvicorn cũng ghi rõ mỗi worker thực hiện lifespan độc lập. Một thao tác đặt trong startup vì thế không mặc nhiên “chỉ chạy một lần cho cả bản phát hành”. [ASGI: Lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html), [Uvicorn: Lifespan](https://uvicorn.dev/concepts/lifespan/).

Không đặt thay đổi dữ liệu toàn cục hoặc lịch công việc duy nhất vào startup mỗi worker khi chưa có cơ chế phối hợp riêng. Nếu bốn worker cùng khởi tạo, bốn lần thực hiện là tình huống phải được dự liệu.

### 6.2. Phiếu vòng đời ASGI

Dưới đây là bản ghi sự kiện tối giản để đọc trên giấy, không phải chương trình server:

```text
worker M1: nhận lifespan.startup
worker M1: tài nguyên bắt buộc đã sẵn sàng
worker M1: phát lifespan.startup.complete
worker M1: được phép xử lý công việc
worker M1: phục vụ công việc theo hợp đồng nghiệp vụ
worker M1: không nhận thêm công việc mới
worker M1: xử lý phần việc đang dở theo chính sách drain
worker M1: nhận lifespan.shutdown
worker M1: đóng tài nguyên do mình sở hữu
worker M1: phát lifespan.shutdown.complete
```

Nếu khởi tạo bắt buộc thất bại, phiếu phải thể hiện thất bại khởi tạo, không chuyển sang “sẵn sàng”. Đặc tả lifespan phân biệt thông điệp `lifespan.startup.failed` với việc ứng dụng ném ngoại lệ do không hỗ trợ lifespan; không coi hai trường hợp là cùng một cơ chế báo lỗi. [ASGI: Startup Failed](https://asgi.readthedocs.io/en/stable/specs/lifespan.html#startup-failed-send-event).

WSGI không có cùng bộ thông điệp này. Với WSGI, phải ghi hook khởi tạo/dọn dẹp nào của framework hoặc server được dùng và phạm vi của nó. Không gán tên lifespan vào một WSGI app để làm hồ sơ trông đầy đủ.

### 6.3. Sẵn sàng, còn sống và hoàn thành là ba câu hỏi khác nhau

Trong hồ sơ ngoại tuyến:

- **Còn sống:** tiến trình chưa kết thúc và bộ điều phối của nó còn hoạt động theo bằng chứng đã ghi.
- **Sẵn sàng:** ứng dụng đã hoàn tất điều kiện bắt buộc để nhận công việc mới.
- **Hoàn thành:** công việc cụ thể có kết quả nghiệp vụ và tài nguyên đã được giải phóng theo hợp đồng.

Không dùng một bản ghi “tiến trình tồn tại” để chứng minh cả ba điều. Ngược lại, lỗi khởi tạo tài nguyên bắt buộc phải chặn trạng thái sẵn sàng, không được bị che bằng một nhãn thành công chung.

Ở bài này, các trạng thái được đối chiếu từ hồ sơ tổng hợp. Không cần xây hay gọi điểm kiểm tra trực tuyến.

### 6.4. Lập ngân sách thời gian dừng

Đặt rõ các khoảng thời gian, tránh gọi tất cả bằng một từ “timeout”:

| Khoảng thời gian | Ý nghĩa |
|---|---|
| Thời gian chờ bắt đầu công việc | Công việc được giữ chờ trước khi được xử lý |
| Thời hạn nghiệp vụ | Thời gian xử lý được chấp nhận cho một loại việc |
| Drain | Cho phần việc đang dở kết thúc sau khi ngừng nhận việc mới |
| Cleanup | Dọn tài nguyên sau giai đoạn xử lý |
| Hạn dừng của nền tảng | Ngân sách tổng trước khi tiến trình có thể bị kết thúc cưỡng bức |

Ví dụ độc lập với bài toán bộ nhớ:

```text
Chuyển trạng thái không sẵn sàng và ổn định việc bàn giao: 5 giây
Chờ phần việc đang dở:                                  20 giây
Dọn tài nguyên:                                         4 giây
Biên dự phòng:                                          6 giây
Tổng dự trù:                                           35 giây
Hạn dừng của tình huống:                                40 giây
```

Phương án còn 5 giây ngoài phần dự phòng đã tính. Nếu một công việc không thể ngắt kéo dài 60 giây thì không thể hứa luôn hoàn thành nó trong cửa sổ drain 20 giây. Cần thay đổi thiết kế công việc hoặc ngân sách được phê duyệt, không chỉ đổi lời mô tả thành “graceful”.

Các server có cơ chế dừng khác nhau. Chẳng hạn, Uvicorn mô tả việc chờ phản hồi và tác vụ hoàn tất trong giới hạn thời gian đã cấu hình. Đó là bảo đảm có điều kiện, không phải bảo đảm mọi công việc đều hoàn tất dù kéo dài bao lâu. [Uvicorn: Graceful Process Shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown).

## 7. Bản phát hành bất biến và tương thích dữ liệu

### 7.1. Phân biệt build, release và chuyển quyền xử lý

- **Build:** tạo artifact từ mã và tập phụ thuộc xác định.
- **Release:** gắn artifact với bản kê cấu hình, tài nguyên và chính sách đã được duyệt.
- **Chuyển quyền xử lý:** đưa release vào vai trò nhận công việc theo kế hoạch của nền tảng.

Một artifact nên được nhận diện bằng định danh và dấu vân tay, không bằng nhãn mơ hồ như “bản mới nhất”. Không sửa trực tiếp mã của một bản đã phát hành rồi vẫn giữ nguyên định danh cũ. Khi cần quay lui, phải biết chính xác mình đang quay về artifact, cấu hình và hợp đồng dữ liệu nào.

Ở phạm vi bài học, ta chỉ chuẩn bị phiếu quyết định cho ba bước. Không thực hiện bước chuyển quyền trên hạ tầng thật.

### 7.2. Hai bản cùng tồn tại cần đọc và ghi được dữ liệu chung

Giả sử kho bản ghi tổng hợp có hai trường ban đầu: `item_code`, `quantity`.

- **S1:** chỉ có hai trường ban đầu.
- **S1-mở-rộng:** thêm `display_name`, cho phép thiếu giá trị và có giá trị mặc định rỗng theo hợp đồng dữ liệu.
- **S2:** `display_name` trở thành bắt buộc, không có giá trị mặc định.

Bản ứng dụng **A** chỉ biết hai trường ban đầu. Trong tình huống này, đã xác nhận A bỏ qua trường bổ sung khi đọc và ghi theo tên trường cụ thể. Bản **B** biết `display_name`, đọc giá trị rỗng thì dùng `item_code` để hiển thị và luôn cung cấp tên khi ghi mới.

| Ứng dụng | S1 | S1-mở-rộng | S2 |
|---|---|---|---|
| A | Đọc/ghi đạt | Đọc/ghi đạt theo giả định đã nêu | Ghi không đạt vì thiếu tên |
| B | Không đạt vì trường cần dùng chưa có | Đọc/ghi đạt | Đọc/ghi đạt với dữ liệu đã chuyển đổi hợp lệ |

Trình tự thiết kế:

1. Chuẩn bị S1-mở-rộng và chứng minh A còn hoạt động với nó.
2. Cho A và B cùng tồn tại trong cửa sổ chuyển tiếp đã tính nguồn lực.
3. Nếu B chưa đạt, A vẫn có thể tiếp tục trên S1-mở-rộng theo ma trận.
4. Chỉ xem xét S2 sau khi không còn A ghi dữ liệu, đã xử lý các bản ghi thiếu tên và đã kết thúc thời hạn cần quay lui về A.

Đây là tư duy **mở rộng trước, thu hẹp sau**. Không coi khôi phục mã A sau khi sang S2 là một phương án quay lui đã được chứng minh. Ma trận nói rõ việc ghi của A không còn hợp lệ.

Các thao tác dữ liệu ở đây chỉ là trạng thái thiết kế. Việc thay đổi lược đồ thực tế cần kế hoạch riêng về thời gian khóa, sao lưu, phục hồi và quyền thực hiện; không có lệnh thay đổi dữ liệu trong bài.

### 7.3. Tác vụ nền cũng có hợp đồng phiên bản

Công việc nền không tự bền vững chỉ vì được tạo từ một handler async. Phiếu phát hành cần nêu:

- Phiên bản định dạng công việc mà bản cũ và bản mới đọc được.
- Định danh nghiệp vụ để nhận biết việc bị gửi hoặc xử lý lặp.
- Khi nào ghi nhận hoàn tất, khi nào được thử lại và ai chịu trách nhiệm.
- Chính sách khi worker dừng giữa xử lý và ghi kết quả.
- Điều kiện để quay về bản ứng dụng cũ trong khi vẫn còn công việc do bản mới tạo.

Ví dụ ngoại tuyến: bản A chỉ đọc công việc `v1`, bản B đọc `v1` và `v2`. Trong thời gian còn khả năng quay về A, B tiếp tục tạo `v1`, hoặc phải có bằng chứng rằng không còn `v2` chờ A xử lý. Chỉ nhìn lược đồ kho dữ liệu là chưa đủ để kết luận quay lui được.

Không dùng một task nằm trong bộ nhớ tiến trình làm cam kết cho công việc phải tồn tại qua thay bản. Cần một thiết kế bền vững riêng, phù hợp mức quan trọng của công việc.

## 8. Sản phẩm mẫu: phiếu bàn giao ngoại tuyến

Phiếu dưới đây thuộc tình huống giả định **Kho Mẫu**, gồm 240 bản ghi mặt hàng tổng hợp. Ứng dụng hiện tại đồng bộ, không cần phiên tương tác dài hạn. Nhóm chọn thiết kế WSGI trên nền tảng Linux đã được xác định trong tình huống.

```yaml
record_type: offline_release_design
application_label: kho-mau
release_label: B
artifact_ref: synthetic-artifact-B
runtime_inventory_ref: synthetic-runtime-inventory-B
application_interface: WSGI
entrypoint_kind: application_callable
server_candidate: Gunicorn
server_version_ref: synthetic-reviewed-version-record
worker_model: synchronous_processes
long_lived_interactions_required: false
worker_count_old: 2
worker_count_new: 2
memory_budget_mib: 800
memory_per_worker_mib: 160
other_memory_mib: 100
data_pool_limit_per_worker: 6
other_data_slots: 8
data_slot_budget: 40
schema_during_overlap: S1-mo-rong
rollback_application: A
rollback_schema_required: S1-mo-rong
job_format_during_overlap: v1
handover_gate: awaiting_evidence_review
```

Các giá trị có tiền tố `synthetic` chỉ là nhãn tham chiếu của bài tập, không phải dấu vân tay hay bằng chứng đã thu được. Muốn kết luận đạt, phiếu phải gắn được với hồ sơ thật trong phạm vi được phép của một dự án cụ thể. Chưa điền đủ bằng chứng thì giữ trạng thái chờ review.

### 8.1. Vì sao chọn WSGI cho Kho Mẫu?

- Giao diện ứng dụng đã là WSGI; không cần thêm adapter để đạt yêu cầu hiện tại.
- Nghiệp vụ đồng bộ và phản hồi ngắn phù hợp cách đội hiện tại hiểu và quản lý tài nguyên.
- Yêu cầu không có WebSocket; chọn ASGI chỉ để “hiện đại hơn” không giải quyết một nhu cầu đã nêu.
- Tình huống hai bản cùng tồn tại có ngân sách rõ ràng và có đường quay về A trước khi thu hẹp lược đồ.

Đây là kết luận cho bộ dữ kiện đã cho, không phải kết luận WSGI luôn tốt hơn ASGI. Nếu yêu cầu mới buộc ứng dụng có phiên tương tác dài hạn, nhóm phải xem lại đầu vào ứng dụng, chuỗi phụ thuộc và chính sách dừng trước khi sửa nhãn giao diện trong phiếu.

### 8.2. Ai nhận phần nào?

| Vai trò trong bài tập | Nội dung bàn giao |
|---|---|
| Người phụ trách ứng dụng | Loại callable, hợp đồng lỗi, trạng thái tài nguyên |
| Người phụ trách bản dựng | Artifact, bản kê phụ thuộc và nền tảng tương thích |
| Người phụ trách dữ liệu | Ma trận S1/S1-mở-rộng/S2 và giới hạn quay lui |
| Người phụ trách nền tảng | Mô hình tiến trình, ngân sách và trình tự dừng |
| Người quyết định phát hành | Bằng chứng các cổng chấp nhận và quyết định giữ/dừng/chuyển tiếp |

Nếu nền tảng có lớp trung gian tiếp nhận, ghi rõ chủ sở hữu ranh giới tin cậy, danh tính yêu cầu và giới hạn đầu vào. Không mặc định tin mọi metadata chuyển tiếp. Bài này không cung cấp cấu hình proxy, cấu hình mạng hay thông tin xác thực; những hạng mục đó cần được thiết kế và phê duyệt riêng.

### 8.3. Hoàn thiện sản phẩm bàn giao từ đầu vào đến quyết định

Với đúng đầu vào Kho Mẫu, đầu ra hoàn chỉnh của bài tập là **phiếu YAML ở trên cùng bảng nghiệm thu tĩnh dưới đây**. Bảng ghi bằng chứng cần có và kết luận có thể rút ra từ dữ kiện đã cho; không tuyên bố đã thu được nhật ký hay đã xử lý 240 bản ghi.

| Cổng của hồ sơ B | Bằng chứng tĩnh cần bàn giao | Kết luận theo dữ kiện hiện có |
|---|---|---|
| Giao diện và nền tảng | WSGI callable, nghiệp vụ đồng bộ, không cần WebSocket, nền tảng Linux | WSGI/Gunicorn là ứng viên nhất quán; chưa có bản kê phiên bản để xác nhận toàn bộ phụ thuộc |
| Artifact và môi trường | Định danh bất biến, dấu vân tay, phiên bản Python và phụ thuộc, metadata nền tảng | Các nhãn `synthetic` chưa thay thế được bằng chứng; giữ chờ review |
| Bộ nhớ chuyển tiếp | Bảng tính cho 2 worker A và 2 worker B | Đỉnh 740 MiB trong 800 MiB, còn 60 MiB về số học; vẫn cần nguồn dự trù bộ nhớ đại diện |
| Tài nguyên dữ liệu | Bảng tính pool của cả A và B cùng phần dành cho thành phần khác | Đỉnh 32 trong 40, còn 8; không chỉ tính pool của B |
| Vòng đời WSGI | Mô tả hook khởi tạo/đóng tài nguyên của server và framework đã chọn, phạm vi mỗi worker, trình tự ngừng nhận việc và cleanup | Chưa có bằng chứng hook cụ thể; không thay bằng thông điệp lifespan của ASGI |
| Dữ liệu và công việc | Ma trận A/B trên S1-mở-rộng, hợp đồng công việc `v1`, điều kiện kết thúc cửa sổ quay lui | Có đường quay lui về A theo giả định đã nêu, chỉ khi giữ các điều kiện tương thích này |
| Kết quả nghiệp vụ | Bảng đối chiếu đúng 240 bản ghi tổng hợp: đầu vào, kết quả mong đợi, kết quả đối chiếu và trạng thái hoàn tất | Chưa cung cấp bảng kết quả; không được suy từ số lượng bản ghi ra thành công |
| Quyết định bàn giao | Danh sách phần còn thiếu và người phụ trách tương ứng ở mục 8.2 | Giữ `handover_gate: awaiting_evidence_review`; chưa chấp nhận chuyển quyền xử lý |

Chuỗi đầu-cuối là: nhận yêu cầu đồng bộ → chọn ứng viên WSGI → đối chiếu phiên bản và phụ thuộc → tính nguồn lực chuyển tiếp → kiểm tra vòng đời và tương thích → chuyển phiếu cùng các phần còn thiếu cho đúng người phụ trách. Một hồ sơ kết thúc bằng quyết định **chờ có lý do** vẫn là sản phẩm bàn giao hoàn chỉnh; nó không phải bằng chứng bản phát hành đã vận hành thành công.

### 8.4. Nhánh ngoại lệ và giới hạn chấp nhận

- Nếu đề xuất đổi từ 2 lên 3 worker B mà giữ nguyên đầu vào khác, bộ nhớ thành 900 MiB, vượt 800 MiB là 100 MiB. Ghi cổng tài nguyên **không đạt** và dừng chuyển tiếp phương án đó, dù tài nguyên dữ liệu 38 vẫn nằm trong 40. Không tự đổi ngân sách để làm đẹp kết quả.
- Nếu yêu cầu mới xuất hiện WebSocket, quyết định WSGI của ca hiện tại không còn đáp ứng yêu cầu này. Mở lại ma trận giao diện và phụ thuộc, bổ sung thiết kế vòng đời phiên dài hạn rồi mới đề xuất ASGI; không chỉ sửa trường `application_interface`.
- Nếu chưa có hồ sơ hook dọn tài nguyên hoặc kết quả đối chiếu 240 bản ghi, giữ **chờ review**, không biến ô còn thiếu thành “đạt”. Bằng chứng dự kiến phải được phân biệt với kết quả đã xác nhận.

## 9. Đối chiếu bằng chứng, không chỉ nhãn “thành công”

### 9.1. Bộ bằng chứng tối thiểu

Một phiếu bàn giao có thể gồm:

1. Bản kê artifact và môi trường phụ thuộc.
2. Ma trận giao diện app, middleware, server và nền tảng.
3. Tính toán đỉnh tài nguyên lúc hai bản cùng tồn tại.
4. Nhật ký vòng đời đã khử dữ liệu riêng tư, gắn với release và worker.
5. Bảng kết quả nghiệp vụ của bộ bản ghi tổng hợp.
6. Ma trận dữ liệu và tác vụ nền cho bản cũ/bản mới.
7. Kịch bản dừng, điều kiện hủy và giới hạn quay lui.

Nhật ký mẫu, chỉ để suy luận ngoại tuyến:

```text
release=B worker=M1 event=resources_ready result=pass
release=B worker=M2 event=resources_ready result=pass
release=B record=R017 event=response_metadata_created result=pass
release=B record=R017 event=response_body_complete result=fail
release=B record=R017 event=resource_cleanup result=pass
```

R017 có cleanup đạt nhưng phản hồi chưa hoàn chỉnh. Không ghi nhận toàn bộ yêu cầu thành công chỉ vì đã tạo metadata phản hồi. Tương tự, có bản ghi startup đạt không chứng minh mọi nghiệp vụ sau đó đều đúng.

### 9.2. Định nghĩa mẫu số và điều kiện chấp nhận

Giả sử bảng tổng hợp của một ca học tập độc lập ghi:

| Kết quả | Số bản ghi |
|---|---:|
| Hoàn thành đúng nghiệp vụ | 98 |
| Từ chối đúng quy tắc nghiệp vụ | 1 |
| Không hoàn tất do lỗi kỹ thuật | 1 |
| Tổng bản ghi được đánh giá | 100 |

Nếu chỉ số được định nghĩa là “lỗi kỹ thuật trên tổng bản ghi được đánh giá” thì kết quả là `1 / 100 = 1%`. Không đưa trường hợp từ chối đúng nghiệp vụ vào tử số lỗi kỹ thuật. Nhưng nếu tiêu chí phát hành là **không có bản ghi dở dang trong bộ 100 bản ghi này**, ca vẫn không đạt.

Đây không phải ngưỡng production phổ quát và cũng không chứng minh hiệu năng. Nó minh họa việc định nghĩa tiêu chí trước khi đọc kết quả. Các chỉ số độ trễ, đỉnh bộ nhớ, tuổi công việc chờ và tài nguyên còn giữ sau dừng cũng cần đơn vị, cửa sổ đánh giá và nguồn bằng chứng riêng.

### 9.3. Quy tắc quyết định có thể kiểm tra

Một cổng bàn giao nên có dạng:

```text
CHẤP NHẬN THIẾT KẾ khi:
- không có mâu thuẫn giao diện ứng dụng/server;
- tất cả phụ thuộc bắt buộc đã có bằng chứng tương thích;
- đỉnh tài nguyên nằm trong ngân sách đã duyệt;
- vòng đời tài nguyên và cửa sổ dừng nhất quán;
- dữ liệu và công việc nền cho phép kế hoạch cùng tồn tại/quay lui;
- bộ hồ sơ nghiệp vụ không có trường hợp dở dang trái tiêu chí.

GIỮ NGUYÊN TRẠNG THÁI CHỜ nếu thiếu bằng chứng.
DỪNG CHUYỂN TIẾP nếu một điều kiện bắt buộc không đạt.
```

Chấp nhận thiết kế không đồng nghĩa cho phép thực thi một thay đổi trên hệ thống thật. Hồ sơ này là đầu vào cho quyết định có thẩm quyền ở bước sau.

## Lỗi thường gặp và cách sửa

| Dấu hiệu trong hồ sơ | Vì sao chưa đạt | Hướng sửa ở mức thiết kế |
|---|---|---|
| ASGI server ghép trực tiếp với WSGI callable nhưng không có hợp đồng adapter | Hai bên chờ cách gọi khác nhau | Chọn WSGI server hoặc đánh giá adapter có chủ đích |
| “Đã có async view nên mọi phụ thuộc đều không chặn” | Không có bằng chứng cho toàn chuỗi; lời gọi đồng bộ chặn trực tiếp có thể giữ event loop | Lập ma trận sync/async từng lớp, chỉ rõ ranh giới thích nghi cho phụ thuộc còn đồng bộ |
| Dùng số worker từ ví dụ của dự án khác | Không liên hệ với nguồn lực của dự án, có thể vượt trần bộ nhớ hoặc pool | Tính ngân sách và nêu giả định cho cả bản cũ/bản mới, loại phương án vượt bất kỳ trần nào |
| Pool dữ liệu chỉ được tính cho bản mới | Bỏ sót tài nguyên bản cũ lúc chuyển tiếp, làm đánh giá thiếu đỉnh thực tế của mô hình | Cộng đỉnh của toàn bộ worker đang tồn tại và phần dành cho thành phần khác |
| Startup mỗi worker tạo một công việc toàn cục duy nhất | Có thể tạo trùng | Tách trách nhiệm điều phối công việc |
| Dừng cưỡng bức trước khi drain/cleanup hoàn tất | Có thể bỏ dở công việc | Sửa ngân sách và chính sách phục hồi |
| Lưu trạng thái cần chia sẻ trong biến toàn cục | Mỗi tiến trình có bản trạng thái riêng, nên các worker có thể đưa ra kết quả không nhất quán | Chọn chủ sở hữu trạng thái và hợp đồng chia sẻ, phân biệt trạng thái riêng của worker với trạng thái nghiệp vụ dùng chung |
| Quay về artifact cũ sau thay đổi dữ liệu không tương thích | Mã cũ không còn đọc/ghi được | Duy trì cửa sổ tương thích hoặc lập kế hoạch khác |
| Hai tầng cùng tự nhân số worker mà không có chủ sở hữu | Số tiến trình thực vượt mô hình tính toán | Ghi rõ số bản sao và worker ở từng tầng |
| Dùng nhãn “startup thành công” để kết luận release thành công | Chưa xét nghiệp vụ, tài nguyên và dừng | Tách các cổng chấp nhận |

## Bài thực hành

Các bài tập độc lập với nhau. Không cài hay chạy server; chỉ dùng dữ kiện được cung cấp.

### Bài 1: Chọn giao diện và giải thích

Nhóm có một ứng dụng biểu mẫu WSGI, dùng thư viện dữ liệu đồng bộ, chỉ trả kết quả ngắn. Môi trường mục tiêu cần hỗ trợ Windows trực tiếp. Một đề xuất nói: “Chuyển nhãn thành ASGI và chọn thêm worker là xong”.

Yêu cầu:

1. Nêu một nhóm server phù hợp để đánh giá trước.
2. Chỉ ra hai thông tin còn thiếu trong đề xuất ASGI.
3. Giải thích vì sao không thể suy số công việc đồng thời chỉ từ chữ WSGI.

### Bài 2: Tính đỉnh nguồn lực

Một ca mới có 900 MiB ngân sách, 180 MiB mỗi worker, 120 MiB chi phí khác. Có hai worker cũ và hai worker mới cùng tồn tại. Mỗi worker có trần pool 5, thành phần khác giữ 6 tài nguyên dữ liệu, tổng ngân sách dữ liệu là 24.

Yêu cầu: tính đỉnh bộ nhớ và đỉnh tài nguyên dữ liệu; quyết định phương án có đạt cả hai điều kiện không.

### Bài 3: Đọc vòng đời ASGI

Phiếu giả lập ghi hai worker N1 và N2. Mỗi worker đều khởi tạo pool riêng trong lifespan. N1 báo hoàn tất startup; N2 báo `lifespan.startup.failed`. Người bàn giao vẫn ghi “cả hai worker sẵn sàng” vì tiến trình N2 từng tồn tại trong danh sách.

Yêu cầu: chỉ ra kết luận sai; nêu bằng chứng cần có trước khi đánh dấu đủ hai worker sẵn sàng.

### Bài 4: Quyết định quay lui

A chỉ đọc/ghi được S1 và S1-mở-rộng. B đã được phát hành trong mô hình thiết kế, sau đó dữ liệu chuyển sang S2 không tương thích với việc ghi của A. Ngoài ra, vẫn còn công việc `v2` mà A không đọc được. Phiếu sự cố đề xuất “khôi phục artifact A là hoàn tất”.

Yêu cầu: liệt kê hai điều kiện độc lập khiến đề xuất chưa đủ và nêu quyết định phù hợp với bằng chứng hiện tại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>


**Bài 1.** Đánh giá WSGI server hỗ trợ Windows trực tiếp, chẳng hạn Waitress, trước khi thêm một ranh giới thích nghi mới. Đề xuất ASGI thiếu mô tả cách thích nghi WSGI callable và thiếu bằng chứng tương thích của middleware/thư viện dữ liệu. WSGI là giao diện; số tiến trình, luồng, loại worker và tài nguyên mới quyết định giới hạn đồng thời của cấu hình cụ thể.

**Bài 2.** Bộ nhớ là `(2 + 2) × 180 + 120 = 840 MiB`, còn 60 MiB trong mô hình. Tài nguyên dữ liệu là `(2 + 2) × 5 + 6 = 26`, vượt ngân sách 24 là 2. Phương án không đạt. Cần sửa mô hình và đánh giá lại cả hai ngân sách; không kết luận đạt chỉ vì bộ nhớ đủ.

**Bài 3.** Sự tồn tại của N2 không chứng minh startup hoàn tất. Cần bằng chứng hoàn tất các tài nguyên bắt buộc và startup của từng worker dự kiến. Với dữ kiện đang có, chỉ N1 có bằng chứng đó; phiếu phải ghi thiếu năng lực/sẵn sàng của N2 và chặn việc kết luận đủ hai worker.

**Bài 4.** Có hai rào cản độc lập: hợp đồng dữ liệu S2 và định dạng công việc `v2`. Không chấp nhận đường quay lui A chỉ dựa trên artifact. Cần giữ trạng thái sự cố có kiểm soát và trình phương án tương thích dữ liệu/công việc cho người có thẩm quyền; không tự suy ra rằng khôi phục mã sẽ khôi phục dữ liệu hay công việc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một Flask async view không đủ để kết luận ứng dụng đã chuyển từ WSGI sang ASGI?
2. Build, release và chuyển quyền xử lý khác nhau ở đầu ra hoặc trách nhiệm nào?
3. Một nhật ký có `response_metadata_created=pass`, `response_body_complete=fail` và `resource_cleanup=pass` chứng minh điều gì, và không chứng minh điều gì?
4. Vì sao không thể xem giới hạn đồng thời của server là một hàng đợi công việc bền vững?
5. Tài nguyên pool bất đồng bộ phải gắn với phạm vi nào? Vì sao không thể tự ý chuyển pool giữa các event loop?
6. Khi rà soát hồ sơ, “thiếu bằng chứng” khác “có bằng chứng không đạt” như thế nào về quyết định bàn giao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Async view mô tả cách viết phần xử lý, còn WSGI/ASGI là hợp đồng ở ranh giới ứng dụng với server. Trong mô hình Flask WSGI đã nêu, một yêu cầu async vẫn chiếm worker trong chu kỳ xử lý; cần xác định callable và toàn bộ chuỗi trước khi kết luận giao diện thay đổi.
2. Build tạo artifact từ mã và phụ thuộc; release gắn artifact với cấu hình, tài nguyên và chính sách đã duyệt; chuyển quyền xử lý đưa release vào vai trò nhận việc theo kế hoạch. Tách ba việc giúp không nhầm việc có gói cài đặt với việc đã được phép phục vụ.
3. Nhật ký ghi nhận đã tạo metadata và đã đi qua bước cleanup theo hồ sơ, nhưng phần thân phản hồi chưa hoàn tất. Vì kết quả trả về chưa đầy đủ, không được dùng riêng metadata hoặc cleanup để ghi nhận yêu cầu thành công.
4. Giới hạn đồng thời kiểm soát số công việc đang được xử lý hoặc bị từ chối tại ranh giới server, không cam kết lưu việc qua lúc tiến trình dừng. Công việc cần sống qua thay bản phải có nơi lưu bền vững, trạng thái và quy tắc thử lại riêng.
5. Pool phải thuộc event loop tạo và sử dụng nó, đồng thời được quản lý theo vòng đời worker tương ứng. Giữ tài nguyên đúng loop tránh phá hợp đồng sử dụng; với nhiều worker, phải tính và chứng minh việc khởi tạo/đóng của từng phạm vi, không suy ra một pool chung cho cả release.
6. Thiếu bằng chứng dẫn đến giữ hồ sơ chờ review và nêu rõ ai cần bổ sung gì. Bằng chứng cho thấy điều kiện bắt buộc không đạt dẫn đến dừng chuyển tiếp phương án và sửa thiết kế; cả hai trạng thái đều không cho phép đánh dấu chấp nhận.

</details>

## Checklist nghiệm thu

Checklist này dành cho **hồ sơ thiết kế ngoại tuyến**, không phải yêu cầu cài đặt, chạy dịch vụ hay gọi một endpoint.

- [ ] Xác định callable/factory, WSGI/ASGI và chuỗi middleware; không còn cặp app/server khác hợp đồng mà thiếu phương án tương thích.
- [ ] Có bản kê đúng phiên bản Python, server, phụ thuộc trực tiếp/gián tiếp và nền tảng mục tiêu; nhãn tổng hợp được đánh dấu là chưa xác nhận.
- [ ] Artifact có định danh bất biến và yêu cầu dấu vân tay trong hồ sơ; không dùng “bản mới nhất” làm căn cứ quay lui.
- [ ] Tính đỉnh bộ nhớ cho mọi worker cũ/mới cùng tồn tại, kèm chi phí khác, đơn vị, giả định và nguồn dự trù; không vượt ngân sách.
- [ ] Tính riêng đỉnh pool dữ liệu và phần của thành phần khác; không coi ngân sách bộ nhớ đạt là đủ để thông qua tài nguyên dữ liệu.
- [ ] Ghi chủ sở hữu và phạm vi tạo/đóng từng tài nguyên; ASGI pool ở đúng event loop, còn WSGI có hook phù hợp được chỉ rõ trong hồ sơ.
- [ ] Có điều kiện sẵn sàng của từng worker và nhánh startup thất bại; không dùng sự tồn tại của tiến trình làm bằng chứng sẵn sàng.
- [ ] Ngân sách dừng tách bàn giao, drain, cleanup và dự phòng, tổng không vượt hạn dừng; có quyết định cho công việc vượt cửa sổ drain.
- [ ] Ma trận dữ liệu cũ/mới chỉ rõ điều kiện cùng tồn tại và quay lui; không đề xuất quay về A khi hợp đồng ghi của A không còn hợp lệ.
- [ ] Định dạng công việc nền, xử lý lặp và giới hạn thử lại tương thích với phương án quay lui; không coi task trong bộ nhớ là lưu trữ bền vững.
- [ ] Bảng đối chiếu nghiệp vụ có mẫu số và tiêu chí hoàn tất; phản hồi thiếu body không được gộp vào nhóm thành công vì cleanup đạt.
- [ ] Mỗi cổng có kết luận đạt/chờ/không đạt và người phụ trách; phần thiếu bằng chứng giữ chờ, phần không đạt chặn chuyển tiếp, không suy thành phê duyệt thực thi.

## 10. Những điểm cần mang sang lần thiết kế tiếp theo

Một kế hoạch triển khai web Python đủ rõ phải trả lời được bốn câu hỏi:

1. **Ai gọi ai theo hợp đồng nào?** WSGI hay ASGI, callable hay factory, có adapter không.
2. **Mỗi tài nguyên sống ở đâu và đến bao giờ?** Tiến trình, luồng, event loop, yêu cầu hay công việc bền vững.
3. **Điều gì xảy ra khi hai bản cùng tồn tại?** Đỉnh nguồn lực, đọc/ghi dữ liệu, định dạng công việc và giới hạn quay lui.
4. **Bằng chứng nào cho phép chuyển tiếp hoặc buộc dừng?** Tiêu chí cụ thể, chủ sở hữu và trạng thái chờ khi thông tin chưa đủ.

Chọn server là một phần của thiết kế này. Giá trị chính của bản bàn giao là làm cho người nhận hiểu được giả định, giới hạn và cách ra quyết định, thay vì chỉ có tên một công cụ hoặc một câu lệnh khởi động.

## Tài liệu tham khảo

- [PEP 3333: hợp đồng WSGI](https://peps.python.org/pep-3333/).
  Tra cứu giao diện callable, iterable phản hồi và trách nhiệm gọi `close()` của server.
- [ASGI: giao diện chính](https://asgi.readthedocs.io/en/stable/specs/main.html), [HTTP/WebSocket](https://asgi.readthedocs.io/en/stable/specs/www.html), [lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).
  Tra cứu scope, thông điệp, phiên bản đặc tả con và vòng đời startup/shutdown theo event loop.
- [Flask: triển khai](https://flask.palletsprojects.com/en/stable/deploying/), [Gunicorn](https://flask.palletsprojects.com/en/stable/deploying/gunicorn/), [Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/).
  Tra cứu ranh giới development/production, nền tảng hỗ trợ và mô hình worker/luồng của các ứng viên WSGI.
- [Django 5.2: triển khai ASGI](https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/) và [hỗ trợ bất đồng bộ](https://docs.djangoproject.com/en/5.2/topics/async/).
  Tra cứu điểm vào ASGI và các điều kiện tương thích middleware, mã đồng bộ trong chuỗi bất đồng bộ.
- [Uvicorn: lifespan](https://uvicorn.dev/concepts/lifespan/), [giao diện ứng dụng](https://uvicorn.dev/settings/#application-interface), [hành vi server](https://uvicorn.dev/server-behavior/).
  Tra cứu lifespan độc lập theo worker, lựa chọn giao diện và giới hạn của cơ chế dừng có kiểm soát.

Các liên kết `stable` và tài liệu không cố định phiên bản có thể thay đổi theo thời gian. Khi chuyển từ bài học sang một kế hoạch được phép triển khai, phải ghi chính xác phiên bản đã chọn và kiểm tra lại tài liệu tương ứng; không coi các nhãn ví dụ tổng hợp là hồ sơ môi trường đã được xác nhận.
