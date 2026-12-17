# Hoàn thành đồ án tổng hợp để kết thúc lộ trình đầy đủ và nghiệm thu năng lực phát hành ứng dụng

> **Trọng tâm bài học:** nối yêu cầu, thiết kế, bằng chứng nghiệm thu và quyết định phát hành của cùng một ứng viên Python thành bộ hồ sơ có thể truy xuất. **Nguyên tắc cốt lõi:** chỉ kết luận trong giới hạn bằng chứng đang có; khi xét quay lui phải bảo toàn giao dịch đã xác nhận, không đánh đồng quay lui mã với phục hồi dữ liệu.

## Mục tiêu học tập

- Lập chuỗi truy xuất từ AC01–AC10 đến hồ sơ E01–E08, tình huống T và khoảng trống bằng chứng tương ứng.
- Đối chiếu F0/F1 để phát hiện mượn trùng, ánh xạ yêu cầu thiếu lượt mượn và cách cộng sai các ca độc lập.
- Phân loại metadata, phụ thuộc đã giải quyết, artifact và kết quả thực thi theo đúng mức chứng cứ.
- Chọn cổng dừng phát hành và giải thích điều kiện tương thích, bảo toàn dữ liệu của RB-01.
- Soạn biên bản tách rõ nghiệm thu hồ sơ học tập với quyết định NO-GO phát hành thật.

Đồ án kết thúc lộ trình **PYTHON_APPLICATION_DEVELOPMENT** cần nối được công cụ dòng lệnh, dịch vụ web, dữ liệu, phụ thuộc, tác vụ nền, kiểm thử và gói phát hành thành một sản phẩm có thể bàn giao. Người tiếp nhận phải biết ứng dụng làm gì, bản nào đang được xét, căn cứ nào hỗ trợ kết luận và khi nào phải dừng phát hành.

Bài này dùng **một đồ án giả lập trên hồ sơ**. Toàn bộ ứng dụng, dữ liệu, mã hồ sơ và kết cục tình huống bên dưới đều do bài học dựng nên; nhóm học tập giả định sở hữu ứng dụng và dữ liệu đó. Không có người dùng, chữ ký nghiệm thu hay môi trường vận hành thật.

> Phạm vi thực hành: chỉ đọc, lập luận và hoàn thiện hồ sơ tĩnh. Không tạo ứng dụng, chạy mã, cài gói, build, chạy kiểm thử, kích hoạt CI, triển khai, khôi phục dữ liệu, lấy bí mật hay gửi yêu cầu đến dịch vụ. Các tên đường dẫn, giao diện và đoạn cấu hình là mô tả trong tài liệu, không phải tài nguyên đã tồn tại. Nghiệm thu bài tập hồ sơ không chứng nhận ứng dụng đã phát hành hoặc năng lực vận hành đã được kiểm chứng thực tế.

## 1. Bối cảnh và điều kiện đầu vào

Sau bài này, người học cần trình bày được một chuỗi có thể kiểm tra:

**Nhu cầu → phạm vi → thiết kế → tiêu chí chấp nhận → tình huống và bằng chứng → quyết định bàn giao/phát hành → phương án quay lui.**

Các năng lực cần thể hiện:

- Giữ cùng quy tắc nghiệp vụ giữa CLI và API, thay vì xây hai ứng dụng có cách tính khác nhau.
- Giải thích lựa chọn môi trường, phụ thuộc, cơ sở dữ liệu và giao thức máy chủ.
- Chỉ rõ thành công nghiệp vụ, lỗi đầu vào, lỗi lưu trữ và lỗi tác vụ nền khác nhau ở đâu.
- Định danh chính xác ứng viên phát hành và phát hiện hồ sơ trộn nhiều phiên bản.
- Phân biệt kế hoạch kiểm thử, kết quả tình huống hư cấu và kết quả thực thi thật.
- Quyết định không phát hành khi thiếu bằng chứng thiết yếu, dù màn trình bày chức năng có vẻ thuyết phục.
- Bàn giao đủ ngữ cảnh để người khác tiếp nhận mà không phải đoán ý người viết.

Kiến thức đầu vào gồm hàm và module Python, xử lý lỗi, CLI, HTTP/JSON, giao dịch dữ liệu, môi trường ảo, phụ thuộc, kiểm thử và đóng gói. Nếu chưa giải thích được một mắt xích, ghi rõ khoảng trống trong hồ sơ; không thay bằng một nhãn “đã hoàn thành”.

## 2. Đề bài tổng hợp: Kệ Sách Nội Bộ

### 2.1. Phiếu phạm vi E01

| Trường | Nội dung giả lập đã chốt |
| --- | --- |
| Mã đồ án | CAP-KS-01 |
| Chủ sở hữu | Nhóm học tập KS, vai trò hư cấu `OWNER-KS` |
| Vấn đề | Theo dõi bản sách đang có sẵn và lượt mượn đang mở trong một tủ sách nhỏ |
| Người sử dụng | Thủ thư giả lập; người chỉ đọc báo cáo giả lập |
| Kênh sử dụng | API tạo lượt mượn và xem trạng thái; CLI chỉ đọc báo cáo tổng hợp |
| Dữ liệu | Mã sách, mã bản sách, mã người mượn tổng hợp; không có thông tin cá nhân |
| Quy mô thiết kế | Một nơi lưu dữ liệu SQLite, một luồng ghi nghiệp vụ tại một thời điểm; không cam kết phục vụ tải lớn |
| Tác vụ nền | Tạo bản tổng hợp phụ trợ có thể tính lại; không quyết định một lượt mượn có thành công hay không |
| Ứng viên đang xét | `C1`, phiên bản dự kiến `1.0.0rc1`, schema `S1` |
| Bản trước để phân tích quay lui | `B0`, phiên bản giả định `0.9.0`, cũng đọc/ghi schema `S1` |
| Dạng bàn giao trong bài | Một bộ hồ sơ tĩnh, có mã tham chiếu và quyết định rõ ràng |

Trong bài, “bản sách” là một cuốn cụ thể, không phải một đầu sách. Hai bản cùng đầu sách có thể có trạng thái mượn khác nhau.

**Trong phạm vi:** xem tồn sách, tạo lượt mượn, nhận lại kết quả của cùng yêu cầu, báo cáo CLI, mô tả ranh giới quyền, xử lý lỗi, hồ sơ môi trường/phụ thuộc, hợp đồng gói và máy chủ, kế hoạch kiểm thử, ghi chú phát hành và quay lui.

**Ngoài phạm vi:** thanh toán, gửi email/SMS, thu thập người dùng thật, đăng nhập với nhà cung cấp thật, nhiều chi nhánh, nhiều máy ghi đồng thời, công khai Internet, thử tải, đánh giá bảo mật thực tế và mọi thao tác vận hành. Trả sách là tính năng tương lai, không được ngầm tính là đã có.

### 2.2. Quy ước đọc hồ sơ

- `ACxx`: tiêu chí chấp nhận của đồ án.
- `Exx`: một hồ sơ tĩnh nằm ngay trong bài này.
- `Txx`: tình huống phân tích, chưa phải một ca kiểm thử đã chạy.
- `Dxx`: lỗi hoặc khoảng trống được ghi nhận.
- `F0`, `F1`: trạng thái dữ liệu tổng hợp được định nghĩa ở mục 6.
- `DOC-OK`: phần mô tả có đủ căn cứ để đối chiếu trên giấy.
- `NOT-EXECUTED`: chưa có quan sát từ thực thi; không được đổi nhãn thành `PASS`.

Mỗi hồ sơ dưới đây thuộc bộ `CAP-KS-01/C1/DOC-r1`, trừ nơi ghi rõ bản đối chứng `C0` hoặc bản trước `B0`. Thứ tự các sự kiện là thứ tự logic giả lập, không phải mốc thời gian hệ thống đã ghi nhận.

## 3. Hợp đồng nghiệm thu trước khi xem kết quả

Một tiêu chí tốt chỉ rõ đối tượng, điều kiện đầu vào, kết quả cần có và dấu hiệu không đạt. “API hoạt động tốt” không đủ để người tiếp nhận ra quyết định.

| Mã | Điều phải chứng minh trên hồ sơ | Đạt khi | Không đạt khi | Tham chiếu |
| --- | --- | --- | --- | --- |
| AC01 | Phạm vi có ranh giới và chủ sở hữu | Biết chức năng nào được xét, dữ liệu thuộc ai, việc nào không làm | Ngầm thêm dữ liệu/người dùng thật hoặc tuyên bố vận hành | E01 |
| AC02 | CLI và API dùng chung ý nghĩa dữ liệu | Hai kênh cùng hiểu bản sách có sẵn và lượt mượn đang mở | CLI tự trừ tồn theo một quy tắc khác | E02, E04, T01–T02 |
| AC03 | Quy tắc dữ liệu không tạo mượn trùng | Một bản sách có tối đa một lượt mượn đang mở | Có hai lượt mượn mở cho cùng bản sách | E04, T05, T11 |
| AC04 | Yêu cầu lặp không tạo tác dụng phụ lặp | Cùng mã và cùng nội dung trả lại lượt mượn cũ; đổi nội dung bị từ chối | Tạo thêm lượt mượn hoặc tái sử dụng mã cho nội dung khác | E02, T03–T04, T10 |
| AC05 | Đầu vào, quyền và lỗi lưu trữ có hợp đồng | Mã lỗi, tác dụng phụ và trạng thái sau lỗi đều rõ | Báo thành công khi chưa commit hoặc tin quyền trong body | E02, T06–T10, T13–T14 |
| AC06 | Tác vụ nền không phá giao dịch nghiệp vụ | Báo cáo phụ trợ lỗi không hủy lượt mượn đã commit; có dấu hiệu báo cáo cũ | Hứa tác vụ trong tiến trình luôn hoàn tất | E02, T12 |
| AC07 | Môi trường và gói được định danh trung thực | Phân biệt metadata, bộ phụ thuộc đã giải quyết, artifact và môi trường | Coi khoảng phiên bản là khóa phụ thuộc hoặc bịa hash | E03 |
| AC08 | Kế hoạch kiểm thử truy được về yêu cầu | Mỗi rủi ro chính có dữ kiện, kết quả mong đợi và nguồn quan sát cần thu | Chỉ có tổng số ca “xanh” không biết kiểm tra điều gì | E05 |
| AC09 | Phát hành có điều kiện dừng và quay lui | Xác định tương thích schema, giữ dữ liệu mới, quyền quyết định và điểm dừng | Chỉ ghi “quay về bản cũ”, bỏ qua dữ liệu | E06, E07 |
| AC10 | Bàn giao cho phép ra quyết định đúng mức | Người nhận biết hồ sơ nào là giả lập và vì sao chưa được phát hành thật | Dùng nghiệm thu học tập làm giấy phép vận hành | E08 |

Đối với bài tập, AC01–AC10 đánh giá **chất lượng phân tích và tính nhất quán của tài liệu**. Trong một dự án thật, các tiêu chí chức năng và vận hành còn cần bằng chứng thực thi hợp lệ. Hai mức đánh giá không thay thế nhau.

## 4. E02: thiết kế nối CLI, API, dữ liệu và tác vụ nền

### 4.1. Ranh giới trách nhiệm

```text
CLI báo cáo ──────────┐
                     ├── Dịch vụ nghiệp vụ ── Kho dữ liệu SQLite
API và kiểm tra quyền┘          │
                                └── Sau commit: gợi ý tạo báo cáo phụ trợ

Cấu hình → kiểm tra hợp lệ trước khi sẵn sàng phục vụ
Lỗi/nhật ký → mã yêu cầu, mã lỗi, nhãn phiên bản; không chứa bí mật
```

Sơ đồ dưới đây bổ sung đường đi dữ liệu và nhánh lỗi của cùng thiết kế. Mọi mũi tên chỉ biểu diễn quan hệ trên hồ sơ, không phải dấu vết thực thi.

```mermaid
flowchart TD
    CFG["Cấu hình được mô tả"] --> VALID{"Cấu hình hợp lệ?"}
    VALID -->|Không| STOP["Không sẵn sàng; CONFIG_INVALID"]
    VALID -->|Có| CLI["CLI chỉ đọc báo cáo"]
    VALID -->|Có| API["API kiểm tra danh tính và quyền"]
    CLI --> SVC["Dịch vụ nghiệp vụ chung"]
    API --> SVC
    SVC --> REPO["Kho dữ liệu: biên giao dịch và ràng buộc"]
    REPO --> DB["SQLite: dữ liệu đã commit"]
    DB --> RESULT["Kết quả theo hợp đồng"]
    DB --> REPORT["Báo cáo phụ trợ sau commit"]
    REPORT --> FRESH{"Báo cáo cập nhật?"}
    FRESH -->|Không| STALE["STALE hoặc UNKNOWN; giữ lượt mượn"]
    FRESH -->|Có| VIEW["Số tổng hợp có nhãn nguồn"]
```

Các thành phần dự kiến được mô tả bằng tên logic:

| Thành phần | Trách nhiệm | Điều không được làm |
| --- | --- | --- |
| `kesach.cli` | Nhận lựa chọn báo cáo, định dạng kết quả, quy định stdout/stderr và mã thoát | Sửa dữ liệu mượn sách |
| `kesach.api` | Kiểm tra hợp đồng HTTP, nhận ngữ cảnh quyền đã xác thực, ánh xạ lỗi nghiệp vụ | Tin trường `role` do người gửi tự khai trong JSON |
| `kesach.service` | Quy tắc mượn sách, tính nhất quán, nhận diện yêu cầu lặp | Phụ thuộc cách trình bày CLI hay HTTP |
| `kesach.repository` | Biên giao dịch, ràng buộc dữ liệu, truy vấn có tham số | Ghép giá trị đầu vào vào chuỗi SQL |
| `kesach.report` | Tổng hợp dữ liệu đã commit, gắn phiên bản nguồn dữ liệu | Trở thành nguồn sự thật của trạng thái mượn |
| `kesach.settings` | Kiểm tra cấu hình bắt buộc, báo lỗi cấu hình rõ ràng | Âm thầm tạo cơ sở dữ liệu rỗng khi cấu hình sai |

Tài liệu `sqlite3` của Python khuyến nghị dùng placeholder để truyền giá trị vào truy vấn thay vì định dạng chuỗi SQL. Đây là yêu cầu thiết kế của lớp kho dữ liệu, không phải kết luận rằng mã ứng dụng đã đáp ứng. [Python 3.12: SQL placeholders](https://docs.python.org/3.12/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries).

### 4.2. Hợp đồng chức năng C1

Các tên API dưới đây chỉ là định danh hợp đồng; không có URL đang chạy và không gửi yêu cầu nào.

| Giao diện | Đầu vào mô tả | Đầu ra hoặc lỗi theo thiết kế |
| --- | --- | --- |
| CLI `kesach report` | Không cần bí mật; đọc một ảnh chụp nhất quán của trạng thái đã commit | Báo tổng số bản sách, số đang mượn, số có sẵn; thành công dùng mã thoát `0` |
| CLI thiếu cấu hình dữ liệu | Không xác định được nguồn dữ liệu đã duyệt | Không in báo cáo “0 sách”; stderr có `CONFIG_INVALID`, mã thoát `2` |
| API `GET /copies` | Vai trò `reader` hoặc `librarian` trong ngữ cảnh xác thực giả lập | `200`, danh sách bản sách theo `copy_id` tăng dần |
| API `POST /loans` | `request_id`, `copy_id`, `member_id`; vai trò `librarian` | `201` và `loan_id` sau commit khi tạo mới |
| Nhận lại yêu cầu cũ | Cùng `request_id`, cùng `copy_id`, cùng `member_id` | `200`, cùng `loan_id`, không ghi thêm lượt mượn |
| Mã yêu cầu bị dùng cho nội dung khác | Cùng `request_id`, khác bản sách hoặc người mượn | `409`, `REQUEST_ID_CONFLICT` |
| Bản sách đang có lượt mượn mở | Mã yêu cầu mới nhưng bản sách không có sẵn | `409`, `LOAN_ACTIVE` |
| Thiếu trường bắt buộc | Chẳng hạn thiếu `copy_id` | `422`, `INPUT_INVALID` theo hợp đồng ứng dụng |
| Bản sách không tồn tại | `copy_id` không có trong fixture | `404`, `COPY_NOT_FOUND` |
| Thiếu ngữ cảnh xác thực | Không có chủ thể giả lập | `401`, `AUTH_REQUIRED` |
| Có danh tính nhưng thiếu quyền ghi | Vai trò `reader` tạo lượt mượn | `403`, `FORBIDDEN` |
| Lưu trữ tạm thời không sẵn sàng | Lỗi trước commit hoặc không lấy được quyền ghi theo chính sách | `503`, `STORAGE_UNAVAILABLE`; không trả `loan_id` mới như một thành công |

Mã lỗi và mã thoát trong bảng là **quyết định riêng của đồ án**. Chúng không tự xuất hiện chỉ vì dùng một framework. Hồ sơ phải nêu cả thứ tự xử lý: kiểm tra danh tính/quyền, kiểm tra cấu trúc đầu vào, kiểm tra yêu cầu lặp, rồi mới xét tạo lượt mượn trong giao dịch. Nếu khóa cũ khớp nội dung, trả kết quả cũ trước khi từ chối vì bản sách hiện đã được mượn bởi chính yêu cầu đó.

Nguồn cung cấp danh tính xác thực thật chưa tồn tại trong bài. `reader` và `librarian` chỉ là fixture để phân tích ranh giới quyền, không phải thông tin đăng nhập hay cơ chế xác thực có thể triển khai.

### 4.3. Vì sao chọn ASGI và giới hạn của tác vụ nền

Phương án thiết kế chọn FastAPI và máy chủ ASGI Uvicorn. FastAPI là framework ASGI; chương trình máy chủ và máy tính chạy chương trình đó là hai đối tượng khác nhau. Hồ sơ bàn giao phải ghi giao thức và đối tượng ứng dụng dự kiến `kesach.api:app`, không chỉ ghi “chạy Python”. Không dùng chế độ tự nạp lại mã phát triển làm cấu hình phát hành. [FastAPI: máy chủ ASGI và chế độ reload](https://fastapi.tiangolo.com/deployment/manually/#asgi-servers).

WSGI có giao diện gọi đồng bộ; ASGI dùng mô hình bất đồng bộ với `scope`, `receive`, `send`. Đây là khác biệt giao diện giữa ứng dụng và máy chủ, không phải lời bảo đảm ứng dụng sẽ nhanh hơn. Việc chọn ASGI không tự biến thao tác SQLite đồng bộ thành không chặn. Phương án C1 cần đặt thao tác đồng bộ ở biên xử lý phù hợp, không giữ thao tác chặn kéo dài trong vòng lặp sự kiện. [ASGI: Introduction](https://asgi.readthedocs.io/en/latest/introduction.html).

Trong C1, lượt mượn phải commit xong trước khi báo thành công. Công việc nền chỉ tạo báo cáo phụ trợ từ dữ liệu đã commit. FastAPI cho phép bố trí tác vụ sau khi trả phản hồi và lưu ý công việc nền nặng có thể cần công cụ riêng. [FastAPI: Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/).

**Giới hạn được chấp nhận trong thiết kế:** không coi công việc trong cùng tiến trình là hàng đợi bền vững. Nếu tiến trình kết thúc, báo cáo có thể chưa được cập nhật. Người đọc phải thấy nhãn báo cáo `STALE` hoặc `UNKNOWN`, không được đọc số cũ như số hiện tại. Mất báo cáo phụ trợ có thể xử lý bằng tính lại; mất lượt mượn đã xác nhận thì không được chấp nhận. Nếu yêu cầu đổi thành “mọi công việc phải hoàn tất dù khởi động lại”, phạm vi và kiến trúc phải được xét lại, không chỉ thêm một nhãn retry.

## 5. E03: hồ sơ môi trường, phụ thuộc và danh tính bản phát hành

### 5.1. Không dùng thư mục môi trường làm gói bàn giao

Môi trường ảo giúp cô lập gói của dự án. Tài liệu Python coi môi trường này là có thể tạo lại và không nên sao chép như một thư mục di động. Vì vậy, hồ sơ bàn giao mô tả cách xác định interpreter và phụ thuộc; không coi việc gửi `.venv` là đủ tái tạo ứng dụng. Bài này không tạo môi trường nào. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html).

Phiếu môi trường tĩnh:

| Mục | Giá trị trong hồ sơ C1 | Ý nghĩa và giới hạn |
| --- | --- | --- |
| Dải Python thiết kế | CPython `>=3.12,<3.13` | Chính sách hỗ trợ dự kiến; không xác nhận một bản vá đã chạy |
| Nền tảng mục tiêu mô tả | Linux x86_64, một nơi lưu SQLite thuộc nhóm KS | Giả định thiết kế, không phải máy đã chuẩn bị |
| Phụ thuộc runtime dự kiến | FastAPI, Uvicorn; `sqlite3` thuộc thư viện chuẩn Python | Chưa phải danh sách đầy đủ các phụ thuộc bắc cầu đã giải quyết |
| Phụ thuộc phục vụ chất lượng | pytest | Tách khỏi nhu cầu runtime; không có lần chạy nào |
| Build backend được chọn trên giấy | `setuptools.build_meta` | Chưa có môi trường build hay artifact |
| Cấu hình bắt buộc | Vị trí dữ liệu được duyệt, nhãn môi trường, mức nhật ký | Thiếu cấu hình thì đóng ở trạng thái không sẵn sàng |
| Giá trị nhạy cảm | Không có trong bộ hồ sơ này | Không chèn khóa, mật khẩu hay token mẫu trông như có thể sử dụng |

Với `pyproject.toml`, `[build-system]` mô tả backend/phụ thuộc build; `[project]` chứa metadata dự án. Khai báo lệnh CLI dùng `[project.scripts]`. Dưới đây chỉ là **trích đoạn minh họa**, không phải cấu hình dự án hoàn chỉnh hay chỉ dẫn cài đặt. [PyPA: Writing pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

```toml
# Trích đoạn tĩnh của hợp đồng metadata, chưa dùng để tạo gói.
[project]
name = "kesach-noi-bo"
version = "1.0.0rc1"
requires-python = ">=3.12,<3.13"

[project.scripts]
kesach = "kesach.cli:main"
```

Tên distribution `kesach-noi-bo`, tên module import `kesach` và tên lệnh `kesach` có vai trò khác nhau. Người nhận cần cả ba. Không suy ra tên import từ việc thay dấu gạch nối trong tên gói nếu chưa có hợp đồng của chính dự án.

### 5.2. Phiếu nhận diện ứng viên

| Thuộc tính | Giá trị hồ sơ |
| --- | --- |
| Đồ án, hồ sơ | `CAP-KS-01`, `DOC-r1` |
| Ứng viên, phiên bản metadata | `C1`, `1.0.0rc1` |
| Nhãn nguồn | `SRC-C1`, chỉ là mã tham chiếu hư cấu, không phải Git commit |
| Schema | `S1`; không có migration trong C1 |
| Bộ dữ kiện | `F0` và trạng thái suy ra `F1` |
| Danh mục phụ thuộc | Các nhóm dự kiến ở mục 5.1; chưa có snapshot đã giải quyết |
| Artifact | Chưa tạo; chưa có tên tệp thực tế, kích thước hay checksum |
| Bản vá Python và phiên bản thư viện thực tế | Chưa có quan sát |
| Tình trạng bằng chứng thực thi | `NOT-EXECUTED` |

Một manifest phát hành thật còn phải liên kết được nguồn chính xác, interpreter cụ thể, nền tảng, tập phụ thuộc trực tiếp/bắc cầu đã giải quyết, công cụ build, artifact được kiểm tra, checksum tính từ artifact, schema và cấu hình đã duyệt. Không điền chuỗi ngẫu nhiên thay checksum; không gắn kết quả của một artifact vào artifact khác chỉ vì cùng số phiên bản.

Dải phụ thuộc giải thích cái gì được phép lựa chọn; snapshot phụ thuộc ghi cái gì đã được lựa chọn. Metadata mô tả ý định; bằng chứng thực thi mô tả điều đã được quan sát. Các ô “chưa có” ở đây là cách ghi trung thực phạm vi bài tập và là lý do chặn phát hành thật.

## 6. E04: dữ liệu tổng hợp và bất biến nghiệp vụ

### 6.1. Fixture gốc F0

Tất cả mã trong bảng là mã tổng hợp. Không cần tra cứu nguồn dữ liệu nào khác.

| Bảng logic | Bản ghi F0 |
| --- | --- |
| Sách | `BK01`, tên giả lập “Nhập môn lập trình” |
| Bản sách | `CP01 → BK01`; `CP02 → BK01` |
| Người mượn tổng hợp | `MB01`; `MB02` |
| Lượt mượn | `LN00: CP02, MB02, trạng thái OPEN` |
| Yêu cầu đã thành công | Không có yêu cầu thuộc nhóm `RQ01`–`RQ99` |
| Báo cáo tính từ nguồn dữ liệu | `total_copies=2`, `open_loans=1`, `available_copies=1` |

Ứng dụng suy ra bản sách có sẵn từ việc không có lượt mượn `OPEN`, không duy trì thêm một cột tồn độc lập có thể lệch với bảng mượn.

### 6.2. Bất biến cần bảo vệ

1. Mỗi `copy_id` tham chiếu đúng một bản sách tồn tại; mỗi `member_id` tham chiếu người mượn tổng hợp tồn tại.
2. Một bản sách có nhiều lượt mượn trong lịch sử nhưng tối đa một lượt `OPEN`.
3. `available_copies = total_copies - số bản sách có lượt OPEN`. Với bất biến 2, số bản sách này bằng `open_loans` trong phạm vi hiện tại.
4. Một `request_id` thành công gắn cố định với cặp `(copy_id, member_id)` và một `loan_id`.
5. Ghi nhận mã yêu cầu thành công và tạo lượt mượn nằm trong cùng giao dịch. Nếu giao dịch không commit, cả hai đều không tồn tại.
6. Lỗi tác vụ báo cáo sau commit không làm mất lượt mượn hoặc mã yêu cầu đã thành công.

SQLite phù hợp với phạm vi dữ liệu nội bộ nhỏ vì không cần tiến trình máy chủ cơ sở dữ liệu riêng. Điều đó không loại bỏ nhu cầu thiết kế giao dịch, đóng kết nối hay xử lý tranh chấp ghi. Hồ sơ cần chốt chính sách commit/rollback của driver, không dựa mơ hồ vào mặc định giữa các phiên bản Python. [Python 3.12: sqlite3](https://docs.python.org/3.12/library/sqlite3.html).

Thiết kế C1 yêu cầu ràng buộc dữ liệu cho mã yêu cầu duy nhất và lượt mượn mở duy nhất, cộng với biên giao dịch tại kho dữ liệu. Chỉ kiểm tra “chưa có” trong mã nghiệp vụ rồi ghi ở một bước tách rời không đủ chứng minh tính đúng đắn khi có hai ý định ghi cạnh tranh.

### 6.3. Trạng thái F1 sau một yêu cầu thành công

Yêu cầu giả lập `RQ01` có nội dung `(CP01, MB01)`. Theo hợp đồng C1, nó tạo `LN01`.

| Thuộc tính | F0 | F1 |
| --- | --- | --- |
| Lượt mượn mở | `LN00` | `LN00`, `LN01` |
| Bản ghi mới | Không | `LN01: CP01, MB01, OPEN`; ánh xạ `RQ01 → (CP01, MB01, LN01)` |
| Tổng bản sách | 2 | 2 |
| Đang mượn | 1 | 2 |
| Có sẵn | 1 | 0 |

F1 là kết quả suy luận từ các quy tắc, **không phải ảnh chụp một cơ sở dữ liệu đã chạy**. Mọi tình huống ở mục sau bắt đầu lại từ F0, trừ khi cột đầu vào ghi rõ F1 hoặc một nhánh tiếp nối.

## 7. E05: bộ tình huống và thiết kế bằng chứng kiểm thử

### 7.1. Tình huống tĩnh đầy đủ

Cột cuối ghi kết cục theo hợp đồng để người học đối chiếu. Không cột nào là kết quả đo hay nhật ký kiểm thử thật.

| Mã | Trạng thái và dữ kiện đầu vào | Kết quả phải có theo C1 | Trạng thái dữ liệu sau cùng |
| --- | --- | --- | --- |
| T01 | F0; yêu cầu báo cáo CLI chỉ đọc | Mã thoát `0`; tổng 2, đang mượn 1, có sẵn 1 | F0 không đổi |
| T02 | F0; thủ thư; `RQ01, CP01, MB01` | `201`, `LN01`, chỉ sau commit | F1 |
| T03 | F1; gửi lại đúng nội dung RQ01 | `200`, vẫn `LN01`; không tạo lượt mới | F1 |
| T04 | F1; RQ01 nhưng đổi người mượn sang MB02 | `409`, `REQUEST_ID_CONFLICT` | F1 |
| T05 | F0; thủ thư; `RQ02, CP02, MB01` | `409`, `LOAN_ACTIVE` | F0; không ghi RQ02 thành công |
| T06 | F0; thủ thư; thiếu `copy_id` | `422`, `INPUT_INVALID` | F0 |
| T07 | F0; không có ngữ cảnh xác thực; yêu cầu mượn hợp lệ | `401`, `AUTH_REQUIRED` | F0 |
| T08 | F0; vai trò reader; yêu cầu mượn hợp lệ | `403`, `FORBIDDEN` | F0 |
| T09 | F0; thủ thư; `RQ09, CP99, MB01`; CP99 không tồn tại | `404`, `COPY_NOT_FOUND` | F0 |
| T10 | F0; RQ01 hợp lệ; tình huống giả định lỗi lưu trữ trước commit | `503`, `STORAGE_UNAVAILABLE`; không có LN01 và không có ánh xạ RQ01 | F0; khi xét lại RQ01 sau khi hết lỗi, có thể tạo đúng một lượt |
| T11 | F0; hai ý định khác mã yêu cầu cùng mượn CP01; xét mọi điểm xen kẽ logic ở biên giao dịch | Tối đa một ý định commit thành công; ý định còn lại nhận xung đột nghiệp vụ hoặc lỗi lưu trữ tạm thời theo vị trí tranh chấp | Chỉ thêm một lượt OPEN cho CP01; không được suy ra đã kiểm chứng đồng thời |
| T12 | Tiếp T02 tại F1; công việc báo cáo phụ trợ không hoàn tất | Thành công nghiệp vụ của T02 vẫn có hiệu lực; báo cáo phụ trợ mang `STALE` hoặc `UNKNOWN` | F1; báo cáo có thể được tính lại từ nguồn |
| T13 | F0; RQ01 hợp lệ; không giành được quyền ghi trong chính sách chờ của thiết kế | `503`, `STORAGE_UNAVAILABLE`; không gắn nhãn thành công | F0; không có RQ01 thành công |
| T14 | Cấu hình không chỉ ra nguồn dữ liệu được duyệt | API chưa sẵn sàng phục vụ; CLI lỗi cấu hình với mã thoát `2` | Không tự tạo một kho dữ liệu rỗng thay thế |
| T15 | Hồ sơ B0 và C1 đều hỗ trợ S1; xét quay lui mã tại F1 | Giữ nguyên dữ liệu F1; B0 phải đọc được LN00, LN01 và ánh xạ RQ01 theo hợp đồng S1 | F1, không phục hồi mù về F0 |

T10 phân tích lỗi được xác định **trước commit**. Một tình huống khác là phản hồi bị mất sau khi giao dịch đã commit: người gọi không biết kết quả, nhưng dữ liệu có thể đã là F1. Khi phân tích tình huống đó, cùng RQ01 phải giúp nhận lại kết quả cũ theo T03; không tạo yêu cầu mới chỉ vì chưa nhận phản hồi. Không đánh đồng “người gọi thấy lỗi” với “giao dịch chắc chắn chưa xảy ra”.

### 7.2. Thiết kế tầng kiểm thử, chưa thực thi

| Tầng dự kiến | Điều cần kiểm tra | Dữ kiện/đối tượng cần cô lập | Bằng chứng thực tế sẽ cần, nhưng chưa có |
| --- | --- | --- | --- |
| Đơn vị nghiệp vụ | Bất biến, cách tính báo cáo, cùng mã khác nội dung | Fixture F0/F1 và phụ thuộc giả lập | Kết quả assertion, định danh ca và nguồn chính xác |
| Tích hợp kho dữ liệu | Giao dịch, ràng buộc duy nhất, rollback, tranh chấp | Cơ sở dữ liệu tổng hợp riêng biệt từng ca | Trạng thái trước/sau, lỗi driver, phiên bản Python/SQLite |
| Hợp đồng CLI | Dữ liệu stdout, lỗi stderr, mã thoát, không ghi | Nguồn dữ liệu được chỉ định rõ | Quan sát đầu ra và xác nhận trạng thái không đổi |
| Hợp đồng API | Quyền, validation, mã HTTP, ánh xạ lỗi | Ngữ cảnh quyền giả lập, kho dữ liệu riêng | Yêu cầu/phản hồi đã che dữ liệu nhạy cảm và trạng thái sau xử lý |
| Tác vụ nền | Ranh giới commit, báo cáo cũ được nhận diện | Tác vụ phụ trợ thất bại theo giả định | Quan sát nghiệp vụ còn đúng khi tác vụ lỗi |
| Gói phát hành | Metadata, import, entry point, dữ liệu đi kèm | Đúng artifact và môi trường cô lập | Định danh artifact, tập phụ thuộc, kết quả trên artifact đó |
| Khả năng quay lui | Tương thích B0/S1 và giữ thay đổi mới | F1, hợp đồng schema và kế hoạch quay lui | Quan sát khôi phục/quay lui được phê duyệt, không phải lời hứa |

pytest hỗ trợ dùng `assert` để đối chiếu giá trị mong đợi. Giá trị trả về `True` từ một hàm kiểm thử không thay thế assertion. Khi viết thiết kế ca, phải nói rõ điều gì được so sánh, không chỉ ghi “không phát sinh exception”. [pytest: Assertions](https://docs.pytest.org/en/stable/how-to/assert.html).

Fixture cho phép chuẩn bị và quản lý vòng đời dữ kiện kiểm thử. Với đồ án này, yêu cầu thiết kế là mỗi ca có trạng thái tổng hợp riêng, không phụ thuộc thứ tự chạy ca khác; trường hợp tiếp nối T02/T12 được ghi rõ là một kịch bản. Đây mới là kế hoạch, không có fixture hoặc bài kiểm thử nào được chạy. [pytest: Fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html).

### 7.3. Mẫu bản ghi bằng chứng trung thực

```text
evidence_id: E05-T10
project: CAP-KS-01
candidate: C1
document_revision: DOC-r1
source_label: SRC-C1 (fictional reference, not a commit)
schema: S1
fixture: F0
case: T10
evidence_kind: STATIC_DESIGN
expected: 503; no LN01; no successful RQ01; state remains F0
actual_execution_result: NOT-EXECUTED
artifact_identity: NOT-CREATED
review_scope: consistency of the written contract only
```

Bản ghi có giá trị vì người đọc biết nó hỗ trợ kết luận nào. Nó không thể hỗ trợ câu “đã kiểm thử rollback thành công”. Một ảnh chụp terminal, một dòng “15 passed” không gắn nguồn/phiên bản/artifact, hoặc một tổng phần trăm coverage cũng chưa tự chứng minh AC03–AC09.

## 8. E06: lỗi, rủi ro và cách đánh giá mức đóng

### 8.1. Bản đối chứng C0 có lỗi giao dịch

C0 là thiết kế hư cấu bị loại, không phải bản đang chạy. Trong C0, người viết dự định lưu ánh xạ RQ01 thành công trước, rồi mới tạo lượt mượn trong một giao dịch khác. Tình huống T10 của C0 có kết cục cho sẵn:

```text
fictional_case: C0/T10
before: F0
intermediate_state: RQ01 recorded as successful; no LN01
scenario_event: loan write does not commit
after_given_by_scenario: RQ01 still present; no LN01
execution: none; this is an invented counterexample
```

Hồ sơ này mâu thuẫn bất biến 5: yêu cầu đã được ghi thành công nhưng không có lượt mượn tương ứng. Chỉ nhìn mã HTTP hoặc chỉ đếm lượt mượn sẽ bỏ sót lỗi. Thiết kế C1 sửa bằng một biên giao dịch chung và chỉ xác nhận sau commit. Sửa mô tả thiết kế chưa phải bằng chứng rằng bản triển khai đã sửa.

| Mã | Vấn đề/rủi ro | Mức ảnh hưởng đối với phát hành | Trạng thái trong bài | Người chịu trách nhiệm giả lập và điều kiện đóng thực tế |
| --- | --- | --- | --- | --- |
| D01 | Mã yêu cầu và lượt mượn không cùng giao dịch ở C0 | Chặn phát hành vì sai tính nhất quán | Đã giải quyết trong mô tả C1; chưa xác minh bằng thực thi | `DEV-KS`; cần bằng chứng T03, T04, T10, T11 trên đúng artifact |
| D02 | Công việc nền có thể mất khi tiến trình kết thúc | Chấp nhận giới hạn chỉ với báo cáo phụ trợ tính lại được | Đã ghi giới hạn, dấu hiệu báo cáo cũ và cách suy ra lại | `OWNER-KS`; phải xét lại nếu công việc trở thành nghiệp vụ bắt buộc |
| D03 | Chưa có artifact, snapshot phụ thuộc hay kết quả thực thi | Chặn mọi kết luận phát hành thật | Mở, đúng phạm vi bài tập | `RELEASE-KS`; chỉ đóng bằng bằng chứng thật ở một nhiệm vụ được phép riêng |
| D04 | Ranh giới quyền mới là fixture, chưa có cơ chế xác thực thật | Chặn sử dụng với người dùng/dịch vụ thật | Mở, ngoài phạm vi thực hành này | `OWNER-KS`; cần thiết kế và kiểm chứng riêng trước khi thay đổi phạm vi |
| D05 | Giả định B0 hỗ trợ đầy đủ S1 chưa được kiểm chứng | Chặn khẳng định quay lui an toàn trong thực tế | Đủ cho suy luận T15, chưa đủ vận hành | `OPS-KS`; cần chứng cứ tương thích và khả năng phục hồi trên dữ liệu phù hợp |

Không đóng D01 chỉ vì đã viết “đã sửa”; không hạ mức D03 bằng cách đổi tên `NOT-EXECUTED` thành “thành công giả lập”. Có thể hoàn tất bài học với các khoảng trống thực tế được nhận diện chính xác. Không thể dùng việc hoàn tất bài học để xóa các khoảng trống đó.

### 8.2. Tín hiệu vận hành cần mô tả trong bàn giao

Hồ sơ C1 dự kiến nhật ký chỉ gồm mã yêu cầu tổng hợp, nhãn phiên bản, loại sự kiện và mã lỗi. Không đưa nội dung xác thực, chuỗi kết nối nhạy cảm hay toàn bộ request body vào ví dụ. Các tín hiệu cần phân biệt gồm lỗi cấu hình, lỗi lưu trữ, xung đột nghiệp vụ và báo cáo phụ trợ chậm/cũ.

Ngưỡng nghiệp vụ là không chấp nhận một trường hợp có hai lượt mượn mở cho cùng bản sách, hoặc xác nhận thành công mà không có dữ liệu đã commit. Không có số liệu độ trễ, tải hay mức sẵn sàng được đo trong bài. Vì vậy, hồ sơ không tuyên bố đáp ứng một SLO hiệu năng.

## 9. E07: gói quyết định phát hành và phương án quay lui

### 9.1. Ghi chú phát hành dự kiến C1

| Trường | Nội dung tĩnh |
| --- | --- |
| Tên bản | Kệ Sách Nội Bộ `1.0.0rc1`, ứng viên C1, chưa phát hành |
| Thay đổi so với B0 trên giấy | Làm rõ nhận lại yêu cầu lặp, biên giao dịch của mã yêu cầu và nhãn báo cáo phụ trợ cũ |
| Tương thích dữ liệu | Giữ S1; không có thay đổi schema trong phạm vi C1 |
| Điểm tích hợp cần biết | Distribution `kesach-noi-bo`; CLI `kesach`; module `kesach`; đối tượng ASGI `kesach.api:app` |
| Giới hạn | Một nơi ghi theo thiết kế; báo cáo nền không bền vững; xác thực chỉ là fixture |
| Bằng chứng kèm theo | E01–E08, T01–T15; chỉ là hồ sơ giả lập |
| Điều chưa có | Artifact, checksum, môi trường được xác minh, kiểm thử thực thi, CI, triển khai và khôi phục thật |
| Quyết định | Đủ để xét bài tập hồ sơ; không được dùng làm phê duyệt phát hành thật |

### 9.2. Các cổng quyết định

Đây là bảng phân tích trách nhiệm và điều kiện, không phải yêu cầu thực hiện thao tác ở bất kỳ môi trường nào.

| Cổng | Điều kiện cần | Phải dừng khi | Vai trò quyết định giả lập |
| --- | --- | --- | --- |
| G1: Chốt phạm vi | E01 và AC01–AC10 được hiểu cùng một cách | Xuất hiện dữ liệu thật hoặc yêu cầu ngoài phạm vi | OWNER-KS |
| G2: Chốt danh tính bản | Nguồn, phụ thuộc, artifact, schema và cấu hình truy được về một ứng viên | Trộn kết quả C0 với C1, thiếu artifact hoặc checksum thật | RELEASE-KS |
| G3: Chất lượng và an toàn dữ liệu | Có bằng chứng hợp lệ cho ca thành công, lỗi, yêu cầu lặp, quyền và giao dịch | Sai bất biến, lỗi chặn còn mở, chỉ có kế hoạch mà không có kết quả cần thiết | REVIEW-KS |
| G4: Khả năng vận hành và quay lui | Chủ sở hữu rõ; tương thích và phục hồi được chứng minh; điều kiện dừng được hiểu | Không biết bảo toàn dữ liệu mới hoặc không có quyền xử lý | OPS-KS và OWNER-KS |
| G5: Quyết định cuối | Đúng phạm vi cho phép, bằng chứng cùng bản, tồn tại phê duyệt hợp lệ | Một cổng bắt buộc chưa đạt | OWNER-KS |

Ở phạm vi bài này, có thể xét G1 và chất lượng mô tả các cổng. G2–G4 chưa có chứng cứ thực tế cần thiết, nên G5 là **NO-GO đối với phát hành thật**. Một quyết định NO-GO đúng căn cứ cũng thể hiện năng lực phát hành: biết lúc nào không nên phát hành.

### 9.3. Hồ sơ quay lui RB-01

**Giả định dùng để phân tích:** C1 và B0 cùng hỗ trợ S1, B0 hiểu được mã yêu cầu và lượt mượn trong F1; không có migration hoặc tác dụng phụ đến dịch vụ ngoài. Nếu một giả định sai, kết luận dưới đây hết hiệu lực.

| Mục | Nội dung RB-01 |
| --- | --- |
| Lý do xem xét | Tình huống giả lập phát hiện ứng viên vi phạm bất biến hoặc không còn đáp ứng hợp đồng bắt buộc |
| Mục tiêu dữ liệu | Không mất lượt mượn đã xác nhận; không nhận một bản sao cũ làm trạng thái mới nhất |
| Mục tiêu thời gian | Mục tiêu học tập giả định là khôi phục chức năng thiết yếu trong 30 phút kể từ quyết định; chưa đo, chưa chứng minh đạt |
| Người quyết định | OWNER-KS; OPS-KS đề xuất dựa trên hồ sơ tương thích và tình trạng dữ liệu |
| Đối tượng có thể quay lui | Mã ứng dụng từ C1 về B0, chỉ khi giả định tương thích S1 còn đúng |
| Đối tượng phải giữ | Dữ liệu đã commit, kể cả LN01/RQ01 trong F1; hồ sơ sự cố và định danh bản |
| Điều không được suy diễn | Có bản sao lưu không đồng nghĩa đã biết phục hồi an toàn; rollback mã không tự hoàn tác dữ liệu |
| Điều kiện dừng | Schema không còn S1, B0 không hiểu trường/trạng thái mới, thiếu nguồn dữ liệu nhất quán hoặc chưa biết các ghi mới |

Trình tự quyết định trên giấy:

1. Ghi nhận lý do dừng xét phát hành, ứng viên, schema và trạng thái dữ liệu liên quan. Không sửa lịch sử bằng chứng.
2. Xác định phạm vi thay đổi sau mốc trước đó. Phân biệt lỗi chỉ ở báo cáo phụ trợ với lỗi dữ liệu nghiệp vụ; T12 không tự là lý do xóa lượt mượn.
3. Xét điều kiện tương thích của B0 với toàn bộ dữ liệu mới. Nếu đúng theo giả định, phương án quay lui mã phải giữ F1 và vẫn nhận lại đúng RQ01.
4. Nếu có thay đổi dữ liệu không tương thích, không kết luận “quay về B0 là xong”. Cần quyết định khác về sửa tiến, chuyển đổi hoặc phục hồi có đối soát. Các việc này nằm ngoài bài và không được thực hiện.
5. Ghi tiêu chí sau quay lui cần được chứng minh: còn LN00/LN01, RQ01 trỏ LN01, không có lượt mở trùng, báo cáo nguồn là 2/2/0, giao diện và quyền vẫn đúng hợp đồng đã chốt.
6. Chỉ người có thẩm quyền mới có thể cho phép mở lại hoạt động trong một tình huống thực tế. Bài này chỉ ghi kết luận suy luận, không có thao tác quay lui hoặc kiểm tra hệ thống nào.

**Ví dụ quan trọng:** F0 có một lượt mượn, F1 có hai. Nếu phục hồi mù một ảnh dữ liệu F0 sau khi đã xác nhận LN01, hệ thống mất một giao dịch nghiệp vụ và mất ánh xạ RQ01. Đó là mất dữ liệu, không phải quay lui thành công. Bản sao SQLite phục vụ phục hồi cũng phải nhất quán theo cơ chế sao lưu phù hợp, không được mặc định một bản chép tệp đang hoạt động là bản sao hợp lệ.

## 10. Sản phẩm mẫu: E08, biên bản bàn giao học tập đã điền

Biên bản sau là một mẫu **hư cấu hoàn chỉnh về thông tin quyết định**, không có hiệu lực phê duyệt hay chữ ký thật.

**Kịch bản đầu-cuối:** bên lập nhận E01 cho CAP-KS-01/C1/S1 với F0 gồm hai bản sách, một lượt mượn mở. T02 suy ra F1 sau khi thêm LN01/RQ01; T03 nhận lại LN01, T12 giữ F1 dù báo cáo phụ trợ lỗi. Bên nhận đối chiếu AC với E02–E06, xét G1–G5 và RB-01 trong E07, rồi lập đầu ra E08 ngay dưới đây. Sản phẩm được bàn giao là quyết định có căn cứ cùng chỉ mục hồ sơ, không phải ứng dụng hay kết quả chạy.

| Trường | Nội dung |
| --- | --- |
| Biên bản | `ACC-KS-C1-DOC-r1` |
| Đối tượng bàn giao | Hồ sơ đồ án CAP-KS-01/C1, không phải phần mềm đang hoạt động |
| Bên lập, bên nhận | Vai trò giả lập DEV-KS và REVIEW-KS |
| Căn cứ phạm vi | E01; ứng dụng/dữ liệu tổng hợp thuộc nhóm học tập giả định |
| Căn cứ thiết kế | E02–E04: ranh giới thành phần, hợp đồng, danh tính bản, F0/F1 và bất biến |
| Căn cứ chất lượng | E05: T01–T15 và loại bằng chứng cần thu; mọi kết quả thực thi là NOT-EXECUTED |
| Lỗi/rủi ro | E06: D01 giải quyết ở thiết kế; D02 là giới hạn có điều kiện; D03–D05 chưa đóng thực tế |
| Phát hành/quay lui | E07: các cổng G1–G5, ghi chú ứng viên và RB-01 |
| Kết luận hồ sơ mẫu | DOC-OK cho việc dùng làm dữ kiện nghiệm thu học tập, nếu người học giải thích đúng AC01–AC10 |
| Kết luận phát hành thật | NO-GO; không có artifact, chứng cứ chạy, xác thực thật hoặc chứng cứ phục hồi |
| Công việc còn lại | Chỉ ghi nhận nhu cầu bằng chứng ở D01, D03–D05; không giao thực thi trong bài này |
| Trách nhiệm tiếp nhận | Người nhận giữ nhãn giả lập, không chuyển NOT-EXECUTED thành PASS, không dùng hồ sơ để xin vận hành thật |
| Tình trạng xác nhận | Mẫu vai trò hư cấu; không có người đã ký hay cam kết thời hạn thực tế |

**Phân tích thiết kế của sản phẩm mẫu:**

1. Gắn biên bản với `CAP-KS-01/C1/DOC-r1` và S1 để người nhận không dùng kết quả của C0 hoặc C2 thay cho ứng viên đang xét; số phiên bản đơn lẻ chưa đủ nhận diện artifact.
2. Tách căn cứ thiết kế E02–E04 khỏi nhu cầu quan sát E05 để một suy luận F0 → F1 không biến thành lời xác nhận đã chạy kiểm thử.
3. Ghi cả DOC-OK và NO-GO để người nhận vẫn nghiệm thu được năng lực phân tích, nhưng không nhầm biên bản học tập là quyền phát hành thật.
4. Liên kết E06 với E07 để D03–D05 còn mở dẫn đến cổng dừng cụ thể, thay vì biến danh sách rủi ro thành phụ lục không ảnh hưởng quyết định.

**Nhánh ngoại lệ:** nếu bên nhận đưa phiếu X2 thuộc C2/S2 vào bộ hồ sơ này, giữ nguyên E08 của C1, ghi rằng bằng chứng không áp dụng cho C2 và dừng ở G2/G4. Không sửa tên C1 thành C2 để hợp thức hóa hồ sơ cũ, cũng không áp dụng RB-01 khi B0 không hiểu S2. Kết luận học tập chỉ hợp lệ khi người nhận chỉ ra được sự không tương thích đó.

### Chỉ mục truy xuất hồ sơ

| Hồ sơ | Vị trí trong bài | Câu hỏi mà hồ sơ trả lời |
| --- | --- | --- |
| E01 | Mục 2 | Đang nghiệm thu cái gì và không làm cái gì? |
| E02 | Mục 4 | Các thành phần, quyền và kết quả nghiệp vụ phối hợp thế nào? |
| E03 | Mục 5 | Ứng viên nào, phụ thuộc/môi trường/artifact đã biết đến đâu? |
| E04 | Mục 6 | Dữ liệu xuất phát là gì, điều gì không được vi phạm? |
| E05 | Mục 7 | Mỗi yêu cầu được đối chiếu bằng tình huống nào, còn thiếu quan sát gì? |
| E06 | Mục 8 | Lỗi/rủi ro nào còn mở và ai chịu trách nhiệm? |
| E07 | Mục 9 | Khi nào dừng, khi nào xét quay lui, dữ liệu mới được giữ thế nào? |
| E08 | Mục 10 | Người nhận được phép kết luận gì từ toàn bộ bộ hồ sơ? |

Người tiếp nhận cần tự đi được một đường dẫn như: **AC04 → E02 → T03/T04/T10 → bất biến 4–5 → D01 → G3 → kết luận E08**. Nếu một mắt xích chỉ nói “xem tài liệu khác” nhưng không có nội dung hoặc định danh, hồ sơ chưa tự chứa.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên hồ sơ |
| --- | --- | --- |
| Gắn `PASS` cho T10 chỉ vì nhìn thấy `503` | Chỉ xét mã phản hồi, bỏ qua trạng thái dữ liệu; có thể bỏ lọt RQ01 thành công nhưng không có LN01 | Đối chiếu cả F0 sau lỗi và bất biến 5; với X1 ghi phản ví dụ không đạt, giữ `NOT-EXECUTED` cho thực thi |
| Cộng T02, T05 và T10 thành một chuỗi làm tăng số lượt mượn | Quên mỗi ca mặc định bắt đầu lại từ F0; kết quả không còn khớp fixture | Ghi trạng thái đầu từng dòng; chỉ nối T12 với T02 và dùng F1 nơi đề chỉ định |
| Gọi dải `>=3.12,<3.13` và danh sách FastAPI/Uvicorn là môi trường đã khóa | Nhầm chính sách hỗ trợ với phiên bản đã lựa chọn; người nhận không nhận diện được môi trường tái tạo | Giữ tên trường là dải thiết kế; ghi snapshot, phiên bản cụ thể và artifact là chưa có như E03, không bịa hash |
| Đóng D01 vì thiết kế C1 đã sửa biên giao dịch | Đánh đồng sửa tài liệu với chứng cứ bản triển khai; có thể thông qua G3 khi lỗi vẫn còn trong phần mềm chưa được kiểm chứng | Ghi “đã giải quyết trong mô tả, chưa xác minh bằng thực thi”; giữ nhu cầu bằng chứng T03/T04/T10/T11 và không tuyên bố đã thu |
| Dùng kết quả C1/S1 để duyệt C2/S2 | Chỉ nhìn tên đồ án, bỏ qua ứng viên và schema; căn cứ quay lui của B0 không còn đúng | Tách hồ sơ theo ứng viên; đánh dấu không áp dụng, dừng G2/G4 cho X2 và yêu cầu xét riêng trên giấy |
| Xóa LN01 hoặc đưa F1 về F0 vì báo cáo phụ trợ không hoàn tất | Nhầm dữ liệu dẫn xuất với giao dịch nghiệp vụ; làm mất lượt mượn đã xác nhận và ánh xạ RQ01 | Giữ F1 trong T12, ghi nhãn `STALE`/`UNKNOWN`; mô tả khả năng tính lại báo cáo, không thực hiện khôi phục dữ liệu |

## 11. Bài thực hành

### 11.1. Nhiệm vụ chính

Chỉ dùng dữ kiện trong bài, soạn phần trả lời văn bản cho năm bài độc lập theo độ khó tăng dần. Mỗi bài dùng lại bộ hồ sơ gốc, không cần đầu ra của bài trước và không tự bổ sung kết quả quan sát.

1. **Nhận diện phạm vi.** Đầu vào: E01, E03 và kết luận E08. Đầu ra: bản tóm tắt tối đa 200 từ, nêu đối tượng, phạm vi, phiên bản, dữ liệu, kết luận học tập và kết luận phát hành thật.
2. **Đối chiếu trạng thái và biên lỗi.** Đầu vào: F0/F1 và T02, T03, T10, T12, T15. Đầu ra: năm dòng trạng thái trước/sau, kết quả theo hợp đồng và lý do; không cộng các ca độc lập thành một chuỗi dữ liệu.
3. **Phân loại thay đổi.** Đầu vào: ba phiếu độc lập X1–X3 ở mục 11.2 cùng AC và G1–G5. Đầu ra: bảng ba dòng, mỗi dòng có nhận định phù hợp/mâu thuẫn, căn cứ AC hoặc bất biến, cổng dừng nếu có và giới hạn kết luận.
4. **Thiết kế ma trận bằng chứng.** Đầu vào: AC01–AC10, E01–E08, T01–T15 và D01–D05. Đầu ra: ma trận đủ mười AC; mỗi dòng có ít nhất một E, một lập luận cụ thể và quan sát thực tế còn thiếu nếu muốn xét phát hành thật. Đây là danh mục nhu cầu, không phải yêu cầu thu thập hoặc thực thi.
5. **Tổng hợp quyết định bàn giao.** Đầu vào: bộ hồ sơ C1 gốc và các giả định RB-01, không đưa X1–X3 vào dữ kiện gốc. Đầu ra: biên bản ngắn theo E08 có định danh, căn cứ, hai mức kết luận, khoảng trống, trách nhiệm tiếp nhận và điều kiện dừng quay lui; không sử dụng ngôn ngữ xác nhận thực thi.

Không tạo file, dự án hay môi trường ứng dụng mới để làm bài. Không cần lệnh cài đặt, mã nguồn triển khai hoặc kết nối hệ thống để trả lời.

### 11.2. Ba phiếu thay đổi để đánh giá độc lập

Các phiếu không sửa dữ kiện C1 gốc và không được cộng dồn với nhau.

**Phiếu X1: thay nhãn bằng chứng**

```text
candidate: C1
case: T10
given_fictional_outcome: RQ01 is present; LN01 is absent
proposed_label: PASS
reason_given: response was 503, so the error path worked
evidence_kind: invented scenario, no execution
```

**Phiếu X2: thay đổi schema**

```text
candidate: C2 (not C1)
schema: S2
given_change: loan states renamed; B0 understands only S1
proposed_rollback: switch application code to B0 and keep S2 unchanged
evidence_kind: invented scenario, no execution
```

**Phiếu X3: mất báo cáo phụ trợ**

```text
candidate: C1
state: F1, LN01 and RQ01 remain committed in the scenario
given_event: report task does not complete
report_label: STALE
proposal: retain the loan; record the limitation; derive a report again later
evidence_kind: invented scenario, no execution or scheduled action
```

## Câu hỏi tự kiểm tra

Các câu hỏi nhanh sau cũng dùng để bảo vệ đồ án, tách khỏi năm sản phẩm văn bản của mục Bài thực hành.

1. Vì sao `201` của T02 phải gắn với commit, trong khi thất bại của T12 không được hủy LN01?
2. Vì sao nhận lại RQ01 phải được xét trước khi từ chối CP01 vì đang được mượn?
3. Vì sao `available_copies=0` trong F1 không có nghĩa là mất sách?
4. Phần nào chứng minh suy luận đúng, phần nào mới chỉ đề xuất điều phải kiểm chứng?
5. Vì sao gói phụ thuộc, môi trường ảo, artifact và bản triển khai không phải cùng một đối tượng?
6. Điều gì khiến quay lui mã khác với phục hồi dữ liệu? Trường hợp nào phải dừng RB-01?
7. Vì sao người tiếp nhận không được dùng biên bản học tập để cho phép công khai dịch vụ?

## 12. Tự đối chiếu, tách khỏi đề bài

### 12.1. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

**Bài 1. Tóm tắt quyết định mẫu:**

> Hồ sơ CAP-KS-01/C1/DOC-r1 mô tả nhất quán một ứng dụng quản lý tủ sách với API mượn sách, CLI báo cáo và dữ liệu tổng hợp F0/F1. Có thể dùng để nghiệm thu khả năng lập luận về thiết kế, giao dịch, yêu cầu lặp, kiểm thử, đóng gói và bàn giao. Không có mã ứng dụng, artifact hay kết quả thực thi được tạo trong bài. Do D03–D05 còn thiếu chứng cứ thực tế, quyết định phát hành thật là NO-GO. Mọi phần tiếp theo cần phạm vi và quyền thực hiện riêng.

Tóm tắt tách hai mức kết luận vì đối tượng đang được bàn giao là hồ sơ của nhóm học tập giả định sở hữu ứng dụng, không phải dịch vụ đã được vận hành. CLI chỉ đọc, API tạo/xem lượt mượn và schema S1 của phiên bản dự kiến `1.0.0rc1` vẫn nằm trong phạm vi đã chốt.

**Bài 2. Trạng thái và lý do:**

- T02: từ F0 sang F1, thêm đúng LN01 và ánh xạ RQ01; 2 bản, 2 đang mượn, 0 có sẵn. Chỉ trả `201` sau commit vì cần xác nhận dữ liệu đã được lưu.
- T03: giữ F1, trả `200` và LN01, không thêm lượt mượn; không được tính lại thành 3 lượt mở vì đây là nhận lại cùng yêu cầu đã thành công.
- T10: bắt đầu riêng từ F0, lỗi trước commit trả `503` và giữ F0, không có LN01 và RQ01; không lấy trạng thái F1 từ T02 ghép vào vì giao dịch này chưa commit.
- T12: tiếp nối T02 nên nghiệp vụ ở F1; báo cáo phụ trợ cũ phải được nhận diện. Không đảo giao dịch đã xác nhận chỉ vì báo cáo lỗi.
- T15: nếu giả định tương thích S1 đúng, phương án quay lui mã giữ F1. Sao chép ngược F0 sẽ làm mất LN01/RQ01.

**Bài 3. Đánh giá các phiếu độc lập:**

X1 không đạt AC04/AC05 và bất biến 5, dù mã HTTP là `503`. Phải từ chối nhãn PASS, giữ rõ đây là phản ví dụ hư cấu và chặn G3 nếu được trình làm căn cứ nghiệm thu. Không được sửa phần kết cục của phiếu để làm nó trông đúng.

X2 thuộc C2/S2, không phải C1/S1. B0 không hiểu S2 nên giả định RB-01 bị phá vỡ, chặn G4. Cũng không được gắn hồ sơ C1 vào C2, nên G2 không thể thông qua theo bộ hồ sơ cũ. Cần một phương án khác được xét riêng; bài không yêu cầu thực hiện nó.

X3 phù hợp với giới hạn thiết kế AC06 và D02 nếu chỉ mất báo cáo tính lại được. Nó không chứng minh công việc đã được khôi phục, không đóng D03, và không đổi kết luận NO-GO phát hành thật. Nếu công việc nền chứa nghiệp vụ không thể mất, kết luận phải khác vì phạm vi đã thay đổi.

**Bài 4. Ma trận gợi ý đủ mười AC:**

| AC | Hồ sơ và lập luận trên giấy | Quan sát hoặc xác nhận thực tế còn thiếu, không thu trong bài |
| --- | --- | --- |
| AC01 | E01 xác định chủ sở hữu giả lập, dữ liệu tổng hợp và giới hạn CLI/API | Xác nhận phạm vi, quyền sở hữu và quyền thực hiện của dự án thật trước mọi thao tác |
| AC02 | E02/E04, T01–T02 dùng cùng định nghĩa bản sách có sẵn | Đầu ra CLI/API và dữ liệu cùng phiên bản chứng minh cách tính thống nhất |
| AC03 | E04/E05, T05/T11 yêu cầu tối đa một lượt OPEN mỗi bản sách | Trạng thái trước/sau và ràng buộc giao dịch trên đúng artifact trong các ca cạnh tranh |
| AC04 | E02/E05, T03/T04/T10 phân biệt nhận lại với xung đột và lỗi trước commit | Kết quả cùng mã/cùng nội dung, khác nội dung, nhận lại sau lỗi; không có tác dụng phụ lặp |
| AC05 | E02/E05, T06–T10/T13/T14 nêu mã lỗi và dữ liệu không đổi | Phản hồi, stdout/stderr, mã thoát và trạng thái dữ liệu khi lỗi; cơ chế xác thực thật của D04 |
| AC06 | E02/E05, T12 giữ F1 và nhận diện báo cáo cũ | Quan sát lỗi báo cáo không xóa giao dịch, nhãn cũ hiển thị đúng và giới hạn được chấp nhận |
| AC07 | E03 tách metadata, dải hỗ trợ, snapshot và artifact chưa tạo | Nguồn chính xác, interpreter, phụ thuộc đã giải quyết, artifact và checksum tương ứng |
| AC08 | E05 liệt kê rủi ro, đầu vào, mong đợi và tầng kiểm tra | Kết quả thực thi truy được về từng yêu cầu và đúng ứng viên, thay cho tổng số ca xanh |
| AC09 | E06/E07, T15 và RB-01 chỉ cho suy luận giữ F1 khi B0 hiểu S1 | Bằng chứng tương thích và phục hồi/quay lui đã được phép; thẩm quyền quyết định và dữ liệu mới |
| AC10 | E08 tách DOC-OK học tập khỏi NO-GO thật và ghi trách nhiệm | Người nhận thực tế xác nhận hiểu giới hạn, các khoảng trống được xử lý và phê duyệt đúng phạm vi |

Mỗi dòng nêu cả điều hồ sơ hỗ trợ và điều chưa thể kết luận, vì số lượng tham chiếu không thay thế chất lượng bằng chứng. Mọi ca thực thi vẫn là `NOT-EXECUTED`.

**Bài 5. Biên bản tổng hợp gợi ý:**

| Trường | Nội dung cần giữ |
| --- | --- |
| Đối tượng | CAP-KS-01/C1/DOC-r1, `1.0.0rc1`, S1, F0/F1; chỉ hồ sơ tĩnh |
| Bên lập/nhận | DEV-KS/REVIEW-KS, vai trò hư cấu, không có chữ ký thật |
| Căn cứ | E01–E08; T01–T15 là tình huống; thực thi `NOT-EXECUTED` |
| Nghiệm thu học tập | Có thể DOC-OK khi giải thích đúng AC và đạt thang 14/16, không nhóm 0, không lỗi nghiêm trọng |
| Phát hành thật | NO-GO: thiếu artifact, phụ thuộc đã giải quyết, xác thực thật, chứng cứ chạy và phục hồi |
| Khoảng trống | D01 mới sửa ở thiết kế; D03–D05 chưa đóng thực tế; D02 chỉ chấp nhận với báo cáo tính lại được |
| Quay lui | Chỉ suy luận B0/S1 giữ F1; dừng nếu schema, dữ liệu mới hoặc khả năng đọc của B0 chưa rõ |
| Trách nhiệm tiếp nhận | Giữ nhãn giả lập; không đổi nhãn thành PASS, không coi biên bản là phê duyệt vận hành |

Biên bản đủ để người nhận tiếp tục đánh giá mà không đoán quyền hạn hoặc dữ kiện. Nó không cấp quyền thực hiện các công việc còn thiếu và không lấy điểm học tập bù cho cổng phát hành chưa đạt.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. `201` của T02 xác nhận một lượt mượn mới nên chỉ hợp lệ sau commit. T12 xảy ra sau mốc đó và chỉ lỗi dữ liệu dẫn xuất; hủy LN01 sẽ làm mất nghiệp vụ đã xác nhận, trái bất biến 6.
2. RQ01 khớp nội dung đã trỏ đến LN01. Nếu kiểm tra CP01 đang mượn trước, ứng dụng từ chối chính yêu cầu đã thành công thay vì trả lại kết quả cũ, phá hợp đồng nhận lại an toàn.
3. F1 vẫn có hai bản sách và cả hai đang được mượn, nên `2 - 2 = 0` bản sẵn có. Đây là trạng thái khả dụng, không phải số bản bị xóa hoặc thất lạc.
4. E02/E04 cùng bảng T cho phép kiểm tra suy luận có nhất quán với hợp đồng không. Cột nhu cầu bằng chứng ở E05 và các ô chưa có ở E03 chỉ mô tả điều còn phải quan sát; không có kết quả thực thi thật trong bài.
5. Tập phụ thuộc là những gói/phiên bản cần dùng; môi trường ảo là nơi cô lập chúng; artifact là sản phẩm đóng gói; bản triển khai còn gắn artifact với môi trường và cấu hình vận hành. Nhầm chúng sẽ khiến người nhận không xác định được cái gì đã được kiểm tra và cái gì còn thiếu.
6. Quay lui mã đổi ứng dụng, còn phục hồi dữ liệu có thể thay trạng thái nghiệp vụ và làm mất ghi mới. RB-01 phải dừng nếu B0 không hiểu schema/trạng thái hiện tại, nguồn dữ liệu không nhất quán hoặc chưa xác định được các ghi mới; giữ F1 là điều kiện của suy luận T15.
7. Biên bản chỉ nghiệm thu lập luận về hồ sơ giả lập. Không có artifact, xác thực thật hay chứng cứ thực thi/phục hồi, nên G2–G4 chưa đạt và không có căn cứ hoặc quyền để công khai dịch vụ.

</details>

### 12.2. Thang tự đánh giá học tập

Chấm mỗi nhóm từ 0 đến 2: **0** là thiếu/sai; **1** là có nhưng còn phải suy đoán; **2** là giải thích đúng và truy được về dữ kiện. Đây là thang đánh giá của bài tập hồ sơ, không phải chứng chỉ năng lực vận hành.

| Nhóm | Dấu hiệu của mức 2 |
| --- | --- |
| Phạm vi và quyền sở hữu | Nêu E01 và không mở rộng sang dữ liệu/hệ thống thật |
| Kiến trúc và giao diện | Giải thích chung quy tắc CLI/API, ASGI và ranh giới tác vụ nền |
| Dữ liệu và giao dịch | Tính đúng F0/F1, phát hiện lỗi RQ01 không có LN01 |
| Yêu cầu lặp và lỗi | Phân biệt tạo mới, nhận lại, xung đột nội dung và lỗi trước/sau commit |
| Môi trường và đóng gói | Không nhầm metadata, snapshot phụ thuộc, môi trường và artifact |
| Thiết kế bằng chứng | Ma trận AC–E–T đủ rõ; không giả mạo kết quả thực thi |
| Phát hành và quay lui | Chọn đúng cổng dừng, bảo toàn dữ liệu mới, nhận diện schema không tương thích |
| Bàn giao và kết luận | Hai kết luận học tập/thực tế tách biệt, người nhận biết giới hạn và việc còn thiếu |

Điều kiện hoàn tất bài tập: đạt ít nhất **14/16**, không nhóm nào bằng 0, và không mắc lỗi nghiêm trọng sau: tuyên bố đã thực thi khi chưa có, bỏ qua mất dữ liệu, dùng bằng chứng sai ứng viên, hoặc chuyển sang thao tác hệ thống ngoài phạm vi. Nếu mắc một lỗi nghiêm trọng, sửa phần lập luận và biên bản trước khi đề nghị nghiệm thu lại; không lấy điểm nhóm khác bù vào.

## Checklist nghiệm thu

Checklist này chỉ nghiệm thu tài liệu; đánh dấu đạt không làm thay đổi NO-GO phát hành thật.

- [ ] Định danh CAP-KS-01/C1/DOC-r1, `1.0.0rc1`, S1 nhất quán trong biên bản và ma trận; C0/C2 không bị coi là C1.
- [ ] E01 nêu chủ sở hữu giả lập, dữ liệu tổng hợp, kênh CLI/API và phần ngoài phạm vi; không có dữ liệu cá nhân hay bí mật.
- [ ] Mỗi AC01–AC10 truy được ít nhất một E, tình huống hoặc lập luận liên quan và loại bằng chứng còn thiếu.
- [ ] T02 cho F1 bằng 2/2/0; T03 giữ F1; T10 độc lập giữ F0 và không có RQ01 thành công/LN01.
- [ ] Phân tích X1 phát hiện sai bất biến dù phản hồi là 503; không sửa kết cục để làm phiếu trông đạt.
- [ ] Hợp đồng quyền phân biệt 401/403; không dùng `role` trong body thay ngữ cảnh đã xác thực và giữ D04 chưa đóng.
- [ ] T12 giữ LN01/RQ01, nêu nhãn báo cáo `STALE` hoặc `UNKNOWN` và không hứa tác vụ trong tiến trình bền vững.
- [ ] E03 phân biệt dải hỗ trợ, snapshot, môi trường và artifact; ô chưa có vẫn ghi trung thực, không có checksum hoặc kết quả chạy bịa.
- [ ] RB-01 nêu rõ giả định B0/S1, giữ F1 và dừng khi không tương thích; không đề xuất phục hồi mù F0.
- [ ] E08 ghi hai mức kết luận, các cổng còn chặn, D03–D05 và trách nhiệm tiếp nhận; không có chữ ký hoặc phê duyệt thật được ngụ ý.
- [ ] Cả năm bài và bảy câu hỏi được đối chiếu với đáp án; mọi câu trả lời vẫn chỉ là văn bản, không yêu cầu build, kiểm thử, CI hay truy cập dịch vụ.

## 13. Kết luận

Một đồ án tổng hợp được bàn giao tốt cho thấy cả đường thành công lẫn đường thất bại. Người học phải giải thích được vì sao một lượt mượn là hợp lệ, bằng chứng nào còn thiếu, ứng viên nào đang được xét và điều gì sẽ bị mất nếu quay lui sai.

Trong phạm vi hồ sơ giả lập này, kết thúc lộ trình nghĩa là hoàn thành chuỗi lập luận và quyết định nghiệm thu đúng mức. Khẳng định “ứng dụng đã sẵn sàng phát hành” chỉ được đưa ra khi có bằng chứng thực tế thích hợp trong một công việc khác được phép thực hiện. Không có bước build, cài đặt, CI, triển khai, kiểm thử hay truy cập dịch vụ nào được thực hiện hoặc ngầm yêu cầu bởi bài học này.

## Tài liệu tham khảo

- [Python 3.12: sqlite3](https://docs.python.org/3.12/library/sqlite3.html): tra cứu giao dịch, xử lý lỗi và truyền tham số truy vấn khi đối chiếu thiết kế dữ liệu, T10/T11 và tính nhất quán của bằng chứng.
- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html): tra cứu đặc tính cô lập và khả năng tạo lại môi trường, giúp phân biệt môi trường với gói bàn giao E03.
- [PyPA: Writing pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra cứu metadata, hệ thống build và khai báo lệnh CLI để rà hợp đồng nhận diện bản phát hành.
- [pytest: Assertions](https://docs.pytest.org/en/stable/how-to/assert.html): tra cứu cách đối chiếu kết quả mong đợi, phục vụ đọc kế hoạch bằng chứng E05 mà không suy diễn đã chạy ca kiểm thử.
- [FastAPI: Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/): tra cứu ranh giới và giới hạn tác vụ nền khi xét AC06, T12 và điều kiện chấp nhận D02.
- [ASGI: Introduction](https://asgi.readthedocs.io/en/latest/introduction.html): tra cứu giao diện ứng dụng/máy chủ ASGI, phục vụ rà phần bàn giao giao thức và đối tượng ứng dụng trong E02/E07.
