# Kết nối middleware, signal, management command và Django REST Framework với nghiệp vụ Django

> **Trọng tâm bài học:** Nối middleware, signal, management command và DRF vào cùng một luồng nghiệp vụ Django mà không nhân bản quy tắc chuyển trạng thái. **Nguyên tắc cốt lõi:** Đặt quyết định nghiệp vụ trong service có ranh giới transaction rõ ràng; để mỗi adapter chỉ xử lý trách nhiệm của nó và không coi `post_save` hay `on_commit` là bảo đảm giao tác với hệ thống bên ngoài.

## Mục tiêu học tập

- Phân loại trách nhiệm HTTP, nghiệp vụ, phản ứng kỹ thuật và vận hành để chọn đúng middleware, service, signal hoặc command.
- Thiết kế luồng xác nhận đơn qua DRF có kiểm tra quyền, giá, hạn và nhánh gọi lại an toàn.
- Phân biệt thời điểm `post_save`, commit ngoài cùng và callback `on_commit` để tránh tác dụng phụ sai khi rollback.
- Xây dựng command hết hạn đơn có dry-run, chia lô theo khóa chính và kiểm tra lại điều kiện dưới khóa.
- Kiểm chứng hợp đồng API, sự nhất quán giữa đơn và outbox, cùng tác dụng phụ cache bằng các ca kiểm thử phù hợp.

Django có nhiều điểm mở rộng, nhưng có điểm mở rộng không có nghĩa là nên đặt mọi quy tắc ở đó. Một đơn hàng được xác nhận từ API, màn hình quản trị hay một công cụ nội bộ vẫn phải tuân thủ cùng điều kiện. Ngược lại, việc gắn mã theo dõi cho HTTP không nên trở thành điều kiện để xử lý đơn hàng từ dòng lệnh.

Bài này xây dựng một lát cắt ứng dụng Python dùng Django: xem đơn hàng qua Django REST Framework (DRF), xác nhận đơn qua một hàm nghiệp vụ, xóa bộ nhớ đệm sau khi dữ liệu được lưu và hết hạn đơn nháp bằng management command. Trọng tâm là nối các thành phần thành một luồng có ranh giới rõ ràng, có thể kiểm thử và vận hành, thay vì chỉ biết cú pháp từng hook.

## 1. Chọn đúng nơi đặt trách nhiệm

| Thành phần | Phạm vi thích hợp | Ví dụ trong bài | Không nên gánh |
|---|---|---|---|
| Middleware | Mối quan tâm chung của chu trình HTTP | Gắn `request_id` vào request và response | Xác nhận đơn, trừ kho, gửi email cho khách |
| Signal | Phản ứng nhỏ với sự kiện kỹ thuật của Django | Xóa cache khi một `Order` được `save()` | Toàn bộ quy trình đặt hàng hoặc bảo đảm giao thông điệp |
| Hàm nghiệp vụ | Quy tắc và chuyển trạng thái của miền bài toán | Kiểm tra chủ đơn, giá, hạn và xác nhận đơn | Mã HTTP, đối tượng `Request`, định dạng JSON |
| Management command | Điểm vào từ terminal, lịch chạy hoặc thao tác vận hành | Hết hạn các đơn nháp đã quá hạn | Một bản sao khác của quy tắc xác nhận/hết hạn |
| DRF | Chuyển đổi giữa HTTP và lời gọi ứng dụng | Xác thực, kiểm tra đầu vào, phân quyền truy cập, trả JSON | Nơi duy nhất bảo vệ tính đúng của dữ liệu |
| Transaction và cơ sở dữ liệu | Bảo đảm tính nguyên tử và phối hợp truy cập đồng thời | Khóa đơn, ghi trạng thái cùng bản ghi sự kiện | Bảo đảm một email hay HTTP request bên ngoài chắc chắn đã được gửi |

“Hàm nghiệp vụ” trong bài là một hàm Python thông thường trong `services.py`. Django không bắt buộc tên thư mục hay lớp service nào. Ta tách hàm vì cần dùng lại quy tắc từ nhiều điểm vào và cần nhìn rõ transaction bắt đầu, kết thúc ở đâu.

Sơ đồ dưới thể hiện một lần xác nhận mới thành công, không có transaction bao ngoài service. Lời gọi signal được tách ra để nhìn rõ nó do ORM phát trong quá trình lưu, còn callback chỉ chạy sau commit.

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Adapter as Middleware và DRF
    participant Service as confirm_order
    participant DB as Cơ sở dữ liệu
    participant Hook as Signal và callback
    participant Cache as Cache tổng quan
    participant Relay as Bộ phát outbox độc lập
    Client->>Adapter: POST confirm và expected_total
    Adapter->>Adapter: Gắn request_id, xác thực và lọc đơn
    Adapter->>Service: Gọi với actor và dữ liệu đã kiểm tra
    Service->>DB: Mở transaction, khóa dòng và đọc đơn
    Service->>Service: Kiểm tra quyền, giá, trạng thái và hạn
    Service->>DB: Lưu Order thành confirmed
    Service->>Hook: ORM phát post_save trong lúc lưu
    Hook->>Hook: Đăng ký xóa cache bằng on_commit
    Service->>DB: Ghi OutboxEvent
    Service->>DB: Commit transaction
    Service->>Hook: Thực thi callback sau commit
    Hook->>Cache: Xóa khóa tổng quan
    Service-->>Adapter: Trả Order đã xác nhận
    Adapter-->>Client: JSON và X-Request-ID
    Relay->>DB: Đọc sự kiện chưa phát để xử lý tiếp
```

Đường terminal đi qua `expire_orders` rồi gọi `expire_order()` cho từng ứng viên. Service này cũng khóa và kiểm tra lại đơn trước khi lưu, kích hoạt signal và xóa cache sau commit, nhưng không tạo sự kiện xác nhận.

Hai điểm vào dùng chung lớp dữ liệu và các hàm nghiệp vụ; command không cần giả lập HTTP để gọi lại API của chính ứng dụng.

## 2. Tình huống và cấu trúc tối thiểu

Giả sử ứng dụng quản lý đơn dịch vụ với các quy tắc:

- Đơn thuộc một khách hàng và ban đầu ở trạng thái `draft`.
- Khách hàng sở hữu đơn hoặc nhân viên được phép xác nhận đơn.
- Chỉ đơn nháp còn hạn, có tổng tiền dương mới được xác nhận.
- Khách gửi lại số tiền mình đã nhìn thấy. Máy chủ so sánh với giá trong cơ sở dữ liệu, không lấy giá khách gửi làm giá mới.
- Xác nhận lại một đơn đã xác nhận, với cùng giá, không tạo thêm sự kiện xác nhận.
- Đơn nháp có `expires_at <= cutoff` có thể chuyển sang `expired` bằng công cụ vận hành.
- Việc xác nhận phải ghi cả trạng thái đơn và sự kiện cần xử lý tiếp, hoặc không ghi cả hai.

Phạm vi ví dụ chưa có thanh toán, giữ tồn kho, đa tiền tệ hoặc hoàn tác xác nhận. Nếu bổ sung những nghiệp vụ đó, phải thiết kế lại điều kiện chuyển trạng thái và chính sách lặp yêu cầu, không chỉ gắn thêm một signal.

Cấu trúc minh họa:

```text
config/
  settings.py
  urls.py
orders/
  __init__.py
  apps.py
  models.py
  services.py
  middleware.py
  signals.py
  serializers.py
  views.py
  urls.py
  management/
    __init__.py
    commands/
      __init__.py
      expire_orders.py
  tests.py
```

Các đoạn mã dùng một cơ sở dữ liệu mặc định, model người dùng cấu hình qua `AUTH_USER_MODEL`, thời gian có múi giờ và một dự án Django đã cài Django REST Framework. Khi triển khai thật, khóa phiên bản phụ thuộc, tạo migration và chạy kiểm thử trên hệ quản trị cơ sở dữ liệu sẽ dùng ở production.

### Model và bản ghi công việc sau commit

```python
# orders/models.py
from django.conf import settings
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Nháp"
        CONFIRMED = "confirmed", "Đã xác nhận"
        EXPIRED = "expired", "Đã hết hạn"

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    expires_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "expires_at"]),
        ]


class OutboxEvent(models.Model):
    event_key = models.CharField(max_length=100, unique=True)
    topic = models.CharField(max_length=100)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
```

`OutboxEvent` là bản ghi bền vững về việc cần phát một sự kiện. Đây chưa phải hàng đợi hoàn chỉnh và chưa gửi email hay gọi hệ thống bên ngoài. `published_at` để một tiến trình phát sự kiện cập nhật sau này.

Khóa duy nhất `event_key` bổ sung hàng rào chống tạo trùng. Nó không thay thế khóa dòng hay kiểm tra trạng thái. Các ràng buộc dữ liệu như tổng tiền không âm, hoặc `confirmed_at` phù hợp với trạng thái, cũng nên được cân nhắc ở cơ sở dữ liệu nếu chúng là bất biến áp dụng cho mọi đường ghi. `choices` trên field không tự biến mọi thao tác ghi SQL thành hợp lệ; `Model.save()` cũng không tự gọi `full_clean()`.

## 3. Đặt chuyển trạng thái vào một hàm nghiệp vụ rõ ràng

Hàm sau không biết JSON, DRF hay mã HTTP. Nó nhận dữ liệu ứng dụng cần, truy vấn lại đơn trong transaction và tự kiểm tra những điều kiện quan trọng.

```python
# orders/services.py
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Order, OutboxEvent


class OrderError(Exception):
    code = "order_error"


class OrderNotFound(OrderError):
    code = "order_not_found"


class OrderAccessDenied(OrderError):
    code = "order_access_denied"


class OrderPriceChanged(OrderError):
    code = "order_price_changed"


class OrderStateError(OrderError):
    code = "order_state_conflict"


def _locked_order(order_id):
    try:
        return Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist as exc:
        raise OrderNotFound("Không tìm thấy đơn hàng.") from exc


@transaction.atomic
def confirm_order(*, order_id: int, actor, expected_total: Decimal) -> Order:
    order = _locked_order(order_id)

    if not actor.is_authenticated:
        raise OrderAccessDenied("Cần đăng nhập để xác nhận đơn.")
    if not (actor.is_staff or order.customer_id == actor.pk):
        raise OrderAccessDenied("Không được xác nhận đơn của người khác.")

    if expected_total != order.total:
        raise OrderPriceChanged("Giá đơn đã thay đổi; cần xem lại trước khi xác nhận.")

    # Lặp lại yêu cầu thành công không làm phát sinh thêm sự kiện.
    if order.status == Order.Status.CONFIRMED:
        return order

    if order.status != Order.Status.DRAFT:
        raise OrderStateError("Chỉ có thể xác nhận đơn nháp.")
    if order.total <= Decimal("0"):
        raise OrderStateError("Tổng tiền của đơn phải lớn hơn 0.")

    now = timezone.now()
    if order.expires_at <= now:
        raise OrderStateError("Đơn đã quá hạn xác nhận.")

    order.status = Order.Status.CONFIRMED
    order.confirmed_at = now
    order.save(update_fields=["status", "confirmed_at"])

    OutboxEvent.objects.create(
        event_key=f"order.confirmed:{order.pk}",
        topic="order.confirmed",
        payload={
            "order_id": order.pk,
            "customer_id": order.customer_id,
        },
    )
    return order


@transaction.atomic
def expire_order(*, order_id: int, cutoff) -> bool:
    """Thao tác nội bộ; chỉ được gọi từ điểm vào vận hành được tin cậy."""
    order = _locked_order(order_id)
    if order.status != Order.Status.DRAFT or order.expires_at > cutoff:
        return False

    order.status = Order.Status.EXPIRED
    order.save(update_fields=["status"])
    return True
```

### Vì sao phải đọc lại và khóa đơn?

Nếu hai request cùng đọc trạng thái `draft` rồi cùng lưu `confirmed`, cả hai có thể tạo tác dụng phụ. `select_for_update()` trong transaction yêu cầu khóa dòng trên hệ cơ sở dữ liệu hỗ trợ phù hợp. Request sau phải đọc trạng thái sau khi request trước hoàn tất, rồi đi vào nhánh trả về đơn đã xác nhận.

Điều này có một điều kiện quan trọng: các đường ghi khác cũng phải tuân thủ giao thức. Một đoạn mã cập nhật trực tiếp trạng thái, bỏ qua service, vẫn có thể phá bất biến. Không mở trường `status` để client tùy ý `PATCH`, rồi cho rằng service đã bảo vệ toàn hệ thống.

SQLite không cung cấp cùng hành vi khóa dòng như PostgreSQL. Test tuần tự chạy được trên SQLite không chứng minh tính đúng khi nhiều request đồng thời. Những bài kiểm tra cạnh tranh cần chạy trên hệ cơ sở dữ liệu thực tế, với transaction và kết nối độc lập.

### Kiểm tra đầu vào và kiểm tra nghiệp vụ khác nhau

- “`expected_total` phải là một số thập phân dương” có thể kiểm tra trước khi khóa.
- “`expected_total` còn trùng với giá hiện tại của đơn không?” phải kiểm tra với dữ liệu trong cơ sở dữ liệu, dưới cơ chế đồng bộ thích hợp.
- “Người này có được xác nhận đơn không?” cần kiểm tra ở điểm vào và vẫn phải được service bảo vệ khi có nhiều loại điểm vào.

`actor.is_staff` trong bài là chính sách minh họa, không phải mặc định bắt buộc của Django. Với tổ chức lớn hơn, nên thay bằng quyền cụ thể, vai trò nghiệp vụ hoặc chính sách được kiểm thử; không mặc nhiên cho mọi tài khoản nhân viên quyền thực hiện mọi hành động.

`expire_order()` không nhận người dùng vì nó là thao tác hệ thống. Vì vậy, quyền truy cập terminal, lịch chạy và tài khoản triển khai là ranh giới bảo vệ của đường gọi này. Không biến nó thành endpoint công khai mà thiếu phân quyền.

### Transaction không bao trùm thế giới bên ngoài

Nếu `OutboxEvent.objects.create()` thất bại, thay đổi trên `Order` bị rollback. Nếu trong transaction ta gửi email trực tiếp rồi mới gặp lỗi, email đã gửi không thể rollback cùng cơ sở dữ liệu.

Có hai mức cần phân biệt:

1. `transaction.on_commit(callback)` chỉ chạy callback khi transaction thành công. Cách này tránh thực hiện tác dụng phụ do một transaction bị rollback.
2. Outbox ghi ý định xử lý vào cơ sở dữ liệu ngay trong transaction. Nó giúp phục hồi khi tiến trình ứng dụng dừng sau commit nhưng trước khi gọi hàng đợi hoặc dịch vụ bên ngoài.

Một callback sau commit vẫn có thể không chạy nếu tiến trình dừng đúng thời điểm. Một lần phát từ outbox cũng có thể bị lặp nếu tiến trình đã gửi nhưng dừng trước khi đánh dấu `published_at`. Bộ phát cần retry, quan sát lỗi và cơ chế phối hợp nhiều worker; bên nhận cần khử trùng theo khóa sự kiện hoặc xử lý idempotent. Không gọi cơ chế này là “gửi đúng một lần” chỉ vì có một bản ghi trong bảng.

## 4. Middleware: bao quanh HTTP, không điều khiển đơn hàng

Ta muốn hỗ trợ người vận hành tìm cùng một request trong log và ở phía client. Middleware gắn một mã ngắn vào request và response, nhưng không đọc body hay sửa dữ liệu nghiệp vụ.

```python
# orders/middleware.py
import re
from uuid import uuid4


REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        supplied = request.headers.get("X-Request-ID", "")
        if REQUEST_ID_PATTERN.fullmatch(supplied):
            request.request_id = supplied
        else:
            request.request_id = uuid4().hex

        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response
```

Đăng ký middleware trong `settings.py`, sau khi danh sách `MIDDLEWARE` hiện có đã được khai báo:

```python
MIDDLEWARE.insert(0, "orders.middleware.RequestIdMiddleware")
```

Thứ tự này cho middleware cơ hội bao quanh các response trả sớm từ những middleware phía trong. Request đi từ đầu danh sách xuống; response đi theo chiều ngược lại. Nếu một middleware trả response sớm, các thành phần phía trong nó không được gọi.

Middleware trên không dùng `request.user`, nên không cần chờ `AuthenticationMiddleware`. Nếu một middleware cần người dùng từ session của Django, nó phải đứng sau `SessionMiddleware` và `AuthenticationMiddleware`. Cơ chế xác thực riêng của DRF được thực hiện tại lớp xử lý DRF; không giả định middleware luôn nhìn thấy tài khoản do DRF xác thực.

Một log ở view hoặc service adapter có thể thêm mã đã gắn:

```python
logger.info(
    "order_confirm_requested",
    extra={
        "request_id": getattr(request, "request_id", None),
        "actor_id": request.user.pk,
        "order_id": order.pk,
    },
)
```

Đoạn log là cách sử dụng minh họa tại nơi đã có `logger`, `request`, `order`; nó không phải lệnh đặt vào phần đầu module. Không log token, cookie, toàn bộ payload nhạy cảm hoặc thông tin thanh toán để đổi lấy khả năng truy vết.

### Các giới hạn phải biết

- Header do client cung cấp vẫn là dữ liệu không đáng tin. Kiểm tra ký tự và độ dài chỉ giúp tránh giá trị quá dài hoặc chứa ký tự điều khiển; nó không chứng minh nguồn gửi.
- `request_id` là mã tương quan, không phải thông tin xác thực và không phải khóa chống lặp nghiệp vụ. Hai request dùng cùng mã vẫn là hai request khác nhau.
- Gắn thuộc tính lên request an toàn hơn biến toàn cục dùng chung. Nếu cần truyền ngữ cảnh qua tác vụ bất đồng bộ, phải thiết kế phạm vi ngữ cảnh và dọn ngữ cảnh đúng cách; không dùng một biến toàn cục để nhớ “request hiện tại”.
- Không đọc toàn bộ response streaming để ghi log. Nội dung có thể chưa được sinh tại lúc middleware nhận đối tượng response.
- Ví dụ là middleware đồng bộ. Khi triển khai ASGI, đừng chỉ đổi `def` thành `async def`: phải xem xét khả năng sync/async của chuỗi middleware và các thao tác I/O. Chạy dưới ASGI không tự biến ORM đồng bộ hoặc thư viện HTTP chặn thành bất đồng bộ.

Xác nhận đơn trong middleware sẽ làm mờ điểm kích hoạt, khó áp dụng cho terminal và khó trả lỗi nghiệp vụ đúng nghĩa. Giữ middleware nhẹ và có tính chung cho HTTP.

## 5. Signal: phản ứng với việc lưu, không thay thế một use case

Giả sử có cache tổng quan theo khách hàng với khóa `orders:summary:<database_alias>:<customer_id>`. Khi đơn được lưu, ta muốn loại bỏ bản tổng quan cũ. Đây là tác dụng phụ phụ trợ: cache lỗi không được biến một đơn đã commit thành thông báo “chưa xác nhận”.

```python
# orders/signals.py
import logging

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Order


logger = logging.getLogger(__name__)


def _delete_summary_cache(key):
    try:
        cache.delete(key)
    except Exception:
        # Cô lập lỗi cache phụ trợ, nhưng vẫn để lại dấu vết vận hành.
        logger.exception("order_summary_cache_delete_failed", extra={"key": key})


@receiver(
    post_save,
    sender=Order,
    dispatch_uid="orders.invalidate_summary_after_order_save",
)
def invalidate_order_summary(sender, instance, raw, using, **kwargs):
    if raw:
        return

    key = f"orders:summary:{using}:{instance.customer_id}"
    transaction.on_commit(
        lambda: _delete_summary_cache(key),
        using=using,
    )
```

Đăng ký signal khi app được nạp:

```python
# orders/apps.py
from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"

    def ready(self):
        from . import signals  # noqa: F401
```

Trong `INSTALLED_APPS`, thêm `"rest_framework"` và dùng `"orders.apps.OrdersConfig"` cho app `orders`, không khai báo app này hai lần. `ready()` chỉ thực hiện đăng ký; không truy vấn hoặc sửa đơn hàng lúc khởi động ứng dụng.

### Tại sao không xóa cache ngay trong receiver?

`post_save` nói rằng lệnh lưu model đã chạy, không nói transaction ngoài cùng đã commit. Nếu xóa cache ngay, request khác có thể đọc trạng thái cũ từ cơ sở dữ liệu và nạp lại cache trước khi transaction hoàn tất. Nếu transaction rollback, cache đã bị tác động dù thay đổi không tồn tại.

`on_commit()` gắn việc xóa cache với thành công của transaction. Ngoài một transaction đang mở, callback có thể chạy ngay. Trong một transaction lồng nhau, không coi việc thoát một khối `atomic()` bên trong là đã commit toàn bộ yêu cầu.

Ngay cả xóa sau commit cũng không tự giải quyết mọi cuộc đua đọc và ghi cache. Một tác vụ đọc đã bắt đầu trước commit vẫn có thể ghi dữ liệu cũ vào cache sau lần xóa. Với dữ liệu cần tính nhất quán cao, dùng TTL phù hợp, khóa phiên bản hoặc một thiết kế cache chặt hơn. Cache không nên là nguồn quyết định cuối cùng cho quyền hay trạng thái xác nhận.

### Những gì receiver này không bảo đảm

- `QuerySet.update()`, `bulk_update()` và các đường SQL trực tiếp không gọi `Model.save()` nên không phát `post_save` cho từng đối tượng. `bulk_create()` cũng không cung cấp chuỗi `save()`/`post_save` từng model như việc lưu thông thường.
- Chỉ theo dõi `Order` không tự phát hiện thay đổi ở model dòng hàng, thanh toán hay dữ liệu liên quan khác.
- Nếu cho đổi khách hàng của đơn, phải xóa cả cache của khách cũ và khách mới. Ví dụ hiện tại không mở chức năng chuyển chủ đơn.
- Nếu có luồng xóa đơn, phải thiết kế xử lý xóa riêng. Receiver trên chỉ xử lý việc lưu.
- `dispatch_uid` giúp tránh đăng ký trùng receiver trong cùng cơ chế signal; nó không phải bảo đảm xử lý đúng một lần trên toàn hệ thống.

Các hạn chế này là lý do signal nên nhỏ và dễ nhìn thấy. Nếu mọi đường ghi đều được kiểm soát và chỉ một use case cần tác dụng phụ đó, gọi một hàm rõ ràng từ service có thể dễ bảo trì hơn dùng signal.

Không đặt `instance.save()` vô điều kiện trong `post_save` của chính model vì có thể gây đệ quy. Không gửi email, gọi API ngoài hoặc tạo đơn khác trong chuỗi signal khó theo dõi. Một signal kỹ thuật `post_save(Order)` không có nghĩa là một sự kiện nghiệp vụ `OrderConfirmed`: lưu tổng tiền, sửa hạn và xác nhận đều có thể phát cùng signal.

## 6. DRF: adapter HTTP của nghiệp vụ

DRF xử lý dạng đầu vào, xác thực, lọc dữ liệu và phản hồi. API trong ví dụ chỉ cho đọc đơn và gọi một hành động xác nhận. Không cung cấp cập nhật model tổng quát cho những trường có quy tắc chuyển trạng thái.

### Serializer: tách dữ liệu trả về và dữ liệu hành động

```python
# orders/serializers.py
from decimal import Decimal

from rest_framework import serializers

from .models import Order


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = (
            "id", "customer", "total", "status", "expires_at", "confirmed_at",
        )
        read_only_fields = fields


class ConfirmOrderInputSerializer(serializers.Serializer):
    expected_total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
```

Một yêu cầu xác nhận có body:

```json
{"expected_total": "125000.00"}
```

`expected_total` thể hiện giá khách đã chấp nhận, không phải lệnh sửa `Order.total`. Client không được truyền `customer_id` để chọn người thay mặt, cũng không được gửi `status: confirmed` để bỏ qua service. Người thực hiện lấy từ ngữ cảnh xác thực.

### ViewSet: giới hạn dữ liệu trước khi gọi service

```python
# orders/views.py
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from .models import Order
from .serializers import ConfirmOrderInputSerializer, OrderSerializer
from .services import (
    OrderAccessDenied,
    OrderNotFound,
    OrderPriceChanged,
    OrderStateError,
    confirm_order,
)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.order_by("pk")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(customer=self.request.user)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        visible_order = self.get_object()
        input_serializer = ConfirmOrderInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            order = confirm_order(
                order_id=visible_order.pk,
                actor=request.user,
                expected_total=input_serializer.validated_data["expected_total"],
            )
        except OrderNotFound as exc:
            raise NotFound(str(exc)) from exc
        except OrderAccessDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except (OrderPriceChanged, OrderStateError) as exc:
            return Response(
                {"code": exc.code, "detail": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(self.get_serializer(order).data)
```

`get_object()` dùng `get_queryset()`, nên khách không thể lấy đơn người khác chỉ bằng cách thay ID trong URL. Việc lọc này còn quan trọng cho endpoint danh sách. Một permission chỉ kiểm tra từng object không tự lọc toàn bộ danh sách cho ta.

Service đọc lại đơn dưới khóa và kiểm tra quyền một lần nữa. Việc này không thừa: nó bảo vệ đường gọi khác ngoài HTTP và tránh dựa vào một đối tượng có thể đã thay đổi giữa truy vấn của view và transaction của service.

Không bắt `Exception` ở đây rồi luôn trả `200 OK`. Lỗi lập trình hoặc lỗi cơ sở dữ liệu cần được ghi nhận như lỗi hệ thống; chỉ ánh xạ những lỗi ứng dụng đã định nghĩa. Mã `code` ổn định để client xử lý, còn `detail` dành cho người đọc.

### URL và cấu hình truy cập

```python
# orders/urls.py
from rest_framework.routers import DefaultRouter

from .views import OrderViewSet


router = DefaultRouter()
router.register("orders", OrderViewSet, basename="order")
urlpatterns = router.urls
```

```python
# config/urls.py
from django.urls import include, path


urlpatterns = [
    path("api/", include("orders.urls")),
]
```

Thêm cấu hình DRF phù hợp vào `settings.py`; ví dụ dưới dùng session của Django:

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": (
        "rest_framework.pagination.PageNumberPagination"
    ),
    "PAGE_SIZE": 50,
}
```

Nếu dự án đã có cấu hình DRF, hợp nhất các mục cần thiết thay vì ghi đè mù quáng. Giữ session middleware và authentication middleware của Django trong cấu hình hiện có.

Các endpoint có dạng:

| Yêu cầu | Ý nghĩa |
|---|---|
| `GET /api/orders/` | Danh sách đơn mà tài khoản được nhìn thấy, có phân trang |
| `GET /api/orders/42/` | Chi tiết một đơn trong phạm vi được phép |
| `POST /api/orders/42/confirm/` | Gọi use case xác nhận với `expected_total` |

Với session authentication, request thay đổi dữ liệu từ trình duyệt cần tuân thủ CSRF. Không tắt CSRF để “sửa” một lỗi tích hợp frontend. Nếu xây API cho ứng dụng di động hoặc đối tác, chọn cơ chế xác thực phù hợp, dùng HTTPS và thiết kế vòng đời thông tin xác thực riêng; việc đổi authentication class không đổi quy tắc trong `confirm_order()`.

### Quy ước lỗi trong ví dụ

| Trường hợp | Phản hồi |
|---|---|
| Thiếu hoặc sai dạng `expected_total` | `400 Bad Request`, do serializer |
| Không tìm thấy đơn trong phạm vi nhìn thấy | `404 Not Found` |
| Giá đổi, đơn hết hạn hoặc trạng thái không cho phép | `409 Conflict` với `code` ứng dụng |
| Gọi lại xác nhận đã thành công, cùng giá | `200 OK`, không tạo thêm sự kiện |
| Bị service từ chối quyền sau bước truy vấn ban đầu | `403 Forbidden` |

Tài khoản chưa xác thực bị chặn trước hành động. Mã `401` hay `403` của trường hợp này phụ thuộc cơ chế authentication và cách DRF tạo thử thách xác thực; với cấu hình session ở trên, không nên viết hợp đồng rằng mọi request chưa đăng nhập đều trả `401`.

Chính sách trả `404` cho đơn ngoài phạm vi cũng giúp không tiết lộ đơn đó có tồn tại. Nếu sau này thêm serializer lồng dữ liệu khách hàng hoặc dòng hàng, kiểm tra cả việc lộ dữ liệu và số truy vấn. Chỉ dùng `select_related()`/`prefetch_related()` cho quan hệ thực sự được đọc; serializer hiện tại chỉ trả ID khách hàng.

## 7. Management command: điểm vào vận hành có thể chạy lại

Đơn nháp hết hạn dù không có HTTP request nào đến. Management command phù hợp cho việc này vì có thể gọi bằng terminal hoặc bộ lập lịch của hạ tầng, dùng cùng cấu hình Django và cùng service.

Command dưới đây mặc định chỉ xem trước. Người vận hành phải thêm `--apply` mới sửa dữ liệu. Nó cố định `cutoff` ở đầu lần chạy, chia lô theo khóa chính và để mỗi đơn được kiểm tra lại trong transaction ngắn.

```python
# orders/management/commands/expire_orders.py
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from orders.models import Order
from orders.services import OrderNotFound, expire_order


class Command(BaseCommand):
    help = "Xem trước hoặc hết hạn các đơn nháp đã quá hạn."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=200)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if not 1 <= batch_size <= 5000:
            raise CommandError("--batch-size phải nằm trong khoảng 1..5000.")

        apply_changes = options["apply"]
        cutoff = timezone.now()
        last_pk = 0
        candidates = 0
        expired = 0

        while True:
            ids = list(
                Order.objects.filter(
                    status=Order.Status.DRAFT,
                    expires_at__lte=cutoff,
                    pk__gt=last_pk,
                )
                .order_by("pk")
                .values_list("pk", flat=True)[:batch_size]
            )
            if not ids:
                break

            last_pk = ids[-1]
            candidates += len(ids)
            if not apply_changes:
                continue

            for order_id in ids:
                try:
                    changed = expire_order(order_id=order_id, cutoff=cutoff)
                except OrderNotFound:
                    # Đơn có thể đã bị một công cụ khác xóa sau lúc quét ID.
                    continue
                expired += int(changed)

        mode = "apply" if apply_changes else "dry-run"
        self.stdout.write(
            self.style.SUCCESS(
                f"mode={mode} cutoff={cutoff.isoformat()} "
                f"candidates={candidates} expired={expired}"
            )
        )
```

Cách gọi:

```bash
python manage.py expire_orders --batch-size 200
python manage.py expire_orders --batch-size 200 --apply
```

Ở chế độ xem trước, `expired=0` là số đơn đã sửa, không phải số ứng viên. `candidates` là số ID quét được trong lần chạy. Hai lần dry-run và apply không cùng một snapshot cơ sở dữ liệu, nên số lượng có thể khác nếu có hoạt động đồng thời.

### Vì sao command không dùng một lệnh update duy nhất?

Nếu toàn bộ nghiệp vụ chỉ là đổi một cờ đơn giản, cập nhật có điều kiện bằng SQL có thể rất hiệu quả. Nhưng phải chủ động xử lý số dòng cập nhật, cache, sự kiện và các bất biến liên quan. Trong bài, ta muốn mọi thao tác hết hạn dùng cùng kiểm tra dưới khóa và phát `post_save`, nên chọn gọi service cho từng đơn.

Không dùng đoạn sau như một phép thay thế tương đương mà quên mất khác biệt:

```python
# Không gọi save() từng đơn, không phát post_save từng đơn.
Order.objects.filter(
    status=Order.Status.DRAFT,
    expires_at__lte=cutoff,
).update(status=Order.Status.EXPIRED)
```

Keyset theo `pk__gt=last_pk` tránh việc dùng OFFSET trên một tập đang bị chính command làm nhỏ lại. Mỗi `expire_order()` có transaction riêng, nên một lần chạy rất dài không giữ khóa của toàn bộ tập đơn cho đến cuối. Nếu tiến trình dừng giữa chừng, các đơn đã commit vẫn hết hạn; chạy lại tiếp tục với những đơn còn đủ điều kiện.

Nếu API xác nhận và command cùng chạm một đơn, cả hai cần khóa cùng dòng và kiểm tra lại trạng thái. Lọc ứng viên bên ngoài transaction chỉ giúp giảm việc phải làm, không phải bằng chứng rằng đơn vẫn là nháp khi đến lượt xử lý.

### Điều kiện vận hành

- Command tự nó không phải bộ lập lịch. Cần cron, scheduler của nền tảng hoặc hệ thống điều phối để kích hoạt.
- Hạn chế tài khoản được chạy command, kiểm tra đúng môi trường và cơ sở dữ liệu trước `--apply`.
- Dùng `self.stdout`, `self.stderr` và `CommandError` để dễ kiểm thử, thu thập đầu ra và nhận biết thất bại.
- Nếu muốn chế độ tiếp tục sau lỗi từng đơn, phải báo rõ số lỗi và quyết định mã thoát. Không nuốt mọi lỗi rồi báo thành công.
- Tránh chạy chồng không cần thiết. Khóa và tính idempotent giúp bảo vệ dữ liệu, nhưng không loại bỏ chi phí tranh chấp hoặc nhu cầu theo dõi các lần chạy.
- Đặt cảnh báo theo độ trễ hết hạn, thời gian chạy và lỗi, không chỉ theo việc process có tồn tại.

## 8. Sản phẩm mẫu: xác nhận đơn qua API và hết hạn qua command

### Kịch bản và đầu ra nghiệm thu

Sản phẩm là app `orders` với đầy đủ model, service, middleware, signal, serializer, view và command ở các mục 2–7. Dùng cơ sở dữ liệu kiểm thử riêng, không có đơn ban đầu, cùng model người dùng chuẩn có `username`. Tạo một khách hàng và hai đơn của người đó:

| Đơn | Tổng tiền | Trạng thái đầu | Hạn so với lúc tạo dữ liệu |
|---|---|---|---|
| A | `125000.00` | `draft` | Còn một giờ |
| B | `50000.00` | `draft` | Đã quá hạn một phút |

Khách xác nhận A qua API, gửi lại cùng yêu cầu, rồi người vận hành xem trước và áp dụng command hết hạn. Đầu ra cần đạt: A là `confirmed`, có `confirmed_at` và đúng một outbox; B vẫn `draft` sau dry-run nhưng thành `expired` sau apply; cache tổng quan cũ bị xóa sau callback; response mang mã tương quan. Thử giá cũ trước đó phải trả `409` mà không ghi outbox.

Thêm lớp test hoàn chỉnh sau vào `orders/tests.py`, cùng các đoạn mã ứng dụng đã trình bày. Test dùng `force_authenticate` để tập trung kiểm chứng luồng nghiệp vụ, không thay thế kiểm thử đăng nhập và CSRF thật.

```python
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Order, OutboxEvent


class OrderLifecycleCase(TestCase):
    def test_api_retry_cache_and_expiry(self):
        customer = get_user_model().objects.create_user(username="case-customer")
        now = timezone.now()
        order_a = Order.objects.create(
            customer=customer,
            total=Decimal("125000.00"),
            expires_at=now + timedelta(hours=1),
        )
        order_b = Order.objects.create(
            customer=customer,
            total=Decimal("50000.00"),
            expires_at=now - timedelta(minutes=1),
        )
        api = APIClient()
        api.force_authenticate(user=customer)
        url = reverse("order-confirm", kwargs={"pk": order_a.pk})

        rejected = api.post(url, {"expected_total": "120000.00"}, format="json")
        self.assertEqual(rejected.status_code, 409)
        self.assertFalse(OutboxEvent.objects.exists())

        cache_key = f"orders:summary:default:{customer.pk}"
        cache.set(cache_key, "old-summary", timeout=60)
        with self.captureOnCommitCallbacks(execute=True):
            accepted = api.post(
                url, {"expected_total": "125000.00"},
                format="json", HTTP_X_REQUEST_ID="case-008",
            )
            self.assertEqual(cache.get(cache_key), "old-summary")
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted["X-Request-ID"], "case-008")
        self.assertEqual(accepted.data["status"], Order.Status.CONFIRMED)
        self.assertIsNotNone(accepted.data["confirmed_at"])
        self.assertIsNone(cache.get(cache_key))

        repeated = api.post(url, {"expected_total": "125000.00"}, format="json")
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(OutboxEvent.objects.count(), 1)
        self.assertTrue(OutboxEvent.objects.filter(
            event_key=f"order.confirmed:{order_a.pk}",
        ).exists())

        call_command("expire_orders", stdout=StringIO())
        order_b.refresh_from_db()
        self.assertEqual(order_b.status, Order.Status.DRAFT)
        call_command("expire_orders", apply=True, stdout=StringIO())
        order_b.refresh_from_db()
        order_a.refresh_from_db()
        self.assertEqual(order_b.status, Order.Status.EXPIRED)
        self.assertEqual(order_a.status, Order.Status.CONFIRMED)
        self.assertEqual(OutboxEvent.objects.count(), 1)
```

Chạy riêng ca này bằng `python manage.py test orders.tests.OrderLifecycleCase` sau khi đã cấu hình app và tạo migration. Các khẳng định là tiêu chí nghiệm thu dự kiến, không phải thông báo rằng mã đã được chạy trong một dự án cụ thể. Test dùng cơ chế thu callback của `TestCase`; nó không chứng minh khóa dòng hay commit thật ở production.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Hai adapter, một chính sách:** DRF và command chỉ điều phối đầu vào. Các điều kiện chuyển trạng thái nằm trong service nên không có phiên bản quy tắc riêng cho HTTP và terminal.
2. **Ghi nguyên tử, xử lý ngoài hệ thống tách biệt:** A và outbox cùng transaction; cache chỉ là dữ liệu phụ trợ. Nếu tạo outbox thất bại, A rollback và callback không chạy; không được trả thành công hoặc gửi email trực tiếp để bù.
3. **Gọi lại không đồng nghĩa phát lại tác dụng phụ:** Lần POST thứ hai cùng giá trả đơn đã xác nhận, không lưu lại hay tạo thêm sự kiện. Bộ phát outbox và bên nhận vẫn cần cơ chế xử lý lặp riêng.
4. **An toàn vận hành quan sát được:** Dry-run không đổi B, apply mới hết hạn; A đã xác nhận không bị command hết hạn dù command có chạy lại.

Nhánh ngoại lệ được test trực tiếp là giá cũ: trả `409` trước khi có thay đổi. Nếu A đã quá hạn thay vì còn một giờ, giá đúng vẫn không đủ để xác nhận: service trả lỗi trạng thái và A chưa tự chuyển thành `expired` cho đến khi đường hết hạn xử lý. Nếu khách khác đổi ID, queryset của DRF chặn bằng `404`; kiểm thử riêng ở mục 9 xác nhận ranh giới đó.

### Đối chiếu thời gian thực thi

Xét một request xác nhận thành công:

1. Middleware tạo hoặc nhận một mã tương quan hợp lệ về hình thức.
2. DRF xác thực tài khoản, lấy đơn trong queryset được phép và kiểm tra `expected_total`.
3. Service mở transaction, lấy khóa dòng và kiểm tra lại chủ đơn, giá, trạng thái, hạn.
4. Service lưu đơn. `post_save` chạy và đăng ký callback xóa cache, nhưng chưa khẳng định toàn transaction thành công.
5. Service ghi outbox trong cùng transaction.
6. Transaction commit. Callback xóa cache đủ điều kiện chạy.
7. DRF trả biểu diễn của đơn đã xác nhận; middleware thêm header tương quan.
8. Một bộ phát độc lập có thể đọc outbox và chuyển sự kiện cho hệ thống tiếp theo.

Nếu ứng dụng có `ATOMIC_REQUESTS` hoặc một khối `atomic()` bao ngoài, việc thoát service chưa chắc là commit ngoài cùng. `on_commit()` chờ transaction ngoài cùng thành công. Thiết kế cần biết ranh giới transaction thực tế, không suy từ vị trí của một lời gọi hàm.

Nếu client mất kết nối sau bước commit, client không biết yêu cầu đã thành công. Lần gửi lại cùng giá trả về đơn đã xác nhận mà không thêm outbox mới. Đây là tính lặp an toàn của use case cụ thể, không phải hệ thống idempotency key tổng quát cho mọi API.

Nếu lỗi xảy ra khi ghi outbox, trạng thái xác nhận rollback và callback xóa cache thuộc transaction đó bị loại bỏ. Nếu cache gặp lỗi sau commit, cơ sở dữ liệu vẫn đã commit; receiver ghi log lỗi phụ trợ, còn tính đúng của đơn không dựa vào cache.

## 9. Kiểm thử theo ranh giới, không chỉ theo số dòng mã

Ta cần chứng minh các quy tắc và tác dụng phụ quan sát được. Kiểm thử service nhanh và rõ lỗi; kiểm thử API bảo vệ hợp đồng HTTP; kiểm thử command bảo vệ thao tác vận hành; kiểm thử signal phải chú ý transaction.

Các test dưới dùng `TestCase`, `APIClient` và model người dùng Django có giao diện `create_user(username="customer")` quen thuộc. Nếu dự án dùng tài khoản chỉ đăng nhập bằng email hoặc có field bắt buộc khác, điều chỉnh factory người dùng, không đổi ý nghĩa của các khẳng định.

```python
# orders/tests.py
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Order, OutboxEvent
from .services import OrderStateError, confirm_order


class OrderIntegrationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.customer = User.objects.create_user(username="customer")
        self.other = User.objects.create_user(username="other")
        self.order = Order.objects.create(
            customer=self.customer,
            total=Decimal("125000.00"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.api = APIClient()
        self.confirm_url = reverse(
            "order-confirm", kwargs={"pk": self.order.pk}
        )

    def test_confirmation_is_idempotent_for_same_price(self):
        for _ in range(2):
            confirm_order(
                order_id=self.order.pk,
                actor=self.customer,
                expected_total=Decimal("125000.00"),
            )

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CONFIRMED)
        self.assertIsNotNone(self.order.confirmed_at)
        self.assertEqual(OutboxEvent.objects.count(), 1)

    def test_expired_order_cannot_be_confirmed(self):
        self.order.expires_at = timezone.now() - timedelta(minutes=1)
        self.order.save(update_fields=["expires_at"])

        with self.assertRaises(OrderStateError):
            confirm_order(
                order_id=self.order.pk,
                actor=self.customer,
                expected_total=Decimal("125000.00"),
            )

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DRAFT)
        self.assertFalse(OutboxEvent.objects.exists())

    def test_order_and_outbox_roll_back_together(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                confirm_order(
                    order_id=self.order.pk,
                    actor=self.customer,
                    expected_total=Decimal("125000.00"),
                )
                raise RuntimeError("Giả lập lỗi trước commit ngoài cùng")

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DRAFT)
        self.assertFalse(OutboxEvent.objects.exists())

    def test_api_does_not_expose_another_customers_order(self):
        self.api.force_authenticate(user=self.other)
        response = self.api.post(
            self.confirm_url,
            {"expected_total": "125000.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(OutboxEvent.objects.exists())

    def test_api_rejects_stale_price(self):
        self.api.force_authenticate(user=self.customer)
        response = self.api.post(
            self.confirm_url,
            {"expected_total": "120000.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "order_price_changed")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DRAFT)

    def test_command_requires_apply_and_can_run_again(self):
        self.order.expires_at = timezone.now() - timedelta(minutes=1)
        self.order.save(update_fields=["expires_at"])

        preview_output = StringIO()
        call_command("expire_orders", stdout=preview_output)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DRAFT)
        self.assertIn("mode=dry-run", preview_output.getvalue())

        call_command("expire_orders", apply=True, stdout=StringIO())
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.EXPIRED)

        repeated_output = StringIO()
        call_command("expire_orders", apply=True, stdout=repeated_output)
        self.assertIn("expired=0", repeated_output.getvalue())

    def test_cache_is_invalidated_after_commit_callback(self):
        key = f"orders:summary:default:{self.customer.pk}"
        cache.set(key, "old-summary", timeout=60)

        with self.captureOnCommitCallbacks(execute=True):
            self.order.total = Decimal("130000.00")
            self.order.save(update_fields=["total"])
            self.assertEqual(cache.get(key), "old-summary")

        self.assertIsNone(cache.get(key))

    def test_cache_callback_is_discarded_on_rollback(self):
        key = f"orders:summary:default:{self.customer.pk}"
        cache.set(key, "unchanged-summary", timeout=60)

        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError):
                with transaction.atomic():
                    self.order.total = Decimal("130000.00")
                    self.order.save(update_fields=["total"])
                    raise RuntimeError("Rollback")

        self.assertEqual(cache.get(key), "unchanged-summary")
        cache.delete(key)

    def test_middleware_returns_a_request_id(self):
        self.api.force_authenticate(user=self.customer)
        url = reverse("order-detail", kwargs={"pk": self.order.pk})

        response = self.api.get(url, HTTP_X_REQUEST_ID="trace-001")
        self.assertEqual(response["X-Request-ID"], "trace-001")

        response = self.api.get(url, HTTP_X_REQUEST_ID="not a valid id")
        self.assertRegex(response["X-Request-ID"], r"^[0-9a-f]{32}$")
```

`TestCase` bọc test trong transaction và thường rollback thay vì commit thật. Vì vậy, nếu không chủ động thu và thực thi callback bằng `captureOnCommitCallbacks()`, một test có thể không quan sát được tác dụng phụ `on_commit`. Kiểm thử transaction thực và hành vi khóa cần thiết kế riêng, thường dùng `TransactionTestCase` và các kết nối tách biệt trên cơ sở dữ liệu mục tiêu.

`force_authenticate()` cố ý bỏ qua bước xác thực thật để tập trung vào hành vi endpoint. Nó không chứng minh session login, CSRF hay cơ chế token hoạt động đúng. Cần có test riêng cho các đường đó, bao gồm request không đăng nhập và request thay đổi dữ liệu thiếu CSRF khi dùng session.

Sau khi đưa các đoạn mã vào dự án, có thể chuẩn bị schema và chạy test bằng:

```bash
python manage.py makemigrations orders
python manage.py migrate
python manage.py test orders
```

Đây là hướng dẫn thực hành, không phải kết quả chạy thử của một dự án cụ thể. Ngoài ca đầu-cuối ở mục 8, những ca cần bổ sung khi hoàn thiện ứng dụng gồm: thiếu giá trả `400`, danh sách không lộ đơn người khác, từ chối lời gọi service trực tiếp của người ngoài, đơn có tổng tiền không hợp lệ, đúng ranh giới `expires_at == cutoff`, command nhận batch size sai, cache lỗi và hai tiến trình xử lý cùng đơn.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Request xác nhận tạo hai email | Gửi trong view/signal; client retry hoặc receiver đăng ký trùng | Ghi sự kiện từ service, có khóa sự kiện và bên nhận idempotent; đăng ký receiver rõ ràng |
| API đã báo lỗi nhưng đơn vẫn đổi | Tác dụng phụ xảy ra sau commit hoặc ranh giới transaction không đúng giả định | Phân biệt lỗi trước/sau commit; quan sát trạng thái thật, không suy từ mã HTTP đơn lẻ |
| Command đổi trạng thái nhưng cache không mất | Dùng `QuerySet.update()` và trông chờ `post_save` | Gọi service hoặc thiết kế invalidation trực tiếp cho đường cập nhật hàng loạt |
| Test signal không thấy callback chạy | `TestCase` chưa commit transaction | Thu callback hoặc dùng loại test transaction thích hợp |
| Middleware không thấy người dùng đã đăng nhập API | Đứng sai thứ tự hoặc trông chờ authentication của DRF đã chạy | Xác định lớp nào xác thực và thực hiện công việc phụ thuộc người dùng ở đúng lớp |
| Người dùng sửa ID xem được đơn khác | Queryset không giới hạn theo chủ thể/tenant | Lọc queryset và kiểm tra quyền object, rồi giữ chính sách ở service |
| `PATCH status=confirmed` vượt kiểm tra giá | Dùng `ModelViewSet` hoặc serializer ghi tự do | Chỉ mở hành động nghiệp vụ có kiểm soát; không cho sửa trạng thái trực tiếp |
| Hết hạn bị bỏ sót từng lô | Dùng OFFSET trên tập đơn đang bị thay đổi | Quét theo khóa ổn định, kiểm tra lại dưới khóa khi ghi |
| API chậm dù logic ngắn | Gọi mạng trong transaction, signal làm quá nhiều, truy vấn lặp | Rút ngắn transaction, đưa việc ngoài hệ thống sang luồng bền vững, đo truy vấn |
| Chạy ASGI nhưng request vẫn bị chặn | Chuỗi middleware/ORM/thư viện có thành phần đồng bộ | Đo và xem khả năng sync/async toàn đường đi; không chỉ đổi tên hàm |

Không giải quyết mọi triệu chứng bằng cách thêm signal. Trước hết hãy tìm điểm vào, quy tắc dùng chung, transaction thực và nơi tác dụng phụ trở nên không thể hoàn tác.

## Bài thực hành

Mỗi bài là một tình huống độc lập; không dùng thay đổi của bài trước làm dữ kiện ngầm cho bài sau. Có thể nộp bảng thiết kế và khẳng định kiểm thử khi đề không yêu cầu mã triển khai.

1. **Cơ bản: thêm adapter admin.** Một nhân viên đã được cấp quyền xác nhận duyệt đơn nháp A có giá `125000.00`, còn hạn một giờ. Giao diện admin đã hiển thị giá và yêu cầu người này xác nhận đúng số đó. Viết lời gọi service với ba đối số từ dữ kiện trên, nêu đầu ra thành công và giải thích vì sao admin action dùng `queryset.update(status="confirmed")` không tương đương. Đầu ra: lời gọi hàm và ít nhất ba bảo đảm bị mất khi cập nhật trực tiếp.
2. **Biên của signal.** Đơn A đã `confirmed` và có đúng một outbox `order.confirmed:A`. Một công cụ nội bộ chỉ sửa `expires_at` rồi gọi `save(update_fields=["expires_at"])`; giá không đổi. Nhóm đề nghị tạo outbox mỗi khi `post_save` thấy trạng thái `confirmed`. Lập bảng trước/sau gồm trạng thái đơn, số sự kiện xác nhận và việc xóa cache sau commit. Giải thích vì sao đề nghị đó sai, rồi nêu thêm rủi ro nếu sau này cho phép sửa tổng tiền của đơn đã xác nhận.
3. **Biên retry ở hai tầng.** A còn hạn, giá `125000.00`, ban đầu `draft`; cùng khách gửi hai POST liên tiếp với giá đó do mất response đầu. Bộ phát sau đó giao hai lần cùng sự kiện, cùng `event_key`, đến bên gửi thông báo. Đầu ra: số lần chuyển trạng thái, số hàng outbox, số thông báo mong muốn và một quy tắc khử trùng bền vững ở bên nhận. Nêu rõ điều gì xảy ra nếu đánh dấu đã gửi trước hoặc sau một cuộc gọi gửi thông báo không hỗ trợ idempotency.
4. **Thiết kế endpoint vận hành.** Cần endpoint hết hạn một đơn. Quyền nghiệp vụ mới là `orders.expire_order` và dữ liệu đã phân theo tenant; quy ước người có quyền chỉ thao tác được trong tenant của mình. Client được gửi ID đơn, không được quyết định `cutoff`. Lập ma trận cho bốn đầu vào: chưa đăng nhập; có quyền nhưng sai tenant; đúng tenant nhưng thiếu quyền; đủ quyền với đơn nháp có `expires_at == cutoff` do server chốt. Đầu ra: cho phép/từ chối, cách chọn queryset/permission, nguồn thời gian và hàm nghiệp vụ được gọi. Không coi riêng `is_staff` là quyền mới này.
5. **Tổng hợp: thay vòng lặp bằng bulk.** Một lần chạy có 10.000 đơn nháp quá hạn và vẫn có request xác nhận đồng thời. Nhóm muốn thay toàn bộ vòng lặp service bằng `QuerySet.update()`. Đầu ra: bảng so sánh thiết kế cũ/mới trên kiểm tra điều kiện, khóa/cạnh tranh, signal/cache, sự kiện, báo cáo số dòng và chạy lại; sau đó chọn giữ service hoặc đề xuất điều kiện để chấp nhận bulk. Phải chỉ rõ cache nào cần xóa và không được suy ra rằng bulk tự tạo sự kiện xác nhận.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Gọi `confirm_order(order_id=order_a.pk, actor=request.user, expected_total=Decimal("125000.00"))` từ adapter admin sau bước duyệt giá; `order_a` là đơn đã chọn và `request.user` là nhân viên thực hiện. Thành công trả `Order` có `status=confirmed`, có thời điểm xác nhận và một outbox. Nếu giá đổi sau khi duyệt, báo lỗi để duyệt lại, không đọc giá mới rồi tự chấp thuận thay người dùng. `update()` trực tiếp bỏ qua chính sách giá/hạn/quyền trong service, `confirmed_at`, giao thức khóa, outbox và `post_save`; vì vậy không thể dùng nó như một bản rút gọn tương đương.
2. Trước và sau đều là `confirmed`, số outbox vẫn là một; lần lưu hạn có đăng ký xóa cache và callback chạy khi commit thành công. Receiver chỉ nhìn trạng thái cuối không phân biệt xác nhận mới với sửa metadata. Nếu cố tạo cùng `event_key`, ràng buộc unique có thể làm thao tác thất bại; nếu sinh khóa mới, nó tạo sự kiện xác nhận thừa. Nên ghi sự kiện tại chuyển trạng thái rõ ràng trong service. Sửa tổng tiền sau xác nhận còn thay đổi điều kiện gọi lại theo giá và có thể cần một use case điều chỉnh riêng; không coi đó là xác nhận mới chỉ vì phát `post_save`.
3. Có một lần chuyển `draft` → `confirmed` và một hàng outbox; mục tiêu là một thông báo. Service bảo vệ việc gọi lại nghiệp vụ, còn bên nhận cần lưu `event_key` với ràng buộc duy nhất hoặc dùng khóa idempotency của nhà cung cấp để bảo vệ giao sự kiện lặp. Đánh dấu đã gửi trước cuộc gọi có thể làm mất thông báo nếu tiến trình dừng trước gửi; đánh dấu sau có thể gửi trùng nếu đã gửi rồi dừng trước ghi nhận. Chỉ một bảng “đã xử lý” không tạo giao dịch nguyên tử với nhà cung cấp bên ngoài; cần chính sách retry, trạng thái đang xử lý và đối soát, không hứa đúng một lần khi nhà cung cấp không hỗ trợ.
4. Chưa đăng nhập: từ chối tại authentication/permission; mã cụ thể theo cơ chế xác thực. Có quyền nhưng sai tenant: queryset không tìm thấy đơn, trả `404` theo chính sách che phạm vi. Đúng tenant nhưng thiếu quyền: từ chối `403`. Đủ quyền và đơn nháp có hạn bằng `cutoff`: cho phép gọi `expire_order(order_id=visible_order.pk, cutoff=server_cutoff)`, kết quả `True` và trạng thái `expired` vì điều kiện dùng `<=`. Endpoint phải kiểm tra quyền `orders.expire_order`, lọc tenant trước khi lấy object, chốt thời gian bằng server và không nhận mốc tương lai từ client. Service vẫn đọc lại trạng thái dưới khóa; bộ lọc ban đầu không thay thế kiểm tra khi ghi.
5. Thiết kế cũ kiểm tra từng đơn dưới khóa, gọi `save()` và signal, chia transaction ngắn; số `expired` chỉ tăng khi service trả `True`. Bulk phải đặt đủ điều kiện trong chính câu SQL và dùng số dòng thực sự cập nhật, không lấy số ứng viên quét trước làm số thành công. Nó không gọi `save()`/`post_save`, nên phải chủ động thu tập khách hàng bị ảnh hưởng và xóa `orders:summary:default:<customer_id>` sau commit, đồng thời giải quyết cạnh tranh giữa bước thu tập và bước cập nhật. Cả hai đường hết hạn hiện không tạo sự kiện xác nhận; nếu thêm sự kiện hết hạn thì bulk phải ghi chúng nguyên tử và chống lặp bằng thiết kế riêng. Chạy lại phải chỉ tác động đơn còn đủ điều kiện. Giữ service khi chưa đo thấy nút thắt; chỉ chấp nhận bulk sau khi chứng minh đầy đủ bất biến, invalidation, báo cáo và hành vi cạnh tranh bằng test trên cơ sở dữ liệu mục tiêu.

</details>

## Câu hỏi tự kiểm tra

1. Một `X-Request-ID` vượt kiểm tra ký tự và độ dài có chứng minh danh tính người gửi hoặc ngăn xác nhận hai lần không? Vì sao?
2. Với middleware theo thứ tự A, B, C, nếu B trả response ngay mà không gọi `get_response`, C và view có chạy không? Response đi qua những middleware nào?
3. Vì sao serializer chấp nhận `expected_total` là số dương vẫn chưa chứng minh người gọi được xác nhận đơn với giá đó?
4. Vì sao một test dùng `TestCase` có thể lưu model thành công nhưng không quan sát thấy cache bị xóa? Dùng công cụ nào để kiểm tra callback mà không giả vờ có commit thật?
5. Chuyển ứng dụng sang ASGI có tự làm middleware đồng bộ và thư viện I/O chặn trở thành bất đồng bộ không? Cần kiểm chứng ở phạm vi nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Không. Header vẫn do client cung cấp; kiểm tra hình thức chỉ giới hạn ký tự/độ dài. Danh tính đến từ authentication, còn gọi lại an toàn đến từ chính sách service, transaction và cơ chế xử lý lặp phù hợp, không từ mã tương quan log.
2. C và view không chạy. A đã gọi B nên nhận response từ B; response đi ngược qua phần xử lý response của B rồi A. Vì vậy middleware ở phía trong B không thể bổ sung header cho response mà nó chưa từng nhận.
3. Serializer mới chứng minh hình dạng và miền giá trị của dữ liệu. Quyền phụ thuộc chủ thể/phạm vi đơn, giá phụ thuộc dữ liệu hiện tại; service phải kiểm tra dưới cơ chế đồng bộ thích hợp để không dựa vào giá hay object cũ.
4. `TestCase` giữ transaction bao ngoài và thường rollback, nên callback `on_commit` không tự chạy như một commit thực. Dùng `captureOnCommitCallbacks(execute=True)` để thu và thực thi callback; kiểm tra khóa và commit thật vẫn cần bài test transaction riêng trên cơ sở dữ liệu phù hợp.
5. Không. ASGI là giao diện chạy ứng dụng, không phải phép chuyển mọi thao tác chặn thành không chặn. Cần xem cả chuỗi middleware, view, ORM và thư viện bên ngoài, đo hành vi I/O và kiểm tra khả năng sync/async thay vì chỉ đổi khai báo hàm.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi đường xác nhận, kể cả admin/công cụ nội bộ, gọi cùng service thay vì ghi `status` trực tiếp.
- [ ] API chỉ cho đọc hoặc gọi hành động được phép; sửa ID không làm lộ đơn ngoài phạm vi và endpoint danh sách cũng được lọc.
- [ ] Serializer kiểm tra dạng giá; service so lại giá hiện tại, quyền, trạng thái và hạn dưới khóa trên cơ sở dữ liệu hỗ trợ.
- [ ] Test chứng minh cùng giá gọi lại không tạo outbox thứ hai; giá cũ, sai quyền và hết hạn đều không ghi xác nhận.
- [ ] Test rollback chứng minh thay đổi `Order` và `OutboxEvent` cùng bị hủy, callback của transaction bị hủy không xóa cache.
- [ ] Receiver được đăng ký qua AppConfig, có `dispatch_uid`, không tự `save()` đệ quy và không gọi mạng để xử lý nghiệp vụ chính.
- [ ] Những đường bulk, chuyển chủ hoặc xóa đơn đã có chính sách cache riêng, hoặc bị chặn rõ trong phạm vi phát hành.
- [ ] Command mặc định dry-run, yêu cầu `--apply`, kiểm tra batch size và quét theo khóa ổn định; ca `expires_at == cutoff` và chạy lại đã được đối chiếu.
- [ ] Middleware chỉ nhận mã tương quan đúng hình thức, không dùng nó làm quyền truy cập và không log token/cookie/payload nhạy cảm.
- [ ] Test API có cả quyền truy cập lẫn đăng nhập/CSRF thật; test cạnh tranh chạy trên cơ sở dữ liệu mục tiêu, không lấy SQLite tuần tự làm bằng chứng khóa dòng.
- [ ] Quy trình phát outbox có retry, quan sát lỗi và chính sách khử trùng phía nhận trước khi tuyên bố thông báo đã được giao.

## 10. Liên hệ với quyết định chọn Django

Django cùng DRF phù hợp khi ứng dụng cần một hệ thống thống nhất cho model, migration, tài khoản, admin, API và công cụ vận hành. Giá trị không chỉ nằm ở việc viết ít dòng endpoint, mà ở khả năng đưa nhiều điểm vào về cùng chính sách dữ liệu và cùng quy trình phát hành, kiểm thử.

Sự đầy đủ đó cũng có giá: thứ tự middleware, lúc signal chạy, transaction lồng nhau và cách ORM phát sinh truy vấn đều ảnh hưởng đến hành vi. Nếu đặt nghiệp vụ vào hook ngầm chỉ vì framework có sẵn hook, ứng dụng nhanh chóng khó truy vết.

Một cấu trúc dễ duy trì là: middleware lo HTTP chung; DRF và command chuyển đầu vào thành lời gọi ứng dụng; service quyết định chuyển trạng thái trong transaction; signal chỉ đảm nhận phản ứng phụ trợ có giới hạn; công việc bên ngoài được nối bằng cơ chế bền vững và có xử lý lặp. Ranh giới này giúp một ứng dụng Python mở rộng từ API web đến công cụ dòng lệnh mà không sinh nhiều phiên bản mâu thuẫn của cùng nghiệp vụ.

## Tài liệu tham khảo

Các liên kết Django dùng nhánh `stable`; khi áp dụng, chọn bộ tài liệu khớp phiên bản phụ thuộc đã khóa của dự án.

1. [Django documentation: Middleware](https://docs.djangoproject.com/en/stable/topics/http/middleware/)  
   Tra cứu thứ tự request/response, short-circuit và khai báo khả năng đồng bộ/bất đồng bộ của middleware.
2. [Django documentation: Signals](https://docs.djangoproject.com/en/stable/topics/signals/)  
   Tra cứu kết nối receiver, đăng ký trong AppConfig và tránh đăng ký lặp bằng `dispatch_uid`.
3. [Django documentation: Database transactions](https://docs.djangoproject.com/en/stable/topics/db/transactions/)  
   Tra cứu `atomic()`, transaction lồng nhau và điều kiện thực thi hoặc loại bỏ callback `on_commit()`.
4. [Django documentation: Writing custom django-admin commands](https://docs.djangoproject.com/en/stable/howto/custom-management-commands/)  
   Tra cứu `BaseCommand`, đối số tùy chọn, luồng stdout/stderr và cách báo lỗi bằng `CommandError`.
5. [Django REST framework: tài liệu chính thức](https://www.django-rest-framework.org/)  
   Tra cứu các mục API Guide về Serializers, ViewSets, Authentication, Permissions và Testing để đối chiếu hợp đồng HTTP trong bài.
