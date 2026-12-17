# Bàn giao hồ sơ sự cố, bằng chứng nguyên nhân, diff sửa lỗi, báo cáo hồi quy và runbook chẩn đoán hoặc phục hồi

> **Trọng tâm bài học:** Xây dựng hồ sơ bàn giao nối bằng chứng nguồn với nguyên nhân, diff sửa lỗi, kế hoạch hồi quy và quyết định phục hồi có điều kiện. **Nguyên tắc cốt lõi:** Phân biệt dữ kiện, suy luận và kết quả đã kiểm chứng; giữ `NOT_RUN` và điểm dừng HOLD khi chưa có bằng chứng thực nghiệm.

## Mục tiêu học tập

- Phân loại phát biểu trong hồ sơ thành dữ kiện, phép tính, suy luận hoặc giả thuyết chưa kiểm chứng.
- Tính tổng payload được giữ và đối chiếu với RSS mà không đánh đồng hai phạm vi đo.
- Đối chiếu diff với cơ chế giữ tham chiếu, nêu được hành vi không đổi và chi phí cần đánh giá.
- Lập kế hoạch hồi quy có đầu vào, oracle, actual và trạng thái trung thực cho từng kiểm tra.
- Soạn phiếu bàn giao có chủ sở hữu, phần còn mở và điều kiện dừng của runbook tabletop.

Một ca vận hành chưa được bàn giao đầy đủ chỉ vì ứng dụng đã trả lời trở lại. Người nhận cần biết điều gì đã xảy ra, dữ liệu nào nâng đỡ kết luận, thay đổi nào đang được đề nghị, điều gì chưa kiểm thử và phải dừng ở đâu nếu phục hồi không đúng kỳ vọng. Bài này xây dựng một hồ sơ như vậy cho ứng dụng Python.

Phạm vi nằm trong việc xây dựng và phát hành ứng dụng Python: một hàm nghiệp vụ có thể được dùng bởi công cụ dòng lệnh, tác vụ nền hoặc dịch vụ WSGI/ASGI; hồ sơ cần gắn mã nguồn với môi trường, phụ thuộc, truy cập cơ sở dữ liệu, API, kiểm thử và gói phát hành. Không phải ca nào cũng phải sửa tất cả các lớp đó. Bàn giao tốt chỉ rõ lớp bị ảnh hưởng và lớp chưa có bằng chứng để kết luận.

> Toàn bộ tên ứng dụng, phiên bản, bản ghi, số liệu và vai trò trong ví dụ dưới đây là **tổng hợp để học tập**. Đây là sự cố ứng dụng thông thường: cache nghiệp vụ vô tình giữ các báo cáo đã hoàn tất. Không có hệ thống đích, kết nối mạng, tài khoản, dữ liệu người dùng hoặc thao tác vận hành thật. Các đoạn mã và diff chỉ là tài liệu đề xuất; không được thực thi trong bài. Mọi kiểm thử và bước phục hồi chưa chạy đều giữ trạng thái `NOT_RUN`.

## 1. Hợp đồng của một bộ hồ sơ bàn giao

### 1.1. Người nhận phải ra được quyết định nào?

Sau khi đọc, người tiếp nhận phải trả lời được:

- Chức năng nào bị ảnh hưởng, trong khoảng quan sát nào và mức độ đã biết đến đâu?
- Đâu là dữ kiện nguồn, đâu là phép tính, đâu là suy luận và đâu chỉ là giả thuyết?
- Diff có loại bỏ cơ chế giữ đối tượng đã xác định hay chỉ làm triệu chứng khó nhìn thấy hơn?
- Các kiểm tra đã thực hiện thật sự hay mới mô tả kết quả mong đợi?
- Có đủ điều kiện phát hành, phục hồi hoặc đóng sự cố chưa? Ai giữ quyền quyết định còn thiếu?

**Hồ sơ sự cố** là tập bằng chứng và quyết định có phiên bản. **Runbook** là hướng dẫn quyết định có điều kiện vào, điều kiện ra và điểm dừng. **Báo cáo hồi quy** ghi những thuộc tính phải được giữ nguyên hoặc thay đổi sau bản sửa. Ba phần liên kết với nhau nhưng không thay thế nhau.

Một bảng kiểm chỉ đánh dấu “đã sửa” không đủ. Cần chỉ ra bản mã nào, dữ liệu nào, kết quả nào và giới hạn nào. Tránh dùng từ “đã xác nhận” cho một nhận xét mới suy ra từ mã nguồn.

### 1.2. Thành phần tối thiểu

| Thành phần | Nội dung cần có | Thiếu thì người nhận không thể làm gì? |
|---|---|---|
| Tóm tắt bàn giao | Mã sự cố, ảnh hưởng, trạng thái, bước tiếp theo, chủ sở hữu | Không biết nên tiếp tục hay kết thúc |
| Định danh môi trường | Bản ứng dụng, Python, phụ thuộc, cấu hình liên quan, phạm vi tiến trình | Không biết bằng chứng áp dụng cho bản nào |
| Sổ bằng chứng | ID, xuất xứ, phạm vi, nội dung hữu hạn, giới hạn tin cậy | Không truy ngược được kết luận |
| Phân tích nguyên nhân | Chuỗi cơ chế và giả thuyết cạnh tranh | Không phân biệt nguyên nhân với tương quan |
| Diff và quyết định thiết kế | Thay đổi nhỏ, tác động phụ, thứ không đổi | Không đánh giá được rủi ro sửa lỗi |
| Hồi quy | Dữ liệu, oracle, trạng thái thật, bằng chứng kết quả nếu có | Không biết mức độ kiểm chứng |
| Runbook | Điều kiện, vai trò, nhánh quyết định, dừng, quay lui | Dễ thao tác vượt phạm vi |
| Chấp nhận bàn giao | Người giao, người nhận, phần còn mở, điều kiện đóng | Công việc có thể bị bỏ rơi giữa ca |

Một nhóm có thể giữ các thành phần trong một tài liệu thay vì nhiều tệp. Điều quan trọng là mỗi kết luận có địa chỉ bằng chứng ổn định và mỗi hành động còn mở có người nhận rõ ràng.


### 1.3. Luồng ra quyết định bàn giao

```mermaid
flowchart TD
    A["Định danh hồ sơ và phạm vi worker"] --> B["Đối chiếu E01–E05 hữu hạn"]
    B --> C{"Đủ bằng chứng về chủ sở hữu?"}
    C -->|Không| D["Giữ giả thuyết và ghi câu hỏi mở"]
    C -->|Có trong mô hình| E["Giải thích cơ chế và đề xuất diff"]
    E --> F["Lập hồi quy với oracle và actual tách biệt"]
    F --> G{"Có artifact và bằng chứng hồi quy?"}
    G -->|Chưa có| H["OPEN / HOLD và bàn giao phần còn thiếu"]
    G -->|Có trong quy trình riêng| I["Đánh giá kế hoạch bảo toàn công việc"]
    I --> J["Xem xét phục hồi theo quyền đã cấp riêng"]
    D --> H
```

Sơ đồ chỉ tổ chức quyết định trên tài liệu, không yêu cầu thực thi nhánh phục hồi. Với E05 hiện có, đường đi kết thúc ở OPEN / HOLD; không tự đi từ diff sang kết luận đã phục hồi.

## 2. Sản phẩm mẫu: báo cáo hoàn tất nhưng cache vẫn giữ kết quả

### 2.1. Ranh giới và hợp đồng nghiệp vụ

Ứng dụng giả định `reportkit` xuất báo cáo kế toán nội bộ theo `report_id` và `revision`. Hai tham số định danh một phiên bản dữ liệu bất biến. Lớp repository chỉ đọc dữ liệu; hàm dựng báo cáo trả về `bytes`, không ghi cơ sở dữ liệu và không gửi thông báo. Lớp gọi chịu trách nhiệm lưu kết quả hoàn tất vào nơi lưu trữ bền vững rồi thả tham chiếu tạm của mình.

Hàm dùng chung nằm ở `reportkit/reports.py`. CLI, worker nền và adapter web đều có thể gọi hàm này. Trong bộ chứng cứ của bài, **chỉ một worker nền giả định** được quan sát. Không suy rộng số liệu của worker đó thành số liệu của cả cụm, CLI hoặc máy chủ ASGI.

Bản `demo-2` thêm memoization để tái sử dụng báo cáo. Khi số báo cáo khác nhau tăng, kết quả cũ vẫn có thể còn được cache giữ. Nhóm đề nghị bỏ cache kết quả, chấp nhận dựng lại khi gọi cùng khóa. Không có yêu cầu thay đổi schema, giao thức API, định dạng báo cáo hoặc phụ thuộc đóng gói.

### 2.2. Thẻ môi trường của hồ sơ

| Thuộc tính | Giá trị giả định | Ý nghĩa khi bàn giao |
|---|---|---|
| Mã hồ sơ | `INC-DEMO-CACHE-03` | Liên kết các phần của cùng ca |
| Bản trước thay đổi | `demo-2` | Nhãn học tập, không phải mã commit hay digest thật |
| Bản đề nghị | `demo-3-proposed` | Chưa có gói đã xây dựng, chưa triển khai |
| Runtime | CPython 3.12, một tiến trình worker | Chưa có bằng chứng cho runtime khác |
| Phụ thuộc liên quan | `functools` thuộc thư viện chuẩn | Không đề nghị cài thêm gói |
| Lớp dữ liệu | Repository chỉ đọc, revision bất biến | Là hợp đồng giả định, chưa kiểm chứng tích hợp |
| Cấu hình liên quan | Không có cờ bật/tắt cache trong mẫu | Không giả định tồn tại lối tắt vận hành |
| Gói và khóa phụ thuộc | Chưa cung cấp | Chặn mọi khẳng định đã kiểm thử trên gói phát hành |
| Mức xác nhận | Phân tích tài liệu; chưa thực nghiệm | Không có kết luận phục hồi thành công |

Nếu hồ sơ thật có digest artifact, revision của mã, lockfile và cấu hình, phải ghi đúng giá trị đã kiểm tra. Không điền chuỗi hash giả cho có vẻ đầy đủ. Gắn nhãn “chưa có” hữu ích hơn một định danh không thể tra cứu.

### 2.3. Ảnh hưởng đã biết và chưa biết

Theo ngữ cảnh tổng hợp, đội vận hành phát hiện bộ nhớ worker tăng sau các lượt xuất báo cáo khác nhau và tạm hoãn nhận thêm công việc ở worker đó. Không có bằng chứng mất dữ liệu hoặc sai nội dung báo cáo. Tuy nhiên, thiếu bằng chứng không tương đương với xác nhận mọi dữ liệu đều đúng.

Hồ sơ không cung cấp số người bị ảnh hưởng, thời gian chờ đầu cuối, số lần tiến trình khởi động lại, số liệu cả cụm hoặc lịch sử cơ sở dữ liệu. Vì vậy không tính tỷ lệ lỗi, không gọi đây là sự cố mất dữ liệu và không tuyên bố ứng dụng đã phục hồi. Trạng thái đúng là: **đã có giải thích cơ chế phù hợp với chứng cứ tổng hợp; bản sửa, hồi quy và phục hồi còn chờ xác minh**.

## 3. Sổ bằng chứng hữu hạn và cách đọc

### 3.1. Quy ước xuất xứ

Có đúng năm mục nguồn `E01` đến `E05` bên dưới. Mỗi mục được viết sẵn trong bài, không phải kết quả công cụ vừa thu thập. Các mốc `S0`, `S1`, `S2` là thứ tự logic của một phiên quan sát giả định, không phải dấu thời gian thực. Đơn vị `MiB = 1.048.576 byte`.

Trong hồ sơ thật, metadata bằng chứng còn cần: người thu thập, thời điểm và múi giờ, phạm vi tiến trình, phiên bản công cụ, cách che thông tin nhạy cảm, vị trí lưu được phép và kiểm tra tính toàn vẹn nếu đã tính. Không đăng raw report, chuỗi kết nối hay toàn bộ log chỉ để chứng minh đã có điều tra. Bản bàn giao này không yêu cầu đi lấy thêm dữ liệu nào.

### 3.2. E01: mã nguồn trước sửa, chỉ để đọc

Đây là toàn bộ đoạn mã liên quan tới cache trong mẫu. `read_report` và `render_report` là các cộng tác viên đã có; hợp đồng của chúng được nêu ở mục 2.1. Đoạn trích không phải một chương trình tái hiện sự cố và không chứa trình gọi.

```python
# E01 — reportkit/reports.py, nhãn demo-2; SOURCE_ONLY, NOT_RUN
from functools import cache

from .repository import read_report
from .renderer import render_report


@cache
def build_report(report_id: str, revision: int) -> bytes:
    rows = read_report(report_id, revision)
    return render_report(rows)
```

Dòng `return` chỉ ra nơi tạo kết quả, chưa tự chỉ ra ai tiếp tục giữ kết quả. Decorator là phần cần nối với thông tin về chủ sở hữu tham chiếu trong `E03`.

### 3.3. E02: sổ ba báo cáo của phiên giả định

```text
E02 — synthetic_completed_reports, finite_manifest_v1
process_scope: worker-demo-A
application_label: demo-2
completed_reports:
  A: {report_id: R-A, revision: 1, payload_bytes: 1048576}
  B: {report_id: R-B, revision: 1, payload_bytes: 2097152}
  C: {report_id: R-C, revision: 1, payload_bytes: 3145728}
caller_lifecycle_assumption: completed outputs persisted, temporary refs released
calls_in_scope: exactly A, B, C; no repeated key
```

Manifest chỉ chứa độ dài payload, không chứa nội dung báo cáo. Đây là dữ liệu đề bài, không phải ba tệp lớn để sinh hoặc tải. Giả định vòng đời phía caller giúp giới hạn câu hỏi điều tra; nếu giả định này không đúng trong ca thật thì phải mở thêm nhánh phân tích caller.

### 3.4. E03: bảng tóm tắt quan sát tổng hợp

| Mốc | Báo cáo đã hoàn tất trong phiên | Cache `hits` / `misses` / `currsize` | Tổng độ dài payload được cache giữ | RSS worker giả định |
|---|---|---|---|---|
| `S0` | Chưa có | `0 / 0 / 0` | `0 byte` | `40 MiB` |
| `S1` | A và B | `0 / 2 / 2` | `3.145.728 byte` | `44 MiB` |
| `S2` | A, B và C | `0 / 3 / 3` | `6.291.456 byte` | `48 MiB` |

Một bản ghi chủ sở hữu đi kèm cùng phạm vi, cũng hoàn toàn tổng hợp:

```text
E03-owner-summary at S2
build_report wrapper -> cache entry (R-A, 1) -> result A
build_report wrapper -> cache entry (R-B, 1) -> result B
build_report wrapper -> cache entry (R-C, 1) -> result C
other strong owners of A/B/C in this model: none
cache parameters in model: maxsize=None
```

Bản ghi mô tả quan hệ sở hữu được **cho sẵn**, không phải đầu ra của `tracemalloc`. Không coi một dòng thống kê cấp phát là đồ thị tham chiếu. Trong hồ sơ thật, lời khẳng định về chủ sở hữu cần phương pháp và bằng chứng phù hợp; nếu chưa có, phải giữ nó ở mức giả thuyết.

### 3.5. E04: giới hạn tri thức về các lớp khác

| Hạng mục | Dữ kiện trong bộ đề | Không được suy ra |
|---|---|---|
| Công việc nền | Ba báo cáo trong E02 đã hoàn tất | Mọi công việc khác trong hệ thống cũng hoàn tất |
| Độ đúng báo cáo | Không có mẫu so sánh đầu cuối | Không có sai sót nghiệp vụ |
| Repository/DB | Hợp đồng đọc theo revision | Số kết nối, độ trễ truy vấn, pool đã bình thường |
| API/WSGI/ASGI | Không có bản ghi request | Tất cả adapter hoạt động sau sửa |
| Phụ thuộc | Đoạn sửa chỉ dùng mã có sẵn | Lockfile, wheel và cấu hình triển khai đã tương thích |
| Phục hồi | Không có dữ liệu sau thay đổi | Bộ nhớ đã giảm hoặc sự cố đã đóng |

### 3.6. E05: thông tin về thay đổi và kiểm thử hiện có

```text
E05 — synthetic_change_record_v1
proposal_id: FIX-DEMO-NOCACHE-01
source_base: demo-2, E01
candidate_label: demo-3-proposed
built_artifact: NOT_AVAILABLE
executed_regression_reports: NONE
deployment_record: NONE
recovery_execution_record: NONE
```

`NONE` trong E05 nói về hồ sơ học tập này. Nó không phải một kết quả chạy thất bại và cũng không phải một kết quả chạy thành công.

### 3.7. Phép tính có thể kiểm tra bằng tay

Tổng payload tại `S2`:

```text
1.048.576 + 2.097.152 + 3.145.728 = 6.291.456 byte = 6 MiB
RSS(S2) - RSS(S0) = 48 - 40 = 8 MiB
Phần chênh ngoài độ dài payload = 8 - 6 = 2 MiB
```

Hai đại lượng này không cùng phạm vi đo. Payload là độ dài dữ liệu của ba kết quả; RSS là số liệu cư trú của toàn bộ tiến trình. Chênh lệch 2 MiB không xác định được là cache metadata, allocator, import, dữ liệu tạm hay nguyên nhân khác. Không gọi nó là “2 MiB rò rỉ còn lại”. Không dùng ba mốc để ngoại suy thời điểm hết bộ nhớ hoặc tốc độ tăng cho mọi ca làm việc.

## 4. Lập luận nguyên nhân có giới hạn

### 4.1. Chuỗi giải thích và độ tin cậy

Tài liệu Python xác định `functools.cache` là cache không giới hạn; mục `lru_cache` mô tả việc giữ tham chiếu tới đối số và kết quả cho đến khi bị loại hoặc xóa. Điều này giải thích cơ chế giữ kết quả của decorator trong E01. [Tài liệu chính thức Python 3.12 về functools](https://docs.python.org/3.12/library/functools.html#functools.cache).

Áp dụng vào dữ kiện riêng của bài:

```text
E01 có cache trên hàm trả bytes
        +
E02 có ba khóa khác nhau, mỗi khóa tạo một kết quả
        +
E03 cho sẵn ba cạnh sở hữu từ cache tới kết quả
        ↓
Trong mô hình: các kết quả còn sống sau khi caller hoàn tất
        ↓
Bỏ nơi giữ dài hạn này là một bản sửa có cơ sở để đề nghị
```

Kết luận nên ghi: **Trong mô hình tổng hợp, cache kết quả là chủ sở hữu giữ lại ba payload có tổng độ dài 6 MiB sau khi các báo cáo hoàn tất. E01–E03 hỗ trợ đề xuất bỏ cache ở hàm này. Chưa có thực nghiệm sau sửa, chưa chứng minh toàn bộ phần RSS tăng 8 MiB do cache.**

Đó là phát biểu hẹp nhưng kiểm tra được. “Python bị rò bộ nhớ”, “DB bị chậm nên RAM tăng” hay “đã sửa xong memory leak” đều vượt quá bộ chứng cứ.

### 4.2. Tách bốn tầng phát biểu

| Tầng | Ví dụ đúng trong hồ sơ | Cách kiểm tra |
|---|---|---|
| Dữ kiện nguồn | E03 ghi `currsize=3` ở S2 | Tra đúng ô của bảng tổng hợp |
| Phép tính | Ba payload cộng lại bằng 6 MiB | Cộng số byte từ E02 |
| Suy luận cơ chế | Cache là nơi giữ ba kết quả theo mô hình | Nối E01 với owner-summary E03 |
| Giả thuyết chưa kiểm chứng | Bỏ cache sẽ làm RSS thực tế ổn định | Cần phép đo sau sửa, hiện `NOT_RUN` |

Không làm cho giả thuyết trở thành sự thật bằng cách lặp lại nó trong tóm tắt, chú thích biểu đồ rồi kết luận. Mọi bản sao của kết luận phải giữ nguyên mức xác nhận.

### 4.3. Giả thuyết cạnh tranh và phần chưa loại trừ

| Giả thuyết | Bộ chứng cứ nói gì? | Quyết định bàn giao |
|---|---|---|
| Caller giữ bản sao của A/B/C | E03 quy định không còn chủ sở hữu khác trong mô hình | Loại khỏi mô hình này; ca thật phải xác minh |
| Pool DB giữ toàn bộ payload | Không có bằng chứng DB; E03 gắn payload với cache | Không chọn làm nguyên nhân của ba payload; chưa đánh giá pool |
| Cấp phát khác giải thích một phần RSS | Bảng RSS lớn hơn tổng payload và không phân rã đầy đủ | Giữ câu hỏi mở, không hứa mức RSS sau sửa |
| Cache là lỗi của Python | E01 dùng memoization không phù hợp vòng đời nghiệp vụ | Không có cơ sở kết luận lỗi runtime |
| Cứ xóa cache một lần là hết nguyên nhân | E01 vẫn còn cơ chế lưu lại kết quả mới | Không coi giải pháp tạm thời là sửa lâu dài |

Không cần tái tạo sự cố để viết một nhận định có giới hạn. Ngược lại, hồ sơ phải cho phép người nhận nói “chưa đủ bằng chứng” nếu một ca thật thiếu `E03-owner-summary`.

### 4.4. Đọc bằng chứng bộ nhớ đúng phạm vi

Trong một hồ sơ thực nghiệm riêng đã được cho phép, `tracemalloc` có thể cung cấp nơi cấp phát và so sánh hai snapshot; tracing phải được bật trước phần cấp phát muốn quan sát. Công cụ này không biến thống kê nơi cấp phát thành bằng chứng trực tiếp về ai còn giữ đối tượng. [Tài liệu chính thức Python 3.12 về tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html).

Bài này không bật tracer, không chụp snapshot và không tạo dữ liệu gây áp lực bộ nhớ. Nếu người giao chỉ có RSS mà không có bằng chứng chủ sở hữu, bản bàn giao nên ghi “nghi giữ đối tượng; cần điều tra bổ sung”, không gán nguyên nhân cho dòng cấp phát đứng đầu.

## 5. Diff sửa lỗi nhỏ và hồ sơ quyết định

### 5.1. Đề xuất FIX-DEMO-NOCACHE-01

Chọn bỏ cache kết quả ở đúng ranh giới `build_report`. Lý do nghiệp vụ: kết quả đã được lưu bền vững bởi caller; không có yêu cầu tái sử dụng trong bộ nhớ tại hàm này. Khi cần xem lại báo cáo đã lưu, hệ thống thật phải dùng hợp đồng truy xuất đã được thiết kế, không tự thêm đường truy cập mới trong bản sửa này.

Diff dưới đây chỉ dành cho mã tổng hợp E01. Chưa áp dụng vào kho mã hoặc tạo artifact nào.

```diff
--- a/reportkit/reports.py
+++ b/reportkit/reports.py
@@ -1,10 +1,7 @@
-from functools import cache
-
 from .repository import read_report
 from .renderer import render_report
 
 
-@cache
 def build_report(report_id: str, revision: int) -> bytes:
     rows = read_report(report_id, revision)
     return render_report(rows)
```

Số dòng trong hunk tương ứng đúng đoạn E01, không tính dòng chú thích mô tả nguồn ở trên đoạn trích. Thay đổi chỉ bỏ import và decorator; không đổi chữ ký hàm, thứ tự đọc/render hoặc kiểu trả về.

### 5.2. Hành vi dự kiến và điều kiện chấp nhận

| Thuộc tính | Trước sửa trong mô hình | Mong đợi sau sửa, chưa chạy |
|---|---|---|
| Gọi lại cùng cặp khóa | Có thể dùng lại kết quả đã giữ | Đọc và dựng lại cho mỗi lần gọi |
| Giữ kết quả giữa các lần gọi | Cache có thể giữ tham chiếu | Không còn lớp giữ này trong `build_report` |
| Nội dung cùng revision bất biến | Do repository và renderer quyết định | Bằng byte với fixture đã duyệt |
| Lỗi repository hoặc renderer | Theo hợp đồng cộng tác viên | Không che lỗi, không trả báo cáo cũ thay lỗi |
| Ghi DB, gửi email, xác nhận job | Ngoài hàm và ngoài diff | Không tự thêm hoặc đổi hành vi |
| Chi phí đọc và render | Có khả năng giảm nhờ tái sử dụng | Có thể tăng; cần đánh giá riêng trước phát hành |

Bỏ cache không chứng minh rằng mọi đối tượng trong ứng dụng đều được thả. Caller, adapter web, kho kết quả hoặc thư viện khác vẫn có vòng đời riêng. Bản sửa cũng không tạo giới hạn kích thước báo cáo và không thay thế thiết kế quản lý tài nguyên toàn ứng dụng.

### 5.3. Vì sao không chọn biện pháp khác ngay trong diff?

- **Giảm số entry:** chưa có ngân sách byte hoặc phân bố kích thước để chọn số phù hợp; bản sửa tối thiểu không cần duy trì cache này.
- **Thêm cơ chế hết hạn:** làm tăng trạng thái, thời gian và nhánh kiểm thử, trong khi yêu cầu tái sử dụng chưa được xác lập.
- **Chỉ tăng giới hạn bộ nhớ:** không đổi quan hệ sở hữu của E03 và không phải bằng chứng sửa nguyên nhân.
- **Chỉ khởi động lại:** có thể thay trạng thái tiến trình nhưng mã E01 vẫn còn. Chưa có thử nghiệm phục hồi để coi đây là giải pháp đã có hiệu quả.

Các phương án không được chọn vẫn có thể là thiết kế tương lai nếu có yêu cầu, ngân sách và kiểm thử mới. Không ghép tối ưu truy vấn, nâng phiên bản Python, đổi worker framework hoặc di chuyển cơ sở dữ liệu vào cùng một diff nhỏ để “tiện làm luôn”.

### 5.4. Gắn mã nguồn với gói phát hành

Trong hồ sơ thật, người nhận phải truy ngược được: mã đã duyệt → cấu hình build và tập phụ thuộc → artifact → cấu hình triển khai → tiến trình quan sát. Ở đây chuỗi mới dừng ở diff đề nghị. Việc diff không thêm phụ thuộc không chứng minh artifact đã đúng.

Một gói có cùng tên phiên bản nhưng chứa mã khác, hoặc một worker cũ chưa thay thế, đều khiến số liệu sau sửa không còn chứng minh bản sửa. Vì vậy mục định danh artifact là điều kiện bàn giao bắt buộc trước triển khai thực tế, không phải một chuỗi tùy chọn để điền sau.

## 6. Báo cáo hồi quy trung thực: toàn bộ là NOT_RUN

### 6.1. Phân biệt kế hoạch và kết quả

Báo cáo này là **đặc tả kiểm tra dự kiến**, không phải biên bản chạy. Không có lệnh kiểm thử, request, công việc nền hoặc phép đo nào được thực hiện. Trạng thái mọi dòng là `NOT_RUN`, trường kết quả thực tế là “chưa có”. Không thay bằng `PASS` vì đã đọc diff hoặc tự tính được kỳ vọng.

Trong một hồ sơ thực nghiệm được phép, mỗi lần chạy cần định danh bản mã/artifact, môi trường, dữ liệu, thời điểm, người chạy, kết quả thực tế và bằng chứng đính kèm. `FAIL` nghĩa là đã chạy và sai oracle; `BLOCKED` nghĩa là không thể chạy do điều kiện cụ thể; `NOT_RUN` nghĩa là chưa chạy. Không đánh đồng ba trạng thái.

### 6.2. Fixture nhỏ cho kế hoạch kiểm tra bản đã sửa

Fixture chỉ là vài giá trị cố định; không tạo báo cáo lớn và không tiếp cận repository thật. Quy ước renderer cho kiểm tra đơn vị: tuple `(("pen", 5),)` ánh xạ sang `b"item,total\npen,5\n"`. Đây là hợp đồng mẫu để test double trả dữ liệu, không phải định nghĩa định dạng báo cáo thật.

| ID | Phạm vi, đầu vào hữu hạn | Oracle dự kiến | Actual / bằng chứng | Status |
|---|---|---|---|---|
| RG-01 | Một lần gọi `R-TINY`, revision 1 với hai cộng tác viên thay thế | Đúng byte mẫu; đọc rồi render với đúng đối số | Chưa có | `NOT_RUN` |
| RG-02 | Hai lần gọi cùng `R-TINY`, revision 1, kết quả tiny | Mỗi cộng tác viên được gọi đúng hai lần; byte không đổi | Chưa có | `NOT_RUN` |
| RG-03 | Hai revision 1 và 2 của một report, fixture khác nhau | Repository nhận đúng từng revision; kết quả đúng từng fixture | Chưa có | `NOT_RUN` |
| RG-04 | Repository giả lập báo một `RuntimeError` đã định trước | Lỗi đi ra; renderer không bị gọi | Chưa có | `NOT_RUN` |
| RG-05 | Renderer giả lập lỗi với một đầu vào tiny | Không đổi lỗi thành báo cáo thành công hoặc kết quả cũ | Chưa có | `NOT_RUN` |
| RG-06 | Rà tĩnh vùng E01 sau áp dụng diff | Không còn decorator hoặc nơi lưu kết quả mới ở ranh giới này | Chưa có trên artifact | `NOT_RUN` |
| RG-07 | Kế hoạch kiểm tra vòng đời trên một bộ fixture nhỏ, có phép đo được duyệt | Đánh giá theo phương pháp và ngưỡng được thống nhất trước; chưa có ngưỡng số | Chưa có; cần bổ sung phương pháp | `NOT_RUN` |
| RG-08 | Kiểm tra entry point CLI, worker, adapter WSGI/ASGI nào thật sự dùng hàm | Đầu ra, mã lỗi, đóng tài nguyên và xử lý job đúng hợp đồng của từng adapter | Chưa có mã adapter hay môi trường | `NOT_RUN` |
| RG-09 | Rà gói ứng viên trong môi trường cô lập đã duyệt | Đúng diff, runtime và tập phụ thuộc; hợp đồng dữ liệu không đổi | Chưa có artifact | `NOT_RUN` |
| RG-10 | Đánh giá chi phí đọc/render sau bỏ tái sử dụng | Nằm trong ngân sách được chủ ứng dụng duyệt; hiện chưa có ngân sách | Chưa có | `NOT_RUN` |

RG-02 chứng minh ý định bỏ tái sử dụng ở ranh giới hàm nếu sau này được chạy đúng. Nó không chứng minh RSS giảm. RG-06 là kiểm tra mã, không thể thay cho RG-07. RG-08 không phải yêu cầu gọi một dịch vụ nào trong bài; đó là khoảng trống của hồ sơ cần người nhận biết trước phát hành.

### 6.3. Ví dụ đặc tả test đơn vị sau sửa

Hai test sau minh họa RG-01/RG-02 và RG-04 trên **module ứng viên đã sửa**, dùng dữ liệu tiny. Không chứa vòng lặp tạo nhiều đầu vào, không gọi mạng, không gọi DB và không có entry point thực thi. Chúng chỉ được đặt trong tài liệu, chưa tạo thành tệp kiểm thử và chưa chạy.

```python
# PROPOSED_TEST_SOURCE — NOT_RUN, chi danh cho ban da bo cache
from unittest import TestCase
from unittest.mock import call, patch

from reportkit import reports


class ProposedReportRegression(TestCase):
    def test_same_key_is_rebuilt_without_changing_bytes(self):
        rows = (("pen", 5),)
        expected = b"item,total\npen,5\n"
        with patch.object(reports, "read_report", return_value=rows) as reader:
            with patch.object(reports, "render_report", return_value=expected) as render:
                first = reports.build_report("R-TINY", 1)
                second = reports.build_report("R-TINY", 1)
        self.assertEqual(first, expected)
        self.assertEqual(second, expected)
        self.assertEqual(reader.call_args_list,
                         [call("R-TINY", 1), call("R-TINY", 1)])
        self.assertEqual(render.call_args_list, [call(rows), call(rows)])

    def test_repository_error_is_not_hidden(self):
        with patch.object(reports, "read_report", side_effect=RuntimeError("demo")):
            with patch.object(reports, "render_report") as render:
                with self.assertRaisesRegex(RuntimeError, "demo"):
                    reports.build_report("R-TINY-ERROR", 1)
                render.assert_not_called()
```

`patch` phải thay đúng tên được module đang kiểm tra tra cứu; ở đây là `reports.read_report` và `reports.render_report`. Mock cũng có thể ghi nhận cách nó được gọi để đối chiếu với kỳ vọng. [Tài liệu chính thức Python 3.12 về unittest.mock](https://docs.python.org/3.12/library/unittest.mock.html#where-to-patch).

Giới hạn của ví dụ: renderer là test double, nên byte bằng fixture không chứng minh renderer thật đúng định dạng; repository là test double, nên không chứng minh truy vấn đúng revision. Báo cáo đầy đủ phải giữ các kiểm tra tích hợp còn thiếu. Không dùng các test này như biên bản tái hiện bản cũ.

### 6.4. Kết luận hồi quy để bàn giao

```text
regression_summary:
  artifact_under_test: NOT_AVAILABLE
  planned_checks: 10
  executed_checks: 0
  passed_checks: 0
  failed_checks: 0
  not_run_checks: 10
  release_recommendation: HOLD
  reason: Chua co artifact, ket qua chay va ngan sach chi phi sau sua.
```

Hai hàm test minh họa không phải hai lần chạy bổ sung. `0 failed` với `0 executed` không có nghĩa bản sửa đạt. Không tính “tỷ lệ thành công 100%” trên tập chưa chạy.

## 7. Runbook chẩn đoán hoặc phục hồi theo hình thức tabletop

### 7.1. Cách dùng và ranh giới quyền hạn

**Tabletop** là diễn tập ra quyết định trên giấy từ dữ liệu có sẵn. Runbook này không được dùng làm lệnh thao tác production. Không có shell command, địa chỉ dịch vụ, thao tác DB, tải kiểm thử, restart hoặc triển khai thật nào được thực hiện. Mỗi bước có hành động dự kiến của một vai trò và một đầu ra cần ghi nếu sau này có diễn tập hoặc quy trình được phê duyệt riêng.

Vai trò học tập:

- **Điều phối:** giữ phạm vi sự cố, tổng hợp quyết định và điểm dừng.
- **Chủ ứng dụng Python:** đối chiếu source, diff, hợp đồng các cộng tác viên.
- **Người phụ trách vận hành:** đánh giá vòng đời worker và sự liên tục của công việc.
- **Người xác minh:** đối chiếu hồi quy, artifact và bằng chứng quan sát độc lập.

Một người có thể kiêm vai trò trong nhóm nhỏ, nhưng hồ sơ vẫn phải ghi ai quyết định và ai kiểm tra. Việc có tên vai trò không tự cấp quyền thao tác.

### 7.2. Cây quyết định trên dữ liệu sẵn có

```text
Định danh đúng phiên bản và phạm vi tiến trình?
  Không -> DỪNG: chưa gắn được bằng chứng với đối tượng điều tra.
  Có
   |
Có bằng chứng nguồn về chủ sở hữu kết quả?
  Không -> Giữ giả thuyết; không tuyên bố đã tìm nguyên nhân.
  Có
   |
Khớp E01–E03 và không có dữ kiện trái ngược trong phạm vi?
  Không -> DỪNG: ghi mâu thuẫn và mở câu hỏi cụ thể.
  Có
   |
Có artifact đã duyệt, hồi quy và kế hoạch bảo toàn công việc?
  Không -> HOLD: bàn giao đề xuất, không triển khai/phục hồi thật.
  Có -> Chỉ xem xét bước phục hồi theo quy trình được cho phép riêng.
```

Trong bài, nhánh hiện tại dừng ở **HOLD**, do E05 chưa có artifact hoặc hồi quy. Chọn đúng điểm dừng là kết quả hữu ích của diễn tập, không phải thất bại cần che đi.

### 7.3. Bảng bước và điều kiện ra

| Bước tabletop | Vai trò | Đầu vào, quyết định dự kiến | Đầu ra hoặc điểm dừng |
|---|---|---|---|
| RB-01: nhận hồ sơ | Điều phối | Đọc mã sự cố, môi trường, năm mục nguồn | Xác nhận phạm vi worker-demo-A; thiếu định danh thì dừng |
| RB-02: kiểm tra ảnh hưởng | Vận hành | Đối chiếu E02, E04; không tự đi lấy dữ liệu mới | Ghi ảnh hưởng đã biết và danh sách chưa biết |
| RB-03: đối chiếu cơ chế | Chủ ứng dụng | Nối E01–E03; kiểm tra phép cộng 6 MiB và giới hạn RSS | Ghi kết luận có giới hạn hoặc ghi mâu thuẫn |
| RB-04: đánh giá bản sửa | Chủ ứng dụng | Đọc diff, chi phí đọc/render, không đổi DB/API | Chấp nhận để kiểm thử hoặc yêu cầu sửa đề xuất, chưa phát hành |
| RB-05: kiểm tra cổng phát hành | Người xác minh | E05, RG-01 đến RG-10, định danh artifact | Hiện tại HOLD; không vượt cổng bằng xác nhận miệng |
| RB-06: lập phương án tiếp tục công việc | Vận hành | Nếu tương lai được phép: cần biết job đang chạy, trạng thái lưu kết quả, khả năng tiếp tục an toàn | Thiếu bất kỳ thông tin bắt buộc nào thì dừng, không giả định job lặp là an toàn |
| RB-07: lập phương án thay worker | Vận hành và điều phối | Chỉ mô tả vòng đời chuyển đổi theo cơ chế đã duyệt của hệ thống thật | Không thay tiến trình, không sửa cấu hình hoặc xóa cache trong diễn tập |
| RB-08: xác minh sau phục hồi | Người xác minh | Cần bản mã đúng, kết quả nghiệp vụ, tiến trình đúng và quan sát đã duyệt | Trong bài NOT_RUN; không ghi “đã ổn định” |
| RB-09: kết thúc hoặc quay lui | Điều phối | Đối chiếu điều kiện đóng và nhánh thất bại | Giữ OPEN/HOLD nếu còn thiếu; giao chủ sở hữu cho từng phần mở |

### 7.4. Các điều kiện phục hồi phải được giải quyết trước

Một quy trình thật có thể thay thế tiến trình để kết thúc vòng đời cache cũ, nhưng phải xử lý tính liên tục của công việc trước. Với WSGI/ASGI, cần biết request đang xử lý và cách hoàn tất/dừng an toàn của nền tảng; với worker nền, cần biết cơ chế xác nhận, retry và lưu kết quả; với CLI, cần biết tác dụng phụ trước khi chạy lại. Bộ đề không cung cấp các hợp đồng đó, nên không chọn một chiến lược thay thế tiến trình cụ thể.

Không hot-reload module hoặc xóa cache tùy tiện trong một worker chưa hiểu vòng đời. Diff trong mã nguồn không tự thay trạng thái đối tượng đang sống ở tiến trình cũ. Cũng không xóa tệp báo cáo bền vững hay thay dữ liệu DB để làm số liệu bộ nhớ “đẹp hơn”. Đó là đối tượng khác với cache trong E01.

### 7.5. Nhánh dừng, quay lui và chuyển người xử lý

| Tình huống giả định | Quyết định tabletop | Điều phải bàn giao tiếp |
|---|---|---|
| Source trong artifact không khớp diff | Dừng đánh giá hiệu quả bản sửa | Artifact nào đã xem, phần nào không khớp |
| Bỏ cache làm tăng chi phí đọc/render vượt ngân sách đã duyệt | Không mở rộng áp dụng; xem xét quay về artifact đã chấp nhận theo quy trình riêng | Số đo, ngân sách, ảnh hưởng và người quyết định |
| Kết quả báo cáo khác fixture nghiệp vụ được duyệt | Không chấp nhận ứng viên; ưu tiên bảo toàn kết quả và trạng thái job | Input tối thiểu đã che dữ liệu, expected/actual, bản mã |
| Bộ nhớ vẫn tăng ở đúng tiến trình đã đổi bản | Mở lại giả thuyết khác; không sửa tiếp bằng suy đoán | Cửa sổ quan sát, phạm vi, bằng chứng mới và giới hạn |
| Không biết job có thể chạy lại an toàn hay không | Dừng mọi quyết định chạy lại | Chủ nghiệp vụ hoặc chủ worker phải xác định hợp đồng |
| Quay về bản có cache cũ | Nhận diện đây là khôi phục tương thích, không phải sửa nguyên nhân | Rủi ro giữ kết quả còn tồn tại, phương án tạm được phép và lịch xem xét |

Không có artifact quay lui trong bộ đề, nên không ghi “rollback sẵn sàng”. Runbook chỉ nêu điều kiện để một kế hoạch quay lui thật được xem xét. Mọi trạng thái phục hồi ở đây là `NOT_RUN`.

### 7.6. Điều kiện đóng sự cố

Chỉ cân nhắc đóng khi người chịu trách nhiệm đã có đủ bằng chứng phù hợp phạm vi thật:

1. Có định danh artifact triển khai và xác nhận tiến trình dùng đúng artifact.
2. Các kiểm tra bắt buộc có actual và bằng chứng, không còn dòng bắt buộc `NOT_RUN`.
3. Kết quả nghiệp vụ đúng, công việc không bị mất hoặc chạy lại sai hợp đồng.
4. Quan sát tài nguyên và chi phí đạt ngưỡng, cửa sổ đã thống nhất trước; không lấy một ảnh chụp RSS làm kết luận dài hạn.
5. Rủi ro còn lại có chủ sở hữu chấp nhận; người nhận biết phải làm gì khi triệu chứng quay lại.

Hồ sơ mẫu chưa thỏa các điều kiện này. Không cần tạo mốc “đã khôi phục” để hoàn tất việc viết bài.

## 8. Gói bàn giao cuối cùng

### 8.1. Phiếu bàn giao điền sẵn từ bộ đề

```text
HO SO: INC-DEMO-CACHE-03
PHAM VI: worker-demo-A; CPython 3.12; nhan ma demo-2
TRANG THAI: OPEN / HOLD; phan tich tai lieu, chua phuc hoi

ANH HUONG DA BIET:
  Ngu canh tong hop mo ta bo nho worker tang sau cac bao cao khac nhau.
  E02 co ba bao cao hoan tat; chua co bang chung mat du lieu.

KET LUAN CO GIOI HAN:
  E01–E03: cache giu ba payload tong 6 MiB trong mo hinh.
  Khong giai thich duoc toan bo chenh RSS 8 MiB chi bang payload.

DE XUAT:
  FIX-DEMO-NOCACHE-01: bo cache tren build_report.
  Khong doi schema, API, dinh dang hoac them phu thuoc.

HOI QUY:
  10 kiem tra du kien, 0 da chay, 10 NOT_RUN; khong co artifact.

RUNBOOK:
  Tabletop RB-01–RB-09; dung tai cong RB-05 trong bo de hien tai.
  Phuc hoi va quay lui chua thuc hien, khong co xac nhan thanh cong.

CHUYEN TIEP:
  Chu ung dung: xac nhan hop dong du lieu va chi phi doc/render.
  Nguoi xac minh: bo sung ke hoach RG-07, RG-10 truoc khi do.
  Van hanh: xac dinh vong doi job/request va phuong an bao toan cong viec.
  Dieu phoi: giao nguoi cu the va han xu ly; hien chua duoc chi dinh.

CHAP NHAN BAN GIAO:
  Nguoi giao: vai tro bien soan mo hinh.
  Nguoi nhan thuc te / thoi diem nhan: CHUA_CO.
  Khong coi phieu nay la bien ban chap nhan phat hanh.
```

Trong nhóm thật, thay vai trò bằng người hoặc nhóm chịu trách nhiệm đã chấp nhận, cùng hạn xử lý thực tế. Bài không tự tạo sự đồng ý, ngày hẹn, ticket hoặc thông điệp gửi bên ngoài.

### 8.2. Phân tích thiết kế và nhánh ngoại lệ của sản phẩm mẫu

Ba quyết định làm cho phiếu ở mục 8.1 thành sản phẩm bàn giao đầu-cuối, thay vì một dòng “đã sửa”:

1. **Liên kết theo ID và phạm vi:** mã hồ sơ, E01–E05, FIX-DEMO-NOCACHE-01, RG-01–RG-10 và RB-01–RB-09 cho phép người nhận lần ngược từ quyết định về nguồn. Giữ phạm vi worker-demo-A để không biến một ca đơn tiến trình thành kết luận cả cụm.
2. **Tách bản sửa khỏi kết quả:** diff bỏ đúng lớp giữ tham chiếu, còn bảng hồi quy vẫn ghi actual chưa có và `NOT_RUN`. Cách này vừa bảo toàn nội dung báo cáo, hợp đồng lỗi cần kiểm tra, vừa không hứa RSS giảm chính xác hoặc che chi phí đọc/render có thể tăng.
3. **Bàn giao quyết định còn mở:** ghi OPEN / HOLD, vai trò tiếp nhận và điều kiện thiếu trước phát hành. “CHUA_CO” ở người nhận và thời điểm nhận không được thay bằng một sự chấp thuận tưởng tượng; hoàn thiện tài liệu không có nghĩa hoàn tất phục hồi.

**Nhánh ngoại lệ:** nếu E03 không có owner-summary, chuỗi E01–E03 không còn đủ để khẳng định cache là chủ sở hữu còn lại. Người giao giữ dữ kiện payload và RSS, hạ kết luận nguyên nhân xuống giả thuyết, ghi rõ bằng chứng sở hữu còn thiếu và dừng trước quyết định chấp nhận bản sửa. Nếu chỉ thiếu artifact như bộ đề hiện tại, vẫn bàn giao được đề xuất nhưng dừng ở RB-05, không ghi triển khai hay phục hồi thành công.

### 8.3. Nguyên tắc mang sang ca khác

Một hồ sơ bàn giao tốt giữ được chuỗi **nguồn → suy luận → thay đổi → kiểm chứng → quyết định**. Số liệu cần có đơn vị và phạm vi; kết luận cần có giới hạn; diff cần có rủi ro; hồi quy cần phân biệt expected với actual; runbook cần có điều kiện dừng. Khi chưa chạy, ghi rõ chưa chạy. Khi chưa phục hồi, để hồ sơ mở. Chính sự rõ ràng đó giúp người nhận tiếp tục công việc mà không phải đoán thay người giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “cache gây toàn bộ 8 MiB RSS tăng” | Đánh đồng độ dài ba payload với bộ nhớ cư trú cả tiến trình; tạo cam kết không có bằng chứng | Ghi 6 MiB payload theo E02–E03, chênh RSS 8 MiB theo E03; để 2 MiB chưa được giải thích, không gọi đó là phần rò còn lại |
| Ghi `PASS` vì đã đọc diff hoặc mock có expected đúng | Nhầm kế hoạch với biên bản thực nghiệm; người nhận có thể phát hành một ứng viên chưa được kiểm tra | Giữ expected ở cột oracle, actual “chưa có”, status `NOT_RUN`; chỉ đổi trạng thái khi có kết quả chạy trong quy trình riêng được phép |
| Dùng số liệu worker-demo-A để khẳng định mọi adapter đã ổn | Bỏ phạm vi nguồn; CLI, worker và WSGI/ASGI có hợp đồng vòng đời khác nhau | Giới hạn kết luận ở worker mẫu, ghi RG-08 và thiếu mã adapter là phần chưa xác minh |
| Đổi code trong bản đề nghị rồi ghi tiến trình cũ đã hết cache | Nhầm văn bản diff với trạng thái đối tượng đang sống; có thể bỏ qua công việc còn đang xử lý | Gắn artifact với tiến trình trước mọi kết luận; trong tabletop hiện tại giữ RB-05 HOLD và không thay worker |
| Bỏ ID nguồn hoặc chỉ ghi “xem log” | Không truy được kết luận về đúng phiên bản và dữ liệu; người nhận phải đoán hoặc thu thập quá mức | Ghi rõ ID E01–E05, nhãn demo-2, worker-demo-A và ô dữ kiện được dùng; không kèm raw report hay chuỗi kết nối |
| Ghi “rollback sẵn sàng, sự cố đóng” dù chưa có artifact quay lui | Nhầm phương án tương thích với loại bỏ nguyên nhân; bản cũ vẫn giữ cache | Ghi chưa có artifact, rủi ro quay về mã cũ và điều kiện xem xét riêng; giữ OPEN / HOLD cùng vai trò chịu trách nhiệm |

## Bài thực hành

Các bài độc lập dưới đây tăng từ đọc dữ kiện đến tổng hợp quyết định. Chỉ dùng văn bản E01–E05, diff và bảng RG/RB trong bài; không chạy mã, tạo thêm dữ liệu, gọi mạng hoặc thao tác môi trường thật.

### Bài 1. Phân loại độ chắc chắn

**Đầu vào:** bốn phát biểu dưới đây và E01–E03.

- “Cache có ba entry tại S2.”
- “Payload được giữ cộng lại bằng 6 MiB.”
- “Cache là chủ sở hữu còn lại trong mô hình.”
- “Sau triển khai RSS chắc chắn giảm đúng 6 MiB.”

**Đầu ra:** bảng bốn dòng, mỗi dòng gồm phát biểu, một nhãn dữ kiện/phép tính/suy luận/khẳng định chưa được chứng minh và một căn cứ ngắn. Không nâng mức chắc chắn của bất kỳ câu nào.

### Bài 2. Chọn kiểm tra theo mục đích

**Đầu vào:** RG-01–RG-10 với actual đều chưa có.

**Đầu ra:** chọn một kiểm tra nhằm bảo toàn nội dung, một kiểm tra nhằm bảo toàn lỗi và một kiểm tra còn thiếu phương pháp hoặc ngân sách. Mỗi lựa chọn ghi ID, mục đích, giới hạn bằng chứng và trạng thái hiện tại. Không coi test double là kiểm tra tích hợp.

### Bài 3. Xử lý yêu cầu làm gọn sai nghĩa

**Đầu vào:** E05 chưa có artifact, mười kiểm tra chưa chạy; người nhận đề nghị bỏ chữ `NOT_RUN` để bản bàn giao gọn hơn.

**Đầu ra:** câu trả lời tối đa hai câu, nêu rủi ro hiểu nhầm và cung cấp một dòng tổng hợp ngắn vẫn giữ số kiểm tra dự kiến, số đã chạy, trạng thái và quyết định phát hành. Đây là bài soạn câu trả lời trên giấy, không gửi cho ai.

### Bài 4. Tổng hợp tóm tắt bàn giao

**Đầu vào:** E01–E05, diff FIX-DEMO-NOCACHE-01 và phiếu mục 8.1.

**Đầu ra:** tóm tắt tối đa năm câu cho người nhận ca, gồm ảnh hưởng/cơ chế trong phạm vi mô hình, ít nhất một giới hạn bằng chứng, đề xuất thay đổi, mức kiểm chứng và bước tiếp theo có vai trò chịu trách nhiệm. Không tự đặt tên người, hạn xử lý hoặc xác nhận nhận bàn giao.

### Bài 5. Quyết định ở nhánh quay lui

**Đầu vào:** bộ đề hiện tại; một phương án trên giấy đề nghị quay về demo-2 có cache, nhưng chưa có artifact quay lui hoặc kết quả hồi quy.

**Đầu ra:** giải thích tại sao quay về bản cũ chưa đủ để đóng hồ sơ nguyên nhân, nêu đúng điểm dừng hiện tại của tabletop và hai thông tin phải bàn giao tiếp. Không viết lệnh quay lui hay giả định job có thể chạy lại an toàn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Lần lượt là dữ kiện E03, phép tính E02, suy luận cơ chế dựa trên E01–E03, và khẳng định chưa được chứng minh. Không có số liệu sau sửa để kết luận RSS sẽ giảm, càng không đủ để hứa mức giảm chính xác. Nhãn suy luận phải giữ cụm “trong mô hình” vì owner-summary là dữ liệu tổng hợp được cho sẵn.

**Bài 2:** RG-01 bảo toàn byte ở mức test double; RG-04 bảo toàn lỗi repository; RG-07 thiếu phương pháp/ngưỡng cho vòng đời bộ nhớ. Có thể chọn RG-10 cho phần thiếu ngân sách chi phí, nhưng phải nói rõ ngân sách chưa được thống nhất. Cả ba lựa chọn đều `NOT_RUN`: expected mô tả điều muốn kiểm chứng, không phải actual; RG-01 không chứng minh renderer thật đúng hoặc repository thật đọc đúng revision.

**Bài 3:** Có thể trả lời: “Không nên bỏ trạng thái vì người nhận có thể hiểu kế hoạch là kết quả đã chạy. Có thể rút còn một dòng: 10 kiểm tra dự kiến, 0 đã chạy, toàn bộ NOT_RUN; chưa đủ điều kiện phát hành.” Giữ số đã chạy bằng 0 tránh để “không có lỗi” bị hiểu thành đã đạt.

**Bài 4:** Một bản tóm tắt tốt có thể viết: “Trong ca tổng hợp INC-DEMO-CACHE-03, E01–E03 cho thấy cache giữ ba kết quả báo cáo có tổng payload 6 MiB sau khi caller hoàn tất. Chênh RSS 8 MiB chưa được giải thích đầy đủ. Diff đề nghị bỏ cache ở build_report, không đổi chữ ký hàm hoặc truy cập dữ liệu. Chưa có artifact, kiểm thử hoặc phục hồi thực tế; cả mười kiểm tra đều NOT_RUN. Giữ HOLD và giao chủ ứng dụng cùng người xác minh hoàn thiện điều kiện kiểm thử trước phát hành.” Tóm tắt này nối nguồn, giới hạn và bước tiếp theo mà không giả tạo người nhận thực tế.

**Bài 5:** Bản cũ vẫn có cơ chế giữ kết quả của E01; quay lui nếu có chỉ là một quyết định khôi phục tương thích có rủi ro riêng. Tabletop hiện dừng tại RB-05 vì thiếu artifact và bằng chứng hồi quy, không đi tiếp bằng giả định. Hai thông tin cần bàn giao tiếp có thể là tình trạng thiếu artifact quay lui và hợp đồng bảo toàn công việc/job chưa rõ; chúng chặn việc đánh giá một phương án phục hồi an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Hồ sơ sự cố, báo cáo hồi quy và runbook khác nhau ở quyết định nào? Vì sao không thể thay cả ba bằng một dòng “đã sửa”?
2. Vì sao ba payload tổng 6 MiB không đủ để kết luận nguyên nhân toàn bộ RSS tăng 8 MiB?
3. Test double trả đúng byte trong RG-01 chứng minh gì và chưa chứng minh gì về repository/renderer thật?
4. Điều gì xảy ra với mức chắc chắn của kết luận nếu chỉ còn RSS và mã E01, nhưng thiếu bằng chứng chủ sở hữu trong E03?
5. Vì sao bỏ decorator trong diff không tự chứng minh cache ở worker cũ đã biến mất?
6. Vì sao cần liên kết mã đã duyệt, phụ thuộc, artifact và tiến trình quan sát dù diff không thêm thư viện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

**Câu 1:** Hồ sơ sự cố tổ chức bằng chứng và kết luận; hồi quy nêu thuộc tính cần bảo toàn cùng kết quả thực tế; runbook định hướng quyết định theo điều kiện và điểm dừng. “Đã sửa” không cho biết bản nào, nguồn nào hoặc đã xác minh đến đâu, nên người nhận không thể quyết định phát hành hay đóng sự cố.

**Câu 2:** Payload chỉ đo độ dài dữ liệu được giữ; RSS bao gồm bộ nhớ cư trú của cả tiến trình. Phần chênh chưa được phân rã, nên không thể gán toàn bộ cho cache hoặc cam kết mức giảm RSS sau sửa.

**Câu 3:** Nếu sau này được chạy và đạt, kiểm tra chứng minh hàm ứng viên phối hợp các cộng tác viên thay thế đúng hợp đồng đã đặt, trả byte và đối số mong đợi. Nó chưa chứng minh truy vấn thật, định dạng renderer thật hoặc tính đúng đầu-cuối, vì các phần đó đã được thay bằng mock; hiện kiểm tra vẫn `NOT_RUN`.

**Câu 4:** Cache vẫn là giả thuyết có cơ chế phù hợp, nhưng chưa chứng minh nó là chủ sở hữu giữ những đối tượng quan sát được. Người giao phải ghi khoảng trống bằng chứng thay vì gán nguyên nhân cho RSS hoặc dòng cấp phát, vì chỉ tương quan không đủ xác định chuỗi sở hữu.

**Câu 5:** Diff là đề nghị thay đổi mã, không phải bằng chứng artifact đã được tạo hoặc tiến trình đã dùng mã mới. Worker cũ có vòng đời đối tượng riêng; trong bài không có quyền hay dữ kiện để thay nó, nên tiếp tục HOLD.

**Câu 6:** Cùng nhãn phiên bản không bảo đảm cùng nội dung gói, runtime, tập phụ thuộc hoặc tiến trình đang chạy. Chuỗi định danh giúp gắn mọi kết quả sau này với đúng ứng viên; không thêm thư viện chỉ thu hẹp phạm vi diff, không xác nhận gói phát hành.

</details>

## Checklist nghiệm thu

Checklist này dùng để nghiệm thu **tài liệu bàn giao**, không xác nhận đã phát hành hay phục hồi. Những việc chưa chạy vẫn phải được ghi rõ trong hồ sơ.

- [ ] Phiếu ghi INC-DEMO-CACHE-03, worker-demo-A, CPython 3.12 và nhãn demo-2; không dùng nhãn học tập như digest artifact thật.
- [ ] Sổ nguồn có đủ E01–E05, nêu rõ dữ liệu tổng hợp hữu hạn và giới hạn của từng lớp chưa được quan sát.
- [ ] Mọi kết luận nguyên nhân chỉ ra nguồn; dữ kiện, phép tính, suy luận và giả thuyết không bị trộn thành “đã xác nhận”.
- [ ] Phép cộng ba payload bằng 6.291.456 byte = 6 MiB; chênh RSS 8 MiB được giữ riêng và 2 MiB chưa có giải thích.
- [ ] Diff FIX-DEMO-NOCACHE-01 chỉ bỏ import/decorator, giữ chữ ký và thứ tự đọc/render; chi phí đọc/render tăng tiềm tàng đã được ghi.
- [ ] Bảng RG-01–RG-10 có oracle và actual tách biệt; cả mười dòng cùng tổng hợp đều `NOT_RUN`, 0 đã chạy, không ghi `PASS`.
- [ ] Hồ sơ phân biệt test double với tích hợp thật, đồng thời chỉ rõ RG-07 thiếu phương pháp và RG-10 thiếu ngân sách trước kiểm chứng.
- [ ] Nhánh thiếu owner-summary hạ kết luận xuống giả thuyết; tabletop hiện tại dừng ở RB-05 do thiếu artifact và hồi quy.
- [ ] Runbook có điều kiện bảo toàn công việc, dừng và quay lui; không có lệnh production, lưu lượng thử hoặc tuyên bố rollback sẵn sàng.
- [ ] Phiếu ghi vai trò tiếp nhận và phần còn mở, giữ người nhận/thời điểm chưa có; không lộ raw report, dữ liệu cá nhân hoặc chuỗi kết nối.

## Tài liệu tham khảo

- [Python 3.12 — functools](https://docs.python.org/3.12/library/functools.html#functools.cache): tra cơ chế cache không giới hạn và quan hệ giữ tham chiếu tới đối số/kết quả để phân tích E01–E03.
- [Python 3.12 — tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html): tra phạm vi thống kê cấp phát và snapshot; dùng để phân biệt nơi cấp phát với bằng chứng chủ sở hữu và RSS.
- [Python 3.12 — unittest.mock, Where to patch](https://docs.python.org/3.12/library/unittest.mock.html#where-to-patch): tra vị trí thay thế cộng tác viên và ghi nhận lời gọi cho đặc tả RG; không thay thế kiểm tra tích hợp hay kết quả chạy.
