# Tích hợp Redis cho dữ liệu tạm, cache và nhu cầu phối hợp

> **Trọng tâm bài học:** Thiết kế ranh giới tích hợp Redis cho cache, dữ liệu tạm và phối hợp worker trong ứng dụng Python. **Nguyên tắc cốt lõi:** Phân biệt bản sao có thể tái tạo với nguồn sự thật; mỗi nhóm khóa cần thời hạn, chính sách khi lỗi và giới hạn trách nhiệm rõ ràng.

## Mục tiêu học tập

- Phân loại dữ liệu thành cache tái tạo được, trạng thái tạm và dữ liệu nghiệp vụ phải lưu bền.
- Thiết kế khóa, JSON có phiên bản và TTL phù hợp cho kết quả có dữ liệu lẫn kết quả âm.
- Đối chiếu luồng cache-aside bằng mock và đồng hồ thủ công, phân biệt hit, miss, dữ liệu sai schema và lỗi cache.
- Lựa chọn vòng đời client đồng bộ hoặc bất đồng bộ theo CLI, WSGI, ASGI và worker nền.
- Phân tích giới hạn của lease, phép tăng nguyên tử và retry để không giao tính đúng đắn nghiệp vụ cho cache.


Trong ứng dụng Python, Redis thường đứng cạnh cơ sở dữ liệu chính để chia sẻ dữ liệu ngắn hạn giữa các tiến trình: kết quả đọc được dùng lại, tiến độ công việc, bộ đếm hoặc dấu hiệu một worker đang làm mới cache. Đưa dữ liệu vào Redis chỉ là bước đầu. Thiết kế tích hợp còn phải trả lời: dữ liệu mất đi có chấp nhận được không, ai cập nhật nó, nó hết hạn khi nào và ứng dụng làm gì nếu không đọc được Redis?

Bài học thuộc chương **Bộ nhớ đệm và trạng thái**, tập trung vào ứng dụng Python từ CLI đến dịch vụ web WSGI/ASGI và worker nền. Mọi dữ liệu minh họa đều giả lập. Phần thực hành dùng bộ nhớ trong, đồng hồ điều khiển bằng tay và tối đa vài khóa; không yêu cầu cài, khởi động hay kết nối một máy chủ Redis. Đoạn adapter chỉ mô tả ranh giới tích hợp với client đã được cung cấp, không chứa endpoint hoặc thông tin xác thực.

## Redis giữ vai trò gì trong kiến trúc?

Xét một dịch vụ danh mục có dữ liệu sản phẩm trong cơ sở dữ liệu quan hệ. API và CLI cùng gọi một lớp nghiệp vụ; worker nền có thể làm mới dữ liệu hiển thị. Nếu mỗi tiến trình dùng một `dict`, chúng có các bản sao riêng. Một tiến trình cập nhật `dict` không cập nhật bộ nhớ của tiến trình khác. Redis cung cấp điểm truy cập dùng chung, nhưng kéo theo độ trễ I/O, giới hạn tài nguyên và các tình huống lỗi của hệ thống phân tán.

```text
CLI / API WSGI / API ASGI / worker nền
                  |
           lớp dịch vụ Python
             /           \
    cơ sở dữ liệu       cổng cache/trạng thái
    nguồn sự thật              |
                              Redis
```

Không dùng chung một chính sách cho mọi loại dữ liệu:

| Loại dữ liệu | Có thể tạo lại? | Hậu quả nếu mất | Thiết kế khởi đầu |
|---|---|---|---|
| Bản mô tả sản phẩm để hiển thị | Có, từ cơ sở dữ liệu | Đọc nguồn chậm hơn | Cache có TTL, cho phép bỏ qua cache |
| Tiến độ một tác vụ mô phỏng | Có thể tính lại một phần | Mất chỉ báo tiến độ | Trạng thái ngắn hạn, kết quả cuối lưu bền |
| Bản nháp chỉ nằm trong Redis | Không chắc | Người dùng mất nội dung | Cần quyết định độ bền rõ ràng, không coi là cache |
| Bộ đếm để điều tiết tải | Không cần lưu mãi | Quyết định điều tiết thay đổi | Phép tăng nguyên tử, cửa sổ có hạn |
| Lease làm mới cache | Chỉ là quyền tạm thời | Có thể làm mới trùng | Hết hạn, nhận diện chủ sở hữu, chấp nhận làm trùng |
| Đơn hàng đã xác nhận | Không được mất | Sai nghiệp vụ | Ghi vào kho bền vững có giao dịch và ràng buộc |

**Nguồn sự thật** là nơi quyết định dữ liệu nào đúng khi các bản sao khác nhau. Trong ví dụ này, đó là cơ sở dữ liệu sản phẩm, không phải Redis. Không suy ra “dữ liệu không tồn tại” chỉ vì một khóa cache không tồn tại.

Redis có các cơ chế lưu bền và sao chép, nhưng lựa chọn chúng không tự biến một luồng ghi qua nhiều hệ thống thành một giao dịch duy nhất. Nếu định dùng Redis làm kho chính cho một phần nghiệp vụ, cần thiết kế riêng yêu cầu mất dữ liệu, khôi phục và tính nhất quán. Bài này chỉ dùng Redis cho dữ liệu có thể tái tạo hoặc trạng thái phối hợp không quyết định tính đúng đắn cuối cùng.

## Chọn cấu trúc dữ liệu và thiết kế khóa

### Chọn theo thao tác, không theo hình dạng đối tượng Python

| Nhu cầu | Cấu trúc phù hợp để cân nhắc | Lưu ý thiết kế |
|---|---|---|
| Một tài liệu nhỏ đọc/ghi nguyên khối | String chứa JSON | Có phiên bản schema, kiểm tra kích thước |
| Một nhóm thuộc tính cập nhật riêng lẻ | Hash | Quy định ai sửa từng trường; tránh bản ghi nửa cũ nửa mới |
| Kiểm tra một phần tử đã được thấy | Set | Giới hạn số phần tử và thời gian giữ |
| Sắp xếp theo điểm hoặc thời điểm | Sorted set | Có chính sách loại bỏ phần tử cũ |
| Thông báo nhất thời cho bên đang nghe | Pub/Sub | Không coi là hàng đợi bền vững |
| Luồng công việc cần theo dõi tiêu thụ | Stream hoặc hệ thống hàng đợi phù hợp | Cần thiết kế xác nhận, thử lại và xử lý trùng |

Danh sách này là gợi ý lựa chọn kiến trúc, không phải yêu cầu dùng hết các kiểu dữ liệu. Với một đối tượng nhỏ được đọc nguyên khối, String và JSON thường là điểm bắt đầu dễ kiểm thử hơn việc phân tán từng thuộc tính qua nhiều khóa. Với tác vụ nền quan trọng, dùng giao thức hàng đợi đã được thiết kế cho xác nhận và phục hồi thay vì tự coi một thông báo là bằng chứng công việc đã hoàn thành.

### Khóa là một hợp đồng giữa các thành phần

Một quy ước khóa cho dữ liệu giả lập:

```text
lab:catalog:test:v1:product:101
lab:catalog:test:v1:job:7
lab:catalog:test:v1:lease:product:101
```

Các phần lần lượt diễn đạt phạm vi phòng học, dịch vụ, môi trường, phiên bản biểu diễn và định danh đối tượng. Khi có nhiều khách hàng, thêm định danh tenant đã chuẩn hóa vào khóa và vẫn kiểm tra phân quyền ở lớp nghiệp vụ. Tách prefix không thay thế kiểm soát truy cập.

Các quy tắc cần thống nhất:

- Không đưa tên, email, token hoặc nội dung riêng tư trực tiếp vào tên khóa.
- Giới hạn độ dài đầu vào. Không ghép tùy ý mọi tham số HTTP thành vô số khóa khác nhau.
- Nếu cùng một truy vấn có phân trang, bộ lọc hoặc ngôn ngữ, khóa phải phản ánh những yếu tố thực sự làm đổi kết quả.
- Phiên bản khóa giải quyết thay đổi biểu diễn; nó không tự giải quyết thứ tự cập nhật nghiệp vụ.
- Mỗi nhóm khóa có chủ sở hữu, giới hạn kích thước, TTL và chính sách khi lỗi.

Không dùng `pickle` để biến một giá trị cache thành đối tượng Python. Trong thiết kế này, JSON được giải mã rồi kiểm tra lại schema; dữ liệu cache vẫn có thể sai kiểu hoặc thuộc phiên bản cũ.

## TTL, cache miss và chính sách đọc

TTL là khoảng thời gian một khóa được phép tồn tại. Với Redis, `SET` có thể ghi giá trị cùng thời hạn qua `EX` hoặc `PX`; `NX` chỉ ghi nếu khóa chưa tồn tại. Ghi lại bằng `SET` thông thường không mặc nhiên giữ TTL cũ. Vì vậy adapter bên dưới luôn yêu cầu thời hạn khi ghi cache. Xem [ngữ nghĩa của SET](https://redis.io/docs/latest/commands/set/).

Không nên ghi giá trị rồi mới gắn TTL bằng hai yêu cầu độc lập: nếu ứng dụng dừng giữa chúng, khóa có thể còn lại không đúng thời hạn. Gắn thời hạn trong cùng thao tác ghi giúp loại bỏ khoảng trống đó cho một giá trị String.

Các trường hợp đọc phải được phân biệt:

| Tình huống | Ý nghĩa | Hành động trong cache danh mục |
|---|---|---|
| Nhận được tài liệu hợp lệ | Cache hit | Trả bản sao đã giải mã |
| Không có khóa | Cache miss | Đọc cơ sở dữ liệu |
| Có khóa nhưng schema sai | Cache không dùng được | Bỏ giá trị đó, đọc nguồn, ghi lại nếu được |
| Không truy cập được Redis | Cache error | Đọc nguồn nếu chính sách cho phép, ghi nhận lỗi |
| Đọc nguồn thất bại | Lỗi của nguồn sự thật | Báo lỗi phù hợp, không chuyển thành “không tìm thấy” |

Khi quan sát thời hạn bằng Redis thật, `TTL` trả số giây còn lại; `-1` nghĩa là khóa không có thời hạn, `-2` nghĩa là không có khóa. Đọc `GET` thông thường không gia hạn thời gian sống. Nếu cần gia hạn khi truy cập, phải coi đó là một chính sách riêng, có giới hạn tổng thời gian lưu. Xem [khóa và thời hạn trong Redis](https://redis.io/docs/latest/develop/using-commands/keyspace/).

### Cache-aside cho luồng đọc

```mermaid
flowchart TD
    A["Yêu cầu đọc sản phẩm"] --> B["Đọc khóa cache"]
    B --> C{"Tài liệu hợp lệ?"}
    C -->|Có, kể cả kết quả âm| D["Trả kết quả đã giải mã"]
    C -->|Miss hoặc sai schema| E["Đọc nguồn sự thật"]
    B -->|Lỗi cache| E
    E --> F{"Đọc nguồn thành công?"}
    F -->|Không| G["Chuyển lỗi nguồn cho lớp gọi"]
    F -->|Có| H["Mã hóa và ghi cache kèm TTL"]
    H -->|Ghi được hoặc cache không dùng được| I["Trả kết quả từ nguồn"]
```

Đây là **cache-aside**: ứng dụng chủ động đọc và điền cache. Cache không tự biết cơ sở dữ liệu vừa đổi.

Ví dụ giả định sản phẩm hiển thị được phép cũ tối đa khoảng 30 giây trong điều kiện đọc/ghi thông thường. Có thể chọn TTL 30 giây cho kết quả có dữ liệu, 5 giây cho kết quả không tìm thấy. TTL ngắn cho kết quả âm giúp một sản phẩm mới không bị che khuất quá lâu. Tuy vậy, cache âm không thích hợp cho mọi tài nguyên, nhất là kết quả phụ thuộc quyền truy cập mà khóa chưa biểu diễn đầy đủ.

Một TTL không bảo đảm độ cũ tuyệt đối trong mọi lịch chạy: tiến trình đọc nguồn cũ rồi bị tạm dừng trước khi ghi cache có thể điền lại bản cũ muộn hơn dự kiến. Muốn cam kết mạnh hơn cần có phiên bản dữ liệu, kiểm tra thứ tự hoặc cơ chế nhất quán khác, không chỉ một con số TTL.

## Sản phẩm mẫu: cache danh mục Python đầu-cuối

Các đoạn Python tiếp theo dùng cùng một ngữ cảnh mã, hướng tới Python 3.10 trở lên. Chúng chỉ là nội dung bài học, không đòi hỏi thực thi. Chúng không mở socket, không tạo dịch vụ và không đọc bí mật từ môi trường.

**Đầu vào và sản phẩm bàn giao:** Nguồn giả lập ban đầu chỉ có `Product(101, "Sổ mô phỏng", 1)`; mã 102 chưa có. Đồng hồ bắt đầu ở giây 0, cache rỗng; TTL tương ứng là 30 và 5 giây. Bốn khối Python trong mục này, ghép theo thứ tự từ phần import đến các assertion cuối, tạo thành một tệp Python tự chứa chỉ dùng thư viện chuẩn. Sản phẩm gồm cổng `StringCache`, mock hữu hạn, bộ mã hóa có schema và dịch vụ đọc; các assertion mô tả kết quả nghiệm thu, không yêu cầu chạy bài học.

### Cổng truy cập và bản thay thế trong bộ nhớ

Một `Protocol` giúp dịch vụ phụ thuộc vào thao tác cần thiết thay vì phụ thuộc vào một biến client toàn cục. Bản thay thế dưới đây cố ý chỉ có một tập chức năng nhỏ. Nó giới hạn 32 khóa, mỗi giá trị 2.048 byte và mỗi TTL tối đa 300 giây.

```python
from collections.abc import Callable
from dataclasses import asdict, dataclass
import json
from typing import Protocol


class CacheUnavailable(RuntimeError):
    """Đường cache tạm thời không sử dụng được."""


class StringCache(Protocol):
    def get(self, key: str) -> str | None:
        """Trả chuỗi hoặc None nếu khóa không tồn tại."""

    def set(
        self, key: str, value: str, *, ex: int, nx: bool = False
    ) -> bool:
        """Ghi kèm TTL; trả False khi điều kiện NX không thỏa."""

    def delete(self, key: str) -> int:
        """Trả số khóa đã xóa, bằng 0 hoặc 1."""


@dataclass
class ManualClock:
    now: float = 0.0

    def advance(self, seconds: float) -> None:
        if not 0 <= seconds <= 300:
            raise ValueError("Bước thời gian phải từ 0 đến 300 giây")
        self.now += seconds


class MemoryRedis:
    """Mô hình tuần tự cho bài học, không phải Redis server."""

    def __init__(self, clock: Callable[[], float]):
        self.clock = clock
        self.available = True
        self._items: dict[str, tuple[str, float]] = {}

    def _check(self) -> None:
        if not self.available:
            raise CacheUnavailable("Cache mô phỏng đang tắt")

    def _purge_expired(self) -> None:
        expired = [
            key for key, (_, deadline) in self._items.items()
            if deadline <= self.clock()
        ]
        for key in expired:
            del self._items[key]

    def get(self, key: str) -> str | None:
        self._check()
        self._purge_expired()
        item = self._items.get(key)
        return None if item is None else item[0]

    def set(
        self, key: str, value: str, *, ex: int, nx: bool = False
    ) -> bool:
        self._check()
        if type(ex) is not int or not 1 <= ex <= 300:
            raise ValueError("TTL phải là số nguyên từ 1 đến 300")
        if len(key.encode("utf-8")) > 128:
            raise ValueError("Khóa vượt giới hạn của mô hình")
        if len(value.encode("utf-8")) > 2048:
            raise ValueError("Giá trị vượt giới hạn của mô hình")
        self._purge_expired()
        if nx and key in self._items:
            return False
        if key not in self._items and len(self._items) >= 32:
            raise CacheUnavailable("Đã đạt giới hạn khóa mô phỏng")
        self._items[key] = (value, self.clock() + ex)
        return True

    def delete(self, key: str) -> int:
        self._check()
        self._purge_expired()
        return int(self._items.pop(key, None) is not None)
```

Đồng hồ được truyền vào giúp kiểm tra hết hạn mà không cần `sleep`. Giá trị được lưu dưới dạng chuỗi, nên người gọi không vô tình sửa trực tiếp một đối tượng dùng chung trong cache.

Mô hình này không có mạng, đa luồng, eviction, transaction, replication hay failover. Nó không chứng minh tính nguyên tử giữa các tiến trình. Các giới hạn 32 khóa, 2.048 byte và 300 giây là lựa chọn của bài học, không phải giới hạn của Redis.

### Schema có phiên bản, phân biệt không có khóa và không có sản phẩm

Sản phẩm giả lập chỉ gồm mã, nhãn và số phiên bản. Một tài liệu cache có `found: false` là kết quả âm có chủ ý; `None` từ cổng cache nghĩa là không có khóa. Không dùng kiểm tra `if raw` để gộp mọi giá trị thành cache miss.

```python
@dataclass(frozen=True)
class Product:
    id: int
    label: str
    revision: int


class InvalidCachedValue(ValueError):
    pass


def product_key(product_id: int) -> str:
    if type(product_id) is not int or not 1 <= product_id <= 999999:
        raise ValueError("Mã sản phẩm nằm ngoài phạm vi bài học")
    return f"lab:catalog:test:v1:product:{product_id}"


def encode_product(product: Product | None) -> str:
    payload = {
        "schema": 1,
        "found": product is not None,
        "product": None if product is None else asdict(product),
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if len(raw.encode("utf-8")) > 2048:
        raise InvalidCachedValue("Tài liệu quá lớn")
    return raw


def decode_product(raw: str, expected_id: int) -> Product | None:
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 2048:
        raise InvalidCachedValue("Dữ liệu cache sai kiểu hoặc quá lớn")
    try:
        document = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise InvalidCachedValue("JSON không hợp lệ") from exc
    if not isinstance(document, dict):
        raise InvalidCachedValue("Cần một JSON object")
    if type(document.get("schema")) is not int or document["schema"] != 1:
        raise InvalidCachedValue("Phiên bản schema không được hỗ trợ")
    if document.get("found") is False and document.get("product") is None:
        return None
    item = document.get("product")
    if document.get("found") is not True or not isinstance(item, dict):
        raise InvalidCachedValue("Thiếu tài liệu sản phẩm")
    if (
        type(item.get("id")) is not int
        or item["id"] != expected_id
        or not isinstance(item.get("label"), str)
        or not 1 <= len(item["label"]) <= 100
        or type(item.get("revision")) is not int
        or item["revision"] < 1
    ):
        raise InvalidCachedValue("Thuộc tính sản phẩm không hợp lệ")
    return Product(item["id"], item["label"], item["revision"])
```

Ở đây phiên bản schema là phiên bản cách mã hóa. `revision` là phiên bản của sản phẩm. Hai loại phiên bản giải quyết hai vấn đề khác nhau: đọc được tài liệu và xác định dữ liệu mới hơn.

### Dịch vụ đọc không che giấu lỗi nguồn

```python
class ProductService:
    def __init__(
        self,
        cache: StringCache,
        load_product: Callable[[int], Product | None],
    ):
        self.cache = cache
        self.load_product = load_product

    def get(self, product_id: int) -> Product | None:
        key = product_key(product_id)
        try:
            raw = self.cache.get(key)
        except CacheUnavailable:
            # Ứng dụng thật tăng metric cache_error tại đây.
            raw = None

        if raw is not None:
            try:
                return decode_product(raw, product_id)
            except InvalidCachedValue:
                # Ghi nhận cache_invalid, không ghi toàn bộ payload vào log.
                try:
                    self.cache.delete(key)
                except CacheUnavailable:
                    pass

        # Không đặt lời gọi nguồn trong except dành cho cache.
        product = self.load_product(product_id)
        ttl = 30 if product is not None else 5
        try:
            raw = encode_product(product)
            self.cache.set(key, raw, ex=ttl)
        except (CacheUnavailable, InvalidCachedValue):
            # Không ghi được cache vẫn trả dữ liệu vừa đọc từ nguồn.
            pass
        return product
```

Lớp dịch vụ không bắt `Exception` trên toàn bộ luồng. Nếu `load_product` gặp lỗi cơ sở dữ liệu, lỗi đó phải được lớp API, CLI hoặc worker xử lý theo hợp đồng của chúng. Nếu dữ liệu nguồn vi phạm hợp đồng kiểu `Product`, đó cũng là lỗi cần sửa, không phải một cache miss bình thường.

Các nhánh `pass` chỉ biểu đạt chính sách không để lỗi cache chặn thao tác đọc trong ví dụ nhỏ. Trong ứng dụng thật, cần metric và log có lấy mẫu; không được biến chúng thành lỗi im lặng kéo dài.

### Tình huống hữu hạn để tự đối chiếu

```python
clock = ManualClock()
cache = MemoryRedis(lambda: clock.now)
rows = {101: Product(101, "Sổ mô phỏng", 1)}
source_reads = [0]


def load_from_mock_database(product_id: int) -> Product | None:
    source_reads[0] += 1
    return rows.get(product_id)


service = ProductService(cache, load_from_mock_database)

assert service.get(101) == rows[101]
assert source_reads[0] == 1
assert service.get(101) == rows[101]
assert source_reads[0] == 1

clock.advance(31)
assert service.get(101) == rows[101]
assert source_reads[0] == 2

assert service.get(102) is None
assert service.get(102) is None
assert source_reads[0] == 3

cache.available = False
assert service.get(101) == rows[101]
assert source_reads[0] == 4
cache.available = True

cache.set(product_key(101), "[]", ex=30)
assert service.get(101) == rows[101]
assert source_reads[0] == 5
```

Lần đọc thứ hai của mã 101 dùng lại cache. Sau 31 giây giả lập, dữ liệu đã hết hạn nên cần đọc nguồn. Hai lần đọc mã 102 chỉ đọc nguồn một lần nhờ cache âm. Khi cache không dùng được, dịch vụ vẫn đọc được nguồn. Giá trị `[]` là JSON hợp lệ nhưng sai schema nên bị thay bằng dữ liệu từ nguồn.

Đây là kiểm tra hành vi tuần tự, không phải đo hiệu năng và không phải kiểm thử Redis thật. Không thể dùng các kết quả này để kết luận một cấu hình triển khai có an toàn khi failover hoặc đủ năng lực chịu tải.

**Phân tích thiết kế:**

1. **Cổng nhỏ, phụ thuộc truyền vào:** Dịch vụ không cần biết cách mở kết nối; mock và adapter có cùng hợp đồng nên logic cache-aside tách khỏi lifecycle của framework.
2. **Chuỗi JSON, schema và mã sản phẩm được kiểm tra:** Giá trị `[]` tuy là JSON nhưng không phải tài liệu sản phẩm. Bỏ nó rồi đọc nguồn giữ nguyên tính đúng đắn thay vì trả dữ liệu sai cho người gọi.
3. **TTL và đồng hồ tách biệt:** 30 giây cho dữ liệu có thật, 5 giây cho kết quả âm thể hiện hai mức chấp nhận dữ liệu cũ; đồng hồ thủ công cho phép đối chiếu ranh giới hết hạn mà không chờ thời gian thật.
4. **Phân ranh lỗi:** Cache ngừng hoạt động vẫn cho phép đọc danh mục từ nguồn; lỗi nguồn không bị chuyển thành `None`. Trong kịch bản, tổng số lần đọc nguồn cuối cùng là 5, ứng với điền cache ban đầu, hết hạn, kết quả âm, cache tắt và giá trị sai schema.

**Nhánh biên đã bao phủ:** Mã 102 không tồn tại nhưng được cache âm; cache tắt không chặn đọc nhãn; dữ liệu sai schema được thay thế. Với `deadline <= clock.now`, khóa được xem là hết hạn ngay tại deadline, không phải đợi thêm một giây. Mock không bao phủ nguyên tử phân tán hoặc khả năng phục hồi máy chủ.


## Nối cổng cache với client Redis của ứng dụng

Ứng dụng thật có thể dùng gói `redis` của dự án redis-py. Quản lý nó trong manifest và lockfile cùng các phụ thuộc khác, chọn phiên bản tương thích với Python, framework và máy chủ của dự án. Không dựa vào một phiên bản ngầm có sẵn trên máy phát triển.

Adapter đồng bộ sau nhận một client từ nơi khởi tạo ứng dụng. Đoạn mã không tạo client và không chỉ định nơi kết nối; không dùng nó trong phần thực hành bộ nhớ ở trên. Client được cung cấp phải được cấu hình trả chuỗi UTF-8, chẳng hạn qua `decode_responses=True` khi tích hợp thực tế.

```python
# Minh họa adapter; cần phụ thuộc redis-py của dự án.
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError


class RedisPyStringCache:
    def __init__(self, configured_client):
        self.client = configured_client

    def get(self, key: str) -> str | None:
        try:
            return self.client.get(key)
        except (RedisConnectionError, RedisTimeoutError) as exc:
            raise CacheUnavailable("Không đọc được cache") from exc

    def set(
        self, key: str, value: str, *, ex: int, nx: bool = False
    ) -> bool:
        try:
            return bool(self.client.set(key, value, ex=ex, nx=nx))
        except (RedisConnectionError, RedisTimeoutError) as exc:
            raise CacheUnavailable("Không ghi được cache") from exc

    def delete(self, key: str) -> int:
        try:
            return self.client.delete(key)
        except (RedisConnectionError, RedisTimeoutError) as exc:
            raise CacheUnavailable("Không xóa được cache") from exc
```

Adapter chỉ chuyển hai loại lỗi kết nối/thời hạn sang lỗi miền cache. Lỗi cú pháp lệnh, quyền truy cập, kiểu dữ liệu hoặc cấu hình phải được nhận diện và xử lý riêng, không bị biến hết thành “Redis hơi chậm”. Việc giới hạn kích thước tài liệu vẫn thuộc lớp nghiệp vụ; giới hạn của `MemoryRedis` không tự xuất hiện trong adapter thật.

Redis-py dùng connection pool; nên tái sử dụng client thay vì tạo kết nối theo từng request. Đặt giới hạn pool và timeout rõ ràng theo ngân sách độ trễ của ứng dụng. Xem [kết nối redis-py](https://redis.io/docs/latest/develop/clients/redis-py/connect/) và [hướng dẫn vận hành client](https://redis.io/docs/latest/develop/clients/redis-py/produsage/).

### Vòng đời trong CLI, WSGI, ASGI và worker

- **CLI:** tạo tài nguyên khi bắt đầu lệnh cần chúng; đóng khi lệnh kết thúc, kể cả khi lỗi. Một lệnh xuất dữ liệu dài không nên mở một client mới cho từng dòng.
- **WSGI:** dùng client đồng bộ trong mỗi tiến trình worker. Với mô hình tạo worker bằng fork, tránh kế thừa kết nối đang dùng; khởi tạo tài nguyên theo lifecycle của worker/framework.
- **ASGI:** dùng client bất đồng bộ trong luồng I/O bất đồng bộ. Không gọi client đồng bộ trực tiếp trên event loop rồi cho rằng thêm `async def` sẽ loại bỏ chặn.
- **Worker nền:** quản lý pool theo tiến trình và mô hình đồng thời của worker. Không chia sẻ tùy tiện đối tượng kết nối qua ranh giới tiến trình hoặc event loop.

Với redis-py bất đồng bộ, tài liệu hướng dẫn tạo client ở startup, chia sẻ trong vòng đời ứng dụng và đóng rõ ràng bằng `aclose()` ở shutdown. Nếu pool được tạo riêng rồi chia sẻ, nơi sở hữu pool chịu trách nhiệm đóng pool theo API của phiên bản được chọn. Xem [vòng đời client bất đồng bộ](https://redis.io/docs/latest/develop/clients/redis-py/async/).

Ví dụ một kế hoạch cấu hình chỉ chứa chính sách, không có địa chỉ hay bí mật:

| Thuộc tính | Giá trị minh họa | Cần cân nhắc |
|---|---|---|
| Timeout kết nối | 0,2 giây | Không để cache chờ lâu hơn ngân sách request |
| Timeout một thao tác | 0,2 giây | Tính thêm số lần thử và thời gian chờ pool |
| Số kết nối tối đa | 8 mỗi tiến trình | 4 tiến trình có thể cần đến 32 kết nối |
| Mã hóa | UTF-8, giải mã chuỗi | Đồng nhất với hợp đồng của adapter |
| Thử lại cache đọc | Có giới hạn trong deadline | Không thử lại vô hạn khi nguồn đã chịu tải |
| Thử lại thao tác ghi trạng thái | Theo tính lặp an toàn | Timeout không chứng minh lệnh chưa được thực hiện |

Các số trên không phải cấu hình tối ưu chung. Khi đóng gói và phát hành, tách cấu hình triển khai khỏi mã nguồn, xác thực cấu hình lúc khởi động và kiểm thử chính sách lỗi với phiên bản phụ thuộc đã khóa.

## Cập nhật nguồn, vô hiệu hóa và chống dồn tải

### Thứ tự ghi cơ bản

Với bản mô tả sản phẩm có thể chấp nhận nhất quán cuối cùng, một cách khởi đầu là:

1. Kiểm tra dữ liệu và quyền sửa ở lớp nghiệp vụ.
2. Cập nhật cơ sở dữ liệu trong giao dịch.
3. Sau khi commit thành công, xóa đúng khóa cache của sản phẩm.
4. Lần đọc sau tự điền lại cache từ nguồn.

Nếu xóa trước khi commit, một lần đọc khác có thể điền lại bản cũ khi giao dịch chưa hoàn tất. Nếu commit thất bại, không được quảng bá dữ liệu chưa commit vào cache.

Ngay cả thứ tự commit rồi xóa cũng không loại bỏ mọi cuộc đua:

```text
A đọc nguồn phiên bản 1, chưa kịp điền cache
B commit phiên bản 2, xóa cache
A điền phiên bản 1 vào cache
```

Đây là phân tích tính đúng đắn, không phải bảo đảm của Redis hay một hướng dẫn gây lỗi hệ thống. Thiết kế phải chọn mức độ cũ chấp nhận được. Có thể dùng TTL ngắn cho dữ liệu hiển thị; với yêu cầu cao hơn, dùng cơ chế ghi cache kiểm tra phiên bản một cách nguyên tử hoặc đọc nguồn tại điểm quyết định nghiệp vụ.

Nếu cần khôi phục việc vô hiệu hóa sau lỗi, một mẫu kiến trúc là lưu sự kiện vô hiệu hóa cùng giao dịch cơ sở dữ liệu rồi để worker xử lý lại có tính lặp an toàn. Không kỳ vọng một transaction Redis bao trùm luôn transaction cơ sở dữ liệu quan hệ.

### Khi nhiều request cùng trượt cache

Một khóa nóng hết hạn có thể khiến nhiều request cùng đọc nguồn. Các biện pháp có phạm vi khác nhau:

- **Single-flight trong tiến trình:** gộp các lần tải cùng khóa trong một worker, không gộp được toàn bộ nhiều tiến trình.
- **TTL có độ lệch nhỏ:** làm thời điểm hết hạn của nhiều khóa bớt trùng nhau; không giải quyết riêng một khóa quá nóng.
- **Lease làm mới:** hạn chế số worker chủ động làm mới trong một khoảng ngắn; cần xử lý worker chậm và lease hết hạn.
- **Phục vụ bản cũ có giới hạn:** chỉ áp dụng nếu nghiệp vụ cho phép, có thời điểm hết độ mới và thời điểm buộc ngừng phục vụ riêng.

Không dùng dữ liệu cũ cho quyết định phân quyền hoặc xác nhận dữ liệu nghiệp vụ cần chính xác tức thời. Khi Redis gặp sự cố diện rộng, bỏ qua cache có thể dồn tải sang cơ sở dữ liệu. Cần giới hạn đồng thời, backpressure và cơ chế giảm chức năng; một nhánh `except` không tạo thêm năng lực cho nguồn.

## Dữ liệu tạm: hợp đồng mất dữ liệu và thời gian sống

Trạng thái “đang xử lý” của một job khác với kết quả cuối của job. Có thể giữ tiến độ ngắn hạn trong Redis và lưu kết quả hoặc trạng thái kết thúc vào cơ sở dữ liệu. Nếu khóa tiến độ biến mất, API nên trả “không còn thông tin tiến độ tạm thời”, không tự suy ra job đã hoàn thành hoặc chưa từng tồn tại.

Cần quyết định trước:

- Thời hạn tính từ lúc tạo hay tính lại sau mỗi cập nhật?
- Job dài có được gia hạn không, và giới hạn tổng thời gian giữ là bao lâu?
- Ai được sửa trạng thái, người dùng nào được đọc trạng thái đó?
- Sau khi job kết thúc, trạng thái tạm giữ thêm bao lâu?
- Nếu bộ nhớ đầy hoặc Redis khởi động lại, có thể dựng lại từ đâu?

Nếu sử dụng Hash cho tiến độ, cần bảo đảm việc tạo và gắn thời hạn không bị tách thành hai bước độc lập thiếu bảo vệ. Cũng cần tránh một cập nhật muộn đưa job đã kết thúc về “đang xử lý”. Có thể dùng revision và chuyển trạng thái hợp lệ, với cơ chế kiểm tra/cập nhật nguyên tử phù hợp.

Không lưu kết quả lớn hoặc toàn bộ file vào khóa tiến độ. Giữ bản mô tả nhỏ và một tham chiếu được kiểm soát đến kho lưu trữ thích hợp. Không ghi dữ liệu cá nhân vào log chỉ để theo dõi cache.

## Phối hợp giữa worker: nguyên tử không đồng nghĩa hoàn tất đúng một lần

### Bộ đếm và cửa sổ có hạn

Nếu hai worker cùng `GET`, tự cộng trong Python rồi `SET`, một lần tăng có thể bị ghi đè. Redis cung cấp `INCR` để tăng số nguyên ở phía máy chủ. Nhưng việc tăng và gắn thời hạn vẫn cần được thiết kế thành một đơn vị phù hợp với cửa sổ thời gian mong muốn. Xem [ngữ nghĩa INCR](https://redis.io/docs/latest/commands/incr/).

Với bộ đếm minh họa giới hạn 3 yêu cầu mỗi cửa sổ 10 giây, hợp đồng có thể là:

```text
khóa: lab:catalog:test:v1:window:demo-client:0
cửa sổ: [0, 10)
đếm sau 4 yêu cầu tuần tự: 1, 2, 3, 4
quyết định tương ứng: cho phép, cho phép, cho phép, từ chối
khóa hết hạn sau khi cửa sổ không còn cần thiết
```

Đây là bốn sự kiện giả lập, không phải hướng dẫn tạo lưu lượng. Nếu gia hạn TTL sau mỗi lần tăng, cửa sổ có thể bị kéo dài liên tục. Nếu chỉ tăng rồi ứng dụng dừng trước khi gắn TTL, khóa có thể thiếu thời hạn. Chọn transaction, script ngắn đã được rà soát hoặc một thư viện phù hợp để biểu diễn đúng hợp đồng. Với fixed window, cũng phải chấp nhận hiện tượng dồn yêu cầu ở ranh giới hai cửa sổ hoặc chọn thuật toán khác.

Phân biệt các công cụ:

- Pipeline giúp giảm số vòng trao đổi mạng; không tự bảo đảm một phép đọc-sửa-ghi có điều kiện.
- `MULTI`/`EXEC` nhóm các lệnh để thực hiện không bị lệnh khác xen giữa.
- `WATCH` hỗ trợ kiểm tra lạc quan khi giá trị có thể đổi trước khi thực hiện.
- Lỗi khi thực hiện một lệnh không có nghĩa các thay đổi trước đó tự được rollback như trong một giao dịch SQL.

Cần kiểm tra từng kết quả, giới hạn số lần thử lại và không coi transaction Redis là transaction liên hệ thống. Xem [transaction trong Redis](https://redis.io/docs/latest/develop/using-commands/transactions/).

### Lease làm mới cache

Lease là quyền thực hiện một công việc trong thời gian hữu hạn, không phải lời hứa một worker sở hữu tài nguyên mãi mãi. Trong mô hình đơn giản, `SET` với `NX` và TTL dùng để thử nhận quyền, kèm một token riêng cho lượt sở hữu. Khi trả quyền phải so sánh token rồi xóa nguyên tử, không tách thành `GET` rồi `DEL`. Xem [mẫu khóa phân tán của Redis](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/).

Giả sử một lượt lease chỉ kéo dài 5 giây. Nếu worker bị tạm dừng lâu hơn, worker khác có thể đã bắt đầu làm mới. Worker cũ không được xóa lease mới hoặc cho rằng mình còn quyền ghi kết quả. Với tài nguyên quan trọng, cần cơ chế từ chối lượt sở hữu cũ ở nơi ghi, chẳng hạn fencing token được đích kiểm tra. Không dùng riêng lease Redis để bảo vệ bất biến như không tạo trùng đơn hàng; bất biến đó cần ràng buộc bền vững ở nguồn sự thật.

Với cache sản phẩm, thường có thể chọn mục tiêu khiêm tốn hơn: lease giảm làm mới trùng, nhưng hai worker cùng tính lại vẫn không làm sai dữ liệu nguồn. Khi xử lý một yêu cầu nghiệp vụ không được lặp hiệu ứng, đặt idempotency key và kết quả trong cơ chế bền vững phù hợp; một dấu “đã thấy” ngắn hạn trong Redis không tự đem lại xử lý đúng một lần.

### Khi phản hồi bị mất

Timeout có thể xảy ra sau khi Redis đã áp dụng một lệnh. Thử lại `INCR` có thể tăng hai lần. Thử lại nhận lease với cùng token có thể thấy khóa đã tồn tại mà chưa biết lần trước đã thành công hay chưa. Vì thế chính sách retry phải dựa trên ngữ nghĩa thao tác, không chỉ dựa trên loại exception.

Với đọc cache, thường có thể quay về nguồn trong ngân sách cho phép. Với cập nhật trạng thái hoặc phối hợp, cần quy trình đối chiếu và tính lặp an toàn rõ ràng. Không tăng số lần thử vô hạn để che một quyết định còn thiếu.

## Cấu hình phòng vệ và quan sát trước khi phát hành

Redis không nên được công khai trực tiếp cho trình duyệt hoặc Internet. Chỉ các thành phần ứng dụng được phép mới truy cập nó. Phân tách mạng, giới hạn quyền bằng ACL và dùng mã hóa đường truyền khi cần qua mạng; không tắt xác minh chứng thư để bỏ qua lỗi cấu hình. Thông tin xác thực lấy từ cơ chế quản lý bí mật của môi trường, không đưa vào mã, khóa cache hoặc log. Xem [mô hình bảo mật Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).

Bài học không cung cấp cấu hình mở cổng, tài khoản hay lệnh thao tác trên dịch vụ thật. Các quyết định triển khai cần được rà soát trong phạm vi môi trường được quản lý.

Những thuộc tính vận hành cần xác định riêng:

| Thuộc tính | Cache tái tạo được | Trạng thái phối hợp |
|---|---|---|
| Giới hạn bộ nhớ | Chọn theo kích thước và số khóa | Tính cả các khóa không được mất sớm |
| Khi đầy bộ nhớ | Có thể chấp nhận loại bỏ dữ liệu | Loại bỏ lease/bộ đếm có thể đổi hành vi |
| Mất dữ liệu khi khởi động lại | Có kế hoạch làm ấm và bảo vệ nguồn | Xác định cách phục hồi quyền và trạng thái |
| Redis không dùng được | Bỏ cache có kiểm soát | Quyết định dừng, từ chối hay giảm chức năng |
| Chính sách độ bền | Dựa trên chi phí tái tạo | Dựa trên hậu quả mất thông tin |

TTL và eviction là hai khái niệm khác nhau: thời hạn nói khi nào dữ liệu hết giá trị theo chính sách; eviction có thể loại dữ liệu sớm do áp lực bộ nhớ. Không trộn cache có thể bị loại bỏ tùy ý với trạng thái yêu cầu giữ nguyên bằng cách chỉ đổi prefix. Khi yêu cầu tài nguyên và độ bền mâu thuẫn, cân nhắc tách tài nguyên triển khai.

Theo dõi ít nhất:

- Tỷ lệ hit/miss theo nhóm dữ liệu; tách lỗi cache khỏi miss bình thường.
- Độ trễ thao tác cache, thời gian chờ pool, timeout và số kết nối.
- Số khóa, bộ nhớ, số lần loại bỏ dữ liệu và lỗi ghi do thiếu tài nguyên.
- Số lần tải nguồn, tải nguồn đồng thời và độ trễ nguồn khi cache suy giảm.
- Lỗi schema, thất bại vô hiệu hóa, lần không nhận được lease và công việc làm mới trùng.

Không lấy định danh từng sản phẩm/người dùng làm nhãn metric không giới hạn. Không ghi toàn bộ payload hoặc thông tin xác thực vào log. Một tỷ lệ hit cao không chứng minh dữ liệu đang đúng; cần cả quan sát phiên bản và luồng cập nhật.

Khi kiểm thử tích hợp trong dự án, dùng một môi trường kiểm thử cô lập được cấp phép và namespace riêng; mock vẫn chỉ xác nhận logic ứng dụng. Những hợp đồng cần được xác minh thêm gồm kiểu trả về thực tế, TTL, lỗi timeout, quyền ACL, cạn pool và hành vi nguyên tử của cơ chế phối hợp được chọn. Bài học này không triển khai hoặc chạy các kiểm thử trên dịch vụ thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Coi `GET` trả `None` là sản phẩm không tồn tại | Khóa có thể vừa hết TTL hoặc bị eviction; trả “không tìm thấy” là sai nghiệp vụ | Sai: trả `None` ngay khi miss. Đúng: đọc nguồn, chỉ cache âm sau khi nguồn xác nhận không có sản phẩm. |
| Ghi giá trị rồi mới gắn TTL bằng yêu cầu khác | Dừng giữa hai bước có thể để lại khóa không hết hạn | Với String cache, ghi giá trị và `ex=ttl` trong cùng `set`, như `self.cache.set(key, raw, ex=30)`. |
| Giải mã JSON rồi tin mọi trường | JSON hợp lệ vẫn có thể sai schema, sai mã hoặc phiên bản cũ | Kiểm tra schema, `expected_id`, kiểu và giới hạn trường trong `decode_product`; sai thì đọc nguồn, không ghi payload vào log. |
| Bắt mọi exception rồi trả `None` | Lỗi cơ sở dữ liệu bị che thành kết quả âm, gây hiển thị sai | Chỉ bắt lỗi cache đã phân loại trong nhánh cache; để lỗi `load_product` tới lớp API, CLI hoặc worker. |
| Tạo client mỗi request hoặc gọi client sync trong ASGI event loop | Tăng chi phí kết nối hoặc chặn các tác vụ I/O khác | Tạo và tái sử dụng client theo lifecycle; chọn client async cho luồng async và đóng ở shutdown. |
| Coi lease 5 giây là bảo đảm không tạo trùng bản ghi | Worker cũ có thể tiếp tục sau khi lease hết hạn | Giữ ràng buộc duy nhất và idempotency bền vững ở cơ sở dữ liệu; lease chỉ giảm làm mới cache trùng. |

## Bài thực hành


Không cần mở dịch vụ hoặc tạo lưu lượng. Dùng mô hình bộ nhớ và suy luận từ dữ kiện dưới đây.

1. **Đọc TTL cơ bản:** Cache của sản phẩm 101 chứa revision 1, được ghi ở giây 31 với TTL 30 giây. Ngay sau đó nguồn đổi sang `Product(101, "Sổ phiên bản mới", 2)` nhưng chưa xóa cache. Lập bảng revision trả về và có/không đọc nguồn cho hai lần đọc ở giây 31 và giây 62. Giả sử không có request nào khác và đồng hồ không lùi.
2. **Biên kết quả âm:** Sản phẩm 102 được cache âm ở giây 31 với TTL 5 giây. Nguồn bổ sung sản phẩm 102 ở giây 32. Không có vô hiệu hóa hoặc lần đọc khác. Lập bảng kết quả và có/không đọc nguồn ở giây 33, đúng giây 36 và giây 37; sau lần đọc nguồn thành công, TTL kết quả có dữ liệu là 30 giây.
3. **Lỗi và giảm chức năng:** Cache ngừng hoạt động; nguồn danh mục còn đọc được, nhưng trạng thái tạm quyết định quyền thao tác chưa xác minh được ở đâu khác. Viết hai quy tắc xử lý độc lập cho hiển thị nhãn sản phẩm và cho phép thao tác bị hạn chế. Mỗi quy tắc phải nêu kết quả trả về và một biện pháp bảo vệ hoặc quan sát; giải thích vì sao không dùng chung một nhánh xử lý lỗi.
4. **Thiết kế tổng hợp:** Hai lượt xử lý cùng mã yêu cầu nghiệp vụ có thể đến sau nhau 6 giây; lease Redis chỉ tồn tại 5 giây và worker đầu có thể bị chậm. Đề xuất thiết kế bằng 3–4 bước để cơ sở dữ liệu chỉ tạo một bản ghi cho mã yêu cầu đó. Nêu vai trò đúng của lease, vị trí ràng buộc duy nhất và cách xử lý lượt thử lại sau timeout.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Ở giây 31 trả revision 1, không đọc nguồn. Deadline là giây 61, nên ở giây 62 phải đọc nguồn và trả revision 2. Nếu cần thấy ngay revision 2, luồng cập nhật phải có cơ chế nhất quán thích hợp; chỉ tăng revision trong nguồn không tự sửa cache.
2. Ở giây 33 trả không tìm thấy, không đọc nguồn. Đúng giây 36, điều kiện `deadline <= now` xóa cache âm: đọc nguồn, trả sản phẩm 102 và điền cache dương đến giây 66. Ở giây 37 trả sản phẩm từ cache, không đọc nguồn. TTL âm ngắn là đánh đổi có chủ ý, không phải kết luận rằng dữ liệu âm luôn an toàn để cache.
3. Nhãn trả từ nguồn còn hoạt động; giới hạn đồng thời hoặc deadline và ghi metric lỗi cache để không dồn tải vô hạn. Thao tác bị hạn chế phải từ chối/tạm hoãn vì không còn nơi xác minh quyền, đồng thời ghi nhận lý do hạ tầng riêng với từ chối nghiệp vụ. Không biến lỗi hạ tầng thành quyền truy cập mặc định: hai loại dữ liệu có hậu quả khác nhau khi thiếu.
4. (a) Kiểm tra mã yêu cầu và dữ liệu nghiệp vụ. (b) Trong một giao dịch, ghi mã idempotency có ràng buộc duy nhất cùng bản ghi/kết quả tương ứng; nếu mã đã có thì đối chiếu nội dung yêu cầu và dùng kết quả đã lưu. (c) Sau commit, trả kết quả bền vững; lease nếu có chỉ giảm công việc trùng. (d) Khi timeout, thử lại bằng cùng mã để tra hoặc hoàn tất giao dịch theo cùng hợp đồng, không tạo mã mới. Ràng buộc ở nguồn sự thật vẫn chặn trùng dù worker đầu tiếp tục sau giây thứ 6; timeout không chứng minh lần ghi trước thất bại.

</details>

## Câu hỏi tự kiểm tra

1. `schema` trong JSON và `revision` của sản phẩm khác nhau ở trách nhiệm nào?
2. Tại sao TTL 30 giây không bảo đảm mọi câu trả lời luôn cũ dưới 30 giây trong mọi lịch chạy?
3. TTL và eviction khác nhau thế nào khi một khóa biến mất sớm hơn dự kiến?
4. Pipeline, transaction Redis và transaction cơ sở dữ liệu có thể thay thế nhau không?
5. Tại sao không được thử lại `INCR` vô điều kiện sau timeout, dù đây là một lệnh nguyên tử?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `schema` quy định cách đọc biểu diễn cache, còn `revision` biểu đạt phiên bản dữ liệu nghiệp vụ. Tài liệu có schema đọc được vẫn có thể chứa revision cũ; đổi schema không tự sắp thứ tự các lần cập nhật.
2. Worker có thể đọc nguồn cũ, bị dừng, rồi điền bản cũ vào cache muộn hơn lúc nguồn đã đổi. TTL chỉ bắt đầu từ lần ghi đó; cam kết độ mới mạnh hơn cần kiểm soát phiên bản hoặc đọc nguồn tại điểm quyết định.
3. TTL là thời hạn theo chính sách dữ liệu; eviction là việc loại khóa do chính sách tài nguyên, có thể xảy ra trước thời hạn. Vì vậy ứng dụng luôn phải xử lý miss, và trạng thái phối hợp cần đánh giá hậu quả mất sớm riêng.
4. Không. Pipeline giảm vòng trao đổi; `MULTI`/`EXEC` tránh lệnh khác xen giữa nhóm lệnh Redis nhưng không cung cấp rollback kiểu SQL. Transaction cơ sở dữ liệu bảo vệ thay đổi trong chính kho đó, không tự bao trùm Redis; luồng liên hệ thống cần thiết kế nhất quán riêng.
5. Nguyên tử chỉ bảo vệ việc thực hiện lệnh, không bảo đảm phản hồi tới client. Redis có thể đã tăng trước khi timeout, nên thử lại có thể tăng lần nữa; cần cơ chế đối chiếu hoặc tính lặp an toàn phù hợp thay vì retry mù.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi nhóm dữ liệu ghi rõ nguồn sự thật và hậu quả khi khóa biến mất.
- [ ] Khóa có phạm vi môi trường, phiên bản biểu diễn và mọi chiều làm đổi kết quả; không chứa thông tin riêng tư.
- [ ] Mọi đường ghi String cache gắn TTL cùng thao tác; TTL dương và âm có lý do lựa chọn.
- [ ] Bộ giải mã kiểm tra schema, định danh mong đợi, kiểu dữ liệu và kích thước; có nhánh sai schema.
- [ ] Phân biệt hit, miss, kết quả âm và lỗi cache; lỗi nguồn không bị đổi thành không tìm thấy.
- [ ] Vòng đời client/pool có nơi tạo và đóng rõ ràng; không dùng I/O đồng bộ trên event loop ASGI.
- [ ] Luồng cập nhật chỉ vô hiệu hóa sau commit; mức dữ liệu cũ và cách phục hồi lỗi vô hiệu hóa được nêu rõ.
- [ ] Phối hợp worker có giới hạn lease và xử lý retry; bất biến nghiệp vụ có ràng buộc bền vững tại nguồn.
- [ ] Có giới hạn tải nguồn khi bỏ cache và metric lỗi riêng; không ghi payload hay bí mật vào log.
- [ ] Mock, đồng hồ và fixture hữu hạn đủ để đối chiếu hit, hết hạn, cache âm, cache tắt và dữ liệu sai; không suy rộng thành bằng chứng về Redis thật.

## Ghi nhớ

Một tích hợp Redis tốt giữ được ranh giới rõ ràng: dữ liệu nào là bản sao, dữ liệu nào có quyền quyết định, thao tác nào cần nguyên tử và ứng dụng phản ứng ra sao khi trạng thái tạm không còn. Khi các ranh giới đó đã rõ, việc chọn client, quản lý pool, viết kiểm thử và phát hành ứng dụng Python trở thành những bước có hợp đồng cụ thể để kiểm chứng.

## Tài liệu tham khảo

- [Redis — SET](https://redis.io/docs/latest/commands/set/): Tra cách ghi String kèm `EX`/`PX`, điều kiện `NX` và quy tắc giữ hoặc thay thời hạn.
- [Redis — Connect to the server with redis-py](https://redis.io/docs/latest/develop/clients/redis-py/connect/): Tra hợp đồng phản hồi bytes/chuỗi và tùy chọn `decode_responses` cho adapter Python.
- [Redis — Asynchronous operations with redis-py](https://redis.io/docs/latest/develop/clients/redis-py/async/): Tra cách dùng client bất đồng bộ, quyền sở hữu pool và dọn tài nguyên bằng `aclose()`.
- [Redis — Distributed Locks with Redis](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/): Tra token chủ sở hữu, thời hạn lease và yêu cầu kiểm tra quyền sở hữu khi giải phóng; dùng để đánh giá giới hạn phối hợp, không coi lease là giao dịch nghiệp vụ.
