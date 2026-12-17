# Kiểm chứng bộ trích xuất dùng BeautifulSoup hoặc lxml với XPath bằng HTML mẫu, phân trang và checkpoint

> **Trọng tâm bài học:** Kiểm chứng dữ liệu trích xuất từ HTML mẫu bằng đáp án độc lập, rồi kiểm chứng phân trang và khả năng tiếp tục sau lỗi. **Nguyên tắc cốt lõi:** Chỉ xác nhận một trang khi dữ liệu hợp lệ và con trỏ tiếp tục đã được lưu cùng nhau; chọn được phần tử không đồng nghĩa với thu được dữ liệu đúng.

## Mục tiêu học tập

- Thiết kế hợp đồng sản phẩm và hợp đồng trang có điều kiện chấp nhận, từ chối rõ ràng.
- Kiểm chứng XPath tương đối, token lớp và văn bản lồng thẻ bằng HTML mẫu có phần tử gây nhiễu.
- Viết kiểm thử so sánh đầy đủ đầu ra, phân biệt biến đổi HTML không liên quan với vi phạm hợp đồng.
- Thiết kế checkpoint chứa dữ liệu và tiến độ nhất quán, phát hiện chu kỳ và bản ghi xung đột.
- Kiểm chứng dừng, tiếp tục và lỗi đọc hoặc ghi bằng bộ đọc trang ngoại tuyến và trạng thái riêng cho từng ca.

Một bộ trích xuất có thể chạy không phát sinh ngoại lệ nhưng vẫn tạo dữ liệu sai: mọi dòng đều nhận tên của sản phẩm đầu tiên, giá bị chuyển thành số sai, một trang bị bỏ qua khi tiếp tục sau lỗi hoặc dữ liệu bị nhân đôi khi chạy lại. Vì vậy, tiêu chí thành công không phải là “tìm được vài phần tử HTML”, mà là **thu được đúng dữ liệu theo hợp đồng, phát hiện sai lệch và tiếp tục mà không làm mất dữ liệu đã xác nhận**.

Bài học thuộc phạm vi phát triển ứng dụng Python: tách logic phân tích HTML khỏi nguồn đọc trang, viết kiểm thử cho dữ liệu đầu ra và lưu tiến độ đủ chặt để tích hợp sau này vào công cụ dòng lệnh hoặc tác vụ nền. Ví dụ chọn `lxml` với XPath. Nếu dùng BeautifulSoup, các hợp đồng dữ liệu, bộ ca kiểm thử và nguyên tắc checkpoint vẫn giữ nguyên; chỉ phần truy vấn DOM thay đổi.

Toàn bộ thực hành dùng HTML tự tạo và một bảng trang trong bộ nhớ. Không truy cập website, không điều khiển trình duyệt, không thực hiện yêu cầu HTTP và không kiểm thử lỗ hổng của trình phân tích. “Phân trang” ở đây chỉ là lần theo các khóa giả lập đã cho phép.

## 1. Chốt hợp đồng trước khi viết XPath

Ứng dụng mẫu đọc một danh mục sản phẩm nội bộ giả lập. Mỗi sản phẩm có ba trường:

| Trường | Hợp đồng | Khi vi phạm |
|---|---|---|
| `id` | Chuỗi dạng `p-001`, ổn định giữa các trang | Dừng xử lý trang |
| `title` | Văn bản không rỗng, chuẩn hóa khoảng trắng, tối đa 120 ký tự | Dừng xử lý trang |
| `price_vnd` | Số nguyên VND lớn hơn 0 | Dừng xử lý trang |

Giá nguồn chỉ chấp nhận dạng `250.000 đ` hoặc `250000 đ`, có thể có khoảng trắng thừa được chuẩn hóa. Không suy đoán `250,00` là 250 hay 25.000; không đổi giá thiếu thành `0`. Thuộc tính `data-currency` bắt buộc bằng `VND`.

Hợp đồng ở cấp trang:

- Đúng một vùng `main#catalog` có dấu phiên bản mẫu `data-template="catalog-v1"`.
- Chỉ đọc các `article` con trực tiếp có **token lớp** `card`. Không lấy quảng cáo hoặc đề xuất bên ngoài vùng này.
- Mỗi thẻ có đúng một tiêu đề và đúng một giá.
- Không trùng `id` trong cùng trang. Giữa hai trang có thể có phần giao nhau, nhưng bản ghi cùng `id` phải giống nhau hoàn toàn.
- Có tối đa một liên kết `rel="next"` trong vùng điều hướng phân trang.
- Khóa trang tiếp theo phải thuộc tập khóa mẫu đã cho phép. Không giải quyết URL hoặc chuyển sang nguồn bên ngoài.
- Danh mục rỗng chỉ hợp lệ khi có `data-empty="true"`, không có thẻ sản phẩm và không có trang kế tiếp.

Đây là hợp đồng của bộ dữ liệu mẫu, không phải quy luật chung cho mọi website. Nếu sản phẩm thật có giá bằng 0, nhiều đơn vị tiền tệ hoặc trường tùy chọn, phải thay hợp đồng và ca kiểm thử một cách có chủ đích.

## 2. Chuẩn bị hai trang mẫu và kết quả chuẩn

Các đoạn mã dùng Python 3.10 trở lên, `lxml` và `pytest` đã có trong môi trường kiểm thử. Trong dự án thực, ghi nhận và khóa phiên bản phụ thuộc theo quy trình của dự án. Sau khi chuẩn bị môi trường, các kiểm thử bên dưới chạy hoàn toàn ngoại tuyến.

Cấu trúc minh họa:

```text
extractor.py
samples.py
test_extractor.py
```

Tạo `samples.py`:

```python
PAGE_1 = """<!doctype html>
<html lang="vi"><body>
  <aside>
    <article class="card" data-id="advertisement">
      <h2 class="title">Không thuộc danh mục</h2>
    </article>
  </aside>
  <main id="catalog" data-template="catalog-v1">
    <article class="card featured" data-id="p-001">
      <h2 class="title"> Bộ <b>gõ</b> mẫu </h2>
      <span class="price" data-currency="VND">1.250.000 đ</span>
    </article>
    <article class="card" data-id="p-002">
      <h2 class="title">Đèn bàn</h2>
      <span class="price" data-currency="VND">250.000 đ</span>
    </article>
    <article class="discard" data-id="not-a-product"></article>
  </main>
  <nav aria-label="Phân trang">
    <a rel="next" href="/mau/2.html">Tiếp</a>
  </nav>
</body></html>"""

PAGE_2 = """<!doctype html>
<html lang="vi"><body>
  <main id="catalog" data-template="catalog-v1">
    <article class="card" data-id="p-002">
      <h2 class="title">Đèn bàn</h2>
      <span class="price" data-currency="VND">250.000 đ</span>
    </article>
    <article class="card" data-id="p-003">
      <h2 class="title">Sổ tay</h2>
      <span class="price" data-currency="VND">75.000 đ</span>
    </article>
  </main>
  <nav aria-label="Phân trang"></nav>
</body></html>"""

PAGES = {"/mau/1.html": PAGE_1, "/mau/2.html": PAGE_2}
```

Kết quả chuẩn sau hai trang là **ba** sản phẩm, không phải bốn:

| id | title | price_vnd |
|---|---|---:|
| p-001 | Bộ gõ mẫu | 1250000 |
| p-002 | Đèn bàn | 250000 |
| p-003 | Sổ tay | 75000 |

Tập kết quả chuẩn do người viết kiểm thử xác định từ HTML mẫu. Không gọi chính bộ trích xuất để tạo “expected”, vì như vậy lỗi của bộ trích xuất có thể được sao chép sang đáp án.

## 3. Viết phần trích xuất như một hàm thuần

Hàm trích xuất chỉ nhận chuỗi HTML, khóa trang hiện tại và tập khóa được phép. Nó không đọc mạng, không ghi tệp, không cập nhật checkpoint. Nhờ vậy có thể kiểm thử lỗi cấu trúc và lỗi dữ liệu mà không cần máy chủ hoặc trình duyệt.

Tạo phần đầu của `extractor.py`:

```python
from dataclasses import asdict, dataclass
from pathlib import Path
import json
import os
import re
import tempfile
from typing import Callable, Collection

from lxml import etree, html


class ValidationError(ValueError):
    """HTML hoặc dữ liệu không đáp ứng hợp đồng."""


@dataclass(frozen=True)
class Product:
    id: str
    title: str
    price_vnd: int


@dataclass(frozen=True)
class Page:
    products: tuple[Product, ...]
    next_page: str | None


def text_of(node) -> str:
    # Ghép nội dung theo thứ tự DOM rồi chuẩn hóa khoảng trắng.
    return " ".join("".join(node.itertext()).split())


def class_token(name: str) -> str:
    # Chỉ dùng tên token cố định trong mã, không nhận XPath từ bên ngoài.
    return (
        "contains(concat(' ', normalize-space(@class), ' '), "
        f"' {name} ')"
    )


def exactly_one(nodes, label: str):
    if len(nodes) != 1:
        raise ValidationError(f"{label}: cần 1 phần tử, nhận {len(nodes)}")
    return nodes[0]


def valid_product(product: Product) -> None:
    if not isinstance(product.id, str) or not re.fullmatch(
        r"p-[0-9]{3}", product.id
    ):
        raise ValidationError("id không đúng hợp đồng")
    if (
        not isinstance(product.title, str)
        or not product.title
        or len(product.title) > 120
        or product.title != " ".join(product.title.split())
    ):
        raise ValidationError("title không đúng hợp đồng")
    # bool là lớp con của int trong Python; không chấp nhận True làm giá.
    if type(product.price_vnd) is not int or product.price_vnd <= 0:
        raise ValidationError("price_vnd phải là số nguyên dương")


def parse_price(value: str) -> int:
    match = re.fullmatch(
        r"([1-9][0-9]{0,2}(?:\.[0-9]{3})+|[1-9][0-9]*|0) đ",
        value,
    )
    if match is None:
        raise ValidationError("Định dạng giá không hợp lệ")
    amount = int(match.group(1).replace(".", ""))
    if amount <= 0:
        raise ValidationError("Giá phải lớn hơn 0")
    return amount


def parse_page(
    source: str, page_key: str, allowed_pages: Collection[str]
) -> Page:
    if page_key not in allowed_pages:
        raise ValidationError("Trang hiện tại ngoài tập mẫu")
    if not isinstance(source, str) or not source.strip():
        raise ValidationError("HTML rỗng hoặc không phải chuỗi")
    encoded = source.encode("utf-8")
    if len(encoded) > 64_000:
        raise ValidationError("HTML vượt giới hạn mẫu 64.000 byte")

    parser = etree.HTMLParser(encoding="utf-8", no_network=True, recover=True)
    try:
        root = html.fromstring(encoded, parser=parser)
    except (etree.ParserError, etree.XMLSyntaxError) as exc:
        raise ValidationError("Không phân tích được HTML") from exc

    main = exactly_one(root.xpath("//main[@id='catalog']"), "catalog")
    if main.get("data-template") != "catalog-v1":
        raise ValidationError("Không đúng phiên bản mẫu catalog-v1")

    products = []
    seen_ids = set()
    for card in main.xpath(f"./article[{class_token('card')}]"):
        product_id = card.get("data-id")
        title_node = exactly_one(
            card.xpath(f".//h2[{class_token('title')}]"), "title"
        )
        price_node = exactly_one(
            card.xpath(f".//span[{class_token('price')}]"), "price"
        )
        if price_node.get("data-currency") != "VND":
            raise ValidationError("Đơn vị tiền tệ phải là VND")
        product = Product(
            product_id, text_of(title_node), parse_price(text_of(price_node))
        )
        valid_product(product)
        if product.id in seen_ids:
            raise ValidationError("Trùng id trong cùng trang")
        seen_ids.add(product.id)
        products.append(product)

    next_links = root.xpath(
        "//nav[@aria-label='Phân trang']/a["
        "contains(concat(' ', normalize-space(@rel), ' '), ' next ')]"
    )
    if len(next_links) > 1:
        raise ValidationError("Có nhiều liên kết next")
    next_page = None
    if next_links:
        next_page = next_links[0].get("href")
        if next_page not in allowed_pages:
            raise ValidationError("Trang kế tiếp ngoài tập mẫu")
        if next_page == page_key:
            raise ValidationError("Trang tự trỏ tới chính nó")

    empty_marker = main.get("data-empty")
    if empty_marker not in (None, "true"):
        raise ValidationError("Dấu danh mục rỗng không hợp lệ")
    if not products and not (empty_marker == "true" and next_page is None):
        raise ValidationError("Không có sản phẩm nhưng thiếu dấu kết thúc rỗng")
    if products and empty_marker is not None:
        raise ValidationError("Danh mục vừa có sản phẩm vừa báo rỗng")
    return Page(tuple(products), next_page)
```

### Những chi tiết XPath cần kiểm chứng

**Phạm vi tương đối.** Khi đang ở từng `card`, dùng `.//h2`, không dùng `//h2`. Biểu thức bắt đầu bằng `//` có thể tìm từ gốc tài liệu, khiến trường của nhiều sản phẩm bị lấy từ cùng một nơi. Kiểm thử ít nhất hai sản phẩm khác tên sẽ phát hiện lỗi mà mẫu chỉ có một sản phẩm không thấy được.

**Token lớp.** `contains(@class, 'card')` có thể khớp cả `discard`. Mẫu `concat` và `normalize-space` so sánh token, nên vẫn nhận `class="card featured"` mà không nhận `class="discard"`.

**Số lượng phần tử.** `.xpath(...)[0]` bỏ qua trường hợp nhiều kết quả và tạo lỗi khó đọc khi không có kết quả. `exactly_one` biến hai tình huống này thành lỗi hợp đồng rõ ràng.

**Văn bản lồng thẻ.** `text()` chỉ lấy nút văn bản trực tiếp trong nhiều cách dùng XPath; nó không tương đương toàn bộ nội dung hiển thị của tiêu đề. Ở đây `itertext()` gom văn bản con, rồi chuẩn hóa khoảng trắng. Quy tắc này không tự thêm khoảng cách giữa các thẻ: `<b>Bộ</b><i>gõ</i>` có nội dung văn bản `Bộgõ`. Nếu muốn cách xử lý khác, phải định nghĩa riêng và có fixture tương ứng.

**HTML không hoàn hảo.** `recover=True` cho phép parser dựng cây từ một số HTML thiếu thẻ đóng. Điều đó không chứng minh dữ liệu đúng. Các kiểm tra vùng danh mục, số lượng trường, tiền tệ và giá vẫn là hàng rào chính. `no_network=True` là một cấu hình phòng vệ của parser, không thay thế giới hạn kích thước đầu vào, kiểm soát nguồn hay cô lập tác vụ trong một hệ thống thực.

## 4. Kiểm thử đầu ra và các biến thể có chủ đích

Tạo phần đầu của `test_extractor.py`:

```python
import json

import pytest

import extractor as ex
from samples import PAGE_1, PAGE_2, PAGES


ALLOWED = frozenset(PAGES)


def test_exact_products_and_next_page():
    result = ex.parse_page(PAGE_1, "/mau/1.html", ALLOWED)
    assert result.products == (
        ex.Product("p-001", "Bộ gõ mẫu", 1250000),
        ex.Product("p-002", "Đèn bàn", 250000),
    )
    assert result.next_page == "/mau/2.html"


def test_last_page_has_no_next():
    result = ex.parse_page(PAGE_2, "/mau/2.html", ALLOWED)
    assert [p.id for p in result.products] == ["p-002", "p-003"]
    assert result.next_page is None


def test_irrelevant_markup_changes_do_not_change_output():
    changed = PAGE_1.replace(
        'class="card featured" data-id="p-001"',
        'data-id="p-001" class="featured card"',
    ).replace("Đèn bàn", "  Đèn\n      bàn  ")
    assert ex.parse_page(changed, "/mau/1.html", ALLOWED) == ex.parse_page(
        PAGE_1, "/mau/1.html", ALLOWED
    )


@pytest.mark.parametrize("bad_price", ["250,00 đ", "N/A", "0 đ", "25.00 đ"])
def test_invalid_price_is_not_replaced_by_zero(bad_price):
    changed = PAGE_1.replace("250.000 đ", bad_price)
    with pytest.raises(ex.ValidationError):
        ex.parse_page(changed, "/mau/1.html", ALLOWED)


@pytest.mark.parametrize(
    "old,new",
    [
        ('class="title"', 'class="renamed-title"'),
        ('data-currency="VND"', 'data-currency="USD"'),
        ('data-id="p-002"', 'data-id="p-001"'),
        ('href="/mau/2.html"', 'href="/mau/unknown.html"'),
        ('href="/mau/2.html"', 'href="/mau/1.html"'),
        ('data-template="catalog-v1"', 'data-template="catalog-v2"'),
    ],
)
def test_contract_breaks_are_explicit(old, new):
    with pytest.raises(ex.ValidationError):
        ex.parse_page(PAGE_1.replace(old, new), "/mau/1.html", ALLOWED)


def test_multiple_next_links_are_ambiguous():
    changed = PAGE_1.replace(
        "</nav>", '<a rel="next" href="/mau/2.html">Tiếp nữa</a></nav>'
    )
    with pytest.raises(ex.ValidationError, match="nhiều liên kết next"):
        ex.parse_page(changed, "/mau/1.html", ALLOWED)


def test_empty_catalog_requires_explicit_marker():
    empty = '<main id="catalog" data-template="catalog-v1"></main>'
    with pytest.raises(ex.ValidationError):
        ex.parse_page(empty, "/mau/1.html", ALLOWED)
    marked = empty.replace('id="catalog"', 'id="catalog" data-empty="true"')
    assert ex.parse_page(marked, "/mau/1.html", ALLOWED) == ex.Page((), None)
```

Không chỉ kiểm tra `len(result) > 0`. Một tập dữ liệu có đúng số dòng vẫn có thể sai giá, đảo tên hoặc lấy nhầm vùng HTML. Ca đầu tiên kiểm tra toàn bộ các trường của hai dòng, đồng thời chứng minh quảng cáo và lớp `discard` không lọt vào kết quả.

Ca “thay đổi không liên quan” kiểm chứng tính ổn định: đảo thứ tự thuộc tính, thứ tự token lớp và khoảng trắng không làm thay đổi kết quả. Ngược lại, đổi tên trường, mẫu danh mục hoặc đơn vị tiền tệ là thay đổi có ý nghĩa nên phải thất bại rõ ràng, không âm thầm trả danh sách rỗng.

Có thể bổ sung các ca thiếu `data-id`, hai `main#catalog`, hai tiêu đề trong một thẻ, HTML trống, giá có khoảng trắng không ngắt và đầu vào vượt giới hạn. Mỗi ca cần một kỳ vọng cụ thể; không coi “không ném ngoại lệ” là bằng chứng duy nhất.

## 5. Checkpoint phải biểu diễn phần việc đã hoàn tất

Checkpoint không nên chỉ là “trang vừa đọc”. Nó cần trả lời: **đầu ra nào đã được xác nhận bền vững, và đơn vị công việc nào sẽ xử lý tiếp theo?**

Ví dụ lưu một snapshot JSON nhỏ có cả dữ liệu lẫn tiến độ:

```json
{
  "version": 1,
  "job_key": "catalog-demo-v1",
  "start_page": "/mau/1.html",
  "next_page": "/mau/2.html",
  "visited": ["/mau/1.html"],
  "products": [
    {"id": "p-001", "title": "Bộ gõ mẫu", "price_vnd": 1250000},
    {"id": "p-002", "title": "Đèn bàn", "price_vnd": 250000}
  ]
}
```

Ý nghĩa chính xác:

- `visited` chỉ chứa các trang đã phân tích, kiểm tra và đưa dữ liệu vào snapshot thành công.
- `next_page` là trang **chưa xử lý**, hoặc `null` khi đã hoàn tất.
- `job_key` nhận diện tập dữ liệu và hợp đồng. Khi đổi dữ liệu mẫu hoặc quy tắc trích xuất, đổi khóa hoặc thực hiện chuyển đổi trạng thái có kiểm soát.
- `version` là phiên bản định dạng checkpoint, không phải phiên bản website.
- `products` dùng `id` để đối chiếu và khử trùng, không dựa vào vị trí trên trang.

Thứ tự sai rất thường gặp:

```text
đọc trang → tăng checkpoint → ghi dữ liệu
```

Nếu lỗi sau khi tăng checkpoint nhưng trước khi ghi dữ liệu, lần chạy sau sẽ bỏ qua dữ liệu chưa lưu. Trong ví dụ này, trạng thái mới được ghi vào tệp tạm cùng thư mục, rồi thay thế checkpoint cũ bằng `os.replace`. Dữ liệu và con trỏ nằm chung một snapshot nên không có hai tệp độc lập phải cố đồng bộ.

```text
đọc trang → parse → validate → hợp nhất theo id
         → tạo snapshot mới → ghi tệp tạm → thay checkpoint
```

```mermaid
flowchart TD
    A["Nạp và kiểm tra checkpoint"] --> B{"Còn next_page?"}
    B -->|Có| C["Đọc HTML từ bảng mẫu được phép"]
    B -->|Không| J["Kết thúc với dữ liệu đã xác nhận"]
    C --> D["Phân tích HTML và kiểm tra hợp đồng"]
    D --> E["Hợp nhất theo id và kiểm tra xung đột"]
    E --> F["Tạo snapshot dữ liệu cùng con trỏ mới"]
    F --> G["Ghi tệp tạm rồi thay checkpoint"]
    G --> H["Xác nhận trang và cập nhật trạng thái trong bộ nhớ"]
    H --> B
    C -->|Lỗi đọc| I["Báo lỗi và giữ snapshot đã xác nhận"]
    D -->|Sai hợp đồng| I
    E -->|Xung đột| I
    G -->|Thay tệp thất bại| I
```

Nếu lỗi trước lúc thay thế, checkpoint cũ vẫn là căn cứ tiếp tục. Nếu lỗi sau khi thay thế thành công, trạng thái mới đã chứa cả dữ liệu và con trỏ mới. Đây là thiết kế cho một tiến trình ghi trên hệ thống tệp hỗ trợ thay thế nguyên tử, không phải lời hứa “exactly once” cho mọi tác dụng phụ bên ngoài.

## 6. Lưu, khôi phục và kiểm tra checkpoint

Nối phần sau vào `extractor.py`. Hàm nạp kiểm tra cấu trúc và các bất biến để không coi checkpoint hỏng là một phiên chạy mới.

```python
STATE_KEYS = {
    "version", "job_key", "start_page", "next_page", "visited", "products"
}


def new_state(job_key: str, start_page: str) -> dict:
    return {
        "version": 1,
        "job_key": job_key,
        "start_page": start_page,
        "next_page": start_page,
        "visited": [],
        "products": [],
    }


def check_state(
    state: dict, job_key: str, start_page: str, allowed_pages: Collection[str]
) -> None:
    if not isinstance(state, dict) or set(state) != STATE_KEYS:
        raise ValidationError("Sai cấu trúc checkpoint")
    if type(state["version"]) is not int or state["version"] != 1:
        raise ValidationError("Không hỗ trợ phiên bản checkpoint")
    if state["job_key"] != job_key or state["start_page"] != start_page:
        raise ValidationError("Checkpoint thuộc tác vụ khác")
    visited = state["visited"]
    if not isinstance(visited, list) or any(
        not isinstance(key, str) or key not in allowed_pages for key in visited
    ):
        raise ValidationError("Danh sách visited không hợp lệ")
    if len(visited) != len(set(visited)):
        raise ValidationError("visited chứa trang lặp")
    cursor = state["next_page"]
    if cursor is not None and (
        not isinstance(cursor, str)
        or cursor not in allowed_pages
        or cursor in visited
    ):
        raise ValidationError("Con trỏ checkpoint không hợp lệ")
    records = state["products"]
    if not isinstance(records, list):
        raise ValidationError("products phải là danh sách")
    ids = set()
    for record in records:
        if not isinstance(record, dict) or set(record) != {
            "id", "title", "price_vnd"
        }:
            raise ValidationError("Sai cấu trúc sản phẩm trong checkpoint")
        product = Product(**record)
        valid_product(product)
        if product.id in ids:
            raise ValidationError("Checkpoint chứa id trùng")
        ids.add(product.id)
    if not visited and (cursor != start_page or records):
        raise ValidationError("Checkpoint chưa bắt đầu nhưng có tiến độ sai")
    if visited and visited[0] != start_page:
        raise ValidationError("Checkpoint không bắt đầu tại trang gốc")


def load_state(
    path: Path, job_key: str, start_page: str, allowed_pages: Collection[str]
) -> dict:
    if not path.exists():
        return new_state(job_key, start_page)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Không đọc được checkpoint; không tự đặt lại") from exc
    check_state(state, job_key, start_page, allowed_pages)
    return state


def atomic_save(path: Path, state: dict) -> None:
    # Thư mục cha đã tồn tại; không dùng tệp tạm ở ổ đĩa khác.
    fd, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def run_mock(
    read_page: Callable[[str], str],
    allowed_pages: Collection[str],
    checkpoint: Path,
    *,
    start_page: str = "/mau/1.html",
    job_key: str = "catalog-demo-v1",
    max_pages: int = 20,
    stop_after: int | None = None,
) -> dict:
    if start_page not in allowed_pages:
        raise ValidationError("Trang bắt đầu ngoài tập mẫu")
    if type(max_pages) is not int or max_pages <= 0:
        raise ValueError("max_pages phải là số nguyên dương")
    if stop_after is not None and (
        type(stop_after) is not int or stop_after <= 0
    ):
        raise ValueError("stop_after phải là số nguyên dương hoặc None")
    state = load_state(checkpoint, job_key, start_page, allowed_pages)
    processed_this_run = 0
    while state["next_page"] is not None:
        if len(state["visited"]) >= max_pages:
            raise ValidationError("Chạm giới hạn tổng số trang của tác vụ")
        cursor = state["next_page"]
        if cursor in state["visited"]:
            raise ValidationError("Phát hiện vòng lặp phân trang")

        # read_page trong bài chỉ đọc từ bảng HTML trong bộ nhớ.
        page = parse_page(read_page(cursor), cursor, allowed_pages)
        if page.next_page in state["visited"]:
            raise ValidationError("Phát hiện vòng lặp phân trang")
        products = {record["id"]: record.copy() for record in state["products"]}
        for product in page.products:
            record = asdict(product)
            if product.id in products and products[product.id] != record:
                raise ValidationError("Cùng id nhưng dữ liệu giữa các trang xung đột")
            products[product.id] = record

        candidate = {
            **state,
            "next_page": page.next_page,
            "visited": state["visited"] + [cursor],
            "products": [products[key] for key in sorted(products)],
        }
        check_state(candidate, job_key, start_page, allowed_pages)
        atomic_save(checkpoint, candidate)
        state = candidate  # Chỉ coi trang thành công sau khi lưu thành công.
        processed_this_run += 1
        if stop_after is not None and processed_this_run >= stop_after:
            break
    return state
```

`stop_after` là điểm dừng có chủ đích để mô phỏng chia nhỏ công việc. Nó không được lưu vào checkpoint; `max_pages` áp dụng cho tổng số trang đã xử lý của tác vụ, không bị đặt lại mỗi khi khởi động lại tiến trình.

Mẫu không nuốt lỗi đọc trang, lỗi dữ liệu hoặc lỗi ghi đĩa. Chúng được đưa lên lớp gọi để báo thất bại. Lớp gọi không nên bắt mọi ngoại lệ rồi vẫn báo hoàn tất hoặc tự ghi con trỏ tiếp theo.

Một tệp JSON nhỏ giúp thấy rõ nguyên tắc, nhưng không phù hợp để ghi lại hàng triệu dòng sau mỗi trang. Khi chuyển sang cơ sở dữ liệu, lưu/upsert bản ghi, đánh dấu trang hoàn tất và cập nhật con trỏ trong **cùng một giao dịch**. Nếu còn gửi thông điệp hoặc gọi dịch vụ khác, cần cơ chế riêng như khóa chống lặp và outbox; không suy ra chúng tự có tính nguyên tử từ checkpoint này.

## 7. Sản phẩm mẫu: kiểm thử phân trang, dừng giữa chừng và chạy lại

**Kịch bản đầu-cuối:** Danh mục nội bộ gồm đúng `PAGE_1`, `PAGE_2` tại mục 2, với `p-002` xuất hiện trên cả hai trang. Khởi đầu chưa có checkpoint; dùng `job_key="catalog-demo-v1"`, trang gốc `/mau/1.html` và tập khóa `frozenset(PAGES)`. Lần đầu dừng sau một trang, lần hai tiếp tục ở trang 2, lần ba chạy lại tác vụ đã hoàn tất. Đầu ra phải có đúng ba sản phẩm theo bảng chuẩn, không đọc lại trang 1 khi tiếp tục và không đọc trang nào ở lần ba.

**Bộ sản phẩm hoàn chỉnh:** `samples.py` chứa HTML ở mục 2; `extractor.py` ghép nguyên phần mã ở mục 3 và mục 6; `test_extractor.py` ghép phần mã ở mục 4 với phần dưới đây. Các tệp này cùng tạo thành bộ trích xuất, bộ đọc giả lập và kiểm thử đầu-cuối; không cần máy chủ hoặc dữ liệu ngoài.

Nối các ca sau vào `test_extractor.py`:

```python
class MockReader:
    def __init__(self, pages, fail_on=None):
        self.pages = pages
        self.fail_on = fail_on
        self.calls = []

    def __call__(self, key):
        self.calls.append(key)
        if key == self.fail_on:
            raise OSError("Lỗi đọc trang giả lập")
        return self.pages[key]


def test_full_pagination_deduplicates_overlap(tmp_path):
    reader = MockReader(PAGES)
    path = tmp_path / "state.json"
    result = ex.run_mock(reader, ALLOWED, path)
    assert reader.calls == ["/mau/1.html", "/mau/2.html"]
    assert result["next_page"] is None
    assert result["visited"] == ["/mau/1.html", "/mau/2.html"]
    assert result["products"] == [
        {"id": "p-001", "title": "Bộ gõ mẫu", "price_vnd": 1250000},
        {"id": "p-002", "title": "Đèn bàn", "price_vnd": 250000},
        {"id": "p-003", "title": "Sổ tay", "price_vnd": 75000},
    ]
    assert json.loads(path.read_text(encoding="utf-8")) == result


def test_resume_starts_at_unfinished_page(tmp_path):
    path = tmp_path / "state.json"
    first = MockReader(PAGES)
    partial = ex.run_mock(first, ALLOWED, path, stop_after=1)
    assert first.calls == ["/mau/1.html"]
    assert partial["next_page"] == "/mau/2.html"

    second = MockReader(PAGES)
    resumed = ex.run_mock(second, ALLOWED, path)
    assert second.calls == ["/mau/2.html"]
    assert len(resumed["products"]) == 3

    third = MockReader(PAGES)
    assert ex.run_mock(third, ALLOWED, path) == resumed
    assert third.calls == []  # Tác vụ đã hoàn tất: không đọc lại trang nào.


def test_read_failure_does_not_advance_checkpoint(tmp_path):
    path = tmp_path / "state.json"
    reader = MockReader(PAGES, fail_on="/mau/2.html")
    with pytest.raises(OSError):
        ex.run_mock(reader, ALLOWED, path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["next_page"] == "/mau/2.html"
    assert saved["visited"] == ["/mau/1.html"]
    assert len(saved["products"]) == 2
    assert len(ex.run_mock(MockReader(PAGES), ALLOWED, path)["products"]) == 3


def test_validation_failure_keeps_previous_snapshot(tmp_path):
    path = tmp_path / "state.json"
    ex.run_mock(MockReader(PAGES), ALLOWED, path, stop_after=1)
    before = path.read_bytes()
    broken_pages = {
        **PAGES,
        "/mau/2.html": PAGE_2.replace("75.000 đ", "không rõ"),
    }
    with pytest.raises(ex.ValidationError):
        ex.run_mock(MockReader(broken_pages), ALLOWED, path)
    assert path.read_bytes() == before


def test_cycle_is_rejected_without_marking_second_page_done(tmp_path):
    path = tmp_path / "state.json"
    looping = {
        **PAGES,
        "/mau/2.html": PAGE_2.replace(
            "</nav>", '<a rel="next" href="/mau/1.html">Quay lại</a></nav>'
        ),
    }
    with pytest.raises(ex.ValidationError, match="vòng lặp"):
        ex.run_mock(MockReader(looping), ALLOWED, path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["visited"] == ["/mau/1.html"]
    assert saved["next_page"] == "/mau/2.html"


def test_conflicting_duplicate_is_not_silently_overwritten(tmp_path):
    path = tmp_path / "state.json"
    conflict = {**PAGES, "/mau/2.html": PAGE_2.replace("250.000 đ", "260.000 đ")}
    with pytest.raises(ex.ValidationError, match="xung đột"):
        ex.run_mock(MockReader(conflict), ALLOWED, path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["products"][1]["price_vnd"] == 250000
    assert saved["next_page"] == "/mau/2.html"


def test_failed_replace_preserves_old_file(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    ex.run_mock(MockReader(PAGES), ALLOWED, path, stop_after=1)
    before = path.read_bytes()

    def fail_replace(source, destination):
        raise OSError("Không thể thay checkpoint giả lập")

    monkeypatch.setattr(ex.os, "replace", fail_replace)
    with pytest.raises(OSError):
        ex.run_mock(MockReader(PAGES), ALLOWED, path)
    assert path.read_bytes() == before
    assert list(tmp_path.glob(".state.json.*.tmp")) == []


@pytest.mark.parametrize("damage", ["json", "job", "cursor", "price"])
def test_bad_checkpoint_is_not_reset_silently(tmp_path, damage):
    path = tmp_path / "state.json"
    state = ex.run_mock(MockReader(PAGES), ALLOWED, path, stop_after=1)
    if damage == "json":
        path.write_text("{", encoding="utf-8")
    else:
        if damage == "job":
            state["job_key"] = "another-job"
        elif damage == "cursor":
            state["next_page"] = "/mau/1.html"  # Đã nằm trong visited.
        else:
            state["products"][0]["price_vnd"] = True
        path.write_text(json.dumps(state), encoding="utf-8")
    before = path.read_bytes()
    reader = MockReader(PAGES)
    with pytest.raises(ex.ValidationError):
        ex.run_mock(reader, ALLOWED, path)
    assert reader.calls == []
    assert path.read_bytes() == before


def test_page_limit_cannot_be_bypassed_by_resume(tmp_path):
    path = tmp_path / "state.json"
    ex.run_mock(MockReader(PAGES), ALLOWED, path, stop_after=1)
    reader = MockReader(PAGES)
    with pytest.raises(ex.ValidationError, match="giới hạn"):
        ex.run_mock(reader, ALLOWED, path, max_pages=1)
    assert reader.calls == []
```

Chạy từ thư mục chứa ba tệp minh họa:

```bash
python -m pytest -q
```

Kỳ vọng các ca đều đạt và không có truy cập mạng. `tmp_path` tạo vị trí trạng thái riêng cho từng kiểm thử, tránh ca sau vô tình dùng checkpoint của ca trước. Không dùng một `state.json` chung trong thư mục làm việc cho cả bộ kiểm thử.

Kiểm thử lỗi thay tệp ở trên mô phỏng lỗi **trước khi `os.replace` thành công**, không mô phỏng mọi kiểu tắt máy hoặc hỏng phần cứng. Với yêu cầu bền vững sau mất điện, cần xem xét hệ thống tệp, đồng bộ thư mục sau đổi tên và kiểm thử khôi phục phù hợp với nền tảng. Không nâng mức bảo đảm chỉ vì đã gọi `fsync` trên tệp tạm.

Snapshot cuối của ca thành công, không phụ thuộc khoảng trắng khi tuần tự hóa JSON:

```json
{
  "version": 1,
  "job_key": "catalog-demo-v1",
  "start_page": "/mau/1.html",
  "next_page": null,
  "visited": ["/mau/1.html", "/mau/2.html"],
  "products": [
    {"id": "p-001", "title": "Bộ gõ mẫu", "price_vnd": 1250000},
    {"id": "p-002", "title": "Đèn bàn", "price_vnd": 250000},
    {"id": "p-003", "title": "Sổ tay", "price_vnd": 75000}
  ]
}
```

Ba lựa chọn thiết kế quyết định khả năng kiểm chứng:

1. **Tách parser khỏi bộ đọc:** `MockReader` ghi lại từng khóa đã đọc và có thể gây lỗi có chủ đích. Nhờ vậy kiểm thử không chỉ nhìn số sản phẩm mà còn chứng minh được vị trí tiếp tục.
2. **Hợp nhất theo `id`, không theo vị trí:** `p-002` trùng nhưng giống hệt nhau chỉ được lưu một lần; thay giá thành `260000` phải báo xung đột, tránh ghi đè theo thứ tự trang.
3. **Lưu dữ liệu cùng tiến độ:** checkpoint sau trang 1 chứa hai sản phẩm và con trỏ trang 2. Chỉ sau khi thay snapshot thành công mới xác nhận trang 2, tránh cửa sổ mất dữ liệu giữa hai lần ghi riêng.

**Nhánh ngoại lệ:** Khi trang 2 có giá `không rõ`, `test_validation_failure_keeps_previous_snapshot` yêu cầu checkpoint không đổi từng byte. Sửa lại trang mẫu rồi tiếp tục từ checkpoint này phải thu được snapshot cuối ở trên. Nếu thay tệp thất bại, ca `test_failed_replace_preserves_old_file` kiểm tra cả snapshot cũ lẫn việc dọn tệp tạm; đó là kiểm chứng lỗi lưu, không phải bằng chứng chịu được mọi sự cố mất điện.

## 8. Đọc kết quả kiểm thử theo loại rủi ro

| Nhóm kiểm chứng | Điều được chứng minh trong mẫu | Điều chưa được chứng minh |
|---|---|---|
| Kết quả chuẩn | Trường, giá và phạm vi chọn đúng trên HTML mẫu | Mọi bố cục HTML đều được hỗ trợ |
| Thay đổi không liên quan | Ít nhạy với khoảng trắng, thứ tự thuộc tính/lớp | Mọi thay đổi giao diện đều tương thích |
| Dữ liệu sai | Lỗi hợp đồng không bị đổi thành dữ liệu giả | Nguồn dữ liệu có nội dung đúng sự thật |
| Phân trang | Lần theo next, dừng đúng và phát hiện chu kỳ trong tập mẫu | Danh mục thay đổi theo thời gian vẫn đầy đủ |
| Resume | Không bỏ qua trang chưa lưu và không đọc lại tác vụ đã xong | Mọi tác dụng phụ bên ngoài đều chỉ xảy ra một lần |
| Lỗi lưu checkpoint | Giữ snapshot cũ khi thay tệp thất bại theo mô phỏng | An toàn khi nhiều tiến trình cùng ghi |

Bộ trích xuất chỉ đọc HTML đã được cung cấp. Nếu một giao diện thật dựng nội dung bằng JavaScript, parser này không tự chạy JavaScript và các kiểm thử này không kiểm chứng quá trình dựng trang. Không thêm trình duyệt chỉ để làm cho kiểm thử parser “giống thật hơn”; giữ ranh giới thành phần rõ ràng và kiểm chứng tầng tạo HTML riêng trong môi trường được phép.

Các giới hạn cần giữ nguyên khi dùng ví dụ:

- **Một người ghi:** `os.replace` không phải khóa liên tiến trình. Hai worker có thể đọc cùng trạng thái rồi ghi đè tiến độ của nhau. Muốn chạy song song cần hàng đợi, khóa hoặc giao dịch với cơ chế phối hợp rõ ràng.
- **Tập mẫu tĩnh:** phân trang theo vị trí không bảo đảm không bỏ sót khi danh mục thay đổi trong lúc chạy. Checkpoint đúng không thể sửa một nguồn phân trang thiếu tính nhất quán.
- **Khóa nhận diện ổn định:** khử trùng bằng tiêu đề hoặc số thứ tự trang không thay thế được `id` ổn định. Hai sản phẩm có thể cùng tên.
- **Phát hiện xung đột:** ví dụ dừng khi cùng `id` có giá khác nhau. Nếu muốn lấy bản mới nhất, phải định nghĩa mốc thời gian và quy tắc ưu tiên thay vì ghi đè tùy thứ tự đọc.
- **Checkpoint không phải chữ ký xác thực:** các kiểm tra chỉ phát hiện sai cấu trúc và bất biến đã nêu, không phát hiện mọi sửa đổi có chủ đích. Lưu trạng thái trong vùng dữ liệu của ứng dụng với quyền truy cập phù hợp.

Khi tích hợp vào CLI hoặc tác vụ nền, trả mã lỗi thất bại khi không đạt hợp đồng, ghi log khóa trang và loại lỗi, đồng thời chỉ thông báo hoàn tất khi `next_page` là `None`. Đừng đưa cả HTML hoặc dữ liệu nhạy cảm vào log theo mặc định. Các chỉ số hữu ích gồm trang đã xác nhận, số sản phẩm duy nhất, số bản ghi giao nhau và vị trí tiếp tục, thay vì chỉ thời gian chạy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `card.xpath('//h2')` hoặc lấy phần tử đầu tiên của toàn trang cho từng sản phẩm | XPath tuyệt đối rời khỏi phạm vi thẻ hiện tại; các dòng có thể nhận cùng tên hoặc báo dư kết quả | Dùng `.//h2` trong từng `card`, kết hợp token `title` và `exactly_one`; kiểm thử hai sản phẩm khác tên |
| Dùng `contains(@class, 'card')` để chọn sản phẩm | So khớp chuỗi con nhận cả `discard`, làm lẫn phần tử không phải sản phẩm | So token bằng `class_token('card')`, giới hạn ở `./article`; giữ `discard` trong fixture để phát hiện hồi quy |
| Lấy riêng `text()` rồi đổi mọi giá không đọc được thành `0` | Bỏ mất văn bản lồng thẻ và che lỗi định dạng hoặc tiền tệ bằng dữ liệu giả | Gom `itertext()` theo hợp đồng; kiểm tra `data-currency`, `parse_price` và giá dương; yêu cầu `250,00 đ` gây lỗi |
| Chỉ khẳng định có dữ liệu hoặc tự tạo expected bằng chính parser | Kiểm thử có thể lặp lại cùng sai sót, không bắt được đảo tên hoặc sai giá | Viết đáp án độc lập từ fixture và so sánh đủ `id`, `title`, `price_vnd`, `next_page` |
| Tăng `next_page` trước khi lưu dữ liệu | Lỗi ghi khiến lần tiếp tục bỏ qua trang chưa được xác nhận | Tạo `candidate`, kiểm tra rồi lưu một snapshot; chỉ cập nhật `state` sau `atomic_save` thành công |
| Ghi đè mọi bản ghi cùng `id` và chỉ đếm trang của lần chạy hiện tại | Che xung đột giữa các trang; chạy lại có thể vượt giới hạn tổng hoặc lặp vô hạn | So sánh bản ghi cùng `id`, từ chối khác biệt; kiểm tra `visited`, khóa next được phép và `len(visited) >= max_pages` |
| Bắt lỗi đọc checkpoint rồi tự tạo trạng thái mới | Có thể đọc lại toàn bộ hoặc làm mất dấu trạng thái hỏng cần điều tra | Chỉ tạo trạng thái mới khi tệp chưa tồn tại; JSON sai, khác tác vụ hoặc sai bất biến phải báo lỗi và giữ tệp để xử lý có chủ đích |

## Bài thực hành

Dùng bộ mã và HTML mẫu của bài, không bổ sung nguồn ngoài. Mỗi bài dùng một kiểm thử và `tmp_path` riêng, không phụ thuộc kết quả bài khác.

1. **Số lượng phần tử:** Trong bản sao `PAGE_1`, đổi `<h2 class="title">Đèn bàn</h2>` thành hai `h2.title` có nội dung `Đèn bàn` và `Tên phụ`. Gọi `parse_page` với khóa trang 1 và `frozenset(PAGES)`. Đầu ra yêu cầu: kiểm thử bắt `ValidationError` có thông điệp `title: cần 1 phần tử, nhận 2`, không chấp nhận lấy tiêu đề đầu tiên.
2. **Giới hạn byte:** Tạo nguồn `"á" * 32_001`, dùng khóa trang 1 hợp lệ. Đầu ra yêu cầu: chứng minh nguồn có 32.001 ký tự nhưng 64.002 byte UTF-8, rồi bắt lỗi vượt giới hạn 64.000 byte trước khi phân tích HTML. Đây chỉ là chuỗi cục bộ để kiểm tra chặn kích thước.
3. **Dừng và tiếp tục:** Với nguyên `PAGES`, chạy `run_mock` bằng `MockReader` thứ nhất và `stop_after=1`, sau đó dùng đối tượng thứ hai với cùng checkpoint. Đầu ra yêu cầu: lần đầu chỉ đọc trang 1, lần hai chỉ đọc trang 2, cuối cùng có ba sản phẩm duy nhất và `next_page=None`.
4. **Khôi phục sau dữ liệu sai:** Lưu checkpoint sau trang 1; trong bản sao `PAGES`, đổi `75.000 đ` của trang 2 thành `không rõ`. Đầu ra yêu cầu: lần tiếp tục báo `ValidationError`, checkpoint không đổi từng byte và vẫn trỏ trang 2. Sau khi trở về `PAGES` hợp lệ, lần tiếp tục kế tiếp chỉ đọc trang 2 và lưu đủ `p-001`, `p-002`, `p-003`.
5. **Trang kết thúc rỗng:** Thêm `/mau/3.html` với HTML `<main id="catalog" data-template="catalog-v1" data-empty="true"></main>`. Sửa `PAGE_2` để vùng `nav` có next trỏ đến khóa mới và dùng tập khóa mở rộng cho cả tác vụ. Đầu ra yêu cầu: `visited` có ba trang đúng thứ tự, vẫn ba sản phẩm và `next_page=None`. Thêm biến thể bỏ `data-empty="true"`: phải báo lỗi, checkpoint chỉ xác nhận hai trang và còn trỏ trang 3.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tạo bản sao bằng `PAGE_1.replace('<h2 class="title">Đèn bàn</h2>', '<h2 class="title">Đèn bàn</h2><h2 class="title">Tên phụ</h2>')`. Trong `pytest.raises(ex.ValidationError, match="title: cần 1 phần tử, nhận 2")`, gọi `ex.parse_page(changed, "/mau/1.html", ALLOWED)`. `exactly_one` phải từ chối cả hai tiêu đề vì chọn một tiêu đề tùy tiện sẽ che cấu trúc nguồn sai.
2. Gán `source = "á" * 32_001`; khẳng định `len(source) == 32_001` và `len(source.encode("utf-8")) == 64_002`. Bao lời gọi `ex.parse_page(source, "/mau/1.html", ALLOWED)` trong `pytest.raises(ex.ValidationError, match="vượt giới hạn")`. Ký tự này có hai byte UTF-8, nên kiểm tra số ký tự sẽ bỏ lọt đầu vào vượt giới hạn byte; kiểm tra kích thước chạy trước parser.
3. Dùng `path = tmp_path / "resume.json"`. Sau lần đầu, so `first.calls == ["/mau/1.html"]`, `partial["visited"] == ["/mau/1.html"]` và `partial["next_page"] == "/mau/2.html"`. Lần hai phải có `second.calls == ["/mau/2.html"]`, danh sách `id` đúng ba mã theo thứ tự và con trỏ `None`. Hai bộ đọc độc lập cho biết lời gọi thuộc lần chạy nào; khử trùng `p-002` không được tạo dòng thứ tư.
4. Ghi nhớ `before = path.read_bytes()` sau lần dừng. Tạo `broken = {**PAGES, "/mau/2.html": PAGE_2.replace("75.000 đ", "không rõ")}` rồi yêu cầu lời gọi tiếp tục thất bại và `path.read_bytes() == before`. Đọc JSON để kiểm tra `visited` chỉ có trang 1, con trỏ là trang 2. Dùng `reader = MockReader(PAGES)` để tiếp tục, khẳng định `reader.calls == ["/mau/2.html"]` và ba mã sản phẩm đầy đủ. Dữ liệu sai không được đưa vào snapshot, nên sửa nguồn cho phép xử lý lại đúng trang chưa xác nhận.
5. Tạo `pages = {**PAGES, "/mau/2.html": PAGE_2.replace("</nav>", '<a rel="next" href="/mau/3.html">Tiếp</a></nav>'), "/mau/3.html": '<main id="catalog" data-template="catalog-v1" data-empty="true"></main>'}` và `allowed = frozenset(pages)`. Chạy với checkpoint mới; so `visited` bằng ba khóa theo thứ tự, `products` bằng ba bản ghi chuẩn và con trỏ `None`. Với checkpoint mới khác, bỏ dấu rỗng ở trang 3 và yêu cầu thất bại; tệp lưu vẫn có hai trang đã xác nhận, con trỏ trang 3. Dấu rỗng tách kết thúc hợp lệ khỏi selector bị hỏng trả về không có sản phẩm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiểm tra đúng số dòng chưa đủ để kết luận parser đúng?
2. `.//h2` khác `//h2` ở điểm nào khi gọi từ một `card` của lxml?
3. Vì sao `contains(@class, 'card')` không tương đương chọn token lớp `card`?
4. `next_page` trong checkpoint là trang vừa đọc hay trang chưa xử lý? Khi nào được thay nó?
5. Hai sản phẩm cùng `id` giống hệt nhau khác trường hợp cùng `id` nhưng giá khác nhau như thế nào?
6. Điều gì xảy ra nếu checkpoint JSON hỏng? Vì sao không tự xóa và bắt đầu lại?
7. `os.replace` thành công có chứng minh tác vụ chịu được nhiều tiến trình ghi hoặc mọi sự cố mất điện không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Các dòng có thể đủ số lượng nhưng sai tên, giá hoặc phạm vi HTML. So sánh toàn bộ trường với đáp án độc lập mới phát hiện những sai lệch đó.
2. `.//h2` tìm hậu duệ của `card` hiện tại; `//h2` tìm từ gốc cây tài liệu. Truy vấn từ gốc có thể lấy trường của thẻ khác hoặc dư kết quả, làm mất quan hệ giữa sản phẩm và trường của nó.
3. `contains` trên chuỗi thuộc tính cũng nhận `discard`. So token có biên khoảng trắng đã chuẩn hóa nhận được `card featured` mà không nhận `discard`.
4. Đó là trang chưa xử lý, hoặc `None` khi hoàn tất. Chỉ xác nhận con trỏ mới sau khi dữ liệu trang và tiến độ được lưu thành công trong cùng snapshot, tránh bỏ qua dữ liệu chưa lưu.
5. Bản ghi giống hệt nhau là phần giao nhau và được khử trùng thành một bản ghi. Giá khác nhau là xung đột hợp đồng của tập mẫu tĩnh; phải dừng thay vì tùy tiện chọn trang đến sau.
6. `load_state` báo `ValidationError` trước khi đọc trang, giữ checkpoint để xử lý có chủ đích. Tự đặt lại có thể làm mất dấu nguyên nhân và lặp lại công việc hoặc tác dụng phụ mà người vận hành không biết.
7. Không. Thay thế nguyên tử trên hệ thống tệp phù hợp giúp tránh thấy snapshot nửa cũ nửa mới; nó không phối hợp hai người ghi và không tự bảo đảm bền vững sau mất điện. Hai loại yêu cầu này cần cơ chế và kiểm chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] HTML, bảng trang và bộ đọc đều cục bộ; kiểm thử không khởi tạo HTTP client hoặc trình duyệt.
- [ ] Hợp đồng `id`, tiêu đề, giá và tiền tệ có kỳ vọng hợp lệ lẫn từ chối cụ thể.
- [ ] Fixture có ít nhất hai sản phẩm khác tên, văn bản lồng thẻ, quảng cáo ngoài vùng và lớp `discard`.
- [ ] Kiểm thử so sánh đủ trường với expected viết độc lập, không gọi parser để tạo expected.
- [ ] Thiếu hoặc dư trường, giá sai và danh mục rỗng không có dấu đều gây lỗi rõ ràng.
- [ ] Next ngoài tập mẫu, tự trỏ và chu kỳ nhiều trang không được xác nhận vào checkpoint.
- [ ] Phần giao nhau giống hệt được khử trùng; cùng `id` khác dữ liệu bị từ chối.
- [ ] Dữ liệu cùng con trỏ được lưu trong một snapshot; lỗi đọc, validate hoặc thay tệp giữ trạng thái đã xác nhận.
- [ ] Tiếp tục chỉ đọc trang chưa xử lý; chạy lại tác vụ hoàn tất không phát sinh lần đọc mới.
- [ ] Checkpoint sai JSON, khác tác vụ hoặc sai bất biến bị từ chối trước khi đọc trang; mỗi test có đường dẫn trạng thái riêng.
- [ ] Giới hạn tổng số trang vẫn áp dụng sau resume; giới hạn HTML được tính theo byte UTF-8.
- [ ] Phạm vi một người ghi và giới hạn bảo đảm sau mất điện được ghi rõ, không tuyên bố “exactly once” cho tác dụng phụ bên ngoài.

## Kết luận

Độ tin cậy của bộ trích xuất đến từ ba lớp bổ sung cho nhau: **hợp đồng dữ liệu rõ ràng**, **fixture và kiểm thử có đáp án độc lập**, **checkpoint chỉ tiến sau khi dữ liệu được lưu cùng trạng thái**. XPath hoặc BeautifulSoup chỉ giải quyết việc chọn phần tử; tính đầy đủ, khả năng tiếp tục và việc phát hiện dữ liệu sai phải được thiết kế, kiểm chứng riêng.

## Tài liệu tham khảo

- [lxml — XPath and XSLT with lxml](https://lxml.de/xpathxslt.html): Tra cách `xpath()` xác định ngữ cảnh trên Element, biểu thức tương đối và tuyệt đối, cùng kiểu giá trị trả về.
- [Python — `os.replace`](https://docs.python.org/3/library/os.html#os.replace): Tra điều kiện thay thế tệp, tính nguyên tử khi thành công và giới hạn khi nguồn, đích khác hệ thống tệp.
- [pytest — Temporary directories and files](https://docs.pytest.org/en/stable/how-to/tmp_path.html): Tra fixture `tmp_path` để cấp thư mục tạm riêng cho từng hàm kiểm thử checkpoint.
