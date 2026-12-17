# Định nghĩa hợp đồng bản ghi, trường bắt buộc, URL nguồn, thời điểm lấy và quy tắc lưu dữ liệu nhạy cảm

> **Trọng tâm bài học:** Thiết kế hợp đồng bản ghi kiểm tra được trước khi dữ liệu đi vào tệp, cơ sở dữ liệu hoặc API, với trường bắt buộc, URL nguồn và thời điểm lấy có ý nghĩa rõ ràng. **Nguyên tắc cốt lõi:** Chỉ giữ dữ liệu tối thiểu đã được cho phép, chuẩn hóa theo danh sách cho phép và từ chối bản ghi sai thay vì tự lấp dữ kiện còn thiếu.

## Mục tiêu học tập

- Thiết kế bảng hợp đồng nêu trường bắt buộc, kiểu, đơn vị, giá trị mặc định và phiên bản.
- Phân biệt trường thiếu, giá trị rỗng, `null` và giá trị hợp lệ bằng các ca kiểm tra cụ thể.
- Chuẩn hóa URL theo máy chủ, tuyến đường và query được phép mà không giữ bí mật trong đầu ra hoặc log.
- Kiểm chứng `fetched_at` đúng định dạng UTC, ngày giờ hợp lệ và đúng sự kiện quan sát.
- Xác định dữ liệu được lưu, dữ liệu phải loại bỏ và cách xử lý bản ghi ngoài phạm vi trước khi tích hợp nơi lưu.

Một chương trình đọc được tiêu đề và giá sản phẩm chưa tạo ra dữ liệu đáng tin cậy. Nếu mỗi lần chạy ghi tên trường khác nhau, bỏ mất URL nguồn hoặc gắn thời gian xử lý thay cho thời gian lấy, API và cơ sở dữ liệu phía sau không thể biết bản ghi nào hợp lệ. Nếu chương trình lưu cả URL chứa mã phiên, một thao tác gỡ lỗi còn có thể biến thành sự cố lộ dữ liệu.

Trong ứng dụng Python, **hợp đồng bản ghi** là thỏa thuận có thể kiểm tra giữa bộ đọc dữ liệu và các thành phần dùng dữ liệu: trường nào được phép tồn tại, ý nghĩa của từng trường, kiểu và miền giá trị, cách biểu diễn nguồn và thời gian, cùng giới hạn lưu giữ. Hợp đồng áp dụng như nhau khi đầu vào đến từ bộ phân tích HTML, trình duyệt tự động, tác vụ nền hay tệp thử nghiệm. Nó không cấp quyền thu thập dữ liệu và không thay thế việc xác định mục đích, quyền truy cập hợp lệ hoặc phạm vi được phép xử lý.

Bài học dùng duy nhất dữ liệu sản phẩm giả lập trong bộ nhớ. Các URL thuộc miền `.test` chỉ là chuỗi để phân tích, không phải địa chỉ cần truy cập. Không cần đăng nhập, không gửi yêu cầu mạng, không đọc hồ sơ trình duyệt và không dùng dữ liệu cá nhân thật.

## 1. Đặt hợp đồng ở ranh giới nào?

Một đường đi nên tách các trách nhiệm sau:

```mermaid
flowchart TD
    A["Đầu vào giả lập trong bộ nhớ"] --> B["Bộ chuyển đổi chọn trường theo mục đích"]
    B --> C["Chuẩn hóa URL, văn bản và thời gian"]
    C --> D{"Đạt hợp đồng và chính sách dữ liệu?"}
    D -->|Đạt| E["Bản ghi chuẩn"]
    E --> F["Ranh giới ghi JSONL, cơ sở dữ liệu hoặc API"]
    D -->|Lỗi| G["Mã lỗi tối thiểu, không ghi dữ liệu thô"]
```

Bộ chuyển đổi biết cấu trúc của nguồn, ví dụ tiêu đề nằm trong một phần tử nào. Hợp đồng không nên phụ thuộc vào selector hay vị trí phần tử đó. Khi giao diện nguồn đổi nhưng ý nghĩa dữ liệu không đổi, ta sửa bộ chuyển đổi thay vì bắt mọi bên dùng dữ liệu đổi theo.

Cần phân biệt hai lớp kiểm tra:

- **Cấu trúc và ngữ nghĩa kỹ thuật:** có giá không, giá có phải số nguyên không, thời gian có múi giờ không, URL có đúng nguồn không.
- **Sự phù hợp về dữ liệu:** trường này có cần cho mục đích đã xác định không, có chứa thông tin cá nhân hoặc bí mật không, có được phép lưu không, phải xóa khi nào.

Một bản ghi có thể đúng kiểu nhưng vẫn không được phép lưu. Chẳng hạn chuỗi tiêu đề hợp lệ về độ dài có thể vô tình chứa thông tin liên hệ. Kiểm tra kiểu không tự nhận ra và giải quyết mọi trường hợp như vậy.

## 2. Viết hợp đồng bằng bảng trước khi viết mã

Giả sử ứng dụng có nhiệm vụ theo dõi một danh mục sản phẩm giả lập. Dữ liệu đầu ra chỉ cần mã hàng, tên, giá và tình trạng hàng. Không cần người bán, người mua, thông tin liên hệ, cookie hoặc nội dung trang đầy đủ.

Hợp đồng phiên bản 1 cho mỗi đối tượng JSON:

| Trường | Bắt buộc | Kiểu và ràng buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `schema_version` | Có | Số nguyên, đúng `1`; không nhận boolean | Phiên bản cấu trúc và ý nghĩa bản ghi |
| `source_name` | Có | Chuỗi, đúng `catalog-demo` | Định danh nguồn trong bài thực hành |
| `source_item_id` | Có | Chuỗi khớp `item-[0-9]{3}` | Mã sản phẩm công khai giả lập, không phải ID người dùng |
| `title` | Có | Chuỗi sau khi bỏ khoảng trắng hai đầu dài 1–120 ký tự | Tên sản phẩm; không phải HTML đầy đủ |
| `price_vnd` | Có | Số nguyên không âm; không nhận boolean | Giá tính bằng đồng Việt Nam, không dùng dấu phân cách |
| `source_url` | Có | URL HTTPS đã làm sạch, đúng máy chủ và tuyến đường cho mã hàng | Nguồn có thể chia sẻ trong phạm vi dữ liệu cho phép |
| `fetched_at` | Có | Chuỗi UTC dạng `YYYY-MM-DDTHH:MM:SSZ`, ngày giờ thực sự hợp lệ | Thời điểm nhận xong dữ liệu đầu vào của lần quan sát |
| `extractor_version` | Có | Chuỗi, đúng `mock-extractor-1` trong bài | Phiên bản bộ chuyển đổi đã tạo bản ghi |
| `availability` | Không ở đầu vào; có ở đầu ra | Một trong `in_stock`, `out_of_stock`, `unknown`; thiếu thì thành `unknown` | Trạng thái hàng, không suy ra từ giá |

Đầu ra luôn có `availability`. Không cho phép trường ngoài danh sách. Việc cấm trường thừa giúp phát hiện lỗi đổi tên và ngăn thao tác vô tình đổ cả đối tượng nguồn vào kho dữ liệu. Tuy nhiên, nó không bảo đảm nội dung trong từng trường được phép đều không nhạy cảm.

### Thiếu, rỗng, null và giá trị mặc định không giống nhau

- Thiếu `price_vnd` là lỗi vì không đủ dữ kiện cho bản ghi theo hợp đồng này.
- `price_vnd: 0` là giá trị được phép, không phải dấu hiệu thiếu dữ liệu.
- `price_vnd: null`, `"125000"` hoặc `true` đều sai kiểu. Trong Python, `bool` là lớp con của `int`, nên kiểm tra số nguyên phải loại boolean một cách có chủ ý.
- Thiếu `availability` được chuẩn hóa thành `unknown`. Giá trị `null` không nằm trong miền giá trị và bị từ chối.
- `title: "   "` là rỗng sau chuẩn hóa, không hợp lệ.

Không dùng một giá trị giả như giá bằng `0` hoặc thời gian hiện tại để lấp trường bắt buộc bị thiếu. Cách làm đó biến lỗi nguồn thành dữ liệu có vẻ hợp lệ.

### Đơn vị và định danh phải rõ ràng

`price_vnd` được chọn thay cho tên mơ hồ `price`. Giá `125000` nghĩa là 125.000 đồng, không phải 125.000 xu hay một số theo đơn vị mặc định của thư viện thanh toán. Nếu mở rộng nhiều tiền tệ, cần hợp đồng mới quy định mã tiền tệ, đơn vị nhỏ nhất, làm tròn và chuyển đổi; không chỉ đổi tên cột.

Khóa của một sản phẩm trong ví dụ là cặp `(source_name, source_item_id)`. Không dùng `title` làm khóa vì tên có thể đổi hoặc trùng. Một sản phẩm có thể có nhiều lần quan sát. Nếu lưu lịch sử, cần thêm định danh lần quan sát hoặc quy tắc chống trùng phù hợp; thời gian có độ chính xác đến giây không tự bảo đảm duy nhất.

## 3. URL nguồn: truy vết được nhưng không mang theo bí mật

URL có thể chứa nhiều hơn địa chỉ tài liệu:

```text
https://userinfo@host/path?query#fragment
```

Thông tin nhạy cảm có thể nằm trong phần thông tin đăng nhập, tham số truy vấn, mảnh fragment hoặc ngay trong đường dẫn. Vì thế, chỉ xóa tham số có tên `token` là chưa đủ. Tên tham số có thể khác và một URL đường dẫn hồ sơ vẫn có thể tiết lộ dữ liệu dù không có query.

Với nguồn giả lập của bài, chính sách là:

1. Chỉ chấp nhận HTTPS và máy chủ `catalog.example.test`.
2. Chỉ chấp nhận tuyến `/catalog/items/<source_item_id>` với mã sản phẩm công khai đúng hợp đồng.
3. Không giữ thông tin đăng nhập trong URL; xây dựng lại URL từ các phần được phép thay vì sửa vài đoạn trong chuỗi gốc.
4. Không giữ fragment.
5. Mặc định bỏ mọi tham số truy vấn. Chỉ cho phép `lang` nếu có đúng một giá trị và giá trị là `vi` hoặc `en`.
6. Không ghi URL gốc vào log, thông báo lỗi, kho lưu tạm hoặc trường phụ như `debug_url`.

Đây là **danh sách cho phép** theo một nguồn đã biết. Không phải hàm khử nhạy cảm vạn năng cho mọi website. Khi có nguồn mới, cần đánh giá tuyến đường, ID và từng tham số trước khi thêm vào chính sách. Không tự cho rằng một ID trong URL là công khai hoặc vô hại.

Ví dụ với chuỗi giả lập chứa các dấu giữ chỗ, không phải thông tin đăng nhập thật:

```text
Đầu vào:
https://demo:PLACEHOLDER@catalog.example.test/catalog/items/item-001?lang=vi&session_id=PLACEHOLDER#debug

Đầu ra:
https://catalog.example.test/catalog/items/item-001?lang=vi
```

Có hai quyết định độc lập: URL có thuộc nguồn được phép không và thông tin nào được lưu lại. Một nguồn được phép không có nghĩa là được giữ mọi thành phần của URL. Nếu đường dẫn không nằm trong mẫu đã duyệt, ví dụ `/accounts/PLACEHOLDER`, bài thực hành từ chối thay vì cố đoán phần nào nên che.

Trong ứng dụng thực tế, nếu có chuyển hướng thì URL cuối cũng phải được kiểm tra theo chính sách; lưu được một URL đã làm sạch không chứng minh nội dung đã được lấy hợp lệ. Bài này chỉ xử lý chuỗi cục bộ và không thực hiện chuyển hướng hay truy cập mạng.

## 4. Thời điểm lấy: ghi đúng sự kiện, dùng một chuẩn thời gian

`fetched_at` trả lời: **dữ liệu đầu vào của lần quan sát này được nhận xong vào lúc nào?** Nó không phải:

- thời gian trang công bố hoặc cập nhật nội dung;
- lúc bộ chuyển đổi chạy;
- lúc tác vụ nền ghi vào cơ sở dữ liệu;
- thời gian hiện tại khi đọc lại một bản ghi cũ.

Giả sử đầu vào được nhận lúc `08:30:00Z`, chờ trong hàng đợi rồi mới phân tích lúc `08:35:00Z`. `fetched_at` vẫn là `08:30:00Z`. Nếu cần thời điểm xử lý, định nghĩa trường `processed_at` riêng trong một phiên bản hợp đồng phù hợp, không đổi nghĩa trường cũ.

Quy tắc dùng trong bài:

- Ghi UTC với hậu tố `Z` và độ chính xác đến giây.
- Kiểm tra cả hình thức lẫn ngày giờ hợp lệ; `2025-02-30T08:30:00Z` không hợp lệ dù trông đúng mẫu.
- Không nhận thời gian thiếu múi giờ như `2025-01-15 08:30:00`.
- Thời gian cố định trong bộ mock chỉ là dữ kiện bài học, không phải bằng chứng một lần thu thập thật.
- Bộ kiểm tra không tự thay thời gian lỗi bằng “bây giờ”.

Trong hệ thống vận hành, đồng hồ máy chạy tác vụ cần được đồng bộ. Có thể kiểm tra thời gian tương lai vượt ngưỡng sai lệch đã công bố ở ranh giới tiếp nhận. Phải tách kiểm tra đó khỏi việc nạp lại dữ liệu lịch sử: một bản ghi cũ không sai chỉ vì nó không phải dữ liệu vừa lấy. Nếu nguồn có trường `published_at`, giữ nghĩa và xuất xứ riêng của trường đó, không dùng nó thay thế `fetched_at`.

## 5. Sản phẩm mẫu: hợp đồng danh mục Python cục bộ

**Kịch bản đầu-cuối:** Bộ chuyển đổi danh mục giả lập cung cấp mặt hàng `item-001`, tên có khoảng trắng, giá `125000`, URL có `lang=vi` cùng các thành phần phải loại bỏ, và thời điểm quan sát cố định `2025-01-15T08:30:00Z`. Đầu ra cần một đối tượng JSON hợp đồng phiên bản 1: tên đã cắt khoảng trắng, trạng thái mặc định `unknown`, URL chỉ còn tuyến sản phẩm và `lang` hợp lệ. Bản ghi thiếu giá hoặc có URL sai tuyến không được đưa sang thành phần ghi; chỉ được trả mã lỗi cố định.

Đoạn mã dưới đây dùng thư viện chuẩn Python 3.10 trở lên. Nó nhận một từ điển giả lập, tạo một bản ghi mới theo danh sách trường cho phép và kiểm tra một số ca lỗi. Không có HTTP client, trình duyệt, bí mật thật hoặc thao tác ghi tệp.

Ở ranh giới hàm, `candidate` là dữ liệu tạm trong bộ nhớ, chưa phải bản ghi được phép lưu. Chỉ đối tượng hàm trả về mới tuân thủ hợp đồng đầu ra. Nếu lỗi, hàm chỉ phát mã lỗi cố định, không đưa giá trị đầu vào vào thông báo.

```python
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class ContractError(ValueError):
    """Chỉ mang mã lỗi; không kèm dữ liệu nguồn."""


REQUIRED_FIELDS = {
    "schema_version",
    "source_name",
    "source_item_id",
    "title",
    "price_vnd",
    "source_url",
    "fetched_at",
    "extractor_version",
}
ALLOWED_FIELDS = REQUIRED_FIELDS | {"availability"}
ITEM_ID_RE = re.compile(r"item-[0-9]{3}")
UTC_SECOND_RE = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
)


def clean_source_url(value: object, item_id: str) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        raise ContractError("invalid_source_url")
    # Không chấp nhận khoảng trắng, ký tự điều khiển hoặc dấu gạch chéo ngược.
    if any(ord(char) <= 32 or ord(char) == 127 for char in value):
        raise ContractError("invalid_source_url")
    if "\\" in value:
        raise ContractError("invalid_source_url")

    try:
        parts = urlsplit(value)
        port = parts.port
        pairs = parse_qsl(
            parts.query,
            keep_blank_values=True,
            max_num_fields=20,
        )
    except ValueError:
        raise ContractError("invalid_source_url") from None

    expected_path = f"/catalog/items/{item_id}"
    if (
        parts.scheme != "https"
        or parts.hostname != "catalog.example.test"
        or port not in (None, 443)
        or parts.path != expected_path
    ):
        raise ContractError("invalid_source_url")

    languages = [value for key, value in pairs if key == "lang"]
    if len(languages) > 1:
        raise ContractError("ambiguous_source_url")
    if languages and languages[0] not in {"vi", "en"}:
        raise ContractError("invalid_source_url")

    # Bỏ mọi query ngoài lang, bỏ userinfo, port mặc định và fragment.
    safe_query = urlencode({"lang": languages[0]}) if languages else ""
    return urlunsplit(
        ("https", "catalog.example.test", expected_path, safe_query, "")
    )


def validate_fetched_at(value: object) -> str:
    if not isinstance(value, str) or UTC_SECOND_RE.fullmatch(value) is None:
        raise ContractError("invalid_fetched_at")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ContractError("invalid_fetched_at") from None
    # Gắn UTC cho giá trị đã được hợp đồng xác định rõ là UTC.
    # Không dùng replace(tzinfo=...) để chuyển giờ địa phương thành UTC.
    aware = parsed.replace(tzinfo=timezone.utc)
    return aware.isoformat(timespec="seconds").replace("+00:00", "Z")


def build_record(candidate: dict[str, object]) -> dict[str, object]:
    if not isinstance(candidate, dict):
        raise ContractError("invalid_record")
    keys = set(candidate)
    if REQUIRED_FIELDS - keys:
        raise ContractError("missing_required_field")
    if keys - ALLOWED_FIELDS:
        raise ContractError("unexpected_field")

    version = candidate["schema_version"]
    if type(version) is not int or version != 1:
        raise ContractError("unsupported_schema_version")
    if candidate["source_name"] != "catalog-demo":
        raise ContractError("invalid_source_name")
    if candidate["extractor_version"] != "mock-extractor-1":
        raise ContractError("invalid_extractor_version")

    item_id = candidate["source_item_id"]
    if not isinstance(item_id, str) or ITEM_ID_RE.fullmatch(item_id) is None:
        raise ContractError("invalid_source_item_id")

    title = candidate["title"]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise ContractError("invalid_title")
    price = candidate["price_vnd"]
    if type(price) is not int or price < 0:
        raise ContractError("invalid_price_vnd")

    availability = candidate.get("availability", "unknown")
    if (
        not isinstance(availability, str)
        or availability not in {"in_stock", "out_of_stock", "unknown"}
    ):
        raise ContractError("invalid_availability")

    return {
        "schema_version": version,
        "source_name": "catalog-demo",
        "source_item_id": item_id,
        "title": title.strip(),
        "price_vnd": price,
        "source_url": clean_source_url(candidate["source_url"], item_id),
        "fetched_at": validate_fetched_at(candidate["fetched_at"]),
        "extractor_version": "mock-extractor-1",
        "availability": availability,
    }


# Dữ kiện cố định, tự tạo; không lấy từ trang hay tài khoản thật.
MOCK = {
    "schema_version": 1,
    "source_name": "catalog-demo",
    "source_item_id": "item-001",
    "title": "  Sổ tay mẫu  ",
    "price_vnd": 125000,
    "source_url": (
        "https://demo:PLACEHOLDER@catalog.example.test"
        "/catalog/items/item-001?lang=vi&session_id=PLACEHOLDER#debug"
    ),
    "fetched_at": "2025-01-15T08:30:00Z",
    "extractor_version": "mock-extractor-1",
}


def expect_error(candidate: dict[str, object], code: str) -> None:
    try:
        build_record(candidate)
    except ContractError as exc:
        assert str(exc) == code
    else:
        raise AssertionError("expected_contract_error")


if __name__ == "__main__":
    record = build_record(MOCK)
    assert record["title"] == "Sổ tay mẫu"
    assert record["availability"] == "unknown"
    assert record["source_url"] == (
        "https://catalog.example.test/catalog/items/item-001?lang=vi"
    )
    assert record["fetched_at"] == MOCK["fetched_at"]
    assert build_record(record) == record
    assert "session_id" not in json.dumps(record)
    assert "PLACEHOLDER" not in json.dumps(record)
    # Không làm thay đổi từ điển đầu vào.
    assert MOCK["title"] == "  Sổ tay mẫu  "

    missing_price = dict(MOCK)
    del missing_price["price_vnd"]
    expect_error(missing_price, "missing_required_field")
    expect_error({**MOCK, "price_vnd": True}, "invalid_price_vnd")
    expect_error({**MOCK, "title": "   "}, "invalid_title")
    expect_error({**MOCK, "fetched_at": "2025-02-30T08:30:00Z"},
                 "invalid_fetched_at")
    expect_error({**MOCK, "fetched_at": "2025-01-15 08:30:00"},
                 "invalid_fetched_at")
    expect_error({**MOCK, "debug_cookie": "PLACEHOLDER"},
                 "unexpected_field")
    expect_error({**MOCK, "source_url": (
        "https://other.example.test/catalog/items/item-001"
    )}, "invalid_source_url")
    expect_error({**MOCK, "source_url": (
        "https://catalog.example.test/catalog/items/item-002"
    )}, "invalid_source_url")
    expect_error({**MOCK, "source_url": (
        "https://catalog.example.test/catalog/items/item-001?lang=vi&lang=en"
    )}, "ambiguous_source_url")

    # Chỉ in bản ghi mock đã chuẩn hóa, không in MOCK hay URL ban đầu.
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print("Các kiểm tra mock đã qua.")
```

Bản ghi dự kiến được in ra:

```json
{
  "schema_version": 1,
  "source_name": "catalog-demo",
  "source_item_id": "item-001",
  "title": "Sổ tay mẫu",
  "price_vnd": 125000,
  "source_url": "https://catalog.example.test/catalog/items/item-001?lang=vi",
  "fetched_at": "2025-01-15T08:30:00Z",
  "extractor_version": "mock-extractor-1",
  "availability": "unknown"
}
```

Hàm chuẩn hóa có tính ổn định khi áp dụng lại cho bản ghi đã chuẩn hóa: `build_record(record) == record`. Đây là tính chất hữu ích khi một bản ghi đi qua nhiều thành phần. Nó không chứng minh dữ liệu nguồn đúng với thực tế hoặc chứng minh việc lưu dữ liệu đã được cho phép.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Tạo đối tượng mới theo danh sách cho phép:** thành phần ghi chỉ nhận chín trường đầu ra đã công bố, không nhận nguyên từ điển đầu vào. Việc không sửa `MOCK` giúp kiểm tra rằng bộ chuyển đổi không làm thay đổi dữ kiện của ca thử khác; nó không phải lý do để lưu bản sao thô.
2. **Xây lại URL từ cấu phần đã duyệt:** máy chủ và tuyến phải khớp mã hàng, còn query chỉ giữ `lang` hợp lệ. Cách này loại cả thông tin đăng nhập giả lập, query ngoài hợp đồng và fragment thay vì chỉ tìm một tên tham số nhạy cảm.
3. **Tách chuẩn hóa khỏi bịa dữ kiện:** bỏ khoảng trắng và thêm `availability=unknown` là các phép biến đổi đã công bố; tự đặt giá hoặc thời điểm lấy mới không phải chuẩn hóa. Kiểm tra số nguyên loại `bool`, còn kiểm tra thời gian kết hợp mẫu chuỗi với phân tích ngày giờ để ngăn dữ liệu có vẻ đúng nhưng sai nghĩa.
4. **Lỗi không mang dữ liệu thô:** `ContractError` chỉ trả mã cố định, nên nhánh lỗi không vô tình xuất URL gốc hoặc trường thừa. Khi tích hợp, vẫn cần cấu hình hệ thống theo dõi lỗi không chụp biến cục bộ hay toàn bộ payload.

**Trường hợp biên:** Giá `0` hợp lệ, nhưng thiếu giá bị `missing_required_field` và giá `True` bị `invalid_price_vnd`. URL có hai `lang` bị `ambiguous_source_url`, không tự chọn giá trị đầu hoặc cuối; URL trỏ sang mặt hàng khác bị `invalid_source_url`, không tự sửa để hợp thức hóa nguồn. Các nhánh này chặn ghi bản ghi thay vì tạo một đầu ra một phần.

Các `assert` dùng để tự đối chiếu trong bài thực hành; chúng có thể bị tắt khi chạy Python với tùy chọn tối ưu hóa. Các ràng buộc tại ranh giới dữ liệu vẫn dùng `raise ContractError`, không dựa vào `assert`.

### Những giới hạn cố ý của ví dụ

- Mẫu mã hàng, tên nguồn và phiên bản bộ chuyển đổi được cố định để hợp đồng dễ kiểm tra. Không nên nới bằng cách chấp nhận mọi URL hoặc mọi trường.
- Hàm không phân tích HTML, không tìm thông tin cá nhân trong văn bản tự do và không xác minh quyền sử dụng dữ liệu. Bộ mock đã được chọn để không chứa dữ liệu thật.
- Bỏ `session_id` và thông tin đăng nhập khỏi kết quả không xóa chúng khỏi các bản sao bên ngoài hàm. Vì vậy, không được lưu/log đầu vào trước khi gọi hàm rồi coi đầu ra sạch là đã xử lý xong.
- Hàm không kiểm tra `fetched_at` so với đồng hồ hiện tại, để cùng một bộ dữ liệu giả lập có thể chạy lại. Chính sách độ mới và kiểm tra đồng hồ thuộc ngữ cảnh tiếp nhận dữ liệu vận hành.
- URL sau làm sạch chỉ phục vụ truy vết trong phạm vi hợp đồng. Nó có thể không tái hiện một phiên đăng nhập và không được dùng để khôi phục thông tin đăng nhập đã loại bỏ.

## 6. Quy tắc lưu dữ liệu nhạy cảm phải đi cùng lược đồ

Một tài liệu hợp đồng hoàn chỉnh không dừng ở câu “không lưu thông tin cá nhân”. Cần chỉ rõ dữ liệu được phép, nơi lưu, người được xem, thời hạn và cách xóa. Với bài thực hành, không có lý do giữ dữ liệu nhạy cảm dưới bất kỳ hình thức nào.

| Nhóm dữ liệu | Chính sách cho bài thực hành | Lý do |
| --- | --- | --- |
| Mã hàng, tên và giá sản phẩm mock | Được giữ trong bản ghi đã kiểm tra | Đủ cho mục đích học hợp đồng |
| URL nguồn đã làm sạch | Được giữ trong bản ghi | Truy vết mà không giữ phiên hoặc bí mật |
| `fetched_at`, phiên bản hợp đồng, phiên bản bộ chuyển đổi | Được giữ | Giải thích lần quan sát và cách tạo dữ liệu |
| Cookie, header `Authorization`, mật khẩu, khóa API, mã phiên | Không thu thập, không ghi tệp hoặc log | Không phục vụ mục đích của bài |
| Email, số điện thoại, địa chỉ, ID tài khoản thật | Không sử dụng | Không cần cho danh mục giả lập |
| URL gốc có thành phần nhạy cảm | Chỉ là biến tạm với dấu giữ chỗ trong mock; không lưu | Tránh đưa bí mật vào kho dữ liệu |
| HTML đầy đủ, ảnh chụp trình duyệt, trace | Không tạo trong bài | Có thể chứa nhiều dữ liệu ngoài hợp đồng |
| Mã lỗi và số lượng bản ghi bị từ chối | Có thể giữ ở mức tổng hợp | Theo dõi chất lượng mà không chép dữ liệu nguồn |

Trong một dịch vụ thật, tối thiểu cần quyết định thêm:

- **Mục đích và tối thiểu hóa:** chỉ đưa các trường đã duyệt vào bộ chuyển đổi; không tạo kho “lưu hết để sau này dùng”.
- **Quyền truy cập:** tài khoản chạy tác vụ chỉ có quyền cần thiết; người xem thống kê không mặc nhiên có quyền xem bản ghi hay dữ liệu lỗi.
- **Thời hạn:** đặt thời gian lưu cụ thể cho từng lớp dữ liệu. Ví dụ chính sách học tập cục bộ có thể yêu cầu xóa tệp xuất ngay khi tự đối chiếu xong. Không lấy một con số ví dụ làm thời hạn pháp lý chung.
- **Xóa và bản sao:** xử lý tệp xuất, bản ghi lỗi, vùng tạm, log, snapshot và bản sao lưu theo chính sách; không chỉ xóa hàng chính trong cơ sở dữ liệu.
- **Bảo vệ khi lưu và truyền:** dùng các cơ chế mã hóa và phân quyền phù hợp. Mã hóa không biến một trường không cần thiết thành trường nên thu thập.
- **Rà soát nội dung tự do:** nếu một trường có nguy cơ chứa dữ liệu cá nhân, cần cơ chế kiểm soát phù hợp trước khi lưu, hoặc loại bỏ trường đó. Che bằng biểu thức chính quy đơn lẻ không phải bảo đảm ẩn danh.

Băm email, số điện thoại hoặc ID tài khoản không tự biến chúng thành dữ liệu vô danh. Các giá trị có không gian đoán nhỏ có thể bị dò lại; mã băm còn có thể cho phép liên kết các bản ghi. Nếu không cần dữ liệu đó, lựa chọn đúng là không đưa vào quy trình.

### Khi phát hiện dữ liệu ngoài phạm vi

Không tự mở rộng hợp đồng để “cứu” một bản ghi. Dừng việc lưu bản ghi đó, phát mã lỗi hoặc thống kê tối thiểu và đánh giá lại bộ chuyển đổi. Không gửi dữ liệu thô vào hệ thống theo dõi lỗi bên ngoài. Nếu sự cố có thể đã đưa bí mật thật vào log hay kho dữ liệu, cần xử lý theo quy trình sự cố của hệ thống; xóa một trường ở đầu ra sau đó không giải quyết các bản sao đã tồn tại.

## 7. Đưa hợp đồng vào ứng dụng Python

### Trước khi ghi tệp, cơ sở dữ liệu hoặc gửi API

Thành phần ghi chỉ nhận kết quả đã chuẩn hóa. Không để nhánh ghi lỗi hoặc nhánh thử lại bỏ qua kiểm tra. Nếu ghi theo lô, phải quy định rõ lô có tính toàn bộ hay cho phép nhận từng bản ghi; đừng âm thầm bỏ một số hàng rồi thông báo toàn bộ thành công.

Ví dụ, với lô 10 bản ghi giả lập có 8 bản ghi đạt, báo `accepted=8, rejected=2` thay vì báo “đã lưu 10 bản ghi”. Thống kê không cần chứa URL gốc hoặc tiêu đề đầu vào gây lỗi. Nếu cần định danh kỹ thuật để tìm tác vụ, dùng mã tác vụ nội bộ không mang dữ liệu cá nhân và không mã hóa bí mật vào mã đó.

Cơ sở dữ liệu vẫn nên có các ràng buộc tương ứng như không cho null ở trường bắt buộc và kiểm tra giá không âm. Kiểm tra ở Python giúp báo lỗi có chủ đích; ràng buộc ở nơi lưu giúp chống các đường ghi khác tạo dữ liệu sai. Hai lớp không thay thế nhau.

### Tách trạng thái hiện tại khỏi lịch sử quan sát

Với bảng trạng thái hiện tại, khóa duy nhất `(source_name, source_item_id)` phù hợp để cập nhật cùng sản phẩm. Khi tác vụ chạy trễ, phải tránh để quan sát cũ ghi đè quan sát mới; so sánh `fetched_at` theo kiểu thời gian đã phân tích, không dựa vào thứ tự tác vụ hoàn tất.

Với bảng lịch sử, giữ nhiều lần quan sát nhưng quy định cách nhận diện lần thử lại của cùng một lần quan sát. Có thể dùng ID lần quan sát được tạo một lần ở đầu tác vụ và giữ nguyên khi thử lại. Không coi mọi lần ghi lại là một quan sát mới và không mặc nhiên dùng giá bằng nhau để kết luận trùng.

### Quản lý phiên bản

`schema_version` thay đổi khi ý nghĩa hoặc cấu trúc công bố thay đổi. `extractor_version` thay đổi khi cách chuyển đổi nguồn thay đổi, ngay cả khi hợp đồng đầu ra giữ nguyên.

Ví dụ:

- Sửa cách bỏ khoảng trắng ở tên trong bộ chuyển đổi có thể cần phiên bản bộ chuyển đổi mới.
- Đổi `price_vnd` thành một cấu trúc đa tiền tệ là thay đổi hợp đồng.
- Bắt buộc thêm trường mới sẽ làm bên tạo bản ghi cũ không còn đáp ứng hợp đồng.
- Thêm trường tùy chọn vẫn cần kế hoạch tương thích nếu bên nhận hiện tại từ chối trường thừa như ví dụ này.

Không chỉ sửa bộ kiểm tra và hy vọng mọi dữ liệu cũ vẫn đọc được. Cần nêu rõ bên nào phát phiên bản nào, bên nào nhận phiên bản nào, dữ liệu cũ có chuyển đổi không và cách giữ đúng nghĩa thời gian, đơn vị trong quá trình chuyển đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `if not price` để phát hiện thiếu giá; dùng `isinstance(price, int)` làm kiểm tra duy nhất | Giá `0` bị coi là thiếu, trong khi `True` lại được nhận như số nguyên | Kiểm tra trường bắt buộc theo tập khóa; kiểm tra `type(price) is int` và `price >= 0`. Thử riêng `0`, `True`, chuỗi giá và trường bị thiếu. |
| Dùng `candidate.get("availability") or "unknown"` | Gộp `None`, chuỗi rỗng và thiếu trường thành một trường hợp, làm mất dấu dữ liệu sai | Chỉ đặt mặc định khi thiếu khóa bằng `get("availability", "unknown")`; kiểm tra kiểu và tập giá trị sau đó, từ chối `None`. |
| Chỉ xóa query tên `token` rồi ghi URL gốc vào log lỗi | Bí mật có thể còn trong userinfo, fragment, query khác hoặc đường dẫn; đầu ra sạch không làm sạch bản log trước đó | Duyệt máy chủ và tuyến, xây lại URL theo allowlist, chỉ giữ `lang` hợp lệ. Log mã lỗi cố định, không log đầu vào, kể cả khi làm sạch thất bại. |
| Gán thời gian hiện tại khi xử lý lại; chỉ dùng regex kiểm tra ngày | Sai sự kiện của `fetched_at`; ngày không tồn tại vẫn có thể qua regex | Giữ mốc nhận xong đầu vào của lần quan sát. Phân tích ngày giờ sau khi kiểm tra mẫu UTC; từ chối mốc thiếu múi giờ hoặc ngày không hợp lệ. |
| Thêm `raw_html` hoặc `debug_cookie` vào bản ghi để tiện điều tra | Vượt hợp đồng và có thể đưa dữ liệu nhạy cảm vào nơi lưu hay công cụ theo dõi lỗi | Từ chối trường thừa với `unexpected_field`; chẩn đoán bằng mã lỗi và số lượng tổng hợp, không âm thầm mở rộng danh sách trường. |
| Cập nhật bảng trạng thái theo thứ tự tác vụ hoàn tất | Tác vụ chậm có thể ghi quan sát cũ đè lên quan sát mới | So sánh `fetched_at` đã phân tích trong thao tác cập nhật có điều kiện; quy định riêng cách xử lý mốc bằng nhau và lần thử lại. |

## Bài thực hành

Dùng nguyên bộ `MOCK` trong bài, chỉ tạo bản sao trong bộ nhớ. Không thêm nguồn thật, tài khoản thật hoặc hoạt động mạng.

1. **Giá và kiểu:** Từ hai bản sao `MOCK` độc lập, lần lượt đặt `price_vnd=0` và `price_vnd="125000"`. Viết phép kiểm tra bản ghi thứ nhất giữ nguyên giá `0` và bản ghi thứ hai trả đúng mã lỗi; nêu vì sao không dùng kiểm tra truthiness.
2. **Thiếu khác null:** Tạo một bản sao có `availability=None` và một bản sao không có khóa `availability`. Dự đoán rồi viết kiểm tra cho mã lỗi của bản thứ nhất và giá trị mặc định của bản thứ hai; giải thích khác biệt theo hợp đồng.
3. **Tuyến đường sai:** Trong một bản sao mới, đổi URL thành `https://catalog.example.test/accounts/PLACEHOLDER`. Nêu mã lỗi mong đợi và quyết định có nên “sửa” thành URL sản phẩm không; đầu ra cần một ca kiểm tra lỗi và lý do bảo toàn truy vết.
4. **Loại query ngoài hợp đồng:** Trong bản sao mới, đặt URL thành `https://catalog.example.test/catalog/items/item-001?lang=vi&access_token=PLACEHOLDER#debug`. Viết kiểm tra URL đầu ra đúng giá trị chuẩn và toàn bộ JSON đầu ra không chứa `access_token`, `PLACEHOLDER` hoặc `#debug`. Không in URL đầu vào hay ghi thêm trường debug.
5. **Quan sát đến trễ:** Tạo hai bản sao cùng `source_item_id`: A có `fetched_at=2025-01-15T08:30:00Z`, B có `fetched_at=2025-01-15T08:35:00Z`. B hoàn tất xử lý trước A. Viết quy tắc cập nhật trạng thái mới nhất và nêu thời gian cuối phải giữ, đồng thời chỉ rõ trường hợp nào cần chính sách riêng khi hai mốc bằng nhau.
6. **Thiết kế chẩn đoán tối thiểu:** Với bản sao thêm `raw_html="<p>Trang mock</p>"`, nêu mã lỗi mong đợi và vì sao trường này phải bị chặn dù các trường khác đúng. Đề xuất đầu ra chẩn đoán không chứa HTML hoặc URL gốc, kèm hai điều kiện nghiệm thu cho luồng ghi và luồng lỗi.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Dùng `assert build_record({**MOCK, "price_vnd": 0})["price_vnd"] == 0` và `expect_error({**MOCK, "price_vnd": "125000"}, "invalid_price_vnd")`. Số không thuộc miền hợp lệ, nên `if not price` sẽ loại nhầm. Chuỗi giá sai kiểu; nếu nguồn dùng văn bản thì cần bước chuyển đổi có quy tắc riêng, không nới hợp đồng đầu ra.
2. `expect_error({**MOCK, "availability": None}, "invalid_availability")`; với `MOCK` vốn thiếu trường này, `assert build_record(dict(MOCK))["availability"] == "unknown"`. Mặc định chỉ áp dụng cho thiếu khóa; nhận `None` sẽ che giấu giá trị ngoài miền mà nguồn đã gửi.
3. Gọi `expect_error` với bản sao URL đã đổi và mã `invalid_source_url`. Không tự dựng URL sản phẩm vì đầu vào thực tế trỏ sang tài khoản; sửa như vậy sẽ làm sai xuất xứ thay vì chuẩn hóa một địa chỉ hợp lệ.
4. URL chuẩn là `https://catalog.example.test/catalog/items/item-001?lang=vi`. Sau `record = build_record(candidate)`, kiểm tra URL bằng phép so sánh bằng và kiểm tra từng chuỗi cấm không xuất hiện trong `json.dumps(record)`. Chỉ `lang` hợp lệ được giữ; không ghi URL trước làm sạch hoặc dùng nó trong thông báo lỗi rồi coi kiểm tra đầu ra là đủ.
5. Chỉ thay trạng thái khi mốc quan sát đến lớn hơn mốc đang giữ, sau khi phân tích thời gian; kết quả cuối là `2025-01-15T08:35:00Z` của B. Thứ tự xử lý không đổi thứ tự quan sát. Mốc bằng nhau cần quy tắc thử lại hoặc định danh quan sát riêng, vì độ chính xác đến giây không bảo đảm duy nhất và không đủ để tùy ý chọn một bản ghi khác nội dung.
6. Trả `unexpected_field` vì `raw_html` ngoài danh sách cho phép và có thể chứa dữ liệu ngoài mục đích. Chẩn đoán có thể chỉ là `{"error_code": "unexpected_field", "rejected_count": 1}`. Điều kiện thứ nhất: bản ghi lỗi không được chuyển sang nơi lưu chính. Điều kiện thứ hai: log chỉ có mã lỗi và thống kê, không có HTML, URL gốc hay bản sao đầu vào; điều tra thêm phải có thiết kế chính sách riêng.

</details>

## Câu hỏi tự kiểm tra

1. `schema_version` và `extractor_version` mô tả hai loại thay đổi nào? Vì sao không gộp chúng?
2. Vì sao `isinstance(True, int)` không đủ để xác nhận giá trong hợp đồng này?
3. Nếu `build_record(record) == record`, điều đó có chứng minh dữ liệu đúng thực tế và được phép lưu không?
4. Vì sao không dùng riêng `fetched_at` làm khóa duy nhất cho mọi lần quan sát?
5. Băm email hoặc ID tài khoản trước khi lưu có tự đáp ứng nguyên tắc tối thiểu hóa và vô danh hóa không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `schema_version` mô tả cấu trúc và ý nghĩa bản ghi; `extractor_version` mô tả cách bộ chuyển đổi tạo ra nó. Sửa bộ chuyển đổi có thể giữ nguyên đầu ra, còn đổi đơn vị hoặc bắt buộc thêm trường có thể phá tương thích; tách hai phiên bản giúp truy vết đúng loại thay đổi.
2. Trong Python, `bool` là lớp con của `int`, nên phép kiểm tra đó trả đúng. Giá yêu cầu số nguyên không âm nhưng không nhận boolean, vì vậy dùng `type(price) is int` cùng kiểm tra miền giá trị.
3. Không. Đẳng thức chỉ cho thấy phép chuẩn hóa ổn định khi áp dụng lại, không chứng minh sự thật của nội dung, quyền thu thập hoặc sự phù hợp của từng trường với chính sách lưu.
4. Nhiều sản phẩm hoặc nhiều lần quan sát có thể cùng giây; lần thử lại còn có thể lặp mốc cũ. Cần khóa sản phẩm và định danh hoặc quy tắc nhận diện lần quan sát riêng theo mô hình lưu, không suy duy nhất từ độ chính xác của thời gian.
5. Không. Giá trị băm vẫn có thể bị dò hoặc dùng để liên kết bản ghi; phép băm cũng không tạo ra mục đích cần thiết cho dữ liệu. Nếu không cần email hay ID tài khoản, phải loại khỏi luồng thay vì thu thập rồi băm.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu đủ trường bắt buộc, kiểu, đơn vị và phiên bản; giá không âm và boolean bị từ chối.
- [ ] Kiểm tra riêng thiếu trường, chuỗi rỗng và `null`; mặc định chỉ xuất hiện ở trường đã công bố.
- [ ] Xác nhận trường thừa bị `unexpected_field` và đầu ra chỉ có các trường cho phép, không có bản sao dữ liệu thô.
- [ ] Thử URL sai máy chủ, sai mã hàng và sai tuyến; tất cả đều bị từ chối thay vì tự sửa nguồn.
- [ ] Xác nhận URL đầu ra bỏ userinfo, fragment và mọi query ngoài danh sách; hai `lang` gây lỗi thay vì chọn tùy ý.
- [ ] Kiểm tra ngày không tồn tại và thời gian thiếu múi giờ bị từ chối; `fetched_at` giữ đúng mốc quan sát khi xử lý lại.
- [ ] Rà cả nhánh lỗi, thử lại và công cụ theo dõi lỗi: không ghi URL gốc, payload, cookie hoặc biến cục bộ chứa đầu vào.
- [ ] Xác định điều kiện cập nhật trạng thái theo thời điểm quan sát và chính sách chống trùng khi giữ lịch sử hoặc thử lại.
- [ ] Ghi rõ mục đích, người được truy cập, thời hạn và cách xóa các bản sao nếu nối nơi lưu; loại trường văn bản tự do chưa được duyệt.
- [ ] Đối chiếu bằng fixture tự tạo, không dùng dữ liệu cá nhân thật, tài khoản thật, truy cập mạng, ảnh chụp hoặc trace trình duyệt.

## Kết luận

Hợp đồng tốt làm rõ cả **dữ liệu là gì** lẫn **dữ liệu nào được phép tồn tại**. Với dữ liệu web và trình duyệt trong ứng dụng Python, cần chốt trường bắt buộc, kiểu, đơn vị, định danh, URL nguồn đã làm sạch và thời điểm quan sát trước khi nối sang tác vụ nền, API hoặc nơi lưu. Chuẩn hóa có giới hạn, từ chối dữ liệu không đủ điều kiện và không lưu dữ liệu thô để tiện gỡ lỗi là những quyết định giúp hợp đồng có giá trị trong vận hành, thay vì chỉ là danh sách tên cột.

## Tài liệu tham khảo

- [Python — urllib.parse](https://docs.python.org/3/library/urllib.parse.html): Tra cứu `urlsplit`, `parse_qsl`, `urlencode`, `urlunsplit` và lưu ý rằng tách URL không thay thế kiểm tra an toàn theo chính sách nguồn.
- [Python — datetime](https://docs.python.org/3/library/datetime.html): Tra cứu `strptime`, `timezone.utc`, `isoformat` và phân biệt thời gian có múi giờ với thời gian không có múi giờ.
- [Python — json](https://docs.python.org/3/library/json.html): Tra cứu cách chuyển bản ghi đã kiểm tra thành JSON; tuần tự hóa không tự thực hiện kiểm tra hợp đồng hay loại dữ liệu nhạy cảm.
- [IETF — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu biểu diễn thời điểm có múi giờ. Bài học chủ động chọn tập con UTC đến giây với hậu tố `Z`, không nhận mọi biến thể hợp lệ của RFC.
