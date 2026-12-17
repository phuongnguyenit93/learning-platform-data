# Ghi quyết định kiến trúc về ranh giới thư viện miền, lớp ứng dụng, adapter và dữ liệu

> **Trọng tâm bài học:** Ghi một ADR có thể đối chiếu được về quyền sở hữu quy tắc, hợp đồng có kiểu dữ liệu và chiều phụ thuộc giữa miền, ứng dụng, adapter và persistence. **Nguyên tắc cốt lõi:** Miền giữ bất biến nghiệp vụ, ứng dụng điều phối quyền và giao dịch, còn adapter hiện thực công nghệ qua hợp đồng hướng vào trong; tên thư mục không thay thế được các cam kết này.

## Mục tiêu học tập

- Phân loại trách nhiệm của miền, lớp ứng dụng, adapter đầu vào, persistence và điểm lắp ghép trong ca `CompleteTask`.
- Vẽ chiều phụ thuộc mã nguồn và phân biệt nó với chiều gọi qua port khi xử lý một lệnh.
- Đặc tả đầu vào, kết quả và lỗi có kiểu dữ liệu mà không để request, ORM row hay session lọt qua ranh giới.
- Đối chiếu trên giấy các nhánh thành công, gọi lặp, xung đột revision và commit chưa rõ kết quả với hợp đồng giao dịch.
- Soạn ADR ghi rõ phương án được chọn, phương án bị loại, chi phí và điều kiện xem lại quyết định.

Một đồ án Python thường bắt đầu bằng một hàm xử lý: nhận đầu vào, kiểm tra quyền, sửa đối tượng, lưu cơ sở dữ liệu rồi trả kết quả. Khi có thêm công cụ dòng lệnh, API và tác vụ nền, hàm ấy rất dễ kéo theo đối tượng request, session ORM và quy tắc nghiệp vụ vào cùng một chỗ. Đổi framework lúc này không khó bằng việc tìm xem quy tắc nào thực sự phải được giữ nguyên.

Bài này hướng dẫn ghi **Architecture Decision Record, viết tắt ADR**, cho một quyết định cụ thể: đặt ranh giới giữa thư viện miền có kiểu dữ liệu rõ ràng, lớp ứng dụng, các adapter và cơ chế lưu trữ. Sản phẩm của bài là một bản quyết định có lý do, hợp đồng và hệ quả có thể đối chiếu, không phải mã triển khai.

Toàn bộ nền tảng quản lý công việc, định danh, thời điểm và tình huống dưới đây đều là **dữ liệu tổng hợp của một hệ thống hư cấu do nhóm đồ án sở hữu**. Các sơ đồ là mô hình tĩnh. Bài không yêu cầu tạo ứng dụng, chạy mã, chạy bộ kiểm thử, gọi mạng, mở máy chủ hay truy cập tài nguyên thật. Tên Python, SQLAlchemy và PostgreSQL được dùng để xác định ý nghĩa kỹ thuật của các lựa chọn, không hàm ý đã có một triển khai đang hoạt động.

## 1. ADR phải giữ lại điều gì?

Sơ đồ thư mục nói rằng có bốn khu vực. ADR phải nói được **vì sao** có chúng, khu vực nào được phụ thuộc khu vực nào và một thay đổi nghiệp vụ sẽ đi qua đâu.

Ví dụ, câu “áp dụng kiến trúc sạch để dễ bảo trì” chưa tạo ra một quyết định có thể thực thi. Người đọc vẫn không biết:

- Đối tượng miền có được mang session ORM không?
- Ai kết thúc giao dịch khi một ca sử dụng cập nhật nhiều bản ghi?
- API và CLI có dùng chung quy tắc kiểm tra quyền không?
- Cơ sở dữ liệu từ chối một cập nhật đồng thời thì lớp nào giải thích lỗi đó?
- Thư viện miền có cần được phát hành thành gói độc lập ngay không?

ADR tốt đưa ra câu trả lời có phạm vi, đồng thời ghi cả chi phí của câu trả lời ấy. Mẫu ADR do Michael Nygard đề xuất tập trung vào bối cảnh, quyết định, trạng thái và hệ quả; quyết định cũ được giữ lại khi bị thay thế để không làm mất lý do lịch sử. Trong bài này, các phần phân tích dài là tài liệu học; bản ADR mẫu ở phía sau là bản ghi cô đọng hơn. [Nguồn gốc mẫu ADR](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions).

Một ADR không thay thế toàn bộ tài liệu thiết kế. Quyết định ranh giới ở đây không cần quyết định đồng thời nhà cung cấp đám mây, máy chủ WSGI/ASGI, công cụ đóng gói và hệ thống hàng đợi. Những lựa chọn đó có thể cần ADR khác khi có yêu cầu thật sự.

## 2. Tình huống đồ án: nền tảng công việc Mộc

Mộc là tên hư cấu của một ứng dụng quản lý công việc trong từng không gian làm việc. Nhóm muốn dùng cùng một nghiệp vụ từ API, CLI và, nếu sau này cần, một tác vụ nền nội bộ. Chọn một **ứng dụng nguyên khối có mô-đun**: các ranh giới là ranh giới phụ thuộc trong cùng sản phẩm, chưa phải các dịch vụ triển khai độc lập.

### 2.1. Dữ kiện đủ để ra quyết định

| Thành phần | Giả định học tập |
| --- | --- |
| Không gian làm việc | `W-DEMO`; mọi truy cập công việc phải nằm trong phạm vi một không gian |
| Người thao tác | `U-3`, đang có vai trò biên tập trong `W-DEMO` |
| Công việc | `T-17`, tiêu đề “Soạn hướng dẫn”, trạng thái `OPEN`, revision lưu trữ bằng `4` |
| Ca sử dụng | Hoàn thành công việc: `CompleteTask` |
| Đầu vào nghiệp vụ | Không gian, công việc, revision mong đợi và khóa chống xử lý lặp |
| Đầu vào tin cậy bổ sung | Danh tính đã được adapter xác thực; không lấy danh tính từ trường tự khai trong nội dung yêu cầu |
| Thời điểm minh họa | `2030-04-10T09:00:00Z`, do nguồn thời gian được truyền vào cung cấp |
| Tác dụng bền vững | Thay đổi công việc và lưu biên nhận xử lý lặp trong cùng một giao dịch |
| Ngoài phạm vi | Gửi thư, phát thông điệp ra broker, tự chạy công việc hoặc tích hợp dịch vụ bên ngoài |

Các mã `W-DEMO`, `U-3`, `T-17` chỉ là ký hiệu để đọc tài liệu, không phải tài khoản, endpoint hay thông tin xác thực.

### 2.2. Quy tắc nghiệp vụ và quy tắc điều phối không giống nhau

Miền công việc có các bất biến sau:

1. Trạng thái thuộc tập `OPEN`, `DONE`.
2. Chỉ công việc `OPEN` được chuyển sang `DONE` bằng thao tác hoàn thành.
3. Công việc `DONE` phải có người hoàn thành và thời điểm hoàn thành. Công việc `OPEN` không có hai giá trị này.
4. Tiêu đề sau khi bỏ khoảng trắng ở hai đầu có từ 1 đến 120 mã điểm Unicode. Đây là quy ước của ví dụ, không phải giới hạn số ký tự nhìn thấy trên màn hình.

Quy tắc điều phối ở lớp ứng dụng lại là:

- Người thao tác phải có quyền biên tập trong đúng không gian làm việc.
- Một khóa xử lý lặp dùng lại với cùng nội dung phải nhận lại kết quả đã ghi nhận, không thực hiện thêm một lần hoàn thành.
- Khóa ấy dùng với nội dung khác phải bị từ chối.
- Revision người gọi mong đợi phải còn phù hợp khi ghi bền vững.
- Chỉ báo thành công sau khi giao dịch ghi đã được xác nhận hoàn tất.

Không nên biến tất cả các câu trên thành phương thức của một thực thể `Task`. `Task` biết thế nào là hoàn thành hợp lệ, nhưng không biết người dùng đã đăng nhập bằng cách nào hay một khóa chống xử lý lặp được lưu ở bảng nào.

Việc gọi lại **cùng một lệnh đã có biên nhận** khác với gửi **một lệnh mới để hoàn thành một công việc đã `DONE`**. Trường hợp đầu nhận lại kết quả cũ ở lớp ứng dụng; trường hợp sau vi phạm quy tắc chuyển trạng thái của miền. ADR cần ghi rõ để hai adapter không tự suy ra hai cách ứng xử khác nhau.

## 3. Chia trách nhiệm theo lý do thay đổi

“Adapter” là phần chuyển đổi giữa hợp đồng của ứng dụng và một công nghệ bên ngoài. Vì vậy persistence, tức cơ chế lưu trữ, **là một nhóm adapter đầu ra**, không phải một lớp ngang hàng bắt buộc đứng bên dưới mọi lớp khác.

| Khu vực | Sở hữu | Không sở hữu |
| --- | --- | --- |
| Thư viện miền `task_domain` | Thực thể, kiểu giá trị, quy tắc chuyển trạng thái, lỗi nghiệp vụ | HTTP, CLI, ORM, session, cấu hình triển khai, đọc biến môi trường |
| Lớp ứng dụng `task_application` | Ca sử dụng, đầu vào/kết quả độc lập giao thức, chính sách quyền của ca sử dụng, port, ranh giới giao dịch | Mã HTTP, đối tượng request, câu truy vấn cụ thể, driver cơ sở dữ liệu |
| Adapter đầu vào | Giải mã đầu vào, xác thực danh tính theo kênh, gọi ca sử dụng, trình bày kết quả/lỗi | Tự quyết định chuyển trạng thái hoặc tự ghi bảng công việc |
| Adapter persistence | Ánh xạ dữ liệu, truy vấn theo phạm vi, kiểm soát revision nguyên tử, ràng buộc, hiện thực giao dịch | Quyết định ai được phép hoàn thành hoặc định dạng phản hồi API |
| Điểm lắp ghép `task_bootstrap` | Chọn và nối hiện thực, cấu hình, vòng đời tài nguyên | Quy tắc nghiệp vụ của công việc |

Các tên trên biểu thị khu vực logic, không phải yêu cầu tạo năm distribution Python. Trong ví dụ, nhóm giữ chúng trong cùng một kho mã và một đơn vị phát hành ứng dụng. Chỉ tách thư viện thành distribution độc lập khi có người dùng thư viện thực sự và chấp nhận chi phí tương thích, phiên bản, phát hành.

### 3.1. Thư viện miền: dùng được mà không cần biết hạ tầng

Một người đọc API miền phải có thể giải thích thao tác hoàn thành chỉ từ `Task`, `ActorId`, thời điểm và các quy tắc đã nêu. Không cần một request giả, một session rỗng hay một hàng đợi “chưa kết nối”.

Để đạt ranh giới đó:

- Miền nhận giá trị thời gian đã được chuẩn bị thay vì tự đọc đồng hồ hệ thống trong quy tắc chuyển trạng thái.
- Miền không tự tìm người dùng hiện tại trong biến toàn cục hoặc ngữ cảnh request.
- Miền không mở tệp, kết nối cơ sở dữ liệu hoặc phát hiện cấu hình lúc import.
- Thuộc tính của thực thể không được âm thầm tải thêm quan hệ từ ORM.
- Lỗi như `AlreadyCompleted` mô tả sự kiện nghiệp vụ, không phải một `HTTPException`.

“Không biết hạ tầng” không đồng nghĩa “không được dùng thư viện chuẩn Python”. Vấn đề là giữ lõi không phụ thuộc chi tiết thay đổi theo môi trường và không chứa tác dụng ngoài ý muốn. Một hàm tính toán thuần từ giá trị đầu vào khác bản chất với việc tự mở một kết nối ngay khi đọc thuộc tính.

### 3.2. Lớp ứng dụng: điều phối một ý định hoàn chỉnh

Ca sử dụng `CompleteTask` là nơi câu “người này hoàn thành công việc kia” trở thành một quy trình có quyền hạn và kết quả bền vững. Nó không chỉ chuyển tiếp từ controller đến repository.

Lớp ứng dụng quyết định thứ tự kiểm tra quyền, đọc biên nhận, nạp công việc, gọi miền, yêu cầu lưu và hoàn tất giao dịch. Nó chỉ gọi các **port**, tức hợp đồng năng lực mà nó cần. Hiện thực SQLAlchemy, bộ nhớ hay tệp không được xuất hiện trong chữ ký công khai của ca sử dụng.

Việc xác thực danh tính và việc cho phép một hành động là hai việc khác nhau. Adapter API có thể nhận danh tính từ cơ chế xác thực của API; CLI có cơ chế riêng. Cả hai vẫn phải đi qua chính sách quyền của cùng ca sử dụng. Thông tin `actor_id` trong nội dung người gọi gửi lên không tự trở thành một danh tính đáng tin cậy.

### 3.3. Adapter: dịch có chủ đích, không phải đường tắt

Adapter đầu vào biến dữ liệu kênh thành lệnh có cấu trúc. Nó có thể phát hiện một revision không phải số nguyên trước khi gọi ca sử dụng. Nhưng việc `T-17` có đang `OPEN` không phải kiến thức riêng của API.

Adapter persistence biến hàng dữ liệu thành đối tượng miền hợp lệ, và biến yêu cầu lưu của ứng dụng thành thao tác cơ sở dữ liệu. Nó được biết cả hợp đồng bên trong lẫn công nghệ bên ngoài. Nếu dữ liệu lưu trữ không thể tái dựng thành một công việc hợp lệ, adapter phải báo lỗi dữ liệu/hệ thống để điều tra, không âm thầm tạo một thực thể bị hỏng hoặc coi như không tìm thấy.

## 4. Phân biệt chiều phụ thuộc với chiều gọi lúc chạy

Sơ đồ sau mô tả **chiều phụ thuộc mã nguồn**. Mũi tên có nghĩa là “được phép phụ thuộc vào hợp đồng của”, không phải “gói dữ liệu đi theo hướng này”.

```text
adapter API / CLI / worker ----> task_application ----> task_domain
adapter persistence ----------> task_application
adapter persistence ----------> task_domain  (để ánh xạ)
task_bootstrap ---------------> các khu vực cần lắp ghép

Không có: task_domain -------> task_application / adapter
Không có: task_application --> adapter persistence cụ thể
```

Sơ đồ Mermaid diễn đạt lại cùng quy tắc để dễ rà soát các cạnh phụ thuộc. Hai đường vào được tách riêng nhằm cho thấy chúng dùng chung hợp đồng ứng dụng; sơ đồ không biểu diễn thứ tự gọi hoặc kết nối đến một tài nguyên thật.

```mermaid
flowchart LR
    API["Adapter API"] --> APP["task_application: ca sử dụng và port"]
    CLI["Adapter CLI"] --> APP
    APP --> DOMAIN["task_domain: kiểu và bất biến"]
    PERSIST["Adapter persistence"] --> APP
    PERSIST --> DOMAIN
    BOOT["task_bootstrap: điểm lắp ghép"] --> API
    BOOT --> CLI
    BOOT --> APP
    BOOT --> PERSIST
```

Lúc chạy, ca sử dụng vẫn gọi một đối tượng repository do adapter persistence cung cấp. Điều đó không đảo ngược quy tắc trên: ca sử dụng biết **hợp đồng repository**, không biết lớp cụ thể. Điểm lắp ghép lựa chọn đối tượng và truyền nó vào.

Ví dụ về hai luồng khác nhau:

| Câu hỏi | Luồng khái niệm |
| --- | --- |
| Ai gọi ai khi xử lý lệnh? | Adapter đầu vào → ca sử dụng → port repository → adapter persistence → cơ sở dữ liệu |
| Ai được import hợp đồng của ai? | Adapter persistence → port do lớp ứng dụng định nghĩa; lớp ứng dụng → miền |

Đặt mọi interface vào một thư mục tên `common` không tự tạo được sự đảo chiều phụ thuộc. Trong quyết định này, **bên cần năng lực sở hữu hợp đồng năng lực**. Lớp ứng dụng cần lưu cả công việc lẫn biên nhận trong một giao dịch, nên nó sở hữu hợp đồng Unit of Work. Miền không cần biết biên nhận là gì, nên hợp đồng ấy không đặt trong thư viện miền.

Đây là một lựa chọn cho bài toán đã nêu, không phải quy tắc rằng repository luôn phải ở lớp ứng dụng. Một thiết kế khác có thể đặt hợp đồng repository ở miền nếu miền thực sự cần trừu tượng đó. ADR phải giải thích người sở hữu dựa trên nhu cầu, không chỉ theo tên mẫu kiến trúc.

## 5. Hợp đồng có kiểu dữ liệu, nhưng không mang công nghệ ra ngoài

### 5.1. Kiểu dữ liệu nên nói được ý nghĩa

| Khái niệm | Ý nghĩa hợp đồng | Điều cần tránh |
| --- | --- | --- |
| `WorkspaceId`, `TaskId`, `ActorId` | Các loại định danh khác nhau, dù biểu diễn truyền tải có thể đều là chuỗi | Dùng một chuỗi bất kỳ thay được cho cả ba mà không có ý nghĩa rõ ràng |
| `CompleteTaskCommand` | Không gian, công việc, revision mong đợi, khóa xử lý lặp | Chứa request, session hoặc một từ điển tùy ý không có schema |
| `Principal` | Danh tính đã được adapter xác thực, truyền riêng với nội dung lệnh | Tin `actor_id` tự khai của người gọi |
| `Task` | Trạng thái và hành vi của công việc hợp lệ | Làm vỏ bọc cho một ORM row còn lazy loading |
| `TaskSnapshot` | Công việc cùng revision tại lần đọc | Đưa revision kiểm soát lưu trữ thành lý do miền được/không được hoàn thành |
| `CompletedTaskResult` | Dữ liệu kết quả độc lập HTTP/CLI, không cần session để đọc | Trả ORM row rồi mong bên nhận tự serialize |

Trong ví dụ này, revision là thông tin kiểm soát đồng thời thuộc hợp đồng ứng dụng/persistence, không phải số lần chuyển trạng thái nghiệp vụ mà miền phải hiểu. Một thiết kế event-sourcing có thể có cách dùng phiên bản khác; không tự áp cách hiểu đó vào thiết kế đang chọn.

Python có thể biểu đạt các ý nghĩa trên bằng lớp giá trị, annotation và các hợp đồng như `Protocol`. Annotation hỗ trợ công cụ kiểm tra kiểu, **không tự thực thi kiểm tra dữ liệu lúc chạy**; `NewType` tạo phân biệt cho kiểm tra tĩnh, không phải một bộ xác thực đầu vào. `Protocol` cho phép mô tả sự phù hợp cấu trúc của các đối tượng; ngay cả kiểm tra runtime được hỗ trợ cũng không chứng minh đầy đủ chữ ký và hành vi. Vì vậy ADR phải ghi cả ngữ nghĩa hợp đồng, không chỉ danh sách tên phương thức. [Tài liệu Python về typing](https://docs.python.org/3.12/library/typing.html).

Nếu về sau thư viện miền được phân phối như một gói có type hint nội tuyến, kế hoạch đóng gói phải đưa dấu `py.typed` vào đúng gói và bảo đảm nó nằm trong hiện vật phát hành; đây là vấn đề phân phối thông tin kiểu theo PEP 561. Trong bài chưa tạo hay phát hành gói nào. [PEP 561](https://peps.python.org/pep-0561/).

### 5.2. Đặc tả port bằng lời trước khi chọn hiện thực

| Port | Yêu cầu của lớp ứng dụng | Ý nghĩa thất bại |
| --- | --- | --- |
| Nguồn thời gian | Cung cấp một thời điểm có múi giờ, dùng nhất quán cho lần xử lý mới | Không lấy giờ máy một cách rải rác ở nhiều lớp |
| Đọc quyền | Xác định quyền của một actor trong một workspace trong ngữ cảnh giao dịch đã chọn | Không có quyền không được biến thành một nhánh cho phép mặc định |
| Repository công việc | Nạp theo cặp workspace/task; lưu với revision kỳ vọng | Không tìm thấy khác với xung đột revision; lưu không tự commit |
| Kho biên nhận | Tìm và ghi kết quả theo phạm vi khóa xử lý lặp | Cùng khóa khác nội dung khác với lỗi lưu trữ tạm thời |
| Unit of Work | Cung cấp các repository cùng một giao dịch; hỗ trợ hoàn tất hoặc hủy và giải phóng tài nguyên | Khi chưa xác nhận hoàn tất thì không được báo thành công |

Các port trong quyết định mẫu có ngữ nghĩa đồng bộ. Đây là lựa chọn hợp đồng, không phải khẳng định mọi driver hoặc máy chủ Python đều đồng bộ. Khi nối một đường vào ASGI bất đồng bộ với persistence có I/O chặn, nhóm phải chọn cách thực thi phù hợp để không chặn event loop. Nếu dùng vùng thực thi đồng bộ riêng, toàn bộ ca sử dụng và vòng đời session phải ở vùng đó; không chuyền session đang sống qua các tác vụ đồng thời. Chuyển hợp đồng persistence sang bất đồng bộ là thay đổi cần được xem xét riêng, không thêm `async` tùy tiện vào lõi miền.

### 5.3. Ba lần kiểm tra, ba mục đích

1. **Biên truyền tải:** dữ liệu có đọc được không, trường nào bị thiếu, revision có phải số nguyên không? Adapter chịu trách nhiệm giải mã.
2. **Bất biến nghiệp vụ:** công việc có thể hoàn thành trong trạng thái hiện tại không? Miền chịu trách nhiệm, bất kể lời gọi đến từ đâu.
3. **Tính toàn vẹn bền vững:** hai giao dịch có cùng thay đổi một phiên bản hoặc cùng ghi một khóa không? Persistence và ràng buộc cơ sở dữ liệu chịu trách nhiệm.

Đây không phải ba bản sao của cùng một validation. Chỉ kiểm tra ở API sẽ bỏ sót CLI. Chỉ kiểm tra trong miền không loại bỏ tranh chấp giữa hai tiến trình. Chỉ có ràng buộc SQL thì API miền vẫn có thể tạo ra đối tượng vô nghĩa trước khi lưu.

## 6. Ranh giới dữ liệu và giao dịch

### 6.1. Mô hình lưu trữ không phải API công khai của miền

Bảng sau là thiết kế logic để đọc, không phải DDL hay lệnh tạo cơ sở dữ liệu.

| Nhóm bản ghi | Dữ liệu quan trọng | Ràng buộc dự kiến |
| --- | --- | --- |
| Công việc | Workspace, task, tiêu đề, trạng thái, người/thời điểm hoàn thành, revision | Định danh công việc theo workspace; revision không âm; trạng thái và các trường hoàn thành nhất quán |
| Thành viên | Workspace, actor, vai trò | Một bản ghi tư cách thành viên theo cặp workspace/actor |
| Biên nhận | Workspace, actor, tên thao tác, khóa, dấu nội dung chuẩn hóa, kết quả ứng dụng | Duy nhất trên toàn bộ phạm vi khóa, không chỉ riêng chuỗi khóa |

Với biên nhận của một công việc, quan hệ tham chiếu cũng phải giữ workspace phù hợp. Không được kết hợp workspace từ yêu cầu với task thuộc một workspace khác. Truy vấn nạp công việc phải dùng cả hai định danh, kể cả khi một hệ thống khác đang coi task ID là duy nhất toàn cục.

Các ràng buộc cơ sở dữ liệu là lớp bảo vệ có ý nghĩa ngay cả khi một đường ghi khác xuất hiện. Chúng không thay thế việc kiểm tra quyền hay đầy đủ bất biến miền. Ví dụ, unique bảo vệ sự duy nhất; foreign key bảo vệ quan hệ tham chiếu; một check constraint phù hợp có thể bảo vệ quan hệ giữa trạng thái và các trường hoàn thành trong cùng hàng. Những cơ chế này có phạm vi riêng, không tự chứng minh mọi quy tắc liên hàng. [Tài liệu PostgreSQL về constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

Đọc trước xem khóa đã tồn tại hay chưa là hữu ích, nhưng hai giao dịch vẫn có thể cùng đọc thấy “chưa có”. Quyết định phải bao gồm ràng buộc duy nhất lúc ghi và cách diễn giải va chạm đã biết. Không nên viết “đã kiểm tra ở ứng dụng nên không thể trùng”.

### 6.2. Chọn ánh xạ tường minh giữa miền và lưu trữ

Quyết định mẫu chọn mô hình miền tách khỏi ORM. Adapter dựng `Task` từ bản ghi và ánh xạ thay đổi hợp lệ trở lại dữ liệu lưu trữ. Lý do là thư viện miền cần được dùng từ nhiều đường vào mà không kéo theo session và cơ chế tải dữ liệu.

Đổi lại, nhóm phải duy trì ánh xạ hai chiều và quy tắc tái dựng. Khi bổ sung một trạng thái miền, không chỉ sửa enum hoặc annotation; còn phải xem schema, dữ liệu cũ, ánh xạ và tương thích người gọi.

Một mô hình ORM có hành vi miền không tự động là thiết kế sai. Nó có thể giảm nhiều đoạn ánh xạ cho ứng dụng CRUD nhỏ. Nhưng đó không phải lựa chọn của tình huống này, vì mục tiêu tách thư viện có hợp đồng riêng được ưu tiên hơn sự tiện lợi của một mô hình dùng chung.

### 6.3. Ai ra quyết định giao dịch, ai thực hiện?

**Lớp ứng dụng sở hữu ranh giới logic; adapter Unit of Work sở hữu cơ chế kỹ thuật.** Ca sử dụng yêu cầu một giao dịch bao trùm việc lưu công việc và biên nhận. Adapter hiện thực việc mở, commit, rollback và đóng tài nguyên bằng công nghệ đã chọn.

Repository không được tự commit sau từng lần lưu. Nếu lưu công việc đã commit nhưng ghi biên nhận thất bại, người gọi không biết lệnh đã được thực hiện hay chưa. Một transaction dùng chung giải quyết đúng phạm vi hai bản ghi trong cùng cơ sở dữ liệu ở ví dụ này.

Nếu dùng SQLAlchemy, session và transaction cần có vòng đời được đóng khung; thao tác flush không đồng nghĩa commit. Tài liệu cũng nêu mô hình một `Session` cho mỗi thread, một `AsyncSession` cho mỗi tác vụ khi dùng đồng thời. ADR ở đây không đưa session vào biến toàn cục hay chia sẻ nó giữa các lời gọi đồng thời. [SQLAlchemy Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).

Lần xử lý chỉ đọc lại biên nhận vẫn phải kết thúc ngữ cảnh đọc và giải phóng tài nguyên. Nó không được tăng revision hoặc ghi một lần hoàn thành mới. Kết quả rời ca sử dụng là dữ liệu độc lập session, không phải một đối tượng cần lazy loading sau khi giao dịch đã kết thúc.

### 6.4. Lưu với revision phải là điều kiện nguyên tử

Giả sử A và B cùng đọc revision `4`. Việc A ghi thành `5` không ngăn B ghi đè nếu B chỉ kiểm tra revision trong bộ nhớ.

Hợp đồng persistence yêu cầu: cập nhật công việc **chỉ khi revision hiện lưu vẫn bằng revision mong đợi**, rồi tăng revision trong cùng thao tác có điều kiện. Nếu không có bản ghi nào được cập nhật do không còn khớp, adapter báo xung đột cho ứng dụng; không biến nó thành thành công. Cách biểu đạt cụ thể phụ thuộc công nghệ được chọn, nhưng điều kiện và kết quả là phần bắt buộc của hợp đồng.

Một kiểm tra sớm ở ứng dụng giúp tạo lỗi dễ hiểu, song thao tác có điều kiện lúc ghi mới bảo vệ cửa sổ tranh chấp. Giao dịch đơn thuần không mặc nhiên loại bỏ mọi lost update; không được suy ra điều đó khi chưa chỉ rõ cơ chế đồng thời và mức cô lập.

## 7. Đi qua một ca sử dụng trên giấy

Lệnh tổng hợp đầu tiên mang khóa `K-01`, task `T-17`, workspace `W-DEMO`, revision kỳ vọng `4`. `U-3` là danh tính từ adapter. Chưa có biên nhận cho phạm vi khóa này.

### 7.1. Đường thành công

| Bước | Chủ thể | Quyết định hoặc dữ liệu đi qua |
| --- | --- | --- |
| 1 | Adapter đầu vào | Giải mã trường, xác thực danh tính, tạo lệnh và principal; không mở đường ghi tắt |
| 2 | Ca sử dụng / Unit of Work | Bắt đầu ngữ cảnh giao dịch; kiểm tra quyền của `U-3` trong `W-DEMO` |
| 3 | Ca sử dụng / kho biên nhận | Tìm theo workspace, actor, thao tác và `K-01`; chưa có kết quả cũ |
| 4 | Repository công việc | Nạp `T-17` trong `W-DEMO`, trả công việc `OPEN` cùng revision `4` |
| 5 | Ca sử dụng / miền | Kiểm tra revision quan sát được; nhận thời điểm mẫu; yêu cầu miền hoàn thành với `U-3` |
| 6 | Miền | Chuyển sang `DONE`, ghi người và thời điểm hoàn thành; không truy cập persistence |
| 7 | Adapter persistence | Lưu có điều kiện revision `4` → `5`; ghi biên nhận với kết quả ứng dụng trong cùng giao dịch |
| 8 | Unit of Work | Xác nhận commit; nếu thất bại thì không báo hoàn tất như đã thành công |
| 9 | Ca sử dụng / adapter đầu vào | Trả kết quả độc lập session; adapter trình bày theo API hoặc CLI |

Trạng thái dự kiến sau lần xử lý thành công trên giấy:

| Thuộc tính | Giá trị dự kiến |
| --- | --- |
| Task | `T-17` thuộc `W-DEMO` |
| Trạng thái | `DONE` |
| Người hoàn thành | `U-3` |
| Thời điểm hoàn thành | `2030-04-10T09:00:00Z` |
| Revision | `5` |
| Biên nhận | Một bản ghi cho phạm vi khóa `W-DEMO` / `U-3` / `CompleteTask` / `K-01` |

Đây là kết quả suy luận từ thiết kế, **không phải log quan sát được từ một ứng dụng đã chạy**.

### 7.2. Xử lý lặp có phạm vi và có ngữ nghĩa

Biên nhận lưu **kết quả ứng dụng của lần thành công đầu tiên**, không nhất thiết lưu một phản hồi HTTP nguyên xi. Nhờ vậy CLI có thể diễn đạt lại cùng kết quả theo cách của CLI. Kết quả cũ là kết quả của lệnh cũ, không được gắn nhãn như một ảnh chụp “trạng thái mới nhất” nếu sau này công việc có thể tiếp tục thay đổi.

| Tình huống tổng hợp | Kết quả thiết kế |
| --- | --- |
| Gọi lại `K-01`, cùng nội dung, quyền vẫn hợp lệ | Trả kết quả đã lưu, vẫn revision `5`; không lấy giờ mới để ghi đè |
| Gọi lại `K-01`, nhưng chỉ sang task khác | Từ chối dùng lại khóa khác nội dung |
| Khóa mới `K-02`, yêu cầu revision `4` sau lần thành công | Xung đột revision; không ghi đè |
| Khóa mới `K-03`, revision `5`, vẫn yêu cầu hoàn thành task `DONE` | Miền báo đã hoàn thành; không coi là cùng lệnh `K-01` |
| Quyền của `U-3` đã bị thu hồi trước lần gọi lại | Từ chối theo quyền, không tiết lộ kết quả cũ chỉ vì biết khóa |

Dấu nội dung của biên nhận phải dựa trên các trường ngữ nghĩa đã chuẩn hóa của lệnh, gồm workspace, task và revision kỳ vọng trong ví dụ; không dựa đơn giản vào thứ tự byte của JSON. Nguồn thời gian do ứng dụng cấp khi xử lý mới không thuộc nội dung do người gọi dùng để nhận diện lại lệnh. Phạm vi khóa và cách chuẩn hóa phải được giữ nhất quán giữa mọi adapter.

Trong bài, chỉ lần ghi thành công được lưu thành biên nhận kết quả. Lỗi validation hay từ chối quyền không được ghi như một lần hoàn thành. Chính sách thời hạn giữ biên nhận cần được quyết định trước khi triển khai; nếu xóa biên nhận thì không được hứa chống lặp vô thời hạn.

### 7.3. Hai lệnh đến cùng lúc

Hai nhánh tĩnh có thể diễn ra:

- **Khác khóa, cùng revision:** một nhánh ghi được revision mới; nhánh kia thất bại ở cập nhật có điều kiện và rollback, không lưu biên nhận thành công.
- **Cùng phạm vi khóa, cùng nội dung:** cả hai có thể chưa thấy biên nhận. Ngoài kiểm tra revision, ràng buộc duy nhất của kho biên nhận là hàng rào bổ sung. Sau một xung đột đã nhận diện, nhánh thất bại phải rollback giao dịch cũ trước khi mở một lần đọc mới có giới hạn để tìm biên nhận của nhánh thắng. Nếu có và khớp nội dung thì trả kết quả đó; nếu chưa xác định được thì trả lỗi có thể thử lại, không tự bịa một kết quả thành công.

Không phải mọi lỗi toàn vẹn dữ liệu đều là “trùng khóa chống lặp”. Adapter chỉ dịch một vi phạm ràng buộc đã biết thành nghĩa tương ứng. Lỗi foreign key, dữ liệu hỏng hoặc kết nối mất phải được phân biệt. Nếu thao tác lưu đã báo xung đột revision nhưng biên nhận cùng khóa đã được giao dịch thắng ghi, đường phục hồi có thể nhận diện lần gọi lặp; không được bỏ qua việc đối chiếu nội dung và kiểm tra quyền.

Việc kiểm tra quyền trong ví dụ dựa trên trạng thái quan sát được trong giao dịch. Nếu cần bảo đảm rằng thu hồi quyền đồng thời luôn chặn cả giao dịch đang chạy, nhóm phải bổ sung yêu cầu nhất quán và cơ chế khóa/cô lập phù hợp. ADR này không tuyên bố đã giải quyết bảo đảm mạnh hơn đó.

### 7.4. Thất bại và nơi dịch lỗi

| Sự kiện | Nơi hiểu ý nghĩa | Hành vi bên ngoài dự kiến |
| --- | --- | --- |
| Revision không đọc được từ đầu vào | Adapter đầu vào | Lỗi dữ liệu đầu vào theo kênh |
| Không có quyền | Lớp ứng dụng | Từ chối; không gọi thao tác chuyển trạng thái |
| Không có task trong workspace được phép | Lớp ứng dụng | Không tìm thấy theo chính sách không làm lộ dữ liệu ngoài phạm vi |
| Task đã `DONE` với lệnh mới | Miền, được ca sử dụng diễn đạt lại | Lỗi nghiệp vụ có tên ổn định |
| Revision không khớp | Persistence → lỗi hợp đồng ứng dụng | Xung đột; không retry mù quáng với revision tự thay mới |
| Cơ sở dữ liệu không sẵn sàng trước commit | Persistence / Unit of Work | Thất bại kỹ thuật, không báo đã hoàn thành |
| Mất kết nối khi đang xác nhận commit | Unit of Work / ứng dụng | Có thể chưa biết kết quả; dùng lại cùng khóa để đối chiếu khi có thể |

HTTP có thể ánh xạ xung đột sang mã `409`, còn CLI có thể dùng một mã thoát và thông báo riêng. Đó là quyết định của adapter, không phải giá trị trả về bắt buộc của miền. Với lỗi kỹ thuật, không đưa câu truy vấn, tên ràng buộc nội bộ hoặc thông tin kết nối ra phản hồi công khai.

Mất phản hồi commit không chứng minh giao dịch đã rollback. Nếu cơ sở dữ liệu đã commit nhưng ứng dụng chưa nhận được xác nhận, người gọi cần một cách đối chiếu qua cùng khóa; không tự gửi một lệnh khác rồi tăng revision lần nữa. Đây là lý do biên nhận là một phần của giao dịch, chứ không phải một cache phụ được ghi sau thành công.

## 8. Không kéo thêm kiến trúc khi chưa có yêu cầu

### Đọc danh sách không nhất thiết phải qua mọi thực thể miền

Đường đọc danh sách công việc có thể dùng một port truy vấn trả projection theo nhu cầu màn hình. Không cần tái dựng toàn bộ thực thể chỉ để đếm số công việc. Tuy nhiên, projection phải có phạm vi workspace và quyền phù hợp, đồng thời không trả một ORM query hoặc iterator phụ thuộc session cho bên ngoài.

Sự tách biệt này chưa có nghĩa phải triển khai hai cơ sở dữ liệu hay hệ thống CQRS phân tán. Trong quyết định hiện tại, các đường ghi vẫn qua ca sử dụng và bất biến miền; đường đọc được tối ưu trong adapter bằng hợp đồng có dữ liệu rõ ràng.

### Thông báo sau hoàn thành là một quyết định khác

Nếu sau này có yêu cầu gửi thông báo, không chèn việc gọi dịch vụ thư vào phương thức hoàn thành của miền. Gửi trước commit có thể thông báo cho một thay đổi bị rollback; gửi trực tiếp sau commit có thể bỏ mất thông báo nếu tiến trình dừng ở giữa.

Một hướng cần đánh giá khi đó là ghi ý định thông báo vào outbox cùng giao dịch, rồi có tiến trình chuyển phát riêng với cơ chế chống lặp. Hướng này mang theo chi phí vận hành và bảo đảm giao nhận riêng. Bài hiện tại **chưa chọn hoặc triển khai outbox**, không tuyên bố có giao nhận đúng một lần, và không cần một broker để chứng minh ranh giới thư viện miền.

### Máy chủ web không làm chủ nghiệp vụ

WSGI/ASGI, framework web và công cụ dòng lệnh là các lựa chọn về đường vào và thực thi. Chúng có thể ảnh hưởng cách quản lý tài nguyên và đồng thời, nhưng không nên là nơi duy nhất chứa quy tắc chuyển `OPEN` sang `DONE`. Khi thay đường vào, vẫn phải bảo toàn cùng ca sử dụng, chính sách quyền và quy tắc lưu trữ.

## 9. Sản phẩm mẫu: bản ADR của đồ án

Bản sau là hiện vật tài liệu mẫu. Trạng thái “Đề xuất” nghĩa là chưa có sự phê duyệt của một nhóm triển khai thật. Không đọc nó như một thông báo rằng phần mềm đã được xây dựng hoặc kiểm chứng.

**Đầu vào để đọc trọn kịch bản:** Mộc có hai đường vào API/CLI; `U-3` được biên tập trong `W-DEMO`; `T-17` đang `OPEN`, revision `4`; lệnh `CompleteTask` dùng khóa mới `K-01` và thời điểm được cấp là `2030-04-10T09:00:00Z`. Sản phẩm đầu ra là toàn bộ ADR-003 dưới đây cùng các tiêu chí đối chiếu trên giấy ở cuối mục, không phải mã ứng dụng.

### ADR-003: Giữ miền công việc độc lập và điều phối persistence qua Unit of Work

**Trạng thái:** Đề xuất trong đồ án hư cấu Mộc.

**Phạm vi:** Ranh giới phụ thuộc của nghiệp vụ công việc, trước hết là `CompleteTask`. Không chọn framework, nhà cung cấp triển khai, broker hoặc tách dịch vụ.

#### Bối cảnh

Mộc cần dùng cùng quy tắc công việc từ API và CLI, có khả năng thêm worker. Nhóm muốn thay đường vào mà không viết lại chuyển trạng thái. Ứng dụng chạy như một sản phẩm nguyên khối có mô-đun, dùng một cơ sở dữ liệu giao dịch cho công việc, thành viên và biên nhận. Chưa có nhu cầu phát hành thư viện miền độc lập.

Hoàn thành công việc đòi hỏi quyền theo workspace, chuyển trạng thái hợp lệ, kiểm soát cập nhật đồng thời và trả lại kết quả ổn định khi gọi lặp. Sự tiện lợi của một mô hình ORM dùng khắp ứng dụng xung đột với mục tiêu không để thư viện miền phụ thuộc session và framework. Ánh xạ tách biệt tạo thêm công việc nhưng làm rõ hợp đồng.

#### Quyết định

Nhóm đề xuất giữ `task_domain` chỉ chứa mô hình có kiểu dữ liệu và quy tắc nghiệp vụ, không phụ thuộc lớp ứng dụng, framework hay persistence. Thời điểm và danh tính cần cho hành vi được truyền vào; miền không tự tìm chúng trong môi trường chạy.

`task_application` điều phối ca sử dụng, kiểm tra quyền theo workspace và sở hữu port cho truy xuất công việc, quyền, biên nhận, thời gian và Unit of Work. Đầu vào/kết quả là dữ liệu độc lập giao thức. Adapter API, CLI và worker chỉ chuyển đổi ở biên và gọi các ca sử dụng này; không ghi công việc trực tiếp.

Persistence là adapter đầu ra. Nó hiện thực các port, ánh xạ tường minh giữa bản ghi và miền, bảo vệ phạm vi workspace, thực hiện cập nhật có điều kiện revision và ràng buộc duy nhất của biên nhận. Repository không tự commit. Một Unit of Work bao trùm thay đổi công việc cùng biên nhận; lớp ứng dụng yêu cầu hoàn tất, adapter thực hiện và giải phóng tài nguyên. Chỉ trả thành công sau khi xác nhận commit; nếu kết quả commit chưa biết thì không khẳng định rollback.

Kiểm tra quyền diễn ra trước khi trả kết quả biên nhận. Khóa được phân phạm vi theo workspace, actor và thao tác. Cùng khóa, cùng nội dung trả kết quả cũ; cùng khóa khác nội dung bị từ chối. Revision đi cùng snapshot và yêu cầu lưu, không làm thay đổi ý nghĩa quy tắc hoàn thành trong miền.

Điểm lắp ghép là nơi duy nhất chọn adapter cụ thể. Hợp đồng persistence ban đầu là đồng bộ; không chia sẻ session giữa các lời gọi đồng thời. Một đường vào bất đồng bộ phải chọn mô hình thực thi tài nguyên phù hợp, không đẩy trách nhiệm này vào miền.

#### Các phương án đã cân nhắc

| Phương án | Điều thuận lợi | Lý do không chọn trong bối cảnh này |
| --- | --- | --- |
| Controller hoặc lệnh CLI làm tất cả | Ít lớp ban đầu | Các kênh dễ phân kỳ về quyền, bất biến và commit |
| Dùng ORM model làm miền và kết quả công khai | Giảm ánh xạ | Rò session, lazy loading và kiểu hạ tầng qua hợp đồng thư viện |
| Miền tách biệt, ứng dụng sở hữu port, adapter hiện thực | Hợp đồng rõ, dùng lại nghiệp vụ giữa các kênh | Được chọn dù có thêm ánh xạ và hợp đồng cần duy trì |
| Tách miền thành dịch vụ mạng riêng | Có thể triển khai độc lập | Chưa có nhu cầu đủ mạnh để chịu thêm lỗi mạng, giao thức và nhất quán phân tán |

#### Hệ quả và nghĩa vụ

Quy tắc miền có thể được xem xét độc lập kênh vào. Chi phí là duy trì kiểu dữ liệu, ánh xạ, lỗi hợp đồng và tài liệu ranh giới. Có thư mục riêng chưa đủ: mọi đường ghi phải đi qua ca sử dụng; kết quả không được phụ thuộc session; dữ liệu từ lưu trữ phải tái dựng thành miền hợp lệ.

Nhóm phải thiết kế thời hạn biên nhận trước triển khai và không hứa chống lặp ngoài thời hạn ấy. Mô hình quyền hiện tại dựa trên trạng thái giao dịch quan sát được, chưa có bảo đảm thu hồi quyền tức thời đối với giao dịch đang chạy. Không có gửi thông báo hay giao nhận đúng một lần trong phạm vi quyết định.

#### Cách đối chiếu thiết kế và điều kiện xem lại

Khi rà soát tài liệu, nhóm phải lần theo được một ca thành công, một ca lặp, một ca xung đột revision và một ca commit chưa rõ kết quả. Sơ đồ phụ thuộc không được có cạnh từ miền ra hạ tầng hoặc từ ứng dụng đến adapter cụ thể. Đầu vào/kết quả của ca sử dụng không được chứa đối tượng ORM hoặc framework.

Xem lại quyết định khi có người dùng thư viện độc lập, cần I/O bất đồng bộ xuyên suốt, cần bất biến trải nhiều kho dữ liệu, hoặc chi phí ánh xạ thực tế vượt lợi ích. Nếu thay đổi quyết định đáng kể, tạo ADR thay thế và liên kết với ADR này; không viết lại lịch sử như thể phương án mới luôn tồn tại.

### Phân tích ba lựa chọn then chốt của sản phẩm mẫu

| Lựa chọn | Vì sao phù hợp dữ kiện Mộc | Chi phí hoặc giới hạn phải chấp nhận |
| --- | --- | --- |
| Kiểu miền và kết quả tách ORM | API và CLI nhận cùng ý nghĩa nghiệp vụ, không cần session để đọc kết quả | Phải duy trì ánh xạ và kiểm tra dữ liệu lúc chạy; annotation không tự xác thực |
| Ứng dụng sở hữu port và ranh giới Unit of Work | Một ý định hoàn thành bao gồm quyền, công việc và biên nhận, vượt khỏi trách nhiệm của riêng `Task` | Hợp đồng phải mô tả lỗi và vòng đời rõ ràng; chỉ tách interface không đủ |
| Persistence bảo vệ revision và khóa biên nhận trong cùng giao dịch | Hai lần đọc cùng thấy revision `4` hoặc chưa có khóa vẫn không được tạo hai kết quả thành công độc lập | Phải xử lý va chạm đã nhận diện và kết quả commit chưa biết; không hứa giao nhận đúng một lần ở hệ thống bên ngoài |

### Tiêu chí đối chiếu đầu-cuối của ADR-003

Mỗi hàng là một ca độc lập, trừ hàng gọi lặp nêu rõ lấy kết quả từ ca thành công. Đây là tiêu chí thiết kế dạng Given–When–Then, không phải kết quả thực thi bộ kiểm thử.

| Given: dữ kiện | When: yêu cầu | Then: kết quả được ADR cam kết |
| --- | --- | --- |
| Đầu vào mẫu nêu trên, chưa có biên nhận | Hoàn thành bằng `K-01` | Sau xác nhận commit: `T-17` là `DONE`, người hoàn thành `U-3`, thời điểm mẫu, revision `5`; kết quả ứng dụng và biên nhận cùng tồn tại, không cần session để đọc kết quả |
| Ca trên đã thành công, quyền vẫn hợp lệ | Gửi lại cùng `K-01` và nội dung cũ | Trả kết quả đã ghi với revision `5`, không đổi thời điểm hoặc thực hiện thêm một lần hoàn thành |
| Biên nhận `K-01` đã tồn tại | Dùng cùng phạm vi khóa nhưng đổi task trong nội dung | Từ chối dùng lại khóa khác nội dung; không ghi công việc thứ hai |
| Lệnh mới kỳ vọng revision `4`, nhưng bản ghi đã ở revision `5` | Yêu cầu lưu sau một thay đổi cạnh tranh | Xung đột, không ghi đè hoặc lưu biên nhận thành công; không tự nâng revision kỳ vọng rồi thử lại |
| Task và biên nhận đang được commit nhưng mất xác nhận | Người gọi chưa nhận kết quả | Ghi nhận trạng thái kết quả chưa biết, không khẳng định rollback; đối chiếu bằng cùng khóa và nội dung khi có thể, sau kiểm tra quyền |

Hai nhánh cuối là phép đối chiếu ranh giới: miền không được tự giải quyết xung đột lưu trữ, và adapter đầu vào không được tự báo thành công khi Unit of Work chưa xác nhận. Nhờ vậy bản quyết định có cả đầu vào, hành trình trách nhiệm, đầu ra dự kiến và cách xử lý ngoại lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `Task` nhận request hoặc tự đọc người dùng hiện tại | Quy tắc gắn với một kênh vào; CLI khó dùng lại và danh tính có thể bị hiểu sai | Adapter tạo principal từ danh tính đã xác thực; ứng dụng kiểm tra quyền rồi truyền `ActorId` và thời điểm vào hành vi miền |
| Trả ORM row hoặc query từ `CompleteTask` | Kết quả còn cần session, có thể lazy load sau khi giao dịch đóng | Adapter ánh xạ bản ghi thành miền; ca sử dụng trả `CompletedTaskResult` là dữ liệu độc lập session |
| Repository commit task trước, rồi mới ghi biên nhận | Ranh giới giao dịch bị chia đôi; lỗi giữa hai lần ghi làm mất khả năng trả lại kết quả cũ | Repository chỉ lưu trong Unit of Work chung; ứng dụng yêu cầu commit một lần cho task và biên nhận |
| Chỉ so revision trong bộ nhớ rồi cập nhật không điều kiện | Hai lời gọi đều có thể vượt kiểm tra sớm và ghi đè lẫn nhau | Đưa revision kỳ vọng vào điều kiện ghi nguyên tử; không cập nhật được thì trả lỗi xung đột ổn định |
| Thấy biên nhận là trả ngay, không xét quyền và phạm vi | Khóa bị coi như quyền truy cập; có thể lộ kết quả sau thu hồi quyền hoặc nhầm workspace | Kiểm tra quyền trước; tra khóa theo workspace, actor, thao tác và khóa, rồi đối chiếu dấu nội dung chuẩn hóa |
| Chia thư mục riêng nhưng ứng dụng vẫn phụ thuộc adapter SQLAlchemy cụ thể | Hình thức che chiều phụ thuộc sai; thay persistence kéo theo sửa ca sử dụng | Để ứng dụng sở hữu port cần dùng; adapter hiện thực port; điểm lắp ghép chọn hiện thực cụ thể |
| Ghi “commit lỗi tức là rollback” vào ADR | Mất xác nhận không nói được cơ sở dữ liệu đã commit hay chưa; người gọi có thể gửi lệnh mới sai cách | Tách lỗi trước commit khỏi kết quả commit chưa biết; giữ cùng khóa/nội dung để đối chiếu, không bịa trạng thái thành công hay rollback |

## Bài thực hành

Tập ghi một quyết định có thể đối chiếu qua bốn bài độc lập, tăng từ phân loại đến đánh giá hệ quả, phân tích ngoại lệ và tổng hợp ADR. Mỗi bài chỉ dùng dữ kiện của chính đề và tình huống Mộc đã mô tả, không cần kết quả của bài trước.

Phần thực hành dưới đây chỉ dùng tài liệu và bảng dữ kiện tổng hợp. Không có yêu cầu chạy chương trình hoặc thao tác tài nguyên bên ngoài.

### Bài 1 (A): phân loại trách nhiệm

Đặt từng trách nhiệm sau vào khu vực phù hợp và giải thích bằng một câu:

1. Chuyển một chuỗi revision từ CLI thành số nguyên hoặc lỗi đầu vào.
2. Từ chối hoàn thành một công việc đã `DONE` bằng lệnh mới.
3. Kiểm tra quyền biên tập trong workspace trước khi tra kết quả cũ.
4. Dịch bản ghi persistence thành `Task` không có lazy loading.
5. Giữ thay đổi công việc và biên nhận trong cùng giao dịch.
6. Chọn hiện thực repository cụ thể khi ứng dụng khởi tạo.

### Bài 2 (B): bổ sung hệ quả thay vì thêm khẩu hiệu

Một bản nháp viết: “Tách thư viện miền để đổi cơ sở dữ liệu dễ dàng, không cần sửa gì khác.” Hãy sửa thành một đoạn có đủ:

- Lợi ích thực sự đạt được ở mức hợp đồng.
- Hai phần vẫn phải xem lại khi đổi cơ sở dữ liệu.
- Một chi phí thường trực do chọn ánh xạ tách biệt.

Không được dùng câu “không ảnh hưởng bất kỳ phần nào” nếu không nêu được bằng chứng và phạm vi.

### Bài 3 (C): tìm chỗ hỏng của giao dịch

Trong một thiết kế khác, repository tự commit công việc thành `DONE`, sau đó ca sử dụng mới ghi biên nhận. Giả sử bước ghi biên nhận thất bại và người gọi chưa nhận thành công.

1. Vì sao lần gọi lại cùng khóa không còn chắc chắn trả được kết quả cũ?
2. Đưa commit ra khỏi repository có đủ chưa, hay còn cần điều kiện gì?
3. Nếu mất kết nối ngay lúc commit thì có được khẳng định công việc vẫn `OPEN` không?

### Bài 4 (D): viết ADR rút gọn

Dựa trên cùng tình huống Mộc, viết một ADR tối đa khoảng hai trang cho lựa chọn **mô hình miền không phụ thuộc ORM**. Nêu bối cảnh, quyết định bằng câu rõ ràng, ít nhất hai phương án khác, hệ quả bất lợi và một điều kiện xem lại. Kèm sơ đồ chiều phụ thuộc và chỉ ra nơi sở hữu hợp đồng repository. Không đổi giả định thành microservices chỉ để làm sơ đồ phức tạp hơn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1 (A).** Lần lượt là adapter CLI; miền; lớp ứng dụng; adapter persistence; ranh giới do lớp ứng dụng quyết định với cơ chế Unit of Work ở adapter; điểm lắp ghép. Ở mục giao dịch cần nêu cả hai vai trò, vì đặt nhãn “ứng dụng” mà để repository tự commit vẫn không bảo toàn ranh giới.

**Bài 2 (B).** Một đoạn hợp lý là: “Miền không phụ thuộc API ORM nên thay công nghệ lưu trữ không buộc thay quy tắc chuyển trạng thái. Tuy nhiên nhóm vẫn phải viết lại hoặc điều chỉnh adapter, đối chiếu ngữ nghĩa giao dịch, ràng buộc, đồng thời và kế hoạch chuyển dữ liệu. Ánh xạ tách biệt khiến mỗi thay đổi mô hình cần được rà soát ở cả miền lẫn lưu trữ.” Không có bảo đảm mọi cơ sở dữ liệu đều thay thế cho nhau mà không đổi hợp đồng.

**Bài 3 (C).** Công việc có thể đã bền vững trong khi biên nhận chưa tồn tại; lần gọi lại không phân biệt chắc chắn một lần thành công bị mất phản hồi với một lệnh mới. Bỏ commit trong repository là cần nhưng chưa đủ: hai thao tác phải thật sự dùng chung transaction/Unit of Work và các đường lỗi phải hủy toàn bộ thay đổi chưa hoàn tất. Nếu commit chưa rõ kết quả, không được kết luận trạng thái cũ còn nguyên; phải giữ khả năng đối chiếu bằng khóa.

**Bài 4 (D).** Không có một cấu trúc thư mục duy nhất là đáp án. Một ADR đạt mục đích khi người đọc tìm được lựa chọn chính, lý do không chọn hai hướng khác, hợp đồng bị ràng buộc và tình huống khiến nhóm thay đổi quyết định. Việc vẽ mũi tên đúng nhưng trả ORM row ra khỏi ca sử dụng vẫn là ranh giới bị thủng.

Một bản rút gọn hợp lệ có trạng thái “Đề xuất”, bối cảnh API/CLI dùng chung nghiệp vụ, quyết định miền không phụ thuộc ORM và ứng dụng sở hữu repository port. Hai phương án khác là controller làm tất cả hoặc dùng ORM model xuyên suốt; chúng giảm lớp/ánh xạ nhưng không đáp ứng mục tiêu độc lập kênh và session. Hệ quả bất lợi là duy trì ánh xạ, schema và kiểu dữ liệu đồng bộ; điều kiện xem lại có thể là nhu cầu thư viện độc lập. Sơ đồ phải có các cạnh adapter đầu vào → ứng dụng → miền, persistence → ứng dụng và persistence → miền; điểm lắp ghép chọn adapter. Như vậy cả lý do lựa chọn lẫn nghĩa vụ sau lựa chọn đều có thể đối chiếu, thay vì chỉ có tên kiến trúc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao persistence được xem là adapter đầu ra, không phải một lớp mà miền bắt buộc phải phụ thuộc?
2. Một annotation `NewType` hoặc hợp đồng `Protocol` có tự bảo đảm dữ liệu đầu vào hợp lệ và mọi hành vi đúng lúc chạy không?
3. Tại sao xác thực ở API không thay thế được chính sách quyền của ca sử dụng dùng chung với CLI?
4. Điều gì phân biệt gọi lại cùng lệnh đã có biên nhận với lệnh mới yêu cầu hoàn thành task đã `DONE`?
5. Vì sao chỉ gọi flush không đủ để adapter đầu vào thông báo hoàn thành thành công?
6. Khi quyết định bị thay thế, vì sao nên giữ ADR cũ và ghi quan hệ thay thế thay vì sửa lịch sử thành lựa chọn mới?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Persistence chuyển giữa hợp đồng bên trong và công nghệ lưu trữ, nên phụ thuộc vào port của ứng dụng và kiểu miền để ánh xạ. Miền không cần biết chi tiết ấy để định nghĩa thế nào là một công việc hợp lệ.
2. Không. `NewType` chủ yếu phân biệt kiểu ở kiểm tra tĩnh; `Protocol` mô tả cấu trúc nhưng không chứng minh đầy đủ ngữ nghĩa hành vi. Vẫn cần giải mã, kiểm tra dữ liệu ở biên, bất biến miền và hợp đồng lỗi rõ ràng.
3. Xác thực trả lời người gọi là ai; quyền trả lời người đó được làm hành động này trong workspace này không. Đặt quyền trong ca sử dụng giúp các kênh thống nhất và tránh tin danh tính tự khai trong nội dung.
4. Gọi lại cùng khóa, cùng nội dung và quyền hợp lệ trả kết quả cũ tại lớp ứng dụng, không gọi chuyển trạng thái lần nữa. Lệnh mới không được hưởng biên nhận cũ và gặp quy tắc miền cấm hoàn thành lại task `DONE`.
5. Flush đưa thay đổi vào ngữ cảnh giao dịch nhưng chưa xác nhận chúng bền vững qua commit. Thông báo thành công quá sớm có thể sai nếu commit sau đó thất bại; nếu mất xác nhận thì kết quả vẫn có thể chưa biết.
6. ADR cũ giữ lại các giả định, đánh đổi và lý do phù hợp ở thời điểm quyết định. Quan hệ thay thế cho biết quyết định nào hiện áp dụng mà không xóa mất ngữ cảnh cần để đọc các thiết kế cũ.

</details>

## Checklist nghiệm thu

- [ ] ADR có trạng thái và phạm vi rõ, không mô tả đồ án hư cấu như hệ thống đã triển khai.
- [ ] Có bảng trách nhiệm phân biệt miền, ứng dụng, adapter đầu vào, persistence và điểm lắp ghép.
- [ ] Sơ đồ phụ thuộc không có cạnh miền → hạ tầng hoặc ứng dụng → adapter cụ thể; chú giải không nhầm với chiều gọi.
- [ ] Đầu vào, kết quả và lỗi ca sử dụng không chứa request, session, ORM row hay dữ liệu cần lazy loading.
- [ ] Quyền theo workspace được kiểm tra trước khi trả biên nhận; principal không lấy từ danh tính tự khai trong nội dung.
- [ ] Port repository nêu nạp theo workspace/task, revision kỳ vọng và lỗi xung đột; thao tác ghi có điều kiện nguyên tử.
- [ ] Task và biên nhận thuộc cùng Unit of Work; repository không tự commit và kết quả đọc cũng giải phóng tài nguyên.
- [ ] Phạm vi khóa, dấu nội dung và thời hạn giữ biên nhận được nêu là cam kết hoặc nghĩa vụ trước triển khai; không hứa chống lặp vô hạn.
- [ ] Có đối chiếu riêng cho cùng khóa khác nội dung, lệnh mới với task `DONE` và mất xác nhận commit, không bịa kết quả thành công.
- [ ] ADR ghi ít nhất hai phương án thay thế, một chi phí và điều kiện xem lại; phần thực hành chỉ yêu cầu sản phẩm tài liệu tĩnh.

## Kết luận

Quyết định kiến trúc hữu ích không dừng ở việc đặt tên lớp. Với đồ án Python này, thư viện miền giữ ý nghĩa công việc; lớp ứng dụng giữ ý định, quyền và ranh giới giao dịch; adapter dịch giữa hợp đồng và công nghệ; persistence giữ tính toàn vẹn bền vững trong phạm vi đã tuyên bố. Điểm lắp ghép nối các phần mà không đảo chiều phụ thuộc.

ADR cần ghi cả những gì thiết kế **không** bảo đảm. Khi một ca lỗi, một lần gọi lặp hoặc một cập nhật đồng thời xuất hiện, nhóm phải đọc được từ tài liệu ai quyết định, ai thực hiện và dữ liệu nào được phép đi qua ranh giới. Đó là giá trị lâu dài của bản quyết định, trước cả khi có dòng mã triển khai đầu tiên.

## Tài liệu tham khảo

1. [Michael Nygard — Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
   Nguồn gốc mẫu ADR; tra cứu cách ghi bối cảnh, quyết định, trạng thái, hệ quả và giữ lịch sử khi thay thế quyết định.
2. [Python 3.12 — typing](https://docs.python.org/3.12/library/typing.html)
   Tài liệu chính thức để đối chiếu ý nghĩa và giới hạn của annotation, `NewType`, `Protocol` trong hợp đồng thư viện có kiểu.
3. [PEP 561 — Distributing and Packaging Type Information](https://peps.python.org/pep-0561/)
   Đặc tả chính thức về phân phối thông tin kiểu và dấu `py.typed` khi cân nhắc phát hành thư viện miền độc lập.
4. [SQLAlchemy 2.0 — Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)
   Tài liệu chính thức để phân biệt flush/commit, vòng đời session và nguyên tắc session theo thread hoặc tác vụ đồng thời.
5. [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
   Tài liệu chính thức về unique, foreign key và check constraint để đối chiếu trách nhiệm bảo vệ tính toàn vẹn của persistence.
