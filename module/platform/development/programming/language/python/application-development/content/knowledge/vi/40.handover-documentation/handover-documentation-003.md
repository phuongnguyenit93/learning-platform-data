# Tài liệu CLI, ví dụ API và các tình huống lỗi thường gặp

> **Trọng tâm bài học:** Viết tài liệu CLI, cặp yêu cầu/phản hồi API và hướng xử lý lỗi thành một hợp đồng nhất quán, gắn với phiên bản ứng dụng Python. **Nguyên tắc cốt lõi:** Mỗi ví dụ phải nêu đầu vào, kết quả mong đợi và tác động dữ liệu; không suy ra thao tác chưa lưu chỉ vì không nhận được phản hồi.

## Mục tiêu học tập

- Viết một trang tham chiếu CLI có cú pháp, mặc định, thứ tự cấu hình, luồng xuất và mã thoát rõ ràng.
- Viết cặp yêu cầu/phản hồi API gồm cả dữ liệu hợp lệ và lỗi thông thường.
- Phân biệt quy ước riêng của ứng dụng với hành vi của thư viện hoặc tiêu chuẩn giao thức.
- Biến thông báo lỗi thành hướng dẫn có điều kiện, tránh những lời khuyên thử lại có thể tạo dữ liệu trùng.
- Bàn giao tài liệu gắn với phiên bản, không biến ví dụ minh họa thành bằng chứng đã kiểm thử.

## Bối cảnh và phạm vi tài liệu giao diện

Một ứng dụng Python có thể được dùng qua công cụ dòng lệnh, HTTP API hoặc cả hai. Người tiếp nhận không nên phải đọc mã nguồn để biết tham số nào bắt buộc, thao tác nào thay đổi dữ liệu, kết quả thành công có hình dạng gì và khi nào phải dừng thay vì thử lại.

Trong phạm vi **PYTHON_APPLICATION_DEVELOPMENT**, tài liệu giao diện nối phần xây dựng ứng dụng với phần phát hành và vận hành: gói cài đặt cung cấp lệnh nào, môi trường nào được hỗ trợ, ứng dụng nhận dữ liệu ra sao và lỗi được biểu diễn như thế nào. Tài liệu này không thay thế hướng dẫn triển khai WSGI/ASGI, di chuyển cơ sở dữ liệu hoặc xử lý sự cố hạ tầng. Nó dẫn người đọc tới đúng ranh giới trách nhiệm đó.

> **Phạm vi minh họa:** toàn bộ lệnh, thông điệp HTTP, cấu hình và đầu ra bên dưới là hợp đồng tĩnh cho ứng dụng giả lập do nhóm sở hữu. Chúng không mô tả một dịch vụ đang chạy. Không cài đặt gói, khởi động máy chủ, gửi yêu cầu mạng hoặc thực thi lệnh minh họa trong bài này. Các mã định danh đều là dữ liệu tổng hợp, không có tài khoản, khóa hay thông tin bí mật.

## 1. Chọn một hợp đồng xuyên suốt để ví dụ không mâu thuẫn

### 1.1. Bối cảnh ứng dụng Taskbook

Taskbook là ứng dụng ghi công việc mẫu. CLI thao tác với một kho JSON cục bộ; API mô tả một kho riêng của dịch vụ. Hai giao diện dùng cùng quy tắc dữ liệu nhưng **không được giả định cùng trỏ vào một cơ sở dữ liệu**.

| Thành phần | Quy ước của ví dụ |
| --- | --- |
| Bản phát hành ứng dụng | `1.2.0`, chỉ là phiên bản giả định của bài |
| Môi trường tham chiếu CLI | Python `3.12`, terminal theo cú pháp POSIX; chưa tuyên bố hỗ trợ môi trường khác |
| Lệnh được đóng gói | `taskbook` |
| Phiên bản HTTP API | Tiền tố đường dẫn `/v1`; độc lập với phiên bản gói `1.2.0` |
| Phạm vi API | Mô hình nội bộ cho môi trường phát triển biệt lập; không phải cấu hình để công khai lên Internet |
| Dữ liệu | Công việc gồm `id`, `title`, `done`; không chứa dữ liệu cá nhân |
| Tạo công việc | Đồng bộ: chỉ báo thành công sau khi lưu xong; giá trị ban đầu `done=false` |
| Ngoài phạm vi | Sửa, xóa, đăng nhập, phân quyền, tác vụ nền và triển khai máy chủ |

`id` là chuỗi không rỗng do kho cấp. Người dùng phải xem nó là giá trị opaque, nghĩa là không suy luận số thứ tự hoặc cấu trúc bên trong để tạo ID mới. Các giá trị `task-demo-001`, `task-demo-002` chỉ giúp ví dụ dễ đọc.

Quy tắc chung cho `title`:

1. Phải là chuỗi dài từ 1 đến 120 ký tự Unicode, tính **trước** khi chuẩn hóa.
2. Ứng dụng bỏ khoảng trắng ở đầu và cuối.
3. Sau bước bỏ khoảng trắng, tiêu đề phải còn nội dung.
4. Không cắt ngắn ngầm tiêu đề quá dài. Tiêu đề trùng nhau được phép, vì vậy không dùng tiêu đề để nhận biết một lần tạo đã được xử lý hay chưa.

Một công việc hợp lệ có dạng:

```json
{
  "id": "task-demo-001",
  "title": "Soạn tài liệu",
  "done": false
}
```

### 1.2. Trạng thái đầu vào của từng ví dụ

Mỗi tình huống bên dưới độc lập, không chạy nối tiếp. Điều này ngăn ví dụ thứ hai vô tình phụ thuộc vào dữ liệu do ví dụ thứ nhất tạo ra.

| Fixture tổng hợp | Nội dung giả định |
| --- | --- |
| `fixtures/empty.json` | Kho CLI rỗng, hợp lệ, có thể ghi |
| `fixtures/two-tasks.json` | Có hai công việc `task-demo-001` và `task-demo-002`, lần lượt có tiêu đề `Soạn tài liệu`, `Đọc hướng dẫn`; cả hai chưa hoàn thành |
| API: kho rỗng | Dùng riêng cho ví dụ POST thành công; bộ cấp ID của fixture trả `task-demo-001` |
| API: kho có một công việc | Có sẵn đối tượng JSON ở trên; dùng riêng cho GET thành công |
| API: kho thiếu ID | Không có `task-demo-999`; dùng riêng cho ví dụ 404 |

Đường dẫn fixture là tên minh họa, không phải tệp đi kèm đã được tạo. Phần đầu ra là **kết quả mong đợi theo hợp đồng**, không phải kết quả đã thu được từ thực thi.

### 1.3. Luồng đối chiếu bộ tài liệu

```mermaid
flowchart TD
    A["Chốt phiên bản và fixture tổng hợp"] --> B["Mô tả CLI, stdout, stderr và mã thoát"]
    A --> C["Mô tả API, schema và mã HTTP"]
    B --> D["Lập ví dụ thành công và lỗi độc lập"]
    C --> D
    D --> E["Đối chiếu hình dạng dữ liệu và tác động"]
    E --> F{"Các mô tả nhất quán?"}
    F -->|Chưa| G["Sửa tham chiếu và ví dụ liên quan"]
    G --> E
    F -->|Có| H["Ghi giới hạn bằng chứng và bàn giao"]
```

Hai nhánh CLI và API cùng dùng quy tắc dữ liệu nhưng không chia sẻ kho theo mặc định. Nút đối chiếu kiểm tra tính nhất quán của tài liệu tĩnh, không chứng nhận ứng dụng đã được chạy hay kiểm thử.

## 2. Viết tài liệu CLI từ thao tác người dùng đến hợp đồng tự động hóa

### 2.1. Chỉ rõ lệnh đến từ đâu

Bộ bàn giao phải nêu tên bản phân phối, phiên bản, nguồn artifact đã phê duyệt, môi trường Python và cách lệnh xuất hiện sau cài đặt. Không để người tiếp nhận đoán rằng tên thư mục mã nguồn cũng là tên lệnh.

Với dự án dùng metadata chuẩn trong `pyproject.toml`, bảng `[project.scripts]` khai báo tên lệnh và callable được gọi sau khi cài gói. Đây là cơ chế đóng gói, không phải nội dung riêng của Taskbook. [Python Packaging User Guide: Creating executable scripts](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#creating-executable-scripts).

Đoạn cấu hình **trích riêng phần ánh xạ**, không phải tệp `pyproject.toml` hoàn chỉnh:

```toml
[project.scripts]
taskbook = "taskbook.cli:main"
```

Tài liệu Taskbook cần diễn giải: lệnh `taskbook` là entry point của gói; `taskbook.cli:main` là đích import của wrapper, không phải tên để gõ thay cho lệnh. Ví dụ này không bảo đảm rằng gói hoặc lệnh đã được cài ở máy người đọc.

Nếu hỗ trợ thêm cách gọi bằng `python -m ...`, phải ghi rõ và kiểm chứng riêng cách gọi đó. Không suy ra khả năng này chỉ từ việc dự án có entry point.

### 2.2. Cú pháp và vị trí tùy chọn

Hợp đồng CLI của Taskbook:

```text
taskbook --help
taskbook --version
taskbook [--store PATH] tasks add TITLE [--format {text,json}]
taskbook [--store PATH] tasks list [--limit N] [--format {text,json}]
taskbook [--store PATH] tasks get ID [--format {text,json}]
```

Quy ước ký hiệu trong tài liệu:

- `[...]`: phần tùy chọn; không gõ dấu ngoặc vuông.
- `{text,json}`: chọn đúng một giá trị trong tập này; không gõ dấu ngoặc nhọn.
- `TITLE`, `PATH`, `ID`, `N`: chỗ thay bằng giá trị; không phải chuỗi cố định.
- `--store` là tùy chọn toàn cục và đặt **trước** `tasks`.
- `--format`, `--limit` thuộc lệnh con và đặt sau `add`, `list` hoặc `get` tương ứng.
- `TITLE` có khoảng trắng được đặt trong dấu nháy kép theo terminal POSIX của ví dụ. Không hứa rằng mọi shell đều dùng cùng quy tắc trích dẫn.

| Lệnh hoặc tùy chọn | Đầu vào, mặc định | Tác động |
| --- | --- | --- |
| `--help`, `tasks --help`, `tasks add --help` | Không yêu cầu kho dữ liệu hợp lệ | In trợ giúp và thoát, không đọc/ghi kho |
| `--version` | Không tham số | In `taskbook 1.2.0`, không đọc/ghi kho |
| `--store PATH` | Đường dẫn đến kho đã tồn tại | Chọn kho, không tự tạo tệp thiếu |
| `tasks add TITLE` | Một chuỗi theo quy tắc `title` | Thêm đúng một công việc vào kho đã chọn |
| `tasks list` | Không đối số vị trí | Chỉ đọc; sắp xếp tăng dần theo `id` dạng chuỗi |
| `--limit N` | Số nguyên `1..100`, mặc định `20`; chỉ có ở `list` | Giới hạn số phần tử trả về; không phải số trang |
| `tasks get ID` | ID không rỗng | Chỉ đọc một công việc |
| `--format` | `text` hoặc `json`, mặc định `text` | Định dạng kết quả thành công; không đổi định dạng thông báo lỗi |

Nếu kho có nhiều hơn `limit` công việc, `list` chỉ trả phần đầu sau sắp xếp. Trong hợp đồng tối giản này chưa có phân trang hay chức năng xuất toàn bộ; tài liệu không được gọi kết quả đó là “toàn bộ dữ liệu”.

### 2.3. Cấu hình phải có thứ tự ưu tiên và gốc đường dẫn

Taskbook giải quyết vị trí kho theo thứ tự:

```text
--store PATH được truyền rõ
    > biến môi trường TASKBOOK_STORE
    > ./taskbook.json
```

Giá trị đường dẫn tương đối được tính từ thư mục làm việc hiện tại, không phải thư mục cài gói. Nếu biến `TASKBOOK_STORE` tồn tại nhưng rỗng, Taskbook coi là lỗi cấu hình, không âm thầm chuyển sang kho mặc định. Nếu đường dẫn được chọn không tồn tại, lệnh thao tác dữ liệu dừng với mã thoát `3`; không chuyển sang một kho khác.

Đây là các lựa chọn thiết kế của Taskbook, không phải quy tắc mặc định của Python. Tài liệu ứng dụng thật phải mô tả hành vi đang có, không tự thêm một cơ chế fallback chỉ vì thấy tiện.

### 2.4. Tách stdout, stderr và mã thoát

Đầu ra có ba phần khác nhau:

- **stdout:** kết quả thành công cho người dùng hoặc chương trình gọi.
- **stderr:** thông báo lỗi; không trộn vào JSON trên stdout.
- **Mã thoát:** tín hiệu thành công/thất bại cho shell hoặc tiến trình gọi.

Trong Taskbook, `--format json` bảo đảm stdout thành công là đúng một tài liệu JSON UTF-8, kết thúc bằng xuống dòng, không có màu, dòng tiến độ hay lời chào. `add` và `get` trả object; `list` trả array. JSON rỗng của `list` là `[]`, không phải chuỗi rỗng. Khi thất bại, stdout rỗng; stderr là văn bản, kể cả khi đã chọn `--format json`.

| Mã thoát Taskbook | Ý nghĩa | Trạng thái dữ liệu theo hợp đồng |
| --- | --- | --- |
| `0` | Thành công, kể cả trợ giúp hoặc xem phiên bản | Tùy lệnh; `add` đã lưu xong |
| `2` | Sai cú pháp, tùy chọn, kiểu hoặc giá trị đầu vào | Chưa thay đổi kho |
| `3` | Cấu hình kho không hợp lệ, không đọc/ghi được hoặc nội dung kho hỏng | Không xác nhận ghi thành công; bản lưu hợp lệ cũ phải được giữ nguyên |
| `4` | Không tìm thấy ID của `get` | Không thay đổi kho |
| `1` | Lỗi nội bộ ngoài dự kiến | Không suy luận thao tác đã thành công; cần đối chiếu bằng chứng trước khi lặp lại lệnh ghi |

Mã `1`, `3`, `4` ở trên là quy ước riêng. Với parser `argparse` thông thường, danh sách đối số không hợp lệ được báo ra stderr và kết thúc với mã `2`; `argparse` còn có thể sinh nội dung usage/help. Không suy ra rằng thư viện tự xử lý lỗi nghiệp vụ hoặc tự tạo toàn bộ bảng mã thoát này. [Python 3.12: argparse](https://docs.python.org/3.12/library/argparse.html#exit-on-error).

### 2.5. Mỗi ví dụ CLI phải có kết quả và điều kiện thành công

**Ví dụ A: thêm công việc vào fixture rỗng, có quyền ghi.**

Cú pháp minh họa, không thực thi:

```text
taskbook --store fixtures/empty.json tasks add "Soạn tài liệu" --format json
```

stdout mong đợi:

```json
{"id":"task-demo-001","title":"Soạn tài liệu","done":false}
```

stderr rỗng; mã thoát `0`. Tác động mong đợi là kho có đúng một công việc mới. ID cụ thể thuộc fixture; trên một kho khác không được coi `task-demo-001` là kết quả cố định.

**Ví dụ B: đọc tối đa hai công việc từ fixture có sẵn.**

```text
taskbook --store fixtures/two-tasks.json tasks list --limit 2 --format json
```

stdout mong đợi:

```json
[
  {"id":"task-demo-001","title":"Soạn tài liệu","done":false},
  {"id":"task-demo-002","title":"Đọc hướng dẫn","done":false}
]
```

stderr rỗng; mã thoát `0`; kho không đổi. Khoảng trắng trình bày JSON không phải hợp đồng byte-for-byte; tên trường, kiểu dữ liệu, giá trị và thứ tự phần tử mới là phần cần đối chiếu.

**Ví dụ C: giới hạn không hợp lệ.**

```text
taskbook --store fixtures/two-tasks.json tasks list --limit 0 --format json
```

stdout rỗng; mã thoát `2`. Nội dung cốt lõi cần có trên stderr:

```text
taskbook: error [INVALID_LIMIT]: --limit phải nằm trong khoảng 1..100.
```

Parser có thể in thêm dòng usage. Văn bản đầy đủ có thể thay đổi theo phiên bản hoặc ngôn ngữ; chương trình gọi không nên dò câu tiếng Việt để nhận biết lỗi. Trong hợp đồng hiện tại, tín hiệu tự động hóa chính là mã thoát, còn mã trong ngoặc giúp tra tài liệu và hỗ trợ.

Ví dụ help trong tài liệu nên ghi là bản trích hoặc bản chuẩn hóa nếu đã bỏ dòng, đổi độ rộng terminal hay dịch lời giải thích. Không trình bày một help đã biên tập như ảnh chụp nguyên văn từ bản phát hành.

## 3. Viết ví dụ API thành hợp đồng yêu cầu/phản hồi

### 3.1. Trang tham chiếu tối thiểu cho mỗi operation

| Nội dung | Câu hỏi phải trả lời |
| --- | --- |
| Method và path | Thao tác dùng `GET` hay `POST`, ở đường dẫn phiên bản nào? |
| Đầu vào | Tham số nằm trong path, query hay body? Kiểu, bắt buộc, mặc định, giới hạn? |
| Media type | Body được nhận hoặc trả dưới định dạng nào? |
| Thành công | Mã HTTP, header quan trọng, schema và tác động dữ liệu? |
| Thất bại | Những lỗi đã biết nào có thể xảy ra, body lỗi theo schema nào? |
| Tính lặp lại | Gửi lại có thể tạo thêm công việc không? Kết quả khi mất phản hồi có chắc chắn không? |
| Bối cảnh | Fixture, phiên bản và giới hạn của ví dụ là gì? |

Trong hợp đồng mẫu, API chỉ nhận body JSON cho `POST /v1/tasks`; không nhận trường `id` hoặc `done` từ người gọi. Các trường không được khai báo bị từ chối với `422`. Không có cơ chế chống tạo trùng giữa nhiều lần POST.

| Operation | Đầu vào | Kết quả thành công | Lỗi có chủ đích được tài liệu hóa |
| --- | --- | --- | --- |
| `POST /v1/tasks` | JSON có đúng trường `title` | `201`, object công việc và `Location` | `400`, `415`, `422`, `500`, `503` |
| `GET /v1/tasks/{task_id}` | Path parameter bắt buộc, ID không rỗng | `200`, object công việc | `404`, `500`, `503` |

Body thành công có `Content-Type: application/json`. Body lỗi do Taskbook tạo có `Content-Type: application/problem+json`. Thành công và lỗi đều có `X-Request-ID` do dịch vụ sinh để đối chiếu sự kiện xử lý. Header này là quy ước của ứng dụng, không phải header bắt buộc cho mọi HTTP API.

### 3.2. Ví dụ tạo thành công

Kho API ban đầu rỗng. Dưới đây là thông điệp rút gọn để đọc hợp đồng, **không phải bản tin đầy đủ để gửi**; đã bỏ các header truyền tải. Không có hostname hoặc địa chỉ máy chủ để người đọc gọi nhầm dịch vụ.

```http
POST /v1/tasks HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{"title":"Soạn tài liệu"}
```

Phản hồi mong đợi:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/tasks/task-demo-001
X-Request-ID: demo-req-001

{"id":"task-demo-001","title":"Soạn tài liệu","done":false}
```

`201` ở đây có nghĩa công việc đã được tạo, không chỉ mới được đưa vào hàng đợi. `Location` chỉ tài nguyên vừa tạo. Các ngữ nghĩa HTTP của `201` được quy định trong [RFC 9110, mục 15.3.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2); việc chọn trường `id`, tiền tố `/v1` và tạo đồng bộ là quyết định của Taskbook.

Nếu một bản sau chuyển công việc sang xử lý nền, nhóm phát triển phải mô tả rõ trạng thái tiếp nhận, cách theo dõi kết quả và thay đổi hợp đồng tương ứng. Không giữ ví dụ “đã tạo xong” nếu hệ thống mới chỉ tiếp nhận.

### 3.3. Ví dụ đọc thành công

Ví dụ độc lập này dùng kho đã có `task-demo-001`:

```http
GET /v1/tasks/task-demo-001 HTTP/1.1
Accept: application/json, application/problem+json
```

Phản hồi mong đợi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: demo-req-002

{"id":"task-demo-001","title":"Soạn tài liệu","done":false}
```

Tài liệu cần nêu rằng GET không tạo công việc mới khi ID thiếu. Không thay `404` bằng `200` với object rỗng, vì điều đó khiến client không phân biệt được “không có dữ liệu” với “đã đọc thành công một tài nguyên”.

### 3.4. Schema và ví dụ có hai nhiệm vụ khác nhau

Ví dụ giúp người đọc hình dung một trường hợp; schema mô tả cả tập đầu vào/đầu ra được chấp nhận. Chỉ có JSON minh họa không đủ để biết trường nào bắt buộc hoặc liệu `done` có thể là chuỗi hay không.

OpenAPI mô tả operation, tham số, body và các phản hồi. Đặc tả yêu cầu Responses Object có ít nhất một mã phản hồi và hướng tới việc mô tả phản hồi thành công cùng những lỗi đã biết. Mã phản hồi viết làm khóa trong YAML phải đặt trong dấu nháy. [OpenAPI 3.1.1: Responses Object](https://spec.openapis.org/oas/v3.1.1.html#responses-object).

Trích đoạn dưới đây chỉ mô tả **POST** của hợp đồng mẫu. Đây không phải toàn bộ tài liệu hai operation ở trên, không phải cấu hình máy chủ và không được dùng như bằng chứng API đã được triển khai:

```yaml
openapi: 3.1.1
info:
  title: Taskbook - synthetic contract
  version: 1.2.0
paths:
  /v1/tasks:
    post:
      operationId: createTask
      summary: Tạo một công việc
      description: >-
        Lưu đồng bộ. Không hỗ trợ chống tạo trùng khi gửi lại POST.
        Bỏ khoảng trắng hai đầu title sau khi kiểm tra độ dài đầu vào;
        từ chối nếu sau đó title rỗng.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/TaskCreate'
            examples:
              valid:
                value:
                  title: Soạn tài liệu
      responses:
        '201':
          description: Đã lưu công việc mới
          headers:
            Location:
              description: Đường dẫn tài nguyên vừa tạo
              schema:
                type: string
            X-Request-ID:
              $ref: '#/components/headers/RequestId'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Task'
              examples:
                created:
                  value:
                    id: task-demo-001
                    title: Soạn tài liệu
                    done: false
        '400':
          $ref: '#/components/responses/InvalidJson'
        '415':
          $ref: '#/components/responses/UnsupportedMedia'
        '422':
          $ref: '#/components/responses/ValidationError'
        '500':
          $ref: '#/components/responses/InternalError'
        '503':
          $ref: '#/components/responses/ServiceUnavailable'
components:
  headers:
    RequestId:
      description: Mã đối chiếu sự kiện xử lý do dịch vụ cấp
      schema:
        type: string
  schemas:
    TaskCreate:
      type: object
      additionalProperties: false
      required: [title]
      properties:
        title:
          type: string
          minLength: 1
          maxLength: 120
          description: >-
            Độ dài tính trước khi bỏ khoảng trắng hai đầu.
            Sau khi bỏ khoảng trắng, phải còn nội dung.
    Task:
      type: object
      additionalProperties: false
      required: [id, title, done]
      properties:
        id:
          type: string
          minLength: 1
        title:
          type: string
          minLength: 1
          maxLength: 120
          description: Tiêu đề đã bỏ khoảng trắng hai đầu
        done:
          type: boolean
    FieldError:
      type: object
      required: [pointer, code]
      properties:
        pointer:
          type: string
        code:
          type: string
    Problem:
      type: object
      required: [type, title, status, detail, code, request_id]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        request_id:
          type: string
        errors:
          type: array
          items:
            $ref: '#/components/schemas/FieldError'
  responses:
    InvalidJson:
      description: JSON không phân tích được; HTTP 400
      headers:
        X-Request-ID:
          $ref: '#/components/headers/RequestId'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    UnsupportedMedia:
      description: Body không dùng application/json; HTTP 415
      headers:
        X-Request-ID:
          $ref: '#/components/headers/RequestId'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    ValidationError:
      description: JSON hợp lệ nhưng dữ liệu không đạt quy tắc; HTTP 422
      headers:
        X-Request-ID:
          $ref: '#/components/headers/RequestId'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    InternalError:
      description: Lỗi nội bộ ngoài dự kiến; HTTP 500
      headers:
        X-Request-ID:
          $ref: '#/components/headers/RequestId'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    ServiceUnavailable:
      description: Dịch vụ tạm thời không xử lý được; HTTP 503
      headers:
        X-Request-ID:
          $ref: '#/components/headers/RequestId'
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

Ràng buộc “không được chỉ có khoảng trắng” được diễn giải trong mô tả và quy tắc nghiệp vụ, chưa được biểu diễn đầy đủ bằng các từ khóa schema ở đây. Vì vậy không được tuyên bố rằng kiểm tra schema đơn thuần đã bao phủ mọi quy tắc. Tương tự, schema `Problem` dùng chung chưa ép giá trị `status` phải bằng khóa phản hồi tương ứng; đó còn là bất biến cần đối chiếu trong hợp đồng.

Trường `errors` chỉ xuất hiện cho lỗi kiểm tra dữ liệu; `pointer` như `/title` chỉ vị trí trường trong JSON đầu vào. Các trường `code`, `request_id`, `errors` và việc bắt buộc một số trường là quy ước của Taskbook, không phải yêu cầu cho mọi API theo Problem Details.

## 4. Mô tả lỗi để người nhận biết làm gì tiếp theo

### 4.1. Dùng một cấu trúc lỗi có thể tra cứu

Problem Details cho phép biểu diễn lỗi JSON bằng media type `application/problem+json`. `type` nhận diện loại lỗi; `title` là tóm tắt; `detail` giải thích lần phát sinh cụ thể. Client không nên phân tích câu văn trong `detail` để quyết định xử lý. Nếu có `status` trong body, bên tạo phản hồi phải dùng mã đó cho trạng thái HTTP thực tế. [RFC 9457, mục 3.1](https://www.rfc-editor.org/rfc/rfc9457.html#section-3.1).

Ví dụ POST có JSON hợp lệ nhưng tiêu đề chỉ có khoảng trắng:

```http
POST /v1/tasks HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{"title":"   "}
```

Phản hồi mong đợi, không tạo công việc:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: demo-req-003

{
  "type": "urn:taskbook:problem:validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Tiêu đề phải còn nội dung sau khi bỏ khoảng trắng hai đầu.",
  "instance": "urn:taskbook:request:demo-req-003",
  "code": "VALIDATION_ERROR",
  "request_id": "demo-req-003",
  "errors": [
    {"pointer": "/title", "code": "EMPTY_AFTER_TRIM"}
  ]
}
```

Các URN trong ví dụ là định danh tổng hợp, không phải địa chỉ để mở. `code` là mã máy đọc ổn định bổ sung của ứng dụng; khi tích hợp Problem Details, nhận diện loại lỗi vẫn dựa trên `type`, không thay bằng việc dò câu `title` hay `detail`.

Ví dụ thiếu tài nguyên dùng fixture không có ID tương ứng:

```http
GET /v1/tasks/task-demo-999 HTTP/1.1
Accept: application/json, application/problem+json
```

Phản hồi mong đợi:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
X-Request-ID: demo-req-004

{
  "type": "urn:taskbook:problem:task-not-found",
  "title": "Không tìm thấy công việc",
  "status": 404,
  "detail": "Không có công việc mang ID task-demo-999 trong kho mẫu.",
  "instance": "urn:taskbook:request:demo-req-004",
  "code": "TASK_NOT_FOUND",
  "request_id": "demo-req-004"
}
```

Không trả stack trace, chuỗi kết nối, đường dẫn nội bộ hoặc nội dung kho trong body lỗi. Người tiếp nhận cần mã đối chiếu và hướng xử lý, không cần toàn bộ trạng thái tiến trình.

### 4.2. Thử lại cần dựa vào tác động, không chỉ mã lỗi

Hai POST có cùng tiêu đề có thể tạo hai công việc hợp lệ theo hợp đồng Taskbook. Do đó, kể cả khi người dùng không thấy phản hồi lần đầu, gửi lại không phải cách chắc chắn để “hoàn thành nốt” một lần tạo.

Trang bàn giao nên có câu trả lời riêng cho từng operation:

- `GET` chỉ đọc: không tạo thêm công việc, nhưng vẫn không nên lặp lại vô hạn khi dịch vụ có sự cố.
- `POST` tạo: không có bảo đảm chống trùng trong phiên bản minh họa. Mất phản hồi hoặc lỗi nội bộ không đủ để kết luận dữ liệu chưa được ghi.
- Khi chưa có quy trình đối soát hoặc bảo đảm idempotency được công bố, đánh dấu kết quả chưa xác định và chuyển người phụ trách; không tự thêm header chống trùng rồi coi như đã được hỗ trợ.

Tài liệu chỉ nên hứa “không có thay đổi dữ liệu” cho những nhánh đã được định nghĩa rõ, chẳng hạn lỗi validation trước khi lưu. Đây cũng là lý do cần phân biệt thông báo chấp nhận yêu cầu với thông báo thao tác đã lưu thành công.

## 5. Gắn tài liệu với gói bàn giao và phiên bản phát hành

### 5.1. Mỗi thông tin có một nơi chịu trách nhiệm

Không cần lặp toàn bộ hướng dẫn cài đặt hoặc cấu hình máy chủ trong trang tham chiếu CLI/API. Có thể tổ chức bộ bàn giao như sau; đây chỉ là đề xuất cấu trúc, không phải các tệp được tạo trong bài:

| Tài liệu | Vai trò |
| --- | --- |
| Tổng quan phát hành | Phiên bản ứng dụng, artifact, môi trường hỗ trợ, giới hạn đã biết |
| Tham chiếu CLI | Cú pháp, thứ tự cấu hình, mã thoát, stdout/stderr, tác động dữ liệu |
| Tham chiếu HTTP/OpenAPI | Operation, schema, header, phản hồi thành công/lỗi |
| Danh mục tình huống lỗi | Mã lỗi, dấu hiệu, hành động an toàn, điều kiện chuyển người phụ trách |
| Hướng dẫn vận hành | Khởi động/dừng, WSGI hoặc ASGI phù hợp, phụ thuộc, giám sát, sao lưu/khôi phục |
| Ghi chú thay đổi | Thay đổi giao diện, tương thích, nội dung tài liệu cần cập nhật |

Việc API chạy qua một máy chủ WSGI hay ASGI không tự quyết định mã lỗi nghiệp vụ. Nếu framework đang trả một định dạng validation mặc định khác, nhóm phải chọn điều chỉnh triển khai hoặc điều chỉnh tài liệu; không công bố hai hợp đồng trái nhau.

### 5.2. Những thay đổi dễ làm hỏng chương trình gọi

Khi phát hành bản mới, cần xem tác động của các thay đổi như:

- Đổi tên lệnh, vị trí tùy chọn, nguồn mặc định của kho hoặc ý nghĩa mã thoát.
- Chuyển JSON từ array sang object bao ngoài, đổi kiểu `done` hoặc thứ tự sắp xếp đã công bố.
- Thêm trường bắt buộc ở yêu cầu, thu hẹp giới hạn độ dài hoặc từ chối đầu vào từng hợp lệ.
- Đổi mã HTTP, media type lỗi hoặc loại `type` mà client dựa vào.
- Đổi tạo đồng bộ thành tiếp nhận bất đồng bộ.

Ngay cả thêm một trường phản hồi cũng cần cân nhắc client có kiểm tra schema đóng hay không. Không chỉ đánh giá tương thích bằng việc “mã Python vẫn chạy”.

### 5.3. Bằng chứng cần ghi rõ khi bàn giao

Với mỗi bộ ví dụ, lưu mô tả nguồn của dữ kiện:

| Mục | Nội dung cần ghi |
| --- | --- |
| Phiên bản áp dụng | Phiên bản gói, phiên bản API và bản mô tả schema |
| Chủ sở hữu | Vai trò hoặc nhóm tiếp nhận thay đổi, không tự bịa người phụ trách |
| Trạng thái bằng chứng | Thiết kế tĩnh, đã đối chiếu tĩnh hay đã kiểm thử ở môi trường được phép |
| Phạm vi đối chiếu | Cú pháp, schema, mã lỗi, dữ liệu fixture hay toàn bộ luồng vận hành |
| Giới hạn | Hệ điều hành/shell chưa xác nhận, operation chưa mô tả, hành vi chưa hỗ trợ |

Bài này chỉ cung cấp thiết kế và ví dụ tĩnh. Việc đọc tài liệu chính thức không chứng minh rằng một ứng dụng Taskbook có thật đã đáp ứng hợp đồng. Bộ bàn giao thực tế phải phân biệt kết quả kiểm thử của dự án với các kỳ vọng viết trong tài liệu.

## Sản phẩm mẫu: Phiếu bàn giao giao diện Taskbook 1.2.0

### Kịch bản và dữ kiện đầu vào

Nhóm tiếp nhận cần một phiếu tham chiếu ngắn để đọc danh sách qua CLI và đối chiếu việc tạo qua API. Sản phẩm dưới đây là **tài liệu thiết kế tĩnh hoàn chỉnh cho hai thao tác đó**, không phải biên bản đã thực thi. Kho CLI và kho API độc lập; không ghép hai kết quả thành một luồng dữ liệu chung.

### Phiếu giao diện và kết quả mong đợi

| Thuộc tính bàn giao | Giá trị áp dụng |
| --- | --- |
| Phiên bản | Gói Taskbook `1.2.0`; API `/v1` |
| CLI | Python `3.12`, cú pháp terminal POSIX; entry point `taskbook` |
| Đầu vào CLI | `fixtures/two-tasks.json` chứa đúng hai công việc ở mục 1.2; chỉ đọc |
| Đầu vào API | Kho API rỗng riêng, bộ cấp ID trả `task-demo-001`; tạo đồng bộ |
| Bằng chứng | Các kết quả dưới đây là kỳ vọng từ hợp đồng; chưa có kết quả chạy |
| Giới hạn | Không có phân trang CLI, chống tạo trùng POST hoặc bảo đảm hỗ trợ shell khác |

**Thao tác CLI được mô tả, không thực thi:**

```text
taskbook --store fixtures/two-tasks.json tasks list --limit 1 --format json
```

stdout mong đợi là một array chứa đúng phần tử đầu theo thứ tự `id`:

```json
[{"id":"task-demo-001","title":"Soạn tài liệu","done":false}]
```

stderr rỗng; mã thoát `0`; kho vẫn có hai công việc. Giới hạn `1` chỉ cắt kết quả đọc, không xóa phần tử còn lại và không khẳng định đây là toàn bộ kho.

**Thao tác API độc lập, thông điệp rút gọn chỉ để đọc:**

```http
POST /v1/tasks HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{"title":"  Soạn tài liệu  "}
```

Phản hồi mong đợi sau khi lưu đúng một công việc:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/tasks/task-demo-001
X-Request-ID: demo-req-case-001

{"id":"task-demo-001","title":"Soạn tài liệu","done":false}
```

Hai khoảng trắng mỗi đầu bị bỏ sau khi kiểm tra độ dài ban đầu. ID cố định trên là do fixture cấp, không phải quy tắc cấp ID của mọi kho.

**Nhánh biên độc lập:** bắt đầu lại từ kho API rỗng, dùng `{"title":"   "}` thay cho body hợp lệ. Kỳ vọng là `422`, media type `application/problem+json`, `type=urn:taskbook:problem:validation`, `code=VALIDATION_ERROR` và lỗi trường `/title` với `EMPTY_AFTER_TRIM`, theo envelope đầy đủ ở mục 4.1. Không tạo công việc; không chuyển lỗi này thành danh sách rỗng hay thử lại nguyên body.

### Phân tích lựa chọn thiết kế

1. **Tách fixture của hai giao diện:** kết quả CLI không được dùng để suy ra ID hay trạng thái kho API. Mỗi ví dụ tự đủ điều kiện đầu vào nên người tiếp nhận không cần đoán thứ tự chạy.
2. **Giữ array cho danh sách, object cho tài nguyên:** `--limit 1` không làm đổi kiểu trả về thành object. Điều này giữ chương trình gọi ổn định khi số kết quả thay đổi từ không có đến nhiều phần tử.
3. **Ghi tác động sau lưu cùng mã thành công:** `201` đi với tài nguyên đã lưu và `Location`; giới hạn CLI chỉ ảnh hưởng dữ liệu trả về. Người đọc phân biệt thao tác đọc với ghi mà không cần xem mã nguồn.
4. **Công bố chuẩn hóa và giới hạn chống trùng:** tiêu đề được trim nhưng không phải khóa định danh. Nếu mất phản hồi POST, trạng thái chưa xác định; phiếu không cho phép suy luận rằng gửi lại sẽ an toàn.

Điều kiện nghiệm thu tĩnh của phiếu là đầu vào, stdout/body, header, mã kết thúc và tác động dữ liệu khớp các bảng ở mục 1–4. Khi một ô mâu thuẫn, đánh dấu chưa đạt và sửa tài liệu liên quan; không tự biến kỳ vọng thành tuyên bố đã kiểm thử.

## Lỗi thường gặp và cách sửa

Bảng tốt không chỉ ghép thông báo với một phỏng đoán. Nó tách dấu hiệu đã quan sát, nguyên nhân có thể có, hành động an toàn và điều kiện chuyển người phụ trách.

| Dấu hiệu trong hợp đồng | Nguyên nhân cần đối chiếu | Hành động phù hợp | Không nên làm |
| --- | --- | --- | --- |
| CLI không tìm thấy tên lệnh | Gói chưa có trong môi trường đang dùng hoặc terminal không thấy wrapper | Đối chiếu artifact và môi trường đã ghi trong bàn giao; xác nhận đúng entry point | Tự tải một gói cùng tên từ nguồn bất kỳ |
| CLI mã `2`, `INVALID_LIMIT` | `limit` không phải số nguyên `1..100` | Sửa giá trị theo tham chiếu; giữ nguyên kho | Lặp lại nguyên lệnh sai |
| CLI mã `3`, `STORE_UNREADABLE` | Sai đường dẫn hoặc tài khoản tiến trình không đọc/ghi được | Đối chiếu thư mục làm việc, nguồn cấu hình và quyền đã được cấp cho kho đó | Mở rộng quyền toàn bộ thư mục hoặc tự chuyển sang kho khác |
| CLI mã `3`, `STORE_INVALID` | Nội dung kho không đúng JSON hoặc sai cấu trúc dữ liệu | Giữ nguyên bản lỗi, báo người phụ trách kho bằng thông tin đã loại dữ liệu nhạy cảm | Ghi đè bằng một kho rỗng để hết lỗi |
| CLI mã `4`, hoặc HTTP `404` với `TASK_NOT_FOUND` | ID không có trong kho đang dùng | Đối chiếu ID và bối cảnh fixture/môi trường | Tự tạo một bản ghi để che lỗi đọc |
| HTTP `400`, `INVALID_JSON` | Body không phân tích được thành JSON | Sửa cú pháp dựa trên bản yêu cầu đã lưu an toàn | Nhầm với lỗi quy tắc `title` |
| HTTP `415`, `UNSUPPORTED_MEDIA_TYPE` | Kiểu nội dung gửi không được operation hỗ trợ | Đối chiếu `Content-Type` với hợp đồng JSON | Chỉ đổi header mà giữ body thuộc định dạng khác |
| HTTP `422`, `VALIDATION_ERROR` | JSON đọc được nhưng thiếu trường, sai kiểu, dư trường hoặc sai quy tắc | Đối chiếu `errors`, schema và quy tắc chuẩn hóa | Giả định mọi framework Python đều dùng đúng body lỗi này |
| HTTP `500`, `INTERNAL_ERROR` | Lỗi xử lý ngoài dự kiến | Ghi phiên bản, thời điểm, request ID và báo nhóm sở hữu | Hiển thị chi tiết nội bộ cho người gọi hoặc thử lại POST liên tục |
| HTTP `503`, `SERVICE_UNAVAILABLE` | Dịch vụ/phụ thuộc tạm thời không sẵn sàng | Theo hướng dẫn vận hành đã phê duyệt, phân biệt thao tác đọc và ghi | Mặc định rằng mọi lần tạo đều có thể lặp lại an toàn |
| Chờ quá lâu và không nhận được phản hồi | Chưa biết yêu cầu có tới dịch vụ hoặc đã được lưu hay chưa | Ghi nhận là kết quả chưa xác định; chuyển quy trình đối soát của nhóm sở hữu | Coi timeout là “chưa tạo” rồi gửi lại mù quáng |

Việc dùng `400` cho JSON sai cú pháp và `422` cho dữ liệu không đạt quy tắc là lựa chọn của API mẫu dựa trên ngữ nghĩa HTTP, không phải ánh xạ tự động của mọi thư viện. Các mã liên quan được định nghĩa trong [RFC 9110, mục 15.5 và 15.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5).

**Ranh giới quan trọng:** lỗi tệp cục bộ mã `3` không tự tương đương với HTTP `503`. CLI và HTTP là hai kênh khác nhau; chỉ ánh xạ khi ứng dụng thật có lớp chuyển đổi được mô tả rõ.

## Bài thực hành

Bốn bài độc lập dưới đây chỉ yêu cầu soạn và đối chiếu tài liệu trên giấy hoặc văn bản. Không tạo fixture thật, cài gói, chạy CLI hay gửi HTTP. Mỗi bài bắt đầu lại từ dữ kiện riêng, không dùng kết quả bài trước.

1. **Cơ bản: hoàn thiện một ví dụ CLI đọc.** Kho `fixtures/two-tasks.json` có đúng hai công việc đã nêu ở mục 1.2. Thao tác là `taskbook --store fixtures/two-tasks.json tasks get task-demo-002 --format json`. Viết bốn dòng/khối kết quả: stdout đầy đủ, stderr, mã thoát và số công việc còn trong kho. Nêu vì sao kết quả phải là object thay vì array.
2. **Biên cấu hình: không dùng fallback âm thầm.** Thư mục làm việc có `./taskbook.json` hợp lệ và rỗng. Biến `TASKBOOK_STORE` tồn tại nhưng là chuỗi rỗng. Tình huống A dùng `taskbook tasks list --format json`; tình huống B dùng `taskbook --store fixtures/empty.json tasks list --format json`, với fixture rỗng, hợp lệ, đọc được. Lập bảng hai dòng gồm nguồn cấu hình được chọn, thành công/thất bại, stdout và mã thoát; giải thích vì sao A không được tự đọc kho mặc định.
3. **Ngoại lệ API: viết phản hồi lỗi có thể bàn giao.** Kho API ban đầu rỗng; POST có `Content-Type: application/json`, body `{"title":"   "}`; mã đối chiếu giả định `demo-req-ex-003`. Viết phản hồi HTTP rút gọn đầy đủ gồm status line, media type, header mã đối chiếu và body Problem Details theo quy ước Taskbook. Ghi rõ tác động dữ liệu, không bịa một kết quả thực thi.
4. **Tổng hợp: sửa phiếu bàn giao mâu thuẫn.** Một bản nháp ghi: (a) CLI `list` trả object `items` thay vì array; (b) `--store` đặt sau `tasks`; (c) mất phản hồi POST nghĩa là chưa lưu, cứ gửi lại; (d) tiêu đề trùng bị cấm. Dữ kiện chuẩn vẫn là Taskbook `1.2.0`, API `/v1`, các quy tắc mục 1–4. Tạo bảng bốn dòng “nội dung cần sửa → quy tắc đúng → hệ quả nếu giữ bản sai”, rồi viết hai điều kiện nghiệm thu tĩnh cho bản sửa. Không sửa ứng dụng hay liên hệ dịch vụ nào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. stdout:

   ```json
   {"id":"task-demo-002","title":"Đọc hướng dẫn","done":false}
   ```

   stderr rỗng; mã thoát `0`; kho còn hai công việc. `get` trả một object công việc tìm theo ID, còn `list` mới trả array. Đây là thao tác đọc nên không xóa hoặc thay đổi công việc nào.

2. Bảng đối chiếu:

   | Tình huống | Nguồn cấu hình được chọn | Kết quả | stdout | Mã thoát |
   | --- | --- | --- | --- | --- |
   | A | `TASKBOOK_STORE`, giá trị rỗng | Lỗi cấu hình, thông báo trên stderr | Rỗng | `3` |
   | B | `--store fixtures/empty.json` | Đọc kho rỗng thành công, stderr rỗng | `[]` | `0` |

   Giá trị truyền rõ có ưu tiên cao nhất nên B không phụ thuộc biến rỗng. Ở A, biến đã tồn tại nhưng rỗng là lỗi theo thiết kế; chuyển sang mặc định sẽ che sai cấu hình và có thể đọc nhầm kho. Không tự đặt tên mã lỗi chi tiết khi hợp đồng chưa công bố.

3. Một phản hồi mong đợi phù hợp:

   ```http
   HTTP/1.1 422 Unprocessable Content
   Content-Type: application/problem+json
   X-Request-ID: demo-req-ex-003

   {
     "type": "urn:taskbook:problem:validation",
     "title": "Dữ liệu không hợp lệ",
     "status": 422,
     "detail": "Tiêu đề phải còn nội dung sau khi bỏ khoảng trắng hai đầu.",
     "instance": "urn:taskbook:request:demo-req-ex-003",
     "code": "VALIDATION_ERROR",
     "request_id": "demo-req-ex-003",
     "errors": [
       {"pointer": "/title", "code": "EMPTY_AFTER_TRIM"}
     ]
   }
   ```

   Không tạo công việc vì validation thất bại trước bước lưu. HTTP status và `status` trong body cùng là `422`; header và body cùng mã đối chiếu. Đây là lỗi quy tắc dữ liệu của JSON hợp lệ, không phải `400` do cú pháp JSON hỏng.

4. Bảng sửa:

   | Nội dung cần sửa | Quy tắc đúng | Hệ quả nếu giữ bản sai |
   | --- | --- | --- |
   | Object `items` cho `list` | stdout thành công là array | Chương trình gọi đọc sai hình dạng JSON |
   | `--store` sau `tasks` | Tùy chọn toàn cục đặt trước `tasks` | Ví dụ hướng dẫn sai cú pháp đã công bố |
   | Timeout POST cho phép gửi lại | Kết quả chưa xác định; chuyển quy trình đối soát của nhóm sở hữu | Có thể tạo hai công việc |
   | Cấm tiêu đề trùng | Tiêu đề trùng được phép, ID do kho cấp | Người nhận hiểu sai validation và chống trùng |

   Hai điều kiện nghiệm thu: mọi cú pháp/ví dụ đầu ra khớp tham chiếu CLI `1.2.0`; mọi nhánh POST ghi rõ tác động dữ liệu hoặc trạng thái chưa xác định theo hợp đồng `/v1`. Chỉ ghi “đã đối chiếu tĩnh”, vì sửa tài liệu không tạo ra bằng chứng thực thi.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng hợp đồng Taskbook trong bài; không cần tệp fixture thật hay một máy chủ HTTP.

1. Một người viết `taskbook tasks list --limit 0 --format json`. Xác định mã thoát, luồng chứa lỗi và có JSON thành công trên stdout hay không.
2. Một yêu cầu POST có body `{"title":"   "}` và đúng media type JSON. Chọn mã HTTP, mã lỗi ứng dụng và tác động dữ liệu.
3. Một yêu cầu GET dùng `task-demo-999` trong fixture không có ID này. Có nên trả công việc rỗng với `200` hoặc tạo một công việc thay thế không?
4. Sau khi gửi POST hợp lệ, người gọi không nhận được phản hồi. Một đồng nghiệp đề nghị “cứ gửi lại vì lần đầu chắc chưa lưu”. Chỉ ra giả định sai và thông tin còn thiếu.
5. Trích đoạn OpenAPI có `minLength: 1` cho `title`. Điều đó đã đủ chứng minh chuỗi chỉ chứa khoảng trắng bị từ chối chưa?
6. Một trang CLI mô tả `list` trả array nhưng ví dụ lại là `{"items": [...]}`. Người tiếp nhận nên ghi nhận vấn đề gì trước khi dùng đầu ra trong một chương trình gọi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã thoát `2`; lỗi trên stderr; stdout rỗng. Giá trị `0` ngoài miền `1..100`, không phải danh sách hợp lệ có không phần tử. Không cần đọc kho để xác định đầu vào này sai.
2. `422`, `VALIDATION_ERROR`, chi tiết trường `/title` với `EMPTY_AFTER_TRIM`; không tạo công việc. JSON đúng cú pháp nhưng không đạt quy tắc dữ liệu sau chuẩn hóa.
3. `404`, `TASK_NOT_FOUND`; không tạo dữ liệu thay thế. `200` với công việc rỗng sẽ trái hợp đồng đọc tài nguyên.
4. Chưa biết thao tác đã được lưu hay chưa. Hợp đồng không hỗ trợ chống tạo trùng và cho phép tiêu đề trùng. Cần bằng chứng đối soát từ quy trình của nhóm sở hữu; không được suy luận trạng thái lưu từ việc thiếu phản hồi.
5. Chưa đủ. Chuỗi ba dấu cách có độ dài lớn hơn không. Quy tắc còn nội dung sau khi bỏ khoảng trắng là điều kiện bổ sung đã được mô tả, chưa được schema trên biểu diễn đầy đủ.
6. Có mâu thuẫn về hình dạng đầu ra. Phải thống nhất dạng chính thức và phiên bản áp dụng; không để người dùng tự chọn ví dụ mình thích. Sau đó cập nhật cả tham chiếu, ví dụ và bằng chứng đối chiếu liên quan.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ phiên bản gói, phiên bản API và phạm vi Python/shell của từng ví dụ.
- [ ] Mỗi fixture có trạng thái ban đầu; ví dụ độc lập không ngầm dùng dữ liệu ví dụ trước.
- [ ] Cú pháp CLI phân biệt vị trí tùy chọn toàn cục và tùy chọn lệnh con.
- [ ] Thứ tự `--store`, biến môi trường, mặc định cùng quy tắc đường dẫn tương đối được nêu; biến rỗng không bị bỏ qua.
- [ ] Mỗi ví dụ CLI có stdout, stderr, mã thoát và tác động kho; JSON không lẫn thông báo tiến độ.
- [ ] Hình dạng object/array, thứ tự danh sách và miền `limit` khớp giữa bảng tham chiếu và ví dụ.
- [ ] Mỗi operation API có đầu vào, mã HTTP, media type, schema, header quan trọng và tác động sau thành công.
- [ ] Lỗi validation phân biệt với JSON sai cú pháp; quy tắc trim không bị coi là đã bao phủ chỉ nhờ `minLength`.
- [ ] Ví dụ Problem Details có HTTP status khớp body, mã đối chiếu nhất quán và không lộ chi tiết nội bộ.
- [ ] Tình huống mất phản hồi POST ghi “kết quả chưa xác định”, không khuyên gửi lại khi chưa có bảo đảm chống trùng.
- [ ] Tách kỳ vọng tĩnh khỏi bằng chứng kiểm thử; không tuyên bố đã chạy ứng dụng, gửi HTTP hay hỗ trợ môi trường chưa xác nhận.

## 6. Kết luận

Tài liệu CLI tốt mô tả được cú pháp, cấu hình, tác động, luồng xuất và mã thoát. Ví dụ API tốt ghép được yêu cầu với phản hồi có schema, header và mã HTTP rõ ràng. Danh mục lỗi tốt giúp người tiếp nhận phân biệt đầu vào sai, tài nguyên thiếu, kho hỏng và kết quả chưa xác định, rồi chọn hành động an toàn.

Điểm cốt lõi của bàn giao là giữ các phần này nhất quán với cùng một phiên bản ứng dụng. Một ví dụ ngắn nhưng đủ điều kiện và kết quả mong đợi hữu ích hơn nhiều ví dụ thành công thiếu bối cảnh; một giới hạn được ghi trung thực hữu ích hơn lời hứa kiểm thử chưa có bằng chứng.

## Tài liệu tham khảo

- [Python 3.12: argparse](https://docs.python.org/3.12/library/argparse.html): trợ giúp tự sinh, hành vi báo lỗi đối số và mã thoát thông thường.
- [Python Packaging User Guide: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#creating-executable-scripts): khai báo executable script bằng `[project.scripts]`.
- [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html#responses-object): mô tả operation, phản hồi và cấu trúc tài liệu OpenAPI trong ví dụ.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ngữ nghĩa mã trạng thái HTTP.
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): dạng lỗi JSON và ý nghĩa các trường Problem Details.
