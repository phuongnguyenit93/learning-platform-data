# Thiết kế ngoại lệ nghiệp vụ và chuyển thành kết quả phù hợp ở lớp giao diện

> **Trọng tâm bài học:** Thiết kế ngoại lệ để diễn đạt đúng thất bại của miền hoặc ca sử dụng, rồi chuyển thành kết quả riêng cho HTTP, CLI và worker. **Nguyên tắc cốt lõi:** Phần lõi không biết giao thức trình bày; ranh giới giao diện chỉ công khai thông tin đã cho phép và không biến sự cố hạ tầng hay lỗi lập trình thành lỗi nghiệp vụ.

## Mục tiêu học tập

- Phân loại được lỗi đầu vào, từ chối nghiệp vụ, thất bại của ca sử dụng và sự cố ngoài dự kiến từ một tình huống cụ thể.
- Thiết kế ngoại lệ có tên và thuộc tính đủ để xử lý mà không phụ thuộc câu thông báo hoặc framework.
- Ánh xạ cùng thất bại sang mã HTTP, mã thoát CLI và quyết định xử lý thông điệp có hợp đồng rõ ràng.
- Kiểm chứng nhánh từ chối không commit thay đổi dở dang và phản hồi không lộ dữ liệu nội bộ.
- Lựa chọn điều kiện retry an toàn, phân biệt thất bại chắc chắn với kết quả chưa xác định sau một tác dụng phụ.

Một yêu cầu không thành công chưa chắc là ứng dụng bị hỏng. Khách đặt nhiều hàng hơn tồn kho, một đơn đã giao không thể hủy, hoặc người dùng tìm một tài nguyên không còn tồn tại đều là những tình huống ứng dụng cần diễn đạt rõ. Ngược lại, mất kết nối cơ sở dữ liệu và lỗi lập trình không nên bị trình bày như một quy tắc nghiệp vụ bị vi phạm.

Trong ứng dụng Python có CLI, API web và tác vụ nền, cùng một ca sử dụng có thể được gọi từ nhiều nơi. Nếu quy tắc nghiệp vụ trực tiếp trả mã HTTP, in thông báo ra terminal hoặc quyết định thử lại một thông điệp, các lớp này bị gắn chặt với nhau. Thiết kế tốt giữ nguyên ý nghĩa thất bại ở phần lõi, rồi để từng lớp giao diện chuyển ý nghĩa đó thành kết quả thích hợp.

## 1. Ba câu hỏi cần tách biệt

Khi một thao tác không thể hoàn tất, hãy lần lượt hỏi:

1. **Điều gì đã xảy ra?** Ví dụ: lượng tồn kho không đủ cho yêu cầu giữ hàng.
2. **Ai có thể xử lý điều đó?** Người dùng đổi số lượng, chương trình gọi lại sau, hay đội vận hành cần điều tra?
3. **Kênh gọi cần nhận gì?** API cần mã trạng thái và nội dung JSON; CLI cần thông báo và mã thoát; worker cần quyết định xác nhận, thử lại hoặc đưa vào hàng đợi lỗi.

Ngoại lệ ở phần lõi chủ yếu trả lời câu thứ nhất. Chính sách của ca sử dụng và các adapter trả lời hai câu còn lại.

| Nhóm thất bại | Ví dụ | Cách xử lý điển hình |
|---|---|---|
| Dữ liệu đầu vào không đọc được | JSON sai cú pháp, đối số CLI thiếu, trường số lượng là chuỗi không hợp lệ | Từ chối ở lớp tiếp nhận; giải thích trường cần sửa |
| Quy tắc nghiệp vụ không cho phép | Số lượng không dương, tồn kho không đủ, đơn không còn được phép hủy | Trả kết quả nghiệp vụ có định danh ổn định |
| Điều kiện của ca sử dụng không thỏa | Không tìm thấy sản phẩm, phiên bản tài nguyên đã thay đổi | Trả kết quả phù hợp với hợp đồng của ca sử dụng |
| Sự cố hạ tầng | Cơ sở dữ liệu không phản hồi, dịch vụ phụ thuộc hết thời gian chờ | Chỉ thử lại khi an toàn; có thể báo tạm thời không sẵn sàng |
| Lỗi lập trình hoặc dữ liệu nội bộ bất thường | Gọi thuộc tính trên `None`, sai kiểu ngoài dự kiến, trạng thái lưu trữ trái bất biến | Ghi nhận để điều tra; trả lỗi nội bộ đã che thông tin nhạy cảm |

Phân loại dựa trên **ngữ nghĩa và ngữ cảnh**, không chỉ dựa vào tên lớp Python. `ValueError` có thể xuất hiện do phân tích đầu vào sai, nhưng cũng có thể là dấu hiệu tính toán nội bộ bị lỗi. Vì vậy, không nên có một handler toàn cục biến mọi `ValueError` thành lỗi do người dùng.

## 2. Ranh giới trách nhiệm trong kiến trúc

Luồng thành công và luồng thất bại đều nên tuân theo cùng một hướng phụ thuộc:

```mermaid
flowchart TD
    H["HTTP adapter"] --> U["Ca sử dụng ứng dụng"]
    C["CLI adapter"] --> U
    W["Adapter tiêu thụ thông điệp"] --> U
    U --> D["Mô hình và quy tắc miền"]
    U --> P["Cổng repository và Unit of Work"]
    I["Adapter hạ tầng"] -. "hiện thực" .-> P
    I --> S["Cơ sở dữ liệu hoặc dịch vụ ngoài"]
    U -. "ngoại lệ tới boundary của kênh gọi" .-> B["Ánh xạ kết quả và che dữ liệu nội bộ"]
```

Mũi tên liền thể hiện lời gọi; mũi tên nét đứt mô tả quan hệ hiện thực hoặc đường xử lý thất bại. Boundary thuộc adapter của kênh đang gọi; miền không gọi ngược HTTP, CLI hoặc worker để tự trình bày lỗi.

- **Miền nghiệp vụ** bảo vệ bất biến và diễn đạt vi phạm bằng ngoại lệ có nghĩa trong miền. Nó không biết HTTP, framework, terminal hay hệ thống hàng đợi.
- **Lớp ứng dụng** phối hợp tải dữ liệu, phân quyền, giao dịch và gọi miền. Nó có thể định nghĩa các thất bại như không tìm thấy đối tượng của ca sử dụng.
- **Adapter hạ tầng** hiểu ngoại lệ của thư viện cơ sở dữ liệu hoặc HTTP client. Khi cần, nó dịch một ngoại lệ cụ thể sang hợp đồng mà phần ứng dụng hiểu.
- **Lớp giao diện** chuyển thất bại thành phản hồi cho đúng kênh. Đây là nơi lựa chọn mã HTTP, mã thoát CLI và định dạng thông báo công khai.

Ví dụ, `InsufficientStock` không nên kế thừa ngoại lệ HTTP của một web framework. Nếu làm vậy, một chương trình CLI muốn gọi cùng mô hình cũng phải biết đến framework web.

Không nhất thiết gom mọi lỗi vào một cây kế thừa lớn. Hai cây nhỏ `DomainError` và `ApplicationError` thường dễ hiểu hơn một lớp `AppException` chứa đồng thời `http_status`, `retry_count`, `exit_code` và nhiều cờ điều khiển.

## 3. Thiết kế ngoại lệ theo quyết định mà bên gọi cần đưa ra

### Tên rõ nghĩa, thuộc tính có cấu trúc

Một ngoại lệ hữu ích thường có:

- Tên mô tả nguyên nhân bị từ chối, chẳng hạn `InsufficientStock` thay vì `OperationFailed`.
- Thuộc tính tối thiểu phục vụ xử lý và chẩn đoán, chẳng hạn mã sản phẩm, số lượng yêu cầu và lượng có thể đáp ứng.
- Thông điệp nội bộ đủ hiểu khi đọc log hoặc traceback.
- Vị trí định nghĩa thuộc về phần thực sự sở hữu ý nghĩa thất bại.

Không đưa mật khẩu, token, toàn bộ đối tượng người dùng, nội dung truy vấn hoặc kết nối đang mở vào ngoại lệ. Ngoại lệ có thể đi vào log, công cụ theo dõi lỗi hoặc kết quả tác vụ. Có thuộc tính trong ngoại lệ cũng **không có nghĩa** thuộc tính đó được phép xuất hiện trong phản hồi công khai.

### Không dùng thông điệp làm giao thức

Cách sau rất dễ hỏng:

```python
try:
    reserve_stock(command)
except Exception as exc:
    if "not enough stock" in str(exc):
        # Đoán loại lỗi từ câu văn.
        print("Không đủ hàng")
```

Đổi câu chữ hoặc ngôn ngữ sẽ đổi hành vi chương trình. Hãy dùng kiểu ngoại lệ và thuộc tính của nó để phân nhánh. Mã máy ổn định như `INSUFFICIENT_STOCK` thuộc hợp đồng trình bày; câu thông báo có thể được dịch mà không đổi mã đó.

### Khi nào cần tạo một lớp riêng?

Tạo lớp riêng khi bên gọi cần phân biệt để xử lý, trình bày hoặc đo lường khác nhau. Không cần một lớp cho từng câu chữ. Nếu năm quy tắc đều được xử lý giống nhau nhưng cần nêu trường vi phạm, có thể dùng một kiểu lỗi chứa danh sách vi phạm có cấu trúc. Ngược lại, không gộp “đơn đã giao” và “kho dữ liệu không truy cập được” vào cùng một lớp chỉ vì cả hai đều làm thao tác thất bại.

## 4. Ví dụ phần lõi: giữ hàng trong kho

Bài dùng một ca sử dụng đơn giản: giữ một số lượng sản phẩm trong kho. Số lượng phải là số nguyên dương; lượng giữ không được vượt tồn kho. Sản phẩm không tồn tại là thất bại của ca sử dụng, không phải lỗi cú pháp của HTTP hay CLI.

Các đoạn mã sau là những phần ghép của một thiết kế minh họa. Khi tổ chức thành package, phần miền, phần ứng dụng, adapter và kiểm thử có thể nằm ở các module khác nhau; lớp miền không import ngược lớp ứng dụng hoặc giao diện.

### 4.1. Bảo vệ quy tắc ngay trong mô hình

```python
from dataclasses import dataclass


class DomainError(Exception):
    """Thao tác bị từ chối bởi một quy tắc miền đã biết."""


class QuantityMustBePositive(DomainError):
    def __init__(self, quantity: int) -> None:
        self.quantity = quantity
        super().__init__("Reservation quantity must be positive")


class InsufficientStock(DomainError):
    def __init__(
        self, sku: str, requested: int, available: int
    ) -> None:
        self.sku = sku
        self.requested = requested
        self.available = available
        super().__init__("Stock cannot satisfy the reservation")


@dataclass
class Stock:
    sku: str
    available: int

    def reserve(self, quantity: int) -> None:
        if quantity <= 0:
            raise QuantityMustBePositive(quantity)
        if quantity > self.available:
            raise InsufficientStock(
                sku=self.sku,
                requested=quantity,
                available=self.available,
            )
        self.available -= quantity
```

Ví dụ giả định `Stock` được tạo từ dữ liệu đã bảo đảm tồn kho không âm và `quantity` đã được kiểm tra là số nguyên tại điểm tiếp nhận. Type hint tự nó không kiểm tra dữ liệu khi chạy. Nếu mô hình được tạo từ nhiều nguồn không đáng tin, cần thêm kiểm tra kiểu và kiểm tra bất biến khi khởi tạo hoặc tái dựng mô hình.

Ở đây, `reserve()` kiểm tra **trước khi thay đổi trạng thái**. Khi phát sinh một trong hai ngoại lệ, lượng tồn kho trong đối tượng không bị giảm một phần. Đó là thuộc tính quan trọng: caller nhận một thất bại rõ ràng, thay vì phải đoán đối tượng đã bị sửa đến đâu.

Kiểm tra `quantity > 0` tại HTTP hoặc CLI giúp phản hồi sớm, nhưng không thay thế kiểm tra trong miền. Sau này một worker hay một công cụ quản trị có thể gọi trực tiếp cùng mô hình.

### 4.2. Ca sử dụng phối hợp repository và giao dịch

```python
from collections.abc import Callable
from dataclasses import dataclass
from types import TracebackType
from typing import Protocol


class ApplicationError(Exception):
    """Thất bại được định nghĩa trong hợp đồng của lớp ứng dụng."""


class ProductNotFound(ApplicationError):
    def __init__(self, sku: str) -> None:
        self.sku = sku
        super().__init__("Product was not found")


class StorageTemporarilyUnavailable(ApplicationError):
    """Adapter xác định kho dữ liệu đang tạm thời không dùng được."""


@dataclass(frozen=True)
class ReserveStockCommand:
    sku: str
    quantity: int


@dataclass(frozen=True)
class ReservationView:
    sku: str
    reserved: int
    remaining: int


class StockRepository(Protocol):
    def get_for_update(self, sku: str) -> Stock | None:
        """Tải sản phẩm trong phạm vi bảo vệ cập nhật của giao dịch."""

    def save(self, stock: Stock) -> None:
        """Đưa thay đổi vào giao dịch hiện tại, chưa tự commit."""


class UnitOfWork(Protocol):
    stocks: StockRepository

    def __enter__(self) -> "UnitOfWork":
        """Mở phạm vi giao dịch và trả về Unit of Work."""

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Rollback nếu chưa commit, giải phóng tài nguyên, không nuốt lỗi."""

    def commit(self) -> None:
        """Hoàn tất việc lưu bền vững trước khi báo thành công."""


def reserve_stock(
    command: ReserveStockCommand,
    uow_factory: Callable[[], UnitOfWork],
) -> ReservationView:
    with uow_factory() as uow:
        stock = uow.stocks.get_for_update(command.sku)
        if stock is None:
            raise ProductNotFound(command.sku)

        stock.reserve(command.quantity)
        uow.stocks.save(stock)
        uow.commit()

        return ReservationView(
            sku=stock.sku,
            reserved=command.quantity,
            remaining=stock.available,
        )
```

Hợp đồng của Unit of Work ở ví dụ này là: giao dịch chưa được commit phải được rollback khi thoát ngữ cảnh; tài nguyên phải được giải phóng; `__exit__` không được nuốt ngoại lệ. `commit()` phải hoàn tất thành công trước khi ca sử dụng công bố kết quả thành công. Đây mới là các cổng, không phải một hiện thực cơ sở dữ liệu đầy đủ.

`get_for_update()` cũng là một **cam kết về ngữ nghĩa**: adapter phải bảo vệ việc đọc và cập nhật cùng dòng trong giao dịch theo cơ chế phù hợp. Đặt tên như vậy nhưng thực tế chỉ thực hiện một truy vấn đọc thông thường không ngăn được hai yêu cầu cùng giữ lượng hàng cuối. Với cơ sở dữ liệu hoặc mô hình triển khai khác, có thể dùng cập nhật có điều kiện hoặc khóa lạc quan thay vì khóa dòng; khi đó cần thiết kế thêm thất bại do xung đột phiên bản.

Không nên bọc toàn bộ ca sử dụng trong `except Exception: raise ProductNotFound(...)`. Hết thời gian chờ, SQL sai hoặc lỗi lập trình không có nghĩa sản phẩm không tồn tại. Việc trả `None` từ repository cũng chỉ nên mang nghĩa “truy vấn thành công nhưng không có đối tượng”, không mang nghĩa “không truy vấn được”.

## 5. Dịch ngoại lệ ở đúng ranh giới

Có hai phép chuyển khác nhau:

1. **Dịch ý nghĩa giữa các lớp.** Adapter lưu trữ biết một lỗi cụ thể của driver biểu thị kết nối tạm thời không sẵn sàng, rồi chuyển sang `StorageTemporarilyUnavailable`.
2. **Trình bày cho bên gọi.** HTTP adapter chuyển `InsufficientStock` thành phản hồi xung đột; CLI adapter chuyển nó thành thông báo và mã thoát của CLI.

Khi dịch một ngoại lệ kỹ thuật sang loại khác, hãy giữ nguyên nguyên nhân:

```python
# Minh họa vị trí dịch trong một adapter.
# DriverConnectionTimeout là kiểu lỗi thật của driver được adapter sử dụng.
try:
    connection = driver.connect()
except DriverConnectionTimeout as exc:
    raise StorageTemporarilyUnavailable(
        "Storage connection timed out"
    ) from exc
```

Đây là mã khung, không phải đoạn chạy độc lập: `driver` và `DriverConnectionTimeout` phải được thay bằng API thực tế. Chỉ bắt những kiểu lỗi có ngữ nghĩa đã xác định. Không coi tất cả lỗi driver là tạm thời, và không coi mọi lỗi ràng buộc cơ sở dữ liệu là cùng một lỗi nghiệp vụ.

Ví dụ, chỉ chuyển lỗi vi phạm ràng buộc duy nhất sang `EmailAlreadyRegistered` khi adapter xác định đúng ràng buộc của địa chỉ email. Nếu một cột khác bị trùng hoặc lược đồ triển khai không khớp, phép chuyển đó sẽ che sự cố thật.

Khi chỉ muốn truyền tiếp ngoại lệ trong một khối `except`, dùng `raise` để giữ traceback. Dùng `raise NewError(...) from exc` khi có phép dịch có chủ đích. Không dùng `from None` chỉ để giấu lỗi khỏi log; việc che thông tin công khai nên thực hiện ở lớp trình bày.

## 6. Chuyển thành phản hồi HTTP có hợp đồng rõ ràng

### 6.1. Ánh xạ là chính sách của API

Một chính sách hợp lý cho ví dụ giữ hàng có thể là:

| Tình huống | Mã HTTP trong API minh họa | Mã lỗi máy |
|---|---:|---|
| Dữ liệu không đọc được hoặc không đúng cấu trúc yêu cầu | 400 | `INVALID_REQUEST` |
| Số lượng hợp lệ về kiểu nhưng không dương | 422 | `INVALID_QUANTITY` |
| Không có sản phẩm mà caller được phép tra cứu | 404 | `PRODUCT_NOT_FOUND` |
| Không đủ tồn kho hiện tại | 409 | `INSUFFICIENT_STOCK` |
| Kho dữ liệu tạm thời không dùng được | 503 | `STORAGE_UNAVAILABLE` |
| Lỗi chưa được dự kiến | 500 | `INTERNAL_ERROR` |

Đây là lựa chọn hợp đồng, không phải quan hệ cố định giữa một tên ngoại lệ và một mã HTTP. Một API khác có thể quy định cách dùng 400 và 422 khác đi. Điều quan trọng là nhất quán, được mô tả và được kiểm thử. Không trả HTTP 200 cho mọi lỗi rồi buộc client suy đoán thành công từ nội dung JSON.

Xác thực danh tính và phân quyền là những quyết định riêng. Không biến chúng thành `InsufficientStock`. Việc trả 403 hay che sự tồn tại bằng 404 cần tuân theo chính sách bảo mật của ứng dụng; không để handler tự tiết lộ một tài nguyên mà caller không được biết đến.

### 6.2. Tách thông điệp công khai khỏi ngoại lệ nội bộ

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class HttpFailure:
    status: int
    code: str
    title: str
    detail: str


def to_http_failure(exc: Exception) -> HttpFailure | None:
    if isinstance(exc, QuantityMustBePositive):
        return HttpFailure(
            status=422,
            code="INVALID_QUANTITY",
            title="Số lượng không hợp lệ",
            detail="Số lượng giữ hàng phải lớn hơn 0.",
        )
    if isinstance(exc, InsufficientStock):
        return HttpFailure(
            status=409,
            code="INSUFFICIENT_STOCK",
            title="Không đủ hàng",
            detail="Tồn kho hiện tại không đáp ứng số lượng yêu cầu.",
        )
    if isinstance(exc, ProductNotFound):
        return HttpFailure(
            status=404,
            code="PRODUCT_NOT_FOUND",
            title="Không tìm thấy sản phẩm",
            detail="Không có sản phẩm phù hợp với yêu cầu.",
        )
    if isinstance(exc, StorageTemporarilyUnavailable):
        return HttpFailure(
            status=503,
            code="STORAGE_UNAVAILABLE",
            title="Dịch vụ tạm thời không sẵn sàng",
            detail="Chưa thể xử lý yêu cầu vào lúc này.",
        )
    return None
```

Danh sách trên là một allowlist: chỉ những kiểu đã biết mới có thông điệp công khai được định nghĩa. Handler không lấy `str(exc)` làm nội dung trả cho client, kể cả khi kiểu ngoại lệ đó thuộc lớp cơ sở `DomainError` hoặc `ApplicationError`. Một lớp con mới chưa được ánh xạ cần được phát hiện, không âm thầm nhận mã thành công hoặc một mã từ chối không đúng.

Không phải mọi thuộc tính của `InsufficientStock` đều được đưa ra ngoài. API có thể không cho phép công khai số tồn kho chính xác. Việc trả `available` phải là quyết định sản phẩm và bảo mật, không phải tác dụng phụ của việc serialize `exc.__dict__`.

### 6.3. Một boundary minh họa, không phụ thuộc framework

```python
import logging
from collections.abc import Callable
from dataclasses import asdict

logger = logging.getLogger(__name__)


def http_boundary(
    action: Callable[[], ReservationView],
    request_id: str,
) -> tuple[int, dict[str, object]]:
    try:
        result = action()
        return 200, asdict(result)
    except Exception as exc:
        failure = to_http_failure(exc)
        if failure is not None:
            return failure.status, {
                "status": failure.status,
                "code": failure.code,
                "title": failure.title,
                "detail": failure.detail,
                "request_id": request_id,
            }

        logger.exception(
            "Unhandled reservation failure",
            extra={"request_id": request_id},
        )
        return 500, {
            "status": 500,
            "code": "INTERNAL_ERROR",
            "title": "Không thể hoàn tất yêu cầu",
            "detail": "Đã xảy ra lỗi nội bộ.",
            "request_id": request_id,
        }
```

Đây là boundary cuối của một thao tác HTTP, nên việc bắt `Exception` có mục tiêu rõ: bảo đảm lỗi ngoài dự kiến được ghi nhận và không làm lộ chi tiết nội bộ. Nó không phải mẫu để sao chép vào mọi hàm repository hoặc hàm miền. Không bắt `BaseException` để biến yêu cầu dừng chương trình thành lỗi nghiệp vụ.

Một route thực tế còn phải đọc dữ liệu, kiểm tra schema, xác thực, phân quyền và tạo `ReserveStockCommand`. Lỗi cú pháp hoặc schema cần handler riêng theo hợp đồng `INVALID_REQUEST`; chúng chưa được hiện thực trong hàm trên. `action` đại diện cho ca sử dụng sau khi đầu vào được tiếp nhận hợp lệ. Adapter framework sẽ chuyển cặp trạng thái và nội dung này thành response thực, với kiểu nội dung và header phù hợp.

Với ứng dụng WSGI, boundary thường bao quanh lời gọi đồng bộ. Với ứng dụng ASGI có ca sử dụng bất đồng bộ, boundary phải `await` ca sử dụng; chỉ tạo coroutine trong `try` nhưng đợi nó ở ngoài `try` sẽ không bắt được lỗi phát sinh lúc thực thi. Không chặn vòng lặp sự kiện bằng I/O đồng bộ chỉ để giữ nguyên mẫu mã này. Hủy tác vụ và tín hiệu dừng cần được truyền đúng theo runtime, không chuyển thành thông báo “nghiệp vụ bị từ chối”.

Không giả định một exception handler HTTP có thể sửa response sau khi đã gửi header hoặc một phần nội dung streaming. Tương tự, tác vụ nền chạy sau response cần boundary và cơ chế ghi nhận kết quả riêng.

## 7. Cùng thất bại, kết quả khác trong CLI

CLI có hai nhóm người dùng: người đọc terminal và chương trình gọi qua shell. Vì vậy, cần đồng thời có câu thông báo dễ hiểu và mã thoát có thể kiểm tra.

Ví dụ một quy ước riêng cho công cụ quản lý kho:

| Mã thoát | Ý nghĩa trong công cụ này |
|---:|---|
| 0 | Thành công |
| 2 | Cú pháp hoặc dữ liệu đầu vào không hợp lệ |
| 3 | Quy tắc nghiệp vụ từ chối thao tác |
| 4 | Không tìm thấy sản phẩm |
| 75 | Phụ thuộc tạm thời không sẵn sàng |
| 1 | Lỗi nội bộ ngoài dự kiến |

Đây là hợp đồng của công cụ, không phải tập mã bắt buộc cho mọi chương trình Python. Nếu dùng `argparse`, cần phối hợp với cách parser báo lỗi và thoát, thay vì để mã thoát của parser mâu thuẫn với tài liệu CLI.

```python
import sys
from collections.abc import Callable


def cli_boundary(action: Callable[[], ReservationView]) -> int:
    try:
        result = action()
    except QuantityMustBePositive:
        print("Số lượng phải lớn hơn 0.", file=sys.stderr)
        return 2
    except InsufficientStock:
        print("Không đủ hàng cho số lượng yêu cầu.", file=sys.stderr)
        return 3
    except ProductNotFound:
        print("Không tìm thấy sản phẩm.", file=sys.stderr)
        return 4
    except StorageTemporarilyUnavailable:
        print("Chưa truy cập được kho dữ liệu.", file=sys.stderr)
        return 75
    except Exception:
        logger.exception("Unhandled CLI reservation failure")
        print("Không thể hoàn tất thao tác.", file=sys.stderr)
        return 1

    print(f"Đã giữ {result.reserved} đơn vị của {result.sku}.")
    return 0
```

Ở entry point, chương trình có thể dùng `raise SystemExit(cli_boundary(action))`, sau khi đã tạo `action` từ các đối số hợp lệ. Việc parse và kiểm tra kiểu dữ liệu không nằm trong ví dụ boundary này.

Đưa thông báo lỗi sang `stderr`; giữ `stdout` cho kết quả thành công hoặc đầu ra máy đọc. Nếu công cụ hỗ trợ `--json`, nên có schema lỗi riêng chứa `code`, thông điệp và mã tham chiếu; không trộn traceback hoặc log văn bản vào luồng JSON. Chế độ debug có thể bổ sung chẩn đoán theo quyền truy cập thích hợp, nhưng không làm thay đổi mã lỗi ổn định mà script đang phụ thuộc.

## 8. Tác vụ nền: từ ngoại lệ sang trạng thái xử lý

Với worker, không có người dùng đang chờ ngay trên terminal. Kết quả cần được lưu và có thể tra cứu sau. Một phản hồi “đã nhận tác vụ” của API không bảo đảm tác vụ đó cuối cùng sẽ thành công.

| Nhóm thất bại khi xử lý thông điệp | Hành động cần cân nhắc |
|---|---|
| `QuantityMustBePositive` hoặc `InsufficientStock` | Lưu kết quả bị từ chối; không lặp lại mù quáng cùng lệnh |
| `ProductNotFound` | Theo hợp đồng nghiệp vụ; có thể từ chối ngay hoặc chờ nếu hệ thống có độ trễ đồng bộ đã được xác định |
| Lỗi hạ tầng tạm thời đã nhận diện | Thử lại có giới hạn, thời gian chờ tăng dần và nhiễu ngẫu nhiên nếu thao tác an toàn |
| Payload sai schema | Ghi nhận thông điệp không hợp lệ; cách ly hoặc đưa vào hàng đợi lỗi theo chính sách |
| Lỗi ngoài dự kiến | Ghi traceback, áp dụng giới hạn xử lý lại và chuyển sang điều tra khi vượt giới hạn |

Không đánh dấu tác vụ thành công chỉ vì đã bắt được ngoại lệ. Trạng thái `REJECTED` và `SUCCEEDED` khác nhau. Xác nhận thông điệp với broker chỉ nên diễn ra sau khi kết quả hoặc thay đổi trạng thái cần thiết đã được ghi bền vững theo thiết kế của hệ thống.

Một tình huống quan trọng: worker đã commit giữ hàng nhưng mất kết nối trước khi xác nhận thông điệp. Broker có thể giao lại cùng thông điệp. Vì vậy, cần khóa idempotency hoặc định danh lệnh đã xử lý để việc giao lại không giữ thêm hàng lần nữa. Ví dụ `reserve_stock()` phía trên chỉ minh họa quy tắc và giao dịch nội bộ, **chưa hiện thực cơ chế idempotency** và chưa đủ để dùng nguyên trạng trong worker có cơ chế giao lại.

Không cho worker quyết định retry bằng cách kiểm tra chuỗi `timeout` trong thông điệp lỗi. Ngoại lệ timeout sau khi gửi một yêu cầu ra ngoài có thể mang kết quả **chưa biết**, không phải chắc chắn thất bại. Trước khi thử lại thao tác có tác dụng phụ, cần khóa idempotency, truy vấn trạng thái hoặc cơ chế đối soát mà dịch vụ đích hỗ trợ.

## 9. Ngoại lệ, giao dịch và tác dụng phụ

### Không nuốt lỗi bên trong giao dịch

Mẫu nguy hiểm:

```python
with uow_factory() as uow:
    try:
        perform_business_changes(uow)
    except DomainError:
        pass  # Bỏ mất thông tin và có thể giữ lại thay đổi dở dang.
    uow.commit()
```

Một quy trình có thể đã thay đổi đối tượng A rồi mới bị từ chối khi xử lý đối tượng B. Bắt rồi bỏ qua ngoại lệ trước `commit()` có thể lưu một trạng thái không mong muốn. Thông thường, hãy để ngoại lệ thoát khỏi Unit of Work để rollback, rồi chuyển thành phản hồi bên ngoài giao dịch.

Rollback cơ sở dữ liệu cũng không tự hoàn nguyên trạng thái của đối tượng Python đang giữ trong bộ nhớ. Sau một giao dịch thất bại, tránh tiếp tục sử dụng đối tượng cũ như thể nó phản ánh dữ liệu đã lưu. Kết thúc phạm vi Unit of Work và tải lại khi cần là lựa chọn dễ kiểm soát hơn.

### Không coi rollback là hoàn tác mọi việc

Nếu gửi email, trừ tiền ở nhà cung cấp hoặc phát sự kiện sang broker trước khi giao dịch cơ sở dữ liệu commit, rollback không thu hồi được những tác dụng phụ đó. Cần sắp xếp thứ tự và chọn cơ chế phối hợp phù hợp:

- Với sự kiện cần phát cùng thay đổi dữ liệu, có thể ghi bản ghi outbox trong cùng giao dịch rồi để bộ phát riêng gửi đi.
- Với dịch vụ ngoài, dùng định danh idempotency và quy trình đối soát hoặc bù trừ khi nghiệp vụ cho phép.
- Phân biệt “chưa thực hiện”, “đã thực hiện” và “chưa xác định kết quả”; đừng gom tất cả thành một ngoại lệ “thất bại” rồi thử lại vô hạn.

Một lỗi xảy ra khi commit hoặc ngay sau commit có thể khiến bên gọi không biết chắc kết quả đã được lưu hay chưa. Phản hồi 500 hoặc 503 không chứng minh không có tác dụng phụ. Hợp đồng API và khả năng truy vấn kết quả phải giúp client phục hồi an toàn.

## 10. Khi nào dùng ngoại lệ, khi nào dùng kết quả tường minh?

Không phải mọi kết quả không thành công đều cần một ngoại lệ.

- `find_by_id()` có thể trả `None` khi “không có bản ghi” là một kết quả bình thường của truy vấn.
- Một bước kiểm tra biểu mẫu có thể trả danh sách tất cả trường sai, thay vì phát sinh ngoại lệ ở lỗi đầu tiên.
- Một ca sử dụng có tập kết quả nhỏ, được xử lý thường xuyên ở nhiều nơi, có thể trả kiểu kết quả như `Accepted | Rejected`.
- Một vi phạm khiến thao tác hiện tại phải dừng ngay và xuyên qua vài lớp gọi có thể được diễn đạt gọn bằng ngoại lệ nghiệp vụ.

Ví dụ kết quả tường minh cho một bước **đánh giá**, chưa thực hiện giữ hàng:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CanReserve:
    sku: str
    quantity: int


@dataclass(frozen=True)
class CannotReserve:
    code: str
    reason: str


def assess_reservation(
    stock: Stock, quantity: int
) -> CanReserve | CannotReserve:
    if quantity <= 0:
        return CannotReserve("INVALID_QUANTITY", "Số lượng không dương")
    if quantity > stock.available:
        return CannotReserve("INSUFFICIENT_STOCK", "Không đủ hàng")
    return CanReserve(stock.sku, quantity)
```

Đoạn này giúp màn hình xem trước đánh giá một lựa chọn mà không dùng exception làm điều khiển luồng thường xuyên. Các mã trong kiểu kết quả là mã ngữ nghĩa của phép đánh giá, không phải mã HTTP. Tuy nhiên, một kết quả `CanReserve` không bảo đảm lần giữ hàng tiếp theo sẽ thành công: tồn kho có thể thay đổi giữa hai thời điểm. Thao tác ghi vẫn phải kiểm tra bất biến trong giao dịch.

Không trả một lúc nhiều quy ước khó phân biệt như `False`, `None`, chuỗi lỗi hoặc đối tượng thành công trong cùng hàm. Dù chọn exception hay kiểu kết quả, hợp đồng phải trả lời rõ caller có những nhánh nào và cần xử lý chúng ở đâu.

## 11. Kiểm thử hợp đồng thất bại

Kiểm thử không chỉ xác nhận “có exception”, mà còn xác nhận ý nghĩa, trạng thái sau thất bại và cách trình bày.

### Kiểm thử miền không cần web server hoặc cơ sở dữ liệu

```python
import unittest


class StockTests(unittest.TestCase):
    def test_rejects_non_positive_quantity(self) -> None:
        stock = Stock(sku="BOOK-01", available=5)

        with self.assertRaises(QuantityMustBePositive) as captured:
            stock.reserve(0)

        self.assertEqual(captured.exception.quantity, 0)
        self.assertEqual(stock.available, 5)

    def test_insufficient_stock_keeps_state_unchanged(self) -> None:
        stock = Stock(sku="BOOK-01", available=5)

        with self.assertRaises(InsufficientStock) as captured:
            stock.reserve(8)

        self.assertEqual(captured.exception.sku, "BOOK-01")
        self.assertEqual(captured.exception.requested, 8)
        self.assertEqual(captured.exception.available, 5)
        self.assertEqual(stock.available, 5)

    def test_success_reduces_stock(self) -> None:
        stock = Stock(sku="BOOK-01", available=5)
        stock.reserve(2)
        self.assertEqual(stock.available, 3)


class HttpMappingTests(unittest.TestCase):
    def test_stock_rejection_has_stable_public_code(self) -> None:
        failure = to_http_failure(
            InsufficientStock("BOOK-01", requested=8, available=5)
        )
        self.assertIsNotNone(failure)
        assert failure is not None
        self.assertEqual(failure.status, 409)
        self.assertEqual(failure.code, "INSUFFICIENT_STOCK")

    def test_unexpected_exception_is_not_a_business_failure(self) -> None:
        self.assertIsNone(to_http_failure(RuntimeError("internal detail")))
```

`assert failure is not None` ở đây hỗ trợ thu hẹp kiểu sau khẳng định của kiểm thử, không phải kiểm tra dữ liệu đầu vào của ứng dụng. Không dùng `assert` để bảo vệ quy tắc nghiệp vụ khi chạy thực tế, vì Python có thể bỏ các câu lệnh đó trong chế độ tối ưu hóa.

### Các lớp kiểm thử bổ sung

| Phạm vi | Điều cần xác nhận |
|---|---|
| Ca sử dụng với repository/UoW giả | Không có sản phẩm phát sinh đúng lỗi; không commit khi quy tắc từ chối; chỉ commit trên nhánh thành công |
| Adapter cơ sở dữ liệu thật | Rollback thực sự; khóa hoặc cập nhật có điều kiện hoạt động; chỉ dịch đúng lỗi driver đã quy định |
| HTTP integration | Mã trạng thái thực, schema JSON, mã lỗi ổn định, không có traceback hoặc thông tin bí mật |
| CLI | Mã thoát, phân tách `stdout`/`stderr`, chế độ JSON nếu có |
| Worker | Từ chối nghiệp vụ không tạo vòng lặp; thử lại có giới hạn; giao lại không lặp tác dụng phụ |
| Đồng thời | Hai yêu cầu cạnh tranh không làm tồn kho âm hoặc giữ vượt số hàng |

Đừng chỉ kiểm tra câu văn đầy đủ của `str(exc)`, trừ khi câu đó thực sự là một phần hợp đồng đã công bố. Kiểm tra kiểu, thuộc tính và mã công khai bền vững hơn. Kiểm thử rollback cần có cả tình huống lỗi xuất hiện sau khi đã có thay đổi trong giao dịch, không chỉ tình huống bị từ chối trước lệnh ghi đầu tiên.

## 12. Quan sát lỗi mà không gây nhiễu hoặc lộ dữ liệu

Lỗi nghiệp vụ dự kiến không nhất thiết cần một traceback ở mức `ERROR` cho mỗi lần phát sinh. Một cửa hàng thường xuyên nhận yêu cầu vượt tồn kho sẽ tạo ra quá nhiều cảnh báo nếu mọi trường hợp đều bị xem là sự cố hệ thống.

Một chính sách thực tế:

- Theo dõi số lượng lỗi theo mã ổn định, endpoint hoặc loại ca sử dụng.
- Ghi lỗi ngoài dự kiến tại boundary sở hữu xử lý cuối cùng, kèm traceback và mã tương quan.
- Ghi sự cố tạm thời có thể thử lại với mức độ và ngữ cảnh đủ để thấy xu hướng.
- Tránh log lại cùng exception ở repository, service và route nếu các bản ghi không bổ sung thông tin.
- Không đặt mã người dùng, SKU hay request ID làm nhãn metric có số lượng giá trị không giới hạn; nếu cần điều tra từng yêu cầu, dùng log hoặc trace.

Mã tương quan giúp người dùng báo một mã tham chiếu thay vì gửi lại toàn bộ dữ liệu. Sinh hoặc kiểm tra định dạng mã này tại điểm tiếp nhận; không tin tùy ý mọi nội dung header do client gửi. Không trả stack trace, tên bảng, đường dẫn triển khai hoặc chuỗi kết nối chỉ vì có một mã tham chiếu đi kèm.

## Sản phẩm mẫu: từ yêu cầu hủy đơn đến kết quả CLI

Tình huống thứ hai áp dụng cùng nguyên tắc vào hủy đơn. Dữ liệu minh họa có `O-1` đang `READY`, `O-2` đã `SHIPPED` và `O-3` đã `CANCELLED`. Quy tắc chung: đơn đã giao không thể hủy; gọi lại hủy một đơn đã hủy là thành công không thay đổi trạng thái. CLI nhận mã đơn, gọi ca sử dụng, rồi trả JSON cùng mã thoát; một HTTP adapter có thể sử dụng bảng ánh xạ tương tự nhưng phải tự tạo response thực.

Lưu nguyên khối sau thành `cancellation_demo.py`. Đây là chương trình độc lập dùng thư viện chuẩn, cú pháp Python 3.10 trở lên, không cần ghép những đoạn mã giữ hàng phía trên.

```python
import argparse
import json
import logging
import sys
from copy import deepcopy
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class OrderAlreadyShipped(Exception):
    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__("Shipped order cannot be cancelled")


class OrderNotFound(Exception):
    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__("Order was not found")


@dataclass
class Order:
    order_id: str
    state: str

    def cancel(self) -> bool:
        if self.state == "SHIPPED":
            raise OrderAlreadyShipped(self.order_id)
        if self.state == "CANCELLED":
            return False
        if self.state != "READY":
            raise RuntimeError("Unexpected stored order state")
        self.state = "CANCELLED"
        return True


def cancel_order(order_id: str, store: dict[str, Order]) -> dict[str, object]:
    working = deepcopy(store)
    order = working.get(order_id)
    if order is None:
        raise OrderNotFound(order_id)
    changed = order.cancel()
    # Công bố bản sao chỉ sau khi quy tắc hoàn tất thành công.
    store.update(working)
    return {"order_id": order_id, "state": order.state, "changed": changed}


def handle(order_id: str, store: dict[str, Order]) -> tuple[int, dict[str, object]]:
    try:
        return 0, {"status": 200, "result": cancel_order(order_id, store)}
    except OrderAlreadyShipped:
        return 3, {
            "status": 409,
            "code": "ORDER_ALREADY_SHIPPED",
            "detail": "Không thể hủy đơn đã giao.",
        }
    except OrderNotFound:
        return 4, {
            "status": 404,
            "code": "ORDER_NOT_FOUND",
            "detail": "Không tìm thấy đơn phù hợp.",
        }
    except Exception:
        logger.exception("Unhandled cancellation failure")
        return 1, {
            "status": 500,
            "code": "INTERNAL_ERROR",
            "detail": "Không thể hoàn tất yêu cầu.",
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("order_id")
    args = parser.parse_args()
    store = {
        "O-1": Order("O-1", "READY"),
        "O-2": Order("O-2", "SHIPPED"),
        "O-3": Order("O-3", "CANCELLED"),
    }
    exit_code, payload = handle(args.order_id, store)
    stream = sys.stdout if exit_code == 0 else sys.stderr
    print(json.dumps(payload, ensure_ascii=False), file=stream)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy `python cancellation_demo.py O-1` nhận JSON sau trên `stdout`, mã thoát `0`:

```json
{"status": 200, "result": {"order_id": "O-1", "state": "CANCELLED", "changed": true}}
```

Chạy với `O-2` nhận JSON sau trên `stderr`, mã thoát `3`; đơn vẫn ở `SHIPPED`:

```json
{"status": 409, "code": "ORDER_ALREADY_SHIPPED", "detail": "Không thể hủy đơn đã giao."}
```

Chạy với `MISSING` trả `404`, mã `ORDER_NOT_FOUND` và mã thoát `4`. Ca biên `O-3` trả `200`, `changed: false`, mã thoát `0`: hành động đã đạt trạng thái mong muốn nên không bị báo lỗi. Mỗi lần chạy CLI tạo lại dữ liệu mẫu; để kiểm tra gọi lại trong cùng phiên, gọi `handle("O-1", store)` hai lần với cùng dictionary và kiểm tra lần sau không đổi trạng thái.

**Phân tích thiết kế:**

1. `Order.cancel()` chỉ biết trạng thái và ngoại lệ có nghĩa, không biết JSON, HTTP hoặc mã thoát. Hai ngoại lệ nhỏ phân biệt điều kiện của miền và điều kiện tìm kiếm của ca sử dụng; có thể thêm lớp cơ sở khi thực sự cần xử lý chung.
2. Ca sử dụng xử lý trên bản sao rồi mới công bố thay đổi, nên nhánh bị từ chối không sửa dữ liệu gốc. Đây là adapter bộ nhớ đơn luồng phục vụ minh họa, **không phải** giao dịch bền vững, cơ chế khóa đồng thời hay thay thế cho Unit of Work cơ sở dữ liệu.
3. Boundary ánh xạ rõ hai kiểu lỗi đã biết; `RuntimeError` do trạng thái lạ đi vào nhánh nội bộ có log, không bị giả thành “không tìm thấy”. JSON công khai không chứa `str(exc)` hay dữ liệu chẩn đoán.
4. Chính sách gọi lại hủy đã được quy định bằng `changed: false`. Điều này không tự giải quyết gửi email hai lần hoặc các tác dụng phụ ngoài tiến trình; khi bổ sung những việc đó vẫn cần idempotency và cơ chế phối hợp riêng.

CLI minh họa có chẩn đoán nội bộ trên `stderr` khi gặp lỗi bất ngờ, nên chưa phải chế độ lỗi JSON thuần cho mọi tình huống. Khi triển khai `--json`, cấu hình logger sang file hoặc bộ thu log riêng để không trộn traceback vào luồng JSON, như yêu cầu ở phần CLI.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao gây vấn đề | Hướng thay thế |
|---|---|---|
| Miền phát sinh ngoại lệ HTTP | Gắn nghiệp vụ với một framework và một giao thức | Ngoại lệ miền độc lập; ánh xạ ở HTTP adapter |
| `except Exception: return None` trong repository | Không phân biệt “không có dữ liệu” với “không truy cập được dữ liệu” | `None` chỉ cho vắng mặt; lỗi hạ tầng được truyền hoặc dịch có chủ đích |
| Mọi ngoại lệ đều thành lỗi 400 | Đổ lỗi lập trình và hạ tầng cho caller | Phân loại, allowlist lỗi công khai, fallback 500 |
| Trả trực tiếp `str(exc)` hoặc `exc.__dict__` | Có thể lộ chi tiết nội bộ và làm hợp đồng phụ thuộc câu chữ | Bộ trình bày có thông điệp và trường được phép công khai |
| Thêm `http_status` vào mọi ngoại lệ | Một lỗi bị khóa vào một kênh và một chính sách | Giữ ý nghĩa trong lõi; mỗi adapter có chính sách chuyển riêng |
| Bắt lỗi rồi vẫn commit | Có thể lưu thay đổi dở dang | Để ngoại lệ thoát giao dịch; trình bày sau rollback |
| Tự động retry mọi thất bại | Lặp thao tác bị cấm hoặc nhân đôi tác dụng phụ | Chỉ retry trường hợp đã nhận diện và có cơ chế an toàn |
| Chỉ tạo coroutine bên trong `try` | Không bắt lỗi phát sinh khi coroutine được thực thi ở nơi khác | Bao quanh chính thao tác `await` tại boundary phù hợp |
| Catch lớp cơ sở và mặc định mọi lớp con là lỗi người dùng | Lỗi mới có thể bị phân loại sai mà không ai biết | Ánh xạ rõ các kiểu đã công bố; phát hiện phần chưa ánh xạ |

## Bài thực hành

### Bài 1. Lập hợp đồng trình bày thất bại

Đầu vào gồm bốn ngoại lệ độc lập: `QuantityMustBePositive(0)`, `InsufficientStock("BOOK-01", 8, 5)`, `ProductNotFound("MISSING")` và `RuntimeError("secret connection detail")`. Dùng chính sách HTTP và CLI đã nêu trong bài. Đầu ra là bảng bốn dòng gồm kiểu ngoại lệ, mã HTTP, mã lỗi công khai, mã thoát CLI và quyết định có được công khai thông điệp gốc hay không. Giải thích vì sao lỗi cuối không được xem là dữ liệu đầu vào sai.

### Bài 2. Kiểm chứng thất bại sau khi đã thay đổi bản làm việc

Giả sử UoW giả tải bản sao của `Stock("BOOK-01", 5)`. Lệnh giữ `2` đơn vị đã giảm bản làm việc còn `3`, nhưng `save()` phát sinh `StorageTemporarilyUnavailable` trước khi `commit()` được gọi. UoW có bộ đếm commit, cờ rollback và kho dữ liệu gốc riêng. Hãy viết kịch bản kiểm thử hoặc bảng các khẳng định cho: kết quả HTTP, số commit, trạng thái rollback, tồn kho bền vững và cách xử lý đối tượng bản sao sau lỗi. Thêm ca đối chứng thành công với cùng dữ liệu đầu vào, không gây lỗi `save()`.

### Bài 3. Thiết kế worker khi thông điệp được giao lại

Kho ban đầu có `5` đơn vị `BOOK-01`. Thông điệp `C-17` yêu cầu giữ `2`; lần xử lý đầu commit thành công nhưng chưa ACK thì kết nối broker mất. Broker giao lại đúng `C-17`. Hãy thiết kế bảng trạng thái và giả mã cho hai lần nhận, chỉ rõ dữ liệu khử trùng lặp phải ghi ở đâu. Đầu ra phải chứng minh tồn kho cuối bằng `3`, chỉ có một lần giữ hàng, và xác định lúc được ACK. Bổ sung nhánh độc lập `C-18` có số lượng `0`: ghi kết quả gì và có retry cùng lệnh không?

### Bài 4. Mở rộng một quy tắc mới

Mở rộng ví dụ bằng quy tắc: một yêu cầu chỉ được giữ tối đa `20` đơn vị của một sản phẩm. Trong bài này, đó là quy tắc chung cho mọi kênh. Các ca độc lập cần kiểm thử là `(tồn kho=100, số lượng=0)`, `(100, 20)`, `(100, 21)` và `(5, 25)`. Đầu ra gồm thiết kế ngoại lệ, vị trí kiểm tra, ánh xạ cho API/CLI/worker và bảng kết quả kiểm thử với tồn kho cuối, có/không commit. Hãy tự xác định trước khi viết mã:

1. Quy tắc này thuộc miền hay chỉ thuộc giao diện hiện tại?
2. Có cần một loại ngoại lệ mới để bên gọi phân biệt với “không đủ hàng” không?
3. Những dữ kiện nào ngoại lệ cần giữ, và dữ kiện nào được công khai?
4. API, CLI và worker nên chuyển thất bại đó thành kết quả nào?
5. Nếu số lượng là 25 và tồn kho chỉ có 5, quy tắc nào được kiểm tra trước? Thứ tự đó có phải hợp đồng cần giữ ổn định không?
6. Khi quy tắc bị từ chối, làm sao chứng minh không có thay đổi được commit?

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Bảng theo hợp đồng của bài học:

| Ngoại lệ | HTTP | Mã công khai | CLI | Công khai thông điệp gốc? |
|---|---:|---|---:|---|
| `QuantityMustBePositive` | 422 | `INVALID_QUANTITY` | 2 | Không; dùng thông điệp đã duyệt |
| `InsufficientStock` | 409 | `INSUFFICIENT_STOCK` | 3 | Không; không tự công khai tồn kho |
| `ProductNotFound` | 404 | `PRODUCT_NOT_FOUND` | 4 | Không; dùng thông điệp đã duyệt |
| `RuntimeError` | 500 | `INTERNAL_ERROR` | 1 | Không; ghi chẩn đoán trong log có kiểm soát |

`RuntimeError` không thuộc allowlist nghiệp vụ; không có bằng chứng caller gây ra nó. Biến nó thành 400 sẽ vừa phân loại sai vừa có thể làm lộ chuỗi kết nối nếu dùng `str(exc)`.

**Bài 2.** Nhánh lỗi trả `503 / STORAGE_UNAVAILABLE`, commit bằng `0`, rollback được gọi, dữ liệu gốc vẫn bằng `5`. Bản sao có thể vẫn bằng `3` trong bộ nhớ nên phải bỏ khỏi phạm vi sử dụng, không trả nó như trạng thái đã lưu. Nhánh đối chứng trả thành công với `remaining=3`, commit bằng `1`, không rollback giao dịch đã commit. Các khẳng định này phân biệt trạng thái bền vững với trạng thái Python tạm thời và phát hiện lỗi nuốt exception rồi commit.

**Bài 3.** Đặt khóa duy nhất theo định danh lệnh trong cùng cơ sở dữ liệu/giao dịch với cập nhật tồn kho. Giả mã trong một giao dịch: kiểm tra bản ghi lệnh; nếu đã có kết quả hoàn tất thì đọc lại kết quả; nếu chưa có thì giữ hàng và ghi kết quả cùng định danh lệnh; commit; sau đó ACK. Ràng buộc duy nhất hoặc cơ chế khóa phải xử lý được hai lần nhận đồng thời, không chỉ kiểm tra rồi ghi rời nhau.

| Lần nhận | Bản ghi lệnh trước xử lý | Hành động | Tồn kho sau commit | ACK |
|---|---|---|---:|---|
| `C-17`, lần đầu | Chưa có | Giữ 2 và lưu kết quả cùng giao dịch | 3 | Chưa gửi được do mất kết nối |
| `C-17`, giao lại | Đã có kết quả thành công | Dùng lại kết quả, không giữ thêm | 3 | Gửi sau khi xác nhận kết quả đã bền vững |

Với `C-18`, ghi kết quả `REJECTED / INVALID_QUANTITY` theo thiết kế kết quả bền vững rồi ACK; không retry mù quáng cùng dữ liệu không hợp lệ. Nếu việc ghi kết quả từ chối thất bại, chưa ACK chỉ vì đã bắt được lỗi miền. Lưu dấu lệnh và thay đổi kho tách giao dịch sẽ tạo khoảng trống có thể gây giữ hàng hai lần.

**Bài 4.** Một hướng tự đối chiếu: nếu giới hạn 20 là quy tắc chung của nghiệp vụ, miền cần bảo vệ nó cho mọi kênh. Có thể dùng `ReservationLimitExceeded` chứa số lượng yêu cầu và giới hạn. Kiểm tra giới hạn trước khi giảm tồn kho; định nghĩa rõ ưu tiên giữa các lỗi; bổ sung ánh xạ ở từng giao diện và kiểm thử ca biên 20/21. Nếu giới hạn chỉ dành cho một gói API, còn công cụ nội bộ được phép khác, không nên đóng cứng quy tắc đó vào mọi đối tượng `Stock`; cần đặt tại chính sách của ca sử dụng tương ứng.

Với giả định đã cho, chọn thứ tự: số lượng dương → giới hạn mỗi lệnh → đủ tồn kho. Mã công khai `RESERVATION_LIMIT_EXCEEDED` có thể ánh xạ HTTP 422, CLI 3 và worker `REJECTED` không retry cùng lệnh. Đây là lựa chọn hợp đồng cần tài liệu hóa, không phải chuẩn mã bắt buộc. Ngoại lệ chỉ cần `quantity` và `limit`; không cần gắn mã HTTP vào lớp miền.

| Tồn kho đầu | Số lượng | Kết quả | Tồn kho cuối | Commit |
|---:|---:|---|---:|---|
| 100 | 0 | `QuantityMustBePositive` | 100 | Không |
| 100 | 20 | Thành công | 80 | Có |
| 100 | 21 | `ReservationLimitExceeded` | 100 | Không |
| 5 | 25 | `ReservationLimitExceeded` theo thứ tự đã chọn | 5 | Không |

Kiểm thử cả kiểu ngoại lệ, thuộc tính và bộ đếm commit; kiểm tra chỉ câu thông báo không chứng minh được tính nguyên tử của thao tác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `InsufficientStock` không nên kế thừa ngoại lệ HTTP dù ứng dụng hiện chỉ có API?
2. Khi nào repository trả `None` hợp lý, và tại sao mất kết nối không thuộc trường hợp đó?
3. Vì sao thay đổi ngôn ngữ thông báo không được làm thay đổi cách client phân nhánh xử lý lỗi?
4. Rollback cơ sở dữ liệu có khôi phục đối tượng Python và thu hồi email đã gửi không? Điều này ảnh hưởng gì đến vị trí boundary?
5. Tạo coroutine bên trong `try` rồi `await` bên ngoài có bắt được lỗi phát sinh khi thực thi không? Cần thay đổi gì?
6. Một phản hồi 503 sau lỗi commit có chứng minh thao tác chưa gây tác dụng phụ không? Client cần khả năng nào để phục hồi an toàn?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Miền sẽ phụ thuộc framework và chính sách HTTP, khiến CLI hoặc worker khó tái sử dụng. Giữ ngoại lệ độc lập rồi ánh xạ ở adapter cho phép mỗi kênh dùng cùng ý nghĩa thất bại.
2. `None` hợp lý khi truy vấn thành công nhưng không có đối tượng. Lỗi kết nối không cho biết đối tượng có tồn tại hay không, nên phải truyền hoặc dịch lỗi hạ tầng thay vì giả thành vắng mặt.
3. Câu văn có thể được sửa hoặc dịch; giao thức phân nhánh phải dùng kiểu ngoại lệ nội bộ và mã công khai ổn định. Nếu client đọc chuỗi thông báo, thay đổi biên tập sẽ phá hợp đồng.
4. Không. Rollback chỉ bao phủ tài nguyên của giao dịch, không tự sửa lại mọi đối tượng hay thu hồi email. Để exception thoát UoW rồi trình bày ở ngoài; bỏ bản sao cũ và phối hợp tác dụng phụ bằng outbox hoặc cơ chế phù hợp.
5. Không bắt được bằng khối `try` chỉ bao quanh việc tạo coroutine, vì lỗi xuất hiện khi coroutine chạy. Đặt chính `await use_case()` trong `try` của boundary bất đồng bộ, đồng thời truyền đúng tín hiệu hủy theo runtime.
6. Không. Commit có thể đã hoàn tất nhưng bên gọi chưa nhận được xác nhận. Client cần định danh idempotency hoặc khả năng truy vấn/đối soát kết quả; retry không có bảo vệ có thể lặp tác dụng phụ.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi thất bại công khai có loại ngữ nghĩa rõ ràng: đầu vào, miền, ca sử dụng hay hạ tầng; không ánh xạ mọi `ValueError` thành lỗi caller.
- [ ] Miền và ca sử dụng không import framework HTTP, không in terminal và không điều khiển ACK của broker.
- [ ] Mỗi loại lỗi đã công bố có mã HTTP hoặc mã thoát đúng hợp đồng; loại chưa ánh xạ có fallback nội bộ và kiểm thử phát hiện.
- [ ] Phản hồi chỉ chứa trường cho phép; không có `str(exc)`, traceback, token hoặc tồn kho chi tiết ngoài chính sách.
- [ ] Ngoại lệ thoát UoW khi thao tác thất bại; kiểm thử sau thay đổi tạm thời chứng minh không commit dở dang.
- [ ] Chỉ công bố thành công sau commit; đối tượng từ giao dịch lỗi không được tái sử dụng như dữ liệu đã lưu.
- [ ] `stdout` và `stderr` đúng hợp đồng CLI; chế độ JSON không trộn log hay traceback vào payload.
- [ ] Worker chỉ ACK sau khi ghi kết quả cần thiết bền vững; lệnh bị từ chối không retry vô hạn.
- [ ] Ca giao lại sau commit nhưng trước ACK đã có kiểm thử khử trùng lặp và chống lặp tác dụng phụ.
- [ ] Boundary ASGI bao quanh thao tác `await`; hủy tác vụ, streaming và tác vụ hậu response có chính sách riêng.
- [ ] Kiểm thử phủ số lượng 0, thiếu hàng, thiếu sản phẩm, lỗi hạ tầng và lỗi ngoài dự kiến với mã công khai ổn định.
- [ ] Lỗi bất ngờ được log tại boundary sở hữu cuối cùng, có mã tương quan hợp lệ và không bị ghi lặp ở mọi lớp.

## Kết luận

Ngoại lệ nghiệp vụ là ngôn ngữ mô tả một thao tác bị từ chối, không phải response HTTP được giấu trong phần lõi. Giữ quy tắc và dữ kiện ở miền hoặc ca sử dụng; dịch lỗi hạ tầng đúng nơi hiểu nó; để giao diện lựa chọn cách phản hồi. Khi kết hợp thiết kế đó với giao dịch rõ ràng, idempotency cho thao tác có thể lặp, thông tin công khai có kiểm soát và kiểm thử nhánh thất bại, cùng một ứng dụng Python có thể phục vụ CLI, web và worker mà không nhân bản hoặc làm sai ý nghĩa nghiệp vụ.

## Tài liệu tham khảo

1. [Python Tutorial — Errors and Exceptions](https://docs.python.org/3/tutorial/errors.html)  
   Tra cứu ngoại lệ do người dùng định nghĩa, truyền ngoại lệ, exception chaining và dọn dẹp tài nguyên khi xử lý thất bại.
2. [Python Standard Library — Built-in Exceptions](https://docs.python.org/3/library/exceptions.html)  
   Tra cứu cây kế thừa `Exception`/`BaseException`, thuộc tính nguyên nhân và lý do không bắt tín hiệu dừng như lỗi nghiệp vụ thông thường.
3. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)  
   Đối chiếu ngữ nghĩa mã trạng thái 4xx/5xx trước khi công bố hợp đồng ánh xạ lỗi HTTP của API.
4. [Python Standard Library — unittest](https://docs.python.org/3/library/unittest.html)  
   Tra cứu `assertRaises`, kiểm tra thuộc tính ngoại lệ và các assertion dùng kiểm chứng trạng thái sau thất bại.
