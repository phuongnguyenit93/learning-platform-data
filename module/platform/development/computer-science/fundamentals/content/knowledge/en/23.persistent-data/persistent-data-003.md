# Lưu trực tiếp vào tệp, dùng hệ quản trị cơ sở dữ liệu và tiêu chí lựa chọn

Một ứng dụng học tập cần lưu ghi chú của người dùng. Ban đầu, mỗi ghi chú được ghi thành một tệp JSON: dễ đọc, dễ sao chép, không cần cài đặt dịch vụ nào. Vài tháng sau, ứng dụng có hàng chục nghìn ghi chú, nhiều người cùng sửa, cần tìm theo ngày tạo, phân quyền xem và khôi phục sau khi máy gặp sự cố. Khi ấy, “cứ thêm một tệp nữa” không còn là quyết định hiển nhiên. Nhưng chuyển tất cả sang một máy chủ cơ sở dữ liệu cũng không phải luôn cần thiết: một công cụ dòng lệnh đơn giản có thể hoạt động tốt với vài tệp và một ứng dụng desktop có thể dùng **SQLite** mà không cần chạy máy chủ DB riêng.

Câu hỏi đúng không phải **“tệp hay cơ sở dữ liệu, cái nào luôn tốt hơn?”** mà là: **dữ liệu cần được bảo vệ, truy cập, cập nhật và vận hành theo hợp đồng nào, trong những điều kiện nào?**

Bài thuộc chương **Dữ liệu bền vững** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Chủ đề nối tư duy mô hình hóa thông tin và thuật toán với cách chương trình sử dụng bộ nhớ, hệ điều hành, tệp, cơ sở dữ liệu, mạng, tính đồng thời và những yêu cầu thực tế như hiệu năng, an toàn, sao lưu, khôi phục.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **dữ liệu bền vững** khác với biến nằm trong RAM và vì sao `write()` thành công chưa đồng nghĩa dữ liệu đã an toàn trước mọi sự cố.
2. Phân biệt **tệp do ứng dụng tự quản lý**, **DB nhúng dạng tệp**, **DB server** và **object storage**.
3. Đánh giá JSON, CSV, JSON Lines và định dạng nhị phân theo cấu trúc, cập nhật, tính tương thích và khả năng truy vấn.
4. Nhận ra rủi ro của **ghi đè tệp**, thao tác **read–modify–write**, mất cập nhật và hỏng dữ liệu khi crash.
5. Giải thích mô hình **ghi tệp tạm rồi thay thế nguyên tử**, giới hạn của `rename/replace`, `flush`, `fsync` và tính bền vững.
6. Mô tả **append-only log**, replay, snapshot, compaction và những vấn đề đồng bộ.
7. Phân biệt **file API** với **hệ quản trị cơ sở dữ liệu (DBMS)**, các khái niệm schema, khóa, index, query, constraint, transaction.
8. Sử dụng ví dụ Python + SQLite cho một bài toán có **bất biến dữ liệu**, xử lý transaction và thử nghiệm được.
9. Hiểu các thuộc tính **ACID**, mức cô lập, WAL, crash recovery và những giới hạn của tính nhất quán.
10. Lập bảng tiêu chí lựa chọn: quy mô, mẫu truy cập, số writer, đồng thời, yêu cầu truy vấn, latency, RPO/RTO, backup, bảo mật, khả năng mở rộng và chi phí vận hành.
11. Chọn giải pháp hợp lý cho các tình huống: cấu hình, nhật ký, ghi chú cá nhân, tác vụ offline, đăng ký lớp học, analytics, tệp ảnh/video và hệ nhiều máy.
12. Thiết kế kế hoạch **chuyển đổi dần** từ tệp sang DB khi nhu cầu thay đổi, không nhầm việc đổi nơi lưu với việc đảm bảo đúng nghiệp vụ.

## 1. “Bền vững” nghĩa là gì?

Khi chương trình chạy, nó dùng **RAM** để giữ biến, đối tượng, stack và bộ nhớ đệm. RAM thường không giữ nguyên trạng thái của chương trình sau khi tiến trình kết thúc hoặc máy mất điện. **Dữ liệu bền vững (persistent data)** được lưu bằng một cơ chế có thể tồn tại sau vòng đời của tiến trình, ví dụ tệp trên thiết bị lưu trữ hoặc DB.

~~~text
Ứng dụng đang chạy
    |
    +--- RAM: biến, đối tượng, cache, buffer
    |
    +--- Lưu bền: tệp, SQLite, DB server, object storage
              |
              +--- Đọc lại sau khi ứng dụng khởi động lại
~~~

Một dữ liệu được gọi là “đã lưu” có thể mang **nhiều mức cam kết khác nhau**:

- Đã được lưu trong **bộ nhớ của ứng dụng**.
- Đã được chuyển vào **buffer của hệ điều hành**.
- Đã được hệ điều hành yêu cầu thiết bị **đồng bộ xuống vùng lưu trữ**.
- Đã được hệ thống lưu trữ **ghi nhận bền vững theo hợp đồng của nó**.
- Đã được **nhân bản/sao lưu** đủ để chịu một số loại sự cố.

Các mức này không tự động đồng nghĩa. Một lệnh `write` trả số byte đã ghi theo API **không phải lời hứa chống mất điện trong mọi hệ thống**.

### 1.1. Các loại sự cố cần nêu rõ

| Sự cố | Ví dụ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Tiến trình crash | Process bị kill, lỗi runtime | Buffer chỉ nằm trong tiến trình có thể mất |
| OS crash | Kernel panic | Dữ liệu còn trong page cache có thể chưa bền vững |
| Mất điện | Máy tắt đột ngột | Ghi chưa được thiết bị xác nhận bền vững có thể mất |
| Thiết bị hỏng | SSD/HDD hỏng hoàn toàn | Có thể mất cả dữ liệu đã fsync nếu không có bản dự phòng |
| Lỗi logic | Xóa nhầm, cập nhật sai | Lưu trữ vẫn có thể ghi bền **dữ liệu sai** |
| Tấn công/ransomware | Sửa/xóa dữ liệu trong quyền ứng dụng | Khóa/transaction không tự tạo backup an toàn |
| Sự cố vùng dữ liệu | Mất máy chủ hoặc cả vùng hạ tầng | Cần bản sao/khôi phục phù hợp yêu cầu |

**Bền vững là một hợp đồng có phạm vi lỗi**, không phải nhãn “không bao giờ mất dữ liệu”.

### 1.2. Tính đúng và tính bền vững khác nhau

Giả sử ứng dụng ghi bền:

~~~json
{"available": 0, "confirmed_orders": 2, "initial_stock": 1}
~~~

Các byte này có thể tồn tại qua restart nhưng **vi phạm bất biến** một suất học chỉ được xác nhận một lần. Bền vững không chữa được race condition hoặc lỗi nghiệp vụ.

## 2. Lưu vào tệp và dùng DBMS không phải hai thế giới tách biệt tuyệt đối

**Tệp** là đối tượng lưu trữ mà chương trình đọc/ghi qua API hệ điều hành hoặc dịch vụ lưu trữ. **DBMS** là phần mềm quản lý dữ liệu, cung cấp những giao diện và cơ chế như truy vấn, transaction, index, ràng buộc hoặc kiểm soát truy cập tùy loại.

Nhiều DBMS **cũng lưu các trang dữ liệu và log vào tệp** trên đĩa hoặc lớp lưu trữ khác. Vậy sự khác biệt trọng yếu là **ai chịu trách nhiệm quản lý cấu trúc, truy vấn, đồng thời và phục hồi**:

- **Tệp ứng dụng:** lập trình viên tự quyết định encoding, định dạng, cách tìm kiếm, sửa, khóa, recovery.
- **DB nhúng:** thư viện DBMS nằm trong tiến trình ứng dụng và quản lý cấu trúc/transaction/index; ví dụ **SQLite**, thường dùng một tệp DB chính cùng những tệp phụ tùy chế độ.
- **DB server:** dịch vụ độc lập quản lý nhiều kết nối/client; ví dụ hệ quan hệ như **PostgreSQL**, hoặc những loại DBMS khác với hợp đồng riêng.
- **Object storage:** cung cấp API thao tác object/blob và metadata, không nhất thiết hỗ trợ truy vấn quan hệ hoặc transaction nhiều object như RDBMS.

~~~mermaid
flowchart TD
    A["Ứng dụng cần lưu dữ liệu"] --> B{"Ai quản lý cấu trúc và transaction?"}
    B -->|"Ứng dụng tự thực hiện"| F["Tệp JSON/CSV/JSONL/binary"]
    B -->|"Thư viện DB nhúng"| E["SQLite và DB engine cục bộ"]
    B -->|"DBMS server"| D["PostgreSQL hoặc DB server"]
    B -->|"Dịch vụ object"| O["Object storage: ảnh, video, blob"]
    F --> L["Lưu trữ bền theo hợp đồng FS/OS"]
    E --> L
    D --> S["Lưu trữ được DB server quản lý"]
    O --> C["Lưu trữ dịch vụ, API và chính sách riêng"]
~~~

### 2.1. Không đồng nhất “SQLite là tệp” với “tự sửa tệp SQLite”

SQLite dùng định dạng tệp DB nhưng cung cấp **SQL, transaction, chỉ mục, kiểm soát đồng thời và cơ chế khôi phục**. Ứng dụng nên đi qua **API SQLite**, không tùy tiện sửa byte trong file `.db` như sửa JSON.

### 2.2. Không đồng nhất “DBMS” với “SQL server”

Ngoài DB quan hệ còn có hệ key–value, document, graph, time-series, columnar/analytics và nhiều mô hình khác. Các hệ này có **đánh đổi về transaction, truy vấn, tính nhất quán, vận hành** khác nhau.

Trong bài, SQLite/PostgreSQL thường được dùng để minh họa **DB quan hệ**; mọi khái niệm cần được kiểm tra theo **DBMS và cấu hình cụ thể**.

## 3. Trước khi chọn nơi lưu: viết hợp đồng dữ liệu

Thay vì bắt đầu bằng câu “cài PostgreSQL hay ghi JSON?”, hãy hỏi:

1. **Đơn vị dữ liệu** là gì? Một record học viên, một log event, một ảnh hay một snapshot?
2. **Vòng đời:** cần sống sau một lần chạy, nhiều năm hay có chính sách xóa?
3. **Đường đọc:** thường đọc toàn bộ hay tìm một record theo khóa?
4. **Đường ghi:** append liên tục, cập nhật ít trường, thay cả tệp hay xóa?
5. **Số writer:** một tiến trình, nhiều luồng, nhiều process hay nhiều server?
6. **Bất biến:** dữ liệu nào phải được cập nhật như một đơn vị?
7. **Mức mất dữ liệu chấp nhận được:** mất vài giây log có được không, hay một giao dịch đã xác nhận tuyệt đối không được bỏ qua theo hợp đồng?
8. **Khôi phục:** cần phục hồi trong bao lâu, từ nguồn nào và kiểm tra ra sao?
9. **Truy vấn:** tìm, lọc, join, aggregate, full-text hoặc phân tích?
10. **Quyền:** ai được đọc/ghi, có audit và mã hóa không?
11. **Triển khai:** offline trên một laptop, một server hay nhiều máy qua Internet?
12. **Chi phí:** thời gian phát triển, RAM/CPU, dung lượng, dịch vụ vận hành và on-call?

### 3.1. Hai bài toán đều gọi là “lưu ghi chú”, nhưng khác nhau

| Yêu cầu | Ghi chú cho một người trên một máy | Ghi chú cộng tác trên dịch vụ web |
| --- | --- | --- |
| Số người sửa | Thường một | Nhiều người và nhiều API instance |
| Offline | Quan trọng | Có thể có đồng bộ nhiều thiết bị |
| Cách đọc | Đọc tập tệp nhỏ | Tìm theo user, quyền, tag, thời điểm |
| Tính nhất quán | Một tiến trình quản lý | Phối hợp transaction và xung đột |
| Phục hồi | Bản backup của người dùng | Restore/quy trình vận hành có kiểm chứng |
| Lựa chọn gợi ý | Tệp hoặc SQLite | DBMS phù hợp, có thể kết hợp object storage |

**Tên nghiệp vụ giống nhau không dẫn tới cùng đáp án kỹ thuật.**

## 4. Những định dạng phổ biến khi lưu trực tiếp vào tệp

| Định dạng | Thế mạnh | Điểm cần quản lý |
| --- | --- | --- |
| **Plain text** | Dễ xem, phù hợp cấu hình/ghi chú | Encoding, quy tắc escape, thiếu cấu trúc nghiêm ngặt |
| **JSON** | Object/list, phổ biến qua API | Không có kiểu thời gian/decimal mặc định; cập nhật một trường thường phải viết lại cấu trúc |
| **CSV** | Dữ liệu bảng phẳng, import/export | Dấu phân cách, quoting, newline, schema/kiểu và encoding |
| **JSON Lines / NDJSON** | Mỗi dòng một JSON value; tiện append event | Phải quy định newline, partial line, replay/dedup |
| **Binary tự định nghĩa** | Có thể nhỏ/nhanh trong workload phù hợp | Endianness, version, parser, tương thích |
| **Parquet/columnar file** | Hữu ích cho analytics quét cột và nén | Không phải mặc định tối ưu cho sửa từng giao dịch nhỏ |
| **SQLite database file** | SQL/index/transaction, triển khai cục bộ đơn giản | Không nên sửa byte trực tiếp; cần backup đúng API và cấu hình |

### 4.1. JSON cho snapshot nhỏ

~~~json
{
  "schema_version": 1,
  "student_id": "SV001",
  "name": "An",
  "completed_lessons": ["intro", "variables"],
  "last_opened_at": "2026-11-29T08:00:00Z"
}
~~~

JSON thích hợp khi một object có thể được **đọc và ghi như một đơn vị**, số lượng ít hoặc việc đọc cả file không tốn kém.

Lưu ý:

- String thời gian là **quy ước ứng dụng**, không phải kiểu datetime tiêu chuẩn của JSON.
- Decimal tiền tệ không nên tự tin chuyển qua JSON number nhị phân floating-point nếu cần chính xác tuyệt đối.
- `null` và field vắng mặt có thể có nghĩa khác nhau trong schema.
- Parser phải có giới hạn kích thước/độ sâu cho dữ liệu không tin cậy.

### 4.2. CSV cho bảng dữ liệu phẳng

~~~csv
student_id,course_id,completed
SV001,CS101,true
SV002,CS101,false
~~~

CSV có thể phù hợp export/import. Nhưng phần mềm phải thống nhất **header, dialect, quoting, separator, newline, encoding và cách ánh xạ kiểu**. Không thể kết luận giá trị chuỗi `"true"` đã thành Boolean trong mọi công cụ.

### 4.3. JSON Lines để append

~~~jsonl
{"event_id":"e1","type":"lesson_completed","student":"SV001"}
{"event_id":"e2","type":"lesson_completed","student":"SV002"}
{"event_id":"e3","type":"badge_issued","student":"SV001"}
~~~

Mỗi dòng là một record. Khi phần mềm chỉ **thêm event mới**, JSONL tránh phải đọc/viết lại một JSON array lớn sau mỗi event; đổi lại phải nghĩ tới **dòng bị ghi dở, nhiều writer, trùng event, replay và compaction**.

## 5. Cách chương trình đọc và ghi tệp

Ở mức khái niệm, chuỗi thường gặp:

~~~text
object trong RAM
    -> serialize thành bytes
    -> write() qua runtime/OS
    -> buffer của OS hoặc thiết bị
    -> storage

đọc lại:
storage
    -> read() trả bytes
    -> decode và parse
    -> validate
    -> object trong RAM
~~~

### 5.1. Encoding không phải serialization

- **Encoding** như UTF-8 chuyển ký tự thành byte theo chuẩn.
- **Serialization** như JSON chuyển một cấu trúc dữ liệu thành biểu diễn có quy tắc; sau đó có thể encode thành UTF-8.

Không phải mọi byte sequence là UTF-8 hợp lệ; không phải mọi chuỗi UTF-8 hợp lệ là JSON hợp lệ; và không phải mọi JSON hợp lệ thỏa schema nghiệp vụ.

### 5.2. Chọn chế độ mở file đúng

Trong Python:

~~~python
# Đọc văn bản với encoding rõ ràng.
with open("settings.json", "r", encoding="utf-8") as file:
    text = file.read()

# Ghi thay thế nội dung toàn bộ file.
with open("settings.json", "w", encoding="utf-8") as file:
    file.write('{"theme":"dark"}')

# Append theo chế độ văn bản.
with open("events.jsonl", "a", encoding="utf-8") as file:
    file.write('{"event_id":"e1"}\n')
~~~

Mẫu `open(..., "w")` có thể **truncate file ngay khi mở thành công**. Nếu tiến trình crash ở giữa lần ghi, file có thể **mất bản cũ và chứa một phần bản mới**. Đối với dữ liệu quan trọng, không nên dùng `"w"` như bằng chứng ghi nguyên tử.

### 5.3. File handle là tài nguyên cần đóng

`with open(...)` đóng file handle khi rời block, kể cả khi có exception. Nhưng **đóng file** và **durable commit** là hai khái niệm khác nhau. Đối với yêu cầu chống crash/mất điện cần đánh giá `flush`, `fsync`, journaling/transaction hoặc những API phù hợp.

## 6. Ghi đè tệp nguy hiểm ở đâu?

Ban đầu file:

~~~json
{"credits": 100, "history": []}
~~~

Ứng dụng muốn ghi:

~~~json
{"credits": 90, "history": [{"spent": 10}]}
~~~

Nếu mở với `"w"`, file cũ có thể bị truncate. Các thời điểm crash đáng chú ý:

~~~text
t0: Bản cũ hoàn chỉnh
t1: File được mở để ghi, có thể bị truncate
t2: Mới ghi 18 byte của JSON mới
t3: Process crash
t4: Khởi động lại, file có thể không parse được
~~~

Với một công cụ demo có thể chấp nhận viết lại file và mất vài ký tự. Với trạng thái tài chính hoặc kết quả học tập cần khôi phục, đây là rủi ro nghiêm trọng.

### 6.1. Cách tiếp cận: tạo tệp tạm và thay thế

Một mô hình thường dùng:

~~~mermaid
flowchart TD
    O["data.json hiện tại"] --> T["Ghi snapshot mới vào temporary file cùng thư mục"]
    T --> F["Flush và yêu cầu đồng bộ nội dung"]
    F --> R["Thay thế đường dẫn đích bằng thao tác atomic nếu FS hỗ trợ"]
    R --> D["Đồng bộ metadata/thư mục khi cần và có API phù hợp"]
    D --> N["Lần đọc mới nhìn thấy bản cũ hoặc bản mới"]
~~~

Mục tiêu là tránh để reader bình thường thấy file đích được ghi **nửa chừng**, trong những giới hạn mà hệ điều hành/filesystem cung cấp.

### 6.2. Atomic replacement khác durability

Một thao tác replace/rename có thể đảm bảo **tính nguyên tử khi đổi tên** trong điều kiện phù hợp, nhưng **không tự đảm bảo** dữ liệu và tên file sống qua mất điện. Để đạt hợp đồng durability còn có thể cần đồng bộ **nội dung tệp và thư mục chứa nó**, tùy OS/filesystem/thiết bị.

Không được khẳng định `os.replace` bảo vệ khỏi **mọi sự cố**, mọi network filesystem hay mọi thiết bị lưu trữ.

## 7. Ví dụ Python: ghi snapshot JSON qua tệp tạm

Ví dụ dưới đây tập trung vào **một writer** ghi một snapshot đầy đủ trên filesystem hỗ trợ thay thế tên tệp phù hợp. Đây không phải giải pháp tổng quát cho multi-writer, DB transaction hoặc mọi loại lỗi phần cứng.

~~~python
import json
import os
import tempfile
from pathlib import Path


def write_json_snapshot(path: Path, value: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Serialize trước khi đụng vào đích để phát hiện lỗi encode sớm.
    payload = (
        json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")

    temporary_path = None
    try:
        # File tạm ở CÙNG thư mục để tránh lỗi đổi filesystem.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            temporary_path = Path(tmp.name)
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())

        # Thay thế namespace đích; không giải quyết multi-writer.
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
~~~

### 7.1. Giải thích từng bước

1. **Serialize trước** khi ghi để một object không chuyển thành JSON không làm ảnh hưởng file cũ.
2. Tạo **tệp tạm cùng thư mục**, tránh rename xuyên filesystem vốn có semantics khác.
3. Ghi **toàn bộ payload** qua thao tác file nhị phân.
4. `flush()` đẩy buffer của Python xuống lớp tiếp theo; `os.fsync()` yêu cầu OS đồng bộ nội dung tệp theo khả năng nền tảng.
5. `os.replace` đổi file đích sau khi file tạm đã hoàn chỉnh.
6. Nếu bước trước replace thất bại, giữ bản cũ và thử dọn tệp tạm.

### 7.2. Ví dụ này chưa đủ cho crash durability nghiêm ngặt

Một số hệ POSIX/filesystem yêu cầu **fsync thư mục sau rename** để tăng bảo đảm tên file mới tồn tại sau mất điện. Cách mở và fsync directory không portable giữa mọi OS; cần viết và thử theo nền tảng mục tiêu, hoặc dùng thư viện được kiểm chứng.

Thêm nữa:

- Nếu `os.replace` báo lỗi sau khi có thay đổi không chắc chắn, caller phải kiểm tra trạng thái.
- Thiết bị lưu trữ có thể không thực hiện mọi cam kết vật lý như phần mềm giả định.
- Reader đang giữ file handle cũ có thể tiếp tục đọc bản cũ trên một số hệ thống.
- Permission/ACL của file mới có thể khác file cũ; ứng dụng phải xét.
- `path.parent.mkdir` cũng tác động tới directory metadata với các yêu cầu bền vững riêng.

**Mẫu này minh họa tính nguyên tử khi thay snapshot**, không phải bằng chứng đã hoàn tất review về độ bền trên mọi nền tảng.

### 7.3. Hạn chế khi có nhiều writer

Giả sử A và B cùng đọc snapshot version=1; A ghi version=2A bằng replace; B ghi version=2B bằng replace. Cả hai replace có thể hoàn chỉnh, nhưng **kết quả của A bị B ghi đè**. Đây là **lost update** dù không có file JSON hỏng.

Giải pháp cần quản lý **sở hữu writer, file locking đúng hệ hoặc version/CAS tại lớp lưu trữ**; một `os.replace` riêng lẻ không biến chuỗi read–modify–write thành transaction nhiều writer.

## 8. Append-only log: không sửa snapshot mỗi lần

Thay vì viết lại file lớn, một ứng dụng có thể **append các sự kiện**:

~~~jsonl
{"id":"e1","type":"course_created","course":"CS101"}
{"id":"e2","type":"student_enrolled","course":"CS101","student":"SV001"}
{"id":"e3","type":"student_enrolled","course":"CS101","student":"SV002"}
~~~

Khi khởi động lại, ứng dụng có thể **replay** các event để dựng trạng thái:

~~~text
initial state = empty
  apply e1 -> CS101 tồn tại
  apply e2 -> SV001 được đăng ký
  apply e3 -> SV002 được đăng ký
~~~

### 8.1. Mẫu append theo dòng

~~~python
import json


def append_event(file_path: str, event: dict) -> None:
    line = json.dumps(
        event, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ) + "\n"
    with open(file_path, "a", encoding="utf-8", newline="\n") as file:
        file.write(line)
        file.flush()
        # Nếu cần durability mạnh hơn, phải áp chính sách fsync phù hợp.
~~~

**Không mặc định append một dòng JSON qua text stream là nguyên tử dưới nhiều writer/process.** Dữ liệu có thể bị xen kẽ, thiếu dòng hoặc mới nằm trong OS cache theo filesystem, chế độ mở và phương thức buffer.

### 8.2. Partial record và phục hồi

Nếu tệp kết thúc bằng:

~~~text
{"id":"e1","type":"created"}
{"id":"e2","type":"enrol
~~~

Record cuối **không hoàn chỉnh**. Chính sách phục hồi cần xác định:

- Cắt bỏ phần đuôi chưa được commit một cách an toàn?
- Từ chối khởi động và yêu cầu khôi phục?
- Dựa vào checksum/length/transaction marker?
- Có snapshot hoặc nguồn sự thật khác để đối chiếu không?

**Đừng cứ parse bỏ qua mọi dòng lỗi**: một dòng lỗi ở giữa tệp có thể báo corruption, không chỉ là cuối tệp bị cắt.

### 8.3. Snapshot và compaction

Replay một triệu event có thể tốn thời gian. Một thiết kế có thể:

1. Ghi **snapshot** trạng thái tại event sequence N.
2. Ghi log sau N.
3. Khi khởi động: đọc snapshot, rồi replay phần log mới.
4. **Compaction** để giảm kích thước, theo quy tắc bảo tồn các event cần cho audit hoặc khôi phục.

Không được xóa log trước khi snapshot được ghi/commit bền vững theo hợp đồng; crash giữa lúc compaction có thể làm mất khả năng dựng lại trạng thái.

## 9. Đọc tệp đúng không chỉ là parse thành công

Một tệp JSON có thể hợp cú pháp nhưng chứa **dữ liệu sai schema, sai miền giá trị hoặc thiếu khóa**:

~~~json
{"student_id": "", "score": -900, "completed": "yes"}
~~~

Đọc JSON thành `dict` thành công không chứng minh `score >= 0`, `student_id` hợp lệ hoặc `completed` là Boolean.

### 9.1. Kiểm tra schema ở ranh giới

~~~python
def validate_progress(record: object) -> dict:
    if not isinstance(record, dict):
        raise ValueError("Record phải là object")
    student_id = record.get("student_id")
    score = record.get("score")
    completed = record.get("completed")
    if not isinstance(student_id, str) or not student_id:
        raise ValueError("student_id không hợp lệ")
    if type(score) is not int or not (0 <= score <= 100):
        raise ValueError("score phải là số nguyên từ 0 đến 100")
    if type(completed) is not bool:
        raise ValueError("completed phải là Boolean")
    return record
~~~

Chọn `type(score) is int` vì `bool` là một kiểu con của `int` trong Python; `True` không nên được chấp nhận là `score=1` theo hợp đồng này.

### 9.2. Version hóa định dạng

~~~json
{
  "schema_version": 2,
  "student_id": "SV001",
  "score_points": 92,
  "completed": true
}
~~~

Nếu bản cũ dùng `score` còn bản mới dùng `score_points`, chương trình cần chiến lược **migration và compatibility**. Đừng chỉ đổi field trong mã rồi cho rằng file của mọi người dùng tự cập nhật.

### 9.3. Đọc dữ liệu không tin cậy

Không **unpickle** dữ liệu từ nguồn không tin cậy bằng cơ chế Python `pickle` hoặc các định dạng có khả năng dựng object/thực thi hành vi nguy hiểm. Với JSON cũng phải đặt giới hạn kích thước/độ sâu và kiểm tra đầu vào.

## 10. Cập nhật tệp và truy vấn: độ phức tạp có thể trở thành chi phí

Giả sử lưu N học viên trong một file JSON array. Muốn tìm học viên theo `student_id`:

~~~python
def find_student(students: list[dict], target: str):
    for student in students:
        if student.get("student_id") == target:
            return student
    return None
~~~

Trong cách cài đặt này, tìm kiếm tuyến tính cần **O(N)** lần xét record trong trường hợp xấu. Nếu cần cập nhật một record và ghi lại toàn bộ JSON array, chi phí đọc/viết **có thể tỷ lệ với kích thước file**, chưa tính parse/serialize.

### 10.1. Không phải file luôn O(N)

File nhị phân có **offset/index do ứng dụng tự xây**, key–value store hoặc tổ chức log + index có thể giảm chi phí tìm kiếm. Nhưng khi tự xây **index, transaction, locking, recovery**, ứng dụng đang tái tạo những phần việc mà DBMS được thiết kế để giải quyết.

### 10.2. Index cũng có chi phí

Một index giúp tìm kiếm một số loại truy vấn nhanh hơn, nhưng:

- Dùng thêm dung lượng.
- Phải cập nhật khi dữ liệu thay đổi.
- Có thể không hữu ích cho truy vấn khác với thứ tự key của index.
- Có chi phí bảo trì và ảnh hưởng ghi.

Vì vậy không nên mặc định “DB có index nên mọi query đều O(1)”. B-tree index thường có những đặc điểm chi phí theo chiều cao cây, còn tổng latency phụ thuộc dữ liệu, truy vấn, cache, I/O và concurrency.

## 11. DBMS cung cấp những khả năng gì?

DBMS có thể quản lý:

- **Schema:** cấu trúc bảng/document và quy tắc kiểu.
- **Query engine:** thực thi lọc, sort, aggregate, join hoặc truy vấn khác theo loại DB.
- **Index:** cấu trúc giúp những đường truy cập thường dùng.
- **Constraints:** primary key, unique, foreign key, check... tùy engine.
- **Transactions:** một hoặc nhiều thao tác được nhóm theo hợp đồng nguyên tử và cô lập.
- **Concurrency control:** nhiều kết nối đọc/ghi mà vẫn đáp ứng các bảo đảm đã chọn.
- **Logging/recovery:** hỗ trợ phục hồi sau lỗi theo kiến trúc lưu trữ.
- **Backup/restore:** công cụ và quy trình có thể khôi phục trạng thái theo mốc phù hợp.
- **Quản trị/quan sát:** quyền, giám sát, replication hoặc HA tùy DBMS.

### 11.1. DBMS không tự hiểu mọi bất biến nghiệp vụ

DB có thể ngăn một trường `available` âm bằng `CHECK`, nhưng nếu hai request cùng đặt “ghế A12”, cần **unique constraint hoặc transaction** đúng chỗ. DB không thể đoán yêu cầu “một sinh viên chỉ được đăng ký một lần mỗi lớp” nếu ứng dụng chưa khai báo.

### 11.2. Cơ sở dữ liệu cũng có giới hạn tài nguyên

DBMS dùng RAM cho cache, CPU để xử lý query, đĩa cho data/WAL/index, mạng cho client/server và giới hạn connection/transaction. Việc “chuyển sang DB” không miễn trừ thiết kế truy vấn, index, schema và quản lý tải.

## 12. DB quan hệ: bảng, khóa và quan hệ

Trong mô hình quan hệ, dữ liệu có thể được biểu diễn bằng các bảng:

~~~text
students(student_id, display_name)
courses(course_id, title, capacity)
enrollments(student_id, course_id, enrolled_at)
~~~

Những ràng buộc điển hình:

- `student_id` là khóa chính trong `students`.
- `course_id` là khóa chính trong `courses`.
- `enrollments(student_id, course_id)` là một khóa ghép duy nhất nếu mỗi sinh viên chỉ được đăng ký một lần cho mỗi khóa học.
- Foreign key ngăn enrollment tham chiếu sinh viên hoặc khóa học không tồn tại theo quy tắc hệ thống.
- `capacity >= 0`, nhưng cần **giao thức transaction** để không nhận số lượng đăng ký vượt sức chứa.

### 12.1. SQL minh họa schema

~~~sql
CREATE TABLE students (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity >= 0)
);

CREATE TABLE enrollments (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    course_id TEXT NOT NULL REFERENCES courses(course_id),
    enrolled_at TEXT NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

Đây là một **schema minh họa**, chưa phải cơ chế chống overbooking hoàn chỉnh. Một số DBMS yêu cầu bật/thực thi foreign key theo cấu hình; với SQLite, cần xét `PRAGMA foreign_keys = ON` cho từng kết nối.

### 12.2. JOIN cho một truy vấn thường gặp

~~~sql
SELECT s.student_id, s.display_name, c.title
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
JOIN courses AS c ON c.course_id = e.course_id
WHERE c.course_id = ?;
~~~

Nếu dữ liệu nằm trong ba file CSV độc lập, ứng dụng phải tự viết code **đọc, tìm khóa, join và xử lý trường hợp thiếu dữ liệu**. DBMS cung cấp query engine để diễn đạt và tối ưu những thao tác đó theo khả năng hệ thống.

## 13. Transaction: cập nhật nhiều thứ như một đơn vị

Ví dụ một người đăng ký vào lớp học còn một chỗ:

1. Kiểm tra lớp còn chỗ.
2. Giảm `available` đi 1.
3. Thêm bản ghi `enrollments`.
4. Trả kết quả đăng ký.

Nếu bước 2 thành công nhưng bước 3 thất bại, ứng dụng **không nên mất một chỗ trống vô cớ**. Nếu hai người cùng đăng ký suất cuối, không được xác nhận hai lần.

Một **transaction** giúp nhóm các thay đổi theo một hợp đồng commit/rollback và isolation cụ thể.

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Kiểm tra và cập nhật số chỗ"]
    B --> C{"Còn chỗ và dữ liệu hợp lệ?"}
    C -- "Không" --> R["ROLLBACK / kết quả không thành công"]
    C -- "Có" --> D["Thêm enrollment và kiểm tra constraint"]
    D --> E{"Mọi thao tác thành công?"}
    E -- "Không" --> R
    E -- "Có" --> F["COMMIT"]
    F --> G["Xác nhận trạng thái được commit"]
~~~

**Không phải mọi DB có transaction đa bản ghi với cùng cam kết**, và không phải cứ có `BEGIN` là mọi lỗi concurrency biến mất. Cần đọc hợp đồng của DBMS, isolation level và constraint.

### 13.1. Transaction không phải mutex in-memory

Một `threading.Lock` chỉ điều phối những thread cùng thấy **chính object lock** đó. Nếu triển khai ba API server, mỗi server có một lock riêng, cả ba vẫn có thể cập nhật cùng DB.

DB transaction/constraint được áp dụng **ở nơi mọi writer gặp nhau** là một cách bảo vệ dữ liệu dùng chung rộng hơn.

### 13.2. Commit không tự gửi email thành công

Giả sử transaction commit đăng ký lớp rồi ứng dụng gửi email xác nhận. Nếu gửi email lỗi, DB **không thể tự rollback email hoặc hành vi của hệ thống bên ngoài** theo một local DB transaction.

Những yêu cầu liên quan nhiều hệ thống cần xử lý qua **outbox, idempotency, retry hoặc saga/compensation** theo mức độ phức tạp.

## 14. ACID: bốn thuộc tính cần hiểu đúng

ACID là tên viết tắt thường dùng khi nói về các tính chất transaction:

| Thuộc tính | Ý nghĩa khái niệm | Ví dụ |
| --- | --- | --- |
| **Atomicity** | Transaction hoàn thành như một đơn vị, hoặc các thay đổi của nó không được commit | Trừ số chỗ và ghi đăng ký cùng thành công |
| **Consistency** | Transaction tuân thủ các ràng buộc dữ liệu và hợp đồng được thiết kế | Không có `available < 0`, không trùng khóa |
| **Isolation** | Những transaction đồng thời được quan sát theo bảo đảm của mức cô lập | Tránh một số interleaving gây sai |
| **Durability** | Khi commit được xác nhận theo cấu hình, dữ liệu tồn tại qua những loại lỗi mà hệ thống hứa | Transaction không mất chỉ vì process ứng dụng restart |

### 14.1. ACID Consistency không có nghĩa DB biết mọi quy tắc nghiệp vụ

Nếu không khai báo `UNIQUE(student_id, course_id)`, DB có thể lưu hai enrollment giống nhau mà **không vi phạm constraint nào nó biết**. “Có ACID” không khiến DB suy ra điều kiện một học viên chỉ đăng ký một lần.

### 14.2. Isolation có nhiều mức

Các khái niệm thường gặp gồm:

- **Read Committed:** đọc dữ liệu theo các cam kết của hệ, nhưng tùy engine vẫn có thể gặp những hiện tượng concurrency khác.
- **Repeatable Read:** tăng bảo đảm cho việc đọc lại trong transaction theo cách DBMS định nghĩa.
- **Serializable:** hướng tới hiệu ứng tương đương một lịch transaction tuần tự theo mô hình, có thể phải **abort/retry** khi xung đột.

Tên isolation level giống nhau **không đảm bảo hai DBMS xử lý mọi hiện tượng giống hệt nhau**. Hãy kiểm tra tài liệu engine và các kiểu truy vấn cụ thể.

### 14.3. Durability chịu ảnh hưởng cấu hình

DBMS có thể cho phép điều chỉnh chế độ đồng bộ để đổi hiệu năng lấy mức an toàn theo giả định. Ví dụ điều chỉnh việc đồng bộ log xuống thiết bị có thể thay đổi **phạm vi lỗi mà commit được bảo vệ**.

Không được lấy một cấu hình dùng để benchmark trong môi trường thử nghiệm rồi mặc nhiên dùng cho dữ liệu quan trọng.

## 15. WAL, journaling và khôi phục sau crash

Một DBMS cần giải quyết trường hợp:

~~~text
Transaction đang sửa nhiều trang dữ liệu
    -> process/OS crash giữa chừng
    -> khởi động lại
    -> dữ liệu phải ở trạng thái được phép theo contract
~~~

**Write-Ahead Logging (WAL)** là một họ kỹ thuật ghi thông tin phục hồi vào log **trước khi** áp dụng/công bố các thay đổi liên quan theo quy tắc engine. Khi khởi động lại, DBMS dùng log và metadata để **redo/undo hoặc phục hồi** trạng thái phù hợp.

### 15.1. Log của DB khác log sự kiện của ứng dụng

| Loại log | Mục tiêu chính | Có nên tự ý xóa? |
| --- | --- | --- |
| **Application event log** | Lưu các sự kiện có nghĩa nghiệp vụ | Theo retention, snapshot và audit contract |
| **WAL/journal của DB** | Duy trì transaction và recovery nội bộ | **Không**, chỉ dùng API/công cụ của DBMS |
| **Operational log** | Debug, giám sát, chẩn đoán | Theo bảo mật, retention, backup riêng |

Một event JSON Lines do ứng dụng tự append **không tự có** mọi bảo đảm recovery của WAL trong DBMS.

### 15.2. SQLite và WAL mode

SQLite hỗ trợ **WAL journaling mode** trong các cấu hình phù hợp; chế độ này thường giúp reader và một writer hoạt động đồng thời tốt hơn trong nhiều workload cục bộ so với một số chế độ journal khác.

Nhưng:

- SQLite vẫn có các giới hạn đồng thời ghi theo mô hình của nó.
- Các file phụ như WAL/shared-memory có **vòng đời do SQLite quản lý**.
- Backup chỉ copy file `.db` một cách tùy tiện khi DB đang hoạt động có thể không tạo snapshot nhất quán.
- Cần dùng **SQLite backup API**, các cách snapshot được hỗ trợ hoặc quy trình tắt DB đúng cách.
- Có những giới hạn về môi trường filesystem và nhiều máy; **không mặc định** đặt SQLite WAL trên network filesystem rồi chia sẻ writer giữa nhiều host là an toàn/được hỗ trợ.

### 15.3. Recovery không thay thế backup

WAL giúp DB phục hồi trước **một số kiểu crash**, nhưng nếu ổ đĩa bị phá hỏng, người dùng xóa nhầm toàn bộ bảng hoặc ransomware sửa dữ liệu, WAL không tự trở thành bản backup độc lập an toàn.

## 16. Ví dụ SQLite: lưu đăng ký lớp có ràng buộc

Ta dùng **SQLite trong một tệp cục bộ** và thư viện chuẩn Python để minh họa lựa chọn nằm giữa tệp JSON tự quản lý và DB server. Mục tiêu:

- Một lớp `CS101` ban đầu có **2 chỗ**.
- Mỗi yêu cầu có `request_id` duy nhất để nhận diện retry.
- Không để `available` âm.
- Không ghi trùng cùng yêu cầu.
- Việc trừ chỗ và thêm bản ghi đặt chỗ thuộc **một transaction**.

Đây là ví dụ học thuật. Không tự suy rằng mã đã được chạy hoặc đã qua review sản xuất.

### 16.1. Khởi tạo schema

~~~python
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path("enrollment_demo.sqlite3")


def open_db():
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    # Bật ràng buộc FK cho đúng connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_db() -> None:
    with closing(open_db()) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS courses (
                    course_id TEXT PRIMARY KEY,
                    available INTEGER NOT NULL
                        CHECK (available >= 0)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS reservations (
                    request_id TEXT PRIMARY KEY,
                    course_id TEXT NOT NULL
                        REFERENCES courses(course_id),
                    student_id TEXT NOT NULL
                )
            """)
            conn.execute("""
                INSERT INTO courses(course_id, available)
                VALUES (?, ?)
                ON CONFLICT(course_id) DO NOTHING
            """, ("CS101", 2))
~~~

**Quan trọng:** `ON CONFLICT ... DO NOTHING` không đặt lại số chỗ khi chạy lại ví dụ. Nếu file DB đã tồn tại với dữ liệu từ một lần thử trước, các `assert` minh họa sau đó có thể không đúng với trạng thái cũ. Khi tự thực hành, hãy dùng **một bản DB thử nghiệm mới**, hoặc reset dữ liệu **trong môi trường thử nghiệm có chủ đích**, không xóa DB sản xuất.

### 16.2. Transaction đặt chỗ

~~~python
def reserve(
    course_id: str,
    student_id: str,
    request_id: str,
) -> bool:
    if not course_id or not student_id or not request_id:
        raise ValueError("Thiếu định danh")

    with closing(open_db()) as conn:
        with conn:
            # Trong SQLite, BEGIN IMMEDIATE chủ động lấy quyền
            # bắt đầu transaction có ý định ghi.
            conn.execute("BEGIN IMMEDIATE")

            prior = conn.execute(
                "SELECT course_id, student_id "
                "FROM reservations WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            if prior is not None:
                if prior != (course_id, student_id):
                    raise ValueError(
                        "request_id đã dùng với nội dung khác"
                    )
                return True  # Retry cùng request: trả kết quả cũ.

            updated = conn.execute("""
                UPDATE courses
                SET available = available - 1
                WHERE course_id = ? AND available > 0
            """, (course_id,))
            if updated.rowcount != 1:
                return False  # Không còn chỗ hoặc course không tồn tại.

            conn.execute("""
                INSERT INTO reservations(request_id, course_id, student_id)
                VALUES (?, ?, ?)
            """, (request_id, course_id, student_id))
            return True
~~~

### 16.3. Vì sao `BEGIN IMMEDIATE` trong ví dụ?

Trong một SQLite DB file được dùng đúng trên filesystem được hỗ trợ, `BEGIN IMMEDIATE` giúp **tuần tự hóa ý định ghi trước khi SELECT kiểm tra `request_id`**, thay vì để hai transaction đều đọc “chưa có ID” rồi xung đột khi ghi. Những writer khác có thể phải đợi hoặc nhận lỗi **database is locked** nếu hết timeout.

Đây là **lựa chọn phục vụ demo**; không phải khuyến nghị mọi transaction của mọi SQLite app đều phải `BEGIN IMMEDIATE`. Transaction chỉ đọc không nên vô cớ chặn writer; DB server có giao thức khác. Cần xét phiên bản, journal mode, thời lượng transaction, tải và mã lỗi thực tế.

### 16.4. Vì sao hai thao tác thuộc cùng commit?

Nếu `UPDATE` giảm số chỗ xong nhưng `INSERT` vi phạm constraint hoặc ném exception, block `with conn:` của Python sqlite3 **rollback transaction** khi rời block vì exception; sau đó `closing` đóng connection.

Nếu thành công, block commit cả hai. Nếu `updated.rowcount != 1`, hàm trả `False`; transaction không sửa hàng và được commit không có thay đổi nghiệp vụ.

**Lưu ý về Python:** context manager của `sqlite3.Connection` giúp commit/rollback khi ra khỏi block, nhưng **không tự đóng connection**. Vì thế ví dụ kết hợp `contextlib.closing` để giải phóng connection rõ ràng.

### 16.5. Truy vấn kết quả

~~~python
def snapshot():
    with closing(open_db()) as conn:
        available = conn.execute(
            "SELECT available FROM courses WHERE course_id = ?",
            ("CS101",),
        ).fetchone()
        count = conn.execute(
            "SELECT COUNT(*) FROM reservations WHERE course_id = ?",
            ("CS101",),
        ).fetchone()
        return available[0], count[0]


# Trên DB THỬ NGHIỆM MỚI:
# initialize_db()
# assert reserve("CS101", "SV001", "req-1")
# assert reserve("CS101", "SV001", "req-1")  # Retry idempotent
# assert reserve("CS101", "SV002", "req-2")
# assert not reserve("CS101", "SV003", "req-3")
# assert snapshot() == (0, 2)
~~~

**Giới hạn của `snapshot()`:** hai câu `SELECT` trên một connection đang không giữ read transaction rõ ràng có thể quan sát **hai thời điểm khác nhau** nếu writer khác commit ở giữa. Để đọc một **snapshot nhất quán** dưới concurrency, phải bao cả hai SELECT trong một transaction đọc phù hợp hoặc gộp thành một truy vấn có ngữ nghĩa nhất quán theo engine.

### 16.6. Phân biệt idempotency và tính duy nhất của sinh viên

Schema demo chỉ `UNIQUE(request_id)`. Nếu một sinh viên dùng **hai request_id khác nhau**, anh ta có thể giữ **hai chỗ** nếu còn capacity. Nếu yêu cầu nghiệp vụ là **mỗi sinh viên chỉ được giữ một chỗ trong mỗi lớp**, cần thêm constraint như `UNIQUE(course_id, student_id)` và quyết định cách xử lý kết quả khi constraint vi phạm.

**Một transaction chỉ làm đúng những bất biến mà schema và code thực sự áp đặt.**

## 17. Cập nhật đồng thời: tệp và DB giải bài toán khác nhau thế nào?

Giả sử `available=1`, hai request A/B cùng đăng ký.

### 17.1. Mô hình read–modify–write trên tệp, không khóa

~~~text
A đọc: available = 1
B đọc: available = 1
A ghi snapshot: available = 0 và báo OK
B ghi snapshot: available = 0 và báo OK
~~~

Cuối cùng file vẫn chứa số không âm `0`, nhưng có **hai xác nhận thành công cho một chỗ**. Hai lệnh ghi file hoàn chỉnh không giải quyết được bất biến `confirmed + available = initial`.

### 17.2. Dùng file lock có giải quyết được không?

Một giao thức khóa liên tiến trình có thể giúp nếu **tất cả writer cùng tôn trọng khóa**, lock có semantics phù hợp với filesystem, và đoạn critical section bao trọn **đọc–kiểm tra–ghi–commit**.

Tuy nhiên ứng dụng phải tự xử lý:

- Phân tán khóa giữa nhiều host.
- Crash khi đang giữ/sửa file.
- File metadata và phiên bản.
- Reader thấy snapshot nhất quán.
- Bản backup và recovery.
- Lỗi lưu trữ, permission và partial write.

Những công việc này khiến việc tự quản lý tệp trở nên **phức tạp gần giống xây một hệ dữ liệu nhỏ**.

### 17.3. Conditional UPDATE trong DB

~~~sql
UPDATE courses
SET available = available - 1
WHERE course_id = 'CS101' AND available > 0;
~~~

Trong DBMS phù hợp, kiểm tra điều kiện và cập nhật hàng diễn ra dưới **cơ chế concurrency control của engine**. Ứng dụng kiểm tra số hàng bị cập nhật để xác định có thành công không, rồi thực hiện những thay đổi liên quan **cùng transaction**.

**Đừng chỉ chạy SELECT rồi UPDATE tách rời và coi hai câu là một hành động nguyên tử.**

## 18. Index, truy vấn và cấu trúc dữ liệu

Một DBMS phải quyết định cách tổ chức dữ liệu sao cho không cần quét toàn bộ mọi lúc. Cấu trúc thường gặp:

- **B-tree/B+ tree:** hỗ trợ tìm kiếm khóa và phạm vi theo thứ tự, có chiều cao cây nhỏ trong nhiều workload.
- **Hash-based index:** thích hợp một số truy vấn equality theo engine, nhưng không tự hỗ trợ sort/range giống B-tree.
- **Inverted index:** hỗ trợ tìm theo term trong tài liệu/full-text.
- **Column-oriented layout:** tối ưu quét một số cột trong phân tích dữ liệu.

### 18.1. Ví dụ truy vấn

~~~sql
CREATE INDEX idx_enrollments_course
ON enrollments(course_id);

SELECT student_id
FROM enrollments
WHERE course_id = ?
ORDER BY student_id;
~~~

Index giúp ích khi query planner có thể sử dụng theo cấu trúc và thống kê dữ liệu phù hợp. Nhưng index thêm dung lượng và có **chi phí cập nhật khi INSERT/UPDATE/DELETE**.

### 18.2. Không suy “SQL nhanh hơn mọi cách đọc tệp”

Nếu một ứng dụng chỉ mở một JSON file 2 KB **một lần khi khởi động**, chạy DB server, thiết lập connection và query có thể không mang lại lợi ích đáng kể. Với workload **truy vấn lọc theo nhiều trường trên hàng triệu bản ghi**, DB/index có thể cải thiện mạnh khả năng phát triển và vận hành.

Lựa chọn phải theo **mẫu truy cập**, không chỉ kích thước dữ liệu.

## 19. Một DB server giải quyết thêm những gì?

Khi nhiều client/process/máy phải đọc ghi cùng bộ dữ liệu, DB server thường bổ sung:

- Giao thức kết nối qua mạng và xác thực client.
- Quản lý nhiều session/transaction.
- Phân quyền theo user/role và schema.
- Bộ nhớ cache và công cụ giám sát tập trung.
- Backup, replication, failover theo sản phẩm/cấu hình.
- Cơ chế đồng thời được thiết kế cho nhiều writer.

~~~mermaid
flowchart LR
    A["Web instance A"] --> P["Connection pool"]
    B["Web instance B"] --> P
    C["Worker nền"] --> P
    P --> D["DB server"]
    D --> S["Data + log + index"]
~~~

### 19.1. Dùng DB server không tự có high availability

Một DB server duy nhất trên một máy vẫn có thể là **single point of failure**. Replication và failover phải được cấu hình, kiểm tra tính đúng và vận hành. Các cơ chế này có thể làm tăng chi phí và độ phức tạp.

### 19.2. Kết nối mạng tạo độ trễ

Một query tới DB server qua mạng có thể chịu:

\[
T_{\mathrm{query}}\approx
T_{\mathrm{network}}+
T_{\mathrm{queue}}+
T_{\mathrm{DB\ CPU/I/O}}+
T_{\mathrm{return}}.
\]

Đây là phân rã **khái niệm**, có thể có chồng lấp. SQLite nhúng tránh một số round-trip tới DB server riêng, nhưng vẫn chịu I/O, locks, query processing và các giới hạn khác.

### 19.3. Connection pool không thay thế transaction

Pool giúp tái sử dụng connection và giới hạn số kết nối, nhưng không tự ngăn một giao dịch mất cập nhật. Phải bắt đầu/commit/rollback transaction đúng phạm vi, kể cả khi connection được tái sử dụng giữa request.

## 20. Dữ liệu dạng tệp lớn và object storage

Ảnh, video, bản PDF hoặc file zip thường có đường truy cập khác dữ liệu quan hệ. Một giải pháp điển hình:

~~~text
DBMS: metadata
    document_id, owner_id, mime_type, byte_size, object_key, checksum

Object storage:
    bytes ảnh/video/tệp lớn
~~~

**Object storage** thường cung cấp những thao tác như tạo/lấy/xóa object, metadata, quyền và các chính sách lưu trữ theo nhà cung cấp. Nó không nên được coi là “một thư mục POSIX có thể mở bằng `os.open`” nếu dịch vụ không cam kết cùng semantics.

### 20.1. Khi nào BLOB trong DB phù hợp?

BLOB trong DB có thể phù hợp nếu:

- Kích thước tương đối nhỏ và cần giao dịch nhất quán cùng metadata.
- Hệ thống ít file và quản trị dễ hơn khi dùng cùng cơ chế backup.
- Truy cập gắn chặt với một bản ghi.

Nhưng với file rất lớn, nhiều người tải, có CDN và chính sách lưu trữ riêng, object storage có thể phù hợp hơn. **Không có ngưỡng kích thước cố định** áp dụng cho mọi DB/app.

### 20.2. DB metadata và object có thể lệch nhau

Nếu upload object xong nhưng INSERT metadata thất bại, ta có **orphan object**. Nếu ghi metadata trước khi upload hoàn tất, user có thể thấy file chưa tồn tại.

Thiết kế phải nêu rõ **trạng thái upload, điểm công bố, cleanup/reconciliation, retry và kiểm tra checksum**, vì DB transaction không tự bao trùm object store.

### 20.3. Lựa chọn tier lưu trữ

Một số object store có mức nóng/lạnh, chính sách lifecycle và chi phí truy xuất khác nhau. Khi chọn phải xét **tần suất đọc, độ trễ phục hồi, dung lượng và chi phí request/egress** chứ không chỉ giá mỗi GB lưu trữ.

## 21. Khả năng mở rộng: số bản ghi không phải chỉ số duy nhất

Hai hệ thống đều lưu 1 triệu record nhưng nhu cầu khác:

| Hệ thống | Đặc điểm | Khó khăn nổi bật |
| --- | --- | --- |
| Import báo cáo tháng | Ghi một lần, đọc phân tích hàng loạt | Throughput quét, compression, batch |
| Học viên làm quiz | Nhiều cập nhật nhỏ, có yêu cầu không trùng | Transaction, concurrency, index |
| Thư viện ảnh | Object lớn, nhiều request tải | Bandwidth, CDN, metadata, retention |
| Telemetry | Ghi append tần suất cao, retention ngắn | Ingestion, compaction, storage lifecycle |
| Ghi chú desktop | Một người, offline, dữ liệu vừa phải | Đơn giản, đồng bộ sau này, backup |

### 21.1. Quy mô theo chiều nào?

- **Dung lượng lưu trữ** (GB/TB).
- **Số record**.
- **Số lần ghi/giây** và kích thước mỗi ghi.
- **Số query/giây**, loại query, số người đồng thời.
- **Số writer độc lập**.
- **Số vùng/thiết bị cần chia sẻ**.
- **Yêu cầu thời gian phản hồi** như p95/p99.
- **Khối lượng restore/backup** và thời gian downtime.

Một tệp lớn đọc tuần tự có thể hoạt động rất tốt; một file nhỏ bị hàng trăm writer tranh nhau sửa có thể khó quản lý hơn nhiều.

## 22. Chọn theo mẫu truy cập và thay đổi

Các thao tác chính:

| Mẫu truy cập | Tệp ứng dụng | DBMS |
| --- | --- | --- |
| Đọc toàn bộ cấu hình lúc startup | Rất phù hợp khi nhỏ và kiểm soát một writer | Có thể không cần thiết |
| Ghi snapshot thỉnh thoảng | Phù hợp nếu có atomic replace/backup | Phù hợp nếu cần query hoặc transaction |
| Append log liên tục | Thích hợp với append-only + recovery rõ | Phù hợp khi cần index/query/retention phức tạp |
| Tìm theo khóa | Tự xây index hoặc quét | Thường có index và query engine |
| Truy vấn theo nhiều trường | Lập trình nhiều code đọc/parse | SQL/query engine giúp đáng kể |
| Cập nhật nhiều record cùng lúc | Khó nếu tự tạo transaction/recovery | Transaction/constraint có thể giúp |
| Nhiều writer độc lập | Khóa và conflict phức tạp | Có concurrency control được thiết kế |
| Chia sẻ nhiều server | File share semantics phức tạp | DB server/distributed store thường phù hợp hơn |
| Lưu file ảnh/video lớn | File/object store tự nhiên | DB metadata + object thường hợp lý |
| Phân tích cột hàng loạt | CSV/Parquet có thể tốt | OLAP/columnar DB hoặc query engine phù hợp |

### 22.1. Một kiến trúc có thể dùng nhiều cách lưu cùng lúc

Ví dụ ứng dụng học tập:

- `config.toml` hoặc JSON tệp cho cấu hình triển khai.
- SQLite cho **offline progress** của ứng dụng cục bộ.
- PostgreSQL cho user/khóa học/đăng ký trên server.
- Object storage cho video hoặc file bài nộp.
- JSON Lines hoặc hệ thống log/telemetry cho event vận hành.

**Không cần cưỡng ép tất cả dữ liệu vào một công nghệ duy nhất.** Quan trọng là xác định **nguồn sự thật** cho từng loại dữ liệu và cơ chế đồng bộ giữa các nguồn.

## 23. Tiêu chí nhất quán: một writer hay nhiều writer?

### 23.1. Một writer, nhiều reader

Với tệp cấu hình do một tiến trình duy nhất ghi snapshot, atomic replace có thể đủ trong những điều kiện phù hợp. Reader có thể mở file mới và thấy **bản cũ hoặc bản mới**, không phải bản ghi dở, nếu filesystem/API thực hiện hợp đồng đó.

Tuy nhiên reader có thể đang giữ handle tới bản cũ và OS/cache ảnh hưởng quan sát; cần đặt quy tắc version/refresh nếu quan trọng.

### 23.2. Nhiều writer trên một máy

Một file cần khóa **liên tiến trình** với phạm vi và semantics đúng, không chỉ lock giữa thread trong một process. Cần phục hồi khi process crash và quản lý quyền.

SQLite có thể đơn giản hóa ở một số ứng dụng đa process **trên filesystem cục bộ được hỗ trợ**, nhưng vẫn cần xem chế độ journal, timeout, long transaction và contention.

### 23.3. Nhiều writer qua nhiều máy

Nếu nhiều server cần cập nhật trạng thái chung, đòi hỏi DB server/distributed storage hoặc giao thức phối hợp phù hợp. Chia sẻ một file qua network filesystem **không tự tạo transaction nhiều máy**, ngay cả khi file có tên giống nhau trên mọi máy.

### 23.4. Sở hữu dữ liệu giúp giảm xung đột

Một thiết kế có thể phân công **mỗi record/shard chỉ một owner writer**, để các tác vụ khác gửi yêu cầu qua queue. Điều này có thể giảm xung đột nhưng vẫn cần đảm bảo **durability, retry, failover và ordering** của owner/queue.

## 24. Mô hình lỗi: “đọc được sau restart” chưa đủ

Hãy đặt những câu hỏi cụ thể:

1. Nếu tiến trình chết **trước** khi gọi fsync/commit, trạng thái nào được phép tồn tại?
2. Nếu chết **sau khi trả thành công**, đã hứa điều gì với người dùng?
3. Nếu mất điện ngay sau rename/commit, có thể mất bản mới không theo cấu hình?
4. Nếu máy chứa dữ liệu hỏng, có bản sao nào **độc lập**?
5. Nếu người dùng xóa nhầm hôm qua, có thể phục hồi đúng mốc không?
6. Nếu DB đang thực hiện restore, hệ thống có thể phục vụ request không?
7. Sau restore, ID và event có thể được replay/retry an toàn không?

Không chọn giải pháp chỉ dựa trên câu “đã ghi file rồi”; **yêu cầu khả năng phục hồi phải được thiết kế trước khi có sự cố**.

### 24.1. RPO và RTO

- **RPO (Recovery Point Objective)**: mục tiêu về **lượng dữ liệu tối đa có thể mất**, thường diễn tả bằng khoảng thời gian giữa điểm phục hồi và thời điểm sự cố.
- **RTO (Recovery Time Objective)**: mục tiêu về **thời gian khôi phục dịch vụ** sau sự cố.

Ví dụ:

~~~text
RPO = 5 phút: mục tiêu có thể chấp nhận mất dữ liệu tối đa tương đương 5 phút.
RTO = 30 phút: mục tiêu đưa dịch vụ trở lại trong vòng 30 phút.
~~~

Đây là **mục tiêu thiết kế**, không phải bảo đảm tự động chỉ vì ghi thông số vào tài liệu.

### 24.2. Đừng nhầm RPO=0 với “không bao giờ mất thứ gì”

RPO=0 trong một kiến trúc được định nghĩa nghiêm ngặt cần kiểm tra những loại sự cố và commit/replication contract mà nó bảo vệ. Nó không tự bảo đảm khôi phục khỏi **xóa nhầm hợp lệ** hoặc tấn công sửa dữ liệu đã nhân bản sang mọi bản sao.

## 25. Backup, restore và phiên bản hóa

Một hệ lưu trữ chỉ đáng tin khi có thể **khôi phục**, không phải chỉ có một nút “backup”.

### 25.1. Lựa chọn backup

| Nhu cầu | Cách tiếp cận |
| --- | --- |
| Ít tệp cấu hình | Copy/snapshot có phiên bản, kiểm tra checksum và quyền |
| Tệp đang bị sửa thường xuyên | Snapshot nhất quán hoặc ứng dụng tạm ngừng ghi theo quy trình |
| SQLite đang hoạt động | Dùng API backup của SQLite hoặc phương pháp được hỗ trợ |
| PostgreSQL/DB server | Backup logic/physical và các phương án phục hồi theo DBMS |
| Object storage | Versioning/replication/lifecycle và các phương án khôi phục theo provider |

**Đừng mặc định copy một tệp DB đang được ghi là một bản backup nhất quán.** Cần xác nhận với engine và journal mode.

### 25.2. Backup phải được kiểm tra bằng restore

Một quy trình tối thiểu:

1. Tạo backup theo lịch và retention.
2. Lưu bản sao ở nơi có **phạm vi lỗi/credential** phù hợp.
3. Ghi nhận version của schema/ứng dụng tương thích.
4. Thử **restore vào môi trường riêng**, không ghi đè sản xuất.
5. Kiểm tra số record, checksum, bất biến và quyền truy cập.
6. Đo thời gian restore thực tế so với **RTO**.
7. Xác nhận phần dữ liệu mất thực tế so với **RPO**.

Nếu không định kỳ thử restore, không có bằng chứng đáng tin rằng bản backup có thể cứu hệ thống khi sự cố xảy ra.

### 25.3. Retention và quyền xóa

Không phải mọi dữ liệu cần giữ vô hạn. Có thể phải xóa theo chính sách, quyền riêng tư hoặc chi phí. Bản backup, log, cache và object version cũng cần xem xét **retention/xóa hợp lệ**; lưu nhiều bản sao có thể làm việc xóa thông tin trở nên khó hơn.

## 26. Bảo mật và quyền truy cập dữ liệu

Dữ liệu bền vững có thể chứa tên học viên, điểm, email, token hoặc thông tin giao dịch. Chọn tệp hay DBMS không loại bỏ trách nhiệm **phân quyền, bảo vệ bí mật và kiểm soát vòng đời**.

### 26.1. Quyền ở tầng hệ điều hành

Với tệp, OS/filesystem có thể hỗ trợ quyền đọc/ghi, ACL, phân biệt owner/nhóm và các cơ chế mã hóa thiết bị/tệp. Nếu ứng dụng ghi file cấu hình chứa **API secret** vào thư mục ai cũng đọc được, việc dùng JSON hay YAML không làm secret an toàn. Tránh lưu credential trong log, source control hoặc bản export không kiểm soát.

### 26.2. Quyền trong DBMS

DB server có thể bổ sung **user/role, quyền schema/bảng, audit** và những cơ chế bảo mật khác theo engine. Một số hệ hỗ trợ chính sách phân quyền ở mức hàng; vẫn cần cấu hình và kiểm tra quyền nghiệp vụ.

**Không được** kết luận “có DB server nên mọi bản ghi đã được phân quyền tốt”. Connection có quyền quản trị rộng có thể khiến lỗi API ảnh hưởng toàn bộ dữ liệu.

### 26.3. Mã hóa khi truyền và khi lưu

- **At rest:** mã hóa thiết bị, tệp, volume hoặc lớp lưu trữ theo yêu cầu.
- **In transit:** mã hóa kênh giữa ứng dụng và DB/server/object storage, ví dụ TLS khi phù hợp.
- **In use:** dữ liệu có thể hiện trong RAM đã giải mã; vẫn cần giới hạn quyền tiến trình.

Mã hóa không tự phòng lỗi xóa nhầm hoặc phân quyền ứng dụng sai.

### 26.4. SQL injection và tham số hóa

Không nối dữ liệu người dùng trực tiếp vào chuỗi SQL:

~~~python
# KHÔNG AN TOÀN: ghép SQL từ input.
# query = "SELECT * FROM students WHERE id='" + user_id + "'"
~~~

Thay bằng parameterized query:

~~~python
row = conn.execute(
    "SELECT student_id, display_name "
    "FROM students WHERE student_id = ?",
    (user_id,),
).fetchone()
~~~

Tham số hóa tách **giá trị dữ liệu** khỏi cấu trúc SQL nhưng không thay thế **authorization, validation, giới hạn truy vấn**.

### 26.5. Tệp và path traversal

Nếu ứng dụng lưu ghi chú bằng tên file lấy từ input người dùng, không được ghép input không tin cậy vào path rồi mở. Giá trị như **../secrets** có thể khiến chương trình đọc/ghi ngoài thư mục dự kiến. Cần dùng **ID nội bộ**, mapping và API filesystem an toàn với path/symlink theo môi trường.

## 27. Tính nhất quán giữa DB, cache và tệp

Ứng dụng thường giữ nhiều bản sao trạng thái:

~~~mermaid
flowchart LR
    A["API"] --> C["Cache trong RAM"]
    A --> D["DB nguồn sự thật"]
    D --> O["Object storage / bản xuất"]
    D --> E["Events và analytics"]
~~~

### 27.1. Cache có thể cũ

Giả sử DB đã cập nhật điểm học viên từ 80 lên 90 nhưng cache vẫn giữ 80. Chương trình đọc từ cache có thể trả **dữ liệu cũ** dù transaction DB đã commit.

Cần định nghĩa **cache consistency contract**: dữ liệu được phép trễ bao lâu? Có cần read-your-writes không? Điều gì xảy ra nếu invalidation thất bại?

### 27.2. Một nguồn sự thật

Nếu DB là **source of truth**, các bản export, cache và search index thường là **dữ liệu dẫn xuất**. Chúng cần cơ chế cập nhật, tái tạo và đối soát. Không nên để hai nguồn có quyền sửa độc lập mà không quy định cách giải quyết xung đột.

### 27.3. Dual write có rủi ro

~~~text
1. INSERT vào DB thành công
2. Ghi file export thất bại
~~~

Thứ tự ngược lại cũng có thể lỗi giữa chừng. Hướng xử lý:

- Chọn **một nơi là nguồn sự thật**, nơi kia rebuild được.
- Dùng **transactional outbox** cho event phát ra sau commit khi phù hợp.
- Thiết kế **retry/idempotency**.
- Có **reconciliation job** để phát hiện và sửa lệch.

Không gọi hai thao tác I/O riêng biệt là một transaction nguyên tử chỉ vì chúng nằm trong một hàm.

### 27.4. Search index cập nhật chậm hơn DB

Khi hệ có DB nguồn và search index, kết quả tìm kiếm có thể **trễ hơn** DB. Cần nói rõ với người dùng và kiểm tra lại nguồn sự thật cho hành động đòi nhất quán mạnh trước khi commit.

## 28. Schema evolution và migration

Ứng dụng v1 lưu:

~~~json
{"student_id":"SV001","full_name":"Nguyễn An"}
~~~

v2 muốn đổi thành:

~~~json
{
  "schema_version": 2,
  "student_id": "SV001",
  "given_name": "An",
  "family_name": "Nguyễn"
}
~~~

Chuyển một tên đầy đủ thành phần tên **không luôn xác định duy nhất** trong mọi ngôn ngữ/văn hóa. Migration có thể cần kiểm tra thủ công hoặc mô hình linh hoạt hơn.

### 28.1. Migration cho tệp

1. Liệt kê các file trong phạm vi.
2. Đọc schema version và validate bản cũ.
3. Transform dữ liệu.
4. Ghi bản mới bằng phương pháp chống hỏng file.
5. Giữ backup/version hoặc rollback plan.
6. Đối soát ID, checksum, số file và bất biến.

Không sửa hàng loạt file sản xuất nếu không biết **file nào đã chuyển** khi job crash giữa chừng.

### 28.2. Migration cho DB

~~~sql
ALTER TABLE students ADD COLUMN display_name TEXT;
~~~

Thêm cột chỉ là một bước. Còn cần backfill, cập nhật code, triển khai tương thích, thử với dữ liệu thực và cuối cùng bỏ cột cũ khi an toàn. Khả năng transactional DDL tùy DBMS.

### 28.3. Expand–migrate–contract

1. **Expand:** thêm field/cột mới nhưng còn hỗ trợ cấu trúc cũ.
2. **Migrate:** cập nhật dần dữ liệu cũ, kiểm tra tiến độ.
3. **Contract:** bỏ field cũ khi các consumer đã chuyển, có rollback plan.

Không mặc định có thể đổi schema đồng thời trên **mọi client, worker, cache và bản export**.

## 29. Tính tương thích và định dạng trao đổi

| Loại dữ liệu | Tiêu chí quan trọng |
| --- | --- |
| File config riêng | Dễ đọc, mặc định, nâng cấp |
| JSON export | Documented schema, encoding, compatibility |
| CSV cho công cụ khác | Locale, quoting, separator, tên cột |
| DB schema nội bộ | Migration, constraint và query |
| Event nhiều consumer | Version, ordering, dedup, contract |
| File binary lưu dài hạn | Endianness, checksum, version, parser |

### 29.1. Tệp có thể là API

Nếu các nhóm khác dựa vào một JSON export, đổi tên field có thể phá hệ thống của họ. Cần **version và tài liệu hóa** như quản lý một API.

### 29.2. DB vẫn cần migration

Thêm một cột không cho null khi dữ liệu cũ chưa có giá trị có thể gây lỗi triển khai. Cần chuẩn bị default/backfill, thử migration và kiểm tra phiên bản ứng dụng cũ.

## 30. Kiểm tra integrity bằng checksum và manifest

**Checksum/hash** giúp phát hiện một số kiểu thay đổi byte, nhưng không tự giải quyết quyền truy cập hoặc tính đúng nghiệp vụ.

### 30.1. Ví dụ hash file theo chunk

~~~python
import hashlib


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
~~~

Hàm không phải nạp toàn bộ file vào RAM. Hash giúp so sánh byte, nhưng **kẻ tấn công sửa được cả file và manifest** có thể thay cả hai; cần chữ ký/HMAC và quản lý khóa nếu muốn xác thực chống sửa.

### 30.2. Manifest

~~~json
{
  "format_version": 1,
  "created_at": "2026-11-29T00:00:00Z",
  "files": [
    {
      "path": "records/part-0001.jsonl",
      "bytes": 1048576,
      "sha256": "example-digest-placeholder"
    }
  ]
}
~~~

Đây là ví dụ cấu trúc; chuỗi placeholder **không phải digest đã tính**. Việc commit **manifest cùng tập file** thành một snapshot nhất quán cũng cần giao thức rõ ràng.

### 30.3. Hash không thay validation

File có checksum chính xác vẫn có thể chứa số dư âm hoặc ID trùng. Cần kiểm tra schema, unique constraint và bất biến **riêng với kiểm tra byte integrity**.

## 31. Hiệu năng: đo mẫu truy cập thay vì so khẩu hiệu

Đường đi của thao tác có thể khác:

~~~text
File: serialize -> OS file cache -> storage
Đọc file: read -> parse -> tìm trong code ứng dụng

SQLite: SQL/API -> query engine/cache/index -> file storage

DB server: client -> network -> query engine/cache/index -> storage
~~~

### 31.1. Những phép đo cần thiết

| Phép đo | Ý nghĩa |
| --- | --- |
| Thời gian đọc cả snapshot | Phù hợp cấu hình hoặc batch |
| p50/p95/p99 latency | Độ trễ phân bố, kể cả phần đuôi |
| Ghi/giây với 1 và nhiều writer | Mức contention |
| Thời gian fsync/commit | Durability cost |
| Kích thước index/storage | Dung lượng và write amplification |
| CPU parse/serialize | Chi phí ứng dụng |
| Bộ nhớ đỉnh | Rủi ro đọc cả file và concurrency |
| Startup/replay duration | Khả năng phục hồi khi mở app |
| Backup/restore duration | Khả năng đạt RTO |
| Transaction retries/conflicts | Chi phí đồng thời |

### 31.2. Benchmark công bằng

1. Dùng **cùng dữ liệu** và thao tác nghiệp vụ.
2. Nêu rõ page cache nóng/lạnh.
3. So **cùng hợp đồng durability**: đừng so file ghi chưa fsync với DB commit đồng bộ.
4. Giữ tỷ lệ đọc/ghi và số writer giống thực tế.
5. Dùng nhiều kích thước dữ liệu, chạy nhiều lần.
6. Đo p95/p99 ngoài trung bình.
7. Ghi phiên bản runtime/OS/filesystem/hardware.

### 31.3. Dữ liệu nhỏ vẫn có thể cần DB

Một ứng dụng chỉ có 1.000 ghế nhưng **nhiều request đặt chỗ cùng lúc** có thể cần transaction hơn một file 50 GB chỉ đọc tuần tự. **Số byte không phải tiêu chí duy nhất.**

## 32. Chi phí phát triển và vận hành

Tổng chi phí có thể chia theo:

\[
\begin{aligned}
\text{Total cost} \approx\;&
\text{development}+\text{infrastructure}\\
&+\text{operations}+\text{recovery/risk}+\text{migration}.
\end{aligned}
\]

Đây là cách phân loại định tính, không phải công thức dự đoán tiền chính xác.

### 32.1. Tệp đơn giản ban đầu, nhưng có thể đắt về sau

Với file cấu hình, code ít và dễ vận hành. Nhưng nếu tự viết **index, lock nhiều writer, WAL/recovery, schema migration, backup và replication**, tổng chi phí có thể vượt dùng một DBMS phù hợp.

### 32.2. DB server có chi phí thường xuyên

Vận hành DB server thường đòi hỏi giám sát, backup/restore, nâng cấp phiên bản, migration, giới hạn connection/CPU/RAM/storage, tối ưu index, bảo mật và ứng cứu sự cố.

Nếu ứng dụng nhỏ, offline, một writer, **SQLite** hoặc tệp có thể giảm đáng kể những khoản này.

### 32.3. Managed service vẫn cần thiết kế đúng

DB managed có thể giảm gánh nặng hệ thống nhưng **không tự kiểm tra business invariant, query logic, authorization, retention và idempotency**. SLA và khả năng khôi phục phải được xác minh.

## 33. Trường hợp 1: cấu hình và ghi chú cục bộ

Một công cụ CLI có vài cấu hình:

~~~json
{
  "theme": "dark",
  "output_directory": "./results",
  "max_parallel_jobs": 4
}
~~~

Đặc điểm: một writer, dữ liệu nhỏ, đọc toàn bộ lúc startup, không cần JOIN hoặc truy vấn phức tạp.

**Lựa chọn có cơ sở:** file JSON/TOML/YAML theo format được ứng dụng hỗ trợ, với validation và atomic replace/backup theo yêu cầu.

### 33.1. Khi nào chuyển sang SQLite?

Khi ứng dụng bắt đầu lưu **hàng nghìn ghi chú, tìm theo tag/ngày, sửa từng phần hoặc nhiều cửa sổ/process truy cập**, SQLite có thể giúp với schema/index/transaction mà không cần máy chủ DB.

### 33.2. Cấu hình không phải dữ liệu người dùng

Nếu người dùng có hàng triệu ghi chú, không nên cố lưu toàn bộ vào một file config chỉ vì app ban đầu dùng JSON. **Phân biệt cấu hình và dữ liệu nghiệp vụ** để có vòng đời và cách backup khác nhau.

## 34. Trường hợp 2: ứng dụng học offline trên một thiết bị

Ứng dụng desktop muốn lưu:

~~~text
courses
lessons
progress(user_id, lesson_id, score, completed_at)
bookmarks
~~~

Đặc điểm:

- Cần offline, không muốn DB server.
- Có nhiều bảng và quan hệ.
- Truy vấn theo khóa học, ngày và trạng thái học.
- Khi hoàn tất bài, cần cập nhật progress và badge nhất quán.

**Lựa chọn có cơ sở:** SQLite với schema, index, transaction và backup API phù hợp.

### 34.1. Đồng bộ đa thiết bị là bài toán thêm

Nếu cần sync giữa laptop/điện thoại, có thể cùng bài được cập nhật offline trên hai máy, đồng hồ khác nhau, xung đột ghi hoặc request được gửi lại.

SQLite **không tự đồng bộ nhiều DB file qua mạng** chỉ bằng cách copy chúng. Cần giao thức sync, version/conflict resolution và nguồn sự thật hoặc mô hình phân tán khác.

### 34.2. Sao lưu SQLite đang hoạt động

Không nên chỉ copy file DB đang được mở mà bỏ qua chế độ journal/WAL. Dùng SQLite backup API hoặc quy trình snapshot được hỗ trợ, sau đó **thử restore**.

## 35. Trường hợp 3: đăng ký lớp học qua nhiều API server

Một dịch vụ có:

- 5 API instances.
- Nhiều học viên cùng tranh suất cuối.
- Tìm học viên theo khóa học và ngày.
- Quy tắc không đăng ký trùng và không overbooking.
- Backup, audit và quyền theo vai trò.

**Lựa chọn có cơ sở:** DBMS server với transaction, constraint và concurrency control phù hợp; có thể kết hợp cache/object storage ở các phần khác.

### 35.1. Bất biến trước công nghệ

\[
0\le\text{available},\qquad
\text{available}+\text{confirmed}=\text{initial capacity}.
\]

Mô hình giả định không có nhập thêm chỗ, hủy hoặc chuyển suất. Nếu nghiệp vụ có những sự kiện đó, **mở rộng bất biến** theo trạng thái mới.

### 35.2. Quy trình transaction

1. Nhận request và **idempotency key**.
2. Kiểm tra kết quả cũ nếu là retry.
3. Trừ chỗ **có điều kiện** nếu còn.
4. Tạo enrollment và kiểm tra unique constraint.
5. Commit cùng nhau và trả kết quả.

Nếu lỗi trước commit, rollback. Nếu client timeout sau commit, retry nhận ra kết quả cũ thay vì trừ thêm chỗ.

### 35.3. Vì sao một file chia sẻ không hấp dẫn?

Tự quản lý file qua năm server cần lock toàn hệ, recovery, consistent snapshot và giải quyết xung đột. Nếu không có lý do đặc biệt, đó là việc **tái triển khai nhiều phần của DBMS**.

## 36. Trường hợp 4: file bài nộp, ảnh và video

Một hệ học tập nhận ảnh đại diện 200 KB, PDF bài nộp 5 MB và video giảng dạy nhiều GB. Metadata gồm user, khóa học, thời gian, quyền xem và checksum.

**Lựa chọn có cơ sở:** lưu metadata/quan hệ trong DB; lưu nội dung trong object storage hoặc hệ tệp phù hợp theo quy mô và cách triển khai.

### 36.1. Upload có trạng thái

~~~text
PENDING -> UPLOADING -> VERIFIED -> PUBLISHED
                |
                +----> FAILED / EXPIRED
~~~

Object chưa upload đủ hoặc sai checksum **không nên được công bố** như file hợp lệ. Metadata và bytes cần có reconciliation khi một bước thất bại.

### 36.2. Phân quyền tải file

Không dùng tên object khó đoán làm biện pháp bảo mật duy nhất. Cần ACL, token/URL ký có thời hạn, authentication hoặc cơ chế phục vụ file phù hợp.

## 37. Trường hợp 5: log và dữ liệu phân tích

Một ứng dụng ghi hàng triệu event mỗi ngày, chủ yếu append; báo cáo quét dữ liệu theo ngày và loại event.

Lựa chọn tùy mục tiêu:

- JSON Lines/CSV cho import/export đơn giản.
- Parquet/columnar files cho analytics batch.
- Message queue/log ingestion và hệ thống time-series/analytics khi phù hợp.
- DB quan hệ nếu query và tải phù hợp.

### 37.1. Thước đo khác hệ thống đặt chỗ

Với analytics, quan tâm:

- Byte ingest/giây.
- Chi phí lưu/query theo tháng.
- Thời gian chạy truy vấn nhiều ngày.
- Data freshness và retention.
- Partitioning, compression, file size.

Không nhất thiết cần mỗi event xuất hiện ngay lập tức trên dashboard nếu hợp đồng chấp nhận trễ. Nhưng nếu log dùng để **kiểm toán quan trọng**, yêu cầu integrity và chống sửa có thể khắt khe hơn.

### 37.2. Không làm nghẽn DB giao dịch vì telemetry

Đưa mọi event vận hành vào DB chính mà không cân nhắc write amplification, index, retention có thể làm transaction nghiệp vụ chậm. Hãy đo tải và xem liệu cần **pipeline lưu riêng** cho telemetry.

## 38. Cây quyết định chọn nơi lưu

~~~mermaid
flowchart TD
    A["Cần lưu dữ liệu sau restart"] --> B{"Chủ yếu lưu file/blob lớn?"}
    B -- "Có" --> O["File/object storage + metadata khi cần"]
    B -- "Không" --> C{"Nhỏ, một writer, đọc cả snapshot?"}
    C -- "Có" --> F["Tệp có validation, atomic replace, backup"]
    C -- "Không" --> D{"Offline cục bộ và cần query/transaction?"}
    D -- "Có" --> S["SQLite / DB nhúng"]
    D -- "Không" --> E{"Nhiều client/server, transaction chung?"}
    E -- "Có" --> R["DBMS server phù hợp"]
    E -- "Không hoặc append analytics" --> L["Xem thêm event file, columnar, key-value hoặc hệ chuyên dụng"]
~~~

Đây là **cây gợi ý**, không phải thuật toán chọn công nghệ tuyệt đối. Mỗi nhánh còn phụ thuộc bảo mật, latency, dạng lỗi, RPO/RTO, chi phí, năng lực vận hành và nhu cầu tương lai.

### 38.1. Phân vân giữa file và SQLite

SQLite là **bước trung gian hữu ích** khi không cần DB server nhưng muốn index/SQL/transaction. Nếu chỉ lưu vài KB cấu hình và một writer, file vẫn có thể đơn giản hơn.

### 38.2. Phân vân giữa SQLite và DB server

Hỏi **ai cần ghi đồng thời và từ đâu**. Một app cục bộ có thể phù hợp SQLite; dịch vụ nhiều API instances qua mạng thường cần DB server hoặc một hệ dữ liệu cung cấp giao thức chia sẻ chung.

### 38.3. Phân vân giữa DB và object storage

Với file lớn, ít sửa từng byte, nhiều lượt tải và nhu cầu CDN, object storage có thể phù hợp. Metadata, quyền và quan hệ vẫn có thể nằm trong DB. Kiến trúc **lai** thường tự nhiên hơn cố ép một nơi lưu đáp ứng mọi mẫu truy cập.

## 39. Ma trận lựa chọn có trọng số

Trong một dự án, nhiều tiêu chí xung đột. Một cách giúp nhóm thảo luận rõ hơn là **gán trọng số cho yêu cầu và chấm theo giả định đã công bố**. Điểm số **không phải chân lý khách quan**; nó ghi lại ưu tiên ở thời điểm ra quyết định.

Giả sử xây một **ứng dụng học offline trên một máy**, có nhiều bảng tiến độ và cần transaction, nhưng chưa có nhiều máy ghi chung. Chọn thang điểm phù hợp từ 1 (kém phù hợp) tới 5 (rất phù hợp):

| Tiêu chí | Trọng số | Tệp JSON tự quản | SQLite | DB server riêng |
| --- | ---: | ---: | ---: | ---: |
| Dễ triển khai ban đầu | 4 | 5 | 4 | 2 |
| Truy vấn có cấu trúc | 3 | 2 | 5 | 5 |
| Chạy offline độc lập | 5 | 5 | 5 | 2 |
| Ít công vận hành | 3 | 5 | 4 | 1 |
| Transaction nhiều record | 4 | 2 | 5 | 5 |

Tổng điểm có trọng số:

\[
\text{score}(X)=\sum_i w_i s_{i,X}.
\]

Tính cho ví dụ:

\[
\begin{aligned}
\text{File}&=4\cdot5+3\cdot2+5\cdot5+3\cdot5+4\cdot2=74,\\
\text{SQLite}&=4\cdot4+3\cdot5+5\cdot5+3\cdot4+4\cdot5=88,\\
\text{DB server}&=4\cdot2+3\cdot5+5\cdot2+3\cdot1+4\cdot5=56.
\end{aligned}
\]

Với **những đánh giá chủ quan và giả định đã nêu**, SQLite là lựa chọn thuận lợi. Không có nghĩa SQLite sẽ luôn có điểm cao nhất cho mọi ứng dụng.

### 39.1. Điều gì xảy ra khi yêu cầu thay đổi?

Nếu một năm sau có **20 API server** và nhiều writer ghi chung, tiêu chí “offline độc lập” có thể giảm trọng số, trong khi tiêu chí “truy cập đồng thời qua mạng, phân quyền và HA” tăng mạnh. DB server có thể trở thành lựa chọn hợp lý hơn.

Đừng giữ quyết định chỉ vì bảng điểm một năm trước từng đúng với các yêu cầu cũ.

### 39.2. Ràng buộc cứng trước khi chấm điểm

Một số yêu cầu là **điều kiện bắt buộc**, không thể đổi bằng tổng điểm:

- Dữ liệu chỉ được lưu trong một vùng địa lý nhất định.
- Phải chạy offline hoàn toàn.
- Nhiều máy phải cùng ghi với transaction.
- Hạn chế tài nguyên của thiết bị nhúng.
- Phải khôi phục trong một RTO hoặc RPO đã cam kết.
- Phải dùng công nghệ nằm trong danh sách được tổ chức hỗ trợ.

Nếu một lựa chọn **không đáp ứng điều kiện bắt buộc**, loại nó trước khi chấm điểm những ưu/nhược mềm khác.

### 39.3. Ghi quyết định thành tài liệu kiến trúc

Một bản ghi quyết định (*architecture decision record*) có thể chứa:

~~~text
Context:
    Ứng dụng desktop, 1 user, offline, 20.000 ghi chú.

Decision:
    SQLite để lưu ghi chú, file JSON chỉ cho cấu hình.

Reason:
    Cần query theo tag/ngày, transaction, không muốn DB server.

Tradeoffs:
    Cần migration schema và backup đúng API SQLite.

Revisit when:
    Nhiều thiết bị ghi chung, cần đồng bộ qua server hoặc tốc độ ghi thay đổi lớn.
~~~

Mục tiêu không phải tạo nhiều tài liệu, mà là giữ được **lý do lựa chọn và điều kiện khiến lựa chọn cần được xem lại**.

## 40. Từ tệp sang DB: migration và kiểm thử theo giai đoạn

Giả sử ứng dụng hiện có:

~~~text
data/
  SV001.json
  SV002.json
  SV003.json
~~~

Mỗi file lưu điểm và tiến độ; phiên bản mới muốn chuyển sang SQLite hoặc DB server.

### 40.1. Giai đoạn 1 — Kiểm kê và định nghĩa nguồn sự thật

1. Thống kê số file, kích thước, encoding, định dạng/schema version.
2. Phát hiện file thiếu field, ID trùng, giá trị ngoài miền hoặc file lỗi.
3. Định nghĩa **source of truth** hiện tại: file hay một service khác?
4. Nêu rõ bản ghi nào phải tồn tại sau migration.
5. Chuẩn bị backup/snapshot hoặc điểm phục hồi.

Nếu chưa biết có bao nhiêu record hợp lệ, không nên tuyên bố migration hoàn tất chỉ vì lệnh import không báo lỗi.

### 40.2. Giai đoạn 2 — Thiết kế schema và bất biến DB

Ví dụ:

~~~sql
CREATE TABLE progress (
    student_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    completed INTEGER NOT NULL CHECK (completed IN (0, 1)),
    PRIMARY KEY (student_id, lesson_id)
);
~~~

Quy tắc nghiệp vụ:

- Không có hai progress record trùng cặp student/lesson.
- Score trong khoảng 0–100.
- Completed chỉ 0 hoặc 1 theo quy ước schema demo.
- Mỗi record đầu vào phải được validate trước import.

### 40.3. Giai đoạn 3 — Import với checkpoint

Một chương trình migration có thể:

- Duyệt các file theo thứ tự ổn định.
- Parse và validate từng file.
- Map field cũ sang field mới.
- Ghi **batch** trong transaction.
- Ghi checkpoint **sau** khi batch đã commit, không trước.
- Log những file lỗi để xử lý riêng.
- Đảm bảo **chạy lại không tạo record trùng** bằng ID/key và policy upsert thích hợp.

Không được dùng một checkpoint trong RAM duy nhất làm bằng chứng batch đã commit bền vững; phải thống nhất thứ tự commit và checkpoint.

### 40.4. Giai đoạn 4 — Đối soát

| Hạng mục | Kiểm tra |
| --- | --- |
| Số record | Số file hợp lệ so với số row mới |
| Khóa | Không thiếu/trùng student_id và lesson_id |
| Giá trị | Score, completed, timestamp được chuyển đúng |
| Quan hệ | Foreign key/tham chiếu hợp lệ |
| Ràng buộc | CHECK/UNIQUE và bất biến nghiệp vụ |
| Quyền | Chỉ đúng user được đọc/sửa |
| Backup | Có thể restore được kết quả |
| Hiệu năng | Query/giao dịch đạt mục tiêu với tải thử |

Đối soát phải dựa vào **số liệu thật** của bộ dữ liệu, không chỉ nhìn một vài record đầu.

### 40.5. Giai đoạn 5 — Cutover

Có thể chọn:

- **Maintenance window:** dừng ghi vào file, đồng bộ phần chênh, kiểm tra, đổi ứng dụng sang DB.
- **Một nguồn ghi duy nhất:** app chỉ ghi DB, file cũ trở thành read-only export.
- **Chuyển dần theo phân vùng user:** xác định rõ user nào đã migrate để không có hai nguồn sự thật cho cùng record.

**Dual-write song song** giữa file và DB trong thời gian dài là nguy hiểm nếu không có cơ chế khôi phục/đối soát. Cần nêu rõ lỗi khi một bên ghi thành công, bên còn lại thất bại.

### 40.6. Giai đoạn 6 — Rollback và đóng hệ cũ

Đặt điều kiện rollback **trước khi cutover**:

- Phiên bản cũ có đọc được dữ liệu mới không?
- Nếu DB đã nhận cập nhật mới, rollback về file cũ có làm mất dữ liệu không?
- Cần export ngược hay chỉ rollback code và giữ DB là nguồn sự thật?
- Khi nào mới được xóa các file cũ?

Không xóa bản cũ chỉ vì hệ mới qua một bài test smoke. Phải theo retention, bản backup và điều kiện nghiệm thu đã thống nhất.

### 40.7. Test các lỗi và interleaving quan trọng

Hãy thử trong **môi trường thử nghiệm**:

1. Crash giữa ghi snapshot tạm và replace.
2. Crash sau replace trước thời điểm đồng bộ metadata theo nền tảng.
3. Hai writer cùng cập nhật một file.
4. Một writer và một reader quan sát snapshot.
5. File đầu vào sai schema, thiếu trường hoặc trùng ID.
6. DB transaction lỗi sau UPDATE nhưng trước INSERT.
7. Hai transaction tranh một suất cuối.
8. Client retry sau khi server commit nhưng response mất.
9. Backup khi DB còn hoạt động rồi restore trên môi trường khác.
10. Hết dung lượng, lỗi permission và storage không khả dụng.
11. Schema mới gặp phiên bản ứng dụng cũ.
12. Một phần batch import đã commit trước khi job chết.

### 40.8. Tính đúng khi crash không chứng minh bằng một lần thử

Một lần kill process không tái tạo hết thứ tự flush/commit của mọi filesystem. Cần kết hợp **lý luận về giao thức ghi**, tài liệu OS/DBMS, các bài fault injection phù hợp và kiểm thử restore. Kết quả “PASS” của một ví dụ mô phỏng **không phải chứng chỉ độ bền**.

## 41. Bài tập tự luyện

### Bài 1 — Bộ nhớ hay dữ liệu bền vững?

Một chương trình giữ danh sách học viên trong RAM rồi thoát. Mở lại ứng dụng, danh sách biến mất. Vì sao? Hãy nêu hai cách lưu bền và loại sự cố mà mỗi cách chưa tự bảo vệ.

### Bài 2 — `write()` thành công nghĩa là gì?

Một tiến trình ghi JSON bằng Python `file.write()` rồi máy mất điện ngay. Có thể khẳng định dữ liệu chắc chắn ở ổ cứng không? Phân biệt buffer Python, page cache của OS và đồng bộ thiết bị.

### Bài 3 — Atomicity và durability

Một tệp được thay thế bằng `os.replace` thành công. Vì sao **atomic replacement** và **độ bền qua mất điện** là hai yêu cầu khác nhau? Cơ chế nào có thể cần thêm theo filesystem?

### Bài 4 — Crash giữa lúc ghi

Ban đầu file `settings.json` hợp lệ, ứng dụng mở `"w"` rồi ghi được nửa nội dung trước khi crash. File có thể ở trạng thái nào? Hãy đề xuất giao thức ghi snapshot ít rủi ro hơn.

### Bài 5 — Hai writer

A và B đều đọc snapshot version 1, tính ra hai bản cập nhật khác nhau rồi cùng `os.replace` tuần tự. Có thể có **lost update** không dù mỗi replace nguyên tử? Vì sao?

### Bài 6 — JSON và JSON Lines

Một ứng dụng ghi 100.000 event mới mỗi ngày. So sánh:

- Một JSON array lớn được ghi lại sau mỗi event.
- JSON Lines append một dòng mỗi event.

Nêu lợi ích append và các rủi ro partial line, replay, trùng event, nhiều writer.

### Bài 7 — Schema version

File v1 có `full_name`, v2 có `given_name` và `family_name`. Tại sao đổi schema không đơn giản là rename? Nêu phương pháp migration phù hợp.

### Bài 8 — CSV

Một field chứa dấu phẩy, dấu ngoặc kép và newline. Tại sao không nên tự tạo CSV bằng cách nối các field với dấu phẩy? Cần có những quy tắc nào?

### Bài 9 — Độ phức tạp tra cứu

Ứng dụng lưu 1 triệu record trong JSON array và tìm bằng vòng lặp từ đầu. Độ phức tạp theo số record là gì? Index có thể đổi cách tìm kiếm ra sao, và tại sao index lại tốn chi phí ghi?

### Bài 10 — SQLite có phải “chỉ là một file”?

Giải thích sự khác biệt giữa:

1. Ghi JSON bằng `open(..., "w")`.
2. Dùng `sqlite3.execute("UPDATE ...")` qua SQLite.
3. Tự sửa bytes trong file SQLite.

Vì sao cách thứ ba là nguy hiểm?

### Bài 11 — Khóa chính và UNIQUE

Một sinh viên có thể làm lại một bài học nhiều lần, nhưng mỗi `attempt_id` phải duy nhất. Chọn khóa chính phù hợp, mô tả các cột và một constraint có thể dùng.

### Bài 12 — JOIN

Cho các bảng `students`, `courses`, `enrollments`. Hãy viết SQL lấy tên sinh viên và tên khóa học mà sinh viên đó đã đăng ký. Nếu dùng ba file CSV, code ứng dụng cần tự thực hiện thao tác cấu trúc dữ liệu nào?

### Bài 13 — Transaction đặt chỗ

Lớp có một suất, hai request cùng tới. Vẽ lịch có thể khiến cách **SELECT rồi UPDATE riêng** báo hai thành công. Đề xuất conditional UPDATE và transaction để đảm bảo không overbooking.

### Bài 14 — Rollback

Trong một transaction, `UPDATE` giảm available thành công nhưng `INSERT reservations` vi phạm UNIQUE. Kết quả mong muốn đối với available là gì? Vì sao không được commit nửa giao dịch?

### Bài 15 — Retry sau timeout

Server commit đăng ký thành công nhưng client mất response. Client retry cùng request ID. Hãy mô tả cách trả lại kết quả trước mà không chiếm thêm suất, và constraint cần có.

### Bài 16 — SQLite `BEGIN IMMEDIATE`

Trong ví dụ bài, tại sao transaction bắt đầu bằng `BEGIN IMMEDIATE` trước khi SELECT request ID? Nó giúp điều phối nhiều writer SQLite như thế nào? Vì sao không mặc định mọi query chỉ đọc phải dùng cơ chế này?

### Bài 17 — Đọc snapshot nhất quán

Hàm `snapshot()` có hai câu SELECT riêng: một câu đọc số chỗ, một câu COUNT reservations. Nếu writer khác commit ở giữa, kết quả có thể lệch không? Hãy đề xuất một read transaction nhất quán hoặc một truy vấn phù hợp.

### Bài 18 — ACID

Giải thích bốn chữ ACID theo **một ví dụ đăng ký khóa học**. Vì sao một DB có ACID vẫn có thể lưu hai enrollment trùng nếu ứng dụng không khai báo bất biến?

### Bài 19 — WAL

DB đang commit thì process crash. WAL có vai trò gì trong recovery theo mô hình? Vì sao không được xóa file WAL bằng tay khi DB đang sử dụng nó?

### Bài 20 — Backup SQLite

DB SQLite dùng WAL và còn đang có connection ghi. Vì sao copy tùy tiện duy nhất file `.db` có thể không phải snapshot nhất quán? Hãy đề xuất một phương pháp backup được hỗ trợ và cách thử restore.

### Bài 21 — RPO/RTO

Một dịch vụ quy định RPO 5 phút và RTO 30 phút. Điều đó có nghĩa gì? Nếu backup mỗi 24 giờ và phục hồi mất 4 giờ, có thể khẳng định đáp ứng hai mục tiêu không?

### Bài 22 — Object storage

Ứng dụng lưu 100.000 video giảng dạy và metadata quyền xem. Vì sao có thể chọn object storage cho bytes và DB cho metadata? Hai nơi lưu có thể không nhất quán theo những cách nào?

### Bài 23 — Upload chưa hoàn tất

Ứng dụng đã tạo metadata trong DB nhưng upload object bị ngắt sau 70%. Làm sao tránh hiện thị file như đã hoàn thành? Thiết kế trạng thái PENDING/UPLOADING/VERIFIED/PUBLISHED và cleanup.

### Bài 24 — Truy vấn analytics

Một hệ thống lưu hàng triệu event chỉ append rồi quét theo cột. Khi nào JSON Lines là hợp lý, khi nào Parquet/columnar hoặc analytics DB đáng cân nhắc?

### Bài 25 — Tệp rất lớn nhưng ít writer

Một file Parquet 40 GB được tạo mỗi ngày, sau đó chỉ đọc phân tích. Nó có nhất thiết phải chuyển thành PostgreSQL không? Hãy phân tích mẫu truy cập và query engine.

### Bài 26 — Dữ liệu nhỏ nhưng nhiều writer

Một bảng chỉ có 100 ghế, nhưng 10.000 người cùng đặt. Vì sao số byte thấp không có nghĩa một JSON file tự quản là đơn giản? Nêu ít nhất ba yêu cầu concurrency/recovery.

### Bài 27 — Tối ưu không công bằng

Benchmark file JSON ghi không fsync so với DB commit với durability cao rồi kết luận JSON “nhanh hơn 100 lần”. Hãy chỉ ra điều kiện so sánh sai và đề xuất phép đo công bằng hơn.

### Bài 28 — SQL injection

Giải thích vì sao nối `user_id` vào câu SQL có thể nguy hiểm và cách parameterized query giúp ích. Những yêu cầu bảo mật nào vẫn còn sau khi dùng parameter?

### Bài 29 — Phân quyền tệp

Một file cấu hình chứa API secret được lưu trong thư mục có quyền đọc cho mọi user. Đổi từ JSON sang YAML có giảm nguy cơ không? Cần kiểm tra những lớp quyền nào?

### Bài 30 — Dual write

Ứng dụng ghi DB thành công nhưng export JSON thất bại. Nếu hai nơi đều được xem là nguồn sự thật, sẽ có vấn đề gì? Hãy đề xuất source-of-truth, outbox/retry hoặc reconciliation.

### Bài 31 — Migration 1.000 file

Thiết kế quy trình chuyển 1.000 file JSON sang một DB gồm: validation, ID duy nhất, transaction theo batch, checkpoint, idempotency, đối soát và rollback. Nếu process crash sau khi batch đã commit nhưng trước khi ghi checkpoint, phải xử lý thế nào?

### Bài 32 — Ma trận lựa chọn

Hãy điều chỉnh trọng số ở phần 39 cho một dịch vụ có **20 API servers**, yêu cầu transaction và nhiều writer, không cần offline. Giải thích tại sao DB server có thể thắng, và những ràng buộc cứng nào phải kiểm tra trước khi chấm điểm.

### Bài 33 — Kiến trúc hỗn hợp

Thiết kế một ứng dụng học tập gồm cấu hình, tiến độ học, video, lịch sử đăng nhập và analytics. Chọn nơi lưu cho từng loại, chỉ ra source of truth và cách backup.

### Bài 34 — Crash và dữ liệu sai

Hai kỹ thuật viên tạo backup hoàn chỉnh của một DB đang chứa hai xác nhận cho cùng một suất. Backup đó có “đúng” không? Phân biệt **khôi phục byte bền vững** với **khôi phục bất biến nghiệp vụ**.

### Bài 35 — Di chuyển dữ liệu khi yêu cầu đổi

Ứng dụng desktop ban đầu dùng JSON; sau đó thêm tìm kiếm, sync nhiều thiết bị và chia sẻ ghi chú. Hãy đề xuất **hai giai đoạn kiến trúc** có thể đi qua SQLite rồi DB server; liệt kê lúc nào mỗi quyết định cần xem lại.

### Bài 36 — Thực hành với lỗi

Tạo trong môi trường thử một file JSON, ghi qua tệp tạm rồi replace. Dựng các trường hợp serialize thất bại, hết chỗ đĩa, lỗi permission, hai writer và crash. Ghi rõ điều gì **được API cam kết** và điều gì chỉ là kết quả quan sát của bài thử.

### Bài 37 — Thiết kế backup có thể kiểm chứng

Cho một ứng dụng cần RPO 1 giờ, RTO 15 phút. Hãy nêu phương án backup/restore, cách thử định kỳ, cách đo thời gian và xử lý tình huống xóa nhầm dữ liệu hợp lệ.

### Bài 38 — Quyết định cuối cùng

Bạn có một nhóm hai người, ngân sách vận hành thấp, phải làm MVP trong một tháng. Dữ liệu ban đầu có một writer và truy vấn đơn giản; dự kiến một năm sau có nhiều tổ chức cùng dùng. Chọn giải pháp giai đoạn đầu và nêu điều kiện kích hoạt migration, đừng viện lý do “chắc chắn sẽ lớn” khi chưa có bằng chứng.

## 42. Checklist ra quyết định và kiểm tra thiết kế

1. **Đơn vị dữ liệu là gì?** Record, snapshot, event hay blob?
2. **Dữ liệu cần tồn tại qua những sự cố nào?** Process crash, OS crash, mất điện, hỏng máy?
3. **Đã viết bất biến nghiệp vụ chưa?** Không chỉ kiểm tra file parse được.
4. **Có những writer nào?** Một thread/process, nhiều process hay nhiều server?
5. **Mẫu đọc là gì?** Đọc toàn bộ, tìm khóa, lọc/aggregate/join, full-text?
6. **Mẫu ghi là gì?** Append, replace snapshot, update nhiều trường/record?
7. **File format và schema version đã rõ chưa?** Encoding, null, time, decimal, migration?
8. **Nếu ghi file có chống truncate/partial write không?** Có cần atomic replace?
9. **Đã phân biệt atomic rename và durability chưa?** Có điều kiện fsync theo nền tảng?
10. **Nếu nhiều writer, có ngăn lost update không?** Lock/version/CAS/transaction đúng phạm vi?
11. **Nếu dùng JSONL, có xử lý partial line và replay không?**
12. **Nếu dùng SQLite, truy cập qua DB API và backup đúng cơ chế chưa?**
13. **Nếu dùng DB, đã định nghĩa khóa, unique, FK, CHECK chưa?**
14. **Đã chọn isolation/transaction phù hợp cho bất biến chưa?**
15. **Đã thử rollback nếu bước giữa thất bại chưa?**
16. **Đã xử lý client retry và idempotency chưa?**
17. **Nếu có dữ liệu ở nhiều hệ, đâu là source of truth?** Có reconciliation không?
18. **Có cache hoặc search index không?** Hợp đồng stale data thế nào?
19. **Có nhu cầu offline không?** DB server có phù hợp môi trường triển khai không?
20. **File lớn có nên tách metadata và bytes không?**
21. **Có quyền truy cập theo người dùng không?** File ACL, DB role, ứng dụng authorization?
22. **Dữ liệu nhạy cảm có yêu cầu mã hóa và retention không?**
23. **RPO/RTO đã định lượng chưa?** Có thử khôi phục thực tế chưa?
24. **Backup đang tạo snapshot nhất quán chứ?** Không copy tùy tiện DB đang ghi.
25. **Có thể bị xóa nhầm hoặc ransomware không?** Có bản sao độc lập/chính sách truy cập?
26. **Đã đo p95/p99, throughput, CPU, RAM, I/O, storage chưa?**
27. **Benchmark có cùng workload/durability/cấu hình không?**
28. **Chi phí vận hành phù hợp năng lực nhóm không?**
29. **Có cần replication/failover không?** Đã thử quy trình chứ không chỉ cấu hình?
30. **Có migration schema, data backfill và rollback plan không?**
31. **Quyết định có điều kiện xem lại không?** Tránh chọn công nghệ “mãi mãi”.
32. **Đã tách kết luận từ ví dụ/mô phỏng với cam kết sản xuất chưa?**

## Ghi nhớ

- **Dữ liệu bền vững** phải sống qua vòng đời chương trình theo một **phạm vi lỗi đã định**. Gọi `write()` thành công không tự chứng minh chống mất điện hoặc hỏng thiết bị.
- **Tệp và DBMS không đối lập tuyệt đối:** DBMS cũng có thể dùng tệp, nhưng cung cấp thêm **quản lý cấu trúc, transaction, index, query, concurrency và recovery**.
- **JSON/CSV/JSONL** hữu ích cho cấu hình, export, snapshot hoặc append theo điều kiện; ứng dụng tự quản phải tự xử lý **framing, schema, ghi dở, version và nhiều writer**.
- **Ghi tệp tạm rồi replace** có thể giảm rủi ro reader thấy snapshot viết dở, nhưng **atomic replacement khác durability** và **không ngăn lost update** của hai writer.
- **Append-only log** giúp ghi sự kiện tuần tự nhưng cần **replay, partial-record recovery, snapshot, compaction và idempotency** nếu muốn dùng như nguồn sự thật.
- **SQLite** là một DBMS nhúng dùng file, hữu ích khi cần **SQL/index/transaction offline** mà không cần DB server. Không được sửa byte DB trực tiếp hoặc backup đang hoạt động theo cách bỏ qua journal/WAL.
- **DB server** thường phù hợp khi nhiều process/máy cần giao dịch trên cùng dữ liệu, nhưng đòi hỏi vận hành, bảo mật, backup, quản lý kết nối và query tốt.
- **ACID và constraints** bảo vệ những bảo đảm đã được thiết kế; DB không tự hiểu mọi bất biến nghiệp vụ hoặc tự làm request idempotent.
- **Object storage và DB có thể bổ trợ nhau:** blob lớn ở nơi phù hợp, metadata/quan hệ trong DB. Việc ghi hai hệ thống cần **giao thức nhất quán và phục hồi**.
- **Backup chỉ có ý nghĩa khi restore được** với RPO/RTO đã kiểm chứng. Replication, WAL và backup là những công cụ **khác nhau**.
- Quyết định lưu trữ cần dựa vào **mẫu truy cập, số writer, yêu cầu lỗi, schema, bảo mật, truy vấn, khả năng mở rộng và chi phí tổng thể**, không chỉ dung lượng dữ liệu hay tốc độ một microbenchmark.

**Câu hỏi tự kiểm tra:** Một nền tảng học tập bắt đầu bằng vài file JSON, rồi có 5 API server, 30.000 người dùng, video dung lượng lớn, yêu cầu không đăng ký trùng và phải khôi phục nhanh sau sự cố. Bạn sẽ chọn **tệp, SQLite, DB server, object storage** cho những loại dữ liệu nào? Hãy viết bất biến quan trọng, ranh giới transaction, chính sách backup/restore, RPO/RTO, cơ chế chống retry trùng, và những giả định có thể khiến quyết định ấy thay đổi.





