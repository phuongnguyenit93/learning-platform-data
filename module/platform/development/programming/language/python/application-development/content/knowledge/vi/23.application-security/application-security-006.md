# SSRF và giới hạn truy cập mạng khi ứng dụng nhận URL đầu vào

> **Trọng tâm bài học:** Giảm quyền điều khiển đích của người gọi bằng mã đích cấu hình sẵn và kiểm tra quyền trước mọi tác vụ tích hợp. **Nguyên tắc cốt lõi:** Danh sách cho phép phải khớp chính xác, thiếu điều kiện thì từ chối; kiểm soát đường ra mạng độc lập không thay thế phân quyền nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định ranh giới tin cậy khi dữ liệu đầu vào ảnh hưởng đến hoạt động mạng của một dịch vụ Python.
- Thay giao diện nhận URL tùy ý bằng mã đích và thao tác do ứng dụng cấu hình.
- Thiết kế danh sách cho phép khớp chính xác, mặc định từ chối và kiểm tra quyền theo người gọi.
- Phân biệt kiểm soát ở tầng ứng dụng với giới hạn đường ra mạng ở tầng triển khai.
- Kiểm thử rằng quyết định từ chối xảy ra trước cổng vận chuyển mô phỏng.
- Đặt giới hạn tài nguyên, xử lý lỗi và quan sát hệ thống mà không làm lộ dữ liệu nhạy cảm.

### Bối cảnh và kiến thức nền

Một ứng dụng Python có thể cần lấy bản tóm tắt từ hệ thống khác, chuyển tài liệu sang dịch vụ xuất bản hoặc đồng bộ dữ liệu qua API. Công việc trở nên nhạy cảm khi người gọi được quyết định nơi máy chủ gửi yêu cầu. Máy chủ không chỉ chuyển tiếp một chuỗi: nó sử dụng quyền truy cập mạng, tài nguyên và đôi khi cả danh tính dịch vụ của chính nó.

SSRF, viết tắt của *Server-Side Request Forgery*, là tình huống dữ liệu không đáng tin chi phối yêu cầu do phía máy chủ thực hiện, khiến máy chủ truy cập tài nguyên ngoài ý định được phép của ứng dụng. Bài học này tập trung vào phòng vệ: giảm quyền chọn đích, kiểm tra quyền trước khi xử lý, giới hạn đường ra mạng và kiểm thử chính sách bằng mô phỏng hoàn toàn trong bộ nhớ.

Không có yêu cầu mạng, phân giải tên miền hay thử nghiệm với hệ thống thật trong các ví dụ. Các nhãn `catalog.test` và `archive.test` chỉ là dữ liệu trơ để mô tả đích giả lập. Không cấu hình chúng thành đích truy cập và không thay ví dụ bằng một trình gọi mạng thật.

Người học nên biết hàm, ngoại lệ, `dataclass`, cấu trúc ánh xạ và kiểm thử đơn vị trong Python. Các khái niệm API, xác thực và tác vụ nền giúp liên hệ thiết kế này với ứng dụng CLI, WSGI và ASGI.

## 1. Ranh giới tin cậy nằm ở đâu?

### 1.1. Dữ liệu đầu vào không chỉ xuất hiện trong biểu mẫu

Một URL hoặc thông tin chọn đích có thể đến từ yêu cầu API, tham số CLI, cấu hình do khách hàng quản lý, bản ghi cơ sở dữ liệu, hàng đợi hoặc một tài liệu nhập vào. Dữ liệu đã được lưu trong cơ sở dữ liệu vẫn có thể không đáng tin. Việc một tác vụ nền đọc lại dữ liệu đó không làm tăng mức tin cậy của nó.

Xem xét luồng nghiệp vụ “lấy bản tóm tắt danh mục”. Có ba quyết định khác nhau:

1. **Có được thực hiện nghiệp vụ này không?** Người gọi đã xác thực có quyền đọc bản tóm tắt không?
2. **Có được dùng đích này không?** Đích có nằm trong cấu hình được duyệt, đang bật và được cấp cho đúng bên sử dụng không?
3. **Có được tạo kết nối này không?** Tầng triển khai có cho phép dịch vụ đi ra đúng nơi, đúng giao thức và trong giới hạn đã xác định không?

Kiểm tra một quyết định không thay thế được hai quyết định còn lại. Xác thực thành công không đồng nghĩa với quyền truy cập mọi đích; một đích được cấu hình cũng không đồng nghĩa mọi tài khoản được phép dùng nó.

### 1.2. Vì sao quyền của máy chủ làm thay đổi mức độ rủi ro?

So với trình duyệt của người dùng, tiến trình máy chủ có thể có khả năng kết nối và danh tính dịch vụ khác. Nếu đầu vào quyết định tùy ý việc tiến trình này truy cập gì, các hậu quả có thể gồm đọc dữ liệu không thuộc phạm vi nghiệp vụ, gửi dữ liệu sai nơi, thực hiện tác vụ ngoài ý muốn hoặc làm cạn tài nguyên.

Đây là các rủi ro về **thẩm quyền và ranh giới tin cậy**, không chỉ về cú pháp URL. Một chuỗi hợp lệ theo bộ phân tích cú pháp chưa chứng minh được rằng đích được tổ chức cho phép, thuộc quyền người gọi hoặc an toàn để gửi dữ liệu đến.

| Thành phần | Có thể tin ở mức nào? | Việc cần làm |
| --- | --- | --- |
| Mã đích người dùng chọn | Chỉ là dữ liệu đầu vào | So khớp chính xác với danh sách cho phép |
| Danh tính người gọi | Chỉ tin sau xác thực phía máy chủ | Lấy từ ngữ cảnh xác thực, không lấy từ trường tự khai |
| Danh mục đích triển khai | Tin trong phạm vi quy trình quản trị cấu hình | Kiểm tra cấu hình, quản lý phiên bản và quyền sửa |
| Phản hồi từ dịch vụ ngoài | Không tự động đáng tin | Giới hạn kích thước, kiểm tra định dạng và nội dung |
| Bản ghi hàng đợi | Không tự tạo quyền truy cập | Kiểm tra lại quyền và chính sách khi thực thi |

## 2. Thiết kế tốt nhất: không nhận URL khi nghiệp vụ không cần

Nếu ứng dụng chỉ làm việc với một số tích hợp đã biết, giao diện công khai nên nhận **mã đích** (*destination ID*), không nhận URL. Mã này là tên nghiệp vụ ổn định. Cấu hình do nhóm vận hành kiểm soát mới quyết định chi tiết đích.

Ví dụ hợp lệ của mô hình dữ liệu đầu vào:

```json
{
  "destination_id": "catalog_summary",
  "operation": "read_summary"
}
```

Đây là lựa chọn trong một tập đóng, không phải chỉ dẫn để xây dựng địa chỉ. Không ghép `destination_id` vào hostname, đường dẫn hay chuỗi kết nối. Không có quy tắc “nếu không tìm thấy mã thì xem nó là URL”.

Một ánh xạ khái niệm có thể gồm:

| Mã đích | Nhãn trơ trong bài | Thao tác được cấu hình | Trạng thái |
| --- | --- | --- | --- |
| `catalog_summary` | `catalog.test` | `read_summary` | Bật |
| `archive_receipt` | `archive.test` | `read_receipt` | Tắt |

Người dùng chỉ lựa chọn mã có sẵn. Họ không quyết định nhãn đích, cổng kết nối, giao thức, thông tin xác thực hay tuyến tài nguyên. Mỗi thao tác được ánh xạ phía máy chủ sang đúng hợp đồng tích hợp; không biến tên thao tác thành một phần địa chỉ tùy ý.

### 2.1. Danh sách cho phép phải khớp chính xác

Danh sách cho phép là tập các lựa chọn đã được duyệt. Thiết kế nên có các thuộc tính sau:

- Không có lựa chọn mặc định khi mã đích thiếu hoặc không được nhận diện.
- Không dùng phép tìm chuỗi con, khớp gần đúng hay chấp nhận toàn bộ một họ tên đích.
- Không tự sửa khoảng trắng hoặc đổi kiểu chữ để “đoán ý” ở ranh giới cấp quyền. Nếu hợp đồng dùng mã cố định, sai mã thì từ chối.
- Kiểm tra riêng đích được cấu hình, đích đang bật, thao tác được cấu hình và quyền của người gọi.
- Cấu hình thiếu hoặc không nhất quán phải làm mất khả năng gọi tích hợp đó, không mở rộng quyền.
- Không có chế độ dự phòng chuyển sang đích do người gọi tự cung cấp khi chính sách lỗi.

**Mặc định từ chối** (*fail closed*) có nghĩa không xác lập được quyền thì không thực hiện công việc. Nó không có nghĩa hệ thống phải che giấu mọi lỗi vận hành với đội phụ trách. Người gọi nhận lỗi an toàn; người vận hành vẫn cần biết cấu hình hoặc chính sách đang gặp vấn đề.

### 2.2. Quyền theo người gọi và theo bên sử dụng

Trong dịch vụ nhiều bên sử dụng (*multi-tenant*), mã đích tồn tại chưa đủ. Quyền cần gắn với bên sử dụng và thao tác cụ thể. Danh tính bên sử dụng phải xuất phát từ ngữ cảnh xác thực đáng tin, không từ một trường trong JSON do khách hàng tự khai.

Nếu hệ thống có quyền theo cá nhân, vai trò hoặc tài nguyên, hãy đưa chúng vào quyết định cấp quyền. Ví dụ tối giản trong bài chỉ thể hiện quyền theo bên sử dụng. Nó không phải mô hình xác thực hay phân quyền hoàn chỉnh để đưa nguyên trạng vào sản phẩm.

## 3. Sản phẩm mẫu: dịch vụ tóm tắt với cổng vận chuyển mô phỏng

**Kịch bản đầu-cuối:** Ứng dụng cần trả bản tóm tắt cho bên sử dụng `tenant_demo`. Đầu vào nghiệp vụ là `destination_id="catalog_summary"` và `operation="read_summary"`; danh tính được giả định đã xác thực phía máy chủ. Cấu hình chỉ bật đích này cho thao tác tương ứng, cấp bộ quyền cụ thể và giới hạn phản hồi ở 4096 byte. Dữ liệu mẫu trong bộ nhớ là `b'{"items": 3}'`; đầu ra thành công phải đúng byte đó và nhật ký cổng chỉ có một lượt `("catalog_summary", "read_summary")`.

**Sản phẩm đầu ra:** Khối Python hoàn chỉnh dưới đây có thể lưu thành một tệp UTF-8 dùng Python 3.10 trở lên; thư viện chuẩn là đủ. Khối kiểm thử ở mục 4 được đặt tiếp trong cùng tệp nếu muốn kiểm chứng các kết quả. Không cần máy chủ, cấu hình DNS hay kết nối mạng.

Đoạn mã dưới đây minh họa thứ tự quyết định, không minh họa cách gửi HTTP. `SimulatedTransport` chỉ tra một bảng byte trong bộ nhớ. Nó không nhập thư viện mạng, không có hàm mở kết nối và không có bước phân giải tên. `display_label` chỉ dùng để người đọc nhận diện cấu hình, không được chuyển cho một bộ gọi mạng.

Hai giới hạn giúp ví dụ không biến thành một trình tải URL tổng quát:

1. Cổng mô phỏng chỉ nhận đối tượng đích đã chọn từ danh mục và thao tác đã được duyệt.
2. Dữ liệu phản hồi chỉ có thể đến từ bảng fixture, không từ URL, tệp hoặc tài nguyên bên ngoài.

```python
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


class PolicyDenied(Exception):
    """Quyết định chính sách không cho phép thực hiện thao tác."""


class ReplyTooLarge(Exception):
    """Phản hồi giả lập vượt ngân sách byte được phép."""


class IntegrationUnavailable(Exception):
    """Không có kết quả giả lập cho tích hợp đã được cho phép."""


@dataclass(frozen=True)
class Principal:
    # Giả định đã được tạo từ xác thực phía máy chủ.
    tenant_id: str


@dataclass(frozen=True)
class Destination:
    destination_id: str
    display_label: str
    operations: frozenset[str]
    enabled: bool


@dataclass(frozen=True)
class Policy:
    destinations: Mapping[str, Destination]
    grants: frozenset[tuple[str, str, str]]
    max_reply_bytes: int


def build_policy() -> Policy:
    destinations = {
        "catalog_summary": Destination(
            destination_id="catalog_summary",
            display_label="catalog.test",
            operations=frozenset({"read_summary"}),
            enabled=True,
        ),
        "archive_receipt": Destination(
            destination_id="archive_receipt",
            display_label="archive.test",
            operations=frozenset({"read_receipt"}),
            enabled=False,
        ),
    }
    return Policy(
        destinations=MappingProxyType(destinations),
        grants=frozenset({
            ("tenant_demo", "catalog_summary", "read_summary"),
            ("tenant_demo", "archive_receipt", "read_receipt"),
        }),
        max_reply_bytes=4096,
    )


def authorize(
    principal: Principal,
    destination_id: object,
    operation: object,
    policy: Policy,
) -> Destination:
    # Kiểm tra kiểu trước khi dùng dữ liệu làm khóa tra cứu.
    if type(destination_id) is not str or type(operation) is not str:
        raise PolicyDenied("invalid_selection")
    if not isinstance(principal, Principal):
        raise PolicyDenied("missing_principal")
    if type(principal.tenant_id) is not str or not principal.tenant_id:
        raise PolicyDenied("missing_principal")
    if type(policy.max_reply_bytes) is not int or policy.max_reply_bytes <= 0:
        raise PolicyDenied("invalid_policy")

    destination = policy.destinations.get(destination_id)
    if destination is None:
        raise PolicyDenied("unknown_destination")
    if destination.destination_id != destination_id:
        raise PolicyDenied("invalid_policy")
    if not destination.enabled:
        raise PolicyDenied("disabled_destination")
    if operation not in destination.operations:
        raise PolicyDenied("operation_not_allowed")
    if (principal.tenant_id, destination_id, operation) not in policy.grants:
        raise PolicyDenied("not_authorized")
    return destination


class SimulatedTransport:
    """Chỉ phát kết quả từ bộ nhớ; không truy cập mạng, DNS hoặc hệ tệp."""

    def __init__(self, fixtures: Mapping[tuple[str, str], bytes]):
        self._fixtures = MappingProxyType(dict(fixtures))
        self.calls: list[tuple[str, str]] = []

    def exchange(self, destination: Destination, operation: str) -> bytes:
        key = (destination.destination_id, operation)
        self.calls.append(key)
        try:
            return self._fixtures[key]
        except KeyError:
            raise IntegrationUnavailable("fixture_unavailable") from None


class SummaryService:
    def __init__(self, policy: Policy, transport: SimulatedTransport):
        self._policy = policy
        self._transport = transport

    def execute(
        self,
        principal: Principal,
        destination_id: object,
        operation: object,
    ) -> bytes:
        destination = authorize(
            principal, destination_id, operation, self._policy
        )
        # Sau authorize, operation chắc chắn là chuỗi thuộc danh sách cho phép.
        reply = self._transport.exchange(destination, operation)
        if type(reply) is not bytes:
            raise IntegrationUnavailable("invalid_fixture_type")
        if len(reply) > self._policy.max_reply_bytes:
            raise ReplyTooLarge("reply_limit_exceeded")
        return reply


policy = build_policy()
transport = SimulatedTransport({
    ("catalog_summary", "read_summary"): b'{"items": 3}',
})
service = SummaryService(policy, transport)
result = service.execute(
    Principal("tenant_demo"), "catalog_summary", "read_summary"
)
assert result == b'{"items": 3}'
assert transport.calls == [("catalog_summary", "read_summary")]
```

### 3.1. Đọc đúng thứ tự kiểm tra

`authorize()` thực hiện mọi quyết định về lựa chọn và quyền trước `exchange()`. Mã không hợp lệ, đích tắt hoặc quyền không đủ đều kết thúc bằng ngoại lệ; không có yêu cầu “thử trước rồi kiểm tra sau”.

Cấu hình cấp quyền cho `archive_receipt` nhưng đích này vẫn bị từ chối vì đang tắt. Quyền được cấp không vượt qua cờ vận hành. Đặc tính này hữu ích khi cần ngừng nhanh một tích hợp mà không sửa từng quyền người dùng.

`MappingProxyType` cùng các giá trị bất biến làm giảm khả năng vô tình sửa danh mục sau khởi tạo. Đây không phải cơ chế cô lập mã độc trong cùng tiến trình. Mã triển khai vẫn phải đáng tin và người sửa cấu hình vẫn cần được quản lý quyền.

`max_reply_bytes` là giới hạn cho kết quả giả lập đã nằm trong bộ nhớ. Nó **không chứng minh** việc nhận phản hồi qua mạng có giới hạn bộ nhớ. Với tích hợp sản xuất được duyệt, giới hạn phải được áp dụng trong lúc đọc phản hồi, trước khi tích lũy toàn bộ dữ liệu. Bài này không triển khai bộ vận chuyển sản xuất.

### 3.2. Những gì ví dụ cố ý không làm

Ví dụ không xác thực người dùng thật, không xử lý HTTP, không phân tích URL, không cấp chứng thư, không đọc bí mật và không tạo cấu hình mạng. Nó cũng không chứng minh đường ra mạng của máy chủ đã được khóa. Các vấn đề này thuộc những ranh giới riêng, cần được kiểm soát trong hệ thống triển khai.

`Principal("tenant_demo")` chỉ là cách tạo ngữ cảnh kiểm thử. Không sao chép cách tạo này vào route API bằng cách lấy `tenant_id` từ thân yêu cầu. Tương tự, không nhận toàn bộ `Policy` hay bảng fixture từ người dùng.

### 3.3. Vì sao chọn thiết kế này và xử lý ngoại lệ ra sao?

1. **Mã đích và thao tác là tập đóng:** `authorize()` chỉ tra danh mục và bộ quyền chính xác; không ghép địa chỉ hay đoán mã gần đúng. Nhờ vậy dữ liệu nghiệp vụ không biến thành chỉ dẫn chọn đích tự do.
2. **Một điểm quyết định trước cổng:** `SummaryService.execute()` gọi `authorize()` trước `exchange()`, nên có thể dùng cùng bất biến cho CLI, route web và worker nền. Kiểm thử số lần gọi bằng không xác nhận tác vụ bị từ chối chưa chạm cổng.
3. **Cấu hình và dữ liệu mẫu tách biệt:** Danh mục bất biến mô tả quyền được duyệt, còn fixture chỉ cung cấp byte kết quả. Có fixture không tạo quyền, và có quyền không bảo đảm tích hợp luôn có kết quả.

**Nhánh ngoại lệ:** Với `tenant_demo`, lựa chọn `archive_receipt`/`read_receipt` có bộ quyền nhưng đích đang tắt, nên nhận `PolicyDenied` và cổng không được gọi. Nếu lựa chọn `catalog_summary`/`read_summary` hợp lệ nhưng thiếu fixture, kết quả là `IntegrationUnavailable` sau đúng một lượt cổng; không đổi đích hoặc thử lại. Phản hồi vượt ngân sách bị chặn bằng `ReplyTooLarge` sau một lượt cổng hợp lệ, còn phản hồi bằng đúng giới hạn được chấp nhận. Các nhánh này được đối chiếu cụ thể trong mục 4.

## 4. Kiểm thử kết quả chính sách, không thử truy cập đích

Bộ kiểm thử cần xác nhận cả hai phía:

- Lựa chọn hợp lệ chỉ đi qua đúng cổng mô phỏng một lần.
- Lựa chọn bị từ chối không chạm cổng mô phỏng dù chỉ một lần.

Các trường hợp sau chỉ dùng mã nghiệp vụ và nhãn trơ của bài. Mục tiêu là kiểm chứng quyền, thứ tự kiểm tra và ngân sách tài nguyên, không phải tìm cách đi qua cơ chế bảo vệ của một hệ thống khác.

| Tình huống | Kết quả mong đợi | Số lần vào cổng mô phỏng |
| --- | --- | --- |
| Đúng bên sử dụng, mã và thao tác | Trả byte fixture | 1 |
| Mã đích chưa có trong cấu hình | `PolicyDenied` | 0 |
| Mã chỉ khác kiểu chữ hoặc có khoảng trắng | `PolicyDenied` | 0 |
| Đích đang tắt | `PolicyDenied` | 0 |
| Thao tác không được cấu hình | `PolicyDenied` | 0 |
| Bên sử dụng không có quyền | `PolicyDenied` | 0 |
| Thiếu hoặc sai kiểu lựa chọn | `PolicyDenied` | 0 |
| Ngân sách byte cấu hình không hợp lệ | `PolicyDenied` | 0 |
| Phản hồi bằng đúng giới hạn | Thành công | 1 |
| Phản hồi vượt giới hạn | `ReplyTooLarge` | 1 |
| Không có fixture cho lựa chọn hợp lệ | `IntegrationUnavailable` | 1, không thử lại |

Có thể đặt phần kiểm thử sau cùng tệp ví dụ để đối chiếu:

```python
import unittest
from dataclasses import replace


class SummaryPolicyTests(unittest.TestCase):
    def make_service(self, body=b'{"items": 3}', policy=None):
        selected_policy = build_policy() if policy is None else policy
        port = SimulatedTransport({
            ("catalog_summary", "read_summary"): body,
        })
        return SummaryService(selected_policy, port), port

    def test_allowed_selection(self):
        service, port = self.make_service()
        reply = service.execute(
            Principal("tenant_demo"), "catalog_summary", "read_summary"
        )
        self.assertEqual(reply, b'{"items": 3}')
        self.assertEqual(
            port.calls, [("catalog_summary", "read_summary")]
        )

    def test_denials_never_reach_transport(self):
        cases = [
            (Principal("tenant_demo"), "unknown_catalog", "read_summary"),
            (Principal("tenant_demo"), "Catalog_summary", "read_summary"),
            (Principal("tenant_demo"), "catalog_summary ", "read_summary"),
            (Principal("tenant_demo"), "archive_receipt", "read_receipt"),
            (Principal("tenant_demo"), "catalog_summary", "read_receipt"),
            (Principal("tenant_other"), "catalog_summary", "read_summary"),
            (Principal(""), "catalog_summary", "read_summary"),
            (Principal("tenant_demo"), None, "read_summary"),
            (Principal("tenant_demo"), "catalog_summary", ["read_summary"]),
        ]
        for principal, destination_id, operation in cases:
            with self.subTest(
                tenant=principal.tenant_id,
                destination=destination_id,
                operation=operation,
            ):
                service, port = self.make_service()
                with self.assertRaises(PolicyDenied):
                    service.execute(principal, destination_id, operation)
                self.assertEqual(port.calls, [])

    def test_invalid_budget_fails_before_transport(self):
        invalid_policy = replace(build_policy(), max_reply_bytes=0)
        service, port = self.make_service(policy=invalid_policy)
        with self.assertRaises(PolicyDenied):
            service.execute(
                Principal("tenant_demo"), "catalog_summary", "read_summary"
            )
        self.assertEqual(port.calls, [])

    def test_byte_limit_boundary(self):
        policy = replace(build_policy(), max_reply_bytes=4)
        service, port = self.make_service(body=b"abcd", policy=policy)
        self.assertEqual(
            service.execute(
                Principal("tenant_demo"), "catalog_summary", "read_summary"
            ),
            b"abcd",
        )
        self.assertEqual(len(port.calls), 1)

    def test_oversized_reply_is_not_returned(self):
        policy = replace(build_policy(), max_reply_bytes=4)
        service, port = self.make_service(body=b"abcde", policy=policy)
        with self.assertRaises(ReplyTooLarge):
            service.execute(
                Principal("tenant_demo"), "catalog_summary", "read_summary"
            )
        self.assertEqual(len(port.calls), 1)

    def test_missing_fixture_does_not_retry_or_change_destination(self):
        port = SimulatedTransport({})
        service = SummaryService(build_policy(), port)
        with self.assertRaises(IntegrationUnavailable):
            service.execute(
                Principal("tenant_demo"), "catalog_summary", "read_summary"
            )
        self.assertEqual(
            port.calls, [("catalog_summary", "read_summary")]
        )


if __name__ == "__main__":
    unittest.main()
```

Số lần vào cổng bằng không là một bất biến quan trọng: quyết định chính sách phải hoàn tất trước tác vụ có khả năng gây tác động. Kiểm tra này mạnh hơn việc chỉ nhìn mã lỗi trả cho người dùng, vì một ứng dụng có thể trả lỗi sau khi đã thực hiện công việc không nên thực hiện.

Ngược lại, khi phản hồi quá lớn, cổng đã được gọi một lần cho lựa chọn hợp lệ. Đây là lỗi ngân sách phản hồi, không phải lỗi cấp quyền. Phân biệt hai loại giúp xác định đúng tầng cần sửa.

## 5. Khi hợp đồng nghiệp vụ thực sự buộc phải nhận URL

Không phải sản phẩm nào cũng có thể loại bỏ URL ngay lập tức. Trước khi chấp nhận khả năng này, hãy xác nhận vì sao mã đích cấu hình sẵn không đáp ứng được nhu cầu. Nếu nhu cầu chỉ là thêm một nhà cung cấp mới, quy trình đăng ký và duyệt đích thường dễ kiểm soát hơn việc cho phép nhập URL trong mỗi yêu cầu.

Với trường hợp bắt buộc, chính sách cần được thiết kế và rà soát như một tính năng có quyền truy cập mạng riêng. Ở mức nguyên tắc:

- Dùng một bộ phân tích cú pháp có hợp đồng rõ ràng và một cách biểu diễn chuẩn duy nhất để ra quyết định.
- Chỉ cho phép giao thức, cổng, tên đích và phạm vi tài nguyên đã được duyệt; không suy quyền từ việc chuỗi “trông giống” địa chỉ mong muốn.
- Từ chối thành phần không thuộc hợp đồng, bao gồm thông tin xác thực nhúng trong địa chỉ và các biến thể không cần cho nghiệp vụ.
- Kiểm tra toàn bộ quyết định đích tại ranh giới thực sự tạo kết nối, không chỉ kiểm tra chuỗi ở đầu route.
- Không tự động đi theo chuyển hướng. Nếu hợp đồng tích hợp cần chuyển hướng, mỗi bước phải chịu cùng chính sách, giới hạn số bước và giới hạn tổng thời gian.
- Không coi kết quả phân giải tên ở một thời điểm là cam kết vĩnh viễn. Cơ chế tạo kết nối và kiểm soát đường ra phải thống nhất với chính sách đã duyệt.
- Không đưa thông tin xác thực hay dữ liệu của một tích hợp sang một đích khác trong quá trình xử lý.

Đây là tiêu chí thiết kế phòng vệ, không phải một hàm kiểm tra URL hoàn chỉnh. Tránh viết một biểu thức chính quy rồi kết luận đã giải quyết SSRF. Kiểm tra cú pháp, quyết định quyền, phân giải tên, kết nối và xử lý phản hồi là các bước khác nhau. Nếu đội ngũ chưa kiểm soát được chuỗi đó, nên giữ tính năng ở trạng thái từ chối hoặc chỉ dùng danh mục đích được duyệt.

Bài học không cung cấp trình gọi URL tùy ý hay dữ liệu để thử vượt chính sách. Có thể học các bất biến quan trọng bằng mô hình mã đích và cổng mô phỏng ở trên mà không cần mở kết nối thật.

## 6. Giới hạn đường ra mạng là lớp bảo vệ độc lập

Kiểm tra trong Python giúp ứng dụng ra quyết định đúng. Giới hạn đường ra mạng (*egress control*) giúp môi trường thực thi không kết nối vượt phạm vi được cấp, kể cả khi một nhánh mã khác bỏ sót kiểm tra. Hai lớp bổ sung cho nhau.

Một mô hình triển khai phòng vệ gồm:

```mermaid
flowchart TD
    A["Người gọi chọn mã đích và thao tác"] --> B["Xác thực và phân quyền nghiệp vụ"]
    B --> C{"Danh mục, trạng thái và bộ quyền đều cho phép?"}
    C -->|Không| D["Từ chối trước tác vụ tích hợp"]
    C -->|Có| E["Áp dụng ngân sách và tích hợp được duyệt"]
    E --> F{"Chính sách đường ra cho phép?"}
    F -->|Không| G["Dừng kết nối và ghi lý do an toàn"]
    F -->|Có| H["Đúng dịch vụ được cấp phép"]
    H --> I["Giới hạn và kiểm tra phản hồi trước nghiệp vụ"]
```

Sơ đồ này mô tả kiến trúc sản xuất, không phải luồng thực thi của mã mô phỏng. Với mã bài học, luồng kết thúc ở bảng fixture trong bộ nhớ.

Các yêu cầu triển khai nên được viết thành điều kiện kiểm chứng được:

- Dịch vụ chỉ có khả năng đi ra các đích cần cho chức năng của nó; không mở toàn bộ đường ra để xử lý một sự cố tích hợp.
- Quyền mạng gắn với danh tính workload hoặc nhóm dịch vụ phù hợp, thay vì cấp chung cho mọi tiến trình trong hệ thống.
- Cơ chế phân giải tên chỉ được sử dụng theo cấu hình được quản lý; ứng dụng không nhận tùy chọn bộ phân giải hoặc proxy từ người gọi.
- Nếu nền tảng chỉ kiểm soát đích ở tầng mạng thấp hơn, không giả định nó hiểu được mã đích hay quyền của bên sử dụng. Những quyền đó vẫn phải kiểm tra trong ứng dụng.
- Nếu dùng cổng ra tập trung, cổng ra cũng phải có chính sách riêng và không trở thành bộ chuyển tiếp mở.
- Cấu hình chứng thư và xác minh danh tính phía đối tác phải được giữ đúng. Không tắt xác minh để vượt lỗi kết nối.
- Bí mật được cấp theo tích hợp, có phạm vi hẹp và không bị gắn tự động vào mọi yêu cầu đi ra.

Cách diễn đạt cấu hình cụ thể phụ thuộc nền tảng triển khai. Điều cần nghiệm thu không phải chỉ là “đã có tường lửa”, mà là phạm vi nào được phép, ai sửa được phạm vi đó, thay đổi có được rà soát không và bằng chứng triển khai hiện tại có khớp chính sách không.

## 7. Ngân sách tài nguyên và xử lý phản hồi

Ngay cả một đích được phép cũng có thể chậm, trả dữ liệu lớn hoặc tạm thời không hoạt động. Không giới hạn tài nguyên có thể khiến một tích hợp hợp lệ ảnh hưởng toàn bộ ứng dụng.

| Ngân sách | Mục đích | Yêu cầu thiết kế |
| --- | --- | --- |
| Thời gian thiết lập kết nối | Không giữ tài nguyên chờ quá lâu | Giới hạn riêng và nằm trong hạn chót chung |
| Thời gian đọc | Không chờ phản hồi vô hạn | Giới hạn khi đọc và hạn chót cho toàn thao tác |
| Tổng thời gian | Bao gồm xếp hàng, xử lý và thử lại | Dừng khi hết ngân sách, không khởi động lượt mới |
| Kích thước phản hồi | Giữ bộ nhớ và lưu trữ trong phạm vi | Đếm byte khi nhận, kể cả dữ liệu sau giải nén |
| Số tác vụ đồng thời | Không làm đầy worker hoặc kết nối | Giới hạn toàn dịch vụ và theo bên sử dụng |
| Số lần thử lại | Không nhân tải khi đối tác lỗi | Chỉ thử lại thao tác phù hợp, có giới hạn và độ trễ |
| Dữ liệu gửi đi | Không xuất dữ liệu vượt nhu cầu | Chọn trường theo hợp đồng, không chuyển nguyên yêu cầu vào |

Một giá trị timeout đơn lẻ có thể không phải hạn chót cho toàn bộ công việc. Tương tự, kiểm tra kích thước sau khi đã đọc hết không bảo vệ được quá trình đọc. Cần phân biệt điều kiện minh họa trong bài với điều kiện thực thi tài nguyên của bộ tích hợp sản xuất.

Phản hồi phải được coi là dữ liệu không đáng tin: xác nhận kiểu nội dung theo hợp đồng, giới hạn cấu trúc và độ sâu khi phân tích, chỉ lấy các trường cần thiết, rồi mới chuyển sang lớp nghiệp vụ. Không cho phản hồi quyết định đích tiếp theo hoặc tạo một chuỗi tác vụ không giới hạn.

Khi lỗi xảy ra, không tự đổi đích để “cứu” yêu cầu. Một đích dự phòng, nếu có, phải được duyệt và cấp quyền độc lập từ trước; nó không được lấy từ dữ liệu phản hồi hoặc đầu vào tùy ý. Với thao tác có tác dụng phụ, chỉ thử lại khi hợp đồng bảo đảm xử lý trùng phù hợp.

## 8. Đưa cùng chính sách vào CLI, web và tác vụ nền

### 8.1. Công cụ dòng lệnh

CLI nên nhận mã tích hợp và thao tác tương tự API. Việc chương trình chạy trên máy của nhân viên không tự làm mọi đầu vào đáng tin. Dữ liệu nhập từ tệp hoặc quy trình tự động vẫn cần đi qua cùng hàm cấp quyền. Nếu CLI chạy dưới danh tính máy, hãy nêu rõ quyền được cấp cho danh tính đó thay vì giả lập quyền của một người dùng bất kỳ.

Cấu hình triển khai, tệp bí mật và tùy chọn quản trị không nên trộn với tham số nghiệp vụ. Không cho một trường nghiệp vụ thay đổi cơ chế phân giải tên, proxy hoặc chính sách xác minh danh tính đích.

### 8.2. Dịch vụ WSGI và ASGI

Route web có nhiệm vụ phân tích đầu vào, lấy danh tính đã xác thực và gọi lớp dịch vụ. Không đặt một phiên bản kiểm tra riêng ở từng route nếu điều đó khiến hành vi giữa các lối vào khác nhau. Một lớp chính sách chung giúp việc rà soát và kiểm thử nhất quán hơn.

Với WSGI, chờ tích hợp có thể chiếm worker. Với ASGI, việc dùng thao tác bất đồng bộ không loại bỏ giới hạn kết nối, bộ nhớ hay số tác vụ đồng thời. Bất đồng bộ cũng không phải biện pháp chống SSRF. Cả hai mô hình đều cần hạn chót và giới hạn tải.

Lỗi quyền và lỗi tích hợp nên được ánh xạ sang phản hồi API theo hợp đồng công khai. Không trả chi tiết cấu trúc mạng, cấu hình bí mật hoặc thông báo thô của thư viện tích hợp cho khách hàng.

### 8.3. Hàng đợi và worker nền

Tác vụ nên mang mã đích, mã thao tác và định danh ngữ cảnh được kiểm soát, không mang một URL tùy ý để worker thực hiện. Dữ liệu hàng đợi có thể tồn tại lâu hơn một lần triển khai hoặc một quyền được cấp.

Tại lúc thực thi, worker cần kiểm tra chính sách hiện hành. Nếu đích đã tắt hoặc quyền đã bị thu hồi, tác vụ không tiếp tục chỉ vì nó từng được xếp hàng. Với hệ thống cần giữ quyền theo thời điểm tạo tác vụ, thiết kế đó phải có giới hạn và cơ chế ủy quyền rõ ràng, không dựa vào một cờ tự khai trong bản ghi.

Giới hạn số lần thử lại, thời gian tồn tại và dung lượng hàng đợi. Tác vụ lỗi do chính sách không nên bị thử lại liên tục như một lỗi tạm thời của đối tác.

## 9. Quan sát, thay đổi cấu hình và ứng phó

### 9.1. Ghi nhận đủ để giải thích quyết định

Một bản ghi an toàn có thể gồm mã yêu cầu, định danh bên sử dụng đã được xử lý theo chính sách dữ liệu, mã đích đã biết, mã thao tác đã biết, phiên bản chính sách, kết quả và thời lượng. Với đầu vào không hợp lệ, ghi mã lý do và một tập trường được làm sạch thay vì chép nguyên dữ liệu đầu vào.

Không ghi URL đầy đủ, thông tin xác thực, nội dung phản hồi hay dữ liệu nhạy cảm chỉ để chẩn đoán một lần từ chối. Trong ví dụ, các chuỗi như `unknown_destination` là mã quyết định nội bộ; lớp API không bắt buộc trả nguyên mã đó cho người gọi.

Các chỉ số hữu ích gồm tỷ lệ từ chối theo nhóm lý do, số đích bị tắt, lỗi tích hợp, phản hồi quá giới hạn và mức sử dụng ngân sách đồng thời. Cảnh báo cần dựa vào thay đổi có ý nghĩa, tránh biến một lỗi nhập liệu đơn lẻ thành báo động lớn.

### 9.2. Quản trị vòng đời danh mục

Danh mục đích là một phần của chính sách bảo mật. Với mỗi thay đổi, cần biết:

- Mục đích nghiệp vụ, chủ sở hữu và dữ liệu nào sẽ được gửi hoặc nhận.
- Bên sử dụng nào, thao tác nào và danh tính dịch vụ nào được cấp quyền.
- Giới hạn mạng và ngân sách tài nguyên tương ứng.
- Cách tắt tích hợp, thu hồi quyền và quay lại phiên bản cấu hình đã duyệt.
- Bộ kiểm thử chính sách nào cần bổ sung để tránh mở rộng quyền ngoài dự định.

Nạp cấu hình nên kiểm tra cấu trúc và sự nhất quán trước khi đưa vào phục vụ. Nếu cập nhật không hợp lệ, không trộn một phần cấu hình mới với một phần cũ. Hệ thống có thể giữ bản cấu hình đã được duyệt trước đó hoặc ngừng phần tích hợp liên quan theo thiết kế sẵn; cả hai đều không được tự mở rộng danh sách cho phép.

Khi phát hiện hành vi vượt chính sách, ưu tiên ngừng tích hợp liên quan, bảo toàn bản ghi phù hợp và xác định phạm vi dữ liệu bị ảnh hưởng. Việc mở lại cần dựa trên nguyên nhân đã được xử lý và bằng chứng kiểm soát, không chỉ dựa vào việc lỗi tạm ngừng xuất hiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tự sửa kiểu chữ, cắt khoảng trắng hoặc chấp nhận mã gần đúng khi cấp quyền | Nhiều biểu diễn khác nhau cùng được hiểu là một lựa chọn dù hợp đồng chỉ định mã cố định; khó đối chiếu chính sách | So khớp mã nguyên dạng; kiểm thử `catalog_summary` được xét quyền, còn mã khác kiểu chữ hoặc thừa khoảng trắng bị từ chối trước cổng |
| Thấy mã trong danh mục thì coi mọi bên sử dụng đều có quyền | Nhầm danh mục tích hợp với cấp quyền; dữ liệu có thể được trả cho bên không được phép | Kiểm tra đủ bộ ba bên sử dụng, mã đích và thao tác, đồng thời xét cờ bật; `tenant_other` không có bộ quyền phải có số lượt cổng bằng không |
| Gọi tích hợp rồi mới trả lỗi quyền | Đặt kiểm tra sau tác vụ, nên việc trả lỗi không thu hồi được tác động đã xảy ra | Gom quyết định vào `authorize()` trước `exchange()`; mọi ca `PolicyDenied` phải xác nhận `port.calls == []` |
| Chỉ kiểm tra độ dài sau khi đã nhận hết và coi đó là giới hạn bộ nhớ sản xuất | Fixture và luồng dữ liệu thật có vòng đời khác nhau; tích lũy phản hồi có thể vượt ngân sách trước lúc kiểm tra | Ghi rõ giới hạn của mô phỏng; bộ tích hợp sản xuất phải đếm byte trong lúc nhận, giới hạn cả dữ liệu sau giải nén và thời gian xử lý |
| Tác vụ đã vào hàng đợi được thực thi dù đích vừa bị tắt | Tin quyết định cũ thay cho chính sách hiện hành; thu hồi tích hợp không còn hiệu lực đúng lúc | Kiểm tra lại tại worker; đích tắt thì dừng trước cổng, không thử lại lỗi chính sách và không tự chuyển sang `archive_receipt` |
| Mở rộng toàn bộ đường ra hoặc tắt xác minh đối tác khi tích hợp lỗi | Đánh đổi phạm vi quyền để khôi phục hoạt động, làm mất lớp bảo vệ độc lập | Giữ mặc định từ chối, giữ xác minh danh tính và chỉ sửa cấu hình đã được duyệt cho đúng tích hợp; thiếu điều kiện thì dừng, không mở quyền dự phòng |

## Bài thực hành

Các bài độc lập; chỉ dùng quyết định trên giấy hoặc cổng mô phỏng trong bộ nhớ, không mở mạng và không phân giải tên.

### Bài 1. Một đích, hai bên sử dụng

**Đầu vào:** `catalog_summary` đang bật, chỉ cho thao tác `read_summary`; chỉ `tenant_demo` có bộ quyền tương ứng. Fixture là `b'{"items": 3}'`, giới hạn 4096 byte. Hai ngữ cảnh đã xác thực lần lượt là `tenant_demo` và `tenant_other`, mỗi ngữ cảnh dùng một cổng mới với cùng lựa chọn đích và thao tác.

**Đầu ra yêu cầu:** Lập bảng hai dòng gồm bên sử dụng, kết quả trả về hoặc ngoại lệ, số lượt cổng; giải thích vì sao cùng mã đích không tạo ra cùng quyền.

### Bài 2. Thu hồi trong lúc chờ

**Đầu vào:** Tác vụ của `tenant_demo` chọn `catalog_summary`/`read_summary` được xếp hàng khi đích bật và có bộ quyền. Trước lúc thực thi, cấu hình hiện hành tắt đích này. `archive_receipt` vẫn tắt và chỉ có thao tác `read_receipt`. Worker dùng chính sách hiện hành, không có quy tắc dự phòng.

**Đầu ra yêu cầu:** Viết quyết định của worker, ngoại lệ tương ứng, số lượt cổng và quy tắc xử lý thử lại. Nêu rõ có được tự chuyển sang `archive_receipt` không và vì sao.

### Bài 3. Phân biệt hai tầng giới hạn

**Đầu vào:** Một lựa chọn đã được cho phép có ngân sách phản hồi 4 byte. Xét riêng hai fixture `b"abcd"` và `b"abcde"`, mỗi ca dùng cổng mới. Fixture đã nằm trong bộ nhớ trước khi gọi dịch vụ.

**Đầu ra yêu cầu:** Lập bảng kết quả và số lượt cổng cho hai ca. Sau đó nêu ít nhất bốn điều kiện tài nguyên phải kiểm soát ở bộ tích hợp sản xuất được duyệt và giải thích vì sao kết quả mô phỏng chưa chứng minh giới hạn bộ nhớ khi nhận dữ liệu thật. Không viết mã gọi mạng.

### Bài 4. Thêm một lựa chọn đã duyệt

**Đầu vào:** Trên bản thiết kế, bổ sung mã `catalog_snapshot`, nhãn trơ `snapshot.test`, thao tác duy nhất `read_snapshot`, trạng thái bật; chỉ `tenant_demo` được dùng. Fixture là `b'{"version": 1}'`, ngân sách 4096 byte. Cấu hình hiện tại giữ nguyên các đích khác. Đây không phải yêu cầu tạo kết nối hay triển khai cấu hình thật.

**Đầu ra yêu cầu:** Liệt kê riêng thay đổi ở danh mục, quyền, fixture và kiểm soát triển khai. Viết ma trận ít nhất bốn ca với kết quả cùng số lượt cổng, bao gồm ca được phép, sai bên sử dụng, sai thao tác và thiếu fixture. Giải thích vì sao thêm danh mục không tự cấp quyền cho mọi bên sử dụng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Một đích, hai bên sử dụng:**

   | Bên sử dụng | Kết quả | Số lượt cổng |
   | --- | --- | --- |
   | `tenant_demo` | `b'{"items": 3}'` | 1 |
   | `tenant_other` | `PolicyDenied` | 0 |

   Danh mục chỉ xác nhận lựa chọn tồn tại và đang bật; quyền thuộc bộ ba cụ thể. Vì `tenant_other` thiếu bộ quyền nên bị từ chối trước `exchange()`.

2. **Thu hồi trong lúc chờ:** Worker dùng cấu hình hiện hành, phát sinh `PolicyDenied` và số lượt cổng bằng 0. Không xếp thử lại như lỗi tạm thời của đối tác vì lặp lại tác vụ không thay đổi quyết định quyền. Không tự đổi sang đích khác: không có quy tắc dự phòng, còn `archive_receipt` vừa tắt vừa thuộc thao tác khác.

3. **Phân biệt hai tầng giới hạn:**

   | Fixture | Kết quả | Số lượt cổng |
   | --- | --- | --- |
   | `b"abcd"` | Trả đúng 4 byte | 1 |
   | `b"abcde"` | `ReplyTooLarge` | 1 |

   Cả hai đều đã qua cấp quyền, nên cổng được gọi một lần trước kiểm tra độ dài. Fixture đã được cấp phát sẵn; sản xuất còn phải giới hạn byte trong lúc nhận, dữ liệu sau giải nén, hạn chót toàn thao tác, số tác vụ đồng thời và độ sâu/cấu trúc khi phân tích. Các điều kiện này ngăn tài nguyên bị tiêu thụ quá mức trước hoặc ngoài phép `len()` cuối cùng.

4. **Thêm lựa chọn:** Thêm bản ghi `Destination` có đúng mã, nhãn trơ, thao tác và trạng thái; thêm riêng bộ quyền `("tenant_demo", "catalog_snapshot", "read_snapshot")`; thêm fixture theo khóa mã/thao tác. Trước triển khai thực tế cần chủ sở hữu, duyệt phạm vi dữ liệu và đường ra mặc định từ chối, ngân sách, cách thu hồi và phiên bản cấu hình. Nhãn `snapshot.test` vẫn chỉ là dữ liệu mô phỏng.

   | Ca độc lập | Kết quả | Số lượt cổng |
   | --- | --- | --- |
   | `tenant_demo`, đúng mã/thao tác, có fixture | `b'{"version": 1}'` | 1 |
   | `tenant_other`, đúng mã/thao tác | `PolicyDenied` | 0 |
   | `tenant_demo`, mã mới nhưng thao tác `read_summary` | `PolicyDenied` | 0 |
   | `tenant_demo`, đúng mã/thao tác, không có fixture | `IntegrationUnavailable` | 1 |

   Bản ghi danh mục mô tả khả năng tích hợp, không phải quyền của mọi bên sử dụng. Ca thiếu fixture chứng minh có quyền cũng không bảo đảm kết quả luôn sẵn có; dịch vụ không tự đổi đích hoặc thử lại.

</details>

## Câu hỏi tự kiểm tra

1. Xác thực người gọi, cấp quyền chọn đích và kiểm soát đường ra khác nhau ở quyết định nào?
2. Vì sao URL hợp lệ về cú pháp chưa đủ để cho phép một tác vụ tích hợp?
3. Khi không xác lập được quyền, “mặc định từ chối” có đồng nghĩa phải giấu lỗi cấu hình với người vận hành không?
4. Vì sao một mã lỗi đúng chưa chứng minh rằng yêu cầu bị từ chối trước cổng vận chuyển?
5. `MappingProxyType` có bảo đảm mọi mã trong cùng tiến trình không thể can thiệp chính sách không?
6. Dùng ASGI và thao tác bất đồng bộ có thay thế giới hạn đồng thời, thời gian và phản hồi không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ba quyết định độc lập:** Xác thực xác định người gọi; phân quyền quyết định người đó được dùng mã đích và thao tác nào; kiểm soát đường ra giới hạn nơi workload có thể kết nối. Một lớp đạt không tự cấp quyền ở hai lớp còn lại.
2. **Cú pháp không phải quyền:** Bộ phân tích chỉ xác nhận cấu trúc; nó không xác nhận mục đích nghiệp vụ, quyền của bên sử dụng hay chính sách đích đã được duyệt. Vì vậy không dùng một phép kiểm tra cú pháp để thay cả chuỗi quyết định.
3. **Không:** Không xác lập được quyền thì dừng tác vụ, nhưng người vận hành vẫn cần mã lý do và phiên bản cấu hình để sửa. Người gọi chỉ nhận lỗi an toàn, không nhận bí mật hoặc chi tiết cấu trúc mạng.
4. **Lỗi có thể được trả sau tác vụ:** Mã trạng thái không mô tả thứ tự thực thi. Kiểm tra `port.calls == []` cho mọi ca từ chối mới xác nhận bất biến trước cổng trong mô phỏng.
5. **Không:** Ánh xạ chỉ đọc và giá trị bất biến giảm sửa đổi vô tình; chúng không cô lập mã không đáng tin trong cùng tiến trình. Vẫn phải quản lý mã triển khai và quyền sửa cấu hình.
6. **Không:** Bất đồng bộ thay cách chờ, không làm tài nguyên trở nên vô hạn và không tự chặn SSRF. ASGI vẫn cần giới hạn đồng thời, hạn chót và kiểm soát phản hồi như mọi lối vào khác.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận giao diện chỉ nhận mã đích và thao tác trong tập đã cấu hình, không ghép địa chỉ từ mã và không có lựa chọn URL dự phòng.
- [ ] Kiểm tra danh tính được lấy từ xác thực phía máy chủ, không từ trường bên sử dụng tự khai trong dữ liệu nghiệp vụ.
- [ ] Đối chiếu đủ mã đích, trạng thái bật, thao tác và bộ quyền; mã thiếu, sai kiểu hoặc không khớp chính xác đều bị từ chối.
- [ ] Kiểm tra mọi ca `PolicyDenied` có số lượt cổng mô phỏng bằng 0 và ca hợp lệ có đúng một lượt cổng.
- [ ] Kiểm tra ca bằng giới hạn được chấp nhận, ca vượt giới hạn nhận `ReplyTooLarge`, ca thiếu fixture không thử lại hay đổi đích.
- [ ] Rà mã ví dụ chỉ dùng fixture byte trong bộ nhớ; không có mở mạng, phân giải tên, đọc hệ tệp hoặc dùng nhãn `.test` làm đích thật.
- [ ] Đối chiếu chính sách đường ra triển khai với phạm vi tích hợp đã duyệt; mặc định từ chối và lỗi cấu hình không mở rộng phạm vi.
- [ ] Ghi rõ giới hạn mô phỏng; thiết kế sản xuất có đếm byte khi nhận, giới hạn sau giải nén, hạn chót và giới hạn đồng thời.
- [ ] Kiểm tra CLI, web và worker nền cùng dùng quyết định chính sách hiện hành; đích bị tắt trong lúc chờ không được thực thi.
- [ ] Rà bản ghi chỉ có trường cần thiết đã làm sạch, không lưu bí mật hay toàn bộ phản hồi; thay đổi danh mục có chủ sở hữu, phiên bản và cách thu hồi.

## Kết luận

Cách giảm rủi ro SSRF rõ ràng nhất là giảm khả năng người gọi điều khiển hoạt động mạng của máy chủ. Với ứng dụng Python có tích hợp xác định, dùng mã đích cấu hình sẵn, thao tác hữu hạn và quyền khớp chính xác; từ chối trước cổng vận chuyển nếu thiếu bất kỳ điều kiện nào.

Cổng mô phỏng giúp kiểm chứng các quyết định đó mà không mở mạng hay phân giải tên. Khi đưa ứng dụng vào vận hành, bổ sung kiểm soát đường ra, danh tính tích hợp riêng, giới hạn tài nguyên và quan sát an toàn. Không lớp nào trong số này thay thế được các lớp còn lại.

## Tài liệu tham khảo

- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): Tra cứu nguyên tắc phòng vệ SSRF, danh sách cho phép và sự phối hợp giữa kiểm soát ứng dụng với đường ra mạng.
- [MITRE CWE-918: Server-Side Request Forgery](https://cwe.mitre.org/data/definitions/918.html): Tra cứu định nghĩa điểm yếu và ranh giới thẩm quyền khi đầu vào không đáng tin chi phối yêu cầu của máy chủ.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): Tra cứu yêu cầu kiểm chứng an toàn ứng dụng để chuyển quyết định đích, phân quyền và cấu hình bảo mật thành tiêu chí nghiệm thu.
