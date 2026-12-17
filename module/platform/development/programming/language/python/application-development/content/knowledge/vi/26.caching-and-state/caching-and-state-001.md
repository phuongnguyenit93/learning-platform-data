# Phân biệt bộ nhớ đệm cục bộ, dùng chung và bộ nhớ đệm HTTP

> **Trọng tâm bài học:** Phân biệt phạm vi chia sẻ của cache cục bộ và cache dùng chung với quy tắc tái sử dụng phản hồi của cache HTTP. **Nguyên tắc cốt lõi:** Chỉ tái sử dụng bản sao đúng phạm vi, đúng phiên bản và trong giới hạn độ cũ đã chấp nhận; cache không thay nguồn sự thật hoặc kiểm tra quyền hiện hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định phạm vi tồn tại và chia sẻ của mỗi loại cache trong ứng dụng Python.
- Chọn lớp cache theo loại chi phí muốn giảm, yêu cầu độ mới và ranh giới riêng tư.
- Giải thích vì sao nhiều worker không tự chia sẻ biến toàn cục hoặc `lru_cache`.
- Phân biệt TTL, loại bỏ khi đầy, vô hiệu hóa, phiên bản hóa và xác thực lại HTTP.
- Thiết kế khóa cache đủ ngữ cảnh, đồng thời tách cache khỏi trạng thái nghiệp vụ bắt buộc phải giữ.
- Đọc các chính sách `Cache-Control`, `Vary`, `ETag` và nhận biết những bảo đảm mà chúng không cung cấp.

Một ứng dụng Python có thể đọc cùng một dữ liệu nhiều lần: một công cụ dòng lệnh tra bảng quy đổi, một dịch vụ ASGI dựng danh mục sản phẩm, hoặc một dịch vụ WSGI trả lại trang thông tin công khai. Bộ nhớ đệm giúp tránh tính toán, truy vấn và truyền dữ liệu lặp lại. Tuy nhiên, đặt một giá trị vào bộ nhớ nhanh chưa đủ để thiết kế đúng. Cần biết **ai có thể nhìn thấy bản sao, bản sao còn đúng trong bao lâu và điều gì xảy ra khi nó biến mất**.

Bài này phân biệt ba khái niệm thường bị gọi chung là “cache”: cache cục bộ của tiến trình, cache dùng chung giữa các tiến trình và cache theo giao thức HTTP. Các ví dụ đều là dữ liệu tổng hợp, dùng để đọc và suy luận ngoại tuyến. Không cần máy chủ, cơ sở dữ liệu, Redis, CDN hay kết nối mạng.

Bạn cần biết hàm, tuple, dictionary, tiến trình và luồng ở mức cơ bản; hiểu yêu cầu HTTP gồm phương thức, URL, header và phản hồi gồm mã trạng thái, header, nội dung. Không cần biết một framework web cụ thể.

## 1. Cache là bản sao có thể thay thế, không phải mặc nhiên là nguồn sự thật

**Nguồn sự thật** là nơi hệ thống dựa vào để quyết định dữ liệu hiện hành: chẳng hạn cơ sở dữ liệu lưu đơn hàng đã xác nhận. **Cache** giữ kết quả có thể lấy lại hoặc tính lại từ một nguồn đáng tin cậy. Nếu xóa cache, hệ thống có thể chậm hơn hoặc tạm giảm chức năng không thiết yếu, nhưng không được làm mất đơn hàng đã ghi nhận.

Một lần đọc cache có thể cho các kết quả khác nhau:

- **Hit:** tìm được mục phù hợp với khóa và chính sách sử dụng.
- **Miss:** không tìm thấy mục có thể dùng; ứng dụng phải đọc nguồn hoặc tính lại.
- **Expired:** mục đã quá hạn theo chính sách, thường được xử lý như miss.
- **Error:** không thể đọc cache, chẳng hạn backend không phản hồi. Error không phải một miss thông thường trong số liệu vận hành, dù ứng dụng có thể chọn cùng đường đọc nguồn.

Hit không chứng minh dữ liệu đúng cho người đang yêu cầu, cũng không chứng minh dữ liệu mới nhất. Một kết quả được lưu đúng cú pháp nhưng sai phạm vi người dùng vẫn là một kết quả không được phép dùng.

### 1.1. Những câu hỏi phải trả lời trước khi chọn công cụ

1. **Giảm chi phí nào?** CPU, truy vấn dữ liệu, dựng JSON, băng thông hay độ trễ tới người dùng?
2. **Dữ liệu thay đổi ra sao?** Bất biến theo phiên bản, thay đổi chậm hay thay đổi theo từng giao dịch?
3. **Được phép cũ bao lâu?** Con số phải gắn với nghiệp vụ, không chỉ với mức tải máy chủ.
4. **Ai được dùng chung?** Mọi người, một tổ chức, một người dùng hay chỉ một yêu cầu?
5. **Có thể khôi phục không?** Nếu không thể tạo lại từ nguồn khác, đây là trạng thái cần quản lý, không chỉ là cache tùy ý xóa.
6. **Khi cache không sẵn sàng thì sao?** Đọc nguồn, bỏ qua phần không thiết yếu hay trả lỗi có kiểm soát?

Ví dụ, tên nhóm hàng công khai có thể chấp nhận cũ một phút. Quyết định một tài khoản còn quyền truy cập dữ liệu hay không cần chính sách riêng nghiêm ngặt hơn. Không lấy TTL thuận tiện của danh mục để áp dụng cho quyền truy cập hoặc quyết định giao dịch.

### 1.2. Cache và trạng thái không đồng nghĩa

Một backend dùng chung có thể chứa cả bản sao danh mục và dữ liệu phiên đăng nhập. Hai loại dữ liệu có yêu cầu khác nhau:

| Dữ liệu | Có thể coi là cache có thể tái tạo? | Điều cần bảo đảm |
|---|---|---|
| Tên danh mục đọc lại được từ cơ sở dữ liệu | Có | Giới hạn độ cũ, khóa đúng ngữ cảnh |
| Kết quả phân tích một cấu hình bất biến | Có | Phiên bản cấu hình, giới hạn bộ nhớ |
| Đơn hàng duy nhất chưa được lưu ở đâu khác | Không | Lưu bền, phục hồi, tính nhất quán |
| Dữ liệu phiên đăng nhập chỉ tồn tại ở backend phiên | Không thể tùy ý xem như cache | Quy tắc hết hạn, thu hồi, sẵn sàng và bảo vệ dữ liệu |
| Kết quả tổng hợp thống kê có thể tính lại | Thường có | Chấp nhận độ trễ cập nhật và chi phí xây dựng lại |

Tên sản phẩm lưu trữ không quyết định vai trò của dữ liệu. Nếu một dịch vụ vừa giữ cache vừa giữ trạng thái quan trọng, cần tách chính sách bộ nhớ, namespace, quyền truy cập và vận hành. Không để cơ chế loại bỏ cache vì đầy bộ nhớ làm biến mất trạng thái mà nghiệp vụ đang phụ thuộc.

## 2. Ba loại cache được phân biệt theo hai trục

“Cục bộ” và “dùng chung” nói chủ yếu về **phạm vi lưu trữ, chia sẻ**. “HTTP” nói về **quy tắc tái sử dụng phản hồi của giao thức**. Vì vậy, ba nhãn này không hoàn toàn loại trừ nhau.

- **Cache cục bộ của ứng dụng:** thường là bộ nhớ trong một tiến trình Python. Ví dụ: dictionary có giới hạn hoặc `functools.lru_cache`.
- **Cache dùng chung của ứng dụng:** một nơi lưu mà nhiều worker hoặc nhiều bản sao ứng dụng cùng truy cập. Ứng dụng tự quyết định khóa, giá trị, thời hạn và cách vô hiệu hóa.
- **Cache HTTP:** trình duyệt hoặc thành phần trung gian tái sử dụng phản hồi HTTP theo phương thức, URI, header và chính sách phản hồi. Cache trình duyệt thường là cache riêng; reverse proxy hoặc CDN có thể là cache HTTP dùng chung.

Một CDN là cache dùng chung theo nghĩa tổng quát, nhưng không phải backend key-value mà mã Python đang gọi để lưu kết quả truy vấn. Cần nói rõ “cache dùng chung của ứng dụng” hay “cache HTTP dùng chung”.

```mermaid
flowchart TD
    U["Người dùng"] --> P["Cache HTTP riêng trong trình duyệt"]
    P -->|Cần chuyển tiếp| H["Cache HTTP dùng chung, nếu có"]
    H -->|Cần chuyển tiếp| A["Ứng dụng Python"]
    A --> W1["Worker A: cache cục bộ A"]
    A --> W2["Worker B: cache cục bộ B"]
    W1 -->|Miss cục bộ| S["Cache dùng chung của ứng dụng"]
    W2 -->|Miss cục bộ| S
    S -->|Miss theo cache-aside| D["Nguồn dữ liệu có thẩm quyền"]
```

Không phải hệ thống nào cũng có đủ các lớp này. Một CLI chạy một lần có thể chỉ cần cache trong suốt lần chạy. Một API nhiều worker có thể có cache dùng chung mà hoàn toàn không cho cache HTTP lưu phản hồi cá nhân.

### Bảng so sánh nhanh

| Tiêu chí | Cục bộ trong tiến trình | Dùng chung của ứng dụng | HTTP |
|---|---|---|---|
| Đối tượng lưu phổ biến | Kết quả hàm, đối tượng Python | Kết quả truy vấn, dữ liệu đã tuần tự hóa | Phản hồi hoặc biểu diễn HTTP |
| Ai quyết định dùng lại? | Mã ứng dụng | Mã ứng dụng và chính sách backend | Trình duyệt, proxy, CDN theo HTTP và cấu hình |
| Ai nhìn thấy? | Cùng tiến trình, trừ cơ chế chia sẻ được thiết kế riêng | Những bên có quyền truy cập cùng không gian cache | Người dùng hoặc tập yêu cầu mà chính sách cho phép |
| Chi phí truy cập | Thường không qua mạng | Thường có mạng và tuần tự hóa | Có thể tránh gọi tới ứng dụng; đôi khi tránh cả truyền lại nội dung |
| Khi tăng số worker | Mỗi worker thường có bản riêng | Có thể tiếp tục dùng cùng backend | Tùy vị trí và cấu hình lớp HTTP |
| Khi worker khởi động lại | Cache bộ nhớ của worker đó mất | Không nhất thiết mất theo worker | Không nhất thiết mất theo worker |
| Cơ chế làm mới | TTL tự triển khai, xóa hoặc đổi khóa; LRU riêng không phải TTL | TTL, xóa, phiên bản, cập nhật có chủ đích | Freshness, validation, chỉ thị cache và cấu hình |
| Rủi ro cần quản lý | Lệch giữa worker, giữ quá nhiều RAM, đối tượng bị sửa | Độ trễ mạng, lỗi backend, định dạng và phạm vi khóa | Lưu nhầm dữ liệu riêng, sai biến thể, chính sách độ mới sai |

## 3. Cache cục bộ: nhanh nhưng phạm vi hẹp

Cache cục bộ phù hợp khi kết quả được dùng lặp lại trong cùng tiến trình và có chi phí tính lại đáng kể. Không có bước tuần tự hóa hoặc truy cập backend qua mạng nên đường hit có thể rất ngắn. Đổi lại, kết quả chỉ được chia sẻ trong phạm vi bạn thực sự triển khai.

### 3.1. Worker là ranh giới quan trọng

Một dịch vụ WSGI hoặc ASGI có thể chạy nhiều worker. Một biến ở cấp module không trở thành bộ nhớ chung chỉ vì mọi worker cùng chạy một mã nguồn.

```text
Worker A: cache["category:vi:r7"] = ("Sách", "Nhạc")
Worker B: chưa có khóa đó

A đọc lại -> hit trong A
B đọc lần đầu -> miss trong B
```

Thêm worker thường làm tăng số bản sao của dữ liệu cache. Nếu mỗi worker dùng tối đa khoảng 80 MB cho cache và có 6 worker, phần cache có thể chiếm khoảng 480 MB, chưa kể overhead và bộ nhớ khác. Giới hạn theo số mục không tự giới hạn được số byte khi kích thước mỗi giá trị khác nhau.

Các luồng trong cùng tiến trình có thể cùng nhìn thấy đối tượng cache, nhưng vẫn cần cơ chế đồng bộ phù hợp. Việc truy cập cache an toàn cho cấu trúc dữ liệu không có nghĩa một phép tính chỉ chạy đúng một lần khi nhiều yêu cầu đồng thời gặp miss.

### 3.2. Ví dụ với dữ liệu bất biến theo phiên bản

Ví dụ sau chỉ dùng thư viện chuẩn và dữ liệu tổng hợp. Mỗi phiên bản của bảng nhãn được coi là bất biến.

```python
from functools import lru_cache

LABELS = {
    ("r7", "vi"): ("Sách", "Nhạc"),
    ("r7", "en"): ("Books", "Music"),
    ("r8", "vi"): ("Sách", "Âm nhạc"),
}


@lru_cache(maxsize=128)
def category_labels(revision: str, language: str) -> tuple[str, ...]:
    # Đại diện cho phép dựng nhãn tốn chi phí hơn trong ứng dụng thật.
    return LABELS[(revision, language)]


first = category_labels("r7", "vi")
second = category_labels("r7", "vi")
new_revision = category_labels("r8", "vi")
```

Các điểm cần đọc ra từ mã:

- `revision` và `language` đều tham gia khóa thông qua tham số hàm. Kết quả tiếng Việt không bị dùng thay cho tiếng Anh.
- Kết quả là tuple bất biến, giảm nguy cơ bên gọi sửa trực tiếp một list đã được cache và ảnh hưởng những bên gọi sau.
- `maxsize=128` giới hạn số tổ hợp tham số được giữ, không phải số giây và không phải số byte.
- Khi đầy, LRU loại bỏ mục ít được sử dụng gần đây nhất. Đây là **eviction**, không phải phát hiện dữ liệu đã thay đổi ở nguồn.
- Bản `r7` không tự biến thành `r8`. Ứng dụng phải biết phiên bản cần đọc bằng một cơ chế đáng tin cậy.

`lru_cache` không có TTL tích hợp. Nếu bảng nguồn bị sửa mà khóa vẫn là `("r7", "vi")`, hàm có thể tiếp tục trả kết quả đã lưu. `category_labels.cache_clear()` xóa cache của đối tượng hàm trong tiến trình hiện tại, không gửi thông báo sang mọi worker.

Không dùng trực tiếp mẫu trang trí này cho `async def` để cache coroutine thay vì kết quả đã hoàn thành. Với xử lý bất đồng bộ, cần thiết kế việc lưu kết quả và đồng bộ riêng phù hợp. Cũng không dùng `lru_cache` cho hàm có tác dụng phụ mà bạn cần thực hiện mỗi lần gọi, như ghi đơn hàng hoặc ghi nhận thanh toán.

### 3.3. Khi phù hợp và khi không phù hợp

Cache cục bộ thường phù hợp cho:

- Phân tích cấu hình bất biến theo phiên bản trong một CLI chạy lâu.
- Kết quả tính thuần có đầu vào nhỏ, chuẩn hóa rõ và đầu ra bất biến.
- Dữ liệu tham chiếu nhỏ, trong đó việc worker khởi động lại gây miss là chấp nhận được.

Cần cân nhắc kỹ khi:

- Muốn tất cả worker nhìn thấy cập nhật gần như đồng thời.
- Dữ liệu lớn, nhiều khóa một lần dùng hoặc tiến trình sống rất ngắn.
- Mỗi request phải lấy dữ liệu mới nhất từ nguồn có thẩm quyền.
- Bạn định giữ trạng thái phiên đăng nhập chỉ trong biến toàn cục của worker. Một request sau có thể tới worker khác và không tìm thấy trạng thái đó.

Với đối tượng mutable, có thể lưu biểu diễn bất biến hoặc trả bản sao ở ranh giới cần thiết. Việc sao chép có chi phí, nên phải cân bằng với lợi ích của cache thay vì mặc định trả tham chiếu dùng chung cho mọi bên gọi.

## 4. Sản phẩm mẫu: cache dùng chung cho danh mục công khai

Cache dùng chung của ứng dụng cho phép worker A tạo một kết quả và worker B đọc lại kết quả đó. Backend có thể là một dịch vụ key-value được triển khai riêng. So với cache cục bộ, nó thường thêm chi phí mạng, kết nối, mã hóa/giải mã và một điểm có thể không sẵn sàng.

**Kịch bản đầu-cuối:** Cửa hàng tổng hợp `shop-demo` có danh mục công khai ở revision `r7`: tiếng Việt là `("Sách", "Nhạc")`, tiếng Anh là `("Books", "Music")`. Hai worker giả lập A, B cần đọc cùng danh mục; độ cũ cho phép trong fixture là 30 giây, tối đa 4 mục cache. Sản phẩm là chương trình Python 3.10+ tự chứa bên dưới và ba kết quả dự kiến sau khi A đọc, B đọc, rồi B đọc đúng lúc hết hạn. Chỉ suy luận ngoại tuyến, không khởi động dịch vụ hoặc chạy bài học trên hệ thống thật.

### 4.1. Mẫu cache-aside


Trong mẫu **cache-aside**, ứng dụng chủ động đọc cache trước:

```text
Nhận yêu cầu
   |
   +-> Kiểm tra quyền và xác định phạm vi dữ liệu
   |
   +-> Tạo khóa đầy đủ
   |
   +-> Đọc cache
          |
          +-- hit hợp lệ -> trả kết quả
          |
          +-- miss -> đọc nguồn -> lưu cache có giới hạn -> trả kết quả
          |
          +-- error -> xử lý theo chính sách lỗi đã định
```

“Hit hợp lệ” bao gồm đúng phạm vi, đúng phiên bản dữ liệu/định dạng và được phép dùng trong hoàn cảnh hiện tại. Cache không thay thế việc xác thực và kiểm tra quyền của ứng dụng.

Đối với dữ liệu chỉ nhằm tăng tốc, khi backend cache lỗi, ứng dụng có thể đọc nguồn. Nhưng cần timeout ngắn, giới hạn số lần thử và bảo vệ nguồn khỏi lượng truy vấn tăng đột ngột. Không biến lỗi cache thành một vòng retry không giới hạn. Với dữ liệu nhạy cảm hoặc quyết định cần dữ liệu mới, không tự chọn một bản cũ chỉ để phản hồi nhanh hơn.

### 4.2. Một fixture TTL ngoại tuyến để quan sát phạm vi chia sẻ

Đoạn mã dưới đây là mô hình trong bộ nhớ, **không phải cache phân tán**. Nó dùng đồng hồ giả để minh họa TTL mà không chờ thời gian thật. Hai tên worker chỉ là hai lần gọi trong cùng ví dụ; việc cùng nhận một `store` mô phỏng phạm vi dùng chung.

```python
from dataclasses import dataclass


@dataclass
class FakeClock:
    now: float = 0.0

    def advance(self, seconds: float) -> None:
        if not 0 <= seconds <= 120:
            raise ValueError("Bước đồng hồ giả phải từ 0 đến 120 giây")
        self.now += seconds


class OfflineTTLStore:
    MAX_ENTRIES = 4

    def __init__(self, clock: FakeClock):
        self.clock = clock
        self.entries: dict[
            tuple[str, ...], tuple[float, tuple[str, ...]]
        ] = {}

    def get(self, key: tuple[str, ...]) -> tuple[str, ...] | None:
        entry = self.entries.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if self.clock.now >= expires_at:
            del self.entries[key]
            return None
        return value

    def set(
        self,
        key: tuple[str, ...],
        value: tuple[str, ...],
        ttl_seconds: float,
    ) -> None:
        if not 0 < ttl_seconds <= 120:
            raise ValueError("TTL phải lớn hơn 0 và không quá 120 giây")
        expired = [
            saved_key
            for saved_key, (deadline, _) in self.entries.items()
            if self.clock.now >= deadline
        ]
        for saved_key in expired:
            del self.entries[saved_key]
        if key not in self.entries and len(self.entries) >= self.MAX_ENTRIES:
            del self.entries[next(iter(self.entries))]
        self.entries[key] = (self.clock.now + ttl_seconds, value)


SOURCE = {
    ("shop-demo", "vi", "r7"): ("Sách", "Nhạc"),
    ("shop-demo", "en", "r7"): ("Books", "Music"),
}


def read_public_categories(
    store: OfflineTTLStore,
    shop: str,
    language: str,
    revision: str,
) -> tuple[tuple[str, ...], str]:
    source_key = (shop, language, revision)
    if source_key not in SOURCE:
        raise ValueError("Ngoài tập dữ liệu tổng hợp được hỗ trợ")
    key = ("public-categories", "format-v1", shop, language, revision)
    cached = store.get(key)
    if cached is not None:
        return cached, "hit"
    value = SOURCE[source_key]
    store.set(key, value, ttl_seconds=30)
    return value, "miss"


clock = FakeClock()
shared_store = OfflineTTLStore(clock)

worker_a = read_public_categories(shared_store, "shop-demo", "vi", "r7")
worker_b = read_public_categories(shared_store, "shop-demo", "vi", "r7")
clock.advance(30)
worker_b_later = read_public_categories(
    shared_store, "shop-demo", "vi", "r7"
)

print(worker_a)
print(worker_b)
print(worker_b_later)
```

**Đầu ra dự kiến khi đọc theo luồng chương trình:**

```text
(('Sách', 'Nhạc'), 'miss')
(('Sách', 'Nhạc'), 'hit')
(('Sách', 'Nhạc'), 'miss')
```

Khi suy luận theo mã, `worker_a` mang nhãn `"miss"`, `worker_b` mang nhãn `"hit"`, còn `worker_b_later` mang nhãn `"miss"`. Mục hết hạn đúng tại giây thứ 30. Mỗi lần đọc không tự gia hạn TTL. Nếu tạo hai `OfflineTTLStore` độc lập, việc ghi vào store thứ nhất không làm store thứ hai có dữ liệu.

Giá trị `()` là một kết quả hợp lệ và vẫn là hit, vì mã kiểm tra `is not None` thay vì kiểm tra giá trị đúng/sai. Fixture dùng `None` chỉ để biểu diễn không có mục; nếu cần cache chính giá trị `None`, hãy dùng một dấu hiệu miss riêng.

**Phân tích thiết kế và biên:**

1. Truyền cùng `shared_store` cho A và B thể hiện ý nghĩa chia sẻ; đây vẫn là một tiến trình, không chứng minh hành vi qua mạng hay nhiều tiến trình thật. Hai store độc lập vẫn cho hai lần miss đầu tiên.
2. Khóa gồm namespace, phiên bản định dạng, cửa hàng, ngôn ngữ và revision để các kết quả khác nhau không dùng nhầm nhau. Hàm chỉ chấp nhận hai tổ hợp có trong `SOURCE`; ngôn ngữ ngoài fixture như `fr` gây `ValueError` trước khi đọc hoặc ghi cache, không trả ngầm một biến thể khác.
3. Đồng hồ giả giúp xác định chính xác biên `now >= expires_at`: ngay giây 30 phải đọc lại nguồn. Bộ đếm này là TTL cố định từ lần ghi, không gia hạn theo lần đọc; dữ liệu trả về là tuple để tránh sửa chung đối tượng đã lưu.
4. Store dọn mục hết hạn trước khi ghi và giữ tối đa 4 mục. Nếu đầy, nó bỏ khóa có thứ tự chèn cũ nhất, **không phải LRU**; giới hạn số mục chưa phải hạn mức byte. Trong kịch bản chỉ có hai khóa nguồn và giá trị nhỏ cố định, nên cả tập khóa lẫn dữ liệu đều hữu hạn.

Mô hình chưa có khóa đồng thời, kết nối mạng, phân quyền, replication hay tuần tự hóa. Nó chỉ hỗ trợ giải thích phạm vi, giới hạn và thời hạn; không thay backend dùng chung trong môi trường phục vụ thật. Thông báo lỗi đầu vào không được coi là dữ liệu cache hoặc trạng thái nghiệp vụ cần lưu bền.


### 4.3. Khóa và định dạng dữ liệu là hợp đồng

Một khóa cache nên có đủ các chiều làm thay đổi kết quả. Với ví dụ trên:

```text
Loại dữ liệu: public-categories
Phiên bản định dạng: format-v1
Phạm vi cửa hàng: shop-demo
Ngôn ngữ: vi
Phiên bản nội dung: r7
```

Hai phiên bản giải quyết hai vấn đề khác nhau:

- **Phiên bản định dạng** thay đổi khi ứng dụng đổi cấu trúc giá trị đã lưu, chẳng hạn từ danh sách chuỗi sang danh sách đối tượng có mã và nhãn.
- **Phiên bản nội dung** thay đổi khi dữ liệu nghiệp vụ tương ứng đổi.

Trong backend thật, cần mã hóa thành chuỗi/byte theo quy tắc rõ ràng để các thành phần không mơ hồ. Không nối tùy tiện những chuỗi không chuẩn hóa. Chỉ đưa các chiều ảnh hưởng kết quả vào khóa, và giới hạn tập giá trị đầu vào để số khóa không tăng vô hạn.

Với nội dung cá nhân, phạm vi có thể còn phụ thuộc tenant, định danh người dùng, tập quyền hoặc loại biểu diễn. Có định danh người dùng trong khóa vẫn không thay thế kiểm tra quyền hiện hành. Không đưa mật khẩu, token phiên hoặc bí mật thô vào khóa; khóa có thể xuất hiện trong log và công cụ vận hành. Giá trị cache cũng cần được bảo vệ theo mức nhạy cảm của dữ liệu gốc.

Khi đi qua ranh giới tiến trình, ưu tiên định dạng dữ liệu có schema rõ như JSON cho các kiểu dữ liệu phù hợp, có kiểm tra cấu trúc và phiên bản. Không dựa vào cơ chế giải tuần tự hóa có thể thực thi mã từ một nguồn dữ liệu không được tin cậy. Việc mã hóa/giải mã và tương thích giữa phiên bản ứng dụng là một phần của thiết kế cache, không phải chi tiết có thể bỏ qua.

### 4.4. Chia sẻ không đồng nghĩa nhất quán tức thì

Sau khi nguồn cập nhật, mục cache cũ vẫn có thể tồn tại. TTL 30 giây có nghĩa mục bị coi là hết hạn sau thời hạn đã định, không có nghĩa mọi thay đổi nguồn được truyền đến cache trong 30 giây bất kể luồng đọc/ghi. Còn phải xét thời điểm điền cache, các tác vụ đang đọc, và các lớp cache khác.

Một quy trình cập nhật thông thường là:

1. Kiểm tra dữ liệu và quyền của thao tác ghi.
2. Ghi và xác nhận giao dịch ở nguồn sự thật.
3. Vô hiệu hóa mục liên quan hoặc phát hành phiên bản nội dung mới.
4. Theo dõi lỗi vô hiệu hóa và có cơ chế giới hạn tuổi bản cũ.

Không coi hai thao tác “ghi cơ sở dữ liệu” và “xóa cache” là một giao dịch nguyên tử chỉ vì chúng đặt cạnh nhau trong mã. Một lần đọc đã bắt đầu trước cập nhật có thể hoàn thành muộn. Nếu nghiệp vụ yêu cầu nhất quán chặt, cần thiết kế kiểm soát phiên bản và luồng đọc/ghi tương ứng hoặc bỏ cache ở đường quyết định đó. TTL đơn lẻ không giải quyết mọi thứ tự xảy ra đồng thời.

## 5. Cache HTTP: tái sử dụng phản hồi trước khi mã Python chạy

Cache ở ứng dụng thường tránh một phép tính hoặc một truy vấn. Cache HTTP có thể phục vụ cả phản hồi mà không cần gọi tới ứng dụng. Khi cần xác thực lại, nó vẫn có thể tiết kiệm việc truyền nội dung nếu biểu diễn chưa thay đổi.

Các ví dụ ở phần này là transcript để đọc ngoại tuyến, không phải yêu cầu gửi tới một địa chỉ thật.

### 5.1. Cache riêng và cache dùng chung của HTTP

- **Cache riêng** phục vụ một người dùng, điển hình là cache trình duyệt. “Riêng” không đồng nghĩa dữ liệu tự động được mã hóa hoặc phù hợp với mọi thiết bị dùng chung.
- **Cache dùng chung** phục vụ nhiều yêu cầu từ nhiều người dùng, điển hình là proxy hoặc CDN được cấu hình cache.

Với HTTP, lựa chọn ứng viên phản hồi dựa trên phương thức, URI đích và các biến thể được khai báo. Trong những cấu hình thông thường, `GET` là trường hợp chủ yếu; `HEAD` có quy tắc liên quan. Không mặc định rằng mọi phương thức hoặc mọi mã trạng thái đều được cache giống nhau. Chính sách backend key-value do ứng dụng tự đặt cũng không tự chuyển thành chính sách HTTP.

Nếu nội dung thay đổi theo một request header, `Vary` giúp cache phân biệt các biến thể đó. Nếu nội dung thay đổi theo người dùng, phải thiết kế riêng tư trước, thay vì chỉ thêm một `Vary` rồi coi phản hồi đã an toàn để chia sẻ.

### 5.2. Đọc các chỉ thị `Cache-Control`

| Chỉ thị trên phản hồi | Ý nghĩa chính | Điều không nên suy ra |
|---|---|---|
| `max-age=60` | Tuổi tối đa để phản hồi được coi là fresh theo chỉ thị này là 60 giây | Không phải lời hứa cache chắc chắn giữ đủ 60 giây; tuổi đã có của phản hồi phải được tính |
| `s-maxage=20` | Đặt thời gian freshness cho cache dùng chung, ghi đè `max-age` ở phạm vi đó | Không điều khiển cache cục bộ trong mã Python |
| `public` | Cho phép lưu trong cache dùng chung trong các trường hợp áp dụng quy tắc này | Không phải cơ chế xóa dữ liệu riêng tư khỏi nội dung |
| `private` | Không cho cache dùng chung lưu phản hồi; cache riêng vẫn có thể lưu theo chính sách còn lại | Không đồng nghĩa `no-store` |
| `no-cache` | Có thể lưu, nhưng không được dùng lại để đáp ứng yêu cầu sau nếu chưa xác thực thành công với nguồn | Không có nghĩa “không được lưu” |
| `no-store` | Chỉ thị cache không lưu yêu cầu/phản hồi thuộc phạm vi chỉ thị | Không phải lệnh xóa mọi bản đã lưu trước đây hoặc mọi dữ liệu của ứng dụng |

Hai chính sách dễ nhầm:

```http
Cache-Control: private, no-cache
```

Cache riêng có thể lưu phản hồi nhưng phải xác thực lại trước khi dùng lại. Cache dùng chung không được lưu theo chính sách này.

```http
Cache-Control: no-store
```

Phù hợp làm chính sách nền thận trọng cho phản hồi chứa thông tin rất nhạy cảm mà ứng dụng không muốn cache HTTP lưu. Nó không thay thế HTTPS, kiểm soát truy cập, quy tắc ghi log hoặc quản lý dữ liệu trong bộ nhớ ứng dụng.

Với phản hồi được tạo từ request có `Authorization`, HTTP có các hạn chế riêng đối với cache dùng chung. Không suy luận “đã đăng nhập thì không thể bị cache” hoặc cố ý gắn `public` cho mọi phản hồi để tăng hit rate. Điểm khởi đầu an toàn cho dữ liệu cá nhân là chính sách rõ ràng như `private` hoặc `no-store` tùy yêu cầu, đồng thời xác minh cấu hình của mọi lớp thực tế.

### 5.3. Ví dụ danh mục công khai và biến thể ngôn ngữ

```http
GET /catalog/categories HTTP/1.1
Host: fixture.invalid
Accept-Language: vi
```

Phản hồi tổng hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60, s-maxage=20
Vary: Accept-Language
ETag: "categories-r7-vi-json-v1"

{"items":["Sách","Nhạc"]}
```

Trong ví dụ:

- Nội dung được giả định thực sự công khai, không phụ thuộc cookie, tài khoản hoặc quyền riêng của người gọi.
- Cache riêng áp dụng `max-age=60`; cache dùng chung áp dụng `s-maxage=20` cho thời gian freshness, thay vì `max-age=60`.
- `Vary: Accept-Language` cho biết cần xét header đó khi chọn phản hồi có thể tái sử dụng. Nếu ứng dụng chọn ngôn ngữ bằng tham số URL thay vì header, thiết kế khóa và header phải phản ánh cách chọn thật.
- Header `Age`, nếu có, góp phần cho biết tuổi phản hồi khi đi qua cache. Nhận một phản hồi không có nghĩa bộ đếm freshness luôn bắt đầu lại từ đầu tại máy người dùng.
- `ETag` là validator cho biểu diễn. Chuỗi trong ví dụ chỉ đúng nếu hệ thống bảo đảm nó đổi khi byte của biểu diễn tương ứng thay đổi. Nếu có biến thể nội dung hoặc mã hóa khác, cách tạo validator cũng phải tương ứng.

`Vary` không kiểm tra quyền và không làm nội dung cá nhân trở thành công khai. Cũng không nên thêm nhiều chiều biến thể không cần thiết: chúng có thể làm mỗi biến thể chỉ được sử dụng rất ít lần. Với danh sách ngôn ngữ hỗ trợ hữu hạn, ứng dụng cần chọn và chuẩn hóa ngôn ngữ một cách rõ ràng.

### 5.4. Freshness khác validation

**Freshness** trả lời: cache có thể dùng phản hồi mà chưa cần hỏi lại nguồn hay không? **Validation** trả lời: khi cần hỏi lại, bản đã lưu còn là biểu diễn hiện hành không?

Khi phản hồi đã không còn fresh và cần xác thực lại, một yêu cầu có điều kiện có thể là:

```http
GET /catalog/categories HTTP/1.1
Host: fixture.invalid
Accept-Language: vi
If-None-Match: "categories-r7-vi-json-v1"
```

Nếu biểu diễn vẫn như cũ và các điều kiện áp dụng được thỏa mãn, nguồn có thể trả:

```http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=60, s-maxage=20
Vary: Accept-Language
ETag: "categories-r7-vi-json-v1"
```

`304` không mang lại một nội dung JSON mới. Cache sử dụng biểu diễn đã lưu và cập nhật metadata theo quy tắc HTTP. Nếu biểu diễn đã thay đổi, nguồn trả phản hồi đầy đủ mới, ví dụ `200` với nội dung và validator mới. `Last-Modified` cùng yêu cầu có điều kiện theo thời gian là một cơ chế khác, nhưng bài này dùng `ETag` để tập trung vào nhận diện biểu diễn.

Validation vẫn có thể cần một lần đi mạng và có thể cần công việc ở ứng dụng. Nếu ứng dụng phải truy vấn và dựng toàn bộ nội dung mới biết `ETag`, `304` chủ yếu tiết kiệm phần truyền nội dung, không tự động bỏ toàn bộ chi phí truy vấn. Ngược lại, nếu validator dựa trên phiên bản được quản lý đúng, ứng dụng có thể tránh một phần công việc đó.

Không tạo validator dựa trên một bản dữ liệu cũ rồi kết luận dữ liệu nguồn chắc chắn chưa đổi. Độ chính xác của validation phụ thuộc cách ứng dụng xác định phiên bản hiện hành.

## 6. TTL, loại bỏ, vô hiệu hóa và phiên bản hóa giải quyết các vấn đề khác nhau

| Cơ chế | Trả lời câu hỏi nào? | Giới hạn |
|---|---|---|
| TTL | Sau bao lâu mục không còn được coi là còn hạn? | Không tự đồng bộ mọi thay đổi nguồn; không bảo đảm mục tồn tại tới hết hạn |
| Eviction như LRU | Khi thiếu chỗ, bỏ mục nào? | Không nhận biết thay đổi nghiệp vụ |
| Vô hiệu hóa | Mục nào không nên dùng sau một thay đổi đã biết? | Phải biết đủ các khóa/phạm vi và xử lý được lỗi |
| Phiên bản hóa khóa | Làm sao phân biệt nội dung hoặc định dạng cũ với mới? | Cần nguồn phiên bản đáng tin cậy; khóa cũ vẫn cần được dọn |
| HTTP validation | Bản phản hồi đang giữ có còn khớp biểu diễn hiện hành không? | Không thay cho quy tắc nguồn sự thật và không miễn chi phí kiểm tra |

Một TTL ngắn làm giảm thời gian giữ một bản sao, nhưng có thể tăng tải nguồn. Một TTL dài giảm miss nhưng kéo dài cửa sổ chấp nhận dữ liệu cũ. Không có con số mặc định đúng cho mọi dữ liệu.

**Phiên bản hóa chỉ có ích khi bên đọc biết đúng phiên bản.** Nếu phải đọc cơ sở dữ liệu trên mỗi request để lấy revision, lợi ích còn lại có thể chỉ là tránh dựng một kết quả đắt tiền. Đây có thể là lựa chọn hợp lý, nhưng phải tính đúng chi phí. Đổi phiên bản triển khai ứng dụng không tự đại diện cho mọi thay đổi nội dung trong cơ sở dữ liệu.

### 6.1. Nhiều lớp cache có thể kéo dài tuổi dữ liệu

Xét giả định đơn giản: không có phục vụ dữ liệu stale ngoài thời hạn, không lỗi mạng, không validation sớm và không vô hiệu hóa chủ động.

- `t = 0`: cache dùng chung của ứng dụng giữ danh mục `r7` với TTL 120 giây.
- `t = 1`: nguồn đổi thành `r8`.
- `t = 119`: một cache HTTP đang trống gọi ứng dụng. Ứng dụng vẫn đọc được `r7` còn hạn trong cache của mình và trả phản hồi cho phép HTTP cache fresh thêm 60 giây.
- `t = 120`: mục `r7` trong cache ứng dụng hết hạn.
- Tới trước `t = 179`, cache HTTP trong ví dụ vẫn có thể phục vụ phản hồi `r7` theo chính sách nó đã nhận ở `t = 119`.

Vì vậy không thể kết luận “TTL lớn nhất là 120 giây nên dữ liệu cũ không bao giờ tồn tại quá 120 giây kể từ cập nhật nguồn”, cũng không thể lấy TTL nhỏ nhất là 60 giây làm giới hạn chung. Lớp sau có thể cấp một khoảng freshness mới cho dữ liệu đã có tuổi ở lớp trước.

Khi thiết kế giới hạn độ cũ đầu cuối, cần xem toàn bộ chuỗi. Các lựa chọn gồm truyền thông tin tuổi nguồn thích hợp, rút ngắn thời hạn lớp ngoài theo ngân sách còn lại, phối hợp vô hiệu hóa hoặc không cache nhiều lớp cho dữ liệu cần độ mới cao. HTTP có cơ chế tuổi riêng; không tự bịa header `Age` để thay thế việc tính tuổi đúng của phản hồi HTTP.

### 6.2. Trường hợp cần đọc thấy ngay sau khi ghi

Một người vừa đổi tên hiển thị thường mong nhìn thấy tên mới ngay. Nếu chỉ ghi nguồn rồi để cả cache cục bộ, cache dùng chung và cache HTTP tự hết hạn, giao diện có thể vẫn hiển thị tên cũ.

Cần xác định yêu cầu cụ thể: chỉ người vừa ghi phải thấy ngay, hay tất cả người dùng phải thấy ngay? Từ đó chọn luồng đọc sau ghi, cơ chế cập nhật/vô hiệu hóa và chính sách HTTP tương ứng. Khi cần chắc chắn, đường đọc xác nhận có thể đọc nguồn có thẩm quyền và không cho các lớp cache phục vụ bản cũ. Không hứa nhất quán tức thì nếu chỉ có TTL.

## 7. Chọn cache theo tình huống của ứng dụng Python

| Tình huống | Lựa chọn khởi đầu | Lý do và điều kiện |
|---|---|---|
| CLI phân tích lặp lại cùng một cấu hình theo revision | Cache cục bộ có giới hạn | Không cần mạng; mất cache khi CLI kết thúc là chấp nhận được |
| API 4 worker đọc cùng một bảng nhãn công khai | Cache dùng chung của ứng dụng | Giảm truy vấn lặp giữa worker; vẫn cần TTL/phiên bản và xử lý backend lỗi |
| Tệp tĩnh có URL chứa phiên bản nội dung | Cache HTTP | Có thể tái sử dụng trước khi tới ứng dụng; phải đổi URL khi nội dung đổi và chọn chính sách phù hợp |
| Danh mục công khai giống nhau cho mọi người, chấp nhận cũ ngắn | Có thể kết hợp cache dùng chung và HTTP | Chỉ kết hợp khi có ngân sách độ cũ đầu cuối và khóa biến thể đúng |
| Phản hồi hồ sơ riêng của một tài khoản | Chính sách HTTP riêng tư rõ ràng; ưu tiên không lưu với dữ liệu nhạy cảm | Không dùng cache công khai; cache bên trong, nếu có, phải giữ đúng ranh giới quyền |
| Kiểm tra tồn kho tại bước xác nhận mua | Đọc/ghi nguồn có thẩm quyền theo giao dịch | Bản cache dùng để hiển thị tham khảo không được quyết định thay nguồn tại bước cam kết |
| Phiên đăng nhập phải tồn tại qua nhiều worker | Kho trạng thái phiên có chính sách phù hợp | Không để trạng thái chỉ nằm trong dictionary của một worker |

Các lựa chọn là điểm bắt đầu thiết kế, không phải công thức bắt buộc gắn một backend cho mọi dự án. Nếu một truy vấn đã nhanh và lưu lượng thấp, thêm cache có thể làm hệ thống phức tạp hơn mà không giảm đáng kể thời gian phản hồi.

### 7.1. Đường biên riêng tư cần nhất quán ở mọi lớp

Một phản hồi đã được phân loại là riêng tư không trở thành công khai chỉ vì dữ liệu được lấy từ một cache dùng chung nội bộ. Ngược lại, `Cache-Control: no-store` ở HTTP không ngăn mã Python ghi nội dung vào dictionary, log hay backend cache khác.

Với mỗi lớp, cần xác định riêng:

- Ai có quyền đọc và ghi?
- Khóa có tách tenant, người dùng hoặc biến thể cần thiết không?
- Có lưu dữ liệu nhạy cảm không, và có thực sự cần lưu không?
- Có giới hạn dung lượng, thời gian lưu và quyền truy cập vận hành không?
- Khi quyền thay đổi, luồng đọc có kiểm tra lại hay dùng một quyết định cũ?

Cache chỉ phục vụ kết quả sau khi yêu cầu đã được đặt vào đúng phạm vi được phép. Không lưu một phản hồi cá nhân bằng khóa chỉ chứa đường dẫn rồi cho mọi người gọi cùng đường dẫn đọc lại.

### 7.2. Đo lường lợi ích và chi phí

Các số liệu hữu ích gồm hit/miss/expired/error, thời gian đọc cache, thời gian đọc nguồn, kích thước dữ liệu, số mục bị loại bỏ và độ cũ quan sát được. Có thể tính:

```text
hit rate = số hit / (số hit + số miss)
```

Cần định nghĩa rõ expired được tính vào miss hay được trình bày riêng, và không che lỗi backend bằng cách gộp mọi thứ vào miss. Hit rate tổng giữa worker nên tính từ tổng số hit và tổng số lần đọc tương ứng, không lấy trung bình đơn giản các tỷ lệ khi lưu lượng mỗi worker khác nhau.

Ví dụ, worker A có 90 hit trong 100 lần đọc, worker B có 1 hit trong 10 lần đọc. Tỷ lệ tổng là `91 / 110`, xấp xỉ `82,7%`, không phải trung bình `50%` của `90%` và `10%`.

Hit rate cao vẫn có thể không đáng giá nếu dữ liệu cũ quá mức, kết quả quá lớn hoặc truy cập backend cache chậm gần bằng nguồn. Cần xem độ trễ đầu cuối, đặc biệt ở nhóm yêu cầu chậm, tải nguồn và tính đúng đắn của kết quả.

Khi nhiều yêu cầu cùng gặp miss cho một khóa, nguồn có thể nhận công việc lặp lại. Đây là hiện tượng cần quản lý bằng giới hạn đồng thời, phối hợp xây dựng lại và chính sách tải phù hợp. Cache dùng chung không tự bảo đảm chỉ một worker thực hiện phép tính. Trong bài này chỉ nhận diện yêu cầu thiết kế, không xây dựng một cơ chế khóa phân tán.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng biến global rồi mong B hit sau khi A vừa ghi. | Mỗi worker có không gian tiến trình riêng; B vẫn phải dựng lại dữ liệu. | Chấp nhận cache riêng nếu phù hợp, hoặc thiết kế backend dùng chung; không tăng số worker để “chia sẻ” dictionary. |
| Coi `lru_cache(maxsize=128)` là còn hạn 128 giây. | `maxsize` đếm mục, không đo thời gian; dữ liệu nguồn đổi vẫn có thể trả bản cũ. | Dùng khóa revision bất biến hoặc cache có TTL riêng theo ngân sách độ cũ; đặt giới hạn mục độc lập với TTL. |
| Cho rằng backend chung luôn trả dữ liệu mới nhất. | Chia sẻ không đồng nghĩa nhất quán; bản cũ có thể vẫn còn TTL. | Ghi nguồn trước rồi phối hợp vô hiệu hóa/đổi revision; đường cam kết cần dữ liệu hiện hành thì đọc nguồn có thẩm quyền. |
| Gọi `cache_clear()` ở A để làm mới B. | Thao tác chỉ tác động đối tượng hàm trong A; các worker còn giữ bản riêng. | Dùng phiên bản nội dung mà mọi worker nhận biết hoặc cơ chế vô hiệu hóa có phối hợp; không hứa xóa toàn hệ thống bằng một lệnh cục bộ. |
| Dùng `no-cache` với ý định cấm lưu. | Chỉ thị này cho phép lưu nhưng buộc validation trước khi dùng lại; bản sao vẫn có thể tồn tại. | Khi yêu cầu là không lưu ở cache HTTP, chọn `no-store` và rà chính sách cache nội bộ riêng. |
| Dùng `private` thay cho `no-store`. | `private` cấm cache dùng chung lưu nhưng cache riêng vẫn có thể lưu dữ liệu nhạy cảm. | Phân biệt “chỉ cache riêng” với “không lưu”; trường hợp thứ hai dùng `no-store` theo yêu cầu dữ liệu. |
| Dùng `Vary` thay kiểm soát truy cập. | Nó chỉ phân biệt biến thể header; không xác thực người gọi hoặc cấp quyền. | Kiểm tra quyền hiện hành trước cache nội bộ và đặt chính sách HTTP riêng tư phù hợp; chỉ dùng `Vary` cho chiều biến thể cần thiết. |
| Xem `304` là không gọi máy chủ và không tốn truy vấn. | Validation đã cần trao đổi với nguồn; ứng dụng có thể còn phải đọc dữ liệu để tính validator. | Tách số lần validation, chi phí dựng biểu diễn và byte truyền; chỉ kết luận phần chi phí thật sự đã giảm. |
| Đổi revision liên tục mà không dọn khóa cũ. | Phiên bản hóa không loại bỏ bản cũ; số mục và bộ nhớ có thể tăng. | Kết hợp TTL, giới hạn dung lượng và chính sách loại bỏ; không coi namespace có phiên bản là cơ chế thu gom. |
| Tắt cache HTTP rồi cho rằng không còn bản sao. | Dictionary, backend nội bộ và log nằm ngoài điều khiển của header HTTP. | Rà từng lớp lưu trữ, giảm dữ liệu nhạy cảm được lưu và thiết lập thời hạn, quyền truy cập riêng cho từng lớp. |
| Cache lỗi thì luôn trả bản cũ cho mọi chức năng. | Quy tắc độ mới và riêng tư có thể không cho phép; quyết định giao dịch có thể dựa trên trạng thái lỗi thời. | Xác định chính sách lỗi theo chức năng: đọc nguồn với timeout/giới hạn tải, giảm phần không thiết yếu hoặc trả lỗi có kiểm soát; chỉ dùng bản cũ khi được phép rõ ràng. |

## Bài thực hành

Chỉ dùng các giả định trong từng bài, trả lời bằng bảng hoặc giải thích ngắn. Không gửi yêu cầu mạng, chạy chương trình hay vận hành một dịch vụ thật. Các bài đi từ nhận diện phạm vi, khóa và TTL đến chọn chính sách, phân tích nhiều lớp và thiết kế ranh giới trạng thái.

### Bài 1: Xác định phạm vi

Một API Python có hai worker A và B. Mỗi worker dùng một hàm được trang trí `lru_cache`. A đã đọc nhãn `("r7", "vi")`; B chưa đọc. Sau đó B nhận cùng yêu cầu.

1. B có chắc chắn hit không?
2. Nếu A gọi `cache_clear()`, cache của B có tự bị xóa không?
3. Nếu cần hai worker dùng chung kết quả, phải thay đổi loại phạm vi lưu trữ nào?

### Bài 2: Xác định khóa thiếu

Một ứng dụng giả lập có hai cửa hàng `shop-a`, `shop-b` và hai ngôn ngữ `vi`, `en`. Tên nhóm hàng phụ thuộc cả cửa hàng và ngôn ngữ. Mã hiện tại dùng khóa `("categories", revision)`.

1. Khóa thiếu những chiều nào?
2. Phiên bản định dạng có cùng vai trò với revision nội dung không?
3. Có nên đưa token đăng nhập thô vào khóa để phân biệt người dùng không?

### Bài 3: Đọc fixture TTL

Dùng đúng `OfflineTTLStore` trong bài. Tại giây 0 lưu khóa K với TTL 30 giây và giá trị tuple rỗng `()`. Đọc tại giây 10, 29 và 30. Không có thao tác ghi nào khác.

1. Những lần đọc nào còn hạn?
2. Tuple rỗng có phải miss không?
3. Lần đọc tại giây 29 có kéo dài hạn tới giây 59 không?

### Bài 4: Chọn chính sách HTTP

Ghép các mục đích sau với chính sách minh họa phù hợp, đồng thời nêu một giới hạn của lựa chọn:

- A. Danh mục thực sự công khai, cache dùng chung được giữ fresh 20 giây, cache riêng được giữ fresh 60 giây.
- B. Nội dung riêng được phép lưu trong cache riêng nhưng phải kiểm tra lại trước mỗi lần dùng lại.
- C. Nội dung rất nhạy cảm mà ứng dụng không muốn cache HTTP lưu.

Các chính sách:

```http
1. Cache-Control: private, no-cache
2. Cache-Control: no-store
3. Cache-Control: public, max-age=60, s-maxage=20
```

### Bài 5: Độ cũ qua hai lớp

Dùng đúng dòng thời gian ở mục 6.1: cache ứng dụng được điền tại giây 0, TTL 120; nguồn cập nhật tại giây 1; cache HTTP được điền từ ứng dụng tại giây 119 và có freshness 60 giây. Bỏ qua các cơ chế làm mới khác.

1. Tại giây 150, cache ứng dụng đã hết hạn bản cũ chưa?
2. Tại giây 150, cache HTTP còn có thể trả `r7` không?
3. Vì sao TTL 120 giây không phải bảo đảm độ cũ tối đa đầu cuối trong trường hợp này?

### Bài 6: Cache hay trạng thái?

Một backend hiện có hai namespace: kết quả thống kê có thể tính lại và dữ liệu phiên đăng nhập chỉ tồn tại ở backend đó. Một người đề xuất áp dụng cùng một chính sách “đầy thì loại mục ít dùng nhất” cho toàn bộ dữ liệu.

Hãy phân loại hai namespace, nêu hệ quả khi bị loại và đề xuất ranh giới quản lý phù hợp. Không cần lựa chọn sản phẩm lưu trữ cụ thể.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>


**Bài 1.** B không được bảo đảm hit vì có cache riêng. `cache_clear()` trong A không tự xóa B. Muốn chia sẻ kết quả phải có cache dùng chung hoặc một cơ chế chia sẻ được thiết kế rõ; đổi số worker hoặc thêm biến global không đủ.

**Bài 2.** Cần ít nhất cửa hàng và ngôn ngữ, ngoài revision nội dung; có thể thêm namespace và phiên bản định dạng để quản lý hợp đồng giá trị. Phiên bản định dạng phản ánh cấu trúc, revision phản ánh nội dung. Không đưa token thô vào khóa. Nếu nội dung còn phụ thuộc người dùng/quyền, phải thiết kế phạm vi đó riêng, và vẫn kiểm tra quyền hiện hành.

**Bài 3.** Các lần đọc tại giây 10 và 29 còn hạn; giây 30 là hết hạn theo phép so sánh `>=`. Tuple rỗng là hit hợp lệ. Đọc không gia hạn TTL trong fixture này.

**Bài 4.** A ghép 3, B ghép 1, C ghép 2. A chỉ đúng khi nội dung thật sự công khai và khai báo đầy đủ biến thể; thời gian fresh không buộc cache giữ mục. B không ngăn lưu ở cache riêng. C không tự xóa các bản đã lưu trước đó và không kiểm soát cache nội bộ của ứng dụng.

**Bài 5.** Tại giây 150, mục cũ ở cache ứng dụng đã quá hạn, nhưng cache HTTP vẫn có thể dùng phản hồi đã lấy tại giây 119 vì chưa tới giây 179. Lớp HTTP đã nhận một khoảng freshness mới cho dữ liệu vốn đã cũ. Phải quản lý ngân sách độ cũ trên cả chuỗi.

**Bài 6.** Thống kê là cache nếu có thể xây dựng lại từ nguồn đáng tin cậy. Phiên đăng nhập là trạng thái có quy tắc hết hạn và thu hồi riêng trong giả định đề bài. Mất thống kê chủ yếu gây tính lại; mất phiên có thể đăng xuất người dùng hoặc gián đoạn luồng nghiệp vụ. Cần tách namespace, hạn mức và chính sách loại bỏ; với trạng thái quan trọng còn phải xác định yêu cầu sẵn sàng và phục hồi, thay vì kế thừa chính sách của cache có thể bỏ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thể gọi một CDN là “cache HTTP dùng chung” nhưng không coi nó là backend key-value mà mã Python trực tiếp sử dụng?
2. Một hit có tự chứng minh người gọi được phép xem kết quả và dữ liệu là mới nhất không? Vì sao?
3. Hai luồng đồng thời cùng miss trên một hàm `lru_cache` có được bảo đảm chỉ tính kết quả một lần không?
4. Khi nào `ETag` không làm giảm đáng kể truy vấn nguồn, dù máy chủ có thể trả `304`?
5. Vì sao tỷ lệ hit tổng phải tính từ tổng số hit và số lượt đọc, thay vì trung bình tỷ lệ của từng worker?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. “Dùng chung” mô tả phạm vi, còn “HTTP” mô tả giao thức tái sử dụng phản hồi. CDN xử lý biểu diễn HTTP theo URI, header và chính sách; backend key-value nội bộ dùng khóa/hợp đồng do mã ứng dụng đặt. Hai trục không loại trừ nhau nhưng không thay thế nhau.
2. Không. Hit chỉ cho biết có mục phù hợp với phép tra và chính sách cache; quyền hiện hành phải được kiểm tra riêng, còn độ mới phụ thuộc nguồn, TTL và phiên bản. Bản sao còn hạn vẫn có thể cũ so với nguồn.
3. Không. Sự an toàn của cấu trúc cache giữa luồng không đồng nghĩa gộp các phép tính đang đồng thời gặp miss. Nếu chi phí dựng lại lớn, cần thiết kế giới hạn/phối hợp công việc riêng thay vì suy ra bảo đảm “đúng một lần”.
4. Khi ứng dụng vẫn cần truy vấn nguồn và dựng biểu diễn để tính validator hiện hành. `304` lúc ấy tiết kiệm truyền nội dung, nhưng không mặc nhiên bỏ truy vấn hoặc CPU; phải đo từng phần chi phí.
5. Mỗi worker có thể có lưu lượng khác nhau nên phải dùng trọng số theo số lượt đọc. Với A là 90/100 và B là 1/10 trong bài, tỷ lệ chung là 91/110, khoảng 82,7%, không phải 50%; cần giữ định nghĩa miss/expired/error nhất quán.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định nguồn sự thật và chỉ cache dữ liệu có thể tái tạo mà không mất trạng thái nghiệp vụ.
- [ ] Ghi rõ phạm vi từng lớp: tiến trình, backend dùng chung, cache HTTP riêng hay dùng chung.
- [ ] Khóa có đủ chiều thay đổi kết quả và phiên bản định dạng/nội dung cần thiết, không chứa bí mật thô.
- [ ] Giới hạn tập đầu vào, số mục và kích thước giá trị; có chính sách dọn mục hết hạn/khóa phiên bản cũ.
- [ ] Nêu TTL cố định hay gia hạn theo đọc và kết quả tại đúng biên hết hạn; phân biệt tuple rỗng với miss.
- [ ] Kiểm tra quyền hiện hành trước khi dùng cache nội bộ; không xem `Vary` hoặc định danh trong khóa là cấp quyền.
- [ ] Chính sách `public`, `private`, `no-cache`, `no-store` khớp mức riêng tư, và biến thể HTTP khớp biểu diễn thật.
- [ ] Validator đổi đúng theo biểu diễn hiện hành; tách freshness với validation và tính ngân sách độ cũ qua mọi lớp.
- [ ] Chính sách cache lỗi có timeout/giới hạn tải hoặc lỗi có kiểm soát; không mặc định dùng bản cũ cho quyết định giao dịch.
- [ ] Tách hit/miss/expired/error khi đo; tổng hợp tỷ lệ đúng trọng số và không xem hit rate là bằng chứng tính đúng đắn.

## Tổng kết: bắt đầu từ phạm vi, rồi mới chọn backend


- Chọn **cache cục bộ** để tránh công việc lặp trong cùng tiến trình khi không cần chia sẻ tức thì và có thể giới hạn bộ nhớ.
- Chọn **cache dùng chung của ứng dụng** khi nhiều worker cần tái sử dụng dữ liệu, chấp nhận quản lý mạng, định dạng, TTL và tính nhất quán.
- Chọn **cache HTTP** khi muốn tái sử dụng biểu diễn ở trình duyệt hoặc thành phần trung gian, với chính sách công khai/riêng tư, biến thể, freshness và validation rõ ràng.

Trước khi chấp nhận một thiết kế, hãy diễn đạt được bằng một câu đầy đủ: **“Ai được tái sử dụng dữ liệu nào, với khóa nào, cũ tối đa theo yêu cầu nào, và hệ thống làm gì khi cache mất hoặc sai phiên bản?”** Nếu chưa trả lời được, thêm cache có thể chỉ chuyển chi phí hiệu năng thành chi phí sửa tính đúng đắn.

## Tài liệu tham khảo

- [Python Standard Library — functools](https://docs.python.org/3/library/functools.html): Tra mục `lru_cache` về giới hạn số mục, đối số làm khóa, thống kê và xóa cache, lưu ý luồng và hàm không thích hợp để cache.
- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Tra cache riêng/dùng chung, freshness, tuổi phản hồi, validation, `Vary` và các chỉ thị `Cache-Control`.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra validator `ETag`, yêu cầu có điều kiện `If-None-Match` và ý nghĩa phản hồi `304 Not Modified`.
