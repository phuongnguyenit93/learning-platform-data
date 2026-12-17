# Đọc ghi theo luồng, xử lý hàng loạt và giới hạn bộ nhớ

> **Trọng tâm bài học:** Thiết kế đường đọc, kiểm tra, gom lô và ghi mà mọi phần dữ liệu đang sống đều có giới hạn rõ ràng. **Nguyên tắc cốt lõi:** Dùng generator hoặc chia lô chưa đủ; phải chặn cả kích thước bản ghi, trạng thái giữ lại và lượng công việc đồng thời trên toàn pipeline.

Một công cụ dòng lệnh có thể đọc lần lượt từng dòng nhưng vẫn hết bộ nhớ vì gom kết quả vào một danh sách. Một tác vụ nền có thể chia dữ liệu thành lô nhỏ nhưng vẫn giữ mọi lô trong hàng đợi. Một API có thể trả dữ liệu theo phần nhưng đã tạo toàn bộ nội dung trả về trước đó. Vì vậy, **đọc theo luồng chỉ là một mắt xích; bộ nhớ phải được kiểm soát trên toàn đường đi của dữ liệu**.

Trong phát triển ứng dụng Python, kỹ thuật này giúp nối nguồn dữ liệu, bước kiểm tra, biến đổi và nơi ghi kết quả mà không buộc chúng cùng giữ toàn bộ dữ liệu. Bài học tập trung vào cách thiết kế đó cho CLI, tác vụ nền và phần xử lý dữ liệu nằm phía sau dịch vụ web WSGI hoặc ASGI; không triển khai máy chủ hay truy cập hệ thống bên ngoài.

## Mục tiêu học tập

- Phân biệt khối byte, dòng văn bản, bản ghi và lô xử lý.
- Chọn giới hạn theo số lượng **và** kích thước, đồng thời nhận ra các chỗ vô tình gom toàn bộ dữ liệu.
- Thiết kế đường đọc, xử lý, ghi có áp lực ngược và chính sách lỗi rõ ràng.
- Giải thích vì sao số byte đầu vào, kích thước đối tượng Python và bộ nhớ tiến trình là ba đại lượng khác nhau.

Các ví dụ dùng thư viện chuẩn với mốc đối chiếu Python 3.11. Chúng chỉ dùng vài bản ghi tự tạo và tệp trong thư mục tạm do chương trình sở hữu. Kết quả ghi trong bài là kết quả mong đợi để tự đối chiếu, không phải số đo hiệu năng. Không cần dữ liệu thật, mạng, cơ sở dữ liệu đang vận hành hay đầu vào lớn để hiểu các cơ chế.

## 1. Hiểu đúng đơn vị xử lý

| Đơn vị | Ý nghĩa | Giới hạn cần quan tâm |
| --- | --- | --- |
| Khối byte, hay chunk | Một phần byte được lấy ở mỗi lượt đọc | Số byte trả về mỗi lượt; bộ đệm của lớp I/O vẫn tồn tại riêng |
| Dòng | Phần dữ liệu kết thúc bằng dấu xuống dòng hoặc EOF | Độ dài dòng, không chỉ số dòng |
| Bản ghi | Một đơn vị nghiệp vụ sau khi phân tích cú pháp | Kích thước, số trường, kiểu dữ liệu và mức nở khi chuyển thành đối tượng |
| Lô, hay batch | Một nhóm bản ghi được xử lý hoặc ghi cùng nhau | Số bản ghi, tổng kích thước và thời gian chờ gom lô |
| Luồng | Cách trao đổi dữ liệu dần dần | Mọi bước đều phải tránh tích lũy không giới hạn |

Chunk không phải bản ghi. Một chuỗi UTF-8 có thể bị cắt giữa ký tự khi chia theo byte; một dòng CSV có thể chỉ là một phần của bản ghi có trường nhiều dòng. Không thể tùy ý gọi `decode()` hoặc `split(',')` trên từng chunk rồi coi đó là dữ liệu hoàn chỉnh.

Một pipeline dễ kiểm soát thường có dạng:

```text
nguồn được sở hữu
    → đọc có giới hạn
    → nhận diện ranh giới bản ghi
    → kiểm tra cấu trúc và kích thước
    → gom lô có giới hạn
    → xử lý và ghi xong lô hiện tại
    → mới lấy thêm dữ liệu
```

Nếu nguồn cung cấp dữ liệu khi phía sau yêu cầu, còn phía sau ghi xong rồi mới yêu cầu phần tiếp theo, tốc độ đọc tự giảm khi ghi chậm. Đó là dạng áp lực ngược đơn giản nhất. Nó không cần hàng đợi hay nhiều luồng thực thi.

```mermaid
flowchart TD
    A["Nguồn tổng hợp trong thư mục được sở hữu"] --> B["Đọc một ứng viên với cận byte"]
    B --> C{"Đạt giới hạn và hợp đồng?"}
    C -->|Không| H["Dừng và không công bố kết quả dở dang"]
    C -->|Có| D["Giải mã, kiểm tra và tạo bản ghi nhỏ"]
    D --> E["Gom lô theo số lượng và byte"]
    E --> F["Ghi xong lô hiện tại"]
    F --> G{"Đã hết nguồn?"}
    G -->|Chưa| B
    G -->|Rồi| I["Phát và ghi lô cuối nếu có, rồi đóng tài nguyên"]
```

Sơ đồ mô tả quyền kéo dữ liệu của phía nhận, không phải các worker chạy song song. Trong triển khai ở mục 5, EOF được bộ gom xử lý để phát phần lô còn lại; bước ghi phải tiêu thụ cả lô cuối đó trước khi báo hoàn tất.

### Những thao tác phá vỡ tính tuần tự

Các biểu thức dưới đây có thể hữu ích với tập dữ liệu đã biết là nhỏ, nhưng không chứng minh được một đường xử lý có bộ nhớ bị chặn:

```python
# Các mẫu cần nhận diện, không phải chương trình hoàn chỉnh.
all_rows = list(rows)
all_lines = source.readlines()
all_text = source.read()
ordered = sorted(rows, key=key_function)
all_output = b"".join(encoded_parts)
```

Đổi `rows` thành generator không sửa được các thao tác gom dữ liệu ở phía sau. Tương tự, một `dict` cộng dồn theo từng khóa vẫn tăng theo số khóa khác nhau; một `set` lưu mọi mã đã gặp vẫn tăng theo số mã. Nếu cần sắp xếp toàn bộ hoặc loại trùng toàn cục, phải đưa phần trạng thái đó vào thiết kế riêng, chẳng hạn xử lý trên kho lưu trữ phù hợp với ngân sách, thay vì gọi nó là “streaming” rồi bỏ qua chi phí.

## 2. Từ mục tiêu bộ nhớ đến các giới hạn cụ thể

Giả sử `N` là tổng số bản ghi, `B` là số bản ghi tối đa mỗi lô, còn `R` là cận trên hợp lý cho bộ nhớ của một bản ghi sau biến đổi. Nếu chỉ giữ một số hữu hạn lô và trạng thái tổng hợp không tăng theo `N`, phần dữ liệu đang hoạt động có thể có quy mô `O(B × R)` thay vì `O(N × R)`.

Điều kiện quan trọng nằm ở chữ **nếu**:

- `B` hữu hạn nhưng kích thước mỗi bản ghi không bị chặn thì chưa đủ.
- Bản ghi thô nhỏ nhưng phép biến đổi tạo thêm danh sách, chuỗi hoặc nhiều kết quả thì phải chặn cả đầu ra.
- Lô nhỏ nhưng hàng đợi hoặc danh sách kết quả tăng dần thì bộ nhớ vẫn tăng theo công việc.
- Bộ đệm của thư viện, cache, trình điều khiển cơ sở dữ liệu và nhiều tác vụ chạy đồng thời đều phải được tính đến.

Một mô hình ước lượng để rà soát thiết kế là:

```text
M_đỉnh ≈ K + C + D + (W + Q + A) × L + S + phần dự phòng
```

Trong đó:

- `K`: bộ nhớ nền của tiến trình và các thành phần đã nạp.
- `C`: các bộ đệm đọc/ghi đang tồn tại.
- `D`: dữ liệu thô, dữ liệu đã giải mã và đối tượng trung gian của bản ghi đang phân tích.
- `L`: bộ nhớ thực tế của một lô sau biến đổi, không phải chỉ độ dài tệp biểu diễn lô.
- `W`: số lô được các worker xử lý cùng lúc; `Q`: số lô chờ trong hàng đợi.
- `A`: số lô bổ sung được giữ ở bộ gom, khâu lấy trước hoặc mã gọi.
- `S`: trạng thái phía ghi, tổng hợp, cache và kết quả chưa giải phóng.

Đây là công cụ suy luận, không phải công thức bảo đảm RSS của mọi nền tảng. Các vùng nhớ có thể dùng chung hoặc tạo thêm bản sao; bộ cấp phát và thư viện còn có chi phí riêng. Hãy ghi rõ giả định thay vì đưa một hệ số cố định như “JSON luôn nở gấp hai lần”.

### Ba loại giới hạn khác nhau

1. **Giới hạn vận chuyển:** số byte mỗi lần đọc, mỗi bản ghi biểu diễn và mỗi lô biểu diễn.
2. **Giới hạn trạng thái:** số đối tượng đang sống, số lô chờ, cache và số công việc đồng thời.
3. **Giới hạn vận hành:** tổng công việc được chấp nhận, thời gian xử lý, dung lượng tệp tạm và giới hạn bộ nhớ do môi trường triển khai áp dụng.

Một giới hạn không thay thế hai loại còn lại. Ghi tạm ra đĩa có thể giảm dữ liệu giữ trong Python nhưng chuyển chi phí sang dung lượng lưu trữ; vị trí tệp tạm cũng có thể nằm trên hệ thống tệp dùng RAM. Không nên mặc định rằng mọi tệp tạm đều nằm ngoài ngân sách bộ nhớ của môi trường.

## 3. Đọc và ghi khối byte có giới hạn

Khi chỉ sao chép dữ liệu, không cần hiểu từng dòng hay giải mã văn bản. Ví dụ độc lập dưới đây tạo đúng 9 byte, sao chép từng phần tối đa 4 byte và chỉ đọc lại tối đa 10 byte để đối chiếu.

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def copy_demo(source_path, output_path):
    total = 0
    with source_path.open("rb") as source:
        with output_path.open("wb") as output:
            while True:
                block = source.read(4)
                if block == b"":
                    break
                output.write(block)
                total += len(block)
    return total


with TemporaryDirectory(prefix="python-stream-demo-") as directory:
    root = Path(directory)
    source_path = root / "source.bin"
    output_path = root / "copy.bin"

    with source_path.open("wb") as source:
        source.write(b"A1\nB2\nC3\n")

    copied = copy_demo(source_path, output_path)
    with output_path.open("rb") as output:
        copied_content = output.read(10)

    print(copied)
    print(repr(copied_content))
```

Kết quả mong đợi:

```text
9
b'A1\nB2\nC3\n'
```

Ba khối lần lượt là `b'A1\nB'`, `b'2\nC3'` và `b'\n'`. Dấu xuống dòng không có ý nghĩa đặc biệt với phép sao chép này.

Ở chế độ nhị phân, dữ liệu là `bytes`; ở chế độ văn bản, dữ liệu là `str`. `read(n)` của luồng văn bản giới hạn số ký tự, không phải số byte UTF-8. Cần phân biệt giới hạn dữ liệu trả về với kích thước bộ đệm bên dưới. Mẫu trên dùng tệp cục bộ có đệm, hoạt động chặn; không phải bộ xử lý tổng quát cho raw I/O hoặc socket không chặn với khả năng đọc/ghi một phần. [Tài liệu Python về I/O](https://docs.python.org/3.11/library/io.html)

Với văn bản, hãy dùng lớp đọc có giải mã phù hợp và khai báo `encoding="utf-8"` khi đó là mã hóa của dữ liệu. Nếu cần tự chia byte rồi giải mã, phải giữ trạng thái giải mã qua ranh giới khối; không giải mã từng khối độc lập một cách tùy tiện.

`TemporaryDirectory` được dùng làm context manager để quản lý và thu dọn thư mục tạm khi rời phạm vi sử dụng. Không dùng tên tệp cố định ngoài thư mục này và không ghi đè tệp của người khác. [Tài liệu `tempfile`](https://docs.python.org/3.11/library/tempfile.html#tempfile.TemporaryDirectory)

## 4. Chọn định dạng có thể nhận diện bản ghi từng phần

### 4.1. Dòng ngắn đã biết trước không đồng nghĩa với mọi dòng đều an toàn

`for line in source` tránh tạo danh sách tất cả các dòng, nhưng vẫn có thể tạo một đối tượng lớn bằng cả dòng hiện tại. Đối với định dạng quy định mỗi bản ghi nằm trên một dòng, có thể đọc bằng `readline(limit + 1)` ở chế độ nhị phân, kiểm tra vượt giới hạn rồi mới giải mã. Đọc thêm một byte giúp phân biệt trường hợp “đúng giới hạn” với “đã vượt giới hạn”. Nếu vượt, dừng công việc theo chính sách đã chọn; không nối thêm từng mẩu cho đến khi gặp xuống dòng.

Giới hạn cần ghi rõ có tính ký tự kết thúc dòng hay không. Trong ví dụ tiếp theo, giới hạn **bao gồm byte LF**; bản ghi cuối cũng bắt buộc có LF. Đây là hợp đồng riêng của dữ liệu minh họa, không phải yêu cầu của mọi định dạng văn bản. Theo API I/O của Python, `readline(size)` trên luồng nhị phân trả về không quá số byte chỉ định; không nên dùng `readlines(hint)` như một giới hạn cứng cho kích thước từng dòng. [Tài liệu đọc dòng](https://docs.python.org/3.11/library/io.html#io.IOBase.readline)

### 4.2. CSV cần parser CSV

CSV có quy tắc trích dẫn, dấu phân cách và trường có thể chứa dấu xuống dòng. Vì thế, dùng `csv.reader` hoặc `csv.DictReader`, không tách bằng `split(',')` hay mặc định một dòng vật lý bằng một bản ghi. Khi mở tệp cho mô-đun `csv`, dùng `newline=""` và chỉ rõ mã hóa văn bản. [Tài liệu `csv`](https://docs.python.org/3.11/library/csv.html)

`csv.field_size_limit()` giới hạn kích thước trường mà parser chấp nhận; nó không tự tạo ngân sách cho cả bản ghi, số cột, lô hay toàn tiến trình. Kiểm tra số cột sau khi parser trả về vẫn diễn ra sau khi bản ghi đó đã được tạo. Vì vậy, khi cần cận chặt, hợp đồng nguồn và lớp tiếp nhận phải kiểm soát được cả kích thước bản ghi, không chỉ bổ sung một phép kiểm tra quá muộn. [Giới hạn trường CSV](https://docs.python.org/3.11/library/csv.html#csv.field_size_limit)

### 4.3. Một tài liệu JSON khác với các bản ghi JSON độc lập

`json.load(file)` trả về đối tượng Python của tài liệu JSON, không trả dần từng phần tử của một mảng. Đổi `json.loads(file.read())` thành `json.load(file)` không biến một mảng JSON thành iterator có bộ nhớ cố định. Gọi `json.dump()` nhiều lần vào cùng một tệp cũng không tự tạo một tài liệu JSON hợp lệ. [Tài liệu `json`](https://docs.python.org/3.11/library/json.html)

Với dữ liệu tự thiết kế cho bài học, ta chọn mỗi dòng chứa một đối tượng JSON nhỏ, độc lập, không định dạng nhiều dòng; LF đóng vai trò phân cách. Parser vẫn tạo đối tượng đầy đủ của **một** bản ghi, nhưng độ dài biểu diễn của bản ghi được kiểm tra trước. Đây là lựa chọn định dạng, không phải một chế độ streaming tùy chọn của `json.load()`.

## 5. Sản phẩm mẫu: pipeline hoàn chỉnh đọc bản ghi nhỏ, gom lô, ghi CSV

### 5.1. Hợp đồng và dữ liệu tổng hợp

Kịch bản là một CLI nội bộ xuất số lượng từ tệp JSON từng dòng sang CSV để đối chiếu. Sản phẩm gồm chương trình độc lập bên dưới, tệp `result.csv` có header và năm dòng dữ liệu, cùng số đếm dòng và tổng đơn vị; toàn bộ đầu vào, đầu ra chỉ nằm trong thư mục tạm do chương trình sở hữu.

Nguồn có đúng năm cặp `(id, units)`:

```text
(1, 2), (2, 1), (3, 3), (4, 2), (5, 4)
```

Các quy tắc của ví dụ:

- Mỗi dòng là một đối tượng có đúng hai khóa `id` và `units`, đều là số nguyên; không chấp nhận `bool` thay cho số nguyên.
- `id` thuộc 1 đến 9; `units` thuộc 0 đến 9. Mỗi bản ghi sau kiểm tra trở thành một tuple hai số nguyên nhỏ.
- Tệp được chương trình tự tạo bằng UTF-8, mỗi dòng có LF cuối dòng; không có dòng trống.
- Tối đa 32 byte mỗi dòng, bao gồm LF, và tối đa 8 bản ghi được chấp nhận.
- Mỗi lô có tối đa 2 bản ghi và tối đa 38 byte **biểu diễn đầu vào**.
- Một bản ghi không vừa ngân sách lô sẽ gây lỗi, không được lặng lẽ bỏ qua hoặc tự vượt giới hạn.

Mỗi dòng trong bộ dữ liệu này dài 19 byte, nên năm dòng dài 95 byte. Các giá trị nhỏ được chọn để có thể tính tay; không phải cấu hình tối ưu để triển khai thật.

### 5.2. Chương trình minh họa độc lập

```python
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory


def iter_demo_records(source, max_line_bytes=32, max_records=8):
    if max_line_bytes <= 0 or max_records <= 0:
        raise ValueError("Giới hạn nguồn phải dương")

    line_number = 0
    while True:
        raw = source.readline(max_line_bytes + 1)
        if raw == b"":
            return

        line_number += 1
        if line_number > max_records:
            raise ValueError("Vượt số bản ghi được chấp nhận")
        if len(raw) > max_line_bytes:
            raise ValueError(f"Dòng {line_number}: vượt giới hạn byte")
        if not raw.endswith(b"\n"):
            raise ValueError(f"Dòng {line_number}: thiếu LF cuối dòng")

        try:
            item = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Dòng {line_number}: dữ liệu không hợp lệ") from error

        if not isinstance(item, dict) or set(item) != {"id", "units"}:
            raise ValueError(f"Dòng {line_number}: sai cấu trúc")
        if type(item["id"]) is not int or not 1 <= item["id"] <= 9:
            raise ValueError(f"Dòng {line_number}: id không hợp lệ")
        if type(item["units"]) is not int or not 0 <= item["units"] <= 9:
            raise ValueError(f"Dòng {line_number}: units không hợp lệ")

        yield (item["id"], item["units"]), len(raw)


def iter_batches(records, max_items, max_payload_bytes):
    if max_items <= 0 or max_payload_bytes <= 0:
        raise ValueError("Giới hạn lô phải dương")

    batch = []
    payload_bytes = 0

    for record, size_bytes in records:
        if size_bytes <= 0 or size_bytes > max_payload_bytes:
            raise ValueError("Một bản ghi không vừa ngân sách lô")

        if batch and (
            len(batch) >= max_items
            or payload_bytes + size_bytes > max_payload_bytes
        ):
            yield batch, payload_bytes
            batch = []
            payload_bytes = 0

        batch.append(record)
        payload_bytes += size_bytes

    if batch:
        yield batch, payload_bytes


with TemporaryDirectory(prefix="python-batch-demo-") as directory:
    root = Path(directory)
    source_path = root / "demo.jsonl"
    output_path = root / "result.csv"
    demo_rows = ((1, 2), (2, 1), (3, 3), (4, 2), (5, 4))

    with source_path.open("wb") as source:
        for row_id, units in demo_rows:
            text = json.dumps(
                {"id": row_id, "units": units},
                separators=(",", ":"),
            )
            source.write(text.encode("utf-8") + b"\n")

    rows_written = 0
    total_units = 0
    with source_path.open("rb") as source:
        with output_path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(("id", "units"))

            records = iter_demo_records(source)
            for batch, payload_bytes in iter_batches(records, 2, 38):
                for row_id, units in batch:
                    writer.writerow((row_id, units))
                    rows_written += 1
                    total_units += units
                print([row_id for row_id, _ in batch], payload_bytes)
                del batch

    print(f"rows={rows_written} units={total_units}")
    with output_path.open("r", encoding="utf-8", newline="") as output:
        print(output.read(100), end="")
```

Kết quả mong đợi:

```text
[1, 2] 38
[3, 4] 38
[5] 19
rows=5 units=12
id,units
1,2
2,1
3,3
4,2
5,4
```

Dòng JSON đầu tiên là `{"id":1,"units":2}` cộng LF. Kết quả có năm dòng dữ liệu, không mất bản ghi cuối, và tổng `units` là `2 + 1 + 3 + 2 + 4 = 12`. Phần đọc lại tối đa 100 ký tự chỉ phục vụ đối chiếu tệp CSV rất ngắn này; nó không phải cách trả toàn bộ kết quả của một dịch vụ xuất dữ liệu.

### 5.3. Vì sao các giới hạn đặt ở những vị trí đó?

**Kiểm tra byte trước khi giải mã.** Một lần gọi `readline()` chỉ trả nhiều nhất 33 byte cho lớp mã này. Nếu dài hơn 32 byte, hàm dừng trước `decode()` và `json.loads()`. Bộ đệm đọc bên dưới có thể đọc trước nhiều hơn số byte trả về, nên 33 byte không phải tổng bộ nhớ I/O.

**Kiểm tra cấu trúc trước khi đưa vào lô.** Parser tạo một đối tượng cho dòng đã giới hạn; bước kiểm tra sau đó chỉ cho phép tuple hai số nguyên nhỏ đi tiếp. Không mang theo toàn bộ `dict` nếu phía ghi không cần nó. Tuy vậy, generator vẫn giữ một số biến cục bộ ở thời điểm tạm dừng; không nên tuyên bố rằng chỉ có duy nhất tuple đó tồn tại.

**Gom theo cả số lượng và byte.** Trước khi thêm một bản ghi, hàm kiểm tra xem lô hiện tại có cần được phát ra hay không. Trường hợp một bản ghi tự nó vượt ngân sách được xử lý riêng. Do có thể lấy trước một bản ghi để quyết định đóng lô, ngân sách phải bao gồm cả bản ghi đang xét ngoài lô hiện tại.

**Phát lô cuối ở EOF.** Nếu bỏ nhánh `if batch:` sau vòng lặp, bản ghi thứ năm biến mất. Đầu vào rỗng thì không phát lô rỗng.

**Không tái sử dụng danh sách đã phát.** Sau `yield`, hàm gán `batch = []`, không gọi `batch.clear()` trên danh sách đã trao cho phía nhận. Hai bên không nên vô tình cùng sửa một vật chứa đang được dùng.

**Ghi xong rồi mới đọc tiếp.** Không có danh sách `all_batches`, không có hàng đợi và không tạo nhiệm vụ nền cho từng lô. `del batch` bỏ tham chiếu của phía gọi sau khi dùng xong; nó không phải lệnh yêu cầu hệ điều hành lập tức thu hồi RAM. Nếu mã gọi giữ lô trong nơi khác, lô đó vẫn còn sống.

**Byte biểu diễn không bằng bộ nhớ lô.** Con số 38 là tổng độ dài dòng JSON đầu vào, không phải 38 byte RAM cho danh sách tuple. Trong ví dụ này, số trường và miền giá trị nhỏ giúp trạng thái sau kiểm tra có giới hạn rõ. Với phép biến đổi có thể làm nở dữ liệu, phải bổ sung ngân sách cho kết quả biến đổi và bộ đệm phía ghi.

**Số bản ghi tối đa là một chính sách riêng.** Giới hạn 8 bản ghi chặn lượng công việc được chấp nhận của ví dụ. Để nhận biết nguồn còn dữ liệu vượt chính sách, hàm có thể đọc thêm một ứng viên rồi báo lỗi; không nên diễn giải giới hạn này thành “tuyệt đối không đọc thêm byte nào”.

**Nhánh biên của sản phẩm.** Giữ nguyên năm bản ghi nhưng hạ ngân sách lô từ 38 xuống 18 byte: bản ghi đầu dài 19 byte bị từ chối bằng `ValueError("Một bản ghi không vừa ngân sách lô")`. Header CSV đã được ghi, chưa có dòng dữ liệu nào được ghi; lỗi không bị bắt để báo thành công. Vì tệp chỉ thuộc thư mục tạm, chương trình không công bố tệp dở dang cho người dùng và context manager vẫn thu dọn tài nguyên.

## 6. Chọn kích thước lô và giữ áp lực ngược

### 6.1. Lô nhỏ và lô lớn đánh đổi điều gì?

Một mô hình thời gian đơn giản cho việc ghi `N` bản ghi là:

```text
T ≈ N × t_xử_lý_mỗi_bản_ghi + số_lô × t_chi_phí_cố_định_mỗi_lần_ghi
```

Mô hình này chỉ giúp giải thích vì sao gom lô có thể giảm chi phí gọi. Nó chưa tính tranh chấp tài nguyên, chi phí phân tích, độ trễ kho dữ liệu hoặc băng thông.

| Chọn lô nhỏ hơn | Chọn lô lớn hơn |
| --- | --- |
| Ít dữ liệu giữ đồng thời hơn | Có thể giảm số lần gọi nơi ghi |
| Kết quả đầu tiên có thể tới sớm hơn | Có thể tăng thời gian chờ gom lô |
| Phạm vi phải làm lại sau lỗi nhỏ hơn | Một lần lỗi có thể ảnh hưởng nhiều bản ghi hơn |
| Chi phí cố định có thể chiếm tỷ trọng lớn hơn | Có thể cần thêm bộ nhớ và thời gian giữ tài nguyên |

Không có kích thước lô mặc định tối ưu cho mọi ứng dụng. Hãy bắt đầu bằng một ngân sách rõ ràng, chọn vài cấu hình nhỏ có cùng dữ liệu và so sánh kết quả đúng trước khi bàn đến tốc độ. Với nguồn kéo dài không có EOF ngay, có thể cần cả thời hạn chờ gom lô để không giữ kết quả quá lâu; điều đó đòi hỏi nguồn hoặc bộ lập lịch hỗ trợ chờ có thời hạn, chứ không chỉ thêm một phép so sánh thời gian sau một lệnh đọc đang chặn.

### 6.2. Nếu thêm xử lý đồng thời

Mỗi worker có thể giữ một lô, còn producer và hàng đợi cũng có thể giữ thêm lô. Vì thế, tăng số worker là thay đổi ngân sách bộ nhớ chứ không chỉ thay đổi tốc độ.

Với trao đổi giữa các thread, `queue.Queue(maxsize=q)` giới hạn số phần tử chờ khi `q` dương; thao tác `put()` mặc định sẽ chờ khi đầy. `maxsize=0` không có nghĩa là không cho chờ phần tử nào mà là không đặt cận số phần tử. Cận này tính theo **phần tử**, không phải byte. [Tài liệu `queue.Queue`](https://docs.python.org/3.11/library/queue.html#queue.Queue)

Một thiết kế có áp lực ngược cần trả lời được:

- Hàng đợi chứa bản ghi hay lô, và mỗi phần tử có kích thước tối đa bao nhiêu?
- Có bao nhiêu phần tử đã được lấy khỏi hàng đợi nhưng vẫn đang xử lý?
- Có giới hạn số công việc đã gửi nhưng chưa hoàn tất không?
- Nếu nơi ghi lỗi, producer đang chờ và các worker còn lại được đánh thức, hủy hoặc dừng thế nào?
- Kết quả sai thứ tự có được chấp nhận không? Nếu buộc giữ thứ tự, vùng đệm đợi kết quả trước có bị chặn không?

Không tạo một task hoặc future cho mọi bản ghi rồi mới bắt đầu chờ kết quả. Đường xử lý trông có vẻ bất đồng bộ nhưng danh sách công việc và kết quả chờ có thể trở thành phần tích lũy chính.

## 7. Nối vào ứng dụng thật mà không làm mất các bảo đảm

### CLI và tệp đầu ra

Vòng đời file phải bao trùm lúc tiêu thụ iterator. Không mở file trong một khối `with`, trả về generator chưa được tiêu thụ rồi để file đóng trước khi mã gọi bắt đầu đọc. Khi chỉ đọc một phần rồi dừng, phía sở hữu tài nguyên vẫn phải bảo đảm đóng file.

Khi có lỗi giữa chừng, tệp đã được ghi một phần không tự biến thành kết quả đầy đủ. Với dữ liệu người dùng thật, cần tách đường dẫn đang tạo và kết quả đã hoàn tất, chỉ công bố kết quả khi tất cả bước cần thiết thành công. Bảo đảm thay thế tệp, độ bền lưu trữ khi sự cố và xử lý đồng thời là các yêu cầu riêng cần thiết kế theo môi trường; `with` không tự cung cấp toàn bộ các bảo đảm đó.

Ví dụ trong bài chỉ ghi vào thư mục tạm và không công bố tệp ra ngoài. Nếu gặp lỗi thì công việc thất bại; không có chiến lược âm thầm bỏ qua bản ghi. Đây là chủ ý để tránh tạo một kết quả thiếu mà vẫn báo thành công.

### Cơ sở dữ liệu và tác vụ nền

Không gọi thao tác lấy toàn bộ kết quả rồi mới chia danh sách thành lô. Chọn cách đọc tăng dần phù hợp với thư viện và kiểm tra xem trình điều khiển có lấy trước toàn bộ dữ liệu ở lớp khác hay không. Chẳng hạn, `sqlite3.Cursor.fetchmany(size)` trả về một danh sách tối đa `size` dòng của tập kết quả còn lại, và trả danh sách rỗng khi hết; điều này mô tả lô được trả về ở API, không phải một chứng nhận cho tổng bộ nhớ mọi cơ sở dữ liệu. [Tài liệu `sqlite3.Cursor.fetchmany`](https://docs.python.org/3.11/library/sqlite3.html#sqlite3.Cursor.fetchmany)

Chia lô và chia transaction là hai quyết định khác nhau. Nếu mỗi lô được commit riêng, lỗi ở lô sau không mặc nhiên hoàn tác các lô đã commit. Nếu cần làm lại tác vụ nền, phải xác định khóa ổn định, cách tránh ghi trùng và thời điểm ghi checkpoint sau khi dữ liệu tương ứng đã được lưu thành công. Không lưu một danh sách lỗi đầy đủ trong RAM khi mục tiêu là giữ bộ nhớ có giới hạn; dùng số đếm và một số mẫu lỗi nhỏ, có giới hạn, không chứa nội dung nhạy cảm.

### API, WSGI và ASGI

Khi ghép pipeline vào phản hồi HTTP, cần kiểm tra toàn đường đi: truy vấn, serializer, framework, middleware, máy chủ và proxy. Việc trả về một iterator ở một lớp không chứng minh các lớp khác không gom dữ liệu. Tương tự, khai báo hàm `async` không tự biến thao tác đọc tệp đồng bộ thành thao tác không chặn.

Thiết kế phải xác định giới hạn số yêu cầu cùng xuất dữ liệu, giới hạn bộ đệm mỗi yêu cầu, hành vi khi người nhận đọc chậm hoặc ngắt kết nối, cùng cách đóng tài nguyên khi hủy. Sau khi đã gửi một phần phản hồi, không nên giả định còn có thể thay nó bằng một tài liệu lỗi hoàn chỉnh. Đây là các điểm cần xác minh trong tài liệu chính thức của bộ công nghệ cụ thể trước khi triển khai, không phải mã triển khai web trong bài này.

## 8. Đánh giá đúng: kết quả trước, số đo sau

### 8.1. Các trường hợp nhỏ để tự đối chiếu

Giữ nguyên dữ liệu tổng hợp của mục 5, không tăng kích thước tệp. Có thể suy luận các kết quả sau trên giấy hoặc đưa vào bộ kiểm thử cục bộ của ứng dụng do mình sở hữu:

| Trường hợp | Kết quả cần có |
| --- | --- |
| Nguồn rỗng | Không có lô dữ liệu; phần ghi CSV vẫn có thể tạo header theo chính sách của ví dụ |
| 5 bản ghi, `max_items=2`, `max_payload_bytes=38` | Lô có số phần tử `2, 2, 1`; tổng 5 dòng và 12 đơn vị |
| 5 bản ghi, `max_items=3`, `max_payload_bytes=38` | Vẫn là `2, 2, 1`, vì giới hạn byte thắng giới hạn số lượng |
| Giới hạn lô 18 byte | Bản ghi đầu dài 19 byte gây lỗi; chưa có dòng dữ liệu nào được ghi, nhưng header đã được ghi |
| Giới hạn dòng 18 byte | Dòng đầu bị từ chối trước khi phân tích JSON |
| Giới hạn dòng 19 byte | Năm dòng hợp lệ đều vừa cận, bao gồm LF |
| Chỉ bỏ LF của dòng cuối trong dữ liệu nhỏ | Hàm báo lỗi thiếu LF; không coi đoạn cuối là bản ghi hợp lệ theo hợp đồng này |
| `max_items=0` | Báo lỗi cấu hình khi iterator bắt đầu được tiêu thụ |

Lưu ý hàm có `yield` là generator: phần thân, bao gồm kiểm tra tham số, thường chỉ bắt đầu khi lấy phần tử. Nếu API phải báo lỗi ngay lúc cấu hình, có thể tách kiểm tra cấu hình khỏi generator.

Khi thêm kiểm thử tự động, ưu tiên những bất biến:

- Số bản ghi đầu ra bằng số bản ghi hợp lệ được chấp nhận; không trùng hoặc mất bản ghi tại ranh giới lô.
- Mọi lô không rỗng, không quá số lượng và không quá ngân sách byte đã định nghĩa.
- Nơi ghi nhận dữ liệu theo đúng thứ tự nếu đó là yêu cầu.
- Một lỗi không bị biến thành thông báo hoàn tất; không ghi checkpoint trước khi lưu thành công.
- Không thành phần nào giữ toàn bộ lịch sử lô hoặc toàn bộ nội dung lỗi.

### 8.2. Phân biệt số đo và suy luận

Để quan sát phần cấp phát Python trong một kiểm thử nhỏ đã được phép, `tracemalloc.get_traced_memory()` cung cấp bộ nhớ hiện tại và mức đỉnh của các khối đang được theo dõi. Cần bắt đầu theo dõi trước phần công việc quan tâm. Số liệu này không đồng nhất với toàn bộ RSS của tiến trình và không bao quát mọi cấp phát bên ngoài cơ chế được theo dõi. Chính công cụ đo cũng có chi phí. [Tài liệu `tracemalloc`](https://docs.python.org/3.11/library/tracemalloc.html)

`sys.getsizeof(batch)` chỉ tính phần bộ nhớ trực tiếp của đối tượng danh sách, không cộng tự động mọi tuple, chuỗi và đối tượng được tham chiếu. Nó không phải cách chứng minh lô chỉ chiếm từng ấy RAM. [Tài liệu `sys.getsizeof`](https://docs.python.org/3.11/library/sys.html#sys.getsizeof)

Các chỉ số nên ghi riêng khi đánh giá ứng dụng gồm: số bản ghi xử lý, số lô, kích thước lô lớn nhất theo đơn vị đã công bố, thời gian đến kết quả đầu, thời gian hoàn tất và mức bộ nhớ đỉnh theo công cụ cụ thể. Không đưa ra một con số RAM hay tốc độ cố định cho ví dụ này: chúng phụ thuộc bản dựng Python, hệ điều hành, I/O và cách đo.

Một tập dữ liệu nhỏ đủ để phát hiện mất lô cuối, sai ranh giới byte hoặc vô tình giữ tham chiếu. Nó không đủ để chứng minh tốc độ hay độ ổn định của hệ thống ở tải vận hành. Kết luận về bộ nhớ cần kết hợp cấu trúc chương trình, các giới hạn đã đặt và quan sát phù hợp, không suy từ một lần chạy ngắn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `list(records)` hoặc giữ mọi lô trong `all_batches` trước khi ghi | Iterator bị tiêu thụ hết; bộ nhớ tăng theo tổng bản ghi hoặc tổng lô | Sai: gom hết rồi mới lặp. Đúng: lấy một lô, ghi xong và bỏ tham chiếu rồi mới yêu cầu lô tiếp theo như mục 5 |
| Chỉ đặt `max_items=2`, cho phép mỗi bản ghi dài tùy ý | Hai đối tượng vẫn có thể lớn; cận số lượng không chặn kích thước | Đặt cận byte trước giải mã, kiểm tra cấu trúc và miền giá trị, rồi chặn cả byte biểu diễn lẫn số lượng mỗi lô |
| Giải mã độc lập mỗi khối byte bằng UTF-8 | Ranh giới khối có thể cắt một ký tự nhiều byte, gây lỗi hoặc làm sai dữ liệu nếu bỏ qua lỗi | Dùng luồng văn bản có `encoding="utf-8"` hoặc bộ giải mã tăng dần giữ trạng thái; không coi chunk là bản ghi |
| Quên `if batch:` ở cuối `iter_batches` | Lô chưa đầy ở EOF không được phát, ví dụ mất bản ghi thứ năm | Giữ nhánh phát lô cuối không rỗng; đối chiếu trường hợp năm bản ghi với cỡ lô hai phải cho `2, 2, 1` |
| Gọi `batch.clear()` sau khi `yield batch` | Phía nhận có thể còn giữ chính danh sách ấy và thấy dữ liệu bị xóa | Tạo danh sách mới bằng `batch = []` sau `yield`; không sửa vật chứa đã trao cho phía nhận |
| Coi `queue.Queue(maxsize=0)` là hàng đợi không cho tồn đọng | Giá trị này bỏ cận số phần tử; producer có thể tích lũy công việc khi nơi ghi chậm | Đặt `maxsize` dương, giới hạn kích thước từng phần tử và tính cả lô đang xử lý ngoài hàng đợi |
| Bắt lỗi giữa chừng rồi vẫn báo xuất tệp thành công | Header hoặc một số dòng đã ghi không có nghĩa là kết quả đầy đủ; tác vụ sau có thể dùng nhầm tệp thiếu | Tách tệp đang tạo khỏi kết quả đã công bố; khi lỗi phải báo thất bại, đóng tài nguyên và không công bố kết quả dở dang |

## Bài thực hành

Các bài độc lập dưới đây chỉ yêu cầu phân tích trên giấy hoặc viết phương án kiểm thử, không yêu cầu chạy chương trình. Dùng đúng các dữ kiện nhỏ, tổng hợp đã cho; mọi kết quả cần nêu là kết quả mong đợi, không phải số đo bộ nhớ hay tốc độ.

1. **Cơ bản: đọc theo khối.** Một tệp nhị phân do bài tập sở hữu chứa đúng `b"ABC\nD\n"`. Áp dụng vòng lặp của `copy_demo` với mỗi lần `read(4)`. Liệt kê các khối khác rỗng, tổng byte sao chép và nội dung đầu ra; giải thích vì sao không được coi mỗi khối là một dòng.
2. **Gom lô theo hai giới hạn.** Nguồn chỉ có `(id, units)` là `(1, 4), (2, 0), (3, 2)`, mã hóa đúng như mục 5 nên mỗi dòng dài 19 byte bao gồm LF. Với `max_items=3`, `max_payload_bytes=38` và các giới hạn nguồn mặc định, hãy nêu ID và tổng byte của từng lô, nội dung CSV hoàn chỉnh, `rows_written` và `total_units`. Giải thích giới hạn nào quyết định việc đóng lô đầu.
3. **Ngoại lệ trước khi ghi lô.** Nguồn có hai dòng UTF-8 kết thúc LF: `{"id":1,"units":2}` và `{"id":2,"units":true}`. Dùng `iter_demo_records` với cận dòng 32 byte, tối đa 3 bản ghi; dùng `iter_batches` với tối đa 2 phần tử và 64 byte, phía ghi giống mục 5. Hãy xác định lỗi, nơi lỗi phát sinh, bản ghi nào đã được đưa vào bộ gom, và nội dung CSV đã ghi khi lỗi truyền ra. Đề xuất điều kiện nghiệm thu để không công bố nhầm tệp thiếu.
4. **Thiết kế ngân sách có đồng thời.** Một mô hình giả định cho ứng dụng do bạn sở hữu có `K=12 MiB`, `C=1 MiB`, `D=1 MiB`, `L=2 MiB`, `S=2 MiB`, dự phòng `4 MiB`, `W=2`, `A=1` và ngân sách tổng `32 MiB`. Chỉ tính theo công thức ở mục 2, tìm `Q` nguyên không âm lớn nhất. Hàng đợi chứa lô có kích thước đã bị chặn; chọn giá trị `maxsize` tương ứng cho `queue.Queue`, giải thích điều gì xảy ra khi đầy và nêu hai điều kiện cần kiểm chứng trước khi xem mô hình là phù hợp. Các số này là giả định để tính tay, không phải số đo Python.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Các khối là `b"ABC\n"` và `b"D\n"`, sau đó lượt đọc trả `b""` để dừng. Tổng là 6 byte, đầu ra vẫn là `b"ABC\nD\n"` vì sao chép nối đúng thứ tự byte. Hai khối tình cờ trùng ranh giới dòng trong dữ kiện này, nhưng `read(4)` chỉ quan tâm số byte; ví dụ 9 byte ở mục 3 cho thấy khối có thể cắt giữa dòng.
2. Hai lô lần lượt có ID `[1, 2]` với 38 byte và `[3]` với 19 byte. Giới hạn byte đóng lô đầu vì thêm dòng thứ ba sẽ thành 57 byte, dù chưa vượt cận ba phần tử. Số đếm là `rows_written=3`, `total_units=6`; lô cuối phải được phát tại EOF để không mất ID 3. CSV hoàn chỉnh là:

   ```csv
   id,units
   1,4
   2,0
   3,2
   ```

3. Dòng thứ hai hợp lệ về cú pháp JSON và chưa vượt cận 32 byte, nhưng `type(True) is not int`, nên bộ đọc báo `ValueError("Dòng 2: units không hợp lệ")`. Bản ghi `(1, 2)` đã vào danh sách lô nhưng lô chưa được phát: generator gặp lỗi khi yêu cầu bản ghi thứ hai. Vì thế CSV mới có `id,units` và LF, chưa có dòng dữ liệu nào; không tự phát lô còn dở khi lỗi. Nghiệm thu phải yêu cầu tác vụ kết thúc thành công và đủ số dòng mong đợi trước khi công bố tệp, còn đường lỗi chỉ đóng/dọn tệp đang tạo và báo thất bại.
4. Phần cố định kể cả dự phòng là `12 + 1 + 1 + 2 + 4 = 20 MiB`; phần lô là `(2 + Q + 1) × 2 MiB`. Bất đẳng thức `20 + 6 + 2Q ≤ 32` cho `Q ≤ 3`, nên chọn `Q=3` và `queue.Queue(maxsize=3)`, không phải `0`. Khi hàng đợi đầy, `put()` mặc định chờ để producer không tiếp tục đẩy lô vô hạn. Cần kiểm chứng ít nhất: `L` có bao gồm mọi đối tượng sau biến đổi và bản sao không; `A`, `W`, `S` có bao quát lấy trước, giữ kết quả, cache và mọi công việc đang sống không. Đây vẫn là ước lượng, không bảo đảm RSS thực tế không vượt 32 MiB.

</details>

## Câu hỏi tự kiểm tra

1. `read(10)` ở chế độ văn bản có bảo đảm chỉ trả tối đa 10 byte UTF-8 không? Vì sao?
2. Vì sao thay `json.loads(file.read())` bằng `json.load(file)` chưa làm cho một mảng JSON được xử lý từng bản ghi với bộ nhớ cố định?
3. Vì sao biết tổng byte JSON của một lô chưa đủ để kết luận bộ nhớ RAM của lô?
4. Nếu phía ghi mất nhiều thời gian hơn nhưng pipeline chỉ kéo lô tiếp theo sau khi ghi xong, điều gì xảy ra với phía đọc? Điểm nào sẽ phá vỡ đặc tính đó?
5. Hàm generator có kiểm tra `max_items > 0` ở đầu thân hàm thì lỗi cấu hình xuất hiện lúc gọi hàm hay lúc lấy phần tử? Nếu muốn báo lỗi ngay cần đổi cấu trúc thế nào?
6. Vì sao `with` và commit từng lô không bảo đảm mọi đầu ra được hoàn tác nếu lô cuối thất bại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Ở chế độ văn bản, cận là số ký tự trả về; một ký tự UTF-8 có thể cần nhiều byte. Khi hợp đồng quy định cận byte biểu diễn, phải kiểm tra ở lớp nhị phân phù hợp trước khi giải mã.
2. `json.load()` vẫn phân tích và trả đối tượng của toàn tài liệu. Mảng cùng các phần tử vẫn được tạo trong bộ nhớ; cần định dạng hoặc parser có khả năng nhận diện từng bản ghi và các giới hạn tương ứng, không chỉ thay tên hàm.
3. Byte JSON là kích thước biểu diễn; đối tượng Python còn có chi phí danh sách, tuple, số, tham chiếu và bản sao trung gian. Lô sau biến đổi cũng có thể nở thêm nên phải lập ngân sách theo các đối tượng thực sự còn sống.
4. Phía đọc bị chậm lại do chưa được yêu cầu dữ liệu mới, tạo áp lực ngược. Việc giữ danh sách mọi lô, lấy trước không giới hạn hoặc đưa mọi công việc vào hàng đợi không cận sẽ tách tốc độ đọc khỏi khả năng tiêu thụ và phá vỡ bảo đảm này.
5. Lỗi xuất hiện khi bắt đầu tiêu thụ generator, vì gọi hàm chỉ tạo đối tượng generator. Muốn kiểm tra ngay, dùng hàm thường kiểm tra cấu hình rồi trả một generator nội bộ thực hiện việc lặp.
6. `with` quản lý đóng tài nguyên, không tự xóa các byte đã ghi hoặc đảo ngược giao dịch. Các lô đã commit là các giao dịch đã hoàn tất; cần chính sách transaction, tệp đang tạo và công bố kết quả riêng tùy yêu cầu nhất quán.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đơn vị của từng cận: byte biểu diễn, số ký tự, bản ghi, phần tử hàng đợi hay bộ nhớ đối tượng.
- [ ] Đặt cận độ dài bản ghi trước giải mã/phân tích và xác định LF có nằm trong cận hay không.
- [ ] Kiểm tra cấu trúc, kiểu và miền giá trị trước khi đưa dữ liệu vào lô; không chấp nhận `bool` khi hợp đồng chỉ cho số nguyên.
- [ ] Giới hạn đồng thời số lượng và tổng byte mỗi lô; xác định lỗi khi một bản ghi tự nó không vừa lô.
- [ ] Đối chiếu nguồn rỗng và lô cuối chưa đầy; không phát lô rỗng hoặc làm mất bản ghi cuối.
- [ ] Không còn `list()` toàn nguồn, lịch sử mọi lô, cache hoặc danh sách lỗi tăng không giới hạn trên đường xử lý.
- [ ] Nếu có đồng thời, tính cả worker, hàng đợi có cận dương, lấy trước và bản ghi đang xét; quy định cách dừng khi phía ghi lỗi.
- [ ] Vòng đời tài nguyên bao trùm việc tiêu thụ iterator; có chính sách đóng/dọn khi lỗi hoặc dừng sớm.
- [ ] Không báo thành công hay công bố tệp dở dang; checkpoint chỉ được xác nhận sau khi phần dữ liệu tương ứng đã lưu thành công.
- [ ] Đối chiếu chính xác các kết quả nhỏ và trường hợp biên; phân biệt ước lượng thiết kế, bộ nhớ Python được theo dõi và RSS, không đưa số đo chưa thực hiện.

## 9. Tóm lược thiết kế

Một pipeline có bộ nhớ kiểm soát được cần nhiều hơn `yield` hoặc một tham số `batch_size`:

1. Chọn đúng đơn vị: byte, ký tự, bản ghi và lô không thể thay thế cho nhau.
2. Chặn kích thước trước thao tác tạo đối tượng lớn; kiểm soát cả phần biến đổi và nơi ghi.
3. Giới hạn đồng thời số bản ghi và byte mỗi lô, đồng thời xử lý lô cuối cùng.
4. Đếm mọi phần dữ liệu đang sống, kể cả bản ghi lấy trước, hàng đợi, worker và cache.
5. Chỉ kéo thêm dữ liệu khi phía sau có khả năng nhận; quy định rõ dừng, hủy và thử lại.
6. Tách kết quả hoàn tất khỏi kết quả dở dang; tự đối chiếu tính đúng bằng dữ liệu nhỏ trước khi đánh giá hiệu năng.

Câu hỏi quyết định không phải “đoạn mã này có dùng generator không?”, mà là: **ở thời điểm giữ nhiều dữ liệu nhất, những đối tượng nào còn sống, ai đang giữ chúng và giới hạn nào chặn từng phần?**

## Tài liệu tham khảo

- [Python 3.11: I/O và `IOBase.readline`](https://docs.python.org/3.11/library/io.html#io.IOBase.readline): Tra cứu khác biệt giữa luồng nhị phân/văn bản và giới hạn dữ liệu trả về khi đọc dòng.
- [Python 3.11: `json`](https://docs.python.org/3.11/library/json.html): Tra cứu hành vi nạp toàn tài liệu JSON, kiểu dữ liệu giải mã và lưu ý về việc JSON không phải giao thức có phân khung bản ghi.
- [Python 3.11: `csv`](https://docs.python.org/3.11/library/csv.html): Tra cứu đọc/ghi CSV, `newline=""` và giới hạn kích thước trường; dùng để phân biệt dòng vật lý với bản ghi CSV.
- [Python 3.11: `queue.Queue`](https://docs.python.org/3.11/library/queue.html#queue.Queue): Tra cứu `maxsize`, hành vi chờ của `put()` và cách giới hạn số phần tử chờ giữa các thread.
- [Python 3.11: `tracemalloc`](https://docs.python.org/3.11/library/tracemalloc.html): Tra cứu phạm vi theo dõi cấp phát Python và ý nghĩa bộ nhớ hiện tại, bộ nhớ đỉnh khi đánh giá ứng dụng.
