# Cache-aside, làm mới và vô hiệu hóa khi dữ liệu thay đổi

> **Trọng tâm bài học:** Thiết kế đường đọc cache-aside và phối hợp làm mới, vô hiệu hóa sau khi dữ liệu nguồn thay đổi. **Nguyên tắc cốt lõi:** Nguồn chính giữ thẩm quyền nghiệp vụ; cache chỉ là bản sao hữu hạn, và commit rồi vô hiệu hóa vẫn cần một hợp đồng độ cũ cùng cơ chế phục hồi rõ ràng.

## Mục tiêu học tập

- Phân biệt cache hit, cache miss và negative-cache hit bằng cờ kết quả riêng.
- Thiết kế khóa, TTL và giới hạn dung lượng cho bản chụp dữ liệu hiển thị.
- Kiểm chứng đường đọc, cập nhật, tạo mới và xóa trong fixture tuần tự dùng đồng hồ giả.
- Phân tích giới hạn của vô hiệu hóa sau commit khi có nhiều tiến trình hoặc lần nạp đang dở.
- Lựa chọn chính sách làm mới và phục hồi vô hiệu hóa phù hợp với yêu cầu độ cũ.

Trong ứng dụng Python, cache có thể giảm số lần truy vấn cơ sở dữ liệu và giảm độ trễ của API. Đổi lại, một dữ liệu nghiệp vụ xuất hiện ở hai nơi: nguồn dữ liệu chính và bản sao dùng để đọc nhanh. Bài toán khó không phải là lưu một giá trị vào bộ nhớ, mà là quyết định bản sao nào còn được phép sử dụng sau khi dữ liệu chính thay đổi.

Bài học này tập trung vào mẫu **cache-aside**, thứ tự cập nhật và vô hiệu hóa, thời hạn sống, các cách làm mới và những giới hạn nhất quán khi ứng dụng có nhiều tiến trình hoặc tác vụ nền. Ví dụ chỉ dùng dữ liệu sản phẩm tổng hợp, bộ nhớ hữu hạn và đồng hồ giả trong một tiến trình Python; không cần dịch vụ cache, mạng hay cơ sở dữ liệu đang chạy.

## 1. Hợp đồng trước khi thêm cache

Giả sử một dịch vụ Python cung cấp thông tin sản phẩm qua CLI và API. Cơ sở dữ liệu là **nguồn sự thật**; cache chỉ là bản sao có thể xóa bỏ và dựng lại. Nếu mất toàn bộ cache, dữ liệu nghiệp vụ vẫn phải còn nguyên.

Trước khi chọn thư viện, cần trả lời những câu hỏi sau:

| Câu hỏi | Ví dụ quyết định |
|---|---|
| Đang cache cái gì? | Một bản chụp thông tin hiển thị sản phẩm, không phải kết quả kiểm tra quyền mua |
| Chấp nhận cũ bao lâu? | Tên hiển thị có thể trễ ngắn; giá được xác nhận lại khi tạo đơn |
| Ai có thể thay đổi dữ liệu? | API quản trị, CLI nhập dữ liệu, tác vụ nền và luồng đồng bộ |
| Phạm vi dùng chung? | Cache nội bộ từng tiến trình hay dịch vụ cache chung cho các worker |
| Cache hỏng thì sao? | Cho phép đọc nguồn chính trong ngân sách tải, ghi nhận lỗi cache |
| Có bắt buộc thấy ngay dữ liệu vừa ghi không? | Trả bản ghi đã commit trong phản hồi cập nhật, thay vì đọc lại qua cache |

Không cache quyết định cần độ chính xác tức thì chỉ vì dữ liệu nền của nó đã được cache. Ví dụ, thông tin tồn kho để hiển thị có thể là một gợi ý, nhưng phép trừ kho khi đặt hàng phải được kiểm soát bằng giao dịch hoặc cơ chế đồng thời của nguồn dữ liệu chính.

**Một hợp đồng thực dụng:** API đọc thông tin hiển thị được phép nhất quán cuối cùng trong khoảng đã thống nhất; API ghi trả dữ liệu đã lưu thành công; thao tác quyết định tiền, quyền hoặc số lượng phải kiểm tra tại nguồn có thẩm quyền. TTL, sự kiện vô hiệu hóa và đường đọc bỏ qua cache cùng phục vụ hợp đồng đó.

## 2. Cache-aside hoạt động như thế nào?

Với cache-aside, mã ứng dụng tự điều phối cache và nguồn chính. Cơ sở dữ liệu không tự biết rằng một giá trị đang được cache.

### 2.1. Đường đọc

```mermaid
flowchart TD
    A["Yêu cầu đọc sản phẩm"] --> B["Tra cache theo khóa"]
    B --> C{"Có mục còn hạn?"}
    C -->|Có| D["Trả bản chụp hoặc kết quả vắng mặt"]
    C -->|Không| E["Đọc nguồn chính"]
    E --> F{"Đọc thành công?"}
    F -->|Có| G["Lưu dữ liệu hoặc kết quả vắng mặt với TTL tương ứng"]
    G --> D
    F -->|Không| H["Trả lỗi có kiểm soát, không lưu thành vắng mặt"]
```

Có hai kết quả cần phân biệt:

- **Cache hit:** tìm thấy một mục còn hạn; mục đó có thể là dữ liệu hoặc một kết quả “không tồn tại” đã được cache có chủ đích.
- **Cache miss:** không có mục hợp lệ, nên phải đọc nguồn chính.

`None` vừa dùng cho “không có trong cache”, vừa dùng cho “cơ sở dữ liệu không có bản ghi” sẽ làm hai trường hợp lẫn nhau. Giao diện cache nên trả cờ `found`, dùng sentinel riêng, hoặc dùng một cấu trúc kết quả có kiểu rõ ràng.

### 2.2. Đường ghi phổ biến

```text
Kiểm tra dữ liệu và quyền
    |
    v
Giao dịch cập nhật nguồn chính
    |
    v
COMMIT thành công
    |
    v
Vô hiệu hóa các khóa bị ảnh hưởng
    |
    v
Trả dữ liệu đã commit
```

Nếu giao dịch thất bại, không phát đi thông báo “dữ liệu đã đổi”. Nếu giao dịch thành công nhưng xóa cache thất bại, bản ghi nghiệp vụ vẫn đã thay đổi. Đây là một tình huống phải xử lý riêng, không được mô tả như thể giao dịch đã rollback.

### 2.3. Phân biệt với các mẫu gần giống

| Mẫu | Ai điều phối đọc/ghi? | Điểm cần nhớ |
|---|---|---|
| Cache-aside | Ứng dụng tra cache, rồi đọc nguồn khi thiếu | Dễ áp dụng cho những truy vấn đọc nhiều; phải thiết kế vô hiệu hóa |
| Read-through | Một lớp cache/loader cung cấp cả việc tải từ nguồn | Mã gọi đơn giản hơn; vấn đề độ cũ vẫn tồn tại |
| Write-through | Đường ghi đi qua lớp chịu trách nhiệm cập nhật nguồn và cache | Chỉ an toàn theo bảo đảm thực tế của lớp đó; không tự có giao dịch phân tán |
| Write-behind | Nhận ghi vào lớp đệm rồi lưu nguồn chính sau | Có thêm rủi ro mất ghi, thứ tự ghi và khôi phục; không phải lựa chọn mặc định của bài này |

“Ghi cơ sở dữ liệu rồi tự đặt một giá trị vào cache” không tự tạo ra write-through có bảo đảm nguyên tử. Vẫn phải xét lỗi xảy ra ở giữa hai thao tác.

## 3. Chọn khóa, giá trị và thời hạn sống

### 3.1. Khóa phải mô tả đúng kết quả

Một khóa có thể có dạng:

```text
catalog:display:v2:tenant-demo:product:101:locale:vi
```

Các thành phần ở đây có mục đích khác nhau:

- `catalog:display`: miền nghiệp vụ và loại dữ liệu.
- `v2`: phiên bản cấu trúc/diễn giải dữ liệu, hữu ích khi phát hành ứng dụng mới.
- `tenant-demo`: phạm vi dữ liệu nếu ứng dụng có nhiều khách hàng tổ chức.
- `101`: định danh thực thể.
- `vi`: tham số làm thay đổi kết quả.

Nếu kết quả phụ thuộc bộ lọc, trang, ngôn ngữ, tiền tệ hoặc phạm vi truy cập, khóa phải phân biệt các kết quả đó hoặc chọn không cache ở lớp này. Không dùng một khóa dùng chung cho dữ liệu riêng theo người dùng. Không đưa token, mật khẩu hay thông tin nhạy cảm không cần thiết vào khóa hoặc log.

Khóa chứa phiên bản cấu trúc không thay thế việc vô hiệu hóa khi giá trị nghiệp vụ thay đổi. `v2` không tự đổi khi tên sản phẩm được sửa.

### 3.2. Cache bản chụp, không cache trạng thái làm việc

Nên cache dữ liệu đã tách khỏi phiên làm việc cơ sở dữ liệu: chuỗi, số, cấu trúc tuần tự hóa hoặc đối tượng bất biến đơn giản. Không giữ ORM session, kết nối, đối tượng gắn với transaction hay giá trị có lazy-loading trong cache dùng chung.

Cache nội bộ trả cùng một `dict` có thể khiến mã gọi sửa trực tiếp bản cache. Có thể tránh bằng bản chụp bất biến hoặc sao chép rõ ràng ở biên giao diện. Cache từ xa thường buộc tuần tự hóa, nhưng vẫn cần phiên bản schema và quy tắc chuyển đổi dữ liệu.

### 3.3. TTL là giới hạn lưu giữ, không phải chứng nhận mới nhất

TTL (*time to live*) trả lời: “mục này được giữ tối đa bao lâu kể từ lúc được đưa vào cache?”. Nó không trả lời: “nguồn đã thay đổi hay chưa?”.

- TTL dài tăng khả năng hit nhưng làm hậu quả của một lần bỏ sót vô hiệu hóa kéo dài hơn.
- TTL ngắn giảm thời gian lưu bản cũ nhưng tăng tải đọc nguồn và số lần nạp lại.
- TTL bằng nhau cho nhiều khóa được nạp đồng loạt có thể tạo một đợt hết hạn tập trung.
- **Jitter** là độ lệch ngẫu nhiên có biên quanh TTL, giúp phân tán việc hết hạn. Ví dụ thiết kế `60 giây ± 10%` phải thực sự giới hạn TTL trong khoảng `54–66 giây`; đây chỉ là số minh họa, không phải mặc định cho mọi dịch vụ.

Trong cache nội bộ, đo khoảng thời gian bằng đồng hồ đơn điệu như `time.monotonic()`. Không lấy chênh lệch đồng hồ lịch của nhiều máy để tính TTL cục bộ. Với cache chung, hiểu rõ TTL được dịch vụ đó áp dụng ở đâu và từ thời điểm nào.

TTL không cung cấp một giới hạn độ cũ tuyệt đối nếu nguồn đọc là replica chậm, một truy vấn cũ được ghi lại vào cache muộn, hoặc ứng dụng cho phép phục vụ quá hạn. Muốn cam kết độ cũ, phải tính cả độ trễ nguồn, truy vấn, sự kiện và chính sách làm mới.

### 3.4. Cache kết quả không tồn tại

**Negative cache** lưu có thời hạn kết quả “không có bản ghi”. Nó hữu ích khi cùng một định danh hợp lệ thường được hỏi nhưng chưa có dữ liệu.

Chọn TTL ngắn hơn dữ liệu thông thường và giới hạn số mục. Khi tạo hoặc khôi phục bản ghi, phải vô hiệu hóa cả mục “không tồn tại”. Không cache lỗi kết nối nguồn chính thành “không tồn tại”: lỗi hệ thống và kết quả nghiệp vụ vắng mặt là hai trạng thái khác nhau.

## 4. Ví dụ hoàn chỉnh: cache-aside hữu hạn trong một tiến trình Python

Ví dụ dưới đây minh họa đường đọc, TTL, negative cache, giới hạn dung lượng và vô hiệu hóa sau ghi. Chỉ có ba mã sản phẩm tổng hợp được phép dùng. Đây là mô hình tuần tự để đọc và kiểm thử bằng đồng hồ giả, **không phải cache an toàn đa luồng hoặc đa tiến trình**.

`Repository.save()` và `Repository.remove()` mô phỏng một phép ghi nguồn chính đã hoàn tất. Trong ứng dụng có cơ sở dữ liệu, vị trí tương ứng phải nằm sau commit thực sự, không chỉ sau một lệnh `UPDATE` hay `flush`.

**Đầu vào và sản phẩm:** Python 3.10 trở lên, chỉ dùng thư viện chuẩn; nguồn ban đầu có `101` giá `30000`, revision `1`, còn `102` và `103` vắng mặt. Hai khối Python trong mục này ghép theo thứ tự thành một chương trình hoàn chỉnh: khai báo adapter rồi gọi fixture hữu hạn. Kết quả mong đợi là sáu lần đọc nguồn, `101` đã xóa và `102` được tạo với revision `1`; các `assert` mô tả hợp đồng cần đạt, không cần chạy dịch vụ bên ngoài.

```python
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Product:
    product_id: int
    name: str
    price_vnd: int
    revision: int


class Repository:
    """Kho dữ liệu tổng hợp hữu hạn, chỉ dùng cho ví dụ offline."""

    ALLOWED_IDS = frozenset({101, 102, 103})

    def __init__(self) -> None:
        self._rows: dict[int, Product | None] = {
            101: Product(101, "Sổ mẫu A", 30000, 1),
            102: None,
            103: None,
        }
        self._revisions = {101: 1, 102: 0, 103: 0}
        self.read_count = 0

    def _validate_id(self, product_id: int) -> None:
        if product_id not in self.ALLOWED_IDS:
            raise ValueError("Mã ngoài phạm vi dữ liệu minh họa")

    def get(self, product_id: int) -> Product | None:
        self._validate_id(product_id)
        self.read_count += 1
        return self._rows[product_id]

    def save(self, product_id: int, name: str, price_vnd: int) -> Product:
        self._validate_id(product_id)
        if not name.strip() or price_vnd < 0:
            raise ValueError("Tên và giá không hợp lệ")
        revision = self._revisions[product_id] + 1
        product = Product(product_id, name, price_vnd, revision)
        self._rows[product_id] = product
        self._revisions[product_id] = revision
        return product

    def remove(self, product_id: int) -> None:
        self._validate_id(product_id)
        self._rows[product_id] = None
        self._revisions[product_id] += 1


@dataclass(frozen=True)
class CacheEntry:
    value: Product | None
    expires_at: float


class BoundedCache:
    """Cache LRU tuần tự; None có thể là một negative-cache hit."""

    def __init__(
        self, max_entries: int, clock: Callable[[], float]
    ) -> None:
        if not 1 <= max_entries <= 3:
            raise ValueError("Ví dụ chỉ cho phép từ 1 đến 3 mục cache")
        self._max_entries = max_entries
        self._clock = clock
        self._entries: OrderedDict[int, CacheEntry] = OrderedDict()

    def lookup(self, key: int) -> tuple[bool, Product | None]:
        entry = self._entries.get(key)
        if entry is None:
            return False, None
        if self._clock() >= entry.expires_at:
            del self._entries[key]
            return False, None
        self._entries.move_to_end(key)
        return True, entry.value

    def store(self, key: int, value: Product | None, ttl: float) -> None:
        if ttl <= 0:
            raise ValueError("TTL phải dương")
        self._entries[key] = CacheEntry(value, self._clock() + ttl)
        self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def invalidate(self, key: int) -> None:
        self._entries.pop(key, None)


class ProductService:
    def __init__(self, repo: Repository, cache: BoundedCache) -> None:
        self._repo = repo
        self._cache = cache

    def get_product(self, product_id: int) -> Product | None:
        found, value = self._cache.lookup(product_id)
        if found:
            return value
        value = self._repo.get(product_id)
        ttl = 60.0 if value is not None else 5.0
        self._cache.store(product_id, value, ttl)
        return value

    def save_product(
        self, product_id: int, name: str, price_vnd: int
    ) -> Product:
        saved = self._repo.save(product_id, name, price_vnd)
        # Với DB thật: chỉ đến đây sau COMMIT thành công.
        self._cache.invalidate(product_id)
        return saved

    def remove_product(self, product_id: int) -> None:
        self._repo.remove(product_id)
        self._cache.invalidate(product_id)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Không cho đồng hồ đi lùi")
        self.now += seconds
```

`LRU` (*least recently used*) loại mục ít được sử dụng gần đây nhất khi vượt dung lượng. Giới hạn này độc lập với TTL: một mục có thể bị đẩy ra trước khi hết hạn. Ví dụ xóa mục hết hạn khi truy cập chứ không chạy tiến trình dọn nền; vì có giới hạn ba mục nên bộ nhớ vẫn bị chặn trên.

Trường `revision` tăng khi ghi để người đọc hiểu khái niệm phiên bản nghiệp vụ. Mã cache trên **chưa dùng revision để giải quyết ghi đồng thời**. Thấy một trường phiên bản trong giá trị không có nghĩa là đã có kiểm tra phiên bản nguyên tử khi ghi cache.

### Kịch bản tự kiểm tra bằng dữ liệu tổng hợp

Đoạn sau là một fixture minh họa có số bước cố định. Không có `sleep`, vòng lặp gửi tải, kết nối mạng hay thời gian chờ thực.

```python
def example_sequential_contract() -> None:
    clock = FakeClock()
    repo = Repository()
    cache = BoundedCache(max_entries=3, clock=clock)
    service = ProductService(repo, cache)

    first = service.get_product(101)
    assert first is not None and first.price_vnd == 30000
    assert repo.read_count == 1
    assert service.get_product(101) == first
    assert repo.read_count == 1  # Hit: không đọc nguồn lần hai.

    saved = service.save_product(101, "Sổ mẫu A mới", 32000)
    assert saved.revision == 2
    assert service.get_product(101) == saved
    assert repo.read_count == 2  # Ghi đã vô hiệu hóa mục cũ.

    clock.advance(60.0)
    assert service.get_product(101) == saved
    assert repo.read_count == 3  # Đúng biên hết hạn cũng là miss.

    assert service.get_product(102) is None
    assert service.get_product(102) is None
    assert repo.read_count == 4  # Lần hai là negative-cache hit.

    created = service.save_product(102, "Bút mẫu B", 12000)
    assert service.get_product(102) == created
    assert repo.read_count == 5  # Tạo mới xóa kết quả vắng mặt.

    service.remove_product(101)
    assert service.get_product(101) is None
    assert repo.read_count == 6


if __name__ == "__main__":
    example_sequential_contract()
    print("PASS: 6 lần đọc nguồn; 101 vắng mặt; 102 revision 1.")
```

Fixture này xác minh một hợp đồng tuần tự, không chứng minh tính đúng khi có nhiều worker. Khi đưa vào dự án, mã cache nên nằm sau một giao diện riêng để có thể thay implementation, tiêm đồng hồ và giả lập lỗi mà không đổi logic nghiệp vụ.

### Phân tích thiết kế và nhánh biên

- `Product` bất biến giúp người gọi không sửa nhầm bản chụp đang được dùng chung; cache không giữ session hay kết nối nguồn.
- Cặp `(found, value)` phân biệt miss với negative hit. TTL `5 giây` cho kết quả vắng mặt ngắn hơn TTL dữ liệu `60 giây`, và tạo mới vẫn chủ động xóa mục vắng mặt.
- Đồng hồ được tiêm vào để đọc được chính xác biên hết hạn; LRU giới hạn bộ nhớ độc lập với thời gian, nên không cần một tác vụ dọn nền trong fixture ba mã này.
- **Biên và ngoại lệ:** tại đúng `expires_at`, phép `>=` buộc đọc lại nguồn, không gia hạn vì vừa hit. Với mã ngoài tập cho phép, repository ném `ValueError` trước khi tăng bộ đếm hoặc lưu cache; lỗi đầu vào không được biến thành negative hit. Cache này không mô phỏng timeout, outbox hay giao dịch phân tán.

## 5. Vì sao thường ghi nguồn trước, vô hiệu hóa sau?

### 5.1. Xóa trước khi ghi có cửa sổ nạp lại giá trị cũ

Nếu ứng dụng xóa cache rồi mới commit cập nhật, một yêu cầu đọc hợp lệ ở giữa có thể thấy cache trống, đọc dữ liệu cũ còn tồn tại trong cơ sở dữ liệu và lưu bản cũ trở lại. Sau commit, mục cache đó có thể tiếp tục được dùng.

Vì vậy, thứ tự nền tảng là **commit trước, vô hiệu hóa sau**. Đây là cải thiện cần thiết, không phải lời hứa rằng mọi tương tranh đã được giải quyết.

### 5.2. Tại sao không luôn cập nhật cache bằng giá trị mới?

Ghi trực tiếp giá trị mới vào cache sau commit có thể giúp đường đọc kế tiếp không miss, nhưng làm nặng trách nhiệm của đường ghi:

- Phải tái tạo đúng mọi biểu diễn đang cache, không chỉ bản ghi gốc.
- Hai writer có thể commit theo một thứ tự nhưng hoàn tất cập nhật cache theo thứ tự khác.
- Các khóa danh sách, tổng hợp và trang kết quả cũng có thể bị ảnh hưởng.
- Cache có thể lỗi sau khi cơ sở dữ liệu đã ghi thành công.

Vô hiệu hóa thường đơn giản hơn: giá trị cũ không được coi là còn hợp lệ, và lần đọc tiếp theo dựng lại từ nguồn. Có thể nạp trước (*prewarm*) sau đó, nhưng đây phải là bước tối ưu riêng, không làm thay đổi định nghĩa thành công của thao tác ghi.

### 5.3. Sau commit vẫn có thể gặp một lần nạp cũ đang dở

Một yêu cầu đọc có thể đã bắt đầu đọc bản cũ trước khi writer commit. Nếu kết quả đó chỉ được đặt vào cache sau lần vô hiệu hóa, cache lại chứa bản cũ. Đây là vấn đề thứ tự giữa **đọc nguồn**, **commit**, **vô hiệu hóa** và **điền cache**, không chỉ là thứ tự hai dòng trong hàm ghi.

Chọn cách xử lý theo yêu cầu nhất quán:

| Yêu cầu | Hướng xử lý |
|---|---|
| Chấp nhận cũ ngắn với rủi ro đã định lượng | TTL hữu hạn, vô hiệu hóa sau commit, đo độ trễ và tỷ lệ phục vụ cũ |
| Cần ngăn kết quả cũ ghi đè bản đã biết mới hơn | Phiên bản và cơ chế kiểm tra/ghi cache nguyên tử cùng miền điều phối |
| Thao tác phải đọc trạng thái hiện tại để quyết định | Bỏ qua cache cho phép đọc quyết định, dùng bảo đảm của nguồn chính |
| Cần thứ tự nghiêm ngặt theo thực thể | Thiết kế phối hợp reader/writer, giao dịch hoặc mô hình đọc có hợp đồng rõ ràng |

Không nên dùng một khoảng `sleep` rồi xóa lần hai như bằng chứng nhất quán. Việc xóa bổ sung có thể giảm xác suất trong một điều kiện tải cụ thể, nhưng thời lượng truy vấn và trễ hàng đợi không có một hằng số luôn đúng.

## 6. Phiên bản, thế hệ khóa và dữ liệu đã xóa

Phiên bản giúp trả lời “bản này có cũ hơn bản đã biết không?”. Nó chỉ có tác dụng khi việc kiểm tra và thay đổi trạng thái được phối hợp đúng.

### 6.1. Phiên bản trên bản ghi

Có thể dùng số revision tăng đơn điệu do nguồn dữ liệu quản lý. Khi cache đã biết revision `12`, không chấp nhận một bản dữ liệu revision `11` thay nó.

Tuy nhiên, quy tắc “chỉ so với revision trong mục cache hiện có” chưa đủ. Sau khi xóa mục, cache có thể không còn biết revision mới nhất; một truy vấn cũ vẫn có thể điền lại. Cần lưu một **mốc phiên bản đã biết** độc lập hoặc cơ chế rào chắn tương đương nếu thiết kế cần chống việc điền lại đó.

Đọc mốc, so sánh và ghi giá trị phải là một thao tác có bảo đảm nguyên tử phù hợp; hai lời gọi rời rạc “kiểm tra rồi ghi” vẫn có khoảng chen ngang. Một khóa `threading.Lock` trong Python chỉ có tác dụng với các luồng cùng chia sẻ khóa đó, không phải tất cả worker của dịch vụ.

### 6.2. Thế hệ namespace

Với truy vấn danh sách, có thể dùng khóa chứa thế hệ:

```text
catalog:list:tenant-demo:g7:category:stationery:page:1
```

Sau thay đổi có liên quan, tăng thế hệ của nhóm. Yêu cầu mới đọc thế hệ mới và không tra lại namespace cũ. Các mục cũ tự hết hạn hoặc bị thu hồi theo giới hạn bộ nhớ.

Đổi thế hệ giảm nhu cầu liệt kê hàng loạt khóa nhưng vẫn có chi phí: quản lý mốc thế hệ đáng tin cậy, TTL cho namespace cũ, số nhóm bị tác động và đường đọc mốc. Nếu một yêu cầu đang dở vẫn dùng thế hệ cũ, phải xác định hợp đồng của chính yêu cầu đó. Namespace có phiên bản không tự mang lại tính tuyến tính cho toàn bộ hệ thống.

### 6.3. Xóa cũng là một thay đổi có phiên bản

Nếu sản phẩm bị xóa, sự kiện chỉ chứa “không tìm thấy” có thể không đủ để phân biệt trạng thái mới với một bản cũ đang đến muộn. Trong thiết kế có yêu cầu phiên bản, cần biểu diễn việc xóa bằng revision hoặc dấu xóa (*tombstone*) phù hợp.

Mốc hoặc dấu xóa không nên sống vô hạn mà không có kế hoạch dung lượng. Chính sách thu hồi phải xét tuổi tối đa của thao tác đang dở, độ trễ sự kiện, cơ chế phát lại và khả năng tái sử dụng định danh. Với dữ liệu quyết định cần chính xác tuyệt đối, dùng nguồn chính thay vì cố biến cache thành cơ sở dữ liệu thứ hai.

## 7. Làm mới khi nào và ai trả chi phí?

Vô hiệu hóa nói “bản này không còn hợp lệ”. Làm mới nói “lấy một bản mới để dùng”. Có thể kết hợp nhưng không nên lẫn hai hành động.

### 7.1. Nạp theo nhu cầu sau miss

Đây là đường cache-aside cơ bản trong ví dụ:

- Không đọc lại dữ liệu không còn ai dùng.
- Dễ giữ logic đơn giản.
- Yêu cầu đầu tiên sau hết hạn phải chờ nguồn chính.

Phù hợp khi độ trễ đọc nguồn còn chấp nhận được và không có quá nhiều yêu cầu cùng miss một khóa nóng.

### 7.2. Gộp các lần nạp cùng khóa

Nếu nhiều yêu cầu cùng miss, chúng có thể cùng đọc cơ sở dữ liệu. **Single-flight** cho phép một lần nạp đang thực hiện được chia sẻ cho các yêu cầu cùng khóa trong phạm vi điều phối.

Một thiết kế cần quy định rõ:

1. Kiểm tra cache lần đầu.
2. Tham gia hoặc giành quyền nạp cho khóa đó.
3. Kiểm tra cache lần nữa sau khi có quyền vì tác vụ khác có thể đã điền.
4. Chỉ một tác vụ đọc nguồn và công bố kết quả.
5. Giải phóng trạng thái chờ dù thành công, lỗi hay bị hủy.

Cần timeout, giới hạn số khóa đang nạp và giới hạn người chờ. Không dùng một khóa toàn cục cho mọi sản phẩm. Khóa có thời hạn ở cache chung còn cần xử lý quyền sở hữu và việc người giữ khóa hết hạn trong khi truy vấn chưa xong. Nó giúp giảm tải trùng lặp, không tự giải quyết thứ tự với writer.

### 7.3. Làm mới trước hạn

*Refresh-ahead* nạp dữ liệu trước khi bản đang có hết hạn. Cách này hữu ích cho một tập khóa nóng đã được đo đạc, nhưng có thể tạo công việc không ai cần hoặc đẩy tải nền vào cơ sở dữ liệu.

Chỉ làm mới một tập hữu hạn, có ngân sách và kiểm soát số tác vụ đồng thời. Tránh để mọi worker tự khởi động cùng một lịch nạp lại toàn bộ tập khóa. Khi ứng dụng tắt, cần dừng nhận việc và xử lý rõ tác vụ đang chạy.

### 7.4. Trả bản cũ trong lúc làm mới

**Stale-while-revalidate** phân biệt hai mốc:

- `fresh_until`: trước mốc này có thể dùng ngay.
- `stale_until`: sau mốc tươi nhưng trước mốc này chỉ được dùng bản cũ theo hợp đồng đã chấp nhận, đồng thời yêu cầu làm mới.
- Sau `stale_until`: không được tiếp tục trả bản cũ theo chính sách đó.

Ví dụ chính sách minh họa: dữ liệu tươi trong `60 giây`, được phục vụ cũ thêm tối đa `20 giây`; mốc cứng là `80 giây` từ lúc lưu, không phải `20 giây` tính lại sau mỗi lần truy cập. Đây không phải khuyến nghị cho dữ liệu tiền hoặc quyền.

Khi có sự kiện vô hiệu hóa do dữ liệu đã đổi, phải xác định nó làm mất hiệu lực hoàn toàn hay chỉ chuyển sang chế độ stale. Với thay đổi nhạy cảm, xóa dữ liệu hoặc thu hồi quyền, không mặc định trả bản cũ để đổi lấy độ trễ thấp.

### 7.5. Nếu làm mới thất bại

Không kéo dài TTL vô hạn mỗi khi gặp lỗi. Có thể phục vụ bản cũ trong một cửa sổ đã được cho phép, hoặc trả lỗi có kiểm soát nếu dữ liệu không còn đủ tin cậy. Retry cần có giới hạn, giãn cách và không được nhân số tác vụ làm mới theo từng request.

| Chính sách | Độ trễ ở lần hết hạn | Chi phí/đổi chác |
|---|---|---|
| Nạp theo miss | Yêu cầu đầu tiên chờ nguồn | Đơn giản; cần gộp nạp nếu khóa nóng |
| Refresh-ahead | Có thể không phải chờ | Tốn tải nền và cần chọn khóa phù hợp |
| Stale-while-revalidate | Có thể trả nhanh bản cũ | Phải có cửa sổ cũ rõ ràng và giới hạn cứng |
| Bỏ qua cache | Phụ thuộc nguồn | Phù hợp đường đọc cần bảo đảm mạnh hơn |

## 8. Vô hiệu hóa đáng tin cậy sau giao dịch

Trong ứng dụng thực, một hàm gọi xóa cache sau commit vẫn có thể bị ngắt giữa hai bước. Cơ sở dữ liệu đã lưu nhưng tiến trình dừng trước khi thông báo vô hiệu hóa được gửi. TTL là lưới an toàn, nhưng không thay thế thiết kế truyền thay đổi nếu yêu cầu độ cũ nghiêm ngặt hơn.

### 8.1. Callback sau commit

Hook sau commit giúp không xóa cache vì một transaction cuối cùng bị rollback. Tuy nhiên, hook trong tiến trình không làm cho hành động cache trở thành một phần nguyên tử của giao dịch cơ sở dữ liệu. Cần biết framework gọi hook lúc nào, xử lý lỗi ra sao và tiến trình dừng thì điều gì bị mất.

Với ghi hàng loạt, hook một đối tượng ORM có thể không quan sát mọi thay đổi. CLI, job nhập liệu và công cụ quản trị cũng phải tuân theo cùng hợp đồng.

### 8.2. Transactional outbox

Một cách phối hợp thường dùng:

```text
Một giao dịch cơ sở dữ liệu:
    cập nhật bản ghi nghiệp vụ
    + ghi sự kiện thay đổi vào bảng outbox
    -> COMMIT cả hai

Worker outbox:
    đọc các sự kiện đã commit
    -> vô hiệu hóa cache liên quan
    -> xác nhận đã xử lý theo cơ chế bền vững
```

Sự kiện có thể chứa định danh thực thể, tenant, revision và loại thay đổi; không cần sao chép mọi trường nhạy cảm. Phần quan trọng là bản ghi nghiệp vụ và sự kiện cùng commit hoặc cùng rollback.

Outbox không làm cache mới ngay đúng thời điểm commit. Nó làm cho việc truyền thay đổi có thể khôi phục và thử lại. Khoảng giữa commit và xử lý sự kiện vẫn là một cửa sổ nhất quán cuối cùng.

Worker cần đáp ứng:

- **Idempotent:** xóa cùng một khóa nhiều lần có kết quả cuối tương đương xóa một lần.
- Chỉ xác nhận sau khi hiệu ứng cần thiết đã hoàn tất theo chính sách.
- Chấp nhận sự kiện được giao lại khi worker dừng sau khi xóa nhưng trước khi xác nhận.
- Xử lý sự kiện đến lệch thứ tự nếu cập nhật giá trị hoặc mốc phiên bản; không để revision cũ hạ mốc mới.
- Có retry hữu hạn theo lượt, giãn cách, lưu việc thất bại để điều tra và phát lại có kiểm soát.
- Đo độ trễ từ commit đến vô hiệu hóa, không chỉ số thông điệp đã nhận.

Nếu dữ liệu thay đổi ngoài ứng dụng, có thể xem xét luồng thay đổi từ cơ sở dữ liệu hoặc hợp nhất tất cả đường ghi qua một quy trình có kiểm soát. Chọn theo hệ thống thật, không giả định rằng mọi ghi đều đi qua một route API.

### 8.3. Những khóa gián tiếp cũng cần được xét

Sửa một sản phẩm có thể ảnh hưởng:

- Khóa chi tiết sản phẩm.
- Danh sách theo danh mục, kết quả tìm kiếm hoặc các trang có thứ tự thay đổi.
- Tổng số sản phẩm, mức giá tổng hợp hoặc dữ liệu trang chủ.
- Negative cache của một bản ghi vừa được tạo.

Không thể chỉ xóa trang hiện tại nếu thay đổi có thể làm phần tử chuyển trang. Nên lập bản đồ phụ thuộc, dùng thế hệ cho nhóm truy vấn, hoặc TTL thích hợp cho bản tổng hợp. Đừng quét toàn bộ không gian khóa ở mỗi lần ghi như một mặc định.

## 9. Đưa mẫu vào CLI, API và worker Python

### 9.1. Một tiến trình không đại diện cho toàn dịch vụ

Một CLI dùng cache nội bộ rồi thoát thường có vòng đời ngắn. Ngược lại, dịch vụ WSGI/ASGI có thể có nhiều worker, mỗi worker giữ một bản cache riêng. Xóa cache trong worker xử lý cập nhật không xóa bản của các worker khác.

Các lựa chọn:

- Cache chung để các worker truy cập cùng một không gian dữ liệu.
- Cache nội bộ có TTL ngắn và cơ chế phân phối vô hiệu hóa phù hợp.
- Mô hình hai tầng: cache nội bộ và cache chung, với hợp đồng vô hiệu hóa cho cả hai.

Cache hai tầng cải thiện độ trễ nhưng có thêm trạng thái. Thông điệp vô hiệu hóa không bền vững có thể bị bỏ lỡ khi worker mất kết nối; cần TTL hoặc cơ chế khôi phục khác. Không nên thêm tầng thứ hai trước khi có số đo chứng minh nhu cầu.

### 9.2. Async không có nghĩa là thao tác nào cũng không chặn

Trong ứng dụng ASGI, một client cache hoặc cơ sở dữ liệu đồng bộ vẫn có thể chặn vòng lặp sự kiện. Chọn client phù hợp với mô hình thực thi, đặt timeout và quản lý pool kết nối trong vòng đời ứng dụng.

Nếu gộp các lần nạp bằng task dùng chung, cần quy định việc một request bị hủy có được hủy tác vụ phục vụ những request khác không. Luôn dọn mục “đang nạp” khi kết thúc để không giữ lỗi hoặc đối tượng chờ mãi mãi.

### 9.3. Ranh giới mô-đun và phát hành

Tách logic nghiệp vụ khỏi adapter cache và nguồn dữ liệu. Thời hạn sống, giới hạn dung lượng, timeout và chế độ bật/tắt cache là cấu hình được kiểm tra khi khởi động. Môi trường kiểm thử dùng adapter in-memory hữu hạn, môi trường triển khai chọn adapter thực và quản lý phụ thuộc tương ứng.

Khi thay đổi schema cache trong một đợt phát hành có nhiều phiên bản ứng dụng chạy đồng thời, cần namespace mới hoặc định dạng tương thích. Dữ liệu cũ phải có đường hết hạn/thu hồi; đổi namespace hàng loạt cũng có thể gây nhiều miss cùng lúc, nên cần ngân sách tải nguồn khi triển khai.

## 10. Xử lý lỗi mà không đẩy sự cố xuống cơ sở dữ liệu

**Cache là tối ưu hóa có thể bỏ qua** chỉ đúng nếu nguồn chính chịu được đường dự phòng. Nếu mọi request cùng bỏ qua cache khi cache gặp lỗi, cơ sở dữ liệu có thể quá tải.

| Lỗi | Hành vi cần thiết kế |
|---|---|
| Đọc cache timeout | Dừng chờ trong thời hạn ngắn; đọc nguồn nếu còn ngân sách và giới hạn đồng thời |
| Nguồn chính lỗi khi miss | Không ghi lỗi thành negative cache; trả lỗi có kiểm soát hoặc dùng bản cũ nếu hợp đồng cho phép |
| Ghi cache thất bại sau đọc | Vẫn có thể trả kết quả vừa đọc; ghi nhận lỗi và tránh retry không giới hạn |
| Commit thành công, xóa cache lỗi | Ghi nhận trạng thái dữ liệu đã đổi; dựa vào sự kiện bền vững/thử lại và TTL để phục hồi |
| Hết bộ nhớ cache | Chính sách thu hồi có thể tạo miss; không được làm mất bản ghi nguồn |
| Worker làm mới bị hủy | Giải phóng quyền nạp; không để các request khác chờ vô hạn |

Đường dự phòng nên có timeout tổng thể, giới hạn truy vấn nguồn đồng thời và phản hồi quá tải rõ ràng. Nếu không còn khả năng phục vụ chính xác trong ngân sách, thất bại có kiểm soát có thể tốt hơn một chuỗi timeout kéo dài.

Riêng thao tác ghi đã commit, nếu báo một lỗi chung khiến client thử lại, cần tính đến việc ghi lặp. API nên có hợp đồng thành công và cơ chế idempotency phù hợp với nghiệp vụ, thay vì coi cache lỗi là bằng chứng dữ liệu chưa được lưu.

## 11. Kiểm thử và quan sát đúng thứ cần bảo vệ

### 11.1. Ma trận kiểm thử hữu hạn

Không cần tải thật để kiểm tra các nhánh logic cơ bản. Dùng đồng hồ giả, repository giả, sự kiện giả và số bước cố định.

| Tình huống | Kết quả mong đợi |
|---|---|
| Đọc hai lần khi còn TTL | Một lần đọc nguồn; hai kết quả tương đương |
| Thời điểm đúng bằng hết hạn | Miss theo quy ước đã chọn; nạp lại từ nguồn |
| Cache không có mục và cache có kết quả vắng mặt | Phân biệt được hai trạng thái |
| Tạo bản ghi sau một negative-cache hit | Lần đọc kế tiếp thấy bản mới sau vô hiệu hóa trong mô hình tuần tự |
| Ghi nguồn thất bại | Không công bố thay đổi như đã commit |
| Xóa bản ghi | Không tiếp tục trả bản cache cũ trong mô hình tuần tự |
| Vượt dung lượng với tập khóa nhỏ | Số mục không vượt cấu hình; mục bị thu hồi đọc lại được |
| Cache read/write lỗi được tiêm giả | Đường dự phòng và số lần thử lại tuân thủ giới hạn |
| Sự kiện được giao hai lần | Vô hiệu hóa idempotent; không làm sai dữ liệu nguồn |
| Sự kiện revision cũ đến sau mới | Mốc phiên bản không giảm nếu thiết kế có mốc |
| Hai worker cache nội bộ | Thể hiện rõ phạm vi vô hiệu hóa, không nhầm cache cục bộ với cache chung |

Với thiết kế kiểm tra phiên bản nguyên tử, cần kiểm thử tích hợp đúng adapter để xác minh bảo đảm đó; fixture tuần tự của bài không thay thế được. Không dùng kết quả “đọc thấy mới một lần” làm bằng chứng rằng toàn bộ tương tranh đã được xử lý.

### 11.2. Chỉ số và nhật ký

Theo dõi ít nhất:

- Hit, miss, negative hit và eviction theo loại dữ liệu.
- Độ trễ, timeout, lỗi của cache và nguồn chính.
- Số lần nạp đang chạy, số yêu cầu được gộp và thời gian chờ.
- Số lần vô hiệu hóa thất bại, độ trễ xử lý outbox và tuổi sự kiện chưa xử lý.
- Số lần phục vụ bản cũ và tuổi bản cũ nếu có chính sách stale.
- Tải đọc cơ sở dữ liệu khi cache lạnh hoặc không dùng được.

Ví dụ tính hit ratio cho một loại truy vấn: có `80` lượt hit và `20` lượt miss thì tỷ lệ là `80 / (80 + 20) = 80%`. Cần nói rõ negative hit có được tính vào hit hay không. Tỷ lệ hit cao không chứng minh dữ liệu đúng hoặc người dùng nhận kết quả nhanh; phải xem cùng độ trễ và độ cũ.

Không gắn định danh người dùng hoặc mọi khóa cache vào nhãn metric vì dễ làm số lượng chuỗi thời gian tăng không kiểm soát. Log chỉ giữ ngữ cảnh cần thiết, tránh giá trị nhạy cảm và cho phép truy vết một lần cập nhật từ commit đến xử lý vô hiệu hóa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `if value is None` để quyết định miss | Không phân biệt mục vắng mặt đã cache với mục chưa tồn tại; nguồn bị đọc lại không cần thiết | Sai: suy miss từ giá trị. Đúng: dùng `found, value = lookup(key)` và chỉ nạp khi `found` là `False` |
| Xóa cache trước khi commit, hoặc sau `flush` | Dữ liệu nguồn chưa chắc đã đổi; lần đọc khác có thể nạp lại bản cũ, transaction còn có thể rollback | Đặt vô hiệu hóa sau commit thực sự; nếu cần phục hồi qua lần tiến trình dừng, ghi ý định vào outbox cùng giao dịch |
| Coi mục còn TTL là dữ liệu chắc chắn mới nhất | TTL chỉ giới hạn lưu giữ; nguồn có thể đã đổi hoặc truy vấn đang dở trả chậm | Công bố hợp đồng độ cũ; đường quyết định giá khi tạo đơn phải đọc nguồn có thẩm quyền, không suy bảo đảm từ TTL |
| CLI xóa cache nội bộ rồi cho rằng hai API worker đều đã thấy mới | Các tiến trình có vùng nhớ riêng; thao tác chỉ tác động một đối tượng | Chọn cache chung hoặc phân phối vô hiệu hóa tới mọi tầng cần thiết; thêm TTL và cơ chế khôi phục khi bỏ lỡ |
| Trả lỗi “chưa lưu” khi commit thành công nhưng xóa cache timeout | Nhầm thất bại của tối ưu hóa với thất bại nghiệp vụ; client có thể lặp lại phép ghi đã thành công | Ghi nhận commit đã hoàn tất, phục hồi vô hiệu hóa theo chính sách và dùng phản hồi/idempotency phù hợp, không báo rollback giả |
| Chỉ xóa khóa chi tiết khi tạo sản phẩm hoặc đổi danh mục | Negative cache, danh sách và trang tổng hợp có thể vẫn phản ánh trạng thái trước thay đổi | Lập bản đồ phụ thuộc; xóa mục vắng mặt và vô hiệu hóa nhóm truy vấn liên quan bằng thế hệ hoặc chính sách TTL đã chấp nhận |

## Bài thực hành

Một ứng dụng Python có API đọc thông tin sản phẩm và một CLI nhập dữ liệu. Chỉ xét ba sản phẩm tổng hợp `101`, `102`, `103`. Dữ liệu hiển thị được phép cũ ngắn theo hợp đồng, còn giá khi tạo đơn phải được xác nhận tại nguồn chính. API chạy hai worker, CLI là tiến trình riêng. Bộ cache của fixture có tối đa ba mục, TTL dữ liệu là `60 giây`, TTL vắng mặt là `5 giây`.

Các bài độc lập, luôn khởi tạo lại nguồn và đồng hồ như mục 4; chỉ lập bảng hoặc viết fixture offline với số bước đã cho, không dùng mạng, tải thật hay thời gian chờ thực.

1. **Theo dõi đường đọc cơ bản.** Với cache dung lượng `3`, lần lượt đọc `101` tại `t=0`, `102` tại `t=0`, `102` tại `t=4`, `102` tại `t=5`, `101` tại `t=59`, `101` tại `t=60` giây. Không có ghi xen giữa. Lập bảng sáu dòng gồm loại hit/miss, giá trị và bộ đếm đọc nguồn lũy kế; giải thích hai mốc đúng bằng hạn.
2. **Tạo, ghi lỗi và xóa.** Tại `t=0`, lần lượt đọc `102`; gọi `save_product(102, "Bút mẫu B", 12000)`; đọc `102`; gọi `save_product(102, "", -1)` và xử lý `ValueError`; đọc `102`; gọi `remove_product(102)`; đọc `102`. Dùng cache dung lượng `3`. Nêu dữ liệu/revision trả về ở mỗi lần đọc, tổng số lần đọc nguồn và lý do phép ghi bị từ chối không làm mất bản cache hợp lệ.
3. **Giới hạn dung lượng.** Đổi riêng cache thành `max_entries=2`; tại `t=0` gọi lần lượt `get_product(101)`, `get_product(102)`, `get_product(101)`, `get_product(103)`, `get_product(102)`. Lập bảng năm dòng gồm hit/miss, thứ tự khóa từ LRU đến MRU, khóa bị thu hồi và bộ đếm đọc nguồn. Không truy cập trường nội bộ để thay đổi cache; chỉ suy luận từ các thao tác đã cho.
4. **Thiết kế phục hồi qua tiến trình.** Chỉ xét khóa chi tiết của ba mã và một nhóm danh sách `catalog:list:demo` phụ thuộc tên/giá sản phẩm. CLI commit tạo `102`, revision `1`, kèm sự kiện outbox `E1`; worker xóa cache nhưng dừng trước xác nhận, nên nhận lại `E1`. Sau đó có `E2` cho việc cập nhật tên/giá `101` lên revision `2`. Thiết kế trên giấy bảng xử lý đúng ba lượt `E1`, `E1`, `E2`: phạm vi vô hiệu hóa, thời điểm xác nhận và điều kiện không được xác nhận. Quy định tối đa hai lần thử mỗi sự kiện trong một lượt xử lý, nơi giữ việc chưa xong và cách hai API worker dùng cùng hợp đồng. Không cần cài outbox hay khởi động worker thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bảng đường đọc, với `P101` là bản `101`, giá `30000`, revision `1`:

   | Lần / thời điểm | Loại kết quả | Giá trị | Số lần đọc nguồn |
   |---|---|---|---:|
   | 1 / `0` | Miss | `P101` | 1 |
   | 2 / `0` | Miss | `None` | 2 |
   | 3 / `4` | Negative hit | `None` | 2 |
   | 4 / `5` | Miss do hết hạn | `None` | 3 |
   | 5 / `59` | Hit | `P101` | 3 |
   | 6 / `60` | Miss do hết hạn | `P101` | 4 |

   Mục `102` hết hạn tại `5`, còn `101` hết hạn tại `60`; phép `>=` coi cả hai biên là miss. Hit tại `4` và `59` chỉ đổi thứ tự LRU, không thay thời điểm hết hạn.
2. Bốn lần đọc trả lần lượt `None`, sản phẩm `102` revision `1`, chính sản phẩm revision `1`, rồi `None`. Bộ đếm nguồn tương ứng là `1`, `2`, `2`, `3`. Lần tạo tăng revision từ `0` lên `1` và vô hiệu hóa negative cache. Phép ghi tên rỗng/giá âm ném lỗi trước thay đổi nguồn; hàm service chưa đến dòng vô hiệu hóa, nên lần đọc tiếp theo vẫn hit bản hợp lệ. Xóa sau đó tăng mốc nguồn lên `2`, vô hiệu hóa cache và lần đọc cuối nạp kết quả vắng mặt.
3. Bảng LRU; các mục `102` và `103` đều là kết quả vắng mặt nhưng vẫn chiếm dung lượng:

   | Lần / khóa đọc | Hit hay miss | LRU → MRU sau đọc | Khóa thu hồi | Số lần đọc nguồn |
   |---|---|---|---|---:|
   | 1 / `101` | Miss | `101` | Không | 1 |
   | 2 / `102` | Miss | `101, 102` | Không | 2 |
   | 3 / `101` | Hit | `102, 101` | Không | 2 |
   | 4 / `103` | Miss | `101, 103` | `102` | 3 |
   | 5 / `102` | Miss | `103, 102` | `101` | 4 |

   Không mục nào hết TTL tại `t=0`; hai lần thu hồi đều do dung lượng. Nguồn không bị xóa theo cache nên vẫn nạp lại được.
4. Chọn cache chung cho hai API worker trong thiết kế này; CLI không dựa vào cache Python cục bộ để truyền thay đổi. Nguồn và bản ghi outbox phải cùng commit, nếu không worker không có ý định bền vững để phục hồi.

   | Lượt giao | Phạm vi vô hiệu hóa | Xác nhận |
   |---|---|---|
   | `E1` lần đầu | Chi tiết `102`, kể cả negative cache, và nhóm `catalog:list:demo` | Chưa xác nhận vì tiến trình dừng trước bước đó; sự kiện còn để giao lại |
   | `E1` giao lại | Lặp lại cùng phạm vi; xóa mục đã vắng mặt vẫn thành công | Chỉ xác nhận bền vững sau khi toàn bộ phạm vi cần thiết hoàn tất |
   | `E2` | Chi tiết `101` và cùng nhóm danh sách | Xác nhận sau khi vô hiệu hóa đủ các khóa/nhóm theo chính sách |

   Có thể tăng thế hệ nhóm thay cho liệt kê mọi trang; tăng lặp không làm dữ liệu sai nhưng tạo thêm miss, nên cân nhắc khử trùng sự kiện nếu cần. Mỗi lượt xử lý thử tối đa hai lần có giãn cách; nếu vẫn lỗi thì không xác nhận thành công, giữ trạng thái chưa xong trong kho bền vững và ghi nhận để phục hồi có kiểm soát, không lặp vô hạn. Giao lặp không được ghi lại nghiệp vụ tạo/cập nhật sản phẩm. Cache chung chỉ thống nhất phạm vi truy cập, không xóa cửa sổ trễ từ commit đến xử lý sự kiện; giá tạo đơn vẫn kiểm tra tại nguồn chính.

</details>

## Câu hỏi tự kiểm tra

Vẫn dùng bối cảnh API hai worker và CLI ở trên; các câu hỏi sau kiểm tra lý do thiết kế thay vì yêu cầu viết lại fixture.

1. Mô tả đường đọc khi chưa có cache và khi có một negative-cache hit.
2. Sản phẩm `102` đang có negative cache rồi được CLI tạo mới. Cần phát sinh những hành động nào sau commit?
3. Vì sao gọi `invalidate(102)` trên một đối tượng Python trong CLI không đủ cho hai API worker?
4. Nếu nguồn ghi đã commit nhưng thao tác xóa cache timeout, điều gì đã thành công và điều gì còn phải phục hồi?
5. Đề xuất cách giữ ý định vô hiệu hóa qua một lần tiến trình dừng sau commit.
6. Trong fixture tuần tự, đọc `101` ở thời điểm `0`, đọc lại ở `59`, rồi đọc ở `60`; có mấy lần đọc repository nếu không có thao tác ghi xen giữa?
7. Một khóa danh sách có thể bị ảnh hưởng dù khóa chi tiết đã bị xóa hay không? Nêu một cách xử lý không đòi liệt kê mọi trang.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Miss phải đọc repository rồi lưu kết quả với TTL phù hợp. Negative hit trả kết quả vắng mặt còn hạn mà không truy vấn lại; nó không phải lỗi nguồn.
2. Tạo dữ liệu trong nguồn, commit, sau đó vô hiệu hóa kết quả vắng mặt trong đúng phạm vi dùng chung; xem xét cả danh sách/tổng hợp bị ảnh hưởng. Phản hồi tạo mới dùng bản đã commit.
3. Ba tiến trình có ba vùng nhớ độc lập. Cần cache chung hoặc cơ chế phân phối vô hiệu hóa, cùng TTL/khôi phục cho trường hợp bỏ lỡ.
4. Dữ liệu nguồn đã lưu. Cache có thể còn cũ; cần ghi nhận lỗi, xử lý việc vô hiệu hóa lại và không giả vờ rollback đã xảy ra.
5. Ghi sự kiện outbox cùng giao dịch với dữ liệu, sau đó worker xử lý idempotent và xác nhận bền vững. Cửa sổ trễ sự kiện vẫn tồn tại.
6. Hai lần: thời điểm `0` là miss; `59` là hit; `60` là hết hạn. Lần đọc ở `59` không gia hạn TTL trong cache của bài.
7. Có, ví dụ đổi danh mục hoặc thứ tự giá. Có thể tăng thế hệ namespace của nhóm truy vấn phù hợp, để khóa cũ tự được thu hồi theo TTL và dung lượng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ nguồn có thẩm quyền, dữ liệu nào được phép cũ và đường quyết định nào phải bỏ qua cache.
- [ ] Đối chiếu khóa với tenant, định danh, tham số biểu diễn và phiên bản schema; không lẫn dữ liệu riêng giữa phạm vi.
- [ ] Phân biệt miss, negative hit và lỗi nguồn; không lưu lỗi nguồn thành kết quả vắng mặt.
- [ ] Đặt TTL dương, dung lượng hữu hạn và kiểm chứng biên `now == expires_at` bằng đồng hồ giả.
- [ ] Xác nhận mọi đường tạo/cập nhật/xóa chỉ vô hiệu hóa sau commit, bao phủ cả kết quả vắng mặt và nhóm truy vấn liên quan.
- [ ] Chỉ rõ vô hiệu hóa tác động tới worker/tầng cache nào; nếu dùng outbox thì kiểm tra commit cùng dữ liệu, giao lặp và điều kiện xác nhận.
- [ ] Giới hạn timeout, retry, số lần nạp và cửa sổ phục vụ cũ; có đường phục hồi khi commit thành công nhưng cache lỗi.
- [ ] Đối chiếu fixture hữu hạn với số đọc nguồn dự kiến, đồng thời theo dõi độ cũ/độ trễ vô hiệu hóa chứ không chỉ hit ratio; không suy bảo đảm đa tiến trình từ ví dụ tuần tự.

## Kết luận

Cache-aside giữ đường đọc đơn giản: tra cache, thiếu thì đọc nguồn và lưu bản sao. Điểm quyết định độ tin cậy nằm ở hợp đồng độ cũ, thứ tự commit rồi vô hiệu hóa, và việc bao phủ mọi đường ghi.

TTL hữu hạn là lưới an toàn chứ không phải giao dịch. Khi cần truyền thay đổi đáng tin cậy, dùng cơ chế bền vững như outbox; khi cần chống kết quả cũ ghi lại, thiết kế phiên bản và rào chắn nguyên tử; khi quyết định nghiệp vụ cần trạng thái hiện tại, đọc từ nguồn có thẩm quyền. Chỉ thêm làm mới nền hay nhiều tầng cache sau khi đã đo lợi ích và hiểu chi phí nhất quán của chúng.

## Tài liệu tham khảo

- [Microsoft Azure Architecture Center — Cache-Aside pattern](https://learn.microsoft.com/azure/architecture/patterns/cache-aside): Tra cứu luồng cache-aside, lựa chọn thời hạn sống và giới hạn nhất quán giữa cache với kho dữ liệu.
- [Django — Cache framework](https://docs.djangoproject.com/en/stable/topics/cache/): Tra cứu timeout, thao tác lấy/đặt/xóa mục, tiền tố khóa và phiên bản cache khi tích hợp ứng dụng Python.
- [Python — `time.monotonic()`](https://docs.python.org/3/library/time.html#time.monotonic): Tra cứu đồng hồ đơn điệu để đo thời gian đã trôi qua, phục vụ thiết kế TTL cục bộ không phụ thuộc chỉnh đồng hồ lịch.
