# Đọc ghi dữ liệu lớn theo luồng và kiểm soát bộ nhớ

> **Trọng tâm bài học:** Thiết kế đường đọc, phân tích và ghi dữ liệu lớn theo luồng, đồng thời kiểm chứng bộ nhớ và hành vi khi có lỗi.
> **Nguyên tắc cốt lõi:** Mọi bản ghi, lô, hàng đợi và trạng thái tích lũy đều cần giới hạn phù hợp; một generator đơn lẻ không bảo đảm toàn bộ ứng dụng dùng bộ nhớ hữu hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn cách đọc theo khối byte, dòng văn bản hoặc bản ghi có cấu trúc.
- Viết chuỗi xử lý không vô tình gom toàn bộ dữ liệu vào bộ nhớ.
- Đặt giới hạn cho bản ghi, dữ liệu sau giải nén, lô xử lý và hàng đợi.
- Ghi kết quả tăng dần, dọn tệp tạm khi có lỗi và chỉ công bố tệp hoàn chỉnh.
- Phân biệt bộ nhớ do Python cấp phát với bộ nhớ của toàn tiến trình.
- Kiểm tra khả năng mở rộng bằng dữ liệu lớn và những trường hợp đầu vào bất thường.

## Bối cảnh và phạm vi

Một công cụ dòng lệnh xử lý tệp xuất từ cơ sở dữ liệu có thể chạy tốt với 10 MB dữ liệu nhưng bị hệ điều hành dừng khi tệp tăng lên vài chục GB. Nguyên nhân thường không nằm ở câu lệnh mở tệp, mà ở việc chương trình giữ đồng thời quá nhiều dữ liệu: toàn bộ nội dung thô, danh sách các dòng, các đối tượng đã phân tích và kết quả chờ ghi.

Trong phát triển ứng dụng Python, đọc ghi theo luồng giúp công cụ dòng lệnh, tác vụ nền và dịch vụ web xử lý dữ liệu lớn bằng ngân sách bộ nhớ có thể dự tính. Tuy nhiên, chỉ thay `read()` bằng một generator chưa đủ. Mọi khâu từ nguồn dữ liệu đến nơi nhận phải giới hạn lượng dữ liệu đang giữ.

Bài học sử dụng thư viện chuẩn và cú pháp Python 3.11 trở lên. Các ví dụ tập trung vào tệp cục bộ, nhưng mô hình kiểm soát bộ đệm, kích thước bản ghi và tốc độ xử lý cũng áp dụng cho kết nối cơ sở dữ liệu và luồng HTTP.

Không phải tác vụ nào cũng có thể xử lý một lượt với bộ nhớ nhỏ. Sắp xếp toàn bộ dữ liệu, loại trùng chính xác trên tập khóa không giới hạn hay nối hai tập dữ liệu lớn có thể cần thuật toán dùng đĩa, cơ sở dữ liệu hoặc hệ thống xử lý chuyên dụng.

## 1. Hiểu bộ nhớ đang nằm ở đâu

### Đọc toàn bộ và đọc theo luồng

Đoạn mã sau có thể giữ nhiều bản biểu diễn của cùng một dữ liệu:

```python
from pathlib import Path

text = Path("events.ndjson").read_text(encoding="utf-8")
lines = text.splitlines()
selected = [line for line in lines if '"paid"' in line]
```

`text` là một chuỗi lớn; `splitlines()` tạo một danh sách và các chuỗi dòng; `selected` tiếp tục giữ tham chiếu tới các dòng được chọn. Ngoài bộ nhớ này còn có phần quản lý đối tượng và những dữ liệu khác của ứng dụng. Kiểm tra chuỗi con như trên cũng không thay thế được việc phân tích JSON và kiểm tra trường dữ liệu.

Mô hình theo luồng xử lý từng phần rồi giải phóng tham chiếu không còn cần thiết:

```mermaid
flowchart TD
    A["Mở nguồn thường hoặc gzip"] --> B["Đọc tối đa giới hạn dòng cộng một byte"]
    B --> C{"Hết dữ liệu?"}
    C -->|Có| I["Đóng nguồn và tệp tạm"]
    I --> J["Thay thế tệp đích hoàn chỉnh"]
    C -->|Không| D{"Dòng và tổng byte hợp lệ?"}
    D -->|Không| X["Báo lỗi, dọn tệp tạm, giữ đích cũ"]
    D -->|Có| E["Bỏ dòng trắng hoặc phân tích UTF-8 và JSON"]
    E -->|Dòng trắng| B
    E -->|Lỗi phân tích| X
    E -->|Object hợp lệ| F["Kiểm tra trường và chọn đơn paid"]
    F -->|Sai lược đồ| X
    F -->|Đơn cancelled| B
    F -->|Đơn paid| G{"Thêm payload có vượt hạn mức đầu ra?"}
    G -->|Có| X
    G -->|Không| H["Ghi payload vào tệp tạm rồi đọc tiếp"]
    H --> B
```

Sơ đồ mô tả công cụ hoàn chỉnh ở mục 6: chỉ nhánh hết nguồn thành công mới công bố đích. Các lỗi I/O ở bước mở, đọc, ghi hoặc thay thế cũng đi theo đường thất bại và dọn dẹp; sơ đồ tập trung thể hiện các nhánh kiểm tra dữ liệu.

Để dự tính bộ nhớ đỉnh, có thể dùng mô hình gần đúng:

```text
bộ nhớ đỉnh ≈ nền ứng dụng
             + bộ đệm đọc/ghi
             + các bản biểu diễn của bản ghi lớn nhất đang xử lý
             + dữ liệu của lô hiện tại
             + dữ liệu chờ trong hàng đợi
             + trạng thái phải giữ giữa các bản ghi
```

Một dòng 1 MiB không có nghĩa chương trình chỉ cần thêm 1 MiB RAM. Dòng byte, chuỗi Unicode, cây đối tượng JSON và dữ liệu mã hóa lại có thể cùng tồn tại trong một khoảng thời gian. Hệ số tăng phụ thuộc nội dung và cách biểu diễn, nên cần đo thay vì áp dụng một hệ số cố định.

Nếu mỗi bản ghi có kích thước bị chặn, số bản ghi đang xử lý và trạng thái tích lũy đều bị chặn, bộ nhớ làm việc không tăng tuyến tính theo kích thước toàn bộ tệp. Các bộ đếm số nguyên vẫn có thể tăng kích thước biểu diễn rất chậm theo giá trị; điều cần tránh là giữ dữ liệu của mọi bản ghi đã đi qua.

### Luồng có nhiều đơn vị khác nhau

| Đơn vị đọc | Phù hợp với | Điều phải kiểm soát |
|---|---|---|
| Khối byte | Sao chép, băm, truyền tệp nhị phân | Kích thước khối và lượng dữ liệu chờ ghi |
| Dòng văn bản | Nhật ký, NDJSON, dữ liệu một bản ghi mỗi dòng | Dòng dài nhất, mã hóa, quy ước xuống dòng |
| Bản ghi CSV | Bảng văn bản có dấu phân cách và trích dẫn | Trường lớn, số cột, bản ghi trải nhiều dòng |
| Lô bản ghi | Ghi cơ sở dữ liệu, gọi API theo lô | Số lượng lẫn kích thước thực tế của một lô |

Kích thước tệp trên đĩa không đủ để suy ra bộ nhớ cần dùng. Một tệp nén nhỏ có thể giải nén thành dữ liệu rất lớn.

## 2. Đọc nhị phân theo khối có giới hạn

Khi nội dung không cần diễn giải thành văn bản, hãy dùng chế độ nhị phân. Ví dụ tính SHA-256 của tệp mà không nạp toàn bộ tệp:

```python
import hashlib
from pathlib import Path


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    if chunk_size <= 0:
        raise ValueError("chunk_size phải dương")

    digest = hashlib.sha256()
    with path.open("rb") as source:
        while True:
            chunk = source.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()
```

Mỗi lần `read(chunk_size)` yêu cầu tối đa số byte đó. Vòng lặp kiểm tra dữ liệu rỗng để nhận biết hết tệp; không giả định một lần đọc ngắn hơn yêu cầu luôn là kết thúc, nhất là khi chuyển sang các loại luồng khác.

Với sao chép tệp, có thể đọc một khối rồi ghi ngay khối đó. Không thêm các khối vào danh sách để `b"".join(chunks)` ở cuối. Nếu dùng `shutil.copyfileobj`, hãy truyền một kích thước dương khi muốn giới hạn khối đọc; không dùng giá trị âm để yêu cầu sao chép không theo khối.

Kích thước khối là một tham số đánh đổi:

- Quá nhỏ: số lần gọi hàm và thao tác I/O tăng.
- Quá lớn: mỗi tác vụ giữ nhiều RAM hơn, đặc biệt khi chạy nhiều tác vụ cùng lúc.
- Tăng khối không đảm bảo tăng tốc nếu ổ đĩa, CPU nén hoặc nơi nhận đã là nút thắt.

Một giá trị ban đầu như 1 MiB chỉ là điểm để đo thử, không phải cấu hình đúng cho mọi hệ thống. Đệm của `open()` và bộ đệm của hệ điều hành vẫn tồn tại ngoài biến `chunk`.

## 3. Đọc văn bản theo dòng và giới hạn kích thước dòng

### Vòng lặp trên đối tượng tệp

Với nhật ký có độ dài dòng được kiểm soát, cách đọc thông thường là:

```python
from pathlib import Path

with Path("application.log").open("r", encoding="utf-8") as source:
    for line_number, line in enumerate(source, start=1):
        if "ERROR" in line:
            print(line_number, line.rstrip("\r\n"))
```

Vòng lặp không tạo danh sách tất cả các dòng. Tuy nhiên, một dòng đơn lẻ vẫn có thể dài hàng trăm MB nếu đầu vào không có ký tự xuống dòng. Vì thế, “đọc từng dòng” chưa phải bảo đảm an toàn cho dữ liệu không tin cậy.

Hãy chỉ định mã hóa rõ ràng. Mặc định theo môi trường có thể làm cùng một tệp chạy được trên máy này nhưng lỗi trên máy khác. Tránh `errors="ignore"` khi dữ liệu phải chính xác: nó có thể âm thầm xóa byte và thay đổi khóa, tên hoặc nội dung nghiệp vụ.

### Giới hạn theo byte trước khi giải mã

Nếu giao thức quy định một bản ghi UTF-8 trên mỗi dòng, có thể giới hạn dòng ở tầng nhị phân:

```python
from collections.abc import Iterator
from typing import BinaryIO


def iter_utf8_lines(
    source: BinaryIO, max_line_bytes: int
) -> Iterator[tuple[int, str]]:
    if max_line_bytes <= 0:
        raise ValueError("max_line_bytes phải dương")

    line_number = 0
    while True:
        raw = source.readline(max_line_bytes + 1)
        if not raw:
            return

        line_number += 1
        if len(raw) > max_line_bytes:
            raise ValueError(f"Dòng {line_number} vượt giới hạn byte")

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Dòng {line_number} không phải UTF-8 hợp lệ") from exc

        yield line_number, text
```

Trong hợp đồng này, giới hạn bao gồm byte kết thúc dòng nếu có. Đọc thêm một byte giúp phân biệt dòng vừa chạm giới hạn với dòng vượt giới hạn. Nếu một dòng quá dài, hàm dừng cả tác vụ; nó không coi phần còn lại của dòng đó là bản ghi mới.

Ở chế độ văn bản, tham số kích thước của `read()` hoặc `readline()` tính theo ký tự, không phải byte. Khi hạn mức gắn với dung lượng truyền hoặc dung lượng sau giải nén, kiểm soát byte trước khi giải mã sẽ rõ nghĩa hơn.

Không giải mã độc lập từng khối nhị phân tùy ý bằng `chunk.decode("utf-8")`. Một ký tự nhiều byte có thể bị cắt giữa hai khối. Với văn bản tổng quát, dùng lớp tệp văn bản hoặc bộ giải mã tăng dần; với định dạng từng dòng UTF-8, ranh giới dòng như trên giúp giữ nguyên một bản ghi trước khi giải mã.

## 4. Chọn cách phân tích phù hợp định dạng

### CSV: đọc bản ghi, không tự tách dòng và dấu phẩy

```python
import csv
from pathlib import Path


def export_paid(source_path: Path, target_path: Path) -> int:
    written = 0
    with source_path.open("r", encoding="utf-8", newline="") as source:
        with target_path.open("w", encoding="utf-8", newline="") as target:
            reader = csv.DictReader(source)
            required = {"order_id", "status"}
            if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                raise ValueError("CSV thiếu cột order_id hoặc status")

            writer = csv.DictWriter(target, fieldnames=["order_id", "status"])
            writer.writeheader()
            for row in reader:
                if row.get("status") == "paid":
                    writer.writerow({"order_id": row["order_id"], "status": "paid"})
                    written += 1
    return written
```

Ví dụ minh họa luồng đọc và ghi, chưa phải hàm xuất bản tệp chịu lỗi hoàn chỉnh. Đường dẫn đầu vào và đầu ra phải khác nhau; lỗi giữa chừng có thể để lại tệp đích mới ghi một phần. Phần sau sẽ dùng tệp tạm để tránh công bố kết quả dở dang.

`newline=""` để mô-đun `csv` xử lý xuống dòng theo quy tắc của định dạng. Không dùng `line.split(",")`: trường CSV có thể chứa dấu phẩy, dấu nháy và cả xuống dòng. Một bản ghi CSV có thể trải qua nhiều dòng vật lý, nên giới hạn từng dòng vật lý không đồng nghĩa giới hạn bản ghi CSV.

Với đầu vào cần kiểm soát chặt:

- Đặt `csv.field_size_limit(1024 * 1024)` hoặc mức khác theo hợp đồng dữ liệu để giới hạn kích thước trường. Đây là thiết lập cấp mô-đun trong tiến trình, không phải cấu hình riêng của một `reader`; giá trị áp dụng cho kích thước trường văn bản, không phải hạn mức tổng byte của bản ghi.
- Kiểm tra số cột, tiêu đề trùng, cột thiếu và cột thừa. `DictReader` không tự thay bạn xác thực toàn bộ lược đồ.
- Hạn mức cho mỗi trường chưa chặn được một hàng có quá nhiều trường. Nếu phải tiếp nhận CSV đối kháng và cần trần bộ nhớ cứng, cần thêm lớp tiếp nhận có giới hạn, bộ phân tích phù hợp hoặc tiến trình được giới hạn tài nguyên.

### JSON và NDJSON có đặc tính khác nhau

```python
import json

with open("orders.json", encoding="utf-8") as source:
    orders = json.load(source)
```

Đối tượng tệp không làm `json.load()` trở thành bộ duyệt từng phần tử của một mảng JSON lớn. Kết quả vẫn là một cây đối tượng hoàn chỉnh trong bộ nhớ.

Nếu kiểm soát được định dạng trao đổi, NDJSON thường dễ xử lý theo luồng hơn:

```json
{"order_id":"A001","status":"paid","amount_cents":12000}
{"order_id":"A002","status":"cancelled","amount_cents":8000}
{"order_id":"A003","status":"paid","amount_cents":5000}
```

Mỗi dòng chứa một giá trị JSON độc lập; trong bài này, mỗi giá trị phải là một object. Dữ liệu không được in JSON nhiều dòng cho một bản ghi. Ký tự xuống dòng bên trong chuỗi JSON phải được biểu diễn bằng escape theo quy tắc JSON.

Khi bắt buộc xử lý một mảng JSON khổng lồ, hãy chọn bộ phân tích JSON tăng dần có tài liệu và giới hạn phù hợp. Không tự chia ở dấu `},` hoặc đếm dấu ngoặc bằng thao tác chuỗi đơn giản, vì chuỗi và cấu trúc lồng nhau làm cách đó sai.

### Tệp nén: giới hạn cả dữ liệu sau giải nén

```python
import gzip

with gzip.open("events.ndjson.gz", "rb") as source:
    for line_number, text in iter_utf8_lines(source, max_line_bytes=1024 * 1024):
        # Phân tích và xử lý ngay, không giữ lại mọi dòng.
        pass
```

`gzip.open()` cho phép đọc tăng dần, nhưng cần thêm hạn mức tổng số byte sau giải nén. Nếu chỉ giới hạn dung lượng `.gz`, một đầu vào nén rất tốt vẫn có thể chiếm nhiều đĩa, CPU và thời gian khi được giải nén. Giới hạn tổng byte cũng không thay thế thời hạn xử lý hoặc giới hạn tài nguyên ở tầng triển khai.

Không dùng `gzip.decompress(source.read())` cho dữ liệu lớn: cách này có thể giữ đồng thời toàn bộ dữ liệu nén và toàn bộ dữ liệu giải nén.

## 5. Generator không tự bảo đảm bộ nhớ hữu hạn

Một generator giúp trì hoãn việc tạo giá trị, nhưng nơi tiêu thụ có thể gom tất cả trở lại:

```python
rows = (transform(row) for row in source)
all_rows = list(rows)              # Gom toàn bộ kết quả.
ordered = sorted(source)           # Cần chứa dữ liệu để sắp xếp trong bộ nhớ.
unique_ids = {row["id"] for row in source}  # Tăng theo số khóa khác nhau.
```

Những chỗ dễ làm mất đặc tính theo luồng còn gồm:

- Gọi `read()`, `readlines()` hoặc chuyển iterator thành `tuple`.
- Nối chuỗi hay byte lặp lại để xây dựng một kết quả cuối cùng rất lớn.
- Đưa mọi bản ghi thành một task hoặc một `Future` cùng lúc.
- Dùng cache không giới hạn hoặc ghi toàn bộ nội dung đầu vào vào bộ đệm log.
- Dùng `itertools.tee()` với hai nhánh có tốc độ tiêu thụ chênh lệch lớn; dữ liệu phải chờ nhánh chậm có thể tích lại.
- Tích lũy theo khóa có độ đa dạng không giới hạn, dù bản thân vòng đọc chỉ xử lý từng dòng.

Nếu cần sắp xếp lớn, có thể sắp xếp từng phần vừa RAM, ghi thành các tệp đã sắp xếp rồi trộn theo luồng. Nếu cần đếm hoặc loại trùng theo khóa rất lớn, cân nhắc SQLite hay cơ sở dữ liệu phù hợp thay cho một `dict` hoặc `set` không giới hạn.

## 6. Ví dụ hoàn chỉnh: CLI lọc đơn hàng NDJSON lớn

### Hợp đồng dữ liệu và hành vi

Nhóm vận hành cần lọc bản xuất đơn hàng hằng ngày mà không nạp cả tệp vào RAM. Xây dựng công cụ đọc tệp NDJSON thường hoặc gzip, chọn đơn đã thanh toán và xuất một tệp NDJSON thường. Công cụ không giữ danh sách đơn hàng. Ca chạy nhỏ dùng ba đơn `A001`, `A002`, `A003` đã nêu ở mục 4, với hai đơn paid trị giá `12000` và `5000`, một đơn cancelled trị giá `8000`; ca lớn giữ nguyên hợp đồng nhưng tăng số lượng bản ghi.

Dữ liệu đầu vào tuân theo các quy tắc:

- UTF-8 không BOM; một object JSON trên mỗi dòng. Dòng trắng được bỏ qua.
- `order_id` là chuỗi không rỗng, tối đa 128 ký tự.
- `status` là `paid` hoặc `cancelled`.
- `amount_cents` là số nguyên từ 0 đến `1_000_000_000_000`, tính bằng đơn vị tiền nhỏ nhất của hệ thống ví dụ, không phải số thực.
- Các trường khác được phép xuất hiện nhưng không được đưa ra đầu ra.
- Dòng cuối không bắt buộc có ký tự xuống dòng.

Các giá trị giới hạn trong mã là cấu hình minh họa, cần điều chỉnh theo dữ liệu và ngân sách thực tế. Đuôi `.gz` chỉ được dùng để chọn cách mở tệp; nó không chứng minh nội dung gzip hợp lệ.

Nếu gặp bản ghi sai, vượt hạn mức hoặc lỗi I/O, công cụ thất bại toàn bộ. Không bỏ qua lỗi âm thầm. Nếu tệp đích đã tồn tại, công cụ chỉ thay thế nó sau khi xử lý thành công toàn bộ đầu vào. Đầu vào cần được giữ ổn định trong khi chạy; đọc theo luồng không tự tạo ảnh chụp nhất quán của một tệp đang bị tiến trình khác sửa.

### Mã hoàn chỉnh

Lưu mã sau thành `filter_orders.py` trong dự án thực hành:

```python
import argparse
import gzip
import json
import os
import sys
import tempfile
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO


KIB = 1024
MIB = 1024 * KIB


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Giá trị phải là số nguyên dương")
    return number


def open_source(path: Path) -> BinaryIO:
    if path.suffix.lower() == ".gz":
        return gzip.open(path, "rb")
    return path.open("rb")


def iter_records(
    source: BinaryIO,
    *,
    max_line_bytes: int,
    max_input_bytes: int,
) -> Iterator[tuple[int, dict]]:
    if max_line_bytes <= 0 or max_input_bytes <= 0:
        raise ValueError("Các giới hạn đầu vào phải dương")

    total_bytes = 0
    line_number = 0
    while True:
        raw = source.readline(max_line_bytes + 1)
        if not raw:
            return

        line_number += 1
        if len(raw) > max_line_bytes:
            raise ValueError(f"Dòng {line_number}: vượt giới hạn kích thước dòng")

        total_bytes += len(raw)
        if total_bytes > max_input_bytes:
            raise ValueError("Vượt giới hạn tổng byte đầu vào sau giải nén")
        if not raw.strip():
            continue

        try:
            text = raw.decode("utf-8")
            record = json.loads(text)
        except (ValueError, RecursionError) as exc:
            raise ValueError(
                f"Dòng {line_number}: UTF-8 hoặc JSON không hợp lệ/không được hỗ trợ"
            ) from exc

        if not isinstance(record, dict):
            raise ValueError(f"Dòng {line_number}: bản ghi phải là object")
        yield line_number, record


def select_paid(record: dict, line_number: int) -> dict | None:
    order_id = record.get("order_id")
    status = record.get("status")
    amount = record.get("amount_cents")

    if not isinstance(order_id, str) or not 1 <= len(order_id) <= 128:
        raise ValueError(f"Dòng {line_number}: order_id không hợp lệ")
    if not isinstance(status, str) or status not in ("paid", "cancelled"):
        raise ValueError(f"Dòng {line_number}: status không hợp lệ")
    # bool là lớp con của int; dùng type để không nhận true/false làm số tiền.
    if type(amount) is not int or not 0 <= amount <= 1_000_000_000_000:
        raise ValueError(f"Dòng {line_number}: amount_cents không hợp lệ")

    if status == "cancelled":
        return None
    return {"order_id": order_id, "amount_cents": amount}


def convert(
    source_path: Path,
    target_path: Path,
    *,
    max_line_bytes: int,
    max_input_bytes: int,
    max_output_bytes: int,
) -> tuple[int, int, int]:
    if max_output_bytes <= 0:
        raise ValueError("Giới hạn đầu ra phải dương")
    if source_path.resolve() == target_path.resolve():
        raise ValueError("Đầu vào và đầu ra phải khác đường dẫn")

    records_read = 0
    records_written = 0
    output_bytes = 0
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=target_path.parent,
            prefix=f".{target_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as target:
            temporary_path = Path(target.name)
            with open_source(source_path) as source:
                for line_number, record in iter_records(
                    source,
                    max_line_bytes=max_line_bytes,
                    max_input_bytes=max_input_bytes,
                ):
                    records_read += 1
                    selected = select_paid(record, line_number)
                    if selected is None:
                        continue

                    payload = (
                        json.dumps(
                            selected,
                            ensure_ascii=False,
                            allow_nan=False,
                            separators=(",", ":"),
                        )
                        + "\n"
                    ).encode("utf-8")
                    if output_bytes + len(payload) > max_output_bytes:
                        raise ValueError("Vượt giới hạn tổng byte đầu ra")
                    target.write(payload)
                    output_bytes += len(payload)
                    records_written += 1

        # Cả nguồn và tệp tạm đều đã đóng trước khi công bố kết quả.
        os.replace(temporary_path, target_path)
        temporary_path = None
        return records_read, records_written, output_bytes
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lọc đơn paid theo luồng")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--max-line-kib", type=positive_int, default=1024)
    parser.add_argument("--max-input-mib", type=positive_int, default=8192)
    parser.add_argument("--max-output-mib", type=positive_int, default=8192)
    args = parser.parse_args()

    try:
        read_count, written_count, byte_count = convert(
            args.source,
            args.target,
            max_line_bytes=args.max_line_kib * KIB,
            max_input_bytes=args.max_input_mib * MIB,
            max_output_bytes=args.max_output_mib * MIB,
        )
    except (OSError, EOFError, ValueError, zlib.error) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1

    print(
        f"Đã đọc {read_count} bản ghi; ghi {written_count} bản ghi; "
        f"đầu ra {byte_count} byte",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy công cụ với dữ liệu NDJSON ở phần trên:

```bash
python filter_orders.py orders.ndjson paid.ndjson
python filter_orders.py orders.ndjson.gz paid.ndjson --max-line-kib 256
```

Nội dung `paid.ndjson` mong đợi:

```json
{"order_id":"A001","amount_cents":12000}
{"order_id":"A003","amount_cents":5000}
```

Thông báo tổng kết nằm ở `stderr`, còn dữ liệu đầu ra nằm trong tệp đích. Hai dòng trắng trong nguồn, nếu có, không làm tăng bộ đếm bản ghi nhưng vẫn được tính vào tổng byte đầu vào. Các bản ghi trùng `order_id` được giữ độc lập; bài toán này không yêu cầu loại trùng.

### Vì sao chương trình không gom dữ liệu theo kích thước tệp?

Mỗi vòng lặp giữ dòng byte, văn bản JSON, đối tượng hiện tại và một payload đầu ra nhỏ. Bản ghi cũ không được thêm vào danh sách, cache hay từ điển toàn cục. Bộ đếm chỉ ghi nhận số lượng; không lưu lại lịch sử từng bản ghi.

Các giới hạn có vai trò khác nhau:

| Giới hạn | Bảo vệ điều gì | Không thay thế điều gì |
|---|---|---|
| Byte mỗi dòng | Ngăn một bản ghi đơn tăng tùy ý | Đo bộ nhớ thực tế của cây JSON |
| Tổng byte sau giải nén | Chặn khối lượng dữ liệu xử lý ngoài hợp đồng | Thời hạn chạy và hạn mức CPU |
| Tổng byte đầu ra | Hạn chế dung lượng kết quả | Dung lượng đĩa dùng bởi nguồn, tệp cũ và tệp tạm cùng lúc |
| Kiểm tra trường | Ngăn dữ liệu nghiệp vụ sai lọt vào kết quả | Các quy tắc JSON nghiêm ngặt bổ sung nếu hệ thống yêu cầu |

Bộ phân tích `json` chuẩn có những hành vi cần thống nhất với bên gửi, chẳng hạn xử lý khóa lặp hoặc các hằng số số đặc biệt. Ví dụ này chỉ xác thực các trường được dùng và không phải cổng kiểm định mọi biến thể JSON không tin cậy. Nếu hệ thống bắt buộc từ chối khóa trùng hay mọi giá trị không hữu hạn ở cả các trường bỏ qua, cần bổ sung chính sách phân tích tương ứng.

Hạn mức byte được kiểm tra sau mỗi lần đọc có kích thước bị chặn. Vì vậy có thể đã đọc thêm tối đa một dòng giới hạn trước khi phát hiện tổng đầu vào vượt trần. Bộ giải nén và bộ đệm I/O cũng có bộ nhớ nội bộ. Đây là một thiết kế có lượng dữ liệu làm việc được kiểm soát, không phải cam kết RSS bằng chính xác giá trị `--max-line-kib`.

### Công bố kết quả và phục hồi lỗi

Tệp tạm được tạo trong cùng thư mục với đích để tránh phải đổi tên qua hai hệ thống tệp khác nhau. `os.replace()` là bước thay tên cuối cùng; trên hệ thống tệp hỗ trợ ngữ nghĩa thay tên nguyên tử, người mở đường dẫn đích sẽ thấy bản cũ hoặc bản mới hoàn chỉnh thay vì bản đang ghi.

Một số giới hạn cần hiểu rõ:

- Thư mục đích phải tồn tại và có quyền ghi. Có thể không đủ quyền thay thế đích dù tạo tệp tạm thành công.
- Ghi ra tệp tạm cần dung lượng đĩa bổ sung. Khi thay một tệp cũ, cần dự tính cả nguồn, đích cũ và tệp tạm.
- Thay tên nguyên tử không đồng nghĩa bền vững trước mất điện. Yêu cầu độ bền cần thiết kế thêm việc đồng bộ dữ liệu và metadata theo hệ điều hành, hệ thống tệp và mức bảo đảm mong muốn.
- `finally` dọn tệp tạm khi chương trình thoát theo đường có thực thi dọn dẹp. Tiến trình bị cưỡng bức dừng hoặc máy mất điện có thể để lại tệp tạm cần cơ chế thu dọn sau đó.
- Nếu nhiều tiến trình cùng ghi một đích, kết quả thay thế sau có thể thắng. Tính nguyên tử không phải cơ chế khóa hay kiểm soát phiên bản.
- So sánh `resolve()` chỉ là kiểm tra tiện dụng, không phải hàng rào an toàn trước việc đường dẫn bị thay đổi đồng thời. Chương trình thực hành giả định thư mục làm việc được tin cậy và đích không phải bí danh hard link của nguồn.

Với dữ liệu nhạy cảm hoặc hệ thống có nhiều người dùng, cần xem xét thêm quyền tệp tạm, quyền của tệp thay thế, chính sách giữ tệp và việc không đưa nội dung bản ghi lỗi vào log. Ví dụ chỉ báo số dòng và loại lỗi.

### Ba quyết định thiết kế và một nhánh ngoại lệ cụ thể

1. **Giới hạn byte trước khi giải mã:** `readline(max_line_bytes + 1)` phát hiện dòng quá dài trước khi dựng cây JSON. Cách này chặn kích thước đơn vị xử lý ngay ở đầu pipeline; chỉ giới hạn số dòng hoặc đợi phân tích xong mới kiểm tra là quá muộn.
2. **Tách phân tích khỏi chọn dữ liệu:** `iter_records()` kiểm tra định dạng, còn `select_paid()` xác thực các trường kể cả đơn cancelled trước khi quyết định bỏ qua. Vì vậy không âm thầm chấp nhận một đơn cancelled có số tiền sai kiểu; `type(amount) is int` cũng ngăn `true` bị coi là số tiền `1`.
3. **Ghi tăng dần nhưng công bố một lần:** mỗi đơn paid được mã hóa rồi ghi vào tệp tạm, không giữ danh sách kết quả. Chỉ sau khi đọc và đóng thành công toàn bộ nguồn mới gọi `os.replace()`, nên tính theo luồng không buộc người nhận phải thấy một tệp nửa chừng.

**Nhánh ngoại lệ:** giả sử `paid.ndjson` đang chứa `OLD`, dòng 1 là đơn paid hợp lệ và dòng 2 có `amount_cents: true`. Dòng 1 chỉ được ghi vào tệp tạm; dòng 2 làm `select_paid()` phát sinh `ValueError`. `finally` xóa tệp tạm, CLI trả mã `1`, báo loại lỗi ở `stderr` và tệp đích vẫn chứa `OLD`. Ngược lại, đầu vào rỗng là một ca hợp lệ: công cụ công bố tệp đích rỗng và trả mã `0`, không nhầm với lỗi đọc nguồn.

## 7. Lô xử lý và backpressure khi tích hợp hệ thống

### Giới hạn cả số lượng và kích thước

Cơ sở dữ liệu hoặc API thường xử lý hiệu quả hơn khi nhận một lô bản ghi. Lô là vùng đệm có chủ đích, không phải lý do để giữ toàn bộ tệp.

Giả sử mỗi lô có tối đa 500 bản ghi. Nếu bản ghi dao động từ 1 KiB đến 1 MiB, hai lô cùng có 500 bản ghi có thể cần bộ nhớ rất khác nhau. Hãy đặt cả hai ngưỡng:

```text
nếu bản ghi mới vượt giới hạn một bản ghi:
    từ chối hoặc chuyển sang luồng xử lý riêng
nếu thêm bản ghi làm vượt số lượng hoặc ngân sách byte của lô:
    gửi và chờ xử lý xong lô hiện tại
    giải phóng lô cũ
thêm bản ghi vào lô mới
khi hết đầu vào:
    xử lý lô cuối nếu còn dữ liệu
```

Độ dài JSON đã mã hóa có thể dùng làm ước lượng cho hạn mức truyền, nhưng không bằng chính xác kích thước đối tượng Python trong RAM. Cần đo để chọn khoảng đệm an toàn. Khi thêm cơ chế retry, không giữ vô hạn các lô thất bại; xác định số lần thử, thời gian chờ và nơi lưu bền vững cho công việc chưa hoàn tất.

### Nơi nhận chậm phải làm nơi đọc chậm lại

Trong vòng lặp đồng bộ đọc rồi ghi, thao tác ghi chậm thường khiến vòng đọc chờ theo. Đây là một dạng backpressure: tốc độ phía sau tác động ngược lên phía trước.

Khi tách thành nhiều worker, đặc tính đó có thể mất:

```text
nguồn nhanh → hàng đợi không giới hạn → worker chậm
                         ↑
                   RAM tăng liên tục
```

Dùng hàng đợi có giới hạn và giới hạn số tác vụ đang chạy. `queue.Queue(maxsize=100)` hoặc `asyncio.Queue(maxsize=100)` có thể làm nhà sản xuất chờ khi đầy, nhưng `maxsize` đếm phần tử, không đếm byte. Mỗi phần tử vẫn phải có kích thước được giới hạn; giá trị 100 chỉ minh họa cấu hình, cần đo để chọn mức phù hợp.

Khi dùng `asyncio`, gọi `read()` trên tệp cục bộ thông thường vẫn là I/O đồng bộ. Đặt nó trong `async def` không tự làm thao tác không chặn. Nếu chuyển thao tác chặn sang thread, vẫn phải giới hạn số thread và dữ liệu đang chờ. Worker lỗi cũng phải được báo về để hủy hoặc kết thúc các bên còn lại; nếu không, bên sản xuất có thể chờ mãi trên hàng đợi đầy.

Trong dịch vụ web WSGI/ASGI, cần kiểm tra cả chuỗi triển khai: ứng dụng, framework, máy chủ và reverse proxy có thể có hành vi đệm khác nhau. Trả một iterator không tự chứng minh toàn bộ đường truyền đang được truyền tăng dần. Nếu lỗi xảy ra sau khi đã gửi header và một phần thân phản hồi, thường không thể rút lại để thay bằng một phản hồi lỗi hoàn chỉnh. Những báo cáo cần kết quả toàn vẹn nên được tạo ở tác vụ nền rồi công bố tệp sau khi thành công.

Tương tự, đọc cơ sở dữ liệu bằng cursor không đảm bảo driver không đệm toàn bộ kết quả. Cần kiểm tra chế độ cursor, cách phân trang, kích thước fetch và thời gian giữ giao dịch khi thiết kế bản triển khai thực tế.

## 8. Đo bộ nhớ, tốc độ và tính đúng

### Đừng chỉ đo một bản ghi

Đo tại các thời điểm: trước mở nguồn, khi xử lý ổn định, ở bản ghi lớn nhất, khi ghi lô và lúc kết thúc. So sánh bộ nhớ đỉnh giữa các tệp có cùng phân bố kích thước bản ghi nhưng số lượng tăng dần.

`tracemalloc` giúp quan sát các cấp phát Python được theo dõi sau khi bắt đầu tracing. Có thể dùng nó trong một chương trình đo riêng quanh hàm `convert()`:

```python
import tracemalloc
from pathlib import Path

from filter_orders import convert

tracemalloc.start()
try:
    result = convert(
        Path("orders.ndjson"),
        Path("paid.ndjson"),
        max_line_bytes=1024 * 1024,
        max_input_bytes=8 * 1024**3,
        max_output_bytes=8 * 1024**3,
    )
    current, peak = tracemalloc.get_traced_memory()
    print("Kết quả:", result)
    print(f"Python đang giữ: {current / 1024**2:.2f} MiB")
    print(f"Đỉnh được theo dõi: {peak / 1024**2:.2f} MiB")
finally:
    tracemalloc.stop()
```

Chỉ số này không phải RSS của toàn bộ tiến trình. Các thư viện native, ánh xạ bộ nhớ và một số vùng cấp phát khác có thể không được phản ánh đầy đủ. Khi triển khai, kết hợp số đo Python với số đo RSS hoặc đỉnh bộ nhớ từ hệ điều hành/container. Bộ nhớ container còn chịu cách tính riêng của môi trường chạy, nên cần xác định rõ chỉ số đang quan sát.

Chạy phép đo trong tiến trình riêng để giảm nhiễu từ công việc trước đó. Việc bắt đầu tracing muộn có thể bỏ sót các đối tượng đã được tạo. Tracing có chi phí, nên không lấy thời gian chạy có tracing làm đại diện duy nhất cho hiệu năng bình thường.

RSS không nhất thiết giảm ngay sau khi một đối tượng được giải phóng: bộ cấp phát có thể giữ lại vùng nhớ để tái sử dụng. Dấu hiệu đáng điều tra là bộ nhớ tăng không dừng theo số bản ghi trong khi kích thước bản ghi, số worker, hàng đợi và trạng thái nghiệp vụ đều được giữ cố định. Gọi `gc.collect()` sau mỗi dòng không sửa được danh sách hay cache vẫn còn giữ tham chiếu; nó còn có thể làm chậm chương trình.

### Kiểm thử theo hợp đồng

Không chỉ kiểm tra “chạy xong”. Các trường hợp sau kiểm tra cả dữ liệu lẫn hành vi tài nguyên và lỗi:

| Trường hợp | Kết quả cần kiểm tra |
|---|---|
| Tệp rỗng hoặc chỉ có dòng trắng | Tạo đầu ra rỗng, số bản ghi bằng 0 |
| Một đơn paid và một đơn cancelled | Chỉ paid được ghi; bộ đếm đọc gồm cả hai |
| Dòng cuối không có newline | Vẫn được xử lý đúng |
| Chuỗi tiếng Việt UTF-8 | Không mất hay thay đổi ký tự |
| JSON lỗi hoặc byte UTF-8 lỗi ở giữa tệp | Thất bại, không thay thế đích cũ |
| JSON là array thay vì object | Từ chối với số dòng phù hợp |
| `amount_cents` là `true` hoặc số thực | Từ chối theo lược đồ |
| Dòng đúng giới hạn và vượt giới hạn một byte | Biên chấp nhận/từ chối đúng, tính cả newline |
| Gzip hỏng hoặc bị cắt ngắn | Thất bại thay vì công bố kết quả thiếu |
| Tổng dữ liệu giải nén vượt giới hạn | Dừng và dọn tệp tạm theo đường lỗi bình thường |
| Đầu ra vượt hạn mức hoặc không còn chỗ ghi | Không công bố tệp dở dang |
| Tệp lớn hơn nhiều lần nhưng cùng loại bản ghi | Bộ nhớ không tăng tỷ lệ với số bản ghi |
| Nơi nhận bị làm chậm có chủ đích | Hàng đợi không vượt giới hạn, bên đọc chờ được |

Để kiểm tra tăng kích thước dữ liệu, sinh đầu vào trực tiếp ra đĩa từng dòng. Nếu bài đo tạo sẵn một danh sách hàng triệu bản ghi trong chính tiến trình xử lý, số đo sẽ lẫn bộ nhớ của bộ sinh dữ liệu với bộ nhớ của thuật toán cần đánh giá.

Ghi lại số byte đầu vào, số bản ghi, số byte đầu ra, thời gian chạy và bộ nhớ đỉnh. Khi so sánh, giữ rõ các điều kiện như dữ liệu nén hay không, độ lớn bản ghi, thiết bị lưu trữ và số worker. Bộ nhớ ổn định nhưng tốc độ quá thấp vẫn có thể không đáp ứng yêu cầu vận hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng generator rồi gọi `list(rows)` để ghi một lần | Nơi tiêu thụ giữ toàn bộ kết quả, RAM vẫn tăng theo số bản ghi | Sai: `target.writelines(list(rows))`. Đúng: duyệt iterator và ghi từng bản ghi, hoặc lô có cả trần số lượng và byte. |
| Cho rằng `for line in source` luôn đủ an toàn | Một dòng không xuống dòng có thể chiếm phần lớn RAM trước khi được kiểm tra | Với NDJSON UTF-8, đọc nhị phân bằng `readline(limit + 1)`, từ chối ngay nếu độ dài vượt `limit`, rồi mới giải mã. |
| Giải mã mỗi khối bằng `chunk.decode("utf-8")`, hoặc bỏ lỗi bằng `errors="ignore"` | Khối có thể cắt giữa ký tự nhiều byte; bỏ lỗi âm thầm làm đổi dữ liệu | Dùng lớp I/O văn bản hoặc bộ giải mã tăng dần cho khối tùy ý; với NDJSON, đọc trọn dòng có giới hạn rồi giải mã nghiêm ngặt. |
| Chặn kích thước `.gz` nhưng không chặn dữ liệu giải nén | Tệp nén nhỏ vẫn tạo lượng dữ liệu xử lý rất lớn, tiêu tốn CPU và đĩa | Cộng số byte trả về sau giải nén, từ chối khi vượt tổng trần; giữ thêm giới hạn dòng và thời hạn xử lý ở tầng triển khai. |
| Mở thẳng tệp đích bằng `"w"` trước khi kiểm tra hết nguồn | Đích cũ bị cắt ngay; lỗi ở dòng sau để lại báo cáo thiếu | Ghi tệp tạm cùng thư mục, đóng nguồn và tệp tạm rồi mới `os.replace()`; kiểm thử rằng lỗi vẫn giữ nguyên đích cũ. |
| Chỉ đặt `Queue(maxsize=100)` rồi cho phép phần tử lớn tùy ý | Hàng đợi bị chặn số phần tử nhưng không bị chặn dung lượng; worker lỗi còn có thể làm bên đọc chờ mãi | Giới hạn kích thước mỗi phần tử và số tác vụ đang chạy; truyền lỗi để hủy các bên còn lại thay vì tiếp tục chờ. |
| Kết luận ứng dụng không rò bộ nhớ chỉ vì `tracemalloc` thấp, hoặc gọi `gc.collect()` sau mỗi dòng | Chỉ số tracing không phải toàn bộ RSS; bộ gom rác không giải phóng dữ liệu vẫn được danh sách hay cache giữ tham chiếu | Đo thêm RSS trong tiến trình riêng, cố định phân bố bản ghi; tìm và chặn cache, danh sách, hàng đợi tăng dần trước khi tối ưu bộ gom rác. |

## Bài thực hành

Các bài độc lập dưới đây dùng hợp đồng NDJSON ở mục 6; mỗi lần chạy tạo đầu vào và đích riêng trong thư mục thực hành có quyền ghi. Giữ giới hạn mặc định trừ khi đề yêu cầu khác. Các số tiền đều là đơn vị nguyên nhỏ nhất, không phải số thực.

1. **Lọc cơ bản và kiểm tra sản phẩm:** tạo `basic.ndjson` với ba object theo đúng thứ tự: `A001 / paid / 12000`, `A002 / cancelled / 8000`, `A003 / paid / 5000`, tương ứng các trường `order_id`, `status`, `amount_cents`. Mỗi object nằm trên một dòng UTF-8. Chạy CLI và nộp nội dung `basic-paid.ndjson`, mã thoát, bộ đếm đọc/ghi cùng số byte đầu ra; xác nhận không xuất trường `status`.
2. **Ranh giới dòng và Unicode:** tạo `unicode.ndjson` gồm hai dòng trắng, sau đó là `{"order_id":"ĐƠN-01","status":"paid","amount_cents":2500}` không có newline cuối. Dự đoán rồi kiểm chứng nội dung đích, số bản ghi đọc/ghi và newline ở cuối đầu ra. Dùng `iter_records()` trên một nguồn nhị phân riêng với `max_line_bytes` bằng đúng số byte của dòng JSON, rồi giảm giới hạn một byte; nộp kết quả chấp nhận/từ chối của hai lần kiểm tra.
3. **Lỗi giữa nguồn và bảo toàn đích:** tạo đích chứa đúng ba byte ASCII `OLD`. Nguồn có ba dòng với ID `E1`, `E2`, `E3`, đều paid; số tiền lần lượt là `100`, `true`, `300`. Chạy CLI và nộp mã thoát, số dòng được báo lỗi, byte của đích sau chạy và trạng thái tệp tạm. Kiểm tra trong đường lỗi bình thường, không cưỡng bức dừng tiến trình.
4. **Đo tăng trưởng bộ nhớ:** sinh trực tiếp ra đĩa hai tệp, lần lượt `10_000` và `100_000` bản ghi giống hệt `{"order_id":"LOAD","status":"paid","amount_cents":1}`. Chạy hai lần trong hai tiến trình riêng với cùng cấu hình, đo thời gian, đỉnh `tracemalloc` và RSS theo công cụ của môi trường. Nộp bảng số đo, bộ đếm đọc/ghi, cách đo và nhận xét về xu hướng; không thu toàn bộ đầu ra vào chuỗi, không đặt sẵn kết luận hay bịa số đo.
5. **Tổng hợp với trạng thái nhỏ:** mở rộng CLI để báo thêm tổng tiền paid chỉ sau khi toàn bộ chuyển đổi thành công. Đầu vào độc lập gồm `S1 / paid / 12000`, `S2 / cancelled / 8000`, `S3 / paid / 5000`, `S4 / paid / 0`. Nộp phần thay đổi mã, ba bản ghi đầu ra và tổng tiền; chạy lại với `S3` sai kiểu để xác minh không báo một tổng thành công dở dang. Giải thích giới hạn nếu chuyển yêu cầu thành tổng theo từng khách hàng không giới hạn số lượng.
6. **Thiết kế lô và thử lại:** giả sử sáu payload đã mã hóa hợp lệ có kích thước lần lượt `300`, `400`, `700`, `200`, `600`, `100` byte, gồm cả newline; từng bản ghi có khóa nhập ổn định riêng. Thiết kế bộ gom lô tối đa `3` bản ghi và `1000` byte, giữ thứ tự, không tách một payload. Nộp cách chia lô và giả mã. Mô tả cách xử lý khi lô thứ hai bị lỗi trước commit, khi phản hồi commit bị mất, và khi một payload mới có kích thước `1001` byte; không giả định lần nhập cơ sở dữ liệu tự có tính nguyên tử giống thay tệp.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Mã thoát là `0`, đọc `3` và ghi `2` bản ghi. Đích chứa đúng hai dòng dưới đây, mỗi dòng kết thúc bằng LF; với cách mã hóa gọn của CLI, tổng là `81` byte. Bản ghi cancelled được xác thực nhưng không được ghi, nên bộ đếm đọc và ghi khác nhau.

   ```json
   {"order_id":"A001","amount_cents":12000}
   {"order_id":"A003","amount_cents":5000}
   ```

2. Đọc `1`, ghi `1`, đích chứa `{"order_id":"ĐƠN-01","amount_cents":2500}` và một LF. Hai dòng trắng được tính vào tổng byte nguồn nhưng không tạo bản ghi; dòng cuối không có newline vẫn được đọc. Ở phép kiểm tra dòng riêng, tính `n = len(json_line.encode("utf-8"))`: giới hạn `n` chấp nhận, `n - 1` từ chối vì `readline(limit + 1)` thấy byte vượt trần. Không dùng số ký tự làm số byte vì `Đ` và `Ơ` có biểu diễn UTF-8 nhiều byte.
3. Mã thoát là `1`, lỗi được báo tại dòng `2`; đích vẫn là ba byte `OLD`, tệp tạm đã được xóa trong đường lỗi bình thường. `true` trở thành `bool` trong Python, nên phải bị từ chối dù `isinstance(True, int)` là đúng. Dòng `E1` từng được ghi vào tệp tạm không làm đích trở thành kết quả một phần.
4. Hai lần chạy phải lần lượt đọc/ghi `10_000/10_000` và `100_000/100_000`; các ID lặp không bị loại trùng. Không có đáp số RAM cố định cho mọi máy: báo số đo thật cùng công cụ và điều kiện. Thời gian và lượng I/O thường tăng theo số bản ghi, còn bộ nhớ làm việc không nên tăng mười lần khi phân bố bản ghi và các giới hạn không đổi. Đỉnh tracing và RSS có thể khác nhau vì chúng đo phạm vi khác nhau; cần điều tra nếu tăng liên tục chứ không ép hai chỉ số phải bằng nhau.
5. Thêm `total_paid = 0` trong `convert()`; với mỗi `selected` khác `None`, sau khi ghi payload thành công thì cộng `selected["amount_cents"]`. Trả thêm tổng chỉ sau `os.replace()` và chỉ in tổng trong nhánh thành công của `main()`; cập nhật kiểu trả về và phép gán nhận kết quả tương ứng. Đích gồm `S1 / 12000`, `S3 / 5000`, `S4 / 0`; tổng là `17000`, đọc `4`, ghi `3`. Nếu `S3` sai kiểu, hàm không trả tổng thành công và đích cũ được giữ. Tổng toàn cục chỉ cần một biến tích lũy; tổng theo khách hàng bằng `dict` tăng theo số khách hàng khác nhau, nên cần dùng kho lưu ngoài hoặc giới hạn miền khóa.
6. Chia thành các lô `[300, 400]` có `700` byte, `[700, 200]` có `900` byte và `[600, 100]` có `700` byte. Phải đẩy lô trước khi thêm một phần tử gây vượt một trong hai trần, rồi đẩy lô còn lại khi hết nguồn:

   ```text
   với mỗi payload:
       nếu byte_payload > 1000: từ chối và báo bản ghi quá lớn
       nếu lô không rỗng và (số_lượng + 1 > 3 hoặc byte_lô + byte_payload > 1000):
           ghi_lô_và_chờ_kết_quả(lô)
           xóa_lô_và_đặt_lại_bộ_đếm()
       thêm payload vào lô và cập nhật byte_lô
   nếu lô không rỗng: ghi_lô_và_chờ_kết_quả(lô)
   ```

   Mỗi lô nên có giao dịch riêng và khóa chống nhập trùng ổn định. Nếu lô thứ hai lỗi trước commit, rollback lô đó, giữ checkpoint sau lô thứ nhất và thử lại có giới hạn. Nếu mất phản hồi commit, trạng thái là chưa chắc chắn: đối chiếu khóa/checkpoint hoặc thử lại bằng thao tác có tính lặp an toàn, không chèn mù gây nhân đôi. Payload `1001` byte bị từ chối trước khi thêm vào lô; không tạo lô vượt trần. Các lô đã commit không tự bị rollback khi lô sau lỗi, nên muốn công bố toàn bộ lần nhập phải thiết kế thêm vùng staging và bước công bố riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đọc theo dòng vẫn có thể làm hết bộ nhớ với đầu vào không tin cậy?
2. Khác nhau giữa giới hạn byte dòng, số bản ghi của hàng đợi và tổng byte sau giải nén là gì?
3. Vì sao generator đầu nguồn không cứu được pipeline có `sorted()` hoặc `itertools.tee()` với nhánh tiêu thụ rất chậm?
4. Vì sao không thể áp dụng máy móc giới hạn một dòng vật lý của NDJSON cho một bản ghi CSV?
5. `os.replace()` thành công có đồng nghĩa dữ liệu đã bền vững trước mất điện và không thể bị tác vụ khác ghi đè không?
6. Vì sao RSS có thể không giảm ngay khi `tracemalloc` cho biết bộ nhớ Python đang giữ đã giảm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một dòng có thể dài tùy ý khi không có newline, nên bản thân một lần đọc dòng đã tạo đối tượng rất lớn. Cần chặn kích thước đơn vị đọc trước khi giải mã và phân tích, không chỉ tránh danh sách toàn tệp.
2. Giới hạn byte dòng chặn một đơn vị xử lý; số phần tử của hàng đợi chặn số đơn vị đang chờ nhưng không chặn byte nếu phần tử không được giới hạn. Tổng byte sau giải nén chặn khối lượng của cả tác vụ, kể cả dòng trắng; nó không thay thế giới hạn dòng hay thời hạn CPU.
3. `sorted()` phải giữ dữ liệu để sắp xếp, còn `tee()` có thể đệm phần dữ liệu nhánh chậm chưa dùng. Tính trì hoãn ở đầu nguồn không loại bỏ trạng thái tích lũy tại khâu tiêu thụ; cần thuật toán ngoài bộ nhớ hoặc kiểm soát chênh lệch tốc độ giữa các nhánh.
4. Trường CSV được trích dẫn có thể chứa xuống dòng, nên một bản ghi logic trải qua nhiều dòng vật lý. Phải để bộ phân tích CSV xử lý ranh giới, đồng thời kiểm soát kích thước trường, số cột và tài nguyên tiếp nhận thay vì coi mỗi dòng là một bản ghi.
5. Không. Tính nguyên tử của việc thay tên, khi hệ thống tệp bảo đảm, chỉ giúp người đọc thấy bản cũ hoặc bản mới thay vì bản đang ghi. Độ bền cần quy trình đồng bộ phù hợp, còn chống ghi đè đồng thời cần khóa hoặc kiểm soát phiên bản; hai yêu cầu này độc lập với thay tên nguyên tử.
6. Tracing chỉ quan sát các cấp phát Python thuộc phạm vi được theo dõi; RSS còn bao gồm các vùng nhớ khác. Bộ cấp phát cũng có thể giữ vùng đã giải phóng để tái sử dụng, nên cần quan sát xu hướng có kiểm soát chứ không kết luận rò bộ nhớ từ một lần RSS không giảm.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định đúng đơn vị xử lý của định dạng; không tách CSV bằng dấu phẩy hay coi mảng JSON lớn là iterator tự động.
- [ ] Đường xử lý lớn không có `read()` toàn tệp, `list()` toàn nguồn hoặc tập khóa tăng không giới hạn ngoài thiết kế đã công bố.
- [ ] Hạn mức mỗi bản ghi được kiểm tra trước khi giải mã/phân tích; ca đúng trần và vượt một byte có kết quả mong đợi.
- [ ] UTF-8 lỗi bị báo rõ, không dùng `errors="ignore"`; dòng cuối không newline và chuỗi tiếng Việt được kiểm thử.
- [ ] Tổng byte sau giải nén tính cả dòng trắng; gzip hỏng hoặc vượt hạn mức không công bố kết quả thiếu.
- [ ] Lược đồ từ chối sai kiểu, object sai dạng và `bool` thay cho số tiền nguyên; bộ đếm đọc/ghi khớp chính sách lọc.
- [ ] Mỗi lô có trần số lượng và byte; hàng đợi có giới hạn phần tử kèm giới hạn kích thước phần tử và cơ chế kết thúc khi worker lỗi.
- [ ] Đầu ra được ghi tăng dần vào tệp tạm cùng thư mục; chỉ thay đích sau khi nguồn và tệp tạm đã đóng thành công.
- [ ] Kiểm thử lỗi giữa tệp xác nhận đích cũ không đổi, mã thoát khác `0` và tệp tạm được dọn trên đường lỗi bình thường.
- [ ] Dự tính đủ dung lượng cho nguồn, đích cũ, tệp tạm; phân biệt cam kết thay tên nguyên tử, độ bền và chống ghi đè đồng thời.
- [ ] So sánh bộ nhớ đỉnh trên các kích thước nguồn trong tiến trình riêng, ghi cả chỉ số Python và RSS với điều kiện đo rõ ràng.
- [ ] Log chỉ chứa số dòng và loại lỗi cần thiết, không lộ nội dung bản ghi nhạy cảm; kiểm tra quyền và chính sách thu dọn tệp tạm.

## Kết luận

Đọc ghi theo luồng là thiết kế cho toàn bộ đường đi của dữ liệu, không chỉ một câu lệnh đọc tệp. Chọn đơn vị xử lý phù hợp định dạng, chặn kích thước bản ghi trước khi phân tích, ghi kết quả tăng dần và không để hàng đợi hay trạng thái tích lũy tăng vô hạn.

Với ứng dụng Python thực tế, hãy kiểm chứng đồng thời ba điều: dữ liệu đúng, bộ nhớ nằm trong ngân sách và kết quả chỉ được công bố theo đúng cam kết khi có lỗi. Một pipeline có giới hạn rõ ràng sẽ dễ vận hành hơn một pipeline chỉ thành công với tệp thử nhỏ.

## Tài liệu tham khảo

- [Python: io — Core tools for working with streams](https://docs.python.org/3/library/io.html)
  Tra cứu phân biệt luồng nhị phân/văn bản, bộ đệm và ý nghĩa tham số kích thước của thao tác đọc.
- [Python: csv — CSV File Reading and Writing](https://docs.python.org/3/library/csv.html)
  Tra cứu `newline=""`, `DictReader` và `field_size_limit` khi bản ghi có trường lớn hoặc trải nhiều dòng.
- [Python: gzip — Support for gzip files](https://docs.python.org/3/library/gzip.html)
  Tra cứu `gzip.open()`, cách đọc tệp nén theo luồng và các lỗi dữ liệu gzip cần xử lý.
- [Python: os — Miscellaneous operating system interfaces](https://docs.python.org/3/library/os.html)
  Tra cứu hợp đồng `os.replace()`, các điều kiện hệ thống tệp và phân biệt thay thế tên với yêu cầu độ bền dữ liệu.
- [Python: tracemalloc — Trace memory allocations](https://docs.python.org/3/library/tracemalloc.html)
  Tra cứu phạm vi tracing, bộ nhớ hiện tại/đỉnh và cách quan sát cấp phát Python khi kiểm chứng pipeline.
