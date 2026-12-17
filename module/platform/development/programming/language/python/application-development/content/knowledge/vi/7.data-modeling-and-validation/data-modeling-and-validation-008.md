# Quản lý thay đổi schema và duy trì tương thích với dữ liệu cũ

> **Trọng tâm bài học:** Quản lý schema là giữ đúng cấu trúc và ý nghĩa dữ liệu khi bộ đọc, bộ ghi và dữ liệu lịch sử có vòng đời khác nhau. **Nguyên tắc cốt lõi:** Triển khai khả năng đọc trước khi bật định dạng ghi mới, chuyển đổi có kiểm chứng và chỉ xóa cấu trúc cũ khi hết mọi phụ thuộc cùng cửa sổ rollback.

## Mục tiêu học tập

- Phân biệt tương thích ngược, tương thích xuôi và các hợp đồng tại biên API, cơ sở dữ liệu, hàng đợi, tệp CLI.
- Phân loại rủi ro của thay đổi tên, kiểu, đơn vị, trường bắt buộc và chính sách trường lạ.
- Cài đặt bộ đọc v1/v2 ánh xạ về một mô hình Python, bảo toàn tiền tệ và không sửa payload nguồn.
- Thiết kế trình tự expand–migrate–contract có nguồn sự thật, đối soát và điều kiện chuyển bước rõ ràng.
- Kiểm chứng khả năng chạy lại, dữ liệu biên và đường rollback bằng fixture cùng tiêu chí nghiệm thu cụ thể.

Một ứng dụng Python không chỉ làm việc với dữ liệu vừa được tạo ra. Công cụ dòng lệnh có thể mở một tệp cấu hình từ năm trước; dịch vụ web đọc các hàng đã tồn tại qua nhiều đợt phát hành; tác vụ nền nhận thông điệp được ghi vào hàng đợi trước lúc triển khai. Vì vậy, đổi một lớp dữ liệu và cho toàn bộ kiểm thử hiện tại chạy qua chưa đủ để kết luận rằng một thay đổi schema là an toàn.

**Schema là hợp đồng về cấu trúc và ý nghĩa của dữ liệu.** Nó bao gồm tên trường, kiểu dữ liệu, trường bắt buộc, giá trị được phép, đơn vị, quy tắc về `null`, và quan hệ giữa các trường. Quản lý thay đổi schema là quản lý cả hợp đồng này lẫn quá trình các phiên bản ứng dụng cùng tồn tại.

Bài học này trình bày cách phân loại thay đổi, đọc dữ liệu cũ vào mô hình hiện tại, triển khai theo nhiều bước và kiểm chứng rằng dữ liệu không mất ý nghĩa. Các ví dụ hướng đến ứng dụng Python có API, cơ sở dữ liệu và tác vụ nền; cùng nguyên tắc có thể áp dụng cho tệp JSON của một công cụ dòng lệnh.

## 1. Xác định những hợp đồng đang thay đổi

Trong một hệ thống, thường tồn tại đồng thời nhiều schema:

| Nơi dữ liệu đi qua | Ví dụ về hợp đồng | Ai có thể còn dùng phiên bản cũ? |
|---|---|---|
| Tệp hoặc bản sao lưu | JSON, CSV, tệp cấu hình | CLI chưa cập nhật, bản sao lưu nhiều tháng trước |
| API | Request, response, tham số truy vấn | Ứng dụng khách, tích hợp của đối tác |
| Cơ sở dữ liệu | Cột, kiểu, `NOT NULL`, khóa ngoại, ràng buộc duy nhất | Tiến trình web, worker, tác vụ bảo trì |
| Hàng đợi hoặc nhật ký sự kiện | Payload và phiên bản thông điệp | Consumer chạy lệch phiên bản, cơ chế phát lại |
| Bộ nhớ đệm | Giá trị đã tuần tự hóa, cách đặt khóa | Các tiến trình đang chạy và mục cache chưa hết hạn |
| Mô hình Python trong bộ nhớ | Dataclass, mô hình xác thực, đối tượng nghiệp vụ | Các mô-đun nội bộ và mã mở rộng |

Đổi tên một thuộc tính Python không tự đổi cột trong cơ sở dữ liệu. Thêm alias trong bộ xác thực không khiến khách hàng cũ hiểu response mới. Chạy migration cơ sở dữ liệu cũng không cập nhật thông điệp đang chờ trong hàng đợi.

Trước khi sửa, lập một bản đồ nhỏ:

```text
Nguồn dữ liệu -> bộ đọc -> chuyển đổi -> mô hình nghiệp vụ -> bộ ghi -> nơi lưu/nhận
```

Với mỗi mũi tên, ghi rõ ai sở hữu nó, phiên bản nào đang chạy và dữ liệu có thể tồn tại bao lâu. Không bỏ qua script xuất báo cáo hoặc công cụ quản trị chỉ vì chúng không nằm trong dịch vụ web chính.

### Tương thích có hướng

Để tránh cách hiểu khác nhau về thuật ngữ, trong bài này:

- **Đọc tương thích ngược:** bộ đọc mới đọc đúng dữ liệu do bộ ghi cũ tạo ra.
- **Đọc tương thích xuôi:** bộ đọc cũ đọc đúng dữ liệu do bộ ghi mới tạo ra.
- **Tương thích hai chiều:** cả hai quan hệ trên đều được đáp ứng trong phạm vi đã cam kết.

“Đọc đúng” không chỉ là không phát sinh ngoại lệ. Nếu một giá trị `1250` trước đây có nghĩa là 12,50 USD nhưng bị đọc thành 1.250 USD thì hệ thống đã hỏng hợp đồng, dù kiểu dữ liệu vẫn là số nguyên.

| Bộ đọc | Dữ liệu cũ | Dữ liệu mới |
|---|---|---|
| Phiên bản cũ | Đường chạy hiện có | Phải kiểm chứng riêng; thường không tự tương thích |
| Phiên bản mới | Phải có hỗ trợ hoặc chuyển đổi | Đường chạy đích |

Ma trận này phải được xét cho từng consumer, không chỉ một thư viện mô hình dùng chung.

## 2. Phân loại thay đổi theo rủi ro thực tế

Không có quy tắc “thêm trường luôn an toàn” đúng cho mọi hệ thống. Một bộ đọc từ chối trường lạ sẽ hỏng ngay khi nhận payload có trường mới, dù trường đó là tùy chọn đối với bộ đọc mới.

| Thay đổi | Rủi ro với dữ liệu cũ | Hướng xử lý thường dùng |
|---|---|---|
| Thêm trường tùy chọn | Bộ đọc cũ có thể từ chối trường lạ | Kiểm tra chính sách trường lạ; chưa phát trường mới cho consumer chưa sẵn sàng |
| Thêm trường bắt buộc | Bản ghi cũ chưa có giá trị | Thêm dưới dạng cho phép thiếu, suy ra giá trị hợp lệ hoặc backfill rồi mới siết |
| Đổi tên trường | Mỗi phía chỉ biết một tên | Adapter tên cũ, giai đoạn đọc/ghi chuyển tiếp, hoặc phiên bản hợp đồng mới |
| Đổi kiểu hay đơn vị | Có thể mất độ chính xác hoặc đổi ý nghĩa | Trường mới có tên rõ nghĩa; chuyển đổi tường minh, có kiểm chứng |
| Siết giới hạn | Dữ liệu từng hợp lệ bị từ chối | Thống kê vi phạm trước, xử lý dữ liệu cũ rồi mới bật ràng buộc |
| Thêm giá trị enum | Bộ đọc cũ có thể không có nhánh xử lý | Triển khai bộ đọc trước, kiểm soát lúc bộ ghi bắt đầu tạo giá trị mới |
| Xóa trường | Mã cũ vẫn cần đọc hoặc ghi | Ngừng phụ thuộc, quan sát, hết cửa sổ tương thích rồi mới xóa |
| Thêm ràng buộc duy nhất | Dữ liệu cũ có thể trùng | Phát hiện và xử lý trùng theo quy tắc nghiệp vụ trước khi tạo ràng buộc |

Các thay đổi nhìn giống nhau về cú pháp có thể rất khác về ý nghĩa:

- `int` sang `str` cho mã định danh có thể làm mất khả năng khôi phục số `0` đầu nếu trước đó đã lưu dưới dạng số.
- Số tiền nguyên theo đơn vị nhỏ nhất sang `float` có thể gây sai số. Đừng dùng ép kiểu để che khuất một thay đổi về tiền tệ.
- Thời gian không kèm múi giờ sang thời gian có múi giờ cần biết múi giờ nguồn. Không tự mặc định UTC chỉ để dữ liệu vượt qua xác thực.
- Tách `full_name` thành `first_name` và `last_name` không có phép suy ra đúng cho mọi tên người. Có thể cần giữ trường gốc và chấp nhận dữ liệu chưa phân tách.

Một giá trị mặc định chỉ hợp lệ khi nó đúng về nghiệp vụ. Điền `0`, chuỗi rỗng hoặc thời điểm hiện tại vào mọi trường thiếu có thể tạo dữ liệu “đúng schema” nhưng sai sự thật.

## 3. Thiếu trường, `null` và mặc định là ba chuyện khác nhau

Xét ba payload:

```json
{}
```

```json
{"delivery_note": null}
```

```json
{"delivery_note": ""}
```

Chúng có thể lần lượt có nghĩa là “không cung cấp”, “chủ động xóa ghi chú” và “ghi chú là chuỗi rỗng”. Khi xử lý yêu cầu cập nhật từng phần, gộp chúng thành một giá trị sẽ làm mất ý định của người gửi.

Trong Python, dùng một giá trị đánh dấu khi cần phân biệt thiếu với `None`:

```python
MISSING = object()

note = payload.get("delivery_note", MISSING)
if note is MISSING:
    pass  # Không thay đổi trường hiện tại.
elif note is None:
    clear_delivery_note()
else:
    validate_and_set_delivery_note(note)
```

Đoạn này minh họa hợp đồng cập nhật, không phải quy tắc chung cho mọi API. Một API khác có thể cấm `null` hoàn toàn; điều quan trọng là quy tắc phải rõ và được kiểm thử.

Cũng cần phân biệt:

- **Mặc định trong mô hình Python:** được dùng khi tạo đối tượng theo cơ chế của mô hình đó.
- **Mặc định của cột cơ sở dữ liệu:** phục vụ thao tác ghi theo quy tắc của cơ sở dữ liệu, không phải cam kết rằng mọi bản ghi lịch sử đã được chuyển đổi đúng ý nghĩa.
- **Mặc định trong tài liệu schema:** có thể chỉ là thông tin mô tả. Chẳng hạn, khai báo `default` trong JSON Schema không mặc nhiên yêu cầu một validator điền giá trị vào đối tượng đầu vào.

Không suy ra rằng ba loại mặc định này tự đồng bộ với nhau. Cần một bước chuyển đổi hoặc backfill cụ thể nếu mục tiêu là thay đổi dữ liệu đã tồn tại.

## 4. Sản phẩm mẫu: nâng hợp đồng đơn hàng từ v1 lên v2

Giả sử một ứng dụng đã có hợp đồng lịch sử được xác nhận như sau:

- Tệp đơn hàng v1 chỉ chứa ba trường `order_id`, `customer_name`, `total_cents` và không có trường phiên bản.
- `total_cents` luôn là số nguyên không âm, đơn vị cent của **USD**; 100 cent bằng 1 USD.
- `customer_name` trong hợp đồng này là tên người nhận đơn hàng, không phải tên tài khoản.

Các giả định trên là dữ kiện của ví dụ. Trong hệ thống thật phải kiểm tra hợp đồng nguồn, không đoán từ tên trường.

Dữ liệu lịch sử:

```json
{
  "order_id": "ORD-1042",
  "customer_name": "Nguyễn An",
  "total_cents": 1250
}
```

v2 đổi sang tên trường rõ nghĩa hơn và bổ sung mã tiền tệ:

```json
{
  "schema_version": 2,
  "order_id": "ORD-1042",
  "recipient_name": "Nguyễn An",
  "amount_minor": 1250,
  "currency": "USD"
}
```

Trong ví dụ, v2 hỗ trợ USD và EUR, đều dùng 100 đơn vị nhỏ nhất cho một đơn vị tiền. Điều này **không** có nghĩa mọi tiền tệ đều có hai chữ số thập phân.

Quy tắc chuyển đổi từ v1:

| v1 | v2 | Cơ sở để chuyển đổi |
|---|---|---|
| `order_id` | `order_id` | Giữ nguyên định danh |
| `customer_name` | `recipient_name` | Hợp đồng cũ đã xác nhận cùng ý nghĩa |
| `total_cents` | `amount_minor` | Giữ nguyên số nguyên và đơn vị nhỏ nhất |
| Không có | `currency = "USD"` | Mọi bản ghi v1 được bảo đảm là USD |
| Không có | `schema_version = 2` khi xuất | Chỉ đánh dấu sau khi đã chuyển đổi |

Thêm `schema_version` không tự giải quyết tương thích. Nếu bộ đọc cũ chỉ chấp nhận ba trường cũ, đưa thêm trường phiên bản vào payload cũ cũng có thể làm nó hỏng. v2 phải được phát đến đúng consumer đã hỗ trợ v2, hoặc qua một endpoint/chủ đề thông điệp/hợp đồng phiên bản riêng.

### Chọn mô hình chuẩn trong bộ nhớ

Thay vì để mọi hàm nghiệp vụ xử lý cả `customer_name` lẫn `recipient_name`, đưa sự khác biệt vào biên hệ thống:

```mermaid
flowchart LR
    A["Payload JSON"] --> B{"Phiên bản được hỗ trợ?"}
    B -->|v1 hoặc kho lịch sử được xác nhận| C["Kiểm tra hợp đồng v1"]
    B -->|v2| D["Kiểm tra hợp đồng v2"]
    B -->|Không xác định hoặc chưa hỗ trợ| E["Từ chối và ghi mã lỗi"]
    C --> F["Ánh xạ tên và tiền tệ USD"]
    F --> G["Order hiện tại"]
    D --> G
    G --> H["Xử lý nghiệp vụ"]
    H --> I["Xuất payload v2 cho consumer đã sẵn sàng"]
```

Mô hình nghiệp vụ không nhất thiết cần mang `schema_version`. Phiên bản có thể chỉ thuộc định dạng lưu trữ hoặc truyền tải. Điều này giúp tránh các câu `if version == ...` lan khắp dịch vụ web, CLI và worker.

## 5. Cài đặt bộ đọc tương thích bằng Python

Ví dụ dưới đây chỉ dùng thư viện chuẩn trên Python 3.10 trở lên. Đặt mã vào `order_schema.py`; đây là phần lõi của sản phẩm mẫu ở mục 4. Bộ đọc này có các quyết định chủ ý:

1. Nhận đối tượng đã giải mã từ JSON; không tự đọc tệp hoặc gọi mạng.
2. Chỉ chấp nhận v1 và v2 đã biết, không đoán cấu trúc của phiên bản tương lai.
3. Chỉ cho phép coi payload không có phiên bản là v1 khi nơi gọi bật cờ dành cho kho lịch sử đã xác nhận.
4. Từ chối trường lạ trong mỗi hợp đồng của ví dụ để phát hiện sai chính tả và payload trộn phiên bản.
5. Không ép chuỗi số, số thực hoặc `bool` thành số tiền nguyên.
6. Không sửa trực tiếp đối tượng đầu vào.

```python
from dataclasses import dataclass


class SchemaError(ValueError):
    """Lỗi hợp đồng dữ liệu, với thông báo không chứa payload cá nhân."""


def require_keys(
    raw: dict[str, object],
    *,
    required: set[str],
    allowed: set[str],
) -> None:
    keys = set(raw)
    if not required <= keys:
        raise SchemaError("MISSING_FIELD")
    if not keys <= allowed:
        raise SchemaError("UNKNOWN_FIELD")


def as_text(value: object) -> str:
    if type(value) is not str or not value.strip():
        raise SchemaError("INVALID_TEXT")
    # Giữ nguyên nội dung, không tự đổi định danh hay tên người.
    return value


def as_minor(value: object) -> int:
    # bool là lớp con của int trong Python, nên kiểm tra kiểu chính xác.
    if type(value) is not int or value < 0:
        raise SchemaError("INVALID_AMOUNT_MINOR")
    return value


def as_currency(value: object) -> str:
    if type(value) is not str or value not in {"USD", "EUR"}:
        raise SchemaError("UNSUPPORTED_CURRENCY")
    return value


@dataclass(frozen=True)
class Order:
    order_id: str
    recipient_name: str
    amount_minor: int
    currency: str

    def __post_init__(self) -> None:
        # Type hint không tự xác thực giá trị khi chạy chương trình.
        as_text(self.order_id)
        as_text(self.recipient_name)
        as_minor(self.amount_minor)
        as_currency(self.currency)


def load_order(
    payload: object,
    *,
    allow_legacy_without_version: bool = False,
) -> Order:
    if type(payload) is not dict:
        raise SchemaError("EXPECTED_OBJECT")

    raw = payload
    if "schema_version" in raw:
        version = raw["schema_version"]
    elif allow_legacy_without_version:
        version = 1
    else:
        raise SchemaError("MISSING_SCHEMA_VERSION")

    if type(version) is not int:
        raise SchemaError("INVALID_SCHEMA_VERSION")

    if version == 1:
        require_keys(
            raw,
            required={"order_id", "customer_name", "total_cents"},
            allowed={
                "schema_version", "order_id", "customer_name", "total_cents"
            },
        )
        return Order(
            order_id=as_text(raw["order_id"]),
            recipient_name=as_text(raw["customer_name"]),
            amount_minor=as_minor(raw["total_cents"]),
            currency="USD",
        )

    if version == 2:
        require_keys(
            raw,
            required={
                "schema_version", "order_id", "recipient_name",
                "amount_minor", "currency",
            },
            allowed={
                "schema_version", "order_id", "recipient_name",
                "amount_minor", "currency",
            },
        )
        return Order(
            order_id=as_text(raw["order_id"]),
            recipient_name=as_text(raw["recipient_name"]),
            amount_minor=as_minor(raw["amount_minor"]),
            currency=as_currency(raw["currency"]),
        )

    raise SchemaError("UNSUPPORTED_SCHEMA_VERSION")


def dump_order_v2(order: Order) -> dict[str, object]:
    return {
        "schema_version": 2,
        "order_id": order.order_id,
        "recipient_name": order.recipient_name,
        "amount_minor": order.amount_minor,
        "currency": order.currency,
    }
```

Cách sử dụng với kho tệp cũ đã biết:

```python
legacy = {
    "order_id": "ORD-1042",
    "customer_name": "Nguyễn An",
    "total_cents": 1250,
}

order = load_order(legacy, allow_legacy_without_version=True)
current_payload = dump_order_v2(order)

assert order.currency == "USD"
assert order.amount_minor == 1250
assert current_payload["schema_version"] == 2
assert "schema_version" not in legacy
```

### Hoàn thiện đầu-cuối bằng CLI nhập kho lịch sử

Lưu JSON v1 ở mục 4 thành `legacy_order.json`. Tạo tệp `migrate_order.py` bên cạnh `order_schema.py` với nội dung đầy đủ sau:

```python
import json
import sys

from order_schema import SchemaError, dump_order_v2, load_order


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        order = load_order(payload, allow_legacy_without_version=True)
    except json.JSONDecodeError:
        sys.stderr.write("INVALID_JSON\n")
        return 2
    except SchemaError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    json.dump(dump_order_v2(order), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy `python migrate_order.py < legacy_order.json`. Đầu ra chuẩn là toàn bộ JSON v2 ở mục 4, mã thoát là `0`, tệp gốc không bị sửa và tên `Nguyễn An` giữ nguyên. Cờ chấp nhận dữ liệu không phiên bản chỉ phù hợp vì CLI này dành riêng cho kho lịch sử đã xác nhận; không dùng nó làm chính sách mặc định của API công khai.

**Phân tích thiết kế:**

1. **Tách I/O khỏi chuyển đổi:** `load_order` không gọi mạng hay ghi tệp, nên cùng bộ đọc được dùng lại trong web và worker, còn CLI chỉ lo nhận/xuất JSON.
2. **Một mô hình nghiệp vụ:** cả hai phiên bản đi về `Order`; quy tắc tiền nguyên và tiền tệ được kiểm tra trước khi xuất v2, không rải nhánh phiên bản vào mọi hàm nghiệp vụ.
3. **Không hạ cấp bằng cách cắt trường:** v2 EUR vẫn được đọc đúng nhưng không bị biến thành v1 USD; việc xuất v1 phải có chính sách riêng, bảo vệ ý nghĩa dữ liệu.
4. **Lỗi không lộ dữ liệu:** CLI xuất mã lỗi cố định ra stderr thay vì toàn bộ payload chứa tên người nhận; mã thoát khác `0` ngăn coi chuyển đổi thất bại là thành công.

**Nhánh ngoại lệ và biên:** nếu thay `schema_version` bằng `99` trong JSON v2, CLI trả `UNSUPPORTED_SCHEMA_VERSION` trên stderr, mã thoát `2` và không xuất JSON v2 ra stdout. `amount_minor: 0` được chấp nhận, còn `true`, số âm hoặc chuỗi `"1250"` bị từ chối; không ép kiểu để làm dữ liệu trông hợp lệ. Khi đưa CLI vào quy trình thật, chỉ thay tệp đích sau khi kiểm tra mã thoát và nội dung tệp tạm; không chuyển hướng stdout đè trực tiếp lên tệp nguồn.

Không bật `allow_legacy_without_version=True` cho mọi request mới chỉ vì nó giúp một số yêu cầu không còn báo lỗi. Cờ này là chính sách của một điểm nhập dữ liệu cụ thể, không phải cơ chế tự đoán phiên bản toàn hệ thống.

Ở đây, kiểm tra cấu trúc v1 diễn ra trước khi ánh xạ và mô hình `Order` kiểm tra các bất biến của mô hình hiện tại. Khi quy tắc v1 và v2 khác nhau nhiều hơn, tách bộ xác thực v1 thành hàm hoặc mô hình riêng. Đừng đưa payload v1 thẳng vào bộ xác thực v2 rồi điền tùy ý mọi trường báo thiếu.

### Nếu dùng thư viện xác thực

Các thư viện mô hình có thể giúp khai báo kiểu, alias, giá trị mặc định và báo lỗi. Tuy nhiên, cần quyết định rõ:

- Alias cũ chỉ được phép ở đầu vào hay cũng xuất hiện trong đầu ra?
- Nếu payload có cả tên cũ lẫn tên mới với hai giá trị khác nhau thì từ chối hay ưu tiên bên nào?
- Có cho phép ép kiểu không? Trường số tiền và mã định danh có cần xác thực nghiêm ngặt không?
- Trường lạ bị từ chối, bỏ qua hay lưu lại?
- Quy tắc nào thuộc cấu trúc và quy tắc nào thuộc nghiệp vụ?

Một alias không biết được đơn vị tiền, múi giờ hoặc ý nghĩa lịch sử. Nó cũng không thay thế migration dữ liệu đã lưu.

### Chính sách đối với trường lạ

Ví dụ chọn từ chối trường lạ, nên nó **không cam kết tương thích xuôi** với v3. Đây là lựa chọn chặt chẽ, không phải lựa chọn duy nhất.

Bộ đọc response hoặc sự kiện đôi khi có thể bỏ qua trường bổ sung nếu hợp đồng cho phép và ngữ nghĩa của các trường đã biết không đổi. Nhưng một tiến trình đọc rồi ghi lại toàn bộ đối tượng có thể làm mất các trường mà nó không hiểu. Khi đó cần bảo toàn phần mở rộng theo hợp đồng, dùng thao tác cập nhật từng trường, hoặc ngăn phiên bản cũ ghi lại dữ liệu mới.

Không dùng “bỏ qua trường lạ” để giải quyết việc bỏ qua một thay đổi về ý nghĩa của trường đã tồn tại.

## 6. Quản lý nhiều phiên bản và chuyển đổi không mất dữ liệu

Khi có v3, v4, có hai cách tổ chức phổ biến:

- Mỗi bộ đọc phiên bản nguồn ánh xạ trực tiếp sang mô hình hiện tại.
- Duy trì chuỗi chuyển đổi nhỏ `v1 -> v2 -> v3`, mỗi bước có hợp đồng và kiểm thử riêng.

Cách thứ nhất giảm số bước khi đọc nhưng có thể lặp logic. Cách thứ hai dễ kiểm tra từng thay đổi nhưng phải giữ đúng thứ tự và không vô tình áp dụng lại một bước đã chạy. Với cả hai cách, hãy giữ hàm chuyển đổi thuần nếu có thể: cùng đầu vào cho cùng đầu ra, không tự ghi cơ sở dữ liệu, không gọi mạng và không lấy thời điểm hiện tại để bù dữ kiện lịch sử.

### Các tính chất cần phân biệt

**Bảo toàn ý nghĩa:** trong ví dụ, `total_cents` v1 bằng `amount_minor` v2 và `currency` phải là USD. So sánh số bản ghi thôi không phát hiện được sai đơn vị.

**Không sửa đầu vào:** giúp phát lại, kiểm thử và điều tra lỗi mà không mất bản gốc. Với đối tượng lồng nhau, sao chép nông chưa chắc đủ nếu hàm sửa các cấu trúc con.

**Khả năng chạy lại an toàn:** một backfill chạy lại không được nhân đôi số tiền hoặc tạo thêm bản ghi. Cách thường dùng là chỉ xử lý bản ghi còn ở phiên bản nguồn, rồi cập nhật phiên bản và dữ liệu trong cùng thao tác nguyên tử hoặc giao dịch thích hợp.

**Idempotence của bộ chuẩn hóa:** đưa một đối tượng đã ở dạng hiện tại qua bộ đọc và bộ ghi không được tiếp tục làm biến dạng nó. Không nên hiểu rằng một hàm chỉ dành cho v1 bắt buộc phải nhận cả v2; trách nhiệm phân luồng thuộc bộ điều phối phiên bản.

### Không phải chuyển đổi nào cũng đảo ngược được

v2 cho phép EUR, nhưng v1 chỉ biểu diễn USD. Hạ một đơn hàng EUR xuống v1 bằng cách bỏ `currency` sẽ khiến người đọc v1 hiểu nhầm thành USD. Nếu cần bộ xuất v1, nó phải từ chối trường hợp không biểu diễn được, không tự đổi tiền và không lặng lẽ cắt bỏ thông tin.

Tương tự, gộp nhiều trạng thái mới thành một trạng thái cũ, làm tròn tiền hoặc loại bỏ múi giờ có thể là chuyển đổi mất dữ liệu. Phải có quyết định nghiệp vụ riêng, không gọi đó là “rollback kỹ thuật an toàn”.

## 7. Đổi schema cơ sở dữ liệu theo expand–migrate–contract

Với dữ liệu lớn và nhiều tiến trình cùng truy cập, tránh một lần triển khai vừa đổi tên cột, vừa đổi toàn bộ mã, vừa xóa cột cũ. Thay vào đó, tách thành ba giai đoạn:

1. **Expand:** mở rộng cấu trúc để mã cũ và mã mới có thể cùng hoạt động.
2. **Migrate:** di chuyển hoặc điền dữ liệu, đồng thời theo dõi tính nhất quán.
3. **Contract:** loại bỏ cấu trúc cũ sau khi không còn bên phụ thuộc và đã qua cửa sổ rollback.

### Ví dụ đổi `customer_name` thành `recipient_name`

Giả sử PostgreSQL có bảng `orders`, khóa chính `id` dạng số nguyên và cột `customer_name text NOT NULL`. Ví dụ này chỉ đổi tên theo cùng ý nghĩa đã xác nhận; không thực hiện phân tách tên hay thay đổi nội dung.

**Bước A: thêm cột mới, chưa bắt buộc.**

```sql
ALTER TABLE orders
ADD COLUMN recipient_name text;
```

Cột mới có thể còn `NULL` khi mã cũ tạo bản ghi. Không đặt `NOT NULL` ngay chỉ vì mô hình Python mới cần tên người nhận.

**Bước B: triển khai mã chuyển tiếp.**

- Trong lúc còn bộ ghi cũ, `customer_name` vẫn là nguồn sự thật.
- Mã mới đọc tên từ cột cũ và ghi cả hai cột trong cùng giao dịch khi thêm hoặc sửa tên.
- Không đọc ưu tiên cột mới ngay sau khi backfill. Một bộ ghi cũ có thể cập nhật `customer_name` sau đó, làm cột mới chứa giá trị cũ nhưng khác `NULL`.
- Đảm bảo đường ghi trực tiếp từ worker, script quản trị và thao tác nhập dữ liệu cũng tuân theo kế hoạch.

Nếu hai bản sao nằm trong cùng hàng dữ liệu, thường có thể cập nhật chúng bằng một câu `UPDATE` hoặc trong cùng giao dịch. Nếu chúng nằm ở hai hệ thống khác nhau, hai lần ghi liên tiếp không tự trở thành nguyên tử; cần thiết kế đồng bộ, đối soát và phục hồi riêng.

**Bước C: backfill theo lô.**

Ví dụ một lô có phạm vi khóa chính cố định:

```sql
UPDATE orders
SET recipient_name = customer_name
WHERE id >= 100001
  AND id < 105001
  AND recipient_name IS DISTINCT FROM customer_name;
```

`IS DISTINCT FROM` trong PostgreSQL so sánh được cả trường hợp `NULL`. Câu lệnh đưa cột đích về giá trị nguồn hiện tại, không chỉ điền những hàng còn thiếu. Trong thiết kế này nó có thể chạy lại vì cột cũ vẫn là nguồn sự thật.

Các giới hạn `100001` và `105001` chỉ minh họa một lô, không phải toàn bộ backfill. Tác vụ thật phải đi qua tất cả phạm vi cần xử lý, bao gồm bản ghi mới sinh trong thời gian chuyển tiếp, và lưu tiến độ để tiếp tục sau lỗi. Chọn kích thước lô theo thời gian khóa, độ trễ và tải quan sát được, không cố định một kích thước cho mọi cơ sở dữ liệu.

**Bước D: ngừng hoàn toàn bộ ghi cũ rồi đối soát cuối.**

Dừng hoặc nâng cấp mọi tiến trình chỉ ghi `customer_name`; chờ các công việc đang chạy hoàn tất hoặc xử lý chúng theo kế hoạch. Sau đó chạy lượt đồng bộ cuối và kiểm tra:

```sql
SELECT
    count(*) FILTER (WHERE recipient_name IS NULL) AS missing_name,
    count(*) FILTER (
        WHERE recipient_name IS DISTINCT FROM customer_name
    ) AS mismatched_name
FROM orders;
```

Chỉ chuyển bộ đọc sang cột mới khi đã xác nhận không còn bộ ghi cũ và các bất biến dữ liệu được đáp ứng. Một kết quả bằng `0` tại một thời điểm không chứng minh rằng tiến trình cũ sẽ không tiếp tục tạo sai lệch.

**Bước E: giữ đường rollback trong một khoảng đã định.**

Mã mới đọc `recipient_name` nhưng vẫn ghi đồng thời cả hai cột. Khi đó, nếu cần quay về mã cũ, cột cũ vẫn có dữ liệu cập nhật. Có thể thêm `NOT NULL` cho cột mới sau khi dữ liệu và mọi đường ghi đã sẵn sàng:

```sql
ALTER TABLE orders
ALTER COLUMN recipient_name SET NOT NULL;
```

Trên bảng lớn, thao tác DDL và kiểm tra ràng buộc có thể cần khóa hoặc quét dữ liệu. Phải thử trên dữ liệu có kích thước gần thực tế, hiểu hành vi của hệ quản trị đang dùng và có giới hạn thời gian chờ phù hợp. Không xem ví dụ DDL là cam kết “không downtime”.

**Bước F: thu gọn sau cửa sổ tương thích.**

Khi không còn cần quay về mã cũ, loại bỏ mọi phụ thuộc vào `customer_name`. Cột cũ đang là `NOT NULL`, nên không thể chỉ ngừng điền nó khi `INSERT` rồi để nguyên ràng buộc. Một trình tự có thể là nới ràng buộc cột cũ, phát hành mã không còn đọc/ghi cột đó, quan sát và cuối cùng mới xóa cột. Trước khi xóa, kiểm tra cả view, trigger, index, báo cáo và script ngoài ứng dụng.

Mỗi thay đổi nên có migration riêng, thứ tự triển khai rõ và lịch sử được lưu cùng mã nguồn. Nếu dùng công cụ migration, chạy nó bằng bước phát hành có kiểm soát. Đừng để mọi worker WSGI hoặc ASGI cùng tự tranh nhau chạy DDL khi khởi động.

## 8. Phối hợp API, tác vụ nền và bộ ghi mới

Trong một đợt rolling deployment, các tiến trình cũ và mới có thể cùng phục vụ yêu cầu. Số hiệu bản phát hành phần mềm không tự cho biết phiên bản payload mà mọi tiến trình đang hỗ trợ.

Một lộ trình thận trọng cho ví dụ đơn hàng là:

| Giai đoạn | Bộ đọc đang chạy | Dữ liệu bộ ghi phát ra | Điều kiện chuyển bước |
|---|---|---|---|
| Ban đầu | Chỉ hiểu v1 | v1 | Đã lập bản đồ consumer và dữ liệu lịch sử |
| Mở rộng hỗ trợ | Lần lượt thay bằng bộ đọc hiểu v1 và v2 | Vẫn v1 | Mọi consumer cần nhận v2 đã nâng cấp |
| Bật ghi mới | Hiểu v1 và v2 | v2 theo phạm vi đã kiểm soát | Quan sát lỗi, giá trị và tải; có đường xử lý sự cố |
| Kết thúc chuyển tiếp | Vẫn đọc v1 ở nơi còn lịch sử | v2 | Quyết định rõ nơi nào có thể bỏ hỗ trợ v1 |

Trong lúc còn một consumer chỉ hiểu v1, không được phát đơn hàng EUR vào đường dữ liệu đó. Giới hạn tính năng mới là một phần của kế hoạch tương thích, không phải chỉ là việc giao diện có hiện nút hay không.

### API

Tách mô hình request, mô hình nội bộ và mô hình response khi vòng đời của chúng khác nhau. API cũ có thể tiếp tục xuất v1 từ mô hình nội bộ, nhưng chỉ cho các giá trị mà v1 biểu diễn được. Nếu không đáp ứng được điều kiện đó, cần ngăn việc tạo dữ liệu không tương thích trên phạm vi API cũ hoặc chuyển người dùng sang hợp đồng mới.

Việc đổi URL, header hay trường phiên bản chỉ là cách định tuyến hợp đồng; không thay thế kiểm thử hành vi. Nếu có hạn ngừng hỗ trợ, cần biết consumer nào còn sử dụng và thông báo theo quy trình đã thống nhất.

### Tác vụ nền và sự kiện

Worker có thể nhận payload cũ lâu sau khi bộ ghi đã chuyển sang v2. Hỗ trợ đọc v1 phải xét cả:

- Thời gian giữ thông điệp và các lần thử lại trì hoãn.
- Hàng đợi lỗi, thông điệp bị cách ly và khả năng phát lại.
- Sự kiện lưu trữ dài hạn dùng để dựng lại trạng thái.
- Job đã tạo nhưng chưa chạy vào thời điểm triển khai.

Với nhật ký sự kiện bất biến, một lựa chọn là giữ nguyên sự kiện gốc và nâng cấp tại lúc đọc. Viết lại lịch sử không nên là bước mặc định, vì có thể ảnh hưởng kiểm toán và tính tái lập.

### Cache và tệp CLI

Cache có thể dùng namespace theo phiên bản, ví dụ `orders:v2:...`, nếu dữ liệu cũ không còn đọc được bằng bộ giải mã mới. Tăng phiên bản khóa không tự giải quyết tải tăng khi cache lạnh, nên cần dự trù cách lấp đầy và tuổi thọ của khóa cũ.

CLI nên kiểm tra phiên bản trước khi ghi đè tệp. Khi nâng cấp tệp, có thể ghi bản mới ra tệp tạm trên cùng hệ thống tệp, hoàn tất kiểm tra rồi thay thế theo cơ chế phù hợp của nền tảng. Giữ bản sao gốc và kế hoạch phục hồi nếu dữ liệu có giá trị; việc thay thế tên tệp nguyên tử không đồng nghĩa với mọi yêu cầu độ bền khi mất điện đã được bảo đảm.

## 9. Kiểm thử tương thích, không chỉ kiểm thử mô hình hiện tại

Bộ fixture cần chứa ví dụ thực tế đã khử thông tin nhạy cảm của từng phiên bản còn được cam kết hỗ trợ. Đừng chỉ tạo fixture cũ bằng bộ ghi mới, vì cách đó có thể bỏ sót định dạng lịch sử thật.

Ví dụ kiểm thử cho `order_schema.py`:

```python
import copy
import unittest

from order_schema import SchemaError, dump_order_v2, load_order


class OrderSchemaTests(unittest.TestCase):
    def setUp(self):
        self.v1 = {
            "order_id": "ORD-1042",
            "customer_name": "Nguyễn An",
            "total_cents": 1250,
        }
        self.v2 = {
            "schema_version": 2,
            "order_id": "ORD-1042",
            "recipient_name": "Nguyễn An",
            "amount_minor": 1250,
            "currency": "USD",
        }

    def test_v1_and_v2_have_same_meaning(self):
        old = load_order(self.v1, allow_legacy_without_version=True)
        new = load_order(self.v2)
        self.assertEqual(old, new)
        self.assertEqual(old.amount_minor, 1250)
        self.assertEqual(old.currency, "USD")

    def test_does_not_mutate_input(self):
        before = copy.deepcopy(self.v1)
        load_order(self.v1, allow_legacy_without_version=True)
        self.assertEqual(self.v1, before)

    def test_current_round_trip(self):
        order = load_order(self.v2)
        self.assertEqual(load_order(dump_order_v2(order)), order)

    def test_legacy_requires_explicit_policy(self):
        with self.assertRaisesRegex(SchemaError, "MISSING_SCHEMA_VERSION"):
            load_order(self.v1)

    def test_rejects_future_version(self):
        payload = {**self.v2, "schema_version": 99}
        with self.assertRaisesRegex(SchemaError, "UNSUPPORTED_SCHEMA_VERSION"):
            load_order(payload)

    def test_rejects_non_integer_or_negative_amount(self):
        for value in [True, 12.5, "1250", -1, None]:
            with self.subTest(value=value):
                payload = {**self.v2, "amount_minor": value}
                with self.assertRaisesRegex(SchemaError, "INVALID_AMOUNT_MINOR"):
                    load_order(payload)

    def test_missing_and_null_are_not_valid_currency(self):
        missing = {k: v for k, v in self.v2.items() if k != "currency"}
        with self.assertRaisesRegex(SchemaError, "MISSING_FIELD"):
            load_order(missing)
        with self.assertRaisesRegex(SchemaError, "UNSUPPORTED_CURRENCY"):
            load_order({**self.v2, "currency": None})

    def test_rejects_mixed_field_names(self):
        payload = {**self.v2, "customer_name": "Tên khác"}
        with self.assertRaisesRegex(SchemaError, "UNKNOWN_FIELD"):
            load_order(payload)


if __name__ == "__main__":
    unittest.main()
```

Ngoài các kiểm thử đơn vị trên, một kế hoạch thực tế cần:

- **Kiểm thử hợp đồng:** payload do bộ ghi thật xuất ra được consumer mục tiêu xử lý đúng; có thể phải chạy cả phiên bản mã cũ và mã mới.
- **Kiểm thử migration từ trạng thái cũ:** dựng schema cũ, nạp dữ liệu đại diện, chạy đúng chuỗi migration rồi kiểm tra ràng buộc và nội dung.
- **Kiểm thử đồng thời:** ghi trong lúc backfill, worker cũ hoạt động trong lúc web mới được triển khai, thử lại sau lỗi.
- **Kiểm thử tiếp tục:** dừng backfill giữa chừng, chạy lại và xác nhận không thiếu, trùng hoặc biến đổi lần hai.
- **Kiểm thử rollback:** đưa mã cũ trở lại trên dữ liệu mới tạo trong giai đoạn chuyển tiếp, không chỉ trên cơ sở dữ liệu trống.
- **Kiểm thử tải:** thời gian khóa, độ trễ đọc/ghi, tốc độ hàng đợi và dung lượng tạm trong lúc giữ cả cấu trúc cũ lẫn mới.

Với số tiền, kiểm tra giá trị và tổng theo từng tiền tệ. Không cộng USD và EUR thành một tổng rồi xem đó là bằng chứng bảo toàn dữ liệu. Với phép đổi tên, kiểm tra ánh xạ theo từng định danh và các trường hợp tên có dấu, khoảng trắng, ký tự Unicode.

## 10. Vận hành chuyển đổi và chuẩn bị đường lui

### Trước khi phát hành

Ghi ngắn gọn bốn điều:

1. **Phạm vi hỗ trợ:** đọc được những phiên bản nào, tại những điểm nhập nào; bộ ghi xuất phiên bản nào.
2. **Bất biến phải giữ:** định danh không đổi, số tiền không đổi đơn vị, dữ liệu mới không bị bộ ghi cũ ghi đè.
3. **Điều kiện chuyển bước:** consumer đã nâng cấp, backfill đã đối soát, không còn bộ ghi cũ, hàng đợi đã xử lý theo chính sách.
4. **Đường dừng và phục hồi:** tắt bộ ghi mới, dừng lô tiếp theo, giữ nguyên bằng chứng lỗi, phục hồi hoặc triển khai bản sửa tiến tới trước.

Bản sao lưu chỉ có ích khi biết khôi phục nó như thế nào và chấp nhận được dữ liệu phát sinh sau thời điểm sao lưu sẽ xử lý ra sao. Cần thử phục hồi; không đồng nhất “đã có backup” với “có thể rollback không mất dữ liệu”.

### Trong khi chuyển đổi

Theo dõi các chỉ số có thể hành động:

- Số payload theo phiên bản và điểm nhập.
- Tỷ lệ lỗi theo mã cố định như `MISSING_FIELD`, `UNSUPPORTED_SCHEMA_VERSION`.
- Số bản ghi chưa chuyển, sai lệch giữa nguồn và đích, tốc độ xử lý lô.
- Thời gian khóa, độ trễ, lỗi ghi và độ trễ của consumer.
- Phiên bản tiến trình đang chạy, bao gồm worker và tác vụ định kỳ.

Không đưa tên người nhận, toàn bộ payload hoặc thông tin bí mật vào nhãn chỉ số. Nhãn có độ phân biệt quá cao, như mỗi mã đơn hàng một nhãn, cũng làm hệ thống quan sát tốn kém. Khi cần điều tra bản ghi cụ thể, dùng kênh chẩn đoán có kiểm soát truy cập và chỉ lưu thông tin cần thiết.

Với lỗi chuyển đổi, tránh vòng thử lại vô hạn cho cùng một payload chắc chắn không hợp lệ. Tách lỗi dữ liệu khỏi lỗi hạ tầng tạm thời; cách ly bản ghi theo chính sách, ghi mã lỗi và vị trí nguồn để xử lý lại. Không lặng lẽ bỏ bản ghi lỗi rồi báo toàn bộ migration thành công.

### Khi cần quay lui

Phân biệt ba việc:

- **Rollback mã:** chạy lại phiên bản ứng dụng trước.
- **Rollback schema:** đảo thay đổi cấu trúc cơ sở dữ liệu.
- **Khôi phục dữ liệu:** sửa hoặc phục hồi giá trị đã bị chuyển đổi.

Chúng không tương đương. Lệnh đảo migration có thể xóa cột chứa dữ liệu mới; nó không tự tái tạo giá trị cũ đã mất. Một rollback mã cũng có thể thất bại nếu mã cũ gặp đơn hàng EUR mà nó không biểu diễn được.

Vì vậy, trong cửa sổ rollback hãy giữ schema dạng mở rộng và chỉ cho phát sinh dữ liệu mà đường lui còn hiểu được, hoặc có kế hoạch xử lý riêng đã được xác minh. Sau khi đã cho phép dữ liệu không thể hạ cấp, đôi khi lựa chọn an toàn là tắt tính năng ghi mới và phát hành bản sửa tiến tới trước, thay vì cố quay về mọi thành phần cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thêm `currency` tùy chọn rồi phát ngay cho mọi consumer | Bộ đọc cũ có thể từ chối trường lạ; tùy chọn đối với bộ đọc mới không có nghĩa tương thích xuôi | Kiểm thử payload mới bằng consumer cũ; nâng cấp bộ đọc hoặc tách hợp đồng trước khi bật bộ ghi |
| Gán USD cho mọi payload thiếu tiền tệ | Đang đoán ý nghĩa lịch sử; dữ liệu EUR có thể bị ghi nhãn USD mà không báo lỗi | Chỉ suy ra USD ở nhánh v1 có cam kết nguồn; v2 thiếu `currency` phải báo `MISSING_FIELD` |
| Dùng `int(value)` hoặc `isinstance(value, int)` làm kiểm tra tiền | Ép kiểu che mất đầu vào sai; `True` cũng là một `int` theo quan hệ kế thừa | Kiểm tra `type(value) is int` và `value >= 0`; thêm fixture `True`, số thực, chuỗi và số âm |
| Dùng `COALESCE(recipient_name, customer_name)` khi worker cũ còn ghi | Cột mới có giá trị nhưng đã lỗi thời, nên phép chọn giá trị khác `NULL` không phát hiện sai lệch | Giữ cột cũ làm nguồn sự thật, ghi đôi nguyên tử ở mã mới; chỉ đổi đọc sau khi ngừng bộ ghi cũ và đối soát |
| Backfill chỉ hàng còn `NULL`, không có checkpoint | Bỏ sót sai lệch sinh sau lô đã chạy; khi lỗi phải chạy lại mà không biết phạm vi hoàn thành | Lưu tiến độ theo phạm vi khóa chính; đồng bộ theo nguồn với `IS DISTINCT FROM`, có lượt đối soát cuối và kiểm thử tiếp tục |
| Xóa cột cũ ngay khi web mới chạy rồi hứa rollback mã | Worker, báo cáo hoặc mã rollback vẫn cần cột cũ; dữ liệu mới có thể không hạ cấp được | Tách contract thành đợt riêng; kiểm kê mọi bên phụ thuộc, giữ ghi đôi trong cửa sổ rollback và chặn dữ liệu ngoài khả năng biểu diễn của mã cũ |

## Bài thực hành

### Bài 1. Lập ma trận tương thích

Có bộ đọc cũ R1 chỉ chấp nhận đúng ba trường `order_id`, `customer_name`, `total_cents` với hợp đồng v1 của mục 4. Bộ đọc mới R2 là `load_order` ở mục 5, được gọi tại kho lịch sử với `allow_legacy_without_version=True`. Hai payload đầu vào là JSON v1 và JSON v2 USD hoàn chỉnh ở mục 4.

**Đầu ra yêu cầu:** lập bảng 2 bộ đọc × 2 payload, ghi ô nào đọc đúng, ô nào từ chối và lý do. Sau đó xét thêm payload v2 có `delivery_note: "Giao buổi sáng"`: R2 có đọc được không, và có thể suy ra “thêm trường tùy chọn luôn an toàn” không?

### Bài 2. Phân loại lỗi biên của bộ đọc

Mọi ca độc lập đều bắt đầu từ đối tượng sau:

```json
{
  "schema_version": 2,
  "order_id": "ORD-2001",
  "recipient_name": "Lê Bình",
  "amount_minor": 700,
  "currency": "USD"
}
```

Gọi `load_order` với cờ mặc định cho sáu ca: A giữ nguyên; B thay `amount_minor` bằng `true`; C thay `schema_version` bằng `99`; D xóa `currency`; E đặt `currency` thành `null`; F đặt `amount_minor` thành `0`.

**Đầu ra yêu cầu:** ghi kết quả A–F là `Order` hợp lệ hoặc đúng mã `SchemaError`; với ca hợp lệ nêu số tiền và tiền tệ. Giải thích vì sao B khác F và D khác E. Không gộp các thay đổi vào cùng một payload.

### Bài 3. Thiết kế xuất v1 có chốt bảo vệ

Cho hai đầu vào độc lập `Order("ORD-3001", "Võ Mai", 0, "USD")` và `Order("ORD-3002", "Đỗ Hà", 200, "EUR")`. Bộ đọc đích v1 chỉ biết USD và chỉ nhận ba trường cũ, không nhận `schema_version`.

**Đầu ra yêu cầu:** viết `dump_order_v1(order)` trả dictionary đúng hợp đồng v1 cho trường hợp biểu diễn được; với EUR phải ném `SchemaError("CANNOT_DOWNGRADE_CURRENCY")`, không quy đổi tiền. Viết ít nhất hai kiểm tra cho hai đầu vào trên và giải thích vì sao không được chỉ bỏ `currency`.

### Bài 4. Tìm lỗi trong một kế hoạch chuyển đổi

Dùng các giả định của ví dụ đơn hàng ở trên. Hệ thống có web và worker cùng ghi bảng `orders`. Worker có thể chạy phiên bản cũ trong lúc web được cập nhật. Kế hoạch được đề xuất:

1. Thêm `recipient_name NOT NULL` vào bảng đang có dữ liệu.
2. Backfill một lần, chỉ điền những hàng có `recipient_name IS NULL`.
3. Web mới đọc `COALESCE(recipient_name, customer_name)` và chỉ ghi `recipient_name`.
4. Cho phép tạo đơn hàng EUR ngay khi web mới chạy.
5. Xóa `customer_name` trong cùng đợt phát hành; nếu có lỗi thì rollback mã.

Hãy trả lời:

- Mỗi bước có thể hỏng như thế nào?
- Sửa thứ tự triển khai để worker cũ và web mới có thể cùng tồn tại.
- Nêu ít nhất ba phép kiểm chứng dữ liệu, không chỉ đếm số bản ghi.
- Khi nào có thể bỏ hỗ trợ đọc tệp v1 và khi nào có thể bỏ cột cũ? Hai thời điểm này có nhất thiết trùng nhau không?

**Đầu ra yêu cầu:** một bảng lỗi theo năm bước, một trình tự thay thế có điều kiện chuyển bước, ít nhất ba phép đối soát cụ thể và quyết định riêng cho vòng đời cột cũ so với bộ đọc tệp v1.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1. Ma trận tương thích**

| Bộ đọc | Payload v1 | Payload v2 USD |
|---|---|---|
| R1 | Đọc đúng vì đủ đúng ba trường lịch sử | Từ chối vì thiếu tên trường cũ và có trường ngoài hợp đồng |
| R2 | Đọc đúng qua nhánh v1 được cho phép tại kho lịch sử, suy ra USD từ cam kết nguồn | Đọc đúng qua nhánh v2, giữ `amount_minor = 1250` và `currency = "USD"` |

R2 từ chối v2 thêm `delivery_note` với `UNKNOWN_FIELD` vì `require_keys` có tập `allowed` cố định. Không thể kết luận an toàn chỉ từ tính tùy chọn; phải xét chính sách trường lạ và từng consumer thực tế.

**Bài 2. Các kết quả độc lập**

| Ca | Kết quả | Vì sao |
|---|---|---|
| A | Hợp lệ, `700` đơn vị nhỏ nhất USD | Đủ trường, đúng kiểu và thuộc miền giá trị |
| B | `INVALID_AMOUNT_MINOR` | JSON `true` trở thành `True`; kiểm tra kiểu chính xác loại `bool` |
| C | `UNSUPPORTED_SCHEMA_VERSION` | `99` là số nguyên nhưng không thuộc các phiên bản được hỗ trợ |
| D | `MISSING_FIELD` | Tập khóa không đủ trường bắt buộc v2 |
| E | `UNSUPPORTED_CURRENCY` | Khóa tồn tại nên qua kiểm tra cấu trúc, nhưng `None` không phải USD hay EUR |
| F | Hợp lệ, `0` đơn vị nhỏ nhất USD | Số tiền bằng không là giá trị hợp lệ, không đồng nghĩa thiếu dữ liệu |

Phân biệt mã lỗi giúp sửa đúng nguồn dữ liệu thay vì bổ sung mặc định hoặc ép kiểu cho mọi lỗi.

**Bài 3. Xuất v1 có điều kiện**

```python
from order_schema import Order, SchemaError


def dump_order_v1(order: Order) -> dict[str, object]:
    if order.currency != "USD":
        raise SchemaError("CANNOT_DOWNGRADE_CURRENCY")
    return {
        "order_id": order.order_id,
        "customer_name": order.recipient_name,
        "total_cents": order.amount_minor,
    }


assert dump_order_v1(Order("ORD-3001", "Võ Mai", 0, "USD")) == {
    "order_id": "ORD-3001",
    "customer_name": "Võ Mai",
    "total_cents": 0,
}
try:
    dump_order_v1(Order("ORD-3002", "Đỗ Hà", 200, "EUR"))
except SchemaError as exc:
    assert str(exc) == "CANNOT_DOWNGRADE_CURRENCY"
else:
    raise AssertionError("EUR phải bị từ chối khi xuất v1")
```

`Order` đã xác thực bất biến khi khởi tạo. Bộ xuất vẫn cần kiểm tra khả năng biểu diễn của hợp đồng đích: bỏ `currency` khỏi EUR khiến consumer v1 hiểu thành USD, không phải chuyển đổi tương thích.

**Bài 4. Phân tích kế hoạch sai**

- Bước 1 chưa có nguồn điền hợp lệ cho dữ liệu cũ và có thể làm đường ghi cũ lỗi. Cần mở rộng bằng cột cho phép thiếu trước, rồi mới siết sau đối soát và nâng cấp bộ ghi.
- Bước 2 không sửa sai lệch xuất hiện khi worker cũ cập nhật cột nguồn sau backfill. Cần xác định nguồn sự thật, đồng bộ có thể chạy lại và đối soát cuối sau khi ngừng bộ ghi cũ.
- Bước 3 có thể đọc giá trị mới đã lỗi thời; ghi một cột cũng làm cột cũ không còn dùng được cho rollback và có thể vi phạm `NOT NULL` cũ khi tạo đơn hàng.
- Bước 4 làm xuất hiện dữ liệu v1 không biểu diễn được. Phải nâng cấp đúng consumer hoặc tách phạm vi dữ liệu trước khi bật khả năng này; việc đã đổi mô hình web là chưa đủ.
- Bước 5 làm mã cũ mất cột phụ thuộc. Thu gọn là bước riêng sau cửa sổ tương thích, không phải cách kết thúc vội giai đoạn mở rộng.
- Các phép kiểm chứng có thể gồm so sánh tên theo cùng `order_id`, kiểm tra tiền nguyên và không âm, đối chiếu số tiền theo từng đơn hàng và tiền tệ, kiểm tra định danh không đổi, kiểm tra bản ghi mới trong thời gian chuyển tiếp có cả hai cột nhất quán.
- Cột cũ có thể bỏ khi hết mọi phụ thuộc cơ sở dữ liệu và đường rollback liên quan. Bộ đọc v1 có thể vẫn phải giữ để mở tệp, bản sao lưu hoặc sự kiện lịch sử. Hai vòng đời này không nhất thiết giống nhau.

Trình tự sửa: thêm cột cho phép `NULL` → phát hành mã chuyển tiếp đọc nguồn cũ, ghi đôi → backfill có thể tiếp tục → nâng cấp/dừng mọi bộ ghi cũ → đồng bộ cuối và xác nhận không thiếu/khác tên → chuyển đọc, siết cột mới nhưng còn ghi đôi trong cửa sổ rollback → thu gọn sau khi hết phụ thuộc. Chỉ bật EUR ở đường mà mọi consumer mục tiêu đã hỗ trợ, đồng thời chấp nhận rằng rollback về v1 trên dữ liệu EUR không còn hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “bộ đọc mới đọc được dữ liệu cũ” không chứng minh “bộ đọc cũ đọc được dữ liệu mới”?
2. Alias tên cũ trong bộ xác thực có thay thế migration cơ sở dữ liệu và thông điệp đã lưu không? Vì sao?
3. Trong cập nhật từng phần, trường bị thiếu khác `null` như thế nào? `default` trong JSON Schema có tự điền giá trị không?
4. Không sửa payload nguồn có đủ để bảo đảm backfill chạy lại an toàn không? Nêu điểm khác nhau.
5. Điều gì xảy ra nếu rollback mã sau khi đã cho phép đơn hàng EUR nhưng mã cũ chỉ biết USD?
6. Sau khi xóa cột `customer_name`, có thể bỏ ngay bộ đọc JSON v1 không? Cần kiểm tra vòng đời dữ liệu nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai hướng kiểm tra hai quan hệ khác nhau. Bộ đọc mới có adapter lịch sử, trong khi bộ đọc cũ không tự có quy tắc cho trường, enum hoặc ý nghĩa mới; phải kiểm thử từng ô của ma trận.
2. Không. Alias chỉ ánh xạ tên tại điểm xác thực có dùng nó; cột lưu trữ, payload trong hàng đợi và các consumer khác không tự thay đổi. Chúng cần lộ trình chuyển đổi riêng.
3. Thiếu có thể nghĩa là giữ nguyên, còn `null` có thể yêu cầu xóa nếu hợp đồng cho phép. `default` của JSON Schema là thông tin chú giải, không bắt validator tự sửa đối tượng; cần logic ứng dụng hoặc bước chuyển đổi tường minh.
4. Chưa đủ. Không sửa đầu vào bảo vệ bản gốc trong bộ nhớ; chạy lại an toàn còn đòi hỏi không nhân đôi tác động đã lưu, có điều kiện xử lý/checkpoint và ghi dữ liệu cùng trạng thái một cách nhất quán.
5. Mã cũ không biểu diễn đúng EUR, nên rollback mã có thể lỗi hoặc gây hiểu nhầm tiền tệ. Phải chặn khả năng ghi EUR trong cửa sổ rollback, tách phạm vi dữ liệu hoặc dùng bản sửa tiến tới trước đã kiểm chứng.
6. Không. Tệp CLI, bản sao lưu, hàng đợi lỗi và sự kiện phát lại có thể sống lâu hơn cột cơ sở dữ liệu. Chỉ bỏ bộ đọc v1 khi chính sách lưu giữ và cam kết hỗ trợ các nguồn này cho phép, không dựa riêng vào việc xóa cột.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê đủ API, web, worker, CLI, báo cáo và script đang đọc/ghi từng schema, kèm phiên bản còn hoạt động.
- [ ] Ghi rõ đơn vị tiền, ý nghĩa tên trường, chính sách thiếu/`null` và tập trường được phép cho từng phiên bản.
- [ ] Chỉ bật đọc v1 không phiên bản tại nguồn lịch sử đã xác nhận; kiểm thử từ chối tại điểm nhập mới.
- [ ] Fixture v1 và v2 chứng minh giữ nguyên định danh, tên Unicode, số tiền và tiền tệ theo từng bản ghi.
- [ ] Kiểm thử phiên bản tương lai, trường lạ, thiếu trường, `null`, `bool`, số âm và số tiền bằng không cho đúng kết quả.
- [ ] Xác nhận mọi consumer mục tiêu đã nâng cấp trước khi bộ ghi phát v2 hoặc giá trị enum/tiền tệ mới.
- [ ] Chọn nguồn sự thật và chứng minh ghi đôi nhất quán khi bộ ghi cũ cùng hoạt động; không đọc cột mới đã lỗi thời.
- [ ] Backfill có phạm vi, tiến độ lưu được, kiểm thử dừng/chạy lại và đối soát thiếu/sai lệch sau khi ngừng bộ ghi cũ.
- [ ] Thử giới hạn khóa/độ trễ và phương án dừng trên dữ liệu đại diện trước khi siết ràng buộc ở cơ sở dữ liệu thật.
- [ ] Thử rollback mã với dữ liệu phát sinh mới; chỉ thu gọn sau cửa sổ rollback, rà mọi phụ thuộc và kiểm tra kế hoạch khôi phục.
- [ ] Log/metric chỉ chứa mã lỗi cùng thông tin chẩn đoán cần thiết; không xuất toàn bộ payload cá nhân hoặc tạo nhãn theo mỗi đơn hàng.

## Kết luận

Một thay đổi schema an toàn phải trả lời được ba câu hỏi: **ai đang đọc và ghi, dữ liệu cũ sẽ mang ý nghĩa gì sau chuyển đổi, và hệ thống làm gì khi các phiên bản cùng tồn tại?**

Tách bộ đọc lịch sử khỏi mô hình nghiệp vụ, chuyển đổi tường minh, triển khai bộ đọc trước bộ ghi, di chuyển dữ liệu có thể tiếp tục sau lỗi và chỉ thu gọn sau khi đã kiểm chứng. Đây là cách giữ cho ứng dụng Python phát triển mà không buộc dữ liệu đã tồn tại phải mất đi giá trị của nó.

## Tài liệu tham khảo

- [PostgreSQL Documentation](https://www.postgresql.org/docs/) — Tra phần Data Definition / Modifying Tables, Constraints và Explicit Locking để đánh giá thêm cột, siết `NOT NULL`, khóa DDL và cách triển khai trên phiên bản PostgreSQL đang dùng.
- [Alembic Documentation](https://alembic.sqlalchemy.org/) — Tra Tutorial, Auto Generating Migrations và Cookbook để tổ chức revision, rà soát migration sinh tự động, tách thay đổi cấu trúc khỏi kế hoạch chuyển dữ liệu; autogenerate không quyết định được ý nghĩa đổi tên hay backfill nghiệp vụ.
- [JSON Schema](https://json-schema.org/) — Tra Understanding JSON Schema về `required`, `additionalProperties` và annotation `default` để phân biệt ràng buộc cấu trúc, chính sách trường lạ và giá trị mô tả, không nhầm với thao tác sửa dữ liệu.
- [Python Standard Library Documentation](https://docs.python.org/3/library/) — Tra `dataclasses`, `json` và `unittest` để kiểm tra mô hình `Order`, giải mã JSON, sự phân biệt `bool`/số nguyên và cách tổ chức kiểm thử tương thích của ví dụ.
