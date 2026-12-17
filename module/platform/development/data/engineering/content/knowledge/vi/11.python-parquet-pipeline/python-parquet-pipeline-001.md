# Đọc giao dịch từ CSV theo lô bằng Python và khai báo schema thay vì đoán kiểu từ dòng đầu

Một file CSV nhỏ có thể đọc được bằng vài dòng mã, nhưng một bước thu thập dữ liệu đáng tin cậy cần trả lời nhiều hơn: các cột có đúng hợp đồng không, số tiền có bị đổi thành số thực không, dòng sai được ghi nhận thế nào và khi tăng kích thước file thì chương trình có còn giữ bộ nhớ trong giới hạn không?

Trong pipeline Python → Parquet → kho dữ liệu hoặc lakehouse, reader là nơi chuyển dữ liệu văn bản thành bản ghi có kiểu. Nếu bước này đoán sai kiểu hoặc âm thầm bỏ dòng, Spark, dbt hay truy vấn phân tích ở phía sau rất khó phục hồi thông tin gốc. Bài học hướng dẫn đọc CSV theo lô với hợp đồng tường minh, dùng tình huống thực hành `doi-soat-thanh-toan`.

Sau bài học, bạn có thể:

- Khai báo cấu trúc và ràng buộc cho năm cột giao dịch.
- Đọc tuần tự bằng `csv.reader`, tạo các lô có kích thước giới hạn.
- Phân biệt lỗi file, lỗi cấu trúc, lỗi chuyển kiểu và lỗi nghiệp vụ.
- Chuyển lô đã hợp lệ sang Arrow bằng schema được khai báo sẵn.
- Kiểm tra tính bất biến theo kích thước lô và chuẩn bị dữ liệu để đối soát phát lại.

## 1. Hợp đồng thanh toán phải có trước reader

Dữ liệu thực hành là lịch sử thử thanh toán. Một đơn có thể có nhiều lượt thử. Mỗi cặp `(order_id, attempt)` xác định một lượt, còn `order_id` riêng lẻ không phải khóa duy nhất của tập giao dịch.

File `12-payments.csv` có đúng năm cột:

```csv
order_id,attempt,captured,refunded,fee
1,1,100,100,1
3,1,100,0,1
81,1,0,0,1
81,2,100,0,1
```

Đây là phần trích để giải thích cấu trúc, không phải toàn bộ 110 dòng của dữ liệu chuẩn. Nguồn mẫu được nêu trong học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`. Phần 8 cung cấp mô tả đầy đủ theo nhóm và mã tạo fixture tương đương, giúp tự thực hành khi chưa có file.

| Cột | Kiểu logic | Ràng buộc |
|---|---|---|
| `order_id` | Số nguyên | Dương |
| `attempt` | Số nguyên | Dương |
| `captured` | Số nguyên | Không âm |
| `refunded` | Số nguyên | Không âm và không vượt `captured` của cùng lượt |
| `fee` | Số nguyên | Không âm |

Các khoản tiền dùng cùng một đơn vị theo hợp đồng. Không tự gán đơn vị tiền tệ khác hoặc chia 100 khi đề bài chưa quy định. Tiền thực nhận được tính bằng:

```text
net = captured - refunded - fee
```

Một lượt chưa thu được tiền vẫn có thể có phí. Vì vậy, `captured=0, refunded=0, fee=1` là hợp lệ và có thực nhận bằng `-1`. Không thêm ràng buộc `fee <= captured` hoặc `net >= 0`: chúng sẽ loại sai các lượt thử trong dữ liệu thực hành.

Các khoản tiền đầu vào không âm không có nghĩa kết quả của mọi biểu thức trên chúng cũng không âm.

## 2. CSV là văn bản, schema là một hợp đồng riêng

Một ô CSV chứa `100` trước hết là một chuỗi ký tự. Nó chỉ trở thành số nguyên sau khi reader áp dụng quy tắc chuyển kiểu. Dấu nháy quanh một ô không tự biến nó thành kiểu chuỗi nghiệp vụ hoặc một kiểu số cụ thể.

Có thể xem việc kiểm tra thành ba lớp:

```text
Byte và cấu trúc CSV
    ↓ encoding, delimiter, quote, header, số cột
Chuỗi từng ô
    ↓ cú pháp số nguyên và phạm vi biểu diễn
Bản ghi có kiểu
    ↓ khóa dương, tiền không âm, refunded <= captured
Giao dịch hợp lệ để đưa vào lô xử lý
```

Đọc được cấu trúc chưa chứng minh dữ liệu hợp lệ. Ví dụ `101,1,100,120,1` có đủ năm số nguyên, nhưng số hoàn 120 vượt số đã thu 100. Ngược lại, `101,1,100.0,0,1` có thể nhìn giống một khoản tiền nguyên nhưng không đúng cú pháp integer của reader minh họa.

Schema không chỉ là một dòng `dtype`. Nó gồm tên/thứ tự cột, kiểu, quy tắc thiếu dữ liệu, miền giá trị, quan hệ giữa cột và ý nghĩa khóa.

### Vì sao không suy kiểu từ dòng đầu?

Dòng đầu có thể chỉ chứa giá trị nhỏ hoặc số 0. Nó không đại diện cho mọi giá trị xuất hiện về sau. Việc tăng mẫu suy luận giúp quan sát nhiều hơn nhưng không thay thế hợp đồng.

Cũng không nên khẳng định mọi thư viện chỉ suy kiểu từ đúng một dòng. Cơ chế tùy API: tài liệu Arrow ghi rằng `Table.from_pylist` không nhận schema sẽ suy schema từ hàng đầu; CSV reader tăng dần của Arrow suy kiểu từ block đầu rồi giữ các kiểu đó. Với API cụ thể, cần biết chính xác nó lấy mẫu ở đâu và có cơ chế cung cấp kiểu tường minh nào. [PyArrow Table.from_pylist](https://arrow.apache.org/docs/python/generated/pyarrow.Table.html#pyarrow.Table.from_pylist), [Arrow CSV: Incremental reading](https://arrow.apache.org/docs/python/csv.html#incremental-reading)

Trong bài này, cả năm cột đều đã được xác định là số nguyên. Reader không cần đoán lại điều đó từ dữ liệu.

## 3. Chốt quy tắc đọc để tránh hành vi ngầm

Reader minh họa sử dụng các lựa chọn kỹ thuật sau:

| Thành phần | Lựa chọn của ví dụ |
|---|---|
| Encoding | UTF-8; chấp nhận BOM ở đầu file bằng `utf-8-sig` |
| Dấu phân cách | Dấu phẩy |
| Quote | Dấu nháy kép, nháy bên trong được nhân đôi theo dialect đã chọn |
| Header | Phải đúng năm tên và đúng thứ tự đã khai báo |
| Ô rỗng/null | Không hợp lệ vì năm cột đều bắt buộc có số nguyên |
| Cú pháp số | Chữ số ASCII, có thể có dấu `+` hoặc `-` đầu chuỗi; không tự trim |
| Ký pháp khác | Không nhận `100.0`, `1e2`, `1,000`, `NaN` hoặc dấu gạch dưới |
| Kiểu đích | Chọn integer có dấu 64 bit để thống nhất với schema Arrow minh họa |
| Dòng trống | Được xem là một bản ghi sai số cột, không âm thầm bỏ qua |
| File chỉ có header | Có cấu trúc hợp lệ nhưng không có dữ liệu; kiểm tra đủ số lượng là bước riêng |
| File rỗng/không có header | Lỗi hợp đồng file |

Giới hạn 64 bit là lựa chọn biểu diễn cho triển khai minh họa, không phải một ràng buộc tiền tệ được bổ sung vào tình huống gốc. Nếu nguồn có số nguyên ngoài phạm vi này, phải thống nhất kiểu rộng hơn và cập nhật schema; không làm tròn hoặc chuyển sang float để “đọc cho được”.

Với hợp đồng này, `order_id` là số nguyên. Hai biểu diễn văn bản `001` và `1` sẽ được chuyển thành cùng giá trị 1. Nếu mã định danh của một hệ thống khác phải giữ số 0 đầu, hợp đồng của hệ thống đó cần dùng chuỗi; không sao chép nguyên schema thanh toán sang mọi nguồn.

Python khuyến nghị mở file cho module `csv` với `newline=""`. `csv.reader` mặc định trả các ô dưới dạng chuỗi, giúp ta kiểm soát chuyển kiểu ở lớp tiếp theo. Không bật tùy chọn chuyển các ô không quote sang float cho các khoản tiền này. [Python: csv reader](https://docs.python.org/3/library/csv.html#csv.reader)

## 4. Phân biệt trang nguồn với lô xử lý

Tình huống `doi-soat-thanh-toan` chia nguồn thành:

- Trang A: 80 bản ghi dữ liệu đầu.
- Trang B: 30 bản ghi còn lại.
- Sau đó, trang B được trả lại một lần nữa để mô phỏng phát lại.

Header không được tính là bản ghi dữ liệu. Thứ tự file chỉ phục vụ việc chia trang; không dùng nó để suy rằng mỗi đơn chỉ có một lượt hoặc các lượt luôn được sắp xếp theo thời gian.

**Trang nguồn** là đơn vị do giao diện lấy dữ liệu cung cấp. **Lô xử lý trong bộ nhớ** là nhóm bản ghi mà chương trình gom để kiểm tra, chuyển Arrow hoặc chuyển tiếp.

Nếu đọc toàn bộ file với `batch_size=32`, 110 bản ghi hợp lệ tạo bốn lô có kích thước:

```text
32, 32, 32, 14
```

Chúng không tương ứng một–một với trang A và B. Nếu chủ động giữ ranh giới trang rồi đọc từng trang với cùng kích thước, A tạo các nhóm 32, 32, 16 và B tạo một nhóm 30. Cả hai cách có thể đúng khi metadata và hợp đồng của pipeline phân biệt được chúng.

Không dùng “cứ đủ 80 dòng hợp lệ thì gọi là A” nếu mục tiêu là mô phỏng trang nguồn cố định. Khi có dòng sai, cách đó sẽ kéo dòng từ B vào A. Chia trang phải theo vị trí bản ghi đầu vào của tình huống, trước khi loại bản ghi không hợp lệ.

Kích thước lô xử lý cần được phép thay đổi mà không đổi tập giao dịch hợp lệ, khóa hay tổng tiền.

## 5. Reader theo lô với validation tường minh

Đoạn mã dưới đây có thể được lưu thành `read_payments.py`. Nó chỉ đọc, kiểm tra và thống kê; không công bố file Parquet hoặc cập nhật con trỏ. Tách reader khỏi công bố giúp kiểm tra lỗi đầu vào trước khi xây dựng các đảm bảo retry ở các bước tiếp theo.

Mã dùng thư viện chuẩn Python. Lỗi một bản ghi được chuyển tới callback có thông tin vị trí; lỗi cấu trúc CSV không thể tiếp tục tin cậy sẽ làm lần đọc thất bại.

```python
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Callable, Iterator


FIELDS = ("order_id", "attempt", "captured", "refunded", "fee")
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1
INTEGER_TEXT = re.compile(r"[+-]?[0-9]+")


class FileContractError(ValueError):
    pass


class RowValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Payment:
    order_id: int
    attempt: int
    captured: int
    refunded: int
    fee: int

    @property
    def key(self) -> tuple[int, int]:
        return (self.order_id, self.attempt)

    @property
    def money(self) -> tuple[int, int, int]:
        return (self.captured, self.refunded, self.fee)


@dataclass(frozen=True)
class LocatedPayment:
    payment: Payment
    record_no: int
    physical_line_end: int


@dataclass(frozen=True)
class RejectedRow:
    record_no: int
    physical_line_end: int
    reason: str


def parse_payment(cells: list[str]) -> Payment:
    if len(cells) != len(FIELDS):
        raise RowValidationError(
            f"COLUMN_COUNT: expected=5, actual={len(cells)}"
        )

    values = []
    for name, token in zip(FIELDS, cells):
        if token == "":
            raise RowValidationError(f"MISSING_VALUE: {name}")
        if INTEGER_TEXT.fullmatch(token) is None:
            raise RowValidationError(f"INVALID_INTEGER: {name}")
        try:
            value = int(token, 10)
        except ValueError as exc:
            raise RowValidationError(
                f"INTEGER_CONVERSION_FAILED: {name}"
            ) from exc
        if not INT64_MIN <= value <= INT64_MAX:
            raise RowValidationError(f"OUT_OF_RANGE_INT64: {name}")
        values.append(value)

    payment = Payment(*values)

    if payment.order_id <= 0:
        raise RowValidationError("NON_POSITIVE_ORDER_ID")
    if payment.attempt <= 0:
        raise RowValidationError("NON_POSITIVE_ATTEMPT")
    if min(payment.captured, payment.refunded, payment.fee) < 0:
        raise RowValidationError("NEGATIVE_MONEY")
    if payment.refunded > payment.captured:
        raise RowValidationError("REFUND_EXCEEDS_CAPTURED")

    return payment


def iter_valid_batches(
    path: Path,
    batch_size: int,
    on_reject: Callable[[RejectedRow], None],
) -> Iterator[list[LocatedPayment]]:
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    batch = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(
                handle,
                delimiter=",",
                quotechar='"',
                doublequote=True,
                strict=True,
            )
            header = next(reader, None)
            if header is None or tuple(header) != FIELDS:
                raise FileContractError(
                    f"HEADER_MISMATCH: expected={FIELDS}, actual={header}"
                )

            for record_no, cells in enumerate(reader, start=1):
                try:
                    payment = parse_payment(cells)
                except RowValidationError as exc:
                    on_reject(
                        RejectedRow(
                            record_no=record_no,
                            physical_line_end=reader.line_num,
                            reason=str(exc),
                        )
                    )
                    continue

                batch.append(
                    LocatedPayment(
                        payment=payment,
                        record_no=record_no,
                        physical_line_end=reader.line_num,
                    )
                )
                if len(batch) == batch_size:
                    yield batch
                    batch = []

            if batch:
                yield batch

    except (csv.Error, UnicodeDecodeError) as exc:
        raise FileContractError(
            f"CSV_OR_ENCODING_ERROR: {exc}"
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    stats = {
        "batches": 0,
        "accepted_rows": 0,
        "rejected_rows": 0,
        "captured": 0,
        "refunded": 0,
        "fee": 0,
    }

    def report_rejection(item: RejectedRow) -> None:
        stats["rejected_rows"] += 1
        print(json.dumps(asdict(item)), file=sys.stderr)

    started = perf_counter()
    try:
        for batch in iter_valid_batches(
            args.csv_path, args.batch_size, report_rejection
        ):
            stats["batches"] += 1
            stats["accepted_rows"] += len(batch)
            for row in batch:
                payment = row.payment
                stats["captured"] += payment.captured
                stats["refunded"] += payment.refunded
                stats["fee"] += payment.fee

            print(json.dumps({
                "batch_no": stats["batches"],
                "rows": len(batch),
                "first_record_no": batch[0].record_no,
                "last_record_no": batch[-1].record_no,
            }))

    except (OSError, FileContractError, ValueError) as exc:
        print(f"READ_FAILED: {exc}", file=sys.stderr)
        return 1

    stats["net"] = stats["captured"] - stats["refunded"] - stats["fee"]
    stats["elapsed_seconds"] = perf_counter() - started
    stats["input_file_bytes"] = args.csv_path.stat().st_size
    print(json.dumps(stats))
    return 2 if stats["rejected_rows"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Lệnh thực hành:

```bash
python read_payments.py 12-payments.csv --batch-size 32
```

Ý nghĩa mã thoát được chọn cho chương trình minh họa:

- `0`: đọc hoàn tất, không có bản ghi bị loại.
- `1`: lần đọc thất bại ở cấp file hoặc cấu hình.
- `2`: đã đọc hoàn tất nhưng có bản ghi bị loại; cần xem báo cáo lỗi.

Callback không sửa dữ liệu đầu vào. Nó nhận lý do loại để bộ điều phối có thể ghi thống kê, gửi tới nơi cách ly hoặc quyết định dừng bước công bố theo chính sách. Nếu callback ghi lỗi thất bại, không nên nuốt ngoại lệ rồi coi bản ghi đã được theo dõi thành công.

`record_no` đếm bản ghi CSV sau header. `reader.line_num` cho biết dòng vật lý cuối mà parser đã đọc tại thời điểm đó. Hai giá trị có thể khác nếu CSV chứa trường có xuống dòng trong quote. Không tự nhận chúng là cùng một locator. [Python: csv reader.line_num](https://docs.python.org/3/library/csv.html#csv.csvreader.line_num)

Đoạn mã giữ batch đang tạo và chuyển quyền sử dụng danh sách đó cho consumer khi `yield`. Nó không xóa danh sách vừa trả bằng `batch.clear()`, vì thao tác đó sẽ làm consumer mất dữ liệu nếu còn giữ tham chiếu.

## 6. Ranh giới bảo đảm của reader

Reader trên bảo đảm rằng mỗi bản ghi được trả ra đã:

1. Có đúng năm ô theo header yêu cầu.
2. Chuyển trực tiếp từ chuỗi sang số nguyên trong phạm vi biểu diễn đã chọn.
3. Thỏa các ràng buộc dương/không âm và `refunded <= captured`.
4. Mang vị trí để truy ngược lỗi hoặc giao dịch.

Nó chưa chứng minh:

- File có đủ 110 lượt của dữ liệu chuẩn.
- Khóa không lặp trên toàn bộ lịch sử.
- Trang phát lại không tạo thêm output.
- Mọi lô đã được ghi thành Parquet hoàn chỉnh.
- Con trỏ nguồn và output đã commit nhất quán.

Những thuộc tính đó cần lớp kiểm soát khóa, manifest, công bố và đối soát. Không đặt tên hàm là “exactly once” chỉ vì nó dùng generator hoặc có schema.

Ngoài ra, generator có thể đã trả vài lô hợp lệ trước khi gặp lỗi CSV ở cuối file. Consumer không được suy rằng “đã nhận một batch” nghĩa là cả file đã đọc xong. Nếu yêu cầu công bố nguyên file hoặc nguyên trang, hãy ghi staging và chỉ công bố khi đơn vị nguồn đó được đọc/kiểm tra đầy đủ.

## 7. Chuyển sang Arrow bằng schema được khai báo sẵn

Sau khi đã có `Payment`, có thể chuyển lô sang Arrow để chuẩn bị ghi Parquet. Khai báo schema một lần và truyền nó vào mỗi lần chuyển đổi:

```python
from dataclasses import asdict

import pyarrow as pa

from read_payments import FIELDS, LocatedPayment


PAYMENT_SCHEMA = pa.schema(
    [
        pa.field("order_id", pa.int64(), nullable=False),
        pa.field("attempt", pa.int64(), nullable=False),
        pa.field("captured", pa.int64(), nullable=False),
        pa.field("refunded", pa.int64(), nullable=False),
        pa.field("fee", pa.int64(), nullable=False),
    ],
    metadata={
        b"contract": b"payments-int/v1",
        b"money_unit": b"shared_integer_unit",
    },
)


def to_arrow(batch: list[LocatedPayment]) -> pa.Table:
    records = [asdict(row.payment) for row in batch]
    table = pa.Table.from_pylist(records, schema=PAYMENT_SCHEMA)

    if table.column_names != list(FIELDS):
        raise ValueError("unexpected Arrow columns")
    if not table.schema.equals(PAYMENT_SCHEMA, check_metadata=True):
        raise ValueError("unexpected Arrow schema")
    if any(column.null_count != 0 for column in table.itercolumns()):
        raise ValueError("null found in required columns")

    table.validate(full=True)
    return table
```

Việc truyền `schema=PAYMENT_SCHEMA` giúp cột không phụ thuộc vào giá trị của batch đầu, batch cuối hoặc batch rỗng. Schema được khai báo với các trường không nullable, đồng thời mã vẫn kiểm tra số null thực tế.

`table.validate(full=True)` kiểm tra cấu trúc Arrow theo API, không tự kiểm tra `refunded <= captured`, tính duy nhất của khóa hoặc số bản ghi mong đợi. Những điều đó vẫn thuộc validator và kiểm soát dữ liệu.

Trong pipeline lớn hơn, có thể dùng `pyarrow.csv.open_csv` để đọc tăng dần và đặt `ConvertOptions.column_types` cho cả năm cột. Khi thay backend đọc, cần kiểm thử lại header, null, cú pháp số, dữ liệu sai và ràng buộc nghiệp vụ; không coi khai báo kiểu là thay thế hoàn toàn validation. `ReadOptions.block_size` của Arrow là kích thước block byte, không phải cam kết mỗi batch có đúng một số hàng như generator của bài. [Arrow CSV: conversion và incremental reading](https://arrow.apache.org/docs/python/csv.html)

Schema cần được phiên bản hóa cùng chương trình. Nếu một nguồn sau này chuyển số tiền sang đơn vị khác hoặc thêm chữ số thập phân, đó là thay đổi hợp đồng, không chỉ là sửa kiểu cho hết exception. Đừng chuyển cột tiền sang float chỉ để dùng chung với dữ liệu mới mà chưa xác định lại cách đối soát.

## 8. Dữ kiện đầy đủ và fixture cho tình huống thanh toán

Tập nguồn gồm 110 lượt của 100 đơn. Có thể mô tả toàn bộ dữ liệu bằng sáu nhóm sau:

| Nhóm đơn | Các lượt | `captured` | `refunded` | `fee` |
|---|---|---:|---:|---:|
| 1–2 | Lượt 1 | 100 | 100 | 1 |
| 3–80 | Lượt 1 | 100 | 0 | 1 |
| 81–86 | Lượt 1 | 0 | 0 | 1 |
| 81–86 | Lượt 2 | 100 | 0 | 1 |
| 87–90 | Lượt 1 và lượt 2, mỗi lượt cùng giá trị | 0 | 0 | 1 |
| 91–100 | Lượt 1 | 0 | 0 | 1 |

Để tái tạo đúng thứ tự chia trang, các đơn 1–80 xuất hiện trước. Sau đó là các đơn 81–90, mỗi đơn có lượt 1 rồi lượt 2, cuối cùng là các đơn 91–100.

Đoạn tạo fixture dưới đây tương đương các dữ kiện đó. Chỉ dùng khi cần tự dựng file và chưa có file chuẩn:

```python
import csv

from read_payments import FIELDS


def sample_rows():
    for order_id in range(1, 81):
        refunded = 100 if order_id in (1, 2) else 0
        yield (order_id, 1, 100, refunded, 1)

    for order_id in range(81, 91):
        yield (order_id, 1, 0, 0, 1)
        captured = 100 if order_id <= 86 else 0
        yield (order_id, 2, captured, 0, 1)

    for order_id in range(91, 101):
        yield (order_id, 1, 0, 0, 1)


with open("12-payments.csv", "x", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(FIELDS)
    writer.writerows(sample_rows())
```

Chế độ `"x"` tạo file mới và báo lỗi nếu file đã tồn tại, giúp tránh vô tình thay file nguồn đang dùng. Đoạn mã là cách dựng dữ liệu thực hành, không phải bước cần làm lại mỗi lần chạy pipeline.

Các giá trị kỳ vọng để đối chiếu riêng từng phạm vi:

| Phạm vi | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: 80 bản ghi đầu | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B: 30 bản ghi sau | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

Dấu chấm trong bảng là dấu phân cách hàng nghìn theo cách viết tiếng Việt; giá trị integer trong mã và output JSON là `8000`, `8600`, `8290` tương ứng.

Đơn được tính là “đã thu” khi có ít nhất một lượt `captured > 0`, kể cả đơn đã hoàn tiền. Vì vậy, đơn 1 và 2 vẫn thuộc 86 đơn đã thu. Không thay định nghĩa này bằng “thực nhận dương” hoặc “captured lớn hơn refunded”.

Chạy reader trên file đầy đủ với batch size 32 phải cho 110 hàng hợp lệ, 0 hàng loại, tổng thu 8.600, hoàn 200, phí 110 và thực nhận 8.290. Hai số đếm đơn chưa được chương trình reader tính; muốn tính phải có trạng thái theo khóa đơn hoặc truy vấn ở lớp đối soát.

## 9. Khóa lặp và dữ liệu xung đột là kiểm tra riêng

Một dòng có kiểu đúng vẫn có thể trùng với dữ liệu đã nhận. Tình huống yêu cầu phân biệt:

- Cùng `(order_id, attempt)`, cùng cả ba khoản tiền: bản sao giống nhau.
- Cùng khóa nhưng khác bất kỳ khoản tiền nào: xung đột cần được báo để đối soát.
- Cùng `order_id` nhưng khác `attempt`: các lượt khác nhau, không được gộp tùy tiện.

Ví dụ:

```text
81,1,0,0,1       → một lượt hợp lệ
81,2,100,0,1     → một lượt hợp lệ khác của cùng đơn
81,2,100,0,1     → bản sao của lượt thứ hai
81,2,100,0,2     → cùng khóa nhưng phí khác: xung đột
```

Có thể dùng một bảng tra nhỏ cho fixture:

```python
from read_payments import Payment


def classify_key(
    payment: Payment,
    known: dict[tuple[int, int], tuple[int, int, int]],
) -> str:
    previous = known.get(payment.key)
    if previous is None:
        known[payment.key] = payment.money
        return "NEW"
    if previous == payment.money:
        return "IDENTICAL_DUPLICATE"
    return "CONFLICT"
```

Chỉ gọi hàm này sau khi bản ghi đã qua validation. Khi gặp `CONFLICT`, không ghi đè giá trị cũ và không tự chọn “dòng cuối thắng” vì hợp đồng thực hành yêu cầu báo sai lệch.

Bảng `known` trên phục vụ kiểm thử trong một tiến trình. Nó tăng theo số khóa và mất khi tiến trình kết thúc, nên chưa đáp ứng một pipeline lớn hoặc phục hồi sau crash. Trong hệ thống thật, trạng thái khóa đã công bố cần được gắn với cơ chế lưu trữ và commit có thể phục hồi.

Nếu API trả A, B rồi B, reader thấy 140 lượt truyền vào, trong đó 30 là bản sao giống nhau của B. Sau khi xử lý theo danh tính lượt, kết quả vẫn có 110 lượt duy nhất và các tổng của A+B không đổi.

Việc reader nhận đủ 140 dòng có kiểu hợp lệ không phải lỗi của parser. Lỗi chỉ xuất hiện nếu lớp công bố coi 30 bản sao là giao dịch mới. Cũng không dùng `set(order_id)` để loại trùng lượt: làm vậy sẽ bỏ những lần thử khác nhau của các đơn 81–90.

## 10. Giới hạn bộ nhớ cần xét toàn bộ consumer

Đọc tuần tự giúp không phải đưa cả file vào một DataFrame hoặc một danh sách ngay từ đầu. Tuy nhiên, dùng generator không tự bảo đảm toàn bộ pipeline có bộ nhớ hằng số.

Các phần sử dụng bộ nhớ gồm:

- Buffer của tầng I/O và parser.
- Bản ghi lớn nhất đang được phân tích.
- Danh sách giao dịch của batch hiện tại.
- Các object Python và mảng Arrow tồn tại trong lúc chuyển đổi.
- Trạng thái khóa, thống kê theo đơn hoặc hàng đợi của consumer.
- Những batch cũ mà consumer vẫn giữ tham chiếu.

Trong ví dụ Arrow, có thời điểm batch Python, danh sách dictionary và Table Arrow cùng tồn tại. Vì vậy, không ước lượng RAM chỉ bằng `batch_size × 5 × 8 byte`; 40 byte là phần payload năm integer 64 bit ở một biểu diễn cột lý tưởng, không phải toàn bộ chi phí object Python và chuyển đổi.

Một lỗi làm mất lợi ích của đọc theo lô là:

```python
# Giữ toàn bộ batch trong bộ nhớ; không phù hợp cho file lớn.
all_batches = list(iter_valid_batches(path, 32, report_rejection))
```

Consumer nên xử lý từng batch rồi giải phóng tham chiếu khi xong. Nếu chạy song song, đặt giới hạn số batch đang chờ; nếu không, producer đọc nhanh hơn tốc độ ghi sẽ làm bộ nhớ tiếp tục tăng.

Tăng batch size thường giảm số lần gọi xử lý nhưng có thể tăng RAM và thời gian chờ tới batch đầu. Chọn giá trị bằng đo lường trên workload thật. Không suy từ file 110 dòng rằng cùng cấu hình sẽ phù hợp cho hàng trăm triệu dòng.

Tập khóa dùng để chống trùng có thể lớn hơn bộ nhớ dù batch nhỏ. Khi yêu cầu toàn cục tăng, cân nhắc trạng thái trên đĩa, bảng có khóa, phân vùng theo khóa hoặc cơ chế dedup của hệ đích; vẫn phải kiểm thử xung đột giá trị theo hợp đồng.

## 11. Kiểm tra thay đổi batch size mà không đổi kết quả

Một đặc tính quan trọng của reader là tính bất biến theo cách chia lô. Với cùng file, cùng hợp đồng và cùng chính sách lỗi:

```text
Nối các batch theo thứ tự
    = cùng một chuỗi bản ghi hợp lệ
```

Đối với file chuẩn 110 dòng:

| Batch size | Kích thước các batch | Tổng hợp lệ |
|---:|---|---:|
| 1 | 110 batch, mỗi batch 1 hàng | 110 |
| 32 | 32, 32, 32, 14 | 110 |
| 80 | 80, 30 | 110 |
| 500 | 110 | 110 |

Các tổng `captured`, `refunded`, `fee` và `net` phải giống nhau. Đây là kiểm tra có thể phát hiện mất batch cuối, cộng lặp một batch hoặc dùng lại danh sách đã bị xóa.

Một số ca kiểm thử có ích:

| Ca | Kỳ vọng |
|---|---|
| File chuẩn | 110 hợp lệ, 0 loại; số liệu A+B đúng |
| File chỉ có header | 0 hợp lệ; không giả thành lỗi chuyển kiểu |
| File thiếu header | Lỗi file |
| Header đảo `captured` và `refunded` | Lỗi header theo hợp đồng thứ tự của ví dụ |
| Một ô tiền rỗng | Loại với lý do thiếu giá trị |
| `captured=100.0` hoặc `1e2` | Loại vì không phải cú pháp integer đã chọn |
| `attempt=0` | Loại vì lượt thử phải dương |
| `captured=0, refunded=0, fee=1` | Chấp nhận |
| `101,1,100,120,1` trong file thử riêng | Loại vì hoàn vượt thu |
| UTF-8 hỏng hoặc CSV không thể phân tích tiếp | Lỗi lần đọc; không công bố nguồn như đã hoàn chỉnh |
| Giá trị ngoài int64 | Loại với lỗi phạm vi kiểu đích; không đổi thành float |
| Cùng khóa, cùng tiền | Phân loại bản sao ở lớp kiểm soát khóa |
| Cùng khóa, khác phí | Báo xung đột, giữ nguyên dữ liệu đã chấp nhận |

Kiểm thử nên so sánh cả từng khóa và ba khoản tiền, không chỉ số dòng hoặc thực nhận. Hai sai lệch có thể bù trừ tổng, còn hai tập giao dịch khác nhau có thể cùng có 110 hàng.

Số nguyên Python giúp cộng tiền trong chương trình minh họa mà không đưa qua float. Khi chuyển phép tổng hợp sang Arrow, DuckDB hoặc hệ đích, vẫn cần xem kiểu tích lũy và giới hạn tổng; giới hạn giá trị từng ô không tự chứng minh mọi tổng đều nằm trong int64.

## 12. Thử dòng sai độc lập và quan sát đúng loại lỗi

Dòng bắt buộc thử riêng trong tình huống là:

```csv
order_id,attempt,captured,refunded,fee
101,1,100,120,1
```

Lưu vào một file thử khác, chẳng hạn `bad-payment.csv`, rồi chạy:

```bash
python read_payments.py bad-payment.csv --batch-size 32
```

Kỳ vọng của reader minh họa:

- 0 hàng hợp lệ, 1 hàng loại, không tạo batch hợp lệ.
- Lý do `REFUND_EXCEEDS_CAPTURED`.
- Mã thoát 2.
- Không sửa file nguồn chuẩn và không làm đổi kết quả hợp lệ 110 lượt, thực nhận 8.290 của nhánh chuẩn.

Dòng này không sai vì thiếu cột hoặc vì tiền âm. Mọi ô đều chuyển được sang integer và mọi khoản tiền đều không âm; lỗi nằm ở quan hệ giữa `refunded` và `captured`. Ghi đúng lý do giúp phân biệt lỗi dữ liệu nghiệp vụ với lỗi parser.

Một dòng bị loại không được thay bằng `refunded=100` hoặc `0` chỉ để tiếp tục. Việc sửa giá trị cần một quy trình đối soát được chấp thuận và dấu vết nguồn gốc; reader chỉ xác định dữ liệu có đáp ứng hợp đồng không.

Đối với lỗi file ở cuối nguồn, các batch trước đó có thể đã được tạo. Báo cáo cần ghi lần đọc không hoàn tất và chỉ coi số đếm hiện có là số quan sát một phần. Không trả `[]` cho mọi lỗi rồi đánh dấu nguồn rỗng hợp lệ.

## 13. Ghi chỉ số để đưa reader vào pipeline

Một lần đọc nên ghi được:

- Định danh nguồn hoặc file và phiên chạy.
- Phiên bản schema/validator, encoding và dialect đã dùng.
- Số bản ghi đã phân tích, hợp lệ, bị loại và phạm vi hoàn chỉnh của số đếm.
- Lý do loại theo mã, cùng locator để truy lại đầu vào.
- Batch size, số batch, thời gian xử lý và kích thước file đầu vào.
- Trạng thái kết thúc thành công, hoàn tất có dòng loại hoặc thất bại cấp file.

Trong chương trình, `input_file_bytes` lấy từ kích thước file. Nó không phải số byte I/O vật lý đã đọc từ thiết bị. Bộ đệm hệ điều hành, cache, nén và cách truy cập có thể làm các đại lượng này khác nhau. Nếu cần nộp “dung lượng đã đọc”, hãy nêu rõ đang báo kích thước nguồn đã quét hay một phép đo I/O cụ thể.

Thời gian đo bằng `perf_counter()` trong ví dụ bao gồm vòng lặp đọc, validation, cộng thống kê và in thông tin batch. Không gắn nhãn nó là thời gian parser thuần túy. Khi benchmark, ghi phiên bản Python/PyArrow, cấu hình, môi trường và phạm vi đo; không đưa ra thời gian cố định như kết quả đã thực nghiệm.

Reader tạo đầu vào có kiểu cho chuỗi xử lý:

```text
CSV / trang API
    → parse cấu trúc
    → chuyển kiểu và validation
    → lô giao dịch có schema
    → kiểm soát khóa, staging và Parquet
    → manifest công bố
    → truy vấn DuckDB / mô hình phân tích
```

Ở các bước sau, chỉ đọc các tệp đã được công bố khi đối soát báo cáo. Việc tồn tại một file trong thư mục chưa chứng minh nó hoàn chỉnh hoặc thuộc tập output được công nhận. Schema tường minh của reader giúp giữ đúng tiền và khóa, còn tính an toàn khi dừng sau công bố B nhưng trước lưu con trỏ cần giao thức công bố và phát lại riêng.

## 14. Bài tập thực hành

### Bài 1 — Đọc theo các kích thước lô

Dùng file chuẩn hoặc tạo fixture theo phần 8. Chạy reader với batch size 1, 32, 80 và 500.

Ghi kích thước các batch, số dòng hợp lệ/bị loại và tổng từng khoản tiền. Nêu những giá trị được phép thay đổi và những giá trị bắt buộc giữ nguyên. Không dùng tổng thời gian của máy khác làm ngưỡng đúng/sai.

### Bài 2 — Xác định ràng buộc sai

Xét bốn bản ghi độc lập:

```csv
81,1,0,0,1
81,2,100,0,1
101,1,100,120,1
102,1,100.0,0,1
```

Hãy xác định bản ghi nào hợp lệ với reader, bản ghi nào bị loại và mã lý do phù hợp. Vì sao thêm quy tắc `fee <= captured` làm sai dữ liệu?

### Bài 3 — Khóa và trang phát lại

Giả lập A có 80 dòng đầu, B có 30 dòng còn lại và nhận A, B, B. Áp dụng validation rồi phân loại khóa.

Tính số lượt truyền vào, số lượt duy nhất và số bản sao giống nhau. Nêu kết quả kỳ vọng của tổng thu, hoàn, phí và thực nhận sau xử lý bản sao. Sau đó thử riêng bản ghi `81,2,100,0,2` và giải thích vì sao không nên coi nó là một bản sao thông thường.

### Bài 4 — Thiếu một hàng nhưng mọi hàng còn lại đều hợp lệ

Tạo một nhánh thử riêng bằng cách bỏ lượt thứ hai của đơn 81. Dữ liệu còn lại vẫn đáp ứng ràng buộc từng dòng.

Dự đoán số lượt, số đơn, số đơn đã thu và thực nhận. Nêu vì sao validator từng dòng không phát hiện được thiếu hàng và cần dùng tập khóa kiểm soát như thế nào.

### Bài 5 — File lỗi sau khi đã trả batch

Một file lớn trả được ba batch hợp lệ, rồi parser gặp CSV hỏng khiến không thể tiếp tục tin cậy. Consumer đã ghi ba file Parquet tạm nhưng chưa công bố manifest.

Hãy xác định trạng thái lần đọc, ý nghĩa số lượng đã thống kê và điều kiện cần có trước khi các file tạm được dùng trong báo cáo. Vì sao trả danh sách rỗng cho phần lỗi không phải một cách phục hồi đúng?

## 15. Gợi ý tự đối chiếu

### Bài 1

Số batch và kích thước batch thay đổi theo bảng ở phần 11. Cả bốn lần đọc phải có 110 hàng hợp lệ, 0 hàng loại, thu 8.600, hoàn 200, phí 110 và thực nhận 8.290.

Thời gian và RAM có thể khác nhau. Kết quả giao dịch cùng thứ tự đọc nguồn phải giữ nguyên khi nối các batch lại. Batch cuối thiếu kích thước tối đa vẫn phải được trả nếu không rỗng.

### Bài 2

`81,1,0,0,1` hợp lệ, có thực nhận `-1`. `81,2,100,0,1` cũng hợp lệ và có khóa khác do `attempt=2`.

`101,1,100,120,1` bị loại với `REFUND_EXCEEDS_CAPTURED`. `102,1,100.0,0,1` bị loại với `INVALID_INTEGER: captured` theo cú pháp đã khai báo.

Ràng buộc phí không vượt tiền thu không nằm trong hợp đồng và sẽ loại sai các lượt không thu được tiền nhưng vẫn có phí.

### Bài 3

Có 140 lượt truyền vào, 110 lượt duy nhất và 30 bản sao giống nhau. Sau xử lý bản sao, kết quả vẫn là thu 8.600, hoàn 200, phí 110, thực nhận 8.290; có 100 đơn và 86 đơn đã thu theo định nghĩa của tình huống.

Bản ghi `81,2,100,0,2` có cùng khóa với một lượt đã biết nhưng khác phí. Nó hợp lệ ở cấp miền giá trị từng dòng, song là `CONFLICT` ở lớp kiểm soát khóa. Phải báo đối soát và giữ nguyên giá trị đã chấp nhận thay vì tự cộng thêm hoặc ghi đè.

Trong mô phỏng dừng tiến trình thật, bảng tra trong RAM không đủ để nhớ điều đã công bố. Cần phục hồi trạng thái theo manifest/commit; kết quả phân loại khóa của bài này là đầu vào cho việc đó.

### Bài 4

Kết quả của nhánh lỗi là 109 lượt, 100 đơn, 85 đơn đã thu và thực nhận 8.191.

Khóa mất là `(81, 2)`, mang `captured=100, refunded=0, fee=1`, đóng góp thực nhận 99. Do đó `8290 - 99 = 8191`. Đơn 81 vẫn còn lượt 1 nên số đơn vẫn là 100, nhưng không còn lượt nào có `captured > 0`, làm số đơn đã thu giảm một.

Mỗi dòng còn lại đều hợp lệ nên schema và kiểm tra miền giá trị không phát hiện tính thiếu đầy đủ. So tập khóa kỳ vọng với tập khóa quan sát ở cả hai chiều sẽ tìm được khóa mất và phát hiện cả trường hợp khóa thừa. Sau sửa, so lại ba khoản tiền theo từng khóa rồi đối chiếu các tổng chuẩn.

### Bài 5

Lần đọc thất bại ở cấp file; số lượng hiện có chỉ là thống kê phần đã quan sát. Ba batch đúng không chứng minh phần còn lại của nguồn đúng hoặc đầy đủ.

Các file tạm chưa thuộc tập công bố và không nên được đưa vào báo cáo như kết quả hoàn chỉnh. Cần lấy lại/đọc lại nguồn hoặc dùng cơ chế tiếp tục được kiểm soát, hoàn thành validation và đối soát cho đúng đơn vị nguồn, rồi công bố theo giao thức của pipeline.

Trả danh sách rỗng đã đánh đồng “không còn dữ liệu” với “không thể đọc dữ liệu còn lại”, khiến mất bản ghi có thể bị che giấu dưới một trạng thái thành công.
