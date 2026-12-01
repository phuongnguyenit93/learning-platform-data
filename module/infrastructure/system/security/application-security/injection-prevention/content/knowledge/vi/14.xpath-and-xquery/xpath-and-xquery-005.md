# Allowlist XPath selector: Giới hạn đường chọn nút XML để phòng chống XPath injection

## 1. Bài toán: không để client tự viết XPath

**XPath** là ngôn ngữ dùng để chọn nút và đánh giá biểu thức trên cây XML. Một biểu thức có thể đi theo phần tử, thuộc tính, vị trí, điều kiện lọc (*predicate*), hàm và các trục (*axis*). Ví dụ:

```xpath
/catalog/item[@id = 'P-100']/title/text()
```

Biểu thức này tìm phần tử `item` có thuộc tính `id` bằng `P-100`, rồi lấy văn bản từ phần tử `title`. Trong đó, `/catalog/item`, `[@id = ...]` và `/title/text()` là **cú pháp XPath**, còn `P-100` là **giá trị cần so sánh**.

Một API hiển thị sản phẩm có thể cho người dùng chọn xem **tên**, **giá** hoặc **mã**. Giao diện chỉ cần gửi lựa chọn nghiệp vụ:

```text
GET /catalog/items/P-100?field=title
```

Nếu backend lấy thẳng `field=title` rồi ghép vào XPath, việc thay tham số thành `..`, `//*`, phép hợp `|` hoặc một biểu thức XPath khác có thể khiến engine chọn **những nút ngoài phạm vi mong đợi**. Đây là một dạng **XPath injection**: dữ liệu không đáng tin cậy được coi là cú pháp của ngôn ngữ truy vấn.

**Allowlist XPath selector** là kỹ thuật cho client chọn **một khóa nằm trong tập giá trị hữu hạn**, ví dụ `title`, `price`, `sku`, sau đó server ánh xạ khóa này sang **biểu thức XPath cố định đã được review**. Người dùng không được gửi XPath fragment, tên nút, hàm hay tên trục tùy ý.

Bài học thuộc chương **XPath và XQuery** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy trở thành SQL/NoSQL, OS command, LDAP, XPath, template, XSS hoặc chỉ thị trong prompt; áp dụng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bài này, trọng tâm là **chọn cấu trúc XPath an toàn**; đồng thời phân biệt nó với **biến XPath**, parse XML an toàn, authorization và cách xử lý đầu ra.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt **selector/path expression** với **giá trị lọc** trong XPath.
2. Giải thích vì sao parameter binding xử lý giá trị, nhưng **không thay thế allowlist cho tên nút/đường dẫn**.
3. Thiết kế mapping từ mã nghiệp vụ sang selector cố định, có phạm vi tài nguyên rõ ràng.
4. Viết ví dụ Python/lxml và hiểu cách Java/JAXP sử dụng `XPathVariableResolver`.
5. Áp dụng nguyên tắc tương tự với XQuery, namespaces và lựa chọn cấu trúc động.
6. Kiểm thử injection, quyền truy cập, XML parser, giới hạn tài nguyên và việc sử dụng kết quả tại sink tiếp theo.

## 2. XPath là một ngôn ngữ truy vấn, không phải chuỗi tên field đơn giản

Xét XML minh họa:

```xml
<catalog>
  <item id="P-100" tenant="shop-a" public="true">
    <title>Bàn học</title>
    <price>1200000</price>
    <sku>DESK-01</sku>
    <internalNote>Nhà cung cấp A</internalNote>
  </item>
  <item id="P-200" tenant="shop-b" public="false">
    <title>Hàng thử nghiệm</title>
    <price>990000</price>
    <sku>TEST-02</sku>
    <internalNote>Chưa công bố</internalNote>
  </item>
</catalog>
```

Những biểu thức XPath sau có **ý nghĩa khác nhau**:

| Biểu thức | Tác dụng | Ý nghĩa đối với bảo mật |
| --- | --- | --- |
| `/catalog/item/title/text()` | Văn bản tiêu đề của các item | Phạm vi cụ thể nhưng chưa lọc tenant/owner |
| `/catalog/item[@id = 'P-100']` | Item theo ID | ID là giá trị; cần truyền bằng biến nếu đến từ request |
| `./title/text()` | Tên trong item hiện tại | Selector tương đối phù hợp khi item đã được xác định quyền |
| `./internalNote/text()` | Ghi chú nội bộ | Có thể là field không được phép xuất |
| `../item` | Đi lên cha rồi chọn item anh em | Có thể vượt phạm vi item đã chọn |
| `//*` | Mọi phần tử trong cây | Rộng hơn nhiều so với selector nghiệp vụ |
| `@*` | Mọi thuộc tính của nút hiện tại | Có thể bao gồm metadata nhạy cảm |
| Phép hợp `./title` và `./price` bằng toán tử XPath union | Hợp hai tập nút | Client đã thay đổi loại dữ liệu được trả |
| `ancestor::*` | Chọn các phần tử tổ tiên | Vượt phạm vi con của nút hiện tại |

XPath còn có các trục như `descendant::`, `following-sibling::`, hàm như `contains()`, `starts-with()` và phép toán logic. **Một chuỗi có cú pháp XPath hợp lệ không đồng nghĩa một selector được ứng dụng cho phép**.

Tùy phiên bản XPath 1.0/2.0/3.1 và engine, cú pháp, hệ kiểu, functions và khả năng truy cập tài nguyên có thể khác nhau. Không nên thiết kế filter dựa trên giả định mọi engine đều chỉ hỗ trợ các đường dẫn đơn giản.

### 2.1. Hai cách dùng dữ liệu cần được phân biệt

Đầu vào `itemId=P-100` trả lời **“tìm item nào?”**. Đây là **giá trị so sánh** trong predicate. Đầu vào `field=title` trả lời **“chọn đường dẫn nào từ item đã tìm được?”**. Đây là một **lựa chọn cấu trúc**.

Cơ chế bảo vệ tương ứng:

- `itemId` → **runtime validation + XPath variable binding** qua API engine có hỗ trợ.
- `field` → **allowlist mã nghiệp vụ + ánh xạ sang selector cố định**.

Không thay bước thứ hai bằng cách escape dấu nháy của field. Dù không chứa dấu nháy, những chuỗi như `..` hoặc `//*` vẫn là cú pháp có khả năng thay đổi nút được chọn.

## 3. Mẫu lỗi: nối ID và selector vào nguồn XPath

Ví dụ Python với thư viện `lxml`:

```python
# KHÔNG AN TOÀN: cả item_id và selector đều đến từ request.
expression = (
    "/catalog/item[@id = '" + item_id + "']/"
    + selector + "/text()"
)
result = root.xpath(expression)
```

Có hai điểm rủi ro độc lập:

1. **Predicate injection:** `item_id` nằm trong dấu nháy XPath; một input chứa ký tự điều khiển cú pháp có thể thay đổi điều kiện.
2. **Selector injection:** `selector` được đưa thẳng thành đường đi XPath; user có thể chọn nút hay biểu thức khác với chức năng dự kiến.

Ví dụ minh họa thay đổi predicate, không cần truy cập hệ thống thật:

```text
Input ID dự kiến:       P-100
Giá trị ID ngoài ý định: x' or '1'='1

Biểu thức sau phép nối:
  /catalog/item[@id = 'x' or '1'='1']/title/text()
```

Điều kiện `'1'='1'` luôn đúng theo phép so sánh chuỗi; do đó biểu thức đã **khác ý nghĩa** với so sánh một ID nguyên vẹn. Việc ví dụ này có tạo ra một kết quả cụ thể còn phụ thuộc tài liệu XML; điều quan trọng là dữ liệu đã chi phối cây cú pháp XPath.

Với selector, chỉ cần đổi `title` thành một đoạn cú pháp đường dẫn cũng có thể làm truy vấn khác mong đợi. **Đừng cố xây một bộ lọc ký tự chung** rồi nối lại giá trị: cách sửa đúng là **không cho dữ liệu không đáng tin cậy trở thành XPath source**.

## 4. Kiến trúc bảo vệ: xác minh ID, giới hạn phạm vi, chọn selector đã định nghĩa

Một luồng phù hợp cho API chỉ trả một field của item:

```mermaid
flowchart TD
    A["Request: itemId + field key"] --> B["Parse / kiểm tra kiểu, số lượng, độ dài"]
    B --> C["Lấy danh tính/tenant đã xác thực từ server"]
    C --> D["Tra item bằng XPath cố định + biến giá trị"]
    D --> E{"Item có thuộc phạm vi quyền không?"}
    E -->|"Không"| F["404/403 theo chính sách"]
    E -->|"Có"| G{"field thuộc allowlist theo quyền?"}
    G -->|"Không"| H["Từ chối selector"]
    G -->|"Có"| I["Chạy XPath cố định tương đối trên item"]
    I --> J["Kiểm tra cardinality/kiểu, trả dữ liệu tối thiểu"]
    J --> K["Output encoding nếu đưa vào HTML/JS"]
```

Cách này giảm hai loại injection vì:

- Truy vấn tìm item **không chứa ID ghép trực tiếp vào cú pháp**.
- Đường dẫn tới field **không chứa selector thô của client**.
- Selector được đánh giá **tương đối trên item đã được giới hạn quyền**, không phải trên toàn document.
- Field thuộc quyền xem được xét riêng; **allowlist cú pháp không tự chứng minh authorization**.

**Quy tắc trọng tâm:** đầu vào chỉ chọn **mã nghiệp vụ**; mọi XPath expression được engine thực thi đều đã được server định nghĩa hoặc xây từ những thành phần cấu trúc đã được xác minh.

## 5. Ví dụ Python/lxml đầy đủ với allowlist selector

Giả sử ứng dụng dùng XML đã được lấy từ một nguồn nội bộ; server cần trả `title`, `price` hoặc `sku` của sản phẩm trong tenant người dùng.

### 5.1. Tạo XPath expressions cố định

```python
from dataclasses import dataclass
import re
from lxml import etree

# Các selector được review trước, tương đối với từng item.
FIELD_SELECTORS = {
    "title": etree.XPath("./title/text()"),
    "price": etree.XPath("./price/text()"),
    "sku": etree.XPath("./sku/text()"),
}

# Biểu thức tìm item cố định, có 2 biến cho giá trị.
ITEM_LOOKUP = etree.XPath(
    "/catalog/item[@id = $item_id and @tenant = $tenant_id]"
)

@dataclass(frozen=True)
class Actor:
    # Phải được tạo từ danh tính phiên server đã xác thực.
    tenant_id: str
    user_id: str
```

Hai loại expression đã được tách:

- `FIELD_SELECTORS`: mã `title`/`price`/`sku` ánh xạ sang selector có phạm vi hẹp.
- `ITEM_LOOKUP`: cấu trúc cố định và hai **XPath variables** `$item_id`, `$tenant_id`. Theo API `lxml`, giá trị các biến được truyền lúc đánh giá biểu thức; chúng không được nối thành XPath source.

### 5.2. Parse và validate input

```python
def parse_item_id(raw_id: object) -> str:
    if type(raw_id) is not str:
        raise ValueError("item ID must be a string")
    if re.fullmatch(r"[A-Za-z0-9-]{1,36}", raw_id) is None:
        raise ValueError("invalid item ID")
    return raw_id


def parse_field_key(raw_field: object) -> str:
    if type(raw_field) is not str:
        raise ValueError("field must be a string")
    if raw_field not in FIELD_SELECTORS:
        raise ValueError("unsupported field selector")
    return raw_field
```

Quy tắc ID trong ví dụ chỉ cho các mã ASCII ngắn. Nếu sản phẩm dùng ID Unicode, UUID hay mã khác, hãy định nghĩa format phù hợp thay vì giữ nguyên regex này. **Đúng format không có nghĩa có quyền xem đối tượng**.

Lưu ý `parse_field_key` kiểm tra **chính xác giá trị trong allowlist**; nó không chỉ kiểm tra chuỗi có chữ và dấu gạch nối. Chuỗi `internalNote` vẫn là string dễ đọc, nhưng không được phép chỉ vì đúng dạng “tên field”.

### 5.3. Đọc tài liệu XML theo chính sách parser

```python
def parse_catalog_xml(xml_bytes: bytes) -> etree._Element:
    if type(xml_bytes) is not bytes:
        raise ValueError("XML must be bytes")
    if len(xml_bytes) > 200_000:
        raise ValueError("XML exceeds input limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    return etree.fromstring(xml_bytes, parser=parser)
```

Ở đây có giới hạn kích thước minh họa và cấu hình hạn chế xử lý DTD/entity, truy cập mạng và cây XML quá lớn. Đây là **phòng vệ ở XML parser**, khác với XPath selector allowlist. Cần đánh giá thêm tài nguyên CPU/bộ nhớ, entity, resolver tùy biến và toàn bộ luồng lấy XML; không tự coi `no_network=True` là cơ chế duy nhất để ngăn mọi truy cập file hay external entity trong mọi cấu hình.

**Không lấy đường dẫn tệp/URL XML từ request rồi đưa trực tiếp cho parser/`document()`** nếu chức năng chỉ cho tra catalog đã định. Danh tính tài liệu XML cũng là một lựa chọn tài nguyên cần được kiểm tra quyền và giới hạn nguồn.

### 5.4. Truy vấn một field có kiểm soát quyền

```python
def read_catalog_field(
    root: etree._Element,
    raw_item_id: object,
    raw_field: object,
    actor: Actor,
) -> str | None:
    item_id = parse_item_id(raw_item_id)
    field_key = parse_field_key(raw_field)

    # Biến XPath chứa giá trị, không thay đổi source expression.
    matches = ITEM_LOOKUP(
        root,
        item_id=item_id,
        tenant_id=actor.tenant_id,
    )
    if not matches:
        return None

    # Giả định ID là duy nhất trong phạm vi tenant.
    if len(matches) != 1:
        raise RuntimeError("duplicate item identifier")

    item = matches[0]
    selected = FIELD_SELECTORS[field_key](item)

    # Hợp đồng ví dụ: mỗi field là một text node đơn.
    if len(selected) != 1:
        raise ValueError("unexpected XML field shape")
    return str(selected[0])
```

Ở đây:

1. `item_id` và `field_key` được kiểm tra kiểu và miền giá trị.
2. `actor.tenant_id` đến từ **context được server xác thực**, không lấy từ query parameter.
3. Query tìm item dùng **biến `$item_id`/`$tenant_id`**.
4. Chỉ sau khi đã tìm được item theo chính sách scope, server mới dùng selector tương đối `./title/text()` hoặc tương ứng.
5. Không có bước nào dùng `raw_field` để tạo XPath source mới.
6. Đầu ra chỉ có một string giá trị; không trả toàn bộ cây XML hoặc thuộc tính không cần thiết.

**Giới hạn về quyền:** ví dụ dùng chính sách “người dùng có quyền đọc mọi sản phẩm trong tenant”. Với dữ liệu riêng tư, có thể cần owner, role, ACL, field-level permission hoặc trạng thái công bố; thêm `@tenant = $tenant_id` **không đủ cho mọi nghiệp vụ**. Nếu `price` hoặc một field khác chỉ dành cho role nhất định, ứng dụng phải kiểm tra quyền field trước khi chọn hoặc trả về.

### 5.5. Biến XPath không phải tên selector

Đừng cố viết một path động theo giả định có thể dùng variable như tên phần tử:

```xpath
/catalog/item/$field
```

Đây **không phải** cơ chế thay `$field` thành tên node theo cú pháp XPath thông thường. XPath variables được dùng như **giá trị biểu thức** theo API engine, không phải macro chèn token vào path source.

Nếu cần chọn giữa `title` và `price`, hãy dùng mapping `FIELD_SELECTORS` hoặc một mô hình biểu thức có cấu trúc mà ứng dụng kiểm soát. Không lấy `$field` rồi lắp vào chuỗi XPath bằng phép nối.

## 6. Tại sao không chỉ dùng regex cho selector?

Một số mã dùng kiểm tra như:

```python
if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", user_selector):
    expression = "./" + user_selector + "/text()"
```

Regex trên hạn chế tập ký tự nhưng vẫn cho phép các field **ngoài chính sách**, chẳng hạn `internalNote` hoặc một tên node mới mà lập trình viên không định công khai. Nếu cấu trúc XML thay đổi về sau và xuất hiện field nhạy cảm có tên phù hợp regex, endpoint có thể tự động mở quyền đọc field ấy.

**Allowlist xác định ý nghĩa**, không chỉ hình dạng:

```python
SELECTOR_PATHS = {
    "publicTitle": "./title/text()",
    "publicPrice": "./price/text()",
}

def resolve_selector(key: str) -> str:
    if type(key) is not str or key not in SELECTOR_PATHS:
        raise ValueError("unsupported selector")
    return SELECTOR_PATHS[key]
```

Trong ví dụ này, kết quả của `resolve_selector` luôn là **chuỗi hằng số do server viết**. Có thể biên dịch trước các XPath như ở mục 5 để dễ quản lý và tránh tạo parser expression lặp lại.

### 6.1. Không so sánh prefix tùy tiện

Sai:

```python
if raw_selector.startswith("title"):
    expression = "./" + raw_selector
```

Cách này không kiểm soát **toàn bộ** chuỗi. Một selector có prefix đúng có thể mang thêm cú pháp làm thay đổi đường đi. Cũng không nên so sánh bằng cách xóa dấu cách, slash hoặc ký tự đặc biệt rồi thực thi lại bản gốc.

Đúng: **exact match** trên mã nghiệp vụ, sau đó chỉ dùng biểu thức đã được ánh xạ.

### 6.2. Một selector “có vẻ chỉ đọc” vẫn có thể rò thông tin

XPath selector có thể đọc phần tử, thuộc tính hoặc giá trị ở những phần khác của XML. Ngay cả khi engine chỉ hỗ trợ truy vấn đọc, việc cho phép truy vấn tự do có thể gây rò rỉ dữ liệu hoặc ảnh hưởng availability. “Không có lệnh cập nhật” **không có nghĩa không cần giới hạn quyền và phạm vi**.

## 7. Nhiều selector: chỉ chấp nhận danh sách key, không nối XPath fragment

Một API tổng hợp cần trả đồng thời `title` và `price`. Không nên nhận chuỗi `title|price` rồi cố tạo phép hợp XPath theo nội suy:

```python
# Không nên: client có thể quyết định XPath expression phức tạp.
expression = "./" + raw_fields_expression
```

Hãy nhận dữ liệu cấu trúc như:

```json
{
  "itemId": "P-100",
  "fields": ["title", "price"]
}
```

Parser kiểm tra:

- `fields` là **array**, không phải string/object.
- Số lượng field từ 1 đến giới hạn, ví dụ tối đa 3.
- Mỗi phần tử là một key string chính xác trong allowlist.
- Không có phần tử trùng nếu hợp đồng quy định tập hợp đơn trị.
- Kiểm tra quyền **trên từng field**, không chỉ quyền xem item.
- Các selector được đánh giá riêng trên **chính item đã xác minh quyền**.

```python
def parse_field_keys(raw_fields: object) -> list[str]:
    if type(raw_fields) is not list:
        raise ValueError("fields must be an array")
    if not (1 <= len(raw_fields) <= 3):
        raise ValueError("invalid field count")

    result = [parse_field_key(value) for value in raw_fields]
    if len(set(result)) != len(result):
        raise ValueError("duplicate fields")
    return result


def read_multiple_fields(item: etree._Element, fields: list[str]):
    values = {}
    for field in fields:
        selected = FIELD_SELECTORS[field](item)
        if len(selected) != 1:
            raise ValueError("unexpected XML field shape")
        values[field] = str(selected[0])
    return values
```

`read_multiple_fields` giả định item đã được tìm theo tenant/ACL và các field đã được kiểm tra quyền. Không gọi hàm trực tiếp bằng một node chưa kiểm soát scope rồi coi selector allowlist như authorization.

## 8. Java/JAXP: XPath variables và selector allowlist

Trong Java, API `javax.xml.xpath` cung cấp `XPath` và `XPathVariableResolver`. Cách binding giá trị khác với `lxml` và cần cài đặt resolver riêng. Nhưng nguyên tắc vẫn tương tự: **biểu thức cố định, giá trị ở biến**.

Ví dụ tối giản, giả định `org.w3c.dom.Document xmlDocument` đã được parse an toàn và `tenantId` đến từ principal đã xác thực:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import java.util.Map;

public final class CatalogQuery {
    static final Map<String, String> FIELD_PATHS = Map.of(
        "title", "./title/text()",
        "price", "./price/text()",
        "sku", "./sku/text()"
    );

    public static String readField(
            Document xmlDocument,
            String rawItemId,
            String rawField,
            String trustedTenantId) throws Exception {

        String fieldPath = FIELD_PATHS.get(rawField);
        if (fieldPath == null) {
            throw new IllegalArgumentException("Unsupported field");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        Map<QName, Object> values = Map.of(
            new QName("itemId"), rawItemId,
            new QName("tenantId"), trustedTenantId
        );
        xpath.setXPathVariableResolver(values::get);

        NodeList items = (NodeList) xpath.evaluate(
            "/catalog/item[@id = $itemId and @tenant = $tenantId]",
            xmlDocument,
            XPathConstants.NODESET
        );

        if (items.getLength() != 1) {
            return null;
        }

        // fieldPath chỉ đến từ FIELD_PATHS cố định.
        return xpath.evaluate(fieldPath, items.item(0));
    }
}
```

Lưu ý:

- `XPathVariableResolver` đưa `rawItemId`/`trustedTenantId` vào **giá trị**, không ghép vào biểu thức.
- `FIELD_PATHS` kiểm soát cấu trúc selector; input không được biến thành path tùy ý.
- Demo chưa có validation ID, cardinality field, ACL chi tiết hoặc cơ chế parse XML. Những phần này phải được bổ sung ở biên ứng dụng.
- Khi parse XML qua JAXP, cần cấu hình bảo vệ **DTD, external entities, XInclude, external access và giới hạn tài nguyên** theo parser/provider cụ thể, chứ không chỉ kiểm soát XPath.
- Với môi trường dùng XPath 2.0/3.1 hoặc một engine khác, API bind variable/khả năng xử lý kiểu có thể thay đổi; tham khảo đúng tài liệu engine.

**XPathVariableResolver không tự giới hạn selector**. Nếu ứng dụng ghép `rawField` vào path rồi đánh giá, nó vẫn có nguy cơ injection ngay cả khi ID được binding chuẩn.

## 9. XML namespace: chọn namespace theo code, không theo input thô

XML có thể có namespace:

```xml
<c:catalog xmlns:c="urn:shop:catalog">
  <c:item id="P-100">
    <c:title>Bàn học</c:title>
  </c:item>
</c:catalog>
```

XPath không tự hiểu rằng mọi tag có phần tiền tố `c:` đều tương đương tag không prefix. Cần khai báo namespace mapping đúng theo engine:

```python
from lxml import etree

NAMESPACES = {"c": "urn:shop:catalog"}

TITLE_SELECTOR = etree.XPath(
    "./c:title/text()",
    namespaces=NAMESPACES,
)
ITEM_SELECTOR = etree.XPath(
    "/c:catalog/c:item[@id = $item_id]",
    namespaces=NAMESPACES,
)
```

Những lưu ý bảo mật:

1. Namespace prefix trong XPath được ánh xạ sang URI namespace; **prefix trong tài liệu XML và prefix trong biểu thức XPath không nhất thiết phải trùng**, miễn URI đúng.
2. Không nhận namespace URI hoặc prefix tùy ý từ request rồi lắp vào biểu thức.
3. Không dùng `local-name()` để bỏ qua mọi namespace một cách vô điều kiện; điều đó có thể chọn nhầm những nút ở namespace khác và làm rộng tập kết quả.
4. Nếu ứng dụng hỗ trợ nhiều loại XML hợp lệ, dùng **mapping loại tài liệu sang namespace/selector cố định**, không nhận biểu thức namespace tự do.
5. Chỉ tiêu dùng XML từ nguồn hợp lệ, với parser và chính sách external resources phù hợp.

Một yêu cầu có selector hợp lệ nhưng trỏ sang namespace/tài liệu không được phép vẫn phải bị từ chối theo **authorization và phạm vi dữ liệu**.

## 10. XQuery: nguyên tắc giống nhau nhưng API khác

**XQuery** là ngôn ngữ truy vấn và biến đổi XML có thể hỗ trợ nhiều biểu thức, FLWOR, biến, hàm, truy cập tài liệu và cấu trúc phức tạp hơn. Nếu một ứng dụng nhận XQuery source từ client rồi gọi bộ đánh giá, người dùng có thể điều khiển logic xử lý theo những khả năng mà engine cho phép.

Mẫu thiết kế cần tránh (pseudocode):

```text
querySource = "for $x in ... where $x/@id = '" + userId + "' return ..."
executeXQuery(querySource)
```

Không nên thay bằng “escape vài dấu nháy rồi ghép tiếp”. Thay vào đó, dùng **XQuery source cố định** và truyền giá trị qua **external variable binding** nếu processor hỗ trợ:

```xquery
declare variable $requestedId as xs:string external;

for $item in doc("catalog.xml")/catalog/item
where string($item/@id) = $requestedId
return $item/title/text()
```

**Đây chỉ là biểu thức minh họa**: ứng dụng phải bind `$requestedId` qua API của XQuery processor đang dùng. Tệp `catalog.xml` trong ví dụ phải được ứng dụng lựa chọn, không là URI do người dùng trực tiếp điều khiển. Với tài liệu nhạy cảm, bổ sung quyền theo tenant/owner hoặc áp dụng danh tính có giới hạn; biểu thức trên chưa tự bảo đảm authorization.

Nếu client cần chọn trường đầu ra, vẫn nên dùng:
- Các **query template cố định** được ánh xạ từ enum.
- Hoặc một AST/query builder có cấu trúc mà ứng dụng kiểm soát, không ghép chuỗi nguồn XQuery từ client.

**XPath variables và XQuery external variables bảo vệ giá trị**, không phải phép chèn tên node/function vào source bằng macro. Những API cho thực thi biểu thức động hoặc đọc external resources phải được kiểm tra đặc biệt về quyền và availability.

## 11. XPath injection, XXE và XSLT injection là những vấn đề khác nhau

Nhiều hệ thống dùng XML qua nhiều tầng. Cần chỉ ra **bộ phân tích/bộ thực thi nào đang nhận dữ liệu**:

| Nhóm lỗi | Điểm giao dữ liệu–cú pháp | Phòng vệ chính |
| --- | --- | --- |
| **XPath injection** | Input ghép vào XPath expression | Biến cho giá trị, allowlist selector/toán tử |
| **XQuery injection** | Input ghép vào XQuery source | External variables, query templates/AST do server quản lý |
| **XXE / entity expansion** | XML parser xử lý entity/DTD/external references | Hạn chế DTD/entities, external access, giới hạn parser |
| **XSLT injection** | Input trở thành stylesheet source hoặc expression thực thi | Stylesheet cố định, tham số dữ liệu, giới hạn extension/resource |
| **Output XSS** | Kết quả XML/XPath được chèn vào HTML/JavaScript | HTML output encoding, DOM textContent, serialization phù hợp |
| **Authorization bypass** | Truy vấn đọc nút/tài liệu không được phép | Principal đáng tin, tenant/ACL/field-level permission |
| **Availability** | XPath/XQuery/XML gây tính toán/bộ nhớ quá lớn | Giới hạn tài liệu, độ phức tạp, timeout, rate limit |

Ví dụ dù một XPath selector đã thuộc allowlist, parser XML thiếu kiểm soát DTD/external entities vẫn có thể gặp rủi ro XXE theo cấu hình cụ thể. Ngược lại, khóa external entities không làm cho việc nối raw selector vào XPath trở nên an toàn.

Không dùng **HTML escaping** để “sanitize” XPath expression. Mỗi engine có cú pháp và cơ chế dữ liệu riêng; output encoding chỉ áp dụng tại sink đầu ra phù hợp.

## 12. Authorization: allowlist selector không phải quyền xem tài nguyên

Giả sử `field=price` là selector hợp lệ. Người dùng vẫn có thể:
- Không thuộc tenant của item.
- Chưa được cấp quyền xem item đang ở trạng thái nội bộ.
- Có quyền xem tên nhưng không được xem trường tài chính.
- Có quyền read nhưng không được phép export hoặc sửa XML.

**Allowlist trả lời “đường chọn nào hợp lệ về mặt cú pháp/thiết kế?”; authorization trả lời “ai được làm gì với dữ liệu nào?”**

Một chính sách minh họa:

```text
Principal đã xác thực:
  userId: U-17
  tenantId: shop-a
  permission: catalog.read

Request:
  itemId: P-100
  field: price

Kiểm tra:
  Có quyền catalog.read?
  P-100 thuộc shop-a?
  P-100 được phép xem ở trạng thái hiện tại?
  Role có quyền xem price?
  Chỉ khi tất cả đáp ứng mới chọn field và trả kết quả.
```

Không để client khai `tenantId=shop-a` hoặc `canSeePrice=true` rồi coi đó là chứng cứ quyền. Với hệ thống multi-tenant, có thể đưa điều kiện tenant vào XPath lookup như mục 5; tuy nhiên **phải dùng tenant từ server-authenticated context**, xét thêm ACL/owner khi cần.

### 12.1. Đường dữ liệu nhạy cảm không nên đến client dù bị ẩn

Nếu backend đánh giá XPath và trả toàn bộ XML rồi frontend chỉ chọn hiển thị `title`, người dùng vẫn có thể đọc `internalNote` trong network response. Hãy hạn chế ngay tại backend: chỉ trả **DTO gồm những field được cấp quyền**. Ẩn bằng CSS hoặc tắt hiển thị UI không phải authorization.

### 12.2. Tài liệu XML và nguồn dữ liệu cũng phải thuộc quyền

Nếu API nhận URI/file path để nạp XML rồi chạy selector, client có thể yêu cầu một tài liệu ngoài phạm vi dù selector là `title`. Phải ánh xạ **mã tài nguyên** sang document thuộc phạm vi quyền, không cho phép đọc file hoặc URL tùy ý. Với XQuery, quản lý chặt nguồn được phép cho `doc()`, `collection()` hoặc hàm truy cập external resource tương đương theo engine.

## 13. Phòng chống XPath injection với các bộ lọc động khác

Một chức năng có thể cho chọn nhiều điều kiện như loại sản phẩm, khoảng giá hoặc thứ tự. Nếu muốn hỗ trợ, hãy định nghĩa một **ngôn ngữ con nghiệp vụ**:

```json
{
  "category": "desk",
  "minPrice": 1000000,
  "field": "title"
}
```

Giới hạn:
- `category` là enum string, không phải predicate source.
- `minPrice` là number trong miền hợp lệ, không phải biểu thức XPath.
- `field` là mã nằm trong allowlist.
- Số điều kiện và độ dài/độ sâu đều có trần.
- Biến XPath mang giá trị; cấu trúc predicate và selector nằm trong code.

Ví dụ expression cố định cho XPath 1.0:

```xpath
/catalog/item[
    category = $category
    and number(price) >= $min_price
]
```

Với engine hỗ trợ XPath variables, hai biến là **giá trị đã được xác thực/parse**. Lưu ý xử lý `number(price)` theo XPath 1.0 có thể trả NaN nếu dữ liệu sai định dạng; phải định nghĩa chính sách dữ liệu, loại tiền tệ/đơn vị, giá trị âm và giới hạn theo nghiệp vụ.

Không cho client gửi trực tiếp `condition=price>1000000` hoặc `predicate=[...]` rồi nội suy vào biểu thức. Nếu số tổ hợp điều kiện ít, có thể viết những truy vấn cố định khác nhau; nếu phức tạp, dùng AST/DSL có schema và biên dịch từ allowlist.

### 13.1. XPath có thể tốn tài nguyên dù biểu thức chỉ đọc

Một số biểu thức duyệt mọi nút, áp dụng predicate/hàm trên cây lớn hoặc đánh giá lặp có chi phí cao. Với XPath/XQuery, kết quả cũng có thể chứa quá nhiều node hoặc kích thước lớn.

Hãy giới hạn:
1. Kích thước, độ sâu, số node và nguồn XML được parse.
2. Số selector/điều kiện một request được phép chọn.
3. Phạm vi subtree, độ rộng truy vấn, số kết quả trả về.
4. Thời gian đánh giá và quota theo principal/request.
5. Tập hàm/extension, quyền truy cập tài nguyên bên ngoài nếu engine hỗ trợ.

Một allowlist chứa selector `//*` hoặc `descendant::*` cũng có thể **quá rộng so với yêu cầu nghiệp vụ**. Vì vậy cần review **nội dung chính allowlist**, không chỉ việc kiểm tra membership.

## 14. Chọn selector cố định nhưng XML/schema có thể thay đổi

Allowlist không thể chỉ là một map được viết rồi bỏ quên. Cấu trúc XML có thể thêm field, chuyển namespace hoặc thay đổi cardinality.

Ví dụ ứng dụng ban đầu có:

```xml
<item><title>Bàn học</title></item>
```

Sau này XML có thêm:

```xml
<item>
  <title>Bàn học</title>
  <internalNote>Ghi chú riêng</internalNote>
</item>
```

Nếu selector allowlist chỉ có `./title/text()` thì phần tử mới không tự được công bố. Đây là lợi ích của **mapping cụ thể**. Nếu thay vào đó hệ thống cho mọi tên node khớp regex, việc thêm field có thể vô tình mở rộng tập dữ liệu client được truy cập.

Khi nâng cấp schema/XML:
- Review lại selector map và những field có quyền truy cập nhạy cảm.
- Test XML thiếu field, field lặp, nested element, attribute thay vì text.
- Quy định xử lý node-set rỗng, nhiều node hoặc kiểu kết quả khác string.
- Đảm bảo dữ liệu từ namespace khác không bị chọn nhầm.
- Thống nhất XML schema validation khi cần; nó **không thay thế** allowlist và authorization.

## 15. Ma trận kiểm thử XPath selector allowlist

| Tình huống | Thuộc tính cần kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `field=title` | Key hợp lệ | Chọn `./title/text()` |
| `field=price` | Key hợp lệ | Chọn `./price/text()` |
| `field=sku` | Key hợp lệ | Chọn `./sku/text()` |
| `field=internalNote` | Field không được công bố | Từ chối dù tên đơn giản |
| `field=..` | XPath axis/path | Từ chối trước đánh giá |
| `field=//*` | Selector quá rộng | Từ chối |
| `field=title%7Cprice` (giải mã thành phép hợp) | Phép hợp biểu thức | Từ chối do không có trong allowlist |
| `field=ancestor::*` | Axis không được hỗ trợ | Từ chối |
| `field=` | Chuỗi rỗng | Từ chối |
| `field=["title"]` | Sai kiểu scalar | Từ chối |
| `field=title&field=price` | Duplicate query parameter | Từ chối theo hợp đồng một giá trị |
| `itemId=P-100` | Giá trị ID hợp lệ | Bind qua biến, không ghép nguồn |
| ID chứa dấu nháy và toán tử XPath | Ranh giới biến XPath | Không thay đổi cấu trúc expression |
| ID khác tenant | Object-level authorization | Không trả item |
| Key hợp lệ nhưng role không được xem `price` | Field-level authorization | Từ chối trường giá |
| XPath trả nhiều text node ngoài schema | Kiểm tra cardinality | Không âm thầm trả dữ liệu ngoài hợp đồng |
| XML có namespace khác | Namespace mapping | Không chọn nhầm node |
| XML có DTD/entity ngoài chính sách | XML parser | Từ chối hoặc không resolve theo cấu hình |
| Selector được áp dụng trên document quá lớn | Availability | Bị giới hạn kích thước/chi phí |
| Output có ký tự `<`, `&` | HTML/DOM sink | Encode hoặc sử dụng `textContent` |
| XQuery chọn `doc()` khác nguồn được phép | Resource authorization | Không cho truy cập tùy ý |

### 15.1. Unit test với Python/lxml

Giả sử đã có `parse_catalog_xml`, `parse_field_key`, `ITEM_LOOKUP`, `read_catalog_field` và `Actor`:

```python
import pytest

XML = b"""
<catalog>
  <item id="P-100" tenant="shop-a">
    <title>Desk</title>
    <price>1200</price>
    <sku>D-1</sku>
    <internalNote>private</internalNote>
  </item>
  <item id="P-200" tenant="shop-b">
    <title>Other</title>
    <price>900</price>
    <sku>D-2</sku>
    <internalNote>secret</internalNote>
  </item>
</catalog>
"""
ROOT = parse_catalog_xml(XML)
ACTOR = Actor(tenant_id="shop-a", user_id="U-17")


def test_allowed_selector():
    assert read_catalog_field(ROOT, "P-100", "title", ACTOR) == "Desk"


@pytest.mark.parametrize(
    "field",
    ["internalNote", "..", "//*", "title|price", "ancestor::*", ""],
)
def test_unknown_selector_is_rejected(field):
    with pytest.raises(ValueError):
        parse_field_key(field)


def test_other_tenant_not_visible():
    assert read_catalog_field(ROOT, "P-200", "title", ACTOR) is None


def test_xpath_variables_do_not_reparse_id_as_expression():
    # Thử trực tiếp biến XPath để tách hiệu quả binding khỏi regex ID.
    matches = ITEM_LOOKUP(
        ROOT,
        item_id="x' or '1'='1",
        tenant_id="shop-a",
    )
    assert matches == []
```

Test cuối chỉ xác nhận: chuỗi có ký pháp giống cú pháp XPath **vẫn được xử lý như giá trị** khi bind qua variable; nó không bị coi là predicate. Trong endpoint ví dụ, `parse_item_id` còn có thể từ chối ID này vì không phù hợp format.

### 15.2. Integration test và kiểm tra luồng dữ liệu

Bên cạnh unit test, cần xác minh:

1. Query parameter parser thực sự trả **một string**, không dùng bản raw sau validation.
2. Endpoint không bao giờ truyền `field` thô trực tiếp vào `xpath()`/`evaluate()`.
3. Khi dùng XPath variables, giá trị có ký tự đặc biệt không thay đổi query source.
4. Selector được đánh giá trên đúng subtree đã được kiểm tra quyền.
5. Người dùng khác tenant/ACL không thấy node trái phép, dù selector có trong allowlist.
6. XML không hợp lệ, XML quá lớn, DTD/entity bị chặn theo parser policy.
7. Namespaces được resolve theo cấu hình cố định.
8. Nếu kết quả được đưa lên HTML/JavaScript, cơ chế output encoding được áp dụng đúng ngữ cảnh.
9. Biểu thức XPath/XQuery bị giới hạn chi phí và thời gian theo yêu cầu dịch vụ.
10. Dữ liệu từ XML được dùng tiếp ở SQL, shell, template hoặc LLM **không được nâng thành cú pháp/chỉ thị**.

Đừng chỉ kiểm tra phản hồi có mã `200`; hãy kiểm tra cả **những trường hợp phải từ chối** và **không có nội dung nhạy cảm trong response**.

## 16. Anti-patterns và cách sửa

| Anti-pattern | Vì sao sai? | Cách thay thế |
| --- | --- | --- |
| Ghép `itemId` vào dấu nháy XPath | Dữ liệu có thể đổi predicate | Bind XPath variable |
| Ghép raw `field` vào path | Client quyết định node/axis/hàm | Map field key sang selector cố định |
| Chỉ kiểm tra selector bằng regex | Tên field nhạy cảm vẫn có thể hợp lệ | Exact-match allowlist nghiệp vụ |
| Cho chọn mọi selector XML | Phạm vi rộng, khó bảo vệ quyền và chi phí | Mã nghiệp vụ + subtree/field allowlist |
| Ghép `tenantId` do client gửi | Có thể làm rơi scope quyền | Tenant từ authenticated principal |
| Chỉ chặn dấu nháy đơn | Không bảo vệ các vùng cấu trúc khác | Variable binding + cấu trúc cố định |
| Dùng XML parser mặc định cho nguồn ngoài | Có thể bật DTD/entity/external resources theo cấu hình | Cấu hình parser và giới hạn tài nguyên |
| Chuyển toàn bộ XML cho frontend | Có thể lộ field nội bộ | DTO tối thiểu theo quyền |
| Đem XPath result vào `innerHTML` | Rủi ro XSS tại HTML parser | `textContent` hoặc output encoding đúng ngữ cảnh |
| Cho raw XQuery source qua request | Client điều khiển chương trình truy vấn | Query cố định, external variables, allowlist |

Không nên coi việc dùng `try/except` để bắt lỗi parser là biện pháp chống injection. Parser có thể **chấp nhận một biểu thức hợp lệ nhưng ngoài ý định**, vì vậy “không phát sinh lỗi” không chứng minh an toàn.

## 17. Tình huống thực hành: tài liệu nhân sự XML

Một hệ thống lưu hồ sơ nhân sự dạng XML:

```xml
<employees>
  <employee id="E-17" department="sales">
    <name>Lan</name>
    <jobTitle>Nhân viên kinh doanh</jobTitle>
    <salary>30000000</salary>
    <privateContact>...</privateContact>
  </employee>
</employees>
```

API muốn cho nhân viên xem hai trường `name` và `jobTitle` của chính họ, còn quản lý có thể xem một số trường khác theo chính sách.

**Thiết kế rủi ro:**

```python
expression = (
    "/employees/employee[@id='" + req_id + "']/"
    + req_field + "/text()"
)
return xml_root.xpath(expression)
```

Người gọi có thể ảnh hưởng cả predicate và selector. Không có authorization, không giới hạn field, và đầu ra là tập nút XML có thể vượt hợp đồng.

**Thiết kế phù hợp:**

1. Xác thực người gọi và suy ra `employee_id`/department/role từ server.
2. Nếu cho chọn ID khác, kiểm tra ACL: chủ thể có được đọc nhân viên đó không?
3. Định nghĩa `FIELD_SELECTORS` với mã `name` và `jobTitle` cho mọi nhân viên; mã `salary` chỉ áp dụng nếu role/ACL thực sự cho phép.
4. Lookup employee bằng biểu thức cố định với biến XPath cho ID và phạm vi.
5. Dùng selector tương đối trên node employee đã được kiểm tra quyền.
6. Trả DTO chỉ chứa dữ liệu được phép; không xuất nguyên XML chứa `salary`/`privateContact`.
7. Escape output ở HTML, giới hạn XML parser và thời gian đánh giá.
8. Test người dùng thường thử `field=salary` và `field=privateContact` đều bị từ chối dù tên hoàn toàn hợp lệ về cú pháp.

### Câu hỏi tự đánh giá

- Vì sao `field=name` phải là **mã nghiệp vụ** thay vì đoạn XPath tự do?
- `$employee_id` ở biểu thức XPath có vai trò khác gì với đường dẫn `/employees/employee`?
- Nếu client gửi ID có dấu nháy, binding bảo vệ cấu trúc truy vấn như thế nào?
- Có thể dùng regex cho tên node thay allowlist không? Vì sao?
- Nếu người dùng có quyền đọc employee nhưng không có quyền xem salary, bước kiểm tra nào còn thiếu?
- Tại sao khóa external entities ở XML parser không thay thế selector allowlist?
- Nếu kết quả XPath sau đó được đưa vào HTML hoặc lệnh shell, còn cần biện pháp nào?

## 18. Tổng kết

**Allowlist XPath selector** là cách biến quyền lựa chọn của client thành **một tập đường đi đã được server kiểm soát**. Client chọn `title`, `price` hoặc mã nghiệp vụ khác; server tự quyết định biểu thức XPath, phạm vi subtree và kiểu dữ liệu trả về. Không cho client gửi raw selector/axis/predicate/function rồi thực thi như nguồn truy vấn.

**Biến XPath dùng để truyền giá trị; allowlist dùng để chọn cấu trúc.** Hai cơ chế bổ sung cho nhau: ID, tên hoặc giá trị lọc cần binding khi engine hỗ trợ, còn tên nút, đường dẫn, toán tử và loại truy vấn động cần lựa chọn cấu trúc an toàn từ code. Với XQuery, nguyên tắc tương tự nhưng API truyền external variables phụ thuộc processor.

Để phòng vệ đầy đủ, cần thêm **XML parser an toàn, giới hạn tài nguyên, authorization của principal đối với document/nút/field, output encoding theo sink và kiểm thử các ca ngoài phạm vi**. Không xem một selector đã nằm trong allowlist là bằng chứng cho quyền truy cập dữ liệu.

Khi review, hãy hỏi: **“Dữ liệu bên ngoài chỉ chọn khóa nghiệp vụ được phép, hay đang được ghép thành biểu thức mà XPath/XQuery engine sẽ diễn giải như cú pháp?”**
