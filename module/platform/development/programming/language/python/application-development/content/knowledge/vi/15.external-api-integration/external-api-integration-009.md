# Tích hợp phân trang, rate limit, giới hạn đồng thời và truyền tải theo luồng với đầu ra từng phần có kiểm soát

> **Trọng tâm bài học:** Kết nối phân trang, điều tiết nhịp gọi, giới hạn đồng thời và streaming thành một tác vụ Python có ngân sách hữu hạn. **Nguyên tắc cốt lõi:** Chỉ tiến checkpoint sau khi đơn vị dữ liệu đã được ghi thành công; tôn trọng thời gian chờ của nhà cung cấp và không coi đầu ra từng phần là bằng chứng hoàn tất.

## Mục tiêu học tập

- Phân biệt phạm vi kiểm soát của phân trang, rate limit, semaphore và backpressure.
- Thiết kế vòng đọc cursor có kiểm tra schema, phát hiện vòng lặp và trần tài nguyên.
- Áp dụng cooldown dùng chung, ngân sách retry và deadline mà không gọi sớm hơn `Retry-After`.
- Kiểm chứng parser NDJSON khi chunk cắt giữa ký tự UTF-8 hoặc giữa bản ghi.
- Xác định checkpoint hợp lệ, quy tắc phát lại idempotent và trạng thái cuối của đầu ra từng phần.

Một tác vụ đồng bộ dữ liệu từ API bên ngoài hiếm khi chỉ là một lần gọi HTTP. Dữ liệu có thể trải trên nhiều trang; nhà cung cấp giới hạn số yêu cầu; ứng dụng cần xử lý nhiều bản ghi nhưng không được tạo quá nhiều kết nối; phía nhận lại muốn thấy kết quả ngay khi có, thay vì đợi toàn bộ tác vụ kết thúc.

Bài này đặt các yêu cầu đó vào cùng một thiết kế ứng dụng Python. Mục tiêu không phải gửi yêu cầu nhanh nhất có thể, mà là hoàn thành công việc trong ngân sách cho phép, giữ bộ nhớ hữu hạn và nói chính xác phần nào đã thành công. Các ví dụ dùng dữ liệu, bộ phát và API giả lập trong tiến trình, không kết nối đến dịch vụ thật và không yêu cầu khóa API.

## 1. Bốn cơ chế khác nhau, một đường đi dữ liệu

Giả sử ứng dụng nhận danh sách đơn hàng từ một đối tác, lấy thêm chi tiết từng đơn rồi phát kết quả cho người dùng hoặc ghi vào cơ sở dữ liệu.

```mermaid
flowchart TD
    A["Đọc trang theo cursor hiện tại"] --> B["Kiểm tra schema, cursor và ngân sách"]
    B --> C["Chờ nhịp gọi và permit đồng thời"]
    C --> D["Lấy chi tiết bản ghi"]
    D -->|"Bị giới hạn"| E["Ghi nhận cooldown chung, kiểm tra lượt thử"]
    E -->|"Còn ngân sách"| C
    E -->|"Hết ngân sách"| J["Dừng chưa hoàn tất, giữ checkpoint cũ"]
    D -->|"Hợp lệ"| F["Upsert và chờ đích nhận item"]
    F -->|"Còn bản ghi trong trang"| C
    F -->|"Đã ghi hết trang"| G["Lưu và phát checkpoint"]
    G --> H{"Còn cursor tiếp theo?"}
    H -->|"Có"| A
    H -->|"Không"| I["Phát completed"]
```

Mỗi lần đọc trang ở bước đầu cũng phải qua bộ điều tiết như lần lấy chi tiết; sơ đồ tách bước đọc trang để làm rõ vòng cursor. Nếu bất kỳ bước ghi hoặc kiểm tra nào lỗi, tác vụ dừng mà không tiến checkpoint của trang đó.

| Cơ chế | Kiểm soát điều gì? | Không tự giải quyết điều gì? |
| --- | --- | --- |
| Phân trang | Khối dữ liệu được đọc trong mỗi lần lấy danh sách | Tốc độ gọi, trùng bản ghi, tính nhất quán toàn bộ tập dữ liệu |
| Rate limit | Số lần bắt đầu yêu cầu trong một khoảng thời gian hoặc theo quota nhà cung cấp | Số yêu cầu đang chờ phản hồi, dung lượng bộ nhớ |
| Giới hạn đồng thời | Số thao tác cùng ở trạng thái đang thực hiện | Số yêu cầu mỗi giây nếu phản hồi rất nhanh |
| Truyền tải theo luồng | Đọc hoặc phát dữ liệu dần, không đợi gom toàn bộ | Giao dịch, tính toàn vẹn bản ghi, bảo đảm nhận đúng một lần |

Một semaphore có hai permit không có nghĩa là chỉ có hai yêu cầu mỗi giây. Nếu mỗi yêu cầu chỉ mất vài mili giây, ứng dụng vẫn có thể vượt quota. Ngược lại, điều tiết hai lần bắt đầu mỗi giây không ngăn số yêu cầu đang chạy tăng cao nếu từng yêu cầu kéo dài nhiều phút.

Một thiết kế cần nêu riêng ít nhất các giới hạn sau:

- Kích thước trang, kích thước phản hồi và số bản ghi tối đa của tác vụ.
- Nhịp bắt đầu yêu cầu và quota theo tài khoản, khóa API, endpoint hoặc tenant.
- Số yêu cầu đồng thời, số phần tử trong hàng đợi và kích thước một phần tử.
- Timeout từng thao tác, thời hạn toàn tác vụ và ngân sách thử lại.
- Điều kiện ghi nhận thành công từng phần, vị trí checkpoint và quy tắc tiếp tục.

## 2. Phân trang: đọc hết không đồng nghĩa với đọc đúng

### 2.1. Offset, cursor và mốc khóa

| Kiểu | Ví dụ giả định | Điểm mạnh | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| Offset/limit | `offset=100&limit=50` | Dễ hiển thị trang và truy cập vị trí | Khi bản ghi bị thêm/xóa, vị trí thay đổi gây bỏ sót hoặc trùng |
| Cursor/token | `cursor=token-do-api-cap` | Thường phù hợp việc duyệt tuần tự một tập lớn | Token có thể hết hạn; không được tự suy ra trang tiếp theo |
| Keyset | `after_id=1200` với thứ tự theo khóa ổn định | Tránh chi phí nhảy qua nhiều dòng trong các API hỗ trợ | Cần thứ tự tổng xác định và điều kiện lọc đúng |
| Cửa sổ thời gian | `updated_from` và `updated_to` | Phù hợp đồng bộ tăng dần | Nhiều bản ghi cùng thời điểm; dữ liệu đến trễ; ranh giới dễ chồng/lọt |

Đây là các dạng hợp đồng minh họa, không phải các tham số chung cho mọi API. Cursor là giá trị opaque: giữ nguyên, không giải mã để đoán cấu trúc, không tự tăng và không thay thế bằng số trang nếu tài liệu không cho phép.

Với keyset theo thời gian, chỉ dùng `updated_at > last_time` có thể bỏ sót những bản ghi có cùng thời điểm với bản ghi cuối. Nếu API hỗ trợ, dùng mốc ghép như `(updated_at, id)` với thứ tự ổn định. Nếu chỉ có lọc thời gian, có thể cần đọc chồng một khoảng và ghi idempotent theo hợp đồng dữ liệu. Khoảng chồng giúp xử lý dữ liệu đến trễ, không thay thế bảo đảm snapshot.

### 2.2. Điều kiện kết thúc phải đến từ hợp đồng

Không mặc định dừng khi `len(items) < page_size`. Một API có thể trả trang ngắn hoặc trang rỗng nhưng vẫn còn `next_cursor`. Ngược lại, tổng số bản ghi báo trước có thể chỉ là ước lượng hoặc thay đổi trong khi đọc.

Với hợp đồng giả định trong bài:

```json
{
  "items": [{"id": "o-101", "version": 1}],
  "next_cursor": "cursor-b"
}
```

`next_cursor = null` mới là dấu hiệu hết tập dữ liệu. Một trang rỗng có cursor mới vẫn được xử lý và chuyển tiếp. Trang không có cursor tiếp theo vẫn phải được ghi xong trước khi đánh dấu hoàn tất.

Các chốt an toàn nên có:

1. Kiểm tra kiểu của `items`, từng bản ghi, `id` và cursor tiếp theo.
2. Giới hạn số bản ghi mỗi trang, số trang và tổng bản ghi của tác vụ.
3. Phát hiện cursor đã dùng lại trong cùng lượt duyệt để tránh vòng lặp vô hạn.
4. Nếu API cung cấp URL trang kế tiếp, chỉ theo URL thuộc origin và đường dẫn được cho phép. Không tự chuyển tiếp thông tin xác thực đến một host tùy ý.
5. Không ghi cursor hoặc URL đầy đủ vào log khi chúng có thể chứa token hoặc thông tin nhạy cảm.

Giới hạn trang là một cơ chế dừng an toàn, không phải bằng chứng rằng đã đọc hết. Nếu chạm giới hạn nhưng vẫn còn cursor, kết quả phải là chưa hoàn tất.

### 2.3. Tính nhất quán và tính song song

Không thể gửi đồng thời trang sau khi cursor của nó chỉ xuất hiện trong phản hồi trang trước. Cách làm hợp lý là đọc chuỗi trang tuần tự, rồi xử lý song song những bản ghi của trang hiện tại.

Chỉ đọc song song các phân vùng hoặc trang độc lập khi API cho phép và ứng dụng hiểu được tính nhất quán của chúng. Không suy ra rằng `page=1`, `page=2` tồn tại chỉ vì endpoint có phân trang.

Nếu dữ liệu nguồn thay đổi trong lúc đồng bộ, cần xác định yêu cầu nghiệp vụ:

- Báo cáo tại một thời điểm: ưu tiên snapshot hoặc mã phiên xuất dữ liệu mà API hỗ trợ.
- Đồng bộ gần thời gian thực: có thể chấp nhận đọc lặp, cập nhật theo phiên bản và chạy bù.
- Dòng sự kiện: dùng mã sự kiện và vị trí tiếp tục theo hợp đồng của nguồn.

Không có snapshot, việc duyệt hết cursor không tự bảo đảm đã thu được chính xác trạng thái của toàn hệ thống tại một thời điểm duy nhất.

## 3. Rate limit: phối hợp hạn mức, không né hạn mức

### 3.1. Phân biệt nhịp gọi và quota

Nhà cung cấp có thể áp dụng nhiều hạn mức cùng lúc: theo giây, theo phút, theo ngày, theo endpoint hoặc theo số đơn vị tính phí. Một lần lấy danh sách và một lần lấy chi tiết có thể có chi phí khác nhau.

Ví dụ, tác vụ có 10 trang, mỗi trang 50 bản ghi và phải lấy chi tiết từng bản ghi sẽ cần khoảng `10 + 500 = 510` yêu cầu trước khi tính thử lại. Không nên khởi động tác vụ nếu ngân sách còn lại không đủ và không có chiến lược lưu checkpoint để tiếp tục sau.

Bộ điều tiết trong một tiến trình không bảo vệ được quota dùng chung bởi nhiều worker ASGI, nhiều container hoặc tác vụ nền. Khi chia sẻ cùng một hạn mức, cần cơ chế điều phối dùng chung hoặc phân bổ quota được kiểm soát. Không tăng số worker, đổi khóa hay xoay tài khoản để vượt giới hạn của nhà cung cấp.

### 3.2. Xử lý phản hồi giới hạn

Khi gặp `429 Too Many Requests`, ứng dụng nên:

1. Đọc thông tin đợi theo hợp đồng API, thường gồm `Retry-After` nếu có.
2. Cập nhật thời điểm tạm ngừng cho cùng phạm vi quota, không chỉ cho coroutine vừa lỗi.
3. Dừng tạo thêm công việc không cần thiết; giải phóng kết nối/phản hồi của lần gọi đã kết thúc.
4. Chờ đúng khoảng yêu cầu hoặc lưu checkpoint và dừng nếu khoảng chờ vượt chính sách vận hành.
5. Chỉ thử lại trong giới hạn số lần và thời hạn tác vụ.

`Retry-After` có thể biểu diễn số giây nguyên không âm hoặc một ngày giờ HTTP. Dùng đồng hồ thời gian thực để đổi ngày giờ thành khoảng đợi, sau đó dùng đồng hồ đơn điệu để quản lý thời gian chờ trong tiến trình. Đồng hồ hệ thống có thể được điều chỉnh, còn deadline đang chạy không nên trượt theo việc chỉnh giờ.

Nếu server yêu cầu đợi 120 giây nhưng ứng dụng chỉ cho phép tự đợi 30 giây, không được giảm xuống 30 rồi gọi lại sớm. Hãy dừng có kiểm soát, lưu tiến độ và bố trí lần tiếp tục phù hợp. Nếu giá trị không hợp lệ hoặc không có, dùng backoff có trần và jitter trong phạm vi được phép. Jitter phân tán các lần thử lại cùng lúc; nó không cho phép gửi trước thời điểm server chỉ định.

### 3.3. Điều kiện thử lại

Không thử lại mọi lỗi HTTP theo một công thức chung:

- GET đọc dữ liệu thường có thể thử lại, nhưng vẫn tiêu thụ quota và có thể đọc trạng thái mới hơn.
- Lỗi xác thực, phân quyền, schema hoặc cursor hết hạn cần cách xử lý riêng, không phải lặp mù.
- Với thao tác tạo hoặc thanh toán, timeout không chứng minh server chưa thực hiện. Chỉ thử lại khi có cơ chế idempotency được phía API hỗ trợ hoặc có cách xác minh kết quả an toàn.
- Phân biệt số lần thử cho một yêu cầu và tổng số lần gửi của cả tác vụ. Thư viện HTTP, hàng đợi nền và mã ứng dụng không nên lồng nhiều tầng retry không được tính chung.
- Sau một lần stream đã phát ra bản ghi, không nối mù một lần tải lại vào stream cũ. Cần điểm tiếp tục, mã bản ghi và quy tắc chống trùng.

Trong ví dụ tích hợp ở dưới, chỉ lỗi giới hạn giả lập của các thao tác đọc được thử lại. Lỗi khác được đẩy lên để dừng tác vụ có trạng thái rõ ràng.

## 4. Giới hạn đồng thời và backpressure

### 4.1. Semaphore chưa đủ để giới hạn bộ nhớ

Ngay cả khi `process` tự dùng semaphore để giới hạn số yêu cầu đang chạy, cách gọi sau vẫn tạo một task cho mọi bản ghi:

```python
# Phản ví dụ: không dùng với một tập đầu vào lớn, chưa được giới hạn.
results = await asyncio.gather(*(process(row) for row in all_rows))
```

Một triệu task chờ semaphore vẫn chiếm bộ nhớ. `gather` còn giữ kết quả cho tới khi hoàn thành toàn bộ nhóm. Cần giới hạn cả số công việc đã được tạo nhưng chưa được tiêu thụ.

Hai mô hình thường dùng:

- **Theo trang có hàng rào:** chỉ giữ một trang nhỏ, tạo task cho trang đó, ghi xong trang rồi mới đọc trang kế tiếp. Đơn giản, checkpoint rõ, có thể chậm vì phải chờ bản ghi cuối trang.
- **Pipeline có hàng đợi hữu hạn:** producer đọc vào `asyncio.Queue(maxsize=...)`, một nhóm worker cố định xử lý, consumer ghi ra. Hiệu quả hơn nhưng cần quản lý hủy, lỗi và thứ tự phức tạp hơn.

Nếu hàng đợi chứa tối đa 100 mục nhưng mỗi mục có thể lớn tùy ý, bộ nhớ vẫn chưa có trần hữu ích. Phải chặn cả kích thước phản hồi và kích thước bản ghi. Ước lượng bộ nhớ cần tính trang đầu vào, task đang chạy, dữ liệu giải nén, kết quả chờ sắp xếp và buffer phía đích.

### 4.2. Backpressure là sự chờ có chủ đích

Backpressure nghĩa là khi phía nhận chậm, tốc độ tạo công việc mới cũng giảm. Ví dụ:

```text
Ghi xuống đích chậm
       -> await write(...) chưa trả về
       -> kết quả chưa được tiêu thụ
       -> hàng đợi đầy hoặc trang chưa kết thúc
       -> producer ngừng đọc thêm
```

Không dùng `create_task(write(...))` cho mọi dòng rồi bỏ quên các task đó. Cách này chỉ chuyển hàng đợi ra vùng bộ nhớ không có giới hạn và có thể mất kết quả khi tiến trình thoát.

Nếu phải phát đúng thứ tự nguồn, một bản ghi đầu tiên xử lý chậm có thể giữ các kết quả sau trong bộ đệm. Dùng cửa sổ sắp thứ tự hữu hạn hoặc hàng rào theo trang. Nếu nghiệp vụ cho phép thứ tự hoàn thành, có thể giảm độ trễ bằng cách phát bản ghi nào xong trước, nhưng mỗi bản ghi cần mã định danh riêng và không nên dựa vào số thứ tự phát để suy ra thứ tự nguồn.

### 4.3. Timeout, hủy và dọn tài nguyên

Tách các lớp thời gian:

| Loại | Phạm vi |
| --- | --- |
| Timeout kết nối/đọc/ghi/pool | Một giai đoạn I/O của HTTP client |
| Timeout một lần thử | Một thao tác từ lúc bắt đầu gửi đến lúc đọc đủ dữ liệu cần thiết |
| Deadline toàn tác vụ | Bao gồm đợi quota, retry, xử lý và ghi kết quả |
| Giới hạn đợi đích nhận | Không giữ tác vụ vô hạn khi client hoặc cơ sở dữ liệu không phản hồi |

Timeout đọc giữa hai chunk không đồng nghĩa với deadline toàn phản hồi. Một nguồn có thể gửi rất ít dữ liệu đều đặn và không bao giờ chạm timeout nhàn rỗi, trong khi tác vụ kéo dài vô hạn.

Với Python dùng `asyncio`, để tín hiệu hủy truyền lên; dọn tài nguyên trong context manager hoặc `finally`. Không bắt rồi nuốt `CancelledError`. Khi client ngắt kết nối, chọn rõ một trong hai chính sách: hủy công việc gắn với request hoặc chuyển trách nhiệm cho một tác vụ nền bền vững. Việc đã gọi `create_task` trong request không biến công việc đó thành một job bền vững.

## 5. Truyền tải theo luồng: chunk không phải bản ghi

### 5.1. Ba lớp ranh giới

Dữ liệu có thể có ba loại ranh giới độc lập:

1. Chunk byte do HTTP client giao cho ứng dụng.
2. Ký tự UTF-8 sau giải mã; một ký tự có thể bị tách qua hai chunk.
3. Bản ghi nghiệp vụ, như một dòng NDJSON hoặc một sự kiện SSE.

Không gọi `json.loads(chunk)` với từng chunk tùy ý. Một chunk có thể chứa nửa bản ghi, nhiều bản ghi hoặc chỉ một phần của ký tự có dấu.

- Một JSON array lớn không tự trở thành định dạng record stream chỉ vì được truyền bằng nhiều chunk. Muốn không giữ toàn bộ array cần parser tăng dần phù hợp hoặc API xuất dữ liệu khác.
- NDJSON thường dùng một JSON value trên một dòng; hợp đồng ứng dụng có thể yêu cầu mỗi value là object.
- SSE có quy tắc riêng về dòng trống, nhiều dòng `data:`, mã sự kiện và thông điệp điều khiển. Không lấy parser NDJSON để đọc SSE.

### 5.2. Parser NDJSON có giới hạn

Parser sau nhận một async iterable các `bytes`. Mọi đầu vào trong ví dụ được giả lập. Nó chỉ chấp nhận UTF-8, mỗi dòng là một JSON object, cho phép dòng cuối không có ký tự xuống dòng và cho phép kết thúc dòng kiểu CRLF. Tách theo byte `\n` rồi mới giải mã từng dòng hoàn chỉnh giúp xử lý trường hợp một ký tự UTF-8 bị chia qua nhiều chunk.

```python
import json


async def iter_ndjson_objects(chunks, *, max_chunk=16_384,
                              max_line=65_536, max_total=1_048_576,
                              max_records=1_000):
    pending = bytearray()
    total = 0
    records = 0

    def parse_line(raw):
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        if not raw.strip():
            raise ValueError("Dòng rỗng không thuộc hợp đồng này")
        value = json.loads(raw.decode("utf-8", errors="strict"))
        if not isinstance(value, dict):
            raise ValueError("Mỗi dòng phải là một object JSON")
        return value

    async for chunk in chunks:
        if not isinstance(chunk, bytes):
            raise TypeError("Nguồn phải cung cấp bytes")
        if len(chunk) > max_chunk:
            raise ValueError("Chunk vượt giới hạn đầu vào")
        total += len(chunk)
        if total > max_total:
            raise ValueError("Luồng vượt ngân sách byte")
        pending.extend(chunk)

        while True:
            pos = pending.find(b"\n")
            if pos < 0:
                break
            if pos > max_line:
                raise ValueError("Dòng vượt giới hạn byte")
            raw = bytes(pending[:pos])
            del pending[:pos + 1]
            records += 1
            if records > max_records:
                raise ValueError("Luồng vượt ngân sách bản ghi")
            yield parse_line(raw)

        if len(pending) > max_line:
            raise ValueError("Dòng chưa kết thúc vượt giới hạn byte")

    if pending:
        records += 1
        if records > max_records:
            raise ValueError("Luồng vượt ngân sách bản ghi")
        yield parse_line(bytes(pending))


async def mock_chunks():
    payload = '{"id":"o-101","note":"Đã nhận"}\n{"id":"o-102"}\n'.encode()
    # Cố tình tách ở vị trí byte bất kỳ, không theo ký tự hay bản ghi.
    for pos in range(0, len(payload), 7):
        yield payload[pos:pos + 7]


async def read_mock_stream():
    async for record in iter_ndjson_objects(mock_chunks()):
        print(record["id"])
```

Mã minh họa giới hạn khung dữ liệu, chưa thay kiểm tra schema nghiệp vụ. Cần kiểm tra thêm trường bắt buộc, độ dài chuỗi, kiểu số, độ sâu cấu trúc hoặc chính sách JSON nghiêm ngặt nếu dữ liệu không đáng tin cậy. `json.loads` mặc định của Python không tự áp dụng mọi ràng buộc mà hệ thống nghiệp vụ có thể yêu cầu.

`max_chunk` trong parser chỉ từ chối chunk quá lớn sau khi nguồn đã giao nó. HTTP adapter thật cũng cần cấu hình cách đọc và giới hạn byte sau giải nén để không nhận một buffer khổng lồ trước khi parser kiểm tra. `max_total` áp dụng cho byte parser thực sự nhận; cần nói rõ giới hạn nào tính trước và sau giải nén.

Khi người dùng hủy việc tiêu thụ parser hoặc chỉ lấy vài bản ghi rồi dừng, bên sở hữu HTTP response phải đóng response qua context manager. Generator đọc bản ghi không được làm rò kết nối.

## 6. Hợp đồng đầu ra từng phần

### 6.1. Không đánh đồng có dữ liệu với hoàn tất

Một giao thức NDJSON cho tác vụ có thể gồm:

| Loại sự kiện | Ý nghĩa |
| --- | --- |
| `started` | Tác vụ đã bắt đầu hoặc tiếp tục; chưa xác nhận dữ liệu hoàn tất |
| `item` | Một bản ghi đã qua kiểm tra và được xử lý; còn phải đọc trạng thái commit của trang |
| `checkpoint` | Trang đã được đích lưu và checkpoint đã cập nhật theo hợp đồng |
| `completed` | Đã tới điểm kết thúc hợp lệ của nguồn và ghi xong mọi phần |
| `failed` | Tác vụ dừng; các checkpoint trước vẫn có giá trị |

Một kết nối bị đóng mà không có `completed` không được mặc định là thành công. Nếu kết nối đứt, sự kiện `failed` cũng có thể không gửi được. Client cần dựa vào job ID, dữ liệu đã lưu và checkpoint phía server để xác minh trạng thái.

Với HTTP streaming, khi header và status đã được gửi, lỗi ở giữa luồng không thể đổi hồi tố status ban đầu thành `500`. Do đó, mã trạng thái HTTP chỉ xác nhận việc mở response, còn trạng thái cuối của tác vụ cần hợp đồng riêng. Đồng thời đặt đúng content type, tránh buffering không mong muốn ở tầng máy chủ/proxy và kiểm tra thực tế đường truyền triển khai; một lệnh `yield` trong ứng dụng chưa chứng minh client đã thấy dữ liệu.

### 6.2. Đơn vị commit và điểm tiếp tục

Có hai lựa chọn điển hình:

- **Commit từng bản ghi:** checkpoint có thể gồm cursor trang và vị trí trong trang. Khó hơn khi trang được tải lại với dữ liệu khác hoặc thứ tự khác.
- **Commit từng trang:** xử lý hết trang, ghi checkpoint tới cursor tiếp theo. Nếu lỗi giữa trang, đọc lại trang và upsert idempotent. Phù hợp khi trang có kích thước hữu hạn.

Trong cả hai trường hợp, không cập nhật checkpoint ngay lúc nhận được trang. Nếu tiến trình chết sau checkpoint nhưng trước khi lưu bản ghi, lần tiếp tục sẽ bỏ qua dữ liệu chưa lưu.

Một checkpoint phục vụ sản xuất thường cần nhiều hơn cursor: phiên bản schema, tham số lọc, định danh snapshot nếu có, trạng thái hoàn tất, thời gian và vị trí nguồn. Cursor cuối là `null` phải đi cùng cờ hoàn tất, vì `null` cũng có thể là trạng thái chưa đọc trang đầu.

Nếu bản ghi và checkpoint ở cùng cơ sở dữ liệu, cân nhắc transaction cho đơn vị commit. Nếu không thể gộp transaction, dùng ghi idempotent và chấp nhận đọc lại; không tuyên bố exactly-once. Với dữ liệu thay đổi, upsert theo `id` cần quy tắc phiên bản để bản ghi cũ phát lại không ghi đè bản mới. Nếu phát thông điệp ra hệ thống khác, có thể cần outbox hoặc cơ chế xác nhận riêng.

Sự kiện `item` có thể đã tới client trước khi trang commit. Client nên dùng khóa `(job_id, record_id, version)` để hợp nhất và chỉ nâng mốc hoàn tất khi có checkpoint được xác minh. Không dùng số dòng đã nhận làm điểm tiếp tục của nguồn.

## 7. Ví dụ hoàn chỉnh: đồng bộ bằng Python với API giả lập

Ví dụ dưới chọn mô hình hàng rào theo trang, Python 3.11 trở lên để dùng `TaskGroup` và `asyncio.timeout`. Không cài thư viện ngoài và không gọi mạng.

Hợp đồng giả lập:

- Có hai trang cố định, tối đa ba bản ghi mỗi trang; `None` là hết dữ liệu.
- Mọi thao tác đọc đi qua cùng một bộ điều tiết, tối đa một lần bắt đầu mỗi 0,05 giây và hai thao tác trong vùng đồng thời.
- Một lần đọc chi tiết trả lỗi giới hạn giả lập với yêu cầu chờ một giây. Không có đổi tài khoản, đổi khóa hoặc kỹ thuật vượt quota.
- Mỗi thao tác có tối đa ba lần thử; toàn job có deadline tám giây và ngân sách hai mươi lần gọi thực sự.
- Bản ghi được phát theo thứ tự trong trang. Chỉ tạo tối đa ba task chi tiết cùng lúc.
- `MemoryStore` và `emit` chỉ mô phỏng lưu trữ và đầu ra. Dữ liệu không bền vững qua việc khởi động lại tiến trình.

```python
import asyncio
import json
import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


class RateLimited(Exception):
    def __init__(self, retry_after):
        super().__init__("Hạn mức đọc giả lập")
        self.retry_after = retry_after


class BudgetExceeded(Exception):
    pass


def retry_after_seconds(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value.isascii() and value.isdigit():
        return float(int(value))
    try:
        moment = parsedate_to_datetime(value)
        if moment.tzinfo is None:
            return None
        return max(0.0, (moment - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


class PaceGate:
    def __init__(self, interval):
        self.interval = interval
        self.next_start = 0.0
        self.cooldown_until = 0.0
        self.lock = asyncio.Lock()

    async def acquire(self):
        loop = asyncio.get_running_loop()
        while True:
            async with self.lock:
                now = loop.time()
                delay = max(self.next_start, self.cooldown_until) - now
                if delay <= 0:
                    self.next_start = now + self.interval
                    return
            # Không giữ lock khi ngủ; cooldown mới có thể được cập nhật.
            await asyncio.sleep(delay)

    async def defer(self, seconds):
        async with self.lock:
            now = asyncio.get_running_loop().time()
            self.cooldown_until = max(self.cooldown_until, now + seconds)


class ReadClient:
    def __init__(self):
        self.gate = PaceGate(interval=0.05)
        self.slots = asyncio.Semaphore(2)
        self.attempts = 0
        self.max_attempts = 20

    async def call(self, operation):
        # operation là hàm tạo awaitable mới cho từng lần thử.
        for attempt in range(3):
            try:
                async with self.slots:
                    # Permit được giữ trong lúc đợi nhịp, một lựa chọn đơn giản
                    # để các yêu cầu không dồn lại sau khi chờ semaphore.
                    await self.gate.acquire()
                    if self.attempts >= self.max_attempts:
                        raise BudgetExceeded("Hết ngân sách yêu cầu của job")
                    self.attempts += 1  # Một event loop; không await giữa kiểm tra và tăng.
                    async with asyncio.timeout(0.5):
                        return await operation()
            except RateLimited as exc:
                delay = retry_after_seconds(exc.retry_after)
                if delay is None:
                    delay = min(2.0, 0.25 * (2 ** attempt))
                    delay += random.uniform(0.0, 0.1)
                # Áp dụng cooldown cho các lời gọi chung quota, kể cả khi
                # chính thao tác này không còn lượt thử lại.
                await self.gate.defer(delay)
                if delay > 2.0:
                    raise BudgetExceeded("Khoảng đợi vượt chính sách tự tiếp tục") from exc
                if attempt == 2:
                    raise
        raise AssertionError("Nhánh không thể tới")


class MockAPI:
    def __init__(self):
        self.throttled_once = False

    async def page(self, cursor):
        await asyncio.sleep(0.01)
        pages = {
            None: {"items": [{"id": "o-101", "version": 1},
                              {"id": "o-102", "version": 1}],
                   "next_cursor": "cursor-b"},
            "cursor-b": {"items": [{"id": "o-103", "version": 1}],
                         "next_cursor": None},
        }
        if cursor not in pages:
            raise ValueError("Cursor không hợp lệ")
        return pages[cursor]

    async def detail(self, row):
        await asyncio.sleep(0.01)
        if row["id"] == "o-102" and not self.throttled_once:
            self.throttled_once = True
            raise RateLimited("1")
        return {**row, "state": "ready"}


class MemoryStore:
    """Chỉ mô phỏng. Thay bằng kho bền vững khi triển khai thật."""
    def __init__(self):
        self.rows = {}
        self.checkpoint = None

    async def upsert(self, row):
        previous = self.rows.get(row["id"])
        if previous is None or previous["version"] <= row["version"]:
            self.rows[row["id"]] = dict(row)

    async def save_checkpoint(self, value):
        self.checkpoint = dict(value)


async def emit(event):
    # Đích giả lập. Trong web app, await thao tác ghi có backpressure.
    print(json.dumps(event, ensure_ascii=False), flush=True)


def validate_page(page):
    if not isinstance(page, dict) or "next_cursor" not in page:
        raise ValueError("Sai cấu trúc trang")
    items = page.get("items")
    if not isinstance(items, list) or len(items) > 3:
        raise ValueError("Trang không hợp lệ hoặc quá lớn")
    for row in items:
        if (not isinstance(row, dict)
                or not isinstance(row.get("id"), str)
                or not 1 <= len(row["id"]) <= 64
                or type(row.get("version")) is not int
                or row["version"] < 1):
            raise ValueError("Bản ghi không hợp lệ")
    nxt = page["next_cursor"]
    if nxt is not None and (not isinstance(nxt, str) or not 1 <= len(nxt) <= 128):
        raise ValueError("Cursor tiếp theo không hợp lệ")
    return items, nxt


async def sync_job(api, client, store):
    job_id = "demo-job-01"
    cp = store.checkpoint
    cursor = cp["next_cursor"] if cp else None
    page_no = cp["page_no"] if cp else 0
    committed_count = cp["count"] if cp else 0
    seen = set()

    async def send(kind, **fields):
        await emit({"type": kind, "job_id": job_id, **fields})

    async def body():
        nonlocal cursor, page_no, committed_count
        await send("started", committed_count=committed_count)
        if cp and cp["complete"]:
            await send("completed", count=committed_count)
            return

        while page_no < 5:
            if cursor in seen:
                raise ValueError("Cursor bị lặp")
            seen.add(cursor)
            page = await client.call(lambda: api.page(cursor))
            items, next_cursor = validate_page(page)
            if next_cursor is not None and next_cursor in seen:
                raise ValueError("Nguồn trả vòng lặp cursor")
            if committed_count + len(items) > 12:
                raise BudgetExceeded("Vượt ngân sách bản ghi")
            current_page = page_no + 1

            async with asyncio.TaskGroup() as group:
                tasks = [group.create_task(client.call(
                    lambda row=row: api.detail(row))) for row in items]
                # Chờ theo thứ tự nguồn. Kết quả hoàn thành sớm chỉ được
                # giữ trong phạm vi trang tối đa ba phần tử.
                for task in tasks:
                    row = await task
                    await store.upsert(row)
                    await send("item", page=current_page,
                               page_committed=False, record=row)

            # Chỉ tiến checkpoint sau khi mọi bản ghi của trang đã ghi xong.
            value = {"next_cursor": next_cursor,
                     "page_no": current_page,
                     "count": committed_count + len(items),
                     "complete": next_cursor is None}
            await store.save_checkpoint(value)
            page_no = current_page
            committed_count = value["count"]
            cursor = next_cursor
            await send("checkpoint", page=page_no, count=committed_count,
                       complete=value["complete"])
            if value["complete"]:
                await send("completed", count=committed_count)
                return

        raise BudgetExceeded("Đã chạm giới hạn trang nhưng nguồn còn dữ liệu")

    try:
        async with asyncio.timeout(8.0):
            await body()
    except Exception:
        # Không gửi payload lỗi thô hay token. Nếu đích đã mất kết nối,
        # thông báo này cũng không bảo đảm đến được người nhận.
        try:
            async with asyncio.timeout(0.2):
                await send("failed", code="SYNC_INCOMPLETE",
                           committed_count=committed_count)
        except Exception:
            pass
        raise


async def main():
    store = MemoryStore()
    await sync_job(MockAPI(), ReadClient(), store)


if __name__ == "__main__":
    asyncio.run(main())
```

### 7.1. Cách đọc diễn tiến

Luồng thành công phát `started`, các `item` của trang đầu, `checkpoint` trang đầu, rồi các sự kiện tương ứng của trang sau và cuối cùng là `completed`. Thời gian chờ do lỗi giới hạn giả lập làm chậm tác vụ nhưng không tạo bản ghi giả thành công và không cho phép bỏ qua thời gian chờ.

Để sử dụng sản phẩm mẫu, lưu riêng toàn bộ khối mã mục 7 thành `sync_demo.py` và chạy bằng Python 3.11 trở lên. Đầu ra NDJSON mong đợi của fixture mặc định gồm đủ bảy sự kiện dưới đây; không có yêu cầu nào ra mạng:

```json
{"type":"started","job_id":"demo-job-01","committed_count":0}
{"type":"item","job_id":"demo-job-01","page":1,"page_committed":false,"record":{"id":"o-101","version":1,"state":"ready"}}
{"type":"item","job_id":"demo-job-01","page":1,"page_committed":false,"record":{"id":"o-102","version":1,"state":"ready"}}
{"type":"checkpoint","job_id":"demo-job-01","page":1,"count":2,"complete":false}
{"type":"item","job_id":"demo-job-01","page":2,"page_committed":false,"record":{"id":"o-103","version":1,"state":"ready"}}
{"type":"checkpoint","job_id":"demo-job-01","page":2,"count":3,"complete":true}
{"type":"completed","job_id":"demo-job-01","count":3}
```

Kho cuối có ba ID `o-101`, `o-102`, `o-103`, đều ở phiên bản 1. Checkpoint là `{"next_cursor": null, "page_no": 2, "count": 3, "complete": true}`. Có sáu lần gọi giả lập thực sự: hai lần lấy trang, ba lần lấy chi tiết thành công và một lần lấy chi tiết bị giới hạn.

`page_committed=False` nói rằng một `item` chưa đại diện cho checkpoint của cả trang. Nếu lỗi ở bản ghi cuối trang, các bản ghi đã upsert trước đó vẫn có thể tồn tại. Lần chạy tiếp từ checkpoint trước sẽ đọc lại trang, nên đích ghi phải chịu được phát lại. `count` là số mục nguồn thuộc các trang đã commit, không phải số bản ghi duy nhất trong kho.

Nếu checkpoint đã lưu nhưng việc phát sự kiện checkpoint thất bại, trạng thái kho vẫn đi trước những gì client đã thấy. Vì vậy, trong hệ thống thật, giao diện cần tra trạng thái job đã lưu thay vì tự suy ra rằng server chắc chắn chưa commit.

Ba quyết định thiết kế quan trọng:

1. **Hàng rào theo trang:** Tối đa ba task được tạo cho một trang, nên việc giữ thứ tự nguồn không làm buffer tăng theo toàn bộ tập dữ liệu. Đổi lại, trang kế tiếp phải chờ bản ghi chậm nhất của trang hiện tại.
2. **Một cổng nhịp cho cả đọc trang và chi tiết:** Mọi lần thử đều tiêu thụ ngân sách chung và chịu cooldown, tránh việc retry hoặc endpoint phụ lách qua điều tiết.
3. **Upsert trước, checkpoint sau:** Khi lỗi giữa trang, đọc lại vẫn an toàn theo ID và phiên bản. Cờ `complete` phân biệt `next_cursor=None` lúc mới bắt đầu với lúc nguồn đã kết thúc.

Nhánh ngoại lệ có thể tự mô phỏng: cho `MockAPI.detail` của `o-102` trả `RateLimited("120")`. Tác vụ cập nhật cooldown rồi dừng vì vượt chính sách tự đợi hai giây; không hạ khoảng chờ và không tiến checkpoint trang đầu. Kho có thể đã chứa `o-101`, nhưng không được phát `completed`; lần tiếp tục phải đọc lại trang đầu bằng cùng cơ chế điều phối quota, hoặc bằng cooldown đã lưu bền vững nếu tiến trình khởi động lại.

### 7.2. Những giới hạn có chủ đích của ví dụ

- Bộ điều tiết và ngân sách chỉ có hiệu lực trong một `ReadClient`. Muốn áp dụng hạn mức chung, các job cùng quota phải chia sẻ điều phối tương ứng; tạo client mới không làm quota của nhà cung cấp được đặt lại.
- Giới hạn hai permit bao gồm cả khoảng đợi nhịp. Đây là lựa chọn dễ hiểu, có thể chưa tối ưu sử dụng kết nối, nhưng không để các yêu cầu dồn vào lúc semaphore vừa rảnh.
- Cooldown ngăn lần bắt đầu mới sau khi nó được ghi nhận, không thu hồi những yêu cầu đã gửi. Với phản hồi giới hạn ở nhiều tiến trình, cần truyền cooldown theo đúng phạm vi quota.
- Ví dụ chỉ kiểm tra schema nhỏ, không chứa HTTP adapter. Khi thay API giả bằng HTTP thật, cần xác thực status, content type, giới hạn byte phản hồi, timeout, đóng response và tái sử dụng connection pool.
- Chi tiết giả lập giữ nguyên `id` và `version`. Adapter thật phải xác minh bản ghi chi tiết khớp bản ghi yêu cầu trước khi ghi.
- Parser NDJSON ở mục trước minh họa đầu vào stream riêng. API danh sách của ví dụ này trả một trang hữu hạn đã giải mã, không giả vờ rằng phân trang và byte streaming là cùng một cơ chế.
- `print` là đích minh họa, không phải phương án truyền mạng bất đồng bộ; ghi stdout thật có thể chặn event loop. Trong ASGI dùng giao diện phát response của framework, trong tác vụ nền dùng đích ghi phù hợp và có giới hạn.
- Kho bộ nhớ không cung cấp transaction, outbox hoặc phục hồi sau khi tiến trình chết. Thay nó bằng kho bền vững là một phần của thiết kế ứng dụng, không chỉ đổi tên lớp.

## 8. Đưa vào dịch vụ web hoặc tác vụ nền

### 8.1. Request trực tiếp hay job nền?

Dùng stream trong request khi thời lượng được giới hạn, người dùng cần phản hồi ngay và có chính sách rõ khi ngắt kết nối. Với tác vụ có thể đợi quota lâu, tải nhiều trang hoặc cần tiếp tục qua lần triển khai, nên tạo job nền bền vững rồi cho client theo dõi tiến độ.

Trong ứng dụng ASGI, HTTP client bất đồng bộ phải được tái sử dụng theo vòng đời ứng dụng phù hợp. Tránh gọi thư viện HTTP đồng bộ hoặc xử lý CPU nặng trực tiếp trên event loop. Với WSGI hoặc worker đồng bộ, mô hình thực thi và số worker khác đi, nhưng quota, bộ nhớ, checkpoint và backpressure vẫn phải được thiết kế riêng. Tăng worker không tự tăng năng lực được nhà cung cấp cấp phép.

### 8.2. Đầu ra chỉ công bố phần đã hiểu rõ

Mỗi bản ghi cần qua đủ các bước trước khi phát như kết quả hợp lệ:

1. Đọc đủ khung dữ liệu.
2. Giải mã và kiểm tra schema.
3. Chuẩn hóa, kiểm tra định danh và phiên bản.
4. Ghi hoặc đánh dấu trạng thái tạm theo hợp đồng.
5. Phát sự kiện với mã định danh ổn định.

Không phát nửa object JSON rồi hy vọng gửi tiếp cho đủ khi có lỗi. Nếu payload lớn, định nghĩa giao thức phân mảnh có số phần và bước hoàn tất riêng; không để client đoán từ ranh giới chunk.

Khi có lỗi giữa luồng, chỉ phát mã lỗi an toàn, job ID và mốc đã xác nhận. Không đưa header xác thực, nội dung phản hồi thô, cursor hoặc dữ liệu cá nhân không cần thiết vào sự kiện lỗi. Trạng thái lưu nội bộ có thể chi tiết hơn, nhưng vẫn cần chính sách che dữ liệu nhạy cảm.

### 8.3. Chỉ số quan sát hữu ích

Theo dõi các số liệu giúp trả lời vì sao tác vụ chậm hoặc chưa xong:

- Số yêu cầu thực sự gửi, số lần thử lại, số lần nhận giới hạn và tổng thời gian chờ quota.
- Số yêu cầu đang thực hiện, độ sâu hàng đợi, thời gian chờ semaphore và thời gian ghi ra đích.
- Trang đã đọc, trang đã commit, số mục đã commit, số bản ghi duy nhất và số lần upsert lặp.
- Byte nhận sau giải nén, kích thước bản ghi lớn nhất và số lỗi định dạng.
- Thời điểm checkpoint gần nhất, tuổi dữ liệu và trạng thái cuối: hoàn tất, bị hủy, hết ngân sách hoặc lỗi.

Không đặt cursor, record ID hay job ID không giới hạn làm nhãn metric vì dễ tạo quá nhiều chuỗi thời gian. Dùng log có cấu trúc hoặc trace với kiểm soát truy cập để điều tra từng job.

## 9. Các tình huống cần tự kiểm chứng

Có thể kiểm tra thiết kế hoàn toàn bằng mock, không tạo tải lên API thật.

| Tình huống giả lập | Kết quả đúng cần quan sát |
| --- | --- |
| Trang rỗng nhưng có cursor mới | Không dừng sớm; vẫn chuyển trang và giữ giới hạn |
| Cursor lặp lại | Dừng có lỗi, không chạy vòng lặp vô hạn |
| Bản ghi xuất hiện ở hai trang | Đích ghi hợp nhất theo ID/phiên bản, không tuyên bố số dòng là số ID duy nhất |
| `Retry-After` dạng số giây | Không có lần gọi mới cùng phạm vi quota trước khi hết cooldown đã ghi nhận |
| `Retry-After` dạng ngày HTTP hoặc không hợp lệ | Chuyển ngày thành khoảng đợi; giá trị lỗi dùng chính sách fallback hữu hạn |
| Khoảng đợi dài hơn chính sách tự tiếp tục | Dừng hoặc hoãn job, không cắt ngắn rồi gọi sớm |
| Một mục lỗi sau khi mục trước đã ghi | Không tiến checkpoint của trang lỗi; phần trước có thể được phát lại |
| Hỏng kết nối sau khi lưu checkpoint | Trạng thái server vẫn là nguồn xác minh, không dựa riêng vào stream client |
| Đích nhận chậm | Producer chậm theo; không tăng vô hạn task hoặc bộ đệm |
| UTF-8 và dòng JSON bị chia qua nhiều chunk | Chỉ giải mã bản ghi khi đã đủ ranh giới hợp lệ |
| Dòng quá lớn, JSON hỏng hoặc kết thúc giữa ký tự | Báo lỗi, không phát object chưa hợp lệ |
| Client hủy hoặc deadline hết | Task con được hủy, response được đóng, không có `completed` giả |
| Chạm trần trang hoặc trần yêu cầu | Trạng thái chưa hoàn tất, có checkpoint hợp lệ gần nhất |

Đối với thời gian chờ, nên dùng đồng hồ giả và nguồn jitter có thể điều khiển trong kiểm thử để xác nhận thời điểm bắt đầu, không cần đợi nhiều giây thật. Đối với giới hạn đồng thời, mock có thể tăng bộ đếm khi bắt đầu và giảm trong `finally`, rồi khẳng định giá trị cực đại không vượt cấu hình. Đừng dùng một bài đo tải vào dịch vụ đối tác để thay cho kiểm thử logic nội bộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dừng khi trang rỗng hoặc ít hơn `page_size` | Nhầm số lượng mục với tín hiệu kết thúc; bỏ sót các trang sau | Dùng điều kiện kết thúc trong hợp đồng, ở đây là `next_cursor is None`; kiểm thử trang rỗng có cursor mới |
| Chỉ đặt `Semaphore(2)` rồi coi là hai yêu cầu mỗi giây | Permit chỉ giới hạn việc đồng thời, phản hồi nhanh vẫn làm vượt nhịp | Đặt cổng nhịp dùng đồng hồ đơn điệu cho mọi lần bắt đầu, kể cả retry, bên cạnh semaphore |
| Cắt `Retry-After=120` xuống hai giây rồi thử lại | Gọi trước thời điểm được phép, tiếp tục vi phạm quota | Ghi nhận cooldown đầy đủ; hoãn hoặc dừng job nếu không tự đợi được, lưu thời điểm được tiếp tục |
| Tạo task cho toàn bộ tập dữ liệu trước khi chờ | Task và kết quả chờ vẫn chiếm bộ nhớ dù có semaphore | Chặn số task theo trang hữu hạn hoặc nhóm worker cố định với queue hữu hạn; chặn thêm kích thước mỗi mục |
| `json.loads(chunk)` ngay khi nhận bytes | Chunk không khớp ký tự hay bản ghi; phát sinh lỗi hoặc phát dữ liệu chưa đủ | Tích lũy đến ranh giới dòng, kiểm tra byte rồi giải mã UTF-8 và parse; đóng response khi kết thúc sớm |
| Lưu cursor kế tiếp ngay sau khi tải trang | Lỗi ghi giữa trang khiến lần tiếp tục bỏ qua dữ liệu | Chỉ lưu checkpoint sau toàn bộ upsert thành công; phát lại trang lỗi theo ID/phiên bản |
| Xem HTTP 200 hoặc kết nối đóng là hoàn tất | Lỗi có thể xảy ra sau khi header đã gửi; stream không có xác nhận cuối | Yêu cầu sự kiện `completed` và trạng thái job đã lưu; không suy ra thành công từ số dòng nhận được |

## Bài thực hành

Chỉ dùng các fixture trong tiến trình; không tạo tải lên API thật. Bốn bài độc lập dưới đây tăng dần từ tính ngân sách đến thiết kế phục hồi.

**Bài 1. Tính ngân sách và trần đồng thời.** Một fixture có bốn trang, mỗi trang đúng ba mục. Mỗi trang cần một lần đọc danh sách và mỗi mục cần một lần lấy chi tiết; hai thao tác chi tiết khác nhau bị giới hạn một lần rồi thành công ở lần thử tiếp theo. Không có lần thử nào khác. Cổng nhịp cho phép tối đa một lần bắt đầu mỗi 0,2 giây, lần đầu được bắt đầu tại `t=0`; có hai permit. Hãy đưa ra tổng lần gọi, cận dưới thời điểm bắt đầu lần cuối chỉ xét nhịp, và lý do không thể kết luận job hoàn tất đúng thời điểm đó.

**Bài 2. Kiểm tra ranh giới stream.** Dùng parser mục 5 với `max_chunk=32`, `max_line=64`, `max_total=128`, `max_records=2`. Nguồn giả lần lượt phát `b'{"note":"\xc4'`, `b'\x90"}\n{"n":'`, `b'2}'`. Hãy liệt kê các object thu được, xác định khi nào object đầu được phát và đánh giá riêng trường hợp nối thêm chunk `b'\n{"n":3}\n'` vào nguồn. Nêu một assertion cho trường hợp UTF-8 chưa hoàn chỉnh ở cuối nguồn.

**Bài 3. Cooldown chung khi đích chậm.** Hai coroutine dùng chung quota, thời điểm hiện tại của đồng hồ giả là `t=10`. Một phản hồi chỉ định `Retry-After: 5`; chính sách cho phép tự đợi tối đa hai giây. Không còn request đang bay. Đích nhận chỉ xác nhận một item mỗi giây. Hãy lập bảng quyết định cho việc có được bắt đầu request tại `t=12` và `t=15`, trạng thái job hiện tại, và hai giới hạn cần đặt để đích chậm không gây tăng bộ nhớ vô hạn. Không yêu cầu tính lại giới hạn của nhà cung cấp.

**Bài 4. Phục hồi commit theo trang.**

Một nguồn giả lập có ba trang. Trang đầu chứa `A@1`, `B@1`; trang hai rỗng nhưng có cursor trang ba; trang ba chứa `B@2`, `C@1`. Đích ghi upsert theo ID và chỉ chấp nhận phiên bản không cũ hơn. Commit theo trang. Trong lần đầu, tiến trình dừng sau khi ghi `B@2` nhưng trước khi lưu `C@1` và checkpoint trang ba.

Hãy xác định:

1. Checkpoint nào được phép dùng để tiếp tục?
2. Khi chạy lại trang ba, đích ghi cần xử lý `B@2` như thế nào?
3. Kết thúc thành công có bao nhiêu mục nguồn đã commit và bao nhiêu ID duy nhất?
4. Client chỉ nhận được `item` của `B@2` có được đánh dấu job hoàn tất không?

Đầu ra yêu cầu: bốn câu trả lời tương ứng, kèm nội dung kho cuối và cách client chống hiển thị lặp khi trang ba được phát lại.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** `4 + 4 × 3 + 2 = 18` lần gọi, vì hai lần bị giới hạn vẫn tiêu thụ ngân sách. Cận dưới thời điểm bắt đầu lần cuối là `(18 - 1) × 0,2 = 3,4` giây. Đây không phải thời điểm hoàn tất: còn thời gian đáp ứng, cooldown, chờ permit, ghi đích và checkpoint; hàng rào trang cũng có thể làm bắt đầu muộn hơn.
2. **Bài 2:** Thu được `{"note":"Đ"}` rồi `{"n":2}`. Object đầu chỉ được phát khi chunk thứ hai cung cấp byte `0x90` còn thiếu và dấu xuống dòng; object thứ hai được phát ở EOF vì hợp đồng cho phép dòng cuối không có newline. Nếu nối chunk thứ tư, dòng thứ hai được đóng và phát, nhưng object thứ ba làm vượt `max_records=2`, nên parser báo lỗi trước khi phát nó. Với nguồn kết thúc sau chunk thứ nhất, assertion là parser ném `UnicodeDecodeError` và chưa phát object nào, vì EOF không hoàn thiện được ký tự lẫn bản ghi.
3. **Bài 3:** Cooldown sớm nhất hết tại `t=15`. Tại `t=12` không được gọi; tại `t=15` chỉ được phép tiếp tục một job đã được lên lịch lại, nếu quota, permit và deadline mới đều cho phép. Job hiện tại phải dừng/hoãn chưa hoàn tất vì năm giây vượt chính sách tự đợi, không tự retry sau hai giây. Cần giới hạn số mục chờ bằng trang/queue hữu hạn và giới hạn byte mỗi mục; đồng thời phải `await` xác nhận từ đích để truyền backpressure. Khi khởi động lại, phục hồi thời điểm được gọi từ dữ liệu đã lưu, không tạo cổng nhịp trống rồi gọi sớm.
4. **Bài 4:** Checkpoint hợp lệ gần nhất là sau trang hai, trỏ tới trang ba. `B@2` phải được ghi lại an toàn hoặc nhận diện là cùng phiên bản. Khi hoàn tất có bốn mục nguồn đã commit nhưng ba ID duy nhất; kho cuối là `A@1`, `B@2`, `C@1`. Một `item` của `B@2` không chứng minh trang đã commit hoặc job đã hoàn tất. Client hợp nhất theo `(job_id, record_id, version)` và xác minh checkpoint/trạng thái cuối, nên phát lại không tạo dòng hiển thị trùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giới hạn đồng thời không thay thế được giới hạn nhịp gọi, và ngược lại?
2. Vì sao không thể suy ra `cursor` tiếp theo bằng cách tăng số trang?
3. Dùng đồng hồ thời gian thực và đồng hồ đơn điệu ở hai bước nào khi xử lý `Retry-After` dạng ngày HTTP?
4. Vì sao nhận được `item` trước khi mất kết nối không bảo đảm job đã commit trang?
5. Vì sao ghi idempotent theo ID vẫn cần so sánh phiên bản khi phát lại dữ liệu?
6. Điều gì xảy ra nếu bắt tín hiệu hủy nhưng tiếp tục chạy các task trong request đã bị đóng?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Semaphore giới hạn thao tác đang thực hiện, không giới hạn số lần bắt đầu mỗi giây khi phản hồi nhanh. Cổng nhịp giới hạn lần bắt đầu nhưng không chặn số thao tác tồn đọng khi phản hồi chậm; phải phối hợp cả hai.
2. **Câu 2:** Cursor là token opaque do API cấp, có thể gắn với snapshot hoặc vị trí không có dạng số. Tự suy ra làm sai hợp đồng và có thể bỏ sót hay lặp dữ liệu.
3. **Câu 3:** Lấy ngày HTTP trừ giờ UTC hiện tại bằng đồng hồ thời gian thực để tính khoảng đợi không âm. Sau đó dùng đồng hồ đơn điệu tính deadline chờ trong tiến trình, tránh việc chỉnh giờ hệ thống làm gọi sớm hoặc đợi sai.
4. **Câu 4:** Ví dụ phát `item` ngay sau upsert từng bản ghi nhưng chỉ lưu checkpoint khi cả trang xong. Một mục khác có thể lỗi; client cần kiểm tra checkpoint hoặc trạng thái job đã lưu thay vì coi mất kết nối là thành công.
5. **Câu 5:** ID chỉ giúp hợp nhất cùng một thực thể, không cho biết nội dung nào mới hơn. Nếu phát lại phiên bản cũ mà ghi đè vô điều kiện, dữ liệu mới sẽ bị lùi; so sánh phiên bản ngăn lỗi này.
6. **Câu 6:** Các task có thể tiếp tục chiếm quota, kết nối và bộ nhớ dù không còn đích nhận. Cho tín hiệu hủy truyền lên, hủy task con và dọn response bằng context manager; nếu muốn tiếp tục, chuyển trách nhiệm sang job nền bền vững với trạng thái theo dõi riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Fixture trang ngắn/rỗng có cursor mới vẫn được đọc tiếp; chỉ kết thúc đúng tín hiệu hợp đồng.
- [ ] Schema trang, ID, phiên bản và cursor đều được kiểm tra; cursor lặp và trần trang/bản ghi gây dừng chưa hoàn tất.
- [ ] Mọi lần bắt đầu, kể cả retry và đọc danh sách, đều đi qua cổng nhịp và ngân sách chung đúng phạm vi quota.
- [ ] Kiểm thử đồng hồ giả xác nhận không gọi trước cooldown; khoảng đợi vượt chính sách được lưu/hoãn chứ không bị cắt ngắn.
- [ ] Số task đang tạo, số mục chờ và byte mỗi mục có trần; mock ghi nhận số thao tác đồng thời không vượt cấu hình.
- [ ] Đích chậm làm producer chậm theo qua `await`, không tạo task ghi bị bỏ quên.
- [ ] Parser vượt qua ca UTF-8 bị chia chunk, CRLF, EOF không newline; từ chối dòng quá lớn, JSON hỏng và quá ngân sách bản ghi.
- [ ] Lỗi giữa trang không tiến checkpoint; phát lại không nhân đôi dữ liệu hoặc ghi đè phiên bản mới bằng phiên bản cũ.
- [ ] Client chỉ đánh dấu hoàn tất sau xác nhận cuối; ca mất kết nối sau commit vẫn tra được trạng thái phía server.
- [ ] Deadline và hủy dọn sạch task/response; log và sự kiện lỗi không lộ token, cursor hay payload nhạy cảm.

## 10. Ghi nhớ thiết kế

Phân trang quyết định lấy phần nào; rate limit quyết định khi nào được gọi; giới hạn đồng thời quyết định bao nhiêu việc được ở trong hệ thống cùng lúc; streaming quyết định cách chuyển kết quả dần. Muốn ứng dụng Python tin cậy, phải kết nối cả bốn bằng ngân sách hữu hạn, backpressure và điểm commit rõ ràng.

Một lần chạy chưa xong không nhất thiết phải bỏ đi toàn bộ kết quả. Điều quan trọng là phần đã lưu có thể xác minh, phần cần chạy lại có định danh ổn định, và ứng dụng không bao giờ thông báo hoàn tất chỉ vì đã gửi được vài dòng hoặc kết nối vừa đóng.

## Tài liệu tham khảo

- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra `TaskGroup`, timeout và cách truyền tín hiệu hủy, dọn task con trong ứng dụng bất đồng bộ.
- [Python: Synchronization Primitives](https://docs.python.org/3/library/asyncio-sync.html): Tra ngữ nghĩa `Lock` và `Semaphore`, đặc biệt sự khác nhau giữa permit đồng thời và điều tiết nhịp bắt đầu.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra mục 10.2.3 về hai dạng `Retry-After` và ngữ nghĩa các phương thức HTTP khi cân nhắc thử lại.
- [RFC 6585: Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): Tra mục 4 về `429 Too Many Requests` và thông tin thời gian chờ mà server có thể cung cấp.
- [WHATWG HTML: Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): Tra cấu trúc sự kiện SSE, quy tắc ghép dòng `data:` và sự khác biệt với parser NDJSON.
