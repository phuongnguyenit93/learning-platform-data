# Bàn giao lệnh chạy, dữ liệu mẫu, báo cáo chất lượng và trace hoặc ảnh lỗi đã lọc dữ liệu nhạy cảm

> **Trọng tâm bài học:** Bàn giao một tác vụ Python bằng lệnh có thể chạy lại, dữ liệu mẫu có hợp đồng, báo cáo có ngưỡng và bằng chứng gắn đúng lần chạy. **Nguyên tắc cốt lõi:** Tách việc thực thi hoàn tất khỏi chất lượng đạt, đồng thời chỉ chia sẻ dữ liệu tối thiểu đã kiểm tra cả trường lẫn giá trị.

## Mục tiêu học tập

- Thiết kế hợp đồng cho năm tệp bằng chứng, nêu mục đích và nội dung bị loại khỏi từng tệp.
- Chạy hai fixture độc lập và ghi nhận mã thoát thực tế để phân biệt chất lượng đạt, chất lượng không đạt và gói chưa hoàn chỉnh.
- Đối chiếu số dòng đã thấy, chấp nhận, bị loại và số lỗi; phát hiện báo cáo thiếu hoặc mâu thuẫn với trace.
- Lựa chọn trace sự kiện hoặc ảnh lỗi phù hợp với câu hỏi chẩn đoán, rồi kiểm tra bản chia sẻ bằng danh sách cho phép.
- Kiểm chứng manifest, danh sách tệp và hướng dẫn chạy trước khi bàn giao, không khẳng định vượt quá phạm vi đã kiểm tra.

Một tác vụ lấy dữ liệu web chưa thể coi là bàn giao xong chỉ vì máy của người viết đã tạo được một tệp JSON. Người nhận cần biết cách chạy lại, hiểu dữ liệu nào hợp lệ, nhận ra một lần chạy thất bại và có bằng chứng đủ để tìm lỗi mà không làm lộ thông tin riêng tư.

Trong ứng dụng Python, phần bàn giao này là một giao diện vận hành: đầu vào có hợp đồng, lệnh có mã thoát, đầu ra có lược đồ và bằng chứng có giới hạn chia sẻ. Nó áp dụng cho công cụ dòng lệnh, một job nền lấy dữ liệu theo lịch hoặc bước kiểm thử trình duyệt của dịch vụ web. Không đưa máy chủ WSGI/ASGI hay cơ sở dữ liệu vào gói bàn giao nếu việc tái hiện lỗi không cần chúng.

Bài này dùng hoàn toàn dữ liệu HTML giả lập nằm trong mã Python. Không gọi mạng, không mở website, không đăng nhập, không dùng cookie thật và không thực thi JavaScript. Các trường email, phiên làm việc trong fixture chỉ là chuỗi giả để minh họa việc loại bỏ dữ liệu. Ví dụ tạo **trace sự kiện ứng dụng dạng JSONL**, không tạo trace gốc của một công cụ điều khiển trình duyệt.

## 1. Xác định người nhận phải kiểm chứng được điều gì

Một gói bàn giao tốt trả lời được năm câu hỏi:

1. **Chạy ở đâu, bằng gì?** Phiên bản Python, phụ thuộc và thư mục làm việc nào được hỗ trợ?
2. **Chạy như thế nào?** Lệnh nào tạo đầu ra mới, mã thoát nào biểu thị dữ liệu không đạt?
3. **Đã xử lý dữ liệu nào?** Fixture nào, đơn vị giá nào, bản ghi nào bị loại và vì sao?
4. **Có thể tin đầu ra đến mức nào?** Báo cáo dựa trên tiêu chí gì; có giới hạn nào chưa kiểm tra?
5. **Tìm lỗi bằng bằng chứng nào?** Trace hoặc ảnh liên quan đến lần chạy nào, đã được lọc những gì?

Cần tách hai kết quả thường bị đánh đồng:

- **Thực thi hoàn tất:** chương trình đọc được nguồn, xử lý xong và ghi đủ các tệp bắt buộc.
- **Chất lượng đạt:** dữ liệu sau xử lý thỏa các ngưỡng đã thống nhất.

Một lần chạy có thể hoàn tất nhưng chất lượng không đạt. Không biến trường hợp đó thành thành công bằng cách chỉ xuất các dòng hợp lệ rồi bỏ qua số dòng bị loại.

### Hợp đồng đầu ra dùng trong bài

| Tệp | Mục đích | Nội dung không được đưa vào |
|---|---|---|
| `sample.json` | Mẫu dữ liệu công khai đã qua kiểm tra | Email, cookie, session, HTML gốc |
| `quality.json` | Tổng số dòng, tiêu chí đạt/rớt và mã lỗi | Giá trị thô gây lỗi, thông tin nhận dạng cá nhân |
| `events.sanitized.jsonl` | Trace theo thứ tự xử lý | Request/response đầy đủ, header, token, URL truy vấn |
| `run.json` | Cấu hình fixture, môi trường tối thiểu, mã thoát dự kiến | Đường dẫn home, toàn bộ biến môi trường, tên tài khoản |
| `manifest.sha256` | Đối chiếu byte của bốn tệp trên | Nội dung tệp, khóa hay bí mật |

Mã nguồn và hướng dẫn chạy được giao cùng các tệp này. Manifest chỉ giúp phát hiện nội dung thay đổi so với manifest đang có, không chứng minh người tạo là ai và không thay thế việc kiểm tra dữ liệu nhạy cảm.

### Luồng tạo gói và cửa bàn giao

```mermaid
flowchart TD
    A["Fixture HTML ngoại tuyến"] --> B["Trích xuất trường được phép"]
    B --> C["Kiểm tra lược đồ và số dòng"]
    C --> D["Tạo mẫu, báo cáo và trace tối thiểu"]
    D --> E["Ghi gói mới và manifest"]
    E --> F["Ghi nhận mã thoát thực tế"]
    F --> G["Soát giá trị nhạy cảm và tệp thừa"]
    G --> H{"Gói đủ và an toàn?"}
    H -- "Chưa" --> I["Giữ lại để sửa, không bàn giao"]
    H -- "Có" --> J["Bàn giao cùng trạng thái chất lượng và giới hạn"]
```

Cửa bàn giao không đòi mọi ca phải có chất lượng `PASS`: ca `invalid` cố ý `FAIL` vẫn là bằng chứng hữu ích nếu đủ tệp, đã lọc và được mô tả đúng. Lỗi ghi tệp hoặc phát hiện dữ liệu không được phép chia sẻ thì phải giữ gói lại, dù báo cáo bên trong ghi gì.

## 2. Chốt dữ liệu mẫu và tiêu chí chất lượng trước khi chạy

Ví dụ mô phỏng một danh sách sản phẩm phục vụ cho ứng dụng Python. Đầu ra công khai chỉ có bốn trường:

| Trường | Hợp đồng |
|---|---|
| `item_id` | Chuỗi `P` và ba chữ số; duy nhất trong một fixture |
| `name` | Chuỗi sau khi bỏ khoảng trắng hai đầu; dài từ 1 đến 80 ký tự |
| `price_vnd` | Số nguyên dương, tối đa chín chữ số; đơn vị đồng Việt Nam |
| `currency` | Luôn là `VND` |

Dùng số nguyên vì fixture này biểu diễn giá bằng đồng, không có phần lẻ. Đây không phải quy tắc cho mọi loại tiền tệ.

Hai ca độc lập:

- `clean`: hai sản phẩm hợp lệ, giá lần lượt `120000` và `85000` đồng.
- `invalid`: cũng hai sản phẩm đó, thêm một dòng có `data-price-vnd="unknown"`. Chương trình phải ghi nhận ba dòng đã thấy, chấp nhận hai dòng, loại một dòng và kết luận chất lượng `FAIL`.

Ngưỡng chất lượng của **fixture này** là không có dòng bị loại và có ít nhất hai dòng hợp lệ. Ngưỡng “hai dòng” là kỳ vọng của bộ mẫu, không phải tiêu chuẩn chung cho dữ liệu web. Với job thật, hãy thỏa thuận ngưỡng theo nguồn, mục đích sử dụng và ảnh hưởng của dữ liệu thiếu.

Mỗi dòng bị loại chỉ xuất số thứ tự và mã lỗi cố định. Không đưa nguyên giá trị lỗi vào thông báo để rồi mới cố che nó bằng biểu thức chính quy.

## 3. Sản phẩm mẫu: công cụ Python ngoại tuyến tự tạo gói bằng chứng

**Kịch bản đầu-cuối:** người viết cần giao cho người nhận một công cụ kiểm tra dữ liệu sản phẩm mà máy nhận không cần mạng hoặc thông tin đăng nhập. Đầu vào là fixture `products-v1` với hai ca độc lập ở mục 2; sản phẩm là mã nguồn dưới đây, lệnh chạy ở mục 4 và năm tệp bằng chứng của mỗi ca. Người nhận dùng mẫu, báo cáo và trace ở mục 5 để phân biệt hai kết luận chất lượng, rồi kiểm tra gói theo mục 6–7 trước khi nhận bàn giao.

Lưu đoạn sau thành `handoff_demo.py` trong một thư mục thực hành mới. Ví dụ dùng Python 3.10 trở lên và chỉ có thư viện chuẩn; không cần cài gói hay tải trình duyệt. Các lệnh ở phần sau là hướng dẫn để người học chạy, không phải tuyên bố rằng một lần chạy cụ thể đã được thực hiện.

Parser chỉ đọc thuộc tính của thẻ `article`. Nó không mô phỏng bố cục, JavaScript hoặc cơ chế chờ của trình duyệt. Điều đó giữ ví dụ tập trung vào hợp đồng bàn giao, kiểm tra dữ liệu và trace an toàn.

```python
import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

FIXTURE_VERSION = "products-v1"

BASE_HTML = """<!doctype html>
<html lang="vi"><body>
  <article data-kind="product" data-id="P001"
    data-name="Sổ mẫu" data-price-vnd="120000" data-currency="VND"
    data-customer-email="buyer@example.invalid"
    data-session="MOCK_SESSION_NOT_VALID"></article>
  <article data-kind="product" data-id="P002"
    data-name="Bút mẫu" data-price-vnd="85000" data-currency="VND">
  </article>
"""

BAD_HTML = """
  <article data-kind="product" data-id="P003"
    data-name="Túi mẫu" data-price-vnd="unknown" data-currency="VND"
    data-customer-email="other@example.invalid"></article>
"""


class ProductParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag != "article" or values.get("data-kind") != "product":
            return
        # Chỉ giữ các trường cần thiết ngay tại biên trích xuất.
        self.rows.append({
            "item_id": values.get("data-id") or "",
            "name": values.get("data-name") or "",
            "price": values.get("data-price-vnd") or "",
            "currency": values.get("data-currency") or "",
        })


def encode_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def evaluate(rows):
    accepted = []
    rejected = []
    events = [{"event": "parse_finished", "rows_seen": len(rows)}]
    seen_ids = set()

    for row_number, row in enumerate(rows, start=1):
        codes = []
        item_id = row["item_id"]
        name = row["name"].strip()
        price_text = row["price"]

        if re.fullmatch(r"P[0-9]{3}", item_id) is None:
            codes.append("INVALID_ID")
        elif item_id in seen_ids:
            codes.append("DUPLICATE_ID")
        else:
            # Xét trùng trên mọi ID đúng định dạng, kể cả dòng bị loại.
            seen_ids.add(item_id)

        if not 1 <= len(name) <= 80:
            codes.append("INVALID_NAME")

        valid_price = re.fullmatch(r"[0-9]{1,9}", price_text) is not None
        if not valid_price or int(price_text) <= 0:
            codes.append("INVALID_PRICE")

        if row["currency"] != "VND":
            codes.append("INVALID_CURRENCY")

        if codes:
            rejected.append({"row": row_number, "codes": codes})
            events.append({
                "event": "row_rejected",
                "row": row_number,
                "codes": codes,
            })
        else:
            accepted.append({
                "item_id": item_id,
                "name": name,
                "price_vnd": int(price_text),
                "currency": "VND",
            })
            events.append({"event": "row_accepted", "row": row_number})

    checks = {
        "no_rejected_rows": len(rejected) == 0,
        "at_least_two_accepted": len(accepted) >= 2,
        "all_rows_accounted_for": len(rows) == len(accepted) + len(rejected),
    }
    status = "PASS" if all(checks.values()) else "FAIL"
    report = {
        "schema_version": 1,
        "quality_status": status,
        "counts": {
            "rows_seen": len(rows),
            "rows_accepted": len(accepted),
            "rows_rejected": len(rejected),
            "issue_count": sum(len(row["codes"]) for row in rejected),
        },
        "thresholds": {"max_rejected": 0, "min_accepted": 2},
        "checks": checks,
        "rejections": rejected,
    }
    events.append({"event": "quality_finished", "quality_status": status})
    return accepted, report, events


def main():
    parser = argparse.ArgumentParser(description="Offline handoff fixture")
    parser.add_argument("--case", choices=("clean", "invalid"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    html = BASE_HTML + (BAD_HTML if args.case == "invalid" else "")
    html += "</body></html>"
    product_parser = ProductParser()
    product_parser.feed(html)
    product_parser.close()
    sample, report, events = evaluate(product_parser.rows)
    exit_code = 0 if report["quality_status"] == "PASS" else 1

    run = {
        "schema_version": 1,
        "fixture_version": FIXTURE_VERSION,
        "case": args.case,
        "source_mode": "embedded_offline_html",
        "python_version": ".".join(map(str, sys.version_info[:3])),
        "execution_status": "COMPLETED",
        "quality_status": report["quality_status"],
        "exit_code": exit_code,
    }
    payloads = {
        "sample.json": encode_json(sample),
        "quality.json": encode_json(report),
        "events.sanitized.jsonl": "".join(
            json.dumps(event, ensure_ascii=False) + "\n" for event in events
        ),
        "run.json": encode_json(run),
    }

    try:
        # Không trộn bằng chứng cũ và mới, không ghi đè thư mục đã có.
        args.out.mkdir(parents=True, exist_ok=False)
        for name, content in payloads.items():
            (args.out / name).write_bytes(content.encode("utf-8"))
        manifest = "".join(
            hashlib.sha256((args.out / name).read_bytes()).hexdigest()
            + "  " + name + "\n"
            for name in sorted(payloads)
        )
        (args.out / "manifest.sha256").write_bytes(manifest.encode("ascii"))
    except OSError:
        # Không in exception thô vì có thể chứa đường dẫn riêng tư.
        print("Không tạo đủ gói; kiểm tra thư mục mới và quyền ghi.", file=sys.stderr)
        return 2

    print(json.dumps({
        "execution_status": "COMPLETED",
        "quality_status": report["quality_status"],
        "exit_code": exit_code,
    }))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
```

### Những lựa chọn quan trọng trong mã

**Lọc theo danh sách cho phép ở hai chỗ.** Parser chỉ lấy bốn thuộc tính nghiệp vụ; bước tạo `sample` lại dựng một đối tượng mới với bốn khóa công khai. Trường email và phiên giả không được chuyển vào dữ liệu công khai. Trong ca thật, cần xem cả giá trị: trường được phép như `name` vẫn có thể chứa dữ liệu cá nhân. Ví dụ này chỉ cho phép tên sản phẩm giả đã biết.

**Trace được tạo từ các sự kiện nhỏ, không sao chép trạng thái thô.** Số dòng, tên sự kiện và mã lỗi cố định đủ để lần theo quyết định loại dòng. Không log `row`, `html`, `attrs`, toàn bộ `args` hoặc `os.environ`.

**Không trộn số dòng lỗi với số lỗi.** Một dòng có thể vừa sai giá vừa sai tiền tệ. Khi đó `rows_rejected` tăng một, còn `issue_count` tăng hai. Tổng dòng phải thỏa:

```text
rows_seen = rows_accepted + rows_rejected
```

**Thư mục mới là ranh giới của một lần chạy.** Nếu đường dẫn đầu ra đã tồn tại, chương trình trả `2`; nó không tự xóa dữ liệu cũ. Khi ghi gặp lỗi giữa chừng, có thể còn thư mục chưa đủ tệp. Không bàn giao thư mục ấy như gói hoàn chỉnh. Đoạn mẫu chưa triển khai giao dịch ghi tệp hoặc đổi tên thư mục tạm một cách nguyên tử.

**`run.json` không phải bằng chứng độc lập về việc tiến trình đã thoát.** Giá trị `exit_code` là kết quả mà chương trình dự định trả khi ghi xong. Người chạy vẫn phải ghi nhận mã thoát thực tế và kiểm tra manifest, vì tiến trình có thể bị dừng sau khi tạo một phần đầu ra.

## 4. Bàn giao lệnh chạy cùng kết quả kỳ vọng

### Tạo môi trường

Từ thư mục chứa `handoff_demo.py`, chọn trình thông dịch Python 3.10 trở lên. Các lệnh tạo môi trường sau không tải dữ liệu từ mạng:

```sh
python3 --version
python3 -m venv .venv
```

Trên hệ POSIX, gọi trực tiếp trình thông dịch trong môi trường:

```sh
.venv/bin/python --version
.venv/bin/python handoff_demo.py --help
.venv/bin/python handoff_demo.py --case clean --out out-clean-01
printf 'exit=%s\n' "$?"
.venv/bin/python handoff_demo.py --case invalid --out out-invalid-01
printf 'exit=%s\n' "$?"
```

Trên Windows PowerShell, nếu đã có Python qua lệnh `py`:

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe handoff_demo.py --help
.\.venv\Scripts\python.exe handoff_demo.py --case clean --out out-clean-01
"exit=$LASTEXITCODE"
.\.venv\Scripts\python.exe handoff_demo.py --case invalid --out out-invalid-01
"exit=$LASTEXITCODE"
```

Kiểm tra phiên bản thực tế trước khi chạy; `py -3` hoặc `python3` không tự bảo đảm là phiên bản tối thiểu đã yêu cầu. Ví dụ không có phụ thuộc bên ngoài nên không cần `pip install`. Với ứng dụng có phụ thuộc, gói bàn giao phải chỉ rõ tệp khóa, phiên bản trình quản lý gói và nguồn gói được phép; không mặc định rằng máy nhận được quyền truy cập Internet.

### Mã thoát và kết quả

| Trường hợp | Mã thoát | Diễn giải |
|---|---:|---|
| `clean`, đầu ra mới và ghi thành công | `0` | Thực thi hoàn tất, chất lượng đạt |
| `invalid`, đầu ra mới và ghi thành công | `1` | Thực thi hoàn tất, chất lượng không đạt; vẫn có gói bằng chứng |
| Sai cách gọi hoặc không ghi được đầu ra | `2` | Không có bảo đảm về gói hoàn chỉnh |

Các mã trên là hợp đồng của chương trình mẫu, không phải ý nghĩa mặc định của mọi CLI Python. Lỗi ngoài dự kiến có thể tạo hành vi khác; khi đó cần ghi nhận là sự cố thực thi, không suy ra chất lượng chỉ từ mã `1`.

Đọc mã thoát ngay sau lệnh chạy, trước khi chạy lệnh khác. Đừng dùng `|| true` để che lỗi trong quy trình bàn giao. Khi chạy lại, chọn tên thư mục mới, chẳng hạn `out-invalid-02`.

Kết quả **kỳ vọng**, dùng để tự đối chiếu:

| Ca | Đã thấy | Chấp nhận | Loại | Số lỗi | Chất lượng |
|---|---:|---:|---:|---:|---|
| `clean` | 2 | 2 | 0 | 0 | `PASS` |
| `invalid` | 3 | 2 | 1 | 1 | `FAIL` |

Dữ liệu công khai trong `sample.json` của cả hai ca đều là:

```json
[
  {"item_id": "P001", "name": "Sổ mẫu", "price_vnd": 120000, "currency": "VND"},
  {"item_id": "P002", "name": "Bút mẫu", "price_vnd": 85000, "currency": "VND"}
]
```

Sự giống nhau của hai tệp mẫu không làm hai lần chạy tương đương. Chính báo cáo và trace cho biết ca `invalid` có mất một dòng do dữ liệu không hợp lệ.

### Đối chiếu nội dung sau khi chuyển gói

Trên hệ có `sha256sum`, chạy trong đúng thư mục đầu ra:

```sh
(cd out-invalid-01 && sha256sum -c manifest.sha256)
```

Cần thấy cả bốn tệp đều được xác minh. Lệnh này kiểm tra các tệp được liệt kê, không phát hiện mọi tệp thừa. Đối chiếu thêm danh sách thư mục với hợp đồng đầu ra. Không đưa tệp debug, fixture thật, môi trường `.venv` hay toàn bộ thư mục làm việc vào bản nén.

Nếu không có công cụ kiểm tra SHA-256, dùng một công cụ tương đương sẵn có theo chính sách của nhóm, không bỏ qua bước kiểm tra. Tạo lại manifest sau bất kỳ chỉnh sửa hợp lệ nào đối với tệp bàn giao; không giữ checksum của bản chưa lọc.

## 5. Đọc báo cáo chất lượng và trace để chẩn đoán đúng

Với ca `invalid`, phần cốt lõi của `quality.json` phải cho thấy:

```json
{
  "quality_status": "FAIL",
  "counts": {
    "rows_seen": 3,
    "rows_accepted": 2,
    "rows_rejected": 1,
    "issue_count": 1
  },
  "thresholds": {"max_rejected": 0, "min_accepted": 2},
  "checks": {
    "no_rejected_rows": false,
    "at_least_two_accepted": true,
    "all_rows_accounted_for": true
  },
  "rejections": [{"row": 3, "codes": ["INVALID_PRICE"]}]
}
```

Đây là trích đoạn minh họa; tệp đầy đủ do chương trình tạo còn có `schema_version`. Không chỉ viết “đã lọc dữ liệu lỗi”. Người nhận phải biết ngưỡng nào không đạt và tác động của nó: hai dòng mẫu có thể dùng cho kiểm tra lược đồ, nhưng không được mô tả như một tập dữ liệu đầy đủ.

Trace của ca này có thứ tự logic:

```jsonl
{"event": "parse_finished", "rows_seen": 3}
{"event": "row_accepted", "row": 1}
{"event": "row_accepted", "row": 2}
{"event": "row_rejected", "row": 3, "codes": ["INVALID_PRICE"]}
{"event": "quality_finished", "quality_status": "FAIL"}
```

Số dòng ở đây là vị trí trong danh sách thẻ sản phẩm đã trích xuất, không phải số dòng trong HTML. Trace không có timestamp vì fixture chạy một luồng với thứ tự cố định; nó chỉ chứng minh chuỗi quyết định của ví dụ, không dùng để đo độ trễ.

Trong job nền nhiều tác vụ, cần thêm định danh lần chạy và định danh tác vụ an toàn để ghép sự kiện. Không dùng email, token hay URL đầy đủ làm định danh. Một báo cáo phải chỉ rõ tập sự kiện nào thuộc về nó; không ghép trace của lần thử lại với báo cáo của lần chạy trước.

### Báo cáo đạt không có nghĩa là kiểm tra được mọi thứ

Bộ mẫu kiểm tra lược đồ, giá, trùng ID và số dòng. Nó không kiểm tra độ mới của dữ liệu, sự đúng đắn của giá so với nguồn ngoài, bố cục trang hoặc tính đúng của một thao tác trình duyệt. Không dùng kết quả `PASS` để khẳng định các điều ngoài phạm vi đã đo.

Một báo cáo chất lượng cho tác vụ thực cần nêu thêm những chiều có liên quan, chẳng hạn tỉ lệ thiếu trường bắt buộc, phạm vi ngày dữ liệu, số trang đã xử lý so với kế hoạch và số lần thử lại. Định nghĩa mẫu số rõ ràng: “98% hợp lệ trong 100 dòng đã đọc” không có nghĩa là đã đọc đủ toàn bộ nguồn.

## 6. Chọn trace hoặc ảnh lỗi và lọc trước khi chia sẻ

Bằng chứng phải giúp trả lời một câu hỏi cụ thể. Không thu thập mọi thứ chỉ vì công cụ có nút xuất trace.

| Câu hỏi cần trả lời | Bằng chứng ưu tiên |
|---|---|
| Dòng nào bị loại, quy tắc nào bị vi phạm? | Trace sự kiện đã giới hạn trường và báo cáo chất lượng |
| Phần tử có hiển thị trên trang mẫu không? | Ảnh vùng liên quan của fixture ngoại tuyến |
| Chuỗi thao tác nào đi đến trạng thái lỗi? | Trace trình duyệt trong môi trường mẫu, nếu kiểm tra được toàn bộ nội dung trước khi phát hành |
| Bí mật có xuất hiện trong một lần chạy thật không? | Không phát tán bản gốc; xử lý theo quy trình bảo mật và tái hiện bằng dữ liệu giả |

### Trace sự kiện ứng dụng không phải trace trình duyệt

Tệp JSONL ở trên không chứa DOM snapshot, ảnh, network log hay trạng thái trình duyệt. Nó thích hợp để bàn giao lỗi kiểm tra dữ liệu. Nếu sự cố nằm ở việc chờ phần tử hoặc tương tác giao diện, tệp này không đủ để khẳng định nguyên nhân.

Trace gốc của công cụ trình duyệt có thể chứa nhiều lớp dữ liệu: URL và query string, header, cookie, body, DOM, ảnh chụp, dữ liệu lưu trữ và tệp đính kèm. Xóa một chuỗi trong log hiển thị không đồng nghĩa đã xóa mọi bản sao trong gói trace. Không khẳng định một gói trace đã an toàn chỉ vì tên tệp có hậu tố `sanitized`.

Nếu không kiểm tra được cấu trúc trace, hãy giữ nó trong nơi truy cập hạn chế theo chính sách của nhóm, không đưa vào gói bàn giao phổ thông. Tái hiện lỗi bằng fixture ngoại tuyến, rồi bàn giao trace tối thiểu hoặc ảnh đã lọc. Không gửi đường dẫn đến bản gốc cho đối tượng không được phép xem bản gốc.

### Quy trình lọc có thể kiểm chứng

1. **Giảm dữ liệu từ nguồn.** Dùng tài khoản mẫu hoặc fixture; không đưa bí mật vào môi trường chỉ để thử xem bộ lọc có hoạt động không.
2. **Dựng bản chia sẻ từ danh sách cho phép.** Với log có cấu trúc, chỉ phát các khóa cần thiết và kiểm tra giá trị của chúng. Không dựa duy nhất vào việc thay các mẫu chuỗi trông giống token.
3. **Không giữ giá trị lỗi nguyên văn.** Thay bằng mã như `INVALID_PRICE`, số thứ tự nội bộ hoặc nhãn cố định. Thông báo lỗi và stack trace cũng có thể chứa URL, đường dẫn và dữ liệu đầu vào.
4. **Xử lý riêng nội dung hình ảnh.** Chỉ giữ vùng cần chẩn đoán; loại bỏ thông tin nhận dạng và vùng riêng tư. Mở tệp ảnh xuất cuối cùng để kiểm tra bằng mắt.
5. **Kiểm tra chính gói cuối.** Danh sách tệp, nội dung JSON/JSONL, tên tệp, chú thích và phần mô tả gửi kèm đều thuộc phạm vi lọc.
6. **Tạo checksum sau khi lọc.** Bản đã kiểm tra và bản được chuyển phải là cùng tập byte.

Tìm chuỗi như `@`, `Authorization`, `Cookie`, `token`, `session`, đường dẫn home hoặc query string có thể hỗ trợ phát hiện sót, nhưng kết quả “không tìm thấy” không chứng minh hết dữ liệu nhạy cảm. Ngược lại, tên khóa dùng để mô tả kiểm thử có thể làm bộ dò báo động dù không chứa bí mật. Cần xem cả nội dung và ngữ cảnh.

### Khi bàn giao ảnh lỗi

Một ảnh hữu ích cần tên ca, bước lỗi và mô tả ngắn về điều đáng quan sát. Ví dụ: `invalid-price-step-03.redacted.png`, mô tả “thẻ sản phẩm thứ ba trong fixture thiếu giá hợp lệ”. Không đặt email, mã khách hàng hoặc URL riêng trong tên ảnh.

Nếu dùng công cụ biên tập, phải xuất ảnh raster đã loại bỏ nội dung ở vùng nhạy cảm, không chỉ đặt một lớp hình chữ nhật có thể gỡ bỏ trong tệp chỉnh sửa. Không dùng làm mờ hoặc pixel hóa như bảo đảm an toàn. Kiểm tra cả thumbnail, metadata và các bản ảnh phụ nếu định dạng hoặc công cụ xuất có tạo chúng. Chỉ giao bản đã kiểm tra, không kèm ảnh gốc, tệp dự án nhiều lớp hoặc video gốc.

Với fixture trong bài, trace sự kiện đã đủ cho lỗi `INVALID_PRICE`; không cần tạo thêm ảnh cho đủ số lượng. Bằng chứng ít nhưng trả lời đúng câu hỏi tốt hơn một thư mục ảnh không gắn với báo cáo.

## 7. Đóng gói để người khác thật sự chạy lại được

Cấu trúc đề xuất sau khi người học đã chạy và kiểm tra:

```text
handoff-products-v1/
├── HANDOFF.md
├── handoff_demo.py
└── evidence/
    ├── clean/
    │   ├── sample.json
    │   ├── quality.json
    │   ├── events.sanitized.jsonl
    │   ├── run.json
    │   └── manifest.sha256
    └── invalid/
        ├── sample.json
        ├── quality.json
        ├── events.sanitized.jsonl
        ├── run.json
        └── manifest.sha256
```

Đây là cấu trúc đích để đóng gói, không phải thư mục mà đoạn mã tự tạo nguyên cây. Chương trình tạo năm tệp trong đúng `--out`; người bàn giao chọn các tệp đã kiểm tra để đưa vào `evidence`. Bản nguồn và hướng dẫn cũng cần được quản lý phiên bản. Manifest mẫu chỉ bao phủ bốn tệp bằng chứng; muốn kiểm tra toàn gói thì thêm manifest cấp gói sau khi mọi nội dung đã ổn định, không đưa manifest vào chính danh sách hash của nó.

### Nội dung tối thiểu của `HANDOFF.md`

Không cần một bản hướng dẫn dài; cần một bản đủ chính xác. Có thể dùng mẫu sau và điền thông tin thực tế sau khi chạy:

```text
Mục đích: Tái hiện kiểm tra chất lượng dữ liệu sản phẩm từ HTML mẫu ngoại tuyến.
Bản mã: <commit hoặc định danh phiên bản được giao>
Môi trường đã kiểm tra: <phiên bản Python thực tế, hệ điều hành tối thiểu cần biết>
Phụ thuộc: thư viện chuẩn; không cần mạng, thông tin đăng nhập hay trình duyệt.
Fixture: products-v1; hai ca clean và invalid độc lập.
Đơn vị: price_vnd là số nguyên đồng Việt Nam.

Lệnh clean: <lệnh chính xác, dùng thư mục đầu ra mới>
Lệnh invalid: <lệnh chính xác, dùng thư mục đầu ra mới>
Mã thoát thực tế: <ghi riêng từng ca>
Kết quả quan sát: <số dòng và trạng thái đọc từ báo cáo từng ca>

Ngưỡng: không có dòng bị loại; ít nhất hai dòng hợp lệ trong bộ mẫu.
Bằng chứng: <đường dẫn tương đối đến quality, run, trace và manifest>
Lọc dữ liệu: fixture giả; chỉ giữ trường công khai và mã lỗi cố định.
Kiểm tra trước khi gửi: <người hoặc vai trò kiểm tra, thời điểm, phạm vi>
Giới hạn: không kiểm thử mạng, JavaScript, bố cục hay trình duyệt thật.
Vấn đề còn lại: <nếu có; không che giấu ca FAIL có chủ đích>
```

Phân biệt “kết quả kỳ vọng” với “kết quả quan sát”. Không điền mẫu bằng những con số dự đoán rồi gọi đó là biên bản đã chạy. Khi chưa chạy trên hệ điều hành của người nhận, nói rõ chưa xác minh ở môi trường ấy.

### Cửa kiểm tra trước khi nhận bàn giao

Người nhận có thể dùng danh sách ngắn sau:

- Lệnh chạy không dựa vào đường dẫn tuyệt đối của máy người viết hay trạng thái đăng nhập sẵn.
- Có bản mã và fixture tương ứng; có phiên bản Python thực tế và phụ thuộc cần thiết.
- Hai ca ghi vào hai thư mục riêng; `invalid` được ghi nhận là chất lượng không đạt.
- Số liệu giữa `run.json`, `quality.json`, trace và mã thoát thực tế không mâu thuẫn.
- Manifest kiểm tra được; danh sách tệp không chứa bản gốc chưa lọc hoặc tệp thừa.
- Bằng chứng trả lời được lỗi nào xảy ra, không phát tán dữ liệu để người nhận tự tìm.
- Các giới hạn đã nêu không bị biến thành lời khẳng định vượt quá phạm vi kiểm thử.

Nếu trace bị thiếu, đừng lấy ảnh từ lần chạy khác để lấp chỗ trống. Nếu checksum sai, xác định bản nào là bản được phê duyệt trước khi tạo lại manifest. Nếu phát hiện dữ liệu nhạy cảm, ngừng chia sẻ bản ấy và thay bằng gói đã lọc; không chỉ đổi tên tệp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy `sample.json` có hai dòng nên ghi cả hai ca là thành công | Mẫu chỉ chứa dòng hợp lệ; một dòng bị loại trong `invalid` bị che khuất nếu không đọc báo cáo | Đối chiếu `quality_status`, `no_rejected_rows`, tổng dòng và mã thoát thực tế. Ghi `invalid`: thực thi hoàn tất, chất lượng `FAIL`, không sửa ngưỡng để ép đạt |
| Chạy lệnh kiểm tra khác rồi mới đọc `$?` hoặc `$LASTEXITCODE` | Giá trị có thể đã thuộc lệnh sau, làm biên bản ghi nhầm mã thoát | Đọc hoặc lưu mã ngay sau từng lần chạy. Với mã `1`, xác nhận có báo cáo đầy đủ thay vì mặc định mọi lỗi tiến trình đều là lỗi chất lượng |
| Dùng lại thư mục đầu ra cũ hoặc trộn trace từ ca khác | Ví dụ từ chối thư mục đã có; việc tự chép đè còn làm mất liên hệ giữa mã, fixture và bằng chứng | Chọn thư mục mới cho mỗi lần chạy, giữ từng bộ năm tệp cùng nhau. Với mã `2` hoặc gói thiếu tệp, không lấy bằng chứng cũ để lấp vào |
| Đưa `attrs`, HTML, exception thô hoặc toàn bộ biến môi trường vào log để tìm lỗi | Trạng thái thô có thể mang giá trị riêng tư mà bước lọc sau bỏ sót | Dựng sự kiện từ tên cố định, số thứ tự và mã lỗi; chỉ xuất các khóa công khai. Soát cả giá trị trong khóa được phép như `name`, không chỉ kiểm tra tên khóa |
| Coi `rows_rejected` là tổng số lỗi | Một dòng có thể vi phạm nhiều quy tắc, nên báo cáo bị diễn giải sai | Đếm dòng một lần trong `rows_rejected`, cộng độ dài danh sách mã trong `issue_count`. Dòng trùng `P002` và giá `unknown` tạo một dòng bị loại nhưng hai lỗi |
| Thấy checksum đúng hoặc hậu tố `sanitized` thì bỏ kiểm tra nội dung | Hash không chứng minh dữ liệu an toàn và không phát hiện tệp thừa; tên tệp không xác nhận đã lọc | Kiểm tra danh sách tệp, khóa và giá trị trước; tạo manifest sau khi lọc, xác minh lại sau khi chuyển. Nếu hash sai, xác định bản được phê duyệt thay vì chỉ tạo hash mới để hết cảnh báo |
| Dùng JSONL để kết luận lỗi hiển thị, hoặc gửi trace/ảnh gốc để người nhận tự xem | Trace sự kiện không có trạng thái giao diện; trace trình duyệt và ảnh có thể chứa dữ liệu ngoài phạm vi chia sẻ | Chọn bằng chứng theo câu hỏi. Với lỗi giao diện, dùng fixture ngoại tuyến và bản ảnh xuất cuối đã kiểm tra; không giao bản gốc, lớp chỉnh sửa hay trace chưa kiểm tra được toàn bộ |

## Bài thực hành

Mỗi bài bắt đầu từ bản mã mẫu ban đầu chưa sửa, trong thư mục thực hành riêng; không phụ thuộc vào kết quả bài trước. Chỉ dùng các fixture giả trong bài, không gọi mạng hoặc đưa dữ liệu thật vào mã.

1. **Chạy và lập bảng kết quả.** Đầu vào: mã mẫu nguyên bản, Python từ 3.10 và hai thư mục đầu ra mới `b1-clean`, `b1-invalid`. Chạy hai ca, ghi mã thoát ngay sau mỗi lệnh. Đầu ra: bảng riêng cho từng ca gồm mã thực tế, bốn số đếm, trạng thái chất lượng và tiêu chí khiến `invalid` không đạt. Tách cột kỳ vọng và quan sát; nếu chưa chạy, không điền cột quan sát.
2. **Kiểm chứng gói và diễn giải mẫu.** Đầu vào: hai gói mới tạo từ mã nguyên bản, ca `clean` và `invalid`, cùng hợp đồng năm tệp ở mục 1. Kiểm tra bốn tệp được liệt kê trong từng manifest bằng công cụ SHA-256 sẵn có; đối chiếu thêm danh sách thư mục. Đầu ra: kết quả kiểm tra từng manifest, danh sách tệp thực tế và giải thích vì sao hai mẫu công khai giống nhau nhưng kết luận chất lượng khác nhau. Nếu có tệp thừa, nêu quyết định giữ lại hay loại khỏi bản chia sẻ.
3. **Một dòng có nhiều lỗi.** Đầu vào: bản sao riêng của mã nguyên bản; chỉ đổi ID trong `BAD_HTML` từ `P003` thành `P002`, giữ giá `unknown`. Dự đoán số đếm trước khi chạy ca `invalid` vào thư mục mới. Đầu ra: bốn số đếm, mã lỗi của dòng thứ ba, trạng thái và mã thoát; giải thích quy tắc trùng ID áp dụng thế nào.
4. **Rà soát dữ liệu giả được phép chia sẻ.** Đầu vào: mã nguyên bản và một gói `invalid` mới; ba dấu dò là `buyer@example.invalid`, `other@example.invalid`, `MOCK_SESSION_NOT_VALID`. Tìm từng chuỗi trong mã nguồn và trong năm tệp bằng chứng, sau đó xem khóa và giá trị của JSON/JSONL. Đầu ra: bảng nguồn/tệp bằng chứng, kết quả xuất hiện và quyết định chia sẻ; chỉ rõ vì sao không tìm thấy ba chuỗi vẫn chưa đủ để chứng nhận an toàn. Nêu cách xử lý nếu một dấu dò xuất hiện trong bằng chứng, không chèn thêm dữ liệu thật để thử bộ lọc.
5. **Soạn bản bàn giao có thể nghiệm thu.** Đầu vào: mã nguyên bản, hai ca độc lập và mẫu `HANDOFF.md` ở mục 7. Tạo hai gói riêng để ghi nhận môi trường và kết quả thực tế của chính bài này. Đầu ra: bản `HANDOFF.md` có lệnh chính xác, phiên bản mã và Python, số đếm, mã thoát, đường dẫn tương đối đến bằng chứng, phạm vi lọc và giới hạn. Nêu quyết định khi có lỗi ghi khiến thư mục thiếu một tệp; không dựng kết quả quan sát từ bảng kỳ vọng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bảng kỳ vọng:** `clean`: mã `0`, đã thấy/chấp nhận/loại/số lỗi là `2/2/0/0`, chất lượng `PASS`; `invalid`: mã `1`, các số là `3/2/1/1`, chất lượng `FAIL`. Ca sau không đạt `no_rejected_rows` do `INVALID_PRICE` ở dòng 3; hai kiểm tra còn lại đạt. Đây chỉ là kỳ vọng để đối chiếu với lần chạy thực tế. Nếu chưa chạy hoặc ghi tệp lỗi, không ghi những số này thành kết quả đã quan sát.
2. Mỗi manifest phải xác minh bốn tên: `sample.json`, `quality.json`, `events.sanitized.jsonl`, `run.json`; bản thân `manifest.sha256` là tệp thứ năm trong thư mục, không tự hash chính nó. Trên hệ có công cụ tương ứng, dùng `sha256sum -c manifest.sha256` từ từng thư mục đầu ra. Danh sách gói mẫu phải có đúng năm tệp đã quy định, nên một tệp debug thừa phải được giữ ngoài bản chia sẻ và kiểm tra riêng. Hai mẫu chỉ có `P001` và `P002` vì bước xuất chỉ nhận dòng hợp lệ; báo cáo `invalid` vẫn ghi nhận dòng thứ ba bị loại, nên không thể suy chất lượng từ mẫu hoặc từ checksum.
3. Kỳ vọng `rows_seen=3`, `rows_accepted=2`, `rows_rejected=1`, `issue_count=2`; dòng 3 có `DUPLICATE_ID` rồi `INVALID_PRICE`, chất lượng `FAIL`, mã thoát `1` nếu ghi đủ gói. `P002` đã được ghi vào tập ID ở dòng thứ hai nên dòng thứ ba vi phạm tính duy nhất. Một dòng có hai mã vẫn chỉ được tính là một dòng bị loại; mã giữ ID đúng định dạng kể cả khi dòng sở hữu ID đó bị loại do quy tắc khác.
4. Ba chuỗi có mặt trong mã nguồn fixture có chủ đích, nhưng không được có trong năm tệp bằng chứng. Việc giữ chuỗi giả trong mã nguồn chỉ được chấp nhận sau khi xác nhận chúng đúng là dữ liệu mẫu, không phải thông tin đăng nhập hay hồ sơ thật. Bảng rà soát cần ghi riêng hai phạm vi này. Nếu dấu dò lọt vào bằng chứng, giữ gói lại, sửa chỗ xuất dữ liệu và tạo lại gói mới rồi kiểm tra lại. Không tìm thấy dấu dò không chứng minh an toàn vì dữ liệu riêng tư có thể mang hình thức khác hoặc nằm trong trường được phép; cần đọc cả cấu trúc lẫn giá trị và kiểm tra tệp thừa.
5. Bản đạt phải dùng môi trường và mã thoát thực tế của người làm, nêu `products-v1`, hai ca riêng, đơn vị VND và ngưỡng không có dòng bị loại/ít nhất hai dòng hợp lệ. Các đường dẫn phải trỏ đúng báo cáo, run, trace và manifest đã kiểm tra, không phụ thuộc thư mục home của người viết. Ghi rõ trace là JSONL sự kiện ứng dụng, không chứng minh JavaScript, bố cục hay trạng thái trình duyệt. Khi ghi thiếu tệp, đánh dấu sự cố thực thi và chưa nhận bàn giao, giữ thư mục thiếu ra ngoài gói phát hành rồi chạy vào thư mục mới sau khi sửa nguyên nhân; không lấy tệp từ lần chạy khác hoặc che ca `FAIL` có chủ đích.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thực thi hoàn tất” và “chất lượng đạt” cần là hai kết luận riêng?
2. Vì sao mã thoát dự kiến trong `run.json` không thay thế mã thoát thực tế của tiến trình?
3. Nếu thay một byte trong báo cáo sau khi tạo manifest, việc xác minh hash sẽ nói được điều gì và không nói được điều gì?
4. Vì sao lọc theo tên khóa chưa đủ khi khóa `name` nằm trong danh sách cho phép?
5. Trace JSONL sự kiện ứng dụng khác trace gốc của công cụ trình duyệt ở phạm vi bằng chứng nào?
6. Khi nào cần ảnh lỗi thay cho hoặc bổ sung trace, và cần kiểm tra gì ở bản ảnh được gửi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chương trình có thể đọc, xử lý và ghi đủ gói nhưng phát hiện dữ liệu không đạt ngưỡng. Tách hai kết luận giúp người nhận biết nên sửa dữ liệu hay sửa môi trường/thao tác thực thi, thay vì coi mọi đầu ra được ghi là đạt chất lượng.
2. `run.json` được chuẩn bị trước khi chương trình trả về; tiến trình còn có thể bị dừng hoặc lỗi ghi. Chỉ người chạy ghi nhận ngay sau lệnh mới xác định mã thoát thực tế, rồi đối chiếu nó với độ đầy đủ của gói.
3. Hash không còn khớp cho biết byte hiện có khác byte được manifest đại diện. Nó không xác định ai sửa, bản nào được phê duyệt hay dữ liệu có nhạy cảm không; vì vậy phải tìm nguyên nhân trước khi quyết định tạo lại manifest.
4. Tên trường chỉ mô tả vai trò dự kiến, không ràng buộc mọi giá trị bên trong. Một tên sản phẩm có thể chứa nội dung riêng tư ngoài mẫu đã biết; cần chính sách cho giá trị, dữ liệu giả phù hợp và rà soát bản cuối, không chỉ loại vài khóa bị cấm.
5. JSONL trong bài chỉ ghi các quyết định kiểm tra theo thứ tự, không có DOM, ảnh hoặc mạng. Trace trình duyệt có thể cung cấp các lớp đó và cũng mang rủi ro chia sẻ lớn hơn; không dùng loại thứ nhất để khẳng định trạng thái giao diện hoặc mặc định loại thứ hai đã được lọc.
6. Cần ảnh khi câu hỏi chẩn đoán phụ thuộc trạng thái nhìn thấy, chẳng hạn vùng hiển thị của fixture; lỗi `INVALID_PRICE` trong bài đã có báo cáo và trace đủ dùng. Nếu giao ảnh, chỉ giữ vùng liên quan, loại bỏ nội dung nhạy cảm trong bản raster xuất cuối, mở lại để kiểm tra cả tên tệp, metadata và bản phụ; không kèm ảnh gốc hay tệp nhiều lớp.

</details>

## Checklist trước khi xuất bản

- [ ] Có phiên bản mã, fixture `products-v1` và phiên bản Python thực tế từ 3.10; phụ thuộc thư viện chuẩn được nêu rõ.
- [ ] Lệnh chạy có thư mục làm việc và đầu ra mới cho từng ca; không đòi mạng, website thật hoặc thông tin đăng nhập.
- [ ] Mã thoát thực tế được ghi ngay sau từng lệnh, tách khỏi mã dự kiến trong `run.json` và bảng kỳ vọng.
- [ ] Báo cáo có đủ bốn số đếm, ngưỡng, các kiểm tra và lý do loại; tổng dòng thỏa đã thấy bằng chấp nhận cộng bị loại.
- [ ] Ca `invalid` được ghi nhận `FAIL` có chủ đích; không mô tả hai dòng mẫu là toàn bộ dữ liệu đầu vào.
- [ ] Sample, quality, run và trace thuộc đúng cùng ca/lần chạy; trace được gọi đúng là sự kiện ứng dụng, không phải trace trình duyệt.
- [ ] Đã kiểm tra cả khóa và giá trị, tên tệp, mô tả gửi kèm; ba dấu dò giả không lọt vào bằng chứng, và không dùng riêng kết quả dò chuỗi làm chứng nhận an toàn.
- [ ] Thư mục bằng chứng có đúng năm tệp đã quy định; không chứa debug thừa, môi trường `.venv`, dữ liệu thật hay bản gốc chưa lọc.
- [ ] Manifest được tạo sau khi nội dung ổn định và đã lọc; xác minh đủ bốn tệp sau khi chuyển, điều tra mọi checksum sai trước khi phát hành.
- [ ] Nếu có ảnh, bản xuất cuối đã được mở kiểm tra, không có lớp có thể gỡ, ảnh gốc hoặc metadata riêng tư; nếu không có ảnh thì trace đã đủ trả lời câu hỏi lỗi.
- [ ] `HANDOFF.md` dùng đường dẫn tương đối đúng, ghi rõ điều đã quan sát, điều chưa chạy/kiểm thử và không nhận bàn giao thư mục thiếu tệp do lỗi ghi.

## Tổng kết

Gói bàn giao phải giúp người nhận chạy lại và kết luận đúng, kể cả khi kết luận là `FAIL`. Lệnh rõ, dữ liệu tối thiểu, báo cáo có ngưỡng và bằng chứng đã lọc quan trọng hơn việc gom thật nhiều tệp đầu ra.

## Tài liệu tham khảo

- [Python: venv](https://docs.python.org/3/library/venv.html): tra cách tạo môi trường ảo và vị trí trình thông dịch để viết lệnh tái chạy rõ ràng.
- [Python: argparse](https://docs.python.org/3/library/argparse.html): tra hợp đồng tham số, thông báo trợ giúp và xử lý lỗi cách gọi của CLI; các mã chất lượng trong bài do ứng dụng tự quy định.
- [Python: hashlib](https://docs.python.org/3/library/hashlib.html): tra cách tính SHA-256 trên byte, làm cơ sở đối chiếu tệp bằng chứng bằng manifest.
- [Playwright for Python: Trace Viewer](https://playwright.dev/python/docs/trace-viewer): tra phạm vi thông tin của trace trình duyệt như thao tác, snapshot và mạng để phân biệt với JSONL tối thiểu trong bài; không dùng tài liệu này như chứng nhận trace đã loại dữ liệu nhạy cảm.
