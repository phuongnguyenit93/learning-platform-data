# Thiết kế cache key, namespace và thời gian hết hạn

> **Trọng tâm bài học:** Thiết kế key và namespace để mỗi entry chỉ được tái sử dụng trong đúng phạm vi dữ liệu và đúng biến thể hiển thị. **Nguyên tắc cốt lõi:** Key biểu diễn đầy đủ hợp đồng kết quả, còn TTL giới hạn thời gian phục vụ entry; TTL ngắn không sửa được một key thiếu ngữ cảnh.

## Mục tiêu học tập

- Xác định các đầu vào làm thay đổi kết quả và biểu diễn chúng bằng key có cấu trúc cố định.
- Chuẩn hóa locale, currency nhất quán giữa bộ dựng key và đường đọc dữ liệu nguồn.
- Phân biệt namespace, phiên bản schema và phạm vi truy cập dữ liệu.
- Tính thời điểm hết hạn và đối chiếu TTL tuyệt đối bằng đồng hồ điều khiển được.
- Thiết kế vô hiệu hóa đủ biến thể trong một tenant và nhận diện giới hạn của cache trong tiến trình.

Một cache chỉ hữu ích khi trả lại **đúng dữ liệu cho đúng ngữ cảnh, trong khoảng thời gian ứng dụng chấp nhận được**. Tốc độ truy cập không bù được việc một kết quả dùng nhầm biến thể, dùng nhầm phạm vi dữ liệu hoặc tồn tại lâu hơn mức nghiệp vụ cho phép.

Trong ứng dụng Python, ba quyết định gắn chặt với nhau là:

- **Cache key**: nhận diện chính xác kết quả nào có thể tái sử dụng.
- **Namespace**: phân tách các nhóm key theo ứng dụng, môi trường, chức năng và phiên bản biểu diễn.
- **TTL, time to live**: giới hạn thời gian một bản ghi được phép phục vụ trước khi phải nạp lại hoặc bỏ qua.

Bài học dùng danh mục sản phẩm giả lập, lưu hoàn toàn trong tiến trình Python. Không cần cơ sở dữ liệu, máy chủ cache, tài khoản, mạng hay gói bên ngoài. Các ví dụ chỉ minh họa thiết kế và phép đối chiếu trên dữ liệu tổng hợp; không phải phép đo hiệu năng hay cơ chế phân quyền hoàn chỉnh.

## 1. Xác định chính xác thứ được lưu

Trước khi nghĩ tên key, hãy viết ra hàm tạo kết quả và các đầu vào ảnh hưởng đến nó. Ví dụ, một thẻ sản phẩm hiển thị trong danh mục phụ thuộc vào:

```text
thẻ sản phẩm = f(
    phiên bản biểu diễn,
    đơn vị sở hữu danh mục,
    phạm vi hiển thị,
    mã sản phẩm,
    ngôn ngữ đã chọn,
    tiền tệ đã chọn,
    dữ liệu nguồn hiện tại
)
```

Trong bài này:

- Có hai đơn vị giả lập: `tenant-north` và `tenant-south`.
- Cả hai đều có mã sản phẩm `notebook-01`, nhưng tên và giá có thể khác nhau.
- Thẻ có hai ngôn ngữ `vi-VN`, `en-US` và hai tiền tệ `USD`, `EUR`.
- Chỉ lưu thông tin thuộc danh mục công khai **trong từng tenant**. Không có giá theo người dùng, địa chỉ giao hàng, ưu đãi cá nhân hay thông tin tài khoản.
- Giá là số nguyên theo đơn vị nhỏ nhất của tiền tệ. Cả USD và EUR trong fixture đều dùng đơn vị một phần trăm; `1200` nghĩa là `12.00`, không phải `1200.00`.

“Công khai trong tenant” không có nghĩa là công khai cho tất cả tenant. Mã tenant vẫn là một chiều bắt buộc của key.

### Điều kiện tái sử dụng

Hai yêu cầu chỉ được dùng chung một entry khi chúng có cùng các đầu vào quyết định kết quả, ngoại trừ dữ liệu nguồn có thể thay đổi trong giới hạn độ cũ đã chấp nhận.

Có thể diễn đạt thành bất biến thiết kế:

> Nếu hai yêu cầu tạo cùng key, ứng dụng phải chấp nhận dùng cùng một giá trị cho hai yêu cầu ấy trong thời gian entry còn hiệu lực.

Chiều ngược lại cũng đáng quan tâm: hai yêu cầu tương đương nên tạo cùng key để tránh lưu nhiều bản giống nhau. Tuy nhiên, tính đúng đắn quan trọng hơn việc tận dụng tối đa cache.

TTL không thể sửa một key thiếu ngữ cảnh. Rút TTL từ vài phút xuống vài giây không làm cho một entry thiếu `tenant_id` trở thành đúng.

## 2. Thiết kế key theo hợp đồng cố định

Thay vì ghép tùy ý các đoạn văn bản ở từng nơi gọi, hãy có một bộ dựng key duy nhất. Bộ dựng này thực hiện ba việc:

1. Kiểm tra các trường bắt buộc.
2. Chuẩn hóa đúng những trường mà hợp đồng nghiệp vụ cho phép chuẩn hóa.
3. Trả về cấu trúc có số trường, thứ tự và ý nghĩa cố định.

Cấu trúc dùng xuyên suốt bài:

| Trường | Vai trò | Giá trị minh họa |
|---|---|---|
| `namespace` | Ứng dụng, môi trường và chức năng sở hữu cache | `python-app:fixture:catalog` |
| `schema_version` | Phiên bản hợp đồng của giá trị được lưu | `1` |
| `tenant_id` | Phạm vi sở hữu dữ liệu | `tenant-north` |
| `visibility` | Loại kết quả được phép tái sử dụng | `public-catalog` |
| `product_id` | Định danh thực thể trong tenant | `notebook-01` |
| `locale` | Ngôn ngữ thực sự dùng để dựng giá trị | `vi-VN` |
| `currency` | Tiền tệ thực sự dùng để lấy giá | `USD` |

Trong tiến trình Python, một `dataclass` bất biến có thể làm key trực tiếp. Không bắt buộc biến key thành chuỗi chỉ để lưu vào `dict`.

### Phân biệt định danh và tùy chọn hiển thị

Đối với `tenant_id` và `product_id`, ví dụ giữ nguyên định danh. Không tự động đổi chữ hoa thành chữ thường, bỏ số `0` đầu hay chuyển từ chuỗi sang số. Những phép biến đổi ấy chỉ đúng nếu hệ thống nguồn cũng coi hai dạng là cùng một định danh.

Đối với locale và currency, ví dụ định nghĩa rõ một số dạng đầu vào tương đương:

- `vi_vn` và `vi-VN` cùng được phân giải thành `vi-VN`.
- `usd` và `USD` cùng được phân giải thành `USD`.
- Locale và tiền tệ ngoài tập hỗ trợ bị từ chối, không âm thầm dùng một giá trị khác.

Quan trọng hơn, **giá trị chuẩn hóa được dùng cho cả key lẫn thao tác đọc nguồn**. Không dựng key bằng `USD` nhưng lại tính giá theo một tùy chọn khác ở đường đọc nguồn.

Nếu ứng dụng có lựa chọn tự động như “ngôn ngữ trình duyệt”, hãy phân giải nó thành locale cụ thể trước. Key lưu kết quả phân giải, không chỉ lưu chữ `auto` trong khi kết quả vẫn khác nhau giữa các yêu cầu.

### Chỉ đưa phụ thuộc thực vào key

| Yếu tố | Cách xử lý |
|---|---|
| Tenant quyết định nguồn dữ liệu | Luôn có trong key của ví dụ |
| Locale, currency làm thay đổi thẻ | Có trong key sau chuẩn hóa |
| Request ID, trace ID | Không đưa vào key của kết quả nghiệp vụ |
| Thời điểm hiện tại chỉ để tính hết hạn | Nằm trong metadata của entry, không ghép vào key |
| Người dùng nhưng kết quả không cá nhân hóa | Không thêm tùy tiện, tránh chia nhỏ cache không cần thiết |
| Giá/hiển thị theo từng người dùng | Dùng loại key và phạm vi khác, hoặc không cache kết quả ấy |
| Token, mật khẩu, nội dung nhạy cảm | Không dùng làm đoạn định danh để dễ đọc/log key |

Nếu thêm phân trang, bộ lọc hoặc thứ tự sắp xếp vào tính năng, cần đánh giá lại hợp đồng key. Mọi đầu vào làm thay đổi kết quả đều phải được phân giải và thể hiện một cách nhất quán. Không mở rộng bộ dựng key bằng cách nhận tự do mọi tham số của yêu cầu.

## 3. Namespace phân chia trách nhiệm, không thay thế quyền truy cập

Namespace giúp ứng dụng phân biệt các nhóm entry. Một cấu trúc thường gặp là:

```text
ứng-dụng / môi-trường / chức-năng
```

Phiên bản biểu diễn có thể là một phần namespace hoặc là trường riêng. Trong bài này nó là `schema_version`, nên không cần nhét thêm một bản phiên bản trùng lặp vào `namespace`.

Các quyết định cần thống nhất:

- **Ứng dụng**: chức năng danh mục không vô tình dùng chung entry với chức năng báo cáo.
- **Môi trường**: dữ liệu fixture, kiểm thử và môi trường phục vụ thật không dùng cùng vùng tên.
- **Chức năng**: bộ dựng key của thẻ sản phẩm không dùng thay cho bộ dựng key của kết quả tìm kiếm.
- **Phiên bản biểu diễn**: khi đổi đơn vị, tên trường hoặc ý nghĩa của giá trị, phiên bản mới đọc một vùng key phù hợp với hợp đồng mới.

Namespace nên do mã hoặc cấu hình được kiểm soát của ứng dụng cung cấp, không nhận nguyên dạng từ một trường tùy ý trên yêu cầu. Trong một tiến trình kiểm thử có thể dùng namespace cố định cho fixture. Với kiểm thử song song dùng chung một kho lưu, cần phân tách vùng dữ liệu kiểm thử theo vòng đời thích hợp.

### Phạm vi dữ liệu phải được xác định trước cache lookup

Trong ứng dụng web, tenant và quyền đọc phải được giải quyết từ ngữ cảnh đáng tin cậy của ứng dụng trước khi lấy entry. Khi có cache hit, đường xử lý không được bỏ qua những kiểm tra truy cập vốn cần thiết cho yêu cầu hiện tại.

Ví dụ bên dưới không triển khai đăng nhập, phân quyền hay nhận dữ liệu HTTP. Tham số `tenant_id` mô hình hóa tenant đã được ứng dụng xác định. Key phân tách dữ liệu; nó không chứng minh người gọi được phép đọc dữ liệu đó.

Cũng không coi namespace là ranh giới bảo mật của kho lưu. Quyền truy cập kho, bí mật cấu hình và chính sách ghi log vẫn là những việc độc lập.

### Đổi phiên bản không đồng nghĩa xóa dữ liệu cũ

Nếu đổi từ schema `1` sang schema `2`, mã mới có thể ngừng đọc key cũ. Các entry cũ vẫn chiếm bộ nhớ cho tới khi hết hạn, bị loại bỏ hoặc được dọn theo chính sách của kho.

Không tăng phiên bản theo mọi lần đọc hoặc mọi lần triển khai nếu hợp đồng không đổi. Làm vậy tạo nhiều nhóm entry ngắn hạn và giảm khả năng tái sử dụng mà không thêm tính đúng đắn. Ngược lại, nếu thay đổi cách diễn giải giá trị, chẳng hạn từ số nguyên theo đơn vị nhỏ nhất sang một kiểu giá mới, cần có chiến lược tương thích rõ ràng thay vì tiếp tục dùng nguyên key cũ.

## 4. TTL là cam kết về độ cũ, không chỉ là con số cấu hình

Với TTL tuyệt đối, thời điểm hết hạn là:

```text
expires_at = thời_điểm_lưu_entry + ttl_seconds
```

Entry chỉ còn hiệu lực khi:

```text
thời_điểm_hiện_tại < expires_at
```

Tại đúng `expires_at`, entry đã hết hạn. Quy tắc biên này phải giống nhau ở mã và phép kiểm tra.

### Chọn TTL từ nghiệp vụ

Bắt đầu bằng câu hỏi: “Nếu nguồn vừa đổi, người đọc được phép nhìn thấy giá trị cũ bao lâu?” Sau đó mới xem xét tần suất truy cập và chi phí nạp lại.

| Loại thông tin | Cách cân nhắc TTL |
|---|---|
| Thẻ danh mục hiển thị | Có thể chấp nhận một cửa sổ cập nhật ngắn, cần thống nhất với sản phẩm |
| Văn bản tham chiếu ít đổi | Có thể dùng TTL dài hơn nếu có cách cập nhật khi cần |
| Kết quả tốn công tổng hợp | Cân bằng chi phí tính lại và độ cũ cho phép |
| Giá trị quyết định giao dịch hiện tại | Đọc/kiểm tra lại nguồn có thẩm quyền, không chỉ dựa vào bản hiển thị đã cache |
| Kết quả không tồn tại | Nếu cache, thường cần chính sách riêng để bản ghi mới sớm xuất hiện |

TTL `30` giây trong mã chỉ là tham số fixture để nhìn rõ vòng đời. Nó không phải khuyến nghị chung cho mọi giá bán hay mọi hệ thống Python.

### TTL tuyệt đối và TTL trượt

- **TTL tuyệt đối**: lượt đọc không thay đổi thời điểm hết hạn. Một entry được ghi lúc `0`, TTL `30`, vẫn hết hạn lúc `30` dù vừa được đọc ở giây `29`.
- **TTL trượt**: mỗi lượt đọc có thể kéo dài thời gian sống. Cách này hợp với một số trạng thái dựa trên thời gian không hoạt động, nhưng một entry được đọc liên tục có thể không được làm mới trong thời gian dài nếu thiếu giới hạn tuổi tối đa riêng.

Ví dụ chỉ dùng TTL tuyệt đối. Không cập nhật `expires_at` trong `get()`.

### TTL không bao trùm mọi nguồn gây cũ

Trong fixture, đọc nguồn là tức thời theo mô hình. Trong hệ thống thực, tuổi dữ liệu có thể gồm thời gian đọc nguồn, độ trễ bản sao, hàng đợi tác vụ và các tầng cache khác. Đặt TTL `30` giây sau khi một thao tác nạp chậm hoàn tất không tự đảm bảo dữ liệu mới hơn `30` giây so với nguồn gốc.

Nếu phải có giới hạn tuổi dữ liệu nghiêm ngặt, cần xét cả thời điểm dữ liệu nguồn được quan sát và đường cập nhật, thay vì chỉ xem thời điểm ghi entry. TTL của một tầng không phải tổng giới hạn độ cũ của toàn bộ hệ thống.

### Dùng đồng hồ phù hợp

Để đo thời lượng bên trong một tiến trình, `time.monotonic()` phù hợp hơn đồng hồ lịch: ứng dụng dùng chênh lệch thời gian, không cần ngày tháng. Không lưu giá trị monotonic ra cơ sở dữ liệu để so sánh giữa các máy hoặc khôi phục sau khi khởi động lại.

Trong phép kiểm tra, thay đồng hồ bằng một đối tượng có thể điều khiển. Nhờ đó có thể kiểm tra điểm hết hạn mà không dùng `sleep()` và không phụ thuộc tốc độ máy.

Quy ước của cache minh họa:

- TTL dương, hữu hạn: lưu entry.
- TTL bằng `0`: không giữ entry, đồng thời bỏ entry cũ của cùng key nếu có.
- TTL âm hoặc không hữu hạn: báo lỗi cấu hình/đầu vào.
- Cache miss trả về `None`. Vì vậy cache này chỉ lưu `ProductCard`, không dùng `None` làm giá trị hợp lệ.

Đây là quy ước của lớp bên dưới. Không suy ra rằng mọi thư viện hay dịch vụ cache cũng diễn giải TTL bằng `0` như vậy.

## 5. Sản phẩm mẫu: cache thẻ danh mục trong bộ nhớ

Các khối Python ở mục này và mục kế tiếp có thể ghép theo thứ tự thành một ví dụ độc lập. Mã dùng thư viện chuẩn và cú pháp Python 3.10 trở lên. Dữ liệu là fixture tổng hợp; không có lệnh gọi mạng hay thao tác trên môi trường đang phục vụ người dùng.

**Kịch bản đầu-cuối:** Hai tenant cùng có sản phẩm `notebook-01`; phía Bắc có giá USD `1200`, phía Nam có giá USD `900`. Đầu vào đọc gồm tenant đã xác định, mã sản phẩm, locale và currency. Sản phẩm đầu ra là bộ dựng key, cache TTL, nguồn fixture và hàm `read_product_card()` trả về `ProductCard`; các phép đối chiếu ở mục 6 chỉ rõ thẻ nào được trả, lúc nào hit/miss và những entry nào bị vô hiệu hóa.

Ba lựa chọn thiết kế gắn với đầu ra này:

1. **Key bất biến, có trường cố định:** Tenant, locale và currency phân biệt các thẻ khác nhau; namespace và schema được ứng dụng ấn định nên nơi gọi không tự chọn một hợp đồng khác.
2. **Một đường chuẩn hóa:** Cùng key chuẩn được dùng cho lookup và đọc fixture, tránh ghi một kiểu giá dưới key của kiểu khác.
3. **TTL tuyệt đối với đồng hồ được truyền vào:** Lượt đọc không gia hạn; phép đối chiếu tại giây `30` có kết quả xác định mà không cần chờ thời gian thật.

**Nhánh ngoại lệ:** Sản phẩm không có trong fixture phát sinh `LookupError` trước bước ghi cache, thay vì lưu lỗi như một thẻ hợp lệ. **Trường hợp biên:** Tại đúng hạn, entry trở thành miss; TTL bằng `0` bỏ entry cùng key theo quy ước riêng của lớp này.

### Kiểu key và bộ dựng key

```python
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from typing import Callable


NAMESPACE = "python-app:fixture:catalog"
SCHEMA_VERSION = 1
VISIBILITY = "public-catalog"
PRODUCT_CARD_TTL_SECONDS = 30.0

LOCALES = {
    "vi-vn": "vi-VN",
    "en-us": "en-US",
}
CURRENCIES = frozenset({"USD", "EUR"})


@dataclass(frozen=True, slots=True)
class ProductCardKey:
    namespace: str
    schema_version: int
    tenant_id: str
    visibility: str
    product_id: str
    locale: str
    currency: str


def require_identifier(value: str, field: str) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise ValueError(f"{field} phải là định danh chuỗi không rỗng")
    return value


def make_product_card_key(
    *,
    tenant_id: str,
    product_id: str,
    locale: str,
    currency: str,
) -> ProductCardKey:
    tenant = require_identifier(tenant_id, "tenant_id")
    product = require_identifier(product_id, "product_id")
    if type(locale) is not str or type(currency) is not str:
        raise ValueError("locale và currency phải là chuỗi")

    normalized_locale = LOCALES.get(locale.strip().replace("_", "-").lower())
    normalized_currency = currency.strip().upper()
    if normalized_locale is None:
        raise ValueError("Locale không thuộc tập hỗ trợ")
    if normalized_currency not in CURRENCIES:
        raise ValueError("Tiền tệ không thuộc tập hỗ trợ")

    return ProductCardKey(
        namespace=NAMESPACE,
        schema_version=SCHEMA_VERSION,
        tenant_id=tenant,
        visibility=VISIBILITY,
        product_id=product,
        locale=normalized_locale,
        currency=normalized_currency,
    )
```

`frozen=True` giúp không thay đổi trường của key sau khi dùng làm khóa từ điển. Mọi trường ở đây là chuỗi hoặc số nguyên bất biến. Kiểu chú thích không tự kiểm tra đầu vào lúc chạy; vì thế bộ dựng vẫn kiểm tra những điều kiện hợp đồng cần thiết.

Ứng dụng thống nhất tạo key qua `make_product_card_key()`. Không để mỗi route, lệnh CLI hoặc tác vụ nền tự chọn namespace, phiên bản và các trường theo cách riêng.

Nếu sau này cần biểu diễn key dưới dạng văn bản, hãy dùng một phép tuần tự hóa có cấu trúc và thứ tự cố định. Không dựa vào `hash(key)` của Python làm định danh bền vững: giá trị hash không phải hợp đồng lưu trữ giữa các tiến trình. Cũng không cần chứa nguyên văn dữ liệu nhạy cảm chỉ để tiện quan sát key.

### Entry và cache TTL tối giản

```python
@dataclass(frozen=True, slots=True)
class ProductCard:
    product_id: str
    title: str
    amount_minor: int
    currency: str
    locale: str


@dataclass(frozen=True, slots=True)
class CacheEntry:
    value: ProductCard
    expires_at: float


class ProductCardCache:
    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        self._entries: dict[ProductCardKey, CacheEntry] = {}

    def get(self, key: ProductCardKey) -> ProductCard | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        if self._clock() >= entry.expires_at:
            del self._entries[key]
            return None
        return entry.value

    def set(
        self,
        key: ProductCardKey,
        value: ProductCard,
        *,
        ttl_seconds: float,
    ) -> None:
        if not isfinite(ttl_seconds) or ttl_seconds < 0:
            raise ValueError("TTL phải hữu hạn và không âm")
        if ttl_seconds == 0:
            self._entries.pop(key, None)
            return
        self._entries[key] = CacheEntry(
            value=value,
            expires_at=self._clock() + ttl_seconds,
        )

    def delete(self, key: ProductCardKey) -> None:
        self._entries.pop(key, None)

    def invalidate_product(self, *, tenant_id: str, product_id: str) -> int:
        keys = [
            key
            for key in self._entries
            if key.namespace == NAMESPACE
            and key.schema_version == SCHEMA_VERSION
            and key.visibility == VISIBILITY
            and key.tenant_id == tenant_id
            and key.product_id == product_id
        ]
        for key in keys:
            del self._entries[key]
        return len(keys)
```

Cache này xóa entry hết hạn khi entry ấy được đọc. Đây là **lazy expiration**, không phải một bộ dọn rác chạy nền. Entry hết hạn nhưng chưa được đọc có thể vẫn nằm trong từ điển.

`ProductCard` cũng bất biến và chỉ chứa giá trị bất biến. Như vậy một đoạn mã nhận cache hit không vô tình sửa đối tượng rồi ảnh hưởng đến các lượt đọc sau. Nếu lưu `dict` hoặc `list` có thể thay đổi, cần có chính sách sao chép hoặc bất biến phù hợp; `frozen=True` trên lớp bao ngoài không tự làm bất biến các đối tượng lồng bên trong.

`invalidate_product()` duyệt các key của fixture nhỏ để bỏ mọi biến thể ngôn ngữ và tiền tệ của một sản phẩm trong đúng tenant. Đây không phải hướng dẫn quét toàn bộ một kho cache lớn khi mỗi sản phẩm thay đổi. Với quy mô khác cần cơ chế theo dõi nhóm key, phiên bản dữ liệu hoặc cơ chế vô hiệu hóa phù hợp.

### Nguồn giả lập và đường đọc cache-aside

```python
@dataclass(frozen=True, slots=True)
class FixtureRecord:
    title_vi: str
    title_en: str
    usd_minor: int
    eur_minor: int


FIXTURES: dict[tuple[str, str], FixtureRecord] = {
    ("tenant-north", "notebook-01"): FixtureRecord(
        title_vi="Sổ tay miền Bắc",
        title_en="North notebook",
        usd_minor=1200,
        eur_minor=1100,
    ),
    ("tenant-south", "notebook-01"): FixtureRecord(
        title_vi="Sổ tay miền Nam",
        title_en="South notebook",
        usd_minor=900,
        eur_minor=850,
    ),
}


def load_product_card(key: ProductCardKey) -> ProductCard:
    record = FIXTURES.get((key.tenant_id, key.product_id))
    if record is None:
        raise LookupError("Không có sản phẩm trong fixture của tenant này")

    title = record.title_vi if key.locale == "vi-VN" else record.title_en
    amount = record.usd_minor if key.currency == "USD" else record.eur_minor
    return ProductCard(
        product_id=key.product_id,
        title=title,
        amount_minor=amount,
        currency=key.currency,
        locale=key.locale,
    )


def read_product_card(
    cache: ProductCardCache,
    *,
    tenant_id: str,
    product_id: str,
    locale: str,
    currency: str,
) -> ProductCard:
    # tenant_id đại diện cho ngữ cảnh đã được ứng dụng xác định.
    key = make_product_card_key(
        tenant_id=tenant_id,
        product_id=product_id,
        locale=locale,
        currency=currency,
    )
    cached = cache.get(key)
    if cached is not None:
        return cached

    card = load_product_card(key)
    cache.set(key, card, ttl_seconds=PRODUCT_CARD_TTL_SECONDS)
    return card
```

Trình tự cache-aside ở đây là:

```mermaid
flowchart TD
    A["Ngữ cảnh tenant đã xác định"] --> B["Dựng key và chuẩn hóa tùy chọn"]
    B --> C{"Có entry còn hạn?"}
    C -->|Có| G["Trả ProductCard"]
    C -->|Không| D["Đọc fixture bằng các chiều của key"]
    D --> E{"Có sản phẩm?"}
    E -->|Có| F["Lưu thẻ với TTL tuyệt đối"]
    F --> G
    E -->|Không| H["Phát sinh LookupError, không ghi cache"]
```

Không đưa lỗi đọc nguồn vào cache dưới dạng một thẻ bình thường. Nếu không có sản phẩm, ví dụ phát sinh `LookupError` và không lưu entry. Nếu bổ sung negative caching, cần một kiểu giá trị phân biệt “không tồn tại” với cache miss và với lỗi tạm thời, cùng TTL riêng phù hợp.

## 6. Đối chiếu bằng đồng hồ và dữ liệu fixture

Không cần chờ thời gian thật để xem TTL. Đồng hồ bên dưới chỉ phục vụ đối chiếu trong tiến trình:

```python
class ManualClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        if not isfinite(seconds) or seconds < 0:
            raise ValueError("Chỉ tiến thời gian một khoảng hữu hạn không âm")
        self.now += seconds
```

### Phân tách các biến thể hợp lệ

```python
north_vi_usd = make_product_card_key(
    tenant_id="tenant-north",
    product_id="notebook-01",
    locale="vi-VN",
    currency="USD",
)
south_vi_usd = make_product_card_key(
    tenant_id="tenant-south",
    product_id="notebook-01",
    locale="vi-VN",
    currency="USD",
)
north_en_usd = make_product_card_key(
    tenant_id="tenant-north",
    product_id="notebook-01",
    locale="en-US",
    currency="USD",
)
north_vi_eur = make_product_card_key(
    tenant_id="tenant-north",
    product_id="notebook-01",
    locale="vi-VN",
    currency="EUR",
)
assert len({north_vi_usd, south_vi_usd, north_en_usd, north_vi_eur}) == 4

normalized = make_product_card_key(
    tenant_id="tenant-north",
    product_id="notebook-01",
    locale="vi_vn",
    currency="usd",
)
assert normalized == north_vi_usd

clock = ManualClock()
cache = ProductCardCache(clock=clock)
common = {
    "product_id": "notebook-01",
    "locale": "vi-VN",
    "currency": "USD",
}
north = read_product_card(cache, tenant_id="tenant-north", **common)
south = read_product_card(cache, tenant_id="tenant-south", **common)
assert north.title == "Sổ tay miền Bắc"
assert north.amount_minor == 1200
assert south.title == "Sổ tay miền Nam"
assert south.amount_minor == 900
assert cache.get(north_en_usd) is None
assert cache.get(north_vi_eur) is None
```

Bốn key khác nhau vì có ít nhất một chiều làm thay đổi giá trị. Hai cách viết locale/currency đã được hợp đồng coi là tương đương thì dùng chung key. Hai key chưa được nạp vẫn là miss; có sẵn biến thể tiếng Việt/USD không có nghĩa biến thể tiếng Anh hoặc EUR đã có.

### Kiểm tra điểm biên của TTL và việc không gia hạn khi đọc

```python
assert cache.get(north_vi_usd) == north
clock.advance(29)
assert cache.get(north_vi_usd) == north
clock.advance(1)
assert cache.get(north_vi_usd) is None

# Entry mới được lưu tại t=30, nên hết hạn tại t=40.
cache.set(north_vi_usd, north, ttl_seconds=10)
clock.advance(9)
assert cache.get(north_vi_usd) == north
clock.advance(1)
assert cache.get(north_vi_usd) is None

# TTL bằng 0 thực hiện đúng quy ước không giữ entry.
cache.set(north_vi_usd, north, ttl_seconds=10)
cache.set(north_vi_usd, north, ttl_seconds=0)
assert cache.get(north_vi_usd) is None
```

Bảng đối chiếu cho entry đầu tiên:

| Thời gian trên đồng hồ fixture | Thao tác | Kết quả mong đợi |
|---:|---|---|
| `0` | Nạp và lưu với TTL `30` | Hết hạn tại `30` |
| `29` | Đọc lại | Hit, vẫn hết hạn tại `30` |
| `30` | Đọc lại | Miss và bỏ entry đã hết hạn |

Lượt đọc ở thời điểm `29` không dời hạn sang `59`. Đây là khác biệt có chủ đích giữa TTL tuyệt đối và TTL trượt.

### Đối chiếu vô hiệu hóa đầy đủ biến thể trong đúng phạm vi

```python
variant_clock = ManualClock()
variant_cache = ProductCardCache(clock=variant_clock)
for key in (north_vi_usd, north_en_usd, north_vi_eur, south_vi_usd):
    variant_cache.set(key, load_product_card(key), ttl_seconds=30)

removed = variant_cache.invalidate_product(
    tenant_id="tenant-north",
    product_id="notebook-01",
)
assert removed == 3
assert variant_cache.get(north_vi_usd) is None
assert variant_cache.get(north_en_usd) is None
assert variant_cache.get(north_vi_eur) is None
assert variant_cache.get(south_vi_usd) is not None
```

Phép đối chiếu này chỉ dùng các biến thể bình thường của cùng một fixture. Nó xác nhận rằng thao tác cập nhật một sản phẩm ở tenant phía Bắc không xóa entry độc lập của tenant phía Nam.

## 7. Kết hợp TTL với cập nhật dữ liệu

TTL bảo đảm entry không tiếp tục được phục vụ sau hạn của chính nó. Vô hiệu hóa chủ động giúp dữ liệu mới xuất hiện sớm hơn hạn đó.

Trong một ứng dụng có cơ sở dữ liệu, trình tự thường là:

1. Ghi thay đổi vào nguồn dữ liệu.
2. Xác nhận giao dịch đã thành công.
3. Vô hiệu hóa những key hoặc nhóm key liên quan.
4. Lượt đọc tiếp theo nạp giá trị mới.

Nếu xóa trước khi thay đổi nguồn thành công, một lượt đọc ở giữa có thể nạp lại giá trị cũ. Tuy nhiên, “xóa sau commit” cũng không tự giải quyết toàn bộ thứ tự giữa nhiều lượt đọc/ghi đồng thời: một thao tác nạp đã bắt đầu trước cập nhật vẫn có thể hoàn tất sau bước xóa. Hệ thống có yêu cầu chặt hơn cần một thiết kế nhất quán bổ sung, chẳng hạn kiểm soát phiên bản dữ liệu hoặc điều phối quá trình nạp. Cache fixture một luồng ở đây không mô hình hóa các bảo đảm ấy.

Cần xác định đủ các kết quả chịu ảnh hưởng. Một thay đổi sản phẩm có thể tác động đến nhiều locale, currency, trang danh sách hoặc kết quả tổng hợp. Xóa đúng key của một màn hình không tự làm mới các kết quả khác.

Hãy phân biệt ba loại phiên bản:

| Phiên bản | Mục đích |
|---|---|
| Phiên bản biểu diễn/schema | Cho biết cách diễn giải cấu trúc giá trị |
| Phiên bản dữ liệu thực thể | Cho biết bản dữ liệu nghiệp vụ nào được quan sát |
| Phiên bản phát hành ứng dụng | Cho biết mã nào đang triển khai |

Chúng không nhất thiết tăng cùng nhau. Đưa một phiên bản dữ liệu vào key chỉ hữu ích nếu đường đọc có cách biết phiên bản hiện hành mà vẫn đáp ứng mục tiêu hiệu năng và tính nhất quán.

## 8. Giới hạn vận hành cần biết trước khi tái sử dụng thiết kế

### TTL khác với giới hạn dung lượng

Một key có TTL không có nghĩa cache có giới hạn bộ nhớ. Số key còn sống phụ thuộc vào số biến thể được truy cập trong cửa sổ TTL. Với cache lazy expiration, còn có các entry hết hạn chưa được động đến.

Ví dụ, `100` sản phẩm, `2` locale và `2` currency tạo tối đa `400` biến thể cho mỗi tenant trong phạm vi fixture tương ứng. Nếu mỗi biến thể có cùng mức dùng bộ nhớ thì thêm một chiều sẽ nhân số lượng entry, không chỉ cộng thêm vài byte vào key. Đây chỉ là phép đếm tổ hợp, chưa tính kích thước đối tượng và metadata thực tế.

Cache phục vụ lâu dài cần thêm giới hạn dung lượng, chính sách loại bỏ và cách dọn entry hết hạn. Không dùng lớp từ điển không giới hạn của bài làm cấu hình mặc định cho dịch vụ nhiều dữ liệu.

### Cache trong tiến trình không được chia sẻ giữa worker

Một ứng dụng Python chạy nhiều worker WSGI hoặc ASGI thường có nhiều tiến trình riêng. Mỗi tiến trình có từ điển cache riêng, đồng hồ riêng và thời điểm nạp riêng. Xóa key trong một worker không đồng nghĩa đã xóa ở các worker khác.

Các lệnh CLI và tác vụ nền cũng không tự có chung trạng thái với tiến trình web. Cần quyết định rõ có chấp nhận khác biệt ngắn hạn giữa các tiến trình hay cần một cơ chế chia sẻ/vô hiệu hóa phối hợp. Bài này không cài backend chia sẻ.

Lớp minh họa cũng chưa cung cấp an toàn cho thao tác đồng thời, khóa nạp dữ liệu, giới hạn số lần nạp cùng lúc hoặc phối hợp giữa tiến trình. Một cache hit/miss đúng theo một luồng không đủ chứng minh đúng dưới mọi lịch thực thi.

### Hết hạn đồng loạt và jitter

Nếu nhiều entry được ghi cùng lúc với TTL giống nhau, các lượt nạp lại có thể tập trung vào cùng thời điểm. Một chính sách có thể dùng jitter có giới hạn để phân tán thời điểm hết hạn.

Jitter không được làm vượt ngân sách độ cũ. Nếu hạn tối đa cho phép là `30` giây, một khoảng minh họa `24–30` giây tuân theo trần đó; khoảng `30–36` giây thì không. Mã fixture cố ý không thêm ngẫu nhiên để các mốc thời gian có thể đối chiếu chính xác.

Jitter cũng không thay thế cơ chế gộp các lượt nạp cùng key hoặc giới hạn tải nguồn. Nếu chọn phục vụ giá trị cũ trong lúc nạp mới, đó là một chính sách độ cũ bổ sung phải được định nghĩa riêng; không còn là hành vi TTL cứng của ví dụ.

### Quan sát mà không làm lộ nội dung

Các chỉ số có ích gồm hit, miss, entry hết hạn khi đọc, số lần nạp nguồn, thời gian nạp và số entry đang giữ. Cần định nghĩa rõ cách đếm: trong ví dụ, entry hết hạn được xem là miss; số phần tử trong từ điển không nhất thiết là số entry còn hiệu lực.

Theo dõi theo nhóm chức năng và namespace ổn định thay vì đưa mọi product ID hoặc tenant ID vào nhãn chỉ số. Nhãn có quá nhiều giá trị làm hệ thống quan sát tốn tài nguyên. Hạn chế log nguyên key nếu nó chứa định danh người dùng hay dữ liệu riêng. Không ghi giá trị nhạy cảm để chỉ chứng minh cache đang hoạt động.

Tỷ lệ hit cao chỉ có ý nghĩa khi đúng phạm vi và đúng mức độ mới. Hãy đặt các chỉ số hiệu năng bên cạnh yêu cầu về tính đúng đắn, không dùng chúng thay cho yêu cầu ấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Key chỉ có `product_id`, bỏ tenant hoặc tùy chọn hiển thị | Cùng mã sản phẩm chưa chắc cho cùng thẻ; các phạm vi hoặc biến thể không còn được phân biệt | Dùng đủ các trường của `ProductCardKey`; đối chiếu bốn key hợp lệ ở mục 6 phải khác nhau |
| Chuẩn hóa currency khi dựng key nhưng đọc nguồn theo đầu vào chưa chuẩn hóa | Key và giá trị không còn cùng một hợp đồng; kết quả có thể mang sai tiền tệ | Truyền chính key đã chuẩn hóa vào `load_product_card()` thay vì đọc lại tùy chọn gốc |
| Dùng `now > expires_at` hoặc gia hạn trong `get()` | Entry vẫn được dùng tại đúng hạn, hoặc TTL tuyệt đối vô tình thành TTL trượt | Dùng `now >= expires_at` để trả miss; chỉ tính `expires_at` khi ghi entry |
| Giả định TTL bằng `0` nghĩa là giữ mãi | Quy ước giữa các backend khác nhau; trong lớp này thao tác ấy xóa entry | Ghi rõ hợp đồng TTL của lớp; ở đây dùng TTL dương hữu hạn để lưu, `0` để bỏ entry |
| Chỉ xóa biến thể tiếng Việt/USD khi sản phẩm đổi | Các thẻ khác của cùng sản phẩm vẫn chứa dữ liệu cũ đến hết hạn | Vô hiệu hóa cả nhóm tenant/sản phẩm, gồm mọi locale và currency được lưu; giữ nhóm tenant khác |
| Dùng TTL thay cho giới hạn bộ nhớ | Lazy expiration không chủ động xóa mọi entry hết hạn; từ điển vẫn có thể tăng | Thêm giới hạn dung lượng và chính sách dọn/loại bỏ trước khi dùng lâu dài; không coi lớp fixture là backend sản xuất |

## Bài thực hành

Chỉ lập bảng kết quả hoặc bản thiết kế trên fixture tổng hợp. Mỗi bài độc lập, không cần chạy mã, dựng máy chủ hay truy cập hệ thống thật.

### Bài 1 — Nhận diện các key tương đương

Cho bốn đầu vào có cùng `product_id="notebook-01"`: A là `tenant-north/vi_vn/usd`, B là `tenant-north/vi-VN/USD`, C là `tenant-north/en-US/USD`, D là `tenant-south/vi-VN/USD`. Dùng bộ dựng key đã cho, lập bảng locale/currency chuẩn của từng đầu vào, nhóm các key bằng nhau và ghi số key phân biệt. Giải thích vì sao giữ nguyên định danh tenant.

### Bài 2 — Lập lịch hết hạn tại điểm biên

Cache mới lưu thẻ phía Bắc/tiếng Việt/USD ở giây `0` với TTL tuyệt đối `30`. Đọc ở giây `29`, rồi giây `30`; sau đó ghi lại chính thẻ ấy tại giây `30` với TTL `30`, rồi ghi TTL `0` tại giây `31`. Lập bảng hit/miss tại giây `29`, `30` và ngay sau thao tác giây `31`, kèm hạn của mỗi entry được lưu. Nêu kết quả nếu một lần ghi độc lập dùng TTL `-1`.

### Bài 3 — Xác định phạm vi vô hiệu hóa

Một cache mới tại giây `0` có bốn entry TTL `30`: phía Bắc/vi-VN/USD, phía Bắc/en-US/USD, phía Bắc/vi-VN/EUR và phía Nam/vi-VN/USD; tất cả là `notebook-01`. Tại giây `5`, vô hiệu hóa sản phẩm này của `tenant-north`. Ghi số entry bị bỏ, danh sách còn lại và hạn của entry còn lại. Đề xuất thứ tự cập nhật nguồn và vô hiệu hóa trong mô hình một luồng, đồng thời nêu một giới hạn khi có đọc/ghi đồng thời.

### Bài 4 — Tự thiết kế một biến thể trước khi thêm mã

Giả sử vẫn dùng dữ liệu tổng hợp ở trên, nhưng màn hình mới có hai chế độ `compact` và `full`; chế độ `full` thêm một mô tả. Quy định nội bộ của bài tập cho phép thẻ hiển thị cũ tối đa `20` giây trong mô hình nguồn tức thời. Không có cá nhân hóa và không có hoạt động trên dịch vụ thật.

Nộp một bản thiết kế ngắn trả lời đủ năm quyết định:

1. Chế độ hiển thị có cần là một trường của key không? Giá trị nào được chấp nhận?
2. Nếu thay đổi cấu trúc thẻ không tương thích với phiên bản hiện tại, xử lý `schema_version` thế nào?
3. Nếu dùng jitter, khoảng `16–20` giây có đáp ứng trần độ cũ không?
4. Một lượt đọc ở giây `19` có được gia hạn entry đã ghi ở giây `0` với TTL `20` không?
5. Khi thay đổi một sản phẩm, cần vô hiệu hóa những chiều biến thể nào?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A, B và D cùng chuẩn hóa thành `vi-VN/USD`; C thành `en-US/USD`. A = B; C và D mỗi key một nhóm, tổng cộng **3 key**. C khác locale, D khác tenant nên không thể dùng cùng thẻ với A. Định danh tenant giữ nguyên vì hợp đồng không định nghĩa các cách viết khác nhau là tương đương.

**Bài 2.** Entry đầu hết hạn tại `30`: giây `29` là hit và không gia hạn, giây `30` là miss. Entry ghi lại lúc `30` hết hạn tại `60`; ghi TTL `0` lúc `31` bỏ nó ngay nên lần đọc sau là miss. TTL `-1` phát sinh `ValueError` trước khi thay đổi entry vì không thuộc hợp đồng TTL không âm.

**Bài 3.** Bỏ **3 entry** của phía Bắc; chỉ còn phía Nam/vi-VN/USD với hạn vẫn là `30`, vì vô hiệu hóa không gia hạn entry khác. Ghi nguồn, xác nhận thành công rồi vô hiệu hóa nhóm liên quan để lượt đọc sau nạp dữ liệu mới. Với xử lý đồng thời, một lượt nạp khởi đầu trước cập nhật vẫn có thể ghi lại dữ liệu cũ sau bước xóa, nên thứ tự này chưa phải bảo đảm nhất quán đầy đủ.

**Bài 4.**

- Nếu cache lưu trực tiếp hai cấu trúc thẻ khác nhau theo chế độ, key cần phân biệt chế độ bằng tập cố định `{compact, full}`. Nếu cache chỉ lưu một mô hình nguồn chung rồi dựng chế độ ở ngoài cache, key của mô hình nguồn không nhất thiết cần chế độ. Phải nói rõ lớp nào được cache vì chỉ phụ thuộc thực sự của lớp đó thuộc key.
- Hợp đồng biểu diễn mới không tương thích cần một phiên bản schema hoặc chiến lược tương thích phù hợp. Không tái diễn giải âm thầm entry cũ.
- Khoảng `16–20` tuân theo trần `20` trong mô hình đã cho, nhưng vẫn cần tính thêm độ trễ nguồn nếu chuyển sang hệ thống thực.
- Với TTL tuyệt đối, lượt đọc không gia hạn. Entry hết hiệu lực tại giây `20` vì hạn được chốt khi ghi.
- Vô hiệu hóa phải xét tenant, sản phẩm và tất cả biến thể được lưu, gồm locale, currency và chế độ nếu chế độ nằm trong key. Không xóa dữ liệu độc lập của tenant khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao namespace riêng cho từng tenant vẫn không thay thế kiểm tra quyền truy cập?
2. Phiên bản schema có cần tăng mỗi lần phát hành ứng dụng không? Vì sao?
3. Vì sao không lưu `expires_at` lấy từ đồng hồ monotonic để so sánh giữa các máy?
4. Một dataclass `frozen=True` chứa `list` có tự làm danh sách đó bất biến không?
5. Vì sao không thể dùng `None` vừa làm cache miss, vừa biểu diễn sản phẩm không tồn tại trong lớp này?
6. Giới hạn số entry theo LRU có tự bảo đảm độ mới giống TTL không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Namespace chỉ tổ chức và phân tách entry; nó không xác nhận quyền của người gọi. Ứng dụng vẫn phải xác định phạm vi và quyền đọc trước lookup, kể cả khi có hit.
2. Không. Schema mô tả cách diễn giải giá trị, còn phiên bản phát hành mô tả mã triển khai; chỉ thay đổi hợp đồng liên quan mới đòi hỏi đổi schema hoặc cơ chế tương thích.
3. Mốc tham chiếu của monotonic không phải thời gian lịch dùng chung. Chỉ chênh lệch trong ngữ cảnh đồng hồ thích hợp có ý nghĩa, nên giá trị ấy không phải hạn bền vững xuyên máy hay qua khởi động lại.
4. Không. `frozen=True` ngăn gán lại trường, không đóng băng nội dung đối tượng lồng; cần kiểu bất biến hoặc chính sách sao chép phù hợp.
5. Người gọi sẽ không phân biệt được hai trạng thái. Negative caching cần giá trị phân biệt, quy tắc riêng và TTL phù hợp, còn ví dụ hiện tại không lưu kết quả không tồn tại.
6. Không. LRU chọn entry bị loại theo mức độ gần đây của lượt dùng; một entry được dùng thường xuyên vẫn có thể cũ. TTL giới hạn thời gian phục vụ, còn giới hạn dung lượng kiểm soát việc giữ bao nhiêu entry.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê đủ các đầu vào làm thay đổi thẻ và đối chiếu chúng với từng trường key.
- [ ] Cố định namespace/schema trong ứng dụng, không lấy tự do từ nơi gọi.
- [ ] Dùng cùng locale/currency đã chuẩn hóa cho key và đường đọc nguồn.
- [ ] Xác định tenant và quyền đọc trước cache lookup; không dùng key làm bằng chứng cấp quyền.
- [ ] Ghi rõ đơn vị TTL và chứng minh điểm `now == expires_at` là miss.
- [ ] Xác nhận lượt đọc không gia hạn TTL tuyệt đối và TTL `0` bỏ entry theo đúng hợp đồng.
- [ ] Phân biệt lỗi nguồn, không tồn tại và cache miss; không lưu lỗi như thẻ hợp lệ.
- [ ] Vô hiệu hóa đủ biến thể trong đúng tenant, đồng thời giữ entry độc lập của tenant khác.
- [ ] Ghi nhận giới hạn dung lượng, lazy expiration và trạng thái không chia sẻ giữa các worker.
- [ ] Chỉ dùng fixture tổng hợp để đối chiếu; log và nhãn chỉ số không chứa nội dung nhạy cảm hoặc định danh không cần thiết.

## Kết luận

Thiết kế cache bắt đầu từ ý nghĩa của kết quả, không bắt đầu từ cú pháp của kho lưu. Hãy tạo key bằng một hợp đồng cố định, đưa đủ phạm vi làm thay đổi giá trị, phân tách namespace và phiên bản có chủ đích. Chọn TTL từ độ cũ nghiệp vụ chấp nhận, ghi rõ quy tắc tại điểm hết hạn và dùng đồng hồ điều khiển được để đối chiếu.

Trong ứng dụng Python từ CLI đến dịch vụ web, cache vẫn chỉ là bản sao có thể bỏ đi. Nguồn dữ liệu, kiểm tra quyền truy cập và các quyết định giao dịch quan trọng không được phụ thuộc vào việc một entry tình cờ còn trong bộ nhớ.

## Tài liệu tham khảo

- [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu quy tắc `frozen`, `eq`, `__hash__` và `slots` khi thiết kế key, entry và giá trị bất biến.
- [Python — `time`](https://docs.python.org/3/library/time.html): Tra cứu `time.monotonic()`, mốc tham chiếu và cách dùng đồng hồ đo thời lượng cho TTL trong tiến trình.
- [Python — `functools`](https://docs.python.org/3/library/functools.html): Tra cứu `cache` và `lru_cache`, yêu cầu đối với đối số làm key và giới hạn dung lượng để phân biệt memoization/LRU với hợp đồng TTL riêng của bài.
