# Đối chiếu kiểm thử đơn vị và hợp đồng của lõi, CLI, API cùng adapter với tiêu chí nghiệm thu

> **Trọng tâm bài học:** nối từng tiêu chí nghiệm thu của ứng dụng Python với fixture, oracle và ranh giới quan sát tương ứng ở lõi, CLI, API hoặc adapter. **Nguyên tắc cốt lõi:** chỉ kết luận trong phạm vi bằng chứng được thiết kế; phản hồi của một thành phần giả không xác nhận hành vi của thành phần thật.

## Mục tiêu học tập

- Chuyển một tiêu chí nghiệm thu thành tiền điều kiện, đầu vào và kết quả có thể quan sát.
- Phân biệt kiểm thử đơn vị, kiểm thử hợp đồng giao diện và hợp đồng của cổng phụ thuộc.
- Dùng chung dữ kiện nghiệp vụ cho lõi, CLI, API mà không ép các giao diện có cùng hình thức đầu ra.
- Nhận diện phần đã được mô hình hóa và phần vẫn thiếu bằng chứng về adapter thực, đóng gói hoặc triển khai.

Một đồ án Python có thể tạo công việc đúng ở lõi nhưng vẫn không đạt nghiệm thu: CLI in thêm dòng chào vào luồng JSON, API trả sai mã trạng thái, hoặc adapter lưu trữ ghi đè bản ghi khi gặp mã trùng. Vì vậy, cần nối từng lời hứa của sản phẩm với một quan sát cụ thể tại đúng ranh giới.

Bài học thuộc chương **Đồ án ứng dụng tổng hợp** của mô-đun phát triển ứng dụng Python. Trọng tâm là thiết kế bằng chứng cho ứng dụng có lõi dùng chung, công cụ dòng lệnh, API và adapter dữ liệu. Những kiến thức về môi trường, phụ thuộc, cơ sở dữ liệu và máy chủ giúp hiểu bối cảnh, nhưng không thay thế được bản đồ tiêu chí nghiệm thu.

**Phạm vi thực hành:** toàn bộ ví dụ dùng ứng dụng hư cấu, fixture tổng hợp nhỏ và kết quả kỳ vọng. Đây là tài liệu thiết kế kiểm thử và đối chiếu tĩnh; không có mã kiểm thử thực thi, lệnh chạy, kết nối cơ sở dữ liệu, dịch vụ đang hoạt động hay yêu cầu mạng đến hệ thống nào. Không được coi các bảng kết quả kỳ vọng là báo cáo kiểm thử đã chạy.

## 1. Bắt đầu từ lời hứa, không bắt đầu từ tên hàm

Tiêu chí “tạo công việc thành công” quá rộng. Nó chưa cho biết tên công việc có được bỏ khoảng trắng hay không, mã trùng xử lý thế nào, hoặc “thành công” được quan sát ở đâu.

Một tiêu chí có thể đối chiếu nên trả lời đủ bốn câu hỏi:

1. Trạng thái trước thao tác là gì?
2. Người dùng cung cấp dữ liệu nào, qua giao diện nào?
3. Kết quả và trạng thái sau thao tác phải là gì?
4. Điều gì tuyệt đối không được xảy ra?

Ví dụ rõ hơn:

> Khi chưa có mã T-002, tạo công việc với tiêu đề có khoảng trắng ở hai đầu sẽ lưu đúng một công việc với tiêu đề đã được làm gọn, trạng thái open và mức ưu tiên normal nếu bỏ qua tùy chọn ưu tiên. CLI ở chế độ JSON xuất đối tượng đó trên stdout; API xuất đối tượng tương đương trong phản hồi tạo mới.

“Không ghi thêm bản ghi”, “không gọi lõi khi tham số CLI thiếu”, “không thay bản ghi cũ khi mã trùng” đều là các mệnh đề cần kiểm tra, không phải chi tiết phụ.

Tài liệu `unittest` định nghĩa test case là việc kiểm tra một phản hồi cụ thể ứng với một tập đầu vào; fixture bao gồm việc chuẩn bị và thu dọn cho kiểm thử. Bài học dùng hai khái niệm này để viết đặc tả, không phụ thuộc việc sau này chọn `unittest` hay `pytest`. [Nguồn: Python unittest](https://docs.python.org/3/library/unittest.html#basic-example).

## 2. Chốt một lát cắt sản phẩm hư cấu

Ứng dụng **Sổ Việc Nhỏ** có một ca sử dụng chính: `CreateTask`. Người dùng có thể tạo công việc qua CLI hoặc API; cả hai cùng gọi lõi ứng dụng. Lõi phụ thuộc vào đồng hồ và cổng kho công việc.

```mermaid
flowchart LR
  ARGV["argv tổng hợp"] --> CLI["CLI"]
  REQUEST["request tổng hợp"] --> API["API"]
  CLI --> CORE["CreateTask"]
  API --> CORE
  CORE --> CLOCK["Clock"]
  CORE --> PORT["TaskRepository"]
  PORT --> MEMORY["InMemoryTaskRepository"]
  PORT --> SQL["SqlTaskRepository"]
```

Đường API trong hình là ranh giới giao diện trong đặc tả, không phải một máy chủ. Nhánh SQL biểu diễn trách nhiệm cần được xác nhận riêng, không phải kết nối đang hoạt động.

CLI và API cũng là adapter đầu vào. Trong các bảng dưới đây, từ “adapter lưu trữ” chỉ hai hiện thực phía `TaskRepository`, để tránh nhầm với adapter giao diện.

### 2.1. Quy tắc nghiệp vụ đã thống nhất

| Thuộc tính | Quy ước của Sổ Việc Nhỏ |
|---|---|
| `code` | Chuỗi gồm `T-` và đúng ba chữ số ASCII, chẳng hạn `T-002`; không tự đổi chữ thường hoặc bỏ khoảng trắng |
| `title` | Phải là chuỗi; bỏ khoảng trắng hai đầu theo nghĩa `str.strip()`, sau đó có từ 1 đến 80 ký tự theo phép đếm `len()` của Python |
| Unicode | Không chuẩn hóa Unicode trong lát cắt này; số ký tự ở đây không phải số byte hoặc số ký tự hiển thị trên màn hình |
| `priority` | Một trong `low`, `normal`, `high`; bỏ qua giá trị thì dùng `normal`; chuỗi rỗng không được xem là bỏ qua |
| `status` | Luôn là `open` khi tạo; người dùng không truyền trường này |
| `created_at` | Do đồng hồ được cấp vào lõi cung cấp, có múi giờ UTC; giao diện xuất định dạng giây với hậu tố `Z` |
| Mã trùng | Trả lỗi `DuplicateCode`; không cập nhật hay ghi đè công việc đã tồn tại |
| Lưu trữ tạm không sẵn sàng | Trả lỗi ổn định `StorageUnavailable`; không tự thử lại trong ca sử dụng này |

Lõi nhận dữ liệu có kiểu hợp lệ hoặc trả lỗi xác thực; không tự chuyển số thành chuỗi. API kiểm tra hình dạng và kiểu của yêu cầu trước khi gọi lõi. CLI chuyển các giá trị cờ thành dữ liệu lệnh. Lõi vẫn là nơi quyết định quy tắc về mã, độ dài tiêu đề và tập giá trị ưu tiên.

Giới hạn chức năng được giữ nhỏ: chưa có đăng nhập, phân quyền, phân trang, thông báo, tác vụ nền hoặc cập nhật công việc. Bài học không suy ra mức độ sẵn sàng phát hành toàn ứng dụng từ lát cắt này.

### 2.2. Danh sách tiêu chí nghiệm thu

| ID | Tiêu chí nghiệm thu |
|---|---|
| AC-01 | Tạo hợp lệ trả đúng công việc, làm gọn tiêu đề, áp dụng ưu tiên mặc định, lấy thời gian từ đồng hồ được cấp và chỉ ghi một lần |
| AC-02 | Dữ liệu nghiệp vụ không hợp lệ trả lỗi có trường liên quan và không yêu cầu ghi vào kho |
| AC-03 | Mã trùng được báo nhất quán; nội dung bản ghi cũ được giữ nguyên |
| AC-04 | CLI phân biệt thành công, lỗi tham số và lỗi nghiệp vụ bằng mã thoát, stdout, stderr đúng hợp đồng |
| AC-05 | API phân biệt tạo mới, lỗi hình dạng yêu cầu, lỗi nghiệp vụ, mã trùng và lưu trữ tạm không sẵn sàng bằng hợp đồng phản hồi |
| AC-06 | Các adapter lưu trữ tuân theo cùng ngữ nghĩa thêm/đọc, không ghi đè mã trùng và không làm lộ lỗi phụ thuộc qua cổng ứng dụng |
| AC-07 | Cùng dữ kiện hợp lệ hoặc cùng lỗi nghiệp vụ cho kết quả có ý nghĩa tương đương qua lõi, CLI và API |

Các mã AC này thuộc ví dụ, không phải tiêu chuẩn chung bắt buộc cho mọi dự án Python. Mã thoát, tên trường JSON và cấu trúc lỗi bên dưới cũng là lựa chọn của ứng dụng.

## 3. Phân biệt loại bằng chứng và phạm vi của chúng

| Loại kiểm thử được thiết kế | Đối tượng thật trong ranh giới | Thành phần thay thế | Điều có thể kết luận nếu được hiện thực và đạt |
|---|---|---|---|
| Đơn vị lõi | Quy tắc `CreateTask` | Kho và đồng hồ giả | Lõi biến đổi dữ liệu, chọn lỗi và yêu cầu ghi đúng |
| Đơn vị CLI | Phân tích tham số, ánh xạ lệnh, trình bày | Ca sử dụng thay thế | CLI gọi đúng ca sử dụng và xuất đúng các kênh |
| Đơn vị API | Ánh xạ yêu cầu, phản hồi, lỗi | Ca sử dụng thay thế | Lớp giao diện giữ đúng hợp đồng đã chốt |
| Hợp đồng kho | Ngữ nghĩa `add` và `get` của từng hiện thực | Fixture theo cùng một đặc tả | Hiện thực được kiểm chứng thỏa các hành vi của cổng |
| Đối chiếu xuyên lớp trong bộ nhớ | Một đường CLI/API đến lõi với kho trong bộ nhớ | Đồng hồ cố định | Các phần được nối với nhau đúng ở lát cắt này |

**Kiểm thử đơn vị** là cách khoanh đối tượng và cô lập phụ thuộc. **Kiểm thử hợp đồng** chú ý lời hứa tại ranh giới: đầu vào hợp lệ, đầu ra, lỗi và tác dụng phụ. Hai khái niệm không loại trừ nhau. Một kiểm thử ánh xạ CLI có thể vừa nhỏ như kiểm thử đơn vị, vừa bảo vệ hợp đồng CLI.

Cũng cần phân biệt hai nghĩa của “hợp đồng”:

- **Hợp đồng giao diện công khai:** cờ CLI, mã thoát, đường dẫn API, cấu trúc JSON, mã trạng thái.
- **Hợp đồng cổng nội bộ:** ngữ nghĩa của `TaskRepository.add` và `TaskRepository.get`, được mọi adapter của cổng tuân theo.

Bài này không thiết lập quy trình hợp đồng hướng người tiêu thụ giữa nhiều tổ chức. Không cần gắn một công cụ chuyên dụng vào ví dụ chỉ để gọi nó là kiểm thử hợp đồng.

Giới hạn quan trọng: kho giả được viết để trả `DuplicateCode` chỉ chứng minh cách lõi xử lý `DuplicateCode`. Nó không chứng minh cơ sở dữ liệu thật có ràng buộc duy nhất hoặc adapter thật ánh xạ đúng lỗi trình điều khiển.

## 4. Viết hợp đồng trước khi lập bảng ca kiểm thử

### 4.1. Hợp đồng của lõi và cổng lưu trữ

Đặc tả dưới đây là ký pháp mô tả, không phải mã Python:

```text
CreateTask(command, repository, clock)
  command: code, title, priority tùy chọn
  thành công: Task gồm code, title, priority, status, created_at
  lỗi dự kiến: InvalidTask(field), DuplicateCode, StorageUnavailable

TaskRepository.add(task)
  thành công: không trả dữ liệu; kho chứa đúng task mới
  mã đã tồn tại: DuplicateCode; giữ nguyên bản ghi cũ
  phụ thuộc tạm không sẵn sàng: StorageUnavailable

TaskRepository.get(code)
  đã có: trả giá trị Task tương đương bản ghi đã lưu
  chưa có: trả None
  phụ thuộc tạm không sẵn sàng: StorageUnavailable
```

Một `Task` được xem là giá trị bất biến trong thiết kế này. Người gọi không được làm thay đổi kho bằng việc sửa một tham chiếu đối tượng đã nhận. `None` có nghĩa “không có bản ghi”, không có nghĩa “không đọc được vì lưu trữ lỗi”.

`add` chịu trách nhiệm giữ ngữ nghĩa không ghi đè. Lõi không được coi thao tác “đọc thấy chưa có rồi thêm” là bằng chứng duy nhất về tính duy nhất. Tuy nhiên, mô hình tĩnh ở đây không chứng minh hành vi đồng thời của bất kỳ hệ quản trị dữ liệu nào.

### 4.2. Hợp đồng CLI

Lát cắt dùng lệnh con `create`, hai cờ bắt buộc `--code`, `--title`, cờ tùy chọn `--priority` và chế độ `--json`. Mọi ca tạo công việc trong bài dùng `--json`.

| Tình huống | Mã thoát | stdout | stderr | Có gọi lõi? |
|---|---:|---|---|---|
| Tạo thành công | 0 | Một đối tượng công việc JSON, kết thúc bằng LF | Rỗng | Có, đúng một lần |
| Thiếu cờ bắt buộc | 2 | Rỗng | Thông báo usage chỉ ra cờ thiếu | Không |
| Dữ liệu nghiệp vụ sai | 3 | Rỗng | Một đối tượng lỗi JSON, kết thúc bằng LF | Có |
| Mã trùng | 4 | Rỗng | Một đối tượng lỗi JSON, kết thúc bằng LF | Có |
| Lưu trữ tạm không sẵn sàng | 5 | Rỗng | Một đối tượng lỗi JSON, kết thúc bằng LF | Có |
| `--help` | 0 | Văn bản trợ giúp có các cờ đã công bố | Rỗng | Không |

Thông báo usage là ngoại lệ có chủ đích đối với chế độ JSON: nó vẫn là văn bản trợ giúp của bộ phân tích tham số. Bên tiêu thụ phải xem mã thoát trước khi diễn giải đầu ra. Không hứa mọi stderr đều là JSON.

Mã 2 và việc ghi lỗi phân tích tham số vào stderr phù hợp hành vi thông thường của `argparse`; các mã nghiệp vụ 3, 4, 5 là quy ước riêng ở đây. Không nên chụp nguyên văn thông báo usage làm hợp đồng lâu dài vì cách trình bày có thể khác theo cấu hình hoặc phiên bản. [Nguồn: argparse, exit_on_error](https://docs.python.org/3/library/argparse.html#exit-on-error).

### 4.3. Hợp đồng API

Yêu cầu mô tả tĩnh: phương thức `POST`, đường dẫn tương đối `/v1/tasks`, nội dung JSON dạng đối tượng. Không có tên miền hoặc địa chỉ máy chủ.

- `code` và `title` là trường chuỗi bắt buộc.
- `priority` là trường chuỗi tùy chọn; bỏ qua thì lõi dùng `normal`.
- Trường lạ bị từ chối; `status` và `created_at` không phải trường nhập.
- Thiếu trường hoặc sai kiểu là `invalid_request`, bị chặn trước lõi.
- Chuỗi có kiểu đúng nhưng vi phạm quy tắc nghiệp vụ là `invalid_task`, do lõi quyết định.

| Tình huống trong lát cắt | HTTP status | Nội dung | Header cần đối chiếu |
|---|---:|---|---|
| Tạo thành công | 201 | Đối tượng công việc | Media type JSON; `Location: /v1/tasks/T-002` với fixture thành công |
| Thiếu trường hoặc sai kiểu trường | 422 | Lỗi `invalid_request` | Media type JSON |
| Dữ liệu nghiệp vụ không hợp lệ | 422 | Lỗi `invalid_task` | Media type JSON |
| Mã trùng | 409 | Lỗi `duplicate_code` | Media type JSON |
| Lưu trữ tạm không sẵn sàng | 503 | Lỗi `storage_unavailable` | Media type JSON |

Ý nghĩa tạo mới của 201, xung đột trạng thái của 409 và nội dung đúng cú pháp nhưng không xử lý được của 422 dựa trên HTTP. Ánh xạ lỗi cụ thể và việc dùng 503 cho tình trạng lưu trữ tạm thời là quyết định thiết kế của ứng dụng, không phải quy tắc tự động của framework. [Nguồn: RFC 9110, 201](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2), [409](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10), [422](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.21), [503](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4).

Các yêu cầu mẫu đều là JSON hợp lệ. Bảng không bao phủ lỗi cú pháp JSON, loại nội dung không hỗ trợ hoặc lỗi ngoài dự kiến; không suy rộng 422 thành mã dùng cho mọi lỗi yêu cầu. Không tự chuyển mọi exception thành `storage_unavailable`.

### 4.4. Một dạng lỗi thống nhất

CLI ở chế độ JSON và API dùng chung biểu diễn lỗi nghiệp vụ:

```json
{"error":{"code":"invalid_task","field":"title"}}
```

Quy ước trong bài: `error.code` luôn là chuỗi ổn định; `error.field` luôn hiện diện, là tên trường hoặc `null`. `DuplicateCode` ánh xạ thành `duplicate_code` với trường `code`; `StorageUnavailable` ánh xạ thành `storage_unavailable` với trường `null`. Lỗi hình dạng yêu cầu của API dùng `invalid_request` cùng trường liên quan.

Không đưa đường dẫn tệp dữ liệu, tên bảng, câu lệnh lưu trữ hoặc thông điệp trình điều khiển vào đối tượng lỗi công khai. Đây là tiêu chí trình bày lỗi của ví dụ, không phải một bài kiểm thử tấn công.

## 5. Tạo bộ fixture nhỏ, tách biệt và có tên

Fixture tốt vừa đủ để phân biệt đúng và sai. Một kho hàng nghìn công việc sẽ làm lý do thất bại khó hiểu hơn mà không giúp kiểm tra quy tắc độ dài tiêu đề.

### 5.1. Các dữ kiện gốc

| Tên fixture | Dữ kiện tổng hợp |
|---|---|
| F-CLOCK | Đồng hồ luôn cho thời điểm UTC `2026-01-15T10:00:00Z` |
| F-EMPTY | Kho không có công việc nào |
| F-EXISTING | Kho có đúng công việc T-001 như khối JSON bên dưới |
| F-VALID | Đầu vào `code=T-002`, `title="  Soạn ghi chú  "`, không truyền `priority` |
| F-WRITE-UNAVAILABLE | Kho thay thế trả `StorageUnavailable` tại thao tác `add`; không mô phỏng dịch vụ thật |
| F-TITLE-80 | Chuỗi gồm đúng 80 chữ `a`, không có khoảng trắng hai đầu |
| F-TITLE-81 | Chuỗi gồm đúng 81 chữ `a`, không có khoảng trắng hai đầu |

Bản ghi gốc F-EXISTING:

```json
{
  "code": "T-001",
  "title": "Đọc đề án",
  "priority": "high",
  "status": "open",
  "created_at": "2026-01-15T09:00:00Z"
}
```

Biểu diễn công khai kỳ vọng E-CREATED khi dùng F-VALID, F-EMPTY và F-CLOCK:

```json
{
  "code": "T-002",
  "title": "Soạn ghi chú",
  "priority": "normal",
  "status": "open",
  "created_at": "2026-01-15T10:00:00Z"
}
```

Trong lõi, `created_at` là giá trị ngày giờ có múi giờ; chuỗi trên là biểu diễn khi xuất dữ liệu. Không so sánh đối tượng ngày giờ với chuỗi rồi kết luận lõi sai.

### 5.2. Quy tắc tái tạo fixture

- Mỗi ca bắt đầu từ một bản trạng thái mới. Ca T-002 không dựa vào việc ca T-001 đã chạy trước.
- F-EXISTING là ảnh dữ liệu đầu vào, không phải một đối tượng kho dùng chung có thể bị sửa giữa các ca.
- Đồng hồ cố định được cấp trực tiếp vào đối tượng cần kiểm tra; không đọc thời gian hiện tại.
- Số lần ghi là nhật ký của kho thay thế trong ca đó, không phải bộ đếm toàn cục.
- Chỉ thay một điều kiện chính trong mỗi ca biên để biết lý do sai nằm ở đâu.

`pytest` có cơ chế fixture và scope; scope mặc định là `function`. Điều này hỗ trợ tổ chức trạng thái theo ca, nhưng người viết vẫn phải tránh trả cùng một đối tượng khả biến dùng chung ngoài fixture. [Nguồn: pytest fixture scopes](https://docs.pytest.org/en/stable/how-to/fixtures.html#fixture-scopes).

## 6. Lập ma trận truy vết hai chiều

Ma trận phải đọc được từ AC sang ca kiểm thử và từ ca kiểm thử về AC. Tên file hoặc số dòng mã không thay thế được quan hệ này.

| AC | Ca ở lõi | Ca CLI | Ca API | Ca adapter lưu trữ | Quan sát quyết định |
|---|---|---|---|---|---|
| AC-01 | U-01, U-02 | C-01 | H-01 | R-01 | Nội dung chuẩn hóa, thời gian cố định, một lần ghi |
| AC-02 | U-03 đến U-09 | C-03 | H-02, H-03, H-06 | Không áp dụng | Lỗi đúng trường, không có yêu cầu ghi |
| AC-03 | U-10 | C-04 | H-04 | R-02 | Không ghi đè F-EXISTING |
| AC-04 | Không áp dụng | C-01 đến C-06 | Không áp dụng | Không áp dụng | Bộ ba mã thoát, stdout, stderr |
| AC-05 | U-11 hỗ trợ nhánh lỗi | Không áp dụng | H-01 đến H-06 | A-03 hỗ trợ ánh xạ lỗi | Status, media type, Location khi tạo mới, cấu trúc lỗi |
| AC-06 | Không đủ bằng chứng | Không áp dụng | Không áp dụng | R-01 đến R-04, A-01 đến A-03 | Ngữ nghĩa cổng và chuyển đổi dữ liệu/lỗi |
| AC-07 | U-01, U-03, U-10 làm mốc | X-01, X-03, X-05 | X-02, X-04, X-06 | Kho trong bộ nhớ | Chiếu về cùng giá trị nghiệp vụ và cùng lỗi |

Quy ước mã: U là đơn vị lõi, C là giao diện CLI, H là giao diện HTTP, R là hợp đồng kho, A là đơn vị ánh xạ adapter, X là đối chiếu xuyên lớp trong bộ nhớ.

“Không áp dụng” nghĩa là trách nhiệm không thuộc ranh giới đó. “Không đủ bằng chứng” nghĩa là ca có liên quan nhưng không thể tự mình chứng minh tiêu chí. Không gộp hai khái niệm này thành một ô trống.

Ví dụ AC-03 cần nhiều bằng chứng bổ sung nhau:

- U-10: lõi không đổi lỗi trùng thành thành công hoặc tự thử thêm lần nữa.
- C-04/H-04: lỗi được trình bày đúng ở hai giao diện.
- R-02: hiện thực kho thực sự giữ bản ghi cũ khi trùng.

Một mock đã được cấu hình báo trùng không thể thay cho dòng R-02 của adapter thực.

## 7. Thiết kế ca đơn vị cho lõi

### 7.1. Ca thành công và các biên nghiệp vụ

| ID | Đầu vào hoặc thay đổi so với F-VALID | Fixture kho | Kết quả kỳ vọng | Yêu cầu ghi |
|---|---|---|---|---:|
| U-01 | F-VALID | F-EMPTY | Task tương ứng E-CREATED | 1 |
| U-02 | `title=F-TITLE-80`, `priority=low` | F-EMPTY | Chấp nhận đủ 80 ký tự, ưu tiên low | 1 |
| U-03 | `title="   "` | F-EMPTY | `InvalidTask(field=title)` | 0 |
| U-04 | `title=F-TITLE-81` | F-EMPTY | `InvalidTask(field=title)` | 0 |
| U-05 | `title=7` | F-EMPTY | `InvalidTask(field=title)` | 0 |
| U-06 | `code="t-002"` | F-EMPTY | `InvalidTask(field=code)` | 0 |
| U-07 | `code="T-02"` | F-EMPTY | `InvalidTask(field=code)` | 0 |
| U-08 | `priority="urgent"` | F-EMPTY | `InvalidTask(field=priority)` | 0 |
| U-09 | `priority=""` | F-EMPTY | `InvalidTask(field=priority)` | 0 |
| U-10 | `code=T-001`, `title="Thay tên"` | F-EXISTING, add báo trùng | `DuplicateCode`; F-EXISTING nguyên vẹn | 1 lần thử, 0 bản ghi mới |
| U-11 | F-VALID | F-WRITE-UNAVAILABLE | `StorageUnavailable`, không thành công giả | 1 lần thử |

Ở U-10 và U-11, “một lần thử ghi” không đồng nghĩa “một lần ghi thành công”. Ở U-11, một stub chỉ báo lỗi không chứng minh trạng thái lưu bền của kho thật sau lỗi. Không thêm khẳng định “chắc chắn chưa lưu” nếu hợp đồng phụ thuộc chưa bảo đảm điều đó.

U-02 kiểm tra một biên độ dài và một nhánh ưu tiên đã công bố. Để bao phủ đầy đủ tập giá trị, danh sách ca còn cần biến thể tiêu đề một ký tự, tiêu đề rỗng, ưu tiên `high` và `normal` truyền tường minh; thêm chúng dưới cùng AC-01/AC-02, không tạo AC mới chỉ vì thêm dữ liệu.

### 7.2. Đặc tả chi tiết một ca

```text
ID: U-01
Liên kết: AC-01
Given:
  kho mới, không có công việc
  đồng hồ F-CLOCK
When:
  tạo từ F-VALID đúng một lần
Then:
  giá trị trả về tương ứng E-CREATED
  kho nhận đúng một Task có title="Soạn ghi chú"
  priority="normal", status="open"
  created_at là thời điểm UTC của F-CLOCK
  không có lần ghi thứ hai
Giới hạn:
  không chứng minh adapter SQL lưu được dữ liệu
```

Các mệnh đề `Then` là **oracle**, tức căn cứ để phân biệt kết quả đúng với sai. Oracle được rút ra từ tiêu chí và fixture, không gọi lại chính hàm chuẩn hóa của sản phẩm để tính “đáp án”. Nếu hàm đó sai, dùng nó ở cả hai phía sẽ che giấu lỗi.

Không kiểm tra từng lời gọi hàm nội bộ như một phần của hợp đồng nếu sản phẩm chỉ hứa kết quả. Số lần yêu cầu ghi trong ví dụ được kiểm tra vì AC-01 đã chốt “chỉ ghi một lần”, không phải vì mọi chi tiết triển khai đều đáng đóng băng.

## 8. Thiết kế ca CLI và API tại đúng ranh giới

### 8.1. CLI: giữ riêng mã thoát, stdout và stderr

Mảng dưới đây là dữ liệu `argv` tổng hợp, không phải lệnh để chạy:

```json
["create", "--code", "T-002", "--title", "  Soạn ghi chú  ", "--json"]
```

| ID | Tình huống | Kết quả kỳ vọng | Quan sát phụ |
|---|---|---|---|
| C-01 | argv trên; ca sử dụng thay thế trả Task E-CREATED | Exit 0; stdout chứa đúng một đối tượng E-CREATED và LF; stderr rỗng | Gọi lõi một lần với tiêu đề gốc; CLI không tự áp dụng quy tắc làm gọn |
| C-02 | Bỏ cặp `--title` và giá trị | Exit 2; stdout rỗng; stderr có usage và `--title` | Không gọi lõi |
| C-03 | Lõi trả `InvalidTask(title)` | Exit 3; stdout rỗng; stderr chứa lỗi invalid_task/title và LF | Không in lời chào trên stdout |
| C-04 | Lõi trả `DuplicateCode` | Exit 4; stdout rỗng; stderr chứa duplicate_code/code và LF | Không biến thành exit 0 |
| C-05 | Lõi trả `StorageUnavailable` | Exit 5; stdout rỗng; stderr chứa storage_unavailable/null và LF | Không có thông điệp phụ thuộc nội bộ |
| C-06 | argv chỉ có `--help` | Exit 0; stdout có trợ giúp; stderr rỗng | Không gọi lõi hoặc kho |

Đối chiếu JSON theo cấu trúc dữ liệu, không theo thứ tự các khóa. Đồng thời kiểm tra số đối tượng và ký tự kết thúc dòng vì chúng thuộc hợp đồng dòng lệnh. Chỉ so sánh JSON đã phân tích mà bỏ qua đoạn văn thừa trên stdout có thể làm bỏ sót lỗi sử dụng trong pipeline.

Khi hiện thực thiết kế ở giai đoạn khác, `pytest` có fixture `capsys` cho stdout/stderr ở mức luồng Python và `capfd` cho mức file descriptor. Bài này chỉ chỉ ra loại quan sát cần có, không tạo tiến trình con. [Nguồn: pytest capture](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html#accessing-captured-output-from-a-test-function).

### 8.2. API: không dừng ở việc có JSON hợp lệ

Yêu cầu H-01 dưới dạng dữ liệu:

```json
{
  "method": "POST",
  "path": "/v1/tasks",
  "json": {"code": "T-002", "title": "  Soạn ghi chú  "}
}
```

| ID | Đầu vào hoặc kết quả lõi thay thế | Kết quả kỳ vọng | Có gọi lõi? |
|---|---|---|---|
| H-01 | Yêu cầu trên; lõi trả Task E-CREATED | 201; body E-CREATED; media type JSON; Location đúng mã T-002 | Có, một lần |
| H-02 | Cùng yêu cầu nhưng thiếu `title` | 422; invalid_request/title | Không |
| H-03 | `title="   "`; lõi trả InvalidTask(title) | 422; invalid_task/title | Có |
| H-04 | Lõi trả DuplicateCode với mã T-001 | 409; duplicate_code/code | Có |
| H-05 | Lõi trả StorageUnavailable | 503; storage_unavailable/null | Có |
| H-06 | `title=7` trong JSON | 422; invalid_request/title | Không |

Các ca còn cần đối chiếu header JSON và dạng lỗi ở mọi nhánh lỗi, không chỉ H-01. Khi kiểm tra media type, có thể tách phần tham số của `Content-Type`; không dùng độ dài body hoặc thứ tự khóa JSON làm đại diện cho hợp đồng.

Hai mệnh đề sau khác nhau và đều có ích:

- H-02 không gọi lõi vì yêu cầu thiếu trường bắt buộc.
- H-03 có gọi lõi, nhưng ở bộ ca lõi tương ứng U-03 không có yêu cầu ghi vì tiêu đề chỉ có khoảng trắng.

Nếu H-03 dùng lõi thay thế thì bản thân H-03 không chứng minh “không ghi kho”. Phải nối nó với bằng chứng lõi hoặc một ca xuyên lớp, thay vì ghi thêm khẳng định không quan sát được.

Tài liệu FastAPI minh họa `TestClient` với đối tượng ứng dụng và việc kiểm tra status cùng body JSON. Đó là gợi ý về công cụ nếu hiện thực bộ đặc tả này sau đó; bài hiện tại không khởi tạo ứng dụng hay gửi request. [Nguồn: FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/#using-testclient).

### 8.3. Đối chiếu xuyên lớp để phát hiện dây nối sai

C-01 và H-01 riêng lẻ có thể cùng đạt trong khi CLI/API lại trỏ nhầm ca sử dụng khi ghép ứng dụng. Vì vậy cần thiết kế thêm:

- **X-01:** CLI thật ở ranh giới trong bộ nhớ, lõi thật, kho trong bộ nhớ và F-CLOCK; dùng F-VALID, đối chiếu E-CREATED cùng trạng thái kho sau thao tác.
- **X-02:** ánh xạ API đến lõi thật, kho trong bộ nhớ và F-CLOCK; cùng dữ kiện, đối chiếu body E-CREATED cùng trạng thái kho.
- **X-03/X-04:** lần lượt qua CLI và API với title chỉ có khoảng trắng; hai kho mới riêng biệt vẫn rỗng; cùng lỗi invalid_task/title, nhưng mã giao diện lần lượt là exit 3 và HTTP 422.
- **X-05/X-06:** lần lượt qua CLI và API với code T-001 trên hai bản sao độc lập của F-EXISTING; cùng lỗi duplicate_code/code, mã giao diện là exit 4 và HTTP 409; cả hai kho giữ nguyên bản ghi gốc.

Mỗi ca dùng kho riêng. Không tạo T-002 qua CLI rồi dùng chính kho đó tạo T-002 qua API để “so sánh thành công”; lần thứ hai phải là lỗi trùng theo hợp đồng.

Phép chiếu tương đương nghiệp vụ chỉ giữ `code`, `title`, `priority`, `status`, `created_at` khi thành công, hoặc cặp `error.code`, `error.field` khi lỗi. Sau phép chiếu, hai giao diện phải bằng nhau. Mã thoát 4 và HTTP 409 không cần bằng nhau về số; chúng biểu đạt cùng lỗi trùng ở hai giao thức khác nhau.

## 9. Hợp đồng adapter: bảo vệ ngữ nghĩa, không chỉ chữ ký

### 9.1. Bộ tình huống chung của cổng

| ID | Trạng thái đầu và thao tác mô tả | Kết quả kỳ vọng theo hợp đồng |
|---|---|---|
| R-01 | Kho rỗng; thêm Task E-CREATED; đọc T-002 | Đọc được đúng năm giá trị đã thêm, kể cả thời gian và Unicode |
| R-02 | F-EXISTING; thêm một Task khác nội dung nhưng code T-001 | DuplicateCode; đọc lại T-001 bằng nguyên bản F-EXISTING |
| R-03 | Kho rỗng; đọc T-009 | None, không phải danh sách rỗng hoặc lỗi lưu trữ |
| R-04 | Thêm T-002 rồi đọc lại nhiều lần | Các giá trị không đổi; không có cách sửa kho qua một Task khả biến được trả về |

Đây là cùng một đặc tả có thể dùng để đánh giá `InMemoryTaskRepository` và `SqlTaskRepository`. Không viết hai “đáp án” khác nhau chỉ vì adapter SQL đang trả chuỗi thời gian còn adapter trong bộ nhớ trả ngày giờ; việc đưa dữ liệu về cùng kiểu của cổng là trách nhiệm adapter.

Ở phạm vi tĩnh hiện tại, R-01 đến R-04 là **yêu cầu bằng chứng**, chưa phải kết quả đạt của hai adapter. Đặc biệt không đánh dấu adapter SQL đạt vì đã điền một fixture đúng vào một kho giả.

### 9.2. Đơn vị chuyển đổi của adapter SQL

Có thể mô tả đầu vào/đầu ra ở ranh giới trình điều khiển mà không kết nối cơ sở dữ liệu:

```json
{
  "row_fixture": {
    "task_code": "T-001",
    "task_title": "Đọc đề án",
    "priority": "high",
    "state": "open",
    "created_utc": "2026-01-15T09:00:00Z"
  },
  "expected_task": {
    "code": "T-001",
    "title": "Đọc đề án",
    "priority": "high",
    "status": "open",
    "created_at": "2026-01-15T09:00:00Z"
  }
}
```

Khóa `expected_task.created_at` trong khối JSON chỉ là ký pháp biểu diễn thời điểm. Đầu ra trong Python vẫn phải là ngày giờ có múi giờ như hợp đồng lõi.

| ID | Dữ kiện tĩnh ở ranh giới adapter | Kết quả kỳ vọng | Không chứng minh được |
|---|---|---|---|
| A-01 | Một hàng theo row_fixture | Chuyển đúng tên trường, Unicode và thời điểm UTC thành Task | Trình điều khiển thật trả đúng kiểu hàng đó |
| A-02 | Sự kiện lỗi tổng hợp được phân loại rõ là trùng khóa code | DuplicateCode; không trả bản ghi thành công giả | Ràng buộc duy nhất có tồn tại trong cơ sở dữ liệu thật |
| A-03 | Sự kiện lỗi tổng hợp được phân loại là phụ thuộc tạm không sẵn sàng | StorageUnavailable, không lộ thông điệp kỹ thuật ra giao diện | Khả năng phục hồi, rollback hoặc trạng thái lưu bền sau lỗi thật |

Tên sự kiện tổng hợp trong A-02/A-03 không phải tên lớp exception của một driver cụ thể. Một triển khai thật cần ánh xạ dựa trên loại lỗi được driver tài liệu hóa, không dựa vào tìm chuỗi “duplicate” trong thông điệp và không bắt mọi lỗi thành `DuplicateCode`.

### 9.3. Chữ ký đúng chưa phải hành vi đúng

Kho giả có thể nhận đúng phương thức `add(task)` nhưng âm thầm cập nhật khi trùng mã. Khi đó chữ ký phù hợp, còn hợp đồng R-02 đã sai.

`unittest.mock` có `autospec`/`create_autospec` giúp ràng buộc thuộc tính và chữ ký lời gọi. Chúng không tự chứng minh các quy tắc lưu trữ hoặc nghiệp vụ. Cần giữ kiểm tra hành vi riêng; thay đổi chữ ký và thay đổi ngữ nghĩa là hai loại thay đổi khác nhau. [Nguồn: Python unittest.mock autospeccing](https://docs.python.org/3/library/unittest.mock.html#autospeccing).

Một lỗi điển hình là sửa fake để “giống kết quả kiểm thử đang muốn” thay vì sửa fake theo hợp đồng đã chốt. Khi đó lõi và fake có thể cùng sai nhưng mọi ví dụ đều trông hợp lý.

## 10. Chọn khẳng định ổn định và đọc đúng chỗ còn thiếu

### 10.1. Đối chiếu dữ liệu trước, hình thức sau

| Nên đối chiếu | Không nên dùng để thay thế |
|---|---|
| Năm trường công việc với giá trị cụ thể | Chỉ kiểm tra “kết quả không rỗng” |
| Kiểu lỗi và trường liên quan | Bất kỳ exception nào cũng được |
| Mã thoát, stdout, stderr riêng | Ghép stdout và stderr rồi tìm một từ |
| Status, body, header cần thiết | Chỉ kiểm tra status dưới 500 |
| Bản ghi cũ giữ nguyên khi mã trùng | Chỉ kiểm tra số bản ghi không tăng |
| Nội dung hàng được đổi thành Task đúng kiểu | Chỉ kiểm tra hàm mapper đã được gọi |

Một số thuộc tính được so chính xác vì fixture đã cố định, chẳng hạn thời gian. Một số được so theo ngữ nghĩa, chẳng hạn đối tượng JSON không phụ thuộc thứ tự khóa. Không che lỗi bằng cách loại bỏ mọi trường khó so sánh; trước hết xác định trường đó có thuộc lời hứa sản phẩm hay không.

### 10.2. Những khe hở ma trận cần chỉ ra

- AC-02 chưa đủ nếu chỉ có tiêu đề quá dài mà không có tiêu đề trống hoặc biên hợp lệ.
- AC-03 chưa đủ nếu chỉ mock lỗi ở lõi mà thiếu đặc tả giữ nguyên bản ghi tại kho.
- AC-04 chưa đủ nếu kiểm tra stdout nhưng không kiểm tra stderr và mã thoát.
- AC-05 chưa đủ nếu kiểm tra schema thành công nhưng không kiểm tra Location và phản hồi lỗi.
- AC-06 chưa được xác nhận cho SQL nếu chỉ có A-01 đến A-03 với dữ kiện giả.
- AC-07 chưa đủ nếu chỉ có C-01 và H-01, vì chúng đều thay thế lõi.

Một ma trận đầy ô không tự động đầy bằng chứng. Cần đọc từng ô theo đúng ranh giới thật của nó.

Tỷ lệ bao phủ dòng mã cũng không thay câu hỏi “AC nào chưa có oracle?”. Một dòng ánh xạ lỗi có thể được đi qua mà không có khẳng định nào về mã lỗi công khai. Ngược lại, một tiêu chí đơn giản có thể cần nhiều ca dữ liệu nhưng chỉ đi qua ít dòng mã.

## 11. Tổ chức hồ sơ nghiệm thu mà không phóng đại kết quả

Trong phạm vi bài này, kết quả bàn giao là hồ sơ thiết kế gồm:

1. Bản tiêu chí AC-01 đến AC-07 đã được chốt cho lát cắt.
2. Hợp đồng lõi, kho, CLI và API.
3. Danh mục fixture với trạng thái ban đầu và dữ liệu kỳ vọng.
4. Ma trận truy vết cùng các ca U/C/H/R/A/X.
5. Danh sách giới hạn bằng chứng và phần chưa được xác nhận.

Mỗi dòng hồ sơ nên có các trường: mã ca, AC liên quan, phiên bản hợp đồng, fixture, ranh giới, kỳ vọng, trạng thái bằng chứng và ghi chú khoảng trống.

| Ca minh họa | Trạng thái đúng với bài này | Lý do |
|---|---|---|
| U-01 | Đã thiết kế | Có đầu vào và oracle; chưa thực thi |
| C-01 | Đã thiết kế | Có quy định các luồng và mã thoát |
| R-02 với SQL | Chưa có bằng chứng hiện thực | Fixture và mô tả chưa xác nhận adapter thực |
| X-01 đến X-06 | Đã thiết kế | Có ranh giới xuyên lớp trong bộ nhớ; chưa thực thi |

Ở giai đoạn có báo cáo thực thi riêng, cần phân biệt “đạt”, “không đạt”, “không được thực thi” và “bị chặn”. Một ca không được thực thi không phải một ca đạt. Tài liệu này không tạo báo cáo đó.

Đối chiếu tĩnh có thể phát hiện mâu thuẫn ngay: nếu hợp đồng CLI nói lỗi mã trùng có exit 4 nhưng bảng nghiệm thu ghi exit 0, hồ sơ chưa sẵn sàng để hiện thực. Cách xử lý là sửa tài liệu theo quyết định sản phẩm đã được duyệt, không sửa đáp án tùy theo hành vi hiện tại của mã nguồn.

Đồ án lớn còn cần bằng chứng riêng cho gói cài đặt, khai báo phụ thuộc, entry point CLI, cấu hình môi trường, migration, máy chủ WSGI/ASGI và vòng đời tài nguyên nếu có. Không có hàng nào trong ma trận hiện tại chứng minh các phần đó đã đúng. Nêu rõ khoảng trống giúp nghiệm thu trung thực mà vẫn giữ bài học tập trung.

## Sản phẩm mẫu: hồ sơ nghiệm thu tĩnh đầu-cuối

**Bối cảnh và đầu vào.** Nhóm Sổ Việc Nhỏ cần duyệt thiết kế tạo công việc trước khi hiện thực kiểm thử. Hồ sơ mẫu mang nhãn hợp đồng `SVN-CT-01`, dùng F-VALID, F-CLOCK và hai ảnh F-EMPTY độc lập cho hai cửa vào. Không có tiến trình, dịch vụ hoặc cơ sở dữ liệu được mở. Đầu vào CLI là mảng `argv` ở C-01; đầu vào API là đối tượng yêu cầu ở H-01, cùng giữ nguyên tiêu đề `"  Soạn ghi chú  "` khi chuyển vào lõi.

**Sản phẩm bàn giao.** Đối tượng B dưới đây là oracle công khai hoàn chỉnh, được chép từ quy tắc sản phẩm chứ không tính bằng hàm của ứng dụng:

```json
{
  "code": "T-002",
  "title": "Soạn ghi chú",
  "priority": "normal",
  "status": "open",
  "created_at": "2026-01-15T10:00:00Z"
}
```

Trong bảng Given–When–Then sau, B luôn chỉ đúng năm giá trị trên. Khi nói Task tương ứng B, trường thời gian là ngày giờ có múi giờ UTC; khi nói body hoặc stdout, thời gian là chuỗi JSON. Mọi hàng đều có trạng thái **Đã thiết kế, chưa thực thi**.

| Dòng hồ sơ | Given: trạng thái và dữ kiện | When: thao tác được mô tả | Then: oracle và tác dụng phụ kỳ vọng | Truy vết |
|---|---|---|---|---|
| CS-01 | Kho rỗng riêng; F-CLOCK; F-VALID | Lõi nhận một lệnh tạo | Trả Task tương ứng B; yêu cầu `add` đúng một lần với Task đó | AC-01; U-01 |
| CS-02 | Ca sử dụng thay thế trả Task tương ứng B | CLI nhận mảng C-01 | Gọi lõi một lần với tiêu đề gốc; exit 0; stdout là đúng một đối tượng B và LF; stderr rỗng | AC-04; C-01 |
| CS-03 | Ca sử dụng thay thế trả Task tương ứng B | API nhận yêu cầu H-01 | Gọi lõi một lần; status 201; body B; `Content-Type: application/json`; `Location: /v1/tasks/T-002` | AC-05; H-01 |
| CS-04 | Kho trong bộ nhớ rỗng riêng | Mô tả thêm Task tương ứng B rồi đọc T-002 | Đọc được đúng năm giá trị B theo kiểu của cổng; không có bản ghi khác trong trạng thái mẫu | AC-06; R-01 |
| CS-05 | Hai kho rỗng độc lập; mỗi nhánh có lõi và F-CLOCK | Mô tả đường CLI và API đến lõi với F-VALID | Mỗi kho chứa đúng một Task tương ứng B; mỗi nhánh yêu cầu ghi một lần; phép chiếu dữ liệu công việc từ stdout và body đều bằng B | AC-01/AC-07; X-01/X-02 |
| CS-06 | Hàng tổng hợp `row_fixture` ở mục 9.2 | Adapter ánh xạ hàng thành Task | Đúng T-001, “Đọc đề án”, high, open và thời điểm UTC 09:00 đã chỉ rõ ở fixture; không lấy thời gian của B thay thế | AC-06; A-01; chỉ ánh xạ tĩnh |

CS-01 đến CS-05 khép kín đường từ lời hứa tạo T-002 đến từng quan sát ở lõi, cửa vào và kho trong bộ nhớ. CS-06 bổ sung phần chuyển đổi của adapter SQL bằng fixture T-001 riêng đã công bố, không trộn bản ghi này vào hai kho rỗng của CS-05. Bộ hồ sơ này cho thấy các kỳ vọng khớp nhau; chưa chứng minh bất kỳ adapter nào đã đạt khi thực thi.

**Nhánh ngoại lệ đầy đủ.** Thay dữ kiện thành `code=T-001`, `title="Thay tên"`, bỏ qua priority; mỗi cửa vào bắt đầu từ một bản sao F-EXISTING riêng. Theo U-10 và R-02, kỳ vọng lõi nhận `DuplicateCode` sau một lần thử thêm, không tự thử lại; bản ghi duy nhất vẫn là T-001, “Đọc đề án”, high, open, `2026-01-15T09:00:00Z`. CLI theo C-04 phải có exit 4, stdout rỗng, stderr là `{"error":{"code":"duplicate_code","field":"code"}}` và LF. API theo H-04 phải có 409, media type JSON và cùng đối tượng lỗi. X-05/X-06 nối các kỳ vọng này ở hai đường trong bộ nhớ. Không đánh dấu R-02 của SQL là đạt chỉ vì stub của U-10 đã được cấu hình báo trùng.

**Vì sao chọn thiết kế này?**

1. Một oracle B chung làm rõ tương đương nghiệp vụ, nhưng vẫn giữ riêng mã thoát CLI và status/header API để không bỏ qua hợp đồng giao diện.
2. Hai trạng thái kho đầu vào độc lập loại bỏ xung đột do thứ tự đối chiếu; nhánh ngoại lệ có fixture riêng nên không vô tình biến ca thành công thành ca trùng.
3. Ghép CS-01, CS-04 và CS-05 phân biệt yêu cầu ghi của lõi, ngữ nghĩa cổng và dây nối xuyên lớp; không bắt một mock chứng minh cả ba.
4. Gắn trạng thái bằng chứng và giới hạn cho từng hàng ngăn hồ sơ thiết kế bị hiểu thành báo cáo đã chạy. AC-06 cho SQL và điều kiện phát hành vẫn là khoảng trống công khai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể trong hồ sơ thiết kế |
|---|---|---|
| Kỳ vọng thành công chỉ ghi “có kết quả” | Oracle quá yếu; sai priority hoặc thời gian vẫn có thể lọt qua | Thay bằng năm trường E-CREATED, số yêu cầu ghi bằng 1 và AC-01; tách kiểu ngày giờ lõi khỏi chuỗi JSON |
| Gộp stdout và stderr rồi chỉ tìm `duplicate_code` | Mất vị trí thông tin và mã kết thúc; CLI có thể in lỗi lên stdout nhưng vẫn bị đánh giá đúng | Ghi đủ C-04: exit 4, stdout rỗng, stderr đúng đối tượng lỗi và LF; không dùng tìm từ làm oracle |
| Cho mọi lỗi API cùng tên `invalid_task` | Lẫn xác thực hình dạng với quy tắc nghiệp vụ; H-06 có thể gọi lõi dù sai kiểu | Ghi H-06 là 422 `invalid_request/title`, không gọi lõi; giữ H-03 là 422 `invalid_task/title` sau lời gọi lõi |
| R-02 chỉ so số bản ghi bằng 1 | Ghi đè không làm tăng số lượng nên vẫn bị bỏ sót | So toàn bộ F-EXISTING sau lỗi: code, title, priority, status và created_at không đổi |
| Cấu hình mock đúng chữ ký rồi đánh dấu SQL đạt AC-06 | `autospec` không bảo đảm tính duy nhất hoặc ánh xạ thực của kho | Chỉ ghi bằng chứng chữ ký ở đơn vị; giữ R-01 đến R-04 của SQL là chưa có bằng chứng hiện thực |
| Lấy cùng một kho cho hai nhánh X thành công | Ca sau phụ thuộc trạng thái ca trước và gặp mã trùng | Chọn hai ảnh F-EMPTY độc lập cho X-01/X-02; dùng F-EXISTING riêng khi đặc tả X-05/X-06 |

## Bài thực hành

### Đề bài

Giữ nguyên Sổ Việc Nhỏ và toàn bộ hợp đồng ở trên. Không viết hay chạy kiểm thử. Mỗi bài là một tình huống độc lập; không mang trạng thái kho từ bài trước sang bài sau. Với mỗi tình huống, ghi AC liên quan, ca còn thiếu hoặc sai, và kết quả kỳ vọng đúng. Bài 1–2 tập trung đọc hợp đồng; bài 3–5 xử lý biên và lỗi; bài 6–7 tổng hợp phạm vi bằng chứng và thiết kế fixture.

1. C-04 ghi exit 0 dù stderr chứa `duplicate_code`.
2. H-01 có body đúng E-CREATED nhưng thiếu Location.
3. Bảng ca hiện có chỉ kiểm tra tiêu đề 81 ký tự bị từ chối; chưa có ca một ký tự được chấp nhận và chưa có chuỗi rỗng.
4. H-06 trả `invalid_task` dù đặc tả yêu cầu kiểu số ở title bị chặn trước lõi.
5. R-02 báo DuplicateCode nhưng lần đọc sau cho tiêu đề “Thay tên”, trong khi số bản ghi vẫn là một.
6. A-02 dùng sự kiện lỗi tổng hợp và đạt kỳ vọng; người viết kết luận adapter SQL đã bảo đảm duy nhất trong cơ sở dữ liệu thật.
7. Đối chiếu X dùng một kho chung: CLI tạo T-002 thành công, sau đó API tạo lại T-002 và được kỳ vọng cũng thành công.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. Vi phạm AC-03/AC-04. C-04 cần exit 4, stdout rỗng, stderr là đối tượng duplicate_code/code kết thúc bằng LF. Exit 0 báo thành công nên không thể chấp nhận chỉ vì có tên lỗi trong stderr.
2. Vi phạm AC-05. H-01 cần Location `/v1/tasks/T-002`; body đúng chưa đủ vì Location đã được chốt là một phần hợp đồng tạo mới của ứng dụng.
3. AC-01/AC-02 thiếu biên. Thêm ca title một ký tự, chẳng hạn `"a"`, với kết quả thành công và một lần ghi; thêm ca title rỗng với InvalidTask/title và không ghi. Dùng kho mới cho từng ca. Ca 81 ký tự không chứng minh xử lý đúng cả hai đầu miền giá trị.
4. Vi phạm AC-05. H-06 phải là 422 với invalid_request/title và không gọi lõi. U-05 có thể vẫn kiểm tra phòng vệ kiểu dữ liệu ở lõi nhưng không thay được hợp đồng API.
5. Vi phạm AC-03/AC-06. R-02 phải giữ toàn bộ F-EXISTING, không chỉ giữ số lượng bản ghi: ghi đè nội dung vẫn có thể để lại đúng một bản ghi.
6. Suy luận vượt bằng chứng của AC-06. A-02 chỉ kiểm tra ánh xạ sự kiện giả; trạng thái của ràng buộc và adapter thực vẫn chưa được xác nhận.
7. Bài đối chiếu bị lẫn trạng thái. Với một kho chung, lần tạo thứ hai phải là duplicate_code. Để so sánh hai nhánh thành công của AC-07, dùng hai kho mới tương đương.

</details>

## Câu hỏi tự kiểm tra

1. Một ca CLI có thể vừa là kiểm thử đơn vị vừa bảo vệ hợp đồng không? Vì sao?
2. Oracle khác gì với giá trị mà mock được cấu hình trả về?
3. Vì sao “không áp dụng” và “không đủ bằng chứng” không thể dùng thay nhau trong ma trận?
4. Vì sao JSON được so theo cấu trúc nhưng stdout vẫn phải được kiểm tra ký tự LF và phần văn bản thừa?
5. Stub báo StorageUnavailable có cho phép kết luận dữ liệu chắc chắn chưa được lưu bền không?
6. Khi tỷ lệ bao phủ dòng mã cao, điều gì vẫn có thể thiếu trong hồ sơ nghiệm thu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Có. “Đơn vị” mô tả phạm vi cô lập, còn “hợp đồng” mô tả lời hứa được bảo vệ. Ca CLI cô lập lõi bằng thành phần thay thế vẫn có thể đối chiếu đủ mã thoát và hai luồng đầu ra.
2. Oracle là đáp án độc lập suy từ quy tắc sản phẩm; giá trị trả của mock chỉ là dữ kiện để đặt đối tượng cần kiểm tra vào một tình huống. Cấu hình mock trả B không chứng minh lõi thật tạo được B.
3. “Không áp dụng” loại một ranh giới khỏi trách nhiệm tiêu chí; “không đủ bằng chứng” ghi nhận quan hệ có liên quan nhưng chưa xác nhận được. Đổi chỗ chúng sẽ che khoảng trống cần giải quyết, chẳng hạn AC-06 với SQL.
4. Thứ tự khóa JSON không đổi ý nghĩa đối tượng, nhưng phần văn bản ngoài đối tượng và thiếu LF có thể phá hợp đồng đầu ra dòng lệnh. Hai phép đối chiếu bảo vệ hai thuộc tính khác nhau.
5. Không. Stub chỉ chứng minh cách đối tượng nhận xử lý lỗi; nó không cung cấp sự kiện lưu bền thực tế hay bảo đảm rollback. Trạng thái sau lỗi phải được giới hạn theo hợp đồng phụ thuộc và bằng chứng riêng.
6. Có thể thiếu oracle cho AC, nhánh lỗi, header hoặc ngữ nghĩa adapter. Đi qua dòng mã không đồng nghĩa quan sát đúng kết quả đã hứa; ma trận phải nêu các khoảng trống đó.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi AC-01 đến AC-07 có liên kết đến ít nhất một ca phù hợp; các ô không áp dụng và chưa đủ bằng chứng được phân biệt.
- [ ] Mỗi ca mô tả rõ trạng thái đầu, đầu vào, ranh giới, thành phần thay thế, oracle và trạng thái bằng chứng.
- [ ] Ca thành công chỉ rõ đủ năm trường Task, kiểu thời gian tại lõi và dạng chuỗi UTC khi xuất JSON.
- [ ] Các biên title rỗng, một ký tự, 80 và 81 ký tự có kỳ vọng riêng; dữ liệu sai không yêu cầu ghi kho.
- [ ] Các ca CLI chốt riêng exit, stdout, stderr và LF; ca thiếu cờ hoặc help không gọi lõi.
- [ ] Các ca API chốt status, body, media type và Location khi tạo; phân biệt lỗi kiểu trước lõi với lỗi nghiệp vụ trong lõi.
- [ ] Mã trùng đi cùng oracle giữ nguyên toàn bộ F-EXISTING, không chỉ số bản ghi; một lần thử thêm không bị ghi thành một lần ghi thành công.
- [ ] Mỗi nhánh đối chiếu xuyên lớp có ảnh kho riêng và cùng F-CLOCK; không dựa vào thứ tự ca.
- [ ] Ánh xạ lỗi adapter dùng sự kiện tổng hợp đã phân loại; lỗi công khai không chứa chi tiết nội bộ phụ thuộc.
- [ ] Hồ sơ ghi rõ chưa thực thi, chưa xác nhận SQL và chưa xác nhận đóng gói/triển khai; không biến kỳ vọng tĩnh thành dấu đạt phát hành.

## 12. Chốt lại bản đồ bằng chứng

Một hồ sơ kiểm thử có ích cho nghiệm thu cần nối được chuỗi sau:

```text
Lời hứa sản phẩm
  → tiêu chí có thể quan sát
  → hợp đồng tại ranh giới
  → fixture độc lập
  → oracle cụ thể
  → ca kiểm thử truy vết được
  → bằng chứng đúng phạm vi và khoảng trống được nói rõ
```

Trong ứng dụng Python có nhiều cửa vào, lõi giữ quy tắc nghiệp vụ; CLI/API giữ cách chuyển đổi và trình bày; adapter lưu trữ giữ ngữ nghĩa của cổng. Đối chiếu tốt làm rõ cả ba trách nhiệm này và không dùng một thành phần giả để xác nhận thay cho thành phần thật. Kết thúc bài, người học có một bản thiết kế kiểm thử có thể xem xét độc lập, chưa phải lời khẳng định ứng dụng đã chạy đúng hoặc đủ điều kiện phát hành.

## Tài liệu tham khảo

1. [Python: unittest](https://docs.python.org/3/library/unittest.html)  
   Tra cứu khái niệm test case, fixture và cách diễn đạt khẳng định cho một tập đầu vào xác định.
2. [Python: argparse, exit_on_error](https://docs.python.org/3/library/argparse.html#exit-on-error)  
   Đối chiếu hành vi thông thường của lỗi phân tích tham số: thông báo trên stderr và mã thoát 2; không suy ra các mã nghiệp vụ riêng.
3. [Python: unittest.mock, Autospeccing](https://docs.python.org/3/library/unittest.mock.html#autospeccing)  
   Tra cứu giới hạn API và chữ ký của mock để phân biệt bằng chứng chữ ký với bằng chứng hành vi của adapter.
4. [pytest: Fixture scopes](https://docs.pytest.org/en/stable/how-to/fixtures.html#fixture-scopes) và [Capturing stdout/stderr](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html#accessing-captured-output-from-a-test-function)  
   Tra cứu vòng đời trạng thái theo ca và khác biệt giữa quan sát luồng Python với file descriptor; bài chỉ dùng chúng làm căn cứ thiết kế.
5. [FastAPI: Testing](https://fastapi.tiangolo.com/tutorial/testing/#using-testclient)  
   Tham khảo ranh giới ứng dụng cùng cách đối chiếu status và body JSON trong tài liệu chính thức; không khởi tạo TestClient trong bài này.
6. [IETF RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)  
   Tra cứu Location và ý nghĩa các mã 201, 409, 422, 503 tại các mục 10.2.2, 15.3.2, 15.5.10, 15.5.21, 15.6.4; dạng lỗi cụ thể vẫn là quy ước của Sổ Việc Nhỏ.
